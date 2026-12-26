#!/usr/bin/env python3
"""
service_blocks.py

Turns what the outside services said about the rows of a table into the
blocks the page draws under an opened row: one block per service, in the
order of the answers file.

The answers come from the step of the pipeline that asks the services
(bin/report_variant_services.py), one file per case: for every row, by its
key, and every service one of three states, "answer" with what the service
said, "no record", or "not assessed" with the reason. Nothing is asked
here; the builder reads files only.

What a block shows is not written here: the rows of a block, their labels
and their order are assets/report_service_blocks.tsv, and the values that
are shown in other words, in a style or with a text beside them are
assets/report_service_values.tsv. A block of a row without an answer has
no rows: it says the state and the reason.

A block as the page gets it:

  {"heading": text, "state": text, "note": text, "rows": [row, ...]}

and a row is one of

  {"k": "row",  "l": label, "v": value, "s": style, "t": text after it}
  {"k": "fold", "l": label, "h": [heading, ...], "r": [[cell, ...], ...]}
                 a cell is {"v": value, "s": style}
  {"k": "para", "l": label, "v": text}
  {"k": "foot", "v": text}
"""

from __future__ import annotations

import csv
import json
import re

BLOCK_COLUMNS = ["service", "order", "label", "form", "field", "with", "empty", "about"]
VALUE_COLUMNS = ["service", "field", "order", "match", "value", "shown_as", "style",
                 "text", "about"]
FORMS = ("heading", "text", "number", "largest", "named", "words", "rows", "every",
         "paragraph", "fetched")
WITH_DECIMALS = ("number", "largest")
MATCHES = ("contains", "equals", "begins", "at_least", "any")
STYLES = ("strong", "warm", "plain", "cool", "good")
NO_VALUE = "no value"
EMPTY = ("shown", "left out")
NONE = "."
EVERY_FIELD = "*"
PATH = re.compile(r"(answer|derived)(\.[A-Za-z0-9_]+)*$")
NAME = re.compile(r"[A-Za-z0-9_]+$")
FORMAT = 1


class BlockError(Exception):
    """An asset table or the answers file is not what it has to be."""


def read_rows(path, columns):
    rows, header = [], None
    with open(path, newline="") as handle:
        for cells in csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE):
            if not cells or cells[0].startswith("#") or not "".join(cells).strip():
                continue
            if header is None:
                header = cells
                if header != columns:
                    raise BlockError(f"{path}: the columns are {', '.join(columns)}")
                continue
            if len(cells) != len(header) or any(not c.strip() for c in cells):
                raise BlockError(f"{path}: a row of {len(cells)} cells, or with an "
                                 f"empty cell: {cells[:3]}")
            rows.append(dict(zip(header, cells)))
    if header is None:
        raise BlockError(f"{path} has no header line")
    return rows


def alternatives(text):
    """A field as written: [[path, ...], ...], the alternatives in order,
    each the paths whose values stand side by side."""
    return [[p.strip() for p in part.split("+")] for part in text.split(" else ")]


def paths_of(row):
    """Every path a row of the block table names."""
    form, field, extra = row["kind"], row["field"], row["with"]
    out = []
    if field != NONE:
        for item in field.split("|"):
            item = item.split("=", 1)[1] if form == "named" else item
            out.extend(p for alt in alternatives(item) for p in alt)
    if extra != NONE and form in ("text", "number", "fetched"):
        out.append(extra.split("=", 1)[-1])
    return out


def read_blocks(path):
    """{service: [row, ...]} of the block table, each service's rows in
    their order. A row has kind (the form without its number) and decimals
    besides its cells."""
    out = {}
    for row in read_rows(path, BLOCK_COLUMNS):
        where = f"{path}, {row['service']} {row['order']}"
        words = row["form"].split()
        row["kind"] = words[0] if words else ""
        if row["kind"] not in FORMS or len(words) != (2 if row["kind"] in WITH_DECIMALS else 1):
            raise BlockError(f"{where}: the form is one of {', '.join(FORMS)}; "
                             f"number and largest with the count of decimals")
        row["decimals"] = None
        if row["kind"] in WITH_DECIMALS:
            if not words[1].isdigit():
                raise BlockError(f"{where}: {row['form']}: a count of decimals")
            row["decimals"] = int(words[1])
        if not row["order"].isdigit() or row["empty"] not in EMPTY:
            raise BlockError(f"{where}: order is a whole number, empty is "
                             f"{' or '.join(EMPTY)}")
        if (row["field"] == NONE) != (row["kind"] in ("heading", "fetched")):
            raise BlockError(f"{where}: a field, except with heading and fetched")
        if row["kind"] == "named" and any("=" not in item for item in row["field"].split("|")):
            raise BlockError(f"{where}: named: NAME=field, joined by |")
        if row["kind"] == "rows":
            columns = [item.partition("=") for item in row["with"].split("|")]
            if any(not sign or not NAME.match(name.lstrip("@")) for _, sign, name in columns):
                raise BlockError(f"{where}: rows: HEADING=name, joined by |")
        if row["kind"] in ("rows", "every") and (
                len(alternatives(row["field"])) != 1 or "|" in row["field"]
                or "+" in row["field"]):
            raise BlockError(f"{where}: {row['kind']}: one field")
        for item in paths_of(row):
            if not PATH.match(item):
                raise BlockError(f"{where}: {item!r} is not answer.NAME or derived.NAME")
        out.setdefault(row["service"], []).append(row)
    for service, rows in out.items():
        numbers = [int(r["order"]) for r in rows]
        kinds = [r["kind"] for r in rows]
        if numbers != list(range(1, len(rows) + 1)):
            raise BlockError(f"{path}, {service}: the rows stand in their order, "
                             f"from 1 without a gap")
        if kinds[0] != "heading" or kinds.count("heading") != 1 \
                or kinds.count("fetched") > 1 or ("fetched" in kinds and kinds[-1] != "fetched"):
            raise BlockError(f"{path}, {service}: the heading first and once; the "
                             f"line fetched last, if there is one")
    return out


def read_values(path, blocks=None):
    """{(service, field): [row, ...]} of the values table, the rows of a
    field in their order. With `blocks`, every row is held against it: its
    service has a block, and its field is one a row of that block names (or
    a column of one of its folded tables, or every field)."""
    out = {}
    for row in read_rows(path, VALUE_COLUMNS):
        where = f"{path}, {row['service']} {row['field']} {row['order']}"
        if row["match"] not in MATCHES or (row["match"] == "any") != (row["value"] == NONE):
            raise BlockError(f"{where}: match is one of {', '.join(MATCHES)}; any "
                             f"with the value {NONE}, the others with a text")
        if row["match"] == "at_least" and number(row["value"]) is None:
            raise BlockError(f"{where}: at_least with a number")
        if row["style"] not in STYLES + (NONE, NO_VALUE):
            raise BlockError(f"{where}: the style is one of {', '.join(STYLES)}, "
                             f"{NONE} or {NO_VALUE!r}")
        out.setdefault((row["service"], row["field"]), []).append(row)
    for (service, field), rows in out.items():
        if [int(r["order"]) if r["order"].isdigit() else 0 for r in rows] \
                != list(range(1, len(rows) + 1)):
            raise BlockError(f"{path}, {service} {field}: the rows stand in their "
                             f"order, from 1 without a gap")
        if blocks is None or field == EVERY_FIELD and service in blocks:
            continue
        named = set()
        for block_row in blocks.get(service, []):
            named.add(block_row["field"])
            named.update(block_row["field"].split("|"))
            if block_row["kind"] == "rows":
                for item in block_row["with"].split("|"):
                    named.add(block_row["field"] + "." + item.split("=", 1)[1].lstrip("@"))
        if field not in named:
            raise BlockError(f"{path}, {service} {field}: no row of the block table "
                             f"names that field")
    return out


def read_answers(path):
    """The answers file of a case, held to its form."""
    try:
        with open(path) as handle:
            held = json.load(handle)
    except ValueError:
        raise BlockError(f"{path} cannot be read as an answers file")
    good = isinstance(held, dict) and held.get("format") == FORMAT \
        and isinstance(held.get("key_columns"), list) \
        and isinstance(held.get("services"), list) \
        and isinstance(held.get("variants"), dict) \
        and all(isinstance(s, dict) and isinstance(s.get("service"), str)
                for s in held["services"])
    if not good:
        raise BlockError(f"{path}: not an answers file of format {FORMAT}")
    names = [s["service"] for s in held["services"]]
    for key, entries in held["variants"].items():
        if not isinstance(entries, dict) or sorted(entries) != sorted(names) or any(
                not isinstance(e, dict) or not isinstance(e.get("state"), str)
                or not isinstance(e.get("note"), str) for e in entries.values()):
            raise BlockError(f"{path}: the row {key} does not hold a state and a "
                             f"note for each of {', '.join(names)}")
    return held


def number(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if value == value and abs(value) != float("inf") else None


def plain(text):
    """A text as the match contains reads it."""
    return re.sub(r"[ _]", "-", text.lower())


def text_of(value):
    """A value of an answer as text; nothing for no value."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True) if value else ""
    return str(value).strip()


class Blocks:
    """Draws the blocks of a row from its entries of the answers file."""

    def __init__(self, blocks, values, missing):
        self.blocks, self.values, self.missing = blocks, values, missing

    # -- values ---------------------------------------------------------

    def fits(self, row, text):
        how, value = row["match"], row["value"]
        if how == "any":
            return True
        if how == "equals":
            return text == value
        if how == "begins":
            return text.startswith(value)
        if how == "contains":
            return plain(value) in plain(text)
        got = number(text)
        return got is not None and got >= number(value)

    def rule(self, service, field, text):
        """The first row of the values table that fits a value of a field,
        or None."""
        for row in self.values.get((service, field), []):
            if self.fits(row, text):
                return row
        return None

    def none(self, service, text):
        """Whether a text of a service counts as no value."""
        if not text or text == self.missing:
            return True
        row = self.rule(service, EVERY_FIELD, text)
        return bool(row) and row["style"] == NO_VALUE

    def at(self, entry, path):
        value = entry
        for name in path.split("."):
            if not isinstance(value, dict) or name not in value:
                return None
            value = value[name]
        return value

    def read(self, service, entry, field):
        """The text at a field as the block table writes it: the first
        alternative all of whose paths hold a value."""
        for paths in alternatives(field):
            texts = [text_of(self.at(entry, p)) for p in paths]
            if all(not self.none(service, t) for t in texts):
                return " ".join(texts)
        return ""

    def dressed(self, service, field, text, shown=None):
        """(what is written, style, text after it) of a value of a field."""
        row = self.rule(service, field, text)
        shown = text if shown is None else shown
        if row is None or row["style"] == NO_VALUE:
            return shown, "", ""
        return (shown if row["shown_as"] == NONE else row["shown_as"],
                "" if row["style"] == NONE else row["style"],
                "" if row["text"] == NONE else row["text"])

    # -- the rows of a block ---------------------------------------------

    def bracket(self, service, entry, extra):
        """The second field of a row, as the text in brackets after it."""
        if extra == NONE:
            return ""
        words, sign, path = extra.rpartition("=")
        text = self.read(service, entry, path)
        if not text:
            return ""
        return f"({words + ' ' if sign else ''}{text})"

    def line(self, row, value, style="", after=""):
        return {"k": "row", "l": row["label"], "v": value, "s": style, "t": after}

    def draw(self, service, row, entry):
        """The row of the block table for one entry: a row of the page, or
        None where it has no value and is left out."""
        kind, field = row["kind"], row["field"]
        out = None
        if kind in ("text", "number"):
            text = self.read(service, entry, field)
            if text:
                shown = text
                if kind == "number" and number(text) is not None:
                    shown = f"{number(text):.{row['decimals']}f}"
                shown, style, after = self.dressed(service, field, text, shown)
                after = " ".join(t for t in (self.bracket(service, entry, row["with"]),
                                             after) if t)
                out = self.line(row, shown, style, after)
        elif kind == "largest":
            found = [number(self.read(service, entry, f)) for f in field.split("|")]
            found = [f for f in found if f is not None]
            if found:
                text = f"{max(found):.{row['decimals']}f}"
                out = self.line(row, *self.dressed(service, field, text))
        elif kind == "named":
            parts = []
            for item in field.split("|"):
                name, _, path = item.partition("=")
                text = self.read(service, entry, path)
                if text:
                    parts.append(f"{name}: {text}")
            if parts:
                out = self.line(row, " · ".join(parts))
        elif kind == "words":
            words, styles = [], []
            for path in field.split("|"):
                text = self.read(service, entry, path)
                rule = self.rule(service, path, text) if text else None
                if rule is not None and rule["shown_as"] != NONE:
                    words.append(rule["shown_as"])
                    styles.append("" if rule["style"] == NONE else rule["style"])
            if words:
                out = self.line(row, ", ".join(words), next((s for s in styles if s), ""))
        elif kind == "rows":
            records = self.at(entry, field)
            records = [r for r in records if isinstance(r, dict)] \
                if isinstance(records, list) else []
            columns = [item.partition("=") for item in row["with"].split("|")]
            lines = []
            for record in records:
                cells = []
                for _, _, name in columns:
                    text = text_of(record.get(name.lstrip("@")))
                    column = field + "." + name.lstrip("@")
                    if name.startswith("@"):
                        rule = self.rule(service, column, text)
                        cells.append({"v": rule["text"] if rule and rule["text"] != NONE
                                      else self.missing, "s": ""})
                    else:
                        shown, style, _ = self.dressed(service, column, text)
                        cells.append({"v": shown if not self.none(service, text)
                                      else self.missing, "s": style})
                lines.append(cells)
            if lines:
                out = {"k": "fold", "l": f"{row['label']} ({len(lines)})",
                       "h": [heading for heading, _, _ in columns], "r": lines}
        elif kind == "every":
            record = self.at(entry, field)
            leaves = []
            if isinstance(record, dict):
                first = [g for g in row["with"].split("|") if g in record] \
                    if row["with"] != NONE else []
                for group in first + sorted(g for g in record if g not in first):
                    self.leaves(service, group, record[group], leaves)
            if leaves:
                out = {"k": "fold", "l": f"{row['label']} ({len(leaves)})",
                       "h": [], "r": [[{"v": name, "s": ""}, {"v": text, "s": ""}]
                                      for name, text in leaves]}
        elif kind == "paragraph":
            text = self.read(service, entry, field)
            if text:
                out = {"k": "para", "l": row["label"], "v": text}
        if out is None and row["empty"] == "shown":
            out = self.line(row, self.missing)
        return out

    def leaves(self, service, name, value, into):
        """Every value under a field that is one, by its name."""
        if isinstance(value, dict):
            for key in sorted(value):
                self.leaves(service, f"{name}.{key}", value[key], into)
        elif isinstance(value, list):
            for place, item in enumerate(value, 1):
                self.leaves(service, f"{name}.{place}", item, into)
        else:
            text = text_of(value)
            if not self.none(service, text):
                into.append((name, text))

    def block(self, service, entry, answered):
        """The block of one service for one row. `answered` is the word of
        the state that carries an answer."""
        rows = self.blocks.get(service)
        if rows is None:
            raise BlockError(f"the block table has no rows for the service {service}")
        out = {"heading": rows[0]["label"], "state": entry["state"],
               "note": entry["note"], "rows": []}
        if entry["state"] != answered:
            return out
        for row in rows[1:]:
            if row["kind"] == "fetched":
                text = row["label"].replace("{fetched_at}", str(entry.get("fetched_at", "")))
                extra = self.bracket(service, entry, row["with"])
                out["rows"].append({"k": "foot", "v": f"{text} {extra}".strip()})
                continue
            drawn = self.draw(service, row, entry)
            if drawn is not None:
                out["rows"].append(drawn)
        return out
