#!/usr/bin/env python3
"""
test_check_pinned_clone.py

bin/check_pinned_clone.py on a small clone made here.

  1. the commit of the pin, nothing changed, nothing added: passes ("the pin")
  2. the commit plus exactly the recorded added files: passes
  3. a recorded added file with other content: fails
  4. only one of two recorded added files: fails
  5. an added file the table does not list: fails
  6. a tracked file changed: fails
  7. another commit: fails
  8. the check writes nothing to the clone
"""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "check_pinned_clone.py"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def git(d, *a):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, env=env, check=True).stdout.strip()


def snapshot(d):
    return sorted((str(p.relative_to(d)), p.stat().st_mtime_ns, p.stat().st_size)
                  for p in d.rglob("*") if p.is_file())


with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    clone = tmp / "tool"
    (clone / "resources").mkdir(parents=True)
    git(clone, "init", "-q")
    (clone / "run.py").write_text("print(1)\n")
    (clone / "resources" / "a.txt.gz").write_bytes(b"packed")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "one")
    commit = git(clone, "rev-parse", "HEAD")
    one, two = b"first added file\n", b"second added file\n"

    def pin(c=commit):
        rows = ["kind\tpath\tsha256\tbytes\tnote", f"commit\t.\t{c}\t.\t",
                f"added\tresources/a.txt\t{hashlib.sha256(one).hexdigest()}\t{len(one)}\t",
                f"added\tresources/b.txt\t{hashlib.sha256(two).hexdigest()}\t{len(two)}\t"]
        (tmp / "pin.tsv").write_text("# note\n" + "\n".join(rows) + "\n")

    def run():
        return subprocess.run([sys.executable, str(SCRIPT), "--clone", str(clone), "--pin", str(tmp / "pin.tsv")],
                              capture_output=True, text=True)

    pin()
    before = snapshot(clone)
    p = run()
    check("the pin alone passes", p.returncode == 0 and "the pin, nothing added" in p.stdout, p.stderr)
    check("nothing written to the clone", snapshot(clone) == before)
    (clone / "resources" / "a.txt").write_bytes(one)
    p = run()
    check("only one of the recorded additions fails", p.returncode == 1 and "only some" in p.stderr, p.stderr)
    (clone / "resources" / "b.txt").write_bytes(two)
    before = snapshot(clone)
    p = run()
    check("pin plus the recorded additions passes", p.returncode == 0 and "2 recorded added file(s)" in p.stdout and
          commit[:12] in p.stdout, p.stderr)
    check("nothing written to the clone (2)", snapshot(clone) == before)
    (clone / "resources" / "b.txt").write_bytes(b"second added FILE\n")
    p = run()
    check("same size, other content fails", p.returncode == 1 and "checksum differs" in p.stderr, p.stderr)
    (clone / "resources" / "b.txt").write_bytes(two + b"x")
    p = run()
    check("other size fails", p.returncode == 1 and "bytes" in p.stderr, p.stderr)
    (clone / "resources" / "b.txt").write_bytes(two)
    (clone / "extra.txt").write_text("x")
    p = run()
    check("an unlisted added file fails", p.returncode == 1 and "does not list" in p.stderr and "extra.txt" in p.stderr, p.stderr)
    (clone / "extra.txt").unlink()
    (clone / "run.py").write_text("print(2)\n")
    p = run()
    check("a changed tracked file fails", p.returncode == 1 and "tracked file(s) differ" in p.stderr, p.stderr)
    check("the message says neither state matches", "matches neither the pin nor the pin plus" in p.stderr)
    (clone / "run.py").write_text("print(1)\n")
    check("restored clone passes again", run().returncode == 0)
    pin("0" * 40)
    p = run()
    check("another commit fails", p.returncode == 1 and "the pin is 000000000000" in p.stderr, p.stderr)
    (tmp / "pin.tsv").write_text("kind\tpath\tsha256\tbytes\tnote\nadded\tx\ty\t1\t\n")
    p = run()
    check("a pin table without a commit is refused", p.returncode != 0 and "commit row" in p.stderr, p.stderr)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
