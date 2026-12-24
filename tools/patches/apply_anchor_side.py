#!/usr/bin/env python3
"""
The annotator says which end of a junction fired each of its anchors.

A table that shows a junction with its anchor first has to know at which end
the anchor is. The annotator knows it when it fires the anchor: by the label
of an end (the gene-body rule) or by the window an end lies in. Until now it
did not write it, and a reader of the table could only guess from the labels,
which fails where the breakend lies in the window of an anchor and inside
another gene.

bin/annotate_al_fusions.py: anchor_hits() and window_anchor_hits() take an
optional list and record the end (a or b) of each anchor in it, aligned with
the anchors they return; without the list both answer as before. For a panel
with evidence rules the row gains the column anchor_side after
named_near_gene and named_near_basis: one end per anchor, in the order of the
column anchor, or "not applicable" on a row without an anchor. A panel
without evidence rules gets the table it always got.

bin/merge_translocations.py does not carry the column into the merged
translocation table: the row of a cluster has a first end of its own. The
merged table of a table with the column is, byte for byte, the merged table
of the same table without it.

tests/test_named_near_gene.py: the header of the annotator with evidence
rules has the new column after the two it had.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/annotate_al_fusions.py': [('def anchor_hits(anchors: Dict[str, dict], label_a: str, label_b: str) -> List[dict]:\n', 'def anchor_hits(anchors: Dict[str, dict], label_a: str, label_b: str,\n                sides: Optional[list] = None) -> List[dict]:\n'), ('    """Anchor rows triggered by either side of a junction.\n\n', '    """Anchor rows triggered by either side of a junction.\n\n    With `sides` (a list), the end whose label fired each row is appended to\n    it, "a" or "b", in the order of the rows returned: an anchor that both\n    labels carry is fired by end a, the first one read.\n\n'), ('    for label in (label_a, label_b):\n', '    for end, label in zip("ab", (label_a, label_b)):\n'), ('                hits.append(row)\n    return hits\n', '                hits.append(row)\n                if sides is not None:\n                    sides.append(end)\n    return hits\n'), ('def window_anchor_hits(anchors, windows, hits, ends):\n', 'def window_anchor_hits(anchors, windows, hits, ends, sides=None):\n'), ('    window and outside the gene body adds the anchor."""\n', '    window and outside the gene body adds the anchor.\n\n    `sides`, where given, is the list anchor_hits() filled for `hits`; it\n    is changed in place to stay aligned with the hits returned: the end of\n    a dropped anchor leaves it, and the end whose breakend lies in the\n    window is added for an anchor the window adds."""\n'), ('    kept = [h for h in hits if not (norm_tokens(h["anchor"]) & both_tok)]\n', '    stays = [not (norm_tokens(h["anchor"]) & both_tok) for h in hits]\n    kept = [h for h, stay in zip(hits, stays) if stay]\n    if sides is not None:\n        sides[:] = [s for s, stay in zip(sides, stays) if stay]\n'), ('    for (chrom, pos), side in zip(ends, at):\n', '    for end, ((chrom, pos), side) in zip("ab", zip(ends, at)):\n'), ('            dists.append(str(dist))\n    return kept, rules, dists\n', '            dists.append(str(dist))\n            if sides is not None:\n                sides.append(end)\n    return kept, rules, dists\n'), ('NEAR_COLUMNS = ["named_near_gene", "named_near_basis"]\nNOT_APPLICABLE = "not applicable"\n', 'NEAR_COLUMNS = ["named_near_gene", "named_near_basis"]\n# anchor_side_v1. Which end of the row fired each of its anchors: a or b,\n# one per anchor, in the order of the column anchor and joined the same\n# way; "not applicable" on a row without an anchor. End a is the end of\n# chrom_a and pos_a. Written for a panel with evidence rules only, after\n# the two columns above. A table that shows a junction with its anchor\n# first reads the end here: it is the end the anchor table and the anchor\n# windows fired on, and no reader has to work it out again from labels.\nANCHOR_SIDE_COLUMN = "anchor_side"\nNOT_APPLICABLE = "not applicable"\n'), ('        hits = anchor_hits(anchors, anchor_a, anchor_b)\n', '        sides = []\n        hits = anchor_hits(anchors, anchor_a, anchor_b, sides)\n'), ('                ((r.chrom, r.pos), (r.mate_chrom, r.mate_pos)))\n', '                ((r.chrom, r.pos), (r.mate_chrom, r.mate_pos)), sides)\n'), ('                gene_model, windows, named_fallback_bp, band_a, band_b)))\n    return apply_with_rows(out, dictionary)\n', '                gene_model, windows, named_fallback_bp, band_a, band_b)))\n            # anchor_side_v1: the end that fired each anchor of the row.\n            out[-1][ANCHOR_SIDE_COLUMN] = ",".join(sides) or NOT_APPLICABLE\n    return apply_with_rows(out, dictionary)\n'), ('        columns += NEAR_COLUMNS\n', '        columns += NEAR_COLUMNS + [ANCHOR_SIDE_COLUMN]\n')], 'bin/merge_translocations.py': [('_SIDE = re.compile(r"_a(?=_|$)")\n\n', '_SIDE = re.compile(r"_a(?=_|$)")\n\n\n# A column that names an end of its own record by the letter a or b\n# (anchor_side of the annotator) is not carried into this table. The row of\n# a cluster has its own first end, which need not be end a of any one\n# record, and each anchor it names stands beside the gene of its end. The\n# table of the records keeps the column.\nNOT_CARRIED = ("anchor_side",)\n\n'), ('        in_cols = list(reader.fieldnames or [])\n        rows = [dict(r) for r in reader]\n', '        in_cols = [c for c in (reader.fieldnames or []) if c not in NOT_CARRIED]\n        rows = [{c: v for c, v in r.items() if c not in NOT_CARRIED}\n                for r in reader]\n')], 'tests/test_named_near_gene.py': [('                                                        the others; without\n                                                        it the header is the\n                                                        one it always wrote\n', "                                                        the others, then the\n                                                        column of the anchor's\n                                                        end (tests/\n                                                        test_anchor_side.py);\n                                                        without it the header\n                                                        is the one it always\n                                                        wrote\n"), ('              "others", with_rules == ann.COLUMNS + ann.NEAR_COLUMNS\n', '              "others, and the column of the anchor\'s end follows them",\n              with_rules == ann.COLUMNS + ann.NEAR_COLUMNS\n              + [ann.ANCHOR_SIDE_COLUMN]\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "anchor_side_v1", ".anchorside.bak", EDITS))
