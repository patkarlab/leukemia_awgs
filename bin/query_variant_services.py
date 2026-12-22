#!/usr/bin/env python3
"""
query_variant_services.py

Asks outside services about the selected rows of the all-rows small-variant
table and writes the table again with each service's columns added to every
row. No row is removed.

What leaves the server: chromosome, position, reference and alternate allele
of a row (for one service the genomic description built from them). Never a
sample label, a file name or a count.

Every cell of a service's columns has a value:
  the answer, for a row that was asked (from the service or from the cache);
  "not queried"   for a row that was not sent; <prefix>_status gives the
                  reason (not in the selection, ...);
  "not assessed"  when the service could not answer; <prefix>_status gives
                  the reason (could not be reached, no credential in the
                  environment, offline and not in the cache, ...).

What each service assumed: for every service four columns say on which
transcript and with which consequence the service read the variant, and
whether that differs from the VEP row of the table (one rule for all
services, function compare):
  <prefix>_assumed_transcript, <prefix>_assumed_consequence   as the service gives them
  <prefix>_differs_from_vep   yes, no, or "not compared"
  <prefix>_difference         what differs, or why nothing was compared
"yes" when, of what the service states, a consequence term is not among the
VEP terms of the row, or (same transcript only) the coding or the protein
change is written differently. Another transcript alone is named in
<prefix>_difference and is not a "yes". The answer of a service is shown as
given; nothing is corrected.

Cache: <cache>/<service>/<service version>/<variant>.json, shared by all
samples and runs; holds the answer only. A rerun finds every answer there and
needs no network; --offline forbids the network altogether.

Credentials are read from environment variables named in the services table
(bin/with_service_credentials.py puts them there). They are never taken from
the command line and never written to a file or a message.

Services, their order, default endpoints, pauses and credentials are rows of
the services table; --endpoint replaces an address without a code change.
"""
from __future__ import annotations

import argparse
import base64
import csv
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

__version__ = "0.2.0"
AGENT = "variant-annotation-client/0.1"
NOT_QUERIED = "not queried"
NOT_ASSESSED = "not assessed"
NOT_COMPARED = "not compared"
COMPARE_COLUMNS = ["assumed_transcript", "assumed_consequence", "differs_from_vep", "difference"]
# columns of the VEP row the services are compared with
VEP = {"ensembl": "Feature", "refseq": "MANE_SELECT", "terms": "Consequence",
       "coding": "HGVSc", "protein": "HGVSp"}


class Unreachable(Exception):
    pass


def http(url, headers=None, data=None, timeout=90):
    h = {"User-Agent": AGENT, "Accept": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=data)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise Unreachable(f"HTTP {e.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Unreachable(type(getattr(e, "reason", e)).__name__)
    except ValueError:
        raise Unreachable("answer is not JSON")


def bare(chrom):
    return chrom[3:] if chrom.startswith("chr") else chrom


def given(x):
    """A cell or an answer field with a value; '', '.', None and 'p.?' are none."""
    x = "" if x is None else str(x).strip()
    return "" if x in (".", "-", "None", "p.?", "p.(?)") else x


def accession(x):
    return given(x).split(".")[0]


def change(x):
    """The c. or p. part of a description, written one way."""
    x = given(x).split(":")[-1].replace("%3D", "=").replace("(", "").replace(")", "")
    return "" if x == "p.?" else x


def split_terms(x):
    return [t for t in re.split(r"[&,]", given(x)) if t]


def compare(row, assumed):
    """One rule for every service. assumed: transcript, terms (list), coding,
    protein, text, as the service states them. Returns the four cells."""
    transcript = given(assumed.get("transcript"))
    text = given(assumed.get("text"))
    out = {"assumed_transcript": transcript or "none given",
           "assumed_consequence": text or "none given"}
    terms = [t for t in assumed.get("terms") or [] if given(t)]
    coding, protein = change(assumed.get("coding")), change(assumed.get("protein"))
    if not (terms or coding or protein):
        out["differs_from_vep"] = NOT_COMPARED
        out["difference"] = "not compared: the service states no consequence for this variant"
        return out
    missing = [c for c in VEP.values() if c not in row]
    if missing:
        out["differs_from_vep"] = NOT_COMPARED
        out["difference"] = f"not compared: the table has no column {', '.join(missing)}"
        return out
    vep_terms = split_terms(row[VEP["terms"]])
    if not vep_terms:
        out["differs_from_vep"] = NOT_COMPARED
        out["difference"] = "not compared: the row has no VEP consequence"
        return out
    notes, differs, compared = [], False, []
    mine = [a for a in (accession(row[VEP["ensembl"]]), accession(row[VEP["refseq"]])) if a]
    same_transcript = bool(transcript) and accession(transcript) in mine
    if transcript and not same_transcript:
        # the VEP accession of the same kind as the one the service names
        same_kind = VEP["ensembl"] if transcript.startswith("ENS") else VEP["refseq"]
        shown = given(row[same_kind]) or given(row[VEP["ensembl"]]) or "none"
        notes.append(f"other transcript (service {transcript}, VEP {shown})")
    if not given(row[VEP["refseq"]]):
        notes.append("the VEP row is not on a MANE Select transcript")
    if terms:
        compared.append("terms")
        extra = [t for t in terms if t not in vep_terms]
        if extra:
            differs = True
            notes.append(f"consequence (service {','.join(terms)}; VEP {'&'.join(vep_terms)})")
    if same_transcript:
        for name, mine_value, theirs in (("coding change", change(row[VEP["coding"]]), coding),
                                         ("protein change", change(row[VEP["protein"]]), protein)):
            if theirs and mine_value:
                compared.append(name)
                if theirs != mine_value:
                    differs = True
                    notes.append(f"{name} (service {theirs}; VEP {mine_value})")
    if not compared:
        out["differs_from_vep"] = NOT_COMPARED
        out["difference"] = "not compared: " + ("; ".join(notes) or "nothing in common to compare")
        return out
    out["differs_from_vep"] = "yes" if differs else "no"
    out["difference"] = "; ".join(notes) or "none"
    return out


class Adapter:
    columns: list = []

    def __init__(self, spec, endpoint):
        self.spec = spec
        self.base = endpoint.rstrip("/")
        self.prefix = spec["prefix"]

    def headers(self):
        return {}

    def version(self):
        return "unversioned"

    def can_ask(self, row):
        return None          # or a reason not to

    def ask(self, rows):     # -> {variant key: answer}
        raise NotImplementedError

    def parse(self, answer, version):
        raise NotImplementedError

    def assumed(self, answer):   # -> transcript, terms, coding, protein, text
        return {}


class VariantValidator(Adapter):
    columns = ["hgvs_c", "hgvs_p", "hgvs_g", "gene", "exon", "flag", "warnings", "version"]

    def version(self):
        m = http(f"{self.base}/hello/?content-type=application/json").get("metadata", {})
        return f"{m.get('variantvalidator_version', 'unknown')}_{m.get('vvta_version', '')}".strip("_")

    def ask(self, rows):
        r = rows[0]
        q = f"{bare(r['chrom'])}-{r['pos']}-{r['ref']}-{r['alt']}"
        url = (f"{self.base}/VariantValidator/variantvalidator/GRCh38/{urllib.parse.quote(q)}/"
               f"mane_select?content-type=application/json")
        return {key_of(r): http(url, timeout=180)}

    def parse(self, answer, version):
        out = dict.fromkeys(self.columns, "")
        out["flag"] = str(answer.get("flag", ""))
        out["version"] = version
        for name, v in answer.items():
            if not isinstance(v, dict) or name in ("metadata",):
                continue
            loci = (v.get("primary_assembly_loci") or {}).get("grch38") or {}
            out["hgvs_c"] = v.get("hgvs_transcript_variant") or ""
            out["hgvs_p"] = (v.get("hgvs_predicted_protein_consequence") or {}).get("tlr") or ""
            out["hgvs_g"] = loci.get("hgvs_genomic_description") or ""
            out["gene"] = v.get("gene_symbol") or ""
            exon = v.get("variant_exon_number")
            if isinstance(exon, dict):
                exon = next((str(x.get("start_exon")) for x in exon.values()
                             if isinstance(x, dict) and x.get("start_exon")), "")
            out["exon"] = str(exon or "")
            out["warnings"] = " | ".join(str(w) for w in (v.get("validation_warnings") or []))
            if out["hgvs_c"]:
                break
        return out

    def assumed(self, answer):
        p = self.parse(answer, "")
        c = given(p["hgvs_c"])
        return {"transcript": c.split(":")[0] if ":" in c else "", "terms": [],
                "coding": c, "protein": p["hgvs_p"],
                "text": " ".join(x for x in (change(c), given(p["hgvs_p"]).split(":")[-1]) if x)}


class GeneBe(Adapter):
    columns = ["acmg_classification", "acmg_score", "acmg_criteria", "gene", "transcript"]

    def headers(self):
        token = base64.b64encode(
            f"{os.environ['GENEBE_USER']}:{os.environ['GENEBE_KEY']}".encode()).decode()
        return {"Authorization": "Basic " + token, "Content-Type": "application/json"}

    def version(self):
        return "v1_" + datetime.date.today().strftime("%Y-%m")

    def ask(self, rows):
        body = [{"chr": bare(r["chrom"]), "pos": int(r["pos"]), "ref": r["ref"], "alt": r["alt"]}
                for r in rows]
        got = http(f"{self.base}/variants?genome=hg38", headers=self.headers(),
                   data=json.dumps(body).encode(), timeout=180)
        answers = {}
        # answers are matched by their own coordinates, never by their place in the list
        for v in got.get("variants") or []:
            answers[(str(v.get("chr")), str(v.get("pos")), v.get("ref"), v.get("alt"))] = v
        return {key_of(r): answers[(bare(r["chrom"]), r["pos"], r["ref"], r["alt"])]
                for r in rows if (bare(r["chrom"]), r["pos"], r["ref"], r["alt"]) in answers}

    def parse(self, answer, version):
        return {"acmg_classification": str(answer.get("acmg_classification") or ""),
                "acmg_score": "" if answer.get("acmg_score") is None else str(answer["acmg_score"]),
                "acmg_criteria": str(answer.get("acmg_criteria") or ""),
                "gene": str(answer.get("gene_symbol") or ""),
                "transcript": str(answer.get("transcript") or "")}

    def assumed(self, answer):
        transcript = given(answer.get("transcript"))
        entry = next((c for c in answer.get("consequences") or []
                      if isinstance(c, dict) and c.get("transcript") == transcript), {})
        effect = answer.get("effect")
        terms = effect if isinstance(effect, list) else split_terms(effect)
        return {"transcript": transcript, "terms": terms, "coding": entry.get("hgvs_c"),
                "protein": entry.get("hgvs_p"), "text": ",".join(terms)}


class MobiDetails(Adapter):
    columns = ["id", "url"]

    def version(self):
        return "api_cli_" + datetime.date.today().strftime("%Y-%m")

    def can_ask(self, row):
        g = row.get(self.spec["needs_column"], "")
        if not g or g in (NOT_QUERIED, NOT_ASSESSED):
            return f"needs {self.spec['needs_column']}, which this row does not have"
        return None

    def ask(self, rows):
        r = rows[0]
        g = r[self.spec["needs_column"]]
        answer = http(f"{self.base}/api/variant/exists/{urllib.parse.quote(g)}")
        if answer.get("mobidetails_id"):
            # the record itself, for the transcript and the names the service uses
            time.sleep(float(self.spec["min_interval_s"] or 0))
            answer["record"] = http(f"{self.base}/api/variant/{int(answer['mobidetails_id'])}/cli/")
        return {key_of(r): answer}

    def parse(self, answer, version):
        if answer.get("mobidetails_id"):
            return {"id": str(answer["mobidetails_id"]), "url": str(answer.get("url") or "")}
        return {"id": "not in MobiDetails", "url": "not in MobiDetails"}

    def assumed(self, answer):
        rec = answer.get("record") or {}
        names, pos = rec.get("nomenclatures") or {}, rec.get("positions") or {}
        kind = given(pos.get("proteinType"))
        so = given(pos.get("proteinTypeSoAccession"))
        text = " ".join(x for x in (given(names.get("cName")), given(names.get("pName")),
                                    f"[{kind}{' SO:' + so if so else ''}]" if kind else "") if x)
        return {"transcript": (rec.get("gene") or {}).get("RefSeqTranscript"), "terms": [],
                "coding": names.get("cName"), "protein": names.get("pName"), "text": text}


class OncoKB(Adapter):
    columns = ["oncogenic", "mutation_effect", "gene_exists", "variant_exists",
               "highest_sensitive_level", "highest_resistance_level",
               "highest_diagnostic_level", "highest_prognostic_level", "data_version"]

    def headers(self):
        return {"Authorization": "Bearer " + os.environ["ONCOKB_TOKEN"]}

    def version(self):
        return str(http(f"{self.base}/info", headers=self.headers()).get("dataVersion", {}).get("version", "unknown"))

    def ask(self, rows):
        r = rows[0]
        end = int(r["pos"]) + len(r["ref"]) - 1
        loc = f"{bare(r['chrom'])},{r['pos']},{end},{r['ref']},{r['alt']}"
        return {key_of(r): http(f"{self.base}/annotate/mutations/byGenomicChange?genomicLocation="
                                f"{urllib.parse.quote(loc)}&referenceGenome=GRCh38", headers=self.headers())}

    def parse(self, answer, version):
        def lvl(k):
            return str(answer.get(k) or "none")
        return {"oncogenic": str(answer.get("oncogenic") or "Unknown"),
                "mutation_effect": str((answer.get("mutationEffect") or {}).get("knownEffect") or "Unknown"),
                "gene_exists": "yes" if answer.get("geneExist") else "no",
                "variant_exists": "yes" if answer.get("variantExist") else "no",
                "highest_sensitive_level": lvl("highestSensitiveLevel"),
                "highest_resistance_level": lvl("highestResistanceLevel"),
                "highest_diagnostic_level": lvl("highestDiagnosticImplicationLevel"),
                "highest_prognostic_level": lvl("highestPrognosticImplicationLevel"),
                "data_version": str(answer.get("dataVersion") or version)}

    def assumed(self, answer):
        q = answer.get("query") or {}
        terms = split_terms(q.get("consequence"))
        alteration = given(q.get("alteration"))
        return {"transcript": q.get("canonicalTranscript"), "terms": terms, "coding": "", "protein": "",
                "text": ",".join(terms) + (f" ({alteration})" if alteration and terms else "")}


ADAPTERS = {"variantvalidator": VariantValidator, "genebe": GeneBe,
            "mobidetails": MobiDetails, "oncokb": OncoKB}


def key_of(row):
    return (row["chrom"], row["pos"], row["ref"], row["alt"])


def cache_file(root, service, version, key):
    alleles = hashlib.sha1(f"{key[2]}>{key[3]}".encode()).hexdigest()[:16]
    safe = re.sub(r"[^A-Za-z0-9._+-]", "_", version)
    return Path(root) / service / safe / f"{key[0]}_{key[1]}_{alleles}.json"


def load_services(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    head = rows[0]
    out = [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:]]
    for s in out:
        if s["adapter"] not in ADAPTERS:
            raise SystemExit(f"query_variant_services: {path}: no adapter '{s['adapter']}'")
    return sorted(out, key=lambda s: int(s["order"]))


def run_service(spec, adapter, selected, cache, offline, max_failures, log):
    """Fills the service's columns on every selected row; returns a summary."""
    p = spec["prefix"]
    cols = [f"{p}_{c}" for c in adapter.columns + COMPARE_COLUMNS]
    counts = {"asked": 0, "from_cache": 0, "not_assessed": 0, "not_queried": 0}
    flags = {"yes": 0, "no": 0, NOT_COMPARED: 0}

    def put(row, answer):
        row.update({f"{p}_{k}": v for k, v in adapter.parse(answer, version).items()})
        cells = compare(row, adapter.assumed(answer))
        row.update({f"{p}_{k}": v for k, v in cells.items()})
        flags[cells["differs_from_vep"]] += 1

    def fill(row, word, status):
        for c in cols:
            row[c] = word
        row[f"{p}_status"] = status
        counts["not_assessed" if word == NOT_ASSESSED else "not_queried"] += 1

    missing = [n for n in spec["credentials"].split(",") if n and not os.environ.get(n)]
    version, why_down = None, None
    if missing:
        why_down = f"no credential in the environment ({', '.join(missing)})"
    elif not offline:
        try:
            version = adapter.version()
        except Unreachable as e:
            why_down = f"service could not be reached ({e})"
        except KeyError as e:
            why_down = f"no credential in the environment ({e})"
    if version is None:
        known = sorted((d for d in (Path(cache) / spec["service"]).glob("*") if d.is_dir()),
                       key=lambda d: d.stat().st_mtime)
        version = known[-1].name if known else None
    todo = []
    for row in selected:
        reason = adapter.can_ask(row)
        if reason:
            fill(row, NOT_QUERIED, f"not queried: {reason}")
            continue
        f = cache_file(cache, spec["service"], version, key_of(row)) if version else None
        if f and f.is_file():
            put(row, json.loads(f.read_text())["answer"])
            row[f"{p}_status"] = "answered (from the cache)"
            counts["from_cache"] += 1
        elif offline:
            fill(row, NOT_ASSESSED, "not assessed: offline and not in the cache")
        elif why_down:
            fill(row, NOT_ASSESSED, f"not assessed: {why_down}")
        else:
            todo.append(row)
    size = max(1, int(spec["batch"] or 1))
    pause = float(spec["min_interval_s"] or 0)
    failures, last = 0, 0.0
    for i in range(0, len(todo), size):
        batch = todo[i:i + size]
        if failures >= max_failures:
            for row in batch:
                fill(row, NOT_ASSESSED, f"not assessed: service could not be reached "
                                        f"({max_failures} requests in a row failed)")
            continue
        wait = pause - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        answers, error = {}, None
        for attempt in (1, 2, 3):
            try:
                last = time.time()
                answers = adapter.ask(batch)
                error = None
                break
            except Unreachable as e:
                error = str(e)
                time.sleep(pause * 2 * attempt + 1)
        if error:
            failures += 1
            for row in batch:
                fill(row, NOT_ASSESSED, f"not assessed: service could not be reached ({error})")
            continue
        failures = 0
        for row in batch:
            k = key_of(row)
            if k not in answers:
                fill(row, NOT_ASSESSED, "not assessed: the service gave no answer for this variant")
                continue
            f = cache_file(cache, spec["service"], version, k)
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps({"service": spec["service"], "version": version,
                                       "variant": list(k), "retrieved": datetime.date.today().isoformat(),
                                       "answer": answers[k]}))
            tmp.replace(f)
            put(row, answers[k])
            row[f"{p}_status"] = "answered"
            counts["asked"] += 1
    for row in selected:
        for c in cols:
            if row.get(c, "") == "":
                row[c] = "none given"
    log(f"{spec['service']}: version {version or 'unknown'}; {counts['asked']} asked, "
        f"{counts['from_cache']} from the cache, {counts['not_assessed']} not assessed, "
        f"{counts['not_queried']} not queried; against VEP: {flags['yes']} differ, {flags['no']} agree, "
        f"{flags[NOT_COMPARED]} not compared")
    return cols + [f"{p}_status"], version


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--services-table", required=True, type=Path)
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--endpoint", action="append", default=[], metavar="SERVICE=URL")
    ap.add_argument("--only", help="comma-separated services to ask; default: all of the table")
    ap.add_argument("--offline", action="store_true", help="read the cache only; no network")
    ap.add_argument("--max-failures", type=int, default=5)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    services = load_services(args.services_table)
    endpoints = dict(e.split("=", 1) for e in args.endpoint)
    unknown = set(endpoints) - {s["service"] for s in services}
    if unknown:
        sys.stderr.write(f"query_variant_services: --endpoint names no service of the table: {sorted(unknown)}\n")
        return 1
    if args.only:
        services = [s for s in services if s["service"] in args.only.split(",")]
    comments = []
    with open(args.table, newline="") as fh:
        lines = fh.readlines()
    while lines and lines[0].startswith("#"):
        comments.append(lines.pop(0))
    rows = list(csv.DictReader(lines, delimiter="\t"))
    fields = list(rows[0].keys()) if rows else lines[0].rstrip("\n").split("\t")
    for need in ("chrom", "pos", "ref", "alt", "in_selection", "selection_reason"):
        if need not in fields:
            sys.stderr.write(f"query_variant_services: the table lacks '{need}'\n")
            return 1
    selected = [r for r in rows if r["in_selection"] == "yes"]

    def log(msg):
        sys.stderr.write(f"query_variant_services: {msg}\n")

    added, notes = [], []
    for spec in services:
        adapter = ADAPTERS[spec["adapter"]](spec, endpoints.get(spec["service"], spec["endpoint"]))
        cols, version = run_service(spec, adapter, selected, args.cache, args.offline,
                                    args.max_failures, log)
        added += cols
        notes.append(f"{spec['service']} version {version or 'unknown'}")
        for r in rows:
            if r["in_selection"] != "yes":
                for c in cols[:-1]:
                    r[c] = NOT_QUERIED
                r[cols[-1]] = f"not queried: not in the selection ({r['selection_reason']})"
    with open(args.out, "w", newline="") as out:
        for c in comments:
            out.write(c)
        out.write(f"# query_variant_services.py {__version__}; {'; '.join(notes)}; asked on "
                  f"{datetime.date.today().isoformat()}{' (offline: cache only)' if args.offline else ''}; "
                  f"only position and alleles are sent\n")
        w = csv.DictWriter(out, fieldnames=fields + added, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
