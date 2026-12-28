#!/usr/bin/env python3
"""
Corrected words of the pharmacogenomic entries.

The table of the entries is generated from the panel bundle and is not edited.
bin/pgx_entries.py reads assets/pgx_entry_corrections.tsv and puts the corrected
words in place of those of the design; it stops where the design no longer says
what a row replaces.
"""

import sys

import patchlib

EDITS = {
    'bin/pgx_entries.py': [
        (
            '__version__ = "0.1.0"\n',
            '__version__ = "0.2.0"\n',
        ),
        (
            'def make(sample, entries, groups, table_rows, positions, implications, pending, rules, words):\n',
            'def correct(entries, corrections):\n'
            '    """Puts the corrected words in place of those of the panel design."""\n'
            '    known = {e["symbol"]: e for e in entries}\n'
            '    for c in corrections:\n'
            '        if c["entry"] not in known or c["column"] not in CORRECTED:\n'
            '            raise calls.PrepError(f"corrections: {c[\'entry\']}, {c[\'column\']}: no such entry, or not one of {\', \'.join(CORRECTED)}")\n'
            '        if known[c["entry"]][c["column"]] != c["design"]:\n'
            '            raise calls.PrepError(f"corrections: {c[\'entry\']}, {c[\'column\']}: the panel\'s table no longer says {c[\'design\']!r}")\n'
            '        known[c["entry"]][c["column"]] = c["text"]\n'
            '\n'
            '\n'
            'def make(sample, entries, groups, table_rows, positions, implications, pending, rules, words):\n',
        ),
        (
            'ANY, EMPTY, NOT_STATED = "any", ".", "not stated"\n',
            'ANY, EMPTY, NOT_STATED = "any", ".", "not stated"\n'
            'CORRECTED = ("key_variants", "evidence")    # the columns a correction may name\n',
        ),
        (
            '    ap.add_argument("--named-positions", required=True, type=Path)\n',
            '    ap.add_argument("--corrections", type=Path, help="words of the table of the entries the laboratory has corrected")\n'
            '    ap.add_argument("--named-positions", required=True, type=Path)\n',
        ),
        (
            '        known = {e["symbol"]: e for e in entries}\n'
            '        named = ',
            '        if args.corrections:\n'
            '            correct(entries, calls.read_tsv(args.corrections, ("entry", "column", "design", "text", "why")))\n'
            '        known = {e["symbol"]: e for e in entries}\n'
            '        named = ',
        ),
    ],
    'modules/local/pgx_entries.nf': [
        (
            '    path  named_positions\n',
            '    path  corrections\n'
            '    path  named_positions\n',
        ),
        (
            '        --named-positions ${named_positions} \\\\\n',
            '        --corrections     ${corrections} \\\\\n'
            '        --named-positions ${named_positions} \\\\\n',
        ),
    ],
    'subworkflows/local/pharmacogenomics.nf': [
        (
            '        rules, file(params.pgx_entry_rules, checkIfExists: true), pending, named,\n',
            '        rules, file(params.pgx_entry_rules, checkIfExists: true), pending,\n'
            '        file(params.pgx_entry_corrections, checkIfExists: true), named,\n',
        ),
    ],
    'nextflow.config': [
        (
            '    pgx_named_positions       = "${projectDir}/assets/pgx_named_positions.tsv"\n',
            '    pgx_entry_corrections     = "${projectDir}/assets/pgx_entry_corrections.tsv"\n'
            '    pgx_named_positions       = "${projectDir}/assets/pgx_named_positions.tsv"\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'pgx_entry_corrections_v1', '.pgxentrycorrections.bak', EDITS))
