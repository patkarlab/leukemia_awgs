#!/usr/bin/env python3
"""
derive_coding_exons.py

Writes the table of coding exon sequence of the reference transcripts of a
panel on one reference: for every gene of the table of reference transcripts
(bin/derive_reference_transcripts.py), the stretches of the reference that
the coding sequence of its transcript lies on, as an annotation of that
reference gives them.

The duplication callers read the table (bin/duplication_facts.py, column
exon_overlap): a row of theirs says whether it overlaps coding exon sequence
of the reference transcript of the gene it is named for. The transcript is
the one a report would cite; the table of reference transcripts says which
tag of which annotation chose it.

The table is an asset, written once per reference and kept under version
control; the pipeline does not run this script. Its head says which
annotation it was derived from (file name, checksum, and the lines of the
annotation that give its build, source and date) and which table gave the
transcripts.

How a transcript is found
-------------------------
By its accession. An annotation of another reference need not carry the tag
that chose the transcript, and may hold another version of it: a record
whose accession is the same up to the version stands for the transcript,
and its rows say which version the annotation holds and which the table
names. A transcript the annotation does not hold has no row; the head
counts such genes and names them, and a caller reads "not assessed" for
them.

Which sequences
---------------
Only the sequences the annotation calls a chromosome (or the mitochondrion)
are read, under the name the alignments use: the prefix (--prefix, "chr")
and the name the annotation gives the chromosome. A transcript placed on
two chromosomes (a gene of the pseudo-autosomal region) has rows on both.

  chrom  start  end  gene  transcript  part  parts  transcript_in_annotation

start and end are as a BED gives them: start counts from 0, end is the last
base counted from 1. part numbers the stretches of one placement of the
transcript in the order of the transcript, 1 holding the start of the
coding sequence; parts is how many there are.

Nothing here names a gene or a transcript: both come from the table of
reference transcripts.

  derive_coding_exons.py --gff ANNOTATION.gff[.gz] \\
      --transcripts assets/PANEL_gene_transcripts.tsv --out TABLE.tsv
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import re
import sys
from pathlib import Path

__version__ = "0.1.0"

COLUMNS = ["chrom", "start", "end", "gene", "transcript", "part", "parts",
           "transcript_in_annotation"]
NONE = "none"
HEAD_KEYS = ("#!genome-build", "#!genome-build-accession", "#!annotation-source", "#!annotation-date")
SAME = "the version the table names"
OTHER = "version {held} of the annotation stands for version {named} of the table"
CHROMOSOME_KINDS = {"chromosome": None, "mitochondrion": "M"}


def die(msg: str) -> None:
    sys.stderr.write(f"ERROR: derive_coding_exons: {msg}\n")
    sys.exit(1)


def md5_of(path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def attributes(text: str) -> dict:
    return dict(kv.split("=", 1) for kv in text.rstrip(";").split(";") if "=" in kv)


def split_version(accession: str):
    """("NM_000000", "3") of "NM_000000.3"; the version is "" without one."""
    base, _, version = accession.partition(".")
    return base, version


def reference_transcripts(path: Path) -> dict:
    """gene -> transcript, for the genes of the table that have one."""
    wanted, header = {}, None
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if header is None:
            header = cells
            if "gene" not in header or "transcript" not in header:
                die(f"{path}: no columns gene and transcript")
            continue
        row = dict(zip(header, cells))
        if row["transcript"].strip() and row["transcript"].strip() != NONE:
            wanted[row["gene"].strip().upper()] = row["transcript"].strip()
    return wanted


def coding_stretches(gff: Path, by_base: dict, prefix: str):
    """(transcript base, sequence, placement) -> [strand, version held,
    [(start, end)]] of the coding records of the wanted transcripts; the
    name of every sequence that is a chromosome; the head lines."""
    found, names, head = {}, {}, []
    opener = gzip.open if str(gff).endswith(".gz") else open
    with opener(gff, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                if line.startswith(HEAD_KEYS):
                    head.append(line.rstrip("\n").lstrip("#!"))
                continue
            cells = line.rstrip("\n").split("\t")
            if len(cells) < 9:
                continue
            if cells[2] == "region":
                attrs = attributes(cells[8])
                kind = attrs.get("genome")
                if kind in CHROMOSOME_KINDS:
                    name = CHROMOSOME_KINDS[kind] or attrs.get("chromosome") or attrs.get("Name")
                    if name:
                        names[cells[0]] = prefix + name
                continue
            if cells[2] != "CDS":
                continue
            parent = attributes(cells[8]).get("Parent", "")
            match = re.fullmatch(r"rna-(.+?)(-\d+)?", parent)
            if not match:
                continue
            base, version = split_version(match.group(1))
            if base not in by_base:
                continue
            key = (base, cells[0], match.group(2) or "")
            entry = found.setdefault(key, [cells[6], version, []])
            entry[2].append((int(cells[3]) - 1, int(cells[4])))
    return found, names, head


def table_rows(wanted: dict, found: dict, names: dict):
    """The rows of the table, and the genes whose transcript has no row."""
    by_base = {split_version(t)[0]: (g, t) for g, t in wanted.items()}
    rows = []
    for (base, sequence, _placement), (strand, held, stretches) in found.items():
        if sequence not in names:
            continue                      # not a chromosome of the annotation
        gene, transcript = by_base[base]
        named = split_version(transcript)[1]
        note = SAME if held == named else OTHER.format(held=held or NONE, named=named or NONE)
        ordered = sorted(set(stretches), reverse=(strand == "-"))
        for number, (start, end) in enumerate(ordered, start=1):
            rows.append([names[sequence], start, end, gene, transcript, number, len(ordered), note])

    def order(row):
        number = re.search(r"(\d+)$", row[0])
        chrom = (0, int(number.group(1)), "") if number else (1, 0, row[0])
        return chrom, row[1], row[2], row[3]

    rows.sort(key=order)
    with_rows = {r[3] for r in rows}
    return rows, sorted(g for g in wanted if g not in with_rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gff", required=True, type=Path, help="Annotation of the reference in GFF3, plain or gzip.")
    ap.add_argument("--transcripts", required=True, type=Path,
                    help="Table of reference transcripts (bin/derive_reference_transcripts.py).")
    ap.add_argument("--prefix", default="chr",
                    help="What stands before the name of a chromosome in the alignments (default chr).")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    for path in (args.gff, args.transcripts):
        if not path.exists():
            die(f"{path} not found")
    wanted = reference_transcripts(args.transcripts)
    if not wanted:
        die(f"{args.transcripts}: no gene with a transcript")
    by_base = {split_version(t)[0]: g for g, t in wanted.items()}
    if len(by_base) != len(wanted):
        die(f"{args.transcripts}: two genes name one transcript")
    found, names, head = coding_stretches(args.gff, by_base, args.prefix)
    if not names:
        die(f"{args.gff.name}: no sequence that the annotation calls a chromosome")
    rows, without = table_rows(wanted, found, names)
    if not rows:
        die(f"{args.gff.name} holds no coding record of a transcript of {args.transcripts.name}")
    other = sorted({r[3] for r in rows if r[7] != SAME})

    notes = [
        "Coding exon sequence of the reference transcripts of a panel on one reference: the stretches of the",
        "reference that the coding sequence of each transcript lies on. Read by the duplication callers",
        "(bin/duplication_facts.py, column exon_overlap). start counts from 0, end is the last base counted",
        "from 1, as a BED gives them; part numbers the stretches in the order of the transcript.",
        f"Written by bin/derive_coding_exons.py {__version__}; do not edit by hand, derive again.",
        f"annotation: {args.gff.name}, md5 {md5_of(args.gff)}",
    ] + [f"annotation, {h}" for h in head] + [
        f"reference transcripts: {args.transcripts.name}, md5 {md5_of(args.transcripts)}",
        f"genes with a transcript: {len(wanted)}; with coding sequence here: {len(wanted) - len(without)}; "
        f"without: {len(without)}; under another version of the transcript: {len(other)}",
        "genes whose transcript has no coding record on a chromosome of the annotation: "
        + (", ".join(without) if without else NONE),
        "genes under another version of the transcript: " + (", ".join(other) if other else NONE),
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="\n") as out:
        for n in notes:
            out.write(f"# {n}\n")
        out.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            if any(str(c) == "" for c in r):
                die(f"an empty cell in a row of {r[3]}")
            out.write("\t".join(str(c) for c in r) + "\n")
    sys.stderr.write(f"{args.out}: {len(rows)} stretch(es) of {len(wanted) - len(without)} gene(s); "
                     f"{len(without)} gene(s) without, {len(other)} under another version\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
