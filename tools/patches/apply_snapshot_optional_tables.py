#!/usr/bin/env python3
"""
Snapshot step: a run without structural calling, or without any table that names loci, reaches it and runs.

  Laboratory decision of 23 Dec 2026. The join that feeds the snapshot step
  started from the structural table. A run without structural calling
  (--skip_sv_calling) or without fusion annotation
  (--skip_fusion_annotation) has no such table, so the step received a null
  path and the run stopped with "Path value cannot be null" unless the
  snapshots were switched off as well. Found on the stub run while the
  junction step was wired in; older than that step.

  workflows/al_awgs.nf
      The join starts from the two alignments, which every sample has, and
      each of the three tables joins as a remainder. A sample without a
      structural table or without a clinical table passes nothing for it
      ([]); the step already tests for both and says which pages it skips.
      A sample without a duplication table passes the placeholder, as
      before, which the reshaping script skips by name. Only one input is
      ever the placeholder: the clinical table used to default to it too,
      and two inputs staged under one file name stop a task.
      A sample that has all three tables reaches the step with the same
      values in the same order as before, so its task and its cache key are
      the same. The module is not changed.

  .github/workflows/stub-run.yml
      The stub workflow is run again without structural calling, without
      fusion annotation, without the clinical table, without the
      duplication callers, and without all three.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'.github/workflows/stub-run.yml': [('#              check, whose stub block runs the real script.\n', '#              check, whose stub block runs the real script. The workflow\n#              is then run again with each table of the snapshot step\n#              switched off in turn, and with all three off: a step that\n#              takes a table of another step as required stops such a run.\n'), ('\n  tests:\n', '\n      - name: Run it without structural calling, without the clinical table, without the duplication callers, and without all three\n        run: |\n          nextflow run main.nf -profile stub -stub-run --skip_sv_calling\n          nextflow run main.nf -profile stub -stub-run --skip_fusion_annotation\n          nextflow run main.nf -profile stub -stub-run --skip_al_filter\n          nextflow run main.nf -profile stub -stub-run --skip_focal_dup\n          nextflow run main.nf -profile stub -stub-run --skip_sv_calling --skip_al_filter --skip_focal_dup\n\n  tests:\n')], 'workflows/al_awgs.nf': [('    // 4. IGV pages. Needs both alignments plus the tables that name the loci,\n    //    so it can only run once both tracks have produced their calls.\n', '    // 4. IGV pages. Needs both alignments, and draws a page for each table\n    //    that names loci, so it can only run once both tracks have produced\n    //    their calls. Every one of those tables is optional.\n'), ('        ch_igv = T2T_TRACK.out.fusions\n', '        // The join starts from the two alignments, which every sample has,\n        // and each table joins as a remainder. It used to start from the\n        // structural table: a run without structural calling or without\n        // fusion annotation has none, so the step received a null path and\n        // the run stopped ("Path value cannot be null").\n        //\n        // A table a sample does not have:\n        //   structural table   nothing ([]); the step says it skips the\n        //                      translocation pages\n        //   clinical table     nothing ([]); the step says it skips the\n        //                      small-variant page\n        //   duplication tables the placeholder, which the reshaping script\n        //                      skips by name\n        // Only one input may be the placeholder: two inputs staged under one\n        // file name stop the task. A sample with all three tables reaches\n        // the step with the values it had before, so its task is the same.\n        ch_igv = T2T_TRACK.out.t2t_bam_bai\n            .join(HG38_TRACK.out.hg38_bam_bai, by: 0)\n            .join(T2T_TRACK.out.fusions, by: 0, remainder: true)\n'), ('            .join(T2T_TRACK.out.t2t_bam_bai, by: 0)\n            .join(HG38_TRACK.out.hg38_bam_bai, by: 0)\n            .map { meta, fus, clin, dup, tbam, tbai, hbam, hbai ->\n                tuple(meta, fus,\n                      clin ?: file("${projectDir}/assets/NO_FILE"),\n', '            // A table of a sample without both alignments has no page to draw.\n            .filter { row -> row[1] != null }\n            .map { meta, tbam, tbai, hbam, hbai, fus, clin, dup ->\n                tuple(meta,\n                      fus  ?: [],\n                      clin ?: [],\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "snapshot_optional_tables_v1", ".snapopt.bak", EDITS))
