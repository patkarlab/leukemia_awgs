#!/usr/bin/env python3
"""
Pharmacogenomics: depth facts for the allele classes that the pending table marks.

An allele class that is a change of copy number has no caller on this assay
and nothing to be read against: no panel of normals exists. Its row in the
pharmacogenomic table reads "pending validation" and said nothing else. What
the pipeline had already measured at the interval of its entry stood in four
tables that did not know of each other.

PGX_DEPTH_FACTS (bin/pgx_depth_facts.py), for a panel that names
pgx_depth_facts_columns, and for the classes that the table of pending allele
classes marks (depth_facts) and no other:

  <id>.pgx_depth_facts.tsv, one row per fact
    - mean depth of the interval of the entry over the mean depth of the
      pharmacogenomic sub-panel of the sample, and over that of the entry
      the pending table sets it against; the same two ratios in each run-mate
    - its mean depth on the alignment the calls are made on, in the sample
      and in each run-mate, with the statement that reads of a region can lie
      on alternate contigs of that reference, so a low value is not a loss
    - the row of the gene-level table whose region reaches the interval (the
      window), with the copies predicted by the selected hypothesis and
      measured from depth, and every row of the table of segments in it,
      with how much of the interval each covers
    - every row of the structural table with an end in the window: span,
      cover of the interval, reads, molecules, callers and, where the table
      of depth beside junctions has a row for it, the depth between its ends
      in the sample and in the run-mates
    - what the selected hypothesis of the copy number fit holds at the
      interval, as the pharmacogenomic table states it
  Every row reads "pending validation: informational". A fact without a row
  reads "none"; a table that the sample does not have reads "not assessed".

  <id>.pharmacogenomics.tsv gains one column, pending_allele_depth_facts: the
  facts in one line on the row of a marked class, "." on every other row. No
  other cell changes. Diplotype and phenotype of the class stay "pending
  validation". The table is published by this step, once, under the name it
  has always had; the two steps before it no longer publish it for such a
  panel.

No allele and no phenotype is read from the facts, and a row that reads
"none" is not a negative result. Nothing is gated. The step reads no
alignment. No gene is named in code: classes come from the pending table,
intervals from the panel's file of gene intervals, column names and every
wording from assets/pgx_depth_facts_columns.tsv. Run-mates appear as values
only, in the order of the sample ids.

The step reads the copy state from the pharmacogenomic and the gene-level
table as they stand after the copy state step. Another choice of hypothesis
in the sample sheet therefore runs this step again, after the three tables.

Handed on for it: the depth tables of the pharmacogenomic step, and from the
T2T subworkflow the table of segments (the one completed with the junctions
where that step ran) and the table of depth beside junctions.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('                       // For a panel that names copy_state_columns the table\n                       // is completed by COPY_STATE_PHARMACOGENOMICS, which\n                       // publishes it under the same name; this copy is then\n                       // an intermediate.\n', '                       // For a panel that names copy_state_columns or\n                       // pgx_depth_facts_columns the table is completed by\n                       // a later step (COPY_STATE_PHARMACOGENOMICS,\n                       // PGX_DEPTH_FACTS), and the last of them publishes it\n                       // under the same name; this copy is then an\n                       // intermediate.\n'), ("                       saveAs: { fn -> (fn.endsWith('.pharmacogenomics.tsv')\n                                        && params.panels[meta.panel]?.copy_state_columns) ? null : fn } ]\n    }\n", "                       saveAs: { fn -> (fn.endsWith('.pharmacogenomics.tsv')\n                                        && (params.panels[meta.panel]?.copy_state_columns\n                                            || params.panels[meta.panel]?.pgx_depth_facts_columns)) ? null : fn } ]\n    }\n"), ("                       mode: 'copy', overwrite: true, pattern: '*.pharmacogenomics.tsv' ]\n", '                       mode: \'copy\', overwrite: true, pattern: \'*.pharmacogenomics.tsv\',\n                       // For a panel that names pgx_depth_facts_columns the\n                       // table is completed once more, by PGX_DEPTH_FACTS,\n                       // which publishes it; this copy is then an\n                       // intermediate too.\n                       saveAs: { fn -> params.panels[meta.panel]?.pgx_depth_facts_columns ? null : fn } ]\n    }\n    // Depth facts for the allele classes that the pending table marks. The\n    // step completes the pharmacogenomic table by one column and publishes\n    // it where it always was, with the table of depth facts beside it.\n    withName: PGX_DEPTH_FACTS {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/pharmacogenomics/${meta.id}" },\n                       mode: \'copy\', overwrite: true, pattern: \'*.{pharmacogenomics.tsv,pgx_depth_facts.tsv}\' ]\n')], 'conf/panels.config': [('            copy_state_columns = "${projectDir}/assets/copy_state_columns.tsv"\n\n', '            copy_state_columns = "${projectDir}/assets/copy_state_columns.tsv"\n            // The table of depth facts (PGX_DEPTH_FACTS), with every wording:\n            // for the allele classes that the table of pending allele classes\n            // marks, what depth, the gene-level table, the structural table\n            // and the selected hypothesis hold at the interval of the entry.\n            // With this key the pharmacogenomic table gains one column and\n            // is published by that step, once. Facts only: no allele and no\n            // phenotype is read from them. A panel without this key has no\n            // such table and keeps its pharmacogenomic table as it was.\n            pgx_depth_facts_columns = "${projectDir}/assets/pgx_depth_facts_columns.tsv"\n\n'), ("                copy_state_columns : '16f488d3',\n            ]\n", "                copy_state_columns : '16f488d3',\n                pgx_depth_facts_columns : 'b18ff09a',\n            ]\n")], 'subworkflows/local/pharmacogenomics.nf': [('    positions = PHARMACOGENOMICS.out.positions\n    gvcf      = CLAIR3_REFERENCE_CALLS.out.gvcf\n', '    positions = PHARMACOGENOMICS.out.positions\n    depth     = PHARMACOGENOMICS.out.depth   // meta, depth per entry, of the sub-panel, per entry on the alignment of the calls\n    gvcf      = CLAIR3_REFERENCE_CALLS.out.gvcf\n')], 'subworkflows/local/t2t_track.nf': [('\n    if (!params.skip_sv_calling) {\n', '\n    // The table of segments of each sample as a later step takes it: the\n    // one that GENE_CNV_JUNCTIONS completed where that step ran, the one of\n    // GENE_CNV otherwise. And the table of depth beside junctions, where it\n    // is written.\n    ch_gene_cnv_segments = params.skip_gene_cnv ? Channel.empty() : GENE_CNV.out.segments\n    ch_sv_depth_support  = Channel.empty()\n\n    if (!params.skip_sv_calling) {\n'), ('                        }\n                )\n            }\n\n', '                        }\n                )\n                ch_gene_cnv_segments = GENE_CNV.out.segments\n                    .filter { meta, _segments -> !params.panels[meta.panel]?.gene_cnv_rules }\n                    .mix(GENE_CNV_JUNCTIONS.out.segments)\n                ch_sv_depth_support  = GENE_CNV_JUNCTIONS.out.sv_depth\n            }\n\n'), ('    gene_cnv_bins = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.bins   // written with a rules table only\n    sniffles_vcf  = params.skip_sv_calling ? Channel.empty() : SNIFFLES.out.vcf\n', '    gene_cnv_bins = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.bins   // written with a rules table only\n    gene_cnv_segments = ch_gene_cnv_segments                                       // meta, the table of segments\n    sv_depth_support  = ch_sv_depth_support                                        // meta, depth beside junctions, where written\n    sniffles_vcf  = params.skip_sv_calling ? Channel.empty() : SNIFFLES.out.vcf\n')], 'tests/test_copy_state.py': [('      re.search(r"saveAs: \\{ fn -> \\(fn\\.endsWith\\(\'\\.pharmacogenomics\\.tsv\'\\)\\s+&& "\n                r"params\\.panels\\[meta\\.panel\\]\\?\\.copy_state_columns\\) \\? null : fn \\}",\n                block("PHARMACOGENOMICS")) is not None)\n', '      re.search(r"saveAs: \\{ fn -> \\(fn\\.endsWith\\(\'\\.pharmacogenomics\\.tsv\'\\)\\s+&& "\n                r"\\(params\\.panels\\[meta\\.panel\\]\\?\\.copy_state_columns\\s+"\n                r"\\|\\| params\\.panels\\[meta\\.panel\\]\\?\\.pgx_depth_facts_columns\\)\\) \\? null : fn \\}",\n                block("PHARMACOGENOMICS")) is not None)\n')], 'workflows/al_awgs.nf': [("include { COPY_STATE_TABLES } from '../subworkflows/local/copy_state.nf'\ninclude { SPARSH_MULTIOME } from '../modules/local/sparsh_multiome.nf'\n", "include { COPY_STATE_TABLES } from '../subworkflows/local/copy_state.nf'\ninclude { PGX_DEPTH     } from '../subworkflows/local/pgx_depth_facts.nf'\ninclude { SPARSH_MULTIOME } from '../modules/local/sparsh_multiome.nf'\n"), ("        copy_state_ran ? COPY_NUMBER.out.bins                   : Channel.empty()\n    )\n\n    // The readings of a sample's sex that the steps make, side by side, for\n", "        copy_state_ran ? COPY_NUMBER.out.bins                   : Channel.empty()\n    )\n\n    // Depth facts for the allele classes that the table of pending allele\n    // classes marks, for the samples of a panel that names\n    // pgx_depth_facts_columns. The step reads the tables as they stand after\n    // the copy state step: the completed ones for a panel that names\n    // copy_state_columns, those of the steps before for any other. It reads\n    // no alignment, completes the pharmacogenomic table by one column and\n    // publishes it, once. No allele and no phenotype is read from the facts.\n    if (pgx_ran) {\n        PGX_DEPTH(\n            PGX.out.table\n                .filter { meta, _table -> !params.panels[meta.panel]?.copy_state_columns }\n                .mix(COPY_STATE_TABLES.out.pharmacogenomics),\n            PGX.out.depth,\n            T2T_TRACK.out.gene_cnv\n                .filter { meta, _table -> !(params.panels[meta.panel]?.copy_state_columns &&\n                                            params.panels[meta.panel]?.gene_cnv_rules) }\n                .mix(COPY_STATE_TABLES.out.gene_cnv),\n            T2T_TRACK.out.gene_cnv_segments,\n            T2T_TRACK.out.fusions,\n            T2T_TRACK.out.sv_depth_support\n        )\n    }\n\n    // The readings of a sample's sex that the steps make, side by side, for\n")]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "pgx_depth_facts_v1", ".pgx_depth_facts.bak", EDITS))
