#!/usr/bin/env python3
"""
apply_fusion_rows_marks1_anchors.py

KAT6A and NPM1 become anchors, as marked by the laboratory on 21 Dec 2026
in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv (rows C04 and C05). The PTK2B
anchor (row C07) is deferred to phase 3 and is not added.

What is added
-------------
  KAT6A  promiscuous_5prime, AML, partner policy "any".
         Sources: doi:10.1182/blood.v91.9.3127 (Carapeti 1998, KAT6A with
         NCOA2); doi:10.1038/sj.leu.2404930 (Esteyries 2008, KAT6A with
         NCOA3); WHO-5 for KAT6A::CREBBP.
  NPM1   promiscuous_5prime, AML, partner policy "any".
         Sources: doi:10.1182/blood.2021012732 (Martelli 2021);
         doi:10.3324/haematol.2015.137364 (Campregher 2016).
  The band in each note is read from the T2T cytoband file.

Effect
------
A junction with one breakend inside the KAT6A or the NPM1 gene body is
reported whatever its partner. Outside the gene body the anchor does not
fire: the per-anchor window is phase 3. Both genes are also on the legacy
AML panel, so the anchors apply to a reanalysis on that panel too.

An anchor-only junction has no name and no tier. Its read support is in the
column support_reads of the annotated table and is to be shown beside it
in every table delivered.

Not added: PTK2B. In the replay preview the anchor newly reported 31
two-read junctions at four positions that recur across samples. The
laboratory deferred it to phase 3, to land together with the exclusion
list, and gave its class as kinase_other.

Also changed
------------
  tests/test_fusion_labels.py           a breakend inside either gene fires
                                        the anchor
  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv  the three marks

Usage
-----
    python3 bin/apply_fusion_rows_marks1_anchors.py --check
    python3 bin/apply_fusion_rows_marks1_anchors.py
    python3 bin/apply_fusion_rows_marks1_anchors.py --revert

Backup: <file>.marks1anchors.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# The rows go after the last row of the table, which is the expected text.
ANCHORS = [
    ('MYB\ttandem_duplication\tALL\tself\t6q23.3; MYB duplication as well as TRB::MYB.\n',
     'MYB\ttandem_duplication\tALL\tself\t6q23.3; MYB duplication as well as TRB::MYB.\nKAT6A\tpromiscuous_5prime\tAML\tany\t8p11.21 (T2T band). Partners described: CREBBP, EP300, NCOA2, NCOA3. Sources: doi:10.1182/blood.v91.9.3127 (Carapeti 1998); doi:10.1038/sj.leu.2404930 (Esteyries 2008); WHO-5 for KAT6A::CREBBP.\nNPM1\tpromiscuous_5prime\tAML\tany\t5q35.1 (T2T band). NPM1 rearrangement, which is not the exon 11 mutation. Sources: doi:10.1182/blood.2021012732 (Martelli 2021); doi:10.3324/haematol.2015.137364 (Campregher 2016).\n'),
]

REVIEW_TABLE = [
    ('C04\tC new anchor\tadd anchor (optional)\tanchors\tKAT6A\t\t\tAML\tpromiscuous_5prime\t\t\tCarapeti 1998, Esteyries 2008 (rows A02, A03); WHO-5 for KAT6A::CREBBP\tpaper found; its title names rearrangement of this gene\tno anchor; four partners named once A02 and A03 are in\tNeeded only for a partner outside CREBBP, EP300, NCOA2, NCOA3. REPLAY PREVIEW: newly reports 2 junctions, 1 read each, at the same position in 2 samples (chr7:70.91 Mb joined to KAT6A).\t\n',
     'C04\tC new anchor\tadd anchor (optional)\tanchors\tKAT6A\t\t\tAML\tpromiscuous_5prime\t\t\tCarapeti 1998, Esteyries 2008 (rows A02, A03); WHO-5 for KAT6A::CREBBP\tpaper found; its title names rearrangement of this gene\tno anchor; four partners named once A02 and A03 are in\tNeeded only for a partner outside CREBBP, EP300, NCOA2, NCOA3. REPLAY PREVIEW: newly reports 2 junctions, 1 read each, at the same position in 2 samples (chr7:70.91 Mb joined to KAT6A).\taccept (laboratory, 21 Dec 2026). APPLIED.\n'),
    ('C05\tC new anchor\tadd anchor (optional)\tanchors\tNPM1\t\t\tAML\tpromiscuous_5prime\t\t\tMartelli 2021, Campregher 2016 (rows A04 to A06)\tpaper found; title names the gene and the rearrangement class, not this pair\tno anchor\tNeeded only for a partner outside MLF1, RARA, CCDC28A, RPP30, HAUS1. The exon 11 insertion is not a junction between two genes and is not affected. REPLAY PREVIEW: newly reports 1 junction with 2 reads (chr2:64.92 Mb joined to NPM1).\t\n',
     'C05\tC new anchor\tadd anchor (optional)\tanchors\tNPM1\t\t\tAML\tpromiscuous_5prime\t\t\tMartelli 2021, Campregher 2016 (rows A04 to A06)\tpaper found; title names the gene and the rearrangement class, not this pair\tno anchor\tNeeded only for a partner outside MLF1, RARA, CCDC28A, RPP30, HAUS1. The exon 11 insertion is not a junction between two genes and is not affected. REPLAY PREVIEW: newly reports 1 junction with 2 reads (chr2:64.92 Mb joined to NPM1).\taccept (laboratory, 21 Dec 2026). APPLIED.\n'),
    ("C07\tC new anchor\tadd anchor\tanchors\tPTK2B\t\t\tALL\tkinase_ABL_class\t\t\tdoi:10.1056/nejmoa1403088 (Roberts 2014); doi:10.1200/jco.2016.69.0073 (Roberts 2017); design 5.2\tfound by full-text search only; I have not read the paper\tno anchor\tThe design lists PTK2B with the ABL-class kinases; the existing PTK2B::STAG2 row says 'other kinase'. Tell me which class you want; the two should agree. REPLAY PREVIEW: the anchor newly reports 31 junctions in 11 of the 18 stored samples, every one with 2 supporting reads, at four positions that recur across samples (chr5:36.08 Mb, chr5:171.99 Mb, chr22:36.69 Mb, chrX:88.19 Mb, each joined to PTK2B). On the legacy ALL panel as run: 22 gained, and 9 TLX3-anchor junctions gain PTK2B beside it. Junctions that recur at one position across samples are what the derived exclusion list of phase 3 is for; you may prefer this anchor to land with that list.\t\n",
     "C07\tC new anchor\tadd anchor\tanchors\tPTK2B\t\t\tALL\tkinase_ABL_class\t\t\tdoi:10.1056/nejmoa1403088 (Roberts 2014); doi:10.1200/jco.2016.69.0073 (Roberts 2017); design 5.2\tfound by full-text search only; I have not read the paper\tno anchor\tThe design lists PTK2B with the ABL-class kinases; the existing PTK2B::STAG2 row says 'other kinase'. Tell me which class you want; the two should agree. REPLAY PREVIEW: the anchor newly reports 31 junctions in 11 of the 18 stored samples, every one with 2 supporting reads, at four positions that recur across samples (chr5:36.08 Mb, chr5:171.99 Mb, chr22:36.69 Mb, chrX:88.19 Mb, each joined to PTK2B). On the legacy ALL panel as run: 22 gained, and 9 TLX3-anchor junctions gain PTK2B beside it. Junctions that recur at one position across samples are what the derived exclusion list of phase 3 is for; you may prefer this anchor to land with that list.\tdefer to phase 3, to land with the exclusion list; the class is kinase_other, not kinase_ABL_class (laboratory, 21 Dec 2026). NOT APPLIED in phase 1.\n"),
]

LABEL_TEST = [
    ('''              f"anchor={row['anchor']!r} reportable={row['reportable']!r}")


def test_span_guard(ann):
''',
     '''              f"anchor={row['anchor']!r} reportable={row['reportable']!r}")

    # KAT6A and NPM1: anchors since the marks of 21 Dec 2026. NPM1 shares a
    # merged interval with TLX3, so its flank must not fire the anchor.
    for gene in ("KAT6A", "NPM1"):
        row = p.annotate("TRA", off_panel, p.inside(gene), support="2")
        check(f"off-panel partner with a breakend inside {gene}: anchor fires",
              gene in row["anchor"].split(",") and row["reportable"] == "yes",
              f"anchor={row['anchor']!r} reportable={row['reportable']!r}")
    row = p.annotate("TRA", off_panel, p.outside("NPM1", 20000), support="2")
    check("off-panel partner with 20 kb outside NPM1: no anchor",
          row["anchor"] == "" and row["reportable"] == "no",
          f"anchor={row['anchor']!r} reportable={row['reportable']!r}")


def test_span_guard(ann):
'''),
]

EDITS = {
    "assets/al_fusion_anchors.tsv": ANCHORS,
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": REVIEW_TABLE,
    "tests/test_fusion_labels.py": LABEL_TEST,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "fusion_rows_marks1_anchors_v1",
                          ".marks1anchors.bak", EDITS))
