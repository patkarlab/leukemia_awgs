#!/usr/bin/env python3
"""
gene_groups.py

The virtual panels of the entries of a panel and what each is on it for, and the
genes whose change of copy number the report highlights.

  panel_virtual_panels.tsv      one row for each entry of the panel: its virtual
                                panels and its uses
  report_gene_groups.tsv        one row for each entry of the panel: which change of
                                its copies is highlighted; a further column
                                loss_words, where the table has it, gives the heading
                                of a loss that is not that of a tumour suppressor
  report_gene_group_notes.tsv   the virtual panels and the uses: their order and words
  report_therapy_markers.tsv    what is known of the genes of a virtual panel

A report is not built when an entry of the panel has no row, or a row no entry: the
entries are the names of the panel's interval file on T2T-CHM13, the names of a
region of several entries apart (A,B).

The table of the drivers (rule drivers_of SEGMENTS|CHANGES of report_forms.tsv)
------------------------------------------------------------------------------
One row for each gene marked loss or gain whose region lies in a segment that has
fewer or more copies than expected, for every hypothesis of the copy number fit.
What is expected is the segment's own column copies_expected: it follows the sex and
the ploidy of the hypothesis, so the one X of a man is no loss and a hypothesis near
three copies has three as its baseline. A change inside a gene is no row here: it
is a row of the table of the changes, which carries the same reading (change_table).
The genes furthest from what is expected come first, then those in the smallest
change.
"""

from __future__ import annotations

import report_config
import table_view

FILES = {"groups": "report_gene_groups.tsv", "panels": "panel_virtual_panels.tsv", "notes": "report_gene_group_notes.tsv", "markers": "report_therapy_markers.tsv"}
COLUMNS = ["gene", "highlight", "highlight_basis"]
LOSS_WORDS = "loss_words"    # an optional column; none: the usual words
PANEL_COLUMNS = ["gene", "virtual_panels", "used_for"]
NOTE_COLUMNS = ["list", "group", "order", "note"]
LISTS = ("panel", "use")
MARKER_COLUMNS = ["group", "gene", "therapy", "direction", "lesion"]
STATES = ("loss", "gain")
READING = {"loss": "Tumour suppressor gene loss", "gain": "Oncogene gain"}
NONE = "none"
DRIVER_COLUMNS = ["driver_id", "hypothesis", "gene", "reading", "state", "copies", "copies_expected", "minor_copies", "change",
                  "band", "chrom", "start", "end", "region", "highlight_basis", "place"]


class GroupError(Exception):
    pass


def read(cfg):
    """{groups: [{name, note}], uses: [{name, note}], genes: {gene: {groups, uses,
    highlight, basis}}, markers: [...]}, or None where the folder of assets has no such table."""
    paths = {name: cfg.assets / file for name, file in FILES.items()}
    if not paths["groups"].is_file():
        return None
    for name, path in paths.items():
        if not path.is_file():
            raise GroupError(f"{FILES['groups']} and no {path.name}")
        cfg.files["gene_" + name] = path
    notes = sorted(report_config.read_asset(paths["notes"], NOTE_COLUMNS),
                   key=lambda r: report_config.whole(r["order"], f"{FILES['notes']}, {r['group']}"))
    if [r for r in notes if r["list"] not in LISTS]:
        raise GroupError(f"{FILES['notes']}: list is {' or '.join(LISTS)}")
    groups, uses = ([{"name": r["group"], "note": r["note"]} for r in notes if r["list"] == which] for which in LISTS)
    names, used = [g["name"] for g in groups], [u["name"] for u in uses]
    if len(set(names)) != len(names) or len(set(used)) != len(used):
        raise GroupError(f"{FILES['notes']}: a group is listed twice")
    belongs = {}
    for row in report_config.read_asset(paths["panels"], PANEL_COLUMNS):
        where = f"{FILES['panels']}, {row['gene']}"
        held, use = ([t.strip() for t in row[c].split("|")] for c in PANEL_COLUMNS[1:])
        if row["gene"] in belongs:
            raise GroupError(f"{where}: listed twice")
        if [g for g in held if g not in names] or [u for u in use if u not in used]:
            raise GroupError(f"{where}: the virtual panels and the uses are rows of {FILES['notes']}")
        belongs[row["gene"]] = {"groups": sorted(names.index(g) for g in held), "uses": sorted(used.index(u) for u in use)}
    genes = {}
    for row in report_config.read_asset(paths["groups"], COLUMNS):
        where = f"{FILES['groups']}, {row['gene']}"
        marks = [] if row["highlight"].strip() == NONE else [m.strip() for m in row["highlight"].split("|")]
        if row["gene"] in genes:
            raise GroupError(f"{where}: listed twice")
        if [m for m in marks if m not in STATES]:
            raise GroupError(f"{where}: highlight is loss, gain, loss|gain or none")
        if row["gene"] not in belongs:
            raise GroupError(f"{where}: no row of {FILES['panels']}")
        said = (row.get(LOSS_WORDS) or NONE).strip()
        if said != NONE and "loss" not in marks:
            raise GroupError(f"{where}: {LOSS_WORDS} and no loss that is highlighted")
        genes[row["gene"]] = dict(belongs.pop(row["gene"]), highlight=marks, basis=row["highlight_basis"], loss_words=said)
    if belongs:
        raise GroupError(f"{FILES['panels']}, {sorted(belongs)[0]}: no row of {FILES['groups']}")
    markers = []
    for row in report_config.read_asset(paths["markers"], MARKER_COLUMNS):
        if row["gene"] not in genes or row["group"] not in names:
            raise GroupError(f"{FILES['markers']}, {row['gene']}: a gene of {FILES['groups']}, and a virtual panel of {FILES['notes']}")
        markers.append(row)
    return {"groups": groups, "uses": uses, "genes": genes, "markers": markers}


def entries_of(names) -> list:
    """The entries of a panel by the names of its regions, each once."""
    return list(dict.fromkeys(t.strip() for name in names for t in name.split(",") if t.strip()))


def check_panel(held, names):
    """Every entry of the panel has a row, and every row an entry."""
    there = set(entries_of(names))
    without_row, without_entry = sorted(there - set(held["genes"])), sorted(set(held["genes"]) - there)
    if without_row or without_entry:
        raise GroupError("; ".join(
            f"{FILES['groups']}: {len(listed)} {words}: {', '.join(listed[:8])}{' and more' if len(listed) > 8 else ''}"
            for listed, words in ((without_row, "entries of the panel without a row"), (without_entry, "rows without an entry of the panel")) if listed))


def words_of(row, state):
    """The heading a highlighted change of a gene stands under."""
    said = row.get(LOSS_WORDS, NONE)
    return said if state == "loss" and said != NONE else READING[state]


def reading_of(held, genes, state):
    """The one of `genes` a change is read for, and its reading ("none" where none of
    them is marked for it): the first that is marked for the change, else the first."""
    for name in genes:
        if held and state in (held["genes"].get(name) or {}).get("highlight", []):
            return name, words_of(held["genes"][name], state)
    return (genes[0] if genes else NONE), NONE


def drivers(held, regions, bands, segments, changes, here=None):
    """(names, {name: [cells]}) of the table of the drivers. `regions` is
    {region: [[chrom, start, end], ...]} on the reference of the segments.
    `here(hypothesis, region)` gives the copies of the region the report says
    everywhere (region_copies.py), None where it says none."""
    rows = []
    column = {n: segments["column"](n) for n in ("source_label", "chrom", "start", "end", "total_copies", "minor_copies",
                                                 "copies_expected", "state_against_expected")}
    by_chrom = {}
    for r in range(segments["rows"]):
        by_chrom.setdefault(column["chrom"][r], []).append((int(column["start"][r]), int(column["end"][r]), r))
    named = {}
    if changes is not None:
        cells = {n: changes["column"](n) for n in ("hypothesis", "chrom", "start", "end", "change", "region")}
        for r in range(changes["rows"]):
            if cells["region"][r] == "not applicable":
                named.setdefault((cells["hypothesis"][r], cells["chrom"][r]), []).append(
                    (int(cells["start"][r]), int(cells["end"][r]), cells["change"][r]))
    band_of = {c["name"]: c["bands"] for c in bands}
    for region, places in regions.items():
        chrom, start, end = places[0]
        middle = (start + end) // 2
        band = next((b[2] for b in band_of.get(chrom, []) if b[0] <= middle < b[1]), "")
        for gene in entries_of([region]):
            marks = (held["genes"].get(gene) or {}).get("highlight", [])
            for a, b, r in by_chrom.get(chrom, []) if marks else []:
                state = column["state_against_expected"][r]
                if not a <= middle < b or state not in marks:
                    continue
                hypothesis = column["source_label"][r]
                change = min((c for c in named.get((hypothesis, chrom), []) if c[0] <= middle < c[1]), key=lambda c: c[1] - c[0], default=None)
                said = (here(hypothesis, region) if here else None) or column["total_copies"][r]
                copies, against = table_view.to_number(said), table_view.to_number(column["copies_expected"][r])
                apart = abs((table_view.to_number(column["total_copies"][r]) if copies is None else copies or 0) - (against or 0))
                size = change[1] - change[0] if change else b - a
                rows.append(((table_view.to_number(hypothesis) or 0, hypothesis), 0 if copies == 0 else 1, -apart, size, len(rows), dict(
                    driver_id=f"{hypothesis}:{gene}", hypothesis=hypothesis, gene=gene, reading=words_of(held["genes"][gene], state), state=state,
                    copies=said, copies_expected=column["copies_expected"][r], minor_copies=column["minor_copies"][r],
                    change=change[2] if change else "not named", band=(chrom[3:] if chrom.startswith("chr") else chrom) + band, chrom=chrom, start=start,
                    end=end, region=region, highlight_basis=held["genes"][gene]["basis"])))
    rows.sort(key=lambda x: x[:5])
    for n, row in enumerate(rows, 1):
        row[5]["place"] = n
    seen = {}
    for row in rows:            # a gene on two regions of the panel has a row for each
        seen.setdefault(row[5]["driver_id"], []).append(row[5])
    for twice in (v for v in seen.values() if len(v) > 1):
        for row in twice:
            row["driver_id"] += f":{row['region']}"
    return list(DRIVER_COLUMNS), {n: [str(row[5][n]) for row in rows] for n in DRIVER_COLUMNS}


def manifest_entry(held, regions):
    """What the page needs of the groups: the groups, each entry of the panel with its
    region, its virtual panels, its uses and its marks, and the markers."""
    where = {}
    for region in regions:
        for gene in entries_of([region]):
            where.setdefault(gene, []).append(region)
    return {"groups": held["groups"], "uses": held["uses"], "markers": held["markers"], "genes": [
        {"gene": gene, "regions": where.get(gene, []), "groups": row["groups"], "uses": row["uses"], "highlight": row["highlight"], "basis": row["basis"]}
        for gene, row in held["genes"].items()]}
