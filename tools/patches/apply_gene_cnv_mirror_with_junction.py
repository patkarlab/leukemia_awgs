#!/usr/bin/env python3
"""
Gene-level copy number: a mirror with a junction of the sample's own at both edges is in the default view, with both labels.

  Laboratory decision of 23 Dec 2026, after the first pipeline run of the
  junction step. A segment whose depth reads as the mirror of a change in a
  run-mate stayed outside the default view even when a junction of the
  sample's own reads lay at both of its fitted edges. The junction is
  evidence of the sample's own, which the name of the depth does not
  cancel: such a segment now enters the default view like any other
  segment with a junction at both edges that enough reads support
  (default_view_junction_min_reads, three, unchanged).

  Both labels are shown. The row keeps "mirror of a change in a run-mate"
  in own_depth_reading, and its note gains the wording of the new row
  note_mirror_with_junction: it is in the default view by its junction,
  and call and copies are read against the run-mates and not against two
  copies. Call, copies and every depth cell stay as the step wrote them.
  With too few reads the mirror stays outside with its name.

  bin/gene_cnv_junctions.py (0.1.0 to 0.2.0)
      complete_segments(): a match with enough reads answers every reason;
      the note of a mirror. The log line counts the mirrors brought in.

  assets/gene_cnv_rules.tsv
      default_view_junction_at_both_edges and note_segment_junctions say
      the rule as it is now; new row note_mirror_with_junction.

  modules/local/gene_cnv_junctions.nf
      The head says the rule.

  tests/test_gene_cnv_junctions.py (77 to 83 checks)
      The mirror with nine reads enters, keeps its name, says so in its
      note, and keeps call, copies and depths; with a limit of ten reads,
      and with the rule switched off, it stays outside and its note is as
      it was; the note of every other row is unchanged.

  conf/panels.config
      Checksum of the rules table.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/gene_cnv_junctions.py': [("      view, unless it is the mirror of a change in a run-mate: the junction\n      says why a segment with bins without cover, or with no exon, is worth\n      a look, but it does not put the change into the sample's own depth.\n      The limits are rows of the rules table. Nothing is dropped and no\n      other cell is changed.\n", "      view: the junction is in the sample's own reads, and says why a\n      segment with bins without cover, with no exon, or one that the depth\n      alone does not show, is worth a look. That holds for the mirror of a\n      change in a run-mate too (laboratory decision of 23 Dec 2026): the\n      row keeps that name in own_depth_reading, and its note says that it\n      is in the default view by its junction and that call and copies are\n      read against the run-mates. Both labels are shown. The limits are\n      rows of the rules table. Nothing is dropped and no other cell is\n      changed.\n"), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('                          "default_view", "outside_default_view_because"]\n', '                          "own_depth_reading", "default_view", "outside_default_view_because", "note"]\n'), ('    mirror = rules.s("outside_mirror")\n', '    mirror, mirror_note = rules.s("own_reading_mirror"), rules.s("note_mirror_with_junction")\n'), ('            # The reasons that a junction answers go; the mirror of a run-mate stays outside.\n            kept = [w for w in row["outside_default_view_because"].split("; ") if w == mirror]\n            row["default_view"] = "no" if kept else "yes"\n            row["outside_default_view_because"] = "; ".join(kept) or NONE\n', '            # A junction of the sample\'s own answers every reason. A mirror keeps its name in\n            # own_depth_reading, and its note says what brought it in: both labels are shown.\n            if row["default_view"] != "yes" and row["own_depth_reading"] == mirror:\n                row["note"] = "; ".join(w for w in (row["note"], mirror_note) if w and w != NONE)\n            row["default_view"] = "yes"\n            row["outside_default_view_because"] = NONE\n'), ('    after = sum(1 for r in rows if r["default_view"] == "yes")\n    sys.stderr.write(\n', '    after = sum(1 for r in rows if r["default_view"] == "yes")\n    mirrors = sum(1 for r in rows if r["default_view"] == "yes"\n                  and r["own_depth_reading"] == rules.s("own_reading_mirror"))\n    sys.stderr.write(\n'), ('        + f"; default view {before:,} before, {after:,} now\\n"\n', '        + f"; default view {before:,} before, {after:,} now, {mirrors:,} of them a mirror with a junction "\n          f"of its own\\n"\n')], 'conf/panels.config': [("                gene_cnv_rules  : 'fef7967e',\n", "                gene_cnv_rules  : '2c366709',\n")], 'modules/local/gene_cnv_junctions.nf': [(' *                                "none"). Published here, once, under the\n', ' *                                "none"). A segment with a junction of the\n *                                sample\'s own at both edges is in the\n *                                default view, also when its depth reads\n *                                as the mirror of a change in a run-mate;\n *                                it keeps that name. Published here, once, under the\n')], 'tests/test_gene_cnv_junctions.py': [('     change in a run-mate stays outside with its name; a segment that was in\n     the default view stays\n', "     change in a run-mate comes in by a junction of the sample's own like\n     any other row, keeps its name and says in its note what brought it in\n     (both labels are shown); with too few reads it stays outside; a segment\n     that was in the default view stays\n"), ('    untouched = [c for c in header_0 if c not in ("default_view", "outside_default_view_because")]\n', '    untouched = [c for c in header_0 if c not in ("default_view", "outside_default_view_because", "note")]\n'), ('          all(r[c] == r0[c] for r, r0 in zip(rows, rows_0) for c in untouched))\n    check("the notes of the step\'s table are kept and the junctions are explained",\n', '          all(r[c] == r0[c] for r, r0 in zip(rows, rows_0) for c in untouched))\n    check("the note of a row is as it was, but for a mirror that its junction brings in",\n          all(r["note"] == r0["note"] for r, r0 in zip(rows, rows_0)\n              if not (r["own_depth_reading"] == MIRROR and r["default_view"] == "yes"))\n          and sum(1 for r, r0 in zip(rows, rows_0) if r["note"] != r0["note"]) == 1)\n    check("the notes of the step\'s table are kept and the junctions are explained",\n'), ('    check("the mirror of a run-mate has its match written, stays outside and keeps its name",\n', '    check("the mirror of a run-mate with a junction of the sample\'s own at both edges is in the default view",\n'), ('          and f["junctions"] == "del_mirror" and f["junction_reads"] == "9" and f["default_view"] == "no"\n          and f["outside_default_view_because"] == rules.s("outside_mirror")\n          and f["own_depth_reading"] == MIRROR,\n', '          and f["junctions"] == "del_mirror" and f["junction_reads"] == "9" and f["default_view"] == "yes"\n          and f["outside_default_view_because"] == describe.NO_VALUE,\n'), ('    check("one row more in the default view, and it says so",\n', '    check("both labels are shown: it keeps the name of a mirror, and its note says what brought it in",\n          f is not None and f["own_depth_reading"] == MIRROR\n          and f["note"] == s_mirror["note"] + "; " + rules.s("note_mirror_with_junction")\n          and "read against the run-mates" in f["note"], str(f and f["note"]))\n    check("its call, its copies and its depths are as the step wrote them",\n          f is not None and all(f[c] == s_mirror[c] for c in ("call", "copy_number", "departure_log2",\n                                                              "own_departure_log2", "run_mate_departures_log2")))\n    check("two rows more in the default view, one of them the mirror, and it says so",\n'), ('          == sum(1 for r in rows_0 if r["default_view"] == "yes") + 1\n          and "before" in p.stderr and "now" in p.stderr, p.stderr[-200:])\n', '          == sum(1 for r in rows_0 if r["default_view"] == "yes") + 2\n          and "before" in p.stderr and "now, 1 of them a mirror with a junction of its own" in p.stderr,\n          p.stderr[-200:])\n'), ('          f is not None and f["default_view"] == "yes", str(f and f["default_view"]))\n    f = segment(seg_rows, s_mirror["region"], seg["mirror"][0])\n', '          f is not None and f["default_view"] == "yes", str(f and f["default_view"]))\n    seg_rows, _, _ = changed("default_view_junction_min_reads", 10, "reads_ten")\n    f = segment(seg_rows, s_mirror["region"], seg["mirror"][0])\n'), ('    check("and the mirror still stays outside", f is not None and f["default_view"] == "no")\n', '    check("at 10 the mirror, with nine reads, stays outside with its name and its note as it was",\n          f is not None and f["default_view"] == "no"\n          and f["outside_default_view_because"] == rules.s("outside_mirror")\n          and f["own_depth_reading"] == MIRROR and f["note"] == s_mirror["note"],\n          str(f and (f["default_view"], f["outside_default_view_because"], f["note"])))\n'), ('          and f["junction_match"] == rules.s("junction_match_both"), str(f and f["default_view"]))\n    _, depth, _ = changed("sv_depth_types", "DEL", "types")\n', '          and f["junction_match"] == rules.s("junction_match_both"), str(f and f["default_view"]))\n    f = segment(seg_rows, s_mirror["region"], seg["mirror"][0])\n    check("and the mirror stays outside, its note as it was",\n          f is not None and f["default_view"] == "no" and f["note"] == s_mirror["note"])\n    _, depth, _ = changed("sv_depth_types", "DEL", "types")\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "gene_cnv_mirror_with_junction_v1", ".premwj.bak", EDITS))
