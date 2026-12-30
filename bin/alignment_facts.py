#!/usr/bin/env python3
"""
alignment_facts.py

What junctions_on_hg38.py and allele_molecules.py share: the limits of
assets/alignment_fact_rules.tsv, and an alignment as a piece of its read.
"""

from __future__ import annotations

import csv
import re
from collections import namedtuple

RULES = ("one_piece_flank_bp", "one_piece_gap_bp", "allele_min_mapq", "allele_shift_bp", "allele_length_pct")
_CIGAR = re.compile(r"(\d+)([MIDNSHP=X])")
_OPS = {op: n for n, op in enumerate("MIDNSHP=X")}
CONSUMES_READ = (0, 1, 4, 5, 7, 8)

# One alignment of a read. first and last: the stretch of the read it covers, in the
# direction the pore gave it, clipped bases counted. gaps: [(D or I, position on
# the reference, length, place in the read)].
Piece = namedtuple("Piece", "chrom start end reverse first last gaps")


class FactError(Exception):
    pass


def load(path) -> dict:
    """{rule: whole number}. Anything missing, unknown, twice or below zero stops."""
    out = {}
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"):
            name = (row.get("rule") or "").strip()
            if name not in RULES or name in out:
                raise FactError(f"{path}: rule {name!r} is unknown or listed twice")
            if not re.fullmatch(r"\d+", (row.get("value") or "").strip()):
                raise FactError(f"{path}: rule {name} is not a whole number")
            out[name] = int(row["value"])
    missing = [name for name in RULES if name not in out]
    if missing:
        raise FactError(f"{path}: no rule {', '.join(missing)}")
    return out


def piece(chrom, start, reverse, cigar, gap_bp) -> Piece:
    """The piece an alignment is; `cigar` as pysam gives it, [(operation, length)]."""
    whole = sum(n for op, n in cigar if op in CONSUMES_READ)
    at = cigar[0][1] if cigar[0][0] in (4, 5) else 0
    first, last = at, whole - (cigar[-1][1] if cigar[-1][0] in (4, 5) else 0)
    place, gaps = start, []
    for op, n in cigar:
        if op in (2, 3):
            if n >= gap_bp:
                gaps.append(("D", place, n, at))
            place += n
        elif op == 1:
            if n >= gap_bp:
                gaps.append(("I", place, n, at))
            at += n
        elif op in (0, 7, 8):
            place, at = place + n, at + n
    if reverse:
        first, last = whole - last, whole - first
        gaps = [(kind, p, n, whole - q) for kind, p, n, q in gaps]
    return Piece(chrom, start, place, reverse, first, last, gaps)


def of_record(read, gap_bp) -> Piece:
    return piece(read.reference_name, read.reference_start, read.is_reverse, read.cigartuples, gap_bp)


def of_tag(read, gap_bp) -> list:
    """The pieces of the SA tag. An aligner may write their gaps in short there, so
    a gap is only certain in a record of its own."""
    out = []
    for part in (read.get_tag("SA").rstrip(";").split(";") if read.has_tag("SA") else ()):
        f = part.split(",")
        out.append(piece(f[0], int(f[1]) - 1, f[2] == "-", [(_OPS[op], int(n)) for n, op in _CIGAR.findall(f[3])], gap_bp)._replace(gaps=[]))
    return out
