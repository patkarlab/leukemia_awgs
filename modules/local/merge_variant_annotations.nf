// The annotated small-variant table: the callers' fields, VEP, ANNOVAR and
// CAVA of the same records merged into the columns of the targeted
// pipeline, followed by this pipeline's own columns
// (bin/merge_variant_annotations.py). One row per record, none removed; the
// step fails unless as many rows come out as records went in.
//
// Which column stands where is the column table; the names of ANNOVAR's
// columns, the prefixes and the words are rows of the rules table; the
// order of severity by which a consequence is chosen is the severity table.

process MERGE_VARIANT_ANNOTATIONS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(vep_vcf), path(vep_tbi), path(annovar), path(annovar_tables),
          path(cava_vcf), path(cava_tbi)
    path  callers_table
    path  sources_table
    path  rules
    path  severity
    path  columns

    output:
    tuple val(meta), path("${meta.id}.small_variants.annotated.tsv"), emit: table
    path "versions.yml",                                             emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    merge_variant_annotations.py \\
        --sample         ${meta.id} \\
        --vep-vcf        ${vep_vcf} \\
        --annovar        ${annovar} \\
        --annovar-tables ${annovar_tables} \\
        --cava-vcf       ${cava_vcf} \\
        --callers-table  ${callers_table} \\
        --sources-table  ${sources_table} \\
        --rules          ${rules} \\
        --severity       ${severity} \\
        --columns        ${columns} \\
        --out            ${meta.id}.small_variants.annotated.tsv

    n_in=\$(bcftools index -n ${vep_vcf})
    n_out=\$(grep -vc '^# ' ${meta.id}.small_variants.annotated.tsv || true)
    if [ "\$n_out" -ne "\$((n_in + 1))" ]; then
        echo "ERROR: \$n_in records went in, \$((n_out - 1)) rows came out" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        merge_variant_annotations.py: \$(merge_variant_annotations.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.annotated.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
