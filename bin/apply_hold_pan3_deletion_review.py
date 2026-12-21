#!/usr/bin/env python3
"""
apply_hold_pan3_deletion_review.py

Hold the dictionary row PAN3, CDX2/FLT3, del(13)(q12.2q12.2) (review table
A13) at tier 'review'.

Why
---
The row was accepted at tier defining with the entity "B-ALL, CDX2/UBTF".
The only junction it has named so far is a 144 kb deletion in one December
validation case, the B-lymphoblastic sample with the IKZF1 deletion. The
laboratory's known results for that sample do not make it a CDX2/UBTF
case, and no UBTF::ATXN7L3 deletion is called or visible in its
alignments. The deletion starts 1.2 kb beyond the FLT3 gene and ends
inside PAN3; CDX2 lies a further 134 kb away and is not reached. The
name's entity is therefore suspect. The laboratory (21 Dec 2026) holds the
row at 'review' until it decides.

The row still names the junction and the junction stays reportable: the
reader sees it, with a tier that says the name is not settled.

Change
------
  assets/al_fusion_dictionary.tsv       tier review, and the reason in notes
  assets/al_fusion_dictionary.README    'review' in the list of tiers
  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv  A13: tier and decision
  tests/test_fusion_labels.py           the constructed deletion expects review

Usage
-----
    python3 bin/apply_hold_pan3_deletion_review.py --check
    python3 bin/apply_hold_pan3_deletion_review.py
    python3 bin/apply_hold_pan3_deletion_review.py --revert

Backup: <file>.holda13.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

HELD = ("HELD AT TIER REVIEW (laboratory, 21 Dec 2026): the one junction "
        "named so far is in a sample that is not a CDX2/UBTF case by its "
        "known results and has no UBTF::ATXN7L3 deletion; it starts 1.2 kb "
        "beyond FLT3, ends inside PAN3 and does not reach CDX2. Entity and "
        "name stand until the laboratory decides. As accepted before: ")

EDITS = {
    "assets/al_fusion_dictionary.tsv": [
        ("PAN3\tCDX2/FLT3\tdel(13)(q12.2q12.2)\tALL\tdefining\t",
         "PAN3\tCDX2/FLT3\tdel(13)(q12.2q12.2)\tALL\treview\t"),
        ("\tfocal deletion downstream of PAN3 that brings the PAN3 enhancer to CDX2 (abstracts",
         "\t" + HELD + "focal deletion downstream of PAN3 that brings the PAN3 enhancer to CDX2 (abstracts"),
    ],
    "assets/al_fusion_dictionary.README": [
        ("                         emerging   described but not classification-defining\n",
         "                         emerging   described but not classification-defining\n"
         "                         review     name not settled: a row the laboratory\n"
         "                                    holds, or a call whose type contradicts\n"
         "                                    the name (set by the annotator)\n"),
    ],
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": [
        ("\tPAN3\tCDX2/FLT3\tdel(13)(q12.2q12.2)\tALL\tdefining\t30000\t",
         "\tPAN3\tCDX2/FLT3\tdel(13)(q12.2q12.2)\tALL\treview\t30000\t"),
        ("\taccept (laboratory, 21 Dec 2026). APPLIED: PAN3, CDX2/FLT3, del(13)(q12.2q12.2), tier defining; name published.",
         "\tHELD AT TIER REVIEW (laboratory, 21 Dec 2026, after seeing which sample "
         "carries the junction: not a CDX2/UBTF case, no UBTF::ATXN7L3 deletion). "
         "Earlier the same day: accept. APPLIED then: PAN3, CDX2/FLT3, "
         "del(13)(q12.2q12.2), tier defining; name published."),
    ],
    "tests/test_fusion_labels.py": [
        ('    check("a deletion from PAN3 to the PAN3 side of FLT3 is named, defining",\n'
         '          row["known_pair"] == "del(13)(q12.2q12.2)" and row["tier"] == "defining"\n',
         '    check("a deletion from PAN3 to the PAN3 side of FLT3 is named, held at review",\n'
         '          row["known_pair"] == "del(13)(q12.2q12.2)" and row["tier"] == "review"\n'),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "hold_pan3_deletion_review_v1", ".holda13.bak", EDITS))
