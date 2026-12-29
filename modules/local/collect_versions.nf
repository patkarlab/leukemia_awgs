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
// (its name and version, Nextflow, and its commit).
//
// The commit (pipeline_commit_v1) is read by pipeline_commit.py from the
// pipeline's own folder: the record a run copy was made with, checked
// against the files of the copy; else the git checkout, when it has no
// local change; else what Nextflow states. Where none of these gives a
// commit the row reads "not found" and the row beside it says why. The
// folder is not an input of the step, so the step is never taken from the
// cache: a resumed run reads the commit again.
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
    cache    false

    input:
    path  step_versions
    val   also

    output:
    path "software_versions.tsv", emit: table
    path "versions.yml",          emit: versions

    script:
    def also_args = also.collect { pair -> "--also '${pair}'" }.join(' ')
    def stated    = workflow.commitId ? "--nextflow-commit '${workflow.commitId}'" : ''
    """
    set -euo pipefail

    pipeline_commit.py read --project-dir "${projectDir}" ${stated} > pipeline_commit.txt

    collect_versions.py \\
        --versions ${step_versions} \\
        --output   software_versions.tsv \\
        --also-file pipeline_commit.txt \\
        ${also_args}

    # Test on the output
    check_table_cells.py --table software_versions.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pipeline_commit.py: \$(pipeline_commit.py --version 2>&1 | awk '{print \$NF}')
        collect_versions.py: \$(collect_versions.py --version 2>&1 | awk '{print \$NF}')
        check_table_cells.py: \$(check_table_cells.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    def also_args = also.collect { pair -> "--also '${pair}'" }.join(' ')
    def stated    = workflow.commitId ? "--nextflow-commit '${workflow.commitId}'" : ''
    """
    set -euo pipefail

    pipeline_commit.py read --project-dir "${projectDir}" ${stated} > pipeline_commit.txt

    collect_versions.py \\
        --versions ${step_versions} \\
        --output   software_versions.tsv \\
        --also-file pipeline_commit.txt \\
        ${also_args}
    check_table_cells.py --table software_versions.tsv

    echo '"${task.process}": stub' > versions.yml
    """
}
