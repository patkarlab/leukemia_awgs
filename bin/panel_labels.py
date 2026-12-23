#!/usr/bin/env python3
"""
panel_labels.py

One reading of panel BED labels for every script that needs one.

Why this exists
---------------
A panel BED names each interval in column 4. Where the build merged
neighbouring targets, the name is a compound of the genes inside:

    legacy AML / ALL panels     TLX3/NPM1        PAR1_CRLF2_P2RY8
    aWGS_AL_v2                  TLX3,NPM1        CRLF2,P2RY8,CSF2RA

The annotator, the consistency check, the gene copy-number caller and the two
focal duplication callers each carried their own copy of the tokeniser. All
split on '/', '_' and '+'. None split on ',', which is the separator the
aWGS_AL_v2 build uses, so on that panel a compound label was read as one
unknown gene. The consequence was concrete: the P2RY8::CRLF2 deletion of the
validation set, whose CRLF2-side breakend lies 3.5 kb outside the gene and so
takes the interval label, matched no dictionary row and no anchor.

What it provides
----------------
norm_tokens(label)      the set of gene tokens in a label, for matching
split_compound(label)   the constituent entries of a comma-joined label

The two differ on purpose. norm_tokens also splits on '_' and drops words
such as LOCUS, so that IGH_locus matches IGH. split_compound splits on ','
only and returns the names untouched, because each constituent of an
aWGS_AL_v2 label is, by construction of the panel build, the exact name of
one feature in the per-gene BED (TRB_LOCUS, HOXA_CLUSTER), and callers need
that exact name to look the feature up.

Nothing biological lives here: no gene, coordinate or threshold.
"""

from __future__ import annotations

from typing import List

# Words that appear in region or partner labels but are not gene symbols.
# Dropped so that IGH_locus matches IGH, and HOXA_cluster matches HOXA.
SUFFIX_TOKENS = frozenset({"LOCUS", "CLUSTER", "ENHANCER", "REGION", "INTERVAL"})

# Separator written by the aWGS_AL_v2 panel build between the entries of a
# merged interval. The legacy panels never use it in a label.
COMPOUND_SEPARATOR = ","


def norm_tokens(name) -> frozenset:
    """Reduce a partner or region label to a set of gene tokens.

    Splits on '/', '_', '+' and ',', uppercases, and drops region-suffix
    words.
        'IGH_locus'            -> {IGH}
        'TAL1/STIL'            -> {TAL1, STIL}
        'PAR1_CRLF2_P2RY8'     -> {PAR1, CRLF2, P2RY8}
        'CRLF2,P2RY8,CSF2RA'   -> {CRLF2, P2RY8, CSF2RA}
    Two labels refer to the same locus when their token sets intersect.

    NKX2-1 and NKX2-5 keep their hyphen deliberately: splitting on '-' would
    collapse both to {NKX2, 1} / {NKX2, 5} and make them cross-match.
    """
    raw = (str(name).strip().upper()
           .replace("+", "/").replace("_", "/").replace(COMPOUND_SEPARATOR, "/"))
    return frozenset(t.strip() for t in raw.split("/")
                     if t.strip() and t.strip() not in SUFFIX_TOKENS)


def token_list(name) -> List[str]:
    """The tokens of norm_tokens, in the order the label gives them."""
    raw = (str(name).strip().upper()
           .replace("+", "/").replace("_", "/").replace(COMPOUND_SEPARATOR, "/"))
    out: List[str] = []
    for t in raw.split("/"):
        t = t.strip()
        if t and t not in SUFFIX_TOKENS and t not in out:
            out.append(t)
    return out


def components(label) -> List[str]:
    """The entries a label joins, upper-cased, each left whole.

    A label joins entries with ',', '/' or '+'. Unlike norm_tokens, an
    entry is not split at '_' and keeps its suffix, so it is the name a
    table or an annotation would use for that entry.

        'GENEA,GENEB'      -> ['GENEA', 'GENEB']
        'GENEA/GENEB'      -> ['GENEA', 'GENEB']
        'GENEA+GENEB'      -> ['GENEA', 'GENEB']
        'GENEA_LOCUS'      -> ['GENEA_LOCUS']
    """
    if label is None:
        return []
    raw = str(label).upper().replace("+", "/").replace(COMPOUND_SEPARATOR, "/")
    return [p.strip() for p in raw.split("/") if p.strip()]


def flat_label(label) -> str:
    """A label as one word for a table cell or a file name: the joiners
    '/' and '+' become '_'. A comma-joined label keeps its commas."""
    return str(label).strip().replace("/", "_").replace("+", "_")


def split_compound(label) -> List[str]:
    """Constituent entries of a comma-joined interval label, names untouched.

        'CRLF2,P2RY8,CSF2RA'   -> ['CRLF2', 'P2RY8', 'CSF2RA']
        'TRB_LOCUS,PRSS1'      -> ['TRB_LOCUS', 'PRSS1']
        'TLX3/NPM1'            -> ['TLX3/NPM1']      (not comma-joined)
        'MYC'                  -> ['MYC']
    """
    if label is None:
        return []
    return [p.strip() for p in str(label).split(COMPOUND_SEPARATOR) if p.strip()]


def is_compound(label) -> bool:
    """True for a comma-joined label, i.e. more than one constituent."""
    return len(split_compound(label)) > 1
