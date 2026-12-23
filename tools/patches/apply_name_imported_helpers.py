#!/usr/bin/env python3
"""
The nine processes of earlier phases name the scripts that their commands
import, so that a change in one of them runs the step again on resume.

Nextflow makes a script of bin/ part of a task's hash only where the text of
the task script names it as a word of its own, and only if the file is
executable. Nine processes imported a script of bin/ that their task script
did not name: after a change in that script, a resumed run would have served
the old result. Decided by the laboratory on 23 Dec 2026: correct them.

  modules/local/annotate_al_fusions.nf, filter_al_report.nf,
  focal_intragenic_dup.nf, focal_tandem_dup.nf, gene_cnv.nf,
  panel_consistency.nf
      a comment in the task script names panel_labels.py
  modules/local/label_small_variants.nf
      names filter_al_somatic_candidates.py and panel_labels.py
  modules/local/pgx_engine_facts.nf
      names pgx_prepare_calls.py and sex_table.py
  modules/local/pharmacogenomics.nf
      names sex_table.py

  The commands themselves are the same text as before. The stub blocks are
  not changed. The stub of the panel consistency module holds the same lines
  as its task script; the comment goes into the task script only.

  tests/test_task_hash_names_helpers.py
      The list of open processes is empty and its ceiling is zero: every
      process must name what it imports.

Not done by this script: bin/panel_labels.py and bin/sex_table.py are made
executable (mode 755) in the same commit. A patch of text cannot set a mode;
without it Nextflow leaves the two files out of the hash even when named.

Effect on a resumed run: the task text of the nine processes changes, so
each runs again once, and with it the steps that read its output.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'modules/local/annotate_al_fusions.nf': [('    """\n    annotate_al_fusions.py \\\\\n', '    """\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   panel_labels.py\n    annotate_al_fusions.py \\\\\n')], 'modules/local/filter_al_report.nf': [('    """\n    filter_al_somatic_candidates.py \\\\\n', '    """\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   panel_labels.py\n    filter_al_somatic_candidates.py \\\\\n')], 'modules/local/focal_intragenic_dup.nf': [('    """\n    call_intragenic_dup.py \\\\\n', '    """\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   panel_labels.py\n    call_intragenic_dup.py \\\\\n')], 'modules/local/focal_tandem_dup.nf': [('    """\n    call_tandem_dup.py \\\\\n', '    """\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   panel_labels.py\n    call_tandem_dup.py \\\\\n')], 'modules/local/gene_cnv.nf': [('    """\n    call_gene_cnv.py \\\\\n', '    """\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   panel_labels.py\n    call_gene_cnv.py \\\\\n')], 'modules/local/label_small_variants.nf': [('\n    label_small_variants.py \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   filter_al_somatic_candidates.py panel_labels.py\n    label_small_variants.py \\\\\n')], 'modules/local/panel_consistency.nf': [('    // placeholder inside its folder; compare the last path element.\n    def window_arg  = windows.toString().tokenize(\'/\').last()         != \'NO_FILE\' ? "--anchor-windows ${windows}"          : \'\'\n    def gene_arg    = gene_model.toString().tokenize(\'/\').last()      != \'NO_FILE\' ? "--gene-model ${gene_model}"           : \'\'\n    def hgene_arg   = hg38_gene_model.toString().tokenize(\'/\').last() != \'NO_FILE\' ? "--hg38-gene-model ${hg38_gene_model}" : \'\'\n    def targets_arg = targets.toString().tokenize(\'/\').last()         != \'NO_FILE\' ? "--targets ${targets}"                 : \'\'\n    def lesion_arg  = lesion_targets.toString().tokenize(\'/\').last()  != \'NO_FILE\' ? "--lesion-targets ${lesion_targets}"   : \'\'\n    def except_arg  = exceptions.toString().tokenize(\'/\').last()      != \'NO_FILE\' ? "--exceptions ${exceptions}"           : \'\'\n    """\n    set -euo pipefail\n\n    check_panel_consistency.py \\\\\n        --panel ${panel} \\\\\n        --disease-scope ${scope} \\\\\n        --t2t-chr ${t2t_chr} \\\\\n        --t2t-nc ${t2t_nc} \\\\\n        --hg38 ${hg38} \\\\\n        ${gene_arg} ${hgene_arg} ${targets_arg} \\\\\n        --dictionary-table ${dictionary} \\\\\n        --anchors ${anchors} \\\\\n        ${lesion_arg} ${except_arg} \\\\\n', '    // placeholder inside its folder; compare the last path element.\n    def window_arg  = windows.toString().tokenize(\'/\').last()         != \'NO_FILE\' ? "--anchor-windows ${windows}"          : \'\'\n    def gene_arg    = gene_model.toString().tokenize(\'/\').last()      != \'NO_FILE\' ? "--gene-model ${gene_model}"           : \'\'\n    def hgene_arg   = hg38_gene_model.toString().tokenize(\'/\').last() != \'NO_FILE\' ? "--hg38-gene-model ${hg38_gene_model}" : \'\'\n    def targets_arg = targets.toString().tokenize(\'/\').last()         != \'NO_FILE\' ? "--targets ${targets}"                 : \'\'\n    def lesion_arg  = lesion_targets.toString().tokenize(\'/\').last()  != \'NO_FILE\' ? "--lesion-targets ${lesion_targets}"   : \'\'\n    def except_arg  = exceptions.toString().tokenize(\'/\').last()      != \'NO_FILE\' ? "--exceptions ${exceptions}"           : \'\'\n    """\n    set -euo pipefail\n\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   panel_labels.py\n    check_panel_consistency.py \\\\\n        --panel ${panel} \\\\\n        --disease-scope ${scope} \\\\\n        --t2t-chr ${t2t_chr} \\\\\n        --t2t-nc ${t2t_nc} \\\\\n        --hg38 ${hg38} \\\\\n        ${gene_arg} ${hgene_arg} ${targets_arg} \\\\\n        --dictionary-table ${dictionary} \\\\\n        --anchors ${anchors} \\\\\n        ${lesion_arg} ${except_arg} \\\\\n')], 'modules/local/pgx_engine_facts.nf': [("\n    cat > engine_facts.sh <<'EOS'\n", "\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   pgx_prepare_calls.py sex_table.py\n    cat > engine_facts.sh <<'EOS'\n")], 'modules/local/pharmacogenomics.nf': [('    set -euo pipefail\n    mkdir -p ${meta.id}.pgx_engine\n', '    set -euo pipefail\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   sex_table.py\n    mkdir -p ${meta.id}.pgx_engine\n')], 'tests/test_task_hash_names_helpers.py': [('OPEN lists the processes that do not meet this yet. It may only become\nshorter: a process that is not listed must pass, and a listed process that\npasses must be taken off the list.\n', 'OPEN lists the processes that do not meet this. It is empty since the nine\nprocesses of earlier phases were corrected, and its ceiling is zero: every\nprocess must pass.\n'), ('# Processes whose task script does not yet name every script that its command imports.\n# Found on 23 Dec 2026 when the copy number steps were corrected; these belong to earlier\n# phases and are left as they are until their correction is decided (it runs each of them\n# again once on the next resume).\nOPEN = {\n    "ANNOTATE_AL_FUSIONS", "FILTER_AL_REPORT", "FOCAL_INTRAGENIC_DUP", "FOCAL_TANDEM_DUP", "GENE_CNV",\n    "LABEL_SMALL_VARIANTS", "PANEL_CONSISTENCY", "PGX_ENGINE_FACTS", "PHARMACOGENOMICS",\n}\nOPEN_CEILING = 9\n', "# Processes whose task script does not name every script that its command imports. Nine\n# processes of earlier phases were found on 23 Dec 2026 when the copy number steps were\n# corrected, and were corrected the same day on the laboratory's decision (each ran again\n# once on the next resume). None is left, and none may be added.\nOPEN = set()\nOPEN_CEILING = 0\n")]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "name_imported_helpers_v1", ".prenames.bak", EDITS))
