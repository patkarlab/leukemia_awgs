#!/usr/bin/env python3
"""
test_report_variant_browser.py

Tests what stands behind a table of a case report that is shown as a
browser, without a browser: a panel of filters, a menu of sorts, one card
per row, a row that is included, excluded with a reason, or neither, a tier
on an included row, and the columns of an opened row held by row.

  assets/report_forms.tsv and the tables beside it   the form of the table
  bin/report_builder/report_config.py                read here, and refused
                                                     where a row is wrong
  bin/report_builder/assets/js/report_engine.js      run under node
  bin/report_builder/table_view.py                   the same rules in Python
  bin/report_builder/column_store.py                 the pieces of rows
  bin/report_builder/final_report.py,                the final report without
  bin/render_final_report.py                         a browser

The built report is the one of tests/constructed_case/constructed_case.zip:
a made-up report that no patient ever was. Every other value is made up
here.

The form
--------
  1. the tables of the repository that are shown   each has a menu of sorts
     as a browser                                  that holds its starting
                                                   sort, a card, the cells of
                                                   its final report and of
                                                   its excluded rows, and its
                                                   words
  2. every rule row of the asset table             is in the browser the
                                                   reader builds: the sorts,
                                                   the marks, the links, the
                                                   buttons, in their order
  3. the controls                                  every one starts on "any";
                                                   a typed number has its
                                                   quick buttons, the first
                                                   of them "any"; the two
                                                   controls the ruling names
                                                   have the values it names
  4. an address of a link                          written without its scheme
  5. asset tables with a wrong row                 refused, with the reason
The engine and its twin
-----------------------
  6. a list of ticks; of terms; a text box         the rows; the filter; what
                                                   is read back; the words
  7. made-up states of the controls and sorts of   the engine and the twin
     each form on a made-up table                  give the same rows and
                                                   the same words
The three states of a row
-------------------------
  8. include, exclude, neither                     a row is in one state;
                                                   the reason and the tier
                                                   are kept; saved and loaded
  9. the final report of the engine                included rows with their
                                                   tier, excluded rows with
                                                   their reason, in the order
                                                   of the table; a table of
                                                   which only rows were
                                                   excluded is printed
The pieces of rows
------------------
 10. written and read back                         every cell, row r in piece
                                                   r // size at r % size; the
                                                   same bytes each time
 11. the built example                             every column that follows
                                                   no choice is in the
                                                   pieces; a column held by
                                                   row only has no file by
                                                   column; the cells are
                                                   those of the columns
 12. a piece with a changed cell; without a file   the check of the report
                                                   fails and names the table
The final report without a browser
----------------------------------
 13. the cells of a form, drawn                    the place, the first
                                                   column that states
                                                   something, the tier and
                                                   the reason, "not stated",
                                                   the marks in their cells
 14. the example, a saved selection                the included rows, then the
                                                   excluded ones under their
                                                   heading, each table once
No address is loaded
--------------------
 15. the files of the built example                none holds an address with
                                                   its scheme

node is taken from REPORT_TEST_ENV/bin (default: the environment on the
laboratory's server) or from the path. Without node this test fails and says
so.
"""

import base64
import gzip
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ENGINE = BUILDER / "assets" / "js" / "report_engine.js"
VENDOR = REPO / "assets" / "vendor"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
TOP = "constructed_case"
sys.path.insert(0, str(BUILDER))
import check_report  # noqa: E402
import column_store  # noqa: E402
import final_report  # noqa: E402
import report_config  # noqa: E402
import table_view  # noqa: E402

DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
SCHEME = re.compile(r"https?://|ftp://")

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def find_node():
    env = os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV)
    for candidate in (Path(env) / "bin" / "node", shutil.which("node")):
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def asset_rows(name):
    """The rows of an asset table of the forms, each table of a shared row
    on its own: [(table, the other cells)]."""
    out = []
    for line in (REPO / "assets" / f"report_{name}.tsv").read_text().split("\n"):
        cells = line.split("\t")
        if not line or line.startswith("#") or cells[0] == "table":
            continue
        out += [(table, cells[1:]) for table in cells[0].split("|")]
    return out


HARNESS = r"""
const E = require(process.argv[2]);
const jobs = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
const words = {}; jobs.words.concat([""]).forEach(w => { words[w] = 1; });
function table(spec) {
  const names = Object.keys(spec.columns);
  const rows = names.length ? spec.columns[names[0]].length : 0;
  const t = new E.Table({ id: spec.id || "t", rows: rows, columns: names, key: spec.key || [] });
  names.forEach(n => t.add(E.Column.fromCells(n, spec.columns[n], { words: words })));
  return t;
}
const out = {};

// a list of ticks, a list of terms, a text box
const small = table(jobs.small.table), form = jobs.small.form;
out.small = jobs.small.steps.map(step => {
  const filters = {};
  step.forEach(s => E.setControl(form.controls, filters, s[0], s[1]));
  const read = E.readControls(form.controls, filters);
  return { filters: filters, rows: Array.from(E.evaluate(small, { filters: filters, sort: [] })),
           values: read.values, other: read.other, words: E.describeView(form, filters, {}) };
});
out.counts = { kind: small.column(jobs.small.count).counts() };

// made-up states of the controls of each form
out.states = jobs.states.map(job => {
  const t = table(job.table), filters = {};
  job.set.forEach(s => E.setControl(job.form.controls, filters, s[0], s[1]));
  return { filters: filters, rows: Array.from(E.evaluate(t, { filters: filters, sort: job.sort })),
           view: E.describeView(job.form, filters, job.labels),
           named: E.namedSort(job.form, job.sort), sort: E.describeSort(job.form, job.sort, job.labels) };
});

// the three states of a row
const sel = new E.Selection(), T = "t", log = [];
function state(key) { return [sel.has(T, key), sel.isExcluded(T, key), sel.reason(T, key), sel.tier(T, key) === undefined ? null : sel.tier(T, key)]; }
log.push(state("a"));
sel.set(T, "a", true, { c: "1" }); log.push(state("a"));
sel.setTier(T, "a", "made-up tier"); log.push(state("a"));
sel.exclude(T, "a", true, { c: "1" }, "made-up reason"); log.push(state("a"));
sel.setReason(T, "a", "another reason"); log.push(state("a"));
sel.set(T, "a", true, { c: "1" }); log.push(state("a"));
sel.exclude(T, "a", true, { c: "1" }); log.push(state("a"));
sel.exclude(T, "a", false); log.push(state("a"));
sel.setReason(T, "a", "said of a row that is not excluded"); log.push(state("a"));
out.log = log;
sel.set(T, "b", true, { c: "2" }); sel.exclude(T, "c", true, { c: "3" }, "seen before"); sel.setTier(T, "b", "");
out.counts.selection = [sel.count(), sel.count(T), sel.excludedKeys(T), sel.keys(T)];
const saved = sel.toJSON({ case: "CASE_ONE", build: "b1", saved: "then" });
out.saved = saved;
const back = E.Selection.fromJSON(JSON.parse(JSON.stringify(saved)), { case: "CASE_ONE" });
out.back = [back.keys(T), back.excludedKeys(T), back.reason(T, "c"), back.tier(T, "b"), back.tier(T, "a")];
const plain = new E.Selection(); plain.set(T, "a", true, {});
out.plain = Object.keys(plain.toJSON({ case: "CASE_ONE", build: "b1" })).sort();
const old = E.Selection.fromJSON({ format: E.Selection.FORMAT, case: "CASE_ONE", tables: { t: [{ key: "a", cells: {} }] } }, { case: "CASE_ONE" });
out.old = [old.keys(T), old.excludedKeys(T)];
const both = E.Selection.fromJSON({ format: E.Selection.FORMAT, case: "CASE_ONE", tables: { t: [{ key: "a", cells: {} }] },
  excluded: { t: [{ key: "a", cells: {}, reason: "in both" }, { key: "b", cells: {}, reason: "only here" }] } }, { case: "CASE_ONE" });
out.both = [both.keys(T), both.excludedKeys(T)];
sel.clear(T);
out.cleared = [sel.count(T), sel.excludedKeys(T)];

// the final report
const ft = table(jobs.final.table), tables = {}; tables[jobs.final.spec.id] = ft;
const other = table(jobs.final.other), specs = [jobs.final.spec, jobs.final.other_spec]; tables[jobs.final.other_spec.id] = other;
const fs = new E.Selection();
function cells(spec, t, row) { const c = {}; spec.final_columns.forEach(n => { c[n] = t.column(n).cell(row); }); return c; }
jobs.final.include.forEach(row => fs.set(jobs.final.spec.id, ft.key(row), true, cells(jobs.final.spec, ft, row)));
jobs.final.exclude.forEach(e => fs.exclude(jobs.final.spec.id, ft.key(e[0]), true, cells(jobs.final.spec, ft, e[0]), e[1]));
jobs.final.tiers.forEach(e => fs.setTier(jobs.final.spec.id, ft.key(e[0]), e[1]));
fs.exclude(jobs.final.other_spec.id, other.key(0), true, cells(jobs.final.other_spec, other, 0), "of the other table");
out.report = E.finalReport(tables, specs, fs);
const gone = E.Selection.fromJSON(JSON.parse(JSON.stringify(fs.toJSON({ case: "CASE_ONE", build: "b1" }))), { case: "CASE_ONE" });
gone.exclude(jobs.final.spec.id, "not a row", true, {}, "was there");
gone.exclude("a_table_not_held", "k1", true, {}, "elsewhere");
out.gone = E.finalReport(tables, specs, gone).missing;
process.stdout.write(JSON.stringify(out));
"""


def made_up_cells(rng, control, rows, words):
    """Made-up cells for the column a control reads."""
    pool = ["one", "two", "three", "four", "five six"]
    if control["kind"] == "ticks":
        if control.get("split"):
            return [control["split"].join(rng.sample(pool, rng.randint(1, 3))) for _ in range(rows)]
        return [rng.choice(pool + [words[0]]) for _ in range(rows)]
    if control["kind"] == "contains":
        return [rng.choice(["Alpha1", "alpha2", "BETA", "beta gamma", "delta", words[0]]) for _ in range(rows)]
    return [rng.choice(words[:2]) if rng.random() < 0.15
            else str(rng.choice([0, 1, 2, 3, 5, 8, 10, 30, 0.5, 0.01, 0.0001, 2.5, 47, 100]))
            for _ in range(rows)]


def made_up_value(rng, control):
    """A made-up value of a control; None is "any"."""
    if rng.random() < 0.45:
        return None
    if control["kind"] == "ticks":
        return rng.sample(["one", "two", "three", "four", "five six", "never there"], rng.randint(1, 3))
    if control["kind"] == "contains":
        return rng.choice(["alpha", "A", "eta g", "zzz", "1"])
    if control["kind"] == "box":
        return rng.choice([0, 1, 2, 3, 5, 10, 40])
    return rng.choice([0, 0.001, 0.01, 1, 2.5, 5, 10, 30])


def main():
    node = find_node()
    check("node is there to run the engine (REPORT_TEST_ENV, or node on the path)", node is not None)
    check("(the constructed example is in the repository)", ZIP.is_file(), str(ZIP))
    if FAILURES:
        return stop()

    # ---- 1-4 ------------------------------------------------------------------
    cfg = report_config.ReportConfig(REPO / "assets")
    tables = {t["id"]: t for t in cfg.tables}
    browsers = [tid for tid in tables if cfg.form_of(tid)["shape"] == "browser"]
    check("1 the repository has tables that are shown as a browser, and a table of variants that is not",
          len(browsers) >= 2 and any(cfg.form_of(t)["shape"] == "grid" and cfg.form_of(t)["controls"]
                                     for t in tables), str(browsers))
    rules = {}
    for table, cells in asset_rows("forms"):
        rules.setdefault(table, []).append((cells[0], cells[1]))
    for tid in browsers:
        form, browser = cfg.form_of(tid), cfg.form_of(tid)["browser"]
        check(f"1 {tid}: its starting sort is one of the sorts of its menu, and each has a label of its own",
              any(s["sort"] == tables[tid]["default_sort"] for s in browser["sorts"])
              and len({s["label"] for s in browser["sorts"]}) == len(browser["sorts"]) >= 2)
        check(f"1 {tid}: a card has a title, the columns of its main line and of its place, and measures",
              bool(browser["card"]["title"]) and bool(browser["card"]["main"])
              and len(browser["card"]["locus"]) == 4 and bool(browser["card"]["measures"]), str(browser["card"]))
        kinds = {part: [c["kind"] for c in form["cells"][part]] for part in ("row", "excluded")}
        check(f"1 {tid}: the cells of its final report end on the tier, those of an excluded row on the reason, "
              f"and both begin with the place of the row",
              kinds["row"][:1] == ["index"] and kinds["row"][-1:] == ["tier"]
              and kinds["excluded"][:1] == ["index"] and kinds["excluded"][-1:] == ["reason"]
              and not form["cells"]["record"], str(kinds))
        have = {name for _o, name, _w in form["texts"].get("label", [])}
        check(f"1 {tid}: it has every word of a browser",
              set(report_config.BROWSER_LABELS) <= have, str(set(report_config.BROWSER_LABELS) - have))

        # ---- 2 ----------------------------------------------------------------
        mine = rules.get(tid, [])

        def numbered(prefix, mine=mine):
            found = [(int(rule[len(prefix):]), value) for rule, value in mine if rule.startswith(prefix)]
            return [value for _n, value in sorted(found)]

        check(f"2 {tid}: the menu of sorts holds the rows sort:N in their order",
              [s["label"] for s in browser["sorts"]] == [v.split(";")[0].strip() for v in numbered("sort:")],
              str([s["label"] for s in browser["sorts"]]))
        check(f"2 {tid}: the measures of a card are the rows card_measure:N in their order",
              [m["wording"] for m in browser["card"]["measures"]] == [v.strip() for v in numbered("card_measure:")])
        marks = [(rule[len("mark:"):], value) for rule, value in mine if rule.startswith("mark:")]
        check(f"2 {tid}: the marks are the rows mark:NAME, each with its places, its label, its look and what "
              f"the asset table says of it",
              [(m["name"], "|".join(m["places"]), m["label"], m["style"]) for m in browser["marks"]]
              == [(name,) + tuple(p.strip() for p in value.split(";")[:3]) for name, value in marks]
              and all(m["about"] for m in browser["marks"]), str([m["name"] for m in browser["marks"]]))
        check(f"2 {tid}: the links and the buttons are the rows link:N and copy:N in their order",
              [(x["label"], x["address"]) for x in browser["links"]]
              == [tuple(p.strip() for p in v.split(";")[:2]) for v in numbered("link:")]
              and [(c["label"], c["column"]) for c in browser["copies"]]
              == [tuple(p.strip() for p in v.split(";")) for v in numbered("copy:")]
              and bool(browser["links"]) and bool(browser["copies"]))
        names = {c["column"] for c in cfg.columns[tid]}
        read = set(report_config.browser_columns(browser))
        check(f"2 {tid}: every column a card, a mark, a link and a button reads is a column of the table",
              read <= names, str(sorted(read - names)))
        check(f"2 {tid}: the column of every transcript is held by row only, and nothing the cards read is",
              browser["transcripts"] in browser["rows_only"] and not read & set(browser["rows_only"]))

        # ---- 3 ----------------------------------------------------------------
        controls = form["controls"]
        shows = [c for c in controls if c["kind"] == "show"]
        check(f"3 {tid}: the panel has lists of ticks, a text box and typed numbers, and at most one set of show "
              f"buttons, which starts on the button of every row",
              {"ticks", "contains"} <= {c["kind"] for c in controls}
              and any(c["kind"] in ("box", "lowest", "highest") for c in controls)
              and len(shows) <= 1
              and all([b["filters"] for b in c["buttons"] if b["start"]] == [{}] for c in shows),
              str([c["kind"] for c in controls]))
        started = {c["name"]: c["start"] for c in controls if c["kind"] != "show" and c["start"] != "any"}
        left = browser["left_out"]
        check(f"3 {tid}: every typed number and every text starts on any; a list of ticks that starts with a value "
              f"not ticked is the one the line of the counter speaks of, and it is the whole starting view",
              all(isinstance(value, list) for value in started.values())
              and list(started) == ([left["control"]] if left else [])
              and tables[tid]["default_filters"] == report_config.control_filters(controls),
              f"{started} {tables[tid]['default_filters']}")
        typed = [c for c in controls if c["kind"] in ("box", "lowest", "highest")]
        check(f"3 {tid}: a typed number has quick buttons, the first of them any",
              all(c["values"][:1] == ["any"] and len(c["values"]) > 1 for c in typed),
              str([(c["name"], c["values"]) for c in typed]))
        quick = {c["name"]: [str(v) for v in c["values"]] for c in typed}
        check(f"3 {tid}: alternate reads any, 2, 3, 5, 10 and callers any, 2, 3, as ruled",
              quick.get("min_alt_reads") == ["any", "2", "3", "5", "10"]
              and quick.get("min_callers") == ["any", "2", "3"], str(quick))

        # ---- 4 ----------------------------------------------------------------
        check(f"4 {tid}: the address of every link is written without its scheme",
              all(not SCHEME.search(x["address"]) and "//" not in x["address"] for x in browser["links"]),
              str([x["address"] for x in browser["links"]]))

    # ---- 5 --------------------------------------------------------------------
    tmp = Path(tempfile.mkdtemp(prefix="report_variant_browser_"))
    try:
        first = browsers[0]
        grid = next(t for t in tables if cfg.form_of(t)["shape"] == "grid" and cfg.form_of(t)["controls"])

        def refused(file, change):
            """What the reader says of the asset tables with one file changed
            by `change`, a function of its lines; "" when it reads them."""
            bent = tmp / "bent_assets"
            if bent.exists():
                shutil.rmtree(bent)
            shutil.copytree(REPO / "assets", bent, ignore=shutil.ignore_patterns("vendor", "*.bak"))
            path = bent / f"report_{file}.tsv"
            path.write_text("\n".join(change(path.read_text().split("\n"))))
            try:
                report_config.ReportConfig(bent)
            except report_config.ConfigError as exc:
                return str(exc)
            return ""

        def with_rule(rule, value, table=first):
            def change(lines):
                kept = [ln for ln in lines
                        if not (ln.split("\t")[1:2] == [rule] and table in ln.split("\t")[0].split("|"))]
                return kept + [f"{table}\t{rule}\t{value}\tmade up"] if value is not None else kept
            return change

        def without_rules(prefix, table=first):
            return lambda lines: [ln for ln in lines if not (
                ln.split("\t")[1:2] and ln.split("\t")[1].startswith(prefix)
                and table in ln.split("\t")[0].split("|"))]

        def other_rows(rule, table=first):
            """The rows of a rule that other tables share stay theirs."""
            def change(lines):
                out = []
                for ln in lines:
                    cells = ln.split("\t")
                    if cells[1:2] == [rule] and table in cells[0].split("|"):
                        left = [t for t in cells[0].split("|") if t != table]
                        if left:
                            out.append("\t".join(["|".join(left)] + cells[1:]))
                        continue
                    out.append(ln)
                return out
            return change

        column = cfg.form_of(first)["browser"]["card"]["title"]
        other_column = next(n for n in cfg.form_of(first)["browser"]["card"]["main"] if n != column)

        def ticks_on(table):
            """One more row of the controls: a list of ticks on a table."""
            def change(lines):
                cells = next(ln for ln in lines if ln.split("\t")[3:4] == ["ticks"]).split("\t")
                cells[0], cells[1], cells[5] = table, "made_up", cfg.columns[table][0]["column"]
                return lines + ["\t".join(cells)]
            return change
        check("5 the asset tables of the repository are read as they stand",
              refused("forms", lambda lines: lines) == "")
        left_table = next(t for t in browsers if cfg.form_of(t)["browser"]["left_out"])
        left_rule = cfg.form_of(left_table)["browser"]["left_out"]

        def tick_start(text):
            """Another start for the list of ticks the line of the counter speaks of."""
            def change(lines):
                out = []
                for ln in lines:
                    cells = ln.split("\t")
                    if cells[:2] == [left_table, left_rule["control"]]:
                        cells[7] = text
                    out.append("\t".join(cells))
                return out
            return change
        for label, file, change, want in (
                ("a list of ticks that starts without a value, and a starting view that does not say so",
                 "form_controls", tick_start("without yes"), "would not start on the starting view"),
                ("a list of ticks whose start is neither any nor without values", "form_controls",
                 tick_start("yes"), "starts on any or on without VALUE"),
                ("a list of ticks that starts without nothing", "form_controls", tick_start("without"),
                 "starts on any or on without VALUE"),
                ("a line on rows left out by a control that leaves none out", "forms",
                 with_rule("left_out", "min_callers; {n} out; {n} in; show; hide", left_table),
                 "is not a list of ticks that starts with a value not ticked"),
                ("a line on rows left out without their number", "forms",
                 with_rule("left_out", left_rule["control"] + "; out; {n} in; show; hide", left_table),
                 "words with {n}"),
                ("a link whose address has its scheme", "forms",
                 with_rule("link:9", "made up; https://made.up.example/{" + column + "}; always"),
                 "an address without its scheme"),
                ("a link whose address is no address", "forms",
                 with_rule("link:9", "made up; not an address; always"), "an address without its scheme"),
                ("a mark of a look that is not known", "forms",
                 with_rule("mark:made_up", f"head; made up; sideways; {column} stated"), "with a style of"),
                ("a mark in a place that is neither the head, the foot nor a cell of the final report", "forms",
                 with_rule("mark:made_up", f"head|elsewhere; made up; plain; {column} stated"), "no place elsewhere"),
                ("a mark without a condition", "forms",
                 with_rule("mark:made_up", "head; made up; plain"), "4 parts joined by ;"),
                ("a place of a card that is not four columns", "forms",
                 with_rule("card_locus", f"{column}|{other_column}"), "CHROMOSOME|POSITION|REFERENCE|ALTERNATE"),
                ("a measure that reads no column", "forms",
                 with_rule("card_measure:9", "made up, no column"), "a wording with a {COLUMN}"),
                ("no title of a card", "forms", other_rows("card_title"), "a browser has the rule card_title"),
                ("no menu of sorts", "forms", lambda lines: other_rows("sort:1")(without_rules("sort:")(lines)),
                 "a browser has a menu of sorts"),
                ("two sorts of one label", "forms",
                 with_rule("sort:9", cfg.form_of(first)["browser"]["sorts"][0]["label"] + f"; {column}:asc"),
                 "each with a label of its own"),
                ("a rule of a browser on a plain table", "forms", with_rule("card_title", column, grid),
                 "a rule of a browser on a table of the shape grid"),
                ("the tier from a service, on a table without blocks", "forms",
                 lambda lines: with_rule("tier_from", "Made up; made up")(other_rows("blocks")(lines)),
                 "tier_from, and the table has no rule blocks"),
                ("a list of ticks on a plain table", "form_controls", ticks_on(grid),
                 "its shape is not browser"),
                ("a word of a browser that is missing", "form_texts",
                 lambda lines: [ln for ln in lines if ln.split("\t")[1:4:2] != ["label", "not_given"]],
                 "no label not_given")):
            said = refused(file, change)
            check(f"5 {label} is refused, and said", want in said, said[-220:] or "(read without a word)")

        # ---- 6-9: the engine ------------------------------------------------------
        with zipfile.ZipFile(ZIP) as zf:
            bad = [n for n in zf.namelist() if not n.startswith(TOP + "/") or ".." in n.split("/")]
            if bad:
                raise SystemExit(f"test_report_variant_browser: the zip holds a name outside {TOP}/: {bad[0]}")
            zf.extractall(tmp)
        case = tmp / TOP
        report = case / "report"
        manifest = final_report.read_manifest(report)
        words = list(manifest["words"])
        shown = [t for t in manifest["tables"] if (t.get("form") or {}).get("shape") == "browser"]
        check("(the example has the tables that are shown as a browser)",
              sorted(t["id"] for t in shown) == sorted(browsers), str([t["id"] for t in shown]))
        if FAILURES:
            return stop()

        small_form = {
            "labels": {"any": "any", "without": "all but", "show": "Show", "custom": "own", "sorted": "sorted by"},
            "controls": [
                {"name": "kind", "kind": "ticks", "label": "Kind", "column": "kind"},
                {"name": "terms", "kind": "ticks", "label": "Terms", "column": "terms", "split": "&"},
                {"name": "name", "kind": "contains", "label": "Name contains", "column": "name"}]}
        small = {"kind": ["a", "b", "a", "c", "", "b"],
                 "terms": ["x", "x&y", "y", "z", "x&z", "y&z"],
                 "name": ["Alpha", "beta", "ALPHABET", "gamma", "alp", "Beta two"]}
        steps = [
            [],
            [["kind", ["a"]]],
            [["kind", ["a", "b", "c", ""]]],
            [["kind", ["a"]], ["kind", []]],
            [["terms", ["x"]]],
            [["terms", ["x", "y"]]],
            [["name", "alpha"]],
            [["name", "alpha"], ["name", ""]],
            [["kind", ["c"]], ["terms", ["z"]], ["name", "a"]],
            [["kind", ["a"]], ["kind", None]],
        ]
        want_small = [
            ([0, 1, 2, 3, 4, 5], {"kind": None, "terms": None, "name": None},
             ["Kind any", "Terms any", "Name contains any"]),
            ([1, 3, 4, 5], {"kind": ["a"], "terms": None, "name": None},
             ["Kind all but a", "Terms any", "Name contains any"]),
            ([], {"kind": ["a", "b", "c", ""], "terms": None, "name": None},
             ["Kind all but a, b, c, ", "Terms any", "Name contains any"]),
            ([0, 1, 2, 3, 4, 5], {"kind": None, "terms": None, "name": None},
             ["Kind any", "Terms any", "Name contains any"]),
            # a row of several terms is kept as long as one of them is ticked
            ([1, 2, 3, 4, 5], {"kind": None, "terms": ["x"], "name": None},
             ["Kind any", "Terms all but x", "Name contains any"]),
            ([3, 4, 5], {"kind": None, "terms": ["x", "y"], "name": None},
             ["Kind any", "Terms all but x, y", "Name contains any"]),
            ([0, 2], {"kind": None, "terms": None, "name": "alpha"},
             ["Kind any", "Terms any", "Name contains “alpha”"]),
            ([0, 1, 2, 3, 4, 5], {"kind": None, "terms": None, "name": None},
             ["Kind any", "Terms any", "Name contains any"]),
            ([0, 1, 2, 4, 5], {"kind": ["c"], "terms": ["z"], "name": "a"},
             ["Kind all but c", "Terms all but z", "Name contains “a”"]),
            ([0, 1, 2, 3, 4, 5], {"kind": None, "terms": None, "name": None},
             ["Kind any", "Terms any", "Name contains any"]),
        ]

        rng = random.Random(20261226)
        states = []
        for spec in shown:
            form = spec["form"]
            # the show buttons read no column of their own: the browser test
            # presses each of them
            controls = [c for c in form["controls"] if c["kind"] != "show"]
            for _ in range(150):
                rows = rng.randint(1, 40)
                columns = {c["column"]: made_up_cells(rng, c, rows, words) for c in controls}
                for entry in form["browser"]["sorts"]:
                    for s in entry["sort"]:
                        columns.setdefault(s["column"], [str(rng.randint(0, 9)) for _ in range(rows)])
                sort = rng.choice([e["sort"] for e in form["browser"]["sorts"]]
                                  + [[{"column": controls[0]["column"], "dir": "desc"},
                                      {"column": controls[-1]["column"], "dir": "asc"}]])
                states.append({"table": {"columns": columns},
                               "form": {"controls": controls, "labels": form["labels"],
                                        "browser": form["browser"], "cells": form["cells"]},
                               "labels": spec["labels"], "sort": sort,
                               "set": [[c["name"], made_up_value(rng, c)] for c in controls]})

        final_spec = {"id": "calls", "tab": "calls", "title": "Calls", "key": ["id"], "labels": {},
                      "final_columns": ["id", "n"], "default_sort": [{"column": "n", "dir": "desc"}]}
        final_table = {"id": "calls", "key": ["id"],
                       "columns": {"id": ["r1", "r2", "r3", "r4", "r5", "r6"], "n": ["5", "9", "1", "7", "3", "2"]}}
        other_spec = {"id": "others", "tab": "others", "title": "Others", "key": ["id"], "labels": {},
                      "final_columns": ["id"], "default_sort": []}
        jobs = {"words": words,
                "small": {"table": {"columns": small}, "form": small_form, "steps": steps, "count": "terms"},
                "states": states,
                "final": {"table": final_table, "spec": final_spec, "include": [0, 1, 4],
                          "exclude": [[2, "made-up reason"], [3, ""]], "tiers": [[1, "made-up tier"], [3, "kept"]],
                          "other": {"id": "others", "key": ["id"], "columns": {"id": ["o1", "o2"]}},
                          "other_spec": other_spec}}
        (tmp / "harness.js").write_text(HARNESS)
        (tmp / "jobs.json").write_text(json.dumps(jobs))
        done = subprocess.run([node, str(tmp / "harness.js"), str(ENGINE), str(tmp / "jobs.json")],
                              capture_output=True, text=True)
        check("the engine runs under node", done.returncode == 0, done.stderr[-600:])
        if FAILURES:
            return stop()
        out = json.loads(done.stdout)

        # ---- 6 ----------------------------------------------------------------
        for number, (step, (rows, values, said)) in enumerate(zip(steps, want_small)):
            got = out["small"][number]
            check(f"6 step {number + 1} {json.dumps(step)}: the rows, what the controls read back, the words",
                  got["rows"] == rows and got["values"] == values and got["words"] == said and got["other"] == [],
                  json.dumps(got)[:300])
            twin_rows = table_view.evaluate(small, {"filters": got["filters"], "sort": []}, words)
            twin_read = table_view.read_controls(small_form["controls"], got["filters"])
            check(f"6 step {number + 1}: the twin gives the same",
                  twin_rows == rows and twin_read["values"] == values
                  and table_view.describe_view(small_form, got["filters"], {}) == said,
                  f"{twin_rows} {twin_read['values']}")
        check("6 a list where every value is ticked again, and a text box that is emptied, set no filter",
              out["small"][3]["filters"] == {} and out["small"][7]["filters"] == {}
              and out["small"][9]["filters"] == {})
        check("6 a list of terms sets a filter that names what joins the terms",
              out["small"][4]["filters"] == {"terms": {"kind": "not_in", "values": ["x"], "split": "&"}},
              str(out["small"][4]["filters"]))
        check("6 the values of a column with the number of rows that hold each",
              sorted((e["value"], e["count"]) for e in out["counts"]["kind"])
              == sorted((v, small["terms"].count(v)) for v in set(small["terms"])), str(out["counts"]["kind"]))

        # ---- 7 ----------------------------------------------------------------
        differ = []
        for number, job in enumerate(states):
            got = out["states"][number]
            state = {"filters": got["filters"], "sort": job["sort"]}
            twin = {"rows": table_view.evaluate(job["table"]["columns"], state, words),
                    "view": table_view.describe_view(job["form"], got["filters"], job["labels"]),
                    "named": table_view.named_sort(job["form"], job["sort"]),
                    "sort": table_view.describe_sort(job["form"], job["sort"], job["labels"])}
            for part in ("rows", "view", "named", "sort"):
                if got[part] != twin[part]:
                    differ.append((number, part, str(got[part])[:120], str(twin[part])[:120]))
        check(f"7 the engine and the twin agree on {len(states)} made-up states of the controls and the sorts "
              f"of the forms of the example", not differ, str(differ[:2]))
        check("7 the made-up states are neither all empty nor all whole, and a sort outside the menu is among them",
              sum(1 for g in out["states"] if g["rows"]) > 60
              and sum(1 for g, j in zip(out["states"], states)
                      if len(g["rows"]) < len(next(iter(j["table"]["columns"].values())))) > 60
              and any(g["named"] < 0 for g in out["states"]) and any(g["named"] >= 0 for g in out["states"]))
        check("7 a sort of the menu is said by its name, another column by column",
              all(len(g["sort"]) == 1 for g, j in zip(out["states"], states) if g["named"] >= 0 and j["sort"])
              and all(len(g["sort"]) == len(j["sort"]) for g, j in zip(out["states"], states) if g["named"] < 0))

        # ---- 8 ----------------------------------------------------------------
        want_log = [
            [False, False, "", None],                       # neither
            [True, False, "", None],                        # included
            [True, False, "", "made-up tier"],              # with a tier
            [False, True, "made-up reason", "made-up tier"],  # excluded: no longer included
            [False, True, "another reason", "made-up tier"],
            [True, False, "", "made-up tier"],              # included again: no longer excluded, the tier kept
            [False, True, "", "made-up tier"],              # excluded without a reason
            [False, False, "", "made-up tier"],             # neither again
            [False, False, "", "made-up tier"],             # a reason is of an excluded row only
        ]
        check("8 a row is included, excluded or neither, never two of them; the reason is of an excluded row; "
              "the tier the reader wrote is kept", out["log"] == want_log, json.dumps(out["log"]))
        check("8 the count is of the included rows; the excluded rows are listed beside them",
              out["counts"]["selection"] == [1, 1, ["c"], ["b"]], str(out["counts"]["selection"]))
        saved = out["saved"]
        check("8 the saved selection holds the excluded rows with their cells and reasons, and the tiers",
              saved["tables"] == {"t": [{"key": "b", "cells": {"c": "2"}}]}
              and saved["excluded"] == {"t": [{"key": "c", "cells": {"c": "3"}, "reason": "seen before"}]}
              and saved["tiers"] == {"t": {"a": "made-up tier", "b": ""}}, json.dumps(saved)[:400])
        check("8 loaded again: the same rows in the same states, an empty tier still a tier",
              out["back"] == [["b"], ["c"], "seen before", "", "made-up tier"], str(out["back"]))
        check("8 a selection without an excluded row and without a tier is the file it always was",
              out["plain"] == ["build", "case", "choices", "format", "saved", "tables"], str(out["plain"]))
        check("8 a file saved before there were three states is read",
              out["old"] == [["a"], []], str(out["old"]))
        check("8 a row a file holds as included and as excluded is included",
              out["both"] == [["a"], ["b"]], str(out["both"]))
        check("8 clearing the included rows of a table leaves its excluded rows",
              out["cleared"] == [0, ["c"]], str(out["cleared"]))
        check("8 the twin reads the saved file as a selection",
              final_report.once(saved["excluded"]["t"]) == saved["excluded"]["t"])

        # ---- 9 ----------------------------------------------------------------
        sections = {s["table"]: s for s in out["report"]["sections"]}
        calls = sections.get("calls") or {}
        check("9 the included rows in the order of the table, each with its tier where one was written",
              calls.get("rows") == [{"key": "r2", "cells": ["r2", "9"], "tier": "made-up tier"},
                                    {"key": "r1", "cells": ["r1", "5"]}, {"key": "r5", "cells": ["r5", "3"]}],
              json.dumps(calls.get("rows")))
        check("9 then the excluded rows in the same order, each with its reason; a tier is of an included row",
              calls.get("excluded") == [{"key": "r4", "cells": ["r4", "7"], "reason": ""},
                                        {"key": "r3", "cells": ["r3", "1"], "reason": "made-up reason"}],
              json.dumps(calls.get("excluded")))
        others = sections.get("others") or {}
        check("9 a table of which only rows were excluded has its section, without an included row",
              others.get("rows") == [] and others.get("excluded") == [
                  {"key": "o1", "cells": ["o1"], "reason": "of the other table"}], json.dumps(others)[:300])
        check("9 nothing missing, nothing changed",
              out["report"]["missing"] == [] and out["report"]["changed"] == [])
        check("9 an excluded row that is gone, and one of a table the report does not hold, are listed",
              {"table": "calls", "key": "not a row"} in out["gone"]
              and {"table": "a_table_not_held", "key": "k1"} in out["gone"], str(out["gone"]))

        # ---- 10 ---------------------------------------------------------------
        made = column_store.table_of(
            ["id", "text", "long"],
            {"id": [f"r{n}" for n in range(700)],
             "text": [rng.choice(["a", "b", "not assessed", ""]) for _ in range(700)],
             "long": ["x" * rng.randint(0, 300) + str(n) for n in range(700)]}, 700)
        data = tmp / "pieces"
        (data / "made").mkdir(parents=True)
        held = column_store.write_pieces(made, "made", data, ["id", "long"], 256)
        check("10 700 rows in pieces of 256: three files, named by their place",
              held["size"] == 256 and held["columns"] == ["id", "long"]
              and held["files"] == [f"made/rows/p{n:05d}.js" for n in range(3)], str(held["files"]))
        back, sizes = [], []
        for n, file in enumerate(held["files"]):
            table_id, number, rows = column_store.read_piece(data / file)
            sizes.append(len(rows))
            back += rows
            check(f"10 piece {n}: it names its table and its place", (table_id, number) == ("made", n))
        check("10 every cell read back, row r in piece r // 256 at r % 256",
              sizes == [256, 256, 188]
              and back == [[made.column("id")[r], made.column("long")[r]] for r in range(700)])
        first_text = (data / held["files"][0]).read_text()
        again = tmp / "pieces_again"
        (again / "made").mkdir(parents=True)
        column_store.write_pieces(made, "made", again, ["id", "long"], 256)
        check("10 written twice: the same bytes", (again / held["files"][0]).read_text() == first_text)
        packed = re.search(r'"([A-Za-z0-9+/=]+)"\)', first_text)
        check("10 a piece is the rows as JSON, packed with gzip, as text the page can hold",
              first_text.startswith(column_store.PIECE_CALL) and packed is not None
              and json.loads(gzip.decompress(base64.b64decode(packed.group(1)))) == back[:256],
              first_text[:60])

        # ---- 11 ---------------------------------------------------------------
        for spec in shown:
            tid, pieces = spec["id"], spec["pieces"]
            following = set((spec.get("following") or {}).get("columns") or [])
            by_row = spec["rows_only"]
            check(f"11 {tid}: the pieces hold every column that follows no choice",
                  pieces["columns"] == [n for n in spec["columns"] if n not in following]
                  and len(pieces["files"]) == -(-spec["rows"] // pieces["size"]), str(len(pieces["columns"])))
            check(f"11 {tid}: a column held by row only has no file by column, and is in the pieces",
                  bool(by_row) and all(n not in spec["files"] and n in pieces["columns"] for n in by_row)
                  and all(not (report / "data" / tid / f"{n}.js").exists() for n in by_row), str(by_row))
            by_column = column_store.read_columns(report / "data", tid, spec["files"], spec["rows"])
            rows = []
            for file in pieces["files"]:
                rows += column_store.read_piece(report / "data" / file)[2]
            differ = [n for i, n in enumerate(pieces["columns"])
                      if n in by_column and [r[i] for r in rows] != by_column[n]]
            check(f"11 {tid}: the cells of the pieces are the cells of the columns",
                  len(rows) == spec["rows"] and not differ, str(differ[:3]))
            at = pieces["columns"].index(by_row[0])
            listed = [r[at] for r in rows]
            check(f"11 {tid}: the column held by row only lists transcripts: entries of six fields, one of "
                  f"them the reported one",
                  any(all(len(e.split("|")) == 6 for e in cell.split(";"))
                      and sum("REPORTED" in e.split("|")[5].split("+") for e in cell.split(";")) == 1
                      for cell in listed if cell not in manifest["words"]), listed[0][:120])

        # ---- 12 ---------------------------------------------------------------
        name, rule_files = manifest["case"], manifest.get("rule_files") or {}
        handed = [part for n, read in sorted(rule_files.items())
                  for part in ("--rule-file", f"{n}=rules/{read['file']}")]

        def run_check(folder):
            return subprocess.run(
                [sys.executable, str(REPO / "bin" / "check_report_interactive.py"), "--case-report", folder,
                 "--inputs", "inputs.tsv", "--assets", "assets", "--vendor", str(VENDOR), "--case", name]
                + handed, cwd=case, capture_output=True, text=True)

        whole = run_check("report")
        check("12 the report of the example passes its check", whole.returncode == 0,
              (whole.stdout + whole.stderr)[-400:])
        spec = shown[0]
        piece = spec["pieces"]["files"][0]
        bent = case / "report_bent"
        shutil.copytree(report, bent)
        table_id, number, rows = column_store.read_piece(bent / "data" / piece)
        at = spec["pieces"]["columns"].index(spec["rows_only"][0])
        rows[0][at] = rows[0][at] + " changed"
        (bent / "data" / piece).write_text(column_store.piece_text(table_id, number, rows))
        said = run_check("report_bent")
        check("12 a cell changed in a piece of rows: the check fails and names the table and the column",
              said.returncode != 0 and spec["id"] in said.stdout + said.stderr
              and spec["rows_only"][0] in said.stdout + said.stderr, (said.stdout + said.stderr)[-400:])
        shutil.rmtree(bent)
        shutil.copytree(report, bent)
        (bent / "data" / piece).unlink()
        said = run_check("report_bent")
        check("12 a piece of rows that is not there: the check fails and names the table",
              said.returncode != 0 and spec["id"] in said.stdout + said.stderr,
              (said.stdout + said.stderr)[-400:])
        shutil.rmtree(bent)

        # ---- 13 ---------------------------------------------------------------
        made_spec = {"links": {}, "form": {
            "styles": {}, "labels": {"not_given": "nothing written"},
            "cells": {
                "row": [{"cell": "number", "heading": "#", "kind": "index", "columns": []},
                        {"cell": "what", "heading": "What", "kind": "first", "columns": ["a", "b"]},
                        {"cell": "tier", "heading": "Tier", "kind": "tier", "columns": []}],
                "excluded": [{"cell": "number", "heading": "#", "kind": "index", "columns": []},
                             {"cell": "what", "heading": "What", "kind": "first", "columns": ["a", "b"]},
                             {"cell": "why", "heading": "Why", "kind": "reason", "columns": []}]},
            "browser": {"marks": [
                {"name": "one", "places": ["head", "what"], "label": "said of {b}", "style": "warm",
                 "columns": ["b"], "test": {"column": "c", "stated": False,
                                            "filter": {"kind": "in", "values": ["yes"]}}},
                {"name": "two", "places": ["what"], "label": "stated", "style": "plain", "columns": [],
                 "test": {"column": "c", "stated": True}},
                {"name": "three", "places": ["foot"], "label": "never in a cell", "style": "cool",
                 "columns": [], "test": None}]}}}
        section = {"columns": [{"name": n, "label": n} for n in ("a", "b", "c")],
                   "rows": [{"key": "k1", "cells": ["A1", "B1", "yes"], "tier": "made-up tier"},
                            {"key": "k2", "cells": [".", "B2", "."]},
                            {"key": "k3", "cells": [".", "not assessed", "no"], "tier": ""}],
                   "excluded": [{"key": "k4", "cells": ["A4", "B4", "."], "reason": "made-up reason"},
                                {"key": "k5", "cells": ["A5", "B5", "."], "reason": ""}]}
        drawn = final_report.printed_form(made_spec, section, [".", "not assessed", ""])

        def texts(row):
            return [[(p["kind"], p["text"]) + ((p["look"],) if p["kind"] == "badge" else ()) for p in c["parts"]]
                    for c in row["cells"]]

        check("13 the headings of the form", drawn["headings"] == ["#", "What", "Tier"])
        check("13 the place of the row; the first column that states something; the tier; the marks that "
              "stand on the row, in the cell the form places them in",
              texts(drawn["rows"][0]) == [[("text", "1")],
                                          [("text", "A1"), ("badge", "said of B1", "warm"), ("badge", "stated", "plain")],
                                          [("text", "made-up tier")]], str(texts(drawn["rows"][0])))
        check("13 the second column where the first states nothing; no mark that does not stand; a row "
              "without a tier says so",
              texts(drawn["rows"][1]) == [[("text", "2")], [("text", "B2")], [("muted", "nothing written")]],
              str(texts(drawn["rows"][1])))
        check("13 where no column states anything, the first as it reads; an empty tier says so",
              texts(drawn["rows"][2]) == [[("text", "3")], [("muted", "."), ("badge", "stated", "plain")],
                                          [("muted", "nothing written")]], str(texts(drawn["rows"][2])))
        out_rows = final_report.printed_form(made_spec, section, [".", "not assessed", ""], part="excluded")
        check("13 the excluded rows in their own cells, each with its reason, counted from one",
              out_rows["headings"] == ["#", "What", "Why"]
              and [texts(r) for r in out_rows["rows"]] == [
                  [[("text", "1")], [("text", "A4")], [("text", "made-up reason")]],
                  [[("text", "2")], [("text", "A5")], [("muted", "nothing written")]]],
              str([texts(r) for r in out_rows["rows"]]))
        check("13 the place of a row is at the end of its cell, as a number is",
              drawn["rows"][0]["cells"][0]["end"] and not drawn["rows"][0]["cells"][1]["end"])

        # ---- 14 ---------------------------------------------------------------
        one, two = shown[0], shown[1]
        columns = {t["id"]: column_store.read_columns(report / "data", t["id"], t["files"], t["rows"],
                                                      list(dict.fromkeys(t["key"] + t["final_columns"])))
                   for t in shown}

        def entry(spec, row, **more):
            cells = columns[spec["id"]]
            return dict({"key": "|".join(cells[n][row] for n in spec["key"]),
                         "cells": {n: cells[n][row] for n in spec["final_columns"]}}, **more)

        marked = next(r for r in range(one["rows"]) if any(
            c["cell"] in m["places"] and (
                columns[one["id"]][m["test"]["column"]][r] not in manifest["words"] if m["test"]["stated"]
                else table_view.passes(m["test"]["filter"], columns[one["id"]][m["test"]["column"]][r]))
            for m in one["form"]["browser"]["marks"] for c in one["form"]["cells"]["row"]))
        plain_row = next(r for r in range(one["rows"]) if r != marked)
        excluded_row = next(r for r in range(one["rows"]) if r not in (marked, plain_row))
        selection = {
            "format": "case report selection, version 1", "case": name, "build": manifest["build"],
            "saved": "made up", "choices": {},
            "tables": {one["id"]: [entry(one, marked), entry(one, plain_row)]},
            "excluded": {one["id"]: [entry(one, excluded_row, reason="made-up reason <not markup>")],
                         two["id"]: [entry(two, 0, reason="")]},
            "tiers": {one["id"]: {entry(one, marked)["key"]: "made-up tier"}}}
        (case / "made.selection.json").write_text(json.dumps(selection))
        done = subprocess.run(
            [sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", "report",
             "--selection", "made.selection.json", "--out", "made.final_report.html",
             "--model", "made.final_report.json", "--strict"], cwd=case, capture_output=True, text=True)
        check("14 the final report of the example is written from a saved selection", done.returncode == 0,
              done.stderr[-400:])
        if done.returncode == 0:
            page = (case / "made.final_report.html").read_text()
            model = json.loads((case / "made.final_report.json").read_text())
            by_table = {s["table"]: s for s in model["sections"]}
            check("14 its model: the included rows with the tier of the one that has it, the excluded rows "
                  "with their reasons, a section for the table of which only a row was excluded",
                  sorted(r["key"] for r in by_table[one["id"]]["rows"])
                  == sorted(e["key"] for e in selection["tables"][one["id"]])
                  and [r.get("tier") for r in by_table[one["id"]]["rows"]
                       if r["key"] == entry(one, marked)["key"]] == ["made-up tier"]
                  and [(r["key"], r["reason"]) for r in by_table[one["id"]]["excluded"]]
                  == [(entry(one, excluded_row)["key"], "made-up reason <not markup>")]
                  and by_table[two["id"]]["rows"] == [] and len(by_table[two["id"]]["excluded"]) == 1,
                  json.dumps({k: [len(v["rows"]), len(v.get("excluded") or [])] for k, v in by_table.items()}))

            def printed(table, part):
                found = re.search(rf'<table data-table="{table}" data-form="browser" data-part="{part}">(.*?)</table>',
                                  page, flags=re.S)
                return found.group(1) if found else None

            rows_one, out_one = printed(one["id"], "row"), printed(one["id"], "excluded")
            check("14 the page: the table of the included rows in the cells of the form, with its headings",
                  rows_one is not None
                  and re.findall(r'<th scope="col">(.*?)</th>', rows_one)
                  == [c["heading"] for c in one["form"]["cells"]["row"]]
                  and len(re.findall(r"<tr data-key=", rows_one)) == 2, str(rows_one)[:200])
            check("14 the tier the reader wrote, and for the row without one the words of the form",
                  rows_one is not None and "made-up tier" in rows_one
                  and f'<span class="muted">{one["form"]["labels"]["not_given"]}</span>' in rows_one)
            check("14 a mark that stands on an included row is printed in its cell",
                  rows_one is not None and '<span class="badge ' in rows_one, str(rows_one)[:300])
            check("14 then the heading of the excluded rows with their number, and their table with the reason, "
                  "written as text",
                  out_one is not None
                  and f'data-part="excluded">{one["form"]["labels"]["excluded"]} (1)</h3>' in page
                  and "made-up reason &lt;not markup&gt;" in out_one
                  and re.findall(r'<th scope="col">(.*?)</th>', out_one)
                  == [c["heading"] for c in one["form"]["cells"]["excluded"]], str(out_one)[:300])
            check("14 the table of which only a row was excluded: its heading counts no row, no table of "
                  "included rows, the excluded row, the reason said to be not stated",
                  f'<h2>{two["title"]} (0)</h2>' in page and printed(two["id"], "row") is None
                  and printed(two["id"], "excluded") is not None
                  and two["form"]["labels"]["not_given"] in printed(two["id"], "excluded"))
            check("14 above each table the values that were in force",
                  all(f'<p class="view" data-table="{t["id"]}">{t["form"]["labels"]["in_force"]}: ' in page
                      for t in shown))
            check("14 the page holds no address with its scheme", not SCHEME.search(page))

        # ---- 15 ---------------------------------------------------------------
        # the files of the report's own, as its check takes them: not the
        # libraries it carries, which are held to their checksums
        hits = [rel for rel, path in check_report.own_files(report)
                if rel.endswith(check_report.TEXT_SUFFIXES) and SCHEME.search(path.read_text(errors="replace"))]
        check("15 no file of the built example that is the report's own holds an address with its scheme",
              not hits, str(hits[:5]))
        links = [x for t in shown for x in t["form"]["browser"]["links"]]
        check("15 the links of the example are held without their scheme; the page puts it before the address "
              "when a row is opened",
              bool(links) and all(not SCHEME.search(x["address"]) for x in links)
              and '"https:" + "/" + "/"' in (BUILDER / "assets" / "js" / "report_page.js").read_text())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return stop()


def stop():
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    print(f"test_report_variant_browser: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
