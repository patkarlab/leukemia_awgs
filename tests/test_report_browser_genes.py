#!/usr/bin/env python3
"""
test_report_browser_genes.py

The tab Genes of the report of a case, seen in a browser. The report is the
constructed example (tests/constructed_case/constructed_case.zip), which no patient
ever was. What is expected is counted here from the tables of the report.

  1. the filters       one bar; a button for each virtual panel and each use, with the number
                       of its genes; where each filter starts
  2. the genes         those of the panels chosen, any of them or all of them; the search;
                       "with a finding"; sorted by each heading, both ways
  3. the findings      every row of the starting view of the other tabs that passes the filters,
                       once; what is shown and what is hidden, in numbers; what no gene can
                       carry, in words; the buttons of the kinds; sorted by each heading
  4. a gene            its findings and no others; without one it says so, with its depth, its
                       share at 15x and its copies; one that was not assessed says that; one
                       whose findings the filters hide says that
  5. each filter       by itself, against what the cells of the tables say
  6. what is known     of the genes of a virtual panel that is chosen, and of the gene chosen
  7. one state         a tick and an exclusion here show in the table of the other tab
                       and the other way round
  8. a hypothesis      the highlighted genes are those of the chosen one
  9. two tabs          one state of the filters for Genes and Variants; an included finding a
                       filter hides stays included, and the bar says so; the filters are saved
                       with the selection and come back; "clear all" takes them away
 10. every gene opens without an error, nothing is asked of any host, no column is out of
     view at 1280, 1440 and 2560 points, and the cells of a row meet in one line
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
TOP = "constructed_case"
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])


TABS = {"genes": '.cr-tab[data-tab="genes"] ', "variants": '.cr-tab[data-tab="variants"] .cr-part[data-part="pass"] '}
VIEW = """() => {
  const t = document.querySelector('.cr-panel[data-panel="genes"]'), tab = document.querySelector('.cr-tab[data-tab="genes"]'), text = e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null;
  return { chips: Array.from(tab.querySelectorAll('.cr-bar [data-filter]')).filter(g => g.classList.contains('cr-chips')).map(g => [g.dataset.filter, Array.from(g.querySelectorAll('.cr-chip')).map(b => [b.dataset.value, (n => n ? Number(n.textContent) : null)(b.querySelector('.cr-chip-n')), b.getAttribute('aria-pressed') === 'true'])]),
    counts: Object.fromEntries(Array.from(tab.querySelectorAll('.cr-bar [data-count]')).map(n => [n.dataset.count, n.dataset.n ? Number(n.dataset.n) : text(n)])),
    genes: Array.from(t.querySelectorAll('[data-entry]')).map(r => [r.dataset.entry].concat(Array.from(r.children).slice(1).map(text))),
    rows: Array.from(t.querySelectorAll('[data-finding-of]')).map(r => [r.dataset.findingOf, r.dataset.findingKey, text(r), r.closest('table').dataset.list]),
    title: text(t.querySelector('[data-variations] h3')), kinds: Array.from(t.querySelectorAll('.cr-kinds button')).map(b => b.textContent),
    nothing: (n => n ? [n.dataset.state, text(n)] : null)(t.querySelector('.cr-nothing')), left: Array.from(t.querySelectorAll('[data-left-out]')).map(n => [n.dataset.leftOut, text(n)]),
    known: Array.from(t.querySelectorAll('[data-known]')).map(n => [n.dataset.known, text(n)]), beyond: (n => n ? Number(n.dataset.beyond) : null)(t.querySelector('[data-beyond]')),
    uneven: Array.from(t.querySelectorAll('.cr-variations tr, .cr-genetable tr')).filter(r => { const c = Array.from(r.children).map(e => e.getBoundingClientRect()).filter(b => b.width); return c.some(b => Math.abs(b.top - c[0].top) > 0.6 || Math.abs(b.bottom - c[0].bottom) > 0.6); }).length,
    over: Array.from(t.querySelectorAll('.cr-box')).map(b => b.scrollWidth - b.clientWidth).concat([document.documentElement.scrollWidth - window.innerWidth]) };
}"""
STATE = """([t, k]) => { const f = e => e ? [!!(e.querySelector('input[type=checkbox]') || {}).checked, (e.querySelector('[data-act="exclude"]') || {getAttribute: () => null}).getAttribute('aria-pressed')] : null;
  return [f(Array.from(document.querySelectorAll('.rt[data-table="' + t + '"] [data-key]')).find(e => e.dataset.key === k)),
          f(Array.from(document.querySelectorAll('[data-panel="genes"] [data-state-of="' + t + '"]')).find(e => e.dataset.stateKey === k))]; }"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"errors": [], "outside": [], "groups": {}, "filters": {}, "genes": {}, "states": {}, "over": {}, "uneven": {}}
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

        def tab(name):
            page.click(f'.cr-tablink[data-tab="{name}"]')
            page.wait_for_timeout(500)

        def chip(name, value, on="genes"):
            page.click(f'{TABS[on]}.cr-bar [data-filter="{name}"] .cr-chip[data-value={json.dumps(value)}]')
            page.wait_for_timeout(120)

        def clear(on="genes"):
            page.click(TABS[on] + '.cr-bar [data-act="filters-clear"]:not([disabled])')
            page.wait_for_timeout(120)

        def act(name):
            page.click(f'[data-panel="genes"] [data-act="{name}"]')
            page.wait_for_timeout(120)

        def lines():
            return page.eval_on_selector_all('.rt[data-table="variants_pass"] tbody [data-key]', "l => l.map(n => n.dataset.key)")
        tab("genes")
        seen["start"] = page.evaluate(VIEW)
        for width in (1100, 1280, 1440, 1920, 2560):
            page.set_viewport_size({"width": width, "height": 900})
            page.wait_for_timeout(100)
            got = page.evaluate(VIEW)
            seen["over"][str(width)], seen["uneven"][str(width)] = got["over"], got["uneven"]
        page.set_viewport_size({"width": 1440, "height": 900})
        act("genes-all")
        seen["all"] = page.evaluate(VIEW)["genes"]
        seen["sorted"] = {}
        for name in ("gene", "role", "copies", "findings"):
            for way in (1, 2):
                page.click(f'[data-panel="genes"] .cr-genetable [data-heading="{name}"] button')
                page.wait_for_timeout(60)
                seen["sorted"][f"genes {name} {way}"] = [page.get_attribute(f'[data-panel="genes"] .cr-genetable [data-heading="{name}"]', "aria-sort"), page.evaluate(VIEW)["genes"]]
        page.click('[data-panel="genes"] .cr-genetable [data-heading="gene"] button')
        for which, names in plan["headings"].items():
            for name in names:
                for way in (1, 2):
                    page.click(f'[data-panel="genes"] [data-list="{which}"] [data-heading="{name}"] button')
                    page.wait_for_timeout(60)
                    seen["sorted"][f"{which} {name} {way}"] = [page.get_attribute(f'[data-panel="genes"] [data-list="{which}"] [data-heading="{name}"]', "aria-sort"), [r[1] for r in page.evaluate(VIEW)["rows"] if r[3] == which]]
        for name in plan["groups"]:
            chip("panels", name)
            seen["groups"][name] = page.evaluate(VIEW)
            chip("panels", name)
        for way in (0, 1):
            for name in plan["two"]:
                chip("panels", name)
            chip("panels-all", plan["ways"][way])
            seen["two " + str(way)] = [x[0] for x in page.evaluate(VIEW)["genes"]]
            clear()
        for name, control, value in plan["filters"]:
            if value is None:
                page.fill(TABS["genes"] + f'.cr-bar [data-filter-box="{control}"]', name)
                page.wait_for_timeout(120)
            else:
                chip(control, value)
            seen["filters"][name] = page.evaluate(VIEW)
            clear()
        page.fill(TABS["genes"] + ".cr-bar .cr-search", plan["search"])
        page.wait_for_timeout(150)
        seen["search"] = page.evaluate(VIEW)["genes"]
        clear()
        seen["cleared"] = page.evaluate(VIEW)
        act("genes-all")
        seen["kinds"] = []
        for n in range(len(plan["kinds"])):
            page.click(f'[data-panel="genes"] .cr-kinds button >> nth={n + 1}')
            page.wait_for_timeout(120)
            seen["kinds"].append(page.evaluate(VIEW)["rows"])
        page.click('[data-panel="genes"] .cr-kinds button >> nth=0')
        for name in plan["genes"]:
            page.click(f'[data-panel="genes"] [data-entry="{name}"]')
            page.wait_for_timeout(100)
            seen["genes"][name] = page.evaluate(VIEW)
        act("whole-group")
        # one state: set here, then there
        for table, key, where in plan["states"]:
            here, there = f'[data-panel="genes"] tr[data-finding-of="{table}"][data-finding-key={json.dumps(key)}]', f'.rt[data-table="{table}"] [data-key={json.dumps(key)}]'
            page.evaluate("(w) => REPORT_PAGE.showTab(w[0], w[1])", where)
            page.wait_for_timeout(500)
            tab("genes")
            got = [page.evaluate(STATE, [table, key])]
            page.click(here + " input[type=checkbox]")
            page.wait_for_timeout(250)
            got.append(page.evaluate(STATE, [table, key]))
            page.click(here + ' [data-act="exclude"]')
            page.wait_for_timeout(250)
            got.append(page.evaluate(STATE, [table, key]))
            page.evaluate("(w) => REPORT_PAGE.showTab(w[0], w[1])", where)
            page.wait_for_timeout(300)
            page.click(there + ' [data-act="exclude"]')
            page.wait_for_timeout(250)
            got.append(page.evaluate(STATE, [table, key]))
            page.click(there + " input[type=checkbox]")
            page.wait_for_timeout(250)
            got.append(page.evaluate(STATE, [table, key]))
            tab("genes")
            got.append(page.evaluate(STATE, [table, key]))
            page.click(here + " input[type=checkbox]")
            page.wait_for_timeout(250)
            seen["states"][table] = got
        # a row included beyond the starting view
        page.evaluate("([t, k]) => { REPORT_PAGE.selection().set(t, k, true, []); }", plan["beyond"])
        tab("variants")
        tab("genes")
        seen["beyond"] = page.evaluate(VIEW)["beyond"]
        page.evaluate("([t, k]) => { REPORT_PAGE.selection().set(t, k, false, null); }", plan["beyond"])
        page.evaluate("(k) => REPORT_PAGE.choose('cn_hypotheses', k)", plan["other"])
        page.wait_for_timeout(600)
        tab("genes")
        seen["other"] = page.evaluate(VIEW)
        page.click(f'[data-panel="genes"] [data-entry="{plan["opens"]}"]')
        page.wait_for_timeout(150)
        page.click('[data-panel="genes"] [data-act="open-gene"]')
        page.wait_for_timeout(700)
        seen["opened"] = [page.eval_on_selector(".cr-tab:not([hidden])", "e => e.dataset.tab"), page.get_attribute('.cr-tab[data-tab="copy_number"] [data-panel="gene"] h3', "data-gene")]
        # one state for two tabs: a filter that hides an included finding
        page.evaluate("(k) => REPORT_PAGE.choose('cn_hypotheses', k)", plan["start"])
        tab("variants")
        page.evaluate("(k) => { const S = REPORT_PAGE.selection(); S.set('variants_pass', k, true, []); }", plan["hide"][0])
        tab("genes")
        chip("panels", plan["hide"][1])
        chip("callers", "2")
        seen["hidden"] = page.evaluate(VIEW)
        tab("variants")
        seen["lines"] = lines()
        seen["bar"] = page.eval_on_selector_all(TABS["variants"] + '.cr-bar .cr-chip[aria-pressed="true"]', "l => l.map(n => n.dataset.value)")
        seen["kept"] = page.evaluate("(k) => REPORT_PAGE.selection().has('variants_pass', k)", plan["hide"][0])
        page.click("#final-open")
        page.wait_for_selector("#final-body[data-drawings] article.fr")
        seen["final"] = page.evaluate("(k) => document.querySelectorAll('article.fr tr[data-table=\"variants_pass\"][data-key=\"' + CSS.escape(k) + '\"]').length", plan["hide"][0])
        page.click(plan["close"])
        page.wait_for_timeout(400)
        seen["files"] = page.evaluate("""() => { const n = document.querySelector('[data-panel=record]'); REPORT_PAGE.showTab(n.closest('.cr-tab').dataset.tab, n.closest('.cr-part').dataset.part);
          return Array.from(n.querySelectorAll('[data-filters-of=bar]')).map(d => d.previousElementSibling.textContent + ': ' + d.textContent); }""")
        tab("variants")
        with page.expect_download() as got:
            page.click(plan["save"])
        saved = Path(out_json).parent / "saved.json"
        got.value.save_as(saved)
        seen["saved"] = json.loads(saved.read_text())
        clear("variants")
        seen["lines cleared"] = lines()
        page.set_input_files(plan["load"], str(saved))
        page.wait_for_timeout(700)
        seen["lines loaded"] = lines()
        browser.close()
    Path(out_json).write_text(json.dumps(seen))


def main():
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    if not python.is_file():
        print(f"FAIL  no environment with a browser at {env_dir}: see docs/REPORT_TESTS.md; test_report_browser_genes: 0 passed, 1 failed")
        return 1
    sys.path.insert(0, str(BUILDER))
    import column_store
    import final_report
    import table_view
    with tempfile.TemporaryDirectory(prefix="report_browser_genes_") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / TOP / "report"
        manifest = final_report.read_manifest(report)
        specs, words, missing = {t["id"]: t for t in manifest["tables"]}, manifest["labels"], set(manifest["words"])
        start = specs["cn_hypotheses"]["choice"]["start"]

        def cells(table):
            return column_store.read_columns(report / "data", table, specs[table]["files"], specs[table]["rows"])

        def view(table, hypothesis):
            c, spec = cells(table), specs[table]
            out = []
            for r in table_view.evaluate(c, {"filters": spec["default_filters"], "sort": spec["default_sort"]}, missing):
                if (spec["form"].get("follows") or {}).get("column") and c["hypothesis"][r] not in (hypothesis, "every hypothesis"):
                    continue
                out.append(dict({n: c[n][r] for n in c}, _key="|".join(c[k][r] for k in spec["key"])))
            return out
        held = manifest["gene_groups"]
        entries = {g["gene"]: g for g in held["genes"]}
        named = {"variants_pass": ["Gene"], "germline_candidates": ["Gene"], "rearrangement_events": ["side_a_name", "side_b_name"], "duplication_rows": ["gene", "gene_set"],
                 "cn_drivers": ["gene"], "cn_changes": ["gene"]}

        START = {"callers": 0, "reads": 2, "share": None, "synonymous": False, "population": None, "hotspot": False, "sources": 0, "inner": "both"}
        callers = {"variants_pass": "VariantCaller_Count", "germline_candidates": "VariantCaller_Count", "rearrangement_events": "callers_n"}
        reads = {"variants_pass": "ALT_COUNT", "germline_candidates": "ALT_COUNT", "rearrangement_events": "support_reads", "duplication_rows": "reads"}
        small = ("variants_pass", "germline_candidates")

        def number(text):
            try:
                return float(text)
            except ValueError:
                return None

        def passes(table, row, **more):
            """Whether a row is in view under the filters, by the cells of its table. A cell
            that states no number leaves nothing out."""
            f = dict(START, **more)
            for columns, least in ((callers, f["callers"]), (reads, f["reads"])):
                n = number(row[columns[table]]) if table in columns else None
                if n is not None and n < least:
                    return False
            if table == "cn_changes" and f["inner"] == "both" and not (row["junction"] == "at both edges" and row["gene_exons"] != "none"):
                return False
            if table in small:
                share, often = number(row["VAF_pct"]), number(row["Max_AF"])
                said = [t for t in json.loads(row["service_tablets"]) if t[0] in ("oncokb", "clinvar", "acmg", "cancervar", "oncovi")]
                yes, unasked = sum(t[2] in ("strong", "warm") for t in said), sum(t[2] in ("not asked", "failed") for t in said)
                hot = next(t[2] for t in json.loads(row["service_tablets"]) if t[0] == "hotspot")
                if f["share"] is not None and share is not None and share < f["share"] or f["synonymous"] and row["Consequence"] == "synonymous_variant" \
                        or f["population"] is not None and often is not None and often > f["population"] or f["hotspot"] and hot == "neutral" \
                        or yes < f["sources"] and not (unasked and yes + unasked >= f["sources"]):
                    return False
            return True

        def findings(hypothesis, shown=True, **more):
            """{(table, key): the entries of the panel the row names}, of the rows in view
            under the filters, or of all"""
            out = {}
            for table, columns in named.items():
                for row in view(table, hypothesis):
                    if row.get("region") == "not applicable" or table == "cn_changes" and row["genes"] == "none" or shown and not passes(table, row, **more):
                        continue
                    out[(table, row["_key"])] = {n for c in columns for n in re.split(r"[,;/|]\s*|::", row[c]) if n in entries}
            return out
        want, every = findings(start), findings(start, shown=False)
        groups, uses = [g["name"] for g in held["groups"]], [u["name"] for u in held["uses"]]
        in_group = {name: {g for g, e in entries.items() if i in e["groups"]} for i, name in enumerate(groups)}
        used = {name: {g for g, e in entries.items() if i in e["uses"]} for i, name in enumerate(uses)}
        of = {g: {k for k, v in want.items() if g in v} for g in entries}
        ids = {n: i for i, n in enumerate(cells("not_assessed")["name"])}
        none = sorted(g for g in entries if not of[g])
        behind = [g for g in none if any(g in v for v in every.values())]
        none = [g for g in none if g not in behind]
        not_read = [g for g in none if g in ids]
        read = [g for g in none if g not in ids]
        markers = held["markers"]
        other = next(k for k in cells("cn_hypotheses")["hypothesis"] if k != start and {r["gene"] for r in view("cn_drivers", k)} != {r["gene"] for r in view("cn_drivers", start)}
                     or k != start and [r["copies"] for r in view("cn_drivers", k)] != [r["copies"] for r in view("cn_drivers", start)])
        part = {i[1]: [t["id"], p["id"]] for t in manifest["tabs"] for p in t["parts"] for i in p["items"]}
        pick = {t: next(k for (table, k), v in want.items() if table == t and v) for t in named}
        beyond = cells("variants_pass")
        hidden = next("|".join(beyond[k][r] for k in specs["variants_pass"]["key"]) for r in range(specs["variants_pass"]["rows"]) if beyond["on_panel"][r] == "no")
        bar = {c["name"]: c for c in manifest["filter_bar"]}
        driver = next(o for o in bar["uses"]["options"] if len(o["uses"]) > 1)
        in_view = view("variants_pass", start)
        hide = next([row["_key"], g] for row in in_view if row["VariantCaller_Count"] == "1" and passes("variants_pass", row) for g in groups if row["Gene"] in in_group[g])
        two = next([a, b] for a in groups for b in groups if in_group[a] & in_group[b] and in_group[a] - in_group[b] and in_group[b] - in_group[a])
        filters = {"2": ("callers", {"callers": 2}), "3": ("callers", {"callers": 3}), "5": ("reads", {"reads": 5}), "10%": ("share", {"share": 10}), "0.1%": ("population", {"population": 0.001}),
                   bar["synonymous"]["label"]: ("synonymous", {"synonymous": True}), bar["hotspot"]["label"]: ("hotspot", {"hotspot": True}),
                   bar["sources"]["options"][1]["label"]: ("sources", {"sources": 1}), bar["sources"]["options"][2]["label"]: ("sources", {"sources": 2}), "all": ("inner", {"inner": "all"})}
        plan = {"groups": groups, "genes": sorted(entries), "search": "gene1", "kinds": manifest["gene_findings"]["kinds"], "start": start, "two": two, "ways": [o["label"] for o in bar["panels"]["options"]],
                "states": [[t, pick[t], part[t]] for t in ("variants_pass", "germline_candidates", "rearrangement_events", "cn_changes", "cn_drivers", "duplication_rows")], "other": other,
                "filters": [[v, c, v] for v, (c, _f) in filters.items()] + [["7", "reads", None], [driver["label"], "uses", driver["label"]]],
                "headings": {"other": ["include", "kind", "change", "gene", "value", "support", "callers", "reading"], "small": ["include", "gene", "change", "value", "support", "callers", "sources"]},
                "beyond": ["variants_pass", hidden], "opens": next(g for g in sorted(entries) if of[g] and entries[g]["regions"]), "hide": hide,
                "save": "#selection-save", "load": "#selection-load", "close": "#final-close"}
        out = tmp / "seen.json"
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report), str(out)], capture_output=True, text=True, timeout=600,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"), REPORT_PLAN=json.dumps(plan)))
        check("the browser ran through every step", done.returncode == 0 and out.is_file(), (done.stdout + done.stderr)[-900:])
        if out.is_file():
            seen = json.loads(out.read_text())

            def keys(view_):
                return sorted((r[0], r[1]) for r in view_["rows"])
            first = seen["start"]
            chips = dict((name, listed) for name, listed in first["chips"])
            check("1 a button for each virtual panel, with the number of its genes", [c[:2] for c in chips["panels"]] == [[g, len(in_group[g])] for g in groups], chips["panels"])
            check("1 a button for each use, with the number of its genes; driver genes are those mutated, lost or gained",
                  [c[:2] for c in chips["uses"]] == [[o["label"], len(set().union(*(used[u] for u in o["uses"])))] for o in bar["uses"]["options"]], chips["uses"])
            check("1 the start: one caller, two reads, and changes inside genes with both edges and an exon",
                  [[c[0] for c in chips[n] if c[2]] for n in ("panels", "uses", "callers", "reads", "synonymous", "hotspot", "inner")] == [[], [], ["1"], ["2"], [], [], [bar["inner"]["options"][0]["label"]]], first["chips"])
            check("2 every gene of the panel is listed", {x[0] for x in seen["all"]} == set(entries), len(seen["all"]))
            check("2 at the start the genes with a finding, each with its number", {x[0]: x[3] for x in first["genes"]} == {g: str(len(of[g])) for g in entries if of[g]}, first["genes"][:4])
            check("2 the search", {x[0] for x in seen["search"]} == {g for g in entries if "gene1" in g.lower()} and seen["search"], seen["search"])
            check("3 every finding that passes the filters, once", keys(first) == sorted(want), (len(first["rows"]), len(want)))
            smalls = [sum(k[0] in small for k in which) for which in (want, every)]
            check("3 what is shown and what is hidden, in numbers", first["counts"]["shown"].startswith(f"{smalls[0]} of {smalls[1]} ") and f", {len(want) - smalls[0]} of {len(every) - smalls[1]} " in first["counts"]["shown"]
                  and first["counts"]["hidden"] == len(every) - len(want) > 0, (first["counts"], smalls, len(want), len(every)))
            for name in groups:
                g = seen["groups"][name]
                mine = {k for k, v in want.items() if v & in_group[name]}
                check(f"2 {name}: its genes", {x[0] for x in g["genes"]} == in_group[name], g["genes"][:3])
                check(f"3 {name}: the findings in its genes", keys(g) == sorted(mine) and g["counts"].get("hidden", 0) == len(every) - len(mine), (len(g["rows"]), len(mine), g["counts"]))
                known = {m["gene"] for m in markers if m["group"] == name and any(m["gene"] in v for v in want.values())}
                check(f"6 {name}: what is known of its genes that have a finding, and of no other", {k[0] for k in g["known"]} == known, (g["known"], known))
            check("6 (a panel with a gene of which something is known)", any(g["known"] for g in seen["groups"].values()))
            check("2 any of two panels, and all of them", set(seen["two 0"]) == in_group[two[0]] | in_group[two[1]] and set(seen["two 1"]) == in_group[two[0]] & in_group[two[1]] != in_group[two[0]] | in_group[two[1]], (seen["two 0"], seen["two 1"]))
            for name, (control, more) in dict(filters, **{"7": ("reads", {"reads": 7})}).items():
                wanted = sorted(findings(start, **more))
                check(f"5 {control} {name}: what the cells of the tables say", keys(seen["filters"][name]) == wanted, (len(seen["filters"][name]["rows"]), len(wanted)))
                check(f"5 ({control} {name} leaves something out, or lets something in)", wanted != sorted(want), len(wanted))
            check("5 driver genes", keys(seen["filters"][driver["label"]]) == sorted(k for k, v in want.items() if v & set().union(*(used[u] for u in driver["uses"]))))
            check("9 clear all takes every filter away", keys(seen["cleared"]) == sorted(want) and seen["cleared"]["chips"] == first["chips"])
            for name, (says, listed) in seen["sorted"].items():
                which, heading, way = name.split()
                back = seen["sorted"][f"{which} {heading} {3 - int(way)}"]
                check(f"2, 3 {name}: the heading says the order, both ways", {says, back[0]} == {"ascending", "descending"} and sorted(map(str, listed)) == sorted(map(str, back[1])), (says, back[0]))
            names_ = [x[0] for x in seen["sorted"]["genes gene 1"][1]]
            check("2 sorted by the name and the other way round", names_ == seen["sorted"]["genes gene 1"][1] or names_ == [x[0] for x in seen["sorted"]["genes gene 2"][1]][::-1], names_[:4])
            rows_of = {row["_key"]: row for row in in_view}
            for way in (1, 2):
                says, listed = seen["sorted"][f"small support {way}"]
                numbers = [number(rows_of[k]["ALT_COUNT"]) for k in listed if k in rows_of]
                check(f"3 sorted by the reads, {says}", numbers == sorted(numbers, reverse=says == "descending"), numbers)
            check("3 (a finding that belongs to no entry of the panel is there too)", any(not v for v in want.values()))
            whole = sum(r["genes"] in ("not applicable", "none") and (r["region"] == "not applicable" or passes("cn_changes", r)) for r in view("cn_changes", start))
            check("3 what no gene can carry is counted in words", first["left"][0][0] == "cn_changes" and first["left"][0][1].split(",")[0].endswith(f": {whole}"), first["left"])
            check("3 every kind has its button, and together they are all", len(seen["kinds"]) == len(plan["kinds"]) and sum(len(k) for k in seen["kinds"]) == len(want) and all(seen["kinds"]), [len(k) for k in seen["kinds"]])
            depth = cells("qc_region_depth")
            for gene in sorted(entries):
                g = seen["genes"][gene]
                if of[gene]:
                    check(f"4 {gene}: its findings and no others", {(r[0], r[1]) for r in g["rows"]} == of[gene] and g["title"].endswith(gene.replace("_", " ")), g["rows"][:2])
            check("4 (a gene without a variation, and one that was not assessed)", read and not_read)
            for gene in behind:
                g = seen["genes"][gene]
                check(f"4 {gene}: its findings are hidden, and it says so", not g["rows"] and g["nothing"][0] == "hidden", g["nothing"])
            for gene in read:
                g, r = seen["genes"][gene], depth["region"].index(entries[gene]["regions"][0])
                check(f"4 {gene}: without a variation it says so, with its depth, its share at 15x and its copies", g["nothing"][0] == "no variation" and g["nothing"][1].startswith(words["no_variation"])
                      and f"{depth['mean_depth'][r]}x" in g["nothing"][1] and f"{depth['pct_at_15'][r]}%" in g["nothing"][1] and re.search(r"with (\d+ cop|2 of one)", g["nothing"][1]), g["nothing"])
            for gene in not_read:
                g = seen["genes"][gene]
                check(f"4 {gene}: not assessed says that, why, and never that there is no variation", g["nothing"][0] == "not assessed" and cells("not_assessed")["reason"][ids[gene]] in g["nothing"][1]
                      and words["no_variation"] not in g["nothing"][1] and next(x for x in g["genes"] if x[0] == gene)[3] == words["not_assessed"], g["nothing"])
            for gene in sorted({m["gene"] for m in markers}):
                check(f"6 {gene}: therapy, direction and lesion as the asset table has them", {t for _g, t in seen["genes"][gene]["known"]} == {f"{m['therapy']}, {m['direction']} {m['lesion']}" for m in markers if m["gene"] == gene}, seen["genes"][gene]["known"])
            for table, got in seen["states"].items():
                steps = [[False, "false"], [True, "false"], [False, "true"], [False, "false"], [True, "false"], [True, "false"]]
                check(f"7 {table}: a tick and an exclusion are one state on both tabs, set in either", got == [[w, w] for w in steps], got)
            check("3 a row included beyond the starting view is counted in words", seen["beyond"] == 1, seen["beyond"])
            drawn = {r["gene"]: r for r in view("cn_drivers", other)}
            check("8 the highlighted genes are those of the chosen hypothesis", {(r[0], r[1]) for r in seen["other"]["rows"]} == set(findings(other))
                  and all(r["copies"] in next(x for x in seen["other"]["genes"] if x[0] == g)[2] for g, r in drawn.items() if re.fullmatch(r"[\d.]+", r["copies"])), [x[:3] for x in seen["other"]["genes"]])
            check("4 its exons open on the tab of copy number", seen["opened"] == ["copy_number", plan["opens"]], seen["opened"])
            expected = {row["_key"] for row in in_view if row["Gene"] in in_group[hide[1]] and passes("variants_pass", row, callers=2)}
            check("9 a panel and a filter chosen on Genes hold on Variants", set(seen["lines"]) == expected and seen["bar"].count(hide[1]) == 1 and "2" in seen["bar"], (seen["lines"], sorted(expected), seen["bar"]))
            check("9 an included finding that is hidden is counted, and stays included and in the final report", seen["hidden"]["counts"].get("included") == 1 and seen["kept"] and hide[0] not in seen["lines"]
                  and seen["final"] == 1, (seen["hidden"]["counts"], seen["final"]))
            check("9 the tab Files says the filters of the two tabs", len(seen["files"]) == 1 and seen["files"][0].startswith(words["filters_of_two_tabs"] + ": ") and hide[1] in seen["files"][0], seen["files"])
            check("9 the filters are saved with the selection", seen["saved"]["choices"]["filter_bar"]["state"]["callers"] == 2 and seen["saved"]["choices"]["filter_bar"]["state"]["panels"]["on"] == [hide[1]], seen["saved"].get("choices"))
            check("9 cleared they are gone, loaded they are back", set(seen["lines cleared"]) == {row["_key"] for row in in_view if passes("variants_pass", row)} and set(seen["lines loaded"]) == expected, (len(seen["lines cleared"]), seen["lines loaded"]))
            check("10 no column is out of view", all(max(v) <= 1 for w, v in seen["over"].items() if int(w) >= 1280) and len(seen["over"]) == 5, {k: v for k, v in seen["over"].items() if max(v) > 1})
            check("10 the cells of every row share one top and one bottom line, at every width", not any(seen["uneven"].values()) and len(seen["uneven"]) == 5, {k: v for k, v in seen["uneven"].items() if v})
            check("10 nothing is asked of any host", seen["outside"] == [], seen["outside"][:3])
            check("10 no error and no warning of the page", seen["errors"] == [], seen["errors"][:4])
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"test_report_browser_genes: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        drive(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main())
