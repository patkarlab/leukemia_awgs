// The report of one case (case_report_v1): a folder with one page, the data
// of its tables, the IGV pages of the case and one copy of the IGV viewer.
//
//   report/<sample>/index.html              the page
//   report/<sample>/data/                   the rows of every table
//   report/<sample>/igv/                    the pages and the viewer
//   report/<sample>.report_check.txt        what the check of the folder said
//
// What the report shows is not written here and not in the builder: the
// tabs, the tables with their row keys and starting views, the columns and
// the wording are the asset tables assets/report_*.tsv, handed in as files.
//
// The files of the case reach this step through channels, each with the
// kind assets/report_inputs.tsv gives it (kinds and files are two lists in
// the same order, sorted by the workflow so that the same files give the
// same task). Nothing is collected from the output folder: the step cannot
// start before a file it reads is written, and a change to the builder, to
// an asset table or to a file of the case runs it again. Each file is
// staged in a folder of its own (given/<n>/), so two files of one name do
// not collide.
//
// A panel may have tables of its own for some of the asset tables (its
// virtual panels, the groups of its genes): they come with the sample, each
// with the name of the shared table it stands for, and are laid in its place
// before the report is built (bin/panel_report_tables.py).
//
// The builder's folder and the folder of the files of other projects
// (assets/vendor: the IGV viewer and the stylesheet, with VENDORED.tsv) are
// inputs too.
//
// The rules files of the pipeline come with the sample as well, each with
// the name of the parameter or of the key of the panel block that names it
// (names and files are two lists in the same order; each file is staged in
// a folder of its own, rule_files/<n>/). A table whose columns follow the
// row the reader chooses in another table (the copy state under each
// hypothesis of the copy number fit) is worked out by the builder with the
// scripts of the step that completes the table in the pipeline and with
// these files, and the check works it out again. So a change to a rules
// file or to one of those scripts runs this step again.
//
// Built in one folder, checked in another. The report is built under
// built_here/, moved, and only then checked: the rows of every table equal
// their sources cell for cell, every column can be reached, the starting
// views are the asset tables', every IGV page loads the report's own copy
// of the viewer, and no file the builder wrote holds an internet address.
// A report that fails the check fails the step and is not published. That
// the check passes after the move is what shows that a report folder can
// be moved or zipped and still opens.
//
// A sample whose kinds have no file still gets a report: every table of it
// then reads "not run", with the reason. The reason is the run's: the
// workflow hands the step, for every condition under which a step writes a
// file the report reads (column expected of assets/report_inputs.tsv),
// whether it holds in this run, and the builder names the step that did not
// run and the condition it did not meet (a switch that is off, a key the
// panel block of the sample does not name).

//
// The step runs after every other step of the run but the page of the run:
// it reads the versions table and the checks of what was published. So it
// does not send its versions to the topic (it would wait for itself); the
// report states the version of its builder itself. The files of the case and
// of the run are linked from the list of files by the way from the report's
// folder to the output folder (--published): a report that is moved away
// from the output folder keeps the list and loses those links.

include { panelTablesCommand } from '../../subworkflows/local/utils.nf'

process REPORT_CASE {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv
    // By the content of the files, not by where they lie: the table of the
    // published files is written anew in every run, and a run that published
    // the same files builds no report again.
    cache    'deep'

    input:
    tuple val(meta), val(kinds), path(files, stageAs: 'given/?/*'),
          val(rule_names), path(rules, stageAs: 'rule_files/?/*'),
          val(run_state),
          val(own_names), path(own, stageAs: 'panel_tables/?/*')
    path  builder
    path  asset_tables, stageAs: 'report_assets/*'
    path  vendor

    output:
    tuple val(meta), path("${meta.id}"),                  emit: report
    tuple val(meta), path("${meta.id}.report_check.txt"), emit: check
    path "versions.yml",                                  emit: versions

    script:
    def own_tables = panelTablesCommand(own_names)
    // The references the tables of the case are on, as the run states them:
    // the report prints them in the header line of a table and has no other
    // way to know them.
    def t2t_label  = params.reference_label_t2t  ?: 'reference not stated'
    def hg38_label = params.reference_label_hg38 ?: 'reference not stated'
    // The state of the run: whether each condition under which a step
    // writes a file the report reads holds (parameter:NAME=on|off,
    // panel:KEY=yes|no). The check reads no reason, so it is not told.
    def run_state_args = run_state.collect { state -> "--run-state ${state}" }.join(' ')
    """
    set -euo pipefail
    # The builder's folder is an input of the step: nothing may be written
    # into it, or the next resumed run would find it changed.
    export PYTHONDONTWRITEBYTECODE=1

    # The tables of the report that the panel of the sample has as its own,
    # laid in the place of the shared ones.
    ${own_tables}

    # The files of the case, each with its kind.
    printf 'kind\\tpath\\n' > inputs.tsv
    n=0
    for kind in ${kinds.join(' ')}; do
        n=\$((n + 1))
        for given in given/\$n/*; do
            printf '%s\\t%s\\n' "\$kind" "\$given" >> inputs.tsv
        done
    done

    # The rules files of the pipeline, each with its name.
    rule_files=()
    n=0
    for name in ${rule_names.join(' ')}; do
        n=\$((n + 1))
        for given in rule_files/\$n/*; do
            rule_files+=(--rule-file "\$name=\$given")
        done
    done

    # build_report.py with column_store.py, event_table.py , igv_pages.py ,
    # report_config.py and table_view.py of the builder's folder. Its
    # follow_columns.py works the columns that follow a choice out with
    # copy_state.py and copy_number_tables.py , scripts of the pipeline, and
    # its report_config.py reads the conditions of the steps with
    # report_inputs.py , the script that holds the grammar of that table.
    python3 ${builder}/build_report.py \\
        --case    ${meta.id} \\
        --panel   ${meta.panel} \\
        --inputs  inputs.tsv \\
        --assets  report_assets \\
        --vendor  ${vendor} \\
        --state   "reference_t2t=${t2t_label}" \\
        --state   "reference_hg38=${hg38_label}" \\
        --published ../../ \\
        ${run_state_args} \\
        "\${rule_files[@]}" \\
        --outdir  built_here/${meta.id}

    # Built in one folder, checked in another.
    mv built_here/${meta.id} ${meta.id}
    rmdir built_here

    # check_report.py of the builder's folder, through the gate of reports;
    # it opens what the IGV pages pack with igv_page_parts.py
    check_report_interactive.py \\
        --case-report ${meta.id} \\
        --builder ${builder} \\
        --inputs  inputs.tsv \\
        --assets  report_assets \\
        --vendor  ${vendor} \\
        --case    ${meta.id} \\
        "\${rule_files[@]}" \\
        | tee ${meta.id}.report_check.txt

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        build_report.py: \$(python3 ${builder}/build_report.py --version 2>&1 | awk '{print \$NF}')
        check_report.py: \$(python3 ${builder}/check_report.py --version 2>&1 | awk '{print \$NF}')
        igv.js: \$(awk -F'\\t' '\$1 == "igv.js" {print \$3}' ${vendor}/VENDORED.tsv)
        python: \$(python3 --version | sed 's/Python //')
        jinja2: \$(python3 -c "import jinja2; print(jinja2.__version__)")
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}
    touch ${meta.id}/index.html
    echo "stub: no report is built" > ${meta.id}.report_check.txt
    echo '"${task.process}": stub' > versions.yml
    """
}
