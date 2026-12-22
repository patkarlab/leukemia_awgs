#!/usr/bin/env python3
"""
apply_report_zip_sigpipe.py

REPORT_ZIP no longer dies of a broken pipe after it has written the
archive.

What happened
-------------
The rerun of the three December samples under aWGS_AL_v2 finished 79 of
its 80 tasks and failed in the last one, REPORT_ZIP, with exit status
141. The archive was complete. The script then measures the longest path
inside it with

    unzip -l ... | awk ... | sort -rn | head -1

under 'set -o pipefail'. head exits after one line; if sort has not
finished writing, it is killed by SIGPIPE and pipefail makes that the
status of the whole script. Whether it happens is a race, which is why
smaller bundles passed. The larger the listing (2,789 entries here), the
likelier it is.

The fix
-------
No reader in these scripts exits before its writer has finished:

  make_report_zip.sh     the longest path is found by awk in one pass;
                         the 'top level' listing is cut by awk, which
                         reads all its input, not by head.
  build_report_bundle.sh the closing summary is cut by awk for the same
                         reason. Its other pipes into head already end
                         in '|| true'.

The 'tool --version | head -1' lines in the modules are left: the writer
there emits a few hundred bytes in one write and has finished before
head reads.

Usage
-----
    python3 tools/patches/apply_report_zip_sigpipe.py --check
    python3 tools/patches/apply_report_zip_sigpipe.py
    python3 tools/patches/apply_report_zip_sigpipe.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

ZIP = [
    ("""LONGEST=$(unzip -l "$ZIP" | awk '{print $4}' | awk '{ print length }' | sort -rn | head -1)
""",
     """# One awk pass, not 'sort -rn | head -1': under pipefail a reader that exits
# early can kill its writer with SIGPIPE, and the script then fails (exit
# 141) after the archive is complete. It did, on a 2,789-entry bundle.
LONGEST=$(unzip -l "$ZIP" | awk '{ n = length($4); if (n > m) m = n } END { print m + 0 }')
"""),
    ("""unzip -l "$ZIP" | awk '{print $4}' | grep -E "^${NAME}/[^/]+/?$" | sort -u | head -20
""",
     """unzip -l "$ZIP" | awk '{print $4}' | grep -E "^${NAME}/[^/]+/?$" | sort -u | awk 'NR <= 20'
"""),
]

BUNDLE = [
    ("""find "$BUNDLE" -mindepth 2 -maxdepth 2 -type d | sed "s|^$BUNDLE/||" | sort | uniq -c | sort -rn | head -20
""",
     """# awk reads all its input; head would exit early and, under pipefail, could
# kill sort with SIGPIPE (see make_report_zip.sh).
find "$BUNDLE" -mindepth 2 -maxdepth 2 -type d | sed "s|^$BUNDLE/||" | sort | uniq -c | sort -rn | awk 'NR <= 20'
"""),
]

EDITS = {
    "bin/make_report_zip.sh": ZIP,
    "bin/build_report_bundle.sh": BUNDLE,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "report_zip_sigpipe_v1", ".sigpipe.bak",
                          EDITS))
