// The quality figures of a case, one row per figure with its definition, and the
// tables the report draws its pictures from (bin/qc_figures.py): depth per base
// and per region, the lengths of the reads on the panel, the whole run, the
// quality of the reads. It judges nothing; the one limit in it is
// params.qc_depth_threshold.
//
//   t2t/qc/<id>/<id>.qc_figures.tsv            the figures
//   t2t/qc/<id>/<id>.qc_region_depth.tsv       the regions in genome order
//   t2t/qc/<id>/<id>.qc_depth_curve.tsv        the panel bases at each depth
//   t2t/qc/<id>/<id>.qc_length_histogram.tsv   classes of read length
//   t2t/qc/<id>/<id>.qc_quality_histogram.tsv  classes of read quality
//
// The depth check of the enrichment gives one table for a case, and a second of
// the same name where the sequencer's files could not be measured (no index)
// and the check was repeated on the pipeline's alignment: each has its own folder.
//
// For a panel whose block names qc_figures_rules; a panel without it has the
// tables of QC_ONTARGET only.
process QC_FIGURES {
    tag      "${meta.id}"
    label    'process_low'

    input:
    tuple val(meta), path(regions), path(depth_counts), path(reads), path(run_stats), path(enrichment, stageAs: 'enrichment/?/*'), path(rules)

    output:
    tuple val(meta), path("${meta.id}.qc_figures.tsv"),           emit: figures
    tuple val(meta), path("${meta.id}.qc_region_depth.tsv"),      emit: regions
    tuple val(meta), path("${meta.id}.qc_depth_curve.tsv"),       emit: curve
    tuple val(meta), path("${meta.id}.qc_length_histogram.tsv"),  emit: lengths
    tuple val(meta), path("${meta.id}.qc_quality_histogram.tsv"), emit: qualities
    path "versions.yml",                                          emit: versions, topic: versions

    script:
    def enrichment_arg = enrichment ? "--enrichment ${enrichment}" : ''
    """
    set -euo pipefail

    qc_figures.py \\
        --case         ${meta.id} \\
        --regions      ${regions} \\
        --depth-counts ${depth_counts} \\
        --reads        ${reads} \\
        --run-stats    ${run_stats} \\
        ${enrichment_arg} \\
        --rules        ${rules} \\
        --threshold    ${params.qc_depth_threshold} \\
        --out-dir      .

    for one in ${meta.id}.qc_*.tsv; do
        check_table_cells.py --table \$one
    done

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        qc_figures.py: \$(qc_figures.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.qc_figures.tsv ${meta.id}.qc_region_depth.tsv ${meta.id}.qc_depth_curve.tsv \\
        ${meta.id}.qc_length_histogram.tsv ${meta.id}.qc_quality_histogram.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
