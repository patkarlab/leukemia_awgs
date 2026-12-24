#!/usr/bin/env python3
"""
test_junction_carriers.py

Tests bin/junction_carriers.py: for every junction of a sample, how many
run-mates and how many patients of a stored set carry a junction at the
same two places. Facts only; no rule and no view reads the columns.

Every chromosome, position, count and label is made up. No patient data.

The count (carriers)
--------------------
  1. a run-mate with a row within the distance on both   carries it
     sides, whichever breakend is written first
  2. one base beyond the distance on either side         does not
  3. another pair of chromosomes; one side only          does not
  4. the type of the row                                 not read
  5. the rows of one junction_id                         the same cells; a
                                                         match of any row
                                                         counts
  6. the highest molecule count among the carriers       a number; "not
                                                         counted" where no
                                                         row has one; "not
                                                         applicable" with
                                                         no carrier
  7. a run-mate with several rows at the junction        counted once
  8. no run-mate; no stored set                          0 and "not assessed"
  9. a row without two positions                         "not assessed"
 10. the stored set                                      patients counted
                                                         once each
The stored set (catalogue)
--------------------------
 11. several analyses of one patient                     one patient
 12. no label of a patient                               in the file
 13. a table without the patient column                  stops
The script
----------
 14. annotate on a table                                 six columns after
                                                         the others, a note
                                                         at the head, every
                                                         other cell as it
                                                         was, no cell empty
 15. the distance                                        the row of the
                                                         rules; no value in
                                                         the script
 16. a table without positions; a catalogue row          stops
     without a patient
The pipeline
------------
 17. the module                                          names the scripts,
                                                         stages its inputs
                                                         in folders, sends
                                                         its versions
 18. the workflow                                        only for a panel
                                                         with evidence
                                                         rules; the merge
                                                         and the other steps
                                                         read the table of
                                                         JUNCTION_EVIDENCE
 19. the configuration                                   one step publishes
                                                         the table

Usage
-----
    python3 tests/test_junction_carriers.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "junction_carriers.py"
RULES = REPO / "assets" / "al_evidence_rules.tsv"
sys.path.insert(0, str(REPO / "bin"))
import evidence_rules  # noqa: E402
import junction_carriers as jc  # noqa: E402

PASSES = 0
FAILURES = []
TOL = 200


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def row(sv_id, a, b, jid="", molecules="", reads="", sv_type="TRA"):
    return {"sv_id": sv_id, "sv_type": sv_type, "chrom_a": a[0],
            "pos_a": "" if a[1] is None else str(a[1]), "chrom_b": b[0],
            "pos_b": "" if b[1] is None else str(b[1]), "junction_id": jid,
            "support_molecules": molecules, "support_reads": reads}


def cells(rows, mates=(), stored=None, tolerance=TOL):
    return jc.carriers(rows, [jc.sample_index(m) for m in mates], stored,
                       tolerance)


def stored_set(rows):
    """(Index, number of patients) from (patient, a, b) triples."""
    return (jc.Index([(jc.ends(row("s", a, b)), p) for p, a, b in rows]),
            len({p for p, _a, _b in rows}))


def write(path, columns, rows, notes=()):
    with open(path, "w", newline="") as fh:
        fh.writelines(notes)
        w = csv.DictWriter(fh, fieldnames=columns, delimiter="\t",
                           lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(rows)


def read(path):
    with open(path, newline="") as fh:
        notes = jc.leading_notes(fh)
        reader = csv.DictReader(fh, delimiter="\t")
        return notes, list(reader.fieldnames or []), list(reader)


def main() -> int:
    print("The count")
    own = [row("o1", ("chr1", 1_000_000), ("chr9", 5_000_000), "J0001")]
    at = [row("m1", ("chr1", 1_000_000 + TOL), ("chr9", 5_000_000 - TOL),
              molecules="7", reads="9")]
    turned = [row("m1", ("chr9", 5_000_050), ("chr1", 999_950),
                  molecules="4", reads="5")]
    got = cells(own, [at])[0]
    check("a run-mate with a row at the distance on both sides carries the "
          "junction",
          (got["run_mates_compared"], got["run_mates_with_junction"],
           got["run_mates_max_molecules"], got["run_mates_max_reads"])
          == ("1", "1", "7", "9"), str(got))
    got = cells(own, [turned])[0]
    check("... whichever breakend the run-mate writes first",
          got["run_mates_with_junction"] == "1"
          and got["run_mates_max_molecules"] == "4", str(got))
    beyond_a = [row("m1", ("chr1", 1_000_000 + TOL + 1), ("chr9", 5_000_000))]
    beyond_b = [row("m1", ("chr1", 1_000_000), ("chr9", 5_000_000 - TOL - 1))]
    got = [cells(own, [m])[0] for m in (beyond_a, beyond_b)]
    check("one base beyond the distance on either side: not carried, and "
          "the molecules read not applicable",
          all((g["run_mates_with_junction"], g["run_mates_max_molecules"],
               g["run_mates_max_reads"])
              == ("0", "not applicable", "not applicable") for g in got),
          str(got))
    elsewhere = [row("m1", ("chr1", 1_000_000), ("chr8", 5_000_000)),
                 row("m2", ("chr2", 1_000_000), ("chr9", 5_000_000)),
                 row("m3", ("chr1", 1_000_000), ("chr9", 6_000_000))]
    got = cells(own, [elsewhere])[0]
    check("another pair of chromosomes, or one side only: not carried",
          got["run_mates_with_junction"] == "0", str(got))
    typed = [row("m1", ("chr1", 1_000_010), ("chr9", 5_000_010),
                 sv_type="INV", molecules="3")]
    got = cells(own, [typed])[0]
    check("the type of the row is not read",
          got["run_mates_with_junction"] == "1", str(got))

    two = [row("o1", ("chr1", 1_000_000), ("chr9", 5_000_000), "J0001"),
           row("o2", ("chr1", 1_000_150), ("chr9", 5_000_150), "J0001"),
           row("o3", ("chr1", 3_000_000), ("chr9", 7_000_000), "J0002")]
    near_second = [row("m1", ("chr1", 1_000_340), ("chr9", 5_000_340),
                       molecules="12", reads="15")]
    got = cells(two, [near_second])
    check("the rows of one junction_id carry the same cells, and a match "
          "of any of them counts; another junction is not touched",
          got[0] == got[1] and got[0]["run_mates_with_junction"] == "1"
          and got[0]["run_mates_max_molecules"] == "12"
          and got[2]["run_mates_with_junction"] == "0",
          str([g["run_mates_with_junction"] for g in got]))

    mate_a = [row("a1", ("chr1", 1_000_010), ("chr9", 5_000_010),
                  molecules="", reads="6"),
              row("a2", ("chr1", 1_000_020), ("chr9", 5_000_020),
                  molecules="", reads="8")]
    mate_b = [row("b1", ("chr1", 1_000_030), ("chr9", 5_000_030),
                  molecules="5", reads="not stated")]
    mate_c = [row("c1", ("chr4", 1_000_000), ("chr9", 5_000_000),
                  molecules="99", reads="99")]
    got = cells(own, [mate_a, mate_b, mate_c])[0]
    check("three run-mates, two carry it: the highest molecule count and "
          "the highest read count among the carriers; a run-mate with two "
          "rows at the junction is one run-mate",
          (got["run_mates_compared"], got["run_mates_with_junction"],
           got["run_mates_max_molecules"], got["run_mates_max_reads"])
          == ("3", "2", "5", "8"), str(got))
    got = cells(own, [mate_a])[0]
    check("carriers whose rows have no molecule count: not counted, and "
          "the reads are given",
          (got["run_mates_with_junction"], got["run_mates_max_molecules"],
           got["run_mates_max_reads"]) == ("1", "not counted", "8"), str(got))
    got = cells(own, [[row("m", ("chr1", 1_000_000), ("chr9", 5_000_000),
                           reads="unknown")]])[0]
    check("... and a carrier without a read count: not stated",
          got["run_mates_max_reads"] == "not stated", str(got))

    got = cells(own)[0]
    check("no run-mate and no stored set: 0 compared, the counts not "
          "assessed",
          got == {"run_mates_compared": "0",
                  "run_mates_with_junction": "not assessed",
                  "run_mates_max_molecules": "not assessed",
                  "run_mates_max_reads": "not assessed",
                  "stored_patients_compared": "0",
                  "stored_patients_with_junction": "not assessed"}, str(got))
    open_row = [row("o1", ("chr1", 1_000_000), ("", None), "not assessed")]
    got = cells(open_row, [at], stored_set([("P1", ("chr1", 1), ("chr2", 2))]))[0]
    check("a row without two positions: what was compared, and not "
          "assessed in the four counts",
          (got["run_mates_compared"], got["stored_patients_compared"])
          == ("1", "1")
          and all(got[c] == "not assessed" for c in jc.COLUMNS
                  if not c.endswith("_compared")), str(got))
    no_id = [row("o1", ("chr1", 1_000_000), ("chr9", 5_000_000)),
             row("o2", ("chr1", 1_000_010), ("chr9", 5_000_010))]
    got = cells(no_id, [at])
    check("a table without junction ids: each row for itself (the second "
          "row lies beyond the distance on one side)",
          [g["run_mates_with_junction"] for g in got] == ["1", "0"], str(got))

    stored = stored_set([
        ("P1", ("chr1", 1_000_050), ("chr9", 5_000_050)),
        ("P1", ("chr1", 1_000_060), ("chr9", 5_000_060)),
        ("P2", ("chr9", 4_999_900), ("chr1", 999_900)),
        ("P3", ("chr1", 1_000_000), ("chr9", 5_000_201)),
        ("P4", ("chr5", 1), ("chr6", 2))])
    got = cells(own, [], stored)[0]
    check("the stored set: four patients compared, two carry the "
          "junction, each counted once; the run-mate cells stay not "
          "assessed",
          (got["stored_patients_compared"],
           got["stored_patients_with_junction"],
           got["run_mates_with_junction"]) == ("4", "2", "not assessed"),
          str(got))
    check("every cell of every answer is filled",
          all(v for g in (cells(own), cells(own, [at], stored),
                          cells(open_row, [at], stored))
              for cell in g for v in cell.values()))

    print("The stored set and the script")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cols = ["patient", "case", "sv_id", "chrom_a", "pos_a", "chrom_b",
                "pos_b", "support_reads"]
        analyses = [
            dict(patient="label-zz", case="first", sv_id="s1", chrom_a="chr1",
                 pos_a="1000050", chrom_b="chr9", pos_b="5000050",
                 support_reads="4"),
            dict(patient="label-zz", case="second", sv_id="s2", chrom_a="chr9",
                 pos_a="5000050", chrom_b="chr1", pos_b="1000050",
                 support_reads="11"),
            dict(patient="label-aa", case="first", sv_id="s3", chrom_a="chr3",
                 pos_a="100", chrom_b="chr3", pos_b="9000",
                 support_reads=""),
            dict(patient="label-aa", case="first", sv_id="s4", chrom_a="chr3",
                 pos_a="100", chrom_b="", pos_b="", support_reads="2"),
        ]
        write(tmp / "stored_a.tsv", cols, analyses[:2])
        write(tmp / "stored_b.tsv", cols, analyses[2:])
        made = tmp / "catalogue.tsv"
        res = subprocess.run(
            [sys.executable, str(SCRIPT), "catalogue", "--table",
             str(tmp / "stored_a.tsv"), str(tmp / "stored_b.tsv"),
             "--patient-column", "patient", "--output", str(made)],
            capture_output=True, text=True)
        text = made.read_text() if res.returncode == 0 else ""
        notes, header, rows = read(made) if text else ([], [], [])
        check("the catalogue: two analyses of one patient are one patient "
              "and one row with the higher read count; a row without two "
              "positions is left out",
              header == jc.CATALOGUE_COLUMNS
              and [tuple(r.values()) for r in rows]
              == [("P1", "chr3", "100", "chr3", "9000", "not stated"),
                  ("P2", "chr1", "1000050", "chr9", "5000050", "11")],
              f"{res.stderr[-200:]} {rows}")
        check("... no label of a patient is in the file, and its first "
              "line says what it is",
              text and "label-" not in text and len(notes) == 1
              and "2 patient(s)" in notes[0], text[:200])
        res = subprocess.run(
            [sys.executable, str(SCRIPT), "catalogue", "--table",
             str(tmp / "stored_a.tsv"), "--patient-column", "person",
             "--output", str(tmp / "none.tsv")],
            capture_output=True, text=True)
        check("a table without the patient column stops the script",
              res.returncode != 0 and "'person'" in res.stderr,
              f"{res.returncode} {res.stderr[-200:]}")

        own_cols = ["sample", "sv_id", "sv_type", "chrom_a", "pos_a",
                    "chrom_b", "pos_b", "support_reads", "support_molecules",
                    "junction_id", "exchange_id"]
        own_rows = [
            dict(sample="made_up", sv_id="o1", sv_type="TRA", chrom_a="chr1",
                 pos_a="1000000", chrom_b="chr9", pos_b="5000000",
                 support_reads="9", support_molecules="8",
                 junction_id="J0001", exchange_id="E0001"),
            dict(sample="made_up", sv_id="o2", sv_type="DEL", chrom_a="chr3",
                 pos_a="150", chrom_b="chr3", pos_b="9100", support_reads="3",
                 support_molecules="", junction_id="J0002",
                 exchange_id="not applicable"),
            dict(sample="made_up", sv_id="o3", sv_type="BND", chrom_a="chr7",
                 pos_a="42", chrom_b="", pos_b="", support_reads="2",
                 support_molecules="", junction_id="not assessed",
                 exchange_id="not applicable"),
        ]
        head = ["# a note of an earlier step\n",
                f"{jc.NOTE_MARK} an older note of this step\n"]
        write(tmp / "own.tsv", own_cols, own_rows, head)
        mate_cols = [c for c in own_cols if c != "exchange_id"]
        write(tmp / "mate_one.tsv", mate_cols, [
            dict(sample="other", sv_id="m1", sv_type="TRA", chrom_a="chr9",
                 pos_a="5000100", chrom_b="chr1", pos_b="1000100",
                 support_reads="30", support_molecules="26",
                 junction_id="J0100")])
        write(tmp / "mate_two.tsv", mate_cols, [])
        out = tmp / "out.tsv"
        res = subprocess.run(
            [sys.executable, str(SCRIPT), "annotate", "--table",
             str(tmp / "own.tsv"), "--rules", str(RULES), "--run-mate",
             str(tmp / "mate_one.tsv"), "--run-mate", str(tmp / "mate_two.tsv"),
             "--stored", str(made), "--output", str(out)],
            capture_output=True, text=True)
        notes, header, got = read(out) if res.returncode == 0 else ([], [], [])
        check("annotate: the six columns follow the others",
              header == own_cols + jc.COLUMNS, f"{res.stderr[-300:]} {header}")
        check("... every other cell is what it was, and no row is lost",
              [{c: g[c] for c in own_cols} for g in got] == own_rows)
        check("... the note of the earlier step is kept, an older note of "
              "this step is replaced by one that gives the distance and "
              "what was compared",
              len(notes) == 2 and notes[0] == head[0]
              and notes[1].startswith(jc.NOTE_MARK)
              and "within 200 bp" in notes[1]
              and "2 run-mate(s) and 2 stored patient(s)" in notes[1],
              str(notes))
        want = [("2", "1", "26", "30", "2", "1"),
                ("2", "0", "not applicable", "not applicable", "2", "1"),
                ("2", "not assessed", "not assessed", "not assessed", "2",
                 "not assessed")]
        check("... the three rows: carried by one run-mate with 26 "
              "molecules and by one stored patient; by a stored patient "
              "only; not assessed",
              [tuple(g[c] for c in jc.COLUMNS) for g in got] == want,
              str([tuple(g[c] for c in jc.COLUMNS) for g in got]))
        check("... no cell of the six is empty, and the log says nothing "
              "is gated",
              all(g[c] for g in got for c in jc.COLUMNS)
              and "nothing gated" in res.stderr, res.stderr[-300:])
        again = tmp / "again.tsv"
        res2 = subprocess.run(
            [sys.executable, str(SCRIPT), "annotate", "--table", str(out),
             "--rules", str(RULES), "--run-mate", str(tmp / "mate_one.tsv"),
             "--run-mate", str(tmp / "mate_two.tsv"), "--stored", str(made),
             "--output", str(again)], capture_output=True, text=True)
        check("... run on its own output the table is the same",
              res2.returncode == 0 and again.read_text() == out.read_text(),
              res2.stderr[-200:])
        alone = tmp / "alone.tsv"
        res3 = subprocess.run(
            [sys.executable, str(SCRIPT), "annotate", "--table",
             str(tmp / "own.tsv"), "--rules", str(RULES), "--output",
             str(alone)], capture_output=True, text=True)
        _n, _h, lone = read(alone) if res3.returncode == 0 else ([], [], [])
        check("... without a run-mate and without a stored set: 0 compared "
              "and not assessed, no cell empty",
              bool(lone) and all(
                  (g["run_mates_compared"], g["run_mates_with_junction"],
                   g["stored_patients_compared"],
                   g["stored_patients_with_junction"])
                  == ("0", "not assessed", "0", "not assessed")
                  for g in lone), res3.stderr[-200:])

        wide = tmp / "wide_rules.tsv"
        wide.write_text(re.sub(r"(?m)^junction_tolerance_bp\t\d+",
                               "junction_tolerance_bp\t50", RULES.read_text()))
        res4 = subprocess.run(
            [sys.executable, str(SCRIPT), "annotate", "--table",
             str(tmp / "own.tsv"), "--rules", str(wide), "--run-mate",
             str(tmp / "mate_one.tsv"), "--output", str(tmp / "narrow.tsv")],
            capture_output=True, text=True)
        _n, _h, narrow = read(tmp / "narrow.tsv") if res4.returncode == 0 \
            else ([], [], [])
        check("the distance is the row of the rules: at 50 bp the run-mate "
              "100 bp away does not carry the junction",
              bool(narrow) and narrow[0]["run_mates_with_junction"] == "0",
              res4.stderr[-200:])
        check("the script holds no distance of its own",
              not re.search(r"\b(200|5000|500)\b", SCRIPT.read_text()))
        try:
            value = evidence_rules.load(RULES)["junction_tolerance_bp"]
        except (evidence_rules.RulesError, KeyError) as exc:
            value = str(exc)
        check("the repository's rules have the row", isinstance(value, int)
              and value > 0, str(value))

        write(tmp / "no_positions.tsv", ["sv_id", "chrom_a"],
              [dict(sv_id="x", chrom_a="chr1")])
        res5 = subprocess.run(
            [sys.executable, str(SCRIPT), "annotate", "--table",
             str(tmp / "no_positions.tsv"), "--rules", str(RULES), "--output",
             str(tmp / "none.tsv")], capture_output=True, text=True)
        check("a table without the position columns stops the script",
              res5.returncode != 0 and "no column" in res5.stderr,
              f"{res5.returncode} {res5.stderr[-200:]}")
        write(tmp / "bad_catalogue.tsv", jc.CATALOGUE_COLUMNS,
              [dict(patient="", chrom_a="chr1", pos_a="1", chrom_b="chr2",
                    pos_b="2", reads="3")])
        res6 = subprocess.run(
            [sys.executable, str(SCRIPT), "annotate", "--table",
             str(tmp / "own.tsv"), "--rules", str(RULES), "--stored",
             str(tmp / "bad_catalogue.tsv"), "--output",
             str(tmp / "none.tsv")], capture_output=True, text=True)
        check("a catalogue row without a patient stops the script",
              res6.returncode != 0 and "without a patient" in res6.stderr,
              f"{res6.returncode} {res6.stderr[-200:]}")

    print("The pipeline")
    module = (REPO / "modules" / "local" / "junction_carriers.nf").read_text()
    track = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
    config = (REPO / "conf" / "modules.config").read_text()
    check("the module names the scripts its command imports, stages every "
          "input in a folder of its own, and sends its versions to the "
          "topic",
          "junction_carriers.py annotate" in module
          and "evidence_rules.py" in module
          and "stageAs: 'own/*'" in module
          and "stageAs: 'run_mates/*'" in module
          and "stageAs: 'stored/*'" in module
          and "stageAs: 'evidence_rules/*'" in module
          and "topic: versions" in module and "stub:" in module)
    check("the module gives no option for a placeholder: a sample without "
          "a run-mate, a run without a stored set",
          module.count("'NO_FILE'") >= 2)
    check("the workflow runs the step only for a panel with evidence rules",
          re.search(r"JUNCTION_CARRIERS\(", track) is not None
          and re.search(r"evidence_rules(?:.|\n){0,2500}?JUNCTION_CARRIERS\(|"
                        r"JUNCTION_CARRIERS\((?:.|\n){0,2500}?evidence_rules",
                        track) is not None)
    check("the merge, the gene-level step, the germline step and the "
          "snapshots read the table of JUNCTION_EVIDENCE, not of this step",
          "JUNCTION_CARRIERS.out.annotated.map" not in track
          and len(re.findall(r"JUNCTION_EVIDENCE\.out\.annotated", track)) >= 4)
    block = re.search(r"withName: JUNCTION_EVIDENCE \{(.*?)\n    \}", config,
                      re.S)
    block2 = re.search(r"withName: JUNCTION_CARRIERS \{(.*?)\n    \}", config,
                       re.S)
    check("one step publishes the table: JUNCTION_EVIDENCE leaves it to "
          "this step for a panel with evidence rules, and this step "
          "publishes it into the same folder and writes over",
          block is not None and block2 is not None
          and "leukemia_annotated.tsv" in block.group(1)
          and "evidence_rules" in block.group(1)
          and "? null : fn" in block.group(1)
          and "t2t/fusions" in block2.group(1)
          and "overwrite: true" in block2.group(1))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
