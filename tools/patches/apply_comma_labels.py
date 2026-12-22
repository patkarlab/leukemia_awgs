#!/usr/bin/env python3
"""
apply_comma_labels.py

Make the fusion annotator read comma-joined panel labels.

The fault
---------
A breakend that falls in no gene body takes the label of the panel interval
it is in. Where the panel build merged neighbouring targets, that label is a
compound. The legacy AML and ALL panels join the names with '/' or '_'
(TLX3/NPM1, PAR1_CRLF2_P2RY8); aWGS_AL_v2 joins them with ','
(TLX3,NPM1; CRLF2,P2RY8,CSF2RA). norm_tokens split on '/', '_' and '+' only,
so on aWGS_AL_v2 a compound label was one unknown token: it matched no
dictionary row and no anchor.

47 of the 472 aWGS_AL_v2 intervals carry such a label; 19 of them contain an
anchor gene and 25 a gene named in the dictionary. The consequence seen on
real data: replayed under the aWGS_AL_v2 BEDs, the P2RY8::CRLF2 deletion of
the validation set, whose CRLF2-side breakend lies 3.5 kb outside the gene,
is labelled 'CRLF2,P2RY8,CSF2RA x P2RY8', gets no name and no anchor, and is
written as reportable=no.

Change
------
  bin/annotate_al_fusions.py

  1. norm_tokens delegates to bin/panel_labels.py, which also splits on ','.
     Dictionary matching therefore sees 'CRLF2,P2RY8,CSF2RA' as three genes,
     exactly as it has always seen 'PAR1_CRLF2_P2RY8' on the legacy panel.

  2. The anchor rule resolves a comma-joined label to its constituents and
     measures the distance from the breakend to each. An anchor still fires
     only when the breakend is inside the body of the gene it names.

     This second edit is what keeps the first one safe. The gene-body rule
     exempts a label that is not a gene in the gene model (dist is None),
     which was meant for named loci such as IGH_locus. A compound label is
     also not a gene-model name, so with the tokeniser fixed and nothing
     else, every anchor gene in a merged aWGS_AL_v2 interval would fire
     anywhere in that interval, flank included. That is the ART1 false
     positive the gene-body rule was written to remove, on 47 intervals.

  3. gene_a_dist / gene_b_dist for a comma-joined label report the distance
     to the nearest constituent gene instead of an empty field.

  4. __version__ 0.1.0 -> 0.2.0.

What does not change
--------------------
Labels without a comma take the path they took before, byte for byte. The
legacy panels contain no comma in any label, gene-model name, dictionary
partner or anchor name (checked), so their output is unchanged. In
particular the legacy slash-joined labels keep their exemption from the
gene-body rule; that is removed in phase 3, in the same change that gives
each anchor its own allowed window.

An enhancer rearrangement on aWGS_AL_v2 whose partner the dictionary does
not name is still not reported after this patch, because its breakend is
outside the anchor's gene body. That is the per-anchor window of phase 3.

Usage
-----
    python3 tools/patches/apply_comma_labels.py --check
    python3 tools/patches/apply_comma_labels.py
    python3 tools/patches/apply_comma_labels.py --revert

Backup: bin/annotate_al_fusions.py.commalabels.bak
"""

import sys

import patchlib

SENTINEL = "comma_labels_v1"
BACKUP_SUFFIX = ".commalabels.bak"

EDITS = {
    "bin/annotate_al_fusions.py": [
        # 1a. import the shared tokeniser
        ('''from typing import Dict, List, Optional, Tuple

__version__ = "0.1.0"
''',
         '''from typing import Dict, List, Optional, Tuple

# Shared reading of panel labels. Lives beside this script in bin/, which is
# on sys.path whenever the script is run.
import panel_labels

__version__ = "0.2.0"
'''),
        # 1b. norm_tokens delegates
        ('''_SUFFIX_TOKENS = {"LOCUS", "CLUSTER", "ENHANCER", "REGION", "INTERVAL"}


def norm_tokens(name: str) -> frozenset:
    """Reduce a partner or region label to a set of gene tokens.

    Splits on '/', '_' and '+', uppercases, and drops region-suffix words.
    'IGH_locus'      -> {IGH}
    'TAL1/STIL'      -> {TAL1, STIL}
    'PAR1_CRLF2_P2RY8' -> {PAR1, CRLF2, P2RY8}
    Two labels refer to the same locus when their token sets intersect.

    NKX2-1 and NKX2-5 keep their hyphen deliberately: splitting on '-' would
    collapse both to {NKX2, 1} / {NKX2, 5} and make them cross-match.
    """
    raw = str(name).strip().upper().replace("+", "/").replace("_", "/")
    return frozenset(t for t in raw.split("/") if t and t not in _SUFFIX_TOKENS)
''',
         '''_SUFFIX_TOKENS = panel_labels.SUFFIX_TOKENS


def norm_tokens(name: str) -> frozenset:
    """Reduce a partner or region label to a set of gene tokens.

    Splits on '/', '_', '+' and ',', uppercases, and drops region-suffix
    words.
    'IGH_locus'      -> {IGH}
    'TAL1/STIL'      -> {TAL1, STIL}
    'PAR1_CRLF2_P2RY8' -> {PAR1, CRLF2, P2RY8}
    'CRLF2,P2RY8,CSF2RA' -> {CRLF2, P2RY8, CSF2RA}
    Two labels refer to the same locus when their token sets intersect.

    The implementation is bin/panel_labels.py, shared with every other
    script that reads a panel label, so that the comma the aWGS_AL_v2 build
    writes between merged entries is read the same way everywhere.
    """
    return panel_labels.norm_tokens(name)
'''),
        # 2a. per-constituent distance and anchor label
        ('''def load_lesion_targets(path, panel_name):
''',
         '''def anchor_side(chrom, pos, label, model):
    """Return (dist, anchor_label) for one breakpoint side.

    dist is what goes in the gene_*_dist column; anchor_label is what the
    anchor table is allowed to see for this side, or None.

    A plain label follows the gene-body rule as it stood: the anchor may
    fire when the breakend is inside the gene (dist 0) or when the label is
    not a gene in the model (dist None: a named locus, or no model at all).

    A comma-joined label is a merged aWGS_AL_v2 interval, and each of its
    constituents is the name of one gene-model feature. The rule is applied
    to each constituent on its own, and only those that pass are handed to
    the anchor table. Without this, a compound label is "not a gene in the
    model", the whole label is exempt, and every anchor gene inside a
    merged interval fires anywhere in that interval - flank included.

    The reported distance for a compound label is to its nearest
    constituent."""
    parts = panel_labels.split_compound(label)
    if len(parts) <= 1:
        dist = dist_to_gene(chrom, pos, label, model)
        return dist, (label if dist in (0, None) else None)
    dists = [(dist_to_gene(chrom, pos, p, model), p) for p in parts]
    keep = [p for d, p in dists if d in (0, None)]
    known = [d for d, _ in dists if d is not None]
    return ((min(known) if known else None),
            (panel_labels.COMPOUND_SEPARATOR.join(keep) if keep else None))


def load_lesion_targets(path, panel_name):
'''),
        # 2b. use it for the distance columns
        ('''        dist_a = dist_to_gene(r.chrom, r.pos, gene_a, gene_model)
        dist_b = dist_to_gene(r.mate_chrom, r.mate_pos, gene_b, gene_model)
''',
         '''        dist_a, anchor_a = anchor_side(r.chrom, r.pos, gene_a, gene_model)
        dist_b, anchor_b = anchor_side(r.mate_chrom, r.mate_pos, gene_b,
                                       gene_model)
'''),
        # 2c. and for the anchor decision
        ('''        # able to fire an anchor for IGH::CRLF2.
        anchor_a = gene_a if dist_a in (0, None) else None
        anchor_b = gene_b if dist_b in (0, None) else None
        hits = anchor_hits(anchors, anchor_a, anchor_b)
''',
         '''        # able to fire an anchor for IGH::CRLF2.
        #
        # A comma-joined label (a merged aWGS_AL_v2 interval) is not exempt:
        # anchor_side has already applied this rule to each of its
        # constituent genes.
        hits = anchor_hits(anchors, anchor_a, anchor_b)
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, SENTINEL, BACKUP_SUFFIX, EDITS))
