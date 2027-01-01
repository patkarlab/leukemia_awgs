#!/usr/bin/env python3
"""
test_cnv_junctions.py

The losses made in the reads of a normal (tools/measure_cnv_junctions.py), on made-up data.

  1. a cut read     the bases inside the piece are gone and no other, on both strands, with a gap in the alignment and where the read
                    ends inside the piece
  2. the callers    the records of each kind of file, both edges, and the table of what was found

Usage: python3 tests/test_cnv_junctions.py
"""
import csv
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bin")]
import measure_cnv_junctions as junctions  # noqa: E402

PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def table(path):
    with open(path) as handle:
        return list(csv.DictReader((ln for ln in handle if not ln.startswith("#")), delimiter="\t"))


def read_of(cigar, at, reverse=False):
    return SimpleNamespace(cigartuples=cigar, reference_start=at, is_reverse=reverse)


def cuts():
    letters = "".join(chr(33 + i) for i in range(90))

    def left(read, start, end):
        blocks, n = junctions.aligned(read)
        stretch = junctions.cut(blocks, read.is_reverse, start, end)
        return junctions.without(letters[:n], list(range(n)), [stretch] if stretch else [])
    # 10 clipped, 30 aligned at 100, a gap of 5, 20 aligned at 135, 3 inserted, 17 aligned at 155
    cigar = [(4, 10), (0, 30), (2, 5), (0, 20), (1, 3), (0, 17)]
    check("1 inside one stretch", left(read_of(cigar, 100), 110, 120) == (letters[:20] + letters[30:80], [*range(20), *range(30, 80)]))
    check("1 over the gap and the inserted bases", left(read_of(cigar, 100), 120, 160)[0] == letters[:30] + letters[68:80], left(read_of(cigar, 100), 120, 160)[0])
    check("1 the read ends inside", left(read_of(cigar, 100), 150, 400)[0] == letters[:55], left(read_of(cigar, 100), 150, 400)[0])
    check("1 a piece it does not reach", left(read_of(cigar, 100), 500, 600)[0] == letters[:80])
    # the other strand: the first base of the read lies at the end of the alignment
    check("1 on the other strand", left(read_of([(0, 50)], 100, True), 100, 110)[0] == letters[:40] and left(read_of([(4, 5), (0, 50)], 100, True), 140, 150)[0] == letters[10:55])
    check("1 two stretches that overlap", junctions.without("ABCDEFGH", list(range(8)), [(1, 3), (2, 5)]) == ("AFGH", [0, 5, 6, 7]))


def callers(tmp):
    vcf = tmp / "a.vcf"
    vcf.write_text("##x\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n" + "".join("\t".join(r) + "\n" for r in [
        ("chrA", "100", "1", "N", "<DEL>", ".", "PASS", "SVTYPE=DEL;END=900;SVLEN=-800"), ("chrA", "100", "2", "N", "<DEL>", ".", "x", "SVTYPE=DEL;SVLEN=-50"),
        ("chrA", "300", "3", "N", "<DUP>", ".", "PASS", "SVTYPE=DUP;END=400"), ("chrA", "950", "4", "N", "]chrA:120]N", ".", "PASS", "SVTYPE=BND"), ("chrA", "950", "5", "N", "N[chrB:120[", ".", "PASS", "SVTYPE=BND")]))
    got = junctions.records(vcf)
    check("2 deletions and joined ends of one chromosome", got == [("chrA", 100, 900), ("chrA", 100, 150), ("chrA", 120, 950)], got)
    made = ["gene\tregion\tsize\tcells_pct\tchrom\tstart\tend\tlength_bp\tmolecules\tpicked\tgone", "G1\tR1\tone exon\t100\tchrA\t110\t890\t780\t9\t9\t0", "G2\tR2\tone exon\t100\tchrB\t110\t890\t780\t9\t9\t0"]
    (tmp / "made.tsv").write_text("\n".join(made) + "\n")
    (tmp / "table.tsv").write_text("sv_type\tchrom_a\tpos_a\tchrom_b\tpos_b\tsupport_reads\nDEL\tchrA\t900\tchrA\t100\t8\nDUP\tchrB\t100\tchrB\t900\t8\n")
    junctions.main(["count", "--made", str(tmp / "made.tsv"), "--table", str(tmp / "table.tsv"), "--near", "20", "--sniffles", str(vcf), "--out", str(tmp / "found.tsv")])
    said = [(r["sniffles"], r["cutesv"], r["in_table"], r["support_reads"]) for r in table(tmp / "found.tsv")]
    check("2 each made loss with what the callers and the table say of it", said == [("yes", ".", "yes", "8"), ("no", ".", "no", ".")], said)
    (tmp / "n.txt").write_text("Chr_1\tPos_1\tDir_1\tChr_2\tPos_2\tDir_2\nchrA\t700\t+\tchrA\t200\t-\nchrA\t1\t+\tchrB\t2\t-\n")
    check("2 the table of nanomonsv", junctions.records(tmp / "n.txt") == [("chrA", 200, 700)])
    check("2 both edges have to fit", junctions.at_both_edges(got, "chrA", 90, 910, 20) and not junctions.at_both_edges(got, "chrA", 90, 500, 20) and not junctions.at_both_edges(got, "chrB", 90, 910, 20))


def main():
    cuts()
    with tempfile.TemporaryDirectory(prefix="junctions_") as folder:
        callers(Path(folder))
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
