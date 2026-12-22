#!/usr/bin/env python3
"""
apply_panel_consistency_row_name.py

The panel-consistency gate refuses a dictionary row that has no name.

The fault
---------
The annotator writes a matched row's `name` into the column known_pair. A
row with an empty name still matches, and the junction is still reportable
with the row's tier and entity, but known_pair is empty. Everything that
asks "did the dictionary name this junction" reads known_pair: the count of
named junctions in the log, and the rule that a dictionary-named junction is
never removed by the exclusion list. So a junction matched by a nameless row
is reported as if no row had named it, and the exclusion list may drop it.

No row of the dictionary has an empty name today. Several rows proposed in
docs/PHASE1_PROPOSED_FUSION_ROWS.tsv had none, because no cytogenetic
notation is published for them. Nothing would have stopped them.

Change
------
  bin/check_panel_consistency.py (0.2.1)
      New finding dictionary_no_name, item "A::B (disease)", for a row in
      the panel's disease scope whose name is empty. It stops the run like
      any other finding.
  tests/test_panel_consistency.py
      The made-up rows get a name unless a case sets one; one new case with
      an empty name.

No call changes: the annotator is not touched and no existing row is
affected.

Usage
-----
    python3 tools/patches/apply_panel_consistency_row_name.py --check
    python3 tools/patches/apply_panel_consistency_row_name.py
    python3 tools/patches/apply_panel_consistency_row_name.py --revert

Backup: <file>.rowname.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

CHECKER = [
    ('''__version__ = "0.2.0"
''',
     '''__version__ = "0.2.1"
'''),
    ('''  dictionary_duplicate_pair   the same pair is listed twice in scope; which
                              row names a junction is then an accident of
                              file order                   item: A::B
''',
     '''  dictionary_duplicate_pair   the same pair is listed twice in scope; which
                              row names a junction is then an accident of
                              file order                   item: A::B
  dictionary_no_name          the row has no name. The annotator writes the
                              name into known_pair, so a junction the row
                              matches would be reported as unnamed and lose
                              its protection from the exclusion list
                                                           item: A::B (disease)
'''),
    ('''        a_on = bool(tokens(a) & panel_tok)
        b_on = bool(tokens(b) & panel_tok)
        band = (row.get("partner_b_band") or "").strip()
''',
     '''        if not (row.get("name") or "").strip():
            found.add("dictionary_no_name", pair_item(row),
                      "the row has no name: a junction it matches is "
                      "written with an empty known_pair, counted as "
                      "unnamed and not protected from the exclusion list")
        a_on = bool(tokens(a) & panel_tok)
        b_on = bool(tokens(b) & panel_tok)
        band = (row.get("partner_b_band") or "").strip()
'''),
]

TEST = [
    (''' 14. a pair listed twice, once reversed              dictionary_duplicate_pair
''',
     ''' 14. a pair listed twice, once reversed              dictionary_duplicate_pair
     a row with an empty name                        dictionary_no_name
'''),
    ('''def write_table(path, header, rows, comment=""):
''',
     '''def named(rows):
    """Made-up dictionary rows get a name unless a case sets one itself."""
    return [r if "name" in r else dict(r, name="t(1;2)(made;up)") for r in rows]


def write_table(path, header, rows, comment=""):
'''),
    ('''        write_table(d / "dictionary.tsv", DICT_HEADER,
                    over.get("dictionary", DICTIONARY))
''',
     '''        write_table(d / "dictionary.tsv", DICT_HEADER,
                    named(over.get("dictionary", DICTIONARY)))
'''),
    ('''               {"partner_a": "GENEB", "partner_b": "GENEA",
                "disease": "ALL", "tier": "risk"}])
''',
     '''               {"partner_a": "GENEB", "partner_b": "GENEA",
                "disease": "ALL", "tier": "risk"}])
    expect(root, "dict_no_name",
           [("dictionary_no_name", "GENEA::GENEB (BOTH)")],
           dictionary=[dict(DICTIONARY[0], name=" ")] + DICTIONARY[1:])
'''),
    ('''    write_table(legacy / "al_fusion_dictionary.tsv", DICT_HEADER,
                DICTIONARY + [off])
''',
     '''    write_table(legacy / "al_fusion_dictionary.tsv", DICT_HEADER,
                named(DICTIONARY + [off]))
'''),
]

EDITS = {
    "bin/check_panel_consistency.py": CHECKER,
    "tests/test_panel_consistency.py": TEST,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "panel_consistency_row_name_v1",
                          ".rowname.bak", EDITS))
