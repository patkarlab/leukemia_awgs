#!/usr/bin/env python3
"""
test_enrichment_status.py

Tests the two scripts that sit beside the depth cross-check in the
enrichment gate:

  bin/write_enrichment_status.py   the per-sample record of the MinKNOW
                                   target BED and of what was not assessed
  bin/read_minknow_bed.py          the optional comparison with the BED
                                   named in a MinKNOW run report

No patient data: the inputs are the repository's own assets and tables made
up here.

What is checked
---------------
Record
  1. full mode (rev 5.2 BED)        added targets assessed, nothing listed
  2. restricted mode (rev 5.1 BED)  every row of the panel's added-target
                                    table and every added interval is listed
                                    as not assessed; the counts are those of
                                    the tables, 26 and 22 for aWGS_AL_v2
  3. restricted mode without the two tables is refused: a sample must not be
     recorded as fully assessed for want of an argument
  4. legacy panel, nothing declared reads "not recorded" throughout; a panel
     whose target BED has one release reads "not applicable" for what a newer
     release would have added
  5. a depth table saying the input could not be measured is recorded as
     "not_run", not as an agreement
  6. the figures of the depth check and of the report check are carried over

Run report
  7. report naming the expected BED          agrees
  8. report naming another BED               CONTRADICTS, exit 3, table kept
  9. report naming no BED                    no_bed_in_report, exit 0
 10. no report                               not_supplied, exit 0
 11. a path that does not exist              error, not "not supplied"

The report reader has not been run on a real MinKNOW report; case 7 uses a
made-up fixture and proves only that the reader does what it says.

Usage
-----
    python3 tests/test_enrichment_status.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WRITER = REPO / "bin" / "write_enrichment_status.py"
READER = REPO / "bin" / "read_minknow_bed.py"
ADDED_TARGETS = REPO / "assets" / "aWGS_AL_v2_rev52_added_pgx.tsv"
ADDED_INTERVALS = REPO / "assets" / "aWGS_AL_v2_rev52_added_intervals_chr.bed"
FIXTURE = REPO / "tests" / "refs" / "minknow_report_stub.json"
EXPECTED_BED = "aWGS_AL_v2_t2t_NC_forMaskedY.bed"

FAILURES = []
PASSES = 0


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}" + (f"\n        {detail}" if detail else ""))


def rows(path):
    with open(path) as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def data_lines(path):
    with open(path) as fh:
        return [l for l in fh if l.strip() and not l.startswith("#")]


def write_status(tmp, tag, *args):
    status = tmp / f"{tag}.enrichment_status.tsv"
    listed = tmp / f"{tag}.not_assessed.tsv"
    p = subprocess.run(
        [sys.executable, str(WRITER), "--sample", tag, *args,
         "--out-status", str(status), "--out-not-assessed", str(listed)],
        capture_output=True, text=True)
    return p, status, listed


def read_report(tmp, tag, *args):
    out = tmp / f"{tag}.minknow_report_bed.tsv"
    p = subprocess.run(
        [sys.executable, str(READER), "--sample", tag,
         "--expected-name", EXPECTED_BED, "--out", str(out), *args],
        capture_output=True, text=True)
    return p, out


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="enrichment_status_"))
    n_targets = len(data_lines(ADDED_TARGETS))
    n_intervals = len(data_lines(ADDED_INTERVALS))

    print("Record: the panel's own tables")
    check("added-target table lists 26 pharmacogenomic targets",
          n_targets == 26, f"{n_targets}")
    check("added-interval BED lists 22 intervals", n_intervals == 22,
          f"{n_intervals}")

    print("Record: full mode")
    depth = tmp / "depth.tsv"
    depth.write_text(
        "sample\tdeclared_md5\texpected\tmeasured\tagreement\tratio_added"
        "\tratio_off_panel\tnote\n"
        "S\t07636853\tenriched\tenriched\tagrees\t1.016\t0.112\t\n")
    report = tmp / "report.tsv"
    report.write_text(
        "sample\treport\tbed_names_in_report\texpected_name\tagreement\tnote\n"
        f"S\tr.json\t{EXPECTED_BED}\t{EXPECTED_BED}\tagrees\t\n")
    p, status, listed = write_status(
        tmp, "full", "--panel", "AL_v2", "--declared-md5", "07636853",
        "--revision", "rev 5.2", "--reference", "PAR-masked", "--mode", "full",
        "--bed-file-name", EXPECTED_BED, "--depth-table", str(depth),
        "--depth-input", "MinKNOW alignment", "--report-table", str(report),
        "--added-targets", str(ADDED_TARGETS),
        "--added-intervals", str(ADDED_INTERVALS))
    check("full mode exits 0", p.returncode == 0, p.stderr)
    s = rows(status)[0] if status.exists() else {}
    check("full mode: added targets assessed",
          s.get("added_targets") == "assessed", str(s))
    check("full mode: focal copy number called",
          s.get("focal_copy_number_added_intervals") == "called", str(s))
    check("full mode: nothing listed as not assessed",
          listed.exists() and rows(listed) == [])
    check("depth figures carried over",
          (s.get("depth_check"), s.get("depth_ratio_added"),
           s.get("depth_ratio_off_panel"), s.get("depth_check_input"))
          == ("agrees", "1.016", "0.112", "MinKNOW alignment"), str(s))
    check("report check carried over",
          s.get("minknow_report_check") == "agrees", str(s))

    print("Record: restricted mode")
    p, status, listed = write_status(
        tmp, "restricted", "--panel", "AL_v2", "--declared-md5", "4297f09f",
        "--revision", "rev 5.1", "--mode", "restricted",
        "--added-targets", str(ADDED_TARGETS),
        "--added-intervals", str(ADDED_INTERVALS))
    check("restricted mode exits 0", p.returncode == 0, p.stderr)
    s = rows(status)[0] if status.exists() else {}
    listed_rows = rows(listed) if listed.exists() else []
    targets = [r for r in listed_rows
               if r["category"] == "pharmacogenomic target"]
    intervals = [r for r in listed_rows
                 if r["category"] == "focal copy number interval"]
    check("every added target is listed as not assessed",
          len(targets) == n_targets, f"{len(targets)} of {n_targets}")
    check("every added interval is listed as not assessed",
          len(intervals) == n_intervals, f"{len(intervals)} of {n_intervals}")
    check("no other category is listed",
          len(targets) + len(intervals) == len(listed_rows))
    check("status counts match the list",
          s.get("added_targets") == f"not assessed ({n_targets})"
          and s.get("focal_copy_number_added_intervals")
          == f"not called ({n_intervals} intervals)", str(s))
    check("each row carries the reason, with checksum and release",
          all("4297f09f" in r["reason"] and "rev 5.1" in r["reason"]
              for r in listed_rows))
    check("each listed target has coordinates",
          all(r["chrom"] and r["start"].isdigit() and r["end"].isdigit()
              for r in listed_rows))
    check("without a depth table the check reads not_run",
          s.get("depth_check") == "not_run", str(s))

    print("Record: restricted mode without its tables")
    p, status, listed = write_status(
        tmp, "refused", "--panel", "AL_v2", "--declared-md5", "4297f09f",
        "--revision", "rev 5.1", "--mode", "restricted")
    check("refused with a non-zero exit", p.returncode != 0)
    check("no record is written", not status.exists() and not listed.exists())

    print("Record: full mode, a panel whose target BED has one release")
    p, status, listed = write_status(
        tmp, "one_release", "--panel", "MADE_UP", "--declared-md5", "0a1b2c3d",
        "--revision", "v1", "--mode", "full")
    s = rows(status)[0] if status.exists() else {}
    check("one release exits 0", p.returncode == 0, p.stderr)
    check("one release: added targets and intervals do not apply, and are not said to be assessed",
          (s.get("added_targets"), s.get("focal_copy_number_added_intervals"))
          == ("not applicable",) * 2, str(s))
    check("one release: the release is recorded, nothing is listed as not assessed",
          s.get("enrichment_revision") == "v1" and rows(listed) == [], str(s))

    print("Record: legacy panel, nothing declared")
    p, status, listed = write_status(tmp, "legacy", "--panel", "AML")
    s = rows(status)[0] if status.exists() else {}
    check("legacy exits 0", p.returncode == 0, p.stderr)
    check("legacy reads 'not recorded' throughout",
          (s.get("enrichment_bed_md5"), s.get("enrichment_revision"),
           s.get("added_targets"), s.get("focal_copy_number_added_intervals"))
          == ("not recorded",) * 4, str(s))
    check("legacy lists nothing as not assessed", rows(listed) == [])

    print("Record: input that could not be measured")
    unusable = tmp / "unusable.tsv"
    unusable.write_text(
        "sample\tdeclared_md5\texpected\tmeasured\tagreement\tratio_added"
        "\tratio_off_panel\tnote\n"
        "S\t07636853\tenriched\tinput_not_usable\tnot_checked\t\t\tno index\n")
    p, status, listed = write_status(
        tmp, "unusable", "--panel", "AL_v2", "--declared-md5", "07636853",
        "--revision", "rev 5.2", "--depth-table", str(unusable),
        "--depth-input", "MinKNOW alignment")
    s = rows(status)[0] if status.exists() else {}
    check("recorded as not_run, with the reason",
          s.get("depth_check") == "not_run"
          and "no index" in s.get("depth_check_note", ""), str(s))

    print("Run report")
    p, out = read_report(tmp, "agree", "--report", str(FIXTURE))
    r = rows(out)[0] if out.exists() else {}
    check("report naming the expected BED agrees",
          p.returncode == 0 and r.get("agreement") == "agrees",
          f"{p.returncode} {r} {p.stderr}")

    other = tmp / "other.json"
    doc = json.loads(FIXTURE.read_text())
    other.write_text(json.dumps(doc).replace(EXPECTED_BED, "another_panel.bed"))
    p, out = read_report(tmp, "contra", "--report", str(other))
    r = rows(out)[0] if out.exists() else {}
    check("report naming another BED exits 3", p.returncode == 3,
          f"{p.returncode} {p.stderr}")
    check("the contradiction is written down, with both names",
          r.get("agreement") == "CONTRADICTS"
          and "another_panel.bed" in r.get("bed_names_in_report", "")
          and r.get("expected_name") == EXPECTED_BED, str(r))
    check("both names are in the error message",
          "another_panel.bed" in p.stderr and EXPECTED_BED in p.stderr,
          p.stderr)

    nobed = tmp / "nobed.json"
    nobed.write_text(json.dumps({"protocol_run_info": {"args": ["--fast5=off"]}}))
    p, out = read_report(tmp, "nobed", "--report", str(nobed))
    r = rows(out)[0] if out.exists() else {}
    check("report naming no BED is a warning, not a stop",
          p.returncode == 0 and r.get("agreement") == "no_bed_in_report",
          f"{p.returncode} {r}")

    p, out = read_report(tmp, "none")
    r = rows(out)[0] if out.exists() else {}
    check("no report reads not_supplied",
          p.returncode == 0 and r.get("agreement") == "not_supplied",
          f"{p.returncode} {r}")

    p, out = read_report(tmp, "missing", "--report", str(tmp / "absent.json"))
    check("a report path that does not exist is an error",
          p.returncode not in (0, 3), f"{p.returncode} {p.stderr}")

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  FAILED: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
