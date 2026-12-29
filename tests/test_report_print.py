#!/usr/bin/env python3
"""
test_report_print.py

The final report on paper, A4 upright, printed by the browser from the page of
the case report and by bin/render_final_report.py from the saved selection. The
report is the constructed example (tests/constructed_case/constructed_case.zip):
a made up report that no patient ever was. Many rows of every table of findings
are included, each with a long interpretation, the chosen hypothesis, and
drawings of every kind.

  1. body text                  nothing smaller than 8 points
  2. the labels of the drawings nothing smaller than 6 points, none cut by the
                                edge of its drawing
  3. no text is cut             none runs out of its cell or off the page
  4. no row of a table, no drawing, not the head, the circle or the foot is
     split between two pages; no heading stands alone at the end of a page
  5. the browser and the command line print the same: every box of the page at
     the same place, the same number of pages, the same words on each
  6. a chart is not drawn larger than it is made; a small one stays small
  7. no error of the page, nothing from outside

Usage
-----
  python3 tests/test_report_print.py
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
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
PASSES, FAILURES = 0, []
WIDTH = 718        # the width of the paper within its margins, in px
KINDS = ("genome", "circle", "chromosome", "gene", "event", "chart")
LONG = "what the reader makes of this finding, in made up words that go on for longer than one line of the page takes; " * 3 + "end"
WORD = "MADEUPWORDWITHOUTASPACE" * 8

MEASURE = r"""() => {
  const root = document.querySelector('article.fr'), page = root.getBoundingClientRect(), out = { width: page.width, labels: [], cut: [], small: [], wide: [], boxes: [], charts: [] };
  const mine = n => !n.closest('.fr-screen');
  root.querySelectorAll('svg text, svg tspan').forEach(t => {
    if (!mine(t) || !Array.from(t.childNodes).some(n => n.nodeType === 3 && n.nodeValue.trim())) { return; }
    const m = t.getScreenCTM(), d = t.closest('[data-drawing-of]'), of = d ? d.dataset.drawingOf : 'the circle of the head', b = t.getBoundingClientRect(), v = t.ownerSVGElement.getBoundingClientRect();
    out.labels.push([of, Math.hypot(m.b, m.d) * parseFloat(getComputedStyle(t).fontSize) * 0.75, t.textContent]);
    if (b.width && (b.left < v.left - 1 || b.right > v.right + 1 || b.top < v.top - 2 || b.bottom > v.bottom + 2)) { out.cut.push([of, t.textContent]); }
  });
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const p = n.parentElement;
    if (!n.nodeValue.trim() || p.closest('svg') || !mine(p)) { continue; }
    const size = parseFloat(getComputedStyle(p).fontSize) * 0.75, cell = p.closest('td, th'), r = document.createRange();
    if (size < 7.99) { out.small.push([size, n.nodeValue]); }
    r.selectNodeContents(n);
    const right = Math.min(page.right, cell ? cell.getBoundingClientRect().right : page.right);
    /* A space that hangs over the end of a line is no text. */
    if (Array.from(r.getClientRects()).some(b => b.width > 4 && (b.right > right + 1 || b.left < page.left - 1))) { out.wide.push([p.tagName + '.' + p.className, n.nodeValue.slice(0, 60)]); }
  }
  root.querySelectorAll('*').forEach(e => {
    if (!mine(e) || e.ownerSVGElement) { return; }
    const b = e.getBoundingClientRect();
    out.boxes.push([e.tagName + '.' + (e.getAttribute('class') || '').split(' ').filter(c => c && ['fr-field', 'fr-typed'].indexOf(c) < 0).join(' '), +(b.left - page.left).toFixed(1), +(b.top - page.top).toFixed(1), +b.width.toFixed(1), +b.height.toFixed(1)]);
  });
  root.querySelectorAll('[data-drawing-of^="chart:"] svg').forEach(s => out.charts.push([parseFloat(s.getAttribute('width')), s.getBoundingClientRect().width]));
  return out; }"""

# A name at the upper and at the lower edge of everything that may not be split,
# to be looked for on the pages of the print.
MARK = r"""() => {
  const root = document.querySelector('article.fr'), held = {};
  root.querySelectorAll('tr, .fr-ring, .fr-head, .fr-drawing svg, .fr-foot, .fr-heading').forEach((e, i) => {
    if (e.closest('.fr-screen')) { return; }
    const drawn = e.tagName === 'svg', at = e.tagName === 'TR' ? e.cells[0] : e;
    held[i] = [drawn ? 'svg' : e.tagName === 'TR' ? 'tr' : e.className, e.textContent.slice(0, 60)];
    ['S', 'E'].forEach(edge => {
      if (drawn) {
        const t = document.createElementNS('http://www.w3.org/2000/svg', 'text'), v = e.viewBox.baseVal;
        t.setAttribute('x', v.x + 2); t.setAttribute('y', edge === 'S' ? v.y + 8 : v.y + v.height - 1);
        t.setAttribute('font-size', 6); t.setAttribute('fill-opacity', '0.01'); t.textContent = 'Q' + edge + i + 'Q'; e.appendChild(t);
        return;
      }
      const s = document.createElement('span');
      s.textContent = 'Q' + edge + i + 'Q';
      s.style.cssText = 'position:absolute;left:0;font-size:3px;line-height:3px;opacity:0.01;' + (edge === 'S' ? 'top:0' : 'bottom:0');
      if (getComputedStyle(e).position === 'static') { e.style.position = 'relative'; }
      at.appendChild(s);
    });
  });
  return held; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def printed(page, path):
    page.pdf(path=str(path), format="A4", prefer_css_page_size=True, print_background=True)
    done = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True)
    return done.stdout.split("\f")[:-1]


def drive(report, given, folder):
    """In the browser: loads the selection, adds the drawings, prints, saves the
    selection, prints the page of the command line, measures both."""
    from playwright.sync_api import sync_playwright
    report, folder = Path(report).resolve(), Path(folder)
    seen = {"errors": [], "outside": [], "pages": {}}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1500, "height": 950}, accept_downloads=True)
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.goto(report.as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        page.set_input_files("#selection-load", given)
        page.wait_for_timeout(1500)
        drawings = json.loads(Path(given).read_text())["wanted_drawings"]
        page.evaluate("(list) => list.forEach(d => window.REPORT_PAGE.selection().setDrawing(d, true))", drawings)
        page.click("#final-open")
        page.wait_for_selector("#final-body[data-drawings]", state="attached", timeout=90000)
        page.click("#final-close")
        with page.expect_download() as saved:
            page.click("#selection-save")
        saved.value.save_as(str(folder / "saved.selection.json"))
        done = subprocess.run([sys.argv[5], str(REPO / "bin" / "render_final_report.py"), "--report", str(report),
                               "--selection", str(folder / "saved.selection.json"), "--out", str(folder / "final.html")],
                              capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(done.stderr)
        page.click("#final-open")
        page.wait_for_selector("#final-body[data-drawings]", state="attached", timeout=90000)
        page.wait_for_timeout(1000)
        other = ctx.new_page()
        other.goto((folder / "final.html").as_uri())
        for name, one in (("browser", page), ("command", other)):
            pages = printed(one, folder / f"{name}.pdf")
            one.emulate_media(media="print")
            one.set_viewport_size({"width": WIDTH, "height": 1040})
            one.wait_for_timeout(300)
            got = one.evaluate(MEASURE)
            held = one.evaluate(MARK)
            one.emulate_media(media=None)
            got.update(words=[sorted(set(t.split())) for t in pages], held=held, marked=printed(one, folder / "marked.pdf"),
                       drawings=one.eval_on_selector_all(".fr-drawing", "l => l.map(n => n.dataset.drawingOf)"))
            seen["pages"][name] = got
        browser.close()
    (folder / "seen.json").write_text(json.dumps(seen))
    return 0


def a_selection(report, manifest):
    """Many rows of every table of findings, one of every other table, the
    chosen hypothesis, long words of the reader, and the drawings to add."""
    import test_report_sheet as sheet_test
    built = {t["id"]: t for t in manifest["tables"] if t["status"] == "built" and t["rows"]}
    made, choice = sheet_test.selections(report, manifest)
    tables = {i: sheet_test.entries(report, t, range(12 if (t["form"] or {}).get("findings") else 1)) for i, t in built.items() if i != choice["id"]}
    chosen = next(s for n, s in made.items() if n.startswith("hypothesis"))
    tables[choice["id"]] = chosen["tables"][choice["id"]]
    files = manifest["drawings"]["files"]
    regions = [e["key"].split("|")[0] for i in ("gene_segments",) for e in sheet_test.entries(report, built[i], range(12))] if "gene_segments" in built else []
    events = [e["key"] for e in tables.get("rearrangement_events", [])]
    wanted = (["genome", "circle"] + [f"chromosome:{c}" for c in list(files["chrom"])[:2]] + [f"gene:{r}|{r}" for r in dict.fromkeys(regions)]
              + [f"event:rearrangement_events|{k}" for k in events] + ["chart:" + c["id"] for c in manifest["charts"] if c["status"] == "built"])
    return dict(chosen, tables=tables, wanted_drawings=wanted,
                interpretations={i: {rows[0]["key"]: LONG, rows[-1]["key"]: WORD} for i, rows in tables.items()},
                signed={"diagnosis": "A made-up final diagnosis with t(A;B)(p4;p3)", "reviewer": "a made-up reader", "date": "a made-up day"},
                case_interpretation=LONG + "\n" + WORD, big_circle=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2], argv[3])
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin"), str(REPO / "tests")]
    import final_report
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)", python.is_file())
    if not python.is_file():
        return finish()
    with tempfile.TemporaryDirectory(prefix="report_print_") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        given = tmp / "given.selection.json"
        given.write_text(json.dumps(a_selection(report, final_report.read_manifest(report))))
        done = subprocess.run([str(python), __file__, "--drive", str(report), str(given), str(tmp), sys.executable], capture_output=True, text=True,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
        check("the browser opened, saved and printed the final report", done.returncode == 0, done.stderr[-600:])
        if done.returncode:
            return finish()
        seen = json.loads((tmp / "seen.json").read_text())
    for name, got in seen["pages"].items():
        kinds = {d.partition(":")[0] for d in got["drawings"]}
        check(f"{name}: the page is as wide as the paper, with drawings of every kind",
              abs(got["width"] - WIDTH) < 0.6 and kinds == set(KINDS), (got["width"], sorted(kinds)))
        check(f"1 {name}: no text smaller than 8 points", not got["small"], got["small"][:4])
        least = min(got["labels"], key=lambda t: t[1])
        check(f"2 {name}: no label of a drawing smaller than 6 points", len(got["labels"]) > 300 and least[1] >= 6, least)
        check(f"2 {name}: no label is cut by the edge of its drawing", not got["cut"], got["cut"][:4])
        check(f"3 {name}: no text runs out of its cell or off the page", not got["wide"], got["wide"][:4])
        on = {}
        for n, text in enumerate(got["marked"]):
            for edge, one in re.findall(r"Q([SE])(\d+)Q", text):
                on.setdefault(one, {"S": set(), "E": set()})[edge].add(n)
        there = {i: v for i, v in on.items() if v["S"] and v["E"]}
        split = [got["held"][i] for i, v in there.items() if not v["S"] & v["E"]]
        what = {got["held"][i][0].split()[0] for i in there}
        check(f"4 {name}: no row, drawing, head, circle or foot is split between two pages", not split, split[:4])
        check(f"4 {name}: every kind of them was looked for on the pages",
              {"tr", "svg", "fr-ring", "fr-head", "fr-foot", "fr-heading"} <= what and len(there) > 0.9 * len(got["held"]), (what, len(there), len(got["held"])))
        order = sorted(there, key=int)
        alone = [got["held"][i] for i, after in zip(order, order[1:])
                 if got["held"][i][0].startswith("fr-heading") and got["held"][after][0] == "tr" and not there[i]["E"] & there[after]["S"]]
        check(f"4 {name}: no heading stands alone at the end of a page", not alone, alone[:3])
        check(f"6 {name}: no chart is drawn larger than it is made", got["charts"] and all(w <= min(made, WIDTH) + 1 for made, w in got["charts"]), got["charts"])
    one, two = seen["pages"]["browser"], seen["pages"]["command"]
    moved = [(a, b) for a, b in zip(one["boxes"], two["boxes"]) if a[0] != b[0] or any(abs(x - y) > 0.5 for x, y in zip(a[1:], b[1:]))]
    check("5 every box of the page at the same place", len(one["boxes"]) == len(two["boxes"]) > 800 and not moved, moved[:2])
    check("5 the same pages with the same words", len(one["words"]) == len(two["words"]) > 5 and one["words"] == two["words"],
          (len(one["words"]), len(two["words"]), [sorted(set(a) ^ set(b))[:6] for a, b in zip(one["words"], two["words"]) if a != b][:3]))
    check("7 no page error and nothing from outside", not seen["errors"] and not seen["outside"], seen["errors"][:3] + seen["outside"][:3])
    return finish()


def finish():
    print(f"test_report_print: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
