#!/usr/bin/env python3
"""
mask_stated_values.py

The log of an add-on tool, read line by line from standard input and written
to standard output with the stated values of the sample masked.

A stated value of a sample (its blast percentage, the age) is handed to an
add-on tool because the tool computes with it. The tool's own tables and its
own page show it; a log line must not. The tool is not edited, so its log is
passed through this script before it is kept: the step pipes the tool's
output into it, and no unmasked log is ever written.

What is masked is given by the rows of a table (--rules), for the add-on
named (--addon) and for every add-on (addon "*"):

  kind "pattern"   match is a regular expression; every match is replaced by
                   the text of the column "with" (which may use the groups
                   of the expression, as \\1).
  kind "value"     match is a regular expression that names the lines to
                   look at; "with" names an environment variable that holds
                   a stated value. In a line that matches, every number
                   equal to that value is replaced by the word "masked". A
                   variable that is not set, is empty or holds "." masks
                   nothing.

The rows of kind "pattern" are applied first, in the order of the table.
The table knows the tool's lines; this script knows no tool. At the end one
line on standard error says how many values were masked in how many lines.
That line holds counts only.

Table (TSV, '#' lines are notes): addon, kind, match, with, note.
"""
import argparse
import csv
import os
import re
import sys
from pathlib import Path

__version__ = "0.1.0"

COLUMNS = ["addon", "kind", "match", "with", "note"]
KINDS = ("pattern", "value")
NO_VALUE = "."
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w]|\.\d)")
MASKED = "masked"


def load_rules(path, addon):
    lines = [ln for ln in path.read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    reader = csv.DictReader(lines, delimiter="\t")
    if reader.fieldnames != COLUMNS:
        sys.exit(f"ERROR: {path.name}: the header must be {', '.join(COLUMNS)}")
    patterns, values = [], []
    for row in reader:
        if any(row[c] is None or row[c] == "" for c in COLUMNS):
            sys.exit(f"ERROR: {path.name}: a row has an empty cell")
        if row["kind"] not in KINDS:
            sys.exit(f"ERROR: {path.name}: kind '{row['kind']}' is not one of {', '.join(KINDS)}")
        if row["addon"] not in ("*", addon):
            continue
        try:
            expression = re.compile(row["match"])
        except re.error as exc:
            sys.exit(f"ERROR: {path.name}: '{row['match']}' is no regular expression: {exc}")
        if row["kind"] == "pattern":
            patterns.append((expression, row["with"]))
        else:
            stated = os.environ.get(row["with"], "").strip()
            if stated in ("", NO_VALUE):
                continue
            try:
                values.append((expression, float(stated)))
            except ValueError:
                sys.exit(f"ERROR: the value of the environment variable {row['with']} is no number")
    return patterns, values


def mask_line(line, patterns, values):
    count = 0
    for expression, replacement in patterns:
        line, n = expression.subn(replacement, line)
        count += n
    for expression, stated in values:
        if not expression.search(line):
            continue

        def swap(found, stated=stated):
            nonlocal count
            if float(found.group(0)) == stated:
                count += 1
                return MASKED
            return found.group(0)

        line = NUMBER.sub(swap, line)
    return line, count


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", required=True, type=Path, help="table of what is masked")
    ap.add_argument("--addon", required=True, help="name of the add-on as the pipeline calls it")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    patterns, values = load_rules(args.rules, args.addon)
    masked = lines = 0
    for raw in sys.stdin.buffer:
        line, n = mask_line(raw.decode("utf-8", errors="replace"), patterns, values)
        if n:
            masked += n
            lines += 1
        sys.stdout.write(line)
        sys.stdout.flush()
    print(f"mask_stated_values: {masked} value(s) masked in {lines} line(s)", file=sys.stderr)


if __name__ == "__main__":
    main()
