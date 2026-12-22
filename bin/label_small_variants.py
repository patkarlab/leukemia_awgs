#!/usr/bin/env python3
"""
label_small_variants.py

Gives every row of the small-variant table its Filter label and writes two
tables: all rows (none removed), and the rows that read PASS.

Columns added
-------------
  panel_label, on_panel     from the panel BED (the gene of the row is, or is
                            not, a gene of the panel); a label, not a removal
  excluded_locus            the gene starts with a prefix of the excluded
                            loci table
  n_callers_pass            callers that call the row with their PASS verdict
  best_alt_reads, best_depth, best_allele_fraction
                            highest value among the callers that call the row
  Filter                    label of the first active rule that holds, or PASS
  Filter_all                every active rule that holds, joined by ';'

The rules are rows of the filters table (assets/small_variant_filters.tsv);
no threshold is written in this script, and no gene or caller is named.

No cell of either table is left empty: a cell without a value is written as
'.', which is stated in a note line of the table. The rules read the cells
before that, and '.' is not a number, so it never triggers a numeric rule.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import filter_al_somatic_candidates as panel_reader

__version__ = "0.2.0"
EMPTY = "."
ADDED = ["panel_label", "on_panel", "excluded_locus", "n_callers_pass", "best_alt_reads",
         "best_depth", "best_allele_fraction", "Filter", "Filter_all"]
SPLIT_TERMS = re.compile(r"[/|,]")


def read_tsv(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    head = rows[0]
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:]]


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_rules(path, selection_path):
    rules = []
    for r in read_tsv(path):
        if r["active"] not in ("yes", "no"):
            raise SystemExit(f"label_small_variants: {path}: active must be yes or no ({r['label']})")
        if r["test"] not in ("gt", "lt", "eq", "ne", "has_term", "no_term_of"):
            raise SystemExit(f"label_small_variants: {path}: unknown test '{r['test']}'")
        value = r["value"]
        if r["test"] == "no_term_of":
            if value.startswith("@"):
                value = {s["value"] for s in read_tsv(selection_path) if s["rule"] == value[1:]}
                if not value:
                    raise SystemExit(f"label_small_variants: {r['value']} names no rows of {selection_path}")
            else:
                value = set(value.split(","))
        elif r["test"] in ("gt", "lt"):
            value = float(value)
        rules.append((int(r["order"]), r["label"], r["active"] == "yes", r["column"], r["test"], value))
    return sorted(rules, key=lambda x: x[0])


def holds(row, column, test, value):
    cell = row.get(column, "")
    if test in ("gt", "lt"):
        n = number(cell)
        return n is not None and (n > value if test == "gt" else n < value)
    if test == "eq":
        return cell == value
    if test == "ne":
        return cell != value
    if test == "has_term":
        return value in SPLIT_TERMS.split(cell)
    return not (set(cell.split("&")) & value)


def derive(row, callers, panel, excluded):
    label = panel_reader.resolve_panel_label(row.get("SYMBOL", ""), panel, False)
    row["panel_label"] = label or ""
    row["on_panel"] = "yes" if label else "no"
    symbol = row.get("SYMBOL", "").upper()
    row["excluded_locus"] = "yes" if symbol and any(symbol.startswith(p) for p in excluded) else "no"
    called = set(row.get("CALLED_BY", "").split(","))
    best = {"ALT": None, "DP": None, "AF": None}
    n_pass = 0
    for c in callers:
        if c["caller"] not in called:
            continue
        n_pass += row.get(f"{c['prefix']}_FILTER") == "PASS"
        for k in best:
            v = number(row.get(f"{c['prefix']}_{k}"))
            if v is not None and (best[k] is None or v > best[k]):
                best[k] = v
    row["n_callers_pass"] = str(n_pass)
    row["best_alt_reads"] = "" if best["ALT"] is None else f"{best['ALT']:g}"
    row["best_depth"] = "" if best["DP"] is None else f"{best['DP']:g}"
    row["best_allele_fraction"] = "" if best["AF"] is None else f"{best['AF']:.4g}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--filters-table", required=True, type=Path)
    ap.add_argument("--selection-table", required=True, type=Path)
    ap.add_argument("--callers-table", required=True, type=Path)
    ap.add_argument("--panel-bed", required=True, type=Path)
    ap.add_argument("--aliases", type=Path)
    ap.add_argument("--excluded-loci", type=Path)
    ap.add_argument("--out-all", required=True, type=Path)
    ap.add_argument("--out-pass", required=True, type=Path)
    ap.add_argument("--out-counts", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    rules = load_rules(args.filters_table, args.selection_table)
    callers = read_tsv(args.callers_table)
    panel = panel_reader.load_panel(str(args.panel_bed))
    panel_reader.ALIAS_TO_SYMBOL = panel_reader.load_aliases(str(args.aliases) if args.aliases else None)
    excluded = panel_reader.load_excluded_loci(str(args.excluded_loci) if args.excluded_loci else None)
    active = "; ".join(f"{label} ({col} {test} {val if not isinstance(val, set) else 'listed terms'})"
                       for _, label, on, col, test, val in rules if on)
    counts = {}
    n = n_pass = 0
    with open(args.table, newline="") as fh, open(args.out_all, "w", newline="") as fa, \
            open(args.out_pass, "w", newline="") as fp:
        pos = fh.tell()
        line = fh.readline()
        while line.startswith("#"):
            fa.write(line)
            fp.write(line)
            pos = fh.tell()
            line = fh.readline()
        fh.seek(pos)
        note = (f"# label_small_variants.py {__version__}; active rules in order: {active}\n"
                f"# a cell without a value is written as '{EMPTY}'; no cell is empty\n")
        fa.write(note)
        fp.write(note)
        reader = csv.DictReader(fh, delimiter="\t")
        fields = reader.fieldnames + [c for c in ADDED if c not in reader.fieldnames]
        wa = csv.DictWriter(fa, fieldnames=fields, delimiter="\t", lineterminator="\n")
        wp = csv.DictWriter(fp, fieldnames=fields, delimiter="\t", lineterminator="\n")
        wa.writeheader()
        wp.writeheader()
        for row in reader:
            derive(row, callers, panel, excluded)
            hit = []
            for _, label, on, col, test, val in rules:
                if on and label not in hit and holds(row, col, test, val):
                    hit.append(label)
            row["Filter"] = hit[0] if hit else "PASS"
            row["Filter_all"] = ";".join(hit) if hit else "PASS"
            counts[row["Filter"]] = counts.get(row["Filter"], 0) + 1
            n += 1
            for k in fields:
                if not (row.get(k) or "").strip():
                    row[k] = EMPTY
            wa.writerow(row)
            if not hit:
                n_pass += 1
                wp.writerow(row)
    with open(args.out_counts, "w") as fh:
        fh.write("Filter\trows\n")
        for label in ["PASS"] + [l for _, l, on, *_ in rules if on]:
            if label in counts:
                fh.write(f"{label}\t{counts.pop(label)}\n")
        fh.write(f"all rows\t{n}\n")
    sys.stderr.write(f"label_small_variants: {n} rows, {n_pass} PASS\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
