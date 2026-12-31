process MERGE_TRANSLOCATIONS {
    tag "$meta.id"
    label 'process_low'
    conda params.conda_awgs_sv

    publishDir "${params.outdir}/t2t/calls/leukemia_annotated", mode: 'copy', overwrite: true, pattern: "*.translocations.tsv"

    input:
    // The value says whether the merged rows keep every column of the
    // annotated table. The workflow hands it in from the panel block: a
    // script that reads the panel block itself makes the whole block part
    // of the cache key of the task.
    // After it: the table of the columns for each caller's own
    // orientation, whose cells are turned with a row (the placeholder for
    // a panel that names none).
    // After it: the evidence rules of the panel, whose row
    // exchange_pairing_bp is the distance within which two junctions are
    // paired (the placeholder for a panel without rules, which keeps the
    // parameter tra_max_dist).
    // The anchor table of the panel: its column dispersed_breakpoints says
    // which anchors are collapsed on the partner side.
    tuple val(meta), path(annotated), val(complete_rows), path(orientation_columns, stageAs: 'orientation_columns/*'), path(rules, stageAs: 'evidence_rules/*'), path(anchors)

    output:
    tuple val(meta), path("*.translocations.tsv"), emit: translocations
    path "versions.yml",                            emit: versions, topic: versions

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
    // exchange_pairing_v1: a panel with evidence rules takes the pairing
    // distance from them; every other panel keeps the parameter.
    def pairing_arg = rules.toString().tokenize('/').last() != 'NO_FILE' ?
        "--rules ${rules}" : "--max-dist ${params.tra_max_dist}"
    """
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   annotate_al_fusions.py panel_labels.py evidence_rules.py
    #   known_places.py type_breakends_by_orientation.py
    merge_translocations.py \\
        --input    ${annotated} \\
        --outdir   . \\
        ${pairing_arg} \\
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
