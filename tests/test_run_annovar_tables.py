#!/usr/bin/env python3
"""
test_run_annovar_tables.py

Tests the two annotation steps that the small-variant path takes over from
the targeted pipeline: ANNOVAR (bin/run_annovar_tables.py and its two
modules) and CAVA (its module), with their pins.

ANNOVAR itself is not run here: a stand-in script takes its place, reads
the command it is given and writes a table in ANNOVAR's form. The call
file, the tables and the gene are made up. No patient data.

The script
----------
  1. the protocol                       name:kind in order; a kind that is
                                        not g, f or r, a name without kind,
                                        a name given twice and an empty
                                        protocol are refused
  2. files looked for before the run    a table file that is not there is
                                        named; so are the transcript
                                        sequences of a table by gene, and
                                        the script of ANNOVAR
  3. the command                        that of the targeted pipeline, word
                                        for word
  4. the keyed table                    one row per record; an insertion
                                        and a deletion are keyed by the
                                        record's own position and alleles,
                                        ANNOVAR's own form stands beside
                                        them; "." is kept
  5. a compressed call file             is unpacked for ANNOVAR; the folder
                                        of ANNOVAR's own files is made
  6. the table of tables                one row per file, with bytes and
                                        date
  7. a header that names one column     the copied record is still found
     for the copied record
  8. what stops the script              ANNOVAR ends with an error; it
                                        writes no table; a row carries no
                                        record of the call file
The modules, the parameters and the pins
----------------------------------------
  9. the ANNOVAR step                   calls the script with the build and
                                        the protocol of the run, reads only
                                        the staged folder, waits for the
                                        check, removes ANNOVAR's own files,
                                        has a stub
 10. the check of ANNOVAR's files       compares the staged folder with the
                                        checksum table; has a stub
 11. the checksum table                 lists the script and, for every
                                        table of the run's protocol, its
                                        file (for a table by gene the
                                        transcript sequences too), each
                                        with checksum and size; no path of
                                        the server
 12. the parameters                     folder, table, build and protocol of
                                        ANNOVAR; image, image id and folder
                                        of CAVA; the protocol is one the
                                        script accepts
 13. the CAVA step                      stops when the image is not the
                                        pinned one or a file of the folder
                                        differs from the table of what was
                                        taken over; writes the
                                        configuration from the template;
                                        compares the records in and out;
                                        compresses and indexes; has a stub
 14. the CAVA folder                    the template holds the two places
                                        the step fills in; the files have
                                        the checksums of the table, read
                                        the way the step reads them
"""

import gzip
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "run_annovar_tables.py"
CONFIG = REPO / "nextflow.config"
FILES_TABLE = REPO / "assets" / "annovar_files.tsv"
CAVA_DIR = REPO / "assets" / "cava"
MODULES = REPO / "modules" / "local"
PY = os.environ.get("PYTHON", sys.executable)

PASSES = 0
FAILURES = []

PROTOCOL = "tabA:g,tabB:f"
BUILD = "bld1"

RECORDS = [  # chrom, pos, ref, alt
    ("chrT", 100, "A", "G"),
    ("chrT", 200, "A", "ATG"),
    ("chrT", 300, "ATG", "A"),
    ("chrU", 50, "C", "T"),
]

# Stands in for table_annovar.pl. It is run by the interpreter given with
# --perl, so it is written in Python.
STAND_IN = r'''
import os, sys
args = sys.argv[1:]
vcf, db = args[0], args[1]
opts = {}
i = 2
while i < len(args):
    if args[i] in ("-remove", "-vcfinput"):
        i += 1
    else:
        opts[args[i]] = args[i + 1]; i += 2
prefix = opts["-out"]
with open(prefix + ".args", "w") as out:
    out.write("\n".join(args) + "\n")
mode = os.environ.get("STAND_IN_MODE", "ok")
if mode == "exit3":
    sys.stderr.write("stand-in: an error of ANNOVAR\n")
    sys.exit(3)
if mode == "nothing":
    sys.exit(0)
names = opts["-protocol"].split(",")
kinds = opts["-operation"].split(",")
answers = []
for name, kind in zip(names, kinds):
    answers += (["Func." + name, "Gene." + name] if kind == "g" else [name])
other = ["Otherinfo%d" % n for n in range(1, 12)]
if mode == "one_column":
    other = ["Otherinfo"]
with open("%s.%s_multianno.txt" % (prefix, opts["-buildver"]), "w") as out:
    out.write("\t".join(["Chr", "Start", "End", "Ref", "Alt"] + answers + other) + "\n")
    number = 0
    for line in open(vcf):
        if line.startswith("#"):
            continue
        number += 1
        chrom, pos, ident, ref, alt, qual, flt, info = line.rstrip("\n").split("\t")[:8]
        pos = int(pos)
        if len(ref) == len(alt):
            own = [chrom, pos, pos + len(ref) - 1, ref, alt]
        elif len(ref) < len(alt):
            own = [chrom, pos, pos, "-", alt[1:]]
        else:
            own = [chrom, pos + 1, pos + len(ref) - 1, ref[1:], "-"]
        cells = []
        for name, kind in zip(names, kinds):
            cells += (["exonic", "GENEA"] if kind == "g" else ["."])
        copied = [chrom, str(pos), ident, ref, alt, qual, flt, info]
        if mode == "lost" and number == 2:
            copied[0] = "chrOther"
        out.write("\t".join([str(c) for c in own] + cells + ["0.5", ".", "."] + copied) + "\n")
'''


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def load_script():
    spec = importlib.util.spec_from_file_location("run_annovar_tables", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def setup(folder, tables=(("tabA", "g"), ("tabB", "f")), leave_out=(), compressed=False):
    """A stand-in ANNOVAR folder, a folder of tables and a call file."""
    folder = Path(folder)
    annovar = folder / "annovar"
    db = annovar / "humandb"
    db.mkdir(parents=True)
    (annovar / "table_annovar.pl").write_text(STAND_IN)
    for name, kind in tables:
        files = ["%s_%s.txt" % (BUILD, name)]
        if kind == "g":
            files.append("%s_%sMrna.fa" % (BUILD, name))
        for file_name in files:
            if file_name not in leave_out:
                (db / file_name).write_text("constructed\n")
    lines = ["##fileformat=VCFv4.2", "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO"]
    lines += ["%s\t%d\t.\t%s\t%s\t.\t.\tN_CALLED=1" % record for record in RECORDS]
    text = "\n".join(lines) + "\n"
    if compressed:
        vcf = folder / "calls.vcf.gz"
        with gzip.open(vcf, "wt") as out:
            out.write(text)
    else:
        vcf = folder / "calls.vcf"
        vcf.write_text(text)
    return annovar, db, vcf


def run(folder, annovar, db, vcf, protocol=PROTOCOL, mode="ok", prefix="own_files/case"):
    folder = Path(folder)
    env = dict(os.environ, STAND_IN_MODE=mode)
    done = subprocess.run(
        [PY, str(SCRIPT), "--vcf", str(vcf), "--annovar-dir", str(annovar), "--db", str(db),
         "--build", BUILD, "--protocol", protocol, "--out-prefix", prefix,
         "--out-table", "case.annovar.tsv", "--out-tables", "case.annovar_tables.tsv",
         "--perl", PY],
        capture_output=True, text=True, cwd=folder, env=env)
    table = folder / "case.annovar.tsv"
    rows = []
    if table.is_file():
        lines = table.read_text().splitlines()
        if lines:
            names = lines[0].split("\t")
            rows = [dict(zip(names, line.split("\t"))) for line in lines[1:]]
    return {"code": done.returncode, "stderr": done.stderr, "rows": rows, "folder": folder}


def parameter(name):
    found = re.search(r"^\s*%s\s*=\s*(['\"])(.*?)\1\s*$" % re.escape(name),
                      CONFIG.read_text(), re.M)
    return found.group(2) if found else None


def main():
    script = load_script()

    print("The script")
    refused = []
    for text in ("tabA:x", "tabA", "tabA:g,tabA:f", ""):
        try:
            script.parse_protocol(text)
        except script.AnnovarError:
            refused.append(text)
    check("1 the protocol is name:kind in order; a wrong kind, a name without kind, a name "
          "given twice and an empty protocol are refused",
          script.parse_protocol("tabA:g, tabB:f,tabC:r") == [("tabA", "g"), ("tabB", "f"),
                                                             ("tabC", "r")]
          and refused == ["tabA:x", "tabA", "tabA:g,tabA:f", ""], str(refused))

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        missing = {}
        for label, leave_out in (("table", ("%s_tabB.txt" % BUILD,)),
                                 ("sequences", ("%s_tabAMrna.fa" % BUILD,))):
            annovar, db, vcf = setup(tmp / label, leave_out=leave_out)
            missing[label] = (run(tmp / label, annovar, db, vcf), leave_out[0])
        annovar, db, vcf = setup(tmp / "script")
        (annovar / "table_annovar.pl").unlink()
        no_script = run(tmp / "script", annovar, db, vcf)
        check("2 a table file that is not there is named before ANNOVAR is started; so are "
              "the transcript sequences of a table by gene, and ANNOVAR's script",
              all(result["code"] == 1 and name in result["stderr"]
                  and not (result["folder"] / "own_files" / "case.args").exists()
                  for result, name in missing.values())
              and no_script["code"] == 1 and "table_annovar.pl" in no_script["stderr"],
              " | ".join(r["stderr"] for r, _ in missing.values()) + no_script["stderr"])

        annovar, db, vcf = setup(tmp / "ok")
        ok = run(tmp / "ok", annovar, db, vcf)
        args_file = tmp / "ok" / "own_files" / "case.args"
        args = args_file.read_text().splitlines() if args_file.is_file() else []
        check("3 the command is that of the targeted pipeline, word for word",
              ok["code"] == 0
              and args == [str(vcf), str(db), "-buildver", BUILD, "-out", "own_files/case",
                           "-remove", "-protocol", "tabA,tabB", "-operation", "g,f",
                           "-nastring", ".", "-vcfinput"], ok["stderr"] + str(args))

        keys = [(r.get("chrom"), r.get("pos"), r.get("ref"), r.get("alt")) for r in ok["rows"]]
        own = [(r.get("annovar_Start"), r.get("annovar_End"), r.get("annovar_Ref"),
                r.get("annovar_Alt")) for r in ok["rows"]]
        check("4 one row per record, keyed by the record's own position and alleles; "
              "ANNOVAR's own form of an insertion and a deletion stands beside them; '.' is "
              "kept",
              keys == [(c, str(p), r, a) for c, p, r, a in RECORDS]
              and own == [("100", "100", "A", "G"), ("200", "200", "-", "TG"),
                          ("301", "302", "TG", "-"), ("50", "50", "C", "T")]
              and all(r.get("Func.tabA") == "exonic" and r.get("Gene.tabA") == "GENEA"
                      and r.get("tabB") == "." for r in ok["rows"])
              and not any(name.startswith("Otherinfo") for name in ok["rows"][0]),
              str(keys) + str(own))

        annovar, db, vcf = setup(tmp / "gz", compressed=True)
        packed = run(tmp / "gz", annovar, db, vcf)
        args_file = tmp / "gz" / "own_files" / "case.args"
        given = args_file.read_text().splitlines()[0] if args_file.is_file() else ""
        check("5 a compressed call file is unpacked for ANNOVAR, in the folder of ANNOVAR's "
              "own files, which the script makes",
              packed["code"] == 0 and len(packed["rows"]) == len(RECORDS)
              and given.endswith("own_files/calls.vcf") and Path(given).is_file(),
              packed["stderr"] + given)

        listed = [line.split("\t") for line in
                  (tmp / "ok" / "case.annovar_tables.tsv").read_text().splitlines()]
        check("6 the table of tables has one row per file, with bytes and date",
              listed[0] == ["table", "kind", "file", "bytes", "last_changed"]
              and [row[:4] for row in listed[1:]]
              == [["tabA", "g", "%s_tabA.txt" % BUILD, "12"],
                  ["tabA", "g", "%s_tabAMrna.fa" % BUILD, "12"],
                  ["tabB", "f", "%s_tabB.txt" % BUILD, "12"]]
              and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", row[4]) for row in listed[1:]),
              str(listed))

        annovar, db, vcf = setup(tmp / "one")
        one = run(tmp / "one", annovar, db, vcf, mode="one_column")
        check("7 with a header that names one column for the copied record, the record is "
              "still found",
              one["code"] == 0
              and [(r.get("pos"), r.get("ref"), r.get("alt")) for r in one["rows"]]
              == [(str(p), r, a) for _, p, r, a in RECORDS], one["stderr"])

        stops = {}
        for mode in ("exit3", "nothing", "lost"):
            annovar, db, vcf = setup(tmp / mode)
            stops[mode] = run(tmp / mode, annovar, db, vcf, mode=mode)
        check("8 the script stops when ANNOVAR ends with an error, writes no table, or a row "
              "carries no record of the call file",
              all(result["code"] == 1 and "ERROR" in result["stderr"]
                  for result in stops.values())
              and "exit 3" in stops["exit3"]["stderr"]
              and "1 of 4 rows" in stops["lost"]["stderr"],
              " | ".join(result["stderr"][-200:] for result in stops.values()))

    print("The modules, the parameters and the pins")
    step = (MODULES / "annovar_small_variants.nf").read_text() \
        if (MODULES / "annovar_small_variants.nf").is_file() else ""
    check("9 the ANNOVAR step calls the script with the build and the protocol of the run, "
          "reads only the staged folder, waits for the check, removes ANNOVAR's own files "
          "and has a stub",
          "run_annovar_tables.py" in step and "${params.annovar_build}" in step
          and "'${params.annovar_protocol}'" in step
          and "stageAs: 'annovar/*'" in step and "stageAs: 'annovar/humandb/*'" in step
          and "--annovar-dir annovar" in step and "annovar/humandb" in step
          and re.search(r"path\s+checked", step) is not None
          and "rm -rf annovar_run" in step and "stub:" in step and "versions.yml" in step
          and "/goast" not in step)

    probe = (MODULES / "check_annovar_files.nf").read_text() \
        if (MODULES / "check_annovar_files.nf").is_file() else ""
    check("10 the check compares the staged folder with the checksum table and has a stub",
          "check_resource_files.py --folder annovar --table ${files_table}" in probe
          and "stageAs: 'annovar/*'" in probe and "stageAs: 'annovar/humandb/*'" in probe
          and "stub:" in probe and "versions.yml" in probe)

    protocol = parameter("annovar_protocol") or ""
    build = parameter("annovar_build") or ""
    try:
        tables = script.parse_protocol(protocol)
    except script.AnnovarError:
        tables = []
    rows = {}
    notes = []
    if FILES_TABLE.is_file():
        lines = FILES_TABLE.read_text().splitlines()
        notes = [line for line in lines if line.startswith("#")]
        body = [line.split("\t") for line in lines if line and not line.startswith("#")]
        rows = {cells[0]: cells[1:] for cells in body[1:]} if body else {}
    wanted = ["table_annovar.pl"]
    for name, kind in tables:
        wanted.append("humandb/%s_%s.txt" % (build, name))
        if kind == "g":
            wanted.append("humandb/%s_%sMrna.fa" % (build, name))
    check("11 the checksum table lists ANNOVAR's script and the file of every table of the "
          "run's protocol, each with checksum and size, and no path of the server",
          bool(tables) and bool(notes) and all(path in rows for path in wanted)
          and all(len(cells) == 2 and re.fullmatch(r"[0-9a-f]{64}", cells[0])
                  and cells[1].isdigit() and int(cells[1]) > 0 for cells in rows.values())
          and not any(path.startswith("/") for path in rows)
          and "/goast" not in FILES_TABLE.read_text(),
          "missing: " + ", ".join(path for path in wanted if path not in rows))

    check("12 the parameters of the run: folder, table, build and protocol of ANNOVAR; "
          "image, image id and folder of CAVA",
          bool(parameter("annovar_dir"))
          and parameter("annovar_files_table") == "${projectDir}/assets/annovar_files.tsv"
          and bool(build) and len(tables) >= 1
          and bool(parameter("cava_image"))
          and re.fullmatch(r"sha256:[0-9a-f]{64}", parameter("cava_image_id") or "") is not None
          and parameter("cava_dir") == "${projectDir}/assets/cava",
          "protocol '%s'" % protocol)

    cava = (MODULES / "cava_small_variants.nf").read_text() \
        if (MODULES / "cava_small_variants.nf").is_file() else ""
    md5_line = "awk -F'\\\\t' '{print \\$3 \"  \" \\$1}'"
    check("13 the CAVA step stops when the image is not the pinned one or a file differs "
          "from the table of what was taken over, writes the configuration from the "
          "template, compares the records in and out, compresses, indexes and has a stub",
          "docker image inspect" in cava and "${params.cava_image_id}" in cava
          and "TAKEN_OVER.tsv" in cava and md5_line in cava and "md5sum --quiet -c" in cava
          and "__REFERENCE__" in cava and "__CATALOG__" in cava
          and "cava_config.template.txt" in cava
          and "cava -c cava_config.txt" in cava and 'if [ "\\$n_in" != "\\$n_out" ]' in cava
          and "bgzip" in cava and "tabix" in cava and "stub:" in cava
          and "versions.yml" in cava)

    template = (CAVA_DIR / "cava_config.template.txt").read_text() \
        if (CAVA_DIR / "cava_config.template.txt").is_file() else ""
    taken = CAVA_DIR / "TAKEN_OVER.tsv"
    listed, differ = [], []
    if taken.is_file():
        body = [line.split("\t") for line in taken.read_text().splitlines()
                if line and not line.startswith("#")][1:]
        for cells in body:
            listed.append(cells[0])
            path = CAVA_DIR / cells[0]
            if not path.is_file() or hashlib.md5(path.read_bytes()).hexdigest() != cells[2]:
                differ.append(cells[0])
    catalogues = [name for name in listed if name.endswith(".gz")]
    check("14 the template holds the two places the step fills in; the files of the folder "
          "have the checksums of the table, read the way the step reads them, and one of "
          "them is the catalogue",
          "@reference = __REFERENCE__\n" in template
          and "@ensembl = __CATALOG__\n" in template
          and len(listed) >= 2 and not differ and len(catalogues) == 1
          and "cava_config.template.txt" in listed, "differ: " + ", ".join(differ))
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
