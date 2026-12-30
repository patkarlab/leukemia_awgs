process GENE_CNV {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_medium'

    input:
    tuple val(meta), path(depth), path(panel_bed), path(ref_depths), path(rules, stageAs: 'rules/*'), path(transcripts, stageAs: 'transcripts/*'), path(sex_table, stageAs: 'sex/*'), path(xy_window, stageAs: 'xy_window/*')
    path gff

    output:
    tuple val(meta), path("${meta.id}.chrom_cnv.tsv"),          emit: chrom
    tuple val(meta), path("${meta.id}.gene_cnv.tsv"),           emit: genes
    tuple val(meta), path("${meta.id}.gene_cnv_segments.tsv"),  emit: segments
    tuple val(meta), path("${meta.id}.gene_cnv_plots"),         emit: plots, optional: true
    tuple val(meta), path("${meta.id}.gene_cnv_bins.tsv.gz"),   emit: bins,  optional: true
    // The regions that could not be read, or are not read because no copy
    // is expected there. Written only when there is such a region.
    tuple val(meta), path("${meta.id}.gene_cnv_uninformative.tsv"), emit: uninformative, optional: true
    path "versions.yml",                                        emit: versions, topic: versions

    script:
    // Run on T2T: adaptive sampling enriched against that panel BED, so
    // on-target depth is defined in those coordinates.
    //
    // The depth is not counted here: PANEL_DEPTH counted each alignment once
    // (modules/local/panel_depth.nf), and the step stops where a file rests on
    // another interval file, bin size or mapping quality.
    //
    // Other samples in the run are passed as references. They are used only
    // for intragenic segments and to tell a homozygous deletion from an
    // unenriched region, both of which need a cohort; chromosome and gene
    // calls are normalised within the sample so a copy-number change in a
    // reference member cannot propagate into them.
    def refs = ref_depths.collect { "--reference-depth ${it}" }.join(' ')
    def gff_arg = gff.name != 'NO_FILE' ? "--gff ${gff}" : ''
    // The rules table of the sample's panel (key gene_cnv_rules). With it
    // every table states the reference and the per-bin table is written; a
    // panel without the key runs the step as it was.
    //
    // An input that is staged into a folder carries the folder in its name
    // (rules/NO_FILE), so the placeholder is read by the last part of the
    // path, as the other modules do (tests/test_placeholder_inputs.py).
    def with_rules = rules.toString().tokenize('/').last() != 'NO_FILE'
    def rules_arg = with_rules
        ? "--rules-table ${rules} --reference-kind ${params.gene_cnv_reference}" : ''
    // The reference transcripts of the sample's panel (key gene_transcripts):
    // the transcript on which the exons of each gene are numbered. Read only
    // with a rules table.
    def transcripts_arg = (with_rules && transcripts.toString().tokenize('/').last() != 'NO_FILE')
        ? "--reference-transcripts ${transcripts}" : ''
    // The table of SAMPLE_SEX: the copies expected on X and Y. Its regions
    // are asked for by the label of this alignment's reference. Read only
    // with a rules table; a panel without one is handed the placeholder.
    def sex_arg = (with_rules && sex_table.toString().tokenize('/').last() != 'NO_FILE')
        ? "--sex-table ${sex_table} --sex-reference t2t" : ''
    // The table of the quality step on the window of X that Y also carries
    // (QC_XY_WINDOW), of this sample: the share of the reads of such a
    // region that were kept during sequencing. Read only with a rules
    // table. Where the sample has none (the quality control was skipped, or
    // its panel has no such step) the placeholder is handed over, the step
    // uses the fallback of the rules table and every row says so.
    def xy_arg = (with_rules && xy_window.toString().tokenize('/').last() != 'NO_FILE')
        ? "--xy-window-table ${xy_window}" : ''
    """
    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   panel_labels.py gene_cnv_describe.py copy_number_tables.py sex_table.py panel_depth.py
    call_gene_cnv.py \\
        --depth      ${depth} \\
        --panel-bed  ${panel_bed} \\
        --sample     ${meta.id} \\
        --out-prefix ${meta.id} \\
        ${gff_arg} ${refs} ${rules_arg} ${transcripts_arg} ${sex_arg} ${xy_arg} \\
        --binsize                ${params.gene_cnv_binsize} \\
        --min-mapq               ${params.gene_cnv_min_mapq} \\
        --threshold              ${params.gene_cnv_threshold} \\
        --seg-z                  ${params.gene_cnv_seg_z} \\
        --min-bins               ${params.gene_cnv_min_bins} \\
        --exon-edge-tol          ${params.gene_cnv_exon_edge_tol} \\
        --min-chrom-regions      ${params.gene_cnv_min_chrom_regions} \\
        --plot-genes             ${params.gene_cnv_plot_genes}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        call_gene_cnv.py: \$(call_gene_cnv.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    def with_rules = rules.toString().tokenize('/').last() != 'NO_FILE'
    """
    touch ${meta.id}.chrom_cnv.tsv ${meta.id}.gene_cnv.tsv ${meta.id}.gene_cnv_segments.tsv
    ${with_rules ? "touch ${meta.id}.gene_cnv_bins.tsv.gz" : ''}
    mkdir -p ${meta.id}.gene_cnv_plots
    echo '"${task.process}": stub' > versions.yml
    """
}
