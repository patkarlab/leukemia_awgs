process MERGE_TRANSLOCATIONS {
    tag "$meta.id"
    label 'process_low'
    conda params.conda_awgs_sv

    publishDir "${params.outdir}/t2t/calls/leukemia_annotated", mode: 'copy', overwrite: true, pattern: "*.translocations.tsv"

    input:
    // The last value says whether the merged rows keep every column of the
    // annotated table. The workflow hands it in from the panel block: a
    // script that reads the panel block itself makes the whole block part
    // of the cache key of the task.
    // The last file: the table of the columns for each caller's own
    // orientation, whose cells are turned with a row (the placeholder for
    // a panel that names none).
    tuple val(meta), path(annotated), val(complete_rows), path(orientation_columns, stageAs: 'orientation_columns/*')
    // The anchor table: its column dispersed_breakpoints says which anchors
    // are collapsed on the partner side.
    path anchors

    output:
    tuple val(meta), path("*.translocations.tsv"), emit: translocations
    path "versions.yml",                            emit: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    // Complete rows only for a panel whose block sets
    // event_merge_complete_rows = true; every other panel gets the rows it
    // always got (the named columns filled, every other column empty).
    def complete = complete_rows ? '--complete-rows' : ''
    // caller_orientation_columns_v1: only for a panel whose block names the
    // table.
    def orientation_arg = orientation_columns.toString().tokenize('/').last() != 'NO_FILE' ?
        "--orientation-columns ${orientation_columns}" : ''
    """
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   annotate_al_fusions.py panel_labels.py
    merge_translocations.py \\
        --input    ${annotated} \\
        --outdir   . \\
        --max-dist ${params.tra_max_dist} \\
        --event-max-spread ${params.tra_event_max_spread} \\
        --anchors ${anchors} ${complete} ${orientation_arg}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version 2>&1 | sed 's/Python //')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.translocations.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
