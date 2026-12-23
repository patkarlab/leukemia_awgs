#!/usr/bin/env python3
"""
Caller merge: the version probes cannot write a second line.

  Laboratory instruction of 23 Dec 2026 (merge fix 4 of 5): port the
  guard on the version probe of SURVIVOR from the myeloma pipeline.

  The fault was not only possible here; it happened in every task. The
  step's script sets pipefail. SURVIVOR prints 27 lines for --version; the
  probe read the first with head -1, which closes the pipe on the program;
  the probe then counts as failed and its fallback is written after the
  value. All ten version files of this step in the December runs read

      SURVIVOR: format)
      unknown

  The task does not stop (a failed command substitution inside a
  here-document does not), so nothing showed it. The file is not valid
  YAML, and "format)" is the last word of the program's title line, not a
  version.

  modules/local/survivor_merge.nf
      Both probes of the version block have their producer in the guard
      of the myeloma pipeline, { tool --version || true; }, so that the
      program's exit, or its end by a closed pipe, cannot reach the probe.
      One departure from the myeloma line, because the guard alone gives
      "format)" on one line: SURVIVOR's version is read from the line that
      begins "Version:" (awk reads to the end and prints that word, or
      "unknown"), and the fallback after the pipe is gone. The myeloma
      pipeline's own line writes "format)" as well; that repository is
      not edited from here.

  tests/test_merge_version_probes.py (new)
      Takes the version block from the module as the task runs it and
      runs it under set -euo pipefail with constructed programs named
      SURVIVOR and bcftools: one that prints its version and then 3,000
      lines after a pause, the same ending non-zero, one with the version
      line last, one without a version line, one that prints nothing, and
      no program at all. One line per tool in every case, the version
      where one was printed, "unknown" otherwise. The earlier form is run
      through the same harness first and writes the two lines above. On
      the tree before this commit 20 of the 40 checks fail.

  The script of the step changes, so its tasks run again on a resumed
  run, with the table steps that read the merged calls.

  Not changed: the other version probes of the pipeline. A scan of the
  391 version files of the December runs found no other file with a line
  that is not a name and a value for this reason: the other probes that
  read one line (head -1) have no fallback and cannot write a second
  line, and the two with a fallback (the report archive steps) read to
  the end. Guarding them would change the script of their steps, the two
  alignment steps among them, which would then run again. One other
  malformed file was found, of another cause: the pharmacogenomic engine
  step writes the end mark of its here-document into its version file
  (the script holds lines at the first column, so the indent before the
  mark is not stripped). It is recorded for the commit that next changes
  that step.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'modules/local/survivor_merge.nf': [('\n    cat <<-END_VERSIONS > versions.yml\n', '\n    # version_probe_guard_v1. SURVIVOR prints 27 lines for --version. A\n    # reader that stops at the first line closes the pipe on it; with\n    # pipefail the probe then counts as failed and a fallback after the\n    # pipe is written as a second line of the file. The producer of each\n    # probe is guarded, as in mm-awgs-nextflow, so that its exit cannot\n    # reach the probe. SURVIVOR\'s version is on the line that begins\n    # "Version:", not on the first line; awk reads to the end and prints\n    # that word, or "unknown".\n    cat <<-END_VERSIONS > versions.yml\n'), ("        SURVIVOR: \\$(SURVIVOR --version 2>&1 | head -1 | awk '{print \\$NF}' || echo unknown)\n        bcftools: \\$(bcftools --version | head -1 | awk '{print \\$NF}')\n", '        SURVIVOR: \\$( { SURVIVOR --version 2>&1 || true; } | awk \'/^Version:/ {v = \\$NF} END {print (v == "" ? "unknown" : v)}\')\n        bcftools: \\$( { bcftools --version || true; } | head -1 | awk \'{print \\$NF}\')\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "version_probe_guard_v1", ".probeguard.bak", EDITS))
