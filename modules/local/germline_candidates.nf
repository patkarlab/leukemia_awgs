// Germline candidates of a tumour sample: the rows of the all-rows
// small-variant table in genes with the germline role of the panel design
// that the germline caller calls, with zygosity and, from the caller's
// phased call file, phase set and haplotype. No row is dropped; the Filter
// label and every annotation column are kept. The sample has no matched
// normal: every row carries the statement of params.germline_candidate_rules
// and nothing here proves an origin.
//
// Runs only for a panel whose block names germline_genes and while
// params.germline_disclosure is true (the laboratory's consent policy).

process GERMLINE_CANDIDATES {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table), path(phased), path(genes_table)
    path  rules_table
    path  callers_table
    path  fasta
    path  fai

    output:
    tuple val(meta), path("${meta.id}.germline_candidates.tsv"),        emit: table
    tuple val(meta), path("${meta.id}.germline_candidates.counts.tsv"), emit: counts
    path "versions.yml",                                                emit: versions, topic: versions

    script:
    // phased: the phased call file with its index, or the placeholder
    def files      = phased instanceof List ? phased : [phased]
    def phased_vcf = files.find { it.name.endsWith('.vcf.gz') }
    def phase_args = phased_vcf ? "--phased-vcf ${phased_vcf} --fasta ${fasta}" : ''
    """
    set -euo pipefail

    germline_candidates.py \\
        --table         ${table} \\
        --rules-table   ${rules_table} \\
        --genes-table   ${genes_table} \\
        --callers-table ${callers_table} \\
        ${phase_args} \\
        --out           ${meta.id}.germline_candidates.tsv \\
        --out-counts    ${meta.id}.germline_candidates.counts.tsv

    # Test on the output: no empty cell (the statement is a cell of every row).
    check_table_cells.py --table ${meta.id}.germline_candidates.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        germline_candidates.py: \$(germline_candidates.py --version | awk '{print \$NF}')
        bcftools: \$(bcftools --version | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.germline_candidates.tsv ${meta.id}.germline_candidates.counts.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
