#!/usr/bin/env python3
"""
apply_enrichment_thresholds_confirmed.py

The two thresholds of the enrichment depth check are no longer a proposal.

Why
---
The values 0.5 and 0.25 were entered as proposed values, from the three
samples of one rev 5.2 run, to be confirmed by the laboratory once both ends
had been reported. The laboratory confirmed them on 21 Dec 2026. The
configuration and the two documents still called them proposed.

Change
------
  nextflow.config          the comment above the two parameters
  assets/PANEL_README.md   one sentence in "The enrichment BED of a sample"
  README.md                limitation 2

The values do not change, so no result changes. What stays true and stays
written: no sample enriched with the rev 5.1 file has been measured, so the
lower threshold rests on the off-panel figure alone.

Usage
-----
    python3 tools/patches/apply_enrichment_thresholds_confirmed.py --check
    python3 tools/patches/apply_enrichment_thresholds_confirmed.py
    python3 tools/patches/apply_enrichment_thresholds_confirmed.py --revert

Backup: <file>.thrconfirmed.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "nextflow.config": [
        ("""    // PROPOSED VALUES, from the three samples of one rev 5.2 run: the
    // enriched end measured 0.98 to 1.02 and the off-panel background, which
    // is where an interval that was not enriched would sit, 0.10 to 0.11.
    // No sample enriched with the rev 5.1 file has been measured.
""",
         """    // Confirmed by the laboratory on 21 Dec 2026. Derived from the three
    // samples of one rev 5.2 run: the enriched end measured 0.98 to 1.02
    // and the off-panel background, which is where an interval that was not
    // enriched would sit, 0.10 to 0.11. No sample enriched with the rev 5.1
    // file has been measured.
"""),
    ],
    "assets/PANEL_README.md": [
        ("""`enrichment_ratio_not_enriched_max` (0.25) in `nextflow.config`. They were
proposed from three rev 5.2 samples, in which the ratio of the added
intervals""",
         """`enrichment_ratio_not_enriched_max` (0.25) in `nextflow.config`. They were
derived from three rev 5.2 samples and confirmed by the laboratory on 21 Dec
2026. In those samples the ratio of the added
intervals"""),
    ],
    "README.md": [
        ("""`nextflow.config`). They were set
   from three rev 5.2 samples. No sample""",
         """`nextflow.config`). They were set
   from three rev 5.2 samples and confirmed by the laboratory. No sample"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "enrichment_thresholds_confirmed_v1",
                          ".thrconfirmed.bak", EDITS))
