/*
 * PREPARE_INPUT
 *
 * Reads the sample sheet and emits [meta, minknow_input].
 *
 * Columns (header row required):
 *   sample_id    Canonical sequencing ID. No PHI.
 *   minknow_bam  Either a FOLDER of per-chunk MinKNOW BAMs (real P2i output,
 *                one BAM per ~1.5 h) or a single BAM (validation sheets).
 *                MERGE_MINKNOW concatenates a folder; a single file passes
 *                through. Point a folder column at the directory that
 *                directly contains the pass BAMs, e.g. .../bam_pass.
 *   panel        Optional. The name of a block in conf/panels.config,
 *                matched without regard to case; defaults to --panel
 *                (AL_v2). AML and ALL are the legacy panels, for
 *                reanalysis. This is what allows one run to cover a mixed
 *                batch: adaptive sampling bakes the panel into the
 *                flowcell, so samples sequenced on different flowcells
 *                legitimately carry different panels.
 *   timepoint    Optional. Free text; '18h' marks an early snapshot.
 *   notes        Optional. Free text, ignored by the pipeline.
 */

include { panelName; verifyPanelFiles } from './utils.nf'

workflow PREPARE_INPUT {

    main:
    if (!params.sample_sheet) {
        error "sample_sheet not set; provide --sample_sheet path/to/samples.csv"
    }

    // Every panel block's files exist and carry their declared checksums,
    // or the run stops here.
    verifyPanelFiles()

    minknow_bams = Channel
        .fromPath(params.sample_sheet, checkIfExists: true)
        .splitCsv(header: true, sep: ',')
        .map { row ->
            if (!row.sample_id)   { error "sample sheet row missing sample_id: ${row}" }
            if (!row.minknow_bam) { error "sample sheet row missing minknow_bam for ${row.sample_id}" }

            def panel = panelName((row.panel ?: '').trim() ?: params.panel, row.sample_id)

            // The disease scope belongs to the panel, not to its name: it
            // decides which rows of the dictionary, anchor, lesion and
            // focal-duplication tables apply to this sample.
            def scope = (params.panels[panel].disease_scope ?: '').toString().toUpperCase()
            if (!(scope in ['AML', 'ALL', 'ANY'])) {
                error "Panel '${panel}' has disease_scope '${scope}' in " +
                      "conf/panels.config; it must be AML, ALL or ANY."
            }

            def meta = [
                id        : row.sample_id.trim(),
                panel     : panel,
                disease_scope : scope,
                timepoint : (row.timepoint ?: '').trim() ?: null,
                notes     : (row.notes ?: '').trim() ?: null,
            ]
            // checkIfExists so a bad path fails legibly at launch rather than
            // deep inside MERGE_MINKNOW.
            tuple(meta, file(row.minknow_bam.trim(), checkIfExists: true))
        }

    emit:
    minknow_bams = minknow_bams
}
