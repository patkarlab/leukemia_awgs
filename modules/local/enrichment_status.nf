/*
 * ENRICHMENT_STATUS
 *
 * One record per sample of the MinKNOW target BED it was enriched with and
 * what follows from it, published beside the on-target QC:
 *
 *   <sample>.enrichment_status.tsv   declared checksum, the release and
 *                                    reference it stands for, the analysis
 *                                    mode, the outcome of the checks
 *   <sample>.not_assessed.tsv        the targets that must be reported as
 *                                    not assessed for this sample
 *
 * Runs for every sample, including those on a legacy panel, whose status
 * reads "not recorded". The report reads both files, so that "nothing
 * found" and "not looked at" cannot be confused.
 *
 * Each optional input arrives in its own folder because several of them can
 * be the NO_FILE placeholder at once.
 */
process ENRICHMENT_STATUS {
    tag   "${meta.id} [${meta.enrichment.mode}]"
    label 'process_low'

    input:
    tuple val(meta), path(depth_tsv, stageAs: 'depth/*'), path(report_tsv, stageAs: 'report/*'), path(added_targets, stageAs: 'targets/*'), path(added_intervals, stageAs: 'intervals/*'), val(depth_input)

    output:
    tuple val(meta), path("${meta.id}.enrichment_status.tsv"), emit: status
    tuple val(meta), path("${meta.id}.not_assessed.tsv"),      emit: not_assessed
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    // An optional input that was not supplied arrives as the NO_FILE
    // placeholder inside its folder; compare the last path element.
    def depth_arg     = depth_tsv.toString().tokenize('/').last()       != 'NO_FILE' ? "--depth-table ${depth_tsv}"           : ''
    def report_arg    = report_tsv.toString().tokenize('/').last()      != 'NO_FILE' ? "--report-table ${report_tsv}"         : ''
    def targets_arg   = added_targets.toString().tokenize('/').last()   != 'NO_FILE' ? "--added-targets ${added_targets}"     : ''
    def intervals_arg = added_intervals.toString().tokenize('/').last() != 'NO_FILE' ? "--added-intervals ${added_intervals}" : ''
    def e = meta.enrichment
    """
    write_enrichment_status.py \\
        --sample ${meta.id} \\
        --panel ${meta.panel} \\
        --declared-md5 '${e.md5}' \\
        --revision '${e.revision}' \\
        --reference '${e.reference}' \\
        --mode ${e.mode} \\
        --bed-file-name '${e.file_name}' \\
        --sheet-bed-name '${e.sheet_bed_name}' \\
        --note '${e.note}' \\
        --depth-input '${depth_input}' \\
        ${depth_arg} ${report_arg} ${targets_arg} ${intervals_arg} \\
        --out-status ${meta.id}.enrichment_status.tsv \\
        --out-not-assessed ${meta.id}.not_assessed.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        write_enrichment_status.py: \$(write_enrichment_status.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    printf 'sample\\tpanel\\tenrichment_bed_md5\\tanalysis_mode\\n${meta.id}\\t${meta.panel}\\t${meta.enrichment.md5}\\t${meta.enrichment.mode}\\n' > ${meta.id}.enrichment_status.tsv
    printf 'sample\\tcategory\\tname\\tchrom\\tstart\\tend\\treason\\n' > ${meta.id}.not_assessed.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
