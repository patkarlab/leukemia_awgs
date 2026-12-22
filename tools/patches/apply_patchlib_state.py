#!/usr/bin/env python3
"""
apply_patchlib_state.py

Make patchlib recognise an applied patch when the replaced text is contained
in its replacement.

The fault
---------
patchlib decides whether a file is pristine or already patched from the text
alone. It tested "pristine" first, as "every expected text occurs exactly
once". An edit that only adds lines keeps its anchor: the old text is still
there, once, inside the new text. Such a file therefore read as pristine
after patching, and a second run applied the edit a second time and
overwrote the backup with the once-patched file, so --revert could no
longer restore the original.

Found by running a patch twice on purpose, before committing it. No
committed patch was affected: each earlier script reports "already applied"
under the corrected test, and the files they patched hold each new text
exactly once.

Change
------
  bin/patchlib.py   The state of each edit is judged on its own.
                      Old text contained in the new text: pristine when the
                      old text occurs once and the new text not at all;
                      applied when the new text is present and the old text
                      occurs nowhere outside it.
                      Otherwise: pristine when the old text occurs once;
                      applied when it is gone and the new text (if any) is
                      present.
                    A file is pristine or applied only when all its edits
                    agree; anything else is reported and nothing is written.

Usage
-----
    python3 tools/patches/apply_patchlib_state.py --check
    python3 tools/patches/apply_patchlib_state.py
    python3 tools/patches/apply_patchlib_state.py --revert

Backup: bin/patchlib.py.state.bak
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

OLD = '''def _state(text: str, edits) -> str:
    """'pristine', 'applied' or a description of why it is neither."""
    old_hits = [text.count(old) for old, _ in edits]
    new_hits = [text.count(new) for _, new in edits]
    if all(n == 1 for n in old_hits):
        return "pristine"
    if all(n >= 1 for n in new_hits) and all(
            o == 0 or old in new for o, (old, new) in zip(old_hits, edits)):
        return "applied"
    problems = []
    for i, ((old, _), n) in enumerate(zip(edits, old_hits), 1):
        if n != 1:
            first = old.strip().splitlines()[0][:70] if old.strip() else "(blank)"
            problems.append(f"edit {i}: expected text found {n} times, need "
                            f"exactly 1: {first!r}")
    return "; ".join(problems)
'''

NEW = '''def _edit_state(text: str, old: str, new: str) -> str:
    """State of one edit: 'pristine', 'applied' or 'neither'.

    An edit that only adds lines keeps its anchor, so its old text is still
    present, once, inside the new text. Counting the old text alone cannot
    tell that file from an unpatched one; the new text has to be looked for
    first.
    """
    n_old, n_new = text.count(old), (text.count(new) if new else 0)
    if new and old in new:
        if n_old == 1 and n_new == 0:
            return "pristine"
        if n_new >= 1 and n_old == n_new * new.count(old):
            return "applied"
        return "neither"
    if n_old == 1:
        return "pristine"
    if n_old == 0 and (not new or n_new >= 1):
        return "applied"
    return "neither"


def _state(text: str, edits) -> str:
    """'pristine', 'applied' or a description of why it is neither."""
    states = [_edit_state(text, old, new) for old, new in edits]
    if all(s == "pristine" for s in states):
        return "pristine"
    if all(s == "applied" for s in states):
        return "applied"
    problems = []
    for i, ((old, new), s) in enumerate(zip(edits, states), 1):
        first = old.strip().splitlines()[0][:70] if old.strip() else "(blank)"
        if s == "neither":
            problems.append(
                f"edit {i}: expected text found {text.count(old)} times "
                f"(need exactly 1) and its replacement "
                f"{text.count(new) if new else 0} times: {first!r}")
        elif "pristine" in states and "applied" in states:
            problems.append(f"edit {i} is {s}, others are not: {first!r}")
    return "; ".join(problems)
'''

EDITS = {"bin/patchlib.py": [(OLD, NEW)]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "patchlib_state_v1", ".state.bak", EDITS))
