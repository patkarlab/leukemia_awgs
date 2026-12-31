#!/usr/bin/env python3
"""
gene_findings.py

The findings the tab Genes sorts by gene: the rows of the starting view of the tables
named in assets/report_gene_findings.tsv, each with the entries of the panel it
belongs to. A row here is a row there: the tab shows its tick and its exclusion and
has none of its own.

A row belongs to an entry of the panel that one of its gene cells names. Where none of
its names is an entry, it belongs to the entries of the region of the panel its row
names (an alias of a gene). A row that belongs to no entry is kept, with the names it
states: the tab lists it under All and counts it as outside every group.

A table that follows the row chosen in another gives the rows of every row that can be
chosen; each names the one it is of. A row that belongs to every one of them is given
once for each where a cell it says follows the choice.

The table also gives the column panel_entries (rule entries_by of report_forms.tsv): the
entries of the panel a row of a table belongs to, for the filters above it.
"""

from __future__ import annotations

import re

import gene_groups
import report_config
import risk_group
import table_view

FILE = "report_gene_findings.tsv"
COLUMNS = ["order", "kind", "table", "condition", "left_out", "genes", "region", "change", "detail", "value", "support",
           "callers", "reading"]
CELLS = ("change", "detail", "value", "support", "callers", "reading")
NONE = "none"
ENTRIES_COLUMN, ENTRIES_JOIN, NO_ENTRY = "panel_entries", ";", "none"
PIECE = re.compile(r"\{([^{}]+)\}")
SEQUENCE = re.compile(r"^[^\s:]+:(?=[cgnp]\.)")
BETWEEN = re.compile(r"\s*(?:[,;/|]|::)\s*")


class FindingError(Exception):
    pass


def read(cfg):
    """The rows of the asset table in their order, or None where the folder of
    assets has none."""
    path = cfg.assets / FILE
    if not path.is_file():
        return None
    cfg.files["gene_findings"] = path
    rows = []
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{FILE}, {row['table']}"
        if row["table"] not in cfg.columns:
            raise FindingError(f"{where}: no table of report_tables.tsv")
        rows.append(dict(
            order=report_config.whole(row["order"], where), kind=row["kind"], table=row["table"],
            condition={} if row["condition"].strip() == NONE else report_config.parse_filter(row["condition"], where),
            left_out=None if row["left_out"].strip() == NONE else row["left_out"],
            genes=[c.strip() for c in row["genes"].split("|")], region=None if row["region"].strip() == NONE else row["region"].strip(),
            cells={c: row[c].strip() for c in CELLS}))
        if bool(rows[-1]["condition"]) != bool(rows[-1]["left_out"]):
            raise FindingError(f"{where}: a condition and the words for what it leaves out stand together")
    rows.sort(key=lambda r: r["order"])
    if len({r["table"] for r in rows}) != len(rows):
        raise FindingError(f"{FILE}: a table is listed twice")
    return rows


def columns_of(row):
    """Every column a row of the asset table reads."""
    named = list(row["genes"]) + list(row["condition"]) + ([row["region"]] if row["region"] else [])
    for text in row["cells"].values():
        for piece in PIECE.findall(text):
            named += re.split(r"[|+]", piece)
    return list(dict.fromkeys(n.strip() for n in named))


def parts_said(cell, words):
    """A cell without the parts that state nothing. A cell can hold one part for each
    junction, joined by a semicolon; of a cell without one, the cell is the part."""
    parts = [p.strip() for p in cell.split(";")]
    kept = [p for p in parts if p and p not in words and p.split(":", 1)[0].strip() not in words]
    return cell.strip() if len(kept) == len(parts) else "; ".join(kept)


def states(cell, words):
    """Whether a cell states something: it is no word for a missing value, does not
    start with one ("not assessed: why"), and is not made of such parts alone."""
    return bool(parts_said(cell, words))


def fill(template, cell, words):
    """The words of one cell of a row; empty where nothing is stated. Parts that read
    the same stand once. A part that starts with - stands on a line of its own."""
    if template == NONE:
        return ""
    out = []
    for part in template.split(" ; "):
        found = []

        def one(match):
            text = match.group(1)
            if "+" in text:
                numbers = [table_view.to_number(cell(n.strip())) for n in text.split("+")]
                value = "" if None in numbers else f"{sum(numbers):g}"
            else:
                value = next((v for v in (parts_said(cell(n.strip()), words) for n in text.split("|")) if v), "")
            found.append(bool(value))
            return SEQUENCE.sub("", value)
        below = part.startswith("-")
        text = PIECE.sub(one, part[1:] if below else part).strip()
        if (not found or all(found)) and text not in [o[0] for o in out]:
            out.append((text, below))
    return "".join(("" if not n else "\n" if below else ", ") + text for n, (text, below) in enumerate(out))


def entries_for(groups, regions, names, region):
    """The entries of the panel a row belongs to: those it names, else those of its
    region of the panel."""
    known = groups["genes"]
    named = [n for n in dict.fromkeys(names) if n in known]
    if named or not region:
        return named
    if region in known:
        return [region]
    return [n for n in gene_groups.entries_of([region]) if n in known] if region in regions else []


def names_in(cells, words):
    return [n for cell in cells if states(cell, words) for n in BETWEEN.split(cell.strip()) if n]


def make(rows, groups, regions, held, entries, forms, words):
    """The entry of the manifest: {kinds, rows, left_out}. `held` are the tables the
    report holds, `entries` their entries of the manifest, `forms` gives the form of a
    table, `regions` the names of the regions of the panel."""
    if rows is None or groups is None:
        return None
    kinds, out, left = [], [], []
    regions, words = set(regions), set(words)
    for row in rows:
        if row["kind"] not in kinds:
            kinds.append(row["kind"])
        entry, table = entries.get(row["table"]), held.get(row["table"])
        if table is None or entry is None or entry.get("status") != "built":
            continue
        absent = [c for c in columns_of(row) if c not in table["names"]]
        if absent and table["rows"]:
            raise FindingError(f"{FILE}, {row['table']}: no column {', '.join(absent)} in the table")
        if not table["rows"]:
            continue
        columns, following = {}, table.get("following")

        def column(name, key=None):
            if key is not None and name in following["columns"]:
                return following["cells"][key][name]
            if name not in columns:
                columns[name] = table["column"](name)
            return columns[name]
        follows = forms(row["table"]).get("follows")
        moves = bool(following) and any(c in following["columns"] for c in columns_of(row))
        needed = set(entry["default_filters"]) | {s["column"] for s in entry["default_sort"]}
        shown = table_view.evaluate({n: column(n) for n in needed}, {"filters": entry["default_filters"], "sort": entry["default_sort"]},
                                    words) if needed else range(table["rows"])
        meets = set(table_view.evaluate({n: column(n) for n in row["condition"]}, {"filters": row["condition"], "sort": []}, words)) \
            if row["condition"] else None
        for r in shown:
            of = column(follows["column"])[r] if follows else None
            if meets is not None and r not in meets:
                left.append([row["table"], of])
                continue

            keys = [None] if not moves else [of] if of in following["cells"] else list(following["cells"])
            for chosen in keys:
                def cell(name, r=r, chosen=chosen):
                    return column(name, chosen)[r]
                named = names_in([cell(c) for c in row["genes"]], words)
                region = cell(row["region"]) if row["region"] else ""
                here = entries_for(groups, regions, named, region)
                filled = {c: fill(t, cell, words) for c, t in row["cells"].items()}
                if risk_group.COLUMN in table["names"] and cell(risk_group.COLUMN) != NONE:      # beside the tier
                    filled["reading"] = "\n".join(x for x in (filled["reading"], cell(risk_group.COLUMN)) if x)
                out.append(dict(filled,
                                kind=kinds.index(row["kind"]), table=row["table"], key="|".join(cell(k) for k in entry["key"]),
                                of=of if chosen is None else chosen, genes=here,
                                named=[n for n in dict.fromkeys(named) if n not in here] if not here else []))
    counted = {}
    for table, of in left:
        counted[(table, of)] = counted.get((table, of), 0) + 1
    said = {r["table"]: r["left_out"] for r in rows}
    return {"kinds": kinds, "rows": out,
            "left_out": [{"table": t, "of": of, "n": n, "words": said[t]} for (t, of), n in counted.items()]}


def entry_cells(groups, regions, rule, table, words):
    """The cells of the column panel_entries: the entries of the panel each row belongs
    to."""
    words, regions = set(words), set(regions)
    genes = [table.column(c) for c in rule["genes"]]
    region = table.column(rule["region"]) if rule["region"] else None
    out = []
    for r in range(table.rows):
        here = entries_for(groups, regions, names_in([c[r] for c in genes], words), region[r] if region else "") if groups else []
        out.append(ENTRIES_JOIN.join(here) if here else NO_ENTRY)
    return out
