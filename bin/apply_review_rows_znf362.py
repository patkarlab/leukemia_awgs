#!/usr/bin/env python3
"""
apply_review_rows_znf362.py

Review table: two proposed rows for ZNF362 (group I), for the laboratory's
mark. Nothing in the dictionary changes.

Why
---
The B-lymphoblastic validation case of December carries a junction of
ZNF362 with SMARCA2 (82 molecules, three callers) where the methylation
classifier expects a ZNF384 rearrangement. It is reported anchor-only.
The laboratory asked (21 Dec 2026) for a proposed row for
SMARCA2::ZNF362, a check of TAF15::ZNF362, the entity and the source
read. Both are in Li 2018 (PNAS), three patients and one; the ICC texts
place ZNF362 rearrangements with, or beside, B-ALL with ZNF384
rearrangement; WHO-5 does not mention ZNF362.

  I01  ZNF362, SMARCA2  add row     t(1;9)(p35.1;p24.3), inferred
  I02  ZNF362, TAF15    change row  bands, entity text, reference

Until marked, the junction stays anchor-only and reported.

Change
------
  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv   rows I01 and I02 after H04

Usage
-----
    python3 bin/apply_review_rows_znf362.py --check
    python3 bin/apply_review_rows_znf362.py
    python3 bin/apply_review_rows_znf362.py --revert

Backup: <file>.znf362.bak beside the patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'docs/PHASE1_PROPOSED_FUSION_ROWS.tsv': [("H04\tH MECOM partner by gene or band (enhancer and MECOM work)\tadd row\tdictionary\tMECOM\tARID1B\tt(3;6)(q26.2;q25)\tAML\tdefining\t\tAML with MECOM rearrangement\tWHO-5; doi:10.1038/s41467-021-25862-3 (Ottema 2021)\tAbstracts read 21 Dec 2026. ARID1B is in no abstract. Ottema 2021, full text: 'regions near the genes CDK6 (6q11), ARID1B (7q24), and THADA (2p21) had been translocated to EVI1 in t(3;6), t(3;7) or t(2;3) AML, respectively' and 'The loci donating their enhancer to EVI1 harbor genes that are normally expressed in early HSPCs, e.g., MYC, ARID1B, CDK6, THADA, or GATA2.' The paper names ARID1B as the laboratory said; its bands for ARID1B and CDK6 are exchanged, and its figure was not read. Ottema 2020 does not name ARID1B in its abstract.\treported through no rule unless a breakend lies in the MECOM gene body\tpartner_b_band 6q25.3, from the T2T cytoband file at the gene's position.\taccept, tier defining (laboratory, 21 Dec 2026). APPLIED: MECOM, ARID1B, t(3;6)(q26.2;q25), band 6q25.3.\n", "H04\tH MECOM partner by gene or band (enhancer and MECOM work)\tadd row\tdictionary\tMECOM\tARID1B\tt(3;6)(q26.2;q25)\tAML\tdefining\t\tAML with MECOM rearrangement\tWHO-5; doi:10.1038/s41467-021-25862-3 (Ottema 2021)\tAbstracts read 21 Dec 2026. ARID1B is in no abstract. Ottema 2021, full text: 'regions near the genes CDK6 (6q11), ARID1B (7q24), and THADA (2p21) had been translocated to EVI1 in t(3;6), t(3;7) or t(2;3) AML, respectively' and 'The loci donating their enhancer to EVI1 harbor genes that are normally expressed in early HSPCs, e.g., MYC, ARID1B, CDK6, THADA, or GATA2.' The paper names ARID1B as the laboratory said; its bands for ARID1B and CDK6 are exchanged, and its figure was not read. Ottema 2020 does not name ARID1B in its abstract.\treported through no rule unless a breakend lies in the MECOM gene body\tpartner_b_band 6q25.3, from the T2T cytoband file at the gene's position.\taccept, tier defining (laboratory, 21 Dec 2026). APPLIED: MECOM, ARID1B, t(3;6)(q26.2;q25), band 6q25.3.\nI01\tI ZNF362 partner (validation case, for mark)\tadd row\tdictionary\tZNF362\tSMARCA2\tt(1;9)(p35.1;p24.3)\tALL\temerging\t\tB-ALL, ZNF384 rearranged-like (ICC 2022, provisional); the two ICC texts differ on whether ZNF362 belongs under 'ZNF384(362) rearrangement'\tdoi:10.1073/pnas.1814397115 (Li 2018); doi:10.1182/blood.2022015850 (Arber 2022, ICC); doi:10.1007/s00428-022-03448-8 (ICC, B-ALL paper)\tRead 21 Dec 2026. Li 2018 (full text, 1,223 B-ALL): 'Four cases harbored previously undescribed ZNF362 rearrangements (n = 4), including SMARCA2-ZNF362 (n = 3) and TAF15-ZNF362 (n = 1). These cases clustered within the G5 subgroup, otherwise associated with ZNF384 fusions'. ICC 2022 (Arber, excerpt only): 'B-ALL with ZNF384(362) rearrangement' and 'Provisional entity: B-ALL, ZNF384 rearranged-like'. ICC B-ALL paper (full text): 'B-ALL with ZNF362 rearrangements were originally included in this category ... but further data suggest that they may be best considered in the B-ALL, ZNF384-rearranged-like provisional category'. WHO-5 (Alaggio 2022, full text): ZNF384 rearrangement under 'B-ALL with other defined genetic abnormalities'; ZNF362 is not mentioned. Zaliova 2021 (full text): rearrangement of ZNF362 in some 'ZNF384r-like' leukaemias. No cohort beyond Li 2018 was found for either pair. No paper read prints a karyotype for either.\tno row; ZNF362 is an anchor (promiscuous_3prime), so the junction is reported anchor-only. One December validation case, the B-lymphoblastic one, carries it: 82 molecules, three callers, both derivative junctions, both breakends inside the genes; the methylation classifier expects a ZNF384 rearrangement there\tName inferred from gene positions (ZNF362 1p35.1, SMARCA2 9p24.3; NCBI Gene) and to be marked inferred; no published karyotype found. Tier emerging proposed because WHO-5 does not name ZNF362 and ICC is provisional; the laboratory may prefer defining, as the ZNF384 rows. Three patients in the one source.\tFOR THE LABORATORY'S MARK. NOT APPLIED: the junction stays anchor-only and reported.\nI02\tI ZNF362 partner (validation case, for mark)\tchange row\tdictionary\tZNF362\tTAF15\tt(1;17)(p35.1;q12)\tALL\temerging\t\tas I01; the row now reads 'B-ALL, ZNF362-rearranged'\tdoi:10.1073/pnas.1814397115 (Li 2018); doi:10.1182/blood.2022015850 (Arber 2022, ICC); doi:10.1007/s00428-022-03448-8 (ICC, B-ALL paper)\tRead 21 Dec 2026. Li 2018 (full text, 1,223 B-ALL): 'Four cases harbored previously undescribed ZNF362 rearrangements (n = 4), including SMARCA2-ZNF362 (n = 3) and TAF15-ZNF362 (n = 1). These cases clustered within the G5 subgroup, otherwise associated with ZNF384 fusions'. ICC 2022 (Arber, excerpt only): 'B-ALL with ZNF384(362) rearrangement' and 'Provisional entity: B-ALL, ZNF384 rearranged-like'. ICC B-ALL paper (full text): 'B-ALL with ZNF362 rearrangements were originally included in this category ... but further data suggest that they may be best considered in the B-ALL, ZNF384-rearranged-like provisional category'. WHO-5 (Alaggio 2022, full text): ZNF384 rearrangement under 'B-ALL with other defined genetic abnormalities'; ZNF362 is not mentioned. Zaliova 2021 (full text): rearrangement of ZNF362 in some 'ZNF384r-like' leukaemias. No cohort beyond Li 2018 was found for either pair. No paper read prints a karyotype for either. The row's present reference, PMID:33450002, was not checked and is not one of the papers read.\trow exists: ZNF362, TAF15, t(1;17), emerging, 'B-ALL, ZNF362-rearranged', PMID:33450002\tChecked as asked: the pair is published (one patient in Li 2018). Proposed: bands in the name (inferred; TAF15 17q12), the entity text of I01, and Li 2018 as the reference in place of, or beside, the unchecked PMID.\tFOR THE LABORATORY'S MARK. NOT APPLIED.\n")]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "review_rows_znf362_v1", ".znf362.bak", EDITS))
