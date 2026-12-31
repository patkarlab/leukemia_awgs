/*
 * T2T_TRACK
 *
 * Realign to T2T-CHM13v2.0, call SVs with three callers, merge with SURVIVOR,
 * and annotate against the acute-leukaemia fusion dictionary and anchor table.
 * KMT2A-PTD is called here rather than on hg38 because it depends on
 * supplementary alignments inside 11q23, which hg38 alt-contigs disturb.
 *
 * Input:  [meta, minknow_bam]
 */

include { REALIGN_T2T          } from '../../modules/local/realign_t2t.nf'
include { SNIFFLES             } from '../../modules/local/sniffles.nf'
include { CUTESV               } from '../../modules/local/cutesv.nf'
include { SEVERUS              } from '../../modules/local/severus.nf'
include { SURVIVOR_MERGE       } from '../../modules/local/survivor_merge.nf'
include { NANOMONSV            } from '../../modules/local/nanomonsv.nf'
include { SAVANA               } from '../../modules/local/savana.nf'
include { ANNOTATE_AL_FUSIONS  } from '../../modules/local/annotate_al_fusions.nf'
include { AUGMENT_SV_SUPPORT   } from '../../modules/local/augment_sv_support.nf'
include { JUNCTION_EVIDENCE    } from '../../modules/local/junction_evidence.nf'
include { JUNCTION_CARRIERS    } from '../../modules/local/junction_carriers.nf'
include { MERGE_TRANSLOCATIONS } from '../../modules/local/merge_translocations.nf'
include { GERMLINE_GENE_SV     } from '../../modules/local/germline_gene_sv.nf'
include { QC_ONTARGET          } from '../../modules/local/qc_ontarget.nf'
include { QC_XY_WINDOW         } from '../../modules/local/qc_xy_window.nf'
include { FOCAL_INTRAGENIC_DUP } from '../../modules/local/focal_intragenic_dup.nf'
include { DUPLICATION_EVIDENCE as INTRAGENIC_DUP_EVIDENCE } from '../../modules/local/duplication_evidence.nf'
include { PANEL_BINS; PANEL_DEPTH } from '../../modules/local/panel_depth.nf'
include { GENE_CNV             } from '../../modules/local/gene_cnv.nf'
include { SAMPLE_SEX           } from '../../modules/local/sample_sex.nf'
include { GENE_CNV_JUNCTIONS   } from '../../modules/local/gene_cnv_junctions.nf'
include { GENE_CNV_RUN         } from '../../modules/local/gene_cnv_run.nf'
include { panelPath; panelTable } from './utils.nf'
include { focalTargets         } from './utils.nf'

workflow T2T_TRACK {

    take:
    minknow_bams
    sheet_sex       // meta, sex as the sample sheet gives it: male, female or ''
    sequencer_files // meta, the folder of the sequencer's files (or one file), before the
                    // merge: the pore and the time of the reads that support a junction

    main:
    REALIGN_T2T(minknow_bams)
    t2t_bam_bai = REALIGN_T2T.out.bam_bai            // [meta, bam, bai]

    // The sex of each sample, read once, for every step whose reading
    // depends on it: the sample sheet where it gives a sex, otherwise depth
    // on this alignment. The sex of the sheet is no part of a sample's
    // meta, so that no other step depends on it; it reaches this step as a
    // value of its own, looked up by sample id.
    sex_of_sheet = sheet_sex
        .map { meta, sex -> [meta.id, sex] }
        .toList()
        .map { pairs -> pairs.collectEntries { pair -> [(pair[0]): pair[1]] } }
    SAMPLE_SEX(
        t2t_bam_bai
            .combine(sex_of_sheet)
            .map { meta, bam, bai, sexes -> tuple(meta, bam, bai, sexes[meta.id] ?: '') },
        file(params.sample_sex_rules, checkIfExists: true)
    )
    // Attach each sample's own panel BED, so an AML and an ALL sample in the
    // same run each get theirs.
    with_bed = t2t_bam_bai.map { meta, bam, bai ->
        tuple(meta, bam, bai, file(panelPath(meta, 't2t_chr'), checkIfExists: true))
    }

    // What was enriched for this sample. For a sample whose MinKNOW target
    // BED is the current release this is the panel BED itself. For one
    // enriched with an older release it is that release's intervals: depth
    // over an interval that was never enriched is not a QC failure, and a
    // copy-number call there would be a call on background reads.
    with_targets = t2t_bam_bai.map { meta, bam, bai ->
        tuple(meta, bam, bai,
              file(panelPath(meta, meta.enrichment.targets), checkIfExists: true))
    }

    if (!params.skip_qc) {
        // For a panel whose block names qc_figures_rules the step also writes
        // what the quality figures of the case are counted from.
        QC_ONTARGET(with_targets.map { meta, bam, bai, bed ->
            def rules = params.panels[meta.panel]?.qc_figures_rules
            tuple(meta, bam, bai, bed, file(rules ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
        })

        // Were the reads of a panel window on X rejected during sequencing?
        // Read on the intervals that were enriched for the sample, for a
        // panel whose block names a rules table. The step describes and
        // gates nothing. One step reads its table: the gene-level step
        // below, for the share of the reads of that window that were kept
        // during sequencing. Beside what the reads
        // say stands what the sample sheet declares: the interval file of
        // the run and the reference it is written for.
        QC_XY_WINDOW(
            with_targets
                .filter { meta, _bam, _bai, _bed -> params.panels[meta.panel]?.qc_xy_window_rules }
                .map { meta, bam, bai, bed ->
                    tuple(meta, bam, bai, bed,
                          file(params.panels[meta.panel].qc_xy_window_rules, checkIfExists: true),
                          (meta.enrichment?.file_name ?: '').toString(),
                          (meta.enrichment?.reference ?: '').toString())
                },
            file(params.sample_sex_rules, checkIfExists: true)
        )
    }

    // Intragenic duplications. Each sample is paired with every target in
    // scope for its panel, so an AML and an ALL sample in the same run scan
    // different gene sets from the same table.
    ch_intragenic_dup = Channel.empty()
    if (!params.skip_focal_dup) {
        intragenic_in = with_bed
            .combine(focalTargets('t2t', 'split_read'))
            .filter { meta, bam, bai, bed, target ->
                target.disease == 'BOTH' || meta.disease_scope == 'ANY' ||
                    target.disease == meta.disease_scope
            }
            // duplication_facts: a panel whose block says so hands the
            // caller its gene model on this reference, and its table of
            // coding exons on this reference where the block names one;
            // any other panel hands it nothing and its table is what it
            // always was.
            .map { meta, bam, bai, bed, target ->
                def block = params.panels[meta.panel]
                tuple(meta, bam, bai, bed, target,
                      file(block?.duplication_facts
                               ? panelPath(meta, 'gene_model_t2t')
                               : "${projectDir}/assets/NO_FILE", checkIfExists: true),
                      file(block?.duplication_facts && block?.coding_exons_t2t
                               ? panelPath(meta, 'coding_exons_t2t')
                               : "${projectDir}/assets/NO_FILE", checkIfExists: true))
            }
        FOCAL_INTRAGENIC_DUP(
            intragenic_in,
            file(params.focal_dup_exon_bed_t2t ?: "${projectDir}/assets/NO_FILE"),
            file(params.focal_dup_simple_repeat_bed_t2t ?: "${projectDir}/assets/NO_FILE", checkIfExists: true)
        )

        // The tables as they are published and as the steps after this one
        // read them. A panel whose block names evidence rules and asks for
        // the facts of the duplications has each table completed by
        // INTRAGENIC_DUP_EVIDENCE (the default view, the run-mates, the stored
        // set), which publishes it under the caller's name; any other
        // panel keeps the caller's table. The run-mates of a table are the
        // tables of the same caller for the same gene (the name of the
        // table without the sample) of the other samples of the run on
        // the same panel.
        ch_ruled_intragenic = FOCAL_INTRAGENIC_DUP.out.tsv
            .filter { meta, _table -> params.panels[meta.panel]?.evidence_rules &&
                                      params.panels[meta.panel]?.duplication_facts }
        ch_intragenic_by_gene = ch_ruled_intragenic
            .map { meta, table -> tuple("${meta.panel} ${table.name - (meta.id + '.')}", meta.id, table) }
            .groupTuple(by: 0)
        INTRAGENIC_DUP_EVIDENCE(
            ch_ruled_intragenic
                .map { meta, table -> tuple("${meta.panel} ${table.name - (meta.id + '.')}", meta, table) }
                .combine(ch_intragenic_by_gene, by: 0)
                .map { _key, meta, table, ids, tables ->
                    def mates = [ids, tables].transpose()
                        .findAll { pair -> pair[0] != meta.id }
                        .sort    { pair -> pair[0] }
                        .collect { pair -> pair[1] }
                    tuple(meta, table,
                          mates ?: [file("${projectDir}/assets/NO_FILE", checkIfExists: true)],
                          file(params.panels[meta.panel].evidence_rules, checkIfExists: true))
                },
            file(params.stored_duplications ?: "${projectDir}/assets/NO_FILE", checkIfExists: true)
        )
        ch_intragenic_dup = FOCAL_INTRAGENIC_DUP.out.tsv
            .filter { meta, _table -> !(params.panels[meta.panel]?.evidence_rules &&
                                        params.panels[meta.panel]?.duplication_facts) }
            .mix(INTRAGENIC_DUP_EVIDENCE.out.tsv)
    }

    // Gene-level CNV. Every other sample on the same panel and enriched for
    // the same intervals is handed in as a reference; the sample itself is
    // dropped from its own reference set. A sample enriched with another
    // release of the target BED is no reference: where it was not enriched
    // it would read as a deletion, or make the tested sample read as a gain.
    //
    // A panel block that names a rules table (key gene_cnv_rules) gets the
    // statement of the reference in every table and the per-bin table; a
    // block without the key runs the step as it was. With the key
    // gene_transcripts beside it, exons are numbered on the transcripts of
    // that table. With a rules table the step also takes the table of
    // SAMPLE_SEX, for the copies expected on X and Y; a panel without one is
    // handed a placeholder in its place.
    // The table of regions of each sample, as the report takes it. It is
    // set below the structural calling, where the table of segments that
    // its rows count is complete.
    ch_gene_cnv_regions = Channel.empty()
    if (!params.skip_gene_cnv) {
        if (params.gene_cnv_reference != 'run-mates')
            error "gene_cnv_reference = '${params.gene_cnv_reference}': the only reference the pipeline builds today is 'run-mates'"
        // The depth of each alignment over the bins of its intervals, counted
        // once; every sample of the group reads the same files. A bins file
        // is made once for each panel and set of intervals.
        PANEL_BINS(
            with_targets
                .map { meta, _bam, _bai, bed -> tuple("${meta.panel}|${meta.enrichment.targets}".toString(), bed) }
                .unique()
        )
        PANEL_DEPTH(
            t2t_bam_bai
                .map { meta, bam, bai -> tuple("${meta.panel}|${meta.enrichment.targets}".toString(), meta, bam, bai) }
                .combine(PANEL_BINS.out.bins, by: 0)
                .map { _key, meta, bam, bai, bins -> tuple(meta, bam, bai, bins) }
        )
        ch_pool = PANEL_DEPTH.out.depth.map { meta, depth ->
            tuple("${meta.panel}|${meta.enrichment.targets}".toString(), meta.id, depth)
        }
        // Every sample with the table of QC_XY_WINDOW where that step ran
        // for it, and the placeholder where it did not.
        ch_xy_window_or_none = t2t_bam_bai
            .map { meta, _bam, _bai -> tuple(meta, file("${projectDir}/assets/NO_FILE", checkIfExists: true)) }
            .join(params.skip_qc ? Channel.empty() : QC_XY_WINDOW.out.table, by: 0, remainder: true)
            .map { meta, placeholder, table -> tuple(meta, table ?: placeholder) }
        ch_gene_cnv = with_targets
            .map { meta, _bam, _bai, bed -> tuple(meta, bed) }
            .join(PANEL_DEPTH.out.depth, by: 0)
            .map { meta, bed, depth ->
                tuple("${meta.panel}|${meta.enrichment.targets}".toString(), [meta, depth, bed])
            }
            .combine(ch_pool.map { p, id, d -> tuple(p, [id, d]) }, by: 0)
            .map { _p, self, other -> tuple(self[0], self[1], self[2], other[0], other[1]) }
            .filter { meta, _depth, _bed, oid, _od -> oid != meta.id }
            .groupTuple(by: [0, 1, 2])
            .map { meta, depth, bed, oids, odepths ->
                // sorted by sample, so that the same run gives the same input
                // whatever order the counts arrived in
                tuple(meta, depth, bed, [oids, odepths].transpose().sort { pair -> pair[0] }.collect { pair -> pair[1] },
                      file(params.panels[meta.panel].gene_cnv_rules
                               ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                      file(params.panels[meta.panel].gene_transcripts
                               ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
            }
            .join(SAMPLE_SEX.out.sex, by: 0)
            .map { meta, depth, bed, odepths, rules, transcripts, sex ->
                tuple(meta, depth, bed, odepths, rules, transcripts,
                      params.panels[meta.panel].gene_cnv_rules
                          ? sex : file("${projectDir}/assets/NO_FILE", checkIfExists: true))
            }
            // The table of the quality step on the window of X that Y also
            // carries, of the same sample: the share of the reads of that
            // window that were kept during sequencing. A sample without
            // one (quality control skipped, or a panel without that step)
            // is handed the placeholder; the gene-level step then uses the
            // fallback of its rules table and says so on the row.
            .join(ch_xy_window_or_none, by: 0)
            .map { meta, depth, bed, odepths, rules, transcripts, sex, xy_window ->
                tuple(meta, depth, bed, odepths, rules, transcripts, sex,
                      params.panels[meta.panel].gene_cnv_rules
                          ? xy_window : file("${projectDir}/assets/NO_FILE", checkIfExists: true))
            }
        GENE_CNV(ch_gene_cnv, file(params.gene_cnv_gff ?: "${projectDir}/assets/NO_FILE"))
    }

    // The table of segments of each sample as a later step takes it: the
    // one that GENE_CNV_JUNCTIONS completed where that step ran, the one of
    // GENE_CNV otherwise. And the table of depth beside junctions, where it
    // is written.
    ch_gene_cnv_segments = params.skip_gene_cnv ? Channel.empty() : GENE_CNV.out.segments
    ch_sv_depth_support  = Channel.empty()
    // The junction table of each sample as it is published: the one that
    // JUNCTION_CARRIERS completed where that step ran, the one of
    // JUNCTION_EVIDENCE otherwise. The report of a case reads this one.
    ch_published_junctions = Channel.empty()
    ch_excluded_junctions  = Channel.empty()
    // The junction records in the germline genes of the panel, where written.
    ch_germline_gene_sv    = Channel.empty()

    if (!params.skip_sv_calling) {
        SNIFFLES(t2t_bam_bai)
        CUTESV(t2t_bam_bai)
        SEVERUS(t2t_bam_bai)

        // nanomonsv: a confirmation layer for panels whose block sets
        // nanomonsv = true. It never enters the SURVIVOR merge.
        ch_nanomonsv = Channel.empty()
        if (!params.skip_nanomonsv) {
            if (!workflow.stubRun) {
                file("${params.nanomonsv_control_panel}.rearrangement.sorted.bedpe.gz", checkIfExists: true)
                file(params.nanomonsv_simple_repeat_bed, checkIfExists: true)
            }
            NANOMONSV(t2t_bam_bai.filter { meta, _bam, _bai ->
                params.panels[meta.panel]?.nanomonsv })
            ch_nanomonsv = NANOMONSV.out.result
        }

        // SAVANA: fourth caller for panels whose block sets savana = true.
        ch_savana = Channel.empty()
        if (!params.skip_savana) {
            SAVANA(t2t_bam_bai.filter { meta, _bam, _bai ->
                params.panels[meta.panel]?.savana })
            ch_savana = SAVANA.out.vcf
        }

        per_sample_for_merge = SNIFFLES.out.vcf
            .join(CUTESV.out.vcf,  by: 0)
            .join(SEVERUS.out.vcf, by: 0)
            .map { meta, sn_vcf, sn_tbi, cu_vcf, cu_tbi, sv_vcf ->
                tuple(meta, sn_vcf, cu_vcf, sv_vcf)
            }
            .join(ch_savana, by: 0, remainder: true)
            .filter { row -> row[1] != null }
            .map { meta, sn_vcf, cu_vcf, sv_vcf, sa_vcf ->
                tuple(meta, sn_vcf, cu_vcf, sv_vcf,
                      sa_vcf ?: file("${projectDir}/assets/NO_FILE", checkIfExists: true),
                      params.panels[meta.panel]?.collapse_bnd_mates ? true : false,
                      params.panels[meta.panel]?.junctions_by_orientation ? true : false)
            }

        SURVIVOR_MERGE(per_sample_for_merge)

        if (!params.skip_fusion_annotation) {
            ANNOTATE_AL_FUSIONS(
                SURVIVOR_MERGE.out.merged_vcf.map { meta, vcf, tbi ->
                    tuple(meta, vcf, tbi,
                          file(panelPath(meta, 't2t_chr'), checkIfExists: true),
                          file(panelPath(meta, 'gene_model_t2t'), checkIfExists: true),
                          file(params.panels[meta.panel].excluded_junctions_derived
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          file(params.panels[meta.panel].anchor_windows
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          // named_near_v1: the evidence rules, for the
                          // distance of a named junction to its genes
                          file(params.panels[meta.panel].evidence_rules
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          file(params.panels[meta.panel].known_places
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          file(params.cytoband_bed_t2t, checkIfExists: true),
                          // the fusion tables of the panel, or the shared ones
                          file(panelTable(meta.panel, 'fusion_dictionary', params.al_fusion_dict), checkIfExists: true),
                          file(panelTable(meta.panel, 'fusion_anchors', params.al_fusion_anchors), checkIfExists: true),
                          file(params.al_excluded_junctions ?: "${projectDir}/assets/NO_FILE"),
                          file(panelTable(meta.panel, 'lesion_targets', params.al_lesion_targets)
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
                }
            )

            // The records the exclusion list of the panel took out, for the
            // report of a case; a sample without one has no such table.
            ch_excluded_junctions = ANNOTATE_AL_FUSIONS.out.excluded

            // Layer real per-caller read support onto the annotated table,
            // then unite near-identical junctions. Drop the .tbi from
            // Sniffles/CuteSV; Severus already emits a plain .vcf.
            ch_augment_in = ANNOTATE_AL_FUSIONS.out.tsv
                .join(SNIFFLES.out.vcf, by: 0)
                .join(CUTESV.out.vcf,   by: 0)
                .join(SEVERUS.out.vcf,  by: 0)
                .map { meta, annotated, sn_vcf, sn_tbi, cu_vcf, cu_tbi, sv_vcf ->
                    tuple(meta, annotated, sn_vcf, cu_vcf, sv_vcf)
                }
                .join(ch_savana, by: 0, remainder: true)
                .filter { row -> row[1] != null }
                .map { meta, annotated, sn_vcf, cu_vcf, sv_vcf, sa_vcf ->
                    tuple(meta, annotated, sn_vcf, cu_vcf, sv_vcf,
                          sa_vcf ?: file("${projectDir}/assets/NO_FILE", checkIfExists: true))
                }
                // remainder: a sample without a nanomonsv result keeps its
                // table; the filter drops a nanomonsv result that has no
                // annotated table to join.
                .join(ch_nanomonsv, by: 0, remainder: true)
                .filter { row -> row[1] != null }
                .map { meta, annotated, sn_vcf, cu_vcf, sv_vcf, sa_vcf, nano ->
                    tuple(meta, annotated, sn_vcf, cu_vcf, sv_vcf, sa_vcf,
                          nano ?: file("${projectDir}/assets/NO_FILE", checkIfExists: true))
                }
                // The merged calls the table was made from, the two
                // switches of the panel block for this step, and the table
                // of the columns for each caller's own orientation (the
                // placeholder for a panel that names none).
                .join(SURVIVOR_MERGE.out.merged_vcf, by: 0)
                .map { meta, annotated, sn_vcf, cu_vcf, sv_vcf, sa_vcf, nano, merged, _tbi ->
                    tuple(meta, annotated, sn_vcf, cu_vcf, sv_vcf, sa_vcf, nano, merged,
                          params.panels[meta.panel]?.junctions_by_orientation ? true : false,
                          params.panels[meta.panel]?.support_from_merged_records ? true : false,
                          file(params.panels[meta.panel]?.caller_orientation_columns
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
                }

            AUGMENT_SV_SUPPORT(ch_augment_in)

            // Count the molecules behind each reportable junction from the
            // alignments and describe the support. Nothing is gated: the
            // reader filters in the dashboard. A panel without
            // evidence_rules is passed through unchanged.
            JUNCTION_EVIDENCE(
                AUGMENT_SV_SUPPORT.out.annotated
                    .join(t2t_bam_bai, by: 0)
                    .join(sequencer_files, by: 0)
                    .map { meta, table, bam, bai, reads ->
                        tuple(meta, table, bam, bai, reads,
                              file(params.panels[meta.panel].evidence_rules
                                       ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                              params.panels[meta.panel]?.junctions_by_orientation ? true : false,
                              // the anchor table, for the exchange ids, as the merge reads it
                              file(panelTable(meta.panel, 'fusion_anchors', params.al_fusion_anchors), checkIfExists: true),
                              // the known places, for the mobile elements among them, and the receptor
                              // loci, where no such reading is made
                              file(params.panels[meta.panel].known_places ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                              file(params.panels[meta.panel].receptor_loci ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                              file(panelPath(meta, 'gene_model_t2t'), checkIfExists: true))
                    }
            )
            MERGE_TRANSLOCATIONS(
                JUNCTION_EVIDENCE.out.annotated.map { meta, annotated ->
                    tuple(meta, annotated,
                          (params.panels[meta.panel]?.event_merge_complete_rows ?: false) as boolean,
                          file(params.panels[meta.panel]?.caller_orientation_columns
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          file(params.panels[meta.panel]?.evidence_rules
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          file(panelTable(meta.panel, 'fusion_anchors', params.al_fusion_anchors), checkIfExists: true))
                })

            // Run-mates and the stored set (junction_carriers_v1). For a
            // panel with evidence rules the table of each sample gains how
            // many other samples of the run on the same panel, and how
            // many patients of the stored set, carry each junction. Facts
            // only: every step below reads the table of JUNCTION_EVIDENCE,
            // and this step publishes the table (conf/modules.config).
            // The run-mates are handed in sorted by sample, so that the
            // same run gives the same input whatever order the tables
            // arrived in.
            ch_ruled_junctions = JUNCTION_EVIDENCE.out.annotated
                .filter { meta, _table -> params.panels[meta.panel]?.evidence_rules }
            ch_panel_junctions = ch_ruled_junctions
                .map { meta, table -> tuple(meta.panel, meta.id, table) }
                .groupTuple(by: 0)
            JUNCTION_CARRIERS(
                ch_ruled_junctions
                    .map { meta, table -> tuple(meta.panel, meta, table) }
                    .combine(ch_panel_junctions, by: 0)
                    .map { _panel, meta, table, ids, tables ->
                        def mates = [ids, tables].transpose()
                            .findAll { pair -> pair[0] != meta.id }
                            .sort    { pair -> pair[0] }
                            .collect { pair -> pair[1] }
                        tuple(meta, table,
                              mates ?: [file("${projectDir}/assets/NO_FILE", checkIfExists: true)],
                              file(params.panels[meta.panel].evidence_rules, checkIfExists: true))
                    },
                file(params.stored_junctions ?: "${projectDir}/assets/NO_FILE", checkIfExists: true)
            )
            ch_published_junctions = JUNCTION_EVIDENCE.out.annotated
                .filter { meta, _table -> !params.panels[meta.panel]?.evidence_rules }
                .mix(JUNCTION_CARRIERS.out.annotated)

            // Junction beside depth, for a panel whose block names a rules
            // table for the gene-level step: every segment gains the
            // junctions near its edges, and every deletion-like or
            // duplication-like junction inside one panel region gains the
            // depth between its ends. The completed table of segments is
            // published by this step (conf/modules.config). Nothing is
            // gated.
            if (!params.skip_gene_cnv) {
                GENE_CNV_JUNCTIONS(
                    GENE_CNV.out.segments
                        .filter { meta, _segments -> params.panels[meta.panel]?.gene_cnv_rules }
                        .join(GENE_CNV.out.bins, by: 0)
                        .join(JUNCTION_EVIDENCE.out.annotated, by: 0)
                        .map { meta, segments, bins, junctions ->
                            tuple(meta, segments, bins, junctions,
                                  file(params.panels[meta.panel].gene_cnv_rules, checkIfExists: true))
                        }
                )
                ch_gene_cnv_segments = GENE_CNV.out.segments
                    .filter { meta, _segments -> !params.panels[meta.panel]?.gene_cnv_rules }
                    .mix(GENE_CNV_JUNCTIONS.out.segments)
                ch_sv_depth_support  = GENE_CNV_JUNCTIONS.out.sv_depth
            }

            // Structural variants that touch a gene with the germline role
            // of the panel design, for a panel whose block names
            // germline_genes and while params.germline_disclosure is true.
            // Rows of the annotated table, none dropped for its support.
            if (params.germline_disclosure) {
                GERMLINE_GENE_SV(
                    JUNCTION_EVIDENCE.out.annotated
                        .filter { meta, table -> params.panels[meta.panel]?.germline_genes }
                        .map    { meta, table ->
                            tuple(meta, table,
                                  file(params.panels[meta.panel].germline_genes, checkIfExists: true)) },
                    file(params.germline_candidate_rules, checkIfExists: true)
                )
                ch_germline_gene_sv = GERMLINE_GENE_SV.out.table
            }
        }
    }

    // The readings of a run, side by side. For a panel with a rules table
    // every row of a sample's table of regions gains what each run-mate's
    // own table reads there, and the number of segments of its region that
    // are in the default view of the sample's table of segments
    // (GENE_CNV_RUN). The step is handed the tables of every sample of the
    // pool the reference is drawn from, the sample's own among them, and
    // the sample's table of segments as it stands after the structural
    // calling above; it reads no alignment. The lists are put in the order
    // of their file names, so that a resumed run finds the same task.
    if (!params.skip_gene_cnv) {
        ch_run_tables = GENE_CNV.out.genes
            .filter { meta, _regions -> params.panels[meta.panel]?.gene_cnv_rules }
            .join(GENE_CNV.out.uninformative, by: 0, remainder: true)
            .filter { row -> row[1] != null }
            .map { row -> tuple("${row[0].panel}|${row[0].enrichment.targets}".toString(),
                                row[0], row[1], row[2] ?: 'none') }
        ch_run_pool = ch_run_tables
            .map { pool, _meta, regions, not_read -> tuple(pool, regions, not_read) }
            .groupTuple(by: 0)
            .map { pool, regions, not_read ->
                tuple(pool,
                      regions.toSorted { a, b -> a.name <=> b.name },
                      not_read.findAll { f -> f != 'none' }.toSorted { a, b -> a.name <=> b.name })
            }
        GENE_CNV_RUN(
            ch_run_tables
                .map { pool, meta, _regions, _not_read -> tuple(pool, meta) }
                .combine(ch_run_pool, by: 0)
                .map { _pool, meta, regions, not_read ->
                    tuple(meta, regions, not_read,
                          file(params.panels[meta.panel].gene_cnv_rules, checkIfExists: true))
                }
                .join(ch_gene_cnv_segments, by: 0)
        )
        // The table of regions of each sample: the completed one for a
        // panel with a rules table, GENE_CNV's own for every other panel.
        ch_gene_cnv_regions = GENE_CNV.out.genes
            .filter { meta, _regions -> !params.panels[meta.panel]?.gene_cnv_rules }
            .mix(GENE_CNV_RUN.out.genes)
    }

    emit:
    t2t_bam_bai   = t2t_bam_bai
    sample_sex    = SAMPLE_SEX.out.sex               // meta, the one-line table of the sample's sex
    qc_coverage   = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.coverage
    qc_summary    = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.summary
    qc_counts     = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.counts      // meta, region table, bases at every depth, reads on the panel; where the panel has qc_figures_rules
    qc_xy_window  = params.skip_qc         ? Channel.empty() : QC_XY_WINDOW.out.table   // meta, the table; the gene-level step reads it
    focal_dup     = ch_intragenic_dup
    gene_cnv      = ch_gene_cnv_regions                                            // meta, the table of regions
    gene_cnv_bins = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.bins   // written with a rules table only
    gene_cnv_segments = ch_gene_cnv_segments                                       // meta, the table of segments
    chrom_cnv      = params.skip_gene_cnv   ? Channel.empty() : GENE_CNV.out.chrom  // meta, the depth of each chromosome
    gene_cnv_plots = params.skip_gene_cnv   ? Channel.empty() : GENE_CNV.out.plots  // meta, the folder of the pictures, where drawn
    sv_depth_support  = ch_sv_depth_support                                        // meta, depth beside junctions, where written
    sniffles_vcf  = params.skip_sv_calling ? Channel.empty() : SNIFFLES.out.vcf
    cutesv_vcf    = params.skip_sv_calling ? Channel.empty() : CUTESV.out.vcf
    severus_outdir= params.skip_sv_calling ? Channel.empty() : SEVERUS.out.outdir
    merged_vcf    = params.skip_sv_calling ? Channel.empty() : SURVIVOR_MERGE.out.merged_vcf
    fusions       = (params.skip_sv_calling || params.skip_fusion_annotation) ? Channel.empty() : JUNCTION_EVIDENCE.out.annotated
    translocations= (params.skip_sv_calling || params.skip_fusion_annotation) ? Channel.empty() : MERGE_TRANSLOCATIONS.out.translocations
    published_junctions = ch_published_junctions                                   // meta, the junction table as published
    excluded_junctions  = ch_excluded_junctions                                    // meta, the junctions the exclusion list took out
    germline_gene_sv    = ch_germline_gene_sv                                      // meta, the junction records in the germline genes
}
