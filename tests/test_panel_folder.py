#!/usr/bin/env python3
"""
test_panel_folder.py

A panel whose files are not part of this repository names the folder they lie in (key folder of
its block in conf/panels.config). Held here:

  1. the block of such a panel states a checksum for every file, names no list of genes and no
     file of the folder that is in the repository; the files are there with these checksums
     where the folder is
  2. without the folder, a run without a sample of that panel is set up as before, and a sample
     of it stops the run with one line that names the panel and the folder
  3. with the folder, a stub run with samples of that panel and of a panel of the repository goes
     through, and each step gets the tables of the panel of its sample: never a file only
     another panel names, and never the shared table where the panel has its own

  4. the disease group of a sample is one of the virtual panels of its own panel, in either
     case; another name stops the run before a step starts, with those there are

2 to 4 need nextflow, 3 and 4 the folder as well; where one is missing the test says so and leaves
these checks out. The stub run is made with empty stand-ins for the extracts of gnomAD.
"""

import csv
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
SHEET = REPO / "tests" / "sample_sheet_stub.csv"
UTILS = (REPO / "subworkflows" / "local" / "utils.nf").read_text()
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def file_keys(panel):
    """Keys of the block that name a file, with the file."""
    return {key: panel_blocks.path(panel, key)
            for key in re.findall(r"^            (\w+)\s*=\s*\"", panel_blocks.BLOCKS[panel], re.M)}


outside = [name for name in panel_blocks.BLOCKS if panel_blocks.value(name, "folder")]
check("a panel names a folder of its own", bool(outside))

# ---- 1: the blocks
for panel in outside:
    param = panel_blocks.value(panel, "folder").replace("params.", "")
    folder = Path(panel_blocks.FOLDERS[param])
    files = file_keys(panel)
    inside = {key: path for key, path in files.items() if folder in path.parents}
    check(f"1 {panel}: every file of the block has a checksum",
          all(panel_blocks.stated(panel, key) for key in files),
          str([key for key in files if not panel_blocks.stated(panel, key)]))
    check(f"1 {panel}: a file of the block lies in the folder of the panel or in assets/",
          bool(inside) and all(folder in path.parents or REPO / "assets" == path.parent for path in files.values()))
    tracked = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True).stdout.split("\n")
    names = {path.name for path in inside.values()}
    check(f"1 {panel}: no file of the folder is in the repository",
          not [name for name in tracked if Path(name).name in names])
    if panel_blocks.here(panel):
        wrong = [key for key in files if not panel_blocks.checksum_holds(panel, key)]
        check(f"1 {panel}: the files are there with these checksums", not wrong, str(wrong))
    else:
        print(f"note: the folder of {panel} is not on this machine; its files are not checked")
check("1 a panel without a folder is always there",
      all(panel_blocks.here(name) for name in panel_blocks.BLOCKS if name not in outside))

nextflow = shutil.which("nextflow")
if not nextflow:
    print("note: nextflow is not on the path; the runs of this test are left out")


def sheet(path, panels):
    """A sheet of the stub rows of the repository's panels in `panels`, and two rows for each other."""
    with open(SHEET, newline="") as fh:
        reader = csv.DictReader(fh)
        fields, rows = reader.fieldnames, list(reader)
    here = str(REPO / "tests" / "refs")
    out = []
    for panel in panels:
        own = [dict(row) for row in rows if row["panel"] == panel]
        if own:
            first = (own[0]["enrichment_bed_md5"], own[0]["enrichment_bed"])
            out += [row for row in own if (row["enrichment_bed_md5"], row["enrichment_bed"]) == first][:2]
        else:
            loaded = re.search(r"enrichment_beds = \[\s*(?://[^\n]*\n\s*)*'([0-9a-f]{8})'", panel_blocks.BLOCKS[panel])
            out += [dict.fromkeys(fields, "") | {"sample_id": f"STUB_FOLDER_{n}", "minknow_bam": "tests/refs/stub.bam",
                                                 "panel": panel, "timepoint": "full", "notes": "stub", "sex": "male",
                                                 "enrichment_bed_md5": loaded.group(1)} for n in (1, 2)]
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fields)
        writer.writeheader()
        for row in out:
            for key in ("minknow_bam", "minknow_report"):
                row[key] = (row[key] or "").replace("tests/refs", here)
            writer.writerow(row)
    return [row["sample_id"] for row in out]


def name_group(path, sample, group):
    """Writes a disease group into the row of one sample of a sheet, and none into the others."""
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, [*rows[0], "disease_group"])
        writer.writeheader()
        writer.writerows([dict(row, disease_group=group if row["sample_id"] == sample else "") for row in rows])


def groups_of(panel):
    """The virtual panels of a panel, by its own table or the shared one."""
    table = panel_blocks.path(panel, "report_gene_group_notes") or REPO / "assets" / "report_gene_group_notes.tsv"
    cells = [line.split("\t") for line in Path(table).read_text().splitlines() if line and not line.startswith("#")]
    return [c[cells[0].index("group")] for c in cells[1:] if c[cells[0].index("list")] == "panel"]


def launch(tmp, *args):
    return subprocess.run([nextflow, "run", str(REPO / "main.nf"), "-profile", "stub", "-ansi-log", "false",
                           "--outdir", str(tmp / "out"), "-w", str(tmp / "work"), *args],
                          cwd=tmp, capture_output=True, text=True)


# ---- 2: without the folder
if nextflow and outside:
    panel = outside[0]
    param = panel_blocks.value(panel, "folder").replace("params.", "")
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        gone = str(tmp / "not_there")
        p = launch(tmp, "-preview", f"--{param}", gone)
        check("2 a run without a sample of the panel is set up as before", p.returncode == 0, (p.stdout + p.stderr)[-600:])
        check("2 and its log says that the folder is not there", gone in p.stdout + p.stderr)
        sheet(tmp / "sheet.csv", [panel])
        p = launch(tmp, "-stub-run", f"--{param}", gone, "--sample_sheet", str(tmp / "sheet.csv"))
        said = [line for line in (p.stdout + p.stderr).splitlines() if "ERROR" in line and gone in line]
        check("2 a sample of the panel stops the run", p.returncode != 0)
        check("2 with one line that names the sample, the panel and the folder",
              len(said) == 1 and "STUB_FOLDER_1" in said[0] and panel in said[0], str(said))
        check("2 and no step was started", "Submitted process" not in p.stdout)

# ---- 3: with the folder
# The parameter of the run that stands behind a key a panel may have as its own.
SHARED = dict(re.findall(r"panelTable\([^,]+, '(\w+)', params\.(\w+)\)",
                         "\n".join(p.read_text() for d in ("workflows", "subworkflows", "modules")
                                   for p in sorted((REPO / d).rglob("*.nf")))))
CONFIG = (REPO / "nextflow.config").read_text()
present = [name for name in outside if panel_blocks.here(name)]
if nextflow and present:
    panel = present[0]
    other = next(name for name in panel_blocks.present() if name not in outside)
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        (tmp / "g.vcf.gz").write_text("")
        (tmp / "g.vcf.gz.tbi").write_text("")
        sources = re.findall(r"^                (\w+)\s*:\s*'/", panel_blocks.BLOCKS[panel].split("variant_source_files = [", 1)[-1]
                             .split("]", 1)[0], re.M) if "variant_source_files" in panel_blocks.BLOCKS[panel] else []
        (tmp / "standins.config").write_text(
            f"params.panels.{panel}.variant_source_files = ["
            + ", ".join(f"{one}: '{tmp / 'g.vcf.gz'}'" for one in sources) + "]\n" if sources else "")
        ids = sheet(tmp / "sheet.csv", [other, panel])
        # A virtual panel that only this panel has, where there is one, and in another case than its table.
        group = ([g for g in groups_of(panel) if g not in groups_of(other)] or groups_of(panel))[0]
        name_group(tmp / "sheet.csv", ids[0], group)
        if group not in groups_of(other):
            p = launch(tmp, "-stub-run", "-c", str(tmp / "standins.config"), "--sample_sheet", str(tmp / "sheet.csv"))
            check("4 a disease group that is no virtual panel of the sample's panel stops the run, and those there are are named",
                  p.returncode != 0 and all(g in p.stdout + p.stderr for g in groups_of(other)) and "Submitted process" not in p.stdout, (p.stdout + p.stderr)[-600:])
        name_group(tmp / "sheet.csv", ids[-1], group.upper())
        p = launch(tmp, "-stub-run", "-c", str(tmp / "standins.config"), "--sample_sheet", str(tmp / "sheet.csv"))
        check("3 a stub run with samples of both panels goes through",
              p.returncode == 0 and "status:   SUCCESS" in p.stdout, (p.stdout + p.stderr)[-900:])
        owner = {sample: (other if n < 2 else panel) for n, sample in enumerate(ids)}
        own = {name: {str(path) for path in file_keys(name).values()} for name in (other, panel)}
        elsewhere = {other: own[panel] - own[other], panel: own[other] - own[panel]}
        behind = {str(REPO / found.group(1)) for key, param in SHARED.items() if panel_blocks.value(panel, key)
                  for found in [re.search(rf"^\s*{param}\s*=\s*\"\$\{{projectDir\}}/([^\"]+)\"", CONFIG, re.M)] if found}
        check("3 the shared tables behind the keys of the panel are found", len(behind) >= 3, str(sorted(behind)))
        steps, wrong = {}, []
        for script in (tmp / "work").glob("*/*/.command.run"):
            text = script.read_text()
            title = re.search(r"^### name: '(.*)'", text, re.M).group(1)
            sample = next((s for s in sorted(ids, key=len, reverse=True) if re.search(rf"\({s}\b", title)), None)
            if sample is None:
                continue
            steps.setdefault(title.split(" (")[0], set()).add(owner[sample])
            staged = set(re.findall(r"ln -s (\S+) ", text))
            forbidden = elsewhere[owner[sample]] | (behind if owner[sample] == panel else set())
            wrong += [f"{title}: {Path(one).name}" for one in staged & forbidden]
        # a workflow that reads a parameter NAME_panel holding the name of a panel is made for that one
        named = {param for param, value in re.findall(r"^    (\w+_panel)\s*=\s*'([^']+)'", CONFIG, re.M) if value in panel_blocks.BLOCKS}
        single = {name: param for path in (REPO / "subworkflows" / "local").glob("*.nf") for param in set(re.findall(r"params\.(\w+_panel)\b", path.read_text()))
                  for name in re.findall(r"^workflow (\w+)", path.read_text(), re.M) if param in named}
        of_one = {step: next(param for name, param in single.items() if f":{name}:" in step) for step in steps if any(f":{name}:" in step for name in single)}
        check("3 every step a sample of the one panel has, a sample of the other has too",
              bool(steps) and all(len(seen) == 2 for step, seen in steps.items() if step not in of_one),
              str([step for step, seen in steps.items() if len(seen) != 2 and step not in of_one]))
        stub = CONFIG[CONFIG.index("\n    stub {"):]
        check("3 a step made for one panel runs for the samples of that panel alone",
              all(steps[step] == {re.search(rf"params\.{param}\s*=\s*'(\w+)'", stub).group(1)} for step, param in of_one.items()), str({step: steps[step] for step in of_one}))
        check("3 each step got the tables of the panel of its sample", not wrong, str(sorted(wrong)[:12]))
elif outside:
    print("note: the stub run of a panel with a folder is left out")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
