#!/usr/bin/env python3
"""
test_copy_number_iscn.py

The two ISCN lines of a hypothesis of the copy number fit
(bin/copy_number_iscn.py), on constructed segments. No real sample is read.

A constructed case is a genome in 1 Mb bins on the chromosomes of the cytoband
table, with stated copies per bin and a depth that follows from a stated share
of cells. It goes through the same three steps as in the fit: the karyotype
record (copy_number_karyotype.describe), the share of cells of every change
(copy_number_fit.cell_fraction_of_change) and the two lines
(copy_number_iscn.lines). The lines expected are written out here from the
cytoband table, not taken from the script.

  1. the two tables: terms and cytobands, and what stops the step
  2. a whole-chromosome loss
  3. an interstitial and a terminal deletion, on the long and on the short arm
  4. a duplication, and gains of more copies
  5. a change on X in a male and in a female
  6. a change present in a minority of cells
  7. one parent, another level than two copies, no change, order of the terms
  8. the keywords of the table change the lines; the command writes them again
  9. one simulated genome through the fit itself
"""
from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_fit as fit  # noqa: E402
import copy_number_iscn as iscn  # noqa: E402
import copy_number_karyotype as karyo  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
CYTOBANDS = REPO / "assets" / "hg38_cytobands_ucsc.bed"
TERMS = REPO / "assets" / "karyotype_iscn_terms.tsv"
SCRIPT = REPO / "bin" / "copy_number_iscn.py"
PYTHON = os.environ.get("PYTHON", sys.executable)
BUILD = "GRCh38"
ARR = f"arr[{BUILD}] "
MB = 1_000_000

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def stops(function, *args) -> bool:
    try:
        function(*args)
    except SystemExit as e:
        return e.code not in (0, None)
    return False


rules = sim.rules()
classes, lesions = karyo.read_classes(sim.CLASSES), karyo.read_lesions(sim.LESIONS)
X = rules.s("sex_x_chromosome")

# ------------------------------------------------------------------ 1. the two tables
terms = iscn.read_terms(TERMS)
cyto = iscn.read_cytobands(CYTOBANDS)
check("the table of terms holds every term the script reads, and no other", sorted(terms) == sorted(iscn.TERMS))
check("the cytoband table holds chromosomes 1 to 22, X and Y", len(cyto) == 24 and X in cyto and "chrY" in cyto,
      str(sorted(cyto)))
check("862 bands", sum(len(b) for b in cyto.values()) == 862)
check("a base is in the band that holds it", iscn.band_at(cyto, "chr4", 163_000_001) == "q32.2")
check("the first base of a chromosome", iscn.band_at(cyto, "chr1", 1) == "p36.33")
check("the last base of a band belongs to it, the next one to the next band",
      iscn.band_at(cyto, "chr1", 2_300_000) == "p36.33" and iscn.band_at(cyto, "chr1", 2_300_001) == "p36.32")
check("a base past the last band is read as lying in the last band", iscn.band_at(cyto, "chr4", 191_000_000) == "q35.2")
check("a chromosome the table does not hold stops the step", stops(iscn.band_at, cyto, "chr4_alt", 5))
check("two bands of the short arm, centromere first", iscn.band_pair(cyto, "chr12", 10 * MB, 18 * MB, "centromere first")
      == ("p12.3", "p13.2"))
check("two bands of the short arm, from the end of the short arm",
      iscn.band_pair(cyto, "chr12", 10 * MB, 18 * MB, "pter to qter") == ("p13.2", "p12.3"))
check("two bands of the long arm read the same in both orders",
      iscn.band_pair(cyto, "chr5", 90 * MB, 140 * MB, "centromere first")
      == iscn.band_pair(cyto, "chr5", 90 * MB, 140 * MB, "pter to qter") == ("q14.3", "q31.2"))
check("a base of a short-arm change that falls in a long-arm band is written with the short-arm band at the centromere",
      iscn.band_in_arm(cyto, "chr17", 26 * MB, "p") == "p11.1" and iscn.band_at(cyto, "chr17", 26 * MB) == "q11.1")
check("a base of a long-arm change that falls in a short-arm band is written with the long-arm band at the centromere",
      iscn.band_in_arm(cyto, "chr17", 24 * MB, "q") == "q11.1")

with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    text = TERMS.read_text()

    def table(name, new_text):
        (tmp / name).write_text(new_text)
        return tmp / name

    check("a table of terms without one of the terms stops the step",
          stops(iscn.read_terms, table("a.tsv", "\n".join(ln for ln in text.split("\n")
                                                          if not ln.startswith("whole_loss\t")))))
    check("a term the script does not know stops the step",
          stops(iscn.read_terms, table("b.tsv", text + "other_term\tx\tprovisional\tNo basis recorded\tthis port\n")))
    check("a keyword the script does not know stops the step",
          stops(iscn.read_terms, table("c.tsv", text.replace("band_order_array\tpter to qter", "band_order_array\tany"))))
    check("a term without a basis stops the step",
          stops(iscn.read_terms, table("d.tsv", re.sub(r"(?m)^(whole_gain\t[^\t]+\t[^\t]+\t)[^\t]+", r"\1 ", text))))
    check("a cytoband table with a gap between two bands stops the step",
          stops(iscn.read_cytobands, table("e.bed", "chr1\t0\t100\tp11\tgneg\nchr1\t150\t300\tq11\tgneg\n")))
    check("a band that names no arm stops the step",
          stops(iscn.read_cytobands, table("f.bed", "chr1\t0\t100\t11\tgneg\n")))
    check("rows without a band are passed over",
          list(iscn.read_cytobands(table("g.bed", "chr1\t0\t100\tp11\tgneg\nchrUn_1\t0\t50\t\tgneg\n"))) == ["chr1"])


# ------------------------------------------------------------------ constructed genomes
def genome_bins():
    """1 Mb bins on chromosomes 1 to 22 and X of the cytoband table: whole bins only; the arm of a
    bin is the arm of the band that holds its first base."""
    chrom, start, arm = [], [], []
    for ch in [f"chr{i}" for i in range(1, 23)] + [X]:
        for mb in range(cyto[ch][-1][1] // MB):
            chrom.append(ch)
            start.append(mb * MB)
            arm.append(iscn.band_at(cyto, ch, mb * MB + 1)[0])
    start = np.array(start, dtype=np.int64)
    return np.array(chrom, dtype=object), start, start + MB, np.array(arm, dtype=object)


G_CHROM, G_START, G_END, G_ARM = genome_bins()
G_AUTO = G_CHROM != X
SIGMA = 0.05


def construct(sex, base, purity, changes, one_parent=(), flat=False, terms_used=None):
    """
    The karyotype record and the two lines of a constructed genome.
      changes     (chromosome, first Mb, end Mb, copies, share of all cells); first and end None
                  for a whole chromosome. The share may be below the purity: the other tumour
                  cells then hold the copies of the rest of the chromosome.
      one_parent  chromosomes with every copy from one parent
    """
    male = sex == "male"
    half = max(1, base // 2)
    before = np.where(G_AUTO, base, half if male else base).astype(np.int64)
    states = before.copy()
    share = np.zeros(len(states))
    for ch, a, b, total, cells in changes:
        hit = G_CHROM == ch
        if a is not None:
            hit &= (G_START >= a * MB) & (G_END <= b * MB)
        states[hit] = total
        share[hit] = cells
    normal = np.where(G_AUTO, 2.0, 1.0 if male else 2.0)
    f = purity
    den = 2.0 * (1.0 - f) + f * float(np.mean(states[G_AUTO]))
    lin = normal * (1.0 - f) + (f - share) * before + share * states
    ratio = np.log2(lin / (0.5 * normal * den))
    minor = np.where(G_AUTO | (not male), base // 2, -1).astype(np.int64)
    for ch in one_parent:
        minor[G_CHROM == ch] = 0
    sample = SimpleNamespace(chrom=G_CHROM, start=G_START, end=G_END, arm=G_ARM, x_name=X, male=male, ratio=ratio)
    scorer = SimpleNamespace(cnv=np.arange(7, dtype=float), scored=G_AUTO)
    h = {"states_all": states, "minor_all": minor, "baseline_state": base, "flat": flat, "id": 1,
         "altered_long_segments": len(changes), "purity": f, "implied_ploidy": float(np.mean(states[G_AUTO])),
         "sigma_scored": SIGMA}
    k = karyo.describe(sample, h, [], scorer, classes, lesions, rules)
    k["purity"] = "not estimable from copy number" if flat else f"{f:.2f}"
    k["sex"], k["sex_source"] = sex, "constructed"
    for change in k["abnormalities"]:
        change.update(fit.cell_fraction_of_change(sample, scorer, h, change))
    k.update(iscn.lines(k, cyto, terms_used or terms, BUILD))
    return k


def both(k):
    return k["iscn_karyotype"], k["iscn_array"]


def expect(name, k, karyotype_line, array_line):
    check(f"{name}: karyotype style", k["iscn_karyotype"] == karyotype_line, k["iscn_karyotype"])
    check(f"{name}: array style", k["iscn_array"] == ARR + array_line, k["iscn_array"])
    check(f"{name}: no megabase in the karyotype-style line", "Mb" not in k["iscn_karyotype"]
          and not re.search(r"\d{4,}", k["iscn_karyotype"]), k["iscn_karyotype"])


# ------------------------------------------------------------------ 2. a whole-chromosome loss
k = construct("male", 2, 0.90, [("chr7", None, None, 1, 0.90)])
expect("chromosome 7 lost in a male", k, "45,XY,-7", "7p22.3q36.3(1_159000000)x1[0.90]")
check("the line of megabases says the same", k["line"] == "45,XY,-7", k["line"])
c = k["abnormalities"][0]
check("the change says against how many copies it is written", c["copies_against"] == 2 and c["total_copies"] == 1, str(c))
check("the share of cells of a change in every tumour cell is the purity, with an interval that holds it",
      c["cell_fraction"] == "0.90" and float(c["cell_fraction_interval"].split(" to ")[0]) <= 0.90
      <= float(c["cell_fraction_interval"].split(" to ")[1]), str(c))
check("the share of cells says what it rests on", c["cell_fraction_rests_on"] == "depth of 159 bins at 1 copy, against 2",
      c["cell_fraction_rests_on"])
k = construct("male", 2, 0.90, [("chr7", None, None, 0, 0.90)])
expect("both copies of chromosome 7 lost", k, "44,XY,-7,-7", "7p22.3q36.3(1_159000000)x0[0.90]")

# ------------------------------------------------------------------ 3. deletions
k = construct("male", 2, 0.80, [("chr5", 90, 140, 1, 0.80)])
expect("interstitial deletion on the long arm", k, "46,XY,del(5)(q14.3q31.2)", "5q14.3q31.2(90000001_140000000)x1[0.80]")
check("it does not reach the end of its arm", k["abnormalities"][0]["reaches_end_of_arm"] == "no")
k = construct("male", 2, 0.80, [("chr4", 163, 190, 1, 0.80)])
expect("terminal deletion on the long arm", k, "46,XY,del(4)(q32.2)", "4q32.2q35.2(163000001_190000000)x1[0.80]")
check("it reaches the end of its arm", k["abnormalities"][0]["reaches_end_of_arm"] == "yes")
k = construct("male", 2, 0.80, [("chr9", 0, 20, 1, 0.80)])
expect("terminal deletion on the short arm: the band nearest the centromere", k, "46,XY,del(9)(p21.3)",
       "9p24.3p21.3(1_20000000)x1[0.80]")
k = construct("male", 2, 0.80, [("chr12", 10, 18, 1, 0.80)])
expect("interstitial deletion on the short arm: centromere first in the karyotype-style line, from the end of the "
       "short arm in the array-style line", k, "46,XY,del(12)(p12.3p13.2)", "12p13.2p12.3(10000001_18000000)x1[0.80]")
k = construct("male", 2, 0.80, [("chr17", 0, 26, 1, 0.80)])
expect("a whole short arm lost: a deletion with the band at the centromere, a band of that arm", k, "46,XY,del(17)(p11.1)",
       "17p13.3p11.1(1_26000000)x1[0.80]")
check("the line of megabases writes it as an arm", k["line"] == "46,XY,del(17p)", k["line"])
k = construct("male", 2, 0.80, [("chr5", 90, 140, 0, 0.80)])
expect("both copies of a stretch lost", k, "46,XY,del(5)(q14.3q31.2)x2", "5q14.3q31.2(90000001_140000000)x0[0.80]")

# ------------------------------------------------------------------ 4. gains of a stretch
k = construct("female", 2, 0.70, [("chr1", 160, 200, 3, 0.70)])
expect("duplication", k, "46,XX,dup(1)(q23.2q32.1)", "1q23.2q32.1(160000001_200000000)x3[0.70]")
k = construct("female", 2, 0.70, [("chr1", 160, 200, 4, 0.70)])
expect("two copies more", k, "46,XX,trp(1)(q23.2q32.1)", "1q23.2q32.1(160000001_200000000)x4[0.70]")
k = construct("female", 2, 0.70, [("chr1", 160, 200, 5, 0.70)])
expect("three copies more", k, "46,XX,qdp(1)(q23.2q32.1)", "1q23.2q32.1(160000001_200000000)x5[0.70]")
k = construct("female", 2, 0.70, [("chr1", 160, 200, 6, 0.70)])
expect("four copies more", k, "46,XX,amp(1)(q23.2q32.1)", "1q23.2q32.1(160000001_200000000)x6[0.70]")
k = construct("female", 2, 0.70, [("chr8", None, None, 4, 0.70)])
expect("a chromosome gained twice: one term for every copy", k, "48,XX,+8,+8", "8p23.3q24.3(1_145000000)x4[0.70]")

# ------------------------------------------------------------------ 5. X in a male and in a female
k = construct("male", 2, 0.60, [(X, None, None, 2, 0.60)])
expect("X gained in a male", k, "47,XY,+X", "Xp22.33q28(1_156000000)x2[0.60]")
check("the line of megabases shows the X that were counted", k["line"] == "47,XXY", k["line"])
k = construct("male", 2, 0.60, [(X, 100, 120, 2, 0.60)])
expect("a stretch of the single X of a male gained", k, "46,XY,dup(X)(q22.1q24)", "Xq22.1q24(100000001_120000000)x2[0.60]")
k = construct("male", 2, 0.60, [(X, 100, 120, 0, 0.60)])
expect("a stretch of the single X of a male lost", k, "46,XY,del(X)(q22.1q24)", "Xq22.1q24(100000001_120000000)x0[0.60]")
k = construct("female", 2, 0.75, [(X, None, None, 1, 0.75)])
expect("X lost in a female: taken out of the sex chromosomes and written as a term", k, "45,X,-X",
       "Xp22.33q28(1_156000000)x1[0.75]")
k = construct("female", 2, 0.75, [(X, None, None, 3, 0.75)])
expect("X gained in a female", k, "47,XX,+X", "Xp22.33q28(1_156000000)x3[0.75]")
k = construct("female", 2, 0.75, [(X, 100, 120, 1, 0.75)])
expect("a stretch of X lost in a female", k, "46,XX,del(X)(q22.1q24)", "Xq22.1q24(100000001_120000000)x1[0.75]")
check("the note on the sex chromosomes names the sex and its source",
      any("female" in n and "constructed" in n for n in k["iscn_notes"]), str(k["iscn_notes"]))
k = construct("female", 2, 0.75, [(X, None, None, 1, 0.75), ("chr5", 90, 140, 1, 0.75), ("chr8", None, None, 3, 0.75)])
expect("the sex chromosomes come first, then the chromosomes by number", k, "46,X,-X,del(5)(q14.3q31.2),+8",
       "Xp22.33q28(1_156000000)x1[0.75],5q14.3q31.2(90000001_140000000)x1[0.75],8p23.3q24.3(1_145000000)x3[0.75]")

# ------------------------------------------------------------------ 6. a minority of cells
k = construct("male", 2, 0.80, [("chr7", None, None, 1, 0.80), ("chr4", 163, 190, 1, 0.30)])
expect("a deletion in three cells of ten beside a loss in eight of ten", k, "45,XY,del(4)(q32.2),-7",
       "4q32.2q35.2(163000001_190000000)x1[0.30],7p22.3q36.3(1_159000000)x1[0.80]")
minority = [c for c in k["abnormalities"] if c["chrom"] == "chr4"][0]
lo, hi = (float(v) for v in minority["cell_fraction_interval"].split(" to "))
check("its interval holds the share and lies below the purity", lo <= 0.30 <= hi < 0.80, minority["cell_fraction_interval"])
k = construct("female", 2, 0.80, [("chr1", 160, 200, 3, 0.20), (X, None, None, 1, 0.40)])
expect("a duplication in one cell of five, and X lost in two of five", k, "45,X,-X,dup(1)(q23.2q32.1)",
       "Xp22.33q28(1_156000000)x1[0.40],1q23.2q32.1(160000001_200000000)x3[0.20]")
k = construct("male", 2, 0.80, [(X, None, None, 2, 0.25)])
expect("X gained in a quarter of the cells of a male", k, "47,XY,+X", "Xp22.33q28(1_156000000)x2[0.25]")
k = construct("male", 4, 0.60, [("chr7", None, None, 3, 0.20)])
check("on a level of four copies the share of a loss in one cell of five is read against four copies",
      k["iscn_array"].endswith("7p22.3q36.3(1_159000000)x3[0.20]"), k["iscn_array"])
whole = {"total_copies": 1, "copies_against": 2, "chrom": "chr4", "start": 163 * MB, "end": 190 * MB}
ks = construct("male", 2, 0.80, [("chr4", 163, 190, 1, 0.80)])
check("against the copies of most of the genome the share is the cell fraction of the segment table",
      abs(float(ks["abnormalities"][0]["cell_fraction"])
          - fit.cell_fraction_from_depth(float(np.log2(1.2 / 2.0)), 27, SIGMA, 1, 2, 0.80)[0]) < 0.005,
      ks["abnormalities"][0]["cell_fraction"])

# ------------------------------------------------------------------ 7. one parent, other levels, no change, order
k = construct("male", 2, 0.80, [], one_parent=("chr16",))
expect("every copy of chromosome 16 from one parent: not in the karyotype-style line, hmz in the array-style line",
       k, "46,XY", "16p13.3q24.3(1_90000000)x2 hmz[share of cells not estimable]")
check("the line of megabases writes it", k["line"] == "46,XY,cnLOH(16)", k["line"])
check("a note says that one region was left out of the karyotype-style line",
      any(n.startswith("1 region(s)") for n in k["iscn_notes"]), str(k["iscn_notes"]))
check("the record says why the share of cells is not written",
      k["abnormalities"][0]["cell_fraction"] == "not estimable from depth: the number of copies is unchanged")
k = construct("male", 4, 0.50, [("chr7", None, None, 3, 0.50)])
expect("a level of four copies with one chromosome lost", k, "91<4n>,XXYY,-7",
       "(X,Y)x2,(1-22)x4[0.50],7p22.3q36.3(1_159000000)x3[0.50]")
check("a note says that the level is written first", any("holds 4 copies" in n for n in k["iscn_notes"]), str(k["iscn_notes"]))
k = construct("female", 4, 0.50, [])
expect("a level of four copies in a female, no change", k, "92<4n>,XXXX", "(X,1-22)x4[0.50]")
k = construct("male", 4, 0.50, [], flat=True)
expect("a level of four copies without an estimable purity", k, "92<4n>,XXYY", "(X,Y)x2,(1-22)x4[share of cells not estimable]")
k = construct("male", 2, 0.50, [], flat=True)
expect("no change, male", k, "46,XY", "(X,Y)x1,(1-22)x2")
k = construct("female", 2, 0.50, [], flat=True)
expect("no change, female", k, "46,XX", "(X,1-22)x2")
k = construct("not determined", 2, 0.50, [], flat=True)
expect("no change, sex not determined: the autosomes only", k, "46,XX", "(1-22)x2")
check("a note says that the sex is not determined", any(n.startswith("sex not determined") for n in k["iscn_notes"]),
      str(k["iscn_notes"]))
k = construct("male", 2, 0.80, [("chr5", 150, 170, 3, 0.80), ("chr5", 90, 140, 1, 0.80), ("chr5", 10, 25, 3, 0.80),
                                ("chr3", None, None, 3, 0.80)])
expect("several changes of one chromosome: by symbol, then from the short arm end; the array-style line by position", k,
       "47,XY,+3,del(5)(q14.3q31.2),dup(5)(p14.1p15.2),dup(5)(q32q35.1)",
       "3p26.3q29(1_198000000)x3[0.80],5p15.2p14.1(10000001_25000000)x3[0.80],5q14.3q31.2(90000001_140000000)x1[0.80],"
       "5q32q35.1(150000001_170000000)x3[0.80]")
check("every change of the record has its two terms", [t["label"] for t in k["iscn_terms_of_changes"]]
      == [c["label"] for c in k["abnormalities"]] and all(t["karyotype_style"] and t["array_style"]
                                                          for t in k["iscn_terms_of_changes"]))

# ------------------------------------------------------------------ 8. keywords of the table; the command
changed = dict(terms, band_order_karyotype="pter to qter")
k = construct("male", 2, 0.80, [("chr12", 10, 18, 1, 0.80)], terms_used=changed)
check("band order of the table: from the end of the short arm", k["iscn_karyotype"] == "46,XY,del(12)(p13.2p12.3)",
      k["iscn_karyotype"])
changed = dict(terms, array_whole_chromosome="({chrom})x{copies}")
k = construct("male", 2, 0.90, [("chr7", None, None, 1, 0.90)], terms_used=changed)
check("the short form of a whole chromosome is one cell of the table away", k["iscn_array"] == ARR + "(7)x1[0.90]",
      k["iscn_array"])
changed = dict(terms, sex_chromosomes_listed="last", structural_terms_order="position")
k = construct("female", 2, 0.75, [(X, None, None, 1, 0.75), ("chr5", 150, 170, 3, 0.75), ("chr5", 90, 140, 1, 0.75)],
              terms_used=changed)
check("sex chromosomes last and terms by position, when the table says so",
      k["iscn_karyotype"] == "45,X,del(5)(q14.3q31.2),dup(5)(q32q35.1),-X", k["iscn_karyotype"])
changed = dict(terms, one_parent_karyotype="hmz({chrom})({bands})")
k = construct("male", 2, 0.80, [], one_parent=("chr16",), terms_used=changed)
check("a pattern in the cell of one parent is written", k["iscn_karyotype"] == "46,XY,hmz(16)(p13.3q24.3)", k["iscn_karyotype"])

# a change inside one band: the band twice in the karyotype-style line, once in the array-style line
record = construct("male", 2, 0.80, [("chr5", 90, 140, 0, 0.80)])
one_band = copy.deepcopy(record)
one_band["abnormalities"][0].update(chrom="chr9", arm="p", start=21 * MB, end=22 * MB, reaches_end_of_arm="no")
out = iscn.lines(one_band, cyto, terms, BUILD)
check("a deletion inside one band", (out["iscn_karyotype"], out["iscn_array"])
      == ("46,XY,del(9)(p21.3p21.3)x2", ARR + "9p21.3(21000001_22000000)x0[0.80]"), str(both(out)))
check("without a cytoband table the cells say that the lines were not written",
      iscn.not_written(terms)["iscn_karyotype"] == terms["not_written"]
      and iscn.not_written(None)["iscn_array"].startswith("not written"))

with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    k = construct("male", 2, 0.80, [("chr7", None, None, 1, 0.80), ("chr4", 163, 190, 1, 0.30)])
    with open(tmp / "k.json", "w") as fh:
        json.dump(k, fh, default=str)
    cmd = [PYTHON, str(SCRIPT), "--karyotype", str(tmp / "k.json"), "--cytobands", str(CYTOBANDS), "--terms", str(TERMS),
           "--genome-build", BUILD]
    p = subprocess.run(cmd, capture_output=True, text=True)
    printed = p.stdout.split("\n")
    check("the command writes the two lines of a record again", p.returncode == 0 and tuple(printed[:2]) == both(k),
          p.stderr[-300:] + p.stdout[:300])
    old = {key: v for key, v in k.items() if key not in ("sex", "x_chromosome")}
    with open(tmp / "old.json", "w") as fh:
        json.dump(old, fh, default=str)
    cmd[3] = str(tmp / "old.json")
    p = subprocess.run(cmd, capture_output=True, text=True)
    check("a record written before the two lines were stops the command", p.returncode != 0 and "ISCN" in p.stderr,
          p.stderr[-300:])

    # -------------------------------------------------------------- 9. through the fit
    bins = sim.synthetic_bins()
    cn = sim.copies(bins, True, {"chr7": 1}, ())
    counts = sim.simulate_counts(bins, cn, True, 0.78, 411, 320.0)
    paths = sim.write_inputs(tmp, "m7", bins, counts, True)
    index = sim.run_fit(tmp, "m7", paths)
    check("the fit without a cytoband table: both cells say that the lines were not written",
          all(r["iscn_karyotype"].startswith("not written") and r["iscn_array"].startswith("not written") for r in index),
          index[0]["iscn_karyotype"])
    args = ["--cytobands", str(CYTOBANDS), "--iscn-terms", str(TERMS), "--genome-build", BUILD]
    with_lines = sim.run_fit(tmp, "m7", paths, extra=args)
    d = [r for r in with_lines if r["default"] == "yes"][0]
    check("the fit: the default of a simulated genome with chromosome 7 lost", d["iscn_karyotype"] == "45,XY,-7"
          and sim.line_of(d) == "45,XY,-7", d["iscn_karyotype"])
    m = re.fullmatch(r"arr\[GRCh38\] 7p22\.3q36\.3\((\d+)_(\d+)\)x1\[(0\.\d\d)\]", d["iscn_array"])
    check("the fit: its array-style line gives build, bands, bases, copies and the share of cells",
          m is not None and abs(float(m.group(3)) - 0.78) <= 0.05 and int(m.group(1)) % MB == 1, d["iscn_array"])
    skip = ("iscn_karyotype", "iscn_array")
    check("the fit: the two lines change no other cell of the index",
          [{c: v for c, v in r.items() if c not in skip} for r in index]
          == [{c: v for c, v in r.items() if c not in skip} for r in with_lines])
    check("the fit: every hypothesis has both lines",
          all(r["iscn_array"].startswith(ARR) and re.match(r"\d+(<\dn>)?,", r["iscn_karyotype"]) for r in with_lines),
          "; ".join(r["iscn_karyotype"] for r in with_lines))
    text = (tmp / f"m7.cn_h{d['hypothesis']}.karyotype.txt").read_text().split("\n")
    check("the fit: the text file of a hypothesis holds the three lines",
          text[0] == d["karyotype"] and text[1] == "iscn_karyotype: " + d["iscn_karyotype"]
          and text[2] == "iscn_array: " + d["iscn_array"], str(text))
    with open(tmp / f"m7.cn_h{d['hypothesis']}.karyotype.json") as fh:
        rec = json.load(fh)
    check("the fit: the record of a hypothesis holds the lines, the notes, the sex and the share of cells of every change",
          rec["iscn_karyotype"] == d["iscn_karyotype"] and rec["iscn_notes"] and rec["sex"] == "male"
          and all("cell_fraction" in c and "copies_against" in c for c in rec["abnormalities"]), str(sorted(rec)))
    p = subprocess.run([PYTHON, str(REPO / "bin" / "copy_number_fit.py"), "--sample", "m7", "--bins", str(paths["bins"]),
                        "--rules", str(sim.RULES), "--classes", str(sim.CLASSES), "--lesions", str(sim.LESIONS),
                        "--out-dir", str(tmp / "partly"), "--cytobands", str(CYTOBANDS)], capture_output=True, text=True)
    check("the fit: a cytoband table without the table of terms and the build stops the step",
          p.returncode != 0 and "together" in p.stderr, p.stderr[-300:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
