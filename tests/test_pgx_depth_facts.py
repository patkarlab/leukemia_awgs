#!/usr/bin/env python3
"""
test_pgx_depth_facts.py

Depth facts for the allele classes that the table of pending allele classes
marks (bin/pgx_depth_facts.py), on constructed tables. Nothing here is a
real sample, a real entry or a real coordinate.

the table of depth facts
  1. the columns, in the order of the wording table; the same status on
     every row; note lines that say what the table is, that no panel of
     normals exists, and where the values come from; no empty cell
  2. depth over the sub-panel and over the compared entry, in the sample and
     in each run-mate, in the order of the sample ids; the depth is the
     measure of the pharmacogenomic table
  3. depth on the alignment of the calls, in the sample and in each
     run-mate, with the statement on alternate contigs
  4. the gene-level region that reaches the interval, with the quoted
     columns; a column that the table does not hold is named so
  5. the segments of that region, in order, with how much of the interval
     each covers; a segment of another region is not listed
  6. the junctions with an end in the window, in the order of that end: the
     span, the cover of the interval, the support, and the depth between the
     ends where the table of depth beside junctions has a row; a junction
     with its ends on two chromosomes; a cell that the table leaves empty; a
     junction outside the window is not listed
  7. the copy state, as the row of the class in the pharmacogenomic table
     states it
  7b. the first row: the deletions that take in the whole interval, one per
     deletion whatever the number of rows that describe it, with molecules
     and callers; the two strands of a molecule count once; none, no
     structural table, no alignment
  7c. the table of every entry: one sentence for all deletions of the whole
     interval together, a molecule that shows two of them counted once, the
     number of callers; its end for an entry with a marked class and for any
     other; none, no interval, no structural table; the two other tables are
     the same with it and without it
a class that cannot be read
  8. no entry to compare with, no depth of the entry, no interval: each fact
     says so
the pharmacogenomic table
  9. one new column after the column the wording table names; the facts in
     one line on the row of a marked class and "." on every other row; no
     other cell changes; the note lines are kept and two are added
tables that a sample does not have
 10. no gene-level table, no table of segments, no structural table: not
     assessed; a structural table without the table of depth
 11. no gene-level region at the interval: the window is the interval
 12. a sample alone in its run: one row per depth fact says so
 13. no class marked: a table without rows, and "." in every new cell
refusals
 14. a table completed before; an output over the table; rows of another
     sample; a pending table without the columns or with another value; a
     depth table that is not the sample's; run tables of different samples;
     two tables of one run-mate; two intervals of an entry; a wording table
     that lacks a row or names a text the script does not fill
the wording table
 15. every wording the script asks for is a row, and every row is asked
     for; the script holds no wording; script, module, subworkflow and
     wording table name no entry of the pending table and no chromosome
the step in the pipeline
 16. the module, the subworkflow, the tables handed on, the panel key with
     its checksum, and the publishing: the completed table is published by
     this step alone
 17. the pending table of the pipeline: a marked class and the entry it is
     compared with have an interval
"""
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "pgx_depth_facts.py"
WORDING = REPO / "assets" / "pgx_depth_facts_columns.tsv"
CELLS = REPO / "bin" / "check_table_cells.py"
SOURCE, CALL_SOURCE = "first alignment (constructed)", "second alignment (constructed)"

passed = failed = 0


def check(label, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print(f"FAIL: {label} {detail}")


with open(WORDING) as fh:
    TABLE = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")][1:]
HELD = {kind: {r[1]: r[2] for r in TABLE if r[0] == kind} for kind in {r[0] for r in TABLE}}
COLUMN, FACT, WORD, NOTE, QUOTE = (HELD[k] for k in ("column", "fact", "wording", "note", "quote"))
CELL = HELD["cell"]["table_cell"]
STATUS = WORD["status"]

tmp = Path(tempfile.mkdtemp(prefix="pgx_depth_facts_"))


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def tsv(path, header, rows, notes=()):
    return write(path, "".join(f"# {n}\n" for n in notes) + "\t".join(header) + "\n" +
                 "".join("\t".join(str(c) for c in r) + "\n" for r in rows))


# ---------------------------------------------------------------------------
# constructed input
# ---------------------------------------------------------------------------
# Intervals: GENEA 4,000 bp, GENEB 5,000 bp, GENEC 1,000 bp. GENED has none.
BED = write(tmp / "genes.bed", "chrQ\t10000\t14000\tGENEA\nchrQ\t20000\t25000\tGENEB\nchrQ\t50000\t51000\tGENEC\n")
# mean depth of GENEA, of GENEB, of the sub-panel, of GENEA on the alignment of the calls
DEPTHS = {"S1": (20, 40, 40, 18.04), "S2": (40, 40, 40, 0), "S3": (44, 40, 40, 0.5)}
RUN = tmp / "run"
for name, (a, b, sub, call) in DEPTHS.items():
    write(RUN / "gene" / f"{name}.gene_depth.tsv",
          f"chrQ\t10000\t14000\tGENEA\t{a * 4000}\nchrQ\t20000\t25000\tGENEB\t{b * 5000}\n"
          f"chrQ\t50000\t51000\tGENEC\t{40 * 1000}\n")
    write(RUN / "sub" / f"{name}.sub_depth.tsv", f"chrQ\t0\t6000\tpart1\t{sub * 6000}\nchrQ\t9000\t13000\tpart2\t{sub * 4000}\n")
    write(RUN / "call" / f"{name}.call_depth.tsv",
          f"chrZ\t100\t4100\tGENEA\t{call * 4000}\nchrZ\t9000\t14000\tGENEB\t{30 * 5000}\n")
PENDING_HEAD = ["entry", "allele_class", "depth_facts", "compare_with"]
PENDING = tsv(tmp / "pending.tsv", PENDING_HEAD,
              [("GENEA", "copy class", "yes", "GENEB"), ("GENEA", "repeat class", "no", "not applicable"),
               ("GENEC", "other class", "no", "not applicable"), ("GENED", "bare class", "yes", "not applicable")],
              notes=["a note of the pending table"])
NOTE_TEXT = "no change at the interval: constructed sentence"
TABLE_HEAD = ["sample", "entry", "row_type", "allele_class", "diplotype", "pending_allele_classes", "status",
              "copy_number_note", "copy_number_change", "last"]
TABLE_ROWS = [
    ("S1", "GENEA", "entry", ".", "*1/*1", "copy class: pending", "st", NOTE_TEXT, "no change", "kept 1"),
    ("S1", "GENEA", "allele class", "copy class", "pending text", ".", "st", NOTE_TEXT, "no change", "kept 2"),
    ("S1", "GENEA", "allele class", "repeat class", "pending text", ".", "st", NOTE_TEXT, "no change", "kept 3"),
    ("S1", "GENEC", "entry", ".", "*2/*2", ".", "st", "a loss: constructed", "del(Q)", "kept 4"),
    ("S1", "GENED", "entry", ".", "not assessed", "bare class: pending", "st", "another sentence", "+Q", "kept 5"),
    ("S1", "GENED", "allele class", "bare class", "pending text", ".", "st", "another sentence", "+Q", "kept 6"),
]
PGX = tsv(tmp / "in" / "S1.pharmacogenomics.tsv", TABLE_HEAD, TABLE_ROWS, notes=["first note", "second note"])
# The gene-level table holds some of the quoted columns and not others.
GENE = tsv(tmp / "S1.gene.tsv",
           ["sample", "region", "chrom", "start", "end", "call", "copy_number", "copies_expected", "run_mate_calls"],
           [("S1", "WINDOW_A", "chrQ", 5000, 30000, "LOSS", "1.10", "2", "NEUTRAL;NEUTRAL"),
            ("S1", "OTHER", "chrQ", 40000, 60000, "NEUTRAL", "2.00", "2", "NEUTRAL;NEUTRAL"),
            ("S1", "ELSEWHERE", "chrR", 5000, 30000, "GAIN", "3.00", "2", "NEUTRAL;NEUTRAL")])
SEGMENTS = tsv(tmp / "S1.segments.tsv",
               ["sample", "region", "chrom", "start", "end", "call", "span_bp", "copy_number", "default_view"],
               [("S1", "WINDOW_A", "chrQ", 26000, 28000, "GAIN", 2000, "3.20", "no"),
                ("S1", "WINDOW_A", "chrQ", 9000, 16000, "LOSS", 7000, "1.05", "yes"),
                ("S1", "OTHER", "chrQ", 41000, 42000, "LOSS", 1000, "1.00", "yes")])
JUNCTION_HEAD = ["sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b", "callers", "junction_callers",
                 "support_reads", "support_molecules", "default_view", "sv_len", "reportable"]
JUNCTIONS = tsv(tmp / "S1.junctions.tsv", JUNCTION_HEAD, [
    ("T1", "TRA", "chrR", 500, "chrQ", 29000, "one,two", "one,two", 3, 2, "yes", "", "yes"),
    ("OUT", "DEL", "chrQ", 45000, "chrQ", 46000, "one", "one", 9, "", "", 1000, "no"),
    ("D2", "DEL", "chrQ", 11000, "chrQ", 12000, "one", "", 2, "", "", 1000, "no"),
    ("D1", "DEL", "chrQ", 15500, "chrQ", 9500, "one,two,three", "one,two,three", 6, "", "", 6000, "no"),
    ("EDGE", "INS", "chrQ", 5000, "chrQ", 5000, "one", "one", 40, "", "", 60, "no"),
    ("FAR", "TRA", "chrR", 9500, "chrS", 15500, "one", "one", 5, "", "", "", "no"),
])
JUNCTION_DEPTH = tsv(tmp / "S1.junction_depth.tsv",
                     ["sample", "sv_id", "start", "end", "depth_inside_over_beside",
                      "run_mate_depth_inside_over_beside", "segments_at_both_edges"],
                     [("S1", "D1", 9500, 15500, "0.49", "1.02;0.98", "none"),
                      ("S1", "D2", 11000, 12500, "0.80", "1.00;1.00", "none")])


def own(kind, sample="S1"):
    return RUN / kind / f"{sample}.{kind}_depth.tsv"


def run(out, table=PGX, pending=PENDING, wording=WORDING, sample="S1", gene=GENE, segments=SEGMENTS,
        junctions=JUNCTIONS, junction_depth=JUNCTION_DEPTH, run_dir=RUN, bed=BED, own_gene=None, more=()):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cmd = [PYTHON, str(SCRIPT), "--sample", sample, "--table", str(table), "--pending-table", str(pending),
           "--wording", str(wording), "--genes-bed", str(bed),
           "--gene-depth", str(own_gene or own("gene", sample)), "--subpanel-depth", str(own("sub", sample)),
           "--call-gene-depth", str(own("call", sample)),
           "--depth-source", SOURCE, "--call-depth-source", CALL_SOURCE,
           "--out-table", str(out / f"{sample}.pharmacogenomics.tsv"),
           "--out-facts", str(out / f"{sample}.pgx_depth_facts.tsv")]
    if run_dir:
        for option, kind in (("--run-gene-depth", "gene"), ("--run-subpanel-depth", "sub"),
                             ("--run-call-gene-depth", "call")):
            cmd += [option, *[str(p) for p in sorted((Path(run_dir) / kind).glob("*.tsv"), reverse=True)]]
    for option, path in (("--gene-table", gene), ("--segments", segments), ("--junctions", junctions),
                         ("--junction-depth", junction_depth)):
        if path:
            cmd += [option, str(path)]
    return subprocess.run(cmd + list(more), capture_output=True, text=True)


def read(path):
    with open(path) as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    notes = [ln for ln in lines if ln.startswith("#")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("#")]
    return notes, body[0], [dict(zip(body[0], r)) for r in body[1:]]


def facts_of(out, entry="GENEA", sample="S1"):
    notes, header, rows = read(Path(out) / f"{sample}.pgx_depth_facts.tsv")
    return notes, header, [r for r in rows if r[COLUMN["entry"]] == entry]


def of_fact(rows, fact):
    return [(r[COLUMN["of"]], r[COLUMN["value"]], r[COLUMN["detail"]]) for r in rows
            if r[COLUMN["fact"]] == FACT[fact]]


def refused(result, *words):
    return result.returncode != 0 and all(w in result.stderr for w in words)


# ---------------------------------------------------------------------------
# 1. the table of depth facts
# ---------------------------------------------------------------------------
out = tmp / "out"
r = run(out)
check("the step runs", r.returncode == 0, r.stderr[-400:])
notes, header, rows = facts_of(out)
all_notes, _h, all_rows = read(out / "S1.pgx_depth_facts.tsv")
ORDER = ["sample", "entry", "allele_class", "fact", "of", "value", "detail", "status"]
check("the columns are those of the wording table, in its order", header == [COLUMN[h] for h in ORDER], str(header))
check("every row carries the same status, the sample, the entry and its class",
      all(x[COLUMN["status"]] == STATUS and x[COLUMN["sample"]] == "S1" for x in all_rows) and
      {x[COLUMN["allele_class"]] for x in rows} == {"copy class"} and
      {(x[COLUMN["entry"]], x[COLUMN["allele_class"]]) for x in all_rows} ==
      {("GENEA", "copy class"), ("GENED", "bare class")})
check("the status is the one the plan names", STATUS == "pending validation: informational")
check("a class that is not marked has no row",
      not any(x[COLUMN["allele_class"]] in ("repeat class", "other class") for x in all_rows))
check("note lines: the script and the wording table with its checksum; what the table is; the reference; the sources",
      len(all_notes) == 4 and
      all_notes[0] == "# " + NOTE["head_step"].format(script="pgx_depth_facts.py", version=all_notes[0].split()[2][:-1],
                                                       table=WORDING.name,
                                                       md5=hashlib.md5(WORDING.read_bytes()).hexdigest()[:8]) and
      all_notes[1] == "# " + NOTE["head_what"].format(pending="pending.tsv", status=STATUS) and
      all_notes[2] == "# " + NOTE["head_reference"] and
      all_notes[3] == "# " + NOTE["head_sources"].format(bed="genes.bed", source=SOURCE, call_source=CALL_SOURCE),
      str(all_notes))
check("the notes say that nothing is called and that no panel of normals exists",
      "no allele and no phenotype" in NOTE["head_what"] and "not a negative result" in NOTE["head_what"] and
      "no panel of normals exists" in NOTE["head_reference"] and "values only" in NOTE["head_reference"])
for name in ("S1.pgx_depth_facts.tsv", "S1.pharmacogenomics.tsv"):
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(out / name)], capture_output=True, text=True)
    check(f"no empty cell in {name}", q.returncode == 0, q.stderr[-200:])
check("the facts stand in the order of the wording table",
      [x[COLUMN["fact"]] for x in rows] ==
      [FACT[f] for f in ["whole_deletion"] + ["depth_over_subpanel"] * 3 + ["depth_over_compared"] * 3 + ["depth_on_call_alignment"] * 3
       + ["gene_level_region"] + ["gene_level_segment"] * 2 + ["junction"] * 4 + ["copy_state"]],
      str([x[COLUMN["fact"]] for x in rows]))

# ---------------------------------------------------------------------------
# 2. depth over the sub-panel and over the compared entry
# ---------------------------------------------------------------------------
ME, MATE_1, MATE_2 = WORD["of_sample"], WORD["of_run_mate"].format(n=1), WORD["of_run_mate"].format(n=2)
sub_rows = of_fact(rows, "depth_over_subpanel")
check("depth over the sub-panel: the sample, then each run-mate in the order of the sample ids, whatever the order "
      "of the files",
      [(o, v) for o, v, _d in sub_rows] == [(ME, "0.50"), (MATE_1, "1.00"), (MATE_2, "1.10")], str(sub_rows))
check("its detail gives the two depths and what they were measured on",
      sub_rows[0][2] == WORD["detail_depth_over_subpanel"].format(entry="GENEA", depth="20.0", subpanel="40.0",
                                                                  source=SOURCE) and
      "44.0" in sub_rows[2][2], sub_rows[0][2])
cmp_rows = of_fact(rows, "depth_over_compared")
check("depth over the compared entry, which the pending table names",
      [(o, v) for o, v, _d in cmp_rows] == [(ME, "0.50"), (MATE_1, "1.00"), (MATE_2, "1.10")] and
      cmp_rows[0][2] == WORD["detail_depth_over_compared"].format(entry="GENEA", depth="20.0", compared="GENEB",
                                                                  compared_depth="40.0", source=SOURCE),
      str(cmp_rows))
sys.path.insert(0, str(REPO / "bin"))


def load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "bin" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mixed = write(tmp / "mixed_depth.tsv", "# note\nchrQ\t0\t100\tA,B\t1000\nchrQ\t200\t300\tA\t3000\nchrQ\t400\t500\tC\t0\n")
check("the depth of an entry and of the sub-panel is the measure of the pharmacogenomic table",
      load("pgx_depth_facts").mean_depths(mixed) == load("pgx_table").mean_depths(mixed) and
      load("pgx_depth_facts").mean_depths(mixed)[0] == {"A": 20.0, "B": 10.0, "C": 0.0})

# ---------------------------------------------------------------------------
# 3. depth on the alignment of the calls
# ---------------------------------------------------------------------------
call_rows = of_fact(rows, "depth_on_call_alignment")
check("depth on the alignment of the calls, in the sample and in each run-mate",
      [(o, v) for o, v, _d in call_rows] == [(ME, "18.0"), (MATE_1, "0.0"), (MATE_2, "0.5")], str(call_rows))
check("its detail names the alignment, the depth on the other one, and says that a low value is not a loss",
      call_rows[1][2] == WORD["detail_depth_on_call_alignment"].format(entry="GENEA", depth="40.0",
                                                                      source=CALL_SOURCE) and
      "alternate contigs" in call_rows[1][2] and "not a loss" in call_rows[1][2], call_rows[1][2])

# ---------------------------------------------------------------------------
# 4. the gene-level region
# ---------------------------------------------------------------------------
region_rows = of_fact(rows, "gene_level_region")
check("the region that reaches the interval, and no other: its call",
      [(o, v) for o, v, _d in region_rows] == [(ME, "LOSS")], str(region_rows))
QUOTED = QUOTE["region"].split(",")
SEP = WORD["quote_separator"]
check("its detail names the region and quotes the columns of the wording table as name=value",
      region_rows[0][2] == WORD["detail_region"].format(
          region="WINDOW_A", chrom="chrQ", start="5000", end="30000",
          quoted=SEP.join(f"{c}=" + {"copy_number": "1.10", "copies_expected": "2",
                                     "run_mate_calls": "NEUTRAL;NEUTRAL"}.get(c, WORD["not_in_table"])
                          for c in QUOTED)), region_rows[0][2])
check("a quoted column that the table does not hold is named so",
      f"median_log2={WORD['not_in_table']}" in region_rows[0][2] and "run-mates" in WORD["detail_region"])

# ---------------------------------------------------------------------------
# 5. the segments of the window
# ---------------------------------------------------------------------------
segment_rows = of_fact(rows, "gene_level_segment")
check("the segments of the region, in order of position; a segment of another region is not listed",
      [v for _o, v, _d in segment_rows] == ["LOSS chrQ:9000-16000", "GAIN chrQ:26000-28000"], str(segment_rows))
check("each says how much of the interval of the entry it covers",
      "covers 4000 of 4000 bp of the interval of GENEA" in segment_rows[0][2] and
      "covers 0 of 4000 bp of the interval of GENEA" in segment_rows[1][2])
check("and quotes the columns of the wording table",
      f"span_bp=7000{SEP}copy_number=1.05" in segment_rows[0][2] and "default_view=yes" in segment_rows[0][2] and
      f"z={WORD['not_in_table']}" in segment_rows[0][2])

# ---------------------------------------------------------------------------
# 6. the junctions of the window
# ---------------------------------------------------------------------------
junction_rows = of_fact(rows, "junction")
check("the junctions with an end in the window, in the order of that end; the edge of the window counts; a "
      "junction outside it, or on another chromosome at the same positions, is not listed",
      [v for _o, v, _d in junction_rows] ==
      ["EDGE INS chrQ:5000-5000", "D1 DEL chrQ:9500-15500", "D2 DEL chrQ:11000-12000",
       "T1 TRA chrR:500 to chrQ:29000"], str([v for _o, v, _d in junction_rows]))
d1, d2, t1 = junction_rows[1][2], junction_rows[2][2], junction_rows[3][2]
check("a junction that spans the interval: span, cover, reads, callers",
      d1.startswith("span 6000 bp; covers 4000 of 4000 bp of the interval of GENEA; reads 6; ") and
      "callers one,two,three" in d1, d1)
check("its depth between the ends, own and run-mates, from the table of depth beside junctions",
      WORD["junction_depth"].format(own="0.49", mates="1.02;0.98", segments="none") in d1)
check("a junction for which that table has no row says so; a row of another interval is not taken",
      WORD["junction_no_depth"] in d2 and "0.80" not in d2 and "covers 1000 of 4000 bp" in d2)
check("a cell that the structural table leaves empty reads so, and the callers fall back on the column of all "
      "callers",
      f"molecules {WORD['no_value']}" in d1 and f"default view of the structural table: {WORD['no_value']}" in d1
      and "callers one;" in d2)
check("a junction with its ends on two chromosomes: no span and no cover, its support as given",
      t1.startswith(f"{WORD['junction_no_span']}; {WORD['junction_covers_not_applicable'].format(entry='GENEA')}; "
                    "reads 3; molecules 2; callers one,two; default view of the structural table: yes; "), t1)
check("the quoted columns of the structural table stand at the end",
      d1.endswith(f"sv_len=6000{SEP}orientation={WORD['not_in_table']}{SEP}filter_worst={WORD['not_in_table']}"
                  f"{SEP}reportable=no") and f"sv_len={WORD['no_value']}" in t1, d1)

# ---------------------------------------------------------------------------
# 7. the copy state
# ---------------------------------------------------------------------------
check("the copy state: the change and the sentence of the row of the class in the pharmacogenomic table",
      of_fact(rows, "copy_state") == [(ME, "no change", NOTE_TEXT)], str(of_fact(rows, "copy_state")))

# ---------------------------------------------------------------------------
# 7b. the deletions of the whole interval
# ---------------------------------------------------------------------------
import pysam  # noqa: E402

DELETED = "molecules not counted, callers one, three, two: chrQ:9500-15500"
whole = of_fact(rows, "whole_deletion")
check("the first row is the deletion that takes in the whole interval, with its callers; a smaller one, an "
      "insertion and a junction of two chromosomes are not named",
      rows[0][COLUMN["fact"]] == FACT["whole_deletion"] and [v for _o, v, _d in whole] == [DELETED], str(whole))
check("its detail says that no alignment was given, which row it is, and that no genotype is changed",
      WORD["molecules_no_alignment"] in whole[0][2] and "D1" in whole[0][2] and "span 6000 bp" in whole[0][2] and
      "the genotype is not changed" in whole[0][2], whole[0][2])

RULES = REPO / "assets" / "al_evidence_rules.tsv"
HEADER = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": "chrQ", "LN": 100000}],
          "RG": [{"ID": "RUN", "SM": "S1"}]}


def reads_file(path, reads, tags):
    """reads: (name, start, [(op, length)], reverse, channel, start time, seconds)"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with pysam.AlignmentFile(str(path), "wb", header=HEADER) as fh:
        for name, at, cigar, reverse, channel, clock, seconds in sorted(reads, key=lambda r: r[1]):
            a = pysam.AlignedSegment(fh.header)
            a.query_name, a.reference_id, a.reference_start, a.mapping_quality = name, 0, at, 60
            a.flag = 16 if reverse else 0
            a.cigartuples = cigar
            a.query_sequence = "A" * sum(n for op, n in cigar if op in (0, 1, 4))
            if tags:
                a.set_tag("RG", "RUN")
                a.set_tag("ch", channel)
                a.set_tag("st", clock)
                a.set_tag("du", seconds)
            fh.write(a)
    pysam.index(str(path))
    return path


SPLIT = [(0, 2000), (2, 6000), (0, 2000)]                    # 7500-9500, the gap 9500-15500
READS = [("m1", 7500, SPLIT, False, 1, "2026-01-01T00:00:00+00:00", 10.0),
         ("m1b", 7500, SPLIT, True, 1, "2026-01-01T00:00:11+00:00", 10.0),     # its other strand
         ("m2", 7510, [(0, 1990), (2, 6000), (0, 2000)], False, 2, "2026-01-01T00:00:00+00:00", 10.0),
         ("m3", 7500, [(0, 2000), (2, 3000), (0, 2000)], False, 3, "2026-01-01T00:00:00+00:00", 10.0),
         ("m4", 9000, [(0, 5000)], False, 4, "2026-01-01T00:00:00+00:00", 10.0)]
BAM = reads_file(tmp / "aligned" / "S1.bam", READS, tags=False)
RAW = reads_file(tmp / "raw" / "S1.bam", READS, tags=True)
twice_called = tsv(tmp / "S1.two_rows.tsv", JUNCTION_HEAD, [
    ("D1", "DEL", "chrQ", 9500, "chrQ", 15500, "one,CuteSV", "", 6, "", "", 6000, "no"),
    ("D1b", "DEL", "chrQ", 9520, "chrQ", 15480, "Sniffles", "", 6, "", "", 5960, "no"),
    ("WIDE", "DEL", "chrQ", 2000, "chrQ", 40000, "one", "one", 2, "", "", 38000, "no"),
    ("UP", "DUP", "chrQ", 9500, "chrQ", 15500, "one", "one", 2, "", "", 6000, "no"),
    ("PART", "DEL", "chrQ", 10001, "chrQ", 15500, "one", "one", 2, "", "", 5499, "no")])
r = run(tmp / "counted", junctions=twice_called,
        more=["--bam", str(BAM), "--rules", str(RULES), "--reads-from", str(RAW.parent)])
_n, _h, counted_rows = facts_of(tmp / "counted")
counted = of_fact(counted_rows, "whole_deletion")
check("two rows of one deletion are one, with the callers of both in the order of the pipeline; another deletion "
      "of the whole interval has a row of its own; a duplication and a deletion of a part are not named",
      r.returncode == 0 and [v for _o, v, _d in counted] ==
      ["0 molecules, callers one: chrQ:2000-40000",
       "2 molecules, callers Sniffles, CuteSV, one: chrQ:9500-15500"], r.stderr[-300:] + str(counted))
check("three reads, two of them the strands of one molecule: said in the detail, with both rows",
      "3 reads, 1 molecule read on both strands" in counted[1][2] and "D1, D1b" in counted[1][2], str(counted))
_n, _h, t_counted = read(tmp / "counted" / "S1.pharmacogenomics.tsv")
check("the one-line form begins with them", t_counted[1][CELL].startswith(
    f"{FACT['whole_deletion']}: {counted[0][1]}{WORD['list_separator']}{counted[1][1]}; depth over"), t_counted[1][CELL])
r = run(tmp / "no_pores", junctions=twice_called, more=["--bam", str(BAM), "--rules", str(RULES)])
_n, _h, no_pores = facts_of(tmp / "no_pores")
check("without the sequencer's files every read is a molecule",
      "3 molecules" in of_fact(no_pores, "whole_deletion")[1][1], r.stderr[-300:])
r = run(tmp / "none_whole", junctions=tsv(tmp / "S1.small.tsv", JUNCTION_HEAD, [
    ("D2", "DEL", "chrQ", 11000, "chrQ", 12000, "one", "", 2, "", "", 1000, "no")]))
_n, _h, none_whole = facts_of(tmp / "none_whole")
check("no such deletion: none, and what was looked for",
      of_fact(none_whole, "whole_deletion") ==
      [(ME, WORD["none"], WORD["none_whole_deletion"].format(entry="GENEA", chrom="chrQ", start=10000, end=14000))])
# 7c. every entry of the pharmacogenomic table, with the deletions that take it in
ENTRY = HELD["entry_column"]


def entries_of(folder, *more, **named):
    path = tmp / folder / "S1.entries.tsv"
    result = run(tmp / folder, more=[*more, "--out-entries", str(path)], **named)
    if result.returncode:
        return result, [], [], {}
    notes, header, rows = read(path)
    return result, notes, header, {r[ENTRY["entry"]]: (r[ENTRY["whole_deletion"]], r[ENTRY["deletions"]]) for r in rows}


OPEN, OTHER = WORD["entry_deletion_marked"], WORD["entry_deletion_other"]
r, e_notes, e_header, of_entry = entries_of("entries", "--bam", str(BAM), "--rules", str(RULES), "--reads-from", str(RAW.parent),
                                            junctions=twice_called)
check("7c one row per entry, in the order of the table, with the columns of the wording table",
      list(of_entry) == ["GENEA", "GENEC", "GENED"] and e_header == [ENTRY[h] for h in ("entry", "whole_deletion", "deletions")] and
      e_notes[1] == "# " + NOTE["head_entries"].format(bed="genes.bed"), r.stderr[-300:] + str(of_entry))
check("7c one sentence for both deletions: their molecules together, each caller once, and why no genotype is given",
      of_entry["GENEA"] == (WORD["entry_deletion"].format(molecules="2 molecules", callers="3 callers", what=OPEN),
                            WORD["list_separator"].join(["chrQ:2000-40000", "chrQ:9500-15500"])), str(of_entry))
check("7c no deletion: none; no interval of the entry: not assessed",
      of_entry["GENEC"] == (WORD["none"],) * 2 and of_entry["GENED"] == (WORD["entry_not_assessed"],) * 2, str(of_entry))
check("7c the two other tables are the same with it and without it",
      all((tmp / "entries" / n).read_bytes() == (tmp / "counted" / n).read_bytes()
          for n in ("S1.pgx_depth_facts.tsv", "S1.pharmacogenomics.tsv")))
two_events = tsv(tmp / "S1.two_events.tsv", JUNCTION_HEAD, [
    ("D1", "DEL", "chrQ", 9500, "chrQ", 15500, "Sniffles", "", 6, "", "", 6000, "no"),
    ("D9", "DEL", "chrQ", 9600, "chrQ", 16100, "Sniffles", "", 6, "", "", 6500, "no")])
r, _n, _h, both = entries_of("two_events", "--bam", str(BAM), "--rules", str(RULES), "--reads-from", str(RAW.parent), junctions=two_events)
_n, _h, apart = facts_of(tmp / "two_events")
check("7c a molecule that shows two deletions of one entry counts once; one caller is said in the singular",
      len(of_fact(apart, "whole_deletion")) == 2 and
      both["GENEA"][0] == WORD["entry_deletion"].format(molecules="2 molecules", callers="1 caller", what=OPEN),
      r.stderr[-300:] + str(both) + str(of_fact(apart, "whole_deletion")))
r, _n, _h, wider = entries_of("other_entry", junctions=tsv(tmp / "S1.other_entry.tsv", JUNCTION_HEAD, [
    ("D7", "DEL", "chrQ", 49000, "chrQ", 52000, "one,two", "", 6, "", "", 3000, "no")]))
check("7c an entry without a marked class: the sentence ends with what its result is; without an alignment the "
      "molecules are not counted",
      wider["GENEC"][0] == WORD["entry_deletion"].format(molecules=WORD["molecules_not_counted"], callers="2 callers", what=OTHER)
      and wider["GENEA"][0] == WORD["none"], r.stderr[-300:] + str(wider))
r, _n, _h, no_table = entries_of("no_junctions", junctions=None)
check("7c no structural table: not assessed, never none",
      set(no_table.values()) == {(WORD["entry_not_assessed"],) * 2} and len(no_table) == 3, str(no_table))
# an entry inside a receptor locus of the panel: a sentence of its own, by the whole interval
MODEL = write(tmp / "panel_genes.bed", "chrQ\t45000\t60000\tLOCUSX\nchrQ\t10500\t30000\tLOCUSY\n")
LOCI = tsv(tmp / "loci.tsv", ["entry", "locus"], [("LOCUSX", "made-up receptor"), ("LOCUSY", "other receptor")], notes=["made up"])
both_there = tsv(tmp / "S1.in_locus.tsv", JUNCTION_HEAD, [
    ("D7", "DEL", "chrQ", 49000, "chrQ", 52000, "one,two", "", 6, "", "", 3000, "no"),
    ("D1", "DEL", "chrQ", 9500, "chrQ", 15500, "one", "", 6, "", "", 6000, "no")])
r, _n, _h, plain = entries_of("no_loci", junctions=both_there)
r, _n, _h, inside = entries_of("in_locus", "--receptor-loci", str(LOCI), "--panel-genes-bed", str(MODEL), junctions=both_there)
check("7c an entry inside a receptor locus: probably a rearrangement of the leukaemic cells",
      inside["GENEC"] == (WORD["entry_deletion_in_locus"].format(molecules=WORD["molecules_not_counted"], callers="2 callers",
                                                                 locus="made-up receptor"), plain["GENEC"][1]) and
      "not an inherited loss" in inside["GENEC"][0], r.stderr[-300:] + str(inside))
check("7c an entry that lies only in part inside one keeps its sentence", inside["GENEA"] == plain["GENEA"] and
      plain["GENEA"][0] != WORD["none"], str(inside))
check("7c and nothing else changes", all((tmp / "in_locus" / n).read_bytes() == (tmp / "no_loci" / n).read_bytes()
                                         for n in ("S1.pgx_depth_facts.tsv", "S1.pharmacogenomics.tsv")))
check("a locus the panel does not have is refused",
      refused(run(tmp / "strange_locus", more=["--receptor-loci", str(tsv(tmp / "strange.tsv", ["entry", "locus"], [("NONE", "x")])),
                                               "--panel-genes-bed", str(MODEL)]), "an interval"))
check("the loci without the gene model are refused",
      refused(run(tmp / "loci_alone", more=["--receptor-loci", str(LOCI)]), "given together"))
check("an alignment without the rules is refused",
      refused(run(tmp / "no_rules", more=["--bam", str(BAM)]), "given together"))

# ---------------------------------------------------------------------------
# 8. a class that cannot be read
# ---------------------------------------------------------------------------
_n, _h, bare = facts_of(out, entry="GENED")
NO_DEPTH = WORD["not_assessed_no_depth_of"].format(entry="GENED")
check("no depth of the entry in the depth tables: each depth row says so, own and run-mates",
      [v for _o, v, _d in of_fact(bare, "depth_over_subpanel")] == [NO_DEPTH] * 3 and
      [v for _o, v, _d in of_fact(bare, "depth_on_call_alignment")] == [NO_DEPTH] * 3)
check("no entry to compare with: not assessed",
      [v for _o, v, _d in of_fact(bare, "depth_over_compared")] == [WORD["not_assessed_no_compared"]] * 3)
NO_INTERVAL = WORD["not_assessed_no_interval"].format(entry="GENED", bed="genes.bed")
check("no interval of the entry: region, segments and junctions are not assessed",
      all(of_fact(bare, f) == [(ME, NO_INTERVAL, NO_INTERVAL)]
          for f in ("whole_deletion", "gene_level_region", "gene_level_segment", "junction")))
check("its copy state is that of its own row", of_fact(bare, "copy_state") == [(ME, "+Q", "another sentence")])
check("a cell without a detail of its own repeats the value, so that none is empty",
      all(d == v for _o, v, d in of_fact(bare, "depth_over_compared")))

# ---------------------------------------------------------------------------
# 9. the pharmacogenomic table
# ---------------------------------------------------------------------------
t_notes, t_header, t_rows = read(out / "S1.pharmacogenomics.tsv")
check("one new column, after the column the wording table names",
      t_header == TABLE_HEAD[:6] + [CELL] + TABLE_HEAD[6:] and WORD["cell_after"] == "pending_allele_classes" and
      CELL == "pending_allele_depth_facts", str(t_header))
check("no other cell changes and no row is added or lost",
      [tuple(x[c] for c in TABLE_HEAD) for x in t_rows] == [tuple(str(c) for c in row) for row in TABLE_ROWS])
cells = [x[CELL] for x in t_rows]
check('the rows of a marked class hold the facts; every other row holds "."',
      [c == WORD["cell_other"] for c in cells] == [True, False, True, True, True, False] and
      WORD["cell_other"] == ".", str(cells))
check("the facts in one line: the ratios with the run-mates, the depth on the alignment of the calls, the region, "
      "the counts, the copy state, and where the rows are",
      cells[1] == WORD["cell"].format(whole_deletion=DELETED, subpanel="0.50", mates_subpanel="1.00; 1.10", compared="GENEB",
                                      over_compared="0.50", mates_compared="1.00; 1.10", call_depth="18.0",
                                      mates_call="0.0; 0.5", region="LOSS", segments="2", junctions="4",
                                      copy_state="no change", file="S1.pgx_depth_facts.tsv"), cells[1])
check("the line says that it is facts only: no allele, no phenotype, not a negative result",
      all(w in WORD["cell"] for w in (STATUS, "no allele and no phenotype", "not a negative result")))
check("the line of a class that cannot be read says why",
      WORD["no_compared_entry"] in cells[5] and NO_DEPTH in cells[5] and NO_INTERVAL in cells[5])
check("diplotype of the class and of its entry stay as they were",
      [x["diplotype"] for x in t_rows] == [row[4] for row in TABLE_ROWS])
check("the note lines are kept and two are added: the script, and what the column holds",
      t_notes[:2] == ["# first note", "# second note"] and len(t_notes) == 4 and t_notes[2] == all_notes[0] and
      t_notes[3] == "# " + NOTE["head_cell"].format(column=CELL, pending="pending.tsv",
                                                    file="S1.pgx_depth_facts.tsv", status=STATUS) and
      "No other cell of the table is changed" in NOTE["head_cell"])
again = tmp / "again"
run(again)
check("the same input gives the same two tables, byte for byte",
      all((out / n).read_bytes() == (again / n).read_bytes()
          for n in ("S1.pgx_depth_facts.tsv", "S1.pharmacogenomics.tsv")))

# ---------------------------------------------------------------------------
# 10. tables that a sample does not have
# ---------------------------------------------------------------------------
bare_out = tmp / "bare"
r = run(bare_out, gene=None, segments=None, junctions=None, junction_depth=None)
_n, _h, lone = facts_of(bare_out)
check("no gene-level table, no table of segments, no structural table: each fact reads not assessed",
      r.returncode == 0 and
      of_fact(lone, "gene_level_region")[0][1] == WORD["not_assessed_no_gene_table"] and
      of_fact(lone, "gene_level_segment")[0][1] == WORD["not_assessed_no_segments"] and
      of_fact(lone, "junction")[0][1] == WORD["not_assessed_no_junctions"] and
      of_fact(lone, "whole_deletion")[0][1] == WORD["not_assessed_no_junctions"] and
      len(lone) == 1 + 9 + 3 + 1, r.stderr[-300:])
check("the depth rows and the copy state are written all the same",
      of_fact(lone, "depth_over_subpanel") == sub_rows and of_fact(lone, "copy_state") == of_fact(rows, "copy_state"))
_n, _h, t_bare = read(bare_out / "S1.pharmacogenomics.tsv")
check("and the line names what was not assessed",
      all(WORD[k] in t_bare[1][CELL] for k in ("not_assessed_no_gene_table", "not_assessed_no_segments",
                                               "not_assessed_no_junctions")))
r = run(tmp / "no_depth_table", junction_depth=None)
_n, _h, no_dt = facts_of(tmp / "no_depth_table")
check("a structural table without the table of depth beside junctions: the junctions are listed and say so",
      r.returncode == 0 and len(of_fact(no_dt, "junction")) == 4 and
      all(WORD["junction_depth_no_table"] in d for _o, _v, d in of_fact(no_dt, "junction")))
legacy = tsv(tmp / "legacy_table.tsv", [c for c in TABLE_HEAD if c != "copy_number_change"],
             [[c for c, h in zip(row, TABLE_HEAD) if h != "copy_number_change"] for row in TABLE_ROWS])
write(tmp / "legacy" / "S1.pharmacogenomics.tsv", legacy.read_text())
r = run(tmp / "legacy_out", table=tmp / "legacy" / "S1.pharmacogenomics.tsv")
_n, _h, old = facts_of(tmp / "legacy_out")
check("a pharmacogenomic table that was not completed with the copy state: the value says so, the sentence the "
      "table holds is quoted",
      r.returncode == 0 and of_fact(old, "copy_state") == [(ME, WORD["not_assessed_no_copy_state"], NOTE_TEXT)],
      r.stderr[-300:])

# ---------------------------------------------------------------------------
# 11. no gene-level region at the interval
# ---------------------------------------------------------------------------
no_region = tsv(tmp / "S1.gene_other.tsv", ["sample", "region", "chrom", "start", "end", "call"],
                [("S1", "OTHER", "chrQ", 40000, 60000, "NEUTRAL")])
r = run(tmp / "no_region", gene=no_region)
_n, _h, nr = facts_of(tmp / "no_region")
WINDOW = WORD["window_interval"].format(chrom="chrQ", start=10000, end=14000)
check("no region of the gene-level table reaches the interval: none, and the window is the interval of the entry",
      r.returncode == 0 and of_fact(nr, "gene_level_region") ==
      [(ME, WORD["none"], WORD["none_in_window"].format(window=WINDOW))], str(of_fact(nr, "gene_level_region")))
check("segments are then those that reach the interval, junctions those with an end in it",
      [v for _o, v, _d in of_fact(nr, "gene_level_segment")] == ["LOSS chrQ:9000-16000"] and
      [v for _o, v, _d in of_fact(nr, "junction")] == ["D2 DEL chrQ:11000-12000"])
far_segments = tsv(tmp / "S1.far_segments.tsv", ["sample", "region", "chrom", "start", "end", "call"],
                   [("S1", "OTHER", "chrQ", 41000, 42000, "LOSS")])
far_junctions = tsv(tmp / "S1.far_junctions.tsv", JUNCTION_HEAD,
                    [("OUT", "DEL", "chrQ", 45000, "chrQ", 46000, "one", "one", 9, "", "", 1000, "no")])
r = run(tmp / "nothing", segments=far_segments, junctions=far_junctions)
_n, _h, nothing = facts_of(tmp / "nothing")
IN_REGION = WORD["none_in_window"].format(
    window=WORD["window_region"].format(region="WINDOW_A", chrom="chrQ", start="5000", end="30000"))
check('no segment and no junction in the window: one row each reads "none" and names the window',
      r.returncode == 0 and of_fact(nothing, "gene_level_segment") == [(ME, WORD["none"], IN_REGION)] and
      of_fact(nothing, "junction") == [(ME, WORD["none"], IN_REGION)] and WORD["none"] == "none")
_n, _h, t_nothing = read(tmp / "nothing" / "S1.pharmacogenomics.tsv")
check("the line then counts none", "segments in the window: 0; junctions in the window: 0" in t_nothing[1][CELL])

# ---------------------------------------------------------------------------
# 12. a sample alone in its run
# ---------------------------------------------------------------------------
alone = tmp / "alone_run"
for kind in ("gene", "sub", "call"):
    write(alone / kind / f"S1.{kind}_depth.tsv", own(kind).read_text())
r = run(tmp / "alone", run_dir=alone)
_n, _h, al = facts_of(tmp / "alone")
NO_MATE = WORD["not_assessed_no_run_mate"]
check("a sample alone in its run: its own value, and one row that says the run holds no other sample",
      r.returncode == 0 and
      all([(o, v) for o, v, _d in of_fact(al, f)] == [(ME, own_value), (WORD["of_no_run_mate"], NO_MATE)]
          for f, own_value in (("depth_over_subpanel", "0.50"), ("depth_over_compared", "0.50"),
                               ("depth_on_call_alignment", "18.0"))), r.stderr[-300:])
r2 = run(tmp / "alone_none", run_dir=None)
check("the same when no table of the run is handed at all",
      r2.returncode == 0 and (tmp / "alone" / "S1.pgx_depth_facts.tsv").read_bytes() ==
      (tmp / "alone_none" / "S1.pgx_depth_facts.tsv").read_bytes(), r2.stderr[-300:])
_n, _h, t_alone = read(tmp / "alone" / "S1.pharmacogenomics.tsv")
check("the line says so in place of the values of run-mates", t_alone[1][CELL].count(f"(run-mates {NO_MATE})") == 3)

# ---------------------------------------------------------------------------
# 13. no class marked
# ---------------------------------------------------------------------------
unmarked = tsv(tmp / "unmarked.tsv", PENDING_HEAD,
               [("GENEA", "copy class", "no", "not applicable"), ("GENEA", "repeat class", "no", "not applicable")])
r = run(tmp / "unmarked", pending=unmarked)
n_un, h_un, rows_un = read(tmp / "unmarked" / "S1.pgx_depth_facts.tsv")
check("no class marked: the table of depth facts has its columns, no row, and a note that says so",
      r.returncode == 0 and rows_un == [] and h_un == header and n_un[-1] == "# " + NOTE["head_no_class"],
      r.stderr[-300:])
_n, _h, t_un = read(tmp / "unmarked" / "S1.pharmacogenomics.tsv")
check('and every new cell of the pharmacogenomic table is "."', [x[CELL] for x in t_un] == ["."] * len(TABLE_ROWS))

# ---------------------------------------------------------------------------
# 14. refusals
# ---------------------------------------------------------------------------
check("a table that was completed before is refused",
      refused(run(tmp / "twice", table=out / "S1.pharmacogenomics.tsv"), "completed before"))
same = subprocess.run([PYTHON, str(SCRIPT), "--sample", "S1", "--table", str(PGX), "--pending-table", str(PENDING),
                       "--wording", str(WORDING), "--genes-bed", str(BED), "--gene-depth", str(own("gene")),
                       "--subpanel-depth", str(own("sub")), "--call-gene-depth", str(own("call")),
                       "--depth-source", SOURCE, "--call-depth-source", CALL_SOURCE, "--out-table", str(PGX),
                       "--out-facts", str(tmp / "same.facts.tsv")], capture_output=True, text=True)
before = PGX.read_bytes()
check("an output that is the table itself is refused, and the table is left as it was",
      refused(same, "written over the table") and PGX.read_bytes() == before)
link_dir = tmp / "linked"
link_dir.mkdir()
os.symlink(PGX, link_dir / "S1.pharmacogenomics.tsv")
linked = subprocess.run([PYTHON, str(SCRIPT), "--sample", "S1", "--table", str(PGX), "--pending-table", str(PENDING),
                         "--wording", str(WORDING), "--genes-bed", str(BED), "--gene-depth", str(own("gene")),
                         "--subpanel-depth", str(own("sub")), "--call-gene-depth", str(own("call")),
                         "--depth-source", SOURCE, "--call-depth-source", CALL_SOURCE,
                         "--out-table", str(link_dir / "S1.pharmacogenomics.tsv"),
                         "--out-facts", str(tmp / "linked.facts.tsv")], capture_output=True, text=True)
check("so is an output that is a link to it", refused(linked, "written over the table") and PGX.read_bytes() == before)
check("rows of another sample are refused", refused(run(tmp / "other", sample="S2"), "another sample"))
no_columns = tsv(tmp / "pending_old.tsv", ["entry", "allele_class"], [("GENEA", "copy class")])
check("a pending table without the two columns is refused",
      refused(run(tmp / "old", pending=no_columns), "depth_facts", "compare_with"))
odd = tsv(tmp / "pending_odd.tsv", PENDING_HEAD, [("GENEA", "copy class", "maybe", "GENEB")])
check("a value of depth_facts other than yes or no is refused", refused(run(tmp / "odd", pending=odd), "maybe"))
check("a depth table that does not carry the name of the sample is refused",
      refused(run(tmp / "stranger", own_gene=own("gene", "S2")), "does not begin with the sample"))
uneven = tmp / "uneven_run"
for kind, names in (("gene", ("S1", "S2", "S3")), ("sub", ("S1", "S2")), ("call", ("S1", "S2", "S3"))):
    for name in names:
        write(uneven / kind / f"{name}.{kind}_depth.tsv", own(kind, name).read_text())
check("depth tables of the run that do not hold the same samples are refused",
      refused(run(tmp / "uneven", run_dir=uneven), "do not hold the same samples"))
misnamed = tmp / "misnamed_run"
for kind in ("gene", "sub", "call"):
    for name in ("S1", "S2"):
        write(misnamed / kind / f"{name}.{kind}_depth.tsv", own(kind, name).read_text())
write(misnamed / "gene" / "S9.other_table.tsv", own("gene", "S2").read_text())
check("a file of the run that is not named as the sample's own table is refused",
      refused(run(tmp / "misnamed", run_dir=misnamed), "is not named as the sample's own table"))
two = write(tmp / "two.bed", BED.read_text() + "chrQ\t70000\t71000\tGENEA\n")
check("two intervals of a marked entry are refused", refused(run(tmp / "two", bed=two), "2 intervals"))
no_cell_after = tsv(tmp / "narrow" / "S1.pharmacogenomics.tsv", [c for c in TABLE_HEAD if c != "pending_allele_classes"],
                    [[c for c, h in zip(row, TABLE_HEAD) if h != "pending_allele_classes"] for row in TABLE_ROWS])
check("a table without the column the new one stands after is refused",
      refused(run(tmp / "narrow_out", table=no_cell_after), "pending_allele_classes"))
not_structural = tsv(tmp / "not_structural.tsv", ["sv_id", "sv_type"], [("D1", "DEL")])
check("a structural table without its positions is refused",
      refused(run(tmp / "not_structural", junctions=not_structural), "not a structural table"))
text = WORDING.read_text()
less = write(tmp / "less.tsv", "".join(ln for ln in text.splitlines(True) if not ln.startswith("fact\tjunction\t")))
check("a wording table that lacks a fact the script fills is refused",
      refused(run(tmp / "less", wording=less), "kind fact"))
no_word = write(tmp / "no_word.tsv", "".join(ln for ln in text.splitlines(True)
                                               if not ln.startswith("wording\tjunction_span\t")))
check("a wording table that lacks a wording the script asks for is refused",
      refused(run(tmp / "no_word", wording=no_word), "no wording 'junction_span'"))
stray = write(tmp / "stray.tsv", text.replace("wording\tjunction_span\tspan {span} bp",
                                              "wording\tjunction_span\tspan {span} bp {stray}"))
check("a wording that names a text the script does not fill is refused",
      text != stray.read_text() and refused(run(tmp / "stray", wording=stray), "does not fill"))

# ---------------------------------------------------------------------------
# 15. the wording table
# ---------------------------------------------------------------------------
script = SCRIPT.read_text()
code = script.split('"""', 2)[2]
asked = set(re.findall(r'\bw\.w\(\s*"([a-z_]+)"', code)) | set(re.findall(r'words\.w\(\s*"([a-z_]+)"', code)) | \
    set(re.findall(r"w\.w\('([a-z_]+)'\)", code))
asked_notes = set(re.findall(r'\.note\(\s*"([a-z_]+)"', code))
check("every wording the script asks for is a row of the table, and every row is asked for",
      asked == set(WORD) and asked_notes == set(NOTE), f"{sorted(asked ^ set(WORD))} {sorted(asked_notes ^ set(NOTE))}")
check("columns, facts and quoted columns are those the script fills",
      list(COLUMN) == ORDER and
      sorted(FACT) == sorted(re.findall(r'"([a-z_]+)"', re.search(r"FACT_HANDLES = \[(.*?)\]", code, re.S).group(1)))
      and sorted(QUOTE) == sorted(re.findall(r'"([a-z_]+)"',
                                             re.search(r"QUOTE_HANDLES = \[(.*?)\]", code, re.S).group(1))))
check("the script holds no wording of a cell",
      not re.search(r"pending validation|not assessed|informational|negative result|run-mate \{|alternate contig",
                    code))
check("every row of the wording table has a description", all(len(r) == 4 and r[3].strip() for r in TABLE))
check("no column and no fact is a verdict",
      not any(re.search(r"verdict|interpret|classif|genotype|phenotype|allele call|star", v)
              for v in list(COLUMN.values()) + list(FACT.values()) + [CELL]))
with open(REPO / "assets" / "pgx_pending_alleles.tsv") as fh:
    real_pending = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
real_rows = [dict(zip(real_pending[0], r)) for r in real_pending[1:]]
named = {r["entry"] for r in real_rows} | {r["compare_with"] for r in real_rows if r["depth_facts"] == "yes"}
module = (REPO / "modules" / "local" / "pgx_depth_facts.nf").read_text()
sub = (REPO / "subworkflows" / "local" / "pgx_depth_facts.nf").read_text()
check("script, module, subworkflow and wording table name no entry of the pending table and no chromosome",
      not any(re.search(r"\b%s\b" % re.escape(n), t) for n in named for t in (script, module, sub, text)) and
      not any(re.search(r"chr[0-9XYM]", t) for t in (script, module, sub, text)))
copy_columns = (REPO / "assets" / "copy_state_columns.tsv").read_text()
check("the two quoted columns of the copy state are columns of the copy state step",
      all(f"\t{QUOTE[k]}\t" in copy_columns for k in ("copy_state_value", "copy_state_detail")))
gene_steps = "".join((REPO / "bin" / f).read_text() for f in ("call_gene_cnv.py", "gene_cnv_run.py",
                                                              "gene_cnv_junctions.py", "gene_cnv_describe.py"))
gene_steps += copy_columns
check("the quoted columns of the gene-level tables are columns that those steps write",
      all(f'"{c}"' in gene_steps or f"\t{c}\t" in gene_steps
          for k in ("region", "segment") for c in QUOTE[k].split(",")),
      str([c for k in ("region", "segment") for c in QUOTE[k].split(",")
           if f'"{c}"' not in gene_steps and f"\t{c}\t" not in gene_steps]))

# ---------------------------------------------------------------------------
# 16. the step in the pipeline
# ---------------------------------------------------------------------------
top = (REPO / "workflows" / "al_awgs.nf").read_text()
config = (REPO / "conf" / "modules.config").read_text()
panels = (REPO / "conf" / "panels.config").read_text()
pgx_sub = (REPO / "subworkflows" / "local" / "pharmacogenomics.nf").read_text()
t2t = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
table_module = (REPO / "modules" / "local" / "pharmacogenomics.nf").read_text()


def block(name):
    """The withName block of a process in conf/modules.config."""
    m = re.search(r"withName: '?%s'? \{(.*?)\n    \}" % re.escape(name), config, re.S)
    return m.group(1) if m else ""


check("the module runs the script and tests the cells of both tables",
      "pgx_depth_facts.py \\\\" in module and "check_table_cells.py --table ${out}" in module and
      "check_table_cells.py --table ${meta.id}.pgx_depth_facts.tsv" in module)
check("the table of the entries is written, tested, handed on and read by the report",
      "--out-entries         ${meta.id}.pgx_entry_deletions.tsv" in module and
      "check_table_cells.py --table ${meta.id}.pgx_entry_deletions.tsv" in module and
      'path("${meta.id}.pgx_entry_deletions.tsv"),          emit: entries' in module and
      "entries = PGX_DEPTH_FACTS.out.entries" in sub and
      "pgx_entry_deletions     : pgx_ran ? PGX_DEPTH.out.entries : Channel.empty()," in top)
check("the completed table is a new file under the name of the table, without the folder it was staged into",
      "path(table, stageAs: 'table/*')" in module and
      "path(\"${table.toString().tokenize('/').last()}\"), emit: table" in module and
      "def out            = table.toString().tokenize('/').last()" in module and
      "--out-table           ${out}" in module and "table.name" not in module)
check("the sample's own depth tables are those of the run that carry its name, as the table step writes them",
      all(f"run_{folder}/${{meta.id}}.{name}" in module and f'path("${{meta.id}}.{name}")' in table_module
          for folder, name in (("gene", "pgx_gene_depth.tsv"), ("subpanel", "pgx_subpanel_depth.tsv"),
                               ("calls", "pgx_gene_depth_calls.tsv"))))
check("the sources of the depth are named as the table step names them",
      all(table_module.count(t) == 1 and module.count(t) == 1
          for t in ("\"T2T alignment over the panel's T2T intervals (run acceptance)\"",
                    '"hg38 alignment, on which the calls are made"')))
check("a table that the sample does not have is not handed",
      all(f"? \"--{option} ${{{name}}}\"" in module
          for option, name in (("gene-table", "gene_table"), ("segments", "segments"), ("junctions", "junctions"),
                               ("junction-depth", "junction_depth"))))
check("the module names the script it imports and has a stub that writes new files",
      "#   copy_number_tables.py" in module and
      re.search(r"stub:\s+\"\"\"\s+touch \$\{table\.toString\(\)\.tokenize\('/'\)\.last\(\)\} "
                r"\$\{meta\.id\}\.pgx_depth_facts\.tsv \$\{meta\.id\}\.pgx_entry_deletions\.tsv", module) is not None)
check("the subworkflow runs the step only for a panel that names the wording table",
      "params.panels[meta.panel]?.pgx_depth_facts_columns" in sub and
      "file(params.panels[meta.panel].pgx_depth_facts_columns, checkIfExists: true)" in sub)
check("a sample is read beside the samples of the pool of the gene-level step, in the order of the file names",
      sub.count('"${meta.panel}|${meta.enrichment.targets}".toString()') == 2 and
      t2t.count('"${meta.panel}|${meta.enrichment.targets}".toString()') >= 2 and
      sub.count(".toSorted(by_name)") == 3 and ".combine(pool, by: 0)" in sub)
check("the optional tables are joined so that a sample without one is still read",
      sub.count("by: 0, remainder: true)") == 6 and ".filter { row -> row[1] != null }" in sub and
      sub.count("?: no_file") == 5)
check("classes come from the pending table of the pipeline, intervals from the panel's file on the reference of "
      "the depth",
      "file(params.pgx_pending_alleles, checkIfExists: true)" in sub and
      "file(panelPath(meta, 'pgx_genes_t2t'), checkIfExists: true)" in sub)
check("the pharmacogenomic subworkflow hands on the depth tables",
      "depth     = PHARMACOGENOMICS.out.depth" in pgx_sub and "emit: depth" in table_module)
check("the T2T subworkflow hands on the table of segments, completed where the junction step ran, and the table "
      "of depth beside junctions",
      "ch_gene_cnv_segments = params.skip_gene_cnv ? Channel.empty() : GENE_CNV.out.segments" in t2t and
      ".mix(GENE_CNV_JUNCTIONS.out.segments)" in t2t and
      "ch_sv_depth_support  = GENE_CNV_JUNCTIONS.out.sv_depth" in t2t and
      "gene_cnv_segments = ch_gene_cnv_segments" in t2t and "sv_depth_support  = ch_sv_depth_support" in t2t)
check("the top workflow hands the tables as they stand after the copy state step",
      "include { PGX_DEPTH     } from '../subworkflows/local/pgx_depth_facts.nf'" in top and
      re.search(r"if \(pgx_ran\) \{\s+PGX_DEPTH\(\s+PGX\.out\.table\s+"
                r"\.filter \{ meta, _table -> !params\.panels\[meta\.panel\]\?\.copy_state_columns \}\s+"
                r"\.mix\(COPY_STATE_TABLES\.out\.pharmacogenomics\),\s+PGX\.out\.depth,", top) is not None and
      ".mix(COPY_STATE_TABLES.out.gene_cnv)," in top and
      all(f"T2T_TRACK.out.{name}" in top for name in ("gene_cnv_segments,", "fusions,", "sv_depth_support")))
facts_block = block("PGX_DEPTH_FACTS")
check("the step publishes the completed table where it always was, and the table of depth facts beside it",
      'path: { "${params.outdir}/hg38/calls/pharmacogenomics/${meta.id}" }' in facts_block and
      "pattern: '*.{pharmacogenomics.tsv,pgx_depth_facts.tsv,pgx_entry_deletions.tsv}'" in facts_block and "saveAs" not in facts_block)
check("the two steps before it no longer publish the table for such a panel",
      "saveAs: { fn -> params.panels[meta.panel]?.pgx_depth_facts_columns ? null : fn }"
      in block("COPY_STATE_PHARMACOGENOMICS") and
      "|| params.panels[meta.panel]?.pgx_depth_facts_columns)) ? null : fn }" in block("PHARMACOGENOMICS"))
check("the panel of new runs names the wording table, with its checksum",
      'pgx_depth_facts_columns = "${projectDir}/assets/pgx_depth_facts_columns.tsv"' in panels and
      re.search(r"pgx_depth_facts_columns : '([0-9a-f]{8})'", panels) is not None and
      re.search(r"pgx_depth_facts_columns : '([0-9a-f]{8})'", panels).group(1) ==
      hashlib.md5(WORDING.read_bytes()).hexdigest()[:8])
check("no legacy panel names it", panel_blocks.named_by_present("pgx_depth_facts_columns"))
named_loci = re.search(r'receptor_loci\s*=\s*"\$\{projectDir\}/(\S+)"', panels)
check("the panel names its receptor loci, each with one interval in its gene model, and the step is handed both",
      named_loci is not None and
      [len(load("pgx_depth_facts").receptor_loci(REPO / named_loci.group(1), REPO / "assets" / "aWGS_AL_v2_t2t_genes_chr.bed"))] ==
      [sum(1 for ln in open(REPO / named_loci.group(1)) if ln.strip() and not ln.startswith("#")) - 1] and
      "--receptor-loci ${loci} --panel-genes-bed ${panel_genes_bed}" in module and "[meta.panel].receptor_loci ?" in sub)
check("the alignment is read for one thing, the molecules behind a deletion of the whole interval",
      code.count("AlignmentFile") == 1 and code.count("counting.molecules(") == 1 and
      code.count("molecules.count(") == 1 and "samtools" not in module + sub + code)
check("the step is handed the alignment, the sequencer's files and the evidence rules, and counts only with all "
      "three",
      "--bam ${bam} --rules ${rules} --reads-from ${reads} --threads ${task.cpus}" in module and
      "tokenize('/').last() != 'NO_FILE'" in module and "T2T_TRACK.out.t2t_bam_bai,\n" in top and
      "params.panels[meta.panel].evidence_rules ?:" in sub)
check("the module names the scripts the count rests on",
      all(f"{n}.py" in module for n in ("count_junction_molecules", "evidence_rules", "strand_pairs",
                                        "type_breakends_by_orientation")))

# ---------------------------------------------------------------------------
# 17. the pending table of the pipeline
# ---------------------------------------------------------------------------
with open(REPO / "assets" / "aWGS_AL_v2_pgx_genes_t2t.bed") as fh:
    real_intervals = [ln.split("\t")[3].strip() for ln in fh if ln.strip() and not ln.startswith("#")]
marked_rows = [r for r in real_rows if r["depth_facts"] == "yes"]
check("the pending table of the pipeline marks at least one class",
      len(marked_rows) >= 1, str(len(marked_rows)))
check("a marked class and the entry it is compared with each have one interval in the panel's file",
      all(real_intervals.count(r["entry"]) == 1 and real_intervals.count(r["compare_with"]) == 1
          for r in marked_rows))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
