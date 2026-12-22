#!/usr/bin/env python3
"""
apply_docs_anchor_window_floor.py

Documentation of the anchor window, the derived exclusion list and the
support floor on aWGS_AL_v2. No code and no table changes.

Why
---
assets/PANEL_README.md still said the annotator does not use the design
flanks and that a negative result at TLX3, LMO2, TLX1, MYC or MEF2C is
not reliable. The window rule, the exclusion list and the floor are in;
the README now says what they do, where their values live, and what a
negative result means. assets/al_fusion_dictionary.README gains a short
section on how a name relates to the floor and on the tier 'review'.

Usage
-----
    python3 tools/patches/apply_docs_anchor_window_floor.py --check
    python3 tools/patches/apply_docs_anchor_window_floor.py
    python3 tools/patches/apply_docs_anchor_window_floor.py --revert

Backup: <file>.docswin.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

OLD_PANEL = """The annotator does not use these flanks yet. An anchor fires only for a
breakend inside the gene body, whatever the entry's flank. **So on
aWGS_AL_v2 an enhancer rearrangement whose partner the dictionary does not
name is not reported, and a negative result at TLX3, LMO2, TLX1, MYC or
MEF2C is not yet reliable.** A pair the dictionary names is matched on the
interval label and is reported wherever in the interval the breakend lies.
The per-anchor window, taken from each entry's own flank, is the next piece
of work on the annotator.
"""

NEW_PANEL = """### How the annotator uses the flanks (aWGS_AL_v2 only)

Three files of the `AL_v2` block work together. A legacy panel has none of
the three keys and keeps the older behaviour: an anchor fires only inside
the gene body, and nothing is filtered on support.

| Key of the block | File | What it does |
|---|---|---|
| `anchor_windows` | `aWGS_AL_v2_anchor_windows.tsv` | For each anchor of class `enhancer_target` or `enhancer_hijack`, and for MECOM, the design flank of its entry. A breakend inside the window and outside the gene fires the anchor, unless the other breakend lies in the same window. Written by `bin/derive_anchor_windows.py` from the bundle and checked by the panel gate against the released BED. |
| `excluded_junctions_derived` | `excluded_junctions.derived.tsv` | Junctions whose two breakends agree within 200 bp in two or more unrelated patients: artefacts of mapping, not somatic events. Written by `bin/derive_excluded_junctions.py`. A junction the dictionary names is listed but not excluded unless the laboratory marks it in `excluded_junctions.marks.tsv`. |
| `evidence_rules` | `al_evidence_rules.tsv` | The support floor: 3 distinct molecules and 2 callers, counted from the alignments by `bin/count_junction_molecules.py`. |

The floor applies to a junction that is reported only through an anchor
(gene body or window), to a name given through the band of an off-panel
partner, and to a named junction with a breakend further than 100 kb from
the gene it is named for. It does not apply to a named junction with both
breakends in or within 100 kb of the named genes, nor to a lesion-table
deletion. A window fires an anchor; it exempts nothing. A junction below
the floor stays in the table with `reportable` no and its figures in the
column `evidence`.

Columns to read: `anchor_rule` (gene body or window) and `anchor_dist`;
`floor` and `floor_basis`; `support_molecules`, `junction_callers` and
`evidence`; `match_flag` for a name given by band.

**What a negative result means.** An enhancer rearrangement at TLX3, TAL1,
TLX1, LMO2, MEF2C, MYC, BCL11B, MECOM, NKX2-1, NKX2-5 or an IG or TCR
locus is reported when a breakend falls in the window and the junction has
3 molecules from 2 callers. A rearrangement with fewer molecules is listed
and not reported. The window rule is validated on one FISH-confirmed MECOM
rearrangement; for TLX1, TLX3, LMO2, MEF2C and MYC it is tested on
constructed junctions only, because no positive patient sample was
available. The exclusion list rests on nine patients, and for the regions
only this panel covers on three: a true recurrent breakpoint that repeats
to the base (RAG-mediated ones do) is protected only when the dictionary
or the lesion table names it.
"""

OLD_DICT = "EDITING\n-------\n"
NEW_DICT = """NAMES AND THE SUPPORT FLOOR (aWGS_AL_v2)
---------------------------------------
A name does not by itself make a junction reportable on a panel that has a
support floor (assets/al_evidence_rules.tsv; see assets/PANEL_README.md).
  - Both breakends in the named genes, or within 100 kb of them: exempt.
  - A breakend further away, also inside an anchor window: the floor
    applies and the column floor_basis gives the distance.
  - A partner matched by band (partner_b_band, flagged in match_flag): the
    floor applies.
The tier 'review' is printed in two cases: the laboratory holds a row, or
the orientation of the call contradicts the type the name states (a
deletion-type junction between two genes whose row is an inversion). The
name is kept so that the reader sees which pair the junction joins.
A row with with_row, tier_with and entity_with changes its tier and entity
when the other row is called in the same sample; see the columns above.

EDITING
-------
"""

EDITS = {
    "assets/PANEL_README.md": [(OLD_PANEL, NEW_PANEL)],
    "assets/al_fusion_dictionary.README": [(OLD_DICT, NEW_DICT)],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "docs_anchor_window_floor_v1", ".docswin.bak", EDITS))
