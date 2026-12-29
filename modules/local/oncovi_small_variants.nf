// Oncogenicity scoring (OncoVI, Horak et al. 2022) of every row of the
// clinical small-variant table (bin/small_variant_oncovi.py), after
// oncovi.py of the targeted pipeline: the same rows, the same sheet, the
// same three columns. What each cell of OncoVI's sheet is filled from is a
// row of the input table (assets/small_variant_oncovi_input.tsv).
//
// OncoVI is a pinned external dependency (params.oncovi_dir) and runs in
// its own environment (params.conda_oncovi). Before anything is scored the
// installed copy is checked against the pin table (params.oncovi_pin): the
// step fails unless it is the pinned commit, or that commit plus the
// recorded added files with their checksums. The clone is read, never
// written.
//
// A row OncoVI cannot score reads "not assessed" with the reason. The step
// fails when OncoVI stops with an error on every row, and when the number
// of rows changes.

process ONCOVI_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_oncovi

    input:
    tuple val(meta), path(table)
    path  rules
    path  columns
    path  input_columns
    path  pin_table

    output:
    tuple val(meta), path("${meta.id}.small_variants.oncovi.tsv"), emit: table
    path "versions.yml",                                           emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    clone_state=\$(check_pinned_clone.py --clone ${params.oncovi_dir} --pin ${pin_table})
    echo "OncoVI: \$clone_state" >&2

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    #   small_variant_filter.py
    #   small_variant_blacklist.py
    small_variant_oncovi.py \\
        --table         ${table} \\
        --rules         ${rules} \\
        --columns       ${columns} \\
        --input-columns ${input_columns} \\
        --oncovi-dir    ${params.oncovi_dir} \\
        --chunk-rows    ${params.oncovi_chunk_rows} \\
        --jobs          ${task.cpus} \\
        --clone-state   "\$clone_state" \\
        --workdir       . \\
        --out           ${meta.id}.small_variants.oncovi.tsv

    rows() { grep -vc '^# ' "\$1" || true; }
    if [ "\$(rows ${table})" -ne "\$(rows ${meta.id}.small_variants.oncovi.tsv)" ]; then
        echo "ERROR: the number of rows changed" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        small_variant_oncovi.py: \$(small_variant_oncovi.py --version | awk '{print \$NF}')
        oncovi: \$(GIT_OPTIONAL_LOCKS=0 git -C ${params.oncovi_dir} log -1 --format='%h %cs' 2>/dev/null || echo unknown)
        check_pinned_clone.py: \$(check_pinned_clone.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.oncovi.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
