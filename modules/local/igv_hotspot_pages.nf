// The IGV pages of the hotspots of a case, for a sample whose panel block says
// case_report: the reads at each hotspot, whether or not a caller reports a
// variant there.
//
//   igv_pages/<sample>/hotspots/<sample>.hotspot_reads.hotspot_reads.w<NN>.html
//   igv_pages/<sample>/hotspots/<sample>.hotspot_reads.pages.tsv
//
// The rows are those of the report's table of the hotspots (hotspot_reads of
// assets/report_tables.tsv, written by SMALL_VARIANT_READS), read the way the
// report builder reads them. A row that is not placed has no position and gets
// no page. Everything else is as for the pages of the clinical table of small
// variants (igv_variant_pages.nf): one page per window, the same flank, the
// same opening view, the alignment to GRCh38, and the index of the pages.

include { panelTablesCommand } from '../../subworkflows/local/utils.nf'

process IGV_HOTSPOT_PAGES {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(table, stageAs: 'hotspots/*'), path(hg38_bam), path(hg38_bai), path(rules, stageAs: 'page_rules/*'), val(own_names), path(own, stageAs: 'panel_tables/?/*')
    path(hg38_fasta, stageAs: 'hg38_ref/*')
    path(hg38_fai,   stageAs: 'hg38_ref/*')
    path  builder
    path  asset_tables, stageAs: 'report_assets/*'

    output:
    tuple val(meta), path("${meta.id}/hotspots/*"), emit: pages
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

    # igv_table_pages.py with build_report.py, column_store.py,
    # event_table.py , report_config.py and table_view.py of the builder's
    # folder, and with igv_page_parts.py and evidence_rules.py and
    # small_variant_assets.py
    igv_table_pages.py \\
        --sample    ${meta.id} \\
        --table     hotspot_reads \\
        --builder   ${builder} \\
        --assets    report_assets \\
        --source    hotspot_reads=${table} \\
        --alignment "hotspot_reads=${hg38_bam},${hg38_fasta},${hg38_label}" \\
        --rules     ${rules} \\
        --open-rule igv_pages/open_flank_bp \\
        --flanking  ${flanking} \\
        --max-rows  ${max_rows} \\
        --out-dir   ${meta.id}/hotspots

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        igv_table_pages.py: \$(igv_table_pages.py --version 2>&1 | awk '{print \$NF}')
        igv_reports: \$(create_report --version 2>/dev/null || echo "unknown")
        python: \$(python3 --version | sed 's/Python //')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}/hotspots
    printf 'file\\trow\\tpage\\n' > ${meta.id}/hotspots/${meta.id}.hotspot_reads.pages.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
