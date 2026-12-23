#!/usr/bin/env python3
"""
The pictures of the copy number hypotheses are wired into the pipeline.

  subworkflows/local/copy_number.nf
      COPY_NUMBER_PLOT after the fit, for every sample of a panel that asks
      for the copy number steps; behind params.copy_number_plots.
  conf/modules.config
      The pictures are published with the tables of the sample.
  nextflow.config
      copy_number_plots = true.

New files of the same commit: bin/copy_number_plot.py,
modules/local/copy_number_plot.nf, tests/test_copy_number_plot.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [("    withName: 'COPY_NUMBER_BINS|COPY_NUMBER_ALLELES|COPY_NUMBER_FIT' {\n", "    withName: 'COPY_NUMBER_BINS|COPY_NUMBER_ALLELES|COPY_NUMBER_FIT|COPY_NUMBER_PLOT' {\n")], 'nextflow.config': [('    copy_number               = true\n    // Reference files, pinned by checksum: the 1 Mb bin table, the site list\n', '    copy_number               = true\n    // One picture per hypothesis (measured values, with what the hypothesis\n    // predicts drawn over them). false: the tables only.\n    copy_number_plots         = true\n    // Reference files, pinned by checksum: the 1 Mb bin table, the site list\n')], 'subworkflows/local/copy_number.nf': [("include { COPY_NUMBER_FIT              } from '../../modules/local/copy_number_fit.nf'\ninclude { panelPath                    } from './utils.nf'\n", "include { COPY_NUMBER_FIT              } from '../../modules/local/copy_number_fit.nf'\ninclude { COPY_NUMBER_PLOT             } from '../../modules/local/copy_number_plot.nf'\ninclude { panelPath                    } from './utils.nf'\n"), ('\n    emit:\n', '\n    // One picture per hypothesis: the measured values with what the\n    // hypothesis predicts drawn over them. Its own switch.\n    plots = Channel.empty()\n    if (params.copy_number_plots) {\n        COPY_NUMBER_PLOT(\n            COPY_NUMBER_FIT.out.index\n                .join(COPY_NUMBER_FIT.out.hypotheses,  by: 0)\n                .join(COPY_NUMBER_FIT.out.calibration, by: 0)\n                .join(COPY_NUMBER_BINS.out.bins,       by: 0)\n                .join(COPY_NUMBER_ALLELES.out.counts,  by: 0)\n                .map { meta, index, files, calibration, bins, two_read, sites ->\n                    tuple(meta.panel, meta, index, files, calibration, bins, two_read, sites) }\n                .combine(COPY_NUMBER_EXCLUDED_WINDOWS.out.table, by: 0)\n                .map { _panel, meta, index, files, calibration, bins, two_read, sites, windows ->\n                    tuple(meta, index, files, calibration, bins, two_read, sites, windows) },\n            rules\n        )\n        plots = COPY_NUMBER_PLOT.out.plots\n    }\n\n    emit:\n'), ('    record      = COPY_NUMBER_FIT.out.record\n}\n', '    record      = COPY_NUMBER_FIT.out.record\n    plots       = plots\n}\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "wire_copy_number_plots_v1", ".cnplot.bak", EDITS))
