#!/usr/bin/env python3
"""
known_places.py

Places of the genome where a junction is known not to be what it seems: an
inherited difference between the reference and most people, or a piece that
the reference lacks. A panel block may name a table of them (key
known_places); the words of the table then stand beside every junction that
lies at such a place, in the column known_place.

Nothing is filtered: neither the words nor what the table says of the event
change a call, a name, the dictionary's tier or a view.

The table (tab-separated; lines beginning with # are notes)
-----------------------------------------------------------
  kind      junction   both ends of the junction lie in the two ranges, in
                       either order
            one_end    one end, whichever, lies in the first range, and no row
                       of kind junction holds for the junction. The second
                       range is empty
            mobile_element  the first range is a whole element that copies itself
                       to other places, from its first to its last base; one end
                       lies in it and the other outside, whatever the partner.
                       Two rows for an element: the one with the event "not said"
                       gives the words of every such junction; the one with "no"
                       those of a junction where the reads show that the whole
                       element was inserted (bin/mobile_elements.py)
  chrom_a, start_a, end_a, chrom_b, start_b, end_b
            the ranges. The middle of a range is the end as measured; a range
            reaches to each side of it by junction_tolerance_bp of the
            panel's evidence rules at most. Not so for a mobile element, which is
            as long as it is; an end mobile_element_gap_bp beside it lies in it
  sv_type   what the junction describes (DEL, DUP, INV, INS, TRA), read as
            bin/type_breakends_by_orientation.py reads a row; any for all
  normals   in how many of how many normals the place was found ("3 of 3"),
            written by bin/derive_known_place_normals.py; not counted where
            the words do not need it. A normal counts from min_molecules reads
            of the panel's evidence rules on
  normals_any  the same where one read is enough. Where it is more than normals, the
            words give both numbers
  event     whether a junction there is an event at all
            yes        it is one: an inherited difference is a deletion too
            no         it is none: the reads run through in one piece on another
                       reference, or the difference is of another kind. For a
                       row of kind junction only. Where every read of the
                       junction bears it out (bin/junctions_on_hg38.py) the
                       report says so in the place of the tier and keeps the
                       dictionary's tier beside it; else the tier stays
                       (assets/report_event_columns.tsv)
            not said   the row cannot tell. A row of kind one_end always says
                       this, since a true event can end at the same place
  words     what is printed; {normals} stands for the cell normals, and for
            normals_any behind it where that is another number
  basis     where the words come from. Not printed

The first row that holds gives the words (column known_place) and what is said
of the event (column known_place_event): first the rows of kind junction, then those
of a mobile element, then those of one end. Where the reads show a mobile element that
was inserted whole, the column says so in the words of INSERTED.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import type_breakends_by_orientation as breakends

__version__ = "0.3.0"

COLUMN = "known_place"
EVENT_COLUMN = "known_place_event"
ADDED = (COLUMN, EVENT_COLUMN)
COLUMNS = ["kind", "chrom_a", "start_a", "end_a", "chrom_b", "start_b", "end_b", "sv_type", "normals", "normals_any", "event", "words", "basis"]
EVENTS = ("yes", "no", "not said")
KINDS = ("junction", "one_end", "mobile_element")
INSERTED = "no, the element was inserted"      # known_place_event of a mobile element that stands whole at the partner
TYPES = ("DEL", "DUP", "INV", "INS", "TRA", "any")
NOT_COUNTED = "not counted"
COUNT = re.compile(r"\{normals\}( normals)?")


class PlaceError(Exception):
    pass


def _range(row, end, tolerance, where):
    chrom, start, stop = (row[f"{part}_{end}"].strip() for part in ("chrom", "start", "end"))
    if not (chrom or start or stop):
        return None
    try:
        start, stop = int(start), int(stop)
    except ValueError:
        raise PlaceError(f"{where}: end {end}: start and end are whole numbers") from None
    if not chrom or start < 1 or stop < start:
        raise PlaceError(f"{where}: end {end} is no range")
    if tolerance is not None and stop - start > 2 * tolerance:
        raise PlaceError(f"{where}: end {end} reaches more than {tolerance} bp to a side (junction_tolerance_bp)")
    return chrom, start, stop


def read_rows(path):
    """(the lines before the header, the rows as they stand)."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    notes = [ln for ln in lines if ln.startswith("#")]
    rows = csv.DictReader([ln for ln in lines if ln.strip() and not ln.startswith("#")], delimiter="\t")
    if rows.fieldnames != COLUMNS:
        raise PlaceError(f"{path}: the columns are {', '.join(COLUMNS)}")
    return notes, list(rows)


def _printed(row):
    """The words of a row with the count of the normals; that with one read as well where it is another one."""
    more = "" if row["normals_any"] == row["normals"] else f" ({row['normals_any']} where one read is enough)"
    return COUNT.sub(lambda m: row["normals"] + (m.group(1) or "") + more, row["words"])


def load(path, tolerance, beside=0):
    """[place]: the rows of the table, checked, each with its ranges `a` and
    `b` (None for a row of one end) and its words as they are printed. `beside`:
    how far beside a mobile element an end still lies in it."""
    out, elements = [], {}
    for number, row in enumerate(read_rows(path)[1], start=1):
        where = f"{path}, row {number}"
        if None in row or None in row.values():
            raise PlaceError(f"{where}: not {len(COLUMNS)} cells")
        if row["kind"] not in KINDS:
            raise PlaceError(f"{where}: kind is {' or '.join(KINDS)}")
        if row["sv_type"] not in TYPES:
            raise PlaceError(f"{where}: sv_type is one of {', '.join(TYPES)}")
        mobile = row["kind"] == "mobile_element"
        a, b = (_range(row, end, None if mobile else tolerance, where) for end in "ab")
        if a is None or (b is None) != (row["kind"] != "junction"):
            raise PlaceError(f"{where}: a junction has two ends in this table, the other kinds have the first alone")
        if row["event"] not in EVENTS:
            raise PlaceError(f"{where}: event is one of {', '.join(EVENTS)}")
        if row["kind"] == "one_end" and row["event"] != "not said":
            raise PlaceError(f"{where}: one end alone never says whether there is an event (event: not said)")
        if mobile and (row["event"] == "yes" or row["event"] in elements.setdefault(a, {})):
            raise PlaceError(f"{where}: a mobile element has one row that says no and one that says not said")
        if not row["words"].strip() or not row["basis"].strip():
            raise PlaceError(f"{where}: words and basis are stated")
        if "{normals}" in row["words"] and not (" of " in row["normals"] and " of " in row["normals_any"]):
            raise PlaceError(f"{where}: the words name the normals and none were counted (bin/derive_known_place_normals.py)")
        place = dict(row, a=a, b=b, printed=_printed(row))
        if mobile:
            place["a"] = (a[0], a[1] - beside, a[2] + beside)
            elements[a][row["event"]] = place
        out.append(place)
    for a, two in elements.items():
        if set(two) != {"no", "not said"}:
            raise PlaceError(f"{path}: the mobile element at {a[0]}:{a[1]}-{a[2]} has one row that says no and one that says not said")
        two["not said"].update(element=a, whole=two["no"]["printed"])
    return out


def _lies(end, place):
    return place is not None and end[0] == place[0] and place[1] <= end[1] <= place[2]


def _ends(row):
    try:
        return [(row[f"chrom_{e}"], int(row[f"pos_{e}"])) for e in "ab"]
    except (KeyError, TypeError, ValueError):
        return None


def element_of(places, row):
    """(place, chromosome of the partner, its position) of a junction with one end in a mobile
    element of the table and the other outside, or None."""
    ends, place = _ends(row), place_of(places, row)
    if place is None or "element" not in place:
        return None
    return (place, *next(x for x in ends if not _lies(x, place["a"])))


def place_of(places, row):
    """The place a row of the annotated junction table lies at, or None."""
    ends = _ends(row)
    if ends is None:
        return None
    what = breakends.row_class(row.get("sv_type"), row.get("chrom_a"), row.get("chrom_b"), row.get("strands"))
    fits = [p for p in places if p["sv_type"] in ("any", what)]
    for p in fits:
        if p["b"] and any(_lies(x, p["a"]) and _lies(y, p["b"]) for x, y in (ends, ends[::-1])):
            return p
    for p in fits:
        if "element" in p and sum(_lies(x, p["a"]) for x in ends) == 1:
            return p
    return next((p for p in fits if p["kind"] == "one_end" and any(_lies(x, p["a"]) for x in ends)), None)


def cells(places, row):
    """{column: cell} of the two columns a row gains; both empty at no known place."""
    place = place_of(places, row)
    return {COLUMN: place["printed"], EVENT_COLUMN: place["event"]} if place else dict.fromkeys(ADDED, "")


def words(places, row):
    """The words for a row of the annotated junction table, or ''."""
    return cells(places, row)[COLUMN]
