#!/usr/bin/env python3
"""
tab_parts.py

The parts of the tabs: what stands on a tab, one part in view at a time
(assets/report_tab_parts.tsv), and the cards of the tab of the case
(assets/report_case_cards.tsv).

A part holds tables, charts, views of pages, blocks of figures and panels, from
the top. Every table, chart and view of a tab, and every block, stands in one
part and in no other, so that no table is out of reach: a table that was added
to report_tables.tsv and to no part stops the builder. A folder of assets
without the table of parts gives each tab one part with all it has, in the order
of the tables.
"""

from __future__ import annotations

import re

import overview
import report_config

FILE = "report_tab_parts.tsv"
COLUMNS = ["tab", "part", "order", "title", "holds"]
CARDS_FILE = "report_case_cards.tsv"
CARD_COLUMNS = ["card", "order", "side", "title", "table", "where", "columns", "most", "none", "also", "also_where", "note"]
PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs", "filters", "record", "tool_pictures", "partly_covered", "risk")
PANEL = "panel:"
SIDES = ("left", "right")
SHOWN = re.compile(r"^([A-Za-z_]\w*)(?: or ([A-Za-z_]\w*) and ([A-Za-z_]\w*))?(?:=(.*))?$")


class PartError(Exception):
    pass


def read(cfg, blocks) -> list:
    """[{tab, id, title, items: [(what, name)]}] in the order of the tabs. `blocks`
    are the blocks of figures (overview.read), or None."""
    there = {}
    for what, listed in (("table", cfg.tables), ("view", cfg.page_views), ("chart", cfg.charts)):
        for one in listed:
            there[one["id"]] = (what, one["tab"], one["order"])
    held = {b["id"]: b for b in blocks or []}
    if set(held) & set(there):
        raise PartError(f"{overview.TAB_FILE}: a table or a chart has the name {', '.join(sorted(set(held) & set(there)))}")
    path = cfg.assets / FILE
    out = []
    if not path.is_file():
        for block in held.values():
            there[block["id"]] = ("block", block["items"][0]["tab"], block["order"])
        for tab in cfg.tabs:
            items = sorted((order, what, name) for name, (what, of, order) in there.items() if of == tab["id"])
            out.append({"tab": tab["id"], "id": "all", "title": tab["label"], "order": 1,
                        "items": [(what, name) for _order, what, name in items]})
        return out
    cfg.files["tab_parts"] = path
    tabs, placed = [t["id"] for t in cfg.tabs], {}
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{FILE}, {row['tab']}.{row['part']}"
        if row["tab"] not in tabs or not re.fullmatch(r"[a-z][a-z0-9_]*", row["part"]):
            raise PartError(f"{where}: a tab of report_tabs.tsv, and a short name")
        if any(p["tab"] == row["tab"] and p["id"] == row["part"] for p in out):
            raise PartError(f"{where}: listed twice")
        items = []
        for name in (n.strip() for n in row["holds"].split("|")):
            if name.startswith(PANEL):
                if name[len(PANEL):] not in PANELS:
                    raise PartError(f"{where}: a panel is one of {', '.join(PANELS)}, not {name!r}")
                items.append(("panel", name[len(PANEL):]))
                continue
            if name in there and there[name][1] == row["tab"]:
                items.append((there[name][0], name))
            elif name in held:
                items.append(("block", name))
            else:
                raise PartError(f"{where}: {name} is no table, chart, view or block of the tab")
            if name in placed:
                raise PartError(f"{where}: {name} stands in the part {placed[name]} too")
            placed[name] = row["part"]
        out.append({"tab": row["tab"], "id": row["part"], "title": row["title"],
                    "order": report_config.whole(row["order"], f"{where}, order"), "items": items})
    left = sorted(n for n in there if n not in placed) \
        + sorted(b["id"] for b in held.values() if b["id"] not in placed and b["shape"] != "facts")
    if left:
        raise PartError(f"{FILE}: in no part of a tab: {', '.join(left)}")
    empty = [t for t in tabs if not any(p["tab"] == t for p in out)]
    if empty:
        raise PartError(f"{FILE}: no part of the tab {', '.join(empty)}")
    return sorted(out, key=lambda p: (tabs.index(p["tab"]), p["order"]))


def read_cards(cfg) -> list:
    """The cards of the tab of the case: the rows of the starting view of a
    table that meet a condition, in some of its columns."""
    path = cfg.assets / CARDS_FILE
    if not path.is_file():
        return []
    cfg.files["case_cards"] = path
    tables = {t["id"]: t for t in cfg.tables}
    out = []
    for row in report_config.read_asset(path, CARD_COLUMNS):
        where = f"{CARDS_FILE}, {row['card']}"
        if row["table"] not in tables or row["side"] not in SIDES or any(c["id"] == row["card"] for c in out):
            raise PartError(f"{where}: a card of its own name, a table of the report, and a side, {' or '.join(SIDES)}")
        columns = []
        for text in row["columns"].split("|"):
            found = SHOWN.match(text.strip())
            if not found:
                raise PartError(f"{where}: columns are COLUMN, COLUMN=HEADING or COLUMN or COLUMN and COLUMN=HEADING, "
                                f"joined by |, not {text!r}")
            columns.append({"column": found.group(1), "heading": (found.group(4) or "").strip(),
                            "else": [found.group(2), found.group(3)] if found.group(2) else []})
        table = tables[row["table"]]
        out.append({"id": row["card"], "order": report_config.whole(row["order"], f"{where}, order"), "side": row["side"],
                    "title": row["title"], "table": row["table"], "tab": table["tab"], "columns": columns,
                    "filters": {} if row["where"].strip() == report_config.NONE
                    else report_config.parse_filter(row["where"], f"{where}, where"),
                    "most": report_config.whole(row["most"], f"{where}, most"), "none": row["none"],
                    "note": "" if row["note"].strip() == report_config.NONE else row["note"],
                    "also": "" if row["also"].strip() == report_config.NONE else row["also"],
                    "also_filters": {} if row["also_where"].strip() == report_config.NONE
                    else report_config.parse_filter(row["also_where"], f"{where}, also_where")})
    return sorted(out, key=lambda c: c["order"])


def check_cards(cards, entries) -> None:
    """The columns the cards read are columns of their tables."""
    for card in cards:
        entry = entries[card["table"]]
        if entry["status"] != "built":
            continue
        absent = [c for c in [n for x in card["columns"] for n in [x["column"]] + x["else"]]
                  + list(card["filters"]) + list(card["also_filters"]) if c not in entry["columns"]]
        if absent:
            raise PartError(f"{CARDS_FILE}, {card['id']}: table {card['table']} has no column {', '.join(absent)}")
