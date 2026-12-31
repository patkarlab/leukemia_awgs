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
                                                   asset tables and its own
                                                   copies of the rules files
                                                   of the pipeline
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
                                                   packed inside a packed
                                                   part; the name of a
                                                   temporary file too
The pages
---------
 11. every IGV page of the zip is finished the     no program line in the
     way the pipeline finishes a page for a        reads it packs, soft-clipped
     report                                        bases shown, it opens at
                                                   the place a link names,
                                                   and it names its reference
Whether the example is of this commit
-------------------------------------
 10. the asset tables in the zip against the repository's: said, not failed.
     The example is made again at the stops of a phase, not at each commit.
"""

import base64
import gzip
import hashlib
import json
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
sys.path.insert(0, str(REPO / "bin"))
import evidence_rules  # noqa: E402
import small_variant_assets  # noqa: E402
import igv_page_parts  # noqa: E402
import make_report_example as maker  # noqa: E402

ACCESSION = re.compile(rb"[0-9]{2}NGS[0-9]{4}")
# The bases on each side a page opens with: the repository's rules row.
OPEN_FLANK = evidence_rules.needed(evidence_rules.load(REPO / "assets" / "al_evidence_rules.tsv"),
                                   "igv_open_flank_bp")
# The pages of the rows of the clinical table of small variants open by a
# row of their own, and lie on the made-up genome of the copy number part.
VARIANT_FLANK = small_variant_assets.Rules(maker.VARIANT_PAGE_RULES).integer(
    *maker.VARIANT_PAGE_RULE.split("/"))
ADDRESS = re.compile(rb"https?://")
DRAWN = (".png", ".jpg", ".jpeg")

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
    check("1 the zip is small enough to keep in the repository (under 6 MB)",
          ZIP.stat().st_size < 6_000_000, str(ZIP.stat().st_size))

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
          <= {f"assets/{p.name}" for pattern in ("report_*.tsv", "panel_virtual_panels.tsv") for p in (REPO / "assets").glob(pattern)},
          str(under("assets/")))
    tables = [n for n in under("published/") if n.endswith(".tsv")]
    check("2 the published tables and the pages as they were drawn",
          len(tables) >= 4 and any(n.endswith(".html") for n in under("published/")), str(tables))
    # The rules files of the pipeline the report says it was built with: the
    # columns that follow the chosen row are worked out again from them.
    text = files.get(f"{TOP}/report/data/manifest.js", b"").decode()
    manifest = json.loads(text[text.index("{"):text.rindex("}") + 1]) if "{" in text else {}
    rule_files = manifest.get("rule_files") or {}
    check("2 the rules files of the pipeline its report was built with, each under rules/",
          all(hashlib.sha256(files.get(f"{TOP}/rules/{read['file']}", b"")).hexdigest() == read["sha256"]
              for read in rule_files.values())
          and set(under("rules/")) == {f"rules/{read['file']}" for read in rule_files.values()},
          f"{sorted(rule_files)} {under('rules/')}")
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
                               "--case", CASE]
                              + [part for name, read in sorted(rule_files.items())
                                 for part in ("--rule-file", f"{name}=rules/{read['file']}")],
                              cwd=case, capture_output=True, text=True)
        check("3 unpacked in another folder, the report passes the pipeline's check",
              done.returncode == 0 and done.stdout.startswith("check_report: passed"),
              (done.stdout + done.stderr)[-600:])
        said = files.get(f"{TOP}/report_check.txt", b"").decode()
        check("4 the check says there what it said when the example was made",
              bool(said) and done.stdout == said, done.stdout[:200])
        check("4 and it counted rows and pages", re.search(
            r"[1-9]\d* table\(s\) built, 0 not run; \d+ rows equal their sources; "
            r"([1-9]\d* (events|sites|bins) drawn as their sources give them; ){3}\d+ linked page\(s\); "
            r"no internet address", said) is not None, said[:200])

    # ---- 5 --------------------------------------------------------------------
    # A drawn picture is left out: the program that drew it may write its own
    # address into the header of the file, which no browser follows. That the
    # page asks no host is seen in the browser (tests/test_report_browser.py
    # and tests/test_report_browser_tabs.py count every request).
    asking = sorted(n for n in files if n.startswith(f"{TOP}/report/") and ADDRESS.search(files[n])
                    and not n.endswith(("/igv.min.js", "/LICENSE", ".LICENSE", ".css") + DRAWN))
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
    check("9 the name of a temporary file is found too: nothing is let through",
          maker.local_paths(b"samtools view -b -o /tmp/tmp27hcpnog /tmp/tmpcf6wa0dl.sam")
          == ["/tmp/tmp27hcpnog", "/tmp/tmpcf6wa0dl.sam"])
    check("9 and any other file under the temporary folder",
          maker.local_paths(b"/tmp/work-of-someone/x") == ["/tmp/work-of-someone"])

    # ---- 11 -------------------------------------------------------------------
    pages = {name: data.decode("utf-8", "replace") for name, data in sorted(files.items())
             if name.endswith(".html") and "/igv" in name
             and b"sessionDictionary" in data}
    check("11 (the zip holds IGV pages with reads, as drawn and inside the report)",
          len([n for n in pages if n.startswith(f"{TOP}/published/")]) >= 4
          and len([n for n in pages if n.startswith(f"{TOP}/report/")]) >= 4, str(len(pages)))
    of_variants = [n for n in pages if "/variants/" in n or "/hotspots/" in n]      # both by the row of the small variants
    check("11 (among them the pages of the rows of the clinical table of small variants, as "
          "drawn and inside the report)",
          len([n for n in of_variants if n.startswith(f"{TOP}/published/igv_pages/")]) >= 2
          and len([n for n in of_variants if n.startswith(f"{TOP}/report/igv/variants/")]) >= 2
          and VARIANT_FLANK != OPEN_FLANK, str(len(of_variants)))
    lines, unclipped, unmarked, unnamed, narrow = [], [], [], [], []
    for name, text in pages.items():
        flank = VARIANT_FLANK if name in of_variants else OPEN_FLANK
        reference = maker.CN_BUILD if name in of_variants else maker.REFERENCE
        for _session, _track, header in igv_page_parts.alignment_headers(text):
            lines += [f"{name}: {line[:3]}" for line in header.split("\n")
                      if line.startswith(("@PG", "@CO"))]
        for number, session in igv_page_parts.sessions(text)[0].items():
            tracks = [t for t in session.get("tracks", []) if t.get("type") == "alignment"]
            if not tracks or not all(t.get("showSoftClips") is True for t in tracks):
                unclipped.append(f"{name} session {number}")
            found = igv_page_parts.LOCUS.match(session.get("locus", "").split(" ")[0])
            if not found or not found.group(3) \
                    or int(found.group(3)) - int(found.group(2)) < 2 * flank:
                narrow.append(f"{name} session {number}: {session.get('locus')}")
        if igv_page_parts.OPEN_AT_MARK not in text or f"var flank = {flank};" not in text:
            unmarked.append(name)
        if f"[{reference}]" not in text:
            unnamed.append(name)
    check("11 no program line and no comment line in the header of any packed reads",
          lines == [], str(lines[:3]))
    check("11 every alignment track shows the soft-clipped bases", unclipped == [],
          str(unclipped[:3]))
    check("11 every session opens with the bases of its row of the repository's rules table on "
          "each side: the pages of small variants by their own row",
          narrow == [], str(narrow[:3]))
    check("11 every page opens at the place a link names, with the same number of bases",
          unmarked == [], str(unmarked[:3]))
    check("11 every page names its reference", unnamed == [], str(unnamed[:3]))

    # ---- 12 -------------------------------------------------------------------
    # The duplication tables are as the pipeline publishes them: completed
    # by the step that writes the default view and counts the other samples.
    import duplication_evidence
    dup_rows, bare = [], []
    for name in sorted(files):
        if "/focal_dup/" in name and name.endswith("_dup.tsv"):
            lines = [ln.split("\t") for ln in files[name].decode().splitlines()]
            if lines[0][-len(duplication_evidence.COLUMNS):] != duplication_evidence.COLUMNS:
                bare.append(name)
            dup_rows += [dict(zip(lines[0], row)) for row in lines[1:]]
    check("12 every table of the duplication callers has the columns of the default view and "
          "of the other samples", bool(dup_rows) and bare == [], str(bare))
    in_view = [r for r in dup_rows if r.get("default_view") == "yes"]
    check("12 the default view: the rows inside the gene they are named for, with the reads of "
          "the rules row, over coding exon sequence, and no other",
          bool(in_view) and all(
              (r.get("default_view") == "yes")
              == (r["inside_named_gene"] == "yes"
                  and r.get("exon_overlap") == "yes"
                  and int(r.get("support_reads") or r.get("split_read_support"))
                  >= evidence_rules.load(REPO / "assets" / "al_evidence_rules.tsv")["min_molecules"])
              for r in dup_rows))
    check("12 the grade of the caller is not what puts a row there: a row of low grade is in "
          "the view, a row of high grade outside its gene is not, a row inside its gene with "
          "too few reads is not",
          any(r["confidence"] != "high" for r in in_view)
          and any(r["confidence"] == "high" and r["default_view"] == "no"
                  and r["inside_named_gene"] == "no" for r in dup_rows)
          and any(r["inside_named_gene"] == "yes" and r["default_view"] == "no"
                  for r in dup_rows))
    check("12 a row inside its gene with the reads of the rules row and over no coding exon is "
          "not in the view; the example holds rows in a simple repeat and rows outside one, and "
          "a spread of lengths on every row",
          any(r["inside_named_gene"] == "yes" and r.get("exon_overlap") == "no"
              and r["default_view_reason"] == "no coding exon sequence overlapped"
              for r in dup_rows)
          and {"yes", "no"} <= {r.get("in_simple_repeat") for r in dup_rows}
          and all((r.get("read_length_spread_bp") or "").isdigit() for r in dup_rows))
    check("12 the other samples: a made-up run-mate carries some rows and not others; where "
          "no run-mate has a table, and for the stored set, the cells read not assessed",
          {"0", "1"} <= {r["run_mates_with_duplication"] for r in dup_rows}
          and any(r["run_mates_with_duplication"] == "not assessed" for r in dup_rows)
          and {r["stored_patients_with_duplication"] for r in dup_rows} == {"not assessed"})

    # ---- 10 -------------------------------------------------------------------
    stale = sorted(p.name for p in (REPO / "assets").glob("report_*.tsv")
                   if p.name not in maker.MADE_ASSETS and files.get(f"{TOP}/assets/{p.name}") != p.read_bytes())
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
