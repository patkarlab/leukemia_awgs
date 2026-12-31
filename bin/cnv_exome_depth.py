#!/usr/bin/env python3
"""
cnv_exome_depth.py

The molecules at each exon of a sample against those of the pooled normals, called with ExomeDepth (bin/cnv_exome_depth.R).

The counts are those of bin/cnv_count.py. Neighbouring exons are read by the same long molecules, and ExomeDepth takes each exon as a
witness of its own, so its Bayes factor is too sure of itself; the limit is set from the normals and is no part of this script.

Written: PREFIX.exome_depth.tsv, a row for each call with its exons, and PREFIX.exome_depth.fit.tsv, the quality of the comparison.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import cnv_normals
import cnv_pool

__version__ = "0.1.0"
RULES = ("same_sex_min_normals", "exome_depth_transition", "exon_pool_min_reads")
COLUMNS = ["chrom", "start", "end", "region", "exon_bins", "type", "bayes_factor", "reads_expected", "reads_observed", "reads_ratio"]


def rows_for(bins, sample, normals, sex, rules):
    """The rows for ExomeDepth; X and Y against the normals of the sex, or not at all.

    ExomeDepth takes one share of the sample for all exons. The normals of the sex are fewer than all, so their pool on X and Y is brought to
    the size of the whole pool, by the molecules of both at the exons of the other chromosomes."""
    own = [c for s, c in normals if s == sex]
    other = [i for i, b in enumerate(bins) if b[4] == "exon" and b[0] not in cnv_pool.SEX_CHROMOSOMES]
    every, of_sex = (sum(int(c[i][5]) for c in group for i in other if c[i][5] != ".") for group in ([c for _s, c in normals], own))
    size = every / of_sex if of_sex else 1.0
    out, unread = [], 0
    for i, b in enumerate(bins):
        if b[4] != "exon" or sample[i][5] == ".":
            continue
        members = [c for _s, c in normals]
        if b[0] in cnv_pool.SEX_CHROMOSOMES:
            if len(own) < rules["same_sex_min_normals"]:
                continue
            members = own
        pooled = sum(int(c[i][5]) for c in members)
        if pooled < rules["exon_pool_min_reads"] * len(members):
            unread += 1
            continue
        out.append((b[0], int(b[1]), int(b[2]), b[3], int(sample[i][5]), round(pooled * size) if members is own else pooled))
    return out, unread


def call(rows, rules, prefix, work, rscript="Rscript"):
    given = Path(work) / "exons.tsv"
    with open(given, "w") as fh:
        fh.write("chrom\tstart\tend\tname\tsample\treference\n" + "".join("\t".join(str(c) for c in r) + "\n" for r in rows))
    done = subprocess.run([rscript, "--vanilla", str(Path(__file__).with_name("cnv_exome_depth.R")), str(given), f"{work}/e", str(rules["exome_depth_transition"])],
                          capture_output=True, text=True)
    if done.returncode:
        raise cnv_normals.CnvError(f"ExomeDepth stopped: {done.stderr.strip()[-400:]}")
    out = []
    _h, _c, calls = cnv_normals.read_table(f"{work}/e.calls.tsv")
    for first, last, kind, bf, expected, observed, ratio in calls:
        part = rows[int(first) - 1:int(last)]
        for region in dict.fromkeys(r[3] for r in part):      # a call over two regions is a row for each
            mine = [r for r in part if r[3] == region]
            out.append((mine[0][0], mine[0][1], mine[-1][2], region, len(mine), {"deletion": "loss", "duplication": "gain"}[kind], bf, expected, observed, ratio))
    _h, columns, fit = cnv_normals.read_table(f"{work}/e.fit.tsv")
    return out, dict(zip(columns, fit[0]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--counts", required=True, type=Path)
    ap.add_argument("--sex", required=True, choices=("female", "male", "not stated"))
    ap.add_argument("--bins", required=True, type=Path)
    ap.add_argument("--normals", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--out-prefix", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    rules = cnv_normals.read_rules(a.rules, RULES)
    _h, _c, bins = cnv_normals.read_table(a.bins, cnv_normals.BIN_COLUMNS)
    heads, normals = {}, []
    heads["the sample"], _c, sample = cnv_normals.read_table(a.counts)
    for number, sex, path in cnv_pool.normals_of(a.normals, a.counts, rules, a.sex):
        heads[f"normal {number}"], _c, counts = cnv_normals.read_table(path)
        cnv_pool.same(bins, counts, f"normal {number}")
        normals.append((sex, counts))
    cnv_pool.same(bins, sample, "the sample")
    key = cnv_normals.same_bins({**heads, "the bins": {cnv_normals.KEY: cnv_normals.content_sha256(a.bins)}})
    rows, unread = rows_for(bins, sample, normals, a.sex, rules)
    with tempfile.TemporaryDirectory(dir=a.out_prefix.resolve().parent) as work:
        calls, fit = call(rows, rules, a.out_prefix, work)
    head = {cnv_normals.KEY: key}
    cnv_normals.write_table(f"{a.out_prefix}.exome_depth.tsv", head, COLUMNS, calls)
    cnv_normals.write_table(f"{a.out_prefix}.exome_depth.fit.tsv", head, [*fit, "exons_not_read", "normals"], [[*fit.values(), unread, len(normals)]])
    print(f"{len(rows):,} exons, {unread} not read by the normals; {len(calls)} calls; correlation {fit['correlation']}, overdispersion {fit['phi']}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
