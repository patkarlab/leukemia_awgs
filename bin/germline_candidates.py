#!/usr/bin/env python3
"""
germline_candidates.py

Writes the germline candidates table of a tumour sample: the rows of the
clinical small-variant table whose Filter reads PASS (the rules of the
filter of the small-variant path; a row written for a call of the
duplication caller carries another label and is not taken) and that lie in
a gene with the germline role of the panel design. Every column of the
clinical table is kept. No other rule is applied and nothing is
interpreted: the reader decides.

Columns added
-------------
  gene_tier, gene_roles, gene_disease_context, gene_purpose
                 the row of the gene in the panel's gene table
  zygosity       heterozygous or homozygous, from the genotype of the caller
                 named in the rules table; "not genotyped" when that caller
                 does not call the row
  phase_set      phase set of the caller's phased call file; variants with
                 the same phase set were phased against each other
  haplotype      1 or 2 within that phase set (two heterozygous variants of
                 one phase set on different haplotypes are in trans)
  origin_note    the statement of the rules table, on every row

The sample has no matched normal. Nothing here proves an origin, and the
table says so on every row.

Settings (which column marks the genes, which caller, the statement) are
rows of the rules table; no gene, caller or threshold is written here.
"""
import argparse
import csv
import gzip
import subprocess
import sys
from pathlib import Path

__version__ = "0.3.0"
ADDED = ["gene_tier", "gene_roles", "gene_disease_context", "gene_purpose",
         "zygosity", "phase_set", "haplotype", "origin_note"]
GENE_COLUMNS = {"gene_tier": "tier", "gene_roles": "roles",
                "gene_disease_context": "disease_context", "gene_purpose": "purpose"}


def read_tsv(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    head = rows[0]
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:]]


def open_table(path):
    return gzip.open(path, "rt", newline="") if str(path).endswith(".gz") else open(path, newline="")


def load_rules(path):
    rules = {r["key"]: r["value"] for r in read_tsv(path)}
    for need in ("gene_column", "caller", "origin_note"):
        if not rules.get(need, "").strip():
            raise SystemExit(f"germline_candidates: {path} has no value for '{need}'")
    return rules


def read_phase(bcftools, fasta, vcf):
    """{(chrom, pos, ref, alt): (genotype, phase set)} of a phased call file,
    one allele per record and left-aligned, as the union writes its rows."""
    norm = subprocess.Popen([bcftools, "norm", "-m-", "-f", str(fasta), "--check-ref", "w", "-Ou", str(vcf)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    query = subprocess.Popen([bcftools, "query", "-f", "%CHROM\t%POS\t%REF\t%ALT[\t%GT\t%PS]\n", "-"],
                             stdin=norm.stdout, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    norm.stdout.close()
    phase = {}
    for line in query.stdout:
        f = line.rstrip("\n").split("\t")
        if len(f) >= 6:
            phase[(f[0], f[1], f[2], f[3])] = (f[4], f[5])
    q_err = query.stderr.read()
    n_err = norm.stderr.read().decode(errors="replace")
    if query.wait() != 0 or norm.wait() != 0:
        raise SystemExit(f"germline_candidates: bcftools failed on {vcf}: {n_err[-300:]} {q_err[-300:]}")
    return phase


def zygosity(gt):
    alleles = [a for a in gt.replace("|", "/").split("/") if a not in ("", ".")]
    alt = [a for a in alleles if a != "0"]
    if not alt:
        return "not genotyped"
    return "homozygous" if len(alleles) >= 2 and len(alt) == len(alleles) else "heterozygous"


def phase_cells(key, phase, why_none):
    if phase is None:
        return why_none, why_none
    gt, ps = phase.get(key, ("", ""))
    if "|" not in gt or ps in ("", "."):
        return "not phased", "not phased"
    first = gt.split("|")[0]
    return ps, ("1" if first not in ("0", ".") else "2")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path, help="the clinical small-variant table (plain or compressed)")
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--genes-table", required=True, type=Path)
    ap.add_argument("--callers-table", required=True, type=Path)
    ap.add_argument("--phased-vcf", type=Path, help="the caller's phased call file (optional)")
    ap.add_argument("--fasta", type=Path, help="reference, needed with --phased-vcf")
    ap.add_argument("--bcftools", default="bcftools")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--out-counts", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    rules = load_rules(args.rules_table)
    callers = {c["caller"]: c["prefix"] for c in read_tsv(args.callers_table)}
    if rules["caller"] not in callers:
        raise SystemExit(f"germline_candidates: caller '{rules['caller']}' of {args.rules_table} "
                         f"is not a row of {args.callers_table}")
    gt_column = callers[rules["caller"]] + "_GT"
    genes = {g["symbol"].upper(): g for g in read_tsv(args.genes_table)}
    phase = None
    why_none = "not assessed: no phased call file"
    if args.phased_vcf:
        if not args.fasta:
            raise SystemExit("germline_candidates: --phased-vcf needs --fasta")
        phase = read_phase(args.bcftools, args.fasta, args.phased_vcf)
    counts = {"rows": 0}
    with open_table(args.table) as fh, open(args.out, "w", newline="") as out:
        line = fh.readline()
        notes = []
        while line.startswith("#"):
            notes.append(line)
            line = fh.readline()
        head = line.rstrip("\n").split("\t")
        for need in (rules["gene_column"], gt_column, "Filter", "Gene", "Chr", "Start", "Ref", "Alt"):
            if need not in head:
                raise SystemExit(f"germline_candidates: the table lacks column '{need}'")
        for n in notes:
            out.write(n)
        out.write(f"# germline_candidates.py {__version__}; the rows of the table above with Filter PASS "
                  f"in genes with {rules['gene_column']} = yes; zygosity and phase from {rules['caller']}\n"
                  f"# {rules['origin_note']}\n")
        fields = head + [c for c in ADDED if c not in head]
        w = csv.DictWriter(out, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for row in csv.DictReader(fh, fieldnames=head, delimiter="\t"):
            if row[rules["gene_column"]] != "yes" or row["Filter"] != "PASS":
                continue
            gene = genes.get(row["Gene"].upper(), {})
            for column, source in GENE_COLUMNS.items():
                row[column] = gene.get(source) or "."
            row["zygosity"] = zygosity(row[gt_column])
            row["phase_set"], row["haplotype"] = phase_cells(
                (row["Chr"], row["Start"], row["Ref"], row["Alt"]), phase, why_none)
            row["origin_note"] = rules["origin_note"]
            w.writerow(row)
            counts["rows"] += 1
            for k in (f"zygosity: {row['zygosity']}",
                      "phased" if row["haplotype"] in ("1", "2") else "not phased"):
                counts[k] = counts.get(k, 0) + 1
    with open(args.out_counts, "w") as fh:
        fh.write("what\trows\n")
        for k in sorted(counts, key=lambda k: (k != "rows", k)):
            fh.write(f"{k}\t{counts[k]}\n")
    sys.stderr.write(f"germline_candidates: {counts['rows']} rows\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
