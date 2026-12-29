"""
final_driver.py: what the browser tests of the final report share. The constructed example
(tests/constructed_case/constructed_case.zip) with a selection of its rows; a browser that
opens the final report and asks, changes, saves, loads and prints it; the command line on
the file it saved.

A test gives run() its own file name and its tasks and gets what the browser saw. The tasks
run in the test environment (REPORT_TEST_ENV; docs/REPORT_TESTS.md), which has the browser:
the file calls itself with --drive. A task is [name, what, ...]:

  ask     CODE            the value of a function of the page
  click   SELECTOR        a click, and the page as it is drawn again
  press   SELECTOR KEY    the element in focus and a key
  drag    SELECTOR DX     the pointer pressed on an element, moved DX px to the right, and let go
  type    SELECTOR TEXT   the text of a field, as a reader writes it
  paste   SELECTOR HTML TEXT
  load    FILE            a selection, and the final report opened again
  save    FILE
  paper                   the words of the page as it prints
  look    FILE            the page printed to FILE.pdf and the screen drawn to FILE.png, for a person
  show    FILE            another page: a file the command line wrote
  command FILE OUT        bin/render_final_report.py on a saved selection
  answer  yes|no          to the next questions of the page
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
ROWS = {"cn_hypotheses": 1, "cn_changes": 3, "cn_drivers": 3, "rearrangement_events": 3, "duplication_rows": 2, "variants_pass": 5,
        "germline_candidates": 3, "pgx_entries": 6, "methylation_classifiers": 2}
PAPER = r"""() => { const p = document.querySelector('article.fr').cloneNode(true); p.querySelectorAll('.fr-screen').forEach(n => n.remove()); return p.innerHTML; }"""


def words(html):
    """The words of a page, with a space for each mark."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", html.replace("<wbr>", ""))).strip()


def drive(report, tasks, out):
    from playwright.sync_api import sync_playwright
    if os.environ.get("FINAL_ONE"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})          # the browser inherits it
    report, seen, answers = Path(report).resolve(), {"errors": [], "questions": []}, {"say": "yes"}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True).new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))

        def question(d):
            seen["questions"].append(d.message)
            d.accept() if answers["say"] == "yes" else d.dismiss()
        page.on("dialog", question)
        page.goto(report.as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")

        def settled():
            page.wait_for_selector("#final-body[data-drawings]", state="attached", timeout=90000)
            page.wait_for_timeout(350)
        for name, what, *given in json.loads(Path(tasks).read_text()):
            if what == "ask":
                seen[name] = page.evaluate(given[0])
            elif what == "click":
                page.click(given[0])
                settled()
            elif what == "press":
                page.focus(given[0])
                page.keyboard.press(given[1])
                settled()
            elif what == "drag":
                page.locator(given[0]).scroll_into_view_if_needed()
                at = page.locator(given[0]).bounding_box()
                x, y = at["x"] + at["width"] / 2, at["y"] + at["height"] / 2
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x + given[1] / 2, y, steps=4)
                page.mouse.move(x + given[1], y, steps=4)
                page.mouse.up()
                settled()
            elif what == "type":
                page.fill(given[0], given[1])
                page.keyboard.press("Tab")
                page.wait_for_timeout(200)
            elif what == "paste":
                page.click(given[0])
                page.keyboard.press("ControlOrMeta+a")
                page.evaluate("""([html, text]) => { const d = new DataTransfer(); d.setData('text/html', html); d.setData('text/plain', text);
                  document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); document.activeElement.blur(); }""", given[1:])
                page.wait_for_timeout(200)
            elif what == "load":
                page.set_input_files("#selection-load", given[0])
                page.wait_for_timeout(900)
                page.evaluate("() => { document.getElementById('final-body').removeAttribute('data-drawings'); document.getElementById('final-open').click(); }")
                settled()
            elif what == "save":
                with page.expect_download() as saved:
                    page.evaluate("() => document.getElementById('selection-save').click()")
                saved.value.save_as(given[0])
            elif what == "paper":
                seen[name] = page.evaluate(PAPER)
            elif what == "look":
                Path(given[0]).parent.mkdir(parents=True, exist_ok=True)
                page.evaluate("() => window.scrollTo(0, 0)")
                page.screenshot(path=given[0] + ".png")
                page.pdf(path=given[0] + ".pdf", format="A4", prefer_css_page_size=True, print_background=True)
            elif what == "show":
                page.goto(Path(given[0]).as_uri())
                page.wait_for_timeout(400)
            elif what == "command":
                done = subprocess.run([os.environ["FINAL_PYTHON"], str(REPO / "bin" / "render_final_report.py"), "--report", str(report), "--selection", given[0], "--out", given[1]],
                                      capture_output=True, text=True)
                seen[name] = [done.returncode, done.stderr[-9000:]]
            elif what == "answer":
                answers["say"] = given[0]
        browser.close()
    Path(out).write_text(json.dumps(seen))
    return 0


def run(test, tasks_of, rows=None, one=False):
    """What the browser saw: {name: value}, or None without the environment. tasks_of(tmp,
    manifest, selection, report) gives the tasks and may change the selection, which is
    written to given.selection.json before they run. `one`: the browser is held to one processor."""
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin"), str(REPO / "tests")]
    import final_report
    import test_report_sheet as sheet_test
    env = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    if not (env / "bin" / "python").is_file():
        return None
    with tempfile.TemporaryDirectory(prefix="final_driver_") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        manifest = final_report.read_manifest(report)
        built = {t["id"]: t for t in manifest["tables"] if t["status"] == "built" and t["rows"]}
        made, choice = sheet_test.selections(report, manifest)
        chosen = next(s for n, s in made.items() if n.startswith("hypothesis"))
        given = dict(chosen, drawings=[], tables={i: chosen["tables"][choice["id"]] if i == choice["id"] else sheet_test.entries(report, built[i], range(n))
                                                  for i, n in (rows or ROWS).items() if i in built})
        tasks = tasks_of(tmp, manifest, given, report)
        (tmp / "given.selection.json").write_text(json.dumps(given))
        (tmp / "tasks.json").write_text(json.dumps(tasks))
        done = subprocess.run([str(env / "bin" / "python"), test, "--drive", str(report), str(tmp / "tasks.json"), str(tmp / "seen.json")], capture_output=True, text=True,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env / "browsers"), FINAL_PYTHON=sys.executable, FINAL_ONE="1" if one else ""))
        if done.returncode:
            return {"failed": done.stderr[-1500:]}
        seen = json.loads((tmp / "seen.json").read_text())
        seen["files"] = {p.name: p.read_text() for p in tmp.glob("*.*") if p.suffix in (".json", ".html") and p.name not in ("tasks.json", "seen.json")}
        return seen
