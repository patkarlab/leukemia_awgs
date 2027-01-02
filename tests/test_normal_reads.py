#!/usr/bin/env python3
"""
test_normal_reads.py

The reads at every hotspot and on each strand, beside the normals (bin/normal_reads.py,
bin/hotspot_reads.py, bin/variant_strands.py), on a made-up gene and made-up reads:

  1  the table of the limits and words: a rule missing, unknown, twice or no number stops
  2  the word: above, as in, too few; one read alone is too few unless the normals have it;
     the lowest number of reads that stands above; the chance worked out by hand
  3  the place of a hotspot: a residue, a range, a residue of the other strand, a codon over two
     exons, an exon, a frameshift, a region of its own table; and each reason for "not placed"
     a frameshift is told by the first residue that differs, on both strands: a base put in
     anywhere in the repeat before the codon counts, one taken out there is of another residue
  4  the reads at a hotspot: no read, one changed read, two changed reads of one molecule, both
     strands, a base of low quality, a gap, an inserted piece, too few reads; another change at the
     residue, the amino acid that stays; the callers; a gene on the other strand
  5  the normals: the numbers in words, a normal that is the sample itself is left out, an
     alignment that is not the one of the table stops, a table that names a sample stops
  6  the line on a small variant: it stands only where all three hold, and with other words where
     the normals were not read; no line for a change of another kind
  7  the panels of the repository: every hotspot is placed or has a reason
  8  the step: the scripts it names, its three tables, who reads them

  python3 tests/test_normal_reads.py        needs pysam, bgzip and tabix
"""

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import hotspot_reads  # noqa: E402
import normal_reads  # noqa: E402
import pysam  # noqa: E402
import variant_strands  # noqa: E402

ASSETS = REPO / "assets"
RULES = ASSETS / "normal_read_rules.tsv"
PASSES, FAILURES = 0, []
CONTIG, SIZE = "chrQ", 6000
TURN = str.maketrans("ACGT", "TGCA")
# the gene GENEP on the forward strand: two exons, the codon of residue 34 over both; GENEM on the
# reverse strand, one exon. Every codon is GCT (A) but those set below.
PLUS = {5: "CGT", 10: "GTT", 12: "GGT", 20: "GCG", 34: "TGG", 40: "AAA"}
MINUS = {7: "CGT"}


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def genome():
    """The bases of the contig, and the table of the transcripts."""
    coding = "".join(PLUS.get(n, "GCT") for n in range(1, 61))
    bases = list("ATTCA" * (SIZE // 5))
    bases[1000:1100], bases[1500:1580] = coding[:100], coding[100:]
    other = "".join(MINUS.get(n, "GCT") for n in range(1, 41)).translate(TURN)[::-1]
    bases[3000:3120] = other
    head = "gene transcript chrom strand exon_starts exon_ends coding_start coding_end".split()
    rows = [["GENEP", "NM_1", CONTIG, "+", "1000,1500", "1100,1580", 1000, 1580], ["GENEM", "NM_2", CONTIG, "-", "3000", "3120", 3000, 3120],
            ["GENED", "NM_3", CONTIG, "+", "4000", "4030", 4000, 4030], ["GENED", "NM_4", CONTIG, "+", "4100", "4130", 4100, 4130]]
    return "".join(bases), [head] + rows


def table(path, rows, note="# a note\n"):
    path.write_text(note + "".join("\t".join(map(str, r)) + "\n" for r in rows))
    return path


def read(path):
    with open(path) as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))


def bam(path, text, reads):
    """reads: (first, last, {place: base}, dict(reverse, low, cut, insert, tags, mapq)); places from 0."""
    header = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": CONTIG, "LN": len(text)}], "RG": [{"ID": "RUN", "SM": "S"}]}
    with pysam.AlignmentFile(str(path), "wb", header=header) as fh:
        for n, (first, last, changed, of) in enumerate(sorted(reads, key=lambda r: r[0])):
            a = pysam.AlignedSegment(fh.header)
            a.query_name, a.reference_id, a.reference_start, a.mapping_quality = f"{path.stem}_{n}", 0, first, of.get("mapq", 60)
            a.flag = 16 if of.get("reverse") else 0
            bases = [changed.get(p, text[p]) for p in range(first, last)]
            cigar = [(0, last - first)]
            quality = [3 if p in of.get("low", ()) else 40 for p in range(first, last)]
            if "cut" in of:
                at, size = of["cut"]
                del bases[at - first:at - first + size], quality[at - first:at - first + size]
                cigar = [(0, at - first), (2, size), (0, last - at - size)]
            if "insert" in of:
                at, piece = of["insert"]
                bases[at - first:at - first], quality[at - first:at - first] = list(piece), [40] * len(piece)
                cigar = [(0, at - first), (1, len(piece)), (0, last - at)]
            a.query_sequence, a.cigartuples = "".join(bases), cigar
            a.query_qualities = pysam.qualitystring_to_array("".join(chr(33 + q) for q in quality))
            for tag, value in of.get("tags", {}).items():
                a.set_tag(tag, value)
            fh.write(a)
    pysam.index(str(path))
    return path


def plain(n, first=900, last=1700, start=0, **of):
    return [(first, last, {}, dict(of, reverse=(start + i) % 2 == 1)) for i in range(n)]


def limits(tmp):
    rules, words = normal_reads.load_rules(RULES)
    check("1 the rules and words of the pipeline", set(rules) == set(normal_reads.RULES) and set(words) == set(normal_reads.WORDS))
    text = RULES.read_text()
    check("1 the limits are marked provisional", "All limits are provisional" in text)
    check("1 the words never say that a change is false", not re.search(r"\b(false|artefact|not real)\b", " ".join(words.values())), words)
    line = next(ln for ln in text.splitlines() if ln.startswith("hotspot_min_reads"))
    for what, now, said in (("missing", text.replace(line + "\n", ""), "no rule hotspot_min_reads"), ("twice", text + line + "\n", "listed twice"),
                            ("unknown", text + line.replace("hotspot_min_reads", "other") + "\n", "unknown"), ("no number", text.replace(line, line.replace("\t15\t", "\tten\t")), "is not a number")):
        path = tmp / "limits.tsv"
        path.write_text(now)
        try:
            normal_reads.load_rules(path)
            check(f"1 a rule {what} stops", False)
        except normal_reads.ReadError as exc:
            check(f"1 a rule {what} stops", said in str(exc), exc)
    return rules, words


def word(rules, words):
    # 2 of 4 against 0 of 4: C(4,2) / C(8,4) x ... by hand: C(2,2) C(6,2) / C(8,4) = 15/70
    check("2 the chance by hand", abs(normal_reads.chance(2, 4, 0, 4) - 15 / 70) < 1e-12 and normal_reads.chance(0, 9, 3, 9) == 1.0)
    seen = {n: normal_reads.word(*n, rules) for n in ((20, 40, 0, 120), (3, 50, 9, 120), (1, 10, 0, 1200), (2, 80, 0, 100), (1, 50, 2, 120), (9, 20, 0, 12), (0, 40, 4, 120))}
    check("2 the word", list(seen.values()) == ["above", "as_in", "too_few", "too_few", "as_in", "too_few", "as_in"], seen)
    low = normal_reads.lowest_above(50, 0, 120, rules)
    check("2 the fewest reads that stand above", normal_reads.word(low, 50, 0, 120, rules) == "above" and normal_reads.word(low - 1, 50, 0, 120, rules) != "above"
          and low < normal_reads.lowest_above(50, 9, 120, rules) and normal_reads.lowest_above(50, 0, 10, rules) is None, low)
    check("2 the numbers in words", normal_reads.in_normals([(3, 60), (0, 60), (1, 56)], rules, words) == ("normals: 4 of 176 reads, in 2 of 3", 4, 176)
          and normal_reads.in_normals([(0, 60), (0, 5)], rules, words)[0] == "normals: 0 of 65 reads, in 0 of 1"
          and normal_reads.in_normals([(0, 10), (0, 5)], rules, words)[0] == "normals: not read there (15 reads)")


LINES = ("pieces of 1 or 2 bases", "pieces of 3 bases or more")
HEAD = ["Gene", "Hotspot", "Match_Type", "Disease_Context"]
HOTSPOTS = [("GENEP", "R5", "residue"), ("GENEP", "V10F", "specific_aa"), ("GENEP", "G12", "residue"), ("GENEP", "A20", "residue"), ("GENEP", "W34", "residue"),
            ("GENEP", "exon1_indel", "exon_indel_exon1"), ("GENEP", "K40fs", "residue_40_41"), ("GENEP", "zone", "exon_indel_zone"), ("GENEM", "R7", "residue"),
            ("GENEP", "R5C", "specific_aa"), ("GENEP", "ring", "residue_50_52"),
            ("GENEP", "any", "gene_lof"), ("GENEP", "fused", "fusion"), ("GENEX", "R5", "residue"), ("GENED", "A2", "residue"), ("GENEP", "K5", "residue"), ("GENEP", "A99", "residue"),
            ("GENEP", "word", "exon_indel_word"), ("GENEP", "exon9", "exon_indel_exon9"), ("GENEP", "word", "residue")]


def handed(tmp, text, transcripts):
    (tmp / "ref.fa").write_text(f">{CONTIG}\n{text}\n")
    pysam.faidx(str(tmp / "ref.fa"))
    table(tmp / "transcripts.tsv", transcripts)
    table(tmp / "regions.tsv", [["gene", "hotspot", "first_residue", "last_residue", "basis"], ["GENEP", "zone", 45, 48, "made up"]])
    table(tmp / "hotspots.tsv", [HEAD] + [[*h, "Some_disease"] for h in HOTSPOTS])
    every = [["Chr", "Start", "End", "Ref", "Alt", "Filter", "Callers", "VariantCaller_Count"],
             [CONTIG, 1014, 1014, "G", "A", "PASS", "Clair3,DeepSomatic", 2], [CONTIG, 1028, 1028, "G", "T", "LOW_CALLERS", "none", 0]]
    table(tmp / "every.tsv", every, note="")
    subprocess.run(["bgzip", "-f", "every.tsv"], cwd=tmp, check=True)
    subprocess.run(["tabix", "-f", "-S", "1", "-s", "1", "-b", "2", "-e", "3", "every.tsv.gz"], cwd=tmp, check=True)


def places(tmp):
    with pysam.FastaFile(str(tmp / "ref.fa")) as reference:
        rows = read(tmp / "hotspots.tsv")
        known = hotspot_reads.transcripts(tmp / "transcripts.tsv", {r["Gene"] for r in rows})
        placed, left = hotspot_reads.spots(rows, known, read(tmp / "regions.tsv"), reference, dict(allele_shift_bp=12))
    words = normal_reads.load_rules(RULES)[1]
    at = {s.name(words): s for s in placed}
    check("3 the codons", at["GENEP R5"].places == [1012, 1013, 1014] and at["GENEP W34"].places == [1099, 1500, 1501] and at["GENEM R7"].places == [3101, 3100, 3099],
          {k: s.places for k, s in at.items()})
    check("3 a range is a hotspot for each residue", {"GENEP A50", "GENEP A51", "GENEP A52"} <= set(at), sorted(at))
    check("3 two rows of one place are one hotspot", at["GENEP R5"].rows == ["R5", "R5C"] and at["GENEP R5"].named == {None, "C"}, at["GENEP R5"].rows)
    check("3 the regions", at[f"GENEP exon 1: {LINES[1]}"].places == (1000, 1100) and at[f"GENEP residues 45 to 48: {LINES[0]}"].span == (1532, 1544)
          and at[f"GENEP residues 40 to 41: {LINES[0]}"].frame and not at[f"GENEP exon 1: {LINES[0]}"].frame, [at[k].places for k in at if at[k].pieces])
    said = {(g, n): reason for g, n, reason, _r, _d in left}
    want = {("GENEP", "any"): "whole gene", ("GENEP", "fused"): "rearrangement", ("GENEX", "R5"): "no transcript", ("GENED", "A2"): "more than one place", ("GENEP", "K5"): "is R and not K",
            ("GENEP", "A99"): "has no residue 99", ("GENEP", "exon9"): "has no exon 9"}
    check("3 each reason", all(part in said.get(key, "") for key, part in want.items()) and len(left) == len(want) + 2, said)


def hotspots(tmp, text):
    pore = {"RG": "RUN", "ch": 1, "du": 10.0}
    one = [dict(pore, st="2026-01-01T00:00:00+00:00"), dict(pore, st="2026-01-01T00:00:11+00:00")]
    first, second = (900, 1300), (1400, 1700)
    reads = plain(20, *first) + plain(20, *second) + plain(16, 1000, 1600) + plain(8, 2900, 3300)
    reads += [(*first, {1013: "A"}, dict(reverse=n % 2 == 1)) for n in range(12)]                        # R5H, both strands, called
    reads += [(*first, {1027: "T"}, dict(tags=one[n], reverse=n == 1)) for n in range(2)]                # V10F, GTT > TTT: two strands of one molecule
    reads += [(*first, {1034: "A"}, {})]                                                                 # one read, G12D
    reads += [(*first, {1033: "A"}, dict(low=(1034,)))]                                                  # a base of low quality beside it
    reads += [(*first, {}, dict(cut=(1057, 3)))]                                                         # a gap in A20
    reads += [(*first, {}, dict(insert=(1070, "ACGTA"))), (*first, {}, dict(insert=(1072, "ACGTA"), reverse=True))]
    reads += [(*first, {1059: "A"}, {})]                                                                 # A20: GCG > GCA, the amino acid stays
    reads += [(2900, 3300, {3100: "T"}, {})] * 9                                                         # GENEM R7: CGT > CAT on the reverse strand
    sample = bam(tmp / "sample.bam", text, reads)
    theirs = [bam(tmp / f"normal{n}.bam", text, plain(40, *first, start=n) + plain(40, *second) + plain(20, 2900, 3300)) for n in (1, 2)]
    listed = [["normal", "alignment", "bytes"]] + [[n, p.name, p.stat().st_size] for n, p in ((1, theirs[0]), (2, sample), (3, theirs[1]))]
    normals = table(tmp / "normals.tsv", listed)

    def run(*more, code=0):
        done = subprocess.run([sys.executable, str(REPO / "bin" / "hotspot_reads.py"), "--hotspots", tmp / "hotspots.tsv", "--regions", tmp / "regions.tsv", "--transcripts", tmp / "transcripts.tsv",
                               "--bam", sample, "--reference", tmp / "ref.fa", "--read-rules", RULES, "--fact-rules", ASSETS / "alignment_fact_rules.tsv",
                               "--rules", ASSETS / "al_evidence_rules.tsv", "--output", tmp / "h.tsv", "--output-changes", tmp / "c.tsv", *more], capture_output=True, text=True)
        if done.returncode != code:
            check("4 the script runs", False, done.stderr)
        return done, {r["hotspot"]: r for r in read(tmp / "h.tsv")} if not code else {}, read(tmp / "c.tsv") if not code else []
    _done, at, changes = run("--variants", tmp / "every.tsv.gz", "--normals", normals)

    def of(name, *columns):
        return tuple(at[name][c] for c in columns)
    check("4 both strands, called, above the normals", of("GENEP R5", "change", "change_reads", "change_strands", "change_callers", "word", "standing", "reads_only", "above_uncalled") ==
          ("R5H", "12", "6 forward, 6 reverse", "Clair3, DeepSomatic", "above the normals", "a change above the normals", "none", "no"), at["GENEP R5"])
    check("4 another change at the residue is said to be one", next(c for c in changes if c["hotspot"] == "GENEP V10")["row_change"] == "yes", changes)
    check("4 two reads of one molecule, no caller: a row that is no call does not count", of("GENEP V10", "change", "change_reads", "change_molecules", "change_callers", "reads_only") ==
          ("V10F", "2", "1", "no caller", "Seen in reads only, no caller reports it."), at["GENEP V10"])
    check("4 one read alone", of("GENEP G12", "change", "change_reads", "word", "standing", "below_uncalled", "above_uncalled") ==
          ("G12D", "1", "too few reads to say", "another change", "yes", "no"), at["GENEP G12"])
    check("4 a base of low quality is counted beside", int(at["GENEP G12"]["low_quality_reads"]) == 1 and int(at["GENEP A20"]["gap_reads"]) == 1, at["GENEP G12"])
    check("4 the amino acid stays", of("GENEP A20", "change") == ("A20=",) and next(c for c in changes if c["hotspot"] == "GENEP A20")["row_change"] == "no: the amino acid stays", at["GENEP A20"])
    check("4 an inserted piece, a few bases apart in two reads", of(f"GENEP exon 1: {LINES[1]}", "change", "change_reads", "looked_for")[1:] == ("2", LINES[1])
          and at[f"GENEP exon 1: {LINES[1]}"]["change"].startswith("5 bp inserted at 107"), at[f"GENEP exon 1: {LINES[1]}"])
    check("4 pieces of 1 or 2 bases stand on a line of their own", of(f"GENEP exon 1: {LINES[0]}", "change_reads", "changed_reads", "looked_for", "standing") == ("0", "0", LINES[0], "no change"),
          at[f"GENEP exon 1: {LINES[0]}"])
    check("4 the whole line stands beside that of the normals", of(f"GENEP exon 1: {LINES[1]}", "said", "said_normals") == ("3 of " + at[f"GENEP exon 1: {LINES[1]}"]["reads"] + " reads", "normals: 0 of 80 reads, in 0 of 2"),
          at[f"GENEP exon 1: {LINES[1]}"])
    check("4 the other strand", of("GENEM R7", "change", "change_reads", "standing") == ("R7H", "9", "a change above the normals")
          and next(c for c in changes if c["hotspot"] == "GENEM R7")["alt"] == "T", at["GENEM R7"])
    check("4 a codon over two exons counts the reads over both", of("GENEP W34", "reads", "changed_reads", "standing") == ("16", "0", "no change")
          and at["GENEP W34"]["said"] == "0 of 16 reads; up to 19% could be missed", at["GENEP W34"])
    check("4 the order: above, another, none, not read, not placed", [int(r["order"]) for r in at.values()] == sorted(int(r["order"]) for r in at.values())
          and list(at.values())[0]["order"] == "1" and list(at.values())[-1]["standing"] == "not placed" and "none" != list(at.values())[-1]["reason"])
    check("4 every row of the hotspot table is there", sum(len(r["rows"].split(", ")) for r in at.values()) >= len(HOTSPOTS) - 1, [r["rows"] for r in at.values()])
    check("5 the sample itself is no normal of its own", at["GENEP R5"]["change_normals"] == "normals: 0 of 80 reads, in 0 of 2", at["GENEP R5"]["change_normals"])
    _done, bare, _c = run()
    check("5 without normals and without callers nothing is compared", bare["GENEP R5"]["word"] == bare["GENEP R5"]["change_normals"] == "none" and bare["GENEP R5"]["change_callers"] == "no caller"
          and bare["GENEP R5"]["change_reads"] == "12", bare["GENEP R5"])
    few = bam(tmp / "few.bam", text, plain(6, *first))
    done, less, _c = run("--bam", few)
    check("4 no read and too few reads: not read", less["GENEP R5"]["state"] == "not read" and less["GENEP R5"]["reason"] == "fewer than 15 reads" and less["GENEM R7"]["reads"] == "0"
          and less["GENEM R7"]["said"] == "not read: 0 of 0 reads", less["GENEM R7"])
    listed[1][2] += 1
    done, _a, _c = run("--normals", table(tmp / "other.tsv", listed), code=1)
    check("5 another alignment than the one of the table stops", "is not the file the table was written for" in done.stderr, done.stderr)
    done, _a, _c = run("--normals", table(tmp / "named.tsv", [listed[0], ["PERSON", *listed[2][1:]]]), code=1)
    check("5 a table that names a sample stops", "it names no sample" in done.stderr, done.stderr)


def strands(tmp, text):
    """GCG at 1057 to 1059: the C at 1058 is followed by G. The change C to T there."""
    place, kinds = 1058, {}

    def of(name, forward, reverse, base="T", n=40, at=place):
        return bam(tmp / f"{name}.bam", text, plain(n) + [(900, 1700, {at: base}, {})] * forward + [(900, 1700, {at: base}, dict(reverse=True))] * reverse)
    theirs = [of(f"theirs{n}", 4, 0) for n in (1, 2)]
    normals = table(tmp / "strand_normals.tsv", [["normal", "alignment", "bytes"]] + [[n + 1, p.name, p.stat().st_size] for n, p in enumerate(theirs)])
    empty = bam(tmp / "empty.bam", text, plain(3))
    unread = table(tmp / "unread.tsv", [["normal", "alignment", "bytes"], [1, empty.name, empty.stat().st_size]])
    rules, words = normal_reads.load_rules(RULES)

    def line(sample, listed=normals, ref="C", alt="T", at=place):
        calls = table(tmp / "calls.tsv", [["Chr", "Start", "End", "Ref", "Alt", "ALT_COUNT"], [CONTIG, at + 1, at + 1, ref, alt, 5]])
        before = calls.read_bytes()
        done = subprocess.run([sys.executable, str(REPO / "bin" / "variant_strands.py"), "--table", calls, "--bam", sample, "--reference", tmp / "ref.fa", "--read-rules", RULES,
                               "--fact-rules", ASSETS / "alignment_fact_rules.tsv", "--output", tmp / "s.tsv", *(["--normals", listed] if listed else [])], capture_output=True, text=True)
        check("6 the table of the variants is not changed", calls.read_bytes() == before)
        return read(tmp / "s.tsv")[0] if done.returncode == 0 else {"strand_line": done.stderr}
    one = line(of("one", 5, 0))
    check("6 all three hold: the line", one["strand_line"] == words["strand_line"] and one["cpg_change"] == "yes" and one["normals_word"] == "as in the normals"
          and one["strand_reads"] == "5 forward, 0 reverse, of 25 and 20 reads" and one["normals_reads"] == "normals: 8 of 88 reads, in 2 of 2; 8 forward, 0 reverse", one)
    kinds["both strands"] = line(of("both", 3, 2))
    kinds["above the normals"] = line(of("many", 25, 0))
    kinds["no caller strand to compare: the other strand has too few reads"] = line(bam(tmp / "lopsided.bam", text, [(900, 1700, {}, {})] * 30 + [(900, 1700, {place: "T"}, {})] * 4 + [(900, 1700, {}, dict(reverse=True))] * 2))
    kinds["another kind of change"] = line(of("other", 5, 0, base="A"), alt="A")
    # a C that no G follows: GCT, the C at 1004
    kinds["C to T, and no CpG"] = line(of("plain", 5, 0, at=1004), at=1004)
    for what, row in kinds.items():
        check(f"6 no line: {what}", row["strand_line"] == "none", row)
    check("6 no CpG is said", kinds["C to T, and no CpG"]["cpg_change"] == "no" and text[1004:1006] == "CT")
    for what, listed in (("the normals were not read there", unread), ("no normals", None)):
        row = line(tmp / "one.bam", listed)
        check(f"6 other words: {what}", row["strand_line"] == words["strand_line_unread"], row)


def frames():
    """A run of G before the codon a frameshift is named by, as an aligner writes a base more of it: at the
    first base of the run on the reference, which is its last base for a gene on the other strand."""
    coding = "ATGGCTGGAGGGGGTGGCCCGGCTGCTTAA"          # M A G G G G P A A stop: GGA GGG GGT GGC, a G more gives GGA GGG GGG TGG

    class Bases:
        def __init__(self, text):
            self.text = text

        def fetch(self, _chrom, start, end):
            return self.text[start:end]
    size = len(coding)
    for strand, text, first, last in (("+", coding, 9, 14), ("-", coding.translate(TURN)[::-1], size - 14, size - 9)):
        of = dict(exons=[(0, size)], coding=[(0, size)], strand=strand, chrom=CONTIG)
        frame, more = hotspot_reads.Frame(of, 6, 6, 12, Bases(text)), "G" if strand == "+" else "C"
        check(f"3 a base more anywhere in the run is of the residue that differs first ({strand})",
              {frame.residue_after(p, 1, more) for p in range(first, last + 1)} == {6} and frame.holds(first, 1, more), [frame.residue_after(p, 1, more) for p in range(first, last + 1)])
        check(f"3 a base less is of the residue before ({strand})", {frame.residue_after(p, -1, "") for p in range(first, last)} == {5} and not frame.holds(first, -1, ""),
              [frame.residue_after(p, -1, "") for p in range(first, last)])
        check(f"3 a piece outside the codons is of none ({strand})", frame.residue_after(-40, 1, "A") is None and frame.residue_after(500, -2, "") is None)
        check(f"3 the reads cover the codons before it as well ({strand})", frame.span[1] - frame.span[0] == 3 * 7, frame.span)


def panels():
    """The table of the repository, on the transcripts of the repository; the letters need the reference, so any will do."""
    class Any:
        """A reference that has the letter the row names, whatever it is."""
        @staticmethod
        def fetch(*_where):
            return "N"
    rows = read(ASSETS / "small_variant_hotspots.tsv")
    known = hotspot_reads.transcripts(ASSETS / "transcript_exons_hg38.tsv.gz", {r["Gene"].strip() for r in rows})
    regions, reasons = read(ASSETS / "hotspot_regions.tsv"), []
    for row in rows:
        found = hotspot_reads.place_row(row, known, regions, Any, 12)
        if not isinstance(found, list):
            reasons.append(found)
    real = [r for r in reasons if r not in (hotspot_reads.WHOLE_GENE, hotspot_reads.FUSION) and " is ? and not " not in r]
    check("7 a row without a place names a gene, a rearrangement or a region without residues", all("without its residues" in r or "names no residue" in r for r in real), real)
    check("7 most rows are placed", len([r for r in reasons if " is ? and not " not in r]) < len(rows) / 4, (len(reasons), len(rows)))


def step():
    module = (REPO / "modules" / "local" / "small_variant_reads.nf").read_text()
    flow, settings = (REPO / "workflows" / "al_awgs.nf").read_text(), (REPO / "conf" / "modules.config").read_text()
    here = {p.stem for p in (REPO / "bin").glob("*.py")}
    used = {n for s in ("hotspot_reads", "variant_strands") for n in re.findall(r"^import (\w+)", (REPO / "bin" / f"{s}.py").read_text(), re.M)} & here
    check("8 the module names the scripts the step rests on", all(f"{n}.py" in module for n in used), used)
    for out, kind in (("strands", "variant_strands"), ("hotspots", "hotspot_reads")):
        check(f"8 {kind}: made, with a stub, and handed to the report", f"{{meta.id}}.{kind}.tsv" in module.split("stub:")[1] and re.search(rf"{kind}\s+: SMALL_VARIANT_READS\.out\.{out},", flow) is not None)
    check("8 the table of the changes is made and published; the report has them in the table of the hotspots", "{meta.id}.hotspot_changes.tsv" in module.split("stub:")[1])
    readers = re.findall(r"SMALL_VARIANT_READS\.out\.(\w+)", flow)
    check("8 no other step reads them but the pages of the hotspots", sorted(readers) == ["hotspots", "hotspots", "strands"], readers)
    check("8 published", "withName: SMALL_VARIANT_READS {" in settings and "withName: IGV_HOTSPOT_PAGES {" in settings)
    config = (REPO / "nextflow.config").read_text()
    found = re.search(r"normals_hg38\s+= (.*)\n\s+normals_hg38_md5\s+= (.*)", config)
    check("8 the normals are a path and a checksum, or null", found and (found.group(1) == "null") == (found.group(2) == "null"), found and found.groups())


def carried(tmp):
    """9  the folder of the normals on another computer: a place that is not there is looked for beside the table."""
    here = tmp / "carried" / "normals"
    (here / "records" / "normal_1").mkdir(parents=True)
    record = here / "records" / "normal_1" / "x.cram"
    record.write_text("reads")
    table = here / "table.tsv"
    check("9 a place below the folder", normal_reads.place_of(table, "records/normal_1/x.cram") == str(record.resolve()))
    check("9 a place of another computer", normal_reads.place_of(table, "/not/here/normals/records/normal_1/x.cram") == str(record.resolve()))
    other = tmp / "carried" / "x.cram"
    other.write_text("other reads")
    check("9 a place that is there is taken as it is written", normal_reads.place_of(table, str(other)) == str(other))
    try:
        said = normal_reads.place_of(table, "/not/here/records/normal_2/x.cram")
    except normal_reads.ReadError as exc:
        said = str(exc)
    check("9 neither here nor there", "neither where its row says nor beside the table" in said, said)


def main():
    with tempfile.TemporaryDirectory(prefix="normal_reads_") as folder:
        tmp = Path(folder)
        carried(tmp)
        rules, words = limits(tmp)
        word(rules, words)
        text, transcripts = genome()
        handed(tmp, text, transcripts)
        places(tmp)
        hotspots(tmp, text)
        strands(tmp, text)
    frames()
    panels()
    step()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
