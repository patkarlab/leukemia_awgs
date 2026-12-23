#!/usr/bin/env python3
"""
The merge of the structural variant callers no longer reads the panel block
in its script.

  modules/local/survivor_merge.nf
      The switch "one record per breakend pair" (collapse_bnd_mates of the
      panel block) is now an input value, the last element of the input
      tuple. The script read params.panels[meta.panel] itself, which made
      the whole map of panels part of the cache key of the task: a new key
      in any panel block reran the merge and every table step after it on
      resume, although nothing the merge uses had changed. Seen when the
      key copy_number_fit was added.
  subworkflows/local/t2t_track.nf
      Hands the value over, read from the panel block where the channel is
      built.

The commands the task runs are the same text as before for either value of
the switch. The cache key of the merge changes once with this commit.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'modules/local/survivor_merge.nf': [("    tuple val(meta), path(sniffles_vcf_gz), path(cutesv_vcf_gz), path(severus_vcf), path(savana_vcf, stageAs: 'savana_in/*')\n", "    // The last value says whether one record is kept per breakend pair. It\n    // is handed in by the workflow, which reads it from the panel block:\n    // a script that reads the panel block itself makes the whole block part\n    // of the cache key of the task, and any new key of the panel then\n    // reruns the merge and every table after it.\n    tuple val(meta), path(sniffles_vcf_gz), path(cutesv_vcf_gz), path(severus_vcf), path(savana_vcf, stageAs: 'savana_in/*'), val(collapse_mates)\n"), ("    def collapse = params.panels[meta.panel]?.collapse_bnd_mates ? 'yes' : 'no'\n", "    def collapse = collapse_mates ? 'yes' : 'no'\n")], 'subworkflows/local/t2t_track.nf': [('                tuple(meta, sn_vcf, cu_vcf, sv_vcf,\n                      sa_vcf ?: file("${projectDir}/assets/NO_FILE", checkIfExists: true))\n            }\n', '                tuple(meta, sn_vcf, cu_vcf, sv_vcf,\n                      sa_vcf ?: file("${projectDir}/assets/NO_FILE", checkIfExists: true),\n                      params.panels[meta.panel]?.collapse_bnd_mates ? true : false)\n            }\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "merge_switch_as_input_v1", ".mergein.bak", EDITS))
