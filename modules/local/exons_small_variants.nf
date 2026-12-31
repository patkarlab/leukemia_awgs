// The rows of the table of every small-variant row that the report of a case
// carries (bin/small_variant_exons.py): those in an exon or close to one, and
// those another rule keeps (a consequence of VEP, a classification of ClinVar,
// a hotspot, a Filter that passes, a row that cannot be judged). Each row says
// which rules keep it (kept_because).
//
// The table of every row is read and stays as it is; it is published by the
// step before, with its index, and holds every row this one leaves out. No
// call, no filter and no label changes here, and the clinical table is not
// read at all.
//
// The exons are a table of the repository, derived from the annotation of the
// reference and named in its head; the margin and every word are rows of the
// rules table.
//
// A second table counts, for every Filter value, the rows that came in, those
// kept and those left out. The step stops when they do not add up, and when a
// row that is left out has a protein change, an impact other than the lowest,
// or a Filter that begins with PASS.

process EXONS_SMALL_VARIANTS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    // The hotspots come with the sample: a panel may have its own.
    tuple val(meta), path(all_rows), path(exons), path(impacts), path(hotspots)
    path  rules

    output:
    tuple val(meta), path("${meta.id}.small_variants.exons.tsv.gz"),     emit: exons
    tuple val(meta), path("${meta.id}.small_variants.exons.tsv.gz.tbi"), emit: exons_index
    tuple val(meta), path("${meta.id}.small_variants.exon_counts.tsv"),  emit: counts
    path "versions.yml",                                                 emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # The script that the command below imports. Named here so that a change in
    # it runs this step again on resume (a task is run again only for the
    # scripts of bin/ that its text names):
    #   small_variant_assets.py
    small_variant_exons.py \\
        --all-rows   ${all_rows} \\
        --exons      ${exons} \\
        --impacts    ${impacts} \\
        --hotspots   ${hotspots} \\
        --rules      ${rules} \\
        --out        ${meta.id}.small_variants.exons.tsv \\
        --out-counts ${meta.id}.small_variants.exon_counts.tsv

    # The rows are counted again, from the two files: in = kept + left out,
    # in every line of the table of counts and over the whole.
    rows_in=\$(gzip -cdf ${all_rows} | grep -vc '^# ') || true
    rows_out=\$(grep -vc '^# ' ${meta.id}.small_variants.exons.tsv) || true
    awk -F'\\t' -v came=\$((rows_in - 1)) -v kept=\$((rows_out - 1)) '
        NR == 1 { next }
        { if (\$2 != \$3 + \$4) bad = 1; before_in += in_; before_kept += kept_; in_ = \$2; kept_ = \$3 }
        END { exit (bad || in_ != came || kept_ != kept || before_in != in_ || before_kept != kept_) }' \\
        ${meta.id}.small_variants.exon_counts.tsv || {
        echo "ERROR: the rows that came in are not those kept and those left out" >&2
        exit 1
    }

    # Compressed and indexed by position (columns Chr, Start and End), as the
    # table of every row is.
    skip=\$(( \$(grep -c '^# ' ${meta.id}.small_variants.exons.tsv || true) + 1 ))
    bgzip -f ${meta.id}.small_variants.exons.tsv
    tabix -f -s 2 -b 3 -e 4 -S \$skip ${meta.id}.small_variants.exons.tsv.gz

    # Test on the output: no empty cell.
    check_table_cells.py --table ${meta.id}.small_variants.exons.tsv.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        small_variant_exons.py: \$(small_variant_exons.py --version | awk '{print \$NF}')
        check_table_cells.py: \$(check_table_cells.py --version | awk '{print \$NF}')
        tabix: \$(tabix --version | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.exons.tsv.gz ${meta.id}.small_variants.exons.tsv.gz.tbi ${meta.id}.small_variants.exon_counts.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
