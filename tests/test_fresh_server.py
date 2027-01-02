#!/usr/bin/env python3
"""
test_fresh_server.py

tools/fresh_server.sh, which brings the pipeline to a server that has never seen it. Nothing is installed or run here.
  1  the shell reads it; without a word it says what it does; a wrong option, a missing folder and a folder under /home stop it
  2  it holds no key, no name of a project, no price, and no address but those of git, Rocky and Nextflow
  3  its version of Nextflow is the one in the table of software
  4  look runs here; install is refused to a user who is not root
  5  the saved images: a file that is not as its sum says stops the loading
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import software_record  # noqa: E402

SCRIPT = REPO / "tools" / "fresh_server.sh"
failures = []


def check(name, good, what=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {what}"))
    if not good:
        failures.append(name)


def run(*args):
    r = subprocess.run(["bash", str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    text = SCRIPT.read_text(encoding="utf-8")
    check("1 the shell reads it", subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0)
    code, said = run()
    check("1 what it does", code == 2 and "fresh_server.sh WORD" in said and "compare" in said, said)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        check("1 a wrong option", run("look", "--place", t, "--what", "x")[0] == 2)
        check("1 no folder", run("look", "--place", t / "none")[0] == 1)
        check("1 a folder under /home", run("look", "--place", "/home")[0] == 1)
        addresses = set(re.findall(r"https?://([^/\"' ]+)", text))
        check("2 addresses", addresses <= {"github.com", "dl.rockylinux.org", "www.nextflow.io"}, addresses)
        check("2 no key, project or price", not re.search(r"(?i)token|secret|password|api[_-]?key|gcloud|--project|\busd\b|\binr\b|per hour", text))
        rows = [r for r in software_record.read_tsv(REPO / "assets" / "software.tsv") if "nextflow" in " ".join(r.values()).lower()]
        version = re.search(r"^NEXTFLOW=(\S+)", text, re.M)[1]
        check("3 the version of Nextflow", any(version in r.values() for r in rows) if rows else version in (REPO / "docs" / "IMAGES.md").read_text(encoding="utf-8"), version)
        code, said = run("look", "--place", t)
        check("4 look", "AVX-512" in said and "memory" in said and code in (0, 1), said)
        if os.getuid():
            check("4 install is for root", run("install", "--place", t)[0] == 1)
        (t / "images_saved").mkdir()
        (t / "images_saved" / "x.tar.zst").write_text("an image\n")
        (t / "images_saved" / "SHA256SUMS").write_text("0" * 64 + "  x.tar.zst\n")
        code, said = run("images", "--place", t)
        check("5 an image that is not as its sum says", code == 1 and "not as SHA256SUMS says" in said and not (t / "refs").exists(), said)
    print("failed" if failures else "passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
