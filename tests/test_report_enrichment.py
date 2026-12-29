#!/usr/bin/env python3
"""
test_report_enrichment.py

Tests that a sample's enrichment record reaches the report: from the tables
ENRICHMENT_STATUS writes, through bin/build_report_bundle.sh, into the QC
context of the dashboard builder and onto the rendered page.

No patient data. Two made-up samples and the repository's own assets:

  REC     enriched with the rev 5.1 BED: restricted, 26 pharmacogenomic
          targets and 22 intervals not assessed
  REC_2   enriched with the rev 5.2 BED: everything assessed

The second name begins with the first, so a file picked by a loose match on
the sample name would put one sample's record in the other's report.

What is checked
---------------
  1. the bundle holds each sample's two tables, and they are its own
  2. the QC context carries the status row as written and the not-assessed
     rows grouped by category, with the counts of the tables
  3. the rendered report of the restricted sample warns on the overview
     and on the QC tab, names the targets and gives the reason
  4. the report of the fully assessed sample shows the status table and no
     warning
  5. a status table without its not-assessed companion is reported as
     incomplete, not as "nothing listed"
  6. a value containing markup is escaped on the page
  7. a sample without any record renders as before, without the section

Needs jinja2 (the pipeline's own environment has it).

Usage
-----
    python3 tests/test_report_enrichment.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
WRITER = BIN / "write_enrichment_status.py"
BUNDLER = BIN / "build_report_bundle.sh"
BUILDER = BIN / "dashboard_builder" / "build.py"
ADDED_TARGETS = REPO / "assets" / "aWGS_AL_v2_rev52_added_pgx.tsv"
ADDED_INTERVALS = REPO / "assets" / "aWGS_AL_v2_rev52_added_intervals_chr.bed"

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


def write_record(results, sample, *args):
    qc = results / "t2t" / "qc" / sample
    qc.mkdir(parents=True, exist_ok=True)
    fusions = results / "t2t" / "fusions"
    fusions.mkdir(parents=True, exist_ok=True)
    # The bundle script finds its samples from the annotated fusion tables.
    (fusions / f"{sample}.leukemia_annotated.tsv").write_text("chrom1\tpos1\n")
    subprocess.run(
        [sys.executable, str(WRITER), "--sample", sample, "--panel", "AL_v2",
         *args,
         "--out-status", str(qc / f"{sample}.enrichment_status.tsv"),
         "--out-not-assessed", str(qc / f"{sample}.not_assessed.tsv")],
        check=True, capture_output=True)


def bundle_and_build(tmp, tag, results):
    cwd = tmp / tag
    cwd.mkdir()
    env = dict(os.environ)
    env["PATH"] = str(BIN) + os.pathsep + env["PATH"]
    env["BUNDLE_NO_BAMS"] = "1"
    b = subprocess.run(["bash", str(BUNDLER), str(results), "bundle"],
                       cwd=cwd, env=env, capture_output=True, text=True)
    bundle = cwd / "bundle"
    d = None
    if b.returncode == 0:
        d = subprocess.run([sys.executable, str(BUILDER), str(bundle)],
                           cwd=cwd, env=env, capture_output=True, text=True)
    return b, d, bundle


def main() -> int:
    try:
        import jinja2  # noqa: F401
    except ImportError:
        print("jinja2 is not installed in this Python; run the test with the "
              "pipeline's environment")
        return 1
    sys.path.insert(0, str(BIN / "dashboard_builder"))
    from parsers import qc as p_qc

    tmp = Path(tempfile.mkdtemp(prefix="report_enrichment_"))
    results = tmp / "results"
    write_record(results, "REC", "--declared-md5", "4297f09f",
                 "--revision", "rev5.1", "--mode", "restricted",
                 "--added-targets", str(ADDED_TARGETS),
                 "--added-intervals", str(ADDED_INTERVALS))
    write_record(results, "REC_2", "--declared-md5", "07636853",
                 "--revision", "rev5.2", "--mode", "full",
                 "--note", "made-up <b>note</b> & more")

    b, d, bundle = bundle_and_build(tmp, "run", results)
    check("bundle script exits 0", b.returncode == 0, b.stderr[-600:])
    check("dashboard builder exits 0", d is not None and d.returncode == 0,
          (d.stdout + d.stderr)[-600:] if d else "not run")

    print("1. the bundle")
    for s, md5 in (("REC", "4297f09f"), ("REC_2", "07636853")):
        status = bundle / s / "qc" / f"{s}.enrichment_status.tsv"
        listed = bundle / s / "qc" / f"{s}.not_assessed.tsv"
        check(f"{s}: both tables are in the bundle",
              status.exists() and listed.exists())
        r = rows(status)[0] if status.exists() else {}
        check(f"{s}: the status table is its own",
              (r.get("sample"), r.get("enrichment_bed_md5")) == (s, md5),
              str(r))

    print("2. the QC context")
    restricted = p_qc.parse(str(bundle / "REC"), "REC")
    full = p_qc.parse(str(bundle / "REC_2"), "REC_2")
    e = restricted.get("enrichment") or {}
    check("a status table alone counts as QC output",
          restricted.get("found") is True and full.get("found") is True)
    check("the status row is carried column by column, as written",
          [p["key"] for p in e.get("pairs", [])]
          == list(rows(bundle / "REC" / "qc" / "REC.enrichment_status.tsv")[0]))
    groups = {g["category"]: g for g in e.get("not_assessed", [])}
    check("not-assessed rows are grouped by the table's own categories",
          {c: g["n"] for c, g in groups.items()}
          == {"pharmacogenomic target": 26, "focal copy number interval": 22},
          str({c: g["n"] for c, g in groups.items()}))
    check("the total is 48", e.get("n_not_assessed") == 48)
    check("each group carries its reason",
          all(len(g["reasons"]) == 1 and "4297f09f" in g["reasons"][0]
              for g in groups.values()))
    ef = full.get("enrichment") or {}
    check("the fully assessed sample lists nothing",
          ef.get("n_not_assessed") == 0 and ef.get("not_assessed") == []
          and ef.get("not_assessed_table_found") is True)

    print("3. the restricted sample's report")
    page = (bundle / "REC" / "REC_report.html").read_text()
    check("warning on the overview", 'id="overview-not-assessed"' in page)
    check("warning on the QC tab", 'id="enrichment-not-assessed"' in page)
    check("status table on the QC tab", 'id="enrichment-status-table"' in page)
    check("both counts are on the page",
          "pharmacogenomic target: 26" in page
          and "focal copy number interval: 22" in page)
    check("a target is named, with the reason",
          "TYMS" in page and "enriched with the rev5.1 target BED" in page)

    print("4. the fully assessed sample's report")
    page2 = (bundle / "REC_2" / "REC_2_report.html").read_text()
    check("status table shown", 'id="enrichment-status-table"' in page2
          and "07636853" in page2)
    check("no warning anywhere",
          'id="overview-not-assessed"' not in page2
          and 'id="enrichment-not-assessed"' not in page2)
    check("the other sample's checksum is not on this page",
          "4297f09f" not in page2)

    print("5. markup in a value is escaped")
    check("escaped on the page",
          "made-up &lt;b&gt;note&lt;/b&gt; &amp; more" in page2
          and "made-up <b>note</b>" not in page2)

    print("6. status table without its companion")
    lone = tmp / "lone" / "qc"
    lone.mkdir(parents=True)
    shutil.copy(bundle / "REC" / "qc" / "REC.enrichment_status.tsv",
                lone / "REC.enrichment_status.tsv")
    el = p_qc.parse(str(tmp / "lone"), "REC").get("enrichment") or {}
    check("reported as missing, not as an empty list",
          el.get("not_assessed_table_found") is False
          and el.get("n_not_assessed") == 0)

    print("7. a sample without any record")
    bare = tmp / "bare_results"
    (bare / "t2t" / "fusions").mkdir(parents=True)
    (bare / "t2t" / "fusions" / "OLD.leukemia_annotated.tsv").write_text(
        "chrom1\tpos1\n")
    b, d, bundle3 = bundle_and_build(tmp, "bare", bare)
    ok = b.returncode == 0 and d is not None and d.returncode == 0
    page3 = (bundle3 / "OLD" / "OLD_report.html").read_text() if ok else ""
    check("bundle and report still build", ok,
          (b.stderr + (d.stderr if d else ""))[-600:])
    check("no enrichment section, no warning",
          ok and "Enrichment target" not in page3
          and 'id="overview-not-assessed"' not in page3)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  FAILED: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
