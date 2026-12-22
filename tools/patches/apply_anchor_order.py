#!/usr/bin/env python3
"""
apply_anchor_order.py

Make the order of anchors on a row deterministic.

The fault
---------
anchor_hits() walks the gene tokens of each side's label and collects the
anchors they name. The tokens are a frozenset of strings, and Python salts
string hashing per process, so the walk order of a two-token label changes
from one run to the next. For a label naming two anchors the 'anchor' and
'anchor_class' columns therefore came out in either order: on the legacy
ALL panel a breakend labelled 'PDGFRB/CSF1R' was written as 'PDGFRB,CSF1R'
by one run and 'CSF1R,PDGFRB' by the next, same code, same input.

Found by the regression replay: two replays of the unchanged annotator over
the same 13,847 junctions differed on 6 rows, all of this kind.

Nothing about which anchors fire is affected, only their order. But the rule
for this overhaul is that a component not meant to change gives identical
output before and after, and that cannot be checked on a column whose order
is random.

Change
------
  bin/annotate_al_fusions.py   anchor_hits() walks the tokens in sorted
                               order. Side a is still walked before side b.

Usage
-----
    python3 tools/patches/apply_anchor_order.py --check
    python3 tools/patches/apply_anchor_order.py
    python3 tools/patches/apply_anchor_order.py --revert

Backup: bin/annotate_al_fusions.py.anchororder.bak
"""

import sys

import patchlib

SENTINEL = "anchor_order_v1"
BACKUP_SUFFIX = ".anchororder.bak"

EDITS = {
    "bin/annotate_al_fusions.py": [
        ('''    for label in (label_a, label_b):
        for tok in norm_tokens(label):
            row = anchors.get(tok)
''',
         '''    for label in (label_a, label_b):
        # Sorted, because the tokens are a set of strings and Python salts
        # string hashing per process: unsorted, two anchors on one row came
        # out in a different order from one run to the next.
        for tok in sorted(norm_tokens(label)):
            row = anchors.get(tok)
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, SENTINEL, BACKUP_SUFFIX, EDITS))
