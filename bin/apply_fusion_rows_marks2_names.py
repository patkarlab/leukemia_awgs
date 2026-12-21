#!/usr/bin/env python3
"""
apply_fusion_rows_marks2_names.py

The two dictionary rows added on 21 Dec 2026 are brought under the
laboratory's rule for names, given the same day: where a publication gives
a karyotype and it differs from the T2T band, the published one wins.

  RARA::NABP1     name t(2;17)(q32.3;q21.2) -> t(2;17)(q32;q21). The paper
                  (Won 2013, doi:10.1182/blood-2012-04-423129) gives the
                  karyotype der(2)t(2;17)(q32;q21) in its abstract. The
                  earlier name was written from the T2T bands.

  IKZF2::NOTCH1   reference panel:new_fusion -> Salmeron-Villalobos 2022,
                  Pediatr Blood Cancer 69:e29926, doi:10.1002/pbc.29926,
                  as the laboratory gave it. Read as full-text passages,
                  not the figures: the Results join IKZF2 exon 6 to NOTCH1
                  exon 27 and describe a protein with the DNA-binding
                  domains of IKZF2 and the transmembrane and intracellular
                  part of NOTCH1, so IKZF2 is the 5\' partner and the row
                  order stands. The paper gives t(2;9)(q34;q34.3), which is
                  the name already written. The notes record a caveat: the
                  paper writes the fusion NOTCH1-IKZF2, and its Discussion
                  says NOTCH1 loses its PEST domain, which does not fit a
                  3\' NOTCH1.

No junction changes its name: neither pair occurs in the stored result sets.

Also
  README.md                          three rows, not four, now carry a
                                     panel: reference
  assets/al_fusion_dictionary.README the rules for a name, as the laboratory
                                     gave them, beside the name column
  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
                                     rows A09 and A20, and the rule in the
                                     header

Author names are written without accents so that the tables stay ASCII.

Usage
-----
    python3 bin/apply_fusion_rows_marks2_names.py --check
    python3 bin/apply_fusion_rows_marks2_names.py
    python3 bin/apply_fusion_rows_marks2_names.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "assets/al_fusion_dictionary.tsv": [
        ('RARA\tNABP1\tt(2;17)(q32.3;q21.2)\tAML\tdefining\t\tAPL with other RARA rearrangement\t\tdoi:10.1182/blood-2012-04-423129 (Won 2013, as OBFC2A::RARA)\tvariant APL. NABP1 is the current symbol of OBFC2A. Band of NABP1 from the T2T cytoband file; tier and entity as the other variant RARA rows.\t\n',
         "RARA\tNABP1\tt(2;17)(q32;q21)\tAML\tdefining\t\tAPL with other RARA rearrangement\t\tdoi:10.1182/blood-2012-04-423129 (Won 2013, as OBFC2A::RARA)\tvariant APL. NABP1 is the current symbol of OBFC2A. Name as published: the paper's karyotype is der(2)t(2;17)(q32;q21) (abstract). The T2T bands are 2q32.3 and 17q21.2; the published bands stand. Tier and entity as the other variant RARA rows.\t\n"),
        ("IKZF2\tNOTCH1\tt(2;9)(q34;q34.3)\tALL\temerging\t\tT-LBL with NOTCH1 fusion (provisional)\t\tpanel:new_fusion\tNew fusion, the laboratory's designation; no publication found. Entity text from the design summary. Name written from the T2T bands of the two genes.\t\n",
         "IKZF2\tNOTCH1\tt(2;9)(q34;q34.3)\tALL\temerging\t\tT-LBL with NOTCH1 fusion (provisional)\t\tdoi:10.1002/pbc.29926 (Salmeron-Villalobos 2022, Pediatr Blood Cancer 69:e29926, as NOTCH1-IKZF2)\tIKZF2 is the 5' partner: the paper's Results give IKZF2 exon 6 joined to NOTCH1 exon 27, a protein with the DNA-binding domains of IKZF2 and the transmembrane and intracellular part of NOTCH1 (read as full-text passages; figures not seen). The paper writes the fusion NOTCH1-IKZF2, and its Discussion says NOTCH1 loses its C-terminal PEST domain, which does not fit a 3' NOTCH1. Name as published, t(2;9)(q34;q34.3); the T2T bands are the same. Reported in paediatric T-LBL. Entity text from the design summary.\t\n"),
    ],
    "README.md": [
        ('6. **Four `emerging`-tier dictionary rows carry `panel:` references** rather\n',
         '6. **Three `emerging`-tier dictionary rows carry `panel:` references** rather\n'),
    ],
    "assets/al_fusion_dictionary.README": [
        ('  name                   Cytogenetic notation, e.g. t(8;21)(q22;q22.1)\n',
         "  name                   Cytogenetic notation, e.g. t(8;21)(q22;q22.1).\n                         Where a publication gives a karyotype, the row\n                         carries the published one, even where its bands\n                         differ from the T2T cytoband file. Otherwise the\n                         bands are those of the two genes on T2T. Two\n                         genes on one chromosome, with no published\n                         karyotype, are named from gene order and strand:\n                         opposite strands, inv; same strand with the 5'\n                         partner upstream, del; same strand with the 5'\n                         partner downstream, dup (a duplication-type\n                         junction). Say in the notes when a name is\n                         inferred in this way.\n"),
    ],
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": [
        ('A09\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tNABP1\tRARG\t\tAML\t\t\t\tdesign 5.1 names NABP1 as a RARG partner\tI found no publication of NABP1 with RARG. NABP1 is the current symbol of OBFC2A, and OBFC2A::RARA is published: doi:10.1182/blood-2012-04-423129 (Won 2013), title names the fusion.\tno row for NABP1 with either receptor; NABP1::RARA would be reported through the RARA anchor, unnamed\tThe design summary and the literature disagree, so I ask: is the intended pair NABP1::RARA? If yes I add that row, written like the other variant RARA rows, and no RARG row.\tchange: NABP1::RARA; the RARG pairing in the design summary is an error (laboratory, 21 Dec 2026). APPLIED as RARA, NABP1, t(2;17)(q32.3;q21.2), defining, source Won 2013; tier and entity follow the other variant RARA rows.\n',
         'A09\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tNABP1\tRARG\t\tAML\t\t\t\tdesign 5.1 names NABP1 as a RARG partner\tI found no publication of NABP1 with RARG. NABP1 is the current symbol of OBFC2A, and OBFC2A::RARA is published: doi:10.1182/blood-2012-04-423129 (Won 2013), title names the fusion.\tno row for NABP1 with either receptor; NABP1::RARA would be reported through the RARA anchor, unnamed\tThe design summary and the literature disagree, so I ask: is the intended pair NABP1::RARA? If yes I add that row, written like the other variant RARA rows, and no RARG row.\tchange: NABP1::RARA; the RARG pairing in the design summary is an error (laboratory, 21 Dec 2026). APPLIED as RARA, NABP1, t(2;17)(q32.3;q21.2), defining, source Won 2013; tier and entity follow the other variant RARA rows. Name changed on 21 Dec 2026 to the published karyotype, t(2;17)(q32;q21) (Won 2013, abstract: der(2)t(2;17)(q32;q21)), under the rule that a published karyotype wins over the T2T band.\n'),
        ('A20\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tIKZF2\tNOTCH1\t\tALL\t\t\t\tdesign 5.3\tdesign summary only; I found no publication\tno row\tI found no publication naming this pair. If you have the source I add the row; with anchor C08 the junction would be reported without a name.\taccept: emerging tier, source marked new fusion (laboratory, 21 Dec 2026). APPLIED with the name t(2;9)(q34;q34.3), written from the T2T bands of the two genes, and the entity text of the design summary.\n',
         "A20\tA new named pair, no route today\tQUESTION, no row proposed\tdictionary\tIKZF2\tNOTCH1\t\tALL\t\t\t\tdoi:10.1002/pbc.29926 (Salmeron-Villalobos 2022, Pediatr Blood Cancer 69:e29926); design 5.3\tpaper read as full-text passages (Wiley Scholar Gateway), figures not seen: 'NOTCH1-IKZF2, resulting from rearrangement t(2;9)(q34;q34.3)'; 'binds IKZF2 exon 6 to NOTCH1 exon 27, resulting in a chimeric protein containing the DNA-binding domains of IKZF2 and the transmembrane and intracellular subunit of NOTCH1'\tno row\tI found no publication naming this pair. If you have the source I add the row; with anchor C08 the junction would be reported without a name.\taccept: emerging tier, source marked new fusion (laboratory, 21 Dec 2026). APPLIED with the name t(2;9)(q34;q34.3), written from the T2T bands of the two genes, and the entity text of the design summary. Source replaced on 21 Dec 2026 by Salmeron-Villalobos 2022 (laboratory). The 5' partner is IKZF2 by the paper's Results, so the row order IKZF2, NOTCH1 stands, and the published karyotype equals the name already written. Caveat, also in the row's notes: the paper writes the fusion NOTCH1-IKZF2 and its Discussion says NOTCH1 loses its PEST domain, which does not fit a 3' NOTCH1; I could not see the figure that draws the fusion.\n"),
        ('# A row needs a name: the annotator reports a junction matched by a nameless row as unnamed, and the gate now\n',
         '# Name rule (laboratory, 21 Dec 2026): where a publication gives a karyotype and it differs from the T2T band, the\n# published one wins. The names of the two rows already applied were checked against it: RARA::NABP1 became\n# t(2;17)(q32;q21); IKZF2::NOTCH1 was already the published t(2;9)(q34;q34.3). Author names are written without\n# accents so that the tables stay ASCII.\n# A row needs a name: the annotator reports a junction matched by a nameless row as unnamed, and the gate now\n'),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "fusion_rows_marks2_names_v1",
                          ".marks2names.bak", EDITS))
