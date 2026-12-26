/*
 * HG38_TRACK
 *
 * Realign to hg38, then in parallel:
 *   ClairS-TO   somatic SNV/indel, restricted to the panel BED
 *   ichorCNA    large CNV from off-target reads
 *   Clair3      phased germline, feeding VEP and the panel filter
 *   FLT3-ITD    dedicated caller; general-purpose callers under-call these
 *   DeepSomatic and the small-variant union, on panels that ask for them
 *
 * Input:  [meta, minknow_bam]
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
include { ANNOTATE_SMALL_VARIANTS } from '../../modules/local/annotate_small_variants.nf'
include { SCORE_ONCOVI        } from '../../modules/local/score_oncovi.nf'
include { QUERY_VARIANT_SERVICES } from '../../modules/local/query_variant_services.nf'
include { LABEL_SMALL_VARIANTS } from '../../modules/local/label_small_variants.nf'
include { CHECK_EXPECTED_VARIANTS } from '../../modules/local/check_expected_variants.nf'
include { GERMLINE_CANDIDATES } from '../../modules/local/germline_candidates.nf'
include { panelPath           } from './utils.nf'
include { focalTargets        } from './utils.nf'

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
        if (!params.skip_vep_annotate) {
            VEP_ANNOTATE_CLAIR3(CLAIR3_PHASED.out.merge_output)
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

        // Every row annotated; none removed. Frequencies and ClinVar are
        // joined by exact allele and self-tested inside the step.
        if (!params.skip_small_variant_annotation) {
            ANNOTATE_SMALL_VARIANTS(
                ch_union.map { meta, vcf, tbi ->
                    tuple(meta, vcf, tbi, file(panelPath(meta, 'hg38'), checkIfExists: true)) },
                file(params.variant_sources,         checkIfExists: true),
                file(params.small_variant_filters,   checkIfExists: true)
            )
            ch_small_variants = ANNOTATE_SMALL_VARIANTS.out.table

            // Oncogenicity scoring of the selected rows; the others read
            // "not scored" with the reason.
            if (!params.skip_oncovi) {
                SCORE_ONCOVI(ch_small_variants,
                             file(params.oncovi_input_columns, checkIfExists: true),
                             file(params.oncovi_pin, checkIfExists: true))
                ch_small_variants = SCORE_ONCOVI.out.table
            }

            // Outside services for the selected rows: position and alleles
            // only, through the shared cache.
            if (!params.skip_variant_services) {
                QUERY_VARIANT_SERVICES(ch_small_variants,
                                       file(params.variant_services, checkIfExists: true))
                ch_small_variants = QUERY_VARIANT_SERVICES.out.table
            }

            // Filter label on every row; all-rows table and PASS table.
            LABEL_SMALL_VARIANTS(
                ch_small_variants.map { meta, tsv ->
                    tuple(meta, tsv, file(panelPath(meta, 'hg38'), checkIfExists: true),
                          file(params.panels[meta.panel]?.germline_genes ?: "${projectDir}/assets/NO_FILE",
                               checkIfExists: true)) },
                file(params.small_variant_callers,   checkIfExists: true),
                file(params.gene_aliases,            checkIfExists: true),
                file(params.excluded_loci,           checkIfExists: true)
            )
            ch_small_variants = LABEL_SMALL_VARIANTS.out.all
            ch_small_variants_pass = LABEL_SMALL_VARIANTS.out.pass
            ch_small_variant_counts = LABEL_SMALL_VARIANTS.out.counts

            // Optional, for any sample: variants the laboratory expects must
            // each be a row of the all-rows table; their labels are reported.
            if (params.expected_variants) {
                CHECK_EXPECTED_VARIANTS(ch_small_variants,
                                        file(params.expected_variants, checkIfExists: true))
            }

            // Germline candidates, for a panel whose block names
            // germline_genes: the rows of the all-rows table in those genes
            // that the germline caller calls, with zygosity and phase. A
            // tumour sample with no matched normal: the table proves no
            // origin and says so on every row. Written only while
            // params.germline_disclosure is true. A sample without a phased
            // call file keeps its table; the phase cells say why.
            if (params.germline_disclosure) {
                GERMLINE_CANDIDATES(
                    ch_small_variants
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
