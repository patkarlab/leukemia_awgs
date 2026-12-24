process AUGMENT_SV_SUPPORT {
    tag "$meta.id"
    label 'process_low'
    conda params.conda_awgs_sv

    publishDir "${params.outdir}/t2t/calls/leukemia_annotated", mode: 'copy', overwrite: true, pattern: "*.leukemia_annotated.tsv"

    input:
    // annotated staged under a different name to avoid an output-name collision
    tuple val(meta),
          path(annotated, stageAs: 'annotated_in.tsv'),
          path(sniffles_vcf),
          path(cutesv_vcf),
          path(severus_vcf),
          path(savana_vcf, stageAs: 'savana_in/*'),
          path(nanomonsv, stageAs: 'nanomonsv_in/*'),
          path(merged_vcf, stageAs: 'merged_in/*'),
          val(by_orientation),
          val(from_merged),
          path(orientation_columns, stageAs: 'orientation_columns/*')

    output:
    tuple val(meta), path("${meta.id}.leukemia_annotated.tsv"), emit: annotated
    path "versions.yml",                                  emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    // nanomonsv is a confirmation beside the callers. NO_FILE: it did not
    // run for this sample, and the table gets no nanomonsv column.
    def nano_arg = nanomonsv.toString().tokenize('/').last() == 'NO_FILE' ? '' :
        "--nanomonsv ${nanomonsv} --nanomonsv-tol ${params.nanomonsv_tol}"
    def savana_arg = savana_vcf.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--savana ${savana_vcf}"
    // junctions_by_orientation_v1 and support_from_merged_records_v1: each
    // only for a panel whose block sets the key of that name; handed in by
    // the workflow, as the switches of the merge are. Every other panel
    // searches by position alone, as before. The order of the callers is
    // the order the merge step writes its list in.
    def type_arg = by_orientation ? '--match-type' : ''
    def order = savana_arg ? 'sniffles,cutesv,severus,savana' : 'sniffles,cutesv,severus'
    def merged_arg = from_merged ? "--merged ${merged_vcf} --merged-order ${order}" : ''
    // caller_orientation_columns_v1: only for a panel whose block names
    // the table (key caller_orientation_columns), and only with the merged
    // records, which say what is in a row. NO_FILE: the table has neither
    // the columns nor the lines at its head, as before.
    def orientation_arg = (from_merged && orientation_columns.toString().tokenize('/').last() != 'NO_FILE') ?
        "--orientation-columns ${orientation_columns}" : ''
    """
    # reads a caller's record with type_breakends_by_orientation.py
    augment_sv_support.py \\
        --annotated annotated_in.tsv \\
        --sniffles  ${sniffles_vcf} \\
        --cutesv    ${cutesv_vcf} \\
        --severus   ${severus_vcf} \\
        --output    ${meta.id}.leukemia_annotated.tsv \\
        --tol       ${params.support_tol} \\
        ${savana_arg} \\
        ${nano_arg} ${type_arg} ${merged_arg} ${orientation_arg}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version 2>&1 | sed 's/Python //')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.leukemia_annotated.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
