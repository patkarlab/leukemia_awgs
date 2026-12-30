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
//   PGX_ENTRIES             per sample: a row for every entry of the panel with
//                           its state and its meaning; the entries whose
//                           variants are single bases are read here
//
// Variants and phase come from the main run of the germline caller, which
// this subworkflow leaves as it is. A sample whose caller wrote no phased
// file is read from the unphased one, and its phase statements say so.
// Depth for run acceptance is measured on the T2T alignment, as the
// sequencing procedure has it; the hg38 alignment carries the calls.
// The sex of a sample comes from the table of SAMPLE_SEX, which the top
// workflow runs once per sample (the sample sheet where it gives a sex,
// otherwise depth on the T2T alignment). The table step takes that table and
// does not read the sex for itself.

include { PGX_ENGINE_FACTS       } from '../../modules/local/pgx_engine_facts.nf'
include { CLAIR3_REFERENCE_CALLS } from '../../modules/local/clair3_reference_calls.nf'
include { PHARMACOGENOMICS       } from '../../modules/local/pharmacogenomics.nf'
include { PGX_ENTRIES            } from '../../modules/local/pgx_entries.nf'
include { panelPath              } from './utils.nf'

workflow PGX {

    take:
    hg38_bam_bai    // meta, bam, bai
    t2t_bam_bai     // meta, bam, bai
    calls           // meta, call file, index: the main run of the germline caller
    phased          // meta, phased call file, index: absent for a sample without one
    sample_sex      // meta, the one-line table of SAMPLE_SEX

    main:
    rules   = file(params.pgx_rules,           checkIfExists: true)
    pending = file(params.pgx_pending_alleles, checkIfExists: true)
    named   = file(params.pgx_named_positions, checkIfExists: true)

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

    // meta, hg38 bam, bai, T2T bam, bai, sex table, gVCF, index, call file,
    // index and, where the sample has one, phased call file, index
    PHARMACOGENOMICS(
        samples
            .join(t2t_bam_bai, by: 0)
            .join(sample_sex, by: 0)
            .join(CLAIR3_REFERENCE_CALLS.out.gvcf, by: 0)
            .join(calls, by: 0)
            .join(phased, by: 0, remainder: true)
            .filter { row -> row[1] != null && row.size() > 9 && row[8] != null }
            .map { row ->
                def meta = row[0]
                def call_files = row.size() > 11 && row[10] ? [row[10], row[11]] : [row[8], row[9]]
                tuple(meta.panel, meta, row[1], row[2], row[3], row[4], call_files, [row[6], row[7]], row[5])
            }
            .combine(PGX_ENGINE_FACTS.out.facts, by: 0)
            .map { row ->
                def meta = row[1]
                tuple(meta, row[2], row[3], row[4], row[5], row[6], row[7],
                      file(params.panels[meta.panel].pgx_entries, checkIfExists: true),
                      file(panelPath(meta, 'pgx_genes_t2t'),  checkIfExists: true),
                      file(panelPath(meta, 'pgx_t2t'),        checkIfExists: true),
                      file(panelPath(meta, 'pgx_genes_hg38'), checkIfExists: true),
                      row[9], row[10], row[11], row[8])
            },
        rules,
        file(params.pgx_reporting_overrides,  checkIfExists: true),
        file(params.pgx_phase_pairs,          checkIfExists: true),
        pending,
        file(params.pgx_retired_nomenclature, checkIfExists: true)
    )

    // meta, table, folder of the engine, sex table, call files with their index, hg38 bam, bai
    PGX_ENTRIES(
        PHARMACOGENOMICS.out.table
            .join(PHARMACOGENOMICS.out.engine, by: 0)
            .join(sample_sex, by: 0)
            .join(samples, by: 0)
            .join(calls, by: 0)
            .join(phased, by: 0, remainder: true)
            .filter { row -> row[1] != null && row.size() > 7 && row[6] != null }
            .map { row ->
                def meta = row[0]
                def call_files = row.size() > 9 && row[8] ? [row[8], row[9]] : [row[6], row[7]]
                tuple(meta, row[1], row[2], row[3], call_files, row[4], row[5],
                      file(params.panels[meta.panel].pgx_entries, checkIfExists: true))
            },
        rules, file(params.pgx_entry_rules, checkIfExists: true), pending,
        file(params.pgx_entry_corrections, checkIfExists: true), named,
        file(params.pgx_drug_groups,  checkIfExists: true),
        file(params.pgx_implications, checkIfExists: true),
        file(params.pgx_entry_words,  checkIfExists: true)
    )

    emit:
    entries   = PGX_ENTRIES.out.entries      // meta, a row for every entry with its state and meaning
    named     = PGX_ENTRIES.out.positions    // meta, what was read at the named positions
    table     = PHARMACOGENOMICS.out.table
    positions = PHARMACOGENOMICS.out.positions
    pairs     = PHARMACOGENOMICS.out.pairs   // meta, the statement on phase of each pair of positions
    depth     = PHARMACOGENOMICS.out.depth   // meta, depth per entry, of the sub-panel, per entry on the alignment of the calls
    gvcf      = CLAIR3_REFERENCE_CALLS.out.gvcf
}
