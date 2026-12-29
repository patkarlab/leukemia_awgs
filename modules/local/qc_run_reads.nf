// The lengths of all reads of a case, for the quality figures of the whole run
// (QC_FIGURES). No step before it reads every read and counts lengths: the
// merge and the aligner pass them on, the sex of the sample is read from the
// index, the enrichment check from intervals. One pass of samtools stats over
// the T2T alignment, primary records only (-F 0x900): each read once, on the
// panel or not, aligned or not.
//
// For a panel whose block names qc_figures_rules.
process QC_RUN_READS {
    tag      "${meta.id}"
    label    'process_low'

    input:
    tuple val(meta), path(bam), path(bai)

    output:
    tuple val(meta), path("${meta.id}.run_reads.stats.txt"), emit: stats
    path "versions.yml",                                     emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # the summary and the lengths; the other parts of the output are not read
    samtools stats -F 0x900 -@ ${task.cpus} ${bam} | grep -E '^(SN|RL)' > ${meta.id}.run_reads.stats.txt

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        samtools: \$(samtools --version | head -1 | awk '{print \$2}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.run_reads.stats.txt
    echo '"${task.process}": stub' > versions.yml
    """
}
