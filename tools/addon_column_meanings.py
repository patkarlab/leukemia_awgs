#!/usr/bin/env python3
"""
addon_column_meanings.py

Holds the meaning the report gives each column of a table an add-on tool
wrote to the tool's own words.

A maintainer's tool, not a pipeline step: it lives in tools/, which is not
on the path of any task.

The report of a case shows some tables as the tool that wrote them wrote
them. For such a table the heading of a column is the tool's own column
name and its meaning is what the tool itself says of the column.
assets/addon_column_descriptions.tsv holds those words, one row per column,
with the file and line of the tool they stand in and the commit they were
read at. This script writes the label and the meaning of each of those
columns into assets/report_columns.tsv, and with --check says whether the
two tables still agree.

The meaning of a column
-----------------------
What the tool's words describe decides how the meaning begins:

  column    "The tool's own words (SOURCE): WORDS"
  label     "The tool gives a label only (SOURCE): WORDS"
  value     "The tool describes the value where it is given, not as a
            column of this table (SOURCE): WORDS"
  nothing   "The tool gives no description of this column."

Where the code of the tool was read for what it writes into the column, a
second sentence follows, marked as this pipeline's reading and not the
tool's wording.

What stops the script
---------------------
  a column of the descriptions that has no row in the columns table, for a
      table of the report the descriptions name;
  a column of such a table in the columns table that the descriptions lack;
  a commit in the descriptions that is not the commit of the tool's pin
      table (assets/<addon>_pin.tsv): the words were read at another state
      of the tool and have to be collected again;
  with --check: a label or a meaning that is not the one this script writes.

Usage
-----
  python3 tools/addon_column_meanings.py --check
  python3 tools/addon_column_meanings.py --write
"""

import argparse
import csv
import sys
from pathlib import Path

__version__ = "0.1.0"

REPO = Path(__file__).resolve().parent.parent
DESCRIPTION_COLUMNS = ["addon", "commit", "table", "column", "describes", "tool_words",
                       "source", "code_reading", "notes"]
OPENINGS = {
    "column": "The tool's own words ({source}): {words}",
    "label": "The tool gives a label only ({source}): {words}",
    "value": "The tool describes the value where it is given, not as a column of this "
             "table ({source}): {words}",
    "nothing": "The tool gives no description of this column.",
}
READING = " What its code writes, as this pipeline read it (not the tool's wording): {reading}"
NONE = "none"


class MeaningError(Exception):
    pass


def read_table(path, columns):
    """(the lines above the header and the header line, the rows as lists,
    the names of the header). '#' lines are notes; they are kept where they
    stand."""
    path = Path(path)
    if not path.is_file():
        raise MeaningError(f"table not found: {path}")
    lines = path.read_text().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    start = next((n for n, line in enumerate(lines) if not line.startswith("#")), None)
    if start is None:
        raise MeaningError(f"{path.name}: no header line")
    header = lines[start].split("\t")
    missing = [c for c in columns if c not in header]
    if missing:
        raise MeaningError(f"{path.name}: no column {', '.join(missing)}")
    return lines, start, header


def sentence(text):
    """The text, closed by a full stop where it ends without one."""
    text = text.strip()
    return text if text.endswith((".", "!", "?", ":", ";")) else text + "."


def meaning_of(row):
    """The meaning the report gives a column: the tool's words with their
    source, then what its code writes where that was read."""
    if row["describes"] not in OPENINGS:
        raise MeaningError(f"{row['table']}.{row['column']}: describes is one of "
                           f"{', '.join(OPENINGS)}, not {row['describes']!r}")
    if (row["describes"] == "nothing") != (row["tool_words"] == "none found"):
        raise MeaningError(f"{row['table']}.{row['column']}: describes is nothing exactly "
                           f"where tool_words reads \"none found\"")
    text = sentence(OPENINGS[row["describes"]].format(source=row["source"],
                                                      words=row["tool_words"]))
    if row["code_reading"] != NONE:
        text += sentence(READING.format(reading=row["code_reading"]))
    return text


def pinned_commit(assets, addon):
    """The commit of the pin table of an add-on."""
    path = Path(assets) / f"{addon}_pin.tsv"
    if not path.is_file():
        raise MeaningError(f"no pin table for the add-on {addon}: {path}")
    with open(path, newline="") as fh:
        rows = list(csv.DictReader((ln for ln in fh if not ln.startswith("#")),
                                   delimiter="\t", quoting=csv.QUOTE_NONE))
    commits = [r["sha256"] for r in rows if r.get("kind") == "commit"]
    if len(commits) != 1:
        raise MeaningError(f"{path.name}: {len(commits)} commit rows, not one")
    return commits[0]


def read_descriptions(assets):
    """The rows of the descriptions, each held to the pin of its add-on."""
    path = Path(assets) / "addon_column_descriptions.tsv"
    lines, start, header = read_table(path, DESCRIPTION_COLUMNS)
    rows, seen, pins = [], set(), {}
    for number, line in enumerate(lines[start + 1:], start + 2):
        if line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != len(header) or any(not c.strip() for c in cells):
            raise MeaningError(f"{path.name}, line {number}: {len(cells)} cells, one of them "
                               f"empty or not {len(header)} of them")
        row = dict(zip(header, cells))
        key = (row["table"], row["column"])
        if key in seen:
            raise MeaningError(f"{path.name}, line {number}: {key[0]}.{key[1]} is there twice")
        seen.add(key)
        if row["addon"] not in pins:
            pins[row["addon"]] = pinned_commit(assets, row["addon"])
        if len(row["commit"]) < 12 or not pins[row["addon"]].startswith(row["commit"]):
            raise MeaningError(
                f"{path.name}, line {number}: the words of {key[0]}.{key[1]} were read at "
                f"commit {row['commit']}, and the pin of {row['addon']} is "
                f"{pins[row['addon']][:12]}: collect the tool's words again at the pin")
        rows.append(row)
    return rows


def settle(assets, write):
    """Compares, or writes, the label and the meaning of every column the
    descriptions name. Returns (columns, the ones that differ)."""
    described = read_descriptions(assets)
    wanted = {(r["table"], r["column"]): (r["column"], meaning_of(r)) for r in described}
    tables = {r["table"] for r in described}
    path = Path(assets) / "report_columns.tsv"
    lines, start, header = read_table(path, ["table", "column", "label", "meaning"])
    at = {name: header.index(name) for name in ("table", "column", "label", "meaning")}
    found, differ = set(), []
    for number in range(start + 1, len(lines)):
        if lines[number].startswith("#") or not lines[number].strip():
            continue
        cells = lines[number].split("\t")
        if len(cells) != len(header):
            raise MeaningError(f"{path.name}, line {number + 1}: {len(cells)} cells, "
                               f"not {len(header)}")
        named = cells[at["table"]].split("|")
        mine = [t for t in named if t in tables]
        if not mine:
            continue
        if len(named) != 1:
            raise MeaningError(f"{path.name}, line {number + 1}: a table shown as its tool "
                               f"wrote it shares no row with another table ({cells[at['table']]})")
        key = (mine[0], cells[at["column"]])
        if key not in wanted:
            raise MeaningError(f"{path.name}, line {number + 1}: {key[0]}.{key[1]} has no row "
                               f"in addon_column_descriptions.tsv")
        found.add(key)
        label, meaning = wanted[key]
        if (cells[at["label"]], cells[at["meaning"]]) != (label, meaning):
            differ.append(f"{key[0]}.{key[1]}")
            cells[at["label"]], cells[at["meaning"]] = label, meaning
            lines[number] = "\t".join(cells)
    lacking = sorted(f"{t}.{c}" for t, c in set(wanted) - found)
    if lacking:
        raise MeaningError(f"{path.name}: no row for {', '.join(lacking)}")
    if write and differ:
        path.write_text("\n".join(lines) + "\n")
    return len(wanted), differ


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--assets", default=str(REPO / "assets"),
                        help="the folder of the asset tables (default: assets/ of the repository)")
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--check", action="store_true",
                     help="exit 1 where a label or a meaning is not the tool's words")
    how.add_argument("--write", action="store_true",
                     help="write the labels and the meanings into report_columns.tsv")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    try:
        columns, differ = settle(args.assets, args.write)
    except MeaningError as exc:
        print(f"addon_column_meanings: {exc}", file=sys.stderr)
        return 2
    if args.write:
        print(f"addon_column_meanings: {columns} column(s); {len(differ)} written")
        return 0
    if differ:
        print(f"addon_column_meanings: {len(differ)} of {columns} column(s) do not carry the "
              f"tool's words: {', '.join(differ)}", file=sys.stderr)
        return 1
    print(f"addon_column_meanings: {columns} column(s) carry the tool's words")
    return 0


if __name__ == "__main__":
    sys.exit(main())
