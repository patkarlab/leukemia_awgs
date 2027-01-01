#!/usr/bin/env python3
"""
test_normal_record.py

The small record of a normal (bin/normal_record.py, tools/normals.py), on made-up reads:

  1  the file on GRCh38: each read with its bases, strand, mapping quality and pieces, and of the quality of a base which side of the limit it
     is on; no clipped end, no tag, no name. Parts, duplicates and reads that are not placed are not in it
  2  the file on T2T: every part of a read; small insertions and clipped ends only where the read is split or broken; one number for
     all parts of such a read, the same in the file of its alignments to GRCh38, which holds its pore and its time
  3  the steps count the same from the record as from the alignment: a codon with its low bases, pieces, the reads of a junction
  4  a record made with another limit or of another form is refused; the sample itself is known again; without a reference it stops
  5  the command: a whole record with the tables of the run and its head; results that are missing stop, and nothing is left; records of two
     panels or two aligners are not used together; the genotypes come from the record, and other sites stop
  6  two records of one normal: equal, and not where one read differs

  python3 tests/test_normal_record.py        needs pysam
"""
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bin"), str(REPO / "tests")]
import pysam  # noqa: E402

import alignment_facts  # noqa: E402
import basecalling  # noqa: E402
import cnv_normals  # noqa: E402
import count_junction_molecules as counting  # noqa: E402
import normal_reads  # noqa: E402
import normal_record as record  # noqa: E402
import normals  # noqa: E402
import test_normal_reads as made  # noqa: E402
import variant_strands  # noqa: E402

ASSETS, Q = REPO / "assets", made.CONTIG
RULES = cnv_normals.read_rules(ASSETS / "normal_record_rules.tsv", record.RULES)
LIMITS = alignment_facts.load(ASSETS / "alignment_fact_rules.tsv")
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def stopped(act, *given, **more):
    try:
        act(*given, **more)
    except (normal_reads.ReadError, normals.NormalError, cnv_normals.CnvError) as exc:
        return str(exc)
    return ""


def alignment(path, text):
    """An alignment that is taken for both references: plain reads, a split one, a clipped one, gaps, and reads no step counts."""
    header = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": Q, "LN": len(text)}], "RG": [{"ID": "FLOW_9", "SM": "S"}], "PG": [{"ID": "minimap2", "PN": "minimap2", "VN": "2.0"}]}
    rows = [("plain_a", 0, 900, 60, [(4, 20), (7, 400), (8, 1), (7, 399)], {}), ("plain_b", 16, 905, 3, [(0, 300), (1, 2), (0, 200), (2, 1), (0, 300), (5, 30)], {}),
            ("split", 0, 1000, 60, [(0, 500), (4, 600)], {"SA": f"{Q},3001,+,500S600M,60,0;"}), ("split", 2048, 3000, 60, [(5, 500), (0, 600)], {"SA": f"{Q},1001,+,500M600S,60,0;"}),
            ("clipped", 16, 1100, 60, [(0, 400), (1, 2), (0, 400), (4, 150)], {}), ("gap", 0, 1200, 60, [(0, 300), (2, 700), (0, 300)], {}), ("long_piece", 0, 1210, 60, [(0, 300), (1, 40), (0, 300)], {}),
            ("twice", 1024, 1300, 60, [(0, 500)], {}), ("elsewhere", 256, 1310, 60, [(0, 500)], {})]
    with pysam.AlignmentFile(str(path), "wb", header=header) as fh:
        for name, flag, start, quality, cigar, tags in sorted(rows, key=lambda r: r[2]):
            a = pysam.AlignedSegment(fh.header)
            a.query_name, a.flag, a.reference_id, a.reference_start, a.mapping_quality, at, bases = name, flag, 0, start, quality, start, ""
            for op, n in cigar:
                bases += {0: text[at:at + n], 7: text[at:at + n], 8: "A" if text[at] != "A" else "C", 1: "T" * n, 4: "G" * n}.get(op, "")[:n]
                at += n if op in (0, 2, 7, 8) else 0
            a.query_sequence, a.cigartuples = bases, cigar
            a.query_qualities = pysam.qualitystring_to_array("".join(chr(33 + (9 if i % 7 == 0 else 10 + i % 30)) for i in range(len(bases))))
            for tag, value in {**tags, "RG": "FLOW_9", "ch": 7, "mx": 2, "st": "2026-01-01T00:00:00+00:00", "du": 1.5, "MM": "C+m?,1;"}.items():
                a.set_tag(tag, value)
            fh.write(a)
    pysam.index(str(path))
    return path


def files(tmp, text, whole, fasta):
    folder = tmp / "record"
    folder.mkdir()
    record.make_reads(whole, whole, fasta, [record.base_sums(fasta)] * 2, folder, dict(RULES, stretch_bp=1000), 10, 2)
    record.use(fasta)
    head(folder, whole)
    with pysam.AlignmentFile(str(whole)) as bam:
        every = [r for r in bam if not r.flag & record.LEFT_OUT]
    with record.opened(folder / record.HG38) as bam:
        got = list(bam)

    def seen(r):
        return (r.reference_start, r.is_reverse, r.mapping_quality, record.plainer([c for c in r.cigartuples if c[0] not in (4, 5)]), r.query_alignment_sequence, [q < 10 for q in r.query_alignment_qualities])
    check("1 every read with one place, as it was", [seen(r) for r in got] == [seen(r) for r in every if not r.is_supplementary] and len(got) == 6, len(got))
    check("1 no clipped end, no tag, and two qualities", all(not {4, 5} & {op for op, _n in r.cigartuples} for r in got) and {q for r in got for q in r.query_qualities} == {record.BELOW, record.NOT_BELOW}
          and {t for r in got for t, _v in r.get_tags()} <= {"MD", "NM"}, [r.get_tags() for r in got][:2])
    with record.opened(folder / record.T2T) as bam:
        parts = list(bam)
    with record.opened(folder / record.SPLIT) as bam:
        there = list(bam)
    by = {r.reference_start: r for r in parts}
    check("2 every part, and no bases", len(parts) == 7 and all(r.query_sequence is None for r in parts), len(parts))
    check("2 small insertions and clipped ends are left out, deletions stay", by[905].cigartuples == [(0, 500), (2, 1), (0, 300)] and by[900].cigartuples == [(0, 800)], (by[905].cigarstring, by[900].cigarstring))
    check("2 of a read that is split, clipped or broken they stay", by[1100].cigarstring == "400M2I400M150S" and by[3000].cigarstring == "500S600M" and by[1000].get_tag("SA").startswith(f"{Q},3001"), by[1100].cigarstring)
    check("2 an insertion of the limit stays", by[1210].cigarstring == "300M40I300M", by[1210].cigarstring)
    kept = {r.query_name for r in parts if r.query_name.startswith("s")}
    check("2 one number for all parts, and the same on GRCh38", by[1000].query_name == by[3000].query_name and len(kept) == 3 and {r.query_name for r in there} == kept and len(there) == 4, (kept, len(there)))
    one = there[0]
    check("2 with pore and time, and no name of the run", (one.get_tag("ch"), one.get_tag("mx"), one.get_tag("st")[:4], one.get_tag("RG")) == (7, 2, "2026", "run1"), one.get_tags())
    bytes_ = b"".join(pysam.view("-h", str(folder / n), catch_stdout=True).encode() for n in (record.T2T, record.SPLIT))
    check("2 no name of a read or a run in any file", not any(w in bytes_ for w in (b"plain_a", b"clipped", b"FLOW_9")))
    return folder


def head(folder, whole, **more):
    with pysam.AlignmentFile(str(whole)) as bam:
        known = " ".join(normal_reads.known_by(whole, bam))
    cnv_normals.write_table(folder / record.HEAD, {}, ("key", "value"), (dict(normal=1, record_version=1, base_min_quality=10, known_by=known) | more).items())


def counts(text, whole, folder):
    import hotspot_reads
    rules = normal_reads.load_rules(ASSETS / "normal_read_rules.tsv")[0]

    def codons(bam, start):
        spot = hotspot_reads.Spot("G", "R1", "T", "+", Q, (start, start + 1, start + 2), "R", None, None)
        return [sorted((c or "", r) for c, r, _read in part.values()) for part in hotspot_reads.codon_reads(bam, spot, LIMITS, rules)]

    def pieces(bam, start, end):
        spot = hotspot_reads.Spot("G", "R1", "T", "+", Q, (start, end), "", hotspot_reads.SHORT, None)
        return sorted((g, r) for g, r, _read in hotspot_reads.piece_reads(bam, spot, LIMITS, rules).values())
    with pysam.AlignmentFile(str(whole)) as a, record.opened(folder / record.HG38, base_min_quality=10) as b, record.opened(folder / record.T2T) as c:
        places = range(1000, 1500, 13)
        check("3 the codons", [codons(a, p) for p in places] == [codons(b, p) for p in places] and any(codons(b, p)[1] for p in places))
        check("3 the pieces", pieces(a, 1495, 1510) == pieces(b, 1495, 1510) and pieces(a, 1195, 1215) == pieces(b, 1195, 1215) and any(g for g, _r in pieces(b, 1495, 1510)), pieces(b, 1495, 1510))
        keys = [(Q, str(p + 1), str(p + 1), text[p], x) for p in places for x in "ACGT" if x != text[p]] + [(Q, "1301", "1301", text[1300], alt) for alt in "ACGT" if alt != text[1300]]
        check("3 the variants on each strand", [variant_strands.counted(a, k, LIMITS) for k in keys] == [variant_strands.counted(b, k, LIMITS) for k in keys])
        for kind, one, other, n in (("DEL", 1500, 3000, 1), ("DEL", 1500, 2200, 1), ("DUP", 1500, 3000, 0), (None, 1500, 3000, 1)):
            found = [len(counting.molecules(bam, Q, one, Q, other, 100, 1, kind)) for bam in (a, c)]
            check(f"3 the reads of a junction, {kind} {one} {other}", found == [n, n], found)


def refused(tmp, whole, folder, fasta):
    hg38 = folder / record.HG38
    check("4 another limit", "was made with base_min_quality 10 and not 12" in stopped(record.opened, hg38, base_min_quality=12))
    head(folder, whole, record_version=0)
    check("4 another form", "record_version 0 and not 1" in stopped(record.opened, hg38))
    head(folder, whole)
    record.REFERENCE.clear()
    check("4 no reference", "none was given" in stopped(record.opened, hg38))
    record.use(fasta)
    table = made.table(tmp / "normals.tsv", [["normal", "alignment", "bytes"], [1, hg38, hg38.stat().st_size]])
    other = made.bam(tmp / "other.bam", "ACGT" * 500, made.plain(4))
    check("4 the sample itself is known again, another is not", normal_reads.normals_of(table, whole, record.opened) == [] and [n for n, _b in normal_reads.normals_of(table, other, record.opened)] == ["1"])


def command(tmp, whole, fasta):
    for name in ("normals/copy_number_v1", "out"):
        (tmp / name).mkdir(parents=True)
    (tmp / "normals/copy_number_v1/cnv_bins.tsv.gz").write_bytes(b"")
    cnv_normals.write_table(tmp / "normals/copy_number_v1/cnv_bins.tsv.gz", {}, ("a",), [("1",)])
    for k in ("t2t", "hg38"):
        (tmp / f"p_{k}_chr.bed").write_text(f"{Q}\t900\t2000\tR1\n")
    s = dict(normals_folder=str(tmp / "normals"), panel="MADE", files=str(tmp / "p"), reference_t2t=str(fasta), reference_hg38=str(fasta))
    cnv_normals.write_table(tmp / "counts.tsv.gz", {}, ("a",), [("2",)])
    sites = [(Q, 1000, "A", "C"), (Q, 1100, "A", "C"), (Q, 1200, "A", "C")]
    given = (whole, whole, tmp / "out", "S", tmp / "counts.tsv.gz", tmp / "counts.tsv.gz", sites, [0, None, 2], dict.fromkeys(basecalling.NORMALS, "x"), 2)

    def make(name, **more):
        return normals.make_record(dict(s, **more), "1", "female", tmp / name, *given, say=lambda _t: None)
    check("5 results that are not there stop, and nothing is left", "are not there" in stopped(make, "one") and not (tmp / "one").exists() and not (tmp / "one.part").exists())
    for f in normals.RESULTS:
        (tmp / "out" / f.format("S")).parent.mkdir(parents=True, exist_ok=True)
        cnv_normals.write_table(tmp / "out" / f.format("S"), {}, ("step", "step_path", "tool", "version"), [("pipeline", "pipeline", *v) for v in (("made", "9.9"), ("Nextflow", "1"), ("pipeline commit", "abc"))])
    one = make("one")
    held = record.head_of(one)
    check("5 the head", (held["pipeline"], held["commit"], held["aligner_t2t"], held["panel"], held["sex"]) == ("9.9", "abc", "minimap2 2.0", "MADE", "female") and set(record.COMPARED) <= set(held), held)
    listed = {ln.split("  ")[1] for ln in (one / record.SUMS).read_text().splitlines()}
    check("5 a checksum of every file, and nothing left over", listed == {str(p.relative_to(one)) for p in one.rglob("*") if p.is_file()} - {record.SUMS} and not (one / "parts").exists(), listed)
    rows = normals.rows_of_record("1", "female", one)
    check("5 its rows", rows["normals_hg38.tsv"][0][2] == (one / record.HG38).stat().st_size and rows["results.tsv"] == [("1", one / "results", "S")] and (one / "results" / normals.RESULTS[0].format("S")).is_file())
    check("5 the genotypes come from the record", normals.genotypes_of(one / record.HG38, sites[1:], ()) == [None, 2])
    (tmp / "normals/records").mkdir()
    row = dict(normal="1", alignment="/none/1.bam")
    check("5 no record yet", normals.record_folder(tmp / "normals", row) is None and normals.record_folder(tmp, dict(normal="1", alignment=str(one / record.HG38))) == one)
    (tmp / "normals/records/normal_1").symlink_to(one)
    check("5 a record made since is read in place of the alignment the row names", normals.record_folder(tmp / "normals", row) == tmp / "normals/records/normal_1")
    check("5 other sites stop", "other sites" in stopped(normals.genotypes_of, one / record.HG38, [(Q, 5, "A", "C")], ()))
    now = normals.head_now(s)
    two = make("two", panel="OTHER")
    check("5 records as they are now are used", stopped(normals.same_records, [one, one], now) == "")
    check("5 of another panel it is not", "panel: OTHER and MADE" in stopped(normals.same_records, [one, two], now), stopped(normals.same_records, [one, two], now))
    cnv_normals.write_table(two / record.HEAD, {}, ("key", "value"), dict(held, aligner_hg38="minimap2 3.0").items())
    check("5 of another aligner it is not", "aligner_hg38" in stopped(normals.same_records, [one, two], now))
    cnv_normals.write_table(two / record.HEAD, {}, ("key", "value"), dict(held, made="another day", commit="def").items())
    check("6 equal, made on another day", record.compared(one, two, fasta) == [], record.compared(one, two, fasta))
    with pysam.AlignmentFile(str(two / record.T2T)) as bam:
        reads, header = list(bam), bam.header
    reads[2].mapping_quality = 9
    (two / record.T2T).unlink()
    with record.writer(two / record.T2T, header, None, RULES) as out:
        for r in reads:
            out.write(r)
    check("6 one read differs", record.compared(one, two, fasta) == [f"{record.T2T}: read 3 differs"], record.compared(one, two, fasta))
    shutil.rmtree(two / "results")
    check("6 a file is missing", sum("only in one of them" in x for x in record.compared(one, two, fasta)) == len(normals.RESULTS))


def main():
    text = made.genome()[0]
    with tempfile.TemporaryDirectory(prefix="normal_record_") as folder:
        tmp = Path(folder)
        fasta = tmp / "ref.fa"
        fasta.write_text(f">{Q}\n{text}\n")
        pysam.faidx(str(fasta))
        whole = alignment(tmp / "whole.bam", text)
        folder = files(tmp, text, whole, fasta)
        counts(text, whole, folder)
        refused(tmp, whole, folder, fasta)
        command(tmp, whole, fasta)
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
