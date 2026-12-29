process FOCAL_TANDEM_DUP {
    tag   "${meta.id} ${target.label}"
    label 'process_low'

    input:
    tuple val(meta), path(bam), path(bai), path(panel_bed), val(target), path(gene_model, stageAs: 'gene_model/*'), path(coding_exons, stageAs: 'coding_exons/*')
    path fasta
    path fai
    path hotspot_bed
    path simple_repeats, stageAs: 'simple_repeats/*'

    output:
    tuple val(meta), path("${meta.id}.${target.gene}.tandem_dup.tsv"), emit: tsv
    path "versions.yml",                                               emit: versions, topic: versions

    script:
    // Short internal tandem duplications, detected as CIGAR insertions and
    // confirmed against adjacent reference sequence. The gene, its size range
    // and its support threshold all come from the focal-duplication targets
    // table; the interval comes from the panel BED. No coordinate or gene
    // name is written into the pipeline.
    def hotspot_arg = hotspot_bed.name != 'NO_FILE' ? "--hotspot-bed ${hotspot_bed}" : ''
    // duplication_facts: a sample whose panel block says so comes with the
    // panel's gene model. Its table says whether each call lies inside the
    // gene itself, states the length most reads of each call carry beside
    // the length the caller states (--read-lengths), and has no empty cell,
    // which the step then tests. It also says where each call lies and how
    // its reads agree (--site-facts): whether it overlaps coding exon
    // sequence of the reference transcript of the gene, from the panel's
    // table of coding exons on this reference; whether its site lies in a
    // simple repeat of the reference, from the BED of the run; and the
    // spread of the lengths its reads carry. A table or a BED that is not
    // given comes as NO_FILE and its column reads "not assessed". Any other
    // sample comes with NO_FILE and its table is what it always was.
    def facts = gene_model.toString().tokenize('/').last() != 'NO_FILE'
    def exons_arg   = coding_exons.toString().tokenize('/').last() != 'NO_FILE' ? "--coding-exons ${coding_exons}" : ''
    def repeats_arg = simple_repeats.toString().tokenize('/').last() != 'NO_FILE' ? "--simple-repeats ${simple_repeats}" : ''
    def facts_arg = facts ? "--gene-model ${gene_model} --read-lengths --no-empty-cells --site-facts ${exons_arg} ${repeats_arg}" : ''
    def cells_check = facts ? "check_table_cells.py --table ${meta.id}.${target.gene}.tandem_dup.tsv" : ''
    """
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   panel_labels.py duplication_facts.py
    call_tandem_dup.py \\
        --bam       ${bam} \\
        --fasta     ${fasta} \\
        --gene      ${target.gene} \\
        --label     ${target.label} \\
        --panel-bed ${panel_bed} \\
        ${hotspot_arg} ${facts_arg} \\
        --sample    ${meta.id} \\
        --output    ${meta.id}.${target.gene}.tandem_dup.tsv \\
        --min-len       ${target.min_len} \\
        --max-len       ${target.max_len} \\
        --min-support   ${target.min_support} \\
        --min-mapq      ${params.focal_dup_min_mapq} \\
        --min-spanning-depth ${params.focal_dup_min_spanning_depth} \\
        --min-tandem-identity ${params.focal_dup_min_tandem_identity}
    ${cells_check}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        call_tandem_dup.py: \$(call_tandem_dup.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.${target.gene}.tandem_dup.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
