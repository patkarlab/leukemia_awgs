#!/usr/bin/env python3
"""
test_report_forms.py

Tests the tables of a case report that are not a plain open grid: a table
made from another table of the report and shown as events, with a header
line, cards, keys and a row of controls, and a table kept folded below it.

  bin/report_builder/report_config.py   reads the six asset tables of a form
  bin/report_builder/build_report.py    makes the table, its figures, its form
  bin/report_builder/check_report.py    works both out again from the report
  bin/report_builder/table_view.py      the controls, in Python
  bin/report_builder/assets/js/report_engine.js   the controls, in the page
  bin/report_builder/final_report.py, bin/render_final_report.py

The case and its asset tables are written here. Every value is made up. No
patient data. What the made table and the header line must hold is written
by hand below.

The asset tables
----------------
  1. they load                                the form of each table
  2. they are read together or not at all     five of the six are refused
  3. what is refused                          controls that do not start on
                                              the starting view; a column in
                                              a show button and in a lowest
                                              value; a kind of cell, a style,
                                              a shape that is not one; a word
                                              the page asks for that is not
                                              there; two header lines; a
                                              table made from a made table,
                                              or from a table of other kinds
The builder
-----------
  4. the case builds and passes the check
  5. the made table                           the rows and cells written by
                                              hand here, read from the data
                                              files of the report
  6. its links                                lead to the pages of the table
                                              it is made from
  7. the form in the manifest                 the header line and the cards
                                              with their figures; the keys;
                                              the controls; what the run
                                              stated (--state)
  8. the page                                 holds the header line, the
                                              cards, the three keys and the
                                              line of the folded table
     words in square brackets of a wording    stay where a figure in them is
                                              not 0, are left out where every
                                              one is 0
  9. what the builder refuses                 a cell of a column the table
                                              lacks; a cell of a column that
                                              is not printed in the final
                                              report; a figure that is not
                                              one; wording with a figure
                                              that is not given
The check
---------
 10. a made table that was changed; a header line that was changed; a card
     taken out of the page                    each fails, and says where
The controls: the page and Python agree
---------------------------------------
 11. the starting filters are read back as    the start button, the starting
     the values of the controls               lowest values
 12. each button, each lowest value, a value  the filters set, the rows left,
     typed, any                               the values in force in words
 13. a filter no control accounts for         named after the controls; the
                                              show buttons then read "a view
                                              of its own"
 14. two states with the same filters set     are the same state
     in another order
 15. the rows under group headings            the same order in the page and
                                              in Python
The final report
----------------
 16. the values in force are printed          as the page saved them with the
                                              selection; the engine under
                                              node and the command line agree
 17. the rows are printed in the form         both sides with start and end,
                                              the links to the IGV pages
                                              from where the page is written

node is taken from REPORT_TEST_ENV/bin (default: the environment on the
laboratory's server) or from the path. Without node this test fails and says
so.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ENGINE = BUILDER / "assets" / "js" / "report_engine.js"
VENDOR = REPO / "assets" / "vendor"
sys.path.insert(0, str(BUILDER))
sys.path.insert(0, str(REPO / "tests"))
import column_store  # noqa: E402
import event_table  # noqa: E402
import final_report  # noqa: E402
import igv_pages  # noqa: E402
import report_config as rc  # noqa: E402
import table_view  # noqa: E402
import test_report_builder as base  # noqa: E402

CASE = "CASE_ONE"
NO_PAGE = "no page drawn"
REFERENCE = "made-up reference"

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


write_tsv = base.write_tsv

# --------------------------------------------------------------------------
# the case, made up
# --------------------------------------------------------------------------
HEADER = ["rec", "ex", "jn", "chrom_a", "pos_a", "start_a", "end_a", "gene_a", "band_a",
          "chrom_b", "pos_b", "start_b", "end_b", "gene_b", "band_b", "names_end", "anchor",
          "reads", "callers", "name", "tier", "remark", "confirmed", "shown", "page_a", "page_b"]
RECORDS = [
    ["R1", "X1", "J1", "ctgA", "100", "98", "102", "LOCUSA", "Ap1", "ctgB", "500", "498", "502",
     "LOCUSB", "Bp1", "a", "LOCUSA", "9", "one,two", "t(A;B)", "top", "", "yes", "yes",
     "R1.A.html", "R1.B.html"],
    ["R2", "X1", "J2", "ctgB", "520", "518", "522", "LOCUSB", "Bp1", "ctgA", "130", "128", "132",
     "LOCUSA", "Ap1", "b", "LOCUSA", "20", "two,three", "", "", "matched in part", "no", "yes",
     "", ""],
    ["R3", "not applicable", "J3", "ctgC", "300", "298", "302", "LOCUSC", "Cp1", "ctgC", "900",
     "898", "902", "LOCUSD", "Cq1", "not applicable", "", "4", "one", "inv(C)", "low", "", "no",
     "no", "", ""],
    ["R4", "not applicable", "J4", "ctgA", "800", "798", "802", "LOCUSA", "Ap1", "ctgC", "50",
     "48", "52", "LOCUSE", "Cp1", "a", "LOCUSA", "2", "one", "", "", "", "no", "no", "", ""],
    ["R5", "not applicable", "J5", "ctgB", "10", "8", "12", "LOCUSF", "Bp1", "ctgB", "60", "58",
     "62", "LOCUSF", "Bp1", "not applicable", "", "not counted", "three", "", "", "", "no", "yes",
     "", ""],
]
REMOVED_HEADER = ["rec", "why"]
REMOVED = [["R9", "seen in many"]]

# The made table, by hand. The ids in the order they are first met; the
# records of X1 in lead order (most reads first): R2, then R1.
EVENT_IDS = ["X1", "J3", "J4", "J5"]
EXPECTED = {
    "event_id": EVENT_IDS,
    "records": ["2", "1", "1", "1"],
    "group": ["LOCUSA", "not applicable", "LOCUSA", "not applicable"],
    "group_rows": ["2", "not applicable", "2", "not applicable"],
    "a_name": ["LOCUSA", "LOCUSC", "LOCUSA", "LOCUSF"],
    "a_chrom": ["ctgA", "ctgC", "ctgA", "ctgB"],
    "a_from": ["98", "298", "798", "8"],
    "a_to": ["132", "302", "802", "12"],
    "b_name": ["LOCUSB", "LOCUSD", "LOCUSE", "LOCUSF"],
    "b_chrom": ["ctgB", "ctgC", "ctgC", "ctgB"],
    "b_from": ["498", "898", "48", "58"],
    "b_to": ["522", "902", "52", "62"],
    "name": ["t(A;B)", "inv(C)", "not stated", "not stated"],
    "tier": ["top", "low", "not stated", "not stated"],
    "tier_rank": ["1", "2", "not stated", "not stated"],
    "reads": ["20", "4", "2", "not stated"],
    "callers_n": ["3", "1", "1", "1"],
    "callers": ["two, three, one", "one", "one", "three"],
    "confirmed": ["yes", "no", "no", "no"],
    "flag": ["yes", "no", "no", "no"],
    "flag_reason": ["matched in part (1 of 2 records)", "none", "none", "none"],
    "shown": ["yes", "no", "no", "yes"],
    "page_a": ["R1.A.html", NO_PAGE, NO_PAGE, NO_PAGE],
    "at_a": ["100", "300", "800", "10"],
    "page_b": ["R1.B.html", NO_PAGE, NO_PAGE, NO_PAGE],
    "at_b": ["500", "900", "50", "60"],
    "record_rows": ["1,0", "2", "3", "4"],
    "record_sides": ["b,a", "a", "a", "a"],
}
HEADER_LINE = (f"4 events from 5 records · {REFERENCE} · one, two, three · "
               f"source {CASE}.records.tsv")
# Words in square brackets stay where a figure in them is not 0 ("of 4") and
# are left out where every figure in them is 0 (no top event is hidden).
CARDS = [["Shown", "2 of 4"], ["Named top", "t(A;B)"], ["Groups", "1"], ["Removed", "1 removed"]]
FOLDED_LINE = "Other records: all 5 records of the table."

SPECS = [
    ("event_id", "key"), ("records", "count"), ("group", "group"), ("group_rows", "group_size"),
    ("a_name", "side_a gene_?"), ("a_band", "side_a band_?"), ("a_chrom", "side_a chrom_?"),
    ("a_from", "side_a_min start_?"), ("a_to", "side_a_max end_?"),
    ("b_name", "side_b gene_?"), ("b_band", "side_b band_?"), ("b_chrom", "side_b chrom_?"),
    ("b_from", "side_b_min start_?"), ("b_to", "side_b_max end_?"),
    ("name", "named name"), ("tier", "named tier"), ("tier_rank", "rank tier"),
    ("reads", "max reads"), ("callers_n", "union_count callers"), ("callers", "union callers"),
    ("confirmed", "any confirmed = yes"), ("flag", "flag"), ("flag_reason", "flag_reason"),
    ("shown", "any shown = yes"), ("page_a", "page_a page_?"), ("at_a", "page_a_at page_? pos_?"),
    ("page_b", "page_b page_?"), ("at_b", "page_b_at page_? pos_?"),
    ("record_rows", "rows"), ("record_sides", "record_sides")]
LABELS = {"show": "Show", "include_shown": "Include all shown", "clear": "Clear included",
          "reset": "Reset view", "count": "{shown} of {rows} events shown · {included} included",
          "in_force": "In force", "any": "any", "more": "Show {n} more ({m} left)",
          "none_shown": "No event is shown.", "group": "{group} group", "partners": "{n} partners",
          "partners_of": "{n} of {m} partners", "flag": "flag",
          "many": "Include {n} rows?", "sorted": "sorted by",
          "whole_number": "a whole number", "custom": "a view of its own"}
TITLES = {"read": "How to read this table", "columns": "Column key", "detail": "Detail field key",
          "records": "Records of the event", "other": "Every other column"}


def write_assets(folder, change=None):
    """The asset tables of the made-up report. `change` may alter the rows
    of one of them before it is written: {file: function(rows)}."""
    change = change or {}
    tables = {}
    tables["tabs"] = (["tab", "order", "title", "first", "empty"], [
        ["events", 1, "Events", "yes", "No table of events was given."]])
    tables["inputs"] = (["kind", "scope", "path", "step", "required", "use", "tabs"], [
        ["records_table", "case", "made/{id}.records.tsv", "MAKE_RECORDS", "yes", "table", "events"],
        ["record_pages", "case", "pages/{id}/records/*", "DRAW_RECORDS", "no", "pages", "events"],
        ["removed_table", "case", "made/{id}.removed.tsv", "MAKE_RECORDS", "no", "table", "events"]])
    tables["words"] = (["word", "meaning"], [
        ["not assessed", "the step could not judge"],
        ["not applicable", "the column does not apply"],
        ["not counted", "nothing was counted"],
        ["not stated", "nothing is stated"],
        ["none", "there is none"]])
    tables["texts"] = (["text", "wording"], [
        ["final_statement", "This report proposes and signs off nothing."],
        ["no_page", NO_PAGE],
        ["not_run", "no file of this kind was given"]] + base.general_labels())
    tables["tables"] = (
        ["table", "tab", "order", "title", "kinds", "key_columns", "default_filter",
         "default_sort", "igv_pages", "about"], [
            ["events", "events", 1, "Events", "records_table", "event_id",
             "shown = yes; callers_n >= 1", "reads:desc", "none", "One row per event."],
            ["records", "events", 2, "Other records", "records_table", "rec", "none", "none",
             "igv/records=record_pages", "One row per record."],
            ["removed", "events", 3, "Removed", "removed_table", "rec", "none", "none", "none",
             "The records that were taken out."]])
    columns = [["events", name, n, name.replace("_", " ").capitalize(), "yes",
                "no" if name in ("record_rows", "record_sides") else "yes",
                {"page_a": "pages:igv/records; locus:a_chrom,at_a; text:Page A",
                 "page_b": "pages:igv/records; locus:b_chrom,at_b; text:Page B"}.get(name, "none"),
                f"What {name} holds."]
               for n, (name, _how) in enumerate(SPECS, 1)]
    columns += [["records", name, n, name.replace("_", " ").capitalize(), "yes", "yes",
                 {"page_a": "pages:igv/records; locus:chrom_a,pos_a; text:open",
                  "page_b": "pages:igv/records; locus:chrom_b,pos_b; text:open"}.get(name, "none"),
                 f"What {name} holds for a record."]
                for n, name in enumerate(HEADER, 1)]
    columns += [["removed", "rec", 1, "Record", "yes", "yes", "none", "The record."],
                ["removed", "why", 2, "Why", "yes", "yes", "none", "Why it was taken out."]]
    tables["columns"] = (
        ["table", "column", "order", "label", "shown", "final_report", "link", "meaning"], columns)
    tables["forms"] = (["table", "rule", "value", "about"], [
        ["events", "shape", "events", "Drawn as events."],
        ["events", "made_from", "records", "Made from the records."],
        ["events", "key", "ex or jn", "The id of an event."],
        ["events", "lead", "reads:desc", "Most reads first."],
        ["events", "sides", "chrom_?", "Where an end lies."],
        ["events", "side_a", "names:names_end; first:chrom_?,pos_?", "Which end is first."],
        ["events", "name", "name", "The column of the name."],
        ["events", "group", "anchor", "The group of an event."],
        ["events", "flag_stated", "remark", "A remark flags a record."],
        ["events", "nothing", "not stated", "The word for nothing."],
        ["events", "rows_drawn", "50", "Rows drawn at once."],
        ["events", "stat:records", "rows records", "The records."],
        ["events", "stat:events", "rows events", "The events."],
        ["events", "stat:source", "source records", "The file."],
        ["events", "stat:reference", "stated reference_one", "What the run states."],
        ["events", "stat:callers", "tokens records.callers", "The callers."],
        ["events", "stat:shown", "count shown = yes", "Events that start shown."],
        ["events", "stat:named", "names name where tier = top; shown = yes",
         "The top names that start shown."],
        ["events", "stat:named_hidden", "count tier = top; shown != yes",
         "The top events that do not start shown."],
        ["events", "stat:groups", "groups 2", "Groups of two or more."],
        ["events", "stat:removed", "rows removed", "Rows of another table."],
        ["records", "shape", "grid", "A plain grid."],
        ["records", "folded", "yes", "Kept folded."],
        ["records", "stat:records", "rows records", "The records."]])
    tables["event_columns"] = (["table", "column", "how", "about"],
                               [["events", name, how, "As made."] for name, how in SPECS])
    tables["form_cells"] = (
        ["table", "part", "cell", "order", "heading", "kind", "columns", "sort", "about"], [
            ["events", "row", "open", 1, "#", "open", "records", "none", "Opens the row."],
            ["events", "row", "pages", 2, "IGV", "pages", "page_a|page_b", "none", "The pages."],
            ["events", "row", "side_a", 3, "Side A", "side", "a_name|a_band|a_chrom|a_from|a_to",
             "none", "The first end."],
            ["events", "row", "side_b", 4, "Side B", "side", "b_name|b_band|b_chrom|b_from|b_to",
             "none", "The second end."],
            ["events", "row", "name", 5, "Name / tier", "named", "name|tier", "tier_rank:asc",
             "The name."],
            ["events", "row", "reads", 6, "Reads", "number", "reads", "reads:desc", "The reads."],
            ["events", "row", "callers", 7, "Callers", "count", "callers_n|callers",
             "callers_n:desc", "The callers."],
            ["events", "row", "confirmed", 8, "Confirmed", "badge", "confirmed", "none",
             "Whether it is confirmed."],
            ["events", "row", "flag", 9, "Flag", "flag", "flag|flag_reason", "none", "A flag."],
            ["events", "row", "include", 10, "Include", "include", "none", "none", "The tick."],
            ["events", "record", "record", 1, "Record", "text", "rec", "none", "Its id."],
            ["events", "record", "end_a", 2, "End at side A", "breakend",
             "gene_?|band_?|chrom_?|pos_?|start_?|end_?|page_?", "none", "Its first end."],
            ["events", "record", "end_b", 3, "End at side B", "breakend",
             "gene_?|band_?|chrom_?|pos_?|start_?|end_?|page_?", "none", "Its second end."],
            ["events", "record", "reads", 4, "Reads", "number", "reads", "none", "Its reads."]])
    tables["form_controls"] = (
        ["table", "control", "order", "kind", "label", "column", "value", "start", "about"], [
            ["events", "show", 1, "show", "Shown", "none", "shown = yes", "yes", "The start."],
            ["events", "show", 2, "show", "Top", "none", "tier = top", "no", "The top tier."],
            ["events", "show", 3, "show", "All", "none", "none", "no", "Every event."],
            ["events", "min_callers", 4, "steps", "Min callers", "callers_n", "1|2|3", "1",
             "Callers at least."],
            ["events", "min_reads", 5, "box", "Min reads", "reads", "any|3|5", "any",
             "Reads at least."]])
    texts = [["events", "header", 1, "line",
              "{events} events from {records} records · {reference} · {callers} · source {source}"],
             ["events", "card", 1, "Shown", "{shown}[ of {events}]"],
             ["events", "card", 2, "Named top", "{named}[ and {named_hidden} not shown]"],
             ["events", "card", 3, "Groups", "{groups}"],
             ["events", "card", 4, "Removed", "{removed} removed"],
             ["events", "read", 1, "Event", "One row per event."],
             ["events", "read", 2, "Sides", "Side A is the end a record names."],
             ["events", "unit", 1, "reads", "reads"],
             ["records", "folded", 1, "line", "Other records: all {records} records of the table."]]
    texts += [["events", "title", n, name, wording] for n, (name, wording) in enumerate(TITLES.items(), 1)]
    texts += [["events", "label", n, name, wording] for n, (name, wording) in enumerate(LABELS.items(), 1)]
    tables["form_texts"] = (["table", "part", "order", "name", "wording"], texts)
    tables["value_styles"] = (["table", "column", "value", "shown_as", "style", "rank"], [
        ["events", "tier", "top", "top", "strong", 1],
        ["events", "tier", "low", "low", "plain", 2],
        ["events", "confirmed", "yes", "confirmed", "good", 1],
        ["events", "confirmed", "no", "not confirmed", "plain", 2],
        ["records", "confirmed", "yes", "confirmed", "good", 1]])
    for name, (header, rows) in tables.items():
        rows = [list(r) for r in rows]
        if name in change:
            rows = change[name](rows)
            if rows is None:
                continue
        write_tsv(folder / f"report_{name}.tsv", header, rows)
    return folder


def write_case(root, version):
    made, pages = root / "made", root / "pages" / CASE / "records"
    records = write_tsv(made / f"{CASE}.records.tsv", HEADER, RECORDS)
    removed = write_tsv(made / f"{CASE}.removed.tsv", REMOVED_HEADER, REMOVED)
    pages.mkdir(parents=True)
    inputs = [("records_table", records), ("removed_table", removed)]
    for name in ("R1.A.html", "R1.B.html"):
        (pages / name).write_text(base.igv_page(version, name))
        inputs.append(("record_pages", pages / name))
    base.write_inputs(root / "inputs.tsv", inputs)
    return root / "inputs.tsv"


def build(inputs, assets, out, state=True):
    args = ["--case", CASE, "--panel", "made_up_panel", "--inputs", inputs, "--assets", assets,
            "--vendor", VENDOR, "--outdir", out]
    if state:
        args += ["--state", f"reference_one={REFERENCE}"]
    return base.run(BUILDER / "build_report.py", *args)


def gate(report, inputs, assets):
    return base.run(BUILDER / "check_report.py", "--report", report, "--inputs", inputs,
                    "--assets", assets, "--vendor", VENDOR, "--case", CASE)


def refused(folder):
    try:
        rc.ReportConfig(folder)
    except rc.ConfigError as exc:
        return str(exc)
    return None


def changed(rows, match, column, value):
    """The rows with one cell changed: the row whose first cells are `match`."""
    hit = 0
    for row in rows:
        if [str(c) for c in row[:len(match)]] == [str(m) for m in match]:
            row[column] = value
            hit += 1
    assert hit == 1, (match, hit)
    return rows


HARNESS = r"""
const E = require(process.argv[2]);
const fs = require("fs"), path = require("path");
const report = process.argv[3];
const asked = JSON.parse(fs.readFileSync(process.argv[4], "utf8"));
let manifest = null;
const payloads = {};
global.REPORT_DATA = {
  manifest: m => { manifest = m; },
  columns: (id, columns) => { payloads[id] = Object.assign(payloads[id] || {}, columns); }
};
eval(fs.readFileSync(path.join(report, "data", "manifest.js"), "utf8"));
const specs = manifest.tables.filter(t => t.status === "built"), tables = {};
specs.forEach(spec => {
  const files = [];
  spec.columns.forEach(n => { if (files.indexOf(spec.files[n]) < 0) { files.push(spec.files[n]); } });
  files.forEach(f => { eval(fs.readFileSync(path.join(report, "data", f), "utf8")); });
  const t = new E.Table({ id: spec.id, rows: spec.rows, columns: spec.columns, key: spec.key });
  spec.columns.forEach(n => {
    t.add(E.Column.fromPayload(n, payloads[spec.id][n], spec.rows, { words: manifest.words }));
  });
  tables[spec.id] = t;
});
const spec = specs.filter(s => s.id === asked.table)[0], table = tables[asked.table], form = spec.form;
function keys(rows) { return Array.from(rows).map(r => table.key(r)); }
const out = { steps: [], same: [], finals: [] };
const state = E.startingState(spec);
function say() {
  const rows = E.evaluate(table, state);
  const group = form.columns.group ? table.column(form.columns.group) : null;
  return { filters: JSON.parse(JSON.stringify(state.filters)), read: E.readControls(form.controls, state.filters),
           words: E.describeView(form, state.filters, spec.labels), keys: keys(rows),
           order: E.groupOrder(rows, group, manifest.words).map(g => [g.group, keys(g.rows)]),
           atStart: E.sameState(state, E.startingState(spec)) };
}
out.steps.push(say());
asked.steps.forEach(step => {
  if (step.filter) { state.filters[step.filter[0]] = step.filter[1]; }
  else if (step.sort) { state.sort = step.sort; }
  else { E.setControl(form.controls, state.filters, step.control, step.value); }
  out.steps.push(say());
});
asked.same.forEach(pair => { out.same.push(E.sameState(pair[0], pair[1])); });
asked.selections.forEach(data => {
  const selection = E.Selection.fromJSON(data, { case: manifest.case });
  out.finals.push(E.finalReport(tables, specs, selection));
});
process.stdout.write(JSON.stringify(out));
"""


def main():
    node = base.find_node()
    check("node is there to run the engine (REPORT_TEST_ENV, or node on the path)",
          node is not None)
    version = igv_pages.vendored(VENDOR)["igv.js"]["version"]

    with tempfile.TemporaryDirectory(prefix="report_forms_") as tmp:
        tmp = Path(tmp)
        assets = write_assets(tmp / "assets")
        inputs = write_case(tmp / "case", version)

        # ---- 1-3 ------------------------------------------------------------
        cfg = rc.ReportConfig(assets)
        check("1 the forms load: one table shown as events, one folded grid",
              set(cfg.forms) == {"events", "records"} and cfg.forms["events"]["shape"] == "events"
              and cfg.forms["events"]["made_from"] == "records"
              and cfg.forms["records"]["folded"] is True and cfg.forms["events"]["rows_drawn"] == 50,
              str({k: v["shape"] for k, v in cfg.forms.items()}))
        check("1 the controls start on the starting view of the table",
              rc.control_filters(cfg.forms["events"]["controls"])
              == {t["id"]: t for t in cfg.tables}["events"]["default_filters"])
        check("1 a sort cell gives the column and the direction of the first click",
              [c["sort"] for c in cfg.forms["events"]["cells"]["row"] if c["sort"]]
              == [{"column": "tier_rank", "dir": "asc"}, {"column": "reads", "dir": "desc"},
                  {"column": "callers_n", "dir": "desc"}])
        check("1 the six tables are among the files of the report's assets",
              all(any(str(p).endswith(f"report_{n}.tsv") for p in cfg.files.values())
                  for n in rc.FORM_FILES))
        got = refused(write_assets(tmp / "five", {"value_styles": lambda rows: None}))
        check("2 five of the six asset tables are refused, with the one that is not there",
              got is not None and "report_value_styles.tsv" in got, str(got))
        for name, change, word in (
                ("controls that do not start on the starting view",
                 {"form_controls": lambda r: changed(r, ["events", "min_callers"], 7, "2")},
                 "starting view"),
                ("a lowest value whose start is not one of its values",
                 {"form_controls": lambda r: changed(r, ["events", "min_callers"], 7, "7")},
                 "not one of its values"),
                ("a column both in a show button and in a lowest value",
                 {"form_controls": lambda r: changed(r, ["events", "min_reads"], 5, "shown")},
                 "both"),
                ("two start buttons",
                 {"form_controls": lambda r: changed(r, ["events", "show", 2], 7, "yes")},
                 "exactly one"),
                ("a kind of cell that is not one",
                 {"form_cells": lambda r: changed(r, ["events", "row", "reads"], 5, "gauge")},
                 "gauge"),
                ("a style that is not one",
                 {"value_styles": lambda r: changed(r, ["events", "tier", "top"], 4, "loud")},
                 "loud"),
                ("a shape that is not one",
                 {"forms": lambda r: changed(r, ["events", "shape"], 2, "cards")}, "shape"),
                ("a label the page asks for that is not there",
                 {"form_texts": lambda r: [x for x in r if x[3] != "in_force"]}, "in_force"),
                ("two header lines",
                 {"form_texts": lambda r: r + [["events", "header", 2, "second", "A second line."]]},
                 "one header"),
                ("a folded table without its line",
                 {"form_texts": lambda r: [x for x in r if x[1] != "folded"]}, "folded"),
                ("a table made from a table of other kinds",
                 {"forms": lambda r: changed(r, ["events", "made_from"], 2, "removed")}, "kinds"),
                ("a table made from itself",
                 {"forms": lambda r: changed(r, ["events", "made_from"], 2, "events")},
                 "not a table read from files"),
                ("a made table without columns",
                 {"event_columns": lambda r: []}, "no column"),
                ("a rule twice",
                 {"forms": lambda r: r + [["events", "lead", "reads:asc", "Again."]]}, "twice"),
                ("a form of a table that is not there",
                 {"forms": lambda r: r + [["no_such_table", "shape", "grid", "None."]]},
                 "no_such_table")):
            got = refused(write_assets(tmp / ("bad_" + re.sub(r"\W+", "_", name)), change))
            check(f"3 {name} is refused", got is not None and word in got, str(got))

        # ---- 4 --------------------------------------------------------------
        built = build(inputs, assets, tmp / "built" / "report")
        check("4 the case builds", built.returncode == 0, (built.stdout + built.stderr)[-600:])
        if built.returncode != 0:
            return finish()
        report = tmp / "moved"
        shutil.move(str(tmp / "built" / "report"), str(report))
        checked = gate(report, inputs, assets)
        check("4 and passes the check where it was moved to", checked.returncode == 0,
              (checked.stdout + checked.stderr)[-900:])
        manifest = final_report.read_manifest(report)
        entries = {t["id"]: t for t in manifest["tables"]}
        events = entries["events"]
        store = column_store.read_columns(report / "data", "events", events["files"], events["rows"])

        # ---- 5-6 ------------------------------------------------------------
        check("5 the made table has one row per event and the columns of the asset table",
              events["rows"] == 4 and events["columns"] == [n for n, _h in SPECS]
              and events.get("made_from") == "records", f"{events['rows']} {events['columns'][:4]}")
        for name, want in EXPECTED.items():
            check(f"5 column {name} of the made table, by hand", store[name] == want,
                  f"{store[name]} for {want}")
        check("5 no cell of the made table is empty",
              all(cell != "" for cells in store.values() for cell in cells))
        check("5 the starting view of the made table: the rows of the asset table's rule",
              events["default_rows"] == 2, str(events.get("default_rows")))
        links = events.get("links") or {}
        check("6 the links of the made table lead to the pages of the table it is made from",
              set(links) == {"page_a", "page_b"}
              and all(link["folder"] == "igv/records" for link in links.values())
              and (report / "igv" / "records" / "R1.A.html").is_file(), str(links))

        # ---- 7 --------------------------------------------------------------
        form = events["form"]
        check("7 the header line with its figures", form["header"] == HEADER_LINE, form["header"])
        check("7 the cards with their figures",
              [[c["label"], c["value"]] for c in form["cards"]] == CARDS, str(form["cards"]))
        check("7 how to read the table, the titles, the labels and the units",
              form["read"] == [["Event", "One row per event."],
                               ["Sides", "Side A is the end a record names."]]
              and form["titles"] == TITLES and form["labels"] == LABELS
              and form["units"] == {"reads": "reads"})
        check("7 the column key: each cell of a row with what it is about",
              form["column_key"][:3] == [["#", "Opens the row."], ["IGV", "The pages."],
                                         ["Side A", "The first end."]]
              and len(form["column_key"]) == 10, str(form["column_key"][:3]))
        check("7 the detail field key: every column of the table it is made from",
              [d[1] for d in form["detail_key"]] == HEADER
              and form["detail_key"][0] == ["Rec", "rec", "What rec holds for a record."],
              str(form["detail_key"][0]))
        check("7 the controls, the cells and the styles are those of the asset tables",
              form["controls"] == cfg.forms["events"]["controls"]
              and form["cells"] == cfg.forms["events"]["cells"]
              and form["styles"] == cfg.styles["events"]
              and form["record_styles"] == cfg.styles["records"])
        check("7 the columns the page reads the groups and the records from",
              form["columns"] == {"group": "group", "group_size": "group_rows",
                                  "rows": "record_rows", "sides": "record_sides"},
              str(form["columns"]))
        check("7 what the run stated is in the manifest",
              manifest.get("stated") == {"reference_one": REFERENCE}, str(manifest.get("stated")))
        check("7 the folded table has its line", entries["records"]["form"]["line"] == FOLDED_LINE
              and entries["records"]["form"]["folded"] is True
              and entries["removed"]["form"]["shape"] == "grid"
              and entries["removed"]["form"]["folded"] is False
              and entries["removed"]["form"]["controls"] == [], str(entries["records"].get("form")))
        unstated = build(inputs, assets, tmp / "unstated" / "report", state=False)
        check("7 a figure the run did not state reads 'not stated'",
              unstated.returncode == 0
              and "not stated" in {t["id"]: t for t in final_report.read_manifest(
                  tmp / "unstated" / "report")["tables"]}["events"]["form"]["header"],
              (unstated.stdout + unstated.stderr)[-300:])

        # ---- 8 --------------------------------------------------------------
        page = (report / "index.html").read_text()
        check("8 the page holds the header line", HEADER_LINE.replace("·", "·") in page)
        check("8 and each card with its value",
              all(label in page and value in page for label, value in CARDS))
        check("8 and the three keys, folded",
              all(f'data-key="{key}"' in page for key in ("read", "columns", "detail"))
              and all(title in page for title in list(TITLES.values())[:3]))
        check("8 and the line of the folded table", FOLDED_LINE in page and "data-folded" in page)

        # ---- 9 --------------------------------------------------------------
        for name, change, word in (
                ("a cell of a column the table lacks",
                 {"form_cells": lambda r: changed(r, ["events", "row", "reads"], 6, "no_such")},
                 "no_such"),
                ("a cell of a column that is not printed in the final report",
                 {"columns": lambda r: changed(r, ["events", "reads"], 5, "no")}, "final report"),
                ("a record cell of a column the source lacks",
                 {"form_cells": lambda r: changed(r, ["events", "record", "reads"], 6, "no_such")},
                 "no_such"),
                ("a figure that is not one",
                 {"forms": lambda r: changed(r, ["events", "stat:groups"], 2, "median reads")},
                 "median"),
                ("wording with a figure that is not given",
                 {"form_texts": lambda r: changed(r, ["events", "card", 1], 4, "{no_such_figure}")},
                 "no_such_figure"),
                ("wording with square brackets that name no figure",
                 {"form_texts": lambda r: changed(r, ["events", "card", 1], 4, "{shown}[ of all]")},
                 "square brackets"),
                ("wording with a figure in square brackets that is not given",
                 {"form_texts": lambda r: changed(r, ["events", "card", 1], 4,
                                                  "{shown}[ of {no_such_figure}]")},
                 "no_such_figure"),
                ("a way to make a column that is not one",
                 {"event_columns": lambda r: changed(r, ["events", "reads"], 2, "median reads")},
                 "median")):
            folder = write_assets(tmp / ("build_" + re.sub(r"\W+", "_", name)), change)
            done = build(inputs, folder, tmp / ("out_" + re.sub(r"\W+", "_", name)) / "report")
            check(f"9 {name} stops the builder", done.returncode != 0
                  and word in (done.stdout + done.stderr), (done.stdout + done.stderr)[-300:])

        # ---- 10 -------------------------------------------------------------
        def tampered(name, change):
            copy = tmp / f"tampered_{name}"
            shutil.copytree(report, copy)
            change(copy)
            done = gate(copy, inputs, assets)
            return done.returncode, done.stdout + done.stderr

        def swap_cell(copy):
            path = copy / "data" / events["files"]["reads"]
            text = path.read_text()
            assert '"20"' in text, text[:300]
            path.write_text(text.replace('"20"', '"21"', 1))

        code, said = tampered("cell", swap_cell)
        check("10 a made table that was changed fails the check, and the check says which",
              code != 0 and "events" in said and "reads" in said, said[-400:])
        code, said = tampered("header", lambda copy: base.change_manifest(
            copy, lambda m: base.table_of(m, "events")["form"].update(header="Another line.")))
        check("10 a header line that was changed fails the check",
              code != 0 and "events" in said and "form" in said, said[-400:])

        def drop_card(copy):
            path = copy / "index.html"
            text = path.read_text()
            assert "1 removed" in text
            path.write_text(text.replace("1 removed", "0 removed"))

        code, said = tampered("card", drop_card)
        check("10 a card taken out of the page fails the check", code != 0 and "card" in said,
              said[-400:])

        # ---- 11-15: the page and Python ---------------------------------------
        low3 = {"kind": "range", "min": 3, "max": None, "words": "keep"}
        steps = [{"control": "show", "value": 2}, {"control": "min_callers", "value": 3},
                 {"control": "min_callers", "value": 1}, {"control": "min_reads", "value": 3},
                 {"control": "min_reads", "value": 17}, {"control": "min_reads", "value": None},
                 {"control": "show", "value": 1}, {"control": "show", "value": 0},
                 {"filter": ["a_chrom", {"kind": "in", "values": ["ctgA"]}]},
                 {"filter": ["shown", {"kind": "in", "values": ["no"]}]},
                 {"control": "show", "value": 2}, {"sort": [{"column": "reads", "dir": "asc"}]}]
        start = {"filters": events["default_filters"], "sort": events["default_sort"],
                 "shown": events["default_columns"]}
        turned = dict(start, filters=dict(reversed(list(events["default_filters"].items()))))
        other = dict(start, filters=dict(events["default_filters"], callers_n=low3))
        view = {"filters": {"callers_n": {"kind": "range", "min": 2, "max": None, "words": "keep"},
                            "reads": low3, "shown": {"kind": "in", "values": ["no"]}}, "sort": []}
        selection = {"format": final_report.FORMAT, "case": CASE, "build": manifest["build"],
                     "saved": "", "choices": {"views": {"events": view}},
                     "tables": {"events": [{"key": "X1", "cells": {}}, {"key": "J4", "cells": {}}],
                                "records": [{"key": "R3", "cells": {}}]}}
        no_view = dict(selection, choices={})
        three = {"events": [{"key": "J4", "cells": {}}, {"key": "X1", "cells": {}},
                            {"key": "J3", "cells": {}}]}
        by_reads = dict(selection, tables=three, choices={"views": {"events": {
            "filters": {}, "sort": [{"column": "reads", "dir": "asc"}]}}})
        by_tier = dict(selection, tables=three, choices={"views": {"events": {
            "filters": {}, "sort": [{"column": "tier_rank", "dir": "asc"},
                                    {"column": "no_such_column", "dir": "asc"}]}}})
        unsorted = dict(selection, tables=three, choices={"views": {"events": {
            "filters": {}, "sort": []}}})
        start_sort = dict(selection, tables=three, choices={})
        asked = tmp / "asked.json"
        asked.write_text(json.dumps({"table": "events", "steps": steps,
                                     "same": [[start, turned], [start, other]],
                                     "selections": [selection, no_view, by_reads, by_tier,
                                                    unsorted, start_sort]}))
        harness = tmp / "harness.js"
        harness.write_text(HARNESS)
        ran = subprocess.run([node or "node", str(harness), str(ENGINE), str(report), str(asked)],
                             capture_output=True, text=True)
        check("11 the engine runs under node", ran.returncode == 0, ran.stderr[-600:])
        if ran.returncode != 0:
            return finish()
        seen = json.loads(ran.stdout)

        controls = form["controls"]
        labels = events["labels"]
        full = {name: store[name] for name in store}

        def python_side(filters, sort):
            rows = table_view.evaluate(full, {"filters": filters, "sort": sort}, manifest["words"])
            groups = {r: (None if store["group"][r] in manifest["words"] else store["group"][r])
                      for r in rows}
            return {"read": table_view.read_controls(controls, filters),
                    "words": table_view.describe_view(form, filters, labels),
                    "keys": [store["event_id"][r] for r in rows],
                    "order": [[g, [store["event_id"][r] for r in rs]]
                              for g, rs in event_table.group_order(rows, groups)]}

        first = seen["steps"][0]
        check("11 the starting filters are read back: the start button and the starting values",
              first["read"] == {"show": 0, "values": {"min_callers": 1, "min_reads": None},
                                "other": []} and first["atStart"] is True, str(first["read"]))
        check("11 the values in force at the start, in words",
              first["words"] == ["Show: Shown", "Min callers 1", "Min reads any"],
              str(first["words"]))
        check("11 the rows at the start: the starting view in its order",
              first["keys"] == ["X1", "J5"], str(first["keys"]))
        by_hand = [
            (["X1", "J3", "J4", "J5"], ["Show: All", "Min callers 1", "Min reads any"]),
            (["X1"], ["Show: All", "Min callers 3", "Min reads any"]),
            (["X1", "J3", "J4", "J5"], ["Show: All", "Min callers 1", "Min reads any"]),
            (["X1", "J3", "J5"], ["Show: All", "Min callers 1", "Min reads 3"]),
            (["X1", "J5"], ["Show: All", "Min callers 1", "Min reads 17"]),
            (["X1", "J3", "J4", "J5"], ["Show: All", "Min callers 1", "Min reads any"]),
            (["X1"], ["Show: Top", "Min callers 1", "Min reads any"]),
            (["X1", "J5"], ["Show: Shown", "Min callers 1", "Min reads any"]),
            (["X1"], ["Show: Shown", "Min callers 1", "Min reads any", "A chrom is ctgA"]),
            (["J4"], ["Show: a view of its own", "Min callers 1", "Min reads any", "Shown is no",
                      "A chrom is ctgA"]),
            (["X1", "J4"], ["Show: All", "Min callers 1", "Min reads any", "A chrom is ctgA"]),
            (["J4", "X1"], ["Show: All", "Min callers 1", "Min reads any", "A chrom is ctgA"]),
        ]
        sort = events["default_sort"]
        for number, (step, got, (want_keys, want_words)) in enumerate(
                zip(steps, seen["steps"][1:], by_hand), 1):
            if "sort" in step:
                sort = step["sort"]
            mine = python_side(got["filters"], sort)
            what = json.dumps(step)
            check(f"12 step {number} {what}: the rows left, by hand", got["keys"] == want_keys,
                  f"{got['keys']} for {want_keys}")
            check(f"12 step {number}: the values in force in words, by hand",
                  got["words"] == want_words, f"{got['words']} for {want_words}")
            check(f"12 step {number}: Python reads the same controls, words, rows and order",
                  mine["read"] == got["read"] and mine["words"] == got["words"]
                  and mine["keys"] == got["keys"] and mine["order"] == got["order"],
                  f"{mine} / {got}")
        check("12 a number typed that is not a button is a lowest value like any other",
              seen["steps"][5]["read"]["values"]["min_reads"] == 17)
        check("12 a row without a number is kept by a lowest value",
              "J5" in seen["steps"][4]["keys"])
        check("13 a filter no control accounts for is named after the controls",
              seen["steps"][9]["read"]["other"] == ["a_chrom"]
              and seen["steps"][10]["read"] == {"show": -1, "other": ["shown", "a_chrom"],
                                                "values": {"min_callers": 1, "min_reads": None}},
              str(seen["steps"][10]["read"]))
        check("13 back on a show button, the filter of its column is the button's again",
              seen["steps"][11]["read"]["show"] == 2 and "shown" not in seen["steps"][11]["filters"])
        check("14 the same filters set in another order are the same state; others are not",
              seen["same"] == [True, False] and seen["steps"][8]["atStart"] is True
              and seen["steps"][1]["atStart"] is False, str(seen["same"]))
        check("15 under group headings the rows of a group stand together, at the first of them",
              seen["steps"][1]["order"] == [["LOCUSA", ["X1", "J4"]], [None, ["J3"]], [None, ["J5"]]],
              str(seen["steps"][1]["order"]))
        check("15 and stay together when the table is sorted another way",
              seen["steps"][12]["order"] == [["LOCUSA", ["J4", "X1"]]], str(seen["steps"][12]["order"]))

        # ---- 16-17 ------------------------------------------------------------
        model = final_report.final_model(manifest, report, selection)
        check("16 the final report of the command line is the one of the engine",
              model == seen["finals"][0], f"{json.dumps(model)[:400]} / {json.dumps(seen['finals'][0])[:400]}")
        section = model["sections"][0]
        check("16 the values in force are those saved with the selection",
              section["table"] == "events"
              and section["view"] == ["Show: a view of its own", "Min callers 2", "Min reads 3",
                                      "Shown is no"],
              str(section.get("view")))
        check("16 a table that is a plain grid states its view as well: none saved, none known",
              model["sections"][1]["view"] is None, str(model["sections"][1].get("view")))
        bare = final_report.final_model(manifest, report, no_view)
        check("16 a selection saved without its views: the view is not known, in both",
              bare["sections"][0]["view"] is None and bare == seen["finals"][1])

        # ---- 16b: the order of the rows is the order of the table ------------
        def final_keys(chosen):
            model = final_report.final_model(manifest, report, chosen)
            return model, [r["key"] for r in model["sections"][0]["rows"]]

        ordered = [("the table sorted by reads, lowest first", by_reads, ["J4", "J3", "X1"],
                    ["sorted by Reads \u25b2"]),
                   ("the table sorted by tier; a column the table lacks is passed over",
                    by_tier, ["X1", "J3", "J4"],
                    ["sorted by Name / tier \u25b2"]),
                   ("a table the reader took the sort from: the rows as they stand in it",
                    unsorted, ["X1", "J3", "J4"], [])]
        for number, (what, chosen, want, words) in enumerate(ordered, 2):
            model, got = final_keys(chosen)
            check(f"16b {what}", got == want, f"{got} for {want}")
            check(f"16b {what}: the sort is said after the values in force",
                  model["sections"][0]["view"][3:] == words, str(model["sections"][0]["view"]))
            check(f"16b {what}: the engine gives the same final report",
                  model == seen["finals"][number],
                  f"{json.dumps(model)[:300]} / {json.dumps(seen['finals'][number])[:300]}")
        model, got = final_keys(start_sort)
        check("16b no view saved: the starting sort of the table (most reads first)",
              got == ["X1", "J3", "J4"] and model["sections"][0]["view"] is None
              and model == seen["finals"][5], str(got))

        printed = final_report.printed_form(events, section, manifest["words"], "the_report/")
        check("17 the rows are printed in the form: the cells of a row but the controls",
              printed["headings"] == ["IGV", "Side A", "Side B", "Name / tier", "Reads", "Callers",
                                      "Confirmed", "Flag"]
              and [r["key"] for r in printed["rows"]] == ["X1", "J4"], str(printed["headings"]))
        cells = {c["cell"]: c["parts"] for c in printed["rows"][0]["cells"]}
        check("17 a side: the name, the band, then the chromosome with start and end",
              [p["text"] for p in cells["side_a"]] == ["LOCUSA", "Ap1", "ctgA:98-132"]
              and [p["text"] for p in cells["side_b"]] == ["LOCUSB", "Bp1", "ctgB:498-522"],
              str(cells["side_a"]))
        check("17 the links to the IGV pages, from where the page is written, at the place of each end",
              [(p["text"], p.get("href")) for p in cells["pages"] if p["kind"] == "link"]
              == [("Page A", "the_report/igv/records/R1.A.html#at=ctgA:100"),
                  ("Page B", "the_report/igv/records/R1.B.html#at=ctgB:500")], str(cells["pages"]))
        check("17 the name with its tier, the reads with their unit, the callers, the flag with its reason",
              [(p["kind"], p["text"]) for p in cells["name"]] == [("strong", "t(A;B)"), ("badge", "top")]
              and cells["reads"][0]["text"] == "20 reads"
              and [p["text"] for p in cells["callers"]] == ["3", "two, three, one"]
              and [(p["kind"], p["text"]) for p in cells["flag"]]
              == [("flag", "flag"), ("small", "matched in part (1 of 2 records)")],
              f"{cells['name']} {cells['reads']} {cells['callers']} {cells['flag']}")
        other_row = {c["cell"]: c["parts"] for c in printed["rows"][1]["cells"]}
        check("17 a row without a page says so for each end, with the place",
              [p["text"] for p in other_row["pages"]]
              == [f"Page A: {NO_PAGE}", "ctgA:800", f"Page B: {NO_PAGE}", "ctgC:50"],
              str(other_row["pages"]))
        saved = tmp / "saved.selection.json"
        saved.write_text(json.dumps(selection))
        out = tmp / "elsewhere" / "final.html"
        out.parent.mkdir()
        done = base.run(REPO / "bin" / "render_final_report.py", "--report", report,
                        "--selection", saved, "--out", out, "--strict")
        check("17 the command writes the page", done.returncode == 0 and out.is_file(),
              (done.stdout + done.stderr)[-400:])
        if out.is_file():
            text = out.read_text()
            check("17 the page of the command prints the values in force",
                  "In force: Show: a view of its own · Min callers 2 · Min reads 3 · Shown is no"
                  in text,
                  text[text.find("In force"):][:160])
            check("17 and the rows in the form, with links that hold from where it was written",
                  'data-form="events"' in text and "ctgA:98-132" in text.replace("<wbr>", "")
                  and re.search(r'href="\.\./moved/igv/records/R1\.A\.html#at=ctgA:100"', text)
                  is not None, str(re.findall(r'href="[^"]*R1[^"]*"', text)[:2]))
            check("17 and holds no internet address", base.ADDRESS.search(text) is None)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
