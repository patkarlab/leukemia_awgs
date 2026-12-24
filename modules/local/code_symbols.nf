/*
 * CODE_SYMBOLS
 *
 * Runs bin/check_code_symbols.py once per run: the code of the pipeline
 * (bin/, modules/, subworkflows/, workflows/) may name no gene of the
 * panel tables, and neither the code nor the tests may carry a sample
 * label or the description of a case. A hit that is not listed in the
 * accepted-exceptions table fails the task, and with it the run.
 * PANEL_GATE holds every sample back until it has passed.
 *
 * The gene symbols are read from the gene models of every panel in
 * conf/panels.config and from the fusion dictionary, the anchor table and
 * the lesion targets.
 *
 *   code_symbols.tsv   every hit, open or accepted
 *   code_symbols.txt   the report as printed, with the number of open
 *                      exceptions
 *
 * The stub block runs the real check: it needs python3 and nothing else
 * and reads the repository's own files, so a stub run fails on code that
 * has started to name a gene.
 *
 * The code directories are staged under repo/ so that the paths the check
 * reports are the paths of the repository.
 */
process CODE_SYMBOLS {
    tag   "code"
    label 'process_low'

    input:
    path code_dirs,      stageAs: 'repo/*'
    path label_dirs,     stageAs: 'repo/*'
    path gene_beds,      stageAs: 'gene_beds/*'
    path dictionary
    path anchors
    path lesion_targets, stageAs: 'lesion_targets/*'
    path patterns
    path exceptions

    output:
    path "code_symbols.tsv", emit: report
    path "code_symbols.txt", emit: log
    path "versions.yml",     emit: versions, topic: versions

    script:
    def lesion_arg = lesion_targets.toString().tokenize('/').last() != 'NO_FILE' ? "${lesion_targets}:gene" : ''
    """
    set -euo pipefail

    check_code_symbols.py \\
        --base repo \\
        --code ${code_dirs} \\
        --labels-only ${label_dirs} \\
        --gene-bed ${gene_beds} \\
        --gene-table ${dictionary}:partner_a ${dictionary}:partner_b ${anchors}:anchor ${lesion_arg} \\
        --patterns ${patterns} \\
        --exceptions ${exceptions} \\
        --out code_symbols.tsv \\
        | tee code_symbols.txt

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        check_code_symbols.py: \$(check_code_symbols.py --version 2>&1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    def lesion_arg = lesion_targets.toString().tokenize('/').last() != 'NO_FILE' ? "${lesion_targets}:gene" : ''
    """
    set -euo pipefail

    check_code_symbols.py \\
        --base repo \\
        --code ${code_dirs} \\
        --labels-only ${label_dirs} \\
        --gene-bed ${gene_beds} \\
        --gene-table ${dictionary}:partner_a ${dictionary}:partner_b ${anchors}:anchor ${lesion_arg} \\
        --patterns ${patterns} \\
        --exceptions ${exceptions} \\
        --out code_symbols.tsv \\
        | tee code_symbols.txt

    echo '"${task.process}": stub' > versions.yml
    """
}
