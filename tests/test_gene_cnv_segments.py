#!/usr/bin/env python3
"""
test_gene_cnv_segments.py

The table of segments of the gene-level copy number step when it is given a
rules table (bin/call_gene_cnv.py --rules-table, bin/gene_cnv_describe.py),
on the constructed alignments of tests/gene_cnv_sim.py.

  1. no segment is dropped for where its edges fall: the loss of 51 bins,
     which the step without a rules table drops, is a row, in the default
     view; every window that the scan accepts is a row
  2. what the exons say of a segment: the wording and both distances, for a
     segment that covers no exon, one with an edge near an exon boundary, one
     with both edges far from any, and a region without annotation
  3. the default view: a segment of an annotated region that covers no exon
     is outside it, stays in the table and says why; the rule is a row of the
     rules table
  4. a segment is called from its departure from the level of its own
     region: below that level it is a loss, whatever the reference adds to
     the region as a whole
"""

import os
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

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def run(paths, out, rules=None, extra=()):
    cmd = [PYTHON, str(SCRIPT), "--bam", str(paths["sample"]), "--panel-bed", str(paths["panel"]),
           "--sample", "S", "--out-prefix", str(out / "S"), "--gff", str(paths["gff"]),
           "--plot-genes", "none", "--reference-bam", str(paths["mate1"]),
           "--reference-bam", str(paths["mate2"])]
    if rules:
        cmd += ["--rules-table", str(rules)]
    return subprocess.run(cmd + list(extra), capture_output=True, text=True)


def table(path):
    lines = [ln.rstrip("\n") for ln in open(path)]
    body = [ln.split("\t") for ln in lines if not ln.startswith("# ")]
    return body[0], [dict(zip(body[0], r)) for r in body[1:]]


def overlapping(rows, region, start, end):
    return [r for r in rows if r["region"] == region and int(r["start"]) < end and start < int(r["end"])]


rules = describe.read_rules(RULES)

with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    paths = sim.write_run(tmp / "run")
    _, loss_start, loss_end = sim.LOSS_A

    # ---- 1. no segment is dropped for where its edges fall
    new, kept = tmp / "new", tmp / "kept"
    p = run(paths, new, rules=RULES)
    check("the step runs with a rules table", p.returncode == 0, p.stderr[-300:])
    check("with a rules table the step drops no segment for its edges",
          "dropped: edges did not align" not in p.stderr, p.stderr[-300:])
    header, rows = table(new / "S.gene_cnv_segments.tsv")
    check("the columns of the table of segments",
          header == describe.DESCRIBED_COLUMNS + ["reference_kind", "reference_n"], str(header))
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(new / "S.gene_cnv_segments.tsv")],
                       capture_output=True, text=True)
    check("no empty cell", q.returncode == 0, q.stderr[-200:])
    found = overlapping(rows, "SIMA", loss_start, loss_end)
    check("the loss of 51 bins is a row of the table", len(found) == 1 and found[0]["call"] == "LOSS",
          str(found))
    if found:
        f = found[0]
        check("it says what the exons say: it covers exons 3 to 4, neither edge near an exon boundary",
              f["exons"] == "3-4"
              and f["exon_support"] == "covers an exon; neither edge within 2,000 bp of an exon boundary",
              f"{f['exons']} / {f['exon_support']}")
        check("it gives both distances",
              f["edge_start_to_exon_bp"] == str(sim.EXONS_LONG[2][0] - int(f["start"]))
              and f["edge_end_to_exon_bp"] == str(int(f["end"]) - sim.EXONS_LONG[3][1]),
              f"{f['edge_start_to_exon_bp']} {f['edge_end_to_exon_bp']}")
        check("it is in the default view", f["default_view"] == "yes"
              and f["outside_default_view_because"] == "none", str(f))
    run(paths, kept, extra=["--keep-unsupported-segments"])
    _, rows_kept = table(kept / "S.gene_cnv_segments.tsv")
    same = ["region", "chrom", "start", "end", "n_bins", "span_bp", "median_log2"]
    check("every window that the scan accepts is a row",
          [[r[c] for c in same] for r in rows] == [[r[c] for c in same] for r in rows_kept]
          and len(rows) == 9, f"{len(rows)} rows, {len(rows_kept)} without the filter")
    check("every row: the departure is the level less the level of the region, and the call follows it",
          all(abs(float(r["departure_log2"]) - (float(r["median_log2"]) - float(r["region_level_log2"]))) < 0.0015
              and r["call"] == ("LOSS" if float(r["departure_log2"]) < 0 else "GAIN")
              and abs(float(r["copy_number"]) - 2 * 2 ** float(r["departure_log2"])) < 0.006 for r in rows))
    unannotated = [r for r in rows if r["region"] not in ("SIMA", "SIMD")]
    check("a region without annotation says so, has no distance, and is in the default view",
          unannotated and all(r["exon_support"] == "no exon annotation" and r["exons"] == "none"
                              and r["edge_start_to_exon_bp"] == "not applicable"
                              and r["edge_end_to_exon_bp"] == "not applicable"
                              and r["default_view"] == "yes" for r in unannotated))

# ---- 2. what the exons say of a segment
exons = [(1000, 1200, 1), (5000, 5300, 2), (9000, 9100, 3)]
check("a segment that covers no exon",
      describe.exon_reading(rules, exons, 2000, 4000, 500) == ("covers no exon", "800", "1000", "none", False))
check("a segment with an edge near an exon boundary",
      describe.exon_reading(rules, exons, 4800, 7000, 500)
      == ("covers an exon; an edge within 500 bp of an exon boundary", "200", "1700", "2", True))
check("a segment with both edges far from any exon boundary",
      describe.exon_reading(rules, exons, 3000, 7000, 500)
      == ("covers an exon; neither edge within 500 bp of an exon boundary", "1800", "1700", "2", True))
check("a segment over several exons names them as a range",
      describe.exon_reading(rules, exons, 900, 9050, 2000)[3] == "1-3")
check("a region without annotation",
      describe.exon_reading(rules, [], 3000, 7000, 500)
      == ("no exon annotation", "not applicable", "not applicable", "none", True))
check("exon numbers that do not follow one another", describe.exon_numbers([2, 5, 6, 9]) == "2,5-6,9")


# ---- 3. the default view
def scanner_of(windows):
    return lambda adjusted, positions, *settings: windows


def copies(level, purity):
    return 2.0 * 2.0 ** level


positions = list(range(0, 20000, 1000))
region = describe.Region("S", "SIMQ", "chr1", positions, [0.0] * 20, [0.0] * 20, exons)
scan = describe.Scan(5.0, 0.3, 4, 1000, 1.0, 500)
rows = describe.region_segments(rules, region, scan,
                                scanner_of([(2000, 3000, -0.9, 2), (4000, 6000, 0.6, 3), (0, 19000, 0.5, 20)]),
                                copies)
check("a window over the whole region is not a segment: it is the row of the region", len(rows) == 2,
      str(len(rows)))
check("a segment of an annotated region that covers no exon is outside the default view, with the reason",
      rows[0]["default_view"] == "no" and rows[0]["outside_default_view_because"] == "covers no exon"
      and rows[0]["call"] == "LOSS", str(rows[0]))
check("a segment that covers an exon is in it",
      rows[1]["default_view"] == "yes" and rows[1]["outside_default_view_because"] == "none"
      and rows[1]["exons"] == "2" and rows[1]["call"] == "GAIN", str(rows[1]))
with tempfile.TemporaryDirectory() as tmp_name:
    other = Path(tmp_name) / "rules.tsv"
    other.write_text(RULES.read_text().replace("default_view_exon_needed\tyes\t", "default_view_exon_needed\tno\t"))
    rows = describe.region_segments(describe.read_rules(other), region, scan,
                                    scanner_of([(2000, 3000, -0.9, 2)]), copies)
    check("the rule is a row of the rules table: with 'no' the same segment is in the default view",
          rows[0]["default_view"] == "yes", str(rows[0]))

# ---- 4. the call comes from the departure from the level of the region
# A region that reads 0.5 as a whole (a run-mate has lost the chromosome) with a window at 0.2:
# 0.3 below its region. Without a rules table that window was written "GAIN, 2.30 copies".
lifted = describe.Region("S", "SIMQ", "chr1", positions, [0.0] * 20, [0.5] * 20, exons)
rows = describe.region_segments(rules, lifted, scan, scanner_of([(4000, 6000, 0.2, 3)]), copies)
check("a window below the level of its region is a loss",
      rows[0]["call"] == "LOSS" and rows[0]["departure_log2"] == "-0.300"
      and rows[0]["region_level_log2"] == "0.500" and rows[0]["median_log2"] == "0.200"
      and rows[0]["copy_number"] == "1.62", str(rows[0]))
rows = describe.region_segments(rules, lifted, scan, scanner_of([(4000, 6000, 0.9, 3)]), copies)
check("a window above it is a gain, with the copies of its departure",
      rows[0]["call"] == "GAIN" and rows[0]["departure_log2"] == "0.400" and rows[0]["copy_number"] == "2.64",
      str(rows[0]))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
