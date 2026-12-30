#!/usr/bin/env python3
"""
test_derive_transcript_exons.py

Tests bin/derive_transcript_exons.py, which writes the exons of one
transcript of every gene on each reference, and the two tables that were
written with it. Every sequence, gene and transcript of the constructed
annotations is made up. No patient data.

  1. the choice      the transcript of the panel's table; else the tagged
                     one; else the longest; the same on both references
  2. the numbering   that of the gene-level copy number step
                     (gene_cnv_describe.load_transcripts), on both strands
  3. the coding      its ends; "none" for a transcript without
     sequence
  4. another         stands for the transcript, and the row says so
     version
  5. two places      a row for each; a sequence that is no chromosome: none
  6. the file        the same bytes when written again
  7. what stops it   a name of a reference that is not given
  8. the tables of   columns, no empty cell, as many starts as ends as
     the repository  exons, each exon with a base, in the order of the
                     transcript; the head names the panel's table as it
                     stands; every transcript of the panel's table is there
  9. placed by       one row more, every other as it was; what does not fit
     sequence        the annotation or the layout stops it; the rows of the
                     repository's table stand in the exons it went into
"""

import gzip
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
SCRIPT = REPO / "bin" / "derive_transcript_exons.py"
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:500]}")


def record(seq, kind, start, end, strand, **attrs):
    return "\t".join([seq, "made", kind, str(start), str(end), ".", strand, ".",
                      ";".join(f"{k}={v}" for k, v in attrs.items())])


def transcript(seq, gene, accession, strand, exons, coding=(), tag=None, suffix=""):
    rid = f"rna-{accession}{suffix}"
    more = {"tag": tag} if tag else {}
    lines = [record(seq, "mRNA", min(s for s, _ in exons), max(e for _, e in exons), strand, ID=rid, gene=gene,
                    transcript_id=accession, **more)]
    lines += [record(seq, "exon", s, e, strand, ID=f"exon-{accession}{suffix}-{i}", Parent=rid, gene=gene)
              for i, (s, e) in enumerate(exons, 1)]
    return lines + [record(seq, "CDS", s, e, strand, ID=f"cds-{accession}", Parent=rid, gene=gene) for s, e in coding]


def region(seq, name=None):
    more = {"genome": "chromosome", "chromosome": name} if name else {"genome": "unlocalized"}
    return record(seq, "region", 1, 100000, "+", ID=f"{seq}:1..100000", **more)


ONE = ["##gff-version 3", "#!genome-build ONE", region("S1", "1"), region("SX", "X"), region("SY", "Y"), region("S9")]
ONE += transcript("S1", "GENEA", "NM_1.2", "+", [(101, 200), (301, 400), (501, 900)], [(151, 200), (301, 340)])
ONE += transcript("S1", "GENEA", "NM_2.1", "+", [(101, 200), (301, 400), (501, 2900)], tag="THE Tag")
ONE += transcript("S1", "GENEB", "NM_3.1", "-", [(5001, 5100), (4001, 4100)], [(4051, 4100), (5001, 5030)])
ONE += transcript("S1", "GENEB", "NM_4.1", "-", [(5001, 5100), (4001, 4900)])
ONE += transcript("S1", "GENEC", "NR_5.1", "+", [(7001, 7010)])
ONE += transcript("S1", "GENEC", "NR_6.1", "+", [(7001, 7050), (7101, 7120)])
ONE += transcript("SX", "GENED", "NM_7.1", "+", [(11, 40), (51, 90)], [(11, 40)])
ONE += transcript("SY", "GENED", "NM_7.1", "+", [(111, 140), (151, 190)], [(111, 140)], suffix="-2")
ONE += transcript("S9", "GENEE", "NM_8.1", "+", [(1, 50)])
TWO = ["##gff-version 3", "#!genome-build TWO", region("T1", "1"), region("TX", "X"), region("TY", "Y")]
TWO += transcript("T1", "GENEA", "NM_1.3", "+", [(1101, 1200), (1301, 1400), (1501, 1900)], [(1151, 1200), (1301, 1340)])
TWO += transcript("T1", "GENEB", "NM_3.1", "-", [(9001, 9100), (8001, 8100)], [(8051, 8100), (9001, 9030)], tag="THE Tag")
TWO += transcript("T1", "GENEB", "NM_4.1", "-", [(9001, 9100), (8001, 8900)])
TWO += transcript("T1", "GENEC", "NR_6.1", "+", [(6001, 6050), (6101, 6120)])


def read(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        lines = fh.read().splitlines()
    head = [ln for ln in lines if ln.startswith("#")]
    rows = [ln.split("\t") for ln in lines if not ln.startswith("#")]
    return head, rows[0], [dict(zip(rows[0], r)) for r in rows[1:]]


def exons(row):
    return list(zip(map(int, row["exon_starts"].split(",")), map(int, row["exon_ends"].split(","))))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "one.gff").write_text("\n".join(ONE) + "\n")
        with gzip.open(tmp / "two.gff.gz", "wt") as fh:
            fh.write("\n".join(TWO) + "\n")
        (tmp / "panel.tsv").write_text("# made up\ngene\ttranscript\ttag\tnote\nGENEA\tNM_1.2\tTHE Tag\tmade up\n"
                                       "GENEZ\tnone\tnone\tmade up\n")

        def run(suffix="", more=(), **over):
            args = {"tag_from": "two", "longest_from": "one", **over}
            return subprocess.run([sys.executable, "-B", str(SCRIPT), "--gff", f"one={tmp / 'one.gff'}",
                                   "--gff", f"two={tmp / 'two.gff.gz'}", "--out", f"one={tmp}/one{suffix}.tsv.gz",
                                   "--out", f"two={tmp}/two{suffix}.tsv.gz", "--transcripts", str(tmp / "panel.tsv"),
                                   "--tag", "THE Tag", "--tag-from", args["tag_from"],
                                   "--longest-from", args["longest_from"], *more], capture_output=True, text=True)
        done = run()
        check("the script runs", done.returncode == 0, done.stderr)
        if done.returncode:
            return 1
        head, _names, one = read(tmp / "one.tsv.gz")
        _h, _n, two = read(tmp / "two.tsv.gz")
        by = {(r["gene"], r["chrom"]): r for r in one}
        other = {(r["gene"], r["chrom"]): r for r in two}
        check("1 the transcript of the panel's table, not the tagged and not the longest",
              by[("GENEA", "chr1")]["transcript"] == "NM_1.2"
              and by[("GENEA", "chr1")]["basis"] == "reference transcript of the panel")
        check("1 the tagged one, on both references",
              (by[("GENEB", "chr1")]["transcript"], other[("GENEB", "chr1")]["transcript"]) == ("NM_3.1", "NM_3.1"))
        check("1 the longest where none is named and none is tagged",
              (by[("GENEC", "chr1")]["transcript"], other[("GENEC", "chr1")]["transcript"]) == ("NR_6.1", "NR_6.1"))
        check("1 no gene that the annotation does not hold", not any(r["gene"] == "GENEZ" for r in one))

        import copy_number_tables as cnt
        import gene_cnv_describe
        rules = cnt.Rules(REPO / "assets" / "gene_cnv_rules.tsv")
        named = {"GENEA": ("NM_1.2", "t"), "GENEB": ("NM_3.1", "t"), "GENEC": ("NR_6.1", "t")}
        steps = gene_cnv_describe.load_transcripts(rules, tmp / "one.gff", list(named), named)
        for gene in named:
            mine = [(s, e, i) for i, (s, e) in enumerate(exons(by[(gene, "chr1")]), 1)]
            check(f"2 the numbering of the gene-level step, {by[(gene, 'chr1')]['strand']} strand",
                  sorted(mine) == sorted(steps[gene][0].exons), (mine, steps[gene][0].exons))
        check("2 on the reverse strand exon 1 is the far one", exons(by[("GENEB", "chr1")])[0] == (5000, 5100))

        check("3 the ends of the coding sequence", (by[("GENEB", "chr1")]["coding_start"],
              by[("GENEB", "chr1")]["coding_end"]) == ("4050", "5030"))
        check("3 none for a transcript without", by[("GENEC", "chr1")]["coding_start"] == "none")
        check("4 another version stands for the transcript, and says so", other[("GENEA", "chr1")]["transcript"] == "NM_1.3"
              and "NM_1.2 is the one chosen" in other[("GENEA", "chr1")]["basis"], other[("GENEA", "chr1")])
        check("5 a row for each of two places", {("GENED", "chrX"), ("GENED", "chrY")} <= set(by))
        check("5 no row on a sequence that is no chromosome", not any(r["gene"] == "GENEE" for r in one))
        check("6 the same bytes when written again", run("_again").returncode == 0
              and (tmp / "one.tsv.gz").read_bytes() == (tmp / "one_again.tsv.gz").read_bytes())
        done = run("_bad", tag_from="three")
        check("7 a reference that is not given stops it", done.returncode == 1 and "three" in done.stderr, done.stderr)

        # ---- 9
        columns = "reference chrom strand gene transcript basis exon_starts exon_ends coding_start coding_end source".split()
        good = dict(zip(columns, ["two", "chrX", "-", "GENED", "NM_7.1", "placed by sequence; made up", "250,100", "280,190", "none", "none", "made up"]))

        def placed(suffix, *rows, names=columns):
            table = tmp / f"placed{suffix}.tsv"
            table.write_text("# made up\n" + "\t".join(names) + "\n" + "".join("\t".join(r[c] for c in columns) + "\n" for r in rows))
            return run(suffix, more=["--placed", str(table)])
        done = placed("_p", good)
        lines = {n: gzip.decompress((tmp / f"{n}_p.tsv.gz").read_bytes()).decode().splitlines() for n in ("one", "two")}
        before = {n: gzip.decompress((tmp / f"{n}.tsv.gz").read_bytes()).decode().splitlines() for n in ("one", "two")}
        fresh = [ln for ln in lines["two"] if ln not in before["two"] and not ln.startswith("#")]
        check("9 one row more, with its places", done.returncode == 0 and fresh == ["\t".join(
            ["chrX", "100", "280", "-", "GENED", "NM_7.1", "placed by sequence; made up", "2", "250,100", "280,190", "none", "none"])], (done.stderr, fresh))
        check("9 every other row as it was", [ln for ln in lines["two"] if ln not in fresh and not ln.startswith("#")]
              == [ln for ln in before["two"] if not ln.startswith("#")] and lines["one"] == before["one"])
        check("9 the head names the table", sum("placed_p.tsv" in ln for ln in lines["two"]) == 1 and not any("placed" in ln for ln in lines["one"]))
        for name, over, said in (("a transcript that is not the chosen one", {"transcript": "NM_9.1"}, "is the one chosen"),
                                 ("a chromosome where the annotation holds it", {"reference": "one"}, "nothing is to be placed there"),
                                 ("a reference without an annotation", {"reference": "three"}, "no annotation is given"),
                                 ("another basis", {"basis": "made up"}, "does not begin with"),
                                 ("exons out of order", {"exon_starts": "100,250", "exon_ends": "190,280"}, "order of the transcript"),
                                 ("exons that are no numbers", {"exon_starts": "100"}, "whole numbers"),
                                 ("a coding sequence outside", {"coding_start": "10", "coding_end": "150"}, "outside the exons"),
                                 ("an empty cell", {"source": ""}, "an empty or a missing cell")):
            done = placed("_n", dict(good, **over))
            check(f"9 {name} stops it", done.returncode == 1 and said in done.stderr, done.stderr)
        done = placed("_n", good, names=columns[:-1] + ["from"])
        check("9 other columns stop it", done.returncode == 1 and "columns are not" in done.stderr, done.stderr)

    panel = REPO / "assets" / "aWGS_AL_v2_gene_transcripts.tsv"
    wanted = {ln.split("\t")[0].upper(): ln.split("\t")[1] for ln in panel.read_text().splitlines()
              if ln and not ln.startswith("#") and not ln.startswith("gene\t") and ln.split("\t")[1] != "none"}
    chosen = {}
    for name in ("t2t", "hg38"):
        head, names, rows = read(REPO / "assets" / f"transcript_exons_{name}.tsv.gz")
        check(f"8 {name}: no empty cell", rows and all(all(r.values()) and len(r) == len(names) for r in rows))
        bad = []
        for r in rows:
            ex = exons(r)
            if len(ex) != int(r["exons"]) or any(e <= s for s, e in ex) \
                    or ex != sorted(ex, reverse=r["strand"] == "-") \
                    or (min(s for s, _ in ex), max(e for _, e in ex)) != (int(r["start"]), int(r["end"])):
                bad.append(r["gene"])
        check(f"8 {name}: the exons of every row", not bad, bad[:5])
        check(f"8 {name}: the head names the panel's table as it stands",
              any(hashlib.md5(panel.read_bytes()).hexdigest() in ln for ln in head))
        held = {r["gene"].upper(): r["transcript"] for r in rows}
        lost = [g for g, t in wanted.items() if held.get(g, "").split(".")[0] != t.split(".")[0]]
        check(f"8 {name}: every transcript of the panel's table is there", not lost, lost[:8])
        chosen[name] = {g: t.split(".")[0] for g, t in held.items()}
    table = REPO / "assets" / "transcripts_placed_by_sequence.tsv"
    placed_rows = read(table)[2]
    for r in placed_rows:
        head, _names, rows = read(REPO / "assets" / f"transcript_exons_{r['reference']}.tsv.gz")
        held = [x for x in rows if x["gene"] == r["gene"] and x["chrom"] == r["chrom"]]
        check("9 the repository's table stands in the exons it was derived into",
              len(held) == 1 and all(held[0][c] == r[c] for c in ("strand", "transcript", "basis", "exon_starts", "exon_ends", "coding_start", "coding_end"))
              and any(hashlib.md5(table.read_bytes()).hexdigest() in ln for ln in head), held)
    both = set(chosen["t2t"]) & set(chosen["hg38"])
    check("8 one transcript per gene, the same on both references",
          all(chosen["t2t"][g] == chosen["hg38"][g] for g in both))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    code = main()
    print(f"test_derive_transcript_exons: {PASSES} passed, {len(FAILURES)} failed")
    sys.exit(code)
