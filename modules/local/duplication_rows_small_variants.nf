// The calls of the tandem-duplication caller that stand in the starting
// view of the duplications table, written as rows of the clinical
// small-variant table (bin/small_variant_duplications.py), after
// flt3_to_variants.py of the targeted pipeline, for every target of the
// duplication targets table that is read as an insertion.
//
// Which calls enter is decided by the rules of the duplications table
// (column default_view of the caller's table), not here. Gene, label and
// lengths come from the caller's table and the targets table; every word
// and number of this step is a row of the rules table. No gene and no
// position is written into the pipeline.
//
// The table comes out in the clinical order of the column table with the
// columns HGVS_ITD and Confirmed_by_duplication_caller on every row. A row
// of the general callers that describes the same duplication is marked; no
// row is removed. HGVS_ITD is written from the reads of the call when they
// agree on one sequence, and VariantValidator is asked about that sequence
// by chromosome, position and alleles, through the cache all samples and
// runs share, as in VARIANTVALIDATOR_SMALL_VARIANTS. Never a sample label.
//
// The reads are read again with the mapping quality the caller was run
// with (params.focal_dup_min_mapq).
//
// One sample at a time, so that the pause between two requests holds.

process DUPLICATION_ROWS_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv
    maxForks 1

    input:
    tuple val(meta), path(clinical), path(bam), path(bai), path(tandem, stageAs: 'tandem/*')
    path  fasta
    path  fai
    path  targets
    val   reference_name
    path  rules
    path  columns

    output:
    tuple val(meta), path("${meta.id}.small_variants.with_duplications.tsv"), emit: table
    tuple val(meta), path("${meta.id}.small_variants.duplication_rows.tsv"),  emit: report
    path "versions.yml",                                                      emit: versions, topic: versions

    script:
    def given    = (params.variant_service_endpoints ?: [:]).VariantValidator
    def endpoint = given ? "--endpoint '${given}'" : ''
    // Nothing is sent when the run forbids the network, or when the step
    // that asks VariantValidator for the other rows is switched off.
    def offline  = (params.variant_services_offline || params.skip_variantvalidator) ? '--offline' : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    #   small_variant_filter.py
    #   small_variant_blacklist.py
    #   small_variant_validator.py
    #   call_tandem_dup.py
    #   panel_labels.py
    #   duplication_facts.py
    # the tables of the caller for this sample; none is a table without calls
    shopt -s nullglob
    tables=(tandem/*.tandem_dup.tsv)
    small_variant_duplications.py \\
        --table          ${clinical} \\
        --tandem         "\${tables[@]}" \\
        --targets        ${targets} \\
        --reference-name ${reference_name} \\
        --bam            ${bam} \\
        --fasta          ${fasta} \\
        --min-mapq       ${params.focal_dup_min_mapq} \\
        --rules          ${rules} \\
        --columns        ${columns} \\
        --sample         ${meta.id} \\
        --cache          ${params.variant_service_cache} \\
        --out            ${meta.id}.small_variants.with_duplications.tsv \\
        --out-report     ${meta.id}.small_variants.duplication_rows.tsv \\
        ${endpoint} ${offline}

    # No row may be lost, and a row is added only for a call: the table has
    # the rows that came in and one for each row of the step's own table.
    rows_in=\$(grep -vc '^# ' ${clinical}) || true
    rows_out=\$(grep -vc '^# ' ${meta.id}.small_variants.with_duplications.tsv) || true
    added=\$(( \$(wc -l < ${meta.id}.small_variants.duplication_rows.tsv) - 1 ))
    if [ "\$rows_out" -ne "\$((rows_in + added))" ]; then
        echo "the table has \$rows_out lines, expected \$rows_in and \$added added" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        small_variant_duplications.py: \$(small_variant_duplications.py --version | awk '{print \$NF}')
        pysam: \$(python3 -c 'import pysam; print(pysam.__version__)')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.with_duplications.tsv ${meta.id}.small_variants.duplication_rows.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
