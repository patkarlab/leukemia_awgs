#!/usr/bin/env python3
"""
test_report_case_step.py

Tests the step that builds the report of a case (REPORT_CASE,
case_report_v1) and its place in the pipeline.

The script of the step
----------------------
The script of modules/local/report_case.nf is taken from the module, its
variables are filled in as Nextflow fills them, and it is run with bash in a
folder laid out as the step's task folder: the files of a made-up case, each
in a folder of its own (given/<n>/), the builder's folder, the asset tables
and the files of other projects. The case and its asset tables are those of
tests/test_report_builder.py. No patient data.

  1. the step builds the report, moves it, and     the folder is there, the
     checks it where it was moved to               one it was built in is not
  2. the inputs file it writes                     each file with its kind
  3. what the check said is kept beside the report
  4. its versions                                  the builder, the check and
                                                   the viewer
  5. nothing is written into the builder's folder
     what the run states is handed to the builder   the references the tables
                                                   are on, in the manifest
  6. a report that does not pass the check         the step fails, and says
                                                   where
  7. a case the builder refuses                    the step fails, no report
  8. a case without any file                       a report whose tables all
                                                   read "not run"
 16. the rules files of the pipeline               each with its name, to the
                                                   builder and to the check
 18. the state of the run                          every condition the inputs
                                                   table names, to the
                                                   builder; the workflow
                                                   reads the names from that
                                                   table
The gate of reports
-------------------
  9. --case-report hands the folder to check_report.py; without it the gate
     reads its arguments as before
The pipeline
------------
 10. the module                                    builds, then moves, then
                                                   checks; stub; outputs
 11. the kinds the workflow hands to the step      kinds of
                                                   assets/report_inputs.tsv
 12. the kinds the tables of the report read       handed over, every one
 13. the files are sorted before they reach the step; a sample without files
     still reaches it
 14. the key                                       one panel block; read as a
                                                   switch, not as a file
 15. the report is published, and written over on a resumed run
 17. the rules files                               staged one by one, handed
                                                   to the builder and to the
                                                   check; the workflow hands
                                                   over the files the forms
                                                   of the report name
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
VENDOR = REPO / "assets" / "vendor"
MODULE = REPO / "modules" / "local" / "report_case.nf"
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(BUILDER))
sys.path.insert(0, str(REPO / "bin"))
import test_report_builder as made  # noqa: E402
import panel_blocks  # noqa: E402
import column_store  # noqa: E402
import final_report  # noqa: E402
import drawings  # noqa: E402
import input_notes  # noqa: E402
import follow_columns  # noqa: E402
import build_report  # noqa: E402
import igv_pages  # noqa: E402
import report_config  # noqa: E402

# Kinds a table of the report reads that the workflow does not hand over yet. None: the
# pages of the duplications came with the step that makes them. The set stays empty.
NOT_YET = set()
# A tab that follows a switch of its own (a parameter of the pipeline):
# every file its tables read is expected only while the switch is on, so
# that a run with the switch off says so on the tab, with the reason.
OWN_SWITCH = {"germline": "germline_disclosure", "pharmacogenomics": "pharmacogenomics"}

PASSES = 0
FAILURES = []


# What a run states of its references; made up.
REFERENCES = ("made-up reference one", "made-up reference two")


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def task_script(values):
    """The script of the step as bash: the text between the quotes that
    follow `script:` (the lines before them are Groovy: what the step reads
    from the run), with Nextflow's variables filled in and its escapes
    undone."""
    text = MODULE.read_text()
    body = text.split('    script:\n', 1)[1].split('    """\n', 1)[1].split('\n    """\n', 1)[0]
    body = textwrap.dedent(body)

    def fill(found):
        token = found.group(0)
        if token == "\\\\":
            return "\\"
        if token == "\\$":
            return "$"
        name = token[2:-1]
        if name not in values:
            raise KeyError(f"the script names ${{{name}}}, which the test does not fill in")
        return values[name]

    return re.sub(r"\\\\|\\\$|\$\{[^}]*\}", fill, body)


def lay_out(task, inputs, assets, builder=BUILDER, rules=()):
    """The task folder as Nextflow stages it. Returns the kinds, in the
    order of the files. `rules` holds the rules files of the pipeline, as
    pairs of name and path."""
    task.mkdir(parents=True)
    kinds = []
    for number, (kind, path) in enumerate(inputs, 1):
        (task / "given" / str(number)).mkdir(parents=True)
        os.symlink(path, task / "given" / str(number) / path.name)
        kinds.append(kind)
    for number, (_name, path) in enumerate(rules, 1):
        (task / "rule_files" / str(number)).mkdir(parents=True)
        os.symlink(path, task / "rule_files" / str(number) / path.name)
    (task / "report_assets").mkdir()
    for table in sorted(assets.glob("report_*.tsv")):
        os.symlink(table, task / "report_assets" / table.name)
    os.symlink(builder, task / "report_builder")
    os.symlink(VENDOR, task / "vendor")
    return kinds


def run_step(task, kinds, case=made.CASE, rule_names=(), run_state=()):
    script = task_script({"kinds.join(' ')": " ".join(kinds), "meta.id": case,
                          "rule_names.join(' ')": " ".join(rule_names),
                          "run_state_args": " ".join(f"--run-state {state}" for state in run_state),
                          "meta.panel": "made_up_panel", "builder": "report_builder",
                          "vendor": "vendor", "task.process": "REPORT_CASE",
                          "t2t_label": REFERENCES[0], "hg38_label": REFERENCES[1],
                          "own_tables": "# every table of the report is the shared one"})
    (task / ".command.sh").write_text("#!/bin/bash\n" + script)
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), str(REPO / "bin"),
                                   env.get("PATH", "")])
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    return subprocess.run(["bash", ".command.sh"], cwd=task, env=env,
                          capture_output=True, text=True)


def files_of(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*"))


def main():
    version = igv_pages.vendored(VENDOR)["igv.js"]["version"]
    module = MODULE.read_text()

    with tempfile.TemporaryDirectory(prefix="report_case_step_") as tmp:
        tmp = Path(tmp)
        assets = tmp / "assets"
        assets.mkdir()
        made.write_assets(assets)
        case = made.write_case(tmp / "run", version)
        # the builder's folder as a run copy holds it: no folder of compiled files
        builder = tmp / "report_builder"
        shutil.copytree(BUILDER, builder, ignore=shutil.ignore_patterns("__pycache__"))
        before = files_of(builder)

        # ---- 1-5 --------------------------------------------------------------
        task = tmp / "task"
        kinds = lay_out(task, case["inputs"], assets, builder)
        done = run_step(task, kinds)
        check("1 the step runs", done.returncode == 0, (done.stdout + done.stderr)[-700:])
        report = task / made.CASE
        check("1 the report is in the folder the step gives out",
              (report / "index.html").is_file() and (report / "data" / "manifest.js").is_file())
        check("1 the folder it was built in is gone", not (task / "built_here").exists())
        said = (task / f"{made.CASE}.report_check.txt").read_text() \
            if (task / f"{made.CASE}.report_check.txt").is_file() else ""
        check("3 what the check said is kept beside the report",
              said.startswith("check_report: passed: case CASE_ONE") and "FAIL" not in said, said[-300:])
        lines = (task / "inputs.tsv").read_text().splitlines() if (task / "inputs.tsv").is_file() else []
        check("2 the inputs file: a header and one line per file, each with its kind",
              lines[:1] == ["kind\tpath"]
              and lines[1:] == [f"{kind}\tgiven/{n}/{path.name}"
                                for n, (kind, path) in enumerate(case["inputs"], 1)],
              "\n".join(lines[:4]))
        if done.returncode == 0:
            manifest = final_report.read_manifest(report)
            check("1 the report is of the case and the panel of the sample",
                  manifest["case"] == made.CASE and manifest["panel"] == "made_up_panel")
            check("1 its tables are built from the files that were handed in",
                  [(t["id"], t["status"]) for t in manifest["tables"]]
                  == [("events", "built"), ("repeats", "built"), ("later", "not run")])
            check("5 the references the run states are in the manifest, as they were handed over",
                  manifest.get("stated") == {"reference_t2t": REFERENCES[0],
                                             "reference_hg38": REFERENCES[1]},
                  str(manifest.get("stated")))
        versions = (task / "versions.yml").read_text() if (task / "versions.yml").is_file() else ""
        check("4 the versions of the builder, the check and the viewer",
              versions.startswith('"REPORT_CASE":\n')
              and re.search(r"^    build_report\.py: \d+\.\d+\.\d+$", versions, re.M) is not None
              and re.search(r"^    check_report\.py: \d+\.\d+\.\d+$", versions, re.M) is not None
              and f"    igv.js: {version}\n" in versions
              and re.search(r"^    jinja2: \S+$", versions, re.M) is not None, versions)
        check("5 nothing was written into the builder's folder", files_of(builder) == before,
              str(sorted(set(files_of(builder)) - set(before)))[:300])

        # ---- 6 ----------------------------------------------------------------
        bent = tmp / "bent_builder"
        shutil.copytree(builder, bent)
        pages = bent / "igv_pages.py"
        text = pages.read_text()
        check("6 (the test can bend the builder)", text.count("loadDefaultGenomes: false,") == 1)
        pages.write_text(text.replace("loadDefaultGenomes: false,", "loadDefaultGenomes: true,"))
        task = tmp / "task_bent"
        kinds = lay_out(task, case["inputs"], assets, bent)
        done = run_step(task, kinds)
        said = (task / f"{made.CASE}.report_check.txt").read_text() \
            if (task / f"{made.CASE}.report_check.txt").is_file() else ""
        check("6 a report that does not pass the check fails the step",
              done.returncode != 0, f"exit {done.returncode}")
        check("6 and the check says where",
              "FAIL  igv/events/E1.A.html: does not tell the viewer to ask no host" in said
              and "problem(s) in" in said, said[-400:])
        check("6 the step stops there: no versions are written",
              not (task / "versions.yml").exists())

        # ---- 7 ----------------------------------------------------------------
        made.write_tsv(tmp / "twice" / case["events"].name, made.EVENT_HEADER,
                       made.EVENTS + [made.EVENTS[0]])
        twice = [(k, tmp / "twice" / p.name if k == "events_table" else p) for k, p in case["inputs"]]
        task = tmp / "task_refused"
        kinds = lay_out(task, twice, assets, builder)
        done = run_step(task, kinds)
        check("7 a case the builder refuses fails the step",
              done.returncode != 0 and "have the same key 'E1'" in done.stderr, done.stderr[-300:])
        check("7 and no report is given out",
              not (task / made.CASE).exists()
              and not (task / f"{made.CASE}.report_check.txt").exists())

        # ---- 8 ----------------------------------------------------------------
        task = tmp / "task_none"
        kinds = lay_out(task, [], assets, builder)
        done = run_step(task, kinds)
        check("8 a case without any file gets a report", done.returncode == 0,
              (done.stdout + done.stderr)[-500:])
        if done.returncode == 0:
            manifest = final_report.read_manifest(task / made.CASE)
            check("8 whose tables all read 'not run', with the reason",
                  all(t["status"] == "not run" and t["reason"] for t in manifest["tables"])
                  and len(manifest["tables"]) == 3)
            check("8 and the inputs file holds its header only",
                  (task / "inputs.tsv").read_text() == "kind\tpath\n")

        # ---- 16 ---------------------------------------------------------------
        rules = []
        for name, text in (("made_rules_one", "name\tvalue\nfirst\t1\n"),
                           ("made_rules_two", "name\tvalue\nsecond\t2\n")):
            (tmp / "rules").mkdir(exist_ok=True)
            (tmp / "rules" / f"{name}.tsv").write_text(text)
            rules.append((name, tmp / "rules" / f"{name}.tsv"))
        task = tmp / "task_rules"
        kinds = lay_out(task, case["inputs"], assets, builder, rules)
        done = run_step(task, kinds, rule_names=[name for name, _path in rules])
        check("16 the step runs with the rules files of the pipeline", done.returncode == 0,
              (done.stdout + done.stderr)[-700:])
        with_rules = final_report.read_manifest(task / made.CASE) if done.returncode == 0 else {}
        plain = final_report.read_manifest(tmp / "task" / made.CASE)
        check("16 the builder was handed each with its name: the manifest says which it read",
              with_rules.get("rule_files") == {
                  name: {"file": path.name, "sha256": column_store.sha256_file(path)}
                  for name, path in rules}, str(with_rules.get("rule_files")))
        check("16 and they are part of what the build is named by",
              with_rules.get("build") and with_rules.get("build") != plain.get("build"),
              f"{with_rules.get('build')} {plain.get('build')}")
        said = (task / f"{made.CASE}.report_check.txt").read_text() \
            if (task / f"{made.CASE}.report_check.txt").is_file() else ""
        check("16 the check was handed the same files, and passes",
              said.startswith("check_report: passed: case CASE_ONE"), said[-300:])
        check("16 a report built without them says that it read none",
              plain.get("rule_files") == {}, str(plain.get("rule_files")))

        # ---- 18 ---------------------------------------------------------------
        # The state of the run: the step hands the builder what the workflow
        # says of every condition the inputs table names.
        stated = tmp / "assets_stated"
        shutil.copytree(assets, stated)
        lines = (stated / "report_inputs.tsv").read_text().splitlines()
        at = lines[0].split("\t").index("step") + 1
        rows = [line.split("\t") for line in lines]
        for row in rows:
            row.insert(at, "expected" if row is rows[0] else
                       "later_step and panel later_rules" if row[0] == "later_table" else "always")
        (stated / "report_inputs.tsv").write_text("".join("\t".join(row) + "\n" for row in rows))
        with open(stated / "report_texts.tsv", "a") as out:
            out.write("not_run_because\tits step did not run ({step}): {conditions}\n"
                      "condition_off\t{name} is off\ncondition_on\t{name} is on\n"
                      "condition_panel\tthe panel names no {name}\nnot_in_table\tNot in this table\n")
        state = ["panel:later_rules=yes", "parameter:later_step=off"]
        task = tmp / "task_state"
        kinds = lay_out(task, case["inputs"], stated, builder)
        done = run_step(task, kinds, run_state=state)
        check("18 the step runs with the state of the run", done.returncode == 0,
              (done.stdout + done.stderr)[-700:])
        told = final_report.read_manifest(task / made.CASE) if done.returncode == 0 else {}
        check("18 the builder was handed every item: the manifest holds the state",
              told.get("run_state") == state, str(told.get("run_state")))
        later = [t for t in told.get("tables", []) if t["id"] == "later"]
        check("18 a table whose step did not run says which step and which condition",
              len(later) == 1 and later[0]["status"] == "not run" and later[0]["reason"]
              == "its step did not run (MAKE_LATER): later_step is off (later_table)", str(later))
        said = (task / f"{made.CASE}.report_check.txt").read_text() \
            if (task / f"{made.CASE}.report_check.txt").is_file() else ""
        check("18 and the check passes", said.startswith("check_report: passed: case CASE_ONE"), said[-300:])
        task = tmp / "task_half"
        kinds = lay_out(task, case["inputs"], stated, builder)
        done = run_step(task, kinds, run_state=state[1:])
        check("18 a state that leaves out a condition stops the step",
              done.returncode != 0 and "the run does not state: panel:later_rules" in done.stderr,
              done.stderr[-300:])
        check("18 the step takes the state from the workflow, one item for each condition",
              "val(run_state)" in module
              and 'run_state.collect { state -> "--run-state ${state}" }.join(\' \')' in module)

        # ---- 9 ----------------------------------------------------------------
        gate = REPO / "bin" / "check_report_interactive.py"
        good = tmp / "task" / made.CASE
        done = subprocess.run([sys.executable, str(gate), "--case-report", str(good),
                               "--builder", str(builder), "--inputs", str(tmp / "task" / "inputs.tsv"),
                               "--assets", str(assets), "--vendor", str(VENDOR), "--case", made.CASE],
                              capture_output=True, text=True, cwd=tmp / "task")
        check("9 the gate of reports checks the folder of a case report",
              done.returncode == 0 and "check_report: passed" in done.stdout, done.stdout[-300:])
        done = subprocess.run([sys.executable, str(gate), "--case-report", str(good),
                               "--builder", str(builder), "--inputs", str(tmp / "task" / "inputs.tsv"),
                               "--assets", str(assets), "--vendor", str(VENDOR), "--case", "CASE_TWO"],
                              capture_output=True, text=True, cwd=tmp / "task")
        check("9 and hands every other argument to the check: a report of another case "
              "is exit 1", done.returncode == 1
              and "the report is of case CASE_ONE, not CASE_TWO" in done.stdout, done.stdout[-300:])
        done = subprocess.run([sys.executable, str(gate), "--case-report", str(good),
                               "--inputs", str(tmp / "task" / "inputs.tsv"),
                               "--assets", str(assets), "--vendor", str(VENDOR), "--case", made.CASE],
                              capture_output=True, text=True, cwd=tmp / "task")
        check("9 without --builder it takes the check from beside itself",
              done.returncode == 0 and "check_report: passed" in done.stdout, done.stdout[-300:])
        with_files = ["--case-report", str(tmp / "task_rules" / made.CASE), "--builder", str(builder),
                      "--inputs", str(tmp / "task_rules" / "inputs.tsv"), "--assets", str(assets),
                      "--vendor", str(VENDOR), "--case", made.CASE]
        (tmp / "rules" / "bent.tsv").write_text("name\tvalue\nfirst\t3\n")
        for label, handed, want in (
                ("with the rules files the report was built with: passes",
                 [f"{name}={path}" for name, path in rules], 0),
                ("with one of them changed since: exit 1",
                 [f"made_rules_one={tmp / 'rules' / 'bent.tsv'}", f"made_rules_two={rules[1][1]}"], 1),
                ("with one of them left out: exit 1", [f"made_rules_two={rules[1][1]}"], 1),
                ("with none: exit 1", [], 1)):
            done = subprocess.run([sys.executable, str(gate)] + with_files
                                  + [part for item in handed for part in ("--rule-file", item)],
                                  capture_output=True, text=True, cwd=tmp / "task_rules")
            check(f"9 the gate hands the rules files to the check; {label}",
                  done.returncode == want and (want == 0 or "rules file" in done.stdout),
                  f"exit {done.returncode} {done.stdout[-300:]}")
        done = subprocess.run([sys.executable, str(gate), "--case-report", str(good),
                               "--builder", str(tmp / "run")], capture_output=True, text=True)
        check("9 a builder folder without the check is exit 2",
              done.returncode == 2 and "no check_report.py" in done.stderr)
        done = subprocess.run([sys.executable, str(gate), str(tmp / "not_there")],
                              capture_output=True, text=True)
        check("9 without --case-report the gate reads its arguments as before",
              done.returncode == 2 and "no such path" in done.stderr, done.stderr[-200:])

    # ---- 10 -------------------------------------------------------------------
    script = module.split("    script:\n", 1)[1].split("    stub:\n", 1)[0]
    order = [script.find(part) for part in ("--outdir  built_here/${meta.id}",
                                            "mv built_here/${meta.id} ${meta.id}",
                                            "check_report_interactive.py \\\\\n        --case-report ${meta.id}",
                                            "END_VERSIONS")]
    check("10 the module builds, then moves, then checks, then writes its versions",
          -1 not in order and order == sorted(order), str(order))
    check("10 each file of the case is staged in a folder of its own",
          "tuple val(meta), val(kinds), path(files, stageAs: 'given/?/*'),\n" in module)
    check("10 the builder writes no compiled files into its folder",
          "export PYTHONDONTWRITEBYTECODE=1" in script)
    check("10 the references of the run are read from its parameters and handed to the builder",
          "def t2t_label  = params.reference_label_t2t  ?: 'reference not stated'" in script
          and "def hg38_label = params.reference_label_hg38 ?: 'reference not stated'" in script
          and '--state   "reference_t2t=${t2t_label}"' in script
          and '--state   "reference_hg38=${hg38_label}"' in script)
    check("10 the step fails when the check fails", "set -euo pipefail" in script)
    check("10 the outputs: the folder, what the check said, the versions",
          'tuple val(meta), path("${meta.id}"),                  emit: report' in module
          and 'tuple val(meta), path("${meta.id}.report_check.txt"), emit: check' in module
          and 'path "versions.yml",                                  emit: versions\n' in module)
    # The report shows the table of versions, which is written once every step
    # that sends to the topic has ended: the step would wait for itself.
    check("10 the step sends its versions to no topic", "topic:" not in module)
    stub = module.split("    stub:\n", 1)[1]
    check("10 the stub gives out the same outputs and builds nothing",
          "touch ${meta.id}/index.html" in stub and "${meta.id}.report_check.txt" in stub
          and "versions.yml" in stub and "build_report.py" not in stub)

    # ---- 11-13 ----------------------------------------------------------------
    workflow = (REPO / "workflows" / "al_awgs.nf").read_text()
    found = re.search(r"def report_kinds = \[\n(.*?)\n        \]", workflow, re.S)
    check("11 the workflow has one map of kinds", found is not None)
    handed = re.findall(r"^\s+([a-z][a-z0-9_]*)\s*:", found.group(1), re.M) if found else []
    cfg = report_config.ReportConfig(REPO / "assets")
    check("11 every kind handed to the step is a kind of assets/report_inputs.tsv",
          handed and all(kind in cfg.inputs for kind in handed) and len(set(handed)) == len(handed),
          str([k for k in handed if k not in cfg.inputs]))
    read = set()
    for table in cfg.tables:
        read.update(table["kinds"])
        read.update(report_config.page_kinds(table["pages"]))
    # the row a choice starts on, the pictures of rows, what the outside
    # services said of the rows, the records the changes are read from
    for form in cfg.forms.values():
        read.update(link["kind"] for link in (form["choice"], form["pictures"], form["blocks"])
                    if link)
        # the files the copy state under each row of a choice is worked out from
        read.update((form["copy_state_files"] or {}).values())
        read.update([form["changes_of"]["kind"]] if form["changes_of"] else [])
        read.update([form["facts_from"]["kind"]] if form["facts_from"] else [])
    # the pages of tools a tab shows whole
    for view in cfg.page_views:
        read.update(page["kind"] for page in view["pages"])
    # the files that say what a tool was given
    read.update(note["kind"] for note in input_notes.read(cfg))
    # the files the drawings are made from
    read.update((drawings.SITES, drawings.BINS, drawings.KARYOTYPES, drawings.TWO_READ, drawings.FINE))
    # the records of the run and of the panel, handed to every case, and the
    # tables of the step that reads the published files
    each = re.findall(r"forEachCase\([^\n]*?'([a-z_]+)'", workflow) \
        + re.findall(r"byCaseName\([^\n]*?'([a-z_]+)', '\.\1\.tsv'\)", workflow) \
        + re.findall(r"tuple\(id, '([a-z_]+)', table\)", workflow)
    check("12 a kind is handed over once", len(set(handed + each)) == len(handed + each), str(sorted(handed + each)))
    handed = handed + each
    check("12 every kind a table of the report reads is handed to the step",
          read - set(handed) == NOT_YET, str(sorted(read - set(handed))))
    check("12 and nothing is handed over that no table reads",
          set(handed) <= read, str(sorted(set(handed) - read)))
    for tab, switch in sorted(OWN_SWITCH.items()):
        kinds = sorted({kind for table in cfg.tables if table["tab"] == tab for kind in table["kinds"]})
        without = [kind for kind in kinds
                   if ("parameter", switch, True) not in cfg.inputs[kind]["conditions"]]
        check(f"12 the tab {tab} follows its own switch: every file its tables read is expected "
              f"only while {switch} is on", bool(kinds) and not without, str(without or kinds))
        check(f"12 and {switch} is a parameter of the pipeline",
              re.search(rf"^\s+{switch}\s+= (true|false)$", (REPO / "nextflow.config").read_text(), re.M)
              is not None)
    block = workflow.split("case_report_v1", 1)[1].split("// 5. Report.", 1)[0] \
        if "case_report_v1" in workflow else ""
    check("13 the files of a sample are sorted by kind and name before they reach the step",
          "pairs.sort { a, b -> a[0] <=> b[0] ?: a[1].name <=> b[1].name }" in block)
    check("13 a sample without files still reaches the step",
          ".join(ch_report_files.groupTuple(by: 0), by: 0, remainder: true)" in block
          and "? [row[2], row[3]].transpose() : []" in block)
    check("13 only a sample whose panel block says case_report",
          ".filter { _id, meta -> hasCaseReport(meta) }" in block
          and "def hasCaseReport(meta) {\n    return !params.skip_case_report && "
              "params.panels[meta.panel]?.case_report\n}" in workflow
          and "if (!params.skip_case_report && !params.skip_t2t_track && !params.skip_hg38_track)"
          in block)
    check("13 the builder, the asset tables and the files of other projects are inputs",
          'file("${projectDir}/bin/report_builder", checkIfExists: true)' in block
          and "            report_asset_tables,\n" in block
          and 'file("${projectDir}/assets/report_${name}.tsv", checkIfExists: true)' in workflow
          and 'file("${projectDir}/assets/vendor", checkIfExists: true)' in block)
    names = re.search(r"\[((?:'[a-z_]+',?\s*)+)\]\.collect \{ name ->", workflow)
    listed = re.findall(r"'([a-z_]+)'", names.group(1)) if names else []
    check("13 every asset table the builder reads is handed in",
          sorted(listed) == sorted(p.name[len("report_"):-len(".tsv")]
                                   for p in (REPO / "assets").glob("report_*.tsv")), str(listed))
    track = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
    check("13 the junction table handed over is the one that is published",
          "published_junctions = ch_published_junctions" in track
          and ".mix(JUNCTION_CARRIERS.out.annotated)" in track
          and "T2T_TRACK.out.published_junctions" in block)

    # ---- 17 -------------------------------------------------------------------
    check("17 each rules file is staged in a folder of its own, beside its name",
          "          val(rule_names), path(rules, stageAs: 'rule_files/?/*'),\n" in module)
    check("17 the step hands each to the builder and to the check, with its name",
          'rule_files+=(--rule-file "\\$name=\\$given")' in script
          and script.count('"\\${rule_files[@]}" \\\\\n') == 2
          and script.find('"\\${rule_files[@]}"') < script.find("mv built_here/")
          < script.rfind('"\\${rule_files[@]}"'))
    check("17 the scripts the builder works the columns out with are named in the task",
          all(re.search(rf"(?<=\s){re.escape(name)}(?=\s)", script)
              for name in follow_columns.SCRIPTS) and "follow_columns.py" in script)
    function = workflow.split("def reportRuleFiles(meta) {\n", 1)[1].split("\n}\n", 1)[0] \
        if "def reportRuleFiles(meta) {\n" in workflow else ""
    check("17 the workflow has one function for the rules files of a sample", bool(function))
    keys = re.search(r"def report_interval_keys = \[([^\]]*)\]", function)
    interval_keys = re.findall(r"'([A-Za-z0-9_]+)'", keys.group(1)) if keys else []
    named = set(re.findall(r"^\s+([a-z0-9_]+)\s*:\s*params\.\1,?$", function, re.M))
    from_panel = re.search(r"\(\[((?:'[a-z0-9_]+',?\s*)+)\] \+ report_interval_keys\)", function)
    named.update(re.findall(r"'([a-z_]+)'", from_panel.group(1)) if from_panel else [])
    drawn = {file for files in drawings.REFERENCES.values() for file in files.values()}
    named.update(re.findall(r"'([a-z0-9_]+)'", from_panel.group(1)) if from_panel else [])
    check("17 it hands over the rules files every table with such columns and the drawings need",
          named == set(follow_columns.RULE_FILES) | {build_report.GENE_MODEL, build_report.partly_covered.KEY} | drawn - set(interval_keys), str(sorted(named)))
    check("17 and the table of the single-gene lesions, where the run has one",
          re.search(r"def lesions = panelTable\(meta\.panel, 'lesion_targets', params\.al_lesion_targets\)\s+"
                    r"if \(lesions\) \{\s+named\['" + build_report.LESIONS + r"'\] = lesions", function) is not None)
    wanted = {form["copy_state"]["label"]["intervals"] for form in cfg.forms.values()
              if form["copy_state"] and form["copy_state"]["label"]}
    check("17 and the files of intervals the forms of the report name, no other",
          set(interval_keys) == wanted and len(interval_keys) == len(wanted),
          f"{interval_keys} for {sorted(wanted)}")
    check("17 a key the panel block does not name is left out, a file that is named has to be there",
          "if (panel[key]) {" in function
          and "file(named[name], checkIfExists: true)" in function
          and "named.keySet().sort()" in function)
    check("17 the rules files go with the sample to the step",
          "def rules = reportRuleFiles(row[1])" in block
          and "rules.collect { rule -> rule[0] }, rules.collect { rule -> rule[1] }," in block)
    check("18 the workflow reads the conditions from the inputs table and hands the step their state",
          "def reportConditionNames() {\n" in workflow and "assets/report_inputs.tsv" in workflow
          and ".indexOf('expected')" in workflow and "def reportRunState(meta, names) {\n" in workflow
          and "def report_condition_names = reportConditionNames()" in workflow
          and "reportRunState(row[1], report_condition_names)," in block)
    check("18 and the tables the panel of the sample has as its own, with the shared table each stands for",
          "def own = reportTablesOfPanel(row[1])" in block
          and "own.collect { pair -> pair[0] }, own.collect { pair -> pair[1] })" in block
          and "val(own_names), path(own, stageAs: 'panel_tables/?/*')" in module
          and "panelTablesCommand(own_names)" in module)
    config = (REPO / "nextflow.config").read_text() + (REPO / "conf" / "panels.config").read_text()
    check("17 each name is a parameter of the run or a key of a panel block",
          all(re.search(rf"^\s+{re.escape(name)}\s*=", config, re.M)
              for name in sorted(named) + interval_keys), str(sorted(named) + interval_keys))

    # ---- 14, 15 ---------------------------------------------------------------
    panels = (REPO / "conf" / "panels.config").read_text()
    check("14 the panels of the present say case_report, the legacy panels do not",
          len(re.findall(r"^\s*case_report\s*=\s*true\s*$", panels, re.M)) == len(panel_blocks.present()) >= 1
          and panel_blocks.legacy())
    utils = (REPO / "subworkflows" / "local" / "utils.nf").read_text()
    check("14 the key is read as a switch, not as a file",
          "'case_report'" in utils.split("def notFiles", 1)[1].split("]", 1)[0])
    config = (REPO / "nextflow.config").read_text()
    check("14 the parameter that switches the step off is declared, and off",
          re.search(r"^\s*skip_case_report\s*=\s*false\s*$", config, re.M) is not None)
    modules = (REPO / "conf" / "modules.config").read_text()
    entry = modules.split("withName: REPORT_CASE {", 1)[1].split("}\n", 2)
    entry = "}\n".join(entry[:2]) if len(entry) > 1 else ""
    check("15 the report is published under report/, and written over on a resumed run",
          'path: { "${params.outdir}/report" }' in entry and "overwrite: true" in entry
          and "fn == 'versions.yml' ? null : fn" in entry, entry[:300])
    for kind, path in (("case_report", "report/{id}/"),
                       ("case_report_check", "report/{id}.report_check.txt")):
        row = cfg.inputs.get(kind, {})
        check(f"15 the inputs table lists {kind}",
              row.get("path") == path and row.get("step") == "REPORT_CASE", str(row)[:200])

    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
