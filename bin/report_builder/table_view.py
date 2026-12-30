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
from decimal import Decimal

NUMBER = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$", re.I)
BESIDE = " | "
DIGITS = re.compile(r"(\d+)")


class ViewError(Exception):
    pass


def to_number(text):
    """The number a cell holds, or None. A cell with one number for each of two
    references, "99.1 | 99.5", is read by the first."""
    t = str(text).strip()
    if BESIDE in t:
        both = [p.strip() for p in t.split(BESIDE)]
        t = both[0] if all(NUMBER.match(p) for p in both) else t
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
        # A cell of several terms, joined by the text the filter names
        # (split): kept when one of its terms is not among the values.
        if filt.get("split"):
            values = {str(v) for v in filt["values"]}
            return any(term not in values for term in cell.split(str(filt["split"])))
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


def _unset(value) -> bool:
    return value is None or value == ""


def _plain(number) -> str:
    """A number as the page writes it: 3 and not 3.0, 0.00001 and not
    1e-05, and below a millionth 1e-7 and not 1e-07."""
    number = float(number)
    if number == int(number) and abs(number) < 1e21:
        return str(int(number))
    text = repr(number)
    if "e" not in text:
        return text
    if 1e-6 <= abs(number) < 1e21:
        return format(Decimal(text), "f")
    mantissa, _e, exponent = text.partition("e")
    return f"{mantissa}e{'+' if int(exponent) > 0 else ''}{int(exponent)}"


def control_side(control) -> str:
    """The side of the range a control with a number sets (side of
    report_engine.js)."""
    return "max" if control["kind"] == "highest" else "min"


def any_number(control) -> bool:
    """Whether a control takes any number that is not below zero, or whole
    numbers only (anyNumber of report_engine.js)."""
    return control["kind"] in ("lowest", "highest")


def bound(control, number) -> dict:
    """The filter a control with a number sets on its column, rows without
    a number kept (bound of report_engine.js)."""
    if control_side(control) == "max":
        return {"kind": "range", "min": None, "max": number, "words": "keep"}
    return {"kind": "range", "min": number, "max": None, "words": "keep"}


def filter_key(filt) -> str:
    """A filter as one text, for comparing two of them (filterKey of
    report_engine.js)."""
    if not filt:
        return ""
    if filt["kind"] == "range":
        return "range|{}|{}|{}".format(
            "" if _unset(filt.get("min")) else _plain(filt["min"]),
            "" if _unset(filt.get("max")) else _plain(filt["max"]),
            "drop" if filt.get("words") == "drop" else "keep")
    if filt["kind"] == "contains":
        return "contains|" + str(filt["text"])
    return (filt["kind"] + "|" + "\u0001".join(str(v) for v in filt["values"])
            + ("\u0002" + str(filt["split"])
               if filt["kind"] == "not_in" and filt.get("split") else ""))


def show_columns(control) -> list:
    names = []
    for button in control["buttons"]:
        for name in button["filters"]:
            if name not in names:
                names.append(name)
    return names


def read_controls(controls, filters) -> dict:
    """What the row of controls of a table shown as events reads from the
    filters of a state (readControls of report_engine.js)."""
    out = {"show": -1, "values": {}, "other": []}
    accounted = set()
    for control in controls:
        if control["kind"] == "show":
            columns = show_columns(control)
            for i, button in enumerate(control["buttons"]):
                if all(filter_key(button["filters"].get(n)) == filter_key(filters.get(n))
                       for n in columns):
                    out["show"] = i
                    accounted |= set(columns)
                    break
            continue
        filt = filters.get(control["column"])
        out["values"][control["name"]] = None
        if not filt:
            continue
        if control["kind"] == "ticks":
            # A list of ticks reads the values that are not ticked.
            if filt.get("kind") == "not_in" \
                    and (filt.get("split") or "") == (control.get("split") or ""):
                out["values"][control["name"]] = [str(v) for v in filt["values"]]
                accounted.add(control["column"])
            continue
        if control["kind"] == "contains":
            if filt.get("kind") == "contains":
                out["values"][control["name"]] = str(filt["text"])
                accounted.add(control["column"])
            continue
        mine = control_side(control)
        other = "max" if mine == "min" else "min"
        if (filt.get("kind") == "range" and _unset(filt.get(other))
                and filt.get("words") != "drop" and not _unset(filt.get(mine))
                and float(filt[mine]) >= 0
                and (any_number(control)
                     or float(filt[mine]) == int(float(filt[mine])))):
            value = float(filt[mine])
            out["values"][control["name"]] = int(value) if value == int(value) else value
            accounted.add(control["column"])
    out["other"] = [n for n in filters if n not in accounted]
    return out


def filter_text(label, filt) -> str:
    """A filter in words (filterText of report_engine.js)."""
    def shown(value):
        return "(empty)" if value == "" else str(value)
    if filt["kind"] == "in":
        return f"{label} is " + " or ".join(shown(v) for v in filt["values"])
    if filt["kind"] == "not_in" and filt.get("split"):
        return f"{label} has a term other than " + " or ".join(shown(v) for v in filt["values"])
    if filt["kind"] == "not_in":
        return f"{label} is not " + " or ".join(shown(v) for v in filt["values"])
    if filt["kind"] == "contains":
        return f"{label} contains “{filt['text']}”"
    parts = []
    if not _unset(filt.get("min")):
        parts.append("≥ " + _plain(filt["min"]))
    if not _unset(filt.get("max")):
        parts.append("≤ " + _plain(filt["max"]))
    return (f"{label} " + " and ".join(parts)
            + ("" if filt.get("words") == "drop" else " (rows without a number kept)"))


def control_text(form, control, read) -> str:
    """One control in words, as `read` reads it back from the filters
    (controlText of report_engine.js)."""
    if control["kind"] == "show":
        return form["labels"]["show"] + ": " + (
            control["buttons"][read["show"]]["label"]
            if read["show"] >= 0 else form["labels"]["custom"])
    value = read["values"][control["name"]]
    if value is None:
        return f"{control['label']} {form['labels']['any']}"
    if control["kind"] == "ticks":
        return f"{control['label']} {form['labels']['without']} " + ", ".join(value)
    if control["kind"] == "contains":
        return f"{control['label']} \u201c{value}\u201d"
    return f"{control['label']} {_plain(value)}"


def named_sort(form, sort) -> int:
    """The place of a sort among the named sorts of a form
    (form.browser.sorts), -1 where it is none of them or the form names
    none (namedSort of report_engine.js)."""
    def plain(entries):
        return [(s["column"], "desc" if s.get("dir") == "desc" else "asc")
                for s in entries or []]
    for i, entry in enumerate((form.get("browser") or {}).get("sorts") or []):
        if plain(entry["sort"]) == plain(sort):
            return i
    return -1


def describe_view(form, filters, labels=None) -> list:
    """The values in force, in words (describeView of report_engine.js)."""
    filters = filters or {}
    read = read_controls(form["controls"], filters)
    parts = [control_text(form, control, read) for control in form["controls"]]
    for name in read["other"]:
        parts.append(filter_text((labels or {}).get(name, name), filters[name]))
    return parts


def describe_changed(form, filters, start, labels=None, off="{value}") -> list:
    """The values of the filters that are not those a table starts with, in
    words (describeChanged of report_engine.js)."""
    filters, start, n = filters or {}, start or {}, len(form["controls"])
    now, then = describe_view(form, filters, labels), describe_view(form, start, labels)
    out = [text for text, was in zip(now[:n], then[:n]) if text != was]
    out += [text for text in now[n:] if text not in then[n:]]
    out += [off.replace("{value}", then[n + i]) for i, name in enumerate(read_controls(form["controls"], start)["other"])
            if not filters.get(name)]
    return out


def describe_sort(form, sort, labels=None) -> list:
    """The sort in force, in words, one entry per column (describeSort of
    report_engine.js): the heading of the cell that sorts on the column,
    or the label of the column, and the direction."""
    named = named_sort(form, sort)
    if named >= 0 and sort:
        return [f"{form['labels']['sorted']} {form['browser']['sorts'][named]['label']}"]
    parts = []
    for s in sort or []:
        cell = next((c for c in form["cells"]["row"]
                     if c.get("sort") and c["sort"]["column"] == s["column"]), None)
        name = cell["heading"] if cell else (labels or {}).get(s["column"], s["column"])
        parts.append(f"{form['labels']['sorted']} {name} "
                     + ("\u25bc" if s.get("dir") == "desc" else "\u25b2"))
    return parts


def sort_rows(rows, columns, sort, words=()) -> list:
    """The rows in the order a sort puts them: by the rank of their cells
    in each column of the sort, then as they stand in the table. `columns`
    is {name: [cells]} of the whole table; a column of the sort that is not
    among them is passed over (sortRows of report_engine.js)."""
    words = set(words) | {""}
    keys = []
    for s in sort or []:
        if s["column"] in columns:
            cells = columns[s["column"]]
            keys.append((cells, ranks(cells, words, s.get("dir") == "desc")))
    return sorted(rows, key=lambda r: tuple(rank[cells[r]] for cells, rank in keys) + (r,))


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


# Where a line of a printed cell may break (breakable of report_engine.js).
PIECE = 10
WHOLE_WORD = re.compile(r"[A-Za-z]{1,18}")
BASES = re.compile(r"[ACGTN]+")
MARKS = r":;,_./|)>=\]\-"
INSIDE = rf"(?:,(?=\d)|[^{MARKS}])"


def stays_whole(word) -> bool:
    return len(word) <= PIECE or bool(WHOLE_WORD.fullmatch(word) and not BASES.fullmatch(word))


def breakable(text) -> list:
    """A text in the pieces between which a line may break. A word of the
    language stays whole. Any other run of letters, digits and marks that is
    longer than PIECE may break after each mark inside it (not after the comma
    of a number), and every PIECE letters where it holds none, so that no cell of a printed table asks for
    more room than a word. The pieces joined are the text."""
    out = []
    for word in re.findall(r"\s+|\S+", str(text)):
        if word[0].isspace() or stays_whole(word) \
                or stays_whole(re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", word)):
            out.append(word)
            continue
        for piece in re.findall(rf"{INSIDE}*(?:(?!,\d)[{MARKS}])+|{INSIDE}+", word):
            if stays_whole(re.sub(r"[^A-Za-z0-9]+$", "", piece)):
                out.append(piece)
            else:
                out += [piece[i:i + PIECE] for i in range(0, len(piece), PIECE)]
    return out
