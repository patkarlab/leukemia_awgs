#!/usr/bin/env python3
"""
test_enrichment_depth.py

Tests bin/check_enrichment_depth.py, the gate that compares the enrichment
BED a sample sheet declares with the depth pattern in the reads.

No patient data. Each case builds a small BAM from scratch: a made-up genome
of three 8 Mb contigs and a sex contig, a made-up panel, reads tiled at a
chosen depth over the panel, over the "added" intervals and over everything
else. What adaptive sampling does to depth is reproduced directly, so each
outcome of the gate can be provoked on purpose.

Cases
-----
  1. added intervals at panel depth, sheet says rev 5.2       agrees
  2. added intervals at background, sheet says rev 5.1        agrees
  3. added intervals at background, sheet says rev 5.2        exit 3
  4. added intervals at panel depth, sheet says rev 5.1       exit 3
  5. added intervals half-way                                 indeterminate
  6. too little depth                                         indeterminate
  7. weak enrichment (background 0.6 of panel)                indeterminate,
     where the plain thresholds would have said "enriched"
  8. BAM on NC-style contig names, BEDs chr-named             as case 1
  9. the same reads split over two BAM files in a folder      as case 1
 10. BAM without an index, BAM without alignments             error, or
     'input_not_usable' with --allow-unusable-input
 11. --added-bed that is not part of --panel-bed              error
 12. the sex contig is left out of every set
 13. no added intervals (a panel with one release of its target BED): the
     panel against the genome outside it: enriched, not enriched (exit 3),
     too little depth, in between

Needs samtools: --samtools, or $SAMTOOLS, or samtools on PATH.

Usage
-----
    python3 tests/test_enrichment_depth.py [--samtools /path/to/samtools]
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "check_enrichment_depth.py"

FAILURES = []
PASSES = 0

READ = 2000
CONTIGS = [("chr1", 8_000_000), ("chr2", 8_000_000), ("chr3", 8_000_000),
           ("chrX", 4_000_000)]
NC = {"chr1": "NC_900001.1", "chr2": "NC_900002.1", "chr3": "NC_900003.1",
      "chrX": "NC_900023.1"}
# Per autosome: five 80 kb intervals and one 1 Mb interval that every release
# has, and two 70 kb intervals that the current release added.
OLD = [(1_000_000, 1_080_000), (1_200_000, 1_280_000), (1_400_000, 1_480_000),
       (5_000_000, 5_080_000), (5_200_000, 5_280_000), (3_000_000, 4_000_000)]
ADDED = [(6_000_000, 6_070_000), (6_200_000, 6_270_000)]
THRESHOLDS = ["--enriched-min", "0.5", "--not-enriched-max", "0.25"]


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}" + (f"\n        {detail}" if detail else ""))


def panel_rows():
    panel, added = [], []
    for chrom, _ in CONTIGS:
        for i, (s, e) in enumerate(OLD):
            panel.append((chrom, s, e, f"OLD{i}_{chrom}"))
        for i, (s, e) in enumerate(ADDED):
            row = (chrom, s, e, f"NEW{i}_{chrom}")
            panel.append(row)
            added.append(row)
    return sorted(panel), sorted(added)


def write_bed(path, rows):
    with open(path, "w") as fh:
        for c, s, e, n in rows:
            fh.write(f"{c}\t{s}\t{e}\t{n}\n")


def tile(start, end, depth):
    """Start positions of READ-long reads giving `depth` over [start, end)."""
    if depth <= 0:
        return []
    step = READ / depth
    out, pos = [], float(start - READ)
    while pos < end:
        out.append(max(0, int(pos)))
        pos += step
    return out


def make_bams(samtools, outdir, panel_depth, added_depth, background,
              names=None, parts=1, index=True, aligned=True):
    """Write `parts` BAM file(s) into outdir; return the folder."""
    outdir.mkdir(parents=True, exist_ok=True)
    names = names or {c: c for c, _ in CONTIGS}
    reads = []   # (contig index, pos)
    for ci, (chrom, length) in enumerate(CONTIGS):
        starts = [p for p in tile(READ, length - READ, background)]
        for s, e in OLD:
            starts += tile(s, e, panel_depth - background)
        for s, e in ADDED:
            starts += tile(s, e, added_depth - background)
        reads += [(ci, min(p, length - READ)) for p in starts]
    reads.sort()
    for part in range(parts):
        sam = outdir / f"part{part}.sam"
        with open(sam, "w") as fh:
            fh.write("@HD\tVN:1.6\tSO:coordinate\n")
            if aligned:
                for chrom, length in CONTIGS:
                    fh.write(f"@SQ\tSN:{names[chrom]}\tLN:{length}\n")
            for i, (ci, pos) in enumerate(reads):
                if i % parts != part:
                    continue
                if aligned:
                    fh.write(f"r{i}\t0\t{names[CONTIGS[ci][0]]}\t{pos + 1}\t60\t"
                             f"{READ}M\t*\t0\t0\t*\t*\n")
                elif i < 200:
                    fh.write(f"r{i}\t4\t*\t0\t0\t*\t*\t0\t0\tACGT\tIIII\n")
        bam = outdir / f"part{part}.bam"
        subprocess.run([samtools, "view", "-b", "-o", str(bam), str(sam)],
                       check=True, capture_output=True)
        sam.unlink()
        if index and aligned:
            subprocess.run([samtools, "index", str(bam)], check=True,
                           capture_output=True)
    return outdir


def run(samtools, bam, beds, tmp, expect=None, md5="", extra=(), tag="x"):
    out = tmp / f"{tag}.summary.tsv"
    per = tmp / f"{tag}.per_interval.tsv"
    cmd = [sys.executable, str(SCRIPT), "--bam", str(bam),
           "--panel-bed", str(beds["panel"]),
           *(["--added-bed", str(beds["added"])] if beds["added"] else ["--no-added-intervals"]),
           "--off-window", "50000", "--off-clearance", "300000",
           "--off-windows", "30", "--samtools", samtools, "--threads", "2",
           "--sample", tag, "--out", str(out), "--per-interval", str(per),
           *THRESHOLDS, *extra]
    if expect:
        cmd += ["--expect", expect, "--declared-md5", md5]
    r = subprocess.run(cmd, capture_output=True, text=True)
    row = {}
    if out.exists():
        with open(out) as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
            row = rows[0] if rows else {}
    return r, row, per


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--samtools",
                    default=os.environ.get("SAMTOOLS") or shutil.which("samtools"))
    args = ap.parse_args()
    if not args.samtools or not Path(args.samtools).exists():
        print("test_enrichment_depth: samtools not found; give --samtools",
              file=sys.stderr)
        return 1
    st = args.samtools

    with tempfile.TemporaryDirectory() as tmpname:
        tmp = Path(tmpname)
        panel, added = panel_rows()
        beds = {"panel": tmp / "panel.bed", "added": tmp / "added.bed"}
        write_bed(beds["panel"], panel)
        write_bed(beds["added"], added)
        cmap = tmp / "chr2nc.tsv"
        cmap.write_text("".join(f"{c}\t{n}\n" for c, n in NC.items()))

        print("building synthetic BAMs")
        enriched = make_bams(st, tmp / "enriched", 30, 30, 3)
        background = make_bams(st, tmp / "background", 30, 3, 3)
        halfway = make_bams(st, tmp / "halfway", 30, 11, 3)
        shallow = make_bams(st, tmp / "shallow", 1.5, 1.5, 0.15)
        weak = make_bams(st, tmp / "weak", 30, 18, 18)
        nc_named = make_bams(st, tmp / "nc", 30, 30, 3, names=NC)
        split = make_bams(st, tmp / "split", 30, 30, 3, parts=2)
        no_index = make_bams(st, tmp / "noindex", 30, 30, 3, index=False)
        unaligned = make_bams(st, tmp / "unaligned", 30, 30, 3, aligned=False)

        print("declared and measured agree")
        r, row, per = run(st, enriched, beds, tmp, "enriched", "07636853", tag="c1")
        check("1. enriched pattern, rev 5.2 declared: exit 0",
              r.returncode == 0, r.stderr[-300:])
        check("1. measured 'enriched', agreement 'agrees'",
              row.get("measured") == "enriched" and row.get("agreement") == "agrees",
              str(row))
        check("1. ratio_added near 1, ratio_off_panel near 0.1",
              0.9 < float(row.get("ratio_added", 0)) < 1.1
              and 0.07 < float(row.get("ratio_off_panel", 0)) < 0.13, str(row))
        check("1. six added and fifteen size-matched intervals; the 1 Mb ones apart",
              row.get("n_added") == "6" and row.get("n_panel") == "15", str(row))
        classes = {}
        with open(per) as fh:
            for x in csv.DictReader(fh, delimiter="\t"):
                classes.setdefault(x["class"], []).append(x)
        check("12. the sex contig is in no set",
              not any(x["chrom"] == "chrX" for v in classes.values() for x in v))
        check("12. off-panel windows keep their distance from the panel",
              all(not (int(x["start"]) < e + 300_000 and s - 300_000 < int(x["end"]))
                  for x in classes.get("off_panel", [])
                  for s, e in OLD + ADDED)
              and len(classes.get("off_panel", [])) == 30)

        r, row, _ = run(st, background, beds, tmp, "not_enriched", "4297f09f", tag="c2")
        check("2. background pattern, rev 5.1 declared: exit 0, agrees",
              r.returncode == 0 and row.get("measured") == "not_enriched"
              and row.get("agreement") == "agrees", str(row) + r.stderr[-200:])

        print("declared and measured contradict")
        r, row, _ = run(st, background, beds, tmp, "enriched", "07636853", tag="c3")
        check("3. background pattern, rev 5.2 declared: exit 3",
              r.returncode == 3, f"exit {r.returncode}")
        check("3. the table is still written and says CONTRADICTS",
              row.get("agreement") == "CONTRADICTS"
              and row.get("measured") == "not_enriched", str(row))
        check("3. the message reports the declared checksum and the ratio",
              "07636853" in r.stderr and row.get("ratio_added", "?")[:4] in r.stderr,
              r.stderr[-400:])
        r, row, _ = run(st, enriched, beds, tmp, "not_enriched", "4297f09f", tag="c4")
        check("4. enriched pattern, rev 5.1 declared: exit 3",
              r.returncode == 3 and row.get("agreement") == "CONTRADICTS",
              f"exit {r.returncode} {row}")

        print("cannot tell")
        r, row, _ = run(st, halfway, beds, tmp, "enriched", "07636853", tag="c5")
        check("5. half-way pattern: indeterminate, exit 0, warning",
              r.returncode == 0 and row.get("measured") == "indeterminate"
              and row.get("agreement") == "indeterminate" and "WARNING" in r.stderr,
              f"exit {r.returncode} {row}")
        r, row, _ = run(st, shallow, beds, tmp, "enriched", "07636853", tag="c6")
        check("6. median panel depth below the floor: indeterminate",
              r.returncode == 0 and row.get("measured") == "indeterminate"
              and "below" in row.get("note", ""), f"exit {r.returncode} {row}")
        r, row, _ = run(st, weak, beds, tmp, "enriched", "07636853", tag="c7")
        check("7. weak enrichment: indeterminate, not a false 'enriched'",
              r.returncode == 0 and row.get("measured") == "indeterminate"
              and "too weak" in row.get("note", ""), f"exit {r.returncode} {row}")

        print("a panel whose target BED has one release")
        one = {"panel": beds["panel"], "added": None}
        r, row, per = run(st, enriched, one, tmp, "enriched", "0a1b2c3d", tag="c13a")
        check("13. the panel is read deeper than the genome outside it: enriched, agrees",
              r.returncode == 0 and row.get("measured") == "enriched"
              and row.get("agreement") == "agrees"
              and 0.07 < float(row.get("ratio_off_panel", 0)) < 0.13, str(row) + r.stderr[-300:])
        check("13. the cells on added intervals say that they do not apply",
              all(row.get(c) == "not applicable" for c in
                  ("ratio_added", "median_depth_added", "median_depth_panel_other_size"))
              and row.get("n_added") == "0", str(row))
        with open(per) as fh:
            kinds = [x["class"] for x in csv.DictReader(fh, delimiter="\t")]
        check("13. every interval of the panel off the sex contig is measured, each once",
              kinds.count("panel") == 24 and set(kinds) == {"panel", "off_panel"}, str(set(kinds)))
        flat = make_bams(st, tmp / "flat", 10, 10, 10)
        r, row, _ = run(st, flat, one, tmp, "enriched", "0a1b2c3d", tag="c13b")
        check("13. as deep outside the panel as on it: not enriched, exit 3, table kept",
              r.returncode == 3 and row.get("measured") == "not_enriched"
              and row.get("agreement") == "CONTRADICTS", f"exit {r.returncode} {row}")
        check("13. the message states the declared checksum and the ratio",
              "0a1b2c3d" in r.stderr and row.get("ratio_off_panel", "?")[:4] in r.stderr,
              r.stderr[-400:])
        r, row, _ = run(st, shallow, one, tmp, "enriched", "0a1b2c3d", tag="c13c")
        check("13. median panel depth below the floor: indeterminate",
              r.returncode == 0 and row.get("measured") == "indeterminate"
              and "below" in row.get("note", ""), f"exit {r.returncode} {row}")
        faint = make_bams(st, tmp / "faint", 30, 30, 11)
        r, row, _ = run(st, faint, one, tmp, "enriched", "0a1b2c3d", tag="c13d")
        check("13. in between: indeterminate, exit 0, warning",
              r.returncode == 0 and row.get("measured") == "indeterminate"
              and "WARNING" in r.stderr, f"exit {r.returncode} {row}")
        r, row, _ = run(st, enriched, one, tmp, "enriched", "0a1b2c3d",
                        extra=["--added-bed", str(beds["added"])], tag="c13e")
        check("13. added intervals and none at once: refused", r.returncode == 2 and not row,
              f"exit {r.returncode}")

        print("contig names and split input")
        r, row, _ = run(st, nc_named, beds, tmp, "enriched", "07636853",
                        extra=["--contig-map", str(cmap)], tag="c8")
        check("8. NC-named BAM with --contig-map: agrees",
              r.returncode == 0 and row.get("agreement") == "agrees", str(row))
        r, row, _ = run(st, nc_named, beds, tmp, "enriched", "07636853", tag="c8b")
        check("8. NC-named BAM without the map: refused",
              r.returncode == 1 and "different reference" in r.stderr,
              f"exit {r.returncode} {r.stderr[-200:]}")
        r, row, _ = run(st, split, beds, tmp, "enriched", "07636853", tag="c9")
        check("9. two BAM files in a folder are summed",
              r.returncode == 0 and row.get("n_bam") == "2"
              and 27 < float(row.get("median_depth_panel", 0)) < 33, str(row))

        print("input that cannot be measured")
        r, row, _ = run(st, no_index, beds, tmp, "enriched", "07636853", tag="c10a")
        check("10. BAM without an index: error", r.returncode == 1 and not row,
              f"exit {r.returncode}")
        r, row, _ = run(st, no_index, beds, tmp, "enriched", "07636853",
                        extra=["--allow-unusable-input"], tag="c10b")
        check("10. ... reported as input_not_usable when allowed",
              r.returncode == 0 and row.get("measured") == "input_not_usable"
              and "index" in row.get("note", ""), f"exit {r.returncode} {row}")
        r, row, _ = run(st, unaligned, beds, tmp, "enriched", "07636853",
                        extra=["--allow-unusable-input"], tag="c10c")
        check("10. BAM without alignments: input_not_usable when allowed",
              r.returncode == 0 and row.get("measured") == "input_not_usable",
              f"exit {r.returncode} {row} {r.stderr[-200:]}")

        print("inconsistent BEDs")
        other = tmp / "other_added.bed"
        write_bed(other, [("chr1", 7_000_000, 7_070_000, "STRAY")])
        r, row, _ = run(st, enriched, {"panel": beds["panel"], "added": other},
                        tmp, "enriched", "07636853", tag="c11")
        check("11. --added-bed outside --panel-bed: error",
              r.returncode == 1 and "same release" in r.stderr,
              f"exit {r.returncode} {r.stderr[-200:]}")

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  failed: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
