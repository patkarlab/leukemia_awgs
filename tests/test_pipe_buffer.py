#!/usr/bin/env python3
"""bin/pipe_buffer.py: what goes in comes out, a slow or a fast side changes nothing, and a broken pipe is an error."""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = str(REPO / "bin/pipe_buffer.py")
n = [0, 0]


def check(name, ok, detail=""):
    n[0 if ok else 1] += 1
    if not ok:
        print(f"FAIL {name} {detail}")


def shell(command, **kw):
    return subprocess.run(["bash", "-o", "pipefail", "-c", command], capture_output=True, **kw)


with tempfile.TemporaryDirectory() as tmp:
    data = os.urandom(7_340_033) + b"\n\0last"
    source = Path(tmp, "in")
    source.write_bytes(data)
    want = hashlib.md5(data).hexdigest()
    for size in ("1", "300K", "1M", "64M"):
        r = shell(f"'{TOOL}' --size {size} < '{source}'")
        check(f"1 {size}: byte for byte", r.returncode == 0 and hashlib.md5(r.stdout).hexdigest() == want, r.stderr[-200:])
    r = shell(f"cat '{source}' | '{TOOL}' --size 2M | (sleep 1; md5sum)")
    check("2 a reader that starts late", r.stdout.split()[:1] == [want.encode()], r.stdout)
    held = int(r.stderr.decode().split(", ")[1].split()[0])
    check("3 it holds no more than it may, by one read", 0 < held <= (2 << 20) + (1 << 20), held)
    r = shell(f"(head -c 100000 '{source}'; sleep 1; tail -c +100001 '{source}') | '{TOOL}' --size 2M | md5sum")
    check("4 a writer that stops for a while", r.stdout.split()[:1] == [want.encode()], r.stdout)
    r = shell(f"'{TOOL}' < /dev/null")
    check("5 nothing in, nothing out", r.returncode == 0 and r.stdout == b"", r)
    r = shell(f"yes | '{TOOL}' --size 1M | head -1 > /dev/null; echo ${{PIPESTATUS[1]}}")
    check("6 the program after it has gone", r.stdout.strip() == b"1" and b"has ended before" in r.stderr, r)
    r = shell(f"(cat '{source}'; exit 3) | '{TOOL}' | cat > /dev/null")
    check("7 an error before it stays one under pipefail", r.returncode == 3, r.returncode)
    r = shell(f"'{TOOL}' --size 0 < /dev/null")
    check("8 a size that is none is refused", r.returncode == 2 and b"not a size" in r.stderr, r)
r = shell(f"'{TOOL}' --version")
check("9 the version", r.stdout.decode().split()[-1].count(".") == 2, r.stdout)

print(f"{n[0]} passed, {n[1]} failed")
sys.exit(1 if n[1] else 0)
