#!/usr/bin/env python3
"""
report_variant_services.py

Asks four outside services about the rows of the clinical small-variant
table of one case, when its report is built, and writes what they said as
one file that the report reads. The table itself is not changed.

After the dashboard builder of patkarlab/nf-core-tspipe at commit 1199a60
(27 Nov 2026): the same four services, the same requests, time limits and
pauses, a cache per case and service that is read first, no second try, and
a build that goes on whatever a service does. The services, their addresses
and their numbers are rows of the services table; every word this script
writes is a row of the rules table.

What leaves the server, and nothing else:
  GeneBe       chromosome, position, reference and alternate of up to a
               batch of rows, posted as a list;
  CancerVar    chromosome, position, reference, alternate;
  OncoKB       chromosome, position, the last base of the reference,
               reference, alternate;
  MobiDetails  the genomic description VariantValidator gave the row, and
               then the number MobiDetails answered with.
Never a sample label, a file name or a count. Every request is made of
parts, each of one of those kinds or a fixed word of the service; a request
with any other part is refused before it is sent (function leaves_only).

Credentials are read from the environment at the moment a request is sent
and put into its heading there. They are in no request this script builds,
keeps, prints or writes, and in no cache.

For a row and a service the answers file holds one of three states:
  answer        with what the service said, as it said it;
  no record     the service knows no such variant (kept in the cache);
  not assessed  with the reason: the service is switched off, the run asks
                nothing outside, a credential is missing or was refused,
                the service could not be reached or answered something that
                cannot be read, or the row cannot be asked about (it has no
                alleles of A, C, G and T, or no genomic description).
A state that is not assessed is never kept in the cache, so the next build
asks again.

Cache: one file per service in the folder of the case,
<cache>/<service>.cache.json, keyed by "<Chr>:<Start>:<Ref>:<Alt>" as the table
writes them. It holds every answer and every "no record", with the minute
it was fetched, and never expires. The script reads the folder it is given
(--cache-in) and writes the files anew into another (--cache-out); the run
publishes them where the next build reads them.

The step never fails because of a service. It stops (exit 1) on its own
inputs only: a table without the columns it reads, a services table or a
rules table that does not hold what it needs.
"""
from __future__ import annotations

import argparse
import base64
import collections
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from small_variant_assets import AssetError, Rules  # noqa: E402

__version__ = "0.1.0"

AGENT = "variant-annotation-client/0.1"
RULE = "services"
REASON = "services_reason"
HEAD = "# "
FORMAT = 1
SERVICE_COLUMNS = ("order", "service", "parameter", "endpoint", "timeout_s",
                   "pause_s", "batch", "credentials", "credentials_as",
                   "credentials_needed", "needs_column", "tspipe", "note")
CREDENTIAL_FORMS = {"basic": 2, "bearer": 1, ".": 0}
STATUS_COLUMNS = ("service", "parameter", "switch", "state", "note", "rows",
                  "from_cache", "asked", "answer", "no_record", "not_assessed")

# The words the requests of the four services are written with, besides the
# coordinates, alleles and descriptions of the rows.
WORDS = ("hg38", "GRCh38", "position", "variant", "exists", "cli")

# The kinds a part of a request may be of. Anything else does not leave.
PART_KINDS = {
    "chromosome": re.compile(r"(?:[1-9]|1[0-9]|2[0-2]|X|Y|M|MT)$"),
    "position": re.compile(r"[1-9][0-9]{0,9}$"),
    "allele": re.compile(r"[ACGTN]{1,10000}$"),
    "description": re.compile(r"NC_[0-9]{6}\.[0-9]{1,3}:g\.[A-Za-z0-9_>\-+*=?()\[\];.]{1,2000}$"),
    "service_id": re.compile(r"[1-9][0-9]{0,11}$"),
    "word": re.compile(r"(?:%s)$" % "|".join(WORDS)),
}
BASES = re.compile(r"[ACGTN]+$")
SERVICE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*$")

Variant = collections.namedtuple("Variant", "key chrom pos ref alt description")
Request = collections.namedtuple("Request", "service method url body parts")


class ServiceError(Exception):
    """An input of the step is not what it has to be."""


class Unreachable(Exception):
    """No usable answer came. `kind` is a key of the reasons of the rules
    table, `words` what its text names; neither holds an address."""

    def __init__(self, kind, **words):
        Exception.__init__(self, kind)
        self.kind, self.words = kind, words


class Refused(Exception):
    """The service refused the credential; `status` is the HTTP status."""

    def __init__(self, status):
        Exception.__init__(self, str(status))
        self.status = status


# --------------------------------------------------------------------------
# what is read
# --------------------------------------------------------------------------

def read_services(path):
    """The rows of the services table, in their order."""
    rows = []
    header = None
    with open(path) as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            cells = line.split("\t")
            if header is None:
                header = cells
                if tuple(header) != SERVICE_COLUMNS:
                    raise ServiceError("%s: the columns are %s" % (
                        path, ", ".join(SERVICE_COLUMNS)))
                continue
            if len(cells) != len(header):
                raise ServiceError("%s: a row of %d cells: %s" % (
                    path, len(cells), cells[:2]))
            rows.append(dict(zip(header, cells)))
    if not rows:
        raise ServiceError("%s names no service" % path)
    seen = set()
    for row in rows:
        where = "%s, service %s" % (path, row["service"])
        if not SERVICE_NAME.match(row["service"]) or row["service"] in seen:
            raise ServiceError("%s: a name of letters and digits, once" % where)
        seen.add(row["service"])
        if row["service"] not in ADAPTERS:
            raise ServiceError("%s: this script holds no requests for it (%s)" % (
                where, ", ".join(sorted(ADAPTERS))))
        try:
            row["order"] = int(row["order"])
            row["timeout_s"] = float(row["timeout_s"])
            row["pause_s"] = float(row["pause_s"])
            row["batch"] = int(row["batch"])
        except ValueError:
            raise ServiceError("%s: order and batch are whole numbers, "
                               "timeout_s and pause_s numbers" % where)
        if row["timeout_s"] <= 0 or row["pause_s"] < 0 or row["batch"] < 1:
            raise ServiceError("%s: a time limit above 0, a pause of 0 or more, "
                               "a batch of 1 or more" % where)
        if row["credentials_needed"] not in ("yes", "no"):
            raise ServiceError("%s: credentials_needed is yes or no" % where)
        row["credentials"] = [] if row["credentials"] == "." \
            else row["credentials"].split("|")
        if row["credentials_needed"] == "yes" and not row["credentials"]:
            raise ServiceError("%s: needs a credential and names none" % where)
        if CREDENTIAL_FORMS.get(row["credentials_as"]) != len(row["credentials"]):
            raise ServiceError("%s: credentials_as is basic with two names (the "
                               "account, then its key), bearer with one, or . with "
                               "none" % where)
        row["needs_column"] = "" if row["needs_column"] == "." else row["needs_column"]
        if not re.match(r"https://[A-Za-z0-9.-]+(/[A-Za-z0-9._/-]*)?$", row["endpoint"]):
            raise ServiceError("%s: the address is https, a host and a path" % where)
    orders = [row["order"] for row in rows]
    if orders != sorted(set(orders)):
        raise ServiceError("%s: the rows stand in their order, each number once" % path)
    return rows


def read_table(path, columns):
    """The rows of the clinical table as dicts of the columns named."""
    header, rows = None, []
    with open(path) as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line.startswith(HEAD):
                continue
            cells = line.split("\t")
            if header is None:
                header = cells
                absent = [name for name in columns if name not in header]
                if absent:
                    raise ServiceError("%s has no column %s" % (path, ", ".join(absent)))
                places = [header.index(name) for name in columns]
                continue
            if len(cells) != len(header):
                raise ServiceError("%s: a row of %d cells under a header of %d" % (
                    path, len(cells), len(header)))
            rows.append({name: cells[place] for name, place in zip(columns, places)})
    if header is None:
        raise ServiceError("%s has no header line" % path)
    return rows


def bare(chrom):
    return chrom[3:] if chrom.startswith("chr") else chrom


def variants_of(rows, key_columns, description_column, rules):
    """One Variant per distinct key, in the order of the table. The key is
    the cells of the key columns as the table writes them, joined by a
    colon."""
    out, seen = [], set()
    for row in rows:
        key = ":".join(row[name] for name in key_columns)
        if key in seen:
            continue
        seen.add(key)
        chrom, pos, ref, alt = (row[name] for name in key_columns)
        description = row.get(description_column, "") if description_column else ""
        if rules.is_missing(description) or not PART_KINDS["description"].match(description):
            description = ""
        out.append(Variant(key, chrom, pos, ref, alt, description))
    return out


def has_alleles(variant):
    return bool(PART_KINDS["chromosome"].match(bare(variant.chrom))
                and PART_KINDS["position"].match(variant.pos)
                and BASES.match(variant.ref) and BASES.match(variant.alt))


# --------------------------------------------------------------------------
# the requests: built of parts, and of nothing else
# --------------------------------------------------------------------------

def leaves_only(request):
    """Refuses a request one of whose parts is not of its kind. The parts
    are everything that build() put into the address or the body besides
    the address of the service itself, so nothing can be in a request that
    is not a part."""
    for kind, value in request.parts:
        pattern = PART_KINDS.get(kind)
        if pattern is None or not pattern.match(str(value)):
            raise ServiceError("a request to %s was not sent: %r is not a %s" % (
                request.service, str(value)[:40], kind))
    return request


def build(service, method, endpoint, path=(), query=(), body=None, slash=False):
    """A request from its parts.
      path   (kind, value) each, added to the address as /value;
      query  (name, [(kind, value), ...]) each: the values joined by commas;
      body   a list of dicts name -> (kind, value), sent as JSON;
      slash  the address ends in a slash."""
    parts = []
    url = endpoint.rstrip("/")
    for kind, value in path:
        parts.append((kind, value))
        url += "/" + urllib.parse.quote(str(value), safe="")
    if slash:
        url += "/"
    pairs = []
    for name, values in query:
        parts.extend(values)
        pairs.append((name, ",".join(str(value) for _, value in values)))
    if pairs:
        url += "?" + urllib.parse.urlencode(pairs)
    data = None
    if body is not None:
        plain = []
        for item in body:
            parts.extend(item.values())
            plain.append({name: (int(value) if kind == "position" else str(value))
                          for name, (kind, value) in item.items()})
        data = json.dumps(plain).encode("ascii")
    return leaves_only(Request(service, method, url, data, tuple(parts)))


def genebe_request(endpoint, variants):
    return build("GeneBe", "POST", endpoint,
                 query=[("genome", [("word", "hg38")])],
                 body=[{"chr": ("chromosome", bare(v.chrom)), "pos": ("position", v.pos),
                        "ref": ("allele", v.ref), "alt": ("allele", v.alt)}
                       for v in variants])


def cancervar_request(endpoint, variant):
    return build("CancerVar", "GET", endpoint, query=[
        ("queryType", [("word", "position")]), ("build", [("word", "hg38")]),
        ("chr", [("chromosome", bare(variant.chrom))]),
        ("pos", [("position", variant.pos)]),
        ("ref", [("allele", variant.ref)]), ("alt", [("allele", variant.alt)])])


def oncokb_request(endpoint, variant):
    """The change as OncoKB reads it: chromosome, first base, last base of
    the reference, reference, alternate."""
    last = int(variant.pos) + len(variant.ref) - 1
    return build("OncoKB", "GET", endpoint, query=[
        ("genomicLocation", [("chromosome", bare(variant.chrom)),
                             ("position", variant.pos), ("position", last),
                             ("allele", variant.ref), ("allele", variant.alt)]),
        ("referenceGenome", [("word", "GRCh38")])])


def mobidetails_lookup_request(endpoint, variant):
    return build("MobiDetails", "GET", endpoint, path=[
        ("word", "variant"), ("word", "exists"), ("description", variant.description)])


def mobidetails_record_request(endpoint, service_id):
    return build("MobiDetails", "GET", endpoint, slash=True, path=[
        ("word", "variant"), ("service_id", service_id), ("word", "cli")])


# --------------------------------------------------------------------------
# sending
# --------------------------------------------------------------------------

def credentials_held(row, environ):
    """Whether the environment holds every credential the service names."""
    return bool(row["credentials"]) and all(environ.get(name) for name in row["credentials"])


def authorisation(row, environ):
    """The heading line that carries the credentials of a service, made
    when a request is sent and kept nowhere. Empty where the environment
    does not hold them all."""
    if not credentials_held(row, environ):
        return {}
    values = [environ[name] for name in row["credentials"]]
    if row["credentials_as"] == "basic":
        token = base64.b64encode(":".join(values).encode()).decode()
        return {"Authorization": "Basic " + token}
    return {"Authorization": "Bearer " + values[0]}


def over_the_network(request, headers, timeout):
    """(status, text) of one request; Unreachable when no answer came."""
    wire = urllib.request.Request(request.url, data=request.body, headers=headers,
                                  method=request.method)
    try:
        with urllib.request.urlopen(wire, timeout=timeout) as answer:
            return answer.status, answer.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, ""
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise Unreachable("unreachable",
                          error=type(getattr(error, "reason", error)).__name__)


class Sender:
    """Sends the requests of one service: checks what leaves and where to
    (the credentials of a service go to its own address only), adds the
    credentials, pauses after every request, and reads the answer."""

    def __init__(self, row, environ, rules, transport=over_the_network, sleep=time.sleep):
        self.row, self.environ, self.rules = row, environ, rules
        self.transport, self.sleep = transport, sleep
        self.refused = {int(v) for v in rules.values(RULE, "refused_status")}
        self.sent = 0

    def json(self, request):
        """What the service answered, read as JSON; None for an answer
        without text."""
        leaves_only(request)
        if request.service != self.row["service"] \
                or not request.url.startswith(self.row["endpoint"].rstrip("/")):
            raise ServiceError("a request was not sent: it is not to the address "
                               "of %s" % self.row["service"])
        headers = {"User-Agent": AGENT, "Accept": "application/json"}
        if request.body is not None:
            headers["Content-Type"] = "application/json"
        headers.update(authorisation(self.row, self.environ))
        self.sent += 1
        try:
            status, text = self.transport(request, headers, self.row["timeout_s"])
        finally:
            del headers
            self.sleep(self.row["pause_s"])
        if status in self.refused and credentials_held(self.row, self.environ):
            raise Refused(status)
        if status != 200:
            raise Unreachable("http", status=status)
        if not text.strip():
            return None
        try:
            return json.loads(text)
        except ValueError:
            raise Unreachable("not_read")


# --------------------------------------------------------------------------
# the four services
# --------------------------------------------------------------------------

class Adapter:
    """What one service is asked and how its answer is read. ask() gives
    {key: (found, answer)} for the variants it was handed; a variant the
    answer does not name is not in it."""

    def cannot_ask(self, variant, row):
        """The key of the reason why a row cannot be asked about, or None."""
        return None if has_alleles(variant) else "no_alleles"

    def ask(self, variants, row, sender):
        raise NotImplementedError

    def derived(self, answer):
        """What is worked out from an answer for the reader, beside it."""
        return {}


class GeneBe(Adapter):
    def ask(self, variants, row, sender):
        got = sender.json(genebe_request(row["endpoint"], variants))
        entries = got.get("variants") if isinstance(got, dict) else got
        if not isinstance(entries, list):
            raise Unreachable("not_read")
        # An entry is the answer for the variant whose coordinates it holds,
        # never for the one at its place in the list.
        named = {}
        for entry in entries:
            if isinstance(entry, dict):
                named[(str(entry.get("chr")), str(entry.get("pos")),
                       entry.get("ref"), entry.get("alt"))] = entry
        out = {}
        for v in variants:
            entry = named.get((bare(v.chrom), v.pos, v.ref, v.alt))
            if entry is not None:
                out[v.key] = (True, entry)
        return out


class CancerVar(Adapter):
    TIER = "Cancervar"
    CRITERION = re.compile(r"CBP_([0-9]+)$")

    def ask(self, variants, row, sender):
        (variant,) = variants
        got = sender.json(cancervar_request(row["endpoint"], variant))
        if got is None or (isinstance(got, dict) and self.TIER not in got):
            return {variant.key: (False, got if isinstance(got, dict) else {})}
        if not isinstance(got, dict):
            raise Unreachable("not_read")
        return {variant.key: (True, got)}

    def derived(self, answer):
        """The field of the tier reads "<points>#<tier>"; the tier is named
        by its first two words ("Tier_II_potential" is of "Tier_II"). The
        criteria are the fields CBP_<number>, in the order of their numbers."""
        text = str(answer.get(self.TIER, ""))
        points, sign, received = text.partition("#")
        words = received.split("_")
        out = {"tier_as_received": received if sign else "",
               "tier": "_".join(words[:2]) if sign and len(words) >= 2 else "",
               "tier_points": points if sign else ""}
        criteria = sorted((int(found.group(1)), name) for name, found in
                          ((name, self.CRITERION.match(name)) for name in answer) if found)
        out["criteria"] = [{"id": name, "score": answer[name]} for _, name in criteria]
        return out


class OncoKB(Adapter):
    def ask(self, variants, row, sender):
        (variant,) = variants
        got = sender.json(oncokb_request(row["endpoint"], variant))
        if not isinstance(got, dict):
            raise Unreachable("not_read")
        return {variant.key: (True, got)}

    def derived(self, answer):
        """The treatments in short: the names of the drugs, the level, the
        kind of cancer the level is for, the articles."""
        short = []
        for item in answer.get("treatments") or []:
            if not isinstance(item, dict):
                continue
            drugs = [str(d.get("drugName")) for d in item.get("drugs") or []
                     if isinstance(d, dict) and d.get("drugName")]
            kind = item.get("levelAssociatedCancerType")
            kind = kind if isinstance(kind, dict) else {}
            main = kind.get("mainType")
            cancer = main.get("name") if isinstance(main, dict) else main
            short.append({"drugs": " + ".join(drugs),
                          "level": item.get("level"),
                          "cancer_type": cancer or kind.get("name"),
                          "pmids": ", ".join(str(p) for p in item.get("pmids") or [])})
        return {"treatments": short}


class MobiDetails(Adapter):
    ID, WARNING = "mobidetails_id", "mobidetails_warning"

    def cannot_ask(self, variant, row):
        return None if variant.description else "no_description"

    def ask(self, variants, row, sender):
        """Two requests: whether MobiDetails holds the variant, and then its
        record. A variant it holds whose record could not be read is not
        assessed, and so is asked again by the next build."""
        (variant,) = variants
        found = sender.json(mobidetails_lookup_request(row["endpoint"], variant))
        if not isinstance(found, dict):
            raise Unreachable("not_read")
        number = str(found.get(self.ID) or "")
        if not number:
            if self.WARNING in found:
                return {variant.key: (False, found)}
            raise Unreachable("not_read")
        if not PART_KINDS["service_id"].match(number):
            raise Unreachable("not_read")
        try:
            record = sender.json(mobidetails_record_request(row["endpoint"], number))
        except Unreachable as error:
            raise Unreachable("record_not_read", id=number,
                              why=sender.rules.value(REASON, error.kind).format(
                                  service=row["service"], **error.words))
        if not isinstance(record, dict):
            raise Unreachable("record_not_read", id=number,
                              why=sender.rules.value(REASON, "not_read").format(
                                  service=row["service"]))
        answer = dict(found)
        answer["record"] = record
        return {variant.key: (True, answer)}


ADAPTERS = {"GeneBe": GeneBe(), "CancerVar": CancerVar(), "OncoKB": OncoKB(),
            "MobiDetails": MobiDetails()}


# --------------------------------------------------------------------------
# the cache of a case
# --------------------------------------------------------------------------

def minute_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


class Cache:
    """The answers of one service for one case: {key: {found, fetched_at,
    answer}}. Read from the folder the run keeps, written anew into the
    folder the step hands back."""

    def __init__(self, service, folder=None, log=lambda text: None):
        self.service, self.entries, self.new = service, {}, 0
        path = Path(folder) / self.name() if folder else None
        if path is None or not path.is_file():
            return
        try:
            held = json.loads(path.read_text())
            good = isinstance(held, dict) and held.get("format") == FORMAT \
                and held.get("service") == service and isinstance(held.get("entries"), dict)
        except (ValueError, OSError):
            good = False
        if not good:
            log("%s: the cache file of the case could not be read as a cache of "
                "this service and is written anew" % service)
            return
        for key, entry in held["entries"].items():
            if isinstance(entry, dict) and isinstance(entry.get("found"), bool) \
                    and isinstance(entry.get("answer"), (dict, list)):
                self.entries[key] = {"found": entry["found"],
                                     "fetched_at": str(entry.get("fetched_at", "")),
                                     "answer": entry["answer"]}

    def name(self):
        return self.service + ".cache.json"

    def get(self, key):
        return self.entries.get(key)

    def put(self, key, found, answer):
        self.entries[key] = {"found": bool(found), "fetched_at": minute_now(),
                             "answer": answer}
        self.new += 1
        return self.entries[key]

    def write(self, folder):
        """Writes the file whole, under another name first."""
        if not self.entries:
            return None
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / self.name()
        part = folder / (self.name() + ".part")
        part.write_text(json.dumps(
            {"format": FORMAT, "service": self.service, "entries": self.entries},
            indent=2, sort_keys=True) + "\n")
        os.replace(part, path)
        return path


# --------------------------------------------------------------------------
# one service over the rows
# --------------------------------------------------------------------------

def groups_of(items, size):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def run_service(row, variants, cache, on, offline, environ, rules, missing, log,
                transport=over_the_network, sleep=time.sleep):
    """({key: entry}, counts, reasons) of one service. An entry is {state,
    note, fetched_at, cached, answer, derived}; the last four only with a
    state that is not "not assessed". `rules` holds the words of this step,
    `missing` the words (no value, not assessed) of the small-variant
    tables."""
    name = row["service"]
    adapter = ADAPTERS[name]
    words = {"answer": rules.value(RULE, "state_answer"),
             "no_record": rules.value(RULE, "state_no_record"),
             "not_assessed": missing[1]}
    entries = {}
    counts = collections.Counter()
    reasons = collections.Counter()

    def reason(kind, **more):
        return rules.value(REASON, kind).format(
            service=name, parameter=row["parameter"],
            names=" and ".join(row["credentials"]), column=row["needs_column"], **more)

    def not_assessed(variant, text):
        entries[variant.key] = {"state": words["not_assessed"], "note": text}
        counts["not_assessed"] += 1
        reasons[text] += 1

    def held(variant, entry, cached):
        state = "answer" if entry["found"] else "no_record"
        entries[variant.key] = {
            "state": words[state],
            "note": rules.value(RULE, "note_no_record").format(service=name)
            if state == "no_record" else missing[0],
            "fetched_at": entry["fetched_at"], "cached": cached,
            "answer": entry["answer"],
            "derived": adapter.derived(entry["answer"]) if entry["found"] else {}}
        counts[state] += 1
        if cached:
            counts["from_cache"] += 1

    if not on:
        for variant in variants:
            not_assessed(variant, reason("off"))
        return entries, counts, reasons

    to_ask = []
    for variant in variants:
        why = adapter.cannot_ask(variant, row)
        if why:
            not_assessed(variant, reason(why))
        elif cache.get(variant.key):
            held(variant, cache.get(variant.key), True)
        else:
            to_ask.append(variant)
    if not to_ask:
        return entries, counts, reasons
    stopped = None
    if offline:
        stopped = reason("offline")
    elif row["credentials_needed"] == "yes" and not credentials_held(row, environ):
        stopped = reason("no_credential")
    sender = Sender(row, environ, rules, transport, sleep)
    most = rules.integer(RULE, "failures_in_a_row_max")
    failures = 0
    for group in groups_of(to_ask, row["batch"]):
        if stopped:
            for variant in group:
                not_assessed(variant, stopped)
            continue
        counts["asked"] += len(group)
        try:
            answers = adapter.ask(group, row, sender)
        except Refused as refusal:
            stopped = reason("refused", status=refusal.status)
            log("%s: %s" % (name, stopped))
            for variant in group:
                not_assessed(variant, stopped)
            continue
        except Unreachable as error:
            text = reason(error.kind, **error.words)
            log("%s: %d row(s) without an answer: %s" % (name, len(group), text))
            for variant in group:
                not_assessed(variant, text)
            failures += 1
            if failures >= most:
                stopped = reason("down", failures=failures)
                log("%s: %s" % (name, stopped))
            continue
        failures = 0
        for variant in group:
            if variant.key in answers:
                found, answer = answers[variant.key]
                held(variant, cache.put(variant.key, found, answer), False)
            else:
                not_assessed(variant, reason("no_entry"))
    return entries, counts, reasons


# --------------------------------------------------------------------------
# the step
# --------------------------------------------------------------------------

def pairs(items, what):
    out = {}
    for item in items or []:
        name, sign, value = item.partition("=")
        if not sign or not name or name in out:
            raise ServiceError("%s %r: NAME=VALUE, each name once" % (what, item))
        out[name] = value
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--table", required=True, help="the clinical table of the case")
    parser.add_argument("--services", required=True)
    parser.add_argument("--rules", required=True,
                        help="the rules of the small-variant path: its words for "
                             "no value and for not assessed")
    parser.add_argument("--service-rules", required=True,
                        help="the words and numbers of this step")
    parser.add_argument("--parameter", action="append", default=[],
                        help="NAME=true|false: a switch of the run, by the name the "
                             "services table gives it; one for every service")
    parser.add_argument("--endpoint", action="append", default=[],
                        help="SERVICE=ADDRESS: another address for a service")
    parser.add_argument("--cache-in", help="the folder of the case's cache, if there is one")
    parser.add_argument("--cache-out", required=True)
    parser.add_argument("--offline", action="store_true",
                        help="send nothing; the cache answers or the row is not assessed")
    parser.add_argument("--out-answers", required=True)
    parser.add_argument("--out-status", required=True)
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    def log(text):
        sys.stderr.write("[report_variant_services] %s\n" % text)

    try:
        table_rules = Rules(args.rules)
        rules = Rules(args.service_rules)
        missing = (table_rules.values("missing", "value")[0],
                   table_rules.values("missing", "prefix")[0])
        services = read_services(args.services)
        switches = pairs(args.parameter, "--parameter")
        addresses = pairs(args.endpoint, "--endpoint")
        key_columns = rules.values(RULE, "key_column")
        if len(key_columns) != 4:
            raise ServiceError("%s: four rows %s key_column (chromosome, position, "
                               "reference, alternate)" % (args.rules, RULE))
        for name in addresses:
            if name not in {row["service"] for row in services}:
                raise ServiceError("--endpoint %s: no such service" % name)
        for row in services:
            if switches.get(row["parameter"]) not in ("true", "false"):
                raise ServiceError("--parameter %s=true|false is not given (service "
                                   "%s)" % (row["parameter"], row["service"]))
            if row["service"] in addresses:
                row["endpoint"] = addresses[row["service"]]
        wanted = list(key_columns) + sorted({row["needs_column"] for row in services
                                             if row["needs_column"]})
        rows = read_table(args.table, wanted)
        yes, no = rules.value(RULE, "switch_on"), rules.value(RULE, "switch_off")
        answers = {"format": FORMAT, "key_columns": list(key_columns),
                   "words": {"answer": rules.value(RULE, "state_answer"),
                             "no_record": rules.value(RULE, "state_no_record"),
                             "not_assessed": missing[1], "missing": missing[0]},
                   "services": [], "variants": {}}
        status = []
        for row in services:
            name = row["service"]
            variants = variants_of(rows, key_columns, row["needs_column"], table_rules)
            on = switches[row["parameter"]] == "true"
            cache = Cache(name, args.cache_in if on else None, log)
            entries, counts, reasons = run_service(
                row, variants, cache, on, args.offline, os.environ, rules, missing, log)
            if on:
                cache.write(args.cache_out)
            for variant in variants:
                answers["variants"].setdefault(variant.key, {})[name] = entries[variant.key]
            state = rules.value(RULE, "service_off") if not on else rules.value(
                RULE, "service_incomplete" if counts["not_assessed"] else "service_complete")
            note = "; ".join("%s (%d)" % item for item in sorted(reasons.items())) \
                or missing[0]
            line = {"service": name, "parameter": row["parameter"],
                    "switch": yes if on else no, "state": state, "note": note,
                    "rows": len(variants)}
            line.update({name_: counts[name_] for name_ in
                         ("from_cache", "asked", "answer", "no_record", "not_assessed")})
            status.append(line)
            answers["services"].append(line)
            log("%s: %s; rows %d, from the cache %d, asked %d, answer %d, no record "
                "%d, not assessed %d" % (name, state, len(variants), counts["from_cache"],
                                         counts["asked"], counts["answer"],
                                         counts["no_record"], counts["not_assessed"]))
        Path(args.out_answers).write_text(
            json.dumps(answers, indent=1, sort_keys=True) + "\n")
        with open(args.out_status, "w") as handle:
            handle.write("\t".join(STATUS_COLUMNS) + "\n")
            for line in status:
                handle.write("\t".join(str(line[name]) for name in STATUS_COLUMNS) + "\n")
    except (ServiceError, AssetError, OSError, KeyError) as error:
        sys.stderr.write("report_variant_services: %s\n" % error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
