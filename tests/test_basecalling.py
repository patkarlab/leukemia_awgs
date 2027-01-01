#!/usr/bin/env python3
"""
test_basecalling.py

How the reads were basecalled, beside the normals (bin/basecalling.py), on made-up heads.

  1. the head      the models, the software, and what has no field of its own; no name of a run, a flow cell, a device or a sample comes out
  2. the files     files that differ are all named; a folder without BAM files stops
  3. the normals   the same model; another software alone is said; another model, or another model for the modified bases, decides; files
                   without a model and a run without normals are not compared
  4. the step      its line in the report's tables, one line for a case, and the stored table of the pipeline is checked before it is read
  5. the command   a real BAM file, from the command line

Usage: python3 tests/test_basecalling.py
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "bin")]
import basecalling as b  # noqa: E402
import cnv_normals  # noqa: E402

PASSES, FAILURES = 0, []
RULES = cnv_normals.read_rules(REPO / "assets" / "normal_admission_rules.tsv", b.RULES)


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def head(model="m@v1", modified="m@v1_5mC@v1", version="1.0", **more):
    said = "runid=SECRETRUN" + (f" basecall_model={model}" if model else "") + (f" modbase_models={modified}" if modified else "")
    return {"RG": [{"ID": "SECRETRUN_m", "DS": said, "PU": "SECRETCELL", "PM": "SECRETDEVICE", "LB": "SECRETSAMPLE", "SM": "SECRETSAMPLE"}],
            "PG": [{"ID": "minknow", "PN": "minknow", "VN": version, **more}, {"ID": "aligner", "PN": "minimap2", "VN": "2.28"}],
            "SQ": [{"SN": "chrA", "LN": 1000}, {"SN": "chrB", "LN": 500}]}


def item(**changed):
    return dict.fromkeys(b.ITEMS, "x") | changed


def heads():
    got = b.of_head(head())
    check("1 the models and the software", (got["basecall_model"], got["modified_model"], got["software"]) == ("m@v1", "m@v1_5mC@v1", "minknow 1.0"), got)
    check("1 the reference", got["reference"] == "2 sequences from chrA, 1,500 bases", got)
    check("1 what is not named stays empty", got["kit"] is None and got["flow_cell_type"] is None and got["target_file"] is None, got)
    got = b.of_head(head(CL="basecaller --kit-name SQK-LSK114 --bed /SECRETSAMPLE/targets.bed FLO-PRO114M"))
    check("1 what a command names", (got["kit"], got["flow_cell_type"], got["target_file"]) == ("SQK-LSK114", "FLO-PRO114M", "targets.bed"), got)
    check("1 nothing that names a sample or a run", "SECRET" not in str(got), got)


def files(tmp):
    one, two = b.of_head(head()), b.of_head(head(model="m@v2"))
    got = b.together([one, one, two])
    check("2 files that differ", got["basecall_model"] == "m@v1 (2 of 3 files); m@v2 (1 of 3 files)" and got["software"] == "minknow 1.0" and got["kit"] == b.NOT_NAMED, got)
    try:
        b.files_of(tmp)
        check("2 an empty folder stops", False)
    except cnv_normals.CnvError as exc:
        check("2 an empty folder stops", "no BAM file" in str(exc))


def normals():
    three = [item(), item(), item()]

    def said(own, of=three):
        verdict, decide, more = b.compare(own, of, RULES)
        return verdict, b.sentence(verdict, decide, more, of)
    check("3 the same", said(item()) == ("the same", "basecalled as the normals were"), said(item()))
    got = said(item(software="y"))
    check("3 another software alone", got == ("the same", "basecalled as the normals were; software: y here, x in the normals"), got)
    for one in ("basecall_model", "modified_model"):
        got = said(item(**{one: "y"}, software="y"))
        check(f"3 another {one}", got[0] == "another" and got[1].startswith(f"not basecalled as the normals were; {b.ITEMS[one]}: y here, x in the normals; software"), got)
    check("3 files of two models are another", said(item(basecall_model="x (1 of 2 files); y (1 of 2 files)"))[0] == "another")
    check("3 no model named", said(item(basecall_model=b.NOT_NAMED)) == ("not compared", "not compared: the files do not name the model"), said(item(basecall_model=b.NOT_NAMED)))
    check("3 a kit that only one side names is not compared", said(item(kit=b.NOT_NAMED))[1] == "basecalled as the normals were")
    check("3 no normals", said(item(), []) == ("not compared", "no normals to compare with"))
    check("3 the rows that decide", [r for r in b.RULES if RULES[r] == "not taken"] == ["other_basecall_model", "other_modified_model"])


def step():
    def rows(name):
        lines = [ln.rstrip("\n").split("\t") for ln in (REPO / "assets" / name).read_text().splitlines() if ln and not ln.startswith("#")]
        return [dict(zip(lines[0], r)) for r in lines[1:]]
    columns = [r["column"] for r in rows("report_columns.tsv") if r["table"] == "basecalling"]
    check("4 every column of the report is written by the step", columns and set(columns) <= set(b.COLUMNS), columns)
    words = {r["value"] for r in rows("report_value_styles.tsv") if r["table"] == "basecalling"}
    check("4 the words of the verdict", words == {b.SAME, b.OTHER, b.NOT_COMPARED}, words)
    top = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("4 the step reads the sequencer's files of every case with a report, and no step reads it",
          re.search(r"BASECALLING\(\s+ENRICHMENT_GATE\.out\.minknow_bams\.filter \{ meta, _reads -> hasCaseReport\(meta\) \}", top) and top.count("BASECALLING.out.table") == 1)
    check("4 the stand-in holds the columns of the tool", b.read_normals(REPO / "tests/refs/server/normals/basecalling.tsv") == [])


def command(tmp):
    import pysam
    (tmp / "reads").mkdir()
    for n in range(2):
        with pysam.AlignmentFile(str(tmp / "reads" / f"{n}.bam"), "wb", header=head()):
            pass
    (tmp / "normals.tsv").write_text("\t".join(b.NORMALS) + "\n" + "\t".join(["1", "m@v1", "m@v1_5mC@v1", "minknow 1.0", *[b.NOT_NAMED] * 2, "2 sequences from chrA, 1,500 bases", b.NOT_NAMED, "2"]) + "\n")
    done = subprocess.run([sys.executable, REPO / "bin/basecalling.py", "--sample", "S", "--reads", tmp / "reads", "--normals", tmp / "normals.tsv", "--rules",
                           REPO / "assets/normal_admission_rules.tsv", "--out", tmp / "out.tsv"], capture_output=True, text=True)
    lines = (tmp / "out.tsv").read_text().splitlines() if not done.returncode else [done.stderr]
    row = dict(zip(lines[0].split("\t"), lines[-1].split("\t")))
    check("5 one line", len(lines) == 2 and row.get("statement") == "basecalled as the normals were" and row.get("files") == "2" and "SECRET" not in str(lines), lines)


def main():
    heads()
    normals()
    step()
    for part in (files, command):
        with tempfile.TemporaryDirectory(prefix="basecalling_") as folder:
            part(Path(folder))
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
