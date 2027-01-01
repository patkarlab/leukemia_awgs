#!/usr/bin/env python3
"""
cnv_verdict.py

One verdict for each gene and each piece of a gene, from three readings of the reads against the normals of the panel and from the
junctions. The scheme is that of the targeted pipeline (nf-core-tspipe, bin/cnv_consensus_multi.py): each reading votes, a reading that
fails its own quality check abstains, and the tier follows from the votes.

What is read
------------
A row is an interval of a region of the panel: every gene whole (first to last exon), and every piece that a source proposes: a segment of
CNVkit, a call of ExomeDepth, or a deletion or duplication among the junctions of the sample. A proposed piece has to hold an exon.
Every reading then reads the same interval, whoever proposed it.

The votes
---------
  depth     one vote for all readings of depth against the same normals (ExomeDepth only where exome_depth_votes is yes):
              CNVkit      the mean of the bins of the interval, against the level around it, over the spread that an interval of this length
                          has in the normals (z). The spread falls with the length as spread_base / root(1 + length / spread_length_bp):
                          bins closer than a read share their molecules, and a CNVkit weight does not know it
              ExomeDepth  a call of the same direction that covers half of the exons of the interval or more
            Each has its limit from the normals (cnv_limits.tsv), for one exon, two or three, more, and a whole gene.
  copies    the molecules of the two copies of the chromosome in the interval (cnv_parents.balance). One vote for either direction where
            one copy has clearly more. Where depth says a loss or a gain and the two copies are alike with enough molecules to have seen
            it, one copy alone cannot have changed: beside depth that is strong, or a junction, this reads as "both copies" and is no vote;
            beside depth that is only just over its limit it is a vote AGAINST. It abstains where less than copies_min_share_pct of the
            bases are given to a copy.
  junction  a deletion (or duplication) of the sample with an end near each edge of the interval. The reads themselves join the two edges.

The tier
--------
  1       two votes or more that do not rest on each other, and none against
  2       one vote that is strong by itself: depth at strong_factor times its limit, or a junction with junction_strong_molecules
  3       one vote
  review  a vote, and one against it
  none    no vote
  not assessed   the depth was not read (X and Y without enough normals of the sex, a place without bins) and nothing else voted

The starting view (column view) holds tier 1 and 2 of every gene (cnv_view_tiers), and tier 3 of a gene the panel's own tables mark for such a
change (cnv_view_marked_tiers; column marked): a loss of a deletion target, a gain of a gene marked for gain. Such a row is called weak.
A loss with almost no depth left says so in no_reads.

With the segments of the step that reads the sample against the other samples of its run (bin/gene_cnv_describe.py) it writes of each whether the
starting view has a change of the same direction over half of it or more: the report then shows the segments that only that step sees apart.

Every gene stands in the table whole. Of the pieces about one interval the best stands for all; where that is a piece of a gene, the
row of the whole gene names it under "stands_in" and is not in the starting view a second time.

Changed against the targeted pipeline, because the reads are long and the depth low: ExomeDepth is no independent witness (it reads the same
molecules as CNVkit); its gate on the correlation with the normals is replaced by the overdispersion (all exons have about the same depth
here, so the correlation is low in a perfect sample); allele fractions are read by whole molecules on phased variants and not
site by site; and the junction votes, which short reads of a panel cannot give.

Nothing is filtered: every row that has a vote is written, with every reading, and which rows a reader sees first is a rule (cnv_view_tiers).

Dependencies: numpy.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import cnv_normals
import cnv_parents
import cnv_pool

__version__ = "0.2.0"
RULES = ("depth_min_log2", "copies_min_share_pct", "copies_min_molecules", "copies_z", "copies_against_z", "junction_edge_bp", "junction_min_molecules",
         "junction_strong_molecules", "strong_factor", "around_bp", "around_min_bins", "same_interval_pct", "spread_max_factor", "overdispersion_max", "cnv_view_tiers",
         "candidate_min_log2", "junction_max_regions_bp", "cnv_view_marked_tiers", "exome_depth_votes", "no_reads_max_depth_share", "said_change", "said_weak", "said_none", "said_unread",
         "said_weak_row", "said_no_reads", "said_no_reads_one_copy")
PLAIN = ("none", "copies only", "not assessed")          # tiers without a vote that proposes a change
CLASSES = ("1 exon", "2 to 3 exons", "4 exons or more", "whole gene")
COLUMNS = ["region", "genes", "exons", "part", "chrom", "start", "end", "direction", "tier", "marked", "view", "weak", "votes", "against", "copies_read", "copies_expected", "no_reads", "proposed_by",
           "log2", "log2_around", "z", "depth_vote", "exome_depth_bf", "exome_depth_ratio", "exome_depth_vote",
           "larger_copy_pct", "copies_z", "copies_share_pct", "molecules", "copies_vote", "junction_id", "junction_molecules", "junction_vote", "stands_in"]
NONE = "."
WORDS = {"GAIN": "gain", "LOSS": "loss", "HOMOZYGOUS_LOSS": "loss"}         # the calls of bin/gene_cnv_describe.py
REGION_COLUMNS, SEGMENT_COLUMNS = ["region", "normals_verdict", "normals_view"], ["region", "start", "end", "normals_view"]


def size_class(exons, whole):
    return CLASSES[3] if whole else CLASSES[0] if exons <= 1 else CLASSES[1] if exons <= 3 else CLASSES[2]


def spread(limits, length):
    return limits["spread_base"] / (1 + length / limits["spread_length_bp"]) ** 0.5


def overlap(a, b, c, d):
    return max(0, min(b, d) - max(a, c))


def regions_of(bins):
    """{region: [chrom, start, end]} from its bins"""
    out = {}
    for chrom, start, end, name, kind, *_ in bins:
        if kind != "background":
            r = out.setdefault(name, [chrom, int(start), int(end)])
            r[1], r[2] = min(r[1], int(start)), max(r[2], int(end))
    return out


class Sample:
    """The readings of one sample over the bins of a panel."""

    def __init__(self, bins, exons, cnr, segments, exome, exome_fit, pieces, junctions, rules, limits, one_copy=(), marked=None):
        import numpy as np
        self.np, self.rules, self.limits = np, rules, limits
        self.one_copy = set(one_copy)                    # the chromosomes this sample has one copy of, or none
        self.marked = marked or {}                       # {gene: the directions the panel marks it for}
        self.exome_votes = str(rules["exome_depth_votes"]) == "yes"
        self.region = regions_of(bins)
        self.exons = {}
        for gene, number, chrom, start, end, name in exons:
            self.exons.setdefault(name, []).append((int(start), int(end), gene, int(number)))
        self.genes = {}
        for name, rows in self.exons.items():
            for start, end, gene, _n in rows:
                g = self.genes.setdefault(name, {}).setdefault(gene, [start, end, 0])
                g[0], g[1], g[2] = min(g[0], start), max(g[1], end), g[2] + 1
        self.target, self.around = {}, {}
        for r in cnr:
            place = self.around.setdefault(r[0], []) if r[3] == "Antitarget" else self.target.setdefault(r[3], [])
            place.append((r[1], r[2], r[4]))
        self.target = {k: np.array(v, dtype=float) for k, v in self.target.items()}
        self.around = {k: np.array(v, dtype=float) for k, v in self.around.items()}
        self.segments, self.exome, self.pieces, self.junctions = segments, exome or [], pieces, junctions
        # the quality check of each reading
        gaps = [np.diff(v[:, 2]) for v in self.target.values() if len(v) > 5]
        self.own_spread = float(np.median(np.abs(np.concatenate(gaps)))) if gaps else float("inf")
        self.fit = {"depth": self.own_spread <= rules["spread_max_factor"] * limits["bin_step_spread"],
                    "exome": exome_fit is not None and float(exome_fit["phi"]) <= rules["overdispersion_max"],
                    "copies": pieces is not None, "junction": junctions is not None}

    # ---- the readings of one interval
    def depth(self, name, start, end):
        """(log2 of the interval against the normals, of the level around the region, z)"""
        np = self.np
        rows = self.target.get(name)
        if rows is None or not len(rows):
            return None
        n = np.clip(np.minimum(rows[:, 1], end) - np.maximum(rows[:, 0], start), 0, None)
        if n.sum() < 0.5 * (end - start) and n.sum() < 2000:
            return None
        level = float(np.log2(max(1e-3, (n * 2.0 ** np.clip(rows[:, 2], -10, 10)).sum() / n.sum())))
        chrom, lo, hi = self.region[name]
        back = self.around.get(chrom)
        near = back[(back[:, 1] > lo - self.rules["around_bp"]) & (back[:, 0] < hi + self.rules["around_bp"])] if back is not None else []
        around = float(np.median(near[:, 2])) if len(near) >= self.rules["around_min_bins"] else 0.0
        # where the normals have one copy there are half the reads, and the spread is wider by the root of two
        wide = spread(self.limits, end - start) * (2 ** 0.5 if chrom in self.one_copy else 1)
        return level, around, (level - around - self.limits["target_shift"]) / wide

    def exome_call(self, name, start, end, direction):
        """The call that covers half of the exon bases of the interval: (bayes factor, ratio)"""
        inside = [(s, e) for s, e, _g, _n in self.exons.get(name, []) if overlap(s, e, start, end)]
        total = sum(e - s for s, e in inside)
        best = None
        for region, s, e, kind, bf, ratio in self.exome:
            if region == name and kind == direction and total and sum(overlap(a, b, s, e) for a, b in inside) * 2 >= total:
                if best is None or bf > best[0]:
                    best = (bf, ratio)
        return best

    def copies(self, name, start, end):
        if self.pieces is None or self.region[name][0] in self.one_copy:
            return None
        return cnv_parents.balance(self.pieces.get(name, []), start, end)

    def junction(self, name, start, end, direction):
        """The junction with an end near each edge: near is junction_edge_bp, or less for a short interval"""
        chrom = self.region[name][0]
        reach = self.rules["junction_edge_bp"]
        found = None
        for jid, jchrom, a, b, kind, molecules in self.junctions or []:
            if jchrom != chrom or kind != direction:
                continue
            near = min(reach, max(500, (b - a) // 2))
            if abs(a - start) <= near and abs(b - end) <= near and (found is None or molecules > found[1]):
                found = (jid, molecules)
        return found

    # ---- the intervals
    def named(self, name, start, end):
        """(genes, exons as text, number of exons, the whole of a gene) of an interval: the exons it holds by half or more"""
        held = {}
        for s, e, gene, number in self.exons.get(name, []):
            if overlap(s, e, start, end) * 2 >= e - s:
                held.setdefault(gene, []).append(number)
        words, whole = [], False
        for gene, numbers in held.items():
            numbers.sort()
            every = len(numbers) == self.genes[name][gene][2]
            whole = whole or every
            words.append("all" if every else str(numbers[0]) if numbers[0] == numbers[-1] else f"{numbers[0]}-{numbers[-1]}")
        return ";".join(held) or NONE, ";".join(words) or NONE, sum(len(n) for n in held.values()), whole

    def candidates(self):
        """[(region, start, end, who proposed it)]"""
        out = []
        for name, genes in self.genes.items():
            out += [(name, s, e, "gene") for s, e, _n in genes.values()]
        for chrom, start, end, level in self.segments:
            for name, (rchrom, lo, hi) in self.region.items():
                if rchrom == chrom and overlap(start, end, lo, hi) and not (start <= lo and end >= hi) and abs(level) >= self.rules["candidate_min_log2"]:
                    out.append((name, max(lo, start), min(hi, end), "CNVkit"))
        if self.exome_votes:
            out += [(name, s, e, "ExomeDepth") for name, s, e, _k, _b, _r in self.exome]
        for _jid, chrom, a, b, _kind, molecules in self.junctions or []:
            if molecules >= self.rules["junction_min_molecules"] and b - a <= self.rules["junction_max_regions_bp"]:
                for name, (rchrom, lo, hi) in self.region.items():
                    if rchrom == chrom and overlap(a, b, lo, hi):
                        out.append((name, max(lo, a), min(hi, b), "junction"))
        return out

    # ---- the votes
    def row(self, name, start, end, source):
        r, lim = self.rules, self.limits
        genes, words, n_exons, whole = self.named(name, start, end)
        if not n_exons:
            return None
        part = size_class(n_exons, whole)
        d = self.depth(name, start, end)
        net = (d[0] - d[1] - lim["target_shift"]) if d else 0.0
        junctions = {k: self.junction(name, start, end, k) for k in ("loss", "gain")}
        calls = {k: self.exome_call(name, start, end, k) for k in ("loss", "gain")}
        joined = [k for k in junctions if junctions[k] and junctions[k][1] >= r["junction_min_molecules"]]
        direction = joined[0] if len(joined) == 1 else ("loss" if net < 0 else "gain")
        votes, against, strong = [], [], False
        z = d[2] if d else None
        depth_vote = "not read"
        if d:
            limit = lim[f"z_{direction}|{part}"]
            hit = (z <= -limit if direction == "loss" else z >= limit) and abs(net) >= r["depth_min_log2"]
            depth_vote = ("yes" if hit else "no") if self.fit["depth"] else "abstains"
            strong = strong or depth_vote == "yes" and abs(z) >= r["strong_factor"] * limit
        call = calls[direction]
        exome_vote = "off" if not self.exome_votes else "abstains" if not self.fit["exome"] else "not read" if not d else "yes" if call and call[0] >= lim["bayes_factor"] else "no"
        if "yes" in (depth_vote, exome_vote):
            votes.append("depth")
        # the two copies
        c = self.copies(name, start, end)
        copies_vote, larger, cz, share, molecules = "abstains", NONE, NONE, NONE, NONE
        if c:
            big, small, cz_, share_, molecules = c
            share = round(100 * share_)
            if cz_ is not None:
                larger, cz = round(100 * big / (big + small)), round(cz_, 1)
                if share_ * 100 >= r["copies_min_share_pct"] and molecules >= r["copies_min_molecules"]:
                    seen = (big - small) / (big + small)
                    ratio = 2.0 ** net
                    # one copy lost in a share f of the cells: depth 1 - f/2, and the copies differ by f / (2 - f); gained: 1 + f/2 and f / (2 + f)
                    f = min(1.0, 2 * abs(1 - ratio))
                    wanted = f / (2 - f) if direction == "loss" else f / (2 + f)
                    # the spread of the difference: z was the difference over it
                    one = seen / cz_ if cz_ else 1 / max(1, molecules) ** 0.5
                    if cz_ >= r["copies_z"]:
                        copies_vote = "yes"
                    elif votes and (wanted - seen) / one >= r["copies_against_z"]:
                        copies_vote = "against"
                    else:
                        copies_vote = "no"
        if copies_vote == "yes":
            votes.append("copies")
        j = junctions[direction]
        junction_vote = "abstains" if not self.fit["junction"] else "yes" if j and j[1] >= r["junction_min_molecules"] else "no"
        if junction_vote == "yes":
            votes.append("junction")
            strong = strong or j[1] >= r["junction_strong_molecules"]
        if copies_vote == "against" and (strong or junction_vote == "yes"):
            copies_vote = "both copies"
        if copies_vote == "against":
            against.append("copies")
        # one copy with more molecules says nothing of a loss or a gain by itself: neutral loss of heterozygosity looks the same
        alone = votes == ["copies"]
        tier = ("not assessed" if not votes and not d else "none" if not votes else "review" if against else "1" if len(votes) > 1 else "copies only" if alone else "2" if strong else "3")
        marks = {m for g in genes.split(";") for m in self.marked.get(g, ())}
        weak = direction in marks and tier in str(r["cnv_view_marked_tiers"]).split("|")
        single = self.region[name][0] in self.one_copy
        bare = direction == "loss" and votes and d and 2.0 ** net < r["no_reads_max_depth_share"]
        fmt = lambda v, n=2: NONE if v is None else f"{v:.{n}f}"                                            # noqa: E731
        return dict(zip(COLUMNS, [name, genes, words, part, self.region[name][0], start, end, direction, tier, "+".join(sorted(marks)) or "none",
                                  "yes" if weak or tier in str(r["cnv_view_tiers"]).split("|") else "no", "yes" if weak else "no", "+".join(votes) or "none", "+".join(against) or "none",
                                  fmt((1 if single else 2) * 2.0 ** (net + d[1])) if d else NONE, 1 if single else 2,
                                  (r["said_no_reads_one_copy"] if single else r["said_no_reads"]) if bare else "none", source,
                                  fmt(d[0]) if d else NONE, fmt(d[1]) if d else NONE, fmt(z, 1), depth_vote,
                                  fmt(call[0], 1) if call else NONE, fmt(call[1]) if call else NONE, exome_vote,
                                  larger, cz, share, molecules, copies_vote, j[0] if j else NONE, j[1] if j else NONE, junction_vote, NONE]))

    def rows(self):
        """Every gene whole, and of the pieces with a vote the best of those that are about the same interval."""
        got = {}
        for name, start, end, source in self.candidates():
            row = self.row(name, start, end, source)
            if row is None:
                continue
            key = (name, start, end)
            if key in got:
                if source not in got[key]["proposed_by"]:
                    got[key]["proposed_by"] += "+" + source
            else:
                got[key] = row
        order = {"1": 0, "2": 1, "review": 2, "3": 3, "copies only": 4, "none": 5, "not assessed": 6}
        rows = sorted(got.values(), key=lambda x: (order[x["tier"]], "junction" not in x["proposed_by"], -abs(float(x["z"])) if x["z"] != NONE else 0.0, x["start"]))
        kept, by_region = [], {}
        for x in rows:
            gene = "gene" in x["proposed_by"]
            if x["tier"] in PLAIN:
                if gene:
                    x["direction"] = NONE
                    kept.append(x)
                continue
            mine = by_region.setdefault((x["region"], x["direction"]), [])
            twin = next((k for k in mine if overlap(k["start"], k["end"], x["start"], x["end"]) * 100 >= self.rules["same_interval_pct"] * min(k["end"] - k["start"], x["end"] - x["start"])), None)
            if twin is None:
                mine.append(x)
                kept.append(x)
                continue
            twin["proposed_by"] = "+".join(dict.fromkeys((twin["proposed_by"] + "+" + x["proposed_by"]).split("+")))
            if gene:
                x["view"], x["stands_in"] = "no", f"{twin['genes']} {twin['exons']}"
                kept.append(x)
        place = {f"chr{c}": i for i, c in enumerate([*range(1, 23), "X", "Y"])}
        return sorted(kept, key=lambda x: (place.get(x["chrom"], 99), x["start"], x["end"]))


def said_of_regions(rows, regions, rules):
    """[(region, what is said beside it, whether the starting view has a row of it)]: the verdict in one line for each region of the panel."""
    own = {}
    for x in rows:
        own.setdefault(x["region"], []).append(x)

    def what(x):
        exons = "the whole gene" if x["exons"].split(";")[0] == "all" else f"exon{'s' if '-' in x['exons'] else ''} {x['exons']}"
        weak = rules["said_weak_row"] if x["weak"] == "yes" else ""
        return f"{x['direction']} of {x['genes'].replace(';', ', ')}, {exons.replace(';', ', ')} ({weak}{x['votes'].replace('+', ', ')})"
    out = []
    for name in regions:
        mine = own.get(name, [])
        first = [x for x in mine if x["view"] == "yes"]
        weak = [x for x in mine if x["tier"] not in PLAIN and x["stands_in"] == NONE]
        read = any(x["tier"] != "not assessed" for x in mine)
        out.append((name, rules["said_change"].format(what="; ".join(map(what, first))) if first else rules["said_weak"].format(what="; ".join(map(what, weak))) if weak
                    else rules["said_none"] if read else rules["said_unread"], "yes" if first else "no"))
    return out


def seen_of_segments(rows, segments):
    """[(region, start, end, yes or no)]: whether the starting view has a change of the direction of a segment over half of it or more."""
    own = {}
    for x in rows:
        if x["view"] == "yes":
            own.setdefault((x["region"], x["direction"]), []).append((x["start"], x["end"]))
    out = []
    for region, start, end, call in segments:
        covered, at = 0, start
        for a, b in sorted(own.get((region, WORDS.get(call)), [])):
            covered += max(0, min(b, end) - max(a, at))
            at = max(at, min(b, end))
        out.append((region, start, end, "yes" if covered * 2 >= end - start and covered else "no"))
    return out


# ------------------------------------------------------------------- the files

def read_marks(targets, groups):
    """{gene: {loss, gain}}: the deletion targets of the panel, and the genes its report marks for a gain."""
    out = {}
    for path, column, value, direction in ((targets, "mode", "deletion", "loss"), (groups, "highlight", "gain", "gain")):
        if path is None:
            continue
        with open(path, encoding="utf-8") as fh:
            rows = csv.DictReader((x for x in fh if not x.startswith("#")), delimiter="\t")
            if not {"gene", column} <= set(rows.fieldnames or []):
                raise cnv_normals.CnvError(f"{Path(path).name}: no column gene and {column}")
            for r in rows:
                if value in r[column].split("|"):
                    out.setdefault(r["gene"], set()).add(direction)
    return out


def read_segments(path):
    with open(path, encoding="utf-8") as fh:
        return [(r["region"], int(r["start"]), int(r["end"]), r["call"]) for r in csv.DictReader((x for x in fh if not x.startswith("#")), delimiter="\t")]


def read_limits(path):
    """The limits from the normals; without a file nothing can be judged."""
    _h, _c, rows = cnv_normals.read_table(path, ["limit", "value"])
    return {r[0]: float(r[1]) for r in rows}


def read_cnr(path):
    with open(path) as fh:
        head = fh.readline().rstrip("\n").split("\t")
        at = [head.index(c) for c in ("chromosome", "start", "end", "gene", "log2")]
        out = []
        for line in fh:
            f = line.rstrip("\n").split("\t")
            out.append((f[at[0]], int(f[at[1]]), int(f[at[2]]), f[at[3]], float(f[at[4]])))
    return out


def read_exome(prefix):
    _h, _c, calls = cnv_normals.read_table(f"{prefix}.exome_depth.tsv")
    _h, columns, fit = cnv_normals.read_table(f"{prefix}.exome_depth.fit.tsv")
    return [(c[3], int(c[1]), int(c[2]), c[5], float(c[6]), float(c[9])) for c in calls], dict(zip(columns, fit[0]))


def read_pieces(path):
    out = {}
    for name, _chrom, start, end, molecule, phase_set, copy in cnv_normals.read_table(path, cnv_parents.COLUMNS)[2]:
        out.setdefault(name, []).append((int(start), int(end), molecule, phase_set, copy))
    return out


def read_junctions(path):
    """[(id, chrom, start, end, loss or gain, molecules)] of the deletions and duplications of the structural table."""
    out = []
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader((x for x in fh if not x.startswith("#")), delimiter="\t"):
            kind = {"DEL": "loss", "DUP": "gain"}.get(r["sv_type"])
            if kind and r["chrom_a"] == r["chrom_b"] and str(r["support_molecules"]).isdigit():
                a, b = sorted((int(r["pos_a"]), int(r["pos_b"])))
                out.append((r.get("junction_id") or r["sv_id"], r["chrom_a"], a, b, kind, int(r["support_molecules"])))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bins", required=True, type=Path)
    ap.add_argument("--exons", required=True, type=Path)
    ap.add_argument("--cnvkit", required=True, type=Path, help="prefix of the files of bin/cnv_pool.py")
    ap.add_argument("--exome-depth", type=Path, help="prefix of the files of bin/cnv_exome_depth.py; without them it is not read")
    ap.add_argument("--copies", type=Path, help="the table of bin/cnv_parents.py; without it this reading abstains")
    ap.add_argument("--junctions", type=Path, help="the structural table of the sample; without it this reading abstains")
    ap.add_argument("--lesion-targets", type=Path, help="the deletion targets of the panel (columns gene, mode): a weak loss of one is in the starting view")
    ap.add_argument("--gene-groups", type=Path, help="the genes of the panel with the change the report marks (columns gene, highlight): the same for a weak gain")
    ap.add_argument("--segments", type=Path, help="the segments of the sample against the other samples of its run")
    ap.add_argument("--limits", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--out-regions", type=Path, help="one line for each region of the panel")
    ap.add_argument("--out-segments", type=Path, help="of each segment whether the starting view has such a change there (with --segments)")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    if bool(a.segments) != bool(a.out_segments):
        ap.error("--segments and --out-segments go together")
    rules = cnv_normals.read_rules(a.rules, RULES)
    key = {cnv_normals.KEY: cnv_normals.content_sha256(a.bins)}
    heads = {"the bins": key}
    for name, path in (("the exons", a.exons), ("CNVkit", f"{a.cnvkit}.pool.tsv"), ("the limits", a.limits), *([("ExomeDepth", f"{a.exome_depth}.exome_depth.tsv")] if a.exome_depth else [])):
        heads[name] = cnv_normals.read_table(path)[0]
    cnv_normals.same_bins(heads)
    one_copy = cnv_pool.one_copy_of(f"{a.cnvkit}.pool.tsv")
    exome, fit = read_exome(a.exome_depth) if a.exome_depth else ([], None)
    segments = [(c, s, e, v) for c, s, e, _g, v in read_cnr(f"{a.cnvkit}.cns")]
    sample = Sample(cnv_normals.read_table(a.bins)[2], cnv_normals.read_table(a.exons)[2], read_cnr(f"{a.cnvkit}.cnr"), segments, exome, fit,
                    read_pieces(a.copies) if a.copies else None, read_junctions(a.junctions) if a.junctions else None, rules, read_limits(a.limits), one_copy,
                    read_marks(a.lesion_targets, a.gene_groups))
    rows = sample.rows()
    cnv_normals.write_table(a.out, {**key, **{f"reading_{k}": "off" if k == "exome" and not sample.exome_votes else "read" if v else "abstains" for k, v in sample.fit.items()}}, COLUMNS, [[x[c] for c in COLUMNS] for x in rows])
    if a.out_regions:
        cnv_normals.write_table(a.out_regions, key, REGION_COLUMNS, said_of_regions(rows, sample.region, rules))
    if a.out_segments:
        cnv_normals.write_table(a.out_segments, key, SEGMENT_COLUMNS, seen_of_segments(rows, read_segments(a.segments)))
    tiers = {}
    for x in rows:
        tiers[x["tier"]] = tiers.get(x["tier"], 0) + 1
    print(f"{len(rows)} rows; tiers " + ", ".join(f"{k}: {v}" for k, v in sorted(tiers.items())))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
