#!/usr/bin/env python3
"""
test_score_oncovi.py

bin/score_oncovi.py against a stand-in for OncoVI written here (same command
line, same input sheet, same result file), which stops with an error when a
row carries a marked protein notation and silently leaves out another marked
row. Gene names and coordinates are made up.

  1. selected rows are scored; rows outside the selection read
     "not scored: not in the selection (...)"
  2. a row the tool stops on reads "not scored: OncoVI could not score this
     row (...)" and every other row of its chunk is still scored
  3. a row the tool leaves out reads "not scored: OncoVI returned no result"
  4. no row is removed and the row order is kept
  5. the input sheet is built from the columns table (chr stripped, "."
     emptied, blank columns empty)
  6. the tool's commit line is above the header

Needs an interpreter with pandas and openpyxl: the one running the test, or
$ONCOVI_PYTHON, or params.conda_oncovi of nextflow.config. Without one the
test reports that and passes.
"""

import csv
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "score_oncovi.py"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def interpreter():
    cands = [sys.executable, os.environ.get("ONCOVI_PYTHON", "")]
    m = re.search(r"conda_oncovi\s*=\s*'([^']+)'", (REPO / "nextflow.config").read_text())
    if m:
        cands.append(m.group(1) + "/bin/python")
    for c in cands:
        if c and Path(c).exists() and subprocess.run(
                [c, "-c", "import pandas, openpyxl"], capture_output=True).returncode == 0:
            return c
    return None


STAND_IN = '''
import argparse, os, sys
import pandas as pd
ap = argparse.ArgumentParser()
ap.add_argument("-i"); ap.add_argument("-r"); ap.add_argument("-d")
a = ap.parse_args()
df = pd.read_excel(a.i, dtype=str).fillna("")
out = os.path.join(os.path.dirname(os.path.abspath(a.i)), a.d + "_OncoVI")
os.makedirs(out, exist_ok=True)
rows = []
for _, r in df.iterrows():
    if "STOP" in r["HGVSp"]:
        raise KeyError("stand-in cannot read " + r["HGVSp"])
    if "SKIP" in r["HGVSp"]:
        continue
    assert not r["CHROM"].startswith("chr") and r["SpliceAI_cutoff"] == "" and r["gnomADe_AF"] != "."
    rows.append({"Points": len(r["ALT"]), "Classification": "VUS", "Criteria": "OP4",
                 "new_identifier": "_".join([r["CHROM"], r["POS"], r["REF"], r["ALT"]])})
pd.DataFrame(rows, columns=["Points", "Classification", "Criteria", "new_identifier"]).to_csv(
    os.path.join(out, a.d + "_OncoVI_eval.csv"))
'''

py = interpreter()
if py is None:
    print("no interpreter with pandas and openpyxl: test not run")
    print("0 passed, 0 failed")
    sys.exit(0)

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "tool" / "src").mkdir(parents=True)
    (tmp / "tool" / "resources").mkdir()
    (tmp / "tool" / "resources" / "r.txt").write_text("x")
    (tmp / "tool" / "src" / "03_OncoVI_SOP.py").write_text(STAND_IN)
    columns = [l.split("\t")[1] for l in (REPO / "assets" / "oncovi_input_columns.tsv").read_text().splitlines()
               if l.strip() and not l.startswith("#")][1:]
    head = ["sample", "chrom", "pos", "ref", "alt"] + sorted({c for c in columns if c} - {"chrom", "pos", "ref", "alt"}) + \
           ["in_selection", "selection_reason"]
    rows = []
    for i in range(25):
        r = dict.fromkeys(head, ".")
        r.update(sample="S", chrom="chrT", pos=str(100 + i), ref="A", alt="G" if i % 2 else "GT",
                 SYMBOL="GENEQ", Consequence="missense_variant", HGVSp=f"P1:p.Xaa{i}Yaa",
                 HGVSc=f"T1:c.{i}A>G", HGVSg=f"chrT:g.{100 + i}A>G",
                 in_selection="yes", selection_reason="selected: consequence")
        rows.append(r)
    rows[7]["HGVSp"] = "P1:p.STOP"
    rows[19]["HGVSp"] = "P1:p.SKIP"
    rows[3].update(in_selection="no", selection_reason="not selected: consequence outside the selection")
    rows[11].update(in_selection="no", selection_reason="not selected: max_population_frequency 0.2 above 0.01")
    with open(tmp / "t.tsv", "w", newline="") as fh:
        fh.write("# a note line\n")
        w = csv.DictWriter(fh, fieldnames=head, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    p = subprocess.run([py, str(SCRIPT), "--table", str(tmp / "t.tsv"), "--out", str(tmp / "o.tsv"),
                        "--columns-table", str(REPO / "assets" / "oncovi_input_columns.tsv"),
                        "--oncovi-dir", str(tmp / "tool"), "--chunk-rows", "10", "--jobs", "3",
                        "--workdir", str(tmp)], capture_output=True, text=True)
    check("exit 0", p.returncode == 0, p.stderr[-500:])
    lines = (tmp / "o.tsv").read_text().splitlines()
    notes = [l for l in lines if l.startswith("#")]
    out = list(csv.DictReader([l for l in lines if not l.startswith("#")], delimiter="\t"))
    check("no row removed, order kept", [r["pos"] for r in out] == [r["pos"] for r in rows], len(out))
    check("notes kept and tool line added", notes[0] == "# a note line" and any("OncoVI commit" in n for n in notes), notes)
    scored = [r for r in out if r["oncovi_status"] == "scored"]
    check("21 rows scored", len(scored) == 21, len(scored))
    check("values of the tool carried", out[0]["oncovi_points"] == "2" and out[1]["oncovi_points"] == "1" and
          out[0]["oncovi_classification"] == "VUS" and out[0]["oncovi_criteria"] == "OP4", out[0])
    check("row the tool stops on", out[7]["oncovi_status"].startswith("not scored: OncoVI could not score this row (")
          and "STOP" in out[7]["oncovi_status"] and out[7]["oncovi_classification"] == "not scored", out[7]["oncovi_status"])
    check("no empty cell in the tool's columns", all(
        r[c] != "" for r in out for c in ("oncovi_points", "oncovi_classification", "oncovi_criteria", "oncovi_status")))
    check("unscored rows say so in every value cell", all(
        r["oncovi_points"] == r["oncovi_classification"] == r["oncovi_criteria"] == "not scored"
        for r in out if r["oncovi_status"] != "scored"))
    check("its neighbours are scored", all(out[i]["oncovi_status"] == "scored" for i in (0, 1, 2, 4, 5, 6, 8, 9)))
    check("row the tool leaves out", out[19]["oncovi_status"] == "not scored: OncoVI returned no result for this row")
    check("outside the selection, with the reason",
          out[3]["oncovi_status"] == "not scored: not in the selection (not selected: consequence outside the selection)"
          and "above 0.01" in out[11]["oncovi_status"], out[3]["oncovi_status"])
    check("a status on every row", all(r["oncovi_status"] for r in out))
    # A relative working folder, as the pipeline passes it ("."), run from
    # another current folder than the tool's.
    p = subprocess.run([py, str(SCRIPT), "--table", "t.tsv", "--out", "o_rel.tsv",
                        "--columns-table", str(REPO / "assets" / "oncovi_input_columns.tsv"),
                        "--oncovi-dir", str(tmp / "tool"), "--chunk-rows", "10", "--jobs", "3",
                        "--workdir", "."], capture_output=True, text=True, cwd=tmp)
    rel = list(csv.DictReader([l for l in (tmp / "o_rel.tsv").read_text().splitlines() if not l.startswith("#")],
                              delimiter="\t")) if p.returncode == 0 else []
    check("relative working folder: exit 0", p.returncode == 0, p.stderr[-300:])
    check("relative working folder: the same rows scored",
          [r["oncovi_status"] for r in rel] == [r["oncovi_status"] for r in out],
          sorted({r["oncovi_status"][:90] for r in rel if r["oncovi_status"] != "scored"})[:2])
    p = subprocess.run([py, str(SCRIPT), "--table", str(tmp / "t.tsv"), "--out", str(tmp / "o2.tsv"),
                        "--columns-table", str(REPO / "assets" / "oncovi_input_columns.tsv"),
                        "--oncovi-dir", str(tmp / "absent")], capture_output=True, text=True)
    check("missing tool fails loudly", p.returncode == 1 and "no OncoVI" in p.stderr)
    # Gate: the tool stops on every selected row.
    for r in rows:
        r["HGVSp"] = "P1:p.STOP"
    with open(tmp / "t3.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=head, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    p = subprocess.run([py, str(SCRIPT), "--table", str(tmp / "t3.tsv"), "--out", str(tmp / "o3.tsv"),
                        "--columns-table", str(REPO / "assets" / "oncovi_input_columns.tsv"),
                        "--oncovi-dir", str(tmp / "tool"), "--chunk-rows", "10", "--jobs", "3",
                        "--workdir", str(tmp)], capture_output=True, text=True)
    check("the tool stopping on every selected row fails the step",
          p.returncode == 1 and "on every one of the" in p.stderr, p.stderr[-300:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
