#!/usr/bin/env python3
"""
change_table.py

The table of the changes of copy number: one row for every change a hypothesis
of the copy number fit reads in the genome, by the name the pipeline gives it
(the karyotype record of the hypothesis), and one for every segment inside a
region of the panel that the pipeline marks for its default view. The report
makes the table from those two files and works nothing out but the size.

The rows of the genome belong to their hypothesis and are shown for the one
that is chosen; the segments inside a gene are read from depth in bins of
1,000 bases, whatever the hypothesis, and stand under EVERY. Each names the gene it
is read for and, where that gene is marked for such a change
(report_gene_groups.tsv), the reading: a tumour suppressor that is lost or an
oncogene that is gained. gene_exons are the exons of that gene alone, in the
transcript the report draws; a region can hold more genes than one.

  rule of report_forms.tsv
  changes_of  KARYOTYPES|SEGMENTS: the kind of the karyotype records and the
              table of the report that holds the segments
"""

from __future__ import annotations

import json

import gene_groups
import region_copies

EVERY = "every hypothesis"
NOT_ASSESSED, NONE = "not assessed", "none"
COLUMNS = ["change_id", "hypothesis", "change", "state", "size", "size_bp", "copies", "copies_expected", "major_minor",
           "cells", "cells_interval", "allele_share", "allele_sites", "junction", "junction_reads", "junction_molecules",
           "chrom", "start", "end", "found_in", "region", "gene", "reading", "exons", "gene_exons", "iscn_karyotype", "iscn_sequence_based", "place"]
IN_GENOME, IN_GENE = "bins of 1 Mb, GRCh38", "bins of 1 kb, T2T-CHM13"
# How the junctions at the edges of a segment rank in the order of the rows.
JUNCTIONS = {"a junction at both edges": 1, "a junction at one edge": 2}
STATES = {"GAIN": "gain", "LOSS": "loss", "HOMOZYGOUS_LOSS": "loss"}


class ChangeError(Exception):
    pass


def size_text(bases) -> str:
    if bases >= 1_000_000:
        return f"{bases / 1_000_000:.2f}".rstrip("0").rstrip(".") + " Mb"
    return f"{bases / 1_000:.1f}".rstrip("0").rstrip(".") + " kb" if bases >= 1_000 else f"{bases} bp"


def said(value, word=NOT_ASSESSED) -> str:
    return word if value is None or str(value).strip() == "" else str(value)


def genome_rows(paths) -> list:
    rows = []
    for path in paths:
        record = json.loads(path.read_text())
        hypothesis = str(record["hypothesis"])
        terms = {t.get("label"): t for t in record.get("iscn_terms_of_changes") or []}
        for n, a in enumerate(record.get("abnormalities") or [], 1):
            evidence, term = a.get("evidence") or {}, terms.get(a["label"]) or {}
            size = int(a["end"]) - int(a["start"])
            minor = a["minor_copies"]
            rows.append(dict(
                change_id=f"{hypothesis}:{a['label']}", hypothesis=hypothesis, change=a["label"], state=a["kind"],
                size=size_text(size), size_bp=size, copies=a["total_copies"], copies_expected=a["copies_against"],
                major_minor=f"{int(a['total_copies']) - minor}:{minor}" if isinstance(minor, int) else NOT_ASSESSED,
                cells=said(a["cell_fraction"]).partition(":")[0], cells_interval=said(a["cell_fraction_interval"]),
                allele_share=said(evidence.get("on_target_minor_share")), allele_sites=said(evidence.get("on_target_sites")),
                junction="not looked for", junction_reads="not applicable", junction_molecules="not applicable",
                chrom=a["chrom"], start=a["start"], end=a["end"], found_in=IN_GENOME, region="not applicable",
                gene="not applicable", reading="not applicable",
                exons="not applicable", gene_exons="not applicable", iscn_karyotype=said(term.get("karyotype_style"), "not stated"),
                iscn_sequence_based=said(term.get("sequence_based"), "not stated"), place=n))
    return rows


def exons_of(gene, genes, exons) -> str:
    """The exons a segment covers of one gene: `exons` holds one part for each
    transcript of the region, in the order of `genes`."""
    held = dict(zip(genes.split(";"), exons.split(";")))
    return held.get(gene, NONE)


def gene_rows(held, groups=None, here=None, words=None) -> list:
    if held is None:
        return []
    cells = {n: held["column"](n) for n in (
        "region", "chrom", "start", "end", "call", "copy_number", "copies_expected", "exons", "junction_match",
        "junctions", "junction_reads", "junction_molecules", "default_view", "transcript_gene")}
    rows = []
    for r in range(held["rows"]):
        if cells["default_view"][r] != "yes":
            continue
        size = int(cells["end"][r]) - int(cells["start"][r])
        exons = cells["exons"][r]
        state = STATES.get(cells["call"][r], "unchanged")
        junction = cells["junction_match"][r]
        copies, against = cells["copy_number"][r], cells["copies_expected"][r]
        if here is not None:    # the copies of the region under the hypothesis, times the level of the stretch
            whole, normal = here.get(cells["region"][r], (words["here_not_settled"], against))
            copies, against = region_copies.part_of(whole, copies, against, words), normal
        gene, reading = gene_groups.reading_of(groups, cells["region"][r], cells["transcript_gene"][r], state)
        rows.append((JUNCTIONS.get(junction, 3), r, dict(
            change_id=f"{cells['region'][r]}:{cells['start'][r]}-{cells['end'][r]}", hypothesis=EVERY,
            change=f"{cells['region'][r]} {state}" + ("" if ";" in exons or exons == NONE else f", exon{'s' if '-' in exons else ''} {exons}"),
            state=state, size=size_text(size), size_bp=size, copies=copies,
            copies_expected=against, major_minor=NOT_ASSESSED, cells=NOT_ASSESSED,
            cells_interval=NOT_ASSESSED, allele_share=NOT_ASSESSED, allele_sites=NOT_ASSESSED,
            junction={"a junction at both edges": "at both edges", "a junction at one edge": "at one edge"}.get(junction, junction),
            junction_reads=cells["junction_reads"][r], junction_molecules=cells["junction_molecules"][r],
            chrom=cells["chrom"][r], start=cells["start"][r], end=cells["end"][r], found_in=IN_GENE,
            region=cells["region"][r], gene=gene, reading=reading, exons=exons,
            gene_exons=exons_of(gene, cells["transcript_gene"][r], exons), iscn_karyotype="not stated", iscn_sequence_based="not stated", place=0)))
    rows.sort(key=lambda x: x[:2])
    for n, (_rank, _row, row) in enumerate(rows, 1):
        row["place"] = 1000 + n
    return [row for _rank, _row, row in rows]


def make(karyotypes, segments, groups=None, here=None, words=None):
    """(names, {name: [cells]}): the changes in the genome by hypothesis, then the
    segments inside genes, those with a junction at their edges first. `here` gives
    {region: (copies, copies expected)} under one hypothesis (region_copies.py); the
    copies of a segment are then those of its region times its level."""
    try:
        rows = genome_rows(karyotypes) + gene_rows(segments, groups, here, words)
    except (KeyError, TypeError, ValueError) as exc:
        raise ChangeError(f"a change cannot be read: {exc!r}") from exc
    twice = [r["change_id"] for r in rows if sum(1 for o in rows if o["change_id"] == r["change_id"]) > 1]
    for n, row in enumerate(rows):
        if row["change_id"] in twice:
            row["change_id"] += f":{row['chrom']}:{row['start']}"
    return list(COLUMNS), {name: [str(row[name]) for row in rows] for name in COLUMNS}
