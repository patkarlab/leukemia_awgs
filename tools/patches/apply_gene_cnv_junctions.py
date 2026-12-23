#!/usr/bin/env python3
"""
Gene-level copy number: the junctions of the structural table stand beside the depth.

  Seventh step of the gene-level fixes, for panels whose block names a
  rules table. A deletion or a duplication shows twice in one alignment:
  as a junction, by the reads that cross it, and as a change of depth
  between its ends. The two were written in two tables that did not know
  of each other.

  New step GENE_CNV_JUNCTIONS (bin/gene_cnv_junctions.py), after the
  gene-level step and the structural table of the same sample:

  <id>.gene_cnv_segments.tsv, completed. Every row keeps its cells and
  gains eight: junction_match (a junction at both edges, at one edge, or
  none) and, one entry per junction, its id, type, edge, distance in bp,
  supporting reads, molecules and callers. A junction is near an edge
  within junction_edge_tolerance_bp. A junction whose ends lie closer
  together than junction_min_span_bp is not looked at: an insertion or a
  deletion of a few hundred bases beside an edge does not explain a change
  of depth over several bins. A junction is told by its place in the
  structural table, so two rows with one id stay two.

  <id>.sv_depth_support.tsv, new. One row for every junction of the types
  of sv_depth_types (DEL, DUP) that lies inside one panel region and spans
  at least sv_depth_min_bins whole bins: the median depth of the bins
  between its ends over the median depth of the bins of the region beside
  it, in the sample and in each run-mate, with its reads, molecules and
  callers and the segments it matches. The sample's own depth; no
  reference is used. Those over too few whole bins are counted in the
  head.

  Default view. A segment with a junction at both edges that at least
  default_view_junction_min_reads reads support is in the default view,
  and the reasons that such a junction answers (a bin without cover, no
  exon, not shown by the sample's own depth) go. The mirror of a change
  in a run-mate stays outside, with its name, also with a junction: the
  laboratory's instruction of 23 Dec 2026 on mirror rows. Both limits are
  provisional rows of the rules table, to be confirmed. Nothing is gated
  and no row is dropped.

  The completed table is published once, by the new step, under the name
  it has always had; the gene-level step's own copy is then an
  intermediate (conf/modules.config: its publish rule leaves that file
  out under the condition under which the subworkflow runs the new step).
  A legacy panel, and a run without structural calling, publish as before.

  bin/gene_cnv_junctions.py (new, 0.1.0)
  modules/local/gene_cnv_junctions.nf (new)
  tests/test_gene_cnv_junctions.py (new, 77 checks)
      On the constructed alignments and a structural table written by the
      test: matches, one edge, two rows of one id, short junctions, open
      molecule counts, the default view with three reads, with two, and
      for a mirror; depth of about half, about twice, unchanged; every
      limit as a row; same bytes; stops.

  assets/gene_cnv_rules.tsv
      15 rows: junction_edge_tolerance_bp, junction_min_span_bp,
      default_view_junction_at_both_edges, default_view_junction_min_reads,
      the wording of the cells, sv_depth_types, sv_depth_beside_bp,
      sv_depth_min_bins, and the two notes.

  subworkflows/local/t2t_track.nf
      The new step, where the structural table is made and the gene-level
      step runs, for panels with a rules table.

  conf/modules.config
      The publish rules of the two steps.

  conf/panels.config
      Checksum of the rules table.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('    }\n    withName: GENE_CNV {\n', "    }\n    // The table of segments of a panel with a rules table is completed by\n    // GENE_CNV_JUNCTIONS (the junctions beside each segment) wherever the\n    // structural table is made. It is then published once, by that step,\n    // under the name it has always had; GENE_CNV's own copy is an\n    // intermediate. The condition is the one under which the subworkflow\n    // runs the completing step.\n    withName: GENE_CNV {\n"), ('        publishDir = [ path: { "${params.outdir}/t2t/gene_cnv" }, mode: \'copy\' ]\n', '        publishDir = [ path: { "${params.outdir}/t2t/gene_cnv" }, mode: \'copy\',\n                       saveAs: { fn ->\n                           (fn.endsWith(\'.gene_cnv_segments.tsv\')\n                                && params.panels[meta.panel]?.gene_cnv_rules\n                                && !params.skip_sv_calling\n                                && !params.skip_fusion_annotation) ? null : fn } ]\n    }\n    withName: GENE_CNV_JUNCTIONS {\n        publishDir = [ path: { "${params.outdir}/t2t/gene_cnv" }, mode: \'copy\', pattern: \'*.tsv\' ]\n')], 'conf/panels.config': [("                gene_cnv_rules  : '1e1110bf',\n", "                gene_cnv_rules  : 'fef7967e',\n")], 'subworkflows/local/t2t_track.nf': [("include { GENE_CNV             } from '../../modules/local/gene_cnv.nf'\ninclude { panelPath            } from './utils.nf'\n", "include { GENE_CNV             } from '../../modules/local/gene_cnv.nf'\ninclude { GENE_CNV_JUNCTIONS   } from '../../modules/local/gene_cnv_junctions.nf'\ninclude { panelPath            } from './utils.nf'\n"), ('\n            // Structural variants that touch a gene with the germline role\n', '\n            // Junction beside depth, for a panel whose block names a rules\n            // table for the gene-level step: every segment gains the\n            // junctions near its edges, and every deletion-like or\n            // duplication-like junction inside one panel region gains the\n            // depth between its ends. The completed table of segments is\n            // published by this step (conf/modules.config). Nothing is\n            // gated.\n            if (!params.skip_gene_cnv) {\n                GENE_CNV_JUNCTIONS(\n                    GENE_CNV.out.segments\n                        .filter { meta, _segments -> params.panels[meta.panel]?.gene_cnv_rules }\n                        .join(GENE_CNV.out.bins, by: 0)\n                        .join(JUNCTION_EVIDENCE.out.annotated, by: 0)\n                        .map { meta, segments, bins, junctions ->\n                            tuple(meta, segments, bins, junctions,\n                                  file(params.panels[meta.panel].gene_cnv_rules, checkIfExists: true))\n                        }\n                )\n            }\n\n            // Structural variants that touch a gene with the germline role\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "gene_cnv_junctions_v1", ".prejct.bak", EDITS))
