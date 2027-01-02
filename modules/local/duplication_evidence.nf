/*
 * DUPLICATION_EVIDENCE
 *
 * Describes each row of a table of a duplication caller for the default
 * view of a report, and says how many other samples carry the same
 * duplication (duplication_evidence_v1, laboratory, 25 Dec 2026).
 *
 * The default view: a duplication is in it when it lies inside the gene
 * its row is named for (the caller's column inside_named_gene), its reads
 * meet the read condition of the default view of the panel's evidence
 * rules, and it overlaps coding exon sequence of the reference transcript
 * of that gene (the caller's column exon_overlap; laboratory, 26 Dec
 * 2026). The grade of the caller is not read: it stays a column.
 *
 * The other samples: the run-mates (the tables of the same caller for the
 * same gene of the other samples of the run on the same panel) and the
 * patients of a stored set (params.stored_duplications, made by
 * `duplication_evidence.py catalogue` and kept with the laboratory's
 * patient data, not in the repository). A duplication is the same when it
 * is named for the same gene, comes from the same caller and has a length
 * within the tolerance of the evidence rules. Facts only: no rule and no
 * view reads these columns.
 *
 * It gates nothing. No row is added or removed and no cell the caller
 * wrote is changed. The step runs for a panel whose block names evidence
 * rules and asks for the facts of the duplications; it publishes the
 * table under the name of the caller's, in the caller's folder
 * (conf/modules.config). The two callers run on different references, so
 * the step is included once for each, under a name of its own.
 *
 *   <id>.<gene>.<caller>.tsv   the table of the caller with default_view,
 *                              default_view_reason, run_mates_compared,
 *                              run_mates_with_duplication,
 *                              run_mates_max_reads,
 *                              stored_patients_compared and
 *                              stored_patients_with_duplication
 *
 * A sample without a run-mate, and a run without a stored set, send the
 * NO_FILE placeholder: the counts then read "not assessed".
 *
 * The table is staged into a folder, so its name is read as the last part
 * of its path (tests/test_placeholder_inputs.py): the step writes a new
 * file of that name into the task folder and never the staged one.
 */
process DUPLICATION_EVIDENCE {
    tag   "${meta.id} ${table.toString().tokenize('/').last()}"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    // Each input in a folder of its own: the tables of the run-mates have
    // the name pattern of the sample's own table, and of the output.
    tuple val(meta), path(table, stageAs: 'own/*'), path(mates, stageAs: 'run_mates/*'), path(rules, stageAs: 'evidence_rules/*')
    path stored, stageAs: 'stored/*'

    output:
    // The one table the step writes, in the task folder itself; the
    // staged tables lie in folders.
    tuple val(meta), path("*.tsv"), emit: tsv
    path "versions.yml",            emit: versions, topic: versions

    script:
    def written    = table.toString().tokenize('/').last()
    def mate_list  = mates instanceof List ? mates : [mates]
    def mate_args  = mate_list.findAll { mate -> mate.toString().tokenize('/').last() != 'NO_FILE' }
                              .collect { mate -> "--run-mate ${mate}" }.join(' ')
    def stored_arg = stored.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--stored ${stored}"
    """
    set -euo pipefail

    # imports evidence_rules.py
    duplication_evidence.py annotate \\
        --table  ${table} \\
        --rules  ${rules} \\
        --output ${written} ${mate_args} ${stored_arg}
    check_table_cells.py --table ${written}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        duplication_evidence.py: \$(duplication_evidence.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    def written = table.toString().tokenize('/').last()
    """
    touch ${written}
    echo '"${task.process}": stub' > versions.yml
    """
}
