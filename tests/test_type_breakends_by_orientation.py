#!/usr/bin/env python3
"""
test_type_breakends_by_orientation.py

bin/type_breakends_by_orientation.py on constructed records, and its place in
the pipeline.

The rule: a breakend with both ends on one chromosome and the orientation of
a deletion (+ -) or of a tandem duplication (- +) is written, before the
merge of the callers, as a record of that type at the lower position. Every
other record is passed through as it is. One junction gives one record,
whichever of its two mates the file holds, or both.

The second half holds the wiring: the step runs only for a panel whose block
sets junctions_by_orientation, the key is not read as a file, and the three
steps that use the rule name the script (it is part of their cache key only
then).
"""

import re
import sys
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import type_breakends_by_orientation as tb  # noqa: E402

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


HEADER = ["##fileformat=VCFv4.2\n",
          "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS\n"]


def rec(chrom, pos, rid, alt, info, ref="A"):
    return f"{chrom}\t{pos}\t{rid}\t{ref}\t{alt}\t.\tPASS\t{info}\tGT\t0/1\n"


def body(lines):
    return [l.rstrip("\n").split("\t") for l in lines if not l.startswith("#")]


def info_of(cols):
    return dict(p.split("=", 1) if "=" in p else (p, True) for p in cols[7].split(";"))


# ---- the four forms of a breakend ALT ----------------------------------------
check("t[p[: this end +, mate end -", tb.read_breakend("A[chr1:2000[") == ("chr1", 2000, "+", "-"))
check("t]p]: + +", tb.read_breakend("A]chr1:2000]") == ("chr1", 2000, "+", "+"))
check("]p]t: - +", tb.read_breakend("]chr1:2000]A") == ("chr1", 2000, "-", "+"))
check("[p[t: - -", tb.read_breakend("[chr1:2000[A") == ("chr1", 2000, "-", "-"))
check("a contig name with a colon is read to its last colon",
      tb.read_breakend("A[HLA-A*01:01:2000[") == ("HLA-A*01:01", 2000, "+", "-"))
check("a symbolic ALT is not a breakend", tb.read_breakend("<DEL>") is None)
check("a sequence ALT is not a breakend", tb.read_breakend("ACGT") is None)
check("mixed brackets are not a breakend", tb.read_breakend("A[chr1:2000]") is None)

# ---- type of a junction within one chromosome --------------------------------
# a deletion 1000-2000, seen from each of its two ends
check("deletion, lower mate", tb.junction_type("chr1", 1000, "A[chr1:2000[") == ("DEL", "+-", 1000, 2000))
check("deletion, higher mate", tb.junction_type("chr1", 2000, "]chr1:1000]A") == ("DEL", "+-", 1000, 2000))
# a tandem duplication of 1000-2000
check("duplication, lower mate", tb.junction_type("chr1", 1000, "]chr1:2000]A") == ("DUP", "-+", 1000, 2000))
check("duplication, higher mate", tb.junction_type("chr1", 2000, "A[chr1:1000[") == ("DUP", "-+", 1000, 2000))
# the two junctions of an inversion
check("inversion + +, either mate",
      tb.junction_type("chr1", 1000, "A]chr1:2000]") == ("INV", "++", 1000, 2000)
      and tb.junction_type("chr1", 2000, "A]chr1:1000]") == ("INV", "++", 1000, 2000))
check("inversion - -, either mate",
      tb.junction_type("chr1", 1000, "[chr1:2000[A") == ("INV", "--", 1000, 2000)
      and tb.junction_type("chr1", 2000, "[chr1:1000[A") == ("INV", "--", 1000, 2000))
check("between two chromosomes: no type", tb.junction_type("chr1", 1000, "A[chr2:2000[") is None)
check("the four orientations name three types",
      tb.ORIENTATION_TYPE == {"+-": "DEL", "-+": "DUP", "++": "INV", "--": "INV"})

# ---- conversion of a file ------------------------------------------------------
lines = HEADER + [
    rec("chr1", 1000, "d1", "A[chr1:2000[", "SVTYPE=BND;MATEID=d2;READS=7;SVLEN=1000"),
    rec("chr1", 2000, "d2", "]chr1:1000]G", "SVTYPE=BND;MATEID=d1;READS=7;SVLEN=1000", ref="G"),
    rec("chr1", 5000, "u1", "]chr1:6000]A", "SVTYPE=BND;MATE_ID=u2;STRANDS=xx"),
    rec("chr1", 7000, "i1", "A]chr1:8000]", "SVTYPE=BND;MATEID=i2"),
    rec("chr1", 9000, "t1", "A[chr2:9000[", "SVTYPE=BND;MATEID=t2"),
    rec("chr1", 9500, "x1", "<DEL>", "SVTYPE=DEL;END=9900;SVLEN=-400"),
    rec("chr1", 9700, "n1", "ACGTACGTACGT", "SVTYPE=INS;END=9700;SVLEN=11"),
    rec("chr1", 12000, "h2", "]chr1:11000]T", "SVTYPE=BND", ref="T"),
    rec("chr1", 13000, "q1", "A[chr1:14000]", "SVTYPE=BND"),
]
out, counts = tb.convert(lines)
rows = body(out)
by_id = {r[2]: r for r in rows}
check("one record per junction: the second mate of a deletion is dropped",
      "d1" in by_id and "d2" not in by_id and counts["mates_dropped"] == 1, str(sorted(by_id)))
d = by_id["d1"]
check("deletion: ALT, position, reference base kept",
      (d[1], d[3], d[4]) == ("1000", "A", "<DEL>"), str(d[:5]))
di = info_of(d)
check("deletion: type, end, negative length, strands",
      (di["SVTYPE"], di["END"], di["SVLEN"], di["STRANDS"]) == ("DEL", "2000", "-1000", "+-"), d[7])
check("deletion: the caller's ALT is kept as BND_ALT, its other fields kept, the mate link gone",
      di["BND_ALT"] == "A[chr1:2000[" and di["READS"] == "7" and "MATEID" not in di, d[7])
check("deletion: one value of each rewritten field", d[7].count("SVTYPE=") == 1 and d[7].count("SVLEN=") == 1, d[7])
u = by_id["u1"]
ui = info_of(u)
check("duplication from its lower mate: type, end, positive length, strands (the caller's own STRANDS replaced)",
      (u[4], ui["SVTYPE"], ui["END"], ui["SVLEN"], ui["STRANDS"]) == ("<DUP>", "DUP", "6000", "1000", "-+"), u[7])
h = by_id["h2"]
hi = info_of(h)
check("a deletion whose only record is the higher mate: written at the lower position, base N",
      (h[1], h[3], h[4], hi["END"], hi["SVTYPE"]) == ("11000", "N", "<DEL>", "12000", "DEL"), str(h[:8]))
check("inversion orientation: record unchanged",
      "\t".join(by_id["i1"]) + "\n" == lines[5] and counts["inversion_orientation_kept"] == 1)
check("between two chromosomes: record unchanged",
      "\t".join(by_id["t1"]) + "\n" == lines[6] and counts["between_chromosomes_kept"] == 1)
check("typed records unchanged",
      "\t".join(by_id["x1"]) + "\n" == lines[7] and "\t".join(by_id["n1"]) + "\n" == lines[8])
check("an ALT that is no breakend: record unchanged, counted",
      "\t".join(by_id["q1"]) + "\n" == lines[10] and counts["unreadable_alt_kept"] == 1)
check("counts", (counts["records"], counts["retyped_DEL"], counts["retyped_DUP"]) == (9, 2, 1), str(counts))
check("order of the records kept", [r[2] for r in rows] == ["d1", "u1", "i1", "t1", "x1", "n1", "h2", "q1"],
      str([r[2] for r in rows]))
head = [l for l in out if l.startswith("#")]
check("header: the new lines once, before the column line",
      head[-1].startswith("#CHROM") and sum("ID=BND_ALT" in l for l in head) == 1
      and sum(l.startswith("##ALT=<ID=DEL") for l in head) == 1, str(head))

# run twice: nothing left to change, nothing added again
again, counts2 = tb.convert(out)
check("a second run changes nothing", again == out and counts2["retyped_DEL"] == counts2["retyped_DUP"] == 0)

# two different junctions at the same ends are both kept; so are two
# records of one junction that are not mates of each other
lines2 = HEADER + [
    rec("chr1", 1000, "a1", "A[chr1:2000[", "SVTYPE=BND;MATEID=a2"),
    rec("chr1", 1000, "b1", "]chr1:2000]A", "SVTYPE=BND;MATEID=b2"),
    rec("chr1", 1000, "c1", "A[chr1:2000[", "SVTYPE=BND;MATEID=c2"),
    rec("chr1", 2000, "a2", "]chr1:1000]A", "SVTYPE=BND;MATEID=a1"),
]
out2, counts2 = tb.convert(lines2)
ids2 = [r[2] for r in body(out2)]
check("a deletion and a duplication at the same two positions: both written",
      {"a1", "b1"} <= set(ids2) and [info_of(r)["SVTYPE"] for r in body(out2) if r[2] in ("a1", "b1")] == ["DEL", "DUP"],
      str(ids2))
check("only the mate of a record is dropped, not another record of the same junction",
      ids2 == ["a1", "b1", "c1"] and counts2["mates_dropped"] == 1, str(ids2))

# a file with no breakend to change is returned as it is
plain = HEADER + [lines[7], lines[8], lines[6]]
out3, counts3 = tb.convert(plain)
check("nothing to change: the file is byte for byte the same", out3 == plain)

# ---- how a record and a row are read after the merge ---------------------------
check("record: a typed record by its type",
      [tb.record_class(t, "chr1", 1, "<X>") for t in ("DEL", "DUP", "DUP:TANDEM", "INV", "INS")]
      == ["DEL", "DUP", "DUP", "INV", "INS"])
check("record: a breakend within one chromosome by its orientation",
      tb.record_class("BND", "chr1", 1000, "A[chr1:2000[") == "DEL"
      and tb.record_class("BND", "chr1", 1000, "]chr1:2000]A") == "DUP"
      and tb.record_class("BND", "chr1", 1000, "A]chr1:2000]") == "INV")
check("record: a breakend between chromosomes", tb.record_class("BND", "chr1", 1000, "A[chr2:2000[") == "TRA")
check("row: between chromosomes", tb.row_class("TRA", "chr1", "chr2", "++") == "TRA")
check("row: orientation before label", tb.row_class("INV", "chr1", "chr1", "+-") == "DEL")
check("row: label where there is no orientation", tb.row_class("DUP", "chr1", "chr1", "") == "DUP")
check("row: an insertion has no orientation of its own", tb.row_class("INS", "chr1", "chr1", "+-") == "INS")
check("row: neither", tb.row_class("", "chr1", "chr1", "") == "")

# ---- its place in the pipeline ---------------------------------------------------
module = (REPO / "modules" / "local" / "survivor_merge.nf").read_text()
script = module.split("\n    script:", 1)[1].split("\n    stub:", 1)[0]
check("merge module: the script runs the step", "type_breakends_by_orientation.py \\${c}.vcf" in script)
check("merge module: after the mates are collapsed, before the list of files is written",
      0 <= script.find("collapse_bnd_mates.py") < script.find("type_breakends_by_orientation.py \\${c}.vcf")
      < script.find(": > vcflist.txt"))
check("merge module: only where the workflow says so",
      'if [[ "${typed}" == yes ]]' in script and "def typed = by_orientation ? 'yes' : 'no'" in script)
check("merge module: the value is an input, not read from the panel block",
      "val(by_orientation)" in module.split("output:")[0] and "params.panels" not in script)

workflow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("workflow: the value comes from the panel block",
      workflow.count("params.panels[meta.panel]?.junctions_by_orientation ? true : false") >= 1)

panels = (REPO / "conf" / "panels.config").read_text()
blocks = re.findall(r"\n        (\w+) \{\n(.*?)\n        \}", panels, re.S)
with_key = [name for name, text in blocks if re.search(r"^\s*junctions_by_orientation\s*=\s*true", text, re.M)]
check("panels: blocks read", len(blocks) >= 2, str([b[0] for b in blocks]))
check("panels: those of the present set the key, no legacy panel does", with_key == panel_blocks.present(), str(with_key))
utils = (REPO / "subworkflows" / "local" / "utils.nf").read_text()
check("launch check: the key is not read as a file",
      "'junctions_by_orientation'" in utils.split("def notFiles", 1)[1].split("]", 1)[0])

script_file = REPO / "bin" / "type_breakends_by_orientation.py"
check("the script is executable (part of the cache key of the tasks that name it)",
      bool(script_file.stat().st_mode & 0o111))
text = script_file.read_text()
check("the script names no chromosome, gene or caller",
      not re.search(r"\b(chr[0-9XY]+|sniffles|cutesv|severus|savana)\b", text, re.I), "")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
