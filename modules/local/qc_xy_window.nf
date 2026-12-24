/*
 * QC_XY_WINDOW
 *
 * Quality control of a sample, for a panel whose block names a rules table
 * (key qc_xy_window_rules): were the reads of a panel window rejected during
 * sequencing because the sequencer's reference held the same sequence on a
 * second chromosome?
 *
 * Part of the X chromosome is carried by the Y chromosome too. If the
 * sequencer's reference holds that part on both and the enrichment file
 * lists it on X only, about half the reads of a panel window there are
 * rejected. The pipeline cannot see the sequencer's settings; this step
 * reads what they did to the reads, on the pipeline's own alignment, whose
 * reference masks that part of Y. The two tests are those of the panel
 * bundle (depth of the window against the other targets; read length in the
 * window between off target and on target), with their reading together.
 *
 *   <id>.xy_window_qc.tsv   three rows: depth, read_length, both
 *
 * The step describes and gates nothing. One step reads its table: the
 * gene-level copy number step (GENE_CNV) takes from it, per sample, the
 * share of the reads of the window that were kept during sequencing. Every
 * limit and wording is a row of the rules table; the chromosomes and the
 * regions come from the sex rules table.
 *
 * Test on the output: no empty cell.
 */
process QC_XY_WINDOW {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    // The last two values: the interval file the sample sheet declares for
    // the run and the reference it is written for, as the panel block words
    // them; shown beside what the reads say.
    tuple val(meta), path(bam), path(bai), path(panel_bed), path(rules, stageAs: 'rules/*'), val(declared_file), val(declared_for)
    path  sex_rules_table

    output:
    tuple val(meta), path("${meta.id}.xy_window_qc.tsv"), emit: table
    path "versions.yml",                                  emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_tables.py sample_sex.py
    # The label is that of the pipeline's T2T alignment in the sex rules
    # table.
    qc_xy_window.py \\
        --sample        ${meta.id} \\
        --bam           ${bam} \\
        --panel-bed     ${panel_bed} \\
        --sex-rules     ${sex_rules_table} \\
        --reference     t2t \\
        --measured-on   "T2T alignment" \\
        --declared-file "${declared_file}" \\
        --declared-for  "${declared_for}" \\
        --rules-table   ${rules} \\
        --out           ${meta.id}.xy_window_qc.tsv

    # Test on the output
    check_table_cells.py --table ${meta.id}.xy_window_qc.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        qc_xy_window.py: \$(qc_xy_window.py --version | awk '{print \$NF}')
        pysam: \$(python3 -c "import pysam; print(pysam.__version__)")
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.xy_window_qc.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
