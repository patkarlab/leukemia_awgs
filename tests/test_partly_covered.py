#!/usr/bin/env python3
"""
test_partly_covered.py

Genes of a panel that the run cannot read as a whole (bin/report_builder/partly_covered.py):
the words of the panel stand where the gene stands, and nowhere without a table.

  1. the table            its columns, no empty cell, each gene once, each an entry of the
                          panel; no table, no gene
  2. the cells            a row that names the gene has the words, one that names two has
                          both; the label of a region is no statement about its genes where
                          the rule says so
  3. the page             (the constructed example, one made-up gene) the list of the genes,
                          the gene that is chosen, its findings, the table of the copy number,
                          the line of the variants, the tab of the quality once, and the final
                          report once for each included finding, in the browser and from the
                          command line
  4. a panel without it   the same example built without the table: no word and no panel
  5. the panels           each table a panel names is valid for that panel, its MD5 is the one
                          stated, and the workflow hands it to the report

Usage
-----
  python3 tests/test_partly_covered.py
"""

import hashlib
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tests"), str(REPO / "bin" / "report_builder"), str(REPO / "bin")]
import column_store  # noqa: E402
import final_driver  # noqa: E402
import final_report  # noqa: E402
import partly_covered  # noqa: E402

PASSES, FAILURES = 0, []
WORDS = ["", "none", "not assessed"]
ROWS = {"cn_hypotheses": 1}
LOOK = r"""async () => { const wait = ms => new Promise(r => setTimeout(r, ms)), shown = n => n.getClientRects().length > 0, words = n => n.innerText.replace(/\s+/g, ' ').trim();
  const open = async t => { document.querySelector('.cr-tablink[data-tab="' + t + '"]').click(); await wait(1500); };
  const out = {}, told = at => Array.from(document.querySelectorAll(at + ' .rt-remark')).filter(n => shown(n) && n.textContent.includes('SAID')).map(n => words(n.closest('tr') || n.parentElement));
  await open('quality'); out.quality = told('.cr-panel[data-panel="partly_covered"]'); out.shut = Array.from(document.querySelectorAll('.cr-panel[data-panel="partly_covered"]')).filter(shown).length;
  await open('genes'); document.querySelector('[data-act="genes-all"]').click(); await wait(300);
  out.list = Array.from(document.querySelectorAll('.cr-genenote')).map(n => [n.previousElementSibling.dataset.entry, words(n)]);
  document.querySelector('tr[data-entry="GENE"]').click(); await wait(500);
  out.findings = told('.cr-variations'); out.findings_there = document.querySelectorAll('.cr-variations tr[data-finding-of]').length; out.chosen = document.querySelectorAll('section[data-variations="GENE"] > [data-partly]').length;
  window.REPORT_PAGE.showTable('cn_changes'); await wait(1200); out.changes = told('.rt[data-table="cn_changes"]');
  window.REPORT_PAGE.showTable('variants_pass'); await wait(1200); out.variants = told('.rt[data-table="variants_pass"]');
  return out; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def written(path, rows, header=partly_covered.COLUMNS + [partly_covered.BASIS]):
    path.write_text("# made up\n" + "".join("\t".join(r) + "\n" for r in [header] + rows))
    return {partly_covered.KEY: path}


def refused(rule_files, groups=None):
    try:
        partly_covered.read(rule_files, groups)
    except partly_covered.PartlyCoveredError as exc:
        return str(exc)
    return ""


def units(tmp):
    groups, good = {"genes": {"G1": {}, "G2": {}, "G3": {}}}, [["G1", "first.", "b"], ["G2", "second.", "b"]]
    listed = partly_covered.read(written(tmp / "good.tsv", good), groups)
    check("1 the rows as they stand", [list(r.values()) for r in listed] == good, listed)
    check("1 no table, no gene", partly_covered.read({}, groups) == [] and partly_covered.read(None) == [])
    own = partly_covered.read(written(tmp / "own.tsv", [["G1", "7", "5", "first."]], ["gene", "exons", "exons_read", "words"]), groups)
    check("1 a table with columns of its own and no basis", own == [{"gene": "G1", "words": "first.", "basis": ""}], own)
    check("1 a gene listed twice", "listed twice: G1" in refused(written(tmp / "a.tsv", good + good[:1]), groups))
    check("1 a name that is no entry of the panel", "no entry of the panel: G9" in refused(written(tmp / "b.tsv", [["G9", "w", "b"]]), groups))
    check("1 an empty cell", "empty cell in column words" in refused(written(tmp / "c.tsv", [["G1", "", "b"]]), groups))
    check("1 another header", "no column words" in refused(written(tmp / "d.tsv", good, ["gene", "text", "basis"]), groups))

    names = ["a", "pair"]
    table = column_store.table_of(names, {"a": ["G1", "G1,G2", "G3", "none", "G2"], "pair": ["none", "none", "G2::G1", "not assessed", "G2::G3"]}, 5)

    def cells(rule, rows=listed):
        return partly_covered.cells("t", rule, table, rows, WORDS)
    check("2 a cell of several names", cells([("a", False)]) == ["first.", "first. second.", "none", "none", "second."], cells([("a", False)]))
    check("2 a label of a region counts for no gene", cells([("a", True)]) == ["first.", "none", "none", "none", "second."], cells([("a", True)]))
    check("2 two columns, each gene once", cells([("a", True), ("pair", False)]) == ["first.", "none", "second. first.", "none", "second."], cells([("a", True), ("pair", False)]))
    check("2 no gene listed", cells([("a", False)], []) == ["none"] * 5)
    try:
        partly_covered.cells("t", [("b", False)], table, listed, WORDS)
        check("2 a column that is not there stops", False)
    except partly_covered.PartlyCoveredError as exc:
        check("2 a column that is not there stops", "table t: no column b" in str(exc), exc)


def page():
    held = {}

    def tasks(tmp, manifest, given, report):
        import test_report_sheet as sheet_test
        gene, said = manifest["partly_covered"][0]["gene"], manifest["partly_covered"][0]["words"]
        held.update(manifest=manifest, gene=gene, words=said, rows=0)
        of = {t["id"]: t for t in manifest["tables"]}
        for t in ("cn_changes", "variants_pass", "germline_candidates"):       # the rows of the gene, and one of another
            every = sheet_test.entries(report, of[t], range(of[t]["rows"]))
            told = [e for e in every if said in str(e)]
            given["tables"][t] = told + [e for e in every if e not in told][:1]
            held["rows"] += len(told)
        file = str(tmp / "given.selection.json")
        return [["page", "ask", LOOK.replace("GENE", gene).replace("SAID", said)], ["_", "load", file], ["final", "paper"],
                ["line", "command", file, str(tmp / "line.html")]]
    seen = final_driver.run(__file__, tasks, ROWS)
    if seen is None or "failed" in seen:
        check("3 the browser went through the tasks (REPORT_TEST_ENV)", False, (seen or {}).get("failed"))
        return
    check("3 no error of the page", not seen["errors"], seen["errors"][:3])
    gene, said, at = held["gene"], held["words"], seen["page"]
    check("3 once on the tab of the quality", len(at["quality"]) == 1 and gene in at["quality"][0], at["quality"])
    check("3 beside the gene in the list, and beside no other", at["list"] == [[gene, said]], at["list"])
    check("3 above its findings, and in each of them", at["chosen"] == 1 and len(at["findings"]) == at["findings_there"] > 1, at)
    check("3 in the table of the copy number", len(at["changes"]) == 1 and f"{gene} loss" in at["changes"][0], at["changes"])
    check("3 in the line of the variant", len(at["variants"]) == 1 and at["variants"][0].find(gene) >= 0, at["variants"])
    check("3 the command line writes the final report", seen["line"][0] == 0, seen["line"])
    for name, paper in (("the browser", seen["final"]), ("the command line", seen["files"].get("line.html", ""))):
        check(f"3 {name}: the final report has the words once for each finding in the gene",
              final_driver.words(paper).count(said) == held["rows"] == 3, (held["rows"], final_driver.words(paper).count(said)))


def without(tmp):
    with zipfile.ZipFile(final_driver.ZIP) as zf:
        zf.extractall(tmp)
    case = tmp / "constructed_case"
    manifest = final_report.read_manifest(case / "report")
    names = re.findall(r"--rule-file (\S+)=(\S+)", (case / "README.txt").read_text())
    check("4 the example is handed its table", partly_covered.KEY in dict(names), names)
    handed = [p for name, of in sorted(manifest["rule_files"].items()) if name != partly_covered.KEY for p in ("--rule-file", f"{name}=rules/{of['file']}")]
    done = subprocess.run([sys.executable, str(REPO / "bin" / "report_builder" / "build_report.py"), "--case", manifest["case"], "--panel", manifest["panel"], "--inputs", "inputs.tsv",
                           "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor"), "--outdir", "built"] + handed, cwd=case, capture_output=True, text=True)
    if done.returncode:
        check("4 the report is built", False, done.stderr[-500:])
        return
    built = final_report.read_manifest(case / "built")
    check("4 no gene", built["partly_covered"] == [], built["partly_covered"])
    said = manifest["partly_covered"][0]["words"]
    for t in built["tables"]:
        if t["status"] == "built" and partly_covered.COLUMN in t["columns"]:
            cells = column_store.read_columns(case / "built" / "data", t["id"], t["files"], t["rows"])[partly_covered.COLUMN]
            check(f"4 {t['id']}: every row reads none", set(cells) <= {partly_covered.NOT_LISTED}, set(cells))
    check("4 no word of it anywhere", said not in str(built), "")


def panels():
    named = panel_blocks.having(partly_covered.KEY)
    check("5 a panel names one", len(named) >= 1 and all(panel_blocks.stated(p, partly_covered.KEY) for p in named), named)
    for panel in [p for p in named if panel_blocks.here(p)]:
        table = panel_blocks.path(panel, "report_virtual_panels") or REPO / "assets" / "panel_virtual_panels.tsv"
        entries = {line.split("\t")[0] for line in table.read_text().splitlines() if not line.startswith("#")}
        rows = partly_covered.read({partly_covered.KEY: panel_blocks.path(panel, partly_covered.KEY)}, {"genes": entries})
        check(f"5 {panel}: valid, with rows", len(rows) >= 1 and all(r["words"][-1] == "." for r in rows), len(rows))
        check(f"5 {panel}: its MD5", panel_blocks.checksum_holds(panel, partly_covered.KEY))
    flow = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("5 the workflow hands it to the report", re.search(r"\(\[[^\]]*'partly_covered_genes'[^\]]*\] \+ report_interval_keys\)", flow) is not None)


def main():
    with tempfile.TemporaryDirectory(prefix="partly_covered_") as folder:
        units(Path(folder))
        without(Path(folder))
    panels()
    page()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        sys.exit(final_driver.drive(*sys.argv[2:5]))
    sys.exit(main())
