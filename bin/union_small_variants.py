#!/usr/bin/env python3
"""
union_small_variants.py

One row per variant that at least one small-variant caller calls, with every
caller's own verdict and figures beside it. Nothing is filtered here: a row
enters when any caller calls the variant, whatever that caller's or another
caller's quality verdict.

Rule for records that are not calls
-----------------------------------
A caller may write records for candidates it examined and judged not to be a
variant (for example a reference call). Which verdicts mean that is read per
caller from the callers table (column not_a_call). Such a record does not
make a row of its own; where another caller calls the same variant it is
carried on that row as this caller's verdict. (Laboratory, 22 Dec 2026.)

Inputs
------
  --caller NAME=VCF   one or more; NAME must be a row of the callers table.
                      A caller may be given more than once (several files).
  --callers-table     assets/small_variant_callers.tsv: caller, prefix,
                      af_tag, not_a_call.
  --fasta             reference; records are split to one allele per row and
                      left-aligned (bcftools norm) before they are compared.

Outputs
-------
  --out-vcf     sites file, one line per variant, INFO:
                  CALLERS      callers with any record of the variant
                  CALLED_BY    callers that call it
                  N_CALLED     their number
                  <prefix>_FILTER, _QUAL, _GT, _DP, _ALT (reads with the
                  allele), _AF   per caller, as that caller wrote them
  --out-counts  what went in and what came out, per caller, so that no
                record leaves unaccounted for.

No caller is named in this script; no threshold is applied.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path

__version__ = "0.1.0"

BASES = set("ACGTN")
FIELDS = ("FILTER", "QUAL", "GT", "DP", "ALT", "AF")


class UnionError(Exception):
    pass


def load_callers(path):
    """{caller: {prefix, af_tag, not_a_call(set)}} in table order."""
    callers = OrderedDict()
    with open(path) as fh:
        rows = [ln.rstrip("\n") for ln in fh if ln.strip() and not ln.startswith("#")]
    if not rows:
        raise UnionError(f"{path}: no rows")
    header = rows[0].split("\t")
    for need in ("caller", "prefix", "af_tag", "not_a_call"):
        if need not in header:
            raise UnionError(f"{path}: column '{need}' missing")
    for ln in rows[1:]:
        row = dict(zip(header, [x.strip() for x in ln.split("\t")]))
        name, prefix = row["caller"], row["prefix"]
        if not name or not prefix or not row["af_tag"]:
            raise UnionError(f"{path}: caller, prefix and af_tag are required: {ln!r}")
        if name in callers:
            raise UnionError(f"{path}: caller '{name}' listed twice")
        if prefix in {c["prefix"] for c in callers.values()}:
            raise UnionError(f"{path}: prefix '{prefix}' used twice")
        if not prefix.replace("_", "").isalnum():
            raise UnionError(f"{path}: prefix '{prefix}' must be letters, digits or '_'")
        callers[name] = {
            "prefix": prefix,
            "af_tag": row["af_tag"],
            "not_a_call": {v for v in row["not_a_call"].replace(" ", "").split(",") if v},
        }
    return callers


def read_records(bcftools, fasta, vcf, af_tag):
    """Yield (chrom, pos, ref, alt, qual, filter, gt, dp, ad, af) for every
    record of a call file, one allele per record, left-aligned."""
    norm = subprocess.Popen(
        [bcftools, "norm", "-m-", "-f", str(fasta), "--check-ref", "w", "-Ou", str(vcf)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    fmt = "%CHROM\t%POS\t%REF\t%ALT\t%QUAL\t%FILTER[\t%GT\t%DP\t%AD\t%" + af_tag + "]\n"
    query = subprocess.Popen([bcftools, "query", "-f", fmt, "-"],
                             stdin=norm.stdout, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
    norm.stdout.close()
    for line in query.stdout:
        f = line.rstrip("\n").split("\t")
        if len(f) < 10:
            f += ["."] * (10 - len(f))
        yield f[:10]
    q_err = query.stderr.read()
    n_err = norm.stderr.read().decode(errors="replace")
    if query.wait() != 0 or norm.wait() != 0:
        raise UnionError(f"bcftools failed on {vcf}: {n_err[-400:]} {q_err[-400:]}")


def alt_reads(ad):
    """Reads with the allele, from 'ref,alt' as written after the split."""
    parts = [p for p in str(ad).split(",") if p != ""]
    if len(parts) >= 2 and parts[1] not in (".", ""):
        return parts[1]
    return "."


def clean(value):
    v = str(value).strip()
    return "." if v in ("", ".") else v.replace(";", "+").replace(" ", "_").replace("=", ":")


def contig_order(fasta):
    order = {}
    fai = Path(str(fasta) + ".fai")
    if fai.is_file():
        with open(fai) as fh:
            for i, line in enumerate(fh):
                order[line.split("\t", 1)[0]] = i
    return order


def build(callers, inputs, bcftools, fasta):
    """(rows, counts). rows: {key: {caller: record}} for every variant that
    at least one caller calls."""
    seen = {}
    counts = OrderedDict((name, Counter()) for name in callers)
    for name, vcf in inputs:
        spec = callers[name]
        for chrom, pos, ref, alt, qual, filt, gt, dp, ad, af in read_records(
                bcftools, fasta, vcf, spec["af_tag"]):
            c = counts[name]
            c["records_read"] += 1
            if not alt or alt in (".", "*") or alt.startswith("<") or \
                    not set(alt.upper()) <= BASES or not set(ref.upper()) <= BASES:
                c["not_a_sequence_allele"] += 1
                continue
            verdicts = set(filt.split(";")) if filt not in ("", ".") else {"."}
            called = not (verdicts & spec["not_a_call"])
            rec = {"FILTER": clean(filt), "QUAL": clean(qual), "GT": clean(gt),
                   "DP": clean(dp), "ALT": alt_reads(ad),
                   "AF": clean(af.split(",")[0]), "_called": called}
            key = (chrom, int(pos), ref, alt)
            have = seen.setdefault(key, {})
            if name in have:
                c["second_record_of_same_allele"] += 1
                # the calling record stands; between two of a kind, the first
                if have[name]["_called"] or not called:
                    continue
            have[name] = rec
    rows = {}
    for key, per in seen.items():
        if any(r["_called"] for r in per.values()):
            rows[key] = per
            for name, r in per.items():
                counts[name]["rows_called" if r["_called"] else
                             "rows_carried_as_verdict_only"] += 1
        else:
            for name in per:
                counts[name]["not_a_call_and_no_other_caller_calls_it"] += 1
    return rows, counts


def write_vcf(path, rows, callers, fasta, sample):
    order = contig_order(fasta)
    keys = sorted(rows, key=lambda k: (order.get(k[0], len(order)), k[0], k[1], k[2], k[3]))
    with open(path, "w") as out:
        out.write("##fileformat=VCFv4.2\n")
        out.write(f"##source=union_small_variants.py {__version__}\n")
        out.write(f"##sample={sample}\n")
        fai = Path(str(fasta) + ".fai")
        if fai.is_file():
            with open(fai) as fh:
                for line in fh:
                    name, length = line.split("\t")[:2]
                    out.write(f"##contig=<ID={name},length={length}>\n")
        out.write('##INFO=<ID=CALLERS,Number=.,Type=String,Description="Callers with any record of this variant">\n')
        out.write('##INFO=<ID=CALLED_BY,Number=.,Type=String,Description="Callers that call this variant">\n')
        out.write('##INFO=<ID=N_CALLED,Number=1,Type=Integer,Description="Number of callers that call this variant">\n')
        for name, spec in callers.items():
            for field, what in (("FILTER", "verdict"), ("QUAL", "quality"), ("GT", "genotype"),
                                ("DP", "depth"), ("ALT", "reads with the allele"),
                                ("AF", "allele fraction")):
                out.write(f'##INFO=<ID={spec["prefix"]}_{field},Number=1,Type=String,'
                          f'Description="{name}: {what}, as the caller wrote it">\n')
        out.write("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n")
        for key in keys:
            per = rows[key]
            present = [n for n in callers if n in per]
            called = [n for n in present if per[n]["_called"]]
            info = [f"CALLERS={','.join(present)}", f"CALLED_BY={','.join(called)}",
                    f"N_CALLED={len(called)}"]
            for name in present:
                prefix = callers[name]["prefix"]
                info += [f"{prefix}_{f}={per[name][f]}" for f in FIELDS]
            out.write(f"{key[0]}\t{key[1]}\t.\t{key[2]}\t{key[3]}\t.\t.\t{';'.join(info)}\n")
    return len(keys)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--caller", action="append", required=True, metavar="NAME=VCF")
    ap.add_argument("--callers-table", required=True, type=Path)
    ap.add_argument("--fasta", required=True, type=Path)
    ap.add_argument("--out-vcf", required=True, type=Path)
    ap.add_argument("--out-counts", required=True, type=Path)
    ap.add_argument("--bcftools", default="bcftools")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        callers = load_callers(args.callers_table)
        inputs = []
        for item in args.caller:
            if "=" not in item:
                raise UnionError(f"--caller takes NAME=VCF, got {item!r}")
            name, vcf = item.split("=", 1)
            if name not in callers:
                raise UnionError(f"caller '{name}' is not in {args.callers_table}")
            if not Path(vcf).is_file():
                raise UnionError(f"no such file: {vcf}")
            inputs.append((name, vcf))
        used = OrderedDict((n, callers[n]) for n in callers if n in {i[0] for i in inputs})
        rows, counts = build(used, inputs, args.bcftools, args.fasta)
        n = write_vcf(args.out_vcf, rows, used, args.fasta, args.sample)
    except UnionError as exc:
        sys.stderr.write(f"union_small_variants: {exc}\n")
        return 1
    keys = ["records_read", "not_a_sequence_allele", "second_record_of_same_allele",
            "rows_called", "rows_carried_as_verdict_only",
            "not_a_call_and_no_other_caller_calls_it"]
    with open(args.out_counts, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["sample", "caller"] + keys)
        for name in used:
            w.writerow([args.sample, name] + [counts[name][k] for k in keys])
        w.writerow([args.sample, "(union)", "", "", "", n, "", ""])
    sys.stderr.write(f"union_small_variants: {n} variants from {len(used)} caller(s) -> {args.out_vcf}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
