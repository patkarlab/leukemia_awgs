/*
 * PIPELINE_CHECKS
 *
 * Reads the output folder once every other step of the run has ended, and
 * says for each case that gets a report whether every file the run should
 * have published is there and reads, and which files there are
 * (bin/pipeline_checks.py). The table of the kinds of file
 * (assets/report_inputs.tsv) is the manifest.
 *
 *   pipeline_info/checks/<id>/<id>.pipeline_checks.tsv   one row per kind,
 *                                  and one for the commit of the pipeline
 *   pipeline_info/checks/<id>/<id>.published_files.tsv   the files of the
 *                                  case and of the run
 *
 * Its first input is the versions table: COLLECT_VERSIONS reads the topic
 * every step sends to, so that table exists only when every other step has
 * ended. This step therefore does not send to the topic, and neither does
 * any step after it (REPORT_CASE, RUN_INDEX): each would wait for itself.
 *
 * It ends with success whatever it found. The report says it, and so does
 * the page of the run.
 *
 * Never taken from the cache: what lies in the output folder is not an
 * input Nextflow knows. The tables hold no time, so that a run that
 * published the same files writes the same tables, and the report, which is
 * keyed by content, is then not built again.
 */
process PIPELINE_CHECKS {
    label    'process_low'
    conda    params.conda_awgs_sv
    cache    false

    input:
    path  versions
    val   cases           // one [id, panel, conditions of the run] per case, sorted by id
    path  inputs_table
    val   outdir          // the output folder, as an absolute path

    output:
    path "*.pipeline_checks.tsv", emit: checks
    path "*.published_files.tsv", emit: files
    path "versions.yml",          emit: versions

    script:
    def wait = params.published_check_wait_s ?: 600
    def rows = cases.collect { row -> "'${row[0]}\t${row[1]}\t${row[2].join(' ')}'" }.join(' ')
    """
    set -euo pipefail

    printf '%s\\n' 'case\tpanel\tstate' ${rows} > cases.tsv

    # reads the table of kinds with report_inputs.py
    pipeline_checks.py \\
        --outdir       "${outdir}" \\
        --inputs-table ${inputs_table} \\
        --versions     ${versions} \\
        --cases        cases.tsv \\
        --wait         ${wait} \\
        --out-dir      .

    # Test on the output
    for table in *.pipeline_checks.tsv *.published_files.tsv; do
        check_table_cells.py --table "\$table"
    done

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pipeline_checks.py: \$(pipeline_checks.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    def names = cases.collect { row -> row[0] }.join(' ')
    """
    for id in ${names}; do
        touch "\$id.pipeline_checks.tsv" "\$id.published_files.tsv"
    done
    echo '"${task.process}": stub' > versions.yml
    """
}
