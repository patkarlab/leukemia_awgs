/*
 * Copy number read against the normals of the panel (docs/copy_number_normals/WORK_1.md on
 * design/report-layout), for a panel whose normals have been counted (params.cnv_normals, a folder
 * outside the repository; what lies in it stands in subworkflows/local/copy_number_normals.nf).
 *
 *   CNV_NORMALS_READS         counts the alignment over the fixed bins, and gives each molecule to a copy of its chromosome
 *   CNV_NORMALS_CNVKIT        CNVkit against the pooled normals
 *   CNV_NORMALS_EXOME_DEPTH   ExomeDepth, the caller inside DECoN, on the same counts (switched by params.cnv_normals_exome_depth; off)
 *   CNV_NORMALS_VERDICT       one verdict for each gene and piece of a gene, and the two copies of each chromosome arm
 *
 *   t2t/copy_number_normals/<id>/<id>.normals_cnv.tsv        the verdicts with every reading
 *   t2t/copy_number_normals/<id>/<id>.normals_cnv_regions.tsv   the same in one line for each region
 *   t2t/copy_number_normals/<id>/<id>.normals_cnv_segments.tsv  of each segment of the gene-level step whether the starting view has such a change there
 *   t2t/copy_number_normals/<id>/<id>.normals_arms.tsv       the chromosome arms
 *   t2t/copy_number_normals/<id>/<id>.normals_cnv_pool.tsv   how many normals, and whether X and Y were read
 *   t2t/copy_number_normals/<id>/<id>.normals_counts.tsv.gz  the counts, the one file a normal needs to join the pool
 *
 * It stands beside the gene-level step, which is not changed, and no other step reads it. In the report of such a sample it
 * makes the starting view, and what only the gene-level step sees stands under a button of its own.
 */
process CNV_NORMALS_READS {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_medium'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai), path(hg38_bam), path(hg38_bai), path(phased_vcf), path(phased_tbi), path(panel_bed), path(hg38_panel_bed)
    path normals
    path rules

    output:
    tuple val(meta), path("${meta.id}.normals_counts.tsv.gz"), emit: counts
    tuple val(meta), path("${meta.id}.normals_copies.tsv.gz"), emit: copies
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the commands below import, named so that a change in one
    # of them runs this step again on resume:
    #   cnv_normals.py panel_depth.py
    cnv_count.py \\
        --bam     ${bam} \\
        --bins    ${normals}/cnv_bins.tsv.gz \\
        --rules   ${rules} \\
        --threads ${task.cpus} \\
        --out     ${meta.id}.normals_counts.tsv.gz

    cnv_parents.py \\
        --bam            ${bam} \\
        --panel-bed      ${panel_bed} \\
        --hg38-bam       ${hg38_bam} \\
        --hg38-panel-bed ${hg38_panel_bed} \\
        --phased-vcf     ${phased_vcf} \\
        --rules          ${rules} \\
        --threads        ${task.cpus} \\
        --out            ${meta.id}.normals_copies.tsv.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        cnv_count.py: \$(cnv_count.py --version | awk '{print \$NF}')
        cnv_parents.py: \$(cnv_parents.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.normals_counts.tsv.gz ${meta.id}.normals_copies.tsv.gz
    echo '"${task.process}": stub' > versions.yml
    """
}

process CNV_NORMALS_CNVKIT {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_medium'
    conda params.conda_cnvkit

    input:
    tuple val(meta), path(counts), path(sex)
    path normals
    path rules
    path fasta
    path fai

    output:
    tuple val(meta), path("${meta.id}.cnr"), path("${meta.id}.cns"), path("${meta.id}.pool.tsv"), emit: read
    path "${meta.id}.cnvkit.log",                                                                 emit: log
    path "versions.yml",                                                                          emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports: cnv_normals.py
    sex=\$(awk -F'\\t' '/^#/ { next } !n { for (i = 1; i <= NF; i++) if (\$i == "sex") n = i; next } { print \$n; exit }' ${sex})
    case "\$sex" in female|male) ;; *) sex="not stated" ;; esac

    cnv_pool.py \\
        --sample     ${meta.id} \\
        --counts     ${counts} \\
        --sex        "\$sex" \\
        --bins       ${normals}/cnv_bins.tsv.gz \\
        --normals    ${normals}/normals_cnv.tsv \\
        --reference  ${fasta} \\
        --rules      ${rules} \\
        --threads    ${task.cpus} \\
        --out-prefix ${meta.id}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        cnv_pool.py: \$(cnv_pool.py --version | awk '{print \$NF}')
        cnvkit: \$(cnvkit.py version)
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cnr ${meta.id}.cns ${meta.id}.pool.tsv ${meta.id}.cnvkit.log
    echo '"${task.process}": stub' > versions.yml
    """
}

process CNV_NORMALS_EXOME_DEPTH {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_exome_depth

    input:
    tuple val(meta), path(counts), path(sex)
    path normals
    path rules

    output:
    tuple val(meta), path("${meta.id}.exome_depth.tsv"), path("${meta.id}.exome_depth.fit.tsv"), emit: calls
    path "versions.yml",                                                                         emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below calls or imports:
    #   cnv_exome_depth.R cnv_normals.py cnv_pool.py
    sex=\$(awk -F'\\t' '/^#/ { next } !n { for (i = 1; i <= NF; i++) if (\$i == "sex") n = i; next } { print \$n; exit }' ${sex})
    case "\$sex" in female|male) ;; *) sex="not stated" ;; esac

    cnv_exome_depth.py \\
        --counts     ${counts} \\
        --sex        "\$sex" \\
        --bins       ${normals}/cnv_bins.tsv.gz \\
        --normals    ${normals}/normals_cnv.tsv \\
        --rules      ${rules} \\
        --out-prefix ${meta.id}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        cnv_exome_depth.py: \$(cnv_exome_depth.py --version | awk '{print \$NF}')
        ExomeDepth: \$(Rscript --vanilla -e 'cat(as.character(packageVersion("ExomeDepth")))')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.exome_depth.tsv ${meta.id}.exome_depth.fit.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}

process CNV_NORMALS_VERDICT {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(copies), path(cnr), path(cns), path(pool), path(calls), path(fit), path(junctions, stageAs: 'junctions/*'),
          path(segments, stageAs: 'segments/*'), path(lesion_targets, stageAs: 'targets/*'), path(gene_groups, stageAs: 'groups/*')
    path normals
    path rules
    path bands

    output:
    tuple val(meta), path("${meta.id}.normals_cnv.tsv"),       emit: verdicts
    tuple val(meta), path("${meta.id}.normals_cnv_regions.tsv"), emit: regions
    tuple val(meta), path("${meta.id}.normals_cnv_segments.tsv"), emit: segments, optional: true
    tuple val(meta), path("${meta.id}.normals_arms.tsv"),      emit: arms
    tuple val(meta), path("${meta.id}.normals_cnv_pool.tsv"),  emit: pool
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    def seen  = junctions ? "--junctions ${junctions}" : ''
    def exome = calls ? "--exome-depth ${meta.id}" : ''
    def marks = (lesion_targets ? "--lesion-targets ${lesion_targets} " : '') + (gene_groups ? "--gene-groups ${gene_groups}" : '')
    def apart = segments ? "--segments ${segments} --out-segments ${meta.id}.normals_cnv_segments.tsv" : ''
    """
    set -euo pipefail

    # Scripts that the commands below import: cnv_normals.py cnv_parents.py cnv_pool.py panel_depth.py
    cnv_verdict.py \\
        --bins        ${normals}/cnv_bins.tsv.gz \\
        --exons       ${normals}/cnv_exons.tsv.gz \\
        --cnvkit      ${meta.id} ${exome} \\
        --copies      ${copies} ${seen} ${marks} ${apart} \\
        --limits      ${normals}/cnv_limits.tsv \\
        --rules       ${rules} \\
        --out         ${meta.id}.normals_cnv.tsv \\
        --out-regions ${meta.id}.normals_cnv_regions.tsv

    # imports cnv_parents.py and cnv_verdict.py too
    cnv_arms.py \\
        --bins   ${normals}/cnv_bins.tsv.gz \\
        --cnvkit ${meta.id} \\
        --copies ${copies} \\
        --bands  ${bands} \\
        --rules  ${rules} \\
        --out    ${meta.id}.normals_arms.tsv

    cp ${pool} ${meta.id}.normals_cnv_pool.tsv
    for one in ${meta.id}.normals_*.tsv; do
        check_table_cells.py --table \$one
    done

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        cnv_verdict.py: \$(cnv_verdict.py --version | awk '{print \$NF}')
        cnv_arms.py: \$(cnv_arms.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.normals_cnv.tsv ${meta.id}.normals_cnv_regions.tsv ${meta.id}.normals_cnv_segments.tsv ${meta.id}.normals_arms.tsv ${meta.id}.normals_cnv_pool.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
