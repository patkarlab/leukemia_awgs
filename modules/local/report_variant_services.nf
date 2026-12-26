// What four outside services say of the rows of the clinical small-variant
// table of a case, asked when its report is built (item 13 of the
// small-variant build, after the dashboard builder of
// patkarlab/nf-core-tspipe).
//
//   annotation_cache/<sample>/<sample>.variant_services.json        the answers file the report reads
//   annotation_cache/<sample>/<sample>.variant_services.status.tsv  one line per service
//   annotation_cache/<sample>/<Service>.cache.json                  the answers kept, per service
//
// The services, their addresses, time limits, pauses and the names of the
// environment variables that hold their credentials are the rows of
// assets/small_variant_services.tsv; each has a run parameter that
// switches it (the workflow hands them in as NAME=true|false). The words
// the step writes are assets/small_variant_service_rules.tsv.
//
// What leaves the server: chromosome, position, reference and alternate of
// a row, or the genomic description VariantValidator gave it. Never a
// sample label: the script is handed the table and no name. Credentials
// are read by the script from the environment the run was started in
// (bin/with_service_credentials.py); they are on no command line, in no
// task script, log or cache.
//
// The cache of a case lives outside the work directory, in the output
// folder, so that a later run in another work directory finds it. The step
// reads it there and never writes there: it writes the files anew in its
// own folder and Nextflow publishes them over the old ones. A row a
// service did not answer about is not kept, so the next task that runs
// asks again. A finished task is not run again by -resume, whatever its
// answers were: to ask again what was not assessed, give the parameter
// variant_services_ask_again another text (the day, say). What the cache
// holds is not asked twice.
//
// The step never fails because of a service: a service that is off,
// refused or out of reach leaves "not assessed" with the reason, and the
// report says so in its block.
//
// One task at a time, so that two samples do not ask a service at once.

process REPORT_VARIANT_SERVICES {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv
    maxForks 1

    input:
    tuple val(meta), path(clinical)
    path  services
    path  service_rules
    path  rules
    val   switches
    val   cache_root

    output:
    tuple val(meta), path("${meta.id}.variant_services.json"),       emit: answers
    tuple val(meta), path("${meta.id}.variant_services.status.tsv"), emit: status
    tuple val(meta), path("*.cache.json"), optional: true,           emit: cache
    path "versions.yml",                                             emit: versions, topic: versions

    script:
    def switch_args   = switches.collect { one -> "--parameter ${one}" }.join(' ')
    def endpoint_args = (params.variant_service_endpoints ?: [:])
        .findAll { name, _address -> name != 'VariantValidator' }
        .collect { name, address -> "--endpoint '${name}=${address}'" }.join(' ')
    def offline       = params.variant_services_offline ? '--offline' : ''
    """
    set -euo pipefail

    # Asked again when this text changes: ${params.variant_services_ask_again ?: 'not set'}

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    report_variant_services.py \\
        --table         ${clinical} \\
        --services      ${services} \\
        --service-rules ${service_rules} \\
        --rules         ${rules} \\
        --cache-in      '${cache_root}/${meta.id}' \\
        --cache-out     . \\
        --out-answers   ${meta.id}.variant_services.json \\
        --out-status    ${meta.id}.variant_services.status.tsv \\
        ${switch_args} ${endpoint_args} ${offline}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        report_variant_services.py: \$(report_variant_services.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.variant_services.json ${meta.id}.variant_services.status.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
