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
the report of a case
 22. the classifier's page of the sample stands alone; each step writes the
     index that names the row of its status table the page belongs to, and
     names the call, its level and its score for the status row; the
     workflow hands the report the status row, the class table and the page
     of each add-on, and the markers
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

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
      all(part in pileup for part in ("samtools view -u -F 0x900", "samtools reset", "samtools fastq -@ 4 -T MM,ML,MN",
                                      "-ax map-ont -y", "samtools sort")))
check("16 the records are counted before and after", pileup.count("samtools view -c -@ 4 -F 0x900") == 2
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
      "its copy number step is not run" in classify and '--tool-options    "${asked}"' in classify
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
      and "\\$predictions_arg" in module.split("run_bam.py")[1].split("--out_dir")[0])
check("19 what was done is on the status row and in the versions file",
      '--tool-options    "${copy_number_note}; \\$predictions_note' in module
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

# 20. one pileup for both tools
check("20 the classifier's step keeps its alignment only for a multiome step that reads the same pileup",
      "def keep_alignment = (params.sparsh_multiome && params.methylation_shared_pileup) ? 'yes' : 'no'" in pileup
      and 'if [ "${keep_alignment}" = "yes" ]; then' in pileup
      and "mv ${meta.id}.grch37.bam ${meta.id}.grch37.bam.bai ${meta.id}.sparsh_input/" in pileup
      and pileup.count("rm ${meta.id}.grch37.bam ${meta.id}.grch37.bam.bai") == 1
      and pileup.index("gzip ${meta.id}.sparsh_input/${meta.id}_pileup.bed") < pileup.index('if [ "${keep_alignment}"'))
check("20 and says so in its versions file", "sparsh alignment kept for the multiome add-on: ${keep_alignment}" in pileup)
check("20 the folder is an input of the multiome step, with the placeholder, apart from the other placeholder",
      "path(shared, stageAs: 'shared_pileup/*')" in module
      and "shared.toString().tokenize('/').last() == 'NO_FILE' ? '' : \"${shared}\"" in module)
check("20 the tool's own pileup of the hg38 alignment unless both the pileup and its alignment are there",
      'input_args="--bam ${bam} --bam_build hg38 --reference ${params.hg38_fasta}"' in module
      and 'if [ -n "${shared_folder}" ] && [ -s "${shared_folder}/${meta.id}_pileup.bed.gz" ] '
          '&& [ -s "${shared_folder}/${meta.id}.grch37.bam" ]; then' in module
      and 'input_args="--bam ${shared_folder}/${meta.id}.grch37.bam --bam_build hg19 --reference ${shared_reference} '
          '--modkit_pileup ${shared_folder}/${meta.id}_pileup.bed.gz"' in module
      and "\\$input_args" in module.split("run_bam.py")[1].split("--out_dir")[0]
      and "--bam_build    hg38" not in module)
check("20 the reference of the shared alignment is the classifier's",
      'def shared_reference = "${params.sparsh_resources}/${params.sparsh_reference}"' in module)
check("20 which pileup was read is on the status row and in the versions file",
      '--tool-options    "${copy_number_note}; \\$predictions_note; \\$pileup_note"' in module
      and "sparsh_multiome pileup: \\$pileup_word" in module
      and module.count("pileup_note=") == 2 and module.count("pileup_word=") == 2)
check("20 the workflow hands the folder over only when both run and the parameter says so",
      "ch_shared_pileup = (params.sparsh && params.methylation_shared_pileup)\n"
      "            ? SPARSH_PILEUP.out.input.map { meta, gate, folder -> [meta, folder] }\n" in workflow
      and "HG38_TRACK.out.hg38_bam_bai.join(ch_shared_pileup).join(ch_classifier_results)" in workflow)
check("20 the parameter is on unless a run turns it off",
      [ln.split("=")[1].strip() for ln in config.splitlines()
       if ln.strip().startswith("methylation_shared_pileup")] == ["true"])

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
      and "> ${meta.id}.sparsh_multiome/${meta.id}.expr_report.pages.tsv" in module)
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
      "methylation_status      : params.sparsh_multiome ? SPARSH_MULTIOME.out.status : Channel.empty()," in handed
      and "sparsh_status           : params.sparsh ? SPARSH.out.status : Channel.empty()," in handed
      and all(f"{kind} " in handed for kind in ("methylation_class", "methylation_markers", "methylation_page",
                                                "sparsh_class", "sparsh_page"))
      and "filesEnding(files, '.expr_report.html') + filesEnding(files, '.expr_report.pages.tsv')" in handed
      and "filesEnding(files, '.report.html') + filesEnding(files, '.report.pages.tsv')" in handed)
check("22 and reads the folders of the two tools only where their switches are on",
      "def multiome_files   = params.sparsh_multiome\n" in workflow and "def classifier_files = params.sparsh\n" in workflow)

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
