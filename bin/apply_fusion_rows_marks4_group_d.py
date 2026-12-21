#!/usr/bin/env python3
"""
apply_fusion_rows_marks4_group_d.py

Group D of the review table, accepted by the laboratory on 21 Dec 2026: pairs
and an anchor that were listed twice are listed once.

  D02  KMT2A, MLLT10    the ALL row is removed. The BOTH row came first and
                        always won; its notes now carry what the ALL row
                        said (T-ALL, <2%, HOXA activation).
  D03  ETV6, NTRK3      one row, disease BOTH, entity "ETV6::NTRK3: Ph-like
                        B-ALL (other kinase) or myeloid neoplasm with
                        kinase fusion". There was an AML row and an ALL row
                        (NTRK3, ETV6); on aWGS_AL_v2 the AML row won and an
                        ALL sample was reported as a myeloid neoplasm.
  D04  MEF2D, CSF1R     one row, entity "B-ALL with MEF2D rearrangement;
                        CSF1R fusion, ABL-class". CSF1R, MEF2D is removed.
  D05  PAX5, JAK2       one row, entity "B-ALL, PAX5alt / Ph-like overlap,
                        JAK-class". JAK2, PAX5 is removed.
  D07  CRLF2 anchor     the first of two identical rows is removed.

Which row named a junction used to depend on file order. The nine
exceptions that held these duplicates open in the gate are removed
(aWGS_AL_v2: four pairs and the anchor; legacy ALL: three pairs and the
anchor).

Legacy panels: D03 changes the entity text of ETV6::NTRK3 on the legacy
AML panel and the band of its name on the legacy ALL panel. The
laboratory accepted the merge as proposed, with that stated.

Usage
-----
    python3 bin/apply_fusion_rows_marks4_group_d.py --check
    python3 bin/apply_fusion_rows_marks4_group_d.py
    python3 bin/apply_fusion_rows_marks4_group_d.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# assets/al_fusion_dictionary.tsv
EDITS_0 = [
    ('KMT2A\tMLLT10\tt(10;11)(p12;q23.3)\tBOTH\tdefining\t1-2%\tKMT2A-rearranged\t\tWHO-5; ELN 2022\tAF10; ELN adverse\t\n',
     'KMT2A\tMLLT10\tt(10;11)(p12;q23.3)\tBOTH\tdefining\t1-2%\tKMT2A-rearranged\t\tWHO-5; ELN 2022\tAF10; ELN adverse. In T-ALL: <2%, with HOXA activation. Until 21 Dec 2026 a second row said that for ALL (review table D02); it could never be chosen, because this row comes first and covers both diseases\t\n'),
    ('KMT2A\tMLLT10\tt(10;11)(p12;q23.3)\tALL\tdefining\t<2% T-ALL\tT-ALL with KMT2A rearrangement\t\tWHO-5\tHOXA activation\t\n',
     ''),
    ('ETV6\tNTRK3\tt(12;15)(p13.2;q25)\tAML\tactionable\trare\tkinase-fusion myeloid neoplasm\t\tPMID:9736674\tTRK-inhibitor sensitive\t\n',
     'ETV6\tNTRK3\tt(12;15)(p13.2;q25)\tBOTH\tactionable\trare\tETV6::NTRK3: Ph-like B-ALL (other kinase) or myeloid neoplasm with kinase fusion\t\tPMID:9736674; WHO-5\tTRK-inhibitor sensitive; tumour-agnostic approval. One row since 21 Dec 2026 (review table D03). There were two: ETV6, NTRK3 for AML and NTRK3, ETV6 for ALL, the latter named t(12;15)(p13;q25). On aWGS_AL_v2 every row applies, so the AML row won and an ALL sample was reported as a myeloid neoplasm\t\n'),
    ('NTRK3\tETV6\tt(12;15)(p13;q25)\tALL\tactionable\t\tPh-like B-ALL, other kinase\t\tWHO-5\tTRK-inhibitor sensitive; tumour-agnostic approval\t\n',
     ''),
    ('MEF2D\tCSF1R\tt(1;5)(q22;q32)\tALL\tactionable\t<1%\tB-ALL with MEF2D rearrangement\t\tWHO-5\tkinase partner; TKI rationale\t\n',
     'MEF2D\tCSF1R\tt(1;5)(q22;q32)\tALL\tactionable\t<1%\tB-ALL with MEF2D rearrangement; CSF1R fusion, ABL-class\t\tWHO-5\tkinase partner; TKI rationale. One row since 21 Dec 2026 (review table D04); a second row, CSF1R, MEF2D, gave the entity as Ph-like B-ALL, ABL-class, and never won\t\n'),
    ('CSF1R\tMEF2D\tt(1;5)(q22;q32)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\t\tWHO-5\t\t\n',
     ''),
    ("PAX5\tJAK2\tinv(9)(p13.2p24.1)\tALL\tactionable\t\tB-ALL, PAX5alt / Ph-like overlap\t\tWHO-5; doi:10.1056/NEJMoa1403088 (Roberts 2014)\tJAK-class kinase partner. Name inferred from gene orientation: PAX5 (9p13.2, minus strand) and JAK2 (9p24.1, plus strand) are on opposite strands, an inversion. PAX5 is the 5' gene (Roberts 2014, Table 1, author manuscript read), which gives no mechanism. Until 21 Dec 2026 the name was t(9;9)(p13;p24)\t\n",
     "PAX5\tJAK2\tinv(9)(p13.2p24.1)\tALL\tactionable\t\tB-ALL, PAX5alt / Ph-like overlap, JAK-class\t\tWHO-5; doi:10.1056/NEJMoa1403088 (Roberts 2014)\tJAK-class kinase partner. Name inferred from gene orientation: PAX5 (9p13.2, minus strand) and JAK2 (9p24.1, plus strand) are on opposite strands, an inversion. PAX5 is the 5' gene (Roberts 2014, Table 1, author manuscript read), which gives no mechanism. Until 21 Dec 2026 the name was t(9;9)(p13;p24). Ruxolitinib rationale. One row since 21 Dec 2026 (review table D05); a second row, JAK2, PAX5, gave the entity as Ph-like B-ALL, JAK-class, and never won\t\n"),
    ('JAK2\tPAX5\tinv(9)(p13.2p24.1)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\t\tWHO-5\truxolitinib rationale. Name inferred from gene orientation, as in the row PAX5, JAK2, which this row repeats in the other order (review table D05, not yet marked). Until 21 Dec 2026 the name was t(9;9)(p24;p13)\t\n',
     ''),
]

# assets/al_fusion_anchors.tsv
EDITS_1 = [
    ('CRLF2\tkinase_JAK_class\tALL\tany\tIGH::CRLF2 or P2RY8::CRLF2.\n',
     ''),
]

# assets/panel_consistency_exceptions.tsv
EDITS_2 = [
    ('AL_v2\tdictionary_duplicate_pair\tKMT2A::MLLT10\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('AL_v2\tdictionary_duplicate_pair\tETV6::NTRK3\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('AL_v2\tdictionary_duplicate_pair\tMEF2D::CSF1R\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('AL_v2\tdictionary_duplicate_pair\tPAX5::JAK2\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('AL_v2\tanchor_duplicate\tCRLF2\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('ALL\tdictionary_duplicate_pair\tKMT2A::MLLT10\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('ALL\tdictionary_duplicate_pair\tMEF2D::CSF1R\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('ALL\tdictionary_duplicate_pair\tPAX5::JAK2\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
    ('ALL\tanchor_duplicate\tCRLF2\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: which of the two rows to keep.\n',
     ''),
]

# docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
EDITS_3 = [
    ("D02\tD existing rows: duplicates\tremove the second row\tdictionary\tKMT2A\tMLLT10\tt(10;11)(p12;q23.3)\tBOTH\tdefining\t\tKMT2A-rearranged\tWHO-5; ELN 2022 (row 43)\t\trows 43 (BOTH) and 200 (ALL, 'T-ALL with KMT2A rearrangement')\tRow 200 can never be chosen: row 43 comes first and covers both diseases.\t\n",
     "D02\tD existing rows: duplicates\tremove the second row\tdictionary\tKMT2A\tMLLT10\tt(10;11)(p12;q23.3)\tBOTH\tdefining\t\tKMT2A-rearranged\tWHO-5; ELN 2022 (row 43)\t\trows 43 (BOTH) and 200 (ALL, 'T-ALL with KMT2A rearrangement')\tRow 200 can never be chosen: row 43 comes first and covers both diseases.\taccept (laboratory, 21 Dec 2026). APPLIED. The ALL row is removed; its content (T-ALL, <2%, HOXA activation) is in the notes of the row that stays.\n"),
    ('D03\tD existing rows: duplicates\tmerge into one row\tdictionary\tETV6\tNTRK3\tt(12;15)(p13.2;q25)\tBOTH\tactionable\t\tETV6::NTRK3: Ph-like B-ALL (other kinase) or myeloid neoplasm with kinase fusion\tPMID:9736674; WHO-5 (the two rows)\t\trows 79 (AML) and 171 (ALL)\tOn AL_v2 every row applies, so the AML row wins and an ALL sample is reported as a myeloid neoplasm. Legacy panels: each sees only its own row, so the merged row changes their entity text; say if you would rather keep both rows and have me make the scope choose.\t\n',
     'D03\tD existing rows: duplicates\tmerge into one row\tdictionary\tETV6\tNTRK3\tt(12;15)(p13.2;q25)\tBOTH\tactionable\t\tETV6::NTRK3: Ph-like B-ALL (other kinase) or myeloid neoplasm with kinase fusion\tPMID:9736674; WHO-5 (the two rows)\t\trows 79 (AML) and 171 (ALL)\tOn AL_v2 every row applies, so the AML row wins and an ALL sample is reported as a myeloid neoplasm. Legacy panels: each sees only its own row, so the merged row changes their entity text; say if you would rather keep both rows and have me make the scope choose.\taccept (laboratory, 21 Dec 2026). APPLIED. One row, ETV6, NTRK3, disease BOTH, with the entity text above; the row NTRK3, ETV6 is removed. On the legacy AML panel the entity text of this pair changes with it, and on the legacy ALL panel the name gains a sub-band, t(12;15)(p13.2;q25); no stored junction carries the pair.\n'),
    ('D04\tD existing rows: duplicates\tmerge into one row\tdictionary\tMEF2D\tCSF1R\tt(1;5)(q22;q32)\tALL\tactionable\t\tB-ALL with MEF2D rearrangement; CSF1R fusion, ABL-class\tWHO-5 (both rows)\t\trows 111 and 154\t\t\n',
     'D04\tD existing rows: duplicates\tmerge into one row\tdictionary\tMEF2D\tCSF1R\tt(1;5)(q22;q32)\tALL\tactionable\t\tB-ALL with MEF2D rearrangement; CSF1R fusion, ABL-class\tWHO-5 (both rows)\t\trows 111 and 154\t\taccept (laboratory, 21 Dec 2026). APPLIED. One row, MEF2D, CSF1R, with the entity text above; the row CSF1R, MEF2D is removed.\n'),
    ('D05\tD existing rows: duplicates\tmerge into one row\tdictionary\tPAX5\tJAK2\tinv(9)(p13.2p24.1)\tALL\tactionable\t\tB-ALL, PAX5alt / Ph-like overlap, JAK-class\tWHO-5 (both rows)\t\trows 135 and 156\tThe name is the one marked in G12 on 21 Dec 2026; both rows carry it. What is left to decide here is only that one row goes.\t\n',
     'D05\tD existing rows: duplicates\tmerge into one row\tdictionary\tPAX5\tJAK2\tinv(9)(p13.2p24.1)\tALL\tactionable\t\tB-ALL, PAX5alt / Ph-like overlap, JAK-class\tWHO-5 (both rows)\t\trows 135 and 156\tThe name is the one marked in G12 on 21 Dec 2026; both rows carry it. What is left to decide here is only that one row goes.\taccept (laboratory, 21 Dec 2026). APPLIED. One row, PAX5, JAK2, with the entity text above; the row JAK2, PAX5 is removed.\n'),
    ('D07\tD existing rows: duplicates\tremove the second row\tanchors\tCRLF2\t\t\tALL\tkinase_JAK_class\t\t\t\t\tanchor rows 23 and 53, same class and scope\tKeep the fuller note of row 53.\t\n',
     'D07\tD existing rows: duplicates\tremove the second row\tanchors\tCRLF2\t\t\tALL\tkinase_JAK_class\t\t\t\t\tanchor rows 23 and 53, same class and scope\tKeep the fuller note of row 53.\taccept (laboratory, 21 Dec 2026). APPLIED. The first of the two CRLF2 anchor rows is removed; the row with the fuller note stays.\n'),
]

EDITS = {
    'assets/al_fusion_dictionary.tsv': EDITS_0,
    'assets/al_fusion_anchors.tsv': EDITS_1,
    'assets/panel_consistency_exceptions.tsv': EDITS_2,
    'docs/PHASE1_PROPOSED_FUSION_ROWS.tsv': EDITS_3,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'fusion_rows_marks4_group_d_v1',
                          '.marks4d.bak', EDITS))
