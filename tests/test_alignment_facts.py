#!/usr/bin/env python3
"""
test_alignment_facts.py

Two facts read from the alignments (bin/junctions_on_hg38.py, bin/allele_molecules.py), on reads
made up here:

  1  the table of the limits: a rule missing, unknown, twice or no whole number stops
  2  an alignment as a piece of its read: clipped bases, gaps, either direction
  3  the reads of a junction on GRCh38: whole there; split there too; whole but with a gap at
     the break; too short a piece beside the break; a read that is not on GRCh38; a read whose
     own alignments do not change over at the junction; a deletion and an insertion inside one
     alignment; one row for each junction, reportable rows only
  4  an alignment that is not the one the table was counted from stops the step
  5  the molecules behind an alternate allele: two strands of one molecule count once; another
     base, a low mapping quality, a supplementary record do not count; an insertion and a
     deletion by their length, near their place; a row that is no change of bases; the words
     where the caller counts another number; one variant in two tables
  6  neither script writes to a table it reads, and the pipeline hands both tables to the report
     alone

  python3 tests/test_alignment_facts.py        needs pysam
"""

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import alignment_facts as facts  # noqa: E402
import allele_molecules  # noqa: E402
import junctions_on_hg38 as on_hg38  # noqa: E402
import pysam  # noqa: E402

LIMITS, EVIDENCE = REPO / "assets" / "alignment_fact_rules.tsv", REPO / "assets" / "al_evidence_rules.tsv"
PASSES, FAILURES = 0, []
M, I, D, S, H = 0, 1, 2, 4, 5
CONTIGS = ["chrQ", "chrR"]
HEADER = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": 200000} for c in CONTIGS], "RG": [{"ID": "RUN", "SM": "S"}]}
LETTERS = "MIDNSHP=X"


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def bam(path, records):
    """records: dict(name, chrom, at, cigar, reverse, mapq, flag, seq, sa, tags)"""
    with pysam.AlignmentFile(str(path), "wb", header=HEADER) as fh:
        for r in sorted(records, key=lambda r: (CONTIGS.index(r["chrom"]), r["at"])):
            a = pysam.AlignedSegment(fh.header)
            a.query_name, a.reference_id, a.reference_start, a.mapping_quality = r["name"], CONTIGS.index(r["chrom"]), r["at"], r.get("mapq", 60)
            a.flag = (16 if r.get("reverse") else 0) | r.get("flag", 0)
            a.cigartuples = r["cigar"]
            a.query_sequence = r.get("seq") or "A" * sum(n for op, n in r["cigar"] if op in (M, I, S))
            if r.get("sa"):
                a.set_tag("SA", "".join(f"{c},{at + 1},{strand},{''.join(f'{n}{LETTERS[op]}' for op, n in cigar)},60,0;" for c, at, strand, cigar in r["sa"]))
            for tag, value in (r.get("tags") or {}).items():
                a.set_tag(tag, value)
            fh.write(a)
    pysam.index(str(path))
    return path


def split(name, first, second):
    """The two records of a read whose alignments are first and second: (chrom, at, strand, cigar)."""
    out = []
    for one, other, flag in ((first, second, 0), (second, first, 0x800)):
        out.append(dict(name=name, chrom=one[0], at=one[1], cigar=one[3], reverse=one[2] == "-", flag=flag, sa=[other]))
    return out


def table(path, header, rows, notes=("a note",)):
    path.write_text("".join(f"# {n}\n" for n in notes) + "".join("\t".join(map(str, r)) + "\n" for r in [header] + rows))
    return path


def read(path):
    with open(path) as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))


def limits(tmp):
    good = facts.load(LIMITS)
    check("1 the limits of the pipeline", set(good) == set(facts.RULES) and all(v > 0 for v in good.values()), good)
    text = LIMITS.read_text()
    line = next(ln for ln in text.splitlines() if ln.startswith("one_piece_gap_bp"))
    for what, now, said in (("missing", text.replace(line + "\n", ""), "no rule one_piece_gap_bp"), ("twice", text + line + "\n", "listed twice"),
                            ("unknown", text + line.replace("one_piece_gap_bp", "other"), "unknown"), ("no whole number", text.replace(line, line.replace("\t50\t", "\t5.5\t")), "whole number")):
        path = tmp / "limits.tsv"
        path.write_text(now)
        try:
            facts.load(path)
            check(f"1 a rule {what} stops", False)
        except facts.FactError as exc:
            check(f"1 a rule {what} stops", said in str(exc), exc)


def pieces():
    ahead = facts.piece("chrQ", 100, False, [(H, 30), (M, 100), (D, 60), (M, 100), (I, 70), (M, 50), (S, 20)], 50)
    check("2 the stretch of the read and the gaps", ahead[1:6] == (100, 410, False, 30, 350) and ahead.gaps == [("D", 200, 60, 130), ("I", 360, 70, 230)], ahead)
    back = facts.piece("chrQ", 100, True, [(S, 30), (M, 100), (D, 60), (M, 100), (S, 20)], 50)
    check("2 a read on the other strand is counted from its own start", (back.first, back.last) == (20, 220) and back.gaps == [("D", 200, 60, 120)], back)
    check("2 a gap below the limit is none", facts.piece("chrQ", 0, False, [(M, 10), (D, 49), (M, 10)], 50).gaps == [])


def junctions(tmp):
    head = "junction_id sv_id sv_type chrom_a pos_a chrom_b pos_b callers reportable junction_reads".split()
    left, right = ("chrQ", 8000, "+", [(M, 2000), (S, 2000)]), ("chrR", 50000, "+", [(S, 2000), (M, 2000)])
    t2t, there = [], []
    whole = dict(chrom="chrQ", at=30000, cigar=[(M, 4000)])
    for name in "abcdef":
        t2t += split(name, left, right)
    there += [dict(whole, name="a"), dict(whole, name="b", reverse=True)]                             # whole on GRCh38, on either strand
    there += split("c", left, right)                                                                 # split there too
    there += [dict(whole, name="d", cigar=[(M, 1950), (D, 60), (M, 2050)])]                          # a gap beside the break
    there += [dict(whole, name="e", cigar=[(M, 2150), (S, 1850)])]                                   # 150 bases after it
    #                                                                                                 "f" is not on GRCh38
    # a deletion inside one alignment, and one the read shows by two
    t2t += [dict(name="g", chrom="chrQ", at=60000, cigar=[(M, 1000), (D, 3000), (M, 1000)]),
            dict(name="h", chrom="chrQ", at=60000, cigar=[(M, 1000), (D, 3000), (M, 1000)], reverse=True)]
    there += [dict(name="g", chrom="chrQ", at=90000, cigar=[(M, 2000)]), dict(name="h", chrom="chrQ", at=90000, cigar=[(M, 1000), (D, 3000), (M, 1000)], reverse=True)]
    rows = [["J1", "s1", "BND", "chrQ", 10000, "chrR", 50000, "x", "yes", 6], ["J1", "s2", "BND", "chrQ", 10010, "chrR", 50010, "y", "yes", 6],
            ["J2", "s3", "DEL", "chrQ", 61000, "chrQ", 64000, "x", "yes", 2], ["J3", "s4", "DEL", "chrQ", 100000, "chrQ", 110000, "x", "no", ""],
            ["J4", "s5", "DEL", "chrQ", 120000, "chrQ", 130000, "x", "yes", 0]]
    here, other = bam(tmp / "t2t.bam", t2t), bam(tmp / "hg38.bam", there)
    listed = table(tmp / "j.tsv", head, rows)
    before = listed.read_bytes()

    def run(path, *more):
        out = tmp / "facts.tsv"
        done = subprocess.run([sys.executable, str(REPO / "bin" / "junctions_on_hg38.py"), "--table", str(path), "--bam", str(here), "--hg38-bam", str(other), "--rules", str(EVIDENCE),
                               "--fact-rules", str(LIMITS), "--threads", "2", "--output", str(out), *more], capture_output=True, text=True, cwd=tmp)
        return done, {r["junction_id"]: r for r in read(out)} if done.returncode == 0 else {}
    for more in ((), ("--by-type",)):
        done, said = run(listed, *more)
        check(f"3 one row for each junction of the reportable rows {more}", list(said) == ["J1", "J2", "J4"], done.stderr + str(said))
        if len(said) != 3:
            return
        check(f"3 whole, split, with a gap, too short, not there {more}", (said["J1"]["reads"], said["J1"]["reads_compared"], said["J1"]["hg38_one_piece"]) == ("6", "6", "2 of 6 reads") and said["J1"]["hg38_all_in_one_piece"] == "no", said["J1"])
        check(f"3 a deletion inside one alignment {more}", said["J2"]["hg38_one_piece"] == "1 of 2 reads", said["J2"])
        check(f"3 a junction without a read {more}", said["J4"]["hg38_one_piece"] == said["J4"]["hg38_all_in_one_piece"] == "not counted", said["J4"])
    check("6 the table of the junctions is not changed", listed.read_bytes() == before)
    rows[0][-1] = rows[1][-1] = 5
    done, _none = run(table(tmp / "other.tsv", head, rows))
    check("4 another number of reads stops the step", done.returncode == 1 and "it is not the one the table was counted from" in done.stderr, done.stderr)
    put_in = facts.piece("chrQ", 0, False, [(M, 1000), (I, 300), (M, 1000)], 50)
    turned = facts.piece("chrQ", 0, True, [(M, 1000), (I, 300), (M, 1000)], 50)
    ends = (("chrQ", 1000), ("chrQ", 1001))
    check("3 the bases of an insertion lie between its two sides, whichever way the read runs",
          [on_hg38.breaks([p], ends, 100) for p in (put_in, turned)] == [[(1000, 1300, 1000, 1000)]] * 2, on_hg38.breaks([turned], ends, 100))
    check("3 a read that does not change over at the junction has no place for the break", on_hg38.breaks([put_in], (("chrQ", 5000), ("chrQ", 9000)), 100) == [])
    check("3 the words", [on_hg38.in_words(*n) for n in ((0, 40, 40), (0, 38, 40), (1, 1, 1), (0, 0, 3))] ==
          ["0 of 40 reads", "0 of 38 reads, 2 more not placed", "1 of 1 read", "not placed in 3 reads"])


def alleles(tmp):
    def tags(channel, second, seconds=10.0):
        return dict(RG="RUN", ch=channel, st=f"2026-01-01T00:00:{second:02d}+00:00", du=seconds)

    def one(name, seq="T", **of):
        base = dict(name=name, chrom="chrQ", at=1000, cigar=[(M, 1000)], seq="A" * 500 + seq + "A" * 499)
        return {**base, **of}

    def length(name, op, size, at=500, **of):
        cigar = [(M, at), (op, size), (M, 1000 - at)]
        return dict(dict(name=name, chrom="chrR", at=1000, cigar=cigar), **of)
    reads = [one("a", tags=tags(1, 0)), one("b", tags=tags(1, 11), reverse=True),              # two strands of one molecule
             one("c", tags=tags(1, 40)), one("d", tags=tags(2, 0)), one("e"),                 # another molecule, another pore, no pore
             one("f", seq="G", tags=tags(3, 0)), one("g", seq="A", tags=tags(4, 0)),
             one("h", mapq=4, tags=tags(5, 0)), one("i", flag=0x800, tags=tags(6, 0)), one("k", flag=0x100, tags=tags(7, 0))]
    reads += [length("l", I, 20, tags=tags(8, 0)), length("m", I, 23, at=510, tags=tags(9, 0)), length("n", I, 26, tags=tags(10, 0)), length("o", I, 20, at=530, tags=tags(11, 0)),
              length("p", D, 20, tags=tags(12, 0))]
    path = bam(tmp / "calls.bam", reads)
    head = "Chr Start End Ref Alt ALT_COUNT".split()
    first = table(tmp / "a.tsv", head, [["chrQ", 1501, 1501, "A", "T", 5], ["chrQ", 1501, 1501, "A", "G", 2], ["chrR", 1500, 1500, "A", "A" + "C" * 20, 2], ["chrR", 1500, 1520, "A" * 21, "A", 1]])
    second = table(tmp / "b.tsv", head, [["chrQ", 1501, 1501, "A", "T", 5], ["chrQ", 1700, 1700, "A", "<DEL>", 3], ["chrQ", 1600, 1600, "A", "C", 1]])
    before = first.read_bytes() + second.read_bytes()

    def run(*tables):
        out = tmp / "alleles.tsv"
        done = subprocess.run([sys.executable, str(REPO / "bin" / "allele_molecules.py"), *[w for t in tables for w in ("--table", str(t))], "--bam", str(path), "--rules", str(EVIDENCE),
                               "--fact-rules", str(LIMITS), "--threads", "2", "--output", str(out)], capture_output=True, text=True)
        return done, read(out) if done.returncode == 0 else []
    done, said = run(first, second)
    check("5 one row for each variant of the tables", [(r["Start"], r["Alt"][:5]) for r in said] == [("1501", "T"), ("1501", "G"), ("1500", "ACCCC"), ("1500", "A"), ("1700", "<DEL>"), ("1600", "C")], done.stderr + str(said))
    if len(said) != 6:
        return
    check("5 two strands count once; another base, a low mapping quality and a second record do not count",
          [said[0][c] for c in allele_molecules.COLUMNS[5:]] == ["5", "4", "1", "4 molecules"], said[0])
    check("5 another number of reads than the caller counts is said", said[1]["alt_molecules"] == "1 molecule (1 read found)", said[1])
    check("5 an insertion by its length, near its place", (said[2]["alt_reads_found"], said[2]["alt_molecules"]) == ("2", "2 molecules"), said[2])
    check("5 a deletion of the same length", said[3]["alt_molecules"] == "1 molecule", said[3])
    check("5 no change of bases: not counted", {said[4][c] for c in allele_molecules.COLUMNS[5:]} == {"not counted"}, said[4])
    check("5 a variant on no read", said[5]["alt_molecules"] == "0 molecules (0 reads found)", said[5])
    check("6 the tables of the variants are not changed", first.read_bytes() + second.read_bytes() == before)
    done, _none = run(first, table(tmp / "c.tsv", head, [["chrQ", 1501, 1501, "A", "T", 6]]))
    check("5 two tables that count one variant differently stop the step", done.returncode == 1 and "another number of reads" in done.stderr, done.stderr)


def pipeline():
    flow = (REPO / "workflows" / "al_awgs.nf").read_text()
    config, settings = (REPO / "nextflow.config").read_text(), (REPO / "conf" / "modules.config").read_text()
    check("6 the limits are a table under assets", 'alignment_fact_rules      = "${projectDir}/assets/alignment_fact_rules.tsv"' in config)
    for process, kind, script in (("JUNCTIONS_ON_HG38", "junctions_on_hg38", on_hg38), ("ALLELE_MOLECULES", "allele_molecules", allele_molecules)):
        module = (REPO / "modules" / "local" / f"{kind}.nf").read_text()
        check(f"6 {kind}: its table goes to the report and nowhere else", len(re.findall(process + r"\.out\.(?!table,)", flow)) == 0 and
              re.search(rf"{kind}\s+: {process}\.out\.table,", flow) is not None and flow.count(f"{process}.out") == 1)
        used = set(re.findall(r"^import (\w+)", Path(script.__file__).read_text(), re.M))
        here = {p.stem for p in (REPO / "bin").glob("*.py")}
        check(f"6 {kind}: the module names the scripts the step rests on", all(f"{name}.py" in module for name in (used & here)), used & here)
        check(f"6 {kind}: published, with a stub", f"withName: {process} {{" in settings and f"touch ${{meta.id}}.{kind}.tsv" in module)
    # the others are the reads at the hotspots and on each strand (test_normal_reads.py) and the lists of the normals (test_normal_lists.py)
    check("6 both run for a sample with a report, of a panel with evidence rules", "return hasCaseReport(meta) && params.panels[meta.panel]?.evidence_rules" in flow and flow.count("{ meta, _table -> readsAlignmentFacts(meta) }") == 4)


def main():
    with tempfile.TemporaryDirectory(prefix="alignment_facts_") as folder:
        tmp = Path(folder)
        limits(tmp)
        pieces()
        junctions(tmp)
        alleles(tmp)
    pipeline()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
