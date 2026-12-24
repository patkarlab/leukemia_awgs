#!/usr/bin/env python3
"""
test_junction_ids.py

Tests bin/junction_ids.py: which rows of an annotated table are one
junction, and the nearest other junction. Every row is made up; none is a
patient's.

Which rows are one junction
---------------------------
  1. two rows within the distance on both breakends     one junction of 2
  2. a row within it on one breakend only               its own junction
  3. a chain: A near B, B near C, A not near C          one junction of 3
  4. the same junction written from the other end       one junction
  5. a deletion and an inversion at the same two places one junction by
                                                        position; two with
                                                        --by-type
  6. a row without two positions                        not assessed
The nearest other junction
--------------------------
  7. two junctions between the same two chromosomes     each names the other,
                                                        with the larger of
                                                        the two distances
  8. a junction alone on its two chromosomes            none
  9. another kind at the same two places (--by-type)    0
The ids
-------
 10. numbered in the order of the genome                chr2 before chr10,
                                                        then X
 11. the same table in another order of rows            the same id per row
The distance
------------
 12. read from the rules table                          a table with 50 bp
                                                        splits rows 100 bp
                                                        apart
 13. no number for it in the script
The script on a table
---------------------
 14. columns added after the others, no row lost, the
     notes at the head kept and one added
 15. run again on its own output                        the same file
 16. a rules table without the rule                     error
The count for the log
---------------------
 17. a chain whose rows carry different callers         counted
The step
--------
 18. JUNCTION_EVIDENCE names the script and writes its version

Usage
-----
    python3 tests/test_junction_ids.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import os
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import junction_ids as jid  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "junction_ids.py"
PASSES = 0
FAILURES = []
COLUMNS = ["sv_id", "sv_type", "strands", "chrom_a", "pos_a", "chrom_b",
           "pos_b", "callers", "reportable", "junction_callers",
           "support_molecules"]
RULES = {"min_molecules": 3, "min_callers": 2,
         "callers_counted": "Sniffles,CuteSV,Severus",
         "molecule_window_bp": 500, "molecule_min_mapq": 1,
         "junction_tolerance_bp": 200}


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def row(sv_id, chrom_a, pos_a, chrom_b, pos_b, sv_type="TRA", strands="+-",
        **more):
    r = dict.fromkeys(COLUMNS, "")
    r.update(sv_id=sv_id, sv_type=sv_type, strands=strands, chrom_a=chrom_a,
             pos_a=str(pos_a), chrom_b=chrom_b, pos_b=str(pos_b),
             callers="Sniffles", reportable="yes")
    r.update({k: str(v) for k, v in more.items()})
    return r


def ids(rows, tolerance=200, by_type=False):
    cells, n = jid.describe(rows, tolerance, by_type)
    return {r["sv_id"]: c for r, c in zip(rows, cells)}, n


def write_rules(path, rules=None):
    rules = RULES if rules is None else rules
    with open(path, "w") as fh:
        fh.write("# made up\nrule\tvalue\tunit\tmeaning\n")
        for k, v in rules.items():
            fh.write(f"{k}\t{v}\t\t\n")


def write_table(path, rows, notes=()):
    with open(path, "w", newline="") as fh:
        fh.writelines(notes)
        w = csv.DictWriter(fh, fieldnames=COLUMNS, delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_table(path):
    with open(path) as fh:
        lines = fh.readlines()
    notes = [l for l in lines if l.startswith("#")]
    body = [l for l in lines if not l.startswith("#")]
    reader = csv.DictReader(body, delimiter="\t")
    return notes, list(reader.fieldnames), list(reader)


def run(*args):
    return subprocess.run([PYTHON, str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True)


def main() -> int:
    # ----------------------------------------------- which rows are one
    rows = [row("a1", "chr1", 1000, "chr9", 5000),
            row("a2", "chr1", 1150, "chr9", 5190),
            row("far_b", "chr1", 1100, "chr9", 5400),
            row("c1", "chr3", 10000, "chr3", 90000, "DEL"),
            row("c2", "chr3", 10180, "chr3", 90100, "DEL"),
            row("c3", "chr3", 10360, "chr3", 90200, "DEL"),
            row("turned", "chr9", 5010, "chr1", 990),
            row("no_pos", "chr4", "", "chr5", 70)]
    got, n = ids(rows)
    check("rows within the distance on both breakends: one junction",
          got["a1"]["junction_id"] == got["a2"]["junction_id"]
          and got["a1"]["junction_rows"] == "3", f"{got['a1']} {got['a2']}")
    check("a row within it on one breakend only: its own junction",
          got["far_b"]["junction_id"] != got["a1"]["junction_id"]
          and got["far_b"]["junction_rows"] == "1", f"{got['far_b']}")
    check("a chain of three: one junction, though its ends are further apart",
          len({got[k]["junction_id"] for k in ("c1", "c2", "c3")}) == 1
          and got["c1"]["junction_rows"] == "3", f"{got['c1']} {got['c3']}")
    check("the same junction written from the other end: one junction",
          got["turned"]["junction_id"] == got["a1"]["junction_id"],
          f"{got['turned']}")
    check("a row without two positions: not assessed in the four columns",
          set(got["no_pos"].values()) == {"not assessed"}, f"{got['no_pos']}")
    check("the junctions are counted without that row", n == 3, str(n))

    kinds = [row("del", "chr3", 10000, "chr3", 90000, "DEL", "+-"),
             row("inv", "chr3", 10020, "chr3", 90010, "INV", "++")]
    plain, n_plain = ids(kinds)
    typed, n_typed = ids(kinds, by_type=True)
    check("a deletion and an inversion at one place: one junction by position",
          n_plain == 1 and plain["del"]["junction_id"] == plain["inv"]["junction_id"],
          f"{plain}")
    check("the same two with --by-type: two junctions",
          n_typed == 2 and typed["del"]["junction_id"] != typed["inv"]["junction_id"],
          f"{typed}")
    check("another kind at the same two places reads 0 and names it",
          typed["del"]["nearest_junction_bp"] == "20"
          and typed["del"]["nearest_junction_id"] == typed["inv"]["junction_id"],
          f"{typed['del']}")
    same_place = [row("del", "chr3", 10000, "chr3", 90000, "DEL", "+-"),
                  row("inv", "chr3", 10000, "chr3", 90000, "INV", "++")]
    typed0, _ = ids(same_place, by_type=True)
    check("exactly the same two places, another kind: 0",
          typed0["del"]["nearest_junction_bp"] == "0", f"{typed0['del']}")

    # ----------------------------------------------- the nearest other
    check("two junctions between the same chromosomes name each other",
          got["a1"]["nearest_junction_id"] == got["far_b"]["junction_id"]
          and got["far_b"]["nearest_junction_id"] == got["a1"]["junction_id"],
          f"{got['a1']} {got['far_b']}")
    # far_b (1100, 5400) against a2 (1150, 5190): 50 and 210 -> 210
    check("the distance is the larger of the two breakend distances, over "
          "the nearest pair of rows",
          got["a1"]["nearest_junction_bp"] == "210"
          and got["far_b"]["nearest_junction_bp"] == "210",
          f"{got['a1']['nearest_junction_bp']} {got['far_b']['nearest_junction_bp']}")
    check("a junction alone on its two chromosomes: none",
          got["c1"]["nearest_junction_bp"] == "none"
          and got["c1"]["nearest_junction_id"] == "none", f"{got['c1']}")

    # ----------------------------------------------- the ids
    order = [row("x", "chrX", 10, "chrX", 9000, "DEL"),
             row("ten", "chr10", 10, "chr10", 9000, "DEL"),
             row("two_late", "chr2", 500000, "chr2", 900000, "DEL"),
             row("two_early", "chr2", 10, "chr2", 9000, "DEL")]
    got_o, _ = ids(order)
    check("numbered in the order of the genome",
          [got_o[k]["junction_id"] for k in ("two_early", "two_late", "ten", "x")]
          == ["J0001", "J0002", "J0003", "J0004"], f"{got_o}")
    shuffled = rows[:]
    random.Random(7).shuffle(shuffled)
    got_s, _ = ids(shuffled)
    check("the same table in another order of rows: the same id per row",
          all(got_s[k] == got[k] for k in got), f"{got_s}")

    # ----------------------------------------------- the distance
    apart = [row("p", "chr1", 1000, "chr9", 5000),
             row("q", "chr1", 1100, "chr9", 5100)]
    wide, n_wide = ids(apart, tolerance=200)
    tight, n_tight = ids(apart, tolerance=50)
    check("rows 100 bp apart: one junction at 200 bp, two at 50 bp",
          n_wide == 1 and n_tight == 2
          and tight["p"]["nearest_junction_bp"] == "100", f"{wide} {tight}")
    text = SCRIPT.read_text()
    code = text.split('"""', 2)[2]
    check("no number for the distance in the script",
          not re.search(r"\b(200|5000|5_000|100000)\b", code),
          str(re.findall(r"\b(200|5000|5_000|100000)\b", code)))

    # ----------------------------------------------- the script on a table
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        notes = ["# a statement of an earlier step\n", "# another\n"]
        write_table(tmp / "in.tsv", rows, notes)
        write_rules(tmp / "rules.tsv")
        r = run("--table", tmp / "in.tsv", "--rules", tmp / "rules.tsv",
                "--output", tmp / "out.tsv")
        check("the script runs", r.returncode == 0, r.stderr[-300:])
        if r.returncode == 0:
            out_notes, cols, out_rows = read_table(tmp / "out.tsv")
            check("columns added after the others",
                  cols == COLUMNS + jid.JUNCTION_COLUMNS, f"{cols}")
            check("no row lost and none reordered",
                  [x["sv_id"] for x in out_rows] == [x["sv_id"] for x in rows])
            check("no cell of the columns that were there has changed",
                  all(o[c] == i[c] for o, i in zip(out_rows, rows) for c in COLUMNS))
            check("no empty cell in the four columns",
                  all(o[c] for o in out_rows for c in jid.JUNCTION_COLUMNS))
            check("the notes at the head are kept and one is added",
                  out_notes[:2] == notes and len(out_notes) == 3
                  and "200 bp" in out_notes[2]
                  and "junction_tolerance_bp" in out_notes[2], f"{out_notes}")
            check("the log names the rows and the junctions",
                  "8 rows in 3 junctions at 200 bp" in r.stderr, r.stderr)
            r2 = run("--table", tmp / "out.tsv", "--rules", tmp / "rules.tsv",
                     "--output", tmp / "again.tsv")
            check("run again on its own output: the same file",
                  r2.returncode == 0
                  and (tmp / "again.tsv").read_bytes() == (tmp / "out.tsv").read_bytes(),
                  r2.stderr[-200:])
            write_rules(tmp / "tight.tsv", dict(RULES, junction_tolerance_bp=50))
            r3 = run("--table", tmp / "in.tsv", "--rules", tmp / "tight.tsv",
                     "--output", tmp / "tight_out.tsv")
            _n, _c, tight_rows = read_table(tmp / "tight_out.tsv")
            check("the distance is that of the rules table given",
                  r3.returncode == 0 and "at 50 bp" in r3.stderr
                  and {x["sv_id"]: x["junction_id"] for x in tight_rows}["a2"]
                  != {x["sv_id"]: x["junction_id"] for x in tight_rows}["a1"],
                  r3.stderr[-200:])
        write_rules(tmp / "short.tsv",
                    {k: v for k, v in RULES.items() if k != "junction_tolerance_bp"})
        r4 = run("--table", tmp / "in.tsv", "--rules", tmp / "short.tsv",
                 "--output", tmp / "none.tsv")
        check("a rules table without the rule: error, nothing written",
              r4.returncode != 0 and "junction_tolerance_bp" in r4.stderr
              and not (tmp / "none.tsv").exists(), r4.stderr[-200:])

    # ----------------------------------------------- the count for the log
    chain = [row("c1", "chr3", 10000, "chr3", 90000, "DEL", junction_callers="Sniffles", support_molecules=4),
             row("c2", "chr3", 10180, "chr3", 90100, "DEL", junction_callers="Sniffles", support_molecules=4),
             row("c3", "chr3", 10360, "chr3", 90200, "DEL", junction_callers="CuteSV", support_molecules=2)]
    cells, _ = jid.describe(chain, 200)
    check("a chain whose rows carry different callers or molecules is counted",
          jid.unequal_support(chain, cells) == 1)
    even = [dict(r, junction_callers="Sniffles", support_molecules="4") for r in chain]
    check("a junction whose rows agree is not",
          jid.unequal_support(even, jid.describe(even, 200)[0]) == 0)

    # ----------------------------------------------- the step
    module = (REPO / "modules" / "local" / "junction_evidence.nf").read_text()
    check("JUNCTION_EVIDENCE runs the script on the described table and "
          "writes its version",
          re.search(r"junction_ids\.py \\\\\n\s+--table\s+described\.tsv", module) is not None
          and "junction_ids.py: " in module, "")
    check("the script is executable", os.access(SCRIPT, os.X_OK))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
