#!/usr/bin/env python3
"""
apply_test_mecom_ccdc26.py

Constructed test: MECOM with a mate in the panel's CCDC26 entry is named
t(3;8)(q26.2;q24) through the band of the MECOM, MYC row.

Why
---
The MYC super-enhancer that EVI1 hijacks lies about 1.7 Mb from MYC, and
the panel covers it under its own entry, CCDC26, not under MYC. No
dictionary row pairs MECOM with CCDC26. Laboratory, 21 Dec 2026: such a
junction must match the MECOM, MYC row (review table H01) by band and be
named t(3;8). The annotator already does this; the test pins it across
the whole CCDC26 entry and from both a MECOM gene-body breakend and one
upstream of the EVI1 promoter. A band match is flagged beside the name
and is subject to the support floor.

Change
------
  tests/test_fusion_labels.py   test_mecom_ccdc26

Usage
-----
    python3 bin/apply_test_mecom_ccdc26.py --check
    python3 bin/apply_test_mecom_ccdc26.py
    python3 bin/apply_test_mecom_ccdc26.py --revert

Backup: <file>.ccdc26.bak beside the patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

TEST = '''def test_mecom_ccdc26(ann):
    print("MECOM with a mate in the CCDC26 entry (MYC super-enhancer)")
    p = Panel(ann, scope_arg(ann, "ANY"))
    entry = [r for r in p.panel if r.name == "CCDC26"]
    if len(entry) != 1:
        raise SystemExit("test setup: the panel has no single CCDC26 entry")
    entry = entry[0]
    mecom = p.genes["MECOM"]
    sides = {"inside MECOM": p.inside("MECOM"),
             "100 kb upstream of the EVI1 promoter": (mecom.chrom,
                                                      mecom.end + 100000)}
    points = {"first base": entry.start, "middle": (entry.start + entry.end) // 2,
              "last base": entry.end - 1}
    for where, pos in points.items():
        band = p.cyto.band_for(entry.chrom, pos)
        if entry.chrom[3:] + band != "8q24.21":
            raise SystemExit(f"test setup: CCDC26 {where} lies in {band}")
        for side, mecom_end in sides.items():
            for a, b in ((mecom_end, (entry.chrom, pos)),
                         ((entry.chrom, pos), mecom_end)):
                row = p.annotate("TRA", a, b)
                check(f"{side} joined to the {where} of the CCDC26 entry"
                      f"{' (breakends swapped)' if a[0] == entry.chrom else ''}: "
                      "t(3;8)(q26.2;q24) by band, flagged, reported",
                      row["known_pair"] == "t(3;8)(q26.2;q24)"
                      and row["match_quality"] == "partial_band"
                      and row["match_flag"] == ann.BAND_FLAG
                      and row["tier"] == "defining?"
                      and row["reportable"] == "yes",
                      f"known_pair={row['known_pair']!r} "
                      f"quality={row['match_quality']!r} "
                      f"flag={row['match_flag']!r} tier={row['tier']!r}")


'''

EDITS = {
    "tests/test_fusion_labels.py": [
        ("def test_rows_groups_ab(ann):\n", TEST + "def test_rows_groups_ab(ann):\n"),
        ("    test_mecom_partner_rows(ann)\n",
         "    test_mecom_partner_rows(ann)\n    test_mecom_ccdc26(ann)\n"),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "test_mecom_ccdc26_v1", ".ccdc26.bak", EDITS))
