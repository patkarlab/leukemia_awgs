#!/usr/bin/env python3
"""
Lint: two subworkflows call a closure the way the linter reads it.

The linter of Nextflow 25.10 reported 7 errors in two files:
subworkflows/local/copy_state.nf and subworkflows/local/pgx_depth_facts.nf
each hold a closure in a variable and called it by its name, which the
linter reads as a function that is not defined. The pipeline ran both as
written. The closures are now called with .call(), which does the same;
no channel, input or output changes.

The errors date from the copy number phase. The lint line reported with
each commit since then was the last line of the linter's summary ("74
files had no errors") and left out the line before it ("2 files had 7
errors"). With this commit the summary has one line: 76 files had no
errors.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'subworkflows/local/copy_state.nf': [("    COPY_STATE_PHARMACOGENOMICS(with_state(pgx_table, 'pgx_genes_hg38'), rules, complement)\n    COPY_STATE_GERMLINE_CANDIDATES(with_state(germline_table, null), rules, complement)\n", "    // Called with .call(): the linter reads a closure called by its name as a\n    // function that is not defined.\n    COPY_STATE_PHARMACOGENOMICS(with_state.call(pgx_table, 'pgx_genes_hg38'), rules, complement)\n    COPY_STATE_GERMLINE_CANDIDATES(with_state.call(germline_table, null), rules, complement)\n"), ("        with_state(gene_table.filter { meta, _table -> params.panels[meta.panel]?.gene_cnv_rules }, 'hg38'),\n", "        with_state.call(gene_table.filter { meta, _table -> params.panels[meta.panel]?.gene_cnv_rules }, 'hg38'),\n")], 'subworkflows/local/pgx_depth_facts.nf': [('\n    def by_id = { channel -> channel.map { meta, table -> tuple(meta.id, table) } }\n', '\n    // Called with .call(): the linter reads a closure called by its name as a\n    // function that is not defined.\n    def by_id = { channel -> channel.map { meta, table -> tuple(meta.id, table) } }\n'), ('            .join(by_id(gene_table),     by: 0, remainder: true)\n            .join(by_id(segments),       by: 0, remainder: true)\n            .join(by_id(junctions),      by: 0, remainder: true)\n            .join(by_id(junction_depth), by: 0, remainder: true)\n', '            .join(by_id.call(gene_table),     by: 0, remainder: true)\n            .join(by_id.call(segments),       by: 0, remainder: true)\n            .join(by_id.call(junctions),      by: 0, remainder: true)\n            .join(by_id.call(junction_depth), by: 0, remainder: true)\n')], 'tests/test_copy_state.py': [('      "COPY_STATE_PHARMACOGENOMICS(with_state(pgx_table, \'pgx_genes_hg38\'), rules, complement)" in sub and\n', '      "COPY_STATE_PHARMACOGENOMICS(with_state.call(pgx_table, \'pgx_genes_hg38\'), rules, complement)" in sub and\n'), ('      "COPY_STATE_GERMLINE_CANDIDATES(with_state(germline_table, null), rules, complement)" in sub and\n', '      "COPY_STATE_GERMLINE_CANDIDATES(with_state.call(germline_table, null), rules, complement)" in sub and\n'), ('      "with_state(gene_table.filter { meta, _table -> params.panels[meta.panel]?.gene_cnv_rules }, \'hg38\')" in sub\n', '      "with_state.call(gene_table.filter { meta, _table -> params.panels[meta.panel]?.gene_cnv_rules }, \'hg38\')" in sub\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "closure_calls_v1", ".closurecalls.bak", EDITS))
