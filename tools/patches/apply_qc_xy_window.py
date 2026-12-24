#!/usr/bin/env python3
"""
Quality control: were the reads of a panel window on X rejected during sequencing.

Laboratory instruction of 24 Dec 2026: the two tests of the panel bundle
(depth and read length over the window) enter the quality control of every
sample, as a describing result. It gates nothing.

Part of the X chromosome is carried by the Y chromosome too. A sequencer
reference that holds that part on both chromosomes, with an interval file
that lists it on X only, rejects about half the reads of a panel window
there. The pipeline cannot see the sequencer's settings. It can read what
they did to the reads, on its own alignment, whose reference masks that
part of Y.

New step QC_XY_WINDOW (bin/qc_xy_window.py 0.1.0), in the quality control
of the T2T track, on the intervals that were enriched for the sample. It
writes <id>.xy_window_qc.tsv beside the other quality tables, three rows:

  depth        mean depth of the window over the median depth of the
               autosomal panel intervals of 100 kb or more
  read_length  mean read length in the window, as the share of the way
               from off target (reads rejected) to on target (reads
               accepted)
  both         the reading of the two together

Each test reads "rejected" below its lower limit, "accepted" above its
upper limit and "between the limits" otherwise. When both fire, the row of
the two together reads: "sequencer reference appears unmasked: reads of
this window were rejected". Depth alone below its limit is worded as what
a change of copies in the window also gives; read length alone as a
disagreement of the tests. Beside every reading stand the figures, the
numbers of intervals and reads, the shares of short reads, and what the
sample sheet declares: the interval file of the run and the reference it
is written for.

The tests are not read, and each row says why, where the panel has no
interval in such a part of X, where the reference of the alignment masks
nothing, where reads lie in the masked part of Y, where too few controls
exist, or where the controls were not enriched.

Nothing is gated and no step reads the table. Every limit and wording is a
row of assets/qc_xy_window_rules.tsv (the four limits of the readings are
provisional: one run of three samples); the chromosomes and the regions
come from assets/sample_sex_rules.tsv. The step runs for a panel whose
block names the rules table (key qc_xy_window_rules, aWGS_AL_v2); a block
without the key has neither the process nor the table.

Two differences from the bundle's read-length script, both stated at the
head of the rules table: the three class means are kept apart (the script
writes all three to one file and cannot print its reading), and where the
controls are fewer than twice the number wanted the first of them are
taken (the script then takes none).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [("                       pattern: '*.sample_sex_readings.tsv' ]\n    }\n", '                       pattern: \'*.sample_sex_readings.tsv\' ]\n    }\n    // Were the reads of a panel window on X rejected during sequencing:\n    // with the quality control of the sample.\n    withName: QC_XY_WINDOW {\n        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: \'copy\', overwrite: true,\n                       pattern: \'*.xy_window_qc.tsv\' ]\n    }\n')], 'conf/panels.config': [('            caller_orientation_columns = "${projectDir}/assets/caller_orientation_columns.tsv"\n            // nanomonsv runs as a confirmation layer and adds its three\n', '            caller_orientation_columns = "${projectDir}/assets/caller_orientation_columns.tsv"\n            // Quality control: were the reads of a panel window on X\n            // rejected during sequencing? Part of X is carried by Y too; a\n            // sequencer reference that holds it on both, with an interval\n            // file that lists it on X only, rejects about half the reads of\n            // a panel window there. The table holds the limits of the two\n            // tests (depth, read length) and every wording. The step\n            // describes and gates nothing. A block without this key has\n            // neither the process nor the table.\n            qc_xy_window_rules = "${projectDir}/assets/qc_xy_window_rules.tsv"\n            // nanomonsv runs as a confirmation layer and adds its three\n'), ("                caller_orientation_columns : '9184f557',\n            ]\n", "                caller_orientation_columns : '9184f557',\n                qc_xy_window_rules : '55d82824',\n            ]\n")], 'subworkflows/local/t2t_track.nf': [("include { QC_ONTARGET          } from '../../modules/local/qc_ontarget.nf'\ninclude { FOCAL_INTRAGENIC_DUP } from '../../modules/local/focal_intragenic_dup.nf'\n", "include { QC_ONTARGET          } from '../../modules/local/qc_ontarget.nf'\ninclude { QC_XY_WINDOW         } from '../../modules/local/qc_xy_window.nf'\ninclude { FOCAL_INTRAGENIC_DUP } from '../../modules/local/focal_intragenic_dup.nf'\n"), ('        QC_ONTARGET(with_targets)\n    }\n', "        QC_ONTARGET(with_targets)\n\n        // Were the reads of a panel window on X rejected during sequencing?\n        // Read on the intervals that were enriched for the sample, for a\n        // panel whose block names a rules table. The step describes: it\n        // gates nothing and no step reads its table. Beside what the reads\n        // say stands what the sample sheet declares: the interval file of\n        // the run and the reference it is written for.\n        QC_XY_WINDOW(\n            with_targets\n                .filter { meta, _bam, _bai, _bed -> params.panels[meta.panel]?.qc_xy_window_rules }\n                .map { meta, bam, bai, bed ->\n                    tuple(meta, bam, bai, bed,\n                          file(params.panels[meta.panel].qc_xy_window_rules, checkIfExists: true),\n                          (meta.enrichment?.file_name ?: '').toString(),\n                          (meta.enrichment?.reference ?: '').toString())\n                },\n            file(params.sample_sex_rules, checkIfExists: true)\n        )\n    }\n"), ('    qc_summary    = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.summary\n    focal_dup     = params.skip_focal_dup   ? Channel.empty() : FOCAL_INTRAGENIC_DUP.out.tsv\n', '    qc_summary    = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.summary\n    qc_xy_window  = params.skip_qc         ? Channel.empty() : QC_XY_WINDOW.out.table   // meta, the table; no step reads it\n    focal_dup     = params.skip_focal_dup   ? Channel.empty() : FOCAL_INTRAGENIC_DUP.out.tsv\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "qc_xy_window_v1", ".xywin.bak", EDITS))
