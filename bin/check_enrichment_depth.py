#!/usr/bin/env python3
"""
check_enrichment_depth.py

Checks, from the reads themselves, which release of the MinKNOW target BED a
sample was enriched with, and stops when that contradicts what the sample
sheet declares.

Why
---
The MinKNOW target file has the same name at rev 5.1 and rev 5.2 of
aWGS_AL_v2. A run started with the rev 5.1 file looks normal and silently
lacks enrichment of the intervals rev 5.2 added; no reanalysis recovers a
read that was rejected in real time. The sample sheet declares the checksum
of the file that was loaded, but that is a transcription from a worksheet.
Adaptive sampling leaves a signature that cannot be mis-transcribed: an
interval that was in the target BED is read at panel depth, one that was not
is read at the depth of rejected reads.

Method
------
Mean depth is measured, with samtools bedcov, over three sets of intervals:

  added      the intervals rev 5.2 added (--added-bed);
  panel      the other intervals of the panel (--panel-bed minus the above)
             of comparable length: from half the shortest added interval to
             twice the longest (--size-tolerance). Like is compared with
             like because depth ramps up from the edge of an enriched
             interval over about one read length, so a short interval has a
             lower mean than a long one at the same plateau;
  off_panel  windows of the genome far from every panel interval and outside
             centromeric satellite (--censat-bed): the depth rejected reads
             leave behind.

A panel whose target BED has had one release has no such intervals. With
--no-added-intervals the whole panel stands in the place of the comparison:

  ratio_off <= --not-enriched-max      the panel was enriched
  ratio_off >= --enriched-min          it was not: the panel is read no
                                       deeper than the genome outside it
  indeterminate in between

ratio_added and its depth read "not applicable" then, and n_added is 0. This tells a
sample that was enriched for the panel from one that was not. It does not
tell two panels that share most of their intervals apart: that rests on the
declared checksum and on the run report.

Contigs named in --exclude-contigs (the sex chromosomes by default, whose
depth depends on the patient's sex) are left out of all three. Each set is
summarised by the median of its intervals' mean depths, which one amplified
or deleted interval does not move.

  ratio_added = median(added) / median(panel)
  ratio_off   = median(off_panel) / median(panel)

  ratio_added >= --enriched-min        the added intervals were enriched
  ratio_added <= --not-enriched-max    they were not
  indeterminate when ratio_added lies in between; when median(panel) is
  below --min-panel-depth; or when ratio_off itself is above
  --not-enriched-max, because a run that enriched so weakly leaves no
  room between "enriched" and "background" for the thresholds to work in.

Outcome
-------
--expect states what the declared checksum implies: 'enriched' for a rev 5.2
BED, 'not_enriched' for the rev 5.1 BED. If the measurement says the
opposite, the script writes its table, prints both the declared checksum and
the measured ratio, and exits 3, which stops the pipeline. An indeterminate
measurement is recorded as a warning and exits 0. Without --expect the
script only measures.

The BEDs are chr-named. When the BAM is aligned to the NC-named reference,
as MinKNOW's own BAMs are, --contig-map translates them.

A BAM that cannot be measured (not aligned, not indexed, or aligned to
another reference) is an error, unless --allow-unusable-input is given: then
the summary says 'input_not_usable' with the reason and the exit status is
0, so that the pipeline can repeat the check on its own alignment.

Usage
-----
  check_enrichment_depth.py \\
      --bam /path/to/bam_pass_or_file.bam \\
      --panel-bed assets/aWGS_AL_v2_t2t_chr.bed \\
      --added-bed assets/aWGS_AL_v2_rev52_added_intervals_chr.bed \\
      --censat-bed assets/chm13v2.0_censat.bed \\
      --contig-map assets/chm13v2.0_chr2nc.tsv \\
      --enriched-min 0.5 --not-enriched-max 0.2 \\
      --declared-md5 07636853 --expect enriched \\
      --sample SAMPLE --out SAMPLE.enrichment_depth.tsv
"""

from __future__ import annotations

import argparse
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

__version__ = "0.2.0"

EXIT_CONTRADICTION = 3
NOT_APPLICABLE = "not applicable"

SUMMARY_COLUMNS = [
    "sample", "declared_md5", "expected", "measured", "agreement",
    "ratio_added", "ratio_off_panel", "median_depth_added",
    "median_depth_panel", "median_depth_panel_other_size",
    "median_depth_off_panel", "n_added", "n_panel", "n_off_panel",
    "size_range_bp", "enriched_min", "not_enriched_max", "n_bam", "note",
]


class Unusable(Exception):
    """The BAM cannot be measured; says why."""


def die(msg: str, code: int = 1):
    sys.stderr.write(f"check_enrichment_depth: ERROR: {msg}\n")
    sys.exit(code)


def read_bed(path: Path):
    rows = []
    with open(path) as fh:
        for line in fh:
            if not line.strip() or line.startswith(("#", "track", "browser")):
                continue
            f = line.rstrip("\n").split("\t")
            rows.append((f[0], int(f[1]), int(f[2]),
                         f[3] if len(f) > 3 else f"{f[0]}:{f[1]}-{f[2]}"))
    if not rows:
        die(f"no intervals in {path}")
    return rows


def list_bams(inputs):
    """Each input is a BAM or a folder of BAMs. Every BAM must be indexed.

    A folder may hold the BAMs directly or one level down: Nextflow stages a
    MinKNOW folder as a link inside the task's input folder. Links are
    resolved, so an index beside the real file is found.
    """
    bams = []
    for p in inputs:
        p = Path(p)
        if p.is_dir():
            found = sorted(p.glob("*.bam")) or sorted(p.glob("*/*.bam"))
            if not found:
                raise Unusable(f"no *.bam in folder {p.name}")
            bams.extend(b.resolve() for b in found)
        elif p.is_file():
            bams.append(p.resolve())
        else:
            die(f"not a BAM or a folder: {p}")  # a wrong path, not a property of the data
    missing = [b for b in bams
               if not (Path(str(b) + ".bai").exists()
                       or Path(str(b) + ".csi").exists()
                       or b.with_suffix(".bai").exists())]
    if missing:
        raise Unusable(f"{len(missing)} of {len(bams)} BAM file(s) have no "
                       f"index; bedcov needs one")
    return bams


def header_contigs(samtools: str, bam: Path):
    out = subprocess.run([samtools, "view", "-H", str(bam)],
                         capture_output=True, text=True)
    if out.returncode != 0:
        die(f"samtools view -H failed on {bam.name}: {out.stderr.strip()}")
    contigs = {}
    for line in out.stdout.splitlines():
        if line.startswith("@SQ"):
            tags = dict(t.split(":", 1) for t in line.split("\t")[1:] if ":" in t)
            contigs[tags["SN"]] = int(tags["LN"])
    if not contigs:
        raise Unusable("the BAM header has no @SQ line: not an aligned BAM")
    return contigs


def naming(rows, contigs, contig_map, what):
    """Return {bed contig: bam contig} for the contigs of `rows`."""
    names = {r[0] for r in rows}
    if names <= set(contigs):
        return {n: n for n in names}
    mapped = {n: contig_map.get(n) for n in names}
    if all(m in contigs for m in mapped.values()):
        return mapped
    absent = sorted(n for n in names
                    if n not in contigs and contig_map.get(n) not in contigs)
    raise Unusable(f"{what}: {len(absent)} contig(s) are not in the BAM "
                   f"header, with or without --contig-map (first: "
                   f"{absent[0]}); the BAM is aligned to a different "
                   f"reference than the BEDs describe")


def overlaps(index, chrom, start, end):
    return any(s < end and start < e for s, e in index.get(chrom, ()))


def by_chrom(rows):
    idx = {}
    for c, s, e, _ in rows:
        idx.setdefault(c, []).append((s, e))
    return idx


def off_panel_windows(lengths, panel, censat, window, clearance, wanted,
                      excluded):
    """Evenly spaced windows clear of the panel and of centromeric satellite.

    Deterministic: every contig is tiled from position 0, the tiles that
    qualify are kept in genome order, and every k-th is taken.
    """
    pidx = by_chrom(panel)
    cidx = by_chrom(censat)
    keep = []
    for chrom in sorted(lengths, key=lambda c: (len(c), c)):
        if chrom in excluded:
            continue
        for start in range(0, lengths[chrom] - window + 1, window):
            end = start + window
            if overlaps(pidx, chrom, start - clearance, end + clearance):
                continue
            if overlaps(cidx, chrom, start, end):
                continue
            keep.append((chrom, start, end, f"off_{chrom}_{start}"))
    if len(keep) < wanted:
        return keep
    step = len(keep) / wanted
    return [keep[int(i * step)] for i in range(wanted)]


def bedcov(samtools: str, bed: Path, bam: Path, min_mapq: int):
    cmd = [samtools, "bedcov", "-Q", str(min_mapq), str(bed), str(bam)]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"samtools bedcov failed on {bam.name}: "
                           f"{out.stderr.strip()[:300]}")
    return [int(line.split("\t")[-1]) for line in out.stdout.splitlines()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bam", required=True, nargs="+",
                    help="Aligned, indexed BAM file(s) and/or folder(s) of them.")
    ap.add_argument("--panel-bed", required=True, type=Path,
                    help="Current release of the panel, merged intervals, chr-named.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--added-bed", type=Path,
                       help="The intervals the current release added, chr-named.")
    group.add_argument("--no-added-intervals", action="store_true",
                       help="The panel has one release: compare the panel with "
                            "the genome outside it.")
    ap.add_argument("--censat-bed", type=Path,
                    help="Centromeric satellite annotation, chr-named. "
                         "Off-panel windows avoid it.")
    ap.add_argument("--contig-map", type=Path,
                    help="Two columns, chr name and NC name, for BAMs aligned "
                         "to the NC-named reference.")
    ap.add_argument("--exclude-contigs", default="chrX,chrY,chrM",
                    help="Contigs left out of every set [chrX,chrY,chrM].")
    ap.add_argument("--enriched-min", required=True, type=float,
                    help="ratio_added at or above this: enriched.")
    ap.add_argument("--not-enriched-max", required=True, type=float,
                    help="ratio_added at or below this: not enriched.")
    ap.add_argument("--min-panel-depth", type=float, default=2.0,
                    help="Below this median panel depth the result is "
                         "indeterminate [2.0].")
    ap.add_argument("--size-tolerance", type=float, default=2.0,
                    help="Panel intervals are compared when their length is "
                         "between the shortest added interval divided by "
                         "this and the longest multiplied by it [2.0].")
    ap.add_argument("--off-window", type=int, default=100_000)
    ap.add_argument("--off-clearance", type=int, default=1_000_000,
                    help="Minimum distance of an off-panel window from any "
                         "panel interval [1,000,000].")
    ap.add_argument("--off-windows", type=int, default=300,
                    help="Number of off-panel windows [300].")
    ap.add_argument("--min-mapq", type=int, default=0)
    ap.add_argument("--declared-md5", default="",
                    help="Checksum declared on the sample sheet; reported only.")
    ap.add_argument("--expect", choices=["enriched", "not_enriched"],
                    help="What the declared checksum implies for the added "
                         "intervals. A measurement to the contrary exits "
                         f"{EXIT_CONTRADICTION}.")
    ap.add_argument("--allow-unusable-input", action="store_true",
                    help="A BAM that is not aligned, not indexed or on another "
                         "reference is reported as 'input_not_usable' with "
                         "exit 0 instead of being an error.")
    ap.add_argument("--sample", default="sample")
    ap.add_argument("--samtools", default="samtools")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True, type=Path,
                    help="One-row summary table.")
    ap.add_argument("--per-interval", type=Path,
                    help="Optional table of every interval's mean depth.")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    if not 0 < args.not_enriched_max < args.enriched_min:
        die("--not-enriched-max must be above 0 and below --enriched-min")

    excluded = {c for c in args.exclude_contigs.split(",") if c}
    panel = read_bed(args.panel_bed)
    added = read_bed(args.added_bed) if args.added_bed else []
    censat = read_bed(args.censat_bed) if args.censat_bed else []
    contig_map = {}
    if args.contig_map:
        for line in open(args.contig_map):
            if line.strip() and not line.startswith("#"):
                a, b = line.split()[:2]
                contig_map[a] = b

    added_keys = {(c, s, e) for c, s, e, _ in added}
    stray = [r for r in added if (r[0], r[1], r[2]) not in
             {(c, s, e) for c, s, e, _ in panel}]
    if stray:
        die(f"{len(stray)} interval(s) of --added-bed are not intervals of "
            f"--panel-bed (first: {stray[0][3]}); the two files are not of "
            f"the same release")
    lengths_added = [e - s for c, s, e, _ in added if c not in excluded]
    if added and not lengths_added:
        die("every added interval is on an excluded contig")
    if added:
        lo = int(min(lengths_added) / args.size_tolerance)
        hi = int(max(lengths_added) * args.size_tolerance)
    else:                                   # every interval of the panel
        lengths_panel = [e - s for c, s, e, _ in panel if c not in excluded]
        if not lengths_panel:
            die("every panel interval is on an excluded contig")
        lo, hi = min(lengths_panel), max(lengths_panel)

    try:
        bams = list_bams(args.bam)
        contigs = header_contigs(args.samtools, bams[0])
        name_of = naming(panel, contigs, contig_map, "--panel-bed")
    except Unusable as exc:
        if not args.allow_unusable_input:
            die(str(exc))
        with open(args.out, "w") as fh:
            fh.write("\t".join(SUMMARY_COLUMNS) + "\n")
            row = dict.fromkeys(SUMMARY_COLUMNS, "")
            row.update(sample=args.sample, declared_md5=args.declared_md5,
                       expected=args.expect or "", measured="input_not_usable",
                       agreement="not_checked", note=str(exc))
            fh.write("\t".join(str(row[k]) for k in SUMMARY_COLUMNS) + "\n")
        sys.stderr.write(f"{args.sample}: input not usable for the depth "
                         f"check: {exc}\n")
        return 0
    # Off-panel windows are tiled over the contigs that carry the panel, so
    # decoy and alternate contigs never enter. Lengths come from the BAM.
    lengths = {c: contigs[name_of[c]] for c in name_of}

    sets = []   # (class, chrom, start, end, name)
    for c, s, e, n in panel:
        if c in excluded:
            continue
        if (c, s, e) in added_keys:
            sets.append(("added", c, s, e, n))
        elif lo <= e - s <= hi:
            sets.append(("panel", c, s, e, n))
        else:
            sets.append(("panel_other_size", c, s, e, n))
    off = off_panel_windows(lengths, panel, censat, args.off_window,
                            args.off_clearance, args.off_windows, excluded)
    sets.extend(("off_panel", c, s, e, n) for c, s, e, n in off)

    with tempfile.TemporaryDirectory() as tmp:
        bed = Path(tmp) / "sets.bed"
        with open(bed, "w") as fh:
            for _, c, s, e, n in sets:
                fh.write(f"{name_of[c]}\t{s}\t{e}\t{n}\n")
        sums = [0] * len(sets)
        try:
            with ThreadPoolExecutor(max_workers=max(1, args.threads)) as pool:
                for res in pool.map(
                        lambda b: bedcov(args.samtools, bed, b, args.min_mapq),
                        bams):
                    if len(res) != len(sets):
                        die("samtools bedcov returned a different number of "
                            "rows than the BED holds")
                    for i, v in enumerate(res):
                        sums[i] += v
        except RuntimeError as exc:
            die(str(exc))

    depth = [sm / (e - s) for sm, (_, _, s, e, _) in zip(sums, sets)]
    by_class = {}
    for d, (cls, *_rest) in zip(depth, sets):
        by_class.setdefault(cls, []).append(d)

    def med(cls):
        vals = by_class.get(cls, [])
        return statistics.median(vals) if vals else float("nan")

    m_added, m_panel, m_off = med("added"), med("panel"), med("off_panel")
    m_other = med("panel_other_size")
    if not by_class.get("panel"):
        die("no panel interval in the size range of the added ones; nothing "
            "to compare with")
    ratio_added = m_added / m_panel if m_panel > 0 else float("nan")
    ratio_off = m_off / m_panel if m_panel > 0 else float("nan")

    if m_panel < args.min_panel_depth or (added and ratio_added != ratio_added):
        verdict = "indeterminate"
        why = (f"median panel depth {m_panel:.2f} is below "
               f"{args.min_panel_depth:g}")
    elif not added and ratio_off >= args.enriched_min:
        verdict, why = "not_enriched", ""
    elif ratio_off > args.not_enriched_max and not added:
        verdict = "indeterminate"
        why = (f"off-panel depth is {ratio_off:.3f} of panel depth, between "
               f"{args.not_enriched_max:g} and {args.enriched_min:g}")
    elif not added:
        verdict, why = "enriched", ""
    elif ratio_off > args.not_enriched_max:
        verdict = "indeterminate"
        why = (f"off-panel depth is {ratio_off:.3f} of panel depth, above "
               f"{args.not_enriched_max:g}: enrichment too weak for the "
               f"depth pattern to tell the releases apart")
    elif ratio_added >= args.enriched_min:
        verdict, why = "enriched", ""
    elif ratio_added <= args.not_enriched_max:
        verdict, why = "not_enriched", ""
    else:
        verdict = "indeterminate"
        why = (f"ratio {ratio_added:.3f} lies between "
               f"{args.not_enriched_max:g} and {args.enriched_min:g}")

    if args.expect is None:
        agreement = "not_checked"
    elif verdict == "indeterminate":
        agreement = "indeterminate"
    elif verdict == args.expect:
        agreement = "agrees"
    else:
        agreement = "CONTRADICTS"

    cols = [
        ("sample", args.sample),
        ("declared_md5", args.declared_md5),
        ("expected", args.expect or ""),
        ("measured", verdict),
        ("agreement", agreement),
        ("ratio_added", f"{ratio_added:.4f}" if added else NOT_APPLICABLE),
        ("ratio_off_panel", f"{ratio_off:.4f}"),
        ("median_depth_added", f"{m_added:.2f}" if added else NOT_APPLICABLE),
        ("median_depth_panel", f"{m_panel:.2f}"),
        ("median_depth_panel_other_size", f"{m_other:.2f}" if added else NOT_APPLICABLE),
        ("median_depth_off_panel", f"{m_off:.3f}"),
        ("n_added", len(by_class.get("added", []))),
        ("n_panel", len(by_class.get("panel", []))),
        ("n_off_panel", len(by_class.get("off_panel", []))),
        ("size_range_bp", f"{lo}-{hi}"),
        ("enriched_min", f"{args.enriched_min:g}"),
        ("not_enriched_max", f"{args.not_enriched_max:g}"),
        ("n_bam", len(bams)),
        ("note", why),
    ]
    assert [k for k, _ in cols] == SUMMARY_COLUMNS
    with open(args.out, "w") as fh:
        fh.write("\t".join(k for k, _ in cols) + "\n")
        fh.write("\t".join(str(v) for _, v in cols) + "\n")
    if args.per_interval:
        with open(args.per_interval, "w") as fh:
            fh.write("class\tchrom\tstart\tend\tname\tlength\tmean_depth\n")
            for d, (cls, c, s, e, n) in zip(depth, sets):
                fh.write(f"{cls}\t{c}\t{s}\t{e}\t{n}\t{e - s}\t{d:.3f}\n")

    sys.stderr.write(
        f"{args.sample}: " + (f"added intervals {m_added:.2f}x, size-matched "
                              if added else "") +
        f"panel {m_panel:.2f}x, off-panel {m_off:.3f}x; " +
        (f"ratio_added {ratio_added:.3f}, " if added else "") +
        f"ratio_off_panel {ratio_off:.3f}; measured "
        f"{verdict}" + (f" ({why})" if why else "") + "\n")

    if agreement == "CONTRADICTS" and not added:
        sys.stderr.write(
            f"check_enrichment_depth: ERROR: {args.sample}: the sample sheet "
            f"declares enrichment BED {args.declared_md5 or '(none)'}. The "
            f"reads say the panel was not enriched: the genome outside it is "
            f"read at {ratio_off:.3f} of the depth of the panel. Check the "
            f"BED that was loaded in MinKNOW against the run worksheet and "
            f"correct the sample sheet.\n")
        return EXIT_CONTRADICTION
    if agreement == "CONTRADICTS":
        sys.stderr.write(
            f"check_enrichment_depth: ERROR: {args.sample}: the sample sheet "
            f"declares enrichment BED {args.declared_md5 or '(none)'}, which "
            f"implies the intervals added at the current release were "
            f"{args.expect.replace('_', ' ')}. The reads say they were "
            f"{verdict.replace('_', ' ')}: depth over those intervals is "
            f"{ratio_added:.3f} of the depth over the rest of the panel "
            f"(off-panel background {ratio_off:.3f}). Check the BED that was "
            f"loaded in MinKNOW against the run worksheet and correct the "
            f"sample sheet.\n")
        return EXIT_CONTRADICTION
    if agreement == "indeterminate":
        sys.stderr.write(
            f"check_enrichment_depth: WARNING: {args.sample}: the depth "
            f"pattern neither confirms nor contradicts the declared "
            f"enrichment BED ({why}).\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
