#!/usr/bin/env python3
"""
test_table_row_record.py

bin/table_row_record.py on constructed tables (made-up names and values).

  1. the only row of a comma-separated table: the record holds every column
     that was not dropped; the one-row table has "." for an empty cell and
     passes the check of empty cells
  2. the tool's verdict: an empty cell of the named column means passed, and
     the message of a row that passed is built from the row's own cells,
     with a number format where one is given
  3. a cell that is not empty means not passed, and its text is the message
  4. --row takes the row by a column's value, letter case not compared; no
     such row, or two of them, is refused; a table of two rows without
     --row is refused
  5. a tab-separated table is read by its ending or on request
  6. another JSON file is written under its name
  7. refused: an unknown column in --drop, in --passed-when-empty or in the
     message; a row with too few cells; a header with a name twice; an
     empty table; neither form asked for; a message without a verdict
  8. nothing is written for a refused call
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "table_row_record.py"
CELLS = REPO / "bin" / "check_table_cells.py"
PY = os.environ.get("PYTHON", sys.executable)
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def run(script, *args):
    p = subprocess.run([PY, str(script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def table(path):
    lines = [ln.rstrip("\n").split("\t") for ln in open(path)]
    return lines[0], lines[1:]


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    one = tmp / "result.csv"
    one.write_text("item,file,share_pct,first,first_prob,note\n"
                   "ITEM1,/made/up/path.csv,23.456,CLASS_A,0.93,\n")
    js, ts = tmp / "one.json", tmp / "one.tsv"

    # 1 and 2
    rc, _, err = run(SCRIPT, "--table", one, "--drop", "file", "--passed-when-empty", "note",
                     "--passed-message", "{share_pct:.1f} per cent of the sites; first {first}",
                     "--json", js, "--tsv", ts)
    rec = json.loads(js.read_text()) if js.exists() else {}
    check("1 exit 0", rc == 0, err)
    check("1 every kept column, as written",
          rec.get("row") == {"item": "ITEM1", "share_pct": "23.456", "first": "CLASS_A", "first_prob": "0.93", "note": ""}, rec)
    head, rows = table(ts) if ts.exists() else ([], [])
    check("1 the one-row table", head == ["item", "share_pct", "first", "first_prob", "note"]
          and rows == [["ITEM1", "23.456", "CLASS_A", "0.93", "."]], (head, rows))
    check("1 no empty cell", run(CELLS, "--table", ts)[0] == 0)
    check("2 passed, with a message from the row",
          rec.get("check") == {"passed": True, "message": "23.5 per cent of the sites; first CLASS_A"}, rec.get("check"))
    rc, _, err = run(SCRIPT, "--table", one, "--passed-when-empty", "note", "--json", js)
    rec = json.loads(js.read_text())
    check("2 passed without a message given", rc == 0 and rec["check"] == {"passed": True, "message": ""}, rec)
    check("2 nothing dropped unless asked", "file" in rec["row"])

    # 3
    low = tmp / "low.csv"
    low.write_text("item,share_pct,note\nITEM1,0.4,share  below 1.0%\n")
    rc, _, err = run(SCRIPT, "--table", low, "--passed-when-empty", "note", "--passed-message", "{share_pct}",
                     "--json", js, "--tsv", ts)
    rec = json.loads(js.read_text())
    check("3 not passed: the cell is the message",
          rc == 0 and rec["check"] == {"passed": False, "message": "share  below 1.0%"}, rec)
    check("3 the table writes the cell with single spaces", table(ts)[1] == [["ITEM1", "0.4", "share below 1.0%"]], table(ts))

    # 4
    two = tmp / "two.csv"
    two.write_text("item,value\nItem1,5\nITEM2,7\nitem2,9\n")
    rc, _, err = run(SCRIPT, "--table", two, "--row", "item=ITEM1", "--json", js)
    check("4 the row by value, case not compared", rc == 0 and json.loads(js.read_text())["row"]["value"] == "5", err)
    for name, args, word in [
            ("no such row", ["--row", "item=ITEM9"], "0 rows"),
            ("two such rows", ["--row", "item=ITEM2"], "2 rows"),
            ("two rows without --row", [], "3 rows"),
            ("--row without a column of the table", ["--row", "other=ITEM1"], "COLUMN=VALUE")]:
        out = tmp / "refused.json"
        rc, _, err = run(SCRIPT, "--table", two, *args, "--json", out)
        check(f"4 refused: {name}", rc != 0 and word in err, err)
        check(f"8 nothing written: {name}", not out.exists())

    # 5
    tabbed = tmp / "result.tsv"
    tabbed.write_text("item\tvalue, with a comma\nITEM1\t5\n")
    rc, _, err = run(SCRIPT, "--table", tabbed, "--json", js)
    check("5 tabs by the ending", rc == 0 and json.loads(js.read_text())["row"] == {"item": "ITEM1", "value, with a comma": "5"}, err)
    odd = tmp / "result.txt"
    odd.write_text("item,value\nITEM1,5\n")
    rc, _, err = run(SCRIPT, "--table", odd, "--delimiter", "comma", "--json", js)
    check("5 commas on request", rc == 0 and json.loads(js.read_text())["row"] == {"item": "ITEM1", "value": "5"}, err)

    # 6
    info = tmp / "info.json"
    info.write_text(json.dumps({"release": "9.9", "limit": 0.9}))
    rc, _, err = run(SCRIPT, "--table", one, "--also", f"run={info}", "--json", js)
    check("6 another record under its name", rc == 0 and json.loads(js.read_text()).get("also") == {"run": {"release": "9.9", "limit": 0.9}}, err)
    rc, _, err = run(SCRIPT, "--table", one, "--also", f"run={tmp / 'absent.json'}", "--json", tmp / "refused.json")
    check("6 a record that cannot be read: refused", rc != 0 and "cannot be read" in err, err)

    # 7
    short = tmp / "short.csv"
    short.write_text("item,value\nITEM1\n")
    twice = tmp / "twice.csv"
    twice.write_text("item,item\nITEM1,5\n")
    empty = tmp / "empty.csv"
    empty.write_text("\n")
    for name, args, word in [
            ("unknown column dropped", ["--table", one, "--drop", "absent", "--json"], "no column absent"),
            ("unknown verdict column", ["--table", one, "--passed-when-empty", "absent", "--json"], "no column absent"),
            ("unknown column in the message", ["--table", one, "--passed-when-empty", "note",
                                               "--passed-message", "{absent}", "--json"], "names the column absent"),
            ("a format the cell cannot take", ["--table", one, "--passed-when-empty", "note",
                                               "--passed-message", "{first:.1f}", "--json"], "cannot be written"),
            ("a message without a verdict", ["--table", one, "--passed-message", "text", "--json"], "--passed-when-empty"),
            ("too few cells", ["--table", short, "--json"], "1 cells for 2 columns"),
            ("a name twice", ["--table", twice, "--json"], "twice"),
            ("an empty table", ["--table", empty, "--json"], "is empty"),
            ("a table that is not there", ["--table", tmp / "absent.csv", "--json"], "cannot be read")]:
        out = tmp / "refused.json"
        rc, _, err = run(SCRIPT, *args, out)
        check(f"7 refused: {name}", rc != 0 and word in err, err)
        check(f"8 nothing written: {name}", not out.exists())
    rc, _, err = run(SCRIPT, "--table", one)
    check("7 refused: neither form asked for", rc != 0 and "--json" in err, err)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
