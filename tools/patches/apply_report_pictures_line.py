#!/usr/bin/env python3
"""
tools/report_pictures.py: the tab Variants has lines and no cards; the picture of an opened row
clicks a line. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "tools/report_pictures.py": [
        ('''one more of a tab whose table is shown as cards, with a card opened, one of a
''',
         '''one more of a tab whose table is shown as a browser, with a line opened, one of a
'''),
        ('''                    a tab with a table shown as a browser (cards beside a
                    panel of filters), once more, with the first card of the
''',
         '''                    a tab with a table shown as a browser (lines under a
                    bar of filters), once more, with the first line of the
'''),
        (r'''                        f"the tab \"{tab['label']}\" with the first card of its table opened"))
''',
         r'''                        f"the tab \"{tab['label']}\" with the first line of its table opened"))
'''),
        ('''        # ---- every tab as it opens; a tab of cards once more, a card opened --
''',
         '''        # ---- every tab as it opens; a browser once more, a line opened ---
'''),
        ('''                page.click(root + "tr.vb-card >> nth=0 >> td.vb-body")
''',
         '''                page.click(root + "tr.vb-card >> nth=0 >> th.vb-title")
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "a line of the browser opened for the pictures", ".a line of the browser opened for the pictures.bak", EDITS))
