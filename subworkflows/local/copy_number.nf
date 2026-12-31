// Copy number of the whole genome: ploidy, purity and allele state, for the
// samples of a panel whose block sets copy_number_fit, while
// params.copy_number is true (its own switch).
//
//   COPY_NUMBER_BINS              per sample: reads per 1 Mb bin, corrected
//   COPY_NUMBER_FINE_BINS         per sample: the same per 100 kb bin, for the
//                                 drawing of the report alone
//   COPY_NUMBER_ALLELES           per sample: two-read counts off target,
//                                 read counts at population sites on target
//   COPY_NUMBER_CANDIDATE_BINS    per panel, across the samples of the run:
//                                 bins equally low in every sample (listed
//                                 for review, they stay in the fit)
//   COPY_NUMBER_EXCLUDED_WINDOWS  per panel, across the samples of the run:
//                                 panel windows with too few heterozygous
//                                 sites in every sample (left out of the
//                                 allele readings)
//   COPY_NUMBER_FIT               per sample: the hypotheses, each a complete
//                                 result, and the default with what decided
//   COPY_NUMBER_PLOT              per sample: one picture per hypothesis
//   COPY_NUMBER_SELECT            per sample: the hypothesis that later steps
//                                 read (the default of the rule, or the one
//                                 the reader names in the sample sheet), with
//                                 the record of which it is and who chose it
//   COPY_NUMBER_RUN_MATES         per sample, across the samples of the run on
//                                 its panel: in how many run-mates each
//                                 stretch and each arm is of one parent at
//                                 unchanged copies (facts beside the rows;
//                                 nothing reads them)
//   COPY_NUMBER_CROSSCHECK        per sample: the selected hypothesis beside
//                                 the segments of R ichorCNA, region by
//                                 region; the first reader of the selection
//
// The fit of a sample waits for the two lists of its panel, so it starts
// when every sample of the panel has been counted.
//
// The sex of a sample comes from the table of SAMPLE_SEX, which the top
// workflow runs once per sample; the counting step takes that table. A run
// without the T2T alignment has no such table: the counting step is then
// given the sex of the sample sheet, as it was before that step existed.
//
// The sex of the sample sheet and the stated values (blast percentage, flow
// DNA index) travel as values of their own, keyed by sample id: they are no
// part of the sample's meta, so no other step depends on them. The stated
// values are written beside the result and are passed to no rule.
//
// The reader's choice of a hypothesis travels the same way and is an input
// of COPY_NUMBER_SELECT alone: a changed choice runs the selection and the
// steps that read it again, and neither the counting nor the fit.
//
// R ichorCNA (ICHORCNA in the hg38 track) keeps running unchanged beside
// these steps. Its segment file is read by the cross-check and by nothing
// else here; where it was not run, or gave no segment file, the cross-check
// table says so.

include { COPY_NUMBER_BINS             } from '../../modules/local/copy_number_bins.nf'
include { COPY_NUMBER_FINE_BINS        } from '../../modules/local/copy_number_fine_bins.nf'
include { COPY_NUMBER_CANDIDATE_BINS   } from '../../modules/local/copy_number_bins.nf'
include { COPY_NUMBER_ALLELES          } from '../../modules/local/copy_number_alleles.nf'
include { COPY_NUMBER_EXCLUDED_WINDOWS } from '../../modules/local/copy_number_alleles.nf'
include { COPY_NUMBER_FIT              } from '../../modules/local/copy_number_fit.nf'
include { COPY_NUMBER_PLOT             } from '../../modules/local/copy_number_plot.nf'
include { COPY_NUMBER_SELECT           } from '../../modules/local/copy_number_select.nf'
include { COPY_NUMBER_RUN_MATES        } from '../../modules/local/copy_number_run_mates.nf'
include { COPY_NUMBER_CROSSCHECK       } from '../../modules/local/copy_number_crosscheck.nf'
include { panelPath; panelTable        } from './utils.nf'

workflow COPY_NUMBER {

    take:
    hg38_bam_bai    // meta, bam, bai
    sheet_sex       // meta, sex as the sample sheet gives it: male, female or ''
    sample_sex      // meta, the one-line table of SAMPLE_SEX; empty in a run without the T2T alignment
    stated_values   // meta, [blast_percent: '..', dna_index: '..', age_years: '..'] as the sample sheet gives them
    reader_choice   // meta, the hypothesis the reader names in the sample sheet ('3', 'h3') or ''
    ichorcna_seg    // meta, segment file of R ichorCNA; empty where it was not run

    main:
    rules       = file(params.copy_number_rules,           checkIfExists: true)
    exclude     = [file(params.copy_number_exclude,      checkIfExists: true),
                   file(params.copy_number_exclude_bins, checkIfExists: true)]
    refs_table  = file(params.copy_number_reference_files, checkIfExists: true)
    level_files = file(params.copy_number_two_read_level_files, checkIfExists: true)
    classes     = file(params.karyotype_classes,           checkIfExists: true)
    port_source = file(params.copy_number_port_source,     checkIfExists: true)
    cytobands   = file(params.copy_number_cytobands,       checkIfExists: true)
    iscn_terms  = file(params.karyotype_iscn_terms,        checkIfExists: true)
    sex_complement = file(params.karyotype_sex_complement, checkIfExists: true)

    // sample id -> value of the sample sheet, each as one map
    sex_of = sheet_sex
        .map { meta, sex -> [meta.id, sex] }
        .toList()
        .map { pairs -> pairs.collectEntries { pair -> [(pair[0]): pair[1]] } }
    stated_of = stated_values
        .map { meta, values -> [meta.id, values] }
        .toList()
        .map { pairs -> pairs.collectEntries { pair -> [(pair[0]): pair[1]] } }
    choice_of = reader_choice
        .map { meta, choice -> [meta.id, choice] }
        .toList()
        .map { pairs -> pairs.collectEntries { pair -> [(pair[0]): pair[1]] } }

    samples = hg38_bam_bai
        .filter { meta, _bam, _bai -> params.panels[meta.panel]?.copy_number_fit }
        .map { meta, bam, bai -> tuple(meta, bam, bai, file(panelPath(meta, 'hg38'), checkIfExists: true)) }

    // meta, bam, bai, panel intervals, and the sex table where the sample has
    // one. The table joins as a remainder so that a sample without one is
    // still counted; a table of a sample of another panel is dropped.
    COPY_NUMBER_BINS(
        samples
            .join(sample_sex, by: 0, remainder: true)
            .filter { row -> row[1] != null }
            .combine(sex_of)
            .map { row -> tuple(row[0], row[1], row[2], row[3], row[5][row[0].id] ?: '', row[4] ?: []) },
        rules, exclude, refs_table
    )
    COPY_NUMBER_ALLELES(samples, rules, exclude, refs_table)

    // The bins of 100 kb serve the drawing of a chromosome and nothing else.
    COPY_NUMBER_FINE_BINS(
        samples
            .join(COPY_NUMBER_BINS.out.bins,   by: 0)
            .join(COPY_NUMBER_BINS.out.record, by: 0),
        rules, exclude, file(params.copy_number_fine_bins, checkIfExists: true)
    )

    COPY_NUMBER_CANDIDATE_BINS(
        COPY_NUMBER_BINS.out.bins
            .map { meta, table -> tuple(meta.panel, table) }
            .groupTuple(by: 0),
        rules, exclude
    )
    COPY_NUMBER_EXCLUDED_WINDOWS(
        COPY_NUMBER_ALLELES.out.windows
            .map { meta, table -> tuple(meta.panel, table) }
            .groupTuple(by: 0),
        rules
    )

    COPY_NUMBER_FIT(
        COPY_NUMBER_BINS.out.bins
            .join(COPY_NUMBER_ALLELES.out.counts, by: 0)
            .map { meta, bins, two_read, sites -> tuple(meta.panel, meta, bins, two_read, sites) }
            .combine(COPY_NUMBER_CANDIDATE_BINS.out.table, by: 0)
            .combine(COPY_NUMBER_EXCLUDED_WINDOWS.out.table, by: 0)
            .combine(stated_of)
            .map { _panel, meta, bins, two_read, sites, candidates, windows, values ->
                def stated = values[meta.id] ?: [:]
                // the blast percentage goes to the step's environment; '.' stands for no value
                tuple(meta, bins, two_read, sites, candidates, windows,
                      stated.blast_percent ?: '.', stated.dna_index ?: '', rules, classes,
                      file(panelTable(meta.panel, 'karyotype_lesions', params.karyotype_lesions), checkIfExists: true))
            },
        port_source, refs_table, level_files, cytobands, iscn_terms, sex_complement
    )

    // One picture per hypothesis: the measured values with what the
    // hypothesis predicts drawn over them, and the measured values as three
    // tables, which the report of a case draws in its page. Its own switch.
    plots  = Channel.empty()
    tracks = Channel.empty()
    if (params.copy_number_plots) {
        COPY_NUMBER_PLOT(
            COPY_NUMBER_FIT.out.index
                .join(COPY_NUMBER_FIT.out.hypotheses,  by: 0)
                .join(COPY_NUMBER_FIT.out.calibration, by: 0)
                .join(COPY_NUMBER_BINS.out.bins,       by: 0)
                .join(COPY_NUMBER_ALLELES.out.counts,  by: 0)
                .map { meta, index, files, calibration, bins, two_read, sites ->
                    tuple(meta.panel, meta, index, files, calibration, bins, two_read, sites) }
                .combine(COPY_NUMBER_EXCLUDED_WINDOWS.out.table, by: 0)
                .map { _panel, meta, index, files, calibration, bins, two_read, sites, windows ->
                    tuple(meta, index, files, calibration, bins, two_read, sites, windows) },
            rules
        )
        plots  = COPY_NUMBER_PLOT.out.plots
        tracks = COPY_NUMBER_PLOT.out.tracks
    }

    // The hypothesis that later steps read: the default of the rule, or the
    // one the reader names. Every step that reads copy state takes these
    // files and writes the hypothesis into its own table.
    COPY_NUMBER_SELECT(
        COPY_NUMBER_FIT.out.index
            .join(COPY_NUMBER_FIT.out.hypotheses, by: 0)
            .combine(choice_of)
            .map { meta, index, files, choices -> tuple(meta, index, files, choices[meta.id] ?: '') }
    )

    // The run-mates beside the regions of one parent: the stretches and the
    // arms of every hypothesis, completed and published by this step. The
    // run-mates are handed in sorted by sample, so that the same run gives
    // the same input whatever order their tables arrived in.
    no_file = file("${projectDir}/assets/NO_FILE", checkIfExists: true)
    panel_segments = COPY_NUMBER_SELECT.out.tables
        .map { meta, segments, _arms -> tuple(meta.panel, meta.id, segments) }
        .groupTuple(by: 0)
    COPY_NUMBER_RUN_MATES(
        COPY_NUMBER_FIT.out.allele_segments
            .join(COPY_NUMBER_FIT.out.hypotheses, by: 0)
            .map { meta, stretches, files ->
                def arms = (files instanceof List ? files : [files]).findAll { f -> f.name.endsWith('.arms.tsv') }
                tuple(meta.panel, meta, [stretches] + arms.sort { f -> f.name }) }
            .combine(panel_segments, by: 0)
            .map { _panel, meta, tables, ids, segments ->
                def mates = [ids, segments].transpose()
                    .findAll { pair -> pair[0] != meta.id }
                    .sort    { pair -> pair[0] }
                    .collect { pair -> pair[1] }
                tuple(meta, tables, mates ?: [no_file]) },
        rules
    )

    // The selected hypothesis beside R ichorCNA. Joined by sample id; a
    // sample with a fit and no segment file of R ichorCNA gets the
    // placeholder, and its table says 'not assessed'.
    COPY_NUMBER_CROSSCHECK(
        COPY_NUMBER_SELECT.out.selected
            .join(COPY_NUMBER_SELECT.out.tables,    by: 0)
            .join(COPY_NUMBER_SELECT.out.karyotype, by: 0)
            .join(COPY_NUMBER_BINS.out.bins,        by: 0)
            .map { meta, selected, segments, _arms, karyotype, bins ->
                tuple(meta.id, [meta, selected, segments, karyotype, bins]) }
            .join(ichorcna_seg.map { meta, seg -> tuple(meta.id, seg) }, by: 0, remainder: true)
            .filter { _id, fit, _seg -> fit != null }
            .map { _id, fit, seg -> tuple(fit[0], fit[1], fit[2], fit[3], fit[4], seg ?: no_file) },
        rules
    )

    emit:
    bins        = COPY_NUMBER_BINS.out.bins
    bins_record   = COPY_NUMBER_BINS.out.record                  // meta, the record of the counting step
    fine_bins     = COPY_NUMBER_FINE_BINS.out.bins               // meta, the bins of 100 kb, for the report's drawing
    two_read_bins = COPY_NUMBER_ALLELES.out.counts               // meta, the two-read bin table of the allele step
        .map { meta, two_read, _sites -> tuple(meta, two_read) }
    hypotheses  = COPY_NUMBER_FIT.out.index
    results     = COPY_NUMBER_FIT.out.hypotheses
    record      = COPY_NUMBER_FIT.out.record
    plots       = plots
    tracks          = tracks                                     // meta, depth, on-target sites, two-read blocks
    calibration     = COPY_NUMBER_FIT.out.calibration            // meta, what the fit measured before any hypothesis
    allele_segments = COPY_NUMBER_RUN_MATES.out.allele_segments  // meta, the stretches of one minor share inside each arm, as published
    arms            = COPY_NUMBER_RUN_MATES.out.arms             // meta, the arms of every hypothesis, as published
    windows         = COPY_NUMBER_ALLELES.out.windows            // meta, the sites read in each window of the panel
    selected           = COPY_NUMBER_SELECT.out.selected     // meta, the one-row record of the selection
    selected_tables    = COPY_NUMBER_SELECT.out.tables       // meta, segments, arms of the selected hypothesis
    selected_karyotype = COPY_NUMBER_SELECT.out.karyotype    // meta, its karyotype record
    crosscheck         = COPY_NUMBER_CROSSCHECK.out.table    // meta, regions with a change beside R ichorCNA
    crosscheck_summary = COPY_NUMBER_CROSSCHECK.out.summary  // meta, one row per sample
}
