#!/usr/bin/env python3
"""
derive_gene_roles.py

Derives, from the gene table of the panel bundle, the list of the panel's
genes that carry a given role, and writes it as an asset table. The list is a
property of the panel design, so it is read from the bundle and never typed.

  bin/derive_gene_roles.py --bundle <bundle> --role GERM \\
      --out assets/aWGS_AL_v2_germline_genes.tsv

The bundle's gene table (scripts/genes_t2t.tsv) gives every entry its roles,
joined by ';'. A row is taken when --role is one of them. Written per gene:
symbol, tier, category, roles, disease context, purpose, and the gene body on
hg38 and on T2T (0-based start, as the bundle writes them). The MD5 of the gene table read is written into the header, so the
table states what it was derived from.

--check derives again and compares with the file already there; it exits 1
when they differ (the bundle changed, or the table was edited by hand).

No gene and no role is named in this script.
"""
import argparse
import csv
import hashlib
import io
import sys
from pathlib import Path

__version__ = "0.1.0"
GENE_TABLE = "scripts/genes_t2t.tsv"
# column of the bundle's gene table -> column of the asset table
COLUMNS = [("Symbol / region", "symbol"), ("Tier", "tier"), ("Category", "category"),
           ("Roles", "roles"), ("Disease context", "disease_context"), ("Purpose", "purpose"),
           ("hg38 chrom", "hg38_chrom"), ("hg38 gene start (0-based)", "hg38_gene_start"),
           ("hg38 gene end", "hg38_gene_end"),
           ("T2T chrom", "t2t_chrom"), ("Gene start (0-based)", "t2t_gene_start"), ("Gene end", "t2t_gene_end")]


def derive(bundle, role):
    src = Path(bundle) / GENE_TABLE
    if not src.is_file():
        raise SystemExit(f"derive_gene_roles: no {GENE_TABLE} under {bundle}")
    raw = src.read_bytes()
    rows = list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))
    missing = [c for c, _ in COLUMNS if rows and c not in rows[0]]
    if missing:
        raise SystemExit(f"derive_gene_roles: {src} lacks column(s) {missing}")
    taken, seen = [], set()
    for r in rows:
        if role not in [x.strip() for x in r["Roles"].split(";")]:
            continue
        symbol = r["Symbol / region"].strip()
        if symbol in seen:
            raise SystemExit(f"derive_gene_roles: {symbol} is listed twice with the role {role}")
        seen.add(symbol)
        if not (r["hg38 chrom"].strip() and r["hg38 gene start (0-based)"].strip().isdigit()
                and r["hg38 gene end"].strip().isdigit()):
            raise SystemExit(f"derive_gene_roles: {symbol} has no hg38 gene body in {src}")
        taken.append([" ".join(r[c].split()) or "." for c, _ in COLUMNS])
    if not taken:
        raise SystemExit(f"derive_gene_roles: no entry of {src} carries the role {role}")
    out = io.StringIO()
    out.write(f"# Genes of the panel with the role {role}, as the panel bundle gives them.\n"
              f"# GENERATED, do not edit by hand:\n"
              f"#   bin/derive_gene_roles.py --bundle <{Path(bundle).name}> --role {role}\n"
              f"# Read from:\n"
              f"#   {hashlib.md5(raw).hexdigest()}  {GENE_TABLE}\n"
              f"# {len(taken)} entries. A row is a gene of the panel design; what a pipeline step does\n"
              f"# with the list is written in that step, not here.\n")
    out.write("\t".join(name for _, name in COLUMNS) + "\n")
    for t in taken:
        out.write("\t".join(t) + "\n")
    return out.getvalue(), len(taken)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", required=True, type=Path, help="directory of the panel bundle")
    ap.add_argument("--role", required=True, help="a role of the bundle's gene table")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--check", action="store_true", help="compare with --out instead of writing it")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    text, n = derive(args.bundle, args.role)
    if args.check:
        if not args.out.is_file() or args.out.read_text() != text:
            sys.stderr.write(f"derive_gene_roles: {args.out} is not what the bundle gives for role {args.role}\n")
            return 1
        sys.stderr.write(f"derive_gene_roles: {args.out} reproduces from the bundle ({n} entries)\n")
        return 0
    args.out.write_text(text)
    sys.stderr.write(f"derive_gene_roles: {n} entries with role {args.role} -> {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
