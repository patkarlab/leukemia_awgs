#!/usr/bin/env python3
"""
test_report_browser_genes.py

The tab Genes of the report of a case, seen in a browser. The report is the
constructed example (tests/constructed_case/constructed_case.zip), which no patient
ever was. What is expected is counted here from the tables of the report.

  1. the groups        a button each, in the order of the asset table, with its genes
                       and its findings; a gene stands in each of its groups
  2. the genes         those of the group, those with a finding first; the search; "with
                       a finding"
  3. the findings      every row of the starting view of the other tabs stands under
                       All; what no gene can carry is counted in words; the buttons of
                       the kinds
  4. a gene            its variations; without one it says so, with its depth, its share
                       at 15x and its copies; one that was not assessed says that
  5. outside a group   the number of findings that lie outside it, and all of them shown
  6. what is known     in the group with markers, therapy, direction and lesion under
                       "Known for this gene"; in no other group
  7. one state         a tick and an exclusion here show in the table of the other tab
                       and the other way round
  8. a hypothesis      the highlighted genes are those of the chosen one
  9. the tab Variants  the group is one more filter there
 10. every group and every gene opens without an error, nothing is asked of any host,
     no column is out of view at 1280 and 1440 points, and the cells of a row meet in
     one line at four widths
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


VIEW = """() => {
  const t = document.querySelector('.cr-panel[data-panel="genes"]'), text = e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null;
  return { groups: Array.from(t.querySelectorAll('[data-group]')).map(b => [b.dataset.group, b.querySelector('span').textContent, b.getAttribute('aria-pressed')]),
    genes: Array.from(t.querySelectorAll('[data-entry]')).map(r => [r.dataset.entry, r.children[r.children.length - 1].textContent, r.children[r.children.length - 2].textContent, Array.from(r.querySelectorAll('.cr-dots i.on')).map(i => i.title)]),
    rows: Array.from(t.querySelectorAll('[data-finding-of]')).map(r => [r.dataset.findingOf, r.dataset.findingKey, r.classList.contains('cr-outside'), text(r)]),
    heads: Array.from(t.querySelectorAll('.cr-variations thead th')).map(h => h.textContent), title: text(t.querySelector('[data-variations] h3')),
    kinds: Array.from(t.querySelectorAll('.cr-kinds button')).map(b => b.textContent), nothing: (n => n ? [n.dataset.state, text(n)] : null)(t.querySelector('.cr-nothing')),
    outside: (n => n ? [Number(n.dataset.outside), text(n)] : null)(t.querySelector('[data-outside]')), left: Array.from(t.querySelectorAll('[data-left-out]')).map(n => [n.dataset.leftOut, text(n)]),
    known: Array.from(t.querySelectorAll('[data-known]')).map(n => [n.dataset.known, text(n)]), beyond: (n => n ? Number(n.dataset.beyond) : null)(t.querySelector('[data-beyond]')),
    uneven: Array.from(t.querySelectorAll('.cr-variations tr, .cr-genetable tr')).filter(r => { const c = Array.from(r.children).map(e => e.getBoundingClientRect()).filter(b => b.width); return c.some(b => Math.abs(b.top - c[0].top) > 0.6 || Math.abs(b.bottom - c[0].bottom) > 0.6); }).length,
    over: Array.from(t.querySelectorAll('.cr-box')).map(b => b.scrollWidth - b.clientWidth).concat([document.documentElement.scrollWidth - window.innerWidth]) };
}"""
STATE = """([t, k]) => { const f = e => e ? [!!(e.querySelector('input[type=checkbox]') || {}).checked, (e.querySelector('[data-act="exclude"]') || {getAttribute: () => null}).getAttribute('aria-pressed')] : null;
  return [f(Array.from(document.querySelectorAll('.rt[data-table="' + t + '"] [data-key]')).find(e => e.dataset.key === k)),
          f(Array.from(document.querySelectorAll('[data-panel="genes"] [data-state-of="' + t + '"]')).find(e => e.dataset.stateKey === k))]; }"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"errors": [], "outside": [], "groups": {}, "genes": {}, "states": {}, "over": {}, "uneven": {}}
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

        def group(name):
            page.click(f'[data-panel="genes"] [data-group="{name}"]')
            page.wait_for_timeout(120)
        tab("genes")
        for name in plan["groups"]:
            group(name)
            seen["groups"][name] = [page.evaluate(VIEW)]
            for width in (1280, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                page.wait_for_timeout(60)
                seen["over"][f"{name} {width}"] = page.evaluate(VIEW)["over"]
            for width in (1100, 1280, 1440, 1920):
                page.set_viewport_size({"width": width, "height": 900})
                page.wait_for_timeout(60)
                seen["uneven"][f"{name} {width}"] = page.evaluate(VIEW)["uneven"]
            page.set_viewport_size({"width": 1440, "height": 900})
            if seen["groups"][name][0]["outside"]:
                page.click('[data-panel="genes"] [data-act="outside"]')
                page.wait_for_timeout(120)
                seen["groups"][name].append(page.evaluate(VIEW))
        group("All")
        page.click('[data-panel="genes"] [data-act="genes-found"]')
        page.wait_for_timeout(120)
        seen["found"] = page.evaluate(VIEW)["genes"]
        page.click('[data-panel="genes"] [data-act="genes-all"]')
        page.fill('[data-panel="genes"] .cr-search', plan["search"])
        page.wait_for_timeout(120)
        seen["search"] = page.evaluate(VIEW)["genes"]
        page.fill('[data-panel="genes"] .cr-search', "")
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
        group(plan["marked"][0])
        page.click(f'[data-panel="genes"] [data-entry="{plan["marked"][1]}"]')
        page.wait_for_timeout(120)
        seen["marked"] = page.evaluate(VIEW)
        group("All")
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
        group("All")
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
        tab("variants")
        filt = '.rt[data-table="variants_pass"] '
        page.evaluate("""(g) => { const b = Array.from(document.querySelectorAll('.rt[data-table="variants_pass"] input[type=checkbox][data-value]')), all = b.map(x => x.dataset.value);
          const first = all.indexOf(g); let i = first; const box = b[first].closest('label').parentNode; Array.from(box.querySelectorAll('input')).forEach(x => { if (x.dataset.value !== g) { x.click(); } }); }""", plan["filter"])
        page.wait_for_timeout(400)
        seen["filtered"] = page.eval_on_selector_all(filt + "[data-key]", "els => Array.from(new Set(els.map(e => e.dataset.key)))")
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

        def findings(hypothesis):
            """{(table, key): the entries of the panel the row names}"""
            out = {}
            for table, columns in named.items():
                for row in view(table, hypothesis):
                    if row.get("region") == "not applicable":
                        continue
                    out[(table, row["_key"])] = {n for c in columns for n in re.split(r"[,;/|]\s*|::", row[c]) if n in entries}
            return out
        want = findings(start)
        groups = [g["name"] for g in held["groups"]]
        in_group = {name: {g for g, e in entries.items() if i in e["groups"]} for i, name in enumerate(groups)}
        in_group["All"] = set(entries)
        of = {g: {k for k, v in want.items() if g in v} for g in entries}
        ids = {n: i for i, n in enumerate(cells("not_assessed")["name"])}
        none = sorted(g for g in entries if not of[g])
        not_read = [g for g in none if g in ids]
        read = [g for g in none if g not in ids]
        markers = held["markers"]
        other = next(k for k in cells("cn_hypotheses")["hypothesis"] if k != start and {r["gene"] for r in view("cn_drivers", k)} != {r["gene"] for r in view("cn_drivers", start)}
                     or k != start and [r["copies"] for r in view("cn_drivers", k)] != [r["copies"] for r in view("cn_drivers", start)])
        part = {i[1]: [t["id"], p["id"]] for t in manifest["tabs"] for p in t["parts"] for i in p["items"]}
        pick = {t: next(k for (table, k), v in want.items() if table == t and v) for t in named}
        beyond = cells("variants_pass")
        hidden = next("|".join(beyond[k][r] for k in specs["variants_pass"]["key"]) for r in range(specs["variants_pass"]["rows"]) if beyond["on_panel"][r] == "no")
        first_groups = [groups[i] for i in entries[beyond["Gene"][0]]["groups"]]
        plan = {"groups": ["All"] + groups, "genes": sorted(entries), "search": "gene1", "kinds": manifest["gene_findings"]["kinds"], "marked": [markers[0]["group"], markers[0]["gene"]],
                "states": [[t, pick[t], part[t]] for t in ("variants_pass", "germline_candidates", "rearrangement_events", "cn_changes", "cn_drivers", "duplication_rows")], "other": other,
                "beyond": ["variants_pass", hidden], "opens": next(g for g in sorted(entries) if of[g] and entries[g]["regions"]), "filter": first_groups[0]}
        out = tmp / "seen.json"
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report), str(out)], capture_output=True, text=True, timeout=600,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"), REPORT_PLAN=json.dumps(plan)))
        check("the browser ran through every step", done.returncode == 0 and out.is_file(), (done.stdout + done.stderr)[-900:])
        if out.is_file():
            seen = json.loads(out.read_text())

            def count(n, one, many):
                return f"{n} {one if n == 1 else many}"
            for name in plan["groups"]:
                g = seen["groups"][name][0]
                mine = {k for k, v in want.items() if name == "All" or v & in_group[name]}
                check(f"1 {name}: its genes and its findings on the button", [name, f"{count(len(in_group[name]), 'gene', 'genes')}, {count(len(mine), 'finding', 'findings')}", "true"] in g["groups"]
                      and [x[0] for x in g["groups"]] == ["All"] + groups, (g["groups"], len(in_group[name]), len(mine)))
                check(f"2 {name}: its genes, those with a finding first", {x[0] for x in g["genes"]} == in_group[name] and [bool(of[x[0]]) for x in g["genes"]] == sorted((bool(of[x[0]]) for x in g["genes"]), reverse=True), g["genes"][:3])
                check(f"3 {name}: its findings, each once", sorted((r[0], r[1]) for r in g["rows"]) == sorted(mine) and not any(r[2] for r in g["rows"]), len(g["rows"]))
                rest = len(want) - len(mine)
                if name == "All" or not rest:
                    check(f"5 {name}: nothing lies outside", g["outside"] is None and rest == 0, g["outside"])
                else:
                    both = seen["groups"][name][1]
                    check(f"5 {name}: the number of findings outside it is stated, and they can be shown", g["outside"][0] == rest and str(rest) in g["outside"][1] and len(both["rows"]) == len(want)
                          and sum(r[2] for r in both["rows"]) == rest, (g["outside"], rest))
                known = [m for m in markers if m["group"] == name]
                check(f"6 {name}: what is known of a gene stands there where the group has markers, and nowhere else", (words["known_for_gene"] in g["heads"]) == bool(known) and bool(g["known"]) == bool(known), (g["heads"], g["known"]))
            check("1 a gene of several groups has a dot for each", all([d.split(":")[0] for d in x[3]] == [groups[i] for i in sorted(entries[x[0]]["groups"]) if held["groups"][i]["dots"]] for x in seen["groups"]["All"][0]["genes"]))
            check("2 with a finding", {x[0] for x in seen["found"]} == {g for g in entries if of[g]}, seen["found"])
            check("2 the search", {x[0] for x in seen["search"]} == {g for g in entries if "gene1" in g.lower()} and seen["search"], seen["search"])
            check("3 (a finding that belongs to no entry of the panel is there too)", any(not v for v in want.values()) and any(words["no_entry"] in r[3] for r in seen["groups"]["All"][0]["rows"]))
            whole = sum(r["region"] == "not applicable" for r in view("cn_changes", start))
            check("3 what no gene can carry is counted in words", seen["groups"]["All"][0]["left"][0][0] == "cn_changes" and seen["groups"]["All"][0]["left"][0][1].split(",")[0].endswith(f": {whole}"), seen["groups"]["All"][0]["left"])
            check("3 every kind has its button, and together they are all", len(seen["kinds"]) == len(plan["kinds"]) and sum(len(k) for k in seen["kinds"]) == len(want) and all(seen["kinds"]), [len(k) for k in seen["kinds"]])
            depth = cells("qc_region_depth")
            for gene in sorted(entries):
                g = seen["genes"][gene]
                if of[gene]:
                    check(f"4 {gene}: its variations", {(r[0], r[1]) for r in g["rows"]} == of[gene] and g["title"].endswith(gene.replace("_", " ")), g["rows"][:2])
            check("4 (a gene without a variation, and one that was not assessed)", read and not_read)
            for gene in read:
                g, r = seen["genes"][gene], depth["region"].index(entries[gene]["regions"][0])
                check(f"4 {gene}: without a variation it says so, with its depth, its share at 15x and its copies", g["nothing"][0] == "no variation" and g["nothing"][1].startswith(words["no_variation"])
                      and f"{depth['mean_depth'][r]}x" in g["nothing"][1] and f"{depth['pct_at_15'][r]}%" in g["nothing"][1] and re.search(r"with (\d+ cop|2 of one)", g["nothing"][1]), g["nothing"])
            for gene in not_read:
                g = seen["genes"][gene]
                check(f"4 {gene}: not assessed says that, why, and never that there is no variation", g["nothing"][0] == "not assessed" and cells("not_assessed")["reason"][ids[gene]] in g["nothing"][1]
                      and words["no_variation"] not in g["nothing"][1] and next(x for x in g["genes"] if x[0] == gene)[1] == words["not_assessed"], g["nothing"])
            mine = [m for m in markers if m["group"] == plan["marked"][0] and m["gene"] == plan["marked"][1]]
            check("6 therapy, direction and lesion as the asset table has them", {t.removeprefix(g + ": ") for g, t in seen["marked"]["known"]} == {f"{m['therapy']}, {m['direction']} {m['lesion']}" for m in mine}, (seen["marked"]["known"], mine))
            for table, got in seen["states"].items():
                steps = [[False, "false"], [True, "false"], [False, "true"], [False, "false"], [True, "false"], [True, "false"]]
                check(f"7 {table}: a tick and an exclusion are one state on both tabs, set in either", got == [[w, w] for w in steps], got)
            check("3 a row included beyond the starting view is counted in words", seen["beyond"] == 1, seen["beyond"])
            drawn = {r["gene"]: r for r in view("cn_drivers", other)}
            check("8 the highlighted genes are those of the chosen hypothesis", {(r[0], r[1]) for r in seen["other"]["rows"]} == set(findings(other))
                  and all(next(x for x in seen["other"]["genes"] if x[0] == g)[2].endswith(r["copies"] if re.fullmatch(r"[\d.]+", r["copies"]) else "?") for g, r in drawn.items()), [x[:3] for x in seen["other"]["genes"]])
            check("4 its exons open on the tab of copy number", seen["opened"] == ["copy_number", plan["opens"]], seen["opened"])
            expected = {r["_key"] for r in view("variants_pass", start) if r["Gene"] in in_group[plan["filter"]]}
            check("9 the group is one more filter of the tab Variants", set(seen["filtered"]) == expected and expected and len(expected) < len(view("variants_pass", start)), (seen["filtered"], sorted(expected)))
            check("10 no column is out of view at 1280 and at 1440 points", all(max(v) <= 1 for v in seen["over"].values()) and len(seen["over"]) == 2 * len(plan["groups"]), {k: v for k, v in seen["over"].items() if max(v) > 1})
            check("10 the cells of every row share one top and one bottom line, at every width", not any(seen["uneven"].values()) and len(seen["uneven"]) == 4 * len(plan["groups"]), {k: v for k, v in seen["uneven"].items() if v})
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
