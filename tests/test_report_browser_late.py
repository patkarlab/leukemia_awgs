#!/usr/bin/env python3
"""
test_report_browser_late.py

The page of a case report loads its tables and its drawings file by file, and a
reader can ask for something before the file it rests on has arrived. This test
makes the files late on purpose: a script put into the page before its own holds
back the files that are named until the test lets them go. Nothing here depends
on how fast the machine is.

A reader's selection is made first with every file at hand: another hypothesis
than the one the report starts on, with its karyotype, a row of every table of
findings, the drawings of the genome, the circle, a chromosome and a gene. Then:

  1. one table, or one kind of drawing    every part of every tab is opened while
     file, is held back, each in its      it is missing: no error on the page, the
     turn                                 chosen hypothesis stays, and the final
                                          report does not appear half made. When the
                                          file arrives the chosen hypothesis, the
                                          chromosome the copy number level starts on
                                          and every word of the final report, with its
                                          karyotype, are those of the page that had
                                          every file; nothing "is no longer in the table"
  2. the table of the hypotheses is       the selection takes it over when the table
     held back and a selection loaded     arrives
  3. the same, and the selection saved    the file is written when the table arrives and
                                          names the chosen row with its lines
  4. the tables that follow are held      it is chosen at once, the last of two asked for
     back and another hypothesis chosen   one after the other counts, and nothing is asked;
                                          when the tables arrive, the included rows of the
                                          old one are named beside the page, not counted
  5. the files of the drawings are held   it opens when they arrive
     back and a change clicked

The report is the constructed example (tests/constructed_case/constructed_case.zip).
Without the environment with a browser (docs/REPORT_TESTS.md) the test fails and
says so.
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
HYP = "cn_hypotheses"
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


# In the page before its own scripts: holds back the data files whose address holds one
# of the names, and counts the files that are on their way.
HOLD = """(() => {
  let names = %s, coming = 0, still = 0;
  const held = [], put = Node.prototype.appendChild;
  function send(at, node) {
    coming += 1;
    ['load', 'error'].forEach(e => node.addEventListener(e, () => { coming -= 1; }));
    return put.call(at, node);
  }
  Node.prototype.appendChild = function (node) {
    if (node.tagName !== 'SCRIPT' || !node.src) { return put.call(this, node); }
    window.LATE.files.push(node.src);
    if (names.some(n => node.src.includes('/data/' + n))) { held.push([this, node]); return node; }
    return send(this, node);
  };
  window.LATE = { files: [], held: () => held.length,
    quiet: () => { still = coming ? 0 : still + 1; if (still > 4) { still = 0; return true; } return false; },
    release: () => { names = []; held.splice(0).forEach(([at, node]) => send(at, node)); } };
})();"""
FINAL = """() => { const n = document.querySelector('#final-body article.fr'); if (!n) { return null; }
  const c = n.cloneNode(true); c.querySelectorAll('.fr-screen').forEach(s => s.remove());
  return { text: c.textContent.replace(/\\s+/g, ' ').trim(), karyotype: ((n.querySelector('.fr-iscn') || {}).textContent || '').trim(),
           under: ((n.querySelector('[data-part="karyotype"] .fr-under') || {}).textContent || '').trim(), warnings: Array.from(n.querySelectorAll('.fr-warning li')).map(l => l.textContent) }; }"""
OPEN = "() => { document.getElementById('final-close').click(); document.getElementById('final-open').click(); }"
PARTS = "() => Array.from(document.querySelectorAll('.cr-tab[data-tab] > .cr-part[data-part]')).map(n => [n.parentNode.dataset.tab, n.dataset.part])"


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"late": {}, "outside": []}
    address = Path(report).resolve().as_uri() + "/index.html"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))

        def opened(names, into):
            """The page with the named files held back; its errors and questions go into `into`."""
            page = ctx.new_page()
            into.update(errors=[], asked=[])
            page.on("pageerror", lambda e: into["errors"].append(str(e)))
            page.on("console", lambda m: into["errors"].append(m.text) if m.type == "error" else None)

            def asked(dialog):
                into["asked"].append(dialog.message)
                dialog.accept()
            page.on("dialog", asked)
            page.add_init_script(HOLD % json.dumps(names))
            page.goto(address)
            page.wait_for_function("() => window.REPORT_PAGE")
            quiet(page)
            return page

        def quiet(page):
            page.wait_for_function("() => window.LATE.quiet()", timeout=120000)

        def act(page, script, given=None):
            """Does something as a click does it: an error is one of the page, not of this test."""
            page.evaluate("(given) => { window.setTimeout(() => { (" + script + ")(given); }, 0); }", given)
            quiet(page)

        def tour(page):
            """Every part of every tab, then the copy number level again."""
            for tab, part in page.evaluate(PARTS):
                act(page, "([t, p]) => { window.REPORT_PAGE.showTab(t, p); }", [tab, part])
            act(page, "() => { document.querySelectorAll('details[data-folded]').forEach(d => { d.open = true; }); window.REPORT_PAGE.showTab('copy_number'); }")

        def chosen(page):
            return page.evaluate("(id) => window.REPORT_PAGE.chosen()[id]", HYP)

        def chromosome(page):
            return page.evaluate("() => window.REPORT_PAGE.panels.state().chrom")

        def final(page):
            page.wait_for_selector("#final-body[data-drawings] article.fr", state="attached", timeout=120000)
            quiet(page)
            return page.evaluate(FINAL)

        def saved(page, name):
            with page.expect_download() as got:
                page.evaluate("() => window.LATE.release()")
            got.value.save_as(Path(out_json).parent / name)
            return json.loads((Path(out_json).parent / name).read_text())

        # the selection of a reader, made with every file at hand
        seen["first"] = first = {}
        page = opened([], first)
        tour(page)
        act(page, "([id, k]) => { window.REPORT_PAGE.choose(id, k); }", [HYP, plan["other"]])
        page.evaluate("""(ids) => { const at = window.REPORT_PAGE;
            ids.concat(['chromosome:' + at.panels.state().chrom]).forEach(id => { at.selection().setDrawing(id, true); }); }""", plan["drawings"])
        page.evaluate("""(tables) => { tables.forEach(id => {
            window.REPORT_PAGE.showTable(id);
            const box = document.querySelector('.rt[data-table="' + id + '"] tbody tr[data-key] input[type=checkbox]');
            if (box) { box.click(); } });
            document.querySelector('[data-act="include-chosen"]').click(); }""", plan["findings"])
        quiet(page)
        first["count"] = page.evaluate("(l) => l.map(id => window.REPORT_PAGE.selection().count(id))", plan["findings"])
        page.close()
        # one more page with every file: what the late ones must come to
        page = opened([], first)
        tour(page)
        first["chosen"], first["chromosome"] = chosen(page), chromosome(page)
        with page.expect_download() as got:
            page.evaluate("() => document.getElementById('selection-save').click()")
        file = Path(out_json).parent / "first.json"
        got.value.save_as(file)
        act(page, OPEN)
        first["final"], first["files"] = final(page), page.evaluate("() => window.LATE.files")
        first["counted"] = page.evaluate("() => document.getElementById('final-open').textContent")
        page.close()

        for name in [n for n in plan["late"] if any(n in f for f in first["files"])]:
            into = seen["late"][name] = {}
            page = opened([name], into)
            tour(page)
            act(page, OPEN)
            into["before"] = [chosen(page), page.evaluate(FINAL)]
            into["held"] = page.evaluate("() => window.LATE.held()")
            page.evaluate("() => window.LATE.release()")
            quiet(page)
            act(page, OPEN)
            into["final"], into["chosen"], into["chromosome"] = final(page), chosen(page), chromosome(page)
            page.close()

        # a selection loaded, then one saved, before the table of the hypotheses is there
        clean = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        kept, ctx = ctx, clean
        seen["loaded"] = into = {}
        page = opened([HYP + "/"], into)
        act(page, "() => { window.REPORT_PAGE.showTab('copy_number'); }")
        page.set_input_files("#selection-load", str(file))
        page.wait_for_function("(k) => window.REPORT_PAGE.chosen()['%s'] === k" % HYP, arg=plan["other"])
        quiet(page)
        act(page, "() => { document.getElementById('selection-save').click(); }")
        into["saved"] = saved(page, "early.json")["choices"]["chosen"]
        act(page, OPEN)
        into["final"], into["chosen"] = final(page), chosen(page)
        page.close()

        # another hypothesis while the tables that follow it are not there
        seen["choice"] = into = {}
        page = opened([t + "/" for t in plan["follow"]], into)
        act(page, "([id, a, b]) => { window.REPORT_PAGE.choose(id, a); window.REPORT_PAGE.choose(id, b); }", [HYP, plan["third"], plan["start"]])
        into["before"] = chosen(page)
        page.evaluate("() => window.LATE.release()")
        quiet(page)
        into["after"] = chosen(page)
        act(page, OPEN)
        into["final"] = final(page)
        into["counted"], into["held"] = page.evaluate("() => [document.getElementById('final-open').textContent, document.querySelectorAll('.fr-others li').length]")
        page.close()

        # a change clicked while the files of the drawings are not there
        seen["clicked"] = into = {}
        page = opened(["drawing/"], into)
        act(page, "() => { window.REPORT_PAGE.showTable('cn_changes'); }")
        into["row"] = page.evaluate("() => { const t = document.querySelector('.rt[data-table=\"cn_changes\"] tbody tr[data-key] td:last-child'); if (!t) { return false; } t.click(); return true; }")
        quiet(page)
        into["before"] = page.evaluate("() => { const s = window.REPORT_PAGE.panels.state(); return [s.chrom, s.gene]; }")
        page.evaluate("() => window.LATE.release()")
        quiet(page)
        into["after"] = page.evaluate("() => { const s = window.REPORT_PAGE.panels.state(); return [s.chrom, s.gene]; }")
        browser.close()
        del kept
    Path(out_json).write_text(json.dumps(seen))


def main():
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    if not python.is_file():
        print(f"FAIL  no environment with a browser at {env_dir}: see docs/REPORT_TESTS.md; test_report_browser_late: 0 passed, 1 failed")
        return 1
    sys.path.insert(0, str(BUILDER))
    import column_store
    import final_report
    with tempfile.TemporaryDirectory(prefix="report_browser_late_") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        manifest = final_report.read_manifest(report)
        specs = {t["id"]: t for t in manifest["tables"] if t["status"] == "built"}
        start = specs[HYP]["choice"]["start"]
        keys = column_store.read_columns(report / "data", HYP, specs[HYP]["files"], specs[HYP]["rows"])[specs[HYP]["key"][0]]
        others = [k for k in keys if k != start]
        driver = column_store.read_columns(report / "data", "cn_drivers", specs["cn_drivers"]["files"], specs["cn_drivers"]["rows"])
        findings = [t for t, s in specs.items() if (s.get("form") or {}).get("findings")]
        follow = [t for t in findings if (specs[t]["form"].get("follows") or {}).get("table") == HYP]
        kinds = sorted({"drawing/" + re.match(r"chr|[a-z]+_|[a-z]+[.]js", p.name).group(0) for p in (report / "data" / "drawing").iterdir()})
        plan = {"start": start, "other": others[0], "third": others[1], "findings": findings, "follow": follow,
                "drawings": ["genome", "circle", f"gene:{driver['region'][0]}|{driver['gene'][0]}"], "late": [t + "/" for t in specs] + kinds}
        out = tmp / "seen.json"
        env = dict(os.environ, REPORT_PLAN=json.dumps(plan), PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"))
        run = subprocess.run([str(python), __file__, "--drive", str(report), str(out)], env=env, capture_output=True, text=True)
        if run.returncode:
            print(f"FAIL  the page could not be driven: {(run.stdout + run.stderr)[-1500:]}")
            return 1
        seen = json.loads(out.read_text())

    first = seen["first"]
    check("nothing is asked of any host", not seen["outside"], seen["outside"][:3])
    check("the page with every file has no error", not first["errors"], first["errors"][:2])
    check("a row of every table that follows the choice is included", all(first["count"][findings.index(t)] for t in follow) and follow, dict(zip(findings, first["count"])))
    check("another hypothesis than the first is chosen", first["chosen"] == plan["other"] != start)
    check("its karyotype stands in the final report", len(first["final"]["karyotype"]) > 5 and f": {plan['other']} (" in first["final"]["under"], [first["final"]["karyotype"], first["final"]["under"], plan["other"]])
    check("nothing is missing from the page with every file", not first["final"]["warnings"], first["final"]["warnings"][:2])
    for name, got in seen["late"].items():
        check(f"{name} late: no error on the page", not got["errors"], got["errors"][:2])
        check(f"{name} late: the chosen hypothesis is not dropped before it arrives", got["before"][0] == plan["other"], got["before"][0])
        check(f"{name} late: no final report that is not whole", got["before"][1] is None or got["before"][1] == first["final"], str(got["before"][1])[:200])
        check(f"{name} late: the chosen hypothesis", got["chosen"] == plan["other"], got["chosen"])
        check(f"{name} late: the chromosome the level starts on", got["chromosome"] == first["chromosome"], [got["chromosome"], first["chromosome"]])
        check(f"{name} late: the karyotype and the hypothesis of the final report", [got["final"][k] for k in ("karyotype", "under", "warnings")] == [first["final"][k] for k in ("karyotype", "under", "warnings")],
              [got["final"]["under"], got["final"]["warnings"][:1]])
        check(f"{name} late: every word of the final report", got["final"]["text"] == first["final"]["text"])
    check("in every round files were held back, those of the hypotheses and of the genome among them", all(got["held"] for got in seen["late"].values()) and {HYP + "/", "drawing/base.js"} <= set(seen["late"]) and len(seen["late"]) > 20,
          [n for n, got in seen["late"].items() if not got["held"]])

    got = seen["loaded"]
    check("a selection loaded early: no error", not got["errors"], got["errors"][:2])
    check("a selection loaded early: its hypothesis", got["chosen"] == plan["other"] and got["final"]["karyotype"] == first["final"]["karyotype"] and not got["final"]["warnings"], got["final"]["warnings"][:2])
    lines = specs[HYP]["form"]["choice"]["lines"]
    check("a selection saved early names the chosen row with its lines", got["saved"][HYP]["key"] == plan["other"] and sorted(got["saved"][HYP]["lines"]) == sorted(lines), got["saved"][HYP])
    got = seen["choice"]

    def number(text):
        return int(re.search(r"\d+", text).group())
    check("another hypothesis early: no error", not got["errors"], got["errors"][:2])
    check("another hypothesis early: it is chosen at once, the last one counts, and nothing is asked", got["before"] == got["after"] == plan["start"] and not got["asked"], [got["before"], got["after"], got["asked"]])
    check("another hypothesis early: when the tables are there, the rows of the hypothesis of before are named beside the page and not counted",
          got["held"] > 0 and not got["final"]["warnings"] and number(got["counted"]) == number(first["counted"]) - got["held"], [got["held"], got["counted"], first.get("counted"), got["final"]["warnings"][:2]])
    got = seen["clicked"]
    check("a change clicked early opens when the drawings arrive", got["row"] and not got["errors"] and got["before"] == [None, None] and got["after"] != [None, None], got)
    print(f"test_report_browser_late: {PASSES} passed, {len(FAILURES)} failed")
    for line in FAILURES[:40]:
        print(f"FAIL  {line}"[:700])
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        drive(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main())
