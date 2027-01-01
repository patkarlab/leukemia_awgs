#!/usr/bin/env python3
"""
test_report_browser_copies.py

The copies, the size of the bins and the highlighted genes of the report of a case,
seen in a browser. The report is the constructed example
(tests/constructed_case/constructed_case.zip), which no patient ever was. What is
expected is worked out here from the tables of the report, not asked of the page.

  1. the genome           one dot for each used bin of 1 Mb, in the colour of the copies
                          the chosen hypothesis gives its place; every number of copies
                          from none to six is there; the colours are those of the table
  2. a chromosome         opens with the bins of 100 kb; the switch goes to 1 Mb and
                          back; as many dots as bins, in the same colours; the number of
                          dots is written; a loss inside an arm is named in its row
  3. the X of a man       in the colour of one copy, on the line of one copy, said to be
                          expected, and never among the highlighted genes
  4. highlighted genes    tumour suppressors with fewer copies than expected, oncogenes
                          with more; a button each, which opens the gene; marked on the
                          chromosome and under it. A change inside a gene is among them
                          only with a junction at both edges; the others are counted on the
                          last button, which shows them
  5. another hypothesis   near three copies: dots, buttons and marks are of it; what is
                          expected is then three
  6. nothing is asked of any host, no error of the page
"""

import collections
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
HEX = {"0": "#1d4ed8", "1": "#16a34a", "2": "#334155", "3": "#d97706", "4": "#dc2626", "5": "#991b1b", "6": "#7f1d1d",
       "one parent": "#7c3aed", "not settled": "#94a3b8"}      # as the laboratory gave them, 27 Dec 2026
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])


SEEN = """(q) => {
  const s = document.querySelector(q + ' svg.dr'), node = document.querySelector(q);
  if (!s) { return null; }
  const marks = {};
  s.querySelectorAll('[data-marks]').forEach(p => { (marks[p.dataset.marks] = marks[p.dataset.marks] || {})[p.dataset.copies] =
    [Number(p.dataset.n), (p.dataset.copies === 'not settled' ? p.getAttribute('stroke') : p.getAttribute('stroke')), p.getBoundingClientRect().top + p.getBoundingClientRect().height / 2]; });
  const levels = {};
  s.querySelectorAll('[data-level-line]').forEach(l => { levels[l.dataset.levelLine] = l.getBoundingClientRect().top; });
  const chips = Array.from(node.querySelectorAll('.cr-drivers')).map(r => [r.dataset.drivers, r.querySelector('.cr-driver-kind').textContent,
    Array.from(r.querySelectorAll('[data-driver]')).map(b => [b.dataset.driver, b.dataset.copies, b.textContent, b.dataset.quiet || 'no']),
    (r.querySelector('[data-act="all-drivers"]') || {}).textContent || null]);
  return { marks: marks, levels: levels, chips: chips, chosen: s.dataset.chosen,
           dots: (node.querySelector('[data-dots]') || {dataset: {}}).dataset.dots || null, words: (node.querySelector('[data-dots]') || {}).textContent || null,
           bins: Array.from(node.querySelectorAll('.cr-bins button')).map(b => [b.textContent, b.getAttribute('aria-pressed')]),
           marked: Array.from(s.querySelectorAll('[data-region][data-driver]')).map(e => [e.dataset.region, e.dataset.driver]),
           genes: Array.from(node.querySelectorAll('.cr-genes [data-driver]')).map(e => [e.dataset.region, e.dataset.driver]),
           arms: Array.from(node.querySelectorAll('tr[data-arm]')).map(r => [r.dataset.arm, r.children[2].textContent, r.children[2].dataset.copies]) };
}"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"errors": [], "outside": [], "of": {}, "opened": {}}
    genome, chromosome, gene = (f'.cr-tab[data-tab="copy_number"] .cr-panel[data-panel="{p}"]' for p in ("genome", "chromosome", "gene"))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.on("request", lambda r: None if r.url.startswith(("file:", "data:", "blob:")) else seen["outside"].append(r.url))
        page = ctx.new_page()
        page.on("console", lambda m: seen["errors"].append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: seen["errors"].append(str(e)))
        page.goto(Path(report).resolve().as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        page.click('.cr-tablink[data-tab="copy_number"]')
        page.wait_for_timeout(700)
        for key in plan["hypotheses"]:
            page.select_option(genome + ' [data-act="hypothesis"]', key)
            page.wait_for_timeout(600)
            lines = genome + ' [data-act="all-drivers"][aria-expanded="%s"]'
            while page.locator(lines % "true").count():
                page.locator(lines % "true").first.click()
                page.wait_for_timeout(200)
            closed = page.evaluate(SEEN, genome)["chips"]
            while page.locator(lines % "false").count():
                page.locator(lines % "false").first.click()
                page.wait_for_timeout(200)
            held = seen["of"][key] = {"genome": page.evaluate(SEEN, genome), "closed": closed, "chrom": {}}
            for name in plan["chroms"]:
                page.evaluate("(c) => REPORT_PAGE.panels.openChromosome(c, false)", name)
                page.wait_for_timeout(450)
                got = [page.evaluate(SEEN, chromosome)]
                for act in ("bins-large", "bins-small"):
                    page.click(f'{chromosome} [data-act="{act}"]')
                    page.wait_for_timeout(250)
                    got.append(page.evaluate(SEEN, chromosome))
                held["chrom"][name] = got
            for name in plan["opens"][key]:
                page.click(f'{genome} .cr-chip[data-driver="{name}"]')
                page.wait_for_timeout(500)
                seen["opened"][name] = page.get_attribute(gene + " h3", "data-gene")
        browser.close()
    Path(out_json).write_text(json.dumps(seen))


def main():
    env_dir = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV))
    python = env_dir / "bin" / "python"
    if not python.is_file():
        print(f"FAIL  no environment with a browser at {env_dir}: see docs/REPORT_TESTS.md; test_report_browser_copies: 0 passed, 1 failed")
        return 1
    sys.path.insert(0, str(BUILDER))
    import column_store
    import final_report
    with tempfile.TemporaryDirectory(prefix="report_browser_copies_") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)
        report = tmp / TOP / "report"
        manifest = final_report.read_manifest(report)
        specs, rules = {t["id"]: t for t in manifest["tables"]}, manifest["drawings"]["rules"]

        def rows(table, chosen=None):
            """The rows of a table; with `chosen`, those of its columns that follow the hypothesis under that one."""
            c, after = column_store.read_columns(report / "data", table, specs[table]["files"], specs[table]["rows"]), specs[table].get("following")
            if chosen is not None and after and chosen != after["start"]:
                c.update(column_store.read_columns(report / "data", table, after["files"][chosen], specs[table]["rows"], after["columns"], {n: chosen for n in after["columns"]}))
            return [dict(zip(c, r)) for r in zip(*c.values())]

        def called(name):
            text = (report / "data" / "drawing" / name).read_text()
            return json.loads(text[text.index(",") + 1:text.rindex(")")])
        base = called("base.js")
        segments, bins, arms, regions = rows("cn_segments"), rows("cn_bins"), rows("cn_arms"), {r["name"]: r for r in base["regions"]}
        start = specs["cn_hypotheses"]["choice"]["start"]
        ploidy = {r["hypothesis"]: float(r["ploidy"]) for r in rows("cn_hypotheses")}
        near_three = min((k for k in ploidy if k != start), key=lambda k: abs(ploidy[k] - 3))
        plan = {"hypotheses": [start, near_three], "opens": {}}

        def copies_at(key, chrom, place):
            for s in segments:
                if s["source_label"] == key and s["chrom"] == chrom and int(s["start"]) <= place < int(s["end"]):
                    return s
            return None

        def key_of(s):
            return "not settled" if s is None or not re.fullmatch(r"\d+", s["total_copies"]) else str(min(6, int(s["total_copies"])))

        def counted(key, places):
            return dict(collections.Counter(key_of(copies_at(key, c, p)) for c, p in places))
        large = [(b["chrom"], (int(b["start"]) + int(b["end"])) / 2) for b in bins if b["used"] == "yes" and b["log2_ratio"] != "not used"]
        size = base["fine"]["size"]

        def small(chrom):
            at, out = 0, []
            for step in called(f"{chrom}.js")["fine"]["start"]:
                at += step
                out.append((chrom, at + size / 2))
            return out

        def look(got):
            return {m: {k: v[:2] for k, v in held.items()} for m, held in got["marks"].items()}
        # the highlighted genes, worked out from the groups, the regions and the segments
        marks = {g["gene"]: g for g in manifest["gene_groups"]["genes"]}

        def highlighted(key):
            out, here = {}, {r["region"]: r["copies_here"] for r in rows("gene_regions", key)}
            for name, g in marks.items():
                for region in g["regions"]:
                    place = regions[region]["hg38"]
                    s = copies_at(key, place[0], (place[1] + place[2]) // 2) if place else None
                    if s is None or not re.fullmatch(r"\d+", s["total_copies"]) or not re.fullmatch(r"\d+", s["copies_expected"]):
                        continue
                    n, against = int(s["total_copies"]), int(s["copies_expected"])
                    state = "loss" if n < against else "gain" if n > against else None
                    if state in g["highlight"]:
                        out[name] = [state, str(min(6, int(here[region]))) if here[region].isdigit() else "not settled", region, place[0]]
            return out
        # The changes inside a gene, with a junction at both edges and an exon of the gene, and without. The copies are
        # those of the region under the hypothesis times the level of the stretch against the rest of the region.
        held_in = {}
        for key, r in [(k, r) for k in plan["hypotheses"] for r in rows("cn_changes", k)]:
            inside, quiet = held_in.setdefault(key, ({}, {}))
            if r["region"] != "not applicable" and r["state"] in (marks.get(r["gene"]) or {"highlight": []})["highlight"]:
                n = float(r["copies"]) if re.fullmatch(r"[\d.]+", r["copies"]) else 0.5
                by_rule = r["named_by"] != "none" and not r["named_by"].startswith("counted only")
                (inside if by_rule or r["junction"] == rules["junction_both"] and (r["gene_exons"] != "none" or rules["highlight_exon_needed"] == "no") else quiet).setdefault(r["gene"], []).append([r["state"], str(round(n)) if abs(n - round(n)) <= rules["copies_within"] else "not settled", r["region"], regions[r["region"]]["hg38"] and regions[r["region"]]["hg38"][0]])
        expected = {k: highlighted(k) for k in plan["hypotheses"]}
        inside, quiet = held_in[start]
        check("4 (the copies of a change inside a gene follow the hypothesis)", held_in[start] != held_in[near_three])
        lost = next(g for g, v in inside.items() if v[0][0] == "loss")
        part = next(s for s in segments if s["source_label"] == start and s["state_against_expected"] == "loss" and s["total_copies"] == "1" and s["chrom"] != "chrX")
        plan["chroms"] = list(dict.fromkeys([part["chrom"], "chrX", inside[lost][0][3], next(iter(expected[start].values()))[3]]
                                            + [v[3] for held in quiet.values() for v in held if v[3]][:1]))
        plan["opens"] = {start: [lost, next(iter(expected[start]))], near_three: []}
        out = tmp / "seen.json"
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report), str(out)], capture_output=True, text=True, timeout=600,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"), REPORT_PLAN=json.dumps(plan)))
        check("the browser ran through every step", done.returncode == 0 and out.is_file(), (done.stdout + done.stderr)[-900:])
        if out.is_file():
            seen = json.loads(out.read_text())
            lines = [ln.split("\t") for ln in (report.parent / "assets" / "report_gene_groups.tsv").read_text().splitlines() if not ln.startswith("#")]
            made_genes = [dict(zip(lines[0], ln)) for ln in lines[1:]]
            check("1 the colours of the table are those the laboratory gave", {k: v.lower() for k, v in rules["copies"].items()} == HEX, rules["copies"])
            for key in plan["hypotheses"]:
                inside, quiet = held_in[key]
                n = "1" if key == start else "5"
                g = seen["of"][key]["genome"]
                got = {k: v[0] for k, v in g["marks"]["depth"].items()}
                check(f"{n} hypothesis {key}: one dot for each used bin of 1 Mb, by the copies of its place", g["chosen"] == key and got == counted(key, large), (got, counted(key, large)))
                check(f"{n} hypothesis {key}: in the colour of the copies, depth and allele share alike",
                      all(v[1].lower() == HEX[k] for m in g["marks"].values() for k, v in m.items()), g["marks"])
                # a gene whose loss has words of its own (loss_words) stands on a line of its own
                own = {r["gene"]: r["loss_words"] for r in made_genes if r["loss_words"] != "none"}
                for state, words in [("loss", "▼ Tumour suppressor gene loss"), ("gain", "▲ Oncogene gain")] + [("loss", f"▼ {w}") for w in sorted(set(own.values()))]:
                    def here(name):
                        return state == "gain" or f"▼ {own.get(name, 'Tumour suppressor gene loss')}" == words
                    want = [[name, v[1]] for name, v in expected[key].items() if v[0] == state and here(name)] + [[name, v[1]] for name, held in inside.items() for v in held if v[0] == state and here(name)]
                    more = [[name, v[1]] for name, held in quiet.items() for v in held if v[0] == state and here(name)]
                    row, shut = (next((c for c in seen_ if c[0] == state and c[1] == words), [state, words, [], None]) for seen_ in (g["chips"], seen["of"][key]["closed"]))
                    n = "4" if key == start else "5"
                    check(f"{n} hypothesis {key}: {words[2:]}, a button for each gene with its copies", row[1] == words and sorted(c[:2] for c in row[2]) == sorted(want + more), (row, want, more))
                    check(f"{n} hypothesis {key}: {words[2:]}, those without a junction at both edges or without an exon stand last and only in the opened line",
                          sorted(c[:2] for c in row[2] if c[3] == "yes") == sorted(more) and [c[3] for c in row[2]] == sorted(c[3] for c in row[2])
                          and len(shut[2]) == min(len(want), rules["drivers_shown"]) and all(c[3] == "no" and c[:2] in want for c in shut[2]), (row, shut))
                    total = len(want) + len(more)
                    check(f"{n} hypothesis {key}: {words[2:]}, the last button counts what is left out", shut[3] == (
                        f"All {total}, {len(more)} of them inside a gene without a junction at both edges or without an exon" if more else f"All {total}" if len(want) > rules["drivers_shown"] else None), shut)
            # a gene the panel does not mark stands on a line of its own where a rule names it or counts it (report_named_genes.tsv)
            other = [r for r in rows("cn_changes", start) if r["named_by"] != "none" and r["state"] == "loss" and "loss" not in (marks.get(r["gene"]) or {"highlight": []})["highlight"]]
            told = [r["named_genes"] for r in other if not r["named_by"].startswith("counted only")]
            shut = next((c for c in seen["of"][start]["closed"] if c[1] == "▼ Other gene, loss"), [None, None, [], None])
            check("4 a gene without a junction that a rule names, on a line of its own", told and [c[0] for c in shut[2]] == told, (shut, other))
            inside, quiet = held_in[start]
            check("4 (the example holds a change inside a gene with a junction at both edges, and one without)", inside and quiet, (inside, quiet))
            check("4 (and one with a junction at both edges that covers no exon: left out)",
                  any(r["junction"] == rules["junction_both"] and r["gene_exons"] == "none" and r["gene"] in quiet for r in rows("cn_changes")))
            for key in plan["hypotheses"]:
                inside, quiet = held_in[key]
                for name in plan["chroms"]:
                    first, coarse, again = seen["of"][key]["chrom"][name]
                    fine_ = small(name)
                    here = [p for p in large if p[0] == name]
                    check(f"2 {key}, {name}: opens with the bins of 100 kb, and the switch goes to 1 Mb and back",
                          [b[1] for b in first["bins"]] == ["false", "true"] and [b[1] for b in coarse["bins"]] == ["true", "false"] and look(again) == look(first)
                          and [b[0] for b in first["bins"]] == ["1 Mb", "100 kb"], (first["bins"], coarse["bins"]))
                    check(f"2 {key}, {name}: as many dots as bins, by the copies of their place, and their number is written",
                          {k: v[0] for k, v in first["marks"]["depth"].items()} == counted(key, fine_) and {k: v[0] for k, v in coarse["marks"]["depth"].items()} == counted(key, here)
                          and first["dots"] == str(len(fine_)) and coarse["dots"] == str(len(here)) and f"{len(fine_):,}" in first["words"], (first["dots"], len(fine_), coarse["dots"], len(here)))
                    want = sorted({(v[2], v[0]) for v in expected[key].values() if v[3] == name} | {(v[2], v[0]) for held in inside.values() for v in held if v[3] == name})
                    check(f"4 {key}, {name}: the highlighted genes are marked on the chromosome and under it",
                          sorted({tuple(m) for m in first["marked"]}) == want and sorted(map(tuple, first["genes"])) == want, (first["marked"], first["genes"], want))
            arm = next(a for a in seen["of"][start]["chrom"][part["chrom"]][0]["arms"] if "part" in a[1])
            check("2 a loss inside an arm is named in the row of the arm", f"part: 1 copy, {int(part['start']) // 10**6} to {round(int(part['end']) / 1e6)} Mb" in arm[1], arm)
            x = seen["of"][start]["chrom"]["chrX"][1]
            check("3 the X of a man: one copy, said to be expected", all(a[2] == "1" and a[1].endswith("1, expected in a man") for a in x["arms"]) and len(x["arms"]) == 2, x["arms"])
            check("3 its dots have the colour of one copy and lie on its line", list(x["marks"]["depth"]) == ["1"] and abs(x["marks"]["depth"]["1"][2] - x["levels"]["1"]) < abs(x["levels"]["1"] - x["levels"]["2"]) / 3,
                  (x["marks"], x["levels"]))
            on_x = [g for g, v in marks.items() if "loss" in v["highlight"] and any(regions[r]["hg38"] and regions[r]["hg38"][0] == "chrX" for r in v["regions"])]
            check("3 a gene marked for a loss on it is not highlighted", on_x and not set(on_x) & {c[0] for r in seen["of"][start]["genome"]["chips"] if r[0] == "loss" for c in r[2]}, on_x)
            check("1 (every number of copies from none to six is there)", {"0", "1", "2", "3", "4", "5", "6"} == set(seen["of"][start]["genome"]["marks"]["depth"]) and "one parent" in seen["of"][start]["genome"]["marks"]["sites"])
            check("4 a button opens its gene", len(seen["opened"]) == 2 and all(k == v for k, v in seen["opened"].items()), seen["opened"])
            check("5 (the other hypothesis lies near three copies, and what it highlights differs)", abs(ploidy[near_three] - 3) < 0.5 and expected[near_three] != expected[start]
                  and any(s["copies_expected"] == "3" for s in segments if s["source_label"] == near_three), (ploidy[near_three], expected[near_three]))
            check("6 nothing is asked of any host", seen["outside"] == [], seen["outside"][:3])
            check("6 no error and no warning of the page", seen["errors"] == [], seen["errors"][:4])
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"test_report_browser_copies: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        drive(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main())
