#!/usr/bin/env python3
"""
test_gene_cnv.py

bin/call_gene_cnv.py, the gene-level copy number step, on small constructed
alignments (tests/gene_cnv_sim.py): a tested sample with a one-copy loss of
51 bins inside a region, two short gains and a region that is empty, and two
run-mates, one of them with a loss of its own.

  1. without a rules table the step writes what it wrote before the rules
     table existed: the four tables are pinned by checksum
  2. the fault that the rules table is there to correct, pinned as it is
     today: the loss of 51 bins is found by the scan and is not in the table
     of segments, because neither of its ends lies near an exon boundary
  3. with a rules table the rows of chromosomes and regions are the same
     in the columns they had, but for the copies on the X chromosome, which
     are not stated when no table of the sample's sex is given; three
     columns say what was expected (tests/test_gene_cnv_expected.py); every
     table states the reference at its head and in two columns, and no cell
     is empty (the segments: tests/test_gene_cnv_segments.py)
  4. the per-bin table: one row per bin, the sample's own values, the
     reference-adjusted values and each run-mate as a column of values; the
     same bytes whatever the order of the run-mates on the command line
  5. one run-mate, or none: the tables say that there is no reference
  6. a reference other than run-mates, and a rules table that lacks a row,
     stop the step
  7. the reader of the table comparison and the reader of the dashboard
     take note lines as notes
"""

import gzip
import hashlib
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "bin"))
sys.path.insert(0, str(REPO / "bin" / "dashboard_builder"))
import gene_cnv_sim as sim  # noqa: E402
import compare_tables  # noqa: E402
import build as dashboard  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "call_gene_cnv.py"
RULES = REPO / "assets" / "gene_cnv_rules.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"
TABLES = ["chrom_cnv", "gene_cnv", "gene_cnv_segments", "gene_cnv_uninformative"]

# The four tables of the constructed run as bin/call_gene_cnv.py 0.1.0 wrote
# them, before the step knew a rules table (commit 2a8fc01).
PINNED = {
    "chrom_cnv": "cbbf7aad861c473dfc3909afa18631c7",
    "gene_cnv": "d64333a733521bd414f3749a9f8a1106",
    "gene_cnv_segments": "18b18bfa7fa9a0b0509a3f9750be54d8",
    "gene_cnv_uninformative": "6f032a0667211e60726209e987700c82",
}
NOT_STATED = "not stated: the copies expected here are not determined"
# What was measured over the bins of a region, written with a rules table:
# in the sample, and the last two of these in every run-mate.
RUN_MATE_MEASURED = ["run_mate_depths_over_autosomal_median", "run_mate_covered_shares"]
MEASURED = ["median_depth", "depth_over_autosomal_median", "covered_share"] + RUN_MATE_MEASURED
# The cells of a region that is empty here and has cover in the reference:
# fixed values without a rules table, what was measured with one.
EMPTY_HERE = ("median_log2", "log2_vs_panel", "ratio", "copy_number")
STATEMENT = ("# reference: run-mates, the 2 other sample(s) of the same run, panel and enrichment; "
             "no panel of normals. A change in one sample of the run can appear inverted in the others")

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def run(paths, out, mates=("mate1", "mate2"), rules=None, extra=()):
    cmd = [PYTHON, str(SCRIPT), "--bam", str(paths["sample"]), "--panel-bed", str(paths["panel"]),
           "--sample", "S", "--out-prefix", str(out / "S"), "--gff", str(paths["gff"]),
           "--plot-genes", "none"]
    for m in mates:
        cmd += ["--reference-bam", str(paths[m])]
    if rules:
        cmd += ["--rules-table", str(rules)]
    return subprocess.run(cmd + list(extra), capture_output=True, text=True)


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def table(path):
    """(note lines, header, rows) of a plain or compressed table."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    notes = [ln for ln in lines if ln.startswith("# ")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("# ")]
    return notes, body[0], [dict(zip(body[0], r)) for r in body[1:]]


def overlapping(rows, region, start, end):
    return [r for r in rows if r["region"] == region and int(r["start"]) < end and start < int(r["end"])]


with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    paths = sim.write_run(tmp / "run")
    chrom, loss_start, loss_end = sim.LOSS_A

    # ---- 1. without a rules table: the tables as they were
    old = tmp / "old"
    p = run(paths, old)
    check("the step runs without a rules table", p.returncode == 0, p.stderr[-300:])
    for name in TABLES:
        got = md5(old / f"S.{name}.tsv")
        check(f"without a rules table {name}.tsv is byte for byte what it was", got == PINNED[name], got)
    check("without a rules table no per-bin table is written", not (old / "S.gene_cnv_bins.tsv.gz").exists())
    _, old_header, old_segments = table(old / "S.gene_cnv_segments.tsv")
    check("without a rules table the header of the segments is the old one",
          old_header == ["sample", "region", "chrom", "start", "end", "n_bins", "span_bp", "median_log2",
                         "copy_number", "call", "exons", "exon_support", "note"], str(old_header))

    # ---- 2. today's fault, pinned
    check("today: the loss of 51 bins is not in the table of segments",
          not overlapping(old_segments, "SIMA", loss_start, loss_end), str(old_segments[:2]))
    check("today: the step says that it dropped a segment for its edges",
          "1 segment(s) dropped: edges did not align to exon boundaries" in p.stderr, p.stderr[-300:])
    kept = tmp / "kept"
    p = run(paths, kept, extra=["--keep-unsupported-segments"])
    _, _, kept_segments = table(kept / "S.gene_cnv_segments.tsv")
    found = overlapping(kept_segments, "SIMA", loss_start, loss_end)
    check("today: the scan finds the loss, and it is dropped for where its edges fall",
          len(found) == 1 and found[0]["call"] == "LOSS" and found[0]["exons"] == "3-4"
          and found[0]["exon_support"].startswith("neither edge within 2,000 bp of an exon boundary"),
          str(found))

    # ---- 3. with a rules table: same rows, the reference stated, no empty cell
    new = tmp / "new"
    p = run(paths, new, rules=RULES)
    check("the step runs with a rules table", p.returncode == 0, p.stderr[-300:])
    check("the step says what the reference was", STATEMENT[2:] in p.stderr, p.stderr[-400:])
    for name in TABLES:
        notes, header, rows = table(new / f"S.{name}.tsv")
        _, header_old, rows_old = table(old / f"S.{name}.tsv")
        check(f"{name}: the first note line states the reference", notes and notes[0] == STATEMENT,
              notes[0] if notes else "no note")
        check(f"{name}: the notes name the script and the rules table",
              any("call_gene_cnv.py" in n and "gene_cnv_rules.tsv, MD5 " in n for n in notes), str(notes[-1:]))
        check(f"{name}: the last two columns are those of the reference",
              header[-2:] == ["reference_kind", "reference_n"], str(header))
        check(f"{name}: every row says run-mates, 2",
              rows and all(r["reference_kind"] == "run-mates" and r["reference_n"] == "2" for r in rows))
        if name != "gene_cnv_segments":
            expected = ([] if name == "gene_cnv_uninformative"
                        else ["copies_expected", "depth_share_expected", "copies_expected_basis"])
            wanted = (header_old[:-1] + RUN_MATE_MEASURED + header_old[-1:] if name == "gene_cnv_uninformative"
                      else header_old + expected + (MEASURED if name == "gene_cnv" else []))
            check(f"{name}: the columns are the old ones, those of what was expected and measured, and the two "
                  "of the reference", header == wanted + ["reference_kind", "reference_n"], str(header))
            # No table of the sample's sex is given here: on the X chromosome
            # no copies are stated. The row of a region that is empty here
            # holds what was measured. Every other cell is as it was.

            def as_before(old_row, new_row, c):
                if c == "copy_number" and old_row["chrom"] == "chrX":
                    return NOT_STATED
                if old_row.get("call") == "HOMOZYGOUS_LOSS" and c in EMPTY_HERE:
                    return new_row[c]
                return old_row[c] or "none"

            check(f"{name}: as many rows as without the rules table", len(rows) == len(rows_old))
            same = [{c: as_before(r, n, c) for c in header_old} for r, n in zip(rows_old, rows)]
            check(f"{name}: the rows are those written without the rules table, but for the copies on X and "
                  "the measured cells of an empty region", [{c: r[c] for c in header_old} for r in rows] == same)
            if expected:
                check(f"{name}: an autosome is expected twice and read against the autosomal depth",
                      all((r["copies_expected"], r["depth_share_expected"], r["copies_expected_basis"]) ==
                          ("2", "1", "autosome") for r in rows if r["chrom"] != "chrX"))
                check(f"{name}: without a table of the sex nothing is expected on X, and the row says so",
                      all((r["copies_expected"], r["depth_share_expected"]) ==
                          ("not determined", "own level of the chromosome") and
                          r["copies_expected_basis"].startswith("no table of the sample's sex was given")
                          for r in rows if r["chrom"] == "chrX") and any(r["chrom"] == "chrX" for r in rows))
        q = subprocess.run([PYTHON, str(CELLS), "--table", str(new / f"S.{name}.tsv")],
                           capture_output=True, text=True)
        check(f"{name}: no empty cell", q.returncode == 0, q.stderr[-200:])

    # ---- 4. the per-bin table
    bins_path = new / "S.gene_cnv_bins.tsv.gz"
    notes, header, bins = table(bins_path)
    n_expected = sum((end - start) // 1000 for _, start, end in sim.PANEL.values())
    check("per-bin table: the first note line states the reference", notes[0] == STATEMENT, notes[0])
    check("per-bin table: one row per bin of every panel region", len(bins) == n_expected,
          f"{len(bins)} rows, {n_expected} bins")
    check("per-bin table: the columns",
          header == ["region", "chrom", "start", "end", "depth", "covered", "depth_over_autosomal_median",
                     "log2_own", "reference_value", "reference_used", "log2_reference_adjusted",
                     "run_mate_1", "run_mate_2", "reference_kind", "reference_n"], str(header))
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(bins_path)], capture_output=True, text=True)
    check("per-bin table: no empty cell", q.returncode == 0, q.stderr[-200:])
    check("per-bin table: no file name of a run-mate anywhere",
          not any("mate" in ln and ".bam" in ln for ln in notes) and "mate1" not in " ".join(header))
    auto = [r for r in bins if r["chrom"] != "chrX" and r["covered"] == "yes"]
    check("per-bin table: log2_own is the depth over the autosomal median, in log2",
          all(abs(float(r["log2_own"]) - math.log2(float(r["depth_over_autosomal_median"]))) < 0.001
              for r in auto))
    used = [r for r in auto if r["reference_used"] == "yes"]
    check("per-bin table: the reference value is the median of the run-mates",
          len(used) > 900 and all(abs(float(r["reference_value"])
                                       - (float(r["run_mate_1"]) + float(r["run_mate_2"])) / 2) < 0.0002
                                   for r in used))
    check("per-bin table: the adjusted value is the own value divided by the reference",
          all(abs(float(r["log2_reference_adjusted"])
                  - (float(r["log2_own"]) - math.log2(float(r["reference_value"])))) < 0.002 for r in used))
    inside = [float(r["log2_own"]) for r in bins if r["region"] == "SIMA"
              and loss_start <= int(r["start"]) < loss_end]
    beside = [float(r["log2_own"]) for r in bins if r["region"] == "SIMA"
              and not (loss_start - 5000 <= int(r["start"]) < loss_end + 5000)]
    drop = sum(inside) / len(inside) - sum(beside) / len(beside)
    check("per-bin table: the 51 bins of the loss read one copy below the rest of the region",
          len(inside) == 51 and -1.15 < drop < -0.85, f"{len(inside)} bins, {drop:.3f}")
    _, m_start, m_end = sim.LOSS_G_MATE
    mate_in = [r for r in bins if r["region"] == "SIMG" and m_start <= int(r["start"]) < m_end]
    lost = sum(float(r["run_mate_1"]) for r in mate_in) / len(mate_in)
    whole = sum(float(r["run_mate_2"]) for r in mate_in) / len(mate_in)
    check("per-bin table: the loss of a run-mate is in its column of values, and only there",
          0.4 < lost < 0.62 and 0.85 < whole < 1.15, f"{lost:.3f} {whole:.3f}")
    unenriched = [r for r in bins if r["region"] == "SIMU"]
    check("per-bin table: a region that was not enriched has its bins, not covered, without a reference value",
          len(unenriched) == 30 and all(r["covered"] == "no" and r["reference_used"] == "no"
                                        and r["reference_value"] == "not available" for r in unenriched))
    swapped = tmp / "swapped"
    run(paths, swapped, mates=("mate2", "mate1"), rules=RULES)
    check("the order of the run-mates on the command line changes no byte of the per-bin table",
          md5(swapped / "S.gene_cnv_bins.tsv.gz") == md5(bins_path))
    check("nor of the other tables",
          all(md5(swapped / f"S.{n}.tsv") == md5(new / f"S.{n}.tsv") for n in TABLES))

    # ---- 5. one run-mate, or none
    for mates, n in ((("mate2",), 1), ((), 0)):
        out = tmp / f"mates{n}"
        p = run(paths, out, mates=mates, rules=RULES)
        check(f"{n} run-mate(s): the step runs", p.returncode == 0, p.stderr[-300:])
        notes, header, rows = table(out / "S.gene_cnv.tsv")
        check(f"{n} run-mate(s): the tables say that there is no reference",
              notes[0].startswith(f"# reference: none; {n} run-mate(s) given and a reference value needs two")
              and all(r["reference_kind"] == "none" and r["reference_n"] == str(n) for r in rows), notes[0])
        notes, header, rows = table(out / "S.gene_cnv_bins.tsv.gz")
        check(f"{n} run-mate(s): the per-bin table has {n} column(s) of run-mates and no reference value",
              [c for c in header if c.startswith("run_mate_")] == [f"run_mate_{i + 1}" for i in range(n)]
              and all(r["reference_used"] == "no" and r["log2_reference_adjusted"] == r["log2_own"]
                      for r in rows))

    # ---- 6. what stops the step
    p = run(paths, tmp / "other", rules=RULES, extra=["--reference-kind", "panel-of-normals"])
    check("a reference that the pipeline does not build stops the step",
          p.returncode != 0 and "panel-of-normals" in p.stderr and "run-mates" in p.stderr, p.stderr[-200:])
    short = tmp / "short_rules.tsv"
    short.write_text("".join(ln for ln in RULES.read_text().splitlines(keepends=True)
                             if not ln.startswith("statement_run_mates\t")))
    p = run(paths, tmp / "short", rules=short)
    check("a rules table without the wording of the reference stops the step",
          p.returncode != 0 and "statement_run_mates" in p.stderr, p.stderr[-200:])
    p = run(paths, tmp / "other2", extra=["--reference-kind", "panel-of-normals"])
    check("without a rules table the kind of reference is not read", p.returncode == 0, p.stderr[-200:])

    # ---- 7. the readers of the tables
    header, rows = compare_tables.read(str(new / "S.gene_cnv.tsv"))
    header_old, rows_old = compare_tables.read(str(old / "S.gene_cnv.tsv"))
    check("the table comparison reads the header below the note lines",
          header[:len(header_old)] == header_old and len(rows) == len(rows_old), str(header[:3]))
    for label, source in (("with", new), ("without", old)):
        folder = tmp / f"dashboard_{label}" / "S" / "gene_cnv"
        folder.mkdir(parents=True)
        for name in TABLES:
            shutil.copy(source / f"S.{name}.tsv", folder)
        shown = dashboard.collect_sample_context(folder.parent, "now")["gene_cnv"]
        check(f"the dashboard reads the tables written {label} the rules table",
              [len(shown[k]) for k in ("chrom", "genes", "segments")] == [4, 11, 9 if label == "with" else 8]
              and shown["genes"][0]["region"] == "SIMA" and shown["segments"][0]["call"] == "LOSS",
              str({k: len(shown[k]) for k in ("chrom", "genes", "segments")}))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
