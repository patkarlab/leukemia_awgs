/*
 * JUNCTIONS_ON_HG38
 *
 * On how many reads of each reportable junction one alignment to GRCh38
 * runs through the break in one piece. The junctions are called on
 * T2T-CHM13; where that reference lacks a piece GRCh38 has, a read is split
 * there and whole here. A fact beside the support in the report of a case:
 * no step reads it, and the table of the junctions is not changed.
 *
 *   t2t/fusions/<id>.junctions_on_hg38.tsv   one row per junction_id
 *
 * The reads are those bin/count_junction_molecules.py counted for the
 * table, found again the same way; another number of them stops the step.
 * For samples that get a report, of a panel with evidence rules.
 */
process JUNCTIONS_ON_HG38 {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_medium'
    conda params.conda_awgs_sv

    input:
    // The last value: whether a junction is counted for the row's own type,
    // handed in as JUNCTION_EVIDENCE is.
    tuple val(meta), path(table), path(t2t_bam), path(t2t_bai), path(hg38_bam), path(hg38_bai), path(rules, stageAs: 'evidence_rules/*'), val(by_orientation)
    path fact_rules

    output:
    tuple val(meta), path("${meta.id}.junctions_on_hg38.tsv"), emit: table
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    def type_arg = by_orientation ? '--by-type' : ''
    """
    set -euo pipefail

    # Scripts that the command below imports, named so that a change in one
    # of them runs this step again on resume:
    #   alignment_facts.py count_junction_molecules.py evidence_rules.py
    #   strand_pairs.py type_breakends_by_orientation.py
    junctions_on_hg38.py \\
        --table      ${table} \\
        --bam        ${t2t_bam} \\
        --hg38-bam   ${hg38_bam} \\
        --rules      ${rules} \\
        --fact-rules ${fact_rules} \\
        --threads    ${task.cpus} \\
        --output     ${meta.id}.junctions_on_hg38.tsv ${type_arg}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        junctions_on_hg38.py: \$(junctions_on_hg38.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.junctions_on_hg38.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
