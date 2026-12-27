#!/usr/bin/env python3
"""
On paper a badge of the final report keeps its colour, a heading stays with
its table and the line of the values in force is not cut in two.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/css/report.css': [
        (
            '  .final h3 { break-after: avoid; }\n',
            '  /* a badge keeps its colour on paper, and a heading its table */\n'
            '  .final .badge, .final-table th { -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n'
            '  .final h3, .final-excluded-title, .final-view { break-after: avoid; break-inside: avoid; }\n',
        ),
    ],
    'bin/report_builder/templates/final_report.html.j2': [
        (
            '  @page { size: A4; margin: 10mm; }\n'
            '  @media print { body { margin: 0; max-width: none; } h2 { break-after: avoid; } tr { break-inside: avoid; } }\n',
            '  @page { size: A4; margin: 10mm; }\n'
            '  .badge, th { -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n'
            '  p.view { break-after: avoid; break-inside: avoid; }\n'
            '  @media print { body { margin: 0; max-width: none; } h2 { break-after: avoid; } tr { break-inside: avoid; } }\n',
        ),
    ],
    'tests/test_report_engine.py': [
        (
            ' 17. a table without rows                          written and read back\n'
            '\n',
            ' 17. a table without rows                          written and read back\n'
            'A printed cell\n'
            '--------------\n'
            ' 18. where a line of it may break                  after a mark inside a long\n'
            '                                                   identifier, never inside a\n'
            '                                                   word of the language; the\n'
            '                                                   page and Python the same\n'
            '\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'final_report_print_v1', '.finalreportprint.bak', EDITS))
