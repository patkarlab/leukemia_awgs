#!/usr/bin/env python3
"""
measure_one_allele.py

How well bin/one_allele.py finds a stretch with one allele: stretches made by hand in the reads of a normal (docs/copy_number_normals/
WORK_3.md, point 3). In a stretch, and in a share of the cells, every read of one parent gets the bases of the other parent, so that the
depth stays and one allele is left. Then the same functions as in the pipeline look for it.

  tools/measure_one_allele.py --bam normal.bam --phase phase.npz --sites sites.npz --rules rules.tsv --out made.tsv

--phase   for every chromosome one number for each site: -1 where the normal is not heterozygous, else the parent (0 or 1) that has the second
          base. A read belongs to the parent that more of its bases speak for; a read without such a base stays as it is.
--keep    the share of the reads that is kept, to measure at a lower depth.

One line for each length, share of the cells and depth: how many were made, in how many at least half of the length was found, how many of
these are long enough to be written (min_length_mb), or would be if a marked gene lay in them (min_length_marked_mb), and how far the edges lie from the true ones. A stretch is made away from centromeres and the ends of the chromosome, and not where the normal has one
of its own. The phase and the reads of a healthy person stay on the server; the table holds no place.
"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
import one_allele                                              # noqa: E402
from copy_number_tables import Rules, write_table              # noqa: E402

COLUMNS = ["length_mb", "cells_pct", "reads_at_a_site", "made", "found", "written", "written_with_marked_gene", "edge_off_median_mb", "edge_off_largest_mb", "minor_share_median", "minor_share_true"]


def of_chromosome(job):
    chrom, sites, phase, reads, rules_path, lengths, cells, keeps, times, seed = job
    rules, rng, out = Rules(rules_path), np.random.default_rng(seed), []
    model, pos = one_allele.Model(rules), sites[chrom + ".pos"].astype(np.int64)
    length, number = int(sites[chrom + ".length"]), len(reads)
    who = np.repeat(np.arange(number), [len(at) for at, _ in reads])
    at, other = np.concatenate([x for x, _ in reads]), np.concatenate([x for _, x in reads])
    of = phase[at]
    vote = np.bincount(who, np.where(of < 0, 0, np.where((of == 1) == other, 1, -1)), number)
    parent = np.where(vote > 0, 1, np.where(vote < 0, 0, -1))

    def look(kept, changed):
        r, a = (np.bincount(at[kept & (changed == k)], minlength=len(pos)) for k in (False, True))
        return one_allele.found(model, chrom, sites, {chrom: (r, a)}, rules), (r, a)

    for keep in keeps:
        kept = (rng.random(number) < keep)[who]
        own, (r, a) = look(kept, other)
        full = np.bincount(pos // model.bin, minlength=length // model.bin + 1) >= rules.i("bin_read_sites")
        depth = float(np.median(r + a))
        for mb in lengths:
            size = round(mb * 1e6 / model.bin)
            free = [b for b in range(5, length // model.bin - size - 5)
                    if full[b:b + size].mean() > 0.95 and not any(x < b + size + 10 and y > b - 10 for x, y, _ in own)]
            for begin in rng.choice(free, min(times, len(free)), replace=False) if free else []:
                left, right = begin * model.bin + int(rng.integers(model.bin)), 0
                right = left + int(mb * 1e6)
                inside = (pos[at] >= left) & (pos[at] < right)
                for share in cells:
                    stays = int(rng.integers(2))
                    swap = inside & (of >= 0) & (parent[who] == 1 - stays) & (rng.random(number) < share)[who]
                    got, counts = look(kept, np.where(swap, of == stays, other))
                    hit = [(x * model.bin, y * model.bin, n * model.bin / 1e6) for x, y, n in got if x * model.bin < right and y * model.bin > left]
                    covered = sum(min(y, right) - max(x, left) for x, y, _ in hit) / (right - left)
                    seen = covered >= 0.5
                    x, y = (min(h[0] for h in hit), max(h[1] for h in hit)) if hit else (0, 0)
                    q = one_allele.measured(model, chrom, sites, {chrom: counts}, x // model.bin, y // model.bin, rules)[0] if seen else None
                    out.append((mb, share, keep, depth, seen, max(abs(x - left), abs(y - right)) / 1e6 if seen else None, q, max(h[2] for h in hit) if seen else 0.0))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--bam", "--phase", "--sites", "--rules", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--reference", help="the FASTA of a CRAM")
    ap.add_argument("--lengths", type=float, nargs="+", default=[1, 2, 3, 5, 10, 30])
    ap.add_argument("--cells", type=float, nargs="+", default=[1.0, 0.5, 0.3])
    ap.add_argument("--keep", type=float, nargs="+", default=[1.0])
    ap.add_argument("--times", type=int, default=3, help="stretches of each length on a chromosome")
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args(argv)
    rules, sites = Rules(a.rules), one_allele.read_sites(a.sites)
    phase = np.load(a.phase)
    chroms = [c for c in one_allele.chromosomes(sites) if c in phase.files]
    reads, jobs = {c: [] for c in chroms}, one_allele.pieces(a.bam, sites, rules, a.reference, each=True, chroms=chroms)
    with ProcessPoolExecutor(a.threads) as pool:
        for (chrom, first, _job), got in zip(jobs, pool.map(one_allele._scan, [j for _, _, j in jobs])):
            reads[chrom] += [(at + first, other) for at, other in got]
        made = [x for got in pool.map(of_chromosome, [(c, {k: sites[k] for k in sites if k.startswith(c + ".")}, phase[c], reads[c], a.rules, a.lengths, a.cells,
                                                       a.keep, a.times, n) for n, c in enumerate(chroms)]) for x in got]
    rows = []
    for keep in a.keep:
        depth = np.median([x[3] for x in made if x[2] == keep])
        for mb in a.lengths:
            for share in a.cells:
                mine = [x for x in made if x[:3] == (mb, share, keep)]
                hit = [x for x in mine if x[4]]
                off = [x[5] for x in hit]
                rows.append(dict(length_mb=f"{mb:g}", cells_pct=f"{100 * share:g}", reads_at_a_site=f"{depth:g}", made=len(mine), found=len(hit),
                                 written=sum(x[7] >= rules.f("min_length_mb") for x in hit), written_with_marked_gene=sum(x[7] >= rules.f("min_length_marked_mb") for x in hit),
                                 edge_off_median_mb=f"{np.median(off):.2f}" if off else "none found", edge_off_largest_mb=f"{max(off):.2f}" if off else "none found",
                                 minor_share_median=f"{np.median([x[6] for x in hit]):.3f}" if hit else "none found", minor_share_true=f"{(1 - share) / 2:.3f}"))
    write_table(a.out, COLUMNS, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
