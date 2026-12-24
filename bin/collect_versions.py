#!/usr/bin/env python3
"""
collect_versions.py

One table of the versions a run was made with.

Every step of the pipeline writes a small file, versions.yml, that names the
step and, under it, each program or script the step ran with the version it
reported:

    "WORKFLOW:SUBWORKFLOW:STEP":
        program: 1.2.3
        script.py: 0.4.0

This script reads those files, joined into one in any order and with
repeats, and writes the table the report reads:

  step        the step, by its own name
  step_path   the step with the workflows it runs in
  tool        the program or script
  version     what it reported; "not stated" where it reported nothing

Rows that say the same are written once, in the order of step, tool and
version. A step that reported two things for one tool (two panels in one
run, for example) keeps both rows. A step that ran as a stub, in the
pipeline's wiring test, reads tool "stub run" and version "not applicable".
A line of text beside the step's name reads tool "note".

Rows for the pipeline itself are added with --also NAME=VALUE, or with
--also-file, a file of such lines (the commit of the pipeline comes this
way, from pipeline_commit.py); their step is "pipeline".

A line that is neither a step nor a tool under a step stops the script: a
versions file read wrongly is worse than no table.

Usage
-----
  collect_versions.py --versions step_versions.yml \\
      --output software_versions.tsv \\
      [--also "Nextflow=25.10.0"] [--also-file pipeline_commit.txt]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

__version__ = "0.2.0"

COLUMNS = ["step", "step_path", "tool", "version"]
NOT_STATED = "not stated"
NOT_APPLICABLE = "not applicable"
STUB_TOOL = "stub run"
NOTE_TOOL = "note"
PIPELINE_STEP = "pipeline"

# A key ends at a colon that a space or the end of the line follows, as in
# YAML: the name of a step holds colons of its own (WORKFLOW:STEP), and is
# written in quotes by every step.
_QUOTED = re.compile(r'^"([^"]+)"\s*:(?:\s+(.*))?$')
_PLAIN = re.compile(r'^(\S.*?):(?:\s+(.*))?$')


class VersionsError(Exception):
    pass


def clean(text):
    """A cell: no tab, no line break, no quotes around it."""
    text = " ".join(str(text).split())
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    return text


def step_name(path):
    return path.split(":")[-1]


def read_versions(lines, source="versions"):
    """Rows (step, step_path, tool, version) from the lines of one or more
    versions.yml files."""
    rows, path = [], None
    for number, raw in enumerate(lines, 1):
        line = raw.rstrip("\n").rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            found = _QUOTED.match(line) or _PLAIN.match(line)
            if not found:
                raise VersionsError(
                    f"{source}, line {number}: not a step: {line!r}")
            path, rest = clean(found.group(1)), clean(found.group(2) or "")
            if rest == "stub":
                rows.append((step_name(path), path, STUB_TOOL, NOT_APPLICABLE))
            elif rest:
                rows.append((step_name(path), path, NOTE_TOOL, rest))
            continue
        if path is None:
            raise VersionsError(
                f"{source}, line {number}: a tool before any step: {line!r}")
        found = _QUOTED.match(line.strip()) or _PLAIN.match(line.strip())
        if not found or not clean(found.group(1)):
            raise VersionsError(
                f"{source}, line {number}: not 'tool: version': {line!r}")
        rows.append((step_name(path), path, clean(found.group(1)),
                     clean(found.group(2) or "") or NOT_STATED))
    return rows


def also_rows(pairs):
    rows = []
    for pair in pairs or ():
        name, equals, value = pair.partition("=")
        if not equals or not clean(name):
            raise VersionsError(f"--also takes NAME=VALUE, not {pair!r}")
        rows.append((PIPELINE_STEP, PIPELINE_STEP, clean(name),
                     clean(value) or NOT_STATED))
    return rows


def file_pairs(paths):
    """The NAME=VALUE lines of the files given with --also-file."""
    pairs = []
    for path in paths or ():
        if not path.is_file():
            raise VersionsError(f"--also-file not found: {path}")
        pairs += [line for line in path.read_text().splitlines()
                  if line.strip()]
    return pairs


def table(rows):
    """Each row once, in the order of step, tool and version; the rows of
    the pipeline itself first."""
    return sorted(set(rows), key=lambda r: (r[0] != PIPELINE_STEP, r[0].lower(),
                                            r[1], r[2].lower(), r[3]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--versions", required=True, type=Path, nargs="+",
                    help="versions.yml files, or one file they were joined "
                         "into")
    ap.add_argument("--also", action="append", default=[],
                    metavar="NAME=VALUE",
                    help="a row for the pipeline itself; may be repeated")
    ap.add_argument("--also-file", action="append", default=[], type=Path,
                    metavar="FILE",
                    help="a file of NAME=VALUE lines, a row for the pipeline "
                         "itself each; may be repeated")
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    try:
        rows = also_rows(args.also + file_pairs(args.also_file))
        for path in args.versions:
            if not path.is_file():
                raise VersionsError(f"versions file not found: {path}")
            with open(path) as fh:
                rows += read_versions(fh, str(path))
        rows = table(rows)
        steps = {r[1] for r in rows if r[0] != PIPELINE_STEP}
        if not steps:
            raise VersionsError("no step in " + ", ".join(map(str, args.versions)))
    except VersionsError as exc:
        sys.stderr.write(f"collect_versions: {exc}\n")
        return 1

    with open(args.output, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)
    stubs = sum(1 for r in rows if r[2] == STUB_TOOL)
    sys.stderr.write(
        f"collect_versions: {len(rows)} rows, {len(steps)} steps"
        f"{f' ({stubs} ran as a stub)' if stubs else ''} -> {args.output}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
