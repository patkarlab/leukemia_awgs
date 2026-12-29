#!/usr/bin/env python3
"""
test_pipeline_commit.py

Tests the commit a run was made with (bin/pipeline_commit.py,
pipeline_commit_v1): a run copy is made with a record of the commit and of
its files, and the versions step reads the commit from the record, from a
git checkout, or from what Nextflow states.

Every repository here is made by the test, with made-up files.

record
------
  1. a new copy                                     the files of the commit,
                                                    with their executable
                                                    bit, and the record
  2. local changes of the checkout                  do not enter the copy,
                                                    and are said
  3. the copy made again after a new commit         only the changed file is
                                                    written; the others keep
                                                    their time stamp
  4. a file of the copy that is not of the commit   stops before anything is
                                                    written; removed with
                                                    --remove-stray
  5. a folder the commit has no file in, and        left alone
     the caches Python writes
  6. a copy that is a git checkout; a checkout      stops
     that is none; a commit that does not exist
read
----
  7. a copy with its record                         the commit, and how many
                                                    files were checked
  8. a changed file, a missing file, a file that    "not found", with the
     lost its executable bit, a file that is not    record's commit and the
     of the commit                                  first difference
  9. a record that cannot be read                   "not found"
 10. a git checkout without local change            its commit
 11. a git checkout with a local change in a        "not found"
     tracked file; an untracked file                the commit
 12. no record and no checkout                      what Nextflow states,
                                                    else "not found"
 13. the two lines                                  NAME=VALUE, no = in the
                                                    value, exit status 0
The pipeline
------------
 14. the script                                     is executable

Usage
-----
    python3 tests/test_pipeline_commit.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "pipeline_commit.py"
sys.path.insert(0, str(REPO / "bin"))
import pipeline_commit as pc  # noqa: E402

PASSES = 0
FAILURES = []
OLD = 1_000_000_000


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def git(repo, *args):
    done = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=test",
         "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false",
         *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"git {args}: {done.stderr}")
    return done.stdout.strip()


def put(path, text, runs=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755 if runs else 0o644)


def checkout(folder):
    """A made-up pipeline with one commit; returns (folder, commit)."""
    folder.mkdir()
    git(folder, "init", "-q")
    put(folder / "main.nf", "workflow { }\n")
    put(folder / "bin" / "tool.py", "#!/usr/bin/env python3\nprint(1)\n", True)
    put(folder / "bin" / "helper.py", "VALUE = 1\n")
    put(folder / "assets" / "table.tsv", "a\tb\n1\t2\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "first")
    return folder, git(folder, "rev-parse", "HEAD")


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True)


def read(folder, *more):
    res = run("read", "--project-dir", folder, *more)
    lines = res.stdout.splitlines()
    pairs = dict(line.split("=", 1) for line in lines if "=" in line)
    return (res, pairs.get(pc.ROW_COMMIT, ""), pairs.get(pc.ROW_SOURCE, ""))


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        repo, first = checkout(tmp / "checkout")
        copy = tmp / "run" / "pipeline"

        print("record")
        res = run("record", "--checkout", repo, "--copy", copy)
        files = sorted(p.relative_to(copy).as_posix()
                       for p in copy.rglob("*") if p.is_file())
        check("a new copy holds the files of the commit and the record",
              res.returncode == 0
              and files == ["PIPELINE_COMMIT", "assets/table.tsv",
                            "bin/helper.py", "bin/tool.py", "main.nf"]
              and (copy / "bin" / "tool.py").read_text()
              == (repo / "bin" / "tool.py").read_text(),
              f"{res.stderr[-300:]} {files}")
        check("... with the executable bit git holds, and no git folder",
              os.access(copy / "bin" / "tool.py", os.X_OK)
              and not os.access(copy / "bin" / "helper.py", os.X_OK)
              and not (copy / ".git").exists())
        commit, listed = pc.load_record(copy / "PIPELINE_COMMIT")
        check("the record names the commit and every file with its checksum",
              commit == first and sorted(listed) == files[1:]
              and listed["bin/tool.py"]
              == (pc.sha256((repo / "bin" / "tool.py").read_bytes()), True)
              and listed["main.nf"][1] is False, str(listed))
        check("it says what it did", f"commit {first}" in res.stdout
              and "4 files: 4 written, 0 already as in the commit" in res.stdout,
              res.stdout)

        put(repo / "bin" / "helper.py", "VALUE = 2\n")
        other = tmp / "run" / "other"
        res = run("record", "--checkout", repo, "--copy", other)
        check("local changes of the checkout do not enter the copy, and "
              "are said",
              res.returncode == 0
              and (other / "bin" / "helper.py").read_text() == "VALUE = 1\n"
              and "local changes in 1 tracked file(s)" in res.stdout,
              res.stdout + res.stderr[-200:])

        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "second")
        second = git(repo, "rev-parse", "HEAD")
        for path in copy.rglob("*"):
            if path.is_file():
                os.utime(path, (OLD, OLD))
        res = run("record", "--checkout", repo, "--copy", copy)
        stamps = {p.relative_to(copy).as_posix(): int(p.stat().st_mtime)
                  for p in copy.rglob("*") if p.is_file()}
        check("the copy made again after a new commit: the changed file is "
              "written, the others keep their time stamp",
              res.returncode == 0
              and "4 files: 1 written, 3 already as in the commit" in res.stdout
              and (copy / "bin" / "helper.py").read_text() == "VALUE = 2\n"
              and stamps["bin/helper.py"] != OLD
              and all(stamps[p] == OLD for p in
                      ("main.nf", "bin/tool.py", "assets/table.tsv")),
              f"{res.stdout} {stamps}")
        check("... and the record names the new commit",
              pc.load_record(copy / "PIPELINE_COMMIT")[0] == second)
        res = run("record", "--checkout", repo, "--copy", copy, "--commit", first)
        check("--commit: the copy of an earlier commit",
              res.returncode == 0
              and (copy / "bin" / "helper.py").read_text() == "VALUE = 1\n"
              and pc.load_record(copy / "PIPELINE_COMMIT")[0] == first,
              res.stdout + res.stderr[-200:])
        run("record", "--checkout", repo, "--copy", copy)

        put(copy / "bin" / "stray.py", "print(2)\n")
        put(copy / "work" / "ab" / "task.txt", "a task\n")
        put(copy / "bin" / "__pycache__" / "helper.cpython-311.pyc", "cache\n")
        put(copy / "bin" / "helper.py", "VALUE = 3\n")
        res = run("record", "--checkout", repo, "--copy", copy)
        check("a file of the copy that is not of the commit stops the "
              "script before anything is written",
              res.returncode != 0 and "bin/stray.py" in res.stderr
              and "work/ab" not in res.stderr and "__pycache__" not in res.stderr
              and (copy / "bin" / "helper.py").read_text() == "VALUE = 3\n",
              res.stderr[-300:])
        res = run("record", "--checkout", repo, "--copy", copy, "--remove-stray")
        check("--remove-stray removes it; a folder the commit has no file "
              "in and the caches of Python are left alone",
              res.returncode == 0 and not (copy / "bin" / "stray.py").exists()
              and "1 not of the commit removed" in res.stdout
              and (copy / "work" / "ab" / "task.txt").is_file()
              and (copy / "bin" / "__pycache__"
                   / "helper.cpython-311.pyc").is_file()
              and (copy / "bin" / "helper.py").read_text() == "VALUE = 2\n",
              res.stdout + res.stderr[-200:])

        bad = {
            "a copy that is a git checkout":
                ("record", "--checkout", repo, "--copy", repo),
            "a checkout that is none":
                ("record", "--checkout", copy, "--copy", tmp / "run" / "x"),
            "a commit that does not exist":
                ("record", "--checkout", repo, "--copy", tmp / "run" / "y",
                 "--commit", "no_such_commit"),
        }
        for what, args in bad.items():
            res = run(*args)
            check(f"{what}: the script stops",
                  res.returncode != 0 and "pipeline_commit:" in res.stderr
                  and not (tmp / "run" / "x").exists()
                  and not (tmp / "run" / "y").exists(), res.stderr[-200:])

        print("read")
        res, commit, source = read(copy)
        check("a copy with its record: the commit, and how many files were "
              "checked against it",
              res.returncode == 0 and commit == second
              and "PIPELINE_COMMIT" in source and "4 files checked" in source,
              res.stdout + res.stderr[-200:])
        check("the two lines are NAME=VALUE with no = in the value",
              len(res.stdout.splitlines()) == 2
              and all(line.count("=") == 1 for line in res.stdout.splitlines()),
              res.stdout)

        def broken(what, change, undo, expect):
            change()
            res, commit, source = read(copy)
            check(f"{what}: 'not found', with the commit of the record and "
                  f"the difference",
                  res.returncode == 0 and commit == pc.NOT_FOUND
                  and second in source and expect in source, res.stdout)
            undo()

        tool = copy / "bin" / "tool.py"
        text = tool.read_text()
        broken("a changed file", lambda: tool.write_text(text + "# more\n"),
               lambda: tool.write_text(text), "bin/tool.py: changed")
        broken("a missing file", tool.unlink,
               lambda: put(tool, text, True), "bin/tool.py: missing")
        broken("a file that lost its executable bit",
               lambda: tool.chmod(0o644), lambda: tool.chmod(0o755),
               "bin/tool.py: executable bit changed")
        stray = copy / "assets" / "more.tsv"
        broken("a file that is not of the commit",
               lambda: put(stray, "x\n"), stray.unlink,
               "assets/more.tsv: not of the commit")
        res, commit, _ = read(copy)
        check("put back as it was: the commit again",
              commit == second, res.stdout)

        record = copy / "PIPELINE_COMMIT"
        kept = record.read_text()
        for what, text in {
                "a record without a commit":
                    "\n".join(l for l in kept.splitlines()
                              if not l.startswith("commit")) + "\n",
                "a record with a line that is none of its lines":
                    kept + "something else\n",
                "a record without files": f"commit\t{second}\n"}.items():
            record.write_text(text)
            res, commit, source = read(copy)
            check(f"{what}: 'not found'",
                  res.returncode == 0 and commit == pc.NOT_FOUND
                  and "PIPELINE_COMMIT" in source, res.stdout)
        record.write_text(kept)

        res, commit, source = read(repo)
        check("a git checkout without local change: its commit",
              res.returncode == 0 and commit == second
              and "git checkout" in source, res.stdout)
        put(repo / "notes.txt", "not tracked\n")
        res, commit, _ = read(repo)
        check("... an untracked file does not change that",
              commit == second, res.stdout)
        put(repo / "main.nf", "workflow { } // changed\n")
        res, commit, source = read(repo, "--nextflow-commit", "f" * 40)
        check("a git checkout with a local change in a tracked file: 'not "
              "found', whatever Nextflow states",
              res.returncode == 0 and commit == pc.NOT_FOUND
              and second in source and "local changes in 1 tracked" in source,
              res.stdout)

        plain = tmp / "plain"
        put(plain / "main.nf", "workflow { }\n")
        res, commit, source = read(plain, "--nextflow-commit", "a" * 40)
        check("no record and no checkout: what Nextflow states",
              res.returncode == 0 and commit == "a" * 40
              and source == "stated by Nextflow", res.stdout)
        res, commit, source = read(plain)
        check("... and without that: 'not found', with the reason",
              res.returncode == 0 and commit == pc.NOT_FOUND
              and "no record of the copy" in source, res.stdout)
        res = run("read", "--project-dir", tmp / "absent")
        check("a folder that is not there: the script stops",
              res.returncode != 0 and "pipeline_commit:" in res.stderr)

    print("The pipeline")
    check("the script is executable", os.access(SCRIPT, os.X_OK))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
