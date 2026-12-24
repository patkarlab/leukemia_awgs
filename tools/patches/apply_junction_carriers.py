#!/usr/bin/env python3
"""
Rearrangements: two fact columns say how many run-mates and how many stored patients carry each junction.

The laboratory asked (24 Dec 2026) for two general fact columns that feed
no rule and no view: for each junction, the number of run-mates that carry
a junction within the junction distance on both sides, with the highest
molecule count among them, and the same count over the stored set.

- bin/junction_carriers.py 0.1.0, new. annotate: adds to an annotated
  table of junctions run_mates_compared, run_mates_with_junction,
  run_mates_max_molecules, run_mates_max_reads, stored_patients_compared
  and stored_patients_with_junction. Another sample carries a junction
  when one of its rows lies between the same two chromosomes with both
  breakends within junction_tolerance_bp of a row of the junction,
  whichever breakend is written first and whatever the type. The distance
  is read from the evidence rules; the script holds no value of its own.
  The rows of one junction_id carry the same cells. No row is removed and
  no other cell changes. catalogue: makes the stored set from tables of
  stored analyses, patients numbered, no label written.
- modules/local/junction_carriers.nf, new: JUNCTION_CARRIERS, with a stub.
- subworkflows/local/t2t_track.nf: the step runs for a panel with evidence
  rules, after JUNCTION_EVIDENCE. The run-mates are the other samples of
  the run on the same panel, handed in sorted by sample. Every other step
  still reads the table of JUNCTION_EVIDENCE.
- conf/modules.config: for such a panel JUNCTION_CARRIERS publishes the
  annotated table, in the place and under the name it had; JUNCTION_EVIDENCE
  keeps publishing its copy of the rules.
- nextflow.config: stored_junctions, null by default. The stored set holds
  the junctions of single patients, so it is kept with the laboratory's
  patient data and is not an asset of the repository. Without it the two
  stored columns read 0 and "not assessed".
- assets/report_inputs.tsv: the kind "junctions" is written by
  JUNCTION_EVIDENCE or JUNCTION_CARRIERS.
- tests/test_junction_carriers.py, new.

Legacy panels do not run the step and their published table is the one
JUNCTION_EVIDENCE writes, as before.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('    withName: JUNCTION_EVIDENCE {\n        publishDir = [ path: { "${params.outdir}/t2t/fusions" }, mode: \'copy\', overwrite: true, pattern: \'*.tsv\' ]\n    }\n', '    withName: JUNCTION_EVIDENCE {\n        publishDir = [ path: { "${params.outdir}/t2t/fusions" }, mode: \'copy\', overwrite: true, pattern: \'*.tsv\',\n                       // For a panel with evidence rules the annotated table\n                       // is completed by JUNCTION_CARRIERS, which publishes\n                       // it under the same name; the copy of the rules is\n                       // published here as before.\n                       saveAs: { fn -> (fn.endsWith(\'.leukemia_annotated.tsv\')\n                                        && params.panels[meta.panel]?.evidence_rules) ? null : fn } ]\n    }\n    // The annotated table with the run-mate and stored-set columns\n    // (junction_carriers_v1), in the place of the table it completes.\n    withName: JUNCTION_CARRIERS {\n        publishDir = [ path: { "${params.outdir}/t2t/fusions" }, mode: \'copy\', overwrite: true,\n                       pattern: \'*.leukemia_annotated.tsv\' ]\n    }\n')], 'nextflow.config': [("    tra_event_max_spread = 100000\n    // Copy-number plots shown first in the report's per-gene plot grid.\n", '    tra_event_max_spread = 100000\n    // The stored set for the columns that say how many stored patients\n    // carry a junction (JUNCTION_CARRIERS): a table of junction positions\n    // per numbered patient, made by `bin/junction_carriers.py catalogue`\n    // from tables of stored analyses. It holds the junctions of single\n    // patients, so it is kept with the laboratory\'s patient data and not\n    // in the repository. null: the columns read "not assessed".\n    stored_junctions = null\n    // Copy-number plots shown first in the report\'s per-gene plot grid.\n')], 'subworkflows/local/t2t_track.nf': [("include { JUNCTION_EVIDENCE    } from '../../modules/local/junction_evidence.nf'\ninclude { MERGE_TRANSLOCATIONS } from '../../modules/local/merge_translocations.nf'\n", "include { JUNCTION_EVIDENCE    } from '../../modules/local/junction_evidence.nf'\ninclude { JUNCTION_CARRIERS    } from '../../modules/local/junction_carriers.nf'\ninclude { MERGE_TRANSLOCATIONS } from '../../modules/local/merge_translocations.nf'\n"), ('\n            // Junction beside depth, for a panel whose block names a rules\n', '\n            // Run-mates and the stored set (junction_carriers_v1). For a\n            // panel with evidence rules the table of each sample gains how\n            // many other samples of the run on the same panel, and how\n            // many patients of the stored set, carry each junction. Facts\n            // only: every step below reads the table of JUNCTION_EVIDENCE,\n            // and this step publishes the table (conf/modules.config).\n            // The run-mates are handed in sorted by sample, so that the\n            // same run gives the same input whatever order the tables\n            // arrived in.\n            ch_ruled_junctions = JUNCTION_EVIDENCE.out.annotated\n                .filter { meta, _table -> params.panels[meta.panel]?.evidence_rules }\n            ch_panel_junctions = ch_ruled_junctions\n                .map { meta, table -> tuple(meta.panel, meta.id, table) }\n                .groupTuple(by: 0)\n            JUNCTION_CARRIERS(\n                ch_ruled_junctions\n                    .map { meta, table -> tuple(meta.panel, meta, table) }\n                    .combine(ch_panel_junctions, by: 0)\n                    .map { _panel, meta, table, ids, tables ->\n                        def mates = [ids, tables].transpose()\n                            .findAll { pair -> pair[0] != meta.id }\n                            .sort    { pair -> pair[0] }\n                            .collect { pair -> pair[1] }\n                        tuple(meta, table,\n                              mates ?: [file("${projectDir}/assets/NO_FILE", checkIfExists: true)],\n                              file(params.panels[meta.panel].evidence_rules, checkIfExists: true))\n                    },\n                file(params.stored_junctions ?: "${projectDir}/assets/NO_FILE", checkIfExists: true)\n            )\n\n            // Junction beside depth, for a panel whose block names a rules\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "junction_carriers_v1", ".junction_carriers.bak", EDITS))
