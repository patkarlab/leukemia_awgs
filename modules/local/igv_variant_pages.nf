// The IGV pages of the rows of the clinical table of small variants of a
// case (igv_variant_pages_v1), for a sample whose panel block says
// case_report.
//
//   igv_pages/<sample>/variants/<sample>.variants_pass.variants_pass.w<NN>.html
//   igv_pages/<sample>/variants/<sample>.variants_pass.pages.tsv
//
// Not under igv/<sample>/: IGV_SNAPSHOTS gives out that folder as a whole
// and writes it over when it publishes.
//
// The rows are those of the report's clinical table of small variants
// (variants_pass of assets/report_tables.tsv), read the way the report
// builder reads them: the rows the path keeps, the rows for a listed
// allele at a locus that has a copy in the reference, and the rows for a
// call of the tandem-duplication caller. Which rows get a page: the rows
// of the table's own starting view, in its order, until the limit of the
// junction pages (params.igv_max_events) is reached. A row beyond the
// limit gets no page; the report says so in that row and gives its
// position.
//
// The single page that IGV_SNAPSHOTS writes for the variants is made from
// the table of one caller, which is not the clinical table, and holds the
// reads once per row; the report of a case does not link it.
//
// One page per window, not one per row: rows that lie within twice
// params.igv_variant_flanking of each other share a page, which holds the
// reads once. The rows are drawn on the hg38 alignment, where the callers
// read them, and each page states that reference
// (params.reference_label_hg38).
//
// A page opens with the bases of the row igv_pages, open_flank_bp of the
// rules table of the small-variant path on each side of its window
// (params.small_variant_rules, an input of the step): a base change is read
// at a closer view than a breakend, so the row is not the one of the
// junction and duplication pages, and a change to it runs no step of the
// rearrangements again. A page
// shows the soft-clipped bases and opens at the place a link of the report
// names. The reads it packs carry no program line.
//
// The index says which page shows which row (file, row, page). The report
// builder fills the IGV column of the table from it and does not work out
// itself which page shows which row. It is written also when no page was
// drawn.
//
// The builder's folder and the asset tables of the report are inputs: the
// step reads the table's kinds, starting view and link column from them.

include { panelTablesCommand } from '../../subworkflows/local/utils.nf'

process IGV_VARIANT_PAGES {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table, stageAs: 'clinical/*'), path(hg38_bam), path(hg38_bai), path(rules, stageAs: 'page_rules/*'), val(own_names), path(own, stageAs: 'panel_tables/?/*')
    path(hg38_fasta, stageAs: 'hg38_ref/*')
    path(hg38_fai,   stageAs: 'hg38_ref/*')
    path  builder
    path  asset_tables, stageAs: 'report_assets/*'

    output:
    tuple val(meta), path("${meta.id}/variants/*"), emit: pages
    path "versions.yml",                            emit: versions, topic: versions

    script:
    def own_tables = panelTablesCommand(own_names)
    def flanking = params.igv_variant_flanking ?: 400
    def max_rows = params.igv_max_events       ?: 200
    def hg38_label = params.reference_label_hg38 ?: 'reference not stated'
    """
    set -euo pipefail
    # The builder's folder is an input of the step: nothing may be written
    # into it.
    export PYTHONDONTWRITEBYTECODE=1

    # The tables of the report that the panel of the sample has as its own,
    # laid in the place of the shared ones.
    ${own_tables}

    sources=""
    for one in clinical/*.tsv; do
        if [ -e "\$one" ]; then sources="\$sources --source variants_pass=\$one"; fi
    done

    # igv_table_pages.py with build_report.py, column_store.py,
    # event_table.py , report_config.py and table_view.py of the builder's
    # folder, and with igv_page_parts.py and evidence_rules.py and
    # small_variant_assets.py
    igv_table_pages.py \\
        --sample    ${meta.id} \\
        --table     variants_pass \\
        --builder   ${builder} \\
        --assets    report_assets \\
        \$sources \\
        --alignment "variants_pass=${hg38_bam},${hg38_fasta},${hg38_label}" \\
        --rules     ${rules} \\
        --open-rule igv_pages/open_flank_bp \\
        --flanking  ${flanking} \\
        --max-rows  ${max_rows} \\
        --out-dir   ${meta.id}/variants

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        igv_table_pages.py: \$(igv_table_pages.py --version 2>&1 | awk '{print \$NF}')
        igv_reports: \$(create_report --version 2>/dev/null || echo "unknown")
        python: \$(python3 --version | sed 's/Python //')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}/variants
    printf 'file\\trow\\tpage\\n' > ${meta.id}/variants/${meta.id}.variants_pass.pages.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
