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
 * is listed, with a reason, in params.panel_consistency_exceptions.
 *
 * --skip_panel_consistency passes every sample straight through.
 */

include { PANEL_CONSISTENCY } from '../../modules/local/panel_consistency.nf'
include { CODE_SYMBOLS      } from '../../modules/local/code_symbols.nf'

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
                      block.anchor_windows ? file(block.anchor_windows, checkIfExists: true) : no_file)
            }

        PANEL_CONSISTENCY(
            panels,
            file(params.al_fusion_dict,    checkIfExists: true),
            file(params.al_fusion_anchors, checkIfExists: true),
            params.al_lesion_targets
                ? file(params.al_lesion_targets, checkIfExists: true)
                : no_file,
            params.panel_consistency_exceptions
                ? file(params.panel_consistency_exceptions, checkIfExists: true)
                : no_file,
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
            params.panels.values()
                .findAll { block -> block.gene_model_t2t }
                .collect { block -> file(block.gene_model_t2t, checkIfExists: true) }
                .unique(),
            file(params.al_fusion_dict,    checkIfExists: true),
            file(params.al_fusion_anchors, checkIfExists: true),
            params.al_lesion_targets
                ? file(params.al_lesion_targets, checkIfExists: true)
                : no_file,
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
