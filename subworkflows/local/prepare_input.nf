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
 *   disease_group
 *                Optional. One of the virtual panels of the panel (list
 *                panel of its table report_gene_group_notes), in either
 *                case. The report of the case opens on it and says so;
 *                every finding outside it is counted there and one click
 *                away. No step reads it but the report, and it is no part
 *                of meta. Only for a panel with a report of the case.
 *   timepoint    Optional. Free text; '18h' marks an early snapshot.
 *   notes        Optional. Free text, ignored by the pipeline.
 *   enrichment_bed_md5
 *                First eight characters of the MD5 of the target BED that
 *                was loaded in MinKNOW for this sample, from the run
 *                worksheet. REQUIRED for a panel whose block declares
 *                enrichment_beds: the file of AL_v2 has the same name at
 *                rev 5.1 and rev 5.2, so only the checksum says which
 *                targets were enriched. A value the block does not list
 *                stops the run. Optional, and only recorded, for the
 *                legacy panels.
 *   enrichment_bed
 *                Optional. The BED's file name. Recorded, never checked.
 *   minknow_report
 *                Optional. Path to MinKNOW's report_*.json for the run. The
 *                BED it names is compared with the declared checksum.
 *   sex          Optional. male or female (M or F), in either case. Where
 *                it is empty, the steps that need the sex read it from
 *                depth and say so. It is no part of meta: it reaches only
 *                the step that reads it (the pharmacogenomics table, for
 *                the entries on the X chromosome) and the copy number
 *                steps.
 *   blast_percent
 *                Optional. The stated blast percentage, a number from 0 to
 *                100. Written beside the copy number result; passed to no
 *                rule, and it sets or rejects no fit. Handed also to the
 *                multiome add-on, which takes it.
 *   tumour_percent
 *                Optional. The share of tumour cells the laboratory
 *                measured in the sample after sorting, a number above 0 up
 *                to 100. The card of the risk group takes it where the
 *                copy number fit states no share, and says so; no other
 *                step reads it, and it sets no fit.
 *   dna_index    Optional. The flow DNA index (1.00 for a normal DNA
 *                content). Written beside the copy number result with the
 *                readings it is consistent with; passed to no rule.
 *   copy_number_hypothesis
 *                Optional. The number of the hypothesis of the copy number
 *                fit that the reader takes in place of the default of the
 *                rule (3 or h3), from the sample's index of hypotheses.
 *                Empty: the default of the rule. It is no part of meta and
 *                reaches the selection step alone, so naming a hypothesis
 *                and resuming runs that step and its readers again, and no
 *                other.
 *   age_years    Optional. The age in years, a number from 0 to 130. Handed
 *                to the multiome add-on, which takes it; no step of the
 *                pipeline computes with it.
 *
 * The stated values of a sample (blast_percent, tumour_percent, dna_index,
 * age_years) are no part of meta. blast_percent, tumour_percent and
 * age_years reach a step through its environment, never on a command line,
 * and no message of this file repeats one.
 *
 * Emits also [meta, minknow_report], with the NO_FILE placeholder where the
 * sheet gives none, [meta, sex] with '' where the sheet gives none, and
 * [meta, [blast_percent, tumour_percent, dna_index, age_years]] with ''
 * for a value not given, and
 * [meta, copy_number_hypothesis] and [meta, disease_group] with '' where
 * the sheet names none.
 */

include { panelName; verifyPanelFiles; md5Hex; diseaseGroup } from './utils.nf'

workflow PREPARE_INPUT {

    main:
    if (!params.sample_sheet) {
        error "sample_sheet not set; provide --sample_sheet path/to/samples.csv"
    }

    // Every panel block's files exist and carry their declared checksums,
    // or the run stops here.
    verifyPanelFiles()

    rows = Channel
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

            // Which target BED was loaded in MinKNOW decides what this
            // sample has reads for. The sheet declares its checksum; the
            // panel block says what each accepted checksum stands for.
            def beds     = params.panels[panel].enrichment_beds
            def check    = params.panels[panel].enrichment_check ?: [:]
            def declared = (row.enrichment_bed_md5 ?: '').trim().toLowerCase()
            def sheetBed = (row.enrichment_bed ?: '').trim().replaceAll(/[^A-Za-z0-9._-]/, '_')
            def enrichment
            if (beds) {
                def key = declared.take(8)
                if (!(declared ==~ /[0-9a-f]{8,32}/) || !beds.containsKey(key)) {
                    def accepted = beds.collect { k, v -> "${k} (${v.revision}, ${v.reference} reference)" }.join('; ')
                    error "Sample '${row.sample_id}': enrichment_bed_md5 is '${declared ?: '(empty)'}'. " +
                          "Panel ${panel} needs the first eight characters of the MD5 of the target BED " +
                          "that was loaded in MinKNOW, from the run worksheet. Accepted: ${accepted}."
                }
                def bed = beds[key]
                // Eight characters are what the worksheet quotes. Where the
                // sheet gives more, all of it must match the file.
                if (declared.size() > 8 && !md5Hex(params.panels[panel][bed.bed]).startsWith(declared)) {
                    error "Sample '${row.sample_id}': enrichment_bed_md5 '${declared}' begins like the checksum of " +
                          "${bed.file_name} (${bed.revision}, ${key}) but is not that file's MD5. " +
                          "Give the first eight characters, or the whole MD5, of the BED that was loaded."
                }
                enrichment = [
                    declared       : true,
                    md5            : key,
                    revision       : bed.revision,
                    reference      : bed.reference,
                    mode           : bed.mode,
                    targets        : bed.targets,
                    file_name      : bed.file_name,
                    note           : bed.note ?: '',
                    probe          : check.probe_intervals,
                    added_targets  : check.added_targets,
                    sheet_bed_name : sheetBed,
                ]
            }
            else {
                if (declared && !(declared ==~ /[0-9a-f]{8,32}/)) {
                    error "Sample '${row.sample_id}': enrichment_bed_md5 '${declared}' is not an MD5 or its first eight characters."
                }
                enrichment = [
                    declared       : false,
                    md5            : declared.take(8),
                    revision       : 'not recorded',
                    reference      : '',
                    mode           : 'full',
                    targets        : 't2t_chr',
                    file_name      : '',
                    note           : '',
                    probe          : null,
                    added_targets  : null,
                    sheet_bed_name : sheetBed,
                ]
            }

            def meta = [
                id        : row.sample_id.trim(),
                panel     : panel,
                disease_scope : scope,
                enrichment : enrichment,
                timepoint : (row.timepoint ?: '').trim() ?: null,
                notes     : (row.notes ?: '').trim() ?: null,
            ]
            def sex = (row.sex ?: '').trim().toLowerCase()
            if (sex in ['m', 'f']) {
                sex = (sex == 'm') ? 'male' : 'female'
            }
            if (!(sex in ['', 'male', 'female'])) {
                error "Sample '${row.sample_id}': sex is '${row.sex}'. Give male or female (M or F), or leave " +
                      "the cell empty to have the sex read from depth."
            }
            // Stated values: written beside the copy number result, passed
            // to no rule. A value that is not a number stops the run here.
            def stated = [blast_percent: (row.blast_percent ?: '').trim(),
                          dna_index    : (row.dna_index ?: '').trim(),
                          age_years    : (row.age_years ?: '').trim(),
                          tumour_percent: (row.tumour_percent ?: '').trim()]
            // The messages for blast_percent, tumour_percent and age_years do
            // not repeat the cell: a stated value of a sample is written to
            // no log.
            if (stated.tumour_percent && !(stated.tumour_percent ==~ /\d+(\.\d+)?/ &&
                                           (stated.tumour_percent as BigDecimal) > 0 &&
                                           (stated.tumour_percent as BigDecimal) <= 100)) {
                error "Sample '${row.sample_id}': tumour_percent is not a number above 0 up to 100. Give one, " +
                      "or leave the cell empty."
            }
            if (stated.blast_percent && !(stated.blast_percent ==~ /\d+(\.\d+)?/ &&
                                          (stated.blast_percent as BigDecimal) <= 100)) {
                error "Sample '${row.sample_id}': blast_percent is not a number from 0 to 100. Give one, " +
                      "or leave the cell empty."
            }
            if (stated.age_years && !(stated.age_years ==~ /\d+(\.\d+)?/ &&
                                      (stated.age_years as BigDecimal) <= 130)) {
                error "Sample '${row.sample_id}': age_years is not a number from 0 to 130. Give one, " +
                      "or leave the cell empty."
            }
            if (stated.dna_index && !(stated.dna_index ==~ /\d+(\.\d+)?/ &&
                                      (stated.dna_index as BigDecimal) > 0)) {
                error "Sample '${row.sample_id}': dna_index is '${row.dna_index}'. Give a number above 0 " +
                      "(1.00 for a normal DNA content), or leave the cell empty."
            }
            // The reader's choice among the hypotheses of the copy number
            // fit. Whether the sample has a hypothesis of that number is
            // known only after the fit: the selection step checks it.
            def choice = (row.copy_number_hypothesis ?: '').trim()
            if (choice && !(choice ==~ /[hH]?[1-9][0-9]*/)) {
                error "Sample '${row.sample_id}': copy_number_hypothesis is '${row.copy_number_hypothesis}'. Give " +
                      "the number of a hypothesis of the sample's index (3 or h3), or leave the cell empty for " +
                      "the default of the rule."
            }
            def group = diseaseGroup((row.disease_group ?: '').trim(), panel, row.sample_id)
            def report = (row.minknow_report ?: '').trim()
            // checkIfExists so a bad path fails legibly at launch rather than
            // deep inside MERGE_MINKNOW.
            tuple(meta,
                  file(row.minknow_bam.trim(), checkIfExists: true),
                  report ? file(report, checkIfExists: true) : file("${projectDir}/assets/NO_FILE"),
                  sex,
                  stated,
                  choice,
                  group)
        }

    emit:
    minknow_bams    = rows.map { meta, input, _report, _sex, _stated, _choice, _group -> tuple(meta, input) }
    minknow_reports = rows.map { meta, _input, report, _sex, _stated, _choice, _group -> tuple(meta, report) }
    sample_sex      = rows.map { meta, _input, _report, sex, _stated, _choice, _group -> tuple(meta, sex) }
    stated_values   = rows.map { meta, _input, _report, _sex, stated, _choice, _group -> tuple(meta, stated) }
    copy_number_choice = rows.map { meta, _input, _report, _sex, _stated, choice, _group -> tuple(meta, choice) }
    disease_group   = rows.map { meta, _input, _report, _sex, _stated, _choice, group -> tuple(meta, group) }
}
