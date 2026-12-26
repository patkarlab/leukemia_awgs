#!/usr/bin/env python3
"""
apply_small_variant_readers.py

The two steps that read the small-variant tables take the names of the
columns those tables have after the build after patkarlab/nf-core-tspipe.

Why
---
Step 8 of the small-variant build switches the path over. The published
tables then carry the targeted pipeline's column names (Chr, Start, Ref,
Alt, Gene, Callers, ALT_COUNT, REF_COUNT, VAF_pct) in place of this
pipeline's earlier ones (chrom, pos, ref, alt, SYMBOL, CALLED_BY and the
best_* columns), and Filter holds the labels of the filter of that
pipeline.

Change
------
  bin/germline_candidates.py       reads the clinical table, not the table
                                   of every row: VariantValidator and OncoVI
                                   describe the rows of the clinical table
                                   only, and a germline candidate is a row
                                   whose Filter reads PASS. A row written
                                   for a call of the duplication caller has
                                   another label and is not taken. Gene,
                                   Chr, Start, Ref and Alt are read where
                                   SYMBOL, chrom, pos, ref and alt were.
  bin/check_expected_variants.py   reads Chr, Start, Ref, Alt and Gene, and
                                   shows the callers, the two read counts
                                   and the fraction under their new names.
  tests/test_germline_candidates.py
                                   the made-up table has the new names; the
                                   rows that must not enter carry labels of
                                   the new filter.

The checks of check_expected_variants.py are in
tests/test_small_variant_facts.py, a new file of the same step.

Usage
-----
    python3 tools/patches/apply_small_variant_readers.py --check
    python3 tools/patches/apply_small_variant_readers.py
    python3 tools/patches/apply_small_variant_readers.py --revert

Backup: <file>.readers.bak
"""

import sys

import patchlib

EDITS = {
    "bin/germline_candidates.py": [
        ("""Writes the germline candidates table of a tumour sample: the rows of the
all-rows small-variant table whose Filter reads PASS (the same two rules as
the PASS table: population frequency and exonic consequence) and that lie in
a gene with the germline role of the panel design. Every column of the
all-rows table is kept. No other rule is applied and nothing is interpreted:
the reader decides.
""",
         """Writes the germline candidates table of a tumour sample: the rows of the
clinical small-variant table whose Filter reads PASS (the rules of the
filter of the small-variant path; a row written for a call of the
duplication caller carries another label and is not taken) and that lie in
a gene with the germline role of the panel design. Every column of the
clinical table is kept. No other rule is applied and nothing is
interpreted: the reader decides.
"""),
        ('''__version__ = "0.2.0"
''',
         '''__version__ = "0.3.0"
'''),
        ('''    ap.add_argument("--table", required=True, type=Path, help="all-rows small-variant table (plain or compressed)")
''',
         '''    ap.add_argument("--table", required=True, type=Path, help="the clinical small-variant table (plain or compressed)")
'''),
        ('''        for need in (rules["gene_column"], gt_column, "Filter", "SYMBOL", "chrom", "pos", "ref", "alt"):
''',
         '''        for need in (rules["gene_column"], gt_column, "Filter", "Gene", "Chr", "Start", "Ref", "Alt"):
'''),
        ('''            gene = genes.get(row["SYMBOL"].upper(), {})
''',
         '''            gene = genes.get(row["Gene"].upper(), {})
'''),
        ('''                (row["chrom"], row["pos"], row["ref"], row["alt"]), phase, why_none)
''',
         '''                (row["Chr"], row["Start"], row["Ref"], row["Alt"]), phase, why_none)
'''),
    ],
    "bin/check_expected_variants.py": [
        ('''__version__ = "0.3.0"
SHOW = ["chrom", "pos", "ref", "alt", "SYMBOL", "HGVSp", "Consequence", "CALLED_BY",
        "best_alt_reads", "best_depth", "best_allele_fraction", "Filter"]
''',
         '''__version__ = "0.4.0"
SHOW = ["Chr", "Start", "Ref", "Alt", "Gene", "HGVSp", "Consequence", "Callers",
        "ALT_COUNT", "REF_COUNT", "VAF_pct", "Filter"]
'''),
        ('''                hits = [r for r in rows if (r["chrom"], r["pos"], r["ref"], r["alt"]) ==
''',
         '''                hits = [r for r in rows if (r["Chr"], r["Start"], r["Ref"], r["Alt"]) ==
'''),
        ('''                hits = [r for r in rows if r.get("SYMBOL") == g and
''',
         '''                hits = [r for r in rows if r.get("Gene") == g and
'''),
    ],
    "tests/test_germline_candidates.py": [
        ("""  2. the same two rules as the PASS table: a marked gene's row labelled
     common or non-exonic does not enter; nothing else decides
""",
         """  2. a marked gene's row with another label than PASS does not enter (a
     common polymorphism, a row written for a duplication call); nothing
     else decides
"""),
        ('''    head = ["sample", "chrom", "pos", "ref", "alt", "CALLED_BY", "one_GT", "two_GT", "SYMBOL", "marked", "Filter",
            "max_population_frequency"]
''',
         '''    head = ["Sample", "Chr", "Start", "Ref", "Alt", "Callers", "one_GT", "two_GT", "Gene", "marked", "Filter",
            "max_population_frequency"]
'''),
        ('''        ["S", "chrT", "150", base(150), other(150), "One", "0/1", ".", "GENEB", "yes", "common", "0.4"],
        ["S", "chrT", "160", base(160), other(160), "One", "0/1", ".", "GENEB", "yes", "non-exonic", "."],
''',
         '''        ["S", "chrT", "150", base(150), other(150), "One", "0/1", ".", "GENEB", "yes", "COMMON_POLYMORPHISM", "0.4"],
        ["S", "chrT", "160", base(160), other(160), "One", "0/1", ".", "GENEB", "yes", "PASS_MADEUP_ITD", "."],
'''),
        ('''        return p, ({r["pos"]: r for r in table(tmp / out)} if p.returncode == 0 else {})
''',
         '''        return p, ({r["Start"]: r for r in table(tmp / out)} if p.returncode == 0 else {})
'''),
        ('''    check("common and non-exonic rows of a marked gene do not enter", "150" not in g and "160" not in g)
''',
         '''    check("a row of a marked gene with another label than PASS does not enter", "150" not in g and "160" not in g)
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "small_variant_readers_v1", ".readers.bak", EDITS))
