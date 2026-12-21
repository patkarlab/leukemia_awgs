#!/usr/bin/env python3
"""
apply_fusion_rows_marks1_named_pairs.py

Two named pairs enter the fusion dictionary, as marked by the laboratory on
21 Dec 2026 in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv (rows A09 and A20).

What is added
-------------
  RARA, NABP1   t(2;17)(q32.3;q21.2), AML, defining,
                "APL with other RARA rearrangement".
                Source: doi:10.1182/blood-2012-04-423129 (Won 2013), which
                reports the fusion as OBFC2A::RARA; NABP1 is the current
                symbol of OBFC2A. The proposal read NABP1::RARG, after the
                design summary; the laboratory marked that pairing an error
                and changed the row to RARA. Tier and entity follow the
                five existing rows of variant RARA partners. The band of
                NABP1 is read from the T2T cytoband file.
  IKZF2, NOTCH1 t(2;9)(q34;q34.3), ALL, emerging,
                "T-LBL with NOTCH1 fusion (provisional)".
                Source: none published was found. The laboratory accepted
                the row at emerging tier with its source marked as a new
                fusion; the reference column reads panel:new_fusion, the
                form the table already uses for a designation of the panel
                design. Entity text from the design summary. The name is
                written from the T2T bands of the two genes.

Effect
------
On aWGS_AL_v2 a RARA junction is already reported through the RARA anchor;
the row gives it its name and tier when the partner is NABP1. IKZF2 and
NOTCH1 have no anchor, so an IKZF2::NOTCH1 junction was not reported at all
and now is.

The legacy panels do not carry NABP1 (AML) or either gene of the second
pair (ALL). As decided, the two rows are listed as exceptions for those
panels in assets/panel_consistency_exceptions.tsv, and legacy output stays
as it was.

Also changed
------------
  tests/test_fusion_labels.py           two junctions placed from the gene
                                        coordinates must be named
  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv  the two marks, and a header note on
                                        the first batch of marks and on rows
                                        proposed without a name

Usage
-----
    python3 bin/apply_fusion_rows_marks1_named_pairs.py --check
    python3 bin/apply_fusion_rows_marks1_named_pairs.py
    python3 bin/apply_fusion_rows_marks1_named_pairs.py --revert

Backup: <file>.marks1pairs.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# The rows go after the last row of each table, which is the expected text.
DICTIONARY = [
    ('MYC\tTRA_TRD_locus\tt(8;14)(q24;q11.2)\tALL\tdefining\t<1% T-ALL\tT-ALL with MYC rearrangement\t\tWHO-5\t\t\n',
     "MYC\tTRA_TRD_locus\tt(8;14)(q24;q11.2)\tALL\tdefining\t<1% T-ALL\tT-ALL with MYC rearrangement\t\tWHO-5\t\t\nRARA\tNABP1\tt(2;17)(q32.3;q21.2)\tAML\tdefining\t\tAPL with other RARA rearrangement\t\tdoi:10.1182/blood-2012-04-423129 (Won 2013, as OBFC2A::RARA)\tvariant APL. NABP1 is the current symbol of OBFC2A. Band of NABP1 from the T2T cytoband file; tier and entity as the other variant RARA rows.\t\nIKZF2\tNOTCH1\tt(2;9)(q34;q34.3)\tALL\temerging\t\tT-LBL with NOTCH1 fusion (provisional)\t\tpanel:new_fusion\tNew fusion, the laboratory's designation; no publication found. Entity text from the design summary. Name written from the T2T bands of the two genes.\t\n"),
]

EXCEPTIONS = [
    ('ALL\tanchor_duplicate\tCRLF2\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     'ALL\tanchor_duplicate\tCRLF2\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\nAML\tdictionary_not_callable\tRARA::NABP1 (AML)\tRow added for aWGS_AL_v2 (review table, marks of 21 Dec 2026). NABP1 is not on the legacy AML panel, so the pair cannot be named there. Legacy panel, kept for reanalysis only; its output stays as it was.\nALL\tdictionary_not_callable\tIKZF2::NOTCH1 (ALL)\tRow added for aWGS_AL_v2 (review table, marks of 21 Dec 2026). Neither gene is on the legacy ALL panel, so the pair cannot be named there. Legacy panel, kept for reanalysis only; its output stays as it was.\n'),
]

REVIEW_TABLE = [
    ('# 17 (ALL) findings, because those panels do not carry the genes; I will list them as exceptions for the legacy\n# panels, which leaves legacy output as it is, unless you say otherwise.\n',
     '# 17 (ALL) findings, because those panels do not carry the genes; I will list them as exceptions for the legacy\n# panels, which leaves legacy output as it is, unless you say otherwise.\n#\n# Marks received on 21 Dec 2026 (first batch): A09, A20, C04, C05, C07, E04. Each is written in the decision column\n# with what was applied. Also decided: new rows that a legacy panel cannot name are listed as exceptions for that\n# panel. Marks on the other rows are still to come.\n# A row needs a name: the annotator reports a junction matched by a nameless row as unnamed, and the gate now\n# refuses such a row. Proposals without a name (A04 to A08, A10, A16) will, when accepted, get a t(a;b)(band;band)\n# name from the T2T bands of the two genes if they lie on different chromosomes; for two genes on one chromosome\n# (A07, A16) I will ask, because the notation depends on the rearrangement.\n'),
    ('A09\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tNABP1\tRARG\t\tAML\t\t\t\tdesign 5.1 names NABP1 as a RARG partner\tI found no publication of NABP1 with RARG. NABP1 is the current symbol of OBFC2A, and OBFC2A::RARA is published: doi:10.1182/blood-2012-04-423129 (Won 2013), title names the fusion.\tno row for NABP1 with either receptor; NABP1::RARA would be reported through the RARA anchor, unnamed\tThe design summary and the literature disagree, so I ask: is the intended pair NABP1::RARA? If yes I add that row, written like the other variant RARA rows, and no RARG row.\t\n',
     'A09\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tNABP1\tRARG\t\tAML\t\t\t\tdesign 5.1 names NABP1 as a RARG partner\tI found no publication of NABP1 with RARG. NABP1 is the current symbol of OBFC2A, and OBFC2A::RARA is published: doi:10.1182/blood-2012-04-423129 (Won 2013), title names the fusion.\tno row for NABP1 with either receptor; NABP1::RARA would be reported through the RARA anchor, unnamed\tThe design summary and the literature disagree, so I ask: is the intended pair NABP1::RARA? If yes I add that row, written like the other variant RARA rows, and no RARG row.\tchange: NABP1::RARA; the RARG pairing in the design summary is an error (laboratory, 21 Dec 2026). APPLIED as RARA, NABP1, t(2;17)(q32.3;q21.2), defining, source Won 2013; tier and entity follow the other variant RARA rows.\n'),
    ('A20\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tIKZF2\tNOTCH1\t\tALL\t\t\t\tdesign 5.3\tdesign summary only; I found no publication\tno row\tI found no publication naming this pair. If you have the source I add the row; with anchor C08 the junction would be reported without a name.\t\n',
     'A20\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tIKZF2\tNOTCH1\t\tALL\t\t\t\tdesign 5.3\tdesign summary only; I found no publication\tno row\tI found no publication naming this pair. If you have the source I add the row; with anchor C08 the junction would be reported without a name.\taccept: emerging tier, source marked new fusion (laboratory, 21 Dec 2026). APPLIED with the name t(2;9)(q34;q34.3), written from the T2T bands of the two genes, and the entity text of the design summary.\n'),
]

LABEL_TEST = [
    ('''         p.outside("BCL11B", 1_000_000), p.outside("TLX3", 30000)),
    ]:
''',
     '''         p.outside("BCL11B", 1_000_000), p.outside("TLX3", 30000)),
        ("NABP1 with RARA", p.inside("NABP1"), p.inside("RARA")),
        ("IKZF2 with NOTCH1", p.inside("IKZF2"), p.inside("NOTCH1")),
    ]:
'''),
]

EDITS = {
    "assets/al_fusion_dictionary.tsv": DICTIONARY,
    "assets/panel_consistency_exceptions.tsv": EXCEPTIONS,
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": REVIEW_TABLE,
    "tests/test_fusion_labels.py": LABEL_TEST,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "fusion_rows_marks1_named_pairs_v1",
                          ".marks1pairs.bak", EDITS))
