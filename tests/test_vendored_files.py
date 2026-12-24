#!/usr/bin/env python3
"""
test_vendored_files.py

Tests the files of other projects that the report of a case carries
(assets/vendor/) against the table that records them
(assets/vendor/VENDORED.tsv).

  1. the table                    its columns; no cell empty; no name twice
  2. every file it lists          is there and has the checksum recorded
  3. every file under the folder  is listed: nothing is carried unrecorded
  4. a licence                    each file carried has its licence text as a
                                  row of its own, and a licence named
  5. the source                   an address of the package registry and the
                                  file inside the package; the version is in
                                  the address
  6. the viewer                   names the version recorded for it
  7. the code gate                the folder is outside the folders the gate
                                  of gene names and sample labels reads
"""

import csv
import hashlib
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VENDOR = REPO / "assets" / "vendor"
TABLE = VENDOR / "VENDORED.tsv"
COLUMNS = ["name", "file", "version", "licence", "source", "sha256", "fetched"]

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def main():
    check("1 the table is there", TABLE.is_file(), str(TABLE))
    if not TABLE.is_file():
        print(f"\n{PASSES} passed, {len(FAILURES)} failed")
        return 1
    with open(TABLE, newline="") as fh:
        reader = csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t")
        rows = list(reader)
        header = reader.fieldnames
    check("1 its columns", header == COLUMNS, str(header))
    check("1 it has rows", len(rows) >= 2, str(len(rows)))
    check("1 no cell is empty",
          all((row.get(c) or "").strip() for row in rows for c in COLUMNS))
    names = [row["name"] for row in rows]
    check("1 no name twice", len(set(names)) == len(names), str(names))

    for row in rows:
        path = VENDOR / row["file"]
        check(f"2 {row['file']} is there", path.is_file())
        if not path.is_file():
            continue
        found = hashlib.sha256(path.read_bytes()).hexdigest()
        check(f"2 {row['file']} has the checksum recorded", found == row["sha256"],
              f"found {found}")
        check(f"2 {row['file']} holds something", path.stat().st_size > 500)

    listed = {row["file"] for row in rows}
    there = {str(p.relative_to(VENDOR)) for p in VENDOR.rglob("*")
             if p.is_file() and p != TABLE and not p.name.endswith(".bak")}
    check("3 every file under the folder is listed", there == listed,
          f"not listed: {sorted(there - listed)}; not there: {sorted(listed - there)}")

    for row in rows:
        check(f"4 {row['name']}: a licence is named", bool(re.match(r"[A-Za-z0-9.\-]+$", row["licence"])),
              row["licence"])
        if "licence" in row["name"]:
            continue
        folder = Path(row["file"]).parent
        texts = [r for r in rows if "licence" in r["name"] and Path(r["file"]).parent == folder]
        check(f"4 {row['name']}: its licence text is carried beside it", len(texts) == 1,
              str([r["file"] for r in texts]))
        if texts:
            body = (VENDOR / texts[0]["file"]).read_text(errors="replace")
            check(f"4 {row['name']}: the text is a licence",
                  "Permission is hereby granted" in body or "License" in body or "LICENSE" in body)
        check(f"5 {row['name']}: the day it was fetched",
              bool(re.match(r"\d{4}-\d{2}-\d{2}$", row["fetched"])), row["fetched"])
    for row in rows:
        check(f"5 {row['name']}: the source is the registry's package of that version",
              row["source"].startswith("https://registry.npmjs.org/")
              and f"-{row['version']}.tgz" in row["source"]
              and "(package/" in row["source"], row["source"])

    viewer = [row for row in rows if row["name"] == "igv.js"]
    check("6 the viewer is recorded once", len(viewer) == 1)
    if viewer:
        text = (VENDOR / viewer[0]["file"]).read_text(errors="replace")
        check("6 the viewer names the version recorded for it",
              f'"{viewer[0]["version"]}"' in text or f"'{viewer[0]['version']}'" in text,
              viewer[0]["version"])

    gates = (REPO / "tools" / "run_panel_gates.sh").read_text()
    read = re.search(r"--code ([^\\\n]*?)--labels-only (\S+)", gates)
    check("7 the folders the code gate reads are stated in the gates script", read is not None)
    if read:
        folders = read.group(1).split() + [read.group(2)]
        check("7 assets/ is not one of them", "assets" not in folders, str(folders))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
