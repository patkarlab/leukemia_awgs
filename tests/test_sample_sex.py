#!/usr/bin/env python3
"""
test_sample_sex.py

bin/sample_sex.py and bin/sex_table.py on constructed 'samtools idxstats'
tables (made-up chromosome names and lengths).

sample_sex.py
  1. from depth: male by the Y figure, whatever the X figure; female by a low
     Y figure with a high X figure; anything else is not determined and is
     read as two copies of X by the steps that follow; the figures are
     written
  2. too few mapped autosomal reads: depth decides nothing
  3. the sample sheet is followed; the reading from depth is written beside
     it, and agreement, disagreement and no decision are stated
  4. an alignment without a Y chromosome reads Y as 0; chromosome names that
     are not those of the alignment, a rules table without a value, and a
     sheet value other than male or female are refused
  5. no empty cell
sex_table.py
  6. copies of an interval: 2 off the X chromosome and where it touches a
     two-copy region, otherwise what the sample has (1, 2, not determined);
     a region that cannot be read is refused
the pipeline's rules table
  7. its values are numbers in a sensible order, and its regions can be read
the step (SAMPLE_SEX)
  8. the sex is read in one place: one module runs sample_sex.py, on the T2T
     alignment, with the sex of the sample sheet and the rules table, and
     tests its table for empty cells; the top workflow runs it for every
     sample that has a T2T alignment and loses none on the way
  9. the pharmacogenomic table step takes that table and no longer reads the
     sex: no depth table, no sheet value, no rules table, no second copy of
     the sex table among its published files
"""
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "sample_sex.py"
CELLS = REPO / "bin" / "check_table_cells.py"
sys.path.insert(0, str(REPO / "bin"))
import sex_table  # noqa: E402

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


RULES = ("# note\nkey\tvalue\nx_chromosome\tcU\ny_chromosome\tcV\nautosomes\tc1,c2\nmale_min_y_to_autosome\t0.15\n"
         "female_max_y_to_autosome\t0.08\nfemale_min_x_to_autosome\t0.75\nmin_autosomal_reads\t1000\n"
         "x_two_copy_regions\tcU:1-150,cU:9000-9500\n")

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "rules.tsv").write_text(RULES)

    def idx(name, x, y, autosomal=20000, with_y=True):
        """Autosomes c1, c2 of 1,000,000 bases each; X and Y of 500,000; x and y are the figures wanted."""
        per_base = autosomal / 2_000_000
        lines = [f"c1\t1000000\t{autosomal // 2}\t0", f"c2\t1000000\t{autosomal - autosomal // 2}\t0",
                 f"cU\t500000\t{round(x * per_base * 500000)}\t0"]
        if with_y:
            lines.append(f"cV\t500000\t{round(y * per_base * 500000)}\t0")
        lines += ["cM\t16000\t999\t0", "*\t0\t0\t77"]
        (tmp / name).write_text("\n".join(lines) + "\n")
        return tmp / name

    def run(idxstats, sheet="", rules="rules.tsv", out="o.tsv"):
        p = subprocess.run([sys.executable, str(SCRIPT), "--sample", "S", "--sheet-sex", sheet, "--idxstats", str(idxstats),
                            "--measured-on", "test alignment", "--rules-table", str(tmp / rules), "--out", str(tmp / out)],
                           capture_output=True, text=True)
        rows = []
        if p.returncode == 0:
            rows = list(csv.DictReader([l for l in (tmp / out).read_text().splitlines() if not l.startswith("#")],
                                       delimiter="\t"))
        return p, (rows[0] if rows else {})

    p, m = run(idx("m.tsv", 0.50, 0.40))
    check("male from depth", p.returncode == 0 and (m["sex"], m["sex_source"], m["x_copies"], m["sex_from_depth"]) ==
          ("male", "depth", "1", "male"), (p.stderr, m))
    check("the figures, the alignment and the chromosome are written", (m["x_to_autosome"], m["y_to_autosome"]) ==
          ("0.500", "0.400") and m["autosomal_reads"] == "20000" and m["measured_on"] == "test alignment" and
          m["x_chromosome"] == "cU" and m["x_two_copy_regions"] == "cU:1-150,cU:9000-9500", m)
    check("the statement names the source and the limit", m["statement"].startswith("male from depth (Y to autosome 0.400")
          and "the sample sheet gives no sex" in m["statement"] and "Depth reads the tumour" in m["statement"], m["statement"])
    p, m2 = run(idx("m2.tsv", 0.71, 0.40))
    check("male with a gain on X: still male, the X figure is written", m2["sex"] == "male" and m2["x_to_autosome"] == "0.710", m2)
    p, f = run(idx("f.tsv", 0.90, 0.02))
    check("female from depth", (f["sex"], f["x_copies"], f["sex_source"]) == ("female", "2", "depth"), f)
    for name, x, y in (("lost_y", 0.50, 0.02), ("between", 0.90, 0.10), ("low_x", 0.60, 0.00)):
        p, n = run(idx(f"{name}.tsv", x, y))
        check(f"not determined ({name}): no sex, X read as present twice", p.returncode == 0 and n["sex"] == "not determined"
              and n["x_copies"] == "not determined" and n["sex_source"] == "depth" and
              "read as present twice" in n["statement"], n)
    p, edge = run(idx("edge.tsv", 0.75, 0.08))
    check("the thresholds themselves count as reached", edge["sex"] == "female", edge)
    p, few = run(idx("few.tsv", 0.50, 0.40, autosomal=900))
    check("too few autosomal reads: depth decides nothing", few["sex"] == "not determined" and
          "fewer than 1000" in few["statement"], few)

    p, s1 = run(tmp / "m.tsv", sheet="male")
    check("sample sheet followed; depth agrees", (s1["sex"], s1["sex_source"], s1["sex_from_depth"]) ==
          ("male", "sample sheet", "male") and "depth agrees" in s1["statement"], s1)
    p, s2 = run(tmp / "m.tsv", sheet="female")
    check("sample sheet followed; depth disagrees and the statement says so", (s2["sex"], s2["x_copies"], s2["sex_from_depth"])
          == ("female", "2", "male") and "the two disagree" in s2["statement"], s2)
    p, s3 = run(tmp / "lost_y.tsv", sheet="MALE")
    check("sample sheet followed where depth does not decide; case ignored", (s3["sex"], s3["x_copies"], s3["sex_from_depth"])
          == ("male", "1", "not determined") and "depth does not decide" in s3["statement"], s3)
    q = subprocess.run([sys.executable, str(CELLS), "--table", str(tmp / "o.tsv")], capture_output=True, text=True)
    check("no empty cell", q.returncode == 0, q.stderr)

    p, noy = run(idx("noy.tsv", 0.90, 0.0, with_y=False))
    check("an alignment without a Y chromosome: Y reads 0", p.returncode == 0 and noy["y_to_autosome"] == "0.000"
          and noy["sex"] == "female", (p.stderr, noy))
    (tmp / "other.tsv").write_text("chr1\t1000\t10\t0\nchrX\t1000\t5\t0\n")
    p, _ = run(tmp / "other.tsv")
    check("chromosome names that are not those of the alignment are refused", p.returncode == 1 and "c1" in p.stderr, p.stderr)
    (tmp / "short.tsv").write_text(RULES.replace("female_max_y_to_autosome\t0.08\n", ""))
    p, _ = run(tmp / "m.tsv", rules="short.tsv")
    check("a rules table without a value is refused", p.returncode == 1 and "female_max_y_to_autosome" in p.stderr, p.stderr)
    p, _ = run(tmp / "m.tsv", sheet="unknown")
    check("a sheet value other than male or female is refused", p.returncode == 1 and "male, female or empty" in p.stderr, p.stderr)

    # ---- sex_table.py
    run(tmp / "m.tsv", out="male.tsv")
    run(tmp / "f.tsv", out="female.tsv")
    run(tmp / "lost_y.tsv", out="nd.tsv")
    sm, sf, sn = (sex_table.read(tmp / x) for x in ("male.tsv", "female.tsv", "nd.tsv"))
    check("copies: off the X chromosome is 2 in any sample", {sex_table.copies(s, "c1", 500, 900) for s in (sm, sf, sn)} == {"2"})
    check("copies: on X outside the two-copy regions: what the sample has",
          [sex_table.copies(s, "cU", 500, 900) for s in (sm, sf, sn)] == ["1", "2", "not determined"])
    check("copies: touching a two-copy region is 2 (BED interval against 1-based regions)",
          sex_table.copies(sm, "cU", 100, 140) == "2" and sex_table.copies(sm, "cU", 149, 300) == "2" and
          sex_table.copies(sm, "cU", 150, 300) == "1" and sex_table.copies(sm, "cU", 8000, 9000) == "2" and
          sex_table.copies(sm, "cU", 9500, 9600) == "1")
    (tmp / "badregion.tsv").write_text((tmp / "male.tsv").read_text().replace("cU:1-150", "cU:1..150"))
    try:
        sex_table.read(tmp / "badregion.tsv")
        refused = False
    except sex_table.SexTableError:
        refused = True
    check("a region that cannot be read is refused", refused)

# ---- the pipeline's rules table
real = {}
for line in open(REPO / "assets" / "sample_sex_rules.tsv"):
    if line.strip() and not line.startswith("#"):
        k, _, v = line.rstrip("\n").partition("\t")
        real[k] = v
check("the pipeline's table: thresholds in order (female Y limit below the male one, between 0 and 1)",
      0 < float(real["female_max_y_to_autosome"]) < float(real["male_min_y_to_autosome"]) < 1 and
      0 < float(real["female_min_x_to_autosome"]) <= 1 and int(real["min_autosomal_reads"]) > 0, real)
check("the pipeline's table: 22 autosomes, none of them the X or the Y chromosome",
      len(real["autosomes"].split(",")) == 22 and not {real["x_chromosome"], real["y_chromosome"]} & set(real["autosomes"].split(",")))
check("the pipeline's table: the two-copy regions lie on the X chromosome and can be read", all(
    r.partition(":")[0] == real["x_chromosome"] and all(x.isdigit() for x in r.partition(":")[2].split("-"))
    for r in real["x_two_copy_regions"].split(",")), real["x_two_copy_regions"])

# ---- the step
LOCAL = REPO / "modules" / "local"
module = (LOCAL / "sample_sex.nf").read_text()
check("the step: sample_sex.py on the idxstats table of the T2T alignment",
      "samtools idxstats ${t2t_bam} > ${meta.id}.t2t_idxstats.tsv" in module and
      "--idxstats    ${meta.id}.t2t_idxstats.tsv" in module and '--measured-on "T2T alignment"' in module)
check("the step: the sex of the sample sheet and the rules table reach the script",
      '--sheet-sex   "${sheet_sex}"' in module and "--rules-table ${sex_rules_table}" in module and
      "tuple val(meta), path(t2t_bam), path(t2t_bai), val(sheet_sex)" in module)
check("the step: its table is tested for empty cells and is its output",
      "check_table_cells.py --table ${meta.id}.sample_sex.tsv" in module and
      'tuple val(meta), path("${meta.id}.sample_sex.tsv"), emit: sex' in module)
check("the step: a stub block that writes the table", re.search(r"stub:.*touch \$\{meta\.id\}\.sample_sex\.tsv", module, re.S))
runs = sorted(p.name for p in LOCAL.glob("*.nf")
              if re.search(r"^\s*sample_sex\.py\s", p.read_text(), re.M))
check("the sex is read in one module", runs == ["sample_sex.nf"], runs)

top = (REPO / "workflows" / "al_awgs.nf").read_text()
check("the top workflow includes the step and runs it once", top.count("SAMPLE_SEX(") == 1 and
      "include { SAMPLE_SEX    } from '../modules/local/sample_sex.nf'" in top)
call = top[top.index("SAMPLE_SEX("):top.index("SAMPLE_SEX(") + 400]
check("the step runs on every T2T alignment: the sheet's sex is looked up by sample id, not joined",
      "T2T_TRACK.out.t2t_bam_bai" in call and ".combine(sex_of_sheet)" in call and "sexes[meta.id] ?: ''" in call and
      ".join(" not in call, call)
check("the step runs whenever the T2T track runs",
      re.search(r"if \(!params\.skip_t2t_track\) \{\s+sex_of_sheet = PREPARE_INPUT\.out\.sample_sex", top))
check("the pharmacogenomic subworkflow is given the table of the step",
      re.search(r"PGX\(.*?SAMPLE_SEX\.out\.sex\)", top, re.S) and
      not re.search(r"PGX\([^)]*PREPARE_INPUT\.out\.sample_sex", top, re.S))

pgx = (LOCAL / "pharmacogenomics.nf").read_text()
check("the table step takes the sex table as an input file",
      "path(engine_definitions), path(sex_table)" in pgx and "val(sheet_sex)" not in pgx)
check("the table step passes it to both commands that read the sex",
      pgx.count("--sex-table") == 2 and len(re.findall(r"--sex-table\s+\$\{sex_table\}", pgx)) == 2)
check("the table step no longer reads the sex: no depth table, no rules table, no output of its own",
      "idxstats" not in pgx and "sex_rules_table" not in pgx and "emit: sex" not in pgx and
      "sample_sex.tsv" not in pgx, [w for w in ("idxstats", "sex_rules_table", "emit: sex", "sample_sex.tsv") if w in pgx])
flow = (REPO / "subworkflows" / "local" / "pharmacogenomics.nf").read_text()
check("the pharmacogenomic subworkflow joins the table by sample and hands no rules table on",
      ".join(sample_sex, by: 0)" in flow and "sample_sex_rules" not in flow and "sheet_sex" not in flow and
      "sex_of" not in flow)
chain = flow[flow.index("PHARMACOGENOMICS("):flow.index("rules,", flow.index("PHARMACOGENOMICS("))]
check("the joined row is read at the places the table moved the others to",
      "row.size() > 9 && row[8] != null" in chain and "row.size() > 11 && row[10] ? [row[10], row[11]] : [row[8], row[9]]" in chain
      and "call_files, [row[6], row[7]], row[5])" in chain and "row[9], row[10], row[11], row[8])" in chain)

config = (REPO / "conf" / "modules.config").read_text()
block = config[config.index("withName: SAMPLE_SEX {"):config.index("}", config.index("withName: SAMPLE_SEX {") + 120) + 1]
check("the table is published once, beside the sample's on-target figures, and refreshed on a resumed run",
      "/t2t/qc/${meta.id}" in block and "pattern: '*.sample_sex.tsv'" in block and "overwrite: true" in block and
      config.count("sample_sex.tsv") == 1, block)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
