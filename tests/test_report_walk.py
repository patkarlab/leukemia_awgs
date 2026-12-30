#!/usr/bin/env python3
"""
test_report_walk.py

A walk through the whole report of the constructed example (tests/constructed_case/
constructed_case.zip: a made up report that no patient ever was) in a browser
without a screen, and the states it must hold, those of the drawing the
laboratory gave (docs/layout_drawing/v2 on the design branch).

  1. the walk      every tab and part; every hypothesis; every chromosome and
                   every region on it; every virtual panel of the tab
                   Genes, every group of drugs and every gene in them; every event of the
                   starting view; the final report. Each opens
  2. no error      of the page, and nothing is asked of any host
  3. the copies    0 to 6, both copies of one parent and "not settled" are drawn as
                   dots of the depth or of the alleles; a chromosome lost as a whole
                   and one gained as a whole, a part lost on one and on both copies; an
                   arm that was not assessed; the single X of a man
  4. the genes     a loss and a gain that are highlighted; a gene in every virtual
                   panel and in every use; a finding of every kind, a gene without one, one
                   that was not assessed; findings the filters hide; a known therapy; services
                   that disagree, one without a record, one not asked, one that failed
  5. the events    a translocation, an inversion, a deletion, a duplication, a tandem
                   duplication; a defining one and one without a statement
  6. the drugs     a finding, no variant, not assessed; every class; a common allele
  7. the head      a failed check, a target that was not assessed, a region
                   below the threshold

Usage
-----
  python3 tests/test_report_walk.py
"""

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
PASSES, FAILURES = 0, []
GENOME = '.cr-tab[data-tab="copy_number"] .cr-panel[data-panel="genome"]'
DOTS = """(q) => Array.from(document.querySelectorAll(q + ' svg.dr [data-copies]')).filter(n => Number(n.dataset.n) > 0).map(n => [n.dataset.marks, n.dataset.copies])"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    seen = {"errors": [], "outside": [], "missed": [], "n": {}, "dots": [], "of": {}, "arms": [], "genes": {}, "hidden": 0, "known": 0}
    count = seen["n"]
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.set_default_timeout(15000)
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto(Path(report).resolve().as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")

        def opened(what, script, arg):
            """Whether what was asked for is what the page now shows."""
            count[what] = count.get(what, 0) + 1
            try:
                page.wait_for_function(script, arg=arg, timeout=8000)
            except Exception:
                seen["missed"].append([what, arg])

        def first(tab):
            page.evaluate("""(t) => window.REPORT_PAGE.showTab(t, document.querySelector('.cr-tab[data-tab="' + t + '"] > .cr-part').dataset.part)""", tab)

        # ---- every tab and part
        parts = page.evaluate("""() => Array.from(document.querySelectorAll('.cr-tab')).map(t =>
            [t.dataset.tab, Array.from(t.querySelectorAll(':scope > .cr-part')).map(p => p.dataset.part)])""")
        for tab, inside in parts:
            for part in inside:
                page.evaluate("([t, p]) => window.REPORT_PAGE.showTab(t, p)", [tab, part])
                opened("parts", """([t, p]) => { const n = document.querySelector('.cr-tab[data-tab="' + t + '"] > .cr-part[data-part="' + p + '"]');
                    return n && n.offsetParent !== null && n.innerText.trim().length > 0; }""", [tab, part])
                page.wait_for_timeout(250)

        # ---- every hypothesis, and under the first every chromosome and region
        first("copy_number")
        page.wait_for_selector(GENOME + ' [data-act="hypothesis"]')
        options = page.eval_on_selector_all(GENOME + ' [data-act="hypothesis"] option', "l => l.map(o => o.value)")
        for key in options[1:] + options[:1]:
            page.evaluate("(k) => window.REPORT_PAGE.choose('cn_hypotheses', k)", key)
            opened("hypotheses", "(k) => { const v = document.querySelector('" + GENOME + " svg.dr'); return v && v.dataset.chosen === k; }", key)
            page.wait_for_timeout(200)
            seen["dots"] += page.evaluate(DOTS, GENOME)
        names = page.eval_on_selector_all(GENOME + ' [data-go^="chrom:"]', "l => Array.from(new Set(l.map(n => n.dataset.go.slice(6))))")
        for name in names:
            page.evaluate("(c) => window.REPORT_PAGE.panels.openChromosome(c, false)", name)
            opened("chromosomes", """(c) => { const h = document.querySelector('.cr-panel[data-panel="chromosome"] h3'); return h && h.dataset.chrom === c; }""", name)
            page.wait_for_timeout(80)
            seen["arms"].append([name, page.inner_text('.cr-panel[data-panel="chromosome"]')[:4000]])
            here = page.evaluate(DOTS, '.cr-panel[data-panel="chromosome"]')
            seen["dots"] += here
            seen["of"][name] = sorted({c for m, c in here if m == "depth"})
            for region in page.eval_on_selector_all('.cr-panel[data-panel="chromosome"] .cr-genes [data-region]', "l => l.map(n => n.dataset.region)"):
                page.evaluate("(r) => window.REPORT_PAGE.panels.openGene(r, null, false)", region)
                opened("regions", """(r) => { const s = window.REPORT_PAGE.panels.state(), n = document.querySelector('.cr-panel[data-panel="gene"]');
                    return s.gene && s.gene.region === r && n && n.querySelector('svg.dr') && !n.innerHTML.includes('NaN'); }""", region)

        # ---- every event of the starting view
        page.evaluate("() => window.REPORT_PAGE.showTable('rearrangement_events')")
        page.wait_for_timeout(500)
        for key in page.evaluate("() => Array.from(window.REPORT_PAGE.frames.rearrangement_events.rows).map(r => window.REPORT_PAGE.tables.rearrangement_events.key(r))"):
            page.evaluate("(k) => window.REPORT_PAGE.panels.openEvent('rearrangement_events', k)", key)
            opened("events", """(k) => { const n = document.querySelector('.cr-panel[data-panel="event"]'); return n && n.dataset.row === k && n.querySelector('svg.dr') && !n.innerHTML.includes('NaN'); }""", key)

        # ---- every virtual panel and every gene, every group of drugs and every entry
        genes = '[data-panel="genes"]'
        first("genes")
        page.wait_for_selector(genes + " [data-act='genes-all']")
        page.click(genes + " [data-act='genes-all']")
        chips = '.cr-tab[data-tab="genes"] [data-filter="panels"] .cr-chip'
        before = None
        for group in page.eval_on_selector_all(chips, "l => l.map(n => n.dataset.value)"):
            if before:
                page.click(f"{chips}[data-value={json.dumps(before)}]")
            page.click(f"{chips}[data-value={json.dumps(group)}]")
            before = group
            opened("panels", "([q, g]) => { const b = Array.from(document.querySelectorAll(q)).filter(n => n.getAttribute('aria-pressed') === 'true'); return b.length === 1 && b[0].dataset.value === g; }", [chips, group])
            rows = page.locator(genes + " .cr-genetable tbody tr[data-entry]")
            seen["genes"][group] = rows.count()
            seen["hidden"] += int(page.get_attribute('.cr-tab[data-tab="genes"] [data-count="hidden"]', "data-n") or 0)
            for i in range(rows.count()):
                page.evaluate("([q, i]) => document.querySelectorAll(q + ' .cr-genetable tbody tr[data-entry]')[i].click()", [genes, i])
                opened("genes", "([q, i]) => { const r = document.querySelectorAll(q + ' .cr-genetable tbody tr[data-entry]')[i]; return r && r.getAttribute('aria-selected') === 'true' && document.querySelector(q + ' [data-variations]'); }", [genes, i])
                seen["known"] += page.locator(genes + " [data-known]").count()
        drugs = '.cr-tab[data-tab="pharmacogenomics"]'
        first("pharmacogenomics")
        page.wait_for_selector(drugs + " .cr-purposes button")
        for i in range(page.locator(drugs + " .cr-purposes button").count()):
            page.click(f"{drugs} .cr-purposes button >> nth={i}")
            opened("drug groups", "([q, i]) => document.querySelectorAll(q + ' .cr-purposes button')[i].getAttribute('aria-pressed') === 'true'", [drugs, i])
            for n in range(page.locator(drugs + " .cr-genetable tbody tr").count()):
                page.evaluate("([q, i]) => document.querySelectorAll(q + ' .cr-genetable tbody tr')[i].click()", [drugs, n])
                opened("entries", "([q, i]) => document.querySelectorAll(q + ' .cr-genetable tbody tr')[i].getAttribute('aria-selected') === 'true'", [drugs, n])
                page.evaluate("([q, i]) => document.querySelectorAll(q + ' .cr-genetable tbody tr')[i].click()", [drugs, n])

        page.click("#final-open")
        opened("final report", "() => !!document.querySelector('#final-body[data-drawings] article.fr')", None)
        seen["always"] = page.eval_on_selector_all("article.fr [data-always]", "l => l.map(n => n.dataset.always)")
        browser.close()
    Path(out_json).write_text(json.dumps(seen))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2])
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin")]
    import column_store
    import final_report
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    check("the test environment is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)", python.is_file())
    if not python.is_file():
        return finish()
    with tempfile.TemporaryDirectory(prefix="report_walk_") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / "constructed_case" / "report"
        manifest = final_report.read_manifest(report)
        specs = {t["id"]: t for t in manifest["tables"]}

        def rows(table, *names):
            spec = specs[table]
            cells = column_store.read_columns(report / "data", table, spec["files"], spec["rows"], list(names))
            return list(zip(*(cells[n] for n in names)))

        done = subprocess.run([str(python), __file__, "--drive", str(report), str(tmp / "seen.json")], capture_output=True, text=True,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
        check("the browser went through the report", done.returncode == 0, done.stderr[-600:])
        if done.returncode:
            return finish()
        seen = json.loads((tmp / "seen.json").read_text())
        changes = rows("cn_changes", "hypothesis", "change", "state", "size", "copies", "region")
        drivers = rows("cn_drivers", "hypothesis", "state")
        events = rows("rearrangement_events", "sv_type", "tier")
        doubled = {k for k, in rows("duplication_rows", "kind")}
        entries = rows("pgx_entries", "state", "reporting_class", "detail")
        lost = {n for n, in rows("not_assessed", "name")}
        told = rows("variants_pass", "service_tablets")

    # ---- 1, 2 ----------------------------------------------------------------------
    wanted = {"parts": 15, "hypotheses": 3, "chromosomes": 23, "regions": 15, "events": 6, "panels": 10, "genes": 20, "drug groups": 7, "entries": 14, "final report": 1}
    check("1 everything there is was opened", all(seen["n"].get(k, 0) >= n for k, n in wanted.items()), seen["n"])
    check("1 each showed what was asked for", not seen["missed"], seen["missed"][:5])
    check("2 no error and no warning of the page", not seen["errors"], seen["errors"][:3])
    check("2 nothing is asked of any host", not seen["outside"], seen["outside"][:3])

    # ---- 3 -------------------------------------------------------------------------
    drawn = {c for _m, c in seen["dots"]}
    check("3 every number of copies, both copies of one parent and an unsettled place are drawn",
          {"0", "1", "2", "3", "4", "5", "6", "one parent", "not settled"} <= drawn, sorted(drawn))
    first = [c for c in changes if c[0] == "1" and c[5] == "not applicable"]
    whole = {(c[2]) for c in first if "(" not in c[1]}
    check("3 a chromosome lost and one gained as a whole", {"loss", "gain"} <= whole, first)
    check("3 a part lost on one copy and one on both, more copies, and both copies of one parent",
          {"0", "1"} <= {c[4] for c in first if c[2] == "loss" and "(" in c[1]} and {"5", "6"} <= {c[4] for c in first} and "one parent" in {c[2] for c in first}, first)
    check("3 an arm that was not assessed", any("not assessed" in text for _n, text in seen["arms"]))
    single = {n: c for n, c in seen["of"].items() if n.endswith("X")}
    check("3 the single X of a man is drawn as one copy", single and all(c == ["1"] for c in single.values()), single)

    # ---- 4 -------------------------------------------------------------------------
    check("4 a highlighted loss and a highlighted gain", {"loss", "gain"} <= {s for h, s in drivers if h == "1"}, drivers[:4])
    groups = [g["name"] for g in manifest["gene_groups"]["groups"]]
    check("4 a gene in every virtual panel", all(seen["genes"].get(g) for g in groups), seen["genes"])
    uses = manifest["gene_groups"]["uses"]
    check("4 a gene for every use", {i for g in manifest["gene_groups"]["genes"] for i in g["uses"]} == set(range(len(uses))), uses)
    levels = [[(t[0], t[2]) for t in json.loads(cell)] for cell, in told]
    counted = {t["id"] for t in manifest["tablets"]["tablets"] if t["kind"] == "counts"}
    check("4 services that disagree over one variant", any({"strong", "benign"} <= {v for t, v in row if t in counted} or {"strong", "uncertain"} <= {v for t, v in row if t in counted} for row in levels))
    check("4 a service without a record, one that was not asked and one that failed", {"none", "not asked", "failed"} <= {v for row in levels for _t, v in row}, {v for row in levels for _t, v in row})
    found = manifest["gene_findings"]
    check("4 a finding of every kind", {r["kind"] for r in found["rows"]} == set(range(len(found["kinds"]))), found["kinds"])
    named = {g for r in found["rows"] for g in r["genes"]}
    genes = {g["gene"] for g in manifest["gene_groups"]["genes"]}
    check("4 a gene without a finding, and one that was not assessed", genes - named and genes & lost, (len(genes - named), sorted(lost)[:4]))
    check("4 what the filters hide is counted, and a therapy is known", seen["hidden"] > 0 and seen["known"] > 0, (seen["hidden"], seen["known"]))

    # ---- 5, 6, 7 ---------------------------------------------------------------------
    check("5 events of every type", {"TRA", "INV", "DEL", "DUP"} <= {t for t, _s in events} and len(doubled) == 2, doubled)
    check("5 a defining event, and one without a statement", {"defining", "not stated"} <= {s for _t, s in events})
    check("6 an entry in every state", {s for s, _c, _d in entries} == {"finding", "other genotype", "common allele", "no variant", "not assessed"})
    check("6 an entry of every class", {c for _s, c, _d in entries} == {"prescriptive", "informational", "research tier"})
    check("6 the common allele counts no finding, and says so", any(s == "common allele" and "no finding is counted" in d for s, _c, d in entries))
    check("7 what is always printed: failed checks, targets not assessed, regions below the threshold", len(seen["always"]) == 3, seen["always"])
    return finish()


def finish():
    print(f"test_report_walk: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
