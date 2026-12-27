#!/usr/bin/env python3
"""
A long name of an event wraps in the table of the rearrangements.

In one of three real reports a name of 26 characters without a space pushed
the last column 15 px out of view at 1440 px.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/css/report.css': [
        (
            '.ev-table td.ev-named { min-width: 10rem; }\n'
            '.ev-table .ev-igv { margin-top: 0.15rem; }\n',
            '.ev-table td.ev-named { min-width: 10rem; }\n'
            '.ev-table tbody strong { overflow-wrap: anywhere; }   /* a long name of an event or a gene wraps, so every column stays in view */\n'
            '.ev-table .ev-igv { margin-top: 0.15rem; }\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'event_name_wrap_v1', '.eventnamewrap.bak', EDITS))
