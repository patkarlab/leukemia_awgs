#!/usr/bin/env python3
"""
apply_small_variant_reader_tests.py

Two tests that read what step 8 of the small-variant build changed.

Why
---
tests/test_copy_state.py reads the options of the step that places the copy
state on the table of germline candidates, and the columns of the position
that table holds. The table now comes from the clinical small-variant table
and carries its column names (Chr, Start), so both checks named the old
ones (chrom, pos).

tests/test_small_variant_filter.py makes two column tables to see the
filter stop: one with a column more than the filter writes, one without a
column it writes. Both leaned on the filter's columns being the last of
the column table: the added column had the places 64 and 80, and the
column taken out left no gap behind it. The facts step now has six
columns after them, so the reader of the column table stopped first on
both made tables, with another message, and the filter was never
reached. The test now takes the next free place of each table from the
column table itself, and moves the places after a column it takes out.

Change
------
  tests/test_copy_state.py
        the options read --chrom-column Chr --pos-column Start; the script
        of the candidates names "Chr" and "Start".
  tests/test_small_variant_filter.py
        the added column stands after the last column of each table; a
        column is taken out with the places after it moved up by one.

Use
---
  python3 tools/patches/apply_small_variant_reader_tests.py --check
  python3 tools/patches/apply_small_variant_reader_tests.py
  python3 tools/patches/apply_small_variant_reader_tests.py --revert
"""
import sys

import patchlib

EDITS = {
    "tests/test_copy_state.py": [
        ("      \"ext.args   = '--parts state,allele_fractions --chrom-column chrom --pos-column pos'\" in germ)\n",
         "      \"ext.args   = '--parts state,allele_fractions --chrom-column Chr --pos-column Start'\" in germ)\n"),
        ("      '\"chrom\"' in candidates and '\"pos\"' in candidates)\n",
         "      '\"Chr\"' in candidates and '\"Start\"' in candidates)\n"),
    ],
    "tests/test_small_variant_filter.py": [
        ("    (work / \"columns_more.tsv\").write_text(\n"
         "        text + \"Another_Column\\t64\\t80\\town\\t.\\tfilter\\tA column the script does not write.\\n\")\n",
         "    # The added column takes the place after the last column of each table.\n"
         "    (work / \"columns_more.tsv\").write_text(\n"
         "        text + \"Another_Column\\t%d\\t%d\\town\\t.\\tfilter\\tA column the script does not write.\\n\"\n"
         "        % (len(column_table.order(\"all_rows\")) + 1, len(column_table.order(\"clinical\")) + 1))\n"),
        ("    (work / \"columns_fewer.tsv\").write_text(\n"
         "        \"\\n\".join(line for line in text.split(\"\\n\") if not line.startswith(\"Blacklist_Assay\\t\")))\n",
         "    # A column taken out, the places after it in each table moved up by one,\n"
         "    # so that the column table still reads and the filter is reached.\n"
         "    gone = next(line.split(\"\\t\")[1:3] for line in text.split(\"\\n\")\n"
         "                if line.startswith(\"Blacklist_Assay\\t\"))\n"
         "    fewer = []\n"
         "    for line in text.split(\"\\n\"):\n"
         "        cells = line.split(\"\\t\")\n"
         "        if cells[0] == \"Blacklist_Assay\":\n"
         "            continue\n"
         "        if not line.startswith(\"#\") and len(cells) > 2:\n"
         "            for at in (1, 2):\n"
         "                if cells[at].isdigit() and gone[at - 1].isdigit() \\\n"
         "                        and int(cells[at]) > int(gone[at - 1]):\n"
         "                    cells[at] = str(int(cells[at]) - 1)\n"
         "        fewer.append(\"\\t\".join(cells))\n"
         "    (work / \"columns_fewer.tsv\").write_text(\"\\n\".join(fewer))\n"),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "small_variant_reader_tests_v1", ".reader_tests.bak", EDITS))
