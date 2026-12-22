// Annotation of every row of the small-variant union. No row is removed.
//
//   1. join_variant_sources.py  population frequencies and ClinVar by exact
//      allele, after a self-test on records sampled from each source; the
//      task fails unless every sampled record returns its own values
//   2. VEP: one consequence per variant, MANE Select first, HGVS c/p/g.
//      VEP's own frequency and clinical-significance lookups are not used
//   3. small_variant_table.py   the all-rows table, with the population
//      status, the highest population frequency and the selection label
//
// The reference files are reached through the /goast bind, not staged: each
// has a VERSION.tsv beside it that is read for the table header.

process ANNOTATE_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(union_vcf), path(union_tbi), path(panel_bed)
    path  sources_table
    path  filters_table

    output:
    tuple val(meta), path("${meta.id}.small_variants.all_rows.tsv"),          emit: table
    tuple val(meta), path("${meta.id}.small_variants.annotated.vcf.gz"),
                     path("${meta.id}.small_variants.annotated.vcf.gz.tbi"),  emit: vcf
    tuple val(meta), path("${meta.id}.variant_source_selftest.tsv"),          emit: selftest
    path "versions.yml",                                                      emit: versions

    script:
    def sources = params.variant_source_files.collect { name, f -> "--source '${name}=${f}'" }.join(' ')
    """
    set -euo pipefail

    join_variant_sources.py \\
        --in-vcf           ${union_vcf} \\
        --out-vcf          ${meta.id}.joined.vcf.gz \\
        --sources-table    ${sources_table} \\
        ${sources} \\
        --selftest         ${params.variant_source_selftest_n} \\
        --selftest-regions ${panel_bed} \\
        --selftest-report  ${meta.id}.variant_source_selftest.tsv

    docker run --rm \\
        --user \$(id -u):\$(id -g) \\
        -v /goast:/goast \\
        -v \$(pwd):/work \\
        -v ${params.vep_cache_dir}:/opt/vep/.vep \\
        -w /work \\
        ${params.vep_image} \\
        vep \\
            --input_file  ${meta.id}.joined.vcf.gz \\
            --output_file ${meta.id}.small_variants.annotated.vcf.gz \\
            --vcf --compress_output bgzip --no_stats \\
            --cache --dir_cache /opt/vep/.vep \\
            --cache_version ${params.vep_cache_version} \\
            --assembly ${params.vep_assembly} \\
            --merged --offline \\
            --fasta ${params.hg38_fasta} --use_given_ref \\
            --hgvs --hgvsg --symbol --mane --canonical --biotype --numbers \\
            --check_existing --af_1kg \\
            --pick --pick_order mane_select,mane_plus_clinical,canonical,rank,length \\
            --fork ${params.vep_threads} --buffer_size 10000 \\
            --no_progress --force_overwrite
    tabix -p vcf -f ${meta.id}.small_variants.annotated.vcf.gz

    small_variant_table.py \\
        --in-vcf          ${meta.id}.small_variants.annotated.vcf.gz \\
        --sources-table   ${sources_table} \\
        --filters-table   ${filters_table} \\
        --panel-bed       ${panel_bed} \\
        --sample          ${meta.id} \\
        --out             ${meta.id}.small_variants.all_rows.tsv

    n_in=\$(bcftools index -n ${union_vcf})
    n_out=\$(grep -vc '^#' ${meta.id}.small_variants.all_rows.tsv)
    if [ "\$n_out" -ne "\$((n_in + 1))" ]; then
        echo "ERROR: \$n_in rows went in, \$((n_out - 1)) came out" >&2
        exit 1
    fi
    rm -f ${meta.id}.joined.vcf.gz ${meta.id}.joined.vcf.gz.tbi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        join_variant_sources.py: \$(join_variant_sources.py --version | awk '{print \$NF}')
        small_variant_table.py: \$(small_variant_table.py --version | awk '{print \$NF}')
        vep: ${params.vep_image}
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.all_rows.tsv ${meta.id}.variant_source_selftest.tsv
    echo | gzip > ${meta.id}.small_variants.annotated.vcf.gz
    touch ${meta.id}.small_variants.annotated.vcf.gz.tbi
    echo '"${task.process}": stub' > versions.yml
    """
}
