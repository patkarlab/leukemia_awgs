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
 * The gene symbols are read from the gene models of the panels in
 * conf/panels.config and from their fusion dictionaries, anchor tables and
 * lesion targets. A panel whose files lie in a folder of its own is read
 * when a sample of the run is on it.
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
// The tables that name genes, each with the column that does, for every
// panel in use; the placeholder of a table that is not used is left out.
def geneTables(dictionaries, anchors, lesion_targets) {
    return (inUse(dictionaries).collectMany { one -> ["${one}:partner_a", "${one}:partner_b"] } +
            inUse(anchors).collect { one -> "${one}:anchor" } +
            inUse(lesion_targets).collect { one -> "${one}:gene" }).join(' ')
}

def inUse(files) {
    return (files instanceof List ? files : [files]).findAll { one -> one.name != 'NO_FILE' }
}

process CODE_SYMBOLS {
    tag   "code"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    path code_dirs,      stageAs: 'repo/*'
    path label_dirs,     stageAs: 'repo/*'
    tuple path(gene_beds, stageAs: 'gene_beds/*'), path(dictionaries), path(anchors), path(lesion_targets, stageAs: 'lesion_targets/*')
    path patterns
    path exceptions

    output:
    path "code_symbols.tsv", emit: report
    path "code_symbols.txt", emit: log
    path "versions.yml",     emit: versions, topic: versions

    script:
    def gene_tables = geneTables(dictionaries, anchors, lesion_targets)
    """
    set -euo pipefail

    check_code_symbols.py \\
        --base repo \\
        --code ${code_dirs} \\
        --labels-only ${label_dirs} \\
        --gene-bed ${gene_beds} \\
        --gene-table ${gene_tables} \\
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
    def gene_tables = geneTables(dictionaries, anchors, lesion_targets)
    """
    set -euo pipefail

    check_code_symbols.py \\
        --base repo \\
        --code ${code_dirs} \\
        --labels-only ${label_dirs} \\
        --gene-bed ${gene_beds} \\
        --gene-table ${gene_tables} \\
        --patterns ${patterns} \\
        --exceptions ${exceptions} \\
        --out code_symbols.tsv \\
        | tee code_symbols.txt

    echo '"${task.process}": stub' > versions.yml
    """
}
