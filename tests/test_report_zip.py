#!/usr/bin/env python3
"""
test_report_zip.py

bin/make_report_zip.sh must not fail after it has written the archive.

The script runs under 'set -o pipefail'. It used to measure the longest
path in the archive with '... | sort -rn | head -1'; head exits after one
line, and when sort still has output to write it is killed by SIGPIPE and
the script exits 141 with the archive complete. On a real run that was a
race, lost once on a bundle of 2,789 entries. Here the listing is made
larger than a pipe buffer (30,000 entries), so the old script fails every
time and the test does not depend on timing.

Checks
------
 1. the script exits 0 on a 30,000-entry bundle
 2. the archive holds every entry
 3. no shell script in bin/ that sets pipefail ends a pipe in 'head'
    without '|| true' (the pattern, wherever it reappears)

Usage
-----
    python3 tests/test_report_zip.py [--tmp DIR]
Exit status 0 when every check passes, 1 otherwise. Skips checks 1 and 2,
and says so, where zip or unzip is not installed.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "make_report_zip.sh"
ENTRIES = 30000

FAILURES = []
PASSES = 0


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tmp", type=Path, default=None,
                    help="directory for the scratch bundle [system default]")
    args = ap.parse_args()

    print("make_report_zip.sh on a large bundle")
    if not (shutil.which("zip") and shutil.which("unzip")):
        print("  skipped: zip or unzip is not installed")
    else:
        root = Path(tempfile.mkdtemp(prefix="report_zip_", dir=args.tmp))
        try:
            igv = root / "report" / "S1" / "igv"
            igv.mkdir(parents=True)
            for i in range(ENTRIES):
                (igv / f"e{i}.html").touch()
            p = subprocess.run(
                ["bash", str(SCRIPT), "report", "--no-bam", "--force",
                 "--out", "."], cwd=root, capture_output=True, text=True)
            check(f"exit 0 on a bundle of {ENTRIES} entries",
                  p.returncode == 0,
                  f"exit {p.returncode}; {p.stderr[-300:]}")
            m = re.search(r"^Entries: (\d+)", p.stdout, re.M)
            check("the archive holds every entry",
                  m is not None and int(m.group(1)) >= ENTRIES,
                  p.stdout[-300:])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    print("pipes into head under pipefail")
    offenders = []
    for sh in sorted((REPO / "bin").glob("*.sh")):
        text = sh.read_text()
        if "pipefail" not in text:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            code = line.split("#", 1)[0] if line.lstrip().startswith("#") else line
            if re.search(r"\|\s*head\b", code) and "|| true" not in code:
                offenders.append(f"{sh.name}:{n}")
    check("no script in bin/ that sets pipefail pipes into head without "
          "'|| true'", not offenders, ", ".join(offenders))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  failed: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
