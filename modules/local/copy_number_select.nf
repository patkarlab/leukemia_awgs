// Copy number, the selected hypothesis (bin/copy_number_select.py): the
// hypothesis of the fit that later steps read, under one fixed set of file
// names, with a record of which one it is and who chose it.
//
//   <sample>.cn_selected.tsv             one row: the hypothesis, selected by
//                                        the rule (the default of the fit) or
//                                        by the reader (the sample sheet, column
//                                        copy_number_hypothesis), the default
//                                        of the rule and what decided it, how
//                                        the selected one stands against it
//   <sample>.cn_selected.segments.tsv    the tables of that hypothesis, its
//   <sample>.cn_selected.arms.tsv        number as the first column
//   <sample>.cn_selected.karyotype.json  its karyotype record with the
//   <sample>.cn_selected.karyotype.txt   selection written into it
//
// Nothing is computed and no hypothesis is refused. The reader's choice is
// an input value of this step alone: a changed choice runs this step and
// the steps that read its files again, and no other.
//
// A step that reads copy state reads these files and writes the hypothesis
// and who selected it into its own table.

process COPY_NUMBER_SELECT {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(index), path(hypothesis_files), val(choice)

    output:
    tuple val(meta), path("${meta.id}.cn_selected.tsv"),                                                   emit: selected
    tuple val(meta), path("${meta.id}.cn_selected.segments.tsv"), path("${meta.id}.cn_selected.arms.tsv"), emit: tables
    tuple val(meta), path("${meta.id}.cn_selected.karyotype.json"),                                        emit: karyotype
    tuple val(meta), path("${meta.id}.cn_selected.karyotype.txt"),                                         emit: line
    path "versions.yml",                                                                                   emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_tables.py
    copy_number_select.py \\
        --sample     ${meta.id} \\
        --index      ${index} \\
        --fit-dir    . \\
        --hypothesis '${choice}' \\
        --out-dir    .

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_select.py: \$(copy_number_select.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_selected.tsv ${meta.id}.cn_selected.segments.tsv ${meta.id}.cn_selected.arms.tsv
    touch ${meta.id}.cn_selected.karyotype.json ${meta.id}.cn_selected.karyotype.txt
    echo '"${task.process}": stub' > versions.yml
    """
}
