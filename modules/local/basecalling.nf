// How the reads of a sample were basecalled, beside the normals it is read
// with: one line for the tab Quality.
//
// Every comparison with normals rests on reads of the normals' basecalling
// model. Another model makes other errors, and with them other false changes.
// The model, the model for the modified bases, the software, and the kit, the
// flow cell type, the reference and the target file where they are named, are
// read from the heads of the sequencer's own files: the merged file and the
// alignments do not keep them for every file.
//
// It decides nothing: no step reads its table. Without a table of the normals
// (params.normals_basecalling) nothing is compared, and the line says so.
//
// Test on the output: no empty cell.

process BASECALLING {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(minknow_input)
    path  normals
    path  rules

    output:
    tuple val(meta), path("${meta.id}.basecalling.tsv"), emit: table
    path "versions.yml",                                 emit: versions, topic: versions

    script:
    def normals_arg = normals.name == 'NO_FILE' ? '' : "--normals ${normals}"
    """
    set -euo pipefail

    # The script reads and writes its tables with helpers it imports, named
    # here so that a change in them runs this task again:
    #   cnv_normals.py
    basecalling.py \\
        --sample ${meta.id} \\
        --reads  "${minknow_input}" \\
        --rules  ${rules} \\
        ${normals_arg} \\
        --out    ${meta.id}.basecalling.tsv

    # Test on the output
    check_table_cells.py --table ${meta.id}.basecalling.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        basecalling.py: \$(basecalling.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.basecalling.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
