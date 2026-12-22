#!/usr/bin/env python3
"""
apply_lesion_label_fraction.py

The lesion column says what its percentage is.

Why
---
A lesion-table deletion was labelled, for example, "IKZF1-del (50% of
gene)". Beside a FISH result given in percent of cells the bare percentage
reads as a clone size. It is the fraction of the gene's span that the
deletion removes. The label now reads
"IKZF1-del (fraction of gene deleted 50%)". (Laboratory, 21 Dec 2026.)

Nothing reads the text of this column back: the support floor and the
exclusion list test only whether it is empty.

Change
------
  bin/annotate_al_fusions.py       the label; 0.9.2
  tests/test_junction_evidence.py  the lesion-table case also checks the
                                   wording

Usage
-----
    python3 tools/patches/apply_lesion_label_fraction.py --check
    python3 tools/patches/apply_lesion_label_fraction.py
    python3 tools/patches/apply_lesion_label_fraction.py --revert

Backup: <file>.lesionlabel.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/annotate_al_fusions.py": [
        ('__version__ = "0.9.1"', '__version__ = "0.9.2"'),
        ("""            "lesion":          (f"{les['label']} ({les_frac:.0%} of gene)"\n""",
         """            "lesion":          (f"{les['label']} (fraction of gene deleted "\n"""
         """                                f"{les_frac:.0%})"\n"""),
    ],
    "tests/test_junction_evidence.py": [
        ("""    check("a lesion-table deletion: exempt",\n"""
         """          r["lesion"] != "" and r["floor"] == "exempt"\n""",
         """    check("a lesion-table deletion: the label says 'fraction of gene "\n"""
         """          "deleted', not a bare percentage",\n"""
         """          "(fraction of gene deleted " in r["lesion"]\n"""
         """          and "of gene)" not in r["lesion"], r["lesion"])\n"""
         """    check("a lesion-table deletion: exempt",\n"""
         """          r["lesion"] != "" and r["floor"] == "exempt"\n"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "lesion_label_fraction_v1", ".lesionlabel.bak", EDITS))
