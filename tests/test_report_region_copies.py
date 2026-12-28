#!/usr/bin/env python3
"""
test_report_region_copies.py

The copies of a region of the panel are said once (bin/report_builder/region_copies.py).

  1. cells_of on made-up regions: a gene on a chromosome lost as a whole, which reads "no
     change" against that chromosome, has the copies of the hypothesis with the reason; a
     gain, a part, both copies of one parent; a loss the hypothesis does not hold (none
     left, or not settled); no bin; no purity
  2. a stretch inside a region: the copies of the region times its level
  3. on the constructed example, for every region under every hypothesis: the heading, the
     button on the chromosome, the tab Genes, the highlighted genes and the drawing of the
     exons give one number of copies, that of the segment of the hypothesis; the line below
     gives the copies measured; the reading of the gene-level step carries no copies
  4. no tab, no part and no line of the final report shows a call of the gene-level step in
     capitals, or the name of a column
  5. in the final report every switch has a cell of its own beside the cells of the row
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import types
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
TOP = "constructed_case"
CALLS = ("NEUTRAL", "LOSS", "GAIN", "AMPLIFICATION", "HOMOZYGOUS_LOSS")
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])


HEADINGS = """async (regions) => { const out = {}, P = REPORT_PAGE.panels, q = '.cr-tab[data-tab="copy_number"] .cr-panel[data-panel="gene"]';
  for (const g of regions) { P.openGene(g, null, false); let m = null;
    for (let n = 0; n < 400; n++) { m = document.querySelector(q + ' [data-measured]'); if (m && m.dataset.measured === g) { break; } await new Promise(r => setTimeout(r, 10)); }
    const h = document.querySelector(q + ' h3'), node = document.querySelector(q);
    out[g] = { opened: !!m && m.dataset.measured === g, copies: h.dataset.copies, head: h.textContent, line: m ? m.textContent : '',
      exons: Array.from(new Set(Array.from(node.querySelectorAll('[data-exon-median]')).map(e => e.dataset.copies))) }; }
  return out; }"""
BUTTONS = """async (chroms) => { const out = [], P = REPORT_PAGE.panels, q = '.cr-tab[data-tab="copy_number"] .cr-panel[data-panel="chromosome"]';
  for (const c of chroms) { P.openChromosome(c, false);
    for (let n = 0; n < 300; n++) { const s = document.querySelector(q + ' svg.dr'); if (s && s.dataset.chrom === c) { break; } await new Promise(r => setTimeout(r, 10)); }
    document.querySelectorAll(q + ' .cr-genes button[data-region]').forEach(b => out.push([b.dataset.region, b.dataset.copies, b.textContent, b.title])); }
  return out; }"""
GENES = """() => Array.from(document.querySelectorAll('[data-panel="genes"] tr[data-entry]')).map(r => { const c = r.querySelector('.cr-copies'); return [r.dataset.entry, c.dataset.copies || null, c.textContent, c.title]; })"""
WORDS = """(where) => { const out = [], walk = document.createTreeWalker(where ? document.querySelector(where) : document.body, NodeFilter.SHOW_TEXT); let n;
  while (n = walk.nextNode()) { const e = n.parentElement; if (e && !['SCRIPT', 'STYLE', 'OPTION'].includes(e.tagName) && e.getClientRects().length) { out.push([n.textContent, (e.closest('[data-table]') || { dataset: {} }).dataset.table || '']); } }
  return out; }"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"errors": [], "of": {}, "words": {}}
    tab = '.cr-tab[data-tab="copy_number"] .cr-panel[data-panel="genome"] [data-act="hypothesis"]'
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto(Path(report).resolve().as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        for key in plan["hypotheses"]:
            page.click('.cr-tablink[data-tab="copy_number"]')
            page.wait_for_selector(tab)
            page.select_option(tab, key)
            page.wait_for_timeout(700)
            held = seen["of"][key] = {"headings": page.evaluate(HEADINGS, plan["regions"]), "buttons": page.evaluate(BUTTONS, plan["chroms"])}
            page.click('.cr-tablink[data-tab="genes"]')
            page.wait_for_timeout(700)
            held["genes"] = page.evaluate(GENES)
        for name, parts in page.evaluate("() => Array.from(document.querySelectorAll('.cr-tab')).map(t => [t.dataset.tab, Array.from(t.children).filter(c => c.classList.contains('cr-part')).map(c => c.dataset.part)])"):
            for part in parts or [None]:
                page.evaluate("([t, p]) => REPORT_PAGE.showTab(t, p)", [name, part])
                page.wait_for_timeout(700)
                seen["words"][f"{name}/{part}"] = page.evaluate(WORDS, None)
        for table in plan["include"]:
            page.evaluate("(t) => REPORT_PAGE.showTable(t)", table)
            page.wait_for_timeout(600)
            page.evaluate("""(t) => document.querySelectorAll('.rt[data-table="' + t + '"] tr[data-key] input[type=checkbox]:not(:checked)').forEach(b => b.click())""", table)
        page.click("#final-open")
        page.wait_for_timeout(1500)
        seen["words"]["final"] = page.evaluate(WORDS, "#final-body")
        seen["switches"] = page.evaluate("""() => Array.from(document.querySelectorAll('#final-body tr[data-table][data-key]')).map(r => [r.dataset.table,
          r.querySelectorAll(':scope > .fr-own > .fr-x').length, r.querySelectorAll('td:not(.fr-own) .fr-x').length, r.children.length, r.closest('table').querySelectorAll('thead tr > *').length])""")
        browser.close()
    Path(out_json).write_text(json.dumps(seen))


def unit(copies):
    words = {n: "" for n in copies.WORDS}
    words.update(here_change="{copies}, because {why}", here_expected=" ({n} expected)", here_as_expected="{copies}, as expected", here_one_parent="{copies}, both of one parent",
                 here_whole="chromosome {chrom} is {state}", here_part="of {change}", here_altered="ALTERED", here_lost="lost", here_gained="gained", here_lower="lower", here_higher="higher",
                 here_none_left="{copies}: none left, {total} by the hypothesis", here_open="open: {total} by the hypothesis, {state}", here_depth="{copies}, from its own depth", here_no_bin="NO BIN",
                 here_not_settled="not settled", here_not_measured="not measured", own_unchanged="no difference ({ratio})", own_loss="lower ({ratio})", own_gain="higher ({ratio})",
                 own_not_assessed="not assessed", copy_one="copy", copies="copies")
    states = {"NEUTRAL": "unchanged", "LOSS": "loss", "GAIN": "gain"}

    def state(purity=0.8, baseline=2, normal=2):
        auto = None if purity is None and baseline != 2 else baseline * (purity or 1) + 2 * (1 - (purity or 1))
        return types.SimpleNamespace(purity=purity, mean_autosomal=lambda: 2.0 if baseline == 2 else auto, expected_at=lambda c: baseline if normal == 2 else normal, normal_at=lambda c: normal)

    def answer(total, minor, changes=(), chrom="chr99", altered=False):
        piece = types.SimpleNamespace(total=total, minor=minor, changes=[types.SimpleNamespace(label=c) for c in changes], altered=altered, lo=0, hi=1000, length=lambda: 1000)
        return types.SimpleNamespace(chrom=chrom, start=100, end=300, pieces=[piece])

    def row(call, ratio, level, expected=2):
        return dict(call=call, ratio=ratio, level=level, expected=expected)

    def cells(*a, **k):
        return copies.cells_of(words, 0.35, states, *a, **k)
    # one copy in 0.8 of the cells: 1.2 copies in all, log2 -0.737
    lost = cells(row("NEUTRAL", "0.91", "-0.737"), state(), answer(1, 0, ["-99"]), {"-99": "whole"})
    check("1 a gene of a lost chromosome: one copy, and why", (lost["copies_here"], lost["copies_here_said"]) == ("1", "1 copy, because chromosome 99 is lost"), lost)
    check("1 its measured copies are those of the whole sample, and its level is not called copies", lost["copies_measured_here"] == "1.20" and lost["against_own_chromosome"] == "no difference (0.91)", lost)
    part = cells(row("NEUTRAL", "1.00", "-0.737"), state(), answer(1, 0, ["del(99q)"]), {"del(99q)": "q"})
    check("1 a part of the chromosome is named by its change", part["copies_here_said"] == "1 copy, because of del(99q)", part)
    check("1 more copies", cells(row("NEUTRAL", "1.00", "0.485"), state(), answer(3, 1, ["+99"]), {"+99": "whole"})["copies_here_said"] == "3 copies, because chromosome 99 is gained")
    check("1 both copies of one parent", cells(row("NEUTRAL", "1.00", "0"), state(), answer(2, 0, ["cnLOH"]), {})["copies_here_said"] == "2 copies, both of one parent, because of cnLOH")
    check("1 nothing changed", cells(row("NEUTRAL", "1.00", "0"), state(), answer(2, 1), {})["copies_here_said"] == "2 copies, as expected")
    none = cells(row("LOSS", "0.20", "-2.3"), state(), answer(2, 1), {})
    check("1 a loss the hypothesis does not hold: none left", none["copies_here"] == "0" and none["copies_here_said"] == "0 copies: none left, 2 copies by the hypothesis", none)
    open_ = cells(row("LOSS", "0.60", "-0.737"), state(), answer(2, 1), {})
    check("1 or not settled, never a guessed number", open_["copies_here"] == "not settled" and "lower" in open_["copies_here_said"], open_)
    check("1 the same depth without a call of the region stays with the hypothesis", cells(row("NEUTRAL", "0.95", "-0.737"), state(), answer(2, 1), {})["copies_here"] == "2")
    bare = cells(row("NEUTRAL", "1.00", "-0.02"), state(), None, {})
    check("1 without a bin of the fit: from its own depth, near a whole number", bare["copies_here"] == "2" and bare["copies_here_said"] == "2 copies, from its own depth", bare)
    check("1 and not settled between two", cells(row("NEUTRAL", "1.00", "-0.32"), state(), None, {})["copies_here_said"] == "NO BIN")
    blind = cells(row("NEUTRAL", "1.00", "0"), state(purity=None, baseline=3), answer(3, 1), {})
    check("1 without a purity nothing is measured", blind["copies_measured_here"] == "not measured" and blind["copies_here"] == "3", blind)
    check("1 the hypothesis of three copies says what it expects", cells(row("NEUTRAL", "1.00", "0"), state(baseline=3), answer(2, 1, ["-99"]), {"-99": "whole"})["copies_here_said"] == "2 copies, because chromosome 99 is lost (3 expected)")
    check("2 a stretch: the copies of the region times its level", copies.part_of("1", "1.00", "2", words) == "0.50" and copies.part_of("4", "3.00", "2", words) == "6.00"
          and copies.part_of("not settled", "1.00", "2", words) == "not settled")


def main():
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    if not python.is_file():
        print(f"FAIL  no environment with a browser at {env_dir}: see docs/REPORT_TESTS.md; test_report_region_copies: 0 passed, 1 failed")
        return 1
    sys.path[:0] = [str(BUILDER), str(REPO / "bin")]
    import column_store
    import final_report
    import region_copies
    unit(region_copies)
    with tempfile.TemporaryDirectory(prefix="report_region_copies_") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / TOP / "report"
        manifest = final_report.read_manifest(report)
        specs = {t["id"]: t for t in manifest["tables"]}

        def rows(table, chosen=None):
            spec = specs[table]
            c, after = column_store.read_columns(report / "data", table, spec["files"], spec["rows"]), spec.get("following")
            if chosen is not None and after and chosen != after["start"]:
                c.update(column_store.read_columns(report / "data", table, after["files"][chosen], spec["rows"], after["columns"], {n: chosen for n in after["columns"]}))
            return [dict(zip(c, r)) for r in zip(*c.values())]
        keys, start = list(specs["gene_regions"]["following"]["files"]), specs["gene_regions"]["following"]["start"]
        names = [r["region"] for r in rows("gene_regions")]
        plan = {"hypotheses": keys, "regions": names, "chroms": [f"chr{c}" for c in [*range(1, 23), "X", "Y"]],
                "include": ["gene_regions", "chromosome_depth", "gene_segments", "pharmacogenomics", "pgx_entries", "pgx_depth_facts"]}
        done = subprocess.run([str(python), __file__, "--drive", str(report), str(tmp / "seen.json")], capture_output=True, text=True, timeout=900,
                              env=dict(os.environ, REPORT_PLAN=json.dumps(plan), PLAYWRIGHT_BROWSERS_PATH=os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(env_dir / "browsers"))))
        check("the page was driven", done.returncode == 0, done.stderr[-800:])
        if done.returncode == 0:
            seen, columns = json.loads((tmp / "seen.json").read_text()), {c for t in manifest["tables"] for c in t["columns"] if "_" in c}
            kinds = set()
            for key in keys:
                of, held = {r["region"]: r for r in rows("gene_regions", key)}, seen["of"][key]
                drawn = {b[0]: b for b in held["buttons"]}
                listed = {g[0]: g for g in held["genes"]}
                for name, r in of.items():
                    say, want, h = f"3 hypothesis {key}, {name}", r["copies_here"], held["headings"][name]
                    number = want if want.isdigit() else "?"
                    if r["call"] == "NEUTRAL" and r["copy_number_total_copies"].isdigit():
                        check(f"{say}: the copies are those of the segment of the hypothesis", want == r["copy_number_total_copies"], r)
                    if want.isdigit() and int(want) < int(r["copies_here_expected"]) and r["call"] == "NEUTRAL":
                        kinds.add("lost, and no change against its own chromosome")
                    kinds.add("settled" if want.isdigit() else "not settled")
                    check(f"{say}: the heading", h["opened"] and h["copies"] == number and r["copies_here_said"] in h["head"], h)
                    check(f"{say}: the copies measured stand below it", r["copies_measured_here"] in h["line"] or not re.match(r"[\d.]+$", r["copies_measured_here"]), h["line"])
                    if name in drawn:
                        check(f"{say}: the button", drawn[name][1] == number and drawn[name][2].strip().endswith(number) and r["copies_here_said"] in drawn[name][3], drawn[name])
                    check(f"{say}: the drawing of the exons", not h["exons"] or number == "?" or number in h["exons"] or str(min(6, int(number))) in h["exons"] or "one parent" in h["exons"] or "xon" in h["head"], h)
                    for gene in name.split(","):
                        if gene in listed and listed[gene][3] == r["copies_here_said"]:
                            check(f"{say}: the tab Genes", listed[gene][1] == number and number in listed[gene][2], listed[gene])
                for d in rows("cn_drivers", key):
                    if d["hypothesis"] == key and d["copies"].isdigit():
                        check(f"3 hypothesis {key}, {d['gene']}: the highlighted gene", d["copies"] in {of[r]["copies_here"] for r in of if d["gene"] in r.split(",")}, d)
            check("3 the example holds a gene on a lost chromosome that reads no change against it, and one that is not settled",
                  kinds == {"settled", "not settled", "lost, and no change against its own chromosome"}, kinds)
            check("3 a gene of a chromosome lost as a whole says so under the starting hypothesis", any(re.search(r"because chromosome \S+ is lost", r["copies_here_said"]) for r in rows("gene_regions", start)))
            for where, texts in seen["words"].items():
                bad = [(w, t) for text, t in texts for w in re.findall(r"\b[A-Z][A-Z_]+\b", text) if w in CALLS]
                check(f"4 {where}: no call in capitals", not bad, bad[:4])
            inside = [(w, t) for text, t in seen["words"]["final"] for w in re.findall(r"\b[a-z]\w*_\w+\b", text) if w in columns]
            check("4 the final report names no column by its internal name", not inside, inside[:6])
            check("4 (rows of every one of these tables stand in it)", {t for t, *_ in seen["switches"]} >= set(plan["include"]) - {"cn_changes"}, {t for t, *_ in seen["switches"]})
            check("5 a switch in a cell of its own, none beside the words of a cell", seen["switches"] and all(own == 1 and beside == 0 and cells == heads for _t, own, beside, cells, heads in seen["switches"]),
                  [s for s in seen["switches"] if s[1:3] != [1, 0] or s[3] != s[4]][:4])
            check("no error of the page", not seen["errors"], seen["errors"][:3])
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"test_report_region_copies: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        drive(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main())
