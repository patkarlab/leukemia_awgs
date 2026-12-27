#!/usr/bin/env python3
"""
render_final_report.py

Writes the final report of a case without a browser: from a selection saved
in the page of the report ("Save selection") and the built report it was
saved from.

  render_final_report.py --report REPORT_FOLDER --selection CASE.selection.json \\
      --out CASE.final_report.html [--model CASE.final_report.json] [--strict]

The page that comes out needs no script and no other file. It holds the rows
the reader included, in the order of their tables, with the columns the
asset tables mark for the final report; the same rows and the same columns
the page of the report shows under "Final report". A table the report shows
as events is printed in that form: both sides of each event with start and
end, its name, its support, and the links to its IGV pages, which lead into
the folder of the report. A table the report shows as a browser is printed
in the cells of its form, each row with the tier the reader gave it. Under
the included rows of a table of findings stand the rows the reader excluded,
each with the reason; a table of which only rows were excluded is printed
too. What the reader wrote of a finding stands under its row, what the reader
wrote of the case at the head; an empty field prints nothing.

Every included row is looked up again in the tables of the report. A row
that is no longer there, a cell that differs from the cell saved with the
selection, and a selection made on another build of the report are stated
at the head of the page and on the standard error. With --strict any of the
first two is exit status 1, so a script cannot pass on a final report that
no longer matches its tables.

Beside the rows it states what every final report of the case states
(assets/report_final.tsv): the sample, the row chosen in a table on which the
reader chooses one with its lines and its picture, the values in force of
every filter, and the versions. It is as wide as a printed A4 page.

The report proposes; the selection is the reader's. This script chooses no
row.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "report_builder"))
import column_store  # noqa: E402
import final_report  # noqa: E402
import table_view  # noqa: E402
from markupsafe import Markup, escape  # noqa: E402

__version__ = "0.6.0"

# The kinds of picture a report holds, by the ending of the file.
MEDIA = {".png": "image/png", ".svg": "image/svg+xml", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg"}


def filled(wording, **values):
    """The wording with each {name} replaced by its value."""
    for name, value in values.items():
        wording = wording.replace("{" + name + "}", str(value))
    return wording


def carried(report, file):
    """A picture of the report as an address that holds the picture itself,
    or None."""
    path = report / file
    kind = MEDIA.get(path.suffix.lower())
    if kind is None or not path.is_file():
        return None
    return f"data:{kind};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def broken(text):
    """A text of a cell with the places at which a long word may break."""
    pieces = table_view.breakable(text)
    out = Markup("")
    for n, piece in enumerate(pieces):
        if n and not pieces[n - 1][-1].isspace() and not piece[0].isspace():
            out += Markup("<wbr>")
        out += escape(piece)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", required=True, type=Path,
                    help="the folder of a built report (it holds index.html and data/)")
    ap.add_argument("--selection", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--model", type=Path, default=None,
                    help="also write what the page holds as JSON")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 when a row is gone or a cell has changed")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    try:
        manifest = final_report.read_manifest(args.report)
        selection = final_report.read_selection(args.selection, manifest["case"])
        model = final_report.final_model(manifest, args.report, selection)
    except (final_report.FinalError, column_store.StoreError) as exc:
        sys.stderr.write(f"render_final_report: {exc}\n")
        return 1

    # A table shown as events is printed in its form. The links of its
    # cells lead from the page that is written into the folder of the report.
    prefix = os.path.relpath(args.report.resolve(), args.out.resolve().parent)
    prefix = "" if prefix == "." else prefix.replace(os.sep, "/") + "/"
    specs = {t["id"]: t for t in manifest["tables"]}
    columns_of, left_out, printed = {}, {}, {}
    general = manifest.get("labels") or {}
    chosen_keys = {choice["table"]: choice["key"] for choice in model["choices"]}
    for section in model["sections"]:
        form = specs[section["table"]].get("form") or {}
        words = dict(general, **(form.get("labels") or {}))
        # The columns that follow the chosen row are said to be of another row
        # only where they are.
        of = section.get("columns_of")
        if of and chosen_keys.get(of["table"]) != of["key"]:
            columns_of[section["table"]] = filled(
                specs[of["table"]]["form"]["labels"]["follows_columns"], key=of["key"])
        if form.get("shape", "grid") == "grid" and section.get("excluded"):
            at = {c["name"]: n for n, c in enumerate(section["columns"])}
            names = form["excluded_columns"]
            left_out[section["table"]] = {
                "title": words["excluded"], "headings": [section["columns"][at[n]]["label"] for n in names] + [words["reason"]],
                "rows": [{"key": row["key"], "cells": [row["cells"][at[n]] for n in names],
                          "reason": row["reason"] or words["not_given"]} for row in section["excluded"]]}
        if form.get("shape") in ("browser", "events"):
            # The included rows, then the rows the reader excluded.
            pieces = [dict(final_report.printed_form(specs[section["table"]], section,
                                                     manifest["words"], prefix, part, words["not_given"]),
                           part=part, title=title)
                      for part, title, rows in (
                          ("row", "", section["rows"]),
                          ("excluded", words["excluded"],
                           section.get("excluded") or []))
                      if rows]
            printed[section["table"]] = {"pieces": pieces, "shape": form["shape"]}
    # The picture of an included row is carried in the page itself, so that
    # the page can be sent or printed without the folder of the report.
    pictures = {}
    chosen_of = {choice["table"]: choice["key"] for choice in model["choices"]}
    for section in model["sections"]:
        words = (specs[section["table"]].get("form") or {}).get("labels") or {}
        for row in section["rows"]:
            # the picture of the chosen row stands above, with its lines
            if not row.get("picture") or chosen_of.get(section["table"]) == row["key"]:
                continue
            data = carried(args.report, row["picture"])
            if data is None:
                sys.stderr.write(f"render_final_report: table {section['table']}, row "
                                 f"{row['key']}: no picture {row['picture']}\n")
                return 1
            pictures[(section["table"], row["key"])] = {
                "said": f"{words.get('picture', 'Picture')} ({row['key']})", "data": data}

    # The row chosen in a table on which the reader chooses one is a value
    # in force of the report: every included row of the tables that follow
    # it was read under it. Its own cells are in the report where the
    # reader included the row, like those of any other row.
    choices = []
    for choice in model["choices"]:
        labels = specs[choice["table"]]["form"]["labels"]
        same = choice["key"] == choice["start"]
        data = carried(args.report, choice["picture"]) if choice["picture"] else None
        if choice["picture"] and data is None:
            sys.stderr.write(f"render_final_report: table {choice['table']}, row {choice['key']}: "
                             f"no picture {choice['picture']}\n")
            return 1
        choices.append(dict(
            choice, chosen=labels["chosen"], data=data, picture_said=labels.get("picture", "Picture"),
            by=labels["chosen_start"] if same
            else filled(labels["chosen_other"], start=choice["start"]),
            rerun="" if same or not labels.get("rerun")
            else filled(labels["rerun"], key=choice["key"])))
    not_chosen = [filled(specs[n["of"]]["form"]["labels"]["not_chosen"], **n)
                  for n in model["not_chosen"]]

    from jinja2 import Environment, FileSystemLoader, StrictUndefined
    env = Environment(loader=FileSystemLoader(str(HERE / "report_builder" / "templates")),
                      autoescape=True, undefined=StrictUndefined)
    env.filters["broken"] = broken
    page = env.get_template("final_report.html.j2").render(
        case=manifest["case"], panel=manifest["panel"], build=manifest["build"],
        final_statement=manifest["final_statement"],
        included=final_report.included(selection),
        saved=selection.get("saved") or "not stated",
        selection_build=selection.get("build") or "not stated",
        sections=model["sections"], missing=model["missing"], changed=model["changed"],
        printed=printed, columns_of=columns_of, left_out=left_out, choices=choices,
        case_interpretation=model["case_interpretation"],
        not_chosen=not_chosen, final=manifest.get("final"), filters=model["filters"],
        labels=manifest.get("labels") or {}, tab_labels={t["id"]: t["label"] for t in manifest["tabs"]},
        no_filter={t["id"]: ((t.get("form") or {}).get("labels") or {}).get("no_filter", "") for t in manifest["tables"]},
        pictures=pictures)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page)
    if args.model:
        args.model.write_text(json.dumps(model, indent=1) + "\n")

    rows = sum(len(s["rows"]) for s in model["sections"])
    sys.stderr.write(f"render_final_report: case {manifest['case']}, build "
                     f"{manifest['build']}: {rows} row(s) in {len(model['sections'])} "
                     f"table(s) -> {args.out}\n")
    if selection.get("build") != manifest["build"]:
        sys.stderr.write(f"render_final_report: the selection was made on build "
                         f"{selection.get('build')}\n")
    for m in model["missing"]:
        sys.stderr.write(f"render_final_report: table {m['table']}: the included "
                         f"row {m['key']} is no longer in the table\n")
    for c in model["changed"]:
        sys.stderr.write(f"render_final_report: table {c['table']}, row {c['key']}, "
                         f"{c['column']}: was {c['was']!r}, is now {c['is']!r}\n")
    for line in not_chosen:
        sys.stderr.write(f"render_final_report: {line}\n")
    if args.strict and (model["missing"] or model["changed"] or model["not_chosen"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
