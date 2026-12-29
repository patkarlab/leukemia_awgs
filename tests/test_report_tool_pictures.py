#!/usr/bin/env python3
"""
test_report_tool_pictures.py

The pictures of the methylation tool, drawn by the report (tool_pictures.py,
report_tool_pictures.js). The values are those of the constructed example, which no
patient ever was.

  1. the tables      what the tables of the pictures, of the rows that are shown, of the
                     marrow panel and of its maps may say
  2. the reader      only the file of figures of the tool is read, and only at the format
                     and the version this report knows; the page is no fallback; a name that
                     is missing leaves out the pictures that need it, by name; nothing about
                     blasts is kept
  3. when            without a passed quality check no picture; a signature the tool does
                     not apply is not drawn and says why; a plane the tool leaves out too
  4. the drawing     every cell of every heatmap, read back from the drawing by its place
                     and its colour, is the value of the tool's file; the sample stands
                     behind the cases that score no higher; every marker, plot, map and
                     population shows the value of its file; blue is low and red is high
  5. the check       a value that was changed in the written file is found, each kind
  6. the page        every picture on its part of the tab, each with the sentence of its
                     use and a switch of its own; what is switched on stands in the final
                     report, the same in the browser and from the command line

  7. what is shown   a marker the laboratory does not show and a signature the tool no longer
                     shows stand in no table, drawing or plot; a label is the tool's
  9. expression      only a gene the tool marks is marked, and only in a lineage the tool compares;
                     else one line of the tool stands and no value of a comparison is on the page,
                     in a table or on paper; from its version 0.7.0 on what the comparison needs
                     has to be there, and what does not fit together stops the builder
  8. marrow panel    each state, each lineage, the rule on the stated share of blasts: only
                     what follows from it is handed on

Usage
-----
  python3 tests/test_report_tool_pictures.py
"""

import base64
import copy
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
sys.path.insert(0, str(BUILDER))
import column_store     # noqa: E402
import drawings         # noqa: E402
import final_report     # noqa: E402
import tool_pictures    # noqa: E402
import tool_tables      # noqa: E402

SPEC = importlib.util.spec_from_file_location("make_report_example", REPO / "tools" / "make_report_example.py")
example = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(example)

ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
RESEARCH = "Research use only: this result does not feed the classification."
TABLES = {"methylation_expression"}
DONE = [0, 0]
RUN = """
const T = require(process.argv[1]), jobs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(jobs.map(j => T[j.what](j.v).svg)));
"""


def check(name, ok, more=""):
    DONE[0 if ok else 1] += 1
    if not ok:
        print(f"  FAILED: {name}  {str(more)[:500]}")


def refused(name, act, needle):
    try:
        act()
    except (tool_pictures.PictureError, tool_tables.ToolTableError, ValueError) as exc:
        check(name, needle in str(exc), exc)
        return
    check(name, False, "it was taken")


def drive(report, out):
    from playwright.sync_api import sync_playwright
    report, out, seen = Path(report).resolve(), Path(out), {"errors": [], "outside": [], "bare": [], "parts": {}, "over": {}}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto(report.as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        page.evaluate("() => REPORT_PAGE.showTab('methylation', 'pictures')")
        page.wait_for_function("() => document.querySelectorAll('.cr-tool .dr-box svg').length >= 7")
        seen["boxes"] = page.evaluate("""() => Array.from(document.querySelectorAll('.cr-tool')).map(b => ({id: b.dataset.picture, title: b.querySelector('h3').textContent,
          research: (b.querySelector('.cr-research') || {}).textContent, switch: (b.querySelector('[data-switch]') || {getAttribute: () => null}).getAttribute('data-switch'),
          svg: b.querySelectorAll('.dr-box svg').length, parts: Array.from(b.querySelectorAll('.cr-tool-part, .cr-sig-table .cr-sig-name')).map(p => p.dataset.partOf || p.dataset.key), left: Array.from(b.querySelectorAll('.cr-tool-left li')).map(l => l.textContent)}))""")
        for box in seen["boxes"]:
            here = f'.cr-tool[data-picture="{box["id"]}"] '
            for part in box["parts"]:
                page.click(here + f':is(.cr-tool-part[data-part-of="{part}"], .cr-sig-name[data-key="{part}"])')
                page.wait_for_timeout(150)
                if not page.locator(here + "[data-switch]").count():
                    seen["bare"].append([part, page.locator(here + ".dr-box").count()])
                    continue
                page.wait_for_selector(here + ".dr-box svg")
                seen["parts"][f"{box['id']}|{part}"] = [page.get_attribute(here + "[data-switch]", "data-switch"), page.locator(here + ".dr-box svg").count()]
            box["parts"] = [part for part in box["parts"] if part not in [b[0] for b in seen["bare"]]]
            if box["parts"]:
                page.click(here + f':is(.cr-tool-part[data-part-of="{box["parts"][-1]}"], .cr-sig-name[data-key="{box["parts"][-1]}"])')
                page.click(here + '[data-act="drawing-yes"]')
            if not box["parts"]:
                page.click(f'.cr-tool[data-picture="{box["id"]}"] [data-act="drawing-yes"]')
        for width in (1100, 1280, 1440, 2560):
            page.set_viewport_size({"width": width, "height": 900})
            page.wait_for_timeout(400)
            seen["over"][str(width)] = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        page.set_viewport_size({"width": 1440, "height": 900})
        with page.expect_download() as saved:
            page.click("#selection-save")
        saved.value.save_as(str(out / "saved.selection.json"))
        page.click("#final-open")
        page.wait_for_selector("#final-body[data-drawings]", state="attached", timeout=90000)
        seen["final"] = page.evaluate("() => Array.from(document.querySelectorAll('#final-body .fr-drawing')).map(d => [d.dataset.drawingOf, d.innerText.replace(/\\s+/g, ' ').includes(" + json.dumps(RESEARCH) + "), d.querySelectorAll('svg').length])")
        browser.close()
    (out / "seen.json").write_text(json.dumps(seen))


def cells_of(svg):
    """{(row, column): step} of the heatmap of a drawing, and the number of cases before
    the sample: the lines of each colour, read back into the cells they cover."""
    out, sides = {}, []
    for found in re.finditer(r'<g transform="[^"]*"[^>]*data-part="cells" data-cases="(\d+)">(.*?)</g>', svg):
        first = sum(sides)
        sides.append(int(found.group(1)))
        for d, step in re.findall(r'<path d="([^"]*)" stroke="#[0-9A-F]{6}" data-step="([^"]*)"', found.group(2)):
            for x, y, wide in re.findall(r"M(\d+) (\d+)h(\d+)", d):
                for c in range(int(x), int(x) + int(wide)):
                    if (int(y), first + c) in out:
                        raise SystemExit("a cell is drawn twice")
                    out[(int(y), first + c)] = step
    return out, sides


def main():
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    node = str(env_dir / "bin" / "node") if (env_dir / "bin" / "node").is_file() else shutil.which("node")
    if not node or not (env_dir / "bin" / "python").is_file():
        print(f"FAIL  no environment with node and a browser at {env_dir}: see docs/REPORT_TESTS.md; test_report_tool_pictures: 0 passed, 1 failed")
        return 1
    rules, assets = drawings.read_rules(REPO / "assets"), REPO / "assets"
    words = rules["label"]

    # 1 ---- the tables
    held = tool_pictures.read(assets)
    check("1 every kind of picture", {p["kind"] for p in held["pictures"]} == set(tool_pictures.KINDS))
    check("1 the words beside each", words["tool_research"] == RESEARCH)
    with tempfile.TemporaryDirectory(prefix="report_tool_pictures_") as tmp:
        tmp = Path(tmp)
        check("1 a folder of assets without the tables gives none", tool_pictures.read(tmp) is None)
        files = [tool_pictures.FILE, *tool_tables.COLUMNS]
        for n, (name, old, new, needle) in enumerate((
                (tool_pictures.FILE, "\tflow\t", "\tpicture_of_nothing\t", "kind is one of"), (tool_pictures.FILE, "vipt|ellipses", "vipt|unknown", "needs names"),
                (tool_pictures.FILE, "phenotype\t3", "flow\t3", "named twice"), (tool_tables.ROWS_FILE, "\tlisted\tsignature_rows", "\tperhaps\tsignature_rows", "rule is one of"),
                (tool_tables.ROWS_FILE, "\tnone\tnever\t", "\tzscore_vs_ref\tnever\t", "the rule never stands once"), (tool_tables.ROWS_FILE, "\tnone\tnever\t", "\tnone\tassessed\t", "the rule assessed stands once"),
                (tool_tables.MARROW_FILE, "\nB\t3\t", "\nT\t3\t", "named once"), (tool_tables.MARROW_FILE, "\nB\t3\t", "\nB\t9\t", "a part stands after"),
                (tool_tables.MAPS_FILE, "\topen_below\t", "\tnever\t", "a rule one of"), (tool_tables.MAPS_FILE, "\tstrip\tx", "\trule\topen_below", "one rule"))):
            folder = tmp / f"assets_{n}"
            folder.mkdir()
            for file in files:
                shutil.copyfile(assets / file, folder / file)
            text = (folder / name).read_text()
            check(f"1 the text to change is there: {old!r}", old in text)
            (folder / name).write_text(text.replace(old, new, 1))
            refused(f"1 refused: {needle}", lambda f=folder: tool_pictures.read(f), needle)

        # 2 ---- the reader
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        rules_of = held["tables"]
        page = next(p for p in (tmp / "constructed_case" / "published").rglob("*.expr_report.html"))
        file = next(p for p in (tmp / "constructed_case" / "published").rglob("*.figures.json"))
        raw = json.loads(file.read_text())
        data = tool_pictures.read_figures([file], rules_of)
        check("2 the file of figures holds every name", set(data) == set(tool_pictures.NAMES))
        check("2 the example is what its maker gives", raw == json.loads(json.dumps(example.tool_figures())))
        check("2 what is not for the report is not kept", "NOT_FOR_THE_REPORT" in json.dumps(raw) and "NOT_FOR_THE_REPORT" not in json.dumps(data) and "blast" not in json.dumps(data).lower().replace("withheldlowblast", ""))
        refused("2 the page of the tool is never read for it", lambda: tool_pictures.read_figures([page], rules_of), "cannot be read")
        check("2 without the file there is nothing", tool_pictures.read_figures([], rules_of) is None)
        for n, other in enumerate((example.tool_figures(version="2"), {"formatVersion": "1", "sample": {}}, {"format": "another", "formatVersion": "1"}, dict(raw, formatVersion=1), [1, 2])):
            path = tmp / f"other_{n}.json"
            path.write_text(json.dumps(other))
            says = other if isinstance(other, dict) else {}
            refused(f"2 a file of another format or version stops the builder ({n})", lambda q=path: tool_pictures.read_figures([q], rules_of), "this report reads format 'sparsh_multiome_figures', formatVersion '1'")
            refused(f"2 and the message names what the file says ({n})", lambda q=path: tool_pictures.read_figures([q], rules_of), f"format {str(says.get('format'))!r} and formatVersion {str(says.get('formatVersion'))!r}")
        (tmp / "broken.json").write_text('{"format": [')
        refused("2 a file that cannot be read stops the builder", lambda: tool_pictures.read_figures([tmp / "broken.json"], rules_of), "cannot be read")

        def made(figures, tables=TABLES):
            path = tmp / "one.json"
            path.write_text(json.dumps(figures))
            cfg = SimpleNamespace(assets=assets, files={})
            entry, files = tool_pictures.make(cfg, {tool_pictures.SOURCE: [path]}, tables, rules)
            return {p["id"]: p for p in entry["pictures"]}, (files["tool.js"][1] if files else {}), entry
        all_, payload, entry = made(raw)
        check("2 with every name every picture is made, but for the comparison the tool does not make in this lineage",
              {n: p["why"] for n, p in all_.items() if p["why"]} == {"expression": words["tool_not_assessable"]} and entry["absent"] == [])
        for lacking in ("sig_detail", "signature_rows", "vipt", "ellipses", "gates", "vip_ref_map", "vip_placement"):
            some, part, entry = made(dict(raw, **{lacking: None}) if lacking == "vipt" else {k: v for k, v in raw.items() if k != lacking})
            out = {n for n, p in some.items() if p["why"] and n != "expression"}
            needs = {p["id"] for p in held["pictures"] if lacking in p["needs"]}
            check(f"2 without {lacking} the pictures that need it are left out, and it is named", out == needs and all(lacking in some[n]["why"] for n in out) and entry["absent"] == [lacking], (out, needs))
        some, _part, _entry = made(raw, set())
        check("2 without the table of the expression that picture is left out, by the name of the table", [n for n, p in some.items() if p["why"]] == ["expression"] and "table:methylation_expression" in some["expression"]["why"])

        # 3 ---- when a picture is shown
        for passed in (False, None):
            other = copy.deepcopy(raw)
            other["sample"]["qc"]["passed"] = passed
            some, part, entry = made(other)
            check(f"3 quality {passed}: no picture, and nothing of the tool is written", all(p["why"] for p in some.values()) and part == {} and entry["file"] is None)
            check(f"3 quality {passed}: the reason is said", {p["why"] for p in some.values()} == {words["tool_quality" if passed is False else "tool_no_figures"]})
        no_file = tool_pictures.make(SimpleNamespace(assets=assets, files={}), {"methylation_page": [page]}, TABLES, rules)
        check("3 without the file no picture is drawn, though the page is there, and the report says so", {p["why"] for p in no_file[0]["pictures"]} == {words["tool_no_figures"]} and no_file[1] == {})
        applies = [k for k, s in raw["sig_detail"]["signatures"].items() if s["applicable"] and k != example.RETIRED]
        check("3 the example holds a signature that does not apply", 0 < len(applies) < len(raw["sig_detail"]["signatures"]) - 1)
        check("3 only a signature that applies is written", [s["key"] for s in payload["signatures"]] == applies and [p[0] for p in all_["signatures"]["parts"]] == applies)
        check("3 the other one is named with the reason", all_["signatures"]["left"] == [[s["label"] + ", as shown", words["tool_not_for_lineage"]] for s in raw["sig_detail"]["signatures"].values() if not s["applicable"]])
        other = copy.deepcopy(raw)
        for s in other["sig_detail"]["signatures"].values():
            s["applicable"] = False
        some, _part, entry = made(other)
        check("3 a signature without reference cases to draw keeps its reading", some["signatures"]["why"] is None and some["signatures"]["parts"] == [] and any(r["state"] != "not assessed" for r in entry["signatures"]["rows"])
              and all(r["span"] is None for r in entry["signatures"]["rows"]))
        for row in other["signature_rows"]["rows"]:
            del row["levels"]
        some, _part, entry = made(other)
        check("3 of a file that holds no readings either one line says so", some["signatures"]["why"] == words["tool_none_applies"] and entry["signatures"] is None)
        shown = [p for p in raw["vip_ref_map"]["planesMeta"] if not raw["vip_placement"]["planeDisplay"][p["id"]]["muted"]]
        check("3 a plane the tool leaves out is not drawn", [m["id"] for m in payload["map"]] == [p["id"] for p in shown] and len(shown) < 3 and len(all_["map"]["left"]) == 3 - len(shown))
        other = copy.deepcopy(raw)
        other["vip_placement"]["available"] = False
        check("3 a sample without a place has no map", made(other)[0]["map"]["why"] == words["tool_no_place"])

        # 4 ---- the drawing against the file
        myeloid = json.loads(json.dumps(example.tool_figures(lineage="myeloid")))
        marked = made(myeloid)[1]["expression"]
        people = dict(payload["populations"], rows=payload["populations"]["rows"] + [{"line": "last", "label": "Last", "part_of": None, "share": 3, "lower_95": None, "upper_95": None, "word": None, "few": False, "reads": 1}])
        jobs = [{"what": "signature", "v": {"signature": s}} for s in payload["signatures"]] + [{"what": "flow", "v": {"tube": t, "times": payload["flow"]["times"]}} for t in payload["flow"]["tubes"]] \
            + [{"what": "map", "v": {"plane": m}} for m in payload["map"]] + [{"what": "phenotype", "v": payload["phenotype"]}, {"what": "expression", "v": marked}, {"what": "marrow_map", "v": {"plane": payload["marrow_map"]}}, {"what": "populations", "v": people}]
        for job in jobs:
            job["v"] = dict(job["v"], rules=rules, width=850, title="Made-up title")
        ran = subprocess.run([node, "-e", RUN, str(BUILDER / "assets/js/report_tool_pictures.js")], input=json.dumps(jobs), capture_output=True, text=True)
        check("4 the drawings are made", ran.returncode == 0, ran.stderr[-600:])
        drawn = json.loads(ran.stdout)
        for svg in drawn:
            check("4 a drawing is made of what a saved selection may hold, and has no gap in its numbers", "NaN" not in svg and "undefined" not in svg and bool(final_report.safe_drawing(svg, "x")))
        steps = rules["tool_colour_steps"]

        def half_up(x):
            return int((x + 0.5) // 1)
        for job, svg in zip(jobs, drawn):
            if job["what"] != "signature":
                continue
            key = job["v"]["signature"]["key"]
            sig = raw["sig_detail"]["signatures"][key]
            share = "regions" in sig
            ref = sig["jung84_ref"] if share else raw["sig_detail"]["cohorts"][sig["ref_lineage"]]
            packed = ref["scores_f32_b64"] if share else ref["sig_scores_f32_b64"][key]
            scores = struct.unpack(f"<{len(base64.b64decode(packed)) // 4}f", base64.b64decode(packed))
            order = sorted(range(len(scores)), key=lambda i: scores[i])
            got, sides = cells_of(svg)
            check(f"4 {key}: the sample stands behind the cases that score no higher", sides == [n for n in (sum(s <= sig["sample_score"] for s in scores), sum(s > sig["sample_score"] for s in scores)) if n], sides)
            if share:
                table = struct.unpack(f"<{8 * len(scores)}H", base64.b64decode(ref["beta_u16_b64"]))
                known = {r["region_id"]: r for r in sig["regions"]}
                names = sorted(ref["region_ids"], key=lambda n: known[n]["direction"] != "+")
            else:
                table = struct.unpack(f"<{len(ref['genes']) * len(scores)}b", base64.b64decode(ref["z_int8_b64"]))
                names = sorted(sig["genes"], key=lambda g: g["direction"] != "+")
            wrong = []
            for r, name in enumerate(names):
                line = ref["region_ids"].index(name) if share else ref["genes"].index(name["gene"]) if name["gene"] in ref["genes"] else None
                for c, case in enumerate(order):
                    value = None if line is None else table[line * len(scores) + case]
                    if value is None or share and value == ref["missing_sentinel"]:
                        want = {"none"}
                    elif share:                      # kept to half a hundredth
                        want = {str(half_up((round(value / 10000 * 200) / 200 * 2 - 1) * steps))}
                    else:
                        want = {str(half_up(max(-1, min(1, value / ref["z_scale"] / rules["tool_z_span"])) * steps))}
                    if got.get((r, c)) not in want | ({"0", "-0"} if "0" in want else set()):
                        wrong.append((r, c, got.get((r, c)), want))
            check(f"4 {key}: every cell has the colour of its value in the file ({len(got)})", not wrong and len(got) == len(names) * len(scores), wrong[:3])
            own = re.findall(r'<g data-gene="([^"]*)"(?: data-value="([^"]*)")?><title>', svg)
            for (name, value), row in zip(own, names):
                if share:
                    want = known[row]["sample_value"] if known[row]["has_read"] else None
                else:
                    want = row["sample_log2tpm1"]
                    want = None if want is None or row["gene"] not in ref["genes"] else (want - ref["gene_means"][ref["genes"].index(row["gene"])]) / ref["gene_sds"][ref["genes"].index(row["gene"])]
                check(f"4 {key}, {name}: the sample has the value of the file", want is None and value == "" or want is not None and abs(float(value) - want) < 0.001, (value, want))
        svg = drawn[[j["what"] for j in jobs].index("phenotype")]
        marks = {n: (v, s) for n, v, s in re.findall(r'<g data-marker="([^"]*)"(?: data-value="([^"]*)")? data-reads="([^"]*)"', svg)}
        off_list = tool_tables.hidden(rules_of)
        check("4 no marker is drawn that is not shown", not off_list & set(marks) and len(marks) == len([m for m in raw["vipt"] if m["cd"] not in off_list]))
        for m in (m for m in raw["vipt"] if m["cd"] not in off_list):
            off = m["default_not_assessed"] or m["not_assessed_by_method"]
            line = None if m["nb"] is None or m["no_call_allowed"] else m["nb"]
            d = None if off or line is None else m["l2"] - line
            want = "not assessed" if off else "no line" if line is None else "borderline" if 0 < d <= 0.5 or -0.25 <= d <= 0 and m["l2"] >= 0.9 else "above" if d > 0.5 else "below"
            value, said = marks[m["cd"]]
            check(f"4 marker {m['cd']}: its value and its reading", said == want and (value == "" if off else abs(float(value) - m["l2"]) < 1e-4), (value, said, want))
        check("4 the example holds every reading", {s for _v, s in marks.values()} == {"above", "below", "borderline", "no line", "not assessed"}, marks)
        by_name = {m["cd"]: m for m in raw["vipt"]}
        for job, svg in zip(jobs, drawn):
            if job["what"] == "flow":
                for x, y, vx, vy in re.findall(r'data-plot="([^|"]*)\|([^"]*)" data-x="([^"]*)" data-y="([^"]*)"', svg):
                    check(f"4 plot {x} and {y}", abs(float(vx) - by_name[x]["l2"]) < 1e-4 and abs(float(vy) - by_name[y]["l2"]) < 1e-4)
            if job["what"] == "map":
                want = raw["vip_placement"]["planes"][job["v"]["plane"]["id"]]
                got = re.search(r'data-part="own" data-x="([^"]*)" data-y="([^"]*)"', svg)
                check(f"4 map {job['v']['plane']['id']}: the place of the sample", all(abs(float(g) - w) < 1e-4 for g, w in zip(got.groups(), want)))
                focus = next(p["focusIdx"] for p in raw["vip_ref_map"]["planesMeta"] if p["id"] == job["v"]["plane"]["id"])
                check("4 map: the cases of its groups and no other", sum(int(n) for n in re.findall(r'data-cases="(\d+)"', svg)) == sum(c in focus for c in base64.b64decode(raw["vip_ref_map"]["codesU8B64"])))
        svg = drawn[[j["what"] for j in jobs].index("expression")]
        got = [(n, float(z)) for n, z in re.findall(r'<g data-gene="([^"]*)" data-z="([^"]*)"', svg)]
        high, low = (sorted(((g["gene"], g["lineage_z"]) for g in myeloid["expr"] if g["abn"] == word), key=lambda g: -abs(g[1])) for word in ("Overexpressed", "Underexpressed"))
        check("4 expression: the genes the tool marks, each on its side, and no other", got == high + low and len(high) > 1 and len(low) == 1 and len(got) < sum(g["lineage_shown"] for g in myeloid["expr"]), got)
        check("4 expression: it says what the genes were compared with", all(t in svg for t in ("1,234 reference cases", "lineage myeloid", "blast level 60 percent")))
        got = re.findall(r'data-population="([^"]*)" data-share="([^"]*)"(?: data-low="([^"]*)" data-high="([^"]*)")?(?: data-word="([^"]*)")?', drawn[-1])
        lines = dict(raw["marrowPanel"]["lines"], thymus_type_t=raw["marrowPanel"]["thymus_type_t"])
        want = [tuple(str(lines[n][k]) for k in ("share_pct_rounded", "lower_95_rounded", "upper_95_rounded")) + (lines[n].get("word", ""),) for n, *_rest in got[:-1]]
        check("4 the marrow panel: each line with the share, the interval and the word of the file", [g[1:] for g in got[:-1]] == want and len(want) == 6 and got[-1] == ("last", "3", "", "", ""), got)
        check("4 an interval is drawn where there is one, and the drawing says what the panel is not", drawn[-1].count('data-part="range"') == 6 and words["tool_not_blast"] in drawn[-1] and "48,210 informative reads" in drawn[-1])
        svg, own = drawn[-2], raw["marrowPanel"]["picture"]
        got = re.search(r'data-part="own" data-x="([^"]*)" data-y="([^"]*)" data-open="yes"', svg)
        check("4 the map of the panel: the place of the sample, open where no share of blasts is stated", got is not None and [float(v) for v in got.groups()] == [own["cimp_score"], own["thymus_score"]] and words["tool_open_mark"] in svg)
        check("4 the map of the panel: every case of the file", sum(int(n) for n in re.findall(r'data-cases="(\d+)"', svg)) == len(own["points"]))

        def rgb(c):
            return [int(c[i:i + 2], 16) for i in (1, 3, 5)]
        low, high = rgb(rules["colour"]["tool_low"]), rgb(rules["colour"]["tool_high"])
        check("4 low is blue and high is red", low[2] > low[0] and high[0] > high[2])
        check("4 every picture has its scale", all('data-part="scale"' in svg for job, svg in zip(jobs, drawn) if job["what"] in ("signature", "expression", "populations")))

        # 5 ---- the check of what was written
        check("5 what was written agrees with the file", tool_pictures.check(payload, data) == [])

        def changed(act):
            other = copy.deepcopy(payload)
            act(other)
            return tool_pictures.check(other, data)

        def one_cell(p):
            cells = bytearray(base64.b64decode(p["signatures"][0]["cells"]))
            cells[17] = (cells[17] + 5) % 200
            p["signatures"][0]["cells"] = base64.b64encode(bytes(cells)).decode()
        for name, act in (("a cell", one_cell), ("the place of the sample", lambda p: p["signatures"][1].update(place=p["signatures"][1]["place"] + 1)),
                          ("a value of the sample", lambda p: p["signatures"][1]["rows"][0].update(own=9.9)), ("a marker", lambda p: p["phenotype"]["rows"][0].update(own=0.01)),
                          ("a plot", lambda p: p["flow"]["tubes"][0]["plots"][0].update(own=[0.0123, 1])), ("a case of the map", lambda p: p["map"][0]["groups"][0]["points"].pop()),
                          ("the place on the map", lambda p: p["map"][0].update(own=[0, 0])),
                          ("a share", lambda p: p["populations"]["rows"][0].update(share=1)), ("a word", lambda p: p["populations"]["rows"][1].update(word="another")),
                          ("a case of the map of the panel", lambda p: p["marrow_map"]["groups"][0]["points"].pop()), ("an open mark", lambda p: p["marrow_map"].update(open=False))):
            check(f"5 {name} that was changed is found", bool(changed(act)))
        done = subprocess.run([sys.executable, str(BUILDER / "check_report.py"), "--help"], capture_output=True, text=True)
        check("5 the check of the report reads this module", done.returncode == 0 and "tool_pictures.check(" in (BUILDER / "check_report.py").read_text())
        manifest = final_report.read_manifest(report)
        text = (report / "data" / "drawing" / manifest["tool_pictures"]["file"]).read_text()
        check("5 the file of the report is what the module gives", text == drawings.file_text("tool", payload))

        # 7 ---- what is shown
        out = example.not_shown()[0]
        check("7 the example holds a marker and a signature that are not shown", out in json.dumps(raw["gates"]) and any(m["cd"] == out for m in raw["vipt"])
              and example.RETIRED in raw["sig_detail"]["signatures"] and any(s[0] == example.RETIRED for s in example.SIGNATURES))
        published = tmp / "constructed_case" / "published" / "addons"
        check("7 the tables of the tool hold them", any(out in p.read_text() for p in published.rglob("*.markers.tsv")) and any(example.RETIRED in p.read_text() for p in published.rglob("cohort_signature_rows.tsv")))
        drawn_from = (report / "data" / "drawing" / manifest["tool_pictures"]["file"]).read_text()
        check("7 no picture holds them", out not in drawn_from and example.RETIRED not in drawn_from and "no longer shows" not in drawn_from)
        by_id = {t["id"]: t for t in manifest["tables"]}

        def cells(tid):
            return column_store.read_columns(report / "data", tid, by_id[tid]["files"], by_id[tid]["rows"])
        markers, signs = cells("methylation_markers"), cells("methylation_signatures")
        check("7 no table holds them", out not in markers["marker"] and len(markers["marker"]) == len(example.MARKERS) and signs["signature"] == list(example.SIGNATURE_LABELS))
        check("7 the report counts what it left out", by_id["methylation_markers"]["rows_not_shown"] == 1 == by_id["methylation_signatures"]["rows_not_shown"])
        check("7 a signature has the label the tool shows", signs["label"] == list(example.SIGNATURE_LABELS.values()))
        texts = "".join(p.read_text(errors="replace") for p in [report / "index.html", *(report / "data").rglob("*.js")])
        check("7 nothing on mutations is taken from the tool", "MADEUP_SITE_1" not in texts and not [k for k in manifest["inputs"] if "hotspot" in k] if "inputs" in manifest else "MADEUP_SITE_1" not in texts)
        gated = {(g["cx"], g["cy"]) for t in raw["gates"]["tubes"] for g in t["gates"]}
        check("7 the plots are those of the tool", {(p["x"], p["y"]) for t in payload["flow"]["tubes"] for p in t["plots"]} <= gated and payload["flow"]["start"] == "t", payload["flow"]["start"])
        for lineage, start in (("B lineage", "b"), ("myeloid", "myeloid"), ("mixed phenotype", "stem"), ("a lineage of none", "stem")):
            check(f"7 the group of plots that stands first: {lineage}", made(example.tool_figures(lineage=lineage))[1]["flow"]["start"] == start)

        # 8 ---- the marrow panel
        def panel(**how):
            some, part, _entry = made(json.loads(json.dumps(example.tool_figures(**how))))
            return some["populations"], some["marrow_map"], part, tool_tables.marrow_table(rules_of, tool_pictures.read_figures([tmp / "one.json"], rules_of), words)
        for state, name, say in (("too_few_reads", "tool_marrow_few", "1,204"), ("not_grch37", "tool_marrow_build", "GRCh37"), ("absent", "tool_marrow_absent", "no marrow panel")):
            one, two, part, (_names, table) = panel(panel=state)
            want = words[name].replace("{n}", "1,204")
            check(f"8 {state}: no share, and the reason in words", one["why"] == two["why"] == want and say in want and "populations" not in part and "marrow_map" not in part)
            check(f"8 {state}: the table has one row that says why", table["word"] == [want] and table["share"] == table["lower_95"] == table["upper_95"] == [""], table)
        shown = {}
        for lineage in ("B lineage", "T lineage", "myeloid", "mixed phenotype", "BPDCN", "not assigned"):
            _one, _two, part, (names, table) = panel(lineage=lineage)
            shown[lineage] = [r["line"] for r in part["populations"]["rows"]]
            check(f"8 {lineage}: the table has the lines of the drawing", table["line"] == [r["label"] for r in part["populations"]["rows"]] and names == tool_tables.MARROW_COLUMNS)
            check(f"8 {lineage}: a word where the tool gives one", [r["word"] for r in part["populations"]["rows"] if r["word"]] == {"B lineage": ["made-up word on abnormal B"], "T lineage": ["made-up word on thymus-type T"], "not assigned": ["made-up word on thymus-type T"]}.get(lineage, []))
            check(f"8 {lineage}: what the tool says under it", part["populations"]["note"] == rules_of["lineages"][lineage]["note"])
        whole = ["T", "B", "myeloid_with_erythroid"]
        check("8 the parts of a line are shown for the lineages of the tool alone", {k: [x for x in v if x not in whole] for k, v in shown.items()} == {
            "B lineage": ["abnormal_B", "normal_B", "monocytes", "other_myeloid_and_erythroid"], "T lineage": ["thymus_type_t", "monocytes", "other_myeloid_and_erythroid"],
            "myeloid": ["monocytes", "other_myeloid_and_erythroid"], "mixed phenotype": [], "BPDCN": [], "not assigned": ["thymus_type_t"]} and all(set(whole) <= set(v) for v in shown.values()), shown)
        few = example.tool_figures()
        few["marrowPanel"]["thymus_type_t"] = {"status": "too_few_reads", "informative_reads": 312, "share": None, "share_pct_rounded": None, "lower_95_rounded": None, "upper_95_rounded": None, "word": None}
        some, part, _entry = made(few)
        row = next(r for r in part["populations"]["rows"] if r["line"] == "thymus_type_t")
        check("8 a line with too few reads of its own says so, without a share", row["few"] and row["share"] is None and row["reads"] == 312)
        low = "not drawn by the rule of the tool"
        for lineage, stated, want in (("myeloid", None, "drawn"), ("myeloid", 50, "drawn"), ("myeloid", 49.9, low), ("myeloid", 0, low), ("T lineage", None, "open"), ("T lineage", 79.9, "open"), ("T lineage", 80, "drawn"), ("T lineage", 100, "drawn"), ("B lineage", 90, None)):
            _one, two, part, _table = panel(lineage=lineage, stated=stated)
            got = part.get("marrow_map")
            if want in ("drawn", "open"):
                check(f"8 {lineage}, {stated}: {want}", two["why"] is None and got["open"] == (want == "open"))
            else:
                check(f"8 {lineage}, {stated}: {want}", got is None and two["why"] == words["tool_marrow_by_rule" if want else "tool_marrow_no_map"], two["why"])
        for stated in (43.21, 66.77):
            _one, two, part, table = panel(lineage="myeloid", stated=stated)
            kept = tool_pictures.read_figures([tmp / "one.json"], rules_of)
            check(f"8 the stated share itself does not leave the reader ({stated})", str(stated) in (tmp / "one.json").read_text() and str(stated) not in json.dumps([two, part, table, kept]))
        other = example.tool_figures(lineage="myeloid", stated=90)
        other["marrowPanel"]["picture"]["rule"] = "Not drawn below 61 percent stated blasts."
        refused("8 a rule of the tool with another number stops the builder", lambda: made(other), "does not name 50")
        other = example.tool_figures(lineage="myeloid", stated=90)
        other["marrowPanel"]["picture"]["points"][3][2] = "unheard of"
        refused("8 a case of a group nobody named stops the builder", lambda: made(other), "1 cases of a group")
        other = example.tool_figures(lineage="myeloid", stated=90)
        other["marrowPanel"]["picture"]["scores_available"] = False
        check("8 without a score there is no map", made(other)[0]["marrow_map"]["why"] == words["tool_marrow_no_score"])
        other = example.tool_figures()
        other["marrowPanel"]["status"] = "a new state"
        refused("8 a state nobody knows stops the builder", lambda: made(other), "a new state")

        # 9 ---- the predicted expression
        old = {"ref_mean_log2_tpm1", "log2fc_vs_ref", "zscore_vs_ref"}
        case = tmp / "myeloid"
        shutil.copytree(tmp / "constructed_case", case, ignore=shutil.ignore_patterns("report", "report_check.txt"))
        there = next(case.rglob("*.figures.json"))
        there.write_text(json.dumps(myeloid, sort_keys=True, ensure_ascii=False))
        example.write_expression(there.parent, "myeloid")
        said = example.build_report(case, sys.executable)
        check("9 a report of a myeloid case is built and passes its check", said.startswith("check_report: passed"), said)
        own, tool_rows = final_report.read_manifest(case / "report"), example.predicted_expression("myeloid")[2]
        for name, folder, one, compared in (("a lineage the tool does not compare", report, manifest, False), ("the myeloid lineage", case / "report", own, True)):
            spec = {t["id"]: t for t in one["tables"]}["methylation_expression"]
            store = column_store.read_columns(folder / "data", spec["id"], spec["files"], spec["rows"])
            new = {n for n in example.EXPRESSION_COLUMNS if n.startswith("lineage_")}
            check(f"9 {name}: the columns of the wrong reference are in no table", not old & set(store) and old <= set(spec["columns_not_shown"]) and not old & set(spec["final_columns"]) and not old & set(spec["labels"]))
            check(f"9 {name}: the columns of the comparison stand only where there is one", new & set(store) == (new if compared else set()) and bool(new & set(spec["final_columns"])) == compared and bool(new & set(spec["labels"])) == compared)
            whole = [r["label"] for r in json.loads((there if compared else next((tmp / "constructed_case").rglob("*.figures.json"))).read_text())["signature_rows"]["rows"] if r.get("alignment_source") == "second_alignment"]
            over = {t["id"]: t for t in one["tables"]}["methylation_signatures"].get("input_notes") or []
            check(f"9 {name}: over the table of the signatures stands which were read from all reads", bool(whole) and [n for n in over if words["sig_all_reads"] in n] == [f"{', '.join(whole)}: {words['sig_all_reads']}"], over)
            check(f"9 {name}: the predicted values stay", store["predicted_log2_tpm1"] == [r["predicted_log2_tpm1"] for r in tool_rows])
            want = words["tool_reference"].replace("{n}", "1,234").replace("{lineage}", "myeloid").replace("{level}", "60") if compared else words["tool_not_assessable"]
            check(f"9 {name}: what stands over the table", want in (spec.get("input_notes") or []), spec.get("input_notes"))
            drawn_ = next(p for p in one["tool_pictures"]["pictures"] if p["id"] == "expression")
            check(f"9 {name}: a drawing, or the line of the tool", drawn_["why"] == (None if compared else words["tool_not_assessable"]) and ('"expression": {' in (folder / "data" / "drawing" / one["tool_pictures"]["file"]).read_text().replace('"expression":{', '"expression": {')) == compared, drawn_["why"])
            if compared:
                check("9 an empty cell of the comparison reads not assessed, never empty", store["lineage_z"] == [r["lineage_z"] or "not assessed" for r in tool_rows] and "not assessed" in store["lineage_z"])

        def of_expr(act, version="0.7.0", lineage="myeloid"):
            other = json.loads(json.dumps(example.tool_figures(lineage=lineage)))
            other["packageVersion"] = version
            act(other)
            return lambda: made(other)
        refused("9 at 0.7.0 a file without the comparison stops the builder", of_expr(lambda f: f.pop("expression_reference")), "no expression_reference")
        refused("9 at a later version too", of_expr(lambda f: f.pop("expression_reference"), "0.12.1"), "no expression_reference")
        refused("9 a gene without a field of the comparison stops the builder", of_expr(lambda f: f["expr"][3].pop("lineage_z")), "without lineage_z")
        refused("9 also in a lineage the tool does not compare", of_expr(lambda f: f["expr"][3].pop("lineage_shown"), lineage="T lineage"), "without lineage_shown")
        refused("9 a comparison without its number of cases stops the builder", of_expr(lambda f: f["expression_reference"].update(n_cases=None)), "without n_cases")
        refused("9 a state nobody knows stops the builder", of_expr(lambda f: f["expression_reference"].update(status="perhaps")), "does not know")
        refused("9 a mark on a gene that was not assessed stops the builder", of_expr(lambda f: f["expr"][3].update(abn="Overexpressed")), "does not say that it assessed it")
        refused("9 a mark in a lineage the tool does not compare stops the builder", of_expr(lambda f: f["expr"][0].update(abn="Overexpressed"), lineage="T lineage"), "does not say that it assessed it")
        refused("9 a mark of another word stops the builder", of_expr(lambda f: f["expr"][0].update(abn="abnormal")), "as 'abnormal'")
        refused("9 a file that does not name the version of the tool stops the builder", of_expr(lambda f: f.pop("expression_reference"), ""), "does not name its version")
        some, _part, entry = of_expr(lambda f: (f.pop("expression_reference"), f.pop("expr")), "0.6.8")()
        check("9 a file of an older version leaves the drawing out, by name", "expression_reference" in some["expression"]["why"] and entry["absent"] == ["expression_reference"] and [n for n, p in some.items() if p["why"]] == ["expression"])
        some, part, _entry = of_expr(lambda f: [g.update(abn=None) for g in f["expr"]])()
        check("9 where the tool marks no gene one line says so, although values lie far from the mean", some["expression"]["why"] == words["tool_no_mark"] and "expression" not in part)
        path = tmp / "one.json"
        path.write_text(json.dumps(myeloid))
        mine = tool_pictures.read_figures([path], rules_of)
        for name, act in (("a gene that is not marked", lambda p: p["rows"].append(dict(p["rows"][0], name="GENE5"))), ("a mark left out", lambda p: p["rows"].pop()), ("another value", lambda p: p["rows"][0].update(z=9.9)), ("the other side", lambda p: p["rows"][0].update(side="-"))):
            other = copy.deepcopy(marked)
            act(other)
            check(f"5 the check finds {name}", any("predicted expression" in w for w in tool_pictures.check({"expression": other}, mine)))
        check("5 and nothing in what was written", tool_pictures.check({"expression": marked}, mine) == [])

        # 6 ---- the page, in the lineage the tool compares: there every kind of picture is drawn
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(env_dir / "browsers")))
        done = subprocess.run([str(env_dir / "bin" / "python"), __file__, "--drive", str(case / "report"), str(tmp)], capture_output=True, text=True, env=env)
        check("6 the page was driven", done.returncode == 0, done.stderr[-800:])
        if done.returncode == 0:
            seen = json.loads((tmp / "seen.json").read_text())
            check("6 no error, and nothing asked of any host", not seen["errors"] and not seen["outside"], seen["errors"][:3])
            check("6 every picture in the order of the table", [b["id"] for b in seen["boxes"]] == [p["id"] for p in held["pictures"]])
            check("6 each with the sentence of its use, a drawing and a switch of its own", all(b["research"] == RESEARCH and b["svg"] == 1 for b in seen["boxes"]) and len({b["switch"] for b in seen["boxes"]}) == len(seen["boxes"]), seen["boxes"])
            check("6 every signature, group of plots and plane has its own", all(v == [f"tool:{k}", 1] for k, v in seen["parts"].items()) and len(seen["parts"]) > 6, seen["parts"])
            check("6 what is not drawn is named", [bool(b["left"]) for b in seen["boxes"]] == [b["id"] == "map" for b in seen["boxes"]])
            check("6 a signature the tool gives no cases of has its card and no drawing", seen["bare"] == [["MADEUP_LIMIT", 0], ["MADEUP_OPEN", 0]], seen["bare"])
            check("6 no width hides a part of the page", all(v <= 0 for v in seen["over"].values()), seen["over"])
            want = ["tool:" + b["id"] + (f"|{b['parts'][-1]}" if b["parts"] else "") for b in seen["boxes"]]
            check("6 what is switched on stands in the final report, with the sentence", sorted(d[0] for d in seen["final"]) == sorted(want) and all(d[1] and d[2] >= 1 for d in seen["final"]), seen["final"])
            done = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(case / "report"), "--selection", str(tmp / "saved.selection.json"), "--out", str(tmp / "final.html")], capture_output=True, text=True)
            check("6 the command line prints it", done.returncode == 0, done.stderr[-500:])
            if done.returncode == 0:
                text = (tmp / "final.html").read_text()
                check("6 the same drawings from the command line", re.findall(r'data-drawing-of="(tool:[^"]*)"', text) == [d[0] for d in seen["final"]] and text.count(RESEARCH) >= len(want), re.findall(r'data-drawing-of="([^"]*)"', text))
    print(f"test_report_tool_pictures: {DONE[0]} passed, {DONE[1]} failed")
    return 1 if DONE[1] else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--drive":
        drive(sys.argv[2], sys.argv[3])
        sys.exit(0)
    sys.exit(main())
