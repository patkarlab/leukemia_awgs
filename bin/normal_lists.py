#!/usr/bin/env python3
"""
normal_lists.py

What derive_normal_lists.py and mark_normal_lists.py share: the rules
(assets/normal_list_rules.tsv), the lists of what the normals of a panel carry,
how a row of a sample is matched with a place, and what is said of it.

The lists
---------
  junctions.tsv        both ends within junction_tolerance_bp of the evidence rules, and the type
  small_variants.tsv   the position and both alleles
  repeat_regions.tsv   insertions and deletions of repeated sequence: the stretch of the repeat
  segments.tsv         both edges and the copies
  low_regions.tsv      the regions of the panel that read low in a normal: chromosome, start and end
  hotspots.tsv         the changed reads of the normals at every hotspot
  short_read_list.tsv  the rows of the list that came from the short read assay

Each begins with its head: panel, version, number of normals, date, rules and the checksum of
its rows. The normals are numbers, 1 2 3; no list names a person or a sample.

The column `counts` holds what was counted in each normal, so that a list can be read without one of
them (a normal is never compared with itself) and a limit can change without new counting:

  1:5,3,40,38,0,no;2:0,0,31,30,0,.
     number : reads that show it forward, reverse : all reads forward, reverse, of the
     first two together the badly placed ones, and whether they are whole on GRCh38 (yes, no, . not looked at)

The columns seen_in, read_in, said and class are worked out from it for all normals together.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import re
from pathlib import Path
from statistics import median
from typing import NamedTuple

NUMBERS = ("seen_min_reads", "place_min_reads", "inherited_min_pct", "technical_max_pct", "technical_min_normals", "badly_placed_pct", "good_min_quality",
           "other_strand_pct", "receptor_same_base_bp", "insertion_length_pct", "repeat_min_bp", "homopolymer_min_bp", "segment_edge_bp", "limit_from_normals",
           "low_region_min_normals", "region_overlap_pct")
WORDS = ("common_labels", "seen", "not_listed", "common", "inherited", "technical", "not_settled", "low_calls", "low_in", "reads_low")
LIMIT = "limit_technical"
INHERITED, TECHNICAL, NOT_SETTLED = "inherited", "technical", "not_settled"
KEYS = {
    "junctions": ["chrom_a", "pos_a", "chrom_b", "pos_b", "sv_type", "sv_len", "known_pair"],
    "small_variants": ["Chr", "Start", "End", "Ref", "Alt", "Gene", "Filter"],
    "repeat_regions": ["chrom", "start", "end", "kind", "unit", "Gene", "Filter"],
    "segments": ["chrom", "start", "end", "total_copies", "minor_copies"],
    "low_regions": ["region", "chrom", "start", "end"],
}
NO_READS = ("segments", "low_regions")       # a normal has the place or not: no reads are counted
STRANDED = ("small_variants", "repeat_regions")
SAID = ["seen_in", "read_in", "said", "class", "counts"]
HEAD = ("panel", "version", "normals", "date", "rules", "rows", "checksum")


class ListError(Exception):
    pass


class Counts(NamedTuple):
    number: str
    forward: int
    reverse: int
    reads_forward: int
    reads_reverse: int
    badly_placed: int
    whole: str

    @property
    def reads(self):
        return self.forward + self.reverse

    @property
    def of(self):
        return self.reads_forward + self.reads_reverse


def table(path):
    """The rows of a table with notes before its header; gzip or not."""
    with (gzip.open if str(path).endswith(".gz") else open)(path, "rt", encoding="utf-8") as fh:
        yield from csv.DictReader((ln for ln in fh if ln.strip() and not ln.startswith("#")), delimiter="\t")


def load_rules(path):
    """({rule: number; limit_technical: number or None}, {name: words}). Anything missing, unknown or twice stops."""
    numbers, words = {}, {}
    for row in table(path):
        name, value = row["rule"].strip(), row["value"].strip()
        held = words if name in WORDS else numbers
        if name not in NUMBERS + WORDS + (LIMIT,) or name in held or not value:
            raise ListError(f"{Path(path).name}: rule {name!r} is unknown, empty or listed twice")
        if name == LIMIT and value == "none":
            numbers[name] = None
        elif held is numbers:
            if not value.isdigit():
                raise ListError(f"{Path(path).name}: rule {name} is not a whole number")
            numbers[name] = int(value)
        else:
            words[name] = value
    missing = [n for n in NUMBERS + (LIMIT,) if n not in numbers] + [n for n in WORDS if n not in words]
    if missing:
        raise ListError(f"{Path(path).name}: no rule {', '.join(missing)}")
    return numbers, words


# ------------------------------------------------------------- what is said of a place

def written(records):
    return ";".join(f"{r.number}:{r.forward},{r.reverse},{r.reads_forward},{r.reads_reverse},{r.badly_placed},{r.whole}" for r in records)


def read_counts(text):
    out = []
    for part in text.split(";"):
        number, _colon, rest = part.partition(":")
        cells = rest.split(",")
        if len(cells) != 6 or not number.isdigit():
            raise ListError(f"counts {text!r} cannot be read")
        out.append(Counts(number, *(int(c) for c in cells[:5]), cells[5]))
    return out


def having(records, rules):
    """The normals that have the place."""
    return [r for r in records if r.reads >= rules["seen_min_reads"]]


def looked_at(records, rules):
    """The normals the place was read in."""
    return [r for r in records if r.reads >= rules["seen_min_reads"] or r.of >= rules["place_min_reads"]]


def on_one_strand(r, rules):
    on, reads_on, reads_other = (r.forward, r.reads_forward, r.reads_reverse) if r.forward else (r.reverse, r.reads_reverse, r.reads_forward)
    return not (r.forward and r.reverse) and bool(on and reads_on and reads_other) and 100 * (1 - min(1, on / reads_on)) ** reads_other < rules["other_strand_pct"]


def class_of(records, rules, what, homopolymer=0):
    """inherited, technical or not_settled. `what` is the list: strands count for the two of small variants, and of a
    segment or a region there are no reads to say anything by. `homopolymer` is the length of a stretch of one repeated base."""
    have = having(records, rules)
    if not have or what in NO_READS:
        return NOT_SETTLED
    if homopolymer >= rules["homopolymer_min_bp"]:
        return TECHNICAL
    looked = [r.whole for r in have if r.whole != "."]
    if looked and all(w == "yes" for w in looked):
        return TECHNICAL
    if 100 * sum(r.badly_placed for r in have) >= rules["badly_placed_pct"] * sum(r.reads for r in have):
        return TECHNICAL
    if what in STRANDED and all(on_one_strand(r, rules) for r in have):
        return TECHNICAL
    shares = [100 * r.reads / r.of for r in have if r.of]
    if shares and len(have) >= rules["technical_min_normals"] and max(shares) < rules["technical_max_pct"]:
        return TECHNICAL
    if shares and median(shares) >= rules["inherited_min_pct"]:
        return INHERITED
    return NOT_SETTLED


class Said(NamedTuple):
    seen: int
    of: int
    words: str
    kind: str        # INHERITED, TECHNICAL, NOT_SETTLED or "" where the place is not listed


def said_of(records, rules, words, what, homopolymer=0):
    seen, of = len(having(records, rules)), len(looked_at(records, rules))
    if not seen:
        return Said(0, of, words["not_listed"], "")
    return Said(seen, of, words["seen"].format(seen=seen, of=of), class_of(records, rules, what, homopolymer))


def low_in_every(said, rules):
    """Whether a region reads low in every normal it was read in, and in enough of them."""
    return said.seen == said.of and said.of >= rules["low_region_min_normals"]


def left_out(said, kept, normals, rules):
    """Whether a starting view leaves the row out. `kept`: it is one of the three things that stay."""
    return said.kind == TECHNICAL and not kept and rules[LIMIT] is not None and normals >= rules["limit_from_normals"] and said.seen >= rules[LIMIT]


# ------------------------------------------------------------- the files

def checksum(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def version_in(path):
    """(version, checksum of the rows) of a list that stands, or (0, None)."""
    if not Path(path).exists():
        return 0, None
    head = read_head(path)
    return int(head["version"]), head["checksum"]


def write(path, columns, rows, **head):
    """Writes a list with its head. The version goes up when the rows are other than those of the list that stands there."""
    text = "\n".join(["\t".join(columns)] + ["\t".join(str(r[c]) for c in columns) for r in rows]) + "\n"
    if any("\n" in str(r[c]) or "\t" in str(r[c]) for r in rows for c in columns):
        raise ListError(f"{Path(path).name}: a cell holds a tab or a new line")
    before, was = version_in(path)
    md5 = checksum(text)
    head = dict(head, version=before if was == md5 else before + 1, rows=len(rows), checksum=md5)
    Path(path).write_text("".join(f"# {name}: {head[name]}\n" for name in HEAD) + text, encoding="utf-8")
    return head


def read_head(path):
    head = {}
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            if not ln.startswith("# "):
                break
            name, _colon, value = ln[2:].rstrip("\n").partition(": ")
            head[name] = value
    if any(name not in head for name in HEAD) or not head["normals"].isdigit() or not head["version"].isdigit():
        raise ListError(f"{Path(path).name}: the head of a list holds {', '.join(HEAD)}")
    return head


def read(path):
    """(head, rows) of a list; one whose rows are not those its head was written for stops."""
    head = read_head(path)
    with open(path, encoding="utf-8") as fh:
        text = "".join(ln for ln in fh if not ln.startswith("# "))
    if checksum(text) != head["checksum"]:
        raise ListError(f"{Path(path).name}: the rows are not those its head was written for")
    return head, list(csv.DictReader(text.splitlines(), delimiter="\t"))


# ------------------------------------------------------------- matching

def alike(one, other, pct):
    """Whether two lengths are one, within pct of the longer; a length that is not given fits all."""
    return not one or not other or abs(one - other) <= max(one, other) * pct / 100


class Junctions:
    """Junctions (kind, end, end, length) by place, found again within the tolerance."""

    def __init__(self, tolerance, length_pct):
        self.tolerance, self.length_pct, self.held = tolerance, length_pct, {}

    def _cells(self, junction):
        kind, (chrom, a), (other, _b), _n = junction
        for n in (-1, 0, 1):
            yield kind, chrom, other, a // (self.tolerance + 1) + n

    def add(self, junction, what):
        self.held.setdefault(list(self._cells(junction))[1], []).append((junction, what))

    def find(self, junction):
        """What was given with the nearest junction that is the same, or None."""
        kind, (_c, a), (_o, b), length = junction
        best = None
        for cell in self._cells(junction):
            for (_k, (_c2, a2), (_o2, b2), length2), what in self.held.get(cell, ()):
                away = max(abs(a - a2), abs(b - b2))
                if away <= self.tolerance and (kind != "INS" or alike(length, length2, self.length_pct)) and (best is None or away < best[0]):
                    best = (away, what)
        return best and best[1]


def length_of(row):
    text = re.sub(r"\.0$", "", (row.get("sv_len") or "").strip().lstrip("-"))
    return int(text) if text.isdigit() else 0


def repeat_of(reference, chrom, start, ref, alt, least):
    """(first base, last base, ins or del, the unit) of the stretch in which an inserted or deleted piece can
    lie anywhere, from 1; None where the change is no such piece, or the stretch is shorter than `least`."""
    if len(ref) == len(alt) or not re.fullmatch("[ACGT]+", ref) or not re.fullmatch("[ACGT]+", alt):
        return None
    same = 0
    while same < min(len(ref), len(alt)) and ref[same] == alt[same]:
        same += 1
    gone, new = ref[same:], alt[same:]
    if gone and new:
        return None
    piece, left = gone or new, start - 1 + same
    right, size, reach = left + len(gone), len(piece), 1000
    after = reference.fetch(chrom, right, right + reach).upper()
    n = 0
    while n < len(after) and after[n] == piece[n % size]:
        n += 1
    before = reference.fetch(chrom, max(0, left - reach), left).upper()
    m = 0
    while m < len(before) and before[-1 - m] == piece[-1 - m % size]:
        m += 1
    left, right = left - m, right + n
    unit = next(piece[:k] for k in range(1, size + 1) if size % k == 0 and piece[:k] * (size // k) == piece)
    if right - left < least or right - left < 2 * len(unit):      # one copy alone is a duplication and no repeat
        return None
    return left + 1, right, "del" if gone else "ins", min(unit[i:] + unit[:i] for i in range(len(unit)))


def homopolymer_of(region):
    """The length of a stretch (chrom, start, end, kind, unit) of one repeated base, else 0."""
    return region[2] - region[1] + 1 if len(region[4]) == 1 else 0


class Regions:
    """Stretches of repeats by place."""

    def __init__(self):
        self.held = {}

    def add(self, region, what):
        chrom, start, end, kind, unit = region
        self.held.setdefault((chrom, kind, unit), []).append((start, end, what))

    def find(self, region):
        chrom, start, end, kind, unit = region
        return next((what for a, b, what in self.held.get((chrom, kind, unit), ()) if a <= end and start <= b), None)


def same_region(one, other, pct):
    """Whether two stretches (chrom, start, end) are one region: each covers this share of the other."""
    both = min(one[2], other[2]) - max(one[1], other[1])
    return one[0] == other[0] and both > 0 and 100 * both >= pct * max(one[2] - one[1], other[2] - other[1])


def same_segment(one, other, edge):
    return one[0] == other[0] and abs(one[1] - other[1]) <= edge and abs(one[2] - other[2]) <= edge and one[3:] == other[3:]
