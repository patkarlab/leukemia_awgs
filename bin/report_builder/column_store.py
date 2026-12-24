#!/usr/bin/env python3
"""
column_store.py

Writes a table of a case report by column, and reads it back.

The page of a report cannot hold a table of some hundred thousand rows, and
a page opened from a disk may not read other files, only load scripts. So
each table is written beside the page as script files. A column is the list
of its distinct values, in the order they first occur, and one number per
row that says which value the row holds; the numbers are packed (one, two or
four bytes each, little end first) and written as base64. A column with one
value in every row holds that value only.

  data/<table>/all.js       a table of few cells: every column in one file
  data/<table>/c0000.js     a large table: one file per column, loaded when
                            the column is shown, sorted or filtered

Each file is one call that the page understands:

  REPORT_DATA.columns("<table>", {"<column>": {"v": [...], "w": 1, "b": "..."}});

Nothing is changed on the way: every cell of the source file is a cell of
the store, empty cells included, and the rows keep the order of the file.
read_columns() gives the cells back from the files, which is how the check
of a built report compares the page with its source without a browser.
"""

from __future__ import annotations

import array
import base64
import csv
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

CALL = "REPORT_DATA.columns("
ONE_FILE = "all.js"
ONE_FILE_CELLS = 2_000_000
WIDTHS = ((1, "B", 1 << 8), (2, "H", 1 << 16), (4, "I", 1 << 32))

csv.field_size_limit(sys.maxsize)


class StoreError(Exception):
    pass


def open_text(path):
    path = Path(path)
    if path.suffix == ".gz":
        return gzip.open(path, "rt", newline="")
    return open(path, newline="")


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


class ColumnTable:
    """A table held by column: notes (the leading '#' lines), names, and per
    column the distinct values and one code per row."""

    def __init__(self, names):
        if len(set(names)) != len(names):
            twice = sorted({n for n in names if names.count(n) > 1})
            raise StoreError(f"column named twice: {', '.join(twice)}")
        self.notes = []
        self.names = list(names)
        self.values = [[] for _ in names]
        self._index = [{} for _ in names]
        self.codes = [array.array("I") for _ in names]
        self.rows = 0

    def add_row(self, cells):
        if len(cells) != len(self.names):
            raise StoreError(f"row {self.rows + 1} has {len(cells)} cells, "
                             f"the header {len(self.names)}")
        for i, cell in enumerate(cells):
            index = self._index[i]
            code = index.get(cell)
            if code is None:
                code = index[cell] = len(self.values[i])
                self.values[i].append(cell)
            self.codes[i].append(code)
        self.rows += 1

    def add_column(self, name, cells, at=None):
        """A column the builder adds; `cells` has one cell per row."""
        if name in self.names:
            raise StoreError(f"column {name} is already there")
        if len(cells) != self.rows:
            raise StoreError(f"column {name}: {len(cells)} cells for "
                             f"{self.rows} rows")
        index, values, codes = {}, [], array.array("I")
        for cell in cells:
            code = index.get(cell)
            if code is None:
                code = index[cell] = len(values)
                values.append(cell)
            codes.append(code)
        at = len(self.names) if at is None else at
        self.names.insert(at, name)
        self.values.insert(at, values)
        self._index.insert(at, index)
        self.codes.insert(at, codes)

    def column(self, name):
        """The cells of a column, one per row."""
        i = self.names.index(name)
        values = self.values[i]
        return [values[c] for c in self.codes[i]]

    def cell(self, name, row):
        i = self.names.index(name)
        return self.values[i][self.codes[i][row]]

    def row(self, row):
        return [self.values[i][self.codes[i][row]]
                for i in range(len(self.names))]


def read_source(path) -> ColumnTable:
    """A tab-separated table, plain or gzipped, read by column. Lines that
    start with '#' before the header are notes."""
    with open_text(path) as fh:
        notes = []
        for line in fh:
            if line.startswith("#"):
                notes.append(line.rstrip("\r\n"))
                continue
            header = line.rstrip("\r\n").split("\t")
            break
        else:
            raise StoreError(f"{path}: no header line")
        table = ColumnTable(header)
        table.notes = notes
        try:
            for cells in csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
                table.add_row(cells)
        except StoreError as exc:
            raise StoreError(f"{path}: {exc}") from exc
    return table


def join_sources(parts) -> ColumnTable:
    """One table from several: `parts` is a list of (cells that say where
    the rows come from, ColumnTable). The columns are those of every part,
    in the order they first occur; a column that a part does not have reads
    "not applicable" in its rows. The first columns say where a row comes
    from."""
    lead = []
    for where, _table in parts:
        for name in where:
            if name not in lead:
                lead.append(name)
    names = list(lead)
    for _where, table in parts:
        for name in table.names:
            if name in lead:
                raise StoreError(f"column {name} is both in a source table "
                                 f"and added by the builder")
            if name not in names:
                names.append(name)
    out = ColumnTable(names)
    for where, table in parts:
        out.notes += [n for n in table.notes if n not in out.notes]
        at = {name: i for i, name in enumerate(table.names)}
        for r in range(table.rows):
            cells = table.row(r)
            out.add_row([where[name] if name in where
                         else cells[at[name]] if name in at
                         else "not applicable" for name in names])
    return out


def payload(values, codes, rows):
    """What a data file holds for one column."""
    if len(values) <= 1:
        return {"v": list(values) if rows else [], "w": 0}
    for width, kind, limit in WIDTHS:
        if len(values) <= limit:
            packed = array.array(kind, codes)
            if sys.byteorder != "little":
                packed.byteswap()
            return {"v": list(values), "w": width,
                    "b": base64.b64encode(packed.tobytes()).decode("ascii")}
    raise StoreError("a column with more distinct values than can be held")


def file_text(table_id, columns) -> str:
    return (CALL + json.dumps(table_id) + ","
            + json.dumps(columns, ensure_ascii=True, separators=(",", ":"))
            + ");\n")


def write_columns(table: ColumnTable, table_id: str, folder: Path) -> dict:
    """Writes the table under folder/<table_id>/ and returns {column: file},
    the file of each column relative to `folder`."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", table_id):
        raise StoreError(f"not a table id: {table_id!r}")
    out = folder / table_id
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    if table.rows * len(table.names) <= ONE_FILE_CELLS:
        columns = {name: payload(table.values[i], table.codes[i], table.rows)
                   for i, name in enumerate(table.names)}
        (out / ONE_FILE).write_text(file_text(table_id, columns))
        files = {name: f"{table_id}/{ONE_FILE}" for name in table.names}
    else:
        for i, name in enumerate(table.names):
            rel = f"{table_id}/c{i:04d}.js"
            (folder / rel).write_text(file_text(table_id, {
                name: payload(table.values[i], table.codes[i], table.rows)}))
            files[name] = rel
    return files


def read_file(path) -> tuple:
    """(table id, {column: payload}) of one data file."""
    text = Path(path).read_text()
    if not text.startswith(CALL) or not text.rstrip().endswith(");"):
        raise StoreError(f"{path}: not a data file of a report")
    body = "[" + text.rstrip()[len(CALL):-2] + "]"
    table_id, columns = json.loads(body)
    return table_id, columns


def cells_of(column, rows):
    """The cells of a column, one per row, from what its file holds."""
    values = column["v"]
    if not column["w"]:
        if rows and len(values) != 1:
            raise StoreError("a column of one value that holds "
                             f"{len(values)}")
        return [values[0]] * rows if rows else []
    kind = {w: k for w, k, _ in WIDTHS}[column["w"]]
    packed = array.array(kind)
    packed.frombytes(base64.b64decode(column["b"]))
    if sys.byteorder != "little":
        packed.byteswap()
    if len(packed) != rows:
        raise StoreError(f"a column of {len(packed)} cells in a table of "
                         f"{rows} rows")
    return [values[c] for c in packed]


def read_columns(folder: Path, table_id: str, files: dict, rows: int,
                 names=None) -> dict:
    """{column: [cells]} of a table as its data files hold it. `files` is
    {column: file} of the manifest; `names` limits the columns read."""
    wanted = list(files) if names is None else list(names)
    loaded, out = {}, {}
    for name in wanted:
        rel = files[name]
        if rel not in loaded:
            found_id, columns = read_file(Path(folder) / rel)
            if found_id != table_id:
                raise StoreError(f"{rel} holds table {found_id}, not "
                                 f"{table_id}")
            loaded[rel] = columns
        if name not in loaded[rel]:
            raise StoreError(f"{rel} does not hold column {name}")
        out[name] = cells_of(loaded[rel][name], rows)
    return out
