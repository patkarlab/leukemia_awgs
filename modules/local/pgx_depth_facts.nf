/*
 * PGX_DEPTH_FACTS
 *
 * Depth facts for the allele classes of the pending table that are marked
 * for them (columns depth_facts and compare_with of the table of pending
 * allele classes), for a panel whose block names the wording table of the
 * step (key pgx_depth_facts_columns). An allele class that is a change of
 * copy number has no caller on this assay and no baseline: no panel of
 * normals exists. The step puts side by side what the pipeline already
 * measured at the interval of the entry and calls nothing.
 *
 *   <id>.pgx_depth_facts.tsv   one row per fact: first the deletions of
 *                              the structural table that take in the whole
 *                              interval, with molecules and callers; the
 *                              depth of the entry
 *                              over the sub-panel and over the entry it is
 *                              compared with, in the sample and in each
 *                              run-mate; its depth on the alignment of the
 *                              calls; the row of the gene-level table and
 *                              the segments of its window; the rows of the
 *                              structural table with an end in the window;
 *                              the copy state of the selected hypothesis.
 *                              Every row reads "pending validation:
 *                              informational".
 *   <id>.pharmacogenomics.tsv  the pharmacogenomic table as it came,
 *                              completed: one new column, which holds the
 *                              facts in one line on the row of a marked
 *                              class and "." on every other row. No other
 *                              cell is changed. Published here, once, under
 *                              the name it has always had; the copy of the
 *                              step before is then an intermediate.
 *
 *   <id>.pgx_entry_deletions.tsv  one row per entry: a sentence where
 *                              junctions show a deletion of the whole
 *                              entry, else "none". The report shows it with
 *                              the entry. An entry inside a receptor locus of
 *                              the panel (key receptor_loci of its block) has
 *                              a sentence of its own.
 *
 * The step is handed the depth tables of every sample of the run, the
 * sample's own among them, and finds its own by name. A sample without a
 * gene-level table, a table of segments or a structural table hands none,
 * and the facts of that table read "not assessed". The alignment is read for
 * one thing: the molecules behind a deletion of the whole interval, which
 * the structural table counts only for the junctions the report names. The
 * sequencer's files tell the two strands of a molecule from two molecules.
 * No allele and no phenotype is read from the facts, and nothing is gated.
 * Classes come from the pending table, intervals from the panel's file of
 * gene intervals, column names and every wording from the wording table.
 *
 * The step reads the copy state from the pharmacogenomic table. When the
 * reader names another hypothesis in the sample sheet, the tables that
 * carry the copy state are written again and this step with them.
 */
process PGX_DEPTH_FACTS {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'

    input:
    // Every table is staged into a folder: the completed table has the name
    // of the table it is read from, and the tables of the run-mates must
    // not meet the sample's own under one name.
    tuple val(meta), path(table, stageAs: 'table/*'),
          path(run_gene, stageAs: 'run_gene/*'), path(run_subpanel, stageAs: 'run_subpanel/*'), path(run_calls, stageAs: 'run_calls/*'),
          path(gene_table, stageAs: 'gene/*'), path(segments, stageAs: 'segments/*'),
          path(junctions, stageAs: 'junctions/*'), path(junction_depth, stageAs: 'junction_depth/*'),
          path(bam), path(bai), path(reads, stageAs: 'sequencer/*'), path(rules, stageAs: 'evidence_rules/*'),
          path(genes_bed, stageAs: 'intervals/*'), path(wording, stageAs: 'wording/*'),
          path(loci, stageAs: 'loci/*'), path(panel_genes_bed, stageAs: 'panel_genes/*')
    path pending_table

    output:
    // The name of the table without the folder it was staged into: a new
    // file of this task, never the staged link.
    tuple val(meta), path("${table.toString().tokenize('/').last()}"), emit: table
    tuple val(meta), path("${meta.id}.pgx_depth_facts.tsv"),              emit: facts
    tuple val(meta), path("${meta.id}.pgx_entry_deletions.tsv"),          emit: entries
    path "versions.yml",                                                    emit: versions, topic: versions

    script:
    def out            = table.toString().tokenize('/').last()
    // A table that the sample does not have is not handed.
    def gene_arg       = gene_table     ? "--gene-table ${gene_table}"         : ''
    def segments_arg   = segments       ? "--segments ${segments}"             : ''
    def junctions_arg  = junctions      ? "--junctions ${junctions}"           : ''
    // Molecules are counted where the sample has a structural table and the
    // panel names evidence rules.
    def counted        = junctions && bam && rules.toString().tokenize('/').last() != 'NO_FILE'
    def molecules_arg  = counted        ? "--bam ${bam} --rules ${rules} --reads-from ${reads} --threads ${task.cpus}" : ''
    // A panel without a table of receptor loci hands none.
    def loci_arg       = loci           ? "--receptor-loci ${loci} --panel-genes-bed ${panel_genes_bed}" : ''
    def depth_arg      = junction_depth ? "--junction-depth ${junction_depth}" : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_tables.py count_junction_molecules.py evidence_rules.py
    #   strand_pairs.py type_breakends_by_orientation.py
    # The sample's own depth tables are those of the run that carry its name,
    # as PHARMACOGENOMICS writes them; the sources are named as that step
    # names them.
    pgx_depth_facts.py \\
        --sample              ${meta.id} \\
        --table               ${table} \\
        --pending-table       ${pending_table} \\
        --wording             ${wording} \\
        --genes-bed           ${genes_bed} \\
        --gene-depth          run_gene/${meta.id}.pgx_gene_depth.tsv \\
        --subpanel-depth      run_subpanel/${meta.id}.pgx_subpanel_depth.tsv \\
        --call-gene-depth     run_calls/${meta.id}.pgx_gene_depth_calls.tsv \\
        --run-gene-depth      ${run_gene} \\
        --run-subpanel-depth  ${run_subpanel} \\
        --run-call-gene-depth ${run_calls} \\
        ${gene_arg} \\
        ${segments_arg} \\
        ${junctions_arg} \\
        ${depth_arg} \\
        ${molecules_arg} \\
        --depth-source        "T2T alignment over the panel's T2T intervals (run acceptance)" \\
        --call-depth-source   "hg38 alignment, on which the calls are made" \\
        --out-table           ${out} \\
        --out-facts           ${meta.id}.pgx_depth_facts.tsv \\
        --out-entries         ${meta.id}.pgx_entry_deletions.tsv \\
        ${loci_arg}

    # Tests on the output
    check_table_cells.py --table ${out}
    check_table_cells.py --table ${meta.id}.pgx_depth_facts.tsv
    check_table_cells.py --table ${meta.id}.pgx_entry_deletions.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pgx_depth_facts.py: \$(pgx_depth_facts.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${table.toString().tokenize('/').last()} ${meta.id}.pgx_depth_facts.tsv ${meta.id}.pgx_entry_deletions.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
