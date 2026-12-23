#!/usr/bin/env python3
"""
Gene-level copy number: a panel without a rules table runs the step as it was, in the pipeline too.

  Correction of a fault of the first step of the gene-level fixes. The
  module handed the option --rules-table to the step for every panel,
  also for a panel whose block names no rules table: the placeholder was
  then taken for a table, and the task stopped with an error ("the header
  must be key value status basis source note"). No table was written
  wrongly: the task of a legacy panel could not finish.

  Cause. The rules table is staged into a folder (stageAs: 'rules/*'), and
  Nextflow gives such an input the folder as part of its name: rules.name
  is 'rules/NO_FILE', never 'NO_FILE'. The module compared rules.name with
  the placeholder. The other modules read the last part of the path; this
  one now does too, for the rules table and for the table of reference
  transcripts, in the task script and in the stub.

  Why it was not seen. The script without the option was tested and its
  tables are pinned; the module was not run for a legacy panel. The stub
  run has no two samples of one panel and enrichment, so it never reaches
  the gene-level step; the pipeline runs since that commit were all of the
  panel with a rules table.

  modules/local/gene_cnv.nf
      with_rules reads the last part of the path; rules_arg and
      transcripts_arg follow it; the stub the same.

  tests/test_placeholder_inputs.py (new, 37 checks)
      For every process: an input that is staged into a folder is not read
      by .name, .getName(), .fileName or .simpleName. Fails on the module
      as it was (two inputs), passes on every other module.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'modules/local/gene_cnv.nf': [("    def rules_arg = rules.name != 'NO_FILE'\n", "    //\n    // An input that is staged into a folder carries the folder in its name\n    // (rules/NO_FILE), so the placeholder is read by the last part of the\n    // path, as the other modules do (tests/test_placeholder_inputs.py).\n    def with_rules = rules.toString().tokenize('/').last() != 'NO_FILE'\n    def rules_arg = with_rules\n"), ("    def transcripts_arg = (rules.name != 'NO_FILE' && transcripts.name != 'NO_FILE')\n", "    def transcripts_arg = (with_rules && transcripts.toString().tokenize('/').last() != 'NO_FILE')\n"), ("    def with_rules = rules.name != 'NO_FILE'\n", "    def with_rules = rules.toString().tokenize('/').last() != 'NO_FILE'\n")]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "gene_cnv_placeholder_name_v1", ".preplc.bak", EDITS))
