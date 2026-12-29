#!/usr/bin/env python3
"""
test_copy_number_select.py

bin/copy_number_select.py on a simulated sample (a male with one chromosome
lost and one gained):

  1. with no hypothesis named, the default of the rule is taken and the
     record says the rule chose
  2. a hypothesis named by the reader (3 or h3) is taken whatever its place,
     and the record says the reader chose and how it stands against the
     default
  3. the selected tables are the tables of that hypothesis, row for row, with
     its number as the first column and the selection as the first note
  4. the karyotype record is that of the hypothesis with the selection added
  5. a hypothesis that the index does not hold stops the step and lists
     those it holds; so does a value that is no number
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_select as select  # noqa: E402
from copy_number_tables import read_table  # noqa: E402

REPO = sim.REPO
SCRIPT = REPO / "bin" / "copy_number_select.py"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def run(folder, name, out, hypothesis=None):
    cmd = [sim.PYTHON, str(SCRIPT), "--sample", name, "--index", str(folder / f"{name}.cn_hypotheses.tsv"),
           "--fit-dir", str(folder), "--out-dir", str(out)]
    if hypothesis is not None:
        cmd += ["--hypothesis", hypothesis]
    return subprocess.run(cmd, capture_output=True, text=True)


def first_note(path):
    with open(path) as fh:
        return fh.readline().strip()


bins = sim.synthetic_bins()
male, tf = True, 0.78
cn = sim.copies(bins, male, {"chr7": 1, "chr8": 3})
minor = np.floor(cn / 2.0)
minor[cn == 3] = 1
minor[bins["chrom"] == "chrX"] = 0

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    name = "sample"
    counts = sim.simulate_counts(bins, cn, male, tf, 105)
    two = sim.simulate_two_read(bins, cn, minor, male, tf, seed=11)
    paths = sim.write_inputs(tmp, name, bins, counts, male, two)
    index = sim.run_fit(tmp, name, paths)
    default = next(r for r in index if r["default"] == "yes")
    others = [r for r in index if r["default"] != "yes"]
    check("the simulated fit gives more than one hypothesis", len(others) >= 1, str(len(index)))
    other = others[-1]
    k_default, k_other = int(default["hypothesis"]), int(other["hypothesis"])

    # ---- 1. the default of the rule
    out = tmp / "by_rule"
    p = run(tmp, name, out)
    check("the step runs with no hypothesis named", p.returncode == 0, p.stderr[-300:])
    rows = read_table(out / f"{name}.cn_selected.tsv")
    check("one row", len(rows) == 1, str(len(rows)))
    row = rows[0]
    check("the default of the rule is taken", int(row["hypothesis"]) == k_default == int(row["default_hypothesis"]))
    check("the record says the rule chose", row["selected_by"] == select.BY_RULE, row["selected_by"])
    check("the record carries what decided the default",
          row["what_decided_the_default"] == default["what_decided_the_default"] != "")
    check("the record counts the hypotheses of the index", int(row["hypotheses_in_index"]) == len(index))
    check("karyotype, ploidy and purity are those of the index",
          (row["karyotype"], row["ploidy"], row["purity"], row["purity_interval"], row["chromosomes"]) ==
          (default["karyotype"], default["ploidy"], default["purity"], default["purity_interval"],
           default["chromosomes"]))
    check("no cell is empty", all(str(v) != "" for v in row.values()), str(row))
    p = run(tmp, name, tmp / "by_word", "default")
    same = read_table(tmp / "by_word" / f"{name}.cn_selected.tsv") if p.returncode == 0 else []
    check("the word default means the same", bool(same) and same[0] == row)

    # ---- 2. a hypothesis named by the reader
    out2 = tmp / "by_reader"
    p = run(tmp, name, out2, str(k_other))
    check("the step runs with a hypothesis named", p.returncode == 0, p.stderr[-300:])
    row2 = read_table(out2 / f"{name}.cn_selected.tsv")[0]
    check("the named hypothesis is taken", int(row2["hypothesis"]) == k_other)
    check("the record says the reader chose", row2["selected_by"] == select.BY_READER, row2["selected_by"])
    check("the default of the rule is still named", int(row2["default_hypothesis"]) == k_default)
    check("the record says how it stands against the default",
          row2["relation_to_default"] == other["relation_to_default"]
          and other["relation_to_default"] in row2["statement"]
          and f"hypothesis {k_default}" in row2["statement"], row2["statement"])
    p = run(tmp, name, tmp / "by_h", f"h{k_other}")
    same = read_table(tmp / "by_h" / f"{name}.cn_selected.tsv") if p.returncode == 0 else []
    check("h3 is read as 3", bool(same) and same[0] == row2)
    p = run(tmp, name, tmp / "named_default", str(k_default))
    named = read_table(tmp / "named_default" / f"{name}.cn_selected.tsv")[0] if p.returncode == 0 else {}
    check("the reader may name the default: the record says the reader chose",
          named.get("selected_by") == select.BY_READER and int(named.get("hypothesis", 0)) == k_default
          and "also the default" in named.get("statement", ""))

    # ---- 3. the tables follow
    for kind in ("segments", "arms"):
        src = read_table(tmp / f"{name}.cn_h{k_other}.{kind}.tsv")
        got = read_table(out2 / f"{name}.cn_selected.{kind}.tsv")
        check(f"{kind}: as many rows as the hypothesis has", len(got) == len(src) > 0, f"{len(got)} {len(src)}")
        check(f"{kind}: the number of the hypothesis is the first column",
              all(list(r.keys())[0] == "hypothesis" and int(r["hypothesis"]) == k_other for r in got))
        check(f"{kind}: every other cell is that of the hypothesis",
              [{c: v for c, v in r.items() if c != "hypothesis"} for r in got] == src)
        note = first_note(out2 / f"{name}.cn_selected.{kind}.tsv")
        check(f"{kind}: the first note is the selection",
              note.startswith(f"# selected hypothesis {k_other} of {len(index)}") and select.BY_READER in note, note)
        other_table = read_table(out / f"{name}.cn_selected.{kind}.tsv")
        check(f"{kind}: the table of the default differs from it",
              [{c: v for c, v in r.items() if c != "hypothesis"} for r in other_table] != src)

    # ---- 4. the karyotype record follows
    with open(tmp / f"{name}.cn_h{k_other}.karyotype.json") as fh:
        src_record = json.load(fh)
    with open(out2 / f"{name}.cn_selected.karyotype.json") as fh:
        record = json.load(fh)
    added = {"selected_by", "selection_statement", "hypotheses_in_index", "default_hypothesis"}
    check("the karyotype record is that of the hypothesis",
          {key: v for key, v in record.items() if key not in added} == src_record)
    check("with the selection written into it",
          record["selected_by"] == select.BY_READER and record["default_hypothesis"] == k_default
          and record["hypotheses_in_index"] == len(index) and record["selection_statement"] == row2["statement"])
    text = (out2 / f"{name}.cn_selected.karyotype.txt").read_text().splitlines()
    check("the line of the karyotype follows the selection in the text file",
          text[0].startswith(f"selected hypothesis {k_other} of {len(index)}")
          and (tmp / f"{name}.cn_h{k_other}.karyotype.txt").read_text().splitlines() == text[1:])

    # ---- 5. what stops the step
    absent = max(int(r["hypothesis"]) for r in index) + 1
    p = run(tmp, name, tmp / "absent", str(absent))
    check("a hypothesis that the index does not hold stops the step", p.returncode != 0, p.stdout[-200:])
    check("and lists those it holds",
          all(f"{r['hypothesis']}: {sim.line_of(r)}" in p.stderr for r in index), p.stderr[-400:])
    check("nothing is written then", not (tmp / "absent" / f"{name}.cn_selected.tsv").exists())
    p = run(tmp, name, tmp / "word", "best")
    check("a value that is no number stops the step", p.returncode != 0 and "copy_number_hypothesis" in p.stderr,
          p.stderr[-200:])
    (tmp / f"{name}.cn_h{k_other}.arms.tsv").unlink()
    p = run(tmp, name, tmp / "no_files", str(k_other))
    check("a hypothesis of the index without its files stops the step",
          p.returncode != 0 and "arms" in p.stderr, p.stderr[-200:])
    check("and nothing is written", not (tmp / "no_files").exists() or not list((tmp / "no_files").iterdir()))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
