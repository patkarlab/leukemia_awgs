#!/usr/bin/env python3
"""
normal_reads.py

What variant_strands.py and hotspot_reads.py share: the reads of one place of
GRCh38 by strand, the same place in the alignments of the normals, and the word
that says how the two compare.

The normals
-----------
A run may name a table of normals (params.normals_hg38), which lies beside
the files of the panel and not in the repository:

  normal     a number, 1 2 3 ...; no name of a person or a sample
  alignment  its alignment to GRCh38, or the file of its record that stands for it, with the index beside it
  bytes      the size of that file: another size is another file, and stops

The normals went through the same steps as a sample. An alignment that is the
one of the sample itself is left out, so that a normal is read against the others.
The numbers are those of all normals together; "in 2 of 3" counts the normals
with normal_min_reads reads or more at the place.

The word
--------
One-sided exact test (Fisher) of the changed reads of the sample among its reads,
against those of the normals among theirs. The limits are rows of
assets/normal_read_rules.tsv.

  above     the share is above that of the normals: the chance of as many
            changed reads or more, were it the same, is below above_normals_pct
  as_in     it is not, and the normals have the change as well
  too_few   it is not, and no normal has it, or the normals have fewer than
            normals_min_reads reads there

Nothing is filtered by any of this, and no call, label or view changes.
"""

from __future__ import annotations

import csv
import hashlib
import os
import re
from math import comb
from pathlib import Path

RULES = ("base_min_quality", "hotspot_min_reads", "normal_min_reads", "normals_min_reads", "above_normals_pct", "other_strand_pct",
         "piece_min_bp", "missed_certainty_pct")
WORDS = ("above", "as_in", "too_few", "normals", "normals_unread", "normals_none", "strand_line", "strand_line_unread", "pieces_short", "pieces_long")
ABOVE, AS_IN, TOO_FEW = "above", "as_in", "too_few"
SKIPPED = 0xF04                 # unmapped, secondary, failed, duplicate, supplementary
NORMAL_COLUMNS = ["normal", "alignment", "bytes"]
RECORD_HEAD = "record.tsv"      # lies beside an alignment that is part of the record of a normal (bin/normal_record.py)
COMPLEMENT = str.maketrans("ACGTN", "TGCAN")


class ReadError(Exception):
    pass


def rows_of(path, columns=None):
    with open(path, encoding="utf-8") as fh:
        rows = csv.DictReader((ln for ln in fh if ln.strip() and not ln.startswith("#")), delimiter="\t")
        if columns and [c for c in columns if c not in (rows.fieldnames or [])]:
            raise ReadError(f"{Path(path).name}: the columns are {', '.join(columns)}")
        return list(rows)


def load_rules(path):
    """({rule: number}, {name: words}). Anything missing, unknown or twice stops."""
    numbers, words = {}, {}
    for row in rows_of(path, ["rule", "value", "unit", "meaning"]):
        name, value = row["rule"].strip(), row["value"].strip()
        if row["unit"] == "words":
            known, held = WORDS, words
        else:
            known, held = RULES, numbers
            if not re.fullmatch(r"\d+(\.\d+)?", value):
                raise ReadError(f"{Path(path).name}: rule {name} is not a number")
            value = float(value) if "." in value else int(value)
        if name not in known or name in held or not str(value):
            raise ReadError(f"{Path(path).name}: rule {name!r} is unknown, empty or listed twice")
        held[name] = value
    missing = [n for n in RULES if n not in numbers] + [n for n in WORDS if n not in words]
    if missing:
        raise ReadError(f"{Path(path).name}: no rule {', '.join(missing)}")
    return numbers, words


# ------------------------------------------------------------- the normals

def first_read(bam):
    """The first read of an alignment and how it lies, by which it is known again."""
    read = next(iter(bam.fetch(until_eof=True)), None)
    bam.reset()
    return None if read is None else (read.query_name, read.reference_name, read.reference_start, read.flag)


def known_by(path, bam):
    """What an alignment is known again by: its size and a checksum of its first read."""
    return str(os.path.getsize(path)), hashlib.sha256(repr(first_read(bam)).encode()).hexdigest()


def place_of(table, path):
    """Where an alignment of the table lies: where the row says, or, where the folder was carried to another computer, at the
    same place beside the table. The caller compares the size."""
    folder = Path(table).resolve().parent
    if not os.path.isabs(path):
        return str(folder / path)
    if not os.path.exists(path):
        parts = Path(path).parts[1:]
        for i in range(len(parts) - 1):
            if (folder / Path(*parts[i:])).is_file():
                return str(folder / Path(*parts[i:]))
        raise ReadError(f"{Path(table).name}: an alignment is neither where its row says nor beside the table")
    return path


def normals_of(table, sample_path, open_alignment):
    """[(number, open alignment)] of the normals of a table, without the sample itself; None
    for a panel without a table."""
    if table is None:
        return None
    out, ours = [], None
    for row in rows_of(table, NORMAL_COLUMNS):
        path = place_of(table, row["alignment"].strip())
        if not row["normal"].strip().isdigit() or [n for n, _b in out if n == row["normal"]]:
            raise ReadError(f"{Path(table).name}: normal is a number, listed once: it names no sample")
        if str(os.path.getsize(path)) != row["bytes"].strip():
            raise ReadError(f"{Path(table).name}: the alignment of normal {row['normal']} is not the file the table was written for")
        bam = open_alignment(path)
        if ours is None:
            ours = known_by(sample_path, open_alignment(str(sample_path)))
        # the head of a record names the alignment it was made from
        head = Path(path).parent / RECORD_HEAD
        theirs = next(tuple(r["value"].split()) for r in rows_of(head) if r["key"] == "known_by") if path.endswith(".cram") and head.is_file() else known_by(path, bam)
        if theirs != ours:
            out.append((row["normal"].strip(), bam))
    return out


# ------------------------------------------------------------- the word

def chance(k, n, others, of):
    """The chance of k changed reads or more among n, where n + of reads hold k + others
    changed ones in all and none is more likely changed than another."""
    if not n or not k:
        return 1.0
    changed, total = k + others, n + of
    return min(1.0, sum(comb(changed, i) * comb(total - changed, n - i) for i in range(k, min(n, changed) + 1)) / comb(total, n))


def word(k, n, others, of, rules):
    """above, as_in or too_few."""
    if of < rules["normals_min_reads"]:
        return TOO_FEW
    if not (k == 1 and not others) and 100 * chance(k, n, others, of) < rules["above_normals_pct"]:
        return ABOVE
    return AS_IN if others else TOO_FEW


def lowest_above(n, others, of, rules):
    """The fewest changed reads among n that stand above the normals, or None."""
    return next((k for k in range(1, n + 1) if word(k, n, others, of, rules) == ABOVE), None)


def in_normals(counts, rules, words):
    """The counts [(changed, reads)] of the normals in words, and (changed, reads) of all."""
    k, n = sum(c[0] for c in counts), sum(c[1] for c in counts)
    if n < rules["normals_min_reads"]:
        return words["normals_unread"].format(reads=n), k, n
    deep = [c for c in counts if c[1] >= rules["normal_min_reads"] or c[0]]
    if not k:
        return words["normals_none"].format(reads=n, of=len(deep)), k, n
    return words["normals"].format(changed=k, reads=n, seen=sum(1 for c in deep if c[0]), of=len(deep)), k, n


# ------------------------------------------------------------- the reference

def at_cpg(reference, chrom, place, ref, alt):
    """Whether a change of one base, at `place` counted from 0, is C to T or G to A at a CpG."""
    if (ref, alt) == ("C", "T"):
        return reference.fetch(chrom, place, place + 2).upper() == "CG"
    if (ref, alt) == ("G", "A") and place:
        return reference.fetch(chrom, place - 1, place + 1).upper() == "CG"
    return False


def one_strand(forward, reverse, reads_forward, reads_reverse, rules):
    """Whether all changed reads are on one strand although the other has enough reads to show
    the change, were its share there the same."""
    on, reads_on, reads_other = (forward, reads_forward, reads_reverse) if forward else (reverse, reads_reverse, reads_forward)
    if (forward and reverse) or not on or not reads_other:
        return False
    return 100 * (1 - on / reads_on) ** reads_other < rules["other_strand_pct"]


def usable(read, limits):
    """Whether a record is counted: the reads bin/allele_molecules.py looks at."""
    return not read.flag & SKIPPED and read.mapping_quality >= limits["allele_min_mapq"] and bool(read.query_sequence)


def plural(n, noun):
    return f"{n} {noun}{'' if n == 1 else 's'}"
