#!/usr/bin/env python3
"""
test_gene_cnv_expected.py

The copies a sample is expected to hold on the sex chromosomes, in the
gene-level copy number step (bin/call_gene_cnv.py with a rules table and the
table of SAMPLE_SEX), on small constructed alignments (tests/gene_cnv_sim.py)
and constructed sex tables written by bin/sample_sex.py. Nothing here is a
real sample, a real region or a real coordinate.

the rule (bin/gene_cnv_describe.py, Expected)
  1. two copies on an autosome; on X and Y what the table gives for the
     sample; a region of X present twice in either sex holds two copies and
     is read against the share of its reads that are kept (here the fallback
     of the rules table: no table of the quality step is given; the share of
     a sample is tested in tests/test_gene_cnv_kept_share.py); no copy in the
     masked part of Y and on Y in a female sample, and such a place is not
     read; a sample whose sex is not determined, and a run without a table,
     expect nothing on X and Y
  2. copies are counted from those expected; refused: a reference the table
     does not name, a table that names other sex chromosomes, a share of
     reads kept that is not above 0 and at most 1
the step, a sample with one X (constructed run of tests/test_gene_cnv.py)
  3. read as male: the region on X is expected once and reads one copy; the
     chromosome row of X the same; autosomal rows are what they are without
     a table; the head of every table states the sex and where it is from
  4. read as female: the same depth reads a loss, one copy of two
  5. not determined: nothing is expected on X, no copies are stated, and
     every other cell is as without a table
  6. the region touches a region present twice in either sex: two copies
     expected, depth read against the fallback share, and the row says that
     it is the fallback; with a fallback of 1 the same depth reads a loss
  7. the table is read only with a rules table; with a table the reference
     label is needed
the step, a run with a region on Y and a change on X
  8. a male sample: a gain of one copy inside the region on X reads two
     copies of one expected; Y at twice the depth of one copy reads a gain,
     two copies of one expected; the segments carry the copies expected
  9. a female sample: a loss of one copy inside the region on X reads one
     copy of two; the region on Y is not read and is listed with its depth,
     empty or not; in the masked part of Y the same holds for any sample
 10. a male sample whose region on Y is empty while its run-mates have it:
     the row of the loss carries what was expected
the step in the pipeline
 11. the module hands the table and the label of the T2T reference to the
     script, only with a rules table, and names the reader the scripts
     import; the T2T subworkflow joins the table of SAMPLE_SEX to every
     sample and hands a panel without a rules table the placeholder
 12. the rules table: the fallback share of reads kept is a provisional row
     with its basis, and every wording the columns use is a row
"""
import csv
import gzip
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "bin"))
import gene_cnv_sim as sim  # noqa: E402
import gene_cnv_describe as describe  # noqa: E402
import sex_table  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "call_gene_cnv.py"
SEX = REPO / "bin" / "sample_sex.py"
RULES = REPO / "assets" / "gene_cnv_rules.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"
NOT_STATED = "not stated: the copies expected here are not determined"

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


# Reference "ta": the first 10 kb of X are present twice, the first 10 kb of Y masked: no region of
# the constructed panel touches either. Reference "tb": the first 60 kb of X (the region on X
# touches it) and the whole of Y.
SEX_RULES = ("key\tvalue\nx_chromosome\tchrX\ny_chromosome\tchrY\nautosomes\tchr1,chr2,chr3\n"
             "male_min_y_to_autosome\t0.15\nfemale_max_y_to_autosome\t0.08\nfemale_min_x_to_autosome\t0.75\n"
             "min_autosomal_reads\t1000\n"
             "x_two_copy_regions_ta\tchrX:1-10000\ny_masked_regions_ta\tchrY:1-10000\n"
             "x_two_copy_regions_tb\tchrX:1-60000\ny_masked_regions_tb\tchrY:1-200000\n")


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


with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    (tmp / "sex_rules.tsv").write_text(SEX_RULES)

    def sex_file(name, x, y, sheet="", rules="sex_rules.tsv"):
        per_base = 30000 / 3_000_000
        (tmp / "idx.tsv").write_text("\n".join(
            ["chr1\t1000000\t10000\t0", "chr2\t1000000\t10000\t0", "chr3\t1000000\t10000\t0",
             f"chrX\t500000\t{round(x * per_base * 500000)}\t0", f"chrY\t500000\t{round(y * per_base * 500000)}\t0",
             "*\t0\t0\t3"]) + "\n")
        p = subprocess.run([PYTHON, str(SEX), "--sample", "S", "--sheet-sex", sheet, "--idxstats", str(tmp / "idx.tsv"),
                            "--measured-on", "test alignment", "--rules-table", str(tmp / rules), "--out",
                            str(tmp / name)], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        return tmp / name

    male = sex_file("male.tsv", 0.50, 0.40)
    male_sheet = sex_file("male_sheet.tsv", 1.00, 0.00, sheet="male")
    female = sex_file("female.tsv", 1.00, 0.00)
    undecided = sex_file("undecided.tsv", 0.50, 0.11)
    rules = describe.read_rules(RULES)

    # ---- 1, 2. the rule
    def expect(sex_path, label="ta"):
        return describe.Expected(rules, sex_table.read(sex_path) if sex_path else None, label, "chrX", "chrY")

    def cells(place):
        return place.copies, place.share, place.read

    m, f, u, none = expect(male), expect(female), expect(undecided), expect(None, None)
    check("an autosome holds two copies whatever the sex",
          all(cells(e.at("chr2", 0, 5000)) == ("2", 1.0, True) and cells(e.chromosome("chr2")) == ("2", 1.0, True)
              for e in (m, f, u, none)))
    check("X in a male: one copy, read against half the autosomal depth",
          cells(m.at("chrX", 20000, 150000)) == ("1", 0.5, True) and cells(m.chromosome("chrX")) == ("1", 0.5, True))
    check("Y in a male: one copy", cells(m.at("chrY", 20000, 80000)) == ("1", 0.5, True) and
          cells(m.chromosome("chrY")) == ("1", 0.5, True))
    check("X in a female: two copies", cells(f.at("chrX", 20000, 150000)) == ("2", 1.0, True))
    check("Y in a female: no copy, not read, and the row says why",
          cells(f.at("chrY", 20000, 80000)) == ("0", 0.5, False) and cells(f.chromosome("chrY")) == ("0", 0.5, False) and
          f.at("chrY", 20000, 80000).basis ==
          "no copy of this chromosome is expected in a sample read as female (SAMPLE_SEX: depth); depth, where "
          "there is any, is read against one copy", f.at("chrY", 20000, 80000).basis)
    check("a region that touches a part of X present twice: two copies in either sex, read against the share kept",
          cells(m.at("chrX", 9999, 20000)) == ("2", 0.5, True) and cells(f.at("chrX", 9999, 20000)) == ("2", 0.5, True)
          and cells(u.at("chrX", 0, 5000)) == ("2", 0.5, True) and
          m.at("chrX", 0, 5000).basis.startswith("region of the X chromosome present twice in either sex; depth read "
                                                 "against 0.5 of what two copies give"))
    check("one base past such a part the sample's own copies are expected",
          cells(m.at("chrX", 10000, 20000)) == ("1", 0.5, True))
    check("the masked part of Y: no copy in a male, not read; a region that reaches out of it is read",
          cells(m.at("chrY", 0, 10000)) == ("0", 0.5, False) and
          m.at("chrY", 0, 10000).basis.startswith("masked part of the Y chromosome of this reference") and
          cells(m.at("chrY", 0, 10001)) == ("1", 0.5, True))
    check("the regions are those of the reference asked for",
          cells(expect(male, "tb").at("chrX", 20000, 150000)) == ("2", 0.5, True) and
          cells(expect(male, "tb").at("chrY", 20000, 80000)) == ("0", 0.5, False))
    check("a sample whose sex is not determined expects nothing on X and Y, and says so",
          cells(u.at("chrX", 20000, 150000)) == ("not determined", None, True) and
          cells(u.at("chrY", 20000, 80000)) == ("not determined", 1.0, True) and
          cells(u.chromosome("chrX")) == ("not determined", None, True) and
          cells(u.chromosome("chrY")) == ("not determined", 1.0, True) and
          u.at("chrX", 20000, 150000).basis.startswith("the sex of the sample is not determined (SAMPLE_SEX: depth)"))
    check("without a table nothing is expected on X and Y either",
          cells(none.at("chrX", 20000, 150000)) == ("not determined", None, True) and
          none.at("chrX", 20000, 150000).basis.startswith("no table of the sample's sex was given"))
    check("the basis names the source of the sex",
          m.at("chrX", 20000, 150000).basis == "sex chromosome of a sample read as male (SAMPLE_SEX: depth)" and
          expect(male_sheet).at("chrX", 20000, 150000).basis ==
          "sex chromosome of a sample read as male (SAMPLE_SEX: sample sheet)")
    check("the cells of a row", m.at("chrX", 20000, 150000).cells(rules) ==
          {"copies_expected": "1", "depth_share_expected": "0.5",
           "copies_expected_basis": "sex chromosome of a sample read as male (SAMPLE_SEX: depth)"} and
          u.at("chrX", 20000, 150000).cells(rules)["depth_share_expected"] == "own level of the chromosome" and
          u.at("chrY", 20000, 150000).cells(rules)["depth_share_expected"] == "1" and
          u.at("chrY", 20000, 150000).copy_number(rules, 2.0) == NOT_STATED)
    check("copies are counted from those expected",
          m.at("chr1", 0, 10).copy_number(rules, 2.0) == "2.00" and m.at("chrX", 20000, 150000).copy_number(rules, 2.0) == "1.00"
          and m.at("chrX", 20000, 150000).copy_number(rules, 4.0) == "2.00" and
          f.at("chrX", 20000, 150000).copy_number(rules, 1.0) == "1.00" and
          u.at("chrX", 20000, 150000).copy_number(rules, 2.0) == NOT_STATED and
          f.at("chrY", 20000, 80000).copy_number(rules, 2.0) == "1.00")
    check("the head line says the sex, its source, the reference and the share",
          m.statement() == "sex of the sample: male (SAMPLE_SEX: depth); copies expected on the sex chromosomes from "
                           "that table, regions of the reference 'ta'; a region of chrX present twice in either sex "
                           "is read against 0.5 of what two copies give: fallback value of the rules table, no table of the quality step was given for this sample" and
          none.statement().startswith("no table of the sample's sex was given"), m.statement())

    def refused(make):
        try:
            make()
        except SystemExit as exc:
            return exc.code not in (0, None)
        return False

    check("a reference the table does not name is refused", refused(lambda: expect(male, "tz")))
    check("a table with a reference label and none asked for is refused", refused(lambda: expect(male, None)))
    check("a table that names other sex chromosomes is refused", refused(
        lambda: describe.Expected(rules, sex_table.read(male), "ta", "cU", "cV")))
    for bad in ("0", "1.5", "-0.5"):
        (tmp / "rules_bad.tsv").write_text(RULES.read_text().replace(
            "two_copy_region_kept_share_fallback\t0.5\t", f"two_copy_region_kept_share_fallback\t{bad}\t"))
        check(f"a share of reads kept of {bad} is refused", refused(
            lambda: describe.Expected(describe.read_rules(tmp / "rules_bad.tsv"), None, None, "chrX", "chrY")))

    # ---- the step
    def run(paths, out, sex=None, label="ta", rules_table=RULES, extra=()):
        out.mkdir(parents=True, exist_ok=True)
        cmd = [PYTHON, str(SCRIPT), "--bam", str(paths["sample"]), "--panel-bed", str(paths["panel"]),
               "--sample", "S", "--out-prefix", str(out / "S"), "--gff", str(paths["gff"]), "--plot-genes", "none",
               "--reference-bam", str(paths["mate1"]), "--reference-bam", str(paths["mate2"])]
        if rules_table:
            cmd += ["--rules-table", str(rules_table)]
        if sex:
            cmd += ["--sex-table", str(sex)]
            if label:
                cmd += ["--sex-reference", label]
        return subprocess.run(cmd + list(extra), capture_output=True, text=True)

    def rows_of(out, name):
        return table(out / f"S.{name}.tsv")[2]

    def one(out, name, **where):
        found = [r for r in rows_of(out, name) if all(r[k] == v for k, v in where.items())]
        return found[0] if len(found) == 1 else {}

    paths = sim.write_run(tmp / "run")
    plain = tmp / "plain"
    p = run(paths, plain)
    assert p.returncode == 0, p.stderr

    # ---- 3. read as male
    out = tmp / "male"
    p = run(paths, out, male)
    check("the step runs with the table of a male sample", p.returncode == 0, p.stderr[-400:])
    x = one(out, "gene_cnv", region="SIMX")
    check("male: the region on X is expected once, read against half the autosomal depth",
          x and (x["copies_expected"], x["depth_share_expected"], x["copies_expected_basis"]) ==
          ("1", "0.5", "sex chromosome of a sample read as male (SAMPLE_SEX: depth)"), x)
    check("male: it reads one copy and no change", x and near(x["copy_number"], 1.0, 0.15) and x["call"] == "NEUTRAL" and
          near(x["log2_vs_panel"], 0.0, 0.2), x)
    cx = one(out, "chrom_cnv", chrom="chrX")
    check("male: the chromosome row of X is read against the autosomes: one copy of one expected, no change",
          cx and cx["copies_expected"] == "1" and near(cx["copy_number"], 1.0, 0.15) and cx["call"] == "NEUTRAL" and
          near(cx["median_log2"], 0.0, 0.2), cx)
    for name in ("chrom_cnv", "gene_cnv"):
        with_table = [r for r in rows_of(out, name) if r["chrom"] != "chrX"]
        without = [r for r in rows_of(plain, name) if r["chrom"] != "chrX"]
        check(f"male: the autosomal rows of {name} are what they are without a table", with_table == without and
              len(without) >= 3)
    for name in ("chrom_cnv", "gene_cnv", "gene_cnv_segments", "gene_cnv_bins"):
        suffix = ".tsv.gz" if name == "gene_cnv_bins" else ".tsv"
        notes = table(out / f"S.{name}{suffix}")[0]
        check(f"male: the head of {name} states the sex, its source and the reference",
              any(n == "# sex of the sample: male (SAMPLE_SEX: depth); copies expected on the sex chromosomes from "
                       "that table, regions of the reference 'ta'; a region of chrX present twice in either sex is "
                       "read against 0.5 of what two copies give: fallback value of the rules table, no table of the quality step was given for this sample" for n in notes), notes[-3:])
        q = subprocess.run([PYTHON, str(CELLS), "--table", str(out / f"S.{name}{suffix}")], capture_output=True, text=True)
        check(f"male: no empty cell in {name}", q.returncode == 0, q.stderr[-200:])
    check("male: the step says in its log what it expects", "sex of the sample: male (SAMPLE_SEX: depth)" in p.stderr and
          "one X" not in p.stderr, p.stderr[:300])
    check("without a table the log keeps its old line", "(one X)" in run(paths, tmp / "legacy", rules_table=None).stderr)
    bins_x = [r for r in table(out / "S.gene_cnv_bins.tsv.gz")[2] if r["chrom"] == "chrX"]
    values = sorted(float(r["log2_own"]) for r in bins_x)
    check("male: the bins of X are read against one copy", bins_x and abs(values[len(values) // 2]) < 0.25,
          values[len(values) // 2] if values else "no bin")
    segs = rows_of(out, "gene_cnv_segments")
    check("the segments carry the copies expected at their region, after the copies",
          segs and all(r["copies_expected"] == "2" for r in segs if r["chrom"] != "chrX") and
          table(out / "S.gene_cnv_segments.tsv")[1].index("copies_expected") ==
          table(out / "S.gene_cnv_segments.tsv")[1].index("copy_number") + 1)
    check("the segments of the autosomes are what they are without a table",
          [r for r in segs if r["chrom"] != "chrX"] == [r for r in rows_of(plain, "gene_cnv_segments") if r["chrom"] != "chrX"])
    p = run(paths, tmp / "male_sheet", male_sheet)
    check("the source of the sex is that of the table: here the sample sheet",
          p.returncode == 0 and one(tmp / "male_sheet", "gene_cnv", region="SIMX").get("copies_expected_basis") ==
          "sex chromosome of a sample read as male (SAMPLE_SEX: sample sheet)")

    # ---- 4. read as female
    out = tmp / "female"
    p = run(paths, out, female)
    x, cx = one(out, "gene_cnv", region="SIMX"), one(out, "chrom_cnv", chrom="chrX")
    check("female: two copies are expected on X and the depth of one reads a loss, one copy of two",
          p.returncode == 0 and x and (x["copies_expected"], x["depth_share_expected"]) == ("2", "1") and
          x["call"] == "LOSS" and near(x["copy_number"], 1.0, 0.15) and near(x["median_log2"], -1.0, 0.2), (p.stderr[-200:], x))
    check("female: the chromosome row of X says the same", cx and cx["copies_expected"] == "2" and cx["call"] == "LOSS" and
          near(cx["copy_number"], 1.0, 0.15), cx)

    # ---- 5. not determined
    out = tmp / "undecided"
    p = run(paths, out, undecided)
    x = one(out, "gene_cnv", region="SIMX")
    check("not determined: nothing is expected on X and no copies are stated",
          p.returncode == 0 and x and (x["copies_expected"], x["depth_share_expected"], x["copy_number"]) ==
          ("not determined", "own level of the chromosome", NOT_STATED) and
          x["copies_expected_basis"].startswith("the sex of the sample is not determined (SAMPLE_SEX: depth)"), x)
    px = one(plain, "gene_cnv", region="SIMX")
    check("not determined: every other cell of the row is as without a table",
          x and all(x[c] == px[c] for c in x if c not in ("copies_expected_basis",)), (x, px))
    check("not determined: the chromosome row of X states no copies",
          one(out, "chrom_cnv", chrom="chrX").get("copy_number") == NOT_STATED)

    # ---- 6. the region touches a region present twice
    out = tmp / "twice"
    p = run(paths, out, male, label="tb")
    x = one(out, "gene_cnv", region="SIMX")
    check("a region of X present twice: two copies expected, depth read against the fallback share, no change",
          p.returncode == 0 and x and (x["copies_expected"], x["depth_share_expected"]) == ("2", "0.5") and
          x["copies_expected_basis"] == "region of the X chromosome present twice in either sex; depth read against "
          "0.5 of what two copies give, the share of its reads kept during sequencing: fallback value of the rules table, no table of the quality step was given for this sample" and
          x["call"] == "NEUTRAL" and near(x["copy_number"], 2.0, 0.3), (p.stderr[-200:], x))
    check("the chromosome row of X is the chromosome outside such regions: one copy expected",
          one(out, "chrom_cnv", chrom="chrX").get("copies_expected") == "1")
    (tmp / "rules_all_kept.tsv").write_text(RULES.read_text().replace(
        "two_copy_region_kept_share_fallback\t0.5\t", "two_copy_region_kept_share_fallback\t1\t"))
    out = tmp / "twice_all_kept"
    p = run(paths, out, male, label="tb", rules_table=tmp / "rules_all_kept.tsv")
    x = one(out, "gene_cnv", region="SIMX")
    check("with a fallback of 1 the same depth reads a loss: the fallback is what the row of the rules table says",
          p.returncode == 0 and x and (x["copies_expected"], x["depth_share_expected"]) == ("2", "1") and
          x["call"] == "LOSS" and near(x["copy_number"], 1.0, 0.15), (p.stderr[-200:], x))

    # ---- 7. only with a rules table; the label is needed
    out = tmp / "no_rules"
    p = run(paths, out, male, rules_table=None)
    legacy = tmp / "legacy"
    check("without a rules table the sex table changes nothing: the four tables are the same bytes",
          p.returncode == 0 and all((out / f"S.{n}.tsv").read_bytes() == (legacy / f"S.{n}.tsv").read_bytes()
                                    for n in ("chrom_cnv", "gene_cnv", "gene_cnv_segments", "gene_cnv_uninformative")))
    p = run(paths, tmp / "no_label", male, label=None)
    check("a sex table without the label of the reference is refused", p.returncode != 0 and
          "--sex-table needs --sex-reference" in p.stderr, p.stderr[-200:])
    p = run(paths, tmp / "bad_label", male, label="tz")
    check("a label the table does not hold is refused", p.returncode != 0 and "'tz' was asked for" in p.stderr,
          p.stderr[-200:])
    p = run(paths, tmp / "absent", tmp / "absent.tsv")
    check("a sex table that is not there is refused", p.returncode != 0 and "ERROR" in p.stderr, p.stderr[-200:])

    # ---- 8 to 10. a run with a region on Y and a change on X
    contigs, panel = list(sim.CONTIGS), dict(sim.PANEL)
    try:
        sim.CONTIGS = contigs + [("chrY", 100_000)]
        sim.PANEL = dict(panel, SIMY=("chrY", 20_000, 80_000))
        y_run = tmp / "y_run"
        y_run.mkdir()
        base = {"panel": y_run / "panel.bed", "gff": y_run / "annotation.gff", "mate1": y_run / "mate1.bam",
                "mate2": y_run / "mate2.bam"}
        sim.write_panel(base["panel"])
        sim.write_gff(base["gff"])
        sim.write_sample(base["mate1"], 22)
        sim.write_sample(base["mate2"], 23)
        gain_x, loss_x, all_y = ("chrX", 60_000, 90_000), ("chrX", 60_000, 90_000), ("chrY", 0, 100_000)
        sim.write_sample(y_run / "male.bam", 21, gains=[gain_x + (1,)])
        sim.write_sample(y_run / "female.bam", 24, losses=[loss_x], empties=[all_y], x_copies=2)
        sim.write_sample(y_run / "female_with_y.bam", 25, x_copies=2)
        sim.write_sample(y_run / "male_no_y.bam", 26, empties=[all_y])
    finally:
        sim.CONTIGS, sim.PANEL = contigs, panel

    def y_paths(sample):
        return dict(base, sample=y_run / f"{sample}.bam")

    def inside(rows, region, start, end):
        return [r for r in rows if r["region"] == region and int(r["start"]) < end and start < int(r["end"])]

    # ---- 8. a male sample
    out = tmp / "y_male"
    p = run(y_paths("male"), out, male)
    check("the step runs on the run with a region on Y", p.returncode == 0, p.stderr[-400:])
    found = inside(rows_of(out, "gene_cnv_segments"), "SIMX", 60_000, 90_000)
    check("male: a gain of one copy inside the region on X reads two copies of one expected",
          len(found) == 1 and found[0]["call"] == "GAIN" and found[0]["copies_expected"] == "1" and
          near(found[0]["copy_number"], 2.0, 0.35), found)
    y = one(out, "gene_cnv", region="SIMY")
    check("male: the region on Y at twice the depth of one copy reads a gain, two copies of one expected",
          y and (y["copies_expected"], y["depth_share_expected"]) == ("1", "0.5") and y["call"] == "GAIN" and
          near(y["copy_number"], 2.0, 0.3) and near(y["median_log2"], 1.0, 0.2), y)
    without = tmp / "y_male_plain"
    run(y_paths("male"), without)
    old = inside(rows_of(without, "gene_cnv_segments"), "SIMX", 60_000, 90_000)
    check("without a table the same segment is found, and no copies are stated for it",
          len(old) == 1 and old[0]["copy_number"] == NOT_STATED and old[0]["copies_expected"] == "not determined" and
          all(old[0][c] == found[0][c] for c in ("start", "end", "departure_log2", "z", "call")), old)

    # ---- 9. a female sample
    out = tmp / "y_female"
    p = run(y_paths("female"), out, female)
    found = inside(rows_of(out, "gene_cnv_segments"), "SIMX", 60_000, 90_000)
    check("female: a loss of one copy inside the region on X reads one copy of two expected",
          p.returncode == 0 and len(found) == 1 and found[0]["call"] == "LOSS" and found[0]["copies_expected"] == "2"
          and near(found[0]["copy_number"], 1.0, 0.2), (p.stderr[-200:], found))
    check("female: the region on X itself reads two copies, no change",
          near(one(out, "gene_cnv", region="SIMX").get("copy_number", ""), 2.0, 0.3) and
          one(out, "gene_cnv", region="SIMX").get("call") == "NEUTRAL", one(out, "gene_cnv", region="SIMX"))
    listed = one(out, "gene_cnv_uninformative", region="SIMY")
    check("female: the region on Y is not read: no row of regions, and listed with the reason and its depth",
          not one(out, "gene_cnv", region="SIMY") and listed and listed["frac_bins_covered"] == "0.000" and
          listed["reason"] == "not read: no copy of this chromosome is expected in a sample read as female "
                              "(SAMPLE_SEX: depth); depth, where there is any, is read against one copy", listed)
    check("female: no chromosome row for Y", not one(out, "chrom_cnv", chrom="chrY"))
    out = tmp / "y_female_with_y"
    p = run(y_paths("female_with_y"), out, female)
    listed = one(out, "gene_cnv_uninformative", region="SIMY")
    check("a sample read as female with depth on Y: still not read, and the depth is there to be seen",
          p.returncode == 0 and not one(out, "gene_cnv", region="SIMY") and listed and
          listed["frac_bins_covered"] == "1.000" and float(listed["median_depth"]) > 40 and
          not one(out, "chrom_cnv", chrom="chrY"), (p.stderr[-200:], listed))
    out = tmp / "y_masked"
    p = run(y_paths("male"), out, male, label="tb")
    listed = one(out, "gene_cnv_uninformative", region="SIMY")
    check("the masked part of Y is not read in a male sample either",
          p.returncode == 0 and not one(out, "gene_cnv", region="SIMY") and listed and
          listed["reason"].startswith("not read: masked part of the Y chromosome of this reference"), listed)

    # ---- 10. a male sample without its region on Y
    out = tmp / "y_male_no_y"
    p = run(y_paths("male_no_y"), out, male)
    y = one(out, "gene_cnv", region="SIMY")
    check("male: a region on Y that is empty here and covered in the run-mates is a loss, with what was expected",
          p.returncode == 0 and y and y["call"] == "HOMOZYGOUS_LOSS" and
          (y["copies_expected"], y["depth_share_expected"]) == ("1", "0.5"), (p.stderr[-200:], y))
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(out / "S.gene_cnv.tsv")], capture_output=True, text=True)
    check("no empty cell in that table", q.returncode == 0, q.stderr[-200:])

# ---- 11. the step in the pipeline
module = (REPO / "modules" / "local" / "gene_cnv.nf").read_text()
check("the module takes the sex table into a folder of its own",
      "path(sex_table, stageAs: 'sex/*')" in module)
check("it hands the table and the label of the T2T reference to the script, only with a rules table",
      "def sex_arg = (with_rules && sex_table.toString().tokenize('/').last() != 'NO_FILE')" in module and
      '? "--sex-table ${sex_table} --sex-reference t2t" : \'\'' in module and
      "${gff_arg} ${refs} ${rules_arg} ${transcripts_arg} ${sex_arg}" in module)
for name in ("gene_cnv.nf", "gene_cnv_junctions.nf"):
    text = (REPO / "modules" / "local" / name).read_text()
    check(f"{name} names the reader of the sex table, which its script imports",
          re.search(r"^\s+#\s+.*\bsex_table\.py\b", text, re.M))
flow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("the T2T subworkflow joins the table of SAMPLE_SEX to every sample of the gene-level step",
      ".join(SAMPLE_SEX.out.sex, by: 0)" in flow and
      "tuple(meta, bam, bai, bed, obams, obais, rules, transcripts," in flow)
check("a panel without a rules table is handed the placeholder",
      re.search(r"params\.panels\[meta\.panel\]\.gene_cnv_rules\s+\? sex : file\(\"\$\{projectDir\}/assets/NO_FILE\"", flow))
check("the step hands the rule the names by which it knows the sex chromosomes; the rule holds none",
      SCRIPT.read_text().count('gene_cnv_describe.Expected(rules, sex, args.sex_reference, "chrX", "chrY", kept)') == 1 and
      not re.search(r'"chr[XY]"', (REPO / "bin" / "gene_cnv_describe.py").read_text()))
module_text = (REPO / "modules" / "local" / "gene_cnv.nf").read_text()
publish = (REPO / "conf" / "modules.config").read_text()
check("the table of regions that are not read is an output of the step, when there is one",
      'path("${meta.id}.gene_cnv_uninformative.tsv"), emit: uninformative, optional: true' in module_text)
check("it is published for a panel with a rules table, and for no other",
      re.search(r"\|\| \(fn\.endsWith\('\.gene_cnv_uninformative\.tsv'\)\s+&& !params\.panels\[meta\.panel\]\?\.gene_cnv_rules\)"
                r"[^}]*\? null : fn", publish))

# ---- 12. the rules table
with open(RULES) as fh:
    table_rows = {r["key"]: r for r in csv.DictReader([ln for ln in fh if not ln.startswith("#")], delimiter="\t")}
kept = table_rows.get("two_copy_region_kept_share_fallback", {})
check("the fallback share of reads kept is a provisional row with a basis that says how it was measured",
      kept.get("value") == "0.5" and kept.get("status") == "provisional" and "Measured on" in kept.get("basis", "") and
      "rejected during sequencing" in kept.get("basis", "") and "two_copy_region_kept_share" not in table_rows, kept)
check("every wording of the three columns is a row of the rules table",
      all(k in table_rows and table_rows[k]["status"] == "definition" for k in (
          "expected_autosome", "expected_sex_chromosome", "expected_two_copy_region", "expected_none_sex",
          "expected_none_masked", "expected_not_determined", "expected_no_sex_table",
          "copies_expected_not_determined", "copies_not_stated", "depth_share_own_level",
          "uninformative_none_expected", "sex_source_statement")))
check("the notes of the tables say what the columns hold",
      all("copies_expected" in table_rows[k]["value"] for k in ("note_chromosomes", "note_regions", "note_segments"))
      and "depth_share_expected" in table_rows["note_bins"]["value"] and
      "no copy" in table_rows["note_uninformative"]["value"])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
