#!/usr/bin/env python3
"""
final_report.py

The final report of a case, worked out without a browser: the rows a reader
included, read from a saved selection and from the data files of the built
report.

It gives the same answer as finalReport() of report_engine.js, which the
page uses; tests/test_report_builder.py runs both on the same report and
selection and holds them to each other.

  - the included rows of each table, in the order of the source file, with
    the columns marked for the final report;
  - a row the selection names that the table no longer holds is listed as
    missing; it is not dropped in silence;
  - a cell that differs from the cell saved with the selection is listed
    with both values; the report shows the cell as it is now;
  - a table the selection names that the report does not hold: every row
    of it is listed as missing;
  - a table shown as events says which values of its row of controls were
    in force when the selection was saved (choices.views of the selection);
    the entry is None where the selection holds no view of the table.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from pathlib import Path

import column_store
import table_view

FORMAT = "case report selection, version 1"
MANIFEST_CALL = "REPORT_DATA.manifest("


class FinalError(Exception):
    pass


def read_manifest(report: Path) -> dict:
    """What a built report holds, from its data/manifest.js."""
    path = Path(report) / "data" / "manifest.js"
    if not path.is_file():
        raise FinalError(f"not a built report: no {path}")
    text = path.read_text().strip()
    if not text.startswith(MANIFEST_CALL) or not text.endswith(");"):
        raise FinalError(f"{path}: not the manifest of a report")
    return json.loads(text[len(MANIFEST_CALL):-2])


def read_selection(path, case=None) -> dict:
    """A saved selection. A file that is not one, or is of another case, is
    refused with the reason."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        raise FinalError(f"{path}: cannot be read as a selection ({exc})") from exc
    if (not isinstance(data, dict) or data.get("format") != FORMAT
            or not isinstance(data.get("tables"), dict)):
        raise FinalError(f"{path}: this file is not a selection of a case report")
    if case is not None and data.get("case") != case:
        raise FinalError(f"{path}: this selection is of case {data.get('case')}, "
                         f"the report is of case {case}")
    return data


def once(entries):
    """The entries of one table of a selection, each key once: a key that
    is in the file twice counts once, at its first place and with its last
    cells, as the page reads it."""
    by_key = {}
    for entry in entries:
        by_key[entry["key"]] = entry
    return list(by_key.values())


def final_model(manifest: dict, report: Path, selection: dict) -> dict:
    """{sections, missing, changed}: what the final report shows and what
    it has to say about rows that are gone or have changed."""
    sections, missing, changed = [], [], []
    views = (selection.get("choices") or {}).get("views") or {}
    built = [t for t in manifest["tables"] if t.get("status") == "built"]
    for spec in built:
        entries = once(selection["tables"].get(spec["id"]) or [])
        if not entries:
            continue
        # The rows stand in the order of the table in the page: the sort of
        # the view saved with the selection, the starting sort of the table
        # where no view is saved. A view saved without a sort is a table
        # the reader took the sort from: its rows stand as in the table.
        view = views.get(spec["id"])
        sort = view["sort"] if view and view.get("sort") is not None \
            else spec.get("default_sort") or []
        sort = [s for s in sort if s["column"] in spec["files"]]
        names = list(dict.fromkeys(spec["key"] + spec["final_columns"]
                                   + [s["column"] for s in sort]))
        cells_of = column_store.read_columns(Path(report) / "data", spec["id"],
                                             spec["files"], spec["rows"], names)
        row_of = {}
        for row in range(spec["rows"]):
            row_of["|".join(cells_of[k][row] for k in spec["key"])] = row
        rows = []
        for entry in entries:
            key = entry["key"]
            row = row_of.get(key)
            if row is None:
                missing.append({"table": spec["id"], "key": key})
                continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                if name in saved and str(saved[name]) != cell:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": str(saved[name]), "is": cell})
            rows.append((row, key, cells))
        at = {row: n for n, row in enumerate(table_view.sort_rows(
            [r[0] for r in rows], cells_of, sort, manifest.get("words") or ()))}
        rows.sort(key=lambda r: at[r[0]])
        labels = spec.get("labels") or {}
        section = {
            "table": spec["id"], "tab": spec["tab"], "title": spec["title"],
            "columns": [{"name": n, "label": labels.get(n, n)}
                        for n in spec["final_columns"]],
            "rows": [{"key": key, "cells": cells} for _row, key, cells in rows]}
        form = spec.get("form") or {}
        if form.get("shape") == "events":
            section["view"] = (table_view.describe_view(
                form, view.get("filters") or {}, labels)
                + table_view.describe_sort(form, sort, labels)) if view else None
        sections.append(section)
    known = {spec["id"] for spec in built}
    for table in sorted(selection["tables"]):
        if table not in known:
            for entry in once(selection["tables"][table] or []):
                missing.append({"table": table, "key": entry["key"]})
    return {"sections": sections, "missing": missing, "changed": changed}


def thousands(text) -> str:
    """A whole number with its thousands marked; any other cell as it is
    (thousands of report_page.js)."""
    t = str(text).strip()
    if not re.fullmatch(r"[0-9]+", t):
        return str(text)
    return re.sub(r"\B(?=([0-9]{3})+(?![0-9]))", ",", t)


def printed_form(spec: dict, section: dict, words, prefix="") -> dict:
    """The rows of a section of a table shown as events, as its form draws
    them: {headings, rows: [{key, cells: [{cell, end, parts}]}]}. A part
    is one piece of a cell, {kind, text} with a look for a badge and an
    address for a link; the kinds are strong, text, muted, small, code,
    badge, flag and link. `prefix` leads from the page that is written to
    the folder of the report, so that the links to the IGV pages hold.
    It draws what formCell() of report_page.js draws for the final report."""
    form = spec["form"]
    styles, units = form.get("styles") or {}, form.get("units") or {}
    links = spec.get("links") or {}
    words = set(words)
    at = {c["name"]: i for i, c in enumerate(section["columns"])}
    cells = [c for c in form["cells"]["row"] if c["kind"] not in ("open", "include")]

    def style_of(column, value):
        return (styles.get(column) or {}).get(value)

    def shown_as(column, value):
        style = style_of(column, value)
        return style["shown_as"] if style else value

    def with_unit(column, text):
        return thousands(text) + (f" {units[column]}" if units.get(column) else "")

    def badge(column, value):
        style = style_of(column, value)
        return {"kind": "badge", "text": style["shown_as"] if style else value,
                "look": style["style"] if style else "plain"}

    def small_line(columns, get):
        parts = [with_unit(c, shown_as(c, get(c))) for c in columns
                 if get(c) not in words]
        return [{"kind": "small", "text": " · ".join(parts)}] if parts else []

    def locus(chromosome, start, end=None):
        text = f"{chromosome}:{thousands(start)}"
        return text if end is None or end in words or end == start \
            else f"{text}-{thousands(end)}"

    def draw(cell, get):
        c, kind, parts, end = cell["columns"], cell["kind"], [], False
        if kind == "side":
            parts = [{"kind": "strong", "text": get(c[0])}]
            if get(c[1]) not in words:
                parts.append({"kind": "muted", "text": get(c[1])})
            parts.append({"kind": "small", "text": locus(get(c[2]), get(c[3]), get(c[4]))})
        elif kind == "pages":
            for name in c:
                link = links.get(name)
                if not link:
                    continue
                page, chromosome = get(name), get(link["chromosome"])
                position = get(link["positions"][0])
                numbered = re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?", position.strip(), re.I)
                label = link.get("text") or name
                if page and page != link.get("none") and page not in words:
                    where = (f"#at={urllib.parse.quote(chromosome, safe='')}:"
                             f"{urllib.parse.quote(position, safe='')}") if numbered else ""
                    parts.append({"kind": "link", "text": label,
                                  "href": f"{prefix}{link['folder']}/"
                                          f"{urllib.parse.quote(page, safe='')}{where}"})
                else:
                    parts.append({"kind": "muted",
                                  "text": f"{label}: {link.get('none') or 'no page built'}"})
                parts.append({"kind": "small", "text": chromosome
                              + (f":{thousands(position)}" if numbered else "")})
        elif kind == "stack":
            text = get(c[0])
            parts = [{"kind": "muted" if text in words else "text",
                      "text": with_unit(c[0], shown_as(c[0], text))}] + small_line(c[1:], get)
        elif kind == "named":
            text = get(c[0])
            if text in words:
                parts = [{"kind": "muted", "text": text}]
            else:
                parts = [{"kind": "strong", "text": text}]
                if len(c) > 1 and get(c[1]) not in words:
                    parts.append(badge(c[1], get(c[1])))
                parts += small_line(c[2:], get)
        elif kind == "number":
            text, end = get(c[0]), True
            parts = [{"kind": "muted" if text in words else "text",
                      "text": with_unit(c[0], text)}]
        elif kind == "count":
            parts = [{"kind": "text", "text": thousands(get(c[0]))}]
            if get(c[1]) not in words:
                parts.append({"kind": "muted",
                              "text": re.sub(r",(?=\S)", ", ", get(c[1]))})
        elif kind == "code":
            text = get(c[0])
            parts = [{"kind": "muted" if text in words else "code", "text": text}]
        elif kind == "badge":
            parts = [badge(c[0], get(c[0]))] + small_line(c[1:], get)
        elif kind == "flag":
            if get(c[0]) == "yes":
                parts = [{"kind": "flag", "text": form["labels"]["flag"]}]
                if len(c) > 1:
                    parts.append({"kind": "small", "text": get(c[1])})
        else:
            text = get(c[0]) if c else ""
            parts = [{"kind": "muted" if text in words else "text",
                      "text": with_unit(c[0] if c else "", shown_as(c[0] if c else "", text))}]
        return {"cell": cell["cell"], "end": end, "parts": parts}

    rows = []
    for row in section["rows"]:
        def get(name, row=row):
            return row["cells"][at[name]]
        rows.append({"key": row["key"], "cells": [draw(cell, get) for cell in cells]})
    return {"headings": [c["heading"] for c in cells], "rows": rows}


def included(selection: dict) -> int:
    return sum(len(once(entries or [])) for entries in selection["tables"].values())
