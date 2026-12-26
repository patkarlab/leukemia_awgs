#!/usr/bin/env python3
"""
test_server_paths.py

bin/server_paths.py on a made-up folder: which text counts as a path of the
machine, what a path becomes, which files are rewritten, and what the gate
says. Every name and every path here is made up.

  1. a path inside the folder becomes the path from the folder; any other
     keeps its last name; the file is still what it was (JSON still parses)
  2. gzip-compressed text is rewritten and still unpacks
  3. what is no path of the machine is left: an address, a path that is not
     absolute, an absolute path whose first folder no place of the run has
  4. --location adds a place; a link of the working folder adds where it leads
  5. a file that is never rewritten, and a file that is no text, keep their
     path: --strip names them and the gate fails on them
  6. the gate: exit 0 on a clean folder, exit 1 otherwise; neither the
     messages nor the table repeat a path
  7. a zip archive is searched member by member, arrays of text too
  8. a path of the machine that is not of the run: removed from a file of
     data, counted and left in a page or a script; what has the shape of
     code is not counted there
  9. a page: rewritten when the path stands in the data of a script; left
     when its wording would change, and taken out of the folder with
     --leave-out, which the printed line names
 10. other ways a path is written: escaped slashes, after file://, after
     the letter of an option
"""
import gzip
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "server_paths.py"
PY = os.environ.get("PYTHON", sys.executable)
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL: {name} {detail}")


def run(cwd, *args):
    p = subprocess.run([PY, str(SCRIPT), *map(str, args)], capture_output=True, text=True, cwd=cwd)
    return p.returncode, p.stdout, p.stderr


def table(path):
    lines = Path(path).read_text().splitlines()
    return {ln.split("\t")[0]: dict(zip(lines[0].split("\t"), ln.split("\t"))) for ln in lines[1:]}


with tempfile.TemporaryDirectory() as tmp:
    top = Path(tmp).resolve()
    work = top / "task"
    out = work / "RESULTS"
    (out / "S1").mkdir(parents=True)
    here = str(out)                       # the folder as the tool would write it into its files
    elsewhere = str(top / "inputs" / "S1.reads.bam")
    made_up_root = "/made_up_root_of_no_machine"

    record = {"own_table": f"{here}/S1/S1.table.tsv", "reads": elsewhere, "folder": here,
              "address": "https://example.org/home/page.html", "relative": "reads/tmp/S1.bam",
              "not_here": f"{made_up_root}/tool/weights.bin", "number": 41.5}
    (out / "S1" / "S1.summary.json").write_text(json.dumps(record, indent=1) + "\n")
    (out / "list.tsv").write_text(f"sample\tfile\nS1\t{elsewhere}\n")
    with gzip.open(out / "S1" / "S1.notes.tsv.gz", "wt") as fh:
        fh.write(f"note\nwritten to {here}/S1/S1.notes.tsv.gz, read from {elsewhere}.\n")
    (out / "clean.txt").write_text("nothing of the machine here; and/or, km/h, a/b/c\n")
    (out / "S1" / "S1.page.html").write_text(f"<html><body data-from=\"{elsewhere}\">page</body></html>\n")
    (out / "blob.bin").write_bytes(b"\0\1\2" + elsewhere.encode() + b"\0\3")
    with zipfile.ZipFile(out / "arrays.npz", "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("first.npy", b"\x93NUMPY " + (elsewhere + " ").encode() * 40)
        archive.writestr("second.npy", (" " + elsewhere + " ").encode("utf-32-le"))

    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--never-edit", "*.page.html", "--report", "strip.tsv")
    rows = table(work / "strip.tsv")
    got = json.loads((out / "S1" / "S1.summary.json").read_text())
    check("1 a path inside the folder is the path from the folder", got["own_table"] == "S1/S1.table.tsv", got["own_table"])
    check("1 the folder itself is '.'", got["folder"] == ".", got["folder"])
    check("1 any other path keeps its last name", got["reads"] == "S1.reads.bam", got["reads"])
    check("1 the table counts what was found and removed",
          rows["S1/S1.summary.json"]["paths_found"] == "3" and rows["S1/S1.summary.json"]["paths_removed"] == "3"
          and rows["S1/S1.summary.json"]["state"] == "paths removed", rows["S1/S1.summary.json"])
    check("1 a tab-separated list", (out / "list.tsv").read_text() == "sample\tfile\nS1\tS1.reads.bam\n")
    with gzip.open(out / "S1" / "S1.notes.tsv.gz", "rt") as fh:
        notes = fh.read()
    check("2 gzip text is rewritten and still unpacks; a full stop after a path is kept",
          notes == "note\nwritten to S1/S1.notes.tsv.gz, read from S1.reads.bam.\n"
          and rows["S1/S1.notes.tsv.gz"]["kind"] == "gzip text", notes)
    check("3 an address, a path that is not absolute and other numbers are left",
          got["address"] == record["address"] and got["relative"] == record["relative"] and got["number"] == 41.5, got)
    check("3 an absolute path whose first folder no place of the run has is left", got["not_here"] == record["not_here"])
    check("3 a file without a path is not rewritten",
          rows["clean.txt"]["state"] == "no path" and "and/or, km/h, a/b/c" in (out / "clean.txt").read_text())
    check("5 a file that is never rewritten keeps its text and is named",
          elsewhere in (out / "S1" / "S1.page.html").read_text() and rows["S1/S1.page.html"]["kind"] == "page"
          and rows["S1/S1.page.html"]["state"].startswith("holds a path: never rewritten"), rows["S1/S1.page.html"])
    check("5 a file that is no text keeps its bytes and is named",
          elsewhere.encode() in (out / "blob.bin").read_bytes()
          and rows["blob.bin"]["kind"] == "other" and rows["blob.bin"]["state"].startswith("holds a path: not text"),
          rows["blob.bin"])
    check("7 a zip archive is searched member by member, an array of text in its four-byte form too",
          int(rows["arrays.npz"]["paths_found"]) >= 41, rows["arrays.npz"])
    check("5 --strip ends without an error and says how many files still hold a path",
          rc == 0 and "removed from 3 of 7 file(s)" in text and "left out: no file" in text
          and "still holding one: 3 file(s)" in text, text + err)
    check("6 no message and no table repeats a path", str(top) not in text + err + (work / "strip.tsv").read_text())

    rc, text, err = run(work, "--folder", "RESULTS", "--check", "--report", "check.tsv")
    check("6 the gate fails on what is left and names the files",
          rc == 1 and all(name in err for name in ("S1/S1.page.html", "blob.bin", "arrays.npz"))
          and "S1/S1.summary.json" not in err and str(top) not in text + err, err)
    check("6 the gate changes nothing", elsewhere in (out / "S1" / "S1.page.html").read_text())
    for name in ("S1/S1.page.html", "blob.bin", "arrays.npz"):
        (out / name).unlink()
    rc, text, err = run(work, "--folder", "RESULTS", "--check", "--report", "check.tsv")
    check("6 the gate passes a folder without a path", rc == 0 and "found in 0 of 4 file(s)" in text, text + err)

    # 4. places named by the step, and where a link of the working folder leads
    (out / "S1" / "S1.summary.json").write_text(json.dumps({"weights": f"{made_up_root}/tool/weights.bin"}) + "\n")
    rc, text, err = run(work, "--folder", "RESULTS", "--check", "--location", f"{made_up_root}/tool", "--report", "check.tsv")
    check("4 --location adds a place", rc == 1 and "S1/S1.summary.json: 1 path(s)" in err, err)
    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--location", f"{made_up_root}/tool", "--report", "strip.tsv")
    check("4 and its paths are removed",
          json.loads((out / "S1" / "S1.summary.json").read_text()) == {"weights": "weights.bin"})
    (work / "staged").mkdir()
    (work / "staged" / "reads.bam").symlink_to("/made_up_store_of_no_machine/run_7/reads.bam")
    (out / "S1" / "S1.summary.json").write_text(json.dumps({"reads": "/made_up_store_of_no_machine/run_7/reads.bam"}) + "\n")
    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--report", "strip.tsv")
    check("4 a link in a folder of the working folder adds where it leads",
          json.loads((out / "S1" / "S1.summary.json").read_text()) == {"reads": "reads.bam"})
    (work / "staged" / "reads.bam").unlink()

    # 8. of the machine, not of the run: the first folder of a place of the run, another second folder
    other = f"/{top.parts[1]}/made_up_other_place/weights.bin"
    (out / "S1" / "S1.summary.json").write_text(json.dumps({"weights": other}) + "\n")
    (out / "S1" / "S1.code.R").write_text(f'weights <- "{other}"\nfound <- grepl(/{top.parts[1]}/g, x)\n')
    (out / "S1" / "S1.view.html").write_text(
        f"<html><body><p>view</p><script>var w = \"{other}\"; var t = /{top.parts[1]}/gi.test(w);</script></body></html>\n")
    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--report", "strip.tsv")
    rows = table(work / "strip.tsv")
    check("8 removed from a file of data",
          json.loads((out / "S1" / "S1.summary.json").read_text()) == {"weights": "weights.bin"}, rows["S1/S1.summary.json"])
    check("8 counted and left in a script; the shape of code is not counted",
          other in (out / "S1" / "S1.code.R").read_text() and rows["S1/S1.code.R"]["kind"] == "script"
          and rows["S1/S1.code.R"]["paths_found"] == "1" and rows["S1/S1.code.R"]["paths_removed"] == "0"
          and rows["S1/S1.code.R"]["state"] == "holds a path: not of this run, in a script, left as it is", rows["S1/S1.code.R"])
    check("8 counted and left in a page; the shape of code is not counted",
          other in (out / "S1" / "S1.view.html").read_text() and rows["S1/S1.view.html"]["paths_found"] == "1"
          and rows["S1/S1.view.html"]["state"] == "holds a path: not of this run, in a page, left as it is", rows["S1/S1.view.html"])
    (out / "S1" / "S1.code.R").unlink()

    # 9. a page: the data of a script is rewritten; the wording is not
    script_only = f"<html><body><p title=\"t\">view of S1</p><script>var d = {{\"reads\": \"{elsewhere}\"}};</script></body></html>\n"
    worded = f"<html><body><p>read from {elsewhere}</p><script>var d = {{\"reads\": \"{elsewhere}\"}};</script></body></html>\n"
    (out / "S1" / "S1.view.html").write_text(script_only)
    (out / "S1_list.html").write_text(worded)
    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--report", "strip.tsv")
    rows = table(work / "strip.tsv")
    check("9 a path in the data of a script is removed; the rest of the page is as it was",
          (out / "S1" / "S1.view.html").read_text() == script_only.replace(elsewhere, "S1.reads.bam")
          and rows["S1/S1.view.html"]["state"] == "paths removed", rows["S1/S1.view.html"])
    check("9 a page whose wording would change is left as it is",
          (out / "S1_list.html").read_text() == worded and rows["S1_list.html"]["paths_removed"] == "0"
          and rows["S1_list.html"]["state"] == "holds a path: in the wording of the page, left as it is", rows["S1_list.html"])
    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--leave-out", "*_list.html", "--report", "strip.tsv")
    rows = table(work / "strip.tsv")
    check("9 --leave-out takes it out of the folder; the table and the line say so",
          not (out / "S1_list.html").exists() and rows["S1_list.html"]["state"] == "left out: in the wording of the page"
          and "left out: S1_list.html" in text and "still holding one: 0 file(s)" in text, text + str(rows["S1_list.html"]))
    rc, text, err = run(work, "--folder", "RESULTS", "--check", "--report", "check.tsv")
    check("9 and the gate then passes", rc == 0, text + err)
    (out / "S1_list.html").write_text(script_only)
    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--leave-out", "*_list.html", "--report", "strip.tsv")
    check("9 --leave-out keeps a page whose paths could be removed",
          (out / "S1_list.html").read_text() == script_only.replace(elsewhere, "S1.reads.bam") and "left out: no file" in text, text)

    # 10. other ways a path is written
    escaped = elsewhere.replace("/", "\\/")
    (out / "ways.txt").write_text(f'{{"reads":"{escaped}"}}\nopened file://{elsewhere} with -o{here}/S1/S1.out.tsv\n')
    rc, text, err = run(work, "--folder", "RESULTS", "--strip", "--report", "strip.tsv")
    rows = table(work / "strip.tsv")
    check("10 escaped slashes, file:// and the letter of an option",
          (out / "ways.txt").read_text() == '{"reads":"S1.reads.bam"}\nopened file://S1.reads.bam with -oS1/S1.out.tsv\n'
          and rows["ways.txt"]["paths_found"] == "3", (out / "ways.txt").read_text() + str(rows["ways.txt"]))

    rc, text, err = run(work, "--folder", "NO_SUCH_FOLDER", "--check", "--report", "check.tsv")
    check("a folder that is not there: an error", rc != 0 and "is not a folder" in err, err)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
