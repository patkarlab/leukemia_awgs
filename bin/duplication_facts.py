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

No empty cell
-------------
A cell with nothing to say holds the reason in words: fill() writes, for an
empty cell, the word given for its column, or "not assessed".

Nothing here names a gene: the gene is the one the caller was given.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple

__version__ = "0.1.0"

INSIDE_COLUMN = "inside_named_gene"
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


def fill(row: Dict[str, str], words: Dict[str, str]) -> Dict[str, str]:
    """The row with no empty cell: an empty cell takes the word given for
    its column, or "not assessed" where none is given. Cells that hold
    something are not touched."""
    return {k: (v if str(v).strip() != "" else words.get(k, NOT_ASSESSED))
            for k, v in row.items()}
