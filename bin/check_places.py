#!/usr/bin/env python3
"""
check_places.py

Every reference file the pipeline reads: is it on this computer, and is it the same? What the table lists is what has to be copied to another one.

  check_places.py check --table assets/reference_files.tsv [--sums] [--root NAME=FOLDER ...]
      looks at the number of files and their size; with --sums at the checksum of every file as well (some 90 GB are read). Ends with 1 where
      something is missing or differs. --root looks for a root of nextflow.config (root_references and the others) elsewhere, in a copy for example.
  check_places.py copy  --table assets/reference_files.tsv --root NAME=FOLDER [--root NAME=FOLDER ...]
      copies the files of the table, and nothing else, to where --root says: the folders another computer gets. A program that is a clone of its
      repository is copied with the record of git (.git), by which the steps prove its version; it is not counted in the table. A row without a
      root of its own stops the copy. What is there already with the same size is left.
  check_places.py make  --table assets/reference_files.tsv
      fills in the files, the bytes and the checksum from this computer. The other columns are written by hand.

The place of a row: a parameter of nextflow.config, and a path under it. A path can name one file, a folder with all that lies in it, or files by
a pattern; + joins several. The checksum of one file is its sha256, that of several the sha256 of their list (sha256, two spaces, path, sorted by path).
The locked panel and the normals are not in the table of the repository: theirs lies beside the panel, in the same form.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import software_record  # noqa: E402

__version__ = "0.2.0"
COLUMNS = ("parameter", "path", "what", "version", "files", "bytes", "sha256", "from", "licence")


def files_of(place, path):
    """[(name, file)] of a row, sorted by name; empty where nothing is there."""
    base, out = Path(place), {}
    for part in path.split(" + "):
        if part == ".":
            found = [base] if base.is_file() else base.rglob("*")
        elif "*" in part:
            found = base.parent.glob(part[3:]) if part.startswith("../") else base.glob(part)
        else:
            at = base / part
            found = at.rglob("*") if at.is_dir() else [at]
        for f in found:
            if f.is_file() and "/.git/" not in str(f) and "__pycache__" not in str(f):
                out[f.name if f == base else f.relative_to(base if f.is_relative_to(base) else base.parent).as_posix()] = f
    return sorted(out.items())


def measured(found, sums, pool):
    size = sum(f.stat().st_size for _n, f in found)
    if not sums:
        return len(found), size, None
    each = list(pool.map(lambda x: software_record.sha256(x[1]), found))
    return len(found), size, each[0] if len(each) == 1 else hashlib.sha256("".join(f"{s}  {n}\n" for s, (n, _f) in zip(each, found)).encode()).hexdigest()


def copied(found, clones, old, new):
    """Copies the files of a row, those of git as well; the number of files written."""
    files = [f for _n, f in found]
    for clone in clones:
        files += [f for f in (clone / ".git").rglob("*") if f.is_file()]
    n = 0
    for f in files:
        to = Path(new + str(f)[len(old):])
        if to.exists() and to.stat().st_size == f.stat().st_size:
            continue
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, to)
        n += 1
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("what", choices=("check", "copy", "make"))
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--sums", action="store_true")
    ap.add_argument("--root", action="append", default=[], metavar="NAME=FOLDER")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "nextflow.config")
    a = ap.parse_args(argv)
    given, elsewhere = software_record.parameters(a.config), dict(r.split("=", 1) for r in a.root)
    unknown = [n for n in elsewhere if n not in given]
    if unknown:
        sys.exit(f"ERROR: nextflow.config names no {', '.join(unknown)}")
    roots = sorted(((given[n], f) for n, f in elsewhere.items()), reverse=True)

    def place(name):
        if name not in given:
            sys.exit(f"ERROR: nextflow.config names no {name}")
        for old, new in roots:
            if given[name] == old or given[name].startswith(old + "/"):
                return new + given[name][len(old):]
        return given[name]
    rows, wrong, out = software_record.read_tsv(a.table), 0, []
    if a.what == "copy":
        if any(place(r["parameter"]) == given[r["parameter"]] for r in rows):
            sys.exit("ERROR: copy needs a --root for every root of the table: " + ", ".join(sorted({r["parameter"] for r in rows if place(r["parameter"]) == given[r["parameter"]]})))
        for r in rows:
            base = given[r["parameter"]]
            found = files_of(base, r["path"])
            if not found:
                sys.exit(f"ERROR: {r['parameter']}, {r['path']}: nothing is there")
            print(f"{copied(found, [Path(base) / p for p in r['path'].split(' + ')], base, place(r['parameter']))} files copied\t{r['parameter']}\t{r['what']}", flush=True)
        return 0
    with ThreadPoolExecutor(a.threads) as pool:
        for r in rows:
            n, size, total = measured(files_of(place(r["parameter"]), r["path"]), a.sums or a.what == "make", pool)
            out.append({**r, "files": n, "bytes": size, "sha256": total or r["sha256"]})
            same = n and str(n) == r["files"] and str(size) == r["bytes"] and total in (None, r["sha256"])
            if a.what == "check":
                wrong += not same
                print(f"{'the same' if same else 'NOT THERE' if not n else 'DIFFERENT'}\t{r['parameter']}\t{r['what']}" + ("" if same or not n else f"\t{n} files, {size} bytes here; {r['files']}, {r['bytes']} in the table"))
            elif not n:
                sys.exit(f"ERROR: {r['parameter']}, {r['path']}: nothing is there")
    if a.what == "make":
        head = "".join(ln for ln in open(a.table, encoding="utf-8") if ln.startswith("#"))
        software_record.write_tsv(a.table, COLUMNS, [[r[c] for c in COLUMNS] for r in out], head)
        print(f"{len(out)} rows, {sum(int(r['bytes']) for r in out) / 1e9:.0f} GB")
        return 0
    print(f"{len(rows)} rows, {wrong} not as the table says" + ("" if a.sums else "; checksums were not read"))
    return 1 if wrong else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (software_record.SoftwareError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
