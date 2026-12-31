process ANNOTATE_AL_FUSIONS {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'

    input:
    // The dictionary, the anchors and the lesions come with the sample: a
    // panel may have its own.
    // The lesion table is staged in its own folder: when both this table and
    // the excluded junctions are switched off, both inputs are the NO_FILE
    // placeholder, and two inputs may not share a name in one task directory.
    tuple val(meta), path(merged_vcf), path(merged_tbi), path(panel_bed), path(gene_model), path(excluded_derived, stageAs: 'excluded_derived/*'), path(anchor_windows, stageAs: 'anchor_windows/*'), path(evidence_rules, stageAs: 'evidence_rules/*'), path(known_places, stageAs: 'known_places/*'), path(cytoband_bed), path(dictionary), path(anchors), path(excluded_junctions), path(lesion_targets, stageAs: 'lesion_targets/*')

    output:
    tuple val(meta), path("${meta.id}.al_fusions.tsv"), emit: tsv
    // The junctions the exclusion list dropped, for the dashboard's
    // switch. Written only for a panel with a derived exclusion list.
    tuple val(meta), path("${meta.id}.excluded_junctions.tsv"), emit: excluded, optional: true
    path "versions.yml",                                emit: versions, topic: versions

    script:
    // The input is staged inside a folder, so compare the last path element.
    def lesion_off = lesion_targets.toString().tokenize('/').last() == 'NO_FILE'
    def lesion_arg = lesion_off ? '' : "--lesion-targets ${lesion_targets}"
    // The panel's derived exclusion list, read after the hand-kept one. A
    // panel without one sends the placeholder.
    def derived_arg = excluded_derived.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${excluded_derived}"
    def excluded_out = derived_arg ? "--excluded-output ${meta.id}.excluded_junctions.tsv" : ''
    // The panel's anchor windows; a panel without them sends the
    // placeholder and every anchor follows the gene-body rule.
    def windows_arg = anchor_windows.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--anchor-windows ${anchor_windows}"
    // named_near_v1: the panel's evidence rules. With them the table says
    // whether each breakend of a named junction lies at the gene the name
    // rests on. A panel without rules sends the placeholder, and its
    // table has neither column.
    def rules_arg = evidence_rules.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--evidence-rules ${evidence_rules}"
    // The panel's places where a junction is known not to be what it seems:
    // the words of one stand in the column known_place, and nothing else
    // changes. A panel without the table sends the placeholder.
    def places_arg = known_places.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--known-places ${known_places}"
    """
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   panel_labels.py evidence_rules.py known_places.py
    #   type_breakends_by_orientation.py
    annotate_al_fusions.py \\
        --vcf          ${merged_vcf} \\
        --panel-bed    ${panel_bed} \\
        --gene-model   ${gene_model} \\
        --cytoband-bed ${cytoband_bed} \\
        --dictionary   ${dictionary} \\
        --anchors      ${anchors} \\
        --panel        ${meta.panel} \\
        --disease-scope ${meta.disease_scope} \\
        --sample       ${meta.id} \\
        --excluded-junctions ${excluded_junctions} ${derived_arg} \\
        ${lesion_arg} ${windows_arg} ${rules_arg} ${places_arg} ${excluded_out} \\
        --output       ${meta.id}.al_fusions.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        annotate_al_fusions.py: \$(annotate_al_fusions.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.al_fusions.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
