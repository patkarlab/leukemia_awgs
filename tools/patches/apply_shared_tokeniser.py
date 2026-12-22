#!/usr/bin/env python3
"""
apply_shared_tokeniser.py

Make every script that reads a panel label use bin/panel_labels.py.

Why
---
Five scripts tokenised the column-4 label of a panel BED, each with its own
copy of the code. bin/apply_comma_labels.py moved the fusion annotator to the
shared implementation. This patch moves the other four, so that the comma
aWGS_AL_v2 writes between the entries of a merged interval is read the same
way everywhere and cannot be fixed in one place and missed in another again.

Changes
-------
  bin/check_panel_consistency.py
      tokens() delegates to panel_labels.norm_tokens. Same result on every
      label without a comma.

  bin/call_intragenic_dup.py, bin/call_tandem_dup.py
      gene_region_from_bed() uses panel_labels.norm_tokens instead of its
      own split. Both already split on ',' (commit bb59933); this only
      removes the two private copies. call_intragenic_dup.py did not drop
      the suffix words LOCUS, CLUSTER, ENHANCER, REGION and INTERVAL, and
      now does; no focal duplication target is named by one of those words.

  bin/call_gene_cnv.py
      The exon track and the exon-support filter look exons up by gene
      token. For a comma-joined label the tokens now come from the shared
      tokeniser, and the genes inside it are added to the set of genes whose
      exons are loaded. On aWGS_AL_v2 this is what lets a segment inside
      'CBL,KMT2A,USP2,ARHGEF12' be checked against KMT2A's exons.

What is deliberately left alone
-------------------------------
call_gene_cnv.py loads exons for the set of whole region labels, not their
tokens. A legacy slash-joined label ('PAX5/ZCCHC7') is therefore never
matched to a gene in the GFF, and such a region has had no exon track and no
exon-support filter. Correcting that would change copy-number output on the
legacy panels, which cannot be regression-tested here because the legacy
BAMs are not on this machine. Labels without a comma keep exactly the code
path they had. The fault is recorded in the phase 1 handoff for phase 5,
where gene copy number is reworked.

Usage
-----
    python3 tools/patches/apply_shared_tokeniser.py --check
    python3 tools/patches/apply_shared_tokeniser.py
    python3 tools/patches/apply_shared_tokeniser.py --revert

Backups: <file>.sharedtok.bak
"""

import sys

import patchlib

SENTINEL = "shared_tokeniser_v1"
BACKUP_SUFFIX = ".sharedtok.bak"

EDITS = {
    "bin/check_panel_consistency.py": [
        ('''from pathlib import Path

# Label components that are not gene symbols. Compound labels arise where
# regions merged during panel construction ('TAL1/STIL'), so labels are
# tokenised rather than compared as strings.
SUFFIX = {"LOCUS", "CLUSTER", "ENHANCER", "REGION", "INTERVAL"}


def tokens(label: str) -> set:
    up = label.upper().replace("+", "/").replace("_", "/")
    return {t for t in up.split("/") if t and t not in SUFFIX}
''',
         '''from pathlib import Path

# Shared reading of panel labels; lives beside this script in bin/.
import panel_labels

# Label components that are not gene symbols. Compound labels arise where
# regions merged during panel construction ('TAL1/STIL' on the legacy
# panels, 'TAL1,STIL' on aWGS_AL_v2), so labels are tokenised rather than
# compared as strings.
SUFFIX = set(panel_labels.SUFFIX_TOKENS)


def tokens(label: str) -> set:
    return set(panel_labels.norm_tokens(label))
'''),
    ],
    "bin/call_intragenic_dup.py": [
        ('''from typing import Dict, List, Optional, Tuple
''',
         '''from typing import Dict, List, Optional, Tuple

# Shared reading of panel labels; lives beside this script in bin/.
import panel_labels
'''),
        ('''            genes = {
                t.strip().upper()
                for t in parts[3].replace("_", "/").replace(",", "/").split("/")
                if t.strip()
            }

            if gene.strip().upper() in genes:
''',
         '''            genes = panel_labels.norm_tokens(parts[3])

            if gene.strip().upper() in genes:
'''),
    ],
    "bin/call_tandem_dup.py": [
        ('''from typing import Dict, List, Optional, Tuple
''',
         '''from typing import Dict, List, Optional, Tuple

# Shared reading of panel labels; lives beside this script in bin/.
import panel_labels
'''),
        ('''        label = (f[3].upper()
                 .replace("+", "/")
                 .replace("_", "/")
                 .replace(",", "/"))

        toks = {
            x.strip() for x in label.split("/")
            if x.strip() and x.strip() not in _SUFFIX
        }

        if want in toks:
''',
         '''        toks = panel_labels.norm_tokens(f[3])

        if want in toks:
'''),
    ],
    "bin/call_gene_cnv.py": [
        ('''import numpy as np
''',
         '''import numpy as np

# Shared reading of panel labels; lives beside this script in bin/.
import panel_labels


def exon_tokens(name: str) -> List[str]:
    """Gene tokens under which a region's exons are looked up.

    A comma-joined label is a merged aWGS_AL_v2 interval and is read with
    the shared tokeniser. Any other label keeps the split it has always
    had, so output on the legacy panels does not move."""
    if panel_labels.is_compound(name):
        return sorted(panel_labels.norm_tokens(name))
    return name.upper().replace("_", "/").split("/")
'''),
        ('''    plot_exons = load_exons(args.gff, {n.upper() for n in by_region})
''',
         '''    # Whole labels, as before, plus the genes inside each comma-joined
    # label. A legacy slash-joined label is still looked up whole and so
    # still finds no exons; see bin/apply_shared_tokeniser.py.
    exon_genes = {n.upper() for n in by_region}
    for n in by_region:
        if panel_labels.is_compound(n):
            exon_genes.update(panel_labels.norm_tokens(n))
    plot_exons = load_exons(args.gff, exon_genes)
'''),
        ('''        seg_exons = []
        for tok in name.upper().replace("_", "/").split("/"):
            seg_exons.extend(plot_exons.get(tok, []))
''',
         '''        seg_exons = []
        for tok in exon_tokens(name):
            seg_exons.extend(plot_exons.get(tok, []))
'''),
        ('''            ex = []
            for tok in name.upper().replace("_", "/").split("/"):
                ex.extend(exons.get(tok, []))
''',
         '''            ex = []
            for tok in exon_tokens(name):
                ex.extend(exons.get(tok, []))
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, SENTINEL, BACKUP_SUFFIX, EDITS))
