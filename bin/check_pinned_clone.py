#!/usr/bin/env python3
"""
check_pinned_clone.py

A tool used from a clone on this server is a pinned dependency. This check
runs at the start of the step that uses it and fails (exit 1) unless the
installed copy is one of two states written in the pin table:

  the pin               the commit of the table, no tracked file changed, no
                        file added;
  the pin plus the      the same, and exactly the added files of the table,
  recorded additions    each with the checksum of the table.

Anything else fails: another commit, a changed tracked file, an added file
the table does not list, a listed file that is missing while another is
there, or a checksum that does not match.

Pin table (TSV, '#' lines are notes): columns kind, path, sha256, bytes, note
  commit   the full commit id in the column sha256
  added    a file that is not part of the commit, with its checksum and size
  r_version, r_package   rows of check_r_packages.py; passed over here

Nothing is written to the clone: git is called with optional locks off, so
not even its index is refreshed. The name of the tool is not known here.
"""
import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

__version__ = "0.2.0"


def git(clone, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    p = subprocess.run(["git", "-C", str(clone), *args], capture_output=True, text=True, env=env)
    if p.returncode != 0:
        raise SystemExit(f"check_pinned_clone: git {' '.join(args)} failed in {clone}: {p.stderr.strip()[:200]}")
    return p.stdout


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def load_pin(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    head = rows[0]
    out = [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:]]
    commits = [r["sha256"] for r in out if r["kind"] == "commit"]
    if len(commits) != 1 or len(commits[0]) != 40:
        raise SystemExit(f"check_pinned_clone: {path}: exactly one commit row with a full commit id is needed")
    if any(r["kind"] not in ("commit", "added", "r_version", "r_package") for r in out):
        raise SystemExit(f"check_pinned_clone: {path}: kind must be commit or added, or a kind of check_r_packages.py")
    return commits[0], {r["path"]: r for r in out if r["kind"] == "added"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clone", required=True, type=Path)
    ap.add_argument("--pin", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    commit, added = load_pin(args.pin)
    problems = []
    head = git(args.clone, "rev-parse", "HEAD").strip()
    if head != commit:
        problems.append(f"the clone is at commit {head[:12]}, the pin is {commit[:12]}")
    changed, untracked = [], []
    for line in git(args.clone, "status", "--porcelain", "--untracked-files=all").splitlines():
        (untracked if line.startswith("??") else changed).append(line[3:].strip().strip('"'))
    if changed:
        problems.append(f"{len(changed)} tracked file(s) differ from the commit: {', '.join(changed[:5])}")
    unknown = [f for f in untracked if f not in added]
    if unknown:
        problems.append(f"{len(unknown)} added file(s) the pin table does not list: {', '.join(unknown[:5])}")
    present = [f for f in added if f in untracked]
    if present and len(present) != len(added):
        problems.append("only some of the recorded additions are there; missing: "
                        + ", ".join(f for f in added if f not in present))
    for f in present:
        path = args.clone / f
        size = path.stat().st_size
        if added[f]["bytes"] and str(size) != added[f]["bytes"]:
            problems.append(f"{f}: {size} bytes, the pin table says {added[f]['bytes']}")
        elif sha256(path) != added[f]["sha256"]:
            problems.append(f"{f}: checksum differs from the pin table")
    if problems:
        sys.stderr.write(f"check_pinned_clone: {args.clone} matches neither the pin nor the pin plus the "
                         f"recorded additions ({args.pin.name}):\n")
        for p in problems:
            sys.stderr.write(f"  {p}\n")
        return 1
    date = git(args.clone, "log", "-1", "--format=%cs").strip()
    state = (f"pin plus the {len(present)} recorded added file(s), checksums verified" if present
             else "the pin, nothing added")
    print(f"commit {commit[:12]} of {date}; installed copy is {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
