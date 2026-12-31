#!/usr/bin/env python3
"""
test_report_disease_group.py

A sample sheet may name a disease group, one of the virtual panels of the panel, and the
report of the case opens on it (bin/report_builder/disease_group.py).

  1. the sheet         no value, a value, one that is no virtual panel; the row of the sheet
                       holds the line only where it is stated
  2. the state         the report opens with that button chosen; "clear all" shows all genes
  3. in a browser      the constructed example (made up; no patient) built with a group and
                       with eleven virtual panels: the header and the bar say it; what lies
                       outside is counted, and the number is what "show all genes" adds; a
                       selection that was saved comes back, and it names the filter
  4. the width         on a laptop and on a phone every button lies inside the page and none
                       lies over another
  5. without a group   the page has no word of it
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
sys.path.insert(0, str(BUILDER))
import disease_group     # noqa: E402
import final_report      # noqa: E402

GROUP, FURTHER = "Lymphoma", "A further panel"
WIDTHS = {"laptop": (1280, 800), "wide": (1920, 1080), "phone": (390, 844)}
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])
        print("FAIL", FAILURES[-1])


LOOK = """(where) => { const root = document.querySelector(where), text = e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null, n = e => e ? Number(e.dataset.n) : null;
  const chips = Array.from(root.querySelectorAll('.cr-bar [data-filter="panels"] .cr-chip')), boxes = Array.from(root.querySelectorAll('.cr-bar .cr-chip, .cr-bar input')).map(b => b.getBoundingClientRect());
  let over = 0; boxes.forEach((a, i) => boxes.slice(i + 1).forEach(b => { if (a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5) { over++; } }));
  return { on: chips.filter(c => c.getAttribute('aria-pressed') === 'true').map(c => c.dataset.value), chips: chips.length, header: text(document.querySelector('.cr-meta')),
    group: text(root.querySelector('.cr-bar-group')), outside: n(root.querySelector('[data-count="outside"]')), shown: text(root.querySelector('[data-count="shown"]')),
    acts: Array.from(root.querySelectorAll('.cr-bar-group [data-act]')).map(b => b.dataset.act), over: over, out: boxes.filter(b => b.left < -0.5 || b.right > window.innerWidth + 0.5).length }; }"""
PLACES = {"genes": '.cr-tab[data-tab="genes"]', "variants": '.cr-tab[data-tab="variants"] .cr-part[data-part="pass"]'}


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    seen = {"errors": [], "at": {}}
    pictures = os.environ.get("GROUP_PICTURES")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, (width, height) in WIDTHS.items():
            ctx = browser.new_context(viewport={"width": width, "height": height})
            page = ctx.new_page()
            page.on("pageerror", lambda e: seen["errors"].append(str(e)))
            address = Path(report).resolve().as_uri() + "/index.html"
            page.goto(address)
            page.wait_for_function("() => window.REPORT_PAGE")

            def look(tab):
                page.click(f'.cr-tablink[data-tab="{tab}"]')
                page.wait_for_timeout(700)
                return page.evaluate(LOOK, PLACES[tab])
            held = seen["at"][name] = {tab: look(tab) for tab in ("variants", "genes")}
            if pictures:
                page.screenshot(path=f"{pictures}/{name}_{'with' if held['genes']['group'] else 'without'}.png")
            if name != "laptop" or not held["genes"]["group"]:
                ctx.close()
                continue

            def press(act):
                page.click(f'{PLACES["genes"]} .cr-bar [data-act="{act}"]')
                page.wait_for_timeout(300)
                return page.evaluate(LOOK, PLACES["genes"])
            held["all"], held["all variants"] = press("group-all"), look("variants")
            look("genes")
            held["back"] = press("group-only")
            page.click(f'{PLACES["genes"]} [data-filter="panels"] .cr-chip[data-value="{FURTHER}"]')
            page.wait_for_timeout(300)
            held["two"] = page.evaluate(LOOK, PLACES["genes"])
            page.reload()
            page.wait_for_function("() => window.REPORT_PAGE")
            held["again"] = look("genes")
            held["clear"] = press("filters-clear")
            page.evaluate("() => { const k = Object.keys(localStorage)[0], v = JSON.parse(localStorage[k]); delete v.choices.filter_bar.group; localStorage[k] = JSON.stringify(v); }")
            page.reload()
            page.wait_for_function("() => window.REPORT_PAGE")
            held["old"] = look("genes")
            held["saved"] = page.evaluate("() => JSON.parse(localStorage[Object.keys(localStorage)[0]]).choices.filter_bar.said")
            ctx.close()
        browser.close()
    Path(out_json).write_text(json.dumps(seen))


def rows(path, stated=None):
    path.write_text("item\tcolumn\tvalue\tabout\nPanel\tpanel\tP\ta\n" + (f"Disease group\tdisease_group\t{stated}\ta\n" if stated else ""))
    return {disease_group.KIND: [path]}


def units(tmp):
    groups = {"groups": [{"name": "Red", "note": "red ones"}, {"name": "Blue", "note": "blue ones"}]}
    bar, labels = [{"name": "which", "kind": "panels"}], {name: "x" for name in disease_group.TEXTS}
    check("1 no row of the sheet", disease_group.read({}, groups, bar, labels) is None)
    check("1 no value", disease_group.read(rows(tmp / "a.tsv"), groups, bar, labels) is None and disease_group.read(rows(tmp / "a.tsv", "not stated"), groups, bar, labels) is None)
    check("1 a value", disease_group.read(rows(tmp / "a.tsv", "Blue"), groups, bar, labels) == {"name": "Blue", "note": "blue ones", "control": "which"})
    check("1 a report without the filters", disease_group.read(rows(tmp / "a.tsv", "Blue"), groups, None, labels)["control"] is None)
    for name, given in (("a name that is no virtual panel", (rows(tmp / "b.tsv", "Green"), groups, bar, labels)), ("no virtual panels at all", (rows(tmp / "a.tsv", "Blue"), None, bar, labels)),
                        ("no words for it", (rows(tmp / "a.tsv", "Blue"), groups, bar, {}))):
        try:
            disease_group.read(*given)
            check(f"1 refused: {name}", False, "it was read")
        except disease_group.DiseaseGroupError:
            check(f"1 refused: {name}", True)
    table = REPO / "assets" / "sample_sheet_columns.tsv"
    for stated in ("", "Blue"):
        out = tmp / "row.tsv"
        done = subprocess.run([sys.executable, str(REPO / "bin" / "sample_sheet_row.py"), "--case", "C", "--columns", str(table), "--value", "panel=P",
                               *(["--value", f"disease_group={stated}"] if stated else []), "--out", str(out)], capture_output=True, text=True)
        lines = [line.split("\t")[1:3] for line in out.read_text().splitlines() if not line.startswith("#")] if not done.returncode else []
        check(f"1 the row of the sheet, {'stated' if stated else 'not stated'}", ([["disease_group", "Blue"]] if stated else []) == [x for x in lines if x[0] == "disease_group"]
              and ["sex", "not stated"] in lines, (done.stderr, lines))


def workflow():
    prepare = (REPO / "subworkflows" / "local" / "prepare_input.nf").read_text()
    described = prepare.split("def meta = [", 1)[1].split("\n            ]", 1)[0]
    check("1 the group is no part of the description of the sample, so no step is run again for it", "group" not in described, described)
    used = [(path.name, path.read_text().count("PREPARE_INPUT.out.disease_group")) for folder in ("workflows", "subworkflows") for path in (REPO / folder).rglob("*.nf")]
    top = (REPO / "workflows" / "al_awgs.nf").read_text()
    row = top.split("SAMPLE_SHEET_ROW(", 1)[1].split("\n        )\n", 1)[0]
    check("1 the row of the sample sheet alone is handed it, and only where it is stated",
          sum(n for _name, n in used) == row.count("PREPARE_INPUT.out.disease_group") == 1 and "(group ? [['disease_group', group]] : [])" in row, used)


def built(tmp, group):
    """The constructed example, built again with a group and an eleventh virtual panel."""
    folder = tmp / ("with" if group else "without")
    with zipfile.ZipFile(ZIP) as zf:
        zf.extractall(folder)
    case = folder / "constructed_case"
    manifest = final_report.read_manifest(case / "report")
    sheet = next((case / "published").rglob("*.sample_sheet.tsv"))
    if group:
        sheet.write_text(sheet.read_text() + f"Disease group\tdisease_group\t{group}\tmade up\n")
        notes, panels = case / "assets" / "report_gene_group_notes.tsv", case / "assets" / "panel_virtual_panels.tsv"
        last = max(int(line.split("\t")[2]) for line in notes.read_text().splitlines() if line.startswith("panel\t"))
        notes.write_text(notes.read_text().rstrip("\n") + f"\npanel\t{FURTHER}\t{last + 1}\tmade up\n")
        lines = panels.read_text().rstrip("\n").split("\n")
        lines[-1] = "\t".join([*lines[-1].split("\t")[:1], lines[-1].split("\t")[1] + "|" + FURTHER, *lines[-1].split("\t")[2:]])
        panels.write_text("\n".join(lines) + "\n")
    handed = [p for name, of in sorted(manifest["rule_files"].items()) for p in ("--rule-file", f"{name}=rules/{of['file']}")]
    common = ["--inputs", "inputs.tsv", "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor"), *handed]
    done = subprocess.run([sys.executable, str(BUILDER / "build_report.py"), "--case", manifest["case"], "--panel", manifest["panel"], *common, "--outdir", "built"], cwd=case, capture_output=True, text=True)
    check(f"3 the report is built, group {group}", done.returncode == 0, done.stderr[-600:])
    if done.returncode:
        return None
    held = subprocess.run([sys.executable, str(BUILDER / "check_report.py"), "--report", "built", *common], cwd=case, capture_output=True, text=True)
    said = [line for line in held.stdout.splitlines() if "group" in line]
    check(f"3 the check of the report finds the group of the sheet, group {group}", not said and "Traceback" not in held.stderr, (said, held.stderr[-300:]))
    return case / "built"


def first(text):
    return int(text.split(" of ")[0].replace(",", "").replace(" ", ""))


def numbers(text):
    return [first(part) for part in text.split(", ") if " of " in part]


def pages(tmp):
    env = Path(os.environ.get("REPORT_TEST_ENV") or DEFAULT_ENV)
    if not (env / "bin" / "python").is_file():
        check("3 the browser is there (REPORT_TEST_ENV)", False)
        return
    seen = {}
    for group in (GROUP, None):
        report = built(tmp, group)
        if report is None:
            return
        out = tmp / "seen.json"
        done = subprocess.run([str(env / "bin" / "python"), str(Path(__file__).resolve()), "--drive", str(report), str(out)], capture_output=True, text=True,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or str(env / "browsers")))
        check(f"3 the browser went through it, group {group}", done.returncode == 0, done.stderr[-600:])
        if done.returncode:
            return
        seen[group] = json.loads(out.read_text())
        check(f"3 no error of the page, group {group}", not seen[group]["errors"], seen[group]["errors"][:3])
    at = seen[GROUP]["at"]
    for name, held in at.items():
        for tab in ("genes", "variants"):
            one = held[tab]
            check(f"2 {name}, {tab}: opens on the group", one["on"] == [GROUP] and GROUP in (one["group"] or ""), one)
            check(f"4 {name}, {tab}: eleven buttons, none outside the page, none over another", one["chips"] == 11 and one["out"] == one["over"] == 0, one)
        check(f"3 {name}: the header says it", GROUP in held["genes"]["header"] and "sample sheet" in held["genes"]["header"], held["genes"]["header"])
    lap = at["laptop"]
    for tab, whole in (("genes", "all"), ("variants", "all variants")):
        more = sum(numbers(lap[whole]["shown"])) - sum(numbers(lap[tab]["shown"]))
        check(f"3 {tab}: the number outside is what all genes add", lap[tab]["outside"] == more > 0, (lap[tab]["outside"], more))
    check("3 all genes: no button is chosen, the group is still named", lap["all"]["on"] == [] and GROUP in lap["all"]["group"] and lap["all"]["acts"] == ["group-only"] and lap["all"]["outside"] is None, lap["all"])
    check("3 back to the group", lap["back"]["on"] == [GROUP] and lap["back"]["shown"] == lap["genes"]["shown"], lap["back"])
    check("3 with a second panel both ways out are there", lap["two"]["on"] == [GROUP, FURTHER] and lap["two"]["acts"] == ["group-all", "group-only"], lap["two"])
    check("3 what the reader chose is there after the page is opened again", lap["again"]["on"] == [GROUP, FURTHER], lap["again"])
    check("2 clear all shows all genes", lap["clear"]["on"] == [] and lap["clear"]["shown"] == lap["all"]["shown"], lap["clear"])
    check("3 a view saved before the sheet named the group does not take its place", lap["old"]["on"] == [GROUP], lap["old"])
    check("3 a saved selection names the filter in force", any(GROUP in x for x in lap["saved"]), lap["saved"])
    for name, held in seen[None]["at"].items():
        check(f"5 {name}: no word of a group", held["genes"]["group"] is None and held["genes"]["on"] == [] and "sample sheet" not in held["genes"]["header"], held["genes"])


def main():
    with tempfile.TemporaryDirectory(prefix="disease_group_") as folder:
        units(Path(folder))
        workflow()
        pages(Path(folder))
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        sys.exit(drive(*sys.argv[2:4]))
    sys.exit(main())
