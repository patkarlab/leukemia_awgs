#!/usr/bin/env python3
"""
test_report_browser_drugs.py

The tab Pharmacogenomics of the report of a case, seen in a browser. The report is the
constructed example (tests/constructed_case/constructed_case.zip), which no patient
ever was. What is expected is read here from the table of the entries.

  1. the groups       a button each, in the order of the asset table, with its entries
                      and its findings; every entry stands under All; the buttons look as
                      those of the genes do, with a space between the name and the count
  2. no class word    is broken in the small table
  2. the small table  the entries of the group with class and result: prescriptive
                      first, then those with a finding
  3. the large table  result, reason, detail and meaning of every entry, in the words of
                      the table; the buttons of the states
  4. the states       the example holds each of them: a finding, no variant, a common
                      allele, no stated effect allele with its genotype, reads that
                      disagree, no caller; none of the last ones reads as negative
  5. one entry        a click shows it alone, a second one the group again
  6. one state        a tick and an exclusion here show in the table of the entries and
                      the other way round, and in the final report
  7. the other parts  positions, phase, depth facts and the tables are one click away
  8. the statements   pending validation, the origin and the prescriptive class stand on
                      the tab; the reason of a class that differs from the design
  9. no error, nothing is asked of any host, and no column out of view at five widths
"""

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
TOP, TABLE = "constructed_case", "pgx_entries"
WIDTHS = (1100, 1280, 1366, 1440, 1920)
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])


VIEW = """() => {
  const t = document.querySelector('.cr-panel[data-panel="drugs"]'), text = e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null;
  return { groups: Array.from(t.querySelectorAll('[data-drug-group]')).map(b => [b.dataset.drugGroup, b.querySelector('span').textContent, b.getAttribute('aria-pressed'), b.textContent, b.className]),
    classes: Array.from(t.querySelectorAll('[data-pgx-entry]')).map(r => { const c = document.createRange(); c.selectNodeContents(r.children[1]); return [r.children[1].textContent, c.getClientRects().length, r.children[1].scrollWidth - r.children[1].clientWidth]; }),
    entries: Array.from(t.querySelectorAll('[data-pgx-entry]')).map(r => [r.dataset.pgxEntry, r.dataset.pgxState, r.children[1].textContent, r.children[2].textContent]),
    rows: Array.from(t.querySelectorAll('[data-pgx-row]')).map(r => [r.dataset.pgxRow, r.dataset.pgxState].concat(Array.from(r.children).slice(2).map(c => c.textContent.replace(/\\s+/g, ' ').trim()))),
    shows: Array.from(t.querySelectorAll('[data-pgx-show]')).map(b => [b.dataset.pgxShow, b.textContent]), title: text(t.querySelector('[data-results] h3')), origin: text(t.querySelector('.cr-origin')),
    over: Array.from(t.querySelectorAll('.cr-box')).map(b => b.scrollWidth - b.clientWidth).concat([document.documentElement.scrollWidth - window.innerWidth]) };
}"""
STATE = """([t, k]) => { const f = e => e ? [!!(e.querySelector('input[type=checkbox]') || {}).checked, (e.querySelector('[data-act="exclude"]') || {getAttribute: () => null}).getAttribute('aria-pressed')] : null;
  return [f(Array.from(document.querySelectorAll('.rt[data-table="' + t + '"] [data-key]')).find(e => e.dataset.key === k)),
          f(Array.from(document.querySelectorAll('[data-panel="drugs"] [data-state-of="' + t + '"]')).find(e => e.dataset.stateKey === k))]; }"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"errors": [], "outside": [], "groups": {}, "shows": {}, "over": {}, "parts": {}, "one": {}}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto(Path(report).resolve().as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        here = '[data-panel="drugs"] '

        def click(what):
            page.click(what)
            page.wait_for_timeout(200)
        click('.cr-tablink[data-tab="pharmacogenomics"]')
        page.wait_for_selector(here + "[data-pgx-entry]")
        for name in ["All"] + plan["groups"]:
            click(here + f'[data-drug-group="{name}"]')
            seen["groups"][name] = page.evaluate(VIEW)
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 900})
                page.wait_for_timeout(50)
                view = page.evaluate(VIEW)
                seen["over"][f"{name} {width}"] = view["over"]
                seen["classes"] = seen.get("classes", []) + [[width] + c for c in view["classes"]]
            page.set_viewport_size({"width": 1440, "height": 900})
        click(here + '[data-drug-group="All"]')
        for state in plan["states"]:
            click(here + f'[data-pgx-show="{state}"]')
            seen["shows"][state] = page.evaluate(VIEW)
        click(here + '[data-pgx-show="all"]')
        fold = here + '[data-act="whole-text"] >> nth=0'
        seen["fold"] = [page.locator(here + ".cr-short").count()]
        click(fold)
        seen["fold"].append(page.locator(here + ".cr-short").count())
        click(fold)
        seen["fold"].append(page.locator(here + ".cr-short").count())
        for name in plan["entries"]:
            click(here + f'[data-pgx-entry="{name}"]')
            seen["one"][name] = page.evaluate(VIEW)
            click(here + f'[data-pgx-entry="{name}"]')
        seen["again"] = page.evaluate(VIEW)
        key = plan["ticked"]
        row = here + f'[data-pgx-row="{key}"] '
        page.evaluate("() => REPORT_PAGE.showTab('pharmacogenomics', 'tables')")
        page.wait_for_timeout(500)
        there = f'.rt[data-table="{TABLE}"] [data-key="{key}"] '
        back = "() => REPORT_PAGE.showTab('pharmacogenomics', 'entries')"
        page.evaluate(back)
        page.wait_for_timeout(300)
        click(row + "input[type=checkbox]")
        seen["ticked"] = [page.evaluate(STATE, [TABLE, key])]
        page.evaluate("() => REPORT_PAGE.showTab('pharmacogenomics', 'tables')")
        click(there + '[data-act="exclude"]')
        seen["ticked"].append(page.evaluate(STATE, [TABLE, key]))
        click(there + "input[type=checkbox]")
        page.evaluate(back)
        page.wait_for_timeout(300)
        seen["ticked"].append(page.evaluate(STATE, [TABLE, key]))
        for part in plan["parts"]:
            page.evaluate("(p) => REPORT_PAGE.showTab('pharmacogenomics', p)", part)
            page.wait_for_timeout(500)
            seen["parts"][part] = page.evaluate("() => Array.from(document.querySelectorAll('.cr-tab:not([hidden]) .rt')).filter(e => e.offsetParent).map(e => e.dataset.table)")
        click("#final-open")
        page.wait_for_timeout(500)
        seen["final"] = page.evaluate("() => document.body.innerText")
        browser.close()
    Path(out_json).write_text(json.dumps(seen))


def main():
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    if not python.is_file():
        print(f"FAIL  no environment with a browser at {env_dir}: see docs/REPORT_TESTS.md; test_report_browser_drugs: 0 passed, 1 failed")
        return 1
    sys.path.insert(0, str(BUILDER))
    import column_store
    import final_report
    with tempfile.TemporaryDirectory(prefix="report_browser_drugs_") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / TOP / "report"
        manifest = final_report.read_manifest(report)
        spec = {t["id"]: t for t in manifest["tables"]}[TABLE]
        cells = column_store.read_columns(report / "data", TABLE, spec["files"], spec["rows"])
        rows = {cells["entry"][r]: {n: cells[n][r] for n in cells} for r in range(spec["rows"])}
        groups, styles = manifest["drug_groups"], spec["form"]["styles"]
        states = sorted(styles["state"], key=lambda s: styles["state"][s]["rank"])
        parts = {"positions": ["pgx_named_positions", "pgx_positions", "pgx_phase_pairs"], "depth": ["pgx_depth_facts"], "tables": [TABLE, "pharmacogenomics"]}
        ticked = next(n for n, r in rows.items() if r["state"] == "finding")
        plan = {"groups": groups, "states": states, "entries": list(rows), "ticked": ticked, "parts": list(parts)}
        done = subprocess.run([str(python), __file__, "--drive", str(report), str(tmp / "seen.json")], capture_output=True, text=True,
                              env=dict(os.environ, REPORT_PLAN=json.dumps(plan), PLAYWRIGHT_BROWSERS_PATH=os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(env_dir / "browsers"))))
        check("the page was driven", done.returncode == 0, done.stderr[-800:])
        if done.returncode == 0:
            seen = json.loads((tmp / "seen.json").read_text())

            def of(name):
                return [r for r in rows.values() if name == "All" or name in r["drug_groups"].split("|")]

            def said(name):
                n, found = len(of(name)), sum(r["state"] == "finding" for r in of(name))
                return f"{n} {'gene' if n == 1 else 'genes'}, {found} with a finding"
            # 1
            check("1 a button for each group, in order", [g[0] for g in seen["groups"]["All"]["groups"]] == ["All"] + groups)
            check("1 with its entries and its findings", all(g[1] == said(g[0]) for g in seen["groups"]["All"]["groups"]), seen["groups"]["All"]["groups"])
            check("1 with a space between the name and the count, in the style of the other buttons",
                  all(g[3] == f"{g[0]} {said(g[0])}" and g[4] == "cr-chip" for g in seen["groups"]["All"]["groups"]), seen["groups"]["All"]["groups"][:2])
            check("2 no word of a class is broken or cut", all(c[2] <= len(c[1].split()) and c[3] <= 1 for c in seen["classes"]) and any(c[1] == "Informational" for c in seen["classes"]),
                  [c for c in seen["classes"] if c[2] > len(c[1].split()) or c[3] > 1][:4])
            check("1 every entry stands under All", {e[0] for e in seen["groups"]["All"]["entries"]} == set(rows) == {r[0] for r in seen["groups"]["All"]["rows"]})
            check("1 the chosen button is marked", all([g[0] for g in v["groups"] if g[2] == "true"] == [n] for n, v in seen["groups"].items()))
            # 2
            for name, view in seen["groups"].items():
                check(f"2 {name}: the entries of the group, in both tables", {e[0] for e in view["entries"]} == {r["entry"] for r in of(name)} == {r[0] for r in view["rows"]})
                rank = [(styles["reporting_class"][rows[e[0]]["reporting_class"]]["rank"], rows[e[0]]["state"] != "finding") for e in view["entries"]]
                check(f"2 {name}: the prescriptive ones first, then those with a finding", rank == sorted(rank), rank)
                check(f"2 {name}: the result of a finding, else the state", all(e[3] == (rows[e[0]]["result"] if e[1] == "finding" else styles["state"][e[1]]["shown_as"]) for e in view["entries"]))
            # 3
            for r in seen["groups"]["All"]["rows"]:
                want = rows[r[0]]
                check(f"3 {r[0]}: drug, class, result and meaning in the words of the table", r[2] == want["drug_class"] and r[3].startswith(styles["reporting_class"][want["reporting_class"]]["shown_as"])
                      and (want["result"] in r[4] or want["result"] == "not assessed" and r[4].startswith("Not assessed")) and want["meaning"] in r[5], r)
                check(f"3 {r[0]}: what is said in general is called so, and stands after the meaning", want["meaning_general"] == "." and "In general:" not in r[5]
                      or f"In general: {want['meaning_general']}" in r[5] and r[5].startswith(want["meaning"]), r[5])
                check(f"3 {r[0]}: its detail, and why it was not assessed", (want["detail"] == "." or want["detail"] in r[4]) and (want["reason"] == "." or want["reason"] in r[4]), r[4])
                check(f"3 {r[0]}: its reason stands there once", want["reason"] == "." or r[4].count(want["reason"]) == 1, r[4])
                check(f"3 {r[0]}: what is not assessed says so and never reads as negative", want["state"] != "not assessed" or ("Not assessed" in r[4] and "No variant" not in r[4]), r[4])
            check("3 the buttons of the states count", seen["groups"]["All"]["shows"] == [["all", f"All {len(rows)}"]] + [[s, {"finding": "With a finding"}.get(s, styles["state"][s]["shown_as"]) + f" {sum(r['state'] == s for r in rows.values())}"] for s in states],
                  seen["groups"]["All"]["shows"])
            check("3 and choose", all({r[0] for r in seen["shows"][s]["rows"]} == {n for n, r in rows.items() if r["state"] == s} for s in states))
            check("3 a long text is folded, and all of it is one click away", seen["fold"][0] > 0 and seen["fold"] == [seen["fold"][0], seen["fold"][0] - 1, seen["fold"][0]], seen["fold"])
            # 4
            for what, held in (("a finding of the engine", lambda r: r["state"] == "finding" and "/" in r["result"] and "*" in r["result"]), ("a finding at a named position", lambda r: r["state"] == "finding" and "_rs" in r["result"]),
                               ("no variant", lambda r: r["state"] == "no variant"), ("the common allele", lambda r: r["state"] == "common allele" and "(the common allele)" in r["result"]),
                               ("a genotype without a stated effect allele", lambda r: r["state"] == "not assessed" and "_rs" in r["result"]), ("reads that disagree", lambda r: "reads disagree" in r["reason"]),
                               ("no caller", lambda r: "Not a negative result" in r["reason"]), ("several open phenotypes", lambda r: "The phenotype is open" in r["meaning"]),
                               ("no dosing sentence for an indeterminate one", lambda r: "no dosing sentence" in r["meaning"]), ("the sentence of two entries", lambda r: "both entries" in r["meaning"]),
                               ("counted bases", lambda r: "counted bases" in r["detail"]),
                               ("another genotype than the stated ones, whose meaning is no other patient's", lambda r: r["state"] == "other genotype" and r["meaning"].startswith("An effect is reported for other genotypes") and r["meaning_general"] != "."),
                               ("a phenotype the general sentence is not made for", lambda r: r["state"] == "finding" and r["meaning"] and r["meaning_general"] != "." and "*" in r["result"])):
                check(f"4 the example holds {what}", any(held(r) for r in rows.values()))
            # 5
            check("5 one entry alone", all([r[0] for r in v["rows"]] == [n] for n, v in seen["one"].items()))
            check("5 and all of them again", len(seen["again"]["rows"]) == len(rows))
            # 6
            check("6 a tick here shows there", seen["ticked"][0] == [[True, "false"], [True, "false"]], seen["ticked"][0])
            check("6 an exclusion there shows here", seen["ticked"][1] == [[False, "true"], [False, "true"]], seen["ticked"][1])
            check("6 a tick there shows here", seen["ticked"][2] == [[True, "false"], [True, "false"]], seen["ticked"][2])
            check("6 the final report prints the row with its meaning", rows[ticked]["meaning"] in " ".join(seen["final"].split()))
            # 7
            check("7 the tables of the other parts", seen["parts"] == parts, seen["parts"])
            # 8
            origin = seen["groups"]["All"]["origin"]
            check("8 the statements in force", "ending validation" in origin and next(iter(rows.values()))["origin_note"] in origin and "Only the prescriptive class supports a dosing decision." in origin, origin)
            differ = [n for n, r in rows.items() if r["class_reason"] != "."]
            check("8 a class that differs from the design says why", bool(differ) and all(rows[r[0]]["class_reason"] in r[3] for r in seen["groups"]["All"]["rows"] if r[0] in differ))
            # 9
            check("9 no column is out of view", all(x <= 1 for v in seen["over"].values() for x in v), {k: v for k, v in seen["over"].items() if any(x > 1 for x in v)})
            check("9 nothing is asked of any host", seen["outside"] == [], seen["outside"][:3])
            check("9 no error and no warning of the page", seen["errors"] == [], seen["errors"][:4])
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"test_report_browser_drugs: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        drive(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main())
