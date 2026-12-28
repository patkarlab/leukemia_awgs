#!/usr/bin/env python3
"""
Report: the tables of the pictures of the methylation tool are handed to the report step. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "workflows/al_awgs.nf": [
        ('''                               'final_sections', 'final_cells', 'karyotype_words'].collect { name ->
''',
         '''                               'final_sections', 'final_cells', 'karyotype_words',
                               'tool_pictures', 'flow_plots'].collect { name ->
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "Report: tables of the tool's pictures are inputs", ".Report: tables of the tool's pictures are inputs.bak", EDITS))
