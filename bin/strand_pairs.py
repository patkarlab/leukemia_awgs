#!/usr/bin/env python3
"""
strand_pairs.py

Which of a set of reads are the two strands of one molecule.

A pore can read one strand of a double-stranded molecule and, at once
afterwards, the other strand, as a second read with a name of its own. Two
such reads are one piece of evidence, not two. Two reads are taken as the
two strands of one molecule when all of these hold:

  * same run and same pore: the read group, the channel and, where the file
    gives it, the position in the channel (tags RG, ch, mx);
  * the second starts within strand_pair_max_gap_s seconds of the end of the
    first (tags st and du). The clock of the file can place the start of the
    second a little before the end of the first, so the limit holds on both
    sides;
  * they are aligned in opposite directions, and there they cover each other
    for at least strand_pair_min_cover_pct per cent of the shorter one's
    aligned bases.

A molecule has two strands: a read is in one pair at most, and the pairs are
made in the order in which the pore gave the reads. A read without a read
group, a channel, a start time or a duration is a molecule of its own; the
caller of these functions is told how many there are.

Both limits are rows of the panel's evidence rules, where their basis stands
(assets/al_evidence_rules.tsv, read by evidence_rules.py).

The tags are read from the files or folders named by the caller, by read name: an
alignment made through a FASTQ file does not carry them. Only primary records
are read; the other records of a sequencer's file have no such tags.
"""

from __future__ import annotations

import re
import tempfile
from collections import namedtuple
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from itertools import repeat
from pathlib import Path

__version__ = "0.1.0"

# One read of a pore: the pore it came from, its start and its end in seconds.
Pore = namedtuple("Pore", "run channel mux start end")
_CIGAR = re.compile(r"(\d+)([MIDNSHP=X])")
_TAG = re.compile(r"^(RG|ch|mx|st|du):[AifZ]:(.*)$")


def pieces(read):
    """{(chrom, start, end, reverse)} of the record and of each entry of its
    SA tag, 0-based."""
    out = {(read.reference_name, read.reference_start, read.reference_end, read.is_reverse)}
    if read.has_tag("SA"):
        for part in read.get_tag("SA").rstrip(";").split(";"):
            f = part.split(",")
            if len(f) < 4:
                continue
            length = sum(int(n) for n, op in _CIGAR.findall(f[3]) if op in "MDN=X")
            start = int(f[1]) - 1
            out.add((f[0], start, start + length, f[2] == "-"))
    return out


def pore_of(tags):
    """The Pore of a read from its tags {name: text}, or None where one of
    the tags the rule rests on is missing or cannot be read."""
    try:
        start = datetime.fromisoformat(tags["st"].replace("Z", "+00:00")).timestamp()
        run, channel = tags["RG"], tags["ch"]
        if not run or not channel:
            return None
        return Pore(run, channel, tags.get("mx", ""), start, start + float(tags["du"]))
    except (KeyError, ValueError):
        return None


def files_of(paths):
    """The files to read: a path itself, or the *.bam at the top of a folder,
    as the step that joins a sequencer's files takes them."""
    out = []
    for path in map(Path, paths):
        found = sorted(path.glob("*.bam")) if path.is_dir() else [path]
        if not found:
            raise FileNotFoundError(f"no .bam file in {path}")
        out += found
    return out


def _pores_in(path, wanted, extra_threads):
    """The Pores of one file, for the reads named in the file `wanted`."""
    import pysam
    out = {}
    text = pysam.samtools.view("-@", str(extra_threads), "-F", "0x900", "-N", wanted,
                               "-x", "mv", "-x", "MM", "-x", "ML", str(path))
    for line in text.splitlines():
        f = line.split("\t")
        pore = pore_of({m.group(1): m.group(2) for m in map(_TAG.match, f[11:]) if m})
        if pore is not None:
            out[f[0]] = pore
    return out


def read_pores(paths, names, threads=1):
    """{read name: Pore} for the reads of `names` that a file of `paths`
    holds with the tags. A path is a file or a folder of files; as many
    files are read side by side as there are threads."""
    out = {}
    if not names or not paths:
        return out
    files = files_of(paths)
    side_by_side = max(1, min(threads, len(files)))
    with tempfile.NamedTemporaryFile("w", suffix=".names") as wanted:
        wanted.write("\n".join(sorted(names)) + "\n")
        wanted.flush()
        with ProcessPoolExecutor(side_by_side) as pool:
            for found in pool.map(_pores_in, files, repeat(wanted.name),
                                  repeat(max(0, threads // side_by_side - 1))):
                out.update(found)
    return out


def counted_from(reads, pairs):
    """How a number of molecules was counted, in words: the reads, and the
    molecules read on both strands where there are any."""
    said = f"{reads} read{'' if reads == 1 else 's'}"
    if pairs:
        said += f", {pairs} molecule{'' if pairs == 1 else 's'} read on both strands"
    return said


def _union(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _by_place(of, turned=False):
    out = {}
    for chrom, start, end, reverse in of:
        out.setdefault((chrom, reverse != turned), []).append((start, end))
    return {place: _union(spans) for place, spans in out.items()}


def opposite_cover(one, other):
    """The share of the shorter read's aligned bases that both reads cover
    in opposite directions, 0 to 1. `one` and `other` as pieces() gives."""
    a, b = _by_place(one), _by_place(other, turned=True)
    size = min(sum(e - s for spans in side.values() for s, e in spans) for side in (a, b))
    if size <= 0:
        return 0.0
    shared = sum(max(0, min(e, f) - max(s, t))
                 for place in set(a) & set(b) for s, e in a[place] for t, f in b[place])
    return min(1.0, shared / size)


def strand_pairs(aligned, pores, max_gap_s, min_cover_pct):
    """[(first read, second read)]: the reads of `aligned` ({name: pieces})
    that are the two strands of one molecule."""
    by_pore = {}
    for name in aligned:
        pore = pores.get(name)
        if pore is not None:
            by_pore.setdefault(pore[:3], []).append(name)
    out = []
    for names in by_pore.values():
        names.sort(key=lambda n: (pores[n].start, n))
        i = 0
        while i + 1 < len(names):
            first, second = names[i], names[i + 1]
            gap = pores[second].start - pores[first].end
            if abs(gap) <= max_gap_s and \
                    100 * opposite_cover(aligned[first], aligned[second]) >= min_cover_pct:
                out.append((first, second))
                i += 2
            else:
                i += 1
    return sorted(out)
