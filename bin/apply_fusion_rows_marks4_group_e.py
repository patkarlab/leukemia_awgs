#!/usr/bin/env python3
"""
apply_fusion_rows_marks4_group_e.py

Group E of the review table, accepted by the laboratory on 21 Dec 2026 "as
proposed", with one condition: "Every match made by band must carry a
visible flag 'partner matched by band, not by gene'."

Dictionary: 23 rows whose partner is not on aWGS_AL_v2 get a partner_b_band
-------------------------------------------------------------------------
  E02  NUP98, JADE2      5q31.1
  E03  NUP98, BPTF       17q24.2
  E05  PDGFRB, GOLGA4     3p22.2
  E06  PDGFRB, HIP1       7q11.23
  E07  PDGFRB, RABEP1     17p13.2
  E08  PDGFRB, SPTBN1     2p16.2
  E09  PDGFRB, TP53BP1    15q15.3
  E10  PDGFRB, MYO18A     17q11.2
  E11  FGFR1, LRRFIP1    2q37.3
  E12  FGFR1, MYO18A     17q11.2
  E13  FLT3, MYO18A     17q11.2
  E14  FLT3, SPTBN1     2p16.2
  E15  ETV6, ROS1       6q22.1
  E16  ETV6, NTRK2      9q21.33
  E17  ETV6, NTRK1      1q23.1
  E18  IGH, ID4        6p22.3
  E19  PAX5, DACH2      Xq21.2
  E20  PAX5, POM121     7q11.23
  E21  PAX5, SOX5       12p12.1
  E22  JAK2, USP25      21q21.1
  E26  TRB_locus, LMO3       12p12.3
  E24  GATAD2A, HDAC9      7p21.1
  E25  PDGFRB, KANK1      9p24.3

E24 and E25 were written with the off-panel gene first (HDAC9, GATAD2A;
KANK1, PDGFRB). The band fallback is read for partner_b only, so the two
partners are swapped. The bands were computed, not typed: gene positions
from the RefSeq annotation of T2T-CHM13v2.0 (GCF_009914755.1) against
assets/chm13v2.0_cytobands_allchrs.bed; every gene lies in one band.
The name of a row keeps its published band where that differs (USP25 is
21q11 in the name and 21q21.1 on T2T; TP53BP1 15q22 and 15q15.3).

Until now each of these junctions was reported through its anchor without
a name, or, for GATAD2A, not at all.

The flag
--------
annotate_al_fusions.py 0.5.0 writes a new column, match_flag, beside
known_pair:

  partner matched by band, not by gene                         partial_band
  partner matched by band, not by gene (chromosome arm only)   partial_arm
  call type differs from the named rearrangement               type_mismatch
  (empty)                                                      a name given
                                                               by two genes

It holds for every band match, the twelve older band rows included (E28).
The IGV pages carry the column and the dashboard labels it 'Match flag'.

Gate
----
The 23 exceptions that held these rows open on aWGS_AL_v2 are removed.
E01 (NUP98, HOXA9), E23 (DGKH, ZFAND3) and E27 (the NTRK1, NTRK2 and ROS1
anchors) are standing exceptions; their reasons are rewritten as final.

Legacy panels
-------------
The legacy AML panel carries most of these partner genes. There the new
band does one thing: a junction of the anchor gene with a point in the
partner's band, outside the partner's own interval, now takes the row's
name as a flagged band match. No stored analysis was run on the legacy AML
panel, so this cannot be replayed.

Usage
-----
    python3 bin/apply_fusion_rows_marks4_group_e.py --check
    python3 bin/apply_fusion_rows_marks4_group_e.py
    python3 bin/apply_fusion_rows_marks4_group_e.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# assets/al_fusion_dictionary.tsv
EDITS_0 = [
    ('NUP98\tJADE2\tt(5;11)(q31;p15.4)\tAML\temerging\t<1%\tAML with NUP98 rearrangement\t\tPMID:26492932\tPHF15\t\n',
     'NUP98\tJADE2\tt(5;11)(q31;p15.4)\tAML\temerging\t<1%\tAML with NUP98 rearrangement\t5q31.1\tPMID:26492932\tPHF15. JADE2 is not on aWGS_AL_v2; partner_b_band 5q31.1 is its T2T band, added on 21 Dec 2026 (review table E02)\t\n'),
    ('NUP98\tBPTF\tt(11;17)(p15.4;q24.3)\tAML\temerging\t<1%\tAML with NUP98 rearrangement\t\tPMID:26492932\t\t\n',
     'NUP98\tBPTF\tt(11;17)(p15.4;q24.3)\tAML\temerging\t<1%\tAML with NUP98 rearrangement\t17q24.2\tPMID:26492932\tBPTF is not on aWGS_AL_v2; partner_b_band 17q24.2 is its T2T band, added on 21 Dec 2026 (review table E03)\t\n'),
    ('PDGFRB\tGOLGA4\tt(3;5)(p21;q32)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n',
     'PDGFRB\tGOLGA4\tt(3;5)(p21;q32)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t3p22.2\tWHO-5\tGOLGA4 is not on aWGS_AL_v2; partner_b_band 3p22.2 is its T2T band, added on 21 Dec 2026 (review table E05)\t\n'),
    ('PDGFRB\tHIP1\tt(5;7)(q32;q11.2)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n',
     'PDGFRB\tHIP1\tt(5;7)(q32;q11.2)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t7q11.23\tWHO-5\tHIP1 is not on aWGS_AL_v2; partner_b_band 7q11.23 is its T2T band, added on 21 Dec 2026 (review table E06)\t\n'),
    ('PDGFRB\tRABEP1\tt(5;17)(q32;p13)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n',
     'PDGFRB\tRABEP1\tt(5;17)(q32;p13)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t17p13.2\tWHO-5\tRABEP1 is not on aWGS_AL_v2; partner_b_band 17p13.2 is its T2T band, added on 21 Dec 2026 (review table E07)\t\n'),
    ('PDGFRB\tSPTBN1\tt(2;5)(p16;q32)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n',
     'PDGFRB\tSPTBN1\tt(2;5)(p16;q32)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t2p16.2\tWHO-5\tSPTBN1 is not on aWGS_AL_v2; partner_b_band 2p16.2 is its T2T band, added on 21 Dec 2026 (review table E08)\t\n'),
    ('PDGFRB\tTP53BP1\tt(5;15)(q32;q22)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n',
     'PDGFRB\tTP53BP1\tt(5;15)(q32;q22)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t15q15.3\tWHO-5\tTP53BP1 is not on aWGS_AL_v2; partner_b_band 15q15.3 is its T2T band, added on 21 Dec 2026 (review table E09)\t\n'),
    ('PDGFRB\tMYO18A\tt(5;17)(q32;q11)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n',
     'PDGFRB\tMYO18A\tt(5;17)(q32;q11)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t17q11.2\tWHO-5\tMYO18A is not on aWGS_AL_v2; partner_b_band 17q11.2 is its T2T band, added on 21 Dec 2026 (review table E10)\t\n'),
    ('FGFR1\tLRRFIP1\tt(2;8)(q37;p11.2)\tAML\tdefining\trare\tMLN with FGFR1 rearrangement\t\tWHO-5\t\t\n',
     'FGFR1\tLRRFIP1\tt(2;8)(q37;p11.2)\tAML\tdefining\trare\tMLN with FGFR1 rearrangement\t2q37.3\tWHO-5\tLRRFIP1 is not on aWGS_AL_v2; partner_b_band 2q37.3 is its T2T band, added on 21 Dec 2026 (review table E11)\t\n'),
    ('FGFR1\tMYO18A\tt(8;17)(p11.2;q11)\tAML\tdefining\trare\tMLN with FGFR1 rearrangement\t\tWHO-5\t\t\n',
     'FGFR1\tMYO18A\tt(8;17)(p11.2;q11)\tAML\tdefining\trare\tMLN with FGFR1 rearrangement\t17q11.2\tWHO-5\tMYO18A is not on aWGS_AL_v2; partner_b_band 17q11.2 is its T2T band, added on 21 Dec 2026 (review table E12)\t\n'),
    ('FLT3\tMYO18A\tt(13;17)\tAML\tactionable\trare\tMLN with FLT3 rearrangement\t\tWHO-5\t\t\n',
     'FLT3\tMYO18A\tt(13;17)\tAML\tactionable\trare\tMLN with FLT3 rearrangement\t17q11.2\tWHO-5\tMYO18A is not on aWGS_AL_v2; partner_b_band 17q11.2 is its T2T band, added on 21 Dec 2026 (review table E13)\t\n'),
    ('FLT3\tSPTBN1\tt(2;13)\tAML\tactionable\trare\tMLN with FLT3 rearrangement\t\tWHO-5\t\t\n',
     'FLT3\tSPTBN1\tt(2;13)\tAML\tactionable\trare\tMLN with FLT3 rearrangement\t2p16.2\tWHO-5\tSPTBN1 is not on aWGS_AL_v2; partner_b_band 2p16.2 is its T2T band, added on 21 Dec 2026 (review table E14)\t\n'),
    ('ETV6\tROS1\tt(6;12)\tAML\tactionable\trare\tkinase-fusion myeloid neoplasm\t\tPMID:22323482\t\t\n',
     'ETV6\tROS1\tt(6;12)\tAML\tactionable\trare\tkinase-fusion myeloid neoplasm\t6q22.1\tPMID:22323482\tROS1 is not on aWGS_AL_v2; partner_b_band 6q22.1 is its T2T band, added on 21 Dec 2026 (review table E15)\t\n'),
    ('ETV6\tNTRK2\tt(9;12)\tAML\tactionable\trare\tkinase-fusion myeloid neoplasm\t\tPMID:22323482\t\t\n',
     'ETV6\tNTRK2\tt(9;12)\tAML\tactionable\trare\tkinase-fusion myeloid neoplasm\t9q21.33\tPMID:22323482\tNTRK2 is not on aWGS_AL_v2; partner_b_band 9q21.33 is its T2T band, added on 21 Dec 2026 (review table E16)\t\n'),
    ('ETV6\tNTRK1\tt(1;12)\tAML\tactionable\trare\tkinase-fusion myeloid neoplasm\t\tPMID:22323482\t\t\n',
     'ETV6\tNTRK1\tt(1;12)\tAML\tactionable\trare\tkinase-fusion myeloid neoplasm\t1q23.1\tPMID:22323482\tNTRK1 is not on aWGS_AL_v2; partner_b_band 1q23.1 is its T2T band, added on 21 Dec 2026 (review table E17)\t\n'),
    ('IGH\tID4\tt(6;14)(p22;q32)\tALL\temerging\t<1%\tB-ALL with IGH::ID4\t\tPMID:22160010\t\t\n',
     'IGH\tID4\tt(6;14)(p22;q32)\tALL\temerging\t<1%\tB-ALL with IGH::ID4\t6p22.3\tPMID:22160010\tID4 is not on aWGS_AL_v2; partner_b_band 6p22.3 is its T2T band, added on 21 Dec 2026 (review table E18)\t\n'),
    ('PAX5\tDACH2\tt(X;9)(q21;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\t\tWHO-5\t\t\n',
     'PAX5\tDACH2\tt(X;9)(q21;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\tXq21.2\tWHO-5\tDACH2 is not on aWGS_AL_v2; partner_b_band Xq21.2 is its T2T band, added on 21 Dec 2026 (review table E19)\t\n'),
    ('PAX5\tPOM121\tt(7;9)(q11;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\t\tWHO-5\t\t\n',
     'PAX5\tPOM121\tt(7;9)(q11;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\t7q11.23\tWHO-5\tPOM121 is not on aWGS_AL_v2; partner_b_band 7q11.23 is its T2T band, added on 21 Dec 2026 (review table E20)\t\n'),
    ('PAX5\tSOX5\tt(9;12)(p13;p12)\tALL\tdefining\t\tB-ALL, PAX5alt\t\tWHO-5\t\t\n',
     'PAX5\tSOX5\tt(9;12)(p13;p12)\tALL\tdefining\t\tB-ALL, PAX5alt\t12p12.1\tWHO-5\tSOX5 is not on aWGS_AL_v2; partner_b_band 12p12.1 is its T2T band, added on 21 Dec 2026 (review table E21)\t\n'),
    ('JAK2\tUSP25\tt(9;21)(p24;q11)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\t\tWHO-5\t\t\n',
     'JAK2\tUSP25\tt(9;21)(p24;q11)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\t21q21.1\tWHO-5\tUSP25 is not on aWGS_AL_v2; partner_b_band 21q21.1 is its T2T band, added on 21 Dec 2026 (review table E22)\t\n'),
    ('TRB_locus\tLMO3\tt(7;12)(q34;p12)\tALL\temerging\t<1% T-ALL\tT-ALL with LMO3 rearrangement\t\tPMID:28671688\t\t\n',
     'TRB_locus\tLMO3\tt(7;12)(q34;p12)\tALL\temerging\t<1% T-ALL\tT-ALL with LMO3 rearrangement\t12p12.3\tPMID:28671688\tLMO3 is not on aWGS_AL_v2; partner_b_band 12p12.3 is its T2T band, added on 21 Dec 2026 (review table E26)\t\n'),
    ('HDAC9\tGATAD2A\tt(7;19)\tALL\temerging\t\tPh-like B-ALL, other kinase\t\tPMID:25207766\t\t\n',
     'GATAD2A\tHDAC9\tt(7;19)\tALL\temerging\t\tPh-like B-ALL, other kinase\t7p21.1\tPMID:25207766\tHDAC9 is not on aWGS_AL_v2. Until 21 Dec 2026 the row was written HDAC9, GATAD2A; the band fallback is read for partner_b only, so the partners were swapped and HDAC9 given its T2T band, 7p21.1 (review table E24)\t\n'),
    ('KANK1\tPDGFRB\tt(5;9)(q32;p24)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\t\tPMID:25207766\t\t\n',
     'PDGFRB\tKANK1\tt(5;9)(q32;p24)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\t9p24.3\tPMID:25207766\tKANK1 is not on aWGS_AL_v2. Until 21 Dec 2026 the row was written KANK1, PDGFRB; the band fallback is read for partner_b only, so the partners were swapped and KANK1 given its T2T band, 9p24.3 (review table E25)\t\n'),
]

# assets/panel_consistency_exceptions.tsv
EDITS_1 = [
    ('AL_v2\tdictionary_not_callable\tNUP98::JADE2 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tNUP98::BPTF (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPDGFRB::GOLGA4 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPDGFRB::HIP1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPDGFRB::RABEP1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPDGFRB::SPTBN1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPDGFRB::TP53BP1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPDGFRB::MYO18A (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tFGFR1::LRRFIP1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tFGFR1::MYO18A (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tFLT3::MYO18A (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tFLT3::SPTBN1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tETV6::ROS1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tETV6::NTRK2 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tETV6::NTRK1 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tIGH::ID4 (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPAX5::DACH2 (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPAX5::POM121 (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tPAX5::SOX5 (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tJAK2::USP25 (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tTRB_locus::LMO3 (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tHDAC9::GATAD2A (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tKANK1::PDGFRB (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     ''),
    ('AL_v2\tdictionary_not_callable\tNUP98::HOXA9 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     'AL_v2\tdictionary_not_callable\tNUP98::HOXA9 (AML)\tAccepted by the laboratory on 21 Dec 2026 (review table, row E01) as a standing exception. On aWGS_AL_v2 the HOXA genes are one panel entry, HOXA_cluster, and the row NUP98, HOXA_cluster names this junction. The HOXA9 row stays for the legacy AML panel.\n'),
    ('AL_v2\tdictionary_not_callable\tDGKH::ZFAND3 (ALL)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     'AL_v2\tdictionary_not_callable\tDGKH::ZFAND3 (ALL)\tAccepted by the laboratory on 21 Dec 2026 (review table, row E23) as a standing exception. Neither gene is on aWGS_AL_v2, so the junction is not sequenced on target and cannot be named. The row stays as a record of the published fusion.\n'),
    ('AL_v2\tanchor_off_panel\tNTRK1\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: the gene is not on aWGS_AL_v2, so the anchor cannot fire.\n',
     'AL_v2\tanchor_off_panel\tNTRK1\tAccepted by the laboratory on 21 Dec 2026 (review table, row E27) as a standing exception. The gene is not on aWGS_AL_v2, so the anchor cannot fire there. It is on the legacy AML panel, so the row stays. On aWGS_AL_v2 its ETV6 fusion is named through the band of the row ETV6, NTRK1.\n'),
    ('AL_v2\tanchor_off_panel\tNTRK2\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: the gene is not on aWGS_AL_v2, so the anchor cannot fire.\n',
     'AL_v2\tanchor_off_panel\tNTRK2\tAccepted by the laboratory on 21 Dec 2026 (review table, row E27) as a standing exception. The gene is not on aWGS_AL_v2, so the anchor cannot fire there. It is on the legacy AML panel, so the row stays. On aWGS_AL_v2 its ETV6 fusion is named through the band of the row ETV6, NTRK2.\n'),
    ('AL_v2\tanchor_off_panel\tROS1\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: the gene is not on aWGS_AL_v2, so the anchor cannot fire.\n',
     'AL_v2\tanchor_off_panel\tROS1\tAccepted by the laboratory on 21 Dec 2026 (review table, row E27) as a standing exception. The gene is not on aWGS_AL_v2, so the anchor cannot fire there. It is on the legacy AML panel, so the row stays. On aWGS_AL_v2 its ETV6 fusion is named through the band of the row ETV6, ROS1.\n'),
]

# docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
EDITS_2 = [
    ('E02\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tNUP98\tJADE2\tt(5;11)(q31;p15.4)\tAML\temerging\t\tAML with NUP98 rearrangement\tPMID:26492932\t\tpanel consistency: dictionary_not_callable\tJADE2 is off the panel. NUP98 is an anchor, so the junction is reported today, without this name.\t\n',
     "E02\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tNUP98\tJADE2\tt(5;11)(q31;p15.4)\tAML\temerging\t\tAML with NUP98 rearrangement\tPMID:26492932\t\tpanel consistency: dictionary_not_callable\tJADE2 is off the panel. NUP98 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 5q31.1, the T2T band of JADE2. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E03\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tNUP98\tBPTF\tt(11;17)(p15.4;q24.3)\tAML\temerging\t\tAML with NUP98 rearrangement\tPMID:26492932\t\tpanel consistency: dictionary_not_callable\tBPTF is off the panel. NUP98 is an anchor, so the junction is reported today, without this name.\t\n',
     "E03\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tNUP98\tBPTF\tt(11;17)(p15.4;q24.3)\tAML\temerging\t\tAML with NUP98 rearrangement\tPMID:26492932\t\tpanel consistency: dictionary_not_callable\tBPTF is off the panel. NUP98 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 17q24.2, the T2T band of BPTF. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ("E05\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tGOLGA4\tt(3;5)(p21;q32)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tGOLGA4 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(5;3)(q32;p21).\t\n",
     "E05\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tGOLGA4\tt(3;5)(p21;q32)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tGOLGA4 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(5;3)(q32;p21).\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 3p22.2, the T2T band of GOLGA4. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E06\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tHIP1\tt(5;7)(q32;q11.2)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tHIP1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\t\n',
     "E06\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tHIP1\tt(5;7)(q32;q11.2)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tHIP1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 7q11.23, the T2T band of HIP1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E07\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tRABEP1\tt(5;17)(q32;p13)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tRABEP1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\t\n',
     "E07\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tRABEP1\tt(5;17)(q32;p13)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tRABEP1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 17p13.2, the T2T band of RABEP1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E08\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tSPTBN1\tt(2;5)(p16;q32)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tSPTBN1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\t\n',
     "E08\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tSPTBN1\tt(2;5)(p16;q32)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tSPTBN1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 2p16.2, the T2T band of SPTBN1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E09\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tTP53BP1\tt(5;15)(q32;q22)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tTP53BP1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\t\n',
     "E09\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tTP53BP1\tt(5;15)(q32;q22)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tTP53BP1 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 15q15.3, the T2T band of TP53BP1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E10\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tMYO18A\tt(5;17)(q32;q11)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tMYO18A is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\t\n',
     "E10\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tMYO18A\tt(5;17)(q32;q11)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tMYO18A is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 17q11.2, the T2T band of MYO18A. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E11\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFGFR1\tLRRFIP1\tt(2;8)(q37;p11.2)\tAML\tdefining\t\tMLN with FGFR1 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tLRRFIP1 is off the panel. FGFR1 is an anchor, so the junction is reported today, without this name.\t\n',
     "E11\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFGFR1\tLRRFIP1\tt(2;8)(q37;p11.2)\tAML\tdefining\t\tMLN with FGFR1 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tLRRFIP1 is off the panel. FGFR1 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 2q37.3, the T2T band of LRRFIP1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E12\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFGFR1\tMYO18A\tt(8;17)(p11.2;q11)\tAML\tdefining\t\tMLN with FGFR1 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tMYO18A is off the panel. FGFR1 is an anchor, so the junction is reported today, without this name.\t\n',
     "E12\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFGFR1\tMYO18A\tt(8;17)(p11.2;q11)\tAML\tdefining\t\tMLN with FGFR1 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tMYO18A is off the panel. FGFR1 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 17q11.2, the T2T band of MYO18A. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E13\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFLT3\tMYO18A\tt(13;17)\tAML\tactionable\t\tMLN with FLT3 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tMYO18A is off the panel. FLT3 is an anchor, so the junction is reported today, without this name.\t\n',
     "E13\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFLT3\tMYO18A\tt(13;17)\tAML\tactionable\t\tMLN with FLT3 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tMYO18A is off the panel. FLT3 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 17q11.2, the T2T band of MYO18A. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E14\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFLT3\tSPTBN1\tt(2;13)\tAML\tactionable\t\tMLN with FLT3 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tSPTBN1 is off the panel. FLT3 is an anchor, so the junction is reported today, without this name.\t\n',
     "E14\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tFLT3\tSPTBN1\tt(2;13)\tAML\tactionable\t\tMLN with FLT3 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tSPTBN1 is off the panel. FLT3 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 2p16.2, the T2T band of SPTBN1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E15\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tETV6\tROS1\tt(6;12)\tAML\tactionable\t\tkinase-fusion myeloid neoplasm\tPMID:22323482\t\tpanel consistency: dictionary_not_callable\tROS1 is off the panel. ETV6 is an anchor, so the junction is reported today, without this name.\t\n',
     "E15\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tETV6\tROS1\tt(6;12)\tAML\tactionable\t\tkinase-fusion myeloid neoplasm\tPMID:22323482\t\tpanel consistency: dictionary_not_callable\tROS1 is off the panel. ETV6 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 6q22.1, the T2T band of ROS1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E16\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tETV6\tNTRK2\tt(9;12)\tAML\tactionable\t\tkinase-fusion myeloid neoplasm\tPMID:22323482\t\tpanel consistency: dictionary_not_callable\tNTRK2 is off the panel. ETV6 is an anchor, so the junction is reported today, without this name.\t\n',
     "E16\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tETV6\tNTRK2\tt(9;12)\tAML\tactionable\t\tkinase-fusion myeloid neoplasm\tPMID:22323482\t\tpanel consistency: dictionary_not_callable\tNTRK2 is off the panel. ETV6 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 9q21.33, the T2T band of NTRK2. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E17\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tETV6\tNTRK1\tt(1;12)\tAML\tactionable\t\tkinase-fusion myeloid neoplasm\tPMID:22323482\t\tpanel consistency: dictionary_not_callable\tNTRK1 is off the panel. ETV6 is an anchor, so the junction is reported today, without this name.\t\n',
     "E17\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tETV6\tNTRK1\tt(1;12)\tAML\tactionable\t\tkinase-fusion myeloid neoplasm\tPMID:22323482\t\tpanel consistency: dictionary_not_callable\tNTRK1 is off the panel. ETV6 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 1q23.1, the T2T band of NTRK1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E18\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tIGH\tID4\tt(6;14)(p22;q32)\tALL\temerging\t\tB-ALL with IGH::ID4\tPMID:22160010\t\tpanel consistency: dictionary_not_callable\tID4 is off the panel. IGH is an anchor, so the junction is reported today, without this name.\t\n',
     "E18\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tIGH\tID4\tt(6;14)(p22;q32)\tALL\temerging\t\tB-ALL with IGH::ID4\tPMID:22160010\t\tpanel consistency: dictionary_not_callable\tID4 is off the panel. IGH is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 6p22.3, the T2T band of ID4. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E19\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPAX5\tDACH2\tt(X;9)(q21;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\tWHO-5\t\tpanel consistency: dictionary_not_callable\tDACH2 is off the panel. PAX5 is an anchor, so the junction is reported today, without this name.\t\n',
     "E19\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPAX5\tDACH2\tt(X;9)(q21;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\tWHO-5\t\tpanel consistency: dictionary_not_callable\tDACH2 is off the panel. PAX5 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band Xq21.2, the T2T band of DACH2. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E20\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPAX5\tPOM121\tt(7;9)(q11;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\tWHO-5\t\tpanel consistency: dictionary_not_callable\tPOM121 is off the panel. PAX5 is an anchor, so the junction is reported today, without this name.\t\n',
     "E20\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPAX5\tPOM121\tt(7;9)(q11;p13)\tALL\tdefining\t\tB-ALL, PAX5alt\tWHO-5\t\tpanel consistency: dictionary_not_callable\tPOM121 is off the panel. PAX5 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 7q11.23, the T2T band of POM121. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E21\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPAX5\tSOX5\tt(9;12)(p13;p12)\tALL\tdefining\t\tB-ALL, PAX5alt\tWHO-5\t\tpanel consistency: dictionary_not_callable\tSOX5 is off the panel. PAX5 is an anchor, so the junction is reported today, without this name.\t\n',
     "E21\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPAX5\tSOX5\tt(9;12)(p13;p12)\tALL\tdefining\t\tB-ALL, PAX5alt\tWHO-5\t\tpanel consistency: dictionary_not_callable\tSOX5 is off the panel. PAX5 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 12p12.1, the T2T band of SOX5. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E22\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tJAK2\tUSP25\tt(9;21)(p24;q11)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\tWHO-5\t\tpanel consistency: dictionary_not_callable\tUSP25 is off the panel. JAK2 is an anchor, so the junction is reported today, without this name.\t\n',
     "E22\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tJAK2\tUSP25\tt(9;21)(p24;q11)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\tWHO-5\t\tpanel consistency: dictionary_not_callable\tUSP25 is off the panel. JAK2 is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 21q21.1, the T2T band of USP25. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E26\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tTRB_locus\tLMO3\tt(7;12)(q34;p12)\tALL\temerging\t\tT-ALL with LMO3 rearrangement\tPMID:28671688\t\tpanel consistency: dictionary_not_callable\tLMO3 is off the panel. TRB_locus is an anchor, so the junction is reported today, without this name.\t\n',
     "E26\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tTRB_locus\tLMO3\tt(7;12)(q34;p12)\tALL\temerging\t\tT-ALL with LMO3 rearrangement\tPMID:28671688\t\tpanel consistency: dictionary_not_callable\tLMO3 is off the panel. TRB_locus is an anchor, so the junction is reported today, without this name.\taccept (laboratory, 21 Dec 2026). APPLIED: partner_b_band 12p12.3, the T2T band of LMO3. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E24\tE existing rows that cannot be named on AL_v2\tswap the partners and give the off-panel one a band\tdictionary\tHDAC9\tGATAD2A\tt(7;19)\tALL\temerging\t\tPh-like B-ALL, other kinase\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tHDAC9 is off the panel and GATAD2A is on it. The band fallback exists for partner_b only, so the row would be written GATAD2A, HDAC9 with partner_b_band for HDAC9. GATAD2A is not an anchor, so today the junction is not reported at all.\t\n',
     "E24\tE existing rows that cannot be named on AL_v2\tswap the partners and give the off-panel one a band\tdictionary\tHDAC9\tGATAD2A\tt(7;19)\tALL\temerging\t\tPh-like B-ALL, other kinase\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tHDAC9 is off the panel and GATAD2A is on it. The band fallback exists for partner_b only, so the row would be written GATAD2A, HDAC9 with partner_b_band for HDAC9. GATAD2A is not an anchor, so today the junction is not reported at all.\taccept (laboratory, 21 Dec 2026). APPLIED: the row is now GATAD2A, HDAC9 with partner_b_band 7p21.1, the T2T band of HDAC9. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ("E25\tE existing rows that cannot be named on AL_v2\tswap the partners and give the off-panel one a band\tdictionary\tKANK1\tPDGFRB\tt(5;9)(q32;p24)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tKANK1 is off the panel and PDGFRB is on it. The band fallback exists for partner_b only, so the row would be written PDGFRB, KANK1 with partner_b_band for KANK1. PDGFRB is an anchor, so the junction is reported today, without this name. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(9;5)(p24;q32).\t\n",
     "E25\tE existing rows that cannot be named on AL_v2\tswap the partners and give the off-panel one a band\tdictionary\tKANK1\tPDGFRB\tt(5;9)(q32;p24)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tKANK1 is off the panel and PDGFRB is on it. The band fallback exists for partner_b only, so the row would be written PDGFRB, KANK1 with partner_b_band for KANK1. PDGFRB is an anchor, so the junction is reported today, without this name. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(9;5)(p24;q32).\taccept (laboratory, 21 Dec 2026). APPLIED: the row is now PDGFRB, KANK1 with partner_b_band 9p24.3, the T2T band of KANK1. A junction named through it is flagged 'partner matched by band, not by gene'.\n"),
    ('E01\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception\tdictionary\tNUP98\tHOXA9\tt(7;11)(p15.2;p15.4)\tAML\tdefining\t\tAML with NUP98 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tOn AL_v2 the row NUP98::HOXA_cluster names this junction. The HOXA9 row stays for the legacy panels.\t\n',
     'E01\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception\tdictionary\tNUP98\tHOXA9\tt(7;11)(p15.2;p15.4)\tAML\tdefining\t\tAML with NUP98 rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tOn AL_v2 the row NUP98::HOXA_cluster names this junction. The HOXA9 row stays for the legacy panels.\taccept (laboratory, 21 Dec 2026): standing exception; its reason in the exceptions table is now final.\n'),
    ("E23\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception (or remove the row)\tdictionary\tDGKH\tZFAND3\tt(6;13)\tALL\temerging\t\tPh-like B-ALL, other kinase\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tNeither gene is on AL_v2, so the junction is not sequenced on target. Nothing to fix in the table. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(13;6).\t\n",
     "E23\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception (or remove the row)\tdictionary\tDGKH\tZFAND3\tt(6;13)\tALL\temerging\t\tPh-like B-ALL, other kinase\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tNeither gene is on AL_v2, so the junction is not sequenced on target. Nothing to fix in the table. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(13;6).\taccept (laboratory, 21 Dec 2026): the row is kept as a standing exception; its reason in the exceptions table is now final.\n"),
    ('E27\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception\tanchors\tNTRK1, NTRK2, ROS1\t\t\tBOTH\tkinase_other\t\t\t\t\tpanel consistency: anchor_off_panel\tNot on AL_v2. All three are on the legacy AML panel, so the rows stay.\t\n',
     'E27\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception\tanchors\tNTRK1, NTRK2, ROS1\t\t\tBOTH\tkinase_other\t\t\t\t\tpanel consistency: anchor_off_panel\tNot on AL_v2. All three are on the legacy AML panel, so the rows stay.\taccept (laboratory, 21 Dec 2026): standing exceptions; their reason in the exceptions table is now final.\n'),
    ("E28\tE existing rows that cannot be named on AL_v2\tno change\tdictionary\t(12 rows)\t\t\t\t\t\t\t\t\tpartner_b_band given although partner_b is on AL_v2: TBL1XR1, ABL2, PBX1, DUX4, EWSR1, CUX1, BRD9, RANBP2, LAIR1, SMU1, STAG2, ARID1B\tThe legacy panels still need these bands, and clearing them would change legacy output. On AL_v2 they let a breakend in the same band but outside the partner's interval be named as a band match; say if you want that switched off for AL_v2.\t\n",
     "E28\tE existing rows that cannot be named on AL_v2\tno change\tdictionary\t(12 rows)\t\t\t\t\t\t\t\t\tpartner_b_band given although partner_b is on AL_v2: TBL1XR1, ABL2, PBX1, DUX4, EWSR1, CUX1, BRD9, RANBP2, LAIR1, SMU1, STAG2, ARID1B\tThe legacy panels still need these bands, and clearing them would change legacy output. On AL_v2 they let a breakend in the same band but outside the partner's interval be named as a band match; say if you want that switched off for AL_v2.\taccept (laboratory, 21 Dec 2026): no change. A junction named through one of these bands is flagged 'partner matched by band, not by gene', like every band match.\n"),
    ('F01\tF other questions\tQUESTION\tboth\t\t\t\t\t\t\t\t\t\t\tBand values for the E rows will be computed from the T2T cytoband file and a gene annotation, not typed. If no annotation with these genes is on the server I will tell you before applying.\t\n',
     'F01\tF other questions\tQUESTION\tboth\t\t\t\t\t\t\t\t\t\t\tBand values for the E rows will be computed from the T2T cytoband file and a gene annotation, not typed. If no annotation with these genes is on the server I will tell you before applying.\tShown to the laboratory on 21 Dec 2026. Done as said: the bands of group E were computed from assets/chm13v2.0_cytobands_allchrs.bed and the RefSeq annotation of T2T-CHM13v2.0 (GCF_009914755.1); every gene lies in one band.\n'),
]

# bin/annotate_al_fusions.py
EDITS_3 = [
    ('     to a cytoband, a dictionary row carrying a partner_b_band that equals\n     that cytoband still names the event, flagged as a partial match.\n',
     '     to a cytoband, a dictionary row carrying a partner_b_band that equals\n     that cytoband still names the event, flagged as a partial match: the\n     column match_flag, beside the name, then reads "partner matched by\n     band, not by gene".\n'),
    ('__version__ = "0.4.0"\n',
     '__version__ = "0.5.0"\n'),
    ('TYPE_NOTE = "call type differs from the named rearrangement"\n',
     'TYPE_NOTE = "call type differs from the named rearrangement"\n# What match_flag says of a name given through partner_b_band.\nBAND_FLAG = "partner matched by band, not by gene"\n'),
    ('                quality = "type_mismatch"\n\n',
     '                quality = "type_mismatch"\n\n        # The flag beside the name. A name given through a band rests on\n        # one gene and a stretch of chromosome several megabases long, not\n        # on two genes, and a reader has to see that where the name is\n        # printed, not only in match_quality. (Laboratory, 21 Dec 2026:\n        # every match made by band must carry a visible flag.) A type\n        # mismatch is flagged in the same column.\n        match_flag = ""\n        if hit and quality == "partial_band":\n            match_flag = BAND_FLAG\n        elif hit and quality == "partial_arm":\n            match_flag = BAND_FLAG + " (chromosome arm only)"\n        elif quality == "type_mismatch":\n            match_flag = TYPE_NOTE\n\n'),
    ('            "known_pair":      hit.get("name", "") if hit else "",\n',
     '            "known_pair":      hit.get("name", "") if hit else "",\n            "match_flag":      match_flag,\n'),
    ('    "known_pair", "entity", "tier", "known_freq", "match_quality",\n',
     '    "known_pair", "match_flag", "entity", "tier", "known_freq", "match_quality",\n'),
]

# bin/igv_snapshots.py
EDITS_4 = [
    ('    "known_pair",      # the acute-leukaemia annotator\'s name for the same field\n',
     '    "known_pair",      # the acute-leukaemia annotator\'s name for the same field\n    "match_flag",      # \'partner matched by band, not by gene\', or a type mismatch\n'),
]

# bin/dashboard_builder/parsers/translocations.py
EDITS_5 = [
    ('    "known_mm_pair": "Known pair",\n',
     '    "known_mm_pair": "Known pair",\n    "match_flag": "Match flag",\n'),
]

# tests/test_fusion_labels.py
EDITS_6 = [
    ('   name in words, is never contradicted.\n',
     '   name in words, is never contradicted.\n7. A name given through partner_b_band carries the flag "partner matched\n   by band, not by gene" in the column match_flag, beside the name.\n'),
    ('def test_anchor_rule(ann):\n',
     'def test_band_flag(ann):\n    print("a name given through a band is flagged beside the name")\n    flag = getattr(ann, "BAND_FLAG", None)\n    check("the annotator has the flag text",\n          flag == "partner matched by band, not by gene", f"{flag!r}")\n    if flag is None:\n        return\n    p = Panel(ann, scope_arg(ann, "ALL"))\n    row_of = {(e.row["partner_a"], e.row["partner_b"]): e.row for e in p.dic}\n\n    def off_panel_point(band):\n        """A point inside a band (written like 1q23.1) that is off the panel."""\n        chrom = "chr" + band[:band.index("p") if "p" in band else band.index("q")]\n        name = band[len(chrom) - 3:]\n        for start, end, n in p.cyto.bands[chrom]:\n            if n != name:\n                continue\n            step = max((end - start) // 50, 1)\n            for pos in range(start + step, end, step):\n                if ann.region_for(chrom, pos, p.panel) is None:\n                    return chrom, pos\n        raise SystemExit(f"test setup: no off-panel point in band {band}")\n\n    for a, b in [("ETV6", "NTRK1"), ("GATAD2A", "HDAC9"), ("PDGFRB", "KANK1"),\n                 ("IGH", "ID4"), ("JAK2", "USP25")]:\n        dic_row = row_of.get((a, b))\n        check(f"setup: the row {a}, {b} exists and gives a band for {b}",\n              dic_row is not None and bool(dic_row["partner_b_band"]))\n        if dic_row is None or not dic_row["partner_b_band"]:\n            continue\n        gene = "IGH_locus" if a == "IGH" else a\n        if gene not in p.genes:\n            # A locus has no gene feature: take the middle of its interval.\n            region = [r for r in p.panel if "IGH" in r.name][0]\n            side = (region.chrom, (region.start + region.end) // 2)\n        else:\n            side = p.inside(gene)\n        row = p.annotate("TRA", side, off_panel_point(dic_row["partner_b_band"]))\n        check(f"{a} with a point in {dic_row[\'partner_b_band\']} takes the name "\n              f"of the row {a}, {b}, and the flag",\n              row["known_pair"] == dic_row["name"]\n              and row["match_quality"] == "partial_band"\n              and row["match_flag"] == flag\n              and row["tier"] == dic_row["tier"] + "?",\n              f"known_pair={row[\'known_pair\']!r} "\n              f"match_quality={row[\'match_quality\']!r} "\n              f"match_flag={row.get(\'match_flag\')!r} tier={row[\'tier\']!r}")\n\n    row = p.annotate("TRA", p.inside("BCR"), p.inside("ABL1"))\n    check("a name given by two genes carries no flag",\n          row["match_quality"] == "full" and row["match_flag"] == "",\n          f"match_flag={row.get(\'match_flag\')!r}")\n    row = p.annotate("DEL", p.inside("PAX5"), p.inside("ZCCHC7"))\n    check("a type mismatch is flagged in the same column",\n          row["match_flag"] == "call type differs from the named rearrangement",\n          f"match_flag={row.get(\'match_flag\')!r}")\n    check("match_flag is a column of the output, beside known_pair",\n          ann.COLUMNS.index("match_flag") == ann.COLUMNS.index("known_pair") + 1)\n\n\ndef test_anchor_rule(ann):\n'),
    ('    test_call_type(ann)\n',
     '    test_call_type(ann)\n    test_band_flag(ann)\n'),
]

# assets/al_fusion_dictionary.README
EDITS_7 = [
    ('An arm-level agreement is recorded as partial_arm and should be read as a\nlead, not a call.\n',
     'An arm-level agreement is recorded as partial_arm and should be read as a\nlead, not a call.\n  Every name given through a band is flagged where it is printed: the column\n  match_flag, beside known_pair, reads "partner matched by band, not by gene"\n  (with "(chromosome arm only)" for partial_arm), and the tier carries a\n  question mark. Such a name rests on one gene and a stretch of chromosome,\n  not on two genes.\n'),
]

EDITS = {
    'assets/al_fusion_dictionary.tsv': EDITS_0,
    'assets/panel_consistency_exceptions.tsv': EDITS_1,
    'docs/PHASE1_PROPOSED_FUSION_ROWS.tsv': EDITS_2,
    'bin/annotate_al_fusions.py': EDITS_3,
    'bin/igv_snapshots.py': EDITS_4,
    'bin/dashboard_builder/parsers/translocations.py': EDITS_5,
    'tests/test_fusion_labels.py': EDITS_6,
    'assets/al_fusion_dictionary.README': EDITS_7,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'fusion_rows_marks4_group_e_v1',
                          '.marks4e.bak', EDITS))
