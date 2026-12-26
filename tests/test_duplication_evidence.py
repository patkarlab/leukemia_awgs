#!/usr/bin/env python3
"""
test_duplication_evidence.py

Tests bin/duplication_evidence.py: which rows of a table of a duplication
caller are in the default view of a report, and how many run-mates and how
many patients of a stored set carry the same duplication.

Every gene, length, count and label is made up. No patient data.

The default view
----------------
  1. inside the named gene, reads at the read       yes
     condition of the rules table
  2. one read below it; outside the gene; neither   no, and the reason says
                                                    what is missing
  3. inside the named gene not assessed; reads      no, and says so
     not stated
  4. the grade of the caller                        not read
  5. the read condition                             the row of the rules
                                                    table; no value in the
                                                    script
  5a. coding exon sequence of the reference         no: not in the view, and
      transcript not overlapped; not assessed       the reason says which;
                                                    with the other reasons
                                                    where several apply
The other samples
-----------------
  6. a run-mate with a row of the same gene and a   carries it
     length within the tolerance
  7. a length just beyond the tolerance; another    does not
     gene
  8. the tolerance is a share of the longer length  a long duplication may
                                                    differ by more bases
  9. the position                                   not read
 10. the highest read count among the carriers      a number; "not stated";
                                                    "not applicable"
 11. a run-mate with several rows of it             counted once
 12. no run-mate; no stored set                     0 and "not assessed"
 13. a row without a length                         "not assessed"
 14. a run-mate table of the other caller           stops
 15. the stored set                                 patients counted once
                                                    each; compared are those
                                                    with a table of the
                                                    caller for the gene
The stored set (catalogue)
--------------------------
 16. several analyses of one patient                one patient
 17. no label of a patient                          in the file
 18. a table without a row                          a line all the same
The script
----------
 19. annotate on a table                            seven columns after the
                                                    others, every other
                                                    cell as it was, no cell
                                                    empty, no row gained or
                                                    lost
 20. a table without the fact column; a table       stops
     already annotated; a rules table without
     the tolerance
The pipeline
------------
 21. the module                                     names the scripts,
                                                    stages its inputs in
                                                    folders, checks the
                                                    cells, sends its versions
 22. the workflow                                   both callers, only for a
                                                    panel with evidence rules
                                                    that asks for the facts;
                                                    the steps after read the
                                                    completed table
 23. the configuration                              one step publishes the
                                                    table

Usage
-----
    python3 tests/test_duplication_evidence.py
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
SCRIPT = REPO / "bin" / "duplication_evidence.py"
RULES = REPO / "assets" / "al_evidence_rules.tsv"
sys.path.insert(0, str(REPO / "bin"))
import duplication_evidence as de  # noqa: E402
import evidence_rules  # noqa: E402

PASSES = 0
FAILURES = []

TANDEM = ["sample", "gene", "label", "chrom", "ref_pos", "dup_length_bp", "in_frame",
          "support_reads", "spanning_reads", "confidence", "note", "inside_named_gene",
          "exon_overlap"]
INTRAGENIC = ["sample", "gene", "label", "chrom", "acceptor_pos", "donor_pos",
              "duplication_span_bp", "split_read_support", "confidence", "note",
              "inside_named_gene", "exon_overlap"]
IN_VIEW = "inside the named gene; reads at the default view; coding exon sequence overlapped"


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def tandem(position, length, reads, inside="yes", confidence="low", gene="GENE1",
           sample="SAMPLE_ONE", exon="yes"):
    return {"sample": sample, "gene": gene, "label": f"{gene}-dup", "chrom": "ctgA",
            "ref_pos": str(position), "dup_length_bp": str(length), "in_frame": "yes",
            "support_reads": str(reads), "spanning_reads": "40", "confidence": confidence,
            "note": "none", "inside_named_gene": inside, "exon_overlap": exon}


def intragenic(acceptor, donor, reads, inside="yes", gene="GENE2", sample="SAMPLE_ONE",
               exon="yes"):
    return {"sample": sample, "gene": gene, "label": f"{gene}-dup", "chrom": "ctgB",
            "acceptor_pos": str(acceptor), "donor_pos": str(donor),
            "duplication_span_bp": str(donor - acceptor), "split_read_support": str(reads),
            "confidence": "high", "note": "none", "inside_named_gene": inside,
            "exon_overlap": exon}


def write(path, header, rows):
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=header, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def read(path):
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        return list(reader.fieldnames), list(reader)


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *[str(a) for a in args]],
                          capture_output=True, text=True)


def main() -> int:
    rules = evidence_rules.load(RULES)
    floor = rules["min_molecules"]
    tolerance = evidence_rules.needed(rules, "duplication_length_tolerance_pct", RULES)

    with tempfile.TemporaryDirectory(prefix="dup_evidence_") as tmp:
        tmp = Path(tmp)

        def annotate(table, out, *extra, rules_file=RULES):
            done = run("annotate", "--table", table, "--rules", rules_file, "--output", out,
                       *extra)
            return done, (read(out) if done.returncode == 0 else (None, None))

        print("The default view")
        own = [tandem(100, 30, floor, confidence="low"),                 # 0 in the view
               tandem(200, 60, floor - 1),                               # 1 one read short
               tandem(300, 90, floor + 5, inside="no", confidence="high"),   # 2 outside
               tandem(400, 120, floor - 1, inside="no"),                 # 3 neither
               tandem(500, 150, floor, inside="not assessed"),           # 4 not assessed
               dict(tandem(600, 180, 0), support_reads="not stated"),    # 5 no count
               dict(tandem(700, 0, floor + 1), dup_length_bp="not stated")]  # 6 no length
        table = write(tmp / "SAMPLE_ONE.GENE1.tandem_dup.tsv", TANDEM, own)
        done, (columns, rows) = annotate(table, tmp / "alone.tsv")
        check("annotate runs on a table of a caller", done.returncode == 0, done.stderr[-300:])
        if done.returncode != 0:
            return finish()
        view = [(r["default_view"], r["default_view_reason"]) for r in rows]
        check("1 inside the named gene with reads at the read condition: in the default view",
              view[0] == ("yes", IN_VIEW) and de.IN_VIEW == IN_VIEW, str(view[0]))
        check("2 one read below it: not in the view, and the reason says so",
              view[1] == ("no", "reads below the default view"), str(view[1]))
        check("2 outside the gene, whatever its reads and its grade: not in the view",
              view[2] == ("no", "outside the named gene"), str(view[2]))
        check("2 neither: both reasons",
              view[3] == ("no", "outside the named gene; reads below the default view"),
              str(view[3]))
        check("3 inside the named gene not assessed: not in the view, and says so",
              view[4] == ("no", "inside the named gene: not assessed"), str(view[4]))
        check("3 reads not stated: not in the view, and says so",
              view[5] == ("no", "reads not stated"), str(view[5]))
        check("4 the grade of the caller is not read: a row of low grade is in the view, "
              "a row of high grade outside the gene is not",
              (own[0]["confidence"], view[0][0], own[2]["confidence"], view[2][0])
              == ("low", "yes", "high", "no"))
        other_rules = tmp / "rules.tsv"
        other_rules.write_text(re.sub(r"(?m)^min_molecules\t\d+", f"min_molecules\t{floor + 1}",
                                      RULES.read_text()))
        done2, (_c, rows2) = annotate(table, tmp / "stricter.tsv", rules_file=other_rules)
        check("5 the read condition is the row of the rules table: one read more asked, "
              "and the row with exactly the reads leaves the view",
              done2.returncode == 0 and rows2[0]["default_view"] == "no"
              and rows2[0]["default_view_reason"] == "reads below the default view",
              str(rows2[0] if rows2 else done2.stderr[-200:]))
        exons = [tandem(100, 30, floor + 4, exon="no", confidence="high"),      # 0 no exon
                 tandem(200, 30, floor + 4, exon="not assessed"),               # 1 not assessed
                 tandem(300, 30, floor - 1, inside="no", exon="no"),            # 2 all three
                 tandem(400, 30, floor, exon="yes")]                            # 3 in the view
        done3, (_c, rows3) = annotate(write(tmp / "SAMPLE_ONE.GENE3.tandem_dup.tsv", TANDEM, exons),
                                      tmp / "exons.tsv")
        view3 = [(r["default_view"], r["default_view_reason"]) for r in rows3]
        check("5a inside the gene with the reads, over no coding exon sequence of the "
              "reference transcript: not in the view, whatever its grade, and the reason says so",
              done3.returncode == 0 and view3[0] == ("no", "no coding exon sequence overlapped"),
              str(view3[:1] or done3.stderr[-200:]))
        check("5a coding exon sequence not assessed: not in the view, and says so",
              view3[1] == ("no", "coding exon sequence: not assessed"), str(view3[1:2]))
        check("5a every reason that applies is given, in the order of the conditions",
              view3[2] == ("no", "outside the named gene; reads below the default view; "
                                 "no coding exon sequence overlapped"), str(view3[2:3]))
        check("5a the three conditions met: in the view", view3[3] == ("yes", IN_VIEW), str(view3[3:4]))

        print("The other samples")
        # lengths: 100 is within the tolerance of 100 +/- tolerance per cent of the longer
        near = 100 + (100 * tolerance) // (100 - tolerance)        # the longest that still matches 100
        far = near + 1
        mate_one = write(tmp / "SAMPLE_TWO.GENE1.tandem_dup.tsv", TANDEM, [
            tandem(9000, near, 7, sample="SAMPLE_TWO"),
            tandem(9100, near - 1, 12, sample="SAMPLE_TWO"),
            tandem(9200, 1000, 2, sample="SAMPLE_TWO")])
        mate_two = write(tmp / "SAMPLE_THREE.GENE1.tandem_dup.tsv", TANDEM, [
            tandem(100, far, 9, sample="SAMPLE_THREE"),
            tandem(100, 100, 5, gene="GENE9", sample="SAMPLE_THREE"),
            dict(tandem(5, 1000 + (1000 * tolerance) // (100 - tolerance), 0,
                        sample="SAMPLE_THREE"), support_reads="not stated")])
        (tmp / "mine").mkdir()
        mine = write(tmp / "mine" / "SAMPLE_ONE.GENE1.tandem_dup.tsv", TANDEM, [
            tandem(100, 100, 5),                                          # 0
            tandem(100, 1000, 5),                                         # 1
            tandem(100, 5000, 5),                                         # 2
            dict(tandem(100, 0, 5), dup_length_bp="not stated")])         # 3
        done, (columns, rows) = annotate(mine, tmp / "mates.tsv", "--run-mate", mate_one,
                                         "--run-mate", mate_two)
        check("annotate runs with two run-mates", done.returncode == 0, done.stderr[-300:])
        if done.returncode != 0:
            return finish()
        check("6 a run-mate with a row of the same gene and a length within the tolerance "
              "carries the duplication",
              rows[0]["run_mates_compared"] == "2" and rows[0]["run_mates_with_duplication"] == "1",
              str(rows[0]))
        check("7 one base beyond the tolerance does not; a row of another gene does not",
              rows[0]["run_mates_with_duplication"] == "1"
              and de.same_length(100, near, tolerance) and not de.same_length(100, far, tolerance))
        check("8 the tolerance is a share of the longer length: a long duplication may differ "
              "by more bases than a short one",
              rows[1]["run_mates_with_duplication"] == "2"
              and (1000 * tolerance) // (100 - tolerance) > near - 100, str(rows[1]))
        check("9 the position is not read: the carrier lies elsewhere in the gene",
              rows[0]["run_mates_with_duplication"] == "1" and rows[0]["ref_pos"] == "100"
              and read(mate_one)[1][0]["ref_pos"] == "9000")
        check("10 the highest read count among the carriers",
              rows[0]["run_mates_max_reads"] == "12", rows[0]["run_mates_max_reads"])
        check("10 a carrier without a count is passed over; no carrier: not applicable",
              rows[1]["run_mates_max_reads"] == "2"
              and rows[2]["run_mates_with_duplication"] == "0"
              and rows[2]["run_mates_max_reads"] == "not applicable",
              f"{rows[1]['run_mates_max_reads']} {rows[2]['run_mates_max_reads']}")
        only_unstated = write(tmp / "SAMPLE_FOUR.GENE1.tandem_dup.tsv", TANDEM, [
            dict(tandem(1, 100, 0, sample="SAMPLE_FOUR"), support_reads="not stated")])
        _d, (_c, rows_unstated) = annotate(mine, tmp / "unstated.tsv", "--run-mate",
                                           only_unstated)
        check("10 carriers of which none holds a count: not stated",
              rows_unstated[0]["run_mates_with_duplication"] == "1"
              and rows_unstated[0]["run_mates_max_reads"] == "not stated", str(rows_unstated[0]))
        check("11 a run-mate with two rows of the duplication counts once",
              rows[0]["run_mates_with_duplication"] == "1")
        _d, (_c, alone) = annotate(mine, tmp / "nomates.tsv")
        check("12 no run-mate and no stored set: 0 compared, and not assessed",
              [alone[0][c] for c in de.COLUMNS[2:]]
              == ["0", "not assessed", "not assessed", "0", "not assessed"], str(alone[0]))
        check("13 a row without a length: not assessed, though run-mates were compared",
              rows[3]["run_mates_compared"] == "2"
              and rows[3]["run_mates_with_duplication"] == "not assessed"
              and rows[3]["run_mates_max_reads"] == "not assessed", str(rows[3]))
        other_caller = write(tmp / "SAMPLE_TWO.GENE2.intragenic_dup.tsv", INTRAGENIC,
                             [intragenic(1000, 1100, 4, sample="SAMPLE_TWO")])
        wrong, _ = annotate(mine, tmp / "wrong.tsv", "--run-mate", other_caller)
        check("14 a run-mate table of the other caller stops the script",
              wrong.returncode != 0 and "not a table of the caller" in wrong.stderr,
              wrong.stderr[-200:])

        print("The length the run-mates are compared by")
        with_commonest = TANDEM + ["commonest_length_bp"]
        (tmp / "mine2").mkdir()
        # the caller states `far` where most reads carry 100, and 100 where most carry `far`
        mine2 = write(tmp / "mine2" / "SAMPLE_ONE.GENE1.tandem_dup.tsv", with_commonest, [
            dict(tandem(100, far, 5), commonest_length_bp="100"),                 # 0
            dict(tandem(100, 100, 5), commonest_length_bp=str(far)),              # 1
            dict(tandem(100, 100, 5), commonest_length_bp="not assessed")])       # 2
        mate2 = write(tmp / "SAMPLE_FIVE.GENE1.tandem_dup.tsv", with_commonest, [
            dict(tandem(9000, far, 7, sample="SAMPLE_FIVE"), commonest_length_bp="100")])
        done3, (_c3, rows3) = annotate(mine2, tmp / "mates2.tsv", "--run-mate", mate2)
        check("a table that states the length most reads carry is compared with its "
              "run-mates by that length, on both sides",
              done3.returncode == 0 and rows3[0]["run_mates_with_duplication"] == "1"
              and rows3[0]["run_mates_max_reads"] == "7"
              and rows3[1]["run_mates_with_duplication"] == "0"
              and "run-mates compared by commonest_length_bp" in done3.stderr,
              str(rows3 if rows3 else done3.stderr[-300:]))
        check("a row whose commonest length is not a number: not assessed",
              done3.returncode == 0
              and rows3[2]["run_mates_with_duplication"] == "not assessed", str(rows3))
        check("the length the caller states is left as it is",
              done3.returncode == 0 and rows3[0]["dup_length_bp"] == str(far)
              and rows3[1]["dup_length_bp"] == "100")
        lacking, _ = annotate(mine2, tmp / "lacking.tsv", "--run-mate", mate_one)
        check("a run-mate table that does not state it stops the script",
              lacking.returncode != 0 and "commonest_length_bp" in lacking.stderr,
              lacking.stderr[-200:])
        check("a table without the column is compared by the stated length, as before",
              "run-mates compared by dup_length_bp" in done.stderr, done.stderr[-200:])

        print("The stored set (catalogue)")
        stored_tables = [
            write(tmp / "LABEL_B_first.tandem_dup.tsv", TANDEM, [
                tandem(1, 100, 6, sample="LABEL_B"), tandem(2, 104, 3, sample="LABEL_B")]),
            write(tmp / "LABEL_B_second.tandem_dup.tsv", TANDEM, [
                tandem(1, 101, 8, sample="LABEL_B")]),
            write(tmp / "LABEL_A.tandem_dup.tsv", TANDEM, [
                tandem(1, 4500, 2, sample="LABEL_A")])]
        catalogue = tmp / "stored.tsv"
        made = run("catalogue", "--table", *stored_tables, "--output", catalogue)
        empty = write(tmp / "LABEL_C.tandem_dup.tsv", TANDEM, [])
        check("the catalogue is made from stored tables", made.returncode == 0, made.stderr[-200:])
        cat_columns, cat_rows = read(catalogue)
        check("16 several analyses of one patient are one patient; patients are numbered in "
              "the order of their labels",
              cat_columns == de.CATALOGUE_COLUMNS
              and sorted({r["patient"] for r in cat_rows}) == ["P1", "P2"]
              and {r["length"] for r in cat_rows if r["patient"] == "P1"} == {"4500"}
              and {r["length"] for r in cat_rows if r["patient"] == "P2"} == {"100", "101", "104"},
              str(cat_rows))
        check("17 no label of a patient is in the file",
              "LABEL" not in catalogue.read_text())
        no_names = run("catalogue", "--table", empty, "--output", tmp / "empty.tsv")
        named = run("catalogue", "--table", empty, "--patient", "LABEL_C", "--gene", "GENE1",
                    "--output", tmp / "empty.tsv")
        check("18 a table without a row needs the patient and the gene said, and then gives "
              "a line with no length, so that the patient counts as compared",
              no_names.returncode != 0 and named.returncode == 0
              and read(tmp / "empty.tsv")[1]
              == [{"patient": "P1", "gene": "GENE1", "length_column": "dup_length_bp",
                   "length": "none", "reads": "none"}],
              f"{no_names.returncode} {named.returncode} {named.stderr[-200:]}")
        done, (_c, rows) = annotate(mine, tmp / "stored_out.tsv", "--stored", catalogue)
        check("15 the stored set: patients are counted once each",
              done.returncode == 0 and rows[0]["stored_patients_compared"] == "2"
              and rows[0]["stored_patients_with_duplication"] == "1"
              and rows[2]["stored_patients_with_duplication"] == "1", str(rows[0] if rows else ""))
        other_gene = write(tmp / "SAMPLE_ONE.GENE7.tandem_dup.tsv", TANDEM,
                           [tandem(1, 100, 5, gene="GENE7")])
        _d, (_c, rows7) = annotate(other_gene, tmp / "gene7.tsv", "--stored", catalogue)
        check("15 a gene the stored set holds no table for: 0 compared, not assessed",
              rows7[0]["stored_patients_compared"] == "0"
              and rows7[0]["stored_patients_with_duplication"] == "not assessed", str(rows7[0]))
        split_table = write(tmp / "SAMPLE_ONE.GENE1.intragenic_dup.tsv", INTRAGENIC,
                            [intragenic(1000, 1100, 4, gene="GENE1")])
        _d, (_c, rows_split) = annotate(split_table, tmp / "split.tsv", "--stored", catalogue)
        check("15 the stored tables of the other caller are not compared",
              rows_split[0]["stored_patients_compared"] == "0", str(rows_split[0]))

        print("The script")
        done, (columns, rows) = annotate(table, tmp / "whole.tsv", "--run-mate", mate_one)
        check("19 seven columns after the others, in their order",
              columns == TANDEM + de.COLUMNS, str(columns))
        check("19 every cell of the caller is as it was; no row gained or lost",
              len(rows) == len(own)
              and all(r[c] == o[c] for r, o in zip(rows, own) for c in TANDEM))
        check("19 no cell is empty",
              all(r[c] != "" for r in rows for c in columns))
        _d, (columns_split, rows_split) = annotate(split_table, tmp / "split2.tsv")
        check("19 the table of the other caller: its reads are its split reads",
              columns_split == INTRAGENIC + de.COLUMNS
              and rows_split[0]["default_view"] == ("yes" if 4 >= floor else "no"),
              str(rows_split[0]))
        for missing in ("inside_named_gene", "exon_overlap"):
            bare = write(tmp / f"bare_{missing}.tsv", [c for c in TANDEM if c != missing],
                         [{k: v for k, v in own[0].items() if k != missing}])
            stopped, _ = annotate(bare, tmp / f"bare_{missing}_out.tsv")
            check(f"20 a table without the fact column {missing} stops the script",
                  stopped.returncode != 0 and f"no column {missing}" in stopped.stderr,
                  stopped.stderr[-200:])
        twice, _ = annotate(tmp / "whole.tsv", tmp / "twice.tsv")
        check("20 a table that is already annotated stops the script",
              twice.returncode != 0 and "already has" in twice.stderr, twice.stderr[-200:])
        short_rules = tmp / "short_rules.tsv"
        short_rules.write_text("".join(
            line for line in RULES.read_text().splitlines(keepends=True)
            if not line.startswith("duplication_length_tolerance_pct")))
        no_rule, _ = annotate(table, tmp / "norule.tsv", rules_file=short_rules)
        check("20 a rules table without the tolerance stops the script",
              no_rule.returncode != 0 and "duplication_length_tolerance_pct" in no_rule.stderr,
              no_rule.stderr[-200:])

    print("The pipeline")
    module = (REPO / "modules" / "local" / "duplication_evidence.nf").read_text()
    tracks = {"hg38": (REPO / "subworkflows" / "local" / "hg38_track.nf").read_text(),
              "t2t": (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()}
    config = (REPO / "conf" / "modules.config").read_text()
    check("21 the module names the scripts its command imports, stages every input in a "
          "folder of its own, checks the cells of what it wrote and sends its versions",
          "duplication_evidence.py annotate" in module and "evidence_rules.py" in module
          and "check_table_cells.py --table" in module
          and all(f"stageAs: '{folder}/*'" in module
                  for folder in ("own", "run_mates", "stored", "evidence_rules"))
          and "topic: versions" in module and "stub:" in module)
    check("21 the module gives no option for a placeholder: a sample without a run-mate, "
          "a run without a stored set", module.count("'NO_FILE'") >= 2)
    steps = {"hg38": ("FOCAL_TANDEM_DUP", "TANDEM_DUP_EVIDENCE"),
             "t2t": ("FOCAL_INTRAGENIC_DUP", "INTRAGENIC_DUP_EVIDENCE")}
    for track, (caller, step) in steps.items():
        text = tracks[track]
        check(f"22 {track}: the step is included under a name of its own and runs for a panel "
              f"with evidence rules that asks for the facts of the duplications",
              f"DUPLICATION_EVIDENCE as {step}" in text
              and re.search(r"evidence_rules &&\s*params\.panels\[meta\.panel\]\?\."
                            r"duplication_facts(?:.|\n){0,1500}?" + step + r"\(", text)
              is not None)
        check(f"22 {track}: what the track gives out is the completed table for such a panel "
              f"and the caller's own for any other",
              re.search(caller + r"\.out\.tsv\s*\.filter \{ meta, _table -> !\((?:.|\n){0,200}?"
                        r"\.mix\(" + step + r"\.out\.tsv\)", text) is not None
              and re.search(r"focal_dup\s*=\s*ch_\w+_dup\n", text) is not None)
        own_block = re.search(r"withName: " + caller + r" \{(.*?)\n    \}", config, re.S)
        step_block = re.search(r"withName: " + step + r" \{(.*?)\n    \}", config, re.S)
        check(f"23 {track}: one step publishes the table: the caller leaves it to this step "
              f"for such a panel, and this step publishes into the same folder and writes over",
              own_block is not None and step_block is not None
              and "? null : fn" in own_block.group(1)
              and "duplication_facts" in own_block.group(1)
              and f"{track}/focal_dup" in own_block.group(1)
              and f"{track}/focal_dup" in step_block.group(1)
              and "overwrite: true" in step_block.group(1))
    return finish()


def finish() -> int:
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
