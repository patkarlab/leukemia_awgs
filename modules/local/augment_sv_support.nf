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
          path(nanomonsv, stageAs: 'nanomonsv_in/*')

    output:
    tuple val(meta), path("${meta.id}.leukemia_annotated.tsv"), emit: annotated
    path "versions.yml",                                  emit: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    // nanomonsv is a confirmation beside the callers. NO_FILE: it did not
    // run for this sample, and the table gets no nanomonsv column.
    def nano_arg = nanomonsv.toString().tokenize('/').last() == 'NO_FILE' ? '' :
        "--nanomonsv ${nanomonsv} --nanomonsv-tol ${params.nanomonsv_tol}"
    def savana_arg = savana_vcf.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--savana ${savana_vcf}"
    """
    augment_sv_support.py \\
        --annotated annotated_in.tsv \\
        --sniffles  ${sniffles_vcf} \\
        --cutesv    ${cutesv_vcf} \\
        --severus   ${severus_vcf} \\
        --output    ${meta.id}.leukemia_annotated.tsv \\
        --tol       ${params.support_tol} \\
        ${savana_arg} \\
        ${nano_arg}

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
