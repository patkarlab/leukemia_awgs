/*
 * PANEL_CONSISTENCY
 *
 * Runs bin/check_panel_consistency.py with --strict on one panel: the
 * panel's BEDs against each other, and the fusion dictionary, the anchor
 * table and the lesion targets against the panel. A finding that is not
 * listed in the accepted-exceptions table fails the task, and with it the
 * run. PANEL_GATE holds every sample back until the check of each panel in
 * use has passed, so nothing has been processed when that happens.
 *
 * Runs once per panel in use, not once per sample.
 *
 *   <panel>.panel_consistency.tsv   every finding, open or accepted, with
 *                                   the reason for each accepted one
 *   <panel>.panel_consistency.txt   the report as printed
 *
 * The stub block runs the real check. It needs python3 and nothing else,
 * takes about a second, and reads the repository's own assets, so a stub
 * run (and the stub-run workflow on GitHub) fails on a dictionary or BED
 * that has drifted, which is the point of having the check.
 *
 * Each optional input arrives in its own folder because several of them can
 * be the NO_FILE placeholder at once.
 *
 * The cytoband BED places each dictionary partner on a chromosome arm, so
 * that the name of every row can be checked against where its partners lie.
 *
 * The anchor windows file is the panel block's anchor_windows; a panel
 * without that key sends the placeholder and the check is not made.
 */
process PANEL_CONSISTENCY {
    tag   "${panel}"
    label 'process_low'

    input:
    tuple val(panel), val(scope), path(t2t_chr), path(t2t_nc), path(hg38), path(gene_model, stageAs: 'gene_model/*'), path(hg38_gene_model, stageAs: 'hg38_gene_model/*'), path(targets, stageAs: 'targets/*'), path(windows, stageAs: 'anchor_windows/*')
    path dictionary
    path anchors
    path lesion_targets, stageAs: 'lesion_targets/*'
    path exceptions,     stageAs: 'exceptions/*'
    path cytobands

    output:
    tuple val(panel), path("${panel}.panel_consistency.tsv"), emit: report
    path "${panel}.panel_consistency.txt",                    emit: log
    path "versions.yml",                                      emit: versions, topic: versions

    script:
    // An optional input that was not supplied arrives as the NO_FILE
    // placeholder inside its folder; compare the last path element.
    def window_arg  = windows.toString().tokenize('/').last()         != 'NO_FILE' ? "--anchor-windows ${windows}"          : ''
    def gene_arg    = gene_model.toString().tokenize('/').last()      != 'NO_FILE' ? "--gene-model ${gene_model}"           : ''
    def hgene_arg   = hg38_gene_model.toString().tokenize('/').last() != 'NO_FILE' ? "--hg38-gene-model ${hg38_gene_model}" : ''
    def targets_arg = targets.toString().tokenize('/').last()         != 'NO_FILE' ? "--targets ${targets}"                 : ''
    def lesion_arg  = lesion_targets.toString().tokenize('/').last()  != 'NO_FILE' ? "--lesion-targets ${lesion_targets}"   : ''
    def except_arg  = exceptions.toString().tokenize('/').last()      != 'NO_FILE' ? "--exceptions ${exceptions}"           : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   panel_labels.py
    check_panel_consistency.py \\
        --panel ${panel} \\
        --disease-scope ${scope} \\
        --t2t-chr ${t2t_chr} \\
        --t2t-nc ${t2t_nc} \\
        --hg38 ${hg38} \\
        ${gene_arg} ${hgene_arg} ${targets_arg} \\
        --dictionary-table ${dictionary} \\
        --anchors ${anchors} \\
        ${lesion_arg} ${except_arg} \\
        --cytobands ${cytobands} ${window_arg} \\
        --strict \\
        --out ${panel}.panel_consistency.tsv \\
        | tee ${panel}.panel_consistency.txt

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        check_panel_consistency.py: \$(check_panel_consistency.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    def window_arg  = windows.toString().tokenize('/').last()         != 'NO_FILE' ? "--anchor-windows ${windows}"          : ''
    def gene_arg    = gene_model.toString().tokenize('/').last()      != 'NO_FILE' ? "--gene-model ${gene_model}"           : ''
    def hgene_arg   = hg38_gene_model.toString().tokenize('/').last() != 'NO_FILE' ? "--hg38-gene-model ${hg38_gene_model}" : ''
    def targets_arg = targets.toString().tokenize('/').last()         != 'NO_FILE' ? "--targets ${targets}"                 : ''
    def lesion_arg  = lesion_targets.toString().tokenize('/').last()  != 'NO_FILE' ? "--lesion-targets ${lesion_targets}"   : ''
    def except_arg  = exceptions.toString().tokenize('/').last()      != 'NO_FILE' ? "--exceptions ${exceptions}"           : ''
    """
    set -euo pipefail

    check_panel_consistency.py \\
        --panel ${panel} \\
        --disease-scope ${scope} \\
        --t2t-chr ${t2t_chr} \\
        --t2t-nc ${t2t_nc} \\
        --hg38 ${hg38} \\
        ${gene_arg} ${hgene_arg} ${targets_arg} \\
        --dictionary-table ${dictionary} \\
        --anchors ${anchors} \\
        ${lesion_arg} ${except_arg} \\
        --cytobands ${cytobands} ${window_arg} \\
        --strict \\
        --out ${panel}.panel_consistency.tsv \\
        | tee ${panel}.panel_consistency.txt

    echo '"${task.process}": stub (the check itself is real)' > versions.yml
    """
}
