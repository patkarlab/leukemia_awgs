#!/usr/bin/env python3
"""
pipeline_commit.py

Says which commit of the pipeline a run was made with.

A run is often started from a plain copy of the pipeline, without its git
folder, and Nextflow then knows no commit. So the copy is made by this
script, which writes beside the code the commit it was made from and the
checksum of every file, and the versions step reads that record and checks
the copy against it. A copy that was changed after it was made has no
commit, and the versions table says so.

record: make or bring up to date the copy a run is started from
---------------------------------------------------------------
  pipeline_commit.py record --checkout REPO --copy DIR [--commit REV]
                            [--remove-stray]

The files of the commit (HEAD of the checkout unless --commit is given) are
written into DIR as git holds them; local changes of the checkout do not
enter. A file of DIR that already holds the bytes of the commit is left as
it is, with its time stamp, so that a resumed run still finds its cache. A
file of DIR that is not of the commit, in a folder the commit has files in,
stops the script before anything is written; --remove-stray removes such
files. Folders the commit has no file in (work, results) are not looked
at, and neither are the caches Python writes (__pycache__, *.pyc).
The record is written last:

  DIR/PIPELINE_COMMIT    commit <id>; recorded <time>; then one line per
                         file: file, sha256, x or - (executable), path

read: the rows for the versions table
-------------------------------------
  pipeline_commit.py read --project-dir DIR [--nextflow-commit ID]

Prints two lines NAME=VALUE for collect_versions.py --also-file:

  pipeline commit=<id>, or "not found"
  pipeline commit read from=<where the id was read, or why none was found>

In this order:
  1. the record of a copy, when every file of the record is in the copy
     with its checksum and its executable bit, and the folders of the
     commit hold no other file;
  2. a git checkout whose tracked files have no local change;
  3. the commit Nextflow states (a run of a pulled repository);
  4. otherwise "not found", with the reason. A record that the copy no
     longer matches, or a checkout with local changes, is "not found": the
     commit would not say what code ran.

Exit status 0 from read in each of these cases: the table says what was
found, and the pipeline checks decide what a missing commit means.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

__version__ = "0.1.0"

RECORD = "PIPELINE_COMMIT"
NOT_FOUND = "not found"
ROW_COMMIT = "pipeline commit"
ROW_SOURCE = "pipeline commit read from"
COMMIT_ID = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
CACHE_FOLDER = "__pycache__"
CACHE_SUFFIX = ".pyc"
SHOWN = 10


class CommitError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def executable(path: Path) -> bool:
    return bool(path.stat().st_mode & 0o111)


def git(repo: Path, *args, binary=False):
    """The output of a git command in a checkout; CommitError when git
    cannot be run or refuses."""
    try:
        done = subprocess.run(["git", "-C", str(repo), *args],
                              capture_output=True, check=False)
    except OSError as exc:
        raise CommitError(f"git could not be run ({exc.strerror})") from exc
    if done.returncode != 0:
        lines = done.stderr.decode(errors="replace").strip().splitlines()
        raise CommitError("git " + args[0] + " failed"
                          + (f": {lines[0]}" if lines else ""))
    return done.stdout if binary else done.stdout.decode().strip()


# --------------------------------------------------------------------------
# the record
# --------------------------------------------------------------------------

def write_record(copy: Path, commit: str, files: dict) -> None:
    """files: {path: (sha256, executable)}."""
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [f"# The commit this copy of the pipeline was made from, and its "
             f"files (bin/pipeline_commit.py record).",
             f"commit\t{commit}", f"recorded\t{now}"]
    for path in sorted(files):
        digest, runs = files[path]
        lines.append(f"file\t{digest}\t{'x' if runs else '-'}\t{path}")
    tmp = copy / (RECORD + ".tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.replace(tmp, copy / RECORD)


def load_record(path: Path):
    """(commit, {path: (sha256, executable)}); CommitError for a record
    that cannot be read."""
    commit, files = "", {}
    try:
        text = path.read_text()
    except (OSError, UnicodeDecodeError) as exc:
        raise CommitError(f"the record cannot be read ({exc})") from exc
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if cells[0] == "commit" and len(cells) == 2:
            commit = cells[1].strip()
        elif cells[0] == "recorded" and len(cells) == 2:
            continue
        elif cells[0] == "file" and len(cells) == 4 and cells[2] in ("x", "-"):
            files[cells[3]] = (cells[1], cells[2] == "x")
        else:
            raise CommitError(f"line {number} of the record is not a line "
                              f"of a record")
    if not COMMIT_ID.match(commit):
        raise CommitError("the record names no commit")
    if not files:
        raise CommitError("the record lists no file")
    return commit, files


def cache_file(rel: Path) -> bool:
    return CACHE_FOLDER in rel.parts or rel.suffix == CACHE_SUFFIX


def stray_files(copy: Path, files) -> list:
    """Files of the copy that the commit does not hold, in the folders the
    commit has files in."""
    folders = sorted({Path(p).parts[0] for p in files if len(Path(p).parts) > 1})
    stray = []
    for folder in folders:
        top = copy / folder
        if not top.is_dir():
            continue
        for found in sorted(top.rglob("*")):
            if found.is_dir() and not found.is_symlink():
                continue
            rel = found.relative_to(copy)
            if cache_file(rel) or rel.as_posix() in files:
                continue
            stray.append(rel.as_posix())
    return stray


def differences(copy: Path, files) -> list:
    """What makes the copy differ from the record, one text per file."""
    found = []
    for path in sorted(files):
        digest, runs = files[path]
        target = copy / path
        if target.is_symlink() or not target.is_file():
            found.append(f"{path}: missing")
        elif sha256(target.read_bytes()) != digest:
            found.append(f"{path}: changed")
        elif executable(target) != runs:
            found.append(f"{path}: executable bit changed")
    return found + [f"{path}: not of the commit"
                    for path in stray_files(copy, files)]


# --------------------------------------------------------------------------
# read
# --------------------------------------------------------------------------

def read_commit(project: Path, stated: str = ""):
    """(commit or "not found", where it was read or why not)."""
    record = project / RECORD
    if record.is_file():
        try:
            commit, files = load_record(record)
        except CommitError as exc:
            return NOT_FOUND, f"{RECORD}: {exc}"
        wrong = differences(project, files)
        if wrong:
            return NOT_FOUND, (
                f"{RECORD} names {commit}, but {len(wrong)} file(s) of the "
                f"copy differ from that commit (first: {wrong[0]})")
        return commit, (f"{RECORD}, written when the copy was made; "
                        f"{len(files)} files checked against it")
    if (project / ".git").exists():
        try:
            commit = git(project, "rev-parse", "--verify", "HEAD^{commit}")
            changed = [line for line in git(
                project, "status", "--porcelain",
                "--untracked-files=no").splitlines() if line.strip()]
        except CommitError as exc:
            return NOT_FOUND, f"a git checkout, but {exc}"
        if changed:
            return NOT_FOUND, (
                f"a git checkout at {commit} with local changes in "
                f"{len(changed)} tracked file(s)")
        return commit, "the git checkout, no local change in a tracked file"
    stated = (stated or "").strip()
    if stated:
        return stated, "stated by Nextflow"
    return NOT_FOUND, ("no record of the copy, no git checkout and no "
                       "commit stated by Nextflow")


def read(args) -> int:
    if not args.project_dir.is_dir():
        raise CommitError(f"not a folder: {args.project_dir}")
    commit, source = read_commit(args.project_dir, args.nextflow_commit)
    source = " ".join(source.replace("=", ":").split())
    print(f"{ROW_COMMIT}={commit}")
    print(f"{ROW_SOURCE}={source}")
    return 0


# --------------------------------------------------------------------------
# record
# --------------------------------------------------------------------------

def commit_files(repo: Path, commit: str) -> dict:
    """{path: (bytes, executable)} of a commit, as git archives it."""
    data = git(repo, "archive", "--format=tar", commit, binary=True)
    files = {}
    with tempfile.TemporaryFile() as fh:
        fh.write(data)
        fh.seek(0)
        with tarfile.open(fileobj=fh, mode="r:") as tar:
            for member in tar:
                if member.isdir() or member.name == "pax_global_header":
                    continue
                rel = Path(member.name)
                if (not member.isfile() or rel.is_absolute()
                        or ".." in rel.parts):
                    raise CommitError(
                        f"the commit holds an entry that is not a plain "
                        f"file: {member.name}")
                files[rel.as_posix()] = (tar.extractfile(member).read(),
                                         bool(member.mode & 0o111))
    if not files:
        raise CommitError("the commit holds no file")
    return files


def set_executable(path: Path, runs: bool) -> None:
    path.chmod(0o755 if runs else 0o644)


def record(args) -> int:
    repo, copy = args.checkout, args.copy
    if not (repo / ".git").exists():
        raise CommitError(f"not a git checkout: {repo}")
    if (copy / ".git").exists():
        raise CommitError(f"{copy} is a git checkout: it states its own "
                          f"commit and takes no record")
    commit = git(repo, "rev-parse", "--verify", f"{args.commit}^{{commit}}")
    files = commit_files(repo, commit)
    local = [line for line in git(repo, "status", "--porcelain",
                                  "--untracked-files=no").splitlines()
             if line.strip()]

    stray = stray_files(copy, files) if copy.is_dir() else []
    if stray and not args.remove_stray:
        shown = ", ".join(stray[:SHOWN]) + (" ..." if len(stray) > SHOWN else "")
        raise CommitError(
            f"{len(stray)} file(s) of {copy} are not of commit {commit}: "
            f"{shown}. Nothing was written; --remove-stray removes them")

    copy.mkdir(parents=True, exist_ok=True)
    written = kept = 0
    for path in sorted(files):
        data, runs = files[path]
        target = copy / path
        if (target.is_file() and not target.is_symlink()
                and target.read_bytes() == data):
            kept += 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                target.unlink()
            tmp = target.with_name(target.name + ".tmp_record")
            tmp.write_bytes(data)
            os.replace(tmp, target)
            written += 1
        if executable(target) != runs:
            set_executable(target, runs)
    for path in stray:
        (copy / path).unlink()
    write_record(copy, commit, {p: (sha256(d), x) for p, (d, x) in files.items()})

    print(f"commit {commit}")
    print(f"{len(files)} files: {written} written, {kept} already as in the "
          f"commit, {len(stray)} not of the commit removed")
    if local:
        print(f"note: the checkout has local changes in {len(local)} tracked "
              f"file(s); they are not in the copy")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record", help="make the copy a run is started from")
    rec.add_argument("--checkout", required=True, type=Path)
    rec.add_argument("--copy", required=True, type=Path)
    rec.add_argument("--commit", default="HEAD")
    rec.add_argument("--remove-stray", action="store_true")
    rec.set_defaults(run=record)
    rd = sub.add_parser("read", help="the rows for the versions table")
    rd.add_argument("--project-dir", required=True, type=Path)
    rd.add_argument("--nextflow-commit", default="")
    rd.set_defaults(run=read)
    args = ap.parse_args(argv)
    try:
        return args.run(args)
    except CommitError as exc:
        sys.stderr.write(f"pipeline_commit: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
