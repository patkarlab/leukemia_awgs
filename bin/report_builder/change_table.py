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
1,000 bases, whatever the hypothesis, and stand under EVERY. A region of the panel
holds the bases around a gene too, and can hold more genes than one, so its name does
not say where a segment lies. The genes of a segment are those whose place shares a
base with it (genes); gene is the one of them the row is read for: one that is marked
for such a change (report_gene_groups.tsv) before one that is not, and one with an exon
in the segment before one without. A marked gene gives the reading: a tumour suppressor
that is lost or an oncogene that is gained. gene_exons are the exons of that gene alone,
in the transcript the report draws, and exons names the gene of each where the region
holds more than one. A segment that meets no gene says so in its name, with the nearest
gene of its region and how far away it is, and carries no reading.

  rule of report_forms.tsv
  changes_of  KARYOTYPES|SEGMENTS: the kind of the karyotype records and the
              table of the report that holds the segments
              KARYOTYPES|SEGMENTS|VERDICTS: and the table of the verdicts against the normals
              of the panel (bin/cnv_verdict.py). A case that has it gets a row for every
              verdict of its starting view, and the segments that no such verdict covers by
              half or more (their column normals_view) say in read_against that only the
              run-mates show them. A case without it has none of this and not the two
              columns NORMALS_COLUMNS

The front page names the genes of changes with a junction at both edges. Which genes it names besides, and with which words, are rows of
report_named_genes.tsv: named_genes and named_by of a row say so, and named_by begins with COUNTED where such a change is only counted.
"""

from __future__ import annotations

import json

import gene_groups
import region_copies
import report_config
import table_view

EVERY = "every hypothesis"
NOT_ASSESSED, NONE = "not assessed", "none"
COLUMNS = ["change_id", "hypothesis", "change", "state", "size", "size_bp", "copies", "copies_expected", "major_minor",
           "cells", "cells_interval", "allele_share", "allele_sites", "junction", "junction_reads", "junction_molecules",
           "chrom", "start", "end", "found_in", "region", "gene", "genes", "reading", "exons", "gene_exons", "known_place", "reads_low", "iscn_karyotype", "iscn_sequence_based", "place",
           "named_genes", "named_by"]
NORMALS_COLUMNS = ["read_against", "normals_tier"]
IN_GENOME, IN_GENE = "bins of 1 Mb, GRCh38", "bins of 1 kb, T2T-CHM13"
IN_NORMALS = "fixed bins against the normals, T2T-CHM13"
AGAINST_NORMALS, RUN_MATES_ONLY, NOT_APPLICABLE = "the normals", "the run-mates only", "not applicable"
NAMES_FILE = "report_named_genes.tsv"
NAME_COLUMNS = ["kind", "read_with", "where", "extent", "counted", "words"]
WITH_NORMALS, WITH_RUN_MATES = "normals", "run-mates"
WHOLE, AN_EXON = "whole gene", "an exon"
COUNTED = "counted only: "
# How the junctions at the edges of a segment rank in the order of the rows.
JUNCTIONS = {"a junction at both edges": 1, "a junction at one edge": 2}
STATES = {"GAIN": "gain", "LOSS": "loss", "HOMOZYGOUS_LOSS": "loss"}


class ChangeError(Exception):
    pass


def read_names(cfg):
    """{names: [...], counted: {entry: why}} of report_named_genes.tsv, or None where the folder of assets has no such table."""
    path = cfg.assets / NAMES_FILE
    if not path.is_file():
        return None
    cfg.files["named_genes"] = path
    names, counted = [], {}
    for n, row in enumerate(report_config.read_asset(path, NAME_COLUMNS), 1):
        where = f"{NAMES_FILE}, row {n}"
        if row["kind"] == "count" and row["where"] not in counted:
            counted[row["where"]] = row["words"]
        elif row["kind"] == "name" and row["read_with"] in (WITH_NORMALS, WITH_RUN_MATES) and row["extent"] in (WHOLE, AN_EXON):
            names.append(dict(row, where=report_config.parse_filter(row["where"], where), counted=report_config.yes_no(row["counted"], where)))
        else:
            raise ChangeError(f"{where}: a row is name or count, an entry is listed once, read_with is {WITH_NORMALS} or {WITH_RUN_MATES} and extent is {WHOLE} or {AN_EXON}")
    return {"names": names, "counted": counted}


def named(rules, read_with, cells, region, genes, exons_by_gene):
    """(the genes the front page names for a change, by what): `cells` are those of the change in its table."""
    for rule in (rules or {"names": []})["names"]:
        if rule["read_with"] != read_with or not genes or not all(c in cells and table_view.passes(f, cells[c]) for c, f in rule["where"].items()):
            continue
        if rule["extent"] == WHOLE:
            held = [g for g in genes if exons_by_gene.get(g) == "all"]
            if not held:
                continue
        else:
            held = [g for g in genes if exons_by_gene.get(g, NONE) != NONE]
        why = next((rules["counted"][e] for e in gene_groups.entries_of([region]) if e in rules["counted"]), None) if rule["counted"] else None
        if why or not held:
            return ",".join(held or genes), COUNTED + (why or "without an exon")
        return ",".join(held), rule["words"]
    return NONE, NONE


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
                gene="not applicable", genes="not applicable", reading="not applicable",
                exons="not applicable", gene_exons="not applicable", known_place="not applicable", reads_low="not applicable", iscn_karyotype=said(term.get("karyotype_style"), "not stated"),
                iscn_sequence_based=said(term.get("sequence_based"), "not stated"), place=n,
                named_genes=NONE, named_by=NONE))
    return rows


def exons_of(gene, genes, exons) -> str:
    """The exons a segment covers of one gene: `exons` holds one part for each
    transcript of the region, in the order of `genes`."""
    held = dict(zip(genes.split(";"), exons.split(";")))
    return held.get(gene, NONE)


def exons_said(genes, exons) -> str:
    """The exons a segment covers, each part with its gene where the region holds the
    transcripts of more genes than one."""
    named = [(g, x) for g, x in zip(genes.split(";"), exons.split(";")) if x != NONE]
    if ";" not in genes:
        return exons
    return "; ".join(f"{g}: {x}" for g, x in named) or NONE


def genes_at(region, chrom, start, end, transcripts, exons, places):
    """(the genes of the region a segment meets; the nearest of them and its distance in
    bases where it meets none). `places` is {gene: [(chrom, start, end), ...]}. None in
    place of the genes where that is not known: a gene of the region has no place."""
    entries, near, unknown = gene_groups.entries_of([region]), [], False
    met = [g for g, x in zip(transcripts.split(";"), exons.split(";")) if x != NONE and g in entries]
    for gene in entries:
        held = [p for p in (places or {}).get(gene, []) if p[0] == chrom]
        unknown |= not held
        for _chrom, a, b in held:
            if a < end and start < b:
                met.append(gene)
            else:
                near.append((a - end if a >= end else start - b, gene))
    if met:
        return [g for g in entries if g in met], None
    return (None, None) if unknown or not near else ([], min(near)[::-1])


def named_by_place(region, state, genes, beside, transcripts, exons) -> str:
    """The name of a segment: the genes it meets with their exons, or the gene it lies
    beside."""
    if genes is None:
        return f"{region} {state}"
    if not genes:
        return f"{state} beside {beside[0]}, {size_text(beside[1])} away"
    held = {g: exons_of(g, transcripts, exons) for g in genes}
    covered = [(g, x) for g, x in held.items() if x != NONE]
    said = ""
    if len(covered) == 1:
        gene, numbers = covered[0]
        said = f", {'' if len(genes) == 1 else gene + ' '}exon{'s' if '-' in numbers or ',' in numbers else ''} {numbers}"
    elif not covered and all(g in transcripts.split(";") for g in genes):
        said = ", no exon"
    return f"{','.join(genes)} {state}{said}"


def verdict_rows(held, groups=None, segments=None, names=None) -> list:
    """The changes inside genes that the normals of the panel show: a row for each verdict of the starting view."""
    cells = {n: held["column"](n) for n in ("region", "genes", "exons", "chrom", "start", "end", "direction", "tier", "view", "weak",
                                            "votes", "copies_read", "copies_expected", "no_reads", "junction_molecules", "junction_vote")}
    # what is known of the region in the normals, and of a place where a segment of the same kind lies over the change
    low, places = {}, []
    if segments is not None and "reads_low" in segments["names"]:
        low = dict(zip(segments["column"]("region"), segments["column"]("reads_low")))
    if segments is not None and "known_place" in segments["names"]:
        places = [(region, STATES.get(call), int(start), int(end), said) for region, call, start, end, said
                  in zip(*(segments["column"](n) for n in ("region", "call", "start", "end", "known_place"))) if said != NONE]

    def known(region, state, start, end):
        return next((said for of, kind, a, b, said in places if (of, kind) == (region, state)
                     and 2 * (min(b, end) - max(a, start)) >= min(b - a, end - start)), NONE)
    rows = []
    for r in range(held["rows"]):
        x = {n: c[r] for n, c in cells.items()}
        if x["view"] != "yes":
            continue
        size, state, genes = int(x["end"]) - int(x["start"]), x["direction"], x["genes"].split(";")
        exons = x["exons"]
        which = ", the whole gene" if exons == "all" else f", exon{'s' if '-' in exons else ''} {exons}"
        gene, reading = gene_groups.reading_of(groups, genes, state)
        joined = x["junction_vote"] == "yes"
        whom, by = named(names, WITH_NORMALS, x, x["region"], genes, dict(zip(genes, exons.split(";"))))
        rows.append(dict(
            change_id=f"{x['region']}:{x['start']}-{x['end']}:normals", hypothesis=EVERY,
            change=f"{','.join(genes)} {state}{which if len(genes) == 1 else ''}{', weak' if x['weak'] == 'yes' else ''}",
            state=state, size=size_text(size), size_bp=size, copies=NOT_ASSESSED if x["copies_read"] == "." else x["copies_read"],
            copies_expected=x["copies_expected"], major_minor=NOT_ASSESSED, cells=NOT_ASSESSED, cells_interval=NOT_ASSESSED,
            allele_share=NOT_ASSESSED, allele_sites=NOT_ASSESSED, junction="at both edges" if joined else NONE,
            junction_reads=NOT_APPLICABLE, junction_molecules=x["junction_molecules"] if joined else NONE,
            chrom=x["chrom"], start=x["start"], end=x["end"], found_in=IN_NORMALS, region=x["region"], gene=gene, genes=",".join(genes),
            reading=reading, exons=exons_said(x["genes"], exons), gene_exons=exons_of(gene, x["genes"], exons),
            known_place=known(x["region"], state, int(x["start"]), int(x["end"])),
            reads_low=low.get(x["region"], NONE), iscn_karyotype="not stated", iscn_sequence_based="not stated", place=0,
            named_genes=whom, named_by=by, read_against=AGAINST_NORMALS,
            normals_tier=f"{'weak, ' if x['weak'] == 'yes' else ''}tier {x['tier']}: {x['votes'].replace('+', ', ')}"
                         + ("" if x["no_reads"] == NONE else f"; {x['no_reads']}")))
    rows.sort(key=lambda x: (x["normals_tier"].startswith("weak"), x["junction"] == NONE))
    return rows


def gene_rows(held, groups=None, here=None, words=None, places=None, apart=False, names=None) -> list:
    """The segments of the default view; `apart`: those the normals do not show."""
    if held is None:
        return []
    cells = {n: held["column"](n) for n in (
        "region", "chrom", "start", "end", "call", "copy_number", "copies_expected", "exons", "junction_match",
        "junctions", "junction_reads", "junction_molecules", "default_view", "transcript_gene")}
    # what is known of the junction at both edges of a segment; a panel without that table has no such column
    # and of its region in the normals
    known, low = (held["column"](n) if n in held["names"] else [NONE] * held["rows"] for n in ("known_place", "reads_low"))
    shown = held["column"]("normals_view") if apart else None
    empty = held["column"]("no_reads") if "no_reads" in held["names"] else None      # a table of an earlier version has no such column
    rows = []
    for r in range(held["rows"]):
        if cells["default_view"][r] != "yes" or apart and shown[r] == "yes":
            continue
        size = int(cells["end"][r]) - int(cells["start"][r])
        exons = cells["exons"][r]
        state = STATES.get(cells["call"][r], "unchanged")
        junction = cells["junction_match"][r]
        copies, against = cells["copy_number"][r], cells["copies_expected"][r]
        if here is not None:    # the copies of the region under the hypothesis, times the level of the stretch
            whole, normal = here.get(cells["region"][r], (words["here_not_settled"], against))
            copies, against = region_copies.part_of(whole, copies, against, words), normal
        region, transcripts = cells["region"][r], cells["transcript_gene"][r]
        genes, beside = genes_at(region, cells["chrom"][r], int(cells["start"][r]), int(cells["end"][r]), transcripts, exons, places)
        gene, reading = gene_groups.reading_of(groups, sorted(genes or [], key=lambda g: exons_of(g, transcripts, exons) == NONE), state)
        source = dict({n: c[r] for n, c in cells.items()}, **({} if empty is None else {"no_reads": empty[r]}))
        whom, by = named(names, WITH_RUN_MATES, source, region, genes, dict(zip(transcripts.split(";"), exons.split(";"))))
        rows.append((JUNCTIONS.get(junction, 3), r, dict(
            change_id=f"{cells['region'][r]}:{cells['start'][r]}-{cells['end'][r]}", hypothesis=EVERY,
            change=named_by_place(region, state, genes, beside, transcripts, exons),
            state=state, size=size_text(size), size_bp=size, copies=copies,
            copies_expected=against, major_minor=NOT_ASSESSED, cells=NOT_ASSESSED,
            cells_interval=NOT_ASSESSED, allele_share=NOT_ASSESSED, allele_sites=NOT_ASSESSED,
            junction={"a junction at both edges": "at both edges", "a junction at one edge": "at one edge"}.get(junction, junction),
            junction_reads=cells["junction_reads"][r], junction_molecules=cells["junction_molecules"][r],
            chrom=cells["chrom"][r], start=cells["start"][r], end=cells["end"][r], found_in=IN_GENE,
            region=region, gene=NOT_ASSESSED if genes is None else gene, genes=NOT_ASSESSED if genes is None else ",".join(genes) or NONE,
            reading=reading, exons=exons_said(transcripts, exons), gene_exons=exons_of(gene, transcripts, exons), known_place=known[r], reads_low=low[r], iscn_karyotype="not stated", iscn_sequence_based="not stated", place=0,
            named_genes=whom, named_by=by)))
    rows.sort(key=lambda x: x[:2])
    for n, (_rank, _row, row) in enumerate(rows, 1):
        row["place"] = 1000 + n
    return [row for _rank, _row, row in rows]


def make(karyotypes, segments, groups=None, here=None, words=None, places=None, verdicts=None, named_rules=None):
    """(names, {name: [cells]}): the changes in the genome by hypothesis, then the
    segments inside genes, those with a junction at their edges first. `here` gives
    {region: (copies, copies expected)} under one hypothesis (region_copies.py); the
    copies of a segment are then those of its region times its level. `places` gives the
    place of each gene on the reference of the segments. `verdicts` is the table of the
    verdicts against the normals, where the case has one, and `named_rules` what read_names gives."""
    names = list(COLUMNS)
    try:
        if verdicts is None:
            rows = genome_rows(karyotypes) + gene_rows(segments, groups, here, words, places, names=named_rules)
        else:
            names += NORMALS_COLUMNS
            genome, alone = genome_rows(karyotypes), gene_rows(segments, groups, here, words, places, "normals_view" in (segments or {"names": ()})["names"])
            for of, against in ((genome, NOT_APPLICABLE), (alone, RUN_MATES_ONLY)):
                for row in of:
                    row.update(read_against=against, normals_tier=NOT_APPLICABLE if of is genome else NONE)
            first = verdict_rows(verdicts, groups, segments, named_rules)
            for n, row in enumerate(first + alone, 1):
                row["place"] = 1000 + n
            rows = genome + first + alone
    except (KeyError, TypeError, ValueError) as exc:
        raise ChangeError(f"a change cannot be read: {exc!r}") from exc
    twice = [r["change_id"] for r in rows if sum(1 for o in rows if o["change_id"] == r["change_id"]) > 1]
    for n, row in enumerate(rows):
        if row["change_id"] in twice:
            row["change_id"] += f":{row['chrom']}:{row['start']}"
    return names, {name: [str(row[name]) for row in rows] for name in names}
