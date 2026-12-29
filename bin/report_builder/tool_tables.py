#!/usr/bin/env python3
"""
tool_tables.py

What the report shows of the rows the methylation tool wrote, and the table of its
marrow panel.

  assets/report_tool_rows.tsv      rows and columns of the tool's tables that are not shown
  assets/report_tool_marrow.tsv    the lines of the marrow panel
  assets/report_tool_lineages.tsv  what stands first, and what is said, by lineage
  assets/report_tool_maps.tsv      the maps the marrow panel can bring

The tool's file of figures is read by tool_pictures.read_figures; the builder and the
check of the report both come here with it, so a row that is left out is left out in
both for the same reason, and the check looks at what is shown once more by itself.
"""

from __future__ import annotations

from pathlib import Path

import column_store
import report_config
import signature_rows

ROWS_FILE, MARROW_FILE = "report_tool_rows.tsv", "report_tool_marrow.tsv"
LINEAGE_FILE, MAPS_FILE = "report_tool_lineages.tsv", "report_tool_maps.tsv"
COLUMNS = {
    ROWS_FILE: ["table", "column", "rule", "values", "about"],
    MARROW_FILE: ["line", "order", "label", "part_of", "lineages", "not_from", "word", "about"],
    LINEAGE_FILE: ["lineage", "tube", "note", "about"],
    MAPS_FILE: ["map", "part", "key", "at", "from", "to", "spread", "label", "colour", "about"]}
RULES = ("not", "listed")
COLUMN_RULES = ("never", "assessed")
MAP_PARTS = ("axis_x", "axis_y", "group", "strip", "rule")
MAP_RULES = ("not_drawn_below", "open_below")
NONE, ALL = "none", "all"
LABEL = "label"                                 # the column that `listed` adds
SHARES = ("share", "lower_95", "upper_95")
MARROW_COLUMNS = ["line", "part_of", *SHARES, "word", "informative_reads"]
OK, FEW, OTHER_BUILD = "ok", "too_few_reads", "not_grch37"
ASSESSED, NOT_ASSESSED = "assessed", "not assessed"         # the state of a comparison, and what an empty cell of it reads


class ToolTableError(report_config.ConfigError):
    pass


# -------------------------------------------------------------------- the tables

def number(text, where):
    try:
        return float(text)
    except ValueError as exc:
        raise ToolTableError(f"{where}: {text!r} is no number") from exc


def read_maps(assets) -> dict:
    """{map: {x, y, groups, strip, rule}} of report_tool_maps.tsv."""
    maps = {}
    for row in report_config.read_asset(Path(assets) / MAPS_FILE, COLUMNS[MAPS_FILE]):
        where = f"{MAPS_FILE}, {row['map']}, {row['part']}"
        if row["part"] not in MAP_PARTS or row["part"] == "rule" and row["key"] not in MAP_RULES:
            raise ToolTableError(f"{where}: part is one of {', '.join(MAP_PARTS)}, and a rule one of {', '.join(MAP_RULES)}")
        one = maps.setdefault(row["map"], {"groups": [], "strip": {}, "rule": None})
        if row["part"] in ("axis_x", "axis_y"):
            one[row["part"][-1]] = {"key": row["key"], "at": report_config.whole(row["at"], where) - 1, "label": row["label"],
                                    "ends": [number(row["from"], where), number(row["to"], where)], "spread": None if row["spread"] == NONE else row["spread"]}
        elif row["part"] == "group":
            one["groups"].append({"key": row["key"], "at": report_config.whole(row["at"], where) - 1, "label": row["label"], "colour": row["colour"], "about": row["about"]})
        elif row["part"] == "strip":
            one["strip"][row["key"]] = [number(row["from"], where), number(row["to"], where)]
            one["strip"].update(label=row["label"], colour=row["colour"])
        elif one["rule"]:
            raise ToolTableError(f"{where}: a map has one rule")
        else:
            one["rule"] = {"key": row["key"], "from": number(row["from"], where)}
    for name, one in maps.items():
        if not one.get("x") or not one.get("y") or not one["groups"] or not one["rule"]:
            raise ToolTableError(f"{MAPS_FILE}, {name}: a map has two axes, its groups and a rule")
    return maps


def read(assets):
    """{rows, columns, marrow, lineages, maps}, or None where the folder of assets has none of
    the tables. {file: path} of them stands under `files`."""
    paths = {name: Path(assets) / name for name in COLUMNS}
    if not any(p.is_file() for p in paths.values()):
        return None
    rows, columns = {}, {}
    for row in report_config.read_asset(paths[ROWS_FILE], COLUMNS[ROWS_FILE]):
        if row["rule"] in COLUMN_RULES:
            own = columns.setdefault(row["table"], {})
            if row["rule"] in own or (row["column"] == NONE) != (row["rule"] == "never"):
                raise ToolTableError(f"{ROWS_FILE}, {row['table']}: the rule {row['rule']} stands once for a table, and its column is "
                                     f"{'none' if row['rule'] == 'never' else 'the part of the file of figures that has the state'}")
            own[row["rule"]] = {"of": row["column"], "names": row["values"].split("|")}
            continue
        if row["rule"] not in RULES or row["table"] in rows:
            raise ToolTableError(f"{ROWS_FILE}, {row['table']}: one row for a table, and rule is one of {', '.join(RULES + COLUMN_RULES)}")
        rows[row["table"]] = {"column": row["column"], "rule": row["rule"],
                              "values": row["values"].split("|") if row["rule"] == "not" else row["values"]}
    lines = []
    for row in report_config.read_asset(paths[MARROW_FILE], COLUMNS[MARROW_FILE]):
        lines.append(dict(row, order=report_config.whole(row["order"], f"{MARROW_FILE}, {row['line']}"),
                          part_of=None if row["part_of"] == NONE else row["part_of"], word=None if row["word"] == NONE else row["word"],
                          lineages=None if row["lineages"] == ALL else row["lineages"].split("|")))
    lines.sort(key=lambda x: x["order"])
    names = [x["line"] for x in lines]
    if len(set(names)) != len(names) or any(x["part_of"] and x["part_of"] not in names[:n] for n, x in enumerate(lines)):
        raise ToolTableError(f"{MARROW_FILE}: a line is named once, and a part stands after the line it is a part of")
    lineages = {row["lineage"]: {"tube": row["tube"], "note": row["note"]}
                for row in report_config.read_asset(paths[LINEAGE_FILE], COLUMNS[LINEAGE_FILE])}
    return {"rows": rows, "columns": columns, "marrow": lines, "lineages": lineages, "maps": read_maps(assets), "files": paths}


def hidden(held) -> set:
    """The names that are shown nowhere."""
    return {value for rule in (held or {"rows": {}})["rows"].values() if rule["rule"] == "not" for value in rule["values"]}


# -------------------------------------------------------- the rows that are shown

def columns_left(held, tid, figures) -> list:
    """The columns of a table of the tool that are not shown for a case: those the report never
    shows, and those of a comparison the tool did not make for it."""
    rules = (held or {"columns": {}})["columns"].get(tid) or {}
    out = list(rules["never"]["names"]) if "never" in rules else []
    if "assessed" in rules and state_in(figures, rules["assessed"]["of"]) != ASSESSED:
        out += rules["assessed"]["names"]
    return out


def state_in(figures, part):
    return ((figures or {}).get(part) or {}).get("status")


def shown_columns(held, tid, table, figures):
    """(the table without the columns that are not shown, which those are). Where the tool made a
    comparison, an empty cell of it reads `not assessed`: a gene it could not judge is not a normal one."""
    rules = (held or {"columns": {}})["columns"].get(tid) or {}
    if not rules:
        return table, []
    compared = rules["assessed"] if "assessed" in rules else {"names": [], "of": NONE}
    lacking = [n for n in compared["names"] if n not in table.names]
    if lacking and state_in(figures, compared["of"]):
        raise ToolTableError(f"table {tid}: the tool gives {compared['of']}, and its table has no column {', '.join(lacking)}")
    away = set(columns_left(held, tid, figures))
    names = [n for n in table.names if n not in away]
    columns = {n: [c or NOT_ASSESSED for c in table.column(n)] if n in compared["names"] else table.column(n) for n in names}
    return column_store.table_of(names, columns, table.rows), [n for n in table.names if n in away]


def needs_figures(held, tid) -> bool:
    return bool(held) and held["rows"].get(tid, {}).get("rule") == "listed"


def labels_of(held, tid, figures) -> dict:
    """{key: label} of the list a table is held to."""
    part = held["rows"][tid]["values"]
    listed = (figures.get(part) or {}).get("all_rows")
    if not listed:
        raise ToolTableError(f"the file of figures of the tool has no list {part}.all_rows: the rows of {tid} that it shows are not known")
    return {str(item["key"]): str(item["label"]) for item in listed}


def shown(held, tid, table, figures):
    """(the table as the report shows it, how many rows were left out). A table without
    a rule comes back as it is."""
    rule = (held or {"rows": {}})["rows"].get(tid)
    if rule is None:
        return table, 0
    if rule["column"] not in table.names:
        raise ToolTableError(f"table {tid}: no column {rule['column']} ({ROWS_FILE})")
    cells = table.column(rule["column"])
    if rule["rule"] == "not":
        names = set(rule["values"])
        keep = [r for r, cell in enumerate(cells) if cell not in names]
        extra = None
    else:
        labels = labels_of(held, tid, figures)
        keep = [r for r, cell in enumerate(cells) if cell in labels]
        extra = [labels[cells[r]] for r in keep]
    columns = {name: [table.column(name)[r] for r in keep] for name in table.names}
    names = list(table.names)
    if extra is not None:
        names.insert(names.index(rule["column"]) + 1, LABEL)
        columns[LABEL] = extra
    return column_store.table_of(names, columns, len(keep)), len(cells) - len(keep)


def said_of_reference(part, words) -> str:
    """What the values of a comparison were compared with, or that the tool makes none here."""
    if part["status"] != ASSESSED:
        return words["tool_not_assessable"]
    return words["tool_reference"].replace("{n}", f"{part['cases']:,}").replace("{lineage}", part["lineage"]).replace("{level}", str(part["at"]))


def notes(held, figures, words) -> dict:
    """{table: what stands over it}: of a table with a comparison of the tool what that rests on,
    of a table held to a list of the tool which of its rows were read from all reads."""
    held, out = held or {"columns": {}, "rows": {}}, {}
    for tid, rules in held["columns"].items():
        part = (figures or {}).get(rules["assessed"]["of"]) if "assessed" in rules else None
        if part:
            out[tid] = said_of_reference(part, words)
    for tid, rule in held["rows"].items():
        listed = ((figures or {}).get(rule["values"]) or {}).get("rows") if rule["rule"] == "listed" else None
        names = [str(item["label"]) for item in listed or [] if item.get("alignment_source") == signature_rows.ALL_READS]
        if names:
            out[tid] = f"{', '.join(names)}: {words['sig_all_reads']}"
    return out


# --------------------------------------------------------------- the marrow panel

def lines_of(held, panel) -> list:
    """The lines of the panel that are shown for its lineage, in order: [{line, label,
    part_of, share, lower_95, upper_95, word, reads}]. A share is the tool's, in whole
    per cent as its page rounds it; None where the tool gives none."""
    out = []
    for line in held["marrow"]:
        own = panel["lines"].get(line["line"])
        if own is None or line["lineages"] and panel["gate_lineage"] not in line["lineages"] or line["not_from"] == panel["table_kind"]:
            continue
        word = own.get("word") if line["word"] == "own" else panel["words"].get(line["word"]) if line["word"] else None
        out.append({"line": line["line"], "label": line["label"], "part_of": line["part_of"], **{k: own[k] for k in SHARES}, "word": word,
                    "few": own.get("few", False), "reads": own.get("reads", panel["informative_reads"])})
    return out


def state_of(panel, words):
    """Why the panel gives no share, in words, or None where it gives them."""
    if panel is None:
        return words["tool_marrow_absent"]
    if panel["status"] == FEW:
        return words["tool_marrow_few"].replace("{n}", f"{panel['informative_reads']:,}")
    return words["tool_marrow_build"] if panel["status"] == OTHER_BUILD else None


def marrow_table(held, figures, words):
    """(names, {name: [cells]}) of the table of the marrow panel. Without shares it has
    one row, which says why."""
    panel = figures.get("marrowPanel")
    said = state_of(panel, words)
    if said:
        rows = [[NONE, NONE, "", "", "", said, str(panel["informative_reads"]) if panel and panel["status"] == FEW else ""]]
    else:
        lines = lines_of(held, panel)
        label = {x["line"]: x["label"] for x in lines}
        rows = [[x["label"], label.get(x["part_of"], NONE), *("" if x[k] is None else str(x[k]) for k in SHARES),
                 words["tool_marrow_line_few"] if x["few"] else x["word"] or "", str(x["reads"])] for x in lines]
    return list(MARROW_COLUMNS), {name: [row[n] for row in rows] for n, name in enumerate(MARROW_COLUMNS)}
