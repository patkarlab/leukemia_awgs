#!/usr/bin/env python3
"""
apply_small_variant_asset_test_own_columns.py

Bring two checks of tests/test_small_variant_assets.py up to date with the
rows that the annotation step adds to the asset tables.

Why
---
The annotation step of the small-variant path (step 4 of the build) adds

  - rows "annotation" to the rules table: the names of ANNOVAR's columns,
    the prefixes of a COSMIC identifier, the three words of the comparison
    with CAVA, and the column that ClinVar is read from. The last differs
    from the targeted pipeline by the laboratory's decision (D2 of 26 Dec
    2026: the ClinVar file joined by exact allele, not ANNOVAR's table of
    March 2022);
  - this pipeline's own columns to the column table, after the targeted
    pipeline's 46 and 62.

Check 12 held that three rows of the rules differ from the targeted
pipeline; they are four now, and the fourth is named. Check 17 counted every
column of the table; it now counts the targeted pipeline's columns, and asks
that this pipeline's own stand after them in both tables.

Change
------
  tests/test_small_variant_assets.py   checks 12 and 17 and their lines in
                                       the head of the file.

Usage
-----
    python3 tools/patches/apply_small_variant_asset_test_own_columns.py --check
    python3 tools/patches/apply_small_variant_asset_test_own_columns.py
    python3 tools/patches/apply_small_variant_asset_test_own_columns.py --revert

Backup: tests/test_small_variant_assets.py.owncolumns.bak
"""

import sys

import patchlib

EDITS = {
    "tests/test_small_variant_assets.py": [
        ("""                     both rows say why they differ from the targeted
                     pipeline; these two and the missing word are the only
                     rows that differ from it
""",
         """                     both rows say why they differ from the targeted
                     pipeline; these two, the missing word and the column
                     ClinVar is read from are the only rows that differ
                     from it
"""),
        (""" 17. columns         46 columns in the all-rows table, 62 in the clinical
                     table; the first ten of both are the same; every
                     all-rows column but one is in the clinical table too
""",
         """ 17. columns         the targeted pipeline's 46 columns of the all-rows
                     table and 62 of the clinical table; the first ten of
                     both are the same; every all-rows column is in the
                     clinical table too; this pipeline's own columns stand
                     after them in both
"""),
        ("""          "differ; these two and the missing word are the only rows that differ from the "
          "targeted pipeline",
""",
         """          "differ; these two, the missing word and the column ClinVar is read from are "
          "the only rows that differ from the targeted pipeline",
"""),
        ("""          and differ == [("low_callers", "callers_below"), ("low_depth", "alt_reads_below"),
                         ("missing", "value")]
""",
         """          and differ == [("annotation", "clinvar_column"), ("low_callers", "callers_below"),
                         ("low_depth", "alt_reads_below"), ("missing", "value")]
          and "D2" in notes[("annotation", "clinvar_column")]
"""),
        ("""    all_rows, clinical = columns.order("all_rows"), columns.order("clinical")
    check("17 the column table: 46 columns in the all-rows table, 62 in the clinical table; "
          "the first ten of both are the same; every all-rows column is in the clinical table",
          len(all_rows) == 46 and len(clinical) == 62 and all_rows[:10] == clinical[:10]
          and not set(all_rows) - set(clinical) and all_rows[-1] == "Filter",
          f"{len(all_rows)} and {len(clinical)}")
""",
         """    origin = {row["column"]: row["origin"] for row in columns.rows}
    every_all, every_clinical = columns.order("all_rows"), columns.order("clinical")
    all_rows = [name for name in every_all if origin[name] == "tspipe"]
    clinical = [name for name in every_clinical if origin[name] == "tspipe"]
    check("17 the column table: the targeted pipeline's 46 columns of the all-rows table "
          "and 62 of the clinical table; the first ten of both are the same; every all-rows "
          "column is in the clinical table; this pipeline's own columns stand after them in "
          "both",
          len(all_rows) == 46 and len(clinical) == 62 and all_rows[:10] == clinical[:10]
          and not set(every_all) - set(every_clinical) and all_rows[-1] == "Filter"
          and every_all[:46] == all_rows and every_clinical[:62] == clinical
          and every_all[46:] == every_clinical[62:],
          f"{len(all_rows)} and {len(clinical)} of {len(every_all)} and {len(every_clinical)}")
"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "small_variant_asset_test_own_columns_v1",
                          ".owncolumns.bak", EDITS))
