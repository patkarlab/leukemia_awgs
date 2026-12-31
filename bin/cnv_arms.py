#!/usr/bin/env python3
"""
cnv_arms.py

The two copies of each chromosome arm, read over all regions of the panel on it, with the depth of the arm beside them.

One region of the panel holds a few hundred molecules; an arm holds those of ten or twenty regions. A loss, a gain or a neutral loss of
heterozygosity over an arm shifts the molecules of the two copies in every region the same way, and together the regions show it in a
tenth of the cells.

How it is read. In one phase set (bin/cnv_parents.py) the molecules of copy 1 and copy 2 weigh a and b bases. Were the copies alike,
(a - b)^2 would be the sum of the squared weights of the molecules on average, with twice its square as variance. What is above that, summed over the
phase sets of an arm, is the difference of the copies: difference^2 = sum((a - b)^2 - q) / sum((a + b)^2), and z is the sum over its spread. No
phase set has to be joined to another. The region that adds most is left out: a single region whose reads of one copy
align badly (the HLA genes) or that has a change of its own is not the arm. A phase set with fewer than arm_set_min_molecules is not
used, and an arm with fewer than arm_min_regions regions is "not read". An arm that is lost in every cell has no heterozygous site left and
is seen by its depth alone. X and Y hold two copies in a woman only: in any other sample their arms are not read.

The depth is the median of the background bins of the arm, against the normals of the panel. Together they name the change:

  one copy fewer in a share f of the cells    depth 1 - f/2    difference f / (2 - f)
  one copy more                               depth 1 + f/2    difference f / (2 + f)
  two of one parent and none of the other     depth 1          difference f

The nearest of the three by depth is named, with its share of cells. Depth alone (arm_min_log2) is written as such: then both copies have
changed, or the zero line of the sample lies elsewhere, as in a sample with many changed chromosomes. The table is a reading and no verdict; the report
has a ploidy engine of its own.

Dependencies: numpy.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import cnv_normals
import cnv_parents
import cnv_pool
import cnv_verdict

__version__ = "0.1.0"
RULES = ("arm_set_min_molecules", "arm_min_regions", "arm_copies_z", "arm_min_log2", "arm_min_bins")
COLUMNS = ["arm", "background_bins", "log2", "regions", "phase_sets", "molecules", "left_out", "difference_pct", "z", "reading", "cells_pct"]
NONE = "."


def read_arms(path):
    """{chromosome: [(start, end, arm)]} of a table of bands (chromosome, start, end, band ...); p and q are the first letter of the band."""
    arms = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) < 4 or f[3][:1] not in ("p", "q") or not f[1].isdigit():
                continue
            a = arms.setdefault((f[0], f[3][0]), [int(f[1]), int(f[2])])
            a[0], a[1] = min(a[0], int(f[1])), max(a[1], int(f[2]))
    out = {}
    for (chrom, letter), (start, end) in arms.items():
        out.setdefault(chrom, []).append((start, end, chrom.removeprefix("chr") + letter))
    return out


def arm_of(arms, chrom, start, end):
    middle = (start + end) // 2
    return next((name for lo, hi, name in arms.get(chrom, []) if lo <= middle < hi), None)


def region_terms(rows, least):
    """(excess, variance, square of the weights, phase sets, molecules) of a region, from its rows (start, end, molecule, phase set, copy)."""
    sets = {}
    for start, end, molecule, phase_set, copy in rows:
        if copy != cnv_parents.NONE:
            s = sets.setdefault(phase_set, {})
            s[(molecule, copy)] = s.get((molecule, copy), 0) + end - start
    excess = variance = square = 0.0
    n_sets = n_molecules = 0
    for s in sets.values():
        if len(s) < least:
            continue
        a, b = (sum(w for (_m, c), w in s.items() if c == k) for k in ("1", "2"))
        q = sum(w * w for w in s.values())
        excess, variance, square = excess + (a - b) ** 2 - q, variance + 2 * q * q, square + (a + b) ** 2
        n_sets, n_molecules = n_sets + 1, n_molecules + len(s)
    return excess, variance, square, n_sets, n_molecules


def name_change(difference, level):
    """(what it is, share of cells) of a difference of the copies, by the depth that each change would have with it."""
    d = min(max(difference, 0.0), 1.0)
    kinds = (("loss of one copy", 2 * d / (1 + d), -0.5), ("gain of one copy", 2 * d / (1 - d) if d < 1 / 3 else 1.0, 0.5),
             ("two of one copy, none of the other", d, 0.0))
    kind, cells, _step = min(kinds, key=lambda k: abs(level - math.log2(1 + k[1] * k[2])))
    return kind, cells


def rows_of(arms, regions, background, pieces, rules, one_copy=()):
    """one_copy: the chromosomes this sample has no two copies of; regions: {name: (chrom, start, end)}; background: [(chrom, start, end, log2)]; pieces: {region: rows}"""
    import numpy as np
    level, terms = {}, {}
    for chrom, start, end, value in background:
        level.setdefault(arm_of(arms, chrom, start, end), []).append(value)
    for name, (chrom, start, end) in regions.items():
        t = region_terms(pieces.get(name, []), rules["arm_set_min_molecules"])
        if t[3]:
            terms.setdefault(arm_of(arms, chrom, start, end), []).append((name, *t))
    out = []
    for chrom, own in arms.items():
        for _lo, _hi, arm in sorted(own):
            values, mine = level.get(arm, []), terms.get(arm, [])
            log2 = float(np.median(values)) if len(values) >= rules["arm_min_bins"] else None
            row = {"arm": arm, "background_bins": len(values), "log2": NONE if log2 is None else f"{log2:.3f}", "regions": len(mine),
                   "phase_sets": sum(t[4] for t in mine), "molecules": sum(t[5] for t in mine), "left_out": NONE, "difference_pct": NONE, "z": NONE,
                   "reading": "not read", "cells_pct": NONE}
            if len(mine) >= rules["arm_min_regions"] and chrom not in one_copy:
                top = max(mine, key=lambda t: (t[1], t[0]))
                rest = [t for t in mine if t is not top]
                excess, variance, square = (sum(t[i] for t in rest) for i in (1, 2, 3))
                difference, z = max(0.0, excess / square) ** 0.5, excess / variance ** 0.5
                row.update(left_out=top[0], difference_pct=f"{100 * difference:.1f}", z=f"{z:.1f}", reading="the copies alike")
                differ = z >= rules["arm_copies_z"]
                if log2 is None:
                    row["reading"] = f"the copies {'differ' if differ else 'alike'}, depth not assessed"
                elif differ:
                    row["reading"], cells = name_change(difference, log2)
                    row["cells_pct"] = round(100 * cells)
                elif abs(log2) >= rules["arm_min_log2"]:
                    row["reading"] = f"the copies alike, depth {'lower' if log2 < 0 else 'higher'}"
            out.append(row)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bins", required=True, type=Path)
    ap.add_argument("--cnvkit", required=True, type=Path, help="prefix of the files of bin/cnv_pool.py")
    ap.add_argument("--copies", required=True, type=Path, help="the table of bin/cnv_parents.py")
    ap.add_argument("--bands", required=True, type=Path, help="the bands of the chromosomes on the reference of the bins")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    rules = cnv_normals.read_rules(a.rules, RULES)
    key = {cnv_normals.KEY: cnv_normals.content_sha256(a.bins)}
    cnv_normals.same_bins({"the bins": key, "CNVkit": cnv_normals.read_table(f"{a.cnvkit}.pool.tsv")[0]})
    one_copy = cnv_pool.one_copy_of(f"{a.cnvkit}.pool.tsv")
    regions = cnv_verdict.regions_of(cnv_normals.read_table(a.bins, cnv_normals.BIN_COLUMNS)[2])
    cnr = cnv_verdict.read_cnr(f"{a.cnvkit}.cnr")
    rows = rows_of(read_arms(a.bands), {k: tuple(v) for k, v in regions.items()}, [(c, s, e, v) for c, s, e, g, v in cnr if g == "Antitarget"], cnv_verdict.read_pieces(a.copies), rules, one_copy)
    cnv_normals.write_table(a.out, key, COLUMNS, [[r[c] for c in COLUMNS] for r in rows])
    print(f"{len(rows)} arms; " + ", ".join(f"{n} {k}" for k, n in sorted({k: sum(r['reading'] == k for r in rows) for k in {r['reading'] for r in rows}}.items())))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
