#!/usr/bin/env python3
"""
apply_wire_lesion_targets.py

Pass the lesion target table to the fusion annotator.

The fault
---------
assets/al_lesion_targets.tsv lists the single-gene deletions that are
findings in their own right (IKZF1, CDKN2A, CDKN2B, PAX5, ETV6, EBF1, TP53),
and bin/annotate_al_fusions.py has had --lesion-targets and the logic to
apply it for some time. The pipeline never passed the flag. The table was
loaded only when the script was run by hand, so in every pipeline run the
'lesion' column was empty and a deletion of one of these genes was
reportable only if it happened to match a dictionary pair or an anchor.

Change
------
  nextflow.config
      New parameter al_lesion_targets, defaulting to the table in assets/.
      Set it to null to run without the table.
  modules/local/annotate_al_fusions.nf
      New input for the table; --lesion-targets is passed unless the input
      is the NO_FILE placeholder.
  subworkflows/local/t2t_track.nf
      Hands the table to the process.

This changes calls on every panel: deletions covering enough of a listed
gene become reportable, at the thresholds the table states. The table's
own header calls those thresholds provisional.

Usage
-----
    python3 tools/patches/apply_wire_lesion_targets.py --check
    python3 tools/patches/apply_wire_lesion_targets.py
    python3 tools/patches/apply_wire_lesion_targets.py --revert

Backup: <file>.lesiontargets.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

NEXTFLOW_CONFIG = [
    ('''    al_fusion_anchors = "${projectDir}/assets/al_fusion_anchors.tsv"
''',
     '''    al_fusion_anchors = "${projectDir}/assets/al_fusion_anchors.tsv"
    // Single-gene deletions that are findings in their own right. The
    // dictionary is a partner-pair table and cannot express a one-gene
    // lesion. Genes and thresholds are rows of this table. null disables it.
    al_lesion_targets = "${projectDir}/assets/al_lesion_targets.tsv"
'''),
]

MODULE = [
    ('''    path anchors
    path excluded_junctions
''',
     '''    path anchors
    path excluded_junctions
    // Staged in its own folder: when both this table and the excluded
    // junctions are switched off, both inputs are the NO_FILE placeholder,
    // and two inputs may not share a name in one task directory.
    path lesion_targets, stageAs: 'lesion_targets/*'
'''),
    ('''    script:
    """
    annotate_al_fusions.py \\\\
''',
     '''    script:
    // The input is staged inside a folder, so compare the last path element.
    def lesion_off = lesion_targets.toString().tokenize('/').last() == 'NO_FILE'
    def lesion_arg = lesion_off ? '' : "--lesion-targets ${lesion_targets}"
    """
    annotate_al_fusions.py \\\\
'''),
    ('''        --excluded-junctions ${excluded_junctions} \\\\
''',
     '''        --excluded-junctions ${excluded_junctions} \\\\
        ${lesion_arg} \\\\
'''),
]

T2T_TRACK = [
    ('''                file(params.al_excluded_junctions ?: "${projectDir}/assets/NO_FILE")
            )
''',
     '''                file(params.al_excluded_junctions ?: "${projectDir}/assets/NO_FILE"),
                params.al_lesion_targets
                    ? file(params.al_lesion_targets, checkIfExists: true)
                    : file("${projectDir}/assets/NO_FILE")
            )
'''),
]

EDITS = {
    "nextflow.config": NEXTFLOW_CONFIG,
    "modules/local/annotate_al_fusions.nf": MODULE,
    "subworkflows/local/t2t_track.nf": T2T_TRACK,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "wire_lesion_targets_v1",
                          ".lesiontargets.bak", EDITS))
