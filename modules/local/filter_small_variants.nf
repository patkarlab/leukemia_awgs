// The filter of the small-variant path, after variant_filter.py of the
// targeted pipeline (bin/small_variant_filter.py): rows that stand twice
// are removed, rows of the blacklist get their reason, pairs that may be
// one event get a note, every row gets its class and its Filter label.
//
// Every threshold, word, term list and label is a row of the rules table;
// genes and residues are rows of the hotspot table; the blacklist is a
// table; where the columns of this step stand is the column table.
//
// The step fails unless the rows that come out are the rows that went in
// less those removed as duplicates, the labels add up to the rows, and the
// clinical table holds exactly the rows of the last label.

process FILTER_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    // The hotspots come with the sample: a panel may have its own.
    tuple val(meta), path(annotated), path(rules), path(hotspots)
    path  blacklist
    path  columns

    output:
    tuple val(meta), path("${meta.id}.small_variants.filtered.tsv"),       emit: all
    tuple val(meta), path("${meta.id}.small_variants.clinical.tsv"),       emit: clinical
    tuple val(meta), path("${meta.id}.small_variants.filter_labels.tsv"),  emit: counts
    tuple val(meta), path("${meta.id}.small_variants.filter_stages.tsv"),  emit: stages
    tuple val(meta), path("${meta.id}.small_variants.blacklist_hits.tsv"), emit: blacklist_hits
    path "versions.yml",                                                   emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    #   small_variant_blacklist.py
    small_variant_filter.py \\
        --table              ${annotated} \\
        --rules              ${rules} \\
        --hotspots           ${hotspots} \\
        --blacklist          ${blacklist} \\
        --columns            ${columns} \\
        --out-all            ${meta.id}.small_variants.filtered.tsv \\
        --out-clinical       ${meta.id}.small_variants.clinical.tsv \\
        --out-counts         ${meta.id}.small_variants.filter_labels.tsv \\
        --out-report         ${meta.id}.small_variants.filter_stages.tsv \\
        --out-blacklist-hits ${meta.id}.small_variants.blacklist_hits.tsv

    rows() { grep -vc '^# ' "\$1" || true; }
    n_in=\$(( \$(rows ${annotated}) - 1 ))
    n_all=\$(( \$(rows ${meta.id}.small_variants.filtered.tsv) - 1 ))
    n_clinical=\$(( \$(rows ${meta.id}.small_variants.clinical.tsv) - 1 ))
    removed=\$(awk -F'\\t' '\$1 ~ /^removed:/ { n += \$2 } END { print n + 0 }' ${meta.id}.small_variants.filter_stages.tsv)
    last=\$(awk -F'\\t' '\$1 == "label" { word = \$3 } END { print word }' ${rules})
    labelled=\$(awk -F'\\t' 'NR > 1 && \$1 != "all rows" { n += \$2 } END { print n + 0 }' ${meta.id}.small_variants.filter_labels.tsv)
    under_last=\$(awk -F'\\t' -v word="\$last" '\$1 == word { print \$2 }' ${meta.id}.small_variants.filter_labels.tsv)
    if [ "\$((n_in - removed))" -ne "\$n_all" ]; then
        echo "ERROR: \$n_in rows went in, \$removed were removed, \$n_all came out" >&2
        exit 1
    fi
    if [ "\$labelled" -ne "\$n_all" ]; then
        echo "ERROR: the labels add up to \$labelled, the table has \$n_all rows" >&2
        exit 1
    fi
    if [ "\$under_last" -ne "\$n_clinical" ]; then
        echo "ERROR: \$under_last rows are labelled \$last, the clinical table has \$n_clinical" >&2
        exit 1
    fi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        small_variant_filter.py: \$(small_variant_filter.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.filtered.tsv ${meta.id}.small_variants.clinical.tsv
    touch ${meta.id}.small_variants.filter_labels.tsv ${meta.id}.small_variants.filter_stages.tsv
    touch ${meta.id}.small_variants.blacklist_hits.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
