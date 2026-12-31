#!/usr/bin/env python3
"""
test_report_links.py

Tests what ties the tables of a report of a case together: a table on which
the reader chooses one row, the tables that follow that choice, the pictures
of rows, and the parts of a tab (bin/report_builder).

Every value is made up: a case that never was, with three "guesses", the
"parts" each guess is made of, a part that belongs to every guess, and a
drawing of two of the guesses. No patient data.

The builder
-----------
  1. the table on which a row is chosen   the row the report starts on is
                                          the cell of the one-row file; the
                                          manifest says where it is from
  2. without that file                    the row that meets the condition
                                          of the rule
  3. where neither names one row          the builder refuses the case
  4. a table that follows                 holds the rows of every file, each
                                          with the row it belongs to
  5. the pictures of rows                 copied into the report, named by
                                          the cell of their row; a row
                                          without a picture has none
  6. the parts of the tab                 each table stands in its part, the
                                          first part in view; a table in no
                                          part, or in two, is refused
  7. a file of a later kind not given     is "not run", and the page says so
The check
---------
  8. the report as built                  passes
  9. a starting row, a picture or a       each fails the check, which says
     part that were changed after the     where
     build
 10. a part that belongs to no guess      fails the check
The final report
----------------
 11. nothing included                     the chosen row is stated, with its
                                          lines; no table
 12. parts of two guesses included        the parts of the chosen guess are
                                          printed; the others are listed as
                                          belonging to another choice
 13. another row chosen in the selection  it is the one stated, beside the
                                          row the report started on
 14. an included row with a picture       names no picture: including a row
                                          does not include what is drawn of it
 15. a chosen row that is gone            is listed as missing
 16. the engine of the page (node)        gives the same model as Python
 17. the command line                     prints the choice, what a rerun
                                          needs and the rows of another
                                          choice, and no picture; --strict
                                          fails on rows of another choice

node is taken from REPORT_TEST_ENV/bin (default: the environment on the
laboratory's server) or from the path. Without node this test fails and says
so.

Usage
-----
  python3 tests/test_report_links.py
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tests"))
import test_report_builder as base  # noqa: E402

BUILDER = base.BUILDER
sys.path.insert(0, str(BUILDER))
import final_report  # noqa: E402
import report_config  # noqa: E402
import tab_parts  # noqa: E402

CASE = "CASE_TWO"
PASSES = 0
FAILURES = []

# One pixel, as a picture file.
PNG_ONE = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {detail}")


def write_assets(folder, parts=None):
    folder.mkdir(parents=True)
    tsv = base.write_tsv
    tsv(folder / "report_tabs.tsv", report_config.TAB_COLUMNS, [
        ["states", 1, "States", "yes", "No table of states was given."]])
    tsv(folder / "report_inputs.tsv", report_config.INPUT_COLUMNS, [
        ["guesses", "case", "made/{id}.guesses.tsv", "MAKE_GUESSES", "yes", "table", "states"],
        ["guess_taken", "case", "made/{id}.guess_taken.tsv", "TAKE_GUESS", "yes", "facts", "states"],
        ["guess_parts", "case", "made/{id}.g*.parts.tsv", "MAKE_GUESSES", "yes", "table", "states"],
        ["guess_drawing", "case", "made/{id}.g*.drawing.png", "DRAW_GUESSES", "no", "picture", "states"],
        ["guesses_apart", "case", "made/{id}.guesses_apart.tsv", "MAKE_GUESSES", "no", "listed", "states"],
        ["marks", "case", "made/{id}.marks.tsv", "DRAW_GUESSES", "no", "table", "states"],
        ["others", "case", "made/{id}.others.tsv", "MAKE_OTHERS", "no", "table", "states"]])
    tsv(folder / "report_words.tsv", report_config.WORD_COLUMNS, [
        ["not assessed", "the step could not judge"],
        ["not applicable", "the column does not apply"]])
    tsv(folder / "report_texts.tsv", ["text", "wording"], [
        ["final_statement", "This report proposes and signs off nothing."],
        ["no_page", "no page drawn"],
        ["not_run", "no file of this kind was given"]] + base.general_labels())
    tsv(folder / "report_tables.tsv", report_config.TABLE_COLUMNS, [
        ["guesses", "states", 1, "Guesses", "guesses", "guess", "none", "none", "none",
         "One row per guess."],
        ["parts", "states", 3, "Parts", "guess_parts", "source_label|chrom|start", "none", "none",
         "none", "The parts of the chosen guess."],
        ["others", "states", 4, "Others", "others", "name", "none", "none", "none",
         "A table that follows nothing."],
        ["marks", "states", 5, "Marks", "marks", "chrom|pos", "none", "none", "none",
         "What was measured."]])
    tsv(folder / "report_columns.tsv", report_config.COLUMN_COLUMNS, [
        ["guesses", "guess", 1, "Guess", "yes", "yes", "result", "none", "The number of the guess."],
        ["guesses", "best", 2, "Best", "yes", "no", "result", "none", "yes on the best guess."],
        ["guesses", "line_one", 3, "First line", "yes", "yes", "result", "none", "The guess in one line."],
        ["guesses", "line_two", 4, "Second line", "yes", "yes", "result", "none", "The guess in another."],
        ["guesses", "weight", 5, "Weight", "yes", "no", "result", "none", "How heavy the guess is."],
        ["parts", "source_label", 1, "Guess", "no", "yes", "result", "none", "The guess the part belongs to."],
        ["parts", "chrom", 2, "Contig", "yes", "yes", "result", "none", "Where the part lies."],
        ["parts", "start", 3, "Start", "yes", "yes", "result", "none", "Where it starts."],
        ["parts", "end", 4, "End", "yes", "yes", "result", "none", "Where it ends."],
        ["parts", "level", 5, "Level", "yes", "yes", "result", "none", "The level the guess gives it."],
        ["parts", "state", 6, "State", "yes", "yes", "result", "none", "up, down or same."],
        ["others", "name", 1, "Name", "yes", "yes", "result", "none", "The name of the row."],
        ["marks", "chrom", 1, "Contig", "yes", "yes", "result", "none", "Where the mark lies."],
        ["marks", "pos", 2, "Place", "yes", "yes", "result", "none", "Its place."]])
    tsv(folder / "report_forms.tsv", report_config.FORM_COLUMNS, [
        ["guesses", "shape", "grid", "A plain table on which one row is chosen."],
        ["guesses", "choice", "guess", "The reader chooses a guess."],
        ["guesses", "choice_start", "guess_taken.guess else best = yes", "Where the page starts."],
        ["guesses", "choice_lines", "line_one|line_two", "The lines of the chosen guess."],
        ["guesses", "choice_cards", "weight", "One card."],
        ["guesses", "pictures", "guess_drawing by guess or guesses_apart", "The drawing of a guess."],
        ["parts", "shape", "grid", "A plain table."],
        ["parts", "follows", "guesses by source_label or all", "The parts of the chosen guess, and those of every guess."]])
    tsv(folder / "report_event_columns.tsv", report_config.EVENT_COLUMN_COLUMNS, [])
    tsv(folder / "report_form_cells.tsv", report_config.CELL_COLUMNS, [])
    tsv(folder / "report_form_controls.tsv", report_config.CONTROL_COLUMNS, [
        ["parts", "show", 1, "show", "All", "not applicable", "none", "yes", "Every part."],
        ["parts", "show", 2, "show", "Changed", "not applicable", "state = up | down", "no",
         "The parts that are up or down."]])
    tsv(folder / "report_form_texts.tsv", report_config.FORM_TEXT_COLUMNS, [
        ["guesses", "label", 1, "chosen", "Chosen guess"],
        ["guesses", "label", 2, "chosen_other", "chosen here; the step took guess {start}"],
        ["guesses", "label", 3, "rerun", "For a rerun write {key} into the sheet"],
        ["guesses", "label", 4, "choice_word", "guess"],
        ["guesses", "label", 5, "picture", "The drawing of the guess"]])
    tsv(folder / "report_value_styles.tsv", report_config.STYLE_COLUMNS, [
        ["parts", "state", "up", "up", "strong", 1],
        ["parts", "state", "down", "down", "cool", 2],
        ["parts", "state", "same", "same", "text", 3]])
    tsv(folder / "report_tab_parts.tsv", tab_parts.COLUMNS, parts or [
        ["states", "first", 1, "Guesses", "guesses|parts"], ["states", "second", 2, "The rest", "others|marks"]])


GUESS_HEADER = ["guess", "best", "line_one", "line_two", "weight", "remark"]
GUESSES = [["1", "no", "one <first>", "ONE(1)", "2.5", "x"],
           ["2", "yes", "two & more", "TWO(2)", "4", "y"],
           ["3", "no", "three", "THREE(3)", "not assessed", "z"]]
PART_HEADER = ["chrom", "start", "end", "level", "state"]
PARTS = {"1": [["ctgA", "0", "500", "0.5", "same"], ["ctgA", "500", "900", "0.25", "down"],
               ["ctgB", "0", "400", "0.5", "same"]],
         "2": [["ctgA", "0", "900", "0.4", "up"], ["ctgB", "0", "400", "not applicable", "same"]],
         "3": [["ctgA", "0", "900", "0.5", "same"]],
         # the parts that belong to every guess
         "all": [["ctgC", "0", "80", "0.5", "same"]]}
MARK_HEADER = ["chrom", "pos", "share", "reads"]
MARKS = [["ctgA", str(40 + 60 * n), f"{(n * 37 % 100) / 100:.2f}", str(20 + n)] for n in range(14)] + \
        [["ctgB", str(30 + 90 * n), f"{(n * 53 % 100) / 100:.2f}", str(9 + n)] for n in range(4)]

def write_case(root, taken="2", guesses=GUESSES, parts=PARTS, marks=True):
    """The files of the case and the inputs file that names them."""
    made = root / "made"
    made.mkdir(parents=True)
    inputs = []

    def table(kind, name, header, rows):
        base.write_tsv(made / name, header, rows)
        inputs.append((kind, made / name))

    table("guesses", f"{CASE}.guesses.tsv", GUESS_HEADER, guesses)
    if taken is not None:
        table("guess_taken", f"{CASE}.guess_taken.tsv", ["sample", "guess"], [[CASE, taken]])
    for guess, rows in parts.items():
        table("guess_parts", f"{CASE}.g{guess}.parts.tsv", PART_HEADER, rows)
    for guess, data in (("1", PNG_ONE), ("2", PNG_ONE + b"\n")):
        (made / f"{CASE}.g{guess}.drawing.png").write_bytes(data)
        inputs.append(("guess_drawing", made / f"{CASE}.g{guess}.drawing.png"))
    if marks:
        table("marks", f"{CASE}.marks.tsv", MARK_HEADER, MARKS)
    table("others", f"{CASE}.others.tsv", ["name"], [["O1"], ["O2"]])
    return base.write_inputs(root / "inputs.tsv", inputs)


HARNESS = r"""
const E = require(process.argv[2]);
const fs = require("fs"), path = require("path");
const report = process.argv[3];
const selections = JSON.parse(fs.readFileSync(process.argv[4], "utf8"));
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
  Object.keys(spec.files).forEach(n => { if (files.indexOf(spec.files[n]) < 0) { files.push(spec.files[n]); } });
  files.forEach(f => { eval(fs.readFileSync(path.join(report, "data", f), "utf8")); });
  const t = new E.Table({ id: spec.id, rows: spec.rows, columns: spec.columns, key: spec.key });
  Object.keys(spec.files).forEach(n => {
    t.add(E.Column.fromPayload(n, payloads[spec.id][n], spec.rows, { words: manifest.words }));
  });
  tables[spec.id] = t;
});
const out = selections.map(data => {
  const selection = E.Selection.fromJSON(data, { case: manifest.case });
  return { model: E.finalReport(tables, specs, selection), chosen: E.chosenKeys(specs, selection) };
});
process.stdout.write(JSON.stringify(out));
"""


def selection(manifest, tables, chosen=None):
    """A saved selection: {table: [key, ...]}, and the chosen rows."""
    data = {"format": final_report.FORMAT, "case": manifest["case"],
            "build": manifest["build"], "saved": "made up",
            "tables": {t: [{"key": k, "cells": {}} for k in keys] for t, keys in tables.items()}}
    if chosen is not None:
        data["choices"] = {"chosen": {t: {"key": k} for t, k in chosen.items()}}
    return data


def main():
    node = base.find_node()
    check("node is there to run the engine (REPORT_TEST_ENV, or node on the path)", node is not None)
    tmp = Path(tempfile.mkdtemp(prefix="report_links_"))
    try:
        assets = tmp / "assets"
        write_assets(assets)

        # ---- 1, 4-6, 8 ------------------------------------------------------
        inputs = write_case(tmp / "case")
        report = tmp / "built" / CASE
        done = base.build(inputs, assets, report, CASE)
        check("1 the case builds", done.returncode == 0, (done.stdout + done.stderr)[-900:])
        if done.returncode != 0:
            return finish()
        manifest = final_report.read_manifest(report)
        guesses = base.table_of(manifest, "guesses")
        parts = base.table_of(manifest, "parts")
        check("1 the report starts on the row the one-row file names, and says where it is from",
              guesses["choice"] == {"start": "2", "by": f"{CASE}.guess_taken.tsv, guess"},
              str(guesses["choice"]))
        check("1 the form says which column names the row, its lines and its cards",
              guesses["form"]["choice"] == {"column": "guess", "lines": ["line_one", "line_two"],
                                            "cards": ["weight"]}, str(guesses["form"]["choice"]))
        check("1 the words of the table stand in the place of the general ones, the others stay",
              guesses["form"]["labels"]["chosen"] == "Chosen guess"
              and guesses["form"]["labels"]["rerun"].startswith("For a rerun")
              and guesses["form"]["labels"]["copy"] == dict(base.general_labels())["label_copy"],
              str(guesses["form"]["labels"])[:300])
        check("4 the table that follows holds the rows of every file",
              parts["rows"] == sum(len(rows) for rows in PARTS.values())
              and parts["form"]["follows"] == {"table": "guesses", "column": "source_label", "every": "all"},
              f"{parts['rows']} {parts['form']['follows']}")
        cells = base.column_store.read_columns(report / "data", "parts", parts["files"], parts["rows"],
                                               ["source_label", "chrom", "start"])
        want = [(g, r[0], r[1]) for g in sorted(PARTS) for r in PARTS[g]]
        check("4 each row with the guess it belongs to: the part of the file name the * stands for",
              sorted(zip(cells["source_label"], cells["chrom"], cells["start"])) == sorted(want),
              str(sorted(set(cells["source_label"]))))
        check("4 a table that follows nothing is as it was",
              base.table_of(manifest, "others")["form"]["follows"] is None
              and base.table_of(manifest, "others")["added"] == [])
        pictures = guesses["pictures"]
        check("5 the pictures of the rows are named by the cell of their row",
              pictures == {"column": "guess", "kind": "guess_drawing", "folder": "pictures/guesses",
                           "files": {"1": f"{CASE}.g1.drawing.png", "2": f"{CASE}.g2.drawing.png"}},
              str(pictures))
        check("5 and copied into the report as they are",
              (report / "pictures" / "guesses" / f"{CASE}.g1.drawing.png").read_bytes() == PNG_ONE
              and (report / "pictures" / "guesses" / f"{CASE}.g2.drawing.png").read_bytes()
              == PNG_ONE + b"\n")
        page = (report / "index.html").read_text()
        check("6 the manifest and the page have the parts of the tab with what stands in them",
              [[p["id"], [i[1] for i in p["items"]]] for p in manifest["tabs"][0]["parts"]]
              == [["first", ["guesses", "parts"]], ["second", ["others", "marks"]]]
              and page.index('data-part="first">') < page.index('data-table="guesses"') < page.index('data-table="parts"')
              < page.index('data-part="second" hidden>') < page.index('data-table="others"') < page.index('data-table="marks"'))
        for name, rows, word in (
                ("a table in no part", [["states", "first", 1, "Guesses", "guesses|parts|others"]], "in no part of a tab: marks"),
                ("a table in two parts", [["states", "first", 1, "Guesses", "guesses|parts|marks"],
                                          ["states", "second", 2, "The rest", "others|marks"]], "too"),
                ("a panel that is not one", [["states", "first", 1, "Guesses", "guesses|parts|others|marks|panel:nothing"]], "a panel is one of")):
            folder = tmp / ("parts_" + name.replace(" ", "_"))
            write_assets(folder, rows)
            done = base.build(inputs, folder, tmp / "refused" / name.replace(" ", "_") / CASE, CASE)
            check(f"6 {name} is refused", done.returncode != 0 and word in done.stderr, done.stderr[-300:])
        said = base.gate(report, inputs, assets, CASE)
        check("8 the report as built passes its check", said.returncode == 0, said.stdout[-900:])
        # ---- 2, 3, 7 --------------------------------------------------------
        inputs_b = write_case(tmp / "case_b", taken=None, marks=False)
        report_b = tmp / "built_b" / CASE
        done = base.build(inputs_b, assets, report_b, CASE)
        check("2 a case without the one-row file builds", done.returncode == 0, done.stderr[-600:])
        if done.returncode == 0:
            manifest_b = final_report.read_manifest(report_b)
            start = base.table_of(manifest_b, "guesses")["choice"]
            check("2 and starts on the row that meets the condition of the rule",
                  start["start"] == "2" and "best = yes" in start["by"], str(start))
            marks_b = base.table_of(manifest_b, "marks")
            check("7 a table whose file was not given is not run, with the reason, and the page says so",
                  marks_b["status"] == "not run" and "no file" in marks_b["reason"]
                  and marks_b["reason"] in (report_b / "index.html").read_text(), str(marks_b)[:200])
            said_b = base.gate(report_b, inputs_b, assets, CASE)
            check("7 and the report passes its check", said_b.returncode == 0, said_b.stdout[-600:])
        for name, rows in (("no row meets the condition", [[g[0], "no"] + g[2:] for g in GUESSES]),
                           ("two rows meet the condition", [[g[0], "yes"] + g[2:] for g in GUESSES[:2]]
                            + GUESSES[2:])):
            inputs_c = write_case(tmp / ("case_" + name.replace(" ", "_")), taken=None, guesses=rows)
            done = base.build(inputs_c, assets, tmp / "built_c" / name.replace(" ", "_") / CASE, CASE)
            check(f"3 {name}: the builder refuses the case, and says what it looked for",
                  done.returncode != 0 and "best = yes" in done.stderr, done.stderr[-300:])
        inputs_d = write_case(tmp / "case_d", taken="7")
        done = base.build(inputs_d, assets, tmp / "built_d" / CASE, CASE)
        check("3 the one-row file names a row the table does not hold: refused",
              done.returncode != 0 and "7" in done.stderr, done.stderr[-300:])

        # ---- 9, 10 ----------------------------------------------------------
        def bent(name, change):
            copy = tmp / "bent" / name / CASE
            shutil.copytree(report, copy)
            change(copy)
            return base.gate(copy, inputs, assets, CASE)

        def start_changed(copy):
            base.change_manifest(copy, lambda m: base.table_of(m, "guesses")["choice"].update(start="1"))

        # A guess that could not be read stands in a file apart: its picture is left out, as its row is.
        apart = write_case(tmp / "case_apart")
        made = tmp / "case_apart" / "made"
        (made / f"{CASE}.g9.drawing.png").write_bytes(PNG_ONE)
        with open(apart, "a") as fh:
            fh.write(f"guess_drawing\t{made}/{CASE}.g9.drawing.png\n")
        done = base.build(apart, assets, tmp / "built_f" / CASE, CASE)
        check("5 a picture of no row stops the builder", done.returncode != 0 and "belongs to no row" in done.stderr, done.stderr)
        base.write_tsv(made / f"{CASE}.guesses_apart.tsv", ["sample", "guess", "reason"], [[CASE, "9", "too few reads"]])
        with open(apart, "a") as fh:
            fh.write(f"guesses_apart\t{made}/{CASE}.guesses_apart.tsv\n")
        done = base.build(apart, assets, tmp / "built_g" / CASE, CASE)
        check("5 the picture of a row that could not be read is left out", done.returncode == 0
              and not list((tmp / "built_g" / CASE / "pictures" / "guesses").glob("*g9*"))
              and len(list((tmp / "built_g" / CASE / "pictures" / "guesses").glob("*"))) == 2, done.stderr)

        def picture_changed(copy):
            (copy / "pictures" / "guesses" / f"{CASE}.g1.drawing.png").write_bytes(PNG_ONE + b"x")

        def picture_gone(copy):
            (copy / "pictures" / "guesses" / f"{CASE}.g2.drawing.png").unlink()

        def part_changed(copy):
            base.change_manifest(copy, lambda m: m["tabs"][0]["parts"].pop())

        for name, change, word in (("the row the report starts on", start_changed, "guesses"),
                                   ("a picture", picture_changed, "picture"),
                                   ("a picture taken away", picture_gone, "picture"),
                                   ("a part of the tab taken out", part_changed, "parts of a tab")):
            said = bent(name.replace(" ", "_"), change)
            check(f"9 {name}, changed after the build: the check fails and says where",
                  said.returncode != 0 and word in said.stdout, said.stdout[-400:])
        stray = dict(PARTS, **{"8": [["ctgA", "0", "100", "0.5", "same"]]})
        inputs_e = write_case(tmp / "case_e", parts=stray)
        report_e = tmp / "built_e" / CASE
        done = base.build(inputs_e, assets, report_e, CASE)
        said = base.gate(report_e, inputs_e, assets, CASE) if done.returncode == 0 else done
        check("10 a part that belongs to no guess: the report is refused, by the builder or by the check",
              (done.returncode != 0 and "8" in done.stderr)
              or (said.returncode != 0 and "8" in said.stdout), (done.stderr + said.stdout)[-400:])

        # ---- 11-16 ----------------------------------------------------------
        key = lambda guess, row: f"{guess}|{row[0]}|{row[1]}"
        of_one = [key("1", r) for r in PARTS["1"]]
        of_two = [key("2", r) for r in PARTS["2"]]
        of_every = [key("all", r) for r in PARTS["all"]]
        asked = [
            selection(manifest, {}),
            selection(manifest, {"parts": of_one[:2] + of_two}),
            selection(manifest, {"parts": of_one[:2] + of_two}, chosen={"guesses": "1"}),
            selection(manifest, {"guesses": ["2", "3"]}),
            selection(manifest, {"parts": of_two}, chosen={"guesses": "9"}),
            selection(manifest, {"parts": of_one[:1] + of_every}, chosen={"guesses": "3"}),
            dict(selection(manifest, {"guesses": ["2"]}), excluded={"guesses": [{"key": "3", "cells": {}, "reason": "a reason"}]}),
        ]
        models = []
        for n, data in enumerate(asked):
            path = tmp / f"selection_{n}.json"
            path.write_text(json.dumps(data))
            models.append(final_report.final_model(
                manifest, report, final_report.read_selection(path, CASE)))
        none, two, one, with_picture, gone, every, out_of = models
        check("11 nothing included: the chosen row is stated, with the row the report started on",
              [(c["table"], c["key"], c["start"]) for c in none["choices"]] == [("guesses", "2", "2")]
              and none["sections"] == [], str(none)[:300])
        check("11 with its lines, by their labels",
              none["choices"][0]["lines"] == [
                  {"name": "line_one", "label": "First line", "text": "two & more"},
                  {"name": "line_two", "label": "Second line", "text": "TWO(2)"}],
              str(none["choices"][0]["lines"]))
        check("12 parts of two guesses included: the parts of the chosen guess are printed",
              [s["table"] for s in two["sections"]] == ["parts"]
              and sorted(r["key"] for r in two["sections"][0]["rows"]) == sorted(of_two),
              str(two["sections"])[:300])
        check("12 the parts of the other guess are listed with the guess they belong to and the one chosen",
              sorted((n["key"], n["belongs"], n["chosen"], n["of"], n["title"]) for n in two["not_chosen"])
              == sorted((k, "1", "2", "guesses", "Guesses") for k in of_one[:2]), str(two["not_chosen"]))
        check("12 with their cells, and as included rows", all(not n["excluded"] and len(n["cells"]) == len(next(t for t in manifest["tables"] if t["id"] == "parts")["final_columns"]) for n in two["not_chosen"]), str(two["not_chosen"]))
        check("12 and they are neither missing nor changed", two["missing"] == [] and two["changed"] == [])
        check("13 another row chosen in the selection: it is the one stated, beside the starting row",
              [(c["key"], c["start"]) for c in one["choices"]] == [("1", "2")]
              and sorted(r["key"] for r in one["sections"][0]["rows"]) == sorted(of_one[:2])
              and sorted(n["key"] for n in one["not_chosen"]) == sorted(of_two), str(one)[:300])
        check("13 a part that belongs to every guess is printed whatever is chosen, one of another guess is not",
              [r["key"] for r in every["sections"][0]["rows"]] == of_every
              and [n["key"] for n in every["not_chosen"]] == of_one[:1], str(every)[:300])
        check("14 an included row whose table has pictures names none: including a row does not include what is "
              "drawn of it", [r["key"] for r in with_picture["sections"][0]["rows"]] == ["2"]
              and "picture" not in json.dumps(with_picture), str(with_picture["sections"])[:300])
        check("14 of the table on which a row is chosen the chosen one is printed, another that is included is listed with the parts of another choice",
              [(n["table"], n["key"], n["belongs"], n["chosen"], n["of"], n["excluded"]) for n in with_picture["not_chosen"]] == [("guesses", "3", "3", "2", "guesses", False)], str(with_picture["not_chosen"]))
        check("14 one the reader excluded keeps its reason, whatever is chosen",
              [(e["key"], e["reason"]) for e in out_of["sections"][0]["excluded"]] == [("3", "a reason")] and out_of["not_chosen"] == [], str(out_of)[:300])
        check("15 a chosen row that the table does not hold is listed as missing, and the row the "
              "report starts on stands for it",
              {"table": "guesses", "key": "9"} in gone["missing"] and [(c["key"], c["start"]) for c in gone["choices"]] == [("2", "2")],
              str(gone)[:300])
        selections = tmp / "selections.json"
        selections.write_text(json.dumps(asked))
        harness = tmp / "harness.js"
        harness.write_text(HARNESS)
        ran = subprocess.run([node or "node", str(harness), str(base.ENGINE), str(report), str(selections)],
                             capture_output=True, text=True)
        check("16 the engine runs under node", ran.returncode == 0, ran.stderr[-600:])
        if ran.returncode == 0:
            out = json.loads(ran.stdout)
            for n, (got, want) in enumerate(zip(out, models)):
                check(f"16 selection {n + 1}: the engine gives the model Python gives",
                      got["model"] == want, json.dumps(got["model"])[:400] + " | " + json.dumps(want)[:400])
            check("16 the chosen rows as the engine reads them: the saved one, else the starting one",
                  [o["chosen"] for o in out] == [{"guesses": "2"}, {"guesses": "2"}, {"guesses": "1"},
                                                 {"guesses": "2"}, {"guesses": "9"}, {"guesses": "3"}, {"guesses": "2"}],
                  str([o["chosen"] for o in out]))

        # ---- 17 -------------------------------------------------------------
        def render(number, *more):
            path = tmp / f"selection_{number}.json"
            path.write_text(json.dumps(asked[number]))
            out = tmp / f"final_{number}.html"
            ran = base.run(REPO / "bin" / "render_final_report.py", "--report", report,
                           "--selection", path, "--out", out, *more)
            return ran, out.read_text() if out.is_file() else ""

        ran, text = render(2)
        check("17 the command line writes the final report", ran.returncode == 0, ran.stderr[-500:])
        check("17 the page says nothing of the rows of another choice", "belongs to" not in text and "fr-warning" not in text.split("</style>")[1])
        check("17 the log names each with the guess it belongs to, and counts them",
              ran.stderr.count(": guess 2.") == len(of_two)
              and (f"{len(of_two)} included rows belong to another guess and are not printed." if len(of_two) > 1 else "1 included row belongs to another guess and is not printed.") in ran.stderr, ran.stderr[-500:])
        (tmp / "other_chosen.json").write_text(json.dumps(selection(manifest, {"guesses": ["2"]}, chosen={"guesses": "1"})))
        ran, text = render(3)
        check("17 nor of a guess that is included and not chosen: the log names it", "belongs to" not in text and 'data-key="3"' not in text and "1 included row belongs to another guess and is not printed." in ran.stderr, ran.stderr[-300:])
        check("17 the final report holds no picture the reader did not include, of the chosen row or of an "
              "included one", ran.returncode == 0 and "<figure" not in text and "image/png" not in text
              and "pictures/guesses" not in text)
        ran, text = render(0, "--selection", tmp / "other_chosen.json")
        check("17 nor under another choice", "<figure" not in text and "image/png" not in text)
        ran, _text = render(1, "--strict")
        check("17 --strict fails where a row belongs to another choice", ran.returncode == 1,
              ran.stderr[-300:])
        ran, _text = render(3, "--strict")
        check("17 also where another row is included on the table of the choice", ran.returncode == 1, ran.stderr[-300:])
        ran, _text = render(6, "--strict")
        check("17 and passes where none does", ran.returncode == 0, ran.stderr[-300:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
