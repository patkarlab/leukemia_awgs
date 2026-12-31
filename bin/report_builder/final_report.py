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
  - a table says which values of its controls, which other filters and
    which sort were in force when the selection was saved (choices.views of
    the selection); the entry is None where the selection holds no view of
    the table;
  - a table on which the reader chooses a row is listed under choices with
    the key of the chosen row (choices.chosen of the selection; the row the
    report starts on where none is saved) and the lines of that row; an
    included or excluded row of a table that follows it and belongs to another
    row is listed under not_chosen with its cells and is not in the report. The
    selection keeps it: it is in the report again when its row is chosen;
  - a table some of whose columns follow the chosen row (following of its
    entry) is printed with those columns as they read for that row, from
    the files the report holds for it; its section says which row that is
    (columns_of).
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import column_store
import service_tablets
import risk_group
import signature_rows
import table_view

FORMAT = "case report selection, version 1"
MANIFEST_CALL = "REPORT_DATA.manifest("
SIGNATURES = signature_rows.TABLE        # where a selection keeps the included signatures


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


def files_at(spec: dict, chosen: dict) -> tuple:
    """({column: file}, {column: key}, the key or None): the files a table
    is read from where some of its columns follow the row chosen in another
    table. Those columns are read from the files of the chosen row; where
    the report holds none for it, or the chosen row is the one the report
    starts on, from the table as it stands."""
    following = spec.get("following")
    if not following or following["table"] not in chosen:
        return spec["files"], {}, None
    key = chosen[following["table"]]
    if key not in following["files"]:
        key = following["start"]
    if key == following["start"]:
        return spec["files"], {}, key
    return (dict(spec["files"], **following["files"][key]),
            {name: key for name in following["columns"]}, key)


def belongs_to_other(spec: dict, cells_of: dict, row: int, chosen: dict, key=None):
    """The row of another table that a row belongs to, where that is not the row chosen
    there: (table, row it belongs to); None where the row is printed. Of the table on which the
    row is chosen itself only the chosen one is printed: `key`, the key of an included row."""
    if spec.get("choice") and key is not None:
        return (spec["id"], key) if spec["id"] in chosen and key != chosen[spec["id"]] else None
    follows = (spec.get("form") or {}).get("follows")
    if not follows or follows["table"] not in chosen:
        return None
    belongs = cells_of[follows["column"]][row]
    return None if belongs in (chosen[follows["table"]], follows.get("every")) else (follows["table"], belongs)


def final_model(manifest: dict, report: Path, selection: dict) -> dict:
    """{sections, missing, changed}: what the final report shows and what
    it has to say about rows that are gone or have changed."""
    sections, missing, changed, choices, not_chosen = [], [], [], [], []
    views = (selection.get("choices") or {}).get("views") or {}
    saved_choice = (selection.get("choices") or {}).get("chosen") or {}
    built = [t for t in manifest["tables"] if t.get("status") == "built"]
    titles = {spec["id"]: spec["title"] for spec in built}
    chosen = {}
    for spec in built:
        if not spec.get("choice"):
            continue
        saved = saved_choice.get(spec["id"]) or {}
        key = str(saved["key"]) if saved.get("key") is not None \
            else spec["choice"]["start"]
        if spec["id"] in (selection.get("gone_choices") or {}):
            missing.append({"table": spec["id"], "key": str(selection["gone_choices"][spec["id"]])})
        column = spec["form"]["choice"]["column"]
        lines = spec["form"]["choice"]["lines"]
        cards = spec["form"]["choice"].get("cards") or []
        cells_of = column_store.read_columns(
            Path(report) / "data", spec["id"], spec["files"], spec["rows"],
            list(dict.fromkeys([column] + cards + lines)))
        if key not in cells_of[column]:
            # the row the report starts on stands for a chosen row that is no longer there
            missing.append({"table": spec["id"], "key": key})
            key = spec["choice"]["start"]
        chosen[spec["id"]] = key
        if key not in cells_of[column]:
            continue
        row = cells_of[column].index(key)
        labels = spec.get("labels") or {}
        choices.append({
            "table": spec["id"], "tab": spec["tab"], "title": spec["title"],
            "key": key, "start": spec["choice"]["start"],
            "cards": [{"name": n, "label": labels.get(n, n), "text": cells_of[n][row]}
                      for n in cards],
            "lines": [{"name": n, "label": labels.get(n, n), "text": cells_of[n][row]}
                      for n in lines]})
    tiers = selection.get("tiers") or {}
    written = selection.get("interpretations") or {}
    for spec in built:
        entries = once(selection["tables"].get(spec["id"]) or [])
        # The rows the reader reviewed and does not report: a row that is
        # also included counts as included, as the page reads it.
        taken = {entry["key"] for entry in entries}
        left = [entry for entry in once((selection.get("excluded") or {}).get(spec["id"]) or [])
                if entry["key"] not in taken]
        if not entries and not left:
            continue
        follows = (spec.get("form") or {}).get("follows")
        # The rows stand in the order of the table in the page: the sort of
        # the view saved with the selection, the starting sort of the table
        # where no view is saved. A view saved without a sort is a table
        # the reader took the sort from: its rows stand as in the table.
        view = views.get(spec["id"])
        sort = view["sort"] if view and view.get("sort") is not None \
            else spec.get("default_sort") or []
        sort = [s for s in sort if s["column"] in spec["files"]]
        names = list(dict.fromkeys(spec["key"] + spec["final_columns"]
                                   + [s["column"] for s in sort]
                                   + ([follows["column"]] if follows else [])))
        files, keys, columns_of = files_at(spec, chosen)
        cells_of = column_store.read_columns(Path(report) / "data", spec["id"],
                                             files, spec["rows"], names, keys)
        row_of = {}
        for row in range(spec["rows"]):
            row_of["|".join(cells_of[k][row] for k in spec["key"])] = row

        def of_other(row, key, cells, excluded, spec=spec, cells_of=cells_of):
            other = belongs_to_other(spec, cells_of, row, chosen, None if excluded else key)
            if other:
                not_chosen.append({"table": spec["id"], "key": key, "belongs": other[1], "of": other[0], "title": titles.get(other[0], other[0]),
                                   "chosen": chosen[other[0]], "cells": cells, "excluded": excluded})
            return other is not None
        rows = []
        for entry in entries:
            key = entry["key"]
            row = row_of.get(key)
            if row is None:
                missing.append({"table": spec["id"], "key": key})
                continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            if of_other(row, key, cells, False):
                continue
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                apart = service_tablets.told_apart(str(saved[name]), cell) if name in saved and name in (spec.get("results") or spec["final_columns"]) else None
                if apart:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": apart[0], "is": apart[1]})
            rows.append((row, key, cells))
        out = []
        for entry in left:
            key = entry["key"]
            row = row_of.get(key)
            if row is None:
                missing.append({"table": spec["id"], "key": key})
                continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            if of_other(row, key, cells, True):
                continue
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                apart = service_tablets.told_apart(str(saved[name]), cell) if name in saved and name in (spec.get("results") or spec["final_columns"]) else None
                if apart:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": apart[0], "is": apart[1]})
            out.append((row, key, cells, str(entry.get("reason") or "")))
        if not rows and not out:
            continue
        at = {row: n for n, row in enumerate(table_view.sort_rows(
            [r[0] for r in rows + out], cells_of, sort, manifest.get("words") or ()))}
        rows.sort(key=lambda r: at[r[0]])
        out.sort(key=lambda r: at[r[0]])
        tier_of = tiers.get(spec["id"]) or {}
        said_of = {k: str(v) for k, v in (written.get(spec["id"]) or {}).items() if str(v).strip()} \
            if (spec.get("form") or {}).get("findings") else {}
        labels = spec.get("labels") or {}
        section = {
            "table": spec["id"], "tab": spec["tab"], "title": spec["title"],
            "columns": [{"name": n, "label": labels.get(n, n)}
                        for n in spec["final_columns"]],
            "rows": [dict({"key": key, "cells": cells},
                          **({"tier": str(tier_of[key])} if key in tier_of else {}),
                          **({"interpretation": said_of[key]} if key in said_of else {}))
                     for _row, key, cells in rows]}
        if out:
            section["excluded"] = [{"key": key, "cells": cells, "reason": reason}
                                   for _row, key, cells, reason in out]
        form = spec.get("form") or {}
        if form:
            section["view"] = (table_view.describe_view(
                form, view.get("filters") or {}, labels)
                + table_view.describe_sort(form, sort, labels)) if view else None
        if columns_of is not None:
            section["columns_of"] = {"table": spec["following"]["table"],
                                     "key": columns_of}
        sections.append(section)
    known, read = {spec["id"] for spec in built}, []
    signatures = (manifest.get("tool_pictures") or {}).get("signatures")
    if signatures:                      # the included signatures of the methylation tool (signature_rows.py)
        known.add(SIGNATURES)
        entries, rows = once(selection["tables"].get(SIGNATURES) or []), {row["key"]: row["results"] for row in signatures["rows"]}
        saved = {entry["key"]: entry.get("cells") or {} for entry in entries}
        for key, now in rows.items():
            if key in saved:
                changed += [{"table": SIGNATURES, "key": key, "column": name, "was": str(saved[key][name]), "is": cell}
                            for name, cell in now.items() if name in saved[key] and str(saved[key][name]) != cell]
                read.append({"key": key, "cells": dict(now)})
        missing += [{"table": SIGNATURES, "key": entry["key"]} for entry in entries if entry["key"] not in rows]
    risk, card = manifest.get("risk"), []
    if risk:                            # the card of the risk group, under the chosen hypothesis (risk_group.py)
        known.add(risk_group.TABLE)
        of = chosen.get(risk["follows"], "") if risk["follows"] else ""
        for entry in once(selection["tables"].get(risk_group.TABLE) or []):
            if entry["key"] != risk["key"] or of not in risk["by"]:
                missing.append({"table": risk_group.TABLE, "key": entry["key"]})
                continue
            now, was = risk["by"][of]["results"], entry.get("cells") or {}
            changed += [{"table": risk_group.TABLE, "key": entry["key"], "column": name, "was": str(was[name]), "is": cell}
                        for name, cell in now.items() if name in was and str(was[name]) != cell]
            card.append({"key": entry["key"], "of": of, "cells": dict(now)})
    for table in sorted(selection["tables"]):
        if table not in known:
            for entry in once(selection["tables"][table] or []):
                missing.append({"table": table, "key": entry["key"]})
    for table in sorted(selection.get("excluded") or {}):
        if table not in known:
            taken = {entry["key"] for entry in once(selection["tables"].get(table) or [])}
            for entry in once(selection["excluded"][table] or []):
                if entry["key"] not in taken:
                    missing.append({"table": table, "key": entry["key"]})
    # The values in force of every filter, once: of the tables the asset table
    # names, whether or not a row of them is included, then of any other table
    # with a row in this report and controls or a starting filter. Without a
    # view of its own a table stands as the report starts it.
    filters = []
    named = list((manifest.get("final") or {}).get("filters") or [])
    by_id = {s["id"]: s for s in built}
    if manifest.get("final"):
        for section in sections:
            spec = by_id[section["table"]]
            view = views.get(spec["id"])
            at = (view or {}).get("filters")
            at = at if at is not None else spec.get("default_filters") or {}
            if spec["id"] not in named and spec.get("form") and (spec["form"].get("controls") or at):
                named.append(spec["id"])
    for spec in (by_id.get(name) for name in named):
        if spec is None:
            continue
        view = views.get(spec["id"])
        at = view.get("filters") or {} if view else spec.get("default_filters") or {}
        sort = view["sort"] if view and view.get("sort") is not None else spec.get("default_sort") or []
        taken = {entry["key"] for entry in once(selection["tables"].get(spec["id"]) or [])}
        left = {entry["key"] for entry in once((selection.get("excluded") or {}).get(spec["id"]) or [])}
        filters.append({"table": spec["id"], "tab": spec["tab"], "title": spec["title"],
                        "view": table_view.describe_view(spec["form"], at, spec.get("labels") or {})
                        + table_view.describe_sort(spec["form"], sort, spec.get("labels") or {}),
                        "changed": table_view.describe_changed(
                            spec["form"], at, spec.get("default_filters") or {}, spec.get("labels") or {},
                            manifest["final"].get("filter_off") or "{value}"),
                        "included": len(taken), "excluded": len(left - taken)})
    return {"choices": choices, "sections": sections, "signatures": read, "risk": card, "missing": missing,
            "changed": changed, "not_chosen": not_chosen, "filters": filters,
            "bar": [str(x) for x in ((selection.get("choices") or {}).get("filter_bar") or {}).get("said") or []],
            "case_interpretation": str(selection.get("case_interpretation") or "")
            if str(selection.get("case_interpretation") or "").strip() else "",
            "signed": {name: text if text.strip() else "" for name, text in (
                (name, str((selection.get("signed") or {}).get(name) or "")) for name in ("diagnosis", "reviewer", "date"))}}


# What a drawing of a saved selection may be made of: marks and words, nothing
# that loads, links or runs.
SHAPES = {"svg", "g", "path", "rect", "line", "circle", "ellipse", "polyline", "polygon", "text", "tspan", "title"}
ATTRIBUTES = re.compile(
    r"^(class|role|aria-label|d|x|y|x1|x2|y1|y2|dx|dy|r|rx|ry|cx|cy|width|height|points|viewBox|fill|fill-opacity|stroke|"
    r"stroke-[a-z]+|shape-rendering|opacity|transform|font-[a-z]+|text-anchor|dominant-baseline|paint-order|preserveAspectRatio|data-[a-z0-9-]+)$")


def safe_drawing(text, where) -> str:
    """The svg elements of a drawing, written anew from what they are made of.
    An element or an attribute that a drawing of the report does not have is
    refused: the file of a selection comes from outside."""
    if "<!" in text or "<?" in text:
        raise FinalError(f"{where}: this is no drawing of a report")
    try:
        tree = ElementTree.fromstring(f"<drawing>{text}</drawing>")
    except ElementTree.ParseError as exc:
        raise FinalError(f"{where}: the drawing cannot be read ({exc})") from exc
    if any(child.tag != "svg" for child in tree) or not len(tree):
        raise FinalError(f"{where}: this is no drawing of a report")
    for node in tree.iter():
        if node is tree:
            continue
        wrong = [a for a, v in node.attrib.items() if not ATTRIBUTES.match(a) or "url(" in v.lower() or "script:" in v.lower()]
        if node.tag not in SHAPES or wrong:
            raise FinalError(f"{where}: the drawing holds {node.tag if node.tag not in SHAPES else wrong[0]!r}, "
                             f"which no drawing of a report has")
    return "".join(ElementTree.tostring(child, encoding="unicode", short_empty_elements=False) for child in tree)


def drawings_of(manifest: dict, selection: dict) -> dict:
    """The drawings of a saved selection, in the order of the tabs: {made: [{id,
    title, said, caption, size, svg}], lacking: [id]}. One the file does not carry is
    lacking."""
    order = [t["id"] for t in manifest["tabs"]]
    out, lacking = [], []
    for d in selection.get("drawings") or []:
        name = str(d.get("id") or "")
        if not d.get("svg"):
            lacking.append(name)
            continue
        out.append((order.index(d.get("tab")) if d.get("tab") in order else len(order), {
            "id": name, "title": str(d.get("title") or ""), "said": [str(t) for t in (d.get("chosen"), d.get("note")) if t],
            "caption": str(d.get("caption") or ""), "size": d.get("size"), "svg": safe_drawing(str(d["svg"]), f"drawing {name}")}))
    out.sort(key=lambda d: d[0])
    return {"made": [d for _tab, d in out], "lacking": lacking}


def included(selection: dict) -> int:
    return sum(len(once(entries or [])) for entries in selection["tables"].values())
