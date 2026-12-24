// The copy state of the selected hypothesis in the tables that are read by
// position, for the samples of a panel whose block names copy_state_columns.
//
//   COPY_STATE_PHARMACOGENOMICS   the pharmacogenomic table, by the interval
//                                 of each entry on the reference of the
//                                 copy number section
//   COPY_STATE_GERMLINE_CANDIDATES
//                                 the table of germline candidates, by the
//                                 position of each variant; with the allele
//                                 fractions that a heterozygous variant is
//                                 expected to show under the state
//   COPY_STATE_GENE_CNV           the gene-level table of regions, by the
//                                 interval of each region on the reference
//                                 of the copy number section; with the mean
//                                 copies the hypothesis expects there, the
//                                 mean copies the depth of the region gives,
//                                 and the difference. Only for a panel that
//                                 also names gene_cnv_rules: the columns of
//                                 the level come with that key.
//
// One process (COPY_STATE), included once per table. Each completes a table
// that another step wrote and publishes it under the name it has always
// had; conf/modules.config stops the step that wrote it from publishing its
// own copy for such a panel.
//
// A table is completed whether or not the sample has a copy number result:
// without one the new columns read "not assessed". The step that wrote a
// table does not read the selection, so a changed choice of hypothesis runs
// the selection and these steps again and leaves that step as it is.

include { COPY_STATE as COPY_STATE_PHARMACOGENOMICS } from '../../modules/local/copy_state.nf'
include { COPY_STATE as COPY_STATE_GERMLINE_CANDIDATES } from '../../modules/local/copy_state.nf'
include { COPY_STATE as COPY_STATE_GENE_CNV } from '../../modules/local/copy_state.nf'
include { panelPath                                 } from './utils.nf'

workflow COPY_STATE_TABLES {

    take:
    pgx_table           // meta, the pharmacogenomic table
    germline_table      // meta, the table of germline candidates
    gene_table          // meta, the gene-level table of regions
    selected            // meta, the one-row record of the selection
    selected_tables     // meta, segments, arms of the selected hypothesis
    selected_karyotype  // meta, its karyotype record
    bins                // meta, the bins of the fit

    main:
    rules      = file(params.copy_number_rules,        checkIfExists: true)
    complement = file(params.karyotype_sex_complement, checkIfExists: true)
    no_file    = []

    // The four files of a sample's copy number result, by sample.
    state = selected
        .join(selected_tables,    by: 0)
        .join(selected_karyotype, by: 0)
        .join(bins,               by: 0)
        .map { meta, record, segments, _arms, karyotype, bin_table ->
            tuple(meta.id, [record, segments, karyotype, bin_table])
        }

    // A table with the files of its sample, or with none. `intervals_key`
    // names the BED file of the panel block that holds the interval of each
    // label of the table; a table read by position has none.
    def with_state = { tables, intervals_key ->
        tables
            .filter { meta, _table -> params.panels[meta.panel]?.copy_state_columns }
            .map { meta, table -> tuple(meta.id, meta, table) }
            .join(state, by: 0, remainder: true)
            .filter { row -> row[1] != null }
            .map { row ->
                def meta = row[1]
                tuple(meta, row[2], row.size() > 3 && row[3] ? row[3] : no_file,
                      intervals_key ? file(panelPath(meta, intervals_key), checkIfExists: true) : no_file,
                      file(params.panels[meta.panel].copy_state_columns, checkIfExists: true))
            }
    }

    // Called with .call(): the linter reads a closure called by its name as a
    // function that is not defined.
    COPY_STATE_PHARMACOGENOMICS(with_state.call(pgx_table, 'pgx_genes_hg38'), rules, complement)
    COPY_STATE_GERMLINE_CANDIDATES(with_state.call(germline_table, null), rules, complement)
    // The gene-level table is on the other reference: a region is found by
    // its label in the panel's intervals on the reference of the copy number
    // section. A region that reference does not hold is not assessed.
    COPY_STATE_GENE_CNV(
        with_state.call(gene_table.filter { meta, _table -> params.panels[meta.panel]?.gene_cnv_rules }, 'hg38'),
        rules, complement)

    emit:
    pharmacogenomics    = COPY_STATE_PHARMACOGENOMICS.out.table      // meta, the completed pharmacogenomic table
    germline_candidates = COPY_STATE_GERMLINE_CANDIDATES.out.table   // meta, the completed table of germline candidates
    gene_cnv            = COPY_STATE_GENE_CNV.out.table              // meta, the completed gene-level table of regions
}
