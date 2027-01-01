#!/usr/bin/env python3
"""
test_report_triage.py

What a reader decides and writes in the report of a case: the three states of
a row on every table of findings, and the fields for an interpretation. The
report is the constructed example (tests/constructed_case/constructed_case.zip):
a made up report that no patient ever was. It is opened in a browser without a
screen.

  1. the tables of findings                 are those the laboratory named;
                                            every other table has a box and
                                            no Exclude button
  2. on every table of findings             a row included; another excluded,
                                            with a reason written into its
                                            field; the counts say so
  3. a row is in one state                  the excluded row included: no
                                            longer excluded; excluded again:
                                            no longer included; the button a
                                            second time: neither
  4. the final report                       every included row, each with a
                                            switch of its own, and no excluded
                                            one; the tab Files lists those with
                                            their reasons
  5. the fields                             one under every included row of a
                                            table of findings, one for the
                                            case; empty before the reader
                                            writes; none under a row of
                                            another table
  6. on paper                               what was written is printed; an
                                            empty field prints nothing
  7. saved, cleared, loaded                 the file holds the states, the
                                            reasons and the interpretations;
                                            after loading, all are back
  8. the command line                       prints the same rows and
                                            interpretations, and nothing for
                                            an empty field; text is text
  9. "Clear all triage" of a tab            after one question the tab's rows,
                                            reasons and interpretations are
                                            gone; those of the other tabs and
                                            the words on the case stay. A
                                            finding taken out by its switch in
                                            the final report is gone from it
 10. no page error; nothing from outside; no section wider than A4

Usage
-----
  python3 tests/test_report_triage.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_report_page  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
A4 = 190 / 25.4 * 96
# The tables of findings, as the laboratory named them on 27 Dec 2026:
# rearrangements, duplications, copy number segments, arms and stretches,
# gene-level rows, variants, germline candidates, pharmacogenomic entries,
# classifier rows.
FINDINGS = """rearrangement_events junctions junctions_excluded duplication_rows duplications cn_segments cn_arms
cn_stretches gene_regions gene_segments junction_depth_support normals_cnv normals_arms chromosome_depth variants_pass variants_all
germline_candidates germline_gene_sv pharmacogenomics pgx_entries methylation_classifiers sparsh_class methylation_class""".split()
SIGNED = {"diagnosis": "Made-up final diagnosis <i>", "reviewer": "A made-up reader", "date": "a made-up day"}
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


FINAL = """() => { const b = document.getElementById('final-body'); return Object.assign((""" + final_report_page.READ + """)(), {
  fields: Array.from(b.querySelectorAll('[data-interpretation-of]')).map(a => [a.dataset.interpretationOf, a.dataset.row, a.textContent]),
  of_case: (n => n.classList.contains('fr-open') ? '' : n.textContent)(b.querySelector('[data-writes="case-interpretation"]')),
  switches: Array.from(b.querySelectorAll('[data-final-of], .fr-x[data-leaves^="row:"]')).map(a => a.dataset.leaves ? [a.dataset.leaves.slice(4).split('|')[0], a.dataset.leaves.slice(5 + a.dataset.leaves.slice(4).split('|')[0].length), true] : [a.dataset.finalOf, a.dataset.finalKey, a.checked]),
  shown: Array.from(b.querySelectorAll('input, button, .fr-typed:empty')).filter(n => n.getClientRects().length && !n.matches('.fr-foot *')).length,
  widest: Math.max(...Array.from(b.querySelectorAll('table')).map(t => t.getBoundingClientRect().width)) }); }"""


def drive(report, out_json, tables_json):
    from playwright.sync_api import sync_playwright
    report, tables = Path(report).resolve(), json.loads(tables_json)
    seen = {"errors": [], "outside": [], "tables": {}, "dialogs": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1500, "height": 950}, accept_downloads=True)
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.on("dialog", lambda d: (seen["dialogs"].append(d.message), d.accept()))
        page.goto(report.as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")

        def opened(tid):
            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", tid)
            page.wait_for_timeout(300)

        def counts(tid):
            return page.evaluate("(id) => window.REPORT_PAGE.selection().triage([id])", tid)

        def final():
            page.click("#final-open")
            page.wait_for_selector("#final-report:not([hidden])")
            page.wait_for_timeout(500)
            got = page.evaluate(FINAL)
            return got

        def record():
            page.evaluate("() => window.REPORT_PAGE.showTab('files', 'record')")
            page.wait_for_selector('.cr-part:not([hidden]) [data-panel="record"] [data-part="excluded"]')
            return page.evaluate(final_report_page.RECORD)

        seen["empty"] = final()
        page.click("#final-close")
        for table in tables:
            tid, q = table["id"], f'.rt[data-table="{table["id"]}"] '
            opened(tid)
            for button in table["widest"]:
                if not page.locator(q + button).is_visible():     # it stands behind "More filters"
                    page.locator(q + '[data-act="more-filters"]').first.click()
                page.click(q + button)
            page.wait_for_timeout(150)
            rows = page.locator(q + "tbody tr[data-key]")
            entry = seen["tables"][tid] = {"buttons": page.locator(q + '[data-act="exclude"]').count(), "rows": rows.count()}
            if not rows.count():
                continue
            box, button = q + "tbody tr[data-key] input[type=checkbox]", q + 'tbody tr[data-key] [data-act="exclude"]'
            entry["first"] = rows.nth(0).get_attribute("data-key")
            page.locator(box).nth(0).check()
            if not table["findings"]:
                continue
            page.locator(button).nth(0).click()
            entry["to_excluded"] = counts(tid)
            page.locator(button).nth(0).click()
            entry["to_neither"] = counts(tid)
            page.locator(button).nth(0).click()
            page.locator(box).nth(0).check()
            entry["to_included"] = counts(tid)
            if rows.count() > 1:
                entry["second"] = rows.nth(1).get_attribute("data-key")
                page.locator(button).nth(1).click()
                page.locator(q + 'tbody [data-act="reason"]').nth(0).fill(f"made-up reason of {tid} <b>")
            entry["both"] = counts(tid)
            entry["said"] = page.locator(q + ".rt-excluded-count, " + q + ".vb-excluded-count").inner_text()
        seen["before"] = final()
        seen["signs"] = [page.evaluate("(n) => n.classList.contains('fr-open') ? '' : n.textContent", page.query_selector(f'[data-writes="{name}"]')) for name in SIGNED]
        for name, text in SIGNED.items():
            page.fill(f'[data-writes="{name}"]', text)
        page.fill('[data-writes="case-interpretation"]', "Made-up words on the case <i>\nin two lines.")
        fields = page.locator("#final-body [data-interpretation-of]")
        for n in range(0, fields.count(), 2):
            fields.nth(n).fill(f"made-up words {n} <b>")
        seen["written"] = page.evaluate(FINAL)
        page.emulate_media(media="print")
        page.set_viewport_size({"width": 718, "height": 1000})
        seen["paper"] = page.evaluate(FINAL)
        page.emulate_media(media="screen")
        page.click("#final-close")
        seen["record"] = record()
        page.set_viewport_size({"width": 1500, "height": 950})
        with page.expect_download() as download:
            page.evaluate("() => document.getElementById('selection-save').click()")
        saved = Path(out_json).with_name("triage.selection.json")
        download.value.save_as(str(saved))
        page.evaluate("() => window.localStorage.clear()")
        page.reload()
        page.wait_for_function("() => window.REPORT_PAGE")
        seen["cleared"] = final()
        page.click("#final-close")
        page.set_input_files("#selection-load", str(saved))
        page.wait_for_timeout(900)
        seen["loaded"] = final()
        page.click("#final-close")
        seen["loaded_record"] = record()
        tab = next(t for t in tables if t["findings"])
        opened(tab["id"])
        page.locator(f'.rt[data-table="{tab["id"]}"] .cr-menu > summary').click()
        page.locator(f'.rt[data-table="{tab["id"]}"] [data-act="clear-triage"]').click()
        page.wait_for_timeout(300)
        seen["after_clear"] = dict(final(), tab=tab["tab"])
        # A row left out in the final report itself, by its small x: it stays included on its tab.
        switch = page.locator('#final-body .fr-x[data-leaves^="row:"]').nth(0)
        seen["taken_out"] = switch.get_attribute("data-leaves")[4:].split("|", 1)
        switch.click()
        page.wait_for_timeout(900)
        seen["after_taken_out"] = page.evaluate(FINAL)
        page.click("#final-close")
        seen["cleared_record"] = record()
        browser.close()
    Path(out_json).write_text(json.dumps(seen))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(*argv[1:4])
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)", python.is_file())
    if FAILURES:
        return 1
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(BUILDER), str(REPO / "bin")]
    import final_report

    with tempfile.TemporaryDirectory(prefix="report_triage_") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        manifest = final_report.read_manifest(report)
        built = [t for t in manifest["tables"] if t["status"] == "built"]
        by_id = {t["id"]: t for t in built}
        found = [t["id"] for t in built if (t.get("form") or {}).get("findings")]
        check("1 the tables of findings are those the laboratory named",
              sorted(set(found) - {"outside_classifiers", "cn_changes", "cn_drivers", "hotspot_reads", "one_allele"}) == sorted(FINDINGS), set(found) ^ set(FINDINGS))

        def widest(t):
            """The buttons that bring the most rows into view."""
            form = t.get("form") or {}
            show = next((c for c in form.get("controls") or [] if c["kind"] == "show"), None)
            if not show:
                return []
            at = next((i for i, b in enumerate(show["buttons"]) if not b["filters"]), None)
            return [] if at is None else [f'[data-control="show"] [data-show="{at}"]']
        handed = [{"id": t["id"], "tab": t["tab"], "findings": t["id"] in found, "widest": widest(t)} for t in built]
        out = tmp / "seen.json"
        done = subprocess.run([str(python), __file__, "--drive", str(report), str(out), json.dumps(handed)],
                              capture_output=True, text=True,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
        check("the browser went through the page", done.returncode == 0, done.stderr[-900:])
        if done.returncode:
            return finish()
        seen = json.loads(out.read_text())

        # ---- 1 to 3 ----------------------------------------------------------------
        one = {"included": 1, "excluded": 0, "tiers": 0, "interpretations": 0}
        included, excluded = [], []
        for table in built:
            tid, got = table["id"], seen["tables"][table["id"]]
            if tid not in found:
                check(f"1 {tid} holds no finding: no Exclude button", got["buttons"] == 0, got)
                if got["rows"]:
                    included.append([tid, got["first"]])
                continue
            check(f"2 {tid}: rows to decide on, each with an Exclude button", got["rows"] > 0 and got["buttons"] >= 1, got)
            if not got["rows"]:
                continue
            included.append([tid, got["first"]])
            states = [{k: v for k, v in got[name].items() if k in ("included", "excluded")}
                      for name in ("to_excluded", "to_neither", "to_included")]
            check(f"3 {tid}: a row is in one state",
                  states == [{"included": 0, "excluded": 1}, {"included": 0, "excluded": 0}, {"included": 1, "excluded": 0}], got)
            if "second" in got:
                excluded.append([tid, got["second"], f"made-up reason of {tid} <b>"])
                check(f"2 {tid}: one included and one excluded, and the table says so",
                      (got["both"]["included"], got["both"]["excluded"]) == (1, 1) and got["said"] == "1 excluded", got)
        check("2 a table of every tab with findings has an excluded row", len(excluded) >= 15, len(excluded))

        # ---- 4, 5 --------------------------------------------------------------------
        before, written = seen["before"], seen["written"]

        def on_page(got):
            """Every included row that can be taken out on the page: each finding, and the chosen hypothesis."""
            return [r[:2] for r in got["switches"] if r[2]]
        dropped = [r for r in included if r not in on_page(before)]
        check("4 every included row is in the final report, each with a switch of its own", not dropped, dropped)
        check("4 no excluded row is in it", not [r for r in excluded if r[:2] in [n[:2] for n in before["rows"]]])
        listed = [[t["table"], *r] for t in seen["record"]["excluded"] for r in t["rows"]]
        check("4 the tab Files lists every excluded row with its reason, table by table with its number",
              sorted(listed) == sorted(excluded) and len(seen["record"]["titles"]) == len(excluded)
              and all(t.endswith(" (1)") for t in seen["record"]["titles"]), (listed[:3], seen["record"]["titles"][:3]))
        check("5 a field under every included finding, none under another row, all empty; one for the case, empty",
              sorted(f[:2] for f in before["fields"]) == sorted(r for r in included if r[0] in found)
              and all(f[2] == "" for f in before["fields"]) and before["of_case"] == "", (len(before["fields"]), [r for r in included if r[0] in found and r not in [f[:2] for f in before["fields"]]]))
        check("5 the pipeline wrote nothing: an untouched report has no text of a reader",
              seen["empty"]["of_case"] == "" and seen["empty"]["fields"] == [] and seen["empty"]["rows"] == [])

        # ---- 6 -------------------------------------------------------------------------
        texts = [f[2] for f in written["fields"] if f[2]]
        paper = seen["paper"]
        said = sorted(text for _t, _k, text in paper["notes"])
        check("6 on paper what was written is printed, and nothing for an empty field",
              len(said) == len(texts) and 0 < len(texts) < len(written["fields"])
              and all(any(s.endswith(f"Interpretation of this finding: {t}") for s in said) for t in texts)
              and paper["texts"]["case"] == "Made-up words on the case <i> in two lines.", (said[:3], texts[:3]))
        check("6 the final diagnosis, the reviewer and the day stand as they were typed; before, the fields are empty and the diagnosis is to be entered",
              {k: paper["texts"][k] for k in SIGNED} == SIGNED and seen["signs"] == ["", "", ""]
              and before["texts"]["diagnosis"] == seen["empty"]["texts"]["diagnosis"] == manifest["labels"]["final_diagnosis_open"], paper["texts"])
        check("6 and no field, box or switch", paper["shown"] == 0, paper["shown"])
        check("10 no section is wider than a printed A4 page", seen["paper"]["widest"] <= A4 + 0.5, seen["paper"]["widest"])

        # ---- 7 -------------------------------------------------------------------------
        saved = json.loads((tmp / "triage.selection.json").read_text())
        check("7 the file holds the words on the case and on each finding",
              saved.get("case_interpretation") == "Made-up words on the case <i>\nin two lines."
              and sum(len(v) for v in saved["interpretations"].values()) == len(texts))
        check("7 and what was signed; the page opened again and the file loaded give it back",
              saved.get("signed") == SIGNED and {k: seen["loaded"]["texts"][k] for k in SIGNED} == SIGNED)
        check("7 with the storage cleared nothing is left",
              seen["cleared"]["rows"] == [] and on_page(seen["cleared"]) == [] and seen["cleared"]["of_case"] == "")
        check("7 loaded, the states, the reasons and the interpretations are back",
              all(seen["loaded"][part] == paper[part] for part in ("rows", "notes", "fields", "of_case", "switches"))
              and seen["loaded_record"] == seen["record"])

        # ---- 8 -------------------------------------------------------------------------
        page_file = tmp / "final.html"
        done = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(report),
                               "--selection", str(tmp / "triage.selection.json"), "--out", str(page_file), "--strict"],
                              capture_output=True, text=True)
        check("8 the command line writes the final report", done.returncode == 0, done.stderr[-600:])
        if page_file.is_file():
            text = page_file.read_text()
            told = final_report_page.read(text)
            check("8 the same rows, cell for cell", told["rows"] == paper["rows"], str([(a, b) for a, b in zip(told["rows"], paper["rows"]) if a != b][:2]))
            check("8 the same interpretations, as text, and none for an empty field", told["notes"] == paper["notes"] and "Made-up words on the case &lt;i&gt;\nin two lines." in text
                  and text.count("Interpretation of this finding") == len(texts), told["notes"][:2])
            check("8 the same parts, the same lines at the head, the same words on the case",
                  all(told[k] == paper[k] for k in ("parts", "lines", "warnings", "texts")), [(told[k], paper[k]) for k in ("parts", "lines", "warnings", "texts") if told[k] != paper[k]][:1])
            check("8 no reason of an excluded row", "made-up reason" not in text)
        blank = json.loads(json.dumps(saved))
        blank["signed"] = dict.fromkeys(SIGNED, " ")
        blank["case_interpretation"], blank["interpretations"] = "  ", {t: {k: " " for k in v} for t, v in saved["interpretations"].items()}
        (tmp / "blank.json").write_text(json.dumps(blank))
        subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(report),
                        "--selection", str(tmp / "blank.json"), "--out", str(tmp / "blank.html")], capture_output=True)
        told = final_report_page.read((tmp / "blank.html").read_text()) if (tmp / "blank.html").is_file() else {"notes": None}
        check("8 fields that hold spaces only print nothing", told["notes"] == [] and told["texts"] == seen["empty"]["texts"], told)

        # ---- 9, 10 -----------------------------------------------------------------------
        after = seen["after_clear"]
        gone = {t["id"] for t in built if t["tab"] == after["tab"]}
        check("9 cleared after one question", len(seen["dialogs"]) == 1 and "interpretation" in seen["dialogs"][0], seen["dialogs"])
        check("9 the tab's rows, reasons and interpretations are gone; the rest stays",
              all(after[part] == [r for r in paper[part] if r[0] not in gone] for part in ("rows", "notes", "fields", "switches") if part != "switches")
              and after["of_case"] == written["of_case"] and any(r[0] in gone for r in paper["rows"])
              and [t["table"] for t in seen["cleared_record"]["excluded"]] == [t["table"] for t in seen["record"]["excluded"] if t["table"] not in gone], after["rows"][:4])
        out_of = seen["taken_out"]
        check("9 a finding taken out by its switch in the final report is gone from it, and nothing else is",
              seen["after_taken_out"]["rows"] == [r for r in after["rows"] if r[:2] != out_of]
              and [s for s in seen["after_taken_out"]["switches"] if s[2]] == [s for s in after["switches"] if s[2] and s[:2] != out_of], out_of)
        check("10 no page error and nothing from outside", not seen["errors"] and not seen["outside"],
              seen["errors"][:3] + seen["outside"][:3])
        check("1 the constructed example has every table built", len(by_id) == len(manifest["tables"]))
    return finish()


def finish():
    print(f"test_report_triage: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
