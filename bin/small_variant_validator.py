#!/usr/bin/env python3
"""
small_variant_validator.py

Asks VariantValidator how the rows of the clinical small-variant table are
named, and writes the table again in the clinical order of the column table
with ten columns added to every row. No row is added or removed.

Port of bin/17_variant_validator.py of patkarlab/nf-core-tspipe at commit
1199a60 (27 Nov 2026). The order of the questions, the choice among the
entries of an answer, the columns and the words of the warnings are those of
the targeted pipeline; every number and word is a row of the rules table.

What is asked for a row, the first that applies:
  1. the row has no coding description (HGVSc): nothing is asked;
  2. the description is on a non-coding transcript (n.): nothing is asked;
  3. the row has a coding change and a MANE Select transcript:
     "<MANE Select transcript>:c.<change>";
  4. chromosome, position and alleles of A, C, G and T:
     "<chromosome>-<position>-<reference>-<alternate>";
  5. a genomic description on an NC_ accession: that description;
  6. otherwise nothing is asked.
A question is put once, however many rows share it. When the answer for the
first transcript set names no transcript (it holds no entry, or the service
flags the place as lying between genes, which it does whenever no transcript
of the set asked lies there), the question is put once more for the second
set. A description found that way says so in its warning. The targeted
pipeline does not ask again after that flag, and its second set is one the
public service refuses for a question by position; see
docs/TSPIPE_DEFECTS_FOUND.md.

What leaves the server: that one string, and the name of the assembly.
Never a sample label, a file name or a count. A string that is not of one
of the three forms is refused before it is sent (function form_of, called
where the address is built).

Cells:
  the answer, for a row that was asked; a field the answer does not hold
    reads the missing word of the rules;
  a row that was not asked reads the missing word in the name columns, and
    its warning says why;
  when the service could not answer (not reached, too many requests, a
    server error, offline and not in the cache) every cell that would hold
    the answer reads "not assessed: <reason>". The step does not fail.

Cache: <cache>/VariantValidator/<version>/q_<sha1 of
"<assembly>|<question>|<transcript set>">.json, shared by all samples and
runs. It holds the question, the answer and the day. An answer that says
the question itself is wrong (HTTP 4xx other than 429) is kept too, as in
the targeted pipeline. --offline forbids the network altogether.

The address of the service is a row of the rules table; --endpoint replaces
it without a code change.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from small_variant_assets import AssetError, Columns, Rules
from small_variant_filter import FilterError, data_lines, new_header

__version__ = "0.1.0"
AGENT = "variant-annotation-client/0.1"
SERVICE = "VariantValidator"
RULE = "variantvalidator"
WARNING = "variantvalidator_warning"
REASON = "variantvalidator_reason"
STEP = "VariantValidator"
TABLE = "clinical"
HEAD = "# "
READS = ("Chr", "Start", "Ref", "Alt", "HGVSc", "MANE_SELECT", "HGVSg")
# column of the table -> field of a result
WRITTEN = {"VV_HGVSc": "coding", "VV_HGVSp": "protein", "VV_HGVSg": "genomic",
           "VV_Transcript": "transcript", "VV_Valid": "valid",
           "VV_Warnings": "warnings", "VV_Version": "version",
           "VVTA_Version": "vvta", "VV_Cached": "cached", "VV_Exon": "exon"}
ANSWER_FIELDS = ("coding", "protein", "genomic", "transcript", "exon")

CHANGE = r"[A-Za-z0-9_+\-*=>?()\[\];.]+"
# the three forms a question may take; anything else is not sent
FORMS = (
    ("transcript and coding change",
     re.compile(r"[A-Z]{2}_[0-9]+\.[0-9]+:c\." + CHANGE)),
    ("chromosome, position and alleles",
     re.compile(r"(?:[1-9]|1[0-9]|2[0-2]|X|Y|MT?)-[0-9]+-[ACGT]+-[ACGT]+")),
    ("genomic description",
     re.compile(r"NC_[0-9]+\.[0-9]+:g\." + CHANGE)),
)
DESCRIPTION = re.compile(r":([cn])\.(.+)$")
BASES = re.compile(r"[ACGT]+")


class ValidatorError(Exception):
    pass


class Unreachable(Exception):
    pass


def form_of(question):
    """The name of the form a question has, or None when it has none of the
    three and so may not be sent."""
    for name, pattern in FORMS:
        if pattern.fullmatch(question):
            return name
    return None


def question_for(row, rules):
    """(question, None) or (None, key of the reason nothing is asked), in the
    order of the targeted pipeline. row: the cells named in READS."""
    def cell(name):
        text = str(row.get(name, "")).strip()
        return "" if rules.is_missing(text) else text

    coding = cell("HGVSc")
    if not coding:
        return None, "no_hgvsc"
    found = DESCRIPTION.search(coding)
    if found and found.group(1) == "n":
        return None, "noncoding_transcript"
    if found and cell("MANE_SELECT"):
        question = "%s:c.%s" % (cell("MANE_SELECT"), found.group(2))
        if form_of(question):
            return question, None
    chromosome = cell("Chr")
    if chromosome.startswith("chr"):
        chromosome = chromosome[3:]
    reference, alternate = cell("Ref").upper(), cell("Alt").upper()
    if chromosome and cell("Start") and BASES.fullmatch(reference) \
            and BASES.fullmatch(alternate):
        question = "%s-%s-%s-%s" % (chromosome, cell("Start"), reference, alternate)
        if form_of(question):
            return question, None
    genomic = cell("HGVSg")
    if genomic.startswith("NC_") and form_of(genomic):
        return genomic, None
    return None, "no_query_form"


def http_get(url, timeout):
    """(status, headers, text) of one GET; Unreachable when no answer came."""
    request = urllib.request.Request(
        url, headers={"User-Agent": AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.status, dict(answer.headers), \
                answer.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers or {}), ""
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise Unreachable(type(getattr(error, "reason", error)).__name__)


def without_version(description):
    """A description with the version of its accession taken off."""
    parts = description.split(":")
    return ":".join([parts[0].split(".")[0]] + parts[1:])


def version_of(description):
    """The version of the accession of a description, 0 when it has none."""
    accession = description.split(":")[0]
    last = accession.rsplit(".", 1)[-1] if "." in accession else ""
    return int(last) if last.isdigit() else 0


def describe(answer, question, rules):
    """What an answer says about a question: a dict with the fields coding,
    protein, genomic, transcript, exon, valid, warnings, entries (whether
    the answer holds any entry at all) and nothing (whether it names no
    transcript of the set asked: no entry, or the flag for a place between
    genes). Empty text where the answer holds nothing."""
    out = dict.fromkeys(ANSWER_FIELDS, "")
    out.update(valid=False, warnings="", entries=False, nothing=True)
    flag = str(answer.get("flag", ""))
    names = [name for name in answer if name not in ("flag", "metadata")]
    if not names:
        out["warnings"] = rules.value(WARNING, "no_result").format(flag=flag)
        return out
    out["entries"] = True
    if flag == rules.value(RULE, "flag_intergenic"):
        out["warnings"] = rules.value(WARNING, "intergenic")
        return out
    out["nothing"] = False
    entries = [answer[name] for name in names if isinstance(answer[name], dict)]
    asked_on = question.split(":")[0].split(".")[0] if ":" in question else ""
    chosen = None
    for entry in entries:
        notes = entry.get("annotations")
        if isinstance(notes, dict) and notes.get("mane_select") is True \
                and entry.get("hgvs_transcript_variant"):
            chosen = entry
            break
    if chosen is None and asked_on:
        for entry in entries:
            theirs = str(entry.get("hgvs_transcript_variant") or "")
            if ":" in theirs and theirs.split(":")[0].split(".")[0] == asked_on:
                chosen = entry
                break
    if chosen is None:
        # the first entry with a description, as the targeted pipeline; when
        # the answer holds that transcript in several versions, the newest
        described = [e for e in entries if e.get("hgvs_transcript_variant")]
        if described:
            first = without_version(str(described[0]["hgvs_transcript_variant"])).split(":")[0]
            same = [e for e in described
                    if without_version(str(e["hgvs_transcript_variant"])).split(":")[0] == first]
            chosen = max(same, key=lambda e: version_of(str(e["hgvs_transcript_variant"])))
    warnings = []
    if chosen is None:
        for entry in entries:
            warnings.extend(str(w) for w in entry.get("validation_warnings") or [])
        out["warnings"] = "; ".join(warnings) or \
            rules.value(WARNING, "no_match").format(flag=flag)
        return out
    coding = str(chosen.get("hgvs_transcript_variant") or "")
    out["coding"] = coding
    out["transcript"] = coding.split(":")[0] if ":" in coding else ""
    protein = chosen.get("hgvs_predicted_protein_consequence")
    if isinstance(protein, dict):
        out["protein"] = str(protein.get("tlr") or protein.get("slr") or "")
    loci = chosen.get("primary_assembly_loci")
    place = loci.get(rules.value(RULE, "genome").lower()) if isinstance(loci, dict) else None
    if isinstance(place, dict):
        out["genomic"] = str(place.get("hgvs_genomic_description") or "")
    exons = chosen.get("variant_exonic_positions")
    if isinstance(exons, dict) and exons:
        accession = out["genomic"].split(":")[0] if out["genomic"] else ""
        span = exons.get(accession)
        if span is None:
            span = next(iter(exons.values()))
        if isinstance(span, dict):
            first = str(span.get("start_exon", "") or "").strip()
            last = str(span.get("end_exon", "") or "").strip()
            if first and last:
                out["exon"] = first if first == last else first + "-" + last
            elif first:
                out["exon"] = first
    warnings.extend(str(w) for w in chosen.get("validation_warnings") or [])
    # only a question that names a transcript can be corrected or answered on
    # another version of it (the targeted pipeline says "corrected" of a
    # genomic description too)
    if coding and form_of(question) == FORMS[0][0] and coding != question:
        if without_version(question) != without_version(coding):
            warnings.insert(0, rules.value(WARNING, "corrected").format(
                query=question, answer=coding))
        elif question.split(":")[0] != coding.split(":")[0]:
            warnings.insert(0, rules.value(WARNING, "transcript_version").format(
                query=question.split(":")[0], answer=coding.split(":")[0]))
    out["valid"] = True
    out["warnings"] = "; ".join(warnings)
    return out


class Validator:
    """Puts questions to the service, through the cache, at its pace."""

    def __init__(self, rules, endpoint, cache, offline=False, get=http_get,
                 sleep=time.sleep, today=None):
        self.rules = rules
        self.base = str(endpoint).rstrip("/")
        self.root = Path(cache) / SERVICE
        self.offline = offline
        self.get = get
        self.sleep = sleep
        self.today = today or datetime.date.today().isoformat()
        self.genome = rules.value(RULE, "genome")
        self.select = rules.value(RULE, "select")
        self.second = rules.value(RULE, "select_when_no_entry")
        self.timeout = rules.number(RULE, "timeout_s")
        self.interval = rules.number(RULE, "pause_s")
        self.waits = {key: [float(v) for v in rules.values(RULE, key)]
                      for key in ("wait_too_many_requests_s", "wait_server_error_s",
                                  "wait_unreachable_s")}
        self.failures_max = rules.integer(RULE, "failures_in_a_row_max")
        self.assessed_word = rules.values("missing", "prefix")[0]
        self.failures = 0
        self.requests = 0
        self.asked = 0
        self.from_cache = 0
        self.put_again = 0
        self.version = ""
        self.vvta = ""
        self.down = None
        if offline:
            self.down = "offline and not in the cache"
        else:
            self._hello()
        self.folder = self._folder()

    # -- the service -----------------------------------------------------
    def _send(self, url):
        self.requests += 1
        try:
            return self.get(url, self.timeout)
        finally:
            if self.interval > 0:
                self.sleep(self.interval)

    def _hello(self):
        """The versions of the service, which name the folder of the cache."""
        url = "%s/hello/?content-type=application/json" % self.base
        try:
            status, _, text = self._send(url)
            if status != 200:
                raise Unreachable("HTTP %d" % status)
            data = json.loads(text).get("metadata") or {}
        except (Unreachable, ValueError, AttributeError) as error:
            self.down = "%s could not be reached (%s)" % (
                SERVICE, str(error) or type(error).__name__)
            return
        self.version = str(data.get("variantvalidator_version") or "")
        self.vvta = str(data.get("vvta_version") or "")

    def _folder(self):
        """The folder of the cache for the service's version; when the
        service could not be asked, the folder written last."""
        if self.version:
            name = "_".join(part for part in (self.version, self.vvta) if part)
            return self.root / re.sub(r"[^A-Za-z0-9._+-]", "_", name)
        known = sorted((d for d in self.root.glob("*") if d.is_dir()),
                       key=lambda d: d.stat().st_mtime)
        return known[-1] if known else None

    def address(self, question, select):
        """The address of one question. Refuses a string that has none of
        the three forms."""
        if form_of(question) is None:
            raise ValidatorError("a question that may not be sent was built")
        return "%s/VariantValidator/variantvalidator/%s/%s/%s?content-type=application/json" % (
            self.base, self.genome, urllib.parse.quote(question, safe=""), select)

    def fetch(self, question, select):
        """(answer, error, whether the error will come again for this
        question): the retry rules of the targeted pipeline."""
        url = self.address(question, select)
        tried = {"wait_too_many_requests_s": 0, "wait_server_error_s": 0,
                 "wait_unreachable_s": 0}

        def again(kind):
            waits = self.waits[kind]
            if tried[kind] >= len(waits):
                return False
            self.sleep(waits[tried[kind]])
            tried[kind] += 1
            return True

        while True:
            try:
                status, headers, text = self._send(url)
            except Unreachable as error:
                if again("wait_unreachable_s"):
                    continue
                return None, "%s after %d retries" % (
                    error, tried["wait_unreachable_s"]), False
            if status == 429:
                kind = "wait_too_many_requests_s"
                if tried[kind] >= len(self.waits[kind]):
                    return None, "rate limited (HTTP 429) after %d backoffs" % tried[kind], False
                wait = self.waits[kind][tried[kind]]
                stated = {k.lower(): v for k, v in headers.items()}.get("retry-after")
                try:
                    wait = max(wait, int(float(stated))) if stated else wait
                except ValueError:
                    pass
                self.sleep(wait)
                tried[kind] += 1
                continue
            if 400 <= status < 500:
                return None, "HTTP %d for %s" % (status, question), True
            if status >= 500:
                if again("wait_server_error_s"):
                    continue
                return None, "HTTP %d after %d retries" % (
                    status, tried["wait_server_error_s"]), False
            try:
                answer = json.loads(text)
            except ValueError:
                return None, "invalid JSON response", False
            if not isinstance(answer, dict):
                return None, "invalid JSON response", False
            return answer, "", False

    # -- the cache -------------------------------------------------------
    def _file(self, question, select):
        if self.folder is None:
            return None
        key = hashlib.sha1(("%s|%s|%s" % (self.genome, question, select)).encode()).hexdigest()
        return self.folder / ("q_%s.json" % key)

    def _stored(self, question, select):
        path = self._file(question, select)
        if path is None or not path.is_file():
            return None
        try:
            stored = json.loads(path.read_text())
        except (ValueError, OSError):
            return None
        return stored if isinstance(stored, dict) else None

    def _store(self, question, select, **what):
        path = self._file(question, select)
        if path is None:
            return
        record = {"service": SERVICE, "version": self.version, "vvta": self.vvta,
                  "question": question, "select": select, "retrieved": self.today}
        record.update(what)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".%d.tmp" % os.getpid())
        part.write_text(json.dumps(record))
        part.replace(path)

    # -- one question ----------------------------------------------------
    def _blank(self):
        out = dict.fromkeys(ANSWER_FIELDS, "")
        out.update(valid=False, warnings="", version=self.version, vvta=self.vvta,
                   cached=False, assessed=True)
        return out

    def _not_assessed(self, reason, warning=""):
        text = "%s: %s" % (self.assessed_word, reason)
        out = self._blank()
        for field in ANSWER_FIELDS + ("valid",):
            out[field] = text
        out["warnings"] = warning or text
        out["assessed"] = False
        if not self.version:
            out["version"] = out["vvta"] = text
        return out

    def ask(self, question, select=None):
        """The ten cells for one question, as text or True and False; a
        field without a value is empty text."""
        select = select or self.select
        error_text = self.rules.value(WARNING, "api_error")
        stored = self._stored(question, select)
        out = self._blank()
        if stored is not None:
            self.from_cache += 1
            out["cached"] = True
            out["version"] = str(stored.get("version") or out["version"])
            out["vvta"] = str(stored.get("vvta") or out["vvta"])
            if "error" in stored:
                out["warnings"] = self.rules.value(WARNING, "from_cache").format(
                    text=error_text.format(reason=stored["error"]))
                return out
            answer = stored.get("answer") or {}
        else:
            if self.down:
                return self._not_assessed(self.down)
            if self.failures >= self.failures_max:
                return self._not_assessed(
                    "%s could not be reached (%d requests in a row failed)"
                    % (SERVICE, self.failures_max))
            answer, error, comes_again = self.fetch(question, select)
            self.asked += 1
            if answer is None:
                if comes_again:
                    self.failures = 0
                    self._store(question, select, error=error)
                    out["warnings"] = error_text.format(reason=error)
                    return out
                self.failures += 1
                return self._not_assessed(
                    "%s gave no answer (%s)" % (SERVICE, error),
                    warning=error_text.format(reason=error))
            self.failures = 0
            self._store(question, select, answer=answer)
        stated = answer.get("metadata") if isinstance(answer, dict) else None
        if isinstance(stated, dict):
            out["version"] = str(stated.get("variantvalidator_version") or out["version"])
            out["vvta"] = str(stated.get("vvta_version") or out["vvta"])
        found = describe(answer, question, self.rules)
        for field in ANSWER_FIELDS + ("valid", "warnings"):
            out[field] = found[field]
        if not found["nothing"] or select == self.second:
            return out
        # no transcript of the first set: the same question for the second
        self.put_again += 1
        wider = self.ask(question, self.second)
        if not wider["assessed"]:
            return wider
        both = out["cached"] and wider["cached"]
        if wider["valid"] is True:
            said = self.rules.value(WARNING, "second_set").format(
                first=select, second=self.second)
            wider["warnings"] = "; ".join(t for t in (said, wider["warnings"]) if t)
            wider["cached"] = both
            return wider
        # the second set names none either: the words of the first answer,
        # and those of the second where they say something else
        if wider["warnings"] and wider["warnings"] != out["warnings"]:
            out["warnings"] = "; ".join(t for t in (out["warnings"], wider["warnings"]) if t)
        out["cached"] = both
        return out


class Result:
    """What the step did, for the table of its requests."""


def name_rows(rows, rules, validator):
    """rows: list of dicts with the cells named in READS. Returns (the
    results, one per row, and a Result with the counts)."""
    result = Result()
    result.rows = len(rows)
    result.not_asked = {}
    result.by_form = {}
    questions, asked_for = {}, []
    for row in rows:
        question, reason = question_for(row, rules)
        asked_for.append((question, reason))
        if question is None:
            result.not_asked[reason] = result.not_asked.get(reason, 0) + 1
        elif question not in questions:
            questions[question] = None
            form = form_of(question)
            result.by_form[form] = result.by_form.get(form, 0) + 1
    for question in questions:
        questions[question] = validator.ask(question)
    result.questions = len(questions)
    cells = []
    for question, reason in asked_for:
        if question is None:
            blank = validator._blank()
            blank["warnings"] = rules.value(WARNING, "not_queried").format(
                reason=rules.value(REASON, reason))
            cells.append(blank)
        else:
            cells.append(questions[question])
    result.valid = sum(1 for c in cells if c["valid"] is True)
    result.not_assessed = sum(1 for c in cells if not c["assessed"])
    for key in ("corrected", "transcript_version", "second_set"):
        word = rules.value(WARNING, key).split(":")[0]
        setattr(result, key, sum(1 for c in cells
                                 if str(c["warnings"]).startswith(word + ":")))
    result.requests = validator.requests
    result.asked = validator.asked
    result.from_cache = validator.from_cache
    result.put_again = validator.put_again
    return cells, result


def text_of(value, rules):
    """A cell: the words of the rules for True and False, the missing word
    for no value."""
    if value is True:
        return rules.value(RULE, "yes")
    if value is False:
        return rules.value(RULE, "no")
    text = str(value).replace("\t", " ").replace("\n", " ").strip()
    return text or rules.value("missing", "value")


def write_table(args, head, header, lines, cells, rules, columns, said):
    """The table with the new columns, in the clinical order."""
    new = columns.written_by(STEP, TABLE)
    order = new_header(header, new, columns.order(TABLE))
    place = {name: number for number, name in enumerate(header)}
    with open(args.out, "w") as out:
        for line in head:
            out.write(line + "\n")
        out.write(HEAD + said + "\n")
        out.write("\t".join(order) + "\n")
        for row, found in zip(lines, cells):
            written = {name: text_of(found[WRITTEN[name]], rules) for name in new}
            out.write("\t".join(written[name] if name in written else row[place[name]]
                                for name in order) + "\n")


def write_report(args, result, rules):
    items = [("rows of the clinical table", result.rows)]
    for key in rules.keys(REASON):
        items.append(("rows not asked: %s" % rules.value(REASON, key),
                      result.not_asked.get(key, 0)))
    items.append(("questions, each put once", result.questions))
    for name, _ in FORMS:
        items.append(("questions by %s" % name, result.by_form.get(name, 0)))
    items += [("questions put again for the second transcript set", result.put_again),
              ("answers read from the cache", result.from_cache),
              ("questions put to the service", result.asked),
              ("requests sent, with those repeated", result.requests),
              ("rows with a description of the service", result.valid),
              ("rows described for the second transcript set", result.second_set),
              ("rows the service corrected", result.corrected),
              ("rows on another version of the transcript", result.transcript_version),
              ("rows not assessed", result.not_assessed)]
    with open(args.out_report, "w") as out:
        out.write("item\trows\n")
        for item, number in items:
            out.write("%s\t%d\n" % (item, number))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, help="the clinical table of the filter step")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--columns", required=True)
    ap.add_argument("--cache", required=True, help="root of the shared cache")
    ap.add_argument("--out", required=True)
    ap.add_argument("--out-report", required=True)
    ap.add_argument("--endpoint", help="address of the service, in place of the rules row")
    ap.add_argument("--offline", action="store_true", help="read the cache only; no network")
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        columns = Columns(args.columns)
        new = columns.written_by(STEP, TABLE)
        if set(new) != set(WRITTEN):
            raise ValidatorError(
                "the column table gives the step %s the columns %s; this script writes %s"
                % (STEP, ", ".join(new), ", ".join(sorted(WRITTEN))))
        head, header, handle = data_lines(args.table)
        with handle:
            absent = [name for name in READS if name not in header]
            if absent:
                raise ValidatorError("%s has no column %s" % (args.table, ", ".join(absent)))
            lines = []
            for number, raw in enumerate(handle, start=1):
                cells = raw.rstrip("\n").split("\t")
                if len(cells) != len(header):
                    raise ValidatorError("%s: row %d has %d cells, the header has %d"
                                         % (args.table, number, len(cells), len(header)))
                lines.append(cells)
        rows = [{name: cells[header.index(name)] for name in READS} for cells in lines]
        endpoint = args.endpoint or rules.value(RULE, "endpoint")
        validator = Validator(rules, endpoint, args.cache, offline=args.offline)
        found, result = name_rows(rows, rules, validator)
        versions = "%s %s, transcript archive %s" % (
            SERVICE, validator.version or "version unknown", validator.vvta or "unknown")
        said = ("small_variant_validator.py %s; %s; asked on %s%s; %d rows, %d questions, "
                "%d answers from the cache, %d rows not assessed; only a transcript with "
                "its coding change, or chromosome, position and alleles, or a genomic "
                "description is sent"
                % (__version__, versions, validator.today,
                   " (offline: cache only)" if args.offline else "", result.rows,
                   result.questions, result.from_cache, result.not_assessed))
        write_table(args, head, header, lines, found, rules, columns, said)
        write_report(args, result, rules)
    except (AssetError, FilterError, ValidatorError, OSError) as error:
        sys.stderr.write("small_variant_validator: ERROR: %s\n" % error)
        return 1
    sys.stderr.write("small_variant_validator: %s\n" % said)
    if validator.down and not args.offline:
        sys.stderr.write("small_variant_validator: %s; rows not in the cache read "
                         "'%s'\n" % (validator.down, validator.assessed_word))
    return 0


if __name__ == "__main__":
    sys.exit(main())
