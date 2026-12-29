#!/usr/bin/env python3
"""
small_variant_oncovi.py

Oncogenicity scoring (OncoVI, the implementation of Horak et al. 2022) of
every row of the clinical small-variant table. Writes the table again with
three columns added at their places of the column table. No row is added or
removed.

Port of bin/oncovi.py of patkarlab/nf-core-tspipe at commit 1199a60 (27 Nov
2026): the same rows, the same sheet for OncoVI, the same key of a row
(chromosome without "chr", position, reference and alternate allele) and
the same three columns. What each cell of the sheet is filled from is a row
of the input table (--input-columns), which also says what the targeted
pipeline fills it from.

Cells:
  points, class and criteria as OncoVI writes them;
  "not assessed: <reason>" in all three for a row OncoVI could not score.
No cell is left empty.

OncoVI stops on the first row it cannot handle. The rows are therefore
scored in chunks, several at a time; a chunk that fails is split in two and
each half run again, down to the single row, which then reads "not
assessed: OncoVI could not score this row (<its last message>)". A row
OncoVI silently leaves out of its result reads "not assessed: OncoVI
returned no result for this row". Rows with the same key take the same
result; the number of rows never changes.

The step fails when OncoVI stops with an error on every row it was given:
that is a failure of the tool or of the way it is called, not a property of
the rows.

OncoVI is a pinned external dependency (--oncovi-dir, a clone with its
resources prepared; it is read, never written). Its state and the date of
its resources are written above the header. This script needs pandas and
openpyxl and runs in OncoVI's own environment.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from small_variant_assets import AssetError, Columns, Rules, read_table
from small_variant_filter import FilterError, data_lines, new_header

__version__ = "0.1.0"
STEP = "OncoVI"
TABLE = "clinical"
HEAD = "# "
# column of the table -> column of OncoVI's result
WRITTEN = {"OncoVI_Score": "Points", "OncoVI_Classification": "Classification",
           "OncoVI_Criteria": "Criteria"}
# OncoVI's columns that make the key of a row in its result
KEY = ("CHROM", "POS", "REF", "ALT")
KEY_COLUMN = "new_identifier"
MAPPING_COLUMNS = ("oncovi_column", "table_column", "transform", "tspipe_column", "note")
TRANSFORMS = (".", "strip_chr")
NOT_FILLED = "."
SCRIPT = ("src", "03_OncoVI_SOP.py")
STOPPED = "OncoVI could not score this row"
SILENT = "OncoVI returned no result for this row"


class OncoviError(Exception):
    pass


def read_mapping(path):
    """[(OncoVI's column, column of the table or None, transform)] in the
    order of the sheet."""
    _, rows = read_table(path, need=MAPPING_COLUMNS)
    out, seen = [], set()
    for row in rows:
        for name in MAPPING_COLUMNS:
            if not row[name].strip():
                raise OncoviError("%s line %d: %s is empty" % (path, row["_line"], name))
        if row["transform"] not in TRANSFORMS:
            raise OncoviError("%s line %d: transform is '%s'"
                              % (path, row["_line"], row["transform"]))
        if row["oncovi_column"] in seen:
            raise OncoviError("%s line %d: %s stands twice"
                              % (path, row["_line"], row["oncovi_column"]))
        seen.add(row["oncovi_column"])
        column = None if row["table_column"] == NOT_FILLED else row["table_column"]
        out.append((row["oncovi_column"], column, row["transform"]))
    absent = [name for name in KEY if name not in seen]
    if absent:
        raise OncoviError("%s has no row for %s" % (path, ", ".join(absent)))
    for name, column, _ in out:
        if name in KEY and column is None:
            raise OncoviError("%s: %s must be filled from a column" % (path, name))
    return out


def sheet_row(cells, mapping, rules):
    """One row of OncoVI's sheet. cells: column of the table -> cell. A cell
    without a value is empty in the sheet."""
    out = {}
    for name, column, transform in mapping:
        value = "" if column is None else str(cells[column]).strip()
        if rules.is_missing(value):
            value = ""
        if transform == "strip_chr" and value.startswith("chr"):
            value = value[3:]
        out[name] = value
    return out


def key_of(sheet):
    return "_".join(sheet[name] for name in KEY)


class Scorer:
    """Runs OncoVI on chunks of sheet rows."""

    def __init__(self, oncovi_dir, python, workdir, word):
        self.dir = Path(oncovi_dir).resolve()
        self.python = python
        # Absolute: OncoVI is started from inside the chunk's folder, so a
        # relative folder would give it a sheet path that does not exist
        # from there.
        self.work = Path(workdir).resolve()
        self.word = word
        self.count = 0
        self.runs = 0

    def stopped(self, why):
        return "%s: %s (%s)" % (self.word, STOPPED, why)

    def silent(self):
        return "%s: %s" % (self.word, SILENT)

    def run(self, sheets):
        """{key: (points, class, criteria)} or {key: reason} for these
        sheet rows."""
        import pandas as pd
        self.count += 1
        tag = "c%d" % self.count
        folder = self.work / tag
        folder.mkdir(parents=True, exist_ok=True)
        sheet = folder / (tag + ".xlsx")
        frame = pd.DataFrame(sheets)
        frame["POS"] = frame["POS"].astype(int)
        frame.to_excel(sheet, index=False)
        self.runs += 1
        done = subprocess.run(
            [self.python, str(self.dir.joinpath(*SCRIPT)), "-i", str(sheet),
             "-r", str(self.dir / "resources"), "-d", tag],
            cwd=folder, capture_output=True, text=True)
        result = folder / (tag + "_OncoVI") / (tag + "_OncoVI_eval.csv")
        if done.returncode != 0 or not result.is_file():
            if len(sheets) == 1:
                lines = [line.strip() for line in (done.stderr or done.stdout).splitlines()
                         if line.strip()]
                why = lines[-1][:160].replace("\t", " ") if lines \
                    else "exit %d" % done.returncode
                return {key_of(sheets[0]): self.stopped(why)}
            half = len(sheets) // 2
            out = self.run(sheets[:half])
            out.update(self.run(sheets[half:]))
            return out
        scored = {}
        with open(result, newline="") as handle:
            reader = csv.DictReader(handle)
            names = reader.fieldnames or []
            # the key is the first column of the result, named or not
            first = KEY_COLUMN if KEY_COLUMN in names else (names[0] if names else None)
            for row in reader:
                scored[row[first]] = tuple(str(row[c]).strip() for c in WRITTEN.values())
        return {key_of(s): scored.get(key_of(s), self.silent()) for s in sheets}


def provenance(oncovi_dir, clone_state=None):
    """State of the clone and date of its resources. clone_state: the line
    of bin/check_pinned_clone.py, when the step ran it."""
    folder = Path(oncovi_dir)
    resources = folder / "resources"
    newest = max((f.stat().st_mtime for f in resources.iterdir() if f.is_file()), default=0) \
        if resources.is_dir() else 0
    date = datetime.date.fromtimestamp(newest).isoformat() if newest else "unknown"
    if clone_state:
        return "OncoVI %s; resources last prepared %s" % (clone_state, date)
    quiet = dict(os.environ, GIT_OPTIONAL_LOCKS="0")     # never write to the clone
    commit = subprocess.run(["git", "-C", str(folder), "log", "-1", "--format=%h %cs"],
                            capture_output=True, text=True, env=quiet).stdout.strip() or "unknown"
    return "OncoVI commit %s; resources last prepared %s" % (commit, date)


def whole_number(text):
    try:
        return int(text) == float(text)
    except ValueError:
        return False


def score_rows(sheets, scorer, chunk_rows, jobs):
    """One result per sheet row: (points, class, criteria) or a reason."""
    usable = {}
    for sheet in sheets:
        if sheet is not None:
            usable.setdefault(key_of(sheet), sheet)
    todo = list(usable.values())
    chunks = [todo[i:i + chunk_rows] for i in range(0, len(todo), chunk_rows)]
    found = {}
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for part in pool.map(scorer.run, chunks):
            found.update(part)
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, help="the clinical table")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--columns", required=True)
    ap.add_argument("--input-columns", required=True,
                    help="what each cell of OncoVI's sheet is filled from")
    ap.add_argument("--oncovi-dir", required=True, type=Path)
    ap.add_argument("--oncovi-python", default=sys.executable)
    ap.add_argument("--chunk-rows", type=int, default=40)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--workdir", type=Path)
    ap.add_argument("--clone-state",
                    help="result line of check_pinned_clone.py, written above the header")
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        columns = Columns(args.columns)
        mapping = read_mapping(args.input_columns)
        new = columns.written_by(STEP, TABLE)
        if set(new) != set(WRITTEN):
            raise OncoviError(
                "the column table gives the step %s the columns %s; this script writes %s"
                % (STEP, ", ".join(new), ", ".join(sorted(WRITTEN))))
        if not args.oncovi_dir.joinpath(*SCRIPT).is_file():
            raise OncoviError("no OncoVI under %s" % args.oncovi_dir)
        if args.chunk_rows < 1:
            raise OncoviError("--chunk-rows must be at least 1")
        head, header, handle = data_lines(args.table)
        with handle:
            needed = [column for _, column, _ in mapping if column is not None]
            absent = sorted({name for name in needed if name not in header})
            if absent:
                raise OncoviError("%s has no column %s" % (args.table, ", ".join(absent)))
            lines = []
            for number, raw in enumerate(handle, start=1):
                cells = raw.rstrip("\n").split("\t")
                if len(cells) != len(header):
                    raise OncoviError("%s: row %d has %d cells, the header has %d"
                                      % (args.table, number, len(cells), len(header)))
                lines.append(cells)
        place = {name: number for number, name in enumerate(header)}
        word = rules.values("missing", "prefix")[0]
        sheets = []
        for cells in lines:
            sheet = sheet_row({name: cells[place[name]] for name in set(needed)}, mapping, rules)
            # OncoVI reads the position as a whole number
            sheets.append(sheet if whole_number(sheet["POS"]) else None)
        with tempfile.TemporaryDirectory(dir=args.workdir) as folder:
            scorer = Scorer(args.oncovi_dir, args.oncovi_python, folder, word)
            found = score_rows(sheets, scorer, args.chunk_rows, args.jobs)
        results = []
        for sheet in sheets:
            if sheet is None:
                results.append("%s: the row has no position OncoVI can read" % word)
            else:
                results.append(found.get(key_of(sheet), scorer.silent()))
        scored = sum(1 for r in results if isinstance(r, tuple))
        stopped = sum(1 for r in results if not isinstance(r, tuple) and STOPPED in r)
        said = ("small_variant_oncovi.py %s; %s; %d rows, %d scored, %d not assessed; "
                "%d OncoVI runs" % (__version__, provenance(args.oncovi_dir, args.clone_state),
                                    len(lines), scored, len(lines) - scored, scorer.runs))
        order = new_header(header, new, columns.order(TABLE))
        missing = rules.value("missing", "value")
        with open(args.out, "w") as out:
            for line in head:
                out.write(line + "\n")
            out.write(HEAD + said + "\n")
            out.write("\t".join(order) + "\n")
            for cells, result in zip(lines, results):
                if isinstance(result, tuple):
                    values = dict(zip(WRITTEN.values(), result))
                    written = {name: (values[WRITTEN[name]].replace("\t", " ") or missing)
                               for name in new}
                else:
                    written = {name: result for name in new}
                out.write("\t".join(written[name] if name in written else cells[place[name]]
                                    for name in order) + "\n")
    except (AssetError, FilterError, OncoviError, OSError) as error:
        sys.stderr.write("small_variant_oncovi: ERROR: %s\n" % error)
        return 1
    sys.stderr.write("small_variant_oncovi: %s\n" % said)
    given = sum(1 for sheet in sheets if sheet is not None)
    if given and scored == 0 and stopped == given:
        first = next(r for r in results if not isinstance(r, tuple) and STOPPED in r)
        sys.stderr.write("small_variant_oncovi: ERROR: OncoVI stopped with an error on every "
                         "one of the %d rows it was given. First: %s\n" % (given, first))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
