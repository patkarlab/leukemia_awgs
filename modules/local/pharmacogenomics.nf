// Pharmacogenomics table of a sample, for a panel whose block names
// pgx_entries, while params.pharmacogenomics is true.
//
// The specification is section 8 (run acceptance) and section 9 of the
// panel bundle's sequencing procedure and its pharmacogenomics module review;
// every value that belongs to a gene is in an asset table.
//
//   0. sample_sex.py: the sex of the sample, from the sample sheet where it
//      gives one, otherwise from depth on the T2T alignment (reads per base
//      of the X and of the Y chromosome against the autosomes). An entry on
//      the X chromosome outside the pseudo-autosomal regions is present once
//      in a sample with one X: its gate is single_x_min_depth of the rules
//      table and its genotype is written as one allele (hemizygous).
//   1. run-acceptance depth, as section 8 has it: mean depth over the panel's
//      pharmacogenomic sub-panel and over each entry's gene interval on the
//      T2T alignment (samtools bedcov). The same gene measure on the hg38
//      alignment, on which the calls are made, is shown beside it and gates
//      nothing: where that reference holds alternate contigs of a region,
//      its reads do not lie on the chromosome.
//   2. pgx_prepare_calls.py: the engine's call file. A defining position is
//      a variant (phased call file of the main run), reference (a block of
//      the reference-call run's gVCF at or above the depth gate) or a no
//      call. The engine's option that reads missing positions as reference
//      is never used.
//   3. the engine (PharmCAT, a pinned image; its facts come from
//      PGX_ENGINE_FACTS) on that file
//   4. pgx_table.py: one row per entry and per pending allele class; every
//      row reads "pending validation" until samples of known genotype are run
//   5. tests on the output: no empty cell; no retired allele name
//
// The sample is a tumour with no matched normal; every row says so.

process PHARMACOGENOMICS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai), path(t2t_bam), path(t2t_bai), path(calls), path(gvcf),
          path(entries_table), path(genes_t2t_bed), path(subpanel_t2t_bed), path(genes_hg38_bed),
          path(engine_positions), path(engine_version), path(engine_definitions), val(sheet_sex)
    path  rules_table
    path  overrides_table
    path  pairs_table
    path  pending_table
    path  retired_table
    path  sex_rules_table

    output:
    tuple val(meta), path("${meta.id}.pharmacogenomics.tsv"),           emit: table
    tuple val(meta), path("${meta.id}.sample_sex.tsv"),                 emit: sex
    tuple val(meta), path("${meta.id}.pgx_positions.tsv"),              emit: positions
    tuple val(meta), path("${meta.id}.pgx_phase_pairs.tsv"),            emit: pairs
    tuple val(meta), path("${meta.id}.pgx_engine"),                     emit: engine
    tuple val(meta), path("${meta.id}.pgx_calls.vcf.gz"),
                     path("${meta.id}.pgx_calls.vcf.gz.tbi"),           emit: engine_input
    tuple val(meta), path("${meta.id}.pgx_gene_depth.tsv"),
                     path("${meta.id}.pgx_subpanel_depth.tsv"),
                     path("${meta.id}.pgx_gene_depth_calls.tsv"),       emit: depth
    path "versions.yml",                                                emit: versions

    script:
    // calls: the phased call file with its index (the unphased one when the
    // caller wrote no phased file); gvcf: the gVCF with its index
    def calls_vcf = (calls instanceof List ? calls : [calls]).find { it.name.endsWith('.vcf.gz') }
    def gvcf_file = (gvcf  instanceof List ? gvcf  : [gvcf]).find  { it.name.endsWith('.gvcf.gz') }
    """
    set -euo pipefail
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   sex_table.py
    mkdir -p ${meta.id}.pgx_engine
    found=\$(awk '{print \$NF}' ${engine_version} | head -1)

    # 0. Sex: the sample sheet where it gives one, otherwise depth (T2T alignment)
    samtools idxstats ${t2t_bam} > ${meta.id}.t2t_idxstats.tsv
    sample_sex.py \\
        --sample      ${meta.id} \\
        --sheet-sex   "${sheet_sex}" \\
        --idxstats    ${meta.id}.t2t_idxstats.tsv \\
        --measured-on "T2T alignment" \\
        --rules-table ${sex_rules_table} \\
        --out         ${meta.id}.sample_sex.tsv

    # 1. Depth: run acceptance on the T2T alignment; the call alignment beside it
    samtools bedcov ${genes_t2t_bed}    ${t2t_bam} > ${meta.id}.pgx_gene_depth.tsv
    samtools bedcov ${subpanel_t2t_bed} ${t2t_bam} > ${meta.id}.pgx_subpanel_depth.tsv
    samtools bedcov ${genes_hg38_bed}   ${bam}     > ${meta.id}.pgx_gene_depth_calls.tsv

    # 2. The engine's call file
    pgx_prepare_calls.py \\
        --positions-vcf ${engine_positions} \\
        --phased-vcf    ${calls_vcf} \\
        --gvcf          ${gvcf_file} \\
        --entries-table ${entries_table} \\
        --rules-table   ${rules_table} \\
        --pairs-table   ${pairs_table} \\
        --sex-table     ${meta.id}.sample_sex.tsv \\
        --sample        ${meta.id} \\
        --out-vcf       ${meta.id}.pgx_calls.vcf \\
        --out-positions ${meta.id}.pgx_positions.tsv \\
        --out-pairs     ${meta.id}.pgx_phase_pairs.tsv
    bgzip -f ${meta.id}.pgx_calls.vcf
    tabix -f -p vcf ${meta.id}.pgx_calls.vcf.gz

    # 3. The engine. Missing positions stay missing (no -0 / --missing-to-ref).
    docker run --rm --user \$(id -u):\$(id -g) -v \$(pwd):/work -w /work \\
        ${params.pharmcat_image} \\
        pharmcat_pipeline ${meta.id}.pgx_calls.vcf.gz -o ${meta.id}.pgx_engine -reporterJson \\
        > ${meta.id}.pgx_engine/engine.log 2>&1 || { tail -20 ${meta.id}.pgx_engine/engine.log >&2; exit 1; }
    n_report=\$(ls ${meta.id}.pgx_engine/*.report.json 2>/dev/null | wc -l)
    if [ "\$n_report" -ne 1 ]; then
        echo "ERROR: expected one engine report, found \$n_report" >&2
        tail -20 ${meta.id}.pgx_engine/engine.log >&2
        exit 1
    fi
    cp ${engine_version} ${engine_definitions} ${meta.id}.pgx_engine/

    # 4. The table
    pgx_table.py \\
        --sample          ${meta.id} \\
        --entries-table   ${entries_table} \\
        --overrides-table ${overrides_table} \\
        --rules-table     ${rules_table} \\
        --pending-table   ${pending_table} \\
        --positions       ${meta.id}.pgx_positions.tsv \\
        --pairs           ${meta.id}.pgx_phase_pairs.tsv \\
        --sex-table       ${meta.id}.sample_sex.tsv \\
        --gene-depth      ${meta.id}.pgx_gene_depth.tsv \\
        --subpanel-depth  ${meta.id}.pgx_subpanel_depth.tsv \\
        --call-gene-depth ${meta.id}.pgx_gene_depth_calls.tsv \\
        --depth-source    "T2T alignment over the panel's T2T intervals (run acceptance)" \\
        --call-depth-source "hg38 alignment, on which the calls are made" \\
        --engine-report   ${meta.id}.pgx_engine/*.report.json \\
        --engine-version  "\$found" \\
        --definitions     ${engine_definitions} \\
        --out             ${meta.id}.pharmacogenomics.tsv

    # 5. Tests on the output
    check_table_cells.py --table ${meta.id}.pharmacogenomics.tsv
    check_table_cells.py --table ${meta.id}.sample_sex.tsv
    check_retired_names.py --table ${meta.id}.pharmacogenomics.tsv --retired ${retired_table} \\
        --entry-column entry --columns diplotype,phenotype,allele_function,phase_statement,engine_notes

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pharmcat: \$found
        pharmcat_image: ${params.pharmcat_image}
        pgx_prepare_calls.py: \$(pgx_prepare_calls.py --version | awk '{print \$NF}')
        pgx_table.py: \$(pgx_table.py --version | awk '{print \$NF}')
        sample_sex.py: \$(sample_sex.py --version | awk '{print \$NF}')
        samtools: \$(samtools --version | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}.pgx_engine
    touch ${meta.id}.pharmacogenomics.tsv ${meta.id}.pgx_positions.tsv ${meta.id}.pgx_phase_pairs.tsv
    touch ${meta.id}.sample_sex.tsv
    touch ${meta.id}.pgx_gene_depth.tsv ${meta.id}.pgx_subpanel_depth.tsv ${meta.id}.pgx_gene_depth_calls.tsv
    touch ${meta.id}.pgx_calls.vcf.gz ${meta.id}.pgx_calls.vcf.gz.tbi
    echo '"${task.process}": stub' > versions.yml
    """
}
