/*
 * COPY_NUMBER_RUN_MATES
 *
 * Says, for every stretch and every arm of a sample, in how many run-mates
 * (the other samples of the run on the same panel that have a copy number
 * result) the same region is of one parent at unchanged copies.
 *
 * Facts only (laboratory, 27 Dec 2026). No rule and no view reads the
 * columns, no row is added or removed, and every step that reads the arms
 * or the stretches (the selection, the pictures, the cross-check) reads the
 * tables of COPY_NUMBER_FIT, not these. This step publishes the completed
 * tables in the place of those of the fit (conf/modules.config).
 *
 *   <id>.cn_allele_segments.tsv   the stretches of one minor share, and
 *   <id>.cn_h*.arms.tsv           the arms of every hypothesis, each with
 *                                 run_mates_compared, run_mates_one_parent
 *                                 and run_mates_one_parent_max_covered
 *
 * A run-mate is read under the hypothesis selected for it. A sample without
 * a run-mate sends the NO_FILE placeholder: the columns then say so.
 */
process COPY_NUMBER_RUN_MATES {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    // Each input in a folder of its own: the output has the names of the
    // tables that are completed.
    tuple val(meta), path(tables, stageAs: 'own/*'), path(mates, stageAs: 'run_mates/*')
    path  rules

    output:
    tuple val(meta), path("${meta.id}.cn_allele_segments.tsv"), emit: allele_segments
    tuple val(meta), path("${meta.id}.cn_h[0-9]*.arms.tsv"),    emit: arms
    path "versions.yml",                                        emit: versions, topic: versions

    script:
    def mate_list = mates instanceof List ? mates : [mates]
    def mate_args = mate_list.findAll { mate -> mate.toString().tokenize('/').last() != 'NO_FILE' }
    def mate_arg  = mate_args ? "--run-mate ${mate_args.join(' ')}" : ''
    """
    set -euo pipefail

    # imports copy_number_tables.py
    copy_number_run_mates.py \\
        --rules   ${rules} \\
        --table   ${tables} \\
        --out-dir . ${mate_arg}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_run_mates.py: \$(copy_number_run_mates.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_allele_segments.tsv ${meta.id}.cn_h1.arms.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
