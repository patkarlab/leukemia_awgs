#!/usr/bin/env python3
"""
test_gene_cnv_run.py

The readings of a run, side by side (bin/gene_cnv_run.py), on constructed
tables and on the small constructed alignments of tests/gene_cnv_sim.py.
Nothing here is a real sample, a real region or a real coordinate.

the columns, on constructed tables of three samples
  1. every row gains the call, level and copies of the region in each
     run-mate's own table, and the spread of the levels in the run; the six
     columns stand before the two of the reference; the notes of the table
     are kept and one says what the columns hold; no empty cell
  2. run-mates stand in the order of the run-mate columns the table already
     holds, found by matching, whatever the names of the files and their
     order on the command line
  3. a run-mate in which the region cannot be read has no reading there
the rule
  4. no change in every sample: the same reading, no candidate
  5. a call other than no change in every sample and levels within the
     limit: candidate artefact; at the limit still; beyond it not, and the
     row says how far apart the levels lie
  6. the call made by cover alone in every sample: candidate artefact,
     whatever the levels
  7. a call the run-mates do not share, and a region one run-mate cannot
     read: not the same reading, no candidate
  8. a run of two samples is assessed; a sample alone is not, and says so
refusals
  9. no table of the sample; two tables of one sample; a run-mate without a
     row for a region; a table without the columns of what was measured; a
     table that holds the six columns already; a run-mate column that fits
     no run-mate; another number of run-mates than the cells hold; limits
     that make no sense
the step after the gene-level step, on constructed alignments
 10. each of three samples read against the other two, then completed: the
     run-mates' cells of every row are those of the run-mates' own rows; a
     region empty in one sample alone is no candidate; a region that is not
     enriched is in no table of regions
the step in the pipeline
 11. the module, the wiring of the T2T subworkflow, the publishing and the
     rows of the rules table
the segments of the region (--segments)
 12. every row counts the rows of the sample's table of segments that lie
     in its region and are in the default view of that table; a segment
     outside the default view is not counted; a region whose call is no
     change shows the change of part of it; the column stands after the
     six of the run and before the two of the reference; every other cell
     is as without the option; a note says what the column holds; a table
     of segments without a row gives 0 everywhere
 13. refusals: a segment of another sample, a segment in a region the
     table of regions does not hold, a default view that is neither yes
     nor no, a table of segments without that column, a table of regions
     that holds the column already
 14. on the tables of the gene-level step itself the counts add up to the
     segments in the default view; and the step is handed the table of
     segments as it stands after the structural calling
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gene_cnv_sim as sim  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "gene_cnv_run.py"
STEP = REPO / "bin" / "call_gene_cnv.py"
RULES = REPO / "assets" / "gene_cnv_rules.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"
RUN_COLUMNS = ["run_mate_calls", "run_mate_median_log2", "run_mate_copy_numbers", "run_spread_log2",
               "same_reading_in_run", "candidate_artefact_in_run"]
HEADER = ["sample", "region", "chrom", "median_log2", "copy_number", "call", "depth_over_autosomal_median",
          "run_mate_depths_over_autosomal_median", "reference_kind", "reference_n"]
NOTES = ["reference: run-mates", "this table: constructed"]

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def table(path):
    with open(path) as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    notes = [ln for ln in lines if ln.startswith("# ")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("# ")]
    return notes, body[0], [dict(zip(body[0], r)) for r in body[1:]]


# What each constructed sample reads, region by region: call, level, depth over
# the autosomal median. None: the region cannot be read in that sample.
RUN = {
    "S": {"FLAT": ("NEUTRAL", 0.02, 1.01), "LOW": ("LOSS", -0.50, 0.71), "EDGE": ("LOSS", -0.40, 0.76),
          "FAR": ("LOSS", -0.45, 0.73), "OVER": ("LOSS", -0.40, 0.75), "EMPTY": ("HOMOZYGOUS_LOSS", -3.7, 0.08),
          "OWN": ("LOSS", -0.90, 0.54), "HIGH": ("GAIN", 0.58, 1.50), "GONE": ("NEUTRAL", 0.00, 1.00)},
    "M1": {"FLAT": ("NEUTRAL", -0.05, 0.97), "LOW": ("LOSS", -0.60, 0.66), "EDGE": ("LOSS", -0.75, 0.59),
           "FAR": ("LOSS", -1.40, 0.38), "OVER": ("LOSS", -0.751, 0.60), "EMPTY": ("HOMOZYGOUS_LOSS", -4.7, 0.04),
           "OWN": ("NEUTRAL", 0.03, 1.02), "HIGH": ("GAIN", 0.50, 1.41), "GONE": None},
    "M2": {"FLAT": ("NEUTRAL", 0.10, 1.07), "LOW": ("LOSS", -0.45, 0.73), "EDGE": ("LOSS", -0.55, 0.68),
           "FAR": ("LOSS", -0.50, 0.70), "OVER": ("LOSS", -0.50, 0.71), "EMPTY": ("HOMOZYGOUS_LOSS", -4.0, 0.06),
           "OWN": ("NEUTRAL", -0.02, 0.99), "HIGH": ("GAIN", 0.66, 1.58), "GONE": ("NEUTRAL", 0.05, 1.03)},
}


def write_tables(folder, run=RUN, column_order=None, names=None):
    """The table of regions, and of regions not read, of every sample of the run. column_order:
    the run-mates in the order of the sample's run-mate columns (by default that of their names)."""
    folder.mkdir(parents=True, exist_ok=True)
    regions, not_read = {}, {}
    for sample, reads in run.items():
        mates = [m for m in (column_order or {}).get(sample, sorted(run)) if m != sample]
        name = (names or {}).get(sample, sample)
        lines = ["# " + n for n in NOTES] + ["\t".join(HEADER)]
        listed = ["# " + NOTES[0], "sample\tregion\tchrom\treason\treference_kind\treference_n"]
        for region, reading in reads.items():
            if reading is None:
                listed.append(f"{sample}\t{region}\tchr1\tempty here and in the reference, so unenriched\trun-mates\t2")
                continue
            call, level, depth = reading
            mate_depths = [f"{run[m][region][2]:.3f}" if run[m].get(region) else "not assessed" for m in mates]
            lines.append("\t".join([sample, region, "chr1", f"{level:.3f}", f"{2 * 2 ** level:.2f}", call,
                                    f"{depth:.3f}", ";".join(mate_depths) or "not applicable", "run-mates",
                                    str(len(mates))]))
        regions[sample] = folder / f"{name}.gene_cnv.tsv"
        regions[sample].write_text("\n".join(lines) + "\n")
        if len(listed) > 2:
            not_read[sample] = folder / f"{name}.gene_cnv_uninformative.tsv"
            not_read[sample].write_text("\n".join(listed) + "\n")
    return regions, not_read


SEGMENT_COLUMN = "default_view_segments"
SEG_HEADER = ["sample", "region", "chrom", "start", "end", "call", "default_view", "reference_kind", "reference_n"]


def write_segments(path, listed, sample="S", header=None):
    """A constructed table of segments: one row for every (region, in the default view or not)."""
    header = header or SEG_HEADER
    lines = ["# " + NOTES[0], "\t".join(header)]
    for i, (region, view) in enumerate(listed):
        cells = {"sample": sample, "region": region, "chrom": "chr1", "start": str(1000 * i),
                 "end": str(1000 * i + 500), "call": "LOSS", "default_view": view, "reference_kind": "run-mates",
                 "reference_n": "2"}
        lines.append("\t".join(cells[c] for c in header))
    path.write_text("\n".join(lines) + "\n")
    return path


def run_step(out, regions, not_read=(), sample="S", rules=RULES, segments=None):
    cmd = [PYTHON, str(SCRIPT), "--sample", sample, "--regions"] + [str(p) for p in regions]
    if not_read:
        cmd += ["--not-read"] + [str(p) for p in not_read]
    if segments:
        cmd += ["--segments", str(segments)]
    cmd += ["--rules-table", str(rules), "--out", str(out)]
    return subprocess.run(cmd, capture_output=True, text=True)


def refused(p, *words):
    return p.returncode != 0 and all(w in p.stderr for w in words)


with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    regions, not_read = write_tables(tmp / "run")
    out = tmp / "S.completed.tsv"
    p = run_step(out, regions.values(), not_read.values())
    check("the step runs on the tables of three samples", p.returncode == 0, p.stderr[-400:])
    notes, header, rows = table(out)
    row = {r["region"]: r for r in rows}

    # ---- 1. the columns
    check("the six columns stand before the two of the reference; the others are as they were",
          header == HEADER[:-2] + RUN_COLUMNS + HEADER[-2:], str(header))
    check("every row of the sample is written, in its order, with its cells as they were",
          [r["region"] for r in rows] == [k for k in RUN["S"]] and
          all(r["sample"] == "S" and r["call"] == RUN["S"][r["region"]][0] for r in rows))
    check("the notes of the table are kept and one says what the columns hold",
          notes[:2] == ["# " + n for n in NOTES] and len(notes) == 4 and
          all(c in notes[2] for c in RUN_COLUMNS) and "Nothing is decided" in notes[2], str(notes))
    check("the last note names the script, the rules table and the samples in the run",
          re.fullmatch(r"# gene_cnv_run\.py \d+\.\d+\.\d+; rules table gene_cnv_rules\.tsv, MD5 [0-9a-f]{8}; "
                       r"3 sample\(s\) in the run", notes[3]), notes[3])
    check("each run-mate's call, level and copies, as its own table reads them",
          (row["LOW"]["run_mate_calls"], row["LOW"]["run_mate_median_log2"], row["LOW"]["run_mate_copy_numbers"]) ==
          ("LOSS;LOSS", "-0.600;-0.450", "1.32;1.46"), row["LOW"])
    check("the spread: highest less lowest level among the samples of the run",
          row["LOW"]["run_spread_log2"] == "0.150" and row["FLAT"]["run_spread_log2"] == "0.150" and
          row["FAR"]["run_spread_log2"] == "0.950", (row["LOW"], row["FAR"]))
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(out)], capture_output=True, text=True)
    check("no empty cell", q.returncode == 0, q.stderr[-200:])

    # ---- 2. the order of the run-mates
    again = tmp / "S.again.tsv"
    p = run_step(again, list(regions.values())[::-1], list(not_read.values())[::-1])
    check("the tables given in another order: the same bytes", p.returncode == 0 and
          again.read_bytes() == out.read_bytes(), p.stderr[-300:])
    turned, turned_nr = write_tables(tmp / "turned", column_order={"S": ["M2", "M1"]})
    p = run_step(tmp / "S.turned.tsv", turned.values(), turned_nr.values())
    t = {r["region"]: r for r in table(tmp / "S.turned.tsv")[2]} if p.returncode == 0 else {}
    check("run-mate columns in the other order: the cells follow the columns, not the names of the files",
          t and (t["LOW"]["run_mate_median_log2"], t["OWN"]["run_mate_calls"], t["GONE"]["run_mate_calls"]) ==
          ("-0.450;-0.600", "NEUTRAL;NEUTRAL", "NEUTRAL;not read"), p.stderr[-300:])
    renamed, renamed_nr = write_tables(tmp / "renamed", names={"M1": "z_last", "M2": "a_first"})
    p = run_step(tmp / "S.renamed.tsv", renamed.values(), renamed_nr.values())
    check("files under other names: the same rows",
          p.returncode == 0 and table(tmp / "S.renamed.tsv")[2] == rows, p.stderr[-300:])

    # ---- 3. a run-mate that cannot read the region
    check("a region one run-mate cannot read: its three cells say so, the other run-mate's hold its reading",
          (row["GONE"]["run_mate_calls"], row["GONE"]["run_mate_median_log2"], row["GONE"]["run_mate_copy_numbers"]) ==
          ("not read;NEUTRAL", "not read;0.050", "not read;2.07"), row["GONE"])
    check("the spread is then that of the samples that read it", row["GONE"]["run_spread_log2"] == "0.050")

    # ---- 4 to 7. the rule
    check("no change in every sample: the same reading, no candidate",
          (row["FLAT"]["same_reading_in_run"], row["FLAT"]["candidate_artefact_in_run"]) == ("yes", "no"))
    check("a loss in every sample, levels within the limit: candidate artefact",
          row["LOW"]["same_reading_in_run"] == "yes" and row["LOW"]["candidate_artefact_in_run"] ==
          "candidate artefact: LOSS in every sample of the run, levels within 0.150 of each other "
          "(log2; limit 0.35)", row["LOW"])
    check("a gain in every sample, levels within the limit: candidate artefact",
          row["HIGH"]["candidate_artefact_in_run"].startswith("candidate artefact: GAIN in every sample of the run"))
    check("levels exactly the limit apart: still a candidate",
          row["EDGE"]["run_spread_log2"] == "0.350" and
          row["EDGE"]["candidate_artefact_in_run"].startswith("candidate artefact: LOSS"), row["EDGE"])
    check("levels beyond the limit: the same reading, no candidate, and the row says how far apart",
          row["OVER"]["same_reading_in_run"] == "yes" and row["OVER"]["candidate_artefact_in_run"] ==
          "no: LOSS in every sample of the run, but the levels lie 0.351 apart (log2; limit 0.35)", row["OVER"])
    check("levels far apart: the same",
          row["FAR"]["candidate_artefact_in_run"] ==
          "no: LOSS in every sample of the run, but the levels lie 0.950 apart (log2; limit 0.35)", row["FAR"])
    check("the call made by cover alone in every sample: candidate artefact, whatever the levels",
          row["EMPTY"]["run_spread_log2"] == "1.000" and row["EMPTY"]["candidate_artefact_in_run"] ==
          "candidate artefact: HOMOZYGOUS_LOSS in every sample of the run; no sample has the cover that this "
          "call takes the others to have", row["EMPTY"])
    check("a loss the run-mates do not share: not the same reading, no candidate",
          (row["OWN"]["run_mate_calls"], row["OWN"]["same_reading_in_run"], row["OWN"]["candidate_artefact_in_run"])
          == ("NEUTRAL;NEUTRAL", "no", "no"), row["OWN"])
    check("a region one run-mate cannot read: not the same reading, no candidate",
          (row["GONE"]["same_reading_in_run"], row["GONE"]["candidate_artefact_in_run"]) == ("no", "no"))
    check("the step says how many rows it found", "the same call in every sample of the run in 7, "
          "candidate artefact in 4" in run_step(out, regions.values(), not_read.values()).stderr)

    # ---- 8. the size of the run
    pair = {s: {k: v for k, v in RUN[s].items() if k != "GONE"} for s in ("S", "M2")}
    pair_tables, _ = write_tables(tmp / "pair", run=pair)
    p = run_step(tmp / "S.pair.tsv", pair_tables.values())
    t = {r["region"]: r for r in table(tmp / "S.pair.tsv")[2]} if p.returncode == 0 else {}
    check("a run of two samples is assessed: one value to a cell",
          t and (t["LOW"]["run_mate_calls"], t["LOW"]["run_spread_log2"], t["LOW"]["same_reading_in_run"]) ==
          ("LOSS", "0.050", "yes") and t["LOW"]["candidate_artefact_in_run"].startswith("candidate artefact"),
          p.stderr[-300:])
    alone_tables, _ = write_tables(tmp / "alone", run={"S": {k: v for k, v in RUN["S"].items()}})
    p = run_step(tmp / "S.alone.tsv", alone_tables.values())
    t = table(tmp / "S.alone.tsv")[2] if p.returncode == 0 else []
    few = "not assessed: 1 sample(s) in the run, 2 needed"
    check("a sample alone: the run-mate cells say there is none, and the two readings of the run are not assessed",
          t and all((r["run_mate_calls"], r["run_mate_median_log2"], r["run_mate_copy_numbers"],
                     r["run_spread_log2"]) == ("not applicable",) * 4 and
                    (r["same_reading_in_run"], r["candidate_artefact_in_run"]) == (few, few) for r in t),
          p.stderr[-300:])

    # ---- 9. refusals
    check("refused: no table of the sample",
          refused(run_step(out, [regions["M1"], regions["M2"]]), "none of the 2 table(s) is that of the sample"))
    twice = tmp / "twice.gene_cnv.tsv"
    twice.write_text(regions["M1"].read_text())
    check("refused: two tables of one sample",
          refused(run_step(out, list(regions.values()) + [twice], not_read.values()), "a second table of the same sample"))
    check("refused: a run-mate without a row for a region, read or not read",
          refused(run_step(out, regions.values()), "no row for the region GONE, read or not read"))
    legacy = tmp / "legacy.gene_cnv.tsv"
    legacy.write_text("sample\tregion\tmedian_log2\tcopy_number\tcall\nS\tFLAT\t0.0\t2.00\tNEUTRAL\n")
    check("refused: a table without the columns of what was measured",
          refused(run_step(out, [legacy, regions["M1"]]), "not a table of the gene-level step of a panel with a "
                  "rules table", "depth_over_autosomal_median"))
    check("refused: a table that holds the six columns already",
          refused(run_step(tmp / "x.tsv", [out, regions["M1"], regions["M2"]], not_read.values()),
                  "holds the columns of this step already"))
    other = {s: dict(RUN[s]) for s in RUN}
    other["M1"] = {k: (v and (v[0], v[1], v[2] + 0.2)) for k, v in RUN["M1"].items()}
    drift, drift_nr = write_tables(tmp / "drift", run=other)
    check("refused: a run-mate column of the sample's table that fits no run-mate",
          refused(run_step(out, [regions["S"], drift["M1"], regions["M2"]], not_read.values()),
                  "fits the table of no run-mate"))
    check("refused: another number of run-mates than the cells hold",
          refused(run_step(out, [regions["S"], regions["M2"]]), "2", "run-mate value(s) to a cell",
                  "1 run-mate table(s) were given"))
    for key, value, words in (("run_same_reading_min_samples", "1", "no reading of a run"),
                              ("run_same_reading_max_spread_log2", "-0.1", "cannot be below 0")):
        bad = tmp / f"rules_{key}.tsv"
        bad.write_text("".join(
            (ln if not ln.startswith(key + "\t") else "\t".join([key, value] + ln.rstrip("\n").split("\t")[2:]) + "\n")
            for ln in RULES.read_text().splitlines(keepends=True)))
        check(f"refused: {key} = {value}",
              refused(run_step(out, regions.values(), not_read.values(), rules=bad), words))

    # ---- 12. the segments of the region
    segs = write_segments(tmp / "S.gene_cnv_segments.tsv",
                          [("FLAT", "yes"), ("OWN", "yes"), ("OWN", "no"), ("OWN", "yes"), ("LOW", "no")])
    counted = tmp / "S.counted.tsv"
    p = run_step(counted, regions.values(), not_read.values(), segments=segs)
    check("the step runs with the sample's table of segments", p.returncode == 0, p.stderr[-400:])
    notes_c, header_c, rows_c = table(counted)
    count = {r["region"]: r[SEGMENT_COLUMN] for r in rows_c} if SEGMENT_COLUMN in header_c else {}
    check("the column stands after the six of the run and before the two of the reference",
          header_c == HEADER[:-2] + RUN_COLUMNS + [SEGMENT_COLUMN] + HEADER[-2:], str(header_c))
    check("a row counts the segments of its region in the default view; one outside it is not counted",
          count.get("OWN") == "2" and count.get("LOW") == "0", str(count))
    check("a region whose call is no change shows the change of part of it",
          count.get("FLAT") == "1" and row["FLAT"]["call"] == "NEUTRAL", str(count))
    check("a region without a segment reads 0, never an empty cell",
          count and all(v == "0" for k, v in count.items() if k not in ("OWN", "FLAT")), str(count))
    check("every other cell is as without the option",
          len(rows_c) == len(rows) and
          all({k: v for k, v in c.items() if k != SEGMENT_COLUMN} == r for c, r in zip(rows_c, rows)))
    check("the notes before stand; one more says what the column holds and that it decides nothing",
          len(notes_c) == 5 and notes_c[:3] == notes[:3] and SEGMENT_COLUMN in notes_c[3] and
          "Nothing is decided" in notes_c[3], str(notes_c))
    check("the last note counts the rows of the table of segments and those in its default view",
          re.fullmatch(r"# gene_cnv_run\.py \d+\.\d+\.\d+; rules table gene_cnv_rules\.tsv, MD5 [0-9a-f]{8}; "
                       r"3 sample\(s\) in the run; 5 row\(s\) in the table of segments, 3 in its default view",
                       notes_c[-1]), notes_c[-1])
    check("the log says in how many regions, and in how many of those that read no change",
          "3 of 5 segment(s) in the default view, in 2 region(s), 1 of them with the call NEUTRAL" in p.stderr,
          p.stderr[-300:])
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(counted)], capture_output=True, text=True)
    check("no empty cell with the column", q.returncode == 0, q.stderr[-200:])
    p = run_step(tmp / "S.none.tsv", regions.values(), not_read.values(),
                 segments=write_segments(tmp / "none.gene_cnv_segments.tsv", []))
    check("a table of segments without a row: 0 on every row",
          p.returncode == 0 and all(r[SEGMENT_COLUMN] == "0" for r in table(tmp / "S.none.tsv")[2]), p.stderr[-300:])

    # ---- 13. refusals of the table of segments
    x = tmp / "x.tsv"
    check("refused: a segment of another sample",
          refused(run_step(x, regions.values(), not_read.values(),
                           segments=write_segments(tmp / "other.tsv", [("FLAT", "yes")], sample="M1")),
                  "a segment of another sample"))
    check("refused: a segment in a region the table of regions does not hold",
          refused(run_step(x, regions.values(), not_read.values(),
                           segments=write_segments(tmp / "elsewhere.tsv", [("ELSEWHERE", "yes")])),
                  "ELSEWHERE", "does not hold"))
    check("refused: a default view that is neither yes nor no",
          refused(run_step(x, regions.values(), not_read.values(),
                           segments=write_segments(tmp / "maybe.tsv", [("FLAT", "maybe")])),
                  "default_view reads 'maybe'"))
    check("refused: a table of segments without the column of the default view",
          refused(run_step(x, regions.values(), not_read.values(),
                           segments=write_segments(tmp / "old.tsv", [("FLAT", "yes")],
                                                   header=[c for c in SEG_HEADER if c != "default_view"])),
                  "no column default_view"))
    held = tmp / "held" / "S.gene_cnv.tsv"
    held.parent.mkdir()
    held.write_text("".join(
        ln if ln.startswith("# ") else
        "\t".join(ln.rstrip("\n").split("\t")[:-2] + [SEGMENT_COLUMN if ln.startswith("sample\t") else "0"] +
                  ln.rstrip("\n").split("\t")[-2:]) + "\n"
        for ln in regions["S"].read_text().splitlines(keepends=True)))
    check("refused: a table of regions that holds the column already",
          refused(run_step(x, [held, regions["M1"], regions["M2"]], not_read.values(), segments=segs),
                  "holds the columns of this step already"))

    # ---- 10. after the gene-level step, on constructed alignments
    paths = sim.write_run(tmp / "sim")
    bams = {"S": paths["sample"], "M1": paths["mate1"], "M2": paths["mate2"]}
    step_out = tmp / "step"
    step_out.mkdir()
    ok = True
    for sample, bam in bams.items():
        cmd = [PYTHON, str(STEP), "--bam", str(bam), "--panel-bed", str(paths["panel"]), "--sample", sample,
               "--out-prefix", str(step_out / sample), "--gff", str(paths["gff"]), "--plot-genes", "none",
               "--rules-table", str(RULES)]
        for mate, mate_bam in bams.items():
            if mate != sample:
                cmd += ["--reference-bam", str(mate_bam)]
        p = subprocess.run(cmd, capture_output=True, text=True)
        ok = ok and p.returncode == 0
    check("the gene-level step runs for each of three samples against the other two", ok, p.stderr[-300:])
    all_regions = sorted(step_out.glob("*.gene_cnv.tsv"))
    all_not_read = sorted(step_out.glob("*.gene_cnv_uninformative.tsv"))
    own_rows = {s: {r["region"]: r for r in table(step_out / f"{s}.gene_cnv.tsv")[2]} for s in bams}
    completed = {}
    ok = True
    for sample in bams:
        p = run_step(tmp / f"{sample}.done.tsv", all_regions, all_not_read, sample=sample)
        ok = ok and p.returncode == 0
        if p.returncode == 0:
            completed[sample] = {r["region"]: r for r in table(tmp / f"{sample}.done.tsv")[2]}
    check("the tables of the three are completed", ok and len(completed) == 3, p.stderr[-400:])
    agree, detail = True, ""
    for sample, done in completed.items():
        mates = sorted(m for m in bams if m != sample)        # the order of the file names of the alignments
        for region, r in done.items():
            for i, mate in enumerate(mates):
                theirs = own_rows[mate].get(region)
                want = (theirs["call"], theirs["median_log2"], theirs["copy_number"]) if theirs else ("not read",) * 3
                got = tuple(r[c].split(";")[i] for c in RUN_COLUMNS[:3])
                if got != want:
                    agree, detail = False, f"{sample} {region} {mate}: {got} {want}"
    check("the run-mates' cells of every row are those of the run-mates' own rows", agree and completed, detail)
    chrom, start, end = sim.EMPTY_H
    empty = [r for r in completed.get("S", {}).values()
             if r["chrom"] == chrom and int(r["start"]) < end and start < int(r["end"])]
    check("a region that is empty in one sample alone: the run-mates read no change, no candidate",
          len(empty) == 1 and empty[0]["call"] == "HOMOZYGOUS_LOSS" and
          (empty[0]["run_mate_calls"], empty[0]["same_reading_in_run"], empty[0]["candidate_artefact_in_run"]) ==
          ("NEUTRAL;NEUTRAL", "no", "no"), str(empty))
    check("a region that is not enriched is in no sample's table of regions",
          completed and not any(u in done for done in completed.values() for u in sim.UNENRICHED))
    check("most regions of the constructed run read the same in every sample, and none is a candidate",
          completed and sum(r["same_reading_in_run"] == "yes" for r in completed["S"].values()) >= 5 and
          all(r["candidate_artefact_in_run"] == "no" for done in completed.values() for r in done.values()))
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(tmp / "S.done.tsv")], capture_output=True, text=True)
    check("no empty cell in the completed table", q.returncode == 0, q.stderr[-200:])

    # ---- 14. the count, on the tables of the gene-level step itself
    agree, n_view, n_all = bool(completed), 0, 0
    for sample in completed:
        seg_rows = table(step_out / f"{sample}.gene_cnv_segments.tsv")[2]
        in_view = [s["region"] for s in seg_rows if s["default_view"] == "yes"]
        p = run_step(tmp / f"{sample}.counted.tsv", all_regions, all_not_read, sample=sample,
                     segments=step_out / f"{sample}.gene_cnv_segments.tsv")
        done = table(tmp / f"{sample}.counted.tsv")[2] if p.returncode == 0 else []
        agree = agree and bool(done) and all(int(r[SEGMENT_COLUMN]) == in_view.count(r["region"]) for r in done) \
            and sum(int(r[SEGMENT_COLUMN]) for r in done) == len(in_view)
        n_view += len(in_view)
        n_all += len(seg_rows)
    check("on the step's own tables every row counts the segments of its region in the default view",
          agree and n_all > 0, f"{n_view} of {n_all} segment(s) in the default view; {p.stderr[-300:]}")

# ---- 11. the step in the pipeline
module = (REPO / "modules" / "local" / "gene_cnv_run.nf").read_text()
check("the module hands the script every table of the run, the rules table and the name of the sample",
      "--sample      ${meta.id}" in module and "--regions     ${regions}" in module and
      "--rules-table ${rules}" in module and 'def not_read_arg = not_read ? "--not-read ${not_read}" : \'\'' in module)
check("the tables are staged into folders, the output has the published name",
      "path(regions, stageAs: 'run/*')" in module and "path(not_read, stageAs: 'run_not_read/*')" in module and
      'path("${meta.id}.gene_cnv.tsv"), emit: genes' in module)
check("the module names the scripts its command imports and tests its output",
      re.search(r"#\s+gene_cnv_describe\.py copy_number_tables\.py sex_table\.py\n", module) and
      "check_table_cells.py --table ${meta.id}.gene_cnv.tsv" in module)
check("the script is executable", os.access(SCRIPT, os.X_OK))
flow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("the subworkflow runs the step for the panels with a rules table",
      "include { GENE_CNV_RUN         } from '../../modules/local/gene_cnv_run.nf'" in flow and
      ".filter { meta, _regions -> params.panels[meta.panel]?.gene_cnv_rules }" in flow and "GENE_CNV_RUN(" in flow)
check("it pools the tables as the reference is pooled, and orders them by name",
      flow.count('"${meta.panel}|${meta.enrichment.targets}".toString()') == 2 and
      '"${row[0].panel}|${row[0].enrichment.targets}".toString()' in flow and
      flow.count(".toSorted { a, b -> a.name <=> b.name }") == 2)
check("the table of regions it gives out is the completed one for those panels and the step's own for the others",
      ".filter { meta, _regions -> !params.panels[meta.panel]?.gene_cnv_rules }\n"
      "            .mix(GENE_CNV_RUN.out.genes)" in flow and
      re.search(r"\n    gene_cnv      = ch_gene_cnv_regions\s", flow))
publish = (REPO / "conf" / "modules.config").read_text()
check("the completed table is published once, by this step; the gene-level step's own copy is not",
      re.search(r"\|\| \(fn\.endsWith\('\.gene_cnv\.tsv'\)\s+&& params\.panels\[meta\.panel\]\?\.gene_cnv_rules\)\) \? null : fn",
                publish) and
      re.search(r"withName: GENE_CNV_RUN \{\s+publishDir = \[ path: \{ \"\$\{params\.outdir\}/t2t/gene_cnv\" \}, "
                r"mode: 'copy', overwrite: true,\s+pattern: '\*\.gene_cnv\.tsv'", publish))
with open(RULES) as fh:
    table_rows = {ln.split("\t")[0]: ln.rstrip("\n").split("\t") for ln in fh if not ln.startswith("#") and "\t" in ln}
check("the two limits are provisional rows that name the rule of the bins step as their basis",
      all(table_rows[k][2] == "provisional" and "assets/copy_number_rules.tsv" in table_rows[k][3]
          for k in ("run_same_reading_min_samples", "run_same_reading_max_spread_log2")) and
      table_rows["run_same_reading_min_samples"][1] == "2" and
      table_rows["run_same_reading_max_spread_log2"][1] == "0.35")
with open(REPO / "assets" / "copy_number_rules.tsv") as fh:
    fit = {ln.split("\t")[0]: ln.split("\t")[1] for ln in fh if not ln.startswith("#") and "\t" in ln}
check("they are the values of the bins step today",
      fit["artefact_bin_min_samples"] == table_rows["run_same_reading_min_samples"][1] and
      fit["artefact_bin_max_spread"] == table_rows["run_same_reading_max_spread_log2"][1])
step_text = STEP.read_text()
check("the two calls the rule names are those the gene-level step writes",
      f'"{table_rows["run_no_change_call"][1]}")' in step_text and
      f'"call": "{table_rows["run_cover_call"][1]}"' in step_text)
check("every wording of the columns is a row of the rules table",
      all(k in table_rows and table_rows[k][2] == "definition" for k in (
          "run_mate_not_read", "run_not_assessed_few_samples", "candidate_artefact_yes", "candidate_artefact_cover",
          "candidate_artefact_no_spread", "candidate_artefact_no", "note_run_readings")))
check("the module hands the script the sample's table of segments, staged into a folder of its own",
      "path(segments, stageAs: 'segments/*')" in module and "--segments    ${segments}" in module)
check("the subworkflow hands the table of segments as it stands after the structural calling",
      ".join(ch_gene_cnv_segments, by: 0)" in flow and
      flow.index("GENE_CNV_RUN(") > flow.rindex("ch_gene_cnv_segments = ") and
      flow.index("GENE_CNV_RUN(") > flow.index("GENE_CNV_JUNCTIONS("))
check("the note of the column is a row of the rules table, a definition that names the column",
      "note_region_segments" in table_rows and table_rows["note_region_segments"][2] == "definition" and
      SEGMENT_COLUMN in table_rows["note_region_segments"][1])
script = SCRIPT.read_text()
check("no call, limit or wording of the rule is written in the script",
      not re.search(r"NEUTRAL|HOMOZYGOUS|LOSS|GAIN|0\.35|candidate artefact:", script.split('"""', 2)[2]))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
