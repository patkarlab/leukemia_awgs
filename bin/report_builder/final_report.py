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
    included row of a table that follows it and belongs to another row is
    listed under not_chosen and is not in the report;
  - a table some of whose columns follow the chosen row (following of its
    entry) is printed with those columns as they read for that row, from
    the files the report holds for it; its section says which row that is
    (columns_of).
"""

from __future__ import annotations

import json
import re
import urllib.parse
import xml.etree.ElementTree as ElementTree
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
        chosen[spec["id"]] = key
        column = spec["form"]["choice"]["column"]
        lines = spec["form"]["choice"]["lines"]
        cards = spec["form"]["choice"].get("cards") or []
        cells_of = column_store.read_columns(
            Path(report) / "data", spec["id"], spec["files"], spec["rows"],
            list(dict.fromkeys([column] + cards + lines)))
        if key not in cells_of[column]:
            missing.append({"table": spec["id"], "key": key})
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
        rows = []
        for entry in entries:
            key = entry["key"]
            row = row_of.get(key)
            if row is None:
                missing.append({"table": spec["id"], "key": key})
                continue
            if follows and follows["table"] in chosen:
                belongs = cells_of[follows["column"]][row]
                if belongs not in (chosen[follows["table"]], follows.get("every")):
                    not_chosen.append({
                        "table": spec["id"], "key": key, "belongs": belongs,
                        "of": follows["table"],
                        "title": titles.get(follows["table"], follows["table"]),
                        "chosen": chosen[follows["table"]]})
                    continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                if name in saved and str(saved[name]) != cell:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": str(saved[name]), "is": cell})
            rows.append((row, key, cells))
        out = []
        for entry in left:
            key = entry["key"]
            row = row_of.get(key)
            if row is None:
                missing.append({"table": spec["id"], "key": key})
                continue
            if follows and follows["table"] in chosen \
                    and cells_of[follows["column"]][row] not in (chosen[follows["table"]], follows.get("every")):
                not_chosen.append({
                    "table": spec["id"], "key": key, "belongs": cells_of[follows["column"]][row],
                    "of": follows["table"], "title": titles.get(follows["table"], follows["table"]),
                    "chosen": chosen[follows["table"]]})
                continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                if name in saved and str(saved[name]) != cell:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": str(saved[name]), "is": cell})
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
    known = {spec["id"] for spec in built}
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
                        "included": len(taken), "excluded": len(left - taken)})
    return {"choices": choices, "sections": sections, "missing": missing,
            "changed": changed, "not_chosen": not_chosen, "filters": filters,
            "case_interpretation": str(selection.get("case_interpretation") or "")
            if str(selection.get("case_interpretation") or "").strip() else ""}


# What a drawing of a saved selection may be made of: marks and words, nothing
# that loads, links or runs.
SHAPES = {"svg", "g", "path", "rect", "line", "circle", "ellipse", "polyline", "polygon", "text", "tspan", "title"}
ATTRIBUTES = re.compile(
    r"^(class|role|aria-label|d|x|y|x1|x2|y1|y2|dx|dy|r|rx|ry|cx|cy|width|height|points|viewBox|fill|fill-opacity|stroke|"
    r"stroke-[a-z]+|opacity|transform|font-[a-z]+|text-anchor|dominant-baseline|paint-order|preserveAspectRatio|data-[a-z0-9-]+)$")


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


def drawings_of(manifest: dict, model: dict, selection: dict) -> dict:
    """The drawings of a saved selection where the page of the report prints them:
    {choice: {table: [drawing]}, row: {(table, key): [drawing]}, rest: [drawing],
    lacking: [id], count}. Under the chosen row, under the first of its findings
    that is in the report, or in a section of their own in the order of the tabs."""
    order = [t["id"] for t in manifest["tabs"]]
    out = {"choice": {}, "row": {}, "rest": [], "lacking": [], "count": 0}
    there = {(s["table"], r["key"]) for s in model["sections"] for r in s["rows"]}
    chosen = {c["table"] for c in model["choices"]}
    for d in selection.get("drawings") or []:
        name = str(d.get("id") or "")
        if not d.get("svg"):
            out["lacking"].append(name)
            continue
        one = {"id": name, "svg": safe_drawing(str(d["svg"]), f"drawing {name}"), "title": str(d.get("title") or ""),
               "said": [str(t) for t in (d.get("chosen"), d.get("note")) if t], "caption": str(d.get("caption") or ""),
               "tab": d.get("tab")}
        out["count"] += 1
        under = next((tuple(f) for f in d.get("findings") or [] if tuple(f) in there), None)
        if d.get("under_choice") in chosen:
            out["choice"].setdefault(d["under_choice"], []).append(one)
        elif under:
            out["row"].setdefault(under, []).append(one)
        else:
            out["rest"].append(one)
    out["rest"].sort(key=lambda d: order.index(d["tab"]) if d["tab"] in order else len(order))
    return out


def thousands(text) -> str:
    """A whole number with its thousands marked; any other cell as it is
    (thousands of report_page.js)."""
    t = str(text).strip()
    if not re.fullmatch(r"[0-9]+", t):
        return str(text)
    return re.sub(r"\B(?=([0-9]{3})+(?![0-9]))", ",", t)


def printed_form(spec: dict, section: dict, words, prefix="", part="row", not_given="") -> dict:
    """The rows of a section of a table shown as events or as a browser, as
    its form draws them: {headings, rows: [{key, cells: [{cell, end,
    parts}]}]}. A part is one piece of a cell, {kind, text} with a look for
    a badge and an address for a link; the kinds are strong, text, muted,
    small, code, badge, flag and link. `prefix` leads from the page that is
    written to the folder of the report, so that the links to the IGV pages
    hold. `part` is the part of the form that is drawn: "row", the included
    rows, or "excluded", the rows the reader reviewed and
    does not report. The marks of a browser stand in the cells its form
    places them in. It draws what formCell() and browserSection() of
    report_page.js draw for the final report."""
    form = spec["form"]
    styles, units = form.get("styles") or {}, form.get("units") or {}
    links = spec.get("links") or {}
    words = set(words)
    at = {c["name"]: i for i, c in enumerate(section["columns"])}
    printed = "final" if part == "row" and form["cells"].get("final") else part
    cells = [c for c in form["cells"][printed] if c["kind"] not in ("open", "include")]
    marks = (form.get("browser") or {}).get("marks") or []
    nothing = (form.get("labels") or {}).get("not_given") or not_given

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

    def draw(cell, get, row, number):
        c, kind, parts, end = cell["columns"], cell["kind"], [], False
        if kind == "index":
            parts, end = [{"kind": "text", "text": str(number)}], True
        elif kind in ("tier", "reason"):
            # What the reader wrote; a row the reader wrote nothing for says so.
            text = str(row.get(kind) or "")
            parts = [{"kind": "text", "text": text}] if text \
                else [{"kind": "muted", "text": nothing}]
        elif kind == "first":
            # The first of its columns that states something; where none
            # does, the first as it reads.
            text = next((get(name) for name in c if get(name) not in words), get(c[0]))
            parts = [{"kind": "muted" if text in words else "text", "text": text}]
        elif kind == "side":
            parts = [{"kind": "strong", "text": get(c[0])}]
            if get(c[1]) not in words:
                parts.append({"kind": "muted", "text": get(c[1])})
            parts.append({"kind": "small", "text": locus(get(c[2]), get(c[3]), get(c[4]))})
        elif kind == "pages":
            for name in c:
                link = links.get(name)
                if not link:
                    continue
                page = get(name)
                chromosome = get(link["chromosome"]) if link["chromosome"] else ""
                position = get(link["positions"][0]) if link["positions"] else ""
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
                if link["chromosome"]:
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

    def stands(mark, get):
        """Whether a mark stands on the row (meets() of report_page.js)."""
        test = mark.get("test")
        if not test:
            return True
        text = get(test["column"])
        return text not in words if test["stated"] else table_view.passes(test["filter"], text)

    rows = []
    for number, row in enumerate(section["rows"] if part == "row"
                                 else section.get("excluded") or [], 1):
        def get(name, row=row):
            return row["cells"][at[name]]
        drawn = []
        for cell in cells:
            one = draw(cell, get, row, number)
            for mark in marks:
                if cell["cell"] in mark["places"] and stands(mark, get):
                    label = mark["label"]
                    for name in mark["columns"]:
                        label = label.replace("{" + name + "}", get(name))
                    one["parts"].append({"kind": "badge", "text": label,
                                         "look": mark["style"]})
            drawn.append(one)
        rows.append(dict({"key": row["key"], "cells": drawn},
                         **({"interpretation": row["interpretation"]} if row.get("interpretation") else {})))
    return {"headings": [c["heading"] for c in cells], "rows": rows}


def included(selection: dict) -> int:
    return sum(len(once(entries or [])) for entries in selection["tables"].values())
