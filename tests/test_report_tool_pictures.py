#!/usr/bin/env python3
"""
test_report_tool_pictures.py

The pictures of the methylation tool, drawn by the report (tool_pictures.py,
report_tool_pictures.js). The values are those of the constructed example, which no
patient ever was.

  1. the tables      what the tables of the pictures and of the flow plots may say
  2. the reader      a file of figures, plain and compressed, gives what the page gives,
                     under the same names; a name that is missing leaves out the pictures
                     that need it, by name; nothing about blasts is kept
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

Usage
-----
  python3 tests/test_report_tool_pictures.py
"""

import base64
import copy
import gzip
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

ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
RESEARCH = "Research use only: this result does not feed the classification."
TABLES = {"methylation_expression", "methylation_populations"}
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
    except (tool_pictures.PictureError, ValueError) as exc:
        check(name, needle in str(exc), exc)
        return
    check(name, False, "it was taken")


def drive(report, out):
    from playwright.sync_api import sync_playwright
    report, out, seen = Path(report).resolve(), Path(out), {"errors": [], "outside": [], "parts": {}, "over": {}}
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
        page.wait_for_function("() => document.querySelectorAll('.cr-tool svg').length >= 6")
        seen["boxes"] = page.evaluate("""() => Array.from(document.querySelectorAll('.cr-tool')).map(b => ({id: b.dataset.picture, title: b.querySelector('h3').textContent,
          research: (b.querySelector('.cr-research') || {}).textContent, switch: (b.querySelector('[data-switch]') || {getAttribute: () => null}).getAttribute('data-switch'),
          svg: b.querySelectorAll('svg').length, parts: Array.from(b.querySelectorAll('.cr-tool-part')).map(p => p.dataset.partOf), left: Array.from(b.querySelectorAll('.cr-tool-left li')).map(l => l.textContent)}))""")
        for box in seen["boxes"]:
            for part in box["parts"]:
                page.click(f'.cr-tool[data-picture="{box["id"]}"] .cr-tool-part[data-part-of="{part}"]')
                page.wait_for_timeout(150)
                here = f'.cr-tool[data-picture="{box["id"]}"] '
                seen["parts"][f"{box['id']}|{part}"] = [page.get_attribute(here + "[data-switch]", "data-switch"), page.locator(here + "svg").count()]
                if part == box["parts"][-1]:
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
    check("1 six kinds of picture", {p["kind"] for p in held["pictures"]} == set(tool_pictures.KINDS))
    check("1 the words beside each", words["tool_research"] == RESEARCH)
    with tempfile.TemporaryDirectory(prefix="report_tool_pictures_") as tmp:
        tmp = Path(tmp)
        check("1 a folder of assets without the tables gives none", tool_pictures.read(tmp) is None)
        for name, old, new, needle in (
                (tool_pictures.FILE, "\tflow\t", "\tpicture_of_nothing\t", "kind is one of"), (tool_pictures.FILE, "vipt|ellipses", "vipt|unknown", "needs names"),
                (tool_pictures.FILE, "phenotype\t3", "flow\t3", "named twice"), (tool_pictures.FLOW_FILE, "b\tB lineage\t2", "b\tAnother label\t2", "one label")):
            folder = tmp / f"assets_{needle[:4]}_{len(old)}"
            folder.mkdir()
            for file in (tool_pictures.FILE, tool_pictures.FLOW_FILE):
                shutil.copyfile(assets / file, folder / file)
            text = (folder / name).read_text()
            check(f"1 the text to change is there: {old!r}", old in text)
            (folder / name).write_text(text.replace(old, new, 1))
            refused(f"1 refused: {needle}", lambda f=folder: tool_pictures.read(f), needle)

        # 2 ---- the reader
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        page = next(p for p in (tmp / "constructed_case" / "published").rglob("*.expr_report.html"))
        raw = json.loads(re.search(r"window\.__REPORT_DATA = (\{.*\});</script>", page.read_text()).group(1))
        data = tool_pictures.read_figures([page])
        (tmp / "figures.json").write_text(json.dumps(raw))
        with gzip.open(tmp / "figures.json.gz", "wt") as fh:
            json.dump(raw, fh)
        check("2 the page holds every name", set(data) == set(tool_pictures.NAMES))
        check("2 a file of figures gives the same", tool_pictures.read_figures([tmp / "figures.json"]) == data)
        check("2 compressed too, and before the page", tool_pictures.read_figures([page, tmp / "figures.json.gz"]) == data)
        check("2 what the page says of blasts is not kept", "NOT_FOR_THE_REPORT" in json.dumps(raw) and "NOT_FOR_THE_REPORT" not in json.dumps(data) and "blast_level" not in json.dumps(data))
        (tmp / "plain.html").write_text("<html><body>no values</body></html>")
        check("2 a page without values gives none", tool_pictures.read_figures([tmp / "plain.html"]) is None)
        (tmp / "broken.html").write_text("<script>window.__REPORT_DATA = {\"sample\": [</script>")
        refused("2 values that cannot be read stop the builder", lambda: tool_pictures.read_figures([tmp / "broken.html"]), "cannot be read")

        def made(figures, tables=TABLES):
            path = tmp / "one.json"
            path.write_text(json.dumps(figures))
            cfg = SimpleNamespace(assets=assets, files={})
            entry, files = tool_pictures.make(cfg, {tool_pictures.SOURCE: [path]}, tables, rules)
            return {p["id"]: p for p in entry["pictures"]}, (files["tool.js"][1] if files else {}), entry
        all_, payload, entry = made(raw)
        check("2 with every name every picture is made", all(p["why"] is None for p in all_.values()) and entry["absent"] == [])
        for lacking in ("sig_detail", "vipt", "ellipses", "vip_ref_map", "vip_placement"):
            some, part, entry = made({k: v for k, v in raw.items() if k != lacking})
            out = {n for n, p in some.items() if p["why"]}
            needs = {p["id"] for p in held["pictures"] if lacking in p["needs"]}
            check(f"2 without {lacking} the pictures that need it are left out, and it is named", out == needs and all(lacking in some[n]["why"] for n in out) and entry["absent"] == [lacking], (out, needs))
        some, _part, _entry = made(raw, {"methylation_populations"})
        check("2 without the table of the expression that picture is left out, by the name of the table", [n for n, p in some.items() if p["why"]] == ["expression"] and "methylation_expression" in some["expression"]["why"])

        # 3 ---- when a picture is shown
        for passed in (False, None):
            other = copy.deepcopy(raw)
            other["sample"]["qc"]["passed"] = passed
            some, part, entry = made(other)
            check(f"3 quality {passed}: no picture, and nothing of the tool is written", all(p["why"] for p in some.values()) and part == {} and entry["file"] is None)
            check(f"3 quality {passed}: the reason is said", {p["why"] for p in some.values()} == {words["tool_quality" if passed is False else "tool_no_figures"]})
        applies = [k for k, s in raw["sig_detail"]["signatures"].items() if s["applicable"]]
        check("3 the example holds a signature that does not apply", 0 < len(applies) < len(raw["sig_detail"]["signatures"]))
        check("3 only a signature that applies is written", [s["key"] for s in payload["signatures"]] == applies and [p[0] for p in all_["signatures"]["parts"]] == applies)
        check("3 the other one is named with the reason", all_["signatures"]["left"] == [[s["label"], words["tool_not_for_lineage"]] for s in raw["sig_detail"]["signatures"].values() if not s["applicable"]])
        other = copy.deepcopy(raw)
        for s in other["sig_detail"]["signatures"].values():
            s["applicable"] = False
        some, _part, _entry = made(other)
        check("3 where none applies one line says so", some["signatures"]["why"] == words["tool_none_applies"])
        shown = [p for p in raw["vip_ref_map"]["planesMeta"] if not raw["vip_placement"]["planeDisplay"][p["id"]]["muted"]]
        check("3 a plane the tool leaves out is not drawn", [m["id"] for m in payload["map"]] == [p["id"] for p in shown] and len(shown) < 3 and len(all_["map"]["left"]) == 3 - len(shown))
        other = copy.deepcopy(raw)
        other["vip_placement"]["available"] = False
        check("3 a sample without a place has no map", made(other)[0]["map"]["why"] == words["tool_no_place"])

        # 4 ---- the drawing against the file
        rows = [{"name": f"GENE{i}", "z": round((i - 130) / 37, 4), "change": round((i - 130) / 50, 4), "about": ""} for i in range(260)]
        people = [{"name": "one", "group": "a", "share": 0.612, "low": 0.58, "high": 0.64}, {"name": "two", "group": "b", "share": 0.03, "low": None, "high": None}]
        jobs = [{"what": "signature", "v": {"signature": s}} for s in payload["signatures"]] + [{"what": "flow", "v": {"tube": t}} for t in payload["flow"]["tubes"]] \
            + [{"what": "map", "v": {"plane": m}} for m in payload["map"]] + [{"what": "phenotype", "v": payload["phenotype"]}, {"what": "expression", "v": {"rows": rows}}, {"what": "populations", "v": {"rows": people}}]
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
        for m in raw["vipt"]:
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
        ranked = sorted(rows, key=lambda r: -r["z"])
        most = rules["tool_genes"]
        check("4 expression: the highest and the lowest, that many of each", most == 100 and got == [(r["name"], r["z"]) for r in ranked[:most]] + [(r["name"], r["z"]) for r in ranked[::-1][:most]])
        check("4 populations: each with its share, an interval where there is one", re.findall(r'data-population="([^"]*)" data-share="([^"]*)"', drawn[-1]) == [("one", "0.612"), ("two", "0.03")] and drawn[-1].count('data-part="range"') == 1)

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
                          ("the place on the map", lambda p: p["map"][0].update(own=[0, 0]))):
            check(f"5 {name} that was changed is found", bool(changed(act)))
        done = subprocess.run([sys.executable, str(BUILDER / "check_report.py"), "--help"], capture_output=True, text=True)
        check("5 the check of the report reads this module", done.returncode == 0 and "tool_pictures.check(" in (BUILDER / "check_report.py").read_text())
        manifest = final_report.read_manifest(report)
        text = (report / "data" / "drawing" / manifest["tool_pictures"]["file"]).read_text()
        check("5 the file of the report is what the module gives", text == drawings.file_text("tool", payload))
        spec = {t["id"]: t for t in manifest["tables"]}["methylation_expression"]
        z = column_store.read_columns(report / "data", spec["id"], spec["files"], spec["rows"])["zscore_vs_ref"]

        # 6 ---- the page
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(env_dir / "browsers")))
        done = subprocess.run([str(env_dir / "bin" / "python"), __file__, "--drive", str(report), str(tmp)], capture_output=True, text=True, env=env)
        check("6 the page was driven", done.returncode == 0, done.stderr[-800:])
        if done.returncode == 0:
            seen = json.loads((tmp / "seen.json").read_text())
            check("6 no error, and nothing asked of any host", not seen["errors"] and not seen["outside"], seen["errors"][:3])
            check("6 every picture in the order of the table", [b["id"] for b in seen["boxes"]] == [p["id"] for p in held["pictures"]])
            check("6 each with the sentence of its use, a drawing and a switch of its own", all(b["research"] == RESEARCH and b["svg"] == 1 for b in seen["boxes"]) and len({b["switch"] for b in seen["boxes"]}) == len(seen["boxes"]), seen["boxes"])
            check("6 every signature, group of plots and plane has its own", all(v == [f"tool:{k}", 1] for k, v in seen["parts"].items()) and len(seen["parts"]) > 6, seen["parts"])
            check("6 what is not drawn is named", [bool(b["left"]) for b in seen["boxes"]] == [b["id"] in ("signatures", "map") for b in seen["boxes"]])
            check("6 no width hides a part of the page", all(v <= 0 for v in seen["over"].values()), seen["over"])
            want = ["tool:" + b["id"] + (f"|{b['parts'][-1]}" if b["parts"] else "") for b in seen["boxes"]]
            check("6 what is switched on stands in the final report, with the sentence", sorted(d[0] for d in seen["final"]) == sorted(want) and all(d[1] and d[2] >= 1 for d in seen["final"]), seen["final"])
            done = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(report), "--selection", str(tmp / "saved.selection.json"), "--out", str(tmp / "final.html")], capture_output=True, text=True)
            check("6 the command line prints it", done.returncode == 0, done.stderr[-500:])
            if done.returncode == 0:
                text = (tmp / "final.html").read_text()
                check("6 the same drawings from the command line", re.findall(r'data-drawing-of="(tool:[^"]*)"', text) == [d[0] for d in seen["final"]] and text.count(RESEARCH) >= len(want), re.findall(r'data-drawing-of="([^"]*)"', text))
            check("6 the bars of the example are the z-scores of its table", len(z) == spec["rows"] and len({v for v in z}) > 1)
    print(f"test_report_tool_pictures: {DONE[0]} passed, {DONE[1]} failed")
    return 1 if DONE[1] else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--drive":
        drive(sys.argv[2], sys.argv[3])
        sys.exit(0)
    sys.exit(main())
