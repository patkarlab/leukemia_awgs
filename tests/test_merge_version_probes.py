#!/usr/bin/env python3
"""
test_merge_version_probes.py

The version file of the step that merges the structural variant callers.

The step's script runs with `set -euo pipefail` and writes versions.yml from
two probes. Until this test was written the first read

    SURVIVOR --version 2>&1 | head -1 | awk '{print $NF}' || echo unknown

SURVIVOR prints 27 lines for --version. `head -1` stops after the first and
closes the pipe; SURVIVOR is ended by the closed pipe, pipefail makes the
probe count as failed, and the fallback is written after the value. Every
task run before this test was written wrote

    SURVIVOR: format)
    unknown

two lines, neither of them the version: "format)" is the last word of the
program's title line.

This test takes the version block from the module as the task would run it
and runs it under `set -euo pipefail` with constructed programs named
SURVIVOR and bcftools in front of the search path:

  * a program that prints its title, its version and many further lines,
    slowly enough that a reader of one line has gone;
  * the same, ending with a non-zero status;
  * a program that prints no version line;
  * no program of that name at all.

In every case the file must hold one line per tool, and the version where
one was printed. The earlier form of the probe is run through the same
harness first, to show that the harness sees the fault.
"""

import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = REPO / "modules" / "local" / "survivor_merge.nf"

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def version_block(module_text):
    """The lines between the here-document's opening and its end, of the
    script section, as bash receives them."""
    script = module_text.split("\n    script:", 1)[1].split("\n    stub:", 1)[0]
    m = re.search(r"cat <<-END_VERSIONS > versions\.yml\n(.*?)\n\s*END_VERSIONS", script, re.S)
    lines = m.group(1).split("\n")
    out = []
    for line in lines:
        line = line[4:] if line.startswith("    ") else line      # the indent Nextflow strips
        line = line.replace("${task.process}", "PROCESS")
        line = line.replace("\\$", "$").replace("\\\\", "\\")      # the escapes of a Groovy string
        out.append(line)
    return out


def program(folder, name, body):
    path = Path(folder) / name
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


TITLE = 'echo "Program: SURVIVOR (Tools for Structural Variations in the VCF format)"\n'
VERSION = 'echo "Version: 1.0.7"\n'
MANY = 'sleep 0.3\nfor i in $(seq 1 3000); do echo "line $i of the usage text"; done\n'
BCFTOOLS = 'echo "bcftools 1.23.1"\necho "Using htslib 1.23.1"\n' + MANY


def shell_tools(folder):
    """The programs of the system's own folders by link, but for the two of the
    step. A system may have a real bcftools there (apt installs it so), and it
    must not answer for the one a case leaves out."""
    for place in ("/usr/bin", "/bin"):
        for path in Path(place).iterdir():
            link = Path(folder) / path.name
            if path.name not in ("SURVIVOR", "bcftools") and not link.is_symlink():
                link.symlink_to(path)
    return str(folder)


TOOLS = tempfile.TemporaryDirectory()
SHELL_TOOLS = shell_tools(TOOLS.name)


def run(block, survivor, bcftools=BCFTOOLS):
    """Run the block under the task's shell options; (exit status, lines)."""
    with tempfile.TemporaryDirectory() as tmp:
        if survivor is not None:
            program(tmp, "SURVIVOR", survivor)
        if bcftools is not None:
            program(tmp, "bcftools", bcftools)
        script = "set -euo pipefail\ncat <<END_VERSIONS\n" + "\n".join(block) + "\nEND_VERSIONS\n"
        env = dict(os.environ)
        # only the constructed programs and the shell's own tools: a real
        # SURVIVOR further down the path must not answer for a missing one
        env["PATH"] = tmp + ":" + SHELL_TOOLS
        done = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env)
        return done.returncode, done.stdout.split("\n")[:-1]


# ---- the harness sees the fault of the earlier form -------------------------
EARLIER = ['"PROCESS":',
           "    SURVIVOR: $(SURVIVOR --version 2>&1 | head -1 | awk '{print $NF}' || echo unknown)",
           "    bcftools: $(bcftools --version | head -1 | awk '{print $NF}')"]
status, lines = run(EARLIER, TITLE + VERSION + MANY)
check("earlier form: the task does not stop", status == 0, str(status))
check("earlier form: a second line is written", lines[1:3] == ["    SURVIVOR: format)", "unknown"], str(lines))

# ---- the block of the module -------------------------------------------------
block = version_block(MODULE.read_text())
check("module: the block has the two tools",
      len(block) == 3 and block[1].lstrip().startswith("SURVIVOR:") and block[2].lstrip().startswith("bcftools:"),
      str(block))
check("module: no shell text of Groovy is left in the block", not any("\\$" in b or "${" in b for b in block), str(block))

CASES = [
    ("prints its version, then many lines", TITLE + VERSION + MANY, "1.0.7"),
    ("the same, and ends with a non-zero status", TITLE + VERSION + MANY + "exit 1\n", "1.0.7"),
    ("ends with a non-zero status at once", TITLE + VERSION + "exit 255\n", "1.0.7"),
    ("the version line comes late", TITLE + MANY + VERSION, "1.0.7"),
    ("prints no version line", TITLE + MANY, "unknown"),
    ("prints nothing", "exit 0\n", "unknown"),
    ("is not installed", None, "unknown"),
]
for name, survivor, expected in CASES:
    status, lines = run(block, survivor)
    check(f"SURVIVOR {name}: the task does not stop", status == 0, str(status))
    check(f"SURVIVOR {name}: one line per tool", len(lines) == 3, str(lines))
    check(f"SURVIVOR {name}: {expected}", len(lines) > 1 and lines[1] == f"    SURVIVOR: {expected}", str(lines[:3]))
    check(f"SURVIVOR {name}: bcftools beside it", len(lines) > 2 and lines[2] == "    bcftools: 1.23.1", str(lines[:3]))

# the second tool: ended by the closed pipe, ending non-zero, or absent
for name, bcftools, expected in [
        ("ends with a non-zero status", 'echo "bcftools 1.23.1"\n' + MANY + "exit 1\n", "    bcftools: 1.23.1"),
        ("is not installed", None, "    bcftools:")]:
    status, lines = run(block, TITLE + VERSION, bcftools)
    check(f"bcftools {name}: the task does not stop", status == 0, str(status))
    check(f"bcftools {name}: one line per tool", len(lines) == 3, str(lines))
    check(f"bcftools {name}: its line", len(lines) > 2 and lines[2].rstrip() == expected, str(lines[:3]))

# ---- the form itself ----------------------------------------------------------
text = MODULE.read_text()
script = text.split("\n    script:", 1)[1].split("\n    stub:", 1)[0]
check("module: the script sets pipefail (what makes the guard necessary)", "set -euo pipefail" in script)
check("module: no fallback after a pipe in a version probe",
      not re.search(r"\|[^|\n]*\|\| echo", "\n".join(block)), str(block))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
