#!/usr/bin/env python3
"""
Gene-level copy number: the readings of a run, side by side.

The gene-level step reads a sample against the other samples of its run.
Each sample's table of regions said what that sample reads at a region and
nothing of what the others read there. A region that reads a loss in every
sample of the run, which is more likely a property of the region or of the
assay than a change of every sample, looked like a finding in each table.

New step GENE_CNV_RUN (bin/gene_cnv_run.py, modules/local/gene_cnv_run.nf),
for a panel with a rules table. It is handed the tables of every sample of
the run, the sample's own among them, reads no alignment, and writes the
sample's <id>.gene_cnv.tsv once more with six columns before the two of
the reference:

  run_mate_calls             the call of the region in each run-mate's own
                             table
  run_mate_median_log2       its level there
  run_mate_copy_numbers      its copies there
  run_spread_log2            highest less lowest level among the samples
                             of the run that read the region
  same_reading_in_run        yes where every sample of the run has the
                             call of the row
  candidate_artefact_in_run  the rule the bins step of the copy number fit
                             uses for its bins, at the level of regions

The rule. A row is a candidate artefact where its call is not "no change",
every sample of the run has the same call, and the levels are equally
strong: highest and lowest lie within run_same_reading_max_spread_log2
(0.35, the value of the bins step, provisional). A call that is the same
in every sample but with levels further apart is no candidate, and the
cell says how far apart they lie. The call made by the rule of cover alone
(too few bins with cover here, enough in the reference) is a candidate
whenever every sample has it, whatever the levels: no sample then has the
cover that the call takes the others to have. A run of fewer than
run_same_reading_min_samples (2) reads "not assessed". A run-mate in which
the region cannot be read has no reading, and the row is not "the same".

The readings are each run-mate's own: the run-mate's table is read, not
its alignment, so a figure in one sample's table cannot differ from the
same figure in the run-mate's. Run-mates stand in the order of the
run-mate columns the table already holds, which names no sample. That
order is found by matching the column of the run-mates' depths against
the run-mates' own tables; a column that fits no run-mate is refused.

Nothing is decided by the columns and no row is dropped: the reader
filters. Every limit, call name and wording is a row of
assets/gene_cnv_rules.tsv (eleven new rows); the script holds none.

The table is published once, by this step, under the name it has always
had; GENE_CNV's own copy is an intermediate for a panel with a rules
table. The T2T subworkflow pools the tables as it pools the alignments of
the reference (panel and enrichment targets), puts each list in the order
of its file names so that a resumed run finds the same task, and gives
out the completed table for those panels and GENE_CNV's own for every
other panel. A panel without a rules table runs as before: its table has
the columns and the bytes it had.

tests/test_gene_cnv_run.py: 54 checks: constructed tables of three
samples (the columns and notes; the order of the run-mates under other
file names, another order on the command line and turned run-mate
columns; a run-mate that cannot read a region; the rule at, within and
beyond the limit, for a loss, a gain and the call by cover; a run of two
and a sample alone; nine refusals); the gene-level step on constructed
alignments for each of three samples, then this step: every run-mate cell
is the run-mate's own; the module, the wiring, the publishing and the
rows of the rules table. tests/test_gene_cnv_expected.py follows the
publish rule.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('    // panel without one the step publishes what it always did.\n    withName: GENE_CNV {\n', '    // panel without one the step publishes what it always did.\n    // The table of regions of a panel with a rules table is completed by\n    // GENE_CNV_RUN (the readings of the run-mates beside each row) and\n    // published once, by that step, under the name it has always had.\n    withName: GENE_CNV {\n'), ('                                 && !params.panels[meta.panel]?.gene_cnv_rules)) ? null : fn } ]\n', '                                 && !params.panels[meta.panel]?.gene_cnv_rules)\n                            || (fn.endsWith(\'.gene_cnv.tsv\')\n                                 && params.panels[meta.panel]?.gene_cnv_rules)) ? null : fn } ]\n    }\n    withName: GENE_CNV_RUN {\n        publishDir = [ path: { "${params.outdir}/t2t/gene_cnv" }, mode: \'copy\', overwrite: true,\n                       pattern: \'*.gene_cnv.tsv\' ]\n')], 'conf/panels.config': [("                gene_cnv_rules  : '6dd5b40e',\n", "                gene_cnv_rules  : '1365e25a',\n")], 'subworkflows/local/t2t_track.nf': [("include { GENE_CNV_JUNCTIONS   } from '../../modules/local/gene_cnv_junctions.nf'\ninclude { panelPath            } from './utils.nf'\n", "include { GENE_CNV_JUNCTIONS   } from '../../modules/local/gene_cnv_junctions.nf'\ninclude { GENE_CNV_RUN         } from '../../modules/local/gene_cnv_run.nf'\ninclude { panelPath            } from './utils.nf'\n"), ('    // handed a placeholder in its place.\n    if (!params.skip_gene_cnv) {\n', '    // handed a placeholder in its place.\n    // The table of regions of each sample, as the report takes it.\n    ch_gene_cnv_regions = Channel.empty()\n    if (!params.skip_gene_cnv) {\n'), ('        GENE_CNV(ch_gene_cnv, file(params.gene_cnv_gff ?: "${projectDir}/assets/NO_FILE"))\n    }\n', '        GENE_CNV(ch_gene_cnv, file(params.gene_cnv_gff ?: "${projectDir}/assets/NO_FILE"))\n\n        // The readings of a run, side by side. For a panel with a rules\n        // table every row of a sample\'s table of regions gains what each\n        // run-mate\'s own table reads there (GENE_CNV_RUN). The step is\n        // handed the tables of every sample of the pool the reference is\n        // drawn from, the sample\'s own among them, and reads no alignment.\n        // The lists are put in the order of their file names, so that a\n        // resumed run finds the same task.\n        ch_run_tables = GENE_CNV.out.genes\n            .filter { meta, _regions -> params.panels[meta.panel]?.gene_cnv_rules }\n            .join(GENE_CNV.out.uninformative, by: 0, remainder: true)\n            .filter { row -> row[1] != null }\n            .map { row -> tuple("${row[0].panel}|${row[0].enrichment.targets}".toString(),\n                                row[0], row[1], row[2] ?: \'none\') }\n        ch_run_pool = ch_run_tables\n            .map { pool, _meta, regions, not_read -> tuple(pool, regions, not_read) }\n            .groupTuple(by: 0)\n            .map { pool, regions, not_read ->\n                tuple(pool,\n                      regions.toSorted { a, b -> a.name <=> b.name },\n                      not_read.findAll { f -> f != \'none\' }.toSorted { a, b -> a.name <=> b.name })\n            }\n        GENE_CNV_RUN(\n            ch_run_tables\n                .map { pool, meta, _regions, _not_read -> tuple(pool, meta) }\n                .combine(ch_run_pool, by: 0)\n                .map { _pool, meta, regions, not_read ->\n                    tuple(meta, regions, not_read,\n                          file(params.panels[meta.panel].gene_cnv_rules, checkIfExists: true))\n                }\n        )\n        // The table of regions of each sample: the completed one for a\n        // panel with a rules table, GENE_CNV\'s own for every other panel.\n        ch_gene_cnv_regions = GENE_CNV.out.genes\n            .filter { meta, _regions -> !params.panels[meta.panel]?.gene_cnv_rules }\n            .mix(GENE_CNV_RUN.out.genes)\n    }\n'), ('    gene_cnv      = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.genes\n', '    gene_cnv      = ch_gene_cnv_regions                                            // meta, the table of regions\n')], 'tests/test_gene_cnv_expected.py': [('      re.search(r"\\|\\| \\(fn\\.endsWith\\(\'\\.gene_cnv_uninformative\\.tsv\'\\)\\s+&& !params\\.panels\\[meta\\.panel\\]\\?\\.gene_cnv_rules\\)\\) \\? null : fn",\n                publish))\n', '      re.search(r"\\|\\| \\(fn\\.endsWith\\(\'\\.gene_cnv_uninformative\\.tsv\'\\)\\s+&& !params\\.panels\\[meta\\.panel\\]\\?\\.gene_cnv_rules\\)"\n                r"[^}]*\\? null : fn", publish))\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "gene_cnv_run_readings_v1", ".gene_cnv_run_readings.bak", EDITS))
