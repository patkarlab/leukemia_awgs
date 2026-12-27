#!/usr/bin/env python3
"""
pipeline_checks.py

What a run published, for each case: whether every file the run should have
written is there and can be read, and the list of the files.

A task that ends with success has not shown that it published anything: an
empty folder and a finished task look the same. So this step reads the output
folder itself, once every other step of the run has ended, and holds it to
the table of the kinds of file (assets/report_inputs.tsv): one row per kind,
with its path, the step that writes it, the conditions under which that step
runs, and whether the file must then be there. The table is the one the
report is built from; a kind the report reads cannot be missing here.

After the checks of mm-awgs-nextflow (bin/pipeline_qc.py with its manifest,
bin/check_published_outputs.sh). What differs: the manifest is the table of
kinds, not a second list; which steps ran is told by the run, condition by
condition, not by names of parameters in the manifest; the commit of the
pipeline is one of the checks.

Checks of a case (<case>.pipeline_checks.tsv, one row each)
-----------------------------------------------------------
  pipeline_commit   the versions table names the commit the run was made
                    with. A run whose commit cannot be found fails here.
  <kind>            each kind of file of the table:
     passed            the files are there (exactly one, where the path of the
                       kind names one file), none is of zero bytes, and each
                       reads as what its ending says: a table has a header, a
                       picture, a page, a JSON file, an alignment and a
                       compressed file open as such
     failed            the step ran and the file is not there, or does not
                       read; a file too many, where the path names one
     nothing written   the step ran, writes the file only where it has
                       something to write, and wrote none
     not expected      a condition of the step does not hold in this run; the
                       detail names it. Where such a file is there all the
                       same it is left from an earlier run, and the row says so
     written later     by a step that runs after this one
  files_no_kind_describes
                    passed where every file of the case is of a kind of the
                    table; noted where others lie there: left by an earlier
                    version of the pipeline, or by a step whose kind the
                    table lacks. They are in the list of files.
  Columns: check, scope (this case, the run), step, status, reading, files,
  detail, path. reading says of a failure whether it is of this case alone or
  of every case of the run: one case points at its data, every case at the
  step or at what it publishes.

Files of a case (<case>.published_files.tsv, one row each)
----------------------------------------------------------
  path, kind, scope, step, bytes, what. Every file of the case and of the run.
  A file whose path names the case and that no kind describes is listed with
  the kind "no kind". The folder of the report is one row: it is written
  after this list.

Publishing goes on for a moment after the last task has ended. The step looks
again until nothing is missing and two looks in a row see the same files, or
until --wait seconds have passed; what is missing then is a failure.

The step writes what it found and ends with success whatever it found: the
report says it, and so does the index of the run. Nothing here judges a
result, and no path outside the output folder is written.

Usage
-----
  pipeline_checks.py --outdir RESULTS --inputs-table assets/report_inputs.tsv \\
      --versions software_versions.tsv --cases cases.tsv --out-dir DIR [--wait 600]

cases.tsv: case, panel, state (the conditions of the run for this case, joined
by spaces, as parameter:NAME=on|off and panel:KEY=yes|no), one row per case.
"""

import argparse
import gzip
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_inputs  # noqa: E402

__version__ = "0.1.0"

CHECK_COLUMNS = ("check", "scope", "step", "status", "reading", "files", "detail", "path")
FILE_COLUMNS = ("path", "kind", "scope", "step", "bytes", "what")
PASSED, FAILED, NOTHING, NOT_EXPECTED, LATER, NOTED = (
    "passed", "failed", "nothing written", "not expected", "written later", "noted")
STATUSES = (PASSED, FAILED, NOTED, NOTHING, NOT_EXPECTED, LATER)
CASE, RUN = "this case", "the run"
NONE = "."
COMMIT_CHECK, COMMIT_TOOL, COMMIT_FROM = "pipeline_commit", "pipeline commit", "pipeline commit read from"
STRAY_CHECK = "files_no_kind_describes"
COMMIT = re.compile(r"[0-9a-f]{7,40}")
# The steps that write after this one: it reads what every other step wrote.
AFTER = ("PIPELINE_CHECKS", "REPORT_CASE", "RUN_INDEX")
NO_KIND = "no kind"
PNG = b"\x89PNG\r\n\x1a\n"
TABLE_ENDINGS = (".tsv", ".txt.gz", ".tsv.gz")


class ChecksError(Exception):
    pass


def listing(outdir) -> dict:
    """{path under the output folder: bytes}. A link is followed."""
    found = {}
    for folder, folders, names in os.walk(outdir, followlinks=True):
        folders.sort()
        for name in names:
            path = os.path.join(folder, name)
            try:
                found[os.path.relpath(path, outdir).replace(os.sep, "/")] = os.path.getsize(path)
            except OSError:
                continue            # written over while it was looked at: the next look sees it
    return found


def read_state(text, where) -> tuple:
    """({parameter: on or not}, {panel key: named or not}) of the state cell of a case."""
    parameters, panel = {}, {}
    for item in text.split():
        found = re.fullmatch(r"(parameter|panel):([A-Za-z][A-Za-z0-9_]*)=(on|off|yes|no)", item)
        if not found or (found.group(1) == "parameter") != (found.group(3) in ("on", "off")):
            raise ChecksError(f"{where}: a condition is not read: {item!r}")
        held = parameters if found.group(1) == "parameter" else panel
        held[found.group(2)] = found.group(3) in ("on", "yes")
    return parameters, panel


def read_cases(path) -> list:
    cases = []
    with open(path) as fh:
        for number, line in enumerate(fh, 1):
            cells = line.rstrip("\n").split("\t")
            if number == 1:
                if cells != ["case", "panel", "state"]:
                    raise ChecksError(f"{path}: the columns are case, panel, state")
                continue
            if len(cells) != 3 or not cells[0] or not cells[1]:
                raise ChecksError(f"{path}, line {number}: case, panel, state")
            cases.append((cells[0], cells[1]) + read_state(cells[2], f"{path}, line {number}"))
    if not cases or len({c[0] for c in cases}) != len(cases):
        raise ChecksError(f"{path}: every case once, and at least one")
    return cases


def holds(conditions, parameters, panel, where):
    """The conditions that do not hold. A condition the run says nothing of is an error."""
    for what, name, _wanted in conditions:
        if name not in (panel if what == "panel" else parameters):
            raise ChecksError(f"{where}: the run does not say whether {what} {name} holds")
    return report_inputs.unmet(conditions, parameters, panel)


def reads(path) -> tuple:
    """(whether a file reads as what its ending says, what to say of it)."""
    name = path.name
    try:
        if name.endswith(".gz"):
            with gzip.open(path, "rt", errors="replace") as fh:
                first = next((ln for ln in fh if ln.strip() and not ln.startswith("##")), "")
            if not first:
                return False, "nothing inside"
            if ".vcf" in name:
                return (True, "call file with its header") if first.startswith("#CHROM") else (False, "no #CHROM line")
            return True, "opens"
        if name.endswith(".tsv"):
            rows = 0
            header = False
            with open(path, errors="replace") as fh:
                for ln in fh:
                    if ln.startswith("#") or not ln.strip():
                        continue
                    if header:
                        rows += 1
                    header = True
            return (True, f"{rows} row{'' if rows == 1 else 's'}") if header else (False, "no header line")
        if name.endswith(".json"):
            with open(path) as fh:
                json.load(fh)
            return True, "reads as JSON"
        if name.endswith(".png"):
            with open(path, "rb") as fh:
                return (True, "picture") if fh.read(8) == PNG else (False, "not a picture")
        if name.endswith(".html"):
            with open(path, errors="replace") as fh:
                return (True, "page") if fh.read(400).lstrip().startswith("<") else (False, "not a page")
        if name.endswith(".bam"):
            with gzip.open(path, "rb") as fh:
                return (True, "alignment") if fh.read(4) == b"BAM\x01" else (False, "not an alignment")
    except (OSError, EOFError, ValueError) as exc:
        return False, f"does not read ({type(exc).__name__})"
    return True, "there"


def steps_said(row) -> str:
    """The steps of a kind, in words: the keys of the panel decide which one writes it."""
    return " or ".join(report_inputs.steps_of(row))


def of_kind(row, published, case, panel) -> list:
    pattern = report_inputs.as_regex(row["path"], case if row["scope"] == "sample" else None, panel)
    return sorted(path for path in published if pattern.match(path))


def check_kind(row, outdir, published, case, panel, parameters, keys, content=True) -> dict:
    """One row of the table of checks. Without `content` a file is only looked for."""
    pattern = report_inputs.fill(row["path"], case if row["scope"] == "sample" else None, panel)
    out = {"check": row["kind"], "scope": CASE if row["scope"] == "sample" else RUN,
           "step": steps_said(row),
           "reading": NONE, "path": pattern}
    steps = report_inputs.steps_of(row)
    found = of_kind(row, published, case, panel)
    if all(step in AFTER for step in steps):
        return dict(out, status=LATER, files=NONE, detail="written by a step that runs after this check")
    if steps == [report_inputs.SELF_WRITTEN]:
        return dict(out, status=LATER, files=NONE, detail="written by Nextflow until the run has ended")
    unmet = holds(row["conditions"], parameters, keys, f"kind {row['kind']}")
    if unmet:
        said = f"the step does not run here: what it waits for does not hold ({', '.join(unmet)})"
        if found:
            said += f"; {len(found)} file(s) of this kind lie there from an earlier run"
        return dict(out, status=NOT_EXPECTED, files=str(len(found)), detail=said)
    if not found:
        if row["required"] == "yes":
            return dict(out, status=FAILED, files="0", detail="the step ran in this run and no file is there")
        return dict(out, status=NOTHING, files="0", detail="the step writes it only where it has something to write")
    folder = row["path"].endswith("/")
    if not folder and "*" not in row["path"] and len(found) != 1:
        return dict(out, status=FAILED, files=str(len(found)), detail="one file is expected")
    if not content or folder:
        return dict(out, status=PASSED, files=str(len(found)), detail="there")
    wrong, said = [], []
    for path in found:
        if published[path] == 0:
            wrong.append(f"{path.rsplit('/', 1)[-1]}: zero bytes")
            continue
        ok, words = reads(Path(outdir) / path)
        (said if ok else wrong).append(words if ok else f"{path.rsplit('/', 1)[-1]}: {words}")
    if wrong:
        return dict(out, status=FAILED, files=str(len(found)),
                    detail="; ".join(wrong[:3]) + (f"; and {len(wrong) - 3} more" if len(wrong) > 3 else ""))
    return dict(out, status=PASSED, files=str(len(found)),
                detail=said[0] if len(set(said)) == 1 else "every file reads")


def commit_row(versions) -> dict:
    """The check of the commit of the pipeline, from the versions table."""
    said = {}
    with open(versions) as fh:
        header = None
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            cells = line.rstrip("\n").split("\t")
            if header is None:
                header = cells
                continue
            row = dict(zip(header, cells))
            said.setdefault(row.get("tool"), row.get("version"))
    commit, source = said.get(COMMIT_TOOL) or "", said.get(COMMIT_FROM) or NONE
    found = bool(COMMIT.fullmatch(commit))
    return {"check": COMMIT_CHECK, "scope": RUN, "step": "COLLECT_VERSIONS", "status": PASSED if found else FAILED,
            "reading": NONE, "files": NONE, "path": NONE,
            "detail": f"commit {commit}, read from: {source}" if found
            else f"the commit of the pipeline was not found ({source}): what this run was made with is not known"}


def missing_now(kinds, cases, outdir, published) -> int:
    n = 0
    for case, panel, parameters, keys in cases:
        for row in kinds:
            n += check_kind(row, outdir, published, case, panel, parameters, keys, content=False)["status"] == FAILED
    return n


def files_of(kinds, published, case, panel) -> list:
    """The rows of the list of files of one case."""
    # A kind that names files stands before one that names a folder with all it
    # holds; of two that name files, the one with the longer fixed path.
    ranked = sorted(kinds, key=lambda r: (r["path"].endswith("/"), -len(r["path"].replace("*", ""))))
    patterns = [(row, report_inputs.as_regex(row["path"], case if row["scope"] == "sample" else None, panel))
                for row in ranked]
    own = f"report/{case}/"
    rows = []
    for path in sorted(published):
        if path.startswith(own):
            continue
        row = next((r for r, pattern in patterns if pattern.match(path)), None)
        if row is None:
            if not re.search(rf"(^|/|_){re.escape(case)}(?=[/._]|$)", path):
                continue            # of another case, or of none
            rows.append({"path": path, "kind": NO_KIND, "scope": CASE, "step": "not stated", "bytes": published[path],
                         "what": "no kind of the table of files describes this path"})
            continue
        moving = report_inputs.steps_of(row) == [report_inputs.SELF_WRITTEN] \
            or all(step in AFTER for step in report_inputs.steps_of(row))
        rows.append({"path": path, "kind": row["kind"], "scope": CASE if row["scope"] == "sample" else RUN,
                     "step": steps_said(row), "bytes": NONE if moving else published[path], "what": row["what"]})
    for row in kinds:
        # The files written after this list are in it by their place.
        filled = report_inputs.fill(row["path"], case if row["scope"] == "sample" else None, panel)
        if all(step in AFTER for step in report_inputs.steps_of(row)) and "*" not in filled \
                and not any(r["path"] == filled for r in rows):
            rows.append({"path": filled, "kind": row["kind"], "scope": CASE if row["scope"] == "sample" else RUN,
                         "step": steps_said(row), "bytes": NONE, "what": row["what"] + "; written after this list"})
    return sorted(rows, key=lambda r: (r["scope"] != CASE, r["path"]))


def stray_row(files) -> dict:
    """The row on the files of a case that no kind of the table describes."""
    stray = [f["path"] for f in files if f["kind"] == NO_KIND]
    return {"check": STRAY_CHECK, "scope": CASE, "step": "not applicable", "status": NOTED if stray else PASSED,
            "reading": NONE, "files": str(len(stray)), "path": NONE,
            "detail": f"{len(stray)} file(s) that no kind of the table describes, left by an earlier version of the "
                      f"pipeline or by a step whose kind the table lacks (first: {stray[0]})" if stray
            else "every file of the case is of a kind of the table"}


def write(path, columns, rows, notes) -> None:
    with open(path, "w") as out:
        for note in notes:
            out.write(f"# {note}\n")
        out.write("\t".join(columns) + "\n")
        for row in rows:
            cells = [" ".join(str(row[c]).split()) for c in columns]
            if "" in cells:
                raise ChecksError(f"{path}: an empty cell in the row of {cells[0]}")
            out.write("\t".join(cells) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--outdir", required=True, type=Path, help="the output folder of the run")
    ap.add_argument("--inputs-table", required=True, type=Path)
    ap.add_argument("--versions", required=True, type=Path)
    ap.add_argument("--cases", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--wait", type=float, default=600, help="seconds to wait at most for what is still being published")
    ap.add_argument("--pause", type=float, default=5, help="seconds between two looks")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        kinds = report_inputs.load(args.inputs_table)
        cases = read_cases(args.cases)
        if not args.outdir.is_dir():
            raise ChecksError(f"no output folder: {args.outdir}")
        started, before = time.monotonic(), None
        while True:
            published = listing(args.outdir)
            still = missing_now(kinds, cases, args.outdir, published)
            if (still == 0 and published == before) or time.monotonic() - started >= args.wait:
                break
            before = published
            time.sleep(args.pause)
        waited = time.monotonic() - started
        commit = commit_row(args.versions)
        tables = {case: [dict(commit)] + [check_kind(row, args.outdir, published, case, panel, parameters, keys)
                                          for row in kinds]
                  for case, panel, parameters, keys in cases}
        files_by_case = {case: files_of(kinds, published, case, panel) for case, panel, _p, _k in cases}
        for case in tables:
            tables[case].append(stray_row(files_by_case[case]))
        failing = {}
        for rows in tables.values():
            for row in rows:
                failing[row["check"]] = failing.get(row["check"], 0) + (row["status"] == FAILED)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for case, panel, _parameters, _keys in cases:
            for row in tables[case]:
                if row["status"] == FAILED:
                    n = failing[row["check"]]
                    row["reading"] = "the run" if row["scope"] == RUN else "every case of the run" \
                        if n == len(cases) and n > 1 else f"{n} of {len(cases)} case(s) of the run"
            count = {status: sum(row["status"] == status for row in tables[case])
                     for status in STATUSES}
            said = "; ".join(f"{status} {n}" for status, n in count.items())
            write(args.out_dir / f"{case}.pipeline_checks.tsv", CHECK_COLUMNS, tables[case], [
                f"pipeline_checks.py {__version__}; {len(kinds)} kinds of file of {args.inputs_table.name} and the "
                f"commit of the pipeline; {said}",
                "a check says that a file is there and reads, not that what it holds is right"])
            files = files_by_case[case]
            write(args.out_dir / f"{case}.published_files.tsv", FILE_COLUMNS, files, [
                f"pipeline_checks.py {__version__}; the files of the case and of the run under the output folder; "
                f"'.' in bytes: the file is written, or written on, after this list"])
            sys.stderr.write(f"pipeline_checks.py: {said}; {len(files)} files listed\n")
        sys.stderr.write(f"pipeline_checks.py: looked for {waited:.0f} s; {len(published)} files under the output "
                         f"folder\n")
    except (ChecksError, OSError, ValueError) as exc:
        sys.stderr.write(f"pipeline_checks.py: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
