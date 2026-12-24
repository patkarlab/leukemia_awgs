process NANOMONSV {
    tag      "${meta.id}"
    label    'process_medium'

    // Confirmation layer, ported from mm-awgs-nextflow. nanomonsv calls
    // junctions on its own and filters them against a control panel of
    // normal genomes and a simple-repeat track. Its result is joined onto
    // the annotated table as extra columns. It is never merged with the
    // callers by SURVIVOR and it gates nothing: reportable status does not
    // read these columns.
    //
    // A junction nanomonsv does not report is "not confirmed", never
    // "rejected": in the myeloma validation it missed a confirmed junction
    // of two reads, and the loss is in its cluster formation, not in the
    // thresholds below.

    input:
    tuple val(meta), path(bam), path(bai)

    output:
    tuple val(meta), path("${meta.id}.nanomonsv.result.txt"), emit: result
    tuple val(meta), path("${meta.id}.nanomonsv.result.vcf"), emit: vcf
    tuple val(meta), path("${meta.id}.nanomonsv.sbnd.result.txt"), optional: true, emit: sbnd
    path "versions.yml",                                      emit: versions, topic: versions

    script:
    def repeat_arg = params.nanomonsv_simple_repeat_bed ?
        "--simple_repeat_bed ${params.nanomonsv_simple_repeat_bed}" : ''
    def panel_arg = params.nanomonsv_control_panel ?
        "--control_panel_prefix ${params.nanomonsv_control_panel}" : ''
    """
    set -euo pipefail

    nanomonsv parse \\
        ${bam} \\
        ${meta.id}

    nanomonsv get \\
        ${meta.id} \\
        ${bam} \\
        ${params.t2t_fasta} \\
        ${panel_arg} \\
        ${repeat_arg} \\
        --qv20 \\
        --processes ${task.cpus} \\
        --min_tumor_variant_read_num ${params.nanomonsv_min_read_num} \\
        --min_tumor_VAF ${params.nanomonsv_min_vaf}

    if [ ! -s "${meta.id}.nanomonsv.result.txt" ]; then
        echo "ERROR: nanomonsv produced no result file for ${meta.id}" >&2
        ls -la >&2 || true
        exit 1
    fi

    n_pass=\$(awk -F'\\t' 'NR>1 && \$NF=="PASS"' ${meta.id}.nanomonsv.result.txt | wc -l)
    n_inter=\$(awk -F'\\t' 'NR>1 && \$NF=="PASS" && \$1!=\$4' ${meta.id}.nanomonsv.result.txt | wc -l)
    echo "nanomonsv ${meta.id}: \$n_pass PASS, \$n_inter between chromosomes"

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        nanomonsv: \$(nanomonsv --version 2>&1 | grep -o '[0-9]\\+\\.[0-9]\\+\\.[0-9]\\+' | head -1)
    END_VERSIONS
    """

    stub:
    """
    printf 'Chr_1\\tPos_1\\tDir_1\\tChr_2\\tPos_2\\tDir_2\\tInserted_Seq\\tSV_ID\\tChecked_Read_Num_Tumor\\tSupporting_Read_Num_Tumor\\tSupporting_Read_Num_Tumor_HP_BP1\\tSupporting_Read_Num_Tumor_HP_BP2\\tIs_Filter\\n' \\
        > ${meta.id}.nanomonsv.result.txt
    touch ${meta.id}.nanomonsv.result.vcf
    echo '"${task.process}": stub' > versions.yml
    """
}
