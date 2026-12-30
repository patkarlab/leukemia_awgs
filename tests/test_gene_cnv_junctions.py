#!/usr/bin/env python3
"""
test_gene_cnv_junctions.py

Junction beside depth (bin/gene_cnv_junctions.py): the table of segments of
the gene-level copy number step completed with the junctions of a structural
table, and the table of depth beside junctions, on the constructed alignments
of tests/gene_cnv_sim.py and a structural table written here.

  1. the completed table: every row and every cell of the step's table is
     kept, the junction cells stand before the default view, no cell is
     empty
  2. a junction with an end at each edge of a segment is a match, with both
     distances, its reads, its molecules and its callers; two rows of the
     structural table over one event are two entries; a junction at one edge
     says which; two rows with one id are told apart; a segment with no
     junction near reads "none"
  3. a junction whose ends lie closer together than the limit is not looked
     at; a molecule count that the structural table leaves open reads "not
     assessed"
  4. the default view: a match that enough reads support brings a segment in
     and its reasons go; a match with fewer reads does not; the mirror of a
     change in a run-mate comes in by a junction of the sample's own like
     any other row, keeps its name and says in its note what brought it in
     (both labels are shown); with too few reads it stays outside; a segment
     that was in the default view stays
  5. depth beside junctions: about half between the ends of the one-copy
     loss and unchanged in both run-mates; about twice for the two-copy
     gain; unchanged in the sample and halved in one run-mate for the
     deletion of that run-mate; unchanged where no segment is; a junction
     across two regions, of another type, or over too few whole bins has no
     row and the last is counted
  6. every limit is a row of the rules table
  6b. the words of a known place (bin/known_places.py): a segment with such a junction at
     both edges carries them before the default view, any other row reads "none"; a junction
     there at one edge brings none, and nothing else of the table changes
  7. the same bytes on a second run; the step stops on a table that is not
     the step's, on a table that is already complete, and before it would
     write over its input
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
import gene_cnv_junctions as junctions  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
STEP = REPO / "bin" / "call_gene_cnv.py"
SCRIPT = REPO / "bin" / "gene_cnv_junctions.py"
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


def table(path):
    lines = [ln.rstrip("\n") for ln in open(path)]
    notes = [ln[2:] for ln in lines if ln.startswith("# ")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("# ")]
    return notes, body[0], [dict(zip(body[0], r)) for r in body[1:]]


def complete(folder, structural, out, rules=RULES, segments=None):
    cmd = [PYTHON, str(SCRIPT), "--segments", str(segments or folder / "S.gene_cnv_segments.tsv"),
           "--bins", str(folder / "S.gene_cnv_bins.tsv.gz"), "--junctions", str(structural),
           "--rules-table", str(rules), "--sample", "S", "--out-prefix", str(out / "S")]
    return subprocess.run(cmd, capture_output=True, text=True)


def segment(rows, region, start=None):
    found = [r for r in rows if r["region"] == region and (start is None or int(r["start"]) == start)]
    return found[0] if len(found) == 1 else None


# The structural table: the columns that the step reads, as the pipeline writes them.
COLUMNS = ["sample", "sv_id", "sv_type", "strands", "chrom_a", "pos_a", "chrom_b", "pos_b", "callers",
           "support_reads", "junction_callers", "support_molecules", "default_view"]


def structural_rows(seg):
    """Rows placed against the segments that the step found; (id, type, strands, chrom a,
    position a, chrom b, position b, reads, molecules)."""
    loss, gain = seg["loss"], seg["gain"]
    mirror, few, enough, one_edge, twice = seg["mirror"], seg["few"], seg["enough"], seg["one"], seg["twice"]
    return [
        # 2: a deletion at both edges of the loss of 51 bins, and the same event in a second row
        ("del_loss", "DEL", "+-", "chr1", loss[0] + 200, "chr1", loss[1] - 300, 12, 11),
        ("inv_same", "INV", "++", "chr1", loss[0] + 300, "chr1", loss[1] - 400, 12, ""),
        # 3: too short to be looked at, beside the start of that loss
        ("del_short", "DEL", "+-", "chr1", loss[0] + 900, "chr1", loss[0] + 1300, 20, 18),
        ("ins_point", "INS", "+-", "chr1", loss[1] - 100, "chr1", loss[1] - 100, 9, 9),
        # 5: a duplication over the gain of five bins (two copies gained)
        ("dup_gain", "DUP", "-+", "chr2", gain[0] - 100, "chr2", gain[1] + 100, 8, ""),
        # 4: both edges of the mirror of a run-mate's loss; of a segment with two reads; with three
        ("del_mirror", "DEL", "+-", "chr3", mirror[0] - 500, "chr3", mirror[1] + 400, 9, 9),
        ("del_few", "DEL", "+-", "chr1", few[0] - 200, "chr1", few[1] + 300, 2, 2),
        ("del_enough", "DEL", "+-", "chr2", enough[0] - 500, "chr2", enough[1] + 600, 3, 3),
        # 2: one end at one edge, the other end on another chromosome
        ("tra_one", "BND", "+-", "chr2", one_edge[0] + 500, "chr3", 400_000, 6, 5),
        # 2: one id in two rows, one end of each at an edge of the same segment
        ("twice", "BND", "+-", "chr2", twice[0] + 400, "chrX", 50_000, 4, 4),
        ("twice", "BND", "-+", "chr2", twice[1] - 200, "chrX", 60_000, 4, 4),
        # 5: no segment here; across two regions; fewer than four whole bins
        ("del_plain", "DEL", "+-", "chr1", 260_000, "chr1", 275_000, 4, 4),
        ("del_across", "DEL", "+-", "chr1", 300_000, "chr1", 360_000, 5, 5),
        ("del_three_bins", "DEL", "+-", "chr3", 400_300, "chr3", 404_400, 5, 5),
        ("dup_two_bins", "DUP", "-+", "chr3", 300_200, "chr3", 303_900, 5, 5),
    ]


def write_structural(path, rows, columns=COLUMNS, known=None):
    with open(path, "w") as fh:
        fh.write("\t".join(columns) + "\n")
        for sv_id, sv_type, strands, ca, pa, cb, pb, reads, molecules in rows:
            row = {"sample": "S", "sv_id": sv_id, "sv_type": sv_type, "strands": strands, "chrom_a": ca,
                   "pos_a": pa, "chrom_b": cb, "pos_b": pb, "callers": "Sniffles,CuteSV",
                   "support_reads": reads, "junction_callers": "Sniffles,CuteSV,Severus" if molecules else "",
                   "support_molecules": molecules, "default_view": "yes" if molecules else "no",
                   "known_place": (known or {}).get(sv_id, "")}
            fh.write("\t".join(str(row[c]) for c in columns) + "\n")


rules = describe.read_rules(RULES)
tolerance, min_span = rules.i("junction_edge_tolerance_bp"), rules.i("junction_min_span_bp")
SHOWN, MIRROR, NOT_SHOWN = (rules.s(k) for k in ("own_reading_shown", "own_reading_mirror",
                                                 "own_reading_not_shown"))

with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    paths = sim.write_run(tmp / "run")
    step_out = tmp / "step"
    p = subprocess.run([PYTHON, str(STEP), "--bam", str(paths["sample"]), "--panel-bed", str(paths["panel"]),
                        "--sample", "S", "--out-prefix", str(step_out / "S"), "--gff", str(paths["gff"]),
                        "--plot-genes", "none", "--reference-bam", str(paths["mate1"]),
                        "--reference-bam", str(paths["mate2"]), "--rules-table", str(RULES)],
                       capture_output=True, text=True)
    check("the gene-level step runs with a rules table", p.returncode == 0, p.stderr[-300:])
    notes_0, header_0, rows_0 = table(step_out / "S.gene_cnv_segments.tsv")

    # ---- the segments of the step that the structural rows are placed against
    def pick(name, condition):
        found = [r for r in rows_0 if condition(r)]
        check(f"the constructed run has {name}", len(found) >= 1, str(len(found)))
        return found[0] if found else rows_0[0]

    _, loss_start, loss_end = sim.LOSS_A
    _, gain_start, gain_end = sim.GAIN_D
    s_loss = pick("the loss of 51 bins", lambda r: r["region"] == "SIMA" and r["call"] == "LOSS"
                  and r["own_depth_reading"] == SHOWN)
    s_gain = pick("the gain of five bins", lambda r: r["region"] == "SIMD" and int(r["start"]) == gain_start
                  and int(r["end"]) == gain_end)
    s_mirror = pick("the mirror of a run-mate's loss", lambda r: r["own_depth_reading"] == MIRROR)
    others = [r for r in rows_0 if r["own_depth_reading"] == NOT_SHOWN and r["default_view"] == "no"]
    check("the constructed run has four segments that the sample's own depth does not show",
          len(others) >= 4, str(len(others)))
    s_few, s_enough, s_one, s_twice = others[:4]
    s_none = others[4] if len(others) > 4 else None
    ends = lambda r: (int(r["start"]), int(r["end"]))      # noqa: E731
    seg = {"loss": ends(s_loss), "gain": ends(s_gain), "mirror": ends(s_mirror), "few": ends(s_few),
           "enough": ends(s_enough), "one": ends(s_one), "twice": ends(s_twice)}
    check("the fitted loss lies at the constructed loss", seg["loss"] == (loss_start, loss_end), str(seg["loss"]))

    structural = tmp / "S.leukemia_annotated.tsv"
    made = structural_rows(seg)
    write_structural(structural, made)

    # ---- 1. the completed table
    out = tmp / "out"
    p = complete(step_out, structural, out)
    check("the step runs", p.returncode == 0, p.stderr[-400:])
    notes, header, rows = table(out / "S.gene_cnv_segments.tsv")
    at = header_0.index("default_view")
    check("the junction cells stand before the default view, the other columns as they were",
          header == header_0[:at] + junctions.JUNCTION_COLUMNS + header_0[at:], str(header))
    check("every row of the step's table is kept, in its order",
          [(r["region"], r["start"], r["end"]) for r in rows]
          == [(r["region"], r["start"], r["end"]) for r in rows_0])
    untouched = [c for c in header_0 if c not in ("default_view", "outside_default_view_because", "note")]
    check("no cell of the step's table is changed, the default view apart",
          all(r[c] == r0[c] for r, r0 in zip(rows, rows_0) for c in untouched))
    check("the note of a row is as it was, but for a mirror that its junction brings in",
          all(r["note"] == r0["note"] for r, r0 in zip(rows, rows_0)
              if not (r["own_depth_reading"] == MIRROR and r["default_view"] == "yes"))
          and sum(1 for r, r0 in zip(rows, rows_0) if r["note"] != r0["note"]) == 1)
    check("the notes of the step's table are kept and the junctions are explained",
          notes[:len(notes_0)] == notes_0 and rules.s("note_segment_junctions") in notes, str(notes[-3:]))
    check("the note says that the reference is the run-mates and that a change can appear inverted",
          any("run-mate" in n and "inverted" in n for n in notes), str(notes[:2]))
    check("the note counts the rows of the structural table and those looked at",
          any(f"{len(made)} row(s), {len(made) - 3} with ends at least {min_span:,} bp apart" in n
              for n in notes), str(notes[-1:]))
    for name in ("gene_cnv_segments", "sv_depth_support"):
        q = subprocess.run([PYTHON, str(CELLS), "--table", str(out / f"S.{name}.tsv")],
                           capture_output=True, text=True)
        check(f"no empty cell in {name}", q.returncode == 0, q.stderr[-200:])

    # ---- 6b. the words of a known place
    placed, out_b = tmp / "S.placed.tsv", tmp / "placed"
    write_structural(placed, made, COLUMNS + ["known_place"], {"del_loss": "Made up.", "tra_one": "One edge."})
    q = complete(step_out, placed, out_b)
    _notes, header_b, rows_b = table(out_b / "S.gene_cnv_segments.tsv") if q.returncode == 0 else ([], [], [])
    check("the words stand before the default view, and nothing else changes", header_b == header_0[:at] + junctions.JUNCTION_COLUMNS + ["known_place"] + header_0[at:]
          and [{k: v for k, v in r.items() if k != "known_place"} for r in rows_b] == rows, q.stderr[-300:])
    check("a segment with that junction at both edges has them, one with a junction at one edge has none",
          {(r["region"], r["start"]): r["known_place"] for r in rows_b if r["known_place"] != "none"} == {(s_loss["region"], s_loss["start"]): "Made up."},
          str([(r["region"], r["known_place"]) for r in rows_b if r["known_place"] != "none"]))

    # ---- 2. matches
    f = segment(rows, s_loss["region"], seg["loss"][0])
    check("the loss has a junction at both edges", f is not None
          and f["junction_match"] == rules.s("junction_match_both"), str(f and f["junction_match"]))
    if f:
        check("both rows over the event are entries, the nearer first; the short ones are not",
              f["junctions"] == "del_loss;inv_same" and f["junction_types"] == "DEL;INV", f["junctions"])
        check("which edges and both distances",
              f["junction_edges"] == "both;both" and f["junction_distances_bp"] == "200,300;300,400",
              f["junction_edges"] + " " + f["junction_distances_bp"])
        check("its reads, molecules and callers; an open molecule count reads not assessed",
              f["junction_reads"] == "12;12"
              and f["junction_molecules"] == f"11;{rules.s('depth_not_assessed')}"
              and f["junction_callers"] == "Sniffles,CuteSV,Severus;Sniffles,CuteSV",
              f"{f['junction_reads']} {f['junction_molecules']} {f['junction_callers']}")
        check("the loss stays in the default view", f["default_view"] == "yes"
              and f["outside_default_view_because"] == describe.NO_VALUE)
    f = segment(rows, s_one["region"], seg["one"][0])
    check("a junction with one end at the start: one edge, one distance",
          f is not None and f["junction_match"] == rules.s("junction_match_one") and f["junctions"] == "tra_one"
          and f["junction_edges"] == rules.s("junction_edge_start") and f["junction_distances_bp"] == "500",
          str(f and (f["junction_match"], f["junctions"], f["junction_edges"], f["junction_distances_bp"])))
    check("a junction at one edge changes no default view",
          f is not None and f["default_view"] == "no" and f["outside_default_view_because"] == NOT_SHOWN)
    f = segment(rows, s_twice["region"], seg["twice"][0])
    check("two rows with one id, one at each edge, are two entries and no match",
          f is not None and f["junction_match"] == rules.s("junction_match_one")
          and f["junctions"] == "twice;twice" and f["junction_distances_bp"] == "200;400"
          and f["junction_edges"] == f"{rules.s('junction_edge_end')};{rules.s('junction_edge_start')}"
          and f["default_view"] == "no",
          str(f and (f["junction_match"], f["junctions"], f["junction_edges"], f["junction_distances_bp"])))
    if s_none is not None:
        f = segment(rows, s_none["region"], int(s_none["start"]))
        check("a segment with no junction near reads none in every junction cell",
              f is not None and f["junction_match"] == rules.s("junction_match_none")
              and all(f[c] == describe.NO_VALUE for c in junctions.JUNCTION_COLUMNS[1:]), str(f))
    check("counts of the three readings",
          [sum(1 for r in rows if r["junction_match"] == rules.s(k))
           for k in ("junction_match_both", "junction_match_one", "junction_match_none")]
          == [5, 2, len(rows) - 7], str([r["junction_match"] for r in rows]))

    # ---- 4. the default view
    f = segment(rows, s_enough["region"], seg["enough"][0])
    check("a match with three reads brings a segment into the default view and its reason goes",
          f is not None and f["junction_match"] == rules.s("junction_match_both") and f["junction_reads"] == "3"
          and f["default_view"] == "yes" and f["outside_default_view_because"] == describe.NO_VALUE,
          str(f and (f["junction_match"], f["default_view"], f["outside_default_view_because"])))
    f = segment(rows, s_few["region"], seg["few"][0])
    check("a match with two reads is written and brings nothing in",
          f is not None and f["junction_match"] == rules.s("junction_match_both") and f["junction_reads"] == "2"
          and f["default_view"] == "no" and f["outside_default_view_because"] == NOT_SHOWN,
          str(f and (f["junction_match"], f["default_view"], f["outside_default_view_because"])))
    f = segment(rows, s_mirror["region"], seg["mirror"][0])
    check("the mirror of a run-mate with a junction of the sample's own at both edges is in the default view",
          f is not None and f["junction_match"] == rules.s("junction_match_both")
          and f["junctions"] == "del_mirror" and f["junction_reads"] == "9" and f["default_view"] == "yes"
          and f["outside_default_view_because"] == describe.NO_VALUE,
          str(f and (f["junction_match"], f["default_view"], f["outside_default_view_because"])))
    check("both labels are shown: it keeps the name of a mirror, and its note says what brought it in",
          f is not None and f["own_depth_reading"] == MIRROR
          and f["note"] == s_mirror["note"] + "; " + rules.s("note_mirror_with_junction")
          and "read against the run-mates" in f["note"], str(f and f["note"]))
    check("its call, its copies and its depths are as the step wrote them",
          f is not None and all(f[c] == s_mirror[c] for c in ("call", "copy_number", "departure_log2",
                                                              "own_departure_log2", "run_mate_departures_log2")))
    check("two rows more in the default view, one of them the mirror, and it says so",
          sum(1 for r in rows if r["default_view"] == "yes")
          == sum(1 for r in rows_0 if r["default_view"] == "yes") + 2
          and "before" in p.stderr and "now, 1 of them a mirror with a junction of its own" in p.stderr,
          p.stderr[-200:])

    # ---- 5. depth beside junctions
    d_notes, d_header, d_rows = table(out / "S.sv_depth_support.tsv")
    check("the columns of the table of depth beside junctions",
          d_header == junctions.DEPTH_COLUMNS + describe.REFERENCE_COLUMNS, str(d_header))
    check("the note says that the reference is the run-mates and that a change can appear inverted",
          d_notes[0] == notes_0[0] and "inverted" in d_notes[0] and rules.s("note_sv_depth") in d_notes,
          str(d_notes[:2]))
    by_id = {r["sv_id"]: r for r in d_rows}
    check("the rows: the deletions and duplications inside one region over enough whole bins",
          sorted(by_id) == sorted(["del_loss", "dup_gain", "del_mirror", "del_few", "del_enough", "del_plain"])
          and len(d_rows) == 6, str(sorted(by_id)))
    check("those over too few whole bins are counted in the note",
          any("inside one panel region: 9; with a row here 6; 3 span fewer than 4 whole bins" in n
              for n in d_notes), str(d_notes[-1:]))
    check("rows in the order of the genome",
          [r["sv_id"] for r in d_rows] == sorted(by_id, key=lambda k: (by_id[k]["chrom"], int(by_id[k]["start"]))),
          str([r["sv_id"] for r in d_rows]))
    mates = lambda r: [float(x) for x in r["run_mate_depth_inside_over_beside"].split(";")]      # noqa: E731
    d = by_id.get("del_loss")
    if d:
        check("the one-copy loss: about half the depth between its ends",
              0.42 <= float(d["depth_inside_over_beside"]) <= 0.58
              and abs(float(d["log2_depth_inside_over_beside"]) + 1.0) < 0.25, d["depth_inside_over_beside"])
        check("and unchanged in both run-mates", len(mates(d)) == 2 and all(0.9 <= m <= 1.1 for m in mates(d)),
              d["run_mate_depth_inside_over_beside"])
        check("its whole bins, the bins beside it and its cover",
              d["bins_inside"] == "49" and d["bins_beside"] == "149" and d["covered_share_inside"] == "1.000"
              and d["span_bp"] == "50500" and d["region"] == "SIMA",
              f"{d['bins_inside']} {d['bins_beside']} {d['covered_share_inside']} {d['span_bp']}")
        check("its segment, with call and departure",
              d["segments_at_both_edges"] == f"{loss_start}-{loss_end}" and d["segment_calls"] == "LOSS"
              and d["segment_departures_log2"] == s_loss["departure_log2"], d["segments_at_both_edges"])
        check("what supports the junction, from the structural table",
              d["support_reads"] == "12" and d["support_molecules"] == "11"
              and d["callers"] == "Sniffles,CuteSV,Severus" and d["structural_default_view"] == "yes"
              and d["strands"] == "+-" and d["reference_kind"] == "run-mates" and d["reference_n"] == "2", str(d))
    d = by_id.get("dup_gain")
    if d:
        check("the two-copy gain: about twice the depth between its ends, unchanged in the run-mates",
              1.75 <= float(d["depth_inside_over_beside"]) <= 2.25 and all(0.9 <= m <= 1.1 for m in mates(d))
              and d["bins_inside"] == "5" and d["segment_calls"] == "GAIN"
              and d["support_molecules"] == rules.s("depth_not_assessed"),
              f"{d['depth_inside_over_beside']} {d['run_mate_depth_inside_over_beside']} {d['bins_inside']}")
    d = by_id.get("del_mirror")
    if d:
        # The constructed depth is uneven over tens of bins: unchanged is read with that margin.
        check("the run-mate's deletion: no loss in the sample, about half in that run-mate only",
              0.8 <= float(d["depth_inside_over_beside"]) <= 1.25 and 0.42 <= mates(d)[0] <= 0.58
              and 0.85 <= mates(d)[1] <= 1.15 and d["segment_calls"] == "GAIN",
              f"{d['depth_inside_over_beside']} {d['run_mate_depth_inside_over_beside']}")
    d = by_id.get("del_plain")
    if d:
        check("a junction with no segment: depth unchanged, and it says none",
              0.9 <= float(d["depth_inside_over_beside"]) <= 1.1 and d["bins_inside"] == "15"
              and d["segments_at_both_edges"] == describe.NO_VALUE and d["segment_calls"] == describe.NO_VALUE
              and d["segment_departures_log2"] == describe.NO_VALUE, str(d))

    # ---- 6. every limit is a row of the rules table
    text = RULES.read_text()

    def changed(key, value, label):
        old = rules.s(key)
        check(f"the rules table has the row {key}", text.count(f"{key}\t{old}\t") == 1)
        other = tmp / f"rules_{label}.tsv"
        other.write_text(text.replace(f"{key}\t{old}\t", f"{key}\t{value}\t"))
        folder = tmp / f"out_{label}"
        q = complete(step_out, structural, folder, rules=other)
        check(f"the step runs with {key} = {value}", q.returncode == 0, q.stderr[-300:])
        _, _, seg_rows = table(folder / "S.gene_cnv_segments.tsv")
        depth_notes, _, depth = table(folder / "S.sv_depth_support.tsv")
        return seg_rows, {r["sv_id"]: r for r in depth}, depth_notes

    seg_rows, _, _ = changed("junction_edge_tolerance_bp", 250, "tolerance")
    f = segment(seg_rows, s_loss["region"], seg["loss"][0])
    check("the tolerance of an edge is a row: at 250 bp the deletion is at the start only, the second row gone",
          f is not None and f["junctions"] == "del_loss" and f["junction_edges"] == rules.s("junction_edge_start")
          and f["junction_distances_bp"] == "200" and f["junction_match"] == rules.s("junction_match_one"),
          str(f and (f["junctions"], f["junction_edges"], f["junction_distances_bp"])))
    seg_rows, _, _ = changed("junction_min_span_bp", 300, "span")
    f = segment(seg_rows, s_loss["region"], seg["loss"][0])
    check("the shortest junction looked at is a row: at 300 bp the short deletion is an entry at the start",
          f is not None and f["junctions"] == "del_loss;inv_same;del_short"
          and f["junction_edges"].endswith(rules.s("junction_edge_start")), str(f and f["junctions"]))
    seg_rows, _, _ = changed("default_view_junction_min_reads", 2, "reads")
    f = segment(seg_rows, s_few["region"], seg["few"][0])
    check("the reads asked of a match are a row: at 2 the segment with two reads enters",
          f is not None and f["default_view"] == "yes", str(f and f["default_view"]))
    seg_rows, _, _ = changed("default_view_junction_min_reads", 10, "reads_ten")
    f = segment(seg_rows, s_mirror["region"], seg["mirror"][0])
    check("at 10 the mirror, with nine reads, stays outside with its name and its note as it was",
          f is not None and f["default_view"] == "no"
          and f["outside_default_view_because"] == rules.s("outside_mirror")
          and f["own_depth_reading"] == MIRROR and f["note"] == s_mirror["note"],
          str(f and (f["default_view"], f["outside_default_view_because"], f["note"])))
    seg_rows, _, _ = changed("default_view_junction_at_both_edges", "no", "enter")
    f = segment(seg_rows, s_enough["region"], seg["enough"][0])
    check("whether a match enters the default view is a row: with no, nothing enters and the match is written",
          f is not None and f["default_view"] == "no" and f["outside_default_view_because"] == NOT_SHOWN
          and f["junction_match"] == rules.s("junction_match_both"), str(f and f["default_view"]))
    f = segment(seg_rows, s_mirror["region"], seg["mirror"][0])
    check("and the mirror stays outside, its note as it was",
          f is not None and f["default_view"] == "no" and f["note"] == s_mirror["note"])
    _, depth, _ = changed("sv_depth_types", "DEL", "types")
    check("the types with a row are a row: without DUP the duplication has none",
          "dup_gain" not in depth and "del_loss" in depth and len(depth) == 5, str(sorted(depth)))
    _, depth, depth_notes = changed("sv_depth_min_bins", 3, "bins")
    check("the fewest whole bins are a row: at 3 the deletion over three bins has a row",
          "del_three_bins" in depth and depth["del_three_bins"]["bins_inside"] == "3"
          and any("2 span fewer than 3 whole bins" in n for n in depth_notes), str(sorted(depth)))
    _, depth, _ = changed("sv_depth_beside_bp", 10000, "beside")
    check("how far the bins beside reach is a row: at 10,000 bp ten bins either side",
          depth.get("del_loss", {}).get("bins_beside") == "20", str(depth.get("del_loss", {}).get("bins_beside")))

    # ---- 3. a structural table without the support columns
    bare = tmp / "bare.tsv"
    write_structural(bare, made, columns=["sample", "sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b"])
    p = complete(step_out, bare, tmp / "out_bare")
    check("the step runs on a structural table without the support columns", p.returncode == 0, p.stderr[-300:])
    if p.returncode == 0:
        _, _, bare_rows = table(tmp / "out_bare" / "S.gene_cnv_segments.tsv")
        f = segment(bare_rows, s_enough["region"], seg["enough"][0])
        open_word = rules.s("depth_not_assessed")
        check("reads, molecules and callers then read not assessed, and no segment enters the default view",
              f is not None and f["junction_reads"] == open_word and f["junction_molecules"] == open_word
              and f["junction_callers"] == open_word and f["default_view"] == "no", str(f))
        q = subprocess.run([PYTHON, str(CELLS), "--table", str(tmp / "out_bare" / "S.sv_depth_support.tsv")],
                           capture_output=True, text=True)
        check("no empty cell then either", q.returncode == 0, q.stderr[-200:])
    empty = tmp / "empty.tsv"
    empty.write_text("\t".join(COLUMNS) + "\n")
    p = complete(step_out, empty, tmp / "out_empty")
    check("the step runs on a structural table with no row", p.returncode == 0, p.stderr[-300:])
    if p.returncode == 0:
        _, _, none_rows = table(tmp / "out_empty" / "S.gene_cnv_segments.tsv")
        _, d_head, d_none = table(tmp / "out_empty" / "S.sv_depth_support.tsv")
        check("every segment then reads none, the default view is the step's, the depth table has its header",
              all(r["junction_match"] == rules.s("junction_match_none") for r in none_rows)
              and [r["default_view"] for r in none_rows] == [r["default_view"] for r in rows_0]
              and d_none == [] and d_head == junctions.DEPTH_COLUMNS + describe.REFERENCE_COLUMNS)

    # ---- 7. same bytes, and the stops
    again = tmp / "again"
    complete(step_out, structural, again)
    check("the same bytes on a second run",
          all((again / f"S.{n}.tsv").read_bytes() == (out / f"S.{n}.tsv").read_bytes()
              for n in ("gene_cnv_segments", "sv_depth_support")))
    p = complete(step_out, structural, tmp / "twice", segments=out / "S.gene_cnv_segments.tsv")
    check("it stops on a table that already has the junction cells",
          p.returncode != 0 and "already has the cells of the junctions" in p.stderr, p.stderr[-200:])
    p = complete(step_out, structural, step_out)
    check("it stops before it would write over the table it reads",
          p.returncode != 0 and "written over the table it is read from" in p.stderr, p.stderr[-200:])
    check("and the table it reads is as it was",
          table(step_out / "S.gene_cnv_segments.tsv")[1] == header_0)
    p = complete(step_out, structural, tmp / "wrong", segments=step_out / "S.gene_cnv.tsv")
    check("it stops on a table that is not the table of segments",
          p.returncode != 0 and "not the table of segments" in p.stderr, p.stderr[-200:])
    p = complete(step_out, step_out / "S.gene_cnv.tsv", tmp / "wrong2")
    check("it stops on a table that is not a structural table",
          p.returncode != 0 and "not a structural table" in p.stderr, p.stderr[-200:])
    broken = tmp / "broken.tsv"
    broken.write_text("\t".join(COLUMNS) + "\n" + "\t".join(
        ["S", "bad", "DEL", "+-", "chr1", "here", "chr1", "2", "x", "1", "x", "1", "no"]) + "\n")
    p = complete(step_out, broken, tmp / "wrong3")
    check("it stops on a position that is not a number",
          p.returncode != 0 and "a position that is not a number" in p.stderr, p.stderr[-200:])
    p = complete(step_out, tmp / "absent.tsv", tmp / "wrong4")
    check("it stops when an input is not there", p.returncode != 0 and "not found" in p.stderr, p.stderr[-200:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
