#!/usr/bin/env python3
"""
read_minknow_bed.py

Reads the adaptive-sampling target BED named in a MinKNOW run report
(report_*.json) and compares its file name with the one the sample sheet's
declared checksum stands for.

STATUS: NOT YET TESTED AGAINST A REAL MinKNOW REPORT. No report_*.json was
available when this was written. The reader therefore assumes nothing about
the report's layout: it walks the whole JSON document and collects every
string that names a file ending in .bed. It is exercised only against a
made-up fixture (tests/refs/minknow_report_stub.json). Until it has been run
on a real report, treat a disagreement it raises as a prompt to look at the
report, and tell the maintainers what the report actually contains.

What it can and cannot show
---------------------------
The MinKNOW target file has the same name at rev 5.1 and rev 5.2 of
aWGS_AL_v2, so the name cannot tell those two apart; bin/
check_enrichment_depth.py does that from the reads. The name does tell the
PAR-masked target from the mirror BED for the unmasked reference, and either
from a BED of another panel altogether.

Outcome
-------
  agrees             the expected file name is among the BEDs the report names
  CONTRADICTS        the report names BED file(s), none with that name: exit 3
  no_bed_in_report   the report names no .bed file: a warning, exit 0
  not_supplied       no --report given: exit 0

Usage
-----
  read_minknow_bed.py --report report_X.json \\
      --expected-name aWGS_AL_v2_t2t_NC_forMaskedY.bed \\
      --sample SAMPLE --out SAMPLE.minknow_report_bed.tsv
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

__version__ = "0.1.0"
EXIT_CONTRADICTION = 3

# A path or bare file name ending in .bed, possibly inside "--flag=value".
BED_NAME = re.compile(r"([^\s=\"',;]+\.bed)\b", re.IGNORECASE)


def bed_names(node, found):
    """Collect the base names of every .bed file named anywhere in `node`."""
    if isinstance(node, dict):
        for k, v in node.items():
            bed_names(k, found)
            bed_names(v, found)
    elif isinstance(node, (list, tuple)):
        for v in node:
            bed_names(v, found)
    elif isinstance(node, str):
        for hit in BED_NAME.findall(node):
            found.add(re.split(r"[\\/]", hit)[-1])
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", type=Path,
                    help="MinKNOW run report, report_*.json. Omit when the "
                         "sample sheet gives none.")
    ap.add_argument("--expected-name", required=True,
                    help="File name of the target BED the declared checksum "
                         "stands for.")
    ap.add_argument("--sample", default="sample")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    names, agreement, note = [], "not_supplied", ""
    if args.report is not None:
        try:
            with open(args.report) as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as exc:
            sys.stderr.write(f"read_minknow_bed: ERROR: cannot read "
                             f"{args.report.name} as JSON: {exc}\n")
            return 1
        names = sorted(bed_names(doc, set()))
        if not names:
            agreement = "no_bed_in_report"
            note = "the report names no .bed file"
        elif args.expected_name in names:
            agreement = "agrees"
        else:
            agreement = "CONTRADICTS"
            note = (f"the report names {', '.join(names)}; the declared "
                    f"checksum stands for {args.expected_name}")

    with open(args.out, "w") as fh:
        fh.write("sample\treport\tbed_names_in_report\texpected_name\t"
                 "agreement\tnote\n")
        fh.write("\t".join([args.sample,
                            args.report.name if args.report else "",
                            ",".join(names), args.expected_name,
                            agreement, note]) + "\n")

    if agreement == "CONTRADICTS":
        sys.stderr.write(
            f"read_minknow_bed: ERROR: {args.sample}: {note}. The sample "
            f"sheet's enrichment_bed_md5 does not match the BED this run "
            f"report names. (This reader has not been tested against a real "
            f"MinKNOW report; if the report is right and this message is "
            f"wrong, remove the minknow_report column and report it.)\n")
        return EXIT_CONTRADICTION
    if agreement == "no_bed_in_report":
        sys.stderr.write(f"read_minknow_bed: WARNING: {args.sample}: {note}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
