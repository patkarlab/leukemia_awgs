#!/usr/bin/env python3
"""
test_report_order.py

The order of the final report. Every part and every drawing is a block the
reader can move, and so is every row within its part: by a handle, by arrows
and by "to the top". The report is the constructed example
(tests/constructed_case/constructed_case.zip).

  1. the starting order         the drawing of a chromosome stands below the
                                copy number, that of an event and the circle
                                below the rearrangements, a drawing no part
                                names before the interpretation
  2. the arrows                 a part, a drawing and a row move one place or to
                                the top; the keyboard is enough, the reader stays
                                on the button and is told the new place
  3. the handle                 a part and a row are dragged to another place
  4. what keeps its place       the head, the failed checks, the line of the
                                reviewer and the small print
  5. the line below a row       what stands under a row goes with it
  6. saved and loaded           the order is saved with the selection; a selection
                                saved earlier has none and loads; the command line
                                prints the page of the browser
  7. "Standard order"           takes the order back
  8. a row or a drawing that comes later stands behind the one it follows in the
     standard order; one that is gone is left out
  9. on paper                   nothing to move with is printed

Usage
-----
  python3 tests/test_report_order.py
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
ROWS = {"cn_hypotheses": 1, "cn_changes": 3, "rearrangement_events": 3, "duplication_rows": 2, "variants_pass": 5,
        "germline_candidates": 3, "pgx_entries": 3, "methylation_classifiers": 2}
LOOK = r"""() => { const p = document.querySelector('article.fr'); return {
  children: Array.from(p.children).map(n => n.getAttribute('data-block') || '.' + (n.getAttribute('class') || '')),
  blocks: Array.from(p.querySelectorAll('[data-block]')).map(n => n.dataset.block),
  rows: Object.fromEntries(Array.from(p.querySelectorAll('tbody[data-rows]')).map(b => [b.dataset.rows, Array.from(b.children).filter(t => t.dataset.table || t.dataset.part).map(t => t.dataset.table ? t.dataset.table + '|' + t.dataset.key : t.dataset.part)])),
  under: Array.from(p.querySelectorAll('.fr-below')).map(t => [t.dataset.key, t.previousElementSibling.dataset.key]),
  said: document.getElementById('final-moved') ? document.getElementById('final-moved').textContent : null,
  focus: document.activeElement ? [document.activeElement.dataset.act || '', (document.activeElement.closest('.fr-move') || {dataset: {}}).dataset.moves || ''] : null,
  order: window.REPORT_PAGE ? JSON.parse(JSON.stringify(window.REPORT_PAGE.selection().order)) : null }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def bare(html):
    """The page without what stands on the screen only: the parts, in order."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def drive(report, given, earlier, folder):
    from playwright.sync_api import sync_playwright
    report, folder = Path(report).resolve(), Path(folder)
    seen = {"errors": [], "at": {}}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))

        def fresh():
            page.wait_for_selector("#final-body[data-drawings]", state="attached", timeout=90000)
            page.wait_for_timeout(250)

        def note(name):
            fresh()
            seen["at"][name] = page.evaluate(LOOK)

        def load(path):
            page.set_input_files("#selection-load", path)
            page.wait_for_timeout(900)
            page.evaluate("() => { document.getElementById('final-body').removeAttribute('data-drawings'); document.getElementById('final-open').click(); }")

        def press(moves, part, act):
            page.evaluate("() => document.getElementById('final-body').removeAttribute('data-drawings')")
            page.focus(f'.fr-move[data-moves="{moves}"][data-moves-in="{part}"] [data-act="{act}"]')
            page.keyboard.press("Enter")

        def drag(moves, part, onto, low):
            page.evaluate("() => document.getElementById('final-body').removeAttribute('data-drawings')")
            page.evaluate("""([moves, part, onto, low]) => {
              const h = Array.from(document.querySelectorAll('.fr-move')).find(m => m.dataset.moves === moves && m.dataset.movesIn === part).querySelector('.fr-handle');
              const to = document.querySelector(onto), box = to.getBoundingClientRect(), data = new DataTransfer();
              const send = (node, kind, y) => node.dispatchEvent(new DragEvent(kind, { bubbles: true, cancelable: true, dataTransfer: data, clientX: box.left + 5, clientY: y || 0 }));
              const y = low ? box.bottom - 2 : box.top + 2;
              send(h, 'dragstart'); send(to, 'dragover', y);
              window.shownDrop = document.querySelectorAll('.fr-drop-before, .fr-drop-behind').length;
              send(to, 'drop', y); }""", [moves, part, onto, low])
            fresh()
            return page.evaluate("() => window.shownDrop")

        page.goto(report.as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        load(given)
        note("start")
        seen["disabled"] = page.evaluate("() => document.getElementById('final-standard-order').disabled")
        press("variants", "", "move-up")
        note("up")
        press("drawing:circle", "", "move-top")
        note("top")
        first = seen["at"]["start"]["rows"]["variants"]
        press(first[2], "variants", "move-top")
        note("row top")
        press(first[0], "variants", "move-down")
        note("row down")
        summary = seen["at"]["start"]["rows"]["summary"]
        press(summary[-1], "summary", "move-up")
        note("summary line")
        seen["shown"] = [drag("germline", "", '[data-block="karyotype"]', False)]
        note("dragged")
        last = seen["at"]["row down"]["rows"]["variants"][-1]
        table, _bar, key = first[2].partition("|")
        seen["shown"].append(drag(last, "variants", f'tbody[data-rows="variants"] tr[data-table="{table}"][data-key="{key}"]', True))
        note("row dragged")
        press("drawing:genome", "", "move-top")
        note("strip")
        with page.expect_download() as saved:
            page.evaluate("() => document.getElementById('selection-save').click()")
        saved.value.save_as(str(folder / "saved.selection.json"))
        page.emulate_media(media="print")
        seen["paper"] = page.evaluate("""() => { const p = document.querySelector('article.fr').cloneNode(true); p.querySelectorAll('.fr-screen').forEach(n => n.remove());
          return { text: p.textContent, tools: Array.from(document.querySelectorAll('.fr-move, #final-order')).filter(n => n.getClientRects().length).length }; }""")
        page.emulate_media(media="screen")
        page.evaluate("() => { document.getElementById('final-body').removeAttribute('data-drawings'); document.getElementById('final-standard-order').click(); }")
        note("standard")
        load(str(folder / "saved.selection.json"))
        note("loaded")
        load(earlier)
        note("earlier")
        done = subprocess.run([sys.argv[6], str(REPO / "bin" / "render_final_report.py"), "--report", str(report),
                               "--selection", str(folder / "saved.selection.json"), "--out", str(folder / "final.html")], capture_output=True, text=True)
        seen["command"] = [done.returncode, done.stderr[-600:]]
        if not done.returncode:
            page.goto((folder / "final.html").as_uri())
            page.wait_for_timeout(500)
            seen["at"]["command"] = page.evaluate(LOOK)
            seen["command_text"] = page.evaluate("() => { const p = document.querySelector('article.fr').cloneNode(true); p.querySelectorAll('.fr-screen').forEach(n => n.remove()); return p.textContent; }")
        browser.close()
    (folder / "seen.json").write_text(json.dumps(seen))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(*argv[1:5])
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin"), str(REPO / "tests")]
    import final_report
    import final_sheet
    import test_report_sheet as sheet_test

    # ---- 8, by itself
    arranged = final_sheet.arranged
    check("8 without a saved order the standard order", arranged(["a", "b", "c"], None) == ["a", "b", "c"])
    check("8 the order of the reader", arranged(["a", "b", "c"], ["c", "a", "b"]) == ["c", "a", "b"])
    check("8 one that has come since stands behind the one it follows", arranged(["a", "b", "c", "d"], ["d", "a", "c"]) == ["d", "a", "b", "c"])
    check("8 a new first one stands first", arranged(["n", "a", "b"], ["b", "a"]) == ["n", "b", "a"])
    check("8 one that is gone or named twice is left out", arranged(["a", "b"], ["x", "b", "b", "a"]) == ["b", "a"])
    check("6 an order that is no order is none", final_sheet.order_of({"order": "x"}) == {"blocks": [], "rows": {}} == final_sheet.order_of({}))

    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)", python.is_file())
    if not python.is_file():
        return finish()
    with tempfile.TemporaryDirectory(prefix="report_order_") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        manifest = final_report.read_manifest(report)
        built = {t["id"]: t for t in manifest["tables"] if t["status"] == "built" and t["rows"]}
        made, choice = sheet_test.selections(report, manifest)
        chosen = next(s for n, s in made.items() if n.startswith("hypothesis"))
        tables = {i: chosen["tables"][choice["id"]] if i == choice["id"] else sheet_test.entries(report, built[i], range(n)) for i, n in ROWS.items() if i in built}
        chrom = next(iter(manifest["drawings"]["files"]["chrom"]))
        event = "event:rearrangement_events|" + tables["rearrangement_events"][0]["key"]
        chart = "chart:" + next(c["id"] for c in manifest["charts"] if c["status"] == "built")
        drawings = ["genome", "circle", "chromosome:" + chrom, event, chart]
        given, earlier = tmp / "given.selection.json", tmp / "earlier.selection.json"
        whole = dict(chosen, tables=tables, drawings=[], interpretations={"variants_pass": {tables["variants_pass"][0]["key"]: "made up words"}})
        whole["drawings"] = [{"id": d} for d in drawings] if not chosen.get("drawings") or isinstance(chosen["drawings"][0], dict) else drawings
        given.write_text(json.dumps(whole))
        earlier.write_text(json.dumps({k: v for k, v in whole.items() if k != "order"}))
        done = subprocess.run([str(python), __file__, "--drive", str(report), str(given), str(earlier), str(tmp), sys.executable], capture_output=True, text=True,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
        check("the browser moved the parts", done.returncode == 0, done.stderr[-700:])
        if done.returncode:
            return finish()
        seen = json.loads((tmp / "seen.json").read_text())
        saved = json.loads((tmp / "saved.selection.json").read_text())
    at = seen["at"]
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    start = at["start"]["blocks"]

    # ---- 1
    check("1 the starting order", start == ["summary", "karyotype", "changes", "drawing:chromosome:" + chrom, "rearrangements", "drawing:circle", "drawing:" + event, "variants",
                                            "germline", "drugs", "drawing:" + chart, "interpretation"], start)
    check("1 without a move the standard order cannot be asked for", seen["disabled"] is True and at["start"]["order"] == {"blocks": [], "rows": {}})

    # ---- 2
    n = start.index("variants")
    check("2 a part goes up one place", at["up"]["blocks"] == start[:n - 1] + ["variants", start[n - 1]] + start[n + 1:], at["up"]["blocks"])
    check("2 the reader stays on the button and is told the place", at["up"]["focus"] == ["move-up", "variants"] and at["up"]["said"].endswith(f": place {n} of {len(start)}"), (at["up"]["focus"], at["up"]["said"]))
    check("2 a drawing goes to the top, above the first part", at["top"]["blocks"] == ["drawing:circle"] + [b for b in at["up"]["blocks"] if b != "drawing:circle"], at["top"]["blocks"])
    check("2 at the top the reader is given the next button that works", at["top"]["focus"] == ["move-down", "drawing:circle"], at["top"]["focus"])
    rows = at["start"]["rows"]["variants"]
    check("2 a row goes to the top of its part", at["row top"]["rows"]["variants"] == [rows[2], rows[0], rows[1]] + rows[3:], at["row top"]["rows"]["variants"])
    check("2 a row goes down one place", at["row down"]["rows"]["variants"] == [rows[2], rows[1], rows[0]] + rows[3:], at["row down"]["rows"]["variants"])
    lines = at["start"]["rows"]["summary"]
    check("2 a line of the summary moves", at["summary line"]["rows"]["summary"] == lines[:-2] + [lines[-1], lines[-2]], at["summary line"]["rows"]["summary"])
    check("2 the rows of the other parts stay", all(at["row down"]["rows"][p] == at["start"]["rows"][p] for p in at["start"]["rows"] if p != "variants"))

    # ---- 3
    was = [b for b in at["summary line"]["blocks"] if b != "germline"]
    k = was.index("karyotype")
    check("3 a part is dragged before another", at["dragged"]["blocks"] == was[:k] + ["germline"] + was[k:], at["dragged"]["blocks"])
    was = at["row down"]["rows"]["variants"]
    check("3 a row is dragged behind another", at["row dragged"]["rows"]["variants"] == [was[0], was[-1]] + was[1:-1], at["row dragged"]["rows"]["variants"])
    check("3 the place it would take is shown while it is dragged", seen["shown"] == [1, 1], seen["shown"])
    check("2 the drawing of the genome leaves the copy number and stands where it is put", "drawing:genome" not in start and at["strip"]["blocks"][0] == "drawing:genome", at["strip"]["blocks"])

    # ---- 4
    def fixed(one):
        names = one["children"]
        first, last = names.index(one["blocks"][0]), names.index(one["blocks"][-1])
        return names[:first], names[last + 1:], all(not c.startswith(".") for c in names[first:last + 1])
    check("4 the head, the failed checks, the reviewer and the small print keep their places",
          all(fixed(at[n])[:2] == fixed(at["start"])[:2] and fixed(at[n])[2] for n in at if n != "command") and len(fixed(at["start"])[0]) >= 3 and fixed(at["start"])[1], fixed(at["start"]))

    # ---- 5
    check("5 what stands under a row goes with it", all(len(one["under"]) >= len(rows) and all(a == b for a, b in one["under"]) for one in at.values()))

    # ---- 6
    check("6 the order is saved with the selection", saved.get("order") == at["strip"]["order"] and saved["order"]["blocks"] and set(saved["order"]["rows"]) == {"variants", "summary"}, saved.get("order"))
    check("6 and loaded with it", at["loaded"]["blocks"] == at["strip"]["blocks"] and at["loaded"]["rows"] == at["strip"]["rows"], at["loaded"]["blocks"])
    check("6 a selection saved earlier loads in the standard order", at["earlier"]["blocks"] == start and at["earlier"]["rows"] == at["start"]["rows"], at["earlier"]["blocks"])
    check("6 the command line writes the page", seen["command"][0] == 0, seen["command"][1])
    if "command" in at:
        check("6 the command line prints the order of the browser", at["command"]["blocks"] == at["strip"]["blocks"] and at["command"]["rows"] == at["strip"]["rows"], at["command"]["blocks"])
        check("6 and the same words", bare(seen["command_text"]) == bare(seen["paper"]["text"]))

    # ---- 7
    check("7 the standard order is taken back", at["standard"]["blocks"] == start and at["standard"]["rows"] == at["start"]["rows"] and at["standard"]["order"] == {"blocks": [], "rows": {}}, at["standard"]["blocks"])

    # ---- 9
    check("9 nothing to move with is printed", seen["paper"]["tools"] == 0, seen["paper"]["tools"])
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
