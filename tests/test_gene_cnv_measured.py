#!/usr/bin/env python3
"""
test_gene_cnv_measured.py

What the gene-level copy number step (bin/call_gene_cnv.py with a rules
table) writes as measured over the bins of a region, on the small
constructed alignments of tests/gene_cnv_sim.py. Nothing here is a real
sample, a real region or a real coordinate.

the cells (bin/gene_cnv_describe.py, measured_cells)
  1. the median depth of the sample, that depth over its autosomal median,
     the share of its bins with cover; the last two for every run-mate,
     against the run-mate's own median; a run-mate without a value or
     without a median reads "not assessed"; no run-mate, "not applicable"
the step
  2. every row of the table of regions holds the five cells; the sample's
     are those of the per-bin table, the run-mates' those of its run-mate
     columns, in the same order
  3. the order of the run-mates on the command line changes nothing
  4. a region that is empty here and has cover in the reference: the row
     holds the level, ratio and copies that were measured, not the value
     fixed beforehand, and shows that the run-mates have cover
  5. a region that is not enriched: the row of the table of regions that
     cannot be read holds the run-mates' depth and cover
  6. one run-mate, and none: the cells hold one value, or say that there is
     none; without a reference the empty region cannot be told from a
     region that is not enriched and is listed, with its depth
  7. without a rules table none of these columns is written
the head of the tables and the rules table
  8. the head states the share of covered bins a region needs and the floor
     of the logarithm, which is the one the step applies; the notes of the
     two tables name the columns
"""
import gzip
import os
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "bin"))
import gene_cnv_sim as sim  # noqa: E402
import gene_cnv_describe as describe  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "call_gene_cnv.py"
RULES = REPO / "assets" / "gene_cnv_rules.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"
RUN_MATE_MEASURED = ["run_mate_depths_over_autosomal_median", "run_mate_covered_shares"]
MEASURED = ["median_depth", "depth_over_autosomal_median", "covered_share"] + RUN_MATE_MEASURED
COVERED_AT = 0.25          # --min-covered-fraction, the default of the step
REGION_NEEDS = 0.5         # --min-covered-bins, the default of the step

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def table(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    notes = [ln for ln in lines if ln.startswith("# ")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("# ")]
    return notes, body[0], [dict(zip(body[0], r)) for r in body[1:]]


def near(text, value, tolerance):
    try:
        return abs(float(text) - value) <= tolerance
    except ValueError:
        return False


def run(paths, out, mates=("mate1", "mate2"), rules=RULES):
    out.mkdir(parents=True, exist_ok=True)
    cmd = [PYTHON, str(SCRIPT), "--bam", str(paths["sample"]), "--panel-bed", str(paths["panel"]),
           "--sample", "S", "--out-prefix", str(out / "S"), "--gff", str(paths["gff"]), "--plot-genes", "none"]
    for m in mates:
        cmd += ["--reference-bam", str(paths[m])]
    if rules:
        cmd += ["--rules-table", str(rules)]
    return subprocess.run(cmd, capture_output=True, text=True)


# ---- 1. the cells
rules = describe.read_rules(RULES)
positions = [0, 1000, 2000, 3000]
own = [40.0, 44.0, 4.0, 0.0]
mate_a = {("c", 0): 80.0, ("c", 1000): 100.0, ("c", 2000): 120.0, ("c", 3000): 10.0}
mate_b = {("c", 0): 0.0, ("c", 1000): 0.0, ("c", 2000): 30.0, ("c", 3000): 30.0}
cells = describe.measured_cells(rules, own, 40.0, COVERED_AT, [mate_a, mate_b], [100.0, 60.0], "c", positions)
check("the sample: median depth, that depth over the autosomal median, share of bins with cover",
      (cells["median_depth"], cells["depth_over_autosomal_median"], cells["covered_share"]) ==
      ("22.0", "0.550", "0.500"), cells)
check("every run-mate: depth over its own autosomal median and share of bins with cover, in the order given",
      (cells["run_mate_depths_over_autosomal_median"], cells["run_mate_covered_shares"]) ==
      ("0.900;0.250", "0.750;0.500"), cells)
check("the five cells and no other", list(cells) == MEASURED)
cells = describe.measured_cells(rules, own, 40.0, COVERED_AT, [mate_a, {}, mate_b], [0.0, 60.0, 60.0], "c", positions)
check("a run-mate without an autosomal median, or without a value over the bins, reads not assessed",
      (cells["run_mate_depths_over_autosomal_median"], cells["run_mate_covered_shares"]) ==
      ("not assessed;not assessed;0.250", "not assessed;not assessed;0.500"), cells)
partial = {("c", 0): 30.0, ("c", 1000): 90.0}
cells = describe.measured_cells(rules, own, 40.0, COVERED_AT, [partial], [60.0], "c", positions)
check("a run-mate with a value in some bins: the median of those, and cover in that share of all bins",
      (cells["run_mate_depths_over_autosomal_median"], cells["run_mate_covered_shares"]) == ("1.000", "0.500"), cells)
cells = describe.measured_cells(rules, own, 40.0, COVERED_AT, [], [], "c", positions)
check("no run-mate: not applicable",
      (cells["run_mate_depths_over_autosomal_median"], cells["run_mate_covered_shares"]) ==
      ("not applicable", "not applicable"), cells)

with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    paths = sim.write_run(tmp / "run")

    # ---- 2. every row of the table of regions
    out = tmp / "both"
    p = run(paths, out)
    check("the step runs", p.returncode == 0, p.stderr[-400:])
    notes, header, regions = table(out / "S.gene_cnv.tsv")
    _, bin_header, bins = table(out / "S.gene_cnv_bins.tsv.gz")
    check("the table of regions holds the five columns, before the two of the reference",
          header[-7:] == MEASURED + ["reference_kind", "reference_n"], str(header))
    check("the per-bin table has a column for each of the two run-mates",
          [c for c in bin_header if c.startswith("run_mate_")] == ["run_mate_1", "run_mate_2"], str(bin_header))
    by_region = {}
    for b in bins:
        by_region.setdefault(b["region"], []).append(b)
    own_ok = mates_ok = True
    detail = ""
    for r in regions:
        rb = by_region[r["region"]]
        depth = statistics.median(float(b["depth"]) for b in rb)
        over = statistics.median(float(b["depth_over_autosomal_median"]) for b in rb)
        share = sum(b["covered"] == "yes" for b in rb) / len(rb)
        if not (near(r["median_depth"], depth, 0.06) and near(r["depth_over_autosomal_median"], over, 0.002)
                and near(r["covered_share"], share, 0.0006)):
            own_ok, detail = False, f"{r['region']}: {r['median_depth']} {depth}; {r['covered_share']} {share}"
        depths, shares = r["run_mate_depths_over_autosomal_median"].split(";"), r["run_mate_covered_shares"].split(";")
        for i, column in enumerate(("run_mate_1", "run_mate_2")):
            values = [float(b[column]) for b in rb]
            if not (len(depths) == len(shares) == 2 and near(depths[i], statistics.median(values), 0.002) and
                    near(shares[i], sum(v >= COVERED_AT for v in values) / len(values), 0.0006)):
                mates_ok, detail = False, f"{r['region']} {column}: {depths} {shares}"
    check("the sample's cells are those of its bins in the per-bin table", own_ok and len(regions) >= 8, detail)
    check("the run-mates' cells are those of the run-mate columns of the per-bin table, in the same order",
          mates_ok, detail)
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(out / "S.gene_cnv.tsv")], capture_output=True, text=True)
    check("no empty cell in the table of regions", q.returncode == 0, q.stderr[-200:])
    chrom, start, end = sim.LOSS_G_MATE
    g = [r for r in regions if r["chrom"] == chrom and int(r["start"]) < end and start < int(r["end"])]
    check("the tables say nothing about which run-mate is which: values only",
          g and not any("mate1" in v or "mate2" in v for r in regions for v in r.values()))

    # ---- 3. the order of the run-mates on the command line
    swapped = tmp / "swapped"
    p = run(paths, swapped, mates=("mate2", "mate1"))
    check("run-mates given in the other order: the same table of regions",
          p.returncode == 0 and (swapped / "S.gene_cnv.tsv").read_bytes() == (out / "S.gene_cnv.tsv").read_bytes())
    check("and the same table of regions that cannot be read",
          (swapped / "S.gene_cnv_uninformative.tsv").read_bytes() ==
          (out / "S.gene_cnv_uninformative.tsv").read_bytes())

    # ---- 4. a region that is empty here and has cover in the reference
    chrom, start, end = sim.EMPTY_H
    empty = [r for r in regions if r["chrom"] == chrom and int(r["start"]) < end and start < int(r["end"])]
    check("the empty region has one row, called by the rule of cover",
          len(empty) == 1 and empty[0]["call"] == "HOMOZYGOUS_LOSS", str(empty))
    e = empty[0] if empty else {}
    rb = by_region.get(e.get("region"), [])
    level = statistics.median(float(b["log2_own"]) for b in rb) if rb else 0.0
    base = float(e.get("chrom_baseline", "0"))
    check("its level against the panel is the one measured over its bins",
          e and near(e["log2_vs_panel"], level, 0.002), (e.get("log2_vs_panel"), level))
    check("its level against the chromosome is that less the level of the chromosome",
          e and near(e["median_log2"], level - base, 0.002), (e.get("median_log2"), level, base))
    check("the level is not the value fixed beforehand",
          e and not near(e["median_log2"], -3.0 - base, 0.5), e.get("median_log2"))
    check("ratio and copies follow from the level", e and near(e["ratio"], 2 ** (level - base), 0.001) and
          near(e["copy_number"], 2 * 2 ** (level - base), 0.01), (e.get("ratio"), e.get("copy_number")))
    check("the row shows that the region is empty here: no depth, no bin with cover",
          e and near(e["median_depth"], 0.0, 0.5) and near(e["covered_share"], 0.0, REGION_NEEDS - 0.01), e)
    check("and that both run-mates have depth and cover there",
          e and all(near(v, 1.0, 0.25) for v in e["run_mate_depths_over_autosomal_median"].split(";")) and
          all(float(v) >= REGION_NEEDS for v in e["run_mate_covered_shares"].split(";")), e)

    # ---- 5. a region that is not enriched
    _, u_header, listed = table(out / "S.gene_cnv_uninformative.tsv")
    check("the table of regions that cannot be read holds the run-mates' two columns before the reason",
          u_header[-5:] == RUN_MATE_MEASURED + ["reason", "reference_kind", "reference_n"], str(u_header))
    unenriched = [r for r in listed if r["region"] in sim.UNENRICHED]
    check("the region that is not enriched is listed, empty here and in the reference",
          len(unenriched) == len(sim.UNENRICHED) and
          all(r["reason"] == "empty here and in the reference, so unenriched" for r in unenriched), str(listed))
    check("its row shows that neither run-mate has cover there",
          unenriched and all(len(r["run_mate_covered_shares"].split(";")) == 2 and
                             all(float(v) < REGION_NEEDS for v in r["run_mate_covered_shares"].split(";")) and
                             all(float(v) < COVERED_AT for v in r["run_mate_depths_over_autosomal_median"].split(";"))
                             for r in unenriched), str(unenriched))
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(out / "S.gene_cnv_uninformative.tsv")],
                       capture_output=True, text=True)
    check("no empty cell in that table", q.returncode == 0, q.stderr[-200:])

    # ---- 6. one run-mate, and none
    single = tmp / "single"
    p = run(paths, single, mates=("mate2",))
    _, _, rows_single = table(single / "S.gene_cnv.tsv")
    check("one run-mate: one value in each run-mate cell",
          p.returncode == 0 and rows_single and
          all(";" not in r["run_mate_covered_shares"] and near(r["run_mate_covered_shares"], 0.5, 0.5)
              for r in rows_single), p.stderr[-300:])
    alone = tmp / "alone"
    p = run(paths, alone, mates=())
    _, _, rows_alone = table(alone / "S.gene_cnv.tsv")
    check("no run-mate: the run-mate cells say that there is none; the sample's own are written",
          p.returncode == 0 and rows_alone and
          all((r["run_mate_depths_over_autosomal_median"], r["run_mate_covered_shares"]) ==
              ("not applicable", "not applicable") and near(r["covered_share"], 0.75, 0.25) for r in rows_alone),
          p.stderr[-300:])
    _, _, listed_alone = table(alone / "S.gene_cnv_uninformative.tsv")
    here = [r for r in listed_alone if r["chrom"] == chrom and r["region"] == e.get("region")]
    check("no run-mate: the empty region cannot be told from one that is not enriched and is listed with its depth",
          len(here) == 1 and near(here[0]["median_depth"], 0.0, 0.5) and
          here[0]["run_mate_covered_shares"] == "not applicable" and
          not any(r["region"] == e.get("region") for r in rows_alone), str(here))

    # ---- 7. without a rules table
    plain = tmp / "plain"
    p = run(paths, plain, rules=None)
    _, plain_header, plain_rows = table(plain / "S.gene_cnv.tsv")
    _, plain_u, _ = table(plain / "S.gene_cnv_uninformative.tsv")
    check("without a rules table none of the columns is written",
          p.returncode == 0 and not set(MEASURED) & set(plain_header) and not set(RUN_MATE_MEASURED) & set(plain_u))
    fixed = [r for r in plain_rows if r["call"] == "HOMOZYGOUS_LOSS"]
    check("and the empty region is written as it always was",
          len(fixed) == 1 and (fixed[0]["ratio"], fixed[0]["copy_number"]) == ("0.000", "0.00"), str(fixed))

    # ---- 8. the head of the tables
    head = " ".join(notes)
    check("the head states the share of covered bins a region needs and the floor of the logarithm",
          f"a bin counts as covered at {COVERED_AT} of the autosomal median" in head and
          f"a region is read where at least {REGION_NEEDS} of its bins are covered" in head and
          f"a bin without reads is taken at {describe.DEPTH_FLOOR}x before the logarithm" in head, head[-600:])

script = SCRIPT.read_text()
check("the floor stated is the one the step applies to the depth of a bin",
      re.search(r"np\.log2\(max\(depth, ([0-9.]+)\) / exp_self\)", script) and
      float(re.search(r"np\.log2\(max\(depth, ([0-9.]+)\) / exp_self\)", script).group(1)) == describe.DEPTH_FLOOR)
check("the defaults this test reads against are those of the step",
      re.search(r'"--min-covered-fraction", type=float, default=0\.25,', script) and
      re.search(r'"--min-covered-bins", type=float, default=0\.5,', script))
with open(RULES) as fh:
    table_rows = {ln.split("\t")[0]: ln.split("\t")[1] for ln in fh if not ln.startswith("#") and "\t" in ln}
check("the note of the table of regions names the five columns and says what the row of an empty region holds",
      all(c in table_rows["note_regions"] for c in MEASURED) and "HOMOZYGOUS_LOSS" in table_rows["note_regions"]
      and "the ones measured" in table_rows["note_regions"])
check("the note of the table of regions that cannot be read names the run-mates' two columns",
      all(c in table_rows["note_uninformative"] for c in RUN_MATE_MEASURED))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
