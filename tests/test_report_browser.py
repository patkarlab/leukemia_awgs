#!/usr/bin/env python3
"""
test_report_browser.py

Opens the constructed example of a case report in a browser without a screen
and uses the page as a reader does: it clicks. What the page then shows is
held to the tables of the report, read here from its data files.

The report is the one of tests/constructed_case/constructed_case.zip: a case
that no patient ever was (tools/make_report_example.py). No report of a
patient is ever opened by this test.

  1. the page opens                               every table at its starting
                                                  view, in its starting order
  2. a click on a column head sorts               ascending, descending, then
                                                  not at all: the order of
                                                  the file
  3. the starting filter can be removed           every row is then counted
  4. a filter on a list of values, a filter on    the rows left are the rows
     a number                                     the tables say
  5. reset                                        back at the starting view
  6. the column chooser                           every column of the source,
                                                  then the starting columns
  7. Include on every table                       one row, then the starting
                                                  view of each table
  8. a row opens                                  with every column
  9. the selection is saved to a file             a selection the command
                                                  line reads, with the rows
                                                  that were ticked
 10. the final report                             one section per table, the
                                                  included rows
 11. the selection is kept when the page is       and comes back from the
     opened again; cleared; loaded from the file  file
 12. an IGV link of each table                    opens a page that draws,
                                                  from the report's own viewer
 13. nothing is asked of any host                 no request but to files of
                                                  the report; no error

The browser is not part of the pipeline. It lives in an environment of its
own (docs/REPORT_TESTS.md): REPORT_TEST_ENV, default the environment on the
laboratory's server. Without it this test fails and says so.

With --shots DIR the pictures of the page are kept there.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
TOP = "constructed_case"

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


# --------------------------------------------------------------------------
# in the browser: run by the Python of the test environment
# --------------------------------------------------------------------------

def drive(report, out_json, shots):
    from playwright.sync_api import sync_playwright

    report = Path(report).resolve()
    seen = {"tables": {}, "errors": [], "outside": []}
    manifest_tables = json.loads(os.environ["REPORT_TABLES"])

    def shot(page, name, full=False):
        if shots:
            page.screenshot(path=str(Path(shots) / name), full_page=full)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1500, "height": 950}, accept_downloads=True)
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:"))
               else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(f"{m.type}: {m.text}")
                if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(f"pageerror: {e}"))
        page.goto(report.as_uri() + "/index.html")

        def sel(table, rest=""):
            return f'.rt[data-table="{table}"] {rest}'.strip()

        def counter(table):
            return page.inner_text(sel(table, ".rt-counter"))

        def keys(table):
            return page.eval_on_selector_all(sel(table, "tbody tr[data-key]"),
                                             "els => els.map(e => e.getAttribute('data-key'))")

        def column(table, name):
            index = page.eval_on_selector_all(
                sel(table, "thead th"),
                "(els, n) => els.findIndex(e => e.getAttribute('data-column') === n)", name)
            return page.eval_on_selector_all(
                sel(table, "tbody tr[data-key]"),
                "(els, i) => els.map(e => e.children[i].textContent)", index)

        def heads(table):
            return page.eval_on_selector_all(
                sel(table, "thead th[data-column]"),
                "els => els.map(e => e.getAttribute('data-column'))")

        first = manifest_tables[0]["id"]
        page.wait_for_selector(sel(first, "tbody tr[data-key]"))
        shot(page, "01_start.png")

        # ---- 1: the start ------------------------------------------------------
        for table in manifest_tables:
            tid = table["id"]
            seen["tables"][tid] = {"start_counter": counter(tid), "start_keys": keys(tid),
                                   "start_heads": heads(tid)}
        seen["final_start"] = page.inner_text("#final-open")

        # ---- 2-6 on the first table --------------------------------------------
        t = seen["tables"][first]
        plan = json.loads(os.environ["REPORT_PLAN"])
        sort_on, list_on, list_value, number_on, number_min = (
            plan["sort"], plan["list"], plan["list_value"], plan["number"], plan["number_min"])
        t["sorted"] = []
        for _ in range(3):
            page.click(sel(first, f'.rt-sort[data-column="{sort_on}"]'))
            t["sorted"].append({"keys": keys(first), "cells": column(first, sort_on)})
        page.click(sel(first, ".rt-chip button"))
        t["no_filter_counter"] = counter(first)
        page.click(sel(first, f'.rt-filter[data-column="{list_on}"]'))
        shot(page, "02_filter_of_a_list.png")
        page.click(sel(first, ".rt-allnone button:text('none')"))
        page.check(sel(first, f'.rt-filter-body input[value="{list_value}"]'))
        page.click(sel(first, '[data-act="apply"]'))
        t["list_counter"] = counter(first)
        t["list_cells"] = sorted(set(column(first, list_on)))
        page.click(sel(first, f'.rt-filter[data-column="{number_on}"]'))
        page.fill(sel(first, '[data-part="min"]'), str(number_min))
        page.click(sel(first, '[data-act="apply"]'))
        t["number_counter"] = counter(first)
        t["number_keys"] = keys(first)
        t["chips"] = page.inner_text(sel(first, ".rt-chips"))
        shot(page, "03_two_filters.png")
        page.click(sel(first, '[data-act="reset"]'))
        t["reset_counter"] = counter(first)
        t["reset_keys"] = keys(first)
        t["reset_disabled"] = page.is_disabled(sel(first, '[data-act="reset"]'))
        page.click(sel(first, '[data-act="columns"]'))
        shot(page, "04_column_chooser.png")
        page.click(sel(first, '[data-act="all-columns"]'))
        t["all_heads"] = heads(first)
        page.click(sel(first, '[data-act="start-columns"]'))
        t["start_again_heads"] = heads(first)
        page.click(sel(first, '[data-act="columns"]'))

        # ---- 7: Include on every table -----------------------------------------
        seen["include"] = []
        for table in manifest_tables:
            tid = table["id"]
            if not seen["tables"][tid]["start_keys"]:
                page.click(sel(tid, ".rt-chip button"))
            page.check(sel(tid, "tbody tr[data-key] .rt-box >> nth=0"))
            seen["include"].append({"table": tid, "after_one": counter(tid),
                                    "final": page.inner_text("#final-open")})
            page.click(sel(tid, '[data-act="include-none"]'))
            if not seen["tables"][tid]["start_keys"]:
                page.click(sel(tid, '[data-act="reset"]'))
        for table in manifest_tables:
            page.click(sel(table["id"], '[data-act="include-default"]'))
            seen["tables"][table["id"]]["included_counter"] = counter(table["id"])
        seen["final_included"] = page.inner_text("#final-open")

        # ---- 8: a row opens ----------------------------------------------------
        page.click(sel(first, "tbody tr[data-key] td:nth-child(3) >> nth=0"))
        t["detail"] = page.inner_text(sel(first, ".rt-detail strong"))
        shot(page, "05_a_row_opened.png", full=True)

        # ---- 9: save -----------------------------------------------------------
        with page.expect_download() as download:
            page.click("#selection-save")
        saved = Path(out_json).with_name("saved.selection.json")
        download.value.save_as(str(saved))
        seen["saved_name"] = download.value.suggested_filename

        # ---- 10: the final report ----------------------------------------------
        page.click("#final-open")
        page.wait_for_selector("#final-report:not([hidden])")
        seen["final_sections"] = page.eval_on_selector_all(
            "#final-body h3", "els => els.map(e => e.textContent)")
        seen["final_rows"] = page.eval_on_selector_all(
            "#final-body table", "els => els.map(e => e.querySelectorAll('tbody tr').length)")
        shot(page, "06_final_report.png", full=True)
        page.click("#final-close")

        # ---- 11: kept, cleared, loaded -----------------------------------------
        page.reload()
        page.wait_for_selector(sel(first, "tbody tr[data-key]"))
        seen["final_after_reload"] = page.inner_text("#final-open")
        for table in manifest_tables:
            page.click(sel(table["id"], '[data-act="include-none"]'))
        seen["final_cleared"] = page.inner_text("#final-open")
        page.set_input_files("#selection-load", str(saved))
        page.wait_for_timeout(400)
        seen["final_loaded"] = page.inner_text("#final-open")

        # ---- 12: an IGV link of each table -------------------------------------
        seen["igv"] = []
        for table in manifest_tables:
            tid = table["id"]
            link = sel(tid, "tbody tr[data-key] a >> nth=0")
            if not page.query_selector(link):
                seen["igv"].append({"table": tid, "href": None})
                continue
            href = page.get_attribute(link, "href")
            with ctx.expect_page() as opened:
                page.click(link)
            igv = opened.value
            igv.on("pageerror", lambda e: seen["errors"].append(f"igv pageerror: {e}"))
            igv.on("console", lambda m: seen["errors"].append(f"igv {m.type}: {m.text}")
                   if m.type == "error" else None)
            igv.wait_for_load_state()
            drawn = 0
            try:
                igv.wait_for_selector("canvas", timeout=20000)
                igv.wait_for_timeout(2500)
                drawn = len(igv.query_selector_all("canvas"))
            except Exception as exc:  # the page did not draw: said below
                seen["errors"].append(f"igv page of {tid} did not draw: {str(exc)[:200]}")
            shot(igv, f"07_igv_page_{tid}.png")
            try:
                loci = igv.evaluate("() => (typeof igvBrowser !== 'undefined' && igvBrowser) "
                                    "? [].concat(igvBrowser.currentLoci()).map(String) : []")
            except Exception as exc:
                loci = [f"not read: {str(exc)[:120]}"]
            seen["igv"].append({"table": tid, "href": href, "canvases": drawn, "loci": loci,
                                "scripts": igv.eval_on_selector_all(
                                    "script[src]", "els => els.map(e => e.getAttribute('src'))")})
            igv.close()
        shot(page, "08_the_page_at_the_end.png")
        browser.close()
    Path(out_json).write_text(json.dumps(seen, indent=1))
    return 0


# --------------------------------------------------------------------------
# the test
# --------------------------------------------------------------------------

def unzip(target):
    with zipfile.ZipFile(ZIP) as zf:
        names = zf.namelist()
        bad = [n for n in names if not n.startswith(TOP + "/") or ".." in n.split("/")]
        if bad:
            raise SystemExit(f"test_report_browser: the zip holds a name outside {TOP}/: {bad[0]}")
        zf.extractall(target)
    return target / TOP


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2], argv[3] if len(argv) > 3 else None)
    shots = Path(argv[argv.index("--shots") + 1]).resolve() if "--shots" in argv else None

    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how "
          "it is made)", python.is_file() and (env_dir / "browsers").is_dir(), str(env_dir))
    check("the constructed example is there", ZIP.is_file(), str(ZIP))
    if FAILURES:
        for failure in FAILURES:
            print(f"FAIL  {failure}")
        print(f"\n{PASSES} passed, {len(FAILURES)} failed")
        return 1

    sys.path.insert(0, str(BUILDER))
    import column_store
    import final_report
    import table_view

    with tempfile.TemporaryDirectory(prefix="report_browser_") as tmp:
        tmp = Path(tmp)
        case = unzip(tmp)
        report = case / "report"
        manifest = final_report.read_manifest(report)
        words = set(manifest["words"])
        built = [t for t in manifest["tables"] if t["status"] == "built"]
        store = {t["id"]: column_store.read_columns(report / "data", t["id"], t["files"], t["rows"])
                 for t in built}

        def key_of(table, row):
            return "|".join(store[table["id"]][k][row] for k in table["key"])

        def rows_of(table, filters, sort):
            needed = set(filters) | {s["column"] for s in sort}
            if not needed:
                return list(range(table["rows"]))
            return list(table_view.evaluate({n: store[table["id"]][n] for n in needed},
                                            {"filters": filters, "sort": sort}, words))

        first = built[0]
        cells = store[first["id"]]
        # What the test clicks on, chosen from the table itself: a column of numbers to
        # sort, a column of few values to filter by a list, a number to filter from.
        shown = first["default_columns"]
        numbers = [n for n in shown
                   if sum(c.isdigit() for c in cells[n]) > 0.8 * first["rows"]
                   and len(set(cells[n])) > 0.5 * first["rows"]]
        lists = [n for n in shown if 2 <= len(set(cells[n])) <= 8
                 and n not in first["default_filters"]]
        check("(the first table has a column of numbers and a column of few values to click on)",
              bool(numbers) and bool(lists), f"{numbers} {lists}")
        if FAILURES:
            for failure in FAILURES:
                print(f"FAIL  {failure}")
            print(f"\n{PASSES} passed, {len(FAILURES)} failed")
            return 1
        sort_on, list_on = numbers[0], lists[0]
        values = sorted(set(cells[list_on]), key=lambda v: (-cells[list_on].count(v), v))
        list_value = values[1]
        middle = sorted(int(c) for c in cells[sort_on] if c.isdigit())
        number_min = middle[len(middle) // 2]
        plan = {"sort": sort_on, "list": list_on, "list_value": list_value,
                "number": sort_on, "number_min": number_min}

        out = tmp / "seen.json"
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"),
                   REPORT_TABLES=json.dumps([{"id": t["id"]} for t in built]),
                   REPORT_PLAN=json.dumps(plan))
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),
                               str(out)] + ([str(shots)] if shots else []),
                              capture_output=True, text=True, env=env, timeout=600)
        check("the browser ran through every step", done.returncode == 0 and out.is_file(),
              (done.stdout + done.stderr)[-900:])
        if not out.is_file():
            for failure in FAILURES:
                print(f"FAIL  {failure}")
            print(f"\n{PASSES} passed, {len(FAILURES)} failed")
            return 1
        seen = json.loads(out.read_text())

        # ---- 1 ----------------------------------------------------------------
        total_default = 0
        for table in built:
            tid, got = table["id"], seen["tables"][table["id"]]
            start = rows_of(table, table["default_filters"], table["default_sort"])
            total_default += len(start)
            check(f"1 {tid}: the counter at the start",
                  got["start_counter"] == f"showing {len(start)} of {table['rows']} rows; 0 included",
                  got["start_counter"])
            check(f"1 {tid}: the rows of the starting view, in its order",
                  got["start_keys"] == [key_of(table, r) for r in start], str(got["start_keys"])[:200])
            check(f"1 {tid}: the starting columns", got["start_heads"] == table["default_columns"],
                  str(got["start_heads"])[:200])
        check("1 nothing is included at the start", seen["final_start"] == "Final report (0 included)",
              seen["final_start"])

        # ---- 2 ----------------------------------------------------------------
        got = seen["tables"][first["id"]]
        for step, way in enumerate(("asc", "desc")):
            want = rows_of(first, first["default_filters"], [{"column": sort_on, "dir": way}])
            check(f"2 a click on {sort_on} sorts {way}ending",
                  got["sorted"][step]["keys"] == [key_of(first, r) for r in want]
                  and got["sorted"][step]["cells"] == [cells[sort_on][r] for r in want],
                  str(got["sorted"][step]["cells"]))
        check("2 a third click takes the sort away: the rows in the order of the file",
              got["sorted"][2]["keys"]
              == [key_of(first, r) for r in rows_of(first, first["default_filters"], [])],
              str(got["sorted"][2]["keys"])[:200])

        # ---- 3, 4, 5 ------------------------------------------------------------
        check("3 without the starting filter every row is counted",
              got["no_filter_counter"] == f"showing {first['rows']} of {first['rows']} rows; 0 included",
              got["no_filter_counter"])
        by_list = {list_on: {"kind": "in", "values": [list_value]}}
        left = rows_of(first, by_list, first["default_sort"])
        check(f"4 a filter on a list ({list_on} = {list_value}): the rows the table says",
              got["list_counter"] == f"showing {len(left)} of {first['rows']} rows; 0 included"
              and got["list_cells"] == [list_value], f"{got['list_counter']} {got['list_cells']}")
        both = dict(by_list)
        both[sort_on] = {"kind": "range", "min": number_min, "max": None, "words": "keep"}
        left = rows_of(first, both, first["default_sort"])
        check(f"4 and a filter on a number ({sort_on} from {number_min}): the rows the table says",
              got["number_counter"] == f"showing {len(left)} of {first['rows']} rows; 0 included"
              and got["number_keys"] == [key_of(first, r) for r in left][:len(got["number_keys"])]
              and 0 < len(left) < first["rows"], f"{got['number_counter']} {len(left)}")
        check("4 each filter in force is named above the table",
              list_value in got["chips"] and str(number_min) in got["chips"], got["chips"])
        check("5 reset: the starting view again, and nothing left to reset",
              got["reset_counter"] == got["start_counter"] and got["reset_keys"] == got["start_keys"]
              and got["reset_disabled"] is True, got["reset_counter"])

        # ---- 6 ----------------------------------------------------------------
        check("6 the chooser shows every column of the source",
              sorted(got["all_heads"]) == sorted(first["columns"]),
              f"{len(got['all_heads'])} of {len(first['columns'])}")
        check("6 and goes back to the starting columns",
              got["start_again_heads"] == first["default_columns"])

        # ---- 7 ----------------------------------------------------------------
        for one in seen["include"]:
            check(f"7 {one['table']}: a tick on a row includes it",
                  one["after_one"].endswith("; 1 included")
                  and one["final"] == "Final report (1 included)", f"{one['after_one']} {one['final']}")
        for table in built:
            start = rows_of(table, table["default_filters"], table["default_sort"])
            check(f"7 {table['id']}: the starting view is included with one button",
                  seen["tables"][table["id"]]["included_counter"].endswith(f"; {len(start)} included"),
                  seen["tables"][table["id"]]["included_counter"])
        check("7 the page counts the rows included over all tables",
              seen["final_included"] == f"Final report ({total_default} included)",
              seen["final_included"])

        # ---- 8 ----------------------------------------------------------------
        check("8 a row opens with every column of the source",
              f"{len(first['columns'])} of {len(first['columns'])} columns" in got["detail"],
              got["detail"])

        # ---- 9 ----------------------------------------------------------------
        saved = out.with_name("saved.selection.json")
        try:
            selection = final_report.read_selection(saved, manifest["case"])
            problem = ""
        except (final_report.FinalError, OSError, ValueError) as exc:
            selection, problem = {}, str(exc)
        check("9 the saved file is a selection of this case that the command line reads",
              bool(selection) and selection.get("format") == final_report.FORMAT, problem)
        if selection:
            check("9 it holds the rows that were ticked: the starting view of each table",
                  final_report.included(selection) == total_default
                  and all(sorted(e["key"] for e in selection["tables"][t["id"]])
                          == sorted(key_of(t, r) for r in rows_of(t, t["default_filters"], []))
                          for t in built if rows_of(t, t["default_filters"], [])),
                  str({k: len(v) for k, v in selection.get("tables", {}).items()}))
            check("9 the name of the file says the case", manifest["case"] in seen["saved_name"],
                  seen["saved_name"])
            done = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"),
                                   "--report", str(report), "--selection", str(saved),
                                   "--out", str(tmp / "final.html"), "--strict"],
                                  capture_output=True, text=True)
            check("9 the command line makes the final report from it, every row found",
                  done.returncode == 0 and (tmp / "final.html").is_file(),
                  (done.stdout + done.stderr)[-300:])

        # ---- 10 ---------------------------------------------------------------
        want = [f"{t['title']} ({len(rows_of(t, t['default_filters'], []))})" for t in built
                if rows_of(t, t["default_filters"], [])]
        check("10 the final report: one section per table with rows, with their number",
              seen["final_sections"] == want, str(seen["final_sections"]))
        check("10 and the rows themselves",
              seen["final_rows"] == [len(rows_of(t, t["default_filters"], [])) for t in built
                                     if rows_of(t, t["default_filters"], [])], str(seen["final_rows"]))

        # ---- 11 ---------------------------------------------------------------
        check("11 the selection is kept when the page is opened again",
              seen["final_after_reload"] == seen["final_included"], seen["final_after_reload"])
        check("11 it can be cleared", seen["final_cleared"] == "Final report (0 included)",
              seen["final_cleared"])
        check("11 and comes back from the file", seen["final_loaded"] == seen["final_included"],
              seen["final_loaded"])

        # ---- 12 ---------------------------------------------------------------
        sys.path.insert(0, str(REPO / "bin"))
        import evidence_rules
        open_flank = evidence_rules.needed(
            evidence_rules.load(REPO / "assets" / "al_evidence_rules.tsv"), "igv_open_flank_bp")
        for one in seen["igv"]:
            table = next(t for t in built if t["id"] == one["table"])
            if not table.get("pages"):
                continue
            check(f"12 {one['table']}: a row of the starting view links to a page of the report",
                  bool(one["href"]) and one["href"].startswith(table["pages"]["folder"] + "/")
                  and (report / one["href"].split("#", 1)[0]).is_file(), str(one["href"]))
            check(f"12 {one['table']}: and names the place of its row, for the page to open at",
                  re.search(r"#at=[^:#&]+:\d+$", str(one["href"])) is not None, str(one["href"]))
            check(f"12 {one['table']}: the page draws",
                  one.get("canvases", 0) > 0, str(one.get("canvases")))
            place = re.search(r"#at=([^:#&]+):(\d+)$", str(one["href"]))
            shown = re.match(r"([^:]+):([\d,]+)-([\d,]+)$", (one.get("loci") or [""])[0])
            if place and shown:
                at = int(place.group(2))
                first, last = (int(n.replace(",", "")) for n in shown.group(2, 3))
                where = (shown.group(1) == place.group(1)
                         and abs(first - (at - open_flank)) <= 1 and abs(last - (at + open_flank)) <= 1)
            else:
                where = False
            check(f"12 {one['table']}: the page opens at that place, with the bases of the rules "
                  f"row on each side", where, f"{one.get('loci')} for {one['href']}")
            page_folder = (report / str(one["href"]).split("#", 1)[0]).parent
            check(f"12 {one['table']}: with the report's own copy of the viewer, and no other script",
                  len(one.get("scripts") or []) == 1
                  and (page_folder / one["scripts"][0]).resolve()
                  == (report / "igv" / "viewer" / "igv.min.js").resolve(), str(one.get("scripts")))

        # ---- 13 ---------------------------------------------------------------
        check("13 no request but to files of the report", seen["outside"] == [],
              str(seen["outside"][:5]))
        check("13 no error and no warning of the browser", seen["errors"] == [],
              str(seen["errors"][:5]))

    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
