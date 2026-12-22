#!/usr/bin/env python3
"""
select_sv_by_genes.py

From the annotated structural-variant table of a sample, the rows that touch
a gene of a gene table: a breakend inside the gene body, or, for the types
named in the rules table, a same-chromosome event that spans the gene. Every
column of the row is kept; no row is dropped for its support or its filter.

Columns added
-------------
  genes_touched   the genes, each with how: "breakend inside" or "spanned"
  origin_note     the statement of the rules table, on every row

Coordinates are those of the table (T2T), compared with the T2T gene bodies
of the gene table (0-based start). No gene and no type is written here.
"""
import argparse
import csv
import sys
from pathlib import Path

__version__ = "0.1.0"
NEED = ["sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b"]


def read_tsv(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    head = rows[0]
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:]]


def integer(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--genes-table", required=True, type=Path)
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    rules = {r["key"]: r["value"] for r in read_tsv(args.rules_table)}
    if not rules.get("origin_note", "").strip():
        raise SystemExit(f"select_sv_by_genes: {args.rules_table} has no origin_note")
    span_types = {t for t in rules.get("sv_span_types", "").replace(" ", "").split(",") if t}
    genes = {}
    for g in read_tsv(args.genes_table):
        start, end = integer(g.get("t2t_gene_start")), integer(g.get("t2t_gene_end"))
        if not g.get("t2t_chrom") or start is None or end is None:
            raise SystemExit(f"select_sv_by_genes: {g.get('symbol')} has no T2T gene body in {args.genes_table}")
        genes.setdefault(g["t2t_chrom"], []).append((start + 1, end, g["symbol"]))
    n = kept = 0
    with open(args.table, newline="") as fh, open(args.out, "w", newline="") as out:
        lines = fh.readlines()
        notes = []
        while lines and lines[0].startswith("#"):
            notes.append(lines.pop(0))
        reader = csv.DictReader(lines, delimiter="\t")
        head = reader.fieldnames or []
        missing = [c for c in NEED if c not in head]
        if missing:
            raise SystemExit(f"select_sv_by_genes: the table lacks column(s) {missing}")
        for line in notes:
            out.write(line)
        out.write(f"# select_sv_by_genes.py {__version__}; rows with a breakend inside a gene of "
                  f"{args.genes_table.name}, or of type {','.join(sorted(span_types)) or 'none'} spanning one\n"
                  f"# {rules['origin_note']}\n")
        w = csv.DictWriter(out, fieldnames=head + ["genes_touched", "origin_note"], delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        for row in reader:
            n += 1
            a, b = integer(row["pos_a"]), integer(row["pos_b"])
            touched = {}
            for chrom, pos in ((row["chrom_a"], a), (row["chrom_b"], b)):
                for start, end, symbol in genes.get(chrom, []):
                    if pos is not None and start <= pos <= end:
                        touched[symbol] = "breakend inside"
            if (row["sv_type"] in span_types and row["chrom_a"] == row["chrom_b"]
                    and a is not None and b is not None):
                low, high = min(a, b), max(a, b)
                for start, end, symbol in genes.get(row["chrom_a"], []):
                    if low <= start and end <= high and symbol not in touched:
                        touched[symbol] = "spanned"
            if not touched:
                continue
            row["genes_touched"] = "; ".join(f"{s} ({how})" for s, how in sorted(touched.items()))
            row["origin_note"] = rules["origin_note"]
            for k in head:
                if not (row.get(k) or "").strip():
                    row[k] = "."
            w.writerow(row)
            kept += 1
    sys.stderr.write(f"select_sv_by_genes: {kept} of {n} rows touch a gene of the table\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
