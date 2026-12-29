#!/usr/bin/env python3
"""
charts.py

The charts of a tab, from assets/report_charts.tsv: which table each is drawn
from, which of its columns play which part, and which values it marks. The page
draws them (ChartFrame of report_page.js) as vector graphics from the columns
of the table it holds, so a chart shows what the published table says and
nothing else. No chart carries the name of the sample.

One row of the asset table is one part of a chart:

  chart, tab, order, title, about    the chart, the same on each of its rows
  shape   regions    one dot per row, in the order of the table
          share      one curve
          classes    one or two panels of columns, one column per class
  part    data       the table the chart is drawn from; every chart has one
          a column of that table (which parts a shape has: PARTS below)
          a value it marks (VALUES): written as in report_tab_blocks.tsv, with
          the words that name it in the column label
          lost       TABLE by COLUMN where COLUMN below COLUMN: a row whose name
                     is in that table with the first number below the second is
                     drawn with another mark. The columns of a table that follow
                     the row the reader chose are read as they read for it
          named      how many of the lowest are named, beside those below the
                     dashed value
  value   of the part
  label   the words the chart writes for it, or none
"""

from __future__ import annotations

import re

import overview
import report_config

FILE = "report_charts.tsv"
COLUMNS = ["chart", "tab", "order", "title", "about", "shape", "part", "value", "label"]
PARTS = {
    "regions": {"needs": ("name", "chromosome", "start", "end", "height"), "may": ("median", "share")},
    "share": {"needs": ("depth", "height"), "may": ()},
    "classes": {"needs": ("from", "below", "count"), "may": ("weight", "second_count", "second_weight", "on_axis")},
}
VALUES = {"regions": ("solid", "dashed"), "share": ("solid", "dashed"), "classes": ("solid", "second_line", "limit")}
AXES = ("log", "linear")
LOST = re.compile(r"^([a-z][a-z0-9_]*) by ([A-Za-z_]\w*) where ([A-Za-z_]\w*) below ([A-Za-z_]\w*)$")
NOT_RUN = "not run"


class ChartError(Exception):
    pass


def read(cfg) -> list:
    """The charts of the asset table of a configuration, in their order; none
    where the folder has no such table."""
    path = cfg.assets / FILE
    if not path.is_file():
        return []
    cfg.files["charts"] = path
    tables, tabs = {t["id"]: t for t in cfg.tables}, [t["id"] for t in cfg.tabs]
    made = {}
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{FILE}, {row['chart']}.{row['part']}"
        same = {name: row[name] for name in ("tab", "title", "about", "shape")}
        same["order"] = report_config.whole(row["order"], f"{where}, order")
        chart = made.setdefault(row["chart"], dict(same, id=row["chart"], data=None, columns={}, values={}, labels={},
                                                  lost=None, named=0, axis="linear"))
        if any(chart[name] != value for name, value in same.items()):
            raise ChartError(f"{where}: the rows of one chart differ in tab, order, title, about or shape")
        if row["shape"] not in PARTS or row["tab"] not in tabs:
            raise ChartError(f"{where}: a tab, and a shape of {', '.join(PARTS)}")
        part, value = row["part"], row["value"].strip()
        parts = PARTS[row["shape"]]
        if part in chart["columns"] or part in chart["values"] or (part == "data" and chart["data"]):
            raise ChartError(f"{where}: listed twice")
        if row["label"] != "none":
            chart["labels"][part] = row["label"]
        if part == "data":
            if value not in tables or tables[value]["tab"] != row["tab"]:
                raise ChartError(f"{where}: a table of the same tab, not {value!r}")
            chart["data"] = value
        elif part in parts["needs"] or part in parts["may"]:
            chart["columns"][part] = value
        elif part in VALUES[row["shape"]]:
            if row["label"] == "none":
                raise ChartError(f"{where}: a value that is marked has a label")
            chart["values"][part] = overview.parse_value(value, tables, where)
        elif part == "lost" and row["shape"] == "regions":
            found = LOST.match(value)
            if not found or found.group(1) not in tables or row["label"] == "none":
                raise ChartError(f"{where}: TABLE by COLUMN where COLUMN below COLUMN, with a label")
            chart["lost"] = dict(zip(("table", "key", "less", "than"), found.groups()))
        elif part == "named" and row["shape"] == "regions":
            chart["named"] = report_config.whole(value, where)
        elif part == "axis" and row["shape"] == "classes" and value in AXES:
            chart["axis"] = value
        else:
            raise ChartError(f"{where}: no such part of the shape {row['shape']}")
    for chart in made.values():
        absent = [p for p in PARTS[chart["shape"]]["needs"] if p not in chart["columns"]]
        if absent or not chart["data"]:
            raise ChartError(f"{FILE}, {chart['id']}: no row {', '.join(absent or ['data'])}")
        if chart["id"] in tables:
            raise ChartError(f"{FILE}, {chart['id']}: a table has that name")
    return sorted(made.values(), key=lambda c: (tabs.index(c["tab"]), c["order"]))


def build(wanted, held, entries, stated, about) -> list:
    """The charts for the manifest: the columns to draw and the values to mark."""
    out = []
    for chart in wanted:
        entry = {name: chart[name] for name in ("id", "tab", "order", "title", "about", "shape", "data", "columns", "labels",
                                                "named", "axis")}
        table = held.get(chart["data"])
        entry["status"] = "built" if table else NOT_RUN
        entry["lost"] = None
        entry["values"] = {}
        if table:
            absent = [c for c in chart["columns"].values() if c not in table["names"]]
            if absent:
                raise ChartError(f"{FILE}, {chart['id']}: table {chart['data']} has no column {', '.join(absent)}")
            for part, value in chart["values"].items():
                entry["values"][part] = overview.value_of(value, held, entries, stated, about,
                                                          f"{FILE}, {chart['id']}.{part}")["text"]
            other = held.get((chart["lost"] or {}).get("table"))
            if other:
                absent = [chart["lost"][c] for c in ("key", "less", "than") if chart["lost"][c] not in other["names"]]
                if absent:
                    raise ChartError(f"{FILE}, {chart['id']}: table {chart['lost']['table']} has no column {', '.join(absent)}")
                entry["lost"] = chart["lost"]
        out.append(entry)
    return out
