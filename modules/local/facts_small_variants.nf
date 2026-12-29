// The two small-variant tables as they are published
// (bin/small_variant_facts.py): the table of every row, compressed and
// indexed by position, and the clinical table, plain. Each is completed to
// the columns of the column table and gains this pipeline's facts about
// the place of a row after the columns of the steps before:
//
//   panel_label, on_panel    the gene of the row is a gene of the panel BED
//   excluded_locus           the gene starts with a prefix of the table of
//                            excluded loci
//   <list>                   the gene is in a gene list of the panel block
//   in_duplicated_region,    the bases of the row overlap a region of the
//   duplicated_region_copy   table of duplicated regions of the reference,
//                            and which copy is most alike
//
// A fact feeds no rule, no filter and no label. No rule is applied here and
// no row is removed: Filter comes with the tables. A column of a step that
// was switched off is written at its place as "not assessed" with that
// reason, so that the tables have the same columns in every run.
//
// The table of duplicated regions is a run parameter: the table
// genomicSuperDups of the UCSC Genome Browser as distributed, with its
// schema file and the version file beside it. Without it the two columns
// read "not assessed".
//
// A third table counts the rows of the table of every row under each Filter
// value, in the order of the rules.

process FACTS_SMALL_VARIANTS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(all_rows), path(clinical), path(panel_bed), path(gene_list)
    path  aliases
    path  excluded_loci
    // Each in a folder of its own: a run without the table hands the same
    // placeholder three times.
    path  regions,         stageAs: 'regions/*'
    path  regions_schema,  stageAs: 'regions_schema/*'
    path  regions_version, stageAs: 'regions_version/*'
    path  rules
    path  columns

    output:
    tuple val(meta), path("${meta.id}.small_variants.all.tsv.gz"),        emit: all
    tuple val(meta), path("${meta.id}.small_variants.all.tsv.gz.tbi"),    emit: all_index
    tuple val(meta), path("${meta.id}.small_variants.pass.tsv"),          emit: pass
    tuple val(meta), path("${meta.id}.small_variants.filter_counts.tsv"), emit: counts
    path "versions.yml",                                                  emit: versions, topic: versions

    script:
    // The gene list of the panel block, where it names one.
    def list_arg = gene_list.name != 'NO_FILE' ? "--gene-list germline_role_gene=${gene_list}" : ''
    // The table of duplicated regions with its schema and its version
    // file; none when the run names no table. The table is staged into a
    // folder, so its name carries the folder: the last part is compared.
    def region_arg = regions.toString().tokenize('/').last() != 'NO_FILE'
        ? "--duplicated-regions ${regions} --duplicated-regions-schema ${regions_schema} --duplicated-regions-version ${regions_version}"
        : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    #   small_variant_filter.py
    #   small_variant_blacklist.py
    #   filter_al_somatic_candidates.py
    #   panel_labels.py
    small_variant_facts.py \\
        --all-rows      ${all_rows} \\
        --clinical      ${clinical} \\
        --panel-bed     ${panel_bed} \\
        --aliases       ${aliases} \\
        --excluded-loci ${excluded_loci} \\
        ${list_arg} \\
        ${region_arg} \\
        --rules         ${rules} \\
        --columns       ${columns} \\
        --out-all       ${meta.id}.small_variants.all.tsv \\
        --out-clinical  ${meta.id}.small_variants.pass.tsv \\
        --out-counts    ${meta.id}.small_variants.filter_counts.tsv

    # No row may be lost or gained in either table.
    for pair in "${all_rows}=${meta.id}.small_variants.all.tsv" "${clinical}=${meta.id}.small_variants.pass.tsv"; do
        rows_in=\$(grep -vc '^# ' "\${pair%%=*}") || true
        rows_out=\$(grep -vc '^# ' "\${pair##*=}") || true
        if [ "\$rows_in" -ne "\$rows_out" ]; then
            echo "ERROR: \${pair##*=} has \$rows_out lines, the table that came in \$rows_in" >&2
            exit 1
        fi
    done

    # Every row: compressed and indexed by position (columns Chr, Start and
    # End; the note lines and the header line are skipped by the index).
    cols=\$(grep -v '^# ' ${meta.id}.small_variants.all.tsv | head -1 | cut -f2-4 || true)
    if [ "\$cols" != "\$(printf 'Chr\\tStart\\tEnd')" ]; then
        echo "ERROR: columns 2 to 4 of the table of every row are not Chr, Start and End" >&2
        exit 1
    fi
    skip=\$(( \$(grep -c '^# ' ${meta.id}.small_variants.all.tsv || true) + 1 ))
    bgzip -f ${meta.id}.small_variants.all.tsv
    tabix -f -s 2 -b 3 -e 4 -S \$skip ${meta.id}.small_variants.all.tsv.gz

    # Test on the output: no empty cell in either table.
    check_table_cells.py --table ${meta.id}.small_variants.all.tsv.gz
    check_table_cells.py --table ${meta.id}.small_variants.pass.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        small_variant_facts.py: \$(small_variant_facts.py --version | awk '{print \$NF}')
        check_table_cells.py: \$(check_table_cells.py --version | awk '{print \$NF}')
        tabix: \$(tabix --version | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.small_variants.all.tsv.gz ${meta.id}.small_variants.all.tsv.gz.tbi ${meta.id}.small_variants.pass.tsv ${meta.id}.small_variants.filter_counts.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
