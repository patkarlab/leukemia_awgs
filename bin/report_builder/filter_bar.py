#!/usr/bin/env python3
"""
filter_bar.py

The filters above the tables of the tabs Genes and Variants (assets/report_filter_bar.tsv):
read, held against the tables of the report, and handed to the page. The page applies them
(assets/js/report_bar.js); no table is made smaller here, and no finding changes.
"""

from __future__ import annotations

import re

import report_config

FILE = "report_filter_bar.tsv"
COLUMNS = ["control", "order", "line", "kind", "label", "values", "start", "reads", "about"]
KINDS = ("panels", "uses", "least", "least box", "most", "hide", "only", "choice", "text")
NONE, ANY, GENES, OFF = "none", "any", "genes", "off"
NAME = re.compile(r"[a-z][a-z0-9_]*$")


class BarError(Exception):
    pass


def number(text, where):
    try:
        return float(text)
    except ValueError:
        raise BarError(f"{where}: {text!r} is no number") from None


def options(row, where):
    """[{label, ...}] of the values of a row, by its kind."""
    kind, text = row["kind"], row["values"]
    if kind == "panels":
        words = [w.strip() for w in text.split("|")]
        if len(words) != 2:
            raise BarError(f"{where}: values are the words for any of them and for all of them")
        return [{"label": words[0], "all": False}, {"label": words[1], "all": True}]
    if kind == "uses":
        out = []
        for item in text.split(" ; "):
            label, sign, uses = item.partition("=")
            if not sign:
                raise BarError(f"{where}: values are LABEL=USE|USE ; ..., not {item!r}")
            out.append({"label": label.strip(), "uses": [u.strip() for u in uses.split("|")]})
        return out
    if kind in ("least", "least box", "most"):
        out = []
        for item in (i.strip() for i in text.split("|")):
            label, sign, value = item.partition("=")
            out.append({"label": label, "value": None if item == ANY else number(value if sign else label, where)})
        return out
    if kind in ("hide", "only"):
        return [{"label": row["label"], "value": text}]
    if kind == "choice":
        out = []
        for item in text.split(" ; "):
            label, sign, condition = item.partition("=")
            if not sign:
                raise BarError(f"{where}: values are LABEL=CONDITION ; ..., not {item!r}")
            condition = condition.strip()
            out.append({"label": label.strip(), "filters": {} if condition == NONE else report_config.parse_filter(condition.replace(" & ", " ; "), where)})
        return out
    return []


def read(cfg):
    """The controls in their order, or None where the folder of assets has no such table."""
    path = cfg.assets / FILE
    if not path.is_file():
        return None
    cfg.files["filter_bar"] = path
    out = []
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{FILE}, {row['control']}"
        if not NAME.match(row["control"]) or any(c["name"] == row["control"] for c in out):
            raise BarError(f"{where}: a short name, listed once")
        if row["kind"] not in KINDS:
            raise BarError(f"{where}: the kind is one of {', '.join(KINDS)}")
        made = {"name": row["control"], "order": report_config.whole(row["order"], where), "line": row["line"],
                "kind": row["kind"].split()[0], "box": row["kind"].endswith(" box"),
                "label": "" if row["label"].strip() == NONE else row["label"], "options": options(row, where), "about": row["about"], "reads": {}}
        if row["reads"].strip() != GENES:
            for item in row["reads"].split("|"):
                table, sign, column = item.strip().partition(":")
                if table not in cfg.columns or bool(sign) == (made["kind"] == "choice"):
                    raise BarError(f"{where}: reads is TABLE:COLUMN, joined by | (a table alone for a choice), not {item.strip()!r}")
                made["reads"][table] = [c.strip() for c in column.split("+")] if sign else sorted({c for o in made["options"] for c in o["filters"]})
        elif made["kind"] not in ("panels", "uses", "text"):
            raise BarError(f"{where}: {GENES} is what the kinds panels, uses and text read")
        start = row["start"].strip()
        if made["kind"] in ("least", "most"):
            made["start"] = None if start == ANY else number(start, where)
            if made["start"] not in [o["value"] for o in made["options"]]:
                raise BarError(f"{where}: the start is one of the values")
        elif made["kind"] == "choice":
            if start not in [o["label"] for o in made["options"]]:
                raise BarError(f"{where}: the start is the label of one of the values")
            made["start"] = [o["label"] for o in made["options"]].index(start)
        elif made["kind"] in ("hide", "only"):
            if start not in (OFF, "on"):
                raise BarError(f"{where}: the start is on or off")
            made["start"] = start == "on"
        out.append(made)
    return sorted(out, key=lambda c: c["order"])


def check(bar, groups, entries):
    """The uses are those of the panel, and the columns those of the tables."""
    uses = [u["name"] for u in groups["uses"]] if groups else []
    for control in bar:
        where = f"{FILE}, {control['name']}"
        stray = sorted({u for o in control["options"] for u in o.get("uses", [])} - set(uses)) if groups else []
        if stray:
            raise BarError(f"{where}: no use of the genes named {', '.join(stray)}")
        for table, columns in control["reads"].items():
            entry = entries.get(table) or {}
            absent = [c for c in columns if c not in entry.get("columns", [])]
            if entry.get("status") == "built" and entry.get("rows") and absent:
                raise BarError(f"{where}: no column {', '.join(absent)} in the table {table}")
