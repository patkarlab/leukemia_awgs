#!/usr/bin/env python3
"""
The paths of the new checkout and weights, the switch on by default, and the check that stops a run it cannot serve at the start.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "main.nf": [
        ('''        --sparsh_multiome_off_target  With --sparsh, for the panels of
                                  sparsh_multiome_off_target_panels: that
                                  add-on is given only the reads outside
                                  the targets of the panel (off by default)
''',
         '''        --sparsh_multiome_off_target false  For the panels of
                                  sparsh_multiome_off_target_panels: give
                                  that add-on all reads. By default it is
                                  given only those outside the targets of
                                  the panel, which needs --sparsh
'''),
    ],
    "modules/local/off_target_reads.nf": [
        ('''// params.sparsh_multiome_off_target is on (off by default): the reads outside the targets of the panel, at full depth, on the
''',
         '''// params.sparsh_multiome_off_target is on (the default): the reads outside the targets of the panel, at full depth, on the
'''),
    ],
    "nextflow.config": [
        ('''    sparsh_multiome_dir       = '/goast/leukemia_awgs_refs/sparsh_multiome/v0.6.5'
''',
         '''    sparsh_multiome_dir       = '/goast/leukemia_awgs_refs/sparsh_multiome/v0.6.8'
'''),
        ('''    sparsh_multiome_weights   = '/goast/leukemia_awgs_refs/sparsh_multiome/weights_v0.6.5'
''',
         '''    sparsh_multiome_weights   = '/goast/leukemia_awgs_refs/sparsh_multiome/weights_v0.6.8'
'''),
        ('''    // in the rules table. It needs --sparsh and the shared alignment. The
    // classifier keeps all reads. Off until the pin of the tool moves.
    sparsh_multiome_off_target = false
''',
         '''    // in the rules table. It needs --sparsh and the shared alignment, and a
    // run with a sample of such a panel stops at the start without them.
    // The classifier keeps all reads. On since the pin of the tool moved to
    // 0.6.8 (28 Dec 2026). false gives the tool all reads. A panel that is
    // not named here is not touched by it.
    sparsh_multiome_off_target = true
'''),
    ],
    "workflows/al_awgs.nf": [
        ('''    return params.sparsh_multiome_off_target && meta.panel in params.sparsh_multiome_off_target_panels.toString().tokenize(',')
''',
         '''    return params.sparsh_multiome_off_target && meta.panel in params.sparsh_multiome_off_target_panels.toString().tokenize(',')
}

// Whether this run can leave out those reads at all: they are chosen among
// the reads the classifier's step aligned and kept.
def canLeaveOutTargets() {
    return params.sparsh_multiome_off_target && params.sparsh && params.methylation_shared_alignment
'''),
        ('''    PREPARE_INPUT()
''',
         '''    PREPARE_INPUT()

    // A sample whose panel asks for the reads outside its targets needs the
    // classifier's step in the same run: without it the run stops here, not
    // after the alignments. A run without such a sample is not touched.
    if (params.sparsh_multiome && !canLeaveOutTargets()) {
        PREPARE_INPUT.out.minknow_bams.subscribe { row ->
            if (readsOutsideTargets(row[0])) {
                error "${row[0].id}: on panel ${row[0].panel} the multiome add-on is given only the reads outside the targets, chosen among the reads the classifier's step aligned. It needs --sparsh and --methylation_shared_alignment; --sparsh_multiome_off_target false gives it all reads."
            }
        }
    }
'''),
        ('''        if (params.sparsh_multiome_off_target) {
            if (!params.sparsh || !params.methylation_shared_alignment) {
                error "--sparsh_multiome_off_target chooses among the reads the classifier's step aligned: it needs --sparsh and --methylation_shared_alignment."
            }
''',
         '''        if (canLeaveOutTargets()) {
'''),
        ('''        ch_multiome_status = SPARSH_MULTIOME.out.status
        if (params.sparsh_multiome_off_target) {
''',
         '''        ch_multiome_status = SPARSH_MULTIOME.out.status
        if (canLeaveOutTargets()) {
'''),
        ('''            multiome_reads          : (params.sparsh_multiome && params.sparsh_multiome_off_target)
''',
         '''            multiome_reads          : (params.sparsh_multiome && canLeaveOutTargets())
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the multiome pin at 0.6.8, reads outside the targets", ".the multiome pin at 0.6.8, reads outside the targets.bak", EDITS))
