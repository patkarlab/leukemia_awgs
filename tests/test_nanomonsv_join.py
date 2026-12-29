#!/usr/bin/env python3
"""
test_nanomonsv_join.py

The nanomonsv confirmation in bin/augment_sv_support.py, on constructed
tables (no patient data):

  1. without --nanomonsv the table has no nanomonsv column and is the
     same as before the port
  2. a PASS nanomonsv junction within 100 bp on both ends: "yes", with its
     reads and filter
  3. the same junction with the ends in the other order: "yes"
  4. a nanomonsv junction 150 bp away on one end: "no"
  5. a filtered nanomonsv junction: "no", filter recorded
  6. a junction nanomonsv does not report: "no", blanks
  7. support_reads, filter_worst, reportable and evidence are the same
     with and without the nanomonsv file: it gates nothing
  8. merge_translocations: a cluster is confirmed if any member is
"""

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  ok    {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}\n        {detail}")


COLS = ["sample", "sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b",
        "callers", "support_reads", "reportable", "evidence"]
ROWS = [
    ("pass", "chr3", 1000000, "chr14", 5000000),
    ("swapped", "chr14", 6000000, "chr3", 2000000),
    ("far", "chr3", 3000000, "chr14", 7000000),
    ("filtered", "chr3", 4000000, "chr14", 8000000),
    ("absent", "chr3", 5000000, "chr14", 9000000),
]
NANO_HEADER = ["Chr_1", "Pos_1", "Dir_1", "Chr_2", "Pos_2", "Dir_2",
               "Inserted_Seq", "SV_ID", "Checked_Read_Num_Tumor",
               "Supporting_Read_Num_Tumor", "Is_Filter"]
NANO = [
    ("chr3", 1000050, "+", "chr14", 4999960, "-", "---", "n1", 40, 12, "PASS"),
    ("chr3", 2000010, "+", "chr14", 6000020, "-", "---", "n2", 40, 9, "PASS"),
    ("chr3", 3000150, "+", "chr14", 7000000, "-", "---", "n3", 40, 7, "PASS"),
    ("chr3", 4000000, "+", "chr14", 8000000, "-", "---", "n4", 40, 5,
     "Too_small_size"),
]


def write(path, header, rows):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read(path):
    with open(path) as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def main():
    print("nanomonsv confirmation joined onto the annotated table")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        table = tmp / "in.tsv"
        write(table, COLS, [("s", i, "TRA", ca, pa, cb, pb, "Severus", "9",
                             "yes", "9 molecules; 2 callers (Sniffles, Severus); 2 counted for the default view")
                            for i, ca, pa, cb, pb in ROWS])
        nano = tmp / "s.nanomonsv.result.txt"
        write(nano, NANO_HEADER, NANO)

        def augment(out, *extra):
            res = subprocess.run(
                [sys.executable, str(REPO / "bin" / "augment_sv_support.py"),
                 "--annotated", str(table), "--output", str(out), *extra],
                capture_output=True, text=True)
            if res.returncode != 0:
                raise SystemExit(res.stderr)
            return read(out)

        plain = augment(tmp / "plain.tsv")
        check("without --nanomonsv: no nanomonsv column",
              not any("nanomonsv" in c for c in plain[0]), str(list(plain[0])))
        rows = {r["sv_id"]: r for r in augment(tmp / "nano.tsv",
                                               "--nanomonsv", str(nano))}
        r = rows["pass"]
        check("a PASS junction within 100 bp on both ends: yes, 12 reads",
              (r["nanomonsv_confirmed"], r["support_nanomonsv"],
               r["filter_nanomonsv"]) == ("yes", "12", "PASS"), str(r))
        check("the ends in the other order: yes",
              rows["swapped"]["nanomonsv_confirmed"] == "yes"
              and rows["swapped"]["support_nanomonsv"] == "9",
              str(rows["swapped"]))
        check("150 bp away on one end: no",
              rows["far"]["nanomonsv_confirmed"] == "no"
              and rows["far"]["support_nanomonsv"] == "", str(rows["far"]))
        check("a filtered nanomonsv junction: no, filter recorded",
              rows["filtered"]["nanomonsv_confirmed"] == "no"
              and rows["filtered"]["filter_nanomonsv"] == "Too_small_size",
              str(rows["filtered"]))
        check("not reported by nanomonsv: no, blanks",
              (rows["absent"]["nanomonsv_confirmed"],
               rows["absent"]["support_nanomonsv"],
               rows["absent"]["filter_nanomonsv"]) == ("no", "", ""),
              str(rows["absent"]))
        check("what nanomonsv did with each junction, in one cell that is never empty: "
              "confirmed, rejected (seen and filtered by nanomonsv itself), not reported",
              [rows[k]["nanomonsv_state"] for k in ("pass", "swapped", "far", "filtered", "absent")]
              == ["confirmed", "confirmed", "not reported", "rejected", "not reported"],
              str({k: r["nanomonsv_state"] for k, r in rows.items()}))
        check("the state agrees with the three columns beside it on every row",
              all((r["nanomonsv_state"] == "confirmed") == (r["nanomonsv_confirmed"] == "yes")
                  and (r["nanomonsv_state"] == "not reported") == (r["support_nanomonsv"] == "")
                  and (r["nanomonsv_state"] == "rejected")
                  == (r["filter_nanomonsv"] not in ("", "PASS"))
                  for r in rows.values()))
        same = all(p[c] == rows[p["sv_id"]][c] for p in plain for c in p)
        check("every other column is the same with and without nanomonsv "
              "(support_reads, filter_worst, reportable, evidence)", same)

    sys.path.insert(0, str(REPO / "bin"))
    import merge_translocations as mt
    members = [{"sv_id": "a", "callers": "Severus", "n_callers": "1",
                "support_reads": "3", "nanomonsv_confirmed": "no",
                "support_nanomonsv": "", "filter_nanomonsv": "",
                "_ends": (("chr3", 1000, "MECOM", "gene"), ("chr14", 5000, "BCL11B", "gene"))},
               {"sv_id": "b", "callers": "Sniffles", "n_callers": "1",
                "support_reads": "9", "nanomonsv_confirmed": "yes",
                "support_nanomonsv": "12", "filter_nanomonsv": "PASS",
                "_ends": (("chr3", 1010, "MECOM", "gene"), ("chr14", 5010, "BCL11B", "gene"))}]
    m = mt.merge_cluster(members)
    check("a cluster is confirmed if any member is",
          m["nanomonsv_confirmed"] == "yes" and m["support_nanomonsv"] == "12"
          and m["filter_nanomonsv"] == "PASS", str(m))
    for x in members:
        for k in ("nanomonsv_confirmed", "support_nanomonsv", "filter_nanomonsv"):
            x.pop(k)
    m = mt.merge_cluster(members)
    check("a cluster of a table without the columns gets none",
          "nanomonsv_confirmed" not in m, str(sorted(m)))
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
