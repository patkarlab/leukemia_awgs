#!/usr/bin/env python3
"""
one_allele.py

Stretches of the genome in which a sample shows one allele only (docs/copy_number_normals/WORK_3.md on
design/report-layout). Nothing is filled in from other people: at every common single-base site the reads of the sample
itself are asked whether both bases are seen.

  one_allele.py count    the reads with either base at each site, from the GRCh38 alignment
  one_allele.py read     the stretches of one sample, with copies, genes, variants and words
  one_allele.py normals  the same stretches of the normals, as the table that `read` takes with --normals

How a stretch is found. The chromosome is cut into bins of 100,000 bases. For each bin the reads are weighed under levels of the
minor share (the share of the reads from the copy of which there is less): a half where the two copies are alike, less
where one is lost or replaced, and none at all where no second allele is there. A bin with few heterozygous sites
is no surprise, for some stretches of the two copies are alike in everybody: how often that happens is weighed with the shares
measured in the normals (rule share_weights). One path runs through the bins of a chromosome, and every change of level costs
the same amount. No depth enters this path.

What a stretch is. Depth and minor share together tell three things apart, without the share of tumour cells: with one
copy lost the other copy keeps its amount of one; with one copy replaced by the other the sum stays two; with one copy gained the
minor copy keeps its amount of one. The nearest of the three is taken. A gain is not written: both alleles are there.

Acquired or inherited is not decided. The table says what the reads hold: the share of tumour cells, whether the rest of
the second allele is there that the normal cells would leave, and how many normals have a stretch there. Where stretches without such a rest,
and with both copies there, lie on several chromosomes (rule several_chromosomes), their rows say what that speaks for.

Every number is a row of --rules. No gene is named here: the genes, and which of them are marked, come from tables of
the panel.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import Rules, die, number, read_bed, read_table, write_table  # noqa: E402

__version__ = "0.2.0"
COLUMNS = ["stretch", "chrom", "start", "end", "length_mb", "length_read_mb", "kind", "copies", "named_as", "depth_log2", "minor_share", "minor_share_interval",
           "cells", "cells_interval", "tumour_cells_of_sample", "sites", "both_seen_pct", "both_usual_pct", "marked_genes", "genes_n", "genes", "variants",
           "marked_with_variant", "second_allele", "normals_with_stretch", "statement", "several"]
NORMAL_COLUMNS = ["normal", "chrom", "start", "end", "length_read_mb", "minor_share", "counts_sha256"]
NOT_ASSESSED, NONE = "not assessed", "none"
LOSS, REPLACED, GAIN = "loss", "replaced", "gain"


# ------------------------------------------------------------------ the sites and the counts

def read_sites(path):
    with np.load(path) as held:
        return {k: held[k] for k in held.files}


def chromosomes(sites):
    return [k[:-4] for k in sites if k.endswith(".pos")]


def bases_of(read, pos, ref, alt, min_baseq, flank):
    """(number of the site, whether the read has the other base there) for the sites at which the read has one of the two bases. A base next
    to the start of an insertion or a deletion is not counted: the alignment is free to place the bases there."""
    nothing = np.zeros(0, dtype=np.int64), np.zeros(0, dtype=bool)
    i, j = np.searchsorted(pos, (read.reference_start, read.reference_end))
    if i == j or read.query_sequence is None or read.query_qualities is None:
        return nothing
    cigar = np.array(read.cigartuples, dtype=np.int64)
    op, n = cigar[:, 0], cigar[:, 1]
    block = (op == 0) | (op == 7) | (op == 8)
    on_ref = read.reference_start + np.concatenate(([0], np.cumsum(n * (block | (op == 2) | (op == 3)))[:-1]))
    on_read = np.concatenate(([0], np.cumsum(n * (block | (op == 1) | (op == 4)))[:-1]))
    first, last, begin = on_ref[block], on_ref[block] + n[block], on_read[block]
    if not len(first):
        return nothing
    p = pos[i:j]
    k = np.searchsorted(first, p, side="right") - 1
    ok = (k >= 0) & (p < last[np.maximum(k, 0)])
    gaps = on_ref[(op == 1) | (op == 2)]
    if flank and len(gaps):
        t = np.searchsorted(gaps, p)
        ok &= ~((np.abs(p - gaps[np.maximum(t - 1, 0)]) <= flank) | (np.abs(gaps[np.minimum(t, len(gaps) - 1)] - p) <= flank))
    at = np.flatnonzero(ok)
    if not len(at):
        return nothing
    q = begin[k[at]] + p[at] - first[k[at]]
    good = np.asarray(read.query_qualities, dtype=np.uint8)[q] >= min_baseq
    at, q = at[good] + i, q[good]
    base = np.frombuffer(read.query_sequence.encode(), dtype=np.uint8)[q]
    other = base == alt[at]
    known = other | (base == ref[at])
    return at[known], other[known]


def _scan(job):
    """What the reads of one piece of a chromosome hold: the two counts of each site, or, with `each`, every base by read."""
    import pysam
    path, fasta, name, a, b, pos, ref, alt, flags, min_mapq, min_baseq, flank, each = job
    counts, by_read = np.zeros((2, len(pos)), dtype=np.int32), []
    if len(pos):
        with pysam.AlignmentFile(path, reference_filename=fasta) as bam:
            for read in bam.fetch(name, a, b):
                if read.flag & flags or read.mapping_quality < min_mapq or not read.cigartuples:
                    continue
                at, other = bases_of(read, pos, ref, alt, min_baseq, flank)
                if each:
                    by_read += [(at, other)] if len(at) else []
                else:
                    counts[0, at[~other]] += 1
                    counts[1, at[other]] += 1
    return by_read if each else counts


def pieces(path, sites, rules, fasta=None, each=False, chroms=None):
    """[(chromosome, number of its first site, job of _scan)] over the whole alignment."""
    import pysam
    with pysam.AlignmentFile(str(path), reference_filename=fasta) as bam:
        if not bam.check_index():
            die(f"{path}: the alignment has no index")
        names = set(bam.references)
    piece, jobs = rules.i("count_piece_bp"), []
    for chrom in chroms or chromosomes(sites):
        name = chrom if chrom in names else chrom[3:]
        if name not in names:
            die(f"{path}: the alignment has no contig {chrom}")
        pos, length = sites[chrom + ".pos"].astype(np.int64), int(sites[chrom + ".length"])
        for a in range(0, length, piece):
            i, j = np.searchsorted(pos, (a, a + piece))
            jobs.append((chrom, i, (str(path), fasta, name, a, min(length, a + piece), pos[i:j], sites[chrom + ".ref"][i:j], sites[chrom + ".alt"][i:j],
                                 rules.i("count_exclude_flags"), rules.i("min_mapq"), rules.i("min_base_quality"), rules.i("indel_flank_bp"), each)))
    return jobs


def count(path, sites, rules, threads, fasta=None):
    """{chromosome: (reads with the base of GRCh38, reads with the other base)}"""
    jobs, out = pieces(path, sites, rules, fasta), {}
    with ProcessPoolExecutor(max_workers=max(1, min(threads, len(jobs), os.cpu_count() or 1))) as pool:
        for (chrom, _first, _job), got in zip(jobs, pool.map(_scan, [job for _, _, job in jobs])):
            out.setdefault(chrom, []).append(got)
    return {c: tuple(np.minimum(np.concatenate([x[i] for x in v]), 65535).astype(np.uint16) for i in (0, 1)) for c, v in out.items()}


def sha_of(counts):
    """One checksum of the counts themselves, whatever file they lie in."""
    got = hashlib.sha256()
    for chrom in sorted(counts):
        for one in counts[chrom]:
            got.update(chrom.encode() + one.astype("<u2").tobytes())
    return got.hexdigest()


def read_counts(path, sites):
    with np.load(path) as held:
        out = {k[:-2]: (held[k], held[k[:-2] + ".a"]) for k in held.files if k.endswith(".r")}
    for chrom, (r, _a) in out.items():
        if chrom + ".pos" not in sites or len(r) != len(sites[chrom + ".pos"]):
            die(f"{path}: the counts of {chrom} do not belong to these sites")
    return out


# ------------------------------------------------------------------ the model

class Model:
    """The chance of the reads at a site, by level of the minor share and by how many of the sites are heterozygous."""

    def __init__(self, rules):
        from scipy.stats import betabinom, binom
        self.levels = [0.5] + [x for x in rules.floats("minor_share_levels") if x != 0.5]
        self.shares, self.weights = np.array(rules.floats("het_shares")), np.array(rules.floats("share_weights"))
        if len(self.shares) != len(self.weights):
            die(f"{rules.path}: het_shares and share_weights are not of one length")
        self.weights = self.weights / self.weights.sum()
        self.bin, self.cap, self.top = rules.i("bin_bp"), rules.f("bin_evidence_max"), rules.i("site_depth_max")
        self.switch, self.few, self.low = rules.f("change_cost"), rules.i("bin_min_sites"), rules.i("site_min_reads")
        self.empty = rules.i("shares_of_no_second_allele")
        error, noisy, rate, self.spread = (rules.f(k) for k in ("error_rate", "noisy_sites", "noisy_rate", "allele_spread"))
        self.wrong = np.zeros((self.top + 1, self.top + 1))           # [reads, reads of the base that is not there]
        for d in range(1, self.top + 1):
            n = np.arange(d + 1)
            self.wrong[d, :d + 1] = (1 - noisy) * binom.pmf(n, d, error) + noisy * binom.pmf(n, d, rate)
        self.error, self._pmf, self._het = error, betabinom.pmf, {}

    def het(self, q):
        """[reads, reads of one base] at a heterozygous site, either base the rarer one. The rarer one is never below the errors."""
        if q not in self._het:
            p, table = max(q, self.error), np.zeros((self.top + 1, self.top + 1))
            for d in range(1, self.top + 1):
                n = np.arange(d + 1)
                table[d, :d + 1] = 0.5 * (self._pmf(n, d, p * self.spread, (1 - p) * self.spread) + self._pmf(n, d, (1 - p) * self.spread, p * self.spread))
            self._het[q] = table
        return self._het[q]

    def bins(self, pos, freq, length, r, a, levels, shares):
        """(log chance [bin, level, share], sites of each bin) of the sites with enough reads."""
        d = r.astype(np.int64) + a
        other = np.where(d > self.top, np.rint(a * self.top / np.maximum(d, 1)), a).astype(np.int64)
        d, ok, n = np.minimum(d, self.top), d >= self.low, length // self.bin + 1
        d, other, f, at = d[ok], other[ok], np.clip(freq[ok] / 200, 0.02, 0.98), pos[ok] // self.bin
        h, only_ref, only_alt = 2 * f * (1 - f), self.wrong[d, other], self.wrong[d, d - other]
        out, tables = np.zeros((n, len(levels), len(shares))), [self.het(q)[d, other] for q in levels]
        for j, s in enumerate(shares):
            both = np.minimum(s * h, 0.97)
            one, two = np.maximum((1 - f) ** 2 + (h - both) / 2, 0.002), np.maximum(f ** 2 + (h - both) / 2, 0.002)
            rest = (1 - both) * (one * only_ref + two * only_alt) / (one + two)
            for i, table in enumerate(tables):
                out[:, i, j] = np.bincount(at, np.log(rest + both * table + 1e-300), n)
        return out, np.bincount(at, minlength=n)

    def states(self, chance, sites):
        """Log chance of each bin under each state: the levels, then no second allele at all. What one bin can say is limited,
        so that no single place makes a stretch; a bin with few sites says nothing."""
        from scipy.special import logsumexp
        out = logsumexp(chance + np.log(self.weights), axis=2)
        rare = self.weights[:self.empty] / self.weights[:self.empty].sum()
        out = np.column_stack([out, logsumexp(chance[:, 0, :self.empty] + np.log(rare), axis=1)])
        out = np.maximum(out, out.max(axis=1, keepdims=True) - self.cap)
        out[sites < self.few] = 0
        return out

    def path(self, chance):
        """The best way through the states of a chromosome; it begins in the state of two equal copies at no cost."""
        n, k = chance.shape
        score, back = chance[0].copy(), np.zeros((n, k), dtype=int)
        score[1:] -= self.switch
        for t in range(1, n):
            best = int(score.argmax())
            stay = score >= score[best] - self.switch
            back[t] = np.where(stay, np.arange(k), best)
            score = np.where(stay, score, score[best] - self.switch) + chance[t]
        way = [int(score.argmax())]
        for t in range(n - 1, 0, -1):
            way.append(int(back[t][way[-1]]))
        return np.array(way[::-1])


# ------------------------------------------------------------------ the stretches

def found(model, chrom, sites, counts, rules):
    """[(first bin, last bin + 1, bins read)] of one chromosome: neighbours of nearly the same level are one."""
    pos, freq, length = sites[chrom + ".pos"].astype(np.int64), sites[chrom + ".af200"], int(sites[chrom + ".length"])
    chance, n = model.bins(pos, freq, length, *counts[chrom], model.levels, model.shares)
    way, near, runs, i = model.path(model.states(chance, n)), rules.f("one_stretch_within"), [], 0
    level = np.array(model.levels + [0.0])[way]
    while i < len(way):
        j = i
        while j < len(way) and way[j] == way[i]:
            j += 1
        if way[i]:
            if runs and runs[-1][1] == i and abs(runs[-1][2] - level[i]) <= near:
                runs[-1][1], runs[-1][2] = j, level[i]
            else:
                runs.append([i, j, level[i]])
        i = j
    enough, out = n >= rules.i("bin_read_sites"), []
    for a, b, _q in runs:
        while a < b and n[a] < model.few:          # the ends lie on bins that say something
            a += 1
        while b > a and n[b - 1] < model.few:
            b -= 1
        if b > a:
            out.append((a, b, int(enough[a:b].sum())))
    return out


def measured(model, chrom, sites, counts, a, b, rules):
    """The minor share of a stretch with its interval (bins drawn again with replacement: the reads of one bin share their
    sites and do not speak alone), at the usual share of heterozygous sites."""
    pos, freq = sites[chrom + ".pos"].astype(np.int64), sites[chrom + ".af200"]
    i, j = np.searchsorted(pos, (a * model.bin, b * model.bin))
    grid = [0.0, 0.005, 0.01, 0.015, 0.02, 0.03] + [round(0.04 + 0.01 * k, 2) for k in range(47)]
    chance, n = model.bins(pos[i:j] - a * model.bin, freq[i:j], (b - a) * model.bin - 1, counts[chrom][0][i:j], counts[chrom][1][i:j], grid, [rules.f("usual_het_share")])
    chance, n = chance[:, :, 0], n[:b - a]
    rng = np.random.default_rng(1)
    drawn = np.array([chance[rng.integers(0, len(chance), len(chance))].sum(axis=0).argmax() for _ in range(rules.i("interval_draws"))])
    grid = np.array(grid)
    low, high = np.quantile(grid[drawn], (0.025, 0.975))
    return float(grid[chance.sum(axis=0).argmax()]), float(low), max(float(high), float(grid[1])), int(n.sum())


def both_seen(r, a, rules):
    """(sites with enough reads, those at which each base has enough of them)"""
    ok, least = r.astype(int) + a >= rules.i("seen_min_reads"), rules.i("seen_min_each")
    return int(ok.sum()), int((ok & (r >= least) & (a >= least)).sum())


def kind_of(q, copies, rules):
    """LOSS, REPLACED or GAIN: which of the three leaves the depth nearest to what is measured at this minor share."""
    expected = {LOSS: 1 / (1 - q), REPLACED: 2.0, GAIN: 1 / max(q, 1e-3)}
    return min(expected, key=lambda k: abs(np.log2(max(copies, 0.05) / expected[k])))


def cells_of(kind, q):
    return 1 - 2 * q if kind == REPLACED else (1 - 2 * q) / (1 - q)


def rest_if_acquired(kind, tumour):
    """The minor share the normal cells leave, were every tumour cell to have the change."""
    return (1 - tumour) / 2 if kind == REPLACED else (1 - tumour) / (2 - tumour)


def pct(x):
    return f"{100 * x:.0f}"


def rest_missing(kind, high, tumour, rules):
    return tumour is not None and high < rest_if_acquired(kind, tumour) * rules.f("rest_missing_below")


def say_several(rows, without_rest, rules):
    """The same words in every stretch without loss and without a rest of the second allele, where they lie on several chromosomes."""
    chroms = list(dict.fromkeys(r["chrom"] for r, missing in zip(rows, without_rest) if missing))
    words = rules.s("words_several").format(chroms=", ".join(chroms)) if len(chroms) >= rules.i("several_chromosomes") else NONE
    for r, missing in zip(rows, without_rest):
        r["several"] = words if missing else NONE


def second_allele(kind, q, low, high, tumour, rules):
    """(what is seen of the second allele, whether that says more than the sentence of `cannot_tell`)"""
    if tumour is None:
        return rules.s("words_rest_no_tumour_share").format(seen=pct(q)), False
    left = rest_if_acquired(kind, tumour)
    if rest_missing(kind, high, tumour, rules):
        return rules.s("words_rest_missing").format(left=pct(left), high=f"{100 * high:.1f}".rstrip("0").rstrip(".")), True
    if left < rules.f("rest_readable_from"):
        return rules.s("words_rest_too_small").format(left=f"{100 * left:.1f}", seen=pct(q)), False
    if low <= left + rules.f("rest_alike_within") and high >= left - rules.f("rest_alike_within"):
        return rules.s("words_rest_as_expected").format(left=pct(left), seen=pct(q)), True
    return rules.s("words_rest_more").format(left=pct(left), seen=pct(q)) if q > left else rules.s("words_rest_less").format(left=pct(left), seen=pct(q)), q > left


def read_genes(path):
    """{gene: (chrom, start, end)} of a BED with one line for each entry; an entry can name several genes."""
    out = {}
    for row in read_bed(path):
        out.setdefault(row[3] if len(row) > 3 else f"{row[0]}:{row[1]}-{row[2]}", (row[0], int(row[1]), int(row[2])))
    return out


def genes_in(genes, chrom, start, end):
    return sorted((g for g, (c, a, b) in genes.items() if c == chrom and a < end and b > start), key=lambda g: genes[g][1])


def clinical(path, rules):
    """The rows of the clinical table that count: those the rule variant_rows_left_out does not name."""
    left = [one.split("=", 1) for one in rules.s("variant_rows_left_out").split("|")]
    return [r for r in read_table(path) if not any(r.get(c.strip(), "") == v.strip() for c, v in left)]


def said_variant(row):
    change = next((row[c] for c in ("VV_HGVSp", "VV_HGVSc") if row.get(c, "") not in ("", ".", "not stated", "not applicable", NONE)), f"{row['Ref']}>{row['Alt']}")
    return f"{row['Gene']} {change.split(':')[-1]}, {row['VAF_pct']} %"


def named(karyotype, chrom, start, end, share):
    """The name the chosen hypothesis has for the change that covers the stretch."""
    for a in (karyotype or {}).get("abnormalities") or []:
        if a["chrom"] == chrom and min(end, int(a["end"])) - max(start, int(a["start"])) >= share * (end - start):
            return a["label"]
    return NONE


def depth_of(rows, chrom, start, end):
    v = [float(r["log2_ratio"]) for r in rows if r["chrom"] == chrom and start <= int(r["start"]) < end and r["used"] == "yes" and number(r["log2_ratio"]) is not None]
    return float(np.median(v)) if v else None


def stretches(args, rules):
    sites = read_sites(args.sites)
    counts, model = read_counts(args.counts, sites), Model(rules)
    genes = read_genes(args.genes)
    marked = {r["symbol"] for r in read_table(args.marked_genes)} if args.marked_genes else None
    places = dict(genes)
    if args.marked_genes:
        places.update({r["symbol"]: (r["hg38_chrom"], int(r["hg38_gene_start"]), int(r["hg38_gene_end"])) for r in read_table(args.marked_genes)})
    chosen = (read_table(args.selected) or [{}])[0]
    tumour, ploidy = number(chosen.get("purity")), number(chosen.get("ploidy"))
    karyotype, fine = json.loads(args.karyotype.read_text()), read_table(args.fine_bins)
    women = int(json.loads(args.bins_record.read_text()).get("x_normal_copies") or 0) == 2
    variants = clinical(args.variants, rules) if args.variants else None
    own = sha_of(counts)
    normals = None if not args.normals else [r for r in read_table(args.normals) if r["counts_sha256"] != own]
    chroms = [c for c in chromosomes(sites) if c != rules.s("x_chromosome") or women]
    usual_n, usual_both = map(sum, zip(*(both_seen(*counts[c], rules) for c in chroms if c != rules.s("x_chromosome"))))
    rows, without_rest, left = [], [], {"short": 0, GAIN: 0, "no depth": 0}
    for chrom in chroms:
        pos = sites[chrom + ".pos"]
        for a, b, bins in found(model, chrom, sites, counts, rules):
            start, end, read_mb = a * model.bin, min(b * model.bin, int(sites[chrom + ".length"])), bins * model.bin / 1e6
            inside = genes_in(places, chrom, start, end)
            stars = [g for g in inside if marked and g in marked]
            if read_mb < rules.f("min_length_mb") and not (stars and read_mb >= rules.f("min_length_marked_mb")):
                left["short"] += 1
                continue
            log2 = depth_of(fine, chrom, start, end)
            if log2 is None:
                left["no depth"] += 1
                continue
            q, low, high, n = measured(model, chrom, sites, counts, a, b, rules)
            base = 2.0 if tumour is None or ploidy is None else tumour * ploidy + 2 * (1 - tumour)
            amount = base * 2 ** log2
            kind = kind_of(q, amount, rules)
            if kind == GAIN:
                left[GAIN] += 1
                continue
            share = cells_of(kind, q)
            copies = 1 if kind == LOSS else max(2, round(amount if tumour is None else (amount - 2 * (1 - tumour)) / tumour)) if share > rules.f("copies_counted_from") else 2
            hits = [] if variants is None else [v for v in variants if v["Chr"] == chrom and start < int(v["Start"]) <= end]
            with_star = [v for v in hits if v["Gene"] in stars]
            i, j = np.searchsorted(pos, (start, end))
            seen = both_seen(counts[chrom][0][i:j], counts[chrom][1][i:j], rules)
            words, settled = second_allele(kind, q, low, high, tumour, rules)
            if normals is None:
                shared = NOT_ASSESSED
            else:
                people = {r["normal"] for r in normals}
                there = {r["normal"] for r in normals if r["chrom"] == chrom and r["start"] != "."
                         and min(end, int(r["end"])) - max(start, int(r["start"])) >= rules.f("normals_share") * (end - start)}
                shared = f"{len(there)} of {len(people)}"
            many = kind == REPLACED and copies > 2
            without_rest.append(kind == REPLACED and rest_missing(kind, high, tumour, rules))
            rows.append(dict(
                stretch=f"{chrom}:{start / 1e6:.1f}-{end / 1e6:.1f} Mb", chrom=chrom, start=start, end=end, length_mb=f"{(end - start) / 1e6:.1f}", length_read_mb=f"{read_mb:.1f}",
                kind=rules.s("words_kind_" + kind), copies=copies, named_as=named(karyotype, chrom, start, end, rules.f("named_share")), depth_log2=f"{log2:.3f}",
                minor_share=f"{q:.3f}", minor_share_interval=f"{low:.3f} to {high:.3f}", cells=NOT_ASSESSED if many else f"{share:.2f}",
                cells_interval=NOT_ASSESSED if many else f"{cells_of(kind, high):.2f} to {cells_of(kind, low):.2f}",
                tumour_cells_of_sample=NOT_ASSESSED if tumour is None else chosen["purity"], sites=n,
                both_seen_pct=f"{100 * seen[1] / max(seen[0], 1):.1f}", both_usual_pct=f"{100 * usual_both / max(usual_n, 1):.1f}",
                marked_genes=NOT_ASSESSED if marked is None else ", ".join(stars) or NONE, genes_n=len(inside), genes=", ".join(inside) or NONE,
                variants=NOT_ASSESSED if variants is None else "; ".join(said_variant(v) for v in hits) or NONE,
                marked_with_variant=NOT_ASSESSED if variants is None or marked is None else "yes" if with_star else "no",
                second_allele=words, normals_with_stretch=shared,
                statement=NONE if settled else rules.s("words_cannot_tell")))
    say_several(rows, without_rest, rules)
    readable = sum(int((np.bincount(sites[c + ".pos"][counts[c][0].astype(int) + counts[c][1] >= model.low] // model.bin) >= rules.i("bin_read_sites")).sum()) for c in chroms)
    record = {"version": __version__, "stretches": len(rows), "left_out": left, "read_mb": round(readable * model.bin / 1e6, 1), "both_usual_pct": round(100 * usual_both / max(usual_n, 1), 2),
              "median_reads_of_a_site": float(np.median(np.concatenate([counts[c][0].astype(int) + counts[c][1] for c in chroms]))), "x_read": bool(women),
              "counts_sha256": own, "rules_used": sorted(rules.used)}
    return rows, record


def normals_table(args, rules):
    sites, model, rows = read_sites(args.sites), Model(rules), []
    for n, path in enumerate(args.counts, 1):
        counts = read_counts(path, sites)
        own, mine = sha_of(counts), []
        x = rules.s("x_chromosome")
        for chrom in chromosomes(sites):
            if chrom == x and str(n) not in args.women:
                continue
            for a, b, bins in found(model, chrom, sites, counts, rules):
                if bins * model.bin / 1e6 >= rules.f("min_length_normals_mb"):
                    q = measured(model, chrom, sites, counts, a, b, rules)[0]
                    mine.append(dict(normal=f"normal_{n}", chrom=chrom, start=a * model.bin, end=b * model.bin, length_read_mb=f"{bins * model.bin / 1e6:.1f}", minor_share=f"{q:.3f}", counts_sha256=own))
        rows += mine or [dict(normal=f"normal_{n}", chrom=".", start=".", end=".", length_read_mb=".", minor_share=".", counts_sha256=own)]
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="what", required=True)
    one = sub.add_parser("count")
    one.add_argument("--bam", required=True, type=Path, help="the GRCh38 alignment, or the one of the record of a normal")
    one.add_argument("--reference", help="the FASTA of a CRAM")
    one.add_argument("--threads", type=int, default=4)
    two = sub.add_parser("read")
    two.add_argument("--counts", required=True, type=Path)
    two.add_argument("--fine-bins", required=True, type=Path, help="<sample>.cn_fine_bins.tsv.gz: the depth")
    two.add_argument("--bins-record", required=True, type=Path, help="<sample>.cn_bins.json: whether X has two copies")
    two.add_argument("--selected", required=True, type=Path, help="<sample>.cn_selected.tsv: the share of tumour cells and the ploidy")
    two.add_argument("--karyotype", required=True, type=Path, help="the karyotype record of the chosen hypothesis: its names")
    two.add_argument("--genes", required=True, type=Path, help="the genes of the panel on GRCh38, BED")
    two.add_argument("--marked-genes", type=Path, help="the genes of the panel whose loss of one parent's copy has a meaning")
    two.add_argument("--variants", type=Path, help="the clinical table of the small variants")
    two.add_argument("--normals", type=Path, help="the stretches of the normals")
    two.add_argument("--json", required=True, type=Path)
    three = sub.add_parser("normals")
    three.add_argument("--counts", required=True, type=Path, nargs="+", help="the counts of normal 1, 2, ... in this order")
    three.add_argument("--women", nargs="*", default=[], help="the numbers of the normals with two X chromosomes")
    for p in (one, two, three):
        p.add_argument("--sites", required=True, type=Path)
        p.add_argument("--rules", required=True, type=Path)
        p.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    if args.what == "count":
        counts = count(args.bam, read_sites(args.sites), rules, args.threads, args.reference)
        with open(args.out, "wb") as fh:
            np.savez_compressed(fh, **{f"{c}.{k}": v for c, pair in counts.items() for k, v in zip("ra", pair)})
        print(f"{sum(len(r) for r, _ in counts.values())} sites, {sum(int(r.sum(dtype=np.int64) + a.sum(dtype=np.int64)) for r, a in counts.values())} bases counted")
    elif args.what == "read":
        rows, record = stretches(args, rules)
        write_table(args.out, COLUMNS, rows)
        args.json.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
        print(f"{len(rows)} stretches with one allele")
    else:
        rows = normals_table(args, rules)
        write_table(args.out, NORMAL_COLUMNS, rows)
        print(f"{sum(r['chrom'] != '.' for r in rows)} stretches in {len(args.counts)} normals")
    return 0


if __name__ == "__main__":
    sys.exit(main())
