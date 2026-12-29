// Copy number, the pictures (bin/copy_number_plot.py): one per hypothesis
// of the fit.
//
//   <sample>.cn_h<k>.genome.png   depth, on-target allele shares and the
//                                 off-target two-read share over the genome,
//                                 as measured (dots), with what hypothesis k
//                                 predicts at its purity drawn over them
//                                 (lines) and the changes of its karyotype
//                                 line written at their place
//
//   <sample>.cn_track_depth.tsv      the dots of the three panels as tables,
//   <sample>.cn_track_on_target.tsv  once per sample: the report of a case
//   <sample>.cn_track_two_read.tsv   draws them in its page and lays the
//                                    lines of any hypothesis over them
//
// The dots are the same in every picture of a sample; only the lines and
// labels change with the hypothesis. The step computes no result: it draws
// the tables of COPY_NUMBER_FIT, and fails if a hypothesis of the index has
// no files.

process COPY_NUMBER_PLOT {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(index), path(hypothesis_files), path(calibration), path(bins), path(two_read), path(sites), path(excluded_windows)
    path  rules

    output:
    tuple val(meta), path("${meta.id}.cn_h[0-9]*.genome.png"), emit: plots
    tuple val(meta), path("${meta.id}.cn_track_depth.tsv"), path("${meta.id}.cn_track_on_target.tsv"), path("${meta.id}.cn_track_two_read.tsv"), emit: tracks
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # matplotlib keeps a cache: in the task folder, not in the home directory
    export MPLCONFIGDIR="\$PWD/.matplotlib"

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_karyotype.py copy_number_tables.py
    copy_number_plot.py \\
        --sample           ${meta.id} \\
        --index            ${index} \\
        --fit-dir          . \\
        --bins             ${bins} \\
        --two-read         ${two_read} \\
        --on-target-sites  ${sites} \\
        --excluded-windows ${excluded_windows} \\
        --calibration      ${calibration} \\
        --rules            ${rules} \\
        --out-dir          .

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_plot.py: \$(copy_number_plot.py --version | awk '{print \$NF}')
        matplotlib: \$(python3 -c 'import matplotlib; print(matplotlib.__version__)')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_h1.genome.png
    touch ${meta.id}.cn_track_depth.tsv ${meta.id}.cn_track_on_target.tsv ${meta.id}.cn_track_two_read.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
