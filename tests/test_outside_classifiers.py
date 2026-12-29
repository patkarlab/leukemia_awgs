#!/usr/bin/env python3
"""
test_outside_classifiers.py

The outside classifiers of the multiome add-on: the table of what they said
(bin/outside_classifiers.py with assets/multiome_outside_classifiers.tsv), the
pin of their R environment (bin/check_r_packages.py with the rows of
assets/sparsh_multiome_pin.tsv) and how the step asks for them. Every answer
here is made up; no classifier and no R is run: a small script stands in for
Rscript.

  1. the table of the repository       three classifiers are run, ClinAML and
                                       BALL6 are left out, each with a reason
  2. a case                            one row per result, the call, its score,
                                       whether the tool shows it; the two that
                                       are left out say why; no empty cell
  3. no call; a classifier that did    "no call"; "not assessed" with what the
     not finish; no file               tool says
     an answer without a score of      the answer, "not applicable" as its
     its own; an immature cluster      score, and both shares; the cluster
  4. a file without a column           an error, and no table; so is an answer
                                       that no column and no row knows
  5. the line for the status row       names what ran and what was left out,
                                       and holds no call
  6. the R environment                 the pinned one passes; another version,
                                       a missing and an added package fail
  7. the pin of the clone              still read from the same table
  8. the step                          asks by the tool's own option, for a
                                       panel whose block has the key and while
                                       the parameter is on; tells ClinAML of a
                                       folder that is not there; never asks
                                       for BALL6; checks the pin first
  9. panels without the key            the command is what it was
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TABLE = REPO / "assets" / "multiome_outside_classifiers.tsv"
PIN = REPO / "assets" / "sparsh_multiome_pin.tsv"
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:500]}")


def run(script, *arguments):
    return subprocess.run([sys.executable, "-B", str(REPO / "bin" / script), *map(str, arguments)],
                          capture_output=True, text=True)


def rows_of(path):
    lines = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    return [dict(zip(lines[0], cells)) for cells in lines[1:]]


FILES = {
    "AMLmapR_predictions.tsv": {"CLUSTER_1": "-0.4", "CLUSTER_2": "0.12345", "prediction": "CLUSTER_2",
                                "pass_cutoff": "TRUE"},
    "ALLCatchR2_lineage.tsv": {"sample": "CASE", "B-ALL": "0.81", "T-ALL": "0.19", "prediction": "B-ALL"},
    "ALLCatchR2_BALL_subtypes.tsv": {"Score": "0.7", "Prediction": "SUBTYPE_1", "Confidence": "candidate",
                                     "Immuno": "NA", "BlastCounts": "12.3456"},
    "ALLCatchR2_TALL_subtypes.tsv": {"T-ALL main-cluster high-confidence": "", "T-ALL immature high-confidence": "",
                                     "T-ALL main-cluster candidate": "NA", "T-ALL immature candidate": ""},
    "MD_ALL_predictions.tsv": {"svm_pred": "SUBTYPE_2", "svm_predScore": "1", "phenoGraph_pred": "SUBTYPE_1",
                               "phenoGraph_predScore": "0.5"}}
DONE = {"AMLmapR": "completed", "ALLCatchR2": "completed_v2(made up)", "MD_ALL": "completed"}


def case(folder, files=None, status=None, calls=()):
    top = folder / "CASE.sparsh_multiome"
    (top / "classifiers").mkdir(parents=True)
    for name, row in (FILES if files is None else files).items():
        (top / "classifiers" / name).write_text("\t".join(f'"{c}"' for c in row) + "\n"
                                                + "\t".join(f'"{v}"' for v in row.values()) + "\n")
    (top / "classifiers" / "r_classifiers_status.json").write_text(json.dumps(DONE if status is None else status))
    (folder / "summary.json").write_text(json.dumps({"r_classifier_calls": {c: "made up" for c in calls}}))
    done = run("outside_classifiers.py", "--case", "CASE", "--folder", top, "--summary", folder / "summary.json",
               "--table", TABLE, "--use-note", "research use only", "--out", folder / "out.tsv")
    return done, rows_of(folder / "out.tsv") if (folder / "out.tsv").exists() else []


def main():
    table = rows_of(TABLE)
    check("1 the classifiers that are run", {r["tool"] for r in table if r["run"] == "yes"} == {"AMLmapR", "ALLCatchR2", "MD-ALL"})
    check("1 those left out, each with a reason",
          {r["tool"] for r in table if r["run"] == "no"} == {"ClinAML", "BALL6"}
          and all(len(r["reason"]) > 20 for r in table if r["run"] == "no"))

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        done, rows = case(tmp / "a", calls=("ALLCatchR2_Lineage", "ALLCatchR2_BALL", "MD_ALL"))
        got = {(r["tool"], r["result"]): r for r in rows}
        check("2 one row per row of the table, in its order", done.returncode == 0
              and [(r["tool"], r["result"]) for r in rows] == [(r["tool"], r["result"]) for r in table], done.stderr)
        if rows:
            check("2 a score named by the call", (got[("AMLmapR", "myeloid cluster")]["call"],
                  got[("AMLmapR", "myeloid cluster")]["score"]) == ("CLUSTER_2", "0.1235"))
            check("2 a score of its own column, and more of the result; a detail that states nothing is left out",
                  (got[("ALLCatchR2", "B-ALL subtype")]["score"], got[("ALLCatchR2", "B-ALL subtype")]["detail"])
                  == ("0.7", "confidence candidate"))
            check("2 which rows the tool shows", [r["shown_by_tool"] for r in rows]
                  == ["no", "yes", "yes", "no", "yes", "yes", "no", "no"], [r["shown_by_tool"] for r in rows])
            check("2 the two left out are not run, with the reason", all(
                r["status"] == "not run" and r["reason"] == t["reason"] for r, t in zip(rows, table) if t["run"] == "no"))
            check("2 no empty cell, and the statement of use on every row",
                  all(all(r.values()) and r["use_note"] == "research use only" for r in rows))
            check("2 an estimate of blasts is not taken over", "12.3" not in (tmp / "a" / "out.tsv").read_text())
            check("3 no call", got[("ALLCatchR2", "T-ALL cluster")]["call"] == "no call")
        check("5 the line names what ran and what was left out, and no call",
              "AMLmapR, ALLCatchR2, MD-ALL; not run: ClinAML, BALL6" in done.stdout
              and "SUBTYPE" not in done.stdout and "CLUSTER" not in done.stdout, done.stdout)

        done, rows = case(tmp / "b", status=dict(DONE, MD_ALL="not run: made-up reason"))
        check("3 a classifier that did not finish: not assessed, with what the tool says",
              [r["reason"] for r in rows if r["tool"] == "MD-ALL"] == ["the tool says: not run: made-up reason"] * 2
              and {r["status"] for r in rows if r["tool"] == "MD-ALL"} == {"not assessed"}
              and "not assessed: MD-ALL" in done.stdout, rows)
        done, rows = case(tmp / "c", files={k: v for k, v in FILES.items() if not k.startswith("AMLmapR")})
        check("3 completed and no file: not assessed", rows and rows[0]["status"] == "not assessed"
              and "no file" in rows[0]["reason"])
        done, rows = case(tmp / "d", files=dict(FILES, **{"MD_ALL_predictions.tsv": {"other": "1"}}))
        check("4 a file without a column of the table is an error, and no table is written",
              done.returncode == 1 and not rows and "no column svm_pred" in done.stderr, done.stderr)

        lineage = {"sample": "CASE", "B-ALL": "0.41", "T-ALL": "0.59", "prediction": "Unclassified"}
        immature = dict(FILES["ALLCatchR2_TALL_subtypes.tsv"], **{"T-ALL immature candidate": "SUBTYPE_3"})
        done, rows = case(tmp / "e", files=dict(FILES, **{"ALLCatchR2_lineage.tsv": lineage,
                                                          "ALLCatchR2_TALL_subtypes.tsv": immature}))
        got = {(r["tool"], r["result"]): r for r in rows}
        read = [tuple(got.get(("ALLCatchR2", result), {}).get(c) for c in ("status", "call", "score", "detail"))
                for result in ("lineage", "T-ALL cluster")]
        check("3 an answer without a score of its own, and an immature cluster", read == [
            ("assessed", "Unclassified", "not applicable", "B-ALL 0.41; T-ALL 0.59"),
            ("assessed", "SUBTYPE_3", "not applicable", "immature, candidate SUBTYPE_3")], (read, done.stderr))
        done, rows = case(tmp / "f", files=dict(FILES, **{"ALLCatchR2_lineage.tsv": dict(lineage, prediction="Other")}))
        check("4 an answer that no column and no row knows is an error",
              done.returncode == 1 and not rows and "no column Other" in done.stderr, done.stderr)

        # ---- 6, 7 ------------------------------------------------------------------
        pin = tmp / "pin.tsv"
        pin.write_text("kind\tpath\tsha256\tbytes\tnote\ncommit\t.\t" + "a" * 40 + "\t.\tmade up\n"
                       "r_version\tR\t9.9.9\t.\tR\nr_package\tone\t1.0\t.\tCRAN\nr_package\ttwo\t2.0\t.\tCRAN\n")

        def environment(name, *packages):
            script = tmp / name
            script.write_text("#!/bin/sh\ncat <<'END'\nr_version\tR\t9.9.9\t.\n"
                              + "".join(f"r_package\t{p}\t{v}\tCRAN\n" for p, v in packages) + "END\n")
            script.chmod(0o755)
            return run("check_r_packages.py", "--rscript", script, "--pin", pin)
        done = environment("good", ("one", "1.0"), ("two", "2.0"))
        check("6 the pinned environment passes", done.returncode == 0 and "2 pinned packages" in done.stdout, done.stderr)
        for name, packages, said in (("another version", (("one", "1.1"), ("two", "2.0")), "one 1.1, pinned 1.0"),
                                     ("a missing package", (("one", "1.0"),), "missing two"),
                                     ("an added package", (("one", "1.0"), ("two", "2.0"), ("six", "6")), "not pinned six")):
            done = environment(name.replace(" ", "_"), *packages)
            check(f"6 {name} fails", done.returncode == 1 and said in done.stderr, done.stderr)
        check("6 no R at the path fails", run("check_r_packages.py", "--rscript", tmp / "none", "--pin", pin).returncode == 1)
    kinds = [r["kind"] for r in rows_of(PIN)]
    check("7 the table of the tool holds one commit, one version of R and its packages",
          kinds.count("commit") == 1 and kinds.count("r_version") == 1 and kinds.count("r_package") > 100)
    sys.path.insert(0, str(REPO / "bin"))
    sys.dont_write_bytecode = True
    import check_pinned_clone
    commit, added = check_pinned_clone.load_pin(PIN)
    check("7 the check of the clone reads its commit from it and passes the rows of R over",
          re.fullmatch("[0-9a-f]{40}", commit) is not None and added == {})
    named = {r["path"] for r in rows_of(PIN) if r["kind"] == "r_package" and re.search(r" [0-9a-f]{40}$", r["note"])}
    check("7 the classifiers' own packages name the commit they are from", {"AMLmapR", "ALLCatchR2", "MDALL"} <= named, named)

    # ---- 8, 9 ------------------------------------------------------------------------
    module = (REPO / "modules" / "local" / "sparsh_multiome.nf").read_text()
    script = module.split("    script:\n", 1)[1].split("    stub:\n", 1)[0]
    check("8 the condition: the parameter and the key of the panel",
          "def outside      = params.sparsh_multiome_outside && params.panels[meta.panel]?.multiome_outside_classifiers" in script)
    check("8 the tool's own option, ClinAML told of a folder that is not there, BALL6 not asked for",
          "outside ? '--run_r_classifiers --clinaml_model_dir clinaml_is_left_out' : ''" in script
          and "ball6" not in script.split('"""', 1)[1].lower())
    check("8 the pin of the environment is checked before the tool runs",
          0 < script.index("check_r_packages.py --rscript") < script.index("run_bam.py"))
    check("8 the table is written after the tool, and what ran is on the status row",
          script.index("run_bam.py") < script.index("outside_classifiers.py --case") < script.index("addon_status.py \\")
          and "\\$stated_note\\$outside_note;" in script)
    config = (REPO / "nextflow.config").read_text()
    panels = (REPO / "conf" / "panels.config").read_text()
    check("8 the parameter is on by default", re.search(r"^\s*sparsh_multiome_outside\s*=\s*true$", config, re.M) is not None)
    check("8 one panel block has the key, the one with the report of a case",
          len(re.findall(r"^\s*multiome_outside_classifiers = true$", panels, re.M)) == 1
          and panels.index("case_report = true") < panels.index("multiome_outside_classifiers = true"))
    check("9 without the key nothing is added to the command, to the status row or to the output",
          "outside ? '--run_r" in script and 'outside_note=""' in script
          and re.search(r'outside_classifiers\.tsv"\),\s*emit: outside, optional: true', module) is not None)
    print(f"test_outside_classifiers: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
