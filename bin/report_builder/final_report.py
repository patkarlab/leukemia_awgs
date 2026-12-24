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
    of it is listed as missing.
"""

from __future__ import annotations

import json
from pathlib import Path

import column_store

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
    built = [t for t in manifest["tables"] if t.get("status") == "built"]
    for spec in built:
        entries = once(selection["tables"].get(spec["id"]) or [])
        if not entries:
            continue
        names = list(dict.fromkeys(spec["key"] + spec["final_columns"]))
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
        rows.sort(key=lambda r: r[0])
        labels = spec.get("labels") or {}
        sections.append({
            "table": spec["id"], "tab": spec["tab"], "title": spec["title"],
            "columns": [{"name": n, "label": labels.get(n, n)}
                        for n in spec["final_columns"]],
            "rows": [{"key": key, "cells": cells} for _row, key, cells in rows]})
    known = {spec["id"] for spec in built}
    for table in sorted(selection["tables"]):
        if table not in known:
            for entry in once(selection["tables"][table] or []):
                missing.append({"table": table, "key": entry["key"]})
    return {"sections": sections, "missing": missing, "changed": changed}


def included(selection: dict) -> int:
    return sum(len(once(entries or [])) for entries in selection["tables"].values())
