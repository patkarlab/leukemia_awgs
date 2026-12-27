process REPORT_BUNDLE {
    tag      "bundle"
    label    'process_low'

    input:
    // These inputs are consumed purely to establish ordering. The bundle is
    // assembled by scanning the published output tree, which only exists once
    // publishDir has run for every producing process, so the process must not
    // start until those have completed. Nextflow provides no direct "after
    // publish" dependency, so the completion signals are taken as inputs and
    // ignored in the script body.
    val  ready_signals
    path bundle_script
    // One row per sample: id, panel, T2T BED name, hg38 BED name, tab
    // separated. Each sample's alignments are sliced to its own panel, so a
    // run that mixes panels does not cut every sample to the default one.
    val  sample_panels
    // Every BED those rows name. Staged rather than resolved relative to the
    // script, because inside a work directory bin/ is staged alone with no
    // assets/ beside it.
    path panel_beds, stageAs: 'panel_beds/*'
    val  outdir
    val  bundle_name

    output:
    path "${bundle_name}",        emit: bundle
    path "${bundle_name}.zip",    optional: true, emit: archive
    path "${bundle_name}.tar.gz", optional: true, emit: tarball
    path "versions.yml",          emit: versions, topic: versions

    script:
    // The results directory is resolved to an absolute path because the script
    // runs from the task work directory, not the launch directory.
    def results_dir = outdir.toString().startsWith('/')
        ? outdir.toString()
        : "${workflow.launchDir}/${outdir}"
    // Each row becomes one quoted argument; the tabs inside it are real.
    def panel_rows = sample_panels.collect { row -> "'${row}'" }.join(' ')
    """
    set -euo pipefail

    printf '%s\\n' 'sample	panel	t2t_bed	hg38_bed' ${panel_rows} > sample_panels.tsv
    export PANEL_TABLE="\$PWD/sample_panels.tsv"
    export PANEL_BED_DIR="\$PWD/panel_beds"
    # The samples of this bundle are the rows of that table: a sample that
    # has the report of a case may lie in the same results folder.
    export BUNDLE_ONLY_PANEL_TABLE=1

    if [ ! -d "${results_dir}" ]; then
        echo "ERROR: results directory not found: ${results_dir}" >&2
        echo "The bundle is assembled from published outputs, so it cannot run" >&2
        echo "before publishDir has written them." >&2
        exit 1
    fi

    bash ${bundle_script} "${results_dir}" "${bundle_name}"

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        build_report_bundle: v1.0
        zip: \$(zip --version 2>/dev/null | sed -n '2s/.*Zip \\([0-9.]*\\).*/\\1/p' || echo "not available")
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${bundle_name}
    touch ${bundle_name}/.stub
    echo '"${task.process}": stub' > versions.yml
    """
}
