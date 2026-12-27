#!/usr/bin/env python3
"""
test_report_browser.py

Opens the constructed example of a case report in a browser without a screen
and uses the page as a reader does: it clicks and it types. What the page
then shows is held to the tables of the report, read here from its data
files, and to the same rules in Python (bin/report_builder/table_view.py,
event_table.py, final_report.py).

The report is the one of tests/constructed_case/constructed_case.zip: a case
that no patient ever was (tools/make_report_example.py). No report of a
patient is ever opened by this test.

This test uses the tables of the tab the report opens on. Every table of
every tab, the row a reader chooses and the figures are used by
tests/test_report_browser_tabs.py.

A table shown as events (one row per event, a row of controls above it)
-----------------------------------------------------------------------
  1. the page opens                        the starting view: its rows in
                                           their order, the headings of the
                                           groups, the count, the values in
                                           force, the controls set to them
  2. each Show button                      the rows the table says
  3. each button of a lowest value         the rows the table says
     (Min callers)
  4. a number typed into each box          the rows the table says; the box
                                           and the values in force show it
  5. each quick button beside a box        only fills the box: the same as
                                           typing its value; "any" empties it
  6. something that is not a whole number  the box is marked, nothing changes
  7. buttons and boxes together, then      the rows that meet all of them;
     Reset                                 Reset: the starting view again,
                                           the boxes empty, nothing to reset
  8. a click on a heading that sorts       the direction of the form first,
                                           then the other, then no sort
  9. a row opens                           its records, each with both of
                                           its ends, and every other column
                                           of the record
 10. the IGV button of a row               two pages side by side, each at
                                           the place of its end, both drawn
 11. Include                               one row; every row shown
A table kept as a grid
------------------------------------------
 12. it opens when unfolded                its starting view
 13. a click on a column head sorts        ascending, descending, not at all
 14. filters, reset, the column chooser    as the tables say; every column
                                           of the source can be reached
 15. Include; a row opens                  with every column
The selection and the final report
----------------------------------
 16. other values are set, the rows under  with the rows that were included
     them included, and the selection is   and, for each table of events,
     saved to a file                       the values in force
 17. the final report                      one section per table; a table of
                                           events prints its values in force
                                           and its rows in the form, the
                                           same cells as the command line
 18. the page is opened again              the selection is kept; the tables
                                           are back at their starting view
 19. cleared, then loaded from the file    the rows come back, and the
                                           values in force with them
The IGV pages
-------------
 20. a link of a row, of a record, and     each opens a page of the report
     the two pages of a pair               that draws, at the place of its
                                           row, with the report's own copy
                                           of the viewer; every folder of
                                           pages is reached
 21. nothing is asked of any host          no request but to files of the
                                           report; no error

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
from urllib.parse import quote

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
TOP = "constructed_case"
SAFE = "!~*'()"          # what encodeURIComponent of the page leaves as it is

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

EVENT_STATE = """(q) => {
  const root = document.querySelector(q);
  const out = { count: root.querySelector('.ev-count').title, short: root.querySelector('.ev-count').textContent,
                inforce: document.querySelector('[data-inforce="' + root.dataset.table + '"] .ev-inforce').textContent,
                show: -1, steps: {}, boxes: {}, invalid: {}, rows: [], heads: [],
                reset_disabled: root.querySelector('[data-act="reset"]').disabled };
  root.querySelectorAll('.cr-controls [data-control]').forEach(node => {
    const name = node.getAttribute('data-control');
    if (node.tagName === 'INPUT') {
      out.boxes[name] = node.value; out.invalid[name] = node.classList.contains('is-invalid'); return;
    }
    const buttons = Array.from(node.children);
    const active = buttons.findIndex(b => b.classList.contains('active'));
    if (buttons.length && buttons[0].hasAttribute('data-show')) { out.show = active; }
    else { out.steps[name] = active < 0 ? null : buttons[active].getAttribute('data-value'); }
  });
  root.querySelectorAll('.ev-table > tbody > tr').forEach(tr => {
    if (tr.classList.contains('ev-row')) { out.rows.push(['row', tr.getAttribute('data-key')]); }
    else if (tr.classList.contains('ev-group')) { out.rows.push(['group', tr.getAttribute('data-group')]); }
  });
  out.heads = Array.from(root.querySelectorAll('.ev-table > thead th')).map(th => th.textContent);
  return out;
}"""

DETAIL = """(q) => {
  const box = document.querySelector(q);
  if (!box) { return null; }
  return { title: (box.querySelector('.ev-detail-title') || {}).textContent || '',
           records: Array.from(box.querySelectorAll('tr.ev-record')).map(tr => ({
             cells: Array.from(tr.children).map(td => td.getAttribute('data-cell')),
             links: Array.from(tr.querySelectorAll('a.ev-igv')).map(a => a.getAttribute('href')),
             none: tr.querySelectorAll('.ev-nopage').length })),
           others: Array.from(box.querySelectorAll('details.ev-other > summary')).map(s => s.textContent),
           fields: box.querySelectorAll('dl.rt-cells')[0].querySelectorAll('dt').length,
           drawn: !!box.closest('.cr-panel').querySelector('svg[data-drawing="event"]') };
}"""


def drive(report, out_json, shots):
    from playwright.sync_api import sync_playwright

    report = Path(report).resolve()
    seen = {"events": {}, "tables": {}, "errors": [], "outside": [], "igv": []}
    tables = json.loads(os.environ["REPORT_TABLES"])
    plan = json.loads(os.environ["REPORT_PLAN"])
    event_tables = [t for t in tables if t["events"]]
    grids = [t for t in tables if not t["events"]]

    def shot(page, name, full=False):
        if shots:
            page.wait_for_timeout(400)       # the buttons have taken their colours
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
        page.goto(report.as_uri() + "/index.html#tab=" + plan["tab"])

        def sel(table, rest=""):
            return f'.rt[data-table="{table}"] {rest}'.strip()

        def state(table):
            return page.evaluate(EVENT_STATE, sel(table))

        def counter(table):
            return page.get_attribute(sel(table, ".rt-counter"), "title")

        def view(table):
            """Brings a table into view, wherever it stands on its tab."""
            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", table)
            page.wait_for_selector(sel(table, "tbody tr"), state="attached")
            page.wait_for_timeout(150)

        def menu(table, act):
            page.click(sel(table, ".cr-menu > summary"))
            page.click(sel(table, f'[data-act="{act}"]'))

        def how(table):
            if page.evaluate("(id) => document.getElementById('how-' + id).hidden", table):
                page.click(sel(table, '[data-act="how"]'))

        def in_force(table, rest):
            return f'[data-inforce="{table}"] {rest}'

        def panel(table, rest=""):
            return f'.cr-part:has(.rt[data-table="{table}"]) .cr-panel[data-panel="event"]{rest}'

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

        def show(table, index):
            page.click(sel(table, f'[data-control="show"] [data-show="{index}"]'))

        def step(table, name, value):
            page.click(sel(table, f'[data-control="{name}"] [data-value="{value}"]'))

        def typed(table, name, text):
            page.fill(sel(table, f'input[data-control="{name}"]'), text)

        def quick(table, name, value):
            # a box on the one line of controls has no buttons beside it
            if page.query_selector(sel(table, f'[data-fill="{name}"]')):
                page.click(sel(table, f'[data-fill="{name}"] [data-value="{value}"]'))
            else:
                typed(table, name, "" if value == "any" else str(value))

        def read_igv(view, what):
            """What an IGV page shows: `view` is a page or a frame."""
            drawn, loci = 0, []
            try:
                view.wait_for_selector("canvas", timeout=20000)
                view.wait_for_timeout(2500)
                drawn = len(view.query_selector_all("canvas"))
            except Exception as exc:  # the page did not draw: said below
                seen["errors"].append(f"igv page of {what} did not draw: {str(exc)[:200]}")
            try:
                loci = view.evaluate("() => (typeof igvBrowser !== 'undefined' && igvBrowser) "
                                     "? [].concat(igvBrowser.currentLoci()).map(String) : []")
            except Exception as exc:
                loci = [f"not read: {str(exc)[:120]}"]
            return {"canvases": drawn, "loci": loci,
                    "scripts": view.eval_on_selector_all(
                        "script[src]", "els => els.map(e => e.getAttribute('src'))")}

        def follow(link, table, how, picture=None):
            href = page.get_attribute(link, "href")
            with ctx.expect_page() as opened:
                page.click(link)
            igv = opened.value
            igv.on("pageerror", lambda e: seen["errors"].append(f"igv pageerror: {e}"))
            igv.on("console", lambda m: seen["errors"].append(f"igv {m.type}: {m.text}")
                   if m.type == "error" else None)
            igv.wait_for_load_state()
            entry = {"table": table, "how": how, "href": href}
            entry.update(read_igv(igv, table))
            if picture:
                shot(igv, picture)
            seen["igv"].append(entry)
            igv.close()

        first_events = event_tables[0]["id"] if event_tables else None
        page.wait_for_selector(sel(first_events or tables[0]["id"], "tbody tr"))
        shot(page, "01_start.png")

        # ---- tables of events: 1-8 ---------------------------------------------
        for number, table in enumerate(event_tables):
            tid, mine = table["id"], plan["events"][table["id"]]
            view(tid)
            got = seen["events"][tid] = {"start": state(tid), "show": [], "steps": {}, "boxes": {},
                                         "sorted": {}}
            for index in range(len(table["show"])):
                show(tid, index)
                got["show"].append(state(tid))
                if number == 0 and index == 1:
                    shot(page, "02_another_show_button.png", full=True)
            show(tid, table["show_start"])
            for control in table["steps"]:
                got["steps"][control["name"]] = []
                for value in control["values"]:
                    step(tid, control["name"], value)
                    got["steps"][control["name"]].append(state(tid))
                step(tid, control["name"], control["start"])
            for control in table["boxes"]:
                name, mine_box = control["name"], {}
                typed(tid, name, str(mine["typed"][name]))
                mine_box["typed"] = state(tid)
                mine_box["quick"] = []
                for value in control["values"]:
                    quick(tid, name, value)
                    mine_box["quick"].append(state(tid))
                typed(tid, name, str(mine["typed"][name]))
                typed(tid, name, "three")
                mine_box["not_a_number"] = state(tid)
                quick(tid, name, "any")
                mine_box["any"] = state(tid)
                got["boxes"][name] = mine_box
            for name, value in mine["together"]:
                if name == "show":
                    show(tid, value)
                elif name in [c["name"] for c in table["steps"]]:
                    step(tid, name, value)
                else:
                    typed(tid, name, str(value))
            got["together"] = state(tid)
            if number == 0:
                shot(page, "03_buttons_and_boxes.png")
            page.click(sel(tid, '[data-act="reset"]'))
            got["reset"] = state(tid)
            show(tid, mine["sort_show"])
            for sort_on in table["sorts"]:
                got["sorted"][sort_on] = []
                for _ in range(3):
                    page.click(sel(tid, f'.rt-sort[data-sort="{sort_on}"]'))
                    got["sorted"][sort_on].append(state(tid))
            page.click(sel(tid, '[data-act="reset"]'))

            # ---- 9: a row opens -------------------------------------------------
            opened = mine["open"]
            if opened is not None:
                got["first_open"] = page.get_attribute(panel(tid), "data-row")
                page.click(sel(tid, f'tr.ev-row[data-key="{opened}"] [data-act="open"]'))
                page.wait_for_selector(panel(tid, f'[data-row="{opened}"] h3'))
                page.click(panel(tid, " details.cr-fields > summary"))
                box = panel(tid, f' .ev-detail-box[data-detail="{opened}"]')
                page.wait_for_selector(box)
                got["detail"] = page.evaluate(DETAIL, box)
                if number == 0:
                    shot(page, "04_a_row_opened.png", full=True)
                link = f"{box} a.ev-igv >> nth=0"
                if page.query_selector(link):
                    follow(link, tid, "record", f"09_igv_page_of_a_record_{tid}.png")
                rows = page.eval_on_selector_all(sel(tid, "tr.ev-row"), "els => els.map(e => [e.dataset.key, e.classList.contains('ev-open')])")
                got["marked"] = [key for key, on in rows if on]
                other = next((key for key, on in rows if not on), None)
                if other:
                    page.click(sel(tid, f'tr.ev-row[data-key="{other}"] [data-act="open"]'))
                    page.wait_for_selector(panel(tid, f'[data-row="{other}"] h3'))
                    got["other_marked"] = [other, page.eval_on_selector_all(sel(tid, "tr.ev-row.ev-open"), "els => els.map(e => e.dataset.key)")]

                # ---- 10: the IGV button of the row ------------------------------
                button = sel(tid, f'tr.ev-row[data-key="{opened}"] button.ev-igv')
                link = sel(tid, f'tr.ev-row[data-key="{opened}"] a.ev-igv')
                if page.query_selector(button):
                    page.click(button)
                    page.wait_for_selector("#igv-pair iframe")
                    pair = {"title": page.inner_text("#igv-pair .ev-pair-bar strong"),
                            "srcs": page.eval_on_selector_all(
                                "#igv-pair iframe", "els => els.map(e => e.getAttribute('src'))"),
                            "own": page.eval_on_selector_all(
                                "#igv-pair .ev-pair-head a", "els => els.map(e => e.getAttribute('href'))")}
                    frames = [h.content_frame() for h in page.query_selector_all("#igv-pair iframe")]
                    for src, frame in zip(pair["srcs"], frames):
                        entry = {"table": tid, "how": "pair", "href": src}
                        entry.update(read_igv(frame, tid))
                        seen["igv"].append(entry)
                    if number == 0:
                        shot(page, "05_two_igv_pages_side_by_side.png")
                    page.click('[data-act="pair-close"]')
                    pair["closed"] = page.query_selector("#igv-pair") is None
                    got["pair"] = pair
                elif page.query_selector(link):
                    follow(link, tid, "row", f"09_igv_page_of_a_row_{tid}.png")

            # ---- 11: Include ----------------------------------------------------
            if opened is not None:
                page.check(sel(tid, f'tr.ev-row[data-key="{opened}"] .rt-box'))
                got["after_one"] = {"count": state(tid)["count"], "final": page.inner_text("#final-open")}
                menu(tid, "include-none")
            menu(tid, "include-shown")
            got["included"] = state(tid)["count"]

        # ---- grids: 12-15 --------------------------------------------------------
        for table in grids:
            tid = table["id"]
            view(tid)
            seen["tables"][tid] = {"start_counter": counter(tid), "start_keys": keys(tid),
                                   "start_heads": heads(tid)}
        if grids:
            first = grids[0]["id"]
            view(first)
            how(first)
            t = seen["tables"][first]
            grid = plan["grid"]
            sort_on, list_on, list_value, number_on, number_min = (
                grid["sort"], grid["list"], grid["list_value"], grid["number"], grid["number_min"])
            page.locator(f"#table-{first}").scroll_into_view_if_needed()
            shot(page, "06_a_folded_table_opened.png")
            t["sorted"] = []
            for _ in range(3):
                page.click(sel(first, f'.rt-sort[data-column="{sort_on}"]'))
                t["sorted"].append({"keys": keys(first), "cells": column(first, sort_on)})
            page.click(in_force(first, ".rt-chip button"))
            t["no_filter_counter"] = counter(first)
            page.click(sel(first, f'.rt-filter[data-column="{list_on}"]'))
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
            t["chips"] = page.inner_text(in_force(first, ".rt-chips"))
            page.click(sel(first, '[data-act="reset"]'))
            t["reset_counter"] = counter(first)
            t["reset_keys"] = keys(first)
            t["reset_disabled"] = page.is_disabled(sel(first, '[data-act="reset"]'))
            page.click(sel(first, '[data-act="columns"]'))
            shot(page, "07_column_chooser.png")
            page.click(sel(first, '[data-act="all-columns"]'))
            t["all_heads"] = heads(first)
            page.click(sel(first, '[data-act="start-columns"]'))
            t["start_again_heads"] = heads(first)
            page.click(sel(first, '[data-act="columns"]'))
            page.click(sel(first, "tbody tr[data-key] td:nth-child(3) >> nth=0"))
            t["detail"] = page.inner_text(sel(first, ".rt-detail strong"))
        seen["include"] = []
        for table in grids:
            tid = table["id"]
            view(tid)
            if not seen["tables"][tid]["start_keys"]:
                how(tid)
                page.click(in_force(tid, ".rt-chip button"))
            page.check(sel(tid, "tbody tr[data-key] .rt-box >> nth=0"))
            seen["include"].append({"table": tid, "after_one": counter(tid),
                                    "final": page.inner_text("#final-open")})
            menu(tid, "include-none")
            if not seen["tables"][tid]["start_keys"]:
                page.click(sel(tid, '[data-act="reset"]'))
        for table in grids:
            view(table["id"])
            if table["include_start"]:
                menu(table["id"], "include-default")
            seen["tables"][table["id"]]["included_counter"] = counter(table["id"])
            link = sel(table["id"], "tbody tr[data-key] a >> nth=0")
            if table["pages"] and page.query_selector(link):
                follow(link, table["id"], "grid")
        seen["final_included"] = page.inner_text("#final-open")

        # ---- 16: the values in force, and the selection saved ---------------------
        for table in event_tables:
            tid = table["id"]
            view(tid)
            for name, value in plan["events"][tid]["together"]:
                if name == "show":
                    show(tid, value)
                elif name in [c["name"] for c in table["steps"]]:
                    step(tid, name, value)
                else:
                    typed(tid, name, str(value))
            menu(tid, "include-none")
            menu(tid, "include-shown")
            seen["events"][tid]["before_save"] = state(tid)
        seen["final_before_save"] = page.inner_text("#final-open")
        with page.expect_download() as download:
            page.click("#selection-save")
        saved = Path(out_json).with_name("saved.selection.json")
        download.value.save_as(str(saved))
        seen["saved_name"] = download.value.suggested_filename

        # ---- 17: the final report -------------------------------------------------
        page.click("#final-open")
        page.wait_for_selector("#final-body[data-drawings]")
        seen["final_sections"] = page.eval_on_selector_all(
            "#final-body h3", "els => els.map(e => e.textContent)")
        seen["final_rows"] = page.eval_on_selector_all(
            "#final-body table", "els => els.map(e => [e.getAttribute('data-table'), "
                                 "e.querySelectorAll('tbody tr[data-key]').length])")
        seen["final_views"] = page.eval_on_selector_all(
            "#final-body dd[data-filters-of]", "els => els.map(e => [e.getAttribute('data-filters-of'), e.textContent])")
        seen["final_above"] = page.eval_on_selector_all("#final-body p.final-view[data-table]", "els => els.map(e => e.textContent)")
        seen["final_cells"] = page.eval_on_selector_all(
            "#final-body table tbody tr[data-key]",
            "els => els.map(tr => [tr.parentNode.parentNode.getAttribute('data-table'), "
            "tr.getAttribute('data-key'), Array.from(tr.children).map(td => "
            "[td.getAttribute('data-cell'), td.textContent, "
            "Array.from(td.querySelectorAll('a')).map(a => a.getAttribute('href'))])])")
        shot(page, "08_final_report.png")
        page.click("#final-close")

        # ---- 18, 19: opened again, cleared, loaded --------------------------------
        page.reload()
        page.wait_for_selector(sel(first_events or tables[0]["id"], "tbody tr"))
        for table in event_tables:
            view(table["id"])
        seen["final_after_reload"] = page.inner_text("#final-open")
        for table in event_tables:
            seen["events"][table["id"]]["after_reload"] = state(table["id"])
        for table in tables:
            view(table["id"])
            menu(table["id"], "include-none")
        seen["final_cleared"] = page.inner_text("#final-open")
        page.set_input_files("#selection-load", str(saved))
        page.wait_for_timeout(500)
        seen["final_loaded"] = page.inner_text("#final-open")
        for table in event_tables:
            seen["events"][table["id"]]["after_load"] = state(table["id"])

        # ---- the keys -----------------------------------------------------------------
        if event_tables:
            view(event_tables[0]["id"])
            how(event_tables[0]["id"])
            page.click(f'#how-{event_tables[0]["id"]} details.cr-key >> nth=0 >> summary')
            shot(page, "10_a_key_opened.png")
        page.evaluate("() => document.querySelectorAll('.cr-how details.cr-key').forEach(d => { d.open = true; })")
        seen["keys_open"] = page.eval_on_selector_all(
            ".cr-how details.cr-key", "els => els.map(e => [e.getAttribute('data-key'), "
                              "e.querySelector('summary').textContent, e.textContent.length])")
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


def squeezed(text):
    return re.sub(r"\s+", "", text)


def stop():
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1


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
        return stop()

    sys.path.insert(0, str(BUILDER))
    import column_store
    import event_table
    import final_report
    import table_view

    with tempfile.TemporaryDirectory(prefix="report_browser_") as tmp:
        tmp = Path(tmp)
        case = unzip(tmp)
        report = case / "report"
        manifest = final_report.read_manifest(report)
        words = set(manifest["words"])
        # The tables of the tab the report opens on. The tables of the other
        # tabs, the row a reader chooses and the figures have a test of their
        # own (tests/test_report_browser_tabs.py).
        # the first tab with a table shown as events
        opens_on = next((tab["id"] for tab in manifest["tabs"] for t in manifest["tables"] if t["tab"] == tab["id"]
                         and (t.get("form") or {}).get("shape") == "events"), manifest["tabs"][0]["id"])
        built = [t for t in manifest["tables"] if t["status"] == "built" and t["tab"] == opens_on]
        by_id = {t["id"]: t for t in built}
        store = {t["id"]: column_store.read_columns(report / "data", t["id"], t["files"], t["rows"])
                 for t in built}
        event_tables = [t for t in built if (t.get("form") or {}).get("shape") == "events"]
        grids = [t for t in built if t not in event_tables]
        check("(the example has a table shown as events and a table kept as a grid)",
              bool(event_tables) and bool(grids), str([t["id"] for t in built]))
        if FAILURES:
            return stop()

        def final_words(n):
            words_of = manifest["labels"]
            return words_of["final_button"].replace("{findings}", words_of["one_finding"] if n == 1 else words_of["n_findings"].replace("{n}", str(n))) \
                .replace("{drawings}", words_of["n_drawings"].replace("{n}", "0"))

        def key_of(table, row):
            return "|".join(store[table["id"]][k][row] for k in table["key"])

        def rows_of(table, filters, sort):
            cells = store[table["id"]]
            return list(table_view.evaluate(cells, {"filters": filters, "sort": sort}, words))

        # ---- what a table of events must show, from its data and the same rules ----
        def minimum(number):
            return {"kind": "range", "min": number, "max": None, "words": "keep"}

        def set_control(table, filters, name, value):
            filters = dict(filters)
            for control in table["form"]["controls"]:
                if control["name"] != name:
                    continue
                if control["kind"] == "show":
                    for column in table_view.show_columns(control):
                        filters.pop(column, None)
                    filters.update(control["buttons"][value]["filters"])
                elif value is None:
                    filters.pop(control["column"], None)
                else:
                    filters[control["column"]] = minimum(value)
            return filters

        def expected(table, filters, sort, included=0):
            form, cells = table["form"], store[table["id"]]
            rows = rows_of(table, filters, sort)
            named = form["columns"]["group"]
            groups = {r: (cells[named][r] if named and cells[named][r] not in words
                          and cells[named][r] != "" else None) for r in rows}
            shown, drawn = [], 0
            for group, members in event_table.group_order(rows, groups):
                if drawn >= form["rows_drawn"]:
                    break
                if group is not None and len(members) > 1:
                    shown.append(["group", group])
                for row in members:
                    if drawn >= form["rows_drawn"]:
                        break
                    shown.append(["row", key_of(table, row)])
                    drawn += 1
            read = table_view.read_controls(form["controls"], filters)
            parts = table_view.describe_view(form, filters, table["labels"])
            arrows = {}
            for s in sort:
                cell = next((c for c in form["cells"]["row"]
                             if c["sort"] and c["sort"]["column"] == s["column"]), None)
                arrow = " ▼" if s["dir"] == "desc" else " ▲"
                arrows[s["column"]] = arrow
                parts.append(f"{form['labels']['sorted']} "
                             f"{cell['heading'] if cell else table['labels'].get(s['column'], s['column'])}"
                             f"{arrow}")
            count = form["labels"]["count"]
            for name, value in (("shown", len(rows)), ("rows", table["rows"]), ("included", included)):
                count = count.replace("{" + name + "}", str(value))
            return {"rows": shown, "count": count, "n": len(rows),
                    "inforce": f"{form['labels']['in_force']}: " + " · ".join(parts),
                    "show": read["show"],
                    "steps": {c["name"]: (None if read["values"][c["name"]] is None
                                          else str(read["values"][c["name"]]))
                              for c in form["controls"] if c["kind"] == "steps"},
                    "boxes": {c["name"]: ("" if read["values"][c["name"]] is None
                                          else str(read["values"][c["name"]]))
                              for c in form["controls"] if c["kind"] == "box"},
                    "heads": [c["heading"] + (arrows.get(c["sort"]["column"], "") if c["sort"] else "")
                              for c in form["cells"]["row"]]}

        def same(got, want, boxes=True):
            return (got["rows"] == want["rows"] and got["count"] == want["count"]
                    and got["inforce"] == want["inforce"] and got["show"] == want["show"]
                    and got["steps"] == want["steps"] and got["heads"] == want["heads"]
                    and (not boxes or got["boxes"] == want["boxes"]))

        def said(got, want):
            return (f"{got['count']} | {got['inforce']} | show {got['show']} steps {got['steps']} "
                    f"boxes {got['boxes']} rows {str(got['rows'])[:160]} -- wanted {want['count']} | "
                    f"{want['inforce']} | show {want['show']} steps {want['steps']} boxes "
                    f"{want['boxes']} rows {str(want['rows'])[:160]}")

        # ---- what the test clicks on and types, chosen from the tables themselves ----
        plan = {"events": {}, "grid": None, "tab": opens_on}
        handed = []
        for table in built:
            form = table.get("form") or {}
            if table in event_tables:
                controls = form["controls"]
                show = next(c for c in controls if c["kind"] == "show")
                start_show = next(i for i, b in enumerate(show["buttons"]) if b["start"])
                steps = [c for c in controls if c["kind"] == "steps"]
                boxes = [c for c in controls if c["kind"] == "box"]
                cells = store[table["id"]]
                typed = {}
                for control in boxes:
                    numbers = sorted({int(float(c)) for c in cells[control["column"]]
                                      if table_view.to_number(c) is not None})
                    # a whole number that is no quick button, in the middle of the column
                    free = [n for n in numbers if n not in control["values"] and n > 0]
                    typed[control["name"]] = free[len(free) // 2] if free else numbers[-1] + 1
                other_show = next(i for i in range(len(show["buttons"])) if i != start_show)
                together = [["show", other_show]]
                together += [[c["name"], c["values"][1]] for c in steps if len(c["values"]) > 1]
                together += [[c["name"], next(v for v in c["values"] if v != "any")] for c in boxes]
                widest = max(range(len(show["buttons"])),
                             key=lambda i: len(rows_of(table, show["buttons"][i]["filters"], [])))
                start = rows_of(table, table["default_filters"], table["default_sort"])
                page_columns = [c for cell in form["cells"]["row"] if cell["kind"] == "pages"
                                for c in cell["columns"]]
                paged = [r for r in start
                         if all(cells[c][r] not in words
                                and cells[c][r] not in ("", table["links"][c]["none"])
                                for c in page_columns)]
                plan["events"][table["id"]] = {
                    "typed": typed, "together": together, "sort_show": widest,
                    "open": key_of(table, (paged or start)[0]) if start else None}
                handed.append({"id": table["id"], "events": True,
                               "show": [b["label"] for b in show["buttons"]],
                               "show_start": start_show,
                               "steps": [{"name": c["name"], "values": c["values"], "start": c["start"]}
                                         for c in steps],
                               "boxes": [{"name": c["name"], "values": c["values"]} for c in boxes],
                               "sorts": [c["sort"]["column"] for c in form["cells"]["row"] if c["sort"]]})
            else:
                handed.append({"id": table["id"], "events": False, "pages": bool(table.get("pages")),
                               "include_start": bool(rows_of(table, table["default_filters"], []))
                               and len(rows_of(table, table["default_filters"], [])) <= 500})
        first = grids[0]
        cells = store[first["id"]]
        shown = first["default_columns"]
        numbers = [n for n in shown
                   if sum(c.isdigit() for c in cells[n]) > 0.8 * first["rows"]
                   and len(set(cells[n])) > 0.5 * first["rows"]]
        lists = [n for n in shown if 2 <= len(set(cells[n])) <= 8
                 and n not in first["default_filters"]]
        check("(the first grid has a column of numbers and a column of few values to click on)",
              bool(numbers) and bool(lists), f"{numbers} {lists}")
        if FAILURES:
            return stop()
        sort_on, list_on = numbers[0], lists[0]
        values = sorted(set(cells[list_on]), key=lambda v: (-cells[list_on].count(v), v))
        list_value = values[1]
        middle = sorted(int(c) for c in cells[sort_on] if c.isdigit())
        number_min = middle[len(middle) // 2]
        plan["grid"] = {"sort": sort_on, "list": list_on, "list_value": list_value,
                        "number": sort_on, "number_min": number_min}

        out = tmp / "seen.json"
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"),
                   REPORT_TABLES=json.dumps(handed), REPORT_PLAN=json.dumps(plan))
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),
                               str(out)] + ([str(shots)] if shots else []),
                              capture_output=True, text=True, env=env, timeout=900)
        check("the browser ran through every step", done.returncode == 0 and out.is_file(),
              (done.stdout + done.stderr)[-900:])
        if not out.is_file():
            return stop()
        seen = json.loads(out.read_text())

        # ---- 1-11: the tables of events --------------------------------------------
        total_included, combined = 0, {}
        for table, mine in zip(event_tables, [h for h in handed if h["events"]]):
            tid, form, got = table["id"], table["form"], seen["events"][table["id"]]
            todo = plan["events"][tid]
            start_filters, start_sort = table["default_filters"], table["default_sort"]
            want = expected(table, start_filters, start_sort)
            check(f"1 {tid}: the page opens on the starting view: rows, groups, count, values in "
                  f"force, controls", same(got["start"], want), said(got["start"], want))
            check(f"1 {tid}: nothing to reset at the start", got["start"]["reset_disabled"] is True)
            show = next(c for c in form["controls"] if c["kind"] == "show")
            sizes = []
            for index, button in enumerate(show["buttons"]):
                filters = set_control(table, start_filters, "show", index)
                want = expected(table, filters, start_sort)
                sizes.append(want["n"])
                check(f"2 {tid}: Show '{button['label']}': the rows the table says ({want['n']})",
                      same(got["show"][index], want), said(got["show"][index], want))
            check(f"2 {tid}: the Show buttons do not all show the same rows",
                  len(set(sizes)) > 1, str(sizes))
            for control in [c for c in form["controls"] if c["kind"] == "steps"]:
                sizes = []
                for index, value in enumerate(control["values"]):
                    want = expected(table, set_control(table, start_filters, control["name"], value),
                                    start_sort)
                    sizes.append(want["n"])
                    check(f"3 {tid}: {control['label']} {value}: the rows the table says ({want['n']})",
                          same(got["steps"][control["name"]][index], want),
                          said(got["steps"][control["name"]][index], want))
                check(f"3 {tid}: the buttons of {control['label']} do not all show the same rows",
                      len(set(sizes)) > 1, str(sizes))
            for control in [c for c in form["controls"] if c["kind"] == "box"]:
                name, box = control["name"], got["boxes"][control["name"]]
                number = todo["typed"][name]
                want = expected(table, set_control(table, start_filters, name, number), start_sort)
                check(f"4 {tid}: {number} typed into {control['label']}: the rows the table says "
                      f"({want['n']})", same(box["typed"], want) and box["typed"]["invalid"][name] is False,
                      said(box["typed"], want))
                check(f"4 {tid}: a number that is no quick button is taken like any other",
                      number not in control["values"] and str(number) in want["inforce"])
                for index, value in enumerate(control["values"]):
                    want = expected(table, set_control(table, start_filters, name,
                                                       None if value == "any" else value), start_sort)
                    check(f"5 {tid}: the quick button {value} of {control['label']} fills the box",
                          same(box["quick"][index], want), said(box["quick"][index], want))
                want = expected(table, set_control(table, start_filters, name, number), start_sort)
                check(f"6 {tid}: text that is not a whole number: the box is marked, nothing changes",
                      box["not_a_number"]["invalid"][name] is True
                      and box["not_a_number"]["boxes"][name] == "three"
                      and same(box["not_a_number"], want, boxes=False), said(box["not_a_number"], want))
                want = expected(table, start_filters, start_sort)
                check(f"6 {tid}: and 'any' empties the box again",
                      same(box["any"], want) and box["any"]["invalid"][name] is False,
                      said(box["any"], want))
            filters = dict(start_filters)
            for name, value in todo["together"]:
                filters = set_control(table, filters, name, value)
            combined[tid] = filters
            want = expected(table, filters, start_sort)
            check(f"7 {tid}: buttons and boxes together {todo['together']}: the rows that meet all "
                  f"of them ({want['n']})", same(got["together"], want)
                  and got["together"]["reset_disabled"] is False, said(got["together"], want))
            want = expected(table, start_filters, start_sort)
            check(f"7 {tid}: Reset: the starting view, the boxes empty, nothing left to reset",
                  same(got["reset"], want) and got["reset"]["reset_disabled"] is True,
                  said(got["reset"], want))
            # A heading goes round: the direction the form gives it, the other
            # direction, no sort. A click takes it one step on, from where the
            # view in force has it, and the table is sorted on that column alone.
            wide = set_control(table, start_filters, "show", todo["sort_show"])
            sort, ways = list(start_sort), set()
            for cell in [c for c in form["cells"]["row"] if c["sort"]]:
                column, first_way = cell["sort"]["column"], cell["sort"]["dir"]
                round_ = [first_way, "asc" if first_way == "desc" else "desc", None]
                for click in range(3):
                    now = next((s["dir"] for s in sort if s["column"] == column), None)
                    way = round_[(round_.index(now) + 1) % 3]
                    sort = [{"column": column, "dir": way}] if way else []
                    ways.add((column, way))
                    want = expected(table, wide, sort)
                    check(f"8 {tid}: click {click + 1} on '{cell['heading']}': "
                          f"{'sorted ' + way + 'ending' if way else 'no sort: the order of the table'}",
                          same(got["sorted"][column][click], want),
                          said(got["sorted"][column][click], want))
                check(f"8 {tid}: '{cell['heading']}' was seen sorted both ways and not at all",
                      {(column, w) for w in round_} <= ways)

            # ---- 9 ----------------------------------------------------------------
            # The made-up contigs have bands on the first reference only: a row of
            # the part that lies on the second has no drawing, and says so.
            on_hg38 = manifest["drawings"]["rules"]["hg38_part"]
            if todo["open"] is not None:
                row = next(r for r in range(table["rows"]) if key_of(table, r) == todo["open"])
                cells_of = store[tid]
                detail = got.get("detail") or {}
                source = by_id.get(form["made_from"]) if form.get("made_from") else None
                drawn = {c for cell in form["cells"]["row"] if cell["kind"] != "flag"
                         for c in cell["columns"]}
                held = {form["columns"]["rows"], form["columns"]["sides"]}
                check(f"9 {tid}: an opened row lists the cells of the event the row does not draw",
                      detail.get("fields") == len([c for c in table["columns"]
                                                   if c not in drawn and c not in held]),
                      str(detail.get("fields")))
                if source and form["columns"]["rows"]:
                    records = cells_of[form["columns"]["rows"]][row].split(",")
                    record_cells = form["cells"]["record"]
                    check(f"9 {tid}: and its records"
                          + (", one line each" if record_cells else ""),
                          len(detail.get("records", [])) == (len(records) if record_cells else 0)
                          and detail.get("title") == f"{form['titles']['records']} ({len(records)})",
                          f"{detail.get('title')} {len(detail.get('records', []))}")
                    ends = sum(c["kind"] == "breakend" for c in record_cells)
                    if record_cells:
                        check(f"9 {tid}: each record with the cells of the form",
                              all(r["cells"] == [c["cell"] for c in record_cells]
                                  for r in detail.get("records", [])),
                              str(detail.get("records", [{}])[0].get("cells")))
                    if ends:
                        check(f"9 {tid}: both ends of a record are among its cells", ends == 2, str(ends))
                        check(f"9 {tid}: each end of each record has a link to its page, or says none "
                              f"was built",
                              all(len(r["links"]) + r["none"] == ends for r in detail.get("records", []))
                              and any(r["links"] for r in detail.get("records", [])),
                              str([(len(r["links"]), r["none"]) for r in detail.get("records", [])]))
                    named = {c.replace("?", end) for cell in record_cells for c in cell["columns"]
                             for end in (("a", "b") if "?" in c else ("",))}
                    rest = len([c for c in source["columns"] if c not in named])
                    check(f"9 {tid}: then every other column of the record ({rest}): nothing is out of reach",
                          detail.get("others") == [f"{form['titles']['other']} ({rest})"] * len(records)
                          and rest + len(named & set(source["columns"])) == len(source["columns"]),
                          str(detail.get("others")))
                check(f"9 {tid}: the first row is open at the start", got.get("first_open") == got["start"]["rows"][0][1]
                      or got["start"]["rows"][0][0] == "group" and got.get("first_open") == got["start"]["rows"][1][1], str(got.get("first_open")))
                check(f"9 {tid}: the opened row is drawn and marked; another one takes its place",
                      detail.get("drawn") is ("kind" not in cells_of or cells_of["kind"][row] != on_hg38)
                      and got.get("marked") == [todo["open"]]
                      and ("other_marked" not in got or got["other_marked"][1] == [got["other_marked"][0]]),
                      str((detail.get("drawn"), got.get("marked"), got.get("other_marked"))))

                # ---- 10 -----------------------------------------------------------
                if "pair" in got:
                    links = table["links"]
                    pages = [c for cell in form["cells"]["row"] if cell["kind"] == "pages"
                             for c in cell["columns"]]
                    want_srcs = []
                    for name in pages:
                        link, built_page = links[name], cells_of[name][row]
                        if built_page in words or built_page in ("", link["none"]):
                            continue
                        want_srcs.append(
                            f"{link['folder']}/{quote(built_page, safe=SAFE)}#at="
                            f"{quote(cells_of[link['chromosome']][row], safe=SAFE)}:"
                            f"{quote(cells_of[link['positions'][0]][row], safe=SAFE)}")
                    check(f"10 {tid}: the IGV button of a row opens its two pages side by side, each "
                          f"at the place of its end", got["pair"]["srcs"] == want_srcs
                          and got["pair"]["own"] == want_srcs, f"{got['pair']['srcs']} for {want_srcs}")
                    check(f"10 {tid}: and Close takes them away", got["pair"]["closed"] is True)

                # ---- 11 -----------------------------------------------------------
                one = expected(table, start_filters, start_sort, included=1)
                check(f"11 {tid}: a tick on a row includes it",
                      got["after_one"]["count"] == one["count"]
                      and got["after_one"]["final"] == final_words(total_included + 1),
                      str(got["after_one"]))
            start_rows = rows_of(table, start_filters, start_sort)
            total_included += len(start_rows)
            want = expected(table, start_filters, start_sort, included=len(start_rows))
            check(f"11 {tid}: 'Include all shown' includes the rows in view ({len(start_rows)})",
                  got["included"] == want["count"], got["included"])

        # ---- 12-15: the grids ------------------------------------------------------
        for table in grids:
            tid, got = table["id"], seen["tables"][table["id"]]
            start = rows_of(table, table["default_filters"], table["default_sort"])
            check(f"12 {tid}: the counter of its starting view",
                  got["start_counter"] == f"showing {len(start)} of {table['rows']} rows; 0 included",
                  got["start_counter"])
            check(f"12 {tid}: the rows of the starting view, in its order",
                  got["start_keys"] == [key_of(table, r) for r in start][:len(got["start_keys"])]
                  and bool(got["start_keys"]) == bool(start), str(got["start_keys"])[:200])
            check(f"12 {tid}: the starting columns", got["start_heads"] == table["default_columns"],
                  str(got["start_heads"])[:200])
            folded = (table.get("form") or {}).get("folded")
            check(f"12 {tid}: folded, it stands under a line that says what it holds",
                  not folded or bool(table["form"].get("line")), str(table.get("form"))[:120])
        got = seen["tables"][first["id"]]
        cells = store[first["id"]]
        for click, way in enumerate(("asc", "desc")):
            want = rows_of(first, first["default_filters"], [{"column": sort_on, "dir": way}])
            check(f"13 a click on {sort_on} sorts {way}ending",
                  got["sorted"][click]["keys"]
                  == [key_of(first, r) for r in want][:len(got["sorted"][click]["keys"])]
                  and got["sorted"][click]["cells"]
                  == [cells[sort_on][r] for r in want][:len(got["sorted"][click]["cells"])]
                  and len(got["sorted"][click]["keys"]) > 0, str(got["sorted"][click]["cells"])[:200])
        want = rows_of(first, first["default_filters"], [])
        check("13 a third click takes the sort away: the rows in the order of the file",
              got["sorted"][2]["keys"] == [key_of(first, r) for r in want][:len(got["sorted"][2]["keys"])],
              str(got["sorted"][2]["keys"])[:200])
        check("14 without the starting filter every row is counted",
              got["no_filter_counter"] == f"showing {first['rows']} of {first['rows']} rows; 0 included",
              got["no_filter_counter"])
        by_list = {list_on: {"kind": "in", "values": [list_value]}}
        # the third click took the sort away: the rows are in the order of the file
        left = rows_of(first, by_list, [])
        check(f"14 a filter on a list ({list_on} = {list_value}): the rows the table says",
              got["list_counter"] == f"showing {len(left)} of {first['rows']} rows; 0 included"
              and got["list_cells"] == [list_value], f"{got['list_counter']} {got['list_cells']}")
        both = dict(by_list)
        both[sort_on] = {"kind": "range", "min": number_min, "max": None, "words": "keep"}
        left = rows_of(first, both, [])
        check(f"14 and a filter on a number ({sort_on} from {number_min}): the rows the table says",
              got["number_counter"] == f"showing {len(left)} of {first['rows']} rows; 0 included"
              and got["number_keys"] == [key_of(first, r) for r in left][:len(got["number_keys"])]
              and 0 < len(left) < first["rows"], f"{got['number_counter']} {len(left)}")
        check("14 each filter in force is named above the table",
              list_value in got["chips"] and str(number_min) in got["chips"], got["chips"])
        want = [key_of(first, r) for r in rows_of(first, first["default_filters"], first["default_sort"])]
        check("14 reset: the starting view again, in its order, and nothing left to reset",
              got["reset_counter"] == got["start_counter"]
              and got["reset_keys"] == want[:len(got["reset_keys"])]
              and bool(got["reset_keys"]) == bool(want)
              and got["reset_disabled"] is True, f"{got['reset_counter']} {str(got['reset_keys'])[:200]}")
        check("14 the chooser shows every column of the source",
              sorted(got["all_heads"]) == sorted(first["columns"]),
              f"{len(got['all_heads'])} of {len(first['columns'])}")
        check("14 and goes back to the starting columns",
              got["start_again_heads"] == first["default_columns"])
        for one in seen["include"]:
            check(f"15 {one['table']}: a tick on a row includes it",
                  one["after_one"].endswith("; 1 included")
                  and one["final"] == final_words(total_included + 1),
                  f"{one['after_one']} {one['final']}")
        for table, mine in zip(grids, [h for h in handed if not h["events"]]):
            start = rows_of(table, table["default_filters"], table["default_sort"])
            wanted = len(start) if mine["include_start"] else 0
            total_included += wanted
            check(f"15 {table['id']}: the starting view is included with one button",
                  seen["tables"][table["id"]]["included_counter"].endswith(f"; {wanted} included"),
                  seen["tables"][table["id"]]["included_counter"])
        check("15 the page counts the rows included over all tables",
              seen["final_included"] == final_words(total_included),
              seen["final_included"])
        check("15 a row of a grid opens with every column of the source",
              f"{len(first['columns'])} of {len(first['columns'])} columns" in got["detail"],
              got["detail"])

        # ---- 16 -------------------------------------------------------------------
        # The rows in the selection that is saved: of a table of events, the
        # rows under the values the test set together; of a grid, its
        # starting view.
        included_rows = {}
        for table, mine in zip(built, handed):
            if mine["events"]:
                included_rows[table["id"]] = rows_of(table, combined[table["id"]], [])
            elif mine["include_start"]:
                included_rows[table["id"]] = rows_of(table, table["default_filters"], [])
            else:
                included_rows[table["id"]] = []
        total_included = sum(len(rows) for rows in included_rows.values())
        for table in event_tables:
            tid = table["id"]
            want = expected(table, combined[tid], table["default_sort"],
                            included=len(included_rows[tid]))
            check(f"16 {tid}: before the selection is saved the table shows other values than at "
                  f"the start, and the rows under them are the ones included",
                  same(seen["events"][tid]["before_save"], want)
                  and combined[tid] != table["default_filters"] and len(included_rows[tid]) > 0,
                  said(seen["events"][tid]["before_save"], want))
        check("16 the page counts them", seen["final_before_save"]
              == final_words(total_included), seen["final_before_save"])
        saved = out.with_name("saved.selection.json")
        try:
            selection = final_report.read_selection(saved, manifest["case"])
            problem = ""
        except (final_report.FinalError, OSError, ValueError) as exc:
            selection, problem = {}, str(exc)
        check("16 the saved file is a selection of this case that the command line reads",
              bool(selection) and selection.get("format") == final_report.FORMAT, problem)
        final_page = None
        if selection:
            check("16 it holds the rows that were included, table by table",
                  final_report.included(selection) == total_included
                  and all(sorted(e["key"] for e in selection["tables"].get(t["id"], []))
                          == sorted(key_of(t, r) for r in included_rows[t["id"]])
                          for t in built),
                  str({k: len(v) for k, v in selection.get("tables", {}).items()}))
            views = (selection.get("choices") or {}).get("views") or {}
            for table in event_tables:
                tid = table["id"]
                view = views.get(tid) or {}
                check(f"16 {tid}: and the values in force: its filters and its sort",
                      {n: table_view.filter_key(f) for n, f in (view.get("filters") or {}).items()}
                      == {n: table_view.filter_key(f) for n, f in combined[tid].items()}
                      and view.get("sort") == table["default_sort"], str(view)[:300])
            check("16 the name of the file says the case", manifest["case"] in seen["saved_name"],
                  seen["saved_name"])
            done = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"),
                                   "--report", str(report), "--selection", str(saved),
                                   "--out", str(tmp / "final.html"), "--strict"],
                                  capture_output=True, text=True)
            check("16 the command line makes the final report from it, every row found",
                  done.returncode == 0 and (tmp / "final.html").is_file(),
                  (done.stdout + done.stderr)[-300:])
            if (tmp / "final.html").is_file():
                final_page = (tmp / "final.html").read_text()

        # ---- 17 -------------------------------------------------------------------
        with_rows = [t for t in built if included_rows[t["id"]]]
        check("17 the final report: one section per table with rows, with their number",
              seen["final_sections"] == [f"{t['title']} ({len(included_rows[t['id']])})"
                                         for t in with_rows], str(seen["final_sections"]))
        check("17 and the rows themselves",
              seen["final_rows"] == [[t["id"], len(included_rows[t["id"]])] for t in with_rows],
              str(seen["final_rows"]))
        want_views = []
        for table in event_tables:
            tid, form = table["id"], table["form"]
            if not included_rows[tid]:
                continue
            line = " · ".join(table_view.describe_view(form, combined[tid], table["labels"])
                              + table_view.describe_sort(form, table["default_sort"], table["labels"]))
            want_views.append([tid, line])
            if final_page is not None:
                check(f"17 {tid}: the command line prints the same values in force",
                      line in final_page.replace("<wbr>", ""), line)
        events_seen = [[v[0], v[1].rsplit(" (", 1)[0]] for v in seen["final_views"] if v[0] in {t["id"] for t in event_tables}]
        check("17 the closing section prints the values that were in force on a table of events",
              all(v in events_seen for v in want_views), f"{events_seen} for {want_views}")
        check("17 and they stand there once: no line of them above a table",
              seen["final_above"] == [] and len({v[0] for v in seen["final_views"]}) == len(seen["final_views"]),
              str(seen["final_above"])[:300])
        if selection:
            model = final_report.final_model(manifest, report, selection)
            # So does a plain table with a row in the report and controls: the
            # page says what the same rules say in Python.
            for section in model["sections"]:
                table = by_id[section["table"]]
                if table in event_tables:
                    continue
                line = " · ".join(section["view"] or [])
                stated = [v[1].rsplit(" (", 1)[0] for v in seen["final_views"] if v[0] == table["id"]]
                if not table["form"]["controls"] and not stated:
                    continue
                check(f"17 {table['id']}: a plain table's values that were in force stand in the closing section",
                      stated == [line], f"{stated} for {line}")
                if final_page is not None:
                    check(f"17 {table['id']}: the command line prints the same", line in final_page.replace("<wbr>", ""), line)
            for section in model["sections"]:
                table = by_id[section["table"]]
                if table not in event_tables:
                    continue
                printed = final_report.printed_form(table, section, words)
                page_rows = [r for r in seen["final_cells"] if r[0] == table["id"]]
                check(f"17 {table['id']}: the rows are printed in the form, the rows of the command line",
                      [r[1] for r in page_rows] == [r["key"] for r in printed["rows"]],
                      str([r[1] for r in page_rows]))
                in_tab = [key_of(table, r) for r in table_view.sort_rows(
                    sorted(included_rows[table["id"]]), store[table["id"]],
                    table["default_sort"], words)]
                check(f"17 {table['id']}: in the order of the table in the page (its sort), "
                      f"not of the source",
                      [r[1] for r in page_rows] == in_tab, f"{[r[1] for r in page_rows]} for {in_tab}")
                unlike = []
                for page_row, row in zip(page_rows, printed["rows"]):
                    for (cell, text, hrefs), mine in zip(page_row[2], row["cells"]):
                        want_text = "".join(p["text"] for p in mine["parts"])
                        want_hrefs = [p["href"] for p in mine["parts"] if p["kind"] == "link"]
                        if (cell != mine["cell"] or squeezed(text) != squeezed(want_text)
                                or hrefs != want_hrefs):
                            unlike.append(f"{page_row[1]}.{cell}: {text!r} {hrefs} for "
                                          f"{want_text!r} {want_hrefs}")
                check(f"17 {table['id']}: cell for cell what the command line prints, links included",
                      not unlike and len(page_rows) > 0, "; ".join(unlike[:3]))
                sides = [c for c in table["form"]["cells"]["final"] or table["form"]["cells"]["row"] if c["kind"] == "side"]
                check(f"17 {table['id']}: a side is printed with its start and its end",
                      all(len(c["columns"]) == 5 for c in sides) and len(sides) >= 1)

        # ---- 18, 19 ----------------------------------------------------------------
        check("18 the selection is kept when the page is opened again",
              seen["final_after_reload"] == seen["final_before_save"], seen["final_after_reload"])
        for table in event_tables:
            tid = table["id"]
            want = expected(table, table["default_filters"], table["default_sort"],
                            included=len(included_rows[tid]))
            check(f"18 {tid}: and the table is back at its starting view",
                  same(seen["events"][tid]["after_reload"], want),
                  said(seen["events"][tid]["after_reload"], want))
        check("19 the selection can be cleared", seen["final_cleared"] == final_words(0),
              seen["final_cleared"])
        check("19 and comes back from the file", seen["final_loaded"] == seen["final_before_save"],
              seen["final_loaded"])
        for table in event_tables:
            tid = table["id"]
            want = expected(table, combined[tid], table["default_sort"],
                            included=len(included_rows[tid]))
            check(f"19 {tid}: with the values in force that were saved: buttons, boxes and rows",
                  same(seen["events"][tid]["after_load"], want),
                  said(seen["events"][tid]["after_load"], want))
        check("the three keys of each table of events open",
              sorted(k[0] for k in seen["keys_open"]) == sorted(["read", "columns", "detail"]
                                                               * len(event_tables))
              and all(k[2] > len(k[1]) + 40 for k in seen["keys_open"]), str(seen["keys_open"]))

        # ---- 20 -------------------------------------------------------------------
        sys.path.insert(0, str(REPO / "bin"))
        import evidence_rules
        open_flank = evidence_rules.needed(
            evidence_rules.load(REPO / "assets" / "al_evidence_rules.tsv"), "igv_open_flank_bp")
        reached = set()
        for one in seen["igv"]:
            what = f"20 {one['table']} ({one['how']})"
            href = str(one["href"])
            folder = href.split("#", 1)[0].rsplit("/", 1)[0]
            check(f"{what}: links to a page of the report",
                  (report / href.split("#", 1)[0]).is_file(), href)
            if (report / href.split("#", 1)[0]).is_file():
                reached.add(folder)
            check(f"{what}: and names the place of its row, for the page to open at",
                  re.search(r"#at=[^:#&]+:\d+$", href) is not None, href)
            check(f"{what}: the page draws", one.get("canvases", 0) > 0, str(one.get("canvases")))
            place = re.search(r"#at=([^:#&]+):(\d+)$", href)
            shown_at = re.match(r"([^:]+):([\d,]+)-([\d,]+)$", (one.get("loci") or [""])[0])
            if place and shown_at:
                at = int(place.group(2))
                left_end, right_end = (int(n.replace(",", "")) for n in shown_at.group(2, 3))
                where = (shown_at.group(1) == place.group(1)
                         and abs(left_end - (at - open_flank)) <= 1
                         and abs(right_end - (at + open_flank)) <= 1)
            else:
                where = False
            check(f"{what}: the page opens at that place, with the bases of the rules row on each side",
                  where, f"{one.get('loci')} for {href}")
            page_folder = (report / href.split("#", 1)[0]).parent
            check(f"{what}: with the report's own copy of the viewer, and no other script",
                  len(one.get("scripts") or []) == 1
                  and (page_folder / one["scripts"][0]).resolve()
                  == (report / "igv" / "viewer" / "igv.min.js").resolve(), str(one.get("scripts")))
        folders = {t["pages"]["folder"] for t in built if t.get("pages")}
        check("20 every folder of pages of the report was reached by a link that was followed",
              folders <= reached and len(folders) > 0, f"{sorted(folders)} reached {sorted(reached)}")
        check("20 a row, a record and a pair were each followed",
              {"record", "pair"} <= {one["how"] for one in seen["igv"]}
              and {"row", "grid"} & {one["how"] for one in seen["igv"]},
              str(sorted({one["how"] for one in seen["igv"]})))

        # ---- 21 -------------------------------------------------------------------
        check("21 no request but to files of the report", seen["outside"] == [],
              str(seen["outside"][:5]))
        check("21 no error and no warning of the browser", seen["errors"] == [],
              str(seen["errors"][:5]))

    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
