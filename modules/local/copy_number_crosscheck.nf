// Copy number, the cross-check (bin/copy_number_crosscheck.py): the selected
// hypothesis of the fit beside the segments of R ichorCNA, region by region.
//
//   <sample>.cn_crosscheck.tsv           one row per region where at least one
//                                        method calls a change: the hypothesis
//                                        and who selected it, the state, copies
//                                        and log2 of each method, the agreement
//   <sample>.cn_crosscheck.summary.tsv   one row: megabases by agreement; for
//                                        the changed segments of each method of
//                                        at least min_segment_bins, how many
//                                        the other shows with the same direction
//
// Each method is read against its own baseline; directions are compared and
// neither method is called correct. The tumour fraction of R ichorCNA is not
// read. R ichorCNA is not changed by this step.
//
// The step reads the selected hypothesis (COPY_NUMBER_SELECT) and writes its
// number and who selected it into both tables; for another hypothesis, name
// it in the sample sheet and resume.
//
// Where R ichorCNA was not run or gave no segment file, the input is the
// NO_FILE placeholder and the tables say 'not assessed'.

process COPY_NUMBER_CROSSCHECK {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(selected), path(segments), path(karyotype), path(bins), path(ichorcna_seg)
    path  rules

    output:
    tuple val(meta), path("${meta.id}.cn_crosscheck.tsv"),         emit: table
    tuple val(meta), path("${meta.id}.cn_crosscheck.summary.tsv"), emit: summary
    path "versions.yml",                                           emit: versions, topic: versions

    script:
    def seg = ichorcna_seg.name == 'NO_FILE' ? '' : "--ichorcna-seg ${ichorcna_seg}"
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_karyotype.py copy_number_tables.py
    copy_number_crosscheck.py \\
        --sample    ${meta.id} \\
        --selected  ${selected} \\
        --segments  ${segments} \\
        --karyotype ${karyotype} \\
        --bins      ${bins} \\
        ${seg} \\
        --rules     ${rules} \\
        --out-dir   .

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_crosscheck.py: \$(copy_number_crosscheck.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_crosscheck.tsv ${meta.id}.cn_crosscheck.summary.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
