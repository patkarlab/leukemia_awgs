// Depth facts for the allele classes of the pending table that are marked
// for them, for the samples of a panel whose block names the wording table
// of the step (key pgx_depth_facts_columns).
//
// The step puts side by side what other steps measured at the interval of
// an entry: the depth tables of the pharmacogenomic step, the gene-level
// table of regions and its table of segments, the structural table with the
// table of depth beside junctions, and the copy state that the
// pharmacogenomic table carries. It completes the pharmacogenomic table by
// one column and writes the table of depth facts.
//
// A sample is read beside the other samples of its run on the same panel
// and with the same targets: the pool the gene-level step draws its
// reference from. The lists are put in the order of their file names, so
// that a resumed run finds the same task. A sample without one of the
// optional tables is handed none for it.

include { PGX_DEPTH_FACTS } from '../../modules/local/pgx_depth_facts.nf'
include { panelPath       } from './utils.nf'

workflow PGX_DEPTH {

    take:
    pgx_table        // meta, the pharmacogenomic table as it stands
    depth            // meta, depth per entry, depth of the sub-panel, depth per entry on the alignment of the calls
    gene_table       // meta, the gene-level table of regions
    segments         // meta, the table of segments of the gene-level step
    junctions        // meta, the structural table
    junction_depth   // meta, the table of depth beside junctions
    alignment        // meta, the alignment of the structural table, its index
    sequencer_files  // meta, the folder of the sequencer's files (or one file)

    main:
    no_file = []
    by_name = { a, b -> a.name <=> b.name }

    samples = pgx_table
        .filter { meta, _table -> params.panels[meta.panel]?.pgx_depth_facts_columns }

    // The depth tables of every sample of a pool.
    pool = depth
        .filter { meta, _gene, _subpanel, _calls -> params.panels[meta.panel]?.pgx_depth_facts_columns }
        .map { meta, gene, subpanel, calls ->
            tuple("${meta.panel}|${meta.enrichment.targets}".toString(), gene, subpanel, calls)
        }
        .groupTuple(by: 0)
        .map { key, gene, subpanel, calls ->
            tuple(key, gene.toSorted(by_name), subpanel.toSorted(by_name), calls.toSorted(by_name))
        }

    // Called with .call(): the linter reads a closure called by its name as a
    // function that is not defined.
    def by_id = { channel -> channel.map { meta, table -> tuple(meta.id, table) } }

    PGX_DEPTH_FACTS(
        samples
            .map { meta, table -> tuple(meta.id, meta, table) }
            .join(by_id.call(gene_table),     by: 0, remainder: true)
            .join(by_id.call(segments),       by: 0, remainder: true)
            .join(by_id.call(junctions),      by: 0, remainder: true)
            .join(by_id.call(junction_depth), by: 0, remainder: true)
            .join(alignment.map { meta, bam, bai -> tuple(meta.id, [bam, bai]) }, by: 0, remainder: true)
            .join(by_id.call(sequencer_files), by: 0, remainder: true)
            .filter { row -> row[1] != null }
            .map { row ->
                def meta = row[1]
                tuple("${meta.panel}|${meta.enrichment.targets}".toString(), meta, row[2],
                      row[3] ?: no_file, row[4] ?: no_file, row[5] ?: no_file, row[6] ?: no_file,
                      row[7] ? row[7][0] : no_file, row[7] ? row[7][1] : no_file, row[8] ?: no_file)
            }
            .combine(pool, by: 0)
            .map { _key, meta, table, gene, segs, juncs, junc_depth, bam, bai, reads, run_gene, run_subpanel, run_calls ->
                tuple(meta, table, run_gene, run_subpanel, run_calls, gene, segs, juncs, junc_depth,
                      bam, bai, reads,
                      // without rules nothing is counted
                      file(params.panels[meta.panel].evidence_rules ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                      file(panelPath(meta, 'pgx_genes_t2t'), checkIfExists: true),
                      file(params.panels[meta.panel].pgx_depth_facts_columns, checkIfExists: true),
                      // a panel without a table of receptor loci hands none
                      params.panels[meta.panel].receptor_loci ? file(params.panels[meta.panel].receptor_loci, checkIfExists: true) : no_file,
                      params.panels[meta.panel].receptor_loci ? file(panelPath(meta, 'gene_model_t2t'), checkIfExists: true) : no_file)
            },
        file(params.pgx_pending_alleles, checkIfExists: true)
    )

    emit:
    table = PGX_DEPTH_FACTS.out.table   // meta, the completed pharmacogenomic table
    facts = PGX_DEPTH_FACTS.out.facts   // meta, the table of depth facts
    entries = PGX_DEPTH_FACTS.out.entries   // meta, the deletions of whole entries
}
