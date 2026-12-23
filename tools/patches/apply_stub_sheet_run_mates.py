#!/usr/bin/env python3
"""
Stub run: two samples of each panel and enrichment, so the steps that need run-mates run.

  Laboratory decision of 23 Dec 2026. The stub sheet had one sample of each
  legacy panel and two of aWGS_AL_v2 with two different enrichments. A step
  that reads a sample against its run-mates (the gene-level copy number
  step, and the step that puts the junctions beside its segments) runs only
  for a sample with another sample of the same panel and enrichment in the
  run, so the stub run never reached those steps. A fault in the module of
  the gene-level step went unseen through six commits for that reason
  (corrected in 73dc3f3).

  tests/sample_sheet_stub.csv
      Three rows: a second sample of AML, of ALL, and of aWGS_AL_v2 with
      the rev 5.2 enrichment. Seven samples.

  tests/test_stub_sheet.py (new, 9 checks)
      Every panel of the sheet has two samples of one enrichment; every
      panel of conf/panels.config is in the sheet. Fails on the sheet as it
      was (three panels).

  .github/workflows/stub-run.yml
      The head says what the sheet holds and why.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'.github/workflows/stub-run.yml': [('#              block, on tests/sample_sheet_stub.csv: one sample on each\n#              legacy panel and two on aWGS_AL_v2 (rev 5.2 and rev 5.1\n#              enrichment). The launch-time checks are real: panel files and\n', '#              block, on tests/sample_sheet_stub.csv: two samples on each\n#              legacy panel and on aWGS_AL_v2 with the rev 5.2 enrichment,\n#              and one on aWGS_AL_v2 with the rev 5.1 enrichment. Two samples\n#              of one panel and enrichment are what the steps that read a\n#              sample against its run-mates need; with one, the run never\n#              reaches them (tests/test_stub_sheet.py holds the sheet to\n#              that). The launch-time checks are real: panel files and\n')], 'tests/sample_sheet_stub.csv': [('STUB_AML,tests/refs/stub.bam,AML,full,stub,,,,\nSTUB_ALL,tests/refs/stub.bam,ALL,full,stub,,,,F\nSTUB_AL_V2,tests/refs/stub.bam,AL_v2,full,stub,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,tests/refs/minknow_report_stub.json,male\nSTUB_AL_V2_REV51,tests/refs,AL_v2,full,stub enriched with the rev 5.1 BED; input given as a folder,4297f09f,,,\n', 'STUB_AML,tests/refs/stub.bam,AML,full,stub,,,,\nSTUB_AML_2,tests/refs/stub.bam,AML,full,stub; a run-mate of STUB_AML,,,,\nSTUB_ALL,tests/refs/stub.bam,ALL,full,stub,,,,F\nSTUB_ALL_2,tests/refs/stub.bam,ALL,full,stub; a run-mate of STUB_ALL,,,,F\nSTUB_AL_V2,tests/refs/stub.bam,AL_v2,full,stub,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,tests/refs/minknow_report_stub.json,male\nSTUB_AL_V2_2,tests/refs/stub.bam,AL_v2,full,stub; a run-mate of STUB_AL_V2,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,tests/refs/minknow_report_stub.json,male\nSTUB_AL_V2_REV51,tests/refs,AL_v2,full,stub enriched with the rev 5.1 BED; input given as a folder,4297f09f,,,\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "stub_sheet_run_mates_v1", ".prepair.bak", EDITS))
