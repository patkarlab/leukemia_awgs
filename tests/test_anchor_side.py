#!/usr/bin/env python3
"""
test_anchor_side.py

Tests the column anchor_side of bin/annotate_al_fusions.py: which end of a
junction fired each of its anchors.

A table that shows a junction with its anchor first has to know the end. The
annotator knows it when it fires the anchor (by the label of an end, or by
the window an end lies in) and, for a panel with evidence rules, writes it:
a or b, one per anchor, in the order of the column anchor. The merged
translocation table does not carry the column: its row has a first end of its
own.

Every gene, locus, window and coordinate is made up. No patient data.

The two functions
-----------------
  1. an anchor fired by the label of end a, of end b        a; b
  2. two anchors, one at each end                           in the order of
                                                            the anchors
  3. an anchor both labels carry                            the first end
  4. a junction of a label with itself                      no anchor, no end
  5. an anchor fired by a window                            the end whose
                                                            breakend lies in
                                                            the window
  6. an anchor with both breakends in its window            dropped, and its
                                                            end with it
  7. a gene-body anchor and a window anchor on one row      aligned with the
                                                            anchors, rules
                                                            and distances
  8. without the list                                       both functions
                                                            answer as before
The annotator
-------------
  9. a panel with evidence rules                            the column, one
                                                            end per anchor;
                                                            "not applicable"
                                                            without an anchor
 10. a panel without                                        no such column
The merged table
----------------
 11. a table with the column                                the merged table
                                                            is the one a
                                                            table without it
                                                            gives, byte for
                                                            byte
 12. the repository                                         the header of the
                                                            script, the merge

Usage
-----
    python3 tests/test_anchor_side.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MERGE = REPO / "bin" / "merge_translocations.py"
sys.path.insert(0, str(REPO / "bin"))
import annotate_al_fusions as ann  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def anchor(name, klass="made_up_class"):
    return {"anchor": name, "anchor_class": klass}


# Made-up anchors: one a gene, one a gene with a window, one a locus.
ROWS = {name: anchor(name) for name in ("GENEA", "GENEW", "LOCUSX_locus")}
ANCHORS = {tok: row for row in ROWS.values()
           for tok in ann.norm_tokens(row["anchor"])}


def window(name, chrom, g_start, g_end, left, right):
    """A row of the anchor windows table as the annotator loads it."""
    return (ann.norm_tokens(name), name, chrom, g_start - left,
            g_end + right, g_start, g_end)


WINDOWS = [window("GENEW", "chr3", 9_000_000, 9_100_000, 500_000, 500_000)]

# A made-up panel and gene model on made-up chromosomes.
MODEL = [
    ann.PanelRegion("chr1", 1_000_000, 1_050_000, "GENEA"),
    ann.PanelRegion("chr2", 5_000_000, 5_020_000, "GENEB"),
    ann.PanelRegion("chr3", 9_000_000, 9_100_000, "GENEW"),
    ann.PanelRegion("chr3", 9_300_000, 9_320_000, "GENEN"),   # in the window of GENEW
]
PANEL = [
    ann.PanelRegion("chr1", 900_000, 1_150_000, "GENEA"),
    ann.PanelRegion("chr2", 4_900_000, 5_120_000, "GENEB"),
    ann.PanelRegion("chr3", 8_400_000, 9_700_000, "GENEW,GENEN"),
]
BANDS = ann.CytobandTable({})


def record(a, b, sv_id="made_up", sv_type="TRA"):
    return ann.SvRecord(chrom=a[0], pos=a[1], sv_id=sv_id, sv_type=sv_type,
                        mate_chrom=b[0], mate_pos=b[1], filt="PASS", info={},
                        callers=["Severus"], support="9")


def annotated(a, b, fallback=100_000, **more):
    rows = ann.annotate([record(a, b, **more)], PANEL, [], ANCHORS, "made_up",
                        BANDS, "made_up_panel", gene_model=MODEL,
                        windows=WINDOWS, named_fallback_bp=fallback)
    return rows[0] if len(rows) == 1 else {}


def names(hits):
    return [h["anchor"] for h in hits]


def main() -> int:
    print("The two functions")
    sides = []
    hits = ann.anchor_hits(ANCHORS, "GENEA", "GENEB", sides)
    check("an anchor fired by the label of end a: a",
          names(hits) == ["GENEA"] and sides == ["a"], f"{names(hits)} {sides}")
    sides = []
    hits = ann.anchor_hits(ANCHORS, "GENEB", "GENEA", sides)
    check("... of end b: b", names(hits) == ["GENEA"] and sides == ["b"],
          f"{names(hits)} {sides}")
    sides = []
    hits = ann.anchor_hits(ANCHORS, "LOCUSX_locus", "GENEA", sides)
    check("two anchors, one at each end: the ends in the order of the anchors",
          names(hits) == ["LOCUSX_locus", "GENEA"] and sides == ["a", "b"],
          f"{names(hits)} {sides}")
    sides = []
    hits = ann.anchor_hits(ANCHORS, "GENEA,GENEB", "GENEA", sides)
    check("an anchor both labels carry: once, at the first end",
          names(hits) == ["GENEA"] and sides == ["a"], f"{names(hits)} {sides}")
    sides = []
    hits = ann.anchor_hits(ANCHORS, "GENEA", "GENEA", sides)
    check("a label joined to itself: no anchor and no end",
          hits == [] and sides == [], f"{names(hits)} {sides}")

    far, flank = ("chr2", 5_010_000), ("chr3", 9_250_000)
    for ends, want, what in (((far, flank), ["b"], "end b"),
                             ((flank, far), ["a"], "end a")):
        sides = []
        got = ann.window_anchor_hits(ANCHORS, WINDOWS, [], ends, sides)
        check(f"an anchor fired by its window, the breakend of {what} in it: "
              f"that end, with the rule and the distance",
              names(got[0]) == ["GENEW"] and got[1] == ["window"]
              and got[2] == ["150000"] and sides == want, f"{got} {sides}")
    sides = ["a"]
    got = ann.window_anchor_hits(ANCHORS, WINDOWS, [ROWS["GENEW"]],
                                 (("chr3", 9_050_000), flank), sides)
    check("both breakends in the window of the anchor: the anchor is dropped "
          "and its end with it", got == ([], [], []) and sides == [],
          f"{got} {sides}")
    sides = ["a"]
    got = ann.window_anchor_hits(ANCHORS, WINDOWS, [ROWS["GENEA"]],
                                 (("chr1", 1_010_000), flank), sides)
    check("a gene-body anchor at end a and a window anchor at end b: the ends "
          "are aligned with the anchors, the rules and the distances",
          names(got[0]) == ["GENEA", "GENEW"]
          and got[1] == ["gene body", "window"] and got[2] == ["0", "150000"]
          and sides == ["a", "b"], f"{got} {sides}")
    same = (ann.anchor_hits(ANCHORS, "LOCUSX_locus", "GENEA")
            == ann.anchor_hits(ANCHORS, "LOCUSX_locus", "GENEA", [])
            and ann.window_anchor_hits(ANCHORS, WINDOWS, [ROWS["GENEA"]],
                                       (("chr1", 1_010_000), flank))
            == ann.window_anchor_hits(ANCHORS, WINDOWS, [ROWS["GENEA"]],
                                      (("chr1", 1_010_000), flank), ["a"]))
    check("without the list both functions answer as with it", same)

    print("The annotator")
    row = annotated(("chr1", 1_010_000), ("chr2", 5_010_000))
    check("a panel with evidence rules, the anchor at end a: a",
          row.get("anchor") == "GENEA" and row.get("anchor_side") == "a",
          f"{row.get('anchor')!r} {row.get('anchor_side')!r}")
    row = annotated(("chr2", 5_010_000), ("chr1", 1_010_000))
    check("... the same junction written from its other end: b",
          row.get("anchor") == "GENEA" and row.get("anchor_side") == "b",
          f"{row.get('anchor')!r} {row.get('anchor_side')!r}")
    row = annotated(("chr2", 5_010_000), ("chr3", 9_250_000))
    check("an anchor fired by its window, at the end whose label does not "
          "name the anchor's gene alone: the end is still stated",
          row.get("anchor") == "GENEW" and row.get("anchor_rule") == "window"
          and row.get("anchor_side") == "b",
          f"{row.get('anchor')!r} {row.get('anchor_rule')!r} {row.get('anchor_side')!r}")
    row = annotated(("chr2", 5_010_000), ("chr3", 9_310_000))
    check("... and inside another gene of that window: the label is the "
          "other gene, the end is the anchor's",
          row.get("gene_b") == "GENEN" and row.get("anchor") == "GENEW"
          and row.get("anchor_side") == "b",
          f"{row.get('gene_b')!r} {row.get('anchor')!r} {row.get('anchor_side')!r}")
    row = annotated(("chr1", 1_010_000), ("chr3", 9_250_000))
    check("two anchors, one at each end: one end each, in the order of the "
          "column anchor",
          row.get("anchor") == "GENEA,GENEW" and row.get("anchor_side") == "a,b"
          and len(row.get("anchor_rule", "").split(",")) == 2,
          f"{row.get('anchor')!r} {row.get('anchor_side')!r}")
    row = annotated(("chr2", 5_010_000), ("chr2", 5_015_000), sv_type="DEL")
    check("a row without an anchor: not applicable, not an empty cell",
          row.get("anchor") == "" and row.get("anchor_side") == "not applicable",
          f"{row.get('anchor')!r} {row.get('anchor_side')!r}")
    every = [annotated(("chr1", 1_010_000), ("chr3", 9_250_000)),
             annotated(("chr2", 5_010_000), ("chr3", 9_250_000)),
             annotated(("chr1", 1_010_000), ("chr2", 5_010_000))]
    check("the cell has as many ends as the row has anchors, each a or b",
          all(len(r["anchor_side"].split(",")) == len(r["anchor"].split(","))
              and set(r["anchor_side"].split(",")) <= {"a", "b"} for r in every))
    row = annotated(("chr1", 1_010_000), ("chr2", 5_010_000), fallback=None)
    check("a panel without evidence rules: no such column, and the row is "
          "the one it always was",
          "anchor_side" not in row and row.get("anchor") == "GENEA"
          and set(row) == set(ann.COLUMNS), str(sorted(set(row) ^ set(ann.COLUMNS))))
    check("the column follows the two of the named junction",
          ann.ANCHOR_SIDE_COLUMN == "anchor_side"
          and ann.ANCHOR_SIDE_COLUMN not in ann.COLUMNS + ann.NEAR_COLUMNS)

    print("The merged table")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        rows = [annotated(("chr1", 1_010_000), ("chr2", 5_010_000), sv_id="one"),
                annotated(("chr2", 5_010_040), ("chr1", 1_010_030), sv_id="two"),
                annotated(("chr2", 5_010_000), ("chr3", 9_250_000), sv_id="three"),
                annotated(("chr2", 5_010_000), ("chr2", 5_015_000), sv_id="four",
                          sv_type="DEL")]
        with_cols = ann.COLUMNS + ann.NEAR_COLUMNS + [ann.ANCHOR_SIDE_COLUMN]
        without_cols = ann.COLUMNS + ann.NEAR_COLUMNS

        def write(path, columns):
            with open(path, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=columns, delimiter="\t",
                                   lineterminator="\n", extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)

        # The merge names its output after its input, so the two tables
        # carry one name in two folders.
        table = "made_up.leukemia_annotated.tsv"
        for name, columns in (("with", with_cols), ("without", without_cols)):
            (tmp / name).mkdir()
            write(tmp / name / table, columns)
        check("the made-up table holds both ends of the column",
              {r["anchor_side"] for r in rows} == {"a", "b", "not applicable"},
              str({r["anchor_side"] for r in rows}))
        outs = {}
        for name in ("with", "without"):
            for mode, more in (("plain", []), ("complete", ["--complete-rows"])):
                out = tmp / name / mode
                out.mkdir()
                res = subprocess.run(
                    [PYTHON, str(MERGE), "--input", str(tmp / name / table),
                     "--outdir", str(out), *more],
                    capture_output=True, text=True)
                made = sorted(out.glob("*.translocations.tsv"))
                outs[name, mode] = (res.returncode, (
                    made[0].read_bytes() if res.returncode == 0 and made
                    else res.stderr[-300:].encode()))
        for mode in ("plain", "complete"):
            got, want = outs["with", mode], outs["without", mode]
            check(f"merge ({mode} rows): a table with the column gives the "
                  f"merged table that a table without it gives, byte for byte",
                  got[0] == 0 and want[0] == 0 and got[1] == want[1]
                  and b"anchor_side" not in got[1],
                  f"{got[0]} {want[0]} {got[1][-200:]!r}")
        merged = outs["with", "complete"][1].decode().splitlines()
        check("... and it is a merged table: the two records of one "
              "junction are one row, the row within one chromosome is not "
              "in it", len(merged) == 1 + 2, f"{len(merged)} line(s)")

    text = (REPO / "bin" / "annotate_al_fusions.py").read_text()
    merge = MERGE.read_text()
    check("the annotator writes the column for a panel with rules only",
          "columns += NEAR_COLUMNS + [ANCHOR_SIDE_COLUMN]" in text
          and text.count("ANCHOR_SIDE_COLUMN") >= 3)
    check("the merge names the column it does not carry",
          'NOT_CARRIED = ("anchor_side",)' in merge)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for name in FAILURES:
        print(f"  FAILED: {name}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
