#!/usr/bin/env python3
"""
apply_variant_page_rule_table.py

The row that says how closely the IGV pages of small variants open moves
from the rules table of the panel (assets/al_evidence_rules.tsv, row
igv_variant_open_flank_bp) to that of the small-variant path
(assets/small_variant_rules.tsv, rule igv_pages, key open_flank_bp). The
table of the panel is read by every step of the rearrangements, so that a
change to a page of a variant ran them all again.

  bin/igv_table_pages.py    --open-rule RULE/KEY reads the row of the table
                            of the small-variant path
  bin/evidence_rules.py     no longer knows the row
  modules, workflows        the step gets params.small_variant_rules
  tools, tests              follow

The rows of the two asset tables are moved in the same commit, by hand of a
few lines that check what they move. (Laboratory, 27 Dec 2026.)
"""

import sys

import patchlib

EDITS = {
    'bin/igv_table_pages.py': [
        (
            'of its window: the row igv_open_flank_bp, or the row --open-rule names\n'
            '(the pages of small variants open closer). Its',
            'of its window: the row igv_open_flank_bp, or the row --open-rule names.\n'
            'A name of the form RULE/KEY is a row of the rules table of the small-variant\n'
            'path (assets/small_variant_rules.tsv), which --rules then has to be: the\n'
            'pages of small variants open closer than those of junctions, and a change to\n'
            'their row runs no step of the rearrangements again. Its',
        ),
        (
            'import evidence_rules\n'
            'import igv_page_parts\n',
            'import evidence_rules\n'
            'import igv_page_parts\n'
            'import small_variant_assets\n',
        ),
        (
            'def page_rules(assets, report_config, cfg):\n',
            'def opening_flank(path, name):\n'
            '    """The number of bases on each side a page opens with: the row `name` of\n'
            '    the rules table of the panel, or, for a name of the form RULE/KEY, that\n'
            '    row of the rules table of the small-variant path."""\n'
            '    rule, slash, key = name.partition("/")\n'
            '    if not slash:\n'
            '        return evidence_rules.needed(evidence_rules.load(path), name, path)\n'
            '    flank = small_variant_assets.Rules(path).integer(rule, key)\n'
            '    if flank < 0:\n'
            '        raise PagesError(f"{path}: {name} is below zero")\n'
            '    return flank\n'
            '\n'
            '\n'
            'def page_rules(assets, report_config, cfg):\n',
        ),
        (
            '                    help="the rules table of the panel (assets/al_evidence_rules.tsv): "\n'
            '                         "one of its rows is the number of bases on each side a page "\n'
            '                         "opens with")\n',
            '                    help="the rules table that holds the row of --open-rule: that of "\n'
            '                         "the panel (assets/al_evidence_rules.tsv) or that of the "\n'
            '                         "small-variant path (assets/small_variant_rules.tsv)")\n',
        ),
        (
            '                    help="the row of the rules table that says with how many bases "\n'
            '                         "on each side a page opens (default: %(default)s)")\n',
            '                    help="the row of the rules table that says with how many bases "\n'
            '                         "on each side a page opens: NAME, a row of the table of the "\n'
            '                         "panel, or RULE/KEY, a row of that of the small-variant path "\n'
            '                         "(default: %(default)s)")\n',
        ),
        (
            '        open_flank = evidence_rules.needed(evidence_rules.load(args.rules),\n'
            '                                           args.open_rule, args.rules)\n',
            '        open_flank = opening_flank(args.rules, args.open_rule)\n',
        ),
        (
            '            evidence_rules.RulesError) as exc:',
            '            evidence_rules.RulesError, small_variant_assets.AssetError) as exc:',
        ),
        (
            '__version__ = "0.4.0"',
            '__version__ = "0.5.0"',
        ),
    ],
    'bin/evidence_rules.py': [
        (
            'OPTIONAL = ("igv_open_flank_bp", "igv_variant_open_flank_bp",\n'
            '            "duplication_length_tolerance_pct")',
            'OPTIONAL = ("igv_open_flank_bp", "duplication_length_tolerance_pct")',
        ),
    ],
    'modules/local/igv_variant_pages.nf': [
        (
            '// A page opens with the bases of the rules row igv_variant_open_flank_bp\n'
            '// on each side of its window (the rules table of the panel, an input of\n'
            '// the step): a base change is read at a closer view than a breakend, so\n'
            '// the row is not the one of the junction and duplication pages. A page\n',
            '// A page opens with the bases of the row igv_pages, open_flank_bp of the\n'
            '// rules table of the small-variant path on each side of its window\n'
            '// (params.small_variant_rules, an input of the step): a base change is read\n'
            '// at a closer view than a breakend, so the row is not the one of the\n'
            '// junction and duplication pages, and a change to it runs no step of the\n'
            '// rearrangements again. A page\n',
        ),
        (
            'igv_page_parts.py and evidence_rules.py',
            'igv_page_parts.py and evidence_rules.py and\n'
            '    # small_variant_assets.py',
        ),
        (
            '--open-rule igv_variant_open_flank_bp',
            '--open-rule igv_pages/open_flank_bp',
        ),
    ],
    'modules/local/igv_duplication_pages.nf': [
        (
            'igv_page_parts.py and evidence_rules.py',
            'igv_page_parts.py and evidence_rules.py and\n'
            '    # small_variant_assets.py',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            '                    tuple(meta, clinical ?: [], hbam, hbai,\n'
            '                          params.panels[meta.panel]?.evidence_rules\n'
            '                              ? file(params.panels[meta.panel].evidence_rules, checkIfExists: true)\n'
            '                              : file("${projectDir}/assets/NO_FILE"))\n',
            '                    tuple(meta, clinical ?: [], hbam, hbai,\n'
            '                          file(params.small_variant_rules, checkIfExists: true))\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            'VARIANT_PAGE_RULE = "igv_variant_open_flank_bp"',
            'VARIANT_PAGE_RULES = REPO / "assets" / "small_variant_rules.tsv"\n'
            'VARIANT_PAGE_RULE = "igv_pages/open_flank_bp"',
        ),
        (
            '         "--rules", str(RULES), "--open-rule", VARIANT_PAGE_RULE,\n',
            '         "--rules", str(VARIANT_PAGE_RULES), "--open-rule", VARIANT_PAGE_RULE,\n',
        ),
    ],
    'conf/panels.config': [
        (
            'f2054ef5',
            '0cf6ec75',
        ),
    ],
    'tests/test_constructed_case.py': [
        (
            'VARIANT_FLANK = evidence_rules.needed(evidence_rules.load(REPO / "assets" / "al_evidence_rules.tsv"),\n'
            '                                      maker.VARIANT_PAGE_RULE)',
            'VARIANT_FLANK = small_variant_assets.Rules(maker.VARIANT_PAGE_RULES).integer(\n'
            '    *maker.VARIANT_PAGE_RULE.split("/"))',
        ),
        (
            'import evidence_rules  # noqa: E402\n',
            'import evidence_rules  # noqa: E402\n'
            'import small_variant_assets  # noqa: E402\n',
        ),
    ],
    'tests/test_igv_variant_pages.py': [
        (
            '  3. the row is one a step may ask for, the           bin/evidence_rules.py,\n'
            "     repository's table holds it, and a page holds     assets/al_evidence_rules.tsv,\n"
            '     what it opens with                                nextflow.config\n',
            '  3. the row stands in the rules table of the         assets/small_variant_rules.tsv,\n'
            '     small-variant path and not in that of the         assets/al_evidence_rules.tsv,\n'
            '     panel, and a page holds what it opens with        nextflow.config\n',
        ),
        (
            'RULES = REPO / "assets" / "al_evidence_rules.tsv"\n',
            'PANEL_RULES = REPO / "assets" / "al_evidence_rules.tsv"\n'
            'RULES = REPO / "assets" / "small_variant_rules.tsv"\n',
        ),
        (
            'import report_inputs  # noqa: E402\n',
            'import report_inputs  # noqa: E402\n'
            'import small_variant_assets  # noqa: E402\n',
        ),
        (
            'RULE = "igv_variant_open_flank_bp"',
            'RULE = "igv_pages/open_flank_bp"',
        ),
        (
            '    rules = evidence_rules.load(RULES)\n'
            '    opens = rules.get(RULE)\n',
            '    rules = evidence_rules.load(PANEL_RULES)\n'
            '    opens = small_variant_assets.Rules(RULES).integer(*RULE.split("/"))\n',
        ),
        (
            '        code, said = tool(common + ["--out-dir", tmp / "one"])\n',
            '        code, said = tool([PANEL_RULES if a == RULES else a for a in common]\n'
            '                          + ["--out-dir", tmp / "one"])\n',
        ),
        (
            '        code, said = tool(common + ["--open-rule", "made_up_rule", "--out-dir", tmp / "three"])\n'
            '        check("1 a row the rules table does not hold stops the tool, by name",\n'
            '              code == 1 and "no rule \'made_up_rule\'" in said, said[-300:])\n',
            '        code, said = tool([PANEL_RULES if a == RULES else a for a in common]\n'
            '                          + ["--open-rule", "made_up_rule", "--out-dir", tmp / "three"])\n'
            '        check("1 a row the rules table of the panel does not hold stops the tool, by name",\n'
            '              code == 1 and "no rule \'made_up_rule\'" in said, said[-300:])\n'
            '        code, said = tool(common + ["--open-rule", "igv_pages/made_up", "--out-dir", tmp / "three"])\n'
            '        check("1 a row the rules table of the small variants does not hold stops it as well",\n'
            '              code == 1 and "no row for rule igv_pages, key made_up" in said, said[-300:])\n',
        ),
        (
            '        narrow.write_text(RULES.read_text().replace(f"{RULE}\\t{opens}\\t", f"{RULE}\\t{FLANKING}\\t"))\n',
            '        row = RULE.replace("/", "\\t")\n'
            '        narrow.write_text(RULES.read_text().replace(f"{row}\\t{opens}\\t", f"{row}\\t{FLANKING}\\t"))\n',
        ),
        (
            '    check("3 the row is one a step may ask for, and the other steps read the table as before",\n'
            '          RULE in evidence_rules.OPTIONAL and RULE not in evidence_rules.REQUIRED)\n',
            '    check("3 the rules table of the panel holds one row on pages, that of the junctions and "\n'
            '          "duplications: a change to the row of the variant pages runs no step of the "\n'
            '          "rearrangements again",\n'
            '          [name for name in rules if name.startswith("igv_")] == [JUNCTION_RULE]\n'
            '          and [name for name in evidence_rules.OPTIONAL if name.startswith("igv_")] == [JUNCTION_RULE])\n',
        ),
        (
            '    check("5 the rules table of the panel is an input of the step, in a folder of its own, and "\n',
            '    check("5 the rules table of the small variants is an input of the step, in a folder of its own, and "\n',
        ),
        (
            '          "igv_page_parts.py and evidence_rules.py" in module)\n',
            '          "igv_page_parts.py and evidence_rules.py and\\n    # small_variant_assets.py" in module)\n',
        ),
        (
            '    check("6 the step gets the rules table of the sample\'s panel, the builder\'s folder and "\n'
            '          "the asset tables of the report",\n'
            '          "file(params.panels[meta.panel].evidence_rules, checkIfExists: true)" in block\n',
            '    check("6 the step gets the rules table of the small variants, the builder\'s folder and "\n'
            '          "the asset tables of the report",\n'
            '          "file(params.small_variant_rules, checkIfExists: true)" in block\n'
            '          and "evidence_rules" not in block\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_page_rule_table_v1', '.pageruletable.bak', EDITS))
