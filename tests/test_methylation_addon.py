#!/usr/bin/env python3
"""
test_methylation_addon.py

bin/modified_base_gate.py, bin/check_resource_files.py and
bin/addon_status.py on constructed files (made-up reads, resource files and
tool summaries).

modified_base_gate.py
  1. reads with MM and ML naming a modification of C: assessed; the codes
     are listed without their flag
  2. no read with the tags: "not assessed: no methylation calls", exit 0
  3. tags that name another base only: not assessed
  4. the older tag names (Mm, Ml) count; a secondary alignment is not
     counted; --reads limits the reads examined
  5. a file that cannot be read is an error
check_resource_files.py
  6. --write-table, then the check passes on the same folder
  7. a changed file, a missing file and a file the table does not list each
     fail and are named
  8. a table without the header, or with a file listed twice, is refused
addon_status.py
  9. gate passed and the tool's quality check passed: "assessed", with the
     tool's version; the fields are named on the command line
 10. gate not passed: the text of the gate is the status; a summary given
     with it is refused
 11. the tool's quality check failed: "not assessed: <its message>"
 12. gate passed without a summary, or a verdict that is not true or false:
     refused
 13. no empty cell in any of these rows
 14. what the step asked of the tool beyond its defaults is written on the
     row (tool_options); "none" when nothing was asked
the multiome step
 15. the module hands the tool's own option that skips its ploidy fit and
     allele scan exactly when the pipeline's parameter says so, writes what
     it asked on the status row and in the versions file, and the parameter
     is on (skip) unless a run turns it off
the classifier steps
 16. the two steps check the pin and the resources of the tool, run the
     input gate, align and pile up with the arguments of the tool's own
     runner, and call the tool's step scripts from the pinned checkout
 17. no command of the module names the tool's copy number script or its
     sample runner, which always ends with that step; the status row and the
     versions file say that the step is not run
 18. the switch runs the two steps and no longer stops the run
 21. only the reads outside the targets go to the multiome add-on, for the
     panels that are named, while the switch is on, which it is not by
     default; the step of the add-on knows nothing of it, and a second step
     completes its status row (bin/status_words.py)
the report of a case
 22. the classifier's page of the sample stands alone; each step writes the
     index that names the row of its status table the page belongs to, and
     names the call, its level and its score for the status row; the
     workflow hands the report the status row, the class table and the page
     of each add-on, and the markers
what is published
 24. both steps strike the paths of the server from the files they publish
     (server_paths.py), write the table of what was done beside them and
     then read the folder again as a gate, before the status row is written
the tab of the report
 25. the tab starts with one row per classifier (call, level, score, quality
     gate, status line), then shows the pages of the two tools whole, then
     the tool's own tables; the line on what the pipeline's own tabs hold
     and the statement of use stand above the pages
 26. the tool's tables are shown as the tool wrote them: every column of its
     files in its order under its own name, with the meaning the tool gives
     it (tools/addon_column_meanings.py --check); a meaning changed by hand,
     words read at a commit that is not the pin, and a column without words
     are each refused
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
GATE = REPO / "bin" / "modified_base_gate.py"
FILES = REPO / "bin" / "check_resource_files.py"
STATUS = REPO / "bin" / "addon_status.py"
CELLS = REPO / "bin" / "check_table_cells.py"
PY = os.environ.get("PYTHON", sys.executable)
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL: {name} {detail}")


def run(script, *args):
    p = subprocess.run([PY, str(script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def write_bam(path, reads):
    """reads: list of (name, flag, tags) with tags a list of (tag, value)."""
    import pysam
    header = {"HD": {"VN": "1.6"}, "SQ": [{"SN": "chrT", "LN": 10000}]}
    with pysam.AlignmentFile(str(path), "wb", header=header) as out:
        for i, (name, flag, tags) in enumerate(reads):
            a = pysam.AlignedSegment()
            a.query_name = name
            a.flag = flag
            a.reference_id = 0
            a.reference_start = 100 + i
            a.mapping_quality = 60
            a.cigar = [(0, 8)]
            a.query_sequence = "ACGTCGCG"
            a.query_qualities = pysam.qualitystring_to_array("IIIIIIII")
            for tag, value in tags:
                if tag in ("ML", "Ml"):
                    import array
                    a.set_tag(tag, array.array("B", value))
                else:
                    a.set_tag(tag, value, "Z")
            out.write(a)


def gate_row(path):
    lines = Path(path).read_text().splitlines()
    return dict(zip(lines[0].split("\t"), lines[1].split("\t")))


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)

    # 1. tags present
    bam = tmp / "tagged.bam"
    write_bam(bam, [("r1", 0, [("MM", "C+h?,1;C+m?,1;"), ("ML", [10, 200])]),
                    ("r2", 16, [("MM", "C+m.,0;"), ("ML", [250])]),
                    ("r3", 0, [])])
    rc, _, err = run(GATE, "--bam", bam, "--sample", "S1", "--out", tmp / "g1.tsv")
    row = gate_row(tmp / "g1.tsv")
    check("1 tags present: exit 0", rc == 0, err)
    check("1 tags present: assessed", row["status"] == "assessed", row)
    check("1 counts", (row["reads_examined"], row["reads_with_modified_bases"]) == ("3", "2"), row)
    check("1 codes without the flag", row["modifications"] == "C+h,C+m", row)
    check("1 fraction", row["fraction"] == "0.6667", row)

    # 2. no tags
    bam = tmp / "plain.bam"
    write_bam(bam, [("r1", 0, []), ("r2", 0, [])])
    rc, _, err = run(GATE, "--bam", bam, "--sample", "S2", "--out", tmp / "g2.tsv")
    row = gate_row(tmp / "g2.tsv")
    check("2 no tags: exit 0", rc == 0, err)
    check("2 no tags: the text of the gate", row["status"] == "not assessed: no methylation calls", row)
    check("2 no tags: no empty cell", all(v != "" for v in row.values()) and row["modifications"] == ".", row)

    # 3. another base only
    bam = tmp / "other.bam"
    write_bam(bam, [("r1", 0, [("MM", "A+a?,0;"), ("ML", [200])])])
    rc, _, _ = run(GATE, "--bam", bam, "--sample", "S3", "--out", tmp / "g3.tsv")
    row = gate_row(tmp / "g3.tsv")
    check("3 another base: not assessed", rc == 0 and row["status"].startswith("not assessed"), row)
    check("3 another base: the code is still listed", row["modifications"] == "A+a", row)
    rc, _, _ = run(GATE, "--bam", bam, "--sample", "S3", "--required-base", "A", "--out", tmp / "g3a.tsv")
    check("3 required base A: assessed", gate_row(tmp / "g3a.tsv")["status"] == "assessed")

    # 4. older names, secondary alignments, the limit
    bam = tmp / "old.bam"
    write_bam(bam, [("r1", 256, [("MM", "C+m?,0;"), ("ML", [200])]),
                    ("r2", 0, [("Mm", "C+m?,0;"), ("Ml", [200])]),
                    ("r3", 0, [("MM", "C+h?,0;"), ("ML", [200])])])
    run(GATE, "--bam", bam, "--sample", "S4", "--out", tmp / "g4.tsv")
    row = gate_row(tmp / "g4.tsv")
    check("4 secondary not counted, older names count",
          (row["reads_examined"], row["reads_with_modified_bases"], row["modifications"]) == ("2", "2", "C+h,C+m"), row)
    run(GATE, "--bam", bam, "--sample", "S4", "--reads", "1", "--out", tmp / "g4b.tsv")
    row = gate_row(tmp / "g4b.tsv")
    check("4 --reads limits the reads examined", (row["reads_examined"], row["modifications"]) == ("1", "C+m"), row)

    # 5. unreadable file
    (tmp / "broken.bam").write_text("not a bam\n")
    rc, _, err = run(GATE, "--bam", tmp / "broken.bam", "--sample", "S5", "--out", tmp / "g5.tsv")
    check("5 unreadable file: error", rc != 0 and "cannot be read" in err, err)

    # 6. write the table, check the folder
    folder = tmp / "weights"
    (folder / "sub").mkdir(parents=True)
    (folder / "a.bin").write_bytes(b"alpha")
    (folder / "sub" / "b.json").write_text('{"k": 1}\n')
    table = tmp / "weights.tsv"
    rc, out, err = run(FILES, "--folder", folder, "--write-table", table, "--note", "made-up files")
    check("6 table written", rc == 0 and "2 file(s)" in out, err)
    text = table.read_text().splitlines()
    check("6 note, header and a row per file", text[0] == "# made-up files" and text[1] == "path\tsha256\tbytes"
          and [ln.split("\t")[0] for ln in text[2:]] == ["a.bin", "sub/b.json"], text)
    rc, out, err = run(FILES, "--folder", folder, "--table", table)
    check("6 the folder matches its table", rc == 0 and "checksums verified" in out, err)

    # 7. changed, missing, added
    (folder / "a.bin").write_bytes(b"alphb")
    rc, _, err = run(FILES, "--folder", folder, "--table", table)
    check("7 changed file (same size): checksum", rc == 1 and "a.bin: checksum differs" in err, err)
    (folder / "a.bin").write_bytes(b"alpha plus")
    rc, _, err = run(FILES, "--folder", folder, "--table", table)
    check("7 changed file (size)", rc == 1 and "a.bin: 10 bytes" in err, err)
    (folder / "a.bin").write_bytes(b"alpha")
    (folder / "sub" / "b.json").unlink()
    rc, _, err = run(FILES, "--folder", folder, "--table", table)
    check("7 missing file", rc == 1 and "missing: sub/b.json" in err, err)
    (folder / "sub" / "b.json").write_text('{"k": 1}\n')
    (folder / "new_v2.bin").write_bytes(b"x")
    rc, _, err = run(FILES, "--folder", folder, "--table", table)
    check("7 a file the table does not list", rc == 1 and "does not list: new_v2.bin" in err, err)
    (folder / "new_v2.bin").unlink()
    rc, _, _ = run(FILES, "--folder", folder, "--table", table)
    check("7 back to the table: passes", rc == 0)

    # 8. bad tables
    bad = tmp / "bad.tsv"
    bad.write_text("file\tsum\n")
    rc, _, err = run(FILES, "--folder", folder, "--table", bad)
    check("8 no header: refused", rc != 0 and "header" in err, err)
    bad.write_text("\n".join(text[1:] + [text[2]]) + "\n")
    rc, _, err = run(FILES, "--folder", folder, "--table", bad)
    check("8 listed twice: refused", rc != 0 and "listed twice" in err, err)

    # 9 to 13. the status row of an add-on
    def gate_file(name, status, examined="10", tagged="9", mods="C+m"):
        path = tmp / name
        path.write_text("sample\tstatus\treads_examined\treads_with_modified_bases\tfraction\tmodifications\trequired_base\n"
                        f"S\t{status}\t{examined}\t{tagged}\t0.9\t{mods}\tC\n")
        return path

    def status_row(*extra):
        out = tmp / "status.tsv"
        if out.exists():
            out.unlink()
        rc, _, err = run(STATUS, "--sample", "S", "--addon", "made_up_addon", "--use-note", "research use only",
                         "--tool-state", "commit abc; the pin", "--resources-state", "2 file(s) verified",
                         "--out", out, *extra)
        row = gate_row(out) if out.exists() else {}
        return rc, err, row, out

    fields = ["--passed-field", "check.gate.ok", "--message-field", "check.gate.text", "--version-field", "tool.release"]
    good = tmp / "good.summary.json"
    good.write_text(json.dumps({"tool": {"release": "9.9"}, "check": {"gate": {"ok": True, "text": "enough   sites"}}}))
    bad = tmp / "bad.summary.json"
    bad.write_text(json.dumps({"tool": {"release": "9.9"}, "check": {"gate": {"ok": False, "text": "too few sites covered"}}}))
    odd = tmp / "odd.summary.json"
    odd.write_text(json.dumps({"check": {"gate": {"ok": "yes"}}}))

    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", good, *fields)
    check("9 assessed", rc == 0 and row.get("status") == "assessed", err)
    check("9 the tool's verdict, message and version", (row.get("tool_quality_check"), row.get("tool_message"),
          row.get("tool_version"), row.get("tool_summary")) == ("passed", "enough sites", "9.9", "good.summary.json"), row)
    check("9 gate facts and states carried", (row.get("reads_examined"), row.get("modifications"), row.get("tool_state"),
          row.get("use_note")) == ("10", "C+m", "commit abc; the pin", "research use only"), row)
    check("13 no empty cell (assessed)", run(CELLS, "--table", out)[0] == 0)

    none = gate_file("gn.tsv", "not assessed: no methylation calls", "10", "0", ".")
    rc, err, row, out = status_row("--gate", none)
    check("10 the gate's text is the status", rc == 0 and row.get("status") == "not assessed: no methylation calls"
          and row.get("tool_quality_check") == "." and row.get("tool_summary") == ".", (err, row))
    check("13 no empty cell (gate not passed)", run(CELLS, "--table", out)[0] == 0)
    rc, err, row, _ = status_row("--gate", none, "--summary", good, *fields)
    check("10 a summary with a gate that did not pass: refused", rc != 0 and "no summary of the tool is expected" in err, err)

    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", bad, *fields)
    check("11 the tool's quality check failed", rc == 0 and row.get("status") == "not assessed: too few sites covered"
          and row.get("tool_quality_check") == "failed" and row.get("input_gate") == "assessed", (err, row))
    check("13 no empty cell (tool check failed)", run(CELLS, "--table", out)[0] == 0)

    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", good, "--passed-field",
                                   "check.gate.ok", "--tool-version", "1.2.3")
    check("9 the version as a value, no message field", rc == 0 and row.get("tool_version") == "1.2.3"
          and row.get("tool_message") == "." and row.get("status") == "assessed", (err, row))
    rc, err, row, out = status_row("--gate", none, "--tool-version", "1.2.3")
    check("10 the version is written also when the gate did not pass", rc == 0 and row.get("tool_version") == "1.2.3", (err, row))

    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", good, *fields)
    check("14 nothing asked of the tool: none", rc == 0 and row.get("tool_options") == "none", (err, row))
    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", good, *fields,
                                   "--tool-options", "--made_up_option:  one part   is skipped")
    check("14 what was asked is written on the row",
          rc == 0 and row.get("tool_options") == "--made_up_option: one part is skipped", (err, row))
    check("14 the column stands before the summary and the statement of use",
          rc == 0 and list(row)[-3:] == ["tool_options", "tool_summary", "use_note"], list(row))
    check("13 no empty cell (options stated)", run(CELLS, "--table", out)[0] == 0)
    rc, err, row, out = status_row("--gate", none, "--tool-options", "--made_up_option: one part is skipped")
    check("14 written also when the gate did not pass",
          rc == 0 and row.get("tool_options") == "--made_up_option: one part is skipped", (err, row))

    # 21. the call, its level, its score and further values of the summary
    called = tmp / "called.summary.json"
    called.write_text(json.dumps({
        "check": {"gate": {"ok": True, "text": "enough sites"}},
        "call": {"fine": "", "broad": "made-up group", "tier": "group", "p_fine": 0.41, "p_broad": 0.9731},
        "more": {"second": "made-up class B", "shared": False, "nothing": None, "nested": {"a": 1}}}))
    asked = ["--passed-field", "check.gate.ok", "--message-field", "check.gate.text", "--tool-version", "1.0",
             "--call-field", "call.fine|call.broad", "--level-field", "call.tier", "--score-field", "call.p_fine",
             "--score-by-level", "group=call.p_broad",
             "--fact", "second class=more.second", "--fact", "pileup shared=more.shared",
             "--fact", "never written=more.nothing", "--fact", "a record=more.nested"]
    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", called, *asked)
    check("21 the first path that holds a value is the call",
          rc == 0 and (row.get("class_call"), row.get("call_level")) == ("made-up group", "group"), (err, row))
    check("21 the score is the one named for the level", row.get("call_score") == "0.9731", row)
    check("21 further values in the order given; true and false read yes and no; what is not there says so",
          row.get("tool_facts") == "second class: made-up class B; pileup shared: no; never written: not stated; "
                                   "a record: not stated", row)
    check("21 the four columns stand after the tool's message",
          list(row)[list(row).index("tool_message") + 1:][:4] == ["class_call", "call_level", "call_score", "tool_facts"],
          list(row))
    check("13 no empty cell (call stated)", run(CELLS, "--table", out)[0] == 0)
    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", called,
                                   "--passed-field", "check.gate.ok", "--tool-version", "1.0",
                                   "--call-field", "call.fine", "--score-field", "call.p_fine",
                                   "--score-by-level", "group=call.p_broad")
    check("21 no value at the path, no path given: not stated; the other level's score is not taken",
          rc == 0 and (row.get("class_call"), row.get("call_level"), row.get("call_score"), row.get("tool_facts"))
          == ("not stated", "not stated", "0.41", "none"), (err, row))
    rc, err, row, out = status_row("--gate", none, "--call-field", "call.fine", "--fact", "second class=more.second")
    check("21 the tool did not run: not assessed in all four",
          rc == 0 and [row.get(c) for c in ("class_call", "call_level", "call_score", "tool_facts")] == ["not assessed"] * 4,
          (err, row))
    rc, err, row, out = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", bad, *fields,
                                   "--call-field", "call.fine")
    check("21 the tool's quality check failed: not assessed in all four",
          rc == 0 and [row.get(c) for c in ("class_call", "call_level", "call_score", "tool_facts")] == ["not assessed"] * 4,
          (err, row))
    rc, err, row, _ = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", called, *fields[:2],
                                 "--fact", "no path")
    check("21 a further value that is not LABEL=PATH: refused", rc != 0 and "NAME=PATH" in err, err)

    rc, err, row, _ = status_row("--gate", gate_file("gp.tsv", "assessed"))
    check("12 gate passed without a summary: refused", rc != 0 and "no summary" in err, err)
    rc, err, row, _ = status_row("--gate", gate_file("gp.tsv", "assessed"), "--summary", odd, *fields)
    check("12 a verdict that is not true or false: refused", rc != 0 and "not true or false" in err, err)

# 15. the multiome step and the tool's own copy number
module = (REPO / "modules" / "local" / "sparsh_multiome.nf").read_text()
commands_of_module = "\n".join(ln for ln in module.splitlines()
                               if not ln.strip().startswith("//") and not ln.strip().startswith("#"))
config = (REPO / "nextflow.config").read_text()
check("15 the option is handed only when the parameter says so",
      "params.sparsh_multiome_no_ichorcna ? '--no_ichorcna' : ''" in module
      and module.count("--no_ichorcna") >= 2 and "${copy_number_arg}" in module, "")
check("15 what was asked is on the status row", '--tool-options    "${copy_number_note}' in module)
check("15 and in the versions file",
      "sparsh_multiome own ploidy fit and allele scan: ${copy_number_word}" in module)
check("15 the parameter is on unless a run turns it off",
      [ln.split("=")[1].strip() for ln in config.splitlines()
       if ln.strip().startswith("sparsh_multiome_no_ichorcna")] == ["true"])
check("15 the tool's own search for rearrangements: the option only when the parameter says so",
      "params.sparsh_multiome_no_sv_screen ? '--no_sv_screen' : ''" in module and "${sv_screen_arg}" in module)
check("15 and it is on the status row and in the versions file",
      "${copy_number_note}; ${sv_screen_note}; " in module
      and "sparsh_multiome own search for rearrangements: ${sv_screen_word}" in module)
check("15 that parameter is on unless a run turns it off",
      [ln.split("=")[1].strip() for ln in config.splitlines()
       if ln.strip().startswith("sparsh_multiome_no_sv_screen")] == ["true"])

# 16 to 18. the classifier steps
classifier = (REPO / "modules" / "local" / "sparsh.nf").read_text()
commands = "\n".join(ln for ln in classifier.splitlines()
                     if not ln.strip().startswith("//") and not ln.strip().startswith("#"))
steps = commands.split("process ")[1:]
check("16 two steps", [s.split()[0] for s in steps] == ["SPARSH_PILEUP", "SPARSH"], [s.split()[0] for s in steps])
for step in steps:
    name = step.split()[0]
    check(f"16 {name}: the pin and the resources are checked",
          "check_pinned_clone.py --clone ${params.sparsh_dir}" in step.replace("${tool}", "${params.sparsh_dir}")
          and "check_resource_files.py --folder ${params.sparsh_resources}" in step, name)
    check(f"16 {name}: the tool's own environment", "conda    params.conda_sparsh\n" in step, name)
pileup, classify = steps
check("16 the input gate comes first", pileup.index("modified_base_gate.py") < pileup.index("samtools reset"))
check("16 the reads are returned to unaligned reads and aligned with their tags",
      all(part in pileup for part in ("samtools view -@ 4 -u -F 0x900 ${bam}", "samtools reset -@ 2", "samtools fastq -@ 4 -T MM,ML,MN",
                                      "-ax map-ont -y", "samtools sort")))
check("16 the records are counted before and after", pileup.count("samtools view -c -@ 15 -F 0x900") == 2
      and 'if [ "\\$aligned" != "\\$reads" ]' in pileup, "")
check("16 the pileup has the arguments of the tool's runner",
      "--modified-bases 5mC 5hmC --combine-mods --cpg --suppress-progress" in pileup and "--ref ${reference}" in pileup)
check("16 the tool's step scripts, from the pinned checkout",
      all(f"python ${{tool}}/scripts/{name}" in classify
          for name in ("bedmethyl_to_csv.py", "ont_coverage.py", "predict.py", "report.py"))
      and "def tool      = params.sparsh_dir" in classify)
check("16 the tool's verdict is read from its own row",
      "table_row_record.py --table ${out}/prediction/predictions.csv" in classify
      and "--passed-when-empty note" in classify and "--passed-field check.passed" in classify)
check("17 no command names the tool's copy number script or its sample runner",
      "karyotype" not in commands and "run_sample" not in commands and "--panel" not in commands)
check("17 the status row and the versions file say so",
      "its copy number step is not run" in classify and '--tool-options    "${asked}; \\$paths_note"' in classify
      and "sparsh own copy number step: not run" in classify)
workflow = (REPO / "workflows" / "al_awgs.nf").read_text()
check("18 the switch runs the two steps", "SPARSH_PILEUP(" in workflow and "SPARSH(\n            SPARSH_PILEUP.out.input" in workflow
      and workflow.index("if (params.sparsh) {") < workflow.index("SPARSH_PILEUP("))
check("18 and no longer stops the run", "not wired" not in workflow and "not wired" not in config
      and "not wired" not in (REPO / "main.nf").read_text())

# 19. the classifier's predictions go to the multiome step by the tool's own option
check("19 the results folder of the classifier is an input, with the placeholder for a run without it",
      "path(classifier, stageAs: 'classifier/*')" in module
      and "classifier.toString().tokenize('/').last() == 'NO_FILE' ? '' : \"${classifier}/prediction\"" in module)
check("19 the option is handed only when the predictions are there",
      'if [ -n "${predictions}" ] && [ -s "${predictions}/predictions.csv" ]; then' in module
      and 'predictions_arg="--sparsh_predictions ${predictions}"' in module
      and module.index('predictions_arg=""') < module.index("run_bam.py")
      and "\\$predictions_arg" in module.split("run_bam.py \\\\")[1].split("--out_dir")[0])
check("19 what was done is on the status row and in the versions file",
      '--tool-options    "${copy_number_note}; ${sv_screen_note}; \\$predictions_note' in module
      and "sparsh_multiome predictions of the classifier: \\$predictions_word" in module
      and module.count("predictions_note=") == 2 and module.count("predictions_word=") == 2)
check("19 the workflow joins the two only when both run and the parameter says so",
      "ch_classifier_results = (params.sparsh && params.sparsh_multiome_predictions)\n            ? SPARSH.out.results\n"
      in workflow and ".join(ch_classifier_results)" in workflow
      and "[meta, no_classifier]" in workflow and 'assets/NO_FILE", checkIfExists: true)' in workflow)
check("19 the parameter is on unless a run turns it off",
      [ln.split("=")[1].strip() for ln in config.splitlines()
       if ln.strip().startswith("sparsh_multiome_predictions")] == ["true"])
check("19 the placeholder exists and is empty",
      (REPO / "assets" / "NO_FILE").is_file() and (REPO / "assets" / "NO_FILE").stat().st_size == 0)

# 20. one alignment for both tools, the multiome tool's own extraction from it
check("20 the classifier's step keeps its alignment only for a multiome step that reads the same alignment",
      "def keep_alignment = (params.sparsh_multiome && params.methylation_shared_alignment) ? 'yes' : 'no'" in pileup
      and 'if [ "${keep_alignment}" = "yes" ]; then' in pileup
      and "mv ${meta.id}.grch37.bam ${meta.id}.grch37.bam.bai ${meta.id}.sparsh_input/" in pileup
      and pileup.count("rm ${meta.id}.grch37.bam ${meta.id}.grch37.bam.bai") == 1
      and pileup.index("gzip ${meta.id}.sparsh_input/${meta.id}_pileup.bed") < pileup.index('if [ "${keep_alignment}"'))
check("20 and says so in its versions file", "sparsh alignment kept for the multiome add-on: ${keep_alignment}" in pileup)
check("20 the folder is an input of the multiome step, with the placeholder, apart from the other placeholder",
      "path(shared, stageAs: 'shared_alignment/*')" in module
      and "shared.toString().tokenize('/').last() == 'NO_FILE' ? '' : \"${shared}\"" in module)
call = module.split("run_bam.py \\\\")[1].split("--out_dir")[0]
check("20 the reads of the hg38 alignment unless the classifier's alignment is there",
      'reads="${bam}"\n    reads_args="--bam_build hg38 --reference ${params.hg38_fasta}"' in module
      and 'if [ -n "${shared_folder}" ] && [ -s "${shared_folder}/${meta.id}.grch37.bam" ]; then' in module
      and 'reads="${shared_folder}/${meta.id}.grch37.bam"\n        reads_args="--bam_build hg19 --reference ${shared_reference}"'
          in module
      and "\\$reads_args" in call and "--bam_build    hg38" not in module)
check("20 the tool makes its own extraction: the classifier's pileup is handed to it nowhere",
      "--modkit_pileup" not in commands_of_module and "_pileup.bed.gz" not in commands_of_module)
check("20 the reference of the shared alignment is the classifier's",
      'def shared_reference = "${params.sparsh_resources}/${params.sparsh_reference}"' in module)
check("20 which reads the extraction was made from is on the status row and in the versions file",
      '--tool-options    "${copy_number_note}; ${sv_screen_note}; \\$predictions_note; \\$reads_note\\$second_note; \\$stated_note\\$outside_note; \\$paths_note"' in module
      and "sparsh_multiome methylation extraction: \\$reads_word" in module
      and module.count("reads_note=") == 2 and module.count("reads_word=") == 2)
check("20 the workflow hands the folder over only when both run and the parameter says so",
      "ch_shared_alignment = (params.sparsh && params.methylation_shared_alignment)\n"
      "            ? SPARSH_PILEUP.out.input.map { meta, gate, folder -> [meta, folder] }\n" in workflow
      and "HG38_TRACK.out.hg38_bam_bai.join(ch_shared_alignment).join(ch_all_reads).join(ch_classifier_results)" in workflow)
check("20 the parameter is on unless a run turns it off, and the old name is gone",
      [ln.split("=")[1].strip() for ln in config.splitlines()
       if ln.strip().startswith("methylation_shared_alignment")] == ["true"]
      and all("methylation_shared_pileup" not in text
              for text in (config, module, classifier, workflow, (REPO / "main.nf").read_text())))

# 21. only the reads outside the targets, for the panels that are named, while the switch is on
choice = (REPO / "modules" / "local" / "off_target_reads.nf").read_text()
publish = (REPO / "conf" / "modules.config").read_text()
check("21 the switch is on, and the panels of the present are named",
      [ln.split("=")[1].strip() for ln in config.splitlines() if ln.strip().startswith("sparsh_multiome_off_target =")] == ["true"]
      and [ln.split("=")[1].strip() for ln in config.splitlines() if ln.strip().startswith("sparsh_multiome_off_target_panels")]
      == ["'" + ",".join(panel_blocks.present()) + "'"])
check("21 the step of the add-on knows nothing of it: neither its script nor a panel block names it",
      "off_target" not in commands_of_module and "off_target" not in (REPO / "conf" / "panels.config").read_text())
check("21 the step reads the hg38 alignment, the kept alignment, the target file of the panel and the rules table",
      all(part in choice for part in ("--targets-bam ${bam}", "--bed         ${targets}", "--rules       ${rules}",
                                      "--bam         ${shared}/${meta.id}.grch37.bam", 'path("${meta.id}.off_target"),         emit: input')))
check("21 an alignment that passed the gate and is not there stops the step",
      'elif ! grep -q "not assessed" ${gate}; then' in choice and "exit 1" in choice)
check("21 the workflow replaces the folder of the multiome add-on only, for the panels named",
      "return params.sparsh_multiome_off_target && meta.panel in params.sparsh_multiome_off_target_panels.toString().tokenize(',')\n" in workflow
      and "return params.sparsh_multiome_off_target && params.sparsh && params.methylation_shared_alignment\n" in workflow
      and workflow.count("if (canLeaveOutTargets()) {") == 3
      and ".filter { meta, _shared -> !readsOutsideTargets(meta) }\n                .mix(OFF_TARGET_READS.out.input)" in workflow
      and "file(params.panels[meta.panel].hg38, checkIfExists: true)" in workflow
      and "SPARSH(\n            SPARSH_PILEUP.out.input" in workflow)
# all reads beside them, for the signatures the block of the panel names
panels_text = (REPO / "conf" / "panels.config").read_text()
check("21 all reads go to the tool as a second alignment, for the signatures of the panel block alone",
      "return canLeaveOutTargets() && readsOutsideTargets(meta) && params.panels[meta.panel]?.multiome_second_alignment_signatures\n" in workflow
      and ".filter { meta, _gate, _folder -> allReadsBeside(meta) }\n                    .map { meta, _gate, folder -> [meta, folder] })" in workflow
      and '--column "second_bam=${all_folder}/${meta.id}.grch37.bam" --column "second_bam_signatures=${second_list}"' in module
      and '"\\${second_args[@]}"' in module and "path(all_reads, stageAs: 'all_reads/*')" in module)
check("21 which signatures is a key of the block, and the step names none",
      panel_blocks.named_by_present("multiome_second_alignment_signatures")
      and not any(name in module for name in re.search(r"multiome_second_alignment_signatures = '([^']+)'", panels_text).group(1).split(",")))
check("21 a panel without the key gets no second alignment, and the note of the step then says nothing of one",
      'second_args=()\n    second_note=""\n    second_word="none"\n    if [ -n "${second_list}" ]' in module and "$reads_note\\$second_note;" in module)
stop = workflow.split("PREPARE_INPUT()\n", 1)[1].split("PANEL_GATE(", 1)[0]
check("21 a run it cannot serve stops at the start, and only for a sample of a panel that is named",
      "if (params.sparsh_multiome && !canLeaveOutTargets()) {" in stop and "if (readsOutsideTargets(row[0])) {" in stop and 'error "${row[0].id}' in stop)
check("21 the status row of such a sample is completed, and published by the step that completes it alone",
      "OFF_TARGET_STATUS(SPARSH_MULTIOME.out.status.join(OFF_TARGET_READS.out.input))" in workflow
      and "params.sparsh_multiome ? ch_multiome_status : Channel.empty()" in workflow
      and "fn.endsWith('.sparsh_multiome.status.tsv') && params.sparsh_multiome_off_target" in publish
      and "withName: OFF_TARGET_STATUS {" in publish)
check("21 the report takes no mutation check of the tool, whatever reads it was given", "hotspot" not in "".join(
    ln for ln in workflow.split("def report_kinds = [", 1)[1].split("\n        ]", 1)[0].split("\n") if "methylation" in ln or "multiome" in ln))
with tempfile.TemporaryDirectory() as folder:
    at = Path(folder)
    (at / "status.tsv").write_text("sample\ttool_options\tuse_note\nS\t--one: done\tresearch\n")
    (at / "reads.tsv").write_text("sample\tstatement\nS\treads outside the targets: many kept\n")
    (at / "two.tsv").write_text("sample\tstatement\nS\ta\nS\tb\n")

    def words(table="reads.tsv", column="tool_options"):
        return subprocess.run([sys.executable, str(REPO / "bin" / "status_words.py"), "--status", str(at / "status.tsv"), "--column", column, "--table",
                               str(at / table), "--words", "statement", "--before", "given only the ", "--after", "; so", "--out", str(at / "out.tsv")], capture_output=True, text=True)
    done = words()
    check("21 the words stand after what the row said, and nothing else changes", done.returncode == 0 and (at / "out.tsv").read_text()
          == "sample\ttool_options\tuse_note\nS\t--one: done; given only the reads outside the targets: many kept; so\tresearch\n", done.stderr)
    check("21 a table of two rows and a column that is none are refused", words("two.tsv").returncode == 1 and words(column="gone").returncode == 1)

# 22. what the report of a case is handed
check("22 the classifier's page of the sample stands alone: its one link is taken out, any other stops the step",
      """sed 's#<nav class="nav"><a href="../index.html">All samples</a></nav>##' ${out}/report/cases/*.html""" in classifier
      and "> ${out}/${meta.id}.report.html" in classifier
      and """links=\\$(grep -oE '(href|src)="[^"]*"' ${out}/${meta.id}.report.html | grep -cvE '="(#|data:)' || true)""" in classifier
      and 'if [ "\\$links" != 0 ]; then' in classifier
      and 'href="report/index.html"' not in classifier)
check("22 each step writes the index that names the row of its status table its page belongs to",
      "${meta.id}.sparsh.status.tsv ${meta.id}.report.html" in classifier
      and "> ${out}/${meta.id}.report.pages.tsv" in classifier
      and "${meta.id}.sparsh_multiome.status.tsv ${meta.id}.expr_report.html" in module
      and '> "\\$(dirname "\\$page")/${meta.id}.expr_report.pages.tsv"' in module)
for name, text in (("classifier", classifier), ("multiome", module)):
    check(f"22 the {name} step names the call, its level and its score for the status row, as one list of words",
          "summary_args=()" in text and "summary_args=(--summary " in text
          and all(option in text.split("summary_args=(--summary ")[1].split(")\n")[0]
                  for option in ("--passed-field", "--message-field", "--call-field", "--level-field",
                                 "--score-field", "--fact "))
          and '"\\${summary_args[@]}"' in text and "\\$summary_args " not in text)
check("22 the classifier's score is that of the level it reports the call at",
      "--score-by-level family=row.family_prob --score-by-level lineage=row.lineage_prob" in classifier)
handed = workflow.split("def report_kinds = [", 1)[1].split("\n        ]", 1)[0]
check("22 the workflow hands the report the status row, the class table and the page of each add-on, and the markers",
      "methylation_status      : params.sparsh_multiome ? ch_multiome_status : Channel.empty()," in handed
      and "sparsh_status           : params.sparsh ? SPARSH.out.status : Channel.empty()," in handed
      and all(f"{kind} " in handed for kind in ("methylation_class", "methylation_markers", "methylation_page",
                                                "sparsh_class", "sparsh_page", "methylation_figures"))
      and "filesEnding(files, '.expr_report.html') + filesEnding(files, '.expr_report.pages.tsv')" in handed
      and "filesEnding(files, '.report.html') + filesEnding(files, '.report.pages.tsv')" in handed)
check("22 and reads the folders of the two tools only where their switches are on",
      "def multiome_files   = params.sparsh_multiome\n" in workflow and "def classifier_files = params.sparsh\n" in workflow)
check("22 the multiome tool's files are read with the folder of the sample's name inside its results",
      "SPARSH_MULTIOME.out.results.map { meta, folder -> tuple(meta, filesBelow(folder)) }" in workflow
      and "folder.eachFileRecurse" in workflow)

# 23. the stated values of the sample: through the environment, into the tool's own sheet, masked in its log
SHEET = REPO / "bin" / "addon_sample_sheet.py"
MASK = REPO / "bin" / "mask_stated_values.py"
MASKS = REPO / "assets" / "addon_log_masks.tsv"
prepare = (REPO / "subworkflows" / "local" / "prepare_input.nf").read_text()
fit_module = (REPO / "modules" / "local" / "copy_number_fit.nf").read_text()
check("23 the blast percentage and the age are inputs of the step's environment, not values of its script",
      "env('STATED_BLAST_PERCENT'), env('STATED_AGE_YEARS')" in module
      and "${blast" not in commands_of_module and "${age" not in commands_of_module
      and "--blast_pct" not in commands_of_module)
check("23 the tool is run with a sheet of one row, written inside the task and removed when the tool has ended",
      "--sample_sheet ${meta.id}.tsv" in call
      and '--column "sample=${meta.id}" --column "bam=\\$reads"' in module
      and '--stated "blast_pct=STATED_BLAST_PERCENT=blast percentage"' in module
      and '--stated "age_years=STATED_AGE_YEARS=age in years"' in module
      and module.count("rm -f ${meta.id}.tsv") == 2 and "--sample       ${meta.id}" not in module)
check("23 the sheet holds the sample, its reads, all reads with the signatures read from them, and the two stated values, and no more: no patient number, specimen, date or sex",
      re.findall(r'--(?:column|stated) "(\w+)=', module) == ["second_bam", "second_bam_signatures", "sample", "bam", "blast_pct", "age_years"])
check("23 the tool's output goes through the mask before any log is written, and the tail on failure is of the masked log",
      "2>&1 | mask_stated_values.py --rules ${log_masks} --addon sparsh_multiome" in module
      and "> sparsh_multiome.log || { rm -f ${meta.id}.tsv; tail -30 sparsh_multiome.log >&2; exit 1; }" in module
      and "path  log_masks" in module and "set -euo pipefail" in module)
check("23 which value was not stated is on the status row",
      "stated_note=\\$(addon_sample_sheet.py" in module and 'stated_note="the tool was not run"' in module)
check("23 the workflow hands the two values over by sample, with the sign for no value, and the table of masks",
      ".map { meta, values -> [meta.id, values.blast_percent ?: '.', values.age_years ?: '.'] }" in workflow
      and ".join(ch_stated_for_addon)" in workflow
      and "file(params.addon_log_masks,               checkIfExists: true)" in workflow
      and 'addon_log_masks           = "${projectDir}/assets/addon_log_masks.tsv"' in config)
check("23 the copy number fit reads the blast percentage from its environment too",
      "env('STATED_BLAST_PERCENT'), val(dna_index)" in fit_module
      and "def blast_arg = '--blast-percent-env STATED_BLAST_PERCENT'" in fit_module
      and "val(blast_percent)" not in fit_module and "${blast_percent}" not in fit_module)
check("23 the sample sheet has an optional age, and no message repeats a stated cell",
      "age_years    : (row.age_years ?: '').trim()," in prepare
      and "blast_percent is not a number from 0 to 100" in prepare
      and "age_years is not a number from 0 to 130" in prepare
      and "tumour_percent is not a number above 0 up to 100" in prepare and "${row.tumour_percent}" not in prepare
      and "${row.blast_percent}" not in prepare and "${row.age_years}" not in prepare
      and (REPO / "assets" / "sample_sheet_template.csv").read_text().splitlines()[0].endswith(",age_years,disease_group,tumour_percent"))

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)

    def with_env(script, values, *args, stdin=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("MADE_UP_")}
        env.update(values)
        p = subprocess.run([PY, str(script), *map(str, args)], capture_output=True, text=True, env=env, input=stdin)
        return p.returncode, p.stdout, p.stderr

    sheet = tmp / "one.tsv"
    words = ("--column", "sample=S1", "--column", "bam=reads/S1.bam",
             "--stated", "pct=MADE_UP_ONE=first value", "--stated", "years=MADE_UP_TWO=second value", "--out", sheet)
    rc, out, err = with_env(SHEET, {"MADE_UP_ONE": "41.5", "MADE_UP_TWO": "."}, *words)
    check("23 sheet: a stated value is a column, one that is not stated is left out",
          rc == 0 and sheet.read_text() == "sample\tbam\tpct\nS1\treads/S1.bam\t41.5\n", (err, sheet.read_text() if rc == 0 else ""))
    check("23 sheet: the line printed names what was stated and what was not, and holds no value",
          out.strip() == "stated to the tool: first value; not stated: second value" and "41.5" not in out + err, out)
    rc, out, err = with_env(SHEET, {}, *words)
    check("23 sheet: nothing stated (a variable that is not set)",
          rc == 0 and sheet.read_text() == "sample\tbam\nS1\treads/S1.bam\n"
          and out.strip() == "stated to the tool: nothing; not stated: first value, second value", out)
    rc, out, err = with_env(SHEET, {"MADE_UP_ONE": "41,5x"}, *words)
    check("23 sheet: a value that is no plain number stops the step, and the message does not repeat it",
          rc != 0 and "first value is not a plain number" in err and "41,5x" not in out + err, err)
    rc, out, err = with_env(SHEET, {}, "--stated", "pct=MADE_UP_ONE", "--column", "sample=S1", "--out", sheet)
    check("23 sheet: a stated column needs its variable and its label", rc != 0 and "NAME=VARIABLE=LABEL" in err, err)

    lines = ("t | [MarrowViewCheck] sample=S1 | stated_blasts=41.5% | total=58.0% | diff=+16.5pp | warned=False\n"
             "blast_pct: 41.5 at level 40\n"
             "the blasts were 41.50 per cent of 141.5 reads, 41.55 on average\n"
             "age_years=7; coverage=7\n"
             "no such word here: 41.5 and 7\n")
    rc, out, err = with_env(MASK, {"STATED_BLAST_PERCENT": "41.5", "STATED_AGE_YEARS": "7"},
                            "--rules", MASKS, "--addon", "sparsh_multiome", stdin=lines)
    got = out.splitlines()
    check("23 mask: the tool's line with the stated value and the difference it follows from",
          rc == 0 and got[0] == "t | [MarrowViewCheck] sample=S1 | stated_blasts=masked | total=58.0% | diff=masked | warned=False",
          got[:1])
    check("23 mask: a name with its value; in a line that speaks of it every number equal to the value, and no other",
          got[1] == "blast_pct: masked at level 40"
          and got[2] == "the blasts were masked per cent of 141.5 reads, 41.55 on average"
          and got[3] == "age_years=masked; coverage=masked", got[1:4])
    check("23 mask: a line that speaks of neither is left as it is", got[4] == "no such word here: 41.5 and 7", got[4:])
    check("23 mask: the count on standard error holds no value",
          "6 value(s) masked in 4 line(s)" in err and "41.5" not in err, err)
    rc, out, err = with_env(MASK, {"STATED_BLAST_PERCENT": "."}, "--rules", MASKS, "--addon", "another_addon", stdin=lines)
    check("23 mask: another add-on has the rows written for every add-on, and a value that is not stated masks nothing more",
          rc == 0 and "stated_blasts=masked%" in out and "diff=+16.5pp" in out and "blast_pct: masked" in out
          and "the blasts were 41.50" in out, out)
    bad = tmp / "bad.tsv"
    bad.write_text("addon\tkind\tmatch\twith\tnote\n*\tpattern\t(\tx\tno expression\n")
    rc, out, err = with_env(MASK, {}, "--rules", bad, "--addon", "x", stdin="a\n")
    check("23 mask: a row that is no regular expression stops the step", rc != 0 and "no regular expression" in err, err)
check("23 the table of masks: header, no empty cell, known kinds",
      run(CELLS, "--table", MASKS)[0] == 0
      and all(ln.split("\t")[1] in ("pattern", "value") for ln in MASKS.read_text().splitlines()
              if ln and not ln.startswith("#") and not ln.startswith("addon\t")))

# 24. paths of the server: struck from what both steps publish, then the gate reads the folder again
#     (what the script does is the subject of test_server_paths.py)
for name, text, kept in (("multiome", module, "--never-edit '*.expr_report.html' --leave-out '*_batch_report.html'"),
                         ("classifier", classifier, "--never-edit '*.html'")):
    strip_at = text.find("server_paths.py --folder")
    check_at = text.find("--check", strip_at)
    status_at = text.find("\n    addon_status.py ", strip_at)
    check(f"24 {name}: the paths are struck after the tool has written its files, the gate follows, the status row after both",
          0 < strip_at < check_at < status_at and "--strip" in text[strip_at:check_at] and kept in text[strip_at:check_at]
          and text.count("server_paths.py --folder") == 2, (strip_at, check_at, status_at))
    check(f"24 {name}: the table of what was done lies beside the published files, the gate's own table does not",
          ".server_paths.tsv)" in text[strip_at:check_at] and "--report server_paths.check.tsv" in text[check_at:status_at]
          and "check_table_cells.py --table" in text[strip_at:check_at])
    check(f"24 {name}: the places the step uses are named to the script, and its line is on the status row",
          'collect { "--location ${it}" }' in text and text.count("${places}") == 2
          and '\\$paths_note"' in text[status_at:] and 'paths_note="paths of the server: no file of the tool"' in text
          and "server_paths.py: " in text[status_at:])
check("24 multiome: the tool's page of the sample is never rewritten; the batch page as written stays in the work folder only",
      "-name '*_batch_report.html' -exec cp {} as_written/" in module and "as_written" not in module[module.find("output:"):module.find("script:")]
      and "find ${meta.id}.sparsh_multiome -type d -name bam_staging -empty -delete" in module)

# 25. the tab of the report
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import report_config  # noqa: E402

cfg = report_config.ReportConfig(REPO / "assets")
on_tab = sorted([(t["order"], "table", t["id"]) for t in cfg.tables if t["tab"] == "methylation"]
                + [(v["order"], "view", v["id"]) for v in cfg.page_views if v["tab"] == "methylation"])
check("25 the tab starts with the table of the classifiers, then the pages of the tools, then tables",
      [kind for _o, kind, _i in on_tab[:3]] == ["table", "view", "table"]
      and on_tab[0][2] == "methylation_classifiers" and len({o for o, _k, _i in on_tab}) == len(on_tab),
      on_tab)
shown = [c["column"] for c in cfg.columns["methylation_classifiers"] if c["shown"]]
check("25 a row per classifier shows its name, the class, the score and the quality gate, and nothing more",
      shown == ["addon", "class_call", "call_score", "tool_quality_check"], shown)
behind = [c["column"] for c in cfg.columns["methylation_classifiers"] if not c["shown"]]
check("25 the level, the message and the status line stand behind Columns and in the final report",
      {"status", "call_level", "tool_message", "tool_options"} <= set(behind)
      and {"status", "call_level", "tool_message", "tool_options"} <= set(cfg.final_columns("methylation_classifiers")), behind)
check("25 and each of those is a column the status row of a step holds",
      all(f'"{c}"' in (REPO / "bin" / "addon_status.py").read_text() for c in shown), shown)
views = [v for v in cfg.page_views if v["tab"] == "methylation"]
check("25 one view shows the pages: the multiome tool's page of the sample first, its page of the batch, "
      "the classifier's page",
      len(views) == 1 and [p["kind"] for p in views[0]["pages"]]
      == ["methylation_page", "methylation_batch_page", "sparsh_page"], views)
if views:
    about = views[0]["about"]
    check("25 above the pages: copy number, rearrangements and variants are read from the pipeline's own tabs",
          "Copy number, rearrangements and variants are read from this pipeline's own tabs" in about, about)
    check("25 and the statement of use of the two add-ons",
          "esearch use only" in about and "feed the classification" in about, about)
    sample, batch = views[0]["pages"][0], views[0]["pages"][1]
    check("25 the two pages of the multiome tool lie as the tool laid them, so that their links hold",
          sample["folder"] == batch["folder"] + "/{case}"
          and cfg.inputs["methylation_page"]["path"].rsplit("/", 2)[0]
          == cfg.inputs["methylation_batch_page"]["path"].rsplit("/", 1)[0],
          (sample["folder"], batch["folder"]))
    check("25 the tab says when the page of the batch is left out",
          "left out" in batch["about"] and "status line" in batch["about"], batch["about"])

# 26. the tool's tables as the tool wrote them
import importlib.util  # noqa: E402

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module_ = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module_)
    return module_

meanings = load(REPO / "tools" / "addon_column_meanings.py", "addon_column_meanings")
example = load(REPO / "tools" / "make_report_example.py", "make_report_example")
done = run(REPO / "tools" / "addon_column_meanings.py", "--check")
check("26 the labels and the meanings of the tool's tables are the tool's words (--check)",
      done[0] == 0 and "carry the tool's words" in done[1], done[1] + done[2])
described = meanings.read_descriptions(REPO / "assets")
by_table = {}
for row in described:
    by_table.setdefault(row["table"], []).append(row)
written = {"methylation_class": example.MULTIOME_CLASS_COLUMNS, "methylation_markers": example.MARKER_COLUMNS,
           "methylation_signatures": [n for c in example.SIGNATURE_COLUMNS for n in ((c, "label") if c == "signature" else (c,))],
           "methylation_expression": example.EXPRESSION_COLUMNS}
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import tool_tables  # noqa: E402
for table, rules in tool_tables.read(REPO / "assets")["columns"].items():      # a column no report shows has no meaning to tell
    check(f"26 {table}: the columns the report never shows are columns of the tool", set(rules["never"]["names"]) <= set(written[table]))
    written[table] = [n for n in written[table] if n not in rules["never"]["names"]]
check("26 the tables of the report that read a table of the multiome tool are the ones described",
      sorted(by_table) == sorted(written)
      and sorted(t["id"] for t in cfg.tables if t["tab"] == "methylation"
                 and t["id"] not in ("methylation_classifiers", "sparsh_class", "outside_classifiers")
                 and not cfg.forms.get(t["id"], {}).get("panel_of")) == sorted(written),
      sorted(by_table))
for table, header in sorted(written.items()):
    listed = sorted(cfg.columns.get(table, []), key=lambda c: c["order"])
    check(f"26 {table}: every column of the tool's file, in its order, under its own name",
          [c["column"] for c in listed] == list(header) == [c["label"] for c in listed]
          and sorted(header) == sorted(r["column"] for r in by_table.get(table, [])), [c["column"] for c in listed])
    check(f"26 {table}: every meaning opens in one of the four ways, and names file and line where "
          f"the tool has words",
          all(c["meaning"].startswith(("The tool's own words (", "The tool gives a label only (",
                                       "The tool describes the value where it is given, not as a "
                                       "column of this table (",
                                       "The tool gives no description of this column."))
              for c in listed)
          and all((":" in r["source"]) for r in by_table.get(table, [])))
    check(f"26 {table}: a column that carries a stated value is not printed in the final report",
          not [c["column"] for c in listed if c["final"] and "stated" in c["column"]])
check("26 the words were read at the pin of the tool",
      {r["commit"] for r in described} == {meanings.pinned_commit(REPO / "assets", "sparsh_multiome")[:12]},
      {r["commit"] for r in described})
with tempfile.TemporaryDirectory(prefix="addon_meanings_") as tmp_dir:
    import shutil  # noqa: E402

    def copy_assets(name):
        folder = Path(tmp_dir) / name
        folder.mkdir()
        for file_name in ("report_columns.tsv", "addon_column_descriptions.tsv", "sparsh_multiome_pin.tsv"):
            shutil.copy(REPO / "assets" / file_name, folder / file_name)
        return folder

    def change(folder, file_name, old, new):
        text = (folder / file_name).read_text()
        assert text.count(old) >= 1, (file_name, old)
        (folder / file_name).write_text(text.replace(old, new, 1))

    one = by_table["methylation_expression"][2]
    folder = copy_assets("meaning")
    change(folder, "report_columns.tsv", meanings.meaning_of(one), "A meaning written by hand.")
    done = run(REPO / "tools" / "addon_column_meanings.py", "--check", "--assets", folder)
    check("26 a meaning changed by hand fails the check, which names the column",
          done[0] == 1 and f"methylation_expression.{one['column']}" in done[2], done[2])
    done = run(REPO / "tools" / "addon_column_meanings.py", "--write", "--assets", folder)
    check("26 --write puts the tool's words back, and nothing else changes",
          done[0] == 0 and "1 written" in done[1]
          and (folder / "report_columns.tsv").read_bytes() == (REPO / "assets" / "report_columns.tsv").read_bytes(),
          done[1] + done[2])
    folder = copy_assets("pin")
    pin = meanings.pinned_commit(REPO / "assets", "sparsh_multiome")
    change(folder, "sparsh_multiome_pin.tsv", pin, "0" * 40)
    done = run(REPO / "tools" / "addon_column_meanings.py", "--check", "--assets", folder)
    check("26 words read at a commit that is not the pin are refused: they are collected again",
          done[0] == 2 and "collect the tool's words again at the pin" in done[2], done[2])
    folder = copy_assets("lacking")
    line = next(ln for ln in (folder / "addon_column_descriptions.tsv").read_text().split("\n")
                if f"\tmethylation_expression\t{one['column']}\t" in ln)
    change(folder, "addon_column_descriptions.tsv", line + "\n", "")
    done = run(REPO / "tools" / "addon_column_meanings.py", "--check", "--assets", folder)
    check("26 a column of such a table without words of the tool is refused",
          done[0] == 2 and "has no row in addon_column_descriptions.tsv" in done[2], done[2])
    folder = copy_assets("unlisted")
    line = next(ln for ln in (folder / "report_columns.tsv").read_text().split("\n")
                if ln.startswith(f"methylation_expression\t{one['column']}\t"))
    change(folder, "report_columns.tsv", line + "\n", "")
    done = run(REPO / "tools" / "addon_column_meanings.py", "--check", "--assets", folder)
    check("26 a described column that the columns table does not list is refused",
          done[0] == 2 and f"no row for methylation_expression.{one['column']}" in done[2],
          done[2])
    folder = copy_assets("form")
    change(folder, "addon_column_descriptions.tsv", f"\tmethylation_expression\t{one['column']}\t{one['describes']}\t",
           f"\tmethylation_expression\t{one['column']}\tsomething\t")
    done = run(REPO / "tools" / "addon_column_meanings.py", "--check", "--assets", folder)
    check("26 a row that does not say what the tool's words describe is refused",
          done[0] == 2 and "describes is one of" in done[2], done[2])

# the pipeline's own tables: a full commit id in each pin, a well-formed checksum table
real = REPO / "assets"
for pin in sorted(real.glob("*_pin.tsv")):
    rows = [ln.rstrip("\n").split("\t") for ln in open(pin) if ln.strip() and not ln.startswith("#")]
    commits = [r for r in rows[1:] if r[0] == "commit"]
    check(f"the pipeline's {pin.name}: one full commit id", len(commits) == 1 and len(commits[0][2]) == 40, commits)
for tab in sorted(real.glob("*_weights.tsv")):
    rows = [ln.rstrip("\n").split("\t") for ln in open(tab) if ln.strip() and not ln.startswith("#")]
    check(f"the pipeline's {tab.name}: header and well-formed rows",
          rows[0] == ["path", "sha256", "bytes"] and len(rows) > 1
          and all(len(r) == 3 and len(r[1]) == 64 and r[2].isdigit() for r in rows[1:]))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
