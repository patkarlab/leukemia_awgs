#!/usr/bin/env python3
"""
test_small_variant_names.py

Tests the two steps that follow the filter on the clinical small-variant
table: bin/small_variant_validator.py (VariantValidator's names) and
bin/small_variant_oncovi.py (OncoVI's points), with their modules and the
table that says what OncoVI's sheet is filled from.

Every gene, transcript, position, answer and sample is made up. No patient
data, and no request leaves this machine: the service is a stand-in that
listens on this machine only, and OncoVI is a stand-in script written here.

VariantValidator
----------------
  1. what is asked                    the six cases, in the order of the
                                      targeted pipeline
  2. what may be sent                 the three forms, and nothing else; the
                                      address is not built for another
                                      string
  3. reading an answer                which entry is taken, and which
                                      version of it; each field; the words
                                      of each warning; when an answer names
                                      nothing
  4. the retry rules                  too many requests, server error, no
                                      answer, a wrong question; the pause
                                      after every request
  5. a service that stays silent      after the number of the rules the rest
                                      is not asked
  6. the step, against the stand-in   every cell of every row, with the
                                      second transcript set after an answer
                                      that names nothing; what the stand-in
                                      was sent
  7. the cache                        a second run asks only what failed; a
                                      wrong question is read back; offline
                                      sends nothing; a service that is down
                                      does not fail the step
  8. the table                        clinical order, no empty cell, head
                                      lines, the table of requests
  9. the script stops                 other columns in the column table, a
                                      column it reads is missing, a row of
                                      another width
 10. the rules                        the second transcript set differs
                                      from the targeted pipeline's; two
                                      rows that pipeline does not have
OncoVI
------
 11. the input table                  OncoVI's columns; where the targeted
                                      pipeline differs; what is refused
 12. the sheet                        "chr" taken off, a cell without a
                                      value empty
 13. the step, against the stand-in   scored rows; a row the tool stops on;
                                      a row it leaves out; rows with one
                                      key; a row without a position
 14. the table                        three columns at their places, no
                                      empty cell, no row lost
 15. total failure                    the step fails when the tool stops on
                                      every row; an empty table is written
                                      as it is
Both
----
 16. columns and scripts              every column the column table gives to
                                      the two steps is named in its script
 17. the modules                      call the scripts with their tables,
                                      name the scripts they import, compare
                                      the rows, have a stub

The OncoVI checks need an interpreter with pandas and openpyxl: the one
running the test, or $ONCOVI_PYTHON, or params.conda_oncovi of
nextflow.config. Without one they are reported as not run.
"""

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
ASSETS = REPO / "assets"
RULES = ASSETS / "small_variant_rules.tsv"
COLUMNS = ASSETS / "small_variant_columns.tsv"
ONCOVI_INPUT = ASSETS / "small_variant_oncovi_input.tsv"
VALIDATOR = BIN / "small_variant_validator.py"
ONCOVI = BIN / "small_variant_oncovi.py"
MODULES = REPO / "modules" / "local"

sys.path.insert(0, str(BIN))
import small_variant_oncovi as oncovi_script  # noqa: E402
import small_variant_validator as names  # noqa: E402
from small_variant_assets import Columns, Rules, read_table  # noqa: E402

SAMPLE = "MADEUP_SAMPLE_LABEL_7"
VERSION, ARCHIVE = "9.9.9", "vvta_made_up"
SECOND_SET = ("SECOND_SET: no transcript of the set mane_select here; described for the "
              "set refseq_select")
PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def run(command, python=sys.executable, env=None):
    return subprocess.run([python] + [str(c) for c in command], capture_output=True,
                          text=True, env=env)


def read(path):
    """(head lines, rows as dicts, names) of a table."""
    lines = Path(path).read_text().split("\n")
    head = [line for line in lines if line.startswith("# ")]
    body = [line for line in lines if line and not line.startswith("# ")]
    header = body[0].split("\t")
    return head, [dict(zip(header, line.split("\t"))) for line in body[1:]], header


def write(path, header, rows, head=()):
    with open(path, "w") as out:
        for line in head:
            out.write(line + "\n")
        out.write("\t".join(header) + "\n")
        for row in rows:
            out.write("\t".join(str(row[name]) for name in header) + "\n")


# ------------------------------------------------------- made-up answers --

def entry(coding, protein="NP_000001.1:p.(Ala10Val)", genomic="NC_000009.12:g.1000A>G",
          mane=True, exons=None, warnings=(), short=None):
    consequence = {"tlr": protein, "slr": short or "NP_000001.1:p.(A10V)"}
    return {"hgvs_transcript_variant": coding,
            "hgvs_predicted_protein_consequence": consequence,
            "primary_assembly_loci": {"grch38": {"hgvs_genomic_description": genomic}},
            "annotations": {"mane_select": mane},
            "variant_exonic_positions":
                exons if exons is not None
                else {genomic.split(":")[0]: {"start_exon": "3", "end_exon": "3"}},
            "validation_warnings": list(warnings)}


def answer(*entries, flag="gene_variant"):
    out = {"flag": flag, "metadata": {"variantvalidator_version": VERSION,
                                      "variantvalidator_hgvs_version": "0.0.1",
                                      "vvta_version": ARCHIVE}}
    for number, one in enumerate(entries):
        out[one["hgvs_transcript_variant"] or "entry_%d" % number] = one
    return out


# what the stand-in service answers: (question, transcript set) -> a list of
# (status, body, headers), one per request; the last is given again
SERVICE = {
    ("NM_000001.1:c.100A>G", "mane_select"):
        [(200, answer(entry("NM_000001.1:c.100A>G")), {})],
    ("NM_000002.3:c.200del", "mane_select"):
        [(200, answer(entry("NM_000002.4:c.200del", genomic="NC_000009.12:g.2000del")), {})],
    ("NM_000003.1:c.300_301insA", "mane_select"):
        [(200, answer(entry("NM_000003.1:c.301dup", genomic="NC_000009.12:g.3000dup",
                            exons={"NC_000009.11": {"start_exon": "9", "end_exon": "9"},
                                   "NC_000009.12": {"start_exon": "4", "end_exon": "5"}},
                            warnings=["a made-up warning", "and a second"])), {})],
    ("9-4000-C-T", "mane_select"): [(200, {"flag": "empty_result", "metadata": {}}, {})],
    ("9-4000-C-T", "refseq_select"):
        [(200, answer(entry("", mane=False), entry("NR_000004.2:c.400C>T", mane=False,
                                                    protein="", short="NP_000004.1:p.(R4C)",
                                                    genomic="NC_000009.12:g.4000C>T",
                                                    exons={"NC_000001.1": {"start_exon": "2i"}})),
          {})],
    ("NC_000009.12:g.7000A>G", "mane_select"):
        [(200, answer(entry(""), flag="intergenic"), {})],
    ("NC_000009.12:g.7000A>G", "refseq_select"):
        [(200, answer(entry(""), flag="intergenic"), {})],
    # no transcript of the first set here, one of the second in three versions
    ("9-12000-A-G", "mane_select"):
        [(200, answer(entry(""), flag="intergenic"), {})],
    ("9-12000-A-G", "refseq_select"):
        [(200, answer(*[entry("NM_000012.%d:c.4A>G" % version, mane=False,
                              genomic="NC_000009.12:g.12000A>G",
                              warnings=[] if version == 3 else ["a newer version exists"])
                        for version in (1, 2, 3)]), {})],
    # no transcript of the first set here, and the second set is refused
    ("9-13000-A-G", "mane_select"):
        [(200, answer(entry(""), flag="intergenic"), {})],
    ("9-13000-A-G", "refseq_select"): [(404, {"Not Found": "made up"}, {})],
    ("NM_000009.1:c.900A>G", "mane_select"): [(400, {}, {})],
    ("NM_000010.1:c.1000A>G", "mane_select"): [(500, {}, {})],
    ("NM_000011.1:c.1100A>G", "mane_select"):
        [(429, {}, {"Retry-After": "0"}),
         (200, answer(entry("NM_000011.1:c.1100A>G", genomic="NC_000009.12:g.11000A>G")), {})],
}


class StandIn(BaseHTTPRequestHandler):
    seen = []          # every path asked, in order
    served = {}        # (question, set) -> requests so far

    def log_message(self, *args):
        pass

    def do_GET(self):
        StandIn.seen.append(self.path)
        path = self.path.split("?")[0]
        if path == "/hello/":
            status, body, headers = 200, answer(), {}
        else:
            parts = path.split("/")
            key = (urllib.parse.unquote(parts[-2]), parts[-1])
            script = SERVICE.get(key, [(200, {"flag": "empty_result"}, {})])
            turn = StandIn.served.get(key, 0)
            StandIn.served[key] = turn + 1
            status, body, headers = script[min(turn, len(script) - 1)]
        text = json.dumps(body).encode()
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)


def questions_seen():
    """[(question, transcript set)] of the requests that were questions."""
    out = []
    for path in StandIn.seen:
        parts = path.split("?")[0].split("/")
        if "variantvalidator" in parts:
            out.append((urllib.parse.unquote(parts[-2]), parts[-1]))
    return out


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def quick_rules(path):
    """The rules with every pause and wait at nothing, for runs against the
    stand-in."""
    out = []
    for line in RULES.read_text().split("\n"):
        cells = line.split("\t")
        if len(cells) == 5 and cells[0] == "variantvalidator" \
                and (cells[1] == "pause_s" or cells[1].startswith("wait_")):
            cells[2] = "0"
        out.append("\t".join(cells))
    Path(path).write_text("\n".join(out))
    return path


# ---------------------------------------------------- the made-up tables --

def clinical_header(columns, later=()):
    """The columns the clinical table has when it reaches a step: those of
    the all-rows table, with two made-up columns where the groups of the
    callers and of the sources stand, and the columns of the steps before."""
    header = []
    for name in columns.order("all_rows"):
        if name.startswith("{caller}"):
            header.append("madeupcaller_AF")
        elif name.startswith("{source}"):
            header += ["gnomade_AF", "gnomade_AF_afr", "gnomade_AF_eas", "gnomade_AF_nfe",
                       "gnomade_AF_amr", "gnomade_AF_sas", "gnomadg_AF", "gnomadg_AF_afr",
                       "gnomadg_AF_eas", "gnomadg_AF_nfe", "gnomadg_AF_amr", "gnomadg_AF_sas",
                       "clinvar_CLNREVSTAT"]
        else:
            header.append(name)
    return header + list(later)


def expected_order(columns, header, new):
    """The clinical order of the column table for these columns; a column
    the column table does not name stays behind the one before it."""
    place = {name: number for number, name in enumerate(columns.order("clinical"))}
    ranked, last = [], -1
    for index, name in enumerate(header):
        last = place.get(name, last)
        ranked.append((last, 0, index, name))
    ranked += [(place[name], 1, index, name) for index, name in enumerate(new)]
    return [item[3] for item in sorted(ranked)]


def variant_rows(header):
    def row(start, ref, alt, coding, mane, genomic=".", gene="GENEAA"):
        out = dict.fromkeys(header, ".")
        out.update(Sample=SAMPLE, Chr="chr9", Start=str(start), End=str(start), Ref=ref,
                   Alt=alt, Gene=gene, HGVSc=coding, MANE_SELECT=mane, HGVSg=genomic,
                   Filter="PASS")
        return out
    return [
        row(1000, "A", "G", "ENST00000000001.1:c.100A>G", "NM_000001.1"),
        row(1000, "A", "G", "ENST00000000001.1:c.100A>G", "NM_000001.1", gene="GENEAB"),
        row(2000, "AT", "A", "ENST00000000002.1:c.200del", "NM_000002.3"),
        row(3000, "C", "CA", "ENST00000000003.1:c.300_301insA", "NM_000003.1"),
        row(4000, "C", "T", "ENST00000000004.1:c.400C>T", "."),
        row(5000, "A", "G", ".", "NM_000005.1"),
        row(6000, "A", "G", "ENST00000000006.1:n.50A>G", "NM_000006.1"),
        row(7000, "A", "<DUP>", "ENST00000000007.1:c.700A>G", ".", "NC_000009.12:g.7000A>G"),
        row(8000, "AT", "-", "ENST00000000008.1:c.800del", "not assessed: made up",
            "chr9:g.8000del"),
        row(9000, "A", "G", "ENST00000000009.1:c.900A>G", "NM_000009.1"),
        row(10000, "A", "G", "ENST00000000010.1:c.1000A>G", "NM_000010.1"),
        row(11000, "A", "G", "ENST00000000011.1:c.1100A>G", "NM_000011.1"),
        row(12000, "A", "G", "ENST00000000012.1:c.4A>G", "."),
        row(13000, "A", "G", "ENST00000000013.1:c.5A>G", "."),
    ]


STAND_IN_TOOL = '''
import argparse, json, os
import pandas as pd
ap = argparse.ArgumentParser()
ap.add_argument("-i"); ap.add_argument("-r"); ap.add_argument("-d")
a = ap.parse_args()
frame = pd.read_excel(a.i, dtype=str).fillna("")
out = os.path.join(os.path.dirname(os.path.abspath(a.i)), a.d + "_OncoVI")
os.makedirs(out, exist_ok=True)
rows = []
for _, r in frame.iterrows():
    if r["SYMBOL"] == "GENESTOP":
        raise KeyError("stand-in cannot read " + r["SYMBOL"])
    if os.environ.get("STAND_IN_SHEETS"):
        with open(os.environ["STAND_IN_SHEETS"], "a") as fh:
            fh.write(json.dumps(dict(r)) + "\\n")
    if r["SYMBOL"] == "GENESKIP":
        continue
    rows.append({"Points": len(r["ALT"]) + 3,
                 "Classification": "" if r["SYMBOL"] == "GENENOCLASS" else "VUS",
                 "Criteria": "OP4,OM2",
                 "new_identifier": "_".join([r["CHROM"], r["POS"], r["REF"], r["ALT"]])})
pd.DataFrame(rows, columns=["Points", "Classification", "Criteria", "new_identifier"]).to_csv(
    os.path.join(out, a.d + "_OncoVI_eval.csv"))
'''


def oncovi_python():
    wanted = [sys.executable, os.environ.get("ONCOVI_PYTHON", "")]
    found = re.search(r"conda_oncovi\s*=\s*'([^']+)'", (REPO / "nextflow.config").read_text())
    if found:
        wanted.append(found.group(1) + "/bin/python")
    for one in wanted:
        if one and Path(one).exists() and subprocess.run(
                [one, "-c", "import pandas, openpyxl"], capture_output=True).returncode == 0:
            return one
    return None


def main():
    rules = Rules(RULES)
    columns = Columns(COLUMNS)
    work = Path(tempfile.mkdtemp(prefix="names_test_"))

    # ---------------------------------------------------- 1 what is asked --
    def asked(**cells):
        row = {"Chr": "chr9", "Start": "1000", "Ref": "A", "Alt": "G", "HGVSc": ".",
               "MANE_SELECT": ".", "HGVSg": "."}
        row.update(cells)
        return names.question_for(row, rules)

    coding = "ENST00000000001.1:c.100A>G"
    check("1 what is asked: nothing without a coding description or on a non-coding "
          "transcript; the MANE Select transcript with the coding change; else chromosome "
          "without chr, position and alleles; else a genomic description on an NC_ accession; "
          "else nothing. A cell that reads as no value is no value",
          asked() == (None, "no_hgvsc")
          and asked(HGVSc="not assessed: made up") == (None, "no_hgvsc")
          and asked(HGVSc="ENST00000000001.1:n.50A>G", MANE_SELECT="NM_000001.1")
          == (None, "noncoding_transcript")
          and asked(HGVSc=coding, MANE_SELECT="NM_000001.1") == ("NM_000001.1:c.100A>G", None)
          and asked(HGVSc="ENST00000000001.1:c.-12+3_-12+4del", MANE_SELECT="NM_000001.1")
          == ("NM_000001.1:c.-12+3_-12+4del", None)
          and asked(HGVSc=coding) == ("9-1000-A-G", None)
          and asked(HGVSc=coding, Chr="chrX", Ref="at", Alt="a") == ("X-1000-AT-A", None)
          and asked(HGVSc=coding, MANE_SELECT="a transcript, badly written")
          == ("9-1000-A-G", None)
          and asked(HGVSc=coding, Alt="<DUP>", HGVSg="NC_000009.12:g.1000A>G")
          == ("NC_000009.12:g.1000A>G", None)
          and asked(HGVSc=coding, Alt="-", HGVSg="chr9:g.1000del") == (None, "no_query_form")
          and asked(HGVSc=coding, Start=".", HGVSg=".") == (None, "no_query_form"))

    # ------------------------------------------------- 2 what may be sent --
    silent = names.Validator(rules, "http://127.0.0.1:1", work / "nocache", offline=True)
    refused = [SAMPLE, "GENEAA", "NM_000001.1", "NM_000001.1:c.100A>G " + SAMPLE,
               "chr9-1000-A-G", "9-1000-A-N", "9-1000-A-G-" + SAMPLE, "/a/path/to/a.file",
               "NM_000001.1:c.100A>G/../x", "NC_000009.12:g.1000A>G&sample=x",
               "NM_000001:c.100A>G", "9:1000:A:G", ""]
    raised = 0
    for text in refused:
        try:
            silent.address(text, "mane_select")
        except names.ValidatorError:
            raised += 1
    built = silent.address("NM_000001.1:c.100A>G", "mane_select")
    check("2 what may be sent: a transcript with its coding change, chromosome with position "
          "and alleles, a genomic description; no other string has a form, and no address is "
          "built for one",
          [names.form_of(q) for q in ("NM_000001.1:c.100A>G", "9-1000-A-G", "X-5-AT-A",
                                      "NC_000009.12:g.1000A>G")]
          == ["transcript and coding change", "chromosome, position and alleles",
              "chromosome, position and alleles", "genomic description"]
          and all(names.form_of(text) is None for text in refused)
          and raised == len(refused)
          and built == "http://127.0.0.1:1/VariantValidator/variantvalidator/GRCh38/"
                       "NM_000001.1%3Ac.100A%3EG/mane_select?content-type=application/json",
          f"{raised} of {len(refused)} refused; {built}")

    # ------------------------------------------------- 3 reading an answer --
    def said(reply, question="NM_000001.1:c.100A>G"):
        return names.describe(reply, question, rules)

    plain = said(answer(entry("NM_000077.1:c.5A>G", mane=False),
                        entry("NM_000001.1:c.100A>G", mane=True)))
    by_transcript = said(answer(entry("NM_000077.1:c.5A>G", mane=False),
                                entry("NM_000001.7:c.100A>G", mane=False)))
    first = said(answer(entry("", mane=False), entry("NM_000077.1:c.5A>G", mane=False)),
                 question="9-1000-A-G")
    corrected = said(answer(entry("NM_000001.1:c.101dup", warnings=["w1", "w2"])),
                     question="NM_000001.1:c.100_101insA")
    exons = said(answer(entry("NM_000001.1:c.100A>G",
                              exons={"NC_000009.11": {"start_exon": "8", "end_exon": "8"},
                                     "NC_000009.12": {"start_exon": "4", "end_exon": "5"}})))
    other_exon = said(answer(entry("NM_000001.1:c.100A>G",
                                   exons={"NC_000001.1": {"start_exon": "2i"}})))
    short = said(answer(entry("NM_000001.1:c.100A>G", protein="", short="NP_000001.1:p.(A10V)")))
    newest = said(answer(entry("NM_000077.2:c.5A>G", mane=False),
                         entry("NM_000088.9:c.7A>G", mane=False),
                         entry("NM_000077.11:c.5A>G", mane=False),
                         entry("NM_000077.3:c.5A>G", mane=False)), question="9-1000-A-G")
    by_place = said(answer(entry("NM_000077.1:c.5A>G", mane=False)),
                    question="NC_000009.12:g.1000A>G")
    nothing = said({"flag": "empty_result", "metadata": {}})
    between = said(answer(entry(""), flag="intergenic"))
    no_match = said(answer(entry(""), entry("")))
    their_words = said(answer(entry("", warnings=["made-up reason"]), entry("")))
    check("3 reading an answer: the MANE Select entry before any other, then the entry on the "
          "transcript that was asked, then the first with a description, in its newest "
          "version when the answer holds several; every field; the exon by the accession of "
          "the genomic description, as one number or a span; the words for a corrected "
          "description and another transcript version, only for a question that names a "
          "transcript; the words for no entry, a place between genes and no description; an "
          "answer without an entry or with the flag for a place between genes names nothing",
          plain["coding"] == "NM_000001.1:c.100A>G" and plain["valid"] is True
          and plain["transcript"] == "NM_000001.1" and plain["warnings"] == ""
          and plain["protein"] == "NP_000001.1:p.(Ala10Val)"
          and plain["genomic"] == "NC_000009.12:g.1000A>G" and plain["exon"] == "3"
          and by_transcript["coding"] == "NM_000001.7:c.100A>G"
          and by_transcript["warnings"] == "TRANSCRIPT_VERSION: NM_000001.1 -> NM_000001.7"
          and first["coding"] == "NM_000077.1:c.5A>G" and first["warnings"] == ""
          and newest["coding"] == "NM_000077.11:c.5A>G" and newest["warnings"] == ""
          and by_place["coding"] == "NM_000077.1:c.5A>G" and by_place["warnings"] == ""
          and plain["nothing"] is False and no_match["nothing"] is False
          and nothing["nothing"] is True and between["nothing"] is True
          and corrected["warnings"] == "CORRECTED: NM_000001.1:c.100_101insA -> "
                                       "NM_000001.1:c.101dup; w1; w2"
          and exons["exon"] == "4-5" and other_exon["exon"] == "2i"
          and short["protein"] == "NP_000001.1:p.(A10V)"
          and nothing["valid"] is False and nothing["entries"] is False
          and nothing["warnings"] == "NO_RESULT: flag=empty_result"
          and between["valid"] is False and between["entries"] is True
          and between["warnings"] == "INTERGENIC: variant maps to intergenic region"
          and no_match["warnings"] == "NO_MATCH: flag=gene_variant" and no_match["valid"] is False
          and their_words["warnings"] == "made-up reason",
          f"{by_transcript['warnings']} | {corrected['warnings']} | {no_match['warnings']}")

    # ---------------------------------------------------- 4 the retry rules --
    def scripted(replies):
        """A service that gives these replies in turn (the last again), and
        the pauses it was given."""
        state = {"sent": [], "slept": [], "turn": 0}

        def get(url, timeout):
            state["sent"].append(url)
            if url.endswith("/hello/?content-type=application/json"):
                return 200, {}, json.dumps(answer())
            reply = replies[min(state["turn"], len(replies) - 1)]
            state["turn"] += 1
            if reply == "silence":
                raise names.Unreachable("TimeoutError")
            status, body, headers = reply
            return status, headers, body if isinstance(body, str) else json.dumps(body)

        def sleep(seconds):
            state["slept"].append(seconds)
        return state, get, sleep

    good = (200, answer(entry("NM_000001.1:c.100A>G")), {})
    outcomes = {}
    for label, replies in (
            ("too many, then an answer", [(429, {}, {}), (429, {}, {"Retry-After": "30"}), good]),
            ("too many, for ever", [(429, {}, {})]),
            ("server error, then an answer", [(500, {}, {}), (503, {}, {}), good]),
            ("server error, for ever", [(502, {}, {})]),
            ("silence, then an answer", ["silence", "silence", "silence", good]),
            ("silence, for ever", ["silence"]),
            ("a wrong question", [(400, {}, {})]),
            ("not JSON", [(200, "<html>", {})])):
        state, get, sleep = scripted(replies)
        one = names.Validator(rules, "http://stand.in", work / ("retry_" + label.replace(" ", "_")),
                              get=get, sleep=sleep)
        outcomes[label] = (one.ask("NM_000001.1:c.100A>G"), state)

    def cell(label, field):
        return outcomes[label][0][field]

    def waits(label):
        return [s for s in outcomes[label][1]["slept"]]

    check("4 the retry rules: after too many requests the waits of the rules, a longer wait "
          "the service states is kept, and after the last the row is not assessed; two more "
          "tries after a server error, three after no answer; a wrong question is not asked "
          "again and is an answer; one second after every request",
          cell("too many, then an answer", "valid") is True
          and waits("too many, then an answer") == [1.0, 1.0, 5.0, 1.0, 30.0, 1.0]
          and cell("too many, for ever", "valid")
          == "not assessed: VariantValidator gave no answer (rate limited (HTTP 429) after "
             "5 backoffs)"
          and cell("too many, for ever", "warnings")
          == "API_ERROR: rate limited (HTTP 429) after 5 backoffs"
          and waits("too many, for ever") == [1.0] + [1.0, 5.0, 1.0, 10.0, 1.0, 20.0, 1.0, 40.0,
                                                       1.0, 60.0, 1.0]
          and cell("server error, then an answer", "valid") is True
          and waits("server error, then an answer") == [1.0, 1.0, 10.0, 1.0, 20.0, 1.0]
          and cell("server error, for ever", "warnings") == "API_ERROR: HTTP 502 after 2 retries"
          and cell("server error, for ever", "coding").startswith("not assessed: ")
          and cell("silence, then an answer", "valid") is True
          and waits("silence, then an answer") == [1.0, 1.0, 5.0, 1.0, 10.0, 1.0, 20.0, 1.0]
          and cell("silence, for ever", "warnings") == "API_ERROR: TimeoutError after 3 retries"
          and len(outcomes["silence, for ever"][1]["sent"]) == 5
          and cell("a wrong question", "valid") is False
          and cell("a wrong question", "coding") == ""
          and cell("a wrong question", "warnings")
          == "API_ERROR: HTTP 400 for NM_000001.1:c.100A>G"
          and len(outcomes["a wrong question"][1]["sent"]) == 2
          and cell("not JSON", "warnings") == "API_ERROR: invalid JSON response"
          and cell("not JSON", "assessed") is False,
          f"{waits('too many, then an answer')} | {cell('too many, for ever', 'valid')} | "
          f"{cell('silence, for ever', 'warnings')}")

    # ------------------------------------------ 5 a service that stays silent --
    state, get, sleep = scripted(["silence"])
    quiet = names.Validator(rules, "http://stand.in", work / "quiet", get=get, sleep=sleep)
    seven = [quiet.ask("NM_00000%d.1:c.100A>G" % number) for number in range(1, 8)]
    check("5 a service that stays silent: after five questions in a row without an answer "
          "the rest is not asked and reads that the service could not be reached",
          len(state["sent"]) == 1 + 5 * 4
          and all(found["valid"].startswith("not assessed: VariantValidator gave no answer")
                  for found in seven[:5])
          and all(found["valid"] == "not assessed: VariantValidator could not be reached "
                                    "(5 requests in a row failed)" for found in seven[5:])
          and all(found["cached"] is False and found["assessed"] is False for found in seven),
          f"{len(state['sent'])} requests; {seven[6]['valid']}")

    # ------------------------------------- 6 the step, against the stand-in --
    header = clinical_header(columns)
    rows = variant_rows(header)
    table = work / (SAMPLE + ".small_variants.clinical.tsv")
    write(table, header, rows, head=["# a head line of the steps before"])
    quick = quick_rules(work / "rules_quick.tsv")
    server = HTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    endpoint = "http://127.0.0.1:%d" % server.server_port
    cache = work / "cache"

    def step(tag, *more, rules_file=quick, columns_file=COLUMNS, table_file=table):
        return run([VALIDATOR, "--table", table_file, "--rules", rules_file, "--columns",
                    columns_file, "--cache", cache, "--out", work / (tag + ".tsv"),
                    "--out-report", work / (tag + ".requests.tsv")] + list(more))

    done = step("first", "--endpoint", endpoint)
    first_seen = list(StandIn.seen)
    first_questions = questions_seen()
    _, named, named_header = read(work / "first.tsv") if done.returncode == 0 else ((), [], [])
    new = columns.written_by("VariantValidator", "clinical")

    def cells(row, *fields):
        return tuple(row[name] for name in fields)

    every = ("VV_HGVSc", "VV_HGVSp", "VV_HGVSg", "VV_Transcript", "VV_Exon", "VV_Valid",
             "VV_Warnings", "VV_Version", "VVTA_Version", "VV_Cached")
    no_answer = "not assessed: VariantValidator gave no answer (HTTP 500 after 2 retries)"
    expected = [
        ("NM_000001.1:c.100A>G", "NP_000001.1:p.(Ala10Val)", "NC_000009.12:g.1000A>G",
         "NM_000001.1", "3", "True", ".", VERSION, ARCHIVE, "False"),
        ("NM_000001.1:c.100A>G", "NP_000001.1:p.(Ala10Val)", "NC_000009.12:g.1000A>G",
         "NM_000001.1", "3", "True", ".", VERSION, ARCHIVE, "False"),
        ("NM_000002.4:c.200del", "NP_000001.1:p.(Ala10Val)", "NC_000009.12:g.2000del",
         "NM_000002.4", "3", "True", "TRANSCRIPT_VERSION: NM_000002.3 -> NM_000002.4",
         VERSION, ARCHIVE, "False"),
        ("NM_000003.1:c.301dup", "NP_000001.1:p.(Ala10Val)", "NC_000009.12:g.3000dup",
         "NM_000003.1", "4-5", "True",
         "CORRECTED: NM_000003.1:c.300_301insA -> NM_000003.1:c.301dup; a made-up warning; "
         "and a second", VERSION, ARCHIVE, "False"),
        ("NR_000004.2:c.400C>T", "NP_000004.1:p.(R4C)", "NC_000009.12:g.4000C>T",
         "NR_000004.2", "2i", "True", SECOND_SET, VERSION, ARCHIVE, "False"),
        (".", ".", ".", ".", ".", "False", "NOT_QUERIED: no_hgvsc", VERSION, ARCHIVE, "False"),
        (".", ".", ".", ".", ".", "False", "NOT_QUERIED: noncoding_transcript", VERSION,
         ARCHIVE, "False"),
        (".", ".", ".", ".", ".", "False", "INTERGENIC: variant maps to intergenic region",
         VERSION, ARCHIVE, "False"),
        (".", ".", ".", ".", ".", "False", "NOT_QUERIED: no_query_form", VERSION, ARCHIVE,
         "False"),
        (".", ".", ".", ".", ".", "False", "API_ERROR: HTTP 400 for NM_000009.1:c.900A>G",
         VERSION, ARCHIVE, "False"),
        (no_answer, no_answer, no_answer, no_answer, no_answer, no_answer,
         "API_ERROR: HTTP 500 after 2 retries", VERSION, ARCHIVE, "False"),
        ("NM_000011.1:c.1100A>G", "NP_000001.1:p.(Ala10Val)", "NC_000009.12:g.11000A>G",
         "NM_000011.1", "3", "True", ".", VERSION, ARCHIVE, "False"),
        ("NM_000012.3:c.4A>G", "NP_000001.1:p.(Ala10Val)", "NC_000009.12:g.12000A>G",
         "NM_000012.3", "3", "True", SECOND_SET, VERSION, ARCHIVE, "False"),
        (".", ".", ".", ".", ".", "False", "INTERGENIC: variant maps to intergenic region; "
         "API_ERROR: HTTP 404 for 9-13000-A-G", VERSION, ARCHIVE, "False"),
    ]
    got = [cells(row, *every) for row in named]
    wrong = [number for number, (a, b) in enumerate(zip(got, expected)) if a != b]
    check("6 the step against the stand-in: every cell of every row is as the answers say: "
          "a description, another transcript version, a corrected description with the "
          "service's warnings, an answer of the second transcript set after no entry and "
          "after the flag for a place between genes (the newest version, and the warning "
          "says the set), the three reasons a row is not asked, a place between genes in "
          "both sets, a second set that is refused, a wrong question, a service that does "
          "not answer, an answer after too many requests",
          done.returncode == 0 and len(got) == len(expected) and not wrong,
          f"exit {done.returncode}; rows that differ {wrong}; "
          f"{got[wrong[0]] if wrong else ''} {done.stderr.strip()[-200:]}")

    sent = [question for question, _ in first_questions]
    check("6 what the stand-in was sent: the versions first; each question once, however "
          "many rows share it; the second transcript set only after an answer that names no "
          "transcript; a question again only by the retry rules; every string of an allowed "
          "form; "
          "the sample label and the name of the table in no request",
          first_seen[0] == "/hello/?content-type=application/json"
          and first_questions == [
              ("NM_000001.1:c.100A>G", "mane_select"), ("NM_000002.3:c.200del", "mane_select"),
              ("NM_000003.1:c.300_301insA", "mane_select"), ("9-4000-C-T", "mane_select"),
              ("9-4000-C-T", "refseq_select"), ("NC_000009.12:g.7000A>G", "mane_select"),
              ("NC_000009.12:g.7000A>G", "refseq_select"),
              ("NM_000009.1:c.900A>G", "mane_select")]
          + [("NM_000010.1:c.1000A>G", "mane_select")] * 3
          + [("NM_000011.1:c.1100A>G", "mane_select")] * 2
          + [("9-12000-A-G", "mane_select"), ("9-12000-A-G", "refseq_select"),
             ("9-13000-A-G", "mane_select"), ("9-13000-A-G", "refseq_select")]
          and all(names.form_of(question) for question in sent)
          and not any(SAMPLE in urllib.parse.unquote(path) or "clinical" in path
                      or "GENEA" in path for path in first_seen),
          f"{len(first_seen)} requests: {first_questions}")

    # ---------------------------------------------------------- 7 the cache --
    folder = cache / "VariantValidator" / (VERSION + "_" + ARCHIVE)
    key = hashlib.sha1(b"GRCh38|NM_000001.1:c.100A>G|mane_select").hexdigest()
    stored = json.loads((folder / ("q_%s.json" % key)).read_text()) \
        if (folder / ("q_%s.json" % key)).is_file() else {}
    kept = sorted(p.name for p in folder.glob("*")) if folder.is_dir() else []
    del StandIn.seen[:]
    again = step("second", "--endpoint", endpoint)
    second_questions = questions_seen()
    _, second, _ = read(work / "second.tsv")
    del StandIn.seen[:]
    offline = step("offline", "--endpoint", endpoint, "--offline")
    offline_seen = list(StandIn.seen)
    _, off, _ = read(work / "offline.tsv")
    down = step("down", "--endpoint", "http://127.0.0.1:%d" % free_port())
    _, gone, _ = read(work / "down.tsv")
    nowhere = work / "empty_cache"
    cold = run([VALIDATOR, "--table", table, "--rules", quick, "--columns", COLUMNS, "--cache",
                nowhere, "--out", work / "cold.tsv", "--out-report", work / "cold.requests.tsv",
                "--endpoint", "http://127.0.0.1:%d" % free_port()])
    _, frozen, _ = read(work / "cold.tsv")
    check("7 the cache: an answer is kept under the service's version with its question and "
          "the day, and so is a wrong question; a second run asks only the question that got "
          "no answer and reads the rest back, the wrong question with the word for it; "
          "offline nothing is sent and what is not in the cache is not assessed; a service "
          "that is down fails no step: what is in the cache is read, the rest is not assessed, "
          "and without a cache every asked row is not assessed",
          stored.get("question") == "NM_000001.1:c.100A>G" and stored.get("select") == "mane_select"
          and stored.get("version") == VERSION and stored.get("vvta") == ARCHIVE
          and re.fullmatch(r"\d{4}-\d\d-\d\d", stored.get("retrieved", ""))
          and "answer" in stored and len(kept) == 13
          and again.returncode == 0
          and second_questions == [("NM_000010.1:c.1000A>G", "mane_select")] * 3
          and second[0]["VV_Cached"] == "True" and second[0]["VV_HGVSc"] == "NM_000001.1:c.100A>G"
          and second[4]["VV_HGVSc"] == "NR_000004.2:c.400C>T"
          and second[9]["VV_Warnings"] == "API_ERROR: HTTP 400 for NM_000009.1:c.900A>G (cached)"
          and second[9]["VV_Cached"] == "True" and second[9]["VV_Valid"] == "False"
          and second[10]["VV_Valid"] == no_answer
          and second[12]["VV_HGVSc"] == "NM_000012.3:c.4A>G" and second[12]["VV_Cached"] == "True"
          and second[12]["VV_Warnings"] == SECOND_SET
          and second[13]["VV_Warnings"] == "INTERGENIC: variant maps to intergenic region; "
                                           "API_ERROR: HTTP 404 for 9-13000-A-G (cached)"
          and second[13]["VV_Cached"] == "True"
          and offline.returncode == 0 and offline_seen == []
          and off[0]["VV_HGVSc"] == "NM_000001.1:c.100A>G" and off[0]["VV_Version"] == VERSION
          and off[10]["VV_HGVSc"] == "not assessed: offline and not in the cache"
          and off[5]["VV_Warnings"] == "NOT_QUERIED: no_hgvsc" and off[5]["VV_Version"] == "."
          and down.returncode == 0
          and gone[0]["VV_HGVSc"] == "NM_000001.1:c.100A>G" and gone[0]["VVTA_Version"] == ARCHIVE
          and gone[10]["VV_HGVSc"].startswith("not assessed: VariantValidator could not be "
                                              "reached (")
          and gone[10]["VV_Version"].startswith("not assessed: ")
          and cold.returncode == 0 and not nowhere.exists()
          and all(row["VV_Valid"].startswith("not assessed: VariantValidator could not be "
                                             "reached (") for number, row in enumerate(frozen)
                  if number not in (5, 6, 8))
          and frozen[5]["VV_Valid"] == "False",
          f"kept {len(kept)}; second {second_questions}; offline sent {len(offline_seen)}; "
          f"down {down.returncode} {gone[10]['VV_HGVSc'][:70]}; cold {cold.returncode}")

    # ---------------------------------------------------------- 8 the table --
    head, _, _ = read(work / "first.tsv")
    _, requests, _ = read(work / "first.requests.tsv")
    counted = {row["item"]: int(row["rows"]) for row in requests}
    text = (work / "first.tsv").read_text()
    untouched = [name for name in header if name not in new]
    check("8 the table: the columns stand in the clinical order of the column table, a "
          "column of a group behind the column before it; no cell is empty; no row is lost "
          "and no other cell changes; the head lines are kept and one is added that names "
          "the service's version and holds no sample label; the table of requests adds up",
          named_header == expected_order(columns, header, new)
          and named_header.index("VV_HGVSc") == named_header.index("HGVSg") + 1
          and named_header.index("madeupcaller_AF") == named_header.index("Callers_With_Record") + 1
          and len(named) == len(rows)
          and all(all(cell != "" for cell in row.values()) for row in named)
          and all(got_row[name] == row[name] for got_row, row in zip(named, rows)
                  for name in untouched)
          and head[0] == "# a head line of the steps before" and len(head) == 2
          and "VariantValidator %s, transcript archive %s" % (VERSION, ARCHIVE) in head[1]
          and SAMPLE not in head[1]
          and counted == {
              "rows of the clinical table": 14, "rows not asked: no_hgvsc": 1,
              "rows not asked: noncoding_transcript": 1, "rows not asked: no_query_form": 1,
              "questions, each put once": 10,
              "questions by transcript and coding change": 6,
              "questions by chromosome, position and alleles": 3,
              "questions by genomic description": 1,
              "questions put again for the second transcript set": 4,
              "answers read from the cache": 0, "questions put to the service": 14,
              "requests sent, with those repeated": 18,
              "rows with a description of the service": 7,
              "rows described for the second transcript set": 2,
              "rows the service corrected": 1,
              "rows on another version of the transcript": 1, "rows not assessed": 1}
          and "\t\t" not in text,
          f"{counted}")

    # -------------------------------------------------- 9 the script stops --
    other = work / "columns_other.tsv"
    other.write_text(COLUMNS.read_text().replace("VV_Cached\t.\t20\ttspipe\t.\tVariantValidator",
                                                 "VV_Cached\t.\t20\ttspipe\t.\trescue"))
    fewer = [name for name in header if name != "MANE_SELECT"]
    write(work / "fewer.tsv", fewer, rows)
    (work / "ragged.tsv").write_text("\t".join(header) + "\n"
                                     + "\t".join(rows[0][name] for name in header) + "\tx\n")
    stops = [step("stop1", "--offline", columns_file=other),
             step("stop2", "--offline", table_file=work / "fewer.tsv"),
             step("stop3", "--offline", table_file=work / "ragged.tsv"),
             step("stop4", "--offline", rules_file=work / "no_rules.tsv")]
    check("9 the script stops, and writes no table, when the column table gives the step "
          "other columns than it writes, a column it reads is missing, a row has another "
          "width or the rules cannot be read",
          all(one.returncode == 1 for one in stops)
          and "the column table gives the step" in stops[0].stderr
          and "has no column MANE_SELECT" in stops[1].stderr
          and "row 1 has" in stops[2].stderr
          and not any((work / ("stop%d.tsv" % n)).exists() for n in (1, 2, 3, 4)),
          " | ".join(one.stderr.strip()[-80:] for one in stops))

    # -------------------------------------------------------- 10 the rules --
    theirs = Rules(RULES, column="tspipe_value")
    differ = [(rule, key) for rule in ("variantvalidator", "variantvalidator_warning",
                                       "variantvalidator_reason")
              for key in rules.keys(rule)
              if not theirs.has(rule, key) or theirs.values(rule, key) != rules.values(rule, key)]
    check("10 the rules: every value of the three rules is the targeted pipeline's, but "
          "three: the second transcript set, which is one the public service takes for a "
          "question by position; the number of unanswered questions after which the service "
          "is taken as down; and the word for a description of the second set. That pipeline "
          "has neither of the last two",
          differ == [("variantvalidator", "select_when_no_entry"),
                     ("variantvalidator", "failures_in_a_row_max"),
                     ("variantvalidator_warning", "second_set")]
          and theirs.value("variantvalidator", "select_when_no_entry") == "all"
          and rules.value("variantvalidator", "select_when_no_entry") == "refseq_select"
          and rules.value("variantvalidator", "endpoint") == "https://rest.variantvalidator.org",
          str(differ))

    # ----------------------------------------------- 11 OncoVI's input table --
    mapping = oncovi_script.read_mapping(ONCOVI_INPUT)
    _, mapping_rows = read_table(ONCOVI_INPUT)
    named_columns = {row["column"]: row for row in columns.rows}
    differing = [row["oncovi_column"] for row in mapping_rows
                 if row["table_column"] != row["tspipe_column"]]
    bad_tables = []
    for number, (old, new_text) in enumerate((
            ("CHROM\tChr\tstrip_chr", "CHROM\tChr\tsomething"),
            ("POS\tStart\t.", "POS\t.\t."),
            ("REF\tRef\t.\tRef\t.\n", ""),
            ("ALT\tAlt\t.\tAlt\t.\n", "ALT\tAlt\t.\tAlt\t.\nALT\tAlt\t.\tAlt\t.\n"))):
        path = work / ("mapping_bad_%d.tsv" % number)
        path.write_text(ONCOVI_INPUT.read_text().replace(old, new_text))
        try:
            oncovi_script.read_mapping(path)
            bad_tables.append("read")
        except oncovi_script.OncoviError as error:
            bad_tables.append(str(error).split(": ")[-1][:40])
    check("11 OncoVI's input table: 26 cells in OncoVI's order; a cell is filled from a "
          "column of the table or left empty; the cells where the targeted pipeline reads "
          "another column or none are the frequencies and the review status, each with a "
          "note; a transform that is not known, a key cell left empty, a missing key cell and "
          "a cell that stands twice are refused",
          [name for name, _, _ in mapping][:8]
          == ["CHROM", "POS", "REF", "ALT", "SYMBOL", "Consequence", "HGVSc", "HGVSp"]
          and len(mapping) == 26 and mapping[-1] == ("HGVSg", "HGVSg", "strip_chr")
          and [name for name, column, _ in mapping if column is None]
          == ["phyloP100way_vertebrate_rankscore", "phastCons100way_vertebrate_rankscore",
              "SpliceAI_cutoff"]
          and all(row["tspipe_column"] == "." or named_columns[row["tspipe_column"]]["origin"]
                  == "tspipe" for row in mapping_rows)
          and differing == ["gnomADe_AF", "gnomADe_AFR_AF", "gnomADe_EAS_AF", "gnomADe_NFE_AF",
                            "gnomADe_AMR_AF", "gnomADe_SAS_AF", "gnomADg_AF", "gnomADg_AFR_AF",
                            "gnomADg_EAS_AF", "gnomADg_NFE_AF", "gnomADg_AMR_AF",
                            "gnomADg_SAS_AF", "ClinVar_germline_ReviewStatus"]
          and all(row["note"] != "." for row in mapping_rows
                  if row["oncovi_column"] in differing)
          and "read" not in bad_tables and len(bad_tables) == 4,
          f"{differing} {bad_tables}")

    # --------------------------------------------------------- 12 the sheet --
    sheet = oncovi_script.sheet_row(
        {"Chr": "chr9", "Start": "1000", "Ref": "A", "Alt": "G", "Gene": ".",
         "Consequence": "missense_variant", "HGVSc": "ENST00000000001.1:c.100A>G",
         "HGVSp": "not assessed: made up", "gnomade_AF": "0.001", "gnomade_AF_afr": ".",
         "gnomade_AF_eas": ".", "gnomade_AF_nfe": ".", "gnomade_AF_amr": ".",
         "gnomade_AF_sas": ".", "gnomadg_AF": ".", "gnomadg_AF_afr": "0.5",
         "gnomadg_AF_eas": ".", "gnomadg_AF_nfe": ".", "gnomadg_AF_amr": ".",
         "gnomadg_AF_sas": ".", "ClinVar": "Pathogenic",
         "clinvar_CLNREVSTAT": "reviewed_by_expert_panel", "HGVSg": "chr9:g.1000A>G"},
        mapping, rules)
    check("12 the sheet: a leading chr is taken off the chromosome and the genomic "
          "description, a cell without a value is empty, the three cells the pipeline does "
          "not compute are empty, the key is chromosome, position and alleles",
          sheet["CHROM"] == "9" and sheet["HGVSg"] == "9:g.1000A>G" and sheet["SYMBOL"] == ""
          and sheet["HGVSp"] == "" and sheet["gnomADe_AF"] == "0.001"
          and sheet["gnomADe_AFR_AF"] == "" and sheet["gnomADg_AFR_AF"] == "0.5"
          and sheet["ClinVar_germline"] == "Pathogenic"
          and sheet["ClinVar_germline_ReviewStatus"] == "reviewed_by_expert_panel"
          and sheet["SpliceAI_cutoff"] == "" and list(sheet) == [m[0] for m in mapping]
          and oncovi_script.key_of(sheet) == "9_1000_A_G")

    # --------------------------------- 13-15 OncoVI against the stand-in --
    python = oncovi_python()
    if python is None:
        print("  ----  13 to 15 not run: no interpreter with pandas and openpyxl")
    else:
        tool = work / "tool"
        (tool / "src").mkdir(parents=True)
        (tool / "resources").mkdir()
        (tool / "resources" / "made_up.txt").write_text("x")
        (tool / "src" / "03_OncoVI_SOP.py").write_text(STAND_IN_TOOL)
        named_columns_now = clinical_header(columns)
        with_names = expected_order(columns, named_columns_now, new)
        scored_rows = []
        for number in range(25):
            row = dict.fromkeys(with_names, ".")
            row.update(Sample=SAMPLE, Chr="chr9", Start=str(100 + number), End=str(100 + number),
                       Ref="A", Alt="G" if number % 2 else "GT", Gene="GENEAA",
                       Consequence="missense_variant", HGVSc="ENST00000000001.1:c.%dA>G" % number,
                       HGVSp="ENSP00000000001.1:p.Ala%dVal" % number,
                       HGVSg="chr9:g.%dA>G" % (100 + number), gnomade_AF="0.0001",
                       ClinVar="Pathogenic", Filter="PASS", VV_Valid="True")
            scored_rows.append(row)
        scored_rows[7]["Gene"] = "GENESTOP"
        scored_rows[19]["Gene"] = "GENESKIP"
        scored_rows[21]["Gene"] = "GENENOCLASS"
        scored_rows[12].update(Start=scored_rows[11]["Start"], Alt=scored_rows[11]["Alt"],
                               Gene="GENEAB")
        scored_rows[3]["Start"] = "."
        named_table = work / "named.tsv"
        write(named_table, with_names, scored_rows, head=["# head of the steps before"])
        sheets = work / "sheets.jsonl"
        env = dict(os.environ, STAND_IN_SHEETS=str(sheets))

        def score(tag, table_file, *more):
            return run([ONCOVI, "--table", table_file, "--rules", RULES, "--columns", COLUMNS,
                        "--input-columns", ONCOVI_INPUT, "--oncovi-dir", tool, "--chunk-rows", 4,
                        "--jobs", 2, "--workdir", work, "--out", work / (tag + ".tsv")]
                       + list(more), python=python, env=env)

        done = score("scored", named_table, "--clone-state", "made-up state of the clone")
        out_head, out_rows, out_header = read(work / "scored.tsv") \
            if done.returncode == 0 else ((), [], [])
        three = ("OncoVI_Score", "OncoVI_Classification", "OncoVI_Criteria")
        got = [cells(row, *three) for row in out_rows]
        seen_sheets = [json.loads(line) for line in sheets.read_text().split("\n") if line] \
            if sheets.is_file() else []
        stop_word = "not assessed: OncoVI could not score this row ("
        check("13 OncoVI against the stand-in: scored rows hold points, class and criteria; "
              "the row the tool stops on says so with the tool's last message and the other "
              "rows of its chunk are still scored; the row the tool leaves out and the row "
              "without a position say so; two rows with one key take one result; a field the "
              "tool leaves empty reads as no value",
              done.returncode == 0 and len(got) == 25
              and got[0] == ("5", "VUS", "OP4,OM2") and got[1] == ("4", "VUS", "OP4,OM2")
              and got[7][0].startswith(stop_word) and "stand-in cannot read" in got[7][0]
              and got[7][0] == got[7][1] == got[7][2]
              and got[4] == ("5", "VUS", "OP4,OM2") and got[6] == ("5", "VUS", "OP4,OM2")
              and got[19] == ("not assessed: OncoVI returned no result for this row",) * 3
              and got[3] == ("not assessed: the row has no position OncoVI can read",) * 3
              and got[11] == got[12] == ("4", "VUS", "OP4,OM2")
              and got[21] == ("4", ".", "OP4,OM2")
              and sum(1 for g in got if not g[0].startswith("not assessed")) == 22,
              f"exit {done.returncode}; {got[7][0][:90] if got else ''}; "
              f"{done.stderr.strip()[-200:]}")
        one_sheet = next((s for s in seen_sheets if s["POS"] == "100"), {})
        check("14 the table: the three columns stand at their places of the column table, "
              "behind the exon of VariantValidator; no cell is empty; no row is lost and no "
              "other cell changes; the head lines are kept and one names the state of the "
              "clone and the counts; the sheet the tool read has OncoVI's 26 cells, without "
              "the sample",
              out_header == expected_order(columns, with_names, list(three))
              and out_header.index("OncoVI_Score") == out_header.index("VV_Exon") + 1
              and all(all(cell != "" for cell in row.values()) for row in out_rows)
              and all(got_row[name] == row[name] for got_row, row in zip(out_rows, scored_rows)
                      for name in with_names)
              and out_head[0] == "# head of the steps before" and len(out_head) == 2
              and "OncoVI made-up state of the clone; resources last prepared" in out_head[1]
              and "25 rows, 22 scored, 3 not assessed" in out_head[1]
              and list(one_sheet) == [m[0] for m in mapping]
              and one_sheet.get("CHROM") == "9" and one_sheet.get("HGVSg") == "9:g.100A>G"
              and one_sheet.get("gnomADe_AF") == "0.0001" and one_sheet.get("gnomADg_AF") == ""
              and one_sheet.get("ClinVar_germline") == "Pathogenic"
              and not any(SAMPLE in json.dumps(s) for s in seen_sheets),
              f"{out_head[1] if len(out_head) > 1 else ''}")
        for row in scored_rows:
            row["Gene"] = "GENESTOP"
        write(work / "all_stop_in.tsv", with_names, scored_rows[:6])
        failed = score("all_stop", work / "all_stop_in.tsv")
        write(work / "no_rows_in.tsv", with_names, [])
        empty = score("no_rows", work / "no_rows_in.tsv")
        _, empty_rows, empty_header = read(work / "no_rows.tsv") \
            if empty.returncode == 0 else ((), None, [])
        check("15 total failure: the step fails when the tool stops with an error on every "
              "row it was given, and says on how many (a row without a position is not given "
              "to it); a table without rows is written with the three columns and the tool is "
              "not run",
              failed.returncode == 1
              and "OncoVI stopped with an error on every one of the 5 rows it was given"
              in failed.stderr
              and empty.returncode == 0 and "0 rows, 0 scored, 0 not assessed; 0 OncoVI runs"
              in empty.stderr
              and empty_rows == [] and empty_header == out_header,
              f"{failed.returncode} {failed.stderr.strip()[-120:]} | {empty.returncode} "
              f"{empty.stderr.strip()[-120:]}")

    # ------------------------------------------------ 16 columns and scripts --
    unnamed = []
    for step_name, script in (("VariantValidator", VALIDATOR), ("OncoVI", ONCOVI)):
        source = script.read_text()
        unnamed += [name for name in columns.written_by(step_name)
                    if '"%s"' % name not in source]
    check("16 every column the column table gives to VariantValidator and to OncoVI is "
          "named in the script of that step", not unnamed, str(unnamed))

    # ---------------------------------------------------------- 17 modules --
    validator_module = (MODULES / "variantvalidator_small_variants.nf").read_text()
    oncovi_module = (MODULES / "oncovi_small_variants.nf").read_text()
    imported = ("small_variant_assets.py", "small_variant_filter.py",
                "small_variant_blacklist.py")
    check("17 the modules call the scripts with their tables, name the scripts the commands "
          "import, take the address and the offline switch from the run parameters and the "
          "credentials from nowhere, check the pinned clone, compare the rows in and out, "
          "and have a stub; the service step runs one sample at a time",
          "small_variant_validator.py" in validator_module
          and all(name in validator_module for name in imported)
          and all(option in validator_module for option in (
              "--table", "--rules", "--columns", "--cache", "--out ", "--out-report",
              "--endpoint", "--offline"))
          and "params.variant_service_endpoints" in validator_module
          and "params.variant_services_offline" in validator_module
          and "params.variant_service_cache" in validator_module
          and "maxForks 1" in validator_module
          and "the number of rows changed" in validator_module
          and "stub:" in validator_module and "versions.yml" in validator_module
          and "small_variant_oncovi.py" in oncovi_module
          and all(name in oncovi_module for name in imported)
          and all(option in oncovi_module for option in (
              "--table", "--rules", "--columns", "--input-columns", "--oncovi-dir",
              "--chunk-rows", "--jobs", "--clone-state", "--workdir", "--out "))
          and "check_pinned_clone.py --clone" in oncovi_module
          and "params.conda_oncovi" in oncovi_module
          and "the number of rows changed" in oncovi_module
          and "stub:" in oncovi_module and "versions.yml" in oncovi_module)
    server.shutdown()
    shutil.rmtree(work, ignore_errors=True)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
