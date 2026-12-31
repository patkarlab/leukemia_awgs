/*
 * SAMPLE_SHEET_ROW
 *
 * The row of the sample sheet of one case as a table the report shows
 * (bin/sample_sheet_row.py): what the sheet states, and what the pipeline
 * does with it. The labels are rows of assets/sample_sheet_columns.tsv.
 *
 *   pipeline_info/cases/<id>/<id>.sample_sheet.tsv
 *
 * The stated blast percentage, share of tumour cells and age reach the step
 * through its environment and are on no command line. The input of the sample is a path
 * of the server and is not handed over.
 */
process SAMPLE_SHEET_ROW {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), val(values), env('STATED_BLAST_PERCENT'), env('STATED_AGE_YEARS'), env('STATED_TUMOUR_PERCENT')
    path  columns

    output:
    tuple val(meta), path("${meta.id}.sample_sheet.tsv"), emit: table
    path "versions.yml",                                  emit: versions, topic: versions

    script:
    // A quote in a free text would end the argument: it is written as '\''.
    def quoted = values.collect { pair -> "--value '" + "${pair[0]}=${pair[1]}".replace("'", "'\\''") + "'" }.join(' ')
    """
    set -euo pipefail

    sample_sheet_row.py \\
        --case    ${meta.id} \\
        --columns ${columns} \\
        ${quoted} \\
        --stated-env blast_percent=STATED_BLAST_PERCENT \\
        --stated-env age_years=STATED_AGE_YEARS \\
        --stated-env tumour_percent=STATED_TUMOUR_PERCENT \\
        --out     ${meta.id}.sample_sheet.tsv

    # Test on the output
    check_table_cells.py --table ${meta.id}.sample_sheet.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        sample_sheet_row.py: \$(sample_sheet_row.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.sample_sheet.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
