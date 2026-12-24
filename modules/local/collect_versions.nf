// One table of the versions a run was made with (versions_table_v1).
//
// Every step of the pipeline writes versions.yml and sends it to the topic
// 'versions'. The workflow joins what the topic holds, by text and sorted,
// so that the same versions give this step the same input whatever the
// order the steps finished in. This step writes the table the report
// reads:
//
//   pipeline_info/software_versions.tsv    step, step_path, tool, version
//
// with a row for each tool of each step, and rows for the pipeline itself
// (its name and version, its commit where Nextflow knows it, Nextflow).
//
// This step reads the topic, so it does not send to it: a step that reads a
// topic and sends to it waits for itself. The same holds for every step
// that reads this table. Its own version is in its versions.yml, as for
// every step, and is not in the table.
//
// The stub runs the script too: the table of a stub run has one row per
// step that ran, which shows that every step reaches the topic.
//
// Test on the output: no empty cell.

process COLLECT_VERSIONS {
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    path  step_versions
    val   also

    output:
    path "software_versions.tsv", emit: table
    path "versions.yml",          emit: versions

    script:
    def also_args = also.collect { pair -> "--also '${pair}'" }.join(' ')
    """
    set -euo pipefail

    collect_versions.py \\
        --versions ${step_versions} \\
        --output   software_versions.tsv \\
        ${also_args}

    # Test on the output
    check_table_cells.py --table software_versions.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        collect_versions.py: \$(collect_versions.py --version 2>&1 | awk '{print \$NF}')
        check_table_cells.py: \$(check_table_cells.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    def also_args = also.collect { pair -> "--also '${pair}'" }.join(' ')
    """
    set -euo pipefail

    collect_versions.py \\
        --versions ${step_versions} \\
        --output   software_versions.tsv \\
        ${also_args}
    check_table_cells.py --table software_versions.tsv

    echo '"${task.process}": stub' > versions.yml
    """
}
