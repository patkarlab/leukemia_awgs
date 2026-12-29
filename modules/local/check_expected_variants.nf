// Optional: every variant the laboratory expects in a sample must be a row of
// the all-rows table; the Filter label of each is reported. Runs only when
// params.expected_variants names a list (patient data, kept outside the
// repository). The task fails when an expected variant has no row.

process CHECK_EXPECTED_VARIANTS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table)
    path  expected

    output:
    tuple val(meta), path("${meta.id}.expected_variants.tsv"), emit: report
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    """
    set -uo pipefail
    check_expected_variants.py \\
        --table    ${table} \\
        --expected ${expected} \\
        --sample   ${meta.id} \\
        --out      ${meta.id}.expected_variants.tsv
    status=\$?
    echo '"${task.process}": check_expected_variants.py' > versions.yml
    if [ \$status -ne 0 ]; then
        echo "ERROR: an expected variant has no row in the all-rows table:" >&2
        grep 'NO ROW' ${meta.id}.expected_variants.tsv | cut -f2 >&2
    fi
    exit \$status
    """

    stub:
    """
    touch ${meta.id}.expected_variants.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
