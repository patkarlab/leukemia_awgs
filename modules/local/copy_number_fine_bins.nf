// Copy number: reads per bin of 100,000 bases of the hg38 alignment and their
// corrected depth, for the drawing of a chromosome in the report of a case
// (bin/copy_number_fine_bins.py). The read rules, the masks and the correction are
// those of the bins of 1 Mb (bin/copy_number_bins.py, whose functions it uses).
// Nothing but the report reads the result: no segment, no call, no hypothesis.
//
// The sex and the number of X chromosomes come from the record of the bins of
// 1 Mb, and one number puts the two sizes on one scale. The record of this step
// states how far neighbouring bins scatter.

process COPY_NUMBER_FINE_BINS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai), path(panel_bed), path(coarse_bins), path(coarse_record)
    path  rules
    path  exclude_bed
    path  reference_bins

    output:
    tuple val(meta), path("${meta.id}.cn_fine_bins.tsv.gz"), emit: bins
    tuple val(meta), path("${meta.id}.cn_fine_bins.json"),   emit: record
    path "versions.yml",                                     emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_bins.py
    #   copy_number_tables.py
    copy_number_fine_bins.py \\
        --sample        ${meta.id} \\
        --bam           ${bam} \\
        --threads       ${task.cpus} \\
        --bins          ${reference_bins} \\
        --coarse-bins   ${coarse_bins} \\
        --coarse-record ${coarse_record} \\
        --panel-bed     ${panel_bed} \\
        --exclude-bed   ${exclude_bed} \\
        --rules         ${rules} \\
        --out           ${meta.id}.cn_fine_bins.tsv.gz \\
        --json          ${meta.id}.cn_fine_bins.json

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_fine_bins.py: \$(copy_number_fine_bins.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_fine_bins.tsv.gz ${meta.id}.cn_fine_bins.json
    echo '"${task.process}": stub' > versions.yml
    """
}
