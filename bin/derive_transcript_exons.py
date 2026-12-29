#!/usr/bin/env python3
"""
derive_transcript_exons.py

Writes, for each reference the report draws on, one table of the exons of one
transcript of every gene: where the exons lie, in the order of the
transcript, and where its coding sequence starts and ends. The report draws
genes, exons and joined genes from it (bin/report_builder/drawings.py).

One transcript for a gene, the same on every reference
------------------------------------------------------
The choice is made once and holds for all references, in this order:

  1. the transcript the table of reference transcripts of the panel names
     (bin/derive_reference_transcripts.py). The gene-level copy number step
     numbers its exons on it;
  2. the transcript that carries the tag (--tag) in the annotation --tag-from;
  3. the longest transcript of the annotation --longest-from: the choice the
     gene-level step makes where no transcript is named.

A transcript is found in an annotation by its accession; a record of another
version stands for it where only that is there, and the column basis says
so. An exon has the number it has on the whole transcript, 1 being the
first, coding or not: the number the table of segments of the gene-level
step gives.

Only sequences that the annotation calls a chromosome are read, under the
name the alignments use (--prefix). A transcript placed at more than one
place has a row for each.

  chrom  start  end  strand  gene  transcript  basis  exons  exon_starts
  exon_ends  coding_start  coding_end

Positions are as a BED gives them: a start counts from 0, an end is the last
base counted from 1. exon_starts and exon_ends are lists with commas, in the
order of the transcript. coding_start and coding_end are the lowest and the
highest place of the coding sequence on the reference, "none" for a
transcript without one.

The tables are assets, written once and kept under version control; the
pipeline does not run this script. Nothing here names a gene.

  derive_transcript_exons.py \\
      --gff NAME=ANNOTATION.gff[.gz] --out NAME=TABLE.tsv.gz [more pairs] \\
      --transcripts assets/PANEL_gene_transcripts.tsv \\
      --tag "MANE Select" --tag-from NAME --longest-from NAME
"""
from __future__ import annotations

import argparse
import gzip
import io
import re
import sys
from pathlib import Path

from derive_coding_exons import (CHROMOSOME_KINDS, HEAD_KEYS, attributes, md5_of, reference_transcripts,
                                 split_version)

__version__ = "0.1.0"

COLUMNS = ["chrom", "start", "end", "strand", "gene", "transcript", "basis", "exons",
           "exon_starts", "exon_ends", "coding_start", "coding_end"]
NONE = "none"
# The records that are a transcript for the gene-level step.
TRANSCRIPT_FEATURES = ("mRNA", "transcript")
BASIS_PANEL = "reference transcript of the panel"
BASIS_TAG = "tagged {tag}"
BASIS_LONGEST = "longest transcript of the annotation {name}"
OTHER_VERSION = "; the annotation holds this version, {named} is the one chosen"


def die(msg: str) -> None:
    sys.stderr.write(f"ERROR: derive_transcript_exons: {msg}\n")
    sys.exit(1)


class Record:
    """One transcript at one place of one annotation."""

    __slots__ = ("gene", "accession", "sequence", "strand", "tags", "exons", "coding")

    def __init__(self, gene, accession, sequence, strand, tags):
        self.gene, self.accession, self.sequence, self.strand = gene, accession, sequence, strand
        self.tags, self.exons, self.coding = tags, [], []

    def length(self) -> int:
        return sum(end - start for start, end in self.exons)

    def ordered(self) -> list:
        return sorted(set(self.exons), reverse=(self.strand == "-"))


def read_annotation(path: Path, prefix: str):
    """The transcript records on the chromosomes of an annotation, and the
    lines of its head that say what it is."""
    records, names, head = {}, {}, []
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                if line.startswith(HEAD_KEYS):
                    head.append(line.rstrip("\n").lstrip("#!"))
                continue
            cells = line.rstrip("\n").split("\t")
            if len(cells) < 9:
                continue
            kind = cells[2]
            if kind == "region":
                attrs = attributes(cells[8])
                if attrs.get("genome") in CHROMOSOME_KINDS:
                    name = CHROMOSOME_KINDS[attrs["genome"]] or attrs.get("chromosome") or attrs.get("Name")
                    if name:
                        names[cells[0]] = prefix + name
            elif kind in TRANSCRIPT_FEATURES:
                attrs = attributes(cells[8])
                rid = attrs.get("ID", "")
                accession = attrs.get("transcript_id") or (rid[4:] if rid.startswith("rna-") else rid)
                gene = attrs.get("gene") or attrs.get("Name") or ""
                if rid and gene:
                    records[(cells[0], rid)] = Record(gene, accession, cells[0], cells[6],
                                                      attrs.get("tag", "").split(","))
            elif kind in ("exon", "CDS"):
                record = records.get((cells[0], attributes(cells[8]).get("Parent", "")))
                if record is not None:
                    (record.exons if kind == "exon" else record.coding).append((int(cells[3]) - 1, int(cells[4])))
    if not names:
        die(f"{path.name}: no sequence that the annotation calls a chromosome")
    kept = []
    for record in records.values():
        if record.sequence in names and record.exons:
            record.sequence = names[record.sequence]
            kept.append(record)
    return kept, head


def choose(panel: dict, tagged: list, longest: list, tag: str, longest_name: str) -> dict:
    """gene in capitals -> (gene, accession, basis), once for all references."""
    chosen = {}
    best = {}
    for record in longest:
        key = record.gene.upper()
        if key not in best or record.length() > best[key].length():
            best[key] = record
    for key, record in best.items():
        chosen[key] = (record.gene, record.accession, BASIS_LONGEST.format(name=longest_name))
    for record in sorted(tagged, key=lambda r: r.accession, reverse=True):
        if tag in record.tags:
            chosen[record.gene.upper()] = (record.gene, record.accession, BASIS_TAG.format(tag=tag))
    for key, accession in panel.items():
        chosen[key] = (chosen[key][0] if key in chosen else key, accession, BASIS_PANEL)
    return chosen


def table_rows(records: list, chosen: dict) -> list:
    by_gene = {}
    for record in records:
        by_gene.setdefault(record.gene.upper(), []).append(record)
    rows = []
    for key, (gene, accession, basis) in chosen.items():
        held = by_gene.get(key, [])
        found, note = [r for r in held if r.accession == accession], basis
        if not found:
            base = split_version(accession)[0]
            found = [r for r in held if split_version(r.accession)[0] == base]
            note = basis + OTHER_VERSION.format(named=accession)
        for r in found:
            exons = r.ordered()
            rows.append([r.sequence, min(s for s, _ in exons), max(e for _, e in exons), r.strand, gene,
                         r.accession, note, len(exons),
                         ",".join(str(s) for s, _ in exons), ",".join(str(e) for _, e in exons),
                         min(s for s, _ in r.coding) if r.coding else NONE,
                         max(e for _, e in r.coding) if r.coding else NONE])

    def order(row):
        number = re.search(r"(\d+)$", row[0])
        return ((0, int(number.group(1)), "") if number else (1, 0, row[0])), row[1], row[2], row[4]

    return sorted(rows, key=order)


def pairs(values: list, what: str) -> dict:
    out = {}
    for value in values:
        name, sep, path = value.partition("=")
        if not sep or not name or not path or name in out:
            die(f"{what} {value}: give NAME=PATH, each name once")
        out[name] = Path(path)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gff", required=True, action="append", metavar="NAME=PATH")
    ap.add_argument("--out", required=True, action="append", metavar="NAME=PATH")
    ap.add_argument("--transcripts", required=True, type=Path)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--tag-from", required=True, metavar="NAME")
    ap.add_argument("--longest-from", required=True, metavar="NAME")
    ap.add_argument("--prefix", default="chr")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    gffs, outs = pairs(args.gff, "--gff"), pairs(args.out, "--out")
    if set(gffs) != set(outs):
        die("--gff and --out name different references")
    for name in (args.tag_from, args.longest_from):
        if name not in gffs:
            die(f"no annotation is given under the name {name}")
    for path in [*gffs.values(), args.transcripts]:
        if not path.exists():
            die(f"{path} not found")
    panel = reference_transcripts(args.transcripts)
    read = {name: read_annotation(path, args.prefix) for name, path in gffs.items()}
    chosen = choose(panel, read[args.tag_from][0], read[args.longest_from][0], args.tag, args.longest_from)

    for name, path in outs.items():
        records, head = read[name]
        rows = table_rows(records, chosen)
        if not rows:
            die(f"{gffs[name].name} holds none of the transcripts chosen")
        held = {r[4].upper() for r in rows}
        without = sorted(g for g in panel if g not in held)
        notes = [
            "Exons of one transcript of every gene on one reference, for the drawings of the report. Positions as",
            "a BED gives them. An exon is numbered on the whole transcript, the first exon being 1.",
            f"Written by bin/derive_transcript_exons.py {__version__}; do not edit by hand, derive again.",
            f"reference: {name}",
            f"annotation: {gffs[name].name}, md5 {md5_of(gffs[name])}",
        ] + [f"annotation, {h}" for h in head] + [
            f"reference transcripts of the panel: {args.transcripts.name}, md5 {md5_of(args.transcripts)}",
            f"else the transcript tagged {args.tag} in {gffs[args.tag_from].name}",
            f"else the longest transcript of {gffs[args.longest_from].name}",
            f"genes: {len(held)}; rows: {len(rows)}",
            "genes of the panel with a transcript that this annotation does not hold on a chromosome: "
            + (", ".join(without) or NONE),
        ]
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(f"# {n}\n" for n in notes) + "\t".join(COLUMNS) + "\n"
        text += "".join("\t".join(str(c) for c in r) + "\n" for r in rows)
        if str(path).endswith(".gz"):
            # No time and no name in the head of the file: the same input gives the same bytes.
            buffer = io.BytesIO()
            with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as fh:
                fh.write(text.encode())
            path.write_bytes(buffer.getvalue())
        else:
            path.write_text(text)
        sys.stderr.write(f"{path}: {len(rows)} row(s) of {len(held)} gene(s)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
