#!/usr/bin/env python3
"""
test_event_table.py

Tests bin/report_builder/event_table.py: the module that makes a table of the
report from another table of the report, one row for each group of rows that
carry one id.

The source table, its rules and its columns are written here. Every value is
made up. No patient data. What each row of the new table must hold is worked
out by hand below, not by the module.

The rows
--------
  1. rows with one id are one row             in the order the ids are first
                                              met; the records in lead order
  2. the id                                   the first alternative that
                                              states something; which one it
                                              was is a column
  3. an id of several columns                 always applies: one row per row
The ends
--------
  4. names:COLUMN                             the end a record names is the
                                              first end of the row, whichever
                                              way round each record states
                                              its ends
  5. unlike:PATTERN=VALUE                     the end that is not of that
                                              value comes first
  6. first:PATTERN,...                        the end that comes first by
                                              those cells
  7. the smallest and largest position of     over the records, each read at
     each end                                 its own end of that side
  8. a cell that holds only within a          "not applicable" between two
     chromosome
The columns
-----------
  9. lead, stated, named, max, min, any, distinct, union, union_count,
     values, values_where, first_of, first_of_name
 10. a page of each end                       the first record that has one;
                                              the wording for "no page" where
                                              none has; the place the page is
                                              opened at is of the same record
 11. the group, and how many rows share it
 12. a flag                                   a stated cell, or a condition;
                                              the reason says on how many
                                              records
     the best cell by the table of styles     the lowest rank among the
                                              records, whichever leads
 13. a rank from the table of styles          a value without a style ranks
                                              after every value that has one;
                                              nothing stated has no rank
 14. no cell of the new table is empty
What is refused
---------------
 15. one id given by two alternatives; records of one id on other
     chromosomes; a row without an id; a rank of a column that is not made
     before it; a column made twice; a column of an end without the rule
     sides; a way that is not one
The order of a table with group headings
----------------------------------------
 16. the rows of a group are drawn together at the place of the first
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import event_table as et  # noqa: E402

PASSES = 0
FAILURES = []
WORDS = ("not applicable", "not counted", "not stated", "none")
NO_PAGE = "no page drawn"


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


HEADER = ["rec", "ex", "jn", "chrom_a", "pos_a", "chrom_b", "pos_b", "src_a", "src_b",
          "names_end", "anchor", "reads", "name", "tier", "remark", "callers",
          "page_a", "page_b", "shown", "inside", "why", "size"]
ROWS = [
    # one exchange, two records that state their ends the other way round
    ["R1", "X1", "J1", "ctgA", "100", "ctgB", "500", "panel", "panel", "a", "LOCUS1", "9",
     "t(A;B)", "top", "", "one", "R1.A.html", "R1.B.html", "yes", "yes", "support", ""],
    ["R2", "X1", "J2", "ctgB", "520", "ctgA", "130", "panel", "panel", "b", "LOCUS1", "20",
     "", "", "matched in part", "two,three", NO_PAGE, "", "no", "yes", "named; waived", ""],
    # one junction on one chromosome, two records; no end is named
    ["R3", "not applicable", "J3", "ctgC", "300", "ctgC", "900", "band", "panel",
     "not applicable", "", "4", "inv(C)", "low", "", "one", "", "", "no", "no", "", "600"],
    ["R4", "not applicable", "J3", "ctgC", "305", "ctgC", "905", "band", "panel",
     "not applicable", "", "not counted", "", "", "", "one", "", "", "no", "yes", "", "600"],
    # nothing names an end and both are alike: the first by chromosome
    ["R5", "", "J4", "ctgB", "50", "ctgA", "70", "panel", "panel", "not applicable", "", "2",
     "", "other", "", "three", "", "", "no", "yes", "", ""],
    # a second row of the group of the first
    ["R6", "", "J5", "ctgA", "800", "ctgD", "5", "panel", "panel", "a,b", "LOCUS1,LOCUS2", "1",
     "", "", "", "one", "", "", "no", "yes", "", ""],
]
RULES = {
    "key": "ex or jn", "lead": "reads:desc", "sides": "chrom_?",
    "side_a": "names:names_end; unlike:src_?=band; first:chrom_?,pos_?",
    "name": "name", "group": "anchor", "flag_stated": "remark",
    "flag_if:outside": "inside = no => lies outside", "nothing": "not stated"}
SPECS = [
    ("id", "key"), ("id_of", "key_column"), ("records", "count"), ("rows", "rows"),
    ("sides", "record_sides"), ("lead_rec", "lead rec"), ("first_tier", "stated tier"),
    ("named_tier", "named tier"), ("most", "max reads"), ("least", "min reads"),
    ("any_shown", "any shown = yes"), ("junctions", "distinct jn"),
    ("callers", "union callers"), ("callers_n", "union_count callers"),
    ("whys", "values why"), ("why_shown", "values_where why | shown = yes"),
    ("a_chrom", "side_a chrom_?"), ("a_from", "side_a_min pos_?"), ("a_to", "side_a_max pos_?"),
    ("b_chrom", "side_b chrom_?"), ("b_from", "side_b_min pos_?"), ("b_to", "side_b_max pos_?"),
    ("size", "within size"), ("page_first", "page_a page_?"), ("at_first", "page_a_at page_? pos_?"),
    ("page_second", "page_b page_?"), ("at_second", "page_b_at page_? pos_?"),
    ("group", "group"), ("group_rows", "group_size"), ("flag", "flag"), ("why_flag", "flag_reason"),
    ("tier_rank", "rank named_tier"), ("best_tier", "best tier"),
    ("one_of", "first_of size|reads"),
    ("one_of_name", "first_of_name size|reads")]
STYLES = {"named_tier": {"top": {"rank": 1}, "low": {"rank": 2}},
          "best_tier": {"top": {"rank": 1}, "low": {"rank": 2}}}


def source(rows=ROWS, header=HEADER):
    return {name: [row[i] for row in rows] for i, name in enumerate(header)}


def made(rows=ROWS, rules=RULES, specs=SPECS, header=HEADER):
    names, cells = et.derive(source(rows, header), len(rows), rules, specs, STYLES, WORDS,
                             NO_PAGE, "the test table")
    return names, cells


def refused(**changes):
    try:
        made(**changes)
    except et.EventError as exc:
        return str(exc)
    return None


def main():
    names, cells = made()

    def row(event):
        at = cells["id"].index(event)
        return {name: cells[name][at] for name in names}

    # ---- 1-3 ----------------------------------------------------------------
    check("1 the names of the new table are those of its columns, in their order",
          names == [n for n, _h in SPECS], str(names))
    check("1 rows with one id are one row, in the order the ids are first met",
          cells["id"] == ["X1", "J3", "J4", "J5"], str(cells["id"]))
    check("1 the records of a row in lead order: most reads first, a word last",
          cells["rows"] == ["1,0", "2,3", "4", "5"] and cells["records"] == ["2", "2", "1", "1"],
          str(cells["rows"]))
    check("1 the lead record is the first of them", cells["lead_rec"] == ["R2", "R3", "R5", "R6"],
          str(cells["lead_rec"]))
    check("2 the id is the first alternative that states something, and the column says which",
          cells["id_of"] == ["ex", "jn", "jn", "jn"], str(cells["id_of"]))
    plain = dict(RULES, key="src_a|rec")
    plain = {k: v for k, v in plain.items() if k in ("key", "nothing")}
    one_names, one = et.derive(source(), len(ROWS), plain,
                               [("id", "key"), ("id_of", "key_column"), ("n", "count"),
                                ("reads", "lead reads")], {}, WORDS)
    check("3 an id of several columns: one row per row of the source, the cells joined",
          one["id"] == ["panel|R1", "panel|R2", "band|R3", "band|R4", "panel|R5", "panel|R6"]
          and set(one["n"]) == {"1"} and one["id_of"][0] == "src_a|rec"
          and one["reads"] == [r[HEADER.index("reads")] for r in ROWS], str(one["id"]))

    # ---- 4-8 ----------------------------------------------------------------
    x1, j3, j4, j5 = row("X1"), row("J3"), row("J4"), row("J5")
    check("4 the end a record names is the first end of the row",
          (x1["a_chrom"], x1["b_chrom"]) == ("ctgA", "ctgB"), f"{x1['a_chrom']} {x1['b_chrom']}")
    check("4 each record says which of its ends that is: the two records state theirs the other "
          "way round", x1["sides"] == "b,a", x1["sides"])
    check("4 of a list of ends the first is taken", (j5["a_chrom"], j5["sides"]) == ("ctgA", "a"),
          f"{j5['a_chrom']} {j5['sides']}")
    check("5 where no record names an end, the end that is not of the value comes first",
          (j3["sides"], j3["a_from"], j3["b_from"]) == ("b,b", "900", "300"),
          f"{j3['sides']} {j3['a_from']} {j3['b_from']}")
    check("6 where the ends are alike, the end that comes first by the cells",
          (j4["a_chrom"], j4["b_chrom"], j4["sides"], j4["a_from"]) == ("ctgA", "ctgB", "b", "70"),
          f"{j4['a_chrom']} {j4['b_chrom']} {j4['sides']}")
    check("7 the smallest and largest position of each end, each record read at its own end",
          (x1["a_from"], x1["a_to"], x1["b_from"], x1["b_to"]) == ("100", "130", "500", "520")
          and (j3["a_from"], j3["a_to"], j3["b_from"], j3["b_to"]) == ("900", "905", "300", "305"),
          str([x1[k] for k in ("a_from", "a_to", "b_from", "b_to")]))
    check("8 a cell that holds within a chromosome: not applicable between two",
          x1["size"] == "not applicable" and j3["size"] == "600" and j4["size"] == "not applicable",
          f"{x1['size']} {j3['size']} {j4['size']}")

    # ---- 9 ------------------------------------------------------------------
    check("9 stated: the first stated cell in lead order", x1["first_tier"] == "top"
          and j4["first_tier"] == "other" and j5["first_tier"] == "not stated",
          f"{x1['first_tier']} {j4['first_tier']} {j5['first_tier']}")
    check("9 named: the cell of the first record that carries a name",
          x1["named_tier"] == "top" and j3["named_tier"] == "low" and j4["named_tier"] == "not stated",
          f"{x1['named_tier']} {j3['named_tier']} {j4['named_tier']}")
    check("9 max and min: over the cells that hold a number",
          (x1["most"], x1["least"]) == ("20", "9") and (j3["most"], j3["least"]) == ("4", "4"),
          f"{x1['most']} {x1['least']} {j3['most']} {j3['least']}")
    check("9 any: yes where a record has the value",
          cells["any_shown"] == ["yes", "no", "no", "no"], str(cells["any_shown"]))
    check("9 distinct: how many different stated cells", cells["junctions"] == ["2", "1", "1", "1"],
          str(cells["junctions"]))
    check("9 union: the values of the lists, once each, in the order they are met",
          x1["callers"] == "two, three, one" and x1["callers_n"] == "3" and j3["callers_n"] == "1",
          f"{x1['callers']} {x1['callers_n']}")
    check("9 values: the different stated cells, each kept whole",
          x1["whys"] == "named; waived | support" and j3["whys"] == "not stated", x1["whys"])
    check("9 values_where: among the records that meet the condition; among all where none does",
          x1["why_shown"] == "support" and j3["why_shown"] == "not stated", x1["why_shown"])
    check("9 first_of: the first stated cell of the lead record among the columns, and its name",
          (j3["one_of"], j3["one_of_name"]) == ("600", "size")
          and (x1["one_of"], x1["one_of_name"]) == ("20", "reads"),
          f"{j3['one_of']} {j3['one_of_name']} {x1['one_of']} {x1['one_of_name']}")

    # ---- 10 -----------------------------------------------------------------
    check("10 the page of the first end: of the first record that has one, at that record's place",
          (x1["page_first"], x1["at_first"]) == ("R1.A.html", "100"),
          f"{x1['page_first']} {x1['at_first']}")
    check("10 the page of the second end, the same way",
          (x1["page_second"], x1["at_second"]) == ("R1.B.html", "500"),
          f"{x1['page_second']} {x1['at_second']}")
    check("10 where no record has a page: the wording for it, and the place of the lead record",
          (j3["page_first"], j3["at_first"], j3["at_second"]) == (NO_PAGE, "900", "300"),
          f"{j3['page_first']} {j3['at_first']} {j3['at_second']}")

    # ---- 11-14 --------------------------------------------------------------
    check("11 the group: the first value of the cell of the record that named the end",
          cells["group"] == ["LOCUS1", "not applicable", "not applicable", "LOCUS1"],
          str(cells["group"]))
    check("11 and how many rows of the table share it",
          cells["group_rows"] == ["2", "not applicable", "not applicable", "2"],
          str(cells["group_rows"]))
    check("12 a stated cell flags a record; the reason says on how many records",
          (x1["flag"], x1["why_flag"]) == ("yes", "matched in part (1 of 2 records)"), x1["why_flag"])
    check("12 a condition flags a record, with the reason of the rule",
          (j3["flag"], j3["why_flag"]) == ("yes", "lies outside (1 of 2 records)"), j3["why_flag"])
    check("12 no flag: no, and none", (j4["flag"], j4["why_flag"]) == ("no", "none"), j4["why_flag"])
    check("13 the rank of a value is the one of the table of styles",
          (x1["tier_rank"], j3["tier_rank"]) == ("1", "2"), f"{x1['tier_rank']} {j3['tier_rank']}")
    rows = [list(r) for r in ROWS]
    rows[4][HEADER.index("name")] = "a name"
    _n, with_other = made(rows=rows)
    check("13 a value without a style ranks after every value that has one",
          with_other["named_tier"][2] == "other" and with_other["tier_rank"][2] == "3",
          f"{with_other['named_tier'][2]} {with_other['tier_rank'][2]}")
    check("13 nothing stated has no rank", j4["tier_rank"] == "not stated", j4["tier_rank"])
    check("13b best: the stated cell of the records that ranks first in the table of styles, "
          "whichever record leads",
          (x1["best_tier"], j3["best_tier"]) == ("top", "low"),
          f"{x1['best_tier']} {j3['best_tier']}")
    rows = [list(r) for r in ROWS]
    rows[1][HEADER.index("tier")] = "low"
    _n, two_ranked = made(rows=rows)
    check("13b best: of two listed values, the one with the lower rank, not the lead record's",
          two_ranked["best_tier"][0] == "top", two_ranked["best_tier"][0])
    check("13b best: no cell among the listed values: the first stated cell; none stated: nothing",
          (j4["best_tier"], cells["best_tier"][3]) == ("other", "not stated"),
          f"{j4['best_tier']} {cells['best_tier'][3]}")
    check("14 no cell of the new table is empty",
          all(cell != "" for name in names for cell in cells[name]))
    check("14 every column has one cell per row",
          all(len(cells[name]) == 4 for name in names))

    # ---- 15 -----------------------------------------------------------------
    rows = [list(r) for r in ROWS]
    rows[4][HEADER.index("jn")] = "X1"
    got = refused(rows=rows)
    check("15 one id given by two alternatives is refused", got is not None and "X1" in got, str(got))
    rows = [list(r) for r in ROWS]
    rows[1][HEADER.index("chrom_a")] = "ctgD"
    got = refused(rows=rows)
    check("15 records of one id that lie on other chromosomes are refused",
          got is not None and "same chromosomes" in got, str(got))
    rows = [list(r) for r in ROWS]
    rows[5][HEADER.index("jn")] = ""
    got = refused(rows=rows)
    check("15 a row without an id is refused, with its number",
          got is not None and "row 6" in got, str(got))
    got = refused(specs=[("id", "key"), ("r", "rank tier_of"), ("tier_of", "named tier")])
    check("15 a rank of a column that is not made before it is refused",
          got is not None and "before it" in got, str(got))
    got = refused(specs=[("id", "key"), ("id", "count")])
    check("15 a column made twice is refused", got is not None and "twice" in got, str(got))
    got = refused(rules={"key": "jn"}, specs=[("id", "key"), ("c", "side_a chrom_?")])
    check("15 a column of an end without the rule sides is refused",
          got is not None and "sides" in got, str(got))
    got = refused(specs=[("id", "key"), ("c", "median reads")])
    check("15 a way that is not one is refused", got is not None and "median" in got, str(got))
    got = refused(specs=[("id", "key"), ("c", "lead no_such_column")])
    check("15 a column the source lacks is refused, by name",
          got is not None and "no_such_column" in got, str(got))
    got = refused(rules={"nothing": "not stated"})
    check("15 rules without a key are refused", got is not None and "key" in got, str(got))

    # ---- the tier of a single-gene lesion: "why" stands here for the column of the lesion ----
    held = source()
    held["why"] = ["none", "LOST-del (fraction of gene deleted 78%)", "LOST-del", "none", "OTHER-del", "none"]
    specs = [("id", "key"), ("tier", "named_or_lesion tier | why")]
    _names, cells = et.derive(held, len(ROWS), RULES, specs, {}, WORDS, NO_PAGE, "the test table", {"LOST-del": "risk"})
    _names, bare = et.derive(source(), len(ROWS), RULES, [("id", "key"), ("tier", "named tier")], {}, WORDS, NO_PAGE)
    named = bare["tier"]
    check("17 a name keeps its tier, an event without one takes that of its lesion, one the table of the lesions does not hold takes none",
          cells["tier"] == [t if t != "not stated" else "risk" if i in ("X1", "J3") else "not stated" for i, t in zip(bare["id"], named)]
          and cells["tier"][2] == "not stated", str((cells["tier"], named)))
    _names, cells = et.derive(held, len(ROWS), RULES, specs, {}, WORDS, NO_PAGE)
    check("17 without the table of the lesions the tiers are those of the names", cells["tier"] == named, str(cells["tier"]))

    # ---- 16 -----------------------------------------------------------------
    order = et.group_order([3, 0, 2, 1, 4], {0: "g", 1: None, 2: "g", 3: None, 4: "h"})
    check("16 the rows of a group are drawn together at the place of the first of them",
          order == [(None, [3]), ("g", [0, 2]), (None, [1]), ("h", [4])], str(order))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
