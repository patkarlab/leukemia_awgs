#!/usr/bin/env python3
"""
test_gene_cnv_kept_share.py

The share of the reads of a region of X present twice in either sex that
were kept during sequencing, in the gene-level copy number step: taken per
sample from the table of the quality step (bin/qc_xy_window.py), and from
the rules table only where there is no such table. Both steps run here, one
after the other, on small constructed alignments. Nothing here is a real
sample, a real region or a real coordinate.

The constructed run: three autosomes with four enriched intervals each at
20x, an X chromosome whose first part is carried by Y too, with one panel
window in it where two copies lie, and a Y chromosome whose first part is
masked. Accepted reads are 5,000 bases long, rejected reads 500.

the two cases, through both steps
  1. the window rejected (half its reads kept): the quality step reads it
     as rejected, the gene-level row is read against the depth ratio that
     step measured, records that share and that it was measured, and reads
     two copies, no change
  2. the window kept: the quality step does not read it as rejected, the row
     is read against 1, records that and the reading of the quality step,
     and reads two copies, no change
what the share does to a change of copies
  3. the window kept, one copy lost: read against 1, the row reads a loss
  4. the window rejected, one copy lost: the lost copy lies in the measured
     ratio, the row reads two copies, and its wording says that it would
  5. a window that the quality step could not assess: read against 1, with
     the reading of that step on the row
without the table
  6. the fallback of the rules table, and the row says that it is the
     fallback; a sample whose reads were kept then reads a gain
the head of the tables, and the rest of the tables
  7. every table of the step says the share and where it is from; no empty
     cell; rows of the autosomes are the same with and without the table
the rule (bin/gene_cnv_describe.py, KeptShare)
  8. the share from a table; refused: the table of another sample, a table
     without the key of the reading, a missing row, a rejected reading
     without a ratio, a share outside 0 to 1
the step in the pipeline
  9. the module, the wiring, the rows of the rules table, and that the two
     rules tables agree on the key that means rejected
"""
import gzip
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pysam

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import gene_cnv_describe as describe  # noqa: E402
import qc_xy_window as quality  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
GENE = REPO / "bin" / "call_gene_cnv.py"
QUALITY = REPO / "bin" / "qc_xy_window.py"
SEX = REPO / "bin" / "sample_sex.py"
RULES = REPO / "assets" / "gene_cnv_rules.tsv"
QUALITY_RULES = REPO / "assets" / "qc_xy_window_rules.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"

CONTIGS = [("chr1", 400_000), ("chr2", 400_000), ("chr3", 400_000), ("chrX", 300_000), ("chrY", 200_000)]
CONTROLS = [(c, s, s + 20_000, f"T{c[3:]}{i}") for c in ("chr1", "chr2", "chr3")
            for i, s in enumerate((20_000, 60_000, 100_000, 140_000))]
WINDOW = ("chrX", 20_000, 60_000, "WIN")
PANEL = CONTROLS + [WINDOW]
LONG, SHORT = 5_000, 500
ON_TARGET = 20.0            # depth of accepted reads where two copies lie and all reads are kept
STRAY = 0.2                 # depth of short reads on target, in any run
# Limits of the quality step for a genome this small; every other row is that of its table.
SMALL_GENOME = {"control_min_length_bp": "10000", "length_off_target_clear_bp": "10000",
                "length_off_target_min_gap_bp": "40000", "length_off_target_window_bp": "10000"}
SEX_RULES = ("key\tvalue\nx_chromosome\tchrX\ny_chromosome\tchrY\nautosomes\tchr1,chr2,chr3\n"
             "male_min_y_to_autosome\t0.15\nfemale_max_y_to_autosome\t0.08\nfemale_min_x_to_autosome\t0.75\n"
             "min_autosomal_reads\t1000\n"
             "x_two_copy_regions_sim\tchrX:1-100000\ny_masked_regions_sim\tchrY:1-100000\n")
REGION = "region of the X chromosome present twice in either sex; depth read against {share} of what two copies give, " \
         "the share of its reads kept during sequencing: "
REJECTED = "sequencer reference appears unmasked: reads of this window were rejected"
FALLBACK = "fallback value of the rules table, no table of the quality step was given for this sample"

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def tiled(start, end, length, depth):
    """Starts of reads of one length that give an even depth over [start, end): the reads reach over both edges."""
    n = round(depth * (end - start + length) / length)
    return [start - length + round(k * (end - start + length) / n) for k in range(n)] if n else []


def write_bam(path, kept_depth, rejected_reads_per_kept):
    """The constructed run. kept_depth: depth of accepted reads in the window. rejected_reads_per_kept: reads of
    the window that were rejected, for every read that was kept."""
    reads = []
    for chrom, length in CONTIGS[:3]:                          # rejected reads off target, far from the panel
        reads += [(chrom, pos, SHORT) for pos in range(200_000, length - SHORT, 1_000)]
    for chrom, s, e, _ in CONTROLS:
        reads += [(chrom, p, LONG) for p in tiled(s, e, LONG, ON_TARGET)]
        reads += [(chrom, p, SHORT) for p in tiled(s, e, SHORT, STRAY)]
    chrom, s, e, _ = WINDOW
    kept = tiled(s, e, LONG, kept_depth)
    reads += [(chrom, p, LONG) for p in kept]
    reads += [(chrom, p, SHORT) for p in tiled(s, e, SHORT, STRAY * kept_depth / ON_TARGET)]
    n_rejected = round(len(kept) * rejected_reads_per_kept)
    reads += [(chrom, s + round(k * (e - s - SHORT) / max(1, n_rejected - 1)), SHORT) for k in range(n_rejected)]
    names = [c for c, _ in CONTIGS]
    header = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": n} for c, n in CONTIGS]}
    with pysam.AlignmentFile(str(path), "wb", header=header) as out:
        for i, (chrom, pos, length) in enumerate(sorted(reads, key=lambda r: (names.index(r[0]), r[1]))):
            a = pysam.AlignedSegment()
            a.query_name = f"r{i}"
            a.query_sequence = "A" * length
            a.flag = 0
            a.reference_id = names.index(chrom)
            a.reference_start = max(0, pos)
            a.mapping_quality = 60
            a.cigartuples = [(0, length)]
            out.write(a)
    pysam.index(str(path))
    return path


def write_rules(path, source, changed):
    lines = []
    for ln in source.read_text().splitlines(keepends=True):
        key = ln.split("\t")[0]
        if key in changed:
            cells = ln.rstrip("\n").split("\t")
            cells[1] = changed[key]
            ln = "\t".join(cells) + "\n"
        lines.append(ln)
    path.write_text("".join(lines))
    return path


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
    bed = tmp / "panel.bed"
    bed.write_text("".join(f"{c}\t{s}\t{e}\t{n}\n" for c, s, e, n in PANEL))
    (tmp / "sex_rules.tsv").write_text(SEX_RULES)
    quality_rules = write_rules(tmp / "quality_rules.tsv", QUALITY_RULES, SMALL_GENOME)
    (tmp / "idx.tsv").write_text("chr1\t400000\t10000\t0\nchr2\t400000\t10000\t0\nchr3\t400000\t10000\t0\n"
                                 "chrX\t300000\t3750\t0\nchrY\t200000\t2500\t0\n*\t0\t0\t3\n")
    p = subprocess.run([PYTHON, str(SEX), "--sample", "S", "--sheet-sex", "male", "--idxstats", str(tmp / "idx.tsv"),
                        "--measured-on", "constructed alignment", "--rules-table", str(tmp / "sex_rules.tsv"),
                        "--out", str(tmp / "sex.tsv")], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr

    def quality_table(name, bam, sample="S", rules=quality_rules):
        out = tmp / f"{name}.xy_window_qc.tsv"
        q = subprocess.run([PYTHON, str(QUALITY), "--sample", sample, "--bam", str(bam), "--panel-bed", str(bed),
                            "--sex-rules", str(tmp / "sex_rules.tsv"), "--reference", "sim", "--measured-on",
                            "constructed alignment", "--rules-table", str(rules), "--out", str(out)],
                           capture_output=True, text=True)
        assert q.returncode == 0, q.stderr
        return out, {r["test"]: r for r in table(out)[2]}

    def gene_level(name, bam, quality_path=None, rules_table=RULES):
        out = tmp / name
        out.mkdir()
        cmd = [PYTHON, str(GENE), "--bam", str(bam), "--panel-bed", str(bed), "--sample", "S", "--out-prefix",
               str(out / "S"), "--plot-genes", "none", "--rules-table", str(rules_table), "--sex-table",
               str(tmp / "sex.tsv"), "--sex-reference", "sim"]
        if quality_path:
            cmd += ["--xy-window-table", str(quality_path)]
        q = subprocess.run(cmd, capture_output=True, text=True)
        rows = table(out / "S.gene_cnv.tsv")[2] if q.returncode == 0 else []
        found = [r for r in rows if r["region"] == "WIN"]
        return q, (found[0] if len(found) == 1 else {}), out

    # the four constructed samples: what the window holds, and whether its reads were kept
    rejected = write_bam(tmp / "rejected.bam", ON_TARGET / 2, 1)            # two copies, half the reads rejected
    all_kept = write_bam(tmp / "kept.bam", ON_TARGET, 0)                    # two copies, all reads kept
    kept_one_copy = write_bam(tmp / "kept_one_copy.bam", ON_TARGET / 2, 0)  # one copy, all reads kept
    rejected_one_copy = write_bam(tmp / "rejected_one_copy.bam", ON_TARGET / 4, 1)

    # ---- 1. the window rejected
    q_path, q = quality_table("rejected", rejected)
    ratio = q["depth"]["value"]
    check("rejected: the quality step reads the window as rejected, on both tests",
          q["both"]["reading"] == REJECTED and q["both"]["reading_rule"] == "both_rejected" and
          near(ratio, 0.55, 0.05) and near(q["read_length"]["value"], 0.5, 0.1), str(q["both"]))
    p, row, out_rejected = gene_level("rejected", rejected, q_path)
    check("the gene-level step runs with the table of the quality step", p.returncode == 0, p.stderr[-400:])
    check("rejected: the row is read against the depth ratio that the quality step measured",
          row and row["depth_share_expected"] == f"{float(ratio):g}" and row["copies_expected"] == "2", str(row))
    check("rejected: the row says that the share was measured, with the reading of the quality step",
          row and row["copies_expected_basis"] == REGION.format(share=f"{float(ratio):g}") +
          "measured for this sample by the quality step as the depth ratio of the window, which it reads as "
          f"rejected ({REJECTED}); a change of copies of the whole window would lie in the same ratio",
          row.get("copies_expected_basis", ""))
    check("rejected: two copies, no change",
          row and row["call"] == "NEUTRAL" and near(row["copy_number"], 2.0, 0.1) and
          near(row["log2_vs_panel"], 0.0, 0.08), str(row))

    # ---- 2. the window kept
    q_path, q = quality_table("kept", all_kept)
    check("kept: the quality step reads no sign of rejection",
          q["both"]["reading_rule"] == "both_accepted" and near(q["depth"]["value"], 1.0, 0.05), str(q["both"]))
    p, row, out_kept = gene_level("kept", all_kept, q_path)
    check("kept: the row is read against 1, the depth of two copies",
          p.returncode == 0 and row and row["depth_share_expected"] == "1" and row["copies_expected"] == "2", str(row))
    check("kept: the row says that the quality step does not read the window as rejected, with its reading",
          row and row["copies_expected_basis"] == REGION.format(share="1") +
          f"taken as 1, the quality step does not read the window as rejected ({q['both']['reading']})",
          row.get("copies_expected_basis", ""))
    check("kept: two copies, no change",
          row and row["call"] == "NEUTRAL" and near(row["copy_number"], 2.0, 0.1), str(row))

    # ---- 3. kept, one copy lost
    q_path, q = quality_table("kept_one_copy", kept_one_copy)
    p, row, _ = gene_level("kept_one_copy", kept_one_copy, q_path)
    check("kept, one copy lost: low depth with reads of full length is not rejection",
          q["both"]["reading_rule"] == "both_depth_alone" and near(q["depth"]["value"], 0.5, 0.05), str(q["both"]))
    check("kept, one copy lost: read against 1, the row reads a loss, one copy of two",
          p.returncode == 0 and row and row["depth_share_expected"] == "1" and row["call"] == "LOSS" and
          near(row["copy_number"], 1.0, 0.1) and "a change of copies in the window reads this way" in
          row["copies_expected_basis"], str(row))

    # ---- 4. rejected, one copy lost
    q_path, q = quality_table("rejected_one_copy", rejected_one_copy)
    p, row, _ = gene_level("rejected_one_copy", rejected_one_copy, q_path)
    check("rejected, one copy lost: the quality step reads rejected, at a quarter of the depth",
          q["both"]["reading_rule"] == "both_rejected" and near(q["depth"]["value"], 0.28, 0.05), str(q["depth"]))
    check("rejected, one copy lost: the lost copy lies in the measured ratio and the row reads two copies",
          p.returncode == 0 and row and row["depth_share_expected"] == f"{float(q['depth']['value']):g}" and
          row["call"] == "NEUTRAL" and near(row["copy_number"], 2.0, 0.1), str(row))
    check("the wording of such a row says that a change of copies of the whole window would lie in the ratio",
          row and row["copies_expected_basis"].endswith(
              "a change of copies of the whole window would lie in the same ratio"))

    # ---- 5. a window the quality step could not assess
    strict = write_rules(tmp / "strict.tsv", QUALITY_RULES, dict(SMALL_GENOME, depth_min_controls="99"))
    q_path, q = quality_table("unread", rejected, rules=strict)
    p, row, _ = gene_level("unread", rejected, q_path)
    check("not assessed: any reading other than rejected is read against 1, and the row carries the reading",
          q["both"]["reading_rule"] == "both_not_assessed" and p.returncode == 0 and row and
          row["depth_share_expected"] == "1" and row["copies_expected_basis"] == REGION.format(share="1") +
          "taken as 1, the quality step does not read the window as rejected (not assessed: the depth test not read)",
          str(row))

    # ---- 6. without the table
    p, row, out_fallback = gene_level("fallback_rejected", rejected)
    check("no table: the fallback of the rules table, and the row says that it is the fallback",
          p.returncode == 0 and row and row["depth_share_expected"] == "0.5" and
          row["copies_expected_basis"] == REGION.format(share="0.5") + FALLBACK and row["call"] == "NEUTRAL" and
          near(row["copy_number"], 2.2, 0.15), str(row))
    p, row, _ = gene_level("fallback_kept", all_kept)
    check("no table, reads kept: the fallback is that of a run with rejection, and the row reads a gain",
          p.returncode == 0 and row and row["depth_share_expected"] == "0.5" and row["call"] == "GAIN" and
          near(row["copy_number"], 4.0, 0.2) and row["copies_expected_basis"].endswith(FALLBACK), str(row))
    other = write_rules(tmp / "other_fallback.tsv", RULES, {"two_copy_region_kept_share_fallback": "0.8"})
    p, row, _ = gene_level("fallback_other", all_kept, rules_table=other)
    check("the fallback is the row of the rules table",
          p.returncode == 0 and row and row["depth_share_expected"] == "0.8" and near(row["copy_number"], 2.5, 0.15),
          str(row))
    p, row, _ = gene_level("table_wins", all_kept, quality_table("kept", all_kept)[0], rules_table=other)
    check("with a table the fallback is not used", p.returncode == 0 and row and row["depth_share_expected"] == "1")

    # ---- 7. the head of the tables, and the rest of the tables
    ratio = quality_table("rejected", rejected)[1]["depth"]["value"]
    for name, suffix in (("chrom_cnv", ".tsv"), ("gene_cnv", ".tsv"), ("gene_cnv_segments", ".tsv"),
                         ("gene_cnv_bins", ".tsv.gz")):
        notes = table(out_rejected / f"S.{name}{suffix}")[0]
        check(f"the head of {name} says the share and that it was measured",
              any(n.startswith("# sex of the sample: male") and n.endswith(
                  f"a region of chrX present twice in either sex is read against {float(ratio):g} of what two copies "
                  "give: measured for this sample by the quality step as the depth ratio of the window, which it "
                  f"reads as rejected ({REJECTED}); a change of copies of the whole window would lie in the same "
                  "ratio") for n in notes), str(notes[-3:]))
        c = subprocess.run([PYTHON, str(CELLS), "--table", str(out_rejected / f"S.{name}{suffix}")],
                           capture_output=True, text=True)
        check(f"no empty cell in {name}", c.returncode == 0, c.stderr[-200:])
    check("the head says the fallback where there is no table",
          any(n.endswith(f"is read against 0.5 of what two copies give: {FALLBACK}")
              for n in table(out_fallback / "S.gene_cnv.tsv")[0]))
    for name in ("chrom_cnv", "gene_cnv"):
        with_table = [r for r in table(out_rejected / f"S.{name}.tsv")[2] if r["chrom"] != "chrX"]
        without = [r for r in table(out_fallback / f"S.{name}.tsv")[2] if r["chrom"] != "chrX"]
        check(f"the rows of the autosomes in {name} are the same with and without the table",
              with_table == without and len(without) >= 3)
    check("the columns of the table of regions are the same with and without the table",
          table(out_rejected / "S.gene_cnv.tsv")[1] == table(out_fallback / "S.gene_cnv.tsv")[1])

    # ---- 8. the rule
    rules = describe.read_rules(RULES)
    q_path = quality_table("rejected", rejected)[0]
    share = describe.KeptShare.from_quality_table(rules, q_path, "S")
    check("the rule: the share of a rejected window is the depth ratio of the table",
          share.value == float(ratio) and share.source.startswith("measured for this sample by the quality step"))
    share = describe.KeptShare.from_quality_table(rules, quality_table("kept", all_kept)[0], "S")
    check("the rule: 1 for a window that is not rejected",
          share.value == 1.0 and share.source.startswith("taken as 1, the quality step does not read"))
    share = describe.KeptShare.fallback(rules)
    check("the rule: the fallback", share.value == 0.5 and share.source == FALLBACK)
    place = describe.Expected(rules, None, None, "chrX", "chrY").kept
    check("the rule: expected copies without a share use the fallback", place.value == 0.5 and place.source == FALLBACK)

    def refused(make, *words):
        try:
            make()
        except SystemExit as exc:
            return exc.code not in (0, None) and all(w in str(exc.code) for w in words)
        return False

    def changed(name, edit):
        notes, header, rows = table(q_path)
        rows = edit(header, rows)
        (tmp / name).write_text("\n".join(notes + ["\t".join(header)] + ["\t".join(r[c] for c in header) for r in rows])
                                + "\n")
        return tmp / name

    def without_column(header, rows):
        header.remove("reading_rule")
        return rows

    def without_ratio(header, rows):
        for r in rows:
            if r["test"] == "depth":
                r["value"] = "not assessed"
        return rows

    def share_above_one(header, rows):
        for r in rows:
            if r["test"] == "depth":
                r["value"] = "1.200"
        return rows

    check("refused: the table of another sample",
          refused(lambda: describe.KeptShare.from_quality_table(rules, q_path, "OTHER"), "not that of the sample"))
    check("refused: a table without the key of the reading",
          refused(lambda: describe.KeptShare.from_quality_table(rules, changed("no_key.tsv", without_column), "S"),
                  "has no column reading_rule"))
    check("refused: a table without the row of the two tests together",
          refused(lambda: describe.KeptShare.from_quality_table(
              rules, changed("no_row.tsv", lambda h, rows: [r for r in rows if r["test"] != "both"]), "S"),
              "has no row of the test both"))
    check("refused: a rejected reading without a ratio",
          refused(lambda: describe.KeptShare.from_quality_table(rules, changed("no_ratio.tsv", without_ratio), "S"),
                  "holds no number"))
    check("refused: a share that is not above 0 and at most 1",
          refused(lambda: describe.KeptShare.from_quality_table(rules, changed("above.tsv", share_above_one), "S"),
                  "a share above 0 and at most 1") and refused(lambda: describe.KeptShare(0.0, "x")))
    check("refused: a table that is not there",
          refused(lambda: describe.KeptShare.from_quality_table(rules, tmp / "absent.tsv", "S"), "quality step"))
    p, _, _ = gene_level("refused", rejected, quality_table("named_other", rejected, sample="OTHER")[0])
    check("the step stops on the table of another sample", p.returncode != 0 and "not that of the sample" in p.stderr,
          p.stderr[-200:])

# ---- 9. the step in the pipeline
module = (REPO / "modules" / "local" / "gene_cnv.nf").read_text()
check("the module takes the table of the quality step into a folder of its own",
      "path(xy_window, stageAs: 'xy_window/*')" in module)
check("it hands the table to the script only with a rules table, and not the placeholder",
      "def xy_arg = (with_rules && xy_window.toString().tokenize('/').last() != 'NO_FILE')" in module and
      '? "--xy-window-table ${xy_window}" : \'\'' in module and
      "${transcripts_arg} ${sex_arg} ${xy_arg}" in module)
flow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("the subworkflow gives every sample the table of the quality step where it ran, the placeholder where not",
      re.search(r"ch_xy_window_or_none = t2t_bam_bai\s+\.map \{ meta, _bam, _bai -> tuple\(meta, "
                r"file\(\"\$\{projectDir\}/assets/NO_FILE\", checkIfExists: true\)\) \}\s+"
                r"\.join\(params\.skip_qc \? Channel\.empty\(\) : QC_XY_WINDOW\.out\.table, by: 0, remainder: true\)\s+"
                r"\.map \{ meta, placeholder, table -> tuple\(meta, table \?: placeholder\) \}", flow))
check("and joins it to the input of the gene-level step; a panel without a rules table gets the placeholder",
      ".join(ch_xy_window_or_none, by: 0)" in flow and
      re.search(r"params\.panels\[meta\.panel\]\.gene_cnv_rules\s+\? xy_window : file\(\"\$\{projectDir\}/assets/NO_FILE\"",
                flow))
with open(RULES) as fh:
    rows = {ln.split("\t")[0]: ln.rstrip("\n").split("\t") for ln in fh if not ln.startswith("#") and "\t" in ln}
with open(QUALITY_RULES) as fh:
    quality_rows = {ln.split("\t")[0]: ln.rstrip("\n").split("\t") for ln in fh if not ln.startswith("#") and "\t" in ln}
check("the fallback is a provisional row of 0.5; the fixed row of before is gone",
      rows["two_copy_region_kept_share_fallback"][1:3] == ["0.5", "provisional"] and
      "two_copy_region_kept_share" not in rows)
check("the share of a window that is not rejected is a row of 1",
      rows["two_copy_region_kept_share_not_rejected"][1:3] == ["1", "definition"])
check("the rows of the quality table that are read, and the key that means rejected, are rows of the rules table",
      (rows["kept_share_reading_row"][1], rows["kept_share_ratio_row"][1]) == (quality.BOTH, quality.DEPTH) and
      rows["kept_share_rejected_rule"][1] in quality_rows)
check("the two rules tables agree: the key that means rejected is the reading the laboratory chose",
      quality_rows[rows["kept_share_rejected_rule"][1]][1] == REJECTED)
check("the columns that the gene-level step reads are columns of the quality table",
      all(c in quality.COLUMNS for c in describe.QUALITY_COLUMNS))
check("every wording of the source is a row of the rules table",
      all(rows[k][2] == "definition" for k in ("kept_share_source_measured", "kept_share_source_not_rejected",
                                               "kept_share_source_fallback", "expected_two_copy_region")) and
      "{source}" in rows["expected_two_copy_region"][1])
code = (REPO / "bin" / "gene_cnv_describe.py").read_text() + GENE.read_text()
check("no share, no key of a reading and no wording of the source is written in the scripts",
      not re.search(r"both_rejected|fallback value|taken as|measured for this sample|= 0\.5\b", code))
check("the module of the quality step says which step reads its table",
      "gene-level copy number step (GENE_CNV)" in (REPO / "modules" / "local" / "qc_xy_window.nf").read_text())

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
