/*
 * ENRICHMENT_CHECK
 *
 * Confirms, before anything is realigned, that the MinKNOW target BED the
 * sample sheet declares is the one the reads were enriched with.
 *
 *   1. If the sheet gives a MinKNOW run report, the BED it names must be
 *      the file the declared checksum stands for.
 *   2. Depth over the intervals the current panel release added is compared
 *      with depth over the rest of the panel and with off-panel background.
 *      The MinKNOW target file has the same name at rev 5.1 and rev 5.2, so
 *      the reads are the only evidence of which was loaded.
 *
 * A panel whose target BED has one release only names no such intervals. The
 * depth over the panel is then compared with that of the genome outside it:
 * reads that were not enriched for the panel stop the run.
 *
 * A contradiction in either makes the script exit 3, which stops the run
 * and reports the declared checksum beside what was found. An inconclusive
 * measurement is recorded and the run continues.
 *
 * `reads` is whatever holds the alignments: the MinKNOW folder (its BAMs
 * are aligned to the NC-named reference and indexed), or a BAM with its
 * index. When the input cannot be measured (unaligned, unindexed) the table
 * says input_not_usable and the workflow repeats the check on the
 * pipeline's own T2T alignment.
 */
process ENRICHMENT_CHECK {
    tag   "${meta.id} [${meta.enrichment.md5}]"
    label 'process_low'

    input:
    tuple val(meta), path(reads, stageAs: 'input/*'), path(minknow_report, stageAs: 'report/*'), path(panel_bed), path(added_bed)
    path censat_bed
    path contig_map

    output:
    tuple val(meta), path("${meta.id}.enrichment_depth.tsv"),           emit: depth
    tuple val(meta), path("${meta.id}.enrichment_depth_intervals.tsv"), emit: intervals, optional: true
    tuple val(meta), path("${meta.id}.minknow_report_bed.tsv"),         emit: report
    path "versions.yml",                                                emit: versions, topic: versions

    script:
    // The declared checksum's mode says what the reads should show: a BED of
    // the current release enriched the added intervals, an older one did not.
    def expect     = meta.enrichment.mode == 'restricted' ? 'not_enriched' : 'enriched'
    // A panel with one release of its target BED has no such intervals: the
    // placeholder comes, and the panel is compared with what lies outside it.
    def added_arg  = added_bed.name != 'NO_FILE' ? "--added-bed ${added_bed}" : '--no-added-intervals'
    def report_arg = minknow_report.toString().tokenize('/').last() != 'NO_FILE' ? "--report ${minknow_report}" : ''
    """
    set -euo pipefail

    read_minknow_bed.py \\
        --sample ${meta.id} \\
        ${report_arg} \\
        --expected-name '${meta.enrichment.file_name}' \\
        --out ${meta.id}.minknow_report_bed.tsv

    check_enrichment_depth.py \\
        --bam input \\
        --panel-bed ${panel_bed} \\
        ${added_arg} \\
        --censat-bed ${censat_bed} \\
        --contig-map ${contig_map} \\
        --enriched-min ${params.enrichment_ratio_enriched_min} \\
        --not-enriched-max ${params.enrichment_ratio_not_enriched_max} \\
        --min-panel-depth ${params.enrichment_min_panel_depth} \\
        --declared-md5 ${meta.enrichment.md5} \\
        --expect ${expect} \\
        --allow-unusable-input \\
        --sample ${meta.id} \\
        --threads ${task.cpus} \\
        --out ${meta.id}.enrichment_depth.tsv \\
        --per-interval ${meta.id}.enrichment_depth_intervals.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        check_enrichment_depth.py: \$(check_enrichment_depth.py --version 2>&1 | awk '{print \$NF}')
        read_minknow_bed.py: \$(read_minknow_bed.py --version 2>&1 | awk '{print \$NF}')
        samtools: \$(samtools --version | head -1 | awk '{print \$2}')
    END_VERSIONS
    """

    stub:
    // A folder stands for MinKNOW output that can be measured; a single file
    // for input that cannot, which sends the sample to the repeat check on
    // the T2T alignment. The stub sheet has one of each, so a stub run
    // exercises both routes through the workflow.
    """
    first=\$(ls input | head -1)
    if [ -d "input/\$first" ] || [ "${reads instanceof List}" = "true" ]; then measured=stub; else measured=input_not_usable; fi
    printf 'sample\\tdeclared_md5\\texpected\\tmeasured\\tagreement\\tratio_added\\tratio_off_panel\\tnote\\n' > ${meta.id}.enrichment_depth.tsv
    printf '${meta.id}\\t${meta.enrichment.md5}\\t\\t%s\\tnot_checked\\t\\t\\tstub run\\n' "\$measured" >> ${meta.id}.enrichment_depth.tsv
    printf 'sample\\treport\\tbed_names_in_report\\texpected_name\\tagreement\\tnote\\n' > ${meta.id}.minknow_report_bed.tsv
    printf '${meta.id}\\t\\t\\t${meta.enrichment.file_name}\\tnot_supplied\\tstub run\\n' >> ${meta.id}.minknow_report_bed.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
