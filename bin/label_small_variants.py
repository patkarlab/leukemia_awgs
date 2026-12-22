#!/usr/bin/env python3
"""
label_small_variants.py

Adds plain facts to every row of the small-variant table and writes two
tables: all rows (none removed), and the rows whose Filter reads PASS.

The Filter column is not made here. It comes with the table (off panel, common,
non-exonic or PASS, written by bin/small_variant_table.py from the rules of the
filters table) and is carried unchanged. This step applies no rule, no
threshold and no evidence gate, and adds no column that interprets a row:
whether a variant is germline or somatic, pathogenic or benign, is the
reader's to decide from the columns.

Columns added (facts)
---------------------
  panel_label, on_panel     the gene of the row is, or is not, a gene of the
                            panel BED
  excluded_locus            the gene starts with a prefix of the excluded
                            loci table
  n_callers_pass            callers that call the row with their PASS verdict
  best_alt_reads, best_depth, best_allele_fraction
                            highest value among the callers that call the row
                            (each caller's own figures and verdict are columns
                            of the table)
  <list>                    yes or no: the gene of the row is in a gene list
                            given with --gene-list <list>=<table> (first
                            column of the table; aliases resolved)

No gene or caller is named in this script.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import filter_al_somatic_candidates as panel_reader

__version__ = "0.4.0"
EMPTY = "."
ADDED = ["panel_label", "on_panel", "excluded_locus", "n_callers_pass", "best_alt_reads",
         "best_depth", "best_allele_fraction"]
FILTER_VALUES = ("off panel", "common", "non-exonic", "PASS")


def read_tsv(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    head = rows[0]
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:]]


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_gene_lists(specs):
    """--gene-list NAME=TABLE -> {NAME: set of symbols of the first column}."""
    lists = {}
    for spec in specs or []:
        name, _, path = spec.partition("=")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) or not path:
            raise SystemExit(f"label_small_variants: --gene-list wants NAME=TABLE, not '{spec}'")
        rows = [ln.split("\t")[0].strip() for ln in open(path) if ln.strip() and not ln.startswith("#")]
        lists[name] = {canonical(s) for s in rows[1:] if s}
        if not lists[name]:
            raise SystemExit(f"label_small_variants: gene list {path} is empty")
    return lists


def canonical(symbol):
    s = symbol.strip().upper()
    return (panel_reader.ALIAS_TO_SYMBOL or {}).get(s, s)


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
    ap.add_argument("--callers-table", required=True, type=Path)
    ap.add_argument("--panel-bed", required=True, type=Path)
    ap.add_argument("--aliases", type=Path)
    ap.add_argument("--excluded-loci", type=Path)
    ap.add_argument("--gene-list", action="append", default=[], metavar="NAME=TABLE",
                    help="adds column NAME: yes when the gene of the row is in the first column of TABLE")
    ap.add_argument("--out-all", required=True, type=Path)
    ap.add_argument("--out-pass", required=True, type=Path)
    ap.add_argument("--out-counts", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    callers = read_tsv(args.callers_table)
    panel = panel_reader.load_panel(str(args.panel_bed))
    panel_reader.ALIAS_TO_SYMBOL = panel_reader.load_aliases(str(args.aliases) if args.aliases else None)
    excluded = panel_reader.load_excluded_loci(str(args.excluded_loci) if args.excluded_loci else None)
    gene_lists = load_gene_lists(args.gene_list)
    clash = [c for c in gene_lists if c in ADDED]
    if clash:
        raise SystemExit(f"label_small_variants: a gene list repeats a column name: {clash}")
    added = ADDED + list(gene_lists)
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
        note = (f"# label_small_variants.py {__version__}; facts added, no rule applied; Filter is "
                f"carried unchanged ({', '.join(FILTER_VALUES)})\n"
                f"# a cell without a value is written as '{EMPTY}'; no cell is empty\n")
        fa.write(note)
        fp.write(note)
        reader = csv.DictReader(fh, delimiter="\t")
        if "Filter" not in reader.fieldnames:
            raise SystemExit("label_small_variants: the table has no Filter column")
        fields = reader.fieldnames + [c for c in added if c not in reader.fieldnames]
        wa = csv.DictWriter(fa, fieldnames=fields, delimiter="\t", lineterminator="\n")
        wp = csv.DictWriter(fp, fieldnames=fields, delimiter="\t", lineterminator="\n")
        wa.writeheader()
        wp.writeheader()
        for row in reader:
            derive(row, callers, panel, excluded)
            symbol = canonical(row.get("SYMBOL", ""))
            for name, members in gene_lists.items():
                row[name] = "yes" if symbol and symbol in members else "no"
            if row["Filter"] not in FILTER_VALUES:
                raise SystemExit(f"label_small_variants: Filter '{row['Filter']}' at {row.get('chrom')}:"
                                 f"{row.get('pos')} is not one of {', '.join(FILTER_VALUES)}")
            counts[row["Filter"]] = counts.get(row["Filter"], 0) + 1
            n += 1
            for k in fields:
                if not (row.get(k) or "").strip():
                    row[k] = EMPTY
            wa.writerow(row)
            if row["Filter"] == "PASS":
                n_pass += 1
                wp.writerow(row)
    with open(args.out_counts, "w") as fh:
        fh.write("Filter\trows\n")
        for label in FILTER_VALUES:
            fh.write(f"{label}\t{counts.get(label, 0)}\n")
        fh.write(f"all rows\t{n}\n")
    sys.stderr.write(f"label_small_variants: {n} rows, {n_pass} PASS\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
