// The reads SPARSH multiome is given, for the panels of
// params.sparsh_multiome_off_target_panels, while
// params.sparsh_multiome_off_target is on (the default): the reads outside the targets of the panel, at full depth, on the
// reference of the classifier.
//
// Which reads are left out is read from the hg38 alignment: every read with an
// alignment, supplementary and secondary ones included, within the distance of
// the rules table (assets/multiome_input_rules.tsv) of a region of the hg38
// target file of the panel. A read without an alignment on hg38 is kept, and
// nothing is thinned. The others are taken by name from the alignment on the
// classifier's reference that SPARSH_PILEUP kept, record by record, with their
// modified-base tags as they are (bin/off_target_reads.py).
//
// The classifier itself reads all reads: only the folder that goes to the
// multiome add-on is replaced. The alignment stays in the work folder; the
// table of the reads and bases kept and left out, and of the depth that
// remains, is published beside the results of the add-on.
//
// OFF_TARGET_STATUS. The step of the add-on writes its status row as if it had
// been given every read. This step adds what it was given to the column
// tool_options of that row, and publishes the row in its place.
//
// An alignment without modified-base tags: SPARSH_PILEUP then keeps no
// alignment, the folder handed on is empty, there is no table and the status
// row stays as it is. An alignment that passed the gate and is not there stops
// the step.

process OFF_TARGET_READS {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai), path(gate), path(shared, stageAs: 'shared_alignment/*'), path(targets)
    path  rules

    output:
    tuple val(meta), path("${meta.id}.off_target"),         emit: input
    tuple val(meta), path("${meta.id}.multiome_reads.tsv"), emit: table, optional: true
    path "versions.yml",                                    emit: versions, topic: versions

    script:
    """
    set -euo pipefail
    mkdir -p ${meta.id}.off_target
    if [ -s "${shared}/${meta.id}.grch37.bam" ]; then
        off_target_reads.py \\
            --sample      ${meta.id} \\
            --targets-bam ${bam} \\
            --bed         ${targets} \\
            --bam         ${shared}/${meta.id}.grch37.bam \\
            --rules       ${rules} \\
            --threads     ${task.cpus} \\
            --out         ${meta.id}.off_target/${meta.id}.grch37.bam \\
            --table       ${meta.id}.multiome_reads.tsv
        check_table_cells.py --table ${meta.id}.multiome_reads.tsv
        cp ${meta.id}.multiome_reads.tsv ${meta.id}.off_target/
    elif ! grep -q "not assessed" ${gate}; then
        echo "ERROR: ${meta.id}: the alignment on the classifier's reference was not kept; there is nothing to choose from" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        off_target_reads.py: \$(off_target_reads.py --version | awk '{print \$NF}')
        samtools: \$(samtools --version | head -1 | awk '{print \$2}')
        pysam: \$(python3 -c 'import pysam; print(pysam.__version__)')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}.off_target
    touch ${meta.id}.multiome_reads.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}

process OFF_TARGET_STATUS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(status, stageAs: 'as_written/*'), path(given)

    output:
    tuple val(meta), path("${meta.id}.sparsh_multiome.status.tsv"), emit: status
    path "versions.yml",                                            emit: versions, topic: versions

    script:
    """
    set -euo pipefail
    if [ -s "${given}/${meta.id}.multiome_reads.tsv" ]; then
        status_words.py --status ${status} --column tool_options \\
            --table ${given}/${meta.id}.multiome_reads.tsv --words statement \\
            --before "as its main input the tool was given only the " \\
            --after "; what it says of mutations, fusions, structural variants and copy number means nothing" \\
            --out ${meta.id}.sparsh_multiome.status.tsv
    else
        cp ${status} ${meta.id}.sparsh_multiome.status.tsv
    fi
    check_table_cells.py --table ${meta.id}.sparsh_multiome.status.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        status_words.py: \$(status_words.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.sparsh_multiome.status.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
