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
check("one panel block sets the key, the one that sets junctions_by_orientation",
      panels.count("support_from_merged_records = true") == 1
      and "junctions_by_orientation = true" in panels.split("support_from_merged_records = true")[0][-900:])
utils = (REPO / "subworkflows" / "local" / "utils.nf").read_text()
check("launch check: the key is not read as a file",
      "'support_from_merged_records'" in utils.split("def notFiles", 1)[1].split("]", 1)[0])
script = (REPO / "bin" / "augment_sv_support.py").read_text()
check("the script names no chromosome or gene",
      not re.search(r"\bchr[0-9XY]+\b", script), "")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
