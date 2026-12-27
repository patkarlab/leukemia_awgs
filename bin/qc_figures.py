#!/usr/bin/env python3
"""
qc_figures.py

The quality figures of a case, one row per figure with its definition, and the
tables the report draws its pictures from. It counts and says what it counted;
it judges nothing. The one limit in it is the depth threshold of the run
(params.qc_depth_threshold).

Read
----
  --regions       <case>.region_coverage.tsv of QC_ONTARGET: the mean depth of
                  every region
  --depth-counts  the thresholds file of the same pass of mosdepth: for every
                  region, how many bases have each depth or more, from 1 up
  --reads         one line per primary read on the panel, each read once:
                  length, quality from the mean error, why it ended
  --run-stats     samtools stats of all primary reads of the case
  --enrichment    the table of the enrichment check; the depth on the panel over
                  that off it is taken from it and not worked out again. Several
                  may be given (the check repeated on the realigned reads): the
                  last that holds both depths is read
  --rules         assets/qc_figures_rules.tsv

Written, <case>. and
  qc_figures.tsv          figure, group, label, value, unit, definition
  qc_region_depth.tsv     the regions in genome order: mean and median depth,
                          share of the bases at each cut-off
  qc_depth_curve.tsv      for each depth, the panel bases with that depth or more
  qc_length_histogram.tsv classes of read length: reads and bases, and of them
                          those of rejected reads; on_axis says which classes the
                          picture draws
  qc_quality_histogram.tsv classes of read quality

How the fragments are read
--------------------------
A read the sequencer rejected is cut short: its length is not the size of a
fragment. Where the reads carry the reason they ended (rules end_reason_tag and
rejected_reasons), the rejected ones are left out of the fragment figures and
have rows of their own. Where they do not, nothing is left out: the figures are
of all reads on the panel, and beside them stand those of the reads of at least
fragment_floor_bp bases. The row fragment_way says which was done.

Medians are of the values themselves: half of the values are at or below them;
between two middle values, their mean. N50: half of the bases lie in reads at
least that long.
"""

import argparse
import gzip
import math
import re
import sys
from pathlib import Path

import numpy as np

__version__ = "0.1.0"

FIGURE_COLUMNS = ("figure", "group", "label", "value", "unit", "definition")
NOT_ASSESSED, NOT_APPLICABLE = "not assessed", "not applicable"


class QcError(Exception):
    pass


def table(path, wanted=()) -> list:
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and (not ln.startswith("#") or ln.startswith("#chrom"))]
    if not rows or any(c not in rows[0] for c in wanted):
        raise QcError(f"{Path(path).name}: the columns {', '.join(wanted)} are expected")
    return [dict(zip(rows[0], cells)) for cells in rows[1:]]


def read_rules(path) -> dict:
    rules = {r["key"]: r["value"] for r in table(path, ("key", "value", "status", "note"))}
    need = ("depth_cutoffs", "depth_count_max", "end_reason_tag", "rejected_reasons", "fragment_floor_bp", "length_from_bp",
            "length_bins_per_decade", "length_axis_share", "quality_cutoffs", "quality_bin")
    absent = [k for k in need if k not in rules]
    if absent:
        raise QcError(f"{path}: no row {', '.join(absent)}")
    if (rules["end_reason_tag"] == "none") != (rules["rejected_reasons"] == "none"):
        raise QcError(f"{path}: end_reason_tag and rejected_reasons are both named or both none")
    return rules


def number(value, digits=2) -> str:
    text = f"{value:.{digits}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def share(part, whole) -> str:
    """A share as a percentage. One that is not whole never reads as if it were."""
    if not whole:
        return NOT_ASSESSED
    value = 100.0 * part / whole
    text = f"{value:.2f}"
    if part < whole and text == "100.00":
        return "99.99"
    return "0.01" if part > 0 and text == "0.00" else number(value)


def median_of_counts(at_least, total):
    """The median depth of `total` bases, at_least[i] of which have depth i + 1
    or more; None where it lies above the depths that were counted."""
    if not total:
        return None

    def depth_at(place):
        """The depth of the base at a place of the sorted bases, counted from 0."""
        for depth, count in enumerate(at_least):        # bases with a depth above `depth`
            if total - count > place:
                return depth
        return None
    low, high = depth_at((total - 1) // 2), depth_at(total // 2)
    return None if low is None or high is None else (low + high) / 2


def natural(name):
    """The place of a chromosome: numbers by value, then the letters."""
    bare = re.sub(r"^chr", "", name)
    return (0, int(bare), "") if bare.isdigit() else (1, 0, bare)


def n50(lengths) -> int:
    if not len(lengths):
        return 0
    ordered = np.sort(lengths)[::-1]
    return int(ordered[np.searchsorted(np.cumsum(ordered), ordered.sum() / 2.0)])


def n50_of_counts(counts) -> tuple:
    """(median, N50) of lengths given as {length: reads}."""
    lengths = np.array(sorted(counts), dtype=np.int64)
    reads = np.array([counts[n] for n in sorted(counts)], dtype=np.int64)
    total, upto = int(reads.sum()), np.cumsum(reads)

    def at(place):
        return int(lengths[np.searchsorted(upto, place, side="right")])
    middle = (at((total - 1) // 2) + at(total // 2)) / 2
    bases = lengths * reads
    from_long = np.cumsum(bases[::-1])
    return middle, int(lengths[::-1][np.searchsorted(from_long, bases.sum() / 2.0)])


class Figures:
    def __init__(self):
        self.rows = []

    def add(self, figure, group, label, value, unit, definition):
        self.rows.append(dict(zip(FIGURE_COLUMNS, (figure, group, label, str(value), unit, definition))))

    def value(self, figure):
        return next(r["value"] for r in self.rows if r["figure"] == figure)


def depth_part(figures, regions, counts, rules, threshold, case, out_dir):
    cutoffs = [int(c) for c in rules["depth_cutoffs"].split("|")]
    top = int(rules["depth_count_max"])
    depths = [f"{d}X" for d in range(1, top + 1)]
    if counts and list(counts[0])[4:] != depths:
        raise QcError(f"the depth counts are not those of the depths 1 to {top}")
    by_place = {(r["#chrom"], r["start"], r["end"]): np.array([int(r[d]) for d in depths], dtype=np.int64) for r in counts}
    if set(by_place) != {(r["chrom"], r["start"], r["end"]) for r in regions}:
        raise QcError("the regions of the depth counts are not those of the region table")
    rows, whole, bases, weighted = [], np.zeros(top, dtype=np.int64), 0, 0.0
    for r in sorted(regions, key=lambda r: (natural(r["chrom"]), int(r["start"]))):
        at_least, span = by_place[(r["chrom"], r["start"], r["end"])], int(r["end"]) - int(r["start"])
        whole += at_least
        bases += span
        weighted += float(r["mean_depth"]) * span
        middle = median_of_counts(at_least, span)
        rows.append([str(len(rows) + 1), r["region"], r["chrom"], r["start"], r["end"], str(span), r["mean_depth"],
                     number(middle, 1) if middle is not None else f"{NOT_ASSESSED}: above {top}"]
                    + [share(int(at_least[c - 1]), span) for c in cutoffs])
    write(out_dir / f"{case}.qc_region_depth.tsv",
          ["order", "region", "chrom", "start", "end", "span_bp", "mean_depth", "median_depth"]
          + [f"pct_at_{c}" for c in cutoffs], rows)
    means = [float(r["mean_depth"]) for r in regions]
    middle = median_of_counts(whole, bases)
    counted = "Reads of any mapping quality, supplementary alignments included; a base a read skips is not covered by it."
    figures.add("panel_regions", "depth", "Regions of the panel", len(rows), "regions", "The regions the case was enriched for.")
    figures.add("panel_bases", "depth", "Bases of the panel", bases, "bases", "The bases of these regions; no base is in two of them.")
    figures.add("median_depth_per_base", "depth", "Median depth per base",
                number(middle, 1) if middle is not None else f"{NOT_ASSESSED}: above {top}", "x",
                f"Half of all panel bases have at most this depth. Every base counts once, so a long region weighs more than a short one. {counted}")
    figures.add("median_of_region_means", "depth", "Median of the region means", number(float(np.median(means))), "x",
                "Half of the panel regions have at most this mean depth. Every region counts once, whatever its length.")
    figures.add("mean_depth_per_base", "depth", "Mean depth per base", number(weighted / bases), "x",
                "The mean depth of all panel bases: the means of the regions, each weighted by its length.")
    for c in cutoffs:
        figures.add(f"share_at_{c}", "depth", f"Panel bases covered at least {c} times", share(int(whole[c - 1]), bases), "per cent",
                    f"The share of all panel bases with a depth of {c} or more.")
    figures.add("regions_below_threshold", "depth", f"Regions with a mean depth below {threshold}",
                sum(m < threshold for m in means), "regions",
                f"Regions of the panel whose mean depth is below {threshold} (qc_depth_threshold of the run).")
    figures.add("depth_threshold", "depth", "Depth threshold", threshold, "x", "qc_depth_threshold, a parameter of the run.")
    last = int(np.nonzero(whole)[0].max()) + 1 if whole.any() else 0
    write(out_dir / f"{case}.qc_depth_curve.tsv", ["depth", "bases_at_least", "share_at_least"],
          [["0", str(bases), "100"]] + [[str(d), str(int(whole[d - 1])), f"{100.0 * whole[d - 1] / bases:.4f}"] for d in range(1, last + 1)])


def fragment_figures(figures, lengths, suffix, group, said):
    """The figures of one set of reads; suffix tells the sets apart."""
    n = len(lengths)
    values = {"reads": n, "bases": int(lengths.sum()) if n else 0}
    if n:
        q = np.percentile(lengths, [10, 25, 50, 75, 90])
        values.update(median=number(q[2], 1), mean=number(float(lengths.mean()), 1), n50=n50(lengths), p10=number(q[0], 1),
                      p25=number(q[1], 1), p75=number(q[3], 1), p90=number(q[4], 1), longest=int(lengths.max()))
    for name, label, unit, definition in (
            ("reads", "Reads", "reads", "Primary reads that overlap a panel region, each counted once"),
            ("bases", "Bases", "bases", "The bases of these reads, their whole length"),
            ("median", "Median length", "bases", "Half of these reads have at most this length"),
            ("mean", "Mean length", "bases", "The mean length of these reads"),
            ("n50", "N50", "bases", "Half of the bases of these reads lie in reads at least this long"),
            ("p10", "10th percentile of length", "bases", "A tenth of these reads have at most this length"),
            ("p25", "25th percentile of length", "bases", "A quarter of these reads have at most this length"),
            ("p75", "75th percentile of length", "bases", "Three quarters of these reads have at most this length"),
            ("p90", "90th percentile of length", "bases", "Nine tenths of these reads have at most this length"),
            ("longest", "Longest", "bases", "The longest of these reads")):
        figures.add(f"fragment_{name}{suffix}", group, label, values.get(name, NOT_ASSESSED), unit, f"{definition}. {said}")


def read_part(figures, reads, rules, case, out_dir):
    lengths = np.array([int(r["length"]) for r in reads], dtype=np.int64)
    tag, floor = rules["end_reason_tag"], int(rules["fragment_floor_bp"])
    carried = tag != "none" and any(r["end_reason"] != "." for r in reads)
    reasons = set(rules["rejected_reasons"].split("|"))
    rejected = np.array([carried and r["end_reason"] in reasons for r in reads], dtype=bool)
    if carried:
        way = "the reads say why they ended: the reads the sequencer rejected are left out of the fragment figures"
        fragment_figures(figures, lengths[~rejected], "", "fragments", "The reads the sequencer rejected are left out.")
        for name in ("median", "n50"):
            figures.add(f"fragment_{name}_from_floor", "fragments", f"{'Median length' if name == 'median' else 'N50'} from {floor} bases",
                        NOT_APPLICABLE, "bases", "Given only where the reads do not say why they ended.")
        figures.add("rejected_reads", "rejected", "Rejected reads", int(rejected.sum()), "reads",
                    "Primary reads on the panel that the sequencer rejected and so cut short.")
        figures.add("rejected_median", "rejected", "Median length of the rejected reads",
                    number(float(np.median(lengths[rejected])), 1) if rejected.any() else NOT_ASSESSED, "bases",
                    "Half of the rejected reads have at most this length. It is not the size of a fragment.")
    else:
        way = (f"the reads do not say why they ended: the figures are of all reads on the panel and, beside them, of the reads of "
               f"at least {floor} bases")
        fragment_figures(figures, lengths, "", "fragments", "All reads on the panel, those the sequencer may have cut short included.")
        fragment_figures(figures, lengths[lengths >= floor], "_from_floor", "fragments from the floor",
                         f"Only reads of at least {floor} bases (a provisional limit).")
    figures.add("fragment_way", "fragments", "How the fragments are read", way, NOT_APPLICABLE,
                "A read the sequencer rejected is cut short, so its length is not the size of a fragment.")
    figures.add("fragment_floor", "fragments", "Provisional limit", floor, "bases", "fragment_floor_bp of the rules table.")

    # classes of length, evenly spaced on a logarithmic axis
    start, per = int(rules["length_from_bp"]), int(rules["length_bins_per_decade"])
    longest = max(int(lengths.max()) if len(lengths) else start, start + 1)
    steps = math.ceil(per * math.log10(longest / start) + 1e-9) + 1
    edges = [0] + sorted({round(start * 10 ** (k / per)) for k in range(steps + 1)})
    while edges[-1] <= longest:
        edges.append(round(edges[-1] * 10 ** (1 / per)))
    n_all, _ = np.histogram(lengths, edges)
    b_all, _ = np.histogram(lengths, edges, weights=lengths)
    n_rej, _ = np.histogram(lengths[rejected], edges)
    b_rej, _ = np.histogram(lengths[rejected], edges, weights=lengths[rejected])
    wanted = float(rules["length_axis_share"])
    upto_n, upto_b = np.cumsum(n_all) / max(1, n_all.sum()), np.cumsum(b_all) / max(1, b_all.sum())
    end = next((k for k in range(len(n_all)) if upto_n[k] >= wanted and upto_b[k] >= wanted), len(n_all) - 1)
    write(out_dir / f"{case}.qc_length_histogram.tsv",
          ["length_from", "length_below", "reads", "bases", "rejected_reads", "rejected_bases", "on_axis"],
          [[str(edges[k]), str(edges[k + 1]), str(int(n_all[k])), str(int(b_all[k])), str(int(n_rej[k])) if carried else NOT_APPLICABLE,
            str(int(b_rej[k])) if carried else NOT_APPLICABLE, "yes" if 0 < k <= end else "no"] for k in range(len(n_all))])

    # quality, of the same reads
    q = np.array([float(r["q_mean_error"]) for r in reads if r["q_mean_error"] != "."])
    definition = "The quality of a read is that of the mean error probability of its bases, as the basecaller scores a read."
    figures.add("median_read_quality", "quality", "Median read quality", number(float(np.median(q))) if len(q) else NOT_ASSESSED, "Q",
                f"Half of the primary reads on the panel have at most this quality. {definition}")
    for c in (int(c) for c in rules["quality_cutoffs"].split("|")):
        figures.add(f"share_q{c}", "quality", f"Reads at or above Q{c}", share(int((q >= c).sum()), len(q)), "per cent",
                    f"The share of the primary reads on the panel with a quality of {c} or more. {definition}")
    width = float(rules["quality_bin"])
    low = math.floor(q.min() / width) if len(q) else 0
    high = math.floor(q.max() / width) if len(q) else 0
    at = np.floor(q / width).astype(int) if len(q) else np.array([], dtype=int)
    write(out_dir / f"{case}.qc_quality_histogram.tsv", ["quality_from", "quality_below", "reads"],
          [[number(k * width), number((k + 1) * width), str(int((at == k).sum()))] for k in range(low, high + 1)])
    return lengths


def run_part(figures, stats, on_panel, enrichment):
    said, counts = {}, {}
    with open(stats) as fh:
        for ln in fh:
            cells = ln.rstrip("\n").split("\t")
            if cells[0] == "SN":
                said[cells[1].rstrip(":")] = cells[2]
            elif cells[0] == "RL":
                counts[int(cells[1])] = int(cells[2])
    if "sequences" not in said or not counts:
        raise QcError(f"{Path(stats).name}: no summary or no read lengths of samtools stats")
    reads, bases = sum(counts.values()), sum(n * c for n, c in counts.items())
    if reads != int(said["sequences"]) or bases != int(said["total length"]):
        raise QcError(f"{Path(stats).name}: the read lengths do not add up to its own summary")
    median, half = n50_of_counts(counts)
    all_reads = "All primary reads of the case, on the panel or not, aligned or not"
    figures.add("run_reads", "run", "Reads", reads, "reads", f"{all_reads}.")
    figures.add("run_bases", "run", "Bases", bases, "bases", "The bases of these reads.")
    figures.add("run_median", "run", "Median length", number(median, 1), "bases",
                "Half of these reads have at most this length. Most are reads the sequencer rejected, so it is not the size of a fragment.")
    figures.add("run_n50", "run", "N50", half, "bases", "Half of the bases of these reads lie in reads at least this long.")
    figures.add("run_share_reads_on_panel", "run", "Reads on the panel", share(len(on_panel), reads), "per cent",
                "The share of these reads that overlap a panel region.")
    figures.add("run_share_bases_on_panel", "run", "Bases on the panel", share(int(on_panel.sum()), bases), "per cent",
                "The share of these bases that lie in a read that overlaps a panel region; the whole read counts.")
    ratio, why = None, "the enrichment check wrote no table for this case"
    for path in enrichment:
        row = (table(path, ("median_depth_panel", "median_depth_off_panel")) or [{}])[0]
        try:
            ratio = float(row["median_depth_panel"]) / float(row["median_depth_off_panel"])
        except (KeyError, ValueError, ZeroDivisionError):
            why = "the enrichment check could not measure both depths"
    figures.add("run_depth_on_over_off", "run", "Depth on the panel over depth off it",
                number(ratio) if ratio is not None else f"{NOT_ASSESSED}: {why}", "times",
                "The two median depths of the enrichment check, the first divided by the second: of panel intervals of comparable size, "
                "and of intervals away from the panel.")


def write(path, columns, rows):
    with open(path, "w") as out:
        out.write(f"# qc_figures.py {__version__}\n" + "\t".join(columns) + "\n")
        for row in rows:
            out.write("\t".join(row) + "\n")


def thousands(text) -> str:
    whole, dot, rest = str(text).partition(".")
    return f"{int(whole):,}{dot}{rest}" if whole.isdigit() else str(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True)
    ap.add_argument("--regions", required=True, type=Path)
    ap.add_argument("--depth-counts", required=True, type=Path)
    ap.add_argument("--reads", required=True, type=Path)
    ap.add_argument("--run-stats", required=True, type=Path)
    ap.add_argument("--enrichment", nargs="*", default=[], type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--threshold", required=True, type=int)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        rules, figures = read_rules(args.rules), Figures()
        regions = table(args.regions, ("region", "chrom", "start", "end", "mean_depth"))
        args.out_dir.mkdir(parents=True, exist_ok=True)
        depth_part(figures, regions, table(args.depth_counts, ("#chrom", "start", "end")), rules, args.threshold, args.case, args.out_dir)
        lengths = read_part(figures, table(args.reads, ("length", "q_mean_error", "end_reason")), rules, args.case, args.out_dir)
        run_part(figures, args.run_stats, lengths, args.enrichment)
        v = figures.value
        figures.add("in_one_line", "line", "Depth and fragments",
                    f"median depth per base {v('median_depth_per_base')}x; {v('share_at_15') if '15' in rules['depth_cutoffs'].split('|') else '.'} "
                    f"per cent of the panel bases at 15x; median fragment {thousands(v('fragment_median'))} bases; "
                    f"N50 {thousands(v('fragment_n50'))} bases", NOT_APPLICABLE,
                    "Four figures of this table in one line, for the Overview and the final report.")
        write(args.out_dir / f"{args.case}.qc_figures.tsv", FIGURE_COLUMNS, [[r[c] for c in FIGURE_COLUMNS] for r in figures.rows])
    except (QcError, OSError, ValueError) as exc:
        sys.stderr.write(f"qc_figures.py: {exc}\n")
        return 1
    sys.stderr.write(f"qc_figures.py: {len(figures.rows)} figures, {len(regions)} regions, {len(lengths)} reads on the panel\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
