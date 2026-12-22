#!/usr/bin/env python3
"""
test_compare_sv_callers.py

Tests bin/compare_sv_callers.py on call files written here. Every junction
is constructed from the gene model and the anchor windows of aWGS_AL_v2 or
made up; none is a patient's.

  1. a junction two callers describe 100 bp apart       one cluster, both
                                                        callers, both supports
  2. a breakend inside an anchor gene                   anchor, class, "gene
                                                        body"
  3. a breakend in an anchor's window, outside the gene anchor, "window"
  4. a breakend at neither                              no anchor, no flag
  5. a junction of one caller                           flagged "<caller>_only"
  6. SAVANA's class                                     carried, filters nothing
  7. --anchors without --gene-model                     error

Usage
-----
    python3 tests/test_compare_sv_callers.py

Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ASSETS = REPO / "assets"
sys.path.insert(0, str(REPO / "bin"))
sys.path.insert(0, str(REPO / "tests"))
import annotate_al_fusions as ann  # noqa: E402
from test_fusion_labels import Panel  # noqa: E402

PASSES = 0
FAILURES = []
HEADER = ("##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\t"
          "INFO\tFORMAT\tS\n")


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}\n        {detail}")


def tra(ident, a, b, info):
    return (f"{a[0]}\t{a[1]}\t{ident}\tN\t<TRA>\t.\tPASS\tSVTYPE=TRA;"
            f"CHR2={b[0]};END={b[1]};{info}\tGT\t0/1\n")


def bnd(ident, a, b, info, fmt="GT", sample="0/1"):
    return (f"{a[0]}\t{a[1]}\t{ident}\tN\tN[{b[0]}:{b[1]}[\t.\tPASS\t"
            f"SVTYPE=BND;{info}\t{fmt}\t{sample}\n")


def main() -> int:
    p = Panel(ann, "ANY")
    windows = ann.load_anchor_windows(ASSETS / "aWGS_AL_v2_anchor_windows.tsv")
    kmt2a = p.inside("KMT2A")
    # a window anchor with room on the left of its gene
    tok, name, chrom, w_start, _w_end, g_start, _g_end = next(
        w for w in windows if w[5] - w[3] > 20000)
    in_window = (chrom, g_start - 10000)
    off = ("chr4", 120000000)
    off2 = ("chr4", 130000000)
    near = lambda pt: (pt[0], pt[1] + 100)

    root = Path(tempfile.mkdtemp(prefix="compare_sv_callers_"))
    (root / "sniffles.vcf").write_text(
        HEADER + tra("s1", kmt2a, off, "SUPPORT=7")
        + tra("s2", off, off2, "SUPPORT=3"))
    (root / "cutesv.vcf").write_text(
        HEADER + tra("c1", near(kmt2a), near(off), "RE=5"))
    (root / "savana.vcf").write_text(
        HEADER + bnd("v1", in_window, off2,
                     "TUMOUR_READ_SUPPORT=4;CLASS=PREDICTED_NOISE"))
    out = root / "out.tsv"
    base = [sys.executable, str(REPO / "bin" / "compare_sv_callers.py"),
            "--sample", "made_up",
            "--sniffles", str(root / "sniffles.vcf"),
            "--cutesv", str(root / "cutesv.vcf"),
            "--savana", str(root / "savana.vcf"),
            "--panel-bed", str(ASSETS / "aWGS_AL_v2_t2t_chr.bed"),
            "--anchors", str(ASSETS / "al_fusion_anchors.tsv"),
            "--anchor-windows", str(ASSETS / "aWGS_AL_v2_anchor_windows.tsv"),
            "--out", str(out)]
    run = subprocess.run(base + ["--gene-model",
                                 str(ASSETS / "aWGS_AL_v2_t2t_genes_chr.bed")],
                         capture_output=True, text=True)
    rows = list(csv.DictReader(open(out), delimiter="\t")) \
        if run.returncode == 0 else []
    check("three junctions from four records", len(rows) == 3,
          run.stdout + run.stderr)
    if len(rows) == 3:
        def cell(r, col):
            return r[col + "_a"] or r[col + "_b"]
        two = next(r for r in rows if r["n_callers"] == "2")
        check("two callers 100 bp apart: one cluster, both supports",
              two["callers"] == "cutesv,sniffles"
              and two["support_sniffles"] == "7"
              and two["support_cutesv"] == "5", str(two))
        check("a breakend inside an anchor gene: anchor, class, gene body",
              cell(two, "anchor") == "KMT2A"
              and cell(two, "anchor_rule") == "gene body"
              and cell(two, "anchor_class") != ""
              and "anchor_breakend" in two["flags"], str(two))
        sav = next(r for r in rows if r["callers"] == "savana")
        check("a breakend in an anchor's window: anchor, window",
              cell(sav, "anchor") == name
              and cell(sav, "anchor_rule") == "window", str(sav))
        check("SAVANA's class is carried and the junction is kept",
              sav["savana_class"] == "PREDICTED_NOISE"
              and "savana_only" in sav["flags"], str(sav))
        neither = next(r for r in rows if r["callers"] == "sniffles")
        check("a junction at no anchor: no anchor, flagged sniffles_only",
              neither["anchor_a"] == "" == neither["anchor_b"]
              and neither["flags"] == "sniffles_only", str(neither))
    run = subprocess.run(base, capture_output=True, text=True)
    check("--anchors without --gene-model: error",
          run.returncode != 0 and "--gene-model" in run.stderr, run.stderr)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
