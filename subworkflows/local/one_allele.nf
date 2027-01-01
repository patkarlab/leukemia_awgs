/*
 * The stretches with one allele of every sample whose panel has the copy number fit (modules/local/one_allele.nf). Three things of
 * the run stand beside a stretch: the genes of the panel, those of them the panel marks for such a stretch (params.one_allele_genes;
 * for a panel without a table there the column says "not assessed"), and the clinical table of the small variants.
 *
 * params.one_allele_normals names the table of the same stretches in the normals (bin/one_allele.py normals). It lies beside the files of
 * the normals, not here. null: the table says "not assessed" there.
 */
include { ONE_ALLELE_SITES     } from '../../modules/local/one_allele.nf'
include { ONE_ALLELE_STRETCHES } from '../../modules/local/one_allele.nf'
include { panelPath            } from './utils.nf'
include { checkedTable         } from './utils.nf'

workflow ONE_ALLELE {

    take:
    hg38_bam_bai     // meta, the GRCh38 alignment, its index
    fine_bins        // meta, the depth in bins of 100 kb
    bins_record      // meta, the record of the counting step of the copy number: how many X chromosomes
    selected         // meta, the record of the chosen hypothesis: share of tumour cells, ploidy
    karyotype        // meta, its karyotype record: the names of its changes
    small_variants   // meta, the clinical table; empty in a run without it

    main:
    rules      = file(params.one_allele_rules,           checkIfExists: true)
    refs_table = file(params.one_allele_reference_files, checkIfExists: true)
    no_file    = file("${projectDir}/assets/NO_FILE",    checkIfExists: true)
    normals    = checkedTable(params.one_allele_normals, params.one_allele_normals_md5, 'The table of the stretches of the normals')

    ONE_ALLELE_SITES(
        hg38_bam_bai.filter { meta, _bam, _bai -> params.panels[meta.panel]?.copy_number_fit },
        rules, refs_table
    )
    // The variants join as a remainder: a sample without the table is read all the same.
    ONE_ALLELE_STRETCHES(
        ONE_ALLELE_SITES.out.counts
            .join(fine_bins,   by: 0)
            .join(bins_record, by: 0)
            .join(selected,    by: 0)
            .join(karyotype,   by: 0)
            .join(small_variants, by: 0, remainder: true)
            .filter { row -> row[1] != null }
            .map { meta, counts, fine, record, chosen, names, variants ->
                def marked = params.one_allele_genes?.get(meta.panel.toString())
                tuple(meta, counts, fine, record, chosen, names, variants ?: no_file, file(panelPath(meta, 'hg38_genes'), checkIfExists: true),
                      checkedTable(marked?.table, marked?.md5, 'The table of the marked genes of ' + meta.panel)) },
        rules, refs_table, normals
    )

    emit:
    table  = ONE_ALLELE_STRETCHES.out.table    // meta, one row for each stretch
    record = ONE_ALLELE_STRETCHES.out.record
}
