#!/usr/bin/env python3
"""
input_notes.py

What stands beside a result because of what its tool was given
(assets/report_input_notes.tsv). A tool that was given a part of the reads
finds nothing where the rest lay, and its page does not know it. A row of
the asset table names the kind of file that says what the tool was given, and
the pages, tables and lines of the final report the words stand beside; it
counts only for a case that has such a file.
"""

from __future__ import annotations

import csv
import re

import report_config

FILE = "report_input_notes.tsv"
COLUMNS = ["kind", "at", "items", "words", "about"]
PLACES = ("page", "table", "summary")
IN_BRACES = re.compile(r"\{([^{}]*)\}")


class NoteError(report_config.ConfigError):
    pass


def read(cfg) -> list:
    """The rows of the asset table, or [] where the folder has none."""
    path = cfg.assets / FILE
    if not path.is_file():
        return []
    cfg.files["input_notes"] = path
    known = {"page": {p["id"] for v in cfg.page_views for p in v["pages"]}, "table": {t["id"] for t in cfg.tables},
             "summary": {s["id"] for s in (cfg.sheet or {}).get("sections", []) if s["kind"] == "summary"}}
    out = []
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{FILE}, {row['kind']}, {row['at']}"
        if row["kind"] not in cfg.inputs or row["at"] not in PLACES:
            raise NoteError(f"{where}: a kind of report_inputs.tsv, and one of {', '.join(PLACES)}")
        items = row["items"].split("|")
        absent = [i for i in items if i not in known[row["at"]]]
        if absent:
            raise NoteError(f"{where}: no {row['at']} {', '.join(absent)}")
        out.append({"kind": row["kind"], "at": row["at"], "items": items, "words": row["words"]})
    return out


def given(cfg, inputs) -> dict:
    """{place: {item: [words]}} of a case: the rows whose kind it has a file of."""
    out = {place: {} for place in PLACES}
    for note in read(cfg):
        files = inputs.get(note["kind"]) or []
        if not files:
            continue
        where = f"{FILE}, {note['kind']}, {note['at']}"
        with open(files[0], newline="") as fh:
            rows = list(csv.DictReader((line for line in fh if not line.startswith("#")), delimiter="\t"))
        if len(files) != 1 or len(rows) != 1:
            raise NoteError(f"{where}: one file of one row is read, not {len(files)} of {len(rows)}")
        absent = [n for n in IN_BRACES.findall(note["words"]) if not (rows[0].get(n) or "").strip()]
        if absent:
            raise NoteError(f"{where}: the file gives no {', '.join(absent)}")
        words = IN_BRACES.sub(lambda m: rows[0][m.group(1)], note["words"])
        for item in note["items"]:
            out[note["at"]].setdefault(item, []).append(words)
    return out


def beside(notes, tables, views):
    """Writes the words into the entries of the tables and pages of the manifest."""
    for table in tables:
        if table["status"] == "built" and table["id"] in notes["table"]:
            table["input_notes"] = notes["table"][table["id"]]
    for view in views:
        for page in view["pages"]:
            if page["status"] == "built" and page["id"] in notes["page"]:
                page["input_notes"] = notes["page"][page["id"]]


def on_sheet(sheet, notes):
    """The parts and cells of the final report with the words in them; the same
    object where the case has none."""
    if not sheet or not (notes["table"] or notes["summary"]):
        return sheet
    cells = {t: dict(parts) for t, parts in sheet["cells"].items()}
    for table, said in notes["table"].items():
        own = cells.setdefault(table, {})
        own["beside"] = list(own.get("beside") or []) + [{"heading": "", "about": "", "pieces": [{"look": "text", "text": words}]} for words in said]
    return dict(sheet, cells=cells, sections=[dict(s, notes=notes["summary"][s["id"]]) if s["id"] in notes["summary"] else s
                                              for s in sheet["sections"]])
