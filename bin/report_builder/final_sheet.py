#!/usr/bin/env python3
"""
final_sheet.py

The page of the final report: what stands on it and in which order. The page is
worked out here as a tree of marks and words, and by report_sheet.js in the
browser from the same manifest and the same selection; the two give the same
tree (tests/test_report_sheet.py), so that what the browser prints and what
bin/render_final_report.py writes are one page.

A node of the tree is a text; or [tag, {attribute: value}, [nodes]]; or
{"svg": text}, a drawing; or {"long": text}, a text of a wide table that may
break inside a long word.

  assets/report_final_sections.tsv   the parts, and the tables whose included
                                     rows each holds
  assets/report_final_cells.tsv      what is said of a row, cell by cell
  assets/report_karyotype_words.tsv  the changes of a hypothesis in words
  assets/report_abbreviations.tsv    the abbreviations the small print explains

The software writes no diagnosis: the page prints what the reader typed, and
says that it is to be entered where nothing was typed.
"""

from __future__ import annotations

import json
import math
import re

import report_config
import service_tablets
import table_view

SECTIONS_FILE = "report_final_sections.tsv"
CELLS_FILE = "report_final_cells.tsv"
WORDS_FILE = "report_karyotype_words.tsv"
ABBREVIATIONS_FILE = "report_abbreviations.tsv"
# Before the name of a drawing, where it stands among the parts of the page.
DRAWING = "drawing:"
SECTION_COLUMNS = ["section", "order", "kind", "title", "tables", "empty", "below", "none_met", "drawings", "about"]
CELL_COLUMNS = ["table", "part", "order", "heading", "said", "about"]
WORD_COLUMNS = ["change", "words", "about"]
ABBREVIATION_COLUMNS = ["abbreviation", "order", "words", "meaning", "about"]
KINDS = ("summary", "karyotype", "drivers", "table")
PARTS = ("row", "summary", "beside", "under")
LOOKS = {"*": "strong", "_": "gene", "~": "small", "-": "line", "%": "tablets"}
IN_BRACES = re.compile(r"\{([^{}]+)\}")
TIER = "reader_tier"
DRIVER_COLUMNS = ["reading", "state"]
CHANGES = [f"{kind}.{scope}" for kind in ("loss", "gain", "one parent") for scope in ("whole", "arm", "part")]
WORDS = CHANGES + ["copies.none", "copies.one", "copies.several", "chromosomes", "head", "normal",
                   "summary", "summary_one", "summary_parent", "summary_parent_one"]


class SheetError(report_config.ConfigError):
    pass


# ------------------------------------------------------------ the asset tables

def names_in(piece) -> list:
    """The columns a piece of a cell reads."""
    out = []
    for inside in IN_BRACES.findall(piece):
        out += [n.rstrip("#") for n in re.split(r"[/+]", inside.partition(":")[0])]
    return out


def read_abbreviations(path) -> list:
    """The abbreviations the small print explains: [{id, words, meaning}]; none where the
    folder of assets has no such table."""
    out = []
    for row in report_config.read_asset(path, ABBREVIATION_COLUMNS) if path.is_file() else []:
        where = f"{ABBREVIATIONS_FILE}, {row['abbreviation']}"
        sought = row["words"].split("|")
        if not all(re.fullmatch(r"[A-Za-z0-9-]+", w) for w in sought) or any(row["abbreviation"] == o["id"] for _n, o in out):
            raise SheetError(f"{where}: each abbreviation once, and its words of letters, digits and hyphens")
        out.append((report_config.whole(row["order"], f"{where}, order"), {"id": row["abbreviation"], "words": sought, "meaning": row["meaning"]}))
    return [one for _n, one in sorted(out, key=lambda o: o[0])]


def read(assets, tables, columns) -> dict | None:
    """The parts, cells and words from the asset tables: {sections, cells,
    columns, words, abbreviations}; None where the folder of assets has none. `columns` gives
    the columns report_columns.tsv has for a table."""
    files = [assets / name for name in (SECTIONS_FILE, CELLS_FILE, WORDS_FILE)]
    if not all(f.is_file() for f in files):
        return None
    known, sections, cells, needed = {t["id"] for t in tables}, [], {}, {}
    for row in report_config.read_asset(files[0], SECTION_COLUMNS):
        where = f"{SECTIONS_FILE}, {row['section']}"
        if row["kind"] not in KINDS or row["empty"] not in ("yes", "no"):
            raise SheetError(f"{where}: kind is one of {', '.join(KINDS)}, and empty is yes or no")
        held = []
        for one in row["tables"].split(";"):
            table, _, condition = one.strip().partition(" where ")
            if table not in known:
                raise SheetError(f"{where}: no table {table} in report_tables.tsv")
            filters = report_config.parse_filter(condition, where) if condition else {}
            held.append({"table": table, "filters": filters})
            needed.setdefault(table, []).extend(list(filters) + (DRIVER_COLUMNS if row["kind"] == "drivers" else []))
        sections.append({"id": row["section"], "order": report_config.whole(row["order"], f"{where}, order"),
                         "kind": row["kind"], "title": row["title"], "tables": held, "empty": row["empty"] == "yes",
                         "below": "" if row["below"] == report_config.NONE else row["below"],
                         "none_met": "" if row["none_met"] == report_config.NONE else row["none_met"],
                         "drawings": [] if row["drawings"].strip() == report_config.NONE else [d.strip() for d in row["drawings"].split(";")]})
    if len({s["id"] for s in sections}) != len(sections):
        raise SheetError(f"{SECTIONS_FILE}: a part is named twice")
    for s in sections:
        if bool(s["below"]) != bool(s["none_met"]) or s["below"] and s["below"] not in {o["id"] for o in sections if o["kind"] == "table"}:
            raise SheetError(f"{SECTIONS_FILE}, {s['id']}: below names a part of the kind table, and none_met what is said")
    sections.sort(key=lambda s: (KINDS.index(s["kind"]), s["order"]))
    for row in report_config.per_table(report_config.read_asset(files[1], CELL_COLUMNS), CELLS_FILE):
        where = f"{CELLS_FILE}, {row['table']}.{row['part']}.{row['order']}"
        if row["table"] not in known or row["part"] not in PARTS:
            raise SheetError(f"{where}: a table of report_tables.tsv, and a part of {', '.join(PARTS)}")
        pieces = []
        for piece in row["said"].split("|"):
            look = LOOKS.get(piece[:1])
            pieces.append({"look": look or "text", "text": piece[1:] if look else piece})
            needed.setdefault(row["table"], []).extend(n for n in names_in(piece) if n != TIER)
        cells.setdefault(row["table"], {}).setdefault(row["part"], []).append({
            "order": report_config.whole(row["order"], f"{where}, order"),
            "heading": "" if row["heading"] == report_config.NONE else row["heading"], "about": row["about"], "pieces": pieces})
    for of in cells.values():
        for part in of.values():
            part.sort(key=lambda c: c["order"])
            for cell in part:
                del cell["order"]
    for table, names in needed.items():
        needed[table] = list(dict.fromkeys(names))
        absent = [n for n in needed[table] if n not in columns(table)]
        if absent:
            raise SheetError(f"{CELLS_FILE}: table {table} has no column {', '.join(absent)} in report_columns.tsv")
    for section in sections:
        part = "summary" if section["kind"] == "summary" else "row"
        there = [cells.get(t["table"], {}).get(part) for t in section["tables"]]
        # The line of the summary for the chosen hypothesis is worked out from its record.
        lacking = [t["table"] for t, c in zip(section["tables"], there) if not c]
        chosen = {t["table"] for s in sections if s["kind"] == "karyotype" for t in s["tables"]}
        if set(lacking) - (chosen if part == "summary" else set()):
            raise SheetError(f"{SECTIONS_FILE}, {section['id']}: no cells of the part {part} for {', '.join(lacking)}")
        if section["kind"] == "table" and len({tuple(c["heading"] for c in cs) for cs in there}) > 1:
            raise SheetError(f"{SECTIONS_FILE}, {section['id']}: its tables have not the same headings in {CELLS_FILE}")
    words = {r["change"]: r["words"] for r in report_config.read_asset(files[2], WORD_COLUMNS)}
    absent = [w for w in WORDS if w not in words]
    if absent:
        raise SheetError(f"{WORDS_FILE}: no row {', '.join(absent)}")
    return {"sections": [{k: v for k, v in s.items() if k != "order"} for s in sections],
            "cells": cells, "columns": needed, "words": words, "abbreviations": read_abbreviations(assets / ABBREVIATIONS_FILE)}


# ------------------------------------------- the hypotheses, in words and drawn

def filled(wording, **values) -> str:
    for name, value in values.items():
        wording = wording.replace("{" + name + "}", str(value))
    return wording


def short(chrom) -> str:
    return re.sub(r"^chr", "", str(chrom))


def in_words(record, words) -> dict:
    """The changes of one hypothesis in words, from its karyotype record:
    {head, changes, parent, count, summary}."""
    terms = {t.get("label"): t.get("sequence_based") or "" for t in record.get("iscn_terms_of_changes") or []}
    listed, parent = [], []
    for a in record.get("abnormalities") or []:
        name = f"{a['kind']}.{'part' if a['scope'] == 'part of arm' else a['scope']}"
        if name not in words:
            continue
        n = int(a["total_copies"])
        copies = words["copies.none" if n == 0 else "copies.one" if n == 1 else "copies.several"]
        band = terms.get(a["label"], "").partition("(")[0].strip() or short(a["chrom"]) + ("" if a["arm"] == "whole" else a["arm"])
        text = filled(words[name], chrom=short(a["chrom"]), arm=a["arm"], band=band, copies=filled(copies, n=n))
        (parent if a["kind"] == "one parent" else listed).append(text)
    level = str(record.get("class") or "").partition(",")[0].strip()
    level = "" if "chromosomes" in level else level
    count = filled(words["chromosomes"], n=record["chromosomes"])
    head = filled(words["head"], level=level[:1].upper() + level[1:], count=count) if level else count
    said = [filled(words["summary_one" if len(listed) == 1 else "summary"], n=len(listed))]
    if parent:
        said.append(filled(words["summary_parent_one" if len(parent) == 1 else "summary_parent"], n=len(parent)))
    return {"head": head, "changes": ", ".join(listed) if listed or parent else words["normal"],
            "parent": ", ".join(parent), "count": count, "summary": ", ".join(said)}


def circle(chroms, changes, rules) -> str:
    """The circle of the chromosomes: a change with more copies than expected
    lies outside it, one with fewer inside, one with every copy of one parent on
    it."""
    ring, middle, gap = 118, 150, 0.03
    turn = 2 * math.pi - len(chroms) * gap
    total = sum(c["length"] for c in chroms)

    def at(angle, radius):
        return f"{middle + radius * math.sin(angle):.1f} {middle - radius * math.cos(angle):.1f}"

    def arc(a, b, radius, colour, width):
        return (f'<path d="M{at(a, radius)}A{radius} {radius} 0 {1 if b - a > math.pi else 0} 1 {at(b, radius)}" '
                f'fill="none" stroke="{colour}" stroke-width="{width}"/>')

    out, start = [], gap / 2
    for c in chroms:
        width = c["length"] / total * turn
        out.append(arc(start, start + width, ring, "#C3CBD3", 5))
        own = [x for x in changes if x["chrom"] == c["name"]]
        for x in own:
            a = start + min(x["start"], c["length"]) / c["length"] * width
            b = max(start + min(x["end"], c["length"]) / c["length"] * width, a + 0.035)
            copies = "one parent" if x["kind"] == "one parent" else str(min(6, x["copies"]))
            radius = ring + (9 if x["kind"] == "gain" else -9 if x["kind"] == "loss" else 0)
            out.append(arc(a, b, radius, rules["copies"][copies], 8))
        x, y = at(start + width / 2, ring + 26).split()
        out.append(f'<text x="{x}" y="{float(y) + 4:.1f}" text-anchor="middle" font-size="11" '
                   f'font-weight="{700 if own else 400}" fill="{"#17212B" if own else "#5B6773"}">{short(c["name"])}</text>')
        start += width + gap
    return ('<svg viewBox="-6 -6 312 312" role="img" aria-label="The chromosomes in a circle: gains outside, losses inside">'
            + "".join(out) + "</svg>")


def copies(asset, records, chroms, rules) -> dict:
    """What the final report says and draws of each hypothesis, from the
    karyotype records: {words: {hypothesis: ...}, circles: {hypothesis: svg},
    blank: the circle without a change}. A Y chromosome is drawn where the sex
    chromosomes of the record name it."""
    out = {"words": {}, "circles": {}, "blank": None}
    drawn = chroms is not None and rules is not None
    if drawn:
        out["blank"] = circle([c for c in chroms if short(c["name"]) != "Y"], [], rules)
    for path in records:
        record = json.loads(path.read_text())
        key = str(record["hypothesis"])
        out["words"][key] = in_words(record, asset["words"])
        if drawn:
            has_y = "Y" in str(record.get("sex_chromosomes") or "")
            out["circles"][key] = circle([c for c in chroms if has_y or short(c["name"]) != "Y"], [
                {"chrom": a["chrom"], "start": int(a["start"]), "end": int(a["end"]), "kind": a["kind"], "copies": int(a["total_copies"])}
                for a in record.get("abnormalities") or [] if a["kind"] in ("loss", "gain", "one parent")], rules)
    return out


# -------------------------------------------------------- the page, as a tree

WORDS_INSIDE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+|[A-Z]{2,}")
LEAD = re.compile(r"^[\s,;:/–-]+")


def thousands(text) -> str:
    """A whole number with its thousands marked; any other text as it is
    (thousands of report_sheet.js)."""
    t = str(text).strip()
    return re.sub(r"\B(?=([0-9]{3})+(?![0-9]))", ",", t) if re.fullmatch(r"[0-9]+", t) else str(text)


def words_inside(of, text) -> str:
    """A text with every word its value styles know as they show it (wordsInside of
    report_engine.js)."""
    return WORDS_INSIDE.sub(lambda m: (of.get(m.group(0)) or {}).get("shown_as", m.group(0)), str(text))


def shown_as(styles, name, cell) -> str:
    """A cell as its value styles show it."""
    of = (styles or {}).get(name) or {}
    return of[cell]["shown_as"] if cell in of else words_inside(of, cell)


def tablets_of(selection) -> dict:
    """What a saved selection says of the tablets the final report prints:
    {parts: {part: {tablet: yes or no}}, rows: {"table|key": {tablet: yes or no}}}."""
    held = selection.get("tablets")
    held = held if isinstance(held, dict) else {}
    return {level: {str(name): {str(t): on for t, on in of.items() if isinstance(on, bool)}
                    for name, of in (held.get(level) if isinstance(held.get(level), dict) else {}).items() if isinstance(of, dict)}
            for level in ("parts", "rows")}


def keeps(tablets, saved, part, table, key):
    """Which tablets of a row are switched on: what the reader chose for the row, else for
    the part, else the starting set of the table. (keeps of report_sheet.js.)"""
    start = {t["id"] for t in (tablets or {}).get("tablets") or [] if table in t["final"]}
    own, all_ = saved["rows"].get(f"{table}|{key}") or {}, saved["parts"].get(part) or {}
    return lambda name: own.get(name, all_.get(name, name in start))


def tablet_nodes(cell, tablets, labels, keep=None) -> list:
    """What the outside services say, as coloured words (tabletNodes of report_sheet.js):
    those that are switched on and hold a record, or did not answer."""
    out = []
    for t in service_tablets.said_of(cell, tablets, labels):
        if t["level"] == "none" or keep and not keep(t["id"]):
            continue
        out += ([" "] if out else []) + [["span", {"class": "tb tb-" + t["level"].replace(" ", "-"), "data-tablet": t["id"], "title": t["title"]}, [t["said"]]]]
    return out


def cell_nodes(pieces, get, styles, words, tablets=None, labels=None, keep=None) -> list:
    """The nodes of a cell: its pieces, one whose columns state nothing left
    out."""
    def value(inside):
        body, _, rest = inside.partition(":")
        if "+" in body:
            numbers = [table_view.to_number(get(n)) for n in body.split("+")]
            if any(n is None for n in numbers):
                return None
            text = str(int(sum(numbers)))
        else:
            text, names = None, body.split("/")
            for n, name in enumerate(names):
                cell = get(name.rstrip("#"))
                if cell is None or cell in words or cell in ("", "."):
                    continue
                if ": " in cell and cell.partition(": ")[0] in words:
                    # Why there is nothing: said by the last of several columns only.
                    if n and n == len(names) - 1:
                        text = cell
                    continue
                if name.endswith("#") and ":" in cell:
                    cell = cell.partition(":")[2]
                text = shown_as(styles, name, cell)
                break
            if text is None:
                return None
        if rest:
            one, _, many = rest.partition(":")
            return f"{thousands(text)} {one if text == '1' else many}"
        return thousands(text)

    out, told = [], set()   # a line that says a piece before it again is left out
    for piece in pieces:
        if piece["look"] == "tablets":
            cell = get(names_in(piece["text"])[0])
            if cell and cell not in words and cell.startswith("["):
                out.append(["div", {"class": "fr-tablets"}, tablet_nodes(cell, tablets, labels, keep)])
            continue
        found = [value(inside) for inside in IN_BRACES.findall(piece["text"])]
        if any(f is None for f in found):
            continue
        put = iter(found)
        text = IN_BRACES.sub(lambda _m: next(put), piece["text"])
        text = text if out else LEAD.sub("", text)
        if piece["look"] == "line" and text in told:
            continue
        told.add(text)
        out.append({"strong": ["b", {}, [text]], "gene": ["b", {}, [["i", {}, [text]]]],
                    "small": ["span", {"class": "fr-small"}, [text]],
                    "line": ["div", {"class": "fr-small"}, [text]]}.get(piece["look"], text))
    return out


def joined(lists, between) -> list:
    """The lists in one, with `between` between them; not after a block, which
    ends its line by itself."""
    out = []
    for one in lists:
        block = out and isinstance(out[-1], list) and out[-1][0] == "div"
        out += ([between] if out and not block else []) + one
    return out


def not_printed(told, parts, tablets, word) -> str:
    """The sources that were consulted for the rows of a part and are not printed, by
    part: those the reader leaves out, and those without a record; of how many of the
    rows, where others print it. One that did not answer was not consulted."""
    names, out = [(t["id"], t["label"]) for t in (tablets or {}).get("tablets") or []], []
    for part in parts:
        rows = told.get(part["id"]) if part["kind"] == "table" else None
        if not rows:
            continue

        def listed(wanted):
            found = [(name, label, sum(any(name == t and wanted(level, on) for t, level, on in row) for row in rows)) for name, label in names]
            some = {t for row in rows for t, level, on in row if on and level != "none"}      # printed for others
            return ", ".join(label if name not in some else f"{label} ({filled(word('final_tablets_of'), n=n, m=len(rows))})" for name, label, n in found if n)
        left = listed(lambda level, on: not on and level not in ("not asked", "failed"))
        without = listed(lambda level, on: on and level == "none")
        if left or without:
            out.append(f"{part['title']}: " + "; ".join(([left] if left else []) + ([f"{word('tablet_no_record')}: {without}"] if without else [])))
    return ". ".join(out)


def arranged(standard, saved) -> list:
    """The names of `standard` in the order the reader gave them. One that has come
    since stands behind the one it follows in the standard order; one that is gone is
    left out. Without a saved order the standard order."""
    there = set(standard)
    out = [name for name in dict.fromkeys(saved or []) if name in there]
    for n, name in enumerate(standard):
        if name not in out:
            before = next((p for p in reversed(standard[:n]) if p in out), None)
            out.insert(out.index(before) + 1 if before is not None else 0, name)
    return out


def order_of(selection) -> dict:
    """The order a saved selection holds: {blocks: [name], rows: {block: [name]}}."""
    held = selection.get("order")
    held = held if isinstance(held, dict) else {}
    rows = held.get("rows") if isinstance(held.get("rows"), dict) else {}
    return {"blocks": [str(b) for b in held.get("blocks") or []], "rows": {str(b): [str(k) for k in names or []] for b, names in rows.items()}}


def removed_of(selection) -> dict:
    """What the reader left out of the final report: {name: "part" or "empty"}. A part that
    was left out because it held nothing ("empty") comes back as soon as it holds something."""
    held = selection.get("removed")
    return {str(name): how for name, how in held.items() if how in ("part", "empty")} if isinstance(held, dict) else {}


def plain(nodes) -> str:
    """The words of some nodes, in one line (plain of report_sheet.js)."""
    def words(node):
        if isinstance(node, str):
            return node
        if isinstance(node, dict):
            return node.get("long", "")
        text = "".join(map(words, node[2]))
        return f" {text} " if node[0] in ("div", "p", "td", "th", "tr", "dt", "dd") else text
    return re.sub(r"\s+", " ", "".join(map(words, nodes))).strip()


def printed_words(node) -> str:
    """Every word of a node that is printed, those of a drawing too (printedWords of report_sheet.js)."""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        return re.sub(r"<title[^>]*>[^<]*</title>|<[^>]*>", " ", node["svg"]) if "svg" in node else node["long"]
    return "" if "fr-screen" in node[1].get("class", "").split() else " " + " ".join(map(printed_words, node[2])) + " "


LOOKS_OF_TEXT = "bisr"      # bold, italic, small; regular, where the place itself is bold


def runs_of(nodes) -> list:
    """The words of some nodes as runs, [[text, looks]]: looks holds b, i and s for bold,
    italic and small, and r for regular words in a bold place. A block begins a line of its own. (runsOf of report_sheet.js.)"""
    out, breaks = [], [False]

    def put(text, looks):
        if text:
            if breaks[0] and out:
                text = "\n" + text
            breaks[0] = False
            if out and out[-1][1] == looks:
                out[-1][0] += text
            else:
                out.append([text, looks])

    def walk(node, looks):
        if isinstance(node, (str, dict)):
            put(node if isinstance(node, str) else node.get("long", ""), looks)
            return
        block = node[0] in ("div", "p")
        more = {"b"} if node[0] == "b" else {"i"} if node[0] == "i" else {
            x for x, name in (("s", "fr-small"), ("r", "fr-regular")) if name in node[1].get("class", "").split()}
        breaks[0] = breaks[0] or block
        for child in node[2]:
            walk(child, "".join(x for x in LOOKS_OF_TEXT if x in set(looks) | more))
        breaks[0] = breaks[0] or block
    for node in nodes:
        walk(node, "")
    return out


def run_nodes(runs) -> list:
    """The nodes of runs: what runs_of reads."""
    out = []
    for text, looks in runs:
        node = text
        for look, tag, attributes in (("r", "span", {"class": "fr-regular"}), ("s", "span", {"class": "fr-small"}), ("i", "i", {}), ("b", "b", {})):
            node = [tag, attributes, [node]] if look in looks else node
        out.append(node)
    return out


def said_in(runs) -> str:
    """The words of runs, for a comparison: without looks, each gap one space."""
    return re.sub(r"\s+", " ", "".join(text for text, _looks in runs)).strip()


def clean_runs(runs) -> list | None:
    """Runs from a file that comes from outside: texts, and the looks of LOOKS_OF_TEXT."""
    if not isinstance(runs, list) or not all(isinstance(r, list) and len(r) == 2 and isinstance(r[0], str) and isinstance(r[1], str) for r in runs):
        return None
    return [[text, "".join(x for x in LOOKS_OF_TEXT if x in looks)] for text, looks in runs]


def edits_of(selection) -> dict:
    """What the reader wrote over a text of the final report: {name of the text: {was: the
    original it stood for, is: the text of the reader}}, both as runs."""
    held, out = selection.get("edits"), {}
    for name, one in (held.items() if isinstance(held, dict) else ()):
        was, now = (clean_runs(one.get(k)) for k in ("was", "is")) if isinstance(one, dict) else (None, None)
        if was is not None and now is not None:
            out[str(name)] = {"was": was, "is": now}
    return out


def looks_of(selection) -> dict:
    """The bold and italic of what the reader typed: {name of the text: runs}."""
    held = selection.get("looks")
    made = {str(name): clean_runs(runs) for name, runs in held.items()} if isinstance(held, dict) else {}
    return {name: runs for name, runs in made.items() if runs is not None}


def sheet(manifest, model, said) -> list:
    """The page: the tree that whole() gives."""
    return whole(manifest, model, said)["page"]


def whole(manifest, model, said) -> dict:
    """{page: the tree, parts: {name: {title, holds}}, removed: [name], texts: {name: runs},
    waiting: [name], lost: [name], sources: text}: the page, what of it can
    be left out by its name, with how many included rows it holds (None: it holds nothing), and
    what of this page the reader left out (said.removed, removed_of). `model` is what final_report.final_model() gives; `said` holds
    what the reader drew: {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, order: {blocks, rows}, the order the reader
    gave the parts, the drawings and the rows (order_of)}. The head, the failed checks, the line of
    the reviewer and the small print keep their places.

    What is left out is absent with its heading. A row that is left out is absent wherever the
    page would name it; its table keeps it included. A failed check (stays, report_final.tsv)
    and the last line of the foot are never left out.

    Every text but those two and what a selection that no longer matches says has a name (data-text)
    and can be written over (said.edits, edits_of): the reader signs, so that holds for measured values
    too. `texts` holds the originals. An edit is applied while its original is the one it was written
    over; where that has changed the page prints the original of today and says that an edit waits
    for a choice (`waiting`). `lost`: the edits of texts this page does not have.

    The small print explains the abbreviations that occur on this page. `sources`: the sources
    that were consulted and are not printed; the tab Files says them."""
    final, labels = manifest.get("final") or {}, manifest.get("labels") or {}
    words = set(manifest.get("words") or {})
    specs = {t["id"]: t for t in manifest["tables"]}
    of = {s["table"]: s for s in model["sections"]}
    parts, cells = final.get("sections") or [], final.get("cells") or {}
    choice = {c["table"]: c for c in model["choices"]}
    signed = model["signed"]
    order = said.get("order") or {"blocks": [], "rows": {}}
    chosen_tablets = said.get("tablets") or {"parts": {}, "rows": {}}
    tablet_column = (manifest.get("tablets") or {}).get("column")
    told_tablets = {}    # {part: [[(tablet, level, switched on)] of each row]}
    blocks = []          # [(name, node)]: the parts and drawings that can be moved, in the standard order
    full = {}            # {name of a block: (its title, whether it holds anything)}
    taken = set()
    asked, named, removed = said.get("removed") or {}, {}, []
    edits, looks, texts, waiting = said.get("edits") or {}, said.get("looks") or {}, {}, []

    def text(name, tag, attributes, nodes_):
        """A node whose words the reader can write over, by its name."""
        texts[name] = runs_of(nodes_)
        out, one = dict(attributes, **{"data-text": name}), edits.get(name)
        if one and said_in(one["was"]) != said_in(texts[name]):
            waiting.append(name)
        elif one:
            out["class"] = " ".join([c for c in out.get("class", "").split() if c not in ("fr-blank", "fr-line")] + ["fr-edited"])
            nodes_ = run_nodes(one["is"])
        return [tag, out, nodes_]

    def typed(name, words_):
        """What the reader typed, with its bold and italic while the words are the same."""
        runs = looks.get(name)
        return run_nodes(runs) if runs and "".join(t for t, _l in runs) == words_ else [words_]

    def goes(name, title, holds=True):
        """Whether the reader left out the part of this name. `holds`: whether it holds anything."""
        named[name] = {"title": title, "holds": bool(holds)}
        out = asked.get(name) == "part" or asked.get(name) == "empty" and not holds
        if out and name not in removed:
            removed.append(name)
        return out

    def in_order(name, groups):
        """The groups of lines ([(name, [line])]) of a part, as the reader put them."""
        held = dict(groups)
        return [line for key in arranged([key for key, _lines in groups], order["rows"].get(name)) for line in held[key]]

    def word(name):
        return labels.get(name) or ""

    def getter(table, row):
        at = {c["name"]: i for i, c in enumerate(of[table]["columns"])}
        return lambda name: str(row.get("tier") or "") if name == TIER else row["cells"][at[name]] if name in at else None

    def row_goes(table, row, get):
        """Whether the reader left out an included row, by the words of its cells."""
        said_ = cells.get(table) or {}
        which = next((w for w in ("summary", "row") if said_.get(w)), None)
        return goes(f"row:{table}|{row['key']}", plain(nodes(table, which, 0, get)) if which else f"{specs[table]['title']}: {row['key']}")

    def rows_of(part, every=False):
        """The included rows of a part that the reader did not leave out: [(table, row, get)];
        with `every` those as well."""
        out = []
        for held in part["tables"]:
            for row in (of.get(held["table"]) or {"rows": []})["rows"]:
                get = getter(held["table"], row)
                if all(table_view.passes(f, get(column) or "") for column, f in held["filters"].items()) and (every or not row_goes(held["table"], row, get)):
                    out.append((held["table"], row, get))
        return out

    def none_of(part):
        """What a line without a row says: rows are included below, or none is."""
        below = [p for p in parts if part["below"] and p["id"] == part["below"]]
        return part["none_met"] if below and rows_of(below[0]) else word("final_none")

    def emptied(part):
        """Whether the reader left out every row a part held: then it goes with its heading."""
        return bool(rows_of(part, True)) and not rows_of(part)

    def beside(table):
        return [text(f"beside:{table}", "p", {"class": "fr-small", "data-beside": table}, cell_nodes(c["pieces"], lambda _n: None, {}, words))
                for c in (cells.get(table) or {}).get("beside") or []]

    def input_note(part):
        """What a line says of what its tool was given (input_notes.py)."""
        return [["div", {"class": "fr-small", "data-input-note": part["id"]}, [words_]] for words_ in part.get("notes") or []]

    def nodes(table, which, n, get, keep=None):
        styles = (specs[table].get("form") or {}).get("styles") or {}
        return cell_nodes(cells[table][which][n]["pieces"], get, styles, words, manifest.get("tablets"), labels, keep) or [["span", {"class": "fr-small"}, [word("not_given")]]]

    def note(table, row):
        return [["span", {"class": "fr-label"}, [word("interpretation") + ": "]],
                ["span", {"class": "fr-typed"}, typed(f"{table}|{row['key']}", row["interpretation"])]] if row.get("interpretation") else None

    def heading(name, title, under=""):
        return ["div", {"class": "fr-heading"}, [text(f"{name}:title", "h2", {}, [title])] + ([text(f"{name}:under", "span", {"class": "fr-under"}, [under])] if under else [])]

    def follows(tables):
        """Where the columns that follow the chosen row are of another row."""
        out = []
        for table in tables:
            other = (of.get(table) or {}).get("columns_of")
            if other and other["table"] in choice and choice[other["table"]]["key"] != other["key"]:
                out.append(text(f"follows:{table}", "p", {"class": "fr-small", "data-follows": table}, [filled(specs[other["table"]]["form"]["labels"]["follows_columns"], key=other["key"])]))
        return out

    def figure(d, inside=False):
        under = "".join(f". {t}" for t in d["said"]) + (f". {d['caption']}" if d["caption"] else "")
        return ["figure", dict({"class": "fr-drawing", "data-drawing-of": d["id"]}, **({"data-cut": f"block:{DRAWING}{d['id']}"} if inside else {})), [
            {"svg": d["svg"]}, text(f"drawing:{d['id']}", "figcaption", {}, [["b", {}, [d["title"]]], under])]]

    # The chosen hypothesis, where the reader included it.
    copies_part = next((p for p in parts if p["kind"] == "karyotype"), None)
    chosen, chosen_row = None, None
    if copies_part:
        table = copies_part["tables"][0]["table"]
        chosen = choice.get(table)
        chosen_row = next((x for x in rows_of(copies_part) if chosen and x[1]["key"] == chosen["key"]), None)
    made = final.get("copies") or {"words": {}, "circles": {}, "blank": None}
    told = made["words"].get(chosen["key"]) if chosen_row else None

    # ---- the head
    page = [["header", {"class": "fr-head"}, [
        ["div", {}, [text("brand", "div", {"class": "fr-brand"}, [word("final_brand")]), text("title", "h1", {}, [word("final_title")])]],
        ["dl", {"class": "fr-fields"}, [
            ["div", {"data-field": f["id"], "data-cut": f"field:{f['id']}"}, [text(f"field:{f['id']}:label", "dt", {}, [f["label"]]), text(f"field:{f['id']}", "dd", {"class": "" if f["text"] else "fr-blank"}, [f["text"] or ""])]]
            for f in final.get("field") or [{"id": "case", "label": word("final_case"), "text": manifest["case"]}] if not goes(f"field:{f['id']}", f["label"])]]]]]
    for kind, box, tag, attribute in (("quality", "fr-quality", "span", "data-figure"), ("always", "fr-always", "p", "data-always")):
        stand = [a for a in final.get(kind) or [] if a.get("stays") or not goes(f"{kind}:{a['id']}", a["label"])]
        if stand:
            page.append(["div", {"class": box}, [[tag, dict({attribute: a["id"]}, **({} if a.get("stays") else {"data-cut": f"{kind}:{a['id']}"})),
                                                  (lambda inside, a=a, kind=kind: inside if a.get("stays") else [text(f"{kind}:{a['id']}", "span", {}, inside)])(
                                                      [a["label"] + " ", ["b", {}, [a["text"]]]] if kind == "quality" else [["b", {}, [a["label"] + ": "]], a["text"]])] for a in stand]])
    wrong = []
    wrong += [filled(word("final_missing"), **m) for m in model["missing"]]
    wrong += [filled(word("final_changed"), **c) for c in model["changed"]]
    wrong += [filled(specs[n["of"]]["form"]["labels"]["not_chosen"], **n) for n in model["not_chosen"]]
    warned = len(page)

    def warnings(wrong):
        """The box of what no longer matches, before the circle; asked once every text has its name."""
        wrong = [t for t in wrong if not goes(f"warning:{t}", t)]
        return [["ul", {"class": "fr-warning", "role": "alert"}, [["li", {"data-cut": f"warning:{t}"}, [t]] for t in wrong]]] if wrong else []

    # ---- the circle beside the summary
    ring = (made["circles"].get(chosen["key"]) if chosen_row else None) or made["blank"]
    caption = []
    if told:
        figures = [f"{c['label'].lower()} {c['text']}" for c in chosen["cards"] if c["name"] in (final.get("circle_cards") or [])]
        caption = [["b", {}, [told["count"]]], "".join(f" · {f}" for f in figures)]
    elif copies_part:
        caption = [word("final_no_karyotype")]
    left = ["div", {"class": "fr-circle"}, [
        ["div", {"class": "fr-ring"}, ([{"svg": ring}] if ring else []) + [
            ["div", {"class": "fr-diagnosis"}, [
                text("diagnosis:label", "div", {"class": "fr-label"}, [word("final_diagnosis")]),
                ["div", {"id": "final-diagnosis", "class": "fr-said" if signed["diagnosis"] else "fr-said fr-open"},
                 typed("diagnosis", signed["diagnosis"]) if signed["diagnosis"] else [word("final_diagnosis_open")]]]]]],
        ] + ([] if goes("caption:circle", plain(caption)) else [["p", {"class": "fr-caption", "data-cut": "caption:circle"}, [text("caption:circle", "span", {}, caption)]]])]
    lines = []
    for part in parts:
        if part["kind"] != "summary":
            continue
        listed, apart = [], False      # apart: its rows stand here only, each with its own text
        for table, row, get in rows_of(part):
            if copies_part and table == copies_part["tables"][0]["table"]:
                if told and row["key"] == chosen["key"]:
                    listed.append([["b", {}, [told["head"]]], ["span", {"class": "fr-small"}, [" " + told["summary"]]]])
                continue
            taken.add((table, row["key"]))
            one = nodes(table, "summary", 0, get)
            gap = ((said.get("gaps") or {}).get(table) or {}).get(row["key"])
            one += [["div", {"class": "fr-small", "data-gap-of": row["key"]}, [gap]]] if gap else []
            # A finding that no other part prints keeps what the reader wrote of it.
            alone = not any(p["kind"] != "summary" and any(t["table"] == table for t in p["tables"]) for p in parts)
            apart = apart or alone
            listed.append([["div", {"class": "fr-one", "data-table": table, "data-key": row["key"]}, [text(f"cell:{table}|{row['key']}:summary", "div", {}, one)]]]
                          + ([["div", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]}, note(table, row)]] if note(table, row) else [])
                          if alone else one)
        if emptied(part) and not listed:
            continue
        nothing = not listed and none_of(part) == word("final_none")
        if (listed or part["empty"]) and not goes(f"line:{part['id']}", part["title"], not nothing):
            lines.append((part["id"], [["tr", {"data-part": part["id"], "data-cut": f"line:{part['id']}"}, [text(f"line:{part['id']}:title", "th", {"scope": "row"}, [part["title"]]),
                (lambda inside: ["td", {}, inside] if apart else text(f"line:{part['id']}", "td", {}, inside))(joined(listed, "; ") + input_note(part) if listed else [none_of(part)])]]]))
    right = [["div", {"class": "fr-summary", "data-cut": "summary:lines"}, [
        heading("summary", word("final_summary")), ["table", {}, [["tbody", {"data-rows": "summary"}, in_order("summary", lines)]]]]]]
    blocks.append(("summary", ["div", {"class": "fr-two", "data-block": "summary"}, [left] + (right if lines and not goes("summary:lines", word("final_summary")) else [])]))

    # ---- copy number: the strip, the karyotype, the genes
    strip = next((d for d in said.get("drawings") or [] if d["id"] == "genome"), None)
    moved_out = bool(strip) and (not copies_part or DRAWING + "genome" in order["blocks"])      # moved out of the part
    if copies_part:
        shown = strip and not goes(f"block:{DRAWING}genome", strip["title"]) if not moved_out else False
        body = [figure(strip, True)] if shown else [] if strip or goes("copies:strip", word("final_no_strip"), False) else [["p", {"class": "fr-small", "data-strip": "none", "data-cut": "copies:strip"}, [text("copies:strip", "span", {}, [word("final_no_strip")])]]]
        words_of = [] if goes("copies:changes", word("final_no_karyotype"), told) else [["p", {"class": "fr-small", "data-cut": "copies:changes"}, [text("copies:changes", "span", {}, [word("final_no_karyotype")])]]]
        if told:
            taken.add((chosen_row[0], chosen_row[1]["key"]))
            words_of = [] if goes("copies:changes", told["head"]) else [["p", {"data-cut": "copies:changes"}, [text("copies:changes", "span", {}, [["b", {}, [told["head"] + ": " + told["changes"] + "."]]] + ([" " + told["parent"][:1].upper() + told["parent"][1:] + "."] if told["parent"] else []))]]]
        for part in parts:
            if part["kind"] != "drivers":
                continue
            by, written = {}, []
            for table, row, get in rows_of(part):
                taken.add((table, row["key"]))
                gene = nodes(table, "row", 0, get)
                by.setdefault((get("reading"), get("state")), []).append(
                    [["span", {"class": "fr-gene", "data-table": table, "data-key": row["key"]}, [text(f"cell:{table}|{row['key']}", "span", {}, gene)]]])
                if note(table, row):
                    written.append(["div", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]}, gene + [" "] + note(table, row)])
            for (reading, state), genes in by.items():
                mark, name = "▼" if state == "loss" else "▲", f"copies:{reading}|{state}"
                if goes(name, f"{mark} {reading}"):
                    continue
                words_of.append(["p", {"class": f"fr-driver fr-{'loss' if state == 'loss' else 'gain'}", "data-cut": name},
                                 [text(name, "b", {}, [f"{mark} {reading}: "])] + joined(genes, ", ")])
            words_of += written
        right = nodes(chosen_row[0], "row", 0, chosen_row[2]) if told else []
        if right:
            right = [] if goes("copies:iscn", plain(right)) else [text("copies:iscn", "div", {}, right)]
        if told and note(*chosen_row[:2]):
            right.append(["div", {"class": "fr-note"}, note(*chosen_row[:2])])
        same = chosen and chosen["key"] == chosen["start"]
        own = specs[chosen["table"]]["form"]["labels"] if chosen else {}
        under = f"{own['chosen']}: {chosen['key']} ({own['chosen_start'] if same else filled(own['chosen_other'], start=chosen['start'])})" if chosen else ""
        full[copies_part["id"]] = word("final_copies"), bool(told or strip or any(rows_of(p) for p in parts if p["kind"] == "drivers"))
        blocks.append((copies_part["id"], ["section", {"class": "fr-part", "data-part": copies_part["id"], "data-block": copies_part["id"]}, [heading(f"block:{copies_part['id']}", word("final_copies"), under)] + body + [
            ["div", {"class": "fr-karyotype"}, [["div", {"class": "fr-words"}, words_of], ["div", dict({"class": "fr-iscn"}, **({"data-cut": "copies:iscn"} if right else {})), right]]]]
            + ([text("copies:rerun", "p", {"class": "fr-small"}, [filled(own["rerun"], key=chosen["key"])])] if chosen and not same and own.get("rerun") else [])]))

    # ---- the tables of the findings
    for part in parts:
        if part["kind"] != "table":
            continue
        listed = rows_of(part)
        if not listed and (not part["empty"] or emptied(part)):
            continue
        full[part["id"]] = part["title"], bool(listed)
        under = (final.get("under") or {}).get(part["id"]) or ""
        body = []
        if listed:
            columns = cells[part["tables"][0]["table"]]["row"]
            lines = []
            for table, row, get in listed:
                taken.add((table, row["key"]))
                lines.append((f"{table}|{row['key']}", []))
                put = lines[-1][1]
                put.append(["tr", {"data-table": table, "data-key": row["key"]},
                            [text(f"cell:{table}|{row['key']}:{c['heading']}", "td", {}, nodes(table, "row", n, get)) for n, c in enumerate(columns)]])
                keep = keeps(manifest.get("tablets"), chosen_tablets, part["id"], table, row["key"])
                for n, cell in enumerate(cells[table].get("under") or []):
                    inside = nodes(table, "under", n, get, keep)
                    bare = inside == [["div", {"class": "fr-tablets"}, []]]
                    put.append(["tr", {"class": "fr-below fr-bare" if bare else "fr-below", "data-under-of": table, "data-key": row["key"], "title": cell["about"]},
                                [["td", {"colspan": str(len(columns))}, inside]]])
                cell = get(tablet_column) if tablet_column else None
                if cell and cell not in words and cell.startswith("["):
                    told_tablets.setdefault(part["id"], []).append([(t["id"], t["level"], keep(t["id"])) for t in service_tablets.said_of(cell, manifest["tablets"], labels)])
                if note(table, row):
                    put.append(["tr", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]},
                                [["td", {"colspan": str(len(columns))}, note(table, row)]]])
            body = [["table", {"class": "fr-table"}, [
                ["thead", {}, [["tr", {}, [text(f"head:{part['id']}:{c['heading']}", "th", {"scope": "col", "title": c["about"]}, [c["heading"]]) for c in columns]]]],
                ["tbody", {"data-rows": part["id"]}, in_order(part["id"], lines)]]]] + follows([t["table"] for t in part["tables"]])
        blocks.append((part["id"], ["section", {"class": "fr-part", "data-part": part["id"], "data-block": part["id"]},
                                    [heading(f"block:{part['id']}", part["title"], under)] + (body or [text(f"block:{part['id']}:none", "p", {"class": "fr-small"}, [word("final_none_included")])])]))

    # ---- the included rows no part names, with the columns of their table
    rest = []
    for section in model["sections"]:
        rows = [r for r in section["rows"] if (section["table"], r["key"]) not in taken and not row_goes(section["table"], r, getter(section["table"], r))]
        if not rows:
            continue
        lines = []
        for row in rows:
            styles = (specs[section["table"]].get("form") or {}).get("styles")
            lines.append((f"{section['table']}|{row['key']}", [
                ["tr", {"data-table": section["table"], "data-key": row["key"]},
                 [text(f"cell:{section['table']}|{row['key']}:{c['name']}", "td", {}, [{"long": shown_as(styles, c["name"], cell)}]) for c, cell in zip(section["columns"], row["cells"])]]]
                + ([["tr", {"class": "fr-note", "data-note-of": section["table"], "data-key": row["key"]},
                     [["td", {"colspan": str(len(section["columns"]))}, note(section["table"], row)]]]] if note(section["table"], row) else [])))
        rest += [text(f"title:{section['table']}", "h3", {}, [section["title"]])] + beside(section["table"]) + [["table", {"class": "fr-table fr-wide"}, [
            ["thead", {}, [["tr", {}, [text(f"head:{section['table']}:{c['name']}", "th", {"scope": "col"}, [{"long": c["label"].replace("_", " ")}]) for c in section["columns"]]]]],
            ["tbody", {"data-rows": section["table"]}, in_order(section["table"], lines)]]]] + follows([section["table"]])
    if rest:
        full["other"] = word("final_other"), True
        blocks.append(("other", ["section", {"class": "fr-part", "data-part": "other", "data-block": "other"}, [heading("block:other", word("final_other"))] + rest]))

    # ---- the drawings, what the reader made of the case, the foot
    below = {name: [] for name, _node in blocks}        # the drawings under the last part that names their kind
    for d in said.get("drawings") or []:
        if d["id"] == "genome" and not moved_out:
            continue
        homes = [p["id"] for p in parts if p["id"] in below and any(d["id"] == k or k.endswith(":") and d["id"].startswith(k) for k in p.get("drawings") or [])]
        home = max(homes, key=list(below).index) if homes else list(below)[-1]
        full[DRAWING + d["id"]] = d["title"], True
        below[home].append((DRAWING + d["id"], ["section", {"class": "fr-part fr-picture", "data-part": "drawings", "data-block": DRAWING + d["id"]}, [figure(d)]]))
    blocks = [one for name, node in blocks for one in [(name, node)] + below[name]]
    full["interpretation"] = word("case_interpretation"), True      # an empty one is not printed, and stands on the screen to be written into
    blocks.append(("interpretation", ["section", {"class": "fr-part" if model["case_interpretation"] else "fr-part fr-screen", "data-part": "interpretation", "data-block": "interpretation"}, [
        heading("block:interpretation", word("case_interpretation")),
        ["p", {"id": "case-interpretation", "class": "fr-said" if model["case_interpretation"] else "fr-said fr-open"},
         typed("case", model["case_interpretation"]) if model["case_interpretation"] else [word("final_no_interpretation")]]]]))
    held = dict(blocks)
    page += [held[name] for name in arranged([name for name, _node in blocks], order["blocks"]) if name not in full or not goes(f"block:{name}", *full[name])]

    def line_of(name):
        words_ = signed[name]
        return ["span", {"class": "fr-signed", "data-cut": f"foot:{name}"}, [text(f"foot:{name}", "b", {}, [word("final_" + name) + ": "]),
                                                 ["span", {"id": "final-" + name, "class": "" if words_ else "fr-line"}, typed(name, words_)]]]
    page.append(["footer", {"class": "fr-foot"}, [["div", {}, [line_of(n) for n in ("reviewer", "date") if not goes(f"foot:{n}", word("final_" + n))]], ["b", {}, [word("final_no_diagnosis")]]]])
    page[warned:warned] = warnings(wrong + [filled(word("final_edit_waits"), text=said_in(edits[name]["is"]), was=said_in(edits[name]["was"]), now=said_in(texts[name])) for name in waiting])

    def fine():
        """The small print: the abbreviations that occur on the page."""
        on_page = printed_words(["div", {}, page])
        held = [a for a in final.get("abbreviations") or [] if any(re.search(f"(^|[^A-Za-z0-9]){w}(?![A-Za-z0-9])", on_page) for w in a["words"])]
        if not held or goes("fine:abbreviations", word("final_abbreviations_title")):
            return []
        held = [["span", {"data-abbreviation": a["id"], "data-cut": f"abbr:{a['id']}"}, [text(f"abbr:{a['id']}", "span", {}, [f"{a['id']}, {a['meaning']}"])]]
                for a in held if not goes(f"abbr:{a['id']}", a["id"])]
        return [["div", {"class": "fr-fine"}, [["p", {"data-cut": "fine:abbreviations"}, [
            text("fine:abbreviations", "b", {}, [word("final_abbreviations_title") + ": "])] + joined([[h] for h in held], "; ") + ["."]]]]] if held else []
    page += fine()
    return {"page": ["article", {"class": "fr"}, page], "sources": not_printed(told_tablets, parts, manifest.get("tablets"), word), "parts": named, "removed": removed, "texts": texts, "waiting": waiting,
            "lost": [name for name in edits if name not in texts and not any(name.startswith(r) or r.startswith("row:") and r[4:] in name for r in removed)]}


# -------------------------------------------------------- the tree, as a page

def markup(node) -> str:
    """The tree as HTML."""
    from markupsafe import escape
    if isinstance(node, str):
        return str(escape(node))
    if isinstance(node, dict):
        if "svg" in node:
            return node["svg"]
        pieces, out = table_view.breakable(node["long"]), ""
        for n, piece in enumerate(pieces):
            if n and not pieces[n - 1][-1].isspace() and not piece[0].isspace():
                out += "<wbr>"
            out += str(escape(piece))
        return out
    tag, attributes, children = node
    held = "".join(f' {name}="{escape(value)}"' for name, value in attributes.items() if value != "")
    return f"<{tag}{held}>" + "".join(markup(c) for c in children) + f"</{tag}>"
