/*
 * GENE_CNV_RUN
 *
 * The readings of a run, side by side, for a panel whose block names a
 * rules table (key gene_cnv_rules). GENE_CNV reads a sample against the
 * other samples of its run; each sample's table of regions said what that
 * sample reads and nothing of what the others read at the same region.
 *
 *   <id>.gene_cnv.tsv   the table of regions of GENE_CNV, completed: every
 *                       row gains the call, level and copies of the region
 *                       in each run-mate's own table, the spread of the
 *                       levels in the run, whether every sample of the run
 *                       has the call of the row, and whether the row is a
 *                       candidate artefact by the rule the bins step of
 *                       the copy number fit uses; and the number of
 *                       segments of the region that are in the default
 *                       view of the sample's table of segments, so that
 *                       a change of part of a region shows on a row that
 *                       reads no change. Published here, once,
 *                       under the name it has always had; GENE_CNV's own
 *                       copy is then an intermediate. For a panel that
 *                       also names copy_state_columns the table is
 *                       completed once more and published by that step
 *                       (COPY_STATE_GENE_CNV); this copy is then an
 *                       intermediate too.
 *
 * The step is handed the tables of every sample of the run and finds the
 * sample's own among them, and the sample's table of segments as a later
 * step takes it (with the junctions, where that step ran). It reads no
 * alignment. Nothing is gated and no
 * row is dropped: the reader filters. Every limit and wording is a row of
 * the rules table.
 */
process GENE_CNV_RUN {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'

    input:
    // The tables are staged into folders: the output has the name one of
    // them was published under before this process existed.
    tuple val(meta), path(regions, stageAs: 'run/*'), path(not_read, stageAs: 'run_not_read/*'), path(rules, stageAs: 'rules/*'), path(segments, stageAs: 'segments/*')

    output:
    tuple val(meta), path("${meta.id}.gene_cnv.tsv"), emit: genes
    path "versions.yml",                              emit: versions, topic: versions

    script:
    // A run in which no sample has a region that cannot be read hands no
    // such table.
    def not_read_arg = not_read ? "--not-read ${not_read}" : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   gene_cnv_describe.py copy_number_tables.py sex_table.py
    gene_cnv_run.py \\
        --sample      ${meta.id} \\
        --regions     ${regions} \\
        ${not_read_arg} \\
        --segments    ${segments} \\
        --rules-table ${rules} \\
        --out         ${meta.id}.gene_cnv.tsv

    # Test on the output
    check_table_cells.py --table ${meta.id}.gene_cnv.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        gene_cnv_run.py: \$(gene_cnv_run.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.gene_cnv.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
