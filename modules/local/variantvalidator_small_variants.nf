// VariantValidator's names for the rows of the clinical small-variant table
// (bin/small_variant_validator.py), after 17_variant_validator.py of the
// targeted pipeline: what is asked for a row, which entry of an answer is
// taken, the ten columns and the words of the warnings are that pipeline's.
// The table comes out in the clinical order of the column table.
//
// What leaves the server is one string per question: a transcript with its
// coding change, or chromosome, position and alleles, or a genomic
// description. Never a sample label. The script refuses any other string
// before it is sent.
//
// The address of the service is a row of the rules table;
// params.variant_service_endpoints.VariantValidator replaces it without a
// code change. Answers go to the cache shared by all samples and runs
// (params.variant_service_cache), so a rerun needs no network;
// params.variant_services_offline forbids the network altogether.
//
// A service that cannot be reached does not fail the step: the cells read
// "not assessed" with the reason. The step fails when the number of rows
// changes.
//
// One sample at a time, so that the pause between two requests holds.

process VARIANTVALIDATOR_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv
    maxForks 1

    input:
    tuple val(meta), path(clinical)
    path  rules
    path  columns

    output:
    tuple val(meta), path("${meta.id}.small_variants.named.tsv"),            emit: table
    tuple val(meta), path("${meta.id}.small_variants.name_requests.tsv"),    emit: requests
    path "versions.yml",                                                     emit: versions, topic: versions

    script:
    def given    = (params.variant_service_endpoints ?: [:]).VariantValidator
    def endpoint = given ? "--endpoint '${given}'" : ''
    def offline  = params.variant_services_offline ? '--offline' : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    #   small_variant_filter.py
    #   small_variant_blacklist.py
    small_variant_validator.py \\
        --table      ${clinical} \\
        --rules      ${rules} \\
        --columns    ${columns} \\
        --cache      ${params.variant_service_cache} \\
        --out        ${meta.id}.small_variants.named.tsv \\
        --out-report ${meta.id}.small_variants.name_requests.tsv \\
        ${endpoint} ${offline}

    rows() { grep -vc '^# ' "\$1" || true; }
    if [ "\$(rows ${clinical})" -ne "\$(rows ${meta.id}.small_variants.named.tsv)" ]; then
        echo "ERROR: the number of rows changed" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        small_variant_validator.py: \$(small_variant_validator.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.named.tsv ${meta.id}.small_variants.name_requests.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
