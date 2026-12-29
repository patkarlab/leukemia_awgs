/*
 * GENE_CNV_JUNCTIONS
 *
 * Puts the junctions of the structural table beside the depth of the
 * gene-level copy number step, for a panel whose block names a rules table
 * (key gene_cnv_rules). A deletion or a duplication shows twice in one
 * alignment, as a junction and as a change of depth between its ends; the
 * two tables did not know of each other.
 *
 *   <id>.gene_cnv_segments.tsv   the table of segments of GENE_CNV,
 *                                completed: every row gains the junctions
 *                                with an end near one of its edges (ids,
 *                                types, reads, molecules, callers, or
 *                                "none"). A segment with a junction of the
 *                                sample's own at both edges is in the
 *                                default view, also when its depth reads
 *                                as the mirror of a change in a run-mate;
 *                                it keeps that name. Published here, once, under the
 *                                name it has always had; GENE_CNV's own
 *                                copy is then an intermediate.
 *   <id>.sv_depth_support.tsv    for every deletion-like or
 *                                duplication-like junction inside one
 *                                panel region: depth between its ends
 *                                against depth beside it, in the sample
 *                                and in each run-mate.
 *
 * Nothing is gated and no row is dropped: the reader filters. Every limit
 * and wording is a row of the rules table.
 */
process GENE_CNV_JUNCTIONS {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'

    input:
    // The table of segments is staged under another name: the output has the
    // name the input was published under before this process existed.
    tuple val(meta), path(segments, stageAs: 'segments_in.tsv'), path(bins), path(junctions), path(rules, stageAs: 'rules/*')

    output:
    tuple val(meta), path("${meta.id}.gene_cnv_segments.tsv"), emit: segments
    tuple val(meta), path("${meta.id}.sv_depth_support.tsv"),  emit: sv_depth
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    """
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   gene_cnv_describe.py copy_number_tables.py sex_table.py
    gene_cnv_junctions.py \\
        --segments    segments_in.tsv \\
        --bins        ${bins} \\
        --junctions   ${junctions} \\
        --rules-table ${rules} \\
        --sample      ${meta.id} \\
        --out-prefix  ${meta.id}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        gene_cnv_junctions.py: \$(gene_cnv_junctions.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.gene_cnv_segments.tsv ${meta.id}.sv_depth_support.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
