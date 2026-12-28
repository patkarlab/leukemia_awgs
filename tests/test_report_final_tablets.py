#!/usr/bin/env python3
"""
test_report_final_tablets.py

Which tablets of the outside services the final report prints. On the tabs all
of them stay; the final report starts with those the column `final` of
assets/report_tablets.tsv names for the table, and the reader decides. The
report is the constructed example (tests/constructed_case/constructed_case.zip),
in which services disagree and some did not answer.

  1. the table                  the starting sets; a table whose lines do not
                                have the tablet is refused; which side a value
                                takes; a low score for splicing takes none and
                                is grey
  2. the starting set           of the small variants and of the germline
                                candidates, as the table has them
  3. the switches               one for each tablet, for all variants of the
                                part; "Starting set" and "All"; on the screen only
  4. one variant                a click takes a tablet out, a second puts it back;
                                the keyboard does the same; the choice for one
                                variant goes before the switch, both ways; on the
                                screen the tablet stays, on paper it is absent
  5. no record, no answer       one without a record is not printed; one that
                                failed or was not asked is printed as such
  6. nothing is hidden unseen   where one that is left out says otherwise than a
                                printed one the screen says so; the tab Files
                                names what was consulted and is not printed
  7. what does not change       the number of sources, the order of the rows and
                                the rows in the report
  8. saved and loaded           the command line prints the page of the browser; a
                                selection saved earlier has the starting set; a cell
                                that says the same in another colour is no change

Usage
-----
  python3 tests/test_report_final_tablets.py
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
PARTS = {"variants": "variants_pass", "germline": "germline_candidates"}
LOOK = r"""() => { const p = document.querySelector('article.fr'), words = n => n.textContent.replace(/\s+/g, ' ').trim(); return {
  rows: Object.fromEntries(Array.from(p.querySelectorAll('.fr-below')).map(tr => [tr.dataset.underOf + '|' + tr.dataset.key, {
    printed: Array.from(tr.querySelectorAll('[data-tablet]')).filter(t => !t.closest('.fr-screen')).map(t => t.dataset.tablet),
    pale: Array.from(tr.querySelectorAll('.tb-out')).filter(t => t.closest('.fr-screen') && getComputedStyle(t).textDecorationLine === 'line-through').map(t => t.dataset.tablet),
    all: Array.from(tr.querySelectorAll('[data-tablet]')).map(t => t.dataset.tablet),
    pressed: Array.from(tr.querySelectorAll('[role=button][aria-pressed=true]')).map(t => t.dataset.tablet),
    note: Array.from(tr.querySelectorAll('.fr-otherwise')).map(words).join(' '),
    words: Object.fromEntries(Array.from(tr.querySelectorAll('[data-tablet]')).map(t => [t.dataset.tablet, words(t)])) }])),
  switches: Object.fromEntries(Array.from(p.querySelectorAll('.fr-switches')).map(s => [s.closest('[data-block]').dataset.block,
    Object.fromEntries(Array.from(s.querySelectorAll('[data-tablet-switch]')).map(i => [i.dataset.tabletSwitch, i.checked]))])),
  start: Object.fromEntries(Array.from(p.querySelectorAll('.fr-switches')).map(s => [s.closest('[data-block]').dataset.block, !s.querySelector('[data-act=tablets-start]').disabled])),
  order: Array.from(p.querySelectorAll('tbody[data-rows] > tr[data-table]')).map(t => t.dataset.table + '|' + t.dataset.key),
  fine: Array.from(p.querySelectorAll('.fr-fine')).map(n => { const c = n.cloneNode(true); c.querySelectorAll('.fr-screen').forEach(s => s.remove()); return words(c); }).join(' '),
  warned: Array.from(p.querySelectorAll('.fr-warning li')).map(words),
  focus: document.activeElement ? document.activeElement.dataset.tablet || document.activeElement.dataset.tabletSwitch || document.activeElement.dataset.act || '' : '',
  saved: window.REPORT_PAGE ? JSON.parse(JSON.stringify(window.REPORT_PAGE.selection().tablets)) : null }; }"""
# What the tab Files says of the sources that are not printed.
SOURCES = """() => { const n = document.querySelector('[data-panel=record]'), part = n.closest('.cr-part');
  window.REPORT_PAGE.showTab(n.closest('.cr-tab').dataset.tab, part.dataset.part);
  const s = n.querySelector('[data-part=sources] .final-view'); return s ? s.textContent.replace(/\\s+/g, ' ').trim() : ''; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def drive(report, given, tasks, folder):
    from playwright.sync_api import sync_playwright
    report, folder = Path(report).resolve(), Path(folder)
    seen, tasks = {"errors": [], "at": {}}, json.loads(Path(tasks).read_text())
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True).new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.goto(report.as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        redraw = "document.getElementById('final-body').removeAttribute('data-drawings');"

        def note(name):
            page.wait_for_selector("#final-body[data-drawings]", state="attached", timeout=90000)
            page.wait_for_timeout(200)
            seen["at"][name] = page.evaluate(LOOK)
            seen["at"][name]["sources"] = page.evaluate(SOURCES)

        def load(path):
            page.set_input_files("#selection-load", path)
            page.wait_for_timeout(900)
            page.evaluate("() => { " + redraw + " document.getElementById('final-open').click(); }")

        load(given)
        note("start")
        for name, kind, where in tasks:
            page.evaluate("() => { " + redraw + " }")
            if kind == "key":
                page.focus(where)
                page.keyboard.press("Enter")
            else:
                page.click(where)
            note(name)
        with page.expect_download() as saved:
            page.evaluate("() => document.getElementById('selection-save').click()")
        saved.value.save_as(str(folder / "saved.selection.json"))
        page.emulate_media(media="print")
        seen["paper"] = page.evaluate("""() => { const p = document.querySelector('article.fr'), on = n => n.getClientRects().length > 0; return {
          tablets: Array.from(p.querySelectorAll('.fr-below')).map(tr => [tr.dataset.underOf + '|' + tr.dataset.key, Array.from(tr.querySelectorAll('[data-tablet]')).filter(on).map(t => t.dataset.tablet)]),
          switches: Array.from(p.querySelectorAll('.fr-switches, .fr-otherwise')).filter(on).length,
          places: Array.from(p.querySelectorAll('.fr-below [data-tablet]')).filter(on).map(t => { const b = t.getBoundingClientRect(), q = p.getBoundingClientRect(); return [t.dataset.tablet, Math.round((b.left - q.left) * 2) / 2, Math.round((b.top - q.top) * 2) / 2]; }) }; }""")
        page.emulate_media(media="screen")
        load(given)
        note("earlier")
        load(str(folder / "saved.selection.json"))
        note("loaded")
        done = subprocess.run([sys.argv[6], str(REPO / "bin" / "render_final_report.py"), "--report", str(report),
                               "--selection", str(folder / "saved.selection.json"), "--out", str(folder / "final.html")], capture_output=True, text=True)
        seen["command"] = [done.returncode, done.stderr[-600:]]
        if not done.returncode:
            page.goto((folder / "final.html").as_uri())
            page.emulate_media(media="print")
            page.wait_for_timeout(500)
            seen["at"]["command"] = page.evaluate(LOOK)
        browser.close()
    (folder / "seen.json").write_text(json.dumps(seen))
    return 0


def by_the_table():
    """1: assets/report_tablets.tsv and report_tablet_rules.tsv, by themselves."""
    import shutil
    from types import SimpleNamespace

    import service_tablets as st
    held = st.read(SimpleNamespace(assets=REPO / "assets", files={}))
    start = {table: [t["id"] for t in held["tablets"] if table in t["final"]] for table in ("variants_pass", "germline_candidates", "variants_all")}
    check("1 the starting sets", start == {"variants_pass": ["hotspot", "oncokb", "clinvar", "cancervar", "oncovi"], "germline_candidates": ["clinvar", "acmg", "population"],
                                           "variants_all": ["clinvar"]}, start)

    def level(tablet, value):
        return next((r["level"], r["says"]) for r in held["rules"][tablet] if st.fits(r, value))
    check("1 a low score for splicing is grey and takes no side", [level("spliceai", v) for v in ("0.00", "0.19", "0.2", "0.5")]
          == [("neutral", "none"), ("neutral", "none"), ("uncertain", "none"), ("warm", "none")], [level("spliceai", v) for v in ("0.00", "0.19", "0.2", "0.5")])
    check("1 which side a value takes", [level("clinvar", v)[1] for v in ("Conflicting classifications", "Pathogenic", "Likely benign", "Uncertain significance")]
          == ["both", "for", "against", "none"])
    made = st.Tablets(held, "variants_all", None, [], "no record")
    said = json.loads(made.row(lambda name: {"ClinVar": "Benign", "clinvar_ONC": "Oncogenic"}.get(name, ""), None)[0])
    check("1 a tablet whose sources take both sides says both", said[0][0] == "clinvar" and said[0][4] == "both", said)
    with tempfile.TemporaryDirectory() as folder:
        for name in (st.FILE, st.RULE_FILE):
            shutil.copy(REPO / "assets" / name, folder)
        for name, column, value, what in ((st.FILE, "final", "gene_regions", "a table without the tablet"), (st.RULE_FILE, "says", "perhaps", "a side that is none")):
            path = Path(folder) / name
            was = path.read_text()
            lines = was.split("\n")
            head = next(n for n, line in enumerate(lines) if line and not line.startswith("#"))
            cells = lines[head + 1].split("\t")
            cells[lines[head].split("\t").index(column)] = value
            lines[head + 1] = "\t".join(cells)
            path.write_text("\n".join(lines))
            try:
                st.read(SimpleNamespace(assets=Path(folder), files={}))
                check(f"1 {what} is refused", False)
            except st.TabletError:
                check(f"1 {what} is refused", True)
            path.write_text(was)
    one = '[["a","Benign","benign","x",""],["b","","none","",""]]'
    check("8 the same words in another colour are no change", st.told_apart(one, '[["a","Benign","neutral","y"],["b","","none",""]]') is None)
    check("8 other words are named, those alone", st.told_apart(one, one.replace('"Benign"', '"Uncertain"')) == ("a Benign", "a Uncertain"))
    check("8 a cell of another kind is held to the letter", st.told_apart("1", "2") == ("1", "2") and st.told_apart("1", "1") is None)
    return held


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(*argv[1:5])
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin"), str(REPO / "tests")]
    import column_store
    import final_report
    import final_sheet
    import test_report_sheet as sheet_test
    held = by_the_table()
    check("8 a selection that says nothing of tablets has no choice", final_sheet.tablets_of({}) == {"parts": {}, "rows": {}}
          == final_sheet.tablets_of({"tablets": {"parts": {"a": 3}, "rows": []}}), final_sheet.tablets_of({"tablets": {"parts": {"a": 3}, "rows": []}}))
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)", python.is_file())
    if not python.is_file():
        return finish()
    with tempfile.TemporaryDirectory(prefix="report_final_tablets_") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        manifest = final_report.read_manifest(report)
        built = {t["id"]: t for t in manifest["tables"] if t["status"] == "built" and t["rows"]}
        tables, cells = {}, {}
        for part, table in PARTS.items():
            spec = built[table]
            tables[table] = sheet_test.entries(report, spec, range(spec["rows"]))
            read = column_store.read_columns(report / "data", table, spec["files"], spec["rows"], spec["key"] + ["service_tablets", "service_sources"])
            for n in range(spec["rows"]):
                cells[table + "|" + "|".join(read[k][n] for k in spec["key"])] = json.loads(read["service_tablets"][n])
        made, _choice = sheet_test.selections(report, manifest)
        given = dict(next(iter(made.values())), tables=tables, interpretations={}, drawings=[], choices={}, excluded={})
        small = {k: v for k, v in cells.items() if k.startswith("variants_pass|")}
        start = {table: {t["id"] for t in held["tablets"] if table in t["final"]} for table in PARTS.values()}
        # a variant that a printed source calls for and one left out against; one with a service that failed
        split = next(k for k, c in small.items() if any(t[4] == "for" and t[0] in start["variants_pass"] for t in c) and any(t[4] in ("against", "both") and t[0] not in start["variants_pass"] for t in c)
                     and next(t for t in c if t[0] == "oncokb")[2] not in ("none", "failed", "not asked"))
        (tmp / "given.selection.json").write_text(json.dumps(given))
        table, _bar, key = split.partition("|")
        row = f'.fr-below[data-under-of="{table}"][data-key="{key}"] '
        block = '[data-block="variants"] '
        tasks = [["out", "click", row + '[data-tablet="oncokb"]'], ["back", "key", row + '[data-tablet="oncokb"]'], ["out again", "key", row + '[data-tablet="oncokb"]'],
                 ["acmg in one", "click", row + '[data-tablet="acmg"]'], ["acmg on", "click", block + '[data-tablet-switch="acmg"]'], ["acmg off", "click", block + '[data-tablet-switch="acmg"]'],
                 ["all", "click", block + '[data-act="tablets-all"]'], ["starting set", "click", block + '[data-act="tablets-start"]'],
                 ["germline", "click", '[data-block="germline"] [data-tablet-switch="population"]'], ["clinvar off", "click", block + '[data-tablet-switch="clinvar"]']]
        (tmp / "tasks.json").write_text(json.dumps(tasks))
        done = subprocess.run([str(python), __file__, "--drive", str(report), str(tmp / "given.selection.json"), str(tmp / "tasks.json"), str(tmp), sys.executable],
                              capture_output=True, text=True, env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
        check("the browser switched the tablets", done.returncode == 0, done.stderr[-700:])
        if done.returncode:
            return finish()
        seen = json.loads((tmp / "seen.json").read_text())
        saved = json.loads((tmp / "saved.selection.json").read_text())
    at = seen["at"]
    check("no error of the page", not seen["errors"], seen["errors"][:3])

    def expected(parts, rows):
        """{row: [tablet]} that is printed."""
        out = {}
        for name, held_ in cells.items():
            table = name.partition("|")[0]
            part = next(p for p, t in PARTS.items() if t == table)
            out[name] = [t[0] for t in held_ if t[2] != "none" and rows.get(name, {}).get(t[0], parts.get(part, {}).get(t[0], t[0] in start[table]))]
        return out

    def printed(one):
        return {k: v["printed"] for k, v in one["rows"].items()}

    def holds(name, when, parts, rows):
        got, want = printed(at[when]), expected(parts, rows)
        check(name, got == want, [(k, got.get(k), want[k]) for k in want if got.get(k) != want[k]][:3])

    # ---- 2, 3
    holds("2 the starting set is printed", "start", {}, {})
    ids = [t["id"] for t in held["tablets"]]
    check("3 one switch for each tablet, above the small variants and above the germline candidates", all(list(at["start"]["switches"][p]) == ids for p in PARTS), at["start"]["switches"])
    check("3 they stand as the starting set", all({t for t, on in at["start"]["switches"][p].items() if on} == start[t_] for p, t_ in PARTS.items()) and at["start"]["start"] == {"variants": False, "germline": False}, at["start"]["switches"])
    everything = {"variants": dict.fromkeys(ids, True)}
    one = {split: {"oncokb": False, "acmg": True}}

    # ---- 4
    holds("4 a click takes a tablet of one variant out", "out", {}, {split: {"oncokb": False}})
    check("4 on the screen it stays, pale and struck through", "oncokb" in at["out"]["rows"][split]["pale"] and at["out"]["rows"][split]["all"] == [t[0] for t in cells[split]], at["out"]["rows"][split])
    check("4 the reader stays on it", at["out"]["focus"] == "oncokb" and at["back"]["focus"] == "oncokb", (at["out"]["focus"], at["back"]["focus"]))
    holds("4 the keyboard puts it back", "back", {}, {})
    check("4 and no choice is left behind", at["back"]["saved"] == {"parts": {}, "rows": {}}, at["back"]["saved"])
    holds("4 a tablet the part does not print is put in for one variant", "acmg in one", {}, one)
    holds("3 a switch is for every variant of the part, and of no other", "acmg on", {"variants": {"acmg": True}}, one)
    holds("4 the choice for one variant goes before the switch, switched off", "acmg off", {"variants": {"acmg": False}}, one)
    holds("4 and before the switch, switched on", "all", everything, one)
    check("3 all are switched on, and the starting set can be asked for", all(at["all"]["switches"]["variants"].values()) and at["all"]["start"]["variants"] is True, at["all"]["switches"])
    holds("3 the starting set is taken back", "starting set", {}, one)
    last = {"variants": {"clinvar": False}, "germline": {"population": False}}
    holds("3 the two parts have switches of their own", "clinvar off", last, one)

    # ---- 5
    states = {t[2] for c in small.values() for t in c if t[0] in start["variants_pass"]} | {t[2] for c in small.values() for t in c}
    check("5 the example holds a record that is missing, a service that failed and one that was not asked", {"none", "failed", "not asked"} <= states, states)
    check("5 without a record nothing is printed, though all are switched on", all(t[0] not in at["all"]["rows"][k]["printed"] for k, c in small.items() for t in c if t[2] == "none"))
    check("5 one that failed or was not asked is printed as such", all(t[0] in at["all"]["rows"][k]["printed"] and at["all"]["rows"][k]["words"][t[0]].endswith("failed" if t[2] == "failed" else "not asked")
                                                                     for k, c in small.items() for t in c if t[2] in ("failed", "not asked") and k != split))

    # ---- 6
    def otherwise(name, on):
        return [t[0] for t in cells[name] if t[0] not in on and t[2] != "none" and t[4] and any(p[0] in on and p[4] in ("for", "against") and p[4] != t[4] for p in cells[name])]
    for when in ("start", "acmg on", "all", "clinvar off"):
        got = {k: v["note"] for k, v in at[when]["rows"].items()}
        want = {k: [at[when]["rows"][k]["words"][t] for t in otherwise(k, at[when]["rows"][k]["printed"])] for k in cells}
        check(f"6 ({when}) where one left out says otherwise than a printed one, the screen says so", all(bool(got[k]) == bool(want[k]) and all(w in got[k] for w in want[k]) for k in cells),
              [(got[k], want[k]) for k in cells if bool(got[k]) != bool(want[k])][:3])
    check("6 the small print does not name them", not any(manifest["labels"]["final_tablets_left"] in one_["fine"] for one_ in at.values()), at["start"]["fine"])
    check("6 the variant whose services disagree has such a line", bool(at["start"]["rows"][split]["note"]))
    label = {t["id"]: t["label"] for t in held["tablets"]}

    def fine(when):
        on, parts = printed(at[when]), []
        for part, table in PARTS.items():
            title = next(p["title"] for p in manifest["final"]["sections"] if p["id"] == part)
            rows = {k: c for k, c in cells.items() if k.startswith(table + "|")}

            def named(wanted):
                found = [(i, label[i], sum(any(t[0] == i and wanted(k, t) for t in c) for k, c in rows.items())) for i in ids]
                return ", ".join(name if not any(i in on[k] for k in rows) else f"{name} ({n} of {len(rows)})" for i, name, n in found if n)

            def switched(k, t):
                own = at[when]["saved"]["rows"].get(k, {}) if at[when]["saved"] else {}
                return own.get(t[0], at[when]["switches"][part][t[0]])
            left = named(lambda k, t: t[2] not in ("not asked", "failed") and not switched(k, t))
            none = named(lambda k, t: t[2] == "none" and switched(k, t))
            parts += [f"{title}: " + "; ".join(x for x in (left, none and "no record: " + none) if x)] if left or none else []
        return ". ".join(parts)
    for when in ("start", "out", "all", "clinvar off"):
        check(f"6 ({when}) the tab Files names the sources that were consulted and are not printed", at[when]["sources"] == fine(when), (at[when]["sources"], fine(when)))

    # ---- 7
    check("7 the rows, their order and their number stay", all(one_["order"] == at["start"]["order"] for one_ in at.values()) and len(at["start"]["order"]) == len(cells))

    # ---- 4, on paper
    on_paper = dict(seen["paper"]["tablets"])
    check("4 on paper one that is taken out is absent", on_paper == expected(last, one), [(k, on_paper.get(k)) for k in cells if on_paper.get(k) != expected(last, one)[k]][:3])
    check("3 the switches and the notes are not on paper", seen["paper"]["switches"] == 0, seen["paper"]["switches"])

    # ---- 8
    check("8 the choices are saved with the selection", saved.get("tablets") == {"parts": last, "rows": one}, saved.get("tablets"))
    check("8 and loaded with it", printed(at["loaded"]) == printed(at["clinvar off"]) and at["loaded"]["switches"] == at["clinvar off"]["switches"], at["loaded"]["saved"])
    holds("8 a selection saved earlier has the starting set", "earlier", {}, {})
    check("8 the command line writes the page", seen["command"][0] == 0, seen["command"][1])
    if "command" in at:
        check("8 the command line prints the same tablets and the same small print", printed(at["command"]) == printed(at["clinvar off"]) and at["command"]["fine"] == at["clinvar off"]["fine"], at["command"]["fine"])
    check("8 no row is said to have changed", not any(re.search("changed", w) for w in at["loaded"]["warned"]), at["loaded"]["warned"])
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
