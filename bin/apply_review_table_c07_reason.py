#!/usr/bin/env python3
"""
apply_review_table_c07_reason.py

The reason for deferring the PTK2B anchor, as the laboratory gave it on
21 Dec 2026, recorded on row C07 of the review table.

The anchor stays deferred to phase 3. The earlier reason, that it should
land with the derived exclusion list, rested on my statement that its
junctions recur across samples; they recur only across analyses of one
patient. The laboratory's reason is different: four of six patients cannot
all carry a PTK2B rearrangement, so the anchor as it stands would put a
false call on most reports.

The fix in phase 3 is an evidence rule for anchor-only junctions (support
counted as distinct molecules, more than one caller), not the exclusion
list. The four PTK2B junctions, and the KAT6A and NPM1 ones (C04, C05,
whose anchors are in the table), are its test cases. Their stored rows,
with reads and callers, are kept outside the repository, in the directory
of the regression baselines, because the coordinates are patient-derived;
row C07 names the file.

What the cases show today, also written on the row: each PTK2B junction
has 2 reads and two or three callers in every analysis that has it, so
"more than one caller" alone would not remove them; the KAT6A junction has
1 read and the NPM1 junction 2, each from one caller.

Only docs/PHASE1_PROPOSED_FUSION_ROWS.tsv changes (rows C04, C05, C07).

Usage
-----
    python3 bin/apply_review_table_c07_reason.py --check
    python3 bin/apply_review_table_c07_reason.py
    python3 bin/apply_review_table_c07_reason.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": [
        ("C07\tC new anchor\tadd anchor\tanchors\tPTK2B\t\t\tALL\tkinase_ABL_class\t\t\tdoi:10.1056/nejmoa1403088 (Roberts 2014); doi:10.1200/jco.2016.69.0073 (Roberts 2017); design 5.2\tfound by full-text search only; I have not read the paper\tno anchor\tThe design lists PTK2B with the ABL-class kinases; the existing PTK2B::STAG2 row says 'other kinase'. Tell me which class you want; the two should agree. REPLAY PREVIEW, per patient (corrected 21 Dec 2026): the anchor newly reports four junctions, each in one patient only, in four of the six patients: chr5:36.08 Mb, chr5:171.99 Mb, chr22:36.69 Mb and chrX:88.19 Mb, each joined to PTK2B at chr8:27.65 to 27.71 Mb, each with 2 supporting reads. They make 31 rows because a junction is listed from both ends, by more than one caller, in up to three analyses of the same patient. No junction recurs between patients. My earlier wording, 'four positions that recur across samples', was wrong in what it implied: an exclusion list built from positions that recur between patients would remove none of the four. On the legacy ALL panel as run: 22 rows gained, and 9 TLX3-anchor rows gain PTK2B beside it.\tdefer to phase 3, to land with the exclusion list; the class is kinase_other, not kinase_ABL_class (laboratory, 21 Dec 2026). NOT APPLIED in phase 1. NOTE of 21 Dec 2026: the replay figures put forward for this deferral are restated per patient in the note; none of the four junctions recurs between patients, so the deferral may want another look.\n",
         "C07\tC new anchor\tadd anchor\tanchors\tPTK2B\t\t\tALL\tkinase_ABL_class\t\t\tdoi:10.1056/nejmoa1403088 (Roberts 2014); doi:10.1200/jco.2016.69.0073 (Roberts 2017); design 5.2\tfound by full-text search only; I have not read the paper\tno anchor\tThe design lists PTK2B with the ABL-class kinases; the existing PTK2B::STAG2 row says 'other kinase'. Tell me which class you want; the two should agree. REPLAY PREVIEW, per patient (corrected 21 Dec 2026): the anchor newly reports four junctions, each in one patient only, in four of the six patients: chr5:36.08 Mb, chr5:171.99 Mb, chr22:36.69 Mb and chrX:88.19 Mb, each joined to PTK2B at chr8:27.65 to 27.71 Mb, each with 2 supporting reads. They make 31 rows because a junction is listed from both ends, by more than one caller, in up to three analyses of the same patient. No junction recurs between patients. My earlier wording, 'four positions that recur across samples', was wrong in what it implied: an exclusion list built from positions that recur between patients would remove none of the four. On the legacy ALL panel as run: 22 rows gained, and 9 TLX3-anchor rows gain PTK2B beside it.\tstays deferred to phase 3; the class is kinase_other, not kinase_ABL_class (laboratory, 21 Dec 2026). NOT APPLIED in phase 1. REASON, as the laboratory gave it on 21 Dec 2026 in place of the earlier one: four of six patients cannot all carry a PTK2B rearrangement, so the anchor as it stands would put a false call on most reports. The fix in phase 3 is an evidence rule for anchor-only junctions (support counted as distinct molecules, more than one caller), not the exclusion list. These four junctions, and the KAT6A and NPM1 ones (C04, C05), are kept as its test cases: every stored row with its reads and callers is in /goast/leukemia_awgs_regression/phase3_anchor_only_cases.tsv, outside the repository because the coordinates are patient-derived. What the cases show today: each PTK2B junction has 2 reads and is found by two or three callers in every analysis that has it, so 'more than one caller' alone would not remove them and the count of molecules has to; the KAT6A junction has 1 read and the NPM1 junction 2 reads, each from one caller.\n"),
        ("C04\tC new anchor\tadd anchor (optional)\tanchors\tKAT6A\t\t\tAML\tpromiscuous_5prime\t\t\tCarapeti 1998, Esteyries 2008 (rows A02, A03); WHO-5 for KAT6A::CREBBP\tpaper found; its title names rearrangement of this gene\tno anchor; four partners named once A02 and A03 are in\tNeeded only for a partner outside CREBBP, EP300, NCOA2, NCOA3. REPLAY PREVIEW, per patient (corrected 21 Dec 2026): newly reports one junction (chr7:70.91 Mb joined to KAT6A) in one of the six patients, seen in 2 of that patient's 3 stored analyses with 1 read each (CuteSV).\taccept (laboratory, 21 Dec 2026). APPLIED.\n",
         "C04\tC new anchor\tadd anchor (optional)\tanchors\tKAT6A\t\t\tAML\tpromiscuous_5prime\t\t\tCarapeti 1998, Esteyries 2008 (rows A02, A03); WHO-5 for KAT6A::CREBBP\tpaper found; its title names rearrangement of this gene\tno anchor; four partners named once A02 and A03 are in\tNeeded only for a partner outside CREBBP, EP300, NCOA2, NCOA3. REPLAY PREVIEW, per patient (corrected 21 Dec 2026): newly reports one junction (chr7:70.91 Mb joined to KAT6A) in one of the six patients, seen in 2 of that patient's 3 stored analyses with 1 read each (CuteSV).\taccept (laboratory, 21 Dec 2026). APPLIED. Kept as a test case for the phase 3 evidence rule on anchor-only junctions (laboratory, 21 Dec 2026; see C07): one junction in one patient, 1 read, one caller.\n"),
        ("C05\tC new anchor\tadd anchor (optional)\tanchors\tNPM1\t\t\tAML\tpromiscuous_5prime\t\t\tMartelli 2021, Campregher 2016 (rows A04 to A06)\tpaper found; title names the gene and the rearrangement class, not this pair\tno anchor\tNeeded only for a partner outside MLF1, RARA, CCDC28A, RPP30, HAUS1. The exon 11 insertion is not a junction between two genes and is not affected. REPLAY PREVIEW, per patient (corrected 21 Dec 2026): newly reports one junction (chr2:64.92 Mb joined to NPM1) in one of the six patients, seen in 1 of that patient's 3 stored analyses with 2 reads (CuteSV).\taccept (laboratory, 21 Dec 2026). APPLIED.\n",
         "C05\tC new anchor\tadd anchor (optional)\tanchors\tNPM1\t\t\tAML\tpromiscuous_5prime\t\t\tMartelli 2021, Campregher 2016 (rows A04 to A06)\tpaper found; title names the gene and the rearrangement class, not this pair\tno anchor\tNeeded only for a partner outside MLF1, RARA, CCDC28A, RPP30, HAUS1. The exon 11 insertion is not a junction between two genes and is not affected. REPLAY PREVIEW, per patient (corrected 21 Dec 2026): newly reports one junction (chr2:64.92 Mb joined to NPM1) in one of the six patients, seen in 1 of that patient's 3 stored analyses with 2 reads (CuteSV).\taccept (laboratory, 21 Dec 2026). APPLIED. Kept as a test case for the phase 3 evidence rule on anchor-only junctions (laboratory, 21 Dec 2026; see C07): one junction in one patient, 2 reads, one caller.\n"),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "review_table_c07_reason_v1",
                          ".c07.bak", EDITS))
