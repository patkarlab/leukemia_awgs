#!/usr/bin/env python3
"""
report_config.py

Reads the asset tables that say what the report of a case shows:

  assets/report_tabs.tsv      the tabs, in the order of the tab bar
  assets/report_tables.tsv    the tables: source, row key, starting view
  assets/report_columns.tsv   labels, starting columns, final report, links
  assets/report_words.tsv     the cells that are not a value
  assets/report_inputs.tsv    the kinds of file a run publishes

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

    def kind_pattern(self, kind, case):
        """The file name of a kind for a case, as a pattern: the last part
        of its path with {id} filled in. Each * is a group."""
        name = self.inputs[kind]["path"].rstrip("/").rsplit("/", 1)[-1]
        name = name.replace("{id}", case)
        return re.compile("^" + "(.*)".join(re.escape(p) for p in name.split("*")) + "$")
