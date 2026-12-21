#!/usr/bin/env python3
"""
apply_fusion_rows_marks3_tra_trd.py

Two dictionary rows for the TRA/TRD translocations of LMO2 and LMO1, rows
B10 and B11 of the review table, accepted by the laboratory on 21 Dec 2026.

    TRA_TRD_locus, LMO2    t(11;14)(p13;q11.2)    ALL, defining
    TRA_TRD_locus, LMO1    t(11;14)(p15;q11.2)    ALL, defining

Why
---
The dictionary had no TRA/TRD row for LMO1 or LMO2. The t(11;14) names sat
on the TRB_locus rows, where they named the wrong chromosome; those rows
were renamed, or wait for their mark, in group G. A junction between the
TRA/TRD locus and LMO2 or LMO1 was reported through the TRA/TRD anchor
without a name. It now carries one.

The rows are written like TRA_TRD_locus, TAL1: disease ALL, tier defining,
the entity text of the TRB_locus row for the same gene. References: Boehm
1991 for both, Royer-Pokora 1991 for LMO2; both found by title and not
read. No frequency is written, none having been looked up.

Checked
-------
Replay, 18 stored analyses of 6 patients: identical under aWGS_AL_v2 and
under the panels as run. No stored analysis has a junction between the
TRA/TRD locus and LMO2 or LMO1, so the rows name nothing there.
The gate has no open finding on the three panels and needs no new
exception: the legacy ALL panel carries both loci.

Usage
-----
    python3 bin/apply_fusion_rows_marks3_tra_trd.py --check
    python3 bin/apply_fusion_rows_marks3_tra_trd.py
    python3 bin/apply_fusion_rows_marks3_tra_trd.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

DICTIONARY = [
    ("IKZF2\tNOTCH1\tt(2;9)(q34;q34.3)\tALL\temerging\t\tT-LBL with NOTCH1 fusion (provisional)\t\tdoi:10.1002/pbc.29926 (Salmeron-Villalobos 2022, Pediatr Blood Cancer 69:e29926, as NOTCH1-IKZF2)\tIKZF2 is the 5' partner: the paper's Results give IKZF2 exon 6 joined to NOTCH1 exon 27, a protein with the DNA-binding domains of IKZF2 and the transmembrane and intracellular part of NOTCH1 (read as full-text passages; figures not seen). The paper writes the fusion NOTCH1-IKZF2, and its Discussion says NOTCH1 loses its C-terminal PEST domain, which does not fit a 3' NOTCH1. Name as published, t(2;9)(q34;q34.3); the T2T bands are the same. Reported in paediatric T-LBL. Entity text from the design summary.\t\n",
     "IKZF2\tNOTCH1\tt(2;9)(q34;q34.3)\tALL\temerging\t\tT-LBL with NOTCH1 fusion (provisional)\t\tdoi:10.1002/pbc.29926 (Salmeron-Villalobos 2022, Pediatr Blood Cancer 69:e29926, as NOTCH1-IKZF2)\tIKZF2 is the 5' partner: the paper's Results give IKZF2 exon 6 joined to NOTCH1 exon 27, a protein with the DNA-binding domains of IKZF2 and the transmembrane and intracellular part of NOTCH1 (read as full-text passages; figures not seen). The paper writes the fusion NOTCH1-IKZF2, and its Discussion says NOTCH1 loses its C-terminal PEST domain, which does not fit a 3' NOTCH1. Name as published, t(2;9)(q34;q34.3); the T2T bands are the same. Reported in paediatric T-LBL. Entity text from the design summary.\t\nTRA_TRD_locus\tLMO2\tt(11;14)(p13;q11.2)\tALL\tdefining\t\tT-ALL with LMO2 rearrangement\t\tdoi:10.1073/pnas.88.10.4367 (Boehm 1991); Royer-Pokora 1991, Oncogene (openalex.org/W206615838)\tRow added on 21 Dec 2026 (review table B10), written like the row TRA_TRD_locus, TAL1. Until then such a junction was reported through the TRA/TRD anchor without a name, and the t(11;14) name sat on the TRB_locus row. Papers found by title, which name the gene by its old names; not read. No frequency is given because none was looked up.\t\nTRA_TRD_locus\tLMO1\tt(11;14)(p15;q11.2)\tALL\tdefining\t\tT-ALL with LMO1 rearrangement\t\tdoi:10.1073/pnas.88.10.4367 (Boehm 1991)\tRow added on 21 Dec 2026 (review table B11), written like the row TRA_TRD_locus, TAL1. Until then such a junction was reported through the TRA/TRD anchor without a name, and the t(11;14) name sat on the TRB_locus row. Paper found by title, which names the gene family by its old name (rhombotin) and translocations to 11p15; not read. No frequency is given because none was looked up.\t\n"),
]

REVIEW_TABLE = [
    ("B10\tB new named pair, reported today through an anchor without a name\tadd row\tdictionary\tTRA_TRD_locus\tLMO2\tt(11;14)(p13;q11.2)\tALL\tdefining\t\tT-ALL with LMO2 rearrangement\tdoi:10.1073/pnas.88.10.4367 (Boehm 1991); Royer-Pokora 1991, Oncogene (openalex.org/W206615838); design 5.3\tpaper found; its title names the fusion by the genes' old names\treported through the TRA/TRD anchor, no name\tWritten like TRA_TRD_locus::TAL1.\t\n",
     "B10\tB new named pair, reported today through an anchor without a name\tadd row\tdictionary\tTRA_TRD_locus\tLMO2\tt(11;14)(p13;q11.2)\tALL\tdefining\t\tT-ALL with LMO2 rearrangement\tdoi:10.1073/pnas.88.10.4367 (Boehm 1991); Royer-Pokora 1991, Oncogene (openalex.org/W206615838); design 5.3\tpaper found; its title names the fusion by the genes' old names\treported through the TRA/TRD anchor, no name\tWritten like TRA_TRD_locus::TAL1.\taccept (laboratory, 21 Dec 2026). APPLIED: the row is added with the t(11;14) name. Replay (18 stored analyses of 6 patients): no junction changes under aWGS_AL_v2 or the panels as run; none of the stored analyses has a junction between the TRA/TRD locus and LMO2 or LMO1.\n"),
    ('B11\tB new named pair, reported today through an anchor without a name\tadd row\tdictionary\tTRA_TRD_locus\tLMO1\tt(11;14)(p15;q11.2)\tALL\tdefining\t\tT-ALL with LMO1 rearrangement\tdoi:10.1073/pnas.88.10.4367 (Boehm 1991); design 5.3\tpaper found; its title names the gene family by its old name (rhombotin) and translocations to 11p15\tas B10\t\t\n',
     'B11\tB new named pair, reported today through an anchor without a name\tadd row\tdictionary\tTRA_TRD_locus\tLMO1\tt(11;14)(p15;q11.2)\tALL\tdefining\t\tT-ALL with LMO1 rearrangement\tdoi:10.1073/pnas.88.10.4367 (Boehm 1991); design 5.3\tpaper found; its title names the gene family by its old name (rhombotin) and translocations to 11p15\tas B10\t\taccept (laboratory, 21 Dec 2026). APPLIED: the row is added with the t(11;14) name. Replay (18 stored analyses of 6 patients): no junction changes under aWGS_AL_v2 or the panels as run; none of the stored analyses has a junction between the TRA/TRD locus and LMO2 or LMO1.\n'),
]

EDITS = {
    "assets/al_fusion_dictionary.tsv": DICTIONARY,
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": REVIEW_TABLE,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "fusion_rows_marks3_tra_trd_v1",
                          ".marks3t.bak", EDITS))
