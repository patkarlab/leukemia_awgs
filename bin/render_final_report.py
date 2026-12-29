#!/usr/bin/env python3
"""
render_final_report.py

Writes the final report of a case without a browser: from a selection saved
in the page of the report ("Save selection") and the built report it was
saved from.

  render_final_report.py --report REPORT_FOLDER --selection CASE.selection.json \\
      --out CASE.final_report.html [--model CASE.final_report.json] [--strict]

The page that comes out needs no script and no other file. It is the page the
report shows under "Final report", laid out by the same rules from the same
asset tables (bin/report_builder/final_sheet.py): the fields of the patient, the
line of quality, the circle of the chromosomes beside the diagnostic summary,
the strip of the genome with the karyotype, the tables of the findings, the
drawings, and what the reader wrote. It holds the rows the reader included and
no other; a part without one says so.

Every included row is looked up again in the tables of the report. A row
that is no longer there, a result that differs from the one saved with the
selection (the columns "result" of assets/report_columns.tsv), and a selection made
on another build of the report are stated on the standard error, and the last
line counts them. The page holds what the tables hold by now and says
nothing of it: the reader accepts it in the page of the report. Another
wording is not a difference. With --strict a row that is gone and a result that
differs are exit status 1, so a script cannot pass on a final report that
no longer matches its selection.

An included row that belongs to another choice than the one the selection names (a copy
number hypothesis), and an included one of the choices that is not the chosen one, is not in the
page, which says nothing of it. It is named on the standard
error, and a line counts such rows; with --strict it is exit status 1 too, as is an edited
text whose original has changed.

The standard error also has what the page of the report says on the screen only: which edited text
is not applied and where it stands, that the drawing of the genome or the karyotype is not included, which circle
or drawing of copy number is not printed or printed with its rearrangements only, because without copy number it
would be plain grey and read as no change, and how a rerun of the pipeline follows the chosen row.

The file of the selection carries each included drawing as vector graphics, as
it was drawn when the selection was saved; a drawing that holds anything but
marks and words is refused.

The report proposes; the selection is the reader's. This script chooses no
row.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "report_builder"))
import column_store  # noqa: E402
import classifier_gaps  # noqa: E402
import final_report  # noqa: E402
import final_sheet  # noqa: E402
from markupsafe import escape  # noqa: E402

__version__ = "0.12.0"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}: {case}</title>
<style>
{style}</style>
</head>
<body class="fr-page">
{page}
</body>
</html>
"""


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
                    help="exit 1 when a row is gone or belongs to another choice, a result has changed, or an edit waits")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    try:
        manifest = final_report.read_manifest(args.report)
        selection = final_report.read_selection(args.selection, manifest["case"])
        model = final_report.final_model(manifest, args.report, selection)
        drawings = final_report.drawings_of(manifest, selection)
    except (final_report.FinalError, column_store.StoreError) as exc:
        sys.stderr.write(f"render_final_report: {exc}\n")
        return 1

    general = manifest.get("labels") or {}
    chosen = {choice["table"]: choice["key"] for choice in model["choices"]}
    said = {
        "drawings": drawings["made"], "order": final_sheet.order_of(selection), "tablets": final_sheet.tablets_of(selection),
        "removed": final_sheet.removed_of(selection), "edits": final_sheet.edits_of(selection), "looks": final_sheet.looks_of(selection), **final_sheet.circle_of(selection),
        "gaps": {classifier_gaps.OF: {
            name: final_sheet.filled(general["no_class_for"], lesion="; ".join(lesions))
            for name, lesions in classifier_gaps.found(manifest, args.report, chosen).items()}} if "no_class_for" in general else {}}
    whole = final_sheet.whole(manifest, model, said)
    tree = whole["page"]
    style = (HERE / "report_builder" / "assets" / "css" / "final_report.css").read_text()
    page = PAGE.format(case=escape(manifest["case"]), title=escape(general.get("final_title") or "Final report"),
                       style=style, page=final_sheet.markup(tree))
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
    if "final_others_row" in general:
        for one in final_sheet.said_of_others(manifest, whole["others"]):
            sys.stderr.write("".join(f"render_final_report: {line}\n" for line in one["list"] + [one["said"]]))
    else:                   # a report built before these texts
        for n in whole["others"]:
            sys.stderr.write(f"render_final_report: table {n['table']}: the included row {n['key']} belongs to {n['belongs']}, which is not chosen, and is not printed\n")
    for name in drawings["lacking"]:
        sys.stderr.write(f"render_final_report: the drawing {name} is included and the file does not carry it; "
                         f"save the selection again in the page of the report\n")
    for one in whole["notices"]:
        if one["kind"] == "waits":
            sys.stderr.write(f"render_final_report: the original of the edited text {one['name']} has changed: the edit is not applied; "
                             f"choose in the page of the report\n")
        said_now = ": ".join(t for t in (one["part"], one["said"]) if t)
        if said_now:
            sys.stderr.write(f"render_final_report: {said_now}\n")
    if model["missing"] or model["changed"]:
        sys.stderr.write(f"render_final_report: not accepted by the reader: {len(model['changed'])} result(s) differ from the selection, "
                         f"{len(model['missing'])} selected row(s) are no longer in the tables; the page holds what the tables hold\n")
    if args.strict and (model["missing"] or model["changed"] or whole["others"] or whole["waiting"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
