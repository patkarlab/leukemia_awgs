#!/usr/bin/env python3
"""
apply_review_table_replay_preview.py

The review table of proposed dictionary and anchor rows gains what a replay
of the stored result sets shows each proposal would do.

Why
---
The table asks for a mark on each proposal. Two proposals look harmless on
paper and are not: applied to a scratch copy of the tables and replayed on
the 18 stored samples, the PTK2B anchor newly reports 31 two-read junctions
at four positions that recur across samples, and the band for CHIC2 names 28
small events inside the PDGFRA interval in every sample, because the two
genes share a band. That belongs on the rows before they are marked.

Change
------
  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
      A paragraph in the header with the totals of the preview and what the
      new rows do to the panel-consistency gate on each panel. A sentence
      beginning REPLAY PREVIEW appended to the note of rows A13, C04, C05,
      C07 and E04. No proposal is added, removed or reworded, and no mark is
      filled in.

Nothing in assets/ changes. The preview ran on a copy outside the
repository; whether any of those junctions is true is not judged here.

Usage
-----
    python3 bin/apply_review_table_replay_preview.py --check
    python3 bin/apply_review_table_replay_preview.py
    python3 bin/apply_review_table_replay_preview.py --revert

Backup: <file>.replaypreview.bak beside the patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

TABLE_EDITS = [
    ('# Testing is regression only: these rows change which junctions get a name; whether a call is true is yours to judge.\n',
     "# Testing is regression only: these rows change which junctions get a name; whether a call is true is yours to judge.\n#\n# Replay preview (added after the table was first written). Every proposal that changes a table was applied to a\n# scratch copy and the 18 stored samples (6 result sets) were re-annotated. Under aWGS_AL_v2: 62 junctions newly\n# reported, 0 lost, 46 with a changed note. All 62 come from four proposals, marked REPLAY PREVIEW in their note:\n# C07 (31), E04 (28), C04 (2), C05 (1). No row of groups A, B or D names or renames any stored junction.\n# Bands for the E rows were computed from the T2T cytoband file and the RefSeq T2T annotation; every gene lies in\n# one band. With all proposals applied the panel-consistency gate has no open finding on aWGS_AL_v2 once the 30\n# 'Decision pending' exception rows are deleted. On the legacy panels the new rows and anchors raise 15 (AML) and\n# 17 (ALL) findings, because those panels do not carry the genes; I will list them as exceptions for the legacy\n# panels, which leaves legacy output as it is, unless you say otherwise.\n"),
    ('E04\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRA\tCHIC2\tdel(4)(q12)\tAML\tactionable\t\tMLN with PDGFRA rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tCHIC2 is off the panel. PDGFRA is an anchor, so the junction is reported today, without this name.\t\n',
     'E04\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRA\tCHIC2\tdel(4)(q12)\tAML\tactionable\t\tMLN with PDGFRA rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tCHIC2 is off the panel. PDGFRA is an anchor, so the junction is reported today, without this name. REPLAY PREVIEW: do not accept as written. With the band added, 28 small insertions and deletions inside the PDGFRA interval take the name del(4)(q12) in all 18 stored samples (18 of them one insertion at the same position), because CHIC2 and PDGFRA share band 4q12. Alternatives: keep the row as a standing exception (on T2T CHIC2 lies between FIP1L1 and PDGFRA, and the FIP1L1::PDGFRA row names the deletion), or add the band together with a min_span_bp of your choosing.\t\n'),
    ("C07\tC new anchor\tadd anchor\tanchors\tPTK2B\t\t\tALL\tkinase_ABL_class\t\t\tdoi:10.1056/nejmoa1403088 (Roberts 2014); doi:10.1200/jco.2016.69.0073 (Roberts 2017); design 5.2\tfound by full-text search only; I have not read the paper\tno anchor\tThe design lists PTK2B with the ABL-class kinases; the existing PTK2B::STAG2 row says 'other kinase'. Tell me which class you want; the two should agree.\t\n",
     "C07\tC new anchor\tadd anchor\tanchors\tPTK2B\t\t\tALL\tkinase_ABL_class\t\t\tdoi:10.1056/nejmoa1403088 (Roberts 2014); doi:10.1200/jco.2016.69.0073 (Roberts 2017); design 5.2\tfound by full-text search only; I have not read the paper\tno anchor\tThe design lists PTK2B with the ABL-class kinases; the existing PTK2B::STAG2 row says 'other kinase'. Tell me which class you want; the two should agree. REPLAY PREVIEW: the anchor newly reports 31 junctions in 11 of the 18 stored samples, every one with 2 supporting reads, at four positions that recur across samples (chr5:36.08 Mb, chr5:171.99 Mb, chr22:36.69 Mb, chrX:88.19 Mb, each joined to PTK2B). On the legacy ALL panel as run: 22 gained, and 9 TLX3-anchor junctions gain PTK2B beside it. Junctions that recur at one position across samples are what the derived exclusion list of phase 3 is for; you may prefer this anchor to land with that list.\t\n"),
    ('C04\tC new anchor\tadd anchor (optional)\tanchors\tKAT6A\t\t\tAML\tpromiscuous_5prime\t\t\tCarapeti 1998, Esteyries 2008 (rows A02, A03); WHO-5 for KAT6A::CREBBP\tpaper found; its title names rearrangement of this gene\tno anchor; four partners named once A02 and A03 are in\tNeeded only for a partner outside CREBBP, EP300, NCOA2, NCOA3.\t\n',
     'C04\tC new anchor\tadd anchor (optional)\tanchors\tKAT6A\t\t\tAML\tpromiscuous_5prime\t\t\tCarapeti 1998, Esteyries 2008 (rows A02, A03); WHO-5 for KAT6A::CREBBP\tpaper found; its title names rearrangement of this gene\tno anchor; four partners named once A02 and A03 are in\tNeeded only for a partner outside CREBBP, EP300, NCOA2, NCOA3. REPLAY PREVIEW: newly reports 2 junctions, 1 read each, at the same position in 2 samples (chr7:70.91 Mb joined to KAT6A).\t\n'),
    ('C05\tC new anchor\tadd anchor (optional)\tanchors\tNPM1\t\t\tAML\tpromiscuous_5prime\t\t\tMartelli 2021, Campregher 2016 (rows A04 to A06)\tpaper found; title names the gene and the rearrangement class, not this pair\tno anchor\tNeeded only for a partner outside MLF1, RARA, CCDC28A, RPP30, HAUS1. The exon 11 insertion is not a junction between two genes and is not affected.\t\n',
     'C05\tC new anchor\tadd anchor (optional)\tanchors\tNPM1\t\t\tAML\tpromiscuous_5prime\t\t\tMartelli 2021, Campregher 2016 (rows A04 to A06)\tpaper found; title names the gene and the rearrangement class, not this pair\tno anchor\tNeeded only for a partner outside MLF1, RARA, CCDC28A, RPP30, HAUS1. The exon 11 insertion is not a junction between two genes and is not affected. REPLAY PREVIEW: newly reports 1 junction with 2 reads (chr2:64.92 Mb joined to NPM1).\t\n'),
    ("A13\tA new named pair, no route today\tadd row\tdictionary\tPAN3\tCDX2/FLT3\tdel(13)(q12.2q12.2)\tALL\tdefining\t30000\tB-ALL, CDX2/UBTF\tdoi:10.1182/blood.2022015444 (Kimura 2022); doi:10.1182/blood.2021014723 (Passet 2022); doi:10.1182/blood.2021011921 (Yasuda 2022); design 5.2\tpapers found; their titles name CDX2 deregulation, not PAN3. That the enhancer lies in PAN3 is from the design summary and my recall\tCDX2 and PAN3 have no row; CDX2, FLT3 and PAN3 share one panel interval\tDeletion that brings a PAN3 enhancer to CDX2. FLT3 lies between the two genes, so the CDX2-side breakend may carry the FLT3 label; partner_b is written CDX2/FLT3 for that reason (my reading, not checked in the full text). min_span_bp: the smallest distance between PAN3 and FLT3 in the T2T gene model is 37,970 bp and between PAN3 and CDX2 170,394 bp; 30000 is the value the other same-interval rows use and lies under both. 'defining' follows ICC 2022, where I recall the subtype as provisional.\t\n",
     "A13\tA new named pair, no route today\tadd row\tdictionary\tPAN3\tCDX2/FLT3\tdel(13)(q12.2q12.2)\tALL\tdefining\t30000\tB-ALL, CDX2/UBTF\tdoi:10.1182/blood.2022015444 (Kimura 2022); doi:10.1182/blood.2021014723 (Passet 2022); doi:10.1182/blood.2021011921 (Yasuda 2022); design 5.2\tpapers found; their titles name CDX2 deregulation, not PAN3. That the enhancer lies in PAN3 is from the design summary and my recall\tCDX2 and PAN3 have no row; CDX2, FLT3 and PAN3 share one panel interval\tDeletion that brings a PAN3 enhancer to CDX2. FLT3 lies between the two genes, so the CDX2-side breakend may carry the FLT3 label; partner_b is written CDX2/FLT3 for that reason (my reading, not checked in the full text). min_span_bp: the smallest distance between PAN3 and FLT3 in the T2T gene model is 37,970 bp and between PAN3 and CDX2 170,394 bp; 30000 is the value the other same-interval rows use and lies under both. 'defining' follows ICC 2022, where I recall the subtype as provisional. REPLAY PREVIEW: 46 insertions and deletions shorter than min_span_bp in this interval are marked below_span in 17 samples and stay unreported, as intended. No stored junction takes the name.\t\n"),
]

EDITS = {"docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": TABLE_EDITS}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "review_table_replay_preview_v1",
                          ".replaypreview.bak", EDITS))
