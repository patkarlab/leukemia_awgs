#!/usr/bin/env python3
"""
apply_al_v2_panel_block.py

Make aWGS_AL_v2 a panel in its own right, and the default.

Before
------
The unified panel was run by pointing the ALL block at its BEDs, an
uncommitted edit (kept as docs/patches/december_run_ALL_block_as_AL_v2.patch).
Nothing recorded which panel release a run had used, and nothing checked
that the BEDs on disk were the released ones.

Change
------
  conf/panels.config
      New block AL_v2: the ten released rev 5.2 BEDs, the two rev 5.1 BEDs
      and the three files derived from them by
      bin/derive_enrichment_assets.py. It declares
        disease_scope   'ANY' (one panel for AML and ALL);
        md5             the first eight characters of each file's MD5;
        enrichment_beds the MinKNOW target BEDs a sample may have been
                        enriched with, keyed by MD5 prefix, each naming the
                        release, the reference it belongs with and whether
                        the sample can be analysed in full or restricted.
                        This is declared here; the gate that reads the
                        sample sheet against it comes in a later commit.
      Default panel is AL_v2. The AML and ALL blocks are unchanged and
      remain for reanalysis of legacy runs.
  subworkflows/local/utils.nf
      panelName() resolves a panel name without regard to case to the
      block's own name, so 'AL_v2' works as written (names were upper-cased
      before, which no mixed-case block could match).
      verifyPanelFiles() runs once at launch: every file a block lists must
      exist; where the block declares checksums every listed file must have
      one and match it; every enrichment BED must be a file of the block
      whose declared checksum is the key it is listed under. Any failure
      stops the run before a process starts and lists all of them.
  subworkflows/local/prepare_input.nf
      Uses panelName() and calls verifyPanelFiles().
  workflows/al_awgs.nf
      The report bundle's run-wide panel lookup uses panelName() (the
      per-sample lookup replaces it in a later commit).
  tests/sample_sheet_stub.csv
      A third row on AL_v2.

Usage
-----
    python3 tools/patches/apply_al_v2_panel_block.py --check
    python3 tools/patches/apply_al_v2_panel_block.py
    python3 tools/patches/apply_al_v2_panel_block.py --revert

Backup: <file>.alv2block.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

PANELS_CONFIG = [
    ('''/*
 * Panel registry.
 *
 * One pipeline, two panels. Every panel-dependent path lives here and is
 * resolved per sample from meta.panel, so a mixed AML/ALL batch runs in a
 * single invocation. Sample sheets may carry an optional `panel` column; rows
 * that omit it fall back to --panel.
 *
 * Add a third panel by adding a block here and dropping its BEDs in assets/.
 * No workflow code changes.
 */
''',
     '''/*
 * Panel registry.
 *
 * Every panel-dependent path lives here and is resolved per sample from
 * meta.panel, so samples on different panels run in a single invocation.
 * Sample sheets may carry an optional `panel` column; rows that omit it fall
 * back to --panel. Panel names are matched without regard to case.
 *
 *   AL_v2   aWGS_AL_v2, the unified acute-leukaemia panel (BEDs as released
 *           at rev 5.2). The default, and the only panel for new runs.
 *   AML     Legacy panels, kept so that runs sequenced on them can be
 *   ALL     reanalysed. Not for new runs.
 *
 * Each block declares
 *   disease_scope    which rows of the disease-scoped tables apply;
 *   <key> = path     the files the pipeline reads for that panel;
 *   md5              optional: first eight characters of each file's MD5.
 *                    When present, every file of the block must be listed
 *                    and must match, or the run stops at launch;
 *   enrichment_beds  optional: the MinKNOW target BEDs a sample on this
 *                    panel may have been enriched with.
 *
 * Add a panel by adding a block here and dropping its BEDs in assets/.
 * No workflow code changes.
 */
'''),
    ('''    // Default panel for sample-sheet rows with no `panel` column.
    panel = 'AML'
''',
     '''    // Default panel for sample-sheet rows with no `panel` column.
    panel = 'AL_v2'
'''),
    ('''    panels {
        AML {
''',
     '''    panels {
        AL_v2 {
            // One panel serves AML and ALL, so rows of every disease apply.
            disease_scope  = 'ANY'

            // ---- released at rev 5.2 (bundle bed/) ----
            // Merged, flanked intervals: panel membership, on-target QC.
            t2t_chr        = "${projectDir}/assets/aWGS_AL_v2_t2t_chr.bed"
            // The MinKNOW target for the PAR-masked reference.
            t2t_nc         = "${projectDir}/assets/aWGS_AL_v2_t2t_NC_forMaskedY.bed"
            // The MinKNOW target for the unmasked reference; carries a chrY
            // PAR1 mirror interval. Never used with the masked reference.
            t2t_nc_mirror  = "${projectDir}/assets/aWGS_AL_v2_t2t_NC.bed"
            // One feature per entry, unmerged and unflanked. Names a
            // breakpoint's gene; panel membership stays with t2t_chr.
            gene_model_t2t = "${projectDir}/assets/aWGS_AL_v2_t2t_genes_chr.bed"
            hg38           = "${projectDir}/assets/aWGS_AL_v2_hg38_chr.bed"
            hg38_genes     = "${projectDir}/assets/aWGS_AL_v2_hg38_genes_chr.bed"
            pgx_t2t        = "${projectDir}/assets/aWGS_AL_v2_pgx_t2t.bed"
            pgx_genes_t2t  = "${projectDir}/assets/aWGS_AL_v2_pgx_genes_t2t.bed"
            pgx_hg38       = "${projectDir}/assets/aWGS_AL_v2_pgx_hg38.bed"
            pgx_genes_hg38 = "${projectDir}/assets/aWGS_AL_v2_pgx_genes_hg38.bed"

            // ---- rev 5.1, for samples enriched before the rev 5.2 BED was
            //      loaded (bundle legacy_rev51/) ----
            rev51_t2t_chr  = "${projectDir}/assets/aWGS_AL_v2_rev51_t2t_chr.bed"
            rev51_t2t_nc   = "${projectDir}/assets/aWGS_AL_v2_rev51_t2t_NC_forMaskedY.bed"

            // ---- what rev 5.2 added, derived from the two releases by
            //      bin/derive_enrichment_assets.py ----
            rev52_added_chr = "${projectDir}/assets/aWGS_AL_v2_rev52_added_intervals_chr.bed"
            rev52_added_nc  = "${projectDir}/assets/aWGS_AL_v2_rev52_added_intervals_NC.bed"
            rev52_added_pgx = "${projectDir}/assets/aWGS_AL_v2_rev52_added_pgx.tsv"

            // First eight characters of each file's MD5. The released BEDs'
            // values are those of the bundle's MANIFEST.md and the SOP.
            md5 = [
                t2t_chr         : 'ba9a12d2',
                t2t_nc          : '07636853',
                t2t_nc_mirror   : '7a4b13a0',
                gene_model_t2t  : '58ef19d4',
                hg38            : '27d813db',
                hg38_genes      : 'd00c3a91',
                pgx_t2t         : '7926f352',
                pgx_genes_t2t   : '321b12cb',
                pgx_hg38        : 'd86e8252',
                pgx_genes_hg38  : 'e9c889ae',
                rev51_t2t_chr   : 'cb0e5ff6',
                rev51_t2t_nc    : '4297f09f',
                rev52_added_chr : 'fb49f9fa',
                rev52_added_nc  : '25c4ee39',
                rev52_added_pgx : '83d8a5fd',
            ]

            // MinKNOW target BEDs a sample on this panel may have been
            // enriched with, keyed by the first eight characters of the
            // MD5 of the file loaded on the sequencer. The file has the
            // same name at rev 5.1 and rev 5.2, so only the checksum tells
            // them apart.
            //   bed      key, in this block, of that BED
            //   targets  key, in this block, of the chr-named intervals it
            //            enriched: what on-target QC is measured against
            //   mode     'full'        analyse everything
            //            'restricted'  the entries rev 5.2 added were not
            //                          enriched: the pharmacogenomic
            //                          targets in rev52_added_pgx are
            //                          reported as not assessed and focal
            //                          copy number is not called over
            //                          rev52_added_chr (SOP, section on
            //                          rev 5.1 runs)
            //   note     shown in the report when present
            enrichment_beds = [
                '07636853': [bed: 't2t_nc', targets: 't2t_chr',
                             revision: 'rev5.2', reference: 'PAR-masked',
                             mode: 'full'],
                '7a4b13a0': [bed: 't2t_nc_mirror', targets: 't2t_chr',
                             revision: 'rev5.2', reference: 'unmasked',
                             mode: 'full',
                             note: 'Enriched with the mirror BED (chrY PAR1 mirror interval) on the unmasked reference.'],
                '4297f09f': [bed: 'rev51_t2t_nc', targets: 'rev51_t2t_chr',
                             revision: 'rev5.1', reference: 'PAR-masked',
                             mode: 'restricted',
                             note: 'Enriched with the rev 5.1 BED: the pharmacogenomic targets added at rev 5.2 are not assessed, and focal copy number is not called over the intervals added at rev 5.2.'],
            ]
        }

        // ---- Legacy panels: reanalysis of earlier runs only. ----
        AML {
'''),
]

UTILS = [
    ('''def panelPath(meta, String key) {
    def name = (meta.panel ?: params.panel).toString().toUpperCase()
    def entry = params.panels[name]
    if( entry == null )
        error "Unknown panel '${name}' for sample '${meta.id}'. Known panels: ${params.panels.keySet().join(', ')}"
    def path = entry[key]
''',
     '''/*
 * Panel name -> the name of its block in conf/panels.config.
 *
 * Matched without regard to case, so a sheet may say AL_v2, al_v2 or AL_V2.
 * The block's own spelling is what goes into meta.panel and into every
 * output. An unknown name stops the run.
 */
def panelName(name, sampleId) {
    def wanted = (name ?: params.panel ?: '').toString().trim()
    def hit = params.panels.keySet().find { k -> k.toString().equalsIgnoreCase(wanted) }
    if( hit == null ) {
        def who = sampleId ? "Sample '${sampleId}' requests panel" : "Unknown panel"
        error "${who} '${wanted}', which is not defined in conf/panels.config. " +
              "Known panels: ${params.panels.keySet().join(', ')}"
    }
    return hit.toString()
}

/*
 * First eight characters of a file's MD5, the form in which the panel
 * bundle's manifest and the sequencing SOP quote every checksum.
 */
def md5Prefix(path) {
    def digest = java.security.MessageDigest.getInstance('MD5')
    digest.update(file(path).bytes)
    return digest.digest().encodeHex().toString().substring(0, 8)
}

/*
 * Launch-time check of every panel block.
 *
 *   - Each file a block lists must exist.
 *   - Where a block declares checksums (md5), every file it lists must have
 *     one and must match it. A BED that was re-saved by an editor, or
 *     replaced by another release under the same name, stops the run here
 *     rather than changing calls silently.
 *   - Each enrichment BED must be a file of the block, and the checksum
 *     declared for that file must be the key it is listed under.
 *
 * All failures are collected and reported together.
 */
def verifyPanelFiles() {
    def notFiles = ['disease_scope', 'md5', 'enrichment_beds']
    def problems = []
    def nFiles = 0
    def nSums = 0
    params.panels.each { name, entry ->
        def declared = entry.md5 ?: [:]
        def fileKeys = entry.keySet().findAll { k -> !(k in notFiles) }
        fileKeys.each { key ->
            def f = file(entry[key].toString())
            nFiles += 1
            if( !f.exists() ) {
                problems << "panel ${name}, ${key}: file not found: ${entry[key]}"
            }
            else if( declared ) {
                if( !declared[key] ) {
                    problems << "panel ${name}, ${key}: no checksum declared in the block's md5 map"
                }
                else {
                    def got = md5Prefix(f)
                    nSums += 1
                    if( got != declared[key].toString() )
                        problems << "panel ${name}, ${key}: MD5 ${got}, declared ${declared[key]}: ${entry[key]}"
                }
            }
        }
        declared.keySet().findAll { k -> !(k in fileKeys) }.each { k ->
            problems << "panel ${name}: md5 declared for '${k}', which the block does not list"
        }
        (entry.enrichment_beds ?: [:]).each { prefix, bed ->
            ['bed', 'targets'].each { field ->
                if( !(bed[field] in fileKeys) )
                    problems << "panel ${name}, enrichment BED ${prefix}: '${field}' names '${bed[field]}', which the block does not list"
            }
            if( bed.bed in fileKeys && declared[bed.bed]?.toString() != prefix.toString() )
                problems << "panel ${name}, enrichment BED ${prefix}: its file '${bed.bed}' is declared with MD5 ${declared[bed.bed]}"
            if( !(bed.mode in ['full', 'restricted']) )
                problems << "panel ${name}, enrichment BED ${prefix}: mode '${bed.mode}' is neither 'full' nor 'restricted'"
        }
    }
    if( problems ) {
        error "Panel files failed verification (conf/panels.config):\\n  - " + problems.join("\\n  - ")
    }
    log.info "Panel files verified: ${nFiles} files present, ${nSums} checksums matched"
}

def panelPath(meta, String key) {
    def name = panelName(meta.panel, meta.id)
    def entry = params.panels[name]
    def path = entry[key]
'''),
]

PREPARE_INPUT = [
    (''' *   panel        Optional. AML or ALL. Defaults to --panel. This is what
 *                allows one run to cover a mixed batch: adaptive sampling
 *                bakes the panel into the flowcell, so samples sequenced on
 *                different flowcells legitimately carry different panels.
''',
     ''' *   panel        Optional. The name of a block in conf/panels.config,
 *                matched without regard to case; defaults to --panel
 *                (AL_v2). AML and ALL are the legacy panels, for
 *                reanalysis. This is what allows one run to cover a mixed
 *                batch: adaptive sampling bakes the panel into the
 *                flowcell, so samples sequenced on different flowcells
 *                legitimately carry different panels.
'''),
    ('''workflow PREPARE_INPUT {
''',
     '''include { panelName; verifyPanelFiles } from './utils.nf'

workflow PREPARE_INPUT {
'''),
    ('''    def known = params.panels?.keySet()?.collect { it.toString().toUpperCase() } ?: []
''',
     '''    // Every panel block's files exist and carry their declared checksums,
    // or the run stops here.
    verifyPanelFiles()
'''),
    ('''            def panel = ((row.panel ?: '').trim() ?: params.panel).toUpperCase()
            if (!(panel in known)) {
                error "Sample '${row.sample_id}' requests panel '${panel}', " +
                      "which is not defined in conf/panels.config. " +
                      "Known panels: ${known.join(', ')}"
            }
''',
     '''            def panel = panelName((row.panel ?: '').trim() ?: params.panel, row.sample_id)
'''),
]

AL_AWGS = [
    ('''include { PREPARE_INPUT } from '../subworkflows/local/prepare_input.nf'
''',
     '''include { PREPARE_INPUT } from '../subworkflows/local/prepare_input.nf'
include { panelName     } from '../subworkflows/local/utils.nf'
'''),
    ('''            file(params.panels[params.panel.toUpperCase()].t2t_chr, checkIfExists: true),
            file(params.panels[params.panel.toUpperCase()].hg38,    checkIfExists: true),
''',
     '''            file(params.panels[panelName(params.panel, null)].t2t_chr, checkIfExists: true),
            file(params.panels[panelName(params.panel, null)].hg38,    checkIfExists: true),
'''),
]

STUB_SHEET = [
    ('''STUB_ALL,tests/refs/stub.bam,ALL,full,stub
''',
     '''STUB_ALL,tests/refs/stub.bam,ALL,full,stub
STUB_AL_V2,tests/refs/stub.bam,AL_v2,full,stub
'''),
]

EDITS = {
    "conf/panels.config": PANELS_CONFIG,
    "subworkflows/local/utils.nf": UTILS,
    "subworkflows/local/prepare_input.nf": PREPARE_INPUT,
    "workflows/al_awgs.nf": AL_AWGS,
    "tests/sample_sheet_stub.csv": STUB_SHEET,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "al_v2_panel_block_v1", ".alv2block.bak",
                          EDITS))
