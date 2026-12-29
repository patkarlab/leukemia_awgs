#!/usr/bin/env python3
"""
duplication_facts.py

What the two duplication callers (call_tandem_dup.py, call_intragenic_dup.py)
add to their tables when a panel asks for it. Imported by both; it is not a
step of its own.

inside_named_gene
-----------------
A caller is given a gene and searches the interval of the panel that carries
it. On a panel of enrichment windows that interval can be far wider than the
gene, and it can carry other genes; every row found in it still takes the
gene's label. The column says whether a row lies inside the gene itself:

    yes            every position of the row lies inside the gene
    no             a position of the row lies outside it
    not assessed   the gene model gives no single interval for the gene, or
                   the row has no position

The gene's interval is read from the panel's gene model, a BED of chromosome,
start, end and gene. It is a fact about the row. It feeds no grade.

The length most reads carry
---------------------------
The tandem caller states one length for a cluster of reads. Its reads do
not all carry that length, and the stated length need not be the length of
any read of the cluster. Three columns say what the reads carry:

    commonest_length_bp          the length most reads of the cluster carry
    reads_at_commonest_length    how many reads carry it
    in_frame_commonest_length    yes where that length is a multiple of
                                 three, otherwise no

Where several lengths are carried by equally many reads, the commonest
length is the one nearest the length the caller states, and of two equally
near the shorter. The caller's own columns are not changed by these.

The site of a row
-----------------
Three more columns describe where a row lies and how its reads agree. They
are written when a caller is asked for them (--site-facts):

    exon_overlap            yes where the row overlaps coding exon sequence
                            of the reference transcript of the gene it is
                            named for, otherwise no
    in_simple_repeat        yes where the site of the row lies in a simple
                            repeat of the reference, otherwise no
    read_length_spread_bp   the longest length among the reads of the row
                            less the shortest; 0 where they all agree

The coding exon sequence is read from the table of coding exons of the
panel on the reference of the caller (bin/derive_coding_exons.py): the
stretches of the reference that the coding sequence of the reference
transcript of a gene lies on. The simple repeats are the intervals of a BED
of the reference (chromosome, start, end), plain or gzip.

What a row covers. A tandem row is an insertion at a point of the reference
that repeats the bases beside it: the row covers the bases it repeats, the
stated length upstream of the point or downstream of it, as the caller's
check against the reference found (duplicated_side); a row whose check
found neither side covers both. An intragenic row covers the stretch from
its acceptor position to its donor position. exon_overlap reads what the
row covers. in_simple_repeat reads the same stretch of a tandem row, and
the two positions of an intragenic row: a stretch of thousands of bases
holds a simple repeat somewhere, which says nothing of the row.

    not assessed   no table or no BED was given, the table holds no coding
                   exon of the gene, or the row has no position

They are facts about the row. They feed no grade. The step that describes
the rows for the default view of a report (bin/duplication_evidence.py)
reads exon_overlap.

No empty cell
-------------
A cell with nothing to say holds the reason in words: fill() writes, for an
empty cell, the word given for its column, or "not assessed".

Nothing here names a gene: the gene is the one the caller was given.
"""

from __future__ import annotations

import gzip
from bisect import bisect_right
from pathlib import Path
from collections import Counter
from typing import Dict, Iterable, List, Optional, Tuple

__version__ = "0.3.0"

INSIDE_COLUMN = "inside_named_gene"
COMMONEST_COLUMN = "commonest_length_bp"
COMMONEST_READS_COLUMN = "reads_at_commonest_length"
COMMONEST_FRAME_COLUMN = "in_frame_commonest_length"
READ_LENGTH_COLUMNS = [COMMONEST_COLUMN, COMMONEST_READS_COLUMN,
                       COMMONEST_FRAME_COLUMN]
EXON_COLUMN = "exon_overlap"
REPEAT_COLUMN = "in_simple_repeat"
SPREAD_COLUMN = "read_length_spread_bp"
SITE_COLUMNS = [EXON_COLUMN, REPEAT_COLUMN, SPREAD_COLUMN]
UPSTREAM, DOWNSTREAM = "upstream", "downstream"
YES, NO = "yes", "no"
NOT_ASSESSED = "not assessed"
NOT_APPLICABLE = "not applicable"
NONE = "none"

Interval = Tuple[str, int, int]


def gene_interval(gene_model: Optional[Path], gene: str) -> Optional[Interval]:
    """(chromosome, start, end) of the gene in the gene model, as the BED
    gives it (start 0-based, end 1-based). Several rows of one gene on one
    chromosome are read as one interval from the first start to the last
    end. None when the model has no row for the gene or rows on more than
    one chromosome: such a gene is not assessed."""
    if gene_model is None:
        return None
    want = (gene or "").strip().upper()
    found = []
    for line in Path(gene_model).read_text().splitlines():
        if not line.strip() or line.startswith(("#", "track", "browser")):
            continue
        f = line.rstrip("\n").split("\t")
        if len(f) < 4 or f[3].strip().upper() != want:
            continue
        found.append((f[0], int(f[1]), int(f[2])))
    if not found or len({c for c, _, _ in found}) != 1:
        return None
    return (found[0][0], min(s for _, s, _ in found),
            max(e for _, _, e in found))


def inside(interval: Optional[Interval], chrom: str,
           positions: Iterable) -> str:
    """Whether every position (1-based, as the tables give them) lies inside
    the interval. "not assessed" without an interval, without a position, or
    with a position that is not a whole number."""
    if interval is None:
        return NOT_ASSESSED
    points = []
    for p in positions:
        text = str(p).strip()
        if not text.isdigit():
            return NOT_ASSESSED
        points.append(int(text))
    if not points:
        return NOT_ASSESSED
    c, start, end = interval
    if chrom != c:
        return NO
    return YES if all(start < p <= end for p in points) else NO


def commonest_length(lengths: Iterable[int],
                     stated: int) -> Tuple[Optional[int], int]:
    """(length, reads): the length most reads of a cluster carry and how
    many carry it. Of several lengths carried by equally many reads: the one
    nearest the stated length, and of two equally near the shorter.
    (None, 0) for a cluster without a read."""
    counts = Counter(int(n) for n in lengths)
    if not counts:
        return None, 0
    most = max(counts.values())
    length = min((n for n, k in counts.items() if k == most),
                 key=lambda n: (abs(n - stated), n))
    return length, most


def read_length_cells(lengths: List[int], stated: int) -> Dict[str, str]:
    """The three cells of a row, from the lengths of the reads of its
    cluster and the length the caller states for it."""
    length, reads = commonest_length(lengths, stated)
    if length is None:
        return {name: NOT_ASSESSED for name in READ_LENGTH_COLUMNS}
    return {COMMONEST_COLUMN: str(length),
            COMMONEST_READS_COLUMN: str(reads),
            COMMONEST_FRAME_COLUMN: YES if length % 3 == 0 else NO}


# --------------------------------------------------------------------------
# the site of a row
# --------------------------------------------------------------------------

Stretch = Tuple[int, int]            # start counted from 0, end from 1


def whole(text) -> Optional[int]:
    """The whole number a cell holds, or None."""
    text = str(text).strip()
    return int(text) if text.isdigit() else None


def coding_exons(table: Optional[Path], gene: str) -> Optional[Dict[str, List[Stretch]]]:
    """chromosome -> the stretches of coding exon sequence of the reference
    transcript of the gene, sorted, from the table of coding exons of a
    panel. None without a table, and when the table has no row of the gene:
    such a gene is not assessed."""
    if table is None:
        return None
    want = (gene or "").strip().upper()
    header, found = None, {}
    for line in Path(table).read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if header is None:
            header = cells
            missing = [c for c in ("chrom", "start", "end", "gene") if c not in header]
            if missing:
                raise ValueError(f"{table}: no column {', '.join(missing)}")
            continue
        row = dict(zip(header, cells))
        if row["gene"].strip().upper() == want:
            found.setdefault(row["chrom"], []).append((int(row["start"]), int(row["end"])))
    return {c: sorted(s) for c, s in found.items()} or None


def simple_repeats(bed: Optional[Path], chrom: str) -> Optional[List[Stretch]]:
    """The intervals of a BED of simple repeats on one chromosome, sorted and
    with those that touch or overlap joined. None without a BED."""
    if bed is None:
        return None
    opener = gzip.open if str(bed).endswith(".gz") else open
    found = []
    with opener(bed, "rt") as fh:
        for line in fh:
            if not line.startswith(chrom + "\t"):
                continue
            cells = line.rstrip("\n").split("\t")
            found.append((int(cells[1]), int(cells[2])))
    joined: List[Stretch] = []
    for start, end in sorted(found):
        if joined and start <= joined[-1][1]:
            joined[-1] = (joined[-1][0], max(joined[-1][1], end))
        else:
            joined.append((start, end))
    return joined


def touches(stretches: List[Stretch], stretch: Stretch) -> bool:
    """Whether a stretch shares a base with one of a list of stretches that
    is sorted and whose members do not overlap."""
    start, end = stretch
    if end <= start:
        return False
    at = bisect_right(stretches, (end - 1, float("inf")))   # those that start before the end
    return at > 0 and stretches[at - 1][1] > start


def tandem_stretch(ref_pos, length, side: str) -> Optional[Stretch]:
    """What a tandem row covers: the bases the insertion repeats. ref_pos is
    the position the table gives (the first base after the point, counted
    from 1), length the stated length, side the side of the point the
    caller's check found the repeated bases on. None without a position or
    a length."""
    point, n = whole(ref_pos), whole(length)
    if point is None or n is None or point < 1 or n < 1:
        return None
    point -= 1                                   # bases before the point
    if side == UPSTREAM:
        return max(0, point - n), point
    if side == DOWNSTREAM:
        return point, point + n
    return max(0, point - n), point + n


def junction_stretch(acceptor_pos, donor_pos) -> Optional[Stretch]:
    """What an intragenic row covers: from its acceptor position to its
    donor position, both counted from 1 and both part of it. None without
    the two positions."""
    a, b = whole(acceptor_pos), whole(donor_pos)
    if a is None or b is None or a < 1 or b < 1:
        return None
    return min(a, b) - 1, max(a, b)


def exon_overlap(exons: Optional[Dict[str, List[Stretch]]], chrom: str,
                 stretch: Optional[Stretch]) -> str:
    """Whether what a row covers shares a base with coding exon sequence of
    the reference transcript of its gene."""
    if exons is None or stretch is None:
        return NOT_ASSESSED
    return YES if touches(exons.get(chrom, []), stretch) else NO


def in_simple_repeat(repeats: Optional[List[Stretch]],
                     stretches: Iterable[Optional[Stretch]]) -> str:
    """Whether one of the stretches of the site of a row shares a base with
    a simple repeat of the reference. The repeats are those of the
    chromosome of the row."""
    sites = list(stretches)
    if repeats is None or not sites or any(s is None for s in sites):
        return NOT_ASSESSED
    return YES if any(touches(repeats, s) for s in sites) else NO


def length_spread(lengths: Iterable[int]) -> str:
    """The longest length among the reads of a row less the shortest."""
    values = [int(n) for n in lengths]
    if not values:
        return NOT_ASSESSED
    return str(max(values) - min(values))


def fill(row: Dict[str, str], words: Dict[str, str]) -> Dict[str, str]:
    """The row with no empty cell: an empty cell takes the word given for
    its column, or "not assessed" where none is given. Cells that hold
    something are not touched."""
    return {k: (v if str(v).strip() != "" else words.get(k, NOT_ASSESSED))
            for k, v in row.items()}
