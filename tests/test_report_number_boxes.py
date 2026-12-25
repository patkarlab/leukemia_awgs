#!/usr/bin/env python3
"""
test_report_number_boxes.py

Tests the two controls of a filter row that take a number which need not be
whole: a lowest value (kind "lowest") and a highest value (kind "highest").
A box (kind "box") stays a lowest value in whole numbers.

  bin/report_builder/report_config.py   reads them from report_form_controls.tsv
  bin/report_builder/table_view.py      the controls, in Python
  bin/report_builder/assets/js/report_engine.js   the controls, in the page
  bin/report_builder/final_report.py    the values in force of a saved view

The case and its asset tables are those of test_report_forms.py with two
controls changed. Every value is made up. No patient data.

  1. the two kinds load                    their values and their start
  2. what is refused                       a number below zero, a word, a
                                           decimal in a box, two controls
                                           on one column
  3. a control that starts on a value      the starting view must hold it
  4. the case builds and passes the check
  5. the engine under node, step by step   the rows left and the values in
                                           force, by hand; rows without a
                                           number are kept by both kinds
  6. Python reads the same                 controls, words, rows
  7. a number is written the same way      by the page and by Python, for
                                           small and for whole numbers
  8. a filter on the other side of the     is not the control's: the control
     column, or on both sides              reads "any" and the filter is
                                           named after the controls
  9. the final report of a saved view      the same from the engine and from
                                           the command line

node is taken from REPORT_TEST_ENV/bin or from the path. Without node this
test fails and says so.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ENGINE = BUILDER / "assets" / "js" / "report_engine.js"
sys.path.insert(0, str(BUILDER))
sys.path.insert(0, str(REPO / "tests"))
import column_store  # noqa: E402
import final_report  # noqa: E402
import igv_pages  # noqa: E402
import report_config as rc  # noqa: E402
import table_view  # noqa: E402
import test_report_builder as base  # noqa: E402
import test_report_forms as forms  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def two_kinds(rows):
    """The controls of the made-up table with the box made a lowest value
    that takes any number, and a highest value added."""
    rows = forms.changed(rows, ["events", "min_reads"], 3, "lowest")
    rows = forms.changed(rows, ["events", "min_reads"], 6, "any|2.5|4")
    rows.append(["events", "max_rank", 6, "highest", "Max rank", "tier_rank", "any|1|1.5", "any",
                 "Rank at most."])
    return rows


def refused(folder):
    try:
        rc.ReportConfig(folder)
    except rc.ConfigError as exc:
        return str(exc)
    return None


NUMBERS = r"""
const numbers = JSON.parse(process.argv[2]);
process.stdout.write(JSON.stringify(numbers.map(n => "v " + n)));
"""


def main():
    node = base.find_node()
    check("node is there to run the engine (REPORT_TEST_ENV, or node on the path)", node is not None)
    version = igv_pages.vendored(forms.VENDOR)["igv.js"]["version"]

    with tempfile.TemporaryDirectory(prefix="report_number_boxes_") as tmp:
        tmp = Path(tmp)
        assets = forms.write_assets(tmp / "assets", {"form_controls": two_kinds})
        inputs = forms.write_case(tmp / "case", version)

        # ---- 1 ---------------------------------------------------------------
        cfg = rc.ReportConfig(assets)
        controls = {c["name"]: c for c in cfg.forms["events"]["controls"]}
        check("1 a lowest value: its values as numbers, whole ones whole, and its start",
              controls["min_reads"]["kind"] == "lowest"
              and controls["min_reads"]["values"] == ["any", 2.5, 4]
              and [type(v).__name__ for v in controls["min_reads"]["values"]] == ["str", "float", "int"]
              and controls["min_reads"]["start"] == "any", str(controls["min_reads"]))
        check("1 a highest value: its values and its start",
              controls["max_rank"]["kind"] == "highest"
              and controls["max_rank"]["values"] == ["any", 1, 1.5]
              and controls["max_rank"]["start"] == "any", str(controls["max_rank"]))
        check("1 the kinds a reader types into, and the two that take any number",
              rc.TYPED_KINDS == ("box", "lowest", "highest")
              and rc.ANY_NUMBER_KINDS == ("lowest", "highest")
              and set(rc.TYPED_KINDS) < set(rc.CONTROL_KINDS))

        # ---- 2 ---------------------------------------------------------------
        def with_rows(change):
            return {"form_controls": lambda rows: change(two_kinds(rows))}

        for number, (what, change, word) in enumerate((
                ("a lowest value below zero",
                 lambda r: forms.changed(r, ["events", "min_reads"], 6, "any|-0.5"), "not below zero"),
                ("a highest value that is a word",
                 lambda r: forms.changed(r, ["events", "max_rank"], 6, "any|low"), "not below zero"),
                ("a highest value that is not a finite number",
                 lambda r: forms.changed(r, ["events", "max_rank"], 6, "any|inf"), "not below zero"),
                ("a box with a decimal",
                 lambda r: forms.changed(forms.changed(r, ["events", "min_reads"], 3, "box"),
                                         ["events", "min_reads"], 6, "any|2.5"), "whole number"),
                ("a lowest and a highest value on one column",
                 lambda r: forms.changed(r, ["events", "max_rank"], 5, "reads"), "two controls"),
                ("a column in a show button and in a highest value",
                 lambda r: forms.changed(r, ["events", "max_rank"], 5, "shown"), "both")), 1):
            got = refused(forms.write_assets(tmp / f"refused_{number}", with_rows(change)))
            check(f"2 refused: {what}", got is not None and word in got, str(got))

        # ---- 3 ---------------------------------------------------------------
        def starts(rows):
            return forms.changed(two_kinds(rows), ["events", "max_rank"], 7, "1.5")

        got = refused(forms.write_assets(tmp / "start_only", {"form_controls": starts}))
        check("3 a highest value that starts on a number the starting view does not hold is refused",
              got is not None and "starting view" in got, str(got))

        def starts_tables(rows):
            for row in rows:
                if row[0] == "events":
                    row[6] = row[6] + "; tier_rank <= 1.5"
            return rows

        started = rc.ReportConfig(forms.write_assets(
            tmp / "start_both", {"form_controls": starts, "tables": starts_tables}))
        check("3 with the condition in the starting view it loads, and the controls start on it",
              rc.control_filters(started.forms["events"]["controls"])["tier_rank"]
              == {"kind": "range", "min": None, "max": 1.5, "words": "keep"}
              and rc.control_filters(started.forms["events"]["controls"])
              == {t["id"]: t for t in started.tables}["events"]["default_filters"])

        # ---- 4 ---------------------------------------------------------------
        report = tmp / "report"
        built = forms.build(inputs, assets, report)
        check("4 the case builds", built.returncode == 0, (built.stdout + built.stderr)[-600:])
        if built.returncode != 0:
            return finish()
        done = forms.gate(report, inputs, assets)
        check("4 and passes the check", done.returncode == 0, (done.stdout + done.stderr)[-600:])
        manifest = final_report.read_manifest(report)
        events = base.table_of(manifest, "events")
        form = events["form"]
        store = column_store.read_columns(report / "data", "events", events["files"], events["rows"])

        # ---- 5-8: the engine and Python ----------------------------------------
        low = {"kind": "range", "min": 2.5, "max": None, "words": "keep"}
        high = {"kind": "range", "min": None, "max": 1.5, "words": "keep"}
        steps = [{"control": "show", "value": 2},
                 {"control": "min_reads", "value": 2.5},
                 {"control": "min_reads", "value": 0.00001},
                 {"control": "min_reads", "value": None},
                 {"control": "max_rank", "value": 1.5},
                 {"control": "max_rank", "value": 1},
                 {"control": "max_rank", "value": 0.0000001},
                 {"control": "max_rank", "value": None},
                 {"filter": ["reads", {"kind": "range", "min": None, "max": 5, "words": "keep"}]},
                 {"filter": ["tier_rank", {"kind": "range", "min": 1, "max": 2, "words": "keep"}]},
                 {"control": "min_reads", "value": 4},
                 {"control": "max_rank", "value": 1.5}]
        view = {"filters": {"reads": low, "tier_rank": high}, "sort": []}
        selection = {"format": final_report.FORMAT, "case": forms.CASE, "build": manifest["build"],
                     "saved": "", "choices": {"views": {"events": view}},
                     "tables": {"events": [{"key": "X1", "cells": {}}, {"key": "J5", "cells": {}}]}}
        asked = tmp / "asked.json"
        asked.write_text(json.dumps({"table": "events", "steps": steps, "same": [],
                                     "selections": [selection]}))
        harness = tmp / "harness.js"
        harness.write_text(forms.HARNESS)
        ran = subprocess.run([node or "node", str(harness), str(ENGINE), str(report), str(asked)],
                             capture_output=True, text=True)
        check("5 the engine runs under node", ran.returncode == 0, ran.stderr[-600:])
        if ran.returncode != 0:
            return finish()
        seen = json.loads(ran.stdout)
        labels = events["labels"]

        first = seen["steps"][0]
        check("5 the start: both read any",
              first["read"] == {"show": 0, "values": {"min_callers": 1, "min_reads": None,
                                                      "max_rank": None}, "other": []}
              and first["words"] == ["Show: Shown", "Min callers 1", "Min reads any", "Max rank any"],
              f"{first['read']} {first['words']}")
        every = ["X1", "J3", "J4", "J5"]
        by_hand = [
            (every, ["Show: All", "Min callers 1", "Min reads any", "Max rank any"]),
            (["X1", "J3", "J5"], ["Show: All", "Min callers 1", "Min reads 2.5", "Max rank any"]),
            (every, ["Show: All", "Min callers 1", "Min reads 0.00001", "Max rank any"]),
            (every, ["Show: All", "Min callers 1", "Min reads any", "Max rank any"]),
            (["X1", "J4", "J5"], ["Show: All", "Min callers 1", "Min reads any", "Max rank 1.5"]),
            (["X1", "J4", "J5"], ["Show: All", "Min callers 1", "Min reads any", "Max rank 1"]),
            (["J4", "J5"], ["Show: All", "Min callers 1", "Min reads any", "Max rank 1e-7"]),
            (every, ["Show: All", "Min callers 1", "Min reads any", "Max rank any"]),
            (["J3", "J4", "J5"], ["Show: All", "Min callers 1", "Min reads any", "Max rank any",
                                  "Reads ≤ 5 (rows without a number kept)"]),
            (["J3", "J4", "J5"], ["Show: All", "Min callers 1", "Min reads any", "Max rank any",
                                  "Reads ≤ 5 (rows without a number kept)",
                                  "Name / tier ≥ 1 and ≤ 2 (rows without a number kept)"]),
            (["X1", "J3", "J5"], ["Show: All", "Min callers 1", "Min reads 4", "Max rank any",
                                  "Name / tier ≥ 1 and ≤ 2 (rows without a number kept)"]),
            (["X1", "J5"], ["Show: All", "Min callers 1", "Min reads 4", "Max rank 1.5"]),
        ]
        full = {name: store[name] for name in store}
        for number, (step, got, (want_keys, want_words)) in enumerate(
                zip(steps, seen["steps"][1:], by_hand), 1):
            what = json.dumps(step)
            check(f"5 step {number} {what}: the rows left, by hand", got["keys"] == want_keys,
                  f"{got['keys']} for {want_keys}")
            check(f"5 step {number}: the values in force in words, by hand",
                  [w.replace(labels.get("reads", "reads"), "Reads")
                    .replace(labels.get("tier_rank", "tier_rank"), "Name / tier")
                   if i > 3 else w for i, w in enumerate(got["words"])] == want_words,
                  f"{got['words']} for {want_words}")
            rows = table_view.evaluate(full, {"filters": got["filters"], "sort": events["default_sort"]},
                                       manifest["words"])
            mine = {"read": table_view.read_controls(form["controls"], got["filters"]),
                    "words": table_view.describe_view(form, got["filters"], labels),
                    "keys": [store["event_id"][r] for r in rows]}
            check(f"6 step {number}: Python reads the same controls, words and rows",
                  mine["read"] == got["read"] and mine["words"] == got["words"]
                  and mine["keys"] == got["keys"], f"{mine} / {got}")
        check("5 a row without a number is kept by a lowest and by a highest value",
              "J5" in seen["steps"][2]["keys"] and "J5" in seen["steps"][7]["keys"])
        check("5 the filters the two kinds set: one side each, rows without a number kept",
              seen["steps"][2]["filters"]["reads"] == low
              and seen["steps"][5]["filters"]["tier_rank"] == high,
              f"{seen['steps'][2]['filters']} {seen['steps'][5]['filters']}")
        check("8 a filter on the other side of a column is not the control's",
              seen["steps"][9]["read"]["values"]["min_reads"] is None
              and seen["steps"][9]["read"]["other"] == ["reads"], str(seen["steps"][9]["read"]))
        check("8 nor is a filter on both sides",
              seen["steps"][10]["read"]["values"]["max_rank"] is None
              and seen["steps"][10]["read"]["other"] == ["reads", "tier_rank"],
              str(seen["steps"][10]["read"]))
        check("8 setting the control puts its own filter in the place of the other",
              seen["steps"][11]["read"]["other"] == ["tier_rank"]
              and seen["steps"][12]["read"]["other"] == [], str(seen["steps"][12]["read"]))

        # ---- 7 ---------------------------------------------------------------
        numbers = [0, 3, 2.5, 0.05, 0.001, 0.0001, 0.00001, 0.000001, 0.0000001, 1.5e-9, 12345.678,
                   1e21, 2.5e22, 0.1 + 0.2]
        writer = tmp / "numbers.js"
        writer.write_text(NUMBERS)
        said = subprocess.run([node or "node", str(writer), json.dumps(numbers)],
                              capture_output=True, text=True)
        check("7 node writes the numbers", said.returncode == 0, said.stderr[-300:])
        if said.returncode == 0:
            page = [text[2:] for text in json.loads(said.stdout)]
            mine = [table_view._plain(n) for n in numbers]
            check("7 a number is written the same way by the page and by Python", page == mine,
                  f"{page} / {mine}")
            check("7 small numbers are written out, and below a millionth with an exponent",
                  mine[6:9] == ["0.00001", "0.000001", "1e-7"], str(mine[6:9]))

        # ---- 9 ---------------------------------------------------------------
        model = final_report.final_model(manifest, report, selection)
        check("9 the final report of the command line is the one of the engine",
              model == seen["finals"][0],
              f"{json.dumps(model)[:400]} / {json.dumps(seen['finals'][0])[:400]}")
        check("9 the values in force of the saved view: both controls with their numbers",
              model["sections"][0]["view"] == ["Show: All", "Min callers any",
                                               "Min reads 2.5", "Max rank 1.5"],
              str(model["sections"][0].get("view")))
    return finish()


def finish():
    for failure in FAILURES:
        print("FAIL:", failure)
    print(f"test_report_number_boxes: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
