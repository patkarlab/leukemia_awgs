// One row per small variant that at least one caller calls, with every
// caller's own verdict and figures beside it (bin/union_small_variants.py).
// Nothing is filtered. Which verdicts mean "not a variant" is read per caller
// from params.small_variant_callers.
//
// `calls` is a list of caller=file arguments built by the subworkflow; the
// files themselves arrive in `vcfs`.

process UNION_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), val(calls), path(vcfs)
    path  callers_table
    path  fasta
    path  fai

    output:
    tuple val(meta), path("${meta.id}.small_variant_union.vcf.gz"),
                     path("${meta.id}.small_variant_union.vcf.gz.tbi"), emit: vcf
    tuple val(meta), path("${meta.id}.small_variant_union.counts.tsv"), emit: counts
    path "versions.yml",                                                emit: versions, topic: versions

    script:
    def args = calls.collect { "--caller '${it}'" }.join(' ')
    """
    set -euo pipefail

    union_small_variants.py \\
        --sample        ${meta.id} \\
        ${args} \\
        --callers-table ${callers_table} \\
        --fasta         ${fasta} \\
        --out-vcf       ${meta.id}.small_variant_union.vcf \\
        --out-counts    ${meta.id}.small_variant_union.counts.tsv

    bgzip -f ${meta.id}.small_variant_union.vcf
    tabix -p vcf -f ${meta.id}.small_variant_union.vcf.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        union_small_variants.py: \$(union_small_variants.py --version | awk '{print \$NF}')
        bcftools: \$( { bcftools --version || true; } | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    echo | gzip > ${meta.id}.small_variant_union.vcf.gz
    touch ${meta.id}.small_variant_union.vcf.gz.tbi
    touch ${meta.id}.small_variant_union.counts.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
