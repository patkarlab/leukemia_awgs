#!/usr/bin/env python3
"""
apply_rename_evidence_step.py

The pipeline step that describes the evidence of a junction is renamed
from apply_evidence_floor.py to describe_junction_evidence.py.

Why
---
Its old name read like a patch script, and since 22 Dec 2026 it applies
no floor: it writes the columns "evidence" and "default_view" and gates
nothing. Patch scripts now live in tools/patches/; nothing named apply_*
stays in bin/.

What
----
The file is moved with git, and the old name is replaced by the new one
in every file that names it. The rules table is checksum-keyed in
conf/panels.config, so its key is updated too. The script stops, having
written nothing, when a file does not hold the old name as often as
expected.

Usage
-----
    python3 tools/patches/apply_rename_evidence_step.py
"""
import hashlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
OLD, NEW = "apply_evidence_floor", "describe_junction_evidence"
EXPECT = {
    "bin/apply_evidence_floor.py": 4,
    "modules/local/junction_evidence.nf": 3,
    "tests/test_junction_evidence.py": 4,
    "tests/regression/replay_annotations.py": 3,
    "assets/al_evidence_rules.tsv": 1,
}
RULES = "assets/al_evidence_rules.tsv"
CONFIG = "conf/panels.config"


def main():
    if (REPO / "bin" / f"{NEW}.py").exists():
        print("already applied; nothing to do")
        return 0
    texts, bad = {}, []
    for rel, n in EXPECT.items():
        texts[rel] = (REPO / rel).read_text()
        found = texts[rel].count(OLD)
        if found != n:
            bad.append(f"{rel}: old name found {found} times, expected {n}")
    old_md5 = hashlib.md5((REPO / RULES).read_bytes()).hexdigest()[:8]
    config = (REPO / CONFIG).read_text()
    if config.count(f"'{old_md5}'") != 1:
        bad.append(f"{CONFIG}: checksum key {old_md5} not found exactly once")
    if bad:
        sys.stderr.write("ERROR: nothing was changed.\n  " + "\n  ".join(bad) + "\n")
        return 1
    for rel, text in texts.items():
        (REPO / rel).write_text(text.replace(OLD, NEW))
    new_md5 = hashlib.md5((REPO / RULES).read_bytes()).hexdigest()[:8]
    (REPO / CONFIG).write_text(config.replace(f"'{old_md5}'", f"'{new_md5}'"))
    subprocess.run(["git", "-C", str(REPO), "mv", f"bin/{OLD}.py", f"bin/{NEW}.py"],
                   check=True)
    print(f"renamed; {len(EXPECT)} files updated; rules key {old_md5} -> {new_md5}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
