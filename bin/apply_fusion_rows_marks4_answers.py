#!/usr/bin/env python3
"""
apply_fusion_rows_marks4_answers.py

The laboratory's answers of 21 Dec 2026 to the open questions of the review
table, and five names put into ISCN order.

Dictionary
----------
  TRB_locus, LMO1    kept, as t(7;11)(q34;p15), tier emerging (was defining),
                     note "no primary report found; kept by analogy with
                     TRB/LMO2" (G02). It carried the name of the TRA/TRD
                     translocation, which has its own row since 6ddb235.
  TCF7, SPI1         t(5;11)(q31;p11.2): SPI1 is 11p11.2 in both SPI1 rows
                     (G06).
  JAK2, PPFIBP1      t(9;12)(p24;p11.2) (G27).
  PDGFRB, GOLGA4     t(3;5)(p21;q32)     was t(5;3)(q32;p21)
  DGKH, ZFAND3       t(6;13)             was t(13;6)
  KANK1, PDGFRB      t(5;9)(q32;p24)     was t(9;5)(p24;q32)
  ELMO1, STRN        t(2;7)              was t(7;2)
  PTK2B, STAG2       t(X;8)              was t(8;X); a fifth name, which I
                     had missed and the new gate check found

Gate
----
The two exceptions that held the TRB_locus, LMO1 name open are removed.
New finding dictionary_name_order (checker 0.3.1): the chromosomes of a
name must be in ISCN order, a sex chromosome first, X before Y, then the
autosomes by number. It needs no cytoband file. Four of the names above
were found by eye and the fifth by this check on its first run. The position check went on
accepting either order, so the test that relied on that now expects the
order finding instead.

BCL11B, TLX3 on the legacy ALL panel (G05)
------------------------------------------
The laboratory asked for confirmation that the BCL11B, TLX3 junction is
still named under the legacy ALL panel now that the second row, BCL11B
with TLX3_enhancer, is gone (593d1a8). It is: tests/test_fusion_labels.py
gains seven checks that load the legacy ALL panel and its gene model under
disease scope ALL and annotate three constructed junctions, two with the
BCL11B end 400 kb outside the gene and the TLX3 end 30 kb outside it, one
with both ends in the genes. Each takes t(5;14)(q35;q32), tier defining,
reportable.

Review table
------------
Decisions written for G02, G06, G13 (confirmed), G23, G25, G26, G27 and
F05 (answered; implemented in the next commit). E05, E23 and E25 show the
corrected names. Header paragraph for the third batch of marks.

Usage
-----
    python3 bin/apply_fusion_rows_marks4_answers.py --check
    python3 bin/apply_fusion_rows_marks4_answers.py
    python3 bin/apply_fusion_rows_marks4_answers.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# assets/al_fusion_dictionary.tsv
EDITS_0 = [
    ('TRB_locus\tLMO1\tt(11;14)(p15;q11.2)\tALL\tdefining\t<2% T-ALL\tT-ALL with LMO1 rearrangement\t\tWHO-5\t\t\n',
     'TRB_locus\tLMO1\tt(7;11)(q34;p15)\tALL\temerging\t<2% T-ALL\tT-ALL with LMO1 rearrangement\t\tWHO-5\tno primary report found; kept by analogy with TRB/LMO2. Until 21 Dec 2026 this row carried t(11;14)(p15;q11.2), the name of the TRA/TRD translocation, at tier defining; that translocation now has its own row (TRA_TRD_locus, LMO1). The frequency and the reference of this row were written under the old name and were not looked up again\t\n'),
    ('TCF7\tSPI1\tt(5;11)(q31;p11)\tALL\tdefining\t<1% T-ALL\tT-ALL with SPI1 fusion\t\tWHO-5; PMID:28671688\tvery poor outcome\t\n',
     'TCF7\tSPI1\tt(5;11)(q31;p11.2)\tALL\tdefining\t<1% T-ALL\tT-ALL with SPI1 fusion\t\tWHO-5; PMID:28671688\tvery poor outcome. SPI1 is written 11p11.2 in both SPI1 rows since 21 Dec 2026; this row had 11p11\t\n'),
    ('PDGFRB\tGOLGA4\tt(5;3)(q32;p21)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n',
     'PDGFRB\tGOLGA4\tt(3;5)(p21;q32)\tAML\tactionable\trare\tMLN with PDGFRB rearrangement\t\tWHO-5\t\t\n'),
    ('DGKH\tZFAND3\tt(13;6)\tALL\temerging\t\tPh-like B-ALL, other kinase\t6p21.2\tPMID:25207766\tZFAND3 off-panel\t\n',
     'DGKH\tZFAND3\tt(6;13)\tALL\temerging\t\tPh-like B-ALL, other kinase\t6p21.2\tPMID:25207766\tZFAND3 off-panel\t\n'),
    ('KANK1\tPDGFRB\tt(9;5)(p24;q32)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\t\tPMID:25207766\t\t\n',
     'KANK1\tPDGFRB\tt(5;9)(q32;p24)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\t\tPMID:25207766\t\t\n'),
    ('ELMO1\tSTRN\tt(7;2)\tALL\temerging\t\tPh-like B-ALL, other kinase\t\tPMID:25207766\t\t\n',
     'ELMO1\tSTRN\tt(2;7)\tALL\temerging\t\tPh-like B-ALL, other kinase\t\tPMID:25207766\t\t\n'),
    ('PTK2B\tSTAG2\tt(8;X)\tALL\temerging\t\tPh-like B-ALL, other kinase\tXq25\tPMID:25207766\t\t\n',
     'PTK2B\tSTAG2\tt(X;8)\tALL\temerging\t\tPh-like B-ALL, other kinase\tXq25\tPMID:25207766\t\t\n'),
    ('JAK2\tPPFIBP1\tt(9;12)(p24;p12)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\t\tWHO-5\t\t\n',
     'JAK2\tPPFIBP1\tt(9;12)(p24;p11.2)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\t\tWHO-5\tPPFIBP1 is written with its T2T band, 12p11.2, since 21 Dec 2026 (it was 12p12); no publication was read for this name, and a published karyotype would take its place\t\n'),
]

# assets/panel_consistency_exceptions.tsv
EDITS_1 = [
    ('AL_v2\tdictionary_name_position\tTRB_locus::LMO1 (ALL)\tFound when this check was introduced (21 Dec 2026). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv, row G02: the row carries the name of the TRA/TRD translocation, t(11;14), and TRB is on chromosome 7; t(7;11)(q34;p15) is proposed. Remove this row when the name is corrected.\n',
     ''),
    ('ALL\tdictionary_name_position\tTRB_locus::LMO1 (ALL)\tFound when this check was introduced (21 Dec 2026). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv, row G02: the row carries the name of the TRA/TRD translocation, t(11;14), and TRB is on chromosome 7; t(7;11)(q34;p15) is proposed. Remove this row when the name is corrected.\n',
     ''),
]

# docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
EDITS_2 = [
    ("G02\tG existing name that disagrees with gene positions\trename\tdictionary\tTRB_locus\tLMO1\tt(7;11)(q34;p15)\tALL\tdefining\t\tT-ALL with LMO1 rearrangement\tnone found\ta title and abstract search (OpenAlex) for a TRB translocation with LMO1 under its old names (RBTN1, TTG1, rhombotin) found no paper; Boehm 1991 (doi:10.1073/pnas.88.10.4367) concerns translocations to 11p15 and 11p13 and is cited for the TRA/TRD rows B10 and B11\trow 185: t(11;14)(p15;q11.2), the name of the TRA/TRD translocation. Wrong chromosome: TRB is on 7q34\tLaboratory's proposal, from the T2T bands (TRB 7q34, LMO1 11p15.4). No published karyotype found, so the T2T form stands. No TRA_TRD_locus::LMO1 row exists (G22, B11). NOTE of 21 Dec 2026: the mark for this row arrived with both options still in it ('remove the row / keep with t(7;11)(q34;p15)'). Nothing is applied and the row's exception stays until one is chosen.\t\n",
     "G02\tG existing name that disagrees with gene positions\trename\tdictionary\tTRB_locus\tLMO1\tt(7;11)(q34;p15)\tALL\temerging\t\tT-ALL with LMO1 rearrangement\tnone found\ta title and abstract search (OpenAlex) for a TRB translocation with LMO1 under its old names (RBTN1, TTG1, rhombotin) found no paper; Boehm 1991 (doi:10.1073/pnas.88.10.4367) concerns translocations to 11p15 and 11p13 and is cited for the TRA/TRD rows B10 and B11\trow 185: t(11;14)(p15;q11.2), the name of the TRA/TRD translocation. Wrong chromosome: TRB is on 7q34\tLaboratory's proposal, from the T2T bands (TRB 7q34, LMO1 11p15.4). No published karyotype found, so the T2T form stands. No TRA_TRD_locus::LMO1 row exists (G22, B11). NOTE of 21 Dec 2026: the mark for this row arrived with both options still in it ('remove the row / keep with t(7;11)(q34;p15)'). Nothing is applied and the row's exception stays until one is chosen.\tkeep as t(7;11)(q34;p15), tier emerging, with the note 'no primary report found; kept by analogy with TRB/LMO2' (laboratory, 21 Dec 2026). APPLIED. The tier was defining. The row's two exceptions of the name check are removed. Its frequency ('<2% T-ALL') and reference (WHO-5) were written under the old t(11;14) name and are left as they were; the note of the row says so.\n"),
    ("G06\tG existing name that disagrees with gene positions\trename; remove min_span_bp\tdictionary\tSTMN1\tSPI1\tt(1;11)(p36.11;p11.2)\tALL\tdefining\t\tT-ALL with SPI1 fusion\tdoi:10.1038/ng.3900 (Seki 2017); the row cites WHO-5 and PMID:28671688 (Liu 2017, doi:10.1038/ng.3909)\tSeki 2017: abstract read; it names STMN1-SPI1 and TCF7-SPI1 and gives no karyotype; the full text is behind the publisher's login and was not opened. Liu 2017 not read\trow 194: del(1)(p36), min_span_bp 30000. Wrong chromosome for one partner: STMN1 is at 1p36.11, SPI1 at 11p11.2\tLaboratory's proposal, from the T2T bands. No published karyotype read, so the T2T form stands. The partners are on different chromosomes, so the span guard has nothing to guard and goes. The sibling row TCF7::SPI1 is t(5;11)(q31;p11).\taccept (laboratory, 21 Dec 2026). APPLIED. The span guard is removed. The reference of Seki 2017 is added beside the row's own. SPI1 is now 11p11.2 in this row and 11p11 in TCF7::SPI1; say if one of them should change.\n",
     "G06\tG existing name that disagrees with gene positions\trename; remove min_span_bp\tdictionary\tSTMN1\tSPI1\tt(1;11)(p36.11;p11.2)\tALL\tdefining\t\tT-ALL with SPI1 fusion\tdoi:10.1038/ng.3900 (Seki 2017); the row cites WHO-5 and PMID:28671688 (Liu 2017, doi:10.1038/ng.3909)\tSeki 2017: abstract read; it names STMN1-SPI1 and TCF7-SPI1 and gives no karyotype; the full text is behind the publisher's login and was not opened. Liu 2017 not read\trow 194: del(1)(p36), min_span_bp 30000. Wrong chromosome for one partner: STMN1 is at 1p36.11, SPI1 at 11p11.2\tLaboratory's proposal, from the T2T bands. No published karyotype read, so the T2T form stands. The partners are on different chromosomes, so the span guard has nothing to guard and goes. The sibling row TCF7::SPI1 is t(5;11)(q31;p11).\taccept (laboratory, 21 Dec 2026). APPLIED. The span guard is removed. The reference of Seki 2017 is added beside the row's own. SPI1 is now 11p11.2 in this row and 11p11 in TCF7::SPI1; say if one of them should change. ANSWER (laboratory, 21 Dec 2026): SPI1 is 11p11.2 in both SPI1 rows. APPLIED: TCF7, SPI1 is now t(5;11)(q31;p11.2).\n"),
    ("G13\tG existing name that disagrees with gene positions\tmerge with row 28 (D01) under one name\tdictionary\tABL1\tNUP214\tdup(9)(q34.12q34.13)/episomal amplification\tALL\tactionable\t\tPh-like B-ALL, ABL-class\tdoi:10.1038/ng1425 (Graux 2004); doi:10.1016/j.ccr.2012.06.005 (Roberts 2012)\tGraux 2004 read from an open copy of the paper: 'the genomic region from ABL1 to NUP214 is circularized'; a 500-kb amplicon of 9q34 on episomes; exon 31 of NUP214 fused to exon 2 of ABL1. Roberts 2012 (author manuscript): 'episomal amplification of 9q34', 'gain of 9q34 between NUP214 and ABL1'. Neither prints an ISCN name\trow 138: t(9;9)(q34;q34); row 28 is the same pair, named 'episomal amplification' (D01)\tBy the rule: both genes on the plus strand, the 5' partner NUP214 (9q34.13) downstream of ABL1 (9q34.12), 416 kb apart: a duplication-type junction. A circularised segment gives that junction and so does a tandem gain of the segment, so the rule and the two papers agree. I propose one name for the merged row: the type of junction with its bands, then the published description.\taccept, the published form (laboratory, 21 Dec 2026). APPLIED AS 'episomal amplification': the two papers describe an episome and print no karyotype, so I wrote the published description alone and put the expected junction type (duplication-type, inferred from gene orientation) in the notes, as you ruled for the SSBP2 rows. The dup(9)(q34.12q34.13) half of my proposal is NOT written; say if you want it. Rows 28 and 138 are one row (D01).\n",
     "G13\tG existing name that disagrees with gene positions\tmerge with row 28 (D01) under one name\tdictionary\tABL1\tNUP214\tdup(9)(q34.12q34.13)/episomal amplification\tALL\tactionable\t\tPh-like B-ALL, ABL-class\tdoi:10.1038/ng1425 (Graux 2004); doi:10.1016/j.ccr.2012.06.005 (Roberts 2012)\tGraux 2004 read from an open copy of the paper: 'the genomic region from ABL1 to NUP214 is circularized'; a 500-kb amplicon of 9q34 on episomes; exon 31 of NUP214 fused to exon 2 of ABL1. Roberts 2012 (author manuscript): 'episomal amplification of 9q34', 'gain of 9q34 between NUP214 and ABL1'. Neither prints an ISCN name\trow 138: t(9;9)(q34;q34); row 28 is the same pair, named 'episomal amplification' (D01)\tBy the rule: both genes on the plus strand, the 5' partner NUP214 (9q34.13) downstream of ABL1 (9q34.12), 416 kb apart: a duplication-type junction. A circularised segment gives that junction and so does a tandem gain of the segment, so the rule and the two papers agree. I propose one name for the merged row: the type of junction with its bands, then the published description.\taccept, the published form (laboratory, 21 Dec 2026). APPLIED AS 'episomal amplification': the two papers describe an episome and print no karyotype, so I wrote the published description alone and put the expected junction type (duplication-type, inferred from gene orientation) in the notes, as you ruled for the SSBP2 rows. The dup(9)(q34.12q34.13) half of my proposal is NOT written; say if you want it. Rows 28 and 138 are one row (D01). CONFIRMED (laboratory, 21 Dec 2026): 'episomal amplification' alone is right.\n"),
    ("G23\tG existing name that disagrees with gene positions\tkeep the name; standing exception\tdictionary\tIGH\tCRLF2\tt(X;14)/t(Y;14)(p22;q32)\tALL\tdefining\t\tB-ALL with CRLF2 rearrangement\tWHO-5; ICC 2022 (the row's references)\tnot looked up\trow 96. The t(Y;14) form does not fit where the panel places CRLF2, which is Xp only\tCRLF2 lies in PAR1, on X and on Y, and either karyotype occurs. The reference masks the Y copy of PAR1, so every read and every panel feature is on X. Not an error in the name.\t\n",
     "G23\tG existing name that disagrees with gene positions\tkeep the name; standing exception\tdictionary\tIGH\tCRLF2\tt(X;14)/t(Y;14)(p22;q32)\tALL\tdefining\t\tB-ALL with CRLF2 rearrangement\tWHO-5; ICC 2022 (the row's references)\tnot looked up\trow 96. The t(Y;14) form does not fit where the panel places CRLF2, which is Xp only\tCRLF2 lies in PAR1, on X and on Y, and either karyotype occurs. The reference masks the Y copy of PAR1, so every read and every panel feature is on X. Not an error in the name.\taccept (laboratory, 21 Dec 2026). The name stays; its exception of the name check is a standing one.\n"),
    ("G25\tG existing name that disagrees with gene positions\tno change proposed\tdictionary\tRUNX1\tRUNX1T1\tt(8;21)(q22;q22.1)\tAML\tdefining\t\tAML with RUNX1::RUNX1T1\tWHO-5; ICC 2022; ELN 2022 (the row's references)\tnot looked up; the notation is the one in general use\trow 2. Chromosomes and arms fit. T2T places RUNX1T1 at 8q21.3 and RUNX1 at 21q22.12\tListed so that the band difference is on record. The published name stands.\t\n",
     "G25\tG existing name that disagrees with gene positions\tno change proposed\tdictionary\tRUNX1\tRUNX1T1\tt(8;21)(q22;q22.1)\tAML\tdefining\t\tAML with RUNX1::RUNX1T1\tWHO-5; ICC 2022; ELN 2022 (the row's references)\tnot looked up; the notation is the one in general use\trow 2. Chromosomes and arms fit. T2T places RUNX1T1 at 8q21.3 and RUNX1 at 21q22.12\tListed so that the band difference is on record. The published name stands.\taccept (laboratory, 21 Dec 2026): no change.\n"),
    ('G26\tG existing name that disagrees with gene positions\tno change proposed\tdictionary\tPICALM\tMLLT10\tt(10;11)(p13;q14.2)\tBOTH\tdefining\t\tAML/T-ALL with PICALM::MLLT10\tdoi:10.1073/pnas.93.10.4804 (Dreyling 1996)\tpaper found; its title gives t(10;11)(p13;q14)\trow 26. Chromosomes and arms fit. T2T places MLLT10 at 10p12.31; the KMT2A::MLLT10 row writes the same gene as 10p12\tThe published band stands. The two rows that name MLLT10 differ because each follows its own literature.\t\n',
     'G26\tG existing name that disagrees with gene positions\tno change proposed\tdictionary\tPICALM\tMLLT10\tt(10;11)(p13;q14.2)\tBOTH\tdefining\t\tAML/T-ALL with PICALM::MLLT10\tdoi:10.1073/pnas.93.10.4804 (Dreyling 1996)\tpaper found; its title gives t(10;11)(p13;q14)\trow 26. Chromosomes and arms fit. T2T places MLLT10 at 10p12.31; the KMT2A::MLLT10 row writes the same gene as 10p12\tThe published band stands. The two rows that name MLLT10 differ because each follows its own literature.\taccept (laboratory, 21 Dec 2026): no change.\n'),
    ("G27\tG existing name that disagrees with gene positions\trename\tdictionary\tJAK2\tPPFIBP1\tt(9;12)(p24;p11.2)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\tWHO-5 (the row's reference); primary publication not looked up\tnot checked against a publication\trow 164: t(9;12)(p24;p12). Chromosomes and arms fit. T2T places PPFIBP1 at 12p11.22\tT2T form, to give way to the published karyotype if the paper has one. The difference is one band.\t\n",
     "G27\tG existing name that disagrees with gene positions\trename\tdictionary\tJAK2\tPPFIBP1\tt(9;12)(p24;p11.2)\tALL\tactionable\t\tPh-like B-ALL, JAK-class\tWHO-5 (the row's reference); primary publication not looked up\tnot checked against a publication\trow 164: t(9;12)(p24;p12). Chromosomes and arms fit. T2T places PPFIBP1 at 12p11.22\tT2T form, to give way to the published karyotype if the paper has one. The difference is one band.\taccept (laboratory, 21 Dec 2026). APPLIED: the name is t(9;12)(p24;p11.2). No publication was read for it; the note of the row says that a published karyotype would take its place.\n"),
    ('E05\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tGOLGA4\tt(5;3)(q32;p21)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tGOLGA4 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name.\t\n',
     "E05\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRB\tGOLGA4\tt(3;5)(p21;q32)\tAML\tactionable\t\tMLN with PDGFRB rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tGOLGA4 is off the panel. PDGFRB is an anchor, so the junction is reported today, without this name. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(5;3)(q32;p21).\t\n"),
    ('E23\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception (or remove the row)\tdictionary\tDGKH\tZFAND3\tt(13;6)\tALL\temerging\t\tPh-like B-ALL, other kinase\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tNeither gene is on AL_v2, so the junction is not sequenced on target. Nothing to fix in the table.\t\n',
     "E23\tE existing rows that cannot be named on AL_v2\tkeep; accept as a standing exception (or remove the row)\tdictionary\tDGKH\tZFAND3\tt(6;13)\tALL\temerging\t\tPh-like B-ALL, other kinase\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tNeither gene is on AL_v2, so the junction is not sequenced on target. Nothing to fix in the table. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(13;6).\t\n"),
    ('E25\tE existing rows that cannot be named on AL_v2\tswap the partners and give the off-panel one a band\tdictionary\tKANK1\tPDGFRB\tt(9;5)(p24;q32)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tKANK1 is off the panel and PDGFRB is on it. The band fallback exists for partner_b only, so the row would be written PDGFRB, KANK1 with partner_b_band for KANK1. PDGFRB is an anchor, so the junction is reported today, without this name.\t\n',
     "E25\tE existing rows that cannot be named on AL_v2\tswap the partners and give the off-panel one a band\tdictionary\tKANK1\tPDGFRB\tt(5;9)(q32;p24)\tALL\tactionable\t\tPh-like B-ALL, ABL-class\tPMID:25207766\t\tpanel consistency: dictionary_not_callable\tKANK1 is off the panel and PDGFRB is on it. The band fallback exists for partner_b only, so the row would be written PDGFRB, KANK1 with partner_b_band for KANK1. PDGFRB is an anchor, so the junction is reported today, without this name. Name corrected on 21 Dec 2026 to ISCN order of the chromosomes (laboratory: 'fix the four names with chromosomes out of order'): it was t(9;5)(p24;q32).\t\n"),
    ("F05\tF other questions\tQUESTION\tboth\t(a name that states a type, beside a call of another type)\t\t\t\t\t\t\t\t\tthe annotator gives a junction the name of the dictionary row that matches its two genes, whatever the type of the call\tREPLAY, per patient (21 Dec 2026). The names of group G now state a type, and the replay of the marks shows where that matters. All three junctions below were reported before the marks, under the t(9;9) names; only the text of the name changed. (1) PAX5, ZCCHC7: a 232 kb deletion call with both ends inside the two genes, in one patient (two analyses, 4 reads, one caller), carries the row's name, now inv(9)(p13.2p13.2). The name contradicts the call. (2) The same row names a 633 kb inversion call in another patient (one analysis, 2 reads) whose ends are 96 kb and 12 kb outside the genes; it is matched through the label of the panel interval the two genes share. (3) JAK2, RFX3, now inv(9)(p24.1p24.2): an 822 kb inversion call in two of the six patients (four analyses, 2 to 3 reads), at the same two positions to the base in both, its ends 29 kb and 77 kb outside the genes, matched through panel-interval labels and reported at tier actionable. Two patients with one junction to the base is what a reference artefact or a common variant looks like; that is my reading, yours to judge. Question: should the annotator compare the type of the call with the type the row's name states, and when they differ say so, or withhold the name? I propose it for phase 3, beside the evidence rule for anchor-only junctions. Note that a dictionary-named junction is exempt from any read floor by your earlier instruction, so that rule would not touch (3).\t\n",
     "F05\tF other questions\tQUESTION\tboth\t(a name that states a type, beside a call of another type)\t\t\t\t\t\t\t\t\tthe annotator gives a junction the name of the dictionary row that matches its two genes, whatever the type of the call\tREPLAY, per patient (21 Dec 2026). The names of group G now state a type, and the replay of the marks shows where that matters. All three junctions below were reported before the marks, under the t(9;9) names; only the text of the name changed. (1) PAX5, ZCCHC7: a 232 kb deletion call with both ends inside the two genes, in one patient (two analyses, 4 reads, one caller), carries the row's name, now inv(9)(p13.2p13.2). The name contradicts the call. (2) The same row names a 633 kb inversion call in another patient (one analysis, 2 reads) whose ends are 96 kb and 12 kb outside the genes; it is matched through the label of the panel interval the two genes share. (3) JAK2, RFX3, now inv(9)(p24.1p24.2): an 822 kb inversion call in two of the six patients (four analyses, 2 to 3 reads), at the same two positions to the base in both, its ends 29 kb and 77 kb outside the genes, matched through panel-interval labels and reported at tier actionable. Two patients with one junction to the base is what a reference artefact or a common variant looks like; that is my reading, yours to judge. Question: should the annotator compare the type of the call with the type the row's name states, and when they differ say so, or withhold the name? I propose it for phase 3, beside the evidence rule for anchor-only junctions. Note that a dictionary-named junction is exempt from any read floor by your earlier instruction, so that rule would not touch (3).\tyes, and now, not in phase 3 (laboratory, 21 Dec 2026). See the commit that follows this one: the annotator compares the type of the call with the type the name states.\n"),
    ('# removed (ZEB2, CEBPE; the second NUP214, ABL1 row; BCL11B, TLX3_enhancer), so later rows have moved up.\n',
     '# removed (ZEB2, CEBPE; the second NUP214, ABL1 row; BCL11B, TLX3_enhancer), so later rows have moved up.\n# Marks and answers received on 21 Dec 2026 (third batch). Applied first, in one commit: G02 (kept as\n# t(7;11)(q34;p15), tier emerging), G06 (SPI1 is 11p11.2 in both SPI1 rows), G13 confirmed, G23 and G25 to G27,\n# and four names whose chromosomes were out of ISCN order: PDGFRB, GOLGA4 t(3;5)(p21;q32); DGKH, ZFAND3 t(6;13);\n# KANK1, PDGFRB t(5;9)(q32;p24); ELMO1, STRN t(2;7), which has no row in this table. The gate now refuses a\n# name whose chromosomes are out of order (finding dictionary_name_order); on its first run it found a fifth,\n# PTK2B, STAG2 t(8;X), now t(X;8). The other marks of this batch follow in their own commits and are written\n# in the decision column as each is applied.\n'),
]

# bin/check_panel_consistency.py
EDITS_3 = [
    ('                              differs from the T2T band, and it stands.\n                                                           item: A::B (disease)\n',
     "                              differs from the T2T band, and it stands.\n                                                           item: A::B (disease)\n  dictionary_name_order       the chromosomes of a name are not in ISCN\n                              order: a sex chromosome first, X before Y,\n                              then the autosomes by number. 't(5;3)' is\n                              written 't(3;5)'. Needs no cytoband file.\n                                                           item: A::B (disease)\n"),
    ('__version__ = "0.3.0"\n',
     '__version__ = "0.3.1"\n'),
    ('def name_fits(chroms, arms, places_a, places_b):\n',
     'def iscn_order(chroms) -> bool:\n    """Whether the chromosomes of a name are written in ISCN order.\n\n    A sex chromosome comes first, X before Y, then the autosomes by\n    number: t(X;11), t(9;22). One chromosome, or the same one twice, is\n    in order.\n    """\n    def rank(c):\n        return (0, "XY".index(c)) if c in ("X", "Y") else (1, int(c))\n    try:\n        ranks = [rank(c) for c in chroms]\n    except ValueError:\n        return True\n    return ranks == sorted(ranks)\n\n\ndef name_fits(chroms, arms, places_a, places_b):\n'),
    ('        tally["rows"] += 1\n        if bands is not None:\n            alternatives = parse_name((row.get("name") or "").strip())\n',
     '        tally["rows"] += 1\n        disorder = [text for chroms, _arms, text\n                    in parse_name((row.get("name") or "").strip())\n                    if not iscn_order(chroms)]\n        if disorder:\n            found.add("dictionary_name_order", pair_item(row),\n                      f"\'{\' and \'.join(disorder)}\' does not write its "\n                      "chromosomes in ISCN order (a sex chromosome "\n                      "first, then the autosomes by number)")\n        if bands is not None:\n            alternatives = parse_name((row.get("name") or "").strip())\n'),
]

# tests/test_panel_consistency.py
EDITS_4 = [
    (' 25. every name fits where its partners lie          no finding; one band,\n                                                     two bands, either order\n                                                     of the chromosomes\n',
     ' 25. every name fits where its partners lie          no finding; one band,\n                                                     two bands\n'),
    (' 30. without --cytobands                             not checked, and said so\n',
     ' 30. without --cytobands                             not checked, and said so\n 31. chromosomes of a name out of ISCN order         dictionary_name_order,\n                                                     with and without\n                                                     --cytobands\n'),
    ('    right("name_reversed", 2, "t(9;2)(q34;p11)")\n',
     '    # The chromosomes the other way round still fit the positions, and are\n    # refused for their order alone.\n    row = DICTIONARY[2]\n    item = f"{row[\'partner_a\']}::{row[\'partner_b\']} ({row[\'disease\']})"\n    names = list(FITTING)\n    names[2] = "t(9;2)(q34;p11)"\n    expect(root, "name_reversed", [("dictionary_name_order", item)],\n           dictionary=with_names(*names), cyto=True)\n    expect(root, "name_reversed_no_cytobands",\n           [("dictionary_name_order", item)],\n           dictionary=with_names(*names))\n    sys.path.insert(0, str(SCRIPT.parent))\n    import check_panel_consistency as cpc\n    check("ISCN order: a sex chromosome first, X before Y, then the "\n          "autosomes by number",\n          all(cpc.iscn_order(c) for c in (["X", "11"], ["Y", "14"],\n                                          ["X", "Y"], ["9", "22"],\n                                          ["14", "14"], ["3"]))\n          and not any(cpc.iscn_order(c) for c in (["11", "X"],\n                                                  ["13", "6"],\n                                                  ["Y", "X"],\n                                                  ["22", "9"])))\n'),
]

# assets/al_fusion_dictionary.README
EDITS_5 = [
    ('                         dictionary_name_position). It does not compare\n                         bands, and it cannot check a name in words.\n',
     '                         dictionary_name_position). It does not compare\n                         bands, and it cannot check a name in words.\n                         It also refuses a name whose chromosomes are\n                         not in ISCN order, a sex chromosome first and\n                         then the autosomes by number (finding\n                         dictionary_name_order): t(3;5), not t(5;3).\n'),
]

# tests/test_fusion_labels.py
EDITS_6 = [
    ('4. The label tokeniser itself, including the legacy forms.\n',
     "4. The label tokeniser itself, including the legacy forms.\n5. On the legacy ALL panel, where the interval is labelled 'TLX3/NPM1', a\n   junction between the BCL11B flank and the TLX3 flank still takes the\n   name of the BCL11B, TLX3 row. A second row for the same junction,\n   BCL11B with TLX3_enhancer, was removed on 21 Dec 2026; this check is\n   the evidence that nothing depended on it.\n"),
    ('    def __init__(self, ann, scope):\n        self.ann = ann\n        self.panel = ann.load_panel(ASSETS / "aWGS_AL_v2_t2t_chr.bed")\n        self.model = ann.load_gene_model(ASSETS / "aWGS_AL_v2_t2t_genes_chr.bed")\n',
     '    def __init__(self, ann, scope, bed="aWGS_AL_v2_t2t_chr.bed",\n                 genes="aWGS_AL_v2_t2t_genes_chr.bed", name="AL_v2"):\n        self.ann = ann\n        self.name = name\n        self.panel = ann.load_panel(ASSETS / bed)\n        self.model = ann.load_gene_model(ASSETS / genes)\n'),
    ('                                 "synthetic", self.cyto, "AL_v2",\n',
     '                                 "synthetic", self.cyto, self.name,\n'),
    ('def test_anchor_rule(ann):\n',
     'def test_legacy_all_panel(ann):\n    print("the legacy ALL panel: BCL11B with TLX3, one row since 21 Dec 2026")\n    params = list(inspect.signature(ann.load_dictionary).parameters)\n    if not any("scope" in p for p in params[1:]):\n        print("  skipped: this annotator has no disease scope")\n        return\n    p = Panel(ann, "ALL", bed="ALL_panel_t2t_chr.bed",\n              genes="ALL_gene_model_t2t.bed", name="ALL")\n    names = {(e.row.get("partner_a"), e.row.get("partner_b")): e.row.get("name")\n             for e in p.dic}\n    want = names.get(("BCL11B", "TLX3"))\n    check("setup: the dictionary has one BCL11B, TLX3 row and no "\n          "TLX3_enhancer row",\n          bool(want) and ("BCL11B", "TLX3_enhancer") not in names, f"{want!r}")\n    b = p.genes["BCL11B"]\n    for what, a, c in [\n        ("400 kb beyond BCL11B with 30 kb outside TLX3",\n         (b.chrom, b.end + 400_000), p.outside("TLX3", 30000)),\n        ("400 kb before BCL11B with 30 kb outside TLX3",\n         (b.chrom, b.start - 400_000), p.outside("TLX3", 30000)),\n        ("inside BCL11B with inside TLX3",\n         p.inside("BCL11B"), p.inside("TLX3")),\n    ]:\n        check(f"setup: {what}: both ends are on the legacy panel",\n              ann.region_for(*a, p.panel) is not None\n              and ann.region_for(*c, p.panel) is not None)\n        row = p.annotate("TRA", a, c)\n        check(f"{what} takes the row\'s name, defining and reportable",\n              row["known_pair"] == want and row["tier"] == "defining"\n              and row["match_quality"] == "full" and row["reportable"] == "yes",\n              f"labels {row[\'gene_a\']} x {row[\'gene_b\']}; "\n              f"known_pair={row[\'known_pair\']!r} tier={row[\'tier\']!r} "\n              f"reportable={row[\'reportable\']!r}")\n\n\ndef test_anchor_rule(ann):\n'),
    ('    test_span_guard(ann)\n\n    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")\n',
     '    test_span_guard(ann)\n    test_legacy_all_panel(ann)\n\n    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")\n'),
]

EDITS = {
    'assets/al_fusion_dictionary.tsv': EDITS_0,
    'assets/panel_consistency_exceptions.tsv': EDITS_1,
    'docs/PHASE1_PROPOSED_FUSION_ROWS.tsv': EDITS_2,
    'bin/check_panel_consistency.py': EDITS_3,
    'tests/test_panel_consistency.py': EDITS_4,
    'assets/al_fusion_dictionary.README': EDITS_5,
    'tests/test_fusion_labels.py': EDITS_6,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'fusion_rows_marks4_answers_v1',
                          '.marks4a.bak', EDITS))
