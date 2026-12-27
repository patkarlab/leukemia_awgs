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
                                          of its table, or of the table
                                          its table is made from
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
     named twice; two first tabs; a row
     of controls that does not start on
     the starting view; a cell of a kind
     that is not one
The forms of the repository
---------------------------
 18. a table made from another            every column that is made is
                                          listed and no other; the two
                                          are read from the same kinds
 19. a table shown as events              the cells of a row read listed
                                          columns that the final report
                                          prints; a heading sorts on a
                                          listed column; the cells of a
                                          record read listed columns of
                                          the table the rows are made
                                          from; the controls filter
                                          listed columns; the styles and
                                          the units are of listed columns
 20. the row of controls                  one set of Show buttons, one of
                                          them the start; a box offers
                                          "any" and starts on it; its
                                          quick buttons are whole numbers
 21. a table folded away                  is not the first table of its
                                          tab, and says what it holds
Rows that are chosen, tables that follow, pictures and figures
--------------------------------------------------------------
 22. a table on which a row is chosen     its key is the column that names
                                          the row; the row it starts on is
                                          read from a kind of the inputs
                                          table; its lines and cards are
                                          listed columns, the lines printed
                                          in the final report; it has the
                                          words the page says about a choice
 23. a table that follows a choice        by one of its key columns, which
                                          its starting view does not filter
 24. the pictures of rows                 of a kind whose path has one *
 25. a figure                             is on a tab, beside no table of
                                          its order; its tracks read kinds
                                          that are drawn; what is drawn
                                          over a track is a column of a
                                          table of the report, coloured by
                                          a column that has styles
 26. rules of these kinds that are        refused, each with what is wrong
     wrong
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
    plain = rc.parse_link("pages:addons/pages; locus:none; text:open the tool's page")
    check("8 a link to a page that shows no place of the genome",
          plain == {"folder": "addons/pages", "chromosome": None, "positions": [],
                    "text": "open the tool's page"}, str(plain))
    check("8 such a link needs no column of its row; a link to a place needs its columns",
          rc.locus_columns(plain) == [] and rc.locus_columns(link) == ["chrom_a", "pos_a"]
          and rc.locus_columns(rc.parse_link("pages:igv/d; locus:chrom,ref_pos/acceptor_pos; text:open"))
          == ["chrom", "ref_pos", "acceptor_pos"])
    for name, cell in (("no locus", "pages:igv/x; text:open"), ("no position", "pages:igv/x; locus:chrom; text:open"),
                       ("a folder above the report", "pages:../x; locus:c,p; text:open"),
                       ("an address", "pages:https://x/y; locus:c,p; text:open"),
                       ("a part twice", "pages:a; pages:b; locus:c,p; text:open")):
        check(f"9 {name} is refused", refused(rc.parse_link, cell) is not None)
    check("10 the pages of a table", rc.parse_pages("igv/junctions=igv_junction_pages")
          == ("igv/junctions", "igv_junction_pages") and rc.parse_pages("none") is None)
    several = rc.parse_pages("addons/pages=first_pages | second_pages")
    check("10 the pages of a table read from several kinds may come from several kinds",
          several == ("addons/pages", "first_pages|second_pages")
          and rc.page_kinds(several) == ["first_pages", "second_pages"]
          and rc.page_kinds(rc.parse_pages("igv/junctions=igv_junction_pages")) == ["igv_junction_pages"]
          and rc.page_kinds(None) == [], str(several))
    for name, cell in (("no kind", "igv/junctions"), ("a folder above the report", "../x=kind"),
                       ("a kind that is not a name", "igv/x=Not A Kind"),
                       ("a kind named twice", "igv/x=one_kind|one_kind"),
                       ("a kind that is not a name among several", "igv/x=one_kind|Not A Kind")):
        check(f"10 {name} is refused", refused(rc.parse_pages, cell) is not None)

    # ---- 11-16 --------------------------------------------------------------
    cfg = rc.ReportConfig(REPO / "assets")
    check("11 twelve tabs in their order",
          [t["order"] for t in cfg.tabs] == list(range(1, 13)), str([t["id"] for t in cfg.tabs]))
    check("11 one tab is first", [t["id"] for t in cfg.tabs if t["first"]] == ["overview"])
    tabs = {t["id"] for t in cfg.tabs}
    by_id = {t["id"]: t for t in cfg.tables}
    check("12 there are tables", len(cfg.tables) >= 2)
    for table in cfg.tables:
        where = f"12 table {table['id']}"
        check(f"{where}: on a tab", table["tab"] in tabs)
        check(f"{where}: its kinds are tables of the inputs",
              all(cfg.inputs[k]["use"] == ("page" if (cfg.forms.get(table["id"]) or {}).get("index_of") else "table")
                  for k in table["kinds"]),
              str([(k, cfg.inputs[k]["use"]) for k in table["kinds"]]))
        check(f"{where}: its kinds are read by its tab",
              all(table["tab"] in cfg.inputs[k]["tabs"].split(",") for k in table["kinds"]),
              str([(k, cfg.inputs[k]["tabs"]) for k in table["kinds"]]))
        check(f"{where}: key columns are named", table["key"] and all(table["key"]))
        # The page shows about 147 letters on a line of an introduction
        # (tests/test_report_browser_variants.py counts the lines in the page).
        most = 290 if cfg.form_of(table["id"])["shape"] == "browser" else 400
        check(f"{where}: its introduction is short, {most} letters at most; the rest stands in how_to_read",
              len(table["about"]) <= most, str(len(table["about"])))
        if table["pages"]:
            check(f"{where}: its pages are pages of the inputs, read by its tab",
                  all(cfg.inputs[kind]["use"] == "page"
                      and table["tab"] in cfg.inputs[kind]["tabs"].split(",")
                      for kind in rc.page_kinds(table["pages"])))
        listed = cfg.columns[table["id"]]
        names = [c["column"] for c in listed]
        check(f"13 table {table['id']}: columns are listed, none twice",
              len(names) > 0 and len(set(names)) == len(names))
        check(f"13 table {table['id']}: some columns start shown, some go to the final report",
              any(c["shown"] for c in listed) and any(c["final"] for c in listed))
        # a table made from another has no pages of its own: its links lead
        # to the pages of the table it is made from
        form = cfg.forms.get(table["id"]) or {}
        made_from = form.get("made_from")
        pages_of = by_id[made_from] if made_from else table
        indexed = [by_id[name] for name, _called, _columns in form.get("index_of") or []]
        for column in listed:
            if column["link"]:
                check(f"13 {table['id']}.{column['column']}: links to the pages of its table, or of "
                      f"the table it is made from",
                      # an index of pages links below the folder that holds
                      # the pages of every table it lists
                      all(t["pages"][0].startswith(column["link"]["folder"] + "/") for t in indexed)
                      if indexed else pages_of["pages"] is not None
                      and column["link"]["folder"] == pages_of["pages"][0], str(column["link"]))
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
    for name in ("tabs", "tables", "columns", "words", "texts") + rc.FORM_FILES:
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
                 ("report_tables.tsv", "\tOther junctions\tjunctions\t",
                  "\tOther junctions\tno_such_kind\t"), "no_such_kind"),
                ("a column of a table that is not there",
                 ("report_columns.tsv", "junctions|germline_gene_sv\tsv_type\t", "no_such_table\tsv_type\t"),
                 "no_such_table"),
                ("a tab named twice",
                 ("report_tabs.tsv", "files\t12\t", "igv\t12\t"), "twice"),
                ("two first tabs",
                 ("report_tabs.tsv", "Files\tno\t", "Files\tyes\t"), "first"),
                ("a starting filter that is not one",
                 ("report_tables.tsv", "default_view = yes", "default_view is yes"), "default_filter"),
                ("a row of controls that does not start on the starting view",
                 ("report_form_controls.tsv", "\tcallers_n\t1|2|3|4\t1\t", "\tcallers_n\t1|2|3|4\t2\t"),
                 "would not start on the starting view"),
                ("a cell of a kind that is not one",
                 ("report_form_cells.tsv", "\tside\t", "\tno_such_kind\t"), "no_such_kind"),
                ("a table made from a table that is not there",
                 ("report_forms.tsv", "\tmade_from\tjunctions\t", "\tmade_from\tno_such_table\t"),
                 "not a table read from files"),
                ("a printed column that the table does not list",
                 ("report_forms.tsv", "gene_regions\treport_columns\tregion|", "gene_regions\treport_columns\tno_such_column|"),
                 "no_such_column"),
                ("an index of a table without pages",
                 ("report_forms.tsv", "\tindex_of\tjunctions as ", "\tindex_of\tgene_regions as "), "index_of"),
                ("a chart of a table that is not there",
                 ("report_charts.tsv", "\tdata\tqc_region_depth\t", "\tdata\tno_such_table\t"), "a table of the same tab"),
                ("findings without columns for an excluded row",
                 ("report_forms.tsv", "gene_regions\texcluded_columns\t", "gene_regions\tstat:nothing\t"), "no excluded_columns"),
                ("an empty cell",
                 ("report_words.tsv", "not counted\tnothing was counted for the row", "not counted\t"), "empty")):
            got = broken(name.replace(" ", "_"), change)
            check(f"17 {name} is refused", got is not None and word in got, str(got))
        folder = tmp / "some_form_tables"
        folder.mkdir()
        for path in (REPO / "assets").glob("report_*.tsv"):
            if path.name != "report_value_styles.tsv":
                shutil.copy(path, folder / path.name)
        got = refused(rc.ReportConfig, folder)
        check("17 the asset tables of the forms are read together or not at all",
              got is not None and "report_value_styles.tsv" in got, str(got))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # ---- 18-21 --------------------------------------------------------------
    check("18 the repository has forms: tables shown as events, tables kept as grids",
          {f["shape"] for f in cfg.forms.values()} == set(rc.SHAPES), str(sorted(cfg.forms)))
    order_on_tab = {}
    for table in cfg.tables:
        order_on_tab.setdefault(table["tab"], []).append(table["id"])
    for tid, form in cfg.forms.items():
        table = by_id[tid]
        names = [c["column"] for c in cfg.columns[tid]]
        final = {c["column"] for c in cfg.columns[tid] if c["final"]}
        source = form["made_from"]
        source_names = [c["column"] for c in cfg.columns[source]] if source else []
        if source:
            made = [column for column, _how in form["specs"]]
            check(f"18 {tid}: every column that is made is listed, and no other",
                  sorted(made) == sorted(names) and len(set(made)) == len(made),
                  str(sorted(set(made) ^ set(names))))
            check(f"18 {tid}: it is read from the kinds of {source}, and has no pages of its own",
                  table["kinds"] == by_id[source]["kinds"] and table["pages"] is None)
            check(f"18 {tid}: its key is a column that is made", set(table["key"]) <= set(made),
                  str(table["key"]))
        if form["shape"] == "events":
            row_cells, record_cells = form["cells"]["row"], form["cells"]["record"]
            absent = [f"{c['cell']}.{n}" for c in row_cells for n in c["columns"] if n not in names]
            check(f"19 {tid}: the cells of a row read listed columns", not absent, str(absent))
            unprinted = [f"{c['cell']}.{n}" for c in row_cells for n in c["columns"]
                         if n in names and n not in final]
            check(f"19 {tid}: and every one of them is printed in the final report", not unprinted,
                  str(unprinted))
            sorts = [c["sort"]["column"] for c in row_cells if c["sort"]]
            check(f"19 {tid}: a heading sorts on a listed column, and some headings sort",
                  len(sorts) > 0 and all(n in names for n in sorts), str(sorts))
            check(f"19 {tid}: a row can be opened and can be included",
                  [c["kind"] for c in row_cells].count("open") == 1
                  and [c["kind"] for c in row_cells].count("include") == 1,
                  str([c["kind"] for c in row_cells]))
            absent = [f"{c['cell']}.{pattern.replace('?', end)}" for c in record_cells
                      for pattern in c["columns"] for end in (("a", "b") if "?" in pattern else ("",))
                      if pattern.replace("?", end) not in source_names]
            check(f"19 {tid}: the cells of a record read listed columns of the table it is made from",
                  not absent, str(absent))
            filtered = [c["column"] for c in form["controls"] if c["kind"] != "show"] \
                + sorted({n for c in form["controls"] if c["kind"] == "show"
                          for b in c["buttons"] for n in b["filters"]})
            check(f"19 {tid}: the controls filter listed columns",
                  len(filtered) > 0 and all(n in names for n in filtered), str(filtered))
            units = [name for _order, name, _wording in form["texts"].get("unit", [])]
            check(f"19 {tid}: a unit is of a listed column",
                  all(n in names or n in source_names for n in units), str(units))
            show = [c for c in form["controls"] if c["kind"] == "show"]
            check(f"20 {tid}: one set of Show buttons, one of them the start, the last shows every row",
                  len(show) == 1 and sum(b["start"] for b in show[0]["buttons"]) == 1
                  and show[0]["buttons"][-1]["filters"] == {}, str(show)[:200])
            for control in form["controls"]:
                if control["kind"] in rc.TYPED_KINDS:
                    whole = control["kind"] not in rc.ANY_NUMBER_KINDS
                    check(f"20 {tid}.{control['name']}: a box offers any, starts on it, and its quick "
                          f"buttons are numbers in their order, whole ones where it takes no other",
                          control["values"][0] == rc.ANY and control["start"] == rc.ANY
                          and all(isinstance(v, int) or (not whole and isinstance(v, float))
                                  for v in control["values"][1:])
                          and control["values"][1:] == sorted(control["values"][1:]),
                          str(control["values"]))
                if control["kind"] == "steps":
                    check(f"20 {tid}.{control['name']}: the steps are whole numbers in their order",
                          control["values"] == sorted(control["values"]), str(control["values"]))
        for column in cfg.styles.get(tid, {}):
            check(f"19 {tid}: the style of {column} is of a listed column, of the table or of the "
                  f"table it is made from", column in names or column in source_names)
        if form["folded"]:
            check(f"21 {tid}: a table folded away is not the first of its tab, and says what it holds",
                  order_on_tab[table["tab"]][0] != tid and [n for _o, n, _w in form["texts"]["folded"]] in (["line"], ["line", "show", "hide"]))
        if form["detail"]:
            # The groups an opened row lists its columns under: every name of
            # a group fits a listed column, and no name is there twice.
            import fnmatch
            listed = [c["column"] for c in cfg.columns[tid]]
            idle = [f"{g['heading']}: {p}" for g in form["detail"] for p in g["patterns"]
                    if not fnmatch.filter(listed, p)]
            every = [p for g in form["detail"] for p in g["patterns"]]
            check(f"21 {tid}: every name of a group of an opened row fits a listed column, and none "
                  f"stands twice", not idle and len(set(every)) == len(every), str(idle))
            first = {}
            for name in listed:
                for g in form["detail"]:
                    if any(fnmatch.fnmatchcase(name, p) for p in g["patterns"]):
                        first.setdefault(name, g["heading"])
            check(f"21 {tid}: no group of an opened row is left without a column by the groups before it",
                  set(first.values()) == {g["heading"] for g in form["detail"]},
                  str({g["heading"] for g in form["detail"]} - set(first.values())))
    check("21 the repository has a table whose opened row lists its columns in groups",
          any(form["detail"] for form in cfg.forms.values()))

    # A row of an asset table of the forms whose table cell names several
    # tables stands for each of them.
    shared = {}
    for file in ("forms", "form_controls", "form_texts", "value_styles", "event_columns", "form_cells"):
        for ln in (REPO / "assets" / f"report_{file}.tsv").read_text().split("\n"):
            cells = ln.split("\t")
            if ln and not ln.startswith("#") and "|" in cells[0]:
                shared.setdefault(file, []).append(cells)
    check("21 the repository has rows of the forms that stand for several tables",
          bool(shared.get("forms")) and bool(shared.get("form_controls")) and bool(shared.get("value_styles")),
          str(sorted(shared)))
    for cells in shared.get("forms", []):
        tables = cells[0].split("|")
        if cells[1].startswith("detail:"):
            heading = cells[2].split(";")[0].strip()
            ok = all(any(g["heading"] == heading for g in cfg.forms[t]["detail"]) for t in tables)
        elif cells[1] == "shape":
            ok = all(cfg.forms[t]["shape"] == cells[2] for t in tables)
        elif rc.is_browser_rule(cells[1]):
            # A rule of a browser is read into the browser of the form
            # (tests/test_report_variant_browser.py holds each to its row).
            ok = all(cfg.forms[t]["shape"] == "browser" and cfg.forms[t].get("browser") for t in tables)
        else:
            # A rule the reader keeps as it stands, or one it has read into a
            # part of the form of its own name.
            ok = all(cfg.forms[t]["rules"].get(cells[1]) == cells[2] or cfg.forms[t].get(cells[1])
                     for t in tables)
        check(f"21 the rule {cells[1]} of {cells[0]} is a rule of each of its tables", ok, cells[2][:80])
    for cells in shared.get("form_controls", []):
        got = [next((c for c in cfg.forms[t]["controls"] if c["name"] == cells[1]), None)
               for t in cells[0].split("|")]
        check(f"21 the control {cells[1]} ({cells[4]}) of {cells[0]} is a control of each of its tables",
              all(c is not None and (c["kind"] != "show" or any(b["label"] == cells[4] for b in c["buttons"]))
                  for c in got))
    for cells in shared.get("value_styles", []):
        check(f"21 the style of {cells[1]} = {cells[2]} of {cells[0]} is a style of each of its tables",
              all(cfg.styles[t][cells[1]][cells[2]]["style"] == cells[4] for t in cells[0].split("|")))

    # ---- 22-25 --------------------------------------------------------------
    chosen_on = [tid for tid, form in cfg.forms.items() if form["choice"]]
    following = [tid for tid, form in cfg.forms.items() if form["follows"]]
    check("22 the repository has a table on which a row is chosen, and tables that follow it",
          len(chosen_on) > 0 and len(following) > 0, f"{chosen_on} {following}")
    for tid in chosen_on:
        form, table = cfg.forms[tid], by_id[tid]
        choice = form["choice"]
        names = [c["column"] for c in cfg.columns[tid]]
        final = {c["column"] for c in cfg.columns[tid] if c["final"]}
        check(f"22 {tid}: the key of the table is the column that names the chosen row",
              table["key"] == [choice["column"]], str(table["key"]))
        check(f"22 {tid}: the row it starts on is read from a kind of the inputs table that holds facts",
              cfg.inputs[choice["kind"]]["use"] == "facts", choice["kind"])
        check(f"22 {tid}: its lines are listed columns that the final report prints",
              len(choice["lines"]) > 0 and all(n in final for n in choice["lines"]),
              str([n for n in choice["lines"] if n not in final]))
        check(f"22 {tid}: its cards are listed columns", all(n in names for n in choice["cards"]),
              str([n for n in choice["cards"] if n not in names]))
        own = {name for _order, name, _wording in form["texts"].get("label", [])}
        check(f"22 {tid}: it says in its own words what is chosen and what follows",
              {"chosen", "chosen_start", "chosen_other", "follows", "change_drops", "not_chosen"} <= own,
              str(sorted(own)))
    for tid in following:
        form, table = cfg.forms[tid], by_id[tid]
        follows = form["follows"]
        check(f"23 {tid}: it follows a table on which a row is chosen, by one of its key columns",
              follows["table"] in chosen_on and follows["column"] in table["key"], str(follows))
        check(f"23 {tid}: its starting view does not filter that column",
              follows["column"] not in table["default_filters"])
        check(f"23 {tid}: the column is listed, and printed in the final report",
              follows["column"] in {c["column"] for c in cfg.columns[tid] if c["final"]})
    for tid, form in cfg.forms.items():
        if form["pictures"]:
            kind = cfg.inputs[form["pictures"]["kind"]]
            check(f"24 {tid}: its pictures are of a kind of pictures whose path has one *",
                  kind["use"] == "picture" and kind["path"].count("*") == 1, kind["path"])
    check("25 the repository has a figure", len(cfg.figures) > 0)
    for figure in cfg.figures:
        fid = figure["id"]
        orders = [t["order"] for t in cfg.tables if t["tab"] == figure["tab"]]
        check(f"25 {fid}: no table of its tab has its order", figure["order"] not in orders,
              f"{figure['order']} {orders}")
        check(f"25 {fid}: its tracks are in their order, each named once",
              [t["order"] for t in figure["tracks"]] == sorted({t["order"] for t in figure["tracks"]}))
        for track in figure["tracks"]:
            where = f"25 {fid}.{track['id']}"
            check(f"{where}: it reads a kind that is drawn", cfg.inputs[track["kind"]]["use"] == "drawn",
                  track["kind"])
            over = track["overlay"]
            if over:
                names = {c["column"] for c in cfg.columns[over["table"]]}
                needed = [over[k] for k in ("value", "chrom", "start", "end", "state")]
                check(f"{where}: what is drawn over it reads listed columns of {over['table']}",
                      all(n in names for n in needed), str([n for n in needed if n not in names]))
                check(f"{where}: the column that colours it has styles",
                      over["state"] in cfg.styles.get(over["table"], {}), over["state"])
                check(f"{where}: a mirrored line is drawn on a scale from 0 to 1",
                      not over["mirror"] or (track["range"]["kind"] == "fixed"
                                             and (track["range"]["low"], track["range"]["high"]) == (0, 1)))

    # ---- 26 -----------------------------------------------------------------
    tmp = Path(tempfile.mkdtemp(prefix="report_config_"))
    try:
        def changed(name, changes):
            folder = tmp / name
            folder.mkdir()
            for path in (REPO / "assets").glob("report_*.tsv"):
                shutil.copy(path, folder / path.name)
            for file, old, new in changes:
                text = (folder / file).read_text()
                assert text.count(old) >= 1, (file, old)
                (folder / file).write_text(text.replace(old, new, 1))
            return refused(rc.ReportConfig, folder)

        one = chosen_on[0]
        follower = following[0]
        choice = cfg.forms[one]["choice"]
        by = cfg.forms[follower]["follows"]["column"]
        start = f"{one}\tchoice_start\t"
        start_cell = next(l.split("\t")[2] for l in (REPO / "assets" / "report_forms.tsv").read_text().split("\n")
                          if l.startswith(start))
        picture = next(tid for tid, form in cfg.forms.items() if form["pictures"])
        grouped = next(tid for tid, form in cfg.forms.items() if form["detail"])
        events_table = next(tid for tid, form in cfg.forms.items() if form["shape"] == "events")
        # The rows of its groups, as the file holds them: the table cell may
        # name other tables too.
        detail_lines = [l.split("\t") for l in (REPO / "assets" / "report_forms.tsv").read_text().split("\n")
                        if grouped in l.split("\t")[0].split("|") and l.split("\t")[1].startswith("detail:")]
        detail_rows = {cells[1]: cells[2] for cells in detail_lines}
        first_group, second_group = detail_rows["detail:1"], detail_rows["detail:2"]
        grouped = detail_lines[0][0]
        several = next(cells[0] for cells in detail_lines if "|" in cells[0])
        fig = cfg.figures[0]
        track = next(t for t in fig["tracks"] if t["overlay"])
        range_cell = "{kind} {low:g} {high:g}".format(**track["range"])
        line = lambda *cells: "\t".join(str(c) for c in cells)
        for name, changes, word in (
                ("a choice by a column that is not the key of the table",
                 [("report_forms.tsv", line(one, "choice", choice["column"]), line(one, "choice", choice["lines"][0]))],
                 "whose key is that column"),
                ("a choice that does not say where it starts",
                 [("report_forms.tsv", line(one, "choice_start", start_cell), line(one, "choice_start", "somewhere"))],
                 "choice_start is KIND.COLUMN else"),
                ("a choice that starts on a kind that is not one",
                 [("report_forms.tsv", line(one, "choice_start", start_cell),
                   line(one, "choice_start", "no_such_kind.column else " + start_cell.split(" else ")[1]))],
                 "no_such_kind"),
                ("lines of a choice on a table without one",
                 [("report_forms.tsv", line(follower, "follows", ""), line(follower, "choice_lines", "chrom\tx") + "\n"
                   + line(follower, "follows", ""))], "no rule choice"),
                ("a table that follows a table without a choice",
                 [("report_forms.tsv", line(follower, "follows", f"{one} by {by}"),
                   line(follower, "follows", f"junctions by {by}"))], "has no rule choice"),
                ("a table that follows by a column that is not in its key",
                 [("report_forms.tsv", line(follower, "follows", f"{one} by {by}"),
                   line(follower, "follows", f"{one} by no_key_column"))], "not one of the key columns"),
                ("a table that follows by a column its starting view filters",
                 [("report_tables.tsv", line("|".join(by_id[follower]["key"]), "none", "none"),
                   line("|".join(by_id[follower]["key"]), f"{by} = 1", "none"))], "filters that column as well"),
                ("pictures of a kind that is not one",
                 [("report_forms.tsv", line(picture, "pictures", cfg.forms[picture]["pictures"]["kind"] + " by "),
                   line(picture, "pictures", "no_such_kind by "))], "no_such_kind"),
                ("pictures of a kind whose path names one file",
                 [("report_forms.tsv", line(picture, "pictures", cfg.forms[picture]["pictures"]["kind"] + " by "),
                   line(picture, "pictures", choice["kind"] + " by "))], "pictures"),
                ("a table whose name starts like the data of a figure",
                 [("report_tables.tsv", line(follower, by_id[follower]["tab"]),
                   line("figure_" + follower, by_id[follower]["tab"]))], "figure_"),
                ("a figure on a tab that is not there",
                 [("report_figures.tsv", line(fig["id"], fig["tab"], fig["order"]),
                   line(fig["id"], "no_such_tab", fig["order"]))], "no_such_tab"),
                ("a figure with the name of a table",
                 [("report_figures.tsv", line(fig["id"], fig["tab"], fig["order"]),
                   line(one, fig["tab"], fig["order"]))], "a table has that name"),
                ("a track of a kind that is not one",
                 [("report_figures.tsv", line(track["title"], track["kind"]), line(track["title"], "no_such_kind"))],
                 "no_such_kind"),
                ("a scale that is not one",
                 [("report_figures.tsv", line(range_cell, track["overlay"]["table"] + "."),
                   line("wide 0 1", track["overlay"]["table"] + "."))], "range is one of"),
                ("a scale that does not rise",
                 [("report_figures.tsv", line(range_cell, track["overlay"]["table"] + "."),
                   line(track["range"]["kind"] + " 2 1", track["overlay"]["table"] + "."))], "two rising numbers"),
                ("lines drawn from a table that is not there",
                 [("report_figures.tsv", line(range_cell, track["overlay"]["table"] + "."),
                   line(range_cell, "no_such_table."))], "of a table of"),
                ("an interval with one end",
                 [("report_figures.tsv", line("interval_low", "interval_high"), line("interval_low", "none"))],
                 "low and high are given together"),
                ("the rows of one figure with two titles",
                 [("report_figures.tsv", line(fig["id"], fig["tab"], fig["order"], fig["title"]),
                   line(fig["id"], fig["tab"], fig["order"], "Another title"))], "differ in"),
                ("a group of an opened row on a table shown as events",
                 [("report_forms.tsv", line(grouped, "detail:1"), line(events_table, "detail:1"))],
                 "shown as a grid"),
                ("a group of an opened row without its columns",
                 [("report_forms.tsv", line(grouped, "detail:1", first_group),
                   line(grouped, "detail:1", first_group.split(";")[0]))], "Heading; COLUMN"),
                ("a group of an opened row whose column name is not one",
                 [("report_forms.tsv", line(grouped, "detail:1", first_group),
                   line(grouped, "detail:1", first_group + "|two words"))], "Heading; COLUMN"),
                ("two groups of an opened row with one heading",
                 [("report_forms.tsv", line(grouped, "detail:2", second_group),
                   line(grouped, "detail:2", first_group.split(";")[0] + ";" + second_group.split(";")[1]))],
                 "the same heading"),
                ("a row of the forms that names a table twice",
                 [("report_forms.tsv", line(several, "detail:1"),
                   line(several + "|" + several.split("|")[0], "detail:1"))], "a table is named twice"),
                ("a row of the forms that names a table that is not one",
                 [("report_forms.tsv", line(several, "detail:1"), line(several + "|no_such_table", "detail:1"))],
                 "no table no_such_table"),
                ("a group of an opened row whose order is not a number",
                 [("report_forms.tsv", line(grouped, "detail:1"), line(grouped, "detail:first"))],
                 "whole number"),
                ("two controls on one column of a plain table",
                 [("report_form_controls.tsv", line(follower, "min_sites", 2, "box", "Min sites", "on_target_sites"),
                   line(follower, "least_sites", 3, "steps", "Sites", "on_target_sites", "20|40", 20, "made up")
                   + "\n" + line(follower, "min_sites", 2, "box", "Min sites", "on_target_sites"))],
                 "on_target_sites")):
            got = changed(name.replace(" ", "_"), changes)
            check(f"26 {name} is refused", got is not None and word in got, str(got))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
