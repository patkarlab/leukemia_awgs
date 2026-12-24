#!/usr/bin/env python3
"""
table_view.py

Works out, in Python, which rows of a table a view of the report shows and in
which order: the same rules as report_engine.js, written a second time on
purpose. The page uses the engine; the check of a built report, the final
report made without a browser and the choice of rows that get an IGV page
use this file. tests/test_report_engine.py runs both on the same tables and
states and holds them to the same answer, so the two cannot drift apart
unnoticed.

The rules, as in the engine:
  - a filter on values keeps the rows whose cell is one of them (or none of
    them); a filter on text keeps the rows whose cell contains it, whatever
    the case of the letters;
  - a filter on a number keeps the rows whose cell is not a number, unless
    it says words: drop;
  - a sort puts the cells that are not a value last, whichever way the
    column is sorted; in a column of numbers every cell that is not a number
    sorts last; rows that are equal keep the order of the source file.
"""

from __future__ import annotations

import functools
import math
import re

NUMBER = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$", re.I)
DIGITS = re.compile(r"(\d+)")


class ViewError(Exception):
    pass


def to_number(text):
    """The number a cell holds, or None."""
    t = str(text).strip()
    return float(t) if NUMBER.match(t) else None


def natural_compare(a, b) -> int:
    """Text in the order a reader expects: runs of digits by their value,
    capital and small letters together."""
    x, y = str(a).lower(), str(b).lower()
    i = j = 0
    while i < len(x) and j < len(y):
        dx, dy = x[i].isascii() and x[i].isdigit(), y[j].isascii() and y[j].isdigit()
        if dx and dy:
            si, sj = i, j
            while i < len(x) and x[i].isascii() and x[i].isdigit():
                i += 1
            while j < len(y) and y[j].isascii() and y[j].isdigit():
                j += 1
            nx, ny = x[si:i].lstrip("0") or "0", y[sj:j].lstrip("0") or "0"
            if len(nx) != len(ny):
                return len(nx) - len(ny)
            if nx != ny:
                return -1 if nx < ny else 1
        else:
            cx, cy = _unit(x[i]), _unit(y[j])
            if cx != cy:
                return cx - cy
            i += 1
            j += 1
    if len(x) - i != len(y) - j:
        return (len(x) - i) - (len(y) - j)
    return -1 if a < b else 1 if a > b else 0


def _unit(char) -> int:
    """The first UTF-16 code unit of a character, which is what the engine
    compares."""
    code = ord(char)
    return code if code < 0x10000 else 0xD800 + ((code - 0x10000) >> 10)


def is_numeric(values, words, declared="") -> bool:
    """A column of numbers: declared so, or every cell that is not a word of
    the report is a number and there is at least one."""
    if declared == "number":
        return True
    if declared == "text":
        return False
    some = False
    for value in values:
        if to_number(value) is not None:
            some = True
        elif value not in words:
            return False
    return some


def passes(filt, cell) -> bool:
    kind = filt.get("kind")
    if kind == "in":
        return cell in [str(v) for v in filt["values"]]
    if kind == "not_in":
        return cell not in [str(v) for v in filt["values"]]
    if kind == "contains":
        return str(filt["text"]).lower() in cell.lower()
    if kind == "range":
        number = to_number(cell)
        if number is None:
            return filt.get("words") != "drop"
        low = -math.inf if filt.get("min") in (None, "") else float(filt["min"])
        high = math.inf if filt.get("max") in (None, "") else float(filt["max"])
        return low <= number <= high
    raise ViewError(f"a filter of a kind that is not known: {kind!r}")


def ranks(cells, words, descending=False, declared="") -> dict:
    """{distinct value: rank} for a sort."""
    distinct = list(dict.fromkeys(cells))
    numeric = is_numeric(distinct, words, declared)

    def last(value):
        return to_number(value) is None if numeric else value in words

    def compare(a, b):
        la, lb = last(a), last(b)
        if la != lb:
            return 1 if la else -1
        if not la and numeric:
            na, nb = to_number(a), to_number(b)
            if na != nb:
                return -1 if na < nb else 1
        return natural_compare(a, b)

    order = sorted(distinct, key=functools.cmp_to_key(compare))
    n_values = sum(1 for v in order if not last(v))
    return {value: ((n_values - 1 - k) if descending else k) if k < n_values else k
            for k, value in enumerate(order)}


def evaluate(columns, state, words=(), types=None) -> list:
    """The rows a state shows, in the order it shows them. `columns` is
    {name: [cells]}; `state` holds filters {column: filter} and sort
    [{column, dir}]."""
    types = types or {}
    words = set(words) | {""}
    n = len(next(iter(columns.values()))) if columns else 0
    rows = list(range(n))
    for name, filt in (state.get("filters") or {}).items():
        if name not in columns:
            raise ViewError(f"no column {name}")
        cells = columns[name]
        rows = [r for r in rows if passes(filt, cells[r])]
    keys = []
    for s in state.get("sort") or []:
        if s["column"] not in columns:
            raise ViewError(f"no column {s['column']}")
        cells = columns[s["column"]]
        rank = ranks(cells, words, s.get("dir") == "desc", types.get(s["column"], ""))
        keys.append((cells, rank))
    if keys:
        rows.sort(key=lambda r: tuple(rank[cells[r]] for cells, rank in keys) + (r,))
    return rows
