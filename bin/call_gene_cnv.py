#!/usr/bin/env python3
"""
call_gene_cnv.py
================

Gene-level and intragenic copy number from panel-enriched long-read data.

WHY NOT ichorCNA
----------------
ichorCNA works from off-target reads in 1 Mb bins and answers a chromosome-arm
question well. It cannot see a 50 kb intragenic deletion, and on a flat genome
its ploidy/normal-fraction fit becomes degenerate. This answers the other
question: what is the copy number of each panel gene, and is any part of a gene
deleted. The two are complementary and both are reported.

METHOD
------
Depth is binned within each panel region, then normalised twice.

1. Against the sample's own autosomal on-target median, which cancels
   library yield and flow-cell differences.
2. Against the per-bin median across a reference set of samples, when one is
   supplied. This is the step that matters: enrichment efficiency, GC content
   and mappability vary hugely between bins but are reproducible across
   samples on the same panel, so dividing by the cohort median removes bias
   that no within-sample correction can reach. It is the same principle as a
   CNVkit pooled reference.

Without a reference set the caller still runs, using within-sample
normalisation only. Gene-level calls remain usable; intragenic calls are
weaker, because a bin that is intrinsically poorly enriched looks the same as a
deleted one.

PLOIDY
------
chrX bins are scaled by the observed X:autosome ratio rather than assumed
diploid, so hemizygous regions in a male sample are not reported as losses.
The ratio is measured, not declared.

With a rules table and the table of SAMPLE_SEX (--sex-table) the copies a
sample is expected to hold on X and Y are those of that table, the sex every
step of the pipeline follows: bins on a sex chromosome are read against the
depth those copies give, every row says how many copies were expected and
why, and its copies are counted from them. A region of X present twice in
either sex holds two copies and is read against the share of its reads that
were kept during sequencing. That share is the sample's own: with the table
of the quality step QC_XY_WINDOW (--xy-window-table) it is the depth ratio
that step measured where it reads the window as rejected, and 1 where it
reads the reads as kept. Where that step reads neither, no share is taken:
the row of the region holds what was measured and reads not assessed in its
level, ratio, copies and call, with the reason, and the region has no part
in the baseline of its chromosome. Without that table the share is the
fallback of the rules table. The row
of the region records the share and where it is from. A region where no copy is
expected is listed with the regions that cannot be read. Where the sex is
not determined, or no table is given, the sex chromosomes are read as
before and no copies are stated there.

With a rules table every row of the table of regions also holds what was
measured over its bins: the median depth, that depth over the autosomal
median and the share of bins with cover, in the sample and in every run-mate.
A region that is empty here and has cover in the reference is then written
with the level, ratio and copies that were measured, not with a fixed value.

RULES TABLE
-----------
With --rules-table (assets/gene_cnv_rules.tsv; a panel block names it with the
key gene_cnv_rules) the step also does what bin/gene_cnv_describe.py
describes: every table says what the reference was, in note lines at its head
and in two columns, and the per-bin table <prefix>.gene_cnv_bins.tsv.gz is
written. No segment is dropped for where its edges fall: the table of
segments says what the exons say of each and has a default view, and the
reader filters. A segment is called a loss or a gain, and given its copies,
from its departure from the level of its own region, and its edges are
fitted: the scan below only finds windows of fixed sizes. Every segment also
says what the sample's own depth and each run-mate's own depth read over its
bins, so that the mirror of a change in a run-mate is named. Exons are
numbered on the transcript that --reference-transcripts names for the gene
(a panel block names that table with the key gene_transcripts), and every
segment says which transcript that was; a gene the table does not name is
numbered on the longest transcript of the annotation, as before, and says so.
Without --rules-table the tables are byte for byte what they were.

DEPTH FROM A FILE
-----------------
With --depth and --reference-depth the depth is not counted here: the step
PANEL_DEPTH (bin/panel_depth.py) counted each alignment once, over the same
bins, and every sample of a run reads the same files. Each file names in its
head the panel file by checksum, the bin size and the mapping quality; where
one of them is not this step's own the step stops. --bam counts the alignment
in this script, with the same result.

Dependencies: pysam, numpy, matplotlib (all in the awgs_sv env).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

# Shared reading of panel labels; lives beside this script in bin/.
import panel_labels
# What the step does with a rules table; beside this script in bin/.
import gene_cnv_describe
# Reader of the depth counted once for each alignment; beside this script in bin/.
import panel_depth
# Reader of the table of SAMPLE_SEX; beside this script in bin/.
import sex_table


def exon_tokens(name: str) -> List[str]:
    """Gene tokens under which a region's exons are looked up.

    Read with the shared reader. A comma-joined label, a merged interval,
    gives its tokens sorted, as it always has; any other label gives them
    in the order it names them."""
    if panel_labels.is_compound(name):
        return sorted(panel_labels.norm_tokens(name))
    return panel_labels.token_list(name)

try:
    import pysam
except ImportError:
    sys.stderr.write("ERROR: pysam is required. Activate the awgs_sv env.\n")
    sys.exit(1)

__version__ = "0.11.0"

SUFFIX = {"LOCUS", "CLUSTER", "ENHANCER", "REGION", "INTERVAL"}


# -----------------------------------------------------------------------------
# Inputs
# -----------------------------------------------------------------------------
def load_exons(gff: Optional[Path], wanted: set) -> Dict[str, List[Tuple[int, int, int]]]:
    """Exons per gene as (start, end, exon_number), numbered in transcript
    order so the strand is accounted for.

    Drawn under each gene plot because an intragenic call is reported and
    confirmed by exon: IKZF1 delta-4-7 and the KMT2A exon 2-8 duplication are
    named that way, and a coordinate span alone does not say which they are.

    The longest transcript per gene is used, matching how the panel BED itself
    was built.
    """
    if not gff or not gff.exists():
        return {}
    want = {w.upper() for w in wanted}
    tx: Dict[str, Dict[str, list]] = {}
    opener = gzip.open if str(gff).endswith(".gz") else open
    with opener(gff, "rt") as fh:
        for line in fh:
            if not line or line[0] == "#":
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 9 or f[2] not in ("mRNA", "exon", "transcript"):
                continue
            attrs = dict(kv.split("=", 1) for kv in f[8].rstrip(";").split(";")
                         if "=" in kv)
            gene = (attrs.get("gene") or attrs.get("Name") or "").upper()
            if gene not in want:
                continue
            if f[2] in ("mRNA", "transcript"):
                tid = attrs.get("ID", "")
                tx.setdefault(gene, {}).setdefault(tid, [])
            else:
                tid = attrs.get("Parent", "")
                if gene in tx and tid in tx[gene]:
                    tx[gene][tid].append((int(f[3]) - 1, int(f[4]), f[6]))

    out: Dict[str, List[Tuple[int, int, int]]] = {}
    for gene, txs in tx.items():
        best = max(txs.values(), key=lambda ex: sum(e - s for s, e, _ in ex),
                   default=[])
        if not best:
            continue
        strand = best[0][2]
        best = sorted(best, key=lambda e: e[0], reverse=(strand == "-"))
        out[gene] = [(s, e, i + 1) for i, (s, e, _) in enumerate(best)]
    return out


def load_panel(path: Path) -> List[Tuple[str, int, int, str]]:
    out = []
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith(("#", "track")):
            continue
        f = line.split("\t")
        if len(f) >= 4:
            out.append((f[0], int(f[1]), int(f[2]), f[3]))
    return out


def bin_depth(bam, chrom: str, start: int, end: int, binsize: int,
              min_mapq: int) -> Tuple[np.ndarray, np.ndarray]:
    """Mean depth per bin. Returns (bin_starts, depths).

    Counted from aligned blocks, not the reference span. A read carrying a
    deletion has reference_end past the deleted interval, so walking
    start->end credits coverage to bases the read does not align to. That is
    the one error a gene-level CNV caller cannot afford: it fills in exactly
    the dip it exists to find. The effect scales with read length over event
    size, so with ~5 kb ONT reads a 100 kb deletion is attenuated while a
    5 kb intragenic deletion is close to erased.

    get_blocks() returns the M/=/X intervals and skips D and N, which is the
    definition of aligned coverage.

    Supplementary alignments are counted. A read split across a breakpoint
    carries its far-side segment as a supplementary record; excluding those
    undercounts coverage on one side of every SV, which is the same error
    with the opposite sign. Secondary alignments are still excluded, and the
    realignment step runs minimap2 with --secondary=no, so there are none.
    """
    n = max(1, (end - start) // binsize)
    edges = start + np.arange(n + 1) * binsize
    cov = np.zeros(n, dtype=np.float64)
    try:
        it = bam.fetch(chrom, start, end)
    except ValueError:
        return edges[:-1], cov
    for a in it:
        if a.is_unmapped or a.is_secondary:
            continue
        if a.mapping_quality < min_mapq:
            continue
        for bs_ref, be_ref in a.get_blocks():
            s = max(bs_ref, start)
            e = min(be_ref, end)
            if e <= s:
                continue
            lo = (s - start) // binsize
            hi = min(n - 1, (e - 1 - start) // binsize)
            for b in range(lo, hi + 1):
                bs = start + b * binsize
                be = bs + binsize
                cov[b] += (min(e, be) - max(s, bs))
    return edges[:-1], cov / binsize


def sample_bins(bam_path: Path, panel, binsize: int, min_mapq: int) -> Dict:
    """All per-bin depths for one sample, keyed by (chrom, bin_start)."""
    bam = pysam.AlignmentFile(str(bam_path), "rb")
    bins: Dict[Tuple[str, int], float] = {}
    region_of: Dict[Tuple[str, int], str] = {}
    for chrom, start, end, name in panel:
        if chrom not in bam.references:
            continue
        starts, depths = bin_depth(bam, chrom, start, end, binsize, min_mapq)
        for s, d in zip(starts, depths):
            bins[(chrom, int(s))] = float(d)
            region_of[(chrom, int(s))] = name
    bam.close()
    return {"bins": bins, "region": region_of}


# -----------------------------------------------------------------------------
# Normalisation
# -----------------------------------------------------------------------------
def autosomal_median(bins: Dict[Tuple[str, int], float]) -> float:
    vals = [v for (c, _), v in bins.items()
            if c not in ("chrX", "chrY") and v > 0]
    return float(np.median(vals)) if vals else 0.0


def x_ratio(bins: Dict[Tuple[str, int], float], auto_med: float) -> float:
    """Observed chrX depth relative to autosomes, so hemizygous regions in a
    male sample are not reported as losses."""
    xs = [v for (c, _), v in bins.items() if c == "chrX" and v > 0]
    if not xs or auto_med <= 0:
        return 1.0
    return float(np.median(xs)) / auto_med


def build_reference(ref_samples: List[Dict], max_disagree: float
                    ) -> Tuple[Dict[Tuple[str, int], float], Dict[str, int]]:
    """Per-bin baseline from the reference set, with disagreeing bins dropped.

    A reference is only a baseline where its members agree. If one reference
    sample carries a copy-number change at a locus, the summary of that locus
    is pulled toward it and every other sample reads as the opposite change:
    a single trisomic member makes diploid samples look deleted by
    log2(2/2.5) = -0.32, which is large enough to call.

    The median offers no protection at small n, since the median of two values
    is their mean. Instead a bin is used only when its reference values agree
    within max_disagree of each other, measured as max/min. Discordant bins
    are dropped rather than averaged, so the locus goes uncalled instead of
    miscalled.
    """
    stacked: Dict[Tuple[str, int], List[float]] = defaultdict(list)
    for s in ref_samples:
        med = autosomal_median(s["bins"])
        if med <= 0:
            continue
        for k, v in s["bins"].items():
            stacked[k].append(v / med)

    ref, stats = {}, {"total": 0, "kept": 0, "discordant": 0, "too_few": 0}
    for k, vals in stacked.items():
        stats["total"] += 1
        vals = [v for v in vals if v > 0]
        if len(vals) < 2:
            stats["too_few"] += 1
            continue
        if max_disagree > 0 and max(vals) / min(vals) > max_disagree:
            stats["discordant"] += 1
            continue
        ref[k] = float(np.median(vals))
        stats["kept"] += 1
    return ref, stats


# -----------------------------------------------------------------------------
# Calling
# -----------------------------------------------------------------------------
def exon_supported(exons: List[Tuple[int, int, int]], start: int, end: int,
                   tol: int) -> Tuple[bool, str]:
    """Whether a segment's edges fall near exon boundaries.

    A copy-number change arises from recombination or replication error, so its
    breakpoints sit at or near exon boundaries and it covers whole exons. GC
    content and mappability vary along a gene just as consistently and produce
    departures of similar magnitude, but they have no reason to align to exons.
    That is the difference the filter uses.

    Both conditions are required: the segment must cover at least one exon, and
    at least one edge must lie within tol of an exon boundary. Coverage alone
    passes any window long enough to swallow an exon by chance; edge proximity
    alone passes a wave that happens to start near one.

    Returns (supported, reason). With no annotation, everything passes and the
    reason says so, since the filter cannot judge what it cannot see.
    """
    if not exons:
        return True, "no exon annotation"
    covered = [n for s, e, n in exons if s < end and start < e]
    if not covered:
        return False, "covers no exon"
    edges = [x for s, e, _ in exons for x in (s, e)]
    near_start = min(abs(start - x) for x in edges)
    near_end = min(abs(end - x) for x in edges)
    if min(near_start, near_end) > tol:
        return False, (f"neither edge within {tol:,} bp of an exon boundary "
                       f"({near_start:,} / {near_end:,})")
    return True, ""


def exon_span(exons: List[Tuple[int, int, int]], start: int, end: int) -> str:
    """Exon numbers a segment overlaps, as '4-7' or '2,5,9'."""
    hit = sorted(num for s, e, num in exons if s < end and start < e)
    if not hit:
        return ""
    runs, run = [], [hit[0]]
    for n in hit[1:]:
        if n == run[-1] + 1:
            run.append(n)
        else:
            runs.append(run); run = [n]
    runs.append(run)
    return ",".join(f"{r[0]}-{r[-1]}" if len(r) > 1 else str(r[0]) for r in runs)


def mad(a: np.ndarray) -> float:
    """Median absolute deviation, scaled to a standard-deviation equivalent."""
    a = a[~np.isnan(a)]
    if a.size == 0:
        return 0.0
    return 1.4826 * float(np.median(np.abs(a - np.median(a))))


def segment(log2: np.ndarray, positions: np.ndarray, min_z: float,
            min_effect: float, min_bins: int, binsize: int
            ) -> List[Tuple[int, int, float, int]]:
    """Focal deviations within a gene, by multi-scale windowed z-test.

    A run-based scan cannot find a short event. Bin-to-bin depth noise at 30x
    in a 1 kb bin has a log2 SD near 0.26, so a single-copy gain at log2 0.585
    puts individual bins either side of any threshold and the run breaks before
    it reaches a usable length. Requiring every bin to cross therefore misses
    exactly the events worth finding: a KMT2A partial tandem duplication spans
    about 5 kb, five bins.

    Averaging is what recovers them. The standard error of a window mean falls
    as sqrt(n), so five bins at SD 0.26 give 0.116 and a one-copy change is a
    5-sigma departure. Windows are scanned at several scales and scored
    against the gene's own baseline and its own noise, so a quiet gene is held
    to a tighter bar than a ragged one.

    Both a z threshold and an absolute effect size are required. Over a long
    window a trivial shift becomes formally significant, and a 0.05 log2
    departure is not a copy-number change however many bins support it.
    """
    n = len(log2)
    if n < min_bins:
        return []
    base = float(np.nanmedian(log2))
    dev = log2 - base
    sd = mad(log2) or 0.25

    scales = sorted({min_bins, 5, 10, 20, 50, 100, 200} | {min_bins * 2})
    scales = [s for s in scales if min_bins <= s <= n]
    if not scales:
        scales = [min_bins]

    hits = []
    for w in scales:
        # Cumulative sums make the window means one pass per scale.
        cs = np.concatenate([[0.0], np.nancumsum(dev)])
        means = (cs[w:] - cs[:-w]) / w
        se = sd / np.sqrt(w)
        z = means / se if se > 0 else np.zeros_like(means)
        for i in np.where((np.abs(z) >= min_z) & (np.abs(means) >= min_effect))[0]:
            hits.append((abs(z[i]), int(i), int(i + w - 1), float(means[i] + base), w))

    if not hits:
        return []

    # Strongest first, then drop anything overlapping an accepted call, so one
    # event is reported once at its best-supported scale.
    hits.sort(reverse=True)
    taken: List[Tuple[int, int]] = []
    out = []
    for _zv, i, j, level, w in hits:
        if any(not (j < a or i > b) for a, b in taken):
            continue
        taken.append((i, j))
        out.append((int(positions[i]), int(positions[j]), level, w))
    out.sort(key=lambda r: r[0])
    return out


def cn_from_log2(l2: float, purity: float) -> float:
    """Absolute copy number from a log2 ratio at a given tumour fraction.

    ratio = (purity * CN + 2 * (1 - purity)) / 2, solved for CN. At purity 1
    this is the textbook 2 * 2^log2.
    """
    ratio = 2.0 ** l2
    if purity <= 0:
        return 2.0 * ratio
    return (2.0 * ratio - 2.0 * (1.0 - purity)) / purity


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    own = ap.add_mutually_exclusive_group(required=True)
    own.add_argument("--bam", type=Path)
    own.add_argument("--depth", type=Path,
                     help="Depth of the sample over the bins of the panel, "
                          "counted by bin/panel_depth.py, in place of --bam.")
    ap.add_argument("--panel-bed", required=True, type=Path)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out-prefix", required=True, type=Path)
    ap.add_argument("--reference-depth", action="append", default=[], type=Path,
                    help="As --reference-bam, from the depth counted by "
                         "bin/panel_depth.py. Repeatable.")
    ap.add_argument("--reference-bam", action="append", default=[], type=Path,
                    help="BAM of another sample on the same panel, used to "
                         "build a per-bin reference. Repeatable. Two or more "
                         "makes intragenic calls far more reliable; without "
                         "any, only within-sample normalisation is applied.")
    ap.add_argument("--binsize", type=int, default=1000,
                    help="Bin width within panel regions [1000]. A 50 kb "
                         "intragenic deletion spans 50 bins at this setting.")
    ap.add_argument("--min-mapq", type=int, default=20)
    ap.add_argument("--max-reference-disagreement", type=float, default=0.0,
                    help="Drop a bin when its reference values differ by more "
                         "than this ratio, max over min. 0 disables [0]. Off "
                         "by default: adaptive sampling depth is not "
                         "reproducible bin to bin the way capture is, so at "
                         "small n this rejects ordinary variance and the "
                         "surviving bins are a biased subset. It also cannot "
                         "catch a whole-chromosome change, whose bins agree "
                         "with each other at the wrong level.")
    ap.add_argument("--homdel-log2", type=float, default=3.0,
                    help="log2 magnitude recorded for a homozygous loss [3.0]. "
                         "The true value is unbounded; this is a floor for "
                         "reporting.")
    ap.add_argument("--min-covered-fraction", type=float, default=0.25,
                    help="A bin counts as covered at this fraction of the "
                         "sample's autosomal median depth [0.25].")
    ap.add_argument("--min-covered-bins", type=float, default=0.5,
                    help="A region needs this fraction of its bins covered "
                         "before a call is attempted [0.5]. Below it the "
                         "region is reported as uninformative.")
    ap.add_argument("--min-chrom-regions", type=int, default=3,
                    help="Panel regions a chromosome needs before its own "
                         "median is used as the baseline for its genes [3]. "
                         "Below this the panel baseline is used.")
    ap.add_argument("--min-bins", type=int, default=4,
                    help="Shortest reportable segment, in bins [4]. A "
                         "partial tandem duplication can span about 5 kb, so a "
                         "longer floor makes short intragenic events "
                         "structurally undetectable.")
    ap.add_argument("--seg-z", type=float, default=5.0,
                    help="Standard errors a window mean must depart from the "
                         "gene baseline [5.0]. Scored against the gene's own "
                         "noise, so a quiet gene is held to a tighter bar.")
    ap.add_argument("--threshold", type=float, default=0.3,
                    help="Absolute log2 ratio for a bin to join a segment "
                         "[0.4]. A clonal heterozygous loss is -1.0; 0.4 "
                         "catches subclonal events without chasing noise.")
    ap.add_argument("--purity", type=float, default=1.0,
                    help="Tumour fraction for absolute CN [1.0]. Blast count "
                         "or the on-target estimate is better than ichorCNA's "
                         "on a near-flat genome.")
    ap.add_argument("--exon-edge-tol", type=int, default=2000,
                    help="How near an exon boundary a segment edge must fall "
                         "[2000]. Requires --gff; without annotation no "
                         "segment is filtered.")
    ap.add_argument("--keep-unsupported-segments", action="store_true",
                    help="Report segments whose edges do not align to exons, "
                         "flagged in exon_support, instead of dropping them.")
    ap.add_argument("--gff", type=Path, default=None,
                    help="RefSeq GFF matching the alignment reference. Draws "
                         "exons under each gene plot and labels the numbers a "
                         "segment covers, so an intragenic call reads as "
                         "'exons 4-7' rather than as a coordinate span.")
    ap.add_argument("--plot-genes", default="all",
                    help="Comma-separated regions to plot, 'called' for only "
                         "those with a call, 'all' for every region in the "
                         "panel, or 'none' [all]. Every region is plotted by "
                         "default: a flat plot is the evidence that a locus "
                         "was examined and found normal, which a report needs "
                         "as much as it needs the abnormal ones.")
    ap.add_argument("--rules-table", type=Path, default=None,
                    help="Rules and wording of the step (assets/gene_cnv_rules.tsv). "
                         "With it every table states the reference and the "
                         "per-bin table is written; without it the step writes "
                         "what it always has.")
    ap.add_argument("--reference-transcripts", type=Path, default=None,
                    help="Table of the transcript on which the exons of each "
                         "gene are numbered (bin/derive_reference_transcripts.py). "
                         "Read only with --rules-table. Without it, and for a "
                         "gene it does not name, the longest transcript of the "
                         "annotation is taken and every row says so.")
    ap.add_argument("--reference-kind", default="run-mates",
                    help="What the reference is built from [run-mates]. Read "
                         "only with --rules-table, whose rows name the kinds "
                         "the pipeline builds; today that is run-mates alone.")
    ap.add_argument("--sex-table", type=Path, default=None,
                    help="Table of SAMPLE_SEX (bin/sample_sex.py): the copies "
                         "expected on X and Y. Read only with --rules-table.")
    ap.add_argument("--sex-reference", default=None,
                    help="Label, in the sex table, of the reference of this "
                         "alignment. Needed with --sex-table.")
    ap.add_argument("--xy-window-table", type=Path, default=None,
                    help="Table of the quality step QC_XY_WINDOW of this sample "
                         "(bin/qc_xy_window.py): the share of the reads of a "
                         "region of X present twice in either sex that were kept "
                         "during sequencing. Read only with --rules-table. "
                         "Where the table reads the window neither as rejected "
                         "nor as kept the region reads not assessed. "
                         "Without it the fallback of the rules table is used and "
                         "every row says so.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()
    if args.depth and args.reference_bam or args.bam and args.reference_depth:
        ap.error("the depth of the sample and of its references comes from files for all of them, or for none")
    references = args.reference_depth if args.depth else args.reference_bam

    rules = gene_cnv_describe.read_rules(args.rules_table) if args.rules_table else None
    expected = None
    if rules:
        sex = None
        if args.sex_table:
            if not args.sex_reference:
                sys.stderr.write("ERROR: --sex-table needs --sex-reference\n")
                return 1
            try:
                sex = sex_table.read(args.sex_table)
            except (sex_table.SexTableError, OSError) as exc:
                sys.stderr.write(f"ERROR: {exc}\n")
                return 1
        kept = (gene_cnv_describe.KeptShare.from_quality_table(rules, args.xy_window_table, args.sample)
                if args.xy_window_table else gene_cnv_describe.KeptShare.fallback(rules))
        expected = gene_cnv_describe.Expected(rules, sex, args.sex_reference, "chrX", "chrY", kept)

    panel = load_panel(args.panel_bed)
    if not panel:
        sys.stderr.write(f"ERROR: no regions in {args.panel_bed}\n")
        return 1

    sys.stderr.write(f"binning {len(panel)} regions at {args.binsize} bp\n")
    if args.depth:
        rests_on = {"panel_sha256": panel_depth.sha256_of(args.panel_bed),
                    "binsize": args.binsize, "min_mapq": args.min_mapq}

        def bins_from(path):
            return panel_depth.read_depth(path, rests_on)
    else:
        def bins_from(path):
            return sample_bins(path, panel, args.binsize, args.min_mapq)
    try:
        smp = bins_from(args.depth or args.bam)
    except panel_depth.DepthError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1
    auto_med = autosomal_median(smp["bins"])
    if auto_med <= 0:
        sys.stderr.write("ERROR: zero autosomal on-target depth.\n")
        return 1
    xr = x_ratio(smp["bins"], auto_med)
    if expected:
        sys.stderr.write(f"autosomal median {auto_med:.1f}x, X:A {xr:.2f}; {expected.statement()}\n")
    else:
        sys.stderr.write(f"autosomal median {auto_med:.1f}x, X:A {xr:.2f} "
                         f"({'one X' if xr < 0.75 else 'two X'})\n")

    ref, ref_xr, refs = {}, 1.0, []
    if references:
        refs = []
        for rp in references:
            sys.stderr.write(f"  reference: {rp.name}\n")
            try:
                refs.append(bins_from(rp))
            except panel_depth.DepthError as exc:
                sys.stderr.write(f"ERROR: {exc}\n")
                return 1
        ref, rstats = build_reference(refs, args.max_reference_disagreement)
        ref_xr = float(np.median([x_ratio(r["bins"], autosomal_median(r["bins"]))
                                  for r in refs])) or 1.0
        sys.stderr.write(
            f"reference built from {len(refs)} sample(s), X:A {ref_xr:.2f}: "
            f"{rstats['kept']:,} bins kept, {rstats['discordant']:,} dropped "
            f"for disagreement, {rstats['too_few']:,} for too few values\n")
        if len(refs) < 4:
            sys.stderr.write(
                f"  NOTE: {len(refs)} reference sample(s). A copy-number change "
                f"in one member biases every other sample at that locus in the "
                f"opposite direction. Bins where the references disagree are "
                f"dropped, but with few samples a shared change cannot be "
                f"distinguished from a shared baseline. Treat calls at loci "
                f"altered in a reference member with caution.\n")
    else:
        sys.stderr.write(
            "no reference samples: within-sample normalisation only. "
            "Gene-level calls stand; intragenic calls are weaker, because a "
            "poorly enriched bin and a deleted bin look alike.\n")

    # With a rules table: what the sample is expected to hold at each region.
    places = {}
    if expected:
        spans = {}
        for (chrom, pos), name in smp["region"].items():
            lo, hi = spans.get(name, (chrom, pos, pos))[1:]
            spans[name] = (chrom, min(lo, pos), max(hi, pos))
        places = {name: expected.at(chrom, lo, hi + args.binsize)
                  for name, (chrom, lo, hi) in spans.items()}

    # A region whose depth has nothing to be read against (the copies are
    # known, the share of their reads that reached the alignment is not):
    # its bins are set against the median depth of the region itself, so
    # that they can be told from each other and no share is assumed.
    own_median = {}
    if expected:
        of_region = defaultdict(list)
        for key, depth in smp["bins"].items():
            if places[smp["region"][key]].unread:
                of_region[smp["region"][key]].append(depth)
        own_median = {name: (float(np.median(v)) or auto_med) for name, v in of_region.items()}

    # Per-bin log2, grouped by region.
    by_region: Dict[str, List[Tuple[str, int, float]]] = defaultdict(list)
    for key, depth in smp["bins"].items():
        chrom, pos = key
        # The X correction is the ratio of this sample's X dosage to the
        # reference's. Comparing a two-X sample against a reference containing
        # a one-X sample otherwise reports every X-linked gene as a gain of
        # exactly the dosage difference.
        # Two values per bin, kept apart deliberately.
        #
        # l2_self depends on no other sample, so a copy-number change in a
        # reference member cannot reach it. Copy-number statements, meaning
        # the chromosome and gene calls, are made from this.
        #
        # l2_ref additionally divides by the cohort median for the bin, which
        # cancels enrichment, GC and mappability bias that no within-sample
        # correction can reach, at the cost of importing whatever the
        # reference members carry. Used only for intragenic segments, where
        # that bias is the limiting factor and the gene's own baseline absorbs
        # any offset the reference introduces.
        exp_self = auto_med * (xr if chrom == "chrX" else 1.0)
        if expected and places[smp["region"][key]].unread:
            exp_self = own_median[smp["region"][key]]
        elif expected and places[smp["region"][key]].share is not None:
            # The depth that the copies expected here give on target.
            exp_self = auto_med * places[smp["region"][key]].share
        if exp_self <= 0:
            continue
        l2_self = np.log2(max(depth, 0.01) / exp_self)

        l2_ref = l2_self
        if ref:
            r = ref.get(key)
            if r is not None and r > 0:
                x_adj = (xr / ref_xr) if chrom == "chrX" and ref_xr > 0 else 1.0
                exp_ref = auto_med * r * x_adj
                if exp_ref > 0:
                    l2_ref = np.log2(max(depth, 0.01) / exp_ref)
        by_region[smp["region"][key]].append((chrom, pos, l2_self, l2_ref))

    # Chromosome baselines. A gene is focally altered when it departs from its
    # own chromosome, not from the panel: on a trisomic chromosome every gene
    # is gained, which is one finding and not six. Requires enough regions for
    # the median to be a baseline rather than an average of the thing being
    # measured; below that the panel baseline is used, since a chromosome
    # carrying two panel genes cannot describe itself.
    per_chrom: Dict[str, List[float]] = defaultdict(list)
    for name, vals in by_region.items():
        if not vals:
            continue
        c = vals[0][0]
        d = np.array([smp["bins"][(c, int(v[1]))] for v in vals])
        if float(np.mean(d >= auto_med * args.min_covered_fraction)) < args.min_covered_bins:
            continue
        if expected and not places[name].read:
            continue            # no copy expected here: no part of a baseline
        if expected and places[name].unread:
            continue            # nothing to read its depth against: no part of a baseline
        per_chrom[c].append(float(np.median([v[2] for v in vals])))
    chrom_base = {c: float(np.median(v)) for c, v in per_chrom.items()
                  if len(v) >= args.min_chrom_regions}

    chrom_rows = []
    for c in sorted(per_chrom, key=lambda x: (len(x), x)):
        med = float(np.median(per_chrom[c]))
        chrom_rows.append({
            "sample": args.sample, "chrom": c, "n_regions": len(per_chrom[c]),
            "median_log2": f"{med:.3f}",
            "copy_number": f"{cn_from_log2(med, args.purity):.2f}",
            "call": ("LOSS" if med <= -args.threshold else
                     "GAIN" if med >= args.threshold else "NEUTRAL"),
            "used_as_baseline": "yes" if c in chrom_base else "no",
        })
        if expected:
            whole = expected.chromosome(c)
            chrom_rows[-1].update(whole.cells(rules))
            chrom_rows[-1]["copy_number"] = whole.copy_number(rules, cn_from_log2(med, args.purity))

    # Whole labels, as before, plus the genes inside each comma-joined
    # label. A legacy slash-joined label is still looked up whole and so
    # still finds no exons.
    exon_genes = {n.upper() for n in by_region}
    for n in by_region:
        if panel_labels.is_compound(n):
            exon_genes.update(panel_labels.norm_tokens(n))
    # With a rules table the exons are those of the transcript that the
    # table of reference transcripts names; the annotation is read once.
    plot_exons = {} if rules else load_exons(args.gff, exon_genes)
    transcripts = {}
    if rules:
        if args.reference_transcripts and not args.reference_transcripts.exists():
            sys.stderr.write(f"ERROR: {args.reference_transcripts} not found\n")
            return 1
        transcripts = gene_cnv_describe.load_transcripts(
            rules, args.gff, exon_genes,
            gene_cnv_describe.read_reference_transcripts(args.reference_transcripts)
            if args.reference_transcripts else None)

    # Run-mates in the order of their file names, so that nothing written
    # depends on the order of the command line; no name is written.
    mates, mate_medians = [], []
    if rules:
        order = sorted(range(len(refs)), key=lambda i: references[i].name)
        mates = [refs[i]["bins"] for i in order]
        mate_medians = [autosomal_median(m) for m in mates]

    gene_rows, seg_rows = [], []
    uninformative = []
    n_exon_filtered = 0
    for name, vals in sorted(by_region.items()):
        vals.sort(key=lambda v: (v[0], v[1]))
        chrom = vals[0][0]
        pos = np.array([v[1] for v in vals])
        l2 = np.array([v[2] for v in vals])          # within-sample
        l2r = np.array([v[3] for v in vals])         # reference-adjusted
        # A region is only callable where it was actually enriched. Where
        # most of a window sits at off-target depth the median is a statement
        # about the panel, not about copy number: a target whose BED interval
        # is wider than what the instrument enriched reads as a homozygous
        # deletion in every sample. Reported as uninformative rather than
        # dropped, so the gap is visible instead of absent.
        depths = np.array([smp["bins"][(chrom, int(pp))] for pp in pos])
        frac_cov = float(np.mean(depths >= auto_med * args.min_covered_fraction))
        place = places.get(name)
        # With a rules table: what was measured over the bins of the region,
        # in the sample and in every run-mate. Written on every row.
        measured = (gene_cnv_describe.measured_cells(
            rules, depths, auto_med, args.min_covered_fraction, mates, mate_medians, chrom, pos)
            if rules else {})
        mate_measured = {c: measured[c] for c in gene_cnv_describe.RUN_MATE_MEASURED_COLUMNS
                         if c in measured}
        if place is not None and not place.read:
            # No copy is expected here: the region is not read. It is listed
            # with what its depth is, so that depth where none is expected
            # can be seen.
            uninformative.append({
                "sample": args.sample, "region": name, "chrom": chrom,
                "n_bins": len(l2),
                "frac_bins_covered": f"{frac_cov:.3f}",
                "median_depth": f"{float(np.median(depths)):.1f}",
                "autosomal_median_depth": f"{auto_med:.1f}",
                "reason": rules.s("uninformative_none_expected").format(basis=place.basis),
            })
            uninformative[-1].update(mate_measured)
            continue
        if frac_cov < args.min_covered_bins:
            # A homozygous deletion is also empty, and CDKN2A/B is the case
            # that matters most. The two are separable only against a
            # reference: an unenriched region is empty in every sample, a
            # deleted one is empty in this sample alone. With no reference the
            # region is reported as uninformative and the ambiguity is stated,
            # rather than guessed either way.
            ref_cov = None
            if ref:
                rv = [ref.get((chrom, int(pp))) for pp in pos]
                rv = [x for x in rv if x is not None]
                if rv:
                    ref_cov = float(np.mean(
                        np.array(rv) >= args.min_covered_fraction))
            if ref_cov is not None and ref_cov >= args.min_covered_bins:
                # Covered in the reference, empty here: a real loss.
                med = -args.homdel_log2 - chrom_base.get(chrom, 0.0)
                gene_rows.append({
                    "sample": args.sample, "region": name, "chrom": chrom,
                    "start": int(pos.min()),
                    "end": int(pos.max() + args.binsize),
                    "n_bins": len(l2),
                    "median_log2": f"{med:.3f}",
                    "log2_vs_panel": f"{med:.3f}",
                    "chrom_baseline": f"{chrom_base.get(chrom, 0.0):.3f}",
                    "ratio": "0.000", "copy_number": "0.00",
                    "call": "HOMOZYGOUS_LOSS",
                    "n_reference_samples": str(len(references)),
                })
                if place is not None:
                    gene_rows[-1].update(place.cells(rules))
                if rules:
                    # With a rules table the row holds what was measured, as
                    # every other row does: the level of the region's bins
                    # (a bin without reads is taken at the floor of the
                    # logarithm), not a value fixed beforehand.
                    raw = float(np.median(l2))
                    level = raw - chrom_base.get(chrom, 0.0)
                    # The call is that of cover, which needs no share; the
                    # level is given only where the depth can be read.
                    gene_rows[-1].update(place.level_cells({
                        "median_log2": f"{level:.3f}",
                        "log2_vs_panel": f"{raw:.3f}",
                        "ratio": f"{2 ** level:.3f}",
                        "copy_number": place.copy_number(rules, cn_from_log2(level, args.purity)),
                    }))
                    gene_rows[-1].update(measured)
                continue
            uninformative.append({
                "sample": args.sample, "region": name, "chrom": chrom,
                "n_bins": len(l2),
                "frac_bins_covered": f"{frac_cov:.3f}",
                "median_depth": f"{float(np.median(depths)):.1f}",
                "autosomal_median_depth": f"{auto_med:.1f}",
                "reason": ("empty here and in the reference, so unenriched"
                           if ref else
                           "too little of the region reached on-target depth. "
                           "Without a reference an unenriched region and a "
                           "homozygous deletion are indistinguishable"),
            })
            uninformative[-1].update(mate_measured)
            continue

        raw_med = float(np.median(l2))
        base = chrom_base.get(chrom, 0.0)
        med = raw_med - base
        gene_rows.append({
            "sample": args.sample, "region": name, "chrom": chrom,
            "start": int(pos.min()), "end": int(pos.max() + args.binsize),
            "n_bins": len(l2),
            "median_log2": f"{med:.3f}",
            "log2_vs_panel": f"{raw_med:.3f}",
            "chrom_baseline": f"{base:.3f}",
            "ratio": f"{2 ** med:.3f}",
            "copy_number": f"{cn_from_log2(med, args.purity):.2f}",
            "call": ("LOSS" if med <= -args.threshold else
                     "GAIN" if med >= args.threshold else "NEUTRAL"),
            "n_reference_samples": str(len(references)),
        })
        if place is not None:
            gene_rows[-1].update(place.cells(rules))
            gene_rows[-1]["copy_number"] = place.copy_number(rules, cn_from_log2(med, args.purity))
            gene_rows[-1].update(measured)
            if place.unread:
                # The copies are known and the share of their reads that
                # reached the alignment is not: the row holds what was
                # measured, and no level, ratio, copies or call.
                gene_rows[-1].update(place.level_cells(
                    {k: "" for k in ("median_log2", "log2_vs_panel", "ratio", "copy_number", "call")}))
        # Segment threshold is the larger of the global floor and this
        # gene's own scatter, so a noisy region has to clear a higher bar.
        seg_exons = []
        for tok in exon_tokens(name):
            seg_exons.extend(plot_exons.get(tok, []))
        if rules:
            # With a rules table the segments are described, not filtered:
            # none is dropped for where its edges fall.
            mate_values, mate_covered = gene_cnv_describe.run_mate_values(
                mates, mate_medians, chrom, pos, args.min_covered_fraction)
            seg_rows.extend(gene_cnv_describe.region_segments(
                rules,
                gene_cnv_describe.Region(args.sample, name, chrom, pos, l2, l2r,
                                         gene_cnv_describe.region_transcripts(
                                             transcripts, exon_tokens(name), int(pos.min()),
                                             int(pos.max()) + args.binsize),
                                         depths >= auto_med * args.min_covered_fraction,
                                         mate_values, mate_covered, place.copies),
                gene_cnv_describe.Scan(args.seg_z, args.threshold, args.min_bins,
                                       args.binsize, args.purity, args.exon_edge_tol),
                # the copies of a segment, counted from those expected at its region
                lambda log2, purity, place=place: (
                    cn_from_log2(log2, purity) * place.number / 2.0 if place.number
                    else rules.s("copies_not_stated"))))
        for s, e, sl2, nb in ([] if rules else
                              segment(l2r, pos, args.seg_z, args.threshold,
                                      args.min_bins, args.binsize)):
            ok, why = exon_supported(seg_exons, s, e + args.binsize,
                                     args.exon_edge_tol)
            if not ok and not args.keep_unsupported_segments:
                n_exon_filtered += 1
                continue
            if nb == len(l2):
                continue        # whole-region shift, already in the gene row
            seg_rows.append({
                "sample": args.sample, "region": name, "chrom": chrom,
                "start": s, "end": e + args.binsize, "n_bins": nb,
                "span_bp": e + args.binsize - s,
                "median_log2": f"{sl2:.3f}",
                "copy_number": f"{cn_from_log2(sl2, args.purity):.2f}",
                "call": "LOSS" if sl2 < 0 else "GAIN",
                "exons": exon_span(seg_exons, s, e + args.binsize),
                "exon_support": why or "edges align to exon boundaries",
                "note": "intragenic; confirm against the alignment",
            })

    args.out_prefix.parent.mkdir(parents=True, exist_ok=True)
    gpath = Path(f"{args.out_prefix}.gene_cnv.tsv")
    spath = Path(f"{args.out_prefix}.gene_cnv_segments.tsv")
    for path, rows, cols in (
        (gpath, gene_rows, ["sample", "region", "chrom", "start", "end",
                            "n_bins", "median_log2", "log2_vs_panel",
                            "chrom_baseline", "ratio", "copy_number",
                            "call", "n_reference_samples"]),
        (spath, seg_rows, ["sample", "region", "chrom", "start", "end", "n_bins",
                           "span_bp", "median_log2", "copy_number", "call",
                           "exons", "exon_support", "note"]),
    ):
        with open(path, "w", newline="") as fh:
            # With a rules table the rows of the segments hold more than
            # these columns; the table is then written once more, in full.
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t",
                               lineterminator="\n", extrasaction="ignore")
            w.writeheader(); w.writerows(rows)

    if uninformative:
        upath = Path(f"{args.out_prefix}.gene_cnv_uninformative.tsv")
        with open(upath, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(uninformative[0].keys()),
                               delimiter="\t", lineterminator="\n")
            w.writeheader(); w.writerows(uninformative)
        sys.stderr.write(
            f"  {len(uninformative)} region(s) uninformative -> {upath}\n")
        for u in uninformative:
            sys.stderr.write(f"    {u['region']:<22} "
                             f"{float(u['frac_bins_covered'])*100:5.1f}% of bins covered, "
                             f"median depth {u['median_depth']}x\n")

    cpath = Path(f"{args.out_prefix}.chrom_cnv.tsv")
    with open(cpath, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["sample", "chrom", "n_regions",
                                           "median_log2", "copy_number", "call",
                                           "used_as_baseline"],
                           # With a rules table the rows hold more than these
                           # columns; the table is then written once more, in full.
                           delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader(); w.writerows(chrom_rows)

    if rules:
        # The same rows once more, with the statement of the reference at the
        # head of every table and in two columns, and the per-bin table.
        reference = gene_cnv_describe.Reference(rules, args.reference_kind,
                                                len(references), bool(ref))
        facts = [
            f"autosomal on-target median depth {auto_med:.1f}; depth of chrX against the "
            f"autosomes {xr:.2f}, in the reference {ref_xr:.2f}",
            f"bins of {args.binsize} bp; reads of mapping quality {args.min_mapq} or more; "
            f"a bin counts as covered at {args.min_covered_fraction} of the autosomal median; "
            f"a region is read where at least {args.min_covered_bins} of its bins are covered; "
            f"a bin without reads is taken at {gene_cnv_describe.DEPTH_FLOOR}x before the logarithm",
            f"call_gene_cnv.py {__version__}; rules table "
            f"{gene_cnv_describe.rules_identity(args.rules_table)}",
            expected.statement(),
            ("exons numbered on the transcripts of "
             f"{gene_cnv_describe.rules_identity(args.reference_transcripts)}"
             if args.reference_transcripts else
             "no table of reference transcripts: exons numbered on the longest "
             "transcript of the annotation"),
        ]
        gene_cnv_describe.write_tables(args.out_prefix, rules, reference, facts,
                                       chrom_rows, gene_rows, seg_rows, uninformative)
        bpath = Path(f"{args.out_prefix}.gene_cnv_bins.tsv.gz")
        n_bins = gene_cnv_describe.write_bins(
            bpath, rules, reference, facts, by_region, smp["bins"], auto_med,
            args.min_covered_fraction, args.binsize, ref, mates, mate_medians,
            {name: p.unread for name, p in places.items() if p.unread})
        sys.stderr.write(f"  {reference.statement}\n  {n_bins:,} bins -> {bpath}\n"
                         f"  {gene_cnv_describe.segment_counts(rules, seg_rows)}\n")
    for r in chrom_rows:
        if r["call"] != "NEUTRAL":
            sys.stderr.write(f"    {r['chrom']:<22} {r['call']:<8} "
                             f"log2 {r['median_log2']:>7}  CN {r['copy_number']} "
                             f"({r['n_regions']} regions)\n")

    if n_exon_filtered:
        sys.stderr.write(
            f"  {n_exon_filtered} segment(s) dropped: edges did not align to "
            f"exon boundaries\n")

    n_called = sum(1 for r in gene_rows if r["call"] != "NEUTRAL")
    sys.stderr.write(
        f"{args.sample}: {len(gene_rows)} regions, {n_called} non-neutral, "
        f"{len(seg_rows)} intragenic segment(s)\n  {gpath}\n  {spath}\n")
    for r in gene_rows:
        if r["call"] != "NEUTRAL":
            sys.stderr.write(f"    {r['region']:<22} {r['call']:<8} "
                             f"log2 {r['median_log2']:>7}  CN {r['copy_number']}\n")
    for r in seg_rows:
        sys.stderr.write(f"    {r['region']:<22} {r['call']:<8} "
                         f"{r['span_bp']:>8,} bp  log2 {r['median_log2']}\n")

    # Plots.
    want = {g.strip().upper() for g in args.plot_genes.split(",") if g.strip()}
    if want and "NONE" not in want:
        try:
            import matplotlib
            matplotlib.use("Agg")
            from matplotlib import pyplot as plt
        except ImportError:
            sys.stderr.write("matplotlib unavailable; skipping plots\n")
            return 0
        called = {r["region"].upper() for r in gene_rows if r["call"] != "NEUTRAL"}
        called |= {r["region"].upper() for r in seg_rows}
        uninf = {u["region"].upper() for u in uninformative}
        exons = plot_exons
        pdir = Path(f"{args.out_prefix}.gene_cnv_plots")
        pdir.mkdir(parents=True, exist_ok=True)
        n = 0
        for name, vals in sorted(by_region.items()):
            u = name.upper()
            if not ("ALL" in want or (u in want)
                    or ("CALLED" in want and u in called)):
                continue
            vals.sort(key=lambda v: (v[0], v[1]))
            chrom = vals[0][0]
            pos = np.array([v[1] for v in vals]) / 1e6
            l2 = np.array([v[2] for v in vals])
            plt.figure(figsize=(9, 3.5), dpi=150)
            plt.axhline(0, color="#999", lw=0.8)
            for y, c in ((-1.0, "#c00"), (0.585, "#06c")):
                plt.axhline(y, color=c, lw=0.6, ls=":")
            plt.scatter(pos, l2, s=6,
                        c=["#c00" if v <= -args.threshold else
                           "#06c" if v >= args.threshold else "#888" for v in l2])
            # Exon track along the bottom, every exon numbered. Labels run
            # vertically because exons are often only a few hundred bases wide
            # on a whole-gene axis, so horizontal text would overlap and be
            # dropped exactly where the exons are densest.
            ex = []
            for tok in exon_tokens(name):
                ex.extend(exons.get(tok, []))
            drawn = []
            if rules:
                # The exons that the table of segments numbers, and their transcripts.
                drawn = [t for t in gene_cnv_describe.region_transcripts(
                    transcripts, exon_tokens(name), int(vals[0][1]),
                    int(vals[-1][1]) + args.binsize) if t.exons]
                ex = [x for t in drawn for x in t.exons]
            if ex:
                for s_, e_, num in ex:
                    plt.gca().add_patch(plt.Rectangle(
                        (s_ / 1e6, -2.86), max((e_ - s_) / 1e6, 0.0006), 0.16,
                        facecolor="#556677", edgecolor="none", zorder=3))
                    plt.text((s_ + e_) / 2e6, -2.96, str(num), fontsize=4.5,
                             ha="center", va="top", rotation=90,
                             color="#556677", clip_on=False)
            plt.ylim(-3.55, 2.2)
            plt.ylabel("log2 ratio")
            plt.xlabel(f"{chrom} (Mb)" + ("; exons of " + ", ".join(t.accession for t in drawn)
                                          if drawn else ""))
            sub = "  [uninformative]" if u in uninf else ""
            if not sub and name in places and places[name].unread:
                sub = f"  [{rules.s('plot_not_assessed')}]"
            plt.title(f"{args.sample}  {name}{sub}", fontsize=10)
            plt.tight_layout()
            plt.savefig(pdir / f"{args.sample}.{name.replace('/', '_')}.png")
            plt.close()
            n += 1
        sys.stderr.write(f"  {n} plot(s) -> {pdir}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
