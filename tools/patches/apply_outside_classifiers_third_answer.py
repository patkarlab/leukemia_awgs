#!/usr/bin/env python3
"""
An answer of an outside classifier without a score of its own.

The lineage step of ALLCatchR2 has a third answer, Unclassified, for which it
writes no column; the reader stopped on it. The table can now name such an
answer, and any other answer without a column is still an error. The immature
clusters of the T-ALL step, which stand in two columns of their own, are read
too, in the order in which the multiome tool reads the four.
"""

import sys

import patchlib

EDITS = {
    'bin/outside_classifiers.py': [
        (
            '__version__ = "0.1.0"\n',
            '__version__ = "0.1.1"\n',
        ),
        (
            'NONE, BY_CALL, NO_CALL, NOT_APPLICABLE = "none", "named by the call", "no call", "not applicable"\n'
            'STATUS_FILE = "r_classifiers_status.json"\n',
            'NONE, BY_CALL, NO_CALL, NOT_APPLICABLE = "none", "named by the call", "no call", "not applicable"\n'
            'NO_SCORE_FOR = BY_CALL + ", none for "       # and then the answer that has no column of its own\n'
            'STATUS_FILE = "r_classifiers_status.json"\n',
        ),
        (
            '    if row["score"] == NONE:\n',
            '    wanted = row["score"]\n'
            '    if wanted.startswith(NO_SCORE_FOR):\n'
            '        wanted = NONE if call == wanted[len(NO_SCORE_FOR):] else BY_CALL\n'
            '    if wanted == NONE:\n',
        ),
        (
            '        column = call if row["score"] == BY_CALL else row["score"]\n',
            '        column = call if wanted == BY_CALL else wanted\n',
        ),
    ],
    'tests/test_outside_classifiers.py': [
        (
            '  4. a file without a column           an error, and no table\n',
            '     an answer without a score of      the answer, "not applicable" as its\n'
            '     its own; an immature cluster      score, and both shares; the cluster\n'
            '  4. a file without a column           an error, and no table; so is an answer\n'
            '                                       that no column and no row knows\n',
        ),
        (
            '    "ALLCatchR2_TALL_subtypes.tsv": {"T-ALL main-cluster high-confidence": "", "T-ALL main-cluster candidate": "NA"},\n',
            '    "ALLCatchR2_TALL_subtypes.tsv": {"T-ALL main-cluster high-confidence": "", "T-ALL immature high-confidence": "",\n'
            '                                     "T-ALL main-cluster candidate": "NA", "T-ALL immature candidate": ""},\n',
        ),
        (
            '\n'
            '        # ---- 6, 7 ------------------------------------------------------------------\n',
            '\n'
            '        lineage = {"sample": "CASE", "B-ALL": "0.41", "T-ALL": "0.59", "prediction": "Unclassified"}\n'
            '        immature = dict(FILES["ALLCatchR2_TALL_subtypes.tsv"], **{"T-ALL immature candidate": "SUBTYPE_3"})\n'
            '        done, rows = case(tmp / "e", files=dict(FILES, **{"ALLCatchR2_lineage.tsv": lineage,\n'
            '                                                          "ALLCatchR2_TALL_subtypes.tsv": immature}))\n'
            '        got = {(r["tool"], r["result"]): r for r in rows}\n'
            '        read = [tuple(got.get(("ALLCatchR2", result), {}).get(c) for c in ("status", "call", "score", "detail"))\n'
            '                for result in ("lineage", "T-ALL cluster")]\n'
            '        check("3 an answer without a score of its own, and an immature cluster", read == [\n'
            '            ("assessed", "Unclassified", "not applicable", "B-ALL 0.41; T-ALL 0.59"),\n'
            '            ("assessed", "SUBTYPE_3", "not applicable", "immature, candidate SUBTYPE_3")], (read, done.stderr))\n'
            '        done, rows = case(tmp / "f", files=dict(FILES, **{"ALLCatchR2_lineage.tsv": dict(lineage, prediction="Other")}))\n'
            '        check("4 an answer that no column and no row knows is an error",\n'
            '              done.returncode == 1 and not rows and "no column Other" in done.stderr, done.stderr)\n'
            '\n'
            '        # ---- 6, 7 ------------------------------------------------------------------\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'outside_classifiers_third_answer_v1', '.outsideclassifiersthirda.bak', EDITS))
