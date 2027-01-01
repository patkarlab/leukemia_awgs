/*
 * AL_AWGS top workflow.
 *
 *   MinKNOW BAM ─┬─► T2T track  : SV ensemble, fusion annotation, KMT2A-PTD, QC
 *                └─► hg38 track : SNV/indel, CNV, phased germline, FLT3-ITD
 *
 * Each track owns its realignment, so the two run concurrently.
 * Panel selection is per sample via meta.panel; a mixed AML/ALL batch is a
 * single run.
 */

include { PREPARE_INPUT } from '../subworkflows/local/prepare_input.nf'
include { panelPath; panelTable; reportTablesOfPanel; hotspotsOf; normalsTable; normalLists; basecallingOfNormals } from '../subworkflows/local/utils.nf'
include { PANEL_GATE } from '../subworkflows/local/panel_gate.nf'
include { ENRICHMENT_GATE; ENRICHMENT_RECORD } from '../subworkflows/local/enrichment.nf'
include { MERGE_MINKNOW } from '../modules/local/merge_minknow.nf'
include { BASECALLING } from '../modules/local/basecalling.nf'
include { T2T_TRACK     } from '../subworkflows/local/t2t_track.nf'
include { HG38_TRACK    } from '../subworkflows/local/hg38_track.nf'
include { PGX           } from '../subworkflows/local/pharmacogenomics.nf'
include { SAMPLE_SEX_READINGS } from '../modules/local/sample_sex_readings.nf'
include { COPY_NUMBER   } from '../subworkflows/local/copy_number.nf'
include { COPY_STATE_TABLES } from '../subworkflows/local/copy_state.nf'
include { PGX_DEPTH     } from '../subworkflows/local/pgx_depth_facts.nf'
include { COPY_NUMBER_NORMALS } from '../subworkflows/local/copy_number_normals.nf'
include { ONE_ALLELE          } from '../subworkflows/local/one_allele.nf'
include { SPARSH_MULTIOME } from '../modules/local/sparsh_multiome.nf'
include { SPARSH_PILEUP; SPARSH } from '../modules/local/sparsh.nf'
include { OFF_TARGET_READS; OFF_TARGET_STATUS } from '../modules/local/off_target_reads.nf'
include { IGV_SNAPSHOTS } from '../modules/local/igv_snapshots.nf'
include { QC_FIGURES           } from '../modules/local/qc_figures.nf'
include { QC_RUN_READS         } from '../modules/local/qc_run_reads.nf'
include { REPORT_CASE   } from '../modules/local/report_case.nf'
include { REPORT_VARIANT_SERVICES } from '../modules/local/report_variant_services.nf'
include { JUNCTIONS_ON_HG38 } from '../modules/local/junctions_on_hg38.nf'
include { ALLELE_MOLECULES  } from '../modules/local/allele_molecules.nf'
include { SMALL_VARIANT_READS } from '../modules/local/small_variant_reads.nf'
include { NORMAL_LIST_MARKS   } from '../modules/local/normal_list_marks.nf'
include { IGV_DUPLICATION_PAGES } from '../modules/local/igv_duplication_pages.nf'
include { IGV_VARIANT_PAGES     } from '../modules/local/igv_variant_pages.nf'
include { IGV_HOTSPOT_PAGES     } from '../modules/local/igv_hotspot_pages.nf'
include { REPORT_BUNDLE        } from '../modules/local/report_bundle.nf'
include { DASHBOARD            } from '../modules/local/dashboard.nf'
include { EMBED_REPORT_ASSETS  } from '../modules/local/embed_report_assets.nf'
include { REPORT_ZIP           } from '../modules/local/report_zip.nf'
include { COLLECT_VERSIONS     } from '../modules/local/collect_versions.nf'
include { PIPELINE_CHECKS      } from '../modules/local/pipeline_checks.nf'
include { SAMPLE_SHEET_ROW     } from '../modules/local/sample_sheet_row.nf'
include { RUN_INDEX            } from '../modules/local/run_index.nf'

// Whether a sample gets the report of a case: its panel block says
// case_report, and the report is not switched off for the run.
def hasCaseReport(meta) {
    return !params.skip_case_report && params.panels[meta.panel]?.case_report
}

// Whether two facts are read from the alignments of a sample, for its report:
// the evidence rules of its panel say how reads are counted.
def readsAlignmentFacts(meta) {
    return hasCaseReport(meta) && params.panels[meta.panel]?.evidence_rules
}

// Whether the multiome add-on is given only the reads outside the targets
// of a sample's panel: the switch of the run is on, and the parameter names
// the panel. It is no key of the panel block: the step of the add-on reads
// the map of the blocks, and a new key would repeat it in a resumed run.
def readsOutsideTargets(meta) {
    return params.sparsh_multiome_off_target && meta.panel in params.sparsh_multiome_off_target_panels.toString().tokenize(',')
}

// Whether the add-on gets the alignment of all reads as well, as a second
// alignment for the signatures the panel block names. Where the main input
// is all reads there is nothing a second one could add.
def allReadsBeside(meta) {
    return canLeaveOutTargets() && readsOutsideTargets(meta) && params.panels[meta.panel]?.multiome_second_alignment_signatures
}

// Whether this run can leave out those reads at all: they are chosen among
// the reads the classifier's step aligned and kept.
def canLeaveOutTargets() {
    return params.sparsh_multiome_off_target && params.sparsh && params.methylation_shared_alignment
}

// The files of one ending among the files a step gives out as one list.
def filesEnding(files, ending) {
    return (files instanceof List ? files : [files]).findAll { one -> one.name.endsWith(ending) }
}

// The files a step gives out as one folder, by name.
def filesInside(folder) {
    return (folder.listFiles() as List).findAll { one -> one.isFile() }.sort { one -> one.name }
}

// The same, with the files of the folders inside it: a tool that is given a
// sample sheet writes the files of a sample into a folder of its name.
def filesBelow(folder) {
    def found = []
    folder.eachFileRecurse { one -> if (one.isFile()) { found << one } }
    return found.sort { one -> one.toString() }
}

// The rules files of the pipeline that the report of a case is handed, as
// pairs of name and file, sorted by name. The name is that of the
// parameter, or of the key of the panel block, that names the file. They
// are the files the copy state steps read: the rules of the copy number
// section, the sex complements of a karyotype, the columns table of the
// panel, and the files of intervals in which a table of the report looks
// its rows up (rule copy_state of assets/report_forms.tsv). The drawings of
// the report read the bands of both references, the regions of the panel on
// both and the exons of the genes on both (bin/report_builder/drawings.py);
// the place of every gene of the panel on T2T says which genes a segment of
// the gene-level step meets (bin/report_builder/change_table.py); the genes
// of the panel that cannot be read as a whole, where it has a table of them
// (bin/report_builder/partly_covered.py).
def reportRuleFiles(meta) {
    def report_interval_keys = ['hg38', 'pgx_genes_hg38']
    def panel = params.panels[meta.panel] ?: [:]
    def named = [
        copy_number_rules        : params.copy_number_rules,
        karyotype_sex_complement : params.karyotype_sex_complement,
        copy_number_cytobands    : params.copy_number_cytobands,
        cytoband_bed_t2t         : params.cytoband_bed_t2t,
        transcript_exons_t2t     : params.transcript_exons_t2t,
        transcript_exons_hg38    : params.transcript_exons_hg38,
    ]
    // The tier of a single-gene lesion stands in the table of the lesions.
    def lesions = panelTable(meta.panel, 'lesion_targets', params.al_lesion_targets)
    if (lesions) {
        named['lesion_targets'] = lesions
    }
    // The risk group of a disease, and the dictionary, whose column risk_group says
    // what a named pair means for it (bin/report_builder/risk_group.py).
    if (panel.risk_rules) {
        named['risk_rules'] = panel.risk_rules
        named['risk_lesions'] = panel.risk_lesions
        named['fusion_dictionary'] = panelTable(meta.panel, 'fusion_dictionary', params.al_fusion_dict)
    }
    (['copy_state_columns', 't2t_chr', 'gene_model_t2t', 'partly_covered_genes'] + report_interval_keys).each { key ->
        if (panel[key]) {
            named[key] = panel[key]
        }
    }
    return named.keySet().sort().collect { name -> [name, file(named[name], checkIfExists: true)] }
}

// The conditions under which the steps of a run write the files the report
// of a case reads (column expected of assets/report_inputs.tsv), as the
// names the report is told the state of: parameter:NAME for a parameter of
// the run, panel:KEY for a key of the panel block of a sample. Each once,
// sorted.
def reportConditionNames() {
    def lines = file("${projectDir}/assets/report_inputs.tsv", checkIfExists: true).readLines()
        .findAll { line -> line && !line.startsWith('#') }
    def at = (lines[0].split('\t') as List).indexOf('expected')
    def names = []
    lines.drop(1).each { line ->
        def cell = (line.split('\t') as List)[at]
        if (cell != 'always') {
            cell.split(' and ').each { part ->
                def words = part.split(' ') as List
                names.add((words.contains('panel') ? 'panel:' : 'parameter:') + words.last())
            }
        }
    }
    return names.unique().sort()
}

// A file that belongs to the run, or to a panel, for each case that gets a
// report: [id, kind, file] rows of the files the report reads.
def forEachCase(cases, kind, files) {
    return cases.combine(files).map { row -> tuple(row[0], kind, row.last()) }
}

// The files a step wrote for every case at once, told apart by their names:
// ID and the ending.
def byCaseName(files, kind, ending) {
    return files.flatten().map { one -> tuple(one.name - ending, kind, one) }
}

// The switches of the outside services the report asks, as NAME=true or
// NAME=false: one for every row of the services table, by the run
// parameter that row names. A row that names a parameter the run does not
// have stops the run: a service would otherwise be off without a word.
def serviceSwitches(table) {
    def lines = file(table, checkIfExists: true).readLines()
        .findAll { line -> line && !line.startsWith('#') }
    def at = (lines[0].split('\t') as List).indexOf('parameter')
    return lines.drop(1).collect { line ->
        def name = (line.split('\t') as List)[at]
        if (at < 0 || !params.containsKey(name)) {
            error "${table}: no run parameter ${name} (column parameter)"
        }
        "${name}=${params[name] ? 'true' : 'false'}"
    }
}

// Whether the parameter NAME is on and NAME_panel names this panel.
def madeForPanel(String name, panel) {
    def its = "${name}_panel".toString()
    return params.containsKey(its) && params[name] && params[its].toString() == panel.toString()
}

// What the report of a case is told of the run: for each of those names
// whether the parameter is on, or whether the panel block of the sample
// names the key. With it a table that has no file says which step did not
// run and which of its conditions the run did not meet. panel:NAME is
// met too for the one panel a parameter NAME was made for (madeForPanel).
def reportRunState(meta, names) {
    def panel = params.panels[meta.panel] ?: [:]
    return names.collect { name ->
        def key = name.substring(name.indexOf(':') + 1)
        name.startsWith('panel:')
            ? (name + '=' + (panel[key] || madeForPanel(key, meta.panel) ? 'yes' : 'no'))
            : (name + '=' + ((params.containsKey(key) && params[key]) ? 'on' : 'off'))
    }
}

workflow AL_AWGS {

    // 1. Sample sheet -> [meta, minknow_input]
    PREPARE_INPUT()

    // A sample whose panel asks for the reads outside its targets needs the
    // classifier's step in the same run: without it the run stops here, not
    // after the alignments. A run without such a sample is not touched.
    if (params.sparsh_multiome && !canLeaveOutTargets()) {
        PREPARE_INPUT.out.minknow_bams.subscribe { row ->
            if (readsOutsideTargets(row[0])) {
                error "${row[0].id}: on panel ${row[0].panel} the multiome add-on is given only the reads outside the targets, chosen among the reads the classifier's step aligned. It needs --sparsh and --methylation_shared_alignment; --sparsh_multiome_off_target false gives it all reads."
            }
        }
    }

    // 2. Panel gate. Each panel in use is checked once: its BEDs against
    //    each other, and the fusion tables against the panel. A finding
    //    that is not an accepted exception stops the run here.
    PANEL_GATE(PREPARE_INPUT.out.minknow_bams)

    // 2b. Enrichment gate. A sample whose reads contradict the target BED
    //    its sheet row declares stops the run here, before any merge or
    //    realignment. Samples on a panel that declares no enrichment BEDs
    //    pass straight through.
    ENRICHMENT_GATE(PANEL_GATE.out.samples, PREPARE_INPUT.out.minknow_reports)

    // 3. Concatenate each sample's chunk BAMs once, so both tracks share it.
    MERGE_MINKNOW(ENRICHMENT_GATE.out.minknow_bams)
    minknow_bams = MERGE_MINKNOW.out.merged_bam

    // How the reads were basecalled, beside the normals they are read with, for
    // the report: read from the heads of the sequencer's files. No step reads it.
    BASECALLING(
        ENRICHMENT_GATE.out.minknow_bams.filter { meta, _reads -> hasCaseReport(meta) },
        basecallingOfNormals(),
        file(params.normal_admission_rules, checkIfExists: true)
    )

    // The T2T track reads the sex of each sample once, on its alignment
    // (SAMPLE_SEX), for every step whose reading depends on it: its own
    // gene-level step and the steps below.
    if (!params.skip_t2t_track)  { T2T_TRACK(minknow_bams, PREPARE_INPUT.out.sample_sex, ENRICHMENT_GATE.out.minknow_bams) }
    if (!params.skip_hg38_track) { HG38_TRACK(minknow_bams.join(MERGE_MINKNOW.out.primary_reads)) }

    // Pharmacogenomics table, for the samples of a panel that names
    // pharmacogenomic entries. Its own switch. Needs both alignments (depth
    // for run acceptance on T2T, calls on hg38), the calls of the germline
    // caller, whose own run it leaves as it is, and the table of SAMPLE_SEX.
    if (params.pharmacogenomics && !params.skip_t2t_track && !params.skip_hg38_track &&
            !params.skip_clair3_phased) {
        PGX(HG38_TRACK.out.hg38_bam_bai, T2T_TRACK.out.t2t_bam_bai,
            HG38_TRACK.out.clair3_calls, HG38_TRACK.out.clair3_phased,
            T2T_TRACK.out.sample_sex)
    }

    // Copy number of the whole genome (ploidy, purity, allele state), for
    // the samples of a panel whose block sets copy_number_fit. Its own
    // switch. Reads the hg38 alignment; R ichorCNA keeps running beside it.
    // The stated blast percentage and DNA index of the sample sheet are
    // written beside the result and are passed to no rule. The hypothesis
    // that the reader names in the sample sheet reaches the selection step
    // alone; with none named, the default of the rule is selected. The
    // segments of R ichorCNA are read for the cross-check table only.
    // The sex of a sample is that of SAMPLE_SEX; a run without the T2T
    // alignment has no such table and falls back on the sex of the sheet.
    if (params.copy_number && !params.skip_hg38_track) {
        COPY_NUMBER(HG38_TRACK.out.hg38_bam_bai,
                    PREPARE_INPUT.out.sample_sex,
                    params.skip_t2t_track ? Channel.empty() : T2T_TRACK.out.sample_sex,
                    PREPARE_INPUT.out.stated_values,
                    PREPARE_INPUT.out.copy_number_choice,
                    HG38_TRACK.out.ichorcna_seg)
    }

    // Stretches of the genome with one allele only, lost or replaced. It reads the
    // chosen hypothesis and the clinical table of the small variants to describe a
    // stretch; no step but the report reads it.
    one_allele_ran = params.one_allele && params.copy_number && !params.skip_hg38_track
    if (one_allele_ran) {
        ONE_ALLELE(HG38_TRACK.out.hg38_bam_bai, COPY_NUMBER.out.fine_bins, COPY_NUMBER.out.bins_record,
                   COPY_NUMBER.out.selected, COPY_NUMBER.out.selected_karyotype, HG38_TRACK.out.small_variants_pass)
    }

    // The copy state of the selected hypothesis in the tables that are read
    // by position, for the samples of a panel that names copy_state_columns.
    // Each table is completed whether or not the sample has a copy number
    // result: without one its new columns read "not assessed". The steps
    // that wrote the tables do not read the selection, so another choice of
    // hypothesis in the sample sheet runs the selection and these steps
    // again and nothing before them.
    pgx_ran = params.pharmacogenomics && !params.skip_t2t_track && !params.skip_hg38_track &&
              !params.skip_clair3_phased
    copy_state_ran = params.copy_number && !params.skip_hg38_track
    COPY_STATE_TABLES(
        pgx_ran        ? PGX.out.table                          : Channel.empty(),
        params.skip_hg38_track ? Channel.empty() : HG38_TRACK.out.germline_candidates,
        params.skip_t2t_track  ? Channel.empty() : T2T_TRACK.out.gene_cnv,
        copy_state_ran ? COPY_NUMBER.out.selected               : Channel.empty(),
        copy_state_ran ? COPY_NUMBER.out.selected_tables        : Channel.empty(),
        copy_state_ran ? COPY_NUMBER.out.selected_karyotype     : Channel.empty(),
        copy_state_ran ? COPY_NUMBER.out.bins                   : Channel.empty()
    )

    // Depth facts for the allele classes that the table of pending allele
    // classes marks, for the samples of a panel that names
    // pgx_depth_facts_columns. The step reads the tables as they stand after
    // the copy state step: the completed ones for a panel that names
    // copy_state_columns, those of the steps before for any other. The
    // alignment is read for the molecules behind a deletion of a whole entry
    // and for nothing else. The step completes the pharmacogenomic table by
    // one column and publishes it, once. No allele and no phenotype is read
    // from the facts.
    if (pgx_ran) {
        PGX_DEPTH(
            PGX.out.table
                .filter { meta, _table -> !params.panels[meta.panel]?.copy_state_columns }
                .mix(COPY_STATE_TABLES.out.pharmacogenomics),
            PGX.out.depth,
            T2T_TRACK.out.gene_cnv
                .filter { meta, _table -> !(params.panels[meta.panel]?.copy_state_columns &&
                                            params.panels[meta.panel]?.gene_cnv_rules) }
                .mix(COPY_STATE_TABLES.out.gene_cnv),
            T2T_TRACK.out.gene_cnv_segments,
            T2T_TRACK.out.fusions,
            T2T_TRACK.out.sv_depth_support,
            T2T_TRACK.out.t2t_bam_bai,
            ENRICHMENT_GATE.out.minknow_bams
        )
    }

    // Copy number of the genes and their exons read against the normals of the
    // panel, and the two copies of each chromosome arm, for the samples of the one
    // panel whose normals are counted. It stands beside the gene-level step, which
    // reads a sample against its run-mates and stays as it is; no step reads it. The
    // report of such a sample starts on it.
    normals_cnv_ran = params.cnv_normals && !params.skip_t2t_track && !params.skip_hg38_track &&
                      !params.skip_clair3_phased
    if (normals_cnv_ran) {
        COPY_NUMBER_NORMALS(T2T_TRACK.out.t2t_bam_bai, HG38_TRACK.out.hg38_bam_bai, HG38_TRACK.out.clair3_phased,
                            T2T_TRACK.out.sample_sex, T2T_TRACK.out.published_junctions,
                            T2T_TRACK.out.gene_cnv_segments)
    }

    // The readings of a sample's sex that the steps make, side by side, for
    // every sample SAMPLE_SEX read: that step's own, the reading of the
    // counting step and of the allele step of the copy number fit, and the
    // reading of the gene-level step. A step that did not run for a sample
    // leaves its reading "not available". The table decides nothing and no
    // step reads it.
    if (!params.skip_t2t_track) {
        copy_number_ran = params.copy_number && !params.skip_hg38_track
        SAMPLE_SEX_READINGS(
            T2T_TRACK.out.sample_sex
                .join(copy_number_ran ? COPY_NUMBER.out.bins_record   : Channel.empty(), by: 0, remainder: true)
                .join(copy_number_ran ? COPY_NUMBER.out.two_read_bins : Channel.empty(), by: 0, remainder: true)
                .join(T2T_TRACK.out.gene_cnv_bins,                                       by: 0, remainder: true)
                .filter { row -> row[1] != null }
                .map { row -> tuple(row[0], row[1], row[2] ?: [], row[3] ?: [], row[4] ?: []) },
            file(params.sample_sex_rules,  checkIfExists: true),
            file(params.copy_number_rules, checkIfExists: true)
        )
    }

    // Methylation add-ons. Optional, off by default, research use: neither
    // feeds any other step. Both read the modified-base tags of the reads,
    // which the hg38 alignment keeps and the T2T alignment does not.
    //
    // The classifier (--sparsh) reads calls of reads aligned to its own
    // reference: one step aligns the reads of the hg38 alignment to it and
    // piles them up, the next runs the tool's own step scripts on the
    // pileup.
    if (params.sparsh) {
        if (params.skip_hg38_track) {
            error "--sparsh reads the hg38 alignment: it cannot run with --skip_hg38_track."
        }
        SPARSH_PILEUP(
            HG38_TRACK.out.hg38_bam_bai,
            file(params.sparsh_pin,           checkIfExists: true),
            file(params.sparsh_weights_table, checkIfExists: true)
        )
        SPARSH(
            SPARSH_PILEUP.out.input,
            file(params.sparsh_pin,           checkIfExists: true),
            file(params.sparsh_weights_table, checkIfExists: true)
        )
    }
    if (params.sparsh_multiome) {
        if (params.skip_hg38_track) {
            error "--sparsh_multiome reads the hg38 alignment: it cannot run with --skip_hg38_track."
        }
        // With the classifier in the same run, two things of it go to this
        // add-on, each on its own parameter and each replaced by the
        // placeholder otherwise: the folder with the reads aligned to the
        // classifier's reference, from which the tool makes its own
        // extraction, so that one alignment serves both tools
        // (params.methylation_shared_alignment), and its results folder,
        // whose predictions are handed to the tool
        // (params.sparsh_multiome_predictions).
        def no_classifier = file("${projectDir}/assets/NO_FILE", checkIfExists: true)
        ch_shared_alignment = (params.sparsh && params.methylation_shared_alignment)
            ? SPARSH_PILEUP.out.input.map { meta, gate, folder -> [meta, folder] }
            : HG38_TRACK.out.hg38_bam_bai.map { meta, bam, bai -> [meta, no_classifier] }
        // For a panel that asks for it, and while the switch is on, that
        // folder is replaced by one with only the reads outside the targets
        // of the panel. The classifier has read all reads.
        if (canLeaveOutTargets()) {
            OFF_TARGET_READS(
                HG38_TRACK.out.hg38_bam_bai.join(SPARSH_PILEUP.out.input)
                    .filter { meta, _bam, _bai, _gate, _shared -> readsOutsideTargets(meta) }
                    .map { meta, bam, bai, gate, shared ->
                        [meta, bam, bai, gate, shared, file(params.panels[meta.panel].hg38, checkIfExists: true)] },
                file(params.multiome_input_rules, checkIfExists: true)
            )
            ch_shared_alignment = ch_shared_alignment
                .filter { meta, _shared -> !readsOutsideTargets(meta) }
                .mix(OFF_TARGET_READS.out.input)
        }
        // All reads beside them, for the signatures the panel block names; the
        // placeholder where there is no second alignment.
        ch_all_reads = HG38_TRACK.out.hg38_bam_bai
            .filter { meta, _bam, _bai -> !allReadsBeside(meta) }
            .map { meta, _bam, _bai -> [meta, no_classifier] }
        if (canLeaveOutTargets()) {
            ch_all_reads = ch_all_reads.mix(
                SPARSH_PILEUP.out.input
                    .filter { meta, _gate, _folder -> allReadsBeside(meta) }
                    .map { meta, _gate, folder -> [meta, folder] })
        }
        ch_classifier_results = (params.sparsh && params.sparsh_multiome_predictions)
            ? SPARSH.out.results
            : HG38_TRACK.out.hg38_bam_bai.map { meta, bam, bai -> [meta, no_classifier] }
        // The stated blast percentage and age of the sample sheet, which the
        // tool takes: by sample, into the environment of the step ('.' for a
        // value that is not stated). They are no part of meta.
        ch_stated_for_addon = PREPARE_INPUT.out.stated_values
            .map { meta, values -> [meta.id, values.blast_percent ?: '.', values.age_years ?: '.'] }
        SPARSH_MULTIOME(
            HG38_TRACK.out.hg38_bam_bai.join(ch_shared_alignment).join(ch_all_reads).join(ch_classifier_results)
                .map { meta, bam, bai, shared, all_reads, classifier -> [meta.id, meta, bam, bai, shared, all_reads, classifier] }
                .join(ch_stated_for_addon)
                .map { _id, meta, bam, bai, shared, all_reads, classifier, blast, age ->
                    [meta, bam, bai, shared, all_reads, classifier, blast, age] },
            file(params.sparsh_multiome_pin,           checkIfExists: true),
            file(params.sparsh_multiome_weights_table, checkIfExists: true),
            file(params.addon_log_masks,               checkIfExists: true),
            file(params.sparsh_multiome_outside_table, checkIfExists: true)
        )
        // The status row of a sample whose tool was given only those reads is
        // completed with what it was given, and published in its place.
        ch_multiome_status = SPARSH_MULTIOME.out.status
        if (canLeaveOutTargets()) {
            OFF_TARGET_STATUS(SPARSH_MULTIOME.out.status.join(OFF_TARGET_READS.out.input))
            ch_multiome_status = SPARSH_MULTIOME.out.status
                .join(OFF_TARGET_STATUS.out.status, remainder: true)
                .map { row -> [row[0], row[2] ?: row[1]] }
        }
    }

    // Each sample's enrichment record, published beside its on-target QC.
    // Repeats the depth check on the T2T alignment where MinKNOW's own
    // alignments could not be measured.
    ENRICHMENT_RECORD(
        PREPARE_INPUT.out.minknow_bams,
        ENRICHMENT_GATE.out.depth,
        ENRICHMENT_GATE.out.report,
        params.skip_t2t_track ? Channel.empty() : T2T_TRACK.out.t2t_bam_bai
    )

    // The quality figures of a case, for a panel whose block names
    // qc_figures_rules: depth per base, the lengths and the quality of the
    // reads on the panel, the whole run. The depth on the panel over that off
    // it is taken from the enrichment check, which stands after it here.
    ch_qc_figures = [:]
    if (!params.skip_qc && !params.skip_t2t_track) {
        QC_RUN_READS(T2T_TRACK.out.t2t_bam_bai
            .filter { meta, _bam, _bai -> params.panels[meta.panel]?.qc_figures_rules })
        def ch_enrichment_depth = ENRICHMENT_GATE.out.depth
            .mix(ENRICHMENT_RECORD.out.realigned_depth)
            .groupTuple(by: 0)
            .map { meta, tables -> tuple(meta, tables.sort { one -> one.name }) }
        QC_FIGURES(T2T_TRACK.out.qc_counts
            .join(QC_RUN_READS.out.stats)
            .join(ch_enrichment_depth, remainder: true)
            // a sample whose panel has no such figures
            .filter { row -> row.size() > 4 && row[1] != null }
            .map { row -> tuple(row[0], row[1], row[2], row[3], row[4], row[5] ?: [],
                                file(params.panels[row[0].panel].qc_figures_rules, checkIfExists: true)) })
        ch_qc_figures = [qc_figures: QC_FIGURES.out.figures, qc_region_depth: QC_FIGURES.out.regions,
                         qc_depth_curve: QC_FIGURES.out.curve, qc_length_histogram: QC_FIGURES.out.lengths,
                         qc_quality_histogram: QC_FIGURES.out.qualities]
    }

    // The asset tables of the report of a case, for the steps that read
    // them. Where the panel of a sample has its own (reportTablesOfPanel),
    // the step lays it in the place of the shared one.
    def report_asset_tables = ['tabs', 'tables', 'columns', 'words', 'inputs', 'texts', 'page_rules',
                               'forms', 'event_columns', 'form_cells', 'form_controls', 'form_texts',
                               'value_styles', 'page_views',
                               'service_blocks', 'service_values',
                               'final', 'tab_blocks', 'charts',
                               'drawing_rules', 'tab_parts', 'case_cards',
                               'classifier_gaps', 'input_notes',
                               'gene_groups', 'gene_group_notes', 'therapy_markers',
                               'gene_findings', 'drug_groups',
                               'filter_bar', 'tablets', 'tablet_rules',
                               'final_sections', 'final_cells', 'karyotype_words', 'abbreviations', 'final_arcs',
                               'tool_pictures', 'tool_rows', 'tool_marrow', 'tool_lineages',
                               'tool_maps',
                               'signature_words', 'signature_regions', 'disease_groups', 'named_genes'].collect { name ->
        file("${projectDir}/assets/report_${name}.tsv", checkIfExists: true) } +
        [file("${projectDir}/assets/panel_virtual_panels.tsv", checkIfExists: true)]

    // 4. IGV pages. Needs both alignments, and draws a page for each table
    //    that names loci, so it can only run once both tracks have produced
    //    their calls. Every one of those tables is optional.
    if (!params.skip_igv && !params.skip_t2t_track && !params.skip_hg38_track) {
        // FOCAL_TANDEM_DUP emits one tuple per (sample, gene), so a plain
        // join takes whichever arrived first and the other gene's calls never
        // reach the IGV page. Grouped so every duplication table for a sample
        // travels together.
        ch_dups = HG38_TRACK.out.focal_dup
            .mix(T2T_TRACK.out.focal_dup)
            .groupTuple(by: 0)

        // The join starts from the two alignments, which every sample has,
        // and each table joins as a remainder. It used to start from the
        // structural table: a run without structural calling or without
        // fusion annotation has none, so the step received a null path and
        // the run stopped ("Path value cannot be null").
        //
        // A table a sample does not have:
        //   structural table   nothing ([]); the step says it skips the
        //                      translocation pages
        //   clinical table     the table of one caller, which only a
        //                      sample without the report of a case has;
        //                      nothing ([]) for any other: the step says it
        //                      skips the small-variant page, and the pages
        //                      of the variants are those of IGV_VARIANT_PAGES
        //   duplication tables the placeholder, which the reshaping script
        //                      skips by name. Also for a sample that gets
        //                      the report of a case: its duplications are
        //                      drawn by IGV_DUPLICATION_PAGES, one page per
        //                      window, and the single page of all of them
        //                      (the reads once per row) is not made
        //   rules table        the placeholder, for a sample that does not
        //                      get the report of a case: its pages are left
        //                      as igv-reports writes them. For a sample
        //                      that gets the report, the rules table of its
        //                      panel: the pages are finished for the report
        //                      (the bases a page opens with, soft-clipped
        //                      bases shown, no program line in the reads)
        // Two inputs staged under one file name stop the task. The rules
        // table is staged in a folder of its own, so its placeholder and
        // that of the duplication tables do not meet.
        ch_igv = T2T_TRACK.out.t2t_bam_bai
            .join(HG38_TRACK.out.hg38_bam_bai, by: 0)
            .join(T2T_TRACK.out.fusions, by: 0, remainder: true)
            .join(HG38_TRACK.out.al_report, by: 0, remainder: true)
            .join(ch_dups, by: 0, remainder: true)
            // A table of a sample without both alignments has no page to draw.
            .filter { row -> row[1] != null }
            .map { meta, tbam, tbai, hbam, hbai, fus, clin, dup ->
                tuple(meta,
                      fus  ?: [],
                      clin ?: [],
                      (dup && !hasCaseReport(meta)) ? dup : [file("${projectDir}/assets/NO_FILE")],
                      tbam, tbai, hbam, hbai,
                      (hasCaseReport(meta) && params.panels[meta.panel]?.evidence_rules)
                          ? file(params.panels[meta.panel].evidence_rules, checkIfExists: true)
                          : file("${projectDir}/assets/NO_FILE"))
            }
        IGV_SNAPSHOTS(
            ch_igv,
            file(params.t2t_fasta,  checkIfExists: true),
            file(params.t2t_fai,    checkIfExists: true),
            file(params.hg38_fasta, checkIfExists: true),
            file(params.hg38_fai,   checkIfExists: true)
        )

        // igv_variant_pages_v1. The pages of the rows of the clinical
        // table of small variants of a sample that gets the report of a
        // case: one page per window, on the hg38 alignment, and the
        // index that says which page shows which row. A sample without
        // the table still runs the step, which then writes an index
        // without rows. The rules table of the panel says with how many
        // bases on each side a page opens; a panel without one reaches
        // the step with the placeholder, and the step stops and says
        // which rule it lacks.
        if (!params.skip_case_report) {
            ch_variant_pages = HG38_TRACK.out.hg38_bam_bai
                .filter { row -> hasCaseReport(row[0]) }
                .join(HG38_TRACK.out.small_variants_pass, by: 0, remainder: true)
                // the table of a sample that does not get the report
                .filter { row -> row[1] != null }
                .map { meta, hbam, hbai, clinical ->
                    def own = reportTablesOfPanel(meta)
                    tuple(meta, clinical ?: [], hbam, hbai,
                          file(params.small_variant_rules, checkIfExists: true),
                          own.collect { pair -> pair[0] }, own.collect { pair -> pair[1] })
                }
            IGV_VARIANT_PAGES(
                ch_variant_pages,
                file(params.hg38_fasta, checkIfExists: true),
                file(params.hg38_fai,   checkIfExists: true),
                file("${projectDir}/bin/report_builder", checkIfExists: true),
                report_asset_tables
            )
        }

        // igv_duplication_pages_v1. The pages of the duplications of a
        // sample that gets the report of a case: one page per window, and
        // the index that says which page shows which row. The tables of a
        // sample travel together, sorted by name, so that the same tables
        // give the same task. A sample without a table still runs the
        // step, which then writes an index without rows. The rules table
        // of the panel says with how many bases on each side a page opens;
        // a panel without one reaches the step with the placeholder, and
        // the step stops and says which rule it lacks.
        if (!params.skip_focal_dup && !params.skip_case_report) {
            ch_dup_pages = T2T_TRACK.out.t2t_bam_bai
                .join(HG38_TRACK.out.hg38_bam_bai, by: 0)
                .filter { row -> hasCaseReport(row[0]) }
                .join(HG38_TRACK.out.focal_dup.groupTuple(by: 0), by: 0, remainder: true)
                .join(T2T_TRACK.out.focal_dup.groupTuple(by: 0), by: 0, remainder: true)
                // tables of a sample that does not get the report
                .filter { row -> row[1] != null }
                .map { meta, tbam, tbai, hbam, hbai, tandem, intragenic ->
                    def own = reportTablesOfPanel(meta)
                    tuple(meta,
                          (tandem     ?: []).sort { one -> one.name },
                          (intragenic ?: []).sort { one -> one.name },
                          tbam, tbai, hbam, hbai,
                          params.panels[meta.panel]?.evidence_rules
                              ? file(params.panels[meta.panel].evidence_rules, checkIfExists: true)
                              : file("${projectDir}/assets/NO_FILE"),
                          own.collect { pair -> pair[0] }, own.collect { pair -> pair[1] })
                }
            IGV_DUPLICATION_PAGES(
                ch_dup_pages,
                file(params.t2t_fasta,  checkIfExists: true),
                file(params.t2t_fai,    checkIfExists: true),
                file(params.hg38_fasta, checkIfExists: true),
                file(params.hg38_fai,   checkIfExists: true),
                file("${projectDir}/bin/report_builder", checkIfExists: true),
                report_asset_tables
            )
        }
    }

    // 4a. versions_table_v1. One table of the versions this run was made
    //    with. Every step sends its versions.yml to the topic 'versions';
    //    the step that reads the topic does not send to it, and neither may
    //    a step that reads the table (it would wait for itself). The files
    //    are joined by their text, each text once and sorted, so that the
    //    same versions give the same input whatever the order the steps
    //    finished in. The commit of the pipeline is read by the step itself
    //    (pipeline_commit_v1), not stated here.
    COLLECT_VERSIONS(
        Channel.topic('versions')
            .map { yml -> yml.text.endsWith('\n') ? yml.text : yml.text + '\n' }
            .unique()
            .collectFile(name: 'step_versions.yml', sort: true),
        [ "${workflow.manifest.name}=${workflow.manifest.version}",
          "Nextflow=${nextflow.version}" ]
    )

    //     What the run published (pipeline_checks_v1). The versions table
    //     exists only when every other step has ended, so the step that
    //     reads the output folder takes it as its first input; the report
    //     of a case comes after that step, and the page of the run after
    //     the reports. None of the three sends to the topic.
    ch_checked_cases = PREPARE_INPUT.out.minknow_bams
        .filter { meta, _inp -> hasCaseReport(meta) }
        .map    { meta, _inp -> [meta.id, meta.panel, reportRunState(meta, reportConditionNames())] }
        .toSortedList { a, b -> a[0] <=> b[0] }
        .filter { cases -> cases }
    if (!params.skip_case_report) {
        PIPELINE_CHECKS(
            COLLECT_VERSIONS.out.table,
            ch_checked_cases,
            file("${projectDir}/assets/report_inputs.tsv", checkIfExists: true),
            file(params.outdir).toAbsolutePath().toString()
        )
        // The row of the sample sheet of each case, as the sheet states it.
        SAMPLE_SHEET_ROW(
            PREPARE_INPUT.out.sample_sex
                .filter { meta, _sex -> hasCaseReport(meta) }
                .join(PREPARE_INPUT.out.stated_values,      by: 0)
                .join(PREPARE_INPUT.out.copy_number_choice, by: 0)
                .join(PREPARE_INPUT.out.disease_group,      by: 0)
                .map { meta, sex, stated, choice, group ->
                    tuple(meta,
                          [['sample_id', meta.id], ['panel', meta.panel],
                           ['timepoint', meta.timepoint ?: ''], ['notes', meta.notes ?: ''],
                           ['enrichment_bed_md5', meta.enrichment?.md5 ?: ''],
                           ['enrichment_bed', meta.enrichment?.sheet_bed_name ?: ''],
                           ['sex', sex], ['dna_index', stated.dna_index ?: ''],
                           ['copy_number_hypothesis', choice]] + (group ? [['disease_group', group]] : []),
                          stated.blast_percent ?: '.', stated.age_years ?: '.', stated.tumour_percent ?: '.')
                },
            file(params.sample_sheet_columns, checkIfExists: true)
        )
    }

    // 4b. case_report_v1. The report of a case, for a sample whose panel
    //     block says case_report. Its files come through channels, each
    //     with its kind of assets/report_inputs.tsv: the map below is the
    //     one place that says which output of which step is which kind.
    //     tests/test_report_case_step.py holds the map to the asset tables:
    //     every kind a table of the report reads is handed over, and every
    //     kind handed over is a kind of the table.
    //
    //     The copy number of a sample: every hypothesis of the fit with its
    //     segments, its arms, its karyotype record and its picture, the
    //     hypothesis the pipeline selected, what the fit measured, and the
    //     three tables the page draws its tracks from. The fit gives out the files of all its
    //     hypotheses as one list; they are told apart by their endings. A
    //     sample whose panel has no fit has none of these, and the tables
    //     of its report read "not run".
    //
    //     The gene-level copy number of a sample: the table of regions as
    //     it is published (completed by the copy state step for a panel
    //     that names copy_state_columns and gene_cnv_rules, the table of
    //     the gene-level steps for any other), the segments, the junctions
    //     beside a change of depth, the chromosomes, and the pictures of
    //     the regions, which the step gives out as one folder.
    //
    //     The rules files of the pipeline go with each sample
    //     (reportRuleFiles): the builder works the copy state under every
    //     hypothesis out for the tables whose columns follow the hypothesis
    //     the reader chooses, as the copy state step does for the one the
    //     pipeline selected.
    //
    //     The files of a sample are grouped once every step has finished
    //     and sorted by kind and name, so that the same files give the same
    //     task whatever order they arrived in. A sample of such a panel
    //     with no file at all still gets its report: every table of it
    //     then reads "not run".
    //
    //     The state of the run goes with each sample (reportRunState): for
    //     every condition under which a step writes a file the report reads,
    //     whether it holds. A table without a file then says which step did
    //     not run and why (a switch that is off, a key the panel block does
    //     not name), and a tab whose switch is off says so.
    //
    //     The tables of the germline tab, written while
    //     params.germline_disclosure is on: the candidates among the small
    //     variants as they are published (completed by the copy state step
    //     for a panel that names copy_state_columns), the count their step
    //     writes, and the junction records in the germline genes.
    //
    //     The tables of the pharmacogenomics tab, written while
    //     params.pharmacogenomics is on: the table of entries as it is
    //     published (completed by the depth facts step for a panel that
    //     names pgx_depth_facts_columns, by the copy state step for one that
    //     names copy_state_columns only, as its own step wrote it for any
    //     other), the positions, the statement on phase of the pairs, and
    //     the depth facts.
    //
    //     The methylation add-ons, each where its switch is on: the status
    //     row of the step, and from the folder of the tool's results its
    //     class table and its page of the sample with the index that names
    //     the row of the status table the page belongs to; of the multiome
    //     add-on also its page of the batch and its own tables as it wrote
    //     them (markers, signature readings, predicted expression) and its
    //     file of figures, the one source of the pictures and of the marrow
    //     panel. Nothing on mutations is taken from this tool. Where it was
    //     given only the reads outside the targets, the table of what was
    //     left out comes with them.
    if (!params.skip_case_report && !params.skip_t2t_track && !params.skip_hg38_track) {
        def cn_ran    = params.copy_number
        def cn_files  = cn_ran ? COPY_NUMBER.out.results : Channel.empty()
        def cn_tracks = cn_ran ? COPY_NUMBER.out.tracks  : Channel.empty()
        def multiome_files   = params.sparsh_multiome
            ? SPARSH_MULTIOME.out.results.map { meta, folder -> tuple(meta, filesBelow(folder)) } : Channel.empty()
        def pgx_after_state = pgx_ran
            ? PGX.out.table
                  .filter { meta, _table -> !params.panels[meta.panel]?.copy_state_columns }
                  .mix(COPY_STATE_TABLES.out.pharmacogenomics)
            : Channel.empty()
        def pgx_published = pgx_ran
            ? pgx_after_state
                  .filter { meta, _table -> !params.panels[meta.panel]?.pgx_depth_facts_columns }
                  .mix(PGX_DEPTH.out.table)
            : Channel.empty()
        def classifier_files = params.sparsh
            ? SPARSH.out.results.map { meta, folder -> tuple(meta, filesInside(folder)) } : Channel.empty()
        // What four outside services say of the rows of the clinical table
        // of small variants is asked here, when the report of a case is
        // built, for the samples that get one. Each service has its own
        // switch; the answers of a case are kept under the output folder,
        // where the step reads them before it asks. The answers file is one
        // of the files of the report; a service that gave no answer says so
        // there, and the step does not fail.
        REPORT_VARIANT_SERVICES(
            HG38_TRACK.out.small_variants_pass.filter { meta, _table -> hasCaseReport(meta) },
            file(params.small_variant_services,      checkIfExists: true),
            file(params.small_variant_service_rules, checkIfExists: true),
            file(params.small_variant_rules,         checkIfExists: true),
            serviceSwitches(params.small_variant_services),
            file("${params.outdir}/annotation_cache").toAbsolutePath().toString()
        )
        // Two facts read from the alignments for the report, shown beside the
        // support of a junction and beside the reads of a variant. No step
        // reads either, and no table of findings is changed.
        JUNCTIONS_ON_HG38(
            T2T_TRACK.out.published_junctions
                .filter { meta, _table -> readsAlignmentFacts(meta) }
                .join(T2T_TRACK.out.t2t_bam_bai, by: 0)
                .join(HG38_TRACK.out.hg38_bam_bai, by: 0)
                .map { meta, table, tbam, tbai, hbam, hbai ->
                    tuple(meta, table, tbam, tbai, hbam, hbai,
                          file(params.panels[meta.panel].evidence_rules, checkIfExists: true),
                          params.panels[meta.panel]?.junctions_by_orientation ? true : false)
                },
            file(params.alignment_fact_rules, checkIfExists: true)
        )
        ALLELE_MOLECULES(
            HG38_TRACK.out.small_variants_pass
                .mix(HG38_TRACK.out.germline_candidates, HG38_TRACK.out.small_variants_exons)
                .filter { meta, _table -> readsAlignmentFacts(meta) }
                .groupTuple(by: 0)
                .join(HG38_TRACK.out.hg38_bam_bai, by: 0)
                .map { meta, tables, bam, bai ->
                    tuple(meta, tables.toList().sort { one -> one.name }, bam, bai,
                          file(params.panels[meta.panel].evidence_rules, checkIfExists: true))
                },
            file(params.alignment_fact_rules, checkIfExists: true)
        )
        // The reads of each row of the clinical table on each strand, and the
        // reads at every hotspot of the panel whatever the callers say, both
        // with the same places of the normals. Facts beside the calls: no step
        // reads them but the pages of the hotspots and the report.
        SMALL_VARIANT_READS(
            HG38_TRACK.out.small_variants_pass
                .filter { meta, _table -> readsAlignmentFacts(meta) }
                .join(HG38_TRACK.out.small_variants, by: 0)
                .join(HG38_TRACK.out.small_variants_index, by: 0)
                .join(HG38_TRACK.out.hg38_bam_bai, by: 0)
                .map { meta, table, every, every_index, bam, bai ->
                    tuple(meta, table, every, every_index, bam, bai, hotspotsOf(meta),
                          file(params.panels[meta.panel].evidence_rules, checkIfExists: true))
                },
            normalsTable(),
            file(params.hg38_fasta,           checkIfExists: true),
            file(params.hg38_fai,             checkIfExists: true),
            file(params.transcript_exons_hg38, checkIfExists: true),
            file(params.hotspot_regions,      checkIfExists: true),
            file(params.normal_read_rules,    checkIfExists: true),
            file(params.alignment_fact_rules, checkIfExists: true)
        )
        if (!params.skip_igv) {
            IGV_HOTSPOT_PAGES(
                SMALL_VARIANT_READS.out.hotspots
                    .join(HG38_TRACK.out.hg38_bam_bai, by: 0)
                    .map { meta, table, bam, bai ->
                        def own = reportTablesOfPanel(meta)
                        tuple(meta, table, bam, bai,
                              file(params.small_variant_rules, checkIfExists: true),
                              own.collect { pair -> pair[0] }, own.collect { pair -> pair[1] })
                    },
                file(params.hg38_fasta, checkIfExists: true),
                file(params.hg38_fai,   checkIfExists: true),
                file("${projectDir}/bin/report_builder", checkIfExists: true),
                report_asset_tables
            )
        }
        // In how many normals the place of each finding was found. Marks beside the
        // rows, from the lists of the panel's normals; without lists no step runs.
        if (params.normal_lists) {
            NORMAL_LIST_MARKS(
                T2T_TRACK.out.published_junctions
                    .mix(T2T_TRACK.out.germline_gene_sv)
                    .filter { meta, _table -> readsAlignmentFacts(meta) }
                    .groupTuple(by: 0)
                    .join(HG38_TRACK.out.small_variants_pass
                              .mix(HG38_TRACK.out.germline_candidates, HG38_TRACK.out.small_variants_exons)
                              .groupTuple(by: 0), by: 0)
                    .join(cn_files.map { meta, files -> tuple(meta, filesEnding(files, '.segments.tsv')) }, by: 0, remainder: true)
                    .filter { row -> row[1] && row[2] }
                    .join(T2T_TRACK.out.gene_cnv
                              .mix(ch_qc_figures.qc_region_depth ?: Channel.empty())
                              .groupTuple(by: 0), by: 0, remainder: true)
                    .filter { row -> row[1] && row[2] }
                    .map { meta, junctions, variants, segments, regions -> tuple(meta, junctions, variants, segments ?: [], regions ?: []) }
                    .join(HG38_TRACK.out.hg38_bam_bai, by: 0)
                    .map { meta, junctions, variants, segments, regions, bam, bai ->
                        tuple(meta, junctions.toList().sort { one -> one.name }, variants.toList().sort { one -> one.name }, segments, bam, bai,
                              hotspotsOf(meta), file(params.panels[meta.panel].evidence_rules, checkIfExists: true),
                              regions.toList().sort { one -> one.name })
                    },
                normalLists(),
                normalsTable(),
                file(params.hg38_fasta,            checkIfExists: true),
                file(params.hg38_fai,              checkIfExists: true),
                file(params.transcript_exons_hg38, checkIfExists: true),
                file(params.hotspot_regions,       checkIfExists: true),
                file(params.normal_list_rules,     checkIfExists: true),
                file(params.alignment_fact_rules,  checkIfExists: true)
            )
        }
        def report_kinds = [
            sample_sheet            : SAMPLE_SHEET_ROW.out.table,
            basecalling             : BASECALLING.out.table,
            enrichment_status       : ENRICHMENT_RECORD.out.status,
            not_assessed            : ENRICHMENT_RECORD.out.not_assessed,
            enrichment_depth        : ENRICHMENT_GATE.out.depth,
            enrichment_depth_realigned : ENRICHMENT_RECORD.out.realigned_depth,
            enrichment_depth_intervals : ENRICHMENT_GATE.out.intervals,
            enrichment_file_record  : ENRICHMENT_GATE.out.report,
            sample_sex              : T2T_TRACK.out.sample_sex,
            sample_sex_readings     : SAMPLE_SEX_READINGS.out.readings,
            qc_figures              : ch_qc_figures.qc_figures ?: Channel.empty(),
            qc_region_depth         : ch_qc_figures.qc_region_depth ?: Channel.empty(),
            qc_depth_curve          : ch_qc_figures.qc_depth_curve ?: Channel.empty(),
            qc_length_histogram     : ch_qc_figures.qc_length_histogram ?: Channel.empty(),
            qc_quality_histogram    : ch_qc_figures.qc_quality_histogram ?: Channel.empty(),
            xy_window               : T2T_TRACK.out.qc_xy_window,
            junctions               : T2T_TRACK.out.published_junctions,
            junctions_on_hg38       : JUNCTIONS_ON_HG38.out.table,
            normals_junctions       : params.normal_lists ? NORMAL_LIST_MARKS.out.junctions : Channel.empty(),
            normals_variants        : params.normal_lists ? NORMAL_LIST_MARKS.out.variants  : Channel.empty(),
            normals_segments        : params.normal_lists ? NORMAL_LIST_MARKS.out.segments  : Channel.empty(),
            normals_regions         : params.normal_lists ? NORMAL_LIST_MARKS.out.regions   : Channel.empty(),
            junctions_excluded      : T2T_TRACK.out.excluded_junctions,
            tandem_duplications     : HG38_TRACK.out.focal_dup,
            intragenic_duplications : T2T_TRACK.out.focal_dup,
            igv_junction_pages      : params.skip_igv ? Channel.empty() : IGV_SNAPSHOTS.out.junction_pages,
            igv_duplication_pages   : (params.skip_igv || params.skip_focal_dup)
                                          ? Channel.empty() : IGV_DUPLICATION_PAGES.out.pages,
            igv_variant_table_pages : params.skip_igv ? Channel.empty() : IGV_VARIANT_PAGES.out.pages,
            igv_hotspot_pages       : params.skip_igv ? Channel.empty() : IGV_HOTSPOT_PAGES.out.pages,
            cn_hypotheses           : cn_ran ? COPY_NUMBER.out.hypotheses         : Channel.empty(),
            cn_selected             : cn_ran ? COPY_NUMBER.out.selected           : Channel.empty(),
            cn_hypothesis_segments  : cn_files.map { meta, files -> tuple(meta, filesEnding(files, '.segments.tsv')) },
            cn_hypothesis_arms      : cn_ran ? COPY_NUMBER.out.arms               : Channel.empty(),
            cn_hypothesis_karyotype : cn_files.map { meta, files -> tuple(meta, filesEnding(files, '.karyotype.json')) },
            cn_hypothesis_picture   : cn_ran ? COPY_NUMBER.out.plots              : Channel.empty(),
            cn_track_on_target      : cn_tracks.map { meta, _depth, sites, _blocks -> tuple(meta, sites) },
            cn_track_two_read       : cn_tracks.map { meta, _depth, _sites, blocks -> tuple(meta, blocks) },
            cn_allele_segments      : cn_ran ? COPY_NUMBER.out.allele_segments    : Channel.empty(),
            cn_windows              : cn_ran ? COPY_NUMBER.out.windows            : Channel.empty(),
            cn_two_read_bins        : cn_ran ? COPY_NUMBER.out.two_read_bins      : Channel.empty(),
            cn_bins                 : cn_ran ? COPY_NUMBER.out.bins               : Channel.empty(),
            cn_fine_bins            : cn_ran ? COPY_NUMBER.out.fine_bins          : Channel.empty(),
            cn_one_allele           : one_allele_ran ? ONE_ALLELE.out.table       : Channel.empty(),
            cn_calibration          : cn_ran ? COPY_NUMBER.out.calibration        : Channel.empty(),
            cn_crosscheck_summary   : cn_ran ? COPY_NUMBER.out.crosscheck_summary : Channel.empty(),
            cn_crosscheck           : cn_ran ? COPY_NUMBER.out.crosscheck         : Channel.empty(),
            gene_regions            : T2T_TRACK.out.gene_cnv
                                          .filter { meta, _table -> !(params.panels[meta.panel]?.copy_state_columns &&
                                                                      params.panels[meta.panel]?.gene_cnv_rules) }
                                          .mix(COPY_STATE_TABLES.out.gene_cnv),
            gene_segments           : T2T_TRACK.out.gene_cnv_segments,
            normals_cnv             : normals_cnv_ran ? COPY_NUMBER_NORMALS.out.verdicts : Channel.empty(),
            normals_cnv_regions     : normals_cnv_ran ? COPY_NUMBER_NORMALS.out.regions  : Channel.empty(),
            normals_cnv_segments    : normals_cnv_ran ? COPY_NUMBER_NORMALS.out.segments : Channel.empty(),
            normals_arms            : normals_cnv_ran ? COPY_NUMBER_NORMALS.out.arms     : Channel.empty(),
            normals_cnv_pool        : normals_cnv_ran ? COPY_NUMBER_NORMALS.out.pool     : Channel.empty(),
            gene_bins               : T2T_TRACK.out.gene_cnv_bins,
            junction_depth_support  : T2T_TRACK.out.sv_depth_support,
            chromosome_depth        : T2T_TRACK.out.chrom_cnv,
            gene_plots              : T2T_TRACK.out.gene_cnv_plots.map { meta, folder -> tuple(meta, filesInside(folder)) },
            variants_pass           : HG38_TRACK.out.small_variants_pass,
            variant_services        : REPORT_VARIANT_SERVICES.out.answers,
            allele_molecules        : ALLELE_MOLECULES.out.table,
            variant_strands         : SMALL_VARIANT_READS.out.strands,
            hotspot_reads           : SMALL_VARIANT_READS.out.hotspots,
            variants_all            : HG38_TRACK.out.small_variants_exons,
            variant_filter_counts   : HG38_TRACK.out.small_variant_counts,
            variant_exon_counts     : HG38_TRACK.out.small_variant_exon_counts,
            germline_candidates     : HG38_TRACK.out.germline_candidates
                                          .filter { meta, _table -> !params.panels[meta.panel]?.copy_state_columns }
                                          .mix(COPY_STATE_TABLES.out.germline_candidates),
            germline_candidate_counts : HG38_TRACK.out.germline_candidate_counts,
            germline_gene_sv        : T2T_TRACK.out.germline_gene_sv,
            pharmacogenomics        : pgx_published,
            pgx_entries             : pgx_ran ? PGX.out.entries     : Channel.empty(),
            pgx_named_positions     : pgx_ran ? PGX.out.named       : Channel.empty(),
            pgx_positions           : pgx_ran ? PGX.out.positions   : Channel.empty(),
            pgx_phase_pairs         : pgx_ran ? PGX.out.pairs       : Channel.empty(),
            pgx_depth_facts         : pgx_ran ? PGX_DEPTH.out.facts : Channel.empty(),
            pgx_entry_deletions     : pgx_ran ? PGX_DEPTH.out.entries : Channel.empty(),
            methylation_status      : params.sparsh_multiome ? ch_multiome_status : Channel.empty(),
            methylation_class       : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.class_call.tsv')) },
            methylation_markers     : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.markers.tsv')) },
            methylation_page        : multiome_files.map { meta, files ->
                                          tuple(meta, filesEnding(files, '.expr_report.html') + filesEnding(files, '.expr_report.pages.tsv')) },
            methylation_batch_page  : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '_batch_report.html')) },
            methylation_signatures  : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, 'cohort_signature_rows.tsv')) },
            methylation_expression  : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.virtual_rnaseq_tpm.tsv.gz')) },
            multiome_reads          : (params.sparsh_multiome && canLeaveOutTargets())
                                          ? OFF_TARGET_READS.out.table : Channel.empty(),
            methylation_figures     : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.figures.json')) },
            outside_classifiers     : params.sparsh_multiome ? SPARSH_MULTIOME.out.outside : Channel.empty(),
            sparsh_status           : params.sparsh ? SPARSH.out.status : Channel.empty(),
            sparsh_class            : classifier_files.map { meta, files -> tuple(meta, filesEnding(files, '.class_call.tsv')) },
            sparsh_page             : classifier_files.map { meta, files ->
                                          tuple(meta, filesEnding(files, '.report.html') + filesEnding(files, '.report.pages.tsv')) },
        ]
        def report_condition_names = reportConditionNames()
        ch_report_files = Channel.empty()
        report_kinds.each { kind, found ->
            ch_report_files = ch_report_files.mix(
                found.flatMap { meta, files ->
                    (files instanceof List ? files : [files]).collect { one -> tuple(meta.id, kind, one) }
                })
        }
        // The records of the run and of the panel, for every case; and what
        // the step on the published files wrote for each.
        def ch_ids = PREPARE_INPUT.out.minknow_bams
            .filter { meta, _inp -> hasCaseReport(meta) }
            .map    { meta, _inp -> meta }
        ch_report_files = ch_report_files
            .mix(forEachCase(ch_ids.map { meta -> meta.id }, 'software_versions', COLLECT_VERSIONS.out.table))
            .mix(forEachCase(ch_ids.map { meta -> meta.id }, 'code_symbols', PANEL_GATE.out.code_symbols))
            .mix(ch_ids.map { meta -> tuple(meta.panel, meta.id) }
                     .combine(PANEL_GATE.out.report, by: 0)
                     .map { _panel, id, table -> tuple(id, 'panel_consistency', table) })
            .mix(byCaseName(PIPELINE_CHECKS.out.checks, 'pipeline_checks', '.pipeline_checks.tsv'))
            .mix(byCaseName(PIPELINE_CHECKS.out.files,  'published_files', '.published_files.tsv'))
        ch_report_cases = PREPARE_INPUT.out.minknow_bams
            .map    { meta, _inp -> tuple(meta.id, meta) }
            .filter { _id, meta -> hasCaseReport(meta) }
            .join(ch_report_files.groupTuple(by: 0), by: 0, remainder: true)
            // files of a sample whose panel has no such report
            .filter { row -> row[1] instanceof Map }
            .map { row ->
                def pairs = (row.size() > 3 && row[2] != null) ? [row[2], row[3]].transpose() : []
                pairs = pairs.sort { a, b -> a[0] <=> b[0] ?: a[1].name <=> b[1].name }
                def rules = reportRuleFiles(row[1])
                def own = reportTablesOfPanel(row[1])
                tuple(row[1], pairs.collect { pair -> pair[0] }, pairs.collect { pair -> pair[1] },
                      rules.collect { rule -> rule[0] }, rules.collect { rule -> rule[1] },
                      reportRunState(row[1], report_condition_names),
                      own.collect { pair -> pair[0] }, own.collect { pair -> pair[1] })
            }
        REPORT_CASE(
            ch_report_cases,
            file("${projectDir}/bin/report_builder", checkIfExists: true),
            report_asset_tables,
            file("${projectDir}/assets/vendor", checkIfExists: true)
        )

        // The page of the run: a link to each report, and what the checks
        // said of it.
        RUN_INDEX(
            ch_checked_cases.map { cases -> cases.collect { row -> [row[0], row[1]] } },
            REPORT_CASE.out.check.map { _meta, said -> said }
                .mix(PIPELINE_CHECKS.out.checks.flatten())
                .toSortedList { a, b -> a.name <=> b.name },
            COLLECT_VERSIONS.out.table
        )
    }

    // 5. Report. The bundle is assembled by scanning the published output
    //    tree, so it must not start until publishDir has run for everything
    //    that feeds it. Nextflow has no "after publish" dependency, so the
    //    completion signals of the producing processes are collected and
    //    handed in as an ordering input.
    //
    //    IGV_SNAPSHOTS was absent from that set, so the bundle had no
    //    dependency on it at all and could start while snapshots were still
    //    being written. Observed as a failure on a page the snapshot process
    //    had named in its manifest but not yet finished writing; a re-run
    //    succeeded because by then it had.
    //
    //    The bundle and the dashboard made from it serve the panels without
    //    a report of the case. A sample whose panel block says case_report
    //    is in neither: its report takes its files through channels (4b). A
    //    run of such samples alone does not start these steps.
    ch_igv_ready = (params.skip_igv || params.skip_t2t_track || params.skip_hg38_track)
        ? Channel.value([])
        : IGV_SNAPSHOTS.out.igv.collect(flat: false).ifEmpty([])

    if (!params.skip_report && !params.skip_t2t_track && !params.skip_hg38_track) {
        ch_ready = T2T_TRACK.out.qc_summary.collect(flat: false).ifEmpty([])
            .mix(T2T_TRACK.out.translocations.collect(flat: false).ifEmpty([]))
            .mix(T2T_TRACK.out.gene_cnv.collect(flat: false).ifEmpty([]))
            .mix(COPY_STATE_TABLES.out.gene_cnv.collect(flat: false).ifEmpty([]))
            .mix(HG38_TRACK.out.al_report.collect(flat: false).ifEmpty([]))
            .mix(HG38_TRACK.out.focal_dup.collect(flat: false).ifEmpty([]))
            .mix(ENRICHMENT_RECORD.out.status.collect(flat: false).ifEmpty([]))
            .mix(ch_igv_ready)
            .collect()

        // Each sample's own panel BEDs, by the lookup every other step
        // uses. The bundle slices a sample's alignments to them.
        ch_dashboard_samples = PREPARE_INPUT.out.minknow_bams
            .filter { meta, _inp -> !params.panels[meta.panel]?.case_report }
        ch_sample_panels = ch_dashboard_samples
            .map { meta, _inp ->
                [meta.id, meta.panel,
                 file(panelPath(meta, 't2t_chr')).name,
                 file(panelPath(meta, 'hg38')).name].join('\t')
            }
            .toSortedList()
            .filter { rows -> rows }
        ch_panel_beds = ch_dashboard_samples
            .flatMap { meta, _inp -> [panelPath(meta, 't2t_chr'), panelPath(meta, 'hg38')] }
            .unique()
            .map { bed -> file(bed, checkIfExists: true) }
            .collect()

        REPORT_BUNDLE(
            ch_ready,
            file("${projectDir}/bin/build_report_bundle.sh", checkIfExists: true),
            ch_sample_panels,
            ch_panel_beds,
            params.outdir,
            params.report_bundle_name
        )
        DASHBOARD(REPORT_BUNDLE.out.bundle,
                  file("${projectDir}/bin/dashboard_builder", checkIfExists: true),
                  file(params.cnv_priority_regions, checkIfExists: true))
        EMBED_REPORT_ASSETS(DASHBOARD.out.bundle)
        REPORT_ZIP(EMBED_REPORT_ASSETS.out.bundle)
    }
}
