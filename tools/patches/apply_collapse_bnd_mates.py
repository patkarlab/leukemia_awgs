#!/usr/bin/env python3
"""
apply_collapse_bnd_mates.py

Collapse breakend mates before the SURVIVOR merge, on panels that ask for
it (aWGS_AL_v2).

Why
---
Sniffles and cuteSV write one record per junction; Severus writes both
mates. Each mate enters SURVIVOR as its own call, the two can land in
different clusters, and the annotated table then shows one junction on
two rows with the callers split between them. bin/collapse_bnd_mates.py
(ported unchanged from mm-awgs-nextflow) keeps one record per junction,
the mate that sorts first, before the merge. The published caller VCFs
are not changed.

Gated by the panel block: a block with `collapse_bnd_mates = true` gets
the step, any other block keeps the merge exactly as it was (laboratory,
21 Dec 2026: legacy panels keep the merge as it is).

Measured on the three December validation samples with
bin/check_caller_retention.sh, before and after: junctions 490, 218, 312
unchanged; Sniffles, cuteSV and Severus counts unchanged (Severus 216,
106, 114); table rows 4290 to 4164, 3209 to 3142, 3739 to 3659, the
difference being duplicate mate rows; reportable junctions 3, 1, 1
unchanged.

Change
------
  modules/local/survivor_merge.nf   the step, when the panel block asks
  conf/panels.config                collapse_bnd_mates = true in AL_v2
  subworkflows/local/utils.nf       the key is a switch, not a file to verify

New files of the same commit: bin/collapse_bnd_mates.py,
bin/check_caller_retention.sh, tests/test_collapse_bnd_mates.py.

Usage
-----
    python3 tools/patches/apply_collapse_bnd_mates.py --check
    python3 tools/patches/apply_collapse_bnd_mates.py
    python3 tools/patches/apply_collapse_bnd_mates.py --revert

Backup: <file>.collapsebnd.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "modules/local/survivor_merge.nf": [
        ('    script:\n    """\n    set -euo pipefail\n\n    # SURVIVOR consumes plain',
         '    script:\n'
         '    // collapse_bnd_mates_v1: only for a panel whose block sets\n'
         '    // collapse_bnd_mates = true; every other panel merges as before.\n'
         "    def collapse = params.panels[meta.panel]?.collapse_bnd_mates ? 'yes' : 'no'\n"
         '    """\n    set -euo pipefail\n\n    # SURVIVOR consumes plain'),
        ("    # The caller order written to vcflist.txt is the order SURVIVOR uses for\n",
         "    # Severus writes both mates of each breakend; Sniffles and cuteSV write\n"
         "    # one record per junction. Keep one record per junction, the mate that\n"
         "    # sorts first, so a junction enters the merge once per caller and its\n"
         "    # callers are not split over two rows. No-op on a file without MATEIDs.\n"
         "    # The published caller VCFs are not changed.\n"
         "    if [[ \"${collapse}\" == yes ]]; then\n"
         "        for c in sniffles cutesv severus; do\n"
         "            collapse_bnd_mates.py \\${c}.vcf --output \\${c}.collapsed.vcf\n"
         "            mv \\${c}.collapsed.vcf \\${c}.vcf\n"
         "        done\n"
         "    fi\n\n"
         "    # The caller order written to vcflist.txt is the order SURVIVOR uses for\n"),
    ],
    "subworkflows/local/utils.nf": [
        ("    def notFiles = ['disease_scope', 'md5', 'enrichment_beds', 'enrichment_check']",
         "    def notFiles = ['disease_scope', 'md5', 'enrichment_beds', 'enrichment_check',\n"
         "                    'collapse_bnd_mates']"),
    ],
    "conf/panels.config": [
        ("            // One panel serves AML and ALL, so rows of every disease apply.\n"
         "            disease_scope  = 'ANY'\n",
         "            // One panel serves AML and ALL, so rows of every disease apply.\n"
         "            disease_scope  = 'ANY'\n"
         "            // Breakend mates are collapsed to one record per junction\n"
         "            // before the SURVIVOR merge (bin/collapse_bnd_mates.py). A\n"
         "            // block without this key merges as before.\n"
         "            collapse_bnd_mates = true\n"),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "collapse_bnd_mates_v1", ".collapsebnd.bak", EDITS))
