#!/usr/bin/env python3
"""
apply_enrichment_gate.py

Record, gate and cross-check the MinKNOW target BED each sample was enriched
with.

The fault
---------
Nothing recorded which target BED was loaded in MinKNOW for a sample. The
file has the same name at rev 5.1 and rev 5.2 of aWGS_AL_v2; a run started
with the older file looks normal and silently lacks the targets rev 5.2
added. The pipeline analysed such a sample as if everything had been
enriched, so "no variant found" could mean "not looked at".

Change
------
  Sample sheet (subworkflows/local/prepare_input.nf)
      New columns:
        enrichment_bed_md5  first eight characters of the MD5 of the BED
                            loaded in MinKNOW. Required for a panel whose
                            block declares enrichment_beds (AL_v2); a value
                            the block does not list, or none, stops the run
                            and names the accepted values.
        enrichment_bed      optional file name, recorded only: the name is
                            the same at rev 5.1 and rev 5.2 and gates
                            nothing.
        minknow_report      optional path to MinKNOW's report_*.json.
      meta.enrichment carries the outcome for the rest of the pipeline.

  Gate (new subworkflows/local/enrichment.nf, new
  modules/local/enrichment_check.nf, workflows/al_awgs.nf)
      ENRICHMENT_GATE runs before MERGE_MINKNOW on MinKNOW's own indexed
      alignments: the run-report check when a report is given, then the
      depth cross-check of bin/check_enrichment_depth.py. A contradiction
      stops the run. Where that input cannot be measured the check is
      repeated on the pipeline's T2T alignment (ENRICHMENT_RECORD).

  Restricted mode for a sample enriched with the rev 5.1 BED
  (subworkflows/local/t2t_track.nf)
      On-target QC and gene-level copy number are measured against the
      intervals that sample was enriched for (the block's `targets` entry),
      so the 22 intervals added at rev 5.2 are neither counted as failed
      coverage nor given a copy-number call. Copy-number reference pools
      are formed among samples enriched for the same intervals.

  Record (new modules/local/enrichment_status.nf)
      Every sample gets <sample>.enrichment_status.tsv and
      <sample>.not_assessed.tsv beside its on-target QC. In restricted mode
      the second lists the 26 pharmacogenomic targets and the 22 intervals.

  Configuration
      conf/panels.config   each enrichment BED names the file MinKNOW
                           holds (file_name); enrichment_check names the
                           probe intervals and the added targets. The
                           NC-named copy of the added intervals is dropped:
                           the check translates contig names itself.
      nextflow.config      the two depth-ratio thresholds, the minimum
                           panel depth, the two reference tables, and
                           skip_enrichment_check.
      conf/modules.config, conf/envs.config
                           publishing and environment of the new processes.
      subworkflows/local/utils.nf
                           verifyPanelFiles() checks the new declarations.
  bin/check_enrichment_depth.py
      A folder given to --bam may hold the BAMs one level down, which is how
      Nextflow stages a MinKNOW folder; symbolic links are resolved so that
      an index beside the real file is found.
  bin/derive_enrichment_assets.py
      No longer writes the NC-named copy of the added intervals (the
      agreement of the two derivations is still asserted).
  tests/sample_sheet_stub.csv, assets/sample_sheet_template.csv
      The new columns.

Usage
-----
    python3 tools/patches/apply_enrichment_gate.py --check
    python3 tools/patches/apply_enrichment_gate.py
    python3 tools/patches/apply_enrichment_gate.py --revert

Backup: <file>.enrichgate.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# ---------------------------------------------------------------------------
PANELS_CONFIG = [
    (''' *   enrichment_beds  optional: the MinKNOW target BEDs a sample on this
 *                    panel may have been enriched with.
''',
     ''' *   enrichment_beds  optional: the MinKNOW target BEDs a sample on this
 *                    panel may have been enriched with. When present, the
 *                    sample sheet must give enrichment_bed_md5 for every
 *                    sample on the panel;
 *   enrichment_check optional, with enrichment_beds: which file holds the
 *                    intervals whose depth tells the releases apart, and
 *                    which the targets reported as not assessed for a
 *                    sample enriched with an older release.
'''),
    ('''            rev52_added_chr = "${projectDir}/assets/aWGS_AL_v2_rev52_added_intervals_chr.bed"
            rev52_added_nc  = "${projectDir}/assets/aWGS_AL_v2_rev52_added_intervals_NC.bed"
            rev52_added_pgx = "${projectDir}/assets/aWGS_AL_v2_rev52_added_pgx.tsv"
''',
     '''            rev52_added_chr = "${projectDir}/assets/aWGS_AL_v2_rev52_added_intervals_chr.bed"
            rev52_added_pgx = "${projectDir}/assets/aWGS_AL_v2_rev52_added_pgx.tsv"
'''),
    ('''                rev52_added_chr : 'fb49f9fa',
                rev52_added_nc  : '25c4ee39',
                rev52_added_pgx : '83d8a5fd',
''',
     '''                rev52_added_chr : 'fb49f9fa',
                rev52_added_pgx : '83d8a5fd',
'''),
    ('''            //   bed      key, in this block, of that BED
''',
     '''            //   file_name  the name of the file as MinKNOW holds it
            //   bed      key, in this block, of that BED
'''),
    ('''                '07636853': [bed: 't2t_nc', targets: 't2t_chr',
''',
     '''                '07636853': [file_name: 'aWGS_AL_v2_t2t_NC_forMaskedY.bed',
                             bed: 't2t_nc', targets: 't2t_chr',
'''),
    ('''                '7a4b13a0': [bed: 't2t_nc_mirror', targets: 't2t_chr',
''',
     '''                '7a4b13a0': [file_name: 'aWGS_AL_v2_t2t_NC.bed',
                             bed: 't2t_nc_mirror', targets: 't2t_chr',
'''),
    ('''                '4297f09f': [bed: 'rev51_t2t_nc', targets: 'rev51_t2t_chr',
''',
     '''                '4297f09f': [file_name: 'aWGS_AL_v2_t2t_NC_forMaskedY.bed',
                             bed: 'rev51_t2t_nc', targets: 'rev51_t2t_chr',
'''),
    ('''                             note: 'Enriched with the rev 5.1 BED: the pharmacogenomic targets added at rev 5.2 are not assessed, and focal copy number is not called over the intervals added at rev 5.2.'],
            ]
''',
     '''                             note: 'Enriched with the rev 5.1 BED: the pharmacogenomic targets added at rev 5.2 are not assessed, and focal copy number is not called over the intervals added at rev 5.2.'],
            ]

            // What the depth cross-check and the restricted mode read.
            //   probe_intervals  key of the intervals the newest accepted
            //                    BED enriched and the oldest did not: read
            //                    at panel depth in one case and at
            //                    background in the other
            //   added_targets    key of the table of targets reported as
            //                    not assessed in restricted mode
            enrichment_check = [
                probe_intervals : 'rev52_added_chr',
                added_targets   : 'rev52_added_pgx',
            ]
'''),
]

# ---------------------------------------------------------------------------
UTILS = [
    ("""def md5Prefix(path) {
    def digest = java.security.MessageDigest.getInstance('MD5')
    digest.update(file(path).bytes)
    return digest.digest().encodeHex().toString().substring(0, 8)
}
""",
     """def md5Hex(path) {
    def digest = java.security.MessageDigest.getInstance('MD5')
    digest.update(file(path).bytes)
    return digest.digest().encodeHex().toString()
}

def md5Prefix(path) {
    return md5Hex(path).substring(0, 8)
}
"""),
    ('''    def notFiles = ['disease_scope', 'md5', 'enrichment_beds']
''',
     '''    def notFiles = ['disease_scope', 'md5', 'enrichment_beds', 'enrichment_check']
'''),
    ('''            if( !(bed.mode in ['full', 'restricted']) )
                problems << "panel ${name}, enrichment BED ${prefix}: mode '${bed.mode}' is neither 'full' nor 'restricted'"
        }
''',
     '''            if( !(bed.mode in ['full', 'restricted']) )
                problems << "panel ${name}, enrichment BED ${prefix}: mode '${bed.mode}' is neither 'full' nor 'restricted'"
            if( !bed.file_name )
                problems << "panel ${name}, enrichment BED ${prefix}: no file_name (the name of the file as MinKNOW holds it)"
        }
        if( entry.enrichment_beds ) {
            def check = entry.enrichment_check ?: [:]
            ['probe_intervals', 'added_targets'].each { field ->
                if( !(check[field] in fileKeys) )
                    problems << "panel ${name}, enrichment_check: '${field}' names '${check[field]}', which the block does not list"
            }
        }
'''),
]

# ---------------------------------------------------------------------------
PREPARE_INPUT = [
    ("""include { panelName; verifyPanelFiles } from './utils.nf'
""",
     """include { panelName; verifyPanelFiles; md5Hex } from './utils.nf'
"""),
    (''' *   timepoint    Optional. Free text; '18h' marks an early snapshot.
 *   notes        Optional. Free text, ignored by the pipeline.
 */
''',
     ''' *   timepoint    Optional. Free text; '18h' marks an early snapshot.
 *   notes        Optional. Free text, ignored by the pipeline.
 *   enrichment_bed_md5
 *                First eight characters of the MD5 of the target BED that
 *                was loaded in MinKNOW for this sample, from the run
 *                worksheet. REQUIRED for a panel whose block declares
 *                enrichment_beds (AL_v2): the file has the same name at
 *                rev 5.1 and rev 5.2, so only the checksum says which
 *                targets were enriched. A value the block does not list
 *                stops the run. Optional, and only recorded, for the
 *                legacy panels.
 *   enrichment_bed
 *                Optional. The BED's file name. Recorded, never checked.
 *   minknow_report
 *                Optional. Path to MinKNOW's report_*.json for the run. The
 *                BED it names is compared with the declared checksum.
 *
 * Emits also [meta, minknow_report], with the NO_FILE placeholder where the
 * sheet gives none.
 */
'''),
    ('''            def meta = [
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
''',
     '''            // Which target BED was loaded in MinKNOW decides what this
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
            def report = (row.minknow_report ?: '').trim()
            // checkIfExists so a bad path fails legibly at launch rather than
            // deep inside MERGE_MINKNOW.
            tuple(meta,
                  file(row.minknow_bam.trim(), checkIfExists: true),
                  report ? file(report, checkIfExists: true) : file("${projectDir}/assets/NO_FILE"))
        }

    emit:
    minknow_bams    = rows.map { meta, input, _report -> tuple(meta, input) }
    minknow_reports = rows.map { meta, _input, report -> tuple(meta, report) }
'''),
    # The sheet now yields three elements per sample, so the channel gets a
    # name of its own; the two emitted channels are views of it.
    ('''    minknow_bams = Channel
        .fromPath(params.sample_sheet, checkIfExists: true)
''',
     '''    rows = Channel
        .fromPath(params.sample_sheet, checkIfExists: true)
'''),
]

# ---------------------------------------------------------------------------
AL_AWGS = [
    ('''include { MERGE_MINKNOW } from '../modules/local/merge_minknow.nf'
''',
     '''include { ENRICHMENT_GATE; ENRICHMENT_RECORD } from '../subworkflows/local/enrichment.nf'
include { MERGE_MINKNOW } from '../modules/local/merge_minknow.nf'
'''),
    ('''    // 2. Concatenate each sample's chunk BAMs once, so both tracks share it.
    MERGE_MINKNOW(PREPARE_INPUT.out.minknow_bams)
    minknow_bams = MERGE_MINKNOW.out.merged_bam

    if (!params.skip_t2t_track)  { T2T_TRACK(minknow_bams)  }
    if (!params.skip_hg38_track) { HG38_TRACK(minknow_bams) }
''',
     '''    // 2. Enrichment gate. A sample whose reads contradict the target BED
    //    its sheet row declares stops the run here, before any merge or
    //    realignment. Samples on a panel that declares no enrichment BEDs
    //    pass straight through.
    ENRICHMENT_GATE(PREPARE_INPUT.out.minknow_bams, PREPARE_INPUT.out.minknow_reports)

    // 3. Concatenate each sample's chunk BAMs once, so both tracks share it.
    MERGE_MINKNOW(ENRICHMENT_GATE.out.minknow_bams)
    minknow_bams = MERGE_MINKNOW.out.merged_bam

    if (!params.skip_t2t_track)  { T2T_TRACK(minknow_bams)  }
    if (!params.skip_hg38_track) { HG38_TRACK(minknow_bams) }

    // Each sample's enrichment record, published beside its on-target QC.
    // Repeats the depth check on the T2T alignment where MinKNOW's own
    // alignments could not be measured.
    ENRICHMENT_RECORD(
        PREPARE_INPUT.out.minknow_bams,
        ENRICHMENT_GATE.out.depth,
        ENRICHMENT_GATE.out.report,
        params.skip_t2t_track ? Channel.empty() : T2T_TRACK.out.t2t_bam_bai
    )
'''),
    ('''    // 3. IGV pages. Needs both alignments plus the tables that name the loci,
''',
     '''    // 4. IGV pages. Needs both alignments plus the tables that name the loci,
'''),
    ('''    // 4. Report. The bundle is assembled by scanning the published output
''',
     '''    // 5. Report. The bundle is assembled by scanning the published output
'''),
    ('''            .mix(HG38_TRACK.out.focal_dup.collect(flat: false).ifEmpty([]))
            .mix(ch_igv_ready)
''',
     '''            .mix(HG38_TRACK.out.focal_dup.collect(flat: false).ifEmpty([]))
            .mix(ENRICHMENT_RECORD.out.status.collect(flat: false).ifEmpty([]))
            .mix(ch_igv_ready)
'''),
]

# ---------------------------------------------------------------------------
T2T_TRACK = [
    ('''    if (!params.skip_qc) {
        QC_ONTARGET(with_bed)
    }
''',
     '''    // What was enriched for this sample. For a sample whose MinKNOW target
    // BED is the current release this is the panel BED itself. For one
    // enriched with an older release it is that release's intervals: depth
    // over an interval that was never enriched is not a QC failure, and a
    // copy-number call there would be a call on background reads.
    with_targets = t2t_bam_bai.map { meta, bam, bai ->
        tuple(meta, bam, bai,
              file(panelPath(meta, meta.enrichment.targets), checkIfExists: true))
    }

    if (!params.skip_qc) {
        QC_ONTARGET(with_targets)
    }
'''),
    ('''    // Gene-level CNV. Every other sample on the same panel is handed in as a
    // reference; cross() then drops the sample from its own reference set.
    if (!params.skip_gene_cnv) {
        ch_pool = t2t_bam_bai.map { meta, bam, bai -> tuple(meta.panel, meta.id, bam, bai) }
        ch_gene_cnv = with_bed
            .map { meta, bam, bai, bed -> tuple(meta.panel, [meta, bam, bai, bed]) }
''',
     '''    // Gene-level CNV. Every other sample on the same panel and enriched for
    // the same intervals is handed in as a reference; the sample itself is
    // dropped from its own reference set. A sample enriched with another
    // release of the target BED is no reference: where it was not enriched
    // it would read as a deletion, or make the tested sample read as a gain.
    if (!params.skip_gene_cnv) {
        ch_pool = t2t_bam_bai.map { meta, bam, bai ->
            tuple("${meta.panel}|${meta.enrichment.targets}".toString(), meta.id, bam, bai)
        }
        ch_gene_cnv = with_targets
            .map { meta, bam, bai, bed ->
                tuple("${meta.panel}|${meta.enrichment.targets}".toString(), [meta, bam, bai, bed])
            }
'''),
]

# ---------------------------------------------------------------------------
NEXTFLOW_CONFIG = [
    ('''    qc_depth_threshold = 15
''',
     '''    qc_depth_threshold = 15

    // ===== Enrichment BED cross-check =====
    // bin/check_enrichment_depth.py compares depth over the intervals the
    // current panel release added with depth over the rest of the panel.
    //   ratio at or above enriched_min       those intervals were enriched
    //   ratio at or below not_enriched_max   they were not
    //   in between                           indeterminate: a warning
    // PROPOSED VALUES, from the three samples of one rev 5.2 run: the
    // enriched end measured 0.98 to 1.02 and the off-panel background, which
    // is where an interval that was not enriched would sit, 0.10 to 0.11.
    // No sample enriched with the rev 5.1 file has been measured.
    enrichment_ratio_enriched_min     = 0.5
    enrichment_ratio_not_enriched_max = 0.25
    // Below this median panel depth the check does not give a verdict.
    enrichment_min_panel_depth        = 2
    // Centromeric satellite annotation and chr-to-NC contig names of
    // T2T-CHM13v2.0, from the panel bundle.
    t2t_censat_bed = "${projectDir}/assets/chm13v2.0_censat.bed"
    t2t_contig_map = "${projectDir}/assets/chm13v2.0_chr2nc.tsv"
'''),
    ('''    skip_qc                = false
''',
     '''    skip_qc                = false
    // Skips the depth and run-report checks of the declared enrichment BED.
    // The sheet column is still required and the status is still written.
    skip_enrichment_check  = false
'''),
]

MODULES_CONFIG = [
    ('''    withName: QC_ONTARGET {
        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: 'copy' ]
    }
''',
     '''    withName: QC_ONTARGET {
        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: 'copy' ]
    }
    // Enrichment BED: the measurements and the per-sample record sit beside
    // the on-target QC, which is where the report bundle collects them.
    withName: ENRICHMENT_CHECK {
        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: 'copy',
                       pattern: '*.{enrichment_depth.tsv,enrichment_depth_intervals.tsv,minknow_report_bed.tsv}' ]
    }
    // The repeat check on the pipeline's own alignment keeps its tables
    // apart from the first check's, which it would otherwise overwrite. It
    // is never given the run report, so it publishes no report table.
    withName: ENRICHMENT_RECHECK {
        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: 'copy',
                       pattern: '*.{enrichment_depth.tsv,enrichment_depth_intervals.tsv}',
                       saveAs: { fn -> fn.replace('.enrichment_depth', '.enrichment_depth.t2t_alignment') } ]
    }
    withName: ENRICHMENT_STATUS {
        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: 'copy',
                       pattern: '*.{enrichment_status.tsv,not_assessed.tsv}' ]
    }
'''),
]

ENVS_CONFIG = [
    ('''    withName: MERGE_MINKNOW        { conda = params.conda_awgs_sv }
''',
     '''    withName: MERGE_MINKNOW        { conda = params.conda_awgs_sv }
    withName: 'ENRICHMENT_CHECK|ENRICHMENT_RECHECK' { conda = params.conda_awgs_sv }   // samtools
    withName: ENRICHMENT_STATUS    { conda = params.conda_awgs_sv }
'''),
]

# ---------------------------------------------------------------------------
DEPTH_SCRIPT = [
    ('''    """Each input is a BAM or a folder of BAMs. Every BAM must be indexed."""
    bams = []
    for p in inputs:
        p = Path(p)
        if p.is_dir():
            found = sorted(p.glob("*.bam"))
            if not found:
                raise Unusable(f"no *.bam in folder {p.name}")
            bams.extend(found)
        elif p.is_file():
            bams.append(p)
''',
     '''    """Each input is a BAM or a folder of BAMs. Every BAM must be indexed.

    A folder may hold the BAMs directly or one level down: Nextflow stages a
    MinKNOW folder as a link inside the task's input folder. Links are
    resolved, so an index beside the real file is found.
    """
    bams = []
    for p in inputs:
        p = Path(p)
        if p.is_dir():
            found = sorted(p.glob("*.bam")) or sorted(p.glob("*/*.bam"))
            if not found:
                raise Unusable(f"no *.bam in folder {p.name}")
            bams.extend(b.resolve() for b in found)
        elif p.is_file():
            bams.append(p.resolve())
'''),
    ('__version__ = "0.1.0"\n', '__version__ = "0.1.1"\n'),
]

DERIVE = [
    ('''  aWGS_AL_v2_rev52_added_intervals_chr.bed
  aWGS_AL_v2_rev52_added_intervals_NC.bed
      The rev 5.2 merged intervals that overlap no rev 5.1 interval, with
      chr and NC contig names.
''',
     '''  aWGS_AL_v2_rev52_added_intervals_chr.bed
      The rev 5.2 merged intervals that overlap no rev 5.1 interval,
      chr-named. (The same derivation from the NC-named BEDs is made and
      must agree, but is not written: readers translate contig names with
      chm13v2.0_chr2nc.tsv.)
'''),
    ('''        "aWGS_AL_v2_rev52_added_intervals_chr.bed": bed_text(added_chr).encode(),
        "aWGS_AL_v2_rev52_added_intervals_NC.bed": bed_text(added_nc).encode(),
''',
     '''        "aWGS_AL_v2_rev52_added_intervals_chr.bed": bed_text(added_chr).encode(),
'''),
]

# ---------------------------------------------------------------------------
STUB_SHEET = [
    ('''sample_id,minknow_bam,panel,timepoint,notes
STUB_AML,tests/refs/stub.bam,AML,full,stub
STUB_ALL,tests/refs/stub.bam,ALL,full,stub
STUB_AL_V2,tests/refs/stub.bam,AL_v2,full,stub
''',
     '''sample_id,minknow_bam,panel,timepoint,notes,enrichment_bed_md5,enrichment_bed,minknow_report
STUB_AML,tests/refs/stub.bam,AML,full,stub,,,
STUB_ALL,tests/refs/stub.bam,ALL,full,stub,,,
STUB_AL_V2,tests/refs/stub.bam,AL_v2,full,stub,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,tests/refs/minknow_report_stub.json
STUB_AL_V2_REV51,tests/refs,AL_v2,full,stub enriched with the rev 5.1 BED; input given as a folder,4297f09f,,
'''),
]

TEMPLATE_SHEET = [
    ('''sample_id,minknow_bam,panel,timepoint,notes
AML_001,/goast/al_awgs/runs/20260801_AML/AML_001/bam_pass,AML,full,
AML_002,/goast/al_awgs/runs/20260801_AML/AML_002/bam_pass,AML,full,
BALL_001,/goast/al_awgs/runs/20260805_ALL/BALL_001/bam_pass,ALL,full,
TALL_001,/goast/al_awgs/runs/20260805_ALL/TALL_001/bam_pass,ALL,full,ETP phenotype on flow
AML_002_18h,/goast/al_awgs/runs/20260801_AML/AML_002/bam_pass_18h,AML,18h,early snapshot of AML_002
''',
     '''sample_id,minknow_bam,panel,timepoint,notes,enrichment_bed_md5,enrichment_bed,minknow_report
AL_001,/goast/al_awgs/runs/20261201_AL/barcode01,AL_v2,full,,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,
AL_002,/goast/al_awgs/runs/20261201_AL/barcode02,AL_v2,full,ETP phenotype on flow,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,/goast/al_awgs/runs/20261201_AL/report_FLOWCELL.json
AL_002_18h,/goast/al_awgs/runs/20261201_AL/barcode02_18h,AL_v2,18h,early snapshot of AL_002,07636853,,
AL_OLD_001,/goast/al_awgs/runs/20260910_AL/barcode05,AL_v2,full,run started with the rev 5.1 target BED,4297f09f,,
AML_LEGACY_001,/goast/al_awgs/runs/20260801_AML/AML_001/bam_pass,AML,full,legacy AML panel: reanalysis only,,,
'''),
]

EDITS = {
    "conf/panels.config": PANELS_CONFIG,
    "subworkflows/local/utils.nf": UTILS,
    "subworkflows/local/prepare_input.nf": PREPARE_INPUT,
    "workflows/al_awgs.nf": AL_AWGS,
    "subworkflows/local/t2t_track.nf": T2T_TRACK,
    "nextflow.config": NEXTFLOW_CONFIG,
    "conf/modules.config": MODULES_CONFIG,
    "conf/envs.config": ENVS_CONFIG,
    "bin/check_enrichment_depth.py": DEPTH_SCRIPT,
    "bin/derive_enrichment_assets.py": DERIVE,
    "tests/sample_sheet_stub.csv": STUB_SHEET,
    "assets/sample_sheet_template.csv": TEMPLATE_SHEET,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "enrichment_gate_v1", ".enrichgate.bak",
                          EDITS))
