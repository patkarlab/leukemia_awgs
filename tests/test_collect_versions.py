#!/usr/bin/env python3
"""
test_collect_versions.py

Tests the table of the versions a run was made with
(bin/collect_versions.py, modules/local/collect_versions.nf,
versions_table_v1): every step sends its versions.yml to the topic
'versions', and one step joins them into pipeline_info/software_versions.tsv.

Every step, tool and version here is made up.

Reading the files
-----------------
  1. a step with two tools                          two rows, the step by its
                                                    own name and with its
                                                    workflows
  2. the same file twice, and two steps out of      each row once, in the
     order                                          order of step and tool
  3. a step that ran as a stub                      tool "stub run", version
                                                    "not applicable"
  4. a tool that reported nothing                   "not stated"
  5. a value with a colon; a tool with colons       kept whole
  6. a step that reports two things for one tool    both rows
  7. text beside a step's name                      tool "note"
  8. rows for the pipeline itself (--also, and      first, step "pipeline"
     --also-file with one row per line)
  9. a tool before any step; a line that is not     the script stops
     tool: version; --also without =; no step
 10. the table                                      no empty cell
The pipeline
------------
 11. every step of modules/local                    sends versions.yml to the
                                                    topic
 12. the step that reads the topic                  does not send to it
 13. the workflow                                   joins the topic by text,
                                                    each text once, sorted
 14. the table is published with the run's records  and written again on a
                                                    resumed run
 15. the manifest                                   asks for a Nextflow that
                                                    has topics

Usage
-----
    python3 tests/test_collect_versions.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
AFTER_THE_TABLE = ("PIPELINE_CHECKS", "REPORT_CASE", "RUN_INDEX")
SCRIPT = REPO / "bin" / "collect_versions.py"
CELLS = REPO / "bin" / "check_table_cells.py"
sys.path.insert(0, str(REPO / "bin"))
import collect_versions as cv  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


ONE = ('"FLOW:PART:STEP_B":\n'
       '    program: 1.2.3\n'
       '    script.py: 0.4.0\n')
TWO = ('"FLOW:STEP_A":\n'
       '    program: 2.0\n')


def run(text, *more, name="versions.yml"):
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / name, Path(tmp) / "table.tsv"
        src.write_text(text)
        res = subprocess.run([sys.executable, str(SCRIPT), "--versions",
                              str(src), "--output", str(out), *more],
                             capture_output=True, text=True)
        rows, cells_ok = [], None
        if res.returncode == 0 and out.exists():
            with open(out, newline="") as fh:
                rows = [tuple(r) for r in csv.reader(fh, delimiter="\t")]
            cells_ok = subprocess.run(
                [sys.executable, str(CELLS), "--table", str(out)],
                capture_output=True, text=True).returncode == 0
        return res, rows, cells_ok


def main() -> int:
    print("Reading the files")
    res, rows, cells_ok = run(ONE)
    check("a step with two tools: the header and two rows, the step by its "
          "own name and with its workflows",
          rows == [tuple(cv.COLUMNS),
                   ("STEP_B", "FLOW:PART:STEP_B", "program", "1.2.3"),
                   ("STEP_B", "FLOW:PART:STEP_B", "script.py", "0.4.0")],
          f"{rows} {res.stderr[-200:]}")
    res, rows, _ = run(ONE + TWO + ONE)
    check("the same file twice and two steps out of order: each row once, "
          "in the order of step and tool",
          [r[0] + "/" + r[2] for r in rows[1:]]
          == ["STEP_A/program", "STEP_B/program", "STEP_B/script.py"], str(rows))
    res, rows, _ = run('"FLOW:PART:STEP_C": stub\n' + TWO)
    check("a step that ran as a stub: tool 'stub run', version 'not "
          "applicable', and the log counts it",
          ("STEP_C", "FLOW:PART:STEP_C", "stub run", "not applicable") in rows
          and "1 ran as a stub" in res.stderr, f"{rows} {res.stderr[-200:]}")
    res, rows, _ = run('"FLOW:STEP_D":\n    quiet:\n    quoted: "3.1"\n')
    check("a tool that reported nothing reads 'not stated'; quotes around "
          "a version are dropped",
          rows[1:] == [("STEP_D", "FLOW:STEP_D", "quiet", "not stated"),
                       ("STEP_D", "FLOW:STEP_D", "quoted", "3.1")], str(rows))
    res, rows, _ = run('"FLOW:STEP_E":\n'
                       '    state: not applied (table X: none)\n'
                       '    group::tool: 1.0\n')
    check("a value with a colon and a tool with colons are kept whole",
          rows[1:] == [("STEP_E", "FLOW:STEP_E", "group::tool", "1.0"),
                       ("STEP_E", "FLOW:STEP_E", "state",
                        "not applied (table X: none)")], str(rows))
    res, rows, _ = run('"FLOW:STEP_F":\n    state: applied\n'
                       '"FLOW:STEP_F":\n    state: not applied\n')
    check("a step that reports two things for one tool keeps both rows",
          [r[3] for r in rows[1:]] == ["applied", "not applied"], str(rows))
    res, rows, _ = run('"FLOW:STEP_G": made up remark\n' + TWO)
    check("text beside a step's name is a row with tool 'note'",
          ("STEP_G", "FLOW:STEP_G", "note", "made up remark") in rows, str(rows))
    res, rows, _ = run('STEP_H:\n    program: 1\n')
    check("a step written without quotes is read too",
          rows[1:] == [("STEP_H", "STEP_H", "program", "1")], str(rows))
    res, rows, cells_ok = run(TWO, "--also", "Runner=9.9", "--also",
                              "pipeline commit=", "--also", "aaa pipeline=0.0.1")
    check("rows for the pipeline itself come first, step 'pipeline', and a "
          "value that is empty reads 'not stated'",
          rows[1:4] == [("pipeline", "pipeline", "aaa pipeline", "0.0.1"),
                        ("pipeline", "pipeline", "pipeline commit", "not stated"),
                        ("pipeline", "pipeline", "Runner", "9.9")]
          and rows[4] == ("STEP_A", "FLOW:STEP_A", "program", "2.0"), str(rows))
    check("the table has no empty cell", cells_ok is True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "v.yml").write_text(TWO)
        (tmp / "also.txt").write_text("from a file=1 (a: b)\n\nsecond line=2\n")
        res = subprocess.run([sys.executable, str(SCRIPT), "--versions",
                              str(tmp / "v.yml"), "--output", str(tmp / "t.tsv"),
                              "--also", "Runner=9.9", "--also-file",
                              str(tmp / "also.txt")],
                             capture_output=True, text=True)
        with open(tmp / "t.tsv") as fh:
            got = [tuple(r) for r in csv.reader(fh, delimiter="\t")]
        check("--also-file: one row for the pipeline per line of the file, "
              "beside the rows of --also",
              res.returncode == 0
              and got[1:4] == [("pipeline", "pipeline", "from a file", "1 (a: b)"),
                               ("pipeline", "pipeline", "Runner", "9.9"),
                               ("pipeline", "pipeline", "second line", "2")],
              f"{res.stderr[-200:]} {got[:5]}")
        res = subprocess.run([sys.executable, str(SCRIPT), "--versions",
                              str(tmp / "v.yml"), "--output", str(tmp / "u.tsv"),
                              "--also-file", str(tmp / "absent.txt")],
                             capture_output=True, text=True)
        check("--also-file that is not there: the script stops and writes "
              "no table",
              res.returncode != 0 and not (tmp / "u.tsv").exists()
              and "collect_versions:" in res.stderr, res.stderr[-200:])

    bad = {
        "a tool before any step": ("    program: 1\n", ()),
        "a line that is not 'tool: version'": ('"FLOW:STEP_A":\n    program 1\n', ()),
        "--also without =": (TWO, ("--also", "Runner 9.9")),
        "no step at all": ("\n# nothing\n", ()),
    }
    for what, (text, more) in bad.items():
        res, rows, _ = run(text, *more)
        check(f"{what}: the script stops and writes no table",
              res.returncode != 0 and not rows and "collect_versions:" in res.stderr,
              f"{res.returncode} {res.stderr[-200:]}")
    with tempfile.TemporaryDirectory() as tmp:
        res = subprocess.run([sys.executable, str(SCRIPT), "--versions",
                              str(Path(tmp) / "absent.yml"), "--output",
                              str(Path(tmp) / "t.tsv")],
                             capture_output=True, text=True)
    check("a file that is not there: the script stops",
          res.returncode != 0 and "not found" in res.stderr, res.stderr[-200:])

    print("The pipeline")
    line = re.compile(r'^\s*path\s+"versions\.yml"\s*,\s*emit:\s*versions(.*)$', re.M)
    process = re.compile(r"^process\s+(\w+)\s*\{", re.M)
    # The table is written once every step that sends to the topic has ended.
    # A step that waits for the table and sent to the topic would wait for
    # itself: these write their versions beside their results only.
    missing, silent, n_steps = [], [], 0
    for path in sorted((REPO / "modules" / "local").glob("*.nf")):
        text = path.read_text()
        names, tails = process.findall(text), line.findall(text)
        if len(names) != len(tails):
            missing.append(f"{path.name}: {len(names)} step(s), {len(tails)} "
                           f"versions line(s)")
            continue
        for name, tail in zip(names, tails):
            if name == "COLLECT_VERSIONS":
                continue
            n_steps += 1
            if (tail.strip() == ", topic: versions") == (name in AFTER_THE_TABLE):
                silent.append(f"{path.name}: {name}")
    check("every step of modules/local writes versions.yml, one line per "
          "step", not missing, str(missing))
    check(f"every step sends it to the topic 'versions' ({n_steps} steps), but for "
          f"those that wait for the table of versions",
          n_steps > 50 and not silent, str(silent))
    module = (REPO / "modules" / "local" / "collect_versions.nf").read_text()
    body = module[module.index("process COLLECT_VERSIONS"):]
    check("the step that reads the topic does not send to it",
          "topic:" not in body and 'path "versions.yml",          emit: versions' in body)
    check("its stub runs the script, so that a stub run shows that every "
          "step reaches the topic",
          body.count("collect_versions.py \\\\\n        --versions ${step_versions}") == 2
          and body.count("check_table_cells.py --table software_versions.tsv") == 2)
    check("the step reads the commit of the pipeline itself, in the script "
          "and in the stub, hands it over as a file, and is never taken "
          "from the cache",
          body.count('pipeline_commit.py read --project-dir "${projectDir}" '
                     '${stated} > pipeline_commit.txt') == 2
          and body.count("--also-file pipeline_commit.txt") == 2
          and re.search(r"^\s*cache\s+false\s*$", body, re.M) is not None)
    workflow = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("the workflow states no commit of its own",
          "pipeline commit" not in workflow and "commitId" not in workflow)
    check("the workflow joins the topic by text, each text once, sorted, "
          "and reads it in one place",
          re.search(r"COLLECT_VERSIONS\(\s*Channel\.topic\('versions'\)\s*"
                    r"\.map \{ yml -> [^}]*yml\.text[^}]*\}\s*\.unique\(\)\s*"
                    r"\.collectFile\(name: 'step_versions\.yml', sort: true\)",
                    workflow) is not None
          and workflow.count("Channel.topic(") == 1)
    others = [p.name for p in list((REPO / "subworkflows" / "local").glob("*.nf"))
              + [REPO / "main.nf"] if "topic(" in p.read_text()]
    check("no other workflow reads the topic", not others, str(others))
    config = (REPO / "conf" / "modules.config").read_text()
    check("the table is published with the run's records and written again "
          "on a resumed run",
          re.search(r"withName: COLLECT_VERSIONS \{\s*publishDir = \[ path: "
                    r"\{ \"\$\{params\.outdir\}/pipeline_info\" \}, mode: "
                    r"'copy', overwrite: true,\s*pattern: "
                    r"'software_versions\.tsv' \]", config) is not None)
    manifest = (REPO / "nextflow.config").read_text()
    found = re.search(r"nextflowVersion\s*=\s*'>=(\d+)\.(\d+)", manifest)
    check("the manifest asks for Nextflow 25.04 or later, which has topics",
          found is not None and (int(found.group(1)), int(found.group(2))) >= (25, 4),
          str(found.group(0) if found else None))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
