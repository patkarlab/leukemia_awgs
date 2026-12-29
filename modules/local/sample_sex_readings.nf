// The readings of a sample's sex that the pipeline makes, side by side: one
// table per sample, one row per reading.
//
// The sex a sample is read with is that of SAMPLE_SEX. Three other steps
// make a reading of their own, each on other reads or by another measure:
// the counting step of the copy number fit (reads on a window of Y, hg38
// alignment), the allele step (sites that two reads cover on X, off target,
// hg38 alignment) and the gene-level step (depth of the panel's bins on X,
// T2T alignment). This step writes the four beside each other, each with its
// value, its limit, the files both come from, and whether it agrees with the
// sex followed.
//
// It decides nothing, and no step reads its table. A reading whose step did
// not run for the sample is written "not available".
//
// Test on the output: no empty cell.

process SAMPLE_SEX_READINGS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(sex_table), path(bins_record), path(two_read_bins), path(gene_bins)
    path  sex_rules_table
    path  copy_number_rules_table

    output:
    tuple val(meta), path("${meta.id}.sample_sex_readings.tsv"), emit: readings
    path "versions.yml",                                         emit: versions, topic: versions

    script:
    def record_arg   = bins_record   ? "--bins-record   ${bins_record}"   : ''
    def two_read_arg = two_read_bins ? "--two-read-bins ${two_read_bins}" : ''
    def gene_arg     = gene_bins     ? "--gene-bins     ${gene_bins}"     : ''
    """
    set -euo pipefail

    # The script reads the sex table with a helper it imports, named here
    # so that a change in it runs this task again:
    #   sex_table.py
    # The two labels are those of the pipeline's two alignments in that
    # table.
    sample_sex_readings.py \\
        --sample                  ${meta.id} \\
        --sex-table               ${sex_table} \\
        --sex-rules               ${sex_rules_table} \\
        --copy-number-rules       ${copy_number_rules_table} \\
        --copy-number-reference   hg38 \\
        --copy-number-measured-on "hg38 alignment" \\
        --gene-level-reference    t2t \\
        --gene-level-measured-on  "T2T alignment" \\
        ${record_arg} ${two_read_arg} ${gene_arg} \\
        --out                     ${meta.id}.sample_sex_readings.tsv

    # Test on the output
    check_table_cells.py --table ${meta.id}.sample_sex_readings.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        sample_sex_readings.py: \$(sample_sex_readings.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.sample_sex_readings.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
