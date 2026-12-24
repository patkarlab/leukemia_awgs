#!/usr/bin/env python3
"""
test_constructed_case.py

Tests the constructed example of a case report that the repository carries:

  tests/constructed_case/constructed_case.zip

It is a case that no patient ever was (tools/make_report_example.py made
every base, read and row of it), kept so that the report can be opened and
shown without a patient's data.

The zip
-------
  1. it is there, and every name in it is under    no name leads out of the
     constructed_case/                             folder it is unpacked to
  2. what it holds                                 the report, what its check
                                                   said, the published files,
                                                   their kinds, the asset
                                                   tables, a note for a reader
The report in it
----------------
  3. unpacked in another folder than the one it    the pipeline's check of a
     was built in, the report passes               report, on the zip's own
                                                   asset tables
  4. what the check says there                     what it said when the
                                                   example was made
  5. the report asks no host for anything          no internet address in it
Nothing of a patient, nothing of a machine
------------------------------------------
  6. every sample cell of every table              the label of the example
  7. no accession number, in any file              packed parts of the pages
                                                   opened
  8. no path of the machine it was made on         likewise
The search itself
-----------------
  9. the search for a path finds one               as it is, packed, and
                                                   packed inside a packed part
Whether the example is of this commit
-------------------------------------
 10. the asset tables in the zip against the repository's: said, not failed.
     The example is made again at the stops of a phase, not at each commit.
"""

import base64
import gzip
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
TOP = "constructed_case"
CASE = "CONSTRUCTED_CASE"
sys.path.insert(0, str(REPO / "tools"))
import make_report_example as maker  # noqa: E402

ACCESSION = re.compile(rb"[0-9]{2}NGS[0-9]{4}")
ADDRESS = re.compile(rb"https?://")

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def packed(data):
    return b"data:application/gzip;base64," + base64.b64encode(gzip.compress(data))


def main():
    check("1 the constructed example is in the repository", ZIP.is_file(), str(ZIP))
    if not ZIP.is_file():
        print(f"FAIL  {FAILURES[0]}\n\n{PASSES} passed, {len(FAILURES)} failed")
        return 1

    with zipfile.ZipFile(ZIP) as zf:
        names = zf.namelist()
        files = {name: zf.read(name) for name in names if not name.endswith("/")}
    outside = [n for n in names if not n.startswith(TOP + "/") or ".." in n.split("/")
               or n.startswith("/")]
    check("1 every name in the zip is under constructed_case/", outside == [], str(outside[:3]))
    check("1 the zip is small enough to keep in the repository (under 5 MB)",
          ZIP.stat().st_size < 5_000_000, str(ZIP.stat().st_size))

    def under(part):
        return sorted(n[len(TOP) + 1:] for n in files if n.startswith(f"{TOP}/{part}"))

    # ---- 2 --------------------------------------------------------------------
    check("2 a note for the reader, the kinds of the files, what the check said",
          all(f"{TOP}/{n}" in files for n in ("README.txt", "inputs.tsv", "report_check.txt")))
    check("2 the report: its page, its data, its own copy of the viewer",
          {"report/index.html", "report/data/manifest.js", "report/igv/viewer/igv.min.js",
           "report/igv/viewer/LICENSE"} <= set(under("report/")))
    # The example is made again at the stops of a phase, not at each commit: an
    # asset table added since is said under 10, not failed here.
    check("2 the asset tables its report was built from, each one of the repository's",
          {f"assets/report_{n}.tsv" for n in ("tabs", "tables", "columns", "words", "inputs", "texts")}
          <= set(under("assets/"))
          <= {f"assets/{p.name}" for p in (REPO / "assets").glob("report_*.tsv")},
          str(under("assets/")))
    tables = [n for n in under("published/") if n.endswith(".tsv")]
    check("2 the published tables and the pages as they were drawn",
          len(tables) >= 4 and any(n.endswith(".html") for n in under("published/")), str(tables))
    readme = files.get(f"{TOP}/README.txt", b"").decode()
    check("2 the note says the case is made up and how to open the report",
          "This case is made up" in readme and "report/index.html" in readme
          and "No patient" in readme)

    with tempfile.TemporaryDirectory(prefix="constructed_case_") as tmp:
        tmp = Path(tmp)
        if not outside:
            with zipfile.ZipFile(ZIP) as zf:
                zf.extractall(tmp)
        case = tmp / TOP

        # ---- 3, 4 -------------------------------------------------------------
        done = subprocess.run([sys.executable, str(REPO / "bin" / "check_report_interactive.py"),
                               "--case-report", "report", "--inputs", "inputs.tsv",
                               "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor"),
                               "--case", CASE], cwd=case, capture_output=True, text=True)
        check("3 unpacked in another folder, the report passes the pipeline's check",
              done.returncode == 0 and done.stdout.startswith("check_report: passed"),
              (done.stdout + done.stderr)[-600:])
        said = files.get(f"{TOP}/report_check.txt", b"").decode()
        check("4 the check says there what it said when the example was made",
              bool(said) and done.stdout == said, done.stdout[:200])
        check("4 and it counted rows and pages", re.search(
            r"2 table\(s\) built, 0 not run; \d+ rows equal their sources; \d+ IGV page\(s\); "
            r"no internet address", said) is not None, said[:200])

    # ---- 5 --------------------------------------------------------------------
    asking = sorted(n for n in files if n.startswith(f"{TOP}/report/") and ADDRESS.search(files[n])
                    and not n.endswith(("/igv.min.js", "/LICENSE", ".LICENSE", ".css")))
    check("5 no page and no data file of the report holds an internet address",
          asking == [], str(asking[:3]))

    # ---- 6 --------------------------------------------------------------------
    labels = set()
    for name in files:
        if name.startswith(f"{TOP}/published/") and name.endswith(".tsv"):
            lines = [ln.split("\t") for ln in files[name].decode().splitlines()
                     if not ln.startswith("#")]
            if lines and "sample" in lines[0]:
                at = lines[0].index("sample")
                labels |= {row[at] for row in lines[1:]}
    check("6 every sample cell of every published table is the label of the example",
          labels == {CASE}, str(sorted(labels)[:5]))

    # ---- 7, 8 -----------------------------------------------------------------
    numbered, placed, parts = [], [], 0
    for name, data in sorted(files.items()):
        for part in maker.unpacked_parts(data):
            parts += 1
            if ACCESSION.search(part):
                numbered.append(name)
        for path in maker.local_paths(data):
            placed.append(f"{name}: {path}")
    check("7 (the pages are opened: more parts were searched than there are files)",
          parts > len(files) + 30, f"{parts} parts of {len(files)} files")
    check("7 no accession number in any file, packed parts opened", numbered == [],
          str(sorted(set(numbered))[:3]))
    check("8 no path of the machine the example was made on", placed == [], str(placed[:3]))

    # ---- 9 --------------------------------------------------------------------
    inner = b"@PG\tCL:tool -o /home/someone/run_7/reads.bam"
    check("9 the search finds a path as it is",
          maker.local_paths(b"x /goast/place/file y") == ["/goast/place"])
    check("9 and packed", maker.local_paths(b"<a href='" + packed(inner) + b"'>") == ["/home/someone"])
    check("9 and packed inside a packed part",
          maker.local_paths(b"s = '" + packed(b'{"url": "' + packed(inner) + b'"}') + b"'")
          == ["/home/someone"])
    check("9 the name of a temporary file says nothing of a machine and is let through",
          maker.local_paths(b"samtools view -b -o /tmp/tmp27hcpnog /tmp/tmpcf6wa0dl.sam") == [])
    check("9 any other file under the temporary folder is found",
          maker.local_paths(b"/tmp/work-of-someone/x") == ["/tmp/work-of-someone"])

    # ---- 10 -------------------------------------------------------------------
    stale = sorted(p.name for p in (REPO / "assets").glob("report_*.tsv")
                   if files.get(f"{TOP}/assets/{p.name}") != p.read_bytes())
    if stale:
        print("note  the example was made with earlier asset tables than this commit's "
              f"({', '.join(stale)}); tools/make_report_example.py makes it again")
    else:
        print("note  the example was made with the asset tables of this commit")

    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
