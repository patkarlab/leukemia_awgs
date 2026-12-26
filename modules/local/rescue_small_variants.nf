// Rescue of listed alleles at positions that have a copy elsewhere in the
// reference (bin/small_variant_rescue.py), after u2af1_rescue.py of the
// targeted pipeline and the merge of its rows in that pipeline's filter, in
// a long-read form: with long reads the reads of such a locus are placed,
// but part of them on the copy, where no caller looks. Each allele of the
// positions table is counted at the position and at its copy.
//
// The positions, their copies, the alleles and the names of an added row
// are rows of the positions table; the thresholds, the qualities and every
// word are rows of the rules table. No gene and no position is written
// into the pipeline.
//
// The table comes out in the clinical order of the column table with the
// column Rescue_Note on every row. A listed allele that the reads show and
// the table does not hold is added as a row; a row of the callers is never
// replaced. A second table lists the counts of every listed allele.
//
// The step stops when a row of the positions table does not fit the
// reference: another base at the position or at its copy, or flanks that
// do not agree.

process RESCUE_SMALL_VARIANTS {
    tag   "${meta.id}"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(clinical), path(bam), path(bai)
    path  fasta
    path  fai
    path  positions
    path  rules
    path  columns

    output:
    tuple val(meta), path("${meta.id}.small_variants.rescued.tsv"),       emit: table
    tuple val(meta), path("${meta.id}.small_variants.rescue_counts.tsv"), emit: counts
    path "versions.yml",                                                  emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    #   small_variant_filter.py
    #   small_variant_blacklist.py
    small_variant_rescue.py \\
        --table      ${clinical} \\
        --bam        ${bam} \\
        --fasta      ${fasta} \\
        --positions  ${positions} \\
        --rules      ${rules} \\
        --columns    ${columns} \\
        --sample     ${meta.id} \\
        --out        ${meta.id}.small_variants.rescued.tsv \\
        --out-counts ${meta.id}.small_variants.rescue_counts.tsv

    # No row of the callers may be lost, and a row is added only for a
    # listed allele: the table has the rows that came in and the rows the
    # counts table says were written.
    rows_in=\$(grep -vc '^# ' ${clinical}) || true
    rows_out=\$(grep -vc '^# ' ${meta.id}.small_variants.rescued.tsv) || true
    added=\$(awk -F'\\t' 'NR == 1 { for (i = 1; i <= NF; i++) if (\$i == "row_written") c = i } NR > 1 && \$c == "yes" { n++ } END { print n + 0 }' ${meta.id}.small_variants.rescue_counts.tsv)
    if [ "\$rows_out" -ne "\$((rows_in + added))" ]; then
        echo "the table has \$rows_out lines, expected \$rows_in and \$added added" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        small_variant_rescue.py: \$(small_variant_rescue.py --version | awk '{print \$NF}')
        pysam: \$(python3 -c 'import pysam; print(pysam.__version__)')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.rescued.tsv ${meta.id}.small_variants.rescue_counts.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
