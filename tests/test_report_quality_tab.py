#!/usr/bin/env python3
"""
test_report_quality_tab.py

The Quality control tab of the report of a case: its cards, its four pictures,
its order. The report is the constructed example (tests/constructed_case/
constructed_case.zip): a made up report that no patient ever was.

  1. the asset table of the charts      loads; a row that does not hold is
                                        refused, with the reason
  2. the cards and the marked values    are cells of the published table of
                                        figures; the Overview and the final
                                        report carry the same line
  3. the check of a report              fails when a value a chart marks is
                                        changed
In the browser
  4. the order of the tab               failed checks open, cards, four pictures,
                                        the regions, enrichment, sex, window,
                                        versions and gates, all checks last and
                                        folded, unfolded by their button
  5. the picture of the regions         one dot per region in genome order at the
                                        height of its mean; the ten lowest and
                                        all below the threshold ringed and named;
                                        no two names overlap; the loss has another
                                        mark; the region far above stands at the
                                        edge with its value; the classes hold every
                                        region; no taller than half a screen
  6. the pointer                        name, place, mean, median, share at 15
  7. a click                            the row of that region, opened and in
                                        view, also when a filter hid it
  8. the curve, the lengths, the        the values marked; every class drawn that
     qualities                          the table says; what lies beyond is said
  9. another hypothesis                 the marks of loss follow it
 10. on paper                           the tab in view is printed, each picture
                                        as wide as the page and no wider
 11. 472 made-up regions, 46 named      no overlap either
 12. vector graphics only; no name of the sample in them; no bitmap of the old
     scripts; no page error; nothing from outside
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
CASE = "CONSTRUCTED_CASE"
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


REGIONS = """() => { const c = document.querySelector('#chart-qc_regions'), s = c.querySelector('.ch > svg');
  const box = n => { const b = n.getBBox(); return [b.x, b.y, b.x + b.width, b.y + b.height]; };
  return { dots: Array.from(s.querySelectorAll('.ch-dots > *')).map(d => [d.dataset.region, d.tagName, d.dataset.lost, d.dataset.over, ...box(d)]),
    ringed: Array.from(s.querySelectorAll('[data-ringed]')).map(d => d.dataset.ringed),
    names: Array.from(s.querySelectorAll('[data-named]')).map(d => [d.dataset.named, ...box(d)]),
    over: Array.from(s.querySelectorAll('[data-over-value]')).map(d => d.textContent),
    levels: Array.from(s.querySelectorAll('.ch-level')).map(g => [g.dataset.dashed, g.querySelector('text').textContent, +g.querySelector('line').getAttribute('y1')]),
    classes: Array.from(s.querySelectorAll('.ch-classes rect')).reduce((n, r) => n + +r.dataset.count, 0),
    chromosomes: Array.from(s.querySelectorAll('[data-chromosome]')).map(t => t.dataset.chromosome),
    height: c.querySelector('.ch').offsetHeight, screen: window.innerHeight, top: window.REPORT_PAGE.charts.qc_regions.drawn.top,
    without: window.REPORT_PAGE.charts.qc_regions.drawn.without, key: c.querySelector('.ch-legend').textContent }; }"""

CROWD = """() => { const E = window.ReportEngine, R = window.REPORT_PAGE; let seed = 7;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const c = { region: [], chrom: [], start: [], end: [], mean_depth: [], median_depth: [], pct_at_15: [] };
  for (let n = 0; n < 472; n++) { let v = 38 + 14 * rnd(); if (n % 11 === 3) { v = 6 + 8 * rnd(); }
    c.region.push('MADEUP' + n + (n % 7 ? '' : '_LONGNAME')); c.chrom.push('chr' + (1 + Math.floor(n / 22))); c.start.push(String(n * 1000));
    c.end.push(String(n * 1000 + 900)); c.mean_depth.push(v.toFixed(2)); c.median_depth.push(v.toFixed(0)); c.pct_at_15.push('99'); }
  const t = new E.Table({ id: 'qc_region_depth', rows: 472, columns: Object.keys(c), key: ['region'] });
  Object.keys(c).forEach(k => t.add(E.Column.fromCells(k, c[k], { words: {} })));
  R.tables.qc_region_depth = t; R.charts.qc_regions.draw(); }"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    report = Path(report).resolve()
    seen = {"errors": [], "outside": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1500, "height": 950})
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.goto(report.as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        page.evaluate("() => window.REPORT_PAGE.showTab('quality')")
        page.wait_for_selector("#chart-qc_quality .ch svg")
        page.wait_for_timeout(500)
        seen["order"] = page.evaluate("""() => Array.from(document.querySelectorAll('section.cr-tab[data-tab="quality"] > .cr-part')).map(p =>
            [p.dataset.part, Array.from(p.children).filter(n => n.id).map(n => n.id)])""")
        seen["raised"] = page.inner_text("#block-qc_raised")
        seen["low"] = page.eval_on_selector_all("#block-qc_low tbody tr", "e => e.map(r => Array.from(r.cells).map(c => c.innerText.trim()))")
        seen["cards"] = page.eval_on_selector_all("#block-qc_cards .ov-card", "e => e.map(c => [c.dataset.item, c.querySelector('.ov-value').textContent])")
        seen["folded"] = page.evaluate("() => { const d = document.querySelector('#table-pipeline_checks details.cr-folded'); return [d.open, d.querySelector('summary').innerText]; }")
        page.evaluate("() => window.REPORT_PAGE.showTab('quality', 'run')")
        page.click("#table-pipeline_checks .cr-unfold")
        page.wait_for_timeout(200)
        seen["unfolded"] = [page.evaluate("() => document.querySelector('#table-pipeline_checks details').open"),
                            page.locator('.rt[data-table="pipeline_checks"] tbody tr[data-key]').count(),
                            page.inner_text("#table-pipeline_checks .cr-unfold")]
        page.click("#table-pipeline_checks .cr-unfold")
        page.evaluate("() => window.REPORT_PAGE.showTab('quality', 'figures')")
        page.wait_for_timeout(200)
        seen["regions"] = page.evaluate(REGIONS)

        def point(name):
            box = page.evaluate("""(n) => { const d = document.querySelector('#chart-qc_regions [data-region="' + n + '"]');
                d.ownerSVGElement.scrollIntoView({ block: 'center', behavior: 'instant' }); const b = d.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; }""", name)
            page.mouse.move(*box)
            page.wait_for_timeout(100)
            return box
        last = seen["regions"]["dots"][-3][0]
        seen["pointed"] = {}
        for name in (seen["regions"]["dots"][0][0], last):
            point(name)
            seen["pointed"][name] = page.inner_text("#chart-qc_regions .ch-tip")
        page.mouse.move(5, 5)
        page.wait_for_timeout(100)
        seen["tip_gone"] = page.evaluate("() => document.querySelector('#chart-qc_regions .ch-tip').hidden")
        landed = """() => { const f = window.REPORT_PAGE.frames.qc_region_depth, tr = document.querySelector('.rt[data-table="qc_region_depth"] tr.rt-open');
            const b = tr ? tr.getBoundingClientRect() : null; return [tr ? tr.dataset.key : null, !!b && b.top >= 0 && b.bottom <= window.innerHeight, f.rows.length]; }"""
        page.mouse.click(*point(last))
        page.wait_for_timeout(400)
        seen["clicked"] = [last, page.evaluate(landed)]
        page.fill('.rt[data-table="qc_region_depth"] [data-control="max_depth"]', "15")
        page.wait_for_timeout(300)
        seen["filtered"] = page.evaluate("() => window.REPORT_PAGE.frames.qc_region_depth.rows.length")
        first = seen["regions"]["dots"][1][0]
        page.mouse.click(*point(first))
        page.wait_for_timeout(500)
        seen["clicked_hidden"] = [first, page.evaluate(landed)]
        seen["share"] = page.evaluate("""() => { const c = document.querySelector('#chart-qc_depth'); return [Array.from(c.querySelectorAll('.ch-mast')).map(g => [g.dataset.dashed, g.textContent]),
            c.querySelectorAll('.ch-curve').length, (c.querySelector('.ch-beyond') || {}).textContent]; }""")
        seen["classes"] = page.evaluate("""() => ['qc_lengths', 'qc_quality'].map(id => { const c = document.querySelector('#chart-' + id);
            return { panels: Array.from(c.querySelectorAll('.ch-panels > svg')).map(s => [s.dataset.panel, s.querySelectorAll('.ch-bars rect').length,
                       Array.from(s.querySelectorAll('.ch-mast')).map(g => [g.dataset.dashed, g.querySelector('text').textContent, +g.querySelector('line').getAttribute('x1')]),
                       Array.from(s.querySelectorAll('.ch-mast text')).map(t => { const b = t.getBBox(); return [b.x, b.y, b.x + b.width, b.y + b.height]; }), +s.getAttribute('width')]),
                     beyond: (c.querySelector('.ch-beyond') || {}).textContent || null }; })""")
        seen["graphics"] = page.evaluate("""() => { const t = document.querySelector('section.cr-tab[data-tab="quality"]');
            return [t.querySelectorAll('img, canvas').length, Array.from(t.querySelectorAll('.ch svg')).map(s => s.outerHTML).join('')]; }""")
        # another hypothesis
        page.evaluate("() => window.REPORT_PAGE.frameOf('gene_regions')")
        page.wait_for_timeout(300)
        page.evaluate("() => window.REPORT_PAGE.choose('cn_hypotheses', window.REPORT_PAGE.tables.cn_hypotheses.column('hypothesis').cell(2))")
        page.wait_for_timeout(900)
        seen["other"] = [page.evaluate("() => window.REPORT_PAGE.chosen().cn_hypotheses"), page.evaluate(REGIONS)["dots"],
                         page.evaluate("""() => { const t = window.REPORT_PAGE.tables.gene_regions, out = []; for (let r = 0; r < t.rows; r++) {
                             if (Number(t.column('copy_number_total_copies').cell(r)) < Number(t.column('copy_number_copies_expected').cell(r))) { out.push(t.column('region').cell(r)); } } return out; }""")]
        # paper
        page.evaluate("() => window.dispatchEvent(new Event('beforeprint'))")
        page.emulate_media(media="print")
        page.set_viewport_size({"width": 718, "height": 1000})
        page.wait_for_timeout(300)
        seen["paper"] = page.evaluate("""() => [Array.from(document.querySelectorAll('section.cr-tab[data-tab="quality"] .ch svg[role="img"]')).map(s => s.getBoundingClientRect().width),
            getComputedStyle(document.querySelector('.cr-header')).display, document.querySelector('#chart-qc_regions').offsetHeight > 0, document.documentElement.scrollWidth]""")
        page.evaluate("() => window.dispatchEvent(new Event('afterprint'))")
        page.emulate_media(media="screen")
        page.set_viewport_size({"width": 1500, "height": 950})
        page.wait_for_timeout(200)
        page.evaluate(CROWD)
        seen["crowd"] = page.evaluate(REGIONS)
        browser.close()
    Path(out_json).write_text(json.dumps(seen))
    return 0


def rows_of(path):
    lines = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    return [dict(zip(lines[0], c)) for c in lines[1:]]


def meet(boxes, gap=0.0):
    """The pairs of boxes [.., x0, y0, x1, y1] that overlap."""
    return [(a[0], b[0]) for i, a in enumerate(boxes) for b in boxes[i + 1:]
            if a[-4] < b[-2] - gap and a[-2] > b[-4] + gap and a[-3] < b[-1] - gap and a[-1] > b[-3] + gap]


def plain(text):
    return str(text).replace(",", "")


def asset_table(tmp):
    import charts
    import report_config
    cfg = report_config.ReportConfig(REPO / "assets")
    check("1 the table of the repository loads, four charts on one tab",
          len(cfg.charts) == 4 and {c["tab"] for c in cfg.charts} == {"quality"})
    lines = (REPO / "assets" / charts.FILE).read_text().splitlines()
    at = next(ln for ln in lines if not ln.startswith("#")).split("\t")
    for what, part, column, value, said in (
            ("a part that is not one", "named", "part", "loudest", "no such part"),
            ("a table that is not one", "data", "value", "nothing", "a table of the same tab"),
            ("a marked value without words", "solid", "label", "none", "has a label"),
            ("a value that is not read", "solid", "value", "the median", "not read"),
            ("a loss that is not said as one", "lost", "value", "gene_regions", "below COLUMN"),
            ("a shape that is not one", "named", "shape", "round", "differ")):
        folder = tmp / what.replace(" ", "_")
        shutil.copytree(REPO / "assets", folder, ignore=lambda d, names: [n for n in names if not n.startswith("report_")])
        out = []
        for ln in lines:
            c = ln.split("\t")
            if len(c) == len(at) and c[0] == "qc_regions" and c[at.index("part")] == part:
                c[at.index(column)] = value
            out.append("\t".join(c))
        (folder / charts.FILE).write_text("\n".join(out) + "\n")
        try:
            report_config.ReportConfig(folder)
            got = None
        except report_config.ConfigError as exc:
            got = str(exc)
        check(f"1 {what} is refused", got is not None and said in got, got)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2])
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(BUILDER), str(REPO / "bin")]
    import final_report
    with tempfile.TemporaryDirectory(prefix="report_quality_") as folder:
        tmp = Path(folder)
        asset_table(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        top = tmp / "constructed_case"
        report, qc = top / "report", next((top / "published" / "t2t" / "qc").iterdir())
        manifest = final_report.read_manifest(report)
        figures = {r["figure"]: r["value"] for r in rows_of(qc / f"{CASE}.qc_figures.tsv")}
        regions = rows_of(qc / f"{CASE}.qc_region_depth.tsv")
        lengths = rows_of(qc / f"{CASE}.qc_length_histogram.tsv")
        qualities = rows_of(qc / f"{CASE}.qc_quality_histogram.tsv")

        # ---- 2, 3 ------------------------------------------------------------------
        block = next(b for b in manifest["tab_blocks"] if b["id"] == "qc_cards")
        # the regions that are not read deep enough over nine tenths of their bases are counted from their table
        figures["thin"] = str(sum(float(r["pct_at_15"]) < 90 for r in regions))
        want = dict(median_depth="median_depth_per_base", share_at_15="share_at_15", below="regions_below_threshold", thin="thin",
                    fragment_median="fragment_median", fragment_n50="fragment_n50", bases="fragment_bases",
                    share_bases="run_share_bases_on_panel", quality="median_read_quality")
        check("2 the nine cards, in their order, are the published figures",
              [(i["id"], i["value"]["text"]) for i in block["items"]] == [(k, figures[v]) for k, v in want.items()], block["items"][:2])
        quality_line = {i["id"]: i["value"]["text"] for b in manifest["tab_blocks"] if b["id"] == "quality_line" for i in b["items"]}
        check("2 the tab of the case carries the figures on one line, the final report its own of the same figures",
              all(quality_line[k] == figures[v] for k, v in dict(
                  median_depth="median_depth_per_base", share_at_15="share_at_15", fragment_median="fragment_median",
                  fragment_n50="fragment_n50", quality="median_read_quality", below="regions_below_threshold").items())
              and [i["text"] for i in manifest["final"]["quality"] if i["id"] in ("depth", "share", "n50")]
              == [f"{figures['median_depth_per_base']}x", f"{figures['share_at_15']}%", f"{(int(float(figures['fragment_n50'])) + 50) // 100 / 10} kb"], quality_line)
        check("2 the values the charts mark are the published figures", {c["id"]: c["values"] for c in manifest["charts"]} == {
            "qc_regions": {"solid": figures["median_of_region_means"], "dashed": figures["depth_threshold"]},
            "qc_depth": {"solid": figures["median_depth_per_base"], "dashed": figures["depth_threshold"]},
            "qc_lengths": {"solid": figures["fragment_median"], "second_line": figures["fragment_n50"], "limit": figures["fragment_floor"]},
            "qc_quality": {"solid": figures["median_read_quality"]}}, [c["values"] for c in manifest["charts"]])
        bent = tmp / "bent"
        shutil.copytree(report, bent)
        path = bent / "data" / "manifest.js"
        held = json.loads(path.read_text().strip()[len(final_report.MANIFEST_CALL):-2])
        held["charts"][0]["values"]["dashed"] = "5"
        path.write_text(f"{final_report.MANIFEST_CALL}{json.dumps(held)});\n")
        sys.path.insert(0, str(REPO / "tools"))
        import make_report_example
        rules = make_report_example.rule_file_arguments()
        done = subprocess.run([sys.executable, "-B", str(REPO / "bin" / "check_report_interactive.py"), "--case-report", str(bent),
                               "--inputs", "inputs.tsv", "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor"),
                               "--case", CASE, *rules], cwd=top, capture_output=True, text=True)
        check("3 a marked value that is not the published one fails the check", done.returncode != 0 and "charts" in done.stdout, done.stdout[-300:])

        # ---- the browser --------------------------------------------------------------
        env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
        python = env_dir / "bin" / "python"
        check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)", python.is_file())
        if not python.is_file():
            return finish()
        out = tmp / "seen.json"
        done = subprocess.run([str(python), __file__, "--drive", str(report), str(out)], capture_output=True, text=True,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
        check("the browser went through the tab", done.returncode == 0, done.stderr[-900:])
        if done.returncode:
            return finish()
        seen = json.loads(out.read_text())

        # ---- 4 ---------------------------------------------------------------------------
        order = dict(seen["order"])
        check("4 the first part of the tab: what failed, the cards, the charts, the depth of each region",
              seen["order"][0][0] == "figures" and order["figures"] == [
                  "block-qc_raised", "block-qc_cards", "chart-qc_regions", "chart-qc_depth", "chart-qc_lengths",
                  "chart-qc_quality", "block-qc_way", "block-qc_low", "table-qc_region_depth"], order["figures"])
        check("4 the other parts: enrichment and sex, then the run with its versions, gates and checks",
              order["enrichment"][0] == "table-enrichment_status" and {"table-sample_sex", "table-xy_window"} <= set(order["enrichment"])
              and order["run"][-4:] == ["table-software_versions", "table-panel_consistency", "table-code_symbols", "table-pipeline_checks"]
              and "table-sample_sheet" in order["run"], order)
        every = "Reads low in every normal: a loss cannot be told from depth here."
        check("4 the regions that read low in every normal stand in a list of their own, those low in one do not", [(r[0], r[3], r[4]) for r in seen["low"]] == [("REGION25", "low in 3 of 3 normals", every)], seen["low"])
        checks = rows_of(next((top / "published" / "pipeline_info" / "checks").rglob("*.pipeline_checks.tsv")))
        failed = [r["check"] for r in checks if r["status"] in ("failed", "noted")]
        check("4 what failed or notes something stands open at the head", failed and all(c in seen["raised"] for c in failed), seen["raised"])
        check("4 all checks are folded to one line of counts",
              not seen["folded"][0] and f"{sum(r['status'] == 'passed' for r in checks)} passed" in seen["folded"][1]
              and "Show all checks" in seen["folded"][1], seen["folded"])
        check("4 and the button shows them", seen["unfolded"][0] and seen["unfolded"][1] > 10 and "Fold" in seen["unfolded"][2], seen["unfolded"])
        check("4 the cards on the page", [plain(v) for _i, v in seen["cards"]] == [figures[v] for v in want.values()], seen["cards"])

        # ---- 5 ----------------------------------------------------------------------------
        got, means = seen["regions"], {r["region"]: float(r["mean_depth"]) for r in regions}
        dots = got["dots"]
        check("5 one dot per region, in genome order", [d[0] for d in dots] == [r["region"] for r in regions]
              and all(a[4] < b[4] + 0.01 for a, b in zip(dots, dots[1:])))
        flat = [d for d in dots if d[1] == "circle"]
        level = {text: y for _d, text, y in got["levels"]}
        threshold, median = float(figures["depth_threshold"]), float(figures["median_of_region_means"])
        y15, ymed = next(y for t, y in level.items() if "threshold" in t), next(y for t, y in level.items() if "median" in t)
        per = (y15 - ymed) / (median - threshold)
        check("5 each at the height of its mean, on the axis of the two lines", len(flat) > 80 and all(
            abs((d[5] + d[7]) / 2 - (y15 - (means[d[0]] - threshold) * per)) < 0.6 for d in flat))
        check("5 a solid line at the median of the means, a dashed one at the threshold, each with its value",
              [(d, t.rsplit(" ", 1)[1]) for d, t, _y in got["levels"]] == [("no", figures["median_of_region_means"]), ("yes", figures["depth_threshold"])], got["levels"])
        lowest = sorted(means, key=lambda n: means[n])[:10]
        named = set(lowest) | {n for n, v in means.items() if v < threshold}
        check("5 the ten lowest and all below the threshold are ringed and named", set(got["ringed"]) == named == {n[0] for n in got["names"]}
              and not got["without"], (got["ringed"], got["without"]))
        check("5 no two names overlap, and none lies on a ring", not meet(got["names"], 0.5), meet(got["names"], 0.5))
        deepest = max(means, key=means.get)
        check("5 the region far above the rest stands at the edge with its value",
              [d[0] for d in dots if d[3] == "yes"] == [deepest] and got["over"] == [f"{deepest} {means[deepest]:g}"]
              and got["top"] < means[deepest] / 2, got["over"])
        check("5 a region in a loss has another mark, and the key says so",
              0 < sum(d[2] == "yes" for d in dots) and all(d[1] == "path" for d in dots if d[2] == "yes") and "loss" in got["key"])
        check("5 the classes on the right hold every region", got["classes"] == len(regions), got["classes"])
        check("5 no taller than half a screen, the key included", got["height"] <= got["screen"] / 2, (got["height"], got["screen"]))
        check("5 each chromosome is named once, in order", got["chromosomes"] == list(dict.fromkeys(r["chrom"].removeprefix("chr") for r in regions)))

        # ---- 6, 7 ---------------------------------------------------------------------------
        by_name = {r["region"]: r for r in regions}
        for name, text in seen["pointed"].items():
            r = by_name[name]
            check(f"6 the pointer on a region: its name, place, mean, median and share at 15 times ({len(seen['pointed'])} tried)",
                  all(plain(v) in plain(text) for v in (name, f"{r['chrom']}:{r['start']}-{r['end']}", f"{float(r['mean_depth']):g}",
                                                       f"{float(r['median_depth']):g}", f"{float(r['pct_at_15']):g} %")), text)
        check("6 the pointer away: nothing shown", seen["tip_gone"] is True)
        name, (key, in_view, _n) = seen["clicked"]
        check("7 a click opens the row of that region, in view", key == name and in_view, seen["clicked"])
        name, (key, in_view, shown) = seen["clicked_hidden"]
        check("7 also where a filter hid the row", seen["filtered"] < len(regions) and key == name and in_view and shown == len(regions),
              (seen["filtered"], seen["clicked_hidden"]))

        # ---- 8 -----------------------------------------------------------------------------
        masts, curves, beyond = seen["share"]
        check("8 the curve with the threshold and the median marked", curves == 1 and [m[0] for m in masts] == ["yes", "no"]
              and f" {figures['depth_threshold']}: " in masts[0][1] and f" {figures['median_depth_per_base']}: " in masts[1][1], masts)
        drawn = [b for b in lengths if b["on_axis"] == "yes"]
        first, second = seen["classes"][0]["panels"], seen["classes"][1]["panels"]
        check("8 the lengths in two panels, reads and bases, every class of the table that holds a read",
              [p[0] for p in first] == ["count", "weight"] and all(p[1] == sum(int(b["reads"]) > 0 for b in drawn) for p in first), [p[:2] for p in first])
        for panel in first:
            texts = {plain(m[1]): m[0] for m in panel[2]}
            check(f"8 {panel[0]}: median and N50 with their value, a dashed line at the provisional limit", texts == {
                f"median {figures['fragment_median']}": "no", f"N50 {figures['fragment_n50']}": "no", f"provisional limit {figures['fragment_floor']}": "yes"}, texts)
            check(f"8 {panel[0]}: the words of the marks do not overlap, and no line crosses them", not meet(panel[3], 0.5) and all(
                not (b[0] < m[2] < b[2] - 1) or m[2] <= b[0] + 6 or panel[2].index(m) > i
                for i, b in enumerate(panel[3]) for m in panel[2]), panel[3])
        low = sum(int(b["reads"]) for b in lengths if b["on_axis"] == "no" and int(b["length_from"]) < 100)
        high = sum(int(b["reads"]) for b in lengths if b["on_axis"] == "no" and int(b["length_from"]) >= 100)
        check("8 how many reads lie beyond the axis is said", f"{low} reads below 100" in seen["classes"][0]["beyond"]
              and f", {high} at or above" in seen["classes"][0]["beyond"], seen["classes"][0]["beyond"])
        check("8 the qualities, one panel with the median", len(second) == 1 and second[0][1] == sum(int(b["reads"]) > 0 for b in qualities)
              and [m[1] for m in second[0][2]] == [f"median {float(figures['median_read_quality']):g}"], second[0][:3])

        # ---- 9 to 12 --------------------------------------------------------------------------
        key, dots, lost = seen["other"]
        check("9 another hypothesis: the marks of loss are those of its copies", key != manifest["tables"] and
              sorted(d[0] for d in dots if d[2] == "yes") == sorted(set(lost) & set(means)), lost)
        widths, header, there, page_width = seen["paper"]
        check("10 on paper the tab in view is printed without the menu", header == "none" and there)
        check("10 no picture is wider than the page", len(widths) == 5 and all(0 < w <= 718.5 for w in widths) and max(widths) > 700, widths)
        crowd = seen["crowd"]
        check("11 at the density of a real panel no two names overlap", len(crowd["names"]) + len(crowd["without"]) == len(crowd["ringed"]) >= 40
              and not meet(crowd["names"], 0.5) and crowd["height"] <= crowd["screen"] / 2, (len(crowd["names"]), meet(crowd["names"], 0.5)[:3]))
        bitmaps, markup = seen["graphics"]
        check("12 vector graphics only, without the name of the sample", bitmaps == 0 and "<svg" in markup and CASE not in markup)
        kinds = {k: t for t in manifest["tables"] for k in [t["id"]]}
        check("12 the bitmaps of the old scripts are files of the case and are not in the report",
              not list(report.rglob("*region_coverage*")) and not list(report.rglob("*_hist.png")) and "region_coverage" not in kinds)
        check("12 no page error and nothing from outside", not seen["errors"] and not seen["outside"], seen["errors"][:3] + seen["outside"][:3])
    return finish()


def finish():
    print(f"test_report_quality_tab: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
