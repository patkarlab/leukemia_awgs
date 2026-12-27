#!/usr/bin/env python3
"""
test_report_overview.py

The Overview, the index of IGV pages, the links to published files and the
pictures of a tab that belong to no row, in the report of a case. The report
is the constructed example (tests/constructed_case/constructed_case.zip): a
made up report that no patient ever was.

The asset table of the Overview (assets/report_overview.tsv)
------------------------------------------------------------
   1. the table of the repository            loads; every tab with a table is
                                             in the block of tabs
   2. a row that does not hold               refused, with the reason
What the report states
----------------------
   3. every figure of the Overview           is what the published files say,
                                             read here by code of its own
   4. a run whose commit is not known        the Overview says so, drawn as
                                             the asset table asks
   5. the index of IGV pages                 one row per page of the report;
                                             a row that says it is opened by
                                             rows is the page those rows link
   6. the list of files                      the way from the report to each
                                             file leads to that file
The check of a report
---------------------
   7. as built                               passes
   8. a figure of the Overview changed, a    fails
      picture of a tab exchanged
In the browser
--------------
   9. every link of the Overview             opens the tab that holds what it
                                             states
  10. another hypothesis is chosen           the lines of the Overview are
                                             those of that hypothesis
  11. a row is included                      the Overview counts it on its tab
  12. a page of the index is opened          it draws; a file link is the file
  13. the tab                                fits a window of 1500 by 1080; no
                                             error, and nothing from outside

What every final report states (assets/report_final.tsv)
--------------------------------------------------------
  14. the table of the repository            loads; a row that does not hold is
                                             refused, with the reason

Usage
-----
  python3 tests/test_report_overview.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import unquote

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
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def drive(report, out_json):
    """Run by the Python of the test environment."""
    from playwright.sync_api import sync_playwright
    report = Path(report).resolve()
    seen = {"errors": [], "outside": [], "links": []}
    state = """() => ({ chosen: Array.from(document.querySelectorAll('[data-chosen-column]')).map(n => [n.getAttribute('data-chosen-column'), n.textContent]),
        included: Array.from(document.querySelectorAll('[data-included-tab]')).map(n => [n.getAttribute('data-included-tab'), n.textContent]) })"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1500, "height": 1080})
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.goto(f"file://{report}/index.html#tab=overview")
        page.wait_for_selector(".ov-block")
        page.wait_for_timeout(500)
        seen["height"] = page.evaluate("() => document.documentElement.scrollHeight")
        seen["start"] = page.evaluate(state)
        count = page.locator(".ov [data-goto]").count()
        for n in range(count):
            page.evaluate("() => window.REPORT_PAGE.showTab('overview')")
            link = page.locator(".ov [data-goto]").nth(n)
            wanted = link.get_attribute("data-goto")
            link.click()
            seen["links"].append([wanted, page.evaluate(
                "(tab) => !document.querySelector('section.cr-tab[data-tab=\"' + tab + '\"]').hidden", wanted)])
        page.evaluate("() => window.REPORT_PAGE.showTab('copy_number')")
        radios = page.locator('.rt[data-table="cn_hypotheses"] input.rt-radio')
        radios.nth(1).click()
        page.wait_for_timeout(500)
        seen["key"] = page.evaluate("() => window.REPORT_PAGE.chosen()")
        page.evaluate("() => window.REPORT_PAGE.showTab('igv')")
        page.wait_for_selector('.rt[data-table="igv_index"] tbody tr[data-key]')
        page.locator('.rt[data-table="igv_index"] tbody td.rt-include input').nth(1).check()
        href = page.locator('.rt[data-table="igv_index"] tbody a').nth(1).get_attribute("href")
        page.evaluate("() => window.REPORT_PAGE.showTab('files')")
        page.wait_for_selector('.rt[data-table="published_files"] tbody tr[data-key]')
        seen["files"] = page.evaluate("""() => Array.from(document.querySelectorAll('.rt[data-table="published_files"] tbody a'))
            .map(a => [a.textContent, a.href])""")
        page.evaluate("() => window.REPORT_PAGE.showTab('overview')")
        page.wait_for_timeout(300)
        seen["after"] = page.evaluate(state)
        page.goto(f"file://{report}/{href}")
        page.wait_for_function("() => typeof igvBrowser !== 'undefined' && igvBrowser && [].concat(igvBrowser.currentLoci()).length > 0",
                               timeout=30000)
        seen["igv"] = page.evaluate("() => [].concat(igvBrowser.currentLoci()).map(String)")
        browser.close()
    Path(out_json).write_text(json.dumps(seen))
    return 0


def rows_of(path):
    lines = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    return [dict(zip(lines[0], cells)) for cells in lines[1:]]


def asset_table(tmp):
    import overview
    import report_config
    cfg = report_config.ReportConfig(REPO / "assets")
    blocks = overview.read(REPO / "assets", cfg)
    check("1 the table of the repository loads", bool(blocks))
    kinds = {b["shape"] for b in blocks}
    check("1 it has lines, rows and the tabs", {"lines", "rows", "tabs"} <= kinds, kinds)
    head = (REPO / "assets" / overview.FILE).read_text().splitlines()
    head = [ln for ln in head if not ln.startswith("#")]
    at = {name: n for n, name in enumerate(head[0].split("\t"))}
    assets = tmp / "assets"
    assets.mkdir()

    def refused(item, column, value):
        lines = []
        for ln in head:
            cells = ln.split("\t")
            if cells[at["item"]] == item:
                cells[at[column]] = value
            lines.append("\t".join(cells))
        (assets / overview.FILE).write_text("\n".join(lines) + "\n")
        try:
            overview.read(assets, cfg)
        except (overview.OverviewError, report_config.ConfigError) as exc:
            return str(exc)
        return None

    check("2 the table as it is, copied, loads", refused("no such item", "tab", "x") is None)
    for what, item, column, value, said in (
            ("a figure that links to a tab without its table", "sex", "tab", "files", "links to"),
            ("a tab that is not one", "sex", "tab", "nowhere", "no tab"),
            ("a table that is not one", "sex", "value", "cell nothing.sex", "no table"),
            ("a value that is not read", "sex", "value", "the sex", "not read"),
            ("a look that is not one", "sex", "look", "loud", "look is"),
            ("a word of the report that is not one", "builder", "value", "report weather", "one of"),
            ("a shape that is not one", "sex", "shape", "round", "shape is"),
            ("a width beyond the screen", "sex", "width", "13", "width")):
        got = refused(item, column, value)
        check(f"2 {what} is refused", got is not None and said in got, got)

    # what every final report states
    final = overview.read_final(REPO / "assets", cfg)
    check("14 the table of what every final report states loads, with its three parts",
          final["sample"] and final["versions"] and len(final["filters"]) >= 5)
    lines = [ln for ln in (REPO / "assets" / overview.FINAL_FILE).read_text().splitlines() if not ln.startswith("#")]
    at = {name: n for n, name in enumerate(lines[0].split("\t"))}
    for what, item, column, value, said in (
            ("a part that is not one", "sex", "part", "middle", "part is"),
            ("a table of the filters that is not one", "filters", "value", "nothing", "no table"),
            ("a value that is not read", "sex", "value", "the sex", "not read"),
            ("a value of the chosen row", "sex", "value", "chosen cn_hypotheses.purity", "chosen row"),
            ("two items at one place", "sex", "order", "2", "twice")):
        cells = [ln.split("\t") for ln in lines]
        for row in cells:
            if row[at["item"]] == item:
                row[at[column]] = value
        (assets / overview.FINAL_FILE).write_text("\n".join("\t".join(row) for row in cells) + "\n")
        try:
            overview.read_final(assets, cfg)
            got = None
        except (overview.OverviewError, report_config.ConfigError) as exc:
            got = str(exc)
        check(f"14 {what} is refused", got is not None and said in got, got)
    return cfg


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2])
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(BUILDER), str(REPO / "bin")]
    import column_store
    import final_report

    with tempfile.TemporaryDirectory(prefix="report_overview_") as folder:
        tmp = Path(folder)
        asset_table(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        top = tmp / "constructed_case"
        report, published = top / "report", top / "published"
        manifest = final_report.read_manifest(report)
        by_id = {t["id"]: t for t in manifest["tables"]}

        def cells(tid):
            t = by_id[tid]
            return column_store.read_columns(report / "data", tid, t["files"], t["rows"])

        blocks = {b["id"]: b for b in manifest["overview"]}
        items = {(b["id"], i["id"]): i for b in manifest["overview"] for i in b["items"]}

        # ---- 3: against the published files, read here ---------------------------
        def one(path):
            return rows_of(next(published.glob(path)))
        sex, status = one("t2t/qc/*/*.sample_sex.tsv")[0], one("t2t/qc/*/*.enrichment_status.tsv")[0]
        reads, checks = one("t2t/qc/*/*.readlen_qscore.tsv")[0], one("pipeline_info/checks/*/*.pipeline_checks.tsv")
        versions = one("pipeline_info/software_versions.tsv")
        failed = [r["check"] for r in checks if r["status"] == "failed"]
        commit = [r["version"] for r in versions if r["tool"] == "pipeline commit"][0]
        for (block, item), want in {
                ("quality", "sex"): sex["sex"], ("quality", "sex_depth"): sex["sex_from_depth"],
                ("quality", "enrichment"): status["depth_check"],
                ("quality", "not_assessed"): str(len(one("t2t/qc/*/*.not_assessed.tsv"))),
                ("quality", "depth"): reads["panel_median_region_depth"],
                ("quality", "below"): reads["n_regions_below_15x"], ("quality", "n50"): reads["read_length_N50_bp"],
                ("checks", "failed"): str(len(failed)), ("checks", "which"): ", ".join(failed) or "none",
                ("checks", "passed"): str(sum(r["status"] == "passed" for r in checks)),
                ("checks", "commit"): commit, ("checks", "builder"): manifest["builder"]}.items():
            check(f"3 {block}.{item} is what the published file says",
                  items[(block, item)]["value"]["text"] == want, (items[(block, item)]["value"], want))
        sheet = [[r["item"], r["value"]] for r in one("pipeline_info/cases/*/*.sample_sheet.tsv")
                 if r["value"] != "not stated"]
        check("3 the sample sheet: what it states and no more", blocks["sheet"]["items"][0]["rows"] == sheet)
        events = cells("rearrangement_events")
        first = blocks["events"]["items"][0]
        start = [n for n, v in enumerate(events["default_view"]) if v == "yes"]
        check("3 the events are those of the default view",
              sorted(first["rows"]) == sorted([events[c][n] for c in first["columns"]] for n in start)
              and len(start) > 0, first["rows"])
        chosen = items[("copy_number", "iscn_k")]["value"]
        hypotheses = cells("cn_hypotheses")
        check("3 the lines of the chosen hypothesis, and of each that can be chosen",
              chosen["texts"] == dict(zip(hypotheses["hypothesis"], hypotheses["iscn_karyotype"]))
              and chosen["text"] == chosen["texts"][by_id["cn_hypotheses"]["choice"]["start"]])
        said = {t["tab"]: t["tables"] for t in blocks["tabs"]["items"][0]["tabs"]}
        check("3 every tab with a table is counted, with the rows its tables start on and hold",
              set(said) == {t["tab"] for t in manifest["tables"]} and
              all((x["start"], x["rows"]) == (by_id[x["id"]]["default_rows"], by_id[x["id"]]["rows"])
                  for tables in said.values() for x in tables), said)

        # ---- 4 ---------------------------------------------------------------------
        check("4 a run whose commit is not known: failed, and drawn so",
              "pipeline_commit" in failed and items[("checks", "commit")]["under"]["text"] == "failed"
              and items[("checks", "commit")]["style"] == "strong" and items[("checks", "failed")]["style"] == "strong")

        # ---- 5 ---------------------------------------------------------------------
        index = cells("igv_index")
        there = sorted(p.relative_to(report / "igv").as_posix() for p in (report / "igv").rglob("*.html"))
        check("5 one row per page of the report", sorted(index["page"]) == there, len(there))
        wanted = {}
        for name in ("junctions", "duplications", "variants_pass"):
            table = cells(name)
            for column in by_id[name]["links"]:
                for n, page in enumerate(table[column]):
                    if (report / by_id[name]["links"][column]["folder"] / page).is_file():
                        wanted.setdefault(f"{by_id[name]['links'][column]['folder'][4:]}/{page}", set()).add((name, n))
        check("5 the rows that open a page are counted as the links stand",
              all(int(n) == len(wanted.get(page, ())) for page, n in zip(index["page"], index["rows"]))
              and len(wanted) > 5, list(zip(index["page"], index["rows"]))[:6])

        # ---- 6 ---------------------------------------------------------------------
        files = cells("published_files")["path"]
        check("6 the way from the report leads to the published files", manifest["published"]
              and [p for p in files if not (report / manifest["published"] / p).exists()] == [], manifest["published"])

        # ---- 7, 8 --------------------------------------------------------------------
        def checked(target):
            rules = [part for file in sorted((top / "rules").iterdir()) for part in ("--rule-file", {
                "constructed_panel_copy_number_intervals.bed": "hg38", "constructed_panel_pgx_genes_hg38.bed":
                "pgx_genes_hg38"}.get(file.name, file.stem) + f"=rules/{file.name}")]
            return subprocess.run([sys.executable, str(REPO / "bin" / "check_report_interactive.py"), "--case-report",
                                   str(target), "--inputs", "inputs.tsv", "--assets", "assets", "--vendor",
                                   str(REPO / "assets" / "vendor"), "--case", CASE, *rules], cwd=top,
                                  capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        done = checked(report)
        check("7 the report passes its check", done.returncode == 0, done.stdout[-500:] + done.stderr[-300:])
        bent = tmp / "bent"
        shutil.copytree(report, bent)
        path = bent / "data" / "manifest.js"
        text = path.read_text()
        held = json.loads(text.strip()[len(final_report.MANIFEST_CALL):-2])
        for block in held["overview"]:
            for item in block["items"]:
                if (block["id"], item["id"]) == ("checks", "failed"):
                    item["value"]["text"] = "0"
        path.write_text(f"{final_report.MANIFEST_CALL}{json.dumps(held)});\n")
        done = checked(bent)
        check("8 a figure of the Overview that the tables do not say fails",
              done.returncode != 0 and "overview" in done.stdout + done.stderr, done.stdout[-500:])
        held = json.loads(text.strip()[len(final_report.MANIFEST_CALL):-2])
        held["final"]["versions"][0]["text"] = "another commit"
        path.write_text(f"{final_report.MANIFEST_CALL}{json.dumps(held)});\n")
        done = checked(bent)
        check("8 a version of the final report that the tables do not say fails",
              done.returncode != 0 and "final report" in done.stdout + done.stderr, done.stdout[-500:])
        path.write_text(text)
        pictures = [p for p in manifest["tab_pictures"] if p["status"] == "built"]
        check("8 the pictures of the tabs are in the report", len(pictures) >= 2, pictures)
        shutil.copyfile(bent / pictures[0]["file"], bent / pictures[1]["file"])
        done = checked(bent)
        check("8 a picture of a tab that is another file fails",
              done.returncode != 0 and pictures[1]["id"] in done.stdout + done.stderr, done.stdout[-500:])

        # ---- 9 to 13 -------------------------------------------------------------------
        env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
        python = env_dir / "bin" / "python"
        check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)",
              python.is_file())
        if python.is_file():
            out = tmp / "seen.json"
            done = subprocess.run([str(python), __file__, "--drive", str(report), str(out)], capture_output=True,
                                  text=True, env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
            check("the browser went through the page", done.returncode == 0, done.stderr[-900:])
            if done.returncode == 0:
                seen = json.loads(out.read_text())
                check("9 every link of the Overview opens its tab", len(seen["links"]) >= len(items)
                      and all(ok for _tab, ok in seen["links"]), seen["links"])
                key = seen["key"]["cn_hypotheses"]
                key = key if isinstance(key, str) else key["key"]
                n = hypotheses["hypothesis"].index(key)
                check("10 the lines are those of the hypothesis chosen",
                      key != chosen["text"] and len(seen["after"]["chosen"]) >= 5 and
                      all(text == hypotheses[column][n] for column, text in seen["after"]["chosen"]) and
                      seen["after"]["chosen"] != seen["start"]["chosen"], seen["after"]["chosen"])
                check("11 an included row is counted on its tab",
                      dict(seen["start"]["included"])["igv"] == "0" and dict(seen["after"]["included"])["igv"] == "1"
                      and dict(seen["after"]["included"])["files"] == "0", seen["after"]["included"])
                check("12 a page of the index draws", len(seen["igv"]) > 0, seen["igv"])
                check("12 a file link is the file", len(seen["files"]) > 5 and all(
                    Path(unquote(href[len("file://"):])).is_file() and unquote(href).endswith("/" + text)
                    for text, href in seen["files"]), seen["files"][:3])
                check("13 the tab fits one screen", seen["height"] <= 1080, seen["height"])
                check("13 no error, and nothing from outside", not seen["errors"] and not seen["outside"],
                      seen["errors"] + seen["outside"])
    print(f"test_report_overview: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
