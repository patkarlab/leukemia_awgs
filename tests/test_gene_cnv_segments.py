#!/usr/bin/env python3
"""
test_gene_cnv_segments.py

The table of segments of the gene-level copy number step when it is given a
rules table (bin/call_gene_cnv.py --rules-table, bin/gene_cnv_describe.py),
on the constructed alignments of tests/gene_cnv_sim.py.

  1. no segment is dropped for where its edges fall: the loss of 51 bins,
     which the step without a rules table drops, is a row, in the default
     view
  2. what the exons say of a segment: the wording and both distances, for a
     segment that covers no exon, one with an edge near an exon boundary, one
     with both edges far from any, and a region without annotation
  3. the default view: a segment of an annotated region that covers no exon
     is outside it, stays in the table and says why; the rule is a row of the
     rules table
  4. a segment is called from its departure from the level of its own
     region: below that level it is a loss, whatever the reference adds to
     the region as a whole
  5. the edges of a segment are fitted: the scan of the module is the scan
     of the step, window for window; a loss of 51 bins comes back at its own
     edges and not as a window of 50 or of 100; a gain of five bins stays as
     it was; a loss of a run-mate shows inverted inside its own interval
  6. the levels of a fitted interval: a loss with a deeper loss inside it is
     three rows, each at its own level; two losses with unchanged bins
     between them are two rows; a part that is no segment by the conditions
     of the scan is not a row; the limits are rows of the rules table
  7. what the sample's own depth and each run-mate's own depth read over a
     segment: a change that the sample's own depth shows; the mirror of a
     change in a run-mate, which stays in the table with that name and is
     outside the default view; a segment that neither shows; the share of
     covered bins; every limit and every wording a row of the rules table
  8. exons are numbered on a named transcript: the one that the table of
     reference transcripts names for the gene, and not the longest of the
     annotation; every segment names gene, transcript and what made it the
     choice; a gene without a named transcript keeps the longest, which is
     the choice of the step without a rules table, and says so
"""

import gzip
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "bin"))
import gene_cnv_sim as sim  # noqa: E402
import gene_cnv_describe as describe  # noqa: E402
import call_gene_cnv as step  # noqa: E402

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
    check("the constructed sample has nine segments", len(rows) == 9, str(len(rows)))

    # ---- 5. the edges are fitted (on the constructed alignments)
    if found:
        f = found[0]
        check("the loss of 51 bins comes back within two bins at each end",
              abs(int(f["start"]) - loss_start) <= 2000 and abs(int(f["end"]) - loss_end) <= 2000,
              f"{f['start']}-{f['end']}")
        check("the row says which window the scan had found: one of its fixed sizes, not 51 bins",
              (int(f["scan_end"]) - int(f["scan_start"])) // 1000 in (50, 100)
              and (int(f["fitted_start"]), int(f["fitted_end"])) == (int(f["start"]), int(f["end"]))
              and f["levels_in_fitted_interval"] == "1", str(f))
    for label, (_, g_start, g_end), region_name in (("two copies", sim.GAIN_D, "SIMD"),
                                                    ("one copy", sim.GAIN_I, "SIMI")):
        hit = overlapping(rows, region_name, g_start, g_end)
        check(f"the gain of five bins ({label}) is as the scan found it",
              len(hit) == 1 and hit[0]["call"] == "GAIN"
              and (int(hit[0]["start"]), int(hit[0]["end"])) == (g_start, g_end)
              and (int(hit[0]["scan_start"]), int(hit[0]["scan_end"])) == (g_start, g_end), str(hit))
    _, m_start, m_end = sim.LOSS_G_MATE
    mirror = overlapping(rows, "SIMG", m_start, m_end)
    check("the loss of a run-mate shows inverted, inside its own interval and wider than the window of the scan",
          len(mirror) == 1 and mirror[0]["call"] == "GAIN"
          and m_start - 2000 <= int(mirror[0]["start"]) and int(mirror[0]["end"]) <= m_end + 2000
          and int(mirror[0]["n_bins"]) > (int(mirror[0]["scan_end"]) - int(mirror[0]["scan_start"])) // 1000,
          str(mirror))
    check("every row is a segment by the two conditions of the scan, and says so in z and departure_log2",
          all(float(r["z"]) >= 4.95 and abs(float(r["departure_log2"])) >= 0.2995 for r in rows),
          str([(r["z"], r["departure_log2"]) for r in rows]))
    check("every row lies in its fitted interval, which meets the window of the scan",
          all(int(r["fitted_start"]) <= int(r["start"]) < int(r["end"]) <= int(r["fitted_end"])
              and int(r["fitted_start"]) < int(r["scan_end"]) and int(r["scan_start"]) < int(r["fitted_end"])
              and int(r["n_bins"]) * 1000 == int(r["span_bp"]) == int(r["end"]) - int(r["start"]) for r in rows))
    check("no two rows of a region overlap",
          all(not (a is not b and a["region"] == b["region"] and int(a["start"]) < int(b["end"])
                   and int(b["start"]) < int(a["end"])) for a in rows for b in rows))
    # The scan of the module against the scan of the step, on every region of the constructed sample.
    by_region = {}
    with gzip.open(new / "S.gene_cnv_bins.tsv.gz", "rt") as fh:
        lines = [ln.rstrip("\n").split("\t") for ln in fh if not ln.startswith("# ")]
    for cells in lines[1:]:
        r = dict(zip(lines[0], cells))
        by_region.setdefault(r["region"], []).append((int(r["start"]), float(r["log2_reference_adjusted"])))
    settings = describe.Scan(5.0, 0.3, 4, 1000, 1.0, 2000)
    same, n_windows = True, 0
    for name, values in by_region.items():
        pos = np.array([v[0] for v in sorted(values)])
        adj = np.array([v[1] for v in sorted(values)])
        ours = describe.scanned_windows(adj, pos, settings)
        theirs = step.segment(adj, pos, 5.0, 0.3, 4, 1000)
        n_windows += len(theirs)
        same = same and len(ours) == len(theirs) and all(
            a[:2] == b[:2] and a[3] == b[3] and abs(a[2] - b[2]) < 1e-9 for a, b in zip(ours, theirs))
    check("the scan of the module is the scan of the step, window for window, on the constructed sample",
          same and n_windows >= 9, str(n_windows))

    # ---- 7. own depth and the run-mates (on the constructed alignments)
    SHOWN, MIRROR, NEITHER = ("shown by the sample's own depth", "mirror of a change in a run-mate",
                              "not shown by the sample's own depth")
    real = found + overlapping(rows, "SIMD", *sim.GAIN_D[1:]) + overlapping(rows, "SIMI", *sim.GAIN_I[1:])
    check("the three changes of the sample are shown by its own depth and are in the default view",
          len(real) == 3 and all(r["own_depth_reading"] == SHOWN and r["default_view"] == "yes" for r in real),
          str([(r["region"], r["own_depth_reading"], r["default_view"]) for r in real]))
    if mirror:
        m = mirror[0]
        mates = [float(x) for x in m["run_mate_departures_log2"].split(";")]
        check("the loss of a run-mate is named the mirror of a change in a run-mate",
              m["own_depth_reading"] == MIRROR and abs(float(m["own_departure_log2"])) < 0.3
              and len(mates) == 2 and min(mates) < -0.8 and abs(max(mates)) < 0.3, str(m))
        check("the mirror row stays in the table, outside the default view, and says why",
              m["default_view"] == "no" and m["outside_default_view_because"] == MIRROR, str(m))
    check("no other row of the sample is a mirror, and every row has one of the three readings",
          sum(r["own_depth_reading"] == MIRROR for r in rows) == 1
          and all(r["own_depth_reading"] in (SHOWN, MIRROR, NEITHER) for r in rows))
    check("every bin of every row has cover, in the sample and in both run-mates",
          all(r["covered_share"] == "1.000" and r["covered_share_lowest_run_mate"] == "1.000" for r in rows))
    check("the log of the step counts the readings",
          "9 segment(s); 3 in the default view; 3 shown by the sample's own depth; "
          "1 mirror of a change in a run-mate; 5 not shown by the sample's own depth" in p.stderr, p.stderr[-400:])
    swapped = tmp / "swapped"
    cmd = [PYTHON, str(SCRIPT), "--bam", str(paths["sample"]), "--panel-bed", str(paths["panel"]),
           "--sample", "S", "--out-prefix", str(swapped / "S"), "--gff", str(paths["gff"]),
           "--plot-genes", "none", "--reference-bam", str(paths["mate2"]),
           "--reference-bam", str(paths["mate1"]), "--rules-table", str(RULES)]
    subprocess.run(cmd, capture_output=True, text=True)
    check("the order of the run-mates on the command line changes no byte of the table of segments",
          (swapped / "S.gene_cnv_segments.tsv").read_bytes() == (new / "S.gene_cnv_segments.tsv").read_bytes())

    # ---- 8. exons on a named transcript (on the constructed alignments)
    LONGEST = "longest transcript of the annotation, no table of reference transcripts was given"
    if found:
        f = found[0]
        check("without a table of reference transcripts the exons are those of the longest transcript, and the row says so",
              (f["transcript_gene"], f["transcript"], f["transcript_basis"], f["exons"])
              == ("SIMA", "XM_000001.1", LONGEST, "3-4"), str(f))
    plain = [r for r in rows if r["region"] not in ("SIMA", "SIMD")]
    check("a region without annotation names no gene and no transcript",
          plain and all((r["transcript_gene"], r["transcript"], r["transcript_basis"])
                        == ("none", "none", "no exon annotation") for r in plain))
    names = tmp / "transcripts.tsv"
    names.write_text("# constructed\ngene\ttranscript\ttag\tnote\n"
                     "SIMA\tNM_000001.2\tMANE Select\tone record\n"
                     "SIMB\tnone\tnone\tno record\n"
                     "SIMD\tNM_000009.9\tMANE Select\tone record\n")
    named = tmp / "named"
    q = run(paths, named, rules=RULES, extra=["--reference-transcripts", str(names), "--plot-genes", "SIMA"])
    check("the step runs with a table of reference transcripts", q.returncode == 0, q.stderr[-300:])
    header_n, rows_n = table(named / "S.gene_cnv_segments.tsv")
    loss = overlapping(rows_n, "SIMA", loss_start, loss_end)
    check("with the table the loss is named on the reference transcript: its exons 2 to 3",
          len(loss) == 1 and (loss[0]["transcript_gene"], loss[0]["transcript"], loss[0]["transcript_basis"],
                              loss[0]["exons"]) == ("SIMA", "NM_000001.2", "MANE Select", "2-3"), str(loss))
    if loss:
        check("the distances are those to the exons of that transcript",
              loss[0]["edge_start_to_exon_bp"] == str(min(abs(int(loss[0]["start"]) - x)
                                                          for e in sim.EXONS_SHORT for x in e))
              and loss[0]["edge_end_to_exon_bp"] == str(min(abs(int(loss[0]["end"]) - x)
                                                        for e in sim.EXONS_SHORT for x in e)), str(loss[0]))
    other_gene = [r for r in rows_n if r["region"] == "SIMD"]
    check("a gene whose named transcript the annotation does not hold keeps the longest and says which was named",
          other_gene and all(r["transcript"] == "NM_000002.1" and r["transcript_basis"]
                             == "longest transcript of the annotation, the reference transcript NM_000009.9 is not in it"
                             for r in other_gene), str(other_gene[:1]))
    same_but = [c for c in header if c not in ("transcript", "transcript_basis", "exons", "exon_support",
                                               "edge_start_to_exon_bp", "edge_end_to_exon_bp", "default_view",
                                               "outside_default_view_because")]
    check("the table of reference transcripts changes nothing but what the exons say",
          [[r[c] for c in same_but] for r in rows_n] == [[r[c] for c in same_but] for r in rows])
    head_n = [ln for ln in open(named / "S.gene_cnv_segments.tsv") if ln.startswith("# ")]
    head_0 = [ln for ln in open(new / "S.gene_cnv_segments.tsv") if ln.startswith("# ")]
    check("the head of the table names the table of reference transcripts, or says that there was none",
          any("exons numbered on the transcripts of transcripts.tsv, MD5 " in ln for ln in head_n)
          and any("no table of reference transcripts" in ln for ln in head_0), str(head_n[-2:]))
    plots = list((named / "S.gene_cnv_plots").glob("*.png"))
    check("the plot of the region is drawn", len(plots) == 1 and plots[0].stat().st_size > 10000, str(plots))
    q = run(paths, tmp / "missing", rules=RULES, extra=["--reference-transcripts", str(tmp / "absent.tsv")])
    check("a table of reference transcripts that does not exist stops the step", q.returncode != 0, q.stderr[-200:])
    check("every row: the departure is the level less the level of the region, and the call follows it",
          all(abs(float(r["departure_log2"]) - (float(r["median_log2"]) - float(r["region_level_log2"]))) < 0.0015
              and r["call"] == ("LOSS" if float(r["departure_log2"]) < 0 else "GAIN")
              and abs(float(r["copy_number"]) - 2 * 2 ** float(r["departure_log2"])) < 0.006 for r in rows))
    unannotated = [r for r in rows if r["region"] not in ("SIMA", "SIMD")]
    check("a region without annotation says so, has no distance, and is not held to the rule of the exons",
          unannotated and all(r["exon_support"] == "no exon annotation" and r["exons"] == "none"
                              and r["edge_start_to_exon_bp"] == "not applicable"
                              and r["edge_end_to_exon_bp"] == "not applicable"
                              and "covers no exon" not in r["outside_default_view_because"]
                              for r in unannotated)
          and any(r["default_view"] == "yes" for r in unannotated))

# ---- 2. what the exons say of a segment
def on(exon_list, gene="SIMQ", accession="NM_000009.1"):
    """These exons as the transcript of a gene."""
    return [describe.Transcript(gene, accession, "MANE Select", exon_list)] if exon_list else []


exons = [(1000, 1200, 1), (5000, 5300, 2), (9000, 9100, 3)]
check("a segment that covers no exon",
      describe.exon_reading(rules, on(exons), 2000, 4000, 500) == ("covers no exon", "800", "1000", "none", False))
check("a segment with an edge near an exon boundary",
      describe.exon_reading(rules, on(exons), 4800, 7000, 500)
      == ("covers an exon; an edge within 500 bp of an exon boundary", "200", "1700", "2", True))
check("a segment with both edges far from any exon boundary",
      describe.exon_reading(rules, on(exons), 3000, 7000, 500)
      == ("covers an exon; neither edge within 500 bp of an exon boundary", "1800", "1700", "2", True))
check("a segment over several exons names them as a range",
      describe.exon_reading(rules, on(exons), 900, 9050, 2000)[3] == "1-3")
two = on(exons) + on([(6000, 6500, 1), (8000, 8200, 2)], "SIMR", "NM_000010.2")
check("a region of two genes: one entry of exon numbers per transcript, in their order",
      describe.exon_reading(rules, two, 4800, 7000, 500)
      == ("covers an exon; an edge within 500 bp of an exon boundary", "200", "500", "2;1", True)
      and describe.exon_reading(rules, two, 8900, 9500, 500)[3] == "3;none"
      and describe.exon_reading(rules, two, 2000, 4000, 500)[3:] == ("none;none", False))
check("a region without annotation",
      describe.exon_reading(rules, [], 3000, 7000, 500)
      == ("no exon annotation", "not applicable", "not applicable", "none", True))
check("exon numbers that do not follow one another", describe.exon_numbers([2, 5, 6, 9]) == "2,5-6,9")


# ---- 3. the default view
def copies(level, purity):
    return 2.0 * 2.0 ** level


def region_of(values, exon_list, name="SIMQ"):
    """A region of 1 kb bins with these reference-adjusted values."""
    values = np.asarray(values, dtype=float)
    return describe.Region("S", name, "chr1", np.arange(len(values)) * 1000, values.copy(), values,
                           on(exon_list, name))


def stepped(n, changes, level=0.0):
    """n bins at one level, with (first bin, last bin, value) put in. The bins do not vary, so the
    scan takes its spread for a flat region and every number below can be worked out by hand."""
    values = np.full(n, level)
    for first, last, value in changes:
        values[first:last + 1] = value
    return values


exons = [(1000, 1200, 1), (15000, 15300, 2), (30000, 30100, 3)]
scan = describe.Scan(5.0, 0.3, 4, 1000, 1.0, 500)
# Four bins at -0.9 where no exon is (z 7.2), five bins at 0.6 over exon 2 (z 5.4).
region = region_of(stepped(40, [(4, 7, -0.9), (13, 17, 0.6)]), exons)
rows = describe.region_segments(rules, region, scan, copies)
check("two changes in a region are two segments, at their own edges",
      [(r["start"], r["end"], r["call"]) for r in rows] == [(4000, 8000, "LOSS"), (13000, 18000, "GAIN")],
      str([(r["start"], r["end"], r["call"]) for r in rows]))
if len(rows) == 2:
    check("a segment of an annotated region that covers no exon is outside the default view, with the reason",
          rows[0]["default_view"] == "no" and rows[0]["outside_default_view_because"] == "covers no exon"
          and rows[0]["exons"] == "none", str(rows[0]))
    check("a segment that covers an exon is in it",
          rows[1]["default_view"] == "yes" and rows[1]["outside_default_view_because"] == "none"
          and rows[1]["exons"] == "2", str(rows[1]))
# A region of four bins whose mean lies away from its median: the window is the whole region.
whole = describe.region_segments(rules, region_of([1.0, 1.0, 1.0, -3.0], exons), scan, copies)
check("a window over the whole region is not a segment: it is the row of the region", whole == [], str(whole))
with tempfile.TemporaryDirectory() as tmp_name:
    other = Path(tmp_name) / "rules.tsv"
    other.write_text(RULES.read_text().replace("default_view_exon_needed\tyes\t", "default_view_exon_needed\tno\t"))
    rows = describe.region_segments(describe.read_rules(other), region, scan, copies)
    check("the rule is a row of the rules table: with 'no' the same segment is in the default view",
          rows[0]["default_view"] == "yes" and rows[0]["exons"] == "none", str(rows[0]))

# ---- 4. the call comes from the departure from the level of the region
# A region that reads 0.5 as a whole (a run-mate has lost the chromosome) with twenty bins at 0.19:
# 0.31 below its region. Without a rules table such a window was written "GAIN, 2.28 copies".
rows = describe.region_segments(rules, region_of(stepped(60, [(20, 39, 0.19)], level=0.5), exons), scan, copies)
check("a window below the level of its region is a loss",
      len(rows) == 1 and rows[0]["call"] == "LOSS" and rows[0]["departure_log2"] == "-0.310"
      and rows[0]["region_level_log2"] == "0.500" and rows[0]["median_log2"] == "0.190"
      and rows[0]["copy_number"] == "1.61" and rows[0]["z"] == "5.5", str(rows))
rows = describe.region_segments(rules, region_of(stepped(60, [(20, 39, 0.9)], level=0.5), exons), scan, copies)
check("a window above it is a gain, with the copies of its departure",
      len(rows) == 1 and rows[0]["call"] == "GAIN" and rows[0]["departure_log2"] == "0.400"
      and rows[0]["copy_number"] == "2.64", str(rows))

# ---- 5. the edges are fitted (on arrays)
rng = np.random.default_rng(20261223)
noisy = rng.normal(0.0, 0.2, 400)
noisy[120:171] -= 0.8                    # 51 bins, 120,000 to 171,000
region = region_of(noisy, [])
windows = describe.scanned_windows(region.adjusted, region.positions, scan)
check("the scan alone gives the loss of 51 bins as a window of one of its fixed sizes",
      any(w[3] in (50, 100) and w[0] < 171000 and 120000 <= w[1] for w in windows), str(windows))
rows = [r for r in describe.region_segments(rules, region, scan, copies)
        if r["start"] < 171000 and 120000 < r["end"]]
check("the fit gives it back within two bins at each end, as one row",
      len(rows) == 1 and abs(rows[0]["start"] - 120000) <= 2000 and abs(rows[0]["end"] - 171000) <= 2000
      and rows[0]["levels_in_fitted_interval"] == 1, str(rows))
same, n_windows = True, 0
for seed in range(40):
    r2 = np.random.default_rng(seed)
    values = r2.normal(0.0, 0.25, int(r2.integers(3, 500)))
    for _ in range(int(r2.integers(0, 4))):
        first = int(r2.integers(0, len(values)))
        values[first:first + int(r2.integers(2, 120))] += float(r2.choice([-1.0, -0.5, 0.58, 1.0]))
    pos = np.arange(len(values)) * 1000
    ours = describe.scanned_windows(values, pos, scan)
    theirs = step.segment(values, pos, 5.0, 0.3, 4, 1000)
    n_windows += len(theirs)
    same = same and len(ours) == len(theirs) and all(
        a[:2] == b[:2] and a[3] == b[3] and abs(a[2] - b[2]) < 1e-9 for a, b in zip(ours, theirs))
check("the scan of the module is the scan of the step on forty arrays with changes put in",
      same and n_windows > 40, str(n_windows))

# ---- 6. the levels of a fitted interval
# Sixty bins at -0.45 with twenty bins at -1.1 inside them.
nested = region_of(stepped(300, [(100, 159, -0.45), (120, 139, -1.1)]), [])
rows = describe.region_segments(rules, nested, scan, copies)
check("a loss with a deeper loss inside it is three rows, each at its own level",
      [(r["start"], r["end"], r["departure_log2"]) for r in rows]
      == [(100000, 120000, "-0.450"), (120000, 140000, "-1.100"), (140000, 160000, "-0.450")],
      str([(r["start"], r["end"], r["departure_log2"]) for r in rows]))
check("the three rows name the same fitted interval and say that it holds three levels",
      all((r["fitted_start"], r["fitted_end"], r["levels_in_fitted_interval"]) == (100000, 160000, 3)
          for r in rows) and len({(r["scan_start"], r["scan_end"]) for r in rows}) == 1, str(rows))
# Two losses of twenty bins with six unchanged bins between them: the scan takes them in one window.
apart = region_of(stepped(300, [(100, 119, -1.0), (126, 145, -1.0)]), [])
rows = describe.region_segments(rules, apart, scan, copies)
check("two losses with unchanged bins between them are two rows; the bins between are no row",
      [(r["start"], r["end"], r["departure_log2"], r["levels_in_fitted_interval"]) for r in rows]
      == [(100000, 120000, "-1.000", 3), (126000, 146000, "-1.000", 3)], str(rows))
with tempfile.TemporaryDirectory() as tmp_name:
    other = Path(tmp_name) / "rules.tsv"
    other.write_text(RULES.read_text().replace("levels_max_depth\t6\t", "levels_max_depth\t0\t"))
    rows = describe.region_segments(describe.read_rules(other), nested, scan, copies)
    check("the depth of the levels is a row of the rules table: with 0 the fitted interval is one row",
          [(r["start"], r["end"], r["levels_in_fitted_interval"]) for r in rows] == [(100000, 160000, 1)],
          str(rows))
    other.write_text(RULES.read_text().replace("fit_span_windows\t1\t", "fit_span_windows\t0\t"))
    rows = [r for r in describe.region_segments(describe.read_rules(other), region, scan, copies)
            if r["start"] < 171000 and 120000 < r["end"]]
    check("the reach of the fit is a row of the rules table: with 0 no edge moves outwards",
          rows and all(r["scan_start"] <= r["start"] and r["end"] <= r["scan_end"] for r in rows), str(rows))
    for key in ("fit_span_windows", "levels_max_depth"):
        other.write_text("".join(ln for ln in RULES.read_text().splitlines(keepends=True)
                                 if not ln.startswith(key + "\t")))
        p = subprocess.run([PYTHON, "-c",
                            "import sys; sys.path.insert(0, sys.argv[1]); import numpy as np\n"
                            "import gene_cnv_describe as d\n"
                            "r = d.Region('S', 'SIMQ', 'chr1', np.arange(40) * 1000, np.zeros(40), np.zeros(40), [])\n"
                            "d.region_segments(d.read_rules(sys.argv[2]), r, d.Scan(5, 0.3, 4, 1000, 1, 500), None)",
                            str(REPO / "bin"), str(other)], capture_output=True, text=True)
        check(f"without the row {key} the step stops and names it",
              p.returncode != 0 and key in p.stderr, p.stderr[-200:])

# ---- 7. own depth and the run-mates (on arrays)
SHOWN, MIRROR, NEITHER = ("shown by the sample's own depth", "mirror of a change in a run-mate",
                          "not shown by the sample's own depth")
flat = np.zeros(60)
gain = stepped(60, [(20, 39, 0.415)])        # what a loss of one copy in one of two run-mates leaves
lost = stepped(60, [(20, 39, -1.0)])


def read(rule_table, own, mates, covered=None, mates_covered=None, adjusted=gain):
    region_ = describe.Region("S", "SIMQ", "chr1", np.arange(60) * 1000, own, adjusted, [], covered, mates,
                              [np.ones(60, dtype=bool)] * len(mates) if mates_covered is None else mates_covered)
    got = describe.region_segments(rule_table, region_, scan, copies)
    return got[0] if len(got) == 1 else {"rows": len(got)}


r = read(rules, flat, [lost, flat])
check("own depth flat and a run-mate lower over the same bins: the mirror of a change in a run-mate",
      r.get("own_depth_reading") == MIRROR and r["own_departure_log2"] == "0.000" and r["own_z"] == "0.0"
      and r["run_mate_departures_log2"] == "-1.000;0.000" and r["run_mate_z"] == "17.9;0.0"
      and r["default_view"] == "no" and r["outside_default_view_because"] == MIRROR, str(r))
r = read(rules, gain, [flat, flat])
check("own depth shows the gain: shown by the sample's own depth, in the default view",
      r.get("own_depth_reading") == SHOWN and r["own_departure_log2"] == "0.415" and r["own_z"] == "7.4"
      and r["default_view"] == "yes" and r["outside_default_view_because"] == "none", str(r))
r = read(rules, gain, [lost, flat])
check("own depth shows it and a run-mate shows the other way: the sample's own depth decides",
      r.get("own_depth_reading") == SHOWN and r["default_view"] == "yes", str(r))
r = read(rules, flat, [flat, flat])
check("neither own depth nor a run-mate shows it: not shown by the sample's own depth, outside the default view",
      r.get("own_depth_reading") == NEITHER and r["default_view"] == "no"
      and r["outside_default_view_because"] == NEITHER, str(r))
r = read(rules, flat, [gain, flat])
check("a run-mate that departs the same way as the segment is no mirror",
      r.get("own_depth_reading") == NEITHER, str(r))
r = read(rules, stepped(60, [(20, 39, 0.29)]), [stepped(60, [(20, 39, -0.29)]), flat])
check("below either limit of the effect it is neither", r.get("own_depth_reading") == NEITHER, str(r))
r = read(rules, gain, [])
check("without a run-mate the cells of the run-mates say that they do not apply",
      r.get("run_mate_departures_log2") == "not applicable" and r["run_mate_z"] == "not applicable"
      and r["covered_share_lowest_run_mate"] == "not applicable" and r["own_depth_reading"] == SHOWN, str(r))
r = read(rules, flat, [np.full(60, np.nan), lost])
check("a run-mate without a value there is not assessed; the other still names the mirror",
      r.get("run_mate_departures_log2") == "not assessed;-1.000" and r["run_mate_z"] == "not assessed;17.9"
      and r["own_depth_reading"] == MIRROR, str(r))
holes = np.ones(60, dtype=bool)
holes[25] = False
r = read(rules, gain, [flat, flat], covered=holes)
check("a bin without cover in the sample: the share says so and the row is outside the default view",
      r.get("covered_share") == "0.950" and r["covered_share_lowest_run_mate"] == "1.000"
      and r["default_view"] == "no"
      and r["outside_default_view_because"] == "a bin without cover in the sample or in a run-mate", str(r))
r = read(rules, gain, [flat, flat], mates_covered=[np.ones(60, dtype=bool), holes & (np.arange(60) != 30)])
check("bins without cover in a run-mate: the lowest share among the run-mates, and outside the default view",
      r.get("covered_share") == "1.000" and r["covered_share_lowest_run_mate"] == "0.900"
      and r["default_view"] == "no", str(r))
r = read(rules, flat, [lost, flat], covered=holes)
check("a row outside the default view for two reasons gives both",
      r.get("outside_default_view_because")
      == MIRROR + "; a bin without cover in the sample or in a run-mate", str(r))
# A loss without reads over bins that a run-mate can read is a finding; one that nobody can read is held back.
HELD, NO_READS = "a bin without cover in the sample or in a run-mate", "no reads: both copies lost?"
gone, every = stepped(60, [(20, 39, -6.0)]), np.ones(60, dtype=bool)
hole = every.copy()
hole[20:40] = False
r = read(rules, gone, [flat, flat], covered=hole, adjusted=gone)
check("no reads here, the usual depth in the run-mates: in the default view, and the row says what it may be",
      r.get("no_reads") == NO_READS and r["covered_share"] == "0.000" and r["default_view"] == "yes", str(r))
r = read(rules, gone, [gone, flat], covered=hole, mates_covered=[hole, every], adjusted=gone)
check("one run-mate that can read the place is enough", r.get("no_reads") == NO_READS and r["default_view"] == "yes", str(r))
r = read(rules, gone, [gone, gone], covered=hole, mates_covered=[hole, hole], adjusted=gone)
check("no reads in any run-mate either: held back as before, and not named a loss of both copies",
      r.get("no_reads") == "none" and r["outside_default_view_because"] == HELD, str(r))
r = read(rules, gone, [], covered=hole, adjusted=gone)
check("without a run-mate nobody says that the place can be read: held back", r.get("no_reads") == "none" and r["default_view"] == "no", str(r))
r = read(rules, lost, [flat, flat], covered=holes, adjusted=lost)
check("one empty bin in a longer loss does not make it a loss of both copies, and holds it back as before",
      r.get("no_reads") == "none" and r["outside_default_view_because"] == HELD, str(r))
r = read(rules, lost, [flat, flat], adjusted=lost)
check("half the reads are not no reads", r.get("no_reads") == "none" and r["default_view"] == "yes", str(r))
with tempfile.TemporaryDirectory() as tmp_name:
    other = Path(tmp_name) / "rules.tsv"

    def one_copy(level):
        v = stepped(60, [(20, 39, level)], level=-1.0)
        m = describe.Region("S", "SIMQ", "chrX", np.arange(60) * 1000, v, v, [], v > -2.0, [flat], [every], "1")
        return describe.region_segments(rules, m, scan, copies)[0]

    r = one_copy(-6.0)
    check("where one copy is expected the words say so", r["no_reads"] == "no reads: the only copy lost?" and r["default_view"] == "yes", str(r))
    check("and the limit is that share of one copy", one_copy(-2.5)["no_reads"] == "none", str(one_copy(-2.5)))

    def changed(key, old, value):
        text = RULES.read_text()
        assert text.count(f"{key}\t{old}\t") == 1, key
        other.write_text(text.replace(f"{key}\t{old}\t", f"{key}\t{value}\t"))
        return describe.read_rules(other)

    r = read(changed("default_view_own_depth_needed", "yes", "no"), flat, [lost, flat])
    check("whether own depth is needed is a row of the rules table: with 'no' the mirror keeps its name "
          "and is in the default view",
          r.get("own_depth_reading") == MIRROR and r["default_view"] == "yes", str(r))
    r = read(changed("default_view_min_covered_share", "1", "0.9"), gain, [flat, flat], covered=holes)
    check("the share of covered bins is a row of the rules table", r.get("default_view") == "yes", str(r))
    r = read(changed("no_reads_min_samples", "1", "2"), gone, [gone, flat], covered=hole, mates_covered=[hole, every], adjusted=gone)
    check("how many run-mates have to read the place is a row of the rules table", r.get("default_view") == "no", str(r))
    r = read(changed("default_view_min_z", "5", "8"), gain, [flat, flat])
    check("the smallest z of the default view is a row of the rules table, and the row says which limit it missed",
          r.get("z") == "7.4" and r["default_view"] == "no" and r["outside_default_view_because"] == "z below 8",
          str(r))
    r = read(changed("own_shows_min_log2", "0.3", "0.5"), gain, [flat, flat])
    check("the limits of the reading are rows of the rules table: at 0.5 a gain of 0.415 is not shown",
          r.get("own_depth_reading") == NEITHER, str(r))
    r = read(changed("mate_shows_min_z", "5", "20"), flat, [lost, flat])
    check("at a z of 20 for a run-mate the same row is no mirror", r.get("own_depth_reading") == NEITHER, str(r))

# The values of the run-mates as the step hands them over.
bins_a = {("chr1", p): d for p, d in zip(range(0, 6000, 1000), (40.0, 40.0, 20.0, 0.0, 9.0, 40.0))}
bins_b = {("chr1", 0): 30.0}
values, covered_ = describe.run_mate_values([bins_a, bins_b, bins_a], [40.0, 30.0, 0.0], "chr1",
                                            np.arange(6) * 1000, 0.25)
check("a run-mate's values: log2 of depth over its autosomal median, with the floor of the step for no depth",
      np.allclose(values[0], [0.0, 0.0, -1.0, np.log2(0.01 / 40.0), np.log2(9.0 / 40.0), 0.0])
      and list(covered_[0]) == [True, True, True, False, False, True], str(values[0]))
check("a bin that a run-mate does not hold has no value and no cover",
      values[1][0] == 0.0 and np.all(np.isnan(values[1][1:])) and list(covered_[1]) == [True] + [False] * 5)
check("a run-mate without an autosomal median has no value and no cover",
      np.all(np.isnan(values[2])) and not covered_[2].any())
check("the reading of a depth: mean of the bins against the median of the region, and its z",
      describe.depth_reading(lost, 20, 39) == (-1.0, 1.0 * np.sqrt(20) / 0.25)
      and describe.depth_reading(np.full(60, np.nan), 20, 39) is None)

# ---- 8. exons on a named transcript (on a constructed annotation)
def gff_lines(gene, record, accession, exon_list, strand="+", with_id=True):
    extra = f";transcript_id={accession}" if with_id else ""
    out = [("chrN", "sim", "mRNA", exon_list[0][0] + 1, exon_list[-1][1], ".", strand, ".",
            f"ID={record};gene={gene}{extra}")]
    out += [("chrN", "sim", "exon", a + 1, b, ".", strand, ".", f"Parent={record};gene={gene}") for a, b in exon_list]
    return ["\t".join(str(x) for x in row) for row in out]


with tempfile.TemporaryDirectory() as tmp_name:
    gff = Path(tmp_name) / "annotation.gff"
    lines = ["##gff-version 3"]
    # GA: a predicted transcript of five exons before the named one of three.
    lines += gff_lines("GA", "rna-XM_1.1", "XM_1.1", [(100, 300), (1000, 1400), (2000, 2500), (3000, 3600), (4000, 4900)])
    lines += gff_lines("GA", "rna-NM_1.2", "NM_1.2", [(1000, 1400), (3000, 3600), (4000, 4500)])
    # GB: on the minus strand; exon 1 is the one with the highest position.
    lines += gff_lines("GB", "rna-NM_2.1", "NM_2.1", [(6000, 6200), (7000, 7300), (8000, 8100)], strand="-")
    # GC: the annotation holds another version than the table names.
    lines += gff_lines("GC", "rna-NM_3.4", "NM_3.4", [(10000, 10500)])
    # GD: the named transcript is not in the annotation; GE: the table names none.
    lines += gff_lines("GD", "rna-XM_4.1", "XM_4.1", [(12000, 12400), (13000, 13100)])
    lines += gff_lines("GE", "rna-NM_5.1", "NM_5.1", [(15000, 15200)], with_id=False)
    # GF: the named transcript at two places of the assembly.
    lines += gff_lines("GF", "rna-NM_6.1", "NM_6.1", [(20000, 20300), (21000, 21200)])
    lines += gff_lines("GF", "rna-NM_6.1-2", "NM_6.1", [(90000, 90300), (91000, 91200)])
    gff.write_text("\n".join(lines) + "\n")
    names = Path(tmp_name) / "transcripts.tsv"
    names.write_text("# constructed\ngene\ttranscript\ttag\tnote\n"
                     + "".join(f"{g}\t{t}\t{tag}\t.\n" for g, t, tag in (
                         ("GA", "NM_1.2", "MANE Select"), ("GB", "NM_2.1", "MANE Select"),
                         ("GC", "NM_3.5", "MANE Select"), ("GD", "NM_4.1", "MANE Select"),
                         ("GE", "none", "none"), ("GF", "NM_6.1", "MANE Select"), ("GG", "NM_7.1", "MANE Select"))))
    genes = {"GA", "GB", "GC", "GD", "GE", "GF", "GG"}
    named = describe.read_reference_transcripts(names)
    check("the table of reference transcripts is read: a gene whose row names none is left out",
          named.get("GA") == ("NM_1.2", "MANE Select") and "GE" not in named and len(named) == 6, str(named))
    got = describe.load_transcripts(rules, gff, genes, named)
    check("the named transcript is taken, not the longest, with its own exon numbers",
          [(t.accession, t.basis, t.exons) for t in got["GA"]]
          == [("NM_1.2", "MANE Select", [(1000, 1400, 1), (3000, 3600, 2), (4000, 4500, 3)])], str(got["GA"][0].exons))
    check("on the minus strand the exons are numbered from the highest position",
          got["GB"][0].exons == [(8000, 8100, 1), (7000, 7300, 2), (6000, 6200, 3)])
    check("another version of the named transcript is taken, and the basis names the version that was asked for",
          (got["GC"][0].accession, got["GC"][0].basis)
          == ("NM_3.4", "another version of the reference transcript NM_3.5"), got["GC"][0].basis)
    check("a named transcript that the annotation does not hold: the longest, and the basis says which was named",
          (got["GD"][0].accession, got["GD"][0].basis)
          == ("XM_4.1", "longest transcript of the annotation, the reference transcript NM_4.1 is not in it"))
    check("a gene that the table does not name: the longest, and the basis says so; the accession from the record",
          (got["GE"][0].accession, got["GE"][0].basis)
          == ("NM_5.1", "longest transcript of the annotation, no reference transcript is named for the gene"))
    check("a gene without a record in the annotation has no entry", "GG" not in got)
    check("a transcript at two places of the assembly is two entries; the region takes the one that lies in it",
          len(got["GF"]) == 2
          and describe.region_transcripts(got, ["GF"], 89000, 95000)[0].exons[0] == (90000, 90300, 1)
          and describe.region_transcripts(got, ["GF"], 19000, 25000)[0].exons[0] == (20000, 20300, 1)
          and describe.region_transcripts(got, ["GF"], 500000, 600000)[0].exons[0] == (20000, 20300, 1))
    check("the transcripts of a region follow the order of its tokens, and a token without exons is left out",
          [t.gene for t in describe.region_transcripts(got, ["GB", "GG", "GA"], 0, 10000)] == ["GB", "GA"])
    unnamed = describe.load_transcripts(rules, gff, genes, None)
    legacy = step.load_exons(gff, genes)
    check("without a table every gene has the transcript that the step without a rules table takes",
          set(unnamed) == set(legacy) and all(unnamed[g][0].exons == legacy[g] for g in legacy)
          and unnamed["GA"][0].accession == "XM_1.1"
          and unnamed["GA"][0].basis == "longest transcript of the annotation, no table of reference transcripts was given",
          str(sorted(unnamed)))
    # A region of two genes with a loss over exons 2 to 3 of the first and exon 3 of the second.
    region = describe.Region("S", "GA,GB", "chrN", np.arange(40) * 1000, stepped(40, [(3, 6, -0.9)]),
                             stepped(40, [(3, 6, -0.9)]), describe.region_transcripts(got, ["GA", "GB"], 0, 40000))
    rows = describe.region_segments(rules, region, scan, copies)
    check("a segment of a region of two genes: one entry per gene in each of the four cells",
          len(rows) == 1 and (rows[0]["transcript_gene"], rows[0]["transcript"], rows[0]["transcript_basis"],
                              rows[0]["exons"]) == ("GA;GB", "NM_1.2;NM_2.1", "MANE Select;MANE Select", "2-3;3"),
          str(rows))
    names.write_text("gene\ttranscript\ttag\tnote\nGA\t\tMANE Select\t.\n")
    p = subprocess.run([PYTHON, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import gene_cnv_describe as d\n"
                                      "d.read_reference_transcripts(sys.argv[2])", str(REPO / "bin"), str(names)],
                       capture_output=True, text=True)
    check("a row of the table without a transcript stops the step", p.returncode != 0 and "transcript" in p.stderr,
          p.stderr[-200:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
