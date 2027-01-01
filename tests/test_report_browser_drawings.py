#!/usr/bin/env python3
"""
test_report_browser_drawings.py

Opens the constructed example of a case report in a browser without a screen,
at 1440 by 820 points, and goes through the layout and the drawings as a
reader does. What a drawing must hold is read here from the tables and the
drawing files of the report (data/, data/drawing/).

The report is the one of tests/constructed_case/constructed_case.zip: a made
up report that no patient ever was (tools/make_report_example.py). No report
of a patient is ever opened by this test.

The page at 1440 by 820
-----------------------
  1. the tabs                               in one row, in the order of
                                            assets/report_tabs.tsv; no side
                                            menu
  2. every table of every part              one line of controls; the first
                                            row of the first table on the
                                            first screen (the changes stand
                                            under the genome)
  3. the columns that hold the result       the first columns of a table, in
                                            view without scrolling sideways
The Case tab
------------
  4. the cards                              six rows at the most, then the
                                            number of the others, which opens
                                            the tab
  5. a tick on a card                       is the tick of the table
The four levels of copy number
------------------------------
  6. the genome                             a line for every segment of the
                                            hypothesis, an arc for every
                                            event between chromosomes, a
                                            name for every change
  7. a chromosome, by a click               its name; one row for each arm;
                                            an arm without data says so; a
                                            mark for every region of the
                                            panel; the ends of the events
                                            open the event; Previous, Next
  8. a gene, by a click                     every exon by its number on the
                                            transcript, a median for every
                                            exon with bins, the brackets of
                                            its segments and duplications;
                                            the run-mates on hover only; the
                                            true scale names its reference; a
                                            gene of one exon, a gene on X, a
                                            region without a gene
  9. an exon, by a click                    its number, place, size, depth,
                                            log2; a second click takes it away
 10. another hypothesis                     all levels are of it, the same
                                            menu on the Case tab as well
The events
----------
 11. the first event                        is open at the start
 12. one event of each kind, by its row     drawn as its model says: break
                                            points, derivative chromosomes,
                                            hollow exons, both states of an
                                            inversion, the reciprocal
                                            junction; no transcript is joined
                                            at an element; nothing is joined
                                            where the orientation is not
                                            settled, and the reason stands
 13. the circle                             one arc for every event of the
                                            view; it follows the filters; a
                                            click on an arc opens the event
The switches
------------
 14. every kind of drawing                  starts at Exclude; the same
                                            drawing on two tabs has one
                                            switch; a tick leaves it alone
 15. switched on, with a caption            the button in the head counts
                                            both; the saved file holds the
                                            drawing and its caption
 16. the final report                       each drawing under its finding,
                                            the genome under the hypothesis,
                                            the others in a section of their
                                            own in the order of the tabs;
                                            vector graphics, none wider than
                                            A4 or higher than a page
 17. the command line                       prints the same drawings at the
                                            same places
 18. switched off                           no trace, in the page and from
                                            the command line
 19. opened again; the file loaded          switches and captions are back
 20. a file saved before there were         loads; every switch at Exclude
     switches
 21. another hypothesis                     an included genome names it
 22. nothing is asked of any host           and no error of the page
The corrections
---------------
 23. a gene with a change inside            its finding is that change, by
                                            its name, and never the neutral
                                            region; the change is marked on
                                            the chromosome
 24. changes with a junction at both edges  a button each under the genome, six
                                            at the most, then "All N"; those beside
                                            a gene and those at a known place are a
                                            count each, which opens the table with
                                            just these rows
 25. a tick, an exclusion in a table        shows at once in the panel below,
                                            and the other way round
 26. an event without a dictionary name     is named from itself, in the table,
                                            on the card, over the genome, in
                                            print; the arcs carry their names
 27. the printed events                     begin with the event; no IGV and no
                                            Flag column
 28. the chromosome without data            opens and says why
 29. 1280 and 1440 points                   no column of a table of findings is
                                            out of view, no name is cut; any
                                            other table says how many columns
                                            lie to the right
 30. a lesion a classifier has no class for stands beside its result: on the
                                            card, on the tab, in print

The browser lives in an environment of its own (docs/REPORT_TESTS.md):
REPORT_TEST_ENV, default the environment on the laboratory's server. Without it
this test fails and says so.
"""

import collections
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
WIDE, HIGH = 1440, 820
A4 = 190 / 25.4 * 96       # the width of a printed A4 page less 10 mm on each side, in px
PAGE = 277 / 25.4 * 96     # and its height less 10 mm above and below
EVENTS, REPEATS, HYP = "rearrangement_events", "duplication_rows", "cn_hypotheses"
ALONE = "one_allele"

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])


# --------------------------------------------------------------------------
# in the browser: run by the Python of the test environment
# --------------------------------------------------------------------------

TABLES = """() => Array.from(document.querySelectorAll('.cr-tab:not([hidden]) > .cr-part:not([hidden]) .rt[data-table]')).map((r, i) => {
  const line = r.querySelector('.cr-line'), first = r.querySelector('tbody tr[data-key]');
  const box = r.querySelector('.rt-scroll, .ev-scroll'), edge = box ? box.getBoundingClientRect() : null;
  const heads = Array.from(r.querySelectorAll('thead th')).map(h => [h.getAttribute('data-column') || h.textContent, h.getBoundingClientRect()]);
  return { table: r.dataset.table, at: i, line: line ? line.getBoundingClientRect().height : null,
           first: first ? first.getBoundingClientRect().top + window.scrollY : null,
           heads: heads.map(h => [h[0], !!edge && h[1].left >= edge.left - 1 && h[1].right <= Math.min(edge.right, window.innerWidth) + 1]) };
})"""

SVG = """(q) => {
  const s = document.querySelector(q);
  if (!s) { return null; }
  const all = (n, a) => Array.from(s.querySelectorAll(n)).map(e => e.getAttribute(a));
  return { drawing: s.dataset.drawing, kind: s.dataset.kind || null, settled: s.dataset.settled || null, chosen: s.dataset.chosen || null,
           event: s.dataset.event || null, chrom: s.dataset.chrom || null, gene: s.dataset.gene || null, events: s.dataset.events || null,
           segments: Number((s.querySelector('[data-lines="predicted"]') || {dataset: {}}).dataset.segments || 0), copies: all('[data-marks]', 'data-copies'),
           changes: all('[data-go^="change:"]', 'data-go').map(x => x.slice(7)), levels: all('[data-level-line]', 'data-level-line'), arcs: all('path[data-arc]', 'data-arc'),
           ends: all('[data-end]', 'data-end'), regions: all('[data-region]', 'data-region'), chroms: all('[data-go^="chrom:"]', 'data-go'),
           exons: all('[data-go^="exon:"]', 'data-go'), exon_medians: all('[data-exon-median]', 'data-exon-median'),
           brackets: all('[data-bracket]', 'data-bracket'), breaks: all('[data-break], [data-place]', 'data-break').length, pieces: all('[data-piece]', 'data-piece'),
           looks: Array.from(s.querySelectorAll('[data-look]')).map(e => [e.dataset.exon, e.dataset.look]), junctions: all('[data-junction]', 'data-junction').length,
           turned: all('[data-turned]', 'data-turned'), rings: all('[data-ring]', 'data-ring').length, joined: all('[data-part="joined"]', 'data-part').length,
           frame: all('[data-frame]', 'data-frame'), genes: all('[data-gene]', 'data-gene'),
           words: Array.from(s.querySelectorAll('text')).map(t => t.textContent).join(' | '),
           titles: Array.from(s.querySelectorAll('title')).map(t => t.textContent).join(' | ') };
}"""

FINAL = """() => {
  const body = document.getElementById('final-body');
  return { drawings: Array.from(body.querySelectorAll('.fr-drawing')).map(f => {
             const svg = Array.from(f.querySelectorAll('svg')).map(s => s.getBoundingClientRect());
             return { id: f.dataset.drawingOf, under: f.closest('.fr-part').dataset.part,
                      svg: svg.length, images: f.querySelectorAll('img, canvas').length, width: Math.max(...svg.map(r => r.width)),
                      height: f.getBoundingClientRect().height, cut: getComputedStyle(f).breakInside, words: f.querySelector('figcaption').textContent }; }),
           events: Array.from(body.querySelectorAll('[data-part="rearrangements"] tr[data-table][data-key]')).map(r => r.dataset.key),
           arcs: Array.from(body.querySelectorAll('[data-part="arc-name"]')).map(t => t.textContent),
           count: body.dataset.drawings, pictures: body.querySelectorAll('.fr-part svg, .fr-part img, .fr-part canvas, .fr-part figure').length };
}"""

SWITCHES = """() => Array.from(document.querySelectorAll('[data-switch]')).map(b => [b.dataset.switch,
  b.querySelector('[data-act="drawing-yes"]').getAttribute('aria-pressed'), b.querySelector('.cr-caption').value, b.closest('.cr-tab').dataset.tab])"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright

    report = Path(report).resolve()
    plan = json.loads(os.environ["REPORT_PLAN"])
    seen = {"errors": [], "outside": [], "parts": {}, "events": {}, "genes": {}, "on": {}}
    out_dir = Path(out_json).parent

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        def opened(ctx):
            page = ctx.new_page()
            page.on("console", lambda m: seen["errors"].append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e: seen["errors"].append(f"pageerror: {e}"))
            page.on("dialog", lambda d: d.accept())
            page.goto(report.as_uri() + "/index.html")
            page.wait_for_function("() => window.REPORT_PAGE")
            page.wait_for_timeout(600)
            return page

        def context():
            ctx = browser.new_context(viewport={"width": WIDE, "height": HIGH}, accept_downloads=True)
            ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
            return ctx

        ctx = context()
        page = opened(ctx)

        def tab(name, part=None):
            page.click(f'.cr-tablink[data-tab="{name}"]')
            if part:
                page.click(f'.cr-tab[data-tab="{name}"] .cr-parts [data-part="{part}"]')
            page.wait_for_timeout(350)

        def panel(name, where, rest=""):
            return f'.cr-tab[data-tab="{where}"] .cr-panel[data-panel="{name}"] {rest}'.strip()

        def svg(name, where="copy_number", nth=0):
            q = panel(name, where, "svg.dr")
            page.evaluate("([q, n]) => { document.querySelectorAll('[data-test]').forEach(e => e.removeAttribute('data-test')); "
                          "const e = document.querySelectorAll(q)[n]; if (e) { e.setAttribute('data-test', '1'); } }", [q, nth])
            return page.evaluate(SVG, '[data-test="1"]')

        def click_in(q):
            """A click on what is drawn, where a pointer can hit it."""
            page.evaluate("(q) => { document.querySelector(q).scrollIntoView({ block: 'center', behavior: 'instant' }); }", q)
            page.wait_for_timeout(100)
            at = page.evaluate("""(q) => {
              for (const g of document.querySelectorAll(q)) {
                const shapes = [g].concat(Array.from(g.querySelectorAll('*')));
                for (const s of shapes) {
                  if (s.tagName === 'title') { continue; }
                  const r = s.getBoundingClientRect(), points = [[r.left + r.width / 2, r.top + r.height / 2]];
                  if (s.getPointAtLength && s.getTotalLength) {
                    const m = s.getScreenCTM(), n = s.getTotalLength();
                    [0.5, 0.35, 0.65, 0.2, 0.8].forEach(f => { const p = s.getPointAtLength(n * f); points.push([p.x * m.a + p.y * m.c + m.e, p.x * m.b + p.y * m.d + m.f]); });
                  }
                  for (const p of points) {
                    const hit = document.elementFromPoint(p[0], p[1]);
                    if (hit && hit.closest('[data-go]') === g) { return p; }
                  }
                }
              }
              return null; }""", q)
            if at is None:
                return False
            page.mouse.click(at[0], at[1])
            page.wait_for_timeout(450)
            return True

        def header():
            return page.inner_text("#final-open")

        def final(on=None, large=False):
            on = on or page
            on.click("#final-open")
            on.wait_for_selector("#final-body[data-drawings]", state="attached")
            on.wait_for_timeout(300)
            if large:           # page 1 holds the rearrangements: the large circle is brought back by its button
                on.click("#final-big")
                on.wait_for_timeout(500)
            on.emulate_media(media="print")
            seen_size = on.viewport_size
            on.set_viewport_size({"width": 718, "height": 1000})
            got = on.evaluate(FINAL)
            on.emulate_media(media="screen")
            on.set_viewport_size(seen_size)
            on.click("#final-close")
            return got

        def save(name):
            with page.expect_download() as download:
                page.click("#selection-save")
            download.value.save_as(str(out_dir / name))

        # ---- 1-3 -----------------------------------------------------------------
        seen["tabs"] = page.eval_on_selector_all(".cr-tablink[data-tab]", "els => els.map(e => [e.dataset.tab, e.getBoundingClientRect().top])")
        for name, parts in plan["tabs"]:
            for part in parts:
                page.evaluate("([t, p]) => { REPORT_PAGE.showTab(t, p); window.scrollTo(0, 0); }", [name, part])
                page.wait_for_timeout(500)
                seen["parts"][f"{name}/{part}"] = page.evaluate(TABLES)

            page.evaluate("([t, p]) => { REPORT_PAGE.showTab(t, p); }", [name, parts[0]])

        # ---- 4, 5 ----------------------------------------------------------------
        tab("case")
        seen["cards"] = page.evaluate("""() => Array.from(document.querySelectorAll('[data-card-of]')).map(c => [c.dataset.cardOf,
          Array.from(c.querySelectorAll('tbody tr')).map(r => r.dataset.key), (c.querySelector('[data-act="more-rows"]') || {}).textContent || null])""")
        more = next(c for c in seen["cards"] if c[2])
        page.check(f'[data-card-of="{more[0]}"] tbody tr >> nth=1 >> input')
        page.wait_for_timeout(300)
        page.click(f'[data-card-of="{more[0]}"] [data-act="more-rows"]')
        page.wait_for_timeout(500)
        seen["more"] = {"table": more[0], "key": more[1][1], "tab": page.eval_on_selector(".cr-tab:not([hidden])", "e => e.dataset.tab"),
                        "ticked": page.eval_on_selector_all(f'.rt[data-table="{more[0]}"] tr[data-key]', "els => els.filter(e => e.querySelector('input[type=checkbox]') "
                                                            "&& e.querySelector('input[type=checkbox]').checked).map(e => e.dataset.key)")}
        page.uncheck(f'.rt[data-table="{more[0]}"] tr[data-key="{more[1][1]}"] input[type=checkbox]')
        tab("case")
        seen["more"]["unticked"] = page.is_checked(f'[data-card-of="{more[0]}"] tbody tr >> nth=1 >> input')

        # ---- 14: before anything is switched on -----------------------------------
        seen["switches_case"] = page.evaluate(SWITCHES)

        # ---- 6 ---------------------------------------------------------------------
        seen["genome_case"] = svg("genome", "case")
        tab("copy_number")
        seen["genome"] = svg("genome")
        seen["change_opened"] = {}
        for change in plan["changes"]:
            click_in(panel("genome", "copy_number", f'[data-go="change:{change["name"]}"]'))
            seen["change_opened"][change["name"]] = page.get_attribute(panel("chromosome", "copy_number", "h3"), "data-chrom")

        # ---- 7 ---------------------------------------------------------------------
        seen["clicked"] = {}
        for name in plan["chroms"]:
            hit = click_in(panel("genome", "copy_number", f'[data-go="chrom:{name}"]'))
            seen["clicked"][name] = {"hit": hit, "shown": page.get_attribute(panel("chromosome", "copy_number", "h3"), "data-chrom"), "svg": svg("chromosome"),
              "arms": page.eval_on_selector_all(panel("chromosome", "copy_number", "tr[data-arm]"), "els => els.map(e => [e.dataset.arm, Array.from(e.children).map(c => c.textContent)])"),
              "genes": page.eval_on_selector_all(panel("chromosome", "copy_number", ".cr-genes [data-region]"), "els => els.map(e => [e.dataset.region, e.dataset.state])"),
              "alone": page.eval_on_selector_all(panel("chromosome", "copy_number", "svg.dr [data-one-allele]"), "els => els.map(e => e.dataset.oneAllele)")}
        at = page.locator(panel("chromosome", "copy_number", "svg.dr")).bounding_box()
        page.mouse.move(at["x"] + at["width"] * 0.6, at["y"] + at["height"] * 0.3)
        page.wait_for_timeout(100)
        seen["readout"] = page.inner_text(panel("chromosome", "copy_number", ".cr-readout"))
        steps = [page.get_attribute(panel("chromosome", "copy_number", "h3"), "data-chrom")]
        for act in ("next", "previous", "previous"):
            page.click(panel("chromosome", "copy_number", f'[data-act="{act}"]'))
            page.wait_for_timeout(400)
            steps.append(page.get_attribute(panel("chromosome", "copy_number", "h3"), "data-chrom"))
        seen["steps"] = steps
        page.evaluate("(c) => REPORT_PAGE.panels.openChromosome(c, false)", plan["lone"][0])
        page.wait_for_timeout(500)
        hit = click_in(panel("chromosome", "copy_number", f'[data-go="event:{plan["lone"][1]}"]'))
        seen["end"] = [hit, page.eval_on_selector(".cr-tab:not([hidden])", "e => e.dataset.tab"), page.get_attribute(panel("event", "rearrangements"), "data-row")]

        # ---- 8, 9 ------------------------------------------------------------------
        for region, name, _why in plan["genes"]:
            page.evaluate("(c) => { REPORT_PAGE.showTab('copy_number'); REPORT_PAGE.panels.openChromosome(c, false); }", name)
            page.wait_for_timeout(500)
            page.click(panel("chromosome", "copy_number", f'.cr-genes [data-region="{region}"]'))
            page.wait_for_timeout(600)
            e = seen["genes"][region] = {"head": page.inner_text(panel("gene", "copy_number", ".cr-line")), "first": svg("gene"), "second": svg("gene", nth=1),
                                         "pressed": page.eval_on_selector_all(panel("chromosome", "copy_number", '.cr-genes [aria-pressed="true"]'), "els => els.map(x => x.dataset.region)")}
            if e["first"] and e["first"]["exons"]:
                n = e["first"]["exons"][len(e["first"]["exons"]) // 2].split(":")[1]
                e["exon"] = [int(n), click_in(panel("gene", "copy_number", f'[data-go="exon:{n}"]')),
                             page.inner_text(panel("gene", "copy_number", ".cr-exon")), page.get_attribute(panel("gene", "copy_number", ".cr-exon"), "data-exon"),
                             page.eval_on_selector_all(panel("gene", "copy_number", '.cr-exon [data-act="igv"]'), "els => els.map(x => x.getAttribute('href'))")]
                click_in(panel("gene", "copy_number", f'[data-go="exon:{n}"]'))
                e["exon"].append(page.get_attribute(panel("gene", "copy_number", ".cr-exon"), "data-exon"))
        region = plan["genes"][0][0]
        page.evaluate("(c) => REPORT_PAGE.panels.openChromosome(c, false)", plan["genes"][0][1])
        page.wait_for_timeout(500)
        seen["gene_on_axis"] = [region, click_in(panel("chromosome", "copy_number", f'svg [data-go="gene:{region}"]')),
                                page.get_attribute(panel("gene", "copy_number", "h3"), "data-gene")]

        # ---- 10 ----------------------------------------------------------------------
        def levels():
            return {"genome": svg("genome"), "chromosome": svg("chromosome"), "menu": page.input_value(panel("genome", "copy_number", '[data-act="hypothesis"]')),
                    "arms": page.eval_on_selector_all(panel("chromosome", "copy_number", "tr[data-arm]"), "els => els.map(e => Array.from(e.children).map(c => c.textContent))"),
                    "karyotype": page.inner_text(panel("genome", "copy_number", "h3")),
                    "rows": page.eval_on_selector_all('.rt[data-table="cn_changes"] tr[data-key]', "els => els.map(e => e.dataset.key)")}
        page.evaluate("(c) => REPORT_PAGE.panels.openChromosome(c, false)", plan["differs"])
        page.wait_for_timeout(500)
        seen["levels"] = [levels()]
        page.select_option(panel("genome", "copy_number", '[data-act="hypothesis"]'), plan["other"])
        page.wait_for_timeout(700)
        seen["levels"].append(levels())
        tab("case")
        seen["case_menu"] = [page.input_value(panel("genome", "case", '[data-act="hypothesis"]')), svg("genome", "case")["chosen"]]
        page.select_option(panel("genome", "case", '[data-act="hypothesis"]'), plan["start"])
        page.wait_for_timeout(500)
        tab("copy_number")
        seen["levels"].append(levels())

        # ---- 23-25, 28 -------------------------------------------------------------
        region, name = plan["inner_neutral"]
        page.evaluate("(c) => REPORT_PAGE.panels.openChromosome(c, false)", name)
        page.wait_for_timeout(500)
        c = seen["corrections"] = {"inner": [region, page.eval_on_selector_all(panel("chromosome", "copy_number", "[data-inner]"), "els => els.map(e => e.dataset.inner)")]}
        page.click(panel("chromosome", "copy_number", f'.cr-genes [data-region="{region}"]'))
        page.wait_for_timeout(600)
        found = panel("gene", "copy_number", ".cr-findings")
        c["finding"] = page.eval_on_selector_all(found + " [data-state-of]", "els => els.map(e => [e.dataset.stateOf, e.dataset.stateKey])")
        c["finding_text"] = page.inner_text(found)
        states = """([t, k]) => { const f = e => e ? [!!(e.querySelector('input[type=checkbox]') || {}).checked, (e.querySelector('[data-act=\"exclude\"]') || {getAttribute: () => null}).getAttribute('aria-pressed')] : null;
          const row = document.querySelector('.rt[data-table="' + t + '"] tr[data-key="' + k + '"]'), p = document.querySelector('.cr-panel:not([data-panel="genes"]) [data-state-of="' + t + '"][data-state-key="' + k + '"]');
          return [f(row), f(p)]; }"""
        c["states"] = []
        for table, key, where in (["cn_changes", plan["inner_key"], "copy_number"], [EVENTS, plan["end"][1], "rearrangements"]):
            if table == EVENTS:
                page.evaluate("([t, k]) => REPORT_PAGE.panels.openEvent(t, k)", [table, key])
                page.wait_for_timeout(600)
            row = f'.rt[data-table="{table}"] tr[data-key={json.dumps(key)}]'
            place = f'.cr-panel:not([data-panel="genes"]) [data-state-of="{table}"][data-state-key={json.dumps(key)}]'
            got = [page.evaluate(states, [table, key])]
            for act in (row + " input[type=checkbox]", place + " input[type=checkbox]", place + ' [data-act="exclude"]', row + ' [data-act="exclude"]'):
                page.click(act)
                page.wait_for_timeout(250)
                got.append(page.evaluate(states, [table, key]))
            c["states"].append([table, got])
        tab("copy_number")
        buttons = panel("genome", "copy_number", "[data-change-in]")
        c["buttons"] = [page.eval_on_selector_all(buttons, "els => els.map(e => e.textContent)")]
        more_inside = page.query_selector(panel("genome", "copy_number", '[data-act="all-changes"]'))
        c["all_words"] = more_inside.inner_text() if more_inside else None
        if more_inside:
            more_inside.click()
            page.wait_for_timeout(500)
            c["buttons"].append(page.eval_on_selector_all(buttons, "els => els.map(e => e.textContent)"))
        c["apart"] = {}
        for tid, where in (("copy_number", "genome"), ("case", "genome")):
            tab(tid)
            c["apart"][tid] = page.eval_on_selector_all(panel(where, tid, "[data-changes-apart]"), "els => els.map(e => [e.getAttribute('data-changes-apart'), e.textContent])")
        c["apart_shows"] = {}
        for show, _words in c["apart"]["copy_number"]:
            tab("copy_number")
            page.click(panel("genome", "copy_number", f'[data-changes-apart="{show}"]'))
            page.wait_for_timeout(600)
            c["apart_shows"][show] = page.evaluate("""() => { const f = window.REPORT_PAGE.frameOf('cn_changes');
              return { keys: Array.from(f.rows).map(r => window.REPORT_PAGE.tables['cn_changes'].key(r)), pressed: Array.from(f.root.querySelectorAll('[data-control="show"] .active')).map(n => n.textContent.trim()), seen: f.root.getClientRects().length > 0 }; }""")
        page.evaluate("() => window.REPORT_PAGE.frameOf('cn_changes').setControl('show', 0)")
        tab("copy_number")
        page.click(buttons + " >> nth=0")
        page.wait_for_timeout(600)
        c["button_opens"] = page.get_attribute(panel("gene", "copy_number", "h3"), "data-gene")
        c["empty_hit"] = click_in(panel("genome", "copy_number", f'[data-go="chrom:{plan["no_data"]}"]'))
        c["empty"] = [page.get_attribute(panel("chromosome", "copy_number", "h3"), "data-chrom"), page.inner_text(panel("chromosome", "copy_number", '[data-status="no data"]'))]
        c["arc_names"] = page.eval_on_selector_all(panel("genome", "copy_number", '[data-part="arc-name"]'), "els => els.map(e => e.textContent)")
        tab("methylation")
        c["gaps"] = page.eval_on_selector_all('.cr-tab[data-tab="methylation"] .cr-gap', "els => els.map(e => [e.dataset.gapOf, e.textContent])")
        tab("case")
        c["gaps_case"] = page.eval_on_selector_all('.cr-tab[data-tab="case"] .cr-gap', "els => els.map(e => [e.dataset.gapOf, e.textContent])")
        c["card_names"] = page.eval_on_selector_all(f'[data-card-of="{EVENTS}"] tbody th', "els => els.map(e => { const own = e.cloneNode(true); own.querySelectorAll('.rt-remark').forEach(x => x.remove()); return own.textContent; })")
        c["card_remarks"] = page.eval_on_selector_all(f'[data-card-of="{EVENTS}"] tbody th', "els => els.map(e => [...e.querySelectorAll('.rt-remark')].map(x => x.textContent))")
        # ---- 29 --------------------------------------------------------------------
        c["widths"] = {}
        for wide in (1280, 1440):
            page.set_viewport_size({"width": wide, "height": HIGH})
            page.wait_for_timeout(300)
            seen_at = c["widths"][str(wide)] = []
            for name_, parts in plan["tabs"]:
                for part in parts:
                    page.evaluate("([t, p]) => { REPORT_PAGE.showTab(t, p); }", [name_, part])
                    page.wait_for_timeout(450)
                    seen_at += page.evaluate("""() => Array.from(document.querySelectorAll('.cr-tab:not([hidden]) > .cr-part:not([hidden]) .rt[data-table]')).filter(r => r.offsetParent).map(r => {
                      const s = r.querySelector('.rt-scroll'), q = r.querySelector('.rt-grid'), e = r.querySelector('.ev-scroll'), t = r.querySelector('.ev-table'), m = r.querySelector('.rt-more-columns');
                      return [r.dataset.table, q && s ? q.offsetWidth - s.clientWidth : t && e ? t.offsetWidth - e.clientWidth : 0,
                              Array.from(r.querySelectorAll('tbody tr[data-key] > :nth-child(2)')).filter(x => x.scrollWidth > x.clientWidth + 1).length, m ? m.textContent : '']; })""")
                page.evaluate("([t, p]) => { REPORT_PAGE.showTab(t, p); }", [name_, parts[0]])
        page.set_viewport_size({"width": WIDE, "height": HIGH})

        # ---- 11-13 -------------------------------------------------------------------
        ctx.close()
        ctx = context()
        page = opened(ctx)
        tab("rearrangements")
        page.wait_for_timeout(500)
        first = f'.rt[data-table="{EVENTS}"] tr.ev-row'
        seen["first_event"] = [page.get_attribute(first + " >> nth=0", "data-key"), page.get_attribute(panel("event", "rearrangements"), "data-row"), svg("event", "rearrangements")]

        def circle():
            return {"svg": svg("circle", "rearrangements"), "rows": page.evaluate(f"() => Array.from(REPORT_PAGE.frames['{EVENTS}'].rows).map(r => REPORT_PAGE.tables['{EVENTS}'].key(r))")}
        seen["circle"] = [circle()]
        page.click(f'.rt[data-table="{EVENTS}"] [data-control="show"] [data-show="{plan["widest"]}"]')
        page.wait_for_timeout(500)
        while page.is_visible(f'.rt[data-table="{EVENTS}"] [data-act="more"]'):
            page.click(f'.rt[data-table="{EVENTS}"] [data-act="more"]')
            page.wait_for_timeout(150)
        for key in plan["events"]:
            page.click(f'.rt[data-table="{EVENTS}"] tr.ev-row[data-key={json.dumps(key)}] td:nth-child(3)')
            page.wait_for_selector(panel("event", "rearrangements") + f'[data-row={json.dumps(key)}]')
            page.wait_for_timeout(120)
            seen["events"][key] = {"svg": svg("event", "rearrangements"), "texts": page.inner_text(panel("event", "rearrangements"))[:3000],
                                   "switch": page.query_selector(panel("event", "rearrangements", "[data-switch]")) is not None}
        page.click(f'.rt[data-table="{EVENTS}"] [data-act="reset"]')
        page.wait_for_timeout(500)
        arc = seen["circle"][0]["svg"]["arcs"]
        seen["arcs"] = arc
        drawn = page.eval_on_selector_all(panel("circle", "rearrangements", '[data-go^="event:"]'), "els => els.map(e => e.dataset.go.slice(6))")
        opened_by = []
        for key in drawn[::-1]:
            if click_in(panel("circle", "rearrangements", f'[data-go={json.dumps("event:" + key)}]')):
                opened_by.append([key, page.get_attribute(panel("event", "rearrangements"), "data-row")])
            if len(opened_by) == 3:
                break
        seen["arc_clicks"] = opened_by
        page.click(f'.rt[data-table="{EVENTS}"] [data-control="show"] [data-show="{plan["narrow"]}"]')
        page.wait_for_timeout(500)
        seen["circle"].append(circle())
        tab("rearrangements", plan["repeat_part"])
        page.wait_for_timeout(500)
        q = f'.cr-tab[data-tab="rearrangements"] .cr-part[data-part="{plan["repeat_part"]}"] .cr-panel[data-panel="event"]'
        page.click(f'.rt[data-table="{REPEATS}"] [data-control="show"] [data-show="{plan["repeats_widest"]}"]')
        page.wait_for_timeout(500)
        for key in plan["repeats"]:
            page.click(f'.rt[data-table="{REPEATS}"] tr.ev-row[data-key={json.dumps(key)}] [data-act="open"]')
            page.wait_for_timeout(500)
            seen["events"][key] = {"svg": page.evaluate(SVG, q + " svg.dr"), "texts": page.inner_text(q)[:3000], "switch": page.query_selector(q + " [data-switch]") is not None}

        # ---- 14-16: the switches --------------------------------------------------------
        ctx.close()
        ctx = context()
        page = opened(ctx)
        started = []

        def switch(name, act="drawing-yes"):
            page.click(f'.cr-tab:not([hidden]) .cr-part:not([hidden]) [data-switch={json.dumps(name)}] [data-act="{act}"]')
            page.wait_for_timeout(120)

        def reach(name):
            """The drawing as a reader reaches it."""
            kind, _, rest = name.partition(":")
            if kind == "genome":
                tab("copy_number")
            elif kind == "circle":
                tab("rearrangements", plan["event_part"])
            elif kind == "chromosome":
                page.evaluate("(c) => { REPORT_PAGE.showTab('copy_number'); REPORT_PAGE.panels.openChromosome(c, true); }", rest)
            elif kind == "gene":
                page.evaluate("(r) => { REPORT_PAGE.showTab('copy_number'); REPORT_PAGE.panels.openGene(r, null, true); }", rest.split("|")[0])
            elif kind == "event":
                page.evaluate("([t, k]) => REPORT_PAGE.panels.openEvent(t, k)", rest.split("|", 1))
            else:
                page.evaluate("([t, p]) => REPORT_PAGE.showTab(t, p)", plan["chart_part"])
            page.wait_for_timeout(700)

        for name in plan["switches"]:
            reach(name)
            started += [s for s in page.evaluate(SWITCHES) if s[0] == name]
        seen["start_switches"] = started
        seen["head"] = [header()]
        for table, key in plan["ticks"]:
            page.evaluate("(id) => { REPORT_PAGE.showTable(id); }", table)
            page.wait_for_timeout(400)
            page.check(f'.rt[data-table="{table}"] tr[data-key={json.dumps(key)}] input[type=checkbox] >> nth=0')
            page.wait_for_timeout(200)
        seen["head"].append(header())
        seen["after_ticks"] = page.evaluate(SWITCHES)
        seen["final_ticks"] = final()
        for name in plan["switches"]:
            reach(name)
            switch(name)
            page.fill(f'.cr-tab:not([hidden]) .cr-part:not([hidden]) [data-switch={json.dumps(name)}] .cr-caption', plan["captions"].get(name, ""))
        seen["head"].append(header())
        tab("case")
        page.wait_for_timeout(400)
        seen["both_tabs"] = [s for s in page.evaluate(SWITCHES) if s[0] == "genome"]
        seen["final_on"] = final(large=True)
        save("drawings.selection.json")
        page.evaluate("() => { document.getElementById('final-open').click(); }")
        page.wait_for_timeout(500)
        page.pdf(path=str(out_dir / "final.pdf"), format="A4", prefer_css_page_size=True)
        page.click("#final-close")
        # opened again
        page.reload()
        page.wait_for_function("() => window.REPORT_PAGE")
        page.wait_for_timeout(600)
        seen["head"].append(header())
        seen["reloaded"] = [s for s in page.evaluate(SWITCHES) if s[0] == "genome"]
        seen["final_reloaded"] = final()
        # another hypothesis: the genome is of it
        page.select_option(panel("genome", "case", '[data-act="hypothesis"]'), plan["other"])
        page.wait_for_timeout(700)
        seen["final_other"] = final()
        page.select_option(panel("genome", "case", '[data-act="hypothesis"]'), plan["start"])
        page.wait_for_timeout(700)
        # each switched off
        for name in plan["switches"]:
            reach(name)
            switch(name, "drawing-no")
        seen["head"].append(header())
        seen["final_off"] = final()
        save("without.selection.json")
        # the file loaded into a page that knows nothing
        ctx.close()
        ctx = context()
        page = opened(ctx)
        page.set_input_files("#selection-load", str(out_dir / "drawings.selection.json"))
        page.wait_for_timeout(800)
        seen["head"].append(header())
        seen["loaded"] = [s for s in page.evaluate(SWITCHES) if s[0] == "genome"]
        seen["final_loaded"] = final()
        # a file from before there were switches
        old = json.loads((out_dir / "drawings.selection.json").read_text())
        old.pop("drawings")
        (out_dir / "old.selection.json").write_text(json.dumps(old))
        page.set_input_files("#selection-load", str(out_dir / "old.selection.json"))
        page.wait_for_timeout(800)
        seen["head"].append(header())
        seen["old"] = page.evaluate(SWITCHES)
        seen["final_old"] = final()
        browser.close()
    Path(out_json).write_text(json.dumps(seen, indent=1))
    return 0


# --------------------------------------------------------------------------
# the test
# --------------------------------------------------------------------------

def called(path):
    """The value a file of the drawings hands to the page."""
    text = path.read_text()
    return json.loads(text[text.index(",") + 1:text.rindex(")")])


def stop():
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1


# The columns that hold the result of a table, first and in view (layout, L3c).
RESULT = {
    "pharmacogenomics": ["entry", "diplotype", "phenotype", "drug_class", "reporting_class"],
    "cn_changes": ["change", "size", "copies", "major_minor", "cells", "allele_share", "junction"],
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2])
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)",
          python.is_file() and (env_dir / "browsers").is_dir(), str(env_dir))
    check("the constructed example is there", ZIP.is_file(), str(ZIP))
    if FAILURES:
        return stop()
    sys.path.insert(0, str(BUILDER))
    import column_store
    import final_report
    import table_view

    with tempfile.TemporaryDirectory(prefix="report_browser_drawings_") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            if any(not n.startswith(TOP + "/") or ".." in n.split("/") for n in zf.namelist()):
                raise SystemExit("test_report_browser_drawings: the zip holds a name outside its folder")
            zf.extractall(tmp)
        report = tmp / TOP / "report"
        manifest = final_report.read_manifest(report)
        words, specs = manifest["labels"], {t["id"]: t for t in manifest["tables"]}
        rules, files = manifest["drawings"]["rules"], manifest["drawings"]["files"]

        def cells(table):
            return column_store.read_columns(report / "data", table, specs[table]["files"], specs[table]["rows"])

        def keys(table):
            c = cells(table)
            return ["|".join(c[k][r] for k in specs[table]["key"]) for r in range(specs[table]["rows"])]
        base = called(report / "data" / "drawing" / "base.js")
        index = called(report / "data" / "drawing" / "index.js")
        models = [m for name in files["events"] for m in called(report / "data" / "drawing" / Path(name).name)]
        genes = {c: called(report / "data" / "drawing" / Path(f).name) for c, f in files["genes"].items()}
        model = {(t, k): models[n] for t, held in index.items() for k, n in held.items()}
        start = specs[HYP]["choice"]["start"]
        changes = base["changes"]
        arms, segments = cells("cn_arms"), cells("cn_segments")

        def of(table, name, chrom=None):
            return [r for r in range(len(table["source_label"])) if table["source_label"][r] == name and chrom in (None, table["chrom"][r])]
        other = next(k for k in keys(HYP) if k != start and len({tuple(arms[rules["arm_columns"][0]["column"]][r] for r in of(arms, h)) for h in (start, k)}) == 2)

        def answers(name):
            return {c: [(arms["arms"][r], arms["state_against_expected"][r], arms[rules["arm_columns"][0]["column"]][r]) for r in of(arms, name, c)] for c in arms["chrom"]}
        differs = next(c for c in answers(start) if answers(start)[c] != answers(other)[c])

        # ---- what is clicked, chosen from the report itself ------------------------
        by_place = {r["name"]: r for r in base["regions"]}

        def held(region):
            place = by_place[region]["t2t"]
            return (genes.get(place[0]) or {}).get(region) if place else None
        in_both = [r for r in by_place if held(r) and held(r).get("t2t") and by_place[r]["hg38"]]
        inner, alone = cells("gene_segments"), cells(ALONE)
        # the changes a reader sees first, by their rows and by the regions they lie in
        change_keys, change_cells = keys("cn_changes"), cells("cn_changes")
        first = list(table_view.evaluate(change_cells, {"filters": specs["cn_changes"]["default_filters"], "sort": []}, set(manifest["words"])))
        seen_first = {change_cells["region"][r] for r in first}
        inside = [inner["region"][r] for r in range(len(inner["region"])) if inner["region"][r] in seen_first and inner["region"][r] in in_both]
        repeat = cells(REPEATS)
        exons_of = {r: held(r)["t2t"]["starts"] for r in in_both}
        chosen_genes = [
            [next(r for r in inside if len(exons_of[r]) > 8), "a change inside a gene"],
            [next(r for r in in_both if len(exons_of[r]) == 1), "a gene of one exon"],
            [next(r for r in in_both if by_place[r]["hg38"][0] == "chrX"), "a gene on X"],
            [next(r for r in by_place if by_place[r]["hg38"] and by_place[r]["t2t"] and not held(r)
                  and not any((genes.get(by_place[r]["t2t"][0]) or {}).get(n) for n in r.split(","))), "a region without a gene"]]
        twice = [r for r in inside if inner["call"][inner["region"].index(r)] and r != chosen_genes[0][0]]
        chosen_genes += [[r, "a duplication inside a gene"] for r in twice[:1]]
        kinds = collections.OrderedDict()
        for key, n in index[EVENTS].items():
            m = models[n]
            kinds.setdefault((m["kind"], m["settled"], len(m["junctions"]), bool(m.get("element")), m["why"], bool((m.get("stretch") or {}).get("inside"))), []).append(key)
        some = [k for held_ in kinds.values() for k in held_[-2:]]
        ev = cells(EVENTS)

        def widths(table):
            """The Show buttons of a table of events, and the rows each shows."""
            one = next(c for c in specs[table]["form"]["controls"] if c["kind"] == "show")
            return one, [len(list(table_view.evaluate(cells(table), {"filters": b["filters"], "sort": []}, set(manifest["words"])))) for b in one["buttons"]]
        show, counted = widths(EVENTS)
        of_repeats = widths(REPEATS)[1]
        starting = next(i for i, b in enumerate(show["buttons"]) if b["start"])
        view = list(table_view.evaluate(ev, {"filters": specs[EVENTS]["default_filters"], "sort": specs[EVENTS]["default_sort"]}, set(manifest["words"])))
        event_keys = keys(EVENTS)
        in_view = [event_keys[r] for r in view]
        hg38 = {c["name"] for c in base["references"]["hg38"]}
        placed = [k for r, k in zip(view, in_view) if ev["side_a_chrom"][r] in hg38 and ev["side_b_chrom"][r] in hg38]
        between = [k for k in placed if ev["side_a_chrom"][event_keys.index(k)] != ev["side_b_chrom"][event_keys.index(k)]]
        part_of = {i[1]: p["id"] for t in manifest["tabs"] for p in t["parts"] for i in p["items"]}
        gene_one = chosen_genes[0][0]
        end_key = placed[0]
        # an end to click on: of an event that is alone on its chromosome. Where ends of two events lie within a pixel, the pointer takes the upper one
        sides = {k: {ev[c][event_keys.index(k)] for c in ("side_a_chrom", "side_b_chrom")} for k in placed}
        lone = next([c, k] for k in placed for c in sorted(sides[k]) if not any(c in sides[o] for o in placed if o != k))
        chart = manifest["charts"]
        gene_row = next(change_keys[r] for r in first if change_cells["region"][r] == gene_one)
        switches = ["genome", "circle", "chromosome:" + changes[start][0]["chrom"], f"gene:{gene_one}|{gene_one}", f"event:{EVENTS}|{end_key}"] + \
            ["chart:" + c["id"] for c in chart if c["status"] == "built"]
        captions = {"genome": "A made-up caption <b>of the genome</b>", f"event:{EVENTS}|{end_key}": "A made-up caption of the event"}
        plan = {"tabs": [[t["id"], [p["id"] for p in t["parts"]]] for t in manifest["tabs"]], "changes": changes[start],
                "chroms": sorted({by_place[r]["hg38"][0] for r, _w in chosen_genes}) + [differs] + [c["name"] for c in base["references"]["hg38"]
                          if not {arms["arms"][r] for r in of(arms, start, c["name"])} >= {"p", "q"}][:1]
                          + sorted(set(alone["chrom"]) - {by_place[r]["hg38"][0] for r, _w in chosen_genes} - {differs}),
                "lone": lone, "end": [ev["side_a_chrom"][event_keys.index(end_key)], end_key], "genes": [[r, by_place[r]["hg38"][0], w] for r, w in chosen_genes],
                "differs": differs, "other": other, "start": start, "events": some, "widest": counted.index(max(counted)),
                "narrow": min((i for i in range(len(counted)) if i != starting), key=lambda i: (counted[i] == 0, counted[i])),
                "event_part": part_of[EVENTS], "repeat_part": part_of[REPEATS], "repeats": list(index[REPEATS])[:2],
                "repeats_widest": of_repeats.index(max(of_repeats)), "switches": switches, "captions": captions,
                "chart_part": [chart[0]["tab"], part_of[chart[0]["id"]]], "ticks": [["cn_changes", gene_row], [EVENTS, end_key]]}
        regions_ = cells("gene_regions")
        inner_row = next(r for r in first if change_cells["region"][r] in in_both
                         and rules["call"][regions_["call"][keys("gene_regions").index(change_cells["region"][r])]] == "unchanged")
        plan.update(inner_neutral=[change_cells["region"][inner_row], by_place[change_cells["region"][inner_row]]["hg38"][0]], inner_key=change_keys[inner_row],
                    no_data=next(c["name"] for c in base["references"]["hg38"] if not of(arms, start, c["name"])))
        out = tmp / "seen.json"
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report), str(out)], capture_output=True, text=True, timeout=1500,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"), REPORT_PLAN=json.dumps(plan)))
        check("the browser ran through every step", done.returncode == 0 and out.is_file(), (done.stdout + done.stderr)[-900:])
        if not out.is_file():
            return stop()
        seen = json.loads(out.read_text())

        # ---- 1-3 -------------------------------------------------------------------
        check("1 the tabs stand in one row, in the order of the asset table", [t for t, _y in seen["tabs"]] == [t["id"] for t in manifest["tabs"]]
              and len({round(y) for _t, y in seen["tabs"]}) == 1, seen["tabs"])
        lines = [f"{where}: {t['table']} {t['line']}" for where, tables in seen["parts"].items() for t in tables if t["line"] and t["line"] > 42]
        check("2 the controls of every table stand on one line", not lines and sum(len(t) for t in seen["parts"].values()) > 10, lines)
        # a part that starts with pictures or figures shows those first; the tab
        # of copy number starts with the drawing of the genome, which is its own answer
        starts = {f"{t['id']}/{p['id']}": p["items"][0][0] for t in manifest["tabs"] for p in t["parts"]}
        low = [f"{where}: {t['table']} at {t['first']}" for where, tables in seen["parts"].items() for t in tables[:1]
               if t["first"] and t["first"] > HIGH - 40 and starts[where] not in ("chart", "block") and (where, t["table"]) != ("copy_number/genome", "cn_changes")]
        check("2 the first row of the first table of every part is on the first screen", not low, low)
        by_table = {t["table"]: t for tables in seen["parts"].values() for t in tables}
        for table in (t for t in specs.values() if t["status"] == "built" and t["id"] in by_table and t["rows"]):
            first = RESULT.get(table["id"])
            if first:
                got = [h for h in by_table[table["id"]]["heads"] if h[0] in first]
                check(f"3 {table['id']}: the columns that hold the result come first, in their order, and are in view",
                      [h[0] for h in got] == first and all(h[1] for h in got), by_table[table["id"]]["heads"][:14])
        for table in ("germline_candidates", "methylation_classifiers", EVENTS):
            heads = by_table[table]["heads"]
            check(f"3 {table}: every column of its starting view is in view", heads and all(h[1] for h in heads), [h for h in heads if not h[1]])

        # ---- 4, 5 --------------------------------------------------------------------
        cards = {c["table"]: c for c in manifest["case_cards"]}
        check("4 the cards of the asset table, each with six rows at the most, the others counted",
              [c[0] for c in seen["cards"]] and {c[0] for c in seen["cards"]} == set(cards) and all(len(c[1]) <= 6 for c in seen["cards"])
              and all(c[2] is None or len(c[1]) == cards[c[0]]["most"] for c in seen["cards"]) and any(c[2] for c in seen["cards"]), seen["cards"])
        card = next(c for c in seen["cards"] if c[0] == EVENTS)
        check("4 the card of the events holds the first of the starting view", card[1] == in_view[:len(card[1])], card[1])
        more = seen["more"]
        check("4 the number of the others opens the tab", more["tab"] == specs[more["table"]]["tab"], more)
        check("5 a tick on a card is the tick of the table, and taken away there it is away on the card",
              more["ticked"] == [more["key"]] and more["unticked"] is False, more)

        # ---- 6 -------------------------------------------------------------------------
        g = seen["genome"]
        check("6 the genome: a line for every segment of the hypothesis, and the levels of one to four copies",
              g["segments"] == len(of(segments, start)) and g["levels"] == ["2", "1", "3", "4"], (g["segments"], len(of(segments, start)), g["levels"]))
        check("6 an arc for every event of the view between two chromosomes", sorted(g["arcs"]) == sorted(between) and between, (g["arcs"], between))
        check("6 every chromosome can be clicked", sorted(c.split(":")[1] for c in g["chroms"]) == sorted(hg38), len(g["chroms"]))
        check("6 every change has its name on the drawing", sorted(g["changes"]) == sorted(c["name"] for c in changes[start]) and g["changes"], g["changes"])
        check("6 the name opens its chromosome", seen["change_opened"] == {c["name"]: c["chrom"] for c in changes[start]}, seen["change_opened"])
        check("6 the Case tab shows the same genome", seen["genome_case"]["segments"] == g["segments"] and seen["genome_case"]["changes"] == g["changes"] and seen["genome_case"]["arcs"] == g["arcs"])

        # ---- 7 -------------------------------------------------------------------------
        empty = 0
        check("7 the case holds a chromosome with a stretch of one allele and one without", {True, False} == {bool(c["alone"]) for c in seen["clicked"].values()})
        for name, got in seen["clicked"].items():
            check(f"7 {name}: a click on the genome opens it", got["hit"] and got["shown"] == name and got["svg"]["chrom"] == name, (got["hit"], got["shown"]))
            want = sorted("one parent" if int(alone["copies"][r]) == 2 else alone["copies"][r] for r in range(len(alone["chrom"])) if alone["chrom"][r] == name)
            check(f"7 {name}: a bar for every stretch with one allele, and no other", sorted(got["alone"]) == want, (got["alone"], want))
            there = {arms["arms"][r]: r for r in of(arms, start, name) if arms["arms"][r] in ("p", "q")}
            check(f"7 {name}: one row for the short arm, one for the long", [a[0] for a in got["arms"]] == ["p", "q"], got["arms"])
            for arm, texts in got["arms"]:
                if arm in there:
                    want = [arms[c["column"]][there[arm]] for c in rules["arm_columns"]]
                    check(f"7 {name}{arm}: the cells of the table of arms", len(texts) == len(want) + 2 and texts[2].startswith(want[0]) and texts[3:] == want[1:], (texts, want))
                else:
                    empty += 1
                    check(f"7 {name}{arm}: an arm without data says so", texts[2] == rules["label"]["arm_not_assessed"] and rules["label"]["arm_not_assessed"] in got["svg"]["words"], texts)
            want = sorted(r["name"] for r in base["regions"] if r["hg38"] and r["hg38"][0] == name)
            check(f"7 {name}: a mark for every region of the panel on it, and a button", sorted(got["svg"]["regions"]) == want and set(want) <= {b[0] for b in got["genes"]},
                  (got["svg"]["regions"], got["genes"]))
        check("7 (an arm without data is among them)", empty > 0)
        check("7 the pointer reads the place, the depth and the allele share", re.match(r"chr\w+:[\d,]+, \w+[pq][\d.]+; ", seen["readout"]), seen["readout"])
        order = [c["name"] for c in base["references"]["hg38"] if c["name"] in files["chrom"]]
        at = order.index(seen["steps"][0])
        check("7 Next and Previous", seen["steps"] == [order[at], order[(at + 1) % len(order)], order[at], order[at - 1]], seen["steps"])
        check("7 an end of an event on the axis opens the event", seen["end"] == [True, "rearrangements", lone[1]], (seen["end"], lone))

        # ---- 8, 9 ------------------------------------------------------------------------
        for region, _name, why in plan["genes"]:
            got = seen["genes"][region]
            say = f"8 {why}"
            check(f"{say}: its button is the one pressed", got["pressed"] == [region], got["pressed"])
            both = held(region)
            if not both:
                check(f"{say}: true scale by its bins, and it says there is no gene", got["first"]["drawing"] == "stretch" and got["second"] is None
                      and rules["label"]["no_gene"] in got["head"] and "T2T-CHM13" in got["first"]["words"], got["head"])
                continue
            on = both["t2t"]
            n = len(on["starts"])
            first = got["first"]
            check(f"{say}: exon by exon at equal width, every exon with its number on the transcript", first["drawing"] == "gene"
                  and [int(e.split(":")[1]) for e in first["exons"]] == list(range(1, n + 1)), first["exons"][:5])
            check(f"{say}: a median line for every exon with bins", 0 < len(first["exon_medians"]) <= n, len(first["exon_medians"]))
            check(f"{say}: the transcript and its number of exons", on["transcript"] in got["head"] and str(n) in got["head"], got["head"])
            check(f"{say}: below at true scale, with its reference", got["second"]["drawing"] == "stretch" and "T2T-CHM13" in got["second"]["words"]
                  and region in got["second"]["genes"], got["second"]["words"][:200])
            check(f"{say}: the run-mates on hover only", rules["label"]["run_mates"] in first["titles"] and rules["label"]["run_mates"] not in first["words"], first["words"][:200])
            whole = cells("gene_regions")
            at = whole["region"].index(region)
            for r in (r for r in range(len(inner["region"])) if inner["region"][r] == region and inner["default_view"][r] == "yes"):
                numbers = [int(x) for x in re.findall(r"\d+", inner["exons"][r])]
                want = f"{min(numbers)}-{max(numbers)}" if numbers else None
                check(f"{say}: a bracket over its segment, with the exons the table of segments states, copies and junction",
                      want in first["brackets"] and f"{float(whole['copies_here'][at]) * float(inner['copy_number'][r]) / float(whole['copies_expected'][at]):.2f} " + words["copies"] in first["words"], (want, first["brackets"], inner["exons"][r]))
            number, hit, text, chosen, _links, after = got["exon"]
            place = f"{on['chrom']}:{on['starts'][number - 1] + 1:,}-{on['ends'][number - 1]:,}"
            check(f"9 {why}: a click on an exon gives its number, place, size, depth and log2; a second click takes it away",
                  hit and chosen == str(number) and place in text and words["depth"] in text and "log2" in text and after is None, (hit, chosen, text, place, after))
        check("8 (a duplication of the callers has its bracket)", any(words["duplication"] in seen["genes"][r]["first"]["words"] or
              any(b for b in seen["genes"][r]["first"]["brackets"]) for r, _c, w in plan["genes"] if "duplication" in w), [w for _r, _c, w in plan["genes"]])
        check("8 a region on the axis of the chromosome opens its gene", seen["gene_on_axis"][1] and seen["gene_on_axis"][2] == gene_one, seen["gene_on_axis"])

        # ---- 10 ---------------------------------------------------------------------------
        hyp = cells(HYP)
        for got, name in zip(seen["levels"], (start, other, start)):
            r = keys(HYP).index(name)
            check(f"10 hypothesis {name}: the genome, the chromosome, the menu, the karyotype, the changes and the table of them are of it",
                  got["genome"]["chosen"] == name and got["chromosome"]["chosen"] == name and got["menu"] == name and got["karyotype"] == hyp["iscn_karyotype"][r]
                  and sorted(got["genome"]["changes"]) == sorted(c["name"] for c in changes[name])
                  and all(k.startswith(name + ":") or not re.match(r"\d+:", k) for k in got["rows"]) and any(k.startswith(name + ":") for k in got["rows"]),
                  (got["genome"]["chosen"], got["menu"], got["karyotype"], got["genome"]["changes"], got["rows"]))
        check("10 the rows of the arms change with it, and come back", seen["levels"][0]["arms"] != seen["levels"][1]["arms"] and seen["levels"][0]["arms"] == seen["levels"][2]["arms"])
        check("10 the menu of the Case tab is the same menu", seen["case_menu"] == [other, other], seen["case_menu"])

        # ---- 11-13 --------------------------------------------------------------------------
        key, row, drawn = seen["first_event"]
        check("11 the first event is open at the start, and drawn", key == row and drawn and drawn["event"] == key, (key, row))
        said = collections.Counter()
        for (table, key) in [(EVENTS, k) for k in plan["events"]] + [(REPEATS, k) for k in plan["repeats"]]:
            m, got = model[(table, key)], seen["events"][key]
            s = got["svg"]
            what = f"12 {m['kind']}, {len(m['junctions'])} junction(s){', at an element' if m.get('element') else ''}{'' if m['settled'] else ', not settled'} ({key[:40]})"
            if not check_drawn(what, s, m, got):
                continue
            said[m["kind"]] += 1
            if not m["settled"]:
                check(f"{what}: the break points only, and why", m["why"] and m["why"] in s["words"] and s["breaks"] >= 1 and not s["pieces"] and not s["joined"] and not s["junctions"],
                      (m["why"], s["words"][:200]))
            elif m["kind"] == "between":
                check(f"{what}: both chromosomes with their break points, a derivative for each junction", s["breaks"] >= 2 and len(s["pieces"]) >= 2 * len(m["junctions"]), (s["breaks"], s["pieces"]))
                check(f"{what}: {'no transcript is joined' if m.get('element') else 'the joined exons with their numbers'}",
                      (not s["joined"] and not s["frame"]) if m.get("element") else s["junctions"] >= 1 and s["joined"] >= 1, (s["joined"], s["junctions"], s["frame"]))
            elif m["kind"] == "inversion":
                check(f"{what}: before and after", "yes" in s["turned"] and "no" in s["turned"], s["turned"])
            hollow = (m.get("stretch") or {}).get("inside") or {}
            if m["kind"] in ("deletion", "duplication") and hollow.get("exons") and s["looks"]:
                marked = sorted({int(n) for n, look in s["looks"] if look != "kept"})
                a, b = hollow["exons"]
                check(f"{what}: the exons it {'takes away are hollow' if m['kind'] == 'deletion' else 'repeats are marked'}", marked == list(range(a, b + 1)), (marked, hollow, s["looks"][:3]))
            kept = hollow.get("frame")
            check(f"{what}: the reading frame is stated only where it was worked out", bool(kept) or bool(s["frame"]) or "reading frame" not in s["words"], s["words"][:300])
        check("12 (one event of every kind)", {"between", "within", "deletion", "duplication", "inversion", "insertion"} <= set(said), dict(said))
        check("12 (a reciprocal junction, an unsettled orientation, more than two places)", any(len(model[(EVENTS, k)]["junctions"]) > 1 for k in plan["events"])
              and len({model[(EVENTS, k)]["why"] for k in plan["events"] if not model[(EVENTS, k)]["settled"]}) >= 2)
        c = seen["circle"]
        check("13 the circle: one arc for every event of the view, and the changes of the hypothesis on its inner ring",
              sorted(set(c[0]["svg"]["arcs"]) | set()) == sorted(set(placed)) or c[0]["svg"]["events"] == str(len(placed)), (c[0]["svg"]["events"], len(placed)))
        check("13 with a ring of the segments", c[0]["svg"]["rings"] > 0, c[0]["svg"]["rings"])
        check("13 a click on an arc opens its event", len(seen["arc_clicks"]) >= 1 and all(a == b for a, b in seen["arc_clicks"]), seen["arc_clicks"])
        inside_now = [k for k in c[1]["rows"] if ev["side_a_chrom"][event_keys.index(k)] in hg38 and ev["side_b_chrom"][event_keys.index(k)] in hg38]
        check("13 it follows the filters", c[1]["svg"]["events"] == str(len(inside_now)) and c[1]["svg"]["events"] != c[0]["svg"]["events"], (c[1]["svg"]["events"], len(inside_now)))

        # ---- 14-21 ------------------------------------------------------------------------------
        def head(findings, drawings):
            return words["final_button"].replace("{findings}", words["one_finding"] if findings == 1 else words["n_findings"].replace("{n}", str(findings))) \
                .replace("{drawings}", words["one_drawing"] if drawings == 1 else words["n_drawings"].replace("{n}", str(drawings)))
        n = len(switches)
        check("14 every kind of drawing has a switch, and each starts at Exclude", {s[0] for s in seen["start_switches"]} == set(switches)
              and all(s[1] == "false" and s[2] == "" for s in seen["start_switches"] + seen["switches_case"]), seen["start_switches"])
        check("14 a finding included leaves the switch of its drawing alone", all(s[1] == "false" for s in seen["after_ticks"]) and seen["final_ticks"]["drawings"] == []
              and seen["final_ticks"]["pictures"] == 0, seen["after_ticks"])
        check("15 the button in the head counts the findings and the drawings", seen["head"][:3] == [head(0, 0), head(2, 0), head(2, n)], seen["head"])
        check("14 the genome has one switch on two tabs", len(seen["both_tabs"]) == 2 and {s[3] for s in seen["both_tabs"]} == {"case", "copy_number"}
              and all(s[1] == "true" and s[2] == captions["genome"] for s in seen["both_tabs"]), seen["both_tabs"])
        kept = json.loads((tmp / "drawings.selection.json").read_text())
        check("15 the saved file holds every drawing, its caption and what is printed of it", {d["id"]: d.get("caption") or "" for d in kept["drawings"]}
              == {s: captions.get(s, "") for s in switches} and all(d["svg"].startswith("<svg") for d in kept["drawings"]), [(d["id"], d.get("caption"), len(d.get("svg", ""))) for d in kept["drawings"]])
        on = seen["final_on"]["drawings"]
        where = {d["id"]: d["under"] for d in on}
        check("16 the final report prints every included drawing once", sorted(where) == sorted(switches) and len(on) == n, where)
        check("16 the genome stands with the karyotype", where.get("genome") == "karyotype", where.get("genome"))
        rest = [d["id"] for d in on if d["under"] == "drawings"]
        kinds = [r.partition(":")[0] for r in rest]
        check("16 the others stand each for itself: those of the copy number, those of the rearrangements, and the charts before the interpretation",
              len(rest) == n - 1 and kinds == sorted(kinds, key=lambda k: 0 if k in ("chromosome", "gene") else 1 if k in ("event", "circle") else 2), rest)
        check("16 vector graphics, never wider than A4, never higher than a page, never cut", all(d["svg"] >= 1 and d["images"] == 0 and d["width"] <= A4 + 1
              and d["height"] <= PAGE and d["cut"] == "avoid" for d in on), [(d["id"], d["width"], d["height"], d["cut"]) for d in on])
        check("16 with its caption as text, and the hypothesis it is of", captions["genome"] in next(d["words"] for d in on if d["id"] == "genome")
              and all(f": {start} (" in d["words"] for d in on if d["id"] == "genome" or d["id"].startswith("chromosome")), [d["words"] for d in on][:3])
        check("16 it prints", (tmp / "final.pdf").is_file() and (tmp / "final.pdf").stat().st_size > 10000)
        for name, count in (("drawings", n), ("without", 0), ("old", 0)):
            ran = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(report), "--selection", str(tmp / f"{name}.selection.json"),
                                  "--out", str(tmp / f"{name}.html"), "--strict"], capture_output=True, text=True)
            text = (tmp / f"{name}.html").read_text() if (tmp / f"{name}.html").is_file() else ""
            text = re.sub(r"<style.*?</style>", "", text, flags=re.S)
            found = re.findall(r'data-drawing-of="([^"]+)"', text)
            if count:
                import html
                check("17 the command line prints the same drawings", ran.returncode == 0 and sorted(html.unescape(f) for f in found) == sorted(switches), (ran.stderr[-300:], found))
                check("17 in the same order, the caption as text", [html.unescape(f) for f in found] == [d["id"] for d in on] and "&lt;b&gt;of the genome" in text and "<b>of the genome" not in text,
                      (found, [d["id"] for d in on]))
            else:
                check(f"18 the command line, nothing switched on ({name}): no trace of a drawing", ran.returncode == 0 and text and not found and "<figure" not in text and text.count("<svg") == 1, found)
        check("18 switched off, no trace is left in the final report", seen["final_off"]["drawings"] == [] and seen["final_off"]["pictures"] == 0 and seen["head"][4] == head(2, 0), seen["head"])
        check("19 opened again, the switches, the captions and the final report are as they were", seen["head"][3] == head(2, n)
              and all(s[1] == "true" and s[2] == captions["genome"] for s in seen["reloaded"]) and seen["reloaded"]
              and [[d["id"], d["under"], d["words"]] for d in seen["final_reloaded"]["drawings"]] == [[d["id"], d["under"], d["words"]] for d in on], seen["reloaded"])
        check("19 the file loaded into a fresh page: the same", seen["head"][5] == head(2, n) and seen["loaded"] and all(s[1] == "true" and s[2] == captions["genome"] for s in seen["loaded"])
              and [[d["id"], d["under"], d["words"]] for d in seen["final_loaded"]["drawings"]] == [[d["id"], d["under"], d["words"]] for d in on], seen["loaded"])
        check("20 a file saved before there were switches loads, and every switch is at Exclude", seen["head"][6] == head(2, 0) and all(s[1] == "false" for s in seen["old"])
              and seen["final_old"]["drawings"] == [] and seen["final_old"]["pictures"] == 0, (seen["head"][6], seen["old"]))
        now = {d["id"]: d["words"] for d in seen["final_other"]["drawings"]}
        check("21 under another hypothesis the included genome and chromosome are of it, and say so", all(f": {other} (" in now.get(s, "") for s in (switches[0], switches[2])), now)

        # ---- 23-30 --------------------------------------------------------------------------------
        c = seen["corrections"]
        region = plan["inner_neutral"][0]
        check("23 (the region reads no change as a whole)", rules["call"][cells("gene_regions")["call"][keys("gene_regions").index(region)]] == "unchanged")
        check("23 the finding of the gene is the change inside it, by its name, never the region", c["finding"] == [["cn_changes", plan["inner_key"]]]
              and change_cells["change"][change_keys.index(plan["inner_key"])] in c["finding_text"], (c["finding"], c["finding_text"]))
        check("23 the change is marked on its chromosome", region in c["inner"][1], c["inner"])
        both = [change_cells["change"][r] for r in sorted(range(len(change_keys)), key=lambda r: int(change_cells["place"][r])) if change_cells["junction"][r] == rules["junction_both"]]
        apart = {k: [r for r in range(len(change_keys)) if change_cells["junction"][r] == rules["junction_both"] and test(r)] for k, test in (
            ("Beside a gene", lambda r: change_cells["genes"][r] == "none" and change_cells["known_place"][r] == "none"), ("At a known place", lambda r: change_cells["known_place"][r] != "none"))}
        gone = {change_cells["change"][r] for held in apart.values() for r in held}
        both, whole = [x for x in both if x not in gone], both
        check("24 (the example has a change beside a gene and one at a known place)", all(apart.values()) and len(both) + sum(map(len, apart.values())) == len(whole), apart)
        want = [["Beside a gene", f"beside a gene: {len(apart['Beside a gene'])}"], ["At a known place", f"at known inherited places: {len(apart['At a known place'])}"]]
        check("24 those beside a gene and those at a known place are a count each, on both tabs", c["apart"] == {"copy_number": want, "case": want}, c["apart"])
        check("24 a count opens the table with its rows, every one still there", {k: sorted(v["keys"]) for k, v in c["apart_shows"].items()} == {k: sorted(change_keys[r] for r in held) for k, held in apart.items()}
              and all(k in v["pressed"] and v["seen"] for k, v in c["apart_shows"].items()), c["apart_shows"])
        most = rules["changes_shown"]
        check("24 a button for each other change with a junction at both edges, six at the most, then all of them", len(both) > most and c["buttons"] == [both[:most], both]
              and c["all_words"] == words["all_n"].replace("{n}", str(len(both))), (c["buttons"], c["all_words"], both))
        check("24 a click opens its gene", bool(c["button_opens"]), c["button_opens"])
        for table, got in c["states"]:
            want = [[False, "false"], [True, "false"], [False, "false"], [False, "true"], [False, "false"]]
            check(f"25 {table}: a tick and an exclusion show in the table and in the panel at once, set in either", got == [[w, w] for w in want], got)
        named = ev["event_name"]
        check("26 every event has a name of its own", all(n and n not in manifest["words"] and "not stated" not in n for n in named)
              and any(k in manifest["words"] for k in ev["known_pair"]), named[:5])
        check("26 the card and the arcs over the genome carry it", c["card_names"] == [named[event_keys.index(k)] for k in in_view[:len(c["card_names"])]]
              and sorted(c["arc_names"]) == sorted(named[event_keys.index(k)] for k in between), (c["card_names"], c["arc_names"]))
        check("26 what is known of the place of an event stands under its name in the card", [bool(r) for r in c["card_remarks"]] ==
              [ev["known_place"][event_keys.index(k)] not in manifest["words"] for k in in_view[:len(c["card_names"])]], c["card_remarks"])
        check("26 in print the arcs carry their names", sorted(seen["final_on"]["arcs"]) == sorted(named[event_keys.index(k)] for k in between), seen["final_on"]["arcs"])
        check("27 the printed event is the one the reader included", seen["final_on"]["events"] == [end_key], seen["final_on"]["events"])
        check("28 the chromosome without data opens on a click and says why", c["empty_hit"] and c["empty"] == [plan["no_data"], words["chromosome_no_data"]], c["empty"])
        FINDINGS = {EVENTS, REPEATS, "cn_changes", "variants_pass", "variants_all", "germline_candidates", "pharmacogenomics", "methylation_classifiers"}
        for wide, listed in c["widths"].items():
            bad = [x for x in listed if x[0] in FINDINGS and (x[1] > 2 or x[2])]
            check(f"29 at {wide} points no column of a table of findings is out of view and no name is cut", not bad and FINDINGS <= {x[0] for x in listed}, bad)
            bad = [x for x in listed if x[1] > 12 and not x[3] and x[0] not in FINDINGS]
            check(f"29 at {wide} points any other table says how many columns lie to the right", not bad, bad)
        import classifier_gaps
        gaps = {k: words["no_class_for"].replace("{lesion}", "; ".join(v)) for k, v in classifier_gaps.found(manifest, report, {HYP: start}).items()}
        check("30 (a classifier without a class for a lesion that is found, and rows that are not met)", len(gaps) == 1 and len(next(iter(gaps.values())).split(";")) == 2
              and len({g["lesion"] for g in manifest["classifier_gaps"]}) == 4, gaps)
        check("30 the page says so beside the result, on the tab and on the card", [[k, t] for k, t in c["gaps_case"]] == [[k, v] for k, v in gaps.items()]
              and len(c["gaps"]) == 1 and c["gaps"][0][0] in gaps and c["gaps"][0][1].endswith(gaps[c["gaps"][0][0]]), (c["gaps"], c["gaps_case"]))

        # ---- 22 -----------------------------------------------------------------------------------
        check("22 nothing is asked of any host", seen["outside"] == [], seen["outside"][:3])
        check("22 no error and no warning of the page", seen["errors"] == [], seen["errors"][:4])

    if FAILURES:
        return stop()
    print(f"{PASSES} passed, 0 failed")
    return 0


def check_drawn(what, svg, model, got):
    """Whether an event is drawn as its model says; what it says otherwise is
    checked by the caller."""
    ok = svg is not None and svg["drawing"] == "event" and svg["event"] == model["key"] and svg["kind"] == model["kind"] \
        and svg["settled"] == ("yes" if model["settled"] else "no") and got["switch"]
    check(f"{what}: drawn, with a switch of its own", ok, str(svg and {k: svg[k] for k in ("drawing", "event", "kind", "settled")}))
    return ok


if __name__ == "__main__":
    sys.exit(main())
