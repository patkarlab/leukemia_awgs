// Filter label for every row of the small-variant table, and two tables: all
// rows (none removed) and the PASS rows. The rules are rows of
// params.small_variant_filters; panel membership is one of the labels.

process LABEL_SMALL_VARIANTS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table), path(panel_bed)
    path  filters_table
    path  selection_table
    path  callers_table
    path  aliases
    path  excluded_loci

    output:
    tuple val(meta), path("${meta.id}.small_variants.all.tsv"),           emit: all
    tuple val(meta), path("${meta.id}.small_variants.pass.tsv"),          emit: pass
    tuple val(meta), path("${meta.id}.small_variants.filter_counts.tsv"), emit: counts
    path "versions.yml",                                                  emit: versions

    script:
    """
    set -euo pipefail

    label_small_variants.py \\
        --table           ${table} \\
        --filters-table   ${filters_table} \\
        --selection-table ${selection_table} \\
        --callers-table   ${callers_table} \\
        --panel-bed       ${panel_bed} \\
        --aliases         ${aliases} \\
        --excluded-loci   ${excluded_loci} \\
        --out-all         ${meta.id}.small_variants.all.tsv \\
        --out-pass        ${meta.id}.small_variants.pass.tsv \\
        --out-counts      ${meta.id}.small_variants.filter_counts.tsv

    if [ "\$(grep -vc '^#' ${table})" -ne "\$(grep -vc '^#' ${meta.id}.small_variants.all.tsv)" ]; then
        echo "ERROR: the row count of the all-rows table changed" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        label_small_variants.py: \$(label_small_variants.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.all.tsv ${meta.id}.small_variants.pass.tsv ${meta.id}.small_variants.filter_counts.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
