#!/usr/bin/env python3
"""
test_qc_xy_window.py

The quality step that asks whether the reads of a panel window were rejected
during sequencing (bin/qc_xy_window.py), on small constructed alignments.
Nothing here is a real sample, a real region or a real coordinate.

The constructed run: three autosomes with four enriched intervals each, an X
chromosome whose first part is carried by Y too, with one panel window in
it, and a Y chromosome whose first part is masked. Accepted reads are 5,000
bases long, rejected reads 500.

the two tests and their reading together
  1. half the reads of the window rejected: depth and read length both lie
     below their limit, and the row of the two together reads the sentence
     the laboratory chose; the figures are those of the constructed reads
  2. reads of mapping quality 0 and secondary records count in neither test;
     supplementary records do not count as reads
  3. all reads of the window accepted: both above their limit
  4. one copy of the window lost: depth below its limit, read length above;
     the row of the two together says a change of copies reads this way
  5. reads rejected in a window with more copies: read length alone
  6. values between the limits: not decided, and the row says which test
where the tests are not read
  7. a panel without a window; a reference that masks nothing; reads in the
     masked part; too few controls; controls that are not enriched
the table
  8. three rows, the columns, no empty cell, the notes, the limits of the
     rules table, what the sample sheet declares; beside every reading the
     key of the row of the rules table that gave it
  9. the limit on the reads of one interval
the selection of intervals
 10. controls spread evenly; off-target stretches from the middle of a gap
refusals
 11. a reference the sex rules do not name; intervals on a chromosome the
     alignment does not hold; limits the wrong way round
the step in the pipeline
 12. the module, the wiring, the publishing, the panel key and its checksum,
     and that limits and wording are rows of the rules table
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

import pysam

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import qc_xy_window as step  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "qc_xy_window.py"
RULES = REPO / "assets" / "qc_xy_window_rules.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"
SENTENCE = "sequencer reference appears unmasked: reads of this window were rejected"

CONTIGS = [("chr1", 400_000), ("chr2", 400_000), ("chr3", 400_000), ("chrX", 300_000), ("chrY", 200_000)]
AUTOSOMES = ["chr1", "chr2", "chr3"]
CONTROLS = [(c, s, s + 20_000, f"T{c[3:]}{i}") for c in AUTOSOMES
            for i, s in enumerate((20_000, 60_000, 100_000, 140_000))]
SMALL = ("chr2", 200_000, 205_000, "SMALL")         # too short to be a control
WINDOW = ("chrX", 20_000, 60_000, "WIN")            # inside the part of X that Y carries too
X_OUTSIDE = ("chrX", 150_000, 170_000, "XOUT")
PANEL = CONTROLS + [SMALL, WINDOW, X_OUTSIDE]
LONG, SHORT = 5_000, 500
# Limits for a genome this small; every other row is that of the table.
SMALL_GENOME = {"control_min_length_bp": "10000", "length_off_target_clear_bp": "10000",
                "length_off_target_min_gap_bp": "40000", "length_off_target_window_bp": "10000"}
SEX_RULES = """key\tvalue
x_chromosome\tchrX
y_chromosome\tchrY
autosomes\tchr1,chr2,chr3
male_min_y_to_autosome\t0.15
female_max_y_to_autosome\t0.08
female_min_x_to_autosome\t0.75
min_autosomal_reads\t1000000
x_two_copy_regions_sim\tchrX:1-100000
y_masked_regions_sim\tchrY:1-100000
x_two_copy_regions_bare\tchrX:1-100000
y_masked_regions_bare\t.
"""

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def evenly(start, end, length, n):
    """n starts of reads of one length that lie whole inside [start, end)."""
    room = end - start - length
    return [start + round(k * room / max(1, n - 1)) for k in range(n)]


def write_bam(path, window_long, window_short, extra=(), on_target=True):
    """The constructed run. window_long and window_short: accepted and rejected reads in the window.
    extra: further records (chromosome, start, length, mapping quality, flag)."""
    reads = []
    for chrom, length in CONTIGS[:4]:
        for pos in range(0, length - SHORT, 1_000):         # rejected reads, off target everywhere
            if not any(c == chrom and pos < e and pos + SHORT > s for c, s, e, _ in PANEL):
                reads.append((chrom, pos, SHORT, 60, 0))
    if on_target:
        for chrom, s, e, _ in CONTROLS:
            reads += [(chrom, p, LONG, 60, 0) for p in evenly(s, e, LONG, 80)]
            reads += [(chrom, p, SHORT, 60, 0) for p in evenly(s, e, SHORT, 8)]
    chrom, s, e, _ = WINDOW
    reads += [(chrom, p, LONG, 60, 0) for p in evenly(s, e, LONG, window_long)]
    reads += [(chrom, p, SHORT, 60, 0) for p in evenly(s, e, SHORT, window_short)]
    reads += list(extra)
    names = [c for c, _ in CONTIGS]
    header = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": n} for c, n in CONTIGS]}
    with pysam.AlignmentFile(str(path), "wb", header=header) as out:
        for i, (chrom, pos, length, mapq, flag) in enumerate(sorted(reads, key=lambda r: (names.index(r[0]), r[1]))):
            a = pysam.AlignedSegment()
            a.query_name = f"r{i}"
            a.query_sequence = "A" * length
            a.flag = flag
            a.reference_id = names.index(chrom)
            a.reference_start = pos
            a.mapping_quality = mapq
            a.cigartuples = [(0, length)]
            out.write(a)
    pysam.index(str(path))
    return path


def write_bed(path, intervals=PANEL):
    path.write_text("".join(f"{c}\t{s}\t{e}\t{n}\n" for c, s, e, n in intervals))
    return path


def write_rules(path, changed):
    lines = []
    for ln in RULES.read_text().splitlines(keepends=True):
        key = ln.split("\t")[0]
        if key in changed:
            cells = ln.rstrip("\n").split("\t")
            cells[1] = changed[key]
            ln = "\t".join(cells) + "\n"
        lines.append(ln)
    path.write_text("".join(lines))
    return path


def run_step(out, bam, bed, rules, sex_rules, reference="sim", declared=("panel_for_masked.bed", "masked")):
    cmd = [PYTHON, str(SCRIPT), "--sample", "S", "--bam", str(bam), "--panel-bed", str(bed),
           "--sex-rules", str(sex_rules), "--reference", reference, "--measured-on", "constructed alignment",
           "--rules-table", str(rules), "--out", str(out)]
    if declared:
        cmd += ["--declared-file", declared[0], "--declared-for", declared[1]]
    return subprocess.run(cmd, capture_output=True, text=True)


def table(path):
    with open(path) as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    notes = [ln for ln in lines if ln.startswith("# ")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("# ")]
    return notes, body[0], {r[1]: dict(zip(body[0], r)) for r in body[1:]}


def refused(p, *words):
    return p.returncode != 0 and all(w in p.stderr for w in words)


with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    bed = write_bed(tmp / "panel.bed")
    rules = write_rules(tmp / "rules.tsv", SMALL_GENOME)
    sex_rules = tmp / "sex_rules.tsv"
    sex_rules.write_text(SEX_RULES)
    control_depth = (80 * LONG + 8 * SHORT) / 20_000
    on_mean = (80 * LONG + 8 * SHORT) / 88

    def outcome(name, window_long, window_short, **kw):
        bam = write_bam(tmp / f"{name}.bam", window_long, window_short, **kw)
        out = tmp / f"{name}.tsv"
        p = run_step(out, bam, bed, rules, sex_rules)
        return p, (table(out) if p.returncode == 0 else ([], [], {})), bam

    # ---- 1. half the reads of the window rejected
    distractors = ([("chrX", p, LONG, 0, 0) for p in evenly(20_000, 60_000, LONG, 50)] +          # mapping quality 0
                   [("chrX", p, LONG, 60, 0x100) for p in evenly(20_000, 60_000, LONG, 30)] +     # secondary
                   [("chr1", p, LONG, 60, 0x800) for p in evenly(285_000, 295_000, LONG, 20)])    # supplementary
    p, (notes, header, row), bam_rejected = outcome("rejected", 80, 80, extra=distractors)
    check("the step runs", p.returncode == 0, p.stderr[-400:])
    depth, length, both = row.get("depth", {}), row.get("read_length", {}), row.get("both", {})
    want_depth = ((80 * LONG + 80 * SHORT) / 40_000) / control_depth
    want_way = ((80 * LONG + 80 * SHORT) / 160 - SHORT) / (on_mean - SHORT)
    check("depth: mean depth of the window over the median of the controls",
          depth.get("value") == f"{want_depth:.3f}" and depth.get("window_figure") == "11.0" and
          depth.get("on_target_figure") == f"{control_depth:.1f}" and
          (depth.get("window_n"), depth.get("on_target_n")) == ("1", "12"), str(depth))
    check("depth below its limit: the reading says low, with value and limit",
          depth.get("reading") == f"depth of the window is low against the other targets ({want_depth:.3f}, below 0.65)",
          depth.get("reading", ""))
    check("read length: the share of the way from off target to on target",
          length.get("value") == f"{want_way:.3f}" and
          (length.get("window_figure"), length.get("on_target_figure"), length.get("off_target_figure")) ==
          ("2750", f"{on_mean:.0f}", "500"), str(length))
    check("read length below its limit: the reading says a large share was rejected",
          length.get("reading", "").startswith("reads of the window are short: a large share was rejected") and
          f"({want_way:.3f}, below 0.65)" in length.get("reading", ""), length.get("reading", ""))
    check("the two together: the sentence the laboratory chose, to the letter",
          both.get("reading") == SENTENCE, both.get("reading", ""))
    check("beside every reading stands the key of its row of the rules table",
          (depth.get("reading_rule"), length.get("reading_rule"), both.get("reading_rule")) ==
          ("depth_rejected", "length_rejected", "both_rejected"), str(both))
    check("the reads read and the shares of short reads",
          (length.get("window_n"), length.get("on_target_n"), length.get("off_target_n")) == ("160", "1056", "30") and
          (length.get("window_short_read_share"), length.get("on_target_short_read_share"),
           length.get("off_target_short_read_share")) == ("0.50", "0.09", "1.00"), str(length))

    # ---- 2. what does not count
    check("reads of mapping quality 0 and secondary records count in neither test",
          depth.get("window_figure") == "11.0" and length.get("window_n") == "160")
    check("supplementary records are not counted as reads off target",
          length.get("off_target_n") == "30" and length.get("off_target_figure") == "500")

    # ---- 3 to 6. the other readings
    p, (_, _, row), bam_accepted = outcome("accepted", 160, 16)
    check("all reads accepted: both tests above their limit, no sign of rejection",
          p.returncode == 0 and row["depth"]["value"] == "1.000" and row["read_length"]["value"] == "1.000" and
          row["depth"]["reading"].startswith("depth of the window is that of the other targets") and
          row["read_length"]["reading"].startswith("reads of the window are as long as those of the other targets") and
          row["both"]["reading"].startswith("no sign of rejection") and
          [row[t]["reading_rule"] for t in row] == ["depth_accepted", "length_accepted", "both_accepted"], str(row))
    p, (_, _, row), _ = outcome("one_copy", 80, 8)
    check("one copy lost: depth below its limit, read length above; a change of copies reads this way",
          p.returncode == 0 and row["depth"]["value"] == "0.500" and row["read_length"]["value"] == "1.000" and
          "a change of copies in the window reads this way" in row["both"]["reading"] and
          SENTENCE not in row["both"]["reading"] and
          [row[t]["reading_rule"] for t in row] == ["depth_rejected", "length_accepted", "both_depth_alone"],
          str(row.get("both")))
    p, (_, _, row), _ = outcome("length_alone", 160, 160)
    check("reads rejected where depth is not low: the row says the tests disagree",
          p.returncode == 0 and float(row["depth"]["value"]) > 0.85 and float(row["read_length"]["value"]) < 0.65 and
          "the two tests disagree" in row["both"]["reading"] and
          row["both"]["reading_rule"] == "both_length_alone", str(row.get("both")))
    p, (_, _, row), _ = outcome("between", 120, 40)
    check("values between the limits: not decided, and the row names the tests",
          p.returncode == 0 and "between the limits" in row["depth"]["reading"] and
          "between the limits" in row["read_length"]["reading"] and
          row["both"]["reading"] == "not decided: the depth test and the read-length test between the limits" and
          [row[t]["reading_rule"] for t in row] == ["depth_between", "length_between", "both_undecided"], str(row))

    # ---- 7. where the tests are not read
    no_window = write_bed(tmp / "no_window.bed", [iv for iv in PANEL if iv != WINDOW])
    p = run_step(tmp / "nw.tsv", bam_rejected, no_window, rules, sex_rules)
    r = table(tmp / "nw.tsv")[2] if p.returncode == 0 else {}
    check("a panel without a window: not assessed on every row, the window reads none",
          r and all(r[t]["reading"] == "not assessed: the panel has no interval in a region of chrX that chrY "
                    "also carries" for t in r) and r["depth"]["window"] == "none" and
          r["depth"]["value"] == "not assessed" and
          all(r[t]["reading_rule"] == "not_assessed_no_window" for t in r), str(r) + p.stderr[-200:])
    p = run_step(tmp / "bare.tsv", bam_rejected, bed, rules, sex_rules, reference="bare")
    r = table(tmp / "bare.tsv")[2] if p.returncode == 0 else {}
    check("a reference that masks nothing: not assessed, the alignment splits the reads too",
          r and all("masks no part of chrY" in r[t]["reading"] for t in r), str(r) + p.stderr[-200:])
    in_masked = write_bam(tmp / "in_masked.bam", 80, 80, extra=[("chrY", 10_000 + 100 * k, SHORT, 60, 0)
                                                                 for k in range(7)])
    p = run_step(tmp / "im.tsv", in_masked, bed, rules, sex_rules)
    r = table(tmp / "im.tsv")[2] if p.returncode == 0 else {}
    check("reads in the masked part: not assessed, with their number",
          r and all(r[t]["reads_in_masked_part"] == "7" and "7 read(s) of this alignment lie in the part of chrY"
                    in r[t]["reading"] for t in r), str(r) + p.stderr[-200:])
    few = write_bed(tmp / "few.bed", CONTROLS[:9] + [WINDOW])
    p = run_step(tmp / "few.tsv", bam_rejected, few, rules, sex_rules)
    r = table(tmp / "few.tsv")[2] if p.returncode == 0 else {}
    check("too few controls: the depth test is not read, the read-length test is, the row of both says which",
          r and r["depth"]["reading"] == "not assessed: 9 autosomal panel interval(s) of 10000 bp or more, 10 needed"
          and r["read_length"]["value"] != "not assessed" and
          r["both"]["reading"] == "not assessed: the depth test not read" and
          (r["depth"]["reading_rule"], r["both"]["reading_rule"]) == ("not_assessed_few_controls", "both_not_assessed"),
          str(r) + p.stderr[-200:])
    elsewhere = write_bed(tmp / "elsewhere.bed", [(c, s + 200_000, e + 200_000, n) for c, s, e, n in CONTROLS]
                          + [WINDOW])
    p = run_step(tmp / "else.tsv", bam_rejected, elsewhere, rules, sex_rules)
    r = table(tmp / "else.tsv")[2] if p.returncode == 0 else {}
    check("controls that were not enriched: neither test is read, and each row says why",
          r and "12 of 12 control intervals lie below 0.4 of the window's depth" in r["depth"]["reading"] and
          r["read_length"]["reading"].startswith("not assessed: reads on target (500 bp) are not longer") and
          r["both"]["reading"] == "not assessed: the depth test and the read-length test not read",
          str(r) + p.stderr[-200:])

    # ---- 8. the table
    out = tmp / "rejected.tsv"
    check("three rows, one for each test and one for the two together",
          list(row) == ["depth", "read_length", "both"] and header == step.COLUMNS, str(header))
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(out)], capture_output=True, text=True)
    check("no empty cell", q.returncode == 0, q.stderr[-200:])
    check("the window is named as the interval file names it, 1-based",
          depth.get("window") == "chrX:20001-60000 (WIN)", depth.get("window", ""))
    check("the limits of the rules table stand beside each value; the row of both has none",
          (depth.get("rejected_below"), depth.get("accepted_above")) == ("0.65", "0.85") and
          (length.get("rejected_below"), length.get("accepted_above")) == ("0.65", "0.85") and
          (both.get("value"), both.get("rejected_below")) == ("not applicable", "not applicable"))
    check("what the sample sheet declares stands beside what the reads show",
          all((r_["interval_file_declared"], r_["interval_file_written_for"], r_["measured_on"]) ==
              ("panel_for_masked.bed", "masked", "constructed alignment") for r_ in (depth, length, both)))
    p = run_step(tmp / "nd.tsv", bam_rejected, bed, rules, sex_rules, declared=None)
    r = table(tmp / "nd.tsv")[2] if p.returncode == 0 else {}
    check("no interval file declared: the cells say so",
          r and r["both"]["interval_file_declared"] == "not declared" and
          r["both"]["interval_file_written_for"] == "not declared", str(r.get("both")))
    check("the notes: what the table is, that it gates nothing, the one step that reads it, the rows, and the "
          "tables it was read with",
          len(notes) == 7 and "nothing is gated. One step reads it: the gene-level copy number step" in notes[0] and
          "constructed alignment" in notes[0] and "row depth" in notes[1] and "row read_length" in notes[2] and
          "row both" in notes[3] and notes[4].startswith("# reading_rule: the key of the row of the rules table") and
          "reads_in_masked_part" in notes[5] and
          re.fullmatch(r"# qc_xy_window\.py \d+\.\d+\.\d+; rules table rules\.tsv, MD5 [0-9a-f]{8}; "
                       r"sex rules table sex_rules\.tsv, reference sim", notes[6]), str(notes))
    check("the key stands beside the reading, and every key of the three rows is a row of the rules table",
          header.index("reading_rule") == header.index("reading") + 1 and
          all(any(ln.startswith(row_[c] + "\t") for ln in RULES.read_text().splitlines())
              for row_ in (depth, length, both) for c in ("reading_rule",)), str(header))

    # ---- 9. the limit on the reads of one interval
    capped = write_rules(tmp / "capped.tsv", dict(SMALL_GENOME, length_max_reads_per_interval="50"))
    p = run_step(tmp / "cap.tsv", bam_rejected, bed, capped, sex_rules)
    r = table(tmp / "cap.tsv")[2] if p.returncode == 0 else {}
    check("at the limit the window holds that many reads and the row says the limit was reached",
          r and r["read_length"]["window_n"] == "50" and r["read_length"]["window_reads_capped"] == "yes" and
          length.get("window_reads_capped") == "no", str(r.get("read_length")))

    # ---- 11. refusals
    check("refused: a reference the sex rules do not name",
          refused(run_step(tmp / "x.tsv", bam_rejected, bed, rules, sex_rules, reference="other"),
                  "no regions for the reference 'other'"))
    foreign = write_bed(tmp / "foreign.bed", PANEL + [("chr9", 1_000, 30_000, "FOREIGN")])
    check("refused: intervals on a chromosome the alignment does not hold",
          refused(run_step(tmp / "x.tsv", bam_rejected, foreign, rules, sex_rules),
                  "chr9", "not named as the alignment names its chromosomes"))
    turned = write_rules(tmp / "turned.tsv", dict(SMALL_GENOME, depth_rejected_below="0.9"))
    check("refused: limits the wrong way round",
          refused(run_step(tmp / "x.tsv", bam_rejected, bed, turned, sex_rules), "depth_rejected_below", "lies above"))

# ---- 10. the selection of intervals
sixty = [("chr1", 1_000 * i, 1_000 * i + 500, "") for i in range(60)]
check("controls spread evenly: one in every len // wanted, from the first, in the order of name and start",
      [iv[1] for iv in step.spread_evenly(sixty[::-1], 25)] == [2_000 * i for i in range(25)])
check("fewer controls than twice the number wanted: the first of them",
      step.spread_evenly(CONTROLS[::-1], 25) == sorted(CONTROLS) and
      len(step.spread_evenly(sixty[:30], 25)) == 25)
check("chromosomes stand in the order of their names as text",
      [iv[0] for iv in step.spread_evenly([("chr2", 1, 2, ""), ("chr10", 1, 2, ""), ("chr1", 1, 2, "")], 25)] ==
      ["chr1", "chr10", "chr2"])
stretches = step.off_target_stretches(PANEL, dict(CONTIGS), AUTOSOMES, 10_000, 40_000, 10_000, 25)
check("off-target stretches: from the middle of every gap that is long enough, on the autosomes only",
      stretches == [("chr1", 285_000, 295_000, ""), ("chr2", 307_500, 317_500, ""), ("chr3", 285_000, 295_000, "")],
      str(stretches))
check("the first of them are taken, in the order of chromosome name and start",
      step.off_target_stretches(PANEL, dict(CONTIGS), AUTOSOMES, 10_000, 40_000, 10_000, 2) == stretches[:2])
check("an interval touches a region by one base, and not beside it",
      step.touches(("chrX", 99_999, 120_000), [("chrX", 1, 100_000)]) and
      not step.touches(("chrX", 100_000, 120_000), [("chrX", 1, 100_000)]) and
      not step.touches(("chr1", 10, 20), [("chrX", 1, 100_000)]))

# ---- 12. the step in the pipeline
module = (REPO / "modules" / "local" / "qc_xy_window.nf").read_text()
check("the module hands the script the alignment, the intervals, the two tables and the label of the reference",
      all(t in module for t in ("--bam           ${bam}", "--panel-bed     ${panel_bed}",
                                "--sex-rules     ${sex_rules_table}", "--reference     t2t",
                                "--rules-table   ${rules}", '--declared-file "${declared_file}"',
                                '--declared-for  "${declared_for}"')))
check("the module names the scripts its command imports, tests its output and has a stub",
      re.search(r"#\s+copy_number_tables\.py sample_sex\.py\n", module) and
      "check_table_cells.py --table ${meta.id}.xy_window_qc.tsv" in module and
      re.search(r"stub:\s+\"\"\"\s+touch \$\{meta\.id\}\.xy_window_qc\.tsv", module))
check("the script is executable", os.access(SCRIPT, os.X_OK))
flow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("the subworkflow runs the step in the quality control, for the panels with a rules table",
      "include { QC_XY_WINDOW         } from '../../modules/local/qc_xy_window.nf'" in flow and
      re.search(r"if \(!params\.skip_qc\) \{\s+.+?QC_ONTARGET\(with_targets\.map .+?QC_XY_WINDOW\(", flow, re.S) and
      ".filter { meta, _bam, _bai, _bed -> params.panels[meta.panel]?.qc_xy_window_rules }" in flow)
check("it is handed the enriched intervals, the sex rules and what the sample sheet declares",
      "file(params.sample_sex_rules, checkIfExists: true)" in flow and
      "meta.enrichment?.file_name ?: ''" in flow and "meta.enrichment?.reference ?: ''" in flow)
publish = (REPO / "conf" / "modules.config").read_text()
check("the table is published with the quality control of the sample",
      re.search(r"withName: QC_XY_WINDOW \{\s+publishDir = \[ path: \{ \"\$\{params\.outdir\}/t2t/qc/\$\{meta\.id\}\" \}, "
                r"mode: 'copy', overwrite: true,\s+pattern: '\*\.xy_window_qc\.tsv' \]", publish))
digest = hashlib.md5(RULES.read_bytes()).hexdigest()[:8]
check("the panels of the present name the rules table, with its checksum",
      panel_blocks.named_by_present("qc_xy_window_rules") and
      all(panel_blocks.path(p, "qc_xy_window_rules") == RULES and panel_blocks.stated(p, "qc_xy_window_rules") == digest
          for p in panel_blocks.present()))
with open(RULES) as fh:
    table_rows = {ln.split("\t")[0]: ln.rstrip("\n").split("\t") for ln in fh if not ln.startswith("#") and "\t" in ln}
check("the sentence is a row of the rules table, a definition, and stands nowhere in the script",
      table_rows["both_rejected"][1] == SENTENCE and table_rows["both_rejected"][2] == "definition" and
      "appears unmasked" not in SCRIPT.read_text())
check("the four limits of the readings are provisional and name the bundle's scripts as their source",
      all(table_rows[k][2] == "provisional" and "qc/par1_" in table_rows[k][4]
          for k in ("depth_rejected_below", "depth_accepted_above", "length_rejected_below", "length_accepted_above")))
check("no limit and no reading is written in the script",
      not re.search(r"0\.65|0\.85|100000|100_000|20000|20_000|300000|rejected during|low against",
                    SCRIPT.read_text().split('"""', 2)[2]))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
