// VEP on the records of the small-variant path, with the options of the
// targeted pipeline (patkarlab/nf-core-tspipe, bin/annotate.py at commit
// 1199a60):
//
//     --flag_pick --everything --hgvs --hgvsg --symbol --canonical --mane_select
//
// Every transcript consequence of a record is written (--flag_pick, not
// --pick); which one a row reports is chosen afterwards, as the targeted
// pipeline chooses it (bin/merge_variant_annotations.py).
//
// What this step adds to those options, and why:
//   --cache_version, --merged   the cache on the server is VEP 113's merged
//                               cache (Ensembl and RefSeq transcripts);
//   --transcript_filter         params.vep_transcript_filter keeps the
//                               Ensembl transcripts, which is what the
//                               targeted pipeline's cache holds. Without
//                               it VEP's own pick falls on a RefSeq
//                               transcript for part of the records, and
//                               the choice among equals would differ;
//   --use_given_ref             the merged cache makes VEP read the
//                               reference allele from the transcript;
//                               this keeps the allele of the record, as
//                               with the targeted pipeline's cache;
//   --compress_output, --no_stats, --buffer_size, --no_progress
//                               form of the output and of the run only.
//
// Before VEP, join_variant_sources.py joins the population frequencies and
// ClinVar by exact allele, after its self-test on records sampled from
// each source; the task fails unless every sampled record returns its own
// values. Those columns stay this pipeline's own.
//
// The reference files are reached through the /goast bind, not staged.

include { panelValue } from '../../subworkflows/local/utils.nf'

process VEP_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(vcf), path(tbi), path(panel_bed)
    path  sources_table

    output:
    tuple val(meta), path("${meta.id}.small_variants.vep.vcf.gz"),
                     path("${meta.id}.small_variants.vep.vcf.gz.tbi"), emit: vcf
    tuple val(meta), path("${meta.id}.variant_source_selftest.tsv"),   emit: selftest
    path "versions.yml",                                               emit: versions, topic: versions

    script:
    // With -profile images the step runs in an image that holds the tool (task.container); without, it starts the tool's image itself.
    def tool = task.container ? params.image_tool : "docker run --rm --user \$(id -u):\$(id -g) -v ${params.root_mount}:${params.root_mount} -v \$(pwd):/work -v ${params.vep_cache_dir}:/opt/vep/.vep -w /work ${params.vep_image}"
    def cache = task.container ? params.vep_cache_dir : '/opt/vep/.vep'
    // A source whose file is an extract over the regions of a panel has a
    // file of its own for another panel: a variant outside the extract would
    // read as absent from the source.
    def sources = (params.variant_source_files + (panelValue(meta, 'variant_source_files') ?: [:])).collect { name, f -> "--source '${name}=${f}'" }.join(' ')
    """
    set -euo pipefail

    join_variant_sources.py \\
        --in-vcf           ${vcf} \\
        --out-vcf          ${meta.id}.joined.vcf.gz \\
        --sources-table    ${sources_table} \\
        ${sources} \\
        --selftest         ${params.variant_source_selftest_n} \\
        --selftest-regions ${panel_bed} \\
        --selftest-report  ${meta.id}.variant_source_selftest.tsv

    ${tool} \\
        vep \\
            --input_file  ${meta.id}.joined.vcf.gz \\
            --output_file ${meta.id}.small_variants.vep.vcf.gz \\
            --vcf --compress_output bgzip --no_stats \\
            --offline --cache --dir_cache ${cache} \\
            --cache_version ${params.vep_cache_version} --merged \\
            --transcript_filter "${params.vep_transcript_filter}" \\
            --assembly ${params.vep_assembly} \\
            --fasta ${params.hg38_fasta} --use_given_ref \\
            --fork ${params.vep_threads} --buffer_size 10000 \\
            --no_progress --force_overwrite \\
            --flag_pick --everything --hgvs --hgvsg --symbol --canonical --mane_select
    tabix -p vcf -f ${meta.id}.small_variants.vep.vcf.gz

    n_in=\$(bcftools index -n ${vcf})
    n_out=\$(bcftools index -n ${meta.id}.small_variants.vep.vcf.gz)
    if [ "\$n_out" -ne "\$n_in" ]; then
        echo "ERROR: \$n_in records went in, \$n_out came out of VEP" >&2
        exit 1
    fi
    rm -f ${meta.id}.joined.vcf.gz ${meta.id}.joined.vcf.gz.tbi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        join_variant_sources.py: \$(join_variant_sources.py --version | awk '{print \$NF}')
        vep: \$(${tool} vep --help 2>/dev/null | awk '\$1 == "ensembl-vep" {print \$3}')
        vep_image: ${params.vep_image}
        vep_transcript_filter: "${params.vep_transcript_filter}"
    END_VERSIONS
    """

    stub:
    """
    echo | gzip > ${meta.id}.small_variants.vep.vcf.gz
    touch ${meta.id}.small_variants.vep.vcf.gz.tbi ${meta.id}.variant_source_selftest.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
