// The IGV pages of the duplications of a case (igv_duplication_pages_v1),
// for a sample whose panel block says case_report.
//
//   igv_pages/<sample>/duplications/<sample>.duplications.<kind>.w<NN>.html
//   igv_pages/<sample>/duplications/<sample>.duplications.pages.tsv
//
// Not under igv/<sample>/: IGV_SNAPSHOTS gives out that folder as a whole
// and writes it over when it publishes, so a file another step had put
// there is gone, or not, by which of the two finished first.
//
// The rows are those of the report's table of duplications
// (assets/report_tables.tsv): the tables of the tandem caller and of the
// intragenic caller, read the way the report builder reads them. Which rows
// get a page: the rows of the table's own starting view first, then the
// rows that assets/report_page_rules.tsv names for the table (a duplication
// inside the gene its row is named for), until the limit of the junction
// pages (params.igv_max_events) is reached. No other row gets a page.
//
// One page per window, not one per row: rows that lie within twice the
// flank of each other share a page, which holds the reads once. The single
// page that IGV_SNAPSHOTS writes for a panel without the report holds the
// reads once per row, and is some hundred megabytes for a sample with a
// hundred rows at one exon; it is not made for a sample of this step.
//
// Each caller's rows are drawn on the alignment the caller read: the
// tandem rows on hg38, the intragenic rows on T2T. Each page states the
// reference it is on (params.reference_label_hg38, params.reference_label_t2t).
//
// A page opens with the bases of the rules row igv_open_flank_bp on each
// side of its window (the rules table of the panel, an input of the step),
// shows the soft-clipped bases, and opens at the place a link of the report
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

process IGV_DUPLICATION_PAGES {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(tandem, stageAs: 'tandem/*'), path(intragenic, stageAs: 'intragenic/*'), path(t2t_bam), path(t2t_bai), path(hg38_bam), path(hg38_bai), path(rules, stageAs: 'page_rules/*'), val(own_names), path(own, stageAs: 'panel_tables/?/*')
    path(t2t_fasta,  stageAs: 't2t_ref/*')
    path(t2t_fai,    stageAs: 't2t_ref/*')
    path(hg38_fasta, stageAs: 'hg38_ref/*')
    path(hg38_fai,   stageAs: 'hg38_ref/*')
    path  builder
    path  asset_tables, stageAs: 'report_assets/*'

    output:
    tuple val(meta), path("${meta.id}/duplications/*"), emit: pages
    path "versions.yml",                                emit: versions, topic: versions

    script:
    def own_tables = panelTablesCommand(own_names)
    def flanking = params.igv_flanking   ?: 5000
    def max_rows = params.igv_max_events ?: 200
    def t2t_label  = params.reference_label_t2t  ?: 'reference not stated'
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
    for one in tandem/*.tsv; do
        if [ -e "\$one" ]; then sources="\$sources --source tandem_duplications=\$one"; fi
    done
    for one in intragenic/*.tsv; do
        if [ -e "\$one" ]; then sources="\$sources --source intragenic_duplications=\$one"; fi
    done

    # igv_table_pages.py with build_report.py, column_store.py,
    # event_table.py , report_config.py and table_view.py of the builder's
    # folder, and with igv_page_parts.py and evidence_rules.py and
    # small_variant_assets.py
    igv_table_pages.py \\
        --sample   ${meta.id} \\
        --table    duplications \\
        --builder  ${builder} \\
        --assets   report_assets \\
        \$sources \\
        --alignment "tandem_duplications=${hg38_bam},${hg38_fasta},${hg38_label}" \\
        --alignment "intragenic_duplications=${t2t_bam},${t2t_fasta},${t2t_label}" \\
        --rules    ${rules} \\
        --flanking ${flanking} \\
        --max-rows ${max_rows} \\
        --out-dir  ${meta.id}/duplications

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        igv_table_pages.py: \$(igv_table_pages.py --version 2>&1 | awk '{print \$NF}')
        igv_reports: \$(create_report --version 2>/dev/null || echo "unknown")
        python: \$(python3 --version | sed 's/Python //')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}/duplications
    printf 'file\\trow\\tpage\\n' > ${meta.id}/duplications/${meta.id}.duplications.pages.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
