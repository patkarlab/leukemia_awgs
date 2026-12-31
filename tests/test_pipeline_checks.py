#!/usr/bin/env python3
"""
test_pipeline_checks.py

The three steps that say what a run published and what its sample sheet
states: bin/pipeline_checks.py, bin/sample_sheet_row.py and bin/run_index.py.
Every folder, name and value here is made up.

What a run published (pipeline_checks.py)
-----------------------------------------
   1. files that are there and read          passed, with what each reads as
   2. a file that is missing, of zero        failed; the reading says whether
      bytes, or not what its ending says     it is of one case, of every case
                                             or of the run
   3. a step that did not run, a file a      not expected, naming the
      step writes only now and then, a       condition; nothing written;
      step that runs later                   written later; none is a failure
   4. the commit of the pipeline             passed with the commit; failed
                                             where the versions table has none
   5. the list of the files                  every file of the case and of the
                                             run once, none of another case; a
                                             file no kind describes is in it
                                             and is noted
   6. a file that is published late          waited for
   7. what the step cannot read              an error, and no table
The row of the sample sheet (sample_sheet_row.py)
-------------------------------------------------
   8. every column of the table is a line    stated, or "not stated"
   9. a value from the environment           in the table, and in no message
  10. an unknown column, a column twice, a   an error
      variable that is not set
  11. the columns of the pipeline's table    are columns the sheet has, and the
                                             paths of the server are not there
The page of the run (run_index.py)
----------------------------------
  12. one line per case with its link        in order; passed, or failed with
                                             the names of the checks
  13. it holds links only                    no word of a finding, nothing
                                             from the internet, names escaped
  14. a case without its checks              an error
The pipeline
------------
  15. the order of the steps                 the versions table, the checks,
                                             the report, the page of the run
"""

import gzip
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
PASSES, FAILURES = 0, []
KINDS = """kind\tscope\tpath\tstep\texpected\trequired\tuse\ttabs\twhat
depth\tsample\tqc/{id}/{id}.depth.tsv\tSTEP_A\talways\tyes\ttable\tone\tthe depth
picture\tsample\tqc/{id}/{id}.png\tSTEP_A\talways\tyes\tpicture\tone\ta picture
record\tsample\tqc/{id}/{id}.record.json\tSTEP_A|STEP_B\tnot skip_record\tyes\tfacts\tone\ta record
calls\tsample\tcalls/{id}/{id}.vcf.gz\tSTEP_C\tpanel calls_rules\tyes\tlisted\tfiles\tthe calls
extra\tsample\tqc/{id}/{id}.extra*.tsv\tSTEP_D\talways\tno\ttable\tone\twritten now and then
versions\trun\tinfo/versions.tsv\tSTEP_V\talways\tyes\ttable\tone\tthe versions
trace\trun\tinfo/trace.txt\tNextflow\talways\tyes\tlisted\tfiles\tthe trace
report\tsample\treport/{id}/\tREPORT_CASE\talways\tyes\tlisted\tfiles\tthe report
index\trun\treport/index.html\tRUN_INDEX\talways\tyes\tlisted\tfiles\tthe page of the run
"""
STATE = "parameter:skip_record=off panel:calls_rules=yes"
COMMIT = "0123456789abcdef0123456789abcdef01234567"


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def run(script, *arguments, env=None):
    return subprocess.run([sys.executable, str(BIN / script), *map(str, arguments)], capture_output=True, text=True,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **(env or {})))


def rows_of(path):
    lines = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    return [dict(zip(lines[0], cells)) for cells in lines[1:]]


def make_run(folder, cases=("CASE_A", "CASE_B")):
    """An output folder in which every file is there."""
    out = folder / "out"
    for case in cases:
        (out / "qc" / case).mkdir(parents=True)
        (out / "calls" / case).mkdir(parents=True)
        (out / "qc" / case / f"{case}.depth.tsv").write_text("# a note\nregion\tdepth\nr1\t30\nr2\t31\n")
        (out / "qc" / case / f"{case}.png").write_bytes(b"\x89PNG\r\n\x1a\nmade up")
        (out / "qc" / case / f"{case}.record.json").write_text('{"made": "up"}')
        with gzip.open(out / "calls" / case / f"{case}.vcf.gz", "wt") as fh:
            fh.write("##fileformat=VCFv4.2\n#CHROM\tPOS\n")
    (out / "info").mkdir()
    (out / "info" / "versions.tsv").write_text(
        f"step\tstep_path\ttool\tversion\npipeline\tpipeline\tpipeline commit\t{COMMIT}\n"
        "pipeline\tpipeline\tpipeline commit read from\tgit\n")
    return out


def checked(folder, out, cases=("CASE_A", "CASE_B"), state=STATE, wait=0, versions=None):
    (folder / "kinds.tsv").write_text(KINDS)
    (folder / "cases.tsv").write_text("case\tpanel\tstate\n" + "".join(f"{c}\tPANEL\t{state}\n" for c in cases))
    said = folder / f"said_{len(list(folder.glob('said_*')))}"
    done = run("pipeline_checks.py", "--outdir", out, "--inputs-table", folder / "kinds.tsv", "--versions",
               versions or out / "info" / "versions.tsv", "--cases", folder / "cases.tsv", "--out-dir", said,
               "--wait", wait, "--pause", 0.2)
    if done.returncode:
        return done, {}, {}
    return (done, {c: {r["check"]: r for r in rows_of(said / f"{c}.pipeline_checks.tsv")} for c in cases},
            {c: rows_of(said / f"{c}.published_files.tsv") for c in cases})


def published_checks():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        out = make_run(folder)
        done, said, files = checked(folder, out)
        a = said.get("CASE_A", {})
        check("1 a full run: every file that is expected passes",
              done.returncode == 0 and {a[k]["status"] for k in ("depth", "picture", "record", "calls", "versions")}
              == {"passed"}, done.stderr)
        check("1 what each reads as is said", a and "2 rows" in a["depth"]["detail"] and a["picture"]["detail"] == "picture"
              and a["record"]["detail"] == "reads as JSON" and "header" in a["calls"]["detail"], a)
        check("1 the steps of a kind are in words", a and a["record"]["step"] == "STEP_A or STEP_B")
        check("3 what is written now and then, and what is written later, is no failure",
              a and a["extra"]["status"] == "nothing written" and a["trace"]["status"] == "written later"
              and a["report"]["status"] == "written later" and a["index"]["status"] == "written later")
        check("4 the commit is found", a and a["pipeline_commit"]["status"] == "passed"
              and COMMIT in a["pipeline_commit"]["detail"])
        paths = [f["path"] for f in files.get("CASE_A", [])]
        check("5 the list holds each file that belongs to it or to the run once, and none of another sample",
              sorted(paths) == sorted(["qc/CASE_A/CASE_A.depth.tsv", "qc/CASE_A/CASE_A.png",
                                       "qc/CASE_A/CASE_A.record.json", "calls/CASE_A/CASE_A.vcf.gz",
                                       "info/versions.tsv", "report/CASE_A/", "report/index.html"]), paths)
        sizes = {f["path"]: f["bytes"] for f in files.get("CASE_A", [])}
        check("5 a file written after the list has no size", sizes.get("report/index.html") == "."
              and sizes.get("qc/CASE_A/CASE_A.depth.tsv") == str((out / "qc/CASE_A/CASE_A.depth.tsv").stat().st_size))

        # what is wrong with one case
        (out / "qc" / "CASE_A" / "CASE_A.depth.tsv").unlink()
        (out / "qc" / "CASE_A" / "CASE_A.png").write_bytes(b"")
        (out / "qc" / "CASE_A" / "CASE_A.record.json").write_text("{not")
        (out / "calls" / "CASE_A" / "CASE_A.old.tsv").write_text("a\n")
        done, said, files = checked(folder, out)
        a, b = said["CASE_A"], said["CASE_B"]
        check("2 a missing file, one of zero bytes and one that does not read fail",
              [a[k]["status"] for k in ("depth", "picture", "record")] == ["failed"] * 3 and
              "no file is there" in a["depth"]["detail"] and "zero bytes" in a["picture"]["detail"] and
              "does not read" in a["record"]["detail"], a)
        check("2 the failure is counted for one sample, and the second one passes",
              a["depth"]["reading"] == "1 of 2 case(s) of the run" and b["depth"]["status"] == "passed")
        check("2 the step ends with success: the report says what failed", done.returncode == 0)
        check("5 a file no kind describes is listed and noted",
              a["files_no_kind_describes"]["status"] == "noted" and b["files_no_kind_describes"]["status"] == "passed"
              and [f["kind"] for f in files["CASE_A"] if f["path"] == "calls/CASE_A/CASE_A.old.tsv"] == ["no kind"])
        (out / "qc" / "CASE_B" / "CASE_B.depth.tsv").unlink()
        _done, said, _files = checked(folder, out)
        check("2 a failure in every case says so", said["CASE_B"]["depth"]["reading"] == "every case of the run")

        # conditions that do not hold
        _done, said, _files = checked(folder, out, state="parameter:skip_record=on panel:calls_rules=no")
        a = said["CASE_A"]
        check("3 a step that does not run: not expected, with the condition",
              a["record"]["status"] == "not expected" and "skip_record" in a["record"]["detail"]
              and a["calls"]["status"] == "not expected" and "calls_rules" in a["calls"]["detail"], a["record"])
        check("3 a file left from an earlier run is said", "earlier run" in a["calls"]["detail"])

        # no commit
        (folder / "none.tsv").write_text("step\tstep_path\ttool\tversion\n"
                                         "pipeline\tpipeline\tpipeline commit\tnot found\n")
        _done, said, _files = checked(folder, out, versions=folder / "none.tsv")
        a = said["CASE_A"]["pipeline_commit"]
        check("4 a run whose commit is not found fails the checks",
              a["status"] == "failed" and a["reading"] == "the run" and "not found" in a["detail"], a)

        # a file that arrives late
        late = out / "qc" / "CASE_B" / "CASE_B.depth.tsv"
        (out / "qc" / "CASE_A" / "CASE_A.depth.tsv").write_text("region\n")
        (out / "qc" / "CASE_A" / "CASE_A.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (out / "qc" / "CASE_A" / "CASE_A.record.json").write_text("{}")
        writer = threading.Thread(target=lambda: (time.sleep(1.2), late.write_text("region\tdepth\n")))
        writer.start()
        started = time.monotonic()
        _done, said, _files = checked(folder, out, wait=20)
        writer.join()
        check("6 a file that is published late is waited for, and no longer",
              said["CASE_B"]["depth"]["status"] == "passed" and time.monotonic() - started < 15)

        done, _said, _files = checked(folder, out, state="parameter:skip_record=off")
        check("7 a condition the run says nothing of is an error",
              done.returncode == 1 and "calls_rules" in done.stderr, done.stderr)
        done, _said, _files = checked(folder, folder / "absent", versions=folder / "none.tsv")
        check("7 no output folder is an error", done.returncode == 1 and "no output folder" in done.stderr, done.stderr)


def sample_sheet():
    table = REPO / "assets" / "sample_sheet_columns.tsv"
    names = [r["column"] for r in rows_of(table)]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "row.tsv"
        done = run("sample_sheet_row.py", "--case", "CASE_A", "--columns", table, "--value", "panel=PANEL",
                   "--value", "notes=", "--stated-env", "age_years=MADE_UP_AGE", "--stated-env",
                   "blast_percent=MADE_UP_SHARE", "--out", out, env={"MADE_UP_AGE": "987", "MADE_UP_SHARE": "."})
        rows = {r["column"]: r for r in rows_of(out)} if done.returncode == 0 else {}
        always = [r["column"] for r in rows_of(table) if r["shown"] == "always"]
        check("8 every column is a line, in the order of the table, but those shown only when stated",
              [*rows] == always and 0 < len(always) < len(names), done.stderr)
        check("8 stated, or not stated", rows and rows["panel"]["value"] == "PANEL"
              and rows["notes"]["value"] == rows["sex"]["value"] == rows["blast_percent"]["value"] == "not stated")
        check("9 a value of the environment is in the table and in no message",
              rows and rows["age_years"]["value"] == "987" and "987" not in done.stderr + done.stdout, done.stderr)
        for what, arguments in (("an unknown column", ["--value", "made_up=1"]),
                                ("a column twice", ["--value", "panel=1", "--value", "panel=2"]),
                                ("a column by both ways", ["--value", "sex=1", "--stated-env", "sex=PATH"]),
                                ("a variable that is not set", ["--stated-env", "sex=MADE_UP_NOT_SET"])):
            done = run("sample_sheet_row.py", "--case", "C", "--columns", table, *arguments, "--out", out)
            check(f"10 {what} is an error", done.returncode == 1 and "sample_sheet_row.py:" in done.stderr)
    sheet = (REPO / "subworkflows" / "local" / "prepare_input.nf").read_text()
    check("11 the columns are read from the sheet by the pipeline",
          all(re.search(rf"\b{name}\b", sheet) for name in names), [n for n in names if n not in sheet])
    check("11 no path of the server is among them", not {"minknow_bam", "minknow_report"} & set(names))
    module = (REPO / "modules" / "local" / "sample_sheet_row.nf").read_text()
    check("11 a stated value reaches the step through its environment",
          module.count("env(") >= 2 and "--stated-env" in module and "--value blast" not in module)


def run_page():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        out = make_run(folder)
        (out / "qc" / "CASE_B" / "CASE_B.png").unlink()
        checked(folder, out)
        said = folder / "said_0"
        (said / "CASE_A.report_check.txt").write_text("check_report: passed: made up\n")
        (said / "CASE_B.report_check.txt").write_text("FAIL  made up\ncheck_report: failed: 1 problem\n")
        page = folder / "index.html"
        arguments = ["--case", "CASE_B=PANEL", "--case", "CASE_A=P<1>", "--checks", *sorted(said.iterdir()),
                     "--versions", out / "info" / "versions.tsv", "--out", page]
        done = run("run_index.py", *arguments)
        text = page.read_text() if page.exists() else ""
        lines = re.findall(r'<tr data-case="([^"]+)">(.*?)</tr>', text)
        check("12 one line per case, in order, with its link",
              [n for n, _t in lines] == ["CASE_A", "CASE_B"]
              and all(f'href="{n}/index.html"' in t for n, t in lines), done.stderr)
        check("12 passed; failed with the name of the check",
              len(lines) == 2 and lines[0][1].count('class="passed"') == 2 and lines[1][1].count('class="failed"') == 2
              and "failed: picture" in lines[1][1], lines)
        check("12 the commit of the run is named", COMMIT in text)
        check("13 nothing is loaded and every name is escaped",
              text and "http" not in text and "<script" not in text and "P&lt;1&gt;" in text)
        cells = [re.findall(r"<td", t) for _n, t in lines]
        check("13 a line holds the case, its panel, its link and two checks: no finding",
              all(len(c) == 5 for c in cells))
        done = run("run_index.py", "--case", "CASE_C=PANEL", "--checks", *sorted(said.iterdir()), "--versions",
                   out / "info" / "versions.tsv", "--out", page)
        check("14 a case without its checks is an error", done.returncode == 1 and "CASE_C" in done.stderr)


def pipeline():
    flow = (REPO / "workflows" / "al_awgs.nf").read_text()
    flow = "\n".join(ln for ln in flow.splitlines() if not ln.strip().startswith("//"))
    at = [flow.find(f"        {name}(") if flow.find(f"        {name}(") >= 0 else flow.find(f"    {name}(")
          for name in ("COLLECT_VERSIONS", "PIPELINE_CHECKS", "REPORT_CASE", "RUN_INDEX")]
    check("15 the versions table, the checks, the report, the page of the run", -1 not in at and at == sorted(at), at)
    called = flow[at[1]:].split("\n        )", 1)[0] if at[1] >= 0 else ""
    check("15 the checks wait for the versions table", "COLLECT_VERSIONS.out.table" in called, called[:300])
    called = flow[at[3]:].split("\n        )", 1)[0] if at[3] >= 0 else ""
    check("15 the page of the run waits for the reports", "REPORT_CASE.out.check" in called, called[:300])
    module = (REPO / "modules" / "local" / "pipeline_checks.nf").read_text()
    check("15 the checks are made anew in every run", re.search(r"^\s*cache\s+false\s*$", module, re.M) is not None)


def main():
    for part in (published_checks, sample_sheet, run_page, pipeline):
        part()
    print(f"test_pipeline_checks: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
