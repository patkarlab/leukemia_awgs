// Plain facts on every row of the small-variant table (panel membership,
// excluded locus, the highest figures among the callers, the germline-role
// gene list of the panel) and two tables: all rows (none removed; compressed
// and indexed by position) and the rows whose Filter reads PASS (plain).
// The Filter column (PASS, common, non-exonic) comes with the table and is
// carried unchanged; this step applies no rule and interprets nothing.

process LABEL_SMALL_VARIANTS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table), path(panel_bed), path(germline_genes)
    path  callers_table
    path  aliases
    path  excluded_loci

    output:
    tuple val(meta), path("${meta.id}.small_variants.all.tsv.gz"),        emit: all
    tuple val(meta), path("${meta.id}.small_variants.all.tsv.gz.tbi"),    emit: all_index
    tuple val(meta), path("${meta.id}.small_variants.pass.tsv"),          emit: pass
    tuple val(meta), path("${meta.id}.small_variants.filter_counts.tsv"), emit: counts
    path "versions.yml",                                                  emit: versions, topic: versions

    script:
    // Genes with the germline role of the panel design, when the panel block
    // names the table: a yes/no column, nothing else.
    def gene_list = germline_genes.name != 'NO_FILE' ? "--gene-list germline_role_gene=${germline_genes}" : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   filter_al_somatic_candidates.py panel_labels.py
    label_small_variants.py \\
        --table           ${table} \\
        --callers-table   ${callers_table} \\
        --panel-bed       ${panel_bed} \\
        --aliases         ${aliases} \\
        --excluded-loci   ${excluded_loci} \\
        ${gene_list} \\
        --out-all         ${meta.id}.small_variants.all.tsv \\
        --out-pass        ${meta.id}.small_variants.pass.tsv \\
        --out-counts      ${meta.id}.small_variants.filter_counts.tsv

    if [ "\$(grep -vc '^#' ${table})" -ne "\$(grep -vc '^#' ${meta.id}.small_variants.all.tsv)" ]; then
        echo "ERROR: the row count of the all-rows table changed" >&2
        exit 1
    fi

    # All rows: compressed, indexed by position (columns chrom and pos; the
    # note lines and the header line are skipped by the index).
    cols=\$(grep -v '^#' ${meta.id}.small_variants.all.tsv | head -1 | cut -f2,3 || true)
    if [ "\$cols" != "\$(printf 'chrom\\tpos')" ]; then
        echo "ERROR: columns 2 and 3 of the all-rows table are not chrom and pos" >&2
        exit 1
    fi
    skip=\$(( \$(grep -c '^#' ${meta.id}.small_variants.all.tsv || true) + 1 ))
    bgzip -f ${meta.id}.small_variants.all.tsv
    tabix -f -s 2 -b 3 -e 3 -S \$skip ${meta.id}.small_variants.all.tsv.gz

    # Test on the output: no empty cell in either table.
    check_table_cells.py --table ${meta.id}.small_variants.all.tsv.gz
    check_table_cells.py --table ${meta.id}.small_variants.pass.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        label_small_variants.py: \$(label_small_variants.py --version | awk '{print \$NF}')
        check_table_cells.py: \$(check_table_cells.py --version | awk '{print \$NF}')
        tabix: \$(tabix --version | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.all.tsv.gz ${meta.id}.small_variants.all.tsv.gz.tbi ${meta.id}.small_variants.pass.tsv ${meta.id}.small_variants.filter_counts.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
