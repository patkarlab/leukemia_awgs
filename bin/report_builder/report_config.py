#!/usr/bin/env python3
"""
report_config.py

Reads the asset tables that say what the report of a case shows:

  assets/report_tabs.tsv      the tabs, in the order of the tab bar
  assets/report_tables.tsv    the tables: source, row key, starting view
  assets/report_columns.tsv   labels, starting columns, final report, links
  assets/report_words.tsv     the cells that are not a value
  assets/report_inputs.tsv    the kinds of file a run publishes

and, for the tables that are not a plain open grid (all six, or none):

  assets/report_forms.tsv          the rules of a table made from another,
                                   the shape it is shown in, its figures
  assets/report_event_columns.tsv  the columns of a table made from another
  assets/report_form_cells.tsv     the cells of the form of events
  assets/report_form_controls.tsv  its row of filter controls
  assets/report_form_texts.tsv     its wording
  assets/report_value_styles.tsv   how a value is shown, and its rank

The starting view of a table is written in words in report_tables.tsv and
turned here into the form the page works with (report_engine.js):

  default_filter   column = a | b      the cell is one of the values
                   column != a | b     the cell is none of the values
                   column >= 3         a number at least 3; a cell that is
                   column <= 3         not a number is kept
                   column ~ text       the cell contains the text
                   conditions joined by ;   none: every row
  default_sort     column:asc, column:desc  none: the order of the file

A row that does not read as one of these stops the builder: a starting view
that was read wrongly shows the wrong rows without saying so.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

NONE = "none"
TAB_COLUMNS = ["tab", "order", "title", "first", "empty"]
TABLE_COLUMNS = ["table", "tab", "order", "title", "kinds", "key_columns",
                 "default_filter", "default_sort", "igv_pages", "about"]
COLUMN_COLUMNS = ["table", "column", "order", "label", "shown",
                  "final_report", "link", "meaning"]
WORD_COLUMNS = ["word", "meaning"]
INPUT_COLUMNS = ["kind", "scope", "path", "step", "required", "use", "tabs"]
FORM_FILES = ("forms", "event_columns", "form_cells", "form_controls",
              "form_texts", "value_styles")
FORM_COLUMNS = ["table", "rule", "value", "about"]
EVENT_COLUMN_COLUMNS = ["table", "column", "how", "about"]
CELL_COLUMNS = ["table", "part", "cell", "order", "heading", "kind", "columns",
                "sort", "about"]
CONTROL_COLUMNS = ["table", "control", "order", "kind", "label", "column",
                   "value", "start", "about"]
FORM_TEXT_COLUMNS = ["table", "part", "order", "name", "wording"]
STYLE_COLUMNS = ["table", "column", "value", "shown_as", "style", "rank"]
SHAPES = ("events", "grid")
CELL_PARTS = ("row", "record")
CELL_KINDS = ("open", "pages", "side", "breakend", "stack", "named", "number",
              "count", "code", "badge", "flag", "text", "include")
CONTROL_KINDS = ("show", "steps", "box")
STYLES = ("strong", "warm", "good", "plain", "text")
TEXT_PARTS = ("header", "card", "read", "title", "label", "unit", "folded")
ANY = "any"
# The words the page of a table of events asks for, by name.
EVENT_TITLES = ("read", "columns", "detail", "records", "other")
EVENT_LABELS = ("show", "include_shown", "clear", "reset", "count", "in_force",
                "any", "more", "none_shown", "group", "partners", "partners_of",
                "flag", "many", "sorted", "whole_number", "custom")
NAME = re.compile(r"[a-z][a-z0-9_]*$")
CONDITION = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(!=|>=|<=|=|~)\s*(.*?)\s*$")


class ConfigError(Exception):
    pass


def read_asset(path, columns):
    """The rows of an asset table as dictionaries. '#' lines are notes. A
    missing column or an empty cell stops the builder."""
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"asset table not found: {path}")
    with open(path, newline="") as fh:
        lines = [ln for ln in fh if not ln.startswith("#")]
    reader = csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE)
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    if missing:
        raise ConfigError(f"{path.name}: no column {', '.join(missing)}")
    rows = list(reader)
    for number, row in enumerate(rows, 1):
        for c in columns:
            if (row.get(c) or "").strip() == "":
                raise ConfigError(f"{path.name}, row {number}: empty cell in "
                                  f"column {c}")
    return rows


def yes_no(text, where):
    if text not in ("yes", "no"):
        raise ConfigError(f"{where}: yes or no, not {text!r}")
    return text == "yes"


def whole(text, where):
    try:
        return int(text)
    except ValueError:
        raise ConfigError(f"{where}: a whole number, not {text!r}") from None


def parse_filter(text, where="default_filter"):
    """{column: filter} of a default_filter cell."""
    filters = {}
    if text.strip() == NONE:
        return filters
    for part in text.split(";"):
        found = CONDITION.match(part)
        if not found or found.group(3) == "":
            raise ConfigError(f"{where}: not a condition: {part.strip()!r}")
        column, sign, rest = found.groups()
        if sign in ("=", "!="):
            if column in filters:
                raise ConfigError(f"{where}: two conditions on {column}")
            filters[column] = {
                "kind": "in" if sign == "=" else "not_in",
                "values": [v.strip() for v in rest.split("|")]}
        elif sign == "~":
            if column in filters:
                raise ConfigError(f"{where}: two conditions on {column}")
            filters[column] = {"kind": "contains", "text": rest}
        else:
            try:
                number = float(rest)
            except ValueError:
                raise ConfigError(f"{where}: {column} {sign} takes a number, "
                                  f"not {rest!r}") from None
            number = int(number) if number == int(number) else number
            now = filters.setdefault(column, {"kind": "range", "min": None,
                                              "max": None, "words": "keep"})
            side = "min" if sign == ">=" else "max"
            if now["kind"] != "range" or now[side] is not None:
                raise ConfigError(f"{where}: two conditions on {column}")
            now[side] = number
    return filters


def parse_sort(text, where="default_sort"):
    """[{column, dir}] of a default_sort cell."""
    if text.strip() == NONE:
        return []
    out = []
    for part in text.split(","):
        column, _, way = part.strip().partition(":")
        way = way or "asc"
        if not re.match(r"[A-Za-z_][A-Za-z0-9_]*$", column) or way not in ("asc", "desc"):
            raise ConfigError(f"{where}: not column:asc or column:desc: "
                              f"{part.strip()!r}")
        if any(s["column"] == column for s in out):
            raise ConfigError(f"{where}: {column} named twice")
        out.append({"column": column, "dir": way})
    return out


def parse_link(text, where="link"):
    """None, or {folder, chromosome, positions, text} of a link cell."""
    if text.strip() == NONE:
        return None
    parts = {}
    for part in text.split(";"):
        name, colon, value = part.strip().partition(":")
        if not colon or name in parts or not value.strip():
            raise ConfigError(f"{where}: not name:value: {part.strip()!r}")
        parts[name] = value.strip()
    if sorted(parts) != ["locus", "pages", "text"]:
        raise ConfigError(f"{where}: a link is pages:...; locus:...; text:...")
    chromosome, comma, positions = parts["locus"].partition(",")
    if not comma or not positions.strip():
        raise ConfigError(f"{where}: locus is chromosome column, position "
                          f"column(s)")
    folder = parts["pages"].strip("/")
    if folder.startswith(".") or "//" in folder or ":" in folder:
        raise ConfigError(f"{where}: pages is a folder under the report")
    return {"folder": folder, "chromosome": chromosome.strip(),
            "positions": [p.strip() for p in positions.split("/")],
            "text": parts["text"]}


def parse_cell_sort(text, where="sort"):
    """None, or {column, dir} of the sort cell of a form cell: the column a
    click on the heading sorts on and the direction of the first click."""
    if text.strip() == NONE:
        return None
    found = parse_sort(text, where)
    if len(found) != 1:
        raise ConfigError(f"{where}: one column:asc or column:desc, not {text!r}")
    return found[0]


def minimum(number):
    """The filter of a lowest value: the one a reader would set on the
    column, rows without a number kept."""
    return {"kind": "range", "min": number, "max": None, "words": "keep"}


def control_filters(controls):
    """{column: filter}: the filters the controls of a form set when the
    page starts."""
    filters = {}
    for control in controls:
        if control["kind"] == "show":
            start = [b for b in control["buttons"] if b["start"]][0]
            for column, filt in start["filters"].items():
                filters[column] = dict(filt)
        elif control["start"] != ANY:
            filters[control["column"]] = minimum(control["start"])
    return filters


def parse_pages(text, where="igv_pages"):
    """None, or (folder under the report, kind of file) of an igv_pages
    cell."""
    if text.strip() == NONE:
        return None
    folder, equals, kind = text.strip().partition("=")
    folder = folder.strip().strip("/")
    if (not equals or not NAME.match(kind.strip()) or not folder
            or folder.startswith(".") or ":" in folder):
        raise ConfigError(f"{where}: folder=kind, not {text!r}")
    return folder, kind.strip()


class ReportConfig:
    def __init__(self, assets):
        assets = Path(assets)
        self.assets = assets
        self.files = {name: assets / f"report_{name}.tsv"
                      for name in ("tabs", "tables", "columns", "words", "inputs")}
        self.inputs = {r["kind"]: r for r in
                       read_asset(self.files["inputs"], INPUT_COLUMNS)}
        self.words = [r["word"] for r in
                      read_asset(self.files["words"], WORD_COLUMNS)]

        self.tabs = []
        for r in read_asset(self.files["tabs"], TAB_COLUMNS):
            if not NAME.match(r["tab"]):
                raise ConfigError(f"report_tabs.tsv: not a tab name: {r['tab']!r}")
            self.tabs.append({"id": r["tab"], "label": r["title"],
                              "order": whole(r["order"], f"tab {r['tab']}, order"),
                              "first": yes_no(r["first"], f"tab {r['tab']}, first"),
                              "empty": r["empty"]})
        self.tabs.sort(key=lambda t: t["order"])
        names = [t["id"] for t in self.tabs]
        if len(set(names)) != len(names):
            raise ConfigError("report_tabs.tsv: a tab is named twice")
        if sum(t["first"] for t in self.tabs) != 1:
            raise ConfigError("report_tabs.tsv: exactly one tab is first")

        self.tables = []
        for r in read_asset(self.files["tables"], TABLE_COLUMNS):
            where = f"report_tables.tsv, table {r['table']}"
            if not NAME.match(r["table"]):
                raise ConfigError(f"{where}: not a table name")
            if r["tab"] not in names:
                raise ConfigError(f"{where}: no tab {r['tab']}")
            kinds = [k.strip() for k in r["kinds"].split("|")]
            for kind in kinds:
                if kind not in self.inputs:
                    raise ConfigError(f"{where}: no kind {kind} in "
                                      f"report_inputs.tsv")
            pages = parse_pages(r["igv_pages"], f"{where}, igv_pages")
            if pages and pages[1] not in self.inputs:
                raise ConfigError(f"{where}: no kind {pages[1]} in "
                                  f"report_inputs.tsv")
            self.tables.append({
                "id": r["table"], "tab": r["tab"], "title": r["title"],
                "order": whole(r["order"], f"{where}, order"),
                "kinds": kinds, "about": r["about"], "pages": pages,
                "key": [k.strip() for k in r["key_columns"].split("|")],
                "default_filters": parse_filter(r["default_filter"],
                                                f"{where}, default_filter"),
                "default_sort": parse_sort(r["default_sort"],
                                           f"{where}, default_sort")})
        self.tables.sort(key=lambda t: (names.index(t["tab"]), t["order"]))
        ids = [t["id"] for t in self.tables]
        if len(set(ids)) != len(ids):
            raise ConfigError("report_tables.tsv: a table is named twice")

        self.columns = {t: [] for t in ids}
        for r in read_asset(self.files["columns"], COLUMN_COLUMNS):
            where = f"report_columns.tsv, {r['table']}.{r['column']}"
            if r["table"] not in self.columns:
                raise ConfigError(f"{where}: no table {r['table']}")
            if any(c["column"] == r["column"] for c in self.columns[r["table"]]):
                raise ConfigError(f"{where}: listed twice")
            self.columns[r["table"]].append({
                "column": r["column"], "label": r["label"],
                "order": whole(r["order"], f"{where}, order"),
                "shown": yes_no(r["shown"], f"{where}, shown"),
                "final": yes_no(r["final_report"], f"{where}, final_report"),
                "link": parse_link(r["link"], f"{where}, link"),
                "meaning": r["meaning"]})
        for listed in self.columns.values():
            listed.sort(key=lambda c: c["order"])
        self.forms = {}
        self.styles = {}
        self.read_forms(ids)

    def read_forms(self, ids):
        """self.forms: {table: form} for the tables that have a row in
        report_forms.tsv. The six asset tables are read together or not at
        all: a folder that holds some of them and not the others stops the
        builder."""
        paths = {name: self.assets / f"report_{name}.tsv" for name in FORM_FILES}
        there = [name for name in FORM_FILES if paths[name].is_file()]
        if not there:
            return
        if len(there) != len(FORM_FILES):
            absent = [f"report_{n}.tsv" for n in FORM_FILES if n not in there]
            raise ConfigError(f"the asset tables of the forms are not all there: "
                              f"no {', '.join(absent)}")
        self.files.update(paths)

        def table_of(row, file):
            if row["table"] not in ids:
                raise ConfigError(f"{file}: no table {row['table']} in "
                                  f"report_tables.tsv")
            return row["table"]

        rules = {}
        for r in read_asset(paths["forms"], FORM_COLUMNS):
            of = rules.setdefault(table_of(r, "report_forms.tsv"), {})
            if r["rule"] in of:
                raise ConfigError(f"report_forms.tsv, table {r['table']}: rule "
                                  f"{r['rule']} twice")
            of[r["rule"]] = r["value"]
        specs = {}
        for r in read_asset(paths["event_columns"], EVENT_COLUMN_COLUMNS):
            specs.setdefault(table_of(r, "report_event_columns.tsv"), []).append(
                (r["column"], r["how"]))
        cells = {}
        for r in read_asset(paths["form_cells"], CELL_COLUMNS):
            where = f"report_form_cells.tsv, {r['table']}.{r['part']}.{r['cell']}"
            if r["part"] not in CELL_PARTS or r["kind"] not in CELL_KINDS:
                raise ConfigError(f"{where}: part {r['part']!r}, kind {r['kind']!r}")
            part = cells.setdefault(table_of(r, "report_form_cells.tsv"),
                                    {p: [] for p in CELL_PARTS})[r["part"]]
            if any(c["cell"] == r["cell"] for c in part):
                raise ConfigError(f"{where}: listed twice")
            part.append({
                "cell": r["cell"], "order": whole(r["order"], f"{where}, order"),
                "heading": r["heading"], "kind": r["kind"],
                "columns": [] if r["columns"].strip() == NONE
                else [c.strip() for c in r["columns"].split("|")],
                "sort": parse_cell_sort(r["sort"], f"{where}, sort"),
                "about": r["about"]})
        for parts in cells.values():
            for part in parts.values():
                part.sort(key=lambda c: c["order"])
        controls = {}
        for r in read_asset(paths["form_controls"], CONTROL_COLUMNS):
            where = f"report_form_controls.tsv, {r['table']}.{r['control']}"
            if r["kind"] not in CONTROL_KINDS:
                raise ConfigError(f"{where}: no kind {r['kind']!r}")
            of = controls.setdefault(table_of(r, "report_form_controls.tsv"), {})
            order = whole(r["order"], f"{where}, order")
            if r["kind"] == "show":
                control = of.setdefault(r["control"], {
                    "name": r["control"], "kind": "show", "order": order,
                    "buttons": []})
                if control["kind"] != "show":
                    raise ConfigError(f"{where}: listed twice")
                control["order"] = min(control["order"], order)
                control["buttons"].append({
                    "label": r["label"], "order": order, "about": r["about"],
                    "condition": r["value"],
                    "filters": parse_filter(r["value"], f"{where}, value"),
                    "start": yes_no(r["start"], f"{where}, start")})
                continue
            if r["control"] in of:
                raise ConfigError(f"{where}: listed twice")
            values = [v.strip() for v in r["value"].split("|")]
            if r["kind"] == "steps":
                values = [whole(v, f"{where}, value") for v in values]
                start = whole(r["start"], f"{where}, start")
                if start not in values:
                    raise ConfigError(f"{where}: its start {start} is not one "
                                      f"of its values")
            else:
                values = [v if v == ANY else whole(v, f"{where}, value")
                          for v in values]
                start = r["start"] if r["start"] == ANY \
                    else whole(r["start"], f"{where}, start")
            of[r["control"]] = {"name": r["control"], "kind": r["kind"],
                                "order": order, "label": r["label"],
                                "column": r["column"], "values": values,
                                "start": start, "about": r["about"]}
        texts = {}
        for r in read_asset(paths["form_texts"], FORM_TEXT_COLUMNS):
            where = f"report_form_texts.tsv, {r['table']}.{r['part']}.{r['name']}"
            if r["part"] not in TEXT_PARTS:
                raise ConfigError(f"{where}: no part {r['part']!r}")
            part = texts.setdefault(table_of(r, "report_form_texts.tsv"),
                                    {}).setdefault(r["part"], [])
            if any(name == r["name"] for _o, name, _w in part):
                raise ConfigError(f"{where}: listed twice")
            part.append((whole(r["order"], f"{where}, order"), r["name"],
                         r["wording"]))
        for parts in texts.values():
            for part in parts.values():
                part.sort()
        for r in read_asset(paths["value_styles"], STYLE_COLUMNS):
            where = f"report_value_styles.tsv, {r['table']}.{r['column']}.{r['value']}"
            if r["style"] not in STYLES:
                raise ConfigError(f"{where}: no style {r['style']!r}")
            of = self.styles.setdefault(table_of(r, "report_value_styles.tsv"),
                                        {}).setdefault(r["column"], {})
            if r["value"] in of:
                raise ConfigError(f"{where}: listed twice")
            of[r["value"]] = {"shown_as": r["shown_as"], "style": r["style"],
                              "rank": whole(r["rank"], f"{where}, rank")}

        by_id = {t["id"]: t for t in self.tables}
        for table in list(specs) + list(cells) + list(controls):
            if table not in rules:
                raise ConfigError(f"table {table} has columns, cells or controls "
                                  f"of a form and no row in report_forms.tsv")
        for table, of in rules.items():
            where = f"report_forms.tsv, table {table}"
            shape = of.get("shape")
            if shape not in SHAPES:
                raise ConfigError(f"{where}: shape is one of {', '.join(SHAPES)}")
            source = of.get("made_from")
            if source is not None:
                if source not in by_id or source == table or "made_from" in rules.get(source, {}):
                    raise ConfigError(f"{where}: made_from {source} is not a "
                                      f"table read from files")
                if by_id[source]["kinds"] != by_id[table]["kinds"]:
                    raise ConfigError(f"{where}: its kinds are not the kinds of "
                                      f"{source}, the table it is made from")
                if by_id[table]["pages"]:
                    raise ConfigError(f"{where}: a table made from another has "
                                      f"no pages of its own")
                if not specs.get(table):
                    raise ConfigError(f"{where}: made from {source}, and no "
                                      f"column in report_event_columns.tsv")
            elif table in specs:
                raise ConfigError(f"{where}: columns in report_event_columns.tsv "
                                  f"and no rule made_from")
            form = {
                "shape": shape, "made_from": source,
                "folded": yes_no(of.get("folded", "no"), f"{where}, folded"),
                "rules": {k: v for k, v in of.items()
                          if not k.startswith("stat:")
                          and k not in ("shape", "folded", "made_from", "rows_drawn")},
                "stats": {k[5:]: v for k, v in of.items() if k.startswith("stat:")},
                "rows_drawn": whole(of.get("rows_drawn", "200"), f"{where}, rows_drawn"),
                "specs": specs.get(table, []),
                "cells": cells.get(table, {p: [] for p in CELL_PARTS}),
                "controls": sorted(controls.get(table, {}).values(),
                                   key=lambda c: c["order"]),
                "texts": texts.get(table, {})}
            for control in form["controls"]:
                if control["kind"] == "show":
                    control["buttons"].sort(key=lambda b: b["order"])
                    if sum(b["start"] for b in control["buttons"]) != 1:
                        raise ConfigError(f"{where}: control {control['name']}: "
                                          f"exactly one button is the start")
            if shape == "events":
                self.check_events(table, form, by_id[table], where)
            elif form["cells"]["row"] or form["controls"]:
                raise ConfigError(f"{where}: cells or controls, and its shape "
                                  f"is not events")
            if form["folded"] and not form["texts"].get("folded"):
                raise ConfigError(f"{where}: folded, and no text folded in "
                                  f"report_form_texts.tsv")
            self.forms[table] = form

    def check_events(self, table, form, spec, where):
        """A table shown as events has its cells and its words, and its
        controls start on the starting view of the table."""
        if not form["cells"]["row"]:
            raise ConfigError(f"{where}: shape events, and no cell in "
                              f"report_form_cells.tsv")
        texts = form["texts"]
        for part, names in (("title", EVENT_TITLES), ("label", EVENT_LABELS)):
            have = {name for _o, name, _w in texts.get(part, [])}
            absent = [n for n in names if n not in have]
            if absent:
                raise ConfigError(f"report_form_texts.tsv, table {table}: no "
                                  f"{part} {', '.join(absent)}")
        if len(texts.get("header", [])) != 1:
            raise ConfigError(f"report_form_texts.tsv, table {table}: one header "
                              f"line")
        shown, lowest = set(), set()
        for control in form["controls"]:
            if control["kind"] == "show":
                for button in control["buttons"]:
                    shown |= set(button["filters"])
            elif control["column"] in lowest:
                raise ConfigError(f"{where}: two controls on {control['column']}")
            else:
                lowest.add(control["column"])
        if sum(c["kind"] == "show" for c in form["controls"]) > 1:
            raise ConfigError(f"{where}: more than one set of show buttons")
        if shown & lowest:
            raise ConfigError(f"{where}: {', '.join(sorted(shown & lowest))} is "
                              f"both in a show button and in a lowest value")
        start = control_filters(form["controls"])
        if start != spec["default_filters"]:
            raise ConfigError(
                f"{where}: the controls start on {start}, and default_filter of "
                f"report_tables.tsv is {spec['default_filters']}: the page would "
                f"not start on the starting view")

    def kind_pattern(self, kind, case):
        """The file name of a kind for a case, as a pattern: the last part
        of its path with {id} filled in. Each * is a group."""
        name = self.inputs[kind]["path"].rstrip("/").rsplit("/", 1)[-1]
        name = name.replace("{id}", case)
        return re.compile("^" + "(.*)".join(re.escape(p) for p in name.split("*")) + "$")
