#!/usr/bin/env python3
"""
derive_cnv_limits.py

The limits of the copy number readings from the normals of a panel, each read against the others (bin/cnv_pool.py,
bin/cnv_exome_depth.py). bin/cnv_verdict.py reads the table this writes. It is made again when a normal comes in.

  spread_base, spread_length_bp   the spread of the depth of an interval by its length: base / root(1 + length / length_bp), fitted on
                                  intervals laid over the regions at random
  bin_step_spread                 the usual step from one bin to the next: the quality check of a sample
  target_shift                    the level of the target bins against the background, which CNVkit centres apart
  z_DIRECTION|CLASS               depth votes from this z on. The pieces that CNVkit (and ExomeDepth where it votes) proposes in the normals, and every whole
                                  gene, are read as in a sample; the limit is set so that depth_false_per_normal of them stand beyond it in
                                  one normal, for each class of size and each direction. A piece with a junction at both edges is left out:
                                  a person can have a real deletion there
  bayes_factor                    ExomeDepth votes from here on, set in the same way over all its calls (0 where it was not read: the limit then says nothing,
                                  and the rule exome_depth_votes has to stay no)

A limit from three normals rests on the third highest of a few hundred values: it is provisional.

Dependencies: numpy.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cnv_normals
import cnv_pool
import cnv_verdict

__version__ = "0.1.0"
RULES = ("depth_false_per_normal", "z_floor")
LENGTHS = (500, 1000, 2000, 5000, 10000, 20000, 40000, 80000, 160000)


def shape(samples, seed=1):
    """(base, length, step, shift) from the bins of the samples: [Sample]"""
    import numpy as np
    pick = np.random.default_rng(seed)
    spreads, steps, shifts = {n: [] for n in LENGTHS}, [], []
    for s in samples:
        steps.append(s.own_spread)
        rows = [r for name, r in sorted(s.target.items()) if s.region[name][0] not in ("chrX", "chrY") and len(r) > 5]
        shifts.append(float(np.median(np.concatenate([r[:, 2] for r in rows]))))
        for length in LENGTHS:
            values = []
            for r in rows:
                if r[-1, 1] - r[0, 0] < 1.2 * length:
                    continue
                for start in pick.integers(int(r[0, 0]), int(r[-1, 1]) - length, 4):
                    n = np.clip(np.minimum(r[:, 1], start + length) - np.maximum(r[:, 0], start), 0, None)
                    if n.sum() >= 0.6 * length:
                        values.append(float(np.log2(max(1e-3, (n * 2.0 ** np.clip(r[:, 2], -10, 10)).sum() / n.sum()))))
            low, high = np.percentile(values, [16, 84])
            spreads[length].append((high - low) / 2)
    seen = [float(np.mean(spreads[n])) for n in LENGTHS]
    # the two numbers of the curve by a search over the length; the base follows by least squares of the ratio
    best = None
    for scale in np.geomspace(1000, 100000, 200):
        form = np.array([1 / (1 + n / scale) ** 0.5 for n in LENGTHS])
        base = float(np.mean(np.array(seen) / form))
        miss = float(((np.array(seen) / (base * form) - 1) ** 2).sum())
        if best is None or miss < best[0]:
            best = (miss, base, float(scale))
    return best[1], best[2], float(np.mean(steps)), float(np.mean(shifts)), seen


def beyond(values, per_sample, samples, floor):
    """The limit that per_sample values of one sample stand beyond, on average."""
    values = sorted((v for v in values), reverse=True)
    n = int(per_sample * samples)
    return max(floor, values[n] if len(values) > n else floor)


def limits_of(samples, rules):
    base, length, step, shift, seen = shape(samples)
    limits = {"spread_base": base, "spread_length_bp": length, "bin_step_spread": step, "target_shift": shift, "bayes_factor": 0.0,
              **{f"z_{d}|{c}": 0.0 for d in ("loss", "gain") for c in cnv_verdict.CLASSES}}
    found = {(d, c): [] for d in ("loss", "gain") for c in cnv_verdict.CLASSES}
    factors = []
    for s in samples:
        s.limits = limits
        for name, start, end in {x[:3] for x in s.candidates() if "junction" != x[3]}:
            if any(s.junction(name, start, end, d) for d in ("loss", "gain")):
                continue
            _g, _w, n, whole = s.named(name, start, end)
            d = s.depth(name, start, end)
            if n and d:
                found[("loss" if d[2] < 0 else "gain", cnv_verdict.size_class(n, whole))].append(abs(d[2]))
        factors += [x[4] for x in s.exome if not any(s.junction(x[0], x[1], x[2], d) for d in ("loss", "gain"))]
    per = rules["depth_false_per_normal"]
    for (d, c), values in found.items():
        limits[f"z_{d}|{c}"] = beyond(values, per, len(samples), rules["z_floor"])
    limits["bayes_factor"] = beyond(factors, per, len(samples), 0.0)
    return limits, {k: len(v) for k, v in found.items()}, dict(zip(LENGTHS, seen))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bins", required=True, type=Path)
    ap.add_argument("--exons", required=True, type=Path)
    ap.add_argument("--normal", required=True, action="append", nargs=3, metavar=("CNVKIT", "EXOME_DEPTH", "JUNCTIONS"),
                    help="of one normal read against the others: the prefix of its files of cnv_pool.py and of cnv_exome_depth.py (none: not read), and its structural table")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    rules = cnv_normals.read_rules(a.rules, (*cnv_verdict.RULES, *RULES))
    bins, exons = cnv_normals.read_table(a.bins)[2], cnv_normals.read_table(a.exons)[2]
    key, blank, samples = cnv_normals.content_sha256(a.bins), {"spread_base": 1.0, "spread_length_bp": 1.0, "bin_step_spread": 1.0, "target_shift": 0.0}, []
    for kit, exome, junctions in a.normal:
        cnv_normals.same_bins({"the bins": {cnv_normals.KEY: key}, kit: cnv_normals.read_table(f"{kit}.pool.tsv")[0],
                               **({} if exome == "none" else {exome: cnv_normals.read_table(f"{exome}.exome_depth.tsv")[0]})})
        calls, fit = ([], None) if exome == "none" else cnv_verdict.read_exome(exome)
        samples.append(cnv_verdict.Sample(bins, exons, cnv_verdict.read_cnr(f"{kit}.cnr"), [(c, s, e, v) for c, s, e, _g, v in cnv_verdict.read_cnr(f"{kit}.cns")],
                                          calls, fit, None, cnv_verdict.read_junctions(junctions), rules, blank, cnv_pool.one_copy_of(f"{kit}.pool.tsv")))
    limits, counts, seen = limits_of(samples, rules)
    cnv_normals.write_table(a.out, {cnv_normals.KEY: key, "normals": len(samples), "depth_false_per_normal": rules["depth_false_per_normal"]}, ["limit", "value", "from"],
                            [(k, f"{v:.6g}", counts.get(tuple(k[2:].split("|")), NONE_FROM) if k.startswith("z_") else NONE_FROM) for k, v in limits.items()])
    print(f"{len(samples)} normals; spread {limits['spread_base']:.3f} / root(1 + length / {limits['spread_length_bp']:.0f}); "
          + "; ".join(f"{k} {limits[k]:.2f}" for k in limits if k.startswith("z_")) + f"; bayes factor {limits['bayes_factor']:.1f}")
    return 0


NONE_FROM = "."

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
