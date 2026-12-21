#!/usr/bin/env python3
"""
test_compare.py

Tests bin/compare.sh and the scripts behind it (compare_t2t_outputs.sh,
compare_hg38_outputs.sh, compare_vcf_counts.py, compare_tables.py): the
regression comparison of two output trees of the pipeline.

No patient data. Two made-up output trees are written in the published
layout, with a made-up panel (three intervals) and a made-up anchor table,
so nothing here depends on a real gene or coordinate. Each case changes one
thing in the "new" tree and checks that the comparison reports exactly
that, and exits as documented:

    0   no difference
    1   a difference
    2   nothing to compare, or a usage error

Cases
-----
   1. identical trees                              exit 0
   2. same records, different order                exit 0
   3. a breakend moved off an anchor, count kept   exit 1, the anchor row
                                                   and the digest differ
   4. a reportable junction lost; another changed  exit 1, each is named
      tier
   5. a caller's VCF missing on one side           exit 1, NA shown
   6. a truncated VCF on one side                  exit 1, ERR shown
   7. a variant lost; ichorCNA tumour fraction     exit 1, each is named
      changed; a genotype changed at equal counts
   8. a focal duplication table of another sample  not picked up by the
      whose name begins with this one's            first sample
   9. trees with no result, and trees of empty     exit 2: "nothing to
      files (what a stub run publishes)            compare" is not "same"
  10. a sample present in one tree only            found without being
                                                   named, exit 1
  11. anchors: one with no interval on the panel   named, not counted;
      and one listed twice                         the other counted once
  12. a column added to a table                    exit 1, the column named
  13. a root that is not a directory               exit 2
  14. one track absent from both trees             exit 1 by default (half
                                                   the evidence was not
                                                   compared); exit 0 with
                                                   --track for the other

Needs bash and python3 only.

Usage
-----
    python3 tests/test_compare.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import gzip
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
COMPARE = REPO / "bin" / "compare.sh"
TABLES = REPO / "bin" / "compare_tables.py"

FAILURES = []
PASSES = 0

PANEL = ("chr1\t1000\t5000\tALPHA,OTHER\n"
         "chr2\t1000\t5000\tBETA_LOCUS\n"
         "chr3\t1000\t5000\tDELTA\n")
ANCHORS = ("anchor\tanchor_class\tdisease\tpartner_policy\tnotes\n"
           "ALPHA\tpromiscuous\tBOTH\tany\tmade up\n"
           "BETA_locus\tenhancer_hijack\tBOTH\tany\tmade up\n"
           "GAMMA\tkinase_other\tBOTH\tany\tmade up, not on the panel\n"
           "ALPHA\tpromiscuous\tBOTH\tany\tlisted twice\n")

VCF_HEAD = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS\n"

# (chrom, pos, alt, filter, info)
SV_RECORDS = [
    ("chr1", 2000, "N]chr2:3000]", "PASS", "SVTYPE=BND;SUPP_VEC=111"),
    ("chr2", 3000, "N]chr1:2000]", "PASS", "SVTYPE=BND;SUPP_VEC=111"),
    ("chr3", 2000, "<TRA>", "PASS", "SVTYPE=TRA;CHR2=chr9;END=700;SUPP_VEC=110"),
    ("chr9", 100, "<DEL>", "PASS", "SVTYPE=DEL;END=900;SUPP_VEC=100"),
    ("chr9", 5000, "<INS>", "LowQual", "SVTYPE=INS;END=5000;SUPP_VEC=010"),
]
# (chrom, pos, ref, alt, filter, genotype)
SMALL_RECORDS = [
    ("chr1", 1500, "A", "G", "PASS", "0/1"),
    ("chr1", 1600, "C", "T", "PASS", "1/1"),
    ("chr2", 2500, "G", "GA", "LowQual", "0/1"),
]

FUSION_COLS = ["sample", "sv_type", "chrom_a", "pos_a", "gene_a", "chrom_b",
               "pos_b", "gene_b", "known_pair", "tier", "anchor", "reportable"]
FUSIONS = [
    ["S", "BND", "chr1", "2000", "ALPHA", "chr2", "3000", "BETA_LOCUS",
     "ALPHA::BETA", "1", "ALPHA", "yes"],
    ["S", "BND", "chr3", "2000", "DELTA", "chr9", "700", "", "", "", "", "no"],
    ["S", "DEL", "chr1", "1200", "ALPHA", "chr1", "4800", "OTHER",
     "ALPHA::OTHER", "2", "ALPHA", "yes"],
]
VARIANT_COLS = ["chrom", "pos", "ref", "alt", "gene", "transcript",
                "consequence", "tumor_af"]
VARIANTS = [
    ["chr1", "1500", "A", "G", "ALPHA", "T1", "missense_variant", "0.41"],
    ["chr1", "1600", "C", "T", "ALPHA", "T1", "stop_gained", "0.12"],
]


def check(label, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok      {label}")
    else:
        FAILURES.append(label)
        print(f"  FAILED  {label}")
        if detail:
            print("          " + str(detail).replace("\n", "\n          "))


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.name.endswith(".gz"):
        with gzip.open(path, "wt") as fh:
            fh.write(text)
    else:
        path.write_text(text)


def sv_vcf(records):
    return VCF_HEAD + "".join(
        f"{c}\t{p}\t.\tN\t{a}\t60\t{f}\t{i}\tGT\t0/1\n" for c, p, a, f, i in records)


def small_vcf(records):
    return VCF_HEAD + "".join(
        f"{c}\t{p}\t.\t{r}\t{a}\t30\t{f}\t.\tGT\t{g}\n" for c, p, r, a, f, g in records)


def table(cols, rows):
    return "\t".join(cols) + "\n" + "".join("\t".join(r) + "\n" for r in rows)


def build(root: Path, sample="S", sv=None, merged=None, small=None,
          fusions=None, variants=None, tumour_fraction="0.35"):
    """One output tree in the published layout."""
    sv = SV_RECORDS if sv is None else sv
    merged = sv if merged is None else merged
    small = SMALL_RECORDS if small is None else small
    fusions = FUSIONS if fusions is None else fusions
    variants = VARIANTS if variants is None else variants
    t, h = root / "t2t", root / "hg38"
    write(t / "calls/sniffles" / f"{sample}.sniffles.t2t.vcf.gz", sv_vcf(sv))
    write(t / "calls/cutesv" / f"{sample}.cutesv.t2t.vcf.gz", sv_vcf(sv))
    write(t / "calls/severus" / f"{sample}.severus.vcf", sv_vcf(sv))
    write(t / "calls/merged" / f"{sample}.merged.vcf.gz", sv_vcf(merged))
    write(t / "fusions" / f"{sample}.leukemia_annotated.tsv",
          table(FUSION_COLS, fusions))
    write(t / "fusions" / f"{sample}.al_fusions.tsv",
          table(FUSION_COLS, [r for r in fusions if r[-1] == "yes"]))
    write(t / "fusions" / f"{sample}.translocations.tsv",
          table(FUSION_COLS, [r for r in fusions if r[1] == "BND"]))
    write(t / "focal_dup" / f"{sample}.ALPHA.intragenic_dup.tsv",
          table(["sample", "gene", "n_reads"], [[sample, "ALPHA", "0"]]))
    write(t / "gene_cnv" / f"{sample}.gene_cnv.tsv",
          table(["sample", "region", "copy_number", "call"],
                [[sample, "ALPHA", "2", "NEUTRAL"], [sample, "DELTA", "1", "LOSS"]]))
    write(t / "gene_cnv" / f"{sample}.chrom_cnv.tsv",
          table(["sample", "chrom", "copy_number", "call"],
                [[sample, "chr1", "2", "NEUTRAL"]]))
    c3 = h / "clair3_phased" / sample / "clair3_out"
    write(c3 / "merge_output.vcf.gz", small_vcf(small))
    write(c3 / "phased_merge_output.vcf.gz", small_vcf(small))
    write(h / "calls/annotated_clair3" / sample / f"{sample}.somatic_candidates.tsv",
          table(VARIANT_COLS, variants))
    filt = h / "calls/al_filtered" / sample / "al_filtered"
    write(filt / f"{sample}.al_clinical.tsv", table(VARIANT_COLS, variants))
    write(filt / f"{sample}.al_filtered.tsv", table(VARIANT_COLS, variants))
    write(h / "calls/clairs_to" / sample / f"snv_{sample}.vcf.gz", small_vcf(small))
    write(h / "calls/clairs_to" / sample / f"indel_{sample}.vcf.gz", small_vcf([r for r in small if len(r[3]) > 1]))
    ich = h / "calls/ichorcna" / sample / "ichorcna_out"
    write(ich / f"{sample}.params.txt",
          f"Sample\tTumor Fraction\tPloidy\n{sample}\t{tumour_fraction}\t2\n\n"
          f"Tumor Fraction:\t{tumour_fraction}\nPloidy:\t2.0\n")
    write(ich / f"{sample}.seg.txt",
          table(["ID", "chrom", "start", "end", "copy.number"],
                [[sample, "1", "1", "1000000", "2"]]))
    write(h / "focal_dup" / f"{sample}.ALPHA.tandem_dup.tsv",
          table(["sample", "gene", "n_reads"], [[sample, "ALPHA", "0"]]))


def run(tmp: Path, old: Path, new: Path, *samples, track=None):
    env = dict(os.environ)
    env["ANCHORS"] = str(tmp / "anchors.tsv")
    env["PANEL_BED"] = str(tmp / "panel.bed")
    env["PYTHON"] = sys.executable
    opts = ["--track", track] if track else []
    return subprocess.run(["bash", str(COMPARE), *opts, str(old), str(new), *samples],
                          capture_output=True, text=True, env=env)


def line_with(text, *needles):
    return next((l for l in text.splitlines()
                 if all(n in l for n in needles)), "")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="test_compare_"))
    try:
        return cases(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cases(tmp: Path) -> int:
    (tmp / "panel.bed").write_text(PANEL)
    (tmp / "anchors.tsv").write_text(ANCHORS)
    old = tmp / "old"
    build(old)

    print("1. identical trees")
    new = tmp / "same"
    build(new)
    p = run(tmp, old, new)
    check("exit 0", p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:])
    check("both tracks reported as same",
          "T2T: same" in p.stdout and "hg38: same" in p.stdout, p.stdout[-600:])
    check("the sample was found without being named",
          "1 sample(s): 1 same, 0 with a difference" in p.stdout, p.stdout[-400:])
    # The junction is written as two mate records, and each has an end at
    # ALPHA, so the count is 2.
    check("both mate records of the junction at ALPHA are counted",
          line_with(p.stdout, "breakends at ALPHA").split()[-2:] == ["2", "2"],
          line_with(p.stdout, "breakends at ALPHA"))

    print("11. anchors off the panel and listed twice")
    check("the anchor with no interval is named as not counted",
          "not counted: GAMMA" in p.stdout)
    check("the locus-suffixed anchor finds its interval",
          line_with(p.stdout, "breakends at BETA_locus") != "")
    check("the anchor listed twice has one row per VCF",
          p.stdout.count("breakends at ALPHA") == 4,
          p.stdout.count("breakends at ALPHA"))
    check("an anchor with no breakend gets no row, only the tally",
          "0 anchor(s) on the panel with no breakend" in p.stdout,
          line_with(p.stdout, "anchor(s) on the panel"))

    print("2. same records, different order")
    new = tmp / "reordered"
    build(new, sv=SV_RECORDS[::-1], small=SMALL_RECORDS[::-1],
          fusions=FUSIONS[::-1], variants=VARIANTS[::-1])
    p = run(tmp, old, new, "S")
    check("exit 0", p.returncode == 0, p.stdout[-1500:])

    print("3. a breakend moved off an anchor, count kept")
    moved = [("chr9", 2000, "N]chr9:3000]", "PASS", "SVTYPE=BND;SUPP_VEC=111"),
             ("chr9", 3000, "N]chr9:2000]", "PASS", "SVTYPE=BND;SUPP_VEC=111")] \
        + SV_RECORDS[2:]
    new = tmp / "moved"
    build(new, merged=moved)
    p = run(tmp, old, new, "S")
    check("exit 1", p.returncode == 1, p.stdout[-800:])
    merged = p.stdout[p.stdout.index("Merged VCF"):p.stdout.index("Fusion tables")]
    check("total records unchanged in the merged VCF",
          line_with(merged, "total records").split()[-2:] == ["5", "5"],
          line_with(merged, "total records"))
    check("the ALPHA row shows the loss",
          "diff=-2" in line_with(merged, "breakends at ALPHA"),
          line_with(merged, "breakends at ALPHA"))
    check("the digest differs", "differs" in line_with(merged, "record digest"),
          line_with(merged, "record digest"))
    check("the callers' VCFs are untouched and say so",
          "<--" not in p.stdout[p.stdout.index("Sniffles2"):p.stdout.index("Merged VCF")])
    check("hg38 track still same", "hg38: same" in p.stdout)

    print("4. a reportable junction lost, another changed tier")
    changed = [FUSIONS[1], FUSIONS[2][:9] + ["3"] + FUSIONS[2][10:]]
    new = tmp / "fusions"
    build(new, fusions=changed)
    p = run(tmp, old, new, "S")
    check("exit 1", p.returncode == 1, p.stdout[-800:])
    rep = p.stdout[p.stdout.index("reportable junctions"):
                   p.stdout.index("annotated junctions")]
    check("the lost junction is named",
          "LOST" in rep and "gene_a=ALPHA" in rep and "gene_b=BETA_LOCUS" in rep, rep)
    check("the changed junction is one CHANGED line, not lost plus gained",
          "CHANGED" in rep and "tier: 2 -> 3" in rep and "GAINED" not in rep, rep)
    check("the summary line counts them",
          "lost 1" in line_with(rep, "reportable junctions")
          and "changed 1" in line_with(rep, "reportable junctions"), rep)

    print("5. a caller's VCF missing on one side")
    new = tmp / "missing"
    build(new)
    (new / "t2t/calls/severus/S.severus.vcf").unlink()
    p = run(tmp, old, new, "S")
    check("exit 1", p.returncode == 1, p.stdout[-800:])
    sev = p.stdout[p.stdout.index("Severus"):p.stdout.index("Merged VCF")]
    check("NA shown on the new side and flagged",
          line_with(sev, "total records").split()[-4:-2] == ["5", "NA"]
          and "differs" in line_with(sev, "total records"),
          line_with(sev, "total records"))

    print("6. a truncated VCF on one side")
    new = tmp / "truncated"
    build(new)
    f = new / "t2t/calls/sniffles/S.sniffles.t2t.vcf.gz"
    f.write_bytes(f.read_bytes()[:40])
    p = run(tmp, old, new, "S")
    check("exit 1", p.returncode == 1, p.stdout[-800:] + p.stderr[-300:])
    check("ERR shown, not a count",
          "ERR" in line_with(p.stdout[p.stdout.index("Sniffles2"):], "total records"))

    print("7. hg38: a variant lost, tumour fraction changed, a genotype changed")
    gt = [SMALL_RECORDS[0][:5] + ("1/1",)] + SMALL_RECORDS[1:]
    new = tmp / "hg38"
    build(new, small=gt, variants=VARIANTS[:1], tumour_fraction="0.52")
    p = run(tmp, old, new, "S")
    check("exit 1", p.returncode == 1, p.stdout[-800:])
    check("T2T track still same", "T2T: same" in p.stdout, p.stdout[-400:])
    clin = p.stdout[p.stdout.index("clinical variants"):
                    p.stdout.index("filtered variants")]
    check("the lost variant is named",
          "LOST" in clin and "pos=1600" in clin and "consequence=stop_gained" in clin,
          clin)
    tf = line_with(p.stdout, "tumour fraction")
    check("the tumour fraction change is shown",
          "0.35" in tf and "0.52" in tf and "differs" in tf, tf)
    c3 = p.stdout[p.stdout.index("Clair3, merged output"):
                  p.stdout.index("Clair3, phased output")]
    check("equal counts, but the genotype change moves the digest",
          line_with(c3, "total records").split()[-2:] == ["3", "3"]
          and "differs" in line_with(c3, "record digest"), c3)

    print("8. another sample whose name begins with this one's")
    old8, new8 = tmp / "old8", tmp / "new8"
    for root in (old8, new8):
        build(root)
        build(root, sample="S_2")
    write(new8 / "t2t/focal_dup/S_2.ALPHA.intragenic_dup.tsv",
          table(["sample", "gene", "n_reads"], [["S_2", "ALPHA", "9"]]))
    write(new8 / "t2t/focal_dup/S_2.DELTA.intragenic_dup.tsv",
          table(["sample", "gene", "n_reads"], [["S_2", "DELTA", "4"]]))
    p = run(tmp, old8, new8, "S")
    check("the first sample is unaffected: exit 0", p.returncode == 0,
          p.stdout[-800:])
    p = run(tmp, old8, new8)
    check("both samples found; the second differs: exit 1",
          p.returncode == 1 and "2 sample(s): 1 same, 1 with a difference" in p.stdout,
          p.stdout[-500:])
    check("a table for a target present on one side only is reported",
          "present on the new side only" in line_with(p.stdout, "intragenic duplication DELTA"),
          line_with(p.stdout, "intragenic duplication DELTA"))

    print("9. nothing to compare")
    e1, e2 = tmp / "empty1", tmp / "empty2"
    e1.mkdir(); e2.mkdir()
    p = run(tmp, e1, e2)
    check("two trees with no result: exit 2", p.returncode == 2, p.stdout[-400:])
    p = run(tmp, e1, e2, "S")
    check("the same with the sample named: exit 2, not 0", p.returncode == 2,
          p.stdout[-400:])
    check("it says so", "nothing to compare" in p.stdout, p.stdout[-400:])
    z1, z2 = tmp / "zero1", tmp / "zero2"
    for root in (z1, z2):
        build(root)
        for f in root.rglob("*"):
            if f.is_file():
                f.write_bytes(b"")
    p = run(tmp, z1, z2)
    check("two trees of empty files (a stub run): exit 2", p.returncode == 2,
          p.stdout[-400:])

    print("10. a sample present in one tree only")
    both = tmp / "two_samples"
    build(both)
    build(both, sample="EXTRA")
    p = run(tmp, old, both)
    check("exit 1", p.returncode == 1, p.stdout[-600:])
    check("the extra sample is found and flagged",
          "DIFFERS" in line_with(p.stdout, "EXTRA", "T2T:"),
          line_with(p.stdout, "EXTRA", "T2T:"))
    check("the shared sample is still same",
          "T2T: same" in line_with(p.stdout, "  S ", "T2T:"),
          line_with(p.stdout, "  S ", "T2T:"))

    print("12. a column added to a table")
    a, b = tmp / "a.tsv", tmp / "b.tsv"
    a.write_text("k\tv\nx\t1\n")
    b.write_text("k\tv\tlesion\nx\t1\tdel\n")
    p = subprocess.run([sys.executable, str(TABLES), "--label", "t",
                        "--old", str(a), "--new", str(b), "--key", "k"],
                       capture_output=True, text=True)
    check("exit 1 and the column is named",
          p.returncode == 1 and "columns added: lesion" in p.stdout, p.stdout)
    p = subprocess.run([sys.executable, str(TABLES), "--label", "t",
                        "--old", str(a), "--new", str(b), "--key", "k",
                        "--ignore", "lesion"], capture_output=True, text=True)
    check("exit 0 when that column is ignored", p.returncode == 0, p.stdout)
    p = subprocess.run([sys.executable, str(TABLES), "--label", "t",
                        "--old", str(tmp / "no_a"), "--new", str(tmp / "no_b")],
                       capture_output=True, text=True)
    check("absent on both sides is exit 3, not 0", p.returncode == 3, p.stdout)

    print("13. a root that is not a directory")
    p = run(tmp, old, tmp / "does_not_exist")
    check("exit 2", p.returncode == 2 and "not a directory" in p.stderr, p.stderr)

    print("14. one track absent from both trees")
    t1, t2 = tmp / "t2t_only_old", tmp / "t2t_only_new"
    for root in (t1, t2):
        build(root)
        shutil.rmtree(root / "hg38")
    p = run(tmp, t1, t2)
    check("both tracks asked for: exit 1, and the reason is given",
          p.returncode == 1 and "hg38: NOTHING TO COMPARE" in p.stdout
          and "1 with one track not compared" in p.stdout
          and "0 with a difference" in p.stdout, p.stdout[-600:])
    p = run(tmp, t1, t2, track="t2t")
    check("--track t2t: exit 0", p.returncode == 0
          and "hg38: not asked for" in p.stdout, p.stdout[-600:])
    p = run(tmp, t1, t2, track="hg38")
    check("--track hg38 on those trees: exit 2, nothing to compare",
          p.returncode == 2, p.stdout[-300:] + p.stderr[-300:])
    p = run(tmp, old, tmp / "moved", track="hg38")
    check("--track hg38 does not see a T2T difference: exit 0",
          p.returncode == 0, p.stdout[-400:])
    p = run(tmp, old, tmp / "moved", track="sideways")
    check("an unknown track is a usage error: exit 2", p.returncode == 2,
          p.stderr[-200:])

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  FAILED: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
