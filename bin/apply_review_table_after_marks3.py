#!/usr/bin/env python3
"""
apply_review_table_after_marks3.py

Three rows of the review table brought up to date after the marks of
21 Dec 2026, and the replay of the rows still unmarked.

  B02   The abstract of Akasaka 2007 has now been read, for the mark on
        G10; it gives t(14;19)(q32;q13) for CEBPA, the name B02 proposes.
  D05   The name it proposed for the one PAX5, JAK2 row that stays was the
        old t(9;9) name. It now shows the name marked in G12.
  G22   Settled: B10 and B11 are applied, so TRA_TRD_locus has rows for
        LMO2 and LMO1.

Header: each unmarked row that proposes a change was applied alone and the
18 stored analyses of 6 patients were replayed. A13 changes a note on 46
rows (ten small deletions and insertions inside the interval PAN3, CDX2
and FLT3 share, in all six patients, none reported). The other 71 change
no stored junction, under aWGS_AL_v2 or under the panels as run.

Only docs/PHASE1_PROPOSED_FUSION_ROWS.tsv changes.

Usage
-----
    python3 bin/apply_review_table_after_marks3.py --check
    python3 bin/apply_review_table_after_marks3.py
    python3 bin/apply_review_table_after_marks3.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": [
        ('B02\tB new named pair, reported today through an anchor without a name\tadd row\tdictionary\tIGH\tCEBPA\tt(14;19)(q32;q13)\tALL\tdefining\t\tB-ALL with IGH rearrangement\tdoi:10.1182/blood-2006-08-041012 (Akasaka 2007); design 5.2\tpaper found; its title names IGH translocations of five CEBP genes, not CEBPA by name\tas B01; CEBPB, CEBPD and CEBPE have rows\tWritten like its three sibling rows, tier included.\t\n',
         "B02\tB new named pair, reported today through an anchor without a name\tadd row\tdictionary\tIGH\tCEBPA\tt(14;19)(q32;q13)\tALL\tdefining\t\tB-ALL with IGH rearrangement\tdoi:10.1182/blood-2006-08-041012 (Akasaka 2007); design 5.2\tabstract read on 21 Dec 2026 (Europe PMC record of PMID 17170124): 't(14;19)(q32;q13) involved CEBPA'; full text not opened\tas B01; CEBPB, CEBPD and CEBPE have rows\tWritten like its three sibling rows, tier included.\t\n"),
        ('D05\tD existing rows: duplicates\tmerge into one row\tdictionary\tPAX5\tJAK2\tt(9;9)(p13;p24)\tALL\tactionable\t\tB-ALL, PAX5alt / Ph-like overlap, JAK-class\tWHO-5 (both rows)\t\trows 135 and 156\t\t\n',
         'D05\tD existing rows: duplicates\tmerge into one row\tdictionary\tPAX5\tJAK2\tinv(9)(p13.2p24.1)\tALL\tactionable\t\tB-ALL, PAX5alt / Ph-like overlap, JAK-class\tWHO-5 (both rows)\t\trows 135 and 156\tThe name is the one marked in G12 on 21 Dec 2026; both rows carry it. What is left to decide here is only that one row goes.\t\n'),
        ('G22\tG existing name that disagrees with gene positions\tanswer to your check\tdictionary\tTRA_TRD_locus\tLMO1, LMO2\t\tALL\t\t\t\t\t\tno TRA_TRD_locus row names LMO1 or LMO2. The locus has rows for TAL1 (181), TLX1 (183), NKX2-5 (190) and MYC (201). The t(11;14) names sat on the TRB_locus rows 185 and 186 (G02, G03)\tB10 and B11 propose TRA_TRD_locus::LMO2, t(11;14)(p13;q11.2), and TRA_TRD_locus::LMO1, t(11;14)(p15;q11.2). They are unmarked. Until they are in, a TRA/TRD junction with LMO1 or LMO2 is reported through the TRA/TRD anchor without a name.\t\n',
         'G22\tG existing name that disagrees with gene positions\tanswer to your check\tdictionary\tTRA_TRD_locus\tLMO1, LMO2\t\tALL\t\t\t\t\t\tno TRA_TRD_locus row names LMO1 or LMO2. The locus has rows for TAL1 (181), TLX1 (183), NKX2-5 (190) and MYC (201). The t(11;14) names sat on the TRB_locus rows 185 and 186 (G02, G03)\tB10 and B11 propose TRA_TRD_locus::LMO2, t(11;14)(p13;q11.2), and TRA_TRD_locus::LMO1, t(11;14)(p15;q11.2). They are unmarked. Until they are in, a TRA/TRD junction with LMO1 or LMO2 is reported through the TRA/TRD anchor without a name.\tsettled (laboratory, 21 Dec 2026): B10 and B11 are accepted and applied, so TRA_TRD_locus now has rows for LMO2 and LMO1 with the t(11;14) names.\n'),
        ("# Rules for a name, as they now stand (assets/al_fusion_dictionary.README, under 'name'): the published form\n",
         "# Replay of the rows still unmarked (21 Dec 2026, 18 stored analyses of 6 patients). Each unmarked row that\n# proposes a change was applied alone and the analyses replayed. One row changes anything: A13 puts the note\n# below_span on 46 rows, ten small deletions and insertions in all six patients, none of them reported. The\n# other 71 change no stored junction, under aWGS_AL_v2 or under the panels as run. The stored tables hold only\n# junctions with an end on the legacy ALL panel the six patients were run with, so for a gene that panel does\n# not carry this says little.\n# Rules for a name, as they now stand (assets/al_fusion_dictionary.README, under 'name'): the published form\n"),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "review_table_after_marks3_v1",
                          ".aftermarks3.bak", EDITS))
