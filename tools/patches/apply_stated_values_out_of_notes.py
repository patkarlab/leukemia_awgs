#!/usr/bin/env python3
"""
apply_stated_values_out_of_notes.py

Takes the stated blast percentages of the samples out of the notes and of the
older patch scripts that quote a note. No tracked file may hold them.

The passages are found by their words and a pattern for the number, so this
script does not hold a value either. Measured fractions stay. The number of
places of every passage is fixed: any other number stops the script before
anything is written. A second run finds nothing and says so.

Usage
-----
    python3 tools/patches/apply_stated_values_out_of_notes.py [--root .]
"""

import argparse
import re
import sys
from pathlib import Path

NUMBER = r"\d+(?:\.\d+)?"
FIRST = "docs/HANDOFF_2026-12-21_phase1.md"
OUTPUTS = "docs/HANDOFF_2026-12-22_tool_outputs.md"
COPY_NUMBER = "docs/HANDOFF_2026-12-23_copy_number.md"
REQUESTS = "docs/SPARSH_INTERFACE_REQUESTS.md"
QUOTED = "the note and the patch scripts that quote it"

# (where, pattern, text in its place, places in one file, files)
EDITS = [
    (FIRST, rf"(?m)^(\| [A-Z][A-Za-z -]+), {NUMBER}% blasts \|", r"\1 |", 3, 1),
    (QUOTED, rf"\| setting \| acute myeloid \({NUMBER}% blasts\) \| B-lymphoblastic \({NUMBER}%\) \| mixed phenotype \({NUMBER}%\) \|",
     "| setting | acute myeloid | B-lymphoblastic | mixed phenotype |", 1, 22),
    (QUOTED, rf"\| fixed at 1 minus blasts \| {NUMBER} \| {NUMBER} \| 0 \(printed although the fit was fixed at {NUMBER}\) \|",
     "| fixed at 1 minus blasts | the number put in | the number put in | 0 (printed although the fit was fixed) |", 1, 22),
    (QUOTED, rf"(- Known results: FISH {NUMBER}%); blasts {NUMBER}%\.", r"\1.", 1, 22),
    (QUOTED, rf"(The blast percentage is not the clone\nfraction) \({NUMBER}% against about {NUMBER}% here\)\.", r"\1.", 1, 22),
    (QUOTED, rf"carries it: at {NUMBER} to {NUMBER}% blasts a clonal", "carries it: at these blast percentages a clonal", 1, 9),
    (COPY_NUMBER, rf"(\(FISH {NUMBER}% of cells); stated blasts {NUMBER}%,\n  beside\)", r"\1\n  beside)", 1, 1),
    (REQUESTS, rf"\(mixed\n  phenotype, {NUMBER}% blasts stated\)", "(mixed\n  phenotype)", 1, 1),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    root = ap.parse_args().root
    own = Path(__file__).name
    many = [OUTPUTS] + sorted(f"tools/patches/{p.name}" for p in (root / "tools/patches").glob("apply_*.py") if p.name != own)
    text = {name: (root / name).read_text(encoding="utf-8") for name in [FIRST, COPY_NUMBER, REQUESTS, *many]}
    new, wrong, found = dict(text), [], 0
    for n, (where, pattern, after, places, files) in enumerate(EDITS, 1):
        hits = {}
        for name in (many if where == QUOTED else [where]):
            new[name], count = re.subn(pattern, after, new[name])
            if count:
                hits[name] = count
        found += len(hits)
        if len(hits) != files or set(hits.values()) != {places}:
            wrong.append(f"passage {n}: {len(hits)} file(s), {files} expected; places in a file {sorted(set(hits.values()))}, {places} expected")
    if not found:
        print("nothing to do: no passage holds a stated value")
        return 0
    if wrong:
        print("nothing written\n" + "\n".join(wrong), file=sys.stderr)
        return 1
    changed = [name for name in text if new[name] != text[name]]
    for name in changed:
        (root / name).write_text(new[name], encoding="utf-8")
    print(f"{len(changed)} files written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
