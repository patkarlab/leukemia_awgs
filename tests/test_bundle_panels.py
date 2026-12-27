#!/usr/bin/env python3
"""
test_bundle_panels.py

Tests that bin/build_report_bundle.sh slices each sample's alignments to
that sample's own panel, and stops when it cannot tell which panel that is.

No patient data. A made-up results directory holds two samples, each with a
T2T and an hg38 alignment of the same four reads: one inside "panel A", one
inside "panel B", on each of two contigs. The first sample is on panel A,
the second on panel B. After slicing, each sample's alignment must hold the
reads of its own panel and no others.

The second sample's name begins with the first's, so a lookup that matched
on a prefix would be caught.

Cases
-----
  1. table from the pipeline (PANEL_TABLE, PANEL_BED_DIR)   each sample cut
     to its own panel, on both references
  2. table with absolute BED paths, no PANEL_BED_DIR        the same
  3. PANEL_BED_T2T / PANEL_BED_HG38 set                     every sample cut
     to those, table ignored (the by-hand route)
  4. nothing set                                            exit non-zero,
     no silent fall-back to a default panel
  5. a sample missing from the table                        exit non-zero
  6. table naming a BED that does not exist                 exit non-zero
  7. BUNDLE_NO_BAMS=1 with nothing set                      exit 0, no
     alignments in the bundle

Needs samtools: --samtools, or $SAMTOOLS, or samtools on PATH.

Usage
-----
    python3 tests/test_bundle_panels.py [--samtools /path/to/samtools]
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "build_report_bundle.sh"

FAILURES = []
PASSES = 0

SAMPLES = ["CASE", "CASE_2"]
# read name -> (contig, 1-based position)
READS = {"a1": ("chr1", 1001), "b1": ("chr1", 50001),
         "a2": ("chr2", 1001), "b2": ("chr2", 50001)}
PANEL_A = [("chr1", 500, 2500), ("chr2", 500, 2500)]
PANEL_B = [("chr1", 49500, 51500), ("chr2", 49500, 51500)]


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}" + (f"\n        {detail}" if detail else ""))


def make_bam(samtools, path):
    sam = ["@HD\tVN:1.6\tSO:coordinate",
           "@SQ\tSN:chr1\tLN:100000", "@SQ\tSN:chr2\tLN:100000"]
    for name, (chrom, pos) in sorted(READS.items(), key=lambda kv: kv[1]):
        sam.append("\t".join([name, "0", chrom, str(pos), "60", "100M", "*",
                              "0", "0", "A" * 100, "I" * 100]))
    subprocess.run([samtools, "view", "-b", "-o", str(path), "-"],
                   input="\n".join(sam) + "\n", text=True, check=True)
    subprocess.run([samtools, "index", str(path)], check=True)


def write_bed(path, rows):
    path.write_text("".join(f"{c}\t{s}\t{e}\n" for c, s, e in rows))


def make_results(samtools, root):
    """A results tree with just enough for the script to find the samples."""
    for s in SAMPLES:
        d = root / "t2t" / "fusions"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{s}.leukemia_annotated.tsv").write_text("chrom1\tpos1\n")
        for ref in ("t2t", "hg38"):
            d = root / ref / "bam"
            d.mkdir(parents=True, exist_ok=True)
            make_bam(samtools, d / f"{s}.{ref}.bam")


def run(samtools, results, workdir, tag, env_extra):
    """Run the script in its own directory; return (process, bundle path)."""
    cwd = workdir / tag
    cwd.mkdir()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PANEL_", "BUNDLE_"))}
    env["PATH"] = str(Path(samtools).resolve().parent) + os.pathsep + env["PATH"]
    env.update(env_extra)
    p = subprocess.run(["bash", str(SCRIPT), str(results), "bundle"],
                       cwd=cwd, env=env, capture_output=True, text=True)
    return p, cwd / "bundle"


def reads_in(samtools, bam):
    if not bam.exists():
        return None
    out = subprocess.run([samtools, "view", str(bam)], capture_output=True,
                         text=True, check=True).stdout
    return sorted(line.split("\t")[0] for line in out.splitlines())


def sliced(samtools, bundle):
    return {(s, ref): reads_in(samtools, bundle / s / "bam" / f"{s}.{ref}.bam")
            for s in SAMPLES for ref in ("t2t", "hg38")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--samtools", default=os.environ.get("SAMTOOLS")
                    or shutil.which("samtools"))
    args = ap.parse_args()
    if not args.samtools:
        print("samtools not found: give --samtools or set $SAMTOOLS")
        return 1
    st = args.samtools

    tmp = Path(tempfile.mkdtemp(prefix="bundle_panels_"))
    results = tmp / "results"
    make_results(st, results)
    beds = tmp / "beds"
    beds.mkdir()
    for name, rows in (("A_t2t.bed", PANEL_A), ("A_hg38.bed", PANEL_A),
                       ("B_t2t.bed", PANEL_B), ("B_hg38.bed", PANEL_B)):
        write_bed(beds / name, rows)
    header = "sample\tpanel\tt2t_bed\thg38_bed\n"
    own = {("CASE", "t2t"): ["a1", "a2"], ("CASE", "hg38"): ["a1", "a2"],
           ("CASE_2", "t2t"): ["b1", "b2"], ("CASE_2", "hg38"): ["b1", "b2"]}

    print("1. table from the pipeline")
    table = tmp / "sample_panels.tsv"
    # CASE_2 first: a prefix match on "CASE" would take its row.
    table.write_text(header + "CASE_2\tB\tB_t2t.bed\tB_hg38.bed\n"
                              "CASE\tA\tA_t2t.bed\tA_hg38.bed\n")
    p, bundle = run(st, results, tmp, "table",
                    {"PANEL_TABLE": str(table), "PANEL_BED_DIR": str(beds)})
    check("exits 0", p.returncode == 0, p.stderr[-800:])
    got = sliced(st, bundle)
    check("each sample holds the reads of its own panel, on both references",
          got == own, str(got))
    check("each sliced alignment is indexed",
          all((bundle / s / "bam" / f"{s}.{r}.bam.bai").exists()
              for s in SAMPLES for r in ("t2t", "hg38")))

    print("2. table with absolute paths")
    table_abs = tmp / "sample_panels_abs.tsv"
    table_abs.write_text(
        header + f"CASE\tA\t{beds}/A_t2t.bed\t{beds}/A_hg38.bed\n"
                 f"CASE_2\tB\t{beds}/B_t2t.bed\t{beds}/B_hg38.bed\n")
    p, bundle = run(st, results, tmp, "abs", {"PANEL_TABLE": str(table_abs)})
    check("exits 0 and slices as in case 1",
          p.returncode == 0 and sliced(st, bundle) == own,
          p.stderr[-800:])

    print("3. the two variables, by hand")
    p, bundle = run(st, results, tmp, "byhand",
                    {"PANEL_TABLE": str(table), "PANEL_BED_DIR": str(beds),
                     "PANEL_BED_T2T": str(beds / "B_t2t.bed"),
                     "PANEL_BED_HG38": str(beds / "A_hg38.bed")})
    got = sliced(st, bundle)
    check("every sample is cut to the BEDs named, table ignored",
          p.returncode == 0
          and got == {("CASE", "t2t"): ["b1", "b2"],
                      ("CASE", "hg38"): ["a1", "a2"],
                      ("CASE_2", "t2t"): ["b1", "b2"],
                      ("CASE_2", "hg38"): ["a1", "a2"]},
          f"{p.returncode} {got}")

    print("4. nothing set")
    p, bundle = run(st, results, tmp, "nothing", {})
    check("stops with a non-zero exit", p.returncode != 0)
    check("says which sample and what to set",
          "no panel BED" in p.stderr and "CASE" in p.stderr
          and "PANEL_BED_T2T" in p.stderr, p.stderr[-800:])

    print("5. a sample missing from the table")
    partial = tmp / "partial.tsv"
    partial.write_text(header + "CASE_2\tB\tB_t2t.bed\tB_hg38.bed\n")
    p, bundle = run(st, results, tmp, "partial",
                    {"PANEL_TABLE": str(partial), "PANEL_BED_DIR": str(beds)})
    check("stops with a non-zero exit, naming the sample",
          p.returncode != 0 and "sample CASE)" in p.stderr, p.stderr[-800:])

    print("6. table naming a BED that does not exist")
    absent = tmp / "absent.tsv"
    absent.write_text(header + "CASE\tA\tnot_there.bed\tA_hg38.bed\n"
                               "CASE_2\tB\tB_t2t.bed\tB_hg38.bed\n")
    p, bundle = run(st, results, tmp, "only", {"PANEL_TABLE": str(partial), "PANEL_BED_DIR": str(beds),
                                               "BUNDLE_ONLY_PANEL_TABLE": "1"})
    named = [line.split("\t")[0] for line in partial.read_text().splitlines()[1:]]
    check("a results folder that also holds a sample of a panel with a report of its own: asked for the samples of "
          "the table alone, the bundle holds those and does not stop",
          p.returncode == 0 and sorted(d.name for d in bundle.iterdir() if d.is_dir() and d.name in SAMPLES)
          == sorted(named) and 0 < len(named) < len(SAMPLES), (p.stdout + p.stderr)[-300:])

    p, bundle = run(st, results, tmp, "absent",
                    {"PANEL_TABLE": str(absent), "PANEL_BED_DIR": str(beds)})
    check("stops with a non-zero exit, naming the file",
          p.returncode != 0 and "not_there.bed" in p.stderr, p.stderr[-800:])

    print("7. alignments left out on request")
    p, bundle = run(st, results, tmp, "nobams", {"BUNDLE_NO_BAMS": "1"})
    check("exits 0 without any BED",
          p.returncode == 0, p.stderr[-800:])
    check("the bundle holds no alignment",
          not list(bundle.rglob("*.bam")))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  FAILED: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
