/*
 * The depth of each alignment over the bins of its panel, counted once.
 *
 * PANEL_BINS    the bins of one interval file, once for each file in the run.
 * PANEL_DEPTH   the aligned bases of one alignment in each of those bins. It
 *               takes the bins from the file and makes none itself, so any
 *               other table of the same columns is counted the same way.
 *
 * GENE_CNV sets each sample against the others of the run. It used to count
 * all of their alignments again for every sample, so the work grew with the
 * square of the number of samples. It now reads these files. The head of each
 * file names the interval file by checksum, the bin size and the mapping
 * quality, and GENE_CNV stops where they are not its own
 * (bin/panel_depth.py). Nothing is rounded: the file holds a number of bases.
 *
 * Both tables stay in the work folder.
 */
process PANEL_BINS {
    tag   "${panel_bed.name}"
    label 'process_low'

    input:
    tuple val(key), path(panel_bed)

    output:
    tuple val(key), path("panel.bins.tsv"), emit: bins
    path "versions.yml",                    emit: versions, topic: versions

    script:
    """
    panel_depth.py bins \\
        --panel-bed ${panel_bed} \\
        --binsize   ${params.gene_cnv_binsize} \\
        --out       panel.bins.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        panel_depth.py: \$(panel_depth.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch panel.bins.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}

process PANEL_DEPTH {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'

    input:
    tuple val(meta), path(bam), path(bai), path(bins)

    output:
    tuple val(meta), path("${meta.id}.t2t.depth.tsv.gz"), emit: depth
    path "versions.yml",                                  emit: versions, topic: versions

    script:
    """
    panel_depth.py count \\
        --bam      ${bam} \\
        --bins     ${bins} \\
        --min-mapq ${params.gene_cnv_min_mapq} \\
        --threads  ${task.cpus} \\
        --out      ${meta.id}.t2t.depth.tsv.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        panel_depth.py: \$(panel_depth.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.t2t.depth.tsv.gz
    echo '"${task.process}": stub' > versions.yml
    """
}
