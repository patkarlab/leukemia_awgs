#!/usr/bin/env python3
"""
pgx_prepare_calls.py

Prepares the call file a star-allele engine reads, from the calls of one
sample, and records what was done at every allele-defining position.

A star-allele engine needs a genotype at every position that defines an
allele; a position it is not given is a no call to it, not reference. A
variant caller writes variants only. This step therefore gives each defining
position one of three states:

  variant     the phased call file has a record there with the caller verdict
              of the rules table and a depth at or above the gate: the record
              is passed on with its genotype and phase set
  reference   no such record, and the gVCF of the same caller (its
              reference-call run over the engine's positions) has reference
              blocks over every base of the position's reference allele, each
              genotyped as reference with a depth at or above the gate: a
              reference genotype is written
  no call     anything else (depth below the gate, another verdict of the
              caller, a reference block the caller did not genotype, a variant
              record in the gVCF that the call file does not have, no record
              at all): nothing is written, so the engine sees a no call, and
              the reason is recorded

A missing position is never read as reference. The genotype quality the
caller gives is written beside each state (the lowest one of the records
used); it is a fact for the reader and no gate.

The gate is the value position_min_depth:<class> of the rules table for the
class of the position's entry (position_min_depth:other when the class has no
value of its own). Positions come from the engine's own positions file (VCF;
INFO PX names the entry, flag POI marks a position of interest that defines
no allele). Only positions of entries of the panel's entries table are used.

An entry that the sample is read as having one copy of (bin/sex_table.py: an
entry on the X chromosome outside the regions present twice in either sex, in
a sample with one X) differs in three ways: its gate is single_x_min_depth of
the rules table; its genotype is written as one allele, for the reference
state and for a variant the caller gives as homozygous; and a heterozygous
genotype of the caller there is a no call with that reason. An entry whose
copies are not determined is read as present twice.

Phase of the pairs of the pairs table is stated here, from the genotypes just
described: both heterozygous and in one phase set of the caller (then: same
or opposite chromosome, and how many other phased heterozygous calls of that
phase set lie between them), or the text of the pairs table when they are not
phased together, or that phase is not at issue.

Outputs
  --out-vcf        call file for the engine (uncompressed VCF)
  --out-positions  one line per position: state, reason, depth, gate,
                   copies, genotype quality, genotype, the allele fraction
                   the caller gives with that genotype, phase set
  --out-pairs      one line per pair of the pairs table with its statement

No gene, variant or caller is named in this script.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import subprocess
import sys
from pathlib import Path

import sex_table

__version__ = "0.4.0"


class PrepError(Exception):
    pass


def read_tsv(path, need):
    rows = [ln.rstrip("\n") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    if not rows:
        raise PrepError(f"{path}: empty")
    header = rows[0].split("\t")
    for c in need:
        if c not in header:
            raise PrepError(f"{path}: column '{c}' missing")
    return [dict(zip(header, (ln.split("\t") + [""] * len(header))[:len(header)])) for ln in rows[1:]]


def read_rules(path):
    return {r["key"]: r["value"] for r in read_tsv(path, ("key", "value"))}


def class_value(rules, key, cls):
    v = rules.get(f"{key}:{cls}", rules.get(f"{key}:other"))
    if v is None:
        raise PrepError(f"rules table: neither {key}:{cls} nor {key}:other")
    return float(v)


def read_positions(path, entries):
    """Positions of the engine's file whose entry is in the panel table."""
    opener = gzip.open if str(path).endswith(("gz", "bgz")) else open
    out = []
    with opener(path, "rt") as fh:
        for ln in fh:
            if ln.startswith("#"):
                continue
            f = ln.rstrip("\n").split("\t")
            info = dict(kv.partition("=")[::2] for kv in f[7].split(";"))
            for gene in info.get("PX", "").split(","):
                if gene in entries:
                    out.append({"chrom": f[0], "pos": int(f[1]), "id": f[2], "ref": f[3], "alt": f[4],
                                "entry": gene, "poi": "POI" in info})
    return out


def fetch(bcftools, vcf, regions_file):
    """Records of vcf that overlap the regions, as (chrom, pos, end, fields)."""
    p = subprocess.run([bcftools, "view", "-H", "-R", str(regions_file), str(vcf)], capture_output=True, text=True)
    if p.returncode != 0:
        raise PrepError(f"bcftools view failed on {vcf}: {p.stderr[-300:]}")
    recs, seen = [], set()
    for ln in p.stdout.splitlines():
        f = ln.split("\t")
        key = (f[0], f[1], f[3], f[4])
        if key in seen:
            continue
        seen.add(key)
        end = int(f[1]) + len(f[3]) - 1
        for kv in f[7].split(";"):
            if kv.startswith("END="):
                end = int(kv[4:])
        recs.append((f[0], int(f[1]), end, f))
    return recs


def sample_fields(f):
    return dict(zip(f[8].split(":"), f[9].split(":")))


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def alleles(gt):
    return gt.replace("|", "/").split("/")


def state_of(p, variants, blocks, gate, verdict, one_copy=False):
    """(state, reason, depth, genotype, phase set, record or None). one_copy:
    the sample has one copy of the position; the genotype is one allele."""
    ref_gt = "0" if one_copy else "0/0"
    first, last = p["pos"], p["pos"] + len(p["ref"]) - 1
    here = [r for r in variants if r[0] == p["chrom"] and r[1] <= last and r[2] >= first]
    if here:
        depths, bad = [], []
        for r in here:
            s = sample_fields(r[3])
            d = number(s.get("DP"))
            depths.append(d)
            if r[3][6] != verdict:
                bad.append(f"caller verdict {r[3][6]} at {r[0]}:{r[1]}")
            elif d is None or d < gate:
                bad.append(f"depth {s.get('DP', 'not given')} below {gate:g} at {r[0]}:{r[1]}")
            elif any(a == "." for a in alleles(s.get("GT", "."))):
                bad.append(f"no genotype at {r[0]}:{r[1]}")
            elif one_copy and len(set(alleles(s["GT"]))) > 1:
                fraction = f", allele fraction {s['AF']}" if s.get("AF", ".") not in (".", "") else ""
                bad.append(f"heterozygous genotype {s['GT']} at {r[0]}:{r[1]} where the sample has one copy"
                           f"{fraction}")
        s = sample_fields(here[0][3])
        known = [d for d in depths if d is not None]
        depth = f"{min(known):g}" if known else "not given"
        if bad:
            return "no call", "; ".join(bad), depth, s.get("GT", "."), s.get("PS", "."), None
        if one_copy:
            return "variant", "record of the phased call file; one copy, written as one allele", depth, \
                alleles(s["GT"])[0], ".", here
        return "variant", "record of the phased call file", depth, s.get("GT", "."), s.get("PS", "."), here
    over = [r for r in blocks if r[0] == p["chrom"] and r[1] <= last and r[2] >= first]
    other = [r for r in over if r[3][4] != "<NON_REF>"]
    if other:
        r = other[0]
        s = sample_fields(r[3])
        return "no call", (f"the gVCF has a variant record at {r[0]}:{r[1]} (verdict {r[3][6]}) "
                           f"that the phased call file does not have"), \
            s.get("DP", "not given"), s.get("GT", "."), ".", None
    cover = sorted((r for r in over if r[3][4] == "<NON_REF>"), key=lambda r: r[1])
    at, depths = first, []
    for r in cover:
        if r[1] > at:
            break
        s = sample_fields(r[3])
        d = number(s.get("MIN_DP", s.get("DP")))
        if set(alleles(s.get("GT", "."))) != {"0"}:
            return "no call", f"reference block at {r[0]}:{r[1]} is not genotyped as reference", \
                "not given" if d is None else f"{d:g}", s.get("GT", "."), ".", None
        depths.append(d)
        at = max(at, r[2] + 1)
    if at <= last:
        return "no call", "no record in the phased call file and no reference block over the position", \
            "not given", ".", ".", None
    if any(d is None for d in depths):
        return "no call", "reference block without a depth", "not given", ref_gt, ".", None
    depth = min(depths)
    if depth < gate:
        return "no call", f"depth {depth:g} below {gate:g}", f"{depth:g}", ref_gt, ".", None
    if one_copy:
        return "reference", "reference block of the gVCF; one copy, written as one allele", f"{depth:g}", \
            ref_gt, ".", None
    return "reference", "reference block of the gVCF", f"{depth:g}", ref_gt, ".", None


def quality_of(p, variants, blocks):
    """Lowest genotype quality of the records over the position: those of the call file, else of the gVCF."""
    first, last = p["pos"], p["pos"] + len(p["ref"]) - 1
    for source in (variants, blocks):
        values = [number(sample_fields(r[3]).get("GQ")) for r in source
                  if r[0] == p["chrom"] and r[1] <= last and r[2] >= first]
        if values:
            known = [v for v in values if v is not None]
            return f"{min(known):g}" if known else "not given"
    return "not given"


def fraction_of(p, variants):
    """The allele fraction of the record of the call file over the position,
    as the caller gives it: the record whose genotype the table shows. A
    fact for the reader; no state and no allele is read from it."""
    first, last = p["pos"], p["pos"] + len(p["ref"]) - 1
    here = [r for r in variants if r[0] == p["chrom"] and r[1] <= last and r[2] >= first]
    if not here:
        return "not applicable: no record of the call file at the position"
    given = sample_fields(here[0][3]).get("AF", ".")
    return given if given not in (".", "") else "not given"


def pair_statement(pair, by_id, variants):
    a, b = by_id.get(pair["variant_a"]), by_id.get(pair["variant_b"])
    for name, x in ((pair["variant_a"], a), (pair["variant_b"], b)):
        if x is None:
            return f"not assessed: {name} is not a position of the engine"
    for x, name in ((a, pair["name_a"]), (b, pair["name_b"])):
        if x["state"] == "no call":
            return f"not assessed: no call at {name} ({x['reason']})"
    het = [len(set(alleles(x["genotype"]))) > 1 for x in (a, b)]
    said = f"{pair['name_a']} {a['genotype']}, {pair['name_b']} {b['genotype']} ({pair['distance']} apart)"
    if not all(het):
        return f"phase not at issue: {said}; not both heterozygous"
    together = ("|" in a["genotype"] and "|" in b["genotype"] and a["phase_set"] not in (".", "")
                and a["phase_set"] == b["phase_set"])
    if not together:
        return f"{pair['if_unphased']} Calls: {said}; phase sets {a['phase_set']} and {b['phase_set']}."
    lo, hi = sorted((a["pos"], b["pos"]))
    between = 0
    for r in variants:
        if r[0] == a["chrom"] and lo < r[1] < hi:
            s = sample_fields(r[3])
            if "|" in s.get("GT", "") and s.get("PS") == a["phase_set"] and len(set(alleles(s["GT"]))) > 1:
                between += 1
    side = [alleles(x["genotype"]).index(next(g for g in alleles(x["genotype"]) if g != "0")) for x in (a, b)]
    where = "on the same chromosome (cis)" if side[0] == side[1] else "on opposite chromosomes (trans)"
    return (f"phased by the caller: both heterozygous, in one phase set ({a['phase_set']}), {where}; "
            f"{between} other phased heterozygous call(s) of that phase set lie between them. Calls: {said}.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--positions-vcf", required=True, type=Path, help="the engine's positions file")
    ap.add_argument("--phased-vcf", required=True, type=Path, help="the caller's phased call file (indexed)")
    ap.add_argument("--gvcf", required=True, type=Path, help="the caller's gVCF (indexed)")
    ap.add_argument("--entries-table", required=True, type=Path)
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--pairs-table", required=True, type=Path)
    ap.add_argument("--sex-table", required=True, type=Path, help="the one-line table of sample_sex.py")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--bcftools", default="bcftools")
    ap.add_argument("--out-vcf", required=True, type=Path)
    ap.add_argument("--out-positions", required=True, type=Path)
    ap.add_argument("--out-pairs", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        rules = read_rules(args.rules_table)
        verdict = rules.get("position_caller_verdict")
        if not verdict:
            raise PrepError("rules table: position_caller_verdict missing")
        entry_rows = read_tsv(args.entries_table, ("symbol", "reporting_class", "hg38_chrom", "hg38_start",
                                                   "hg38_end"))
        entries = {r["symbol"]: r["reporting_class"] for r in entry_rows}
        # Entries the sample has one copy of; one whose copies are not
        # determined is read as present twice.
        try:
            sex = sex_table.read(args.sex_table)
        except sex_table.SexTableError as exc:
            raise PrepError(str(exc))
        one_copy = {r["symbol"] for r in entry_rows
                    if sex_table.copies(sex, r["hg38_chrom"], r["hg38_start"], r["hg38_end"], "hg38") == "1"}
        single_gate = number(rules.get("single_x_min_depth"))
        if single_gate is None:
            raise PrepError("rules table: single_x_min_depth missing or not a number")
        pairs = read_tsv(args.pairs_table, ("entry", "variant_a", "variant_b", "name_a", "name_b",
                                            "distance", "if_unphased"))
        positions = read_positions(args.positions_vcf, entries)
        if not positions:
            raise PrepError("no position of the engine belongs to an entry of the panel table")
        regions = args.out_vcf.with_suffix(".regions.tsv")
        chroms = []
        with open(regions, "w") as fh:
            for p in positions:
                fh.write(f"{p['chrom']}\t{p['pos']}\t{p['pos'] + len(p['ref']) - 1}\n")
                if p["chrom"] not in chroms:
                    chroms.append(p["chrom"])
            by_id = {p["id"]: p for p in positions}
            for pr in pairs:
                a, b = by_id.get(pr["variant_a"]), by_id.get(pr["variant_b"])
                if a and b and a["chrom"] == b["chrom"]:
                    lo, hi = sorted((a["pos"], b["pos"]))
                    fh.write(f"{a['chrom']}\t{lo}\t{hi}\n")
        variants = fetch(args.bcftools, args.phased_vcf, regions)
        blocks = fetch(args.bcftools, args.gvcf, regions)
        regions.unlink()
        out_records, written = [], set()
        for p in positions:
            single = p["entry"] in one_copy
            gate = single_gate if single else class_value(rules, "position_min_depth", entries[p["entry"]])
            p["gate"], p["copies"] = gate, "1" if single else "2"
            (p["state"], p["reason"], p["depth"], p["genotype"], p["phase_set"], recs) = \
                state_of(p, variants, blocks, gate, verdict, single)
            p["genotype_quality"] = quality_of(p, variants, blocks)
            p["allele_fraction"] = fraction_of(p, variants)
            if p["state"] == "variant":
                for r in recs:
                    key = (r[0], r[1], r[3][3], r[3][4])
                    if key not in written:
                        written.add(key)
                        s = sample_fields(r[3])
                        if single:
                            s = dict(s, GT=alleles(s["GT"])[0], PS=".")
                        fmt = ["GT"] + [k for k in ("PS", "DP") if s.get(k, ".") not in (".", "")]
                        out_records.append((chroms.index(r[0]), r[1],
                                            [r[0], str(r[1]), ".", r[3][3], r[3][4], ".", "PASS", ".",
                                             ":".join(fmt), ":".join(s[k] for k in fmt)]))
            elif p["state"] == "reference":
                key = (p["chrom"], p["pos"], p["ref"], p["alt"])
                if key not in written:
                    written.add(key)
                    out_records.append((chroms.index(p["chrom"]), p["pos"],
                                        [p["chrom"], str(p["pos"]), p["id"], p["ref"], p["alt"], ".", "PASS", ".",
                                         "GT:DP", f"{p['genotype']}:{p['depth']}"]))
        with open(args.out_vcf, "w") as out:
            out.write("##fileformat=VCFv4.2\n")
            out.write(f"##source=pgx_prepare_calls.py {__version__}: variant records of the phased call file and "
                      f"reference genotypes from the gVCF at the engine's positions; a position not written is a no call; "
                      f"one allele where the sample has one copy\n")
            for c in chroms:
                out.write(f"##contig=<ID={c}>\n")
            out.write('##FILTER=<ID=PASS,Description="All filters passed">\n'
                      '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">\n'
                      '##FORMAT=<ID=PS,Number=1,Type=Integer,Description="Phase set">\n'
                      '##FORMAT=<ID=DP,Number=1,Type=Integer,Description="Depth as the caller gives it">\n')
            out.write(f"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t{args.sample}\n")
            for _, _, rec in sorted(out_records, key=lambda x: (x[0], x[1])):
                out.write("\t".join(rec) + "\n")
        cols = ["sample", "entry", "chrom", "pos", "id", "ref", "alt", "role", "state", "reason", "depth",
                "min_depth", "copies", "genotype_quality", "genotype", "allele_fraction", "phase_set"]
        with open(args.out_positions, "w", newline="") as fh:
            fh.write(f"# pgx_prepare_calls.py {__version__}; one line per position of the engine's positions file "
                     f"that belongs to an entry of the panel; caller verdict required: {verdict}\n")
            fh.write(f"# sex: {sex['sex']} ({sex['sex_source']}); entries read as present once: "
                     f"{', '.join(sorted(one_copy)) or 'none'}; their gate is single_x_min_depth "
                     f"{single_gate:g} and their genotype is one allele\n")
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n", extrasaction="ignore")
            w.writeheader()
            for p in positions:
                w.writerow(dict(p, sample=args.sample, min_depth=f"{p['gate']:g}",
                                role="position of interest" if p["poi"] else "allele-defining"))
        with open(args.out_pairs, "w", newline="") as fh:
            w = csv.writer(fh, delimiter="\t", lineterminator="\n")
            w.writerow(["sample", "entry", "variant_a", "variant_b", "statement"])
            for pr in pairs:
                w.writerow([args.sample, pr["entry"], pr["name_a"], pr["name_b"],
                            pair_statement(pr, by_id, variants)])
    except PrepError as exc:
        sys.stderr.write(f"pgx_prepare_calls: {exc}\n")
        return 1
    n = {s: sum(p["state"] == s for p in positions) for s in ("variant", "reference", "no call")}
    sys.stderr.write(f"pgx_prepare_calls: {len(positions)} positions: {n['variant']} variant, "
                     f"{n['reference']} reference, {n['no call']} no call\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
