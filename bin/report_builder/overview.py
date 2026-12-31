#!/usr/bin/env python3
"""
overview.py

The blocks of figures of the report, from assets/report_tab_blocks.tsv: what
stands in which part of a tab is report_tab_parts.tsv.

Every figure in them is read from a table of the report, by the rules written
here, and links to the tab that holds the table. Nothing is worked out that
the tables do not say, so a block states nothing its table does not show.
The check of a built report works every figure out again from the tables as
the page holds them (check_report.py).

A row of the asset table is one item of a block:

  block, block_order, block_title   the block and its place
  shape     cards   one card per item: the label, the value, a small line
            lines   one line per item, the label before the value
            line    the items side by side on one line, each with its label
            facts   values without labels, beside the name of the case
            rows    the rows of a table, as a small table; the block has one
                    item, whose value says which rows and which columns
            tabs    one row per tab of the report: the rows its tables start
                    on, the rows they hold, the rows included; one item,
                    whose value names the tabs that are left out, or none
  width     how many of the 12 columns of the screen the block takes
  item, order, label
  value     what the item states:
              cell TABLE.COLUMN [where CONDITION]   the cell of the rows that
                    meet the condition; several rows: each value once
              count TABLE [where CONDITION]         how many rows meet it
              chosen TABLE.COLUMN   the cell of the row the reader chose in
                    TABLE; it follows the choice
              pairs TABLE COLUMN|COLUMN [where CONDITION]   the cells of
                    these columns of the rows that meet it, side by side,
                    each once
              stated NAME           what the run states (--state)
              "WORDS" and one of these    the words stand before the value; both
                    are left out where the value is not applicable
              report NAME           of the report itself: build, builder,
                    panel, igv.js
              rows: TABLE [where CONDITION] show COLUMN|COLUMN
            A CONDITION is one of default_filter of report_tables.tsv.
  under     a second value, as the small line of a card or after a line; or
            none
  look      how the value is drawn: plain, or `STYLE unless VALUE`, a style
            of report_value_styles.tsv when the value is not that one
  tab       the tab the item links to; for the shapes rows and tabs too
  about     what the item is; shown when the pointer rests on it

An item whose table is not in the report reads "not run".

A block of the shape rows is left out of the page while no row meets it.

What every final report of a case states beside the included rows is worked
out by the same rules, from assets/report_final.tsv (read_final, build_final).
"""

from __future__ import annotations

import re

import final_sheet
import report_config
import table_view

NONE = "none"
NOT_RUN = "not run"
NOT_APPLICABLE = "not applicable"
NOT_STATED = "not stated"
TAB_FILE = "report_tab_blocks.tsv"
COLUMNS = ["block", "block_order", "block_title", "shape", "width", "item", "order", "label",
           "value", "under", "look", "tab", "about"]
SHAPES = ("cards", "lines", "line", "facts", "rows", "tabs")
CELL = re.compile(r"^(cell|chosen) ([a-z][a-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)(?: where (.+))?$")
PAIRS = re.compile(r"^pairs ([a-z][a-z0-9_]*) ([A-Za-z0-9_]+(?:\|[A-Za-z0-9_]+)*)(?: where (.+))?$")
COUNT = re.compile(r"^count ([a-z][a-z0-9_]*)(?: where (.+))?$")
WORD = re.compile(r"^(stated|report) ([a-z][a-z0-9_.]*)$")
ROWS = re.compile(r"^([a-z][a-z0-9_]*)(?: where (.+?))? show ([A-Za-z0-9_|]+)$")
LOOK = re.compile(r"^([a-z]+) unless (.+)$")
WORDS = re.compile(r'^"([^"]+)" (.+)$')
FIXED = re.compile(r'^fixed "([^"]+)"$')
REPORT_VALUES = ("build", "builder", "case", "panel", "igv.js")


class OverviewError(Exception):
    pass


def parse_value(text, tables, where) -> dict:
    """A value cell, read: {kind, table, column, filters, name}."""
    text = text.strip()
    fixed = FIXED.match(text)
    if fixed:
        return {"kind": "fixed", "text": fixed.group(1), "table": None}
    before = WORDS.match(text)
    if before:
        return dict(parse_value(before.group(2), tables, where), words=before.group(1))
    found = CELL.match(text)
    if found:
        kind, table, column, condition = found.groups()
        if kind == "chosen" and condition:
            raise OverviewError(f"{where}: chosen takes no condition")
        out = {"kind": kind, "table": table, "column": column,
               "filters": report_config.parse_filter(condition, where) if condition else {}}
    elif COUNT.match(text):
        table, condition = COUNT.match(text).groups()
        out = {"kind": "count", "table": table, "column": None,
               "filters": report_config.parse_filter(condition, where) if condition else {}}
    elif PAIRS.match(text):
        table, columns, condition = PAIRS.match(text).groups()
        out = {"kind": "pairs", "table": table, "columns": columns.split("|"),
               "filters": report_config.parse_filter(condition, where) if condition else {}}
    elif WORD.match(text):
        kind, name = WORD.match(text).groups()
        if kind == "report" and name not in REPORT_VALUES:
            raise OverviewError(f"{where}: report {name}: one of {', '.join(REPORT_VALUES)}")
        return {"kind": kind, "name": name, "table": None}
    else:
        raise OverviewError(f"{where}: a value is not read: {text!r}")
    if out["table"] not in tables:
        raise OverviewError(f"{where}: no table {out['table']} in report_tables.tsv")
    return out


def read(assets, cfg, file=TAB_FILE):
    """The blocks of the asset table, or None where the folder has none."""
    path = assets / file
    if not path.is_file():
        return None
    tables = {t["id"]: t for t in cfg.tables}
    tabs = [t["id"] for t in cfg.tabs]
    blocks = {}
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{file}, {row['block']}.{row['item']}"
        if row["shape"] not in SHAPES:
            raise OverviewError(f"{where}: shape is one of {', '.join(SHAPES)}")
        width = report_config.whole(row["width"], f"{where}, width")
        block = blocks.setdefault(row["block"], {
            "id": row["block"], "order": report_config.whole(row["block_order"], f"{where}, block_order"),
            "title": row["block_title"], "shape": row["shape"], "width": width, "items": []})
        if (block["title"], block["shape"], block["width"]) != (row["block_title"], row["shape"], width) \
                or not 1 <= width <= 12:
            raise OverviewError(f"{where}: the rows of one block differ in title, shape or width, or the width is "
                                f"not from 1 to 12")
        if row["tab"] not in tabs:
            raise OverviewError(f"{where}: no tab {row['tab']}")
        look = LOOK.match(row["look"].strip())
        if row["look"].strip() != "plain" and (not look or look.group(1) not in report_config.STYLES):
            raise OverviewError(f"{where}: look is plain, or STYLE unless VALUE, not {row['look']!r}")
        item = {"id": row["item"], "order": report_config.whole(row["order"], f"{where}, order"),
                "label": row["label"], "tab": row["tab"], "about": row["about"],
                "look": {"style": look.group(1), "unless": look.group(2).strip()} if look else None}
        if row["shape"] == "tabs":
            left = [] if row["value"].strip() == NONE else [t.strip() for t in row["value"].split("|")]
            if any(t not in tabs for t in left):
                raise OverviewError(f"{where}: no tab {', '.join(t for t in left if t not in tabs)}")
            item["left_out"] = left
        elif row["shape"] == "rows":
            found = ROWS.match(row["value"].strip())
            if not found or found.group(1) not in tables:
                raise OverviewError(f"{where}: TABLE [where CONDITION] show COLUMN|COLUMN, not {row['value']!r}")
            item["rows"] = {"table": found.group(1), "columns": found.group(3).split("|"),
                            "filters": report_config.parse_filter(found.group(2), where) if found.group(2) else {}}
        else:
            item["value"] = parse_value(row["value"], tables, where)
            item["under"] = None if row["under"].strip() == NONE else parse_value(row["under"], tables, where)
        for part in ("value", "under", "rows"):
            held = item.get(part)
            table = tables.get((held or {}).get("table"))
            # What an item states stands in the tab it links to.
            if table and table["tab"] != row["tab"]:
                raise OverviewError(f"{where}: it links to {row['tab']}, and {table['id']} is on {table['tab']}")
        if row["shape"] in ("rows", "tabs") and block["items"]:
            raise OverviewError(f"{where}: a block of the shape {row['shape']} has one item")
        if any(i["id"] == item["id"] for i in block["items"]):
            raise OverviewError(f"{where}: listed twice")
        block["items"].append(item)
    for block in blocks.values():
        block["items"].sort(key=lambda i: i["order"])
    return sorted(blocks.values(), key=lambda b: b["order"])


def meeting(table, filters, where):
    absent = [c for c in filters if c not in table["names"]]
    if absent:
        raise OverviewError(f"{where}: the table has no column {', '.join(absent)}")
    rows = range(table["rows"])
    for column, filt in filters.items():
        cells = table["column"](column)
        rows = [r for r in rows if table_view.passes(filt, cells[r])]
    return list(rows)


def value_of(value, held, entries, stated, about, where) -> dict:
    """The value of an item, with the words that stand before it."""
    made = plain_value(value, held, entries, stated, about, where)
    if value.get("words"):
        made["text"] = None if made["text"] == NOT_APPLICABLE else f"{value['words']} {made['text']}"
    return made


def plain_value(value, held, entries, stated, about, where) -> dict:
    """{text} of a value; one that follows a choice also has {table, column,
    texts: {key of a row that can be chosen: text}}."""
    if value["kind"] == "fixed":
        return {"text": value["text"]}
    if value["kind"] == "stated":
        return {"text": stated.get(value["name"], NOT_STATED)}
    if value["kind"] == "report":
        return {"text": about[value["name"]]}
    table = held.get(value["table"])
    if table is None:
        return {"text": NOT_RUN}
    if value["kind"] == "count":
        return {"text": str(len(meeting(table, value["filters"], where)))}
    if value["kind"] == "pairs":
        absent = [c for c in value["columns"] if c not in table["names"]]
        if absent:
            raise OverviewError(f"{where}: table {value['table']} has no column {', '.join(absent)}")
        cells = [table["column"](c) for c in value["columns"]]
        said = dict.fromkeys(" ".join(c[r] for c in cells) for r in meeting(table, value["filters"], where))
        return {"text": "; ".join(said) if said else NONE}
    if value["column"] not in table["names"]:
        raise OverviewError(f"{where}: table {value['table']} has no column {value['column']}")
    cells = table["column"](value["column"])
    if value["kind"] == "chosen":
        choice = entries[value["table"]].get("choice")
        if not choice:
            raise OverviewError(f"{where}: no row is chosen in table {value['table']}")
        keys = table["column"](entries[value["table"]]["key"][0])
        texts = dict(zip(keys, cells))
        return {"text": texts[choice["start"]], "table": value["table"], "column": value["column"], "texts": texts}
    seen = list(dict.fromkeys(cells[r] for r in meeting(table, value["filters"], where)))
    return {"text": ", ".join(seen) if seen else NONE}


def looked(item, text):
    look = item["look"]
    return "plain" if not look or text == look["unless"] else look["style"]


def build(blocks, cfg, held, entries, stated, about, words, file=TAB_FILE) -> list:
    """The blocks as the page shows them, for the manifest."""
    out = []
    for block in blocks:
        entry = {name: block[name] for name in ("id", "title", "shape", "width")}
        entry["order"] = block["order"]
        entry["items"] = []
        for item in block["items"]:
            where = f"{file}, {block['id']}.{item['id']}"
            made = {name: item[name] for name in ("id", "label", "tab", "about")}
            if block["shape"] == "tabs":
                made["tabs"] = []
                for tab in cfg.tabs:
                    tables = [entries[t["id"]] for t in cfg.tables if t["tab"] == tab["id"]]
                    built = [t for t in tables if t["status"] == "built"]
                    if tab["id"] in item["left_out"] or not tables:
                        continue
                    made["tabs"].append({
                        "tab": tab["id"], "label": tab["label"], "status": "built" if built else NOT_RUN,
                        "tables": [{"id": t["id"], "title": t["title"], "start": t["default_rows"], "rows": t["rows"]}
                                   for t in built]})
            elif block["shape"] == "rows":
                want = item["rows"]
                table = held.get(want["table"])
                spec = next(t for t in cfg.tables if t["id"] == want["table"])
                labels = {c["column"]: c["label"] for c in cfg.columns[want["table"]]}
                made.update(table=want["table"], headings=[labels.get(c, c) for c in want["columns"]],
                            columns=want["columns"], status="built" if table else NOT_RUN, rows=[])
                if table:
                    absent = [c for c in want["columns"] if c not in table["names"]]
                    if absent:
                        raise OverviewError(f"{where}: table {want['table']} has no column {', '.join(absent)}")
                    cells = {c: table["column"](c) for c in
                             want["columns"] + [s["column"] for s in spec["default_sort"]]}
                    rows = table_view.sort_rows(meeting(table, want["filters"], where), cells,
                                                spec["default_sort"], words)
                    made["rows"] = [[cells[c][r] for c in want["columns"]] for r in rows]
            else:
                value = value_of(item["value"], held, entries, stated, about, where)
                made["value"] = value
                made["style"] = looked(item, value["text"])
                made["under"] = value_of(item["under"], held, entries, stated, about, where) if item["under"] else None
                if made["under"] and made["under"]["text"] is None:
                    made["under"] = None
            entry["items"].append(made)
        out.append(entry)
    return out


FINAL_FILE = "report_final.tsv"
FINAL_COLUMNS = ["part", "item", "order", "label", "value", "unit", "under", "stays", "about"]
FINAL_PARTS = ("field", "quality", "always", "under", "circle", "filters", "versions")
LISTS = {"filters": "tables", "circle": "columns"}   # one item, whose value names several


def read_final(assets, cfg):
    """What every final report states beside the rows the reader included, from
    the asset table: {part: [items]}, the filters and the figures of the circle
    as lists of names; None where the folder has no such table."""
    path = assets / FINAL_FILE
    if not path.is_file():
        return None
    tables = {t["id"]: t for t in cfg.tables}
    parts = {part: [] for part in FINAL_PARTS}
    for row in report_config.read_asset(path, FINAL_COLUMNS):
        where = f"{FINAL_FILE}, {row['part']}.{row['item']}"
        if row["part"] not in FINAL_PARTS:
            raise OverviewError(f"{where}: part is one of {', '.join(FINAL_PARTS)}")
        order = report_config.whole(row["order"], f"{where}, order")
        if any(order == o or row["item"] == i for o, i, _held in parts[row["part"]]):
            raise OverviewError(f"{where}: its order or its name is there twice")
        if row["part"] in LISTS:
            names = [n.strip() for n in row["value"].split("|")]
            wrong = [n for n in names if n not in tables] if row["part"] == "filters" else []
            if wrong or parts[row["part"]] or len(set(names)) != len(names):
                raise OverviewError(f"{where}: one item, whose value names {LISTS[row['part']]}, each once"
                                    + (f"; no table {', '.join(wrong)}" if wrong else ""))
            held = names
        else:
            if row["stays"] not in ("yes", "no"):
                raise OverviewError(f"{where}: stays is yes or no")
            held = {"id": row["item"], "stays": row["stays"] == "yes", "label": "" if row["label"] == NONE else row["label"], "about": row["about"],
                    "value": parse_value(row["value"], tables, where), "unit": "" if row["unit"] == NONE else row["unit"],
                    "under": None if row["under"].strip() == NONE else parse_value(row["under"], tables, where)}
            if any(v and v["kind"] == "chosen" for v in (held["value"], held["under"])):
                raise OverviewError(f"{where}: the chosen row stands in every final report with its lines")
        parts[row["part"]].append((order, row["item"], held))
    out = {part: [held for _order, _item, held in sorted(parts[part], key=lambda p: p[0])] for part in FINAL_PARTS}
    for part in LISTS:
        out[part] = out[part][0] if out[part] else []
    return out


def with_unit(text, unit) -> str:
    """A value with its unit: a sign stands at the value, a word after it. Of a
    unit A|B, A alone is said of a count of 0, and B of any other. x: a depth, with one
    decimal; length: a number of bases in kb or Mb (final_sheet.size_words)."""
    if unit == "length":
        return final_sheet.size_words(text)
    if unit == "x" and re.fullmatch(r"[0-9]+\.[0-9]+", text):
        text = f"{float(text):.1f}".removesuffix(".0")
    if "|" in unit:
        none, _, some = unit.partition("|")
        return none if text == "0" else f"{text} {some}"
    text = re.sub(r"\B(?=([0-9]{3})+(?![0-9]))", ",", text) if re.fullmatch(r"[0-9]+", text) else text
    return f"{text}{unit}" if unit in ("", "%", "x") else f"{text} {unit}"


def build_final(final, held, entries, stated, about, sheet=None, copies=None, filter_off="", sizes=None) -> dict:
    """What every final report states, for the manifest. A table of the
    filters that is not in this report is left out; a field of the patient that
    is not stated is a blank line; what is always printed is left out where
    there is none. `sheet` holds the parts and cells of the page
    (final_sheet.read) and `copies` what it says and draws of each hypothesis."""
    out = {"filters": [t for t in final["filters"] if entries[t]["status"] == "built" and entries[t].get("form")],
           "circle_cards": final["circle"], "filter_off": filter_off, "under": {}}
    nothing = (NONE, NOT_RUN, NOT_APPLICABLE, NOT_STATED, None)
    for part in ("field", "quality", "always", "versions"):
        out[part] = []
        for item in final[part]:
            where = f"{FINAL_FILE}, {part}.{item['id']}"
            text = value_of(item["value"], held, entries, stated, about, where)["text"]
            under = value_of(item["under"], held, entries, stated, about, where)["text"] if item["under"] else None
            under = None if under in nothing else under
            made = {"id": item["id"], "label": item["label"], "about": item["about"]}
            if item["stays"] and text != "0" and text not in nothing:
                made["stays"] = True
            if part == "field":
                made["text"] = "" if text in nothing else with_unit(text, item["unit"])
            elif part == "always":
                if text == "0" or text in nothing:
                    continue
                made["text"] = with_unit(text, item["unit"]) + (f": {under}" if under else "").replace("_", " ")
            else:
                made["text"] = text if text in nothing else with_unit(text, item["unit"])
            if part == "versions":
                # The digest of a container by its first twelve signs; the whole stands in the table of the versions.
                made.update(under=under, text=re.sub(r"(sha256:[0-9a-f]{12})[0-9a-f]+", r"\1", made["text"]))
            out[part].append(made)
    # The words beside the heading of a part: NAME of the part, then what is counted.
    for item in final["under"]:
        text = value_of(item["value"], held, entries, stated, about, f"{FINAL_FILE}, under.{item['id']}")["text"]
        if text not in nothing:
            out["under"].setdefault(item["id"].partition(".")[0], []).append(f"{text} {item['label']}".strip())
    out["under"] = {name: " \u00b7 ".join(said) for name, said in out["under"].items()}
    if sheet:
        out.update(sections=[dict(s, tables=[t for t in s["tables"] if entries[t["table"]]["status"] == "built"]) for s in sheet["sections"]],
                   cells=sheet["cells"], copies=copies, abbreviations=sheet["abbreviations"], arcs=sheet["arcs"], arc_colours=(copies or {}).get("arc_colours") or ["#5B6773"])
        out["sections"] = [s for s in out["sections"] if s["tables"] or s["kind"] in final_sheet.WITHOUT_TABLE]
    if sizes:
        out["sizes"] = sizes
    return out
