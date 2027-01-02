/*
 * COPY_STATE
 *
 * The copy state of the selected hypothesis, written into a table, for a
 * panel whose block names the table of columns (key copy_state_columns).
 * One process for every table that is read by position: it is included
 * under one name per table, and conf/modules.config gives each name the
 * parts the table takes, how the interval of a row is found, and where the
 * completed table is published.
 *
 *   <the table>   as it came, completed: it keeps its note lines, its rows
 *                 and every cell, and gains the columns of the table of
 *                 columns, with what the selected hypothesis of the copy
 *                 number fit holds at the interval of each row. Published
 *                 here, once, under the name it has always had; the copy of
 *                 the step that wrote it is then an intermediate.
 *
 * The step reads the four files of the sample's copy number result: the
 * record of the selection, the segments and the karyotype record of the
 * selected hypothesis, and the bins of the fit. A sample without a result
 * hands none, and every cell of the new columns reads "not assessed". When
 * the reader names another hypothesis in the sample sheet, the selection
 * runs again and this step with it; the step that wrote the table does not.
 *
 * It reads no alignment. Nothing is gated and no row is dropped: the reader
 * filters. Column names and every wording are rows of the table of columns.
 */
process COPY_STATE {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    // The table is staged into a folder: the output has its name.
    tuple val(meta), path(table, stageAs: 'table/*'), path(state, stageAs: 'state/*'), path(intervals, stageAs: 'intervals/*'), path(columns, stageAs: 'columns/*')
    path rules
    path sex_complement

    output:
    // The name of the table without the folder it was staged into. With the
    // folder, the name would be the staged link itself, and writing to it
    // would write into the table of the step before.
    tuple val(meta), path("${table.toString().tokenize('/').last()}"), emit: table
    path "versions.yml",                                                    emit: versions, topic: versions

    script:
    // Parts, and the columns that give the interval of a row: per table, in
    // conf/modules.config.
    def args          = task.ext.args ?: ''
    // A sample without a copy number result hands no file.
    def state_arg     = state ? "--state-files ${state}" : ''
    // A table read by position needs no file of intervals.
    def intervals_arg = intervals ? "--intervals ${intervals}" : ''
    // The completed table: a new file of this task, under the name of the
    // table (see the output block).
    def out           = table.toString().tokenize('/').last()
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_tables.py
    copy_state.py \\
        --sample         ${meta.id} \\
        --table          ${table} \\
        ${state_arg} \\
        --columns        ${columns} \\
        --rules          ${rules} \\
        --sex-complement ${sex_complement} \\
        ${intervals_arg} \\
        ${args} \\
        --out            ${out}

    # Test on the output
    check_table_cells.py --table ${out}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_state.py: \$(copy_state.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${table.toString().tokenize('/').last()}
    echo '"${task.process}": stub' > versions.yml
    """
}
