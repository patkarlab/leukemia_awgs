/*
 * RUN_INDEX
 *
 * The page of a run, beside the folders of the reports: the cases, a link to
 * the report of each, and what the checks said of it (bin/run_index.py).
 * Links only: no finding and no pooled table.
 *
 *   report/index.html
 *
 * It runs after the reports, so like them it does not send to the topic of
 * the versions.
 */
process RUN_INDEX {
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    val   cases                          // one [id, panel] per case, sorted by id
    path  checks, stageAs: 'checks/*'    // what the check of each report said, and the pipeline checks of each case
    path  versions, stageAs: 'versions/*'

    output:
    path "index.html",   emit: page
    path "versions.yml", emit: versions

    script:
    def case_args = cases.collect { row -> "--case '${row[0]}=${row[1]}'" }.join(' ')
    """
    set -euo pipefail

    run_index.py \\
        ${case_args} \\
        --checks   checks/* \\
        --versions ${versions} \\
        --out      index.html

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        run_index.py: \$(run_index.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch index.html
    echo '"${task.process}": stub' > versions.yml
    """
}
