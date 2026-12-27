#!/usr/bin/env python3
"""
test_report_links.py

Tests what ties the tables of a report of a case together: a table on which
the reader chooses one row, the tables that follow that choice, the pictures
of rows, and the figures drawn in the page (bin/report_builder).

Every value is made up: a case that never was, with three "guesses", the
"parts" each guess is made of, a drawing of two of the guesses and two
tracks of "marks". No patient data.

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
  6. a figure                             its tracks hold the values of
                                          their source files; what is drawn
                                          over them is named; the colours
                                          are the styles of the table
  7. a track whose file was not given     is "not run", and the page says so
The check
---------
  8. the report as built                  passes
  9. a starting row, a picture, a         each fails the check, which says
     value of a track or a figure that    where
     were changed after the build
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
 14. an included row with a picture       carries the path of its picture
 15. a chosen row that is gone            is listed as missing
 16. the engine of the page (node)        gives the same model as Python
 17. the command line                     prints the choice, what a rerun
                                          needs, the rows of another choice
                                          and the picture; --strict fails on
                                          rows of another choice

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


def write_assets(folder):
    folder.mkdir(parents=True)
    tsv = base.write_tsv
    tsv(folder / "report_tabs.tsv", report_config.TAB_COLUMNS, [
        ["states", 1, "States", "yes", "No table of states was given."]])
    tsv(folder / "report_inputs.tsv", report_config.INPUT_COLUMNS, [
        ["guesses", "case", "made/{id}.guesses.tsv", "MAKE_GUESSES", "yes", "table", "states"],
        ["guess_taken", "case", "made/{id}.guess_taken.tsv", "TAKE_GUESS", "yes", "facts", "states"],
        ["guess_parts", "case", "made/{id}.g*.parts.tsv", "MAKE_GUESSES", "yes", "table", "states"],
        ["guess_drawing", "case", "made/{id}.g*.drawing.png", "DRAW_GUESSES", "no", "picture", "states"],
        ["marks", "case", "made/{id}.marks.tsv", "DRAW_GUESSES", "no", "drawn", "states"],
        ["spans", "case", "made/{id}.spans.tsv", "DRAW_GUESSES", "no", "drawn", "states"],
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
         "A table that follows nothing."]])
    tsv(folder / "report_columns.tsv", report_config.COLUMN_COLUMNS, [
        ["guesses", "guess", 1, "Guess", "yes", "yes", "none", "The number of the guess."],
        ["guesses", "best", 2, "Best", "yes", "no", "none", "yes on the best guess."],
        ["guesses", "line_one", 3, "First line", "yes", "yes", "none", "The guess in one line."],
        ["guesses", "line_two", 4, "Second line", "yes", "yes", "none", "The guess in another."],
        ["guesses", "weight", 5, "Weight", "yes", "no", "none", "How heavy the guess is."],
        ["parts", "source_label", 1, "Guess", "no", "yes", "none", "The guess the part belongs to."],
        ["parts", "chrom", 2, "Contig", "yes", "yes", "none", "Where the part lies."],
        ["parts", "start", 3, "Start", "yes", "yes", "none", "Where it starts."],
        ["parts", "end", 4, "End", "yes", "yes", "none", "Where it ends."],
        ["parts", "level", 5, "Level", "yes", "yes", "none", "The level the guess gives it."],
        ["parts", "state", 6, "State", "yes", "yes", "none", "up, down or same."],
        ["others", "name", 1, "Name", "yes", "yes", "none", "The name of the row."]])
    tsv(folder / "report_forms.tsv", report_config.FORM_COLUMNS, [
        ["guesses", "shape", "grid", "A plain table on which one row is chosen."],
        ["guesses", "choice", "guess", "The reader chooses a guess."],
        ["guesses", "choice_start", "guess_taken.guess else best = yes", "Where the page starts."],
        ["guesses", "choice_lines", "line_one|line_two", "The lines of the chosen guess."],
        ["guesses", "choice_cards", "weight", "One card."],
        ["guesses", "pictures", "guess_drawing by guess", "The drawing of a guess."],
        ["parts", "shape", "grid", "A plain table."],
        ["parts", "follows", "guesses by source_label", "The parts of the chosen guess."]])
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
        ["guesses", "label", 4, "not_chosen",
         "Table {table}: row {key} belongs to guess {belongs}, not to guess {chosen}."],
        ["guesses", "label", 5, "picture", "The drawing of the guess"]])
    tsv(folder / "report_value_styles.tsv", report_config.STYLE_COLUMNS, [
        ["parts", "state", "up", "up", "strong", 1],
        ["parts", "state", "down", "down", "cool", 2],
        ["parts", "state", "same", "same", "text", 3]])
    tsv(folder / "report_figures.tsv", report_config.FIGURE_COLUMNS, [
        ["tracks", "states", 2, "Marks and spans", "What was measured, and the chosen guess over it.",
         "marks", 1, "Marks", "marks", "chrom", "pos", "none", "share", "none", "none",
         "fixed 0 1", "parts.level mirror at chrom,start,end by state", "One mark per place."],
        ["tracks", "states", 2, "Marks and spans", "What was measured, and the chosen guess over it.",
         "spans", 2, "Spans", "spans", "chrom", "start", "end", "rate", "rate_low", "rate_high",
         "from_zero 0.2 1", "parts.level at chrom,start,end by state", "One line per span."]])


GUESS_HEADER = ["guess", "best", "line_one", "line_two", "weight", "remark"]
GUESSES = [["1", "no", "one <first>", "ONE(1)", "2.5", "x"],
           ["2", "yes", "two & more", "TWO(2)", "4", "y"],
           ["3", "no", "three", "THREE(3)", "not assessed", "z"]]
PART_HEADER = ["chrom", "start", "end", "level", "state"]
PARTS = {"1": [["ctgA", "0", "500", "0.5", "same"], ["ctgA", "500", "900", "0.25", "down"],
               ["ctgB", "0", "400", "0.5", "same"]],
         "2": [["ctgA", "0", "900", "0.4", "up"], ["ctgB", "0", "400", "not applicable", "same"]],
         "3": [["ctgA", "0", "900", "0.5", "same"]]}
MARK_HEADER = ["chrom", "pos", "share", "reads"]
MARKS = [["ctgA", str(40 + 60 * n), f"{(n * 37 % 100) / 100:.2f}", str(20 + n)] for n in range(14)] + \
        [["ctgB", str(30 + 90 * n), f"{(n * 53 % 100) / 100:.2f}", str(9 + n)] for n in range(4)]
SPAN_HEADER = ["chrom", "start", "end", "rate", "rate_low", "rate_high"]
SPANS = [["ctgA", "0", "300", "0.10", "0.05", "0.16"], ["ctgA", "300", "900", "0.31", "0.22", "0.40"],
         ["ctgB", "0", "400", "0.12", "0.07", "0.18"]]


def write_case(root, taken="2", guesses=GUESSES, parts=PARTS, spans=True):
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
    table("marks", f"{CASE}.marks.tsv", MARK_HEADER, MARKS)
    if spans:
        table("spans", f"{CASE}.spans.tsv", SPAN_HEADER, SPANS)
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
              and parts["form"]["follows"] == {"table": "guesses", "column": "source_label"},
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
        figure = manifest["figures"][0]
        marks, spans = figure["tracks"]
        check("6 the figure is of its tab, built, with its tracks in their order",
              (figure["id"], figure["tab"], figure["status"], figure["order"]) == ("tracks", "states", "built", 2)
              and [t["id"] for t in figure["tracks"]] == ["marks", "spans"], str(figure)[:200])
        check("6 the tab lists it beside its tables",
              manifest["tabs"][0]["figures"] == ["tracks"]
              and manifest["tabs"][0]["tables"] == ["guesses", "parts", "others"])
        check("6 a track of points: its columns by what they are",
              marks["roles"] == {"chrom": "chrom", "start": "pos", "end": None, "value": "share",
                                 "low": None, "high": None}, str(marks["roles"]))
        check("6 a track of spans with an interval",
              spans["roles"] == {"chrom": "chrom", "start": "start", "end": "end", "value": "rate",
                                 "low": "rate_low", "high": "rate_high"}, str(spans["roles"]))
        held = base.column_store.read_columns(report / "data", marks["data"]["id"], marks["data"]["files"],
                                              marks["data"]["rows"], ["chrom", "pos", "share"])
        check("6 the values of a track are the cells of its source file, row for row",
              marks["data"]["rows"] == len(MARKS)
              and list(zip(held["chrom"], held["pos"], held["share"])) == [tuple(r[:3]) for r in MARKS])
        check("6 only the columns that are drawn are carried",
              sorted(marks["data"]["files"]) == ["chrom", "pos", "share"], str(sorted(marks["data"]["files"])))
        check("6 what is drawn over a track: the column of the table, mirrored or not, and the column "
              "that colours it",
              marks["overlay"] == {"table": "parts", "value": "level", "mirror": True, "chrom": "chrom",
                                   "start": "start", "end": "end", "state": "state"}
              and spans["overlay"]["mirror"] is False, str(marks["overlay"]))
        check("6 the scales as the table of figures gives them",
              marks["range"] == {"kind": "fixed", "low": 0.0, "high": 1.0}
              and spans["range"] == {"kind": "from_zero", "low": 0.2, "high": 1.0})
        check("6 the colours are the styles of the column that names the state",
              figure["styles"]["parts"]["state"]["down"]["style"] == "cool"
              and figure["styles"]["parts"]["state"]["up"]["style"] == "strong", str(figure["styles"]))
        page = (report / "index.html").read_text()
        check("6 the page has the figure between the tables of its tab, in the order of the asset tables",
              page.index('data-table="guesses"') < page.index('data-figure="tracks"')
              < page.index('data-table="parts"'))
        said = base.gate(report, inputs, assets, CASE)
        check("8 the report as built passes its check", said.returncode == 0, said.stdout[-900:])
        check("8 the check counts the tracks and the rows it held against their sources",
              f"2 track(s) drawn, {len(MARKS) + len(SPANS)} rows equal their sources" in said.stdout,
              said.stdout[-300:])

        # ---- 2, 3, 7 --------------------------------------------------------
        inputs_b = write_case(tmp / "case_b", taken=None, spans=False)
        report_b = tmp / "built_b" / CASE
        done = base.build(inputs_b, assets, report_b, CASE)
        check("2 a case without the one-row file builds", done.returncode == 0, done.stderr[-600:])
        if done.returncode == 0:
            manifest_b = final_report.read_manifest(report_b)
            start = base.table_of(manifest_b, "guesses")["choice"]
            check("2 and starts on the row that meets the condition of the rule",
                  start["start"] == "2" and "best = yes" in start["by"], str(start))
            track = manifest_b["figures"][0]["tracks"][1]
            check("7 a track whose file was not given is not run, with the reason",
                  track["status"] == "not run" and "no file" in track["reason"], str(track)[:200])
            check("7 the other track is drawn", manifest_b["figures"][0]["tracks"][0]["status"] == "built")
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

        def picture_changed(copy):
            (copy / "pictures" / "guesses" / f"{CASE}.g1.drawing.png").write_bytes(PNG_ONE + b"x")

        def picture_gone(copy):
            (copy / "pictures" / "guesses" / f"{CASE}.g2.drawing.png").unlink()

        def value_changed(copy):
            file = copy / "data" / marks["data"]["files"]["share"]
            text = file.read_text()
            assert MARKS[0][2] in text
            file.write_text(text.replace(MARKS[0][2], "0.99", 1))

        def scale_changed(copy):
            base.change_manifest(copy, lambda m: m["figures"][0]["tracks"][0]["range"].update(high=2.0))

        def figure_gone(copy):
            base.change_manifest(copy, lambda m: m["figures"].clear())

        for name, change, word in (("the row the report starts on", start_changed, "guesses"),
                                   ("a picture", picture_changed, "picture"),
                                   ("a picture taken away", picture_gone, "picture"),
                                   ("a value of a track", value_changed, "marks"),
                                   ("the scale of a track", scale_changed, "tracks"),
                                   ("the figure taken out of the manifest", figure_gone, "figure")):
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
        asked = [
            selection(manifest, {}),
            selection(manifest, {"parts": of_one[:2] + of_two}),
            selection(manifest, {"parts": of_one[:2] + of_two}, chosen={"guesses": "1"}),
            selection(manifest, {"guesses": ["2", "3"]}),
            selection(manifest, {"parts": of_two}, chosen={"guesses": "9"}),
        ]
        models = []
        for n, data in enumerate(asked):
            path = tmp / f"selection_{n}.json"
            path.write_text(json.dumps(data))
            models.append(final_report.final_model(
                manifest, report, final_report.read_selection(path, CASE)))
        none, two, one, with_picture, gone = models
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
        check("12 and they are neither missing nor changed", two["missing"] == [] and two["changed"] == [])
        check("13 another row chosen in the selection: it is the one stated, beside the starting row",
              [(c["key"], c["start"]) for c in one["choices"]] == [("1", "2")]
              and sorted(r["key"] for r in one["sections"][0]["rows"]) == sorted(of_one[:2])
              and sorted(n["key"] for n in one["not_chosen"]) == sorted(of_two), str(one)[:300])
        rows = with_picture["sections"][0]["rows"]
        check("14 an included row with a picture carries its path in the report; one without, none",
              [(r["key"], r["picture"]) for r in rows]
              == [("2", f"pictures/guesses/{CASE}.g2.drawing.png"), ("3", None)], str(rows))
        check("14 a table without pictures has no such cell",
              all("picture" not in r for r in two["sections"][0]["rows"]))
        check("15 a chosen row that the table does not hold is listed as missing, and nothing is "
              "printed under it",
              {"table": "guesses", "key": "9"} in gone["missing"] and gone["choices"] == [],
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
                                                 {"guesses": "2"}, {"guesses": "9"}],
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
        check("17 it states the chosen row in the words of the table, and the row the step took",
              'data-choice="guesses"' in text and "Chosen guess" in text
              and "chosen here; the step took guess 2" in text, text[:0])
        check("17 and what a rerun needs", "For a rerun write 1 into the sheet" in text)
        check("17 the rows of another choice are listed, each with the guess it belongs to",
              'id="not-chosen"' in text
              and all(f"row {k} belongs to guess 2, not to guess 1" in text for k in of_two))
        ran, text = render(1)
        check("17 on the starting row no rerun is spoken of", "For a rerun" not in text
              and "the row the pipeline selected" in text)
        ran, text = render(3)
        check("17 the picture of an included row is carried in the page itself",
              text.count("<figure") == 1 and "data:image/png;base64," in text
              and "The drawing of the guess</figcaption>" in text and "pictures/guesses" not in text)
        check("17 the lines of the chosen row stand under it", "data-choice-of=" in text and "data-line=" in text)
        ran, _text = render(1, "--strict")
        check("17 --strict fails where a row belongs to another choice", ran.returncode == 1,
              ran.stderr[-300:])
        ran, _text = render(3, "--strict")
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
