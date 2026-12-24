// Structural variants that touch a gene with the germline role of the panel
// design: the rows of the annotated structural-variant table with a breakend
// inside such a gene, or of a type named in params.germline_candidate_rules
// that spans one. Every column is kept and no row is dropped for its
// support. Tumour sample, no matched normal: every row carries the statement
// of the rules table.
//
// Runs only for a panel whose block names germline_genes and while
// params.germline_disclosure is true.

process GERMLINE_GENE_SV {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table), path(genes_table)
    path  rules_table

    output:
    tuple val(meta), path("${meta.id}.germline_gene_sv.tsv"), emit: table
    path "versions.yml",                                      emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    select_sv_by_genes.py \\
        --table       ${table} \\
        --genes-table ${genes_table} \\
        --rules-table ${rules_table} \\
        --out         ${meta.id}.germline_gene_sv.tsv

    check_table_cells.py --table ${meta.id}.germline_gene_sv.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        select_sv_by_genes.py: \$(select_sv_by_genes.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.germline_gene_sv.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
