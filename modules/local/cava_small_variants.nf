// CAVA on the records of the small-variant path: the description of each
// change on the MANE RefSeq transcript, and for an insertion or deletion in
// a repeat the description at the other end too. Version, configuration and
// transcript catalogue are those of the targeted pipeline; configuration
// template and catalogue lie in assets/cava with the table of what was
// taken over (TAKEN_OVER.tsv).
//
// Two pins are checked before CAVA runs, and the step stops when either
// does not hold:
//   - the container image has the id params.cava_image_id;
//   - every file of the folder has the checksum of TAKEN_OVER.tsv.
//
// Docker is called as the VEP step calls it: the work directory and /goast
// are mounted, so the reference and the catalogue are read where they lie.

process CAVA_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(vcf), path(tbi)
    path  cava_dir
    path  fasta
    path  fai

    output:
    tuple val(meta), path("${meta.id}.cava.vcf.gz"), path("${meta.id}.cava.vcf.gz.tbi"), emit: vcf
    path "versions.yml",                                                               emit: versions, topic: versions

    script:
    // With -profile images the step runs in an image that holds the tool (task.container); without, it starts the tool's image itself.
    def tool = task.container ? params.image_tool : "docker run --rm --user \$(id -u):\$(id -g) -v ${params.root_mount}:${params.root_mount} -v \$(pwd):/work -w /work ${params.cava_image}"
    """
    set -euo pipefail

    image_id=${task.container ? params.cava_image_id : "\$(docker image inspect --format '{{.Id}}' ${params.cava_image})"}
    if [ "\$image_id" != "${params.cava_image_id}" ]; then
        echo "ERROR: the image ${params.cava_image} has the id \$image_id, the pin is ${params.cava_image_id}" >&2
        exit 1
    fi

    grep -v '^#' ${cava_dir}/TAKEN_OVER.tsv | tail -n +2 \\
        | awk -F'\\t' '{print \$3 "  " \$1}' > cava_files.md5
    test -s cava_files.md5
    ( cd ${cava_dir} && md5sum --quiet -c - ) < cava_files.md5

    catalogue=\$(ls ${cava_dir}/*/*.gz)
    test \$(echo "\$catalogue" | wc -l) -eq 1
    sed -e "s#__REFERENCE__#\$(readlink -f ${fasta})#" \\
        -e "s#__CATALOG__#\$(readlink -f \$catalogue)#" \\
        ${cava_dir}/cava_config.template.txt > cava_config.txt

    zcat -f ${vcf} > ${meta.id}.cava_in.vcf
    ${tool} \\
        cava -c cava_config.txt -i ${meta.id}.cava_in.vcf -o ${meta.id}.cava

    # CAVA writes <prefix>.vcf; an empty file is a failure
    test -s ${meta.id}.cava.vcf
    n_in=\$(grep -vc '^#' ${meta.id}.cava_in.vcf || true)
    n_out=\$(grep -vc '^#' ${meta.id}.cava.vcf || true)
    if [ "\$n_in" != "\$n_out" ]; then
        echo "ERROR: CAVA wrote \$n_out records for \$n_in" >&2
        exit 1
    fi
    rm -f ${meta.id}.cava_in.vcf
    bgzip -f ${meta.id}.cava.vcf
    tabix -p vcf -f ${meta.id}.cava.vcf.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        cava: \$(${tool} cava --version 2>&1 | tail -n 1)
        cava_image: "${params.cava_image} (\$image_id)"
        cava_catalogue: \$(basename \$catalogue)
    END_VERSIONS
    """

    stub:
    """
    echo | gzip > ${meta.id}.cava.vcf.gz
    touch ${meta.id}.cava.vcf.gz.tbi
    echo '"${task.process}": stub' > versions.yml
    """
}
