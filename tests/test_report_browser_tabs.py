#!/usr/bin/env python3
"""
test_report_browser_tabs.py

Opens the constructed example of a case report in a browser without a screen
and goes through every tab as a reader does: it clicks and it types. What
the page then shows is held to the tables of the report, read here from its
data files, and to the same rules in Python (bin/report_builder/
table_view.py, final_report.py).

The report is the one of tests/constructed_case/constructed_case.zip: a made
up report that no patient ever was (tools/make_report_example.py). No report
of a patient is ever opened by this test.

tests/test_report_browser.py uses the tables of the tab the report opens on
in depth. This test uses every table of every tab once, the row a reader
chooses, the tables that follow that row, and the figures.

Before anything is ticked
-------------------------
  0. the final report of the page as it     no row of any table; the sample, the
     opens                                  chosen row, the values in force and
                                            the versions stand there
Every table of every tab
------------------------
  1. its tab is shown, the table unfolded   it has rows, an Include box on
                                            each, "Include all shown" and
                                            "Clear included"
  2. the box of one row is ticked           the header counts one more; the
                                            final report holds that row in
                                            the section of that table, and
                                            nothing else
  3. the box is unticked                    the count is back; the final
                                            report has lost the row
  4. "Include all shown", then              every row shown is included;
     "Clear included"                       then none
A table on which the reader chooses one row
-------------------------------------------
  5. the page opens                         on the row the report starts
                                            on: the strip names it and says
                                            who chose it, with its cards,
                                            its lines (each with a Copy
                                            button) and its picture, drawn
  6. the tables that follow it              hold the rows of that row only
  7. another row is chosen                  the strip, the cards, the lines
                                            and the picture are of that
                                            row; the strip says what the
                                            report started on and how a
                                            rerun follows the choice; the
                                            tables that follow hold its rows
  8. a row of a following table is          the page asks first. "No": the
     included, then another row chosen      row and the choice stay. "Yes":
                                            the row leaves the selection
                                            and the choice changes
The figure
----------
  9. the whole genome                       every track draws every value
                                            of its source; over each track
                                            the lines of the chosen row;
                                            the scale the asset table gives
 10. one chromosome, by its button          the values and the lines of
                                            that chromosome and no other;
                                            the key names the states in view
 11. the pointer over a track               the place, and for each track
                                            the value measured there and
                                            what the chosen row says there;
                                            the pointer away: nothing read
 12. another row is chosen                  the measured values stay; the
                                            lines are those of that row
A plain table with a row of controls
------------------------------------
 13. each Show button; a number typed       the rows the table says, and
     into each box (a lowest value in       the values in force say it
     whole numbers or in any number, a
     highest value); its quick button;
     a box and a Show button together
 14. Reset                                  the starting view again
The selection and the final report
----------------------------------
 15. another row chosen, one row of every   the header counts them; the
     table of every tab ticked, and the     file holds every one of them
     selection saved                        and the chosen row with its
                                            lines
 16. the final report in the page           the chosen row as a value in
                                            force, how a rerun follows it,
                                            one section per table, and the
                                            picture of an included row
                                            that has one, drawn
 17. the command line                       the same sections, the same
                                            line of the chosen row, the
                                            pictures inside the file
 18. the page is opened again               the choice and the selection
                                            are kept
 19. the storage cleared, opened again      the row the report starts on;
                                            nothing included
 20. the file loaded                        the choice and the rows are back
 21. a file whose included rows belong to   the final report says so, row
     a row that is not the chosen one       by row, and leaves them out
 22. nothing is asked of any host           no request but to files of the
                                            report; no error
A table whose columns follow the chosen row
-------------------------------------------
 23. another row is chosen                  the columns the page holds, the
                                            cells it draws and the value
                                            in force are those of that
                                            row; an included row stays
                                            included, nothing is asked,
                                            and the final report prints
                                            its cells as they read for
                                            the chosen row (in the page,
                                            from the saved file, opened
                                            again, loaded). A table shown
                                            as a browser draws those
                                            columns in the row that is
                                            opened, and prints the row in
                                            the cells of its form
A plain table whose opened row lists its columns in groups
-----------------------------------------------------------
 24. a row is opened, the other columns     the headings of the form in
     loaded, the row clicked again          their order, every column once
                                            under the heading the form
                                            gives, the cells of the row;
                                            the click closes it. A browser
                                            heads the row by the title of
                                            its card and shows the column
                                            of every transcript as a table
The pages of tools a tab shows whole
------------------------------------
 25. before its tab is opened               the frame holds no page
     the tab is opened                      the frame holds the first page
                                            of the view, from the report's
                                            own folder
     each button                            the frame holds that page, the
                                            button is the marked one, and
                                            the link beside the buttons
                                            opens the same page
     a link of one page to another page     followed inside the frame
     of the view

The browser is not part of the pipeline. It lives in an environment of its
own (docs/REPORT_TESTS.md): REPORT_TEST_ENV, default the environment on the
laboratory's server. Without it this test fails and says so.

With --shots DIR the pictures of the page are kept there.
"""

import fnmatch
import functools
import html
import json
import math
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
A4 = 190 / 25.4 * 96      # the width of a printed A4 page less 10 mm on each side, in px
MANY = 500               # more rows than this: the page asks before it includes them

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

GRID = """(q) => {
  const root = document.querySelector(q);
  const out = { counter: root.querySelector('.rt-counter').textContent,
                keys: Array.from(root.querySelectorAll('tbody tr[data-key]')).map(e => e.getAttribute('data-key')),
                inforce: Array.from(root.querySelectorAll('.rt-chips .rt-inforce'))
                              .map(e => [e.getAttribute('data-part'), e.textContent]),
                chips: Array.from(root.querySelectorAll('.rt-chips .rt-chip')).map(e => e.getAttribute('data-column')),
                boxes: Array.from(root.querySelectorAll('tbody tr[data-key]'))
                            .filter(e => e.querySelector('td.rt-include input[type=checkbox]')).length,
                show: -1, typed: {}, steps: {},
                reset_disabled: root.querySelector('[data-act="reset"]').disabled };
  root.querySelectorAll('.ev-filters [data-control]').forEach(node => {
    const name = node.getAttribute('data-control');
    if (node.tagName === 'INPUT') { out.typed[name] = node.value; return; }
    const buttons = Array.from(node.children);
    if (buttons.length && buttons[0].hasAttribute('data-show')) {
      out.show = buttons.findIndex(b => b.classList.contains('active'));
    } else {
      const active = buttons.findIndex(b => b.classList.contains('active'));
      out.steps[name] = active < 0 ? null : buttons[active].getAttribute('data-value');
    }
  });
  return out;
}"""

OPENED = """(q) => {
  const box = document.querySelector(q + ' .rt-detail');
  if (!box || box.hidden) { return null; }
  const out = { head: box.querySelector('strong').textContent, groups: [], cells: {} };
  let at = null;
  Array.from(box.querySelector('dl.rt-cells').children).forEach(node => {
    if (node.classList.contains('rt-cells-group')) {
      at = [node.getAttribute('data-group'), []]; out.groups.push(at);
    } else if (node.tagName === 'DT') {
      if (!at) { at = [null, []]; out.groups.push(at); }
      at[1].push(node.getAttribute('title'));
      out.cells[node.getAttribute('title')] = node.nextElementSibling.textContent;
    }
  });
  return out;
}"""

STRIP = """(id) => {
  const box = document.querySelector('.cr-choice[data-choice="' + id + '"]');
  if (!box) { return null; }
  const key = box.querySelector('.cr-choice-key'), by = box.querySelector('.cr-choice-by');
  const rerun = box.querySelector('.cr-choice-rerun'), img = box.querySelector('.cr-choice-picture img');
  const include = box.querySelector('[data-act="include-chosen"]');
  return { key: key ? key.getAttribute('data-key') : null, head: key ? key.textContent : null,
           by: by ? by.textContent : null, include: include ? include.checked : null,
           cards: Array.from(box.querySelectorAll('.cr-choice-card')).map(c => [c.getAttribute('data-card'),
             c.querySelector('.cr-choice-card-label').textContent, c.querySelector('.cr-choice-card-value').textContent]),
           lines: Array.from(box.querySelectorAll('dd[data-line]')).map(d => [d.getAttribute('data-line'),
             d.querySelector('.cr-choice-text').textContent, d.querySelectorAll('button[data-copy]').length]),
           rerun: rerun ? rerun.textContent : null, picture: img ? img.getAttribute('src') : null };
}"""

FIGURE = """(id) => {
  const held = window.REPORT_PAGE.figures[id];
  const root = document.querySelector('.fig[data-figure="' + id + '"]');
  function inked(canvas) {
    /* read from a copy made for reading, so that the page's own canvas is left as it is */
    const copy = document.createElement('canvas');
    copy.width = canvas.width; copy.height = canvas.height;
    const g = copy.getContext('2d', { willReadFrequently: true });
    g.drawImage(canvas, 0, 0);
    const data = g.getImageData(0, 0, copy.width, copy.height).data;
    let n = 0;
    for (let i = 3; i < data.length; i += 4) { if (data[i]) { n++; } }
    return n;
  }
  return { drawn: JSON.parse(JSON.stringify(held.drawn)),
           pager: Array.from(root.querySelectorAll('.fig-pager button')).map(b => [b.getAttribute('data-view'),
             b.textContent, b.classList.contains('active')]),
           key: Array.from(root.querySelectorAll('.fig-legend .fig-key')).map(k => [k.getAttribute('data-state'),
             k.getAttribute('data-chosen'), k.textContent.trim()]),
           readout: root.querySelector('.fig-readout').textContent,
           tracks: Array.from(root.querySelectorAll('.fig-track')).map(t => [t.getAttribute('data-track'),
             t.querySelector('.fig-title strong').textContent, inked(t.querySelector('canvas'))]),
           not_run: Array.from(root.querySelectorAll('.fig-notrun')).map(p => p.getAttribute('data-track')) };
}"""

HELD = """(arg) => {
  /* the columns of a table as the page holds them, row by row; null for a column not loaded */
  const table = window.REPORT_PAGE.tables[arg.id], out = {};
  arg.columns.forEach(name => {
    out[name] = table.has(name)
      ? Array.from({ length: table.rows }, (_, row) => table.column(name).cell(row)) : null;
  });
  return out;
}"""

DRAWN = """(q) => {
  /* the cells of the rows that are drawn, by the name of their column */
  const root = document.querySelector(q), at = {};
  root.querySelectorAll('thead th[data-column]').forEach(th => {
    at[th.getAttribute('data-column')] = Array.from(th.parentNode.children).indexOf(th);
  });
  return { columns: Object.keys(at),
           rows: Array.from(root.querySelectorAll('tbody tr[data-key]')).map(tr => {
             const cells = {};
             Object.keys(at).forEach(name => { cells[name] = tr.children[at[name]].textContent; });
             return [tr.getAttribute('data-key'), cells];
           }) };
}"""

FINAL = """() => {
  const body = document.getElementById('final-body');
  return { sections: Array.from(body.querySelectorAll('h3')).map(e => e.textContent),
           views: Array.from(body.querySelectorAll('p.final-view[data-table]')).map(p =>
             [p.getAttribute('data-table'), p.textContent]),
           cells: Array.from(body.querySelectorAll('table.final-table tbody tr')).map(tr =>
             [tr.parentNode.parentNode.getAttribute('data-table'), tr.getAttribute('data-key'),
              Array.from(tr.parentNode.parentNode.querySelectorAll('thead th')).map(th => th.getAttribute('title')),
              Array.from(tr.children).map(td => td.textContent)]),
           rows: Array.from(body.querySelectorAll('table.final-table tbody tr')).map(tr =>
             [tr.parentNode.parentNode.getAttribute('data-table'), tr.getAttribute('data-key')]),
           choices: Array.from(body.querySelectorAll('p.final-choice')).map(p => [p.getAttribute('data-choice'), p.textContent]),
           pictures: Array.from(body.querySelectorAll('figure.final-picture')).map(f => [f.getAttribute('data-table'),
             f.getAttribute('data-key'), f.querySelector('img').getAttribute('src'), f.querySelector('img').naturalWidth,
             f.querySelector('figcaption').textContent]),
           not_chosen: Array.from(body.querySelectorAll('#final-not-chosen li')).map(li => li.textContent),
           chosen: Array.from(body.querySelectorAll('.final-chosen')).map(d => [d.getAttribute('data-choice-of'),
             Array.from(d.querySelectorAll('[data-card]')).map(c => [c.getAttribute('data-card'), c.querySelector('strong').textContent]),
             Array.from(d.querySelectorAll('dd[data-line]')).map(l => [l.getAttribute('data-line'), l.textContent]),
             d.querySelector('img') && d.querySelector('img').naturalWidth ? d.querySelector('img').getAttribute('src') : null]),
           filters: Array.from(body.querySelectorAll('dd[data-filters-of]')).map(d => [d.getAttribute('data-filters-of'), d.textContent]),
           always: Array.from(body.querySelectorAll('dd[data-item]')).map(d => [d.getAttribute('data-item'), d.textContent]),
           widest: Array.from(body.querySelectorAll('table, figure img, dl')).map(t =>
             [t.getAttribute('data-table') || t.className || t.tagName, t.getBoundingClientRect().width]),
           none: !!body.querySelector('.final-none') };
}"""


def drive(report, out_json, shots):
    from playwright.sync_api import sync_playwright

    report = Path(report).resolve()
    plan = json.loads(os.environ["REPORT_PLAN"])
    seen = {"tables": {}, "choice": {}, "figures": {}, "controls": {}, "all": {}, "following": {},
            "detail": {}, "views": {},
            "errors": [], "outside": [], "dialogs": []}
    answer = {"yes": True}

    def shot(page, name, full=False):
        if shots:
            page.wait_for_timeout(400)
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

        def asked(dialog):
            seen["dialogs"].append([dialog.type, dialog.message, answer["yes"]])
            if answer["yes"]:
                dialog.accept()
            else:
                dialog.dismiss()
        page.on("dialog", asked)

        def sel(table, rest=""):
            return f'.rt[data-table="{table}"] {rest}'.strip()

        rows = "tbody tr[data-key]"

        def opened():
            page.wait_for_function("() => window.REPORT_PAGE")
            page.evaluate("() => document.querySelectorAll('details[data-folded]')"
                          ".forEach(d => { d.open = true; })")
            page.wait_for_timeout(300)

        def go(tab):
            page.click(f'.nav-link[data-tab="{tab}"]')
            page.wait_for_timeout(200)

        def header():
            return page.inner_text("#final-open")

        def counter(table):
            return page.inner_text(sel(table["id"], ".ev-count" if table["events"] else ".rt-counter"))

        def has_rows(table, wait):
            try:
                page.wait_for_selector(sel(table["id"], rows), timeout=wait, state="attached")
                return True
            except Exception:  # no row in this view: said by what is returned
                return False

        def widen(table):
            """A starting view without a row: the filters are taken away,
            as a reader would do it."""
            if table["events"]:
                page.click(sel(table["id"], f'[data-control="show"] [data-show="{table["widest"]}"]'))
            else:
                while page.query_selector(sel(table["id"], ".rt-chip button")):
                    page.click(sel(table["id"], ".rt-chip button >> nth=0"))
            return has_rows(table, 3000)

        def final(picture=None):
            page.click("#final-open")
            page.wait_for_selector("#final-report:not([hidden])")
            try:
                page.wait_for_function("() => Array.from(document.querySelectorAll('#final-body img'))"
                                       ".every(i => i.complete)", timeout=20000)
            except Exception as exc:
                seen["errors"].append(f"a picture of the final report did not load: {str(exc)[:160]}")
            got = page.evaluate(FINAL)
            if picture:
                shot(page, picture, True)
            page.click("#final-close")
            return got

        def first_box(table):
            return sel(table["id"], rows + " td.rt-include input >> nth=0")

        def first_key(table):
            return page.get_attribute(sel(table["id"], rows + " >> nth=0"), "data-key")

        def grid(table_id):
            return page.evaluate(GRID, sel(table_id))

        def figure(fig_id):
            return page.evaluate(FIGURE, fig_id)

        def choose(table_id, key):
            page.click(sel(table_id, f"tbody tr[data-key={json.dumps(key)}] .rt-radio"))
            page.wait_for_timeout(400)

        def picture_drawn(table_id):
            """The picture of the chosen row, unfolded: whether it drew."""
            fold = f'.cr-choice[data-choice="{table_id}"] details.cr-choice-picture'
            if not page.query_selector(fold):
                return None
            page.evaluate("(q) => { document.querySelector(q).open = true; }", fold)
            page.locator(fold + " img").scroll_into_view_if_needed()
            try:
                page.wait_for_function("(q) => { const i = document.querySelector(q + ' img'); "
                                       "return i.complete && i.naturalWidth > 0; }", arg=fold, timeout=20000)
            except Exception:  # not drawn: said by the width below
                pass
            return page.evaluate("(q) => document.querySelector(q + ' img').naturalWidth", fold)

        def box_of(table_id, key):
            return sel(table_id, f"tbody tr[data-key={json.dumps(key)}] td.rt-include input")

        def dependent(dep):
            """A table whose columns follow the chosen row, on its own tab:
            what it shows, the columns as the page holds them, the cells
            that are drawn."""
            go(dep["tab"])
            has_rows({"id": dep["id"]}, 5000)
            page.wait_for_timeout(300)
            drawn = page.evaluate(DRAWN, sel(dep["id"]))
            if dep["browser"]:
                # A browser draws the columns that follow the chosen row
                # where a row is opened: the first card is opened and read.
                key = first_key({"id": dep["id"]})
                page.click(sel(dep["id"], rows + " td:nth-child(3) >> nth=0"))
                page.wait_for_selector(sel(dep["id"], ".vb-detail-cells dl.rt-cells"))
                drawn = {"columns": dep["columns"],
                         "rows": [[key, page.evaluate(OPENED, sel(dep["id"]))["cells"]]]}
                page.click(sel(dep["id"], '[data-act="detail-close"]'))
            return {"grid": grid(dep["id"]),
                    "held": page.evaluate(HELD, {"id": dep["id"], "columns": dep["columns"]}),
                    "drawn": drawn}

        def dependents(choice):
            found = {dep["id"]: dependent(dep) for dep in choice["dependents"]}
            if found:
                go(choice["tab"])
            return found

        def snapshot(choice):
            cid = choice["table"]
            return {"dependents": dependents(choice),
                    "strip": page.evaluate(STRIP, cid),
                    "radio": page.eval_on_selector_all(
                        sel(cid, rows),
                        "els => els.filter(e => e.querySelector('.rt-radio') && "
                        "e.querySelector('.rt-radio').checked).map(e => e.getAttribute('data-key'))"),
                    "followers": {f: grid(f) for f in choice["followers"]},
                    "figures": {f: figure(f) for f in choice["figures"]},
                    "header": header(), "picture_width": picture_drawn(cid)}

        page.goto(report.as_uri() + "/index.html")
        opened()

        # ---- 0: nothing is in the final report before the reader includes it ------
        seen["untouched"] = final()

        # ---- 25: the pages of tools a tab shows whole -----------------------------
        def frame_of(vid):
            node = page.query_selector(f"#view-{vid} iframe.pv-frame")
            return node.content_frame() if node else None

        def frame_state(vid):
            page.wait_for_timeout(500)
            frame = frame_of(vid)
            return {"url": frame.url if frame else None,
                    "title": frame.title() if frame else None,
                    "open": page.get_attribute(f"#view-{vid} a.pv-open", "href"),
                    "marked": page.eval_on_selector_all(
                        f"#view-{vid} button.pv-pick",
                        "els => els.filter(e => e.classList.contains('active') && "
                        "e.getAttribute('aria-pressed') === 'true').map(e => e.getAttribute('data-page'))")}

        for view in plan["views"]:
            vid = view["id"]
            e = seen["views"][vid] = {"pages": {}, "followed": []}
            e["before"] = page.get_attribute(f"#view-{vid} iframe.pv-frame", "src")
            go(view["tab"])
            e["start"] = frame_state(vid)
            e["buttons"] = page.eval_on_selector_all(
                f"#view-{vid} button.pv-pick", "els => els.map(e => [e.getAttribute('data-page'), e.innerText])")
            for file in view["pages"]:
                page.click(f'#view-{vid} button.pv-pick[data-page="{file}"]')
                e["pages"][file] = frame_state(vid)
            for link in view["links"]:
                page.click(f'#view-{vid} button.pv-pick[data-page="{link["from"]}"]')
                page.wait_for_timeout(500)
                frame_of(vid).click(f'a[href="{link["href"]}"]')
                page.wait_for_timeout(700)
                e["followed"].append(frame_of(vid).url)
            shot(page, f"tabs_00_pages_{vid}.png")

        # ---- 1-4: every table of every tab ---------------------------------------
        for tab in plan["tabs"]:
            go(tab["id"])
            for table in tab["tables"]:
                tid = table["id"]
                e = seen["tables"][tid] = {"widened": False, "row": True}
                if not has_rows(table, 8000):
                    e["widened"] = True
                    if not widen(table):
                        e["row"] = False
                        continue
                e["buttons"] = {}
                for act in ("include-shown", "include-none"):
                    node = page.query_selector(sel(tid, f'[data-act="{act}"]'))
                    e["buttons"][act] = node.inner_text() if node else None
                e["drawn"] = len(page.query_selector_all(sel(tid, rows)))
                e["boxes"] = len(page.query_selector_all(sel(tid, rows + " td.rt-include input[type=checkbox]")))
                e["before"], e["counter_before"] = header(), counter(table)
                e["key"] = first_key(table)
                page.check(first_box(table))
                e["ticked"], e["counter_ticked"] = header(), counter(table)
                e["final_ticked"] = final()
                page.uncheck(first_box(table))
                e["unticked"] = header()
                e["final_unticked"] = final()
                page.click(sel(tid, '[data-act="include-shown"]'))
                e["all"], e["counter_all"] = header(), counter(table)
                page.click(sel(tid, '[data-act="include-none"]'))
                e["none"], e["counter_none"] = header(), counter(table)
                if e["widened"]:
                    page.click(sel(tid, '[data-act="reset"]'))
        shot(page, "tabs_01_last_tab.png")

        # ---- 9-11: the figures, under the row the report starts on ---------------
        for fig in plan["figures"]:
            fid = fig["id"]
            go(fig["tab"])
            root = f'.fig[data-figure="{fid}"]'
            page.wait_for_function("(id) => window.REPORT_PAGE.figures[id] && "
                                   "Object.keys(window.REPORT_PAGE.figures[id].drawn).length > 0", arg=fid)
            e = seen["figures"][fid] = {"whole": figure(fid), "views": {}}
            shot(page, f"tabs_02_{fid}_whole.png")

            def pointed(at):
                canvas = root + " .fig-track canvas >> nth=0"
                box = page.locator(canvas).bounding_box()
                page.hover(canvas, position={"x": box["width"] * at, "y": box["height"] / 2})
                page.wait_for_timeout(150)
                text = page.inner_text(root + " .fig-readout")
                crosses = page.eval_on_selector_all(root + " .fig-cross", "els => els.filter(c => !c.hidden).length")
                page.mouse.move(2, 2)
                page.wait_for_timeout(150)
                return {"at": at, "width": box["width"], "text": text, "crosses": crosses,
                        "away": page.inner_text(root + " .fig-readout")}

            e["whole_pointed"] = [pointed(at) for at in fig["points"]]
            for name in fig["views"]:
                page.click(root + f" .fig-pager button[data-view={json.dumps(name)}]")
                page.wait_for_timeout(250)
                view = figure(fid)
                view["pointed"] = [pointed(at) for at in fig["points"]]
                e["views"][name] = view
            shot(page, f"tabs_03_{fid}_one_chromosome.png")
            page.click(root + ' .fig-pager button[data-view=""]')
            page.wait_for_timeout(250)
            e["whole_again"] = figure(fid)

        # ---- 5-8, 12: the row a reader chooses -----------------------------------
        for choice in plan["choices"]:
            cid = choice["table"]
            go(choice["tab"])
            e = seen["choice"][cid] = {"start": snapshot(choice)}
            shot(page, f"tabs_04_{cid}_start.png")
            choose(cid, choice["other"])
            e["other"] = snapshot(choice)
            shot(page, f"tabs_05_{cid}_other.png")
            if choice["followers"]:
                follower = {"id": choice["followers"][0], "events": False}
                e["held_key"] = first_key(follower)
                page.check(first_box(follower))
                e["held_header"] = header()
                answer["yes"], at = False, len(seen["dialogs"])
                choose(cid, choice["third"])
                e["refused"] = snapshot(choice)
                e["refused_dialogs"] = seen["dialogs"][at:]
                e["refused_held"] = page.is_checked(first_box(follower))
                answer["yes"], at = True, len(seen["dialogs"])
                choose(cid, choice["third"])
                e["accepted"] = snapshot(choice)
                e["accepted_dialogs"] = seen["dialogs"][at:]
            choose(cid, choice["start"])
            e["back"] = snapshot(choice)

        # ---- 23: the columns of a table that follow the chosen row ---------------
        for choice in plan["choices"]:
            cid = choice["table"]
            for dep in choice["dependents"]:
                e = seen["following"][dep["id"]] = {}
                table = {"id": dep["id"], "events": False}
                go(dep["tab"])
                e["row"] = has_rows(table, 5000)
                e["widened"] = False
                if not e["row"]:
                    e["row"] = e["widened"] = widen(table)
                if not e["row"]:
                    continue
                key = e["key"] = first_key(table)
                page.check(box_of(dep["id"], key))
                e["header"] = header()
                e["final_start"] = final()
                at = len(seen["dialogs"])
                go(choice["tab"])
                choose(cid, choice["other"])
                e["other"] = dependent(dep)
                e["dialogs"] = seen["dialogs"][at:]
                e["header_other"] = header()
                e["held_other"] = page.is_checked(box_of(dep["id"], key))
                shot(page, f"tabs_09_{dep['id']}_other_row.png")
                e["final_other"] = final()
                go(choice["tab"])
                choose(cid, choice["start"])
                e["back"] = dependent(dep)
                e["final_back"] = final()
                page.uncheck(box_of(dep["id"], key))
                e["header_end"] = header()
                if e["widened"]:
                    page.click(sel(dep["id"], '[data-act="reset"]'))
                    page.wait_for_timeout(200)

        # ---- 13, 14: a plain table with a row of controls ------------------------
        for mine in plan["controls"]:
            tid = mine["table"]
            go(mine["tab"])
            e = seen["controls"][tid] = {"start": grid(tid), "show": {}}
            for index in mine["show"]:
                page.click(sel(tid, f'[data-control="show"] [data-show="{index}"]'))
                page.wait_for_timeout(200)
                e["show"][str(index)] = grid(tid)
            page.click(sel(tid, f'[data-control="show"] [data-show="{mine["show_start"]}"]'))
            e["steps"] = {}
            for step in mine["steps"]:
                page.click(sel(tid, f'[data-control="{step["name"]}"] [data-value="{step["other"]}"]'))
                page.wait_for_timeout(200)
                e["steps"][step["name"]] = grid(tid)
                page.click(sel(tid, f'[data-control="{step["name"]}"] [data-value="{step["start"]}"]'))
                page.wait_for_timeout(200)
            e["typed"], e["quick"] = {}, {}
            for at, box in enumerate(mine["boxes"]):
                name = box["name"]
                page.fill(sel(tid, f'input[data-control="{name}"]'), box["typed"])
                page.wait_for_timeout(200)
                e["typed"][name] = grid(tid)
                page.click(sel(tid, f'[data-fill="{name}"] [data-value="{box["quick"]}"]'))
                page.wait_for_timeout(200)
                e["quick"][name] = grid(tid)
                if at + 1 < len(mine["boxes"]):
                    page.fill(sel(tid, f'input[data-control="{name}"]'), "")
                    page.wait_for_timeout(200)
                    continue
                page.click(sel(tid, f'[data-control="show"] [data-show="{mine["both"]}"]'))
                page.wait_for_timeout(200)
                e["both"] = grid(tid)
            if not mine["boxes"]:
                # a table with Show buttons alone: another button, so that
                # Reset has a view to go back from
                page.click(sel(tid, f'[data-control="show"] [data-show="{mine["show"][0]}"]'))
                page.wait_for_timeout(200)
            shot(page, f"tabs_06_{tid}_controls.png")
            page.click(sel(tid, '[data-act="reset"]'))
            page.wait_for_timeout(200)
            e["reset"] = grid(tid)

        # ---- 24: a row opened, its columns under the headings of the form --------
        for mine in plan["detail"]:
            tid = mine["table"]
            go(mine["tab"])
            e = seen["detail"][tid] = {"key": first_key({"id": tid})}
            page.click(sel(tid, rows + " td:nth-child(3) >> nth=0"))
            page.wait_for_timeout(200)
            if mine["browser"]:
                # the columns of an opened row of a browser come from its piece of rows
                page.wait_for_selector(sel(tid, ".vb-detail-cells dl.rt-cells"))
                e["transcripts"] = page.eval_on_selector_all(
                    sel(tid, ".vb-transcripts tbody tr"),
                    "els => els.map(tr => Array.from(tr.children).map(td => td.textContent))")
            e["first"] = page.evaluate(OPENED, sel(tid))
            if page.query_selector(sel(tid, '.rt-detail [data-act="load-all"]')):
                page.click(sel(tid, '.rt-detail [data-act="load-all"]'))
                page.wait_for_function(
                    "(q) => !document.querySelector(q)", arg=sel(tid, '.rt-detail [data-act="load-all"]'))
            e["all"] = page.evaluate(OPENED, sel(tid))
            shot(page, f"tabs_10_{tid}_row_opened.png", full=True)
            page.click(sel(tid, rows + " td:nth-child(3) >> nth=0"))
            page.wait_for_timeout(200)
            e["closed"] = page.evaluate(OPENED, sel(tid)) is None

        # ---- 15: another row chosen, one row of every table ticked, saved --------
        for choice in plan["choices"]:
            go(choice["tab"])
            choose(choice["table"], choice["other"])
        ticked = {}
        for tab in plan["tabs"]:
            go(tab["id"])
            for table in tab["tables"]:
                if not seen["tables"][table["id"]]["row"]:
                    continue
                if seen["tables"][table["id"]]["widened"]:
                    widen(table)
                ticked[table["id"]] = [first_key(table)]
                page.check(first_box(table))
        for choice in plan["choices"]:
            go(choice["tab"])
            strip = f'.cr-choice[data-choice="{choice["table"]}"] [data-act="include-chosen"]'
            if not page.is_checked(strip):
                page.check(strip)
                ticked[choice["table"]].append(choice["other"])
        everything = seen["all"]
        everything["ticked"] = ticked
        everything["header"] = header()
        with page.expect_download() as download:
            page.click("#selection-save")
        saved = Path(out_json).with_name("saved.selection.json")
        download.value.save_as(str(saved))

        # ---- 16: the final report in the page ------------------------------------
        everything["final"] = final("tabs_07_final_report.png")

        def state():
            return {"header": header(),
                    "choices": {c["table"]: snapshot(c) for c in plan["choices"]}}

        # ---- 18: opened again ----------------------------------------------------
        page.reload()
        opened()
        for choice in plan["choices"]:
            go(choice["tab"])
        everything["reloaded"] = state()

        # ---- 19: the storage cleared, opened again -------------------------------
        page.evaluate("() => window.localStorage.clear()")
        page.reload()
        opened()
        for choice in plan["choices"]:
            go(choice["tab"])
        everything["cleared"] = state()

        # ---- 20: the file loaded -------------------------------------------------
        page.set_input_files("#selection-load", str(saved))
        page.wait_for_timeout(700)
        everything["loaded"] = state()
        everything["loaded_final"] = final()

        # ---- 21: included rows that belong to a row that is not chosen -----------
        bent = json.loads(saved.read_text())
        for choice in plan["choices"]:
            bent["choices"]["chosen"][choice["table"]]["key"] = choice["start"]
        (saved.with_name("bent.selection.json")).write_text(json.dumps(bent))
        page.set_input_files("#selection-load", str(saved.with_name("bent.selection.json")))
        page.wait_for_timeout(700)
        everything["bent"] = state()
        everything["bent_final"] = final("tabs_08_final_not_chosen.png")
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
            raise SystemExit(f"test_report_browser_tabs: the zip holds a name outside {TOP}/: {bad[0]}")
        zf.extractall(target)
    return target / TOP


def filled(text, values):
    text = "" if text is None else str(text)
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def as_the_page_writes(number):
    """A number as the page writes it: six significant digits, no trailing
    zero."""
    value = float(f"{number:.6g}")
    return str(int(value)) if value == int(value) else repr(value)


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
    import final_report
    import report_config as rc
    import table_view

    with tempfile.TemporaryDirectory(prefix="report_browser_tabs_") as tmp:
        tmp = Path(tmp)
        report = unzip(tmp) / "report"
        manifest = final_report.read_manifest(report)
        words = set(manifest["words"])
        built = [t for t in manifest["tables"] if t["status"] == "built"]
        by_id = {t["id"]: t for t in built}
        store = {t["id"]: column_store.read_columns(report / "data", t["id"], t["files"], t["rows"])
                 for t in built}
        figures = [f for f in manifest.get("figures") or [] if f["status"] == "built"]

        def is_events(table):
            return (table.get("form") or {}).get("shape") == "events"

        def is_browser(table):
            return (table.get("form") or {}).get("shape") == "browser"

        def by_row(table):
            """The columns a browser holds by row only, read from its pieces
            of rows."""
            pieces = table["pieces"]
            cells = [r for file in pieces["files"]
                     for r in column_store.read_piece(report / "data" / file)[2]]
            return {n: [r[pieces["columns"].index(n)] for r in cells] for n in table["rows_only"]}

        def labels_of(table):
            return dict(manifest["labels"], **((table.get("form") or {}).get("labels") or {}))

        def key_of(table, row):
            return "|".join(store[table["id"]][k][row] for k in table["key"])

        def rows_of(table, filters, sort):
            return list(table_view.evaluate(store[table["id"]], {"filters": filters, "sort": sort}, words))

        def follows(table):
            return (table.get("form") or {}).get("follows")

        @functools.lru_cache(maxsize=None)
        def cells_at(tid, key):
            """The columns of a table that follow the row chosen in another,
            as the report holds them for one row of that table."""
            rule = by_id[tid]["following"]
            same = key == rule["start"]
            files = by_id[tid]["files"] if same else rule["files"][key]
            return column_store.read_columns(
                report / "data", tid, {n: files[n] for n in rule["columns"]}, by_id[tid]["rows"],
                rule["columns"], None if same else {n: key for n in rule["columns"]})

        def forced(table, chosen):
            """The filter a table that follows another always carries."""
            rule = follows(table)
            return {rule["column"]: {"kind": "in", "values": [chosen[rule["table"]]]}} if rule else {}

        def view_rows(table, chosen, filters=None):
            start = table["default_filters"] if filters is None else filters
            return rows_of(table, dict(start, **forced(table, chosen)), table["default_sort"])

        def number(cell):
            value = table_view.to_number(cell)
            return float("nan") if value is None else float(value)

        choice_tables = [t for t in built if t.get("choice")]
        start = {t["id"]: t["choice"]["start"] for t in choice_tables}
        check("(the example has a table on which a row is chosen, tables that follow it, a table whose "
              "columns follow it, a figure, and tables on more than one tab)",
              bool(choice_tables) and any(follows(t) for t in built) and bool(figures)
              and any(t.get("following") for t in built)
              and len({t["tab"] for t in built}) > 1, str([t["id"] for t in built]))
        if FAILURES:
            return stop()

        # ---- what the test clicks on, chosen from the tables themselves ------------
        plan = {"tabs": [], "choices": [], "figures": [], "controls": []}
        for tab in manifest["tabs"]:
            mine = [t for t in built if t["tab"] == tab["id"]]
            if not mine:
                continue
            handed = []
            for table in sorted(mine, key=lambda t: t["order"]):
                entry = {"id": table["id"], "events": is_events(table), "widest": None}
                if is_events(table):
                    show = next(c for c in table["form"]["controls"] if c["kind"] == "show")
                    entry["widest"] = max(range(len(show["buttons"])),
                                          key=lambda i: len(rows_of(table, show["buttons"][i]["filters"], [])))
                handed.append(entry)
            plan["tabs"].append({"id": tab["id"], "tables": handed})
        for table in choice_tables:
            keys = [key_of(table, r) for r in range(table["rows"])]
            shown_first = key_of(table, view_rows(table, start)[0])
            others = [k for k in keys if k not in (start[table["id"]], shown_first)]
            check(f"({table['id']}: three rows to choose from)", len(others) >= 2, str(keys))
            if len(others) < 2:
                return stop()
            plan["choices"].append({
                "table": table["id"], "tab": table["tab"], "start": start[table["id"]],
                "other": others[0], "third": others[1],
                "followers": [t["id"] for t in built if follows(t) and follows(t)["table"] == table["id"]
                              and not is_events(t)],
                "dependents": [{"id": t["id"], "tab": t["tab"], "columns": t["following"]["columns"],
                                "browser": is_browser(t)}
                               for t in built if t.get("following")
                               and t["following"]["table"] == table["id"]],
                "figures": [f["id"] for f in figures if f["tab"] == table["tab"]]})

        track_cells = {}
        axis = {}
        for fig in figures:
            names = set()
            for track in fig["tracks"]:
                if track["status"] != "built":
                    continue
                data = track["data"]
                cells = column_store.read_columns(report / "data", data["id"], data["files"], data["rows"])
                track_cells[(fig["id"], track["id"])] = cells
                names.update(cells[track["roles"]["chrom"]])
                if track["overlay"]:
                    names.update(store[track["overlay"]["table"]][track["overlay"]["chrom"]])
            axis[fig["id"]] = sorted(names, key=functools.cmp_to_key(table_view.natural_compare))
            # the chromosomes looked at one by one: those the lines of a row
            # that can be chosen change on, and one more
            changed = []
            for track in fig["tracks"]:
                over = track.get("overlay") if track["status"] == "built" else None
                if not over:
                    continue
                cells = store[over["table"]]
                for row in range(by_id[over["table"]]["rows"]):
                    style = (((fig.get("styles") or {}).get(over["table"]) or {}).get(over["state"]) or {}) \
                        .get(cells[over["state"]][row])
                    if style and style["style"] != "text" and cells[over["chrom"]][row] not in changed:
                        changed.append(cells[over["chrom"]][row])
            views = [n for n in axis[fig["id"]] if n in changed][:3]
            views += [n for n in axis[fig["id"]] if n not in views][:1]
            plan["figures"].append({"id": fig["id"], "tab": fig["tab"], "views": views,
                                    "points": [0.31, 0.62]})
        for table in built:
            controls = (table.get("form") or {}).get("controls") or []
            # the controls of a browser are held by test_report_browser_variants.py
            if is_events(table) or is_browser(table) or not controls:
                continue
            show = next((c for c in controls if c["kind"] == "show"), None)
            boxes = [c for c in controls if c["kind"] in rc.TYPED_KINDS]
            if not show:
                continue
            start_show = next(i for i, b in enumerate(show["buttons"]) if b["start"])
            entry = {"table": table["id"], "tab": table["tab"], "show_start": start_show,
                     "show": [i for i in range(len(show["buttons"])) if i != start_show],
                     "steps": [{"name": c["name"], "start": c["start"],
                                "other": next(v for v in c["values"] if v != c["start"])}
                               for c in controls if c["kind"] == "steps"],
                     "boxes": [], "both": None}
            for box in boxes:
                # What is typed: a value of the column that is not a quick
                # button, the middle one, so that it leaves rows out; a box
                # takes whole numbers, the other kinds any number. A lowest
                # value leaves rows out only when it lies above the
                # smallest value of the column.
                whole = box["kind"] not in rc.ANY_NUMBER_KINDS
                numbers = sorted({int(number(c)) if whole else number(c)
                                  for c in store[table["id"]][box["column"]]
                                  if table_view.to_number(c) is not None})
                free = [n for n in numbers if n not in box["values"] and n > 0
                        and (box["kind"] == "highest" or n > numbers[0])]
                typed = free[len(free) // 2] if free else numbers[-1] + 1
                if box["kind"] == "highest" and typed >= numbers[-1]:
                    # a highest value leaves rows out only when it lies
                    # below the largest value of the column
                    typed = numbers[-1] / 2
                quick = next(v for v in box["values"] if v != "any")
                entry["boxes"].append({"name": box["name"], "kind": box["kind"],
                                       "typed": table_view._plain(typed),
                                       "quick": table_view._plain(quick)})
                entry["both"] = entry["show"][0]
            plan["controls"].append(entry)

        plan["detail"] = [{"table": t["id"], "tab": t["tab"], "browser": is_browser(t)} for t in built
                          if (t.get("form") or {}).get("detail") and view_rows(t, start)]

        # The views of pages: their pages that are in the report, and the
        # links of one page to another page of the same view.
        page_views = [v for v in manifest.get("page_views") or [] if v["status"] == "built"]
        plan["views"] = []
        for view in page_views:
            files = [p["file"] for p in view["pages"] if p["status"] == "built"]
            links = []
            for file in files:
                for href in re.findall(r'<a\b[^>]*\bhref="([^"#?$]+)"', (report / file).read_text()):
                    target = (report / file).parent / href
                    if target.resolve() in [(report / other).resolve() for other in files if other != file]:
                        links.append({"from": file, "href": href, "to": target.resolve().as_uri()})
            plan["views"].append({"id": view["id"], "tab": view["tab"], "pages": files, "links": links})

        out = tmp / "seen.json"
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"),
                   REPORT_PLAN=json.dumps(plan))
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),
                               str(out)] + ([str(shots)] if shots else []),
                              capture_output=True, text=True, env=env, timeout=1500)
        check("the browser ran through every step", done.returncode == 0 and out.is_file(),
              (done.stdout + done.stderr)[-1200:])
        if not out.is_file():
            return stop()
        seen = json.loads(out.read_text())

        def counted(n):
            return f"Final report ({n} included)"

        # ---- 1-4: every table of every tab -----------------------------------------
        check("1 every built table of the report was reached, on its own tab",
              sorted(seen["tables"]) == sorted(by_id), str(sorted(set(by_id) ^ set(seen["tables"]))))
        for table in built:
            tid = table["id"]
            got = seen["tables"].get(tid)
            if got is None:
                continue
            if not got["row"]:
                check(f"1 {tid}: a table without a row to tick is a table without rows",
                      table["rows"] == 0, f"{table['rows']} rows")
                continue
            shown = view_rows(table, start)
            if got["widened"]:
                if is_events(table):
                    show = next(c for c in table["form"]["controls"] if c["kind"] == "show")
                    widest = next(e["widest"] for tab in plan["tabs"] for e in tab["tables"] if e["id"] == tid)
                    filters = dict(table["default_filters"])
                    for column in table_view.show_columns(show):
                        filters.pop(column, None)
                    filters.update(show["buttons"][widest]["filters"])
                    shown = view_rows(table, start, filters)
                else:
                    shown = view_rows(table, start, {})
            check(f"1 {tid}: only a starting view without a row is widened",
                  not got["widened"] or not view_rows(table, start), str(got["widened"]))
            check(f"1 {tid}: \"Include all shown\" and \"Clear included\" are there",
                  got["buttons"]["include-shown"] == "Include all shown"
                  and got["buttons"]["include-none"] == "Clear included", str(got["buttons"]))
            check(f"1 {tid}: every row drawn has an Include box",
                  got["drawn"] > 0 and got["boxes"] == got["drawn"], f"{got['boxes']} of {got['drawn']}")
            check(f"2 {tid}: the row ticked is a row of the view",
                  got["key"] in {key_of(table, r) for r in shown}, got["key"])
            check(f"2 {tid}: nothing is included before; ticked, the header counts one",
                  got["before"] == counted(0) and got["ticked"] == counted(1)
                  and "1 included" in got["counter_ticked"] and "0 included" in got["counter_before"],
                  f"{got['before']} | {got['ticked']} | {got['counter_ticked']}")
            check(f"2 {tid}: the final report holds that row in the section of the table, and nothing else",
                  got["final_ticked"]["rows"] == [[tid, got["key"]]]
                  and got["final_ticked"]["sections"] == [f"{table['title']} (1)"]
                  and not got["final_ticked"]["none"],
                  f"{got['final_ticked']['rows']} {got['final_ticked']['sections']}")
            check(f"3 {tid}: unticked, the count is back and the final report has lost the row",
                  got["unticked"] == counted(0) and got["final_unticked"]["rows"] == []
                  and got["final_unticked"]["sections"] == [] and got["final_unticked"]["none"],
                  f"{got['unticked']} {got['final_unticked']['rows']}")
            check(f"4 {tid}: \"Include all shown\" includes every row shown; \"Clear included\" none",
                  got["all"] == counted(len(shown)) and f"{len(shown)} included" in got["counter_all"]
                  and got["none"] == counted(0) and "0 included" in got["counter_none"],
                  f"{got['all']} | {got['counter_all']} | {got['none']} for {len(shown)}")
            if len(shown) > MANY:
                check(f"4 {tid}: more than {MANY} rows: the page asked first",
                      any(d[0] == "confirm" and str(len(shown)) in d[1] for d in seen["dialogs"]),
                      str(seen["dialogs"])[:300])

        # ---- the chosen row: what the strip, the followers and the figure must show --
        def strip_wanted(table, key):
            labels, cells = labels_of(table), store[table["id"]]
            row = next(r for r in range(table["rows"]) if key_of(table, r) == key)
            same = key == start[table["id"]]
            form = table["form"]["choice"]
            pictures = table.get("pictures")
            file = pictures["files"].get(cells[pictures["column"]][row]) if pictures else None
            return {"key": key, "head": f"{labels['chosen']}: {key}",
                    "by": " (" + (labels["chosen_start"] if same
                                  else filled(labels["chosen_other"], {"start": start[table["id"]]})) + ")",
                    "cards": [[n, table["labels"].get(n, n), cells[n][row]] for n in form.get("cards") or []],
                    "lines": [[n, cells[n][row], 1] for n in form["lines"]],
                    "rerun": None if same or not labels.get("rerun") else filled(labels["rerun"], {"key": key}),
                    "picture": f"{pictures['folder']}/{quote(file, safe=SAFE)}" if file else None}

        def strip_same(got, want):
            return got is not None and all(got[k] == want[k] for k in want)

        def follower_wanted(table, chosen, included=0, filters=None):
            shown = view_rows(table, chosen, filters)
            scope = len(rows_of(table, forced(table, chosen), []))
            return {"counter": f"showing {len(shown)} of {scope} rows; {included} included",
                    "keys": [key_of(table, r) for r in shown],
                    "follows": ["follows", filled(labels_of(by_id[follows(table)["table"]])["follows"],
                                                  {"key": chosen[follows(table)["table"]]})]}

        def follower_same(got, want):
            # the rows are drawn as the reader scrolls: those drawn are the first of the view
            return (got["counter"] == want["counter"] and got["keys"] == want["keys"][:len(got["keys"])]
                    and (len(got["keys"]) > 0 or not want["keys"])
                    and got["inforce"][:1] == [want["follows"]])

        def overlay_lines(fig, track, chosen, view=None):
            over = track["overlay"]
            if not over:
                return []
            table = by_id[over["table"]]
            cells, rule, out = store[over["table"]], follows(table), []
            for row in range(table["rows"]):
                if rule and cells[rule["column"]][row] != chosen[rule["table"]]:
                    continue
                value, a, b = (number(cells[over[n]][row]) for n in ("value", "start", "end"))
                if math.isnan(value) or math.isnan(a) or math.isnan(b):
                    continue
                if view is None or cells[over["chrom"]][row] == view:
                    out.append({"chrom": cells[over["chrom"]][row], "start": a, "end": b, "value": value,
                                "state": cells[over["state"]][row]})
            return out

        def state_text(fig, track, state):
            over = track["overlay"]
            style = (((fig.get("styles") or {}).get(over["table"]) or {}).get(over["state"]) or {}).get(state)
            return style["shown_as"] if style else state

        def drawn_wanted(fig, track, chosen, view=None):
            cells, roles = track_cells[(fig["id"], track["id"])], track["roles"]
            rows = [r for r in range(track["data"]["rows"]) if view is None or cells[roles["chrom"]][r] == view]
            values = [number(cells[roles["value"]][r]) for r in rows]
            lines = overlay_lines(fig, track, chosen, view)
            reach = [v for v in values if not math.isnan(v)]
            for role in ("low", "high"):
                if roles.get(role):
                    reach += [v for v in (number(cells[roles[role]][r]) for r in rows) if not math.isnan(v)]
            reach += [line["value"] for line in lines]
            rng = track["range"]
            if rng["kind"] == "fixed":
                scale = [rng["low"], rng["high"]]
            elif rng["kind"] == "symmetric":
                most = max(abs(min(reach)), abs(max(reach))) if reach else float("inf")
                most = rng["low"] if math.isinf(most) else min(rng["high"], max(rng["low"], most * 1.05))
                scale = [-most, most]
            else:
                scale = [0, min(rng["high"], max(rng["low"], max(reach) * 1.05)) if reach else rng["low"]]
            owner = next((follows(by_id[t["overlay"]["table"]])["table"] for t in fig["tracks"]
                          if t["status"] == "built" and t.get("overlay")
                          and follows(by_id[t["overlay"]["table"]])), None)
            return {"points": sum(1 for v in values if not math.isnan(v)), "lines": len(lines),
                    "scale": scale, "view": view, "chosen": chosen[owner] if owner else None}

        def drawn_same(got, want):
            return (got is not None and got["points"] == want["points"] and got["lines"] == want["lines"]
                    and got["view"] == want["view"] and got["chosen"] == want["chosen"]
                    and all(abs(a - b) < 1e-9 for a, b in zip(got["scale"], want["scale"])))

        def key_wanted(fig, chosen, view=None):
            states = {}
            for track in fig["tracks"]:
                if track["status"] != "built":
                    continue
                for line in overlay_lines(fig, track, chosen, view):
                    states[line["state"]] = state_text(fig, track, line["state"])
            return [[s, states[s]] for s in sorted(states)]

        def figure_checks(label, fig, got, chosen, view=None):
            for track in fig["tracks"]:
                if track["status"] != "built":
                    continue
                want = drawn_wanted(fig, track, chosen, view)
                check(f"{label}: track {track['id']} draws the values of its source and the lines of the chosen row",
                      drawn_same(got["drawn"].get(track["id"]), want),
                      f"{got['drawn'].get(track['id'])} for {want}")
            check(f"{label}: the key names the measured values, the chosen row and the states in view",
                  [[k[0], k[2]] for k in got["key"] if k[0] is not None] == key_wanted(fig, chosen, view)
                  and len(got["key"]) >= 1 and got["key"][0][2] == manifest["labels"]["figure_measured"],
                  f"{got['key']} for {key_wanted(fig, chosen, view)}")
            check(f"{label}: every track is drawn on its canvas",
                  [t[0] for t in got["tracks"]] == [t["id"] for t in fig["tracks"] if t["status"] == "built"]
                  and all(t[2] > 0 for t in got["tracks"])
                  and [t[1] for t in got["tracks"]] == [t["title"] for t in fig["tracks"] if t["status"] == "built"],
                  str(got["tracks"]))
            active = [b[0] for b in got["pager"] if b[2]]
            check(f"{label}: the button of the view is the one marked", active == ["" if view is None else view],
                  str(active))

        def readout_checks(label, fig, pointed, chosen, view=None):
            away = manifest["labels"]["figure_place"]
            built_tracks = [t for t in fig["tracks"] if t["status"] == "built"]
            owner = next((follows(by_id[t["overlay"]["table"]])["table"] for t in built_tracks
                          if t.get("overlay") and follows(by_id[t["overlay"]["table"]])), None)
            words_of = labels_of(by_id[owner]) if owner else manifest["labels"]
            for one in pointed:
                parts = one["text"].split(" · ")
                place = re.fullmatch(r"(.+):([0-9,]+)", parts[0])
                check(f"{label}: the pointer at {one['at']} reads a place of the axis, and a line marks it on "
                      "every track", bool(place) and place.group(1) in axis[fig["id"]]
                      and (view is None or place.group(1) == view) and one["crosses"] == len(built_tracks)
                      and len(parts) == 1 + len(built_tracks), one["text"][:200])
                check(f"{label}: the pointer away, nothing is read", one["away"] == away, one["away"][:120])
                if not place or len(parts) != 1 + len(built_tracks):
                    continue
                name, at = place.group(1), int(place.group(2).replace(",", ""))
                for track, part in zip(built_tracks, parts[1:]):
                    cells, roles = track_cells[(fig["id"], track["id"])], track["roles"]
                    said = part[len(track["title"]) + 2:].split("; ") if part.startswith(track["title"] + ": ") else None
                    check(f"{label}: at {one['at']} track {track['id']} speaks under its title", said is not None,
                          part[:120])
                    if said is None:
                        continue
                    ends = [number(c) for c, n in zip(cells[roles["end"] or roles["start"]], cells[roles["chrom"]])
                            if n == name]
                    reach = max(ends) if ends else 0.0
                    near = reach / 40 if view is not None else reach / 4
                    measured = {as_the_page_writes(number(cells[roles["value"]][r]))
                                for r in range(track["data"]["rows"])
                                if cells[roles["chrom"]][r] == name
                                and not math.isnan(number(cells[roles["value"]][r]))
                                and number(cells[roles["start"]][r]) - near <= at
                                <= number(cells[roles["end"] or roles["start"]][r]) + near}
                    first = said[0]
                    check(f"{label}: at {one['at']} track {track['id']} reads a value measured near that place, "
                          "or says there is none",
                          first == words_of["figure_nothing"]
                          or (first.startswith(words_of["figure_measured"] + " ")
                              and first[len(words_of["figure_measured"]) + 1:] in measured),
                          f"{first} at {name}:{at}")
                    want = [filled(words_of["figure_predicted"], {"key": chosen[owner] if owner else ""}).strip()
                            + f" {as_the_page_writes(line['value'])} ({state_text(fig, track, line['state'])})"
                            for line in overlay_lines(fig, track, chosen, name)
                            if line["start"] <= at <= line["end"]]
                    check(f"{label}: at {one['at']} track {track['id']} reads what the chosen row says there",
                          said[1:] == want, f"{said[1:]} for {want} at {name}:{at}")

        # ---- 9-11: the figures ------------------------------------------------------
        for fig in figures:
            got = seen["figures"].get(fig["id"])
            check(f"9 {fig['id']}: the figure was drawn", got is not None)
            if got is None:
                continue
            mine = next(f for f in plan["figures"] if f["id"] == fig["id"])
            figure_checks(f"9 {fig['id']}, the whole genome", fig, got["whole"], start)
            check(f"9 {fig['id']}: one button for the whole genome and one for each chromosome, in their order",
                  [[b[0], b[1]] for b in got["whole"]["pager"]]
                  == [["", manifest["labels"]["figure_whole"]]]
                  + [[n, re.sub(r"^chr", "", n)] for n in axis[fig["id"]]], str(got["whole"]["pager"])[:300])
            check(f"9 {fig['id']}: a track that was not run says so",
                  got["whole"]["not_run"] == [t["id"] for t in fig["tracks"] if t["status"] != "built"],
                  str(got["whole"]["not_run"]))
            readout_checks(f"11 {fig['id']}, the whole genome", fig, got["whole_pointed"], start)
            for name in mine["views"]:
                figure_checks(f"10 {fig['id']}, {name}", fig, got["views"][name], start, name)
                readout_checks(f"11 {fig['id']}, {name}", fig, got["views"][name]["pointed"], start, name)
            check(f"10 {fig['id']}: the chromosomes looked at differ in what is drawn over them",
                  len({json.dumps(key_wanted(fig, start, n)) for n in mine["views"]}) > 1, str(mine["views"]))
            figure_checks(f"10 {fig['id']}, the whole genome again", fig, got["whole_again"], start)

        # ---- 5-8, 12: the row a reader chooses ---------------------------------------
        def following_checks(label, table, got, key):
            """A table whose columns follow the chosen row: the columns the
            page holds, the cells it draws and the value in force are those
            of the row `key`."""
            rule = table["following"]
            want = cells_at(table["id"], key)
            loaded = [n for n in rule["columns"] if got["held"][n] is not None]
            check(f"{label}: the columns of {table['id']} that follow the chosen row read as the report "
                  f"holds them for that row",
                  bool(loaded) and all(got["held"][n] == want[n] for n in loaded),
                  str([n for n in loaded if got["held"][n] != want[n]]) + f" of {len(loaded)} loaded")
            row_of = {key_of(table, r): r for r in range(table["rows"])}
            shown = [n for n in got["drawn"]["columns"] if n in rule["columns"]]
            wrong = [(k, n, cells[n], want[n][row_of[k]]) for k, cells in got["drawn"]["rows"]
                     for n in shown if cells[n] != want[n][row_of[k]]]
            check(f"{label}: and so do the cells of {table['id']} that are drawn",
                  bool(shown) and bool(got["drawn"]["rows"]) and not wrong,
                  f"{len(shown)} column(s), {len(got['drawn']['rows'])} row(s): {wrong[:3]}")
            line = filled(labels_of(by_id[rule["table"]])["follows_columns"], {"key": key})
            check(f"{label}: {table['id']} says, as a value in force, which row its columns are of",
                  ["follows-columns", line] in got["grid"]["inforce"],
                  f"{got['grid']['inforce']} for {line}")

        def final_following(label, table, got, key, row_key):
            """The row of such a table in the final report of the page: its
            cells are those of the row `key`, and the section says so."""
            rule = table["following"]
            want = cells_at(table["id"], key)
            row = next(r for r in range(table["rows"]) if key_of(table, r) == row_key)
            mine = [c for c in got["cells"] if c[0] == table["id"] and c[1] == row_key]
            followed = [n for n in table["final_columns"] if n in rule["columns"]]
            if is_browser(table):
                # A browser prints the row in the cells of its form: what
                # the command line prints for the cells as they read for
                # the chosen row. The place of the row and its tier are
                # the reader's (tests/test_report_browser_variants.py).
                cells = [want[name][row] if name in rule["columns"] else store[table["id"]][name][row]
                         for name in table["final_columns"]]
                printed = final_report.printed_form(
                    table, {"columns": [{"name": n} for n in table["final_columns"]],
                            "rows": [{"key": row_key, "cells": cells}]}, words)["rows"][0]["cells"]
                form = [c for c in table["form"]["cells"]["row"]]
                ok = len(mine) == 1 and len(mine[0][3]) == len(printed) and all(
                    cell["kind"] in ("index", "tier")
                    or "".join(text.split()) == "".join("".join(p["text"] for p in one["parts"]).split())
                    for cell, text, one in zip(form, mine[0][3], printed))
            else:
                ok = len(mine) == 1 and mine[0][2] == table["final_columns"] and all(
                    cell == (want[name][row] if name in rule["columns"] else store[table["id"]][name][row])
                    for name, cell in zip(mine[0][2], mine[0][3]))
            check(f"{label}: the final report prints the row of {table['id']} with its columns as they read "
                  f"for the chosen row",
                  bool(followed) and ok, f"{mine[:1]} for {[want[n][row] for n in followed]}")
            line = filled(labels_of(by_id[rule["table"]])["follows_columns"], {"key": key})
            views = [text for tid, text in got["views"] if tid == table["id"]]
            check(f"{label}: and says which row they are of",
                  len(views) == 1 and views[0].endswith(" · " + line), f"{views} for {line}")

        def snapshot_checks(label, mine, got, chosen, included=None, picture=True):
            table = by_id[mine["table"]]
            for dep in mine["dependents"]:
                following_checks(label, by_id[dep["id"]], got["dependents"][dep["id"]], chosen[table["id"]])
            want = strip_wanted(table, chosen[table["id"]])
            check(f"{label}: the strip names the row, who chose it, its cards and its lines, each line "
                  "with a Copy button; and how a rerun follows a row chosen here",
                  strip_same(got["strip"], want), f"{got['strip']} for {want}")
            check(f"{label}: the row is the one marked in the table", got["radio"] == [chosen[table["id"]]],
                  str(got["radio"]))
            if picture and want["picture"]:
                check(f"{label}: the picture of the row is drawn", (got["picture_width"] or 0) > 0,
                      str(got["picture_width"]))
            for fid in mine["followers"]:
                wanted = follower_wanted(by_id[fid], chosen, (included or {}).get(fid, 0))
                check(f"{label}: {fid} holds the rows of that row only, and says so",
                      follower_same(got["followers"][fid], wanted),
                      f"{got['followers'][fid]['counter']} {got['followers'][fid]['inforce'][:1]} "
                      f"{str(got['followers'][fid]['keys'])[:120]} for {wanted['counter']} {wanted['follows']} "
                      f"{str(wanted['keys'])[:120]}")
            for fid in mine["figures"]:
                fig = next(f for f in figures if f["id"] == fid)
                figure_checks(f"{label}, figure {fid}", fig, got["figures"][fid], chosen)

        for mine in plan["choices"]:
            cid = mine["table"]
            got = seen["choice"][cid]
            other = dict(start, **{cid: mine["other"]})
            third = dict(start, **{cid: mine["third"]})
            snapshot_checks(f"5 {cid}, as the page opens", mine, got["start"], start)
            snapshot_checks(f"7 {cid}, another row chosen", mine, got["other"], other)
            check(f"7 {cid}: the rows that follow changed with the choice",
                  all(got["start"]["followers"][f]["keys"] != got["other"]["followers"][f]["keys"]
                      for f in mine["followers"]), str(mine["followers"]))
            for fid in mine["figures"]:
                fig = next(f for f in figures if f["id"] == fid)
                check(f"12 {cid}, figure {fid}: the measured values stay, the lines are those of the row chosen",
                      all(got["start"]["figures"][fid]["drawn"][t]["points"]
                          == got["other"]["figures"][fid]["drawn"][t]["points"]
                          for t in got["start"]["figures"][fid]["drawn"])
                      and any(overlay_lines(fig, t, start) != overlay_lines(fig, t, other)
                              for t in fig["tracks"] if t["status"] == "built"), fid)
            if mine["followers"]:
                held = mine["followers"][0]
                check(f"8 {cid}: a row of {held} is included", got["held_header"] == counted(1)
                      and got["held_key"] in follower_wanted(by_id[held], other)["keys"],
                      f"{got['held_header']} {got['held_key']}")
                asked = filled(labels_of(by_id[cid])["change_drops"], {"n": 1, "key": mine["other"]})
                check(f"8 {cid}: another row chosen, the page asks first, in the words of the asset table",
                      [d[:2] for d in got["refused_dialogs"]] == [["confirm", asked]]
                      and [d[:2] for d in got["accepted_dialogs"]] == [["confirm", asked]],
                      f"{got['refused_dialogs']} {got['accepted_dialogs']} for {asked}")
                snapshot_checks(f"8 {cid}, the answer no", mine, got["refused"], other, {held: 1}, picture=False)
                check(f"8 {cid}: the answer no keeps the row included",
                      got["refused"]["header"] == counted(1) and got["refused_held"] is True,
                      f"{got['refused']['header']} {got['refused_held']}")
                snapshot_checks(f"8 {cid}, the answer yes", mine, got["accepted"], third, picture=False)
                check(f"8 {cid}: the answer yes takes the row out of the selection",
                      got["accepted"]["header"] == counted(0), got["accepted"]["header"])
            snapshot_checks(f"7 {cid}, back on the row the report starts on", mine, got["back"], start,
                            picture=False)

        # ---- 23: the columns of a table that follow the chosen row ---------------------
        for mine in plan["choices"]:
            cid = mine["table"]
            for dep in mine["dependents"]:
                table = by_id[dep["id"]]
                tid, rule = table["id"], table["following"]
                got = seen["following"].get(tid) or {}
                check(f"23 {tid}: its columns follow the row chosen in {cid}; the report holds them for "
                      f"every row that can be chosen",
                      rule["table"] == cid and rule["start"] == mine["start"]
                      and sorted(rule["files"]) == sorted(key_of(by_id[cid], r) for r in range(by_id[cid]["rows"]))
                      and all(sorted(rule["files"][k]) == sorted(rule["columns"]) for k in rule["files"]),
                      f"{rule['start']} {sorted(rule['files'])}")
                check(f"23 {tid}: (two rows of {cid} give it different columns)",
                      any(cells_at(tid, mine["start"])[n] != cells_at(tid, mine["other"])[n]
                          for n in rule["columns"]))
                check(f"23 {tid}: (a row of it to include, some of the columns in the final report)",
                      bool(got.get("row")) and any(n in rule["columns"] for n in table["final_columns"]),
                      str(got.get("row")))
                if not got.get("row"):
                    continue
                following_checks(f"23 {cid}, another row chosen", table, got["other"], mine["other"])
                following_checks(f"23 {cid}, the row the report starts on chosen again", table, got["back"],
                                 mine["start"])
                check(f"23 {tid}: its included row stays included when another row is chosen, and nothing "
                      f"is asked",
                      got["dialogs"] == [] and got["header"] == counted(1) and got["header_other"] == counted(1)
                      and got["held_other"] is True and "1 included" in got["other"]["grid"]["counter"]
                      and "1 included" in got["back"]["grid"]["counter"] and got["header_end"] == counted(0),
                      f"{got['dialogs']} {got['header']} {got['header_other']} {got['held_other']} "
                      f"{got['other']['grid']['counter']} {got['header_end']}")
                final_following(f"23 {tid}, as the page opens", table, got["final_start"], mine["start"], got["key"])
                final_following(f"23 {tid}, another row chosen", table, got["final_other"], mine["other"],
                                got["key"])
                final_following(f"23 {tid}, the row the report starts on chosen again", table, got["final_back"],
                                mine["start"], got["key"])

        # ---- 13, 14: a plain table with a row of controls ------------------------------
        check("(the example has a plain table with a row of controls)", bool(plan["controls"]))
        for mine in plan["controls"]:
            table = by_id[mine["table"]]
            tid, got = table["id"], seen["controls"][table["id"]]
            form = table["form"]
            labels = labels_of(table)
            show = next(c for c in form["controls"] if c["kind"] == "show")
            boxes = [c for c in form["controls"] if c["kind"] in rc.TYPED_KINDS]
            stepped = [c for c in form["controls"] if c["kind"] == "steps"]

            def wanted(index, name=None, value=None):
                """What the table shows with the Show button `index` and the
                control `name` holding `value` (for a box a text, as typed;
                for a row of steps one of its values); every other box
                empty, every other row of steps on the value it starts on."""
                filters = dict(table["default_filters"])
                for column in table_view.show_columns(show):
                    filters.pop(column, None)
                filters.update(show["buttons"][index]["filters"])
                for box in boxes + stepped:
                    if box["name"] == name:
                        filters[box["column"]] = table_view.bound(box, float(value))
                shown = view_rows(table, start, filters)
                scope = len(rows_of(table, forced(table, start), []))
                inforce = []
                if follows(table):
                    inforce.append(follower_wanted(table, start)["follows"])
                if table.get("following"):
                    of = table["following"]["table"]
                    inforce.append(["follows-columns", filled(labels_of(by_id[of])["follows_columns"],
                                                              {"key": start[of]})])
                # the values in force stand in the order of the controls
                for c in form["controls"]:
                    if c["kind"] == "show":
                        inforce.append([c["name"], f"{labels['show']}: {c['buttons'][index]['label']}"])
                    elif c["kind"] == "steps":
                        inforce.append([c["name"], f"{c['label']} "
                                        f"{value if c['name'] == name else c['start']}"])
                    else:
                        inforce.append([c["name"], f"{c['label']} "
                                        + (value if c["name"] == name else labels["any"])])
                # the sort the table starts on is a value in force as well
                for s in table["default_sort"]:
                    inforce.append(["sort", f"{labels['sorted']} "
                                    f"{table['labels'].get(s['column'], s['column'])} "
                                    + ("\u25bc" if s["dir"] == "desc" else "\u25b2")])
                return {"counter": f"showing {len(shown)} of {scope} rows; 0 included",
                        "keys": [key_of(table, r) for r in shown], "inforce": inforce, "show": index,
                        "steps": {c["name"]: str(value if c["name"] == name else c["start"])
                                  for c in stepped},
                        "typed": {box["name"]: value if box["name"] == name else "" for box in boxes}}

            def same(one, want):
                return (one["counter"] == want["counter"] and one["keys"] == want["keys"][:len(one["keys"])]
                        and (len(one["keys"]) > 0 or not want["keys"]) and one["inforce"] == want["inforce"]
                        and one["show"] == want["show"] and one["typed"] == want["typed"]
                        and one["steps"] == want["steps"] and one["chips"] == [])

            def said(one, want):
                return (f"{one['counter']} {one['inforce']} show {one['show']} {one['steps']} {one['typed']} "
                        f"{str(one['keys'])[:100]} -- wanted {want['counter']} {want['inforce']} "
                        f"show {want['show']} {want['steps']} {want['typed']} {str(want['keys'])[:100]}")

            begin = wanted(mine["show_start"])
            check(f"13 {tid}: the starting view, its values in force and its controls",
                  same(got["start"], begin) and got["start"]["reset_disabled"] is True, said(got["start"], begin))
            for index in mine["show"]:
                want = wanted(index)
                check(f"13 {tid}: Show \"{show['buttons'][index]['label']}\": the rows the table says",
                      same(got["show"][str(index)], want), said(got["show"][str(index)], want))
            check(f"13 {tid}: the Show buttons differ in the rows they show",
                  len({wanted(i)["counter"] for i in range(len(show["buttons"]))}) > 1, tid)
            for step in mine["steps"]:
                want = wanted(mine["show_start"], step["name"], str(step["other"]))
                one = got["steps"][step["name"]]
                check(f"13 {tid}: the steps {step['name']} at {step['other']}: the rows the table says, "
                      "and the buttons and the values in force show it", same(one, want)
                      and one["reset_disabled"] is False, said(one, want))
                check(f"13 {tid}: the step {step['other']} of {step['name']} leaves rows out",
                      want["counter"] != begin["counter"], tid)
            for at, box in enumerate(mine["boxes"]):
                name = box["name"]
                steps = [("typed", got["typed"][name], box["typed"], mine["show_start"]),
                         ("quick", got["quick"][name], box["quick"], mine["show_start"])]
                if at + 1 == len(mine["boxes"]):
                    steps.append(("both", got["both"], box["quick"], mine["both"]))
                for step, one, value, index in steps:
                    want = wanted(index, name, value)
                    check(f"13 {tid}: the box {name}, a {box['kind']} ({step}, {value}): the rows the "
                          "table says, and the box and the values in force show it", same(one, want)
                          and one["reset_disabled"] is False, said(one, want))
                check(f"13 {tid}: the number typed into {name} leaves rows out",
                      wanted(mine["show_start"], name, box["typed"])["counter"] != begin["counter"], tid)
            check(f"14 {tid}: Reset: the starting view again, nothing to reset",
                  same(got["reset"], begin) and got["reset"]["reset_disabled"] is True, said(got["reset"], begin))

        # ---- 24: a row opened ----------------------------------------------------------
        check("(the example has a plain table whose opened row lists its columns in groups)",
              bool(plan["detail"]))
        for mine in plan["detail"]:
            table = by_id[mine["table"]]
            tid, got = table["id"], seen["detail"][table["id"]]
            groups = table["form"]["detail"]

            def under(name):
                """The heading a column stands under: the first group one
                of whose names it fits, else the last heading."""
                for group in groups:
                    if any(fnmatch.fnmatchcase(name, p) for p in group["patterns"]):
                        return group["heading"]
                return labels_of(table)["detail_other"]

            order = [g["heading"] for g in groups] + [labels_of(table)["detail_other"]]
            row = next(r for r in range(table["rows"]) if key_of(table, r) == got["key"])
            for step in ("first", "all"):
                one = got[step] or {"head": "", "groups": [], "cells": {}}
                names = [n for _heading, listed in one["groups"] for n in listed]
                headings = [heading for heading, _listed in one["groups"]]
                check(f"24 {tid} ({step}): the headings of the form in their order, none without a column",
                      headings == [h for h in order if h in headings] and len(set(headings)) == len(headings)
                      and all(listed for _heading, listed in one["groups"]), str(headings))
                check(f"24 {tid} ({step}): every column listed once, under the heading the form gives, "
                      "in the order of the table",
                      len(set(names)) == len(names) and all(
                          listed == [n for n in table["columns"] if n in set(names) and under(n) == heading]
                          for heading, listed in one["groups"]),
                      str([h for h, listed in one["groups"]
                           if listed != [n for n in table["columns"] if n in set(names) and under(n) == h]]))
                check(f"24 {tid} ({step}): the cells are the cells of the row",
                      bool(names) and all(one["cells"][n] == store[tid][n][row] for n in names),
                      str([n for n in names if one["cells"][n] != store[tid][n][row]][:5]))
                if is_browser(table):
                    check(f"24 {tid} ({step}): the head names the row by the title of its card",
                          one["head"] == store[tid][table["form"]["browser"]["card"]["title"]][row], one["head"])
                else:
                    check(f"24 {tid} ({step}): the head counts the columns listed",
                          f"{len(names)} of {len(table['columns'])} columns" in one["head"], one["head"])
            every = [n for _heading, listed in (got["all"] or {"groups": []})["groups"] for n in listed]
            if is_browser(table):
                listed = table["form"]["browser"]["transcripts"]
                check(f"24 {tid}: every column of the table is listed but the one of every transcript",
                      sorted(every) == sorted(n for n in table["columns"] if n != listed),
                      f"{len(every)} of {len(table['columns'])}")
                cell = by_row(table)[listed][row]
                want = [] if cell in words else [
                    entry.split("|")[:5] + [", ".join(entry.split("|")[5].split("+"))]
                    for entry in cell.split(";")]
                check(f"24 {tid}: that column is shown as a table, one line per transcript, its fields in "
                      f"their cells", bool(want) and got.get("transcripts") == want,
                      f"{got.get('transcripts')} for {want}")
            else:
                check(f"24 {tid}: with the other columns loaded, every column of the table is listed",
                      sorted(every) == sorted(table["columns"]), f"{len(every)} of {len(table['columns'])}")
            check(f"24 {tid}: more than one heading holds columns, and a click on the row closes it",
                  len((got["all"] or {"groups": []})["groups"]) > 1 and got["closed"] is True, str(got["closed"]))

        # ---- 15-21: the selection and the final report ----------------------------------
        everything = seen["all"]
        ticked = everything["ticked"]
        chosen = dict(start, **{c["table"]: c["other"] for c in plan["choices"]})
        with_row = [t for t in built if seen["tables"][t["id"]]["row"]]
        total = sum(len(v) for v in ticked.values())
        check("15 one row of every table of every tab is ticked, and the chosen row by the box of its strip",
              sorted(ticked) == sorted(t["id"] for t in with_row)
              and all(len(ticked[c["table"]]) == 2 for c in plan["choices"])
              and all(set(ticked[t["id"]]) <= {key_of(t, r) for r in range(t["rows"])} for t in with_row),
              str({k: len(v) for k, v in ticked.items()}))
        check("15 the header counts them", everything["header"] == counted(total), everything["header"])
        saved = out.with_name("saved.selection.json")
        try:
            selection, problem = final_report.read_selection(saved, manifest["case"]), ""
        except (SystemExit, ValueError, OSError) as exc:
            selection, problem = {}, str(exc)
        check("15 the saved file is a selection of this report that the command line reads",
              bool(selection) and selection.get("format") == final_report.FORMAT, problem)
        if not selection:
            return stop()
        check("15 it holds every ticked row of every tab, table by table",
              final_report.included(selection) == total
              and all(sorted(e["key"] for e in selection["tables"].get(tid, [])) == sorted(keys)
                      for tid, keys in ticked.items())
              and sorted(selection["tables"]) == sorted(ticked),
              str({k: [e["key"] for e in v] for k, v in selection["tables"].items()})[:400])
        held = (selection.get("choices") or {}).get("chosen") or {}
        for mine in plan["choices"]:
            table = by_id[mine["table"]]
            cells = store[table["id"]]
            row = next(r for r in range(table["rows"]) if key_of(table, r) == mine["other"])
            want = {"key": mine["other"], "start": mine["start"],
                    "lines": {n: cells[n][row] for n in table["form"]["choice"]["lines"]}}
            check(f"15 {table['id']}: and the row that was chosen, the row the report started on, and its lines",
                  held.get(table["id"]) == want, f"{held.get(table['id'])} for {want}")

        model = final_report.final_model(manifest, report, selection)

        def final_checks(label, got, model):
            check(f"{label}: one section per table, with the number of its rows",
                  got["sections"] == [f"{s['title']} ({len(s['rows'])})" for s in model["sections"]],
                  f"{got['sections']}")
            check(f"{label}: and its rows, in the order of the table",
                  got["rows"] == [[s["table"], r["key"]] for s in model["sections"] for r in s["rows"]],
                  str(got["rows"])[:300])
            lines = []
            for one in model["choices"]:
                labels = labels_of(by_id[one["table"]])
                same = one["key"] == one["start"]
                lines.append([one["table"], f"{labels['chosen']}: {one['key']} ("
                              + (labels["chosen_start"] if same
                                 else filled(labels["chosen_other"], {"start": one["start"]})) + ")"
                              + ("" if same or not labels.get("rerun")
                                 else ". " + filled(labels["rerun"], {"key": one["key"]}))])
            check(f"{label}: the chosen row is a value in force of the report, with how a rerun follows it",
                  got["choices"] == lines, f"{got['choices']} for {lines}")
            # the picture of the chosen row stands with its lines, once
            chosen_of = {one["table"]: one["key"] for one in model["choices"]}
            check(f"{label}: the chosen row with its cards, its lines and its picture",
                  got["chosen"] == [[one["table"], [[c["name"], c["text"]] for c in one["cards"]],
                                     [[c["name"], c["text"]] for c in one["lines"]],
                                     "/".join(quote(p, safe=SAFE) for p in one["picture"].split("/"))]
                                    for one in model["choices"]], str(got["chosen"])[:400])
            check(f"{label}: the values in force of every filter, whether or not a row is included",
                  got["filters"] == [[f["table"], " · ".join(f["view"]) + f" ({f['included']} included, "
                                      f"{f['excluded']} excluded)"] for f in model["filters"]]
                  and len(got["filters"]) >= 5, f"{got['filters']} for {model['filters']}"[:700])
            check(f"{label}: the sample and the versions, as the report holds them",
                  got["always"] == [[i["id"], i["text"] + (f" ({i['under']})" if i["under"] else "")]
                                    for part in ("sample", "versions") for i in manifest["final"][part]],
                  str(got["always"])[:400])
            check(f"{label}: no section is wider than a printed A4 page",
                  got["widest"] and max(w for _t, w in got["widest"]) <= A4 + 0.5, str(got["widest"])[:500])
            pictures = [[s["table"], r["key"], "/".join(quote(p, safe=SAFE) for p in r["picture"].split("/"))]
                        for s in model["sections"] for r in s["rows"] if r.get("picture")
                        and r["key"] != chosen_of.get(s["table"])]
            check(f"{label}: the picture of every included row that has one, drawn, under its own words",
                  [p[:3] for p in got["pictures"]] == pictures and all(p[3] > 0 for p in got["pictures"])
                  and all(p[4] == f"{labels_of(by_id[p[0]])['picture']} ({p[1]})" for p in got["pictures"]),
                  f"{got['pictures']} for {pictures}")
            wanted = [filled(labels_of(by_id[n["of"]])["not_chosen"], n) for n in model["not_chosen"]]
            check(f"{label}: the included rows that belong to a row that is not chosen are said, row by row",
                  got["not_chosen"] == wanted, f"{got['not_chosen']} for {wanted}")
            return pictures

        pictures = final_checks("16 the final report in the page", everything["final"], model)
        following = [(mine, by_id[dep["id"]]) for mine in plan["choices"] for dep in mine["dependents"]
                     if dep["id"] in ticked]
        for mine, table in following:
            tid, rule = table["id"], table["following"]
            final_following("23 the final report in the page, another row chosen", table, everything["final"],
                            mine["other"], ticked[tid][0])
            section = next((s for s in model["sections"] if s["table"] == tid), None)
            row = next(r for r in range(table["rows"]) if key_of(table, r) == ticked[tid][0])
            want = [cells_at(tid, mine["other"])[n][row] if n in rule["columns"] else store[tid][n][row]
                    for n in table["final_columns"]]
            check(f"23 {tid}: read from the saved file, its columns are those of the chosen row, and no "
                  f"cell is said to have changed",
                  section is not None and section.get("columns_of") == {"table": mine["table"],
                                                                        "key": mine["other"]}
                  and [r["cells"] for r in section["rows"]] == [want]
                  and not [c for c in model["changed"] if c["table"] == tid],
                  f"{section and section.get('columns_of')} {[c for c in model['changed'] if c['table'] == tid][:2]}")
        check("16 a row with a picture is among the included rows, and every table has its section",
              bool(pictures) and [s["table"] for s in model["sections"]]
              == [t["id"] for t in built if t["id"] in ticked], str(len(model["sections"])))

        # ---- 17: the command line ----------------------------------------------------
        done = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"),
                               "--report", str(report), "--selection", str(saved),
                               "--out", str(tmp / "final.html"), "--strict"], capture_output=True, text=True)
        fresh = seen["untouched"]
        check("0 nothing is in the final report before the reader includes it",
              fresh["none"] and fresh["sections"] == [] and fresh["rows"] == [] and fresh["pictures"] == []
              and len(fresh["chosen"]) == len(plan["choices"]) and fresh["always"], str(fresh)[:300])
        check("17 the command line makes the final report from the saved file, every row found",
              done.returncode == 0 and (tmp / "final.html").is_file(), (done.stdout + done.stderr)[-300:])
        if (tmp / "final.html").is_file():
            page = (tmp / "final.html").read_text()
            plain = [[t, html.unescape(re.sub(r"<[^>]+>", "", p)).strip()] for t, p in
                     re.findall(r'<p class="view" data-choice="([^"]+)">(.*?)</p>', page, flags=re.S)]
            check("17 it prints the same line of the chosen row", plain == everything["final"]["choices"],
                  f"{plain} for {everything['final']['choices']}")
            for mine, table in following:
                line = filled(labels_of(by_id[mine["table"]])["follows_columns"], {"key": mine["other"]})
                views = [html.unescape(re.sub(r"<[^>]+>", "", p)).strip() for t, p in
                         re.findall(r'<p class="view" data-table="([^"]+)">(.*?)</p>', page, flags=re.S)
                         if t == table["id"]]
                check(f"23 {table['id']}: the command line says which row its columns are of",
                      len(views) == 1 and views[0].endswith(" · " + line), f"{views} for {line}")
            check("17 the same sections with the same rows",
                  all(f"{s['title']} ({len(s['rows'])})" in html.unescape(page) for s in model["sections"])
                  and len(re.findall(r'<tr data-key="', page)) == total, str(len(re.findall(r'<tr data-key="', page))))
            check("17 and the values in force of every filter, the sample and the versions",
                  [[t, html.unescape(re.sub(r"<[^>]+>", "", d)).strip()] for t, d in
                   re.findall(r'<dd data-filters-of="([^"]+)">(.*?)</dd>', page, flags=re.S)] == everything["final"]["filters"]
                  and [[t, html.unescape(re.sub(r"<[^>]+>", "", d)).strip()] for t, d in
                       re.findall(r'<dd data-item="([^"]+)">(.*?)</dd>', page, flags=re.S)] == everything["final"]["always"])
            inside = re.findall(r'<figure class="picture" data-table="([^"]+)" data-key="([^"]+)">\s*'
                                r'<img src="(data:image/[a-z+]+;base64,)', page)
            check("17 and carries the pictures inside the file",
                  [[t, html.unescape(k)] for t, k, _ in inside] == [p[:2] for p in pictures], str(inside)[:300])

        # ---- 18-21 ---------------------------------------------------------------------
        def state_checks(label, got, chosen, count, included):
            check(f"{label}: the header counts {count}", got["header"] == counted(count), got["header"])
            for mine in plan["choices"]:
                snapshot_checks(f"{label}, {mine['table']}", mine, got["choices"][mine["table"]], chosen,
                                included, picture=False)
                check(f"{label}, {mine['table']}: the box of the strip says whether the chosen row is included",
                      got["choices"][mine["table"]]["strip"]["include"] is (count > 0),
                      str(got["choices"][mine["table"]]["strip"]["include"]))

        one_each = {f: 1 for c in plan["choices"] for f in c["followers"]}
        state_checks("18 opened again, the choice and the selection are kept", everything["reloaded"],
                     chosen, total, one_each)
        state_checks("19 the storage cleared and opened again, the row the report starts on",
                     everything["cleared"], start, 0, {})
        state_checks("20 the file loaded, the choice and the rows are back", everything["loaded"],
                     chosen, total, one_each)
        final_checks("20 the final report after loading", everything["loaded_final"], model)
        for mine, table in following:
            final_following("23 the final report after loading", table, everything["loaded_final"],
                            mine["other"], ticked[table["id"]][0])

        bent = json.loads(saved.with_name("bent.selection.json").read_text())
        bent_model = final_report.final_model(manifest, report,
                                              final_report.read_selection(saved.with_name("bent.selection.json"),
                                                                          manifest["case"]))
        check("21 (the file names the row the report starts on as chosen, with rows of another row)",
              len(bent_model["not_chosen"]) == sum(len(ticked[f]) for c in plan["choices"] for f in c["followers"])
              and len(bent_model["not_chosen"]) > 0 and bool(bent), str(bent_model["not_chosen"])[:200])
        final_checks("21 a file whose included rows belong to a row that is not chosen", everything["bent_final"],
                     bent_model)
        check("21 those rows are in no section of the report",
              not any(r[0] in {f for c in plan["choices"] for f in c["followers"]}
                      for r in everything["bent_final"]["rows"]), str(everything["bent_final"]["rows"])[:200])

        # ---- 25: the pages of tools a tab shows whole ----------------------------------
        first_tab = (next((t for t in manifest["tabs"] if t.get("first")), None) or manifest["tabs"][0])["id"]
        check("25 every view of pages of the report was reached",
              sorted(seen["views"]) == sorted(v["id"] for v in page_views), str(sorted(seen["views"])))
        for view, handed in zip(page_views, plan["views"]):
            vid = view["id"]
            got = seen["views"].get(vid)
            if got is None:
                continue
            address = lambda file: (report / file).resolve().as_uri()
            title = lambda file: html.unescape(
                (re.search(r"<title>(.*?)</title>", (report / file).read_text(), re.S) or [None, ""])[1]).strip()
            shown = [p for p in view["pages"] if p["status"] == "built"]
            check(f"25 {vid}: before its tab is opened the frame holds no page",
                  got["before"] is None or view["tab"] == first_tab, str(got["before"]))
            check(f"25 {vid}: its tab opened, the frame holds the first page of the view, from the "
                  f"report's own folder",
                  got["start"]["url"] == address(shown[0]["file"])
                  and got["start"]["title"] == title(shown[0]["file"])
                  and got["start"]["marked"] == [shown[0]["file"]]
                  and got["start"]["open"] == shown[0]["file"], str(got["start"]))
            check(f"25 {vid}: one button per page that is in the report, with its words, in the order "
                  f"of the asset table",
                  got["buttons"] == [[p["file"], p["label"]] for p in shown], str(got["buttons"]))
            for page_ in shown:
                state_ = got["pages"].get(page_["file"]) or {}
                check(f"25 {vid}: the button of {page_['id']} puts that page into the frame, is the one "
                      f"marked, and the link beside the buttons opens the same page",
                      state_.get("url") == address(page_["file"])
                      and state_.get("title") == title(page_["file"])
                      and state_.get("marked") == [page_["file"]] and state_.get("open") == page_["file"],
                      str(state_))
            check(f"25 {vid}: a link of one page to another page of the view is followed inside the frame",
                  got["followed"] == [link["to"] for link in handed["links"]],
                  f"{got['followed']} for {handed['links']}")
        check("(the example has a view of pages with two pages that link each other)",
              any(len(h["links"]) >= 2 for h in plan["views"]), str(plan["views"]))

        # ---- 22 --------------------------------------------------------------------------
        check("22 nothing is asked of any host: every request is to a file of the report",
              seen["outside"] == [], str(seen["outside"])[:300])
        check("22 no error and no warning of the page", seen["errors"] == [], str(seen["errors"])[:600])

    if FAILURES:
        return stop()
    print(f"{PASSES} passed, 0 failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
