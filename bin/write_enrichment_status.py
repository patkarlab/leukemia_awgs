#!/usr/bin/env python3
"""
write_enrichment_status.py

Writes, for one sample, what is known about the MinKNOW target BED it was
enriched with and what follows from it:

  <sample>.enrichment_status.tsv   one row: declared checksum, the panel
                                   release and reference it stands for, the
                                   analysis mode, and the outcome of the
                                   depth cross-check and of the run-report
                                   check
  <sample>.not_assessed.tsv        one row per target that must be reported
                                   as not assessed for this sample; header
                                   only when there is none

Why
---
A sample enriched with an older release of the target BED looks normal in
every table the pipeline writes: a gene that was not enriched simply has no
calls. Without a record, "no variant found" and "not looked at" cannot be
told apart in the report. The SOP requires the pharmacogenomic targets added
after the BED a run used to be reported as not assessed, and focal copy
number is not called over intervals that were not enriched.

Nothing here decides anything: the mode comes from the panel block in
conf/panels.config, the targets from the tables that block names, and the
check results from the tables the check scripts wrote.

Usage
-----
  write_enrichment_status.py --sample S --panel AL_v2 \\
      --declared-md5 4297f09f --revision rev5.1 --reference PAR-masked \\
      --mode restricted --bed-file-name aWGS_AL_v2_t2t_NC_forMaskedY.bed \\
      [--note TEXT] [--sheet-bed-name NAME] \\
      [--depth-table S.enrichment_depth.tsv] \\
      [--report-table S.minknow_report_bed.tsv] \\
      [--added-targets aWGS_AL_v2_rev52_added_pgx.tsv] \\
      [--added-intervals aWGS_AL_v2_rev52_added_intervals_chr.bed] \\
      --out-status S.enrichment_status.tsv \\
      --out-not-assessed S.not_assessed.tsv
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

__version__ = "0.2.0"

STATUS_COLUMNS = [
    "sample", "panel", "enrichment_bed_md5", "enrichment_bed_file",
    "enrichment_revision", "enrichment_reference", "analysis_mode",
    "added_targets", "focal_copy_number_added_intervals",
    "depth_check", "depth_ratio_added", "depth_ratio_off_panel",
    "depth_check_input", "depth_check_note",
    "minknow_report_check", "sheet_bed_name", "note",
]
NOT_ASSESSED_COLUMNS = ["sample", "category", "name", "chrom", "start", "end",
                        "reason"]


def one_row(path):
    """The single data row of a one-row table, or {} when there is none."""
    if path is None:
        return {}
    with open(path) as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    return rows[0] if rows else {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--panel", required=True)
    ap.add_argument("--declared-md5", default="")
    ap.add_argument("--revision", default="not recorded")
    ap.add_argument("--reference", default="")
    ap.add_argument("--mode", choices=["full", "restricted"], default="full")
    ap.add_argument("--bed-file-name", default="",
                    help="File name of the MinKNOW target BED the checksum "
                         "stands for.")
    ap.add_argument("--sheet-bed-name", default="",
                    help="File name written on the sample sheet, if any. "
                         "Recorded only.")
    ap.add_argument("--note", default="")
    ap.add_argument("--depth-table", type=Path)
    ap.add_argument("--depth-input", default="",
                    help="Which alignment the depth check read.")
    ap.add_argument("--report-table", type=Path)
    ap.add_argument("--added-targets", type=Path,
                    help="Table of the targets added after the oldest "
                         "accepted BED; first column the target's name.")
    ap.add_argument("--added-intervals", type=Path,
                    help="BED of the intervals added after the oldest "
                         "accepted BED.")
    ap.add_argument("--out-status", required=True, type=Path)
    ap.add_argument("--out-not-assessed", required=True, type=Path)
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    restricted = args.mode == "restricted"
    if restricted and not (args.added_targets and args.added_intervals):
        sys.stderr.write(
            "write_enrichment_status: ERROR: mode 'restricted' needs "
            "--added-targets and --added-intervals: without them the sample "
            "would be reported as if everything had been assessed\n")
        return 1

    depth = one_row(args.depth_table)
    report = one_row(args.report_table)
    recorded = bool(args.declared_md5)

    reason = (f"enriched with the {args.revision} target BED "
              f"({args.declared_md5}); added at a later release")
    not_assessed = []
    if restricted:
        with open(args.added_targets) as fh:
            header = None
            for line in fh:
                f = line.rstrip("\n").split("\t")
                if header is None:
                    header = [c.lstrip("#") for c in f]
                    continue
                if not line.strip():
                    continue
                r = dict(zip(header, f))
                not_assessed.append({
                    "sample": args.sample,
                    "category": "pharmacogenomic target",
                    "name": r.get("gene", f[0]),
                    "chrom": r.get("chrom", ""),
                    "start": r.get("gene_start", ""),
                    "end": r.get("gene_end", ""),
                    "reason": reason})
        with open(args.added_intervals) as fh:
            for line in fh:
                if not line.strip() or line.startswith("#"):
                    continue
                f = line.rstrip("\n").split("\t")
                not_assessed.append({
                    "sample": args.sample,
                    "category": "focal copy number interval",
                    "name": f[3] if len(f) > 3 else "",
                    "chrom": f[0], "start": f[1], "end": f[2],
                    "reason": reason})
    n_targets = sum(1 for r in not_assessed
                    if r["category"] == "pharmacogenomic target")
    n_intervals = len(not_assessed) - n_targets

    status = {
        "sample": args.sample,
        "panel": args.panel,
        "enrichment_bed_md5": args.declared_md5 or "not recorded",
        "enrichment_bed_file": args.bed_file_name,
        "enrichment_revision": args.revision if recorded else "not recorded",
        "enrichment_reference": args.reference,
        "analysis_mode": args.mode,
        # A panel whose target BED has one release added no targets to it.
        "added_targets": (f"not assessed ({n_targets})" if restricted
                          else "not recorded" if not recorded
                          else "assessed" if args.added_targets else "not applicable"),
        "focal_copy_number_added_intervals": (
            f"not called ({n_intervals} intervals)" if restricted
            else "not recorded" if not recorded
            else "called" if args.added_intervals else "not applicable"),
        "depth_check": depth.get("agreement") or "not_run",
        "depth_ratio_added": depth.get("ratio_added", ""),
        "depth_ratio_off_panel": depth.get("ratio_off_panel", ""),
        "depth_check_input": args.depth_input if depth else "",
        "depth_check_note": depth.get("note", ""),
        "minknow_report_check": report.get("agreement") or "not_supplied",
        "sheet_bed_name": args.sheet_bed_name,
        "note": args.note,
    }
    if depth.get("measured") == "input_not_usable":
        status["depth_check"] = "not_run"
        status["depth_check_note"] = ("input not usable: "
                                      + depth.get("note", ""))

    with open(args.out_status, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=STATUS_COLUMNS, delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerow(status)
    with open(args.out_not_assessed, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=NOT_ASSESSED_COLUMNS, delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(not_assessed)
    sys.stderr.write(
        f"{args.sample}: enrichment BED {status['enrichment_bed_md5']} "
        f"({status['enrichment_revision']}), mode {args.mode}, depth check "
        f"{status['depth_check']}, {len(not_assessed)} not-assessed row(s)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
