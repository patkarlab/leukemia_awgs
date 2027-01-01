#!/usr/bin/env python3
"""
measure_cnv_changes.py

How many changes of copy number are found, by size and by share of cells: changes made by hand in the counts of a normal, read by the
steps of the pipeline (docs/copy_number_normals/WORK_1.md, point 11).

  genes   picks the genes: from the ones the panel marks for losses and for gains, spread over the share of G and C and over depth
  run     makes the changes and reads them
  arms    makes changes over whole chromosome arms, one after the other, and reads them with bin/cnv_arms.py

A change is made with the molecules themselves. In the interval of the change the molecules of one copy of the chromosome (bin/cnv_parents.py) are
picked with the chance of the share of cells; a molecule without a copy is given to one at random first, the same for its whole
length. Of a picked molecule a loss takes the part inside the interval; a gain adds that part once more, on the same molecule where it
spans the whole interval (a repeat in tandem lies on one molecule then) and as a molecule of its own else. From this follow the depth of
each bin, the molecules at each exon, the two copies, and the junction: its molecules are the picked ones that cross the first
edge with junction_flank_bp or more to each side. No read is aligned again.

Where a loss of one copy is in all cells no site inside it is heterozygous any more: a molecule that does not reach out by copy_reach_bp keeps
no copy, as it would in a sample.

Sizes: one exon and three exons from the middle of the gene, each with exon_flank_bp to both sides (half the way to the next exon at most);
the whole gene with gene_flank_bp; and the whole gene in both copies. In one made sample every gene has a change of the same kind, so
the changes together touch 20 regions of several hundred. Every change is read twice: with the junction, and as if no caller had seen it.

A change counts as found where the starting view has a row of its direction over half of its exon bases or more ("view"); "view_part" says
that such a row holds any of it.

Over an arm the molecules of one copy are left out (or doubled, or replaced by the other copy) in every region, and the depth of the arm
is set to what the change gives.

The list of the genes stays beside the panel. Dependencies: numpy, and what bin/cnv_pool.py and bin/cnv_exome_depth.py need.
"""
from __future__ import annotations

import argparse
import math
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))

import cnv_arms               # noqa: E402
import cnv_exome_depth        # noqa: E402
import cnv_normals            # noqa: E402
import cnv_parents            # noqa: E402
import cnv_pool               # noqa: E402
import cnv_verdict            # noqa: E402

SIZES = ("one exon", "three exons", "whole gene", "whole gene, both copies")
SHARES = (100, 50, 30)
EXON_FLANK, GENE_FLANK, JUNCTION_FLANK, COPY_REACH = 500, 5000, 500, 1500
GENE_COLUMNS = ["gene", "region", "marked", "exons", "gc", "depth"]


def pick_genes(bins, exons, counts, marked, n_loss, n_gain, seed):
    """[(gene, region, marked, exons, gc, depth)]: of each kind, spread over the ranks of G and C and, inside those, of depth."""
    import numpy as np
    pick = np.random.default_rng(seed)
    own, place = {}, {}
    for gene, number, chrom, start, end, region in exons:
        if chrom not in cnv_pool.SEX_CHROMOSOMES:
            own.setdefault(gene, []).append((int(start), int(end)))
            place[gene] = (region, chrom)
    by_region = {}
    for b, c in zip(bins, counts):
        if b[4] != "background":
            by_region.setdefault(b[3], []).append((int(b[1]), int(b[2]), float(b[6]), int(c[3])))
    facts = {}
    for gene, spans in own.items():
        if gene not in marked or len(spans) < 5:
            continue
        lo, hi = min(s for s, _ in spans), max(e for _, e in spans)
        inside = [r for r in by_region[place[gene][0]] if r[1] > lo and r[0] < hi]
        bases = sum(r[1] - r[0] for r in inside)
        facts[gene] = (len(spans), sum(r[2] * (r[1] - r[0]) for r in inside) / bases, sum(r[3] for r in inside) / bases)
    out, used = [], set()
    for kind, n in (("loss", n_loss), ("gain", n_gain)):
        mine = sorted((g for g in facts if marked[g] == kind), key=lambda g: facts[g][1])
        for part in np.array_split(np.array(mine), n // 2):                  # by G and C; of each part one of low and one of high depth
            ranked = sorted((str(g) for g in part), key=lambda g: facts[g][2])
            for half in (ranked[:len(ranked) // 2], ranked[len(ranked) // 2:]):
                free = [g for g in half if place[g][0] not in used]
                if free:
                    gene = str(pick.choice(free))
                    used.add(place[gene][0])
                    out.append((gene, place[gene][0], kind, facts[gene][0], f"{facts[gene][1]:.3f}", f"{facts[gene][2]:.1f}"))
    return out


def interval_of(spans, size):
    """(start, end) of a change of a size in a gene: spans of its exons, sorted by place."""
    spans = sorted(spans)
    if size.startswith("whole"):
        return spans[0][0] - GENE_FLANK, spans[-1][1] + GENE_FLANK
    n = 1 if size == "one exon" else 3
    first = len(spans) // 2 - n // 2
    last = first + n - 1
    left = min(EXON_FLANK, (spans[first][0] - spans[first - 1][1]) // 2) if first else EXON_FLANK
    right = min(EXON_FLANK, (spans[last + 1][0] - spans[last][1]) // 2) if last + 1 < len(spans) else EXON_FLANK
    return spans[first][0] - left, spans[last][1] + right


def make(pieces, start, end, direction, both, share, pick):
    """(the pieces after the change, molecules over the junction). pieces: [(start, end, molecule, phase set, copy)]"""
    given, picked, after = {}, {}, []
    spans = {}
    for a, b, m, phase_set, copy in pieces:
        spans.setdefault(m, []).append((a, b))
        if m not in given:
            given[m] = int(copy) if copy != cnv_parents.NONE else int(pick.integers(1, 3))
    crossing = 0
    for m, own in spans.items():
        if not any(b > start and a < end for a, b in own) or not (both or given[m] == 1):
            continue
        picked[m] = pick.random() * 100 < share
        if picked[m]:
            crossing += any(a <= start - JUNCTION_FLANK and b >= min(end, start + JUNCTION_FLANK) for a, b in own)
    lost_sites = direction == "loss" and share == 100 and not both
    for a, b, m, phase_set, copy in pieces:
        inside = b > start and a < end
        if not inside:
            after.append((a, b, m, phase_set, copy))
            continue
        if lost_sites and a > start - COPY_REACH and b < end + COPY_REACH:
            phase_set, copy = cnv_parents.NONE, cnv_parents.NONE
        if not picked.get(m):
            after.append((a, b, m, phase_set, copy))
        elif direction == "loss":
            after += [(x, y, m, phase_set, copy) for x, y in ((a, min(b, start)), (max(a, end), b)) if y > x]
        else:
            after.append((a, b, m, phase_set, copy))
            whole = a <= start and b >= end
            after.append((max(a, start), min(b, end), m if whole else f"{m}+", phase_set, copy))
    return after, crossing


def covered(pieces, bins):
    """For each bin (start, end): the bases of the pieces inside, and the molecules over half of it."""
    import numpy as np
    a = np.array([p[0] for p in pieces])
    b = np.array([p[1] for p in pieces])
    names = [p[2] for p in pieces]
    out = []
    for start, end in bins:
        n = np.minimum(b, end) - np.maximum(a, start)
        hit = np.flatnonzero(n > 0)
        molecules = {}
        for i in hit:
            molecules[names[i]] = molecules.get(names[i], 0) + int(n[i])
        out.append((int(n[hit].sum()), sum(1 for v in molecules.values() if 2 * v >= end - start)))
    return out


def changed_counts(bins, counts, region, before, after, start, end):
    """The rows of the counts of a region after the change: the share of the bases that stays or comes is that of the pieces."""
    rows = [i for i, b in enumerate(bins) if b[3] == region and b[4] != "background" and int(b[2]) > start and int(b[1]) < end]
    spans = [(int(bins[i][1]), int(bins[i][2])) for i in rows]
    out = {}
    for i, (was, m_was), (now, m_now) in zip(rows, covered(before, spans), covered(after, spans)):
        c = list(counts[i])
        c[3] = str(round(int(c[3]) * now / was)) if was else c[3]
        if c[5] != ".":
            c[5] = str(max(0, int(c[5]) + m_now - m_was))
        out[i] = c
    return out


ARM_SHARES = (50, 30, 20, 10, 5)
ARM_CHANGES = {"loss of one copy": (0, -0.5), "gain of one copy": (2, 0.5), "two of one copy, none of the other": (0, 0.0)}


def change_arm(rows, change, share, pick):
    """The rows of a region where copy 1 of each phase set is changed in a share of the cells."""
    fate, out = {}, []
    for a, b, m, phase_set, copy in rows:
        if m not in fate:
            fate[m] = pick.random() * 100 < share
        neutral = change.startswith("two")
        if fate[m] and copy == "1" and ARM_CHANGES[change][0] == 0:
            continue
        out.append((a, b, m, phase_set, copy))
        if fate[m] and (copy == "1" and change.startswith("gain") or copy == "2" and neutral):
            out.append((a, b, f"{m}+", phase_set, copy))
    return out


def measure_arms(bins, cnr, pieces, bands, rules, seed):
    import numpy as np
    arms = cnv_arms.read_arms(bands)
    regions = {k: tuple(v) for k, v in cnv_verdict.regions_of(bins).items()}
    background = [(c, s, e, v) for c, s, e, g, v in cnr if g == "Antitarget"]
    before = {r["arm"]: r["reading"] for r in cnv_arms.rows_of(arms, regions, background, pieces, rules)}
    out = []
    for change, (_n, step) in ARM_CHANGES.items():
        for share in ARM_SHARES:
            pick = np.random.default_rng([seed, share])
            after = {name: change_arm(rows, change, share, pick) for name, rows in pieces.items()}
            level = [(c, s, e, v + math.log2(1 + step * share / 100)) for c, s, e, v in background]
            for r in cnv_arms.rows_of(arms, regions, level, after, rules):
                if "not" not in before[r["arm"]]:
                    out.append((r["arm"], change, share, r["regions"], r["log2"], r["difference_pct"], r["z"], r["reading"], r["cells_pct"], "yes" if r["reading"] == change else "no"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    g = sub.add_parser("genes")
    g.add_argument("--marked", required=True, type=Path, help="table with the columns gene and highlight (loss or gain)")
    g.add_argument("--losses", type=int, default=12)
    g.add_argument("--gains", type=int, default=8)
    r = sub.add_parser("run")
    r.add_argument("--genes", required=True, type=Path)
    r.add_argument("--copies", required=True, type=Path)
    r.add_argument("--junctions", required=True, type=Path)
    r.add_argument("--normals", required=True, type=Path)
    r.add_argument("--sex", required=True)
    r.add_argument("--pool", required=True, type=Path, help="prefix of bin/cnv_pool.py of the same normal against the others")
    r.add_argument("--limits", required=True, type=Path)
    r.add_argument("--lesion-targets", type=Path, help="as in bin/cnv_verdict.py")
    r.add_argument("--gene-groups", type=Path)
    r.add_argument("--rscript", default="Rscript", help="the R with ExomeDepth")
    r.add_argument("--jobs", type=int, default=4)
    r.add_argument("--threads", type=int, default=8)
    m = sub.add_parser("arms")
    m.add_argument("--copies", required=True, type=Path)
    m.add_argument("--cnvkit", required=True, type=Path, help="prefix of the files of bin/cnv_pool.py")
    m.add_argument("--bands", required=True, type=Path)
    m.add_argument("--bins", required=True, type=Path)
    m.add_argument("--rules", type=Path, default=REPO / "assets/cnv_normal_rules.tsv")
    m.add_argument("--seed", type=int, default=1)
    m.add_argument("--out", required=True, type=Path)
    for p in (g, r):
        p.add_argument("--bins", required=True, type=Path)
        p.add_argument("--exons", required=True, type=Path)
        p.add_argument("--counts", required=True, type=Path)
        p.add_argument("--rules", type=Path, default=REPO / "assets/cnv_normal_rules.tsv")
        p.add_argument("--seed", type=int, default=1)
        p.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    import numpy as np
    bins = cnv_normals.read_table(a.bins, cnv_normals.BIN_COLUMNS)[2]
    if a.what == "arms":
        rows = measure_arms(bins, cnv_verdict.read_cnr(f"{a.cnvkit}.cnr"), cnv_verdict.read_pieces(a.copies), a.bands, cnv_normals.read_rules(a.rules, cnv_arms.RULES), a.seed)
        cnv_normals.write_table(a.out, {cnv_normals.KEY: cnv_normals.content_sha256(a.bins), "seed": a.seed},
                                ["arm", "change", "cells_pct", "regions", "log2", "difference_pct", "z", "reading", "cells_read_pct", "named"], rows)
        print(f"{len(rows)} rows")
        return 0
    exons = cnv_normals.read_table(a.exons, cnv_normals.EXON_COLUMNS)[2]
    head, columns, counts = cnv_normals.read_table(a.counts)
    if a.what == "genes":
        _h, c, rows = cnv_normals.read_table(a.marked, ["gene", "highlight"])
        marked = {r[c.index("gene")]: r[c.index("highlight")] for r in rows if r[c.index("highlight")] in ("loss", "gain")}
        got = pick_genes(bins, exons, counts, marked, a.losses, a.gains, a.seed)
        cnv_normals.write_table(a.out, {}, GENE_COLUMNS, got)
        print(f"{len(got)} genes; G and C {min(g[4] for g in got)} to {max(g[4] for g in got)}; depth {min(float(g[5]) for g in got)} to {max(float(g[5]) for g in got)}")
        return 0
    rules = cnv_normals.read_rules(a.rules, (*cnv_verdict.RULES, *cnv_pool.RULES, *cnv_exome_depth.RULES))
    limits, marks = cnv_verdict.read_limits(a.limits), cnv_verdict.read_marks(a.lesion_targets, a.gene_groups)
    with_exome = str(rules["exome_depth_votes"]) == "yes"
    pieces = cnv_verdict.read_pieces(a.copies)
    own_junctions = cnv_verdict.read_junctions(a.junctions)
    normals = [(s, cnv_normals.read_table(p)[2]) for _n, s, p in cnv_pool.normals_of(a.normals, a.counts, rules, a.sex)]
    pool_facts = dict(zip(*(lambda t: (t[1], t[2][0]))(cnv_normals.read_table(f"{a.pool}.pool.tsv"))))
    facts = {"key": head[cnv_normals.KEY], "x_y": pool_facts["x_y"]}
    genes = cnv_normals.read_table(a.genes, GENE_COLUMNS)[2]
    spans = {}
    for gene, _n, _c, start, end, region in exons:
        spans.setdefault((gene, region), []).append((int(start), int(end)))
    work = tempfile.TemporaryDirectory(dir=a.out.resolve().parent)
    jobs = [(d, size, share) for d in ("loss", "gain") for size in SIZES for share in SHARES]

    def one(job):
        direction, size, share = job
        pick = np.random.default_rng([a.seed, jobs.index(job)])
        folder = Path(work.name) / str(jobs.index(job))
        folder.mkdir()
        rows, new_pieces, junctions, made = [list(c) for c in counts], dict(pieces), list(own_junctions), []
        for gene, region, marked, *_ in genes:
            start, end = interval_of(spans[(gene, region)], size)
            after, crossing = make(pieces[region], start, end, direction, size.endswith("both copies"), share, pick)
            for i, c in changed_counts(bins, counts, region, pieces[region], after, start, end).items():
                rows[i] = c
            new_pieces[region] = after
            chrom = next(b[0] for b in bins if b[3] == region)
            junctions.append((f"made_{gene}", chrom, start, end, direction, crossing))
            made.append((gene, region, marked, start, end, crossing))
        table = folder / "counts.tsv.gz"
        cnv_normals.write_table(table, head, columns, rows)
        log = folder / "log"
        log.write_text("")
        cnv_pool.read_sample("made", a.bins, table, f"{a.pool}.pool.cnn", facts, rules, a.threads, folder / "s", log, folder)
        calls, fit = [], None
        if with_exome:
            given, _unread = cnv_exome_depth.rows_for(bins, rows, normals, a.sex, rules)
            calls, fit = cnv_exome_depth.call(given, rules, folder / "s", folder, a.rscript)
        exome = [(c[3], int(c[1]), int(c[2]), c[5], float(c[6]), float(c[9])) for c in calls]
        cnr = cnv_verdict.read_cnr(folder / "s.cnr")
        segments = [(c, s, e, v) for c, s, e, _g, v in cnv_verdict.read_cnr(folder / "s.cns")]
        out = []
        for seen, use in (("with the junction", junctions), ("without the junction", own_junctions)):
            sample = cnv_verdict.Sample(bins, exons, cnr, segments, exome, fit, new_pieces, use, rules, limits, cnv_pool.one_copy_of(f"{a.pool}.pool.tsv"), marks)
            table_rows = sample.rows()
            for gene, region, marked, start, end, crossing in made:
                exact = sample.row(region, start, end, "made")
                near = [x for x in table_rows if x["region"] == region and x["direction"] == direction and x["tier"] not in cnv_verdict.PLAIN
                        and 2 * sum(cnv_verdict.overlap(s, e, x["start"], x["end"]) for s, e in spans[(gene, region)] if s < end and e > start)
                        >= sum(cnv_verdict.overlap(s, e, start, end) for s, e in spans[(gene, region)] if s < end and e > start)]
                best = min(near, key=lambda x: (x["view"] != "yes", ("1", "2", "review", "3").index(x["tier"]))) if near else None
                part = any(x["region"] == region and x["direction"] == direction and x["view"] == "yes" and
                           any(cnv_verdict.overlap(max(s, start), min(e, end), x["start"], x["end"]) for s, e in spans[(gene, region)] if s < end and e > start) for x in table_rows)
                right = exact["direction"] == direction
                out.append((gene, marked, direction, size, share, seen, end - start, crossing, best["tier"] if best else "none", best["view"] if best else "no", "yes" if part else "no",
                            best["exons"] if best else ".", exact["exons"], exact["log2"], exact["z"], exact["depth_vote"] if right else "no", exact["exome_depth_vote"] if right else "no",
                            exact["copies_vote"], exact["copies_z"], exact["copies_share_pct"], exact["junction_vote"], exact["tier"] if right else "none", sum(x["view"] == "yes" for x in table_rows)))
        for f in folder.glob("*"):
            if f.is_file():
                f.unlink()
        return out

    with ThreadPoolExecutor(a.jobs) as ex:
        rows = [r for part in ex.map(one, jobs) for r in part]
    work.cleanup()
    cnv_normals.write_table(a.out, {cnv_normals.KEY: head[cnv_normals.KEY], "seed": a.seed},
                            ["gene", "marked", "direction", "size", "cells_pct", "read", "length_bp", "molecules_over", "tier", "view", "view_part", "exons_found", "exons_made", "log2", "z", "cnvkit", "exome_depth",
                             "copies", "copies_z", "copies_share_pct", "junction", "tier_if_proposed", "rows_in_view"], rows)
    print(f"{len(rows)} rows")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
