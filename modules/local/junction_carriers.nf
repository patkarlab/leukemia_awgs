/*
 * JUNCTION_CARRIERS
 *
 * Says, for every junction of a sample's annotated table, how many other
 * samples carry a junction at the same two places: the run-mates (the
 * other samples of the run on the same panel) and the patients of a stored
 * set (params.stored_junctions, made by `junction_carriers.py catalogue`
 * and kept with the laboratory's patient data, not in the repository).
 * With the run-mates comes the highest molecule count among them.
 *
 * Facts only (junction_carriers_v1, laboratory, 24 Dec 2026). No rule and
 * no view reads the columns: "reportable" and "default_view" are what
 * JUNCTION_EVIDENCE wrote, no row is added or removed, and every step
 * that works on the junctions (the merged translocation table, the
 * gene-level step, the germline step, the snapshots) reads the table of
 * JUNCTION_EVIDENCE, not this one. This step publishes the table, for a
 * panel with evidence rules; the distance is junction_tolerance_bp of
 * those rules, the row the column junction_id is made with.
 *
 *   <id>.leukemia_annotated.tsv   the table of JUNCTION_EVIDENCE with
 *                                 run_mates_compared,
 *                                 run_mates_with_junction,
 *                                 run_mates_max_molecules,
 *                                 run_mates_max_reads,
 *                                 stored_patients_compared and
 *                                 stored_patients_with_junction
 *
 * A sample without a run-mate, and a run without a stored set, send the
 * NO_FILE placeholder: the counts then read "not assessed".
 */
process JUNCTION_CARRIERS {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    // Each input in a folder of its own: the tables of the run-mates have
    // the name pattern of the sample's own table, and of the output.
    tuple val(meta), path(table, stageAs: 'own/*'), path(mates, stageAs: 'run_mates/*'), path(rules, stageAs: 'evidence_rules/*')
    path stored, stageAs: 'stored/*'

    output:
    tuple val(meta), path("${meta.id}.leukemia_annotated.tsv"), emit: annotated
    path "versions.yml",                                        emit: versions, topic: versions

    script:
    def mate_list  = mates instanceof List ? mates : [mates]
    def mate_args  = mate_list.findAll { mate -> mate.toString().tokenize('/').last() != 'NO_FILE' }
                              .collect { mate -> "--run-mate ${mate}" }.join(' ')
    def stored_arg = stored.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--stored ${stored}"
    """
    set -euo pipefail

    # imports evidence_rules.py
    junction_carriers.py annotate \\
        --table  ${table} \\
        --rules  ${rules} \\
        --output ${meta.id}.leukemia_annotated.tsv ${mate_args} ${stored_arg}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        junction_carriers.py: \$(junction_carriers.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.leukemia_annotated.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
