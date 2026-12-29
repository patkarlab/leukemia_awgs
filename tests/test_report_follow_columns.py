#!/usr/bin/env python3
"""
test_report_follow_columns.py

Tests the columns of a table of the report that follow the row chosen in
another table: the copy state under every hypothesis of the copy number fit
at the rows of a table (bin/report_builder/follow_columns.py; the rules
copy_state_files and copy_state of assets/report_forms.tsv).

It works on the constructed example the repository carries
(tests/constructed_case/constructed_case.zip): a case that no patient ever
was, with the files of its copy number section, the rules files of the
pipeline its report was built with, and its asset tables. Every table of
the example that has such columns is tested; none is named here.

The rules
---------
  1. the two rules of the asset tables             read as they are stated
  2. a rule that cannot be read                    refused, each with what
                                                   is wrong
The builder
-----------
  3. the example                                   the manifest says which
                                                   table the columns follow,
                                                   the row the pipeline
                                                   selected, and a file per
                                                   column for every row
  4. the row the pipeline selected                 the columns of the table
                                                   as the pipeline wrote it
  5. any other row                                 what the script of the
                                                   pipeline writes when that
                                                   row is the selected one,
                                                   cell for cell
  6. a source without the columns                  gains them, and the same
                                                   files for every row
  7. a source one cell of which differs, or that   the build stops and says
     holds some of the columns only                which
  8. a rules file that was not handed over, a      the build stops and says
     part the pipeline does not have, the scripts  which
     of the pipeline not found
  9. a case without a copy number result           the pipeline's words for
                                                   that in every row; nothing
                                                   follows
The check of a built report
---------------------------
 10. the report as built                           passes, and counts the
                                                   columns it worked out again
 11. one cell of the columns of another row bent   fails, and says where
 12. a rules file changed since, or left out       fails
The store
---------
 13. the columns of a chosen row                   a folder of their own, the
                                                   row named in each file; a
                                                   file read for another row
                                                   is refused
The final report without a browser
----------------------------------
 14. no row chosen in the selection                the columns of the row the
                                                   report starts on
 15. another row chosen                            its columns; no cell is
                                                   said to have changed when
                                                   the saved cells are of that
                                                   row, each one when they are
                                                   of another
 16. a chosen row the report holds no file for     read as the row the report
                                                   starts on
"""

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
VENDOR = REPO / "assets" / "vendor"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
TOP = "constructed_case"
sys.path.insert(0, str(BUILDER))
sys.path.insert(0, str(REPO / "bin"))
import build_report  # noqa: E402
import column_store  # noqa: E402
import copy_number_tables  # noqa: E402
import copy_state  # noqa: E402
import final_report  # noqa: E402
import follow_columns  # noqa: E402
import region_copies  # noqa: E402
import report_config  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def read_inputs(path):
    """[(kind, path)] of an inputs file."""
    lines = [ln.split("\t") for ln in Path(path).read_text().splitlines()[1:] if ln]
    return [(kind, file) for kind, file in lines]


def write_inputs(path, pairs):
    Path(path).write_text("kind\tpath\n" + "".join(f"{k}\t{p}\n" for k, p in pairs))


def rule_arguments(rules):
    return [part for name, path in sorted(rules.items()) for part in ("--rule-file", f"{name}={path}")]


def source_of(path):
    """(the notes, the names, the rows) of a table as the pipeline wrote it."""
    notes, lines = [], []
    with column_store.open_text(path) as fh:
        text = fh.read()
    for line in text.splitlines():
        (notes if line.startswith("#") else lines).append(line)
    names = lines[0].split("\t")
    return notes, names, [dict(zip(names, ln.split("\t"))) for ln in lines[1:]]


def write_source(path, notes, names, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("".join(f"{n}\n" for n in notes) + "\t".join(names) + "\n"
                          + "".join("\t".join(r[n] for n in names) + "\n" for r in rows))


def main():
    check("(the constructed example is in the repository)", ZIP.is_file(), str(ZIP))
    if FAILURES:
        return stop()
    with tempfile.TemporaryDirectory(prefix="report_follow_columns_") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ZIP) as zf:
            bad = [n for n in zf.namelist() if not n.startswith(TOP + "/") or ".." in n.split("/")]
            if bad:
                raise SystemExit(f"test_report_follow_columns: the zip holds a name outside {TOP}/: {bad[0]}")
            zf.extractall(tmp)
        case = tmp / TOP
        made = final_report.read_manifest(case / "report")
        name, panel = made["case"], made["panel"]
        rules = {n: f"rules/{read['file']}" for n, read in (made.get("rule_files") or {}).items()}
        cfg = report_config.ReportConfig(case / "assets")
        tables = [t["id"] for t in cfg.tables if cfg.form_of(t["id"])["copy_state"]]
        check("(the example has a table whose columns follow a choice, and the rules files of the pipeline)",
              bool(tables) and set(follow_columns.RULE_FILES) <= set(rules), f"{tables} {sorted(rules)}")
        if FAILURES:
            return stop()

        def run_builder(out, inputs="inputs.tsv", assets="assets", handed=None, builder=BUILDER, env=None):
            return subprocess.run(
                [sys.executable, str(builder / "build_report.py"), "--case", name, "--panel", panel,
                 "--inputs", inputs, "--assets", assets, "--vendor", str(VENDOR), "--outdir", out]
                + rule_arguments(rules if handed is None else handed),
                cwd=case, capture_output=True, text=True, env=env)

        def run_check(report, inputs="inputs.tsv", assets="assets", handed=None):
            return subprocess.run(
                [sys.executable, str(REPO / "bin" / "check_report_interactive.py"), "--case-report", report,
                 "--inputs", inputs, "--assets", assets, "--vendor", str(VENDOR), "--case", name]
                + rule_arguments(rules if handed is None else handed),
                cwd=case, capture_output=True, text=True)

        # ---- 1 ----------------------------------------------------------------
        for tid in tables:
            rule = cfg.form_of(tid)["copy_state"]
            of = cfg.form_of(rule["table"])
            check(f"1 {tid}: the rule names the table whose chosen row its columns follow, the parts, and "
                  f"how the interval of a row is found",
                  set(rule) == {"table", "parts", "label", "position", "measured", "after"}
                  and bool(rule["parts"]) and bool(rule["label"]) != bool(rule["position"])
                  and bool(rule["measured"]) == ("mean_copies" in rule["parts"]), str(rule))
            check(f"1 {tid}: that table has a choice and names the files the copy state is read from",
                  bool(of["choice"]) and sorted(of["copy_state_files"]) == sorted(follow_columns.ROLES)
                  and all(kind in cfg.inputs for kind in of["copy_state_files"].values()),
                  str(of["copy_state_files"]))
            check(f"1 {tid}: the rules files it needs are those of the copy state step, and its file of "
                  f"intervals where a row is found by its label",
                  follow_columns.needed_files(rule) == list(follow_columns.RULE_FILES)
                  + ([rule["label"]["intervals"]] if rule["label"] else []))

        # ---- 2 ----------------------------------------------------------------
        forms = (case / "assets" / "report_forms.tsv").read_text().splitlines()
        state_at = next(n for n, ln in enumerate(forms) if ln.split("\t")[1:2] == ["copy_state"])
        files_at = next(n for n, ln in enumerate(forms) if ln.split("\t")[1:2] == ["copy_state_files"])
        dependent, chosen_table = forms[state_at].split("\t")[0], forms[files_at].split("\t")[0]
        stated = cfg.form_of(dependent)["copy_state"]
        events = next((t["id"] for t in cfg.tables if cfg.form_of(t["id"])["shape"] == "events"), None)
        found_by = (f"label {stated['label']['column']} in {stated['label']['intervals']}" if stated["label"]
                    else f"position {stated['position']['chrom']} {stated['position']['pos']}")
        column = (stated["label"] or stated["position"]).get("column") or stated["position"]["chrom"]
        kinds = cfg.form_of(chosen_table)["copy_state_files"]

        def refused(at, value, table=None, add=False):
            fields = forms[at].split("\t")
            fields[2] = value
            if table:
                fields[0] = table
            lines = list(forms)
            if add:
                lines.append("\t".join(fields))
            else:
                lines[at] = "\t".join(fields)
            bent = tmp / "bent_assets"
            if bent.exists():
                shutil.rmtree(bent)
            shutil.copytree(case / "assets", bent)
            (bent / "report_forms.tsv").write_text("\n".join(lines) + "\n")
            try:
                report_config.ReportConfig(bent)
            except report_config.ConfigError as exc:
                return str(exc)
            return ""

        how = "copy_state is TABLE; parts PART,PART; label COLUMN in FILE or position COLUMN COLUMN"
        for label, value, want in (
                ("neither a label nor a position", f"{chosen_table}; parts state", how),
                ("a label and a position", f"{chosen_table}; parts state; label {column} in made_up; "
                                           f"position {column} {column}", how),
                ("no parts", f"{chosen_table}; {found_by}", how),
                ("no table", f"parts state; {found_by}", how),
                ("a measured level without the part that reads it",
                 f"{chosen_table}; parts state; {found_by}; measured {column} {column}", how),
                ("that part without a measured level", f"{chosen_table}; parts state,mean_copies; {found_by}",
                 how),
                ("a word that is no part of the rule", f"{chosen_table}; parts state; {found_by}; sideways {column}",
                 f"(not read: 'sideways {column}')"),
                ("a table that names no files of the copy state", f"{dependent}; parts state; {found_by}",
                 f"copy_state {dependent}: on a table read from files, and {dependent} is a table with the "
                 f"rule copy_state_files")):
            said = refused(state_at, value)
            check(f"2 copy_state with {label} is refused, and said", want in said, said[-200:])
        if events:
            said = refused(state_at, forms[state_at].split("\t")[2], table=events, add=True)
            check("2 copy_state on a table that is not shown as a grid is refused",
                  "copy_state stands on a table shown as a grid" in said, said[-200:])
        roles = "; ".join(f"{role} {kinds[role]}" for role in follow_columns.ROLES)
        some = "; ".join(f"{role} {kinds[role]}" for role in follow_columns.ROLES[:2])
        for label, value, want in (
                ("a role left out", some, "copy_state_files stands on a table with a rule choice and names "
                                          "the kinds of"),
                ("a role that is none", roles.replace(follow_columns.ROLES[0] + " ", "sideways ", 1),
                 "copy_state_files is "),
                ("a kind that is none", roles.replace(kinds[follow_columns.ROLES[0]], "made_up_kind", 1),
                 "each a kind of report_inputs.tsv"),
                ("a role named twice", roles + f"; {follow_columns.ROLES[0]} {kinds[follow_columns.ROLES[0]]}",
                 "copy_state_files is ")):
            said = refused(files_at, value)
            check(f"2 copy_state_files with {label} is refused, and said", want in said, said[-200:])
        said = refused(files_at, roles, table=dependent)
        check("2 copy_state_files on a table without a choice is refused", "copy_state" in said, said[-200:])

        # ---- 3, 4 -------------------------------------------------------------
        done = run_builder("built_a")
        check("3 the example is built", done.returncode == 0, (done.stdout + done.stderr)[-500:])
        if done.returncode != 0:
            return stop()
        manifest = final_report.read_manifest(case / "built_a")
        by_id = {t["id"]: t for t in manifest["tables"]}
        inputs = {}
        for kind, path in read_inputs(case / "inputs.tsv"):
            inputs.setdefault(kind, []).append(case / path)

        def cells_at(report, tid, key):
            entry = final_report.read_manifest(report)
            entry = next(t for t in entry["tables"] if t["id"] == tid)
            rule = entry["following"]
            same = key == rule["start"]
            files = entry["files"] if same else rule["files"][key]
            return column_store.read_columns(
                report / "data", tid, {n: files[n] for n in rule["columns"]}, entry["rows"],
                rule["columns"], None if same else {n: key for n in rule["columns"]})

        facts = {}
        for tid in tables:
            entry, rule = by_id[tid], cfg.form_of(tid)["copy_state"]
            of = rule["table"]
            choice = cfg.form_of(of)["choice"]
            keys = column_store.read_columns(case / "built_a" / "data", of, by_id[of]["files"],
                                             by_id[of]["rows"], [choice["column"]])[choice["column"]]
            selected = copy_number_tables.read_table(inputs[choice["kind"]][0])[0][choice["kind_column"]]
            follows = entry.get("following") or {}
            cols = copy_state.Columns(case / rules["copy_state_columns"])
            names = [cols.name(h) for h in cols.handles(tuple(p for p in copy_state.PARTS if p in rule["parts"]))]
            every = names + (list(region_copies.COLUMNS) if cfg.form_of(tid)["copies_here"] else [])
            facts[tid] = {"keys": keys, "start": selected, "names": names, "all": every, "cols": cols,
                          "source": inputs[entry["kinds"][0]][0] if entry.get("kinds") else None}
            check(f"3 {tid}: the manifest names the table its columns follow, the columns, and the row the "
                  f"pipeline selected",
                  follows.get("table") == of and follows.get("columns") == every
                  and follows.get("start") == selected and selected in keys,
                  f"{follows.get('table')} {follows.get('start')} for {of} {selected}")
            check(f"3 {tid}: it holds a file per column for every row that can be chosen, in the order of "
                  f"that table", list(follows.get("files") or {}) == keys
                  and all(sorted(follows["files"][k]) == sorted(every) for k in keys), str(list(follows.get("files") or {})))
            check(f"3 {tid}: the files of the row the pipeline selected are the table's own",
                  follows["files"][selected] == {n: entry["files"][n] for n in every})
            placed = True
            for at, key in enumerate(keys, 1):
                for column, file in follows["files"][key].items():
                    _id, _columns, named = column_store.read_file_key(case / "built_a" / "data" / file)
                    placed = placed and (named is None and "/at_" not in file if key == selected
                                         else named == key and file.startswith(f"{tid}/at_{at:02d}/"))
            check(f"3 {tid}: the files of any other row stand in a folder of that row and name it", placed)
            check(f"3 {tid}: the rules files the builder read are in the manifest, with their checksums",
                  manifest.get("rule_files") == {
                      n: {"file": Path(p).name, "sha256": column_store.sha256_file(case / p)}
                      for n, p in rules.items()}, str(manifest.get("rule_files"))[:200])

        if not all(by_id[tid].get("kinds") for tid in tables):
            check("(every such table of the example is read from one file)", False)
            return stop()
        for tid in tables:
            _notes, source_names, source_rows = source_of(facts[tid]["source"])
            held = cells_at(case / "built_a", tid, facts[tid]["start"])
            # A table of the pipeline holds the columns for the hypothesis
            # the pipeline selected, or it holds none of them: then the
            # builder adds them, and 5 holds them to the script for every
            # row, the selected one too.
            facts[tid]["in_source"] = any(n in source_names for n in facts[tid]["names"])
            if facts[tid]["in_source"]:
                check(f"4 {tid}: for the row the pipeline selected, the columns are those of the table as "
                      f"the pipeline wrote it", all(n in source_names for n in facts[tid]["names"])
                      and all(held[n] == [r[n] for r in source_rows] for n in facts[tid]["names"]))
            else:
                check(f"4 {tid}: the table of the pipeline holds none of the columns; the report holds "
                      f"them all, one cell per row",
                      all(len(held[n]) == len(source_rows) for n in facts[tid]["names"]))
        check("4 (the example has a table that holds the columns and one the builder adds them to)",
              {facts[tid]["in_source"] for tid in tables} == {True, False})

        check("4 (one of them says the copies of its regions beside the columns)", any(f["all"] != f["names"] for f in facts.values()))

        # ---- 5 ----------------------------------------------------------------
        for tid in tables:
            rule = cfg.form_of(tid)["copy_state"]
            of = cfg.form_of(rule["table"])
            choice, roles_of = of["choice"], of["copy_state_files"]
            notes, source_names, source_rows = source_of(facts[tid]["source"])
            without = [n for n in source_names if n not in facts[tid]["names"]]
            # The table without the columns, as plain text whatever the source
            # is: the script of the pipeline reads it, and so does the builder.
            name_of = facts[tid]["source"].name
            bare = tmp / "bare" / tid / (name_of[:-3] if name_of.endswith(".gz") else name_of)
            write_source(bare, notes, without, source_rows)
            facts[tid]["bare"] = bare
            wording = dict((n, text) for _order, n, text in of["texts"].get("label", []))
            chose = wording[build_report.CHOSEN_IN_REPORT].replace("{start}", facts[tid]["start"])
            differ, same = [], 0
            for key in facts[tid]["keys"]:
                if key == facts[tid]["start"] and facts[tid]["in_source"]:
                    continue
                state = tmp / "as_selected" / tid / key
                state.mkdir(parents=True)

                def of_key(kind):
                    return next(p for p in inputs[kind]
                                if build_report.source_label(cfg, kind, name, p.name) == key)

                segments = copy_number_tables.read_table(of_key(roles_of["segments"]))
                copy_number_tables.write_table(
                    state / f"{name}.cn_selected.segments.tsv", ["hypothesis"] + list(segments[0]),
                    [dict(row, hypothesis=key) for row in segments])
                shutil.copyfile(of_key(roles_of["karyotype"]), state / f"{name}.cn_selected.karyotype.json")
                record = dict(copy_number_tables.read_table(inputs[choice["kind"]][0])[0])
                if key != facts[tid]["start"]:
                    record[choice["kind_column"]] = key
                    record["selected_by"] = chose
                copy_number_tables.write_table(state / f"{name}.cn_selected.tsv", list(record), [record])
                command = [sys.executable, str(REPO / "bin" / "copy_state.py"), "--sample", name,
                           "--table", str(bare), "--out", str(state / "completed.tsv"),
                           "--state-files", str(state / f"{name}.cn_selected.tsv"),
                           str(state / f"{name}.cn_selected.segments.tsv"),
                           str(state / f"{name}.cn_selected.karyotype.json"),
                           str(inputs[roles_of["bins"]][0]),
                           "--columns", str(case / rules["copy_state_columns"]),
                           "--rules", str(case / rules["copy_number_rules"]),
                           "--sex-complement", str(case / rules["karyotype_sex_complement"]),
                           "--parts", ",".join(rule["parts"])]
                if rule["label"]:
                    command += ["--label-column", rule["label"]["column"],
                                "--intervals", str(case / rules[rule["label"]["intervals"]])]
                else:
                    command += ["--chrom-column", rule["position"]["chrom"],
                                "--pos-column", rule["position"]["pos"]]
                if rule["measured"]:
                    command += ["--measured-log2-column", rule["measured"]["log2"],
                                "--measured-expected-column", rule["measured"]["expected"]]
                ran = subprocess.run(command, capture_output=True, text=True)
                if ran.returncode != 0:
                    differ.append((key, ran.stderr[-200:]))
                    continue
                written = copy_number_tables.read_table(state / "completed.tsv")
                held = cells_at(case / "built_a", tid, key)
                wrong = [n for n in facts[tid]["names"] if held[n] != [r[n] for r in written]]
                if wrong:
                    differ.append((key, wrong))
                same += held != cells_at(case / "built_a", tid, facts[tid]["start"])
            check(f"5 {tid}: for every "
                  + ("other row" if facts[tid]["in_source"] else "row, the selected one too")
                  + ", the columns are what the script of the pipeline writes "
                  f"when that row is the selected one, cell for cell",
                  not differ and len(facts[tid]["keys"]) > 1, str(differ)[:400])
            check(f"5 {tid}: (and the rows of the example do not all read the same)", same > 0)

        # ---- 6 ----------------------------------------------------------------
        sources = {str(facts[tid]["source"].relative_to(case)): str(facts[tid]["bare"]) for tid in tables}
        write_inputs(case / "inputs_bare.tsv",
                     [(k, sources.get(p, p)) for k, p in read_inputs(case / "inputs.tsv")])
        done = run_builder("built_b", inputs="inputs_bare.tsv")
        check("6 a case whose tables do not hold the columns is built", done.returncode == 0,
              (done.stdout + done.stderr)[-500:])
        if done.returncode == 0:
            gained = final_report.read_manifest(case / "built_b")
            for tid in tables:
                entry = next(t for t in gained["tables"] if t["id"] == tid)
                rule = cfg.form_of(tid)["copy_state"]
                names = facts[tid]["names"]
                _notes, bare_names, _rows = source_of(facts[tid]["bare"])
                at = bare_names.index(rule["after"]) + 1 if rule["after"] else len(bare_names)
                listed = [c for c in entry["columns"] if c in names or c in bare_names]
                check(f"6 {tid}: the table gains the columns, where the rule places them",
                      listed == bare_names[:at] + names + bare_names[at:], str(listed[at - 1:at + 3]))
                check(f"6 {tid}: and they read, for every row that can be chosen, as in the report built "
                      f"from the table of the pipeline",
                      all(cells_at(case / "built_b", tid, key) == cells_at(case / "built_a", tid, key)
                          for key in facts[tid]["keys"]))
            said = run_check("built_b", inputs="inputs_bare.tsv")
            check("6 the check of that report passes", said.returncode == 0
                  and said.stdout.startswith("check_report: passed"), (said.stdout + said.stderr)[-400:])

        # ---- 7 ----------------------------------------------------------------
        tid = next(t for t in tables if facts[t]["in_source"])
        notes, source_names, source_rows = source_of(facts[tid]["source"])
        first = facts[tid]["names"][0]
        bent_rows = [dict(r) for r in source_rows]
        bent_rows[0][first] = bent_rows[0][first] + " and more"
        write_source(tmp / "bent" / facts[tid]["source"].name, notes, source_names, bent_rows)
        swap = {str(facts[tid]["source"].relative_to(case)): str(tmp / "bent" / facts[tid]["source"].name)}
        write_inputs(case / "inputs_bent.tsv", [(k, swap.get(p, p)) for k, p in read_inputs(case / "inputs.tsv")])
        done = run_builder("built_c", inputs="inputs_bent.tsv")
        check("7 a table one cell of which is not what the builder works out stops the build",
              done.returncode != 0 and not (case / "built_c" / "index.html").exists()
              and f"table {tid}: column {first}, worked out for" in done.stderr
              and "is not the column of the source" in done.stderr, done.stderr[-400:])
        some = [n for n in source_names if n != first]
        write_source(tmp / "some" / facts[tid]["source"].name, notes, some, source_rows)
        swap = {str(facts[tid]["source"].relative_to(case)): str(tmp / "some" / facts[tid]["source"].name)}
        write_inputs(case / "inputs_some.tsv", [(k, swap.get(p, p)) for k, p in read_inputs(case / "inputs.tsv")])
        done = run_builder("built_d", inputs="inputs_some.tsv")
        check("7 a table that holds some of the columns only stops the build",
              done.returncode != 0 and f"table {tid}: its source holds" in done.stderr
              and "and not the other columns of the copy state" in done.stderr, done.stderr[-400:])

        # ---- 8 ----------------------------------------------------------------
        for left_out in follow_columns.needed_files(cfg.form_of(tid)["copy_state"]):
            done = run_builder(f"built_e_{left_out}", handed={n: p for n, p in rules.items() if n != left_out})
            check(f"8 without the rules file {left_out} the build stops and names it",
                  done.returncode != 0 and f"the rules file {left_out} was not handed over (--rule-file)"
                  in done.stderr, done.stderr[-300:])
        said = refused(state_at, forms[state_at].split("\t")[2].replace("parts ", "parts sideways,", 1))
        check("8 (a part the pipeline does not have is not what the asset tables check)", said == "", said[-200:])
        done = run_builder("built_f", assets=str(tmp / "bent_assets"))
        check("8 a part the pipeline does not have stops the build, with the parts there are",
              done.returncode != 0 and "copy_state: no part sideways (parts: " in done.stderr,
              done.stderr[-300:])
        alone = tmp / "alone" / "report_builder"
        shutil.copytree(BUILDER, alone, ignore=shutil.ignore_patterns("__pycache__"))
        env = dict(os.environ, PATH=os.pathsep.join(["/usr/bin", "/bin"]), PYTHONDONTWRITEBYTECODE="1")
        done = run_builder("built_g", builder=alone, env=env)
        check("8 a builder that finds the scripts of the pipeline nowhere stops and says so",
              done.returncode != 0 and "found neither in the folder above the builder's nor on the PATH"
              in done.stderr, done.stderr[-300:])
        env["PATH"] = os.pathsep.join([str(REPO / "bin"), "/usr/bin", "/bin"])
        done = run_builder("built_h", builder=alone, env=env)
        check("8 with the scripts on the PATH, as in a step of the pipeline, it builds",
              done.returncode == 0, done.stderr[-300:])

        # ---- 9 ----------------------------------------------------------------
        section = set(cfg.form_of(rule["table"])["copy_state_files"].values()) | {
            cfg.form_of(cfg.form_of(t)["copy_state"]["table"])["choice"]["kind"] for t in tables}
        chosen_tables = {cfg.form_of(t)["copy_state"]["table"] for t in tables}
        section |= {k for t in cfg.tables if t["id"] in chosen_tables for k in t["kinds"]}
        write_inputs(case / "inputs_none.tsv", [(k, sources.get(p, p)) for k, p in read_inputs(case / "inputs.tsv")
                                                if k not in section])
        done = run_builder("built_i", inputs="inputs_none.tsv")
        check("9 a case without a copy number result is built", done.returncode == 0,
              (done.stdout + done.stderr)[-400:])
        if done.returncode == 0:
            none = final_report.read_manifest(case / "built_i")
            for tid in tables:
                entry = next(t for t in none["tables"] if t["id"] == tid)
                word = facts[tid]["cols"].w("not_assessed_no_result")
                held = column_store.read_columns(case / "built_i" / "data", tid, entry["files"],
                                                 entry["rows"], facts[tid]["names"])
                check(f"9 {tid}: its columns read, in every row, the pipeline's words for a case without "
                      f"such a result", entry["rows"] > 0
                      and all(held[n] == [word] * entry["rows"] for n in facts[tid]["names"]), word)
                check(f"9 {tid}: and nothing follows a choice", not entry.get("following"),
                      str(entry.get("following"))[:100])
            said = run_check("built_i", inputs="inputs_none.tsv")
            check("9 the check of that report passes", said.returncode == 0
                  and said.stdout.startswith("check_report: passed")
                  and "that follow a choice" not in said.stdout, (said.stdout + said.stderr)[-400:])

        # ---- 10-12 ------------------------------------------------------------
        said = run_check("built_a")
        counted = sum(len(facts[t]["all"]) * len(facts[t]["keys"]) for t in tables)
        # and the copies in the rows that are one gene, in the table of the changes (test_report_region_copies.py)
        counted += sum(len(t["following"]["columns"]) * len(t["following"]["files"]) for t in manifest["tables"] if t.get("following") and t["id"] not in tables)
        check("10 the check of the report passes and counts the columns it worked out again",
              said.returncode == 0 and said.stdout.startswith("check_report: passed") and said.stdout.rstrip()
              .endswith(f"; {counted} column(s) that follow a choice equal what the files of each row give"),
              (said.stdout + said.stderr)[-300:])
        tid = tables[0]
        other = next(k for k in facts[tid]["keys"] if k != facts[tid]["start"])
        at = facts[tid]["keys"].index(other) + 1
        held = cells_at(case / "built_a", tid, other)
        shutil.copytree(case / "built_a", case / "built_bent")
        bent_cells = {n: list(cells) for n, cells in held.items()}
        bent_cells[first][0] = bent_cells[first][0] + " and more"
        column_store.write_columns(
            column_store.table_of(list(held), bent_cells, by_id[tid]["rows"]), tid,
            case / "built_bent" / "data", f"at_{at:02d}", other)
        check("11 (one cell of the columns of another row is bent, in the same files)",
              cells_at(case / "built_bent", tid, other)[first][0] == bent_cells[first][0]
              and cells_at(case / "built_bent", tid, other)[first][1:] == held[first][1:])
        said = run_check("built_bent")
        check("11 the check fails and says in which table, column and row",
              said.returncode == 1 and f"FAIL  {tid}" in said.stdout and first in said.stdout
              and other in said.stdout, (said.stdout + said.stderr)[-500:])
        changed = tmp / "changed_rules.tsv"
        changed.write_text((case / rules["copy_number_rules"]).read_text() + "# a line more\n")
        said = run_check("built_a", handed=dict(rules, copy_number_rules=str(changed)))
        check("12 the check with a rules file changed since the build fails",
              said.returncode == 1 and "the rules files it records are not the rules files handed to the check"
              in said.stdout, (said.stdout + said.stderr)[-300:])
        said = run_check("built_a", handed={})
        check("12 the check without the rules files fails", said.returncode == 1,
              (said.stdout + said.stderr)[-300:])

        # ---- 13 ---------------------------------------------------------------
        store = tmp / "store"
        made_up = column_store.table_of(["one", "two"], {"one": ["a", "b", "a"], "two": ["1", "2", "3"]}, 3)
        files = column_store.write_columns(made_up, "made_up", store, "at_07", "row seven")
        check("13 the columns of a chosen row are written into a folder of their own",
              sorted(files) == ["one", "two"] and all(f.startswith("made_up/at_07/") for f in files.values()),
              str(files))
        check("13 each file names the row", all(
            column_store.read_file_key(store / f)[2] == "row seven" for f in files.values()))
        check("13 and they are read back for that row",
              column_store.read_columns(store, "made_up", files, 3, ["one", "two"],
                                        {"one": "row seven", "two": "row seven"})
              == {"one": ["a", "b", "a"], "two": ["1", "2", "3"]})
        for label, keys in (("for another row", {"one": "row eight", "two": "row eight"}),
                            ("as columns of the table as it stands", None)):
            try:
                column_store.read_columns(store, "made_up", files, 3, ["one", "two"], keys)
                said = ""
            except column_store.StoreError as exc:
                said = str(exc)
            check(f"13 read {label}, they are refused", "for the chosen row" in said, said)
        for label, part, key in (("a folder without a row", "at_08", None), ("a row without a folder", None, "row")):
            try:
                column_store.write_columns(made_up, "made_up", store, part, key)
                said = ""
            except column_store.StoreError as exc:
                said = str(exc)
            check(f"13 {label} is refused", "the columns of a chosen row" in said, said)

        # ---- 14-16 ------------------------------------------------------------
        report = case / "built_a"
        for tid in tables:
            entry = by_id[tid]
            of, start, names = entry["following"]["table"], facts[tid]["start"], facts[tid]["all"]
            followed = [n for n in entry["final_columns"] if n in names]
            # a row whose printed columns read differently
            other, column = next((k, n) for k in facts[tid]["keys"] if k != start for n in followed
                                 if cells_at(report, tid, k)[n] != cells_at(report, tid, start)[n])
            check(f"14 {tid}: (some of its columns that follow the choice are printed in the final report)",
                  bool(followed), str(entry["final_columns"]))
            plain = column_store.read_columns(report / "data", tid, entry["files"], entry["rows"],
                                              list(dict.fromkeys(entry["key"] + entry["final_columns"])))
            row = next(r for r in range(entry["rows"])
                       if cells_at(report, tid, other)[column][r] != plain[column][r])
            key = "|".join(plain[k][row] for k in entry["key"])

            def cells_for(chosen_key):
                held = cells_at(report, tid, chosen_key)
                return {n: (held[n][row] if n in names else plain[n][row]) for n in entry["final_columns"]}

            def model_of(chosen_key, saved_key):
                selection = {"format": final_report.FORMAT, "case": name,
                             "tables": {tid: [{"key": key, "cells": cells_for(saved_key)}]}}
                if chosen_key is not None:
                    selection["choices"] = {"chosen": {of: {"key": chosen_key}}}
                model = final_report.final_model(manifest, report, selection)
                return next((s for s in model["sections"] if s["table"] == tid), None), model

            section, model = model_of(None, start)
            check(f"14 {tid}: no row chosen in the selection: the columns of the row the report starts on",
                  section is not None and section["columns_of"] == {"table": of, "key": start}
                  and [r["cells"] for r in section["rows"]] == [list(cells_for(start).values())]
                  and not model["changed"], str(section)[:300])
            section, model = model_of(other, other)
            check(f"15 {tid}: another row chosen: its columns, and no cell is said to have changed",
                  section is not None and section["columns_of"] == {"table": of, "key": other}
                  and [r["cells"] for r in section["rows"]] == [list(cells_for(other).values())]
                  and not model["changed"] and not model["missing"], f"{str(section)[:200]} {model['changed'][:2]}")
            section, model = model_of(other, start)
            differ = [n for n in followed if n in entry["results"] and cells_for(other)[n] != cells_for(start)[n]]
            check(f"15 {tid}: saved results that are of another row than the chosen one are said, cell by cell",
                  bool(differ) and [(c["table"], c["key"], c["column"], c["was"], c["is"]) for c in model["changed"]]
                  == [(tid, key, n, cells_for(start)[n], cells_for(other)[n]) for n in differ],
                  str(model["changed"])[:300])
            section, model = model_of("no such row", start)
            check(f"16 {tid}: a chosen row the report holds no file for is read as the row the report starts on",
                  section is not None and section["columns_of"] == {"table": of, "key": start}
                  and [r["cells"] for r in section["rows"]] == [list(cells_for(start).values())],
                  str(section)[:300])
            check(f"16 {tid}: and files_at says the same", final_report.files_at(entry, {of: "no such row"})
                  == (entry["files"], {}, start)
                  and final_report.files_at(entry, {}) == (entry["files"], {}, None)
                  and final_report.files_at(entry, {of: other})
                  == (dict(entry["files"], **entry["following"]["files"][other]), {n: other for n in names}, other))

    return stop()


def stop():
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
