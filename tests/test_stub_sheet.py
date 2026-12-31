#!/usr/bin/env python3
"""
test_stub_sheet.py

The stub run (-profile stub -stub-run, tests/sample_sheet_stub.csv) is the
only run of the whole workflow that needs no data, and it is what shows that
a step is wired: that its inputs arrive, in number and in order.

A step that reads a sample against its run-mates (the gene-level copy number
step, and the step that puts the junctions beside its segments) runs only for
a sample that has another sample of the same panel and the same enrichment in
the run. Until 23 Dec 2026 the stub sheet had one sample of each, so the stub
run never reached those steps, and a fault in the module of one of them went
unseen through six commits.

This test holds the sheet to it: every panel of the sheet has two samples
with the same enrichment, and every panel of conf/panels.config whose files
are in the repository is in the sheet. A panel whose files lie in a folder of
the server cannot be: the stub run needs nothing outside the repository
(tests/test_panel_folder.py runs one where the folder is there).
"""

import csv
import re
import sys
from collections import Counter
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
SHEET = REPO / "tests" / "sample_sheet_stub.csv"
PANELS = REPO / "conf" / "panels.config"

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def pools(rows) -> Counter:
    """Samples per panel and enrichment: what makes two samples run-mates."""
    return Counter((r["panel"], r.get("enrichment_bed_md5", ""), r.get("enrichment_bed", "")) for r in rows)


def panels_with_a_pair(rows) -> set:
    return {panel for (panel, _md5, _bed), n in pools(rows).items() if n >= 2}


# ---- the reading itself, on made-up rows
made = [{"panel": "A", "enrichment_bed_md5": "", "enrichment_bed": ""},
        {"panel": "A", "enrichment_bed_md5": "", "enrichment_bed": ""},
        {"panel": "B", "enrichment_bed_md5": "1", "enrichment_bed": ""},
        {"panel": "B", "enrichment_bed_md5": "2", "enrichment_bed": ""}]
check("two samples of one panel and enrichment are a pair", panels_with_a_pair(made) == {"A"},
      str(panels_with_a_pair(made)))
check("two samples of one panel with two enrichments are no pair", "B" not in panels_with_a_pair(made))

# ---- the stub sheet
with open(SHEET, newline="") as fh:
    rows = list(csv.DictReader(fh))
check("the stub sheet has rows", len(rows) >= 2, str(len(rows)))
ids = [r["sample_id"] for r in rows]
check("no sample id twice", len(ids) == len(set(ids)), str([i for i, n in Counter(ids).items() if n > 1]))
in_sheet = {r["panel"] for r in rows}
paired = panels_with_a_pair(rows)
for panel in sorted(in_sheet):
    check(f"{panel}: two samples of the same enrichment, so the steps that need run-mates run",
          panel in paired, str({k: n for k, n in pools(rows).items() if k[0] == panel}))

# ---- every panel of the configuration is in the sheet
text = PANELS.read_text()
block = re.search(r"panels\s*\{(.*)\}\s*\}\s*$", text, re.S)
names = set(re.findall(r"^        (\w+)\s*\{", text, re.M))
check("the panels of conf/panels.config are read", len(names) >= 3 and block is not None, str(sorted(names)))
elsewhere = set(panel_blocks.having("folder"))
check("every panel of conf/panels.config whose files are in the repository has samples in the stub sheet",
      names - elsewhere == in_sheet, str(sorted(names ^ in_sheet)))

print(f"{len(rows)} samples; panels with two samples of one enrichment: {', '.join(sorted(paired))}")
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
