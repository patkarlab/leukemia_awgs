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
  Filter                     off panel, common, non-exonic or PASS: the rules
                             of the filters table, in that order; a label, no
                             row is removed. off panel: the row lies outside
                             the panel intervals padded by the value of the
                             table. common: highest population frequency
                             above the value of the table (a row with no
                             frequency is never common). non-exonic: no kept
                             consequence, unless a classification listed in
                             the table keeps the row
  in_selection, selection_reason   in_selection is yes exactly on the PASS
                             rows: these go to the scoring step and to the
                             outside services

Versions (sources with download dates, VEP and its cache, this script) are
written as '#' lines above the header.

No gene, caller, source or sample is named in this script.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import gzip
import re
import sys
from collections import OrderedDict
from pathlib import Path

__version__ = "0.4.0"
OFF_PANEL, PASS, COMMON, NON_EXONIC = "off panel", "PASS", "common", "non-exonic"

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


def load_filters(path):
    """The rules: off_panel_padding (bases added to each side of a panel
    interval); common_above (column, value); exonic (column, kept
    consequences) with exonic_unless (column, term) as its exception."""
    rules = {"exonic": set(), "unless": [], "common": None, "padding": None}
    for r in read_tsv(path, ("rule", "column", "value")):
        rule, col, val = r["rule"].strip(), r["column"].strip(), r["value"].strip()
        if rule == "common_above":
            if rules["common"] is not None:
                raise TableError(f"{path}: common_above is given twice")
            rules["common"] = (col, float(val))
        elif rule == "off_panel_padding":
            if rules["padding"] is not None or not val.isdigit():
                raise TableError(f"{path}: off_panel_padding is given once, as a whole number of bases")
            rules["padding"] = int(val)
        elif rule == "exonic":
            rules["exonic"].add(val)
            rules["exonic_column"] = col
        elif rule == "exonic_unless":
            rules["unless"].append((col, val))
        else:
            raise TableError(f"{path}: unknown rule '{rule}'")
    if rules["common"] is None or not rules["exonic"] or rules["padding"] is None:
        raise TableError(f"{path}: off_panel_padding, common_above and exonic are required")
    return rules


def load_panel_intervals(path, padding):
    """chrom -> (starts, ends) of the panel intervals, each padded and the
    overlapping ones merged (0-based, half-open)."""
    raw = {}
    for ln in open(path):
        if not ln.strip() or ln.startswith(("#", "track", "browser")):
            continue
        c = ln.rstrip("\n").split("\t")
        raw.setdefault(c[0], []).append((max(0, int(c[1]) - padding), int(c[2]) + padding))
    if not raw:
        raise TableError(f"{path}: no interval")
    panel = {}
    for chrom, spans in raw.items():
        merged = []
        for s, e in sorted(spans):
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        panel[chrom] = ([m[0] for m in merged], [m[1] for m in merged])
    return panel


def inside_panel(panel, chrom, pos, ref):
    """True when any base of the reference allele lies in a padded interval."""
    if chrom not in panel:
        return False
    starts, ends = panel[chrom]
    first, last = int(pos) - 1, int(pos) - 1 + max(1, len(ref))
    i = bisect.bisect_left(starts, last) - 1
    return i >= 0 and ends[i] > first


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


def label(row, rules, panel):
    """(Filter, reason). Off panel first; then the frequency rule before the
    consequence rule, as in the targeted pipeline."""
    if not inside_panel(panel, row["chrom"], row["pos"], row["ref"]):
        return OFF_PANEL, f"outside the panel intervals padded by {rules['padding']} bases"
    col, limit = rules["common"]
    freq = number(row.get(col))
    if freq is not None and freq > limit:
        return COMMON, f"{col} {freq:.4g} above {limit:g}"
    terms = set(row.get(rules["exonic_column"], "").split("&"))
    if terms & rules["exonic"]:
        return PASS, "kept consequence"
    for ucol, term in rules["unless"]:
        if term in SPLIT_TERMS.split(row.get(ucol, "")):
            return PASS, f"no kept consequence, kept by {ucol} {term}"
    return NON_EXONIC, "no kept consequence"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in-vcf", required=True, type=Path)
    ap.add_argument("--sources-table", required=True, type=Path)
    ap.add_argument("--filters-table", required=True, type=Path)
    ap.add_argument("--panel-bed", required=True, type=Path,
                    help="panel intervals; a row outside them, padded as the filters table says, reads 'off panel'")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        sources = read_tsv(args.sources_table, ("source", "prefix", "present_by",
                                                "population_fields", "group", "member"))
        rules = load_filters(args.filters_table)
        panel = load_panel_intervals(args.panel_bed, rules["padding"])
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
                            "Filter", "in_selection", "selection_reason"]
                    for note in notes:
                        out.write(f"# {note}\n")
                    out.write(f"# small_variant_table.py {__version__}; one consequence per "
                              f"variant, MANE Select first; no row removed\n")
                    out.write(f"# Filter, tried in this order: {OFF_PANEL} (outside the panel intervals "
                              f"padded by {rules['padding']} bases), {COMMON} ({rules['common'][0]} above "
                              f"{rules['common'][1]:g}), {NON_EXONIC}, {PASS}\n")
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
                row["Filter"], why = label(row, rules, panel)
                row["in_selection"] = "yes" if row["Filter"] == PASS else "no"
                row["selection_reason"] = f"Filter {row['Filter']}: {why}"
                n += 1
                n_sel += row["in_selection"] == "yes"
                w.writerow(row)
    except TableError as exc:
        sys.stderr.write(f"small_variant_table: {exc}\n")
        return 1
    sys.stderr.write(f"small_variant_table: {n} rows, {n_sel} PASS -> {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
