// Reference calls of the germline caller over a small set of regions: a
// second, short run of the caller with its gVCF output, restricted to the
// BED it is given (the windows around the star-allele engine's positions).
// The gVCF gives a genotype with a depth where the sample is reference.
//
// Why a second run and not the gVCF option on the main run: with that option
// the caller adds a field (PL) to every record of its variant file, so the
// file is no longer identical to the one without it; the main run also takes
// several times longer and writes a gVCF of tens of GB for the whole panel.
// This run leaves CLAIR3_PHASED untouched and takes about two minutes.
//
// Same image and model as the main run. No phasing: phase is read from the
// main run's phased call file.

process CLAIR3_REFERENCE_CALLS {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai), path(regions_bed)

    output:
    tuple val(meta), path("${meta.id}.reference_calls.gvcf.gz"),
                     path("${meta.id}.reference_calls.gvcf.gz.tbi"), emit: gvcf
    path "versions.yml",                                             emit: versions, topic: versions

    script:
    // With -profile images the step runs in an image that holds the tool (task.container); without, it starts the tool's image itself.
    def tool = task.container ? params.image_tool : "docker run --rm --user \$(id -u):\$(id -g) -v ${params.root_mount}:${params.root_mount} -v \$(pwd):/work -w /work ${params.clair3_image}"
    def bundled_models = ['r1041_e82_400bps_sup_v500']
    def model_path     = bundled_models.contains(params.clair3_model_name)
        ? "/opt/models/${params.clair3_model_name}"
        : "${params.clair3_model_dir}/${params.clair3_model_name}"
    """
    set -euo pipefail
    cut -f1-3 ${regions_bed} > regions.bed
    if [ ! -s regions.bed ]; then
        echo "ERROR: no region for the reference-call run" >&2
        exit 1
    fi

    ${tool} \\
        /opt/bin/run_clair3.sh \\
            --bam_fn=${bam} \\
            --ref_fn=${params.hg38_fasta} \\
            --bed_fn=regions.bed \\
            --output=clair3_reference \\
            --threads=${task.cpus} \\
            --platform=${params.clair3_platform} \\
            --model_path=${model_path} \\
            --sample_name=${meta.id} \\
            --gvcf \\
            > clair3_reference.log 2>&1 || { tail -30 clair3_reference.log >&2; exit 1; }

    if [ ! -s clair3_reference/merge_output.gvcf.gz ]; then
        echo "ERROR: the caller wrote no gVCF" >&2
        ls -la clair3_reference/ >&2 || true
        exit 1
    fi
    cp clair3_reference/merge_output.gvcf.gz ${meta.id}.reference_calls.gvcf.gz
    tabix -f -p vcf ${meta.id}.reference_calls.gvcf.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        clair3: \$(${tool} /opt/bin/run_clair3.sh --version | awk '{print \$NF}')
        clair3_image: ${params.clair3_image}
        model: ${params.clair3_model_name}
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.reference_calls.gvcf.gz ${meta.id}.reference_calls.gvcf.gz.tbi
    echo '"${task.process}": stub' > versions.yml
    """
}
