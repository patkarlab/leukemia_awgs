// One row for every pharmacogenomic entry of the panel, with and without a
// finding: its state, its result and what it means (bin/pgx_entries.py).
//
// Entries of the star-allele engine keep the words of the table of
// PHARMACOGENOMICS; nothing is called again for them. The report of the engine is
// read for its own answer at one position, where it names no star allele. The entries whose variants
// are single bases are read at their named positions (params.pgx_named_positions)
// from the main call file, with the depth gates, the caller verdict and the copies
// of that step, and where that has no call from the counted bases of the alignment
// (params.pgx_entry_rules); every row names its source. Which allele carries the reported
// effect stands in that table, from the source it names.

process PGX_ENTRIES {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table), path(engine), path(sex_table), path(calls), path(bam), path(bai), path(entries_table)
    path  rules_table
    path  entry_rules
    path  pending_table
    path  corrections
    path  named_positions
    path  drug_groups
    path  implications
    path  words

    output:
    tuple val(meta), path("${meta.id}.pgx_entries.tsv"),         emit: entries
    tuple val(meta), path("${meta.id}.pgx_named_positions.tsv"), emit: positions
    path "versions.yml",                                         emit: versions, topic: versions

    script:
    def calls_vcf = (calls instanceof List ? calls : [calls]).find { it.name.endsWith('.vcf.gz') }
    """
    set -euo pipefail
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   pgx_prepare_calls.py sex_table.py
    pgx_entries.py \\
        --sample          ${meta.id} \\
        --table           ${table} \\
        --engine-report   ${engine}/*.report.json \\
        --entries-table   ${entries_table} \\
        --corrections     ${corrections} \\
        --named-positions ${named_positions} \\
        --drug-groups     ${drug_groups} \\
        --implications    ${implications} \\
        --pending-table   ${pending_table} \\
        --rules-table     ${rules_table} \\
        --entry-rules     ${entry_rules} \\
        --words           ${words} \\
        --sex-table       ${sex_table} \\
        --phased-vcf      ${calls_vcf} \\
        --bam             ${bam} \\
        --out             ${meta.id}.pgx_entries.tsv \\
        --out-positions   ${meta.id}.pgx_named_positions.tsv
    check_table_cells.py --table ${meta.id}.pgx_entries.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pgx_entries.py: \$(pgx_entries.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.pgx_entries.tsv ${meta.id}.pgx_named_positions.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
