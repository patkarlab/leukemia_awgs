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

Some columns of a table follow the row chosen in another table: they read
differently for each row that can be chosen there. The table as it stands
holds them for the row the report starts on; for every other row they are
written once more, under a folder of their own, and each such file names
the row as the third value of its call:

  data/<table>/at_02/all.js   REPORT_DATA.columns("<table>", {...}, "<key>");

A table that is shown as a browser is also written by row, in pieces of
some hundred rows each: the page shows every column of a row that is
opened, and reads them from the piece the row lies in. A piece holds its
rows as lists of cells in the order of the columns the manifest names, as
JSON that is packed with gzip and written as base64:

  data/<table>/rows/p00000.js   REPORT_DATA.piece("<table>", 0, "<base64>");

A column that is read under an opened row only is left out of the files by
column and stands in the pieces alone.

One thing is changed on the way: an internet address in a cell is held
without its scheme ("https://" and the like), so that no file of the report
holds an address a browser could load. Every other cell of the source file
is a cell of the store as it stands, empty cells included, and the rows
keep the order of the file.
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
PIECE_CALL = "REPORT_DATA.piece("
PIECE_FOLDER = "rows"
PIECE_ROWS = 256
ONE_FILE = "all.js"
ONE_FILE_CELLS = 2_000_000
WIDTHS = ((1, "B", 1 << 8), (2, "H", 1 << 16), (4, "I", 1 << 32))

SCHEME = re.compile(r"(?:https?|ftp)://")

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

    def drop_schemes(self) -> int:
        """Holds every internet address in a cell without its scheme
        ("https://" and the like), as a record: no file the report writes
        then holds an address a browser could load, and the cell still
        says where. Returns the number of cells changed."""
        changed = 0
        for i, values in enumerate(self.values):
            if not any("://" in value and SCHEME.search(value) for value in values):
                continue
            index, kept, codes, new = {}, [], array.array("I"), {}
            for code in self.codes[i]:
                if code not in new:
                    cell = SCHEME.sub("", values[code])
                    if cell not in index:
                        index[cell] = len(kept)
                        kept.append(cell)
                    new[code] = (index[cell], cell != values[code])
                at, other = new[code]
                changed += other
                codes.append(at)
            self.values[i], self._index[i], self.codes[i] = kept, index, codes
        self.schemes_dropped = getattr(self, "schemes_dropped", 0) + changed
        return changed

    def cell(self, name, row):
        i = self.names.index(name)
        return self.values[i][self.codes[i][row]]

    def row(self, row):
        return [self.values[i][self.codes[i][row]]
                for i in range(len(self.names))]


def read_source(path) -> ColumnTable:
    """A tab-separated table, plain or gzipped, read by column. Lines that
    start with '#' before the header are notes. An internet address in a
    cell or in a note is held without its scheme (ColumnTable.drop_schemes):
    the builder, the check and the final report all read a source here, so
    they hold the same cell."""
    with open_text(path) as fh:
        notes = []
        for line in fh:
            if line.startswith("#"):
                notes.append(SCHEME.sub("", line.rstrip("\r\n")))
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
    table.drop_schemes()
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


def file_text(table_id, columns, key=None) -> str:
    return (CALL + json.dumps(table_id) + ","
            + json.dumps(columns, ensure_ascii=True, separators=(",", ":"))
            + ("" if key is None else "," + json.dumps(key, ensure_ascii=True))
            + ");\n")


def write_columns(table: ColumnTable, table_id: str, folder: Path,
                  part=None, key=None, skip=()) -> dict:
    """Writes the table under folder/<table_id>/ and returns {column: file},
    the file of each column relative to `folder`. The columns named in
    `skip` are not written and are not in what is returned.

    With `part` and `key` the columns are those of the table that follow
    the row chosen in another table, as they read for the row `key`: they
    are written under folder/<table_id>/<part>/, and each file says which
    row its columns are of."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", table_id):
        raise StoreError(f"not a table id: {table_id!r}")
    if (part is None) != (key is None) \
            or (part is not None and not re.fullmatch(r"[a-z][a-z0-9_]*", part)):
        raise StoreError(f"table {table_id}: the columns of a chosen row are "
                         f"written with a folder name and the key of the row")
    under = table_id if part is None else f"{table_id}/{part}"
    out = folder / under
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    skip = set(skip)
    if table.rows * len(table.names) <= ONE_FILE_CELLS:
        columns = {name: payload(table.values[i], table.codes[i], table.rows)
                   for i, name in enumerate(table.names) if name not in skip}
        (out / ONE_FILE).write_text(file_text(table_id, columns, key))
        files = {name: f"{under}/{ONE_FILE}" for name in columns}
    else:
        for i, name in enumerate(table.names):
            if name in skip:
                continue
            rel = f"{under}/c{i:04d}.js"
            (folder / rel).write_text(file_text(table_id, {
                name: payload(table.values[i], table.codes[i], table.rows)}, key))
            files[name] = rel
    return files


def piece_text(table_id, number, rows) -> str:
    """One piece of the rows of a table as the script the page loads: the
    rows as lists of cells, written as JSON, packed with gzip (without a
    time, so that the same rows give the same file) and held as base64."""
    text = json.dumps(rows, ensure_ascii=True, separators=(",", ":"))
    packed = gzip.compress(text.encode("ascii"), compresslevel=6, mtime=0)
    return (PIECE_CALL + json.dumps(table_id) + "," + str(number) + ","
            + json.dumps(base64.b64encode(packed).decode("ascii")) + ");\n")


def write_pieces(table: ColumnTable, table_id: str, folder: Path, names,
                 size=PIECE_ROWS) -> dict:
    """Writes the rows of the table once more by row, under
    folder/<table_id>/rows/, `size` rows to a piece, and returns {size,
    columns, files}: the columns a row of a piece holds, in their order,
    and the file of each piece relative to `folder`. Row r lies in piece
    r // size, at place r % size."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", table_id):
        raise StoreError(f"not a table id: {table_id!r}")
    absent = [n for n in names if n not in table.names]
    if absent or size < 1:
        raise StoreError(f"table {table_id}: the pieces of its rows name columns "
                         f"it does not have ({', '.join(absent)}), or no size")
    (folder / table_id / PIECE_FOLDER).mkdir(parents=True, exist_ok=True)
    held = [(table.values[table.names.index(n)], table.codes[table.names.index(n)])
            for n in names]
    files = []
    for number, first in enumerate(range(0, table.rows, size)):
        columns = [[values[c] for c in codes[first:first + size]]
                   for values, codes in held]
        rel = f"{table_id}/{PIECE_FOLDER}/p{number:05d}.js"
        (folder / rel).write_text(piece_text(table_id, number, list(zip(*columns))))
        files.append(rel)
    return {"size": size, "columns": list(names), "files": files}


def read_piece(path) -> tuple:
    """(table id, number, rows) of one piece of the rows of a table; a row
    is the list of its cells."""
    text = Path(path).read_text()
    if not text.startswith(PIECE_CALL) or not text.rstrip().endswith(");"):
        raise StoreError(f"{path}: not a piece of the rows of a table")
    try:
        body = json.loads("[" + text.rstrip()[len(PIECE_CALL):-2] + "]")
        table_id, number, packed = body
        rows = json.loads(gzip.decompress(base64.b64decode(packed)).decode("ascii"))
    except (ValueError, TypeError, OSError, EOFError) as exc:
        raise StoreError(f"{path}: not a piece of the rows of a table: {exc}") from exc
    if not isinstance(rows, list) or not all(
            isinstance(row, list) and all(isinstance(c, str) for c in row)
            for row in rows):
        raise StoreError(f"{path}: a piece holds rows of cells that are text")
    return table_id, number, rows


def table_of(names, cells, rows) -> ColumnTable:
    """A table from whole columns: `cells` is {name: [one cell per row]}."""
    table = ColumnTable([])
    table.rows = rows
    for name in names:
        table.add_column(name, cells[name])
    return table


def read_file_key(path) -> tuple:
    """(table id, {column: payload}, key) of one data file; the key is
    None for a file that holds columns of the table as it stands."""
    text = Path(path).read_text()
    if not text.startswith(CALL) or not text.rstrip().endswith(");"):
        raise StoreError(f"{path}: not a data file of a report")
    body = json.loads("[" + text.rstrip()[len(CALL):-2] + "]")
    if len(body) not in (2, 3):
        raise StoreError(f"{path}: not a data file of a report")
    return body[0], body[1], body[2] if len(body) == 3 else None


def read_file(path) -> tuple:
    """(table id, {column: payload}) of one data file, whichever row its
    columns are of."""
    table_id, columns, _key = read_file_key(path)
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
                 names=None, keys=None) -> dict:
    """{column: [cells]} of a table as its data files hold it. `files` is
    {column: file} of the manifest; `names` limits the columns read.
    `keys`, {column: key}, names the columns that are read as they stand
    for a chosen row: the file of such a column has to say it is of that
    row, the file of any other column that it is of none."""
    wanted = list(files) if names is None else list(names)
    keys = keys or {}
    loaded, out = {}, {}
    for name in wanted:
        rel = files[name]
        if rel not in loaded:
            found_id, columns, key = read_file_key(Path(folder) / rel)
            if found_id != table_id:
                raise StoreError(f"{rel} holds table {found_id}, not "
                                 f"{table_id}")
            loaded[rel] = (columns, key)
        columns, key = loaded[rel]
        if key != keys.get(name):
            raise StoreError(f"{rel} holds column {name} for the chosen row "
                             f"{key!r}, not for {keys.get(name)!r}")
        if name not in columns:
            raise StoreError(f"{rel} does not hold column {name}")
        out[name] = cells_of(columns[name], rows)
    return out
