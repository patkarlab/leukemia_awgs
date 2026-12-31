/*
 * Panel consistency: the first gate of a run.
 *
 * A panel is described in several files (the T2T BED under two contig
 * namings, the hg38 BED, the per-gene BEDs) and the fusion tables refer to
 * it by gene name. Nothing downstream compares them, and what goes wrong
 * when they drift is silent: a dictionary row that can never be named, an
 * anchor that never fires, a gene whose reads were never enriched. Each of
 * those looks like a negative result.
 *
 * PANEL_GATE checks every panel that a sample of this run is on, once per
 * panel, and releases the samples only when every one of those checks has
 * finished without an open finding. No sample of any panel is processed
 * before that: the checks take seconds, and a run that is going to stop
 * should stop before it has started a merge. A finding is open unless it
 * is listed, with a reason, in params.panel_consistency_exceptions, or in
 * the panel's own table of exceptions. The fusion tables too are those of
 * the panel where its block names them.
 *
 * --skip_panel_consistency passes every sample straight through.
 */

include { PANEL_CONSISTENCY } from '../../modules/local/panel_consistency.nf'
include { CODE_SYMBOLS      } from '../../modules/local/code_symbols.nf'
include { panelTable; panelsForCodeCheck } from './utils.nf'

// A table of a panel, or the shared one, as a file; the placeholder where
// neither is named.
def tableFile(panel, key, shared) {
    return file(panelTable(panel, key, shared) ?: "${projectDir}/assets/NO_FILE", checkIfExists: true)
}

// The tables the check of the names in code reads the symbols from, for the
// panels in use: gene models, dictionaries, anchor tables, lesion tables,
// each file once.
def codeCheckTables(in_use) {
    def names = panelsForCodeCheck(in_use)
    return tuple(tableFiles(names, 'gene_model_t2t', null),
                 tableFiles(names, 'fusion_dictionary', params.al_fusion_dict),
                 tableFiles(names, 'fusion_anchors',    params.al_fusion_anchors),
                 tableFiles(names, 'lesion_targets',    params.al_lesion_targets)
                     ?: [file("${projectDir}/assets/NO_FILE", checkIfExists: true)])
}

// One table of several panels, each file once.
def tableFiles(names, key, shared) {
    return names.collect { name -> panelTable(name, key, shared) }.findAll()
        .collect { path -> file(path, checkIfExists: true) }.unique()
}

workflow PANEL_GATE {

    take:
    samples    // [meta, minknow_input]

    main:
    def no_file = file("${projectDir}/assets/NO_FILE")

    if (params.skip_panel_consistency) {
        released = samples
        report   = channel.empty()
        code_symbols = channel.empty()
    }
    else {
        // One element per panel in use, with the files its block names.
        panels = samples
            .map { meta, _inp -> meta.panel }
            .unique()
            .map { panel ->
                def block = params.panels[panel]
                tuple(panel, block.disease_scope,
                      file(block.t2t_chr, checkIfExists: true),
                      file(block.t2t_nc,  checkIfExists: true),
                      file(block.hg38,    checkIfExists: true),
                      block.gene_model_t2t ? file(block.gene_model_t2t, checkIfExists: true) : no_file,
                      block.hg38_genes     ? file(block.hg38_genes,     checkIfExists: true) : no_file,
                      block.targets        ? file(block.targets,        checkIfExists: true) : no_file,
                      block.anchor_windows ? file(block.anchor_windows, checkIfExists: true) : no_file,
                      tableFile(panel, 'fusion_dictionary', params.al_fusion_dict),
                      tableFile(panel, 'fusion_anchors',    params.al_fusion_anchors),
                      tableFile(panel, 'lesion_targets',    params.al_lesion_targets),
                      tableFile(panel, 'panel_consistency_exceptions', params.panel_consistency_exceptions))
            }

        PANEL_CONSISTENCY(
            panels,
            file(params.cytoband_bed_t2t, checkIfExists: true)
        )

        // The combine is the gate. collect() emits once, when the check of
        // every panel in use has succeeded; a failed check ends the run and
        // it never emits, so no sample arrives here.
        all_passed = PANEL_CONSISTENCY.out.report
            .map { panel, _tsv -> panel }
            .collect()
            .map { _panels -> true }

        // The code of the pipeline names no gene, sample or case. Checked
        // once per run; the samples wait for it as they wait for the panels.
        CODE_SYMBOLS(
            ['bin', 'modules', 'subworkflows', 'workflows'].collect { dir ->
                file("${projectDir}/${dir}", type: 'dir', checkIfExists: true) },
            [file("${projectDir}/tests", type: 'dir', checkIfExists: true)],
            samples.map { meta, _inp -> meta.panel }.unique().toSortedList()
                .map { in_use -> codeCheckTables(in_use) },
            file(params.code_scan_patterns,     checkIfExists: true),
            file(params.code_symbol_exceptions, checkIfExists: true)
        )
        code_passed = CODE_SYMBOLS.out.report.map { _tsv -> true }

        released = samples
            .combine(all_passed)
            .combine(code_passed)
            .map { meta, inp, _passed, _code -> tuple(meta, inp) }
        report = PANEL_CONSISTENCY.out.report
        code_symbols = CODE_SYMBOLS.out.report
    }

    emit:
    samples = released    // [meta, minknow_input]
    report  = report      // [panel, findings table]
    code_symbols = code_symbols   // the table of the code-symbol gate, once per run
}
