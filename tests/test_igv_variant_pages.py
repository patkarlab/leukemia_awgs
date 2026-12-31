#!/usr/bin/env python3
"""
test_igv_variant_pages.py

The IGV pages of the rows of the clinical table of small variants
(IGV_VARIANT_PAGES, igv_variant_pages_v1): the step that draws them with
bin/igv_table_pages.py, the row of the rules table they open by, and the
way their pages reach the report of a case.

The tool
--------
  1. a page opens by the row of the rules table       --open-rule; without it
     the step names                                    the row of the junction
                                                       pages, as before
  2. which rows get a page, on the repository's       the starting view in
     own asset tables                                  its order, up to the
                                                       limit; rows close
                                                       together share a page

The rules
---------
  3. the row stands in the rules table of the         assets/small_variant_rules.tsv,
     small-variant path and not in that of the         assets/al_evidence_rules.tsv,
     panel, and a page holds what it opens with        nextflow.config

The step
--------
  4. the script of the step, run with bash on the     the pages and the index
     repository's own asset tables                     under <sample>/variants
  5. the module                                        the hg38 reads; the
                                                       limit of the junction
                                                       pages; stub
  6. the workflow                                      a sample that gets the
                                                       report of a case
  7. published, and a kind of file of the report      conf/modules.config,
                                                       assets/report_inputs.tsv

Every table and name in this test is made up.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
SCRIPT = REPO / "bin" / "igv_table_pages.py"
MODULE = REPO / "modules" / "local" / "igv_variant_pages.nf"
PANEL_RULES = REPO / "assets" / "al_evidence_rules.tsv"
RULES = REPO / "assets" / "small_variant_rules.tsv"
VENDOR = REPO / "assets" / "vendor"
sys.path.insert(0, str(BUILDER))
sys.path.insert(0, str(REPO / "bin"))
sys.path.insert(0, str(REPO / "tests"))
import evidence_rules  # noqa: E402
import igv_page_parts  # noqa: E402
import igv_pages  # noqa: E402
import report_config  # noqa: E402
import report_inputs  # noqa: E402
import small_variant_assets  # noqa: E402
import test_igv_table_pages as base  # noqa: E402  (shared helpers: the made-up drawing tool)

CASE = "CASE_ONE"
TABLE = "variants_pass"
RULE = "igv_pages/open_flank_bp"
JUNCTION_RULE = "igv_open_flank_bp"
FLANKING = 400

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name}  {detail}".rstrip())


# The made-up clinical table. The starting view of the report's table puts
# the rows on the panel first, then by gene: V3, V5, V1, V4, then V2.
# V3 and V5 lie 500 bases apart and share a page; V1 lies 8,000 bases on.
COLUMNS = ["Sample", "Chr", "Start", "End", "Ref", "Alt", "Gene", "on_panel", "ClinVar"]
ROWS = [["V1", "ctgA", "9000", "9000", "A", "C", "GENEB", "yes", "."],
        ["V2", "ctgA", "30000", "30000", "A", "C", "GENEA", "no", "Likely_pathogenic"],
        ["V3", "ctgA", "1000", "1000", "A", "C", "GENEA", "yes", "."],
        ["V4", "ctgB", "100", "100", "AT", "A", "GENEC", "yes", "."],
        ["V5", "ctgA", "1500", "1500", "G", "T", "GENEA", "yes", "."],
        # off the panel, and nothing ClinVar calls pathogenic: no page
        ["V6", "ctgB", "2600", "2600", "G", "T", "GENEQ", "no", "Benign"]]
NAME = f"{CASE}.small_variants.pass.tsv"
PAGE = f"{CASE}.{TABLE}.{TABLE}.w{{:02d}}.html"


def write_table(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# a made-up note above the header\n" + "\t".join(COLUMNS) + "\n"
                    + "".join("\t".join(row) + "\n" for row in ROWS))
    return path


def read_index(path):
    if not path.is_file():
        return None
    return [line.split("\t") for line in path.read_text().splitlines()]


def tool(arguments, env=None):
    done = subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in arguments],
                          capture_output=True, text=True, env=env)
    return done.returncode, done.stdout + done.stderr


def task_script(values):
    """The script of the step as bash, with Nextflow's variables filled in
    and its escapes undone."""
    text = MODULE.read_text()
    body = text.split('    """\n', 1)[1].split('\n    """\n', 1)[0]
    body = textwrap.dedent(body)

    def fill(found):
        token = found.group(0)
        if token == "\\\\":
            return "\\"
        if token == "\\$":
            return "$"
        name = token[2:-1]
        if name not in values:
            raise KeyError(f"the script names ${{{name}}}, which the test does not fill in")
        return values[name]

    return re.sub(r"\\\\|\\\$|\$\{[^}]*\}", fill, body)


def main():
    rules = evidence_rules.load(PANEL_RULES)
    opens = small_variant_assets.Rules(RULES).integer(*RULE.split("/"))
    cfg = report_config.ReportConfig(REPO / "assets")
    spec = next(t for t in cfg.tables if t["id"] == TABLE)
    links = [c for c in cfg.columns[TABLE] if c["link"]]

    with tempfile.TemporaryDirectory(prefix="igv_variant_pages_") as tmp:
        tmp = Path(tmp)
        table = write_table(tmp / "made" / NAME)
        reads, fasta = tmp / "made" / "reads.bam", tmp / "made" / "reference.fa"
        reads.write_text("")
        fasta.write_text("")
        common = ["--sample", CASE, "--table", TABLE, "--assets", REPO / "assets",
                  "--source", f"{TABLE}={table}",
                  "--alignment", f"{TABLE}={reads},{fasta},made-up reference",
                  "--rules", RULES, "--flanking", FLANKING, "--dry-run"]

        # ---- 1: the row a page opens by ----------------------------------------
        code, said = tool([PANEL_RULES if a == RULES else a for a in common]
                          + ["--out-dir", tmp / "one"])
        check("1 without --open-rule a page opens by the row of the junction pages, which "
              "asks for more than a page of a variant holds: the tool stops and names it",
              code == 1 and f"{JUNCTION_RULE} is {rules[JUNCTION_RULE]} bases on each side" in said
              and f"a page holds {FLANKING // 2}" in said, said[-300:])
        code, said = tool(common + ["--open-rule", RULE, "--out-dir", tmp / "two"])
        check("1 with the row of the variant pages the tool runs, and says which row and "
              "how many bases",
              code == 0 and f"each opens with {opens} bases on each side ({RULE})" in said,
              said[-400:])
        code, said = tool([PANEL_RULES if a == RULES else a for a in common]
                          + ["--open-rule", "made_up_rule", "--out-dir", tmp / "three"])
        check("1 a row the rules table of the panel does not hold stops the tool, by name",
              code == 1 and "no rule 'made_up_rule'" in said, said[-300:])
        code, said = tool(common + ["--open-rule", "igv_pages/made_up", "--out-dir", tmp / "three"])
        check("1 a row the rules table of the small variants does not hold stops it as well",
              code == 1 and "no row for rule igv_pages, key made_up" in said, said[-300:])
        narrow = tmp / "rules" / "narrow.tsv"
        narrow.parent.mkdir()
        row = RULE.replace("/", "\t")
        narrow.write_text(RULES.read_text().replace(f"{row}\t{opens}\t", f"{row}\t{FLANKING}\t"))
        code, said = tool([str(narrow) if a == RULES else a for a in common]
                          + ["--open-rule", RULE, "--out-dir", tmp / "four"])
        check("1 a row that asks for more than a page holds stops the tool, by name",
              code == 1 and f"{RULE} is {FLANKING} bases on each side" in said, said[-300:])

        # ---- 2: which rows -------------------------------------------------------
        index = read_index(tmp / "two" / f"{CASE}.{TABLE}.pages.tsv")
        check("2 every row of the starting view gets a page: rows within twice the flanking "
              "of each other share one, pages numbered along the genome",
              index == [["file", "row", "page"],
                        [NAME, "1", PAGE.format(2)], [NAME, "2", PAGE.format(3)],
                        [NAME, "3", PAGE.format(1)], [NAME, "4", PAGE.format(4)],
                        [NAME, "5", PAGE.format(1)]], str(index))
        code, said = tool(common + ["--open-rule", RULE, "--max-rows", 3, "--out-dir", tmp / "five"])
        index = read_index(tmp / "five" / f"{CASE}.{TABLE}.pages.tsv")
        check("2 up to the limit, in the order of the starting view (on the panel first, "
              "then by gene); a row beyond the limit has no line in the index",
              code == 0 and index == [["file", "row", "page"],
                                      [NAME, "1", PAGE.format(2)], [NAME, "3", PAGE.format(1)],
                                      [NAME, "5", PAGE.format(1)]], str(index))
        check("2 the starting view of the repository's table is the rows on the panel, by what the "
              "services say and by gene (the pages leave the first out: the report adds it); of the rows off it those that ClinVar calls pathogenic, likely pathogenic or conflicting "
              "get a page as well, by a row of the page rules, after those",
              spec["default_filters"] == {"on_panel": {"kind": "not_in", "values": ["no"]}}
              and [report_config.parse_filter(r["rows"]) for r in report_config.read_asset(
                  REPO / "assets" / "report_page_rules.tsv", ["table", "rows", "about"])
                  if r["table"] == TABLE] == [{"on_panel": {"kind": "in", "values": ["no"]}, "ClinVar": {"kind": "contains", "text": "athogenic"}}]
              and [(s["column"], s["dir"]) for s in spec["default_sort"]]
              == [("service_sources", "desc"), ("Gene", "asc")], str(spec["default_sort"]))

        # ---- 4: the script of the step -------------------------------------------
        version = igv_pages.vendored(VENDOR)["igv.js"]["version"]
        tools = base.write_tool(tmp / "tools", version)
        task = tmp / "task"
        write_table(task / "clinical" / NAME)
        (task / "report_builder").symlink_to(BUILDER)
        (task / "report_assets").mkdir()
        for one in sorted((REPO / "assets").glob("report_*.tsv")):
            shutil.copyfile(one, task / "report_assets" / one.name)
        (task / "page_rules").mkdir()
        shutil.copyfile(RULES, task / "page_rules" / "rules.tsv")
        (task / "hg38_ref").mkdir()
        (task / "hg38_ref" / "hg38.fa").write_text("")
        (task / "hg38.bam").write_text("")
        script = task_script({"meta.id": CASE, "builder": "report_builder",
                              "hg38_bam": "hg38.bam", "hg38_fasta": "hg38_ref/hg38.fa",
                              "flanking": str(FLANKING), "max_rows": "4",
                              "rules": "page_rules/rules.tsv",
                              "hg38_label": "made-up reference H",
                              "own_tables": "# every table of the report is the shared one",
                              "task.process": "IGV_VARIANT_PAGES"})
        (task / ".command.sh").write_text("#!/bin/bash\n" + script)
        log = tmp / "asked_step.jsonl"
        log.write_text("")
        env = dict(os.environ, MADE_UP_LOG=str(log))
        env["PATH"] = os.pathsep.join([str(tools), str(Path(sys.executable).parent),
                                       str(REPO / "bin"), env.get("PATH", "")])
        done = subprocess.run(["bash", ".command.sh"], cwd=task, env=env,
                              capture_output=True, text=True)
        check("4 the script of the step runs on the repository's asset tables",
              done.returncode == 0, (done.stdout + done.stderr)[-700:])
        folder = task / CASE / "variants"
        index = read_index(folder / f"{CASE}.{TABLE}.pages.tsv")
        check("4 the index: the first rows of the starting view up to the limit of the step; "
              "the row beyond it has no page",
              index == [["file", "row", "page"],
                        [NAME, "1", PAGE.format(2)], [NAME, "3", PAGE.format(1)],
                        [NAME, "4", PAGE.format(3)], [NAME, "5", PAGE.format(1)]], str(index))
        asked = {Path(a["output"]).name: a for a in map(json.loads, log.read_text().splitlines())}
        check("4 the rows are drawn on the hg38 reads, and a page holds what the parameter says",
              len(asked) == 3
              and all(a["tracks"] == "hg38.bam" and a["fasta"] == "hg38_ref/hg38.fa"
                      and a["flanking"] == str(FLANKING) for a in asked.values()), str(asked)[:400])
        check("4 each page names the reference of its reads",
              len(asked) == 3
              and all(a["title"].endswith("[made-up reference H]") for a in asked.values()),
              str([a.get("title") for a in asked.values()]))
        opened = set()
        for name in asked:
            held, _where = igv_page_parts.sessions((folder / name).read_text()) \
                if (folder / name).is_file() else ({}, None)
            first, last = (int(n) for n in asked[name]["site_lines"][1][4:6])
            opened.add(held.get("0", {}).get("locus")
                       == f"{asked[name]['site_lines'][1][0]}:{first - opens}-{last + opens}")
        check("4 each page opens with the bases of the row of the variant pages on each side "
              "of its window",
              opened == {True}, str(opened))
        check("4 nothing else is in the folder the step gives out",
              sorted(p.name for p in folder.iterdir())
              == sorted(list(asked) + [f"{CASE}.{TABLE}.pages.tsv"]) if folder.is_dir() else False)
        versions = (task / "versions.yml").read_text() if (task / "versions.yml").is_file() else ""
        check("4 its versions: the script and the drawing tool",
              versions.startswith('"IGV_VARIANT_PAGES":\n')
              and re.search(r"^    igv_table_pages\.py: \d+\.\d+\.\d+$", versions, re.M) is not None
              and "    igv_reports: 0.0.0-made-up\n" in versions, versions)

        empty = tmp / "task_without_table"
        (empty / "clinical").mkdir(parents=True)
        for name in ("report_assets", "page_rules", "hg38_ref", "hg38.bam"):
            (empty / name).symlink_to(task / name)
        (empty / "report_builder").symlink_to(BUILDER)
        (empty / ".command.sh").write_text("#!/bin/bash\n" + script)
        done = subprocess.run(["bash", ".command.sh"], cwd=empty, env=env,
                              capture_output=True, text=True)
        check("4 a sample without the table: the step runs and writes an index without rows",
              done.returncode == 0
              and read_index(empty / CASE / "variants" / f"{CASE}.{TABLE}.pages.tsv")
              == [["file", "row", "page"]], (done.stdout + done.stderr)[-500:])

    # ---- 3: the rules ----------------------------------------------------------
    config = (REPO / "nextflow.config").read_text()
    holds = re.search(r"^\s*igv_variant_flanking\s*=\s*(\d+)\s*$", config, re.M)
    check("3 the rules table of the panel holds one row on pages, that of the junctions and "
          "duplications: a change to the row of the variant pages runs no step of the "
          "rearrangements again",
          [name for name in rules if name.startswith("igv_")] == [JUNCTION_RULE]
          and [name for name in evidence_rules.OPTIONAL if name.startswith("igv_")] == [JUNCTION_RULE])
    check("3 the repository's rules table holds it, a whole number of bases above nought",
          isinstance(opens, int) and opens > 0, str(opens))
    check("3 it opens closer than the pages of junctions and duplications",
          isinstance(opens, int) and opens < rules[JUNCTION_RULE], f"{opens} {rules[JUNCTION_RULE]}")
    check("3 a page of a variant holds what it opens with: half of the parameter on each side",
          holds is not None and isinstance(opens, int) and 2 * opens <= int(holds.group(1)),
          str(holds))

    # ---- 5: the module -----------------------------------------------------------
    module = MODULE.read_text()
    check("5 the repository's clinical table has pages and one link column, which reads the "
          "position of a row",
          bool(spec["pages"]) and len(links) == 1 and links[0]["link"]["folder"] == spec["pages"][0]
          and links[0]["link"]["chromosome"] == "Chr" and links[0]["link"]["positions"] == ["Start"],
          str(links)[:300])
    named = set(re.findall(r"--source ([a-z_]+)=", module))
    check("5 the module hands in the kind the table reads, and no other",
          named == set(spec["kinds"]) == {TABLE}, str(sorted(named)))
    check("5 the rows on the hg38 reads, with the name of that reference",
          '--alignment "variants_pass=${hg38_bam},${hg38_fasta},${hg38_label}"' in module
          and "def hg38_label = params.reference_label_hg38 ?: 'reference not stated'" in module
          and "t2t" not in module.split("process IGV_VARIANT_PAGES", 1)[1])
    check("5 the rules table of the small variants is an input of the step, in a folder of its own, and "
          "the step names the row of the variant pages",
          "path(rules, stageAs: 'page_rules/*')" in module and "--rules     ${rules}" in module
          and f"--open-rule {RULE}" in module)
    check("5 the script names the scripts its command imports",
          "igv_page_parts.py and evidence_rules.py and\n    # small_variant_assets.py" in module)
    check("5 the limit is that of the junction pages; what a page holds is a parameter of "
          "its own",
          "def flanking = params.igv_variant_flanking ?: 400" in module
          and "def max_rows = params.igv_max_events       ?: 200" in module
          and "--flanking  ${flanking}" in module and "--max-rows  ${max_rows}" in module)
    check("5 the builder's folder and the asset tables are inputs of the step",
          "    path  builder\n" in module
          and "    path  asset_tables, stageAs: 'report_assets/*'\n" in module
          and "--builder   ${builder}" in module and "--assets    report_assets" in module)
    check("5 the outputs: the folder of pages with its index, the versions",
          'tuple val(meta), path("${meta.id}/variants/*"), emit: pages' in module
          and re.search(r'path "versions\.yml",\s+emit: versions, topic: versions', module)
          is not None)
    stub = module.split("    stub:\n", 1)[1]
    check("5 the stub writes an index of its header only and draws nothing",
          "printf 'file\\\\trow\\\\tpage\\\\n' > ${meta.id}/variants/${meta.id}.variants_pass.pages.tsv"
          in stub and "igv_table_pages.py" not in stub and "versions.yml" in stub, stub[:300])

    # ---- 6: the workflow -----------------------------------------------------------
    workflow = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("6 the workflow includes the step",
          re.search(r"include \{ IGV_VARIANT_PAGES\s+\} from '\.\./modules/local/igv_variant_pages\.nf'",
                    workflow) is not None)
    places = [workflow.find(part) for part in (
        "if (!params.skip_igv && !params.skip_t2t_track && !params.skip_hg38_track) {",
        "igv_variant_pages_v1", "igv_duplication_pages_v1", "// 4b. case_report_v1")]
    check("6 the step is one of the steps that draw IGV pages: no pages wanted, no step",
          -1 not in places and places == sorted(places), str(places))
    block = workflow.split("igv_variant_pages_v1", 1)[1].split("igv_duplication_pages_v1", 1)[0] \
        if "igv_variant_pages_v1" in workflow else ""
    check("6 the step runs for a sample whose panel block says case_report",
          ".filter { row -> hasCaseReport(row[0]) }" in block
          and "if (!params.skip_case_report) {" in block)
    check("6 it reads the clinical table the report reads, on the hg38 reads; a sample "
          "without the table still reaches the step",
          "HG38_TRACK.out.hg38_bam_bai" in block
          and ".join(HG38_TRACK.out.small_variants_pass, by: 0, remainder: true)" in block
          and "clinical ?: []" in block and ".filter { row -> row[1] != null }" in block)
    check("6 the step gets the rules table of the small variants, the builder's folder and "
          "the asset tables of the report",
          "file(params.small_variant_rules, checkIfExists: true)" in block
          and "evidence_rules" not in block
          and 'file("${projectDir}/bin/report_builder", checkIfExists: true)' in block
          and "report_asset_tables" in block)
    kinds = workflow.split("def report_kinds = [", 1)[1].split("\n        ]", 1)[0] \
        if "def report_kinds = [" in workflow else ""
    check("6 its pages reach the report as the kind the table reads, and only where the "
          "step ran",
          re.search(r"igv_variant_table_pages\s*:\s*params\.skip_igv \? Channel\.empty\(\) : "
                    r"IGV_VARIANT_PAGES\.out\.pages,", kinds) is not None
          and spec["pages"][1] == "igv_variant_table_pages"
          and re.search(r"variants_pass\s*:\s*HG38_TRACK\.out\.small_variants_pass,", kinds)
          is not None, kinds[:200])

    # ---- 7: published ----------------------------------------------------------------
    modules = (REPO / "conf" / "modules.config").read_text()
    roots = base.publish_roots(modules)
    check("7 the pages are published beside those of the duplications, not where the "
          "snapshots are; the versions file is not published",
          roots.get("IGV_VARIANT_PAGES") == "igv_pages"
          and "saveAs: { fn -> fn == 'versions.yml' ? null : fn }"
          in modules.split("withName: IGV_VARIANT_PAGES {", 1)[-1].split("\n    }", 1)[0])
    tabs = report_inputs.load_tabs(str(REPO / "assets" / "report_tabs.tsv"))
    rows = {row["kind"]: row for row in report_inputs.load(str(REPO / "assets" / "report_inputs.tsv"),
                                                           [t["tab"] for t in tabs])}
    row = rows.get("igv_variant_table_pages", {})
    check("7 the kind of file: where the step publishes, when it runs, and that the step "
          "always writes its index",
          row.get("path") == "igv_pages/{id}/variants/*" and row.get("step") == "IGV_VARIANT_PAGES"
          and row.get("required") == "yes" and row.get("use") == "page", str(row)[:300])
    check("7 a published page and the index are files of that kind",
          bool(row) and report_inputs.matches(row, f"igv_pages/{CASE}/variants/{PAGE.format(1)}",
                                              sample=CASE, panel="made_up_panel")
          and report_inputs.matches(row, f"igv_pages/{CASE}/variants/{CASE}.{TABLE}.pages.tsv",
                                    sample=CASE, panel="made_up_panel"))
    old = rows.get("igv_variant_pages", {})
    check("7 the single page of the snapshot step is still listed, and is not a page of the "
          "clinical table's tab",
          old.get("step") == "IGV_SNAPSHOTS" and "variants_pass" not in str(old.get("tabs")),
          str(old)[:300])

    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
