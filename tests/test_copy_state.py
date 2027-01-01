#!/usr/bin/env python3
"""
test_copy_state.py

The copy state of the selected hypothesis at the rows of a table
(bin/copy_state.py), on a constructed hypothesis and constructed tables.
Nothing here is a real sample, a real region or a real coordinate.

the columns
  1. a table gains the columns of the parts it takes, under the names and in
     the order of assets/copy_state_columns.tsv, after the column named; a
     note column the table already holds is filled in place; every other
     cell, every row and every note line is as it was; note lines say which
     hypothesis was read and at what resolution; no empty cell
the state at a position
  2. no change; a loss; a gain inside a gained chromosome (both changes, the
     wider first); a region from one parent; a single X of a male, and a
     gain on it; an altered segment that the karyotype record does not name
  3. a bin that took no part in the fit, inside a segment: the state of the
     segment, and the row says so
  4. no segment of the fit: not assessed; where the chromosome has segments
     the row names the nearest one, its distance and what it holds, and the
     columns of the state stay not assessed
the state at an interval
  5. an interval that reaches two states holds both, in order of position;
     two segments of one state are one state; an interval that a segment
     covers in part says so; a label without an interval is not assessed
predicted and measured values
  6. the two allele fractions of a heterozygous variant at the purity of the
     hypothesis; not applicable where the normal cells hold one copy; not
     assessed without minor copies
  7. mean copies predicted, measured from the level of the row, and the
     difference: a change the hypothesis holds leaves none, a change it does
     not hold stays in the difference; a doubled hypothesis; a hypothesis
     without a purity
a sample without a copy number result
  8. "not assessed" in every cell of every column, one note line, no empty
     cell
refusals
  9. the selection of another sample; a record or segments of another
     hypothesis; three of the four files; a table completed before; a
     missing column; no way or two ways to find the interval; mean copies
     without the columns of the level; rows of another sample; a columns
     table that lacks a column the script fills
the table of columns
 10. every wording the script writes is a row of the table; the script
     holds no wording and names no chromosome
the step in the pipeline
 11. the module, the subworkflow, the panel key, and the pharmacogenomic
     table: completed by the step and published by it alone
 12. the table of germline candidates: facts and the predicted allele
     fractions, no sentence and no verdict
 13. the gene-level table of regions: the state by the region's interval on
     the other reference, and the mean copies predicted and measured
another choice of hypothesis
 14. a table completed for another hypothesis differs in the columns of the
     copy state and in the note line of the hypothesis, and nowhere else;
     back at the first choice the table is byte for byte the first one; the
     choice of the sample sheet reaches the selection step alone, and the
     selection reaches the comparison of the copy number section and the
     three tables
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "copy_state.py"
COLUMNS = REPO / "assets" / "copy_state_columns.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"
MB = 1_000_000

passed = failed = 0


def check(label, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print(f"FAIL: {label} {detail}")


with open(COLUMNS) as fh:
    TABLE = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")][1:]
NAME = {r[1]: r[2] for r in TABLE if r[0] == "column"}
PART = {r[1]: r[3] for r in TABLE if r[0] == "column"}
WORD = {r[1]: r[2] for r in TABLE if r[0] == "wording"}
ORDER = [r[1] for r in TABLE if r[0] == "column"]


def names(*parts):
    return [NAME[h] for h in ORDER if PART[h] in parts]


# ---------------------------------------------------------------------------
# a constructed hypothesis
# ---------------------------------------------------------------------------
SEGMENT_COLUMNS = ["hypothesis", "chrom", "start", "end", "bins", "total_copies", "minor_copies", "altered",
                   "cell_fraction_from_depth", "cell_fraction_from_depth_interval"]
# chrom, start (Mb), end (Mb), total, minor, altered, share of cells from depth, its interval
SEGMENTS = [
    ("chrA", 1, 50, 2, "1", "no", "not applicable", "not applicable"),
    ("chrA", 50, 80, 1, "0", "yes", "0.80", "0.78 to 0.82"),
    ("chrA", 80, 100, 2, "1", "no", "not applicable", "not applicable"),
    ("chrB", 1, 20, 3, "1", "yes", "0.80", "0.79 to 0.81"),
    ("chrB", 20, 30, 4, "1", "yes", "0.40", "0.38 to 0.42"),
    ("chrB", 30, 60, 3, "1", "yes", "0.80", "0.79 to 0.81"),
    ("chrC", 1, 40, 2, "0", "yes", "not assessed", "not applicable"),
    ("chrD", 1, 30, 2, "1", "no", "not applicable", "not applicable"),
    ("chrD", 35, 70, 2, "1", "no", "not applicable", "not applicable"),
    ("chrE", 1, 10, 2, "1", "no", "not applicable", "not applicable"),
    ("chrE", 10, 12, 1, "0", "yes", "0.31", "0.22 to 0.40"),
    ("chrE", 12, 40, 2, "1", "no", "not applicable", "not applicable"),
    ("chrS", 3, 50, 1, "not assessed", "no", "not applicable", "not applicable"),
    ("chrS", 50, 90, 2, "not assessed", "yes", "not assessed", "not applicable"),
]
ONE_PARENT_SHARE = "not estimable from depth: the number of copies is unchanged"
CHANGES = [
    ("chrA", 50, 80, "loss", "del(Aq:50-80 Mb)", "0.80", "0.78 to 0.82", "Aq2q3(50000001_80000000)x1[0.80]"),
    ("chrB", 1, 60, "gain", "+B", "0.80", "0.79 to 0.81", "Bp1q4(1000001_60000000)x3[0.80]"),
    ("chrB", 20, 30, "gain", "gain(Bq:20-30 Mb)", "0.40", "0.38 to 0.42", "Bq2(20000001_30000000)x4[0.40]"),
    ("chrC", 1, 40, "one parent", "cnLOH(C)", ONE_PARENT_SHARE, "not applicable", "Cp1q3(1000001_40000000)x2 hmz"),
    ("chrS", 50, 90, "gain", "gain(Sq:50-90 Mb)", "0.75", "0.74 to 0.77", "Sq2q3(50000001_90000000)x2[0.75]"),
]
LEFT_OUT = "low mappability or gap"
LISTED = "excluded: a listed region"
LENGTHS = {"chrA": 100, "chrB": 60, "chrC": 40, "chrD": 70, "chrE": 40, "chrS": 95, "chrT": 20}
BINS_OUT = {("chrA", 60): LISTED, ("chrD", 30): LEFT_OUT, ("chrD", 31): LEFT_OUT, ("chrD", 32): LEFT_OUT,
            ("chrD", 33): LEFT_OUT, ("chrD", 34): LEFT_OUT, ("chrS", 1): LEFT_OUT, ("chrS", 2): LEFT_OUT,
            ("chrS", 90): LEFT_OUT, ("chrS", 91): LEFT_OUT, ("chrS", 92): LEFT_OUT, ("chrS", 93): LEFT_OUT,
            ("chrS", 94): LEFT_OUT}

RULES = ("key\tvalue\tstatus\tbasis\tsource\tnote\n"
         "bin_size_bp\t1000000\tdefinition\tconstructed\ttest\t.\n"
         "sex_x_chromosome\tchrS\tdefinition\tconstructed\ttest\t.\n"
         "sex_y_chromosome\tchrT\tdefinition\tconstructed\ttest\t.\n")
COMPLEMENT = ("ploidy_level\tsex\tx_copies\ty_copies\tconventional_form\tstatus\tbasis\n"
              "2\tmale\t1\t1\t46,XY\tdefinition\tconstructed\n"
              "2\tfemale\t2\t0\t46,XX\tdefinition\tconstructed\n"
              "4\tmale\t2\t2\t92,XXYY\tdefinition\tconstructed\n")

tmp = Path(tempfile.mkdtemp(prefix="copy_state_"))
(tmp / "rules.tsv").write_text(RULES)
(tmp / "complement.tsv").write_text(COMPLEMENT)


def write_state(folder, sample="S1", hypothesis="2", listed="5", purity="0.80", baseline=2, x_expected=1,
                y_expected=1, segments=SEGMENTS, changes=CHANGES, record_hypothesis=None, segment_hypothesis=None,
                selected_by="the rule (default of the fit)", sex="male"):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{sample}.cn_selected.tsv").write_text(
        "# the selection\n"
        "sample\thypothesis\thypotheses_in_index\tselected_by\n"
        f"{sample}\t{hypothesis}\t{listed}\t{selected_by}\n")
    with open(folder / f"{sample}.cn_selected.segments.tsv", "w") as fh:
        fh.write("# the segments\n" + "\t".join(SEGMENT_COLUMNS) + "\n")
        for chrom, start, end, total, minor, altered, share, interval in segments:
            fh.write("\t".join(str(x) for x in (segment_hypothesis or hypothesis, chrom, start * MB, end * MB,
                                                 end - start, total, minor, altered, share, interval)) + "\n")
    record = {
        "hypothesis": int(record_hypothesis or hypothesis), "baseline_copies": baseline, "purity": purity,
        "sex": sex, "x_copies_expected": x_expected, "y_copies_expected": y_expected,
        "iscn_karyotype": "46,XY,constructed",
        "abnormalities": [{"chrom": c, "start": s * MB, "end": e * MB, "kind": kind, "label": label,
                           "cell_fraction": share, "cell_fraction_interval": interval}
                          for c, s, e, kind, label, share, interval, _item in changes],
        "iscn_terms_of_changes": [{"label": label, "sequence_based": item, "karyotype_style": "."}
                                  for _c, _s, _e, _k, label, _f, _i, item in changes],
    }
    (folder / f"{sample}.cn_selected.karyotype.json").write_text(json.dumps(record))
    with open(folder / f"{sample}.cn_bins.tsv", "w") as fh:
        fh.write("# the bins\nchrom\tstart\tend\tused\n")
        for chrom, length in LENGTHS.items():
            for i in range(length):
                used = LEFT_OUT if i == 0 else BINS_OUT.get((chrom, i), "yes")
                fh.write(f"{chrom}\t{i * MB}\t{(i + 1) * MB}\t{used}\n")
    return sorted(folder.glob(f"{sample}.cn_*"))


STATE = write_state(tmp / "state")


def run(table, out, parts, state=STATE, sample="S1", how=("--chrom-column", "chrom", "--pos-column", "pos"),
        more=(), columns=COLUMNS):
    cmd = [PYTHON, str(SCRIPT), "--sample", sample, "--table", str(table), "--out", str(out),
           "--columns", str(columns), "--rules", str(tmp / "rules.tsv"),
           "--sex-complement", str(tmp / "complement.tsv"), "--parts", parts, *how, *more]
    if state:
        cmd += ["--state-files", *[str(p) for p in state]]
    return subprocess.run(cmd, capture_output=True, text=True)


def read(path):
    with open(path) as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    notes = [ln for ln in lines if ln.startswith("#")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("#")]
    return notes, body[0], [dict(zip(body[0], r)) for r in body[1:]]


def refused(result, *words):
    return result.returncode != 0 and all(w in result.stderr for w in words)


# ---------------------------------------------------------------------------
# 1. the columns
# ---------------------------------------------------------------------------
POSITIONS = [
    ("unchanged", "chrA", 10 * MB + 5), ("loss", "chrA", 55 * MB + 5), ("left_out_bin", "chrA", 60 * MB + 5),
    ("gained_chromosome", "chrB", 5 * MB + 5), ("gain_inside", "chrB", 25 * MB + 5),
    ("one_parent", "chrC", 20 * MB + 5), ("not_named", "chrE", 11 * MB + 5),
    ("single_x", "chrS", 10 * MB + 5), ("gain_on_x", "chrS", 60 * MB + 5),
    ("before_first_segment", "chrA", 500_000), ("beyond_gain_on_x", "chrS", 90 * MB + 500_001),
    ("not_fitted", "chrT", 5 * MB), ("no_position", "chrA", "."),
]
table = tmp / "positions.tsv"
with open(table, "w") as fh:
    fh.write("# a note of the table\n# a second note\n")
    fh.write("sample\tname\tchrom\tpos\tcopy_number_note\tlast\n")
    for name, chrom, pos in POSITIONS:
        fh.write(f"S1\t{name}\t{chrom}\t{pos}\tnot built yet\tkept {name}\n")
out = tmp / "positions.out.tsv"
r = run(table, out, "note,state,allele_fractions", more=("--insert-after", "copy_number_note"))
check("the step runs on a table of positions", r.returncode == 0, r.stderr[-300:])
notes, header, rows = read(out)
by = {row["name"]: row for row in rows}
new = [n for n in names("state", "allele_fractions")]
check("the new columns stand after the column named, in the order of the columns table",
      header == ["sample", "name", "chrom", "pos", "copy_number_note"] + new + ["last"], str(header))
check("the two predicted columns stand beside the hypothesis and are named as predicted under the selected hypothesis",
      header.index(NAME["het_fraction_lower"]) == header.index(NAME["hypothesis"]) + 1 and
      header.index(NAME["het_fraction_higher"]) == header.index(NAME["hypothesis"]) + 2 and
      all(NAME[h].startswith("predicted_under_selected_hypothesis_") for h in ("het_fraction_lower",
                                                                               "het_fraction_higher")))
check("the note column the table held is filled in place",
      header.count("copy_number_note") == 1 and all(row["copy_number_note"] != "not built yet" for row in rows))
out_default = tmp / "positions.default.tsv"
r_default = run(table, out_default, "note,state,allele_fractions")
check("with no column named, the new columns stand after the note column that was filled in place",
      r_default.returncode == 0 and out_default.read_text() == out.read_text(), r_default.stderr[-200:])
check("every row and every other cell is as it was",
      [(row["sample"], row["name"], row["chrom"], row["pos"], row["last"]) for row in rows] ==
      [("S1", name, chrom, str(pos), f"kept {name}") for name, chrom, pos in POSITIONS])
check("the note lines of the table are kept, before those of the step",
      notes[:2] == ["# a note of the table", "# a second note"] and len(notes) == 6, str(notes))
check("a note line names the step and the columns table with its checksum",
      re.fullmatch(r"# copy_state\.py \d+\.\d+\.\d+; columns table copy_state_columns\.tsv, MD5 [0-9a-f]{8}", notes[2])
      is not None, notes[2])
check("a note line says which hypothesis was read, who selected it, and that the reader can name another",
      "hypothesis 2 of 5" in notes[3] and "selected by the rule (default of the fit)" in notes[3] and
      "purity 0.80" in notes[3] and "sample sheet" in notes[3], notes[3])
check("a note line says how the interval was found and at what resolution",
      "columns chrom and pos" in notes[4] and "bins of 1 Mb" in notes[4] and
      f"copy_number_note to {NAME['resolution']}" in notes[4], notes[4])
check("a note line says that predicted columns are computed and no verdict",
      "computed, not measured" in notes[5] and "no verdict" in notes[5], notes[5])
check("no cell is empty", subprocess.run([PYTHON, str(CELLS), "--table", str(out)], capture_output=True).returncode == 0
      and all(v != "" for row in rows for v in row.values()))
check("hypothesis, who selected it and the resolution stand on every row",
      all(row[NAME["hypothesis"]] == "2 of 5" and row[NAME["selected_by"]] == "the rule (default of the fit)" and
          row[NAME["resolution"]].startswith("bins of 1 Mb") for row in rows))


def state_of(row):
    return tuple(row[NAME[h]] for h in ("total_copies", "minor_copies", "copies_expected", "change",
                                        "change_sequence_based", "cell_fraction", "cell_fraction_interval"))


def het(row):
    return row[NAME["het_fraction_lower"]], row[NAME["het_fraction_higher"]]


def leukaemia(row):
    return row[NAME["leukaemia_fraction_one_copy"]], row[NAME["leukaemia_fraction_major_copies"]]


# ---------------------------------------------------------------------------
# 2. the state at a position
# ---------------------------------------------------------------------------
NONE = WORD["not_applicable_no_change"]
check("no change: the copies, and the cells of a change say that there is none",
      state_of(by["unchanged"]) == ("2", "1", "2", WORD["no_change"], NONE, NONE, NONE), str(state_of(by["unchanged"])))
check("no change: the sentence", by["unchanged"]["copy_number_note"] ==
      "no change at the interval: total copies 2 where 2 are expected; hypothesis 2 of 5, selected by the rule "
      "(default of the fit); read in bins of 1 Mb", by["unchanged"]["copy_number_note"])
check("no change: the reading names the segment and the bins at the interval",
      by["unchanged"][NAME["reading"]] ==
      "one state over the interval: segment chrA:1000001-50000000 of 49 bins; 1 of 1 bin(s) at the interval took "
      "part in the fit", by["unchanged"][NAME["reading"]])
check("a loss: copies, label, sequence-based item and share of cells with its interval, from the karyotype record",
      state_of(by["loss"]) == ("1", "0", "2", "del(Aq:50-80 Mb)", "Aq2q3(50000001_80000000)x1[0.80]", "0.80",
                               "0.78 to 0.82"), str(state_of(by["loss"])))
check("a loss: the sentence names the kind, the change and the share of cells",
      by["loss"]["copy_number_note"] ==
      "loss: del(Aq:50-80 Mb), total copies 1 where 2 are expected, in 0.80 of cells (interval: 0.78 to 0.82); "
      "hypothesis 2 of 5, selected by the rule (default of the fit); read in bins of 1 Mb",
      by["loss"]["copy_number_note"])
check("a gained chromosome: the change of the whole chromosome",
      state_of(by["gained_chromosome"]) == ("3", "1", "2", "+B", "Bp1q4(1000001_60000000)x3[0.80]", "0.80",
                                            "0.79 to 0.81"), str(state_of(by["gained_chromosome"])))
check("a gain inside a gained chromosome: both changes, the wider first, each with its own share",
      state_of(by["gain_inside"]) == ("4", "1", "2", "+B ; gain(Bq:20-30 Mb)",
                                      "Bp1q4(1000001_60000000)x3[0.80] ; Bq2(20000001_30000000)x4[0.40]",
                                      "0.80 ; 0.40", "0.79 to 0.81 ; 0.38 to 0.42"), str(state_of(by["gain_inside"])))
check("a region from one parent: copies unchanged, minor copies none, the share as the record words it",
      state_of(by["one_parent"]) == ("2", "0", "2", "cnLOH(C)", "Cp1q3(1000001_40000000)x2 hmz", ONE_PARENT_SHARE,
                                     "not applicable") and by["one_parent"]["copy_number_note"].startswith(
          "one parent: cnLOH(C), total copies 2 where 2 are expected"), str(state_of(by["one_parent"])))
check("the single X of a male: one copy where one is expected, minor copies as the fit words them",
      state_of(by["single_x"]) == ("1", "not assessed", "1", WORD["no_change"], NONE, NONE, NONE),
      str(state_of(by["single_x"])))
check("a gain on that X: counted against one copy, with the share of cells of the record",
      state_of(by["gain_on_x"]) == ("2", "not assessed", "1", "gain(Sq:50-90 Mb)",
                                    "Sq2q3(50000001_90000000)x2[0.75]", "0.75", "0.74 to 0.77") and
      "gain: gain(Sq:50-90 Mb), total copies 2 where 1 are expected, in 0.75 of cells" in
      by["gain_on_x"]["copy_number_note"], str(state_of(by["gain_on_x"])))
check("an altered segment the record does not name: said so, with the share of cells of the segment",
      state_of(by["not_named"]) == ("1", "0", "2", WORD["change_not_named"], WORD["no_sequence_based_item"], "0.31",
                                    "0.22 to 0.40") and
      by["not_named"]["copy_number_note"].startswith(f"{WORD['kind_not_named']}: {WORD['change_not_named']}"),
      str(state_of(by["not_named"])))

# ---------------------------------------------------------------------------
# 3. a bin that took no part in the fit
# ---------------------------------------------------------------------------
check("a bin left out of the fit, inside a segment: the state of the segment",
      state_of(by["left_out_bin"]) == state_of(by["loss"]))
check("the reading says that no bin at the interval took part, with the words of the bin table",
      by["left_out_bin"][NAME["reading"]] ==
      f"state of the segment around the interval (chrA:50000001-80000000, 30 bins); no bin at the interval took part "
      f"in the fit ({LISTED})", by["left_out_bin"][NAME["reading"]])
check("the sentence says so too",
      by["left_out_bin"]["copy_number_note"] == by["loss"]["copy_number_note"] +
      "; no bin at the interval took part in the fit, the state is that of the segment around it")

# ---------------------------------------------------------------------------
# 4. no segment of the fit
# ---------------------------------------------------------------------------
MISSING = WORD["not_assessed_no_segment"]
check("a chromosome that is not fitted: not assessed in every column of the state and of the predicted values",
      state_of(by["not_fitted"]) == (MISSING,) * 7 and het(by["not_fitted"]) == (MISSING, MISSING) and
      by["not_fitted"]["copy_number_note"] == MISSING and by["not_fitted"][NAME["reading"]] == MISSING)
check("before the first segment of a chromosome: the columns of the state stay not assessed",
      state_of(by["before_first_segment"]) == (MISSING,) * 7 and het(by["before_first_segment"]) == (MISSING, MISSING))
check("the reading and the sentence name the nearest segment, its distance and that it holds no change",
      by["before_first_segment"][NAME["reading"]] == by["before_first_segment"]["copy_number_note"] ==
      f"{MISSING} ({LEFT_OUT}); the nearest segment of the fit (chrA:1000001-50000000) lies 500000 bp away and "
      "holds no change: total copies 2 where 2 are expected", by["before_first_segment"][NAME["reading"]])
check("beyond a gained segment: the nearest segment is named with its gain and share of cells, as a neighbour",
      state_of(by["beyond_gain_on_x"]) == (MISSING,) * 7 and by["beyond_gain_on_x"]["copy_number_note"] ==
      f"{MISSING} ({LEFT_OUT}); the nearest segment of the fit (chrS:50000001-90000000) lies 500000 bp away and "
      "holds gain: gain(Sq:50-90 Mb), total copies 2 where 1 are expected, in 0.75 of cells (interval: 0.74 to 0.77)",
      by["beyond_gain_on_x"]["copy_number_note"])
check("a row without a position: not assessed, no interval; the hypothesis stays named",
      state_of(by["no_position"]) == (WORD["not_assessed_no_interval"],) * 7 and
      by["no_position"]["copy_number_note"] == WORD["not_assessed_no_interval"] and
      by["no_position"][NAME["hypothesis"]] == "2 of 5")

# ---------------------------------------------------------------------------
# 5. the state at an interval
# ---------------------------------------------------------------------------
bed = tmp / "regions.bed"
bed.write_text(
    f"chrA\t{49 * MB + MB // 2}\t{50 * MB + MB // 2}\tacross_two_states\n"
    f"chrD\t{29 * MB + MB // 2}\t{35 * MB + MB // 2}\tacross_a_gap\n"
    f"chrA\t{52 * MB}\t{53 * MB}\tinside_loss\n"
    f"chrA\t{20 * MB}\t{21 * MB}\tinside_unchanged\n"
    f"chrS\t{20 * MB}\t{21 * MB}\ton_single_x\n"
    f"chrS\t{60 * MB}\t{61 * MB}\tin_gain_on_x\n"
    f"chrB\t{19 * MB}\t{21 * MB}\tinto_inner_gain\n"
    f"chrA\t{10 * MB}\t{11 * MB}\ton_two_chromosomes\n"
    f"chrB\t{10 * MB}\t{11 * MB}\ton_two_chromosomes\n"
    f"chrA\t{30 * MB}\t{31 * MB}\ttwo_lines\n"
    f"chrA\t{33 * MB}\t{34 * MB}\ttwo_lines\n")
LEVELS = [  # region, level of the row (log2), copies expected of the row
    ("across_two_states", "-0.322", "2"), ("across_a_gap", "0.000", "2"), ("inside_loss", "-0.737", "2"),
    ("inside_unchanged", "-1.000", "2"), ("on_single_x", "0.000", "1"), ("in_gain_on_x", "0.848", "1"),
    ("into_inner_gain", "0.000", "2"), ("on_two_chromosomes", "0.000", "2"), ("two_lines", "0.000", "2"),
    ("no_such_label", "0.000", "2"), ("inside_loss_no_level", "not determined", "2"),
]
regions = tmp / "regions.tsv"
with open(regions, "w") as fh:
    fh.write("# regions\nsample\tregion\tlevel\texpected\n")
    for name, level, expected in LEVELS:
        fh.write(f"S1\t{name}\t{level}\t{expected}\n")
with open(bed, "a") as fh:
    fh.write(f"chrA\t{52 * MB}\t{53 * MB}\tinside_loss_no_level\n")
MEASURED = ("--measured-log2-column", "level", "--measured-expected-column", "expected")
BY_LABEL = ("--label-column", "region", "--intervals", str(bed))
out = tmp / "regions.out.tsv"
r = run(regions, out, "state,mean_copies", how=BY_LABEL, more=MEASURED)
check("the step runs on a table of labelled regions", r.returncode == 0, r.stderr[-300:])
notes, header, rows = read(out)
reg = {row["region"]: row for row in rows}
check("without a column named, the new columns stand at the end",
      header == ["sample", "region", "level", "expected"] + names("state", "mean_copies"), str(header))
check("the note says where the intervals come from and how the measured value was formed",
      any("the interval of region in regions.bed" in n for n in notes) and
      any(n.startswith(f"# {NAME['mean_measured']}: 2 to the power of level, times expected") and "(2.00)" in n
          for n in notes), str(notes[-2:]))
two = reg["across_two_states"]
check("an interval across two states holds both, in order of position",
      state_of(two) == ("2 | 1", "1 | 0", "2", f"{WORD['no_change']} | del(Aq:50-80 Mb)",
                        f"{NONE} | Aq2q3(50000001_80000000)x1[0.80]", f"{NONE} | 0.80", f"{NONE} | 0.78 to 0.82"),
      str(state_of(two)))
check("its reading names each state with the part of the interval it covers",
      two[NAME["reading"]] == "the interval spans 2 states, in order of position: chrA:49500001-50000000 total "
      "copies 2, minor copies 1; chrA:50000001-50500000 total copies 1, minor copies 0", two[NAME["reading"]])
gap = reg["across_a_gap"]
check("two segments of one state are one state; a part outside the segments is said",
      state_of(gap) == ("2", "1", "2", WORD["no_change"], NONE, NONE, NONE) and
      gap[NAME["reading"]] == "one state over the interval: segment chrD:1000001-70000000 of 64 bins; 2 of 7 bin(s) "
      "at the interval took part in the fit; part of the interval lies outside the segments of the fit",
      gap[NAME["reading"]])
check("an interval that reaches into a second change holds both states",
      reg["into_inner_gain"][NAME["total_copies"]] == "3 | 4" and
      reg["into_inner_gain"][NAME["change"]] == "+B | +B ; gain(Bq:20-30 Mb)", reg["into_inner_gain"][NAME["change"]])
NO_INTERVAL = WORD["not_assessed_no_interval"]
check("a label the interval file does not hold, and a label on two chromosomes: not assessed, no interval",
      all(state_of(reg[n]) == (NO_INTERVAL,) * 7 and reg[n][NAME["mean_measured"]] == NO_INTERVAL and
          reg[n][NAME["reading"]] == NO_INTERVAL and reg[n][NAME["hypothesis"]] == "2 of 5"
          for n in ("no_such_label", "on_two_chromosomes")))
check("a label on two lines of one chromosome takes their span",
      "4 of 4 bin(s)" in reg["two_lines"][NAME["reading"]], reg["two_lines"][NAME["reading"]])

# ---------------------------------------------------------------------------
# 6. predicted allele fractions (purity 0.80)
# ---------------------------------------------------------------------------
check("no change: 0.500 and 0.500", het(by["unchanged"]) == ("0.500", "0.500"))
check("a loss of one copy in 0.80 of cells: 0.167 and 0.833", het(by["loss"]) == ("0.167", "0.833"), str(het(by["loss"])))
check("three copies, one of them the minor: 0.357 and 0.643",
      het(by["gained_chromosome"]) == ("0.357", "0.643"), str(het(by["gained_chromosome"])))
check("four copies, one of them the minor: 0.278 and 0.722",
      het(by["gain_inside"]) == ("0.278", "0.722"), str(het(by["gain_inside"])))
check("two copies of one parent: 0.100 and 0.900", het(by["one_parent"]) == ("0.100", "0.900"),
      str(het(by["one_parent"])))
ONE = WORD["het_not_applicable"].format(normal=1)
check("the single X of a male: not applicable, the normal cells hold one copy",
      het(by["single_x"]) == (ONE, ONE) and het(by["gain_on_x"]) == (ONE, ONE), str(het(by["single_x"])))

# A variant that every leukaemia cell carries and no normal cell, at a purity of 0.80.
out_l = tmp / "leukaemia.out.tsv"
r_l = run(table, out_l, "state,allele_fractions,leukaemia_fractions", more=("--insert-after", "copy_number_note"))
check("the step runs with the fractions of a variant of the leukaemia", r_l.returncode == 0, r_l.stderr[-300:])
notes_l, header_l, rows_l = read(out_l)
leu = {row["name"]: row for row in rows_l}
at_l = header_l.index(NAME["het_fraction_higher"])
check("the two columns stand beside the fractions of a heterozygous variant of the normal cells, named as "
      "predicted under the selected hypothesis, and the note line on computed values stands above the table",
      header_l[at_l + 1:at_l + 3] == [NAME["leukaemia_fraction_one_copy"], NAME["leukaemia_fraction_major_copies"]] and
      all(n.startswith("predicted_under_selected_hypothesis_leukaemia_variant_fraction_") for n in
          header_l[at_l + 1:at_l + 3]) and any("computed, not measured" in n for n in notes_l), str(header_l))
check("the columns that were there do not change with them",
      all(leu[name][c] == by[name][c] for name in by for c in names("state", "allele_fractions")))
check("two copies, one of each parent: half the purity, on one copy and on every copy of the major allele",
      leukaemia(leu["unchanged"]) == ("0.400", "0.400"), str(leukaemia(leu["unchanged"])))
check("one copy left: 0.8 of the 1.2 copies", leukaemia(leu["loss"]) == ("0.667", "0.667"), str(leukaemia(leu["loss"])))
check("three copies, two of one parent: 0.8 and 1.6 of the 2.8 copies",
      leukaemia(leu["gained_chromosome"]) == ("0.286", "0.571"), str(leukaemia(leu["gained_chromosome"])))
check("two copies of one parent: 0.8 and 1.6 of the 2.0 copies", leukaemia(leu["one_parent"]) == ("0.400", "0.800"),
      str(leukaemia(leu["one_parent"])))
check("the single X of a male: a variant of the leukaemia lies on it, 0.8 of the one copy; where the fit gives no "
      "minor copies the second value is not assessed",
      leukaemia(leu["single_x"]) == ("0.800", WORD["not_assessed_minor"]) and
      leukaemia(leu["gain_on_x"]) == ("0.444", WORD["not_assessed_minor"]),
      f"{leukaemia(leu['single_x'])} {leukaemia(leu['gain_on_x'])}")
gone = write_state(tmp / "gone", segments=[("chrA", 1, 100, 0, "0", "yes", "0.80", "0.78 to 0.82")], changes=[])
out_g = tmp / "gone.out.tsv"
run(table, out_g, "leukaemia_fractions", state=gone)
_n, _h, rows_g = read(out_g)
none_left = next(row for row in rows_g if row["name"] == "unchanged")
check("no copy left: not applicable, and why", leukaemia(none_left) == (WORD["leukaemia_not_applicable"],) * 2,
      str(leukaemia(none_left)))
female = write_state(tmp / "female", sex="female", x_expected=2,
                     segments=[("chrS", 3, 90, 2, "not assessed", "no", "not applicable", "not applicable")],
                     changes=[])
out_f = tmp / "female.out.tsv"
run(table, out_f, "state,allele_fractions", state=female)
_n, _h, rows_f = read(out_f)
fem = {row["name"]: row for row in rows_f}
check("two X without minor copies from the fit: not assessed, and why",
      het(fem["single_x"]) == (WORD["not_assessed_minor"],) * 2, str(het(fem["single_x"])))
check("a table without the note column, and without the part, gains no note column",
      "copy_number_note" in _h and _h.count("copy_number_note") == 1 and
      fem["single_x"]["copy_number_note"] == "not built yet")

# ---------------------------------------------------------------------------
# 7. mean copies predicted, measured, difference
# ---------------------------------------------------------------------------
def means(row):
    return row[NAME["mean_predicted"]], row[NAME["mean_measured"]], row[NAME["mean_difference"]]


check("a loss the hypothesis holds: it is in the predicted value and leaves no difference",
      means(reg["inside_loss"]) == ("1.20", "1.20", "0.00"), str(means(reg["inside_loss"])))
check("a loss the hypothesis does not hold stays in the difference",
      means(reg["inside_unchanged"]) == ("2.00", "1.00", "-1.00"), str(means(reg["inside_unchanged"])))
check("the single X of a male: one copy predicted and measured",
      means(reg["on_single_x"]) == ("1.00", "1.00", "0.00"), str(means(reg["on_single_x"])))
check("a gain on it in 0.80 of cells: 1.80 predicted and measured",
      means(reg["in_gain_on_x"]) == ("1.80", "1.80", "0.00"), str(means(reg["in_gain_on_x"])))
check("an interval across two states: the mean over its parts",
      means(reg["across_two_states"]) == ("1.60", "1.60", "0.00"), str(means(reg["across_two_states"])))
check("a row without a level: measured not assessed, with the cells; no difference",
      means(reg["inside_loss_no_level"]) == ("1.20", WORD["not_assessed_no_level"].format(cells="not determined; 2"),
                                             WORD["not_assessed_no_difference"]),
      str(means(reg["inside_loss_no_level"])))

doubled = write_state(tmp / "doubled", hypothesis="3", purity="0.60", baseline=4, x_expected=2, y_expected=2,
                      segments=[("chrA", 1, 100, 4, "2", "no", "not applicable", "not applicable"),
                                ("chrS", 3, 90, 2, "not assessed", "no", "not applicable", "not applicable")],
                      changes=[], selected_by="the reader (sample sheet)")
out_d = tmp / "doubled.out.tsv"
r = run(regions, out_d, "state,mean_copies", state=doubled, how=BY_LABEL, more=MEASURED)
notes_d, _h, rows_d = read(out_d)
dbl = {row["region"]: row for row in rows_d}
check("a doubled hypothesis at purity 0.60: an autosome with no change holds 3.20 mean copies, predicted and measured",
      r.returncode == 0 and means(dbl["across_a_gap"])[:1] == (MISSING,) and
      means(dbl["two_lines"]) == ("3.20", "3.20", "0.00") and any("(3.20)" in n for n in notes_d),
      str(means(dbl["two_lines"])))
check("its X in a male: two copies in the cells of the hypothesis, one in the normal cells, 1.60",
      means(dbl["on_single_x"]) == ("1.60", "1.60", "0.00") and dbl["on_single_x"][NAME["copies_expected"]] == "2",
      str(means(dbl["on_single_x"])))
check("the reader's choice is named on every row and in the note",
      all(row[NAME["selected_by"]] == "the reader (sample sheet)" and row[NAME["hypothesis"]] == "3 of 5"
          for row in rows_d) and any("selected by the reader (sample sheet)" in n for n in notes_d))

NO_PURITY = "not estimable from copy number"
flat = write_state(tmp / "flat", purity=NO_PURITY)
out_n = tmp / "flat.out.tsv"
run(regions, out_n, "state,mean_copies", state=flat, how=BY_LABEL, more=MEASURED)
_n, _h, rows_n = read(out_n)
nop = {row["region"]: row for row in rows_n}
check("no purity: where the copies are those of a normal cell the mean needs none",
      means(nop["two_lines"]) == ("2.00", "2.00", "0.00"), str(means(nop["two_lines"])))
check("no purity: inside a change the predicted mean is not assessed, and so is the difference",
      means(nop["inside_loss"]) == (WORD["not_assessed_no_purity"], "1.20", WORD["not_assessed_no_difference"]),
      str(means(nop["inside_loss"])))
out_n2 = tmp / "flat.positions.tsv"
run(table, out_n2, "state,allele_fractions,leukaemia_fractions", state=flat)
_n, _h, rows_n2 = read(out_n2)
nop2 = {row["name"]: row for row in rows_n2}
check("no purity: allele fractions of a balanced state need none; those of a loss are not assessed",
      het(nop2["unchanged"]) == ("0.500", "0.500") and het(nop2["loss"]) == (WORD["not_assessed_no_purity"],) * 2,
      str(het(nop2["loss"])))
check("no purity: the fractions of a variant of the leukaemia are not assessed, balanced state or not",
      leukaemia(nop2["unchanged"]) == (WORD["not_assessed_no_purity"],) * 2 == leukaemia(nop2["loss"]),
      str(leukaemia(nop2["unchanged"])))
doubled_flat = write_state(tmp / "doubled_flat", purity=NO_PURITY, baseline=4, x_expected=2, y_expected=2,
                           segments=[("chrA", 1, 100, 4, "2", "no", "not applicable", "not applicable")], changes=[])
out_df = tmp / "doubled_flat.out.tsv"
run(regions, out_df, "state,mean_copies", state=doubled_flat, how=BY_LABEL, more=MEASURED)
notes_df, _h, rows_df = read(out_df)
dfl = {row["region"]: row for row in rows_df}
check("a doubled hypothesis without a purity: neither mean is assessed, and the note says so",
      means(dfl["two_lines"]) == (WORD["not_assessed_no_purity"], WORD["not_assessed_no_purity"],
                                  WORD["not_assessed_no_difference"]) and
      any(WORD["not_assessed_no_purity"] in n for n in notes_df), str(means(dfl["two_lines"])))

# ---------------------------------------------------------------------------
# 8. a sample without a copy number result
# ---------------------------------------------------------------------------
out_0 = tmp / "none.out.tsv"
r = run(table, out_0, "note,state,allele_fractions", state=None, more=("--insert-after", "copy_number_note"))
notes_0, header_0, rows_0 = read(out_0)
NO_RESULT = WORD["not_assessed_no_result"]
check("no copy number result: the step runs and the table has the same columns",
      r.returncode == 0 and header_0 == header_0[:5] + new + ["last"] and len(rows_0) == len(POSITIONS), r.stderr[-200:])
check("every cell of every column of the step reads not assessed, the note column too",
      all(row[c] == NO_RESULT for row in rows_0 for c in ["copy_number_note"] + new))
check("one note line says so; every other cell is as it was; no empty cell",
      notes_0[-1] == "# copy state: not assessed, the copy number section wrote no selected hypothesis for this sample"
      and len(notes_0) == 4 and all(row["last"].startswith("kept ") for row in rows_0) and
      subprocess.run([PYTHON, str(CELLS), "--table", str(out_0)], capture_output=True).returncode == 0)
out_0m = tmp / "none.regions.tsv"
r = run(regions, out_0m, "state,mean_copies", state=None, how=BY_LABEL, more=MEASURED)
_n, _h, rows_0m = read(out_0m)
check("the same for the columns of the mean copies",
      r.returncode == 0 and all(row[c] == NO_RESULT for row in rows_0m for c in names("state", "mean_copies")))
empty = tmp / "empty.tsv"
empty.write_text("# a note\nsample\tchrom\tpos\n")
out_e = tmp / "empty.out.tsv"
r = run(empty, out_e, "state")
notes_e, header_e, rows_e = read(out_e)
check("a table without rows keeps its notes and gains the columns",
      r.returncode == 0 and rows_e == [] and header_e == ["sample", "chrom", "pos"] + names("state") and
      notes_e[0] == "# a note")

# ---------------------------------------------------------------------------
# 9. refusals
# ---------------------------------------------------------------------------
junk = tmp / "junk.tsv"
check("the selection of another sample is refused",
      refused(run(table, junk, "state", state=write_state(tmp / "other", sample="S2"), sample="S1"), "S2") or
      refused(run(table, junk, "state", state=write_state(tmp / "other", sample="S2"), sample="S1"), "one file"))
check("the selection of another sample under this sample's file names is refused",
      refused(run(table, junk, "state", state=STATE, sample="S9"), "S9"))
check("a karyotype record of another hypothesis is refused",
      refused(run(table, junk, "state", state=write_state(tmp / "rec", record_hypothesis="4")), "hypothesis 4"))
check("segments of another hypothesis are refused",
      refused(run(table, junk, "state", state=write_state(tmp / "seg", segment_hypothesis="4")), "hypothesis 4"))
check("three of the four files are refused",
      refused(run(table, junk, "state", state=[p for p in STATE if not str(p).endswith(".cn_bins.tsv")]),
              ".cn_bins.tsv"))
check("a table that was completed before is refused",
      refused(run(tmp / "positions.out.tsv", junk, "state"), "already"))
check("a table without the column of the position is refused",
      refused(run(table, junk, "state", how=("--chrom-column", "chrom", "--pos-column", "nowhere")), "nowhere"))
check("no way to find the interval is refused", refused(run(table, junk, "state", how=()), "either"))
check("two ways to find the interval are refused",
      refused(run(table, junk, "state", how=("--chrom-column", "chrom", "--pos-column", "pos") + BY_LABEL), "either"))
check("mean copies without the columns of the level are refused",
      refused(run(regions, junk, "state,mean_copies", how=BY_LABEL), "mean_copies"))
check("the columns of the level without the part are refused",
      refused(run(regions, junk, "state", how=BY_LABEL, more=MEASURED), "mean_copies"))
link = tmp / "staged" / "positions.tsv"
link.parent.mkdir()
link.symlink_to(table)
before_bytes = table.read_bytes()
check("an output that is a link to the table is refused, and the table is left as it is",
      refused(run(table, link, "state"), "the table itself") and table.read_bytes() == before_bytes and
      refused(run(link, table, "state"), "the table itself") and table.read_bytes() == before_bytes)
check("a part the script does not know is refused", refused(run(table, junk, "state,verdict"), "verdict"))
mixed = tmp / "mixed.tsv"
mixed.write_text("sample\tchrom\tpos\nS1\tchrA\t5\nS7\tchrA\t6\n")
check("rows of another sample are refused", refused(run(mixed, junk, "state"), "S7"))
ragged = tmp / "ragged.tsv"
ragged.write_text("sample\tchrom\tpos\nS1\tchrA\n")
check("a row with fewer cells than the header is refused", refused(run(ragged, junk, "state"), "cells"))
short = tmp / "short_columns.tsv"
short.write_text("".join(ln for ln in open(COLUMNS) if not ln.startswith("column\tresolution\t")))
check("a columns table that lacks a column the script fills is refused",
      refused(run(table, junk, "state", columns=short), "resolution"))
twice = tmp / "twice_columns.tsv"
twice.write_text(open(COLUMNS).read() + "wording\tno_change\tnone\t.\ttwice\n")
check("a columns table with a wording listed twice is refused",
      refused(run(table, junk, "state", columns=twice), "no_change"))

# ---------------------------------------------------------------------------
# 10. the table of columns
# ---------------------------------------------------------------------------
script = SCRIPT.read_text()
code = script.split('"""', 2)[2]
asked = set(re.findall(r'cols\.w\(\s*"([a-z_]+)"', code)) | set(re.findall(r'cols\.joined\("([a-z_]+)"', code))
check("every wording the script asks for is a row of the table, and every row is asked for",
      asked == set(WORD), f"{sorted(asked ^ set(WORD))}")
noted = set(re.findall(r'cols\.note\(\s*"([a-z_]+)"', code))
check("every note line the script writes is a row of the table, and every row is written",
      noted == {r[1] for r in TABLE if r[0] == "note"})
check("the handles the script fills are the columns of the table, each in one part",
      sorted(NAME) == sorted(re.findall(r'"([a-z_]+)"', re.search(r"HANDLES = \((.*?)\)", code, re.S).group(1))) and
      set(PART.values()) == {"note", "state", "allele_fractions", "leukaemia_fractions", "mean_copies"})
check("the script holds no wording of a cell", not re.search(r"not assessed|not applicable|no change|took part", code))
check("the script names no chromosome", not re.search(r"chr[0-9XYM]|\"X\"|\"Y\"", code))
check("no column is a verdict", not any(re.search(r"verdict|interpret|classif|germline_or|somatic", n)
                                        for n in NAME.values()))
check("every row of the table has a description",
      all(len(r) == 5 and r[4].strip() for r in TABLE))

# ---------------------------------------------------------------------------
# 11. the step in the pipeline
# ---------------------------------------------------------------------------
module = (REPO / "modules" / "local" / "copy_state.nf").read_text()
sub = (REPO / "subworkflows" / "local" / "copy_state.nf").read_text()
top = (REPO / "workflows" / "al_awgs.nf").read_text()
config = (REPO / "conf" / "modules.config").read_text()
panels = (REPO / "conf" / "panels.config").read_text()


def block(name):
    """The withName block of a process in conf/modules.config."""
    m = re.search(r"withName: '?%s'? \{(.*?)\n    \}" % re.escape(name), config, re.S)
    return m.group(1) if m else ""


check("the module runs the script on the table and tests the cells of its output",
      "copy_state.py \\\\" in module and "check_table_cells.py --table ${out}" in module and
      "path(\"${table.toString().tokenize('/').last()}\"), emit: table" in module)
check("the output is a new file under the name of the table, without the folder the table was staged into",
      "stageAs: 'table/*'" in module and "def out           = table.toString().tokenize('/').last()" in module
      and "--out            ${out}" in module and "table.name" not in module)
check("a sample without a copy number result hands no file, and the module passes none",
      "def state_arg     = state ? \"--state-files ${state}\" : ''" in module)
check("the module has a stub that writes a new file too",
      re.search(r"stub:\s+\"\"\"\s+touch \$\{table\.toString\(\)\.tokenize\('/'\)\.last\(\)\}", module)
      is not None)
check("the module names the script it imports", "#   copy_number_tables.py" in module)
check("parts and columns of the interval come from the configuration, not from the module",
      "task.ext.args" in module and "--parts" not in module and "--label-column" not in module)
check("the subworkflow completes a table only for a panel that names the table of columns",
      "params.panels[meta.panel]?.copy_state_columns" in sub and
      "file(params.panels[meta.panel].copy_state_columns, checkIfExists: true)" in sub)
check("a table is completed with or without a copy number result",
      ".join(state, by: 0, remainder: true)" in sub and ".filter { row -> row[1] != null }" in sub)
check("the four files of the result are the selection, its segments, its karyotype record and the bins",
      "tuple(meta.id, [record, segments, karyotype, bin_table])" in sub)
check("the top workflow hands the tables and the copy number result, or empty channels",
      "COPY_STATE_TABLES(" in top and "copy_state_ran ? COPY_NUMBER.out.selected " in top and
      "copy_state_ran ? COPY_NUMBER.out.bins " in top)
check("the panel of new runs names the table of columns, with its checksum",
      'copy_state_columns = "${projectDir}/assets/copy_state_columns.tsv"' in panels and
      re.search(r"copy_state_columns : '([0-9a-f]{8})'", panels) is not None and
      re.search(r"copy_state_columns : '([0-9a-f]{8})'", panels).group(1) ==
      __import__("hashlib").md5(COLUMNS.read_bytes()).hexdigest()[:8])
check("no legacy panel names it", panel_blocks.named_by_present("copy_state_columns"))

# the pharmacogenomic table
check("the pharmacogenomic table: one process of its own name",
      "include { COPY_STATE as COPY_STATE_PHARMACOGENOMICS }" in sub and
      "COPY_STATE_PHARMACOGENOMICS(with_state.call(pgx_table, 'pgx_genes_hg38'), rules, complement)" in sub and
      "pgx_ran        ? PGX.out.table " in top)
pgx = block("COPY_STATE_PHARMACOGENOMICS")
check("it takes the sentence and the state, by the entry of the row",
      "ext.args   = '--parts note,state --label-column entry'" in pgx)
check("it publishes the table where it always was",
      'path: { "${params.outdir}/hg38/calls/pharmacogenomics/${meta.id}" }' in pgx and
      "pattern: '*.pharmacogenomics.tsv'" in pgx)
check("the step that wrote the table no longer publishes it for such a panel, and still does for any other",
      re.search(r"saveAs: \{ fn -> \(fn\.endsWith\('\.pharmacogenomics\.tsv'\)\s+&& "
                r"\(params\.panels\[meta\.panel\]\?\.copy_state_columns\s+"
                r"\|\| params\.panels\[meta\.panel\]\?\.pgx_depth_facts_columns\)\) \? null : fn \}",
                block("PHARMACOGENOMICS")) is not None)
with open(REPO / "assets" / "pgx_rules.tsv") as fh:
    pgx_rules = dict(ln.rstrip("\n").split("\t", 1) for ln in fh if not ln.startswith("#") and "\t" in ln)
check("the text of a table that was not completed says so",
      pgx_rules["copy_number_note"].startswith("not assessed: this table was not completed"))
check("the note column of the columns table is the column the table step writes",
      NAME["note"] == "copy_number_note" and '"copy_number_note"' in (REPO / "bin" / "pgx_table.py").read_text())

# ---------------------------------------------------------------------------
# 12. the table of germline candidates
# ---------------------------------------------------------------------------
hg38 = (REPO / "subworkflows" / "local" / "hg38_track.nf").read_text()
check("the hg38 subworkflow hands on the table of germline candidates, or nothing where it is not written",
      "ch_germline_candidates = Channel.empty()" in hg38 and
      "ch_germline_candidates = GERMLINE_CANDIDATES.out.table" in hg38 and
      "germline_candidates  = ch_germline_candidates" in hg38)
check("the table of germline candidates: one process of its own name, read by position",
      "include { COPY_STATE as COPY_STATE_GERMLINE_CANDIDATES }" in sub and
      "COPY_STATE_GERMLINE_CANDIDATES(with_state.call(germline_table, null), rules, complement)" in sub and
      "params.skip_hg38_track ? Channel.empty() : HG38_TRACK.out.germline_candidates" in top)
germ = block("COPY_STATE_GERMLINE_CANDIDATES")
check("it takes the state and the predicted allele fractions, by the position of the row; no sentence",
      "ext.args   = '--parts state,allele_fractions,leukaemia_fractions --chrom-column Chr --pos-column Start'" in germ)
check("it publishes the table where it always was",
      'path: { "${params.outdir}/hg38/calls/germline/${meta.id}" }' in germ and
      "pattern: '*.germline_candidates.tsv'" in germ)
check("the step that wrote the table no longer publishes it for such a panel; its table of counts it still does",
      re.search(r"saveAs: \{ fn -> \(fn\.endsWith\('\.germline_candidates\.tsv'\)\s+&& "
                r"params\.panels\[meta\.panel\]\?\.copy_state_columns\) \? null : fn \}",
                block("GERMLINE_CANDIDATES")) is not None and
      "pattern: '*.germline_candidates*.tsv'" in block("GERMLINE_CANDIDATES"))
candidates = (REPO / "bin" / "germline_candidates.py").read_text()
check("the columns of the position are those the table of germline candidates holds",
      '"Chr"' in candidates and '"Start"' in candidates)
check("the step that selects the rows does not read the copy state",
      "copy_state" not in candidates and "cn_selected" not in candidates)

# ---------------------------------------------------------------------------
# 13. the gene-level table of regions
# ---------------------------------------------------------------------------
check("the gene-level table: one process of its own name, by the panel's intervals on the other reference",
      "include { COPY_STATE as COPY_STATE_GENE_CNV }" in sub and
      "with_state.call(gene_table.filter { meta, _table -> params.panels[meta.panel]?.gene_cnv_rules }, 'hg38')" in sub
      and "params.skip_t2t_track  ? Channel.empty() : T2T_TRACK.out.gene_cnv," in top)
gene = block("COPY_STATE_GENE_CNV")
check("it takes the state and the mean copies, by the region of the row, from the level against the autosomes",
      "ext.args   = '--parts state,mean_copies --label-column region --measured-log2-column log2_vs_panel "
      "--measured-expected-column copies_expected'" in gene)
check("it publishes the table where it always was",
      'path: { "${params.outdir}/t2t/gene_cnv" }' in gene and "pattern: '*.gene_cnv.tsv'" in gene)
check("the step before it no longer publishes the table for such a panel",
      "saveAs: { fn -> params.panels[meta.panel]?.copy_state_columns ? null : fn }" in block("GENE_CNV_RUN"))
check("the report waits for the completed table",
      ".mix(COPY_STATE_TABLES.out.gene_cnv.collect(flat: false).ifEmpty([]))" in top)
step = (REPO / "bin" / "call_gene_cnv.py").read_text()
check("the level the measured copies are formed from is the level of the region against the autosomal median "
      "of the sample, at the copies expected there, before the level of its chromosome is taken off",
      '"log2_vs_panel": f"{raw_med:.3f}"' in step and "raw_med = float(np.median(l2))" in step and
      "med = raw_med - base" in step and "exp_self = auto_med * places[smp[\"region\"][key]].share" in step)
check("the three steps of the tables each run under a name of their own, from one module",
      sub.count("include { COPY_STATE as COPY_STATE_") == 3 and
      sub.count("from '../../modules/local/copy_state.nf'") == 3)

# ---------------------------------------------------------------------------
# 14. another choice of hypothesis
# ---------------------------------------------------------------------------
# The second hypothesis holds no loss on chrA; everything else is as in the
# first. The reader named it.
OTHER_SEGMENTS = ([("chrA", 1, 100, 2, "1", "no", "not applicable", "not applicable")] +
                  [s for s in SEGMENTS if s[0] != "chrA"])
OTHER = write_state(tmp / "state_other", hypothesis="4", selected_by="the reader (sample sheet)",
                    segments=OTHER_SEGMENTS, changes=[c for c in CHANGES if c[0] != "chrA"])
AFTER = ("--insert-after", "copy_number_note")
first, other, again = tmp / "choice.first.tsv", tmp / "choice.other.tsv", tmp / "choice.again.tsv"
runs = [run(table, first, "note,state,allele_fractions", more=AFTER),
        run(table, other, "note,state,allele_fractions", state=OTHER, more=AFTER),
        run(table, again, "note,state,allele_fractions", more=AFTER)]
check("the table is completed for the hypothesis of the rule and for the one the reader names",
      all(r.returncode == 0 for r in runs), " | ".join(r.stderr[-200:] for r in runs))
notes_1, header_1, rows_1 = read(first)
notes_2, header_2, rows_2 = read(other)
written = set(names("note", "state", "allele_fractions"))
check("another hypothesis: the same columns in the same order, the same rows",
      header_1 == header_2 and [r["name"] for r in rows_1] == [r["name"] for r in rows_2])
check("no cell outside the columns of the copy state differs",
      all(a[c] == b[c] for a, b in zip(rows_1, rows_2) for c in header_1 if c not in written))
differing = [n for n, (a, b) in enumerate(zip(notes_1, notes_2)) if a != b]
check("of the note lines only the line of the hypothesis differs: it names the one read and who selected it",
      len(notes_1) == len(notes_2) and len(differing) == 1 and
      "hypothesis 2 of 5" in notes_1[differing[0]] and "the rule (default of the fit)" in notes_1[differing[0]] and
      "hypothesis 4 of 5" in notes_2[differing[0]] and "the reader (sample sheet)" in notes_2[differing[0]],
      str([notes_2[n] for n in differing]))
check("every row names the hypothesis that was read and who selected it",
      all(r[NAME["hypothesis"]] == "2 of 5" and r[NAME["selected_by"]] == "the rule (default of the fit)"
          for r in rows_1) and
      all(r[NAME["hypothesis"]] == "4 of 5" and r[NAME["selected_by"]] == "the reader (sample sheet)"
          for r in rows_2))
by_1, by_2 = {r["name"]: r for r in rows_1}, {r["name"]: r for r in rows_2}
check("a position inside a change that the first hypothesis alone holds: the change under the first, none under "
      "the other",
      by_1["loss"][NAME["change"]] == "del(Aq:50-80 Mb)" and by_1["loss"][NAME["total_copies"]] == "1" and
      by_2["loss"][NAME["change"]] == WORD["no_change"] and by_2["loss"][NAME["total_copies"]] == "2")
same_under_both = written - {NAME["hypothesis"], NAME["selected_by"], NAME["note"]}
check("a position that both hold alike reads alike, but for the hypothesis and who selected it",
      all(by_1["gain_inside"][c] == by_2["gain_inside"][c] for c in same_under_both) and
      by_1["gain_inside"][NAME["note"]] != by_2["gain_inside"][NAME["note"]])
check("back at the first choice the table is byte for byte the first one",
      first.read_bytes() == again.read_bytes() and first.read_bytes() != other.read_bytes())

# which steps the choice reaches
prepare = (REPO / "subworkflows" / "local" / "prepare_input.nf").read_text()
fit_sub = (REPO / "subworkflows" / "local" / "copy_number.nf").read_text()
select = (REPO / "modules" / "local" / "copy_number_select.nf").read_text()
described = re.search(r"def meta = \[(.*?)\n            \]", prepare, re.S)
check("the choice of the sample sheet stands beside the description of the sample and not in it, so that no step "
      "is run again for it but the one that is handed it",
      described is not None and "choice" not in described.group(1) and "hypothesis" not in described.group(1) and
      "copy_number_choice = rows.map { meta, _input, _report, _sex, _stated, choice, _group -> tuple(meta, choice) }"
      in prepare and "meta.copy_number_hypothesis" not in prepare)
# The table that shows the row of the sample sheet states the choice too; it
# is made from the sheet and no step of the fit reads it.
sheet_part = top.split("SAMPLE_SHEET_ROW(", 1)[1].split("\n        )\n", 1)[0] if "SAMPLE_SHEET_ROW(" in top else ""
check("the choice is handed to the selection step and, for the table of the sheet's row, to no other",
      fit_sub.count("reader_choice") == 2 and fit_sub.count("choice_of") == 2 and ".combine(choice_of)" in fit_sub
      and "val(choice)" in select and "--hypothesis '${choice}'" in select and
      top.count("PREPARE_INPUT.out.copy_number_choice") == 2 and
      sheet_part.count("PREPARE_INPUT.out.copy_number_choice") == 1, sheet_part[:300])
check("in the copy number section the selection is read by the comparison beside the other caller, by the step that "
      "writes the facts on run-mates, and by no step of the fit",
      fit_sub.count("COPY_NUMBER_SELECT.out.") == 7 and
      fit_sub.count("panel_segments = COPY_NUMBER_SELECT.out.tables") == 1 and
      fit_sub.count("panel_segments") == 2 and
      re.search(r"COPY_NUMBER_CROSSCHECK\(\s+COPY_NUMBER_SELECT\.out\.selected\s+"
                r"\.join\(COPY_NUMBER_SELECT\.out\.tables,\s+by: 0\)\s+"
                r"\.join\(COPY_NUMBER_SELECT\.out\.karyotype, by: 0\)", fit_sub) is not None and
      all(f"= COPY_NUMBER_SELECT.out.{name}" in fit_sub for name in ("selected ", "tables ", "karyotype ")))
# The report of a sample reads the record of the selection too: it opens on
# the selected hypothesis. A changed choice builds the report again, which is
# wanted, and still runs no step of the fit and no step that wrote a table.
check("outside it the selection is handed to the step of the three tables, to the stretches with one allele, which only the report "
      "reads, and to the report of a sample, and to nothing else",
      top.count("COPY_NUMBER.out.selected") == 6 and
      re.search(r"ONE_ALLELE\([^)]*COPY_NUMBER\.out\.selected, COPY_NUMBER\.out\.selected_karyotype,", top) is not None and
      len(re.findall(r"ONE_ALLELE\.out\.", top)) == 1 and
      all(f"copy_state_ran ? COPY_NUMBER.out.{name} " in top
          for name in ("selected", "selected_tables", "selected_karyotype")) and
      re.search(r"cn_selected\s*: cn_ran \? COPY_NUMBER\.out\.selected\s", top) is not None)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
