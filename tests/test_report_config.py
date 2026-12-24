#!/usr/bin/env python3
"""
test_report_config.py

Tests the asset tables that say what the report of a case shows, and their
reader (bin/report_builder/report_config.py). The starting view of every
table is data: these checks hold the reader to the grammar the tables are
written in, and the repository's tables to each other.

Every value is made up. No patient data.

The starting view, as written in a cell
---------------------------------------
  1. column = a | b; column != a          a filter on values
  2. column >= 3; column <= 9             a filter on a number; both on one
                                          column are one range
  3. column ~ text                        a filter on text
  4. none                                 every row
  5. two conditions on one column; a      refused, with the cell named
     condition that is not one
  6. column:desc, column                  a sort on two columns; asc when
                                          not said
  7. a sort that names a column twice;    refused
     a direction that is not one
Links and pages
---------------
  8. pages:folder; locus:chrom,pos/pos;   the folder of the pages, the
     text:open                            columns of the locus, the words
  9. a link with a part missing or a      refused
     folder outside the report
 10. folder=kind                          where the pages of a table go and
                                          which kind of file they are
The tables of the repository
----------------------------
 11. they load                            twelve tabs, one of them first
 12. every table                          is on a tab; its kinds are kinds
                                          of the inputs table; its key
                                          columns are named; its pages are
                                          a kind of the inputs table
 13. every listed column                  belongs to a table; no column
                                          twice; a link goes to the pages
                                          of its table
 14. the starting columns                 in the order of the table
 15. the words                            "not assessed" and its kin are
                                          there; the wording the builder
                                          asks for is there
 16. no cell of any of them is empty
Tables that are wrong
---------------------
 17. a table on a tab that is not there;  refused, each with what is wrong
     a kind that is not a kind; a column
     of a table that is not there; a tab
     named twice; two first tabs
"""

import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import report_config as rc  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def refused(function, *args):
    try:
        function(*args)
    except rc.ConfigError as exc:
        return str(exc)
    return None


def main():
    # ---- 1-5 ----------------------------------------------------------------
    check("1 a filter on values",
          rc.parse_filter("default_view = yes") == {"default_view": {"kind": "in", "values": ["yes"]}})
    check("1 several values, and none of them",
          rc.parse_filter("kind = DEL | TRA; tier != none | not assessed")
          == {"kind": {"kind": "in", "values": ["DEL", "TRA"]},
              "tier": {"kind": "not_in", "values": ["none", "not assessed"]}})
    check("2 a number at least",
          rc.parse_filter("molecules >= 3") == {"molecules": {"kind": "range", "min": 3, "max": None,
                                                              "words": "keep"}})
    check("2 at least and at most on one column are one range",
          rc.parse_filter("vaf >= 0.05; vaf <= 0.5")
          == {"vaf": {"kind": "range", "min": 0.05, "max": 0.5, "words": "keep"}})
    check("3 a filter on text",
          rc.parse_filter("note ~ split reads") == {"note": {"kind": "contains", "text": "split reads"}})
    check("4 none is every row", rc.parse_filter("none") == {} and rc.parse_sort("none") == [])
    for name, cell in (("two conditions on one column", "a = x; a = y"),
                       ("two lower limits", "a >= 1; a >= 2"),
                       ("a value and a number on one column", "a = x; a >= 2"),
                       ("no value", "a ="), ("no sign", "a yes"),
                       ("a limit that is not a number", "a >= many")):
        got = refused(rc.parse_filter, cell, "table t, default_filter")
        check(f"5 {name} is refused, with the cell named",
              got is not None and "table t, default_filter" in got, str(got))

    # ---- 6-7 ----------------------------------------------------------------
    check("6 a sort on two columns",
          rc.parse_sort("molecules:desc, start") == [{"column": "molecules", "dir": "desc"},
                                                     {"column": "start", "dir": "asc"}])
    for name, cell in (("a column twice", "a:asc, a:desc"), ("a direction that is not one", "a:down"),
                       ("no column", ":asc")):
        check(f"7 {name} is refused", refused(rc.parse_sort, cell) is not None)

    # ---- 8-10 ---------------------------------------------------------------
    link = rc.parse_link("pages:igv/junctions; locus:chrom_a,pos_a; text:open")
    check("8 a link", link == {"folder": "igv/junctions", "chromosome": "chrom_a",
                               "positions": ["pos_a"], "text": "open"}, str(link))
    check("8 two position columns, the first that holds a number is used",
          rc.parse_link("pages:igv/d; locus:chrom,ref_pos/acceptor_pos; text:open")["positions"]
          == ["ref_pos", "acceptor_pos"])
    check("8 none is no link", rc.parse_link("none") is None)
    for name, cell in (("no locus", "pages:igv/x; text:open"), ("no position", "pages:igv/x; locus:chrom; text:open"),
                       ("a folder above the report", "pages:../x; locus:c,p; text:open"),
                       ("an address", "pages:https://x/y; locus:c,p; text:open"),
                       ("a part twice", "pages:a; pages:b; locus:c,p; text:open")):
        check(f"9 {name} is refused", refused(rc.parse_link, cell) is not None)
    check("10 the pages of a table", rc.parse_pages("igv/junctions=igv_junction_pages")
          == ("igv/junctions", "igv_junction_pages") and rc.parse_pages("none") is None)
    for name, cell in (("no kind", "igv/junctions"), ("a folder above the report", "../x=kind"),
                       ("a kind that is not a name", "igv/x=Not A Kind")):
        check(f"10 {name} is refused", refused(rc.parse_pages, cell) is not None)

    # ---- 11-16 --------------------------------------------------------------
    cfg = rc.ReportConfig(REPO / "assets")
    check("11 twelve tabs in their order",
          [t["order"] for t in cfg.tabs] == list(range(1, 13)), str([t["id"] for t in cfg.tabs]))
    check("11 one tab is first", [t["id"] for t in cfg.tabs if t["first"]] == ["rearrangements"])
    tabs = {t["id"] for t in cfg.tabs}
    check("12 there are tables", len(cfg.tables) >= 2)
    for table in cfg.tables:
        where = f"12 table {table['id']}"
        check(f"{where}: on a tab", table["tab"] in tabs)
        check(f"{where}: its kinds are tables of the inputs",
              all(cfg.inputs[k]["use"] == "table" for k in table["kinds"]),
              str([(k, cfg.inputs[k]["use"]) for k in table["kinds"]]))
        check(f"{where}: its kinds are read by its tab",
              all(table["tab"] in cfg.inputs[k]["tabs"].split(",") for k in table["kinds"]),
              str([(k, cfg.inputs[k]["tabs"]) for k in table["kinds"]]))
        check(f"{where}: key columns are named", table["key"] and all(table["key"]))
        if table["pages"]:
            check(f"{where}: its pages are pages of the inputs, read by its tab",
                  cfg.inputs[table["pages"][1]]["use"] == "page"
                  and table["tab"] in cfg.inputs[table["pages"][1]]["tabs"].split(","))
        listed = cfg.columns[table["id"]]
        names = [c["column"] for c in listed]
        check(f"13 table {table['id']}: columns are listed, none twice",
              len(names) > 0 and len(set(names)) == len(names))
        check(f"13 table {table['id']}: some columns start shown, some go to the final report",
              any(c["shown"] for c in listed) and any(c["final"] for c in listed))
        for column in listed:
            if column["link"]:
                check(f"13 {table['id']}.{column['column']}: links to the pages of its table",
                      table["pages"] is not None and column["link"]["folder"] == table["pages"][0],
                      str(column["link"]))
        orders = [c["order"] for c in listed]
        check(f"14 table {table['id']}: the columns are in their order", orders == sorted(orders)
              and len(set(orders)) == len(orders), str(orders))
        check(f"12 table {table['id']}: the starting view names listed columns",
              all(n in names or n in table["key"] for n in list(table["default_filters"])
                  + [s["column"] for s in table["default_sort"]]),
              str(list(table["default_filters"])))
    check("15 the words that are not a value",
          {"not assessed", "not applicable", "not counted", "not run"} <= set(cfg.words), str(cfg.words))
    wording = {r["text"] for r in rc.read_asset(REPO / "assets" / "report_texts.tsv", ["text", "wording"])}
    check("15 the wording the builder asks for", {"final_statement", "no_page", "not_run"} <= wording,
          str(wording))
    empty = []
    for name in ("tabs", "tables", "columns", "words", "texts"):
        path = REPO / "assets" / f"report_{name}.tsv"
        lines = [ln.rstrip("\n") for ln in open(path) if not ln.startswith("#")]
        width = len(lines[0].split("\t"))
        for number, line in enumerate(lines[1:], 2):
            cells = line.split("\t")
            if len(cells) != width or any(c.strip() == "" or c != c.strip() for c in cells):
                empty.append(f"{path.name} row {number}")
    check("16 no cell of the report's asset tables is empty or padded", not empty, str(empty[:3]))

    # ---- 17 -----------------------------------------------------------------
    tmp = Path(tempfile.mkdtemp(prefix="report_config_"))
    try:
        def broken(name, change):
            folder = tmp / name
            folder.mkdir()
            for path in (REPO / "assets").glob("report_*.tsv"):
                shutil.copy(path, folder / path.name)
            file, old, new = change
            text = (folder / file).read_text()
            assert old in text, (file, old)
            (folder / file).write_text(text.replace(old, new, 1))
            return refused(rc.ReportConfig, folder)

        for name, change, word in (
                ("a table on a tab that is not there",
                 ("report_tables.tsv", "junctions\trearrangements\t", "junctions\tno_such_tab\t"), "no_such_tab"),
                ("a kind that is not a kind",
                 ("report_tables.tsv", "\tJunctions\tjunctions\t", "\tJunctions\tno_such_kind\t"), "no_such_kind"),
                ("a column of a table that is not there",
                 ("report_columns.tsv", "junctions\tsv_type\t", "no_such_table\tsv_type\t"), "no_such_table"),
                ("a tab named twice",
                 ("report_tabs.tsv", "files\t12\t", "igv\t12\t"), "twice"),
                ("two first tabs",
                 ("report_tabs.tsv", "Overview\tno\t", "Overview\tyes\t"), "first"),
                ("a starting filter that is not one",
                 ("report_tables.tsv", "default_view = yes", "default_view is yes"), "default_filter"),
                ("an empty cell",
                 ("report_words.tsv", "not counted\tnothing was counted for the row", "not counted\t"), "empty")):
            got = broken(name.replace(" ", "_"), change)
            check(f"17 {name} is refused", got is not None and word in got, str(got))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
