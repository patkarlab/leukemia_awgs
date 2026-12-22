#!/usr/bin/env python3
"""
apply_review_rows.py

Apply the accepted rows of the review table to the asset tables.

A maintainer's tool, not a pipeline step: it lives in tools/, which is not
on the path of any task. Edits to asset tables go through this script and
the gates; patch scripts (tools/patches/) are for edits to code.

The review table
----------------
A tab-separated file with comment lines (#) above one header line. Besides
its free-text columns it carries five machine columns:

  apply_table   which asset table the row acts on; a name from --table
                (by default: dictionary, anchors, lesion, exceptions,
                code_patterns, code_exceptions)
  apply_action  add, change or delete
  apply_key     column=value pairs, separated by " | ", that pick one row
  apply_set     column=value pairs, separated by " | ", to write
  mark          open, accept, reject, hold or applied

Only rows whose mark is "accept" are acted on. A row is then marked
"applied". Rows with any other mark, or without machine columns, are left
alone, so history written before this tool existed stays as it is.

What each action does
---------------------
  add     writes a new row from apply_key and apply_set. If a row with that
          key already holds exactly these values, nothing is written. If it
          holds other values, the script stops.
  change  sets the apply_set columns on the one row that matches apply_key.
  delete  removes the one row that matches apply_key.

A key that matches no row (change, delete) or more than one, a column the
table does not have, or an unknown table or action stops the script before
anything is written.

After writing, the gate script (--gate-script) is run. If it exits
non-zero every file is put back as it was and the script exits 1.

Usage
-----
    python3 tools/apply_review_rows.py --check     # say what would be done
    python3 tools/apply_review_rows.py             # apply, then gate
"""

import argparse
import subprocess
import sys
from pathlib import Path

__version__ = "0.1.0"

MACHINE_COLUMNS = ("apply_table", "apply_action", "apply_key", "apply_set",
                   "mark")
ACTIONS = ("add", "change", "delete")
DEFAULT_TABLES = {
    "dictionary": "assets/al_fusion_dictionary.tsv",
    "anchors":    "assets/al_fusion_anchors.tsv",
    "lesion":     "assets/al_lesion_targets.tsv",
    "exceptions": "assets/panel_consistency_exceptions.tsv",
    "code_patterns":   "assets/code_scan_patterns.tsv",
    "code_exceptions": "assets/code_symbol_exceptions.tsv",
}
PAIR_SEP = " | "


class RowError(Exception):
    pass


class Table:
    """A tab-separated table read so that it can be written back unchanged:
    comment lines, header and the width of every row are kept."""

    def __init__(self, path):
        self.path = Path(path)
        self.original = self.path.read_text()
        lines = self.original.split("\n")
        self.trailing_newline = self.original.endswith("\n")
        if self.trailing_newline:
            lines = lines[:-1]
        self.head = []
        self.header = None
        self.rows = []
        for line in lines:
            if self.header is None:
                if line.startswith("#") or not line.strip():
                    self.head.append(line)
                else:
                    self.header = line.split("\t")
            else:
                self.rows.append(line.split("\t"))
        if self.header is None:
            raise RowError(f"{self.path}: no header line")
        widths = [len(r) for r in self.rows if any(r)]
        self.usual_width = (max(set(widths), key=widths.count)
                            if widths else len(self.header))

    def column(self, name):
        if name not in self.header:
            raise RowError(f"{self.path.name}: no column {name!r}")
        return self.header.index(name)

    def value(self, row, name):
        i = self.column(name)
        return row[i] if i < len(row) else ""

    def matches(self, pairs):
        return [n for n, row in enumerate(self.rows)
                if all(self.value(row, c) == v for c, v in pairs)]

    def set(self, n, pairs):
        row = self.rows[n]
        for c, v in pairs:
            i = self.column(c)
            while len(row) <= i:
                row.append("")
            row[i] = v

    def add(self, pairs):
        row = [""] * len(self.header)
        for c, v in pairs:
            row[self.column(c)] = v
        while len(row) > self.usual_width and row[-1] == "":
            row.pop()
        # Beside the rows that share the first key value, else at the end.
        first_c, first_v = pairs[0]
        same = [n for n, r in enumerate(self.rows)
                if self.value(r, first_c) == first_v]
        at = same[-1] + 1 if same else len(self.rows)
        while at == len(self.rows) and at > 0 and not any(self.rows[at - 1]):
            at -= 1
        self.rows.insert(at, row)

    def text(self):
        lines = self.head + ["\t".join(self.header)]
        lines += ["\t".join(r) for r in self.rows]
        return "\n".join(lines) + ("\n" if self.trailing_newline else "")

    def write(self):
        self.path.write_text(self.text())

    def restore(self):
        self.path.write_text(self.original)


def parse_pairs(text, what, label):
    pairs = []
    for part in (text or "").split(PAIR_SEP):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise RowError(f"review row {label}: {what} entry {part!r} is "
                           f"not column=value")
        c, v = part.split("=", 1)
        pairs.append((c.strip(), v.strip()))
    return pairs


def plan(review, tables):
    """[(review row index, label, table name, action, key, set)] for every
    accepted row; raises RowError on the first row that cannot be applied."""
    for c in MACHINE_COLUMNS:
        review.column(c)
    steps = []
    for n, row in enumerate(review.rows):
        if review.value(row, "mark").strip().lower() != "accept":
            continue
        label = row[0] if row and row[0] else f"line {n + 1}"
        name = review.value(row, "apply_table").strip()
        action = review.value(row, "apply_action").strip().lower()
        if name not in tables:
            raise RowError(f"review row {label}: unknown table {name!r}")
        if action not in ACTIONS:
            raise RowError(f"review row {label}: unknown action {action!r}")
        key = parse_pairs(review.value(row, "apply_key"), "apply_key", label)
        new = parse_pairs(review.value(row, "apply_set"), "apply_set", label)
        if not key:
            raise RowError(f"review row {label}: empty apply_key")
        if action == "change" and not new:
            raise RowError(f"review row {label}: change with empty apply_set")
        if action == "delete" and new:
            raise RowError(f"review row {label}: delete takes no apply_set")
        for c, _ in key + new:
            tables[name].column(c)
        steps.append((n, label, name, action, key, new))
    return steps


def apply_step(table, label, action, key, new):
    """Apply one step in memory; returns the sentence that says what
    happened."""
    hits = table.matches(key)
    said = ", ".join(f"{c}={v}" for c, v in key)
    if len(hits) > 1:
        raise RowError(f"review row {label}: key ({said}) matches "
                       f"{len(hits)} rows of {table.path.name}")
    if action == "add":
        if hits:
            row = table.rows[hits[0]]
            differs = [c for c, v in new if table.value(row, c) != v]
            if differs:
                raise RowError(
                    f"review row {label}: {table.path.name} already has a "
                    f"row ({said}) with other values in "
                    f"{', '.join(differs)}; use change")
            return f"{label}: {table.path.name} already has ({said})"
        table.add(key + new)
        return f"{label}: added ({said}) to {table.path.name}"
    if not hits:
        raise RowError(f"review row {label}: key ({said}) matches no row "
                       f"of {table.path.name}")
    if action == "change":
        table.set(hits[0], new)
        cols = ", ".join(c for c, _ in new)
        return f"{label}: set {cols} on ({said}) in {table.path.name}"
    del table.rows[hits[0]]
    return f"{label}: deleted ({said}) from {table.path.name}"


def main():
    ap = argparse.ArgumentParser(
        description="Apply the accepted rows of the review table to the "
                    "asset tables, then run the gates.")
    ap.add_argument("--review", type=Path,
                    default=Path("docs/PHASE1_PROPOSED_FUSION_ROWS.tsv"))
    ap.add_argument("--table", action="append", default=[],
                    metavar="NAME=PATH",
                    help="An asset table the review table may name. Given "
                         "once or more, replaces the default set.")
    ap.add_argument("--gate-script", type=Path,
                    default=Path("tools/run_panel_gates.sh"),
                    help="Run after writing; a non-zero exit puts every "
                         "file back.")
    ap.add_argument("--no-gate", action="store_true",
                    help="Do not run the gate script (tests only).")
    ap.add_argument("--check", action="store_true",
                    help="Say what would be done; write nothing.")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    paths = dict(DEFAULT_TABLES)
    if args.table:
        paths = {}
        for item in args.table:
            if "=" not in item:
                ap.error(f"--table {item!r} is not NAME=PATH")
            k, v = item.split("=", 1)
            paths[k] = v
    try:
        review = Table(args.review)
        tables = {k: Table(v) for k, v in paths.items()}
        steps = plan(review, tables)
        said = []
        for n, label, name, action, key, new in steps:
            said.append(apply_step(tables[name], label, action, key, new))
            review.set(n, [("mark", "applied")])
    except (RowError, OSError) as e:
        sys.stderr.write(f"ERROR: {e}\nNothing was written.\n")
        return 1

    for s in said:
        print(("would: " if args.check else "") + s)
    if not steps:
        print("no row is marked accept; nothing to do")
        return 0
    if args.check:
        return 0

    touched = [review] + list(tables.values())
    for t in touched:
        if t.text() != t.original:
            t.write()
    if not args.no_gate:
        gate = subprocess.run(["bash", str(args.gate_script)])
        if gate.returncode != 0:
            for t in touched:
                t.restore()
            sys.stderr.write("ERROR: the gate failed; every file was put "
                             "back as it was.\n")
            return 1
    print(f"{len(steps)} row(s) applied and marked applied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
