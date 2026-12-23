#!/usr/bin/env python3
"""
test_publish_refresh.py

A published file is refreshed on a resumed run.

Nextflow (25.10.0, tried on a two-process workflow) treats a published file
that already exists in three ways:

  * the task ran in this run: the file is written over;
  * the task came from the cache and the entry is plain: the file is left as
    it is, whatever task wrote it;
  * the task came from the cache and the entry says overwrite: true: the
    file is written over.

A run that is resumed after an input went back to an earlier value takes the
earlier task from the cache. With a plain entry the output tree then keeps
the file of the later task, under the same name, beside newer files of the
steps that ran.

This test requires of every publish entry of the pipeline, in the
configuration and in the modules, one of:

  * overwrite: true;
  * enabled: false (nothing is published);
  * the mark publish_keep_on_resume in a comment of its block, with the
    reason. The mark is for files too large to copy again on every resumed
    run. The number of marked entries is held here, so that a new one is a
    decision and not an omission.
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MARK = "publish_keep_on_resume"
MARKED_ENTRIES = 2

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def closing(text, start, opener, closer):
    """Index just past the bracket that closes the one at `start`."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == opener:
            depth += 1
        elif text[i] == closer:
            depth -= 1
            if depth == 0:
                return i + 1
    raise ValueError("bracket not closed")


def config_entries(text):
    """(selector, block, entry) for every publishDir of a withName block."""
    out = []
    for m in re.finditer(r"withName:\s*('[^']+'|[A-Za-z0-9_]+)\s*\{", text):
        end = closing(text, m.end() - 1, "{", "}")
        block = text[m.end():end]
        for e in re.finditer(r"publishDir\s*=\s*\[", block):
            stop = closing(block, e.end() - 1, "[", "]")
            out.append((m.group(1).strip("'"), block, block[e.start():stop]))
    return out


def refreshed(entry):
    return bool(re.search(r"\boverwrite\s*:\s*true\b", entry))


def disabled(entry):
    return bool(re.search(r"\benabled\s*:\s*false\b", entry))


def marked(block):
    return any(MARK in line for line in block.splitlines()
               if line.strip().startswith("//"))


# ---- the reader itself, on constructed text --------------------------------
SAMPLE = """
process {
    withName: A {
        publishDir = [ path: { "${params.outdir}/a" }, mode: 'copy', overwrite: true,
                       saveAs: { fn -> fn.endsWith('x') ? null : fn } ]
    }
    withName: 'B|C' {
        publishDir = [ enabled: false ]
    }
    withName: D {
        // publish_keep_on_resume: large
        publishDir = [ path: { "${params.outdir}/d" }, mode: 'copy' ]
    }
    withName: E {
        publishDir = [ path: { "${params.outdir}/e" }, mode: 'copy' ]
    }
}
"""
got = config_entries(SAMPLE)
check("reader: four entries", [g[0] for g in got] == ["A", "B|C", "D", "E"], str([g[0] for g in got]))
check("reader: closure inside an entry", got[0][2].rstrip().endswith("]") and "saveAs" in got[0][2])
check("reader: refreshed", [refreshed(g[2]) for g in got] == [True, False, False, False])
check("reader: disabled", [disabled(g[2]) for g in got] == [False, True, False, False])
check("reader: marked", [marked(g[1]) for g in got] == [False, False, True, False])
check("reader: a mark outside a comment does not count",
      not marked('publishDir = [ path: "publish_keep_on_resume" ]'))

# ---- the configuration ------------------------------------------------------
config = (REPO / "conf" / "modules.config").read_text()
entries = config_entries(config)
check("configuration: entries found", len(entries) >= 40, str(len(entries)))
n_written = len(re.findall(r"publishDir\s*=", config))
check("configuration: every publishDir is inside a withName block",
      len(entries) == n_written, f"{len(entries)} read, {n_written} written")

keep = []
for selector, block, entry in entries:
    if disabled(entry):
        continue
    if marked(block):
        keep.append(selector)
        check(f"{selector}: a marked entry does not also set the option", not refreshed(entry))
        check(f"{selector}: a marked entry leaves the option to Nextflow",
              not re.search(r"\boverwrite\s*:", entry),
              "overwrite: false would keep an old file on a run that is not resumed too")
        continue
    check(f"{selector}: overwrite: true", refreshed(entry), " ".join(entry.split())[:120])
check("configuration: number of marked entries", len(keep) == MARKED_ENTRIES, str(keep))
for selector, block, entry in entries:
    if marked(block):
        line = next(l for l in block.splitlines() if MARK in l)
        check(f"{selector}: the mark gives a reason", len(line.split(MARK, 1)[1].strip(" :")) > 10, line.strip())

# ---- other configuration files ---------------------------------------------
for path in [REPO / "nextflow.config"] + sorted((REPO / "conf").glob("*.config")):
    if path.name == "modules.config":
        continue
    text = "\n".join(l for l in path.read_text().splitlines() if not l.strip().startswith(("//", "*", "/*")))
    for m in re.finditer(r"publishDir\s*=\s*\[", text):
        entry = text[m.start():closing(text, m.end() - 1, "[", "]")]
        check(f"{path.name}: overwrite: true", refreshed(entry) or disabled(entry), " ".join(entry.split())[:120])

# ---- the modules -----------------------------------------------------------
n_module = 0
for folder in ("modules", "subworkflows", "workflows"):
    for path in sorted((REPO / folder).rglob("*.nf")):
        for line in path.read_text().splitlines():
            if not re.match(r"\s*publishDir\b", line):
                continue
            n_module += 1
            check(f"{path.relative_to(REPO)}: overwrite: true", refreshed(line) or disabled(line), line.strip()[:120])
check("modules: entries found", n_module >= 1, str(n_module))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
