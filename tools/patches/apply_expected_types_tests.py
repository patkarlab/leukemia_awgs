#!/usr/bin/env python3
"""
Three checks that rested on dictionary rows whose name states no type (expected_types_applied_v1).

Two tests read the repository's fusion dictionary and used rows named in words to show that no
call contradicts such a name. The dictionary now gives the type of those rows (expected_junction,
laboratory, 24 Dec 2026), so the checks say what holds now:

  tests/test_fusion_labels.py      NUP214 with ABL1: a duplication call is the named rearrangement,
                                   a deletion call is reviewed. P2RY8 with CRLF2: a deletion call
                                   is the named rearrangement, an inversion call is reviewed.
  tests/test_junction_evidence.py  the check of the fallback distance uses a deletion call, which
                                   the row expects; one check more: an inversion call at the same
                                   place is reviewed and the caller condition is not waived for it.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'tests/test_fusion_labels.py': [("    # A name in words states no type: 'PAR1 deletion' is not compared.\n", "    # A name in words states no type. For 'PAR1 deletion' the dictionary\n    # gives it on this panel (a deletion, laboratory, 24 Dec 2026): an\n    # inversion call is reviewed, a deletion call is the named rearrangement.\n"), ('    case("an inversion call across PAR1 (the name is in words)",\n         "INV", *par, ("P2RY8", "CRLF2"), named=True)\n', '    case("an inversion call across PAR1 (the name is in words, the "\n         "dictionary expects a deletion on this panel)",\n         "INV", *par, ("P2RY8", "CRLF2"), named=False)\n'), ('    # \'episomal amplification\' states no type: any call keeps the name.\n    case("NUP214 with ABL1 as a duplication (name states no type)", "DUP",\n', '    # \'episomal amplification\' states no type; the dictionary gives it in\n    # expected_junction (a duplication, laboratory, 24 Dec 2026). A\n    # duplication call is the named rearrangement, a deletion call is not.\n    case("NUP214 with ABL1 as a duplication (the name states no type, the "\n         "dictionary gives it)", "DUP",\n'), ('    case("NUP214 with ABL1 as a deletion (name states no type)", "DEL",\n         p.inside("NUP214"), p.inside("ABL1"), ("NUP214", "ABL1"), named=True)\n', '    case("NUP214 with ABL1 as a deletion (the dictionary expects a "\n         "duplication)", "DEL",\n         p.inside("NUP214"), p.inside("ABL1"), ("NUP214", "ABL1"), named=False)\n')], 'tests/test_junction_evidence.py': [('    r = annotate("INV", p.inside("P2RY8"), p.outside("CRLF2", 3524))\n', '    # The row is named in words and the dictionary gives its type for this\n    # panel: a deletion (expected_junction, laboratory, 24 Dec 2026).\n    r = annotate("DEL", p.inside("P2RY8"), p.outside("CRLF2", 3524))\n'), ('    r = annotate("INV", p.inside("P2RY8"), p.outside("CRLF2", 3524),\n', '    r = annotate("DEL", p.inside("P2RY8"), p.outside("CRLF2", 3524),\n'), ('          and view(f) == ("no", "support below the default view"), shown(f))\n\n', '          and view(f) == ("no", "support below the default view"), shown(f))\n    r = annotate("INV", p.inside("P2RY8"), p.outside("CRLF2", 3524))\n    f = described(r, 9, "Severus")\n    check("... and an inversion call at the same place keeps the name and "\n          "is reviewed, because the row expects a deletion on this panel: "\n          "the caller condition is not waived for it",\n          r["known_pair"] == "PAR1 deletion" and r["tier"] == "review"\n          and r["match_quality"] == "type_mismatch"\n          and view(f)[0] == "no" and view(f)[1] != waived,\n          f"{r[\'known_pair\']} | {r[\'tier\']} | {shown(f)}")\n\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "expected_types_applied_v1", ".exptypes.bak", EDITS))
