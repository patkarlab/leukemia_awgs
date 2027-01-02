// DeepSomatic in tumour-only mode over the panel BED the sample was sequenced
// with: one caller of the small-variant union (UNION_SMALL_VARIANTS). Every
// record it writes is kept; nothing is filtered here.
//
// Outputs are written at the task root: a process that declares a directory
// output beside the files inside it publishes none of them on this Nextflow
// version.

process DEEPSOMATIC {
    tag      "${meta.id}"
    label    'process_high'
    conda    params.conda_awgs_sv          // bcftools and tabix beside the tool's image

    input:
    tuple val(meta), path(bam), path(bai), path(panel_bed)

    output:
    tuple val(meta), path("${meta.id}.deepsomatic.vcf.gz"),
                     path("${meta.id}.deepsomatic.vcf.gz.tbi"), emit: vcf
    path "${meta.id}.deepsomatic.log",                          emit: log
    path "versions.yml",                                        emit: versions, topic: versions

    script:
    // With -profile images the step runs in an image that holds the tool (task.container); without, it starts the tool's image itself.
    def tool = task.container ? '' : "docker run --rm --user \$(id -u):\$(id -g) -v ${params.root_mount}:${params.root_mount} -v \$(pwd):/work -w /work ${params.deepsomatic_image}"
    def here = task.container ? '$PWD' : '/work'          // a whole path: the tool does not find its own files again by a short one
    """
    set -euo pipefail

    mkdir -p ds_tmp

    # The reference and the BED are reached through the /goast bind, as in
    # CLAIRS_TO. The tool logs one line per reference contig, so its output
    # goes to a file.
    ${tool} \\
        run_deepsomatic \\
            --model_type=${params.deepsomatic_model} \\
            --ref=${params.hg38_fasta} \\
            --reads_tumor=${bam} \\
            --sample_name_tumor=${meta.id} \\
            --regions=\$(readlink -f ${panel_bed}) \\
            --output_vcf=${here}/${meta.id}.deepsomatic.vcf.gz \\
            --intermediate_results_dir=${here}/ds_tmp \\
            --num_shards=${params.deepsomatic_threads} \\
        > ${meta.id}.deepsomatic.log 2>&1

    if [ ! -s "${meta.id}.deepsomatic.vcf.gz" ]; then
        echo "ERROR: DeepSomatic produced no VCF for ${meta.id}" >&2
        tail -50 ${meta.id}.deepsomatic.log >&2
        exit 1
    fi

    if [ ! -f "${meta.id}.deepsomatic.vcf.gz.tbi" ]; then
        tabix -p vcf -f ${meta.id}.deepsomatic.vcf.gz
    fi

    echo "[deepsomatic] \$(bcftools view -H ${meta.id}.deepsomatic.vcf.gz | wc -l) records"

    # Per-shard example files: large, and not a result.
    rm -rf ds_tmp

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        deepsomatic: \$(${tool} run_deepsomatic --version 2>&1 | awk 'END {print \$NF}')
        deepsomatic_image: ${params.deepsomatic_image}
        model: ${params.deepsomatic_model}
    END_VERSIONS
    """

    stub:
    """
    echo | gzip > ${meta.id}.deepsomatic.vcf.gz
    touch ${meta.id}.deepsomatic.vcf.gz.tbi
    echo stub > ${meta.id}.deepsomatic.log
    echo '"${task.process}": stub' > versions.yml
    """
}
