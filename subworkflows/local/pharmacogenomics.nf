// Pharmacogenomics, for the samples of a panel whose block names
// pgx_entries, while params.pharmacogenomics is true (its own switch, apart
// from germline_disclosure).
//
//   PGX_ENGINE_FACTS        once per panel: the star-allele engine's version,
//                           positions and allele definition dates, and the
//                           regions of the reference-call run
//   CLAIR3_REFERENCE_CALLS  per sample: the germline caller's gVCF over those
//                           regions, so a defining position where the sample
//                           is reference has a genotype with a depth
//   PHARMACOGENOMICS        per sample: the engine and the table
//
// Variants and phase come from the main run of the germline caller, which
// this subworkflow leaves as it is. A sample whose caller wrote no phased
// file is read from the unphased one, and its phase statements say so.
// Depth for run acceptance is measured on the T2T alignment, as the
// sequencing procedure has it; the hg38 alignment carries the calls.
// The sex of the sample sheet goes to the table step as a value of its own
// (it is no part of the sample's meta, so no other step depends on it);
// where the sheet gives none the step reads sex from depth.

include { PGX_ENGINE_FACTS       } from '../../modules/local/pgx_engine_facts.nf'
include { CLAIR3_REFERENCE_CALLS } from '../../modules/local/clair3_reference_calls.nf'
include { PHARMACOGENOMICS       } from '../../modules/local/pharmacogenomics.nf'
include { panelPath              } from './utils.nf'

workflow PGX {

    take:
    hg38_bam_bai    // meta, bam, bai
    t2t_bam_bai     // meta, bam, bai
    calls           // meta, call file, index: the main run of the germline caller
    phased          // meta, phased call file, index: absent for a sample without one
    sheet_sex       // meta, sex as the sample sheet gives it: male, female or ''

    main:
    rules = file(params.pgx_rules, checkIfExists: true)

    // sample id -> sex of the sample sheet, as one value
    sex_of = sheet_sex
        .map { meta, sex -> [meta.id, sex] }
        .toList()
        .map { pairs -> pairs.collectEntries { pair -> [(pair[0]): pair[1]] } }

    samples = hg38_bam_bai
        .filter { meta, _bam, _bai -> params.panels[meta.panel]?.pgx_entries }

    PGX_ENGINE_FACTS(
        samples
            .map { meta, _bam, _bai -> meta.panel }
            .unique()
            .map { panel -> tuple(panel, file(params.panels[panel].pgx_entries, checkIfExists: true)) },
        rules
    )

    CLAIR3_REFERENCE_CALLS(
        samples
            .map { meta, bam, bai -> tuple(meta.panel, meta, bam, bai) }
            .combine(PGX_ENGINE_FACTS.out.regions, by: 0)
            .map { _panel, meta, bam, bai, regions -> tuple(meta, bam, bai, regions) }
    )

    // meta, hg38 bam, bai, T2T bam, bai, gVCF, index, call file, index and,
    // where the sample has one, phased call file, index
    PHARMACOGENOMICS(
        samples
            .join(t2t_bam_bai, by: 0)
            .join(CLAIR3_REFERENCE_CALLS.out.gvcf, by: 0)
            .join(calls, by: 0)
            .join(phased, by: 0, remainder: true)
            .filter { row -> row[1] != null && row.size() > 8 && row[7] != null }
            .map { row ->
                def meta = row[0]
                def call_files = row.size() > 10 && row[9] ? [row[9], row[10]] : [row[7], row[8]]
                tuple(meta.panel, meta, row[1], row[2], row[3], row[4], call_files, [row[5], row[6]])
            }
            .combine(PGX_ENGINE_FACTS.out.facts, by: 0)
            .combine(sex_of)
            .map { row ->
                def meta = row[1]
                tuple(meta, row[2], row[3], row[4], row[5], row[6], row[7],
                      file(params.panels[meta.panel].pgx_entries, checkIfExists: true),
                      file(panelPath(meta, 'pgx_genes_t2t'),  checkIfExists: true),
                      file(panelPath(meta, 'pgx_t2t'),        checkIfExists: true),
                      file(panelPath(meta, 'pgx_genes_hg38'), checkIfExists: true),
                      row[8], row[9], row[10], row[11][meta.id] ?: '')
            },
        rules,
        file(params.pgx_reporting_overrides,  checkIfExists: true),
        file(params.pgx_phase_pairs,          checkIfExists: true),
        file(params.pgx_pending_alleles,      checkIfExists: true),
        file(params.pgx_retired_nomenclature, checkIfExists: true),
        file(params.sample_sex_rules,         checkIfExists: true)
    )

    emit:
    table     = PHARMACOGENOMICS.out.table
    sex       = PHARMACOGENOMICS.out.sex
    positions = PHARMACOGENOMICS.out.positions
    gvcf      = CLAIR3_REFERENCE_CALLS.out.gvcf
}
