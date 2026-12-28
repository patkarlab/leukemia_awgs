#!/usr/bin/env python3
"""
Part H of docs/layout_drawing/v4/WORK.md: the rule that drops the comma or dash before the first piece of a cell reads the row of the table and not the value.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/assets/js/report_sheet.js": [
        (r'''      var lost = false, text = piece.text.replace(/\{([^{}]+)\}/g, function (_all, inside) {
''',
         r'''      /* The comma or dash before the first piece goes; the sign of a value stays. */
      var lost = false, text = (out.length ? piece.text : piece.text.replace(/^[\s,;:\/–-]+/, "")).replace(/\{([^{}]+)\}/g, function (_all, inside) {
'''),
        (r'''      if (!out.length) { text = text.replace(/^[\s,;:\/–-]+/, ""); }
''',
         ''''''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''        text = IN_BRACES.sub(lambda _m: next(put), piece["text"])
        text = text if out else LEAD.sub("", text)
''',
         '''        # The comma or dash before the first piece goes; the sign of a value stays.
        text = IN_BRACES.sub(lambda _m: next(put), piece["text"] if out else LEAD.sub("", piece["text"]))
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the sign of a value stays", ".the sign of a value stays.bak", EDITS))
