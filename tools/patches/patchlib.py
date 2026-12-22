#!/usr/bin/env python3
"""
patchlib.py

Shared machinery for the tools/patches/apply_*.py patch scripts.

Why patch scripts
-----------------
Tracked files in this pipeline are changed by small scripts rather than by
hand, so that every change states exactly which text it expects to find and
refuses to run when that text is not there. A hand edit made against a file
that has drifted applies silently to the wrong place; a patch script stops.

The convention is the one used in mm-awgs-nextflow (bin/apply_*.py there):

  * string-anchored: each edit names the exact text it replaces, which must
    occur exactly once in the target file;
  * all or nothing: every edit of every file is checked before any file is
    written;
  * sentinel: each patch has a name, and the script records it, so a second
    run is recognised as already applied and changes nothing;
  * backup: the original of each file is kept beside it as
    <file><backup suffix>, which --revert restores;
  * --check reports what would happen and writes nothing.

An apply_*.py script declares its edits and calls run():

    EDITS = {
        "bin/some_script.py": [
            (OLD_TEXT, NEW_TEXT),
            ...
        ],
    }
    if __name__ == "__main__":
        sys.exit(patchlib.run(__doc__, "my_patch_v1", ".mypatch.bak", EDITS))

The sentinel is not written into the patched files, because not every target
has a comment syntax that is safe to add to (TSV, BED). Applied state is
recognised from the text itself: every NEW_TEXT present and no OLD_TEXT
left.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent


class PatchError(Exception):
    pass


def _edit_state(text: str, old: str, new: str) -> str:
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


def run(doc: str, sentinel: str, backup_suffix: str, edits: dict,
        new_files: dict = None) -> int:
    """Apply, check or revert a patch.

    edits      {repo-relative path: [(old, new), ...]}
    new_files  {repo-relative path: content} for files the patch creates;
               --revert removes them.
    """
    ap = argparse.ArgumentParser(description=doc,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true",
                    help="report what would change; write nothing")
    ap.add_argument("--revert", action="store_true",
                    help="restore the files from their backups")
    ap.add_argument("--repo", type=Path, default=REPO)
    args = ap.parse_args()
    new_files = new_files or {}

    if args.revert:
        done = 0
        for rel in edits:
            target = args.repo / rel
            backup = target.with_name(target.name + backup_suffix)
            if backup.exists():
                target.write_text(backup.read_text())
                backup.unlink()
                print(f"reverted  {rel}")
                done += 1
            else:
                print(f"no backup {rel} ({backup.name} not found); left as is")
        for rel in new_files:
            target = args.repo / rel
            if target.exists():
                target.unlink()
                print(f"removed   {rel}")
                done += 1
        print(f"{sentinel}: reverted {done} file(s)")
        return 0

    states, texts = {}, {}
    for rel, file_edits in edits.items():
        target = args.repo / rel
        if not target.exists():
            sys.stderr.write(f"ERROR {sentinel}: target not found: {rel}\n")
            return 1
        texts[rel] = target.read_text()
        states[rel] = _state(texts[rel], file_edits)

    bad = {rel: s for rel, s in states.items() if s not in ("pristine", "applied")}
    if bad:
        sys.stderr.write(f"ERROR {sentinel}: expected text not found; nothing "
                         f"was changed.\n")
        for rel, s in bad.items():
            sys.stderr.write(f"  {rel}: {s}\n")
        return 1

    if all(s == "applied" for s in states.values()) and all(
            (args.repo / rel).exists() for rel in new_files):
        print(f"{sentinel}: already applied; nothing to do")
        return 0

    for rel, s in states.items():
        print(f"{'would patch' if args.check else 'patching':12s} {rel} "
              f"({len(edits[rel])} edit(s), currently {s})")
    for rel in new_files:
        print(f"{'would write' if args.check else 'writing':12s} {rel}")
    if args.check:
        print(f"{sentinel}: check passed; run without --check to apply")
        return 0

    for rel, file_edits in edits.items():
        if states[rel] == "applied":
            continue
        target = args.repo / rel
        backup = target.with_name(target.name + backup_suffix)
        backup.write_text(texts[rel])
        new = texts[rel]
        for old, repl in file_edits:
            new = new.replace(old, repl)
        target.write_text(new)
    for rel, content in new_files.items():
        target = args.repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    print(f"{sentinel}: applied")
    return 0
