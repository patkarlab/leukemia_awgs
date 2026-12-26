#!/usr/bin/env python3
"""
apply_constructed_case_variant_pages.py

tests/test_constructed_case.py: the stored example now holds the IGV pages
of the rows of its clinical table of small variants. They open by a rules
row of their own (igv_variant_open_flank_bp) and lie on the made-up genome
of the copy number part, not on the made-up reference of the junctions.
The checks of the pages held every page to the row and the reference of
the junction pages; each page is now held to its own.
"""

import sys

import patchlib

EDITS = {
    'tests/test_constructed_case.py': [
        (
            'ADDRESS = re.compile(rb"https?://")\n',
            '# The pages of the rows of the clinical table of small variants open by a\n'
            '# row of their own, and lie on the made-up genome of the copy number part.\n'
            'VARIANT_FLANK = evidence_rules.needed(evidence_rules.load(REPO / "assets" / "al_evidence_rules.tsv"),\n'
            '                                      maker.VARIANT_PAGE_RULE)\n'
            'ADDRESS = re.compile(rb"https?://")\n',
        ),
        (
            '          and len([n for n in pages if n.startswith(f"{TOP}/report/")]) >= 4, str(len(pages)))\n',
            '          and len([n for n in pages if n.startswith(f"{TOP}/report/")]) >= 4, str(len(pages)))\n'
            '    of_variants = [n for n in pages if "/variants/" in n]\n'
            '    check("11 (among them the pages of the rows of the clinical table of small variants, as "\n'
            '          "drawn and inside the report)",\n'
            '          len([n for n in of_variants if n.startswith(f"{TOP}/published/igv_pages/")]) >= 2\n'
            '          and len([n for n in of_variants if n.startswith(f"{TOP}/report/igv/variants/")]) >= 2\n'
            '          and VARIANT_FLANK != OPEN_FLANK, str(len(of_variants)))\n',
        ),
        (
            '    for name, text in pages.items():\n'
            '        for _session, _track, header in igv_page_parts.alignment_headers(text):\n',
            '    for name, text in pages.items():\n'
            '        flank = VARIANT_FLANK if name in of_variants else OPEN_FLANK\n'
            '        reference = maker.CN_BUILD if name in of_variants else maker.REFERENCE\n'
            '        for _session, _track, header in igv_page_parts.alignment_headers(text):\n',
        ),
        (
            '                    or int(found.group(3)) - int(found.group(2)) < 2 * OPEN_FLANK:\n',
            '                    or int(found.group(3)) - int(found.group(2)) < 2 * flank:\n',
        ),
        (
            '        if igv_page_parts.OPEN_AT_MARK not in text or f"var flank = {OPEN_FLANK};" not in text:\n',
            '        if igv_page_parts.OPEN_AT_MARK not in text or f"var flank = {flank};" not in text:\n',
        ),
        (
            '        if f"[{maker.REFERENCE}]" not in text:\n',
            '        if f"[{reference}]" not in text:\n',
        ),
        (
            '    check("11 every session opens with the bases of the repository\'s rules row on each side",\n',
            '    check("11 every session opens with the bases of its row of the repository\'s rules table on "\n'
            '          "each side: the pages of small variants by their own row",\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'constructed_case_variant_pages_v1', '.casevariantpages.bak', EDITS))
