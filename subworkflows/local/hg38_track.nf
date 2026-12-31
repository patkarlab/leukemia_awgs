/*
 * HG38_TRACK
 *
 * Realign to hg38, then in parallel:
 *   ClairS-TO   somatic SNV/indel, restricted to the panel BED
 *   ichorCNA    large CNV from off-target reads
 *   Clair3      phased germline, feeding VEP and the panel filter
 *   FLT3-ITD    dedicated caller; general-purpose callers under-call these
 *   DeepSomatic and the small-variant union, on panels that ask for them,
 *   and on the union the small-variant path of the targeted pipeline
 *
 * Input:  [meta, minknow_bam, the count of its primary records]
 */

include { REALIGN_HG38        } from '../../modules/local/realign_hg38.nf'
include { CLAIRS_TO           } from '../../modules/local/clairs_to.nf'
include { ICHORCNA            } from '../../modules/local/ichorcna.nf'
include { CLAIR3_PHASED       } from '../../modules/local/clair3_phased.nf'
include { VEP_ANNOTATE_CLAIR3 } from '../../modules/local/vep_annotate_clair3.nf'
include { FILTER_AL_REPORT    } from '../../modules/local/filter_al_report.nf'
include { FOCAL_TANDEM_DUP    } from '../../modules/local/focal_tandem_dup.nf'
include { DUPLICATION_EVIDENCE as TANDEM_DUP_EVIDENCE } from '../../modules/local/duplication_evidence.nf'
include { DEEPSOMATIC         } from '../../modules/local/deepsomatic.nf'
include { UNION_SMALL_VARIANTS } from '../../modules/local/union_small_variants.nf'
include { JOIN_ADJACENT_VARIANTS } from '../../modules/local/join_adjacent_variants.nf'
include { VEP_SMALL_VARIANTS   } from '../../modules/local/vep_small_variants.nf'
include { CHECK_ANNOVAR_FILES  } from '../../modules/local/check_annovar_files.nf'
include { ANNOVAR_SMALL_VARIANTS } from '../../modules/local/annovar_small_variants.nf'
include { CAVA_SMALL_VARIANTS  } from '../../modules/local/cava_small_variants.nf'
include { MERGE_VARIANT_ANNOTATIONS } from '../../modules/local/merge_variant_annotations.nf'
include { FILTER_SMALL_VARIANTS } from '../../modules/local/filter_small_variants.nf'
include { RESCUE_SMALL_VARIANTS } from '../../modules/local/rescue_small_variants.nf'
include { VARIANTVALIDATOR_SMALL_VARIANTS } from '../../modules/local/variantvalidator_small_variants.nf'
include { ONCOVI_SMALL_VARIANTS } from '../../modules/local/oncovi_small_variants.nf'
include { DUPLICATION_ROWS_SMALL_VARIANTS } from '../../modules/local/duplication_rows_small_variants.nf'
include { FACTS_SMALL_VARIANTS } from '../../modules/local/facts_small_variants.nf'
include { EXONS_SMALL_VARIANTS } from '../../modules/local/exons_small_variants.nf'
include { CHECK_EXPECTED_VARIANTS } from '../../modules/local/check_expected_variants.nf'
include { GERMLINE_CANDIDATES } from '../../modules/local/germline_candidates.nf'
include { panelPath; panelTable } from './utils.nf'
include { focalTargets        } from './utils.nf'
include { annovarFiles        } from './utils.nf'

// The hotspot residues for a sample: those of its panel, or the shared ones.
def hotspotsOf(meta) {
    return file(panelTable(meta.panel, 'small_variant_hotspots', params.small_variant_hotspots), checkIfExists: true)
}

workflow HG38_TRACK {

    take:
    minknow_bams

    main:
    REALIGN_HG38(minknow_bams)
    hg38_bam_bai = REALIGN_HG38.out.bam_bai
    with_bed = hg38_bam_bai.map { meta, bam, bai ->
        tuple(meta, bam, bai, file(panelPath(meta, 'hg38'), checkIfExists: true))
    }

    if (!params.skip_clairs_to) { CLAIRS_TO(with_bed) }
    if (!params.skip_ichorcna)  { ICHORCNA(with_bed)  }

    // Short internal tandem duplications. Targets come from the table; the
    // gene interval comes from each sample's own panel BED.
    ch_tandem_dup = Channel.empty()
    if (!params.skip_focal_dup) {
        tandem_in = with_bed
            .combine(focalTargets('hg38', 'insertion'))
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
                               ? panelPath(meta, 'hg38_genes')
                               : "${projectDir}/assets/NO_FILE", checkIfExists: true),
                      file(block?.duplication_facts && block?.coding_exons_hg38
                               ? panelPath(meta, 'coding_exons_hg38')
                               : "${projectDir}/assets/NO_FILE", checkIfExists: true))
            }
        FOCAL_TANDEM_DUP(
            tandem_in,
            file(params.hg38_fasta, checkIfExists: true),
            file(params.hg38_fai,   checkIfExists: true),
            file(params.focal_dup_hotspot_bed_hg38 ?: "${projectDir}/assets/NO_FILE"),
            file(params.focal_dup_simple_repeat_bed_hg38 ?: "${projectDir}/assets/NO_FILE", checkIfExists: true)
        )

        // The tables as they are published and as the steps after this one
        // read them. A panel whose block names evidence rules and asks for
        // the facts of the duplications has each table completed by
        // TANDEM_DUP_EVIDENCE (the default view, the run-mates, the stored
        // set), which publishes it under the caller's name; any other
        // panel keeps the caller's table. The run-mates of a table are the
        // tables of the same caller for the same gene (the name of the
        // table without the sample) of the other samples of the run on
        // the same panel.
        ch_ruled_tandem = FOCAL_TANDEM_DUP.out.tsv
            .filter { meta, _table -> params.panels[meta.panel]?.evidence_rules &&
                                      params.panels[meta.panel]?.duplication_facts }
        ch_tandem_by_gene = ch_ruled_tandem
            .map { meta, table -> tuple("${meta.panel} ${table.name - (meta.id + '.')}", meta.id, table) }
            .groupTuple(by: 0)
        TANDEM_DUP_EVIDENCE(
            ch_ruled_tandem
                .map { meta, table -> tuple("${meta.panel} ${table.name - (meta.id + '.')}", meta, table) }
                .combine(ch_tandem_by_gene, by: 0)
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
        ch_tandem_dup = FOCAL_TANDEM_DUP.out.tsv
            .filter { meta, _table -> !(params.panels[meta.panel]?.evidence_rules &&
                                        params.panels[meta.panel]?.duplication_facts) }
            .mix(TANDEM_DUP_EVIDENCE.out.tsv)
    }

    if (!params.skip_clair3_phased) {
        CLAIR3_PHASED(with_bed)
        // The Clair3-only path: the calls of one caller, annotated and
        // filtered. It serves the dashboard of the panels without a report
        // of the case. A panel whose block says case_report has the table of
        // all callers in its place, and these two steps do not run for it.
        if (!params.skip_vep_annotate) {
            VEP_ANNOTATE_CLAIR3(
                CLAIR3_PHASED.out.merge_output
                    .filter { meta, _vcf, _tbi -> !params.panels[meta.panel]?.case_report }
            )
            if (!params.skip_al_filter) {
                FILTER_AL_REPORT(
                    VEP_ANNOTATE_CLAIR3.out.candidates_tsv.map { meta, tsv ->
                        tuple(meta, tsv, file(panelPath(meta, 'hg38'), checkIfExists: true))
                    }
                )
            }
        }
    }

    // Small-variant union, for panels whose block sets
    // small_variant_union = true: every record of every caller, one row per
    // variant, each caller's verdict and figures beside it. Nothing is
    // filtered. A block without the key runs neither DeepSomatic nor the
    // union. The caller names are rows of params.small_variant_callers.
    ch_union = Channel.empty()
    ch_small_variants = Channel.empty()
    ch_small_variants_exons = Channel.empty()
    ch_small_variant_exon_counts = Channel.empty()
    ch_small_variants_pass = Channel.empty()
    // How many rows of the table of every variant carry each Filter value.
    ch_small_variant_counts = Channel.empty()
    // The table of germline candidates, where it is written, and the count
    // the same step writes beside it.
    ch_germline_candidates = Channel.empty()
    ch_germline_candidate_counts = Channel.empty()
    if (!params.skip_small_variant_union && !params.skip_clair3_phased) {
        ch_calls = CLAIR3_PHASED.out.merge_output
            .filter { meta, vcf, tbi -> params.panels[meta.panel]?.small_variant_union }
            .map    { meta, vcf, tbi -> tuple(meta, [["Clair3=${vcf.name}"], [vcf, tbi]]) }
        if (!params.skip_clairs_to) {
            ch_calls = ch_calls.mix(
                CLAIRS_TO.out.snv_vcf.join(CLAIRS_TO.out.indel_vcf, by: 0)
                    .filter { meta, snv, snv_tbi, indel, indel_tbi -> params.panels[meta.panel]?.small_variant_union }
                    .map    { meta, snv, snv_tbi, indel, indel_tbi ->
                        tuple(meta, [["ClairS-TO=${snv.name}", "ClairS-TO=${indel.name}"],
                                     [snv, snv_tbi, indel, indel_tbi]]) })
        }
        if (!params.skip_deepsomatic) {
            DEEPSOMATIC(with_bed.filter { meta, bam, bai, bed -> params.panels[meta.panel]?.small_variant_union })
            ch_calls = ch_calls.mix(
                DEEPSOMATIC.out.vcf.map { meta, vcf, tbi ->
                    tuple(meta, [["DeepSomatic=${vcf.name}"], [vcf, tbi]]) })
        }
        UNION_SMALL_VARIANTS(
            ch_calls.groupTuple(by: 0, size: [true, !params.skip_clairs_to, !params.skip_deepsomatic].count { it })
                .map { meta, sets ->
                    def ordered = sets.sort { a, b -> a[0][0] <=> b[0][0] }
                    tuple(meta, ordered.collectMany { it[0] }, ordered.collectMany { it[1] })
                },
            file(params.small_variant_callers, checkIfExists: true),
            file(params.hg38_fasta, checkIfExists: true),
            file(params.hg38_fai,   checkIfExists: true)
        )
        ch_union = UNION_SMALL_VARIANTS.out.vcf

        // The path of the targeted pipeline on the records of the union,
        // step after step as there: single-base neighbours on the same
        // molecules joined; VEP, ANNOVAR and CAVA on the joined records,
        // and their answers in one table; the filter with its labels;
        // rows for listed alleles at a locus that has a copy in the
        // reference; VariantValidator's names and OncoVI's points on the
        // clinical table; rows for the calls of the tandem-duplication
        // caller; and the facts of place on both tables as they are
        // published. Every threshold and word is a row of
        // params.small_variant_rules, and the columns with their order
        // are params.small_variant_columns. No step removes a row of the
        // table of every row.
        if (!params.skip_small_variant_annotation) {
            def no_file = file("${projectDir}/assets/NO_FILE", checkIfExists: true)
            def rules   = file(params.small_variant_rules,   checkIfExists: true)
            def columns = file(params.small_variant_columns, checkIfExists: true)
            def callers = file(params.small_variant_callers, checkIfExists: true)
            def sources = file(params.variant_sources,       checkIfExists: true)
            def fasta   = file(params.hg38_fasta, checkIfExists: true)
            def fai     = file(params.hg38_fai,   checkIfExists: true)
            ch_reads = with_bed.map { meta, bam, bai, _bed -> tuple(meta, bam, bai) }

            // Neighbours joined on the evidence of the reads. The phased
            // calls of the sample add evidence where it has them.
            JOIN_ADJACENT_VARIANTS(
                ch_union.join(ch_reads, by: 0)
                    .join(CLAIR3_PHASED.out.phased, by: 0, remainder: true)
                    .filter { row -> row[1] != null }
                    .map { row ->
                        def phased = row.size() > 6 && row[5] ? [row[5], row[6]] : [no_file, []]
                        tuple(row[0], row[1], row[2], row[3], row[4], phased[0], phased[1])
                    },
                rules, callers, fasta, fai
            )
            ch_joined = JOIN_ADJACENT_VARIANTS.out.vcf

            // The three annotation tools on the joined records. The files
            // of ANNOVAR are those its pin lists; they are looked up, and
            // compared with the pin once, only in a run that has a sample
            // on such a panel.
            VEP_SMALL_VARIANTS(
                ch_joined.map { meta, vcf, tbi ->
                    tuple(meta, vcf, tbi, file(panelPath(meta, 'hg38'), checkIfExists: true)) },
                sources
            )
            ch_annovar_scripts = ch_joined.first().map { _row -> annovarFiles('scripts') }
            ch_annovar_tables  = ch_joined.first().map { _row -> annovarFiles('tables') }
            CHECK_ANNOVAR_FILES(ch_annovar_scripts, ch_annovar_tables,
                                file(params.annovar_files_table, checkIfExists: true))
            ANNOVAR_SMALL_VARIANTS(ch_joined, ch_annovar_scripts, ch_annovar_tables,
                                   CHECK_ANNOVAR_FILES.out.checked)
            CAVA_SMALL_VARIANTS(ch_joined, file(params.cava_dir, checkIfExists: true), fasta, fai)
            MERGE_VARIANT_ANNOTATIONS(
                VEP_SMALL_VARIANTS.out.vcf
                    .join(ANNOVAR_SMALL_VARIANTS.out.table,  by: 0)
                    .join(ANNOVAR_SMALL_VARIANTS.out.tables, by: 0)
                    .join(CAVA_SMALL_VARIANTS.out.vcf,       by: 0),
                callers, sources, rules,
                file(params.small_variant_consequence_severity, checkIfExists: true),
                columns
            )

            // The filter: duplicates, blacklist, overlap note, variant
            // class, and the Filter label of every row. The clinical table
            // is the rows whose label begins with PASS.
            FILTER_SMALL_VARIANTS(
                MERGE_VARIANT_ANNOTATIONS.out.table.map { meta, table -> tuple(meta, table, rules, hotspotsOf(meta)) },
                file(params.small_variant_blacklist, checkIfExists: true),
                columns
            )

            // Rows added to the clinical table, and the names and points
            // on it. A step that is switched off is left out; the facts
            // step then writes its columns as "not assessed".
            RESCUE_SMALL_VARIANTS(
                FILTER_SMALL_VARIANTS.out.clinical.join(ch_reads, by: 0),
                fasta, fai,
                file(params.small_variant_paralogue_positions, checkIfExists: true),
                rules, columns
            )
            ch_clinical = RESCUE_SMALL_VARIANTS.out.table
            if (!params.skip_variantvalidator) {
                VARIANTVALIDATOR_SMALL_VARIANTS(ch_clinical, rules, columns)
                ch_clinical = VARIANTVALIDATOR_SMALL_VARIANTS.out.table
            }
            if (!params.skip_oncovi) {
                ONCOVI_SMALL_VARIANTS(ch_clinical, rules, columns,
                                      file(params.small_variant_oncovi_input, checkIfExists: true),
                                      file(params.oncovi_pin, checkIfExists: true))
                ch_clinical = ONCOVI_SMALL_VARIANTS.out.table
            }

            // Rows for the calls of the tandem-duplication caller: the
            // tables of the sample, however many; a sample without one
            // keeps its table as it is.
            DUPLICATION_ROWS_SMALL_VARIANTS(
                ch_clinical.join(ch_reads, by: 0)
                    .join(ch_tandem_dup.groupTuple(by: 0), by: 0, remainder: true)
                    .filter { row -> row[1] != null }
                    .map { row ->
                        tuple(row[0], row[1], row[2], row[3], row.size() > 4 && row[4] ? row[4] : [no_file])
                    },
                fasta, fai,
                file(params.focal_dup_targets, checkIfExists: true),
                'hg38', rules, columns
            )

            // The two tables as they are published: completed to the
            // columns of the column table, with the facts of place on
            // every row. The table of duplicated regions of the reference
            // is a run parameter; without it its two columns say so.
            FACTS_SMALL_VARIANTS(
                FILTER_SMALL_VARIANTS.out.all
                    .join(DUPLICATION_ROWS_SMALL_VARIANTS.out.table, by: 0)
                    .map { meta, all_rows, clinical ->
                        tuple(meta, all_rows, clinical,
                              file(panelPath(meta, 'hg38'), checkIfExists: true),
                              file(params.panels[meta.panel]?.germline_genes ?: "${projectDir}/assets/NO_FILE",
                                   checkIfExists: true),
                              file(panelTable(meta.panel, 'gene_aliases', params.gene_aliases), checkIfExists: true)) },
                file(params.excluded_loci, checkIfExists: true),
                file(params.small_variant_duplicated_regions         ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                file(params.small_variant_duplicated_regions_schema  ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                file(params.small_variant_duplicated_regions_version ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                rules, columns
            )
            ch_small_variants = FACTS_SMALL_VARIANTS.out.all
            ch_small_variants_pass = FACTS_SMALL_VARIANTS.out.pass
            ch_small_variant_counts = FACTS_SMALL_VARIANTS.out.counts

            // The rows of the table of every row that the report carries:
            // in an exon, close to one, or kept by another rule. The table
            // of every row is published whole by the step before.
            EXONS_SMALL_VARIANTS(
                FACTS_SMALL_VARIANTS.out.all.map { meta, table ->
                    tuple(meta, table,
                          file(params.small_variant_exons,               checkIfExists: true),
                          file(params.small_variant_consequence_impacts, checkIfExists: true),
                          hotspotsOf(meta)) },
                rules
            )
            ch_small_variants_exons = EXONS_SMALL_VARIANTS.out.exons
            ch_small_variant_exon_counts = EXONS_SMALL_VARIANTS.out.counts

            // Optional, for any sample: variants the laboratory expects must
            // each be a row of the all-rows table; their labels are reported.
            if (params.expected_variants) {
                CHECK_EXPECTED_VARIANTS(ch_small_variants,
                                        file(params.expected_variants, checkIfExists: true))
            }

            // Germline candidates, for a panel whose block names
            // germline_genes: the rows of the clinical table whose Filter
            // reads PASS, in those genes, that the germline caller calls,
            // with zygosity and phase. A
            // tumour sample with no matched normal: the table proves no
            // origin and says so on every row. Written only while
            // params.germline_disclosure is true. A sample without a phased
            // call file keeps its table; the phase cells say why.
            if (params.germline_disclosure) {
                GERMLINE_CANDIDATES(
                    ch_small_variants_pass
                        .join(CLAIR3_PHASED.out.phased, by: 0, remainder: true)
                        .filter { row -> row[1] != null && params.panels[row[0].panel]?.germline_genes }
                        .map { row ->
                            def phased = row.size() > 3 && row[2]
                                ? [row[2], row[3]]
                                : [file("${projectDir}/assets/NO_FILE", checkIfExists: true)]
                            tuple(row[0], row[1], phased,
                                  file(params.panels[row[0].panel].germline_genes, checkIfExists: true))
                        },
                    file(params.germline_candidate_rules, checkIfExists: true),
                    file(params.small_variant_callers,    checkIfExists: true),
                    file(params.hg38_fasta, checkIfExists: true),
                    file(params.hg38_fai,   checkIfExists: true)
                )
                ch_germline_candidates = GERMLINE_CANDIDATES.out.table
                ch_germline_candidate_counts = GERMLINE_CANDIDATES.out.counts
            }
        }
    }

    emit:
    hg38_bam_bai         = hg38_bam_bai
    small_variant_union  = ch_union
    small_variants       = ch_small_variants
    small_variants_pass  = ch_small_variants_pass
    small_variant_counts = ch_small_variant_counts
    small_variants_exons = ch_small_variants_exons
    small_variant_exon_counts = ch_small_variant_exon_counts
    germline_candidates  = ch_germline_candidates
    germline_candidate_counts = ch_germline_candidate_counts
    ichorcna_outdir      = params.skip_ichorcna      ? Channel.empty() : ICHORCNA.out.outdir
    ichorcna_seg         = params.skip_ichorcna      ? Channel.empty() : ICHORCNA.out.seg
    focal_dup            = ch_tandem_dup
    clair3_phased_outdir = params.skip_clair3_phased ? Channel.empty() : CLAIR3_PHASED.out.outdir
    clair3_calls         = params.skip_clair3_phased ? Channel.empty() : CLAIR3_PHASED.out.merge_output
    clair3_phased        = params.skip_clair3_phased ? Channel.empty() : CLAIR3_PHASED.out.phased
    al_report            = (params.skip_clair3_phased || params.skip_vep_annotate || params.skip_al_filter) ? Channel.empty() : FILTER_AL_REPORT.out.clinical
}
