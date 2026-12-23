#!/usr/bin/env python3
"""
The copy number steps name the scripts that their commands import.

Nextflow makes the scripts of bin/ part of a task's hash only where the text
of the task names them, and only if they are executable. A script that is
imported by the command and not named is no part of the hash: after a change
in it, a resumed run takes the old result from the cache. Shown on a scratch
project; found when the correction of the karyotype line (a change in
copy_number_karyotype.py alone) would not have run the fit again.

  modules/local/copy_number_bins.nf        (2 processes)
  modules/local/copy_number_alleles.nf     (2 processes)
  modules/local/copy_number_fit.nf
  modules/local/copy_number_plot.nf
  modules/local/copy_number_select.nf
  modules/local/copy_number_crosscheck.nf
      A comment in the task script names every script that the command
      imports, directly or through another. The commands are unchanged.

New file of the same commit: tests/test_task_hash_names_helpers.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'modules/local/copy_number_alleles.nf': [('\n    copy_number_alleles.py count \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_bins.py copy_number_tables.py\n    copy_number_alleles.py count \\\\\n'), ('\n    copy_number_alleles.py windows \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_bins.py copy_number_tables.py\n    copy_number_alleles.py windows \\\\\n')], 'modules/local/copy_number_bins.nf': [('\n    copy_number_bins.py count \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_tables.py\n    copy_number_bins.py count \\\\\n'), ('\n    copy_number_bins.py candidates \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_tables.py\n    copy_number_bins.py candidates \\\\\n')], 'modules/local/copy_number_crosscheck.nf': [('\n    copy_number_crosscheck.py \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_karyotype.py copy_number_tables.py\n    copy_number_crosscheck.py \\\\\n')], 'modules/local/copy_number_fit.nf': [('\n    copy_number_fit.py \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_engine.py copy_number_karyotype.py copy_number_alleles.py copy_number_bins.py copy_number_tables.py\n    copy_number_fit.py \\\\\n')], 'modules/local/copy_number_plot.nf': [('\n    copy_number_plot.py \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_karyotype.py copy_number_tables.py\n    copy_number_plot.py \\\\\n')], 'modules/local/copy_number_select.nf': [('\n    copy_number_select.py \\\\\n', '\n    # Scripts that the command below imports. Named here so that a change in\n    # one of them runs this step again on resume (a task is run again only\n    # for the scripts of bin/ that its text names):\n    #   copy_number_tables.py\n    copy_number_select.py \\\\\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "copy_number_steps_name_helpers_v1", ".prehelpers.bak", EDITS))
