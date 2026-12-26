#!/usr/bin/env python3
"""
apply_small_variant_asset_test_second_set.py

Bring check 12 of tests/test_small_variant_assets.py up to date with the
rows that the VariantValidator step adds to the rules table.

Why
---
The VariantValidator step of the small-variant path (step 6 of the build)
adds the rows "variantvalidator" to the rules table. One of them differs
from the targeted pipeline: the transcript set a question is put for a
second time. The targeted pipeline asks the set "all"; the public service
refuses that set for a question by chromosome, position and alleles, so the
row holds a set the service documents. The reason is in the note of the row
and in docs/TSPIPE_DEFECTS_FOUND.md.

Check 12 held that four rows of the rules differ from the targeted pipeline;
they are five now, and the fifth is named and must say why.

Change
------
  tests/test_small_variant_assets.py   check 12 and its lines in the head of
                                       the file.

Usage
-----
    python3 tools/patches/apply_small_variant_asset_test_second_set.py --check
    python3 tools/patches/apply_small_variant_asset_test_second_set.py
    python3 tools/patches/apply_small_variant_asset_test_second_set.py --revert

Backup: tests/test_small_variant_assets.py.secondset.bak
"""

import sys

import patchlib

EDITS = {
    "tests/test_small_variant_assets.py": [
        ("""                     pipeline; these two, the missing word and the column
                     ClinVar is read from are the only rows that differ
                     from it
""",
         """                     pipeline; these two, the missing word, the column
                     ClinVar is read from and the second transcript set of
                     VariantValidator are the only rows that differ from it
"""),
        ("""          "differ; these two, the missing word and the column ClinVar is read from are "
          "the only rows that differ from the targeted pipeline",
""",
         """          "differ; these two, the missing word, the column ClinVar is read from and the "
          "second transcript set of VariantValidator are the only rows that differ from the "
          "targeted pipeline",
"""),
        ("""          and differ == [("annotation", "clinvar_column"), ("low_callers", "callers_below"),
                         ("low_depth", "alt_reads_below"), ("missing", "value")]
          and "D2" in notes[("annotation", "clinvar_column")]
""",
         """          and differ == [("annotation", "clinvar_column"), ("low_callers", "callers_below"),
                         ("low_depth", "alt_reads_below"), ("missing", "value"),
                         ("variantvalidator", "select_when_no_entry")]
          and "D2" in notes[("annotation", "clinvar_column")]
          and "refuses" in notes[("variantvalidator", "select_when_no_entry")]
"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "small_variant_asset_test_second_set_v1",
                          ".secondset.bak", EDITS))
