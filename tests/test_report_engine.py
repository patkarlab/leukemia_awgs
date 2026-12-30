#!/usr/bin/env python3
"""
test_report_engine.py

Tests the logic of the tables of a case report, without a browser:

  bin/report_builder/assets/js/report_engine.js   run under node
  bin/report_builder/table_view.py                the same rules in Python
  bin/report_builder/column_store.py              the data files of a table

The engine is what the page uses; table_view.py is what the check of a built
report and the final report without a browser use. Both are run here on the
same constructed tables and held to the same answers, so that one cannot be
changed without the other.

Every value is made up. No patient data.

Numbers and order
-----------------
  1. what counts as a number                       the same in both
  2. text in the order a reader expects            chr2 before chr10
  3. a column of numbers with words among them     still a column of numbers
Views
-----
  4. a sort                                        words and empty cells last,
                                                   whichever way; ties keep
                                                   the order of the file
  5. a filter on values, on text, on a number      a row without a number is
                                                   kept unless asked to drop
  6. several filters and a sort on two columns     all must hold
  7. two hundred made-up states on made-up tables  engine and twin agree
  8. the counter, the starting state, "reset"      as written
The selection
-------------
  9. include, count, save, load                    the same rows come back
 10. a selection of another case; a file that is   refused with the reason
     not a selection
 11. the final report                              the included rows in file
                                                   order, with the columns
                                                   marked for it
 12. a row that is gone; a cell that has changed;  listed, not dropped
     a table the report does not hold
The data files
--------------
 13. written by column and read back               every cell as in the source;
                                                   an internet address in a
                                                   cell without its scheme; a
                                                   compressed source as the
                                                   plain one
 14. the same files read by the engine             every cell as in the source
 15. a column of one value; of 300; of 70,000      0, 2 and 4 bytes per row
 16. a small table; a large one                    one file; one per column
 17. a table without rows                          written and read back
A printed cell
--------------
 18. where a line of it may break                  after a mark inside a long
                                                   identifier, never inside a
                                                   word of the language; the
                                                   page and Python the same

node is taken from REPORT_TEST_ENV/bin (default: the environment on the
laboratory's server) or from the path. Without node this test fails and says
so: the engine would otherwise go untested without anyone noticing.
"""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ENGINE = BUILDER / "assets" / "js" / "report_engine.js"
sys.path.insert(0, str(BUILDER))
import column_store  # noqa: E402
import table_view  # noqa: E402

DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
WORDS = ["not assessed", "not applicable", "not counted", "none"]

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


HARNESS = r"""
const E = require(process.argv[2]);
const jobs = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
const words = {}; jobs.words.concat([""]).forEach(w => { words[w] = 1; });
function table(spec) {
  const names = Object.keys(spec.columns);
  const rows = names.length ? spec.columns[names[0]].length : 0;
  const t = new E.Table({ id: spec.id || "t", rows: rows, columns: names, key: spec.key || [] });
  names.forEach(n => t.add(E.Column.fromCells(n, spec.columns[n], { words: words, type: (spec.types || {})[n] || "" })));
  return t;
}
const out = {};
out.numbers = jobs.numbers.map(s => { const n = E.toNumber(s); return isNaN(n) ? null : n; });
out.natural = jobs.natural.slice().sort(E.naturalCompare);
out.numeric = jobs.numeric.map(cells => E.Column.fromCells("c", cells, { words: words }).isNumeric());
out.views = jobs.views.map(v => {
  try { return Array.from(E.evaluate(table(v.table), v.state)); }
  catch (e) { return "error: " + e.message; }
});
out.counter = E.counterText(6, 73, 2);
out.breaks = jobs.breaks.map(E.breakable);
const spec = jobs.spec, start = E.startingState(spec);
start.filters.changed = { kind: "contains", text: "x" };
out.start_is_a_copy = !("changed" in (spec.default_filters || {}));
out.same = [E.sameState(E.startingState(spec), E.startingState(spec)), E.sameState(start, E.startingState(spec))];
out.needed = E.columnsNeeded(E.startingState(spec));

// the selection and the final report
const t1 = table(jobs.final.table), specs = [jobs.final.spec], tables = {}; tables[jobs.final.spec.id] = t1;
const sel = new E.Selection();
jobs.final.include.forEach(row => {
  const cells = {}; jobs.final.spec.final_columns.forEach(n => { cells[n] = t1.column(n).cell(row); });
  sel.set(jobs.final.spec.id, t1.key(row), true, cells);
});
out.count = [sel.count(), sel.count(jobs.final.spec.id), sel.count("other")];
const saved = sel.toJSON({ case: "CASE_ONE", build: "b1", saved: "then" });
out.saved = saved;
const back = E.Selection.fromJSON(JSON.parse(JSON.stringify(saved)), { case: "CASE_ONE" });
out.back = back.keys(jobs.final.spec.id);
out.report = E.finalReport(tables, specs, back);
function refused(data, about) { try { E.Selection.fromJSON(data, about); return null; } catch (e) { return e.message; } }
out.other_case = refused(saved, { case: "CASE_TWO" });
out.not_a_selection = refused({ rows: [] }, { case: "CASE_ONE" });
const t2 = table(jobs.final.later), later = {}; later[jobs.final.spec.id] = t2;
out.stale = E.finalReport(later, specs, back);
const elsewhere = E.Selection.fromJSON(JSON.parse(JSON.stringify(saved)), { case: "CASE_ONE" });
elsewhere.set("a_table_not_held", "k9", true, {});
elsewhere.set("a_table_not_held", "k1", true, {});
out.elsewhere = E.finalReport(tables, specs, elsewhere);
sel.set(jobs.final.spec.id, t1.key(jobs.final.include[0]), false);
out.after_untick = sel.count();
sel.clear(jobs.final.spec.id);
out.after_clear = sel.count();

// the data files, as the page loads them
out.files = jobs.files.map(job => {
  const got = {};
  global.REPORT_DATA = { columns: (id, columns) => { Object.keys(columns).forEach(n => {
    const c = E.Column.fromPayload(n, columns[n], job.rows, { words: words });
    const cells = []; for (let r = 0; r < job.rows; r++) { cells.push(c.cell(r)); }
    got[n] = { cells: job.digest ? null : cells, width: columns[n].w,
               digest: job.digest ? require("crypto").createHash("sha256").update(cells.join("\u0001")).digest("hex") : null };
  }); } };
  job.paths.forEach(p => { eval(require("fs").readFileSync(p, "utf8")); });
  return got;
});
process.stdout.write(JSON.stringify(out));
"""


def made_up_table(rng, rows):
    """A table of mixed columns: numbers with words, text, few values."""
    def number():
        roll = rng.random()
        if roll < 0.12:
            return rng.choice(WORDS)
        if roll < 0.18:
            return ""
        return str(rng.choice([0, 1, 2, 3, 5, 8, 13, 21, 2.5, 10, 100, 1000]))
    return {
        "n": [number() for _ in range(rows)],
        "chrom": [rng.choice(["chr1", "chr2", "chr10", "chrX", "chr21", "ctgA"]) for _ in range(rows)],
        "kind": [rng.choice(["DEL", "INS", "TRA", "INV", ""]) for _ in range(rows)],
        "text": [rng.choice(["alpha 2", "alpha 10", "Beta", "beta", "not assessed", "gamma", "3 reads"])
                 for _ in range(rows)],
        "one": ["same"] * rows,
        "pos": [str(rng.randint(1, 50000)) for _ in range(rows)],
    }


def made_up_state(rng):
    filters = {}
    if rng.random() < 0.5:
        filters["kind"] = {"kind": rng.choice(["in", "not_in"]),
                           "values": rng.sample(["DEL", "INS", "TRA", "INV", ""], rng.randint(1, 3))}
    if rng.random() < 0.4:
        filters["n"] = {"kind": "range", "min": rng.choice([None, 2, 5]),
                        "max": rng.choice([None, 13, 100]),
                        "words": rng.choice(["keep", "drop"])}
    if rng.random() < 0.3:
        filters["text"] = {"kind": "contains", "text": rng.choice(["ALPHA", "eta", "not", "3"])}
    if rng.random() < 0.15:
        filters["one"] = {"kind": "in", "values": [rng.choice(["same", "other"])]}
    names = rng.sample(["n", "chrom", "kind", "text", "one", "pos"], rng.randint(0, 3))
    sort = [{"column": n, "dir": rng.choice(["asc", "desc"])} for n in names]
    return {"filters": filters, "sort": sort}


def main():
    node = find_node()
    check("node is there to run the engine (REPORT_TEST_ENV, or node on the path)",
          node is not None, f"looked in {os.environ.get('REPORT_TEST_ENV', DEFAULT_ENV)}/bin")
    if node is None:
        print(f"\n{PASSES} passed, {len(FAILURES)} failed")
        for f_ in FAILURES:
            print(f"  FAILED: {f_}")
        return 1

    rng = random.Random(7)
    tmp = Path(tempfile.mkdtemp(prefix="report_engine_"))
    try:
        numbers = ["3", " 3 ", "3.5", "1e3", "-2", "+4", ".5", "5.", "", "not assessed",
                   "3 reads", "0x10", "NaN", "Infinity", "1,000", "007", "1e", "--1",
                   "99.1 | 99.5", "3 | none", "none | 3", "1|2", "4 | 5 | 6"]
        natural = ["chr10", "chr2", "chr1", "chrX", "Chr3", "a10b", "a9b", "a09b", "a9", "", "B", "b"]
        numeric = [["1", "2", "not assessed", ""], ["1", "x"], ["not assessed", ""],
                   ["1.5", "2e3"], []]

        # 4-6: hand-made views with answers written out
        base = {"n": ["10", "not assessed", "2", "", "3", "2", "not counted", "10"],
                "kind": ["DEL", "TRA", "DEL", "INS", "TRA", "INV", "DEL", "TRA"],
                "name": ["chr10", "chr2", "Chr2", "chrX", "chr1", "none", "chr10", ""]}
        hand = [
            ({"sort": [{"column": "n", "dir": "asc"}]}, [2, 5, 4, 0, 7, 3, 1, 6]),
            ({"sort": [{"column": "n", "dir": "desc"}]}, [0, 7, 4, 2, 5, 3, 1, 6]),
            ({"sort": [{"column": "name", "dir": "asc"}]}, [4, 2, 1, 0, 6, 3, 7, 5]),
            ({"sort": [{"column": "name", "dir": "desc"}]}, [3, 0, 6, 1, 2, 4, 7, 5]),
            ({"filters": {"kind": {"kind": "in", "values": ["DEL", "INV"]}}}, [0, 2, 5, 6]),
            ({"filters": {"kind": {"kind": "not_in", "values": ["DEL", "INV"]}}}, [1, 3, 4, 7]),
            ({"filters": {"name": {"kind": "contains", "text": "CHR1"}}}, [0, 4, 6]),
            ({"filters": {"n": {"kind": "range", "min": 3, "max": None, "words": "keep"}}},
             [0, 1, 3, 4, 6, 7]),
            ({"filters": {"n": {"kind": "range", "min": 3, "max": None, "words": "drop"}}}, [0, 4, 7]),
            ({"filters": {"n": {"kind": "range", "min": None, "max": 3}}}, [1, 2, 3, 4, 5, 6]),
            ({"filters": {"kind": {"kind": "in", "values": ["DEL", "TRA"]},
                          "n": {"kind": "range", "min": 3, "max": 10, "words": "drop"}},
              "sort": [{"column": "kind", "dir": "desc"}, {"column": "n", "dir": "asc"}]},
             [4, 7, 0]),
            ({}, list(range(8))),
            ({"filters": {"kind": {"kind": "in", "values": ["nothing"]}}}, []),
        ]
        views = [{"table": {"columns": base}, "state": state} for state, _ in hand]

        # 7: made-up tables and states
        random_views = []
        for _ in range(10):
            columns = made_up_table(rng, rng.choice([0, 1, 40, 200]))
            for _ in range(20):
                random_views.append({"table": {"columns": columns}, "state": made_up_state(rng)})
        views += random_views

        spec = {"default_filters": {"default_view": {"kind": "in", "values": ["yes"]}},
                "default_sort": [{"column": "molecules", "dir": "desc"}],
                "default_columns": ["a", "b"]}

        final_spec = {"id": "junctions", "tab": "rearrangements", "title": "Junctions",
                      "final_columns": ["kind", "n"], "labels": {"kind": "Type"}}
        final_table = {"id": "junctions", "key": ["id"],
                       "columns": {"id": ["r1", "r2", "r3", "r4"], "kind": ["DEL", "TRA", "INV", "DUP"],
                                   "n": ["5", "24", "not counted", "8"]}}
        later_table = {"id": "junctions", "key": ["id"],
                       "columns": {"id": ["r1", "r3", "r4"], "kind": ["DEL", "INV", "DUP"],
                                   "n": ["5", "3", "8"]}}

        # 13-17: the data files
        small = column_store.ColumnTable(["id", "one", "many", "wide", "empty_cells"])
        for r in range(400):
            small.add_row([f"row{r}", "same", f"v{r % 300}", f"w{r}", "" if r % 3 else "x"])
        small_files = column_store.write_columns(small, "small", tmp / "data")
        big_rows = 70500
        big = column_store.ColumnTable(["id", "flag"])
        for r in range(big_rows):
            big.add_row([f"k{r}", "yes" if r % 7 == 0 else "no"])
        keep = column_store.ONE_FILE_CELLS
        column_store.ONE_FILE_CELLS = 1000
        try:
            big_files = column_store.write_columns(big, "big", tmp / "data")
        finally:
            column_store.ONE_FILE_CELLS = keep
        none = column_store.ColumnTable(["a", "b"])
        none_files = column_store.write_columns(none, "none", tmp / "data")

        def paths(files):
            return sorted({str(tmp / "data" / f) for f in files.values()})

        # where a line of a printed cell may break, with answers written out
        breaks = {"ctgB:40,060": ["ctgB:", "40,060"], "short": ["short"], "": [], "(hypothesis)": ["(hypothesis)"],
                  "REF_00013.1:p.(Arg21Met)": ["REF_", "00013.", "1:", "p.", "(Arg21Met)"],
                  "ACGTACGTACGT": ["ACGTACGTAC", "GT"], "two words": ["two", " ", "words"],
                  "ab,cd,ef,gh,ij": ["ab,", "cd,", "ef,", "gh,", "ij"]}
        random_breaks = ["".join(rng.choice("ab1,.;:_-/()[]>= \tACGT") for _ in range(rng.randint(1, 60)))
                         for _ in range(2000)]
        jobs = {"words": WORDS, "breaks": list(breaks) + random_breaks, "numbers": numbers, "natural": natural, "numeric": numeric,
                "views": views, "spec": spec,
                "final": {"spec": final_spec, "table": final_table, "later": later_table,
                          "include": [3, 1, 2]},
                "files": [{"rows": 400, "paths": paths(small_files), "digest": False},
                          {"rows": big_rows, "paths": paths(big_files), "digest": True},
                          {"rows": 0, "paths": paths(none_files), "digest": False}]}
        (tmp / "jobs.json").write_text(json.dumps(jobs))
        (tmp / "harness.js").write_text(HARNESS)
        done = subprocess.run([node, str(tmp / "harness.js"), str(ENGINE), str(tmp / "jobs.json")],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        check("the engine runs under node", done.returncode == 0,
              done.stderr.decode("utf-8", "replace")[-600:])
        if done.returncode != 0:
            raise RuntimeError("the engine did not run")
        out = json.loads(done.stdout)

        # ---- 18 -------------------------------------------------------------
        check("18 where a line of a printed cell may break", out["breaks"][:len(breaks)] == list(breaks.values()),
              str(out["breaks"][:len(breaks)]))
        check("18 the twin breaks the same, and the pieces joined are the text",
              out["breaks"] == [table_view.breakable(t) for t in list(breaks) + random_breaks]
              and ["".join(p) for p in out["breaks"]] == list(breaks) + random_breaks)

        # ---- 1-3 ------------------------------------------------------------
        want = [3, 3, 3.5, 1000, -2, 4, 0.5, 5, None, None, None, None, None, None, None, 7,
                None, None, 99.1, None, None, None, 4]
        check("1 what the engine reads as a number", out["numbers"] == want, str(out["numbers"]))
        check("1 the twin reads the same", [table_view.to_number(s) for s in numbers] == want,
              str([table_view.to_number(s) for s in numbers]))
        import functools
        twin_natural = sorted(natural, key=functools.cmp_to_key(table_view.natural_compare))
        check("2 digits by their value, capitals with small letters",
              out["natural"] == ["", "a9", "a09b", "a9b", "a10b", "B", "b", "chr1", "chr2",
                                 "Chr3", "chr10", "chrX"], str(out["natural"]))
        check("2 the twin orders the same", twin_natural == out["natural"], str(twin_natural))
        check("3 numbers with words among them are numbers; words alone are not",
              out["numeric"] == [True, False, False, True, False], str(out["numeric"]))
        check("3 the twin agrees",
              [table_view.is_numeric(c, set(WORDS) | {""}) for c in numeric] == out["numeric"])

        # ---- 4-6 ------------------------------------------------------------
        for number, (state, answer) in enumerate(hand):
            got = out["views"][number]
            twin = table_view.evaluate(base, state, WORDS)
            said = json.dumps(state, sort_keys=True)
            check(f"4-6 view {number + 1}: the engine ({said})", got == answer, str(got))
            check(f"4-6 view {number + 1}: the twin", twin == answer, str(twin))

        # ---- 7 --------------------------------------------------------------
        differ = []
        for number, view in enumerate(random_views):
            got = out["views"][len(hand) + number]
            twin = table_view.evaluate(view["table"]["columns"], view["state"], WORDS)
            if got != twin:
                differ.append((number, json.dumps(view["state"]), str(got)[:80], str(twin)[:80]))
        check(f"7 engine and twin agree on {len(random_views)} made-up views", not differ,
              str(differ[:2]))
        check("7 the made-up views are not all empty",
              sum(1 for v in out["views"][len(hand):] if v) > 100)

        # ---- 8 --------------------------------------------------------------
        check("8 the counter", out["counter"] == "showing 6 of 73 rows; 2 included", out["counter"])
        check("8 the starting state is a copy: changing it leaves the table's own",
              out["start_is_a_copy"] is True)
        check("8 a state is the starting state, or is not", out["same"] == [True, False],
              str(out["same"]))
        check("8 the columns a state needs", out["needed"] == ["default_view", "molecules"],
              str(out["needed"]))

        # ---- 9-12 -----------------------------------------------------------
        check("9 three rows included, counted by table and in all", out["count"] == [3, 3, 0],
              str(out["count"]))
        saved = out["saved"]
        check("9 the saved selection names its format, case and build",
              saved["format"] == "case report selection, version 1"
              and saved["case"] == "CASE_ONE" and saved["build"] == "b1", str(saved)[:200])
        check("9 it holds the keys and the cells of the final report",
              saved["tables"]["junctions"][0] == {"key": "r4", "cells": {"kind": "DUP", "n": "8"}},
              str(saved["tables"]))
        check("9 loaded again: the same rows", out["back"] == ["r4", "r2", "r3"], str(out["back"]))
        check("9 a row unticked, then the table cleared",
              [out["after_untick"], out["after_clear"]] == [2, 0])
        check("10 a selection of another case is refused",
              out["other_case"] is not None and "CASE_ONE" in out["other_case"]
              and "CASE_TWO" in out["other_case"], str(out["other_case"]))
        check("10 a file that is not a selection is refused",
              out["not_a_selection"] is not None, str(out["not_a_selection"]))
        report = out["report"]
        check("11 one section, the rows in the order of the file",
              [s["table"] for s in report["sections"]] == ["junctions"]
              and [r["key"] for r in report["sections"][0]["rows"]] == ["r2", "r3", "r4"],
              str(report["sections"]))
        check("11 the columns marked for the final report, with their labels",
              report["sections"][0]["columns"] == [{"name": "kind", "label": "Type"},
                                                   {"name": "n", "label": "n"}]
              and report["sections"][0]["rows"][0]["cells"] == ["TRA", "24"],
              str(report["sections"][0]))
        check("11 nothing missing, nothing changed", report["missing"] == [] and report["changed"] == [])
        stale = out["stale"]
        check("12 a row that is gone is listed",
              stale["missing"] == [{"table": "junctions", "key": "r2"}], str(stale["missing"]))
        check("12 a cell that has changed is listed with both values",
              stale["changed"] == [{"table": "junctions", "key": "r3", "column": "n",
                                    "was": "not counted", "is": "3"}], str(stale["changed"]))
        check("12 the rows still there are in the report",
              [r["key"] for r in stale["sections"][0]["rows"]] == ["r3", "r4"])
        elsewhere = out["elsewhere"]
        check("12 every row of a table the report does not hold is listed",
              elsewhere["missing"] == [{"table": "a_table_not_held", "key": "k9"},
                                       {"table": "a_table_not_held", "key": "k1"}],
              str(elsewhere["missing"]))
        check("12 and the rows of the tables it holds are in the report as before",
              elsewhere["sections"] == report["sections"] and elsewhere["changed"] == [])

        # ---- 13-17 ----------------------------------------------------------
        back = column_store.read_columns(tmp / "data", "small", small_files, 400)
        check("13 read back in Python: every cell as in the source",
              all(back[n] == small.column(n) for n in small.names))
        engine_small = out["files"][0]
        check("14 read by the engine: every cell as in the source",
              all(engine_small[n]["cells"] == small.column(n) for n in small.names))
        check("15 one value: no bytes; 300 values: 2 bytes; 400: 2 bytes",
              [engine_small[n]["width"] for n in ("one", "many", "wide", "empty_cells")] == [0, 2, 2, 1],
              str({n: engine_small[n]["width"] for n in small.names}))
        import hashlib
        engine_big = out["files"][1]
        check("15 70,500 values: 4 bytes per row, every cell as in the source",
              engine_big["id"]["width"] == 4 and engine_big["id"]["digest"]
              == hashlib.sha256("\u0001".join(big.column("id")).encode()).hexdigest())
        check("16 a small table is one file", set(small_files.values()) == {"small/all.js"},
              str(set(small_files.values())))
        check("16 a large one is a file per column",
              big_files == {"id": "big/c0000.js", "flag": "big/c0001.js"}, str(big_files))
        check("16 the large one read back in Python",
              column_store.read_columns(tmp / "data", "big", big_files, big_rows, ["flag"])["flag"]
              == big.column("flag"))
        check("17 a table without rows", column_store.read_columns(tmp / "data", "none", none_files, 0)
              == {"a": [], "b": []} and out["files"][2] == {"a": {"cells": [], "width": 0, "digest": None},
                                                             "b": {"cells": [], "width": 0, "digest": None}},
              str(out["files"][2]))

        # a source file read and joined
        src = tmp / "one.tsv"
        src.write_text("# a note\nid\tvalue\nr1\t\nr2\tx\n")
        table = column_store.read_source(src)
        check("13 a source file: notes kept, an empty cell stays empty",
              table.notes == ["# a note"] and table.column("value") == ["", "x"])
        import gzip
        packed = tmp / "one.tsv.gz"
        with gzip.open(packed, "wt", newline="") as fh:
            fh.write(src.read_text())
        same = column_store.read_source(packed)
        check("13 a compressed source file reads as the plain one",
              same.notes == table.notes and same.names == table.names and same.rows == table.rows
              and all(same.column(n) == table.column(n) for n in table.names))
        joined = column_store.join_sources([({"part": "first"}, table),
                                            ({"part": "second"},
                                             column_store.read_source(src))])
        check("13 two sources joined: where each row is from comes first",
              joined.names == ["part", "id", "value"] and joined.rows == 4
              and joined.column("part") == ["first", "first", "second", "second"])
        other = tmp / "two.tsv"
        other.write_text("id\tmore\nr9\tm\n")
        joined = column_store.join_sources([({"part": "first"}, table),
                                            ({"part": "second"}, column_store.read_source(other))])
        check("13 a column one source does not have reads not applicable there",
              joined.column("more") == ["not applicable", "not applicable", "m"]
              and joined.column("value") == ["", "x", "not applicable"])
        # an internet address in a cell is held as a record, without its scheme
        made_up = "example.invalid/made-up/1"
        linked = tmp / "linked.tsv"
        linked.write_text("# a note with https://" + made_up + "\nid\twhere\tplain\n"
                          f"r1\thttps://{made_up}\tx\nr2\t{made_up}\ty\n"
                          f"r3\tsee http://{made_up} and ftp://{made_up}\tx\nr4\ta://b\tx\n")
        table = column_store.read_source(linked)
        check("13 an internet address in a cell is held without its scheme, wherever it stands in the cell",
              table.column("where") == [made_up, made_up, f"see {made_up} and {made_up}", "a://b"]
              and table.column("plain") == ["x", "y", "x", "x"] and table.column("id") == ["r1", "r2", "r3", "r4"],
              str(table.column("where")))
        check("13 two cells that read the same without the scheme are one value of the column; the "
              "table says how many cells it changed",
              len(table.values[table.names.index("where")]) == 3 and table.schemes_dropped == 2
              and table.cell("where", 1) == made_up and table.row(0) == ["r1", made_up, "x"],
              f"{table.values[table.names.index('where')]} {table.schemes_dropped}")
        check("13 a table without an address is left as it is read",
              column_store.read_source(src).schemes_dropped == 0)
        check("13 a note is held the same way", table.notes == ["# a note with " + made_up], str(table.notes))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
