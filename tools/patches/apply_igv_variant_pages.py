#!/usr/bin/env python3
"""
apply_igv_variant_pages.py

The IGV pages of the rows of the clinical table of small variants
(igv_variant_pages_v1).

The page of the variants that IGV_SNAPSHOTS writes is made from the table of
one caller, not from the clinical table, and the report of a case linked no
variant page. The rows of the clinical table now get pages of their own, by
the tool that draws the pages of the duplications (bin/igv_table_pages.py):
one page per window and an index that says which page shows which row.

  bin/evidence_rules.py     the rules row igv_variant_open_flank_bp is one a
                            step may ask for.
  bin/igv_table_pages.py    --open-rule names the row of the rules table a
                            page opens by; without it, the row of the
                            junction and duplication pages, as before.
  nextflow.config           params.igv_variant_flanking: what a page of a
                            variant holds, half of it on each side.
  workflows/al_awgs.nf      the step IGV_VARIANT_PAGES, for a sample that
                            gets the report of a case, and its pages as a
                            kind of file of the report.
  conf/modules.config       where its pages are published.
  conf/panels.config        the checksum of the rules table of the panel,
                            which gained the row igv_variant_open_flank_bp.

The module (modules/local/igv_variant_pages.nf) and the asset rows are
written beside this patch.
"""

import sys

import patchlib

EDITS = {
    'bin/evidence_rules.py': [
        (
            'OPTIONAL = ("igv_open_flank_bp", "duplication_length_tolerance_pct")\n',
            'OPTIONAL = ("igv_open_flank_bp", "igv_variant_open_flank_bp",\n'
            '            "duplication_length_tolerance_pct")\n',
        ),
    ],
    'bin/igv_table_pages.py': [
        (
            'Each page is finished after it is drawn (igv_page_parts.py): it opens with\n'
            'the bases of the rules row igv_open_flank_bp (--rules, the rules table of\n'
            'the panel) on each side of its window, its alignment track shows the\n',
            'Each page is finished after it is drawn (igv_page_parts.py): it opens with\n'
            'the bases of a row of the rules table of the panel (--rules) on each side\n'
            'of its window: the row igv_open_flank_bp, or the row --open-rule names\n'
            '(the pages of small variants open closer). Its alignment track shows the\n',
        ),
        (
            '      --rules RULES.tsv [--flanking 5000] [--max-rows 200] [--builder DIR]\n',
            '      --rules RULES.tsv [--open-rule NAME] [--flanking 5000] [--max-rows 200] \\\\\n'
            '      [--builder DIR]\n',
        ),
        (
            '__version__ = "0.3.0"\n',
            '__version__ = "0.4.0"\n',
        ),
        (
            '                    help="the rules table of the panel (assets/al_evidence_rules.tsv): "\n'
            '                         "its row igv_open_flank_bp is the number of bases on each side "\n'
            '                         "a page opens with")\n',
            '                    help="the rules table of the panel (assets/al_evidence_rules.tsv): "\n'
            '                         "one of its rows is the number of bases on each side a page "\n'
            '                         "opens with")\n'
            '    ap.add_argument("--open-rule", default=OPEN_FLANK_RULE,\n'
            '                    help="the row of the rules table that says with how many bases "\n'
            '                         "on each side a page opens (default: %(default)s)")\n',
        ),
        (
            '                                           OPEN_FLANK_RULE, args.rules)\n',
            '                                           args.open_rule, args.rules)\n',
        ),
        (
            '            raise PagesError(f"{OPEN_FLANK_RULE} is {open_flank} bases on each side; a "\n',
            '            raise PagesError(f"{args.open_rule} is {open_flank} bases on each side; a "\n',
        ),
        (
            '        f"each side ({OPEN_FLANK_RULE}); {counts[\'lines_dropped\']} program or comment "\n',
            '        f"each side ({args.open_rule}); {counts[\'lines_dropped\']} program or comment "\n',
        ),
    ],
    'conf/panels.config': [
        (
            "                evidence_rules  : 'e5a9c940',\n",
            "                evidence_rules  : 'f2054ef5',\n",
        ),
    ],
    'nextflow.config': [
        (
            '    igv_flanking     = 5000\n',
            '    igv_flanking     = 5000\n'
            '    // What a page of the rows of the clinical table of small variants\n'
            '    // holds: half of it on each side of its window. Rows that lie within\n'
            '    // twice this of each other share a page.\n'
            '    igv_variant_flanking = 400\n',
        ),
    ],
    'conf/modules.config': [
        (
            '    withName: IGV_DUPLICATION_PAGES {\n'
            '        publishDir = [ path: { "${params.outdir}/igv_pages" }, mode: \'copy\', overwrite: true,\n'
            "                       saveAs: { fn -> fn == 'versions.yml' ? null : fn } ]\n"
            '    }\n',
            '    withName: IGV_DUPLICATION_PAGES {\n'
            '        publishDir = [ path: { "${params.outdir}/igv_pages" }, mode: \'copy\', overwrite: true,\n'
            "                       saveAs: { fn -> fn == 'versions.yml' ? null : fn } ]\n"
            '    }\n'
            '    // The pages of the rows of the clinical table of small variants of a\n'
            '    // case, with their index, beside those of the duplications.\n'
            '    withName: IGV_VARIANT_PAGES {\n'
            '        publishDir = [ path: { "${params.outdir}/igv_pages" }, mode: \'copy\', overwrite: true,\n'
            "                       saveAs: { fn -> fn == 'versions.yml' ? null : fn } ]\n"
            '    }\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "include { IGV_DUPLICATION_PAGES } from '../modules/local/igv_duplication_pages.nf'\n",
            "include { IGV_DUPLICATION_PAGES } from '../modules/local/igv_duplication_pages.nf'\n"
            "include { IGV_VARIANT_PAGES     } from '../modules/local/igv_variant_pages.nf'\n",
        ),
        (
            '            file(params.hg38_fai,   checkIfExists: true)\n'
            '        )\n'
            '\n'
            '        // igv_duplication_pages_v1. The pages of the duplications of a\n',
            '            file(params.hg38_fai,   checkIfExists: true)\n'
            '        )\n'
            '\n'
            '        // igv_variant_pages_v1. The pages of the rows of the clinical\n'
            '        // table of small variants of a sample that gets the report of a\n'
            '        // case: one page per window, on the hg38 alignment, and the\n'
            '        // index that says which page shows which row. A sample without\n'
            '        // the table still runs the step, which then writes an index\n'
            '        // without rows. The rules table of the panel says with how many\n'
            '        // bases on each side a page opens; a panel without one reaches\n'
            '        // the step with the placeholder, and the step stops and says\n'
            '        // which rule it lacks.\n'
            '        if (!params.skip_case_report) {\n'
            '            ch_variant_pages = HG38_TRACK.out.hg38_bam_bai\n'
            '                .filter { row -> hasCaseReport(row[0]) }\n'
            '                .join(HG38_TRACK.out.small_variants_pass, by: 0, remainder: true)\n'
            '                // the table of a sample that does not get the report\n'
            '                .filter { row -> row[1] != null }\n'
            '                .map { meta, hbam, hbai, clinical ->\n'
            '                    tuple(meta, clinical ?: [], hbam, hbai,\n'
            '                          params.panels[meta.panel]?.evidence_rules\n'
            '                              ? file(params.panels[meta.panel].evidence_rules, checkIfExists: true)\n'
            '                              : file("${projectDir}/assets/NO_FILE"))\n'
            '                }\n'
            '            IGV_VARIANT_PAGES(\n'
            '                ch_variant_pages,\n'
            '                file(params.hg38_fasta, checkIfExists: true),\n'
            '                file(params.hg38_fai,   checkIfExists: true),\n'
            '                file("${projectDir}/bin/report_builder", checkIfExists: true),\n'
            '                report_asset_tables\n'
            '            )\n'
            '        }\n'
            '\n'
            '        // igv_duplication_pages_v1. The pages of the duplications of a\n',
        ),
        (
            '                                          ? Channel.empty() : IGV_DUPLICATION_PAGES.out.pages,\n',
            '                                          ? Channel.empty() : IGV_DUPLICATION_PAGES.out.pages,\n'
            '            igv_variant_table_pages : params.skip_igv ? Channel.empty() : IGV_VARIANT_PAGES.out.pages,\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'igv_variant_pages_v1', '.igvvariantpages.bak', EDITS))
