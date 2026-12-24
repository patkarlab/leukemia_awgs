// The sex of a sample, read once per sample and written as a one-line table.
// Every step whose reading depends on the sex takes this table
// (bin/sex_table.py is its reader); none reads the sex for itself.
//
// The sample sheet is followed where it gives a sex. Otherwise the sex is
// read from depth on the T2T alignment: mapped reads per base of the X and
// of the Y chromosome, each against the same figure over the autosomes
// (samtools idxstats), by the thresholds of the rules table. The reading
// from depth is written beside the sex that is followed in either case, with
// the figures it rests on, so that a disagreement can be seen.
//
// Depth reads the tumour, not the person: a gain or loss of a sex chromosome
// in the tumour cells changes the figures, and the table says so wherever
// depth decides or disagrees. A sample that depth does not decide is "not
// determined"; its sex belongs in the sample sheet.
//
// Test on the output: no empty cell.

process SAMPLE_SEX {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(t2t_bam), path(t2t_bai), val(sheet_sex)
    path  sex_rules_table

    output:
    tuple val(meta), path("${meta.id}.sample_sex.tsv"), emit: sex
    path "versions.yml",                                emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # The sample sheet where it gives a sex, otherwise depth (T2T alignment)
    samtools idxstats ${t2t_bam} > ${meta.id}.t2t_idxstats.tsv
    sample_sex.py \\
        --sample      ${meta.id} \\
        --sheet-sex   "${sheet_sex}" \\
        --idxstats    ${meta.id}.t2t_idxstats.tsv \\
        --measured-on "T2T alignment" \\
        --rules-table ${sex_rules_table} \\
        --out         ${meta.id}.sample_sex.tsv

    # Test on the output
    check_table_cells.py --table ${meta.id}.sample_sex.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        sample_sex.py: \$(sample_sex.py --version | awk '{print \$NF}')
        samtools: \$(samtools --version | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.sample_sex.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
