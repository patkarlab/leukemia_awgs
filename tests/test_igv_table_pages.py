#!/usr/bin/env python3
"""
test_igv_table_pages.py

Tests bin/igv_table_pages.py, which draws the IGV pages of the rows of one
table of the report and writes the index of them, and the step that runs it
for the duplications (IGV_DUPLICATION_PAGES, igv_duplication_pages_v1).

The tables, the reads and the tool that draws a page are made up here. In
place of igv-reports a script named create_report is put first on the path:
it writes down what it was asked for and writes a page of the shape
igv-reports writes, with one session that packs made-up reads whose header
holds a program line and a comment line. No patient data.

Which rows get a page
---------------------
  1. the rows of the starting view first, in its order, then the rows a
     row of report_page_rules.tsv names for the table, in the same order
  2. the limit                                     counts rows, starting view
                                                   first; 0 is no limit
  2. the page rules                                no row for the table: the
                                                   starting view only; rows
                                                   of the rules add up; no
                                                   other row gets a page
  3. a row without a position                      no page, no line of the
                                                   index
  4. a position column the file of a row lacks     the next one is read
Which page shows which row
--------------------------
  5. rows of one kind on one chromosome within twice the flank of the one
     before share a page; one base more is a page of its own
  6. rows of two kinds never share a page, and each kind is drawn on its
     own reads and reference
  7. what the drawing tool is asked for            the window, the flank
  8. the index                                     file, row, page; the row
                                                   counted in its own file
How a page is finished
----------------------
 18. it opens with the bases of the rules row on each side of its window;
     soft-clipped bases are shown; the header of the reads it packs has no
     program line and no comment line; it opens at the place a link names;
     it states its reference in its title and in its table
  9. --dry-run                                     the same index, no page,
                                                   the tool not called
 10. no file, or files without rows               an index of its header only
What is refused
---------------
 11. a table the report lacks; a table without pages; a table with two link
     columns; a kind the table does not read; a kind without reads; reads or
     a file that are not there; the drawing tool not on the path; the
     drawing tool failing; page rules that are not there, that name a table
     the report lacks or one without pages, that are no condition, or that
     name a column the sources lack; reads without the name of their
     reference; a rules table that is not there, that lacks the row, or
     whose row asks for more bases than a page holds
With the builder
----------------
 12. the report builds from these pages and this index, passes its check,
     and each row links to the page of the index or reads "no page drawn"
The step
--------
 13. the script of the step, run with bash        the pages and the index
     on the repository's own asset tables         under <sample>/duplications
 14. the module                                    each caller's rows on the
                                                   reads it read; the limit
                                                   and the flank of the
                                                   junction pages; stub
 15. the workflow                                  a sample of the step does
                                                   not get the single page
                                                   of all duplications
 16. the pages are published, and written over on a resumed run
 17. no step publishes into a folder that          every module of the
     another step gives out as a whole             pipeline
"""

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
SCRIPT = REPO / "bin" / "igv_table_pages.py"
MODULE = REPO / "modules" / "local" / "igv_duplication_pages.nf"
VENDOR = REPO / "assets" / "vendor"
sys.path.insert(0, str(BUILDER))
sys.path.insert(0, str(REPO / "bin"))
import column_store  # noqa: E402
import final_report  # noqa: E402
import igv_page_parts  # noqa: E402
import igv_pages  # noqa: E402
import igv_table_pages  # noqa: E402
import report_config  # noqa: E402

CASE = "CASE_ONE"
NO_PAGE = "no page drawn"
FLANK = 300
# The bases on each side a page opens with, in the rules table of the test:
# a page of this test holds FLANK / 2 on each side.
OPEN = 100
OPEN_RULE = "igv_open_flank_bp"
LABELS = {"repeats_one": "made-up reference one", "repeats_two": "made-up reference two"}

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def write_tsv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        fh.write("\t".join(header) + "\n")
        for row in rows:
            fh.write("\t".join(str(c) for c in row) + "\n")
    return path


def read_rows(path):
    with open(path, newline="") as fh:
        lines = [ln.rstrip("\n").split("\t") for ln in fh]
    return lines[0], lines[1:]


# --------------------------------------------------------------------------
# the asset tables, made up
# --------------------------------------------------------------------------

# The page rule of the made-up table: every row outside the starting view
# (grade = high) is named, so that with it every row gets a page.
RULES = (("repeats", "grade = low", "Every other row, for the test."),)


def write_rules(path, value=OPEN):
    """The repository's rules table with another number of bases a page
    opens with; None: without that row."""
    lines = []
    for line in (REPO / "assets" / "al_evidence_rules.tsv").read_text().splitlines():
        cells = line.split("\t")
        if cells[0] == OPEN_RULE:
            if value is None:
                continue
            cells[1] = str(value)
        lines.append("\t".join(cells))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path


def write_assets(folder, rules=RULES):
    folder.mkdir(parents=True, exist_ok=True)
    if rules is not None:
        write_tsv(folder / "report_page_rules.tsv", ["table", "rows", "about"], rules)
    write_tsv(folder / "report_tabs.tsv", ["tab", "order", "title", "first", "empty"], [
        ["repeats", 1, "Repeats", "yes", "No table of repeats was given."]])
    write_tsv(folder / "report_inputs.tsv",
              ["kind", "scope", "path", "step", "required", "use", "tabs"], [
        ["repeats_one", "case", "made/{id}.*.repeats_one.tsv", "MAKE_REPEATS", "no", "table", "repeats"],
        ["repeats_two", "case", "made/{id}.*.repeats_two.tsv", "MAKE_REPEATS", "no", "table", "repeats"],
        ["repeat_pages", "case", "pages/{id}/repeats/*", "DRAW_REPEATS", "no", "pages", "repeats"],
        ["plain_table", "case", "made/{id}.plain.tsv", "MAKE_PLAIN", "no", "table", "repeats"],
        ["pair_table", "case", "made/{id}.pair.tsv", "MAKE_PAIR", "no", "table", "repeats"],
        ["pair_pages", "case", "pages/{id}/pair/*", "DRAW_PAIR", "no", "pages", "repeats"]])
    write_tsv(folder / "report_words.tsv", ["word", "meaning"], [
        ["not assessed", "the step could not judge"],
        ["not applicable", "the column does not apply"]])
    # The words every table of a report has are taken over from the
    # repository's asset table, so that this folder holds every word the
    # builder asks for.
    write_tsv(folder / "report_texts.tsv", ["text", "wording"], [
        ["final_statement", "This report proposes and signs off nothing."],
        ["no_page", NO_PAGE],
        ["not_run", "no file of this kind was given"]]
        + [line.split("\t") for line in (REPO / "assets" / "report_texts.tsv").read_text().splitlines()
           if line.startswith("label_")])
    write_tsv(folder / "report_tables.tsv",
              ["table", "tab", "order", "title", "kinds", "key_columns", "default_filter",
               "default_sort", "igv_pages", "about"], [
        ["repeats", "repeats", 1, "Repeats", "repeats_one|repeats_two", "table_part|name",
         "grade = high", "reads:desc", "igv/repeats=repeat_pages", "One row per repeat."],
        ["plain", "repeats", 2, "Plain", "plain_table", "name", "none", "none", "none",
         "A table without pages."],
        ["pair", "repeats", 3, "Pair", "pair_table", "name", "none", "none",
         "igv/pair=pair_pages", "A table with a page for each of two ends."]])
    write_tsv(folder / "report_columns.tsv",
              ["table", "column", "order", "label", "shown", "final_report", "compared", "link", "meaning"], [
        ["repeats", "name", 1, "Name", "yes", "yes", "result", "none", "The name of the repeat."],
        ["repeats", "chrom", 2, "Chromosome", "yes", "yes", "result", "none", "Where it lies."],
        ["repeats", "start", 3, "Start", "yes", "yes", "result", "none", "Where it starts, first caller."],
        ["repeats", "other_start", 4, "Start (other)", "yes", "yes", "result", "none",
         "Where it starts, second caller."],
        ["repeats", "reads", 5, "Reads", "yes", "yes", "result", "none", "Reads that show it."],
        ["repeats", "grade", 6, "Grade", "yes", "no", "result", "none", "How well it is shown."],
        ["repeats", "page", 7, "IGV", "yes", "no", "result",
         "pages:igv/repeats; locus:chrom,start/other_start; text:open", "The page of the repeat."],
        ["plain", "name", 1, "Name", "yes", "yes", "result", "none", "The name of the row."],
        ["pair", "name", 1, "Name", "yes", "yes", "result", "none", "The name of the row."],
        ["pair", "page_a", 2, "IGV A", "yes", "no", "result",
         "pages:igv/pair; locus:chrom,start; text:open", "The page of the first end."],
        ["pair", "page_b", 3, "IGV B", "yes", "no", "result",
         "pages:igv/pair; locus:chrom,end; text:open", "The page of the second end."]])
    return folder


# --------------------------------------------------------------------------
# the case, made up
# --------------------------------------------------------------------------

ONE_HEADER = ["name", "chrom", "start", "reads", "grade"]
ONE = [
    ["R1", "ctgA", "1000", "9", "high"],            # starting view
    ["R2", "ctgA", "1500", "3", "low"],             # 500 from R1: its page
    ["R3", "ctgA", "9000", "5", "high"],            # starting view, far away
    ["R4", "ctgB", "1200", "7", "low"],             # another chromosome
    ["R5", "ctgA", "not assessed", "2", "low"],     # no position
    ["R6", "ctgA", "2100", "1", "low"],             # 600 from R2: twice the flank
    ["R7", "ctgA", "2701", "6", "low"],             # 601 from R6: one base more
]
TWO_HEADER = ["name", "chrom", "other_start", "reads", "grade"]
TWO = [
    ["S1", "ctgA", "1100", "8", "high"],            # starting view; beside R1, other kind
    ["S2", "ctgA", "1300", "4", "low"],
]
# The starting view (grade = high) by reads, then the others by reads.
ORDER = ["R1", "S1", "R3", "R4", "R7", "S2", "R2", "R5", "R6"]
IN_VIEW = 3
# The pages of all rows: kind, chromosome, first, last, rows.
WINDOWS_ONE = [("ctgA", 1000, 2100, ["R1", "R2", "R6"]), ("ctgA", 2701, 2701, ["R7"]),
               ("ctgA", 9000, 9000, ["R3"]), ("ctgB", 1200, 1200, ["R4"])]
WINDOWS_TWO = [("ctgA", 1100, 1300, ["S1", "S2"])]

FAKE_TOOL = r'''#!{python}
"""create_report, made up: writes down what it was asked for and writes a
page of the shape igv-reports writes: one session, a gzip of a JSON text
written as a data address, whose alignment track packs reads the same way.
The header of those reads holds a program line with two made-up paths and a
comment line, as the cut of igv-reports does."""
import base64, gzip, json, os, struct, sys
args = sys.argv[1:]
if args == ["--version"]:
    print("0.0.0-made-up")
    sys.exit(0)
asked = {{"sites": args[0]}}
for i, a in enumerate(args):
    if a.startswith("--"):
        asked[a[2:]] = args[i + 1]
with open(asked["sites"]) as fh:
    asked["site_lines"] = [ln.rstrip("\n").split("\t") for ln in fh]
with open(os.environ["MADE_UP_LOG"], "a") as fh:
    fh.write(json.dumps(asked) + "\n")
if os.environ.get("MADE_UP_FAIL"):
    sys.stderr.write("made up: the tool fails\n")
    sys.exit(3)
def address(blob):
    return "data:application/gzip;base64," + base64.b64encode(gzip.compress(blob)).decode()
site = asked["site_lines"][1]
header = ("@HD\tVN:1.6\tSO:coordinate\n@SQ\tSN:" + site[0] + "\tLN:100000\n"
          "@PG\tID:samtools\tPN:samtools\tCL:samtools view -b -o /made_up_root/tmpaaaa "
          "/made_up_root/tmpbbbb.sam\n@CO\ta made-up comment\n").encode()
reads = b"BAM\x01" + struct.pack("<i", len(header)) + header + struct.pack("<i", 0)
session = {{"locus": "%s:%d-%s" % (site[0], int(site[1]) + 1, site[2]),
           "reference": {{"fastaURL": address(b">made_up\nACGT\n")}},
           "tracks": [{{"type": "alignment", "name": "reads", "url": address(reads)}}]}}
sessions = {{"0": address(json.dumps(session).encode())}}
with open(asked["output"], "w") as fh:
    fh.write("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\">\n<title>" + asked["title"]
             + "</title>\n<script src=\"https://cdn.jsdelivr.net/npm/igv@{version}/dist/igv.min.js\">"
             "</script>\n</head><body><div id=\"igvDiv\"></div>\n<script>\n"
             "    const sessionDictionary = " + json.dumps(sessions) + "\n"
             "    let igvBrowser\n"
             "    const options = {{\n"
             "                reference: {{id: \"made_up\", fastaURL: \"data:text/plain,ACGT\"}},\n"
             "                locus: \"ctgA:1-100\"\n"
             "    }};\n"
             "    igv.createBrowser(document.getElementById(\"igvDiv\"), options);\n"
             "</script></body></html>\n")
'''


def write_tool(folder, version):
    folder.mkdir(parents=True, exist_ok=True)
    tool = folder / "create_report"
    tool.write_text(FAKE_TOOL.format(python=sys.executable, version=version))
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    return folder


def write_case(root):
    made = root / "made"
    one = write_tsv(made / f"{CASE}.left.repeats_one.tsv", ONE_HEADER, ONE)
    two = write_tsv(made / f"{CASE}.right.repeats_two.tsv", TWO_HEADER, TWO)
    reads = {}
    for kind in ("repeats_one", "repeats_two"):
        folder = root / "reads" / kind
        folder.mkdir(parents=True)
        (folder / "reads.bam").write_text(f"made up: the reads of {kind}\n")
        (folder / "reference.fa").write_text(">ctgA\nACGT\n")
        reads[kind] = (folder / "reads.bam", folder / "reference.fa", LABELS[kind])
    return one, two, reads


class Run:
    """One run of the script with the made-up tool on the path."""

    def __init__(self, tools, log):
        self.tools, self.log = tools, log

    def __call__(self, *args, path=None, fail=False):
        self.log.write_text("")
        env = dict(os.environ, MADE_UP_LOG=str(self.log))
        env["PATH"] = str(self.tools) if path is None else str(path)
        env.pop("MADE_UP_FAIL", None)
        if fail:
            env["MADE_UP_FAIL"] = "1"
        done = subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args],
                              capture_output=True, text=True, env=env)
        asked = [json.loads(line) for line in self.log.read_text().splitlines()]
        return done, asked


def expected_index(one, two, names):
    """The lines of the index for the rows named, by the pages of all rows
    of those names: [file, row, page], sorted as the script sorts them."""
    lines = []
    for kind, path, rows, windows in (("repeats_one", one, ONE, WINDOWS_ONE),
                                      ("repeats_two", two, TWO, WINDOWS_TWO)):
        number = 0
        for _chrom, _first, _last, members in windows:
            drawn = [m for m in members if m in names]
            if not drawn:
                continue
            number += 1
            page = f"{CASE}.repeats.{kind}.w{number:02d}.html"
            for name in drawn:
                row = [r[0] for r in rows].index(name) + 1
                lines.append((path.name, row, page))
    return [[f, str(r), p] for f, r, p in sorted(lines)]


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


def publish_roots(config):
    """{process: the folder under the output folder it is published to} of
    conf/modules.config, for the selectors that name processes."""
    roots = {}
    for names, body in re.findall(r"withName:\s*'?([A-Za-z0-9_|:.*]+)'?\s*\{(.*?)\n    \}", config, re.S):
        found = re.search(r'path:\s*\{\s*"\$\{params\.outdir\}/([^"]*)"', body)
        if found:
            for name in names.split("|"):
                roots[name.split(":")[-1]] = found.group(1)
    return roots


def main():
    version = igv_pages.vendored(VENDOR)["igv.js"]["version"]

    with tempfile.TemporaryDirectory(prefix="igv_table_pages_") as tmp:
        tmp = Path(tmp)
        assets = tmp / "assets"
        write_assets(assets)
        one, two, reads = write_case(tmp / "run")
        tools = write_tool(tmp / "tools", version)
        run = Run(tools, tmp / "asked.jsonl")
        rules = write_rules(tmp / "rules" / "rules.tsv")
        base = ["--sample", CASE, "--table", "repeats", "--assets", assets,
                "--flanking", FLANK, "--rules", rules]
        sources = ["--source", f"repeats_one={one}", "--source", f"repeats_two={two}"]
        alignments = []
        for kind, (bam, fasta, label) in reads.items():
            alignments += ["--alignment", f"{kind}={bam},{fasta},{label}"]
        everything = set(ORDER)

        # ---- 1, 3-8: every row ------------------------------------------------
        out = tmp / "all"
        done, asked = run(*base, *sources, *alignments, "--max-rows", 0, "--out-dir", out)
        check("1 the script runs", done.returncode == 0, done.stderr[-500:])
        index_path = out / f"{CASE}.repeats.pages.tsv"
        header, lines = read_rows(index_path) if index_path.is_file() else ([], [])
        check("8 the index has the columns the builder reads",
              tuple(header) == igv_table_pages.INDEX_COLUMNS == ("file", "row", "page"))
        check("8 the index: each row with a position, counted in its own file, and its page",
              lines == expected_index(one, two, everything - {"R5"}), str(lines))
        check("3 a row without a position has no line of the index",
              [one.name, "5"] not in [ln[:2] for ln in lines] and len(lines) == 8)
        check("4 a row of the file without the first position column is placed by the next",
              [two.name, "1", f"{CASE}.repeats.repeats_two.w01.html"] in lines)
        pages = sorted(p.name for p in out.glob("*.html"))
        check("5 one page per window: four of the first kind, one of the second",
              pages == [f"{CASE}.repeats.repeats_one.w0{n}.html" for n in (1, 2, 3, 4)]
              + [f"{CASE}.repeats.repeats_two.w01.html"], str(pages))
        by_page = {Path(a["output"]).name: a for a in asked}
        first = by_page.get(f"{CASE}.repeats.repeats_one.w01.html", {})
        check("5 rows within twice the flank of the one before share a page",
              first.get("site_lines", [[], []])[1:]
              == [["ctgA", "999", "2100", "3", "1000", "2100", LABELS["repeats_one"]]],
              str(first.get("site_lines")))
        second = by_page.get(f"{CASE}.repeats.repeats_one.w02.html", {})
        check("5 a row one base further is a page of its own",
              second.get("site_lines", [[], []])[1:]
              == [["ctgA", "2700", "2701", "1", "2701", "2701", LABELS["repeats_one"]]],
              str(second.get("site_lines")))
        other = by_page.get(f"{CASE}.repeats.repeats_two.w01.html", {})
        check("6 rows of another kind beside them are on a page of their own",
              other.get("site_lines", [[], []])[1:]
              == [["ctgA", "1099", "1300", "2", "1100", "1300", LABELS["repeats_two"]]],
              str(other.get("site_lines")))
        check("6 each kind is drawn on its own reads and reference",
              all(a["tracks"] == str(reads["repeats_one"][0]) and a["fasta"] == str(reads["repeats_one"][1])
                  for name, a in by_page.items() if ".repeats_one." in name)
              and other.get("tracks") == str(reads["repeats_two"][0])
              and other.get("fasta") == str(reads["repeats_two"][1]) and len(asked) == 5)
        check("7 the tool is asked for the window with the flank, by the columns of the sites file",
              all(a["flanking"] == str(FLANK) and a["sequence"] == "1" and a["begin"] == "2"
                  and a["end"] == "3" and a["site_lines"][0][:3] == ["CHROM", "START", "END"]
                  for a in asked))
        check("7 the title of a page says the window and its rows",
              first.get("title", "").startswith(f"{CASE} repeats ctgA:1000-2100 (3 rows)")
              and second.get("title", "").startswith(f"{CASE} repeats ctgA:2701-2701 (1 row)"))

        # ---- 18: how a page is finished ---------------------------------------
        check("18 the title of a page names the reference of its kind",
              first.get("title") == f"{CASE} repeats ctgA:1000-2100 (3 rows) "
                                    f"[{LABELS['repeats_one']}]"
              and other.get("title", "").endswith(f"[{LABELS['repeats_two']}]"),
              str(first.get("title")))
        check("18 and so does the table of the page, in a column of its own",
              first.get("site_lines", [[]])[0] == ["CHROM", "START", "END", "ROWS", "FIRST",
                                                    "LAST", "REFERENCE"])
        made = (out / f"{CASE}.repeats.repeats_one.w01.html").read_text() \
            if (out / f"{CASE}.repeats.repeats_one.w01.html").is_file() else ""
        held, _where = igv_page_parts.sessions(made) if made else ({}, None)
        session = held.get("0", {})
        check("18 the page opens with the bases of the rules row on each side of its window",
              session.get("locus") == f"ctgA:{1000 - OPEN}-{2100 + OPEN}", str(session.get("locus")))
        check("18 its alignment track shows the soft-clipped bases",
              [t.get("showSoftClips") for t in session.get("tracks", [])] == [True])
        headers = igv_page_parts.alignment_headers(made) if made else []
        kinds = sorted({line[:3] for _s, _t, text in headers for line in text.split("\n") if line})
        check("18 the header of the reads it packs keeps its own lines and loses the "
              "program line and the comment line", kinds == ["@HD", "@SQ"], str(kinds))
        check("18 so no path the program line named is left in the page",
              made != "" and all("/made_up_root/" not in part
                                 for _what, part in igv_page_parts.texts(made)))
        check("18 the page opens at the place a link names, with the same number of bases",
              igv_page_parts.OPEN_AT_MARK in made and f"var flank = {OPEN};" in made)
        check("18 every page of the run is finished",
              all(igv_page_parts.OPEN_AT_MARK in p.read_text() for p in out.glob("*.html")))
        check("18 the script says with how many bases a page opens and what it dropped",
              f"each opens with {OPEN} bases on each side ({OPEN_RULE}); 10 program or "
              f"comment line(s) dropped" in done.stderr, done.stderr[:400])
        check("1 the script says what it chose",
              f"igv_table_pages: {CASE}, table repeats: 9 row(s), 3 in the starting view, "
              f"6 more by 1 row(s) of report_page_rules.tsv; "
              f"9 chosen (3 of the starting view; limit none), 8 with a position; "
              f"5 page(s), "
              in done.stderr, done.stderr[:300])
        check("1 nothing but the pages and the index is written",
              sorted(p.name for p in out.iterdir()) == sorted(pages + [index_path.name]))

        # ---- 1, 2: the limit --------------------------------------------------
        for limit in (1, 2, 3, 5, 8, 9, 50):
            out = tmp / f"limit_{limit}"
            done, asked = run(*base, *sources, *alignments, "--max-rows", limit, "--out-dir", out)
            chosen = set(ORDER[:limit])
            _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
            check(f"2 a limit of {limit}: the first {min(limit, 9)} row(s), starting view first",
                  done.returncode == 0 and lines == expected_index(one, two, chosen - {"R5"}),
                  f"{done.stderr[-200:]} {lines}")
            check(f"2 a limit of {limit}: said so",
                  f"{min(limit, 9)} chosen ({min(limit, IN_VIEW)} of the starting view; "
                  f"limit {limit})" in done.stderr, done.stderr[:300])
        out = tmp / "limit_3"
        check("1 with a limit of the starting view's size, exactly its rows are drawn",
              sorted(p.name for p in out.glob("*.html"))
              == [f"{CASE}.repeats.repeats_one.w01.html", f"{CASE}.repeats.repeats_one.w02.html",
                  f"{CASE}.repeats.repeats_two.w01.html"])

        # ---- 2: the page rules ------------------------------------------------
        def other_assets(name, rules):
            return ["--sample", CASE, "--table", "repeats", "--assets",
                    write_assets(tmp / name, rules), "--flanking", FLANK,
                    "--rules", write_rules(tmp / "rules" / "rules.tsv")]

        no_rule = other_assets("assets_no_rule", (("pair", "name = Q1", "Another table's row."),))
        out = tmp / "view"
        done, asked = run(*no_rule, *sources, *alignments, "--max-rows", 0, "--out-dir", out)
        _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
        check("2 no rule for the table: the rows of the starting view, and no other",
              done.returncode == 0 and lines == expected_index(one, two, set(ORDER[:IN_VIEW])),
              f"{done.stderr[-200:]} {lines}")
        check("2 no rule for the table: said so",
              "9 row(s), 3 in the starting view, 0 more by 0 row(s) of report_page_rules.tsv; "
              "3 chosen (3 of the starting view; limit none), 3 with a position; 3 page(s), "
              in done.stderr, done.stderr[:300])
        out = tmp / "view_2"
        done, asked = run(*no_rule, *sources, *alignments, "--max-rows", 2, "--out-dir", out)
        _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
        check("2 no rule, under a limit: the first rows of the starting view",
              done.returncode == 0 and lines == expected_index(one, two, set(ORDER[:2])), str(lines))
        low = write_tsv(tmp / "low" / one.name, ONE_HEADER, [r for r in ONE if r[4] == "low"])
        out = tmp / "view_none"
        done, asked = run(*no_rule, "--source", f"repeats_one={low}", *alignments,
                          "--out-dir", out, path=tmp / "nothing_here")
        check("2 no rule, no row in the starting view: an index of its header only, exit 0",
              done.returncode == 0
              and (out / f"{CASE}.repeats.pages.tsv").read_text() == "file\trow\tpage\n"
              and "5 row(s), 0 in the starting view, 0 more" in done.stderr and asked == [],
              done.stderr[-300:])
        # reads of 6 and more: R1 9 and S1 8 (both of the starting view), R4 7, R7 6
        some = other_assets("assets_some", (("repeats", "reads >= 6", "Rows with many reads."),))
        out = tmp / "some"
        done, asked = run(*some, *sources, *alignments, "--max-rows", 0, "--out-dir", out)
        _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
        check("2 a rule adds its rows to the starting view, and no other row gets a page",
              done.returncode == 0
              and lines == expected_index(one, two, set(ORDER[:IN_VIEW]) | {"R4", "R7"}),
              f"{done.stderr[-200:]} {lines}")
        check("2 a rule: a row it names that is in the starting view is not counted twice",
              "3 in the starting view, 2 more by 1 row(s) of report_page_rules.tsv; 5 chosen "
              "(3 of the starting view; limit none), 5 with a position" in done.stderr,
              done.stderr[:300])
        out = tmp / "some_4"
        done, asked = run(*some, *sources, *alignments, "--max-rows", 4, "--out-dir", out)
        _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
        check("2 a rule under a limit: the starting view first, then its rows in the same order",
              done.returncode == 0
              and lines == expected_index(one, two, set(ORDER[:IN_VIEW]) | {"R4"}), str(lines))
        two_rules = other_assets("assets_two_rules", (
            ("repeats", "reads >= 7", "Rows with many reads."),
            ("repeats", "name = R2 | R5", "Two rows by name.")))
        out = tmp / "two_rules"
        done, asked = run(*two_rules, *sources, *alignments, "--max-rows", 0, "--out-dir", out)
        _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
        check("2 two rules for a table add up; a row they name without a position has no page",
              done.returncode == 0
              and lines == expected_index(one, two, set(ORDER[:IN_VIEW]) | {"R4", "R2"})
              and "3 more by 2 row(s) of report_page_rules.tsv; 6 chosen" in done.stderr
              and "5 with a position" in done.stderr, f"{done.stderr[-300:]} {lines}")
        check("2 there is no option that draws every row",
              "--rows" not in SCRIPT.read_text())

        # ---- 9: --dry-run -----------------------------------------------------
        out = tmp / "dry"
        done, asked = run(*base, *sources, *alignments, "--max-rows", 0, "--dry-run",
                          "--out-dir", out, path=tmp / "nothing_here")
        _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
        check("9 --dry-run writes the same index",
              done.returncode == 0 and lines == expected_index(one, two, everything - {"R5"}),
              done.stderr[-300:])
        check("9 --dry-run draws no page and does not call the tool",
              not list(out.glob("*.html")) and asked == [] and "5 page(s), 0 bytes" in done.stderr)

        # ---- 10: nothing to draw ----------------------------------------------
        out = tmp / "no_file"
        done, asked = run(*base, *alignments, "--out-dir", out, path=tmp / "nothing_here")
        check("10 no file: an index of its header only, exit 0",
              done.returncode == 0
              and (out / f"{CASE}.repeats.pages.tsv").read_text() == "file\trow\tpage\n"
              and "0 row(s)" in done.stderr and "0 page(s)" in done.stderr, done.stderr[-300:])
        empty_one = write_tsv(tmp / "empty" / one.name, ONE_HEADER, [])
        empty_two = write_tsv(tmp / "empty" / two.name, TWO_HEADER, [])
        out = tmp / "no_rows"
        done, asked = run(*base, "--source", f"repeats_one={empty_one}",
                          "--source", f"repeats_two={empty_two}", *alignments,
                          "--out-dir", out, path=tmp / "nothing_here")
        check("10 files without rows: an index of its header only, exit 0, the tool not needed",
              done.returncode == 0
              and (out / f"{CASE}.repeats.pages.tsv").read_text() == "file\trow\tpage\n"
              and asked == [], done.stderr[-300:])
        out = tmp / "one_kind"
        done, asked = run(*base, "--source", f"repeats_two={two}",
                          "--alignment", "repeats_two={},{},{}".format(*reads["repeats_two"]),
                          "--max-rows", 0, "--out-dir", out)
        _h, lines = read_rows(out / f"{CASE}.repeats.pages.tsv") if done.returncode == 0 else ([], [])
        check("10 files of one kind only: its rows are drawn, the other kind needs no reads",
              done.returncode == 0 and lines == expected_index(one, two, {"S1", "S2"}),
              done.stderr[-300:])

        # ---- 11: what is refused ----------------------------------------------
        plain = write_tsv(tmp / "run" / "made" / f"{CASE}.plain.tsv", ["name"], [["P1"]])
        pair = write_tsv(tmp / "run" / "made" / f"{CASE}.pair.tsv",
                         ["name", "chrom", "start", "end"], [["Q1", "ctgA", "10", "900"]])
        bam, fasta, label = reads["repeats_one"]
        second_reads = "repeats_two={},{},{}".format(*reads["repeats_two"])
        without = [a for a in base if a is not rules and a != "--rules"]
        refused = [
            ("a table the report lacks",
             ["--sample", CASE, "--table", "nowhere", "--assets", assets, "--rules", rules,
              *sources, *alignments],
             "no table nowhere in report_tables.tsv", {}),
            ("a table without pages",
             ["--sample", CASE, "--table", "plain", "--assets", assets, "--rules", rules,
              "--source", f"plain_table={plain}",
              "--alignment", f"plain_table={bam},{fasta},{label}"],
             "table plain has no pages", {}),
            ("a table with two link columns",
             ["--sample", CASE, "--table", "pair", "--assets", assets, "--rules", rules,
              "--source", f"pair_table={pair}",
              "--alignment", f"pair_table={bam},{fasta},{label}"],
             "table pair: 2 link columns for igv/pair", {}),
            ("reads without the name of their reference",
             [*base, *sources, "--alignment", f"repeats_one={bam},{fasta}",
              "--alignment", second_reads],
             "--alignment repeats_one: BAM,FASTA,REFERENCE, two files and the name", {}),
            ("a rules table that is not there",
             [*without, "--rules", tmp / "no_rules.tsv", *sources, *alignments],
             "evidence rules not found", {}),
            ("a rules table without the row",
             [*without, "--rules", write_rules(tmp / "rules_none" / "rules.tsv", None),
              *sources, *alignments],
             f"no rule '{OPEN_RULE}'", {}),
            ("a rules row that asks for more bases than a page holds",
             [*without, "--rules", write_rules(tmp / "rules_wide" / "rules.tsv", 151),
              *sources, *alignments],
             f"{OPEN_RULE} is 151 bases on each side; a page holds 150 (--flanking 300)", {}),
            ("a kind the table does not read",
             [*base, "--source", f"plain_table={plain}", *alignments],
             "--source: plain_table is not a kind of table repeats", {}),
            ("a kind without reads",
             [*base, *sources, "--alignment", f"repeats_one={bam},{fasta},{label}"],
             "no --alignment for the kind repeats_two", {}),
            ("reads that are not there",
             [*base, *sources, "--alignment", f"repeats_one={tmp / 'no.bam'},{fasta},{label}",
              "--alignment", second_reads],
             "--alignment repeats_one: BAM,FASTA,REFERENCE, two files and the name", {}),
            ("reads without a reference",
             [*base, *sources, "--alignment", f"repeats_one={bam}",
              "--alignment", second_reads],
             "--alignment repeats_one: BAM,FASTA,REFERENCE, two files and the name", {}),
            ("a file that is not there",
             [*base, "--source", f"repeats_one={tmp / 'no.tsv'}", *alignments],
             "--source: not a file", {}),
            ("a source without its kind",
             [*base, "--source", str(one), *alignments], "--source: KIND=...", {}),
            ("the drawing tool not on the path",
             [*base, *sources, *alignments], "create_report is not on the path",
             {"path": tmp / "nothing_here"}),
            ("the drawing tool failing",
             [*base, *sources, *alignments],
             f"create_report failed for {CASE}.repeats.repeats_one.w01.html", {"fail": True}),
            ("page rules that are not there",
             [*other_assets("assets_r0", None), *sources, *alignments],
             "asset table not found", {}),
            ("a page rule for a table the report lacks",
             [*other_assets("assets_r1", (("nowhere", "name = R1", "Nowhere."),)),
              *sources, *alignments],
             "report_page_rules.tsv, row 1: no table nowhere in report_tables.tsv", {}),
            ("a page rule for a table without pages",
             [*other_assets("assets_r2", (("plain", "name = P1", "No pages."),)),
              *sources, *alignments],
             "report_page_rules.tsv, row 1: table plain has no pages", {}),
            ("a page rule that is no condition",
             [*other_assets("assets_r3", (("repeats", "none", "Nothing."),)),
              *sources, *alignments],
             "report_page_rules.tsv, row 1: a condition, not 'none'", {}),
            ("a page rule that is not read",
             [*other_assets("assets_r4", (("repeats", "reads above six", "Not a condition."),)),
              *sources, *alignments],
             "report_page_rules.tsv, row 1, rows: not a condition", {}),
            ("a page rule on a column the sources lack",
             [*other_assets("assets_r5", (("repeats", "colour = red", "No such column."),)),
              *sources, *alignments],
             "column of a row of report_page_rules.tsv not in the sources: colour", {}),
        ]
        for number, (what, args, says, how) in enumerate(refused):
            out = tmp / f"refused_{number}"
            done, _asked = run(*args, "--out-dir", out, **how)
            check(f"11 {what}: exit 1, and says so",
                  done.returncode == 1 and says in done.stderr, f"exit {done.returncode} {done.stderr[-300:]}")
            check(f"11 {what}: no index is written",
                  not list(out.glob("*.pages.tsv")) if out.exists() else True)

        # ---- 12: with the builder ---------------------------------------------
        out = tmp / "run" / "pages" / CASE / "repeats"
        done, _asked = run(*base, *sources, *alignments, "--max-rows", 5, "--out-dir", out)
        check("12 (the pages of the first five rows are drawn)", done.returncode == 0,
              done.stderr[-300:])
        inputs = tmp / "inputs.tsv"
        write_tsv(inputs, ["kind", "path"],
                  [["repeats_one", one], ["repeats_two", two]]
                  + [["repeat_pages", p] for p in sorted(out.iterdir())])
        report = tmp / "report"
        common = ["--inputs", inputs, "--assets", assets, "--vendor", VENDOR]
        done = subprocess.run([sys.executable, str(BUILDER / "build_report.py"), "--case", CASE,
                               "--panel", "made_up_panel", "--outdir", str(report)]
                              + [str(a) for a in common], capture_output=True, text=True)
        check("12 the report builds from these pages and this index", done.returncode == 0,
              done.stderr[-500:])
        done = subprocess.run([sys.executable, str(BUILDER / "check_report.py"), "--report",
                               str(report), "--case", CASE] + [str(a) for a in common],
                              capture_output=True, text=True)
        check("12 and passes its check: the pages it holds were finished",
              done.returncode == 0 and "check_report: passed" in done.stdout,
              done.stdout[-500:])
        if done.returncode == 0:
            manifest = final_report.read_manifest(report)
            entry = next(t for t in manifest["tables"] if t["id"] == "repeats")
            check("12 the report holds the pages that were drawn",
                  entry["pages"]["count"] == 5
                  and sorted(entry["pages"]["names"]) == sorted(p.name for p in out.glob("*.html")),
                  str(entry["pages"]))
            built = column_store.read_columns(report / "data", "repeats", entry["files"],
                                              entry["rows"], ["name", "page"])
            cells = dict(zip(built["name"], built["page"]))
            want = {name: NO_PAGE for name in everything}
            for file, row, page in expected_index(one, two, set(ORDER[:5])):
                rows = ONE if file == one.name else TWO
                want[rows[int(row) - 1][0]] = page
            check("12 each row links to the page of the index, or reads that no page was drawn",
                  cells == want, str(cells))

        # ---- 13: the script of the step ---------------------------------------
        task = tmp / "task"
        for folder in ("tandem", "intragenic", "report_assets", "t2t_ref", "hg38_ref",
                       "page_rules"):
            (task / folder).mkdir(parents=True)
        os.symlink(REPO / "assets" / "al_evidence_rules.tsv", task / "page_rules" / "rules.tsv")
        for table in sorted((REPO / "assets").glob("report_*.tsv")):
            os.symlink(table, task / "report_assets" / table.name)
        os.symlink(BUILDER, task / "report_builder")
        for name in ("t2t.bam", "hg38.bam"):
            (task / name).write_text("made up\n")
        (task / "t2t_ref" / "t2t.fa").write_text(">ctgA\nACGT\n")
        (task / "hg38_ref" / "hg38.fa").write_text(">ctgA\nACGT\n")
        cfg = report_config.ReportConfig(REPO / "assets")
        spec = next(t for t in cfg.tables if t["id"] == "duplications")
        link = next(c["link"] for c in cfg.columns["duplications"] if c["link"])
        view = spec["default_filters"]
        column, test = next(iter(view.items())) if len(view) == 1 else ("", {})
        kept = test["values"][0] if test.get("kind") == "in" else ""
        check("13 (the starting view of the repository's table is one column with a value to keep)",
              bool(column) and bool(kept), str(view))
        sorts = [s["column"] for s in spec["default_sort"]]
        rules = igv_table_pages.page_rules(REPO / "assets", report_config, cfg).get("duplications", [])
        # Each page rule of the repository is one column with a value to
        # keep. The first is tried here; the columns of the others are in the
        # tables and name no row.
        simple = bool(rules) and all(len(r) == 1 and next(iter(r.values())).get("kind") == "in"
                                     for r in rules)
        rule_column, rule_test = next(iter(rules[0].items())) if simple else ("", {})
        named = rule_test["values"][0] if rule_test.get("kind") == "in" else ""
        others = [next(iter(r)) for r in rules[1:]] if simple else []
        check("13 (each page rule of the repository's table is one column with a value to keep)",
              bool(rule_column) and bool(named)
              and len({column, *sorts, rule_column, *others}) == 2 + len(sorts) + len(others),
              str(rules))
        rest = ["another"] * len(others)
        tandem_cols = [link["chromosome"], link["positions"][0], column] + sorts + [rule_column] \
            + others
        tandem = write_tsv(task / "tandem" / f"{CASE}.SET1.tandem_dup.tsv", tandem_cols, [
            ["ctgB", "40060", kept, "10", "not applicable", named] + rest,
            ["ctgB", "40000", "another", "4", "not applicable", named] + rest,
            ["ctgB", "90000", "another", "3", "not applicable", "another"] + rest,
            ["ctgB", "20000", "another", "2", "not applicable", "another"] + rest])
        intra_cols = [link["chromosome"], link["positions"][1], column] + sorts + [rule_column] \
            + others
        intra = write_tsv(task / "intragenic" / f"{CASE}.SET2.intragenic_dup.tsv", intra_cols, [
            ["ctgC", "30000", kept, "not applicable", "6", "another"] + rest,
            ["ctgC", "10000", "another", "not applicable", "2", named] + rest,
            ["ctgC", "20000", "another", "not applicable", "2", "another"] + rest])
        script = task_script({"meta.id": CASE, "builder": "report_builder",
                              "hg38_bam": "hg38.bam", "hg38_fasta": "hg38_ref/hg38.fa",
                              "t2t_bam": "t2t.bam", "t2t_fasta": "t2t_ref/t2t.fa",
                              "flanking": "5000", "max_rows": "200",
                              "rules": "page_rules/rules.tsv",
                              "hg38_label": "made-up reference H",
                              "t2t_label": "made-up reference T",
                              "own_tables": "# every table of the report is the shared one",
                              "task.process": "IGV_DUPLICATION_PAGES"})
        (task / ".command.sh").write_text("#!/bin/bash\n" + script)
        log = tmp / "asked_step.jsonl"
        log.write_text("")
        env = dict(os.environ, MADE_UP_LOG=str(log))
        env["PATH"] = os.pathsep.join([str(tools), str(Path(sys.executable).parent),
                                       str(REPO / "bin"), env.get("PATH", "")])
        done = subprocess.run(["bash", ".command.sh"], cwd=task, env=env,
                              capture_output=True, text=True)
        check("13 the script of the step runs on the repository's asset tables",
              done.returncode == 0, (done.stdout + done.stderr)[-700:])
        folder = task / CASE / "duplications"
        _h, lines = read_rows(folder / f"{CASE}.duplications.pages.tsv") \
            if (folder / f"{CASE}.duplications.pages.tsv").is_file() else ([], [])
        stem = f"{CASE}.duplications"
        check("13 the index: the rows of the starting view and the rows the page rule names, of "
              "both callers, each caller's pages numbered on their own; no other row",
              lines == [[tandem.name, "1", f"{stem}.tandem_duplications.w01.html"],
                        [tandem.name, "2", f"{stem}.tandem_duplications.w01.html"],
                        [intra.name, "1", f"{stem}.intragenic_duplications.w02.html"],
                        [intra.name, "2", f"{stem}.intragenic_duplications.w01.html"]], str(lines))
        asked = {Path(a["output"]).name: a for a in map(json.loads, log.read_text().splitlines())}
        check("13 the tandem rows are drawn on the hg38 reads, the intragenic rows on the T2T reads",
              len(asked) == 3
              and all(a["tracks"] == "hg38.bam" and a["fasta"] == "hg38_ref/hg38.fa"
                      for name, a in asked.items() if ".tandem_duplications." in name)
              and all(a["tracks"] == "t2t.bam" and a["fasta"] == "t2t_ref/t2t.fa"
                      for name, a in asked.items() if ".intragenic_duplications." in name),
              str(sorted(asked)))
        check("13 each page names the reference of its reads",
              len(asked) == 3
              and all(a["title"].endswith("[made-up reference H]")
                      for name, a in asked.items() if ".tandem_duplications." in name)
              and all(a["title"].endswith("[made-up reference T]")
                      for name, a in asked.items() if ".intragenic_duplications." in name),
              str([a.get("title") for a in asked.values()]))
        opened = set()
        for name in asked:
            held, _where = igv_page_parts.sessions((folder / name).read_text()) \
                if (folder / name).is_file() else ({}, None)
            first, last = (int(n) for n in asked[name]["site_lines"][1][4:6])
            opened.add(held.get("0", {}).get("locus")
                       == f"{asked[name]['site_lines'][1][0]}:{first - 1000}-{last + 1000}")
        check("13 each page opens with the bases of the repository's rules row on each side",
              opened == {True}, str(opened))
        check("13 nothing else is in the folder the step gives out",
              sorted(p.name for p in folder.iterdir()) == sorted(list(asked) + [f"{stem}.pages.tsv"])
              if folder.is_dir() else False)
        versions = (task / "versions.yml").read_text() if (task / "versions.yml").is_file() else ""
        check("13 its versions: the script and the drawing tool",
              versions.startswith('"IGV_DUPLICATION_PAGES":\n')
              and re.search(r"^    igv_table_pages\.py: \d+\.\d+\.\d+$", versions, re.M) is not None
              and "    igv_reports: 0.0.0-made-up\n" in versions, versions)
        check("13 nothing was written into the builder's folder by the step",
              "export PYTHONDONTWRITEBYTECODE=1" in script)

    # ---- 14: the module -------------------------------------------------------
    module = MODULE.read_text()
    cfg = report_config.ReportConfig(REPO / "assets")
    spec = next(t for t in cfg.tables if t["id"] == "duplications")
    links = [c for c in cfg.columns["duplications"] if c["link"]]
    check("14 the repository's table of duplications has pages and one link column",
          bool(spec["pages"]) and len(links) == 1
          and links[0]["link"]["folder"] == spec["pages"][0])
    named = set(re.findall(r"--source ([a-z_]+)=", module))
    check("14 the module hands in the kinds the table reads, and no other",
          named == set(spec["kinds"]), str(sorted(named)))
    check("14 each caller's rows on the reads the caller read, with the name of their reference",
          '--alignment "tandem_duplications=${hg38_bam},${hg38_fasta},${hg38_label}"' in module
          and '--alignment "intragenic_duplications=${t2t_bam},${t2t_fasta},${t2t_label}"' in module)
    check("14 the names of the references are parameters, set beside the references",
          "def t2t_label  = params.reference_label_t2t  ?: 'reference not stated'" in module
          and "def hg38_label = params.reference_label_hg38 ?: 'reference not stated'" in module
          and re.search(r"^\s*reference_label_t2t\s*=\s*'[^']+'", (REPO / "nextflow.config").read_text(),
                        re.M) is not None
          and re.search(r"^\s*reference_label_hg38\s*=\s*'[^']+'", (REPO / "nextflow.config").read_text(),
                        re.M) is not None)
    check("14 the rules table of the panel is an input of the step, in a folder of its own",
          "path(rules, stageAs: 'page_rules/*')" in module and "--rules    ${rules}" in module)
    check("14 the script names the scripts its command imports",
          "igv_page_parts.py and evidence_rules.py" in module)
    check("14 the limit and the flank are those of the junction pages",
          "def flanking = params.igv_flanking   ?: 5000" in module
          and "def max_rows = params.igv_max_events ?: 200" in module
          and "--flanking ${flanking}" in module and "--max-rows ${max_rows}" in module)
    config = (REPO / "nextflow.config").read_text()
    check("14 which rows: the page rules of the asset tables; no parameter chooses them",
          "--rows" not in module and "igv_duplication_rows" not in module
          and "igv_duplication_rows" not in config
          and "assets/report_page_rules.tsv" in module)
    check("14 the repository's page rules name columns the table of the report lists: the rows "
          "inside the gene they are named for, and the rows of high confidence",
          all(any(c["column"] == name for c in cfg.columns["duplications"])
              for name in ("inside_named_gene", "confidence"))
          and igv_table_pages.page_rules(REPO / "assets", report_config, cfg).get("duplications")
          == [{"inside_named_gene": {"kind": "in", "values": ["yes"]}},
              {"confidence": {"kind": "in", "values": ["high"]}}])
    check("14 the builder's folder and the asset tables are inputs of the step",
          "    path  builder\n" in module
          and "    path  asset_tables, stageAs: 'report_assets/*'\n" in module
          and "--builder  ${builder}" in module and "--assets   report_assets" in module)
    check("14 the outputs: the folder of pages with its index, the versions",
          'tuple val(meta), path("${meta.id}/duplications/*"), emit: pages' in module
          and 'path "versions.yml",                                emit: versions, topic: versions'
          in module)
    stub = module.split("    stub:\n", 1)[1]
    check("14 the stub writes an index of its header only and draws nothing",
          "printf 'file\\\\trow\\\\tpage\\\\n' > ${meta.id}/duplications/${meta.id}.duplications.pages.tsv"
          in stub and "igv_table_pages.py" not in stub and "versions.yml" in stub, stub[:300])
    check("14 the step fails when the script fails", "set -euo pipefail" in module)

    # ---- 15: the workflow -----------------------------------------------------
    workflow = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("15 the workflow includes the step",
          "include { IGV_DUPLICATION_PAGES } from '../modules/local/igv_duplication_pages.nf'"
          in workflow)
    check("15 a sample of the step does not get the single page of all duplications",
          '(dup && !hasCaseReport(meta)) ? dup : [file("${projectDir}/assets/NO_FILE")]'
          in workflow)
    block = workflow.split("igv_duplication_pages_v1", 1)[1].split("case_report_v1", 1)[0] \
        if "igv_duplication_pages_v1" in workflow else ""
    places = [workflow.find(part) for part in (
        "if (!params.skip_igv && !params.skip_t2t_track && !params.skip_hg38_track) {",
        "igv_duplication_pages_v1", "// 4b. case_report_v1")]
    check("15 the step is one of the steps that draw IGV pages: no pages wanted, no step",
          -1 not in places and places == sorted(places), str(places))
    check("15 the step runs for a sample whose panel block says case_report",
          ".filter { row -> hasCaseReport(row[0]) }" in block
          and "if (!params.skip_focal_dup && !params.skip_case_report) {" in block)
    check("15 the tables of a sample are sorted by name before they reach the step",
          block.count(".sort { one -> one.name }") == 2, block[:600])
    check("15 a sample without a table of duplications still reaches the step",
          block.count("by: 0, remainder: true)") == 2 and "(tandem     ?: [])" in block
          and "(intragenic ?: [])" in block)
    check("15 the step gets the rules table of the sample's panel",
          "params.panels[meta.panel]?.evidence_rules" in block
          and "file(params.panels[meta.panel].evidence_rules, checkIfExists: true)" in block)
    check("15 the snapshot step gets it for a sample that gets the report, and the "
          "placeholder otherwise",
          "(hasCaseReport(meta) && params.panels[meta.panel]?.evidence_rules)" in workflow)
    snapshots = (REPO / "modules" / "local" / "igv_snapshots.nf").read_text()
    check("15 the snapshot step finishes its pages only with the rules table",
          "path(page_rules, stageAs: 'page_rules/*')" in snapshots
          and "def for_report   = page_rules.toString().tokenize('/').last() != 'NO_FILE'" in snapshots
          and snapshots.count("${t2t_finish}") == 1 and snapshots.count("${hg38_finish}") == 2
          and "igv_page_parts.py and reads the rules table with evidence_rules.py" in snapshots)
    check("15 the step gets the builder's folder and the asset tables of the report",
          'file("${projectDir}/bin/report_builder", checkIfExists: true)' in block
          and "report_asset_tables" in block)
    listed = re.search(r"def report_asset_tables = \[([^\]]*)\]", workflow)
    check("15 the page rules are among the asset tables the workflow hands over",
          listed is not None and "'page_rules'" in listed.group(1), str(listed))
    kinds = workflow.split("def report_kinds = [", 1)[1].split("\n        ]", 1)[0] \
        if "def report_kinds = [" in workflow else ""
    check("15 its pages reach the report as the kind the table reads",
          re.search(r"igv_duplication_pages\s*:[^,]*IGV_DUPLICATION_PAGES\.out\.pages,", kinds,
                    re.S) is not None and spec["pages"][1] == "igv_duplication_pages", kinds[-300:])
    check("15 and only where the step ran",
          "(params.skip_igv || params.skip_focal_dup)" in kinds)

    # ---- 16: published --------------------------------------------------------
    modules = (REPO / "conf" / "modules.config").read_text()
    entry = modules.split("withName: IGV_DUPLICATION_PAGES {", 1)
    entry = "}\n".join(entry[1].split("}\n", 2)[:2]) if len(entry) > 1 else ""
    check("16 the pages are published under igv_pages/, and written over on a resumed run",
          'path: { "${params.outdir}/igv_pages" }' in entry and "overwrite: true" in entry
          and "fn == 'versions.yml' ? null : fn" in entry, entry[:300])
    row = cfg.inputs.get("igv_duplication_pages", {})
    check("16 the inputs table lists the pages with their step",
          row.get("path") == "igv_pages/{id}/duplications/*"
          and row.get("step") == "IGV_DUPLICATION_PAGES", str(row)[:200])
    row = cfg.inputs.get("igv_duplication_single_page", {})
    check("16 and the single page of a sample without the report",
          row.get("path") == "igv/{id}/focal_dup/*.html" and row.get("step") == "IGV_SNAPSHOTS",
          str(row)[:200])

    # ---- 17: a folder given out as a whole ---------------------------------------
    # A step that gives out a folder named for the sample publishes that folder as
    # a whole, and with overwrite the folder is replaced. A file another step
    # publishes into it is then there or not by which step finished first.
    roots = publish_roots(modules)
    whole, inside = {}, {}
    for path in sorted((REPO / "modules" / "local").glob("*.nf")):
        text = path.read_text()
        for name, body in re.findall(r"^process (\w+) \{\n(.*?)^\}", text, re.S | re.M):
            outputs = body.split("output:", 1)[1].split("script:", 1)[0] if "output:" in body else ""
            own = re.search(r'publishDir\s+path:\s*\{\s*"\$\{params\.outdir\}/([^"]*)"', body)
            root = own.group(1) if own else roots.get(name)
            if root is None:
                continue
            if re.search(r'path\("\$\{meta\.id\}"\)', outputs):
                whole.setdefault(root, []).append(name)
            if re.search(r'path\("\$\{meta\.id\}/', outputs):
                inside.setdefault(root, []).append(name)
    check("17 (the test finds the steps that give out the folder of a sample as a whole)",
          "IGV_SNAPSHOTS" in whole.get("igv", []) and "REPORT_CASE" in whole.get("report", []),
          str(whole))
    clashes = sorted((root, a, b) for root, names in whole.items() for a in names
                     for b in inside.get(root, []) if a != b)
    check("17 no step publishes into a folder that another step gives out as a whole",
          clashes == [], str(clashes))
    check("17 the pages of the duplications are not published where the snapshots are",
          roots.get("IGV_DUPLICATION_PAGES") == "igv_pages" and "igv_pages" not in whole)

    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
