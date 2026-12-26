#!/usr/bin/env python3
"""
test_derive_coding_exons.py

Tests bin/derive_coding_exons.py, which writes the table of coding exon
sequence of the reference transcripts of a panel on one reference, and the
two tables of the panel that were written with it.

Every sequence, gene and transcript of the constructed annotation is made
up. No patient data.

The script, on a constructed annotation
---------------------------------------
  1. a transcript on the forward strand        its coding records, start
                                               counted from 0, numbered in
                                               the order of the reference
  2. a transcript on the reverse strand        numbered from the far end
  3. a transcript placed on two chromosomes    rows on both, each placement
                                               numbered by itself
  4. a sequence that is not a chromosome       no row
  5. the mitochondrion                         under its own name
  6. another version of the transcript         stands for it, and the row
                                               says which version is held
  7. a transcript the annotation lacks         no row; the head names the
                                               gene
  8. a gene without a transcript               is not looked for
  9. records that are not coding               are not read
 10. the head                                  the annotation with its
                                               checksum, the lines of its
                                               build, source and date, the
                                               transcripts table with its
                                               checksum, the counts
 11. the order of the rows                     chromosomes by number, then
                                               by name; then by position
 12. a gzip annotation; another prefix         the same rows; the names
                                               under the prefix
 13. what stops the script                     a missing file; a table
                                               without the two columns; two
                                               genes naming one transcript;
                                               no chromosome; no coding
                                               record of any transcript
The tables of the panel
-----------------------
 14. the columns, and no empty cell
 15. every stretch has a base; part and parts agree
 16. the rows are in the order the script writes
 17. the head names the transcripts table as it stands
 18. every gene of the transcripts table that has a transcript has rows, or
     is named in the head as without

Usage
-----
    python3 tests/test_derive_coding_exons.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "derive_coding_exons.py"
COLUMNS = ["chrom", "start", "end", "gene", "transcript", "part", "parts", "transcript_in_annotation"]
SAME = "the version the table names"

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def run(*args):
    res = subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args],
                         capture_output=True, text=True)
    return res.returncode, res.stderr


def read(path):
    head, lines = [], []
    for line in Path(path).read_text().splitlines():
        (head if line.startswith("#") else lines).append(line)
    rows = list(csv.DictReader(lines, delimiter="\t"))
    return head, lines[0].split("\t") if lines else [], rows


def region(seq, kind, name, length=100000):
    extra = f"chromosome={name};" if name else ""
    return f"{seq}\tmade\tregion\t1\t{length}\t.\t+\t.\tID={seq}:1..{length};{extra}genome={kind}\n"


def record(seq, kind, start, end, strand, parent):
    return f"{seq}\tmade\t{kind}\t{start}\t{end}\t.\t{strand}\t0\tID=x-{parent}-{start};Parent=rna-{parent};gbkey={kind}\n"


ANNOTATION = "".join([
    "##gff-version 3\n",
    "#!gff-spec-version 1.21\n",
    "#!genome-build MADEUP.1\n",
    "#!genome-build-accession Made_Assembly:XYZ_1.1\n",
    "#!annotation-date 01/02/2003\n",
    "#!annotation-source Made up for a test\n",
    region("SEQ_2.1", "chromosome", "2"),
    # reverse strand, three coding records, given out of order
    record("SEQ_2.1", "CDS", 5001, 5100, "-", "TX_000002.1"),
    record("SEQ_2.1", "CDS", 7001, 7050, "-", "TX_000002.1"),
    record("SEQ_2.1", "CDS", 6001, 6010, "-", "TX_000002.1"),
    region("SEQ_10.1", "chromosome", "10"),
    # another version than the table names
    record("SEQ_10.1", "CDS", 101, 200, "+", "TX_000006.5"),
    region("SEQ_1.1", "chromosome", "1"),
    # forward strand, two coding records and records that are not coding
    record("SEQ_1.1", "exon", 901, 1300, "+", "TX_000001.3"),
    record("SEQ_1.1", "CDS", 1001, 1100, "+", "TX_000001.3"),
    record("SEQ_1.1", "CDS", 2001, 2200, "+", "TX_000001.3"),
    record("SEQ_1.1", "five_prime_UTR", 901, 1000, "+", "TX_000001.3"),
    # a transcript the table does not name
    record("SEQ_1.1", "CDS", 3001, 3100, "+", "TX_000099.1"),
    region("SEQ_X.1", "chromosome", "X"),
    record("SEQ_X.1", "CDS", 301, 400, "+", "TX_000003.2"),
    record("SEQ_X.1", "CDS", 501, 600, "+", "TX_000003.2"),
    region("SEQ_Y.1", "chromosome", "Y"),
    record("SEQ_Y.1", "CDS", 351, 450, "+", "TX_000003.2-2"),
    record("SEQ_Y.1", "CDS", 551, 650, "+", "TX_000003.2-2"),
    region("SCAF_9.1", "genomic", "1"),
    # a placement on a sequence that is not a chromosome
    record("SCAF_9.1", "CDS", 11, 20, "+", "TX_000004.1"),
    record("SCAF_9.1", "CDS", 1001, 1100, "+", "TX_000001.3"),
    region("SEQ_MT.1", "mitochondrion", ""),
    record("SEQ_MT.1", "CDS", 41, 70, "+", "TX_000005.1"),
])

TRANSCRIPTS = "".join([
    "# a made-up table of reference transcripts\n",
    "gene\ttranscript\ttag\tnote\n",
    "genea\tTX_000001.3\tmade\tnone\n",
    "GENEB\tTX_000002.1\tmade\tnone\n",
    "GENEC\tTX_000003.2\tmade\tnone\n",
    "GENED\tTX_000004.1\tmade\tnone\n",
    "GENEE\tTX_000005.1\tmade\tnone\n",
    "GENEF\tTX_000006.4\tmade\tnone\n",
    "GENEG\tTX_000007.1\tmade\tnone\n",
    "GENEH\tnone\tnone\tno record carries the tag\n",
])


def of_gene(rows, gene, chrom=None):
    return [(r["chrom"], int(r["start"]), int(r["end"]), int(r["part"]), int(r["parts"]))
            for r in rows if r["gene"] == gene and (chrom is None or r["chrom"] == chrom)]


def main() -> int:
    print("The script, on a constructed annotation")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        gff = tmp / "made.gff"
        gff.write_text(ANNOTATION)
        transcripts = tmp / "made_gene_transcripts.tsv"
        transcripts.write_text(TRANSCRIPTS)
        out = tmp / "out" / "table.tsv"
        rc, err = run("--gff", gff, "--transcripts", transcripts, "--out", out)
        check("the script runs and writes the table into a folder it makes", rc == 0 and out.is_file(), err[-400:])
        if rc:
            return finish()
        head, columns, rows = read(out)
        check("the columns are the eight of the table", columns == COLUMNS, str(columns))
        check("1 forward strand: the coding records, start counted from 0, numbered in the order "
              "of the reference; a gene is written in capitals",
              of_gene(rows, "GENEA") == [("chr1", 1000, 1100, 1, 2), ("chr1", 2000, 2200, 2, 2)],
              str(of_gene(rows, "GENEA")))
        check("2 reverse strand: part 1 is the record furthest along the reference",
              of_gene(rows, "GENEB") == [("chr2", 5000, 5100, 3, 3), ("chr2", 6000, 6010, 2, 3),
                                         ("chr2", 7000, 7050, 1, 3)], str(of_gene(rows, "GENEB")))
        check("3 a transcript placed on two chromosomes has rows on both, each placement numbered by itself",
              of_gene(rows, "GENEC", "chrX") == [("chrX", 300, 400, 1, 2), ("chrX", 500, 600, 2, 2)]
              and of_gene(rows, "GENEC", "chrY") == [("chrY", 350, 450, 1, 2), ("chrY", 550, 650, 2, 2)],
              str(of_gene(rows, "GENEC")))
        check("4 a sequence that is not a chromosome gives no row, for a gene found only there "
              "and for a second placement of a gene found elsewhere",
              of_gene(rows, "GENED") == [] and len(of_gene(rows, "GENEA")) == 2
              and all(not r["chrom"].startswith("chrSCAF") for r in rows))
        check("5 the mitochondrion stands under its own name",
              of_gene(rows, "GENEE") == [("chrM", 40, 70, 1, 1)], str(of_gene(rows, "GENEE")))
        notes = {r["gene"]: r["transcript_in_annotation"] for r in rows}
        named = {r["gene"]: r["transcript"] for r in rows}
        check("6 another version of the transcript stands for it; the row keeps the transcript the "
              "table names and says which version is held",
              of_gene(rows, "GENEF") == [("chr10", 100, 200, 1, 1)] and named.get("GENEF") == "TX_000006.4"
              and notes.get("GENEF") == "version 5 of the annotation stands for version 4 of the table",
              str(notes.get("GENEF")))
        check("6 a transcript held under the version the table names says so",
              all(notes[g] == SAME for g in ("GENEA", "GENEB", "GENEC", "GENEE")))
        text = "\n".join(head)
        check("7 a transcript the annotation lacks has no row; the head names the gene, with the one "
              "found only off the chromosomes",
              of_gene(rows, "GENEG") == []
              and "# genes whose transcript has no coding record on a chromosome of the annotation: "
                  "GENED, GENEG" in text, text[-500:])
        check("8 a gene without a transcript is not looked for and not counted",
              "GENEH" not in text and all(r["gene"] != "GENEH" for r in rows)
              and "# genes with a transcript: 7; with coding sequence here: 5; without: 2; "
                  "under another version of the transcript: 1" in text, text[-500:])
        check("9 records that are not coding, and a transcript the table does not name, are not read",
              len(rows) == 11 and all(r["transcript"] != "TX_000099.1" for r in rows), str(len(rows)))
        md5 = hashlib.md5(gff.read_bytes()).hexdigest()
        tmd5 = hashlib.md5(transcripts.read_bytes()).hexdigest()
        check("10 the head names the annotation and the transcripts table, each with its checksum",
              f"# annotation: made.gff, md5 {md5}" in text
              and f"# reference transcripts: made_gene_transcripts.tsv, md5 {tmd5}" in text)
        check("10 the head carries the lines of the annotation on its build, source and date, "
              "and no other line of it",
              all(f"# annotation, {h}" in text for h in (
                  "genome-build MADEUP.1", "genome-build-accession Made_Assembly:XYZ_1.1",
                  "annotation-date 01/02/2003", "annotation-source Made up for a test"))
              and "gff-spec-version" not in text and "gff-version" not in text)
        check("10 the head names the genes under another version, and says who wrote the table",
              "# genes under another version of the transcript: GENEF" in text
              and "Written by bin/derive_coding_exons.py" in text and "do not edit by hand" in text)
        order = [(r["chrom"], int(r["start"])) for r in rows]
        check("11 chromosomes stand by number, then by name; within one, by position",
              [c for c, _ in order] == ["chr1"] * 2 + ["chr2"] * 3 + ["chr10"] + ["chrM"] + ["chrX"] * 2 + ["chrY"] * 2
              and all(a <= b for a, b in zip(order, order[1:]) if a[0] == b[0]), str(order))
        check("no cell of the table is empty", all(v != "" for r in rows for v in r.values()))

        packed = tmp / "made.gff.gz"
        with gzip.open(packed, "wt") as fh:
            fh.write(ANNOTATION)
        out_gz = tmp / "table.gz.tsv"
        rc_gz, err_gz = run("--gff", packed, "--transcripts", transcripts, "--out", out_gz)
        check("12 a gzip annotation gives the same rows",
              rc_gz == 0 and read(out_gz)[2] == rows, err_gz[-300:])
        out_bare = tmp / "table.bare.tsv"
        rc_b, err_b = run("--gff", gff, "--transcripts", transcripts, "--prefix", "", "--out", out_bare)
        bare = read(out_bare)[2] if rc_b == 0 else []
        check("12 another prefix: the names stand under it, the rest is the same",
              rc_b == 0 and [r["chrom"] for r in bare] == [r["chrom"][3:] for r in rows]
              and [{k: v for k, v in r.items() if k != "chrom"} for r in bare]
              == [{k: v for k, v in r.items() if k != "chrom"} for r in rows], err_b[-300:])

        stop = tmp / "stop.tsv"
        rc1, err1 = run("--gff", tmp / "absent.gff", "--transcripts", transcripts, "--out", stop)
        check("13 a missing annotation stops the script, by name",
              rc1 != 0 and "absent.gff not found" in err1 and not stop.exists(), err1[-300:])
        short = tmp / "short.tsv"
        short.write_text("gene\ttag\nGENEA\tmade\n")
        rc2, err2 = run("--gff", gff, "--transcripts", short, "--out", stop)
        check("13 a table without the columns gene and transcript stops it",
              rc2 != 0 and "no columns gene and transcript" in err2 and not stop.exists(), err2[-300:])
        twice = tmp / "twice.tsv"
        twice.write_text("gene\ttranscript\nGENEA\tTX_000001.3\nGENEZ\tTX_000001.2\n")
        rc3, err3 = run("--gff", gff, "--transcripts", twice, "--out", stop)
        check("13 two genes that name one transcript stop it",
              rc3 != 0 and "two genes name one transcript" in err3 and not stop.exists(), err3[-300:])
        loose = tmp / "loose.gff"
        loose.write_text(region("SCAF_9.1", "genomic", "1") + record("SCAF_9.1", "CDS", 11, 20, "+", "TX_000004.1"))
        rc4, err4 = run("--gff", loose, "--transcripts", transcripts, "--out", stop)
        check("13 an annotation without a chromosome stops it",
              rc4 != 0 and "no sequence that the annotation calls a chromosome" in err4 and not stop.exists(),
              err4[-300:])
        empty = tmp / "empty.gff"
        empty.write_text(region("SEQ_1.1", "chromosome", "1") + record("SEQ_1.1", "CDS", 11, 20, "+", "TX_000099.1"))
        rc5, err5 = run("--gff", empty, "--transcripts", transcripts, "--out", stop)
        check("13 an annotation without a coding record of any transcript of the table stops it",
              rc5 != 0 and "holds no coding record of a transcript" in err5 and not stop.exists(), err5[-300:])
        none = tmp / "none.tsv"
        none.write_text("gene\ttranscript\nGENEA\tnone\n")
        rc6, err6 = run("--gff", gff, "--transcripts", none, "--out", stop)
        check("13 a table in which no gene has a transcript stops it",
              rc6 != 0 and "no gene with a transcript" in err6 and not stop.exists(), err6[-300:])

    print("The tables of the panel")
    panels = (REPO / "conf" / "panels.config").read_text()
    tables = {}
    for key in ("coding_exons_hg38", "coding_exons_t2t"):
        named_ = re.search(key + r'\s*=\s*"\$\{projectDir\}/(assets/[^"]+)"', panels)
        tables[key] = REPO / named_.group(1) if named_ else None
    check("the panel block names a table for each reference, and each is a file",
          all(t is not None and t.is_file() for t in tables.values()), str(tables))
    for key, path in tables.items():
        if path is None or not path.is_file():
            continue
        head, columns, rows = read(path)
        text = "\n".join(head)
        check(f"14 {path.name}: the eight columns, rows, and no empty cell",
              columns == COLUMNS and len(rows) > 0 and all(v not in ("", None) for r in rows for v in r.values()),
              f"{columns} {len(rows)}")
        bad = [r for r in rows if not (0 <= int(r["start"]) < int(r["end"]))
               or not (1 <= int(r["part"]) <= int(r["parts"]))]
        check(f"15 {path.name}: every stretch has a base, and a part is one of its parts", not bad, str(bad[:2]))
        groups = {}
        for r in rows:
            groups.setdefault((r["gene"], r["chrom"]), []).append(r)
        uneven = [k for k, g in groups.items()
                  if sorted(int(r["part"]) for r in g) != list(range(1, int(g[0]["parts"]) + 1))
                  or len({r["transcript"] for r in g}) != 1]
        check(f"15 {path.name}: the parts of a gene on a chromosome are numbered 1 to parts, "
              "on one transcript", not uneven, str(uneven[:3]))

        def order(r):
            number = re.search(r"(\d+)$", r["chrom"])
            chrom = (0, int(number.group(1)), "") if number else (1, 0, r["chrom"])
            return chrom, int(r["start"]), int(r["end"]), r["gene"]

        check(f"16 {path.name}: the rows are in the order the script writes",
              [order(r) for r in rows] == sorted(order(r) for r in rows))
        check(f"16 {path.name}: every name of a chromosome begins as the alignments name them",
              all(re.fullmatch(r"chr([0-9]+|X|Y|M)", r["chrom"]) for r in rows),
              str(sorted({r["chrom"] for r in rows})[:30]))
        source = re.search(r"# reference transcripts: (\S+), md5 ([0-9a-f]{32})", text)
        table = REPO / "assets" / source.group(1) if source else None
        check(f"17 {path.name}: the head names the transcripts table as it stands",
              table is not None and table.is_file()
              and hashlib.md5(table.read_bytes()).hexdigest() == source.group(2),
              "the transcripts table changed: derive the table again")
        if table is None or not table.is_file():
            continue
        lines = [l for l in table.read_text().splitlines() if l.strip() and not l.startswith("#")]
        wanted = {r["gene"].strip().upper() for r in csv.DictReader(lines, delimiter="\t")
                  if r["transcript"].strip() not in ("", "none")}
        without = re.search(r"# genes whose transcript has no coding record on a chromosome of the "
                            r"annotation: (.*)", text)
        listed = set() if without is None or without.group(1).strip() == "none" else \
            {g.strip() for g in without.group(1).split(",")}
        have = {r["gene"] for r in rows}
        check(f"18 {path.name}: every gene of the transcripts table that has a transcript has rows, "
              "or is named in the head as without; no row is of another gene",
              without is not None and have | listed == wanted and not have & listed,
              f"{len(have)} with rows, {len(listed)} listed, {len(wanted)} wanted")
    return finish()


def finish() -> int:
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
