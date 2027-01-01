/*
 * Stretches of the genome in which a sample shows one allele only (bin/one_allele.py; docs/ONE_ALLELE.md).
 *
 *   ONE_ALLELE_SITES        the reads with either base at the common single-base sites of the public set, from the GRCh38 alignment. It
 *                           waits for nothing else, and another choice of hypothesis does not run it again.
 *   ONE_ALLELE_STRETCHES    the stretches, with the copies from the depth, the genes of the panel and their small variants, and what the reads
 *                           say of the second allele. Seconds.
 *
 *   hg38/calls/copy_number/<id>/<id>.cn_one_allele.tsv    one row for each stretch
 *   hg38/calls/copy_number/<id>/<id>.cn_one_allele.json   how much of the genome was read, and what was left out
 *
 * No other step reads the result, and no call, tier or name of a change is made from it. The sites lie on the server
 * (params.one_allele_refs) and are checked against their checksum table.
 */
process ONE_ALLELE_SITES {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_medium'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai)
    path rules
    path refs_table

    output:
    tuple val(meta), path("${meta.id}.site_counts.npz"), emit: counts
    path "versions.yml",                                 emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    refs_state=\$(check_resource_files.py --folder ${params.one_allele_refs} --table ${refs_table})
    echo "sites of the stretches with one allele: \$refs_state" >&2

    # Scripts that the command below imports, named so that a change in one
    # of them runs this step again on resume: copy_number_tables.py
    one_allele.py count \\
        --bam     ${bam} \\
        --sites   ${params.one_allele_refs}/${params.one_allele_sites} \\
        --rules   ${rules} \\
        --threads ${task.cpus} \\
        --out     ${meta.id}.site_counts.npz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        one_allele.py: \$(one_allele.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.site_counts.npz
    echo '"${task.process}": stub' > versions.yml
    """
}

process ONE_ALLELE_STRETCHES {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(counts), path(fine_bins), path(bins_record), path(selected), path(karyotype), path(variants, stageAs: 'variants/*'), path(genes), path(marked_genes, stageAs: 'marked/*')
    path rules
    path refs_table
    path normals, stageAs: 'normals/*'

    output:
    tuple val(meta), path("${meta.id}.cn_one_allele.tsv"),  emit: table
    tuple val(meta), path("${meta.id}.cn_one_allele.json"), emit: record
    path "versions.yml",                                    emit: versions, topic: versions

    script:
    // NO_FILE stands for a table the run does not have
    def beside = [['--marked-genes', marked_genes], ['--variants', variants], ['--normals', normals]]
        .findAll { pair -> pair[1].toString().tokenize('/').last() != 'NO_FILE' }
        .collect { pair -> "${pair[0]} ${pair[1]}" }.join(' ')
    """
    set -euo pipefail

    check_resource_files.py --folder ${params.one_allele_refs} --table ${refs_table} >&2

    # Scripts that the command below imports: copy_number_tables.py
    one_allele.py read \\
        --counts      ${counts} \\
        --sites       ${params.one_allele_refs}/${params.one_allele_sites} \\
        --fine-bins   ${fine_bins} \\
        --bins-record ${bins_record} \\
        --selected    ${selected} \\
        --karyotype   ${karyotype} \\
        --genes       ${genes} ${beside} \\
        --rules       ${rules} \\
        --out         ${meta.id}.cn_one_allele.tsv \\
        --json        ${meta.id}.cn_one_allele.json

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        one_allele.py: \$(one_allele.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_one_allele.tsv ${meta.id}.cn_one_allele.json
    echo '"${task.process}": stub' > versions.yml
    """
}
