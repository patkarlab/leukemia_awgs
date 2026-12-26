#!/usr/bin/env python3
"""
The test of the step that builds the report of a case counts the answers
file of the outside services as a file a table reads.

  tests/test_report_case_step.py
    - check 12 (every kind handed to the step is read by a table, and
      nothing is handed over that no table reads): a table can now have
      blocks (rule blocks of assets/report_forms.tsv), which name the kind
      of the answers file. That kind is read, like the kind of the row a
      choice starts on and of the pictures of rows.

Usage:
  python3 tools/patches/apply_report_case_step_blocks_kind.py --check
  python3 tools/patches/apply_report_case_step_blocks_kind.py
  python3 tools/patches/apply_report_case_step_blocks_kind.py --revert
"""

import sys

import patchlib

EDITS = {
    'tests/test_report_case_step.py': [
        (
            '    # the row a choice starts on, the pictures of rows, the tracks of a figure\n'
            '    for form in cfg.forms.values():\n'
            '        read.update(link["kind"] for link in (form["choice"], form["pictures"]) if link)\n',
            '    # the row a choice starts on, the pictures of rows, what the outside\n'
            '    # services said of the rows, the tracks of a figure\n'
            '    for form in cfg.forms.values():\n'
            '        read.update(link["kind"] for link in (form["choice"], form["pictures"], form["blocks"])\n'
            '                    if link)\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_case_step_blocks_kind_v1', '.report_case_step_blocks_kind.bak', EDITS))
