#!/usr/bin/env python3
"""
small_variant_table.py

The all-rows small-variant table: one line per row of the annotated union,
none removed. Input is the VCF after the exact-allele joins
(join_variant_sources.py) and VEP (one consequence per variant, MANE Select
first).

Columns
-------
  position and alleles; every column of the union (callers) and of the joined
  sources, under the names they have in the VCF; the VEP fields listed in
  VEP_FIELDS. VEP's own clinical significance field is not carried: it is not
  specific to the allele.

  per source with population frequencies (sources table):
    <prefix>_highest_population_AF, <prefix>_highest_population
  max_population_frequency   highest of these over all such sources
  population_status          "absent from <group> <members>", or
                             "listed in ..." with, where the source flags the
                             site, "fails its filter (<verdict>)"; a row
                             outside the regions of an extract reads
                             "not assessed: outside the regions of ...",
                             never "absent"
  in_selection, selection_reason   label only; see the selection table

Versions (sources with download dates, VEP and its cache, this script) are
written as '#' lines above the header.

No gene, caller, source or sample is named in this script.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import re
import sys
from collections import OrderedDict
from pathlib import Path

__version__ = "0.2.0"

VEP_FIELDS = ["SYMBOL", "Gene", "Feature", "BIOTYPE", "Consequence", "IMPACT", "EXON", "INTRON",
              "HGVSc", "HGVSp", "HGVSg", "Protein_position", "Amino_acids", "MANE_SELECT",
              "MANE_PLUS_CLINICAL", "CANONICAL", "Existing_variation", "SAS_AF"]
RENAME = {"SAS_AF": "kg_SAS_AF"}
SPLIT_TERMS = re.compile(r"[/|,]")


class TableError(Exception):
    pass


def read_tsv(path, need):
    rows = [ln.rstrip("\n") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    header = rows[0].split("\t")
    for c in need:
        if c not in header:
            raise TableError(f"{path}: column '{c}' missing")
    return [dict(zip(header, (ln.split("\t") + [""] * len(header))[:len(header)])) for ln in rows[1:]]


def load_selection(path):
    sel = {"consequence": set(), "present": [], "max": None, "always": [], "always_present": []}
    for r in read_tsv(path, ("rule", "column", "value")):
        rule, col, val = r["rule"].strip(), r["column"].strip(), r["value"].strip()
        if rule == "select_consequence":
            sel["consequence"].add(val)
            sel["consequence_column"] = col
        elif rule == "select_present":
            sel["present"].append(col)
        elif rule == "max_frequency":
            sel["max"] = (col, float(val))
        elif rule == "always":
            sel["always"].append((col, val))
        elif rule == "always_present":
            sel["always_present"].append(col)
        else:
            raise TableError(f"{path}: unknown rule '{rule}'")
    if sel["max"] is None or not sel["consequence"]:
        raise TableError(f"{path}: select_consequence and max_frequency are required")
    return sel


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def population_columns(row, sources):
    """Adds the highest-population columns and the status text to row."""
    best = None
    by_group = OrderedDict()
    for s in sources:
        pops = [f for f in s["population_fields"].split(",") if f]
        if not pops:
            continue
        p = s["prefix"]
        present = row.get(f"{p}_{s['present_by']}", "") not in ("", ".")
        top, top_name = None, ""
        for f in pops:
            v = number(row.get(f"{p}_{f}"))
            if v is not None and (top is None or v > top):
                top, top_name = v, f
        row[f"{p}_highest_population_AF"] = "" if top is None else repr(top)
        row[f"{p}_highest_population"] = top_name
        if top is not None and (best is None or top > best):
            best = top
        verdict = row.get(f"{p}_FILTER", "")
        state = "absent" if not present else (
            "listed" if verdict in ("", ".", "PASS") else f"fails its filter ({verdict})")
        if f"{p}_COVERED" in row["_defined"] and row.get(f"{p}_COVERED") != "yes":
            row[f"{p}_COVERED"] = "no"
            state = "not looked up"
        by_group.setdefault(s["group"], []).append((s["member"], state))
    row["max_population_frequency"] = "" if best is None else repr(best)
    texts = []
    for group, members in by_group.items():
        if all(st == "absent" for _, st in members):
            texts.append(f"absent from {group} {' and '.join(m for m, _ in members)}")
        elif all(st == "not looked up" for _, st in members):
            texts.append(f"not assessed: outside the regions of the {group} extract")
        else:
            texts.append(f"{group}: " + "; ".join(
                f"{m} {'absent' if st == 'absent' else st}" for m, st in members))
    row["population_status"] = " | ".join(texts)


def select(row, sel):
    terms = set(row.get(sel["consequence_column"], "").split("&"))
    by_consequence = bool(terms & sel["consequence"])
    by_presence = [c for c in sel["present"] if row.get(c, "") not in ("", ".")]
    if not by_consequence and not by_presence:
        return "no", "not selected: consequence outside the selection and no entry in " + \
               ", ".join(sel["present"])
    col, limit = sel["max"]
    freq = number(row.get(col))
    if freq is not None and freq > limit:
        for acol, term in sel["always"]:
            if term in SPLIT_TERMS.split(row.get(acol, "")):
                return "yes", f"selected whatever the frequency: {acol} {term}"
        for acol in sel["always_present"]:
            if row.get(acol, "") not in ("", "."):
                return "yes", f"selected whatever the frequency: entry in {acol}"
        return "no", f"not selected: {col} {freq:.4g} above {limit:g}"
    why = "consequence" if by_consequence else f"entry in {by_presence[0]}"
    return "yes", f"selected: {why}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in-vcf", required=True, type=Path)
    ap.add_argument("--sources-table", required=True, type=Path)
    ap.add_argument("--selection-table", required=True, type=Path)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        sources = read_tsv(args.sources_table, ("source", "prefix", "present_by",
                                                "population_fields", "group", "member"))
        sel = load_selection(args.selection_table)
        info_ids, csq, notes = [], None, []
        opener = gzip.open if str(args.in_vcf).endswith(".gz") else open
        n = n_sel = 0
        with opener(args.in_vcf, "rt") as fh, open(args.out, "w", newline="") as out:
            w = None
            for line in fh:
                if line.startswith("##"):
                    if line.startswith("##INFO=<ID=CSQ"):
                        csq = line.split("Format: ", 1)[1].rstrip('">\n').split("|")
                    elif line.startswith("##INFO=<ID="):
                        info_ids.append(line.split("ID=", 1)[1].split(",", 1)[0])
                    elif line.startswith(("##variant_source=", "##VEP=", "##source=")):
                        notes.append(line[2:].rstrip("\n"))
                    continue
                if line.startswith("#"):
                    if csq is None:
                        raise TableError("the input has no VEP annotation (CSQ)")
                    missing = [f for f in VEP_FIELDS if f not in csq]
                    if missing:
                        raise TableError(f"VEP fields missing: {', '.join(missing)}")
                    present = {s["source"] for s in sources
                               if f"{s['prefix']}_{s['present_by']}" in info_ids}
                    sources = [s for s in sources if s["source"] in present]
                    if not any(s["population_fields"] for s in sources):
                        raise TableError("no source with population frequencies was joined")
                    extra = []
                    for s in sources:
                        if s["population_fields"]:
                            extra += [f"{s['prefix']}_highest_population_AF",
                                      f"{s['prefix']}_highest_population"]
                    defined = set(info_ids)
                    cols = ["sample", "chrom", "pos", "ref", "alt"] + info_ids + \
                           [RENAME.get(f, f) for f in VEP_FIELDS] + extra + \
                           ["max_population_frequency", "population_status",
                            "in_selection", "selection_reason"]
                    for note in notes:
                        out.write(f"# {note}\n")
                    out.write(f"# small_variant_table.py {__version__}; one consequence per "
                              f"variant, MANE Select first; no row removed\n")
                    w = csv.DictWriter(out, fieldnames=cols, delimiter="\t",
                                       lineterminator="\n", extrasaction="ignore")
                    w.writeheader()
                    continue
                f = line.rstrip("\n").split("\t")
                row = {"sample": args.sample, "chrom": f[0], "pos": f[1], "ref": f[3], "alt": f[4]}
                for kv in f[7].split(";"):
                    k, _, v = kv.partition("=")
                    if k == "CSQ":
                        ann = dict(zip(csq, v.split(",")[0].split("|")))
                        for field in VEP_FIELDS:
                            row[RENAME.get(field, field)] = ann.get(field, "")
                    else:
                        row[k] = v if _ else "yes"
                row["_defined"] = defined
                population_columns(row, sources)
                row["in_selection"], row["selection_reason"] = select(row, sel)
                n += 1
                n_sel += row["in_selection"] == "yes"
                w.writerow(row)
    except TableError as exc:
        sys.stderr.write(f"small_variant_table: {exc}\n")
        return 1
    sys.stderr.write(f"small_variant_table: {n} rows, {n_sel} in the selection -> {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
