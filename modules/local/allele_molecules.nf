/*
 * ALLELE_MOLECULES
 *
 * How many molecules the reads with the alternate allele of each small
 * variant are: the two strands of a molecule, read as two reads by one
 * pore, count once, by the rule for the junctions. A fact beside the reads
 * in the report of a case: no filter, label or table of variants reads it.
 *
 *   hg38/calls/small_variants/<id>/<id>.allele_molecules.tsv
 *                          one row per variant of the tables of the report
 *
 * The alignment to GRCh38 carries the pore and the time of each read, so
 * the files of the sequencer are not needed. For samples that get a report,
 * of a panel with evidence rules.
 */
process ALLELE_MOLECULES {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_medium'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(tables), path(bam), path(bai), path(rules, stageAs: 'evidence_rules/*')
    path fact_rules

    output:
    tuple val(meta), path("${meta.id}.allele_molecules.tsv"), emit: table
    path "versions.yml",                                      emit: versions, topic: versions

    script:
    def table_args = (tables instanceof List ? tables : [tables]).collect { one -> "--table ${one}" }.join(' ')
    """
    set -euo pipefail

    # Scripts that the command below imports, named so that a change in one
    # of them runs this step again on resume:
    #   alignment_facts.py evidence_rules.py strand_pairs.py
    allele_molecules.py ${table_args} \\
        --bam        ${bam} \\
        --rules      ${rules} \\
        --fact-rules ${fact_rules} \\
        --threads    ${task.cpus} \\
        --output     ${meta.id}.allele_molecules.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        allele_molecules.py: \$(allele_molecules.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.allele_molecules.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
