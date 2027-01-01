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
  assets/report_final_arcs.tsv       the rearrangements drawn in the circle of page 1

The software writes no diagnosis: the page prints what the reader typed, and
says that it is to be entered where nothing was typed.
"""

from __future__ import annotations

import json
import math
import re

import report_config
import service_tablets
import risk_group
import signature_rows
import table_view

SECTIONS_FILE = "report_final_sections.tsv"
CELLS_FILE = "report_final_cells.tsv"
WORDS_FILE = "report_karyotype_words.tsv"
ABBREVIATIONS_FILE = "report_abbreviations.tsv"
ARCS_FILE = "report_final_arcs.tsv"
# Before the name of a drawing, where it stands among the parts of the page.
DRAWING = "drawing:"
SECTION_COLUMNS = ["section", "order", "kind", "title", "tables", "empty", "below", "none_met", "drawings", "about"]
CELL_COLUMNS = ["table", "part", "order", "heading", "said", "about"]
WORD_COLUMNS = ["change", "words", "about"]
ABBREVIATION_COLUMNS = ["abbreviation", "order", "words", "meaning", "about"]
ARC_COLUMNS = ["table", "chrom_a", "place_a", "chrom_b", "place_b", "name", "about"]
CIRCLES = ("copies", "rearrangements", "none")      # what stands around the final diagnosis
KINDS = ("summary", "risk", "karyotype", "drivers", "table", "signatures")
WITHOUT_TABLE = ("risk", "signatures")               # the parts whose rows are in the manifest and in no table
PARTS = ("row", "summary", "beside", "under", "group")
LOOKS = {"*": "strong", "_": "gene", "~": "small", "-": "line", "%": "tablets"}
IN_BRACES = re.compile(r"\{([^{}]+)\}")
LENGTH = "length"      # {column:length}: a number of bases, said in kb or Mb
FULL_STOP = re.compile(r"\.+$")
NAMES_LISTED = re.compile(r"\b([A-Z][A-Za-z0-9.-]*),(?=[A-Z])")      # names in a list without a space
TIER = "reader_tier"
DRIVER_COLUMNS = ["reading", "state"]
CHANGES = [f"{kind}.{scope}" for kind in ("loss", "gain", "one parent") for scope in ("whole", "arm", "part")]
NAMED = "summary."                                  # before a change, as the summary names it
WORDS = CHANGES + [NAMED + c for c in CHANGES] + ["copies.none", "copies.one", "copies.several", "chromosomes", "head", "normal",
                                                  "summary_normal", "summary_most", "summary_more", "summary_level_unsaid"]
TITLE = 60                                          # the letters of a title a notice names a part by
SCOPES = ("whole", "arm", "part")                   # the order in which the summary names the changes


class SheetError(report_config.ConfigError):
    pass


# ------------------------------------------------------------ the asset tables

def names_in(piece) -> list:
    """The columns a piece of a cell reads."""
    out = []
    for inside in IN_BRACES.findall(piece):
        out += [n.rstrip("#") for n in re.split(r"[/+]", inside.partition(":")[0]) if not n.startswith('"')]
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


def pieces_of(said) -> list:
    """The pieces of a cell, joined by |, each with its look."""
    return [{"look": LOOKS.get(piece[:1], "text"), "text": piece[1:] if piece[:1] in LOOKS else piece} for piece in said.split("|")]


def read_arcs(path, known) -> dict:
    """The tables whose included rows are drawn as arcs: {table: {ends: [[chromosome, place], ...]
    as columns, name: pieces}}; none where the folder of assets has no such table."""
    out = {}
    for row in report_config.read_asset(path, ARC_COLUMNS) if path.is_file() else []:
        if row["table"] not in known or row["table"] in out:
            raise SheetError(f"{ARCS_FILE}, {row['table']}: a table of report_tables.tsv, once")
        out[row["table"]] = {"ends": [[row["chrom_a"], row["place_a"]], [row["chrom_b"], row["place_b"]]], "name": pieces_of(row["name"])}
    return out


def read(assets, tables, columns) -> dict | None:
    """The parts, cells and words from the asset tables: {sections, cells,
    columns, words, abbreviations, arcs}; None where the folder of assets has none. `columns` gives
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
        if (row["tables"] == report_config.NONE) != (row["kind"] in WITHOUT_TABLE):
            raise SheetError(f"{where}: a part of the kind {' or '.join(WITHOUT_TABLE)} holds no table, and any other holds one")
        for one in row["tables"].split(";") if row["kind"] not in WITHOUT_TABLE else ():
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
        if row["part"] == "group":
            filters = report_config.parse_filter(row["said"], where)
            needed.setdefault(row["table"], []).extend(filters)
            cells.setdefault(row["table"], {}).setdefault("group", []).append({"order": report_config.whole(row["order"], f"{where}, order"), "heading": row["heading"], "about": row["about"], "filters": filters})
            continue
        pieces = pieces_of(row["said"])
        needed.setdefault(row["table"], []).extend(n for piece in pieces for n in names_in(piece["text"]) if n != TIER)
        cells.setdefault(row["table"], {}).setdefault(row["part"], []).append({
            "order": report_config.whole(row["order"], f"{where}, order"),
            "heading": "" if row["heading"] == report_config.NONE else row["heading"], "about": row["about"], "pieces": pieces})
    for of in cells.values():
        for part in of.values():
            part.sort(key=lambda c: c["order"])
            for cell in part:
                del cell["order"]
    arcs_of = read_arcs(assets / ARCS_FILE, known)
    for table, of in arcs_of.items():
        needed.setdefault(table, []).extend([c for end in of["ends"] for c in end] + [n for piece in of["name"] for n in names_in(piece["text"])])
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
        if section["kind"] == "table" and len({tuple(g["heading"] for g in cells.get(t["table"], {}).get("group") or []) for t in section["tables"]}) > 1:
            raise SheetError(f"{SECTIONS_FILE}, {section['id']}: its tables have not the same groups in {CELLS_FILE}")
    words = {r["change"]: r["words"] for r in report_config.read_asset(files[2], WORD_COLUMNS)}
    absent = [w for w in WORDS if w not in words]
    if absent:
        raise SheetError(f"{WORDS_FILE}: no row {', '.join(absent)}")
    return {"sections": [{k: v for k, v in s.items() if k != "order"} for s in sections],
            "cells": cells, "columns": needed, "words": words, "abbreviations": read_abbreviations(assets / ABBREVIATIONS_FILE), "arcs": arcs_of}


# ------------------------------------------- the hypotheses, in words and drawn

def leave_out(sheet, table, away):
    """Takes columns out of the page for one case: what a cell says of them is not said."""
    if table in sheet["columns"]:
        sheet["columns"][table] = [n for n in sheet["columns"][table] if n not in away]
    for cells in (sheet["cells"].get(table) or {}).values():
        for cell in cells:
            if "pieces" in cell:
                cell["pieces"] = [p for p in cell["pieces"] if not away & set(names_in(p["text"]))]


def filled(wording, **values) -> str:
    for name, value in values.items():
        wording = wording.replace("{" + name + "}", str(value))
    return wording


def short(chrom) -> str:
    return re.sub(r"^chr", "", str(chrom))


def in_words(record, words) -> dict:
    """The changes of one hypothesis in words, from its karyotype record:
    {head, changes, parent, count, names, summary}. `names`: what the summary names, whole
    chromosomes and arms first and up to summary_most of them, the rest counted. A change
    has a name of its own for a number of copies where the words have a row
    summary.CHANGE.COPIES (monosomy, trisomy)."""
    terms = {t.get("label"): t.get("sequence_based") or "" for t in record.get("iscn_terms_of_changes") or []}
    listed, parent, named = [], [], []
    for a in record.get("abnormalities") or []:
        scope = "part" if a["scope"] == "part of arm" else a["scope"]
        name = f"{a['kind']}.{scope}"
        if name not in words:
            continue
        n = int(a["total_copies"])
        copies = words["copies.none" if n == 0 else "copies.one" if n == 1 else "copies.several"]
        band = terms.get(a["label"], "").partition("(")[0].strip() or short(a["chrom"]) + ("" if a["arm"] == "whole" else a["arm"])
        of = {"chrom": short(a["chrom"]), "arm": a["arm"], "band": band, "copies": filled(copies, n=n)}
        text = filled(words[name], **of)
        named.append((SCOPES.index(scope), filled(words.get(f"{NAMED}{name}.{n}") or words[NAMED + name], **of)))
        (parent if a["kind"] == "one parent" else listed).append(text)
    level = str(record.get("class") or "").partition(",")[0].strip()
    level = "" if "chromosomes" in level else level
    count = filled(words["chromosomes"], n=record["chromosomes"])
    head = filled(words["head"], level=level[:1].upper() + level[1:], count=count) if level else count
    most, names = int(words["summary_most"]), [text for _scope, text in sorted(named, key=lambda x: x[0])]
    first = ", ".join(names[:most]) + (" " + filled(words["summary_more"], n=len(names) - most) if len(names) > most else "") if names else words["summary_normal"]
    said = [level.lower()] if level and level.lower() != words["summary_level_unsaid"] else []
    return {"head": head, "changes": ", ".join(listed) if listed or parent else words["normal"],
            "parent": ", ".join(parent), "count": count, "names": first[:1].upper() + first[1:], "summary": ", ".join(said + [count])}


# The circle of page 1, in units of its drawing (400 across): the ring of the chromosomes, the
# ring of the copies inside it, and the edge the arcs of the rearrangements start from.
CHROMOSOMES, COPIES, NAMES, EDGE = (170, 160), (155, 147, 145), 184, 143


def ring_part(a, b, outer, inner, colour) -> str:
    """A piece of a ring, from one angle to another (clockwise from the top)."""
    def at(angle, radius):
        return f"{200 + radius * math.sin(angle):.1f} {200 - radius * math.cos(angle):.1f}"
    large = 1 if b - a > math.pi else 0
    return (f'<path fill="{colour}" d="M{at(a, outer)}A{outer} {outer} 0 {large} 1 {at(b, outer)}'
            f'L{at(b, inner)}A{inner} {inner} 0 {large} 0 {at(a, inner)}Z"/>')


def layout_of(chroms) -> dict:
    """Where each chromosome lies on the circle: {name: [first angle, width]}."""
    gap, out, start = 0.022, {}, 0.011
    turn, total = 2 * math.pi - len(chroms) * gap, sum(c["length"] for c in chroms)
    for c in chroms:
        out[c["name"]] = [start, c["length"] / total * turn]
        start += out[c["name"]][1] + gap
    return out


def circle(chroms, changes, rules) -> str:
    """The circle of the chromosomes; a change has the colour of its copies on the inner ring.
    Without changes (None, not an empty list) that ring is not drawn: an empty one reads as no change."""
    out, at = [], layout_of(chroms)
    for c in chroms:
        start, width = at[c["name"]]
        out.append(ring_part(start, start + width, *CHROMOSOMES, "#AEB7C0") + ("" if changes is None else ring_part(start, start + width, *COPIES[:2], "#EDF0F2")))
        own = [x for x in changes or [] if x["chrom"] == c["name"]]
        for x in own:
            a = start + min(x["start"], c["length"]) / c["length"] * width
            b = max(start + min(x["end"], c["length"]) / c["length"] * width, a + 0.035)
            out.append(ring_part(a, b, COPIES[0], COPIES[2], rules["copies"]["one parent" if x["kind"] == "one parent" else str(min(6, x["copies"]))]))
        x, y = 200 + NAMES * math.sin(start + width / 2), 200 - NAMES * math.cos(start + width / 2)
        out.append(f'<text x="{x:.1f}" y="{y + 4.8:.1f}" text-anchor="middle" font-size="13.5" '
                   f'font-weight="{700 if own else 400}" fill="{"#17212B" if own else "#46535F"}">{short(c["name"])}</text>')
    return ('<svg viewBox="0 0 400 400" role="img" aria-label="The chromosomes in a circle' + ("" if changes is None else ", with the changes of copy number") + '">'
            + "".join(out) + "</svg>")


def copies(asset, records, chroms, rules, others=None) -> dict:
    """What the final report says and draws of each hypothesis, from the
    karyotype records: {words: {hypothesis: ...}, circles: {hypothesis: svg},
    blank: the circle without the ring of the copies, places: what an end of a rearrangement is placed by}. A Y chromosome is drawn where the sex
    chromosomes of the record name it. `others`: the chromosomes of the other reference, on
    which the rearrangements lie. places holds chroms, {chromosome: [[length, centromere] on the reference of the
    circle, then on the other]}, layouts with and without Y, and with_y, the hypotheses drawn with it. arc_colours: the colours of the rearrangements
    (report_drawing_rules.tsv, colour.arc_N), in their order."""
    out = {"words": {}, "circles": {}, "blank": None, "places": None, "arc_colours": []}
    drawn = chroms is not None and rules is not None
    if drawn:
        no_y = [c for c in chroms if short(c["name"]) != "Y"]
        out["blank"] = circle(no_y, None, rules)
        out["arc_colours"] = [colour for name, colour in sorted((rules.get("colour") or {}).items()) if name.startswith("arc_")]
        there = {c["name"]: c for c in others or []}
        out["places"] = {"chroms": {c["name"]: [[of["length"], list(of["centromere"])] for of in (c, there[c["name"]])] for c in chroms if c["name"] in there},
                         "layouts": {"without": layout_of(no_y), "with": layout_of(chroms)}, "with_y": []}
    for path in records:
        record = json.loads(path.read_text())
        key = str(record["hypothesis"])
        out["words"][key] = in_words(record, asset["words"])
        if drawn:
            has_y = "Y" in str(record.get("sex_chromosomes") or "")
            out["places"]["with_y"] += [key] if has_y else []
            out["circles"][key] = circle(chroms if has_y else no_y, [
                {"chrom": a["chrom"], "start": int(a["start"]), "end": int(a["end"]), "kind": a["kind"], "copies": int(a["total_copies"])}
                for a in record.get("abnormalities") or [] if a["kind"] in ("loss", "gain", "one parent")], rules)
    return out


def angle_of(places, layout, chrom, position):
    """The angle of an end of a rearrangement on the circle, or None: it lies on the other
    reference, and is placed by its share of the arm (angleOf of report_sheet.js)."""
    if position is None or chrom not in layout or chrom not in places["chroms"]:
        return None
    (length, (c0, c1)), (own, (o0, o1)) = places["chroms"][chrom]
    if position <= o0:
        there = position / max(1, o0) * c0
    elif position >= o1:
        there = c1 + (position - o1) / max(1, own - o1) * (length - c1)
    else:
        there = c0 + (position - o0) / max(1, o1 - o0) * (c1 - c0)
    start, width = layout[chrom]
    return start + min(1, there / length) * width


def arcs(events, reach) -> str:
    """The arcs of the rearrangements, in the band between the inner ring and the text in the
    middle, which ends at `reach`: the longest deepest, each at a depth of its own, none flatter
    than what can be seen. events: [{key, a, b, colour, hollow}] (arcs of report_sheet.js)."""
    made, deepest = [], max(8, EDGE - reach - 5)
    step, depth = min(5, (deepest - 8) / max(1, len(events) - 1)), None

    def way(e):
        d = e["b"] - e["a"]
        return d - 2 * math.pi if d > math.pi else d + 2 * math.pi if d < -math.pi else d
    for e in sorted(events, key=lambda e: -abs(way(e))):
        d, a = way(e), e["a"]
        depth = min(deepest, 16 + abs(d) * 9) if depth is None else max(8, min(depth - step, 16 + abs(d) * 9))
        if abs(d) < 0.06:                       # two ends in one place: wide enough to be seen
            a, d = a + d / 2 - 0.03, 0.06
        path = "L".join(f"{200 + r * math.sin(a + d * n / 40):.1f} {200 - r * math.cos(a + d * n / 40):.1f}"
                        for n in range(41) for r in [EDGE - depth * max(0.0, math.sin(math.pi * n / 40)) ** 0.55])
        made.append(f'<g data-arc="{e["key"]}"><path d="M{path}" fill="none" stroke="{e["colour"]}" stroke-width="2.6"{" stroke-dasharray=" + chr(34) + "7 3" + chr(34) if e["hollow"] else ""}/>'
                    + "".join(f'<circle cx="{200 + EDGE * math.sin(q):.1f}" cy="{200 - EDGE * math.cos(q):.1f}" r="3.6" fill="{"#FFFFFF" if e["hollow"] else e["colour"]}" stroke="{e["colour"]}" stroke-width="1.4"/>'
                              for q in (a, a + d)) + "</g>")
    return "".join(made)


# The size of a letter as a share of the type size, bold: narrow, wide, capital, any other.
NARROW, WIDE = set("iIjlrtf.,;:'|!()[]/- "), set("mwMW%@")      # a letter from U+1100 on is wide too
MILLIMETRES, POINTS = 73, 73 / 25.4 * 72 / 400           # the circle on paper, and points to a unit of it
OPEN_SIZE = 8.5                                          # the words that stand where no diagnosis is written


def fitted(text, largest=10.5) -> dict:
    """How the words in the middle fit into the circle: {size: points, width: points, reach: units,
    fits}. A long diagnosis gets smaller type down to 8 points, then more lines, and the arcs keep to
    what is left of the band; one that fills the circle comes down to 7. One that is longer still
    (fits: no) stands under the circle. (fitted of report_sheet.js.)"""
    def wide(word):
        return sum(0.34 if c in NARROW else 1.0 if c in WIDE or c >= "\u1100" else 0.78 if c != c.lower() else 0.61 for c in word)

    def lines(size, width):
        count = 0
        for line in text.split("\n"):
            room, count = width, count + 1
            for word in line.split(" "):
                w = wide(word) * size
                if w > room and room < width:
                    room, count = width, count + 1
                while w > width:                # a word longer than a line breaks
                    w, count = w - (width - size), count + 1
                room -= w + wide(" ") * size
        return count
    for size, reach in [(s, 104) for s in (10.5, 10, 9.5, 9, 8.5, 8)] + [(8, r) for r in (112, 120, 128)] + [(7.5, 128), (7, 128)]:
        if size > largest:
            continue
        for n in range(1, 40):
            half, radius = (11 + n * size * 1.25) / 2, reach * POINTS
            width = 2 * math.sqrt(max(0, radius * radius - half * half)) - wide(" ") * size
            if width < 70:
                break
            if lines(size, width) <= n:
                return {"size": size, "width": width, "reach": reach, "fits": True}
    return {"size": 8, "width": MILLIMETRES / 25.4 * 72, "reach": 104, "fits": False}


# -------------------------------------------------------- the page, as a tree

WORDS_INSIDE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+|[A-Z]{2,}")
LEAD = re.compile(r"^[\s,;:/–-]+")


def size_words(text) -> str:
    """A number of bases in words: one decimal from a thousand and from a million on
    (sizeWords of report_sheet.js). The exact number stands on the tab."""
    t = str(text).strip()
    if not re.fullmatch(r"[0-9]+", t):
        return str(text)
    n = int(t)
    for least, unit in ((1_000_000, "Mb"), (1_000, "kb")):
        if n >= least:
            tenths = (n * 10 + least // 2) // least
            return f"{thousands(tenths // 10)}{f'.{tenths % 10}' if tenths % 10 else ''} {unit}"
    return f"{n} base{'' if n == 1 else 's'}"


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
                if name.startswith('"'):      # words of its own, where no column before states anything
                    text = name.strip('"')
                    break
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
        if rest == LENGTH:
            return size_words(text)
        if rest:
            one, _, many = rest.partition(":")
            return f"{thousands(text)} {one if text == '1' else many}"
        return NAMES_LISTED.sub(r"\1, ", thousands(text))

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
        # The comma or dash before the first piece goes; the sign of a value stays.
        text = IN_BRACES.sub(lambda _m: next(put), piece["text"] if out else LEAD.sub("", piece["text"]))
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


def circle_of(selection) -> dict:
    """What the reader chose of the circles: {circle: what stands around the final diagnosis, or
    None for the starting choice; big: whether the large circle is printed, or None}."""
    held, big = selection.get("circle"), selection.get("big_circle")
    return {"circle": held if held in CIRCLES else None, "big": big if isinstance(big, bool) else None}


NO_COPIES, HAS_ARCS = re.compile(r'<svg[^>]*\sdata-copy-number="none"'), re.compile(r'<svg[^>]*\sdata-events="[1-9]')

BESIDE = 50         # percent: drawings up to this size stand side by side


def size_of(manifest, own, name) -> int:
    """The size of a drawing in percent of the width of the page: the reader's, or the one it
    starts with (final.sizes). (sizeOf of report_sheet.js.)"""
    sizes = (manifest.get("final") or {}).get("sizes") or {"least": 100, "of": {}}
    held = own if isinstance(own, (int, float)) and not isinstance(own, bool) else sizes["of"].get(name, 100)
    return int(min(100, max(sizes["least"], held)))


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


def copies_in(d) -> bool:
    """Whether a drawing of copy number holds copy numbers: report_drawings.js writes on one that
    was made without any that it has none, for its dots or its ring would be plain grey. (copiesIn of report_sheet.js.)"""
    return not NO_COPIES.match(d["svg"])


def arcs_in(d) -> bool:
    """Whether a drawing holds rearrangements, which it shows without copy numbers too. (arcsIn of report_sheet.js.)"""
    return bool(HAS_ARCS.match(d["svg"]))


def sheet(manifest, model, said) -> list:
    """The page: the tree that whole() gives."""
    return whole(manifest, model, said)["page"]


def whole(manifest, model, said) -> dict:
    """{page: the tree, parts: {name: {title, holds}}, removed: [name], texts: {name: runs},
    waiting: [name], lost: [name], sources: text, circle: name, big: yes or no}: the page, what of it can
    be left out by its name, with how many included rows it holds (None: it holds nothing), and
    what of this page the reader left out (said.removed, removed_of). `model` is what final_report.final_model() gives; `said` holds
    what the reader drew: {drawings: [{id, title, said, caption, size, svg}], gaps: {table: {key: text}}, order: {blocks, rows}, the order the reader
    gave the parts, the drawings and the rows (order_of)}. The head, the failed checks, the line of
    the reviewer and the small print keep their places.

    What is left out is absent with its heading. A row that is left out is absent wherever the
    page would name it; its table keeps it included. A failed check (stays, report_final.tsv)
    and the last line of the foot are never left out.

    Every text but those two and what a selection that no longer matches says has a name (data-text)
    and can be written over (said.edits, edits_of): the reader signs, so that holds for measured values
    too. `texts` holds the originals. An edit is applied while its original is the one it was written
    over; where that has changed the page prints the original of today, and the edit waits for a
    choice (`waiting`). `others`: the included rows that belong to another choice than the one
    this page is printed for (not_chosen of the model), each with its name (said_of_others). `notices`:
    [{kind, said, name, part}], what the reader is to know and the page does not say: an edit that waits
    (its name, and the part it stands in), the drawing of the genome or the karyotype that is not
    there, a circle or another drawing that is not printed, or printed without copy number, because it has
    none (it would be plain grey, which reads as no change), and how a rerun follows the choice. The screen says them above the page, the command line in its log. `lost`: the edits of texts this page does not have; `elsewhere`: those of
    the texts of a signature that stands on its tab only.

    The small print explains the abbreviations that occur on this page. `sources`: the sources
    that were consulted and are not printed; the tab Files says them.

    `circle`: what stands around the final diagnosis (said.circle, else the rearrangements where
    one is included, else the copy number); it stays the choice of the reader where the circle is not printed.
    `withheld`: the included drawings that are not printed because they have no copy number. `big`: whether the large circle is printed (said.big,
    else where page 1 does not hold the rearrangements)."""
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

    def grouped(part, columns, lines, met):
        """The lines of a part in the reader's order, under the heading of their group."""
        groups = cells[part["tables"][0]["table"]].get("group") or []
        out = [] if groups else in_order(part["id"], lines)
        for n, group in enumerate(groups):
            mine = in_order(part["id"], [(key, line) for key, line in lines if met[key] == n])
            if mine:
                out += [["tr", {"class": "fr-group"}, [text(f"group:{part['id']}:{group['heading']}", "th", {"colspan": str(columns), "scope": "colgroup", "title": group["about"]}, [group["heading"]])]]] + mine
        return out

    def word(name):
        return labels.get(name) or ""

    def getter(table, row):
        at = {name: i for i, name in enumerate(specs[table]["final_columns"])}
        return lambda name: str(row.get("tier") or "") if name == TIER else row["cells"][at[name]] if name in at else None

    def name_of(table, row, get):
        """A row by the words of its cells."""
        said_ = cells.get(table) or {}
        which = next((w for w in ("summary", "row") if said_.get(w)), None)
        return plain(nodes(table, which, 0, get)) if which else f"{specs[table]['title']}: {row['key']}"

    def row_goes(table, row, get):
        """Whether the reader left out an included row."""
        return goes(f"row:{table}|{row['key']}", name_of(table, row, get))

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

    def arc_name(pieces, get):
        """The name of an event under the circle; a piece whose words the name holds already is left out."""
        out = []
        for piece in pieces:
            one = cell_nodes([piece], get, {}, words)
            rest = [w for w in re.split(r"[\s,;:/–()-]+", plain(one)) if w]
            if one and not (out and all(w in plain(out) for w in rest)):
                out += [", "] + one if out else one
        return out

    def note(table, row):
        return [["span", {"class": "fr-label"}, [word("interpretation") + ": "]],
                ["span", {"class": "fr-typed"}, typed(f"{table}|{row['key']}", row["interpretation"])]] if row.get("interpretation") else None

    def heading(name, title, under=""):
        return ["div", {"class": "fr-heading"}, [text(f"{name}:title", "h2", {}, [title])] + ([text(f"{name}:under", "span", {"class": "fr-under"}, [under])] if under else [])]

    def follows(tables, printed, label="follows_printed"):
        """Where printed columns that follow the chosen row are of another row: one sentence, which the
        reader can neither write over nor leave out. `printed`: whether a column of a table is printed.
        The summary holds the chosen row as well, so there the sentence names the table (follows_in_summary)."""
        out = []
        for table in dict.fromkeys(tables):
            other = (of.get(table) or {}).get("columns_of")
            if other and other["table"] in choice and choice[other["table"]]["key"] != other["key"] and any(printed(table, c) for c in specs[table]["following"]["columns"]):
                own_ = specs[other["table"]]["form"]["labels"]
                said_ = [filled(own_.get(label) or own_["follows_columns"], key=other["key"], chosen=choice[other["table"]]["key"], title=specs[table]["title"])]
                if said_ not in [node[2] for node in out]:
                    out.append(["p", {"class": "fr-small", "data-follows": table}, said_])
        return out

    def in_cells(*which):
        """Whether the cells of these parts read a column of a table."""
        return lambda table, column: any(column in names_in(piece["text"]) for w in which for c in (cells.get(table) or {}).get(w) or [] for piece in c["pieces"])

    def sized(d, name, attributes):
        """What holds a drawing, at the size of the drawing; small ones stand side by side."""
        size = size_of(manifest, d.get("size"), d["id"])
        return dict({"class": name + (" fr-beside" if size <= BESIDE else ""), "data-size": str(size)}, **({"style": f"width: {size}%"} if size < 100 else {}), **attributes)

    def figure(d, inside=False):
        said = d["said"] + ([d["caption"]] if d["caption"] else [])
        under = "".join(f". {FULL_STOP.sub('.' if i == len(said) - 1 else '', t)}" for i, t in enumerate(said))
        held = {"data-drawing-of": d["id"]}
        bare = [] if copies_in(d) else [["p", {"class": "fr-caption", "data-only-arcs": d["id"]}, [word("final_only_arcs")]]]
        return ["figure", sized(d, "fr-drawing", dict(held, **{"data-cut": f"block:{DRAWING}{d['id']}"})) if inside else dict({"class": "fr-drawing"}, **held), [
            {"svg": d["svg"]}, *bare, text(f"drawing:{d['id']}", "figcaption", {}, [["b", {}, [d["title"]]], under])]]

    # A drawing of copy number that has none is not printed, unless it shows rearrangements too.
    drawings = [d for d in said.get("drawings") or [] if copies_in(d) or arcs_in(d)]
    bare_ones = [d for d in said.get("drawings") or [] if not copies_in(d)]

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

    # ---- the circle beside the summary
    places, met = made.get("places"), {}      # met: {(table, key): (place in the list of all included, angles, name, left out)}
    layout = places["layouts"]["with" if chosen_row and chosen["key"] in places["with_y"] else "without"] if places else {}
    for part in parts:
        for table, row, get in rows_of(part, True) if part["kind"] == "summary" and places else []:
            of_arc = (final.get("arcs") or {}).get(table)
            if of_arc and (table, row["key"]) not in met:
                ends = [angle_of(places, layout, get(chrom), table_view.to_number(get(place))) for chrom, place in of_arc["ends"]]
                if None not in ends:
                    met[(table, row["key"])] = len(met), ends, arc_name(of_arc["name"], get), row_goes(table, row, get)
    mode = said.get("circle") or ("rearrangements" if any(not out for _n, _ends, _name, out in met.values()) else "copies")
    events, under_circle = [], []
    for (table, key), (n, ends, name, out) in met.items() if mode == "rearrangements" else ():
        if out or goes(f"arc:{table}|{key}", plain(name)):
            continue
        colours = final["arc_colours"]
        colour, hollow = (colours[n % len(colours)], n >= len(colours)) if n < 2 * len(colours) else ("#5B6773", True)
        events.append({"key": f"{table}|{key}".replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;"), "a": ends[0], "b": ends[1], "colour": colour, "hollow": hollow})
        under_circle.append(["p", {"class": "fr-arc", "data-cut": f"arc:{table}|{key}"}, [
            ["span", {"class": "fr-dot", "style": f"border-color:{colour}" + ("" if hollow else f";background:{colour}")}, []], text(f"arc:{table}|{key}", "span", {}, name)]])
    size = fitted(signed["diagnosis"]) if signed["diagnosis"] else fitted(word("final_diagnosis_open"), OPEN_SIZE)
    # Without the copies of the chosen hypothesis the circle holds the rearrangements alone, or is not printed.
    coloured = made["circles"].get(chosen["key"]) if chosen_row else None
    ring = None if mode == "none" else coloured or (made["blank"] if events else None)
    uncoloured = mode != "none" and not coloured and bool(made["blank"])
    ring = ring.replace("</svg>", arcs(events, size["reach"]) + "</svg>") if ring else None
    caption = []
    if told:
        figures = [f"{c['label'].lower()} {c['text']}" for c in chosen["cards"] if c["name"] in (final.get("circle_cards") or [])]
        caption = [["b", {}, [told["count"]]], "".join(f" · {f}" for f in figures)]
    left = ["div", {"class": "fr-circle"}, [
        ["div", {"class": "fr-ring" if size["fits"] else "fr-ring fr-under"}, ([{"svg": ring}] if ring else []) + [
            ["div", {"class": "fr-diagnosis"}, [
                text("diagnosis:label", "div", {"class": "fr-label"}, [word("final_diagnosis")]),
                ["div", {"id": "final-diagnosis", "class": "fr-said" if signed["diagnosis"] else "fr-said fr-open",
                         "style": f"font-size:{size['size']:g}pt;max-width:{size['width']:.1f}pt" if ring else ""},
                 typed("diagnosis", signed["diagnosis"]) if signed["diagnosis"] else [word("final_diagnosis_open")]]]]]],
        ] + under_circle + ([["p", {"class": "fr-caption", "data-only-arcs": "page"}, [word("final_only_arcs")]]] if uncoloured and ring else []) + ([] if mode == "none" or not caption or goes("caption:circle", plain(caption)) else [["p", {"class": "fr-caption", "data-cut": "caption:circle"}, [text("caption:circle", "span", {}, caption)]]])]
    lines, in_lines = [], []       # in_lines: the tables whose rows a line of the summary names
    for part in parts:
        if part["kind"] != "summary":
            continue
        listed, apart = [], False      # apart: its rows stand here only, each with its own text
        for table, row, get in rows_of(part):
            if copies_part and table == copies_part["tables"][0]["table"]:
                if told and row["key"] == chosen["key"]:
                    listed.append([["b", {}, [told["names"]]], ", " + told["summary"]])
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
            in_lines += [table for table, _row, _get in rows_of(part)]
            lines.append((part["id"], [["tr", {"data-part": part["id"], "data-cut": f"line:{part['id']}"}, [text(f"line:{part['id']}:title", "th", {"scope": "row"}, [part["title"]]),
                (lambda inside: ["td", {}, inside] if apart else text(f"line:{part['id']}", "td", {}, inside))(joined(listed, "; ") + input_note(part) if listed else [none_of(part)])]]]))
    right = [["div", {"class": "fr-summary", "data-cut": "summary:lines"}, [
        heading("summary", word("final_summary")), ["table", {}, [["tbody", {"data-rows": "summary"}, in_order("summary", lines)]]]] + follows(in_lines, in_cells("summary"), "follows_in_summary")]]
    blocks.append(("summary", ["div", {"class": "fr-two" if ring else "fr-two fr-no-circle", "data-block": "summary"}, [left] + (right if lines and not goes("summary:lines", word("final_summary")) else [])]))

    # ---- the card of the risk group, where the reader included it
    for part in [p for p in parts if p["kind"] == "risk"]:
        for one in model.get("risk") or []:
            risk, name = manifest["risk"], f"{risk_group.TABLE}|{one['key']}"
            t, now = risk["texts"], risk["by"][one["of"]]
            title = filled(t["title"], disease=risk["disease"])
            if goes(f"row:{name}", title):
                continue
            full[part["id"]] = title, True

            def put(of, tag, attributes, words_, name=name):
                return text(f"cell:{name}:{of}", tag, attributes, [words_])
            listed = [x for state in (risk_group.FOUND, risk_group.UNREAD) for x in now["lesions"] if x["state"] == state]
            absent = "; ".join(x["words"] for x in now["lesions"] if x["state"] == risk_group.ABSENT)
            inside = [["p", {}, [put("group", "b", {}, now["results"]["group"])] + ([" ", put("double_hit", "b", {}, filled(t["double_hit"], n=str(len(now["criteria"]))))] if now["double_hit"] else [])
                       + [" ", put("cells", "span", {}, now["results"]["cells"])]]]
            inside += [put("rule", "p", {}, f"{t['rule']}: {now['rule']}. {t['reference']}: {now['reference']}")] if now["rule"] else []
            inside += [put(f"added{n}", "p", {}, words_) for n, words_ in enumerate(now["added"])]
            inside += [["table", {"class": "fr-table"}, [
                ["thead", {}, [["tr", {}, [put(f"head_{h}", "th", {"scope": "col"}, t[h]) for h in ("lesion", "read_as", "evidence")]]]],
                ["tbody", {}, [["tr", {"data-lesion": x["lesion"]}, [put(f"{x['lesion']}:words", "td", {}, x["words"]), put(f"{x['lesion']}:state", "td", {}, t["found" if x["state"] == risk_group.FOUND else "unread"]),
                                                                    put(f"{x['lesion']}:said", "td", {}, x["said"])]] for x in listed]]]]] if listed else [put("none", "p", {}, t["none_found"])]
            inside += [put("absent", "p", {"class": "fr-small"}, f"{t['absent'][:1].upper()}{t['absent'][1:]}: {absent}.")] if absent else []
            inside += [put(f"note{n}", "p", {"class": "fr-small"}, words_) for n, words_ in enumerate([risk["legend"], f"{risk['material']} {risk['time_point']}"] + risk["always"] + ([now["read_under"]] if now["read_under"] else []))]
            blocks.append((part["id"], ["section", {"class": "fr-part", "data-part": part["id"], "data-block": part["id"]}, [
                heading(f"block:{part['id']}", title), ["div", {"class": "fr-risk", "data-cut": f"row:{name}"}, inside]]]))

    # ---- copy number: the strip, the karyotype, the genes
    strip = next((d for d in drawings if d["id"] == "genome"), None)
    moved_out = bool(strip) and (not copies_part or DRAWING + "genome" in order["blocks"])      # moved out of the part
    if copies_part:
        shown = strip and not goes(f"block:{DRAWING}genome", strip["title"]) if not moved_out else False
        body, words_of = [figure(strip, True)] if shown else [], []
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
        blocks.append((copies_part["id"], ["section", {"class": "fr-part", "data-part": copies_part["id"], "data-block": copies_part["id"]}, [heading(f"block:{copies_part['id']}", word("final_copies"), under)] + body + ([
            ["div", {"class": "fr-karyotype"}, [["div", {"class": "fr-words"}, words_of], ["div", dict({"class": "fr-iscn"}, **({"data-cut": "copies:iscn"} if right else {})), right]]]]
            if words_of or right else [])]))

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
            lines, met_group = [], {}
            for table, row, get in listed:
                taken.add((table, row["key"]))
                # the first group whose condition the row meets, else the last
                groups = cells[table].get("group") or []
                met_group[f"{table}|{row['key']}"] = next((n for n, g in enumerate(groups) if all(table_view.passes(f, get(c) or "") for c, f in g["filters"].items())), len(groups) - 1)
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
                ["tbody", {"data-rows": part["id"]}, grouped(part, len(columns), lines, met_group)]]]] + follows([table for table, _row, _get in listed], in_cells("row", "under"))
            # what must be read with the rows of one of its tables
            body += [said_ for table in dict.fromkeys(table for table, _row, _get in listed) for said_ in beside(table)]
        blocks.append((part["id"], ["section", {"class": "fr-part", "data-part": part["id"], "data-block": part["id"]},
                                    [heading(f"block:{part['id']}", part["title"], under)] + (body or [text(f"block:{part['id']}:none", "p", {"class": "fr-small"}, [word("final_none_included")])])]))

    # ---- the included signatures of the methylation tool
    sigs = (manifest.get("tool_pictures") or {}).get("signatures") or {"rows": []}
    for part in parts:
        if part["kind"] != "signatures":
            continue
        by, own = {r["key"]: r for r in sigs["rows"]}, []
        for one in model.get("signatures") or []:
            if not goes(f"row:{signature_rows.TABLE}|{one['key']}", by[one["key"]]["title"]):
                own.append(one["key"])
        if not own:
            continue
        w, table = sigs["words"], signature_rows.TABLE
        full[part["id"]] = part["title"], True

        def small(words_):
            return ["span", {"class": "fr-small"}, [words_]]

        def put(f, tag="span", attributes=None):
            """A field of a signature (signature_rows.resolved)."""
            inside = [f["original"]] if f["original"] else []
            if f["name"] in edits and not f["edited"] and not f["waiting"]:      # a cutoff that is no number
                texts[f["name"]] = runs_of(inside)
                return [tag, dict(attributes or {}, **{"data-text": f["name"]}), inside]
            return text(f["name"], tag, attributes or {}, inside)

        def around(wording, f):
            before, _, after = wording.partition("{value}")
            return [t for t in (before, put(f), after) if t]

        def cutoffs(r):
            age = [small(r["about"] + ": ")] if r["about"] else []
            said = [["div", {}, age + around(w["sig_at_least"], r["high"])]] if r["limit"] else [
                ["div", {}, age + around(w["sig_low"], r["low"])], ["div", {}, age + around(w["sig_high"], r["high"])]]
            return said + ([["div", {"class": "fr-small"}, [w["sig_reader_cutoff"] + " " + (filled(w["sig_tools"], cutoffs=r["tools"]) if r["tools"] else w["sig_tools_none"])]]] if r["mine"] else [])

        heads, lines = ("signature", "reading", "score", "cutoffs", "meaning"), []
        for key in own:
            one = signature_rows.resolved(by[key], edits, w)
            shown = [["div", {}, [put(r["word"], "span", {"class": f"sig sig-{signature_rows.look_of(sigs, r)}"})] + ([small(" " + r["about"])] if r["about"] else [])] for r in one["readings"]]
            cuts = [node for r in one["readings"] if r["cut"] for node in cutoffs(dict(r, limit=one["limit"]))] or [small(w["sig_no_reading"])]
            says = [["div", {}, ([small(m["word"] + ": ")] if len(one["meanings"]) > 1 else []) + [put(m["field"])]] for m in one["meanings"]]
            under = [["div", {}, [["span", {"class": "fr-label"}, [w["sig_head_limits"] + ": "]], put(one["limits"])]]] if one["limits"]["runs"] else []
            shown += [["div", {"class": "fr-small", "data-of-word": key}, [put(f)]] for f in one["of_word"] if f["runs"]]
            under += [["div", {}, [put(f)]] for f in one["lines"] + [one["note"]] if f["runs"]]
            under += [["div", {}, [filled(w["sig_cutoffs_of"], basis=t)]] for t in dict.fromkeys(r["basis"] for r in one["readings"] if r["cut"] and not r["mine"] and r["basis"])]
            under += [["div", {}, [["span", {"class": "fr-label"}, [w["sig_head_source"] + ": "]], put(one["source"])]]] if one["source"]["runs"] else []
            lines.append((f"{table}|{key}", [
                ["tr", {"data-table": table, "data-key": key}, [["td", {}, [put(one["title"], "b")]], ["td", {}, shown], ["td", {}, [put(one["score"]), ["div", {"class": "fr-small"}, [put(one["place"])]]]], ["td", {}, cuts], ["td", {}, says]]]]
                + ([["tr", {"class": "fr-below", "data-under-of": table, "data-key": key}, [["td", {"colspan": str(len(heads)), "class": "fr-small"}, under]]]] if under else [])))
        blocks.append((part["id"], ["section", {"class": "fr-part", "data-part": part["id"], "data-block": part["id"]}, [
            heading(f"block:{part['id']}", part["title"], sigs["research"]),
            ["table", {"class": "fr-table fr-signatures"}, [
                ["thead", {}, [["tr", {}, [text(f"head:{part['id']}:{h}", "th", {"scope": "col"}, [w[f"sig_head_{h}"]]) for h in heads]]]],
                ["tbody", {"data-rows": part["id"]}, in_order(part["id"], lines)]]]]]))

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
            ["tbody", {"data-rows": section["table"]}, in_order(section["table"], lines)]]]] + follows([section["table"]], lambda _table, column, section=section: any(c["name"] == column for c in section["columns"]))
    if rest:
        full["other"] = word("final_other"), True
        blocks.append(("other", ["section", {"class": "fr-part", "data-part": "other", "data-block": "other"}, [heading("block:other", word("final_other"))] + rest]))

    # ---- the drawings, what the reader made of the case, the foot
    big = said["big"] if said.get("big") is not None else not events
    below = {name: [] for name, _node in blocks}        # the drawings under the last part that names their kind
    for d in drawings:
        if d["id"] == "genome" and not moved_out or d["id"] == "circle" and not big:
            continue
        homes = [p["id"] for p in parts if p["id"] in below and any(d["id"] == k or k[-1] in ":|" and d["id"].startswith(k) for k in p.get("drawings") or [])]
        home = max(homes, key=list(below).index) if homes else list(below)[-1]
        full[DRAWING + d["id"]] = d["title"], True
        below[home].append((DRAWING + d["id"], ["section", sized(d, "fr-part fr-picture", {"data-part": "drawings", "data-block": DRAWING + d["id"]}), [figure(d)]]))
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

    # ---- what the page does not say
    stands, there = {}, set()       # {name of a text: the titles of what it stands in}, and the parts of the copy number on the page

    def walk(node, within):
        if not isinstance(node, list):
            return
        at = node[1]
        block, table = at.get("data-block"), at.get("data-table") or at.get("data-under-of") or at.get("data-note-of")
        name = "block:" + block if block else at.get("data-cut") or (f"row:{table}|{at['data-key']}" if table and "data-key" in at else "")
        title = word("final_summary") if block == "summary" else (named.get(name) or {}).get("title")
        there.update(x for x in (at.get("data-cut"), at.get("data-drawing-of") and DRAWING + at["data-drawing-of"]) if x)
        within = within + [title] if title and title not in within else within
        if "data-text" in at:
            stands.setdefault(at["data-text"], within)
        for child in node[2]:
            walk(child, within)
    walk(["div", {}, page], [])
    waiting = [name for name in dict.fromkeys(waiting) if name in stands]
    notices = []
    for name in waiting:
        titles = [t if len(t) <= TITLE else t[:TITLE].rstrip() + "…" for t in stands[name][:1] + stands[name][1:][-1:]]
        notices.append({"kind": "waits", "name": name, "part": ": ".join(titles) or word("final_page_head"),
                        "said": filled(word("final_edit_waits"), text=said_in(edits[name]["is"]), was=said_in(edits[name]["was"]), now=said_in(texts[name]))})
    if uncoloured:
        why = "final_why_karyotype" if chosen and not chosen_row else "final_why_no_copies"
        notices.append({"kind": "circle", "name": "", "part": "", "said": filled(word("final_circle_arcs" if ring else "final_circle_out"), why=word(why))})
    withheld = []
    for d in bare_ones:
        if asked.get(f"block:{DRAWING}{d['id']}") == "part" or d["id"] == "circle" and not big:
            continue        # the reader left it out
        withheld += [] if arcs_in(d) else [d["id"]]
        notices.append({"kind": "drawing", "name": d["id"], "part": "", "said": filled(word("final_drawing_arcs" if arcs_in(d) else "final_drawing_out"), title=d["title"], why=word("final_why_no_copies"))})
    lacking = [lacks for lacks, held in (("final_no_strip", DRAWING + "genome" in there or "genome" in withheld), ("final_no_karyotype", bool(there & {"copies:changes", "copies:iscn"}))) if copies_part and not held]
    if lacking:
        notices.append({"kind": "lacking", "name": "", "part": "", "said": len(lacking) == 2 and word("final_no_strip_karyotype") or " ".join(word(lacks) for lacks in lacking)})
    if chosen and chosen["key"] != chosen["start"] and specs[chosen["table"]]["form"]["labels"].get("rerun"):
        notices.append({"kind": "rerun", "name": "", "part": "", "said": filled(specs[chosen["table"]]["form"]["labels"]["rerun"], key=chosen["key"])})
    elsewhere = [name for name in edits if name not in texts and any(name.startswith(signature_rows.name_of(r["key"], "")) for r in sigs["rows"])]
    others = [dict({k: n[k] for k in ("table", "key", "of", "belongs")}, name=name_of(n["table"], n, getter(n["table"], n))) for n in model["not_chosen"] if not n["excluded"]]
    return {"page": ["article", {"class": "fr"}, page], "others": others, "notices": notices, "elsewhere": elsewhere, "sources": not_printed(told_tablets, parts, manifest.get("tablets"), word), "circle": mode, "withheld": withheld, "big": big, "parts": named, "removed": removed, "texts": texts, "waiting": waiting,
            "lost": [name for name in edits if name not in texts and name not in elsewhere and not any(name.startswith(r) or r.startswith("row:") and r[4:] in name for r in removed)]}


def said_of_others(manifest, others) -> list:
    """What is said outside the page of the included rows that belong to another choice
    (`others` of whole): [{of, said, list, rows}], one for each table on which a row is
    chosen. The word for the choice is the label choice_word of that table."""
    general, specs, out = manifest.get("labels") or {}, {t["id"]: t for t in manifest["tables"]}, []
    for of in dict.fromkeys(n["of"] for n in others):
        rows = [n for n in others if n["of"] == of]
        choice = specs[of]["form"]["labels"]["choice_word"]
        out.append({"of": of, "rows": rows, "said": filled(general["final_others_one" if len(rows) == 1 else "final_others_many"], n=str(len(rows)), choice=choice),
                    "list": [filled(general["final_others_row"], name=n["name"], choice=choice, belongs=n["belongs"], title=specs[n["table"]]["title"]) for n in rows]})
    return out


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
