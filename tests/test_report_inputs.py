#!/usr/bin/env python3
"""
test_report_inputs.py

Tests the table of the files a run publishes and the report of a case
reads (assets/report_inputs.tsv), the table of the tabs
(assets/report_tabs.tsv) and their reader (bin/report_inputs.py).

Every kind, step and path of the first part is made up.

The reader, on constructed tables
---------------------------------
  1. a table with comment lines                     rows in file order,
                                                    conditions and tabs read
  2. a cell that is empty or padded; a short row;   refused, with the line
     a wrong header; no row
  3. a kind twice; a path twice; a name that is     refused
     not a name
  4. a scope, a required or a use that is not       refused
     in the list
  5. a path that leaves the output folder; an       refused
     unknown placeholder; {id} in a run row; a
     sample row without {id}
  6. a step that is not a step name                 refused
  7. conditions                                     parameter on, parameter
                                                    off, key of the panel;
                                                    anything else refused
  8. the conditions that do not hold                in the words of the table
  9. a tab twice; a tab that is not in the table    refused
     of tabs
 10. the table of tabs                              in its order; a key or an
                                                    order twice is refused
 11. which published paths a row describes          * inside one name only;
                                                    a folder with all it
                                                    holds; the sample and the
                                                    panel written in
 12. the command                                    counts, exit 0; exit 1 on
                                                    a table that is refused
The reader of the publishing rules, on constructed text
-------------------------------------------------------
 13. folder, name pattern, switched off, the        read
     three forms of saveAs, a form it does not
     know; a step included under another name
The tables of the repository against the pipeline
-------------------------------------------------
 14. both tables                                    load; ten tabs
 15. a kind that is listed                          names the one tab that
                                                    lists files, and no kind
                                                    that is read names it
 16. every step a row names                         publishes: into the
                                                    folder of the row, under
                                                    a name of the row
 17. every step that publishes                      has a row
 18. the records Nextflow writes                    are those of
                                                    nextflow.config, each
                                                    with a row
 19. every parameter and panel key of a condition   is declared, and read by
                                                    the workflow
 20. a file with a fixed name                       is named by the module of
                                                    a step of its row

Usage
-----
    python3 tests/test_report_inputs.py
Exit status 0 when every check passes, 1 otherwise.
"""

import fnmatch
import itertools
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import report_inputs as ri  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
    else:
        FAILURES.append(f"{name}  {detail}".rstrip())


HEADER = "\t".join(ri.COLUMNS)
GOOD = [
    "# a table for the test",
    "",
    HEADER,
    "depth\tsample\tqc/{id}/{id}.depth.tsv\tSTEP_A\talways\tyes\ttable\tone,two\tdepth of a sample",
    "#",
    "# a second part",
    "pages\tsample\tpages/{id}/*.html\tSTEP_B|STEP_C\tnot skip_pages and panel page_rules and pages\tno\tpage\ttwo\tpages",
    "record\trun\tinfo/{panel}.record.txt\tNextflow\tnot skip_info\tyes\tlisted\tfiles\ta record",
    "folder\tsample\tout/{id}/\tSTEP_D\talways\tyes\tlisted\tfiles\ta folder",
]
TABS_GOOD = ["# tabs", "tab\torder\ttitle\tfirst\tempty",
             "two\t2\tSecond tab\tno\tNothing yet.",
             "one\t1\tFirst (tab)\tyes\tNothing yet.",
             "files\t3\tFiles\tno\tNothing yet."]


def write(folder, name, lines):
    path = Path(folder) / name
    path.write_text("\n".join(lines) + "\n")
    return str(path)


def refused(folder, lines, tabs=None, loader=None):
    """The message with which a table is refused, or None when it loads."""
    path = write(folder, "refused.tsv", lines)
    try:
        (loader or ri.load)(path, *([tabs] if loader is None else []))
    except ValueError as problem:
        return str(problem)
    return None


def changed(row_index, column, value, lines=None):
    """GOOD with one cell of one data row changed (rows counted from 0)."""
    lines = list(lines or GOOD)
    data = [i for i, line in enumerate(lines)
            if line and not line.startswith("#") and line != HEADER]
    cells = lines[data[row_index]].split("\t")
    cells[ri.COLUMNS.index(column)] = value
    lines[data[row_index]] = "\t".join(cells)
    return lines


# ---- the publishing rules of the pipeline ----------------------------------
def closing(text, start, opener, closer):
    """Index just past the bracket that closes the one at `start`."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == opener:
            depth += 1
        elif text[i] == closer:
            depth -= 1
            if depth == 0:
                return i + 1
    raise ValueError("bracket not closed")


def without_comments(text):
    return "\n".join(line for line in text.splitlines()
                     if not line.strip().startswith("//"))


def folder_of(text):
    """The folder of a publishing rule, in the words of the table."""
    found = re.search(r'"\$\{params\.outdir\}/?([^"]*)"', text)
    if not found:
        return None
    folder = found.group(1).replace("${meta.id}", ri.SAMPLE)
    return folder.replace("${panel}", ri.PANEL).strip("/")


def rule_of(entry):
    """A publishing rule: folder, pattern, saveAs form, switched off."""
    entry = without_comments(entry)
    rule = {"off": bool(re.search(r"\benabled\s*:\s*false\b", entry)),
            "folder": folder_of(entry), "pattern": None, "save": "none"}
    found = re.search(r"""\bpattern\s*:\s*(?:'([^']*)'|"([^"]*)")""", entry)
    if found:
        rule["pattern"] = found.group(1) or found.group(2)
    found = re.search(r"\bsaveAs\s*:\s*\{", entry)
    if found:
        body = entry[found.end():closing(entry, found.end() - 1, "{", "}") - 1]
        renamed = re.search(r"fn\.replace\('([^']*)',\s*'([^']*)'\)", body)
        if renamed:
            rule["save"] = ("renamed", renamed.group(1), renamed.group(2))
        elif re.search(r"tokenize\('/'\)(\.last\(\)|\[-1\])", body):
            rule["save"] = "base name"
        elif re.search(r"\?\s*\"\$\{fn - ending\}/\$\{fn\}\"\s*:\s*null\s*$", body.strip()):
            # into a folder with the name of the sample, for the endings listed
            rule["save"] = ("by sample", re.findall(r"'([^']+)'", re.search(r"\[([^\]]*)\]\.find", body).group(1)))
        elif re.search(r"\?\s*null\s*:\s*fn\s*$", body.strip()):
            rule["save"] = "kept or not"
        else:
            rule["save"] = "not read"
    return rule


def config_rules(text):
    """step -> rule, for every publishDir of a withName block."""
    rules = {}
    for m in re.finditer(r"withName:\s*('[^']+'|[A-Za-z0-9_]+)\s*\{", text):
        end = closing(text, m.end() - 1, "{", "}")
        block = text[m.end():end]
        for e in re.finditer(r"publishDir\s*=\s*\[", block):
            stop = closing(block, e.end() - 1, "[", "]")
            for step in m.group(1).strip("'").split("|"):
                rules[step] = rule_of(block[e.start():stop])
    return rules


def module_rules(modules):
    """step -> (rule of the module's own publishDir or None, module text)."""
    out = {}
    for path in sorted(modules.glob("*.nf")):
        text = path.read_text()
        for m in re.finditer(r"^process\s+([A-Z][A-Z0-9_]*)\s*\{", text, re.M):
            end = closing(text, m.end() - 1, "{", "}")
            body = without_comments(text[m.end():end])
            line = re.search(r"^\s*publishDir\s+(.*)$", body, re.M)
            out[m.group(1)] = (rule_of(line.group(1)) if line else None, body)
    return out


def other_names(flow):
    """name in the workflow -> process, for every include with "as"."""
    out = {}
    for inside in re.findall(r"include\s*\{([^}]*)\}", flow):
        for part in inside.split(";"):
            found = re.match(r"\s*([A-Z][A-Z0-9_]*)\s+as\s+([A-Z][A-Z0-9_]*)\s*$", part)
            if found:
                out[found.group(2)] = found.group(1)
    return out


def expand(pattern):
    """The alternatives of a name pattern with one {a,b} group."""
    found = re.search(r"\{([^{}]*,[^{}]*)\}", pattern)
    if not found:
        return [pattern]
    return [pattern[:found.start()] + part + pattern[found.end():]
            for part in found.group(1).split(",")]


def names_of(first):
    """Names that the first name of a row's path may stand for."""
    first = first.replace(ri.SAMPLE, "S1").replace(ri.PANEL, "P1")
    pieces = first.split("*")
    out = []
    for fill in itertools.product(("", "x"), repeat=len(pieces) - 1):
        name = pieces[0]
        for text, piece in zip(fill, pieces[1:]):
            name += text + piece
        out.append(name)
    return out


def publishes(rule, path):
    """'' when the rule can publish a file of the path, else the reason."""
    if rule["off"]:
        return "the rule is switched off"
    if rule["folder"] is None:
        return "the rule names no folder under the output folder"
    if rule["save"] == "not read":
        return "the test does not read this form of saveAs"
    folder = rule["folder"]
    if folder and not path.startswith(folder + "/"):
        return "the rule publishes into %s" % folder
    below = path[len(folder) + 1:] if folder else path
    if isinstance(rule["save"], tuple) and rule["save"][0] == "by sample":
        return "" if below in [f"{ri.SAMPLE}/{ri.SAMPLE}{ending}" for ending in rule["save"][1]] \
            else "no name of the row is published for the endings %s" % ", ".join(rule["save"][1])
    first = below.split("/")[0]
    if first == "":
        return "" if rule["pattern"] is None else "the rule publishes by name"
    if rule["pattern"] is None:
        return ""
    patterns = expand(rule["pattern"])
    if rule["save"] == "base name":
        patterns = [p.split("/")[-1] for p in patterns]
    for name in names_of(first):
        if isinstance(rule["save"], tuple):
            name = name.replace(rule["save"][2], rule["save"][1])
        if any(fnmatch.fnmatchcase(name, p) for p in patterns):
            return ""
    return "no name of the row is published by %s" % rule["pattern"]


def main():
    tmp = tempfile.mkdtemp(prefix="report_inputs_")

    # ---- 1: a good table ----------------------------------------------------
    rows = ri.load(write(tmp, "good.tsv", GOOD), ["one", "two", "files"])
    check("1 four rows in file order",
          [r["kind"] for r in rows] == ["depth", "pages", "record", "folder"],
          str([r["kind"] for r in rows]))
    check("1 always is no condition", rows[0]["conditions"] == [])
    check("1 the tabs of a row", rows[0]["tab_list"] == ["one", "two"])
    check("1 the steps of a row", ri.steps_of(rows[1]) == ["STEP_B", "STEP_C"])
    check("1 loads without a table of tabs",
          len(ri.load(write(tmp, "good.tsv", GOOD))) == 4)

    # ---- 2: the shape of the table ------------------------------------------
    got = refused(tmp, changed(0, "what", ""))
    check("2 an empty cell is refused with its line and column",
          got is not None and "line 4" in got and "what" in got, str(got))
    got = refused(tmp, changed(0, "what", " padded"))
    check("2 a padded cell is refused", got is not None and "padded" in got, str(got))
    short = list(GOOD)
    short[3] = "\t".join(short[3].split("\t")[:-1])
    got = refused(tmp, short)
    check("2 a short row is refused", got is not None and "8 cells" in got, str(got))
    got = refused(tmp, [HEADER.replace("what", "notes")] + GOOD[3:4])
    check("2 a wrong header is refused", got is not None and "columns" in got, str(got))
    got = refused(tmp, ["# nothing", HEADER])
    check("2 a table without a row is refused", got is not None and "no row" in got, str(got))
    got = refused(tmp, ["# nothing"])
    check("2 a table without a header is refused",
          got is not None and "no header" in got, str(got))

    # ---- 3: names -----------------------------------------------------------
    got = refused(tmp, changed(1, "kind", "depth"))
    check("3 a kind twice is refused", got is not None and "twice" in got, str(got))
    got = refused(tmp, changed(1, "path", "qc/{id}/{id}.depth.tsv"))
    check("3 a path twice is refused", got is not None and "twice" in got, str(got))
    for bad in ("Depth", "9depth", "depth table", "depth-table"):
        got = refused(tmp, changed(0, "kind", bad))
        check(f"3 kind {bad!r} is refused", got is not None and "not a name" in got, str(got))

    # ---- 4: the lists -------------------------------------------------------
    for column, bad in (("scope", "case"), ("required", "maybe"), ("use", "shown")):
        got = refused(tmp, changed(0, column, bad))
        check(f"4 {column} {bad!r} is refused",
              got is not None and column in got and bad in got, str(got))

    # ---- 5: paths -----------------------------------------------------------
    for bad in ("/qc/{id}/a.tsv", "qc//{id}/a.tsv", "qc/../{id}/a.tsv"):
        got = refused(tmp, changed(0, "path", bad))
        check(f"5 path {bad!r} is refused",
              got is not None and "under the output folder" in got, str(got))
    got = refused(tmp, changed(0, "path", "qc/{id}/{run}.tsv"))
    check("5 an unknown placeholder is refused",
          got is not None and "{run}" in got, str(got))
    got = refused(tmp, changed(2, "path", "info/{id}.record.txt"))
    check("5 {id} in a run row is refused", got is not None and "scope" in got, str(got))
    got = refused(tmp, changed(0, "path", "qc/depth.tsv"))
    check("5 a sample row without {id} is refused",
          got is not None and "scope" in got, str(got))

    # ---- 6: steps -----------------------------------------------------------
    for bad in ("step_a", "STEP A", "STEP_A|", "nextflow"):
        got = refused(tmp, changed(0, "step", bad))
        check(f"6 step {bad!r} is refused", got is not None and "step" in got, str(got))

    # ---- 7: conditions ------------------------------------------------------
    check("7 the three kinds of condition",
          rows[1]["conditions"] == [("parameter", "skip_pages", False),
                                    ("panel", "page_rules", True),
                                    ("parameter", "pages", True)],
          str(rows[1]["conditions"]))
    for bad in ("maybe pages", "not", "panel", "always and pages", "pages or more",
                "pages and", "Pages", "not not pages", "panel not page_rules"):
        got = refused(tmp, changed(0, "expected", bad))
        check(f"7 condition {bad!r} is refused",
              got is not None and "not read" in got, str(got))

    # ---- 8: the conditions that do not hold ---------------------------------
    conditions = rows[1]["conditions"]
    check("8 all hold",
          ri.unmet(conditions, {"skip_pages": False, "pages": True},
                   {"page_rules": "rules.tsv"}) == [])
    check("8 a parameter that is on where it must be off",
          ri.unmet(conditions, {"skip_pages": True, "pages": True},
                   {"page_rules": "rules.tsv"}) == ["not skip_pages"])
    check("8 a key the panel does not name, and a parameter that is absent",
          ri.unmet(conditions, {}, {}) == ["panel page_rules", "pages"],
          str(ri.unmet(conditions, {}, {})))
    check("8 always has nothing unmet", ri.unmet([], {}, {}) == [])
    without = ri.parse_expected("not panel page_rules and pages")
    check("8 a key the panel must not name: read, and unmet where the panel names it",
          without == [("panel", "page_rules", False), ("parameter", "pages", True)]
          and ri.unmet(without, {"pages": True}, {}) == []
          and ri.unmet(without, {"pages": True}, {"page_rules": "rules.tsv"}) == ["not panel page_rules"],
          str(without))
    ruled = {row["kind"]: row["expected"] for row in ri.load(REPO / "assets" / "report_inputs.tsv")}
    old_path = [kind for kind, cell in ruled.items() if "not panel case_report" in cell]
    check("8 the kinds of the path of one caller and of its dashboard are expected only of a panel "
          "without the report of a case",
          sorted(old_path) == ["clair3_only_annotated", "clair3_only_filtered", "dashboard_archive",
                               "igv_duplication_single_page", "igv_variant_pages"], str(old_path))

    # ---- 9: tabs of a row ---------------------------------------------------
    got = refused(tmp, changed(0, "tabs", "one,one"), ["one", "two", "files"])
    check("9 a tab twice is refused", got is not None and "twice" in got, str(got))
    got = refused(tmp, changed(0, "tabs", "one,three"), ["one", "two", "files"])
    check("9 a tab that is not in the table of tabs is refused",
          got is not None and "'three'" in got, str(got))

    # ---- 10: the table of tabs ----------------------------------------------
    tabs = ri.load_tabs(write(tmp, "tabs.tsv", TABS_GOOD))
    check("10 the tabs in their order",
          [t["tab"] for t in tabs] == ["one", "two", "files"], str(tabs))
    check("10 a title is kept as written", tabs[0]["title"] == "First (tab)")
    check("10 the tab the report opens on",
          [t["tab"] for t in tabs if t["first"] == "yes"] == ["one"])
    for name, lines in (
            ("a key twice", TABS_GOOD + ["one\t4\tAgain\tno\tNothing."]),
            ("an order twice", TABS_GOOD + ["four\t2\tFourth\tno\tNothing."]),
            ("an order that is no number", TABS_GOOD + ["four\tlast\tFourth\tno\tNothing."]),
            ("a key that is not a key", TABS_GOOD + ["Four\t4\tFourth\tno\tNothing."]),
            ("a second first tab", TABS_GOOD + ["four\t4\tFourth\tyes\tNothing."]),
            ("no first tab", TABS_GOOD[:3] + TABS_GOOD[4:]),
            ("first that is not yes or no", TABS_GOOD + ["four\t4\tFourth\tmaybe\tNothing."]),
            ("the columns of before", ["tab\torder\ttitle", "one\t1\tFirst"]),
            ("no tab", TABS_GOOD[:2])):
        got = refused(tmp, lines, loader=ri.load_tabs)
        check(f"10 {name} is refused", got is not None, str(got))

    # ---- 11: which published paths a row describes --------------------------
    depth, pages, record, folder = rows
    check("11 the file of the sample", ri.matches(depth, "qc/s1/s1.depth.tsv", "s1"))
    check("11 not the file of another sample",
          not ri.matches(depth, "qc/s2/s2.depth.tsv", "s1"))
    check("11 any sample when none is given",
          ri.matches(depth, "qc/s2/s2.depth.tsv"))
    check("11 a dot of the path is a dot",
          not ri.matches(depth, "qc/s1/s1xdepthxtsv", "s1"))
    check("11 * stands for a name", ri.matches(pages, "pages/s1/a_b.html", "s1"))
    check("11 * stands for no text", ri.matches(pages, "pages/s1/.html", "s1"))
    check("11 * does not cross a folder",
          not ri.matches(pages, "pages/s1/more/a.html", "s1"))
    check("11 the panel written in",
          ri.matches(record, "info/P1.record.txt", None, "P1")
          and not ri.matches(record, "info/P2.record.txt", None, "P1"))
    check("11 a folder holds its files at any depth",
          ri.matches(folder, "out/s1/a.txt", "s1")
          and ri.matches(folder, "out/s1/deep/er/a.txt", "s1"))
    check("11 a folder is not its own name, nor a neighbour",
          not ri.matches(folder, "out/s1/", "s1")
          and not ri.matches(folder, "out/s1", "s1")
          and not ri.matches(folder, "out/s10/a.txt", "s1"))
    check("11 the path with the names written in",
          ri.fill(depth["path"], "s1") == "qc/s1/s1.depth.tsv"
          and ri.fill(record["path"], None, "P1") == "info/P1.record.txt")

    # ---- 12: the command ----------------------------------------------------
    script = str(REPO / "bin" / "report_inputs.py")
    run = subprocess.run([sys.executable, script, write(tmp, "good.tsv", GOOD),
                          "--tabs", write(tmp, "tabs.tsv", TABS_GOOD)],
                         capture_output=True, text=True)
    check("12 the command counts the kinds",
          run.returncode == 0
          and run.stdout.strip() == "4 kinds: 2 read by a tab, 2 listed; 3 tabs",
          run.stdout + run.stderr)
    run = subprocess.run([sys.executable, script,
                          write(tmp, "bad.tsv", changed(0, "scope", "case"))],
                         capture_output=True, text=True)
    check("12 the command exits 1 on a table that is refused",
          run.returncode == 1 and "scope" in run.stderr and run.stdout == "",
          run.stdout + run.stderr)
    run = subprocess.run([sys.executable, script, str(Path(tmp) / "absent.tsv")],
                         capture_output=True, text=True)
    check("12 the command exits 1 on a table that is not there",
          run.returncode == 1, run.stdout + run.stderr)

    # ---- 13: the reader of the publishing rules -----------------------------
    sample = """
process {
    withName: A {
        // pattern: 'not.this'
        publishDir = [ path: { "${params.outdir}/a/${meta.id}" }, mode: 'copy',
                       pattern: '*.{one.tsv,two.tsv}' ]
    }
    withName: 'B|C' {
        publishDir = [ enabled: false ]
    }
    withName: D {
        publishDir = [ path: { "${params.outdir}/d/${panel}" }, mode: 'copy',
                       saveAs: { fn -> fn.endsWith('x') ? null : fn } ]
    }
    withName: E {
        publishDir = [ path: { "${params.outdir}/e" }, pattern: '*.depth.tsv',
                       saveAs: { fn -> fn.replace('.depth', '.depth.again') } ]
    }
    withName: F {
        publishDir = [ path: { "${params.outdir}/f" }, pattern: 'out/{p,q}_*.vcf',
                       saveAs: { fn -> fn.tokenize('/').last() } ]
    }
    withName: G {
        publishDir = [ path: { "${params.outdir}/g" },
                       saveAs: { fn -> fn.toUpperCase() } ]
    }
    withName: H {
        publishDir = [ path: { "${params.outdir}" }, pattern: '*.zip' ]
    }
}
"""
    rules = config_rules(sample)
    check("13 the steps of the rules",
          sorted(rules) == ["A", "B", "C", "D", "E", "F", "G", "H"], str(sorted(rules)))
    check("13 folder and pattern, and no pattern from a comment",
          rules["A"]["folder"] == "a/{id}" and rules["A"]["pattern"] == "*.{one.tsv,two.tsv}",
          str(rules["A"]))
    check("13 switched off", rules["B"]["off"] and rules["C"]["off"] and not rules["A"]["off"])
    check("13 the forms of saveAs",
          [rules[s]["save"] for s in "ADEFG"]
          == ["none", "kept or not", ("renamed", ".depth", ".depth.again"),
              "base name", "not read"], str([rules[s]["save"] for s in "ADEFG"]))
    check("13 a name of the pattern is published",
          publishes(rules["A"], "a/{id}/{id}.one.tsv") == "")
    check("13 a name outside the pattern is not",
          "no name" in publishes(rules["A"], "a/{id}/{id}.three.tsv"))
    check("13 another folder is not", "into" in publishes(rules["A"], "b/{id}/{id}.one.tsv"))
    check("13 a folder that only begins alike is not",
          "into" in publishes(rules["H"] | {"folder": "a"}, "ab/x.zip"))
    check("13 a rule that is switched off publishes nothing",
          "switched off" in publishes(rules["B"], "a/x"))
    check("13 a rule without a pattern publishes a folder and any name",
          publishes(rules["D"], "d/{panel}/") == ""
          and publishes(rules["D"], "d/{panel}/sub/any.txt") == "")
    check("13 a rule with a pattern does not publish its whole folder",
          "by name" in publishes(rules["A"], "a/{id}/"))
    check("13 a renamed file is held by its name before",
          publishes(rules["E"], "e/{id}.depth.again.tsv") == ""
          and publishes(rules["E"], "e/{id}.depth.again*.tsv") == ""
          and "no name" in publishes(rules["E"], "e/{id}.other.tsv"))
    check("13 a base name is held by the last name of the pattern",
          publishes(rules["F"], "f/p_{id}.vcf") == ""
          and "no name" in publishes(rules["F"], "f/r_{id}.vcf"))
    check("13 a form of saveAs the test does not know is an error",
          "does not read" in publishes(rules["G"], "g/x"))
    check("13 the output folder itself", rules["H"]["folder"] == ""
          and publishes(rules["H"], "*.zip") == "")
    check("13 a step under another name",
          other_names("include { A as A_ONE; A as A_TWO } from './a.nf'\n"
                      "include { B } from './b.nf'\ninclude { C as C_ONE } from './c.nf'")
          == {"A_ONE": "A", "A_TWO": "A", "C_ONE": "C"})
    check("13 * as no text and as text",
          names_of("{id}.a*.b*") == ["S1.a.b", "S1.a.bx", "S1.ax.b", "S1.ax.bx"],
          str(names_of("{id}.a*.b*")))

    # ---- 14: the tables of the repository -----------------------------------
    tabs = ri.load_tabs(str(REPO / "assets" / "report_tabs.tsv"))
    keys = [t["tab"] for t in tabs]
    rows = ri.load(str(REPO / "assets" / "report_inputs.tsv"), keys)
    check("14 ten tabs, numbered from 1",
          [t["order"] for t in tabs] == [str(n) for n in range(1, 11)],
          str([t["order"] for t in tabs]))
    check("14 the table of inputs has rows", len(rows) > 50, str(len(rows)))
    named = {tab for row in rows for tab in row["tab_list"]}
    check("14 every tab is read by a kind", named == set(keys),
          str(sorted(set(keys) - named)))

    # ---- 15: listed kinds ---------------------------------------------------
    listing = {tuple(row["tab_list"]) for row in rows if row["use"] == ri.LISTED}
    check("15 the listed kinds name one tab, the same one",
          len(listing) == 1 and len(next(iter(listing))) == 1, str(listing))
    files_tab = next(iter(listing))[0] if len(listing) == 1 else None
    wrong = [row["kind"] for row in rows
             if row["use"] != ri.LISTED and files_tab in row["tab_list"]]
    # beside the list itself stands the index of the IGV pages of the case
    with open(REPO / "assets" / "report_tables.tsv") as fh:
        cells = [line.rstrip("\n").split("\t") for line in fh if not line.startswith("#")]
    at = {name: n for n, name in enumerate(cells[0])}
    the_list = [kind for row in cells[1:] if row[at["tab"]] == files_tab for kind in row[at["kinds"]].split("|")]
    check("15 no kind that is read names the tab of the list, but the list itself and the IGV pages",
          set(the_list) <= set(wrong) and all(k in the_list or k.startswith("igv_") for k in wrong)
          and [k for k in the_list if not k.startswith("igv_")] == ["published_files"], str((wrong, the_list)))

    # ---- 16, 17: steps and publishing rules ---------------------------------
    flow = "\n".join(path.read_text() for path in
                     sorted((REPO / "workflows").glob("*.nf"))
                     + sorted((REPO / "subworkflows" / "local").glob("*.nf")))
    config = config_rules((REPO / "conf" / "modules.config").read_text())
    modules = module_rules(REPO / "modules" / "local")
    for name, process in other_names(flow).items():
        if process in modules:
            modules[name] = modules[process]
    rules = {}
    for step, (own, _text) in modules.items():
        if step in config:
            rules[step] = config[step]
        elif own is not None:
            rules[step] = own
    unknown_steps = sorted(set(config) - set(modules))
    check("16 every step of the publishing rules is a process",
          unknown_steps == [], str(unknown_steps))
    stepped = set()
    for row in rows:
        for step in ri.steps_of(row):
            if step == ri.SELF_WRITTEN:
                continue
            stepped.add(step)
            if step not in rules:
                check(f"16 {row['kind']}: {step} publishes", False,
                      "no publishing rule for this step")
                continue
            reason = publishes(rules[step], row["path"])
            check(f"16 {row['kind']}: {step} publishes {row['path']}",
                  reason == "", reason)
    publishing = sorted(step for step, rule in rules.items() if not rule["off"])
    check("17 every step that publishes has a row",
          sorted(set(publishing) - stepped) == [],
          str(sorted(set(publishing) - stepped)))
    check("17 the steps that publish are many", len(publishing) > 50, str(len(publishing)))

    # ---- 18: the records Nextflow writes ------------------------------------
    nextflow_config = (REPO / "nextflow.config").read_text()
    written = set(re.findall(r'file\s*=\s*"\$\{params\.outdir\}/([^"]+)"', nextflow_config))
    own = {row["path"] for row in rows if ri.SELF_WRITTEN in ri.steps_of(row)}
    check("18 the records of Nextflow are those of nextflow.config",
          own == written and len(own) > 0, f"{sorted(own)} against {sorted(written)}")
    mixed = [row["kind"] for row in rows
             if ri.SELF_WRITTEN in ri.steps_of(row) and len(ri.steps_of(row)) > 1]
    check("18 a record of Nextflow names no step beside it", mixed == [], str(mixed))

    # ---- 19: parameters and panel keys --------------------------------------
    panels = (REPO / "conf" / "panels.config").read_text()
    # by the workflow or by a step itself
    readers = flow + "\n".join(p.read_text() for p in sorted((REPO / "modules" / "local").glob("*.nf")))
    seen = set()
    for row in rows:
        for what, name, _wanted in row["conditions"]:
            if (what, name) in seen:
                continue
            seen.add((what, name))
            if what == "parameter":
                check(f"19 parameter {name} is declared",
                      re.search(rf"^\s*{name}\s*=", nextflow_config, re.M) is not None)
                check(f"19 parameter {name} is read by the workflow or a step",
                      re.search(rf"\bparams\.{name}\b", readers) is not None)
            elif re.search(rf"^\s*{name}_panel\s*=", nextflow_config, re.M):
                # made for one panel, which the parameter NAME_panel names
                check(f"19 parameter {name}_panel is read by the workflow or a step",
                      re.search(rf"\bparams\.{name}_panel\b", readers) is not None)
            else:
                check(f"19 panel key {name} is in a panel block",
                      re.search(rf"^\s*{name}\s*[:=]", panels, re.M) is not None)
                check(f"19 panel key {name} is read by the workflow or a step",
                      re.search(rf"\]\??\.{name}\b|panelValue\(meta, '{name}'\)", readers) is not None)
    check("19 conditions name parameters and panel keys",
          {what for what, _name in seen} == {"parameter", "panel"}, str(sorted(seen)))

    # ---- 20: the module names the file --------------------------------------
    held = 0
    for row in rows:
        steps = [s for s in ri.steps_of(row) if s in rules]
        if not steps:
            continue
        folder = rules[steps[0]]["folder"] or ""
        first = (row["path"][len(folder) + 1:] if folder else row["path"]).split("/")[0]
        token = first.replace(ri.SAMPLE, "").replace(ri.PANEL, "")
        if "*" in first or len(token) < 4:
            continue
        held += 1
        check(f"20 {row['kind']}: a module of {row['step']} names {token}",
              any(token in modules[step][1] for step in steps))
    check("20 most kinds have a fixed name", held > 60, str(held))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
