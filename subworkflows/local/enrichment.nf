/*
 * Enrichment BED: gate and record.
 *
 * Adaptive sampling fixes at sequencing time which intervals a sample has
 * reads for. The sample sheet declares the checksum of the target BED that
 * was loaded in MinKNOW (enrichment_bed_md5), PREPARE_INPUT resolves it
 * against the panel block's enrichment_beds, and the two workflows here
 * check that declaration and write down what follows from it.
 *
 * ENRICHMENT_GATE runs first, on MinKNOW's own alignments. They are indexed
 * and aligned to the NC-named reference, so the check needs neither the
 * merge nor a realignment and a wrong BED stops the run within minutes. A
 * sample is released to the rest of the pipeline only when its check has
 * finished without contradiction. Samples on a panel that declares no
 * enrichment BEDs (the legacy panels) pass straight through.
 *
 * ENRICHMENT_RECORD runs after the T2T track. Where MinKNOW's alignments
 * could not be measured (an unaligned or unindexed input) it repeats the
 * check on the pipeline's own T2T BAM; a contradiction still stops the run,
 * only later. It then writes each sample's enrichment_status.tsv and
 * not_assessed.tsv, for every sample.
 */

include { ENRICHMENT_CHECK                       } from '../../modules/local/enrichment_check.nf'
include { ENRICHMENT_CHECK as ENRICHMENT_RECHECK } from '../../modules/local/enrichment_check.nf'
include { ENRICHMENT_STATUS                      } from '../../modules/local/enrichment_status.nf'
include { panelPath                              } from './utils.nf'

// The intervals that tell two releases of a target BED apart, or the
// placeholder for a panel that has one release only: the check then compares
// the panel with the genome outside it.
def probeIntervals(meta) {
    return file(meta.enrichment.probe ? panelPath(meta, meta.enrichment.probe) : "${projectDir}/assets/NO_FILE", checkIfExists: true)
}

workflow ENRICHMENT_GATE {

    take:
    minknow_inputs     // [meta, minknow_input]
    minknow_reports    // [meta, report_json or NO_FILE]

    main:
    // branch hands its closure the whole tuple; row[0] is meta.
    branched = minknow_inputs.branch { row ->
        check: row[0].enrichment.declared && !params.skip_enrichment_check
        pass:  true
    }

    ENRICHMENT_CHECK(
        branched.check.join(minknow_reports, by: 0).map { meta, inp, rep ->
            tuple(meta, inp, rep,
                  file(panelPath(meta, 't2t_chr'), checkIfExists: true),
                  probeIntervals(meta))
        },
        file(params.t2t_censat_bed, checkIfExists: true),
        file(params.t2t_contig_map, checkIfExists: true)
    )

    // The join is the gate: a sample whose check failed never arrives here.
    released = branched.check
        .join(ENRICHMENT_CHECK.out.depth, by: 0)
        .map { meta, inp, _tsv -> tuple(meta, inp) }

    emit:
    minknow_bams = released.mix(branched.pass)
    depth        = ENRICHMENT_CHECK.out.depth      // [meta, depth table]
    report       = ENRICHMENT_CHECK.out.report     // [meta, run-report table]
    intervals    = ENRICHMENT_CHECK.out.intervals  // [meta, depth of each interval], where written
}

workflow ENRICHMENT_RECORD {

    take:
    samples        // [meta, minknow_input], every sample of the run
    depth          // [meta, depth table] from ENRICHMENT_GATE
    report         // [meta, run-report table] from ENRICHMENT_GATE
    t2t_bam_bai    // [meta, bam, bai], empty when the T2T track is skipped

    main:
    def no_file = file("${projectDir}/assets/NO_FILE")

    measured   = depth.filter { _meta, tsv -> !tsv.text.contains('input_not_usable') }
    unmeasured = depth.filter { _meta, tsv ->  tsv.text.contains('input_not_usable') }

    ENRICHMENT_RECHECK(
        unmeasured.join(t2t_bam_bai, by: 0).map { meta, _tsv, bam, bai ->
            tuple(meta, [bam, bai], no_file,
                  file(panelPath(meta, 't2t_chr'), checkIfExists: true),
                  probeIntervals(meta))
        },
        file(params.t2t_censat_bed, checkIfExists: true),
        file(params.t2t_contig_map, checkIfExists: true)
    )

    // One element per sample for the depth result, so that a sample without
    // one joins as a single null.
    depth_final = measured
        .map { meta, tsv -> tuple(meta, [tsv, 'MinKNOW alignment']) }
        .mix(ENRICHMENT_RECHECK.out.depth
                .map { meta, tsv -> tuple(meta, [tsv, 'pipeline T2T alignment']) })

    status_in = samples
        .map { meta, _inp -> tuple(meta, meta.id) }
        .join(depth_final, by: 0, remainder: true)
        .join(report, by: 0, remainder: true)
        .map { meta, _id, d, rep ->
            tuple(meta,
                  d ? d[0] : no_file,
                  rep ?: no_file,
                  meta.enrichment.added_targets ? file(panelPath(meta, meta.enrichment.added_targets), checkIfExists: true) : no_file,
                  probeIntervals(meta),
                  d ? d[1] : '')
        }

    ENRICHMENT_STATUS(status_in)

    emit:
    status       = ENRICHMENT_STATUS.out.status
    not_assessed = ENRICHMENT_STATUS.out.not_assessed
    realigned_depth = ENRICHMENT_RECHECK.out.depth   // [meta, depth table], where it was read again
}
