#!/usr/bin/env python3
"""
test_augment_sv_support.py

Tests bin/augment_sv_support.py, the step that writes beside every row of the
annotated table the reads each caller gave it. Three ways of finding a
caller's record are tested on the same constructed files:

  by position      the nearest record of the caller within the tolerance of
                   the row's position, whatever it describes (every panel
                   without the two switches);
  --match-type     the same search, for a record of the row's own kind;
  --merged         the caller's records that the merge put into the row,
                   read from FORMAT/CO of the merged file.

Every record is constructed here on made-up positions. None is a patient's.

Two faults the options answer
-----------------------------
  A. Two rows stand at the same two positions: a deletion several callers
     report on many reads, and an inversion on a few. By position the
     inversion row shows the deletion's reads and its confirmation.
  B. The row's position is that of one merged record. A caller whose record
     lies further off than the tolerance (the merge joins records some
     hundreds of bases apart) is listed for the row and shows no reads.

By position
-----------
  1. a deletion row                               its callers' deletion records
  2. an inversion row at the same ends            the same records (fault A)
  3. a row whose callers lie 150 bp from it       no reads for them (fault B)
  4. a caller not listed for the row              no value
With --match-type
-----------------
  5. the inversion row                            its own records; not
                                                  confirmed by the deletion
  6. a row labelled an inversion with the         read as a deletion
     strands of a deletion
  7. an insertion row; a row that states no type  by position, as before
  8. a short deletion row beside an insertion     not confirmed by the
     of the confirming method                     insertion
With --merged
-------------
  9. every row                                    the reads of the records
                                                  the merge put into it
 10. several records of one caller in a row       the one with most reads
 11. an insertion written without an END          found by its position
 12. the confirming method                        searched at the merged
                                                  records' positions too
 13. a row that is not in the merged file, and a  searched by position
     merged record that is not in the caller's
     file
 14. a merged file of another run; a caller none  the step stops
     of whose merged records is in its file
The records as they are read
----------------------------
 15. a breakend by its orientation, a typed record by its type
 16. the confirming method's rows by their signs, in either order of the
     ends; a long inserted sequence is an insertion
The wiring
----------
 17. the module takes the merged file and the two switches from the
     workflow, the workflow from the panel block; only aWGS_AL_v2 sets the
     new key; the task names the script it imports

With --orientation-columns
--------------------------
 18. a junction between two chromosomes          each caller's two signs,
                                                  end a of the row first; a
                                                  row written from its other
                                                  end has them turned
 19. strands                                      not changed: the merge
                                                  tool's value stays
 20. a caller read by the direction of its        one strand or opposite
     bracket                                      strands; agrees with a
                                                  caller that states one of
                                                  the two, not with another
 21. typed records                                deletion + -, duplication
                                                  - +, inversion one of two,
                                                  insertion none
 22. several records of one caller in a row      every orientation shown
 23. a caller not in the row; a record that is    said in words; no cell is
     not in the caller's file; a row without      empty
     positions; a row not in the merged file
 24. the lines at the head of the table           the table's notes, after
                                                  the lines the input had;
                                                  every other cell as
                                                  without the option
 25. the option without --merged; a wording       the step stops
     table that lacks a row
 26. the tables made from this one                carry the lines or skip
                                                  them: the two readers that
                                                  took line 1 for the
                                                  column names
 27. the module, the workflow and the panel block

Usage
-----
    python3 tests/test_augment_sv_support.py
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import augment_sv_support as aug  # noqa: E402

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
        print(f"  ok    {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")


HEAD = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT"
ORDER = ["sniffles", "cutesv", "severus", "savana"]


def vcf(path, records):
    """records: (chrom, pos, alt, filter, info, format, sample)."""
    with open(path, "w") as fh:
        fh.write(HEAD + "\tS\n")
        for i, (chrom, pos, alt, filt, info, fmt, sample) in enumerate(records):
            fh.write(f"{chrom}\t{pos}\tr{i}\tN\t{alt}\t.\t{filt}\t{info}\t{fmt}\t{sample}\n")


def merged(path, records, order=ORDER):
    """A merged file as SURVIVOR writes it: records are (id, chrom, pos,
    {caller: "chrom_pos-chrom_pos[,...]"}); a caller without a record has
    NAN in every field of its column."""
    with open(path, "w") as fh:
        fh.write(HEAD + "\t" + "\t".join(f"S{i}" for i in range(len(order))) + "\n")
        for sv_id, chrom, pos, members in records:
            vec = "".join("1" if c in members else "0" for c in order)
            cols = [f"0/1:NA:0:0,0:+-:.:DEL:x:NA:NA:{members[c]}" if c in members
                    else "./.:NaN:0:0,0:--:NaN:NaN:NaN:NAN:NAN:NAN" for c in order]
            fh.write(f"{chrom}\t{pos}\t{sv_id}\tN\t<DEL>\t.\tPASS\tSUPP_VEC={vec};SVTYPE=DEL\t"
                     "GT:PSV:LN:DR:ST:QV:TY:ID:RAL:AAL:CO\t" + "\t".join(cols) + "\n")


root = Path(tempfile.mkdtemp(prefix="augment_sv_support_"))

# One deletion, chr1:100000-150000, seen by four callers on about twenty
# reads; an inversion at the same ends, a few bases off, on two or three.
vcf(root / "sniffles.vcf", [
    ("chr1", 100000, "<DEL>", "PASS", "SVTYPE=DEL;END=150000;SUPPORT=22", "GT", "0/1"),
    ("chr1", 100005, "<INV>", "PASS", "SVTYPE=INV;END=150005;SUPPORT=3", "GT", "0/1"),
    ("chr1", 300000, "<INS>", "PASS", "SVTYPE=INS;END=300000;SUPPORT=9", "GT", "0/1"),
    ("chr1", 400000, "<DEL>", "PASS", "SVTYPE=DEL;END=400040;SUPPORT=5", "GT", "0/1"),
    # an insertion beside a row, and the deletion merged into that row 300 bp off
    ("chr1", 600010, "<INS>", "PASS", "SVTYPE=INS;END=600010;SUPPORT=24", "GT", "0/1"),
    ("chr1", 600300, "<DEL>", "PASS", "SVTYPE=DEL;END=600340;SUPPORT=14", "GT", "0/1"),
    # fault B: this caller's deletion lies 150 bp from the row's position
    ("chr1", 700150, "<DEL>", "PASS", "SVTYPE=DEL;END=707150;SUPPORT=27", "GT", "0/1"),
])
vcf(root / "cutesv.vcf", [
    ("chr1", 100001, "<DEL>", "PASS", "SVTYPE=DEL;END=150001;RE=21", "GT", "0/1"),
    ("chr1", 100006, "<INV>", "q5", "SVTYPE=INV;END=150004;RE=2", "GT", "0/1"),
])
vcf(root / "severus.vcf", [
    ("chr1", 100000, "<DEL>", "PASS", "SVTYPE=DEL;END=150000", "GT:DV", "0/1:20"),
    ("chr1", 500000, "N[chr2:700000[", "PASS", "SVTYPE=BND", "GT:DV", "0/1:15"),
])
# This caller writes every junction as breakends, and an insertion without END.
vcf(root / "savana.vcf", [
    ("chr1", 100000, "N[chr1:150000[", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=21", "GT", "0/1"),
    ("chr1", 150000, "]chr1:100000]N", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=21", "GT", "0/1"),
    ("chr1", 100004, "N]chr1:150006]", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=2", "GT", "0/1"),
    ("chr1", 150006, "N]chr1:100004]", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=2", "GT", "0/1"),
    ("chr1", 200000, "]chr1:210000]N", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=7", "GT", "0/1"),
    ("chr1", 210000, "N[chr1:200000[", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=7", "GT", "0/1"),
    ("chr1", 500000, "N[chr2:700000[", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=16", "GT", "0/1"),
    ("chr1", 700000, "N[chr1:707000[", "PREDICTED_NOISE", "SVTYPE=BND;TUMOUR_READ_SUPPORT=2", "GT", "0/1"),
    ("chr1", 700150, "N[chr1:707150[", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=15", "GT", "0/1"),
    ("chr1", 300002, "<INS>", "PASS", "SVTYPE=INS;SVLEN=120;TUMOUR_READ_SUPPORT=6", "GT", "0/1"),
])
NANO_COLS = ["Chr_1", "Pos_1", "Dir_1", "Chr_2", "Pos_2", "Dir_2", "Inserted_Seq",
             "SV_ID", "Checked_Read_Num_Tumor", "Supporting_Read_Num_Tumor", "Is_Filter"]
NANO = [
    ("chr1", 100000, "+", "chr1", 150001, "-", "---", 20, "PASS"),      # deletion
    ("chr1", 210000, "+", "chr1", 200000, "-", "---", 6, "PASS"),       # duplication, higher end first
    ("chr1", 300000, "+", "chr1", 300001, "-", "A" * 200, 8, "PASS"),   # insertion
    ("chr1", 400010, "+", "chr1", 400050, "-", "A" * 300, 11, "PASS"),  # insertion beside a short deletion
    ("chr1", 500000, "+", "chr2", 700000, "-", "---", 15, "PASS"),      # between two chromosomes
    ("chr1", 800000, "+", "chr1", 800900, "-", "A" * 30, 4, "PASS"),    # deletion with a few bases inserted
    ("chr1", 900000, "-", "chr1", 950000, "-", "---", 5, "PASS"),       # inversion
    ("chr1", 700150, "+", "chr1", 707151, "-", "---", 12, "PASS"),      # the deletion of fault B
]
with open(root / "nanomonsv.txt", "w") as fh:
    fh.write("\t".join(NANO_COLS) + "\n")
    for i, (c1, p1, d1, c2, p2, d2, seq, sup, filt) in enumerate(NANO):
        fh.write("\t".join(map(str, (c1, p1, d1, c2, p2, d2, seq, f"n{i}", 40, sup, filt))) + "\n")

COLS = ["sv_id", "sv_type", "strands", "chrom_a", "pos_a", "chrom_b", "pos_b", "callers", "support_reads"]
ROWS = [
    ("del", "DEL", "+-", "chr1", 100000, "chr1", 150000, "Sniffles,CuteSV,Severus,SAVANA"),
    ("inv", "INV", "++", "chr1", 100001, "chr1", 150001, "Sniffles,CuteSV,SAVANA"),
    ("dup", "DUP", "-+", "chr1", 200000, "chr1", 210000, "SAVANA"),
    ("ins", "INS", "+-", "chr1", 300000, "chr1", 300015, "Sniffles,SAVANA"),
    ("tra", "TRA", "++", "chr1", 500000, "chr2", 700000, "Severus,SAVANA"),
    ("short", "DEL", "+-", "chr1", 400000, "chr1", 400040, "Sniffles"),
    ("untyped", "", "", "chr1", 100001, "chr1", 150001, "Sniffles"),
    ("mislabelled", "INV", "+-", "chr1", 100001, "chr1", 150001, "Sniffles,CuteSV,SAVANA"),
    ("beside", "DEL", "+-", "chr1", 600000, "chr1", 600020, "Sniffles"),
    ("far", "DEL", "+-", "chr1", 700000, "chr1", 707000, "Sniffles,SAVANA"),
    ("gone", "DEL", "+-", "chr1", 900000, "chr1", 900500, "CuteSV"),
]
with open(root / "annotated.tsv", "w") as fh:
    fh.write("\t".join(COLS) + "\n")
    for r in ROWS:
        fh.write("\t".join(map(str, r)) + "\t\n")

# The merged file: which records went into which row. "untyped" and
# "mislabelled" are not in it; the record of "gone" is in no caller's file.
merged(root / "merged.vcf", [
    ("del", "chr1", 100000, {"sniffles": "chr1_100000-chr1_150000", "cutesv": "chr1_100001-chr1_150001",
                             "severus": "chr1_100000-chr1_150000", "savana": "chr1_100000-chr1_150000"}),
    ("inv", "chr1", 100001, {"sniffles": "chr1_100005-chr1_150005", "cutesv": "chr1_100006-chr1_150004",
                             "savana": "chr1_100004-chr1_150006"}),
    ("dup", "chr1", 200000, {"savana": "chr1_200000-chr1_210000"}),
    ("ins", "chr1", 300000, {"sniffles": "chr1_300000-chr1_300000", "savana": "chr1_300002-chr1_300122"}),
    ("tra", "chr1", 500000, {"severus": "chr1_500000-chr2_700000", "savana": "chr1_500000-chr2_700000"}),
    ("short", "chr1", 400000, {"sniffles": "chr1_400000-chr1_400040"}),
    ("beside", "chr1", 600000, {"sniffles": "chr1_600300-chr1_600340"}),
    ("far", "chr1", 700000, {"sniffles": "chr1_700150-chr1_707150",
                             "savana": "chr1_700000-chr1_707000,chr1_700150-chr1_707150"}),
    ("gone", "chr1", 900000, {"cutesv": "chr1_900000-chr1_900500"}),
])


def run(name, *options, table="annotated.tsv"):
    out = root / f"{name}.tsv"
    p = subprocess.run([sys.executable, str(REPO / "bin" / "augment_sv_support.py"),
                        "--annotated", str(root / table),
                        "--sniffles", str(root / "sniffles.vcf"),
                        "--cutesv", str(root / "cutesv.vcf"),
                        "--severus", str(root / "severus.vcf"),
                        "--savana", str(root / "savana.vcf"),
                        "--nanomonsv", str(root / "nanomonsv.txt"),
                        "--tol", "25", "--nanomonsv-tol", "100",
                        "--output", str(out)] + list(options),
                       capture_output=True, text=True)
    if p.returncode:
        return {"error": p.stderr, "code": p.returncode}
    with open(out) as fh:
        got = {r["sv_id"]: r for r in csv.DictReader(fh, delimiter="\t")}
    got["stderr"] = p.stderr
    return got


def reads(r):
    return tuple(r.get(c, "?") for c in ("support_sniffles", "support_cutesv", "support_severus",
                                         "support_savana", "support_nanomonsv", "nanomonsv_confirmed"))


print("By position")
pos = run("position")
check("the script runs on the constructed files", "error" not in pos, str(pos.get("error")))
check("a deletion row: the deletion record of each of its four callers, and the confirmation",
      reads(pos["del"]) == ("22", "21", "20", "21", "20", "yes"), str(reads(pos["del"])))
check("fault A: an inversion row at the same ends takes the deletion's reads and its confirmation",
      reads(pos["inv"]) == ("22", "21", "", "21", "20", "yes"), str(reads(pos["inv"])))
check("fault B: a row whose position is that of a 2-read record shows those 2 reads; the caller "
      "with 27 reads 150 bp off is listed and shows none; not confirmed",
      reads(pos["far"]) == ("", "", "", "2", "", "no") and pos["far"]["support_reads"] == "2",
      str(reads(pos["far"])))
check("an insertion the caller wrote without an END is not found",
      reads(pos["ins"]) == ("9", "", "", "", "8", "yes"), str(reads(pos["ins"])))
check("a caller that is not listed for the row gets no value",
      pos["inv"]["support_severus"] == "" and pos["dup"]["support_sniffles"] == "")
check("the highest of the callers' values is the row's support",
      pos["del"]["support_reads"] == "22" and pos["tra"]["support_reads"] == "16")

print("With --match-type")
typ = run("type", "--match-type")
check("the script runs with the option", "error" not in typ, str(typ.get("error")))
check("the deletion row is what it was", typ["del"] == pos["del"], str(reads(typ["del"])))
check("the inversion row takes its own records, 3, 2 and 2 reads, and is not confirmed by "
      "the deletion the confirming method reports there",
      reads(typ["inv"]) == ("3", "2", "", "2", "", "no"), str(reads(typ["inv"])))
check("... with its own filter and its own support",
      typ["inv"]["filter_cutesv"] == "q5" and typ["inv"]["filter_worst"] == "q5"
      and typ["inv"]["support_reads"] == "3", str(typ["inv"]))
check("a duplication row takes a breakend in the orientation of a duplication, and the "
      "confirming method's row with its ends in the other order",
      reads(typ["dup"]) == ("", "", "", "7", "6", "yes"), str(reads(typ["dup"])))
check("a row labelled an inversion with the strands of a deletion is read as a deletion",
      reads(typ["mislabelled"]) == ("22", "21", "", "21", "20", "yes"), str(reads(typ["mislabelled"])))
check("a row between two chromosomes is what it was",
      typ["tra"] == pos["tra"] and reads(typ["tra"]) == ("", "", "15", "16", "15", "yes"),
      str(reads(typ["tra"])))
check("an insertion row, and a row that states neither type nor orientation, are searched "
      "by position, as before",
      typ["ins"] == pos["ins"] and typ["untyped"] == pos["untyped"]
      and typ["untyped"]["support_sniffles"] == "22", str(reads(typ["untyped"])))
check("a short deletion row beside an insertion of the confirming method: confirmed by "
      "position, not by type; its caller's reads unchanged",
      reads(pos["short"]) == ("5", "", "", "", "11", "yes")
      and reads(typ["short"]) == ("5", "", "", "", "", "no"),
      f"{reads(pos['short'])} {reads(typ['short'])}")
check("a deletion row with the caller's insertion beside it: the insertion's reads by "
      "position, none by type",
      pos["beside"]["support_sniffles"] == "24" and typ["beside"]["support_sniffles"] == ""
      and typ["beside"]["support_reads"] == "", f"{reads(pos['beside'])} {reads(typ['beside'])}")
check("fault B is not answered by the type: the row still shows 2 reads",
      reads(typ["far"]) == ("", "", "", "2", "", "no"), str(reads(typ["far"])))

print("With --merged")
mem = run("members", "--match-type", "--merged", str(root / "merged.vcf"),
          "--merged-order", ",".join(ORDER))
check("the script runs with the merged file", "error" not in mem, str(mem.get("error")))
check("the deletion row: the same reads as by position",
      reads(mem["del"]) == ("22", "21", "20", "21", "20", "yes"), str(reads(mem["del"])))
check("the inversion row: the reads of the records the merge put into it, wherever the "
      "row's own position lies",
      reads(mem["inv"]) == ("3", "2", "", "2", "", "no") and mem["inv"]["filter_cutesv"] == "q5",
      str(reads(mem["inv"])))
check("fault B: the caller 150 bp off shows its 27 reads; of the other caller's two records "
      "in the row, the one with 15 reads is shown, with its own filter",
      reads(mem["far"])[:4] == ("27", "", "", "15") and mem["far"]["support_reads"] == "27"
      and mem["far"]["filter_savana"] == "PASS", str(mem["far"]))
check("... and the confirming method, searched at the merged records' positions, confirms it",
      reads(mem["far"])[4:] == ("12", "yes"), str(reads(mem["far"])))
check("an insertion written without an END is found by its position",
      reads(mem["ins"]) == ("9", "", "", "6", "8", "yes"), str(reads(mem["ins"])))
check("a deletion row with the caller's insertion beside it: the reads of the deletion that "
      "was merged into it, 300 bp off",
      mem["beside"]["support_sniffles"] == "14", str(reads(mem["beside"])))
check("the duplication, the short deletion and the row between two chromosomes are as with "
      "--match-type",
      all(mem[k] == typ[k] for k in ("dup", "short", "tra")),
      str([reads(mem[k]) for k in ("dup", "short", "tra")]))
check("rows that are not in the merged file are searched by position",
      mem["untyped"] == typ["untyped"] and mem["mislabelled"] == typ["mislabelled"])
check("a merged record that is not in the caller's file: searched by position, no value, "
      "and counted",
      mem["gone"]["support_cutesv"] == "" and mem["gone"]["support_reads"] == ""
      and "cutesv: reads from the merged records of 2 row(s); not found, searched by position: 1"
      in mem["stderr"], mem["stderr"])
check("the count of rows found in the merged file is written",
      "rows found in the merged file: 9/11" in mem["stderr"], mem["stderr"])
check("no row is lost or added, and the columns are the same in all three",
      [k for k in mem if k != "stderr"] == [k for k in pos if k != "stderr"] == [r[0] for r in ROWS]
      and list(mem["del"]) == list(typ["del"]) == list(pos["del"]))
only = run("members_only", "--merged", str(root / "merged.vcf"))
check("--merged without --match-type: the callers' reads the same; the confirming method "
      "by position alone, at the merged records' positions too",
      all(reads(only[k])[:4] == reads(mem[k])[:4] for k in (r[0] for r in ROWS))
      and reads(only["inv"])[4:] == ("20", "yes") and reads(only["short"])[4:] == ("11", "yes"),
      str(reads(only["inv"])))

merged(root / "other.vcf", [("x1", "chr1", 100000, {"sniffles": "chr1_100000-chr1_150000"})])
other = run("other", "--merged", str(root / "other.vcf"))
check("a merged file that holds no row of the table stops the step",
      other.get("code") == 1 and "not of one run" in other.get("error", "")
      and not (root / "other.tsv").exists(), str(other)[:300])
many = [(f"m{i}", "DEL", "+-", "chr2", 1000 * i, "chr2", 1000 * i + 500, "CuteSV") for i in range(1, 21)]
with open(root / "many.tsv", "w") as fh:
    fh.write("\t".join(COLS) + "\n")
    for r in many:
        fh.write("\t".join(map(str, r)) + "\t\n")
merged(root / "many.vcf", [(r[0], r[3], r[4], {"cutesv": f"chr2_{r[4]}-chr2_{r[6]}"}) for r in many])
lost = run("many_out", "--merged", str(root / "many.vcf"), table="many.tsv")
check("twenty merged records of one caller, none of them in that caller's file: the step stops",
      lost.get("code") == 1 and "cutesv" in lost.get("error", "")
      and "not of one run" in lost.get("error", "")
      and not (root / "many_out.tsv").exists(), str(lost)[:300])
three = aug.load_members(str(root / "merged.vcf"), ORDER[:3])
check("the order of the callers is the order of the columns: with three names the fourth "
      "column is not read",
      "savana" not in three["del"] and sorted(three["del"]) == ["cutesv", "severus", "sniffles"],
      str(three["del"]))

print("The records as they are read")
sav = aug.load_caller(str(root / "savana.vcf"), "TUMOUR_READ_SUPPORT")
check("a caller's breakends are read by their orientation, either mate the same; an "
      "insertion without an END is left out, as it always was",
      [x[6] for x in sav] == ["DEL", "DEL", "INV", "INV", "DUP", "DUP", "TRA", "DEL", "DEL"],
      str([x[6] for x in sav]))
kept = aug.load_caller(str(root / "savana.vcf"), "TUMOUR_READ_SUPPORT", True)
check("... and kept, at its position, for the look-up of merged records",
      len(kept) == len(sav) + 1 and kept[-1][:4] == ("chr1", 300002, "chr1", 300002)
      and kept[-1][6] == "INS", str(kept[-1]))
snf = aug.load_caller(str(root / "sniffles.vcf"), "SUPPORT")
check("a typed record is read by its type",
      [x[6] for x in snf] == ["DEL", "INV", "INS", "DEL", "INS", "DEL", "DEL"], str([x[6] for x in snf]))
nano = aug.load_nanomonsv(str(root / "nanomonsv.txt"))
check("the confirming method's rows: deletion, duplication (ends in the other order), "
      "insertion twice, two chromosomes, deletion with a few inserted bases, inversion, deletion",
      [x[6] for x in nano] == ["DEL", "DUP", "INS", "INS", "TRA", "DEL", "INV", "DEL"],
      str([x[6] for x in nano]))
check("best_match without a class is the nearest record whatever it describes",
      aug.best_match("chr1", 100001, "chr1", 150001, snf, 25)[0] == 22
      and aug.best_match("chr1", 100001, "chr1", 150001, snf, 25, "INV")[0] == 3
      and aug.best_match("chr1", 100001, "chr1", 150001, snf, 25, "DUP") == (None, None))

print("The wiring")
module = (REPO / "modules" / "local" / "augment_sv_support.nf").read_text()
check("the module takes the merged file and the two switches as values of its input",
      "path(merged_vcf, stageAs: 'merged_in/*')" in module
      and "val(by_orientation)" in module and "val(from_merged)" in module)
check("... and gives each option only when its switch is set",
      "def type_arg = by_orientation ? '--match-type' : ''" in module
      and 'def merged_arg = from_merged ? "--merged ${merged_vcf} --merged-order ${order}" : \'\'' in module
      and "${nano_arg} ${type_arg} ${merged_arg}" in module)
merge_module = (REPO / "modules" / "local" / "survivor_merge.nf").read_text()
check("the order of the callers given to the script is the order the merge writes its list in",
      "def order = savana_arg ? 'sniffles,cutesv,severus,savana' : 'sniffles,cutesv,severus'" in module
      and 'callers="sniffles cutesv severus"' in merge_module
      and 'callers="\\$callers savana"' in merge_module)
check("the task names the script the step imports (part of its cache key)",
      re.search(r"\btype_breakends_by_orientation\.py\b", module.split('"""', 2)[1]) is not None)
workflow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
block = workflow.split("ch_augment_in", 1)[1].split("AUGMENT_SV_SUPPORT(ch_augment_in)", 1)[0]
check("the workflow joins the merged calls and hands both switches on from the panel block",
      ".join(SURVIVOR_MERGE.out.merged_vcf, by: 0)" in block
      and "params.panels[meta.panel]?.junctions_by_orientation ? true : false" in block
      and "params.panels[meta.panel]?.support_from_merged_records ? true : false" in block)
panels = (REPO / "conf" / "panels.config").read_text()
check("the panels of the present set the key, each with junctions_by_orientation, and no legacy panel",
      panel_blocks.named_by_present("support_from_merged_records")
      and panel_blocks.having("support_from_merged_records") == panel_blocks.having("junctions_by_orientation"))
utils = (REPO / "subworkflows" / "local" / "utils.nf").read_text()
check("launch check: the key is not read as a file",
      "'support_from_merged_records'" in utils.split("def notFiles", 1)[1].split("]", 1)[0])
script = (REPO / "bin" / "augment_sv_support.py").read_text()
check("the script names no chromosome or gene",
      not re.search(r"\bchr[0-9XY]+\b", script), "")

print("With --orientation-columns")
WORDING = REPO / "assets" / "caller_orientation_columns.tsv"
ori = root / "ori"
ori.mkdir()
vcf(ori / "sniffles.vcf", [
    ("chr1", 520000, "[chr3:900000[N", "PASS", "SVTYPE=BND;SUPPORT=5;STRAND=+-", "GT", "0/1"),
    ("chr1", 540000, "]chr3:940000]N", "PASS", "SVTYPE=BND;SUPPORT=4;STRAND=+-", "GT", "0/1"),
    ("chr1", 100000, "<DEL>", "PASS", "SVTYPE=DEL;END=150000;SUPPORT=22", "GT", "0/1"),
    ("chr1", 100005, "<INV>", "PASS", "SVTYPE=INV;END=150005;SUPPORT=3", "GT", "0/1"),
    ("chr1", 300000, "<INS>", "PASS", "SVTYPE=INS;END=300000;SUPPORT=9", "GT", "0/1"),
])
vcf(ori / "cutesv.vcf", [
    ("chr1", 520000, "N[chr3:900000[", "PASS", "SVTYPE=BND;RE=6", "GT", "0/1"),
    ("chr3", 900000, "]chr1:520000]N", "PASS", "SVTYPE=BND;RE=6", "GT", "0/1"),
    ("chr1", 540000, "N[chr3:940000[", "PASS", "SVTYPE=BND;RE=3", "GT", "0/1"),
    ("chr1", 560000, "N[chr3:960000[", "PASS", "SVTYPE=BND;RE=7", "GT", "0/1"),
    ("chr1", 560010, "]chr3:960010]N", "PASS", "SVTYPE=BND;RE=2", "GT", "0/1"),
])
vcf(ori / "severus.vcf", [
    ("chr1", 500000, "N[chr2:700000[", "PASS", "SVTYPE=BND", "GT:DV", "0/1:15"),
    ("chr1", 560000, "N[chr3:960000[", "PASS", "SVTYPE=BND", "GT:DV", "0/1:5"),
    ("chr1", 100000, "<DEL>", "PASS", "SVTYPE=DEL;END=150000", "GT:DV", "0/1:20"),
])
vcf(ori / "savana.vcf", [
    ("chr1", 500000, "N[chr2:700000[", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=16", "GT", "0/1"),
    ("chr2", 700000, "]chr1:500000]N", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=16", "GT", "0/1"),
    ("chr1", 100004, "N]chr1:150006]", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=2", "GT", "0/1"),
    ("chr1", 150006, "N]chr1:100004]", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=2", "GT", "0/1"),
    ("chr1", 200000, "]chr1:210000]N", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=7", "GT", "0/1"),
    ("chr1", 210000, "N[chr1:200000[", "PASS", "SVTYPE=BND;TUMOUR_READ_SUPPORT=7", "GT", "0/1"),
    ("chr1", 300002, "<INS>", "PASS", "SVTYPE=INS;SVLEN=120;TUMOUR_READ_SUPPORT=6", "GT", "0/1"),
    ("chr1", 580000, "<BND>", "PASS", "SVTYPE=BND;CHR2=chr4;END=100000;TUMOUR_READ_SUPPORT=3", "GT", "0/1"),
])
ORI_ROWS = [
    ("tra", "TRA", "++", "chr1", 500000, "chr2", 700000, "Severus,SAVANA"),
    ("turned", "TRA", "++", "chr2", 700000, "chr1", 500000, "Severus,SAVANA"),
    ("bracket", "TRA", "++", "chr1", 520000, "chr3", 900000, "Sniffles,CuteSV"),
    ("flip", "TRA", "++", "chr1", 540000, "chr3", 940000, "Sniffles,CuteSV"),
    ("pair", "TRA", "++", "chr1", 560000, "chr3", 960000, "CuteSV,Severus"),
    ("del", "DEL", "+-", "chr1", 100000, "chr1", 150000, "Sniffles,Severus"),
    ("inv", "INV", "++", "chr1", 100001, "chr1", 150001, "Sniffles,SAVANA"),
    ("dup", "DUP", "-+", "chr1", 200000, "chr1", 210000, "SAVANA"),
    ("ins", "INS", "+-", "chr1", 300000, "chr1", 300015, "Sniffles,SAVANA"),
    ("gone", "DEL", "+-", "chr1", 900000, "chr1", 900500, "CuteSV"),
    ("unread", "TRA", "++", "chr1", 580000, "chr4", 100000, "SAVANA"),
    ("nopos", "TRA", "++", "chr1", "", "chr4", "", "SAVANA"),
    ("absent", "DEL", "+-", "chr1", 100001, "chr1", 150001, "Sniffles"),
]
EARLIER = "# a line the table had before this step\n"
for name, head in (("table.tsv", ""), ("table_noted.tsv", EARLIER)):
    with open(ori / name, "w") as fh:
        fh.write(head + "\t".join(COLS) + "\n")
        for r in ORI_ROWS:
            fh.write("\t".join(map(str, r)) + "\t\n")
BOTH = "chr1_500000-chr2_700000,chr2_700000-chr1_500000"
merged(ori / "merged.vcf", [
    ("tra", "chr1", 500000, {"severus": "chr1_500000-chr2_700000", "savana": BOTH}),
    ("turned", "chr2", 700000, {"severus": "chr1_500000-chr2_700000", "savana": BOTH}),
    ("bracket", "chr1", 520000, {"sniffles": "chr1_520000-chr3_900000", "cutesv": "chr1_520000-chr3_900000"}),
    ("flip", "chr1", 540000, {"sniffles": "chr1_540000-chr3_940000", "cutesv": "chr1_540000-chr3_940000"}),
    ("pair", "chr1", 560000, {"cutesv": "chr1_560000-chr3_960000,chr1_560010-chr3_960010",
                              "severus": "chr1_560000-chr3_960000"}),
    ("del", "chr1", 100000, {"sniffles": "chr1_100000-chr1_150000", "severus": "chr1_100000-chr1_150000"}),
    ("inv", "chr1", 100001, {"sniffles": "chr1_100005-chr1_150005", "savana": "chr1_100004-chr1_150006"}),
    ("dup", "chr1", 200000, {"savana": "chr1_200000-chr1_210000"}),
    ("ins", "chr1", 300000, {"sniffles": "chr1_300000-chr1_300000", "savana": "chr1_300002-chr1_300122"}),
    ("gone", "chr1", 900000, {"cutesv": "chr1_900000-chr1_900500"}),
    ("unread", "chr1", 580000, {"savana": "chr1_580000-chr4_100000"}),
])
ORI_COLS = ["orientation_sniffles", "orientation_cutesv", "orientation_severus", "orientation_savana",
            "caller_orientations_agree"]
OUT, FLIP, ONE = "caller not in the row", "opposite strands (++ or --)", "one strand (+- or -+)"


def run_ori(name, *options, table="table.tsv", order="sniffles,cutesv,severus,savana", with_merged=True):
    out = ori / f"{name}.tsv"
    p = subprocess.run([sys.executable, str(REPO / "bin" / "augment_sv_support.py"),
                        "--annotated", str(ori / table),
                        "--sniffles", str(ori / "sniffles.vcf"), "--cutesv", str(ori / "cutesv.vcf"),
                        "--severus", str(ori / "severus.vcf"), "--savana", str(ori / "savana.vcf"),
                        "--tol", "25", "--output", str(out)] + list(options)
                       + (["--merged", str(ori / "merged.vcf"), "--merged-order", order] if with_merged else []),
                       capture_output=True, text=True)
    if p.returncode:
        return {"error": p.stderr, "code": p.returncode}
    lines = out.read_text().splitlines(keepends=True)
    notes = [ln for ln in lines if ln.startswith("#")]
    got = {r["sv_id"]: r for r in csv.DictReader(lines[len(notes):], delimiter="\t")}
    got["notes"], got["text"] = notes, "".join(lines[len(notes):])
    return got


def stated(r):
    return tuple(r.get(c, "?") for c in ORI_COLS)


plain = run_ori("plain")
with_ori = run_ori("with", "--orientation-columns", str(WORDING))
check("the script runs with the option", "error" not in with_ori, str(with_ori.get("error")))
if "error" in with_ori:
    with_ori = {r[0]: {} for r in ORI_ROWS}
    with_ori["notes"], with_ori["text"] = [], ""
check("between two chromosomes: the two signs each caller's records state, end a of the row first; "
      "the two mates of one junction state one orientation",
      stated(with_ori["tra"]) == (OUT, OUT, "+-", "+-", "yes"), str(stated(with_ori["tra"])))
check("the same junction in a row written from its other end: the signs change places",
      stated(with_ori["turned"]) == (OUT, OUT, "-+", "-+", "yes"), str(stated(with_ori["turned"])))
check("strands is not changed: the merge tool's value stays in every row",
      all(with_ori[r[0]].get("strands") == r[2] for r in ORI_ROWS))
check("a caller read by the direction of its bracket: one strand, which agrees with a caller that "
      "states + -",
      stated(with_ori["bracket"]) == (ONE, "+-", OUT, OUT, "yes"), str(stated(with_ori["bracket"])))
check("... and opposite strands beside a caller that states + -: the callers do not agree",
      stated(with_ori["flip"]) == (FLIP, "+-", OUT, OUT, "no"), str(stated(with_ori["flip"])))
check("two records of one caller with two orientations in one row: both are shown, and the row "
      "agrees with a caller that states one of them",
      stated(with_ori["pair"]) == (OUT, "+-; -+", "+-", OUT, "yes"), str(stated(with_ori["pair"])))
check("typed records: a deletion + -",
      stated(with_ori["del"]) == ("+-", OUT, "+-", OUT, "yes"), str(stated(with_ori["del"])))
check("an inversion typed by one caller and written as breakends by another: one of two, and + +",
      stated(with_ori["inv"]) == ("inversion (++ or --)", OUT, OUT, "++", "yes"), str(stated(with_ori["inv"])))
check("a duplication written as breakends by its only caller: - +, nothing to compare",
      stated(with_ori["dup"]) == (OUT, OUT, OUT, "-+", "one caller states an orientation"),
      str(stated(with_ori["dup"])))
check("an insertion states none, with or without an END",
      stated(with_ori["ins"]) == ("no orientation (insertion)", OUT, OUT, "no orientation (insertion)",
                                  "no caller states an orientation"), str(stated(with_ori["ins"])))
check("a merged record that is not in the caller's file, and a row that is not in the merged file",
      stated(with_ori["gone"]) == (OUT, "record not found", OUT, OUT, "no caller states an orientation")
      and stated(with_ori["absent"]) == ("record not found", OUT, OUT, OUT, "no caller states an orientation"),
      str(stated(with_ori["gone"])) + str(stated(with_ori["absent"])))
check("a breakend whose ALT is none of the four forms; a row without positions",
      stated(with_ori["unread"]) == (OUT, OUT, OUT, "not stated in the record", "no caller states an orientation")
      and stated(with_ori["nopos"]) == (OUT, OUT, OUT, "record not found", "no caller states an orientation"),
      str(stated(with_ori["unread"])) + str(stated(with_ori["nopos"])))
check("no cell of the new columns is empty",
      all(with_ori[r[0]].get(c) for r in ORI_ROWS for c in ORI_COLS))
check("every other cell is what it is without the option, and without it the table has neither "
      "the columns nor a line at its head",
      "error" not in plain and plain["notes"] == []
      and not any(c in plain["tra"] for c in ORI_COLS)
      and all({k: v for k, v in with_ori[r[0]].items() if k not in ORI_COLS} == plain[r[0]]
              for r in ORI_ROWS))
notes = with_ori["notes"]
check("the lines at the head: the statement on strands first, that it is the merge tool's value and "
      "that no rule reads it between two chromosomes; the columns are named",
      len(notes) == 4 and all(n.startswith("# ") for n in notes)
      and notes[0].startswith("# strands") and "merge tool" in notes[0] and "no rule" in notes[0]
      and "between two chromosomes" in notes[0]
      and "orientation_sniffles, orientation_cutesv, orientation_severus, orientation_savana" in notes[2]
      and "caller_orientations_agree" in notes[2] and "{" not in "".join(notes), "".join(notes)[:300])
noted = run_ori("noted", "--orientation-columns", str(WORDING), table="table_noted.tsv")
check("a line the input had at its head is kept, before the lines of this step; the rows are the same",
      "error" not in noted and noted["notes"] == [EARLIER] + notes and noted["text"] == with_ori["text"],
      str(noted.get("error")))
three = run_ori("three", "--orientation-columns", str(WORDING), order="sniffles,cutesv,severus")
check("a merge of three callers: no column for the fourth",
      "error" not in three and "orientation_savana" not in three["tra"]
      and "orientation_severus" in three["tra"], str(three.get("error")))
alone = run_ori("alone", "--orientation-columns", str(WORDING), with_merged=False)
check("the option without --merged stops the step: the merged records say what is in a row",
      alone.get("code") not in (None, 0) and "--merged" in alone.get("error", ""), str(alone)[:200])
short = ori / "short.tsv"
short.write_text("".join(ln for ln in WORDING.read_text().splitlines(keepends=True)
                         if not ln.startswith("word\tagree_no\t")))
lacking = run_ori("lacking", "--orientation-columns", str(short))
check("a wording table that lacks a wording stops the step",
      lacking.get("code") not in (None, 0) and "kind word" in lacking.get("error", ""), str(lacking)[:200])
check("the reading of the records: a breakend by the form of its ALT with the canonical first end "
      "first, or by the direction of its bracket",
      aug.record_orientation("BND", "chr2", 700000, "]chr1:500000]N", "breakend_alt") == ("+-", frozenset(("+-",)))
      and aug.record_orientation("BND", "chr1", 500000, "[chr2:700000[N", "bracket_direction")[0] == "same_strand"
      and aug.record_orientation("BND", "chr1", 500000, "N]chr2:700000]", "bracket_direction")[0] == "strand_flip"
      and aug.record_orientation("DUP", "chr1", 5, "<DUP>", "breakend_alt") == ("-+", frozenset(("-+",)))
      and aug.agreement([{"+-"}, {"+-", "-+"}]) == "agree_yes"
      and aug.agreement([{"++"}, {"+-", "-+"}]) == "agree_no"
      and aug.agreement([{"++"}]) == "agree_one" and aug.agreement([]) == "agree_none")

print("The tables made from this one")
sys.path.insert(0, str(REPO / "bin" / "dashboard_builder"))
import igv_snapshots  # noqa: E402
from parsers import translocations as tab  # noqa: E402
header, igv_rows = igv_snapshots.read_tsv(str(ori / "noted.tsv"))
check("the snapshot step reads the column names after the lines at the head, and every row",
      header[:2] == ["sv_id", "sv_type"] and len(igv_rows) == len(ORI_ROWS), str(header[:3]))
bundle = ori / "bundle" / "translocations"
bundle.mkdir(parents=True)
BODY = ("sample\tsv_id\tsv_type\tchrom_a\tpos_a\tchrom_b\tpos_b\tsupport_reads\n"
        "S\tx\tTRA\tchr1\t100\tchr2\t200\t5\n")
(bundle / "S.leukemia_annotated.tsv").write_text(BODY)
(bundle / "N.leukemia_annotated.tsv").write_text("".join(notes) + BODY)
without, with_notes = tab.parse(str(ori / "bundle"), "S"), tab.parse(str(ori / "bundle"), "N")
check("the dashboard's reader of the table gives the same rows and columns with the lines as without",
      with_notes["found"] and with_notes["n_events"] == without["n_events"] == 1
      and with_notes["columns"] == without["columns"] and with_notes["rows"] == without["rows"])

print("The wiring of the orientation columns")
check("the module takes the table as a file of its input, staged in a folder of its own, and gives "
      "the option only with the merged records and a table",
      "path(orientation_columns, stageAs: 'orientation_columns/*')" in module
      and "(from_merged && orientation_columns.toString().tokenize('/').last() != 'NO_FILE')" in module
      and '"--orientation-columns ${orientation_columns}"' in module
      and "${merged_arg} ${orientation_arg}" in module)
check("the workflow hands the table of the panel block on, or the placeholder",
      "file(params.panels[meta.panel]?.caller_orientation_columns" in block
      and '?: "${projectDir}/assets/NO_FILE", checkIfExists: true))' in block)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import panel_blocks  # noqa: E402
naming = panel_blocks.having("caller_orientation_columns")
check("the panel blocks that name the table are those that read the merged records, with its checksum",
      bool(naming) and naming == panel_blocks.having("support_from_merged_records")
      and all(panel_blocks.path(name, "caller_orientation_columns") == WORDING
              and panel_blocks.checksum_holds(name, "caller_orientation_columns") for name in naming))
check("the merge step is not changed by the option: its module names neither the key nor the table",
      "caller_orientation" not in merge_module and "orientation_columns" not in merge_module)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
