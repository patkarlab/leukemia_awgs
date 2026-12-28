#!/usr/bin/env python3
"""
The constructed example loses one chromosome as a whole, the one state of the
drawing of the laboratory it did not hold yet.
"""

import sys

import patchlib

EDITS = {
    'tools/make_report_example.py': [
        (
            '    # One copy more of chr8, two of chr14; 60 Mb of the long arm of chr5 lost, 6 Mb\n',
            '    # One copy more of chr8, two of chr14, one copy less of chr16; 60 Mb of the long arm of chr5 lost, 6 Mb\n',
        ),
        (
            '    cn = sim.copies(bins, male, {"chr8": 3, "chr14": 4}, [\n',
            '    cn = sim.copies(bins, male, {"chr8": 3, "chr14": 4, "chr16": 1}, [\n',
        ),
        (
            '            parts.append((ch, 0, length, {"chr8": 3, "chr14": 4}.get(ch, 2)))\n',
            '            parts.append((ch, 0, length, {"chr8": 3, "chr14": 4, "chr16": 1}.get(ch, 2)))\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'example_whole_loss_v1', '.examplewholeloss.bak', EDITS))
