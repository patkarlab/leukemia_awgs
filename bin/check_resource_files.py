#!/usr/bin/env python3
"""
check_resource_files.py

A folder of resource files that a pinned external tool reads (model weights,
reference tables) is part of the pin. This check runs at the start of the
step that uses the folder and fails (exit 1) unless the folder holds exactly
the files of the checksum table, each with the size and the checksum written
there. A file the table does not list also fails: a tool that picks "the
newest file" of a kind would otherwise change its answer without a change to
the pin.

Checksum table (TSV, '#' lines are notes): columns path, sha256, bytes
  path is relative to the folder.

--write-table writes the table for a folder instead of checking it (used
once, when the pin is set or moved; the result is reviewed and committed).

The name of the tool is not known here.
"""
import argparse
import hashlib
import sys
from pathlib import Path

__version__ = "0.1.0"

HEADER = ["path", "sha256", "bytes"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def folder_files(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())


def load_table(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    if not rows or rows[0] != HEADER:
        raise SystemExit(f"check_resource_files: {path}: the header must be {' '.join(HEADER)}")
    out = {}
    for r in rows[1:]:
        if len(r) != 3 or len(r[1]) != 64 or not r[2].isdigit():
            raise SystemExit(f"check_resource_files: {path}: bad row {r[:1]}")
        if r[0] in out:
            raise SystemExit(f"check_resource_files: {path}: {r[0]} is listed twice")
        out[r[0]] = (r[1], int(r[2]))
    if not out:
        raise SystemExit(f"check_resource_files: {path}: no file is listed")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", required=True, type=Path)
    grp = ap.add_mutually_exclusive_group(required=True)
    grp.add_argument("--table", type=Path, help="checksum table to check the folder against")
    grp.add_argument("--write-table", type=Path, help="write the checksum table of the folder")
    ap.add_argument("--note", action="append", default=[], help="note line for --write-table")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    if not args.folder.is_dir():
        sys.exit(f"check_resource_files: {args.folder} is not a folder")
    present = folder_files(args.folder)

    if args.write_table:
        with open(args.write_table, "w") as out:
            for note in args.note:
                out.write(f"# {note}\n")
            out.write("\t".join(HEADER) + "\n")
            for f in present:
                out.write(f"{f}\t{sha256(args.folder / f)}\t{(args.folder / f).stat().st_size}\n")
        print(f"{len(present)} file(s) written to {args.write_table}")
        return 0

    table = load_table(args.table)
    problems = []
    missing = [f for f in table if f not in present]
    extra = [f for f in present if f not in table]
    if missing:
        problems.append(f"{len(missing)} listed file(s) are missing: {', '.join(missing[:5])}")
    if extra:
        problems.append(f"{len(extra)} file(s) the table does not list: {', '.join(extra[:5])}")
    total = 0
    for f, (digest, size) in table.items():
        if f in missing:
            continue
        path = args.folder / f
        have = path.stat().st_size
        total += have
        if have != size:
            problems.append(f"{f}: {have} bytes, the table says {size}")
        elif sha256(path) != digest:
            problems.append(f"{f}: checksum differs from the table")
    if problems:
        sys.stderr.write(f"check_resource_files: {args.folder} does not match {args.table.name}:\n")
        for p in problems:
            sys.stderr.write(f"  {p}\n")
        return 1
    print(f"{len(table)} file(s), {total} bytes, checksums verified against {args.table.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
