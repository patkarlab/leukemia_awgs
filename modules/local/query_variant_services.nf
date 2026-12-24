// Outside services for the selected rows of the small-variant table
// (bin/query_variant_services.py). Only position and alleles leave the
// server. Answers go to one cache shared by all samples and runs
// (params.variant_service_cache), so a rerun needs no network;
// params.variant_services_offline forbids the network altogether.
//
// Credentials are read from the environment of the task, which the local
// executor inherits from the shell that started Nextflow. Start the run as
//     bin/with_service_credentials.py -- nextflow run ...
// to have them there. They are not parameters and never appear in this
// script. Without them the services that need one read "not assessed".
//
// One sample at a time, so that the pauses of the services table hold.

process QUERY_VARIANT_SERVICES {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv
    maxForks 1

    input:
    tuple val(meta), path(table)
    path  services_table

    output:
    tuple val(meta), path("${meta.id}.small_variants.services.tsv"), emit: table
    path "versions.yml",                                             emit: versions, topic: versions

    script:
    def endpoints = (params.variant_service_endpoints ?: [:]).collect { name, url -> "--endpoint '${name}=${url}'" }.join(' ')
    def offline   = params.variant_services_offline ? '--offline' : ''
    """
    set -euo pipefail

    query_variant_services.py \\
        --table          ${table} \\
        --out            ${meta.id}.small_variants.services.tsv \\
        --services-table ${services_table} \\
        --cache          ${params.variant_service_cache} \\
        ${endpoints} ${offline}

    if [ "\$(grep -vc '^#' ${table})" -ne "\$(grep -vc '^#' ${meta.id}.small_variants.services.tsv)" ]; then
        echo "ERROR: the row count changed" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        query_variant_services.py: \$(query_variant_services.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.services.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
