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
  2. the window kept: the quality step reads its reads as kept, the row
     is read against 1, records that and the reading of the quality step,
     and reads two copies, no change
what the share does to a change of copies
  3. the window kept, one copy lost: read against 1, the row reads a loss
  4. the window rejected, one copy lost: the lost copy lies in the measured
     ratio, the row reads two copies, and its wording says that it would
  5. a window that the quality step could not assess (a test not read, a
     test between its limits, the two tests in disagreement): no share is
     taken, least of all 1. The row of the region holds what was measured
     and reads not assessed in its level, ratio, copies and call, with the
     reading of that step and of each of its tests as the reason; the
     region has no part in the baseline of its chromosome; its bins have no
     own level; its segments are still read; the readings of the run say
     that the region has no level; a region empty here and covered in the
     reference keeps the call of cover, without a level
without the table
  6. the fallback of the rules table, and the row says that it is the
     fallback; a sample whose reads were kept then reads a gain
the head of the tables, and the rest of the tables
  7. every table of the step says the share and where it is from; no empty
     cell; rows of the autosomes are the same with and without the table
the rule (bin/gene_cnv_describe.py, KeptShare)
  8. the share from a table, and no share from a table that is not
     assessed; refused: the table of another sample, a table without the
     key of the reading, a missing row, a rejected reading without a ratio,
     a share outside 0 to 1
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
RUN = REPO / "bin" / "gene_cnv_run.py"

CONTIGS = [("chr1", 400_000), ("chr2", 400_000), ("chr3", 400_000), ("chrX", 300_000), ("chrY", 200_000)]
CONTROLS = [(c, s, s + 20_000, f"T{c[3:]}{i}") for c in ("chr1", "chr2", "chr3")
            for i, s in enumerate((20_000, 60_000, 100_000, 140_000))]
WINDOW = ("chrX", 20_000, 60_000, "WIN")
PANEL = CONTROLS + [WINDOW]
# Three more intervals on X, outside the part that Y carries: with them the chromosome has a baseline of its
# own, so that what a region adds to it can be seen. One copy lies there in a male.
X_OUTSIDE = [("chrX", s, s + 20_000, f"TX{i}") for i, s in enumerate((120_000, 160_000, 200_000))]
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
NOT_ASSESSED = "region of the X chromosome present twice in either sex; not assessed: the share of its reads kept " \
               "during sequencing is not known, so its depth has nothing to be read against: the quality step reads " \
               "the window neither as rejected nor as kept ({reading}; depth: {depth}; read_length: {length})"
LEVEL_CELLS = ("median_log2", "log2_vs_panel", "ratio", "copy_number", "call", "depth_share_expected")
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


def write_bam(path, kept_depth, rejected_reads_per_kept, x_outside=0.0, hole=None):
    """The constructed run. kept_depth: depth of accepted reads in the window. rejected_reads_per_kept: reads of
    the window that were rejected, for every read that was kept. x_outside: depth of accepted reads on the
    intervals of X outside the part that Y carries; 0 writes none. hole: (start, end) inside the window that no
    accepted read of the window covers."""
    reads = []
    if x_outside:
        for chrom, s, e, _ in X_OUTSIDE:
            reads += [(chrom, p, LONG) for p in tiled(s, e, LONG, x_outside)]
    for chrom, length in CONTIGS[:3]:                          # rejected reads off target, far from the panel
        reads += [(chrom, pos, SHORT) for pos in range(200_000, length - SHORT, 1_000)]
    for chrom, s, e, _ in CONTROLS:
        reads += [(chrom, p, LONG) for p in tiled(s, e, LONG, ON_TARGET)]
        reads += [(chrom, p, SHORT) for p in tiled(s, e, SHORT, STRAY)]
    chrom, s, e, _ = WINDOW
    kept = tiled(s, e, LONG, kept_depth)
    if hole:
        kept = [p for p in kept if p + LONG <= hole[0] or p >= hole[1]]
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

    def gene_level(name, bam, quality_path=None, rules_table=RULES, panel=bed, sample="S", mates=(), plot="none"):
        out = tmp / name
        out.mkdir()
        cmd = [PYTHON, str(GENE), "--bam", str(bam), "--panel-bed", str(panel), "--sample", sample, "--out-prefix",
               str(out / sample), "--plot-genes", plot, "--rules-table", str(rules_table), "--sex-table",
               str(tmp / "sex.tsv"), "--sex-reference", "sim"]
        for mate in mates:
            cmd += ["--reference-bam", str(mate)]
        if quality_path:
            cmd += ["--xy-window-table", str(quality_path)]
        q = subprocess.run(cmd, capture_output=True, text=True)
        rows = table(out / f"{sample}.gene_cnv.tsv")[2] if q.returncode == 0 else []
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
    check("kept: the row says that the quality step reads the reads of the window as kept, with its reading",
          row and row["copies_expected_basis"] == REGION.format(share="1") +
          f"taken as 1, the quality step reads the reads of the window as kept ({q['both']['reading']})",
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
          row["copies_expected_basis"] and "reads the reads of the window as kept" in row["copies_expected_basis"],
          str(row))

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
    p, row, out_unread = gene_level("unread", rejected, q_path)
    reason = NOT_ASSESSED.format(reading=q["both"]["reading"], depth=q["depth"]["reading"],
                                 length=q["read_length"]["reading"])
    check("not assessed: the quality step did not read one of its tests",
          q["both"]["reading_rule"] == "both_not_assessed" and
          q["both"]["reading"] == "not assessed: the depth test not read" and
          q["depth"]["reading"].startswith("not assessed: ") and "99 needed" in q["depth"]["reading"], str(q["both"]))
    check("not assessed: the gene-level step runs", p.returncode == 0 and bool(row), p.stderr[-400:])
    check("not assessed: no share of 1 and no other share; level, ratio, copies and call read not assessed",
          row and all(row[c] == "not assessed" for c in LEVEL_CELLS), str(row))
    check("not assessed: the reason is on the row, with the reading of the quality step and of each of its tests",
          row and row["copies_expected_basis"] == reason and "99 needed" in reason,
          row.get("copies_expected_basis", ""))
    check("not assessed: two copies are expected still, and the row holds what was measured",
          row and row["copies_expected"] == "2" and near(row["depth_over_autosomal_median"], 0.55, 0.06) and
          near(row["median_depth"], 11.0, 1.5) and row["covered_share"] == "1.000", str(row))
    notes, _, _ = table(out_unread / "S.gene_cnv.tsv")
    check("not assessed: the head of the table says so, with the reason, and names no share",
          any(n.startswith("# sex of the sample: male") and n.endswith(
              "a region of chrX present twice in either sex is not assessed: the quality step reads the window "
              f"neither as rejected nor as kept ({q['both']['reading']}; depth: {q['depth']['reading']}; "
              f"read_length: {q['read_length']['reading']})") for n in notes) and
          not any(n.startswith("# sex of the sample") and "is read against" in n for n in notes),
          str(notes[-3:]))
    for name, suffix in (("chrom_cnv", ".tsv"), ("gene_cnv", ".tsv"), ("gene_cnv_segments", ".tsv"),
                         ("gene_cnv_bins", ".tsv.gz")):
        c = subprocess.run([PYTHON, str(CELLS), "--table", str(out_unread / f"S.{name}{suffix}")],
                           capture_output=True, text=True)
        check(f"not assessed: no empty cell in {name}", c.returncode == 0, c.stderr[-200:])
    bins = table(out_unread / "S.gene_cnv_bins.tsv.gz")[2]
    in_window = [b for b in bins if b["region"] == "WIN"]
    check("not assessed: the bins of the region have no own level, and their depth is written",
          len(in_window) == 40 and all(b["log2_own"] == "not assessed" for b in in_window) and
          all(near(b["depth_over_autosomal_median"], 0.55, 0.12) for b in in_window) and
          all(near(b["log2_own"], 0.0, 0.3) for b in bins if b["region"] != "WIN"), str(in_window[:1]))
    check("not assessed: without a reference value a bin has no reference-adjusted level either",
          all(b["reference_used"] == "no" and b["log2_reference_adjusted"] == "not assessed" for b in in_window))
    for name in ("chrom_cnv", "gene_cnv"):
        unread_rows = [r for r in table(out_unread / f"S.{name}.tsv")[2] if r["chrom"] != "chrX"]
        read_rows = [r for r in table(out_rejected / f"S.{name}.tsv")[2] if r["chrom"] != "chrX"]
        check(f"not assessed: the rows of the autosomes in {name} are those of the sample when it is assessed",
              unread_rows == read_rows and len(read_rows) >= 3)

    # the other readings that are neither rejected nor kept: a test between its limits, the tests in disagreement
    between = write_rules(tmp / "between.tsv", QUALITY_RULES, dict(SMALL_GENOME, depth_rejected_below="0.3"))
    q_path, q = quality_table("between", rejected, rules=between)
    p, row, _ = gene_level("between", rejected, q_path)
    check("a test between its limits: the quality step does not decide, and the row reads not assessed",
          q["both"]["reading_rule"] == "both_undecided" and p.returncode == 0 and row and
          all(row[c] == "not assessed" for c in LEVEL_CELLS) and
          row["copies_expected_basis"] == NOT_ASSESSED.format(
              reading=q["both"]["reading"], depth=q["depth"]["reading"], length=q["read_length"]["reading"]),
          str(q["both"]) + str(row))
    apart = write_rules(tmp / "apart.tsv", QUALITY_RULES,
                        dict(SMALL_GENOME, depth_rejected_below="0.2", depth_accepted_above="0.3"))
    q_path, q = quality_table("apart", rejected, rules=apart)
    p, row, _ = gene_level("apart", rejected, q_path)
    check("reads rejected with a depth that is not low: the two tests disagree, and the row reads not assessed",
          q["both"]["reading_rule"] == "both_length_alone" and p.returncode == 0 and row and
          all(row[c] == "not assessed" for c in LEVEL_CELLS) and
          "the two tests disagree" in row["copies_expected_basis"], str(q["both"]) + str(row))

    # the baseline of the chromosome: a region that is not assessed has no part in it
    wide_bed = tmp / "wide.bed"
    wide_bed.write_text("".join(f"{c}\t{s}\t{e}\t{n}\n" for c, s, e, n in PANEL + X_OUTSIDE))
    low_x = write_bam(tmp / "low_x.bam", ON_TARGET / 2, 1, x_outside=ON_TARGET / 2)

    def quality_wide(name, bam, rules):
        out = tmp / f"{name}.xy_window_qc.tsv"
        q = subprocess.run([PYTHON, str(QUALITY), "--sample", "S", "--bam", str(bam), "--panel-bed", str(wide_bed),
                            "--sex-rules", str(tmp / "sex_rules.tsv"), "--reference", "sim", "--measured-on",
                            "constructed alignment", "--rules-table", str(rules), "--out", str(out)],
                           capture_output=True, text=True)
        assert q.returncode == 0, q.stderr
        return out

    p, row, out_wide = gene_level("wide_unread", low_x, quality_wide("wide_unread", low_x, strict), panel=wide_bed)
    chrom_x = [r for r in table(out_wide / "S.chrom_cnv.tsv")[2] if r["chrom"] == "chrX"] if p.returncode == 0 else []
    p2, row2, out_wide2 = gene_level("wide_read", low_x, quality_wide("wide_read", low_x, quality_rules),
                                     panel=wide_bed)
    chrom_x2 = ([r for r in table(out_wide2 / "S.chrom_cnv.tsv")[2] if r["chrom"] == "chrX"]
                if p2.returncode == 0 else [])
    check("not assessed: the region has no part in the baseline of its chromosome",
          len(chrom_x) == 1 and chrom_x[0]["n_regions"] == "3" and chrom_x[0]["used_as_baseline"] == "yes" and
          row and row["call"] == "not assessed", str(chrom_x) + p.stderr[-200:])
    check("assessed, the same region is one of the regions of that baseline",
          len(chrom_x2) == 1 and chrom_x2[0]["n_regions"] == "4" and row2 and row2["call"] == "NEUTRAL",
          str(chrom_x2) + p2.stderr[-200:])
    check("not assessed: the baseline of the chromosome is still written on the row",
          row and near(row["chrom_baseline"], float(chrom_x[0]["median_log2"]) if chrom_x else 9, 0.002), str(row))
    others = [r for r in table(out_wide / "S.gene_cnv.tsv")[2] if r["region"].startswith("TX")] if chrom_x else []
    check("not assessed: the other regions of the chromosome are read as before",
          len(others) == 3 and all(r["call"] == "NEUTRAL" and r["copies_expected"] == "1" for r in others),
          str(others[:1]))

    # the segments of a region that is not assessed, with run-mates; the readings of the run; the plot
    holed = write_bam(tmp / "holed.bam", ON_TARGET / 2, 1, hole=(35_000, 45_000))
    mate_a = write_bam(tmp / "mate_a.bam", ON_TARGET / 2, 1)
    mate_b = write_bam(tmp / "mate_b.bam", ON_TARGET * 0.45, 1)     # not the same values as the first
    q_holed = quality_table("holed", holed, rules=strict)[0]
    p, row, out_holed = gene_level("holed_unread", holed, q_holed, mates=(mate_a, mate_b), plot="called")
    segments = ([s for s in table(out_holed / "S.gene_cnv_segments.tsv")[2] if s["region"] == "WIN"]
                if p.returncode == 0 else [])
    losses = [s for s in segments if s["call"] == "LOSS"]
    check("not assessed: the segments of the region are still read, each against the level of its own region",
          row and row["call"] == "not assessed" and
          any(float(s["departure_log2"]) < -2.0 and int(s["start"]) <= 35_000 and int(s["end"]) >= 45_000
              for s in losses) and all(s["copies_expected"] == "2" for s in losses),
          str(segments[:2]) + p.stderr[-300:])
    p_read, row_read, out_holed_read = gene_level("holed_read", holed, quality_table("holed_r", holed)[0],
                                                  mates=(mate_a, mate_b))
    read_losses = ([s for s in table(out_holed_read / "S.gene_cnv_segments.tsv")[2]
                    if s["region"] == "WIN" and s["call"] == "LOSS"] if p_read.returncode == 0 else [])
    keys = ("start", "end", "departure_log2", "copy_number", "call", "own_departure_log2", "default_view")
    check("they are the segments of the same sample when its window is assessed",
          losses and [[s[k] for k in keys] for s in losses] == [[s[k] for k in keys] for s in read_losses],
          str([[s[k] for k in keys] for s in read_losses]))
    alone = [gene_level(f"holed_alone_{n}", holed, q_path) for n, q_path in
             (("unread", q_holed), ("read", quality_table("holed_r", holed)[0]))]
    alone_losses = [[[s[k] for k in keys] for s in table(out / "S.gene_cnv_segments.tsv")[2]
                     if s["region"] == "WIN" and s["call"] == "LOSS"] if q.returncode == 0 else []
                    for q, _, out in alone]
    check("and without a reference, where every bin stands on the sample's own depth: no share is assumed",
          alone_losses[0] and alone_losses[0] == alone_losses[1] and alone[0][1].get("call") == "not assessed" and
          alone[1][1].get("call") not in (None, "not assessed"), str(alone_losses) + str(alone[1][1]))
    bins = table(out_holed / "S.gene_cnv_bins.tsv.gz")[2] if p.returncode == 0 else []
    in_window = [b for b in bins if b["region"] == "WIN"]
    check("not assessed, with a reference: the bins keep their level against the run-mates, and have no own level",
          in_window and all(b["log2_own"] == "not assessed" for b in in_window) and
          any(b["reference_used"] == "yes" and near(b["log2_reference_adjusted"], 0.0, 0.3) for b in in_window) and
          all(b["log2_reference_adjusted"] == "not assessed" for b in in_window if b["reference_used"] == "no"),
          str(in_window[:1]))
    plots = sorted((out_holed / "S.gene_cnv_plots").glob("*.png")) if p.returncode == 0 else []
    check("not assessed: the region is drawn with the regions that have a call other than no change",
          [f.name for f in plots] == ["S.WIN.png"], str(plots))

    def run_readings(name, own_dir, mate_dirs):
        out = tmp / f"{name}.run.tsv"
        cmd = [PYTHON, str(RUN), "--sample", "S", "--rules-table", str(RULES), "--out", str(out), "--regions",
               str(own_dir / "S.gene_cnv.tsv")]
        cmd += [str(d / f"{d.name}.gene_cnv.tsv") for d in mate_dirs]
        q = subprocess.run(cmd, capture_output=True, text=True)
        rows = table(out)[2] if q.returncode == 0 else []
        found = [r for r in rows if r["region"] == "WIN"]
        return q, (found[0] if len(found) == 1 else {})

    mate_dirs = []
    for label, bam in (("M1", mate_a), ("M2", mate_b)):
        others = [holed, mate_b if label == "M1" else mate_a]
        q_mate = quality_table(label, bam, sample=label)[0]
        pm, _, out_mate = gene_level(label, bam, q_mate, sample=label, mates=others)
        assert pm.returncode == 0, pm.stderr[-300:]
        mate_dirs.append(out_mate)
    p, run_row = run_readings("holed", out_holed, mate_dirs)
    check("the readings of the run: a region without a level says so, and is no candidate artefact",
          p.returncode == 0 and run_row and run_row["call"] == "not assessed" and
          run_row["same_reading_in_run"] == "no" and run_row["run_mate_calls"] == "NEUTRAL;NEUTRAL" and
          run_row["candidate_artefact_in_run"] == "not assessed: the region has no level in this sample",
          str(run_row) + p.stderr[-300:])
    c = subprocess.run([PYTHON, str(CELLS), "--table", str(tmp / "holed.run.tsv")], capture_output=True, text=True)
    check("the readings of the run: no empty cell", c.returncode == 0, c.stderr[-200:])

    # empty here, covered in the reference: the call of cover needs no share
    empty = write_bam(tmp / "empty.bam", 0.0, 0)
    q_empty, q = quality_table("empty", empty)
    p, row, _ = gene_level("empty", empty, q_empty, mates=(mate_a, mate_b))
    check("empty here and covered in the reference: the quality step cannot assess a window without reads",
          q["both"]["reading_rule"] == "both_not_assessed", str(q["both"]))
    check("the call is that of cover, which needs no share; the level, ratio and copies read not assessed",
          p.returncode == 0 and row and row["call"] == "HOMOZYGOUS_LOSS" and
          all(row[c] == "not assessed" for c in LEVEL_CELLS if c != "call") and
          row["covered_share"] == "0.000" and "nothing to be read against" in row["copies_expected_basis"],
          str(row) + p.stderr[-300:])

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
    check("the rule: 1 for a window whose reads the quality step reads as kept",
          share.value == 1.0 and share.assessed and
          share.source.startswith("taken as 1, the quality step reads the reads of the window as kept"))
    share = describe.KeptShare.from_quality_table(rules, quality_table("unread", rejected, rules=strict)[0], "S")
    check("the rule: no share for a window that the quality step does not assess, and the reason",
          share.value is None and not share.assessed and
          share.source.startswith("the quality step reads the window neither as rejected nor as kept (not assessed: "
                                  "the depth test not read; depth: not assessed: ") and
          "; read_length: " in share.source, share.source)
    place = describe.Expected(rules, {"sex": "male", "sex_source": "x", "x_chromosome": "chrX",
                                      "y_chromosome": "chrY", "two_copy": {"sim": [("chrX", 1, 100_000)]},
                                      "x_copies": "1", "y_copies": "1"}, "sim", "chrX", "chrY", share).at(
                                          "chrX", 20_000, 60_000)
    check("the rule: such a region has two copies expected, no share to show, and the wording for its level",
          place.copies == "2" and place.unread == "not assessed" and place.share is None and
          place.cells(rules)["depth_share_expected"] == "not assessed" and
          place.copy_number(rules, 2.0) == "not assessed" and
          place.level_cells({"ratio": "1.000"}) == {"ratio": "not assessed"})
    read_place = describe.Place("2", 1.0, "autosome")
    check("the rule: a region that is read keeps its cells",
          read_place.unread == "" and read_place.level_cells({"ratio": "1.000"}) == {"ratio": "1.000"} and
          read_place.copy_number(rules, 2.0) == "2.00")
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
check("the share of a window whose reads were kept is a row of 1; the row of before, for every reading that "
      "is not rejected, is gone",
      rows["two_copy_region_kept_share_kept"][1:3] == ["1", "definition"] and
      "two_copy_region_kept_share_not_rejected" not in rows and "kept_share_source_not_rejected" not in rows)
kept_keys = rows["kept_share_kept_rules"][1].split(";")
check("the readings that mean kept are keys of the rules table of the quality step, and say that reads were kept",
      kept_keys == ["both_accepted", "both_depth_alone"] and all(k in quality_rows for k in kept_keys) and
      "no sign of rejection" in quality_rows["both_accepted"][1] and
      "its reads were not rejected" in quality_rows["both_depth_alone"][1] and
      rows["kept_share_rejected_rule"][1] not in kept_keys)
both_keys = sorted(k for k in quality_rows if k.startswith("both_"))
check("every other reading of the two tests together is read as not assessed",
      sorted(set(both_keys) - set(kept_keys) - {rows["kept_share_rejected_rule"][1]}) ==
      ["both_length_alone", "both_not_assessed", "both_undecided"])
check("the wording of a region that is not assessed is rows of the rules table",
      rows["level_not_assessed"][1:3] == ["not assessed", "definition"] and
      all(rows[k][2] == "definition" for k in (
          "expected_two_copy_region_not_assessed", "kept_share_source_not_assessed", "kept_share_test_reading",
          "statement_two_copy_region_not_assessed", "plot_not_assessed", "candidate_artefact_not_assessed")) and
      "{source}" in rows["expected_two_copy_region_not_assessed"][1] and
      "{tests}" in rows["kept_share_source_not_assessed"][1])
check("the rows of the quality table that are read, and the key that means rejected, are rows of the rules table",
      (rows["kept_share_reading_row"][1], rows["kept_share_ratio_row"][1]) == (quality.BOTH, quality.DEPTH) and
      rows["kept_share_rejected_rule"][1] in quality_rows)
check("the two rules tables agree: the key that means rejected is the reading the laboratory chose",
      quality_rows[rows["kept_share_rejected_rule"][1]][1] == REJECTED)
check("the columns that the gene-level step reads are columns of the quality table",
      all(c in quality.COLUMNS for c in describe.QUALITY_COLUMNS))
check("every wording of the source is a row of the rules table",
      all(rows[k][2] == "definition" for k in ("kept_share_source_measured", "kept_share_source_kept",
                                               "kept_share_source_fallback", "expected_two_copy_region")) and
      "{source}" in rows["expected_two_copy_region"][1])
code = (REPO / "bin" / "gene_cnv_describe.py").read_text() + GENE.read_text() + RUN.read_text()
check("no share, no key of a reading and no wording of the source is written in the scripts",
      not re.search(r"both_rejected|both_accepted|both_depth_alone|fallback value|taken as|measured for this sample|"
                    r"= 0\.5\b|the reads of the window as kept", code))
check("the module of the quality step says which step reads its table",
      "gene-level copy number step (GENE_CNV)" in (REPO / "modules" / "local" / "qc_xy_window.nf").read_text())

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
