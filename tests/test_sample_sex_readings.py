#!/usr/bin/env python3
"""
test_sample_sex_readings.py

bin/sample_sex_readings.py on constructed input (made-up chromosome names):
a sex table written by bin/sample_sex.py from a constructed depth table, a
record of the counting step, a two-read bin table and a per-bin table of
the gene-level step.

the table
  1. a male sample with all four inputs: four rows in a fixed order, every
     reading agrees, the reading the sex rests on is marked and no other;
     value, limit and both sources are written; no empty cell
  2. bins of X that touch a region present twice in either sex are left out
     of the two-read rate and of the on-target depth, for the reference
     asked for
  3. a reading that fits the other sex disagrees; one that fits neither
     does not decide: Y between the limits, too few two-read sites, no bin
     with depth
  4. the sex of the sample sheet is followed: no reading is marked as the
     one followed, and the depth reading is compared like any other
  5. a sample whose sex is not determined: nothing is compared, the
     readings are still written with the sex each fits
  6. an input that is not given: its row says "not available" with the
     reason, the limit is written all the same
it decides nothing wrongly
  7. refused: a record whose reading the limits of the rules table do not
     give, a rules table without a limit, a limit that is no number, a
     table without a column, a reference the sex table does not name, a
     record without a reading
the pipeline's tables
  8. the limit of the on-target reading is a row of the sex rules table,
     between the figures of one copy and of two; the other limits are rows
     of the copy number rules
the step (SAMPLE_SEX_READINGS)
  9. one module runs the script with the two rules tables and the labels of
     the two alignments, gives it the inputs it was handed and no other,
     names the reader it imports, and tests its table for empty cells
 10. the top workflow runs it for every sample SAMPLE_SEX read, joins the
     three other steps as remainders so that a sample without them keeps
     its row, and the two subworkflows hand out what it reads
 11. the table is published beside the sex table and refreshed on a
     resumed run
"""
import csv
import gzip
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "sample_sex_readings.py"
SEX = REPO / "bin" / "sample_sex.py"
CELLS = REPO / "bin" / "check_table_cells.py"
LOCAL = REPO / "modules" / "local"

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


SEX_RULES = ("# note\nkey\tvalue\nx_chromosome\tcU\ny_chromosome\tcV\nautosomes\tc1,c2\nmale_min_y_to_autosome\t0.15\n"
             "female_max_y_to_autosome\t0.08\nfemale_min_x_to_autosome\t0.75\nmin_autosomal_reads\t1000\n"
             "on_target_two_x_min_x_to_autosome\t0.75\n"
             "x_two_copy_regions_ra\tcU:1-2000\ny_masked_regions_ra\tcV:1-100\n"
             "x_two_copy_regions_rb\tcU:1-3000\ny_masked_regions_rb\t.\n")
CN_RULES = ("# note\nkey\tvalue\tstatus\tbasis\tsource\tnote\n"
            "sex_y_chromosome\tcV\tdefinition\tb\ts\t.\nsex_y_window_start\t100\tprovisional\tb\ts\t.\n"
            "sex_y_window_end\t900\tprovisional\tb\ts\t.\nsex_min_autosomal_reads\t500\tprovisional\tb\ts\t.\n"
            "sex_male_min_y_density\t0.05\tprovisional\tb\ts\t.\nsex_female_max_y_density\t0.01\tprovisional\tb\ts\t.\n"
            "two_read_floor_max_x_rate\t0.030\tprovisional\tb\ts\t.\ntwo_read_min_region_sites\t250\tprovisional\tb\ts\t.\n")
ORDER = ["depth of X and Y against the autosomes", "reads on a window of Y against the autosomes",
         "two-read rate on X, off target", "on-target depth of X against the autosomes"]

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "sex_rules.tsv").write_text(SEX_RULES)
    (tmp / "cn_rules.tsv").write_text(CN_RULES)

    def sex_table(name, x, y, sheet=""):
        """The table of SAMPLE_SEX for a sample whose depth reads x on X and y on Y."""
        per_base = 20000 / 2_000_000
        (tmp / "idx.tsv").write_text("\n".join(
            [f"c1\t1000000\t10000\t0", f"c2\t1000000\t10000\t0", f"cU\t500000\t{round(x * per_base * 500000)}\t0",
             f"cV\t500000\t{round(y * per_base * 500000)}\t0", "*\t0\t0\t7"]) + "\n")
        p = subprocess.run([sys.executable, str(SEX), "--sample", "S", "--sheet-sex", sheet, "--idxstats",
                            str(tmp / "idx.tsv"), "--measured-on", "second alignment", "--rules-table",
                            str(tmp / "sex_rules.tsv"), "--out", str(tmp / name)], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        return tmp / name

    def record(name, density, reading, reason="r", **more):
        rec = {"sample": "S", "sex_from_y": reading, "sex_from_y_reason": reason, "y_to_autosome_density": density,
               "y_window_reads": 40, "autosomal_reads_for_sex": 9000}
        rec.update(more)
        (tmp / name).write_text(json.dumps({k: v for k, v in rec.items() if v != "leave out"}))
        return tmp / name

    def two_read(name, x_sites, x_differ, inside=(0, 0), header="chrom\tstart\tend\tarm\tsites_two_reads\tsites_two_reads_differ"):
        """Autosomal bins at a rate of 0.10; one bin of X inside the two-copy region of ra, one outside."""
        lines = ["# note", header, "c1\t0\t1000\tp\t500\t50", "c2\t0\t1000\tp\t500\t50",
                 f"cU\t1000\t2000\tp\t{inside[0]}\t{inside[1]}", f"cU\t2000\t3000\tp\t{x_sites}\t{x_differ}",
                 "cV\t0\t1000\tp\t90\t90"]
        (tmp / name).write_text("\n".join(lines) + "\n")
        return tmp / name

    def gene_bins(name, x_ratios, inside=(), header="region\tchrom\tstart\tend\tdepth\tcovered\tdepth_over_autosomal_median"):
        """Bins of X from 2,000 on (outside the two-copy region of ra) with these ratios; 'inside' lie before."""
        lines = ["# note", header, "A\tc1\t0\t1000\t50.0\tyes\t1.0000"]
        for i, r in enumerate(inside):
            lines.append(f"B\tcU\t{i * 100}\t{i * 100 + 100}\t{r * 50:.2f}\tyes\t{r:.4f}")
        for i, r in enumerate(x_ratios):
            lines.append(f"C\tcU\t{2000 + i * 100}\t{2100 + i * 100}\t{r * 50:.2f}\t{'yes' if r else 'no'}\t{r:.4f}")
        with gzip.open(tmp / name, "wt") as out:
            out.write("\n".join(lines) + "\n")
        return tmp / name

    def run(sex, rec=None, two=None, bins=None, sex_rules="sex_rules.tsv", cn_rules="cn_rules.tsv", cn_ref="ra",
            gene_ref="ra", out="o.tsv"):
        cmd = [sys.executable, str(SCRIPT), "--sample", "S", "--sex-table", str(sex), "--sex-rules",
               str(tmp / sex_rules), "--copy-number-rules", str(tmp / cn_rules), "--copy-number-reference", cn_ref,
               "--copy-number-measured-on", "first alignment", "--gene-level-reference", gene_ref,
               "--gene-level-measured-on", "second alignment", "--out", str(tmp / out)]
        for opt, f in (("--bins-record", rec), ("--two-read-bins", two), ("--gene-bins", bins)):
            if f is not None:
                cmd += [opt, str(f)]
        p = subprocess.run(cmd, capture_output=True, text=True)
        rows = []
        if p.returncode == 0:
            rows = list(csv.DictReader([l for l in (tmp / out).read_text().splitlines() if not l.startswith("#")],
                                       delimiter="\t"))
        return p, rows

    male = sex_table("male.tsv", 0.50, 0.40)
    rec_m = record("rec_m.json", 0.25, "male", "Y density at or above the limit for male")
    two_m = two_read("two_m.tsv", 1000, 5)
    bins_m = gene_bins("bins_m.tsv.gz", [0.48, 0.50, 0.52])

    # 1
    p, rows = run(male, rec_m, two_m, bins_m)
    check("four rows, in a fixed order", p.returncode == 0 and [r["reading"] for r in rows] == ORDER, (p.stderr, rows))
    check("a male sample: every reading fits male and agrees",
          [(r["fits_sex"], r["against_sex_followed"]) for r in rows] == [("male", "agrees")] * 4, rows)
    check("the sex followed and its source are on every row",
          all((r["sample"], r["sex_followed"], r["sex_followed_source"]) == ("S", "male", "depth") for r in rows), rows)
    check("the reading the sex rests on is marked, and no other", [r["reading_followed"] for r in rows] ==
          ["yes", "no", "no", "no"], rows)
    check("each reading names the alignment it was measured on", [r["measured_on"] for r in rows] ==
          ["second alignment", "first alignment", "first alignment", "second alignment"], rows)
    check("depth: the figures of the sex table and the limits of its rules",
          rows[0]["value"] == "Y to autosome 0.400; X to autosome 0.500; 20000 mapped autosomal reads" and
          rows[0]["limit"] == "male: Y at or above 0.15; female: Y at or below 0.08 and X at or above 0.75; nothing "
                              "below 1000 mapped autosomal reads" and rows[0]["shows"] == "male", rows[0])
    check("reads on Y: the density of the record, its reads, the limits and the window",
          rows[1]["value"] == "density on Y against the autosomes 0.25; 40 reads in the window, 9000 autosomal reads" and
          rows[1]["limit"] == "male: at or above 0.05; female: at or below 0.01; window cV:100-900; nothing below 500 "
                              "autosomal reads" and
          rows[1]["shows"] == "male (Y density at or above the limit for male)", rows[1])
    check("two-read rate: sites of X, the rate, the rate of the autosomes and the limits",
          rows[2]["value"] == "5 of 1000 sites differ (0.0050); autosomes 100 of 1000 (0.1000)" and
          rows[2]["limit"] == "one parent's X: at or below 0.030; nothing below 250 sites" and
          rows[2]["shows"] == "one parent's X", rows[2])
    check("on-target depth: the median of the bins of X and the limit",
          rows[3]["value"] == "0.500 of the autosomal median; 3 bins with depth of 3 on X outside the regions "
                              "present twice" and rows[3]["limit"] == "two copies of X: at or above 0.75" and
          rows[3]["shows"] == "one copy of X", rows[3])
    check("the file of each value and the rows of each limit are named",
          [r["value_from"] for r in rows] == ["male.tsv", "rec_m.json", "two_m.tsv", "bins_m.tsv.gz"] and
          rows[0]["limit_from"] == "sex_rules.tsv: male_min_y_to_autosome, female_max_y_to_autosome, "
                                   "female_min_x_to_autosome, min_autosomal_reads" and
          rows[1]["limit_from"].startswith("cn_rules.tsv: sex_male_min_y_density, sex_female_max_y_density") and
          rows[2]["limit_from"] == "cn_rules.tsv: two_read_floor_max_x_rate, two_read_min_region_sites" and
          rows[3]["limit_from"] == "sex_rules.tsv: on_target_two_x_min_x_to_autosome", rows)
    cells = subprocess.run([sys.executable, str(CELLS), "--table", str(tmp / "o.tsv")], capture_output=True, text=True)
    check("no empty cell", cells.returncode == 0 and all(v.strip() for r in rows for v in r.values()), cells.stderr)
    notes = [l for l in (tmp / "o.tsv").read_text().splitlines() if l.startswith("#")]
    check("the notes say that the table decides nothing and that the readings read the tumour",
          len(notes) == 3 and "decides nothing and no step reads it" in notes[0] and
          "reads the tumour, not the person" in notes[1], notes)

    # 2
    p, rows = run(male, rec_m, two_read("two_in.tsv", 1000, 5, inside=(5000, 2500)),
                  gene_bins("bins_in.tsv.gz", [0.48, 0.50, 0.52], inside=[1.0] * 9))
    check("sites in a bin of X that touches a two-copy region are not counted",
          p.returncode == 0 and rows[2]["value"].startswith("5 of 1000 sites differ") and rows[2]["fits_sex"] == "male",
          (p.stderr, rows))
    check("bins of X inside a two-copy region are not part of the on-target depth",
          p.returncode == 0 and rows[3]["value"].startswith("0.500 of the autosomal median; 3 bins") and
          rows[3]["fits_sex"] == "male", rows)
    p, rows = run(male, rec_m, two_read("two_in.tsv", 1000, 5, inside=(5000, 2500)), bins_m, cn_ref="rb")
    check("the regions are those of the reference asked for: with a wider region the bin of X is left out too",
          p.returncode == 0 and rows[2]["value"].startswith("0 of 0 sites differ") and
          rows[2]["fits_sex"] == "not determined", (p.stderr, rows))

    # 3
    p, rows = run(male, record("rec_f.json", 0.004, "female", "Y density at or below the limit for female"),
                  two_read("two_f.tsv", 1000, 95), gene_bins("bins_f.tsv.gz", [0.95, 1.0, 1.05]))
    check("readings that fit female in a sample followed as male disagree; the depth reading still agrees",
          p.returncode == 0 and [(r["fits_sex"], r["against_sex_followed"]) for r in rows] ==
          [("male", "agrees")] + [("female", "disagrees")] * 3, (p.stderr, rows))
    check("what they show is written", [r["shows"] for r in rows[1:]] ==
          ["female (Y density at or below the limit for female)", "two parents' X", "two copies of X"], rows)
    p, rows = run(male, record("rec_u.json", 0.03, "not determined", "Y density between the two limits"),
                  two_read("two_few.tsv", 249, 0), gene_bins("bins_none.tsv.gz", [0.0, 0.0]))
    check("Y between the limits, too few sites and no bin with depth do not decide",
          p.returncode == 0 and [(r["fits_sex"], r["against_sex_followed"]) for r in rows[1:]] ==
          [("not determined", "does not decide")] * 3, (p.stderr, rows))
    check("each says why", rows[1]["shows"] == "not determined (Y density between the two limits)" and
          rows[2]["shows"] == "too few sites on X (249)" and rows[3]["shows"] == "no bin to read" and
          rows[3]["value"].startswith("no bin with depth among 2 bins"), rows)
    p, rows = run(male, record("rec_none.json", None, "not determined", "the alignment has no Y contig"), two_m, bins_m)
    check("a record without a density: the reason stands in for the value",
          p.returncode == 0 and rows[1]["value"] == "no density: the alignment has no Y contig" and
          rows[1]["against_sex_followed"] == "does not decide", (p.stderr, rows))
    p, rows = run(male, rec_m, two_read("two_edge.tsv", 1000, 30), gene_bins("bins_edge.tsv.gz", [0.75, 0.75]))
    check("at the limits: a rate at the limit is one parent's X, a depth at the limit is two copies",
          p.returncode == 0 and rows[2]["fits_sex"] == "male" and rows[3]["fits_sex"] == "female", (p.stderr, rows))

    # 4
    sheet = sex_table("sheet.tsv", 0.50, 0.40, sheet="female")
    p, rows = run(sheet, rec_m, two_m, bins_m)
    check("the sample sheet is followed: no reading is marked as the one followed",
          p.returncode == 0 and all(r["sex_followed"] == "female" and r["sex_followed_source"] == "sample sheet" and
                                    r["reading_followed"] == "no" for r in rows), (p.stderr, rows))
    check("and every reading, the depth reading too, is compared with the sheet",
          [(r["fits_sex"], r["against_sex_followed"]) for r in rows] == [("male", "disagrees")] * 4, rows)

    # 5
    undecided = sex_table("undecided.tsv", 0.50, 0.11)
    p, rows = run(undecided, rec_m, two_m, bins_m)
    check("a sample whose sex is not determined: nothing is compared",
          p.returncode == 0 and all(r["sex_followed"] == "not determined" and r["against_sex_followed"] ==
                                    "not compared: the sex of the sample is not determined" for r in rows),
          (p.stderr, rows))
    check("the readings are written with the sex each fits",
          [r["fits_sex"] for r in rows] == ["not determined", "male", "male", "male"] and
          rows[0]["reading_followed"] == "yes", rows)

    # 6
    p, rows = run(male)
    check("no other input: four rows still, the depth reading as before", p.returncode == 0 and
          [r["reading"] for r in rows] == ORDER and rows[0]["against_sex_followed"] == "agrees", (p.stderr, rows))
    check("the three other readings are not available, with the reason, and are not compared",
          [r["value"] for r in rows[1:]] ==
          ["not available: no record of the counting step of the copy number fit was given",
           "not available: no two-read bin table of the allele step was given",
           "not available: no per-bin table of the gene-level step was given"] and
          all(r["fits_sex"] == "not available" and r["against_sex_followed"] ==
              "not compared: the reading is not available" and r["shows"] == r["value"] == r["value_from"]
              for r in rows[1:]), rows)
    check("their limits and the alignment are written all the same",
          rows[1]["limit"].startswith("male: at or above 0.05") and rows[2]["limit"].startswith("one parent's X") and
          rows[3]["limit"] == "two copies of X: at or above 0.75" and
          [r["measured_on"] for r in rows[1:]] == ["first alignment", "first alignment", "second alignment"] and
          rows[3]["limit_from"] == "sex_rules.tsv: on_target_two_x_min_x_to_autosome", rows)
    cells = subprocess.run([sys.executable, str(CELLS), "--table", str(tmp / "o.tsv")], capture_output=True, text=True)
    check("no empty cell there either", cells.returncode == 0, cells.stderr)
    p, rows = run(male, two=two_m)
    check("one input alone gives its reading and leaves the others not available",
          p.returncode == 0 and [r["fits_sex"] for r in rows] == ["male", "not available", "male", "not available"], rows)

    # 7
    p, _ = run(male, record("rec_bad.json", 0.25, "female", "x"), two_m, bins_m)
    check("a record whose reading the limits of the rules table do not give is refused",
          p.returncode != 0 and "not the one the counting step used" in p.stderr, p.stderr)
    p, rows = run(male, record("rec_round.json", 0.05, "not determined", "Y density between the two limits"),
                  two_m, bins_m)
    check("a rounded density that lies on a limit is not held against the table", p.returncode == 0 and
          rows[1]["fits_sex"] == "not determined", (p.stderr, rows))
    (tmp / "sex_rules_short.tsv").write_text(SEX_RULES.replace("on_target_two_x_min_x_to_autosome\t0.75\n", ""))
    p, _ = run(male, rec_m, two_m, bins_m, sex_rules="sex_rules_short.tsv")
    check("a sex rules table without the on-target limit is refused", p.returncode != 0 and
          "no value for on_target_two_x_min_x_to_autosome" in p.stderr, p.stderr)
    p, _ = run(male, sex_rules="sex_rules_short.tsv")
    check("and it is refused where the reading is not available as well: the limit is still written",
          p.returncode != 0 and "on_target_two_x_min_x_to_autosome" in p.stderr, p.stderr)
    (tmp / "cn_rules_short.tsv").write_text(CN_RULES.replace("two_read_min_region_sites\t250", "two_read_min_sites\t250"))
    p, _ = run(male, rec_m, two_m, bins_m, cn_rules="cn_rules_short.tsv")
    check("copy number rules without a limit are refused", p.returncode != 0 and
          "no value for two_read_min_region_sites" in p.stderr, p.stderr)
    (tmp / "cn_rules_text.tsv").write_text(CN_RULES.replace("two_read_floor_max_x_rate\t0.030", "two_read_floor_max_x_rate\tlow"))
    p, _ = run(male, rec_m, two_m, bins_m, cn_rules="cn_rules_text.tsv")
    check("a limit that is no number is refused", p.returncode != 0 and "not a number" in p.stderr, p.stderr)
    p, _ = run(male, rec_m, two_read("two_col.tsv", 1000, 5, header="chrom\tstart\tend\tarm\tsites\tdiffer"), bins_m)
    check("a two-read table without its columns is refused", p.returncode != 0 and
          "no column sites_two_reads, sites_two_reads_differ" in p.stderr, p.stderr)
    p, _ = run(male, rec_m, two_m, gene_bins("bins_col.tsv.gz", [0.5], header="region\tchrom\tstart\tend\tdepth\tcovered\tratio"))
    check("a per-bin table without its column is refused", p.returncode != 0 and
          "no column depth_over_autosomal_median" in p.stderr, p.stderr)
    p, _ = run(male, rec_m, two_m, bins_m, gene_ref="rc")
    check("a reference the sex table does not name is refused", p.returncode != 0 and "reference 'rc'" in p.stderr,
          p.stderr)
    p, _ = run(male, record("rec_empty.json", 0.25, "leave out"), two_m, bins_m)
    check("a record without a reading is refused", p.returncode != 0 and "no 'sex_from_y'" in p.stderr, p.stderr)
    p, _ = run(tmp / "absent.tsv", rec_m, two_m, bins_m)
    check("a sex table that is not there is refused", p.returncode != 0 and "ERROR" in p.stderr, p.stderr)

# 8  the pipeline's tables
def values(path):
    rows = [l.rstrip("\n").split("\t") for l in open(path) if l.strip() and not l.startswith("#")]
    return {r[0]: r[1] for r in rows[1:]}


sex_rules = values(REPO / "assets" / "sample_sex_rules.tsv")
cn_rules = values(REPO / "assets" / "copy_number_rules.tsv")
limit = float(sex_rules.get("on_target_two_x_min_x_to_autosome", "nan"))
check("the limit of the on-target reading is a row of the sex rules table, between one copy and two",
      0.5 < limit < 1.0, sex_rules.get("on_target_two_x_min_x_to_autosome"))
check("the other limits are rows of the copy number rules, in a sensible order",
      0 < float(cn_rules["sex_female_max_y_density"]) < float(cn_rules["sex_male_min_y_density"]) and
      0 < float(cn_rules["two_read_floor_max_x_rate"]) < 0.1 and int(cn_rules["two_read_min_region_sites"]) > 0 and
      int(cn_rules["sex_y_window_start"]) < int(cn_rules["sex_y_window_end"]), cn_rules)
script = SCRIPT.read_text()
check("the script holds no limit and no chromosome name of its own",
      not re.search(r"chr[XY0-9]|0\.75|0\.15|0\.08|0\.030|0\.05\b|0\.01\b|\b250\b", script.split('"""', 2)[2]), "")

# 9  the step
module = (LOCAL / "sample_sex_readings.nf").read_text()
check("one module runs the script", [f.name for f in LOCAL.glob("*.nf") if "sample_sex_readings.py \\" in f.read_text()] ==
      ["sample_sex_readings.nf"])
check("with the sex table, the two rules tables and the labels of the two alignments",
      "--sex-table               ${sex_table}" in module and "--sex-rules               ${sex_rules_table}" in module and
      "--copy-number-rules       ${copy_number_rules_table}" in module and
      "--copy-number-reference   hg38" in module and "--gene-level-reference    t2t" in module and
      '--copy-number-measured-on "hg38 alignment"' in module and '--gene-level-measured-on  "T2T alignment"' in module)
check("it gives the script the inputs it was handed and no other",
      "def record_arg   = bins_record   ? \"--bins-record   ${bins_record}\"   : ''" in module and
      "def two_read_arg = two_read_bins ? \"--two-read-bins ${two_read_bins}\" : ''" in module and
      "def gene_arg     = gene_bins     ? \"--gene-bins     ${gene_bins}\"     : ''" in module and
      "${record_arg} ${two_read_arg} ${gene_arg}" in module)
check("it names the reader the script imports, and the script imports no other script of the pipeline",
      "sex_table.py" in module.split('script:')[1].split('stub:')[0] and
      re.findall(r"^import (\w+)", script, re.M) == ["argparse", "csv", "gzip", "json", "os", "statistics", "sys",
                                                     "sex_table"], re.findall(r"^import (\w+)", script, re.M))
check("it tests its table for empty cells and has a stub",
      "check_table_cells.py --table ${meta.id}.sample_sex_readings.tsv" in module and
      "touch ${meta.id}.sample_sex_readings.tsv" in module)
check("the script can be run by name", SCRIPT.stat().st_mode & 0o111)

# 10  the wiring
top = (REPO / "workflows" / "al_awgs.nf").read_text()
call = top[top.index("SAMPLE_SEX_READINGS("):top.index("// Methylation add-ons")]
check("the top workflow runs the step for every sample SAMPLE_SEX read",
      "include { SAMPLE_SEX_READINGS } from '../modules/local/sample_sex_readings.nf'" in top and
      top.count("SAMPLE_SEX_READINGS(") == 1 and re.match(r"SAMPLE_SEX_READINGS\(\s+T2T_TRACK\.out\.sample_sex\s", call)
      and "if (!params.skip_t2t_track) {\n        copy_number_ran" in top)
check("the three other steps are joined as remainders, and a sample without them keeps its row",
      call.count("by: 0, remainder: true") == 3 and ".filter { row -> row[1] != null }" in call and
      "tuple(row[0], row[1], row[2] ?: [], row[3] ?: [], row[4] ?: [])" in call)
check("nothing is asked of the copy number steps in a run without them",
      "copy_number_ran = params.copy_number && !params.skip_hg38_track" in top and
      "copy_number_ran ? COPY_NUMBER.out.bins_record   : Channel.empty()" in call and
      "copy_number_ran ? COPY_NUMBER.out.two_read_bins : Channel.empty()" in call and
      "T2T_TRACK.out.gene_cnv_bins" in call)
check("it takes the two rules tables of the pipeline",
      "file(params.sample_sex_rules,  checkIfExists: true)" in call and
      "file(params.copy_number_rules, checkIfExists: true)" in call)
cn_flow = (REPO / "subworkflows" / "local" / "copy_number.nf").read_text()
t2t_flow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("the copy number subworkflow hands out the record of the counting step and the two-read bin table",
      "bins_record   = COPY_NUMBER_BINS.out.record" in cn_flow and
      "two_read_bins = COPY_NUMBER_ALLELES.out.counts" in cn_flow and
      ".map { meta, two_read, _sites -> tuple(meta, two_read) }" in cn_flow)
check("the T2T subworkflow hands out the per-bin table of the gene-level step",
      "gene_cnv_bins = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.bins" in t2t_flow)

# 11  publishing
config = (REPO / "conf" / "modules.config").read_text()
start = config.index("withName: SAMPLE_SEX_READINGS {")
block = config[start:config.index("}", start + 130) + 1]
check("the table is published beside the sex table and refreshed on a resumed run",
      "/t2t/qc/${meta.id}" in block and "pattern: '*.sample_sex_readings.tsv'" in block and
      "overwrite: true" in block and config.count("sample_sex_readings.tsv") == 1, block)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
