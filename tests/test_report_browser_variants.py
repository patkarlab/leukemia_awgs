#!/usr/bin/env python3
"""
test_report_browser_variants.py

Opens the constructed example of a case report in a browser without a screen
and uses the tables that are shown as a browser (the two variant tabs) as a
reader does: it ticks, types, chooses a sort, opens a row, includes a row,
excludes one with a reason and writes a tier. What the page then shows is
held to the tables of the report, read here from its data files, and to the
same rules in Python (bin/report_builder/table_view.py, final_report.py).

Then it builds the same report with a made-up table of 290,000 rows in the
place of the table of every variant, and measures what a reader waits for.

The report is the one of tests/constructed_case/constructed_case.zip: a made
up report that no patient ever was (tools/make_report_example.py). No report
of a patient is ever opened by this test.

Each table that is shown as a browser
-------------------------------------
  1. its tab is opened                      the rows of the starting state are
                                            shown, the list reaches the lower
                                            edge of the window, and the line of
                                            the counter says how many rows the
                                            state leaves out and shows them at a
                                            click;
                                            in the order of its starting
                                            sort; none included, none
                                            excluded; Reset has nothing to do
  2. the panel                              every control of the form; a list
                                            of ticks holds each value of its
                                            column with the number of rows
                                            that carry it, the commonest first
  3. a value unticked; "none"; "all"        the rows the table says, and the
                                            values in force say it; with none
                                            ticked, no row and the words of
                                            the form
  4. a text typed; a number typed into      the same
     each box; its quick button
  5. a tick and a number together; Reset    all must hold; the starting view
  6. each heading, clicked twice            the rows in that order and in the
                                            other, said by the heading
  7. the lines                              the gene, the change without the name
                                            of its sequence and with its
                                            consequence, the marks of the line,
                                            the measures, the tablets of the
                                            services
  8. every row opened                       the marks that stand on it with
                                            what each means; the links out of
                                            the report, built from the
                                            address of the asset table, the link
                                            to the page of the row or the words
                                            that there is none, the place and
                                            the line of CAVA; a link
                                            that reads a service only where
                                            the service gave the value; the
                                            buttons that copy a cell, off
                                            where the cell states nothing;
                                            the blocks of the services
The three states of a row
-------------------------
  9. a row included                         counted in the header and in the
                                            table; its tier is what the
                                            service of the form answered, or
                                            empty; the final report holds it
 10. a tier written                         the final report shows it at once
 11. the row unticked, ticked again         the final report loses it and
                                            gains it; the tier is kept
 12. a row excluded, a reason written       counted beside the included rows;
                                            the final report lists it under
                                            the heading of the form, with the
                                            reason
 13. the excluded row included; the         a row is in one state; excluded
     included one excluded, and again       twice is neither
 14. "Include all shown" under a filter,    the rows shown, and no other;
     "Clear included"                       none; the excluded rows stay
     "Clear all triage"                     asks once; then no included row,
                                            no excluded one, no reason and no
                                            tier of the tab is left
 15. the final report in the page, the      cell for cell what the command
     selection saved                        line prints from the saved file:
                                            the place, the cells of the form,
                                            the marks, the tier, the reason
 16. the page opened again                  the states, the tier and the
                                            reason are kept
A table of 290,000 rows
-----------------------
 17. opened, a value unticked, a text and   the rows the table says, each
     a number typed, a sort chosen, the     time; how long each took; only
     last row reached, the wheel turned,    the cards in view are in the
     a row opened                           page; the wheel moves by cards
 18. nothing is asked of any host           no request but to files of the
                                            report; no error

The browser is not part of the pipeline. It lives in an environment of its
own (docs/REPORT_TESTS.md): REPORT_TEST_ENV, default the environment on the
laboratory's server. Without it this test fails and says so.
"""

import gzip
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_report_page  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
VENDOR = REPO / "assets" / "vendor"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
TOP = "constructed_case"
MANY = 290000            # the rows of the large table
LINE = 54                # the height of a line of a long table in px, as in report.css and report_page.js
FEWEST = 2               # the reads the filters above the tables start with (report_filter_bar.tsv)
SLOW = 20.0              # seconds: longer than this for one step of a reader fails the test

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

STATE = """(arg) => {
  const root = document.querySelector('.rt[data-table="' + arg.id + '"]');
  const frame = window.REPORT_PAGE.frames[arg.id], table = window.REPORT_PAGE.tables[arg.id];
  const rows = frame.rows, none = root.querySelector('.rt-none');
  return { counter: root.querySelector('.rt-counter').title,
           excluded: root.querySelector('.vb-excluded-count').textContent,
           drawn: Array.from(root.querySelectorAll('tr.vb-card')).map(e => e.getAttribute('data-key')),
           rows: arg.all ? Array.from(rows).map(r => table.key(r)) : null,
           total: rows.length,
           ends: rows.length ? [table.key(rows[0]), table.key(rows[rows.length - 1])] : [],
           none: none ? none.textContent : null,
           reset_disabled: root.querySelector('[data-act="reset"]').disabled,
           headings: Array.from(root.querySelectorAll('.vb-headline th[data-heading]')).map(e => [e.dataset.heading, e.getAttribute('aria-sort')]),
           inforce: Array.from(document.querySelectorAll('[data-inforce="' + arg.id + '"] .rt-inforce'))
                         .map(e => [e.getAttribute('data-part'), e.textContent]) };
}"""

PANEL = """(id) => {
  const root = document.querySelector('.rt[data-table="' + id + '"] .vb-panel');
  return Array.from(root.querySelectorAll('.vb-control')).map(box => {
    const held = box.querySelector('[data-control]');
    return { name: held.getAttribute('data-control'), kind: box.getAttribute('data-kind'),
             label: box.querySelector('.vb-control-label').textContent,
             show: Array.from(box.querySelectorAll('button[data-show]')).map(b => [b.textContent, b.classList.contains('active')]),
             ticks: Array.from(box.querySelectorAll('.vb-tick')).map(t =>
               [t.querySelector('input').getAttribute('data-value'), t.querySelector('.rt-name').textContent,
                t.querySelector('input').checked]),
             quick: Array.from(box.querySelectorAll('[data-fill] button')).map(b => b.getAttribute('data-value')),
             value: held.tagName === 'INPUT' ? held.value : null };
  });
}"""

CARDS = """(id) => {
  const root = document.querySelector('.rt[data-table="' + id + '"]');
  return Array.from(root.querySelectorAll('tr.vb-card')).map(tr => {
    const text = q => { const e = tr.querySelector(q); return e ? e.textContent : null; };
    const tier = tr.querySelector('.vb-tier'), reason = tr.querySelector('.vb-reason');
    return { key: tr.getAttribute('data-key'), title: text('.vb-title'), subtitle: text('.vb-subtitle'),
             change: text('.vb-change'), what: text('.vb-what'),
             marks: Array.from(tr.querySelectorAll('.vb-what [data-mark]')).map(e => [e.getAttribute('data-mark'), e.textContent]),
             measures: Array.from(tr.querySelectorAll('.vb-measure')).map(e => e.textContent),
             tablets: Array.from(tr.querySelectorAll('.vb-tablets [data-tablet]')).map(e => [e.dataset.tablet, e.dataset.level, e.textContent]),
             included: tr.querySelector('input.rt-box').checked,
             excluded: tr.querySelector('[data-act="exclude"]').getAttribute('aria-pressed') === 'true',
             tier: tier ? tier.value : null, reason: reason ? reason.value : null,
             classes: tr.className, height: tr.getBoundingClientRect().height };
  });
}"""

DETAIL = """(id) => {
  const box = document.querySelector('.rt[data-table="' + id + '"] .vb-detail');
  if (!box || box.hidden) { return null; }
  const page = box.querySelector('.vb-tools a.vb-page'), none = box.querySelector('.vb-tools .vb-nopage');
  const transcripts = box.querySelector('.vb-transcripts');
  return { key: box.querySelector('.vb-detail-title').getAttribute('data-key'),
           title: box.querySelector('.vb-detail-title strong').textContent,
           lines: Array.from(box.querySelectorAll('.vb-detail-lines > div')).map(e => e.textContent),
           tablets: box.querySelectorAll('.vb-detail-tablets [data-tablet]').length,
           marks: Array.from(box.querySelectorAll('.vb-detail-marks > div')).map(d =>
             [d.querySelector('[data-mark]').getAttribute('data-mark'), d.querySelector('[data-mark]').textContent,
              d.lastElementChild.textContent]),
           page: page ? page.getAttribute('href') : null, no_page: none ? none.textContent : null,
           links: Array.from(box.querySelectorAll('.vb-tools a.vb-link')).map(a =>
             [a.getAttribute('data-link'), a.getAttribute('href'), a.getAttribute('target'), a.getAttribute('rel')]),
           copies: Array.from(box.querySelectorAll('.vb-tools button.vb-copy')).map(b =>
             [b.getAttribute('data-copy'), b.disabled, b.getAttribute('title'), b.getAttribute('data-copied')]),
           groups: Array.from(box.querySelectorAll('.vb-detail-cells .rt-cells-group')).map(e => e.textContent),
           columns: box.querySelectorAll('.vb-detail-cells dt').length,
           transcripts: transcripts ? Number(transcripts.getAttribute('data-transcripts')) : null,
           no_rows: !!box.querySelector('.vb-no-rows'),
           blocks: Array.from(box.querySelectorAll('.rt-blocks section.rt-block')).map(s =>
             [s.getAttribute('data-service'), s.getAttribute('data-state')]) };
}"""

LEFT_OUT = """(id) => {
  const e = document.querySelector('.rt[data-table="' + id + '"] .vb-left-out');
  if (!e) { return null; }
  const b = e.querySelector('button');
  return { text: e.firstChild.textContent.trim(), button: b ? b.textContent : null, out: e.getAttribute('data-left-out') };
}"""

# Where the list and the opened row stand in the window.
PLACES = """(id) => {
  const root = document.querySelector('.rt[data-table="' + id + '"]');
  const box = q => { const r = root.querySelector(q).getBoundingClientRect();
                     return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, height: r.height }; };
  const d = root.querySelector('.vb-detail');
  return { list: box('.vb-scroll'), detail: d.hidden ? null : box('.vb-detail'), window: window.innerHeight,
           scrolled: window.pageYOffset };
}"""

# What stands behind "How to read this" of each table: closed at the start, and
# opened by the link on the line of its controls.
INTRODUCTIONS = """(ids) => ids.map(id => {
  window.REPORT_PAGE.showTable(id);
  const box = document.getElementById('how-' + id), root = document.querySelector('.rt[data-table="' + id + '"]');
  const button = root.querySelector('[data-act="how"]'), was = box.hidden;
  if (button) { button.click(); }
  const now = box.hidden;
  if (button) { button.click(); }
  return { id: id, link: button ? button.textContent : null, was: was, now: now, again: box.hidden,
           texts: Array.from(box.querySelectorAll('.cr-about')).map(p => p.textContent) };
})"""

# The first row of a table of another tab, ticked by its box.
TICK_ONE = """(id) => {
  window.REPORT_PAGE.showTable(id);
  const box = document.querySelector('.rt[data-table="' + id + '"] input.rt-box');
  box.click();
}"""

OPENED_CELLS = """(id) => {
  const out = {};
  document.querySelectorAll('.rt[data-table="' + id + '"] .vb-detail-cells dt')
    .forEach(dt => { out[dt.getAttribute('title')] = dt.nextElementSibling.textContent; });
  return out;
}"""

FINAL = final_report_page.READ


def included_in(words):
    """The number of findings the button of the final report states."""
    return int(re.search(r"\d+", words).group(0))


def drive(report, large, out_json):
    from playwright.sync_api import sync_playwright
    plan = json.loads(os.environ["REPORT_PLAN"])
    seen = {"tables": {}, "errors": [], "outside": [], "large": {}}

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1700, "height": 1000}, accept_downloads=True)
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:"))
               else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(f"{m.type}: {m.text}")
                if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(f"pageerror: {e}"))

        def sel(table, rest=""):
            return f'.rt[data-table="{table}"] {rest}'.strip()

        def card(table, key, rest=""):
            return sel(table, f"tr.vb-card[data-key={json.dumps(key)}] {rest}")

        def opened():
            page.wait_for_function("() => window.REPORT_PAGE")
            page.evaluate("() => document.querySelectorAll('details[data-folded]')"
                          ".forEach(d => { d.open = true; })")
            page.wait_for_timeout(300)

        def go(table):
            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", table)
            page.wait_for_timeout(200)

        def state(table, every=True):
            page.wait_for_timeout(150)
            return page.evaluate(STATE, {"id": table, "all": every})

        def cards(table):
            return {c["key"]: c for c in page.evaluate(CARDS, table)}

        def to_row(table, at):
            """Brings the line at place `at` of the rows shown into view."""
            page.evaluate("""(a) => { const n = document.querySelectorAll('.rt[data-table="' + a.id + '"] tr.vb-card')[a.at]; if (n) { n.scrollIntoView({block: 'nearest'}); } }""",
                          {"id": table, "at": at})
            page.wait_for_timeout(120)

        def final():
            page.click("#final-open")
            page.wait_for_selector("#final-report:not([hidden])")
            got = page.evaluate(FINAL)
            page.click("#final-close")
            return got

        def record():
            """What the tab Files says; the tab in view before is in view again."""
            at = page.evaluate("() => location.hash")
            page.evaluate("() => window.REPORT_PAGE.showTab('files', 'record')")
            page.wait_for_selector('.cr-part:not([hidden]) [data-panel="record"] [data-part="excluded"]')
            got = page.evaluate(final_report_page.RECORD)
            page.evaluate("(h) => { location.hash = h; }", at)
            page.wait_for_timeout(300)
            return got

        def header():
            return page.inner_text("#final-open")

        def menu(table, act):
            """A choice of the menu that takes rows into the final report."""
            page.click(sel(table, ".cr-menu > summary"))
            page.click(sel(table, f'[data-act="{act}"]'))

        asked = []
        page.on("dialog", lambda d: (asked.append(d.message), d.accept()))

        page.goto(Path(report).as_uri() + "/index.html")
        opened()
        seen["introductions"] = page.evaluate(INTRODUCTIONS, plan["introductions"])

        for mine in plan["browsers"]:
            tid = mine["id"]
            e = seen["tables"][tid] = {}
            go(mine["id"])
            page.wait_for_selector(sel(tid, "tr.vb-card"))
            e["start"] = state(tid)
            e["panel"] = page.evaluate(PANEL, tid)
            e["cards"] = page.evaluate(CARDS, tid)
            e["left_out"] = [page.evaluate(LEFT_OUT, tid)]
            e["places"] = page.evaluate(PLACES, tid)
            e["folded"] = page.is_hidden(sel(tid, ".vb-panel"))
            page.click(sel(tid, '[data-act="more-filters"]'))

            def reset():
                if page.is_enabled(sel(tid, '[data-act="reset"]')):
                    page.eval_on_selector(sel(tid, '[data-act="reset"]'), "b => b.click()")     # it may stand behind "More filters"

            def ticked(name):
                """The first tick of a list that is set."""
                return sel(tid, f'.vb-ticks[data-control="{name}"] input:checked >> nth=0')

            # ---- 2b: the show buttons ----
            e["shows"] = []
            for index in range(mine["shows"]):
                page.click(sel(tid, f'.vb-panel button[data-show="{index}"]'))
                e["shows"].append(state(tid))
            reset()

            # ---- 3: a list of ticks ----
            e["ticks"] = {}
            for name in mine["ticks"]:
                value = page.get_attribute(ticked(name), "data-value")
                first = sel(tid, f'.vb-ticks[data-control="{name}"] input[data-value={json.dumps(value)}]')
                page.uncheck(first)
                one = state(tid)
                page.click(sel(tid, f'.vb-control:has([data-control="{name}"]) [data-act="ticks-none"]'))
                none = state(tid)
                page.click(sel(tid, f'.vb-control:has([data-control="{name}"]) [data-act="ticks-all"]'))
                e["ticks"][name] = {"value": value, "one": one, "none": none, "all": state(tid)}
                reset()

            # ---- 4: a text, the numbers ----
            e["texts"] = {}
            for name, text in mine["texts"]:
                page.fill(sel(tid, f'input[data-control="{name}"]'), text)
                typed = state(tid)
                page.fill(sel(tid, f'input[data-control="{name}"]'), "")
                e["texts"][name] = {"typed": typed, "emptied": state(tid)}
            e["numbers"] = {}
            for name, typed, quick in mine["numbers"]:
                page.fill(sel(tid, f'input[data-control="{name}"]'), typed)
                one = state(tid)
                page.click(sel(tid, f'[data-fill="{name}"] [data-value="{quick}"]'))
                two = state(tid)
                box = page.input_value(sel(tid, f'input[data-control="{name}"]'))
                page.fill(sel(tid, f'input[data-control="{name}"]'), "")
                e["numbers"][name] = {"typed": one, "quick": two, "box": box, "emptied": state(tid)}

            # ---- 5: two controls together, then Reset ----
            name, value = mine["both"]["tick"], None
            if name:
                value = page.get_attribute(ticked(name), "data-value")
                page.uncheck(ticked(name))
            page.fill(sel(tid, f'input[data-control="{mine["both"]["number"][0]}"]'), mine["both"]["number"][1])
            e["both"] = {"value": value, "state": state(tid)}
            page.click(sel(tid, '[data-act="reset"]'))
            e["reset"] = state(tid)
            e["reset_panel"] = page.evaluate(PANEL, tid)

            # ---- 6: the sorts ----
            e["sorts"] = []
            for name in mine["sorts"]:
                for _way in range(2):
                    page.click(sel(tid, f'.vb-headline th[data-heading="{name}"] button'))
                    e["sorts"].append([name, state(tid)])
            reset()
            page.wait_for_timeout(150)

            # ---- 7b: the rows the page starts without, shown by one click ----
            page.click(sel(tid, '[data-act="more-filters"]'))
            if e["left_out"][0]:
                page.click(sel(tid, '[data-act="left-out"]'))
                e["left_out"] += [state(tid), page.evaluate(LEFT_OUT, tid)]
                page.click(sel(tid, '[data-act="left-out"]'))
                e["left_out"] += [state(tid), page.evaluate(LEFT_OUT, tid)]
                page.click(sel(tid, '[data-act="left-out"]'))
                page.wait_for_timeout(150)

            # ---- 8: every row opened ----
            e["opened"] = {}
            for at, key in enumerate(mine["every"]):
                to_row(tid, at)
                page.click(card(tid, key, "td.vb-what"), position={"x": 4, "y": 4})
                page.wait_for_selector(sel(tid, ".vb-detail-cells dl.rt-cells"))
                if mine["blocks"]:
                    page.wait_for_selector(sel(tid, ".rt-blocks section.rt-block"))
                page.wait_for_timeout(200)
                one = page.evaluate(DETAIL, tid)
                enabled = [c[0] for c in one["copies"] if not c[1]]
                if enabled and at == 0:
                    button = sel(tid, f'.vb-tools button[data-copy="{enabled[0]}"]')
                    page.click(button)
                    page.wait_for_function("(q) => document.querySelector(q).getAttribute('data-copied') === 'yes'",
                                           arg=button)
                    one["copied"] = enabled[0]
                if at == 0:
                    e["below"] = page.evaluate(PLACES, tid)
                    page.set_viewport_size({"width": 2200, "height": 1000})
                    page.wait_for_timeout(200)
                    e["beside"] = page.evaluate(PLACES, tid)
                    page.set_viewport_size({"width": 1700, "height": 1000})
                    page.wait_for_timeout(200)
                e["opened"][key] = one
            page.click(sel(tid, '[data-act="detail-close"]'))
            page.wait_for_timeout(100)
            e["closed"] = page.evaluate(DETAIL, tid) is None
            reset()
            page.wait_for_timeout(150)
            to_row(tid, 0)

            # ---- 9-14: the three states ----
            a, b = mine["rows"][0], mine["rows"][1]
            t = e["triage"] = {"base": header()}
            page.check(card(tid, a, "input.rt-box"))
            page.wait_for_timeout(400)
            t["included"] = {"state": state(tid), "card": cards(tid)[a], "header": header(), "final": final()}
            page.fill(card(tid, a, ".vb-tier"), "a made-up tier")
            t["tier"] = {"card": cards(tid)[a], "final": final()}
            page.uncheck(card(tid, a, "input.rt-box"))
            t["unticked"] = {"state": state(tid), "card": cards(tid)[a], "header": header(), "final": final()}
            page.check(card(tid, a, "input.rt-box"))
            page.wait_for_timeout(300)
            t["again"] = {"card": cards(tid)[a], "final": final()}
            page.click(card(tid, b, '[data-act="exclude"]'))
            page.wait_for_timeout(150)
            t["focus"] = page.evaluate("() => document.activeElement.className")
            page.keyboard.type("a made-up reason <b>")
            t["excluded"] = {"state": state(tid), "card": cards(tid)[b], "header": header(), "final": final()}
            page.check(card(tid, b, "input.rt-box"))
            page.wait_for_timeout(300)
            t["excluded_included"] = {"state": state(tid), "card": cards(tid)[b]}
            page.click(card(tid, a, '[data-act="exclude"]'))
            t["included_excluded"] = {"state": state(tid), "card": cards(tid)[a]}
            page.click(card(tid, a, '[data-act="exclude"]'))
            t["neither"] = {"state": state(tid), "card": cards(tid)[a]}
            # "Include all shown" under a filter, "Clear included"; an excluded row stays
            page.click(card(tid, a, '[data-act="exclude"]'))
            page.wait_for_timeout(150)
            t["excluded_again"] = cards(tid)[a]
            name = mine["ticks"][0]
            page.click(sel(tid, '[data-act="more-filters"]'))
            page.uncheck(ticked(name))
            page.wait_for_timeout(150)
            menu(tid, "include-shown")
            page.wait_for_timeout(500)
            t["all_shown"] = {"state": state(tid), "header": header(),
                              "keys": page.evaluate("(id) => window.REPORT_PAGE.selection().keys(id)", tid),
                              "out": page.evaluate("(id) => window.REPORT_PAGE.selection().excludedKeys(id)", tid)}
            menu(tid, "include-none")
            t["cleared"] = {"state": state(tid), "header": header(),
                            "out": page.evaluate("(id) => window.REPORT_PAGE.selection().excludedKeys(id)", tid)}
            page.click(sel(tid, '[data-act="reset"]'))
            page.wait_for_timeout(200)
            # "Clear all triage": after one question no row of the tab is included or
            # excluded, and no reason and no tier is left; what other tabs hold stays
            page.click(sel(tid, '[data-act="more-filters"]'))
            if not cards(tid)[b]["included"]:
                page.check(card(tid, b, "input.rt-box"))
            if not cards(tid)[a]["excluded"]:
                page.click(card(tid, a, '[data-act="exclude"]'))
            page.wait_for_timeout(300)
            held = "(t) => { const s = window.REPORT_PAGE.selection().toJSON({}); " \
                   "return [(s.tables[t] || []).length, ((s.excluded || {})[t] || []).length, " \
                   "Object.keys((s.tiers || {})[t] || {}).length]; }"
            others = "(t) => window.REPORT_PAGE.selection().count(t)"
            page.evaluate(TICK_ONE, plan["elsewhere"])
            page.wait_for_timeout(300)
            go(tid)
            t["before_clear"] = [page.evaluate(held, tid), page.evaluate(others, plan["elsewhere"])]
            asked.clear()
            menu(tid, "clear-triage")
            page.wait_for_timeout(200)
            t["clear_all"] = {"asked": list(asked), "held": page.evaluate(held, tid),
                              "others": page.evaluate(others, plan["elsewhere"]), "state": state(tid),
                              "off": page.is_disabled(sel(tid, '[data-act="clear-triage"]'))}
            page.evaluate(TICK_ONE, plan["elsewhere"])     # its box once more: out again
            page.wait_for_timeout(200)

        # The browsers stand on one tab, and "Clear all triage" clears the tab:
        # what is saved is chosen after it was pressed on the last of them.
        for mine in plan["browsers"]:
            tid, (a, b) = mine["id"], mine["rows"][:2]
            t = seen["tables"][tid]["triage"]
            go(tid)
            page.wait_for_selector(sel(tid, "tr.vb-card"))
            to_row(tid, 0)
            # what is saved: the first row included with a tier, the second excluded
            # with a reason, a third included without a word of the reader
            page.check(card(tid, a, "input.rt-box"))
            page.wait_for_timeout(300)
            page.fill(card(tid, a, ".vb-tier"), "a made-up tier")
            page.click(card(tid, b, '[data-act="exclude"]'))
            page.wait_for_timeout(150)
            page.keyboard.type("a made-up reason <b>")
            page.check(card(tid, mine["rows"][2], "input.rt-box"))
            page.wait_for_timeout(400)
            t["kept"] = {"cards": cards(tid), "state": state(tid)}

        # ---- 15: the final report, the selection saved ----
        seen["header"] = header()
        seen["final"] = final()
        seen["record"] = record()
        with page.expect_download() as download:
            page.click("#selection-save")
        saved = Path(out_json).with_name("saved.selection.json")
        download.value.save_as(str(saved))

        # ---- 16: opened again ----
        page.reload()
        opened()
        seen["again"] = {}
        for mine in plan["browsers"]:
            go(mine["id"])
            page.wait_for_selector(sel(mine["id"], "tr.vb-card"))
            seen["again"][mine["id"]] = {"cards": cards(mine["id"]), "state": state(mine["id"])}
        seen["again_header"] = header()
        page.evaluate("() => window.localStorage.clear()")

        # ---- 17: a table of 290,000 rows ----
        mine = plan["large"]
        tid, big = mine["id"], seen["large"]
        times = big["times"] = {}

        def timed(name, act, done, arg=None):
            started = time.perf_counter()
            act()
            page.wait_for_function(done, arg=arg, timeout=120000)
            times[name] = round(time.perf_counter() - started, 3)

        counter = sel(tid, ".rt-counter")
        changed = "(a) => document.querySelector(a.q) && document.querySelector(a.q).title !== a.was"

        def was():
            return {"q": counter, "was": page.get_attribute(counter, "title")}

        started = time.perf_counter()
        page.goto(Path(large).as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE && window.REPORT_PAGE.selection()", timeout=120000)
        times["the page opened"] = round(time.perf_counter() - started, 3)
        opened()
        timed("the tab opened", lambda: go(tid),
              "(q) => !!document.querySelector(q)", sel(tid, "tr.vb-card"))
        big["start"] = state(tid, False)
        big["panel"] = page.evaluate(PANEL, tid)
        page.click(sel(tid, '[data-act="more-filters"]'))
        first = sel(tid, f'.vb-control .vb-ticks[data-control="{mine["tick"]}"] label:nth-child(1) input')
        big["value"] = page.get_attribute(first, "data-value")
        timed("a value unticked", lambda: page.uncheck(first), changed, was())
        big["ticked"] = state(tid, False)
        timed("ticked again", lambda: page.check(first), changed, was())
        timed("a text typed", lambda: page.fill(sel(tid, f'input[data-control="{mine["text"][0]}"]'), mine["text"][1]),
              changed, was())
        big["text"] = state(tid, False)
        timed("the text emptied", lambda: page.fill(sel(tid, f'input[data-control="{mine["text"][0]}"]'), ""),
              changed, was())
        timed("a number typed", lambda: page.fill(sel(tid, f'input[data-control="{mine["number"][0]}"]'),
                                                  mine["number"][1]), changed, was())
        big["number"] = state(tid, False)
        timed("the number emptied", lambda: page.fill(sel(tid, f'input[data-control="{mine["number"][0]}"]'), ""),
              changed, was())
        sort_said = "(a) => { const e = document.querySelector(a.q); return !!e && e.textContent === a.text; }"
        timed("a sort chosen", lambda: page.click(sel(tid, f'.vb-headline th[data-heading="{mine["sort"][0]}"] button')),
              sort_said, {"q": f'[data-inforce="{tid}"] .rt-inforce[data-part="sort"]', "text": mine["sort"][1]})
        big["sorted"] = state(tid, False)
        page.focus(sel(tid, ".vb-scroll"))
        last = "(a) => { const c = document.querySelectorAll(a.q); return c.length && c[c.length - 1].getAttribute('data-key') === a.key; }"
        timed("the last row reached", lambda: page.keyboard.press("End"), last,
              {"q": sel(tid, "tr.vb-card"), "key": big["sorted"]["ends"][1]})
        big["end"] = state(tid, False)
        big["end_cards"] = page.evaluate(CARDS, tid)
        timed("back to the first row", lambda: page.keyboard.press("Home"),
              "(a) => { const c = document.querySelector(a.q); return !!c && c.getAttribute('data-key') === a.key; }",
              {"q": sel(tid, "tr.vb-card"), "key": big["sorted"]["ends"][0]})
        place = "(id) => window.REPORT_PAGE.frames[id].offset"
        before = page.evaluate(place, tid)
        box = page.locator(sel(tid, ".vb-scroll")).bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.wheel(0, 3 * LINE)
        page.wait_for_timeout(300)
        big["wheel"] = [before, page.evaluate(place, tid)]
        page.keyboard.press("PageDown")
        page.wait_for_timeout(200)
        big["page_down"] = [page.evaluate(place, tid), page.locator(sel(tid, ".vb-scroll")).bounding_box()["height"]]
        # a card a reader sees whole: the cards drawn above the view are not clicked
        key = page.evaluate("""(id) => {
          const root = document.querySelector('.rt[data-table="' + id + '"]');
          const top = root.querySelector('.vb-scroll').getBoundingClientRect().top;
          return Array.from(root.querySelectorAll('tr.vb-card'))
            .find(e => e.getBoundingClientRect().top >= top).getAttribute('data-key'); }""", tid)
        timed("a row opened", lambda: page.click(card(tid, key, "td.vb-what"), position={"x": 4, "y": 4}),
              "(q) => !!document.querySelector(q)", sel(tid, ".vb-detail-cells dl.rt-cells"))
        big["opened"] = page.evaluate(DETAIL, tid)
        big["opened_cells"] = page.evaluate(OPENED_CELLS, tid)
        big["in_page"] = page.locator(sel(tid, "tr.vb-card")).count()
        page.check(card(tid, key, "input.rt-box"))
        page.wait_for_timeout(300)
        big["included"] = [header(), state(tid, False)["counter"], key]
        browser.close()

    Path(out_json).write_text(json.dumps(seen))
    return 0


# --------------------------------------------------------------------------
# the test
# --------------------------------------------------------------------------

def squeezed(text):
    return re.sub(r"\s+", "", text)


def unzip(target):
    with zipfile.ZipFile(ZIP) as zf:
        bad = [n for n in zf.namelist() if not n.startswith(TOP + "/") or ".." in n.split("/")]
        if bad:
            raise SystemExit(f"test_report_browser_variants: the zip holds a name outside {TOP}/: {bad[0]}")
        zf.extractall(target)
    return target / TOP


def filled(text, values):
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def large_table(case, manifest, spec, rows):
    """Writes a made-up table of `rows` rows in the place of the source of
    the table: every cell is drawn from the cells the example has in its
    column, and the key columns that hold whole numbers count the rows, so
    that every row has a key of its own."""
    inputs = [ln.split("\t") for ln in (case / "inputs.tsv").read_text().splitlines()[1:] if ln]
    path = case / next(p for kind, p in inputs if kind == spec["sources"][0]["kind"])
    with gzip.open(path, "rt") as fh:
        lines = fh.read().split("\n")
    notes = [ln for ln in lines if ln.startswith("#")]
    body = [ln.split("\t") for ln in lines if ln and not ln.startswith("#")]
    names, cells = body[0], body[1:]
    rng = random.Random(20261226)
    columns = [rng.choices(sorted({r[i] for r in cells}), k=rows) for i in range(len(names))]
    counted = [n for n in spec["key"] if all(r[names.index(n)].isdigit() for r in cells)]
    for name in counted:
        columns[names.index(name)] = [str(100000 + n) for n in range(rows)]
    with gzip.open(path, "wt", compresslevel=1) as fh:
        fh.write("".join(n + "\n" for n in notes) + "\t".join(names) + "\n")
        for row in zip(*columns):
            fh.write("\t".join(row) + "\n")
    return bool(counted)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2], argv[3])

    sys.path.insert(0, str(BUILDER))
    import column_store
    import final_report
    import report_config
    import table_view

    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the environment of the browser is there (REPORT_TEST_ENV)", python.is_file()
          and (env_dir / "browsers").is_dir(), str(env_dir))
    check("(the constructed example is in the repository)", ZIP.is_file(), str(ZIP))
    if FAILURES:
        return stop()

    with tempfile.TemporaryDirectory(prefix="report_browser_variants_") as tmp:
        tmp = Path(tmp)
        case = unzip(tmp)
        report = case / "report"
        manifest = final_report.read_manifest(report)
        words = set(manifest["words"])
        built = [t for t in manifest["tables"] if t["status"] == "built"]
        # the hotspots are lines as well and hold no called variant: test_normal_reads.py, part 9
        shown = [t for t in built if (t.get("form") or {}).get("shape") == "browser" and "ALT_COUNT" in t["files"]]
        check("(the example has tables that are shown as a browser, one of them with the blocks of services)",
              len(shown) >= 2 and any(t.get("blocks") for t in shown), str([t["id"] for t in shown]))
        if FAILURES:
            return stop()
        store = {t["id"]: column_store.read_columns(report / "data", t["id"], t["files"], t["rows"]) for t in shown}

        def labels_of(table):
            return dict(manifest["labels"], **((table.get("form") or {}).get("labels") or {}))

        def key_of(table, row, cells=None):
            cells = cells or store[table["id"]]
            return "|".join(cells[k][row] for k in table["key"])

        def rows_of(table, filters, sort, cells=None):
            """The rows of a table under its own filters, without those with fewer reads
            than the filters above the tables start with."""
            cells = cells or store[table["id"]]
            fewer = {t for t in set(cells["ALT_COUNT"]) if table_view.to_number(t) is not None and table_view.to_number(t) < FEWEST}
            return [r for r in table_view.evaluate(cells, {"filters": filters, "sort": sort}, words) if cells["ALT_COUNT"][r] not in fewer]

        def headings_of(table):
            """{heading: the columns a click on it sorts by}, of a table shown as lines."""
            browser = table["form"]["browser"]
            out = {"gene": [browser["card"]["title"]], "change": browser["card"]["main"]}
            out.update({f"measure-{i}": [m["columns"][0]] for i, m in enumerate(browser["card"]["measures"], 1)})
            return dict(out, **({"tablets": [browser["tablets"]["sort"]]} if browser["tablets"] else {}))

        def keys_of(table, filters, sort):
            return [key_of(table, r) for r in rows_of(table, filters, sort)]

        def control(table, name):
            return next(c for c in table["form"]["controls"] if c["name"] == name)

        def unticked(table, name, values):
            c = control(table, name)
            return {c["column"]: dict({"kind": "not_in", "values": values},
                                      **({"split": c["split"]} if c.get("split") else {}))}

        def starts(c):
            """The filter a control sets when the page starts."""
            return report_config.control_filters([c])

        def typed_filter(table, name, number):
            c = control(table, name)
            return {c["column"]: table_view.bound(c, float(number))}

        def stated(text):
            """A cell that is neither a word for no value nor such a word with its reason."""
            return text not in words and text.partition(": ")[0] not in words

        def part_of(cells):
            """A text to type: a cell of the column, in small letters, that
            some of its cells hold and not all."""
            for value in dict.fromkeys(cells):
                held = sum(value.lower() in cell.lower() for cell in cells)
                if stated(value) and 0 < held < len(cells):
                    return value.lower()
            raise SystemExit("test_report_browser_variants: no text of a column leaves rows out")

        def meets(test, get):
            if not test:
                return True
            text = get(test["column"])
            return stated(text) if test["stated"] else table_view.passes(test["filter"], text)

        def block_line(table, service, label, row):
            """What the block of a service gives under a label for a row:
            None where it gives nothing."""
            blocks = table["blocks"]
            cells = column_store.read_columns(report / "data", blocks["id"], blocks["files"], table["rows"])
            for line in json.loads(cells[service][row]).get("rows") or []:
                if line.get("k") == "row" and line.get("l") == label:
                    value = str(line["v"])
                    return None if value == blocks["missing"] or value in words else value
            return None

        # ---- the plan the browser follows --------------------------------------
        plan = {"browsers": []}
        for table in shown:
            tid, form = table["id"], table["form"]
            start = keys_of(table, table["default_filters"], table["default_sort"])
            texts, numbers = [], []
            for c in form["controls"]:
                if c["kind"] == "show":
                    continue
                cells = store[tid][c["column"]]
                if c["kind"] == "contains":
                    texts.append([c["name"], part_of(cells)])
                elif c["kind"] in ("box", "lowest", "highest"):
                    held = sorted({table_view.to_number(v) for v in cells if table_view.to_number(v) is not None})
                    middle = held[len(held) // 2]
                    number = int(middle) if c["kind"] == "box" else middle
                    quick = next(v for v in c["values"] if v != "any")
                    numbers.append([c["name"], table_view._plain(number), table_view._plain(quick)])
            ticks = [c["name"] for c in form["controls"] if c["kind"] == "ticks"
                     and len(set(store[tid][c["column"]])) > 1]
            plan["browsers"].append({
                "id": tid, "tab": table["tab"], "ticks": ticks, "texts": texts, "numbers": numbers,
                "both": {"tick": ticks[0] if ticks else None, "number": numbers[0][:2]},
                "sorts": list(headings_of(table)),
                "shows": sum(len(c["buttons"]) for c in form["controls"] if c["kind"] == "show"),
                "every": keys_of(table, {}, table["default_sort"]),
                "rows": start, "blocks": bool(table.get("blocks"))})
            check(f"({tid}: three rows, a list of ticks, a text box and a typed number to use)",
                  len(start) >= 3 and bool(ticks) and bool(texts) and bool(numbers), f"{len(start)} {ticks}")
        if FAILURES:
            return stop()

        # ---- the large table -------------------------------------------------
        large_case = tmp / "large"
        large_case.mkdir()
        big_case = unzip(large_case)
        big_spec = max(shown, key=lambda t: t["rows"])
        check("(the large table: its key columns count the rows)",
              large_table(big_case, manifest, big_spec, MANY))
        rules = [part for n, read in sorted((manifest.get("rule_files") or {}).items())
                 for part in ("--rule-file", f"{n}=rules/{read['file']}")]
        started = time.perf_counter()
        done = subprocess.run(
            [sys.executable, str(BUILDER / "build_report.py"), "--case", manifest["case"], "--panel",
             manifest["panel"], "--inputs", "inputs.tsv", "--assets", "assets", "--vendor", str(VENDOR),
             "--outdir", "report_large"] + rules, cwd=big_case, capture_output=True, text=True)
        build_seconds = time.perf_counter() - started
        check(f"17 the report is built with a table of {MANY:,} rows", done.returncode == 0, done.stderr[-600:])
        if FAILURES:
            return stop()
        big_report = big_case / "report_large"
        big_manifest = final_report.read_manifest(big_report)
        big = next(t for t in big_manifest["tables"] if t["id"] == big_spec["id"])
        big_form = big["form"]
        needed = list(dict.fromkeys(
            big["key"] + [n for c in big_form["controls"]
                          for n in ([c["column"]] if c["kind"] != "show"
                                    else [n for b in c["buttons"] for n in b["filters"]])]
            + [n for columns in headings_of(big).values() for n in columns] + ["ALT_COUNT"]))
        big_cells = column_store.read_columns(big_report / "data", big["id"], big["files"], big["rows"], needed)
        big_tick = next(c for c in big_form["controls"] if c["kind"] == "ticks"
                        and len(set(big_cells[c["column"]])) > 1)
        big_text = next(c for c in big_form["controls"] if c["kind"] == "contains")
        big_number = next(c for c in big_form["controls"] if c["kind"] == "box")
        numbers = sorted({table_view.to_number(v) for v in big_cells[big_number["column"]]
                          if table_view.to_number(v) is not None})
        big_sort = [{"column": headings_of(big)["measure-1"][0], "dir": "desc"}]
        plan["elsewhere"] = next(t["id"] for t in manifest["tables"] if t["status"] == "built" and t["default_rows"]
                                 and (t.get("form") or {}).get("shape") != "browser"
                                 and t["tab"] not in {b["tab"] for b in shown})
        plan["introductions"] = [t["id"] for t in manifest["tables"] if t["status"] == "built"]
        plan["large"] = {"id": big["id"], "tab": big["tab"], "tick": big_tick["name"],
                         "text": [big_text["name"], part_of(big_cells[big_text["column"]])],
                         "number": [big_number["name"], table_view._plain(int(numbers[len(numbers) // 2]))],
                         "sort": ["measure-1", table_view.describe_sort(big_form, big_sort, big["labels"])[0]]}

        out = tmp / "seen.json"
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"), REPORT_PLAN=json.dumps(plan))
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),
                               str(big_report), str(out)], capture_output=True, text=True, env=env, timeout=1500)
        check("the browser ran through every step", done.returncode == 0 and out.is_file(),
              (done.stdout + done.stderr)[-1500:])
        if not out.is_file():
            return stop()
        seen = json.loads(out.read_text())

        def view_checks(label, table, got, filters, sort):
            """What the page shows under a state: the rows the same rules
            give in Python, counted, the first of them as cards, and the
            values in force in words."""
            want = keys_of(table, filters, sort)
            check(f"{label}: the rows the table says, in their order", got["rows"] == want,
                  f"{len(got['rows'])} for {len(want)}: {got['rows'][:3]} for {want[:3]}")
            check(f"{label}: the counter says how many of how many",
                  got["counter"].startswith(f"showing {len(want):,} of {table['rows']:,} rows; "),
                  got["counter"])
            check(f"{label}: the lines drawn are the first of those rows",
                  got["drawn"] == want[:len(got["drawn"])] and (bool(got["drawn"]) or not want), str(got["drawn"][:3]))
            said = table_view.describe_view(table["form"], filters, table["labels"]) \
                + table_view.describe_sort(table["form"], sort, table["labels"])
            mine = [text for part, text in got["inforce"] if part != "follows-columns"]
            check(f"{label}: the values in force say it", mine == said, f"{mine} for {said}")
            by = sort[0]["column"] if sort else None
            way = {"desc": "descending"}.get((sort or [{}])[0].get("dir"), "ascending")
            check(f"{label}: the heading says the order", dict(got["headings"])
                  == dict({"include": "none"}, **{h: way if c[0] == by else "none" for h, c in headings_of(table).items()}), str(got["headings"]))

        for table in shown:
            tid, form, browser = table["id"], table["form"], table["form"]["browser"]
            got, mine = seen["tables"][tid], next(p for p in plan["browsers"] if p["id"] == tid)
            labels = labels_of(table)
            start_filters, start_sort = table["default_filters"], table["default_sort"]
            cells = store[tid]

            def get_of(row, cells=cells):
                return lambda name: cells[name][row]

            row_of = {key_of(table, r): r for r in range(table["rows"])}

            # ---- 1 ----------------------------------------------------------------
            view_checks(f"1 {tid}, as its tab is opened", table, got["start"], start_filters, start_sort)
            check(f"1 {tid}: the rows of the starting state are shown, none included, none excluded, and Reset "
                  f"has nothing to do",
                  got["start"]["total"] == len(mine["rows"]) and got["folded"] and got["start"]["counter"].endswith("; 0 included")
                  and got["start"]["excluded"] == ""
                  and got["start"]["reset_disabled"] is True, f"{got['start']['counter']} {got['start']['excluded']}")

            # ---- 2 ----------------------------------------------------------------
            panel = {p["name"]: p for p in got["panel"]}
            check(f"2 {tid}: the panel holds every control of the form, in their order, under their labels",
                  [(p["name"], p["kind"], p["label"]) for p in got["panel"]]
                  == [(c["name"], c["kind"], labels["show"] if c["kind"] == "show" else c["label"])
                      for c in form["controls"]], str(list(panel)))
            for c in form["controls"]:
                if c["kind"] != "ticks":
                    continue
                counts = {}
                for cell in cells[c["column"]]:
                    for term in dict.fromkeys(cell.split(c["split"]) if c.get("split") else [cell]):
                        counts[term] = counts.get(term, 0) + 1
                ticks = panel[c["name"]]["ticks"]
                off = [] if c["start"] == "any" else c["start"]
                check(f"2 {tid}, {c['name']}: a tick for each value of the column with the number of rows that "
                      f"carry it, every one ticked but those the asset table starts without",
                      {v: int(n.replace(",", "")) for v, n, _on in ticks} == counts
                      and all(on == (v not in off) for v, _n, on in ticks),
                      f"{ticks[:4]} for {sorted(counts.items())[:4]}")
                numbers = [int(n.replace(",", "")) for _v, n, _on in ticks]
                check(f"2 {tid}, {c['name']}: the commonest first", numbers == sorted(numbers, reverse=True),
                      str(numbers))
            for c in form["controls"]:
                if c["kind"] in ("box", "lowest", "highest"):
                    check(f"2 {tid}, {c['name']}: a box to type into, empty, and its quick buttons",
                          panel[c["name"]]["value"] == ""
                          and panel[c["name"]]["quick"] == [str(v) for v in c["values"]],
                          str(panel[c["name"]]))

            shows = [c for c in form["controls"] if c["kind"] == "show"]
            for c in shows:
                check(f"2 {tid}, {c['name']}: its buttons, the one the page starts on marked",
                      panel[c["name"]]["show"] == [[b["label"], b["start"]] for b in c["buttons"]],
                      str(panel[c["name"]]["show"]))
                for button, shown_state in zip(c["buttons"], got["shows"]):
                    view_checks(f"2 {tid}, {c['name']}: the button {button['label']!r}", table, shown_state,
                                dict(start_filters, **button["filters"]), start_sort)
                check(f"2 {tid}, {c['name']}: (a button leaves rows out and keeps some)",
                      any(0 < s["total"] < table["rows"] for s in got["shows"]))

            # ---- 1b: the rows the page starts without -------------------------------
            rule = browser["left_out"]
            check(f"1 {tid}: the line of the counter speaks of rows left out only where the form says so",
                  bool(rule) == bool(got["left_out"][0]), str(got["left_out"][:1]))
            if rule:
                c = control(table, rule["control"])
                n = sum(cell in c["start"] for cell in cells[c["column"]])
                hidden = {"text": filled(rule["hidden"], {"n": n}), "button": rule["show"], "out": "yes"}
                visible = {"text": filled(rule["shown"], {"n": n}), "button": rule["hide"], "out": "no"}
                check(f"1 {tid}: it says how many rows the starting state leaves out (more than none here), with "
                      f"the button that shows them", n > 0 and got["left_out"][0] == hidden, str(got["left_out"][0]))
                every = {k: v for k, v in start_filters.items() if k != c["column"]}
                view_checks(f"1 {tid}: one click shows them", table, got["left_out"][1], every, start_sort)
                check(f"1 {tid}: the line then says so", got["left_out"][2] == visible, str(got["left_out"][2]))
                view_checks(f"1 {tid}: the next click leaves them out again", table, got["left_out"][3], start_filters,
                            start_sort)
                check(f"1 {tid}: and the line says that", got["left_out"][4] == hidden, str(got["left_out"][4]))

            # ---- 1c: the height of the window, beside and below ----------------------
            at = got["places"]
            check(f"1 {tid}: the list reaches from its place to the lower edge of the window, and takes six tenths of it at least",
                  at["scrolled"] == 0 and abs(at["list"]["height"] - max(0.6 * at["window"], at["window"] - at["list"]["top"] - 12)) < 2, str(at))
            at = got["beside"]
            check(f"8 {tid}: on a wide window the opened row stands beside the cards, as high as they are",
                  at["detail"]["left"] >= at["list"]["right"] and abs(at["detail"]["top"] - at["list"]["top"]) < 1
                  and abs(at["detail"]["height"] - at["list"]["height"]) < 1, str(at))
            at = got["below"]
            check(f"8 {tid}: on a narrow window it stands below them, and both together take that height",
                  at["detail"]["top"] >= at["list"]["bottom"] and abs(at["detail"]["left"] - at["list"]["left"]) < 1
                  and at["list"]["height"] > 150 and at["detail"]["height"] > at["list"]["height"]
                  and abs(at["detail"]["bottom"] - at["list"]["top"]
                          - max(0.6 * at["window"], at["window"] - at["list"]["top"] - at["scrolled"] - 12)) < 3,
                  str(at))

            # ---- 3 ----------------------------------------------------------------
            for name, e in got["ticks"].items():
                every = [v for v, _n, _on in panel[name]["ticks"]]
                off = [v for v, _n, on in panel[name]["ticks"] if not on or v == e["value"]]
                start_of = starts(control(table, name))
                view_checks(f"3 {tid}, {name}: {e['value']!r} unticked", table, e["one"],
                            dict(start_filters, **unticked(table, name, off)), start_sort)
                check(f"3 {tid}, {name}: (unticking it leaves rows out, or every row holds another term)",
                      e["one"]["total"] < table["rows"] or bool(control(table, name).get("split")),
                      str(e["one"]["total"]))
                view_checks(f"3 {tid}, {name}: none ticked", table, e["none"],
                            dict(start_filters, **unticked(table, name, every)), start_sort)
                check(f"3 {tid}, {name}: with none ticked no row is shown, and the page says so in the words "
                      f"of the form", e["none"]["total"] == 0 and e["none"]["none"] == labels["none_shown"],
                      f"{e['none']['total']} {e['none']['none']}")
                view_checks(f"3 {tid}, {name}: all ticked", table, e["all"],
                            {k: v for k, v in start_filters.items() if k not in start_of}, start_sort)

            # ---- 4 ----------------------------------------------------------------
            for name, text in mine["texts"]:
                c, e = control(table, name), got["texts"][name]
                view_checks(f"4 {tid}, {name}: {text!r} typed", table, e["typed"],
                            dict(start_filters, **{c["column"]: {"kind": "contains", "text": text}}), start_sort)
                check(f"4 {tid}, {name}: (the text leaves rows out and keeps some)",
                      0 < e["typed"]["total"] < table["rows"], str(e["typed"]["total"]))
                view_checks(f"4 {tid}, {name}: emptied", table, e["emptied"], start_filters, start_sort)
            for name, typed, quick in mine["numbers"]:
                e = got["numbers"][name]
                view_checks(f"4 {tid}, {name}: {typed} typed", table, e["typed"],
                            dict(start_filters, **typed_filter(table, name, typed)), start_sort)
                view_checks(f"4 {tid}, {name}: its quick button {quick}", table, e["quick"],
                            dict(start_filters, **typed_filter(table, name, quick)), start_sort)
                check(f"4 {tid}, {name}: the quick button fills the box", e["box"] == quick, e["box"])
                view_checks(f"4 {tid}, {name}: emptied", table, e["emptied"], start_filters, start_sort)

            # ---- 5 ----------------------------------------------------------------
            both = dict(start_filters, **typed_filter(table, mine["both"]["number"][0], mine["both"]["number"][1]))
            both.update(unticked(table, mine["both"]["tick"], [got["both"]["value"]]))
            view_checks(f"5 {tid}: a value unticked and a number typed", table, got["both"]["state"], both, start_sort)
            check(f"5 {tid}: Reset can be used then", got["both"]["state"]["reset_disabled"] is False)
            view_checks(f"5 {tid}: Reset", table, got["reset"], start_filters, start_sort)
            check(f"5 {tid}: Reset sets every list of ticks as the page started and empties every box",
                  got["reset"]["reset_disabled"] is True
                  and [p["ticks"] for p in got["reset_panel"]] == [p["ticks"] for p in got["panel"]]
                  and all(p["value"] in ("", None) for p in got["reset_panel"]))

            # ---- 6 ----------------------------------------------------------------
            ways = {}
            for name, one in got["sorts"]:
                way = "desc" if dict(one["headings"])[name] == "descending" else "asc"
                order = [{"column": c, "dir": way} for c in headings_of(table)[name]]
                if way == "desc" and start_sort and start_sort[0] == order[0]:
                    order = start_sort
                view_checks(f"6 {tid}: a click on the heading {name}, {way}", table, one, start_filters, order)
                ways.setdefault(name, []).append(way)
            check(f"6 {tid}: every heading sorts both ways", ways and all(sorted(w) == ["asc", "desc"] for w in ways.values()), str(ways))

            # ---- 7 ----------------------------------------------------------------
            card = browser["card"]
            link = (table.get("links") or {}).get(card["page"]) if card["page"] else None

            def locus_of(get):
                return f"{get(card['locus'][0])}:{get(card['locus'][1])} {get(card['locus'][2])}>{get(card['locus'][3])}"

            def said_of(measure, get):
                """A measure in words: a cell, or the sum of two; a part in brackets where its cells state something."""
                if not any(stated(get(n)) for n in measure["columns"]):
                    return get(measure["columns"][0])
                wording = re.sub(r"\[([^\[\]]*)\]", lambda m: m[1] if all(stated(get(n)) for n in re.findall(r"\{([^{}]+)\}", m[1])) else "", measure["wording"])
                return re.sub(r"\{([^{}]+)\}", lambda m: get(m[1]) if "+" not in m[1] else table_view._plain(sum(table_view.to_number(get(n)) for n in m[1].split("+"))), wording)
            wrong = []
            for drawn in got["cards"]:
                get = get_of(row_of[drawn["key"]])
                main = next((get(n) for n in card["main"] if stated(get(n))), "")
                marks = [[m["name"], filled(m["label"], {n: get(n) for n in m["columns"]})]
                         for m in browser["marks"] if "line" in m["places"] and meets(m["test"], get)]
                shown_change = re.sub(r"^[^\s:]+:(?=[cgnp]\.)", "", main) or locus_of(get)
                tablets = [[t[0], t[2]] for t in json.loads(get(browser["tablets"]["column"]))] if browser["tablets"] else []
                if drawn["title"] != get(card["title"]):
                    wrong.append((drawn["key"], "title", drawn["title"]))
                if drawn["change"] != shown_change or not squeezed(drawn["what"]).startswith(squeezed(shown_change + (drawn["subtitle"] or ""))) \
                        or (main and locus_of(get) in drawn["what"]):
                    wrong.append((drawn["key"], "change", drawn["what"], shown_change))
                if drawn["marks"] != marks:
                    wrong.append((drawn["key"], "marks", drawn["marks"], marks))
                if drawn["measures"] != [said_of(m, get) for m in card["measures"]]:
                    wrong.append((drawn["key"], "measures", drawn["measures"], [said_of(m, get) for m in card["measures"]]))
                if [t[:2] for t in drawn["tablets"]] != tablets or not all(t[2].strip() for t in drawn["tablets"]):
                    wrong.append((drawn["key"], "tablets", drawn["tablets"], tablets))
            check(f"7 {tid}: every line shows its gene, its change with the consequence and without its place, its marks, its "
                  f"measures and what the services say", len(got["cards"]) == len(mine["rows"]) >= 3 and not wrong, str(wrong[:2]))
            marks_seen = {name for drawn in got["cards"] for name, _t in drawn["marks"]}
            check(f"7 {tid}: (marks stand on the lines of the example)", len(marks_seen) >= 1, str(marks_seen))
            levels = {t[1] for drawn in got["cards"] for t in drawn["tablets"]}
            check(f"7 {tid}: (tablets of several levels stand there)", len(levels) >= 2, str(levels))

            # ---- 8 ----------------------------------------------------------------
            wrong, linked, off, with_service, without_service = [], 0, 0, 0, 0
            for key in mine["every"]:
                one, row = got["opened"][key], row_of[key]
                get = get_of(row)
                want_marks = [[m["name"], filled(m["label"], {n: get(n) for n in m["columns"]}), m["about"]]
                              for m in browser["marks"] if meets(m["test"], get)]
                if one["key"] != key or one["title"] != get(card["title"]) or one["marks"] != want_marks:
                    wrong.append((key, "head", one["title"], one["marks"], want_marks))
                parts = [get(n) for n in card["line"]["columns"] if stated(get(n))]
                want_lines = [locus_of(get), card["line"]["label"] + (" " + " \u00b7 ".join(parts) if parts else ": " + card["line"]["none"])]
                if one["lines"] != want_lines or one["tablets"] != (len(json.loads(get(browser["tablets"]["column"]))) if browser["tablets"] else 0):
                    wrong.append((key, "lines", one["lines"], want_lines, one["tablets"]))
                if link:
                    page_of = get(card["page"])
                    has = stated(page_of) and page_of != link.get("none")
                    if has != bool(one["page"]) or (has and not one["page"].startswith(link["folder"] + "/")) \
                            or (not has and not (one["no_page"] or "").startswith(labels["no_page"])):
                        wrong.append((key, "page", one["page"], one["no_page"]))
                want_links = []
                for entry in browser["links"]:
                    if not meets(entry["test"], get):
                        continue
                    values = {n: get(n) for n in entry["columns"]}
                    given = True
                    for b in entry["blocks"]:
                        value = block_line(table, b["service"], b["label"], row) if table.get("blocks") else None
                        values[f"{b['service']}/{b['label']}"] = value
                        given = given and value is not None
                    if entry["blocks"]:
                        with_service += given
                        without_service += not given
                    if given:
                        address = entry["address"]
                        for name, value in values.items():
                            address = address.replace("{" + name + "}", re.sub(
                                r"[^A-Za-z0-9\-_.!~*'()]", lambda m: "".join(f"%{b:02X}" for b in m.group(0).encode()),
                                str(value)))
                        want_links.append([entry["label"], "https:" + "/" + "/" + address, "_blank",
                                           "noopener noreferrer"])
                linked += len(want_links)
                if one["links"] != want_links:
                    wrong.append((key, "links", one["links"], want_links))
                want_copies = [[c["column"], not stated(get(c["column"])),
                                get(c["column"]) if stated(get(c["column"])) else None] for c in browser["copies"]]
                off += sum(1 for c in want_copies if c[1])
                if [c[:3] for c in one["copies"]] != want_copies:
                    wrong.append((key, "copies", one["copies"], want_copies))
                if table.get("blocks") and [b[0] for b in one["blocks"]] != table["blocks"]["services"]:
                    wrong.append((key, "blocks", one["blocks"]))
                if not table.get("blocks") and one["blocks"]:
                    wrong.append((key, "blocks", one["blocks"]))
                following = set((table.get("following") or {}).get("columns") or [])
                listed = len(table["columns"]) - (1 if browser["transcripts"] else 0)
                if one["columns"] != listed or one["no_rows"] or len(one["groups"]) < 2:
                    wrong.append((key, "columns", one["columns"], listed, len(following)))
                if browser["transcripts"] and one["transcripts"] is None:
                    wrong.append((key, "transcripts"))
            check(f"8 {tid}: every row opened shows the marks that stand on it with what each means, the links "
                  f"out of the report built from the address of the asset table, the buttons that copy a cell "
                  f"(off where the cell states nothing), every column but the one of every transcript, and the "
                  f"blocks of the services where the table has them",
                  len(got["opened"]) == len(mine["every"]) and not wrong, str(wrong[:2]))
            check(f"8 {tid}: (links are drawn, and a button is off on some row)", linked > 0 and off > 0,
                  f"{linked} {off}")
            if any(entry["blocks"] for entry in browser["links"]):
                check(f"8 {tid}: a link that reads what a service answered is drawn where the service gave the "
                      f"value and nowhere else", with_service > 0 and without_service > 0,
                      f"{with_service} with, {without_service} without")
            first = got["opened"][mine["every"][0]]
            check(f"8 {tid}: a button copies its cell and says it has", bool(first.get("copied")), str(first["copies"]))
            check(f"8 {tid}: Close closes the row", got["closed"] is True)

            # ---- 9-14 -------------------------------------------------------------
            t = got["triage"]
            a, b = mine["rows"][0], mine["rows"][1]
            base = included_in(t["base"])

            def header_says(text, more):
                return included_in(text) == base + more

            tier = None
            if browser["tier"] and table.get("blocks"):
                tier = block_line(table, browser["tier"]["service"], browser["tier"]["label"], row_of[a])
            one = t["included"]

            def lines(final):
                """The rows of the table in its part of the page: [key, the cell that begins with the tier]."""
                return [[k, cells[-1]] for t_id, k, cells in final["rows"] if t_id == tid and len(cells) > 1]
            check(f"9 {tid}: a row included is counted in the table and in the header, and its card says so",
                  one["state"]["counter"].endswith("; 1 included") and one["card"]["included"]
                  and not one["card"]["excluded"] and " rt-in" in one["card"]["classes"]
                  and header_says(one["header"], 1), f"{one['state']['counter']} {one['header']}")
            check(f"9 {tid}: its tier is what the service of the form answered for the row, else empty",
                  one["card"]["tier"] == (tier or ""), f"{one['card']['tier']!r} for {tier!r}")
            check(f"9 {tid}: the final report holds the row, with that tier where there is one",
                  [r[0] for r in lines(one["final"])] == [a] and lines(one["final"])[0][1].startswith(tier or ""), str(lines(one["final"]))[:300])
            rows = lines(t["tier"]["final"])
            check(f"10 {tid}: a tier written on the card is in the final report at once",
                  t["tier"]["card"]["tier"] == "a made-up tier" and [r[0] for r in rows] == [a]
                  and rows[0][1].startswith("a made-up tier"), str(rows)[:300])
            check(f"11 {tid}: unticked, the row is neither included nor excluded and the final report has lost it",
                  t["unticked"]["state"]["counter"].endswith("; 0 included")
                  and not t["unticked"]["card"]["included"] and not t["unticked"]["card"]["excluded"]
                  and lines(t["unticked"]["final"]) == [] and header_says(t["unticked"]["header"], 0),
                  t["unticked"]["state"]["counter"])
            rows = lines(t["again"]["final"])
            check(f"11 {tid}: ticked again, the final report has the row again, with the tier the reader wrote",
                  t["again"]["card"]["tier"] == "a made-up tier" and [r[0] for r in rows] == [a]
                  and rows[0][1].startswith("a made-up tier"), str(rows)[:300])
            one = t["excluded"]
            check(f"12 {tid}: a row excluded is counted beside the included rows, not among them; the place to "
                  f"write the reason is ready",
                  one["state"]["excluded"] == filled(labels["excluded_count"], {"n": 1})
                  and one["state"]["counter"].endswith("; 1 included") and one["card"]["excluded"]
                  and not one["card"]["included"] and " vb-out" in one["card"]["classes"]
                  and "vb-reason" in t["focus"] and header_says(one["header"], 1),
                  f"{one['state']['excluded']} {one['state']['counter']} {t['focus']}")
            check(f"12 {tid}: the final report holds the included row and not the excluded one",
                  [r[0] for r in lines(one["final"])] == [a], str(lines(one["final"]))[:300])
            check(f"13 {tid}: the excluded row, included, is no longer excluded",
                  t["excluded_included"]["card"]["included"] and not t["excluded_included"]["card"]["excluded"]
                  and t["excluded_included"]["state"]["excluded"] == ""
                  and t["excluded_included"]["state"]["counter"].endswith("; 2 included"),
                  t["excluded_included"]["state"]["counter"])
            check(f"13 {tid}: the included row, excluded, is no longer included",
                  t["included_excluded"]["card"]["excluded"] and not t["included_excluded"]["card"]["included"]
                  and t["included_excluded"]["state"]["counter"].endswith("; 1 included"),
                  t["included_excluded"]["state"]["counter"])
            check(f"13 {tid}: its button pressed once more, it is neither; excluded anew, its reason starts empty",
                  not t["neither"]["card"]["excluded"] and not t["neither"]["card"]["included"]
                  and t["neither"]["state"]["excluded"] == ""
                  and t["excluded_again"]["excluded"] and t["excluded_again"]["reason"] == "",
                  str(t["excluded_again"]["reason"]))
            name = mine["ticks"][0]
            value = got["ticks"][name]["value"]
            under = keys_of(table, dict(start_filters, **unticked(table, name, [value])), start_sort)
            want_in = sorted(set(under) | {b})
            check(f"14 {tid}: Include all shown includes the rows shown under the filter, and no other; a row "
                  f"that was excluded and is shown is then included",
                  sorted(t["all_shown"]["keys"]) == want_in
                  and t["all_shown"]["out"] == ([] if a in under else [a]),
                  f"{len(t['all_shown']['keys'])} for {len(want_in)}; {t['all_shown']['out']}")
            check(f"14 {tid}: Clear included leaves none included; the excluded rows stay",
                  t["cleared"]["state"]["counter"].endswith("; 0 included")
                  and t["cleared"]["out"] == t["all_shown"]["out"], str(t["cleared"]["out"]))
            one, (before, elsewhere) = t["clear_all"], t["before_clear"]
            check(f"14 {tid}: (before Clear all triage the tab holds an included row, an excluded one and tiers)",
                  all(n > 0 for n in before), str(before))
            check(f"14 {tid}: Clear all triage asks once, with the numbers, then no row of the tab is included or "
                  f"excluded and no reason and no tier is left; the button is off, the rows shown stay",
                  len(one["asked"]) == 1 and one["asked"][0].startswith(labels["clear_triage_sure"].split("{")[0])
                  and str(before[0]) in one["asked"][0] and str(before[1]) in one["asked"][0]
                  and one["held"] == [0, 0, 0] and one["off"] is True
                  and one["state"]["counter"].endswith("; 0 included")
                  and one["state"]["excluded"] == ""
                  and one["state"]["total"] == len(mine["rows"]), str(one)[:400])
            check(f"14 {tid}: what the other tabs hold stays", one["others"] == elsewhere == 1,
                  f"{one['others']} for {elsewhere}")

        # ---- the introductions -------------------------------------------------------
        link = manifest["labels"]["how"]
        wrong = [e["id"] for e in seen["introductions"]
                 if (e["was"], e["now"], e["again"], e["link"]) != (True, False, True, link)]
        check("what a table is and how it is read stands behind one link: closed at the start, opened and closed "
              "by it", not wrong and len(seen["introductions"]) > 10, "; ".join(wrong))
        about = {t["id"]: [t[k] for k in ("about", "how_to_read") if t.get(k)] for t in manifest["tables"]}
        wrong = [e["id"] for e in seen["introductions"] if e["texts"] != about[e["id"]]]
        check("behind it stand the words of the asset table", not wrong
              and any(len(e["texts"]) == 2 for e in seen["introductions"]), "; ".join(wrong))

        # ---- 15 ---------------------------------------------------------------------
        saved = out.with_name("saved.selection.json")
        check("15 the selection is saved", saved.is_file())
        selection = final_report.read_selection(saved, manifest["case"]) if saved.is_file() else None
        if selection:
            model = final_report.final_model(manifest, report, selection)
            by_table = {s["table"]: s for s in model["sections"]}
            for table in shown:
                tid, form = table["id"], table["form"]
                mine = next(p for p in plan["browsers"] if p["id"] == tid)
                a, b, c = mine["rows"][:3]
                section = by_table.get(tid) or {"rows": [], "excluded": []}
                check(f"15 {tid}: the saved file holds the included rows, the excluded row with its reason and "
                      f"the tier the reader wrote",
                      sorted(e["key"] for e in selection["tables"].get(tid, [])) == sorted([a, c])
                      and [(e["key"], e["reason"]) for e in selection.get("excluded", {}).get(tid, [])]
                      == [(b, "a made-up reason <b>")]
                      and selection.get("tiers", {}).get(tid, {}).get(a) == "a made-up tier",
                      json.dumps(selection.get("excluded", {}).get(tid))[:200])
                check(f"15 {tid}: read back by the command line: two rows, one of them with that tier, and one "
                      f"excluded row",
                      sorted(r["key"] for r in section["rows"]) == sorted([a, c])
                      and [r.get("tier") for r in section["rows"] if r["key"] == a] == ["a made-up tier"]
                      and [r["key"] for r in section.get("excluded") or []] == [b])
                listed = next((t for t in seen["record"]["excluded"] if t["table"] == tid), {"headings": [], "rows": []})
                check(f"15 {tid}: the tab Files lists the excluded row under the headings of the form, with the reason as text",
                      listed["headings"] == [c["heading"] for c in form["cells"]["excluded"]]
                      and listed["rows"] == [[b, "a made-up reason <b>"]] and f"{table['title']} (1)" in seen["record"]["titles"], str(listed)[:300])
                said = [text for t_id, text in seen["record"]["filters"] if t_id == tid]
                line = " · ".join(section.get("view") or [])
                check(f"15 {tid}: and the values that are in force, once", len(said) == 1 and said[0].startswith(line), f"{said} for {line}")
            done = subprocess.run(
                [sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(report),
                 "--selection", str(saved), "--out", str(tmp / "final.html"), "--strict"],
                capture_output=True, text=True)
            check("15 the command line writes the final report from the saved file", done.returncode == 0,
                  done.stderr[-300:])
            if done.returncode == 0:
                text = (tmp / "final.html").read_text()
                told = final_report_page.read(text)
                check("15 the page of the command line is that of the browser", all(told[k] == seen["final"][k] for k in told), [k for k in told if told[k] != seen["final"][k]])
                check("15 with no excluded row and no reason", "a made-up reason" not in text and text.count("a made-up tier") >= len(shown))

        # ---- 16 ---------------------------------------------------------------------
        for table in shown:
            tid = table["id"]
            mine = next(p for p in plan["browsers"] if p["id"] == tid)
            a, b, c = mine["rows"][:3]
            before, after = seen["tables"][tid]["triage"]["kept"], seen["again"][tid]

            def states(cards, keys=(a, b, c)):
                return [[cards[k]["included"], cards[k]["excluded"], cards[k]["tier"], cards[k]["reason"]]
                        for k in keys if k in cards]

            check(f"16 {tid}: opened again, the included rows, the excluded row, the tier and the reason are kept",
                  states(after["cards"]) == states(before["cards"])
                  and states(after["cards"])[:2] == [[True, False, "a made-up tier", None],
                                                     [False, True, None, "a made-up reason <b>"]]
                  and after["state"]["counter"] == before["state"]["counter"]
                  and after["state"]["excluded"] == before["state"]["excluded"],
                  f"{states(after['cards'])} for {states(before['cards'])}")
        check("16 and the header counts the included rows of every table",
              seen["again_header"] == seen["header"] and included_in(seen["header"]) == 2 * len(shown),
              f"{seen['again_header']} {seen['header']}")

        # ---- 17 ---------------------------------------------------------------------
        got, times = seen["large"], seen["large"]["times"]

        def count(filters):
            return len(rows_of(big, dict(big["default_filters"], **filters), [], big_cells))

        check(f"17 opened: {MANY:,} rows, and the counter says so",
              got["start"]["total"] == count({}) and big["rows"] == MANY
              and got["start"]["counter"] == f"showing {count({}):,} of {MANY:,} rows; 0 included",
              got["start"]["counter"])
        tick_filter = {big_tick["column"]: dict({"kind": "not_in", "values": [got["value"]]},
                                                **({"split": big_tick["split"]} if big_tick.get("split") else {}))}
        check("17 a value unticked: the rows the table says",
              got["ticked"]["total"] == count(tick_filter) and 0 < got["ticked"]["total"] < MANY,
              f"{got['ticked']['total']} for {count(tick_filter)}")
        text_filter = {big_text["column"]: {"kind": "contains", "text": plan["large"]["text"][1]}}
        check("17 a text typed: the rows the table says",
              got["text"]["total"] == count(text_filter) and 0 < got["text"]["total"] < MANY,
              f"{got['text']['total']} for {count(text_filter)}")
        number_filter = {big_number["column"]: table_view.bound(big_number, float(plan["large"]["number"][1]))}
        check("17 a number typed: the rows the table says",
              got["number"]["total"] == count(number_filter) and 0 < got["number"]["total"] < MANY,
              f"{got['number']['total']} for {count(number_filter)}")
        order = rows_of(big, big["default_filters"], big_sort, big_cells)
        ends = [key_of(big, order[0], big_cells), key_of(big, order[-1], big_cells)]
        check("17 a sort chosen: the first and the last row are those the same sort gives in Python",
              got["sorted"]["ends"] == ends and got["sorted"]["drawn"][:1] == ends[:1], f"{got['sorted']['ends']} {ends}")
        check("17 the last row is reached with the End key, and its card is drawn whole",
              got["end"]["drawn"][-1:] == ends[1:] and abs(got["end_cards"][-1]["height"] - LINE) <= 0.5,
              str(got["end"]["drawn"][-2:]))
        check("17 only the lines in view are in the page",
              0 < got["in_page"] < 60 and len(got["start"]["drawn"]) < 60, str(got["in_page"]))
        check("17 the wheel moves by what it was turned, three lines, not by a share of the whole table",
              got["wheel"][0] == 0 and abs(got["wheel"][1] - 3 * LINE) < 1, str(got["wheel"][:2]))
        check("17 a page down moves by less than the height of the list, so that a card stays in view",
              0 < got["page_down"][0] - got["wheel"][1] <= got["page_down"][1], str(got["page_down"]))
        opened_row = next(r for r in range(big["rows"]) if key_of(big, r, big_cells) == got["opened"]["key"])
        held = {n: big_cells[n][opened_row] for n in needed}
        check("17 a row opened: its columns come from its piece of rows, and are the cells of the row",
              not got["opened"]["no_rows"] and got["opened"]["columns"] >= len(big["columns"]) - 1
              and all(got["opened_cells"].get(n) == held[n] for n in needed),
              str([n for n in needed if got["opened_cells"].get(n) != held[n]][:3]))
        check("17 a row of it is included like any other",
              included_in(got["included"][0]) == 1 and got["included"][1].endswith("; 1 included"), str(got["included"]))
        slow = {name: seconds for name, seconds in times.items() if seconds > SLOW}
        check(f"17 no step of the reader takes longer than {SLOW:g} s", not slow, str(slow))
        print(f"  times on {MANY:,} rows (s): the report built {build_seconds:.1f}; "
              + "; ".join(f"{name} {seconds:.2f}" for name, seconds in times.items())
              + f"; lines in the page {got['in_page']}")

        # ---- 18 ---------------------------------------------------------------------
        check("18 nothing is asked of any host", seen["outside"] == [], str(seen["outside"][:3]))
        check("18 no error and no warning in the page", seen["errors"] == [], str(seen["errors"][:3]))
    return stop()


def stop():
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    print(f"test_report_browser_variants: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
