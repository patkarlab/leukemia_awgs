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
the folder of the report; above it stand the values of its row of filter
controls that were in force when the selection was saved.

Every included row is looked up again in the tables of the report. A row
that is no longer there, a cell that differs from the cell saved with the
selection, and a selection made on another build of the report are stated
at the head of the page and on the standard error. With --strict any of the
first two is exit status 1, so a script cannot pass on a final report that
no longer matches its tables.

The report proposes; the selection is the reader's. This script chooses no
row.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "report_builder"))
import column_store  # noqa: E402
import final_report  # noqa: E402

__version__ = "0.2.0"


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
    printed = {}
    for section in model["sections"]:
        form = specs[section["table"]].get("form") or {}
        if form.get("shape") == "events":
            printed[section["table"]] = dict(
                final_report.printed_form(specs[section["table"]], section,
                                          manifest["words"], prefix),
                in_force=form["labels"]["in_force"], nothing=form["nothing"])

    from jinja2 import Environment, FileSystemLoader, StrictUndefined
    env = Environment(loader=FileSystemLoader(str(HERE / "report_builder" / "templates")),
                      autoescape=True, undefined=StrictUndefined)
    page = env.get_template("final_report.html.j2").render(
        case=manifest["case"], panel=manifest["panel"], build=manifest["build"],
        final_statement=manifest["final_statement"],
        included=final_report.included(selection),
        saved=selection.get("saved") or "not stated",
        selection_build=selection.get("build") or "not stated",
        sections=model["sections"], missing=model["missing"], changed=model["changed"],
        printed=printed)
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
    if args.strict and (model["missing"] or model["changed"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
