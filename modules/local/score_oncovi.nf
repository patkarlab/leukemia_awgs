// Oncogenicity scoring (OncoVI, Horak et al. 2022) of the selected rows of the
// all-rows small-variant table; every other row reads "not scored" with the
// reason. No row is removed. OncoVI is a pinned external dependency
// (params.oncovi_dir) and runs in its own environment (params.conda_oncovi).

process SCORE_ONCOVI {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_oncovi

    input:
    tuple val(meta), path(table)
    path  columns_table

    output:
    tuple val(meta), path("${meta.id}.small_variants.scored.tsv"), emit: table
    path "versions.yml",                                           emit: versions

    script:
    """
    set -euo pipefail

    score_oncovi.py \\
        --table         ${table} \\
        --out           ${meta.id}.small_variants.scored.tsv \\
        --columns-table ${columns_table} \\
        --oncovi-dir    ${params.oncovi_dir} \\
        --chunk-rows    ${params.oncovi_chunk_rows} \\
        --jobs          ${task.cpus} \\
        --workdir       .

    if [ "\$(grep -vc '^#' ${table})" -ne "\$(grep -vc '^#' ${meta.id}.small_variants.scored.tsv)" ]; then
        echo "ERROR: the row count changed" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        score_oncovi.py: \$(score_oncovi.py --version | awk '{print \$NF}')
        oncovi: \$(git -C ${params.oncovi_dir} log -1 --format='%h %cs' 2>/dev/null || echo unknown)
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.scored.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
