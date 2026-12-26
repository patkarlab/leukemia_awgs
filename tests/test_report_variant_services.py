#!/usr/bin/env python3
"""
test_report_variant_services.py

Tests the step that asks four outside services about the rows of the
clinical small-variant table of a case when its report is built
(bin/report_variant_services.py), with its services table, its rules table,
its module and its place in the workflow.

Every gene, position, description, answer, account and sample is made up.
No patient data, and no request leaves this machine: the services are a
function handed to the script in place of the network, or a stand-in that
listens on this machine only.

What may leave
--------------
  1. the tables                       the four services with the numbers of
                                      the targeted pipeline; what a services
                                      table is refused for; every word the
                                      script writes is a row of the rules
                                      table
  2. every request the script builds  read from its address and its body,
                                      not from what the script says of it:
                                      chromosome, position, last base,
                                      alleles, the description, the number
                                      of the service and fixed words, and
                                      nothing else
  3. what is refused                  a part of another kind; a request made
                                      by hand; a request to another address
The four services, against a function in place of the network
--------------------------------------------------------------
  4. GeneBe                           batches; answers taken by their own
                                      coordinates; a row the answer does
                                      not name
  5. CancerVar                        an answer, no record, the tier and
                                      the criteria read from it
  6. OncoKB                           the last base; a refused token ends
                                      the pass; no token, nothing asked;
                                      the treatments in short
  7. MobiDetails                      two requests; no record; a record
                                      that could not be had is not kept
  8. states and bounds                switched off; nothing asked outside;
                                      failures in a row; the pause after
                                      every request; no second try
  9. the cache                        its file; read first; a no record is
                                      kept; a file that is not a cache
 10. credentials                      in the heading of a request to their
                                      own service, and nowhere else
The step, against the stand-in
------------------------------
 11. a first run                      every row and service; the status
                                      table; the files kept; what the
                                      stand-in was sent, and with which
                                      heading
 12. a second run                     asks only what was not assessed
 13. nothing asked outside            the cache answers, nothing is sent
 14. services out of reach            the step does not fail
 15. a switch off, a token missing    that service is asked nothing
 16. the script stops                 on its own inputs only
The pipeline
------------
 17. the module and the workflow      the step, its switches, where its
                                      files go, and no credential by name
"""

import base64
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
SCRIPT = BIN / "report_variant_services.py"
SERVICES_TABLE = ASSETS / "small_variant_services.tsv"
SERVICE_RULES = ASSETS / "small_variant_service_rules.tsv"
RULES = ASSETS / "small_variant_rules.tsv"
MODULE = REPO / "modules" / "local" / "report_variant_services.nf"

sys.path.insert(0, str(BIN))
import report_variant_services as step  # noqa: E402
from small_variant_assets import Rules  # noqa: E402

SAMPLE = "MADEUP_SAMPLE_LABEL_7"
ACCOUNT, KEY, TOKEN = "madeup_account", "madeup_key_31415", "madeup_token_27182"
SECRETS = (KEY, TOKEN, base64.b64encode(f"{ACCOUNT}:{KEY}".encode()).decode())
WORDS = Rules(SERVICE_RULES)
TABLE_RULES = Rules(RULES)
MISSING = (TABLE_RULES.values("missing", "value")[0], TABLE_RULES.values("missing", "prefix")[0])
ANSWER, NO_RECORD, NOT_ASSESSED = (WORDS.value("services", "state_answer"),
                                   WORDS.value("services", "state_no_record"), MISSING[1])
SERVICES = {row["service"]: row for row in step.read_services(SERVICES_TABLE)}
FIXED = {"hg38", "GRCh38", "position", "variant", "exists", "cli"}
NAMES = {"genome", "queryType", "build", "chr", "pos", "ref", "alt", "genomicLocation",
         "referenceGenome"}
PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {str(detail)[:600]}")


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


def variant(chrom, pos, ref, alt, change=None):
    """A row of the table as the script holds it. `change` gives it a
    description on an accession no sequence has."""
    name = chrom[3:]
    number = {"X": 23, "Y": 24}.get(name) or int(name)
    description = f"NC_{number:06d}.99:g.{change}" if change else ""
    return step.Variant(f"{chrom}:{pos}:{ref}:{alt}", chrom, str(pos), ref, alt, description)


def reason(kind, service, **more):
    row = SERVICES[service]
    return WORDS.value("services_reason", kind).format(
        service=service, parameter=row["parameter"], names=" and ".join(row["credentials"]),
        column=row["needs_column"], **more)


class Wire:
    """In place of the network: answers by a function of the request and
    keeps what it was handed. `answer` gives (status, text), or an exception
    to raise."""

    def __init__(self, answer):
        self.answer, self.calls, self.pauses = answer, [], []

    def __call__(self, request, headers, timeout):
        self.calls.append((request, dict(headers), timeout))
        got = self.answer(request)
        if isinstance(got, Exception):
            raise got
        return got

    def sleep(self, seconds):
        self.pauses.append(seconds)


def ask(service, variants, wire, on=True, offline=False, environ=None, cache=None, **changes):
    row = dict(SERVICES[service])
    row.update(changes)
    cache = cache if cache is not None else step.Cache(service)
    said = []
    entries, counts, reasons = step.run_service(
        row, variants, cache, on, offline, environ or {}, WORDS, MISSING, said.append,
        transport=wire, sleep=wire.sleep)
    return entries, counts, cache, said


def read_out(request, endpoint):
    """(names, values) of everything a request holds besides the address of
    its service, read from the address and the body themselves."""
    if not request.url.startswith(endpoint):
        return None, None
    path, _, query = request.url[len(endpoint):].partition("?")
    values = [urllib.parse.unquote(part) for part in path.split("/") if part]
    names = []
    for name, value in urllib.parse.parse_qsl(query, keep_blank_values=True):
        names.append(name)
        values.extend(value.split(","))
    if request.body is not None:
        for item in json.loads(request.body):
            names.extend(item)
            values.extend(str(value) for value in item.values())
    return names, values


def of_the_row(v, more=()):
    """What a request about a row may hold."""
    last = str(int(v.pos) + len(v.ref) - 1) if v.ref.isalpha() else v.pos
    allowed = {step.bare(v.chrom), v.pos, last, v.ref, v.alt} | FIXED | set(more)
    if v.description:
        allowed.add(v.description)
    return allowed


# --------------------------------------------------------------------------
# answers in the form of each service
# --------------------------------------------------------------------------

def genebe_answer(request, leave_out=(), turn=True, more=()):
    asked = json.loads(request.body)
    entries = [dict(item, gene_symbol="MADEUPGENE", acmg_classification="Likely_benign")
               for item in asked if (item["chr"], item["pos"]) not in leave_out]
    entries.extend(more)
    if turn:
        entries.reverse()
    return 200, json.dumps({"variants": entries})


def cancervar_answer(tier="9#Tier_II_potential"):
    held = {"Cancervar": tier, "Build": "hg38", "Gene": "MADEUPGENE", "OPAI": 0.61}
    held.update({f"CBP_{n}": n % 3 for n in range(1, 13)})
    return 200, json.dumps(held)


def oncokb_answer():
    return 200, json.dumps({
        "oncogenic": "Likely Oncogenic", "hotspot": False,
        "treatments": [
            {"drugs": [{"drugName": "Madeupinib"}, {"drugName": "Madeupumab"}], "level": "LEVEL_1",
             "levelAssociatedCancerType": {"mainType": {"name": "Made-up leukaemia", "id": 9}},
             "pmids": ["10000001", "10000002"]},
            {"drugs": [{"drugName": "Madeupinib"}], "level": "LEVEL_R1",
             "levelAssociatedCancerType": {"mainType": "Made-up kind", "name": "Made-up name"},
             "pmids": []},
            "not a treatment"]})


def main():
    work = Path(tempfile.mkdtemp(prefix="report_services_test_"))
    script_text = SCRIPT.read_text()

    # ---- 1: the tables ---------------------------------------------------------
    print("1. the tables")
    numbers = {name: (row["timeout_s"], row["pause_s"], row["batch"]) for name, row in SERVICES.items()}
    check("the four services with the time limits, pauses and batches of the targeted pipeline",
          numbers == {"GeneBe": (60.0, 0.5, 100), "CancerVar": (30.0, 0.5, 1),
                      "OncoKB": (30.0, 0.2, 1), "MobiDetails": (30.0, 0.2, 1)}, numbers)
    check("every service of the table has its requests in the script, and the script no other",
          set(SERVICES) == set(step.ADAPTERS))
    check("one service needs its credential, one takes an account when there is one, two take none",
          {name: (row["credentials_needed"], row["credentials_as"], len(row["credentials"]))
           for name, row in SERVICES.items()} == {
              "GeneBe": ("no", "basic", 2), "CancerVar": ("no", ".", 0),
              "OncoKB": ("yes", "bearer", 1), "MobiDetails": ("no", ".", 0)})
    check("one service is asked by the description of VariantValidator",
          {name: row["needs_column"] for name, row in SERVICES.items()} == {
              "GeneBe": "", "CancerVar": "", "OncoKB": "", "MobiDetails": "VV_HGVSg"})
    good = [line for line in SERVICES_TABLE.read_text().splitlines()
            if line and not line.startswith("#")]
    header, first = good[0].split("\t"), good[1].split("\t")

    def refused_table(change, name):
        cells = list(first)
        for column, value in change.items():
            cells[header.index(column)] = value
        path = work / f"services_{name}.tsv"
        path.write_text("\n".join([good[0], "\t".join(cells)] + good[2:]) + "\n")
        try:
            step.read_services(path)
        except step.ServiceError as error:
            return str(error)
        return None

    for name, change in (
            ("a service the script has no requests for", {"service": "MadeUpService"}),
            ("an address that is not https", {"endpoint": "http://example.org/api"}),
            ("an address with a question in it", {"endpoint": "https://example.org/api?key=1"}),
            ("a credential needed and none named", {"credentials": ".", "credentials_as": ".",
                                                     "credentials_needed": "yes"}),
            ("an account with one name", {"credentials": "ONE_NAME"}),
            ("a batch of none", {"batch": "0"}),
            ("a time limit of none", {"timeout_s": "0"}),
            ("an order that is not a number", {"order": "first"}),
            ("an order twice", {"order": "2"})):
        check(f"a services table is refused for {name}",
              refused_table(change, name.replace(" ", "_")) is not None)
    path = work / "services_columns.tsv"
    path.write_text("\n".join("\t".join(line.split("\t")[:-1]) for line in good) + "\n")
    try:
        step.read_services(path)
        said = None
    except step.ServiceError as error:
        said = str(error)
    check("a services table is refused for other columns", said is not None)

    keys = set(re.findall(r'rules\.values?\(RULE, "([a-z_]+)"', script_text)) \
        | set(re.findall(r'rules\.integer\(RULE, "([a-z_]+)"', script_text))
    kinds = set(re.findall(r'Unreachable\("([a-z_]+)"', script_text)) \
        | set(re.findall(r'reason\("([a-z_]+)"', script_text)) \
        | set(re.findall(r'return None if .* else "([a-z_]+)"', script_text)) \
        | set(re.findall(r'rules\.value\(REASON, "([a-z_]+)"', script_text))
    check("every word the script writes is a row of the rules table",
          keys and all(WORDS.has("services", key) for key in keys)
          and len(kinds) >= 12 and all(WORDS.has("services_reason", kind) for kind in kinds),
          (sorted(keys), sorted(kinds)))
    check("the rules table holds no reason the script never gives",
          set(WORDS.keys("services_reason")) == kinds,
          sorted(set(WORDS.keys("services_reason")) ^ kinds))
    fields = dict(service="S", parameter="p", names="N", column="C", status=401,
                  error="E", failures=5, id="7", why="W")
    texts = [WORDS.value("services_reason", kind).format(**fields)
             for kind in WORDS.keys("services_reason")]
    check("every reason is a sentence of the fields the script gives it, and names no address",
          all(texts) and not any("://" in text or "{" in text for text in texts))
    check("the rows are asked by chromosome, position, reference and alternate",
          WORDS.values("services", "key_column") == ["Chr", "Start", "Ref", "Alt"])

    # ---- 2: every request the script builds -----------------------------------
    print("2. every request the script builds")
    rows = [variant("chr1", 1000, "A", "T", "1000A>T"),
            variant("chr2", 2000, "ACGT", "A", "2001_2003del"),
            variant("chrX", 3000, "G", "GTTA", "3000_3001insTTA"),
            variant("chr17", 4000, "CG", "TA", "4000_4001delinsTA"),
            variant("chr22", 123456789, "N", "A", "123456789N>A")]
    built = []
    for service, row in SERVICES.items():
        endpoint = row["endpoint"]
        if service == "GeneBe":
            built.append((service, endpoint, step.genebe_request(endpoint, rows), rows, ()))
            built.append((service, endpoint, step.genebe_request(endpoint, rows[:1]), rows[:1], ()))
        for v in rows:
            if service == "CancerVar":
                built.append((service, endpoint, step.cancervar_request(endpoint, v), [v], ()))
            if service == "OncoKB":
                built.append((service, endpoint, step.oncokb_request(endpoint, v), [v], ()))
            if service == "MobiDetails":
                built.append((service, endpoint, step.mobidetails_lookup_request(endpoint, v), [v], ()))
                built.append((service, endpoint,
                              step.mobidetails_record_request(endpoint, "70421"), [], ("70421",)))
    stray = []
    for service, endpoint, request, about, more in built:
        names, values = read_out(request, endpoint.rstrip("/"))
        allowed = set(more) | FIXED
        for v in about:
            allowed |= of_the_row(v)
        if names is None or not set(names) <= NAMES or not set(values) <= allowed:
            stray.append((service, request.url[:80], sorted(set(values or []) - allowed)))
    check(f"the {len(built)} requests hold coordinates, alleles, the description, the number of "
          f"the service and fixed words only", len(built) == 22 and not stray, stray[:3])
    check("each request is to the address of its service",
          all(request.url.startswith(endpoint.rstrip("/")) and request.service == service
              for service, endpoint, request, _about, _more in built))
    request = step.genebe_request(SERVICES["GeneBe"]["endpoint"], rows[:2])
    check("GeneBe is posted a list: chromosome without chr, the position as a number, the alleles",
          request.method == "POST" and json.loads(request.body) == [
              {"chr": "1", "pos": 1000, "ref": "A", "alt": "T"},
              {"chr": "2", "pos": 2000, "ref": "ACGT", "alt": "A"}]
          and request.url.endswith("?genome=hg38"))
    request = step.cancervar_request(SERVICES["CancerVar"]["endpoint"], rows[0])
    check("CancerVar is asked by position",
          request.method == "GET" and request.body is None and request.url.endswith(
              "?queryType=position&build=hg38&chr=1&pos=1000&ref=A&alt=T"))
    ends = [urllib.parse.parse_qs(urllib.parse.urlsplit(
        step.oncokb_request(SERVICES["OncoKB"]["endpoint"], v).url).query) for v in rows[:4]]
    check("OncoKB is asked with the last base of the reference: the position plus its length less one",
          [e["genomicLocation"][0] for e in ends] == [
              "1,1000,1000,A,T", "2,2000,2003,ACGT,A", "X,3000,3000,G,GTTA", "17,4000,4001,CG,TA"]
          and all(e["referenceGenome"] == ["GRCh38"] for e in ends))
    lookup = step.mobidetails_lookup_request(SERVICES["MobiDetails"]["endpoint"], rows[0])
    record = step.mobidetails_record_request(SERVICES["MobiDetails"]["endpoint"], "70421")
    check("MobiDetails is asked by the description, and then for the record by its number",
          lookup.url == SERVICES["MobiDetails"]["endpoint"] + "/variant/exists/NC_000001.99%3Ag.1000A%3ET"
          and record.url == SERVICES["MobiDetails"]["endpoint"] + "/variant/70421/cli/"
          and lookup.method == record.method == "GET" and lookup.body is None)
    check("what the script says a request is made of is what it holds",
          all(sorted(str(value) for _kind, value in request.parts) == sorted(read_out(
              request, endpoint.rstrip("/"))[1]) for _s, endpoint, request, _a, _m in built))

    # ---- 3: what is refused ---------------------------------------------------
    print("3. what is refused")
    endpoint = SERVICES["CancerVar"]["endpoint"]

    def refused(**parts):
        try:
            step.build("CancerVar", "GET", endpoint, **parts)
        except step.ServiceError as error:
            return str(error)
        return None

    for name, parts in (
            ("a sample label as a word", dict(path=[("word", SAMPLE)])),
            ("a gene as a word", dict(path=[("word", "MADEUPGENE")])),
            ("a sample label in the query", dict(query=[("sample", [("word", SAMPLE)])])),
            ("a sample label in the body", dict(body=[{"sample": ("word", SAMPLE)}])),
            ("a chromosome with chr", dict(query=[("chr", [("chromosome", "chr1")])])),
            ("a position with a space", dict(query=[("pos", [("position", "1000 ")])])),
            ("a position that is a count below one", dict(query=[("pos", [("position", "0")])])),
            ("an allele of other letters", dict(query=[("ref", [("allele", "ACGU")])])),
            ("a symbolic allele", dict(query=[("alt", [("allele", "<ITD>")])])),
            ("a description on a chromosome name", dict(path=[("description", "chr1:g.1000A>T")])),
            ("a description with a label after it",
             dict(path=[("description", "NC_000001.99:g.1000A>T " + SAMPLE)])),
            ("a transcript description", dict(path=[("description", "NM_000001.9:c.10A>T")])),
            ("a number of the service with letters", dict(path=[("service_id", "70421x")])),
            ("a kind the script does not have", dict(path=[("label", "1000")]))):
        said = refused(**parts)
        check(f"refused: {name}", said is not None and "was not sent" in said, said)
    check("the refusal names the service and never more than the start of the part",
          SAMPLE[:10] in refused(path=[("word", SAMPLE * 9)])
          and len(refused(path=[("word", SAMPLE * 9)])) < 140)
    wire = Wire(lambda request: (200, "{}"))
    sender = step.Sender(SERVICES["CancerVar"], {}, WORDS, wire, wire.sleep)
    by_hand = step.Request("CancerVar", "GET", endpoint + "?sample=" + SAMPLE, None,
                           (("word", SAMPLE),))
    elsewhere = step.Request("CancerVar", "GET", "https://example.org/other?chr=1", None,
                             (("chromosome", "1"),))
    other = step.Request("OncoKB", "GET", endpoint + "?chr=1", None, (("chromosome", "1"),))
    said = []
    for request in (by_hand, elsewhere, other):
        try:
            sender.json(request)
            said.append(None)
        except step.ServiceError as error:
            said.append(str(error))
    check("a request made by hand with another part, to another address, or of another service is "
          "not sent", all(said) and not wire.calls and not wire.pauses, said)

    # ---- 4: GeneBe -----------------------------------------------------------
    print("4. GeneBe")
    five = [variant("chr1", 1000 + n, "A", "T") for n in range(5)]
    wire = Wire(lambda request: genebe_answer(request))
    entries, counts, cache, _said = ask("GeneBe", five, wire, batch=2)
    check("the rows are asked in batches of the table, each row once",
          [len(json.loads(call[0].body)) for call in wire.calls] == [2, 2, 1]
          and counts["asked"] == 5 and counts["answer"] == 5)
    check("an answer in another order is taken by its own coordinates",
          all(entries[v.key]["state"] == ANSWER and entries[v.key]["answer"]["pos"] == int(v.pos)
              for v in five))
    wire = Wire(lambda request: genebe_answer(request, leave_out={("1", 1002)}, turn=False,
                                              more=[{"chr": "9", "pos": 5, "ref": "A", "alt": "T"},
                                                    "not an entry"]))
    entries, counts, cache, _said = ask("GeneBe", five, wire)
    check("a row the answer does not name is not assessed, and gets no neighbour's answer",
          entries[five[2].key] == {"state": NOT_ASSESSED, "note": reason("no_entry", "GeneBe")}
          and [entries[v.key]["answer"]["pos"] for v in five if v != five[2]] == [1000, 1001, 1003, 1004]
          and counts["not_assessed"] == 1 and counts["answer"] == 4)
    check("an entry for a row that was not asked about is not kept",
          sorted(cache.entries) == sorted(v.key for v in five if v != five[2]))
    wire = Wire(lambda request: (200, json.dumps([dict(item) for item in json.loads(request.body)])))
    entries, counts, _cache, _said = ask("GeneBe", five[:2], wire)
    check("an answer that is a bare list is read too", counts["answer"] == 2)
    wire = Wire(lambda request: (200, json.dumps({"message": "made up"})))
    entries, counts, cache, _said = ask("GeneBe", five[:2], wire)
    check("an answer without a list is not read, and nothing is kept",
          all(entries[v.key] == {"state": NOT_ASSESSED, "note": reason("not_read", "GeneBe")}
              for v in five[:2]) and not cache.entries)
    check("the time limit of the table is handed on",
          wire.calls[0][2] == SERVICES["GeneBe"]["timeout_s"])

    # ---- 5: CancerVar --------------------------------------------------------
    print("5. CancerVar")
    three = [variant("chr3", 500, "G", "A"), variant("chr3", 600, "GA", "G"),
             variant("chr3", 700, "T", "C")]
    turn = iter([cancervar_answer(), (200, ""), (200, json.dumps({"Gene": "MADEUPGENE"}))])
    wire = Wire(lambda request: next(turn))
    entries, counts, cache, _said = ask("CancerVar", three, wire)
    check("one request per row", len(wire.calls) == 3 and counts["asked"] == 3)
    check("an answer with a tier is an answer",
          entries[three[0].key]["state"] == ANSWER
          and entries[three[0].key]["answer"]["Cancervar"] == "9#Tier_II_potential")
    check("an empty answer, and an answer without a tier, are a no record that is kept",
          all(entries[v.key]["state"] == NO_RECORD and entries[v.key]["derived"] == {}
              and entries[v.key]["note"] == WORDS.value("services", "note_no_record").format(
                  service="CancerVar") for v in three[1:])
          and [cache.entries[v.key]["found"] for v in three] == [True, False, False])
    derived = entries[three[0].key]["derived"]
    check("the tier is read from its field: the points, the tier, and the tier as it was received",
          (derived["tier_points"], derived["tier"], derived["tier_as_received"])
          == ("9", "Tier_II", "Tier_II_potential"))
    check("the criteria stand in the order of their numbers",
          [c["id"] for c in derived["criteria"]] == [f"CBP_{n}" for n in range(1, 13)]
          and [c["score"] for c in derived["criteria"]] == [n % 3 for n in range(1, 13)])
    check("a tier field of another form gives no tier",
          step.ADAPTERS["CancerVar"].derived({"Cancervar": "made up"})
          == {"tier": "", "tier_as_received": "", "tier_points": "", "criteria": []})
    wire = Wire(lambda request: (200, json.dumps(["a list"])))
    entries, _counts, cache, _said = ask("CancerVar", three[:1], wire)
    check("an answer that is no record of fields is not read",
          entries[three[0].key]["note"] == reason("not_read", "CancerVar") and not cache.entries)

    # ---- 6: OncoKB -----------------------------------------------------------
    print("6. OncoKB")
    token = {"ONCOKB_TOKEN": TOKEN}
    wire = Wire(lambda request: oncokb_answer())
    entries, counts, cache, _said = ask("OncoKB", three, wire, environ=token)
    check("one request per row, with the token in its heading",
          len(wire.calls) == 3 and all(call[1].get("Authorization") == "Bearer " + TOKEN
                                       for call in wire.calls) and counts["answer"] == 3)
    short = entries[three[0].key]["derived"]["treatments"]
    check("the treatments in short: the drugs, the level, the kind of cancer by its name, the articles",
          short == [{"drugs": "Madeupinib + Madeupumab", "level": "LEVEL_1",
                     "cancer_type": "Made-up leukaemia", "pmids": "10000001, 10000002"},
                    {"drugs": "Madeupinib", "level": "LEVEL_R1", "cancer_type": "Made-up kind",
                     "pmids": ""}], short)
    for status in sorted(int(v) for v in WORDS.values("services", "refused_status")):
        wire = Wire(lambda request, status=status: (status, ""))
        entries, counts, cache, said = ask("OncoKB", three, wire, environ=token)
        text = reason("refused", "OncoKB", status=status)
        check(f"a token refused with {status} ends the pass: the rest is not asked",
              len(wire.calls) == 1 and counts["asked"] == 1 and not cache.entries
              and all(entries[v.key] == {"state": NOT_ASSESSED, "note": text} for v in three)
              and any(text in line for line in said), (len(wire.calls), said))
    wire = Wire(lambda request: oncokb_answer())
    entries, counts, cache, _said = ask("OncoKB", three, wire, environ={})
    check("without its token in the environment nothing is asked",
          not wire.calls and counts["asked"] == 0 and all(
              entries[v.key] == {"state": NOT_ASSESSED, "note": reason("no_credential", "OncoKB")}
              for v in three) and "ONCOKB_TOKEN" in reason("no_credential", "OncoKB"))
    wire = Wire(lambda request: (200, json.dumps([1, 2])))
    entries, _counts, cache, _said = ask("OncoKB", three[:1], wire, environ=token)
    check("an answer that is no record of fields is not read",
          entries[three[0].key]["note"] == reason("not_read", "OncoKB") and not cache.entries)

    # ---- 7: MobiDetails ------------------------------------------------------
    print("7. MobiDetails")
    described = [variant("chr5", 100, "A", "G", "100A>G"), variant("chr5", 200, "C", "T", "200C>T"),
                 variant("chr5", 300, "G", "C", "300G>C"), variant("chr5", 400, "T", "A"),
                 step.Variant("chr5:500:.:<ITD>", "chr5", "500", ".", "<ITD>",
                              "NC_000005.99:g.500_530dup")]

    def mobi(request):
        if "/variant/exists/" in request.url:
            if "100A" in request.url:
                return 200, json.dumps({"mobidetails_id": 70421,
                                        "url": "https://example.org/made-up/70421"})
            if "200C" in request.url:
                return 200, json.dumps({"mobidetails_warning": "made up: not held"})
            if "300G" in request.url:
                return 200, json.dumps({"mobidetails_id": 70422})
            return 200, json.dumps({"mobidetails_id": 70423})
        if "/variant/70421/cli/" in request.url or "/variant/70423/cli/" in request.url:
            return 200, json.dumps({"gene": {"symbol": "MADEUPGENE"}})
        return 500, ""

    wire = Wire(mobi)
    entries, counts, cache, said = ask("MobiDetails", described, wire)
    check("a row without a description is not asked about",
          entries[described[3].key] == {"state": NOT_ASSESSED,
                                        "note": reason("no_description", "MobiDetails")}
          and "VV_HGVSg" in reason("no_description", "MobiDetails")
          and not any("400T" in call[0].url for call in wire.calls))
    check("a variant it holds is asked for twice: whether it is there, then its record",
          [call[0].url.rsplit("/api", 1)[1] for call in wire.calls[:2]]
          == ["/variant/exists/NC_000005.99%3Ag.100A%3EG", "/variant/70421/cli/"]
          and entries[described[0].key]["state"] == ANSWER
          and entries[described[0].key]["answer"] == {
              "mobidetails_id": 70421, "url": "https://example.org/made-up/70421",
              "record": {"gene": {"symbol": "MADEUPGENE"}}})
    check("a variant it does not hold is a no record that is kept, with what it said",
          entries[described[1].key]["state"] == NO_RECORD
          and cache.entries[described[1].key]["found"] is False
          and cache.entries[described[1].key]["answer"] == {"mobidetails_warning": "made up: not held"})
    text = reason("record_not_read", "MobiDetails", id="70422",
                  why=reason("http", "MobiDetails", status=500))
    check("a variant it holds whose record could not be had is not assessed, and is not kept",
          entries[described[2].key] == {"state": NOT_ASSESSED, "note": text}
          and described[2].key not in cache.entries, entries[described[2].key])
    check("a row with a description and no alleles is asked about",
          entries[described[4].key]["state"] == ANSWER and counts["asked"] == 4)
    for name, body in (("neither a number nor a warning", {"mobidetails_error": "made up"}),
                       ("a number that is none", {"mobidetails_id": "70421/../x"}),
                       ("a list", ["made up"])):
        wire = Wire(lambda request, body=body: (200, json.dumps(body)))
        entries, _counts, cache, _said = ask("MobiDetails", described[:1], wire)
        check(f"an answer with {name} is not read, and no record is asked for",
              entries[described[0].key] == {"state": NOT_ASSESSED,
                                            "note": reason("not_read", "MobiDetails")}
              and len(wire.calls) == 1 and not cache.entries)

    # ---- 8: states and bounds ------------------------------------------------
    print("8. states and bounds")
    many = [variant("chr7", 1000 + n, "A", "C") for n in range(12)]
    wire = Wire(lambda request: cancervar_answer())
    entries, counts, cache, _said = ask("CancerVar", many, wire, on=False)
    check("a service that is switched off is asked nothing, and every row says so with the parameter",
          not wire.calls and counts["not_assessed"] == 12 and all(
              entries[v.key] == {"state": NOT_ASSESSED, "note": reason("off", "CancerVar")}
              for v in many) and SERVICES["CancerVar"]["parameter"] in reason("off", "CancerVar"))
    held = step.Cache("CancerVar")
    held.put(many[0].key, True, {"Cancervar": "2#Tier_IV_benign"})
    held.put(many[1].key, False, {})
    entries, counts, cache, _said = ask("CancerVar", many[:4], wire, offline=True, cache=held)
    check("a run that asks nothing outside reads the cache and leaves the rest not assessed",
          not wire.calls and [entries[v.key]["state"] for v in many[:4]]
          == [ANSWER, NO_RECORD, NOT_ASSESSED, NOT_ASSESSED]
          and entries[many[2].key]["note"] == reason("offline", "CancerVar")
          and counts["from_cache"] == 2 and counts["asked"] == 0)
    most = WORDS.integer("services", "failures_in_a_row_max")
    wire = Wire(lambda request: (500, ""))
    entries, counts, cache, said = ask("CancerVar", many, wire)
    check("after the number of failures in a row of the rules table the rest is not asked",
          len(wire.calls) == most == 5 and counts["asked"] == most
          and [entries[v.key]["note"] for v in many] == [reason("http", "CancerVar", status=500)] * most
          + [reason("down", "CancerVar", failures=most)] * (len(many) - most)
          and not cache.entries and any("in a row" in line for line in said))
    turn = iter([(500, "")] * 4 + [cancervar_answer()] + [(500, "")] * 4 + [cancervar_answer()] * 3)
    wire = Wire(lambda request: next(turn))
    entries, counts, cache, _said = ask("CancerVar", many, wire)
    check("an answer in between starts the count anew",
          len(wire.calls) == 12 and counts["answer"] == 4 and counts["not_assessed"] == 8)
    check("no row is asked about twice in a run, whatever the answer",
          len({call[0].url for call in wire.calls}) == 12)
    check("the pause of the table follows every request, the failed ones too",
          wire.pauses == [SERVICES["CancerVar"]["pause_s"]] * 12)
    wire = Wire(lambda request: step.Unreachable("unreachable", error="MadeUpError"))
    entries, counts, cache, _said = ask("CancerVar", many[:2], wire)
    check("a service out of reach leaves the row not assessed with the kind of the failure, and "
          "the pause is still made",
          all(entries[v.key] == {"state": NOT_ASSESSED, "note": reason(
              "unreachable", "CancerVar", error="MadeUpError")} for v in many[:2])
          and len(wire.pauses) == 2)
    wire = Wire(lambda request: (200, "<html>made up</html>"))
    entries, _counts, _cache, _said = ask("CancerVar", many[:1], wire)
    check("an answer that is not JSON is not read",
          entries[many[0].key]["note"] == reason("not_read", "CancerVar"))
    wire = Wire(lambda request: (401, ""))
    entries, counts, _cache, _said = ask("GeneBe", many[:3], wire, environ={})
    check("a refusal where no credential was sent is a failure like another",
          entries[many[0].key]["note"] == reason("http", "GeneBe", status=401) and len(wire.calls) == 1)

    # ---- 9: the cache --------------------------------------------------------
    print("9. the cache")
    folder = work / "cache"
    wire = Wire(lambda request: next(turn))
    turn = iter([cancervar_answer(), (200, ""), (500, "")])
    entries, counts, cache, _said = ask("CancerVar", three, wire)
    written = cache.write(folder)
    kept = json.loads(written.read_text())
    check("the file of a service: its name, its form, an entry per answer and per no record, each "
          "with its minute",
          written.name == "CancerVar.cache.json" and kept["format"] == 1 and kept["service"] == "CancerVar"
          and sorted(kept["entries"]) == sorted(v.key for v in three[:2])
          and [kept["entries"][v.key]["found"] for v in three[:2]] == [True, False]
          and all(re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d UTC$", e["fetched_at"])
                  for e in kept["entries"].values()))
    check("a row that was not assessed is not in it, and nothing else lies in the folder",
          three[2].key not in kept["entries"] and [p.name for p in folder.iterdir()] == [written.name])
    wire = Wire(lambda request: cancervar_answer("11#Tier_I_strong"))
    again, counts, cache, _said = ask("CancerVar", three, wire, cache=step.Cache("CancerVar", folder))
    check("the cache is read first: only the row it does not hold is asked about",
          len(wire.calls) == 1 and "pos=700" in wire.calls[0][0].url
          and counts["from_cache"] == 2 and counts["asked"] == 1
          and [again[v.key]["cached"] for v in three] == [True, True, False]
          and again[three[0].key]["answer"] == entries[three[0].key]["answer"]
          and again[three[0].key]["fetched_at"] == entries[three[0].key]["fetched_at"]
          and again[three[1].key]["state"] == NO_RECORD)
    check("a cache without an entry writes no file", step.Cache("GeneBe").write(folder) is None)
    said = []
    for name, text in (("not_json", "made up"), ("other_form", json.dumps({"format": 2, "service": "CancerVar", "entries": {}})),
                       ("other_service", json.dumps({"format": 1, "service": "GeneBe", "entries": {}}))):
        bad = work / f"cache_{name}"
        bad.mkdir()
        (bad / "CancerVar.cache.json").write_text(text)
        lines = []
        said.append((step.Cache("CancerVar", bad, lines.append).entries, len(lines)))
    check("a file that is not a cache of the service is said so and written anew",
          said == [({}, 1)] * 3, said)
    odd = work / "cache_odd"
    odd.mkdir()
    (odd / "CancerVar.cache.json").write_text(json.dumps({"format": 1, "service": "CancerVar", "entries": {
        "a": {"found": True, "fetched_at": "x", "answer": {"k": 1}},
        "b": {"found": "yes", "answer": {}}, "c": {"found": True, "answer": "text"}, "d": 5}}))
    check("an entry that is not an entry is left out",
          sorted(step.Cache("CancerVar", odd).entries) == ["a"])
    check("a folder without the file is an empty cache",
          step.Cache("CancerVar", work / "no_such_folder").entries == {})

    # ---- 10: credentials -----------------------------------------------------
    print("10. credentials")
    account = {"GENEBE_USER": ACCOUNT, "GENEBE_KEY": KEY, "ONCOKB_TOKEN": TOKEN}
    wire = Wire(lambda request: genebe_answer(request))
    entries, counts, cache, said = ask("GeneBe", five, wire, environ=account)
    check("the account of a service goes into the heading of its request",
          wire.calls[0][1].get("Authorization") == "Basic " + SECRETS[2])
    check("the heading names the client in general words and nobody",
          wire.calls[0][1]["User-Agent"] == "variant-annotation-client/0.1"
          and set(wire.calls[0][1]) == {"User-Agent", "Accept", "Content-Type", "Authorization"})
    wire_none = Wire(lambda request: genebe_answer(request))
    ask("GeneBe", five, wire_none, environ={"GENEBE_USER": ACCOUNT})
    check("a service that takes an account when there is one is asked without a heading when the "
          "environment holds half of it",
          len(wire_none.calls) == 1 and "Authorization" not in wire_none.calls[0][1])
    wire_other = Wire(lambda request: cancervar_answer())
    ask("CancerVar", three, wire_other, environ=account)
    check("a service that names no credential is sent none, whatever the environment holds",
          all("Authorization" not in call[1] for call in wire_other.calls))
    everything = json.dumps([entries, dict(counts), cache.entries, said]) + "".join(
        call[0].url + (call[0].body or b"").decode() + repr(call[0].parts)
        for call in wire.calls + wire_other.calls)
    check("no credential is in a request, an answer, the cache or a line of the log",
          not any(secret in everything for secret in SECRETS))
    check("the script reads the environment by the names of the services table only",
          not re.search(r"GENEBE|ONCOKB_TOKEN", script_text.split('"""', 2)[2])
          and "getpass" not in script_text and "argv" not in script_text.split("def main", 1)[0])

    # ---- 11: a first run, against the stand-in --------------------------------
    print("11. a first run, against the stand-in")
    server = Standin()
    address = f"http://127.0.0.1:{server.port}"
    table = work / "clinical.tsv"
    lines = ["# made-up clinical table",
             "\t".join(["Sample", "Chr", "Start", "End", "Ref", "Alt", "Gene", "HGVSp", "VV_HGVSg"])]
    for chrom, pos, end, ref, alt, gene, protein, described_as in (
            ("chr1", 1000, 1000, "A", "T", "MADEUPGENEA", "p.(Madeup1Gly)", "NC_000001.99:g.1000A>T"),
            ("chr2", 2000, 2001, "AC", "A", "MADEUPGENEB", "p.(Madeup2fs)", "NC_000002.99:g.2001del"),
            ("chrX", 3000, 3000, "G", "GTT", "MADEUPGENEC", "p.(Madeup3dup)", "."),
            ("chr8", 4000, 4030, ".", "<ITD>", "MADEUPGENED", ".", "NC_000008.99:g.4000_4030dup"),
            ("chr1", 1000, 1000, "A", "T", "MADEUPGENEA", "p.(Madeup1Gly)", "NC_000001.99:g.1000A>T")):
        lines.append("\t".join(str(c) for c in (SAMPLE, chrom, pos, end, ref, alt, gene, protein,
                                               described_as)))
    table.write_text("\n".join(lines) + "\n")
    keys = ["chr1:1000:A:T", "chr2:2000:AC:A", "chrX:3000:G:GTT", "chr8:4000:.:<ITD>"]
    environ = dict(os.environ, no_proxy="127.0.0.1,localhost", NO_PROXY="127.0.0.1,localhost",
                   GENEBE_USER=ACCOUNT, GENEBE_KEY=KEY, ONCOKB_TOKEN=TOKEN,
                   PYTHONDONTWRITEBYTECODE="1")
    for name in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
        environ.pop(name, None)
    pauses = work / "services_fast.tsv"
    fast = []
    for line in good:
        cells = line.split("\t")
        if cells[0] != "order":
            cells[header.index("pause_s")] = "0"
            cells[header.index("timeout_s")] = "5"
        fast.append("\t".join(cells))
    pauses.write_text("\n".join(fast) + "\n")
    routes = {"GeneBe": "/genebe", "CancerVar": "/cancervar", "OncoKB": "/oncokb", "MobiDetails": "/mobi"}

    def run_step(name, switches=None, cache_in=None, offline=False, env=None, base=None,
                 services=pauses, table_path=table, leave_out=None):
        out = work / name
        out.mkdir()
        command = [sys.executable, str(SCRIPT), "--table", str(table_path), "--services", str(services),
                   "--rules", str(RULES), "--service-rules", str(SERVICE_RULES),
                   "--cache-out", str(out), "--out-answers", str(out / "answers.json"),
                   "--out-status", str(out / "status.tsv")]
        for service, row in SERVICES.items():
            if service != leave_out:
                command += ["--parameter", f"{row['parameter']}={(switches or {}).get(service, 'true')}"]
            command += ["--endpoint", f"{service}={(base or address) + routes[service]}"]
        if cache_in:
            command += ["--cache-in", str(cache_in)]
        if offline:
            command.append("--offline")
        server.seen.clear()
        done = subprocess.run(command, capture_output=True, text=True, env=env or environ, timeout=300)
        answers = json.loads((out / "answers.json").read_text()) if (out / "answers.json").is_file() else None
        status = [line.split("\t") for line in (out / "status.tsv").read_text().splitlines()] \
            if (out / "status.tsv").is_file() else None
        return done, answers, status, out, list(server.seen)

    done, answers, status, out, seen = run_step("first")
    check("the step ends well", done.returncode == 0 and answers is not None, done.stderr[-600:])
    states = {key: {service: entry["state"] for service, entry in answers["variants"][key].items()}
              for key in answers["variants"]} if answers else {}
    check("one entry per row of the table, a row that stands twice once, each with every service",
          sorted(states) == sorted(keys)
          and all(sorted(entry) == sorted(SERVICES) for entry in states.values()), states)
    check("each row and service reads an answer, a no record, or not assessed",
          states == {
              keys[0]: dict.fromkeys(SERVICES, ANSWER),
              keys[1]: {"GeneBe": ANSWER, "CancerVar": NO_RECORD, "OncoKB": ANSWER,
                        "MobiDetails": NO_RECORD},
              keys[2]: {"GeneBe": NOT_ASSESSED, "CancerVar": ANSWER, "OncoKB": ANSWER,
                        "MobiDetails": NOT_ASSESSED},
              keys[3]: dict.fromkeys(SERVICES, NOT_ASSESSED)}, states)
    notes = {key: {service: entry["note"] for service, entry in answers["variants"][key].items()}
             for key in keys}
    check("a row that is not assessed says why",
          notes[keys[2]]["GeneBe"] == reason("no_entry", "GeneBe")
          and notes[keys[2]]["MobiDetails"] == reason("no_description", "MobiDetails")
          and all(notes[keys[3]][s] == reason("no_alleles", s) for s in ("GeneBe", "CancerVar", "OncoKB"))
          and notes[keys[3]]["MobiDetails"] == reason(
              "record_not_read", "MobiDetails", id="70424",
              why=reason("http", "MobiDetails", status=500)), notes[keys[3]])
    check("the file names the columns of its keys and the words of its states",
          answers["format"] == 1 and answers["key_columns"] == ["Chr", "Start", "Ref", "Alt"]
          and answers["words"] == {"answer": ANSWER, "no_record": NO_RECORD,
                                   "not_assessed": NOT_ASSESSED, "missing": MISSING[0]})
    check("the status table: one line per service in the columns of the script, no empty cell",
          status is not None and tuple(status[0]) == step.STATUS_COLUMNS
          and [line[0] for line in status[1:]] == list(SERVICES)
          and all(len(line) == len(status[0]) and all(cell.strip() for cell in line) for line in status))
    count = {line[0]: dict(zip(status[0][5:], (int(c) for c in line[5:]))) for line in status[1:]}
    check("its counts are those of the rows",
          count == {
              "GeneBe": dict(rows=4, from_cache=0, asked=3, answer=2, no_record=0, not_assessed=2),
              "CancerVar": dict(rows=4, from_cache=0, asked=3, answer=2, no_record=1, not_assessed=1),
              "OncoKB": dict(rows=4, from_cache=0, asked=3, answer=3, no_record=0, not_assessed=1),
              "MobiDetails": dict(rows=4, from_cache=0, asked=3, answer=1, no_record=1, not_assessed=2)},
          count)
    check("every service is on and incomplete, with its reasons counted",
          all(line[2] == WORDS.value("services", "switch_on")
              and line[3] == WORDS.value("services", "service_incomplete") for line in status[1:])
          and status[1][4] == "; ".join(sorted([reason("no_alleles", "GeneBe") + " (1)",
                                                reason("no_entry", "GeneBe") + " (1)"])))
    kept = {path.name: json.loads(path.read_text()) for path in sorted(out.glob("*.cache.json"))}
    check("the answers kept: one file per service, with every answer and no record and nothing else",
          {name: sorted(held["entries"]) for name, held in kept.items()} == {
              "GeneBe.cache.json": sorted(keys[:2]), "CancerVar.cache.json": sorted(keys[:3]),
              "OncoKB.cache.json": sorted(keys[:3]), "MobiDetails.cache.json": sorted(keys[:2])}
          and sorted(p.name for p in out.iterdir()) == sorted(list(kept) + ["answers.json", "status.tsv"]))
    paths = [(method, path) for method, path, _h, _b in seen]
    check("what the stand-in was sent: one list, and one request per row and service",
          sorted(paths) == sorted([
              ("POST", "/genebe?genome=hg38"),
              ("GET", "/cancervar?queryType=position&build=hg38&chr=1&pos=1000&ref=A&alt=T"),
              ("GET", "/cancervar?queryType=position&build=hg38&chr=2&pos=2000&ref=AC&alt=A"),
              ("GET", "/cancervar?queryType=position&build=hg38&chr=X&pos=3000&ref=G&alt=GTT"),
              ("GET", "/oncokb?genomicLocation=1%2C1000%2C1000%2CA%2CT&referenceGenome=GRCh38"),
              ("GET", "/oncokb?genomicLocation=2%2C2000%2C2001%2CAC%2CA&referenceGenome=GRCh38"),
              ("GET", "/oncokb?genomicLocation=X%2C3000%2C3000%2CG%2CGTT&referenceGenome=GRCh38"),
              ("GET", "/mobi/variant/exists/NC_000001.99%3Ag.1000A%3ET"),
              ("GET", "/mobi/variant/70421/cli/"),
              ("GET", "/mobi/variant/exists/NC_000002.99%3Ag.2001del"),
              ("GET", "/mobi/variant/exists/NC_000008.99%3Ag.4000_4030dup"),
              ("GET", "/mobi/variant/70424/cli/")]), sorted(paths))
    sent = " ".join(path + " " + body for _m, path, _h, body in seen)
    check("no request holds the sample label, a gene, a protein change or a cell of another column",
          not any(word in sent for word in (SAMPLE, "MADEUPGENE", "Madeup", "p.(")), sent[:300])
    check("the credentials are in the heading of the requests to their own service only",
          all((headers.get("Authorization") == "Basic " + SECRETS[2]) if path.startswith("/genebe")
              else (headers.get("Authorization") == "Bearer " + TOKEN) if path.startswith("/oncokb")
              else "Authorization" not in headers for _m, path, headers, _b in seen)
          and not any(secret in sent for secret in SECRETS))
    check("every request names the client in general words",
          all(headers.get("User-Agent") == "variant-annotation-client/0.1" for _m, _p, headers, _b in seen))
    written = done.stdout + done.stderr + "".join(p.read_text() for p in out.iterdir())
    check("no credential and no sample label is in a file the step wrote or in what it printed",
          not any(word in written for word in SECRETS + (ACCOUNT, SAMPLE)))
    check("what it printed names no address",
          "http" not in done.stderr and "127.0.0.1" not in done.stderr and done.stdout == "")

    # ---- 12: a second run ----------------------------------------------------
    print("12. a second run")
    done2, answers2, status2, out2, seen2 = run_step("second", cache_in=out)
    check("with the files kept, only what was not assessed is asked again",
          done2.returncode == 0 and sorted((m, p) for m, p, _h, _b in seen2) == sorted([
              ("POST", "/genebe?genome=hg38"),
              ("GET", "/mobi/variant/exists/NC_000008.99%3Ag.4000_4030dup"),
              ("GET", "/mobi/variant/70424/cli/")])
          and json.loads(seen2[0][3]) == [{"chr": "X", "pos": 3000, "ref": "G", "alt": "GTT"}],
          [(m, p) for m, p, _h, _b in seen2])
    same = all(answers2["variants"][key][service]["state"] == answers["variants"][key][service]["state"]
               and answers2["variants"][key][service].get("answer") == answers["variants"][key][service].get("answer")
               and answers2["variants"][key][service].get("fetched_at")
               == answers["variants"][key][service].get("fetched_at")
               for key in keys for service in SERVICES)
    check("the answers are those of the first run, with their minute, and are marked as read from "
          "the cache", same and all(entry["cached"] is True for key in keys
                                    for entry in answers2["variants"][key].values() if "cached" in entry))
    check("the files kept are written whole again",
          {p.name: json.loads(p.read_text()) for p in out2.glob("*.cache.json")} == kept)
    check("the folder that was read is not written to",
          {p.name: json.loads(p.read_text()) for p in out.glob("*.cache.json")} == kept
          and sorted(p.name for p in out.iterdir()) == sorted(list(kept) + ["answers.json", "status.tsv"]))

    # ---- 13: nothing asked outside --------------------------------------------
    print("13. nothing asked outside")
    done3, answers3, status3, out3, seen3 = run_step("offline", cache_in=out, offline=True)
    check("nothing is sent", done3.returncode == 0 and seen3 == [])
    check("the cache answers, and the rest says that the run asks nothing outside",
          [answers3["variants"][key]["CancerVar"]["state"] for key in keys]
          == [ANSWER, NO_RECORD, ANSWER, NOT_ASSESSED]
          and answers3["variants"][keys[2]]["GeneBe"]["note"] == reason("offline", "GeneBe")
          and answers3["variants"][keys[3]]["MobiDetails"]["note"] == reason("offline", "MobiDetails"))
    done4, answers4, _status4, out4, seen4 = run_step("offline_empty", offline=True)
    check("without a cache every row that can be asked about says so, and no file is kept",
          done4.returncode == 0 and seen4 == [] and not list(out4.glob("*.cache.json"))
          and all(entry["state"] == NOT_ASSESSED for key in keys
                  for entry in answers4["variants"][key].values()))

    # ---- 14: services out of reach ---------------------------------------------
    print("14. services out of reach")
    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    nowhere = f"http://127.0.0.1:{closed.getsockname()[1]}"
    closed.close()
    done5, answers5, status5, out5, _seen5 = run_step("down", base=nowhere)
    check("the step does not fail", done5.returncode == 0 and answers5 is not None, done5.stderr[-400:])
    check("every row is not assessed, with the kind of the failure and no address",
          all(entry["state"] == NOT_ASSESSED for key in keys for entry in answers5["variants"][key].values())
          and answers5["variants"][keys[0]]["CancerVar"]["note"].startswith(
              reason("unreachable", "CancerVar", error="").split("(")[0])
          and "127.0.0.1" not in json.dumps(answers5) and "127.0.0.1" not in done5.stderr)
    check("nothing is kept, and the status says incomplete",
          not list(out5.glob("*.cache.json"))
          and all(line[3] == WORDS.value("services", "service_incomplete") for line in status5[1:]))

    # ---- 15: a switch off, a token missing -----------------------------------
    print("15. a switch off, a token missing")
    done6, answers6, status6, out6, seen6 = run_step("off", switches={"CancerVar": "false"}, cache_in=out)
    line = [l for l in status6[1:] if l[0] == "CancerVar"][0]
    check("a service that is switched off is asked nothing and reads no cache",
          done6.returncode == 0 and not any(p.startswith("/cancervar") for _m, p, _h, _b in seen6)
          and all(answers6["variants"][key]["CancerVar"] == {
              "state": NOT_ASSESSED, "note": reason("off", "CancerVar")} for key in keys)
          and line[2:4] == [WORDS.value("services", "switch_off"), WORDS.value("services", "service_off")])
    check("its file of kept answers is not written anew, and that of the others is",
          sorted(p.name for p in out6.glob("*.cache.json"))
          == ["GeneBe.cache.json", "MobiDetails.cache.json", "OncoKB.cache.json"])
    bare_env = {k: v for k, v in environ.items() if k not in ("ONCOKB_TOKEN", "GENEBE_KEY", "GENEBE_USER")}
    done7, answers7, _status7, _out7, seen7 = run_step("no_token", env=bare_env)
    check("without the token the service that needs it is asked nothing; the others are",
          done7.returncode == 0 and not any(p.startswith("/oncokb") for _m, p, _h, _b in seen7)
          and answers7["variants"][keys[0]]["OncoKB"] == {
              "state": NOT_ASSESSED, "note": reason("no_credential", "OncoKB")}
          and answers7["variants"][keys[0]]["GeneBe"]["state"] == ANSWER
          and not any("Authorization" in headers for _m, _p, headers, _b in seen7))

    # ---- 16: the script stops ------------------------------------------------
    print("16. the script stops")
    short_table = work / "short.tsv"
    short_table.write_text("Sample\tChr\tStart\tRef\tVV_HGVSg\n" + f"{SAMPLE}\tchr1\t1000\tA\t.\n")
    ragged = work / "ragged.tsv"
    ragged.write_text(table.read_text() + "chr1\t5\n")
    stops = [
        ("a table without a column it reads", run_step("stop_column", table_path=short_table)),
        ("a row of another width", run_step("stop_width", table_path=ragged)),
        ("a service without its switch", run_step("stop_switch", leave_out="OncoKB")),
        ("a switch that is neither true nor false", run_step("stop_word", switches={"GeneBe": "yes"})),
        ("a services table that names another service",
         run_step("stop_services", services=work / "services_a_service_the_script_has_no_requests_for.tsv"))]
    for name, (stopped, held, _status, _out, sent_then) in stops:
        check(f"it stops on {name}, with a message, before anything is sent",
              stopped.returncode == 1 and held is None and sent_then == []
              and stopped.stderr.startswith("report_variant_services: ") and SAMPLE not in stopped.stderr,
              stopped.stderr[-300:])
    server.shutdown()

    # ---- 17: the module and the workflow --------------------------------------
    print("17. the module and the workflow")
    module = MODULE.read_text()
    workflow = (REPO / "workflows" / "al_awgs.nf").read_text()
    config = (REPO / "nextflow.config").read_text()
    publish = (REPO / "conf" / "modules.config").read_text()
    inputs = (ASSETS / "report_inputs.tsv").read_text()
    task = module.split("script:", 1)[1].split("stub:", 1)[0]
    check("the module calls the script with its tables, the cache of the case and the switches",
          all(text in task for text in (
              "report_variant_services.py", "--table ", "--services ", "--service-rules ",
              "--rules ", "--cache-in      '${cache_root}/${meta.id}'", "--cache-out     .",
              "--out-answers   ${meta.id}.variant_services.json",
              "--out-status    ${meta.id}.variant_services.status.tsv",
              "${switch_args}", "${endpoint_args}", "${offline}"))
          and "small_variant_assets.py" in task)
    check("it hands the script the table and no name of the sample",
          "--sample" not in task and "meta.id}" not in task.replace(
              "'${cache_root}/${meta.id}'", "").replace("${meta.id}.variant_services", ""))
    names = sorted({name for row in SERVICES.values() for name in row["credentials"]})
    texts = {"the module": module, "the workflow": workflow, "nextflow.config": config,
             "conf/modules.config": publish}
    check("no credential is named in the module, the workflow or a configuration",
          names == ["GENEBE_KEY", "GENEBE_USER", "ONCOKB_TOKEN"]
          and not [where for where, text in texts.items() for name in names if name in text]
          and "secret" not in module.lower() and "env " not in task)
    check("one task at a time, a stub, and the versions",
          "maxForks 1" in module and "stub:" in module and "versions.yml" in module
          and "touch ${meta.id}.variant_services.json ${meta.id}.variant_services.status.tsv" in module)
    check("the old cache of all cases is not read by the step",
          "variant_service_cache" not in module and "variant_service_cache" not in script_text)
    check("the address of VariantValidator is not handed to the step",
          "name != 'VariantValidator'" in task)
    check("the workflow runs the step on the clinical table of each case that has a report",
          "include { REPORT_VARIANT_SERVICES" in workflow
          and re.search(r"REPORT_VARIANT_SERVICES\(\s*HG38_TRACK\.out\.small_variants_pass", workflow)
          and "serviceSwitches(params.small_variant_services)" in workflow
          and re.search(r"variant_services\s*: REPORT_VARIANT_SERVICES\.out\.answers", workflow))
    check("every switch of the services table is a parameter of the run, on",
          all(re.search(rf"^\s*{row['parameter']}\s*=\s*true\s*$", config, re.M) for row in SERVICES.values())
          and re.search(r"^\s*small_variant_services\s*=", config, re.M)
          and re.search(r"^\s*small_variant_service_rules\s*=", config, re.M)
          and re.search(r"^\s*variant_services_ask_again\s*=\s*''", config, re.M))
    check("the step is run again when the text of the parameter changes",
          "params.variant_services_ask_again" in task)
    block = publish.split("withName: REPORT_VARIANT_SERVICES", 1)[1].split("withName:", 1)[0]
    check("its files are published into the folder of the case, where the next run reads them",
          '"${params.outdir}/annotation_cache/${meta.id}"' in block
          and "variant_services.json,variant_services.status.tsv,cache.json" in block
          and 'file("${params.outdir}/annotation_cache").toAbsolutePath().toString()' in workflow)
    rows = [line.split("\t") for line in inputs.splitlines() if "REPORT_VARIANT_SERVICES" in line]
    check("the report is told of the three kinds of file, in that folder",
          sorted(row[0] for row in rows) == ["variant_services", "variant_services_cache",
                                             "variant_services_status"]
          and all("annotation_cache/{id}/" in "\t".join(row) for row in rows))
    shutil.rmtree(work, ignore_errors=True)
    return finish()


# --------------------------------------------------------------------------
# the stand-in: the four services, on this machine only
# --------------------------------------------------------------------------

class Standin:
    def __init__(self):
        seen = self.seen = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, body):
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length).decode()
                seen.append(("POST", self.path, dict(self.headers), body))
                if self.path.startswith("/genebe"):
                    asked = json.loads(body)
                    return self.reply(200, {"variants": [
                        dict(item, gene_symbol="MADEUPGENE", acmg_classification="Benign")
                        for item in reversed(asked) if item["chr"] != "X"]})
                return self.reply(404, b"")

            def do_GET(self):
                seen.append(("GET", self.path, dict(self.headers), ""))
                query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                if self.path.startswith("/cancervar"):
                    if query["chr"] == ["2"]:
                        return self.reply(200, b"")
                    status, text = cancervar_answer()
                    return self.reply(status, text.encode())
                if self.path.startswith("/oncokb"):
                    if not self.headers.get("Authorization"):
                        return self.reply(401, b"")
                    status, text = oncokb_answer()
                    return self.reply(status, text.encode())
                if self.path.startswith("/mobi/variant/exists/"):
                    asked = urllib.parse.unquote(self.path.rsplit("/", 1)[1])
                    if asked.startswith("NC_000001"):
                        return self.reply(200, {"mobidetails_id": 70421,
                                                "url": "https://example.org/made-up/70421"})
                    if asked.startswith("NC_000008"):
                        return self.reply(200, {"mobidetails_id": 70424})
                    return self.reply(200, {"mobidetails_warning": "made up: not held"})
                if self.path == "/mobi/variant/70421/cli/":
                    return self.reply(200, {"gene": {"symbol": "MADEUPGENE"}})
                return self.reply(500, b"")

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def shutdown(self):
        self.server.shutdown()
        self.server.server_close()


if __name__ == "__main__":
    sys.exit(main())
