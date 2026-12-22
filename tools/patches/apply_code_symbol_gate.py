#!/usr/bin/env python3
"""
apply_code_symbol_gate.py

Wire the code-symbol gate into the pipeline.

What
----
  * subworkflows/local/panel_gate.nf: CODE_SYMBOLS runs once per run on
    bin/, modules/, subworkflows/, workflows/ (gene symbols, sample
    labels, case wording) and tests/ (sample labels and case wording
    only). The samples are released when it and the panel checks have
    passed. skip_panel_consistency skips both, as before.
  * nextflow.config: params.code_scan_patterns and
    params.code_symbol_exceptions name the two tables.

The module (modules/local/code_symbols.nf), the script
(bin/check_code_symbols.py) and the tables are new files of the same
commit.

Usage
-----
    python3 tools/patches/apply_code_symbol_gate.py --check
    python3 tools/patches/apply_code_symbol_gate.py
    python3 tools/patches/apply_code_symbol_gate.py --revert

Backup: <file>.codegate.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('    }\n    // Enrichment BED: the measurements and the per-sample record sit beside\n', '    }\n    // Code-symbol gate: its report, with the run\'s other records.\n    withName: CODE_SYMBOLS {\n        publishDir = [ path: { "${params.outdir}/pipeline_info/code_symbols" }, mode: \'copy\',\n                       pattern: \'code_symbols.{tsv,txt}\' ]\n    }\n    // Enrichment BED: the measurements and the per-sample record sit beside\n')], 'nextflow.config': [('    panel_consistency_exceptions = "${projectDir}/assets/panel_consistency_exceptions.tsv"\n    // Single-gene deletions that are findings in their own right. The\n', '    panel_consistency_exceptions = "${projectDir}/assets/panel_consistency_exceptions.tsv"\n    // The code-symbol gate (bin/check_code_symbols.py): what it looks for\n    // besides the gene symbols of the panel tables, and the accepted hits.\n    code_scan_patterns     = "${projectDir}/assets/code_scan_patterns.tsv"\n    code_symbol_exceptions = "${projectDir}/assets/code_symbol_exceptions.tsv"\n    // Single-gene deletions that are findings in their own right. The\n')], 'subworkflows/local/panel_gate.nf': [("include { PANEL_CONSISTENCY } from '../../modules/local/panel_consistency.nf'\n\n", "include { PANEL_CONSISTENCY } from '../../modules/local/panel_consistency.nf'\ninclude { CODE_SYMBOLS      } from '../../modules/local/code_symbols.nf'\n\n"), ('            .map { _panels -> true }\n        released = samples\n', '            .map { _panels -> true }\n\n        // The code of the pipeline names no gene, sample or case. Checked\n        // once per run; the samples wait for it as they wait for the panels.\n        CODE_SYMBOLS(\n            [\'bin\', \'modules\', \'subworkflows\', \'workflows\'].collect { dir ->\n                file("${projectDir}/${dir}", type: \'dir\', checkIfExists: true) },\n            [file("${projectDir}/tests", type: \'dir\', checkIfExists: true)],\n            params.panels.values()\n                .findAll { block -> block.gene_model_t2t }\n                .collect { block -> file(block.gene_model_t2t, checkIfExists: true) }\n                .unique(),\n            file(params.al_fusion_dict,    checkIfExists: true),\n            file(params.al_fusion_anchors, checkIfExists: true),\n            params.al_lesion_targets\n                ? file(params.al_lesion_targets, checkIfExists: true)\n                : no_file,\n            file(params.code_scan_patterns,     checkIfExists: true),\n            file(params.code_symbol_exceptions, checkIfExists: true)\n        )\n        code_passed = CODE_SYMBOLS.out.report.map { _tsv -> true }\n\n        released = samples\n'), ('            .map { meta, inp, _passed -> tuple(meta, inp) }\n', '            .combine(code_passed)\n            .map { meta, inp, _passed, _code -> tuple(meta, inp) }\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "CODE_SYMBOLS", ".codegate.bak", EDITS))
