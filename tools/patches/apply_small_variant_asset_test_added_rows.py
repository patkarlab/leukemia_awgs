#!/usr/bin/env python3
"""
apply_small_variant_asset_test_added_rows.py

Bring check 12 of tests/test_small_variant_assets.py up to date with the
rows that the rescue and the duplication rows add to the rules table.

Why
---
Step 7 of the small-variant build adds the rows "paralogue_rescue" and
"duplication_rows" to the rules table. Five of them differ from the
targeted pipeline, each with the reason in its note:

  paralogue_rescue  thresholds_apply_to   the reads of the position and of
                                          its copy together (long-read
                                          form, decision D11 of 26 Dec 2026)
  paralogue_rescue  caller_count          a number, where the targeted
                                          pipeline writes a word into a
                                          column of numbers
  paralogue_rescue  note_rescued          the reads counted at both places
  duplication_rows  consequence_not_in_frame
                                          not "inframe_insertion" for a
                                          length that is not a multiple of
                                          three
  duplication_rows  mark_template         the mark of a row of the general
                                          callers names the duplication row
                                          it is the same event as

Check 12 named five rows of the rules that differ from the targeted
pipeline; it names ten now.

Change
------
  tests/test_small_variant_assets.py   check 12 and its lines in the head of
                                       the file.

Usage
-----
    python3 tools/patches/apply_small_variant_asset_test_added_rows.py --check
    python3 tools/patches/apply_small_variant_asset_test_added_rows.py
    python3 tools/patches/apply_small_variant_asset_test_added_rows.py --revert

Backup: tests/test_small_variant_assets.py.addedrows.bak
"""

import sys

import patchlib

EDITS = {
    "tests/test_small_variant_assets.py": [
        ("""                     pipeline; these two, the missing word, the column
                     ClinVar is read from and the second transcript set of
                     VariantValidator are the only rows that differ from it
""",
         """                     pipeline; these two, the missing word, the column
                     ClinVar is read from, the second transcript set of
                     VariantValidator, three rows of the rescue and two of
                     the duplication rows are the only rows that differ
                     from it
"""),
        ("""          "differ; these two, the missing word, the column ClinVar is read from and the "
          "second transcript set of VariantValidator are the only rows that differ from the "
          "targeted pipeline",
""",
         """          "differ; these two, the missing word, the column ClinVar is read from, the "
          "second transcript set of VariantValidator, three rows of the rescue and two of the "
          "duplication rows are the only rows that differ from the targeted pipeline",
"""),
        ("""          and differ == [("annotation", "clinvar_column"), ("low_callers", "callers_below"),
                         ("low_depth", "alt_reads_below"), ("missing", "value"),
                         ("variantvalidator", "select_when_no_entry")]
""",
         """          and differ == [("annotation", "clinvar_column"),
                         ("duplication_rows", "consequence_not_in_frame"),
                         ("duplication_rows", "mark_template"),
                         ("low_callers", "callers_below"),
                         ("low_depth", "alt_reads_below"), ("missing", "value"),
                         ("paralogue_rescue", "caller_count"),
                         ("paralogue_rescue", "note_rescued"),
                         ("paralogue_rescue", "thresholds_apply_to"),
                         ("variantvalidator", "select_when_no_entry")]
          and "D11" in notes[("paralogue_rescue", "thresholds_apply_to")]
"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "small_variant_asset_test_added_rows_v1",
                          ".addedrows.bak", EDITS))
