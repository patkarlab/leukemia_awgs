#!/usr/bin/env python3
"""
run_index.py

The page of a run: the cases, a link to the report of each, and what the
checks said of it. Links only: the page holds no finding and no pooled table.

Read for each case:
  <case>.report_check.txt     what the check of the built report said; its
                              first line begins with "check_report: passed"
                              or "check_report: failed"
  <case>.pipeline_checks.tsv  the checks of what the run published

Written: index.html, one file with its style inside, to lie beside the
folders of the reports. Nothing is loaded from the internet.

Usage
-----
  run_index.py --case ID=PANEL [--case ...] --checks FILE [FILE ...] \\
      --versions software_versions.tsv --out index.html
"""

import argparse
import html
import sys
from pathlib import Path

__version__ = "0.1.0"

REPORT_CHECK, PIPELINE_CHECKS = ".report_check.txt", ".pipeline_checks.tsv"
PASSED, FAILED, NOTED = "passed", "failed", "noted"
STYLE = """
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; color: #212529; margin: 2rem; font-size: 15px; }
  h1 { font-size: 1.4rem; margin: 0 0 0.3rem; }
  p { color: #495057; margin: 0.2rem 0 1rem; max-width: 60rem; }
  table { border-collapse: collapse; }
  th, td { border: 1px solid #ced4da; padding: 0.4rem 0.8rem; text-align: left; vertical-align: top; }
  th { background: #e9ecef; }
  .passed { color: #146c43; font-weight: 600; }
  .failed { color: #b02a37; font-weight: 600; }
"""


class RunIndexError(Exception):
    pass


def table_rows(path) -> list:
    with open(path) as fh:
        lines = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
    if not lines:
        raise RunIndexError(f"{path.name}: no header line")
    return [dict(zip(lines[0], cells)) for cells in lines[1:]]


def report_said(path) -> tuple:
    """(passed or not, the words) of the check of a built report."""
    lines = [ln.strip() for ln in path.read_text().splitlines() if ln.strip()]
    passed = any(ln.startswith("check_report: passed") for ln in lines)
    return passed, PASSED if passed else FAILED


def checks_said(path) -> tuple:
    rows = table_rows(path)
    failed = [r for r in rows if r["status"] == FAILED]
    looked = [r for r in rows if r["status"] in (PASSED, FAILED)]
    words = f"{len(looked) - len(failed)} of {len(looked)} passed"
    noted = [r for r in rows if r["status"] == NOTED]
    if noted:
        words += "; noted: " + ", ".join(r["check"] for r in noted)
    if failed:
        words += "; failed: " + ", ".join(r["check"] for r in failed[:5]) \
                 + (f" and {len(failed) - 5} more" if len(failed) > 5 else "")
    return not failed, words


def page(cases, commit) -> str:
    out = ["<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
           "<title>Reports of this run</title>", f"<style>{STYLE}</style>", "</head>", "<body>",
           "<h1>Reports of this run</h1>",
           f"<p>{len(cases)} case{'' if len(cases) == 1 else 's'} &middot; pipeline commit {html.escape(commit)}. "
           "This page holds links and the summary of the checks; every finding is in the report of its case.</p>",
           "<table>", "<thead><tr><th>Case</th><th>Panel</th><th>Report</th><th>Check of the report</th>"
           "<th>Pipeline checks</th></tr></thead>", "<tbody>"]
    for case, panel, report, checks in cases:
        name = html.escape(case)
        out.append(f'<tr data-case="{name}"><td>{name}</td><td>{html.escape(panel)}</td>'
                   f'<td><a href="{name}/index.html">open the report</a></td>'
                   f'<td class="{PASSED if report[0] else FAILED}">{html.escape(report[1])}</td>'
                   f'<td class="{PASSED if checks[0] else FAILED}">{html.escape(checks[1])}</td></tr>')
    out += ["</tbody>", "</table>", "</body>", "</html>"]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", action="append", required=True, metavar="ID=PANEL")
    ap.add_argument("--checks", nargs="+", required=True, type=Path)
    ap.add_argument("--versions", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        given = {path.name: path for path in args.checks}
        cases = []
        for item in sorted(args.case):
            case, equals, panel = item.partition("=")
            absent = [case + e for e in (REPORT_CHECK, PIPELINE_CHECKS) if case + e not in given]
            if not equals or absent:
                raise RunIndexError(f"--case ID=PANEL, with {' and '.join(absent) or 'its checks'}")
            cases.append((case, panel, report_said(given[case + REPORT_CHECK]),
                          checks_said(given[case + PIPELINE_CHECKS])))
        commit = next((r["version"] for r in table_rows(args.versions) if r.get("tool") == "pipeline commit"),
                      "not found")
        args.out.write_text(page(cases, commit))
    except (RunIndexError, OSError, KeyError) as exc:
        sys.stderr.write(f"run_index.py: {exc}\n")
        return 1
    sys.stderr.write(f"run_index.py: {len(cases)} case(s)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
