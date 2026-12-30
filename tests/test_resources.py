#!/usr/bin/env python3
"""The processors and memory conf/resources.config gives to single steps.

Held here: every step it names is a process of the modules; a step it gives another number of processors hands no
number of its own to a tool whose result could depend on it; every value stays under the ceilings (params.max_*), so
the stub profile and a small machine are asked for no more than they have; and the file is read after the labels.
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
n = [0, 0]


def check(name, ok, detail=""):
    n[0 if ok else 1] += 1
    if not ok:
        print(f"FAIL {name} {detail}")


text = (REPO / "conf/resources.config").read_text(encoding="utf-8")
code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
code = "\n".join(ln.split("//")[0] for ln in code.splitlines())
blocks = re.findall(r"withName:\s*('[^']+'|\w+)\s*\{(.*?)\n    \}", code, flags=re.S)
check("1 there are blocks", len(blocks) >= 3, len(blocks))

process = {}
for path in sorted((REPO / "modules/local").glob("*.nf")):
    for part in re.split(r"^process ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
        process[part.split()[0]] = part

COUNTS_ONLY = {"MERGE_MINKNOW", "JUNCTION_EVIDENCE"}   # the number goes to the reading of files and to nothing else
seen = []
for names, body in blocks:
    for name in names.strip("'").split("|"):
        seen.append(name)
        check(f"2 {name} is a process", name in process)
        if "cpus" in body and name not in COUNTS_ONLY:
            check(f"3 {name} hands no number to its tool", "task.cpus" not in process.get(name, "task.cpus"))
    for line in body.strip().splitlines():
        ceiling = "params.max_cpus" if line.strip().startswith("cpus") else "params.max_memory"
        check("4 under the ceiling", ceiling in line, line.strip())
check("5 no step is named twice", len(seen) == len(set(seen)), seen)
merge = process["MERGE_MINKNOW"]
uses = [ln for ln in merge.splitlines() if "task.cpus" in ln]
check("6 the number of the merge goes to the count", uses and all("side_by_side" in ln for ln in uses), uses)
evidence = process["JUNCTION_EVIDENCE"]
uses = [ln for ln in evidence.splitlines() if "task.cpus" in ln]
check("6 the number of the junction step goes to the reading", uses and all("--reads-from" in ln for ln in uses), uses)
config = (REPO / "nextflow.config").read_text(encoding="utf-8")
check("7 read after the labels and the modules",
      config.index("conf/base.config") < config.index("conf/modules.config") < config.index("conf/resources.config"))
for name in re.findall(r"params\.(\w+_threads)", process["SEVERUS"] + process["CUTESV"]):
    check(f"8 {name} is a parameter", re.search(rf"^\s*{name}\s*=\s*\d+", config, flags=re.M) is not None)

print(f"{n[0]} passed, {n[1]} failed")
sys.exit(1 if n[1] else 0)
