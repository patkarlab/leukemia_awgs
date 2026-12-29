#!/usr/bin/env python3
"""
derive_reference_transcripts.py

Writes the table of reference transcripts of a panel: for every gene that a
label of the panel intervals names, the transcript that an annotation marks
with a tag (for instance "MANE Select"). The gene-level copy number step
numbers exons on that transcript (bin/call_gene_cnv.py with
--reference-transcripts, bin/gene_cnv_describe.py), so that a deletion is
named by the exons of the transcript that a report would cite and not by
those of the longest transcript of the annotation, which may be a predicted
one.

The table is an asset, written once and kept under version control; the
pipeline does not run this script. It says in its head which annotation it
was derived from (file name, checksum, and the lines of the annotation that
give its build, source and date), which tag was asked for and which panel
intervals gave the genes. A gene without a record carrying the tag is a row
too, and says so; no cell is empty.

Nothing here names a gene or a transcript: the genes come from the labels of
the panel intervals, read with the reader that every step shares
(bin/panel_labels.py), the transcripts and the tag from the annotation and
the command line.

  derive_reference_transcripts.py --gff ANNOTATION.gff.gz --tag "MANE Select" \\
      --panel-bed PANEL.bed [--panel-bed MORE.bed] --out TABLE.tsv
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import sys
from pathlib import Path

import panel_labels

__version__ = "0.1.0"

COLUMNS = ["gene", "transcript", "tag", "note"]
NONE = "none"
# Lines of the head of an annotation that say what it is.
HEAD_KEYS = ("#!genome-build", "#!genome-build-accession", "#!annotation-source", "#!annotation-date")
TRANSCRIPT_FEATURES = ("mRNA", "transcript")
NOTE_FOUND = "one record of the annotation carries the tag"
NOTE_SEVERAL = "{n} records of the annotation carry the tag, on {sequences} sequence(s); the first by accession is given"
NOTE_ABSENT = "no record of the annotation carries the tag under this name"


def die(msg: str) -> None:
    sys.stderr.write(f"ERROR: derive_reference_transcripts: {msg}\n")
    sys.exit(1)


def gene_tokens(label: str) -> list:
    """The genes a label of the panel intervals names, as the gene-level step
    reads them (exon_tokens of bin/call_gene_cnv.py)."""
    if panel_labels.is_compound(label):
        return sorted(panel_labels.norm_tokens(label))
    return panel_labels.token_list(label)


def panel_genes(paths: list) -> list:
    genes = set()
    for path in paths:
        for line in Path(path).read_text().splitlines():
            if not line.strip() or line.startswith(("#", "track")):
                continue
            cells = line.split("\t")
            if len(cells) >= 4:
                genes.update(t.upper() for t in gene_tokens(cells[3].strip()))
    return sorted(genes)


def md5_of(path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def attributes(text: str) -> dict:
    return dict(kv.split("=", 1) for kv in text.rstrip(";").split(";") if "=" in kv)


def tagged_transcripts(gff: Path, tag: str, wanted: set):
    """gene -> [(transcript, sequence)] for the records that carry the tag,
    and the lines of the head of the annotation that say what it is."""
    found, head = {}, []
    opener = gzip.open if str(gff).endswith(".gz") else open
    with opener(gff, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                if line.startswith(HEAD_KEYS):
                    head.append(line.rstrip("\n").lstrip("#!"))
                continue
            cells = line.rstrip("\n").split("\t")
            if len(cells) < 9 or cells[2] not in TRANSCRIPT_FEATURES:
                continue
            attrs = attributes(cells[8])
            if tag not in attrs.get("tag", "").split(","):
                continue
            gene = (attrs.get("gene") or "").upper()
            transcript = attrs.get("transcript_id") or attrs.get("Name") or ""
            if gene in wanted and transcript:
                found.setdefault(gene, []).append((transcript, cells[0]))
    return found, head


def table_rows(genes: list, found: dict, tag: str) -> list:
    rows = []
    for gene in genes:
        records = sorted(set(found.get(gene, [])))
        if not records:
            rows.append([gene, NONE, NONE, NOTE_ABSENT])
            continue
        accessions = sorted({r[0] for r in records})
        note = (NOTE_FOUND if len(records) == 1 else
                NOTE_SEVERAL.format(n=len(records), sequences=len({r[1] for r in records})))
        rows.append([gene, accessions[0], tag, note])
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gff", required=True, type=Path, help="Annotation in GFF3, plain or gzip.")
    ap.add_argument("--tag", required=True, help="Tag of the records to take, as the annotation writes it.")
    ap.add_argument("--panel-bed", required=True, type=Path, action="append",
                    help="Panel intervals with the label in the fourth column. May be given more than once.")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    for path in [args.gff] + args.panel_bed:
        if not path.exists():
            die(f"{path} not found")
    genes = panel_genes(args.panel_bed)
    if not genes:
        die("no gene in the labels of the panel intervals")
    found, head = tagged_transcripts(args.gff, args.tag, set(genes))
    if not found:
        die(f"no record of {args.gff.name} carries the tag '{args.tag}' for a gene of the panel")
    rows = table_rows(genes, found, args.tag)

    notes = [
        "Reference transcripts of the genes of a panel: the transcript on which the gene-level copy number",
        "step numbers exons (bin/call_gene_cnv.py --reference-transcripts). A gene without such a transcript",
        "is numbered on the longest transcript of the annotation the step is given, and its rows say so.",
        f"Written by bin/derive_reference_transcripts.py {__version__}; do not edit by hand, derive again.",
        f"annotation: {args.gff.name}, md5 {md5_of(args.gff)}",
    ] + [f"annotation, {h}" for h in head] + [
        f"tag: {args.tag}",
    ] + [f"panel intervals: {p.name}, md5 {md5_of(p)}" for p in args.panel_bed] + [
        f"genes: {len(rows)}; with a transcript: {sum(1 for r in rows if r[1] != NONE)}; "
        f"without: {sum(1 for r in rows if r[1] == NONE)}",
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="\n") as out:
        for n in notes:
            out.write(f"# {n}\n")
        out.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            if any(str(c) == "" for c in r):
                die(f"an empty cell in the row of {r[0]}")
            out.write("\t".join(str(c) for c in r) + "\n")
    sys.stderr.write(f"{args.out}: {len(rows)} gene(s), {sum(1 for r in rows if r[1] != NONE)} with a transcript "
                     f"tagged '{args.tag}'\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
