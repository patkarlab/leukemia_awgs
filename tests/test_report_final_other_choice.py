#!/usr/bin/env python3
"""
test_report_final_other_choice.py

Rows that were included under one row of a table on which the reader chooses (a hypothesis of
the copy number), after another is chosen. The report is the constructed example
(tests/constructed_case/constructed_case.zip), opened in a browser without a screen. Every table
that follows the choice (form.follows) has one row ticked that belongs to the first choice, and
where the table has such rows one that belongs to every choice.

  1. another choice    nothing is asked; the rows are not on the page, on the screen, on paper or
                       from the command line, and no box or sentence of the page speaks of them
  2. the screen        one line above the page counts them, with the word for the choice from the
                       text table, and a list that names each; the counts of the header and of the
                       table are those of the rows that print
  3. back again        every row is on the page as before, and the line is gone
  4. loaded again      the page opened anew after the change, and once more after the change back
  5. the button        takes these ticks out and no other; they do not come back
  6. "Clear included"  of a table takes out the ticks it shows; those of another choice stay
  7. an excluded row   of another choice keeps its reason; it is not counted
  8. the command line  names the rows and counts them in its log
  9. a slow computer   all of it once more with the browser held to one processor

Usage
-----
  python3 tests/test_report_final_other_choice.py [--shots FOLDER]
"""

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tests"), str(REPO / "bin" / "report_builder")]
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
REASON = "a reason of the reader"
FINAL = r"""() => { const p = document.querySelector('article.fr'), c = p.cloneNode(true); c.querySelectorAll('.fr-screen').forEach(n => n.remove());
  const others = Array.from(document.querySelectorAll('#final-body .fr-others'));
  return { rows: Array.from(new Set(Array.from(c.querySelectorAll('[data-table][data-key]')).map(n => n.dataset.table + '|' + n.dataset.key))).sort(), words: c.textContent.replace(/\s+/g, ' '),
    boxes: c.querySelectorAll('.fr-warning').length, header: document.getElementById('final-open').textContent, count: document.getElementById('final-count').textContent,
    said: others.map(n => n.querySelector('strong').textContent), list: others.map(n => Array.from(n.querySelectorAll('li')).map(l => l.textContent)),
    apart: others.every(n => n.classList.contains('fr-screen') && !p.contains(n)) }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {str(detail)[-700:]}")


def drive(report, plan_file, out):
    """In the test environment: ticks, chooses, opens the page anew, and says what it saw."""
    from playwright.sync_api import sync_playwright
    plan, folder = json.loads(Path(plan_file).read_text()), Path(out).parent
    if plan["one"]:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})          # the browser inherits it
    seen = {"errors": [], "questions": [], "ticks": {}, "counters": {}}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True).new_page()
        page.set_default_timeout(90000)
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))

        def question(d):
            seen["questions"].append(d.message)
            d.accept()
        page.on("dialog", question)

        def view(table):
            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", table)
            page.wait_for_selector(f'.rt[data-table="{table}"] tbody tr[data-key]')
            page.wait_for_timeout(200)

        def choose(key):
            view(plan["choice"])
            page.click(f'.rt[data-table="{plan["choice"]}"] tbody tr[data-key="{key}"] .rt-radio')

        def final(name, shot=False):
            page.evaluate("() => { document.getElementById('final-body').removeAttribute('data-drawings'); document.getElementById('final-open').click(); }")
            page.wait_for_selector("#final-body[data-drawings]", state="attached")
            page.wait_for_timeout(300)
            seen[name] = page.evaluate(FINAL)
            if shot and plan["shots"]:
                Path(plan["shots"]).mkdir(parents=True, exist_ok=True)
                page.evaluate("() => document.querySelectorAll('.fr-others details').forEach(d => { d.open = true; })")
                page.screenshot(path=f"{plan['shots']}/{name}.png")
                page.pdf(path=f"{plan['shots']}/{name}.pdf", format="A4", prefer_css_page_size=True, print_background=True)
                page.evaluate("() => document.querySelectorAll('.fr-others details').forEach(d => { d.open = false; })")
            page.click("#final-close")

        def save(name):
            with page.expect_download() as saved:
                page.evaluate("() => document.getElementById('selection-save').click()")
            saved.value.save_as(str(folder / name))

        def load(name):
            page.set_input_files("#selection-load", str(folder / name))
            page.wait_for_timeout(700)

        def counters(name):
            for table in plan["tables"]:
                view(table)
                seen["counters"].setdefault(name, {})[table] = page.inner_text(f'.rt[data-table="{table}"] .rt-counter')

        def reload():
            page.reload()
            page.wait_for_function("() => window.REPORT_PAGE")

        page.goto(Path(report).resolve().as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        for table, belongs in plan["tables"].items():
            view(table)
            drawn = page.eval_on_selector_all(f'.rt[data-table="{table}"] tbody tr[data-key]', "els => els.map(e => e.dataset.key)")
            for kind in (plan["first"], plan["every"][table]):
                key = next((k for k in drawn if belongs[k] == kind), None)
                if key is not None:
                    page.evaluate("([t, k]) => Array.from(document.querySelectorAll('.rt[data-table=\"' + t + '\"] tbody tr[data-key]')).filter(r => r.dataset.key === k)[0].querySelector('.rt-box').click()", [table, key])
                    seen["ticks"].setdefault(table, []).append([key, belongs[key]])
        final("ticked", True)
        counters("ticked")
        choose(plan["other"])
        final("changed", True)
        counters("changed")
        save("changed.json")
        reload()
        final("changed, loaded")
        choose(plan["first"])
        final("back", True)
        reload()
        final("back, loaded")
        choose(plan["other"])
        reload()
        choose(plan["first"])
        final("back after loading")
        # ---- "Clear included" of a table under the other choice
        choose(plan["other"])
        table = next(iter(plan["tables"]))
        view(table)
        page.click(f'.rt[data-table="{table}"] .cr-menu > summary')
        page.click(f'.rt[data-table="{table}"] [data-act="include-none"]')
        choose(plan["first"])
        final("cleared")
        # ---- the button
        load("changed.json")
        page.evaluate("() => document.getElementById('final-open').click()")
        page.wait_for_selector(".fr-others")
        page.click(".fr-others summary")
        page.click('.fr-others [data-act="others-out"]')
        page.wait_for_function("() => !document.querySelector('.fr-others')")
        page.click("#final-close")
        final("taken out")
        choose(plan["first"])
        final("taken out, back")
        # ---- an excluded row of another choice
        held = json.loads((folder / "changed.json").read_text())
        one = held["tables"][table].pop(0)
        held.setdefault("excluded", {})[table] = [dict(one, reason=REASON)]
        (folder / "excluded.json").write_text(json.dumps(held))
        load("excluded.json")
        final("excluded")
        choose(plan["first"])
        save("excluded_back.json")
        browser.close()
    seen["excluded key"] = one["key"]
    Path(out).write_text(json.dumps(seen))
    return 0


def main():
    if sys.argv[1:2] == ["--drive"]:
        return drive(*sys.argv[2:5])
    import column_store
    import final_report
    env = Path(os.environ.get("REPORT_TEST_ENV", final_driver.DEFAULT_ENV))
    check("the test environment is there", (env / "bin" / "python").is_file(), env)
    if FAILURES:
        return 1
    with tempfile.TemporaryDirectory(prefix="other_choice_") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(final_driver.ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        manifest = final_report.read_manifest(report)
        choice = next(t for t in manifest["tables"] if t.get("choice"))
        tables, every = {}, {}
        for t in manifest["tables"]:
            follows = (t.get("form") or {}).get("follows")
            if t["status"] == "built" and follows and follows["table"] == choice["id"]:
                cells = column_store.read_columns(report / "data", t["id"], t["files"], t["rows"], list(dict.fromkeys(t["key"] + [follows["column"]])))
                tables[t["id"]] = {"|".join(cells[k][r] for k in t["key"]): cells[follows["column"]][r] for r in range(t["rows"])}
                every[t["id"]] = follows.get("every")
        first = choice["choice"]["start"]
        other = next(b for b in next(iter(tables.values())).values() if b not in (first, *every.values()))
        check("tables of more than one kind follow the choice", len(tables) > 1, list(tables))
        for one in (False, True):
            out = tmp / ("one" if one else "all")
            out.mkdir()
            shots = sys.argv[2] if sys.argv[1:2] == ["--shots"] and not one else ""
            (out / "plan.json").write_text(json.dumps({"choice": choice["id"], "first": first, "other": other, "tables": tables, "every": every, "one": one, "shots": shots}))
            done = subprocess.run([str(env / "bin" / "python"), __file__, "--drive", str(report), str(out / "plan.json"), str(out / "seen.json")],
                                  capture_output=True, text=True, env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env / "browsers")))
            label = "9 on one processor: " if one else ""
            check(f"{label}the browser did what was asked", done.returncode == 0, done.stderr)
            if done.returncode == 0:
                judge(label, json.loads((out / "seen.json").read_text()), out, report, manifest, choice, first)
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


def judge(label, seen, out, report, manifest, choice, first):
    labels, specs = manifest["labels"], {t["id"]: t for t in manifest["tables"]}
    word = choice["form"]["labels"]["choice_word"]
    mine = sorted(f"{t}|{k}" for t, rows in seen["ticks"].items() for k, b in rows if b == first)
    always = sorted(f"{t}|{k}" for t, rows in seen["ticks"].items() for k, b in rows if b != first)
    n = len(mine)
    said = labels["final_others_many"].replace("{n}", str(n)).replace("{choice}", word)

    def counted(got, count):
        words = labels["one_finding"] if count == 1 else labels["n_findings"].replace("{n}", str(count))
        return words in got["header"] and words in got["count"]
    check(f"{label}no error of the page", not seen["errors"], seen["errors"][:3])
    check(f"{label}a row of the first choice is ticked in every table that follows, and one of every choice", len({m.split("|")[0] for m in mine}) == len(seen["counters"]["ticked"]) == n and always, seen["ticks"])
    changed = seen["changed"]
    # ---- 1
    check(f"{label}1 nothing is asked, at any step", seen["questions"] == [], seen["questions"])
    for name in ("changed", "changed, loaded"):
        got = seen[name]
        check(f"{label}1 {name}: the rows are not on the page, that of every choice is", got["rows"] == always, got["rows"])
        check(f"{label}1 {name}: no box, and no word of them", got["boxes"] == 0 and said not in got["words"] and "belongs to" not in got["words"] and "not in this report" not in got["words"] and "not printed" not in got["words"], got["words"][:400])
        # ---- 2
        check(f"{label}2 {name}: one line on the screen counts them, outside the page", got["said"] == [said] and got["apart"], got["said"])
        ends = sorted(labels["final_others_row"].split("{name}")[1].replace("{choice}", word).replace("{belongs}", first).replace("{title}", specs[m.split("|")[0]]["title"]) for m in mine)
        check(f"{label}2 {name}: the list names each row, the {word} it belongs to and its table", len(got["list"][0]) == n and all(any(line.endswith(e) and len(line) > len(e) for line in got["list"][0]) for e in ends), got["list"])
        check(f"{label}2 {name}: the header and the line of the page count the rows that print", counted(got, len(always)), (got["header"], got["count"]))
    of_table = {t: sum(m.startswith(t + "|") for m in always) for t in seen["counters"]["changed"]}
    check(f"{label}2 and so does the counter of each table", all((f", {of_table[t]} included" in c) if of_table[t] else ("included" not in c) for t, c in seen["counters"]["changed"].items())
          and all(f"{of_table[t] + 1} included" in c for t, c in seen["counters"]["ticked"].items()), seen["counters"])
    check(f"{label}2 the file that is saved keeps every tick", sorted(f"{t}|{e['key']}" for t, rows in json.loads((out / "changed.json").read_text())["tables"].items() for e in rows) == sorted(mine + always))
    # ---- 3, 4
    for name in ("back", "back, loaded", "back after loading"):
        got = seen[name]
        check(f"{label}{'3' if name == 'back' else '4'} {name}: every row is on the page, and nothing is said", got["rows"] == sorted(mine + always) and got["said"] == [] and got["boxes"] == 0 and counted(got, n + len(always)), (got["rows"], got["said"]))
        check(f"{label}{'3' if name == 'back' else '4'} {name}: word for word the page of before", got["words"] == seen["ticked"]["words"], "")
    # ---- 5, 6
    check(f"{label}5 the button takes these rows out and no other", seen["taken out"]["rows"] == always and seen["taken out"]["said"] == [], seen["taken out"]["rows"])
    check(f"{label}5 and they do not come back", seen["taken out, back"]["rows"] == always and counted(seen["taken out, back"], len(always)), seen["taken out, back"]["rows"])
    table = next(iter(seen["counters"]["ticked"]))
    check(f"{label}6 Clear included takes out what the table shows, not the row of the other choice", seen["cleared"]["rows"] == [m for m in sorted(mine + always) if not (m in always and m.startswith(table + "|"))], seen["cleared"]["rows"])
    # ---- 7
    kept = json.loads((out / "excluded_back.json").read_text())["excluded"].get(table) or []
    check(f"{label}7 an excluded row of another choice is not counted and keeps its reason", len(seen["excluded"]["list"][0]) == n - 1 and [(e["key"], e["reason"]) for e in kept] == [(seen["excluded key"], REASON)], (seen["excluded"]["said"], kept))
    # ---- 8
    done = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(report), "--selection", str(out / "changed.json"), "--out", str(out / "changed.html")], capture_output=True, text=True)
    page = (out / "changed.html").read_text()
    check(f"{label}8 the command line writes the page without a box and without a word of them", done.returncode == 0 and "fr-warning" not in page.split("</style>")[1] and "belongs to" not in final_driver.words(page.split("</style>")[1]) and not [m for m in mine if f'data-key="{m.split("|", 1)[1]}"' in page], done.stderr[-300:])
    check(f"{label}8 its log names each row as the screen does, and counts them", all(line in done.stderr for line in changed["list"][0]) and f"render_final_report: {said}\n" in done.stderr, done.stderr)


if __name__ == "__main__":
    sys.exit(main())
