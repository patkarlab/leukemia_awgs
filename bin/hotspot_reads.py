#!/usr/bin/env python3
"""
hotspot_reads.py

The reads at every hotspot of the panel, whatever the callers say: how many there are, how
many show a change, on which strand, how many molecules they are, and the same in the normals
(bin/normal_reads.py). One changed read is shown as well. No call is made from it, and no tier,
filter or view changes; the numbers of a called variant stay those of its caller.

Where a hotspot lies
--------------------
The rows are those of the hotspot table of the panel (Gene, Hotspot, Match_Type); the place comes
from the transcript of the gene in assets/transcript_exons_hg38.tsv.gz. Rows for several diseases
that name one place are one hotspot. By Match_Type:

  residue, specific_aa       one residue: a letter and a number, with or without the amino acid it
                             becomes (R882, V617F), also at the end of a longer name (exon16_R683)
  residue_FIRST_LAST         each residue of the range is a hotspot of its own. Where the row names a
                             frameshift (W288fs) the range is one hotspot, read for pieces
  exon_indel_A_B, exon_indel_exonN
                             the coding bases from the first exon to the last, read for pieces
  another word after exon_indel_
                             the residues assets/hotspot_regions.tsv gives, read for pieces
  a frameshift of one residue (G646fs)
                             the codon, read for pieces
  anything else              "not placed", with the reason: a fusion, a whole gene

A letter that is not the one of the transcript at that residue is not placed either.

What is counted
---------------
A residue: the three bases of the codon in each read, so two changed bases on one read are one
change. A read with a base below base_min_quality among the three is counted beside the others,
and so is a read with a gap there. A region: the inserted and deleted pieces, on two lines, the
pieces shorter than piece_min_bp and those of that length or more, each with its own count in the
normals: the assay makes many pieces of one or two bases, and a true frameshift can be one base
long. Pieces of one kind whose places and lengths lie as near as two reads of one allele may
(alignment_fact_rules.tsv) are one change. A long duplication that a read shows by a clipped end
alone is not a piece of the alignment and is not counted here: the callers of duplications have a
table of their own.

Where the row names a frameshift, a piece is counted whose length is no multiple of three and
after which the first amino acid that differs is a residue of the hotspot. An aligner puts a piece
in a repeat at the first base of the repeat, so such a piece can lie before the codon it is named
by; it is looked for as far before it as allele_shift_bp.

Which records of a caller are the change: every row of the table of all variants that a caller
calls and that changes the codon in the same way, or that is such a piece.

Two tables
----------
  --output          a row for each hotspot, sorted: a change above the normals, another change, no
                    change, not read, not placed
  --output-changes  a row for each change of each

  hotspot_reads.py --hotspots hotspots.tsv --regions hotspot_regions.tsv --transcripts transcript_exons_hg38.tsv.gz \\
      --variants S.small_variants.all.tsv.gz --bam S.hg38.bam --reference hg38.fa --normals normals.tsv \\
      --read-rules normal_read_rules.tsv --fact-rules alignment_fact_rules.tsv --rules al_evidence_rules.tsv \\
      --output S.hotspot_reads.tsv --output-changes S.hotspot_changes.tsv
"""

from __future__ import annotations

import argparse
import csv
import gzip
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alignment_facts  # noqa: E402
import allele_molecules  # noqa: E402
import evidence_rules  # noqa: E402
import normal_record  # noqa: E402
import normal_reads as shared  # noqa: E402
import strand_pairs  # noqa: E402

__version__ = "0.2.0"
RESIDUE = re.compile(r"(?:^|_)([A-Z])(\d+)([A-Z]|fs)?$")
RANGE = re.compile(r"^residue_(\d+)_(\d+)$")
EXONS = re.compile(r"^exon_indel_(?:exon)?(\d+)(?:_(\d+))?$")
PIECES = "exon_indel_"
SHORT, LONG = "pieces_short", "pieces_long"      # the two lines of a region, by their words in normal_read_rules.tsv
NOT_PLACED, NOT_READ, READ = "not placed", "not read", "read"
NO_CALLER = "no caller"
WHOLE_GENE, FUSION = "the row names a whole gene and no place", "the row names a rearrangement and no place"
NONE = "none"
CODE = dict(zip((a + b + c for a in "TCAG" for b in "TCAG" for c in "TCAG"), "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"))

HOTSPOT_COLUMNS = ["hotspot", "gene", "place", "looked_for", "rows", "diseases", "transcript", "chrom", "start", "end", "strand", "state", "reason",
                   "reads", "reads_forward", "reads_reverse", "low_quality_reads", "gap_reads", "changed_reads", "changes_n", "said", "said_normals", "said_word", "largest_missed_pct",
                   "change", "change_reads", "change_share_pct", "change_strands", "change_molecules", "change_callers", "change_normals", "word", "standing", "order",
                   "above_uncalled", "below_uncalled", "reads_only", "page_position", "changes"]
CHANGE_COLUMNS = ["hotspot", "change", "codon", "row_change", "reads", "forward", "reverse", "molecules", "share_pct", "low_quality_reads", "callers", "caller_filter",
                  "cpg_change", "normals", "normals_changed", "normals_reads", "word", "position", "ref", "alt"]
STANDINGS = ("a change above the normals", "another change", "no change", NOT_READ, NOT_PLACED)
READS_ONLY = "Seen in reads only, no caller reports it."


class Spot:
    """One hotspot: where it lies and what is looked for."""

    def __init__(self, gene, place, transcript, strand, chrom, places, letter, fragments, frame):
        self.gene, self.place, self.transcript, self.strand, self.chrom = gene, place, transcript, strand, chrom
        self.places = places              # codon: three places from 0, in the order of the transcript; region: (start, end)
        self.letter, self.pieces = letter, fragments      # pieces: None, SHORT or LONG
        self.frame = frame                # the Frame of a row that names a frameshift, else None
        self.rows, self.named, self.diseases = [], set(), []

    def name(self, words):
        return f"{self.gene} {self.place}" + (f": {words[self.pieces]}" if self.pieces else "")

    @property
    def span(self):
        return (self.places[0], self.places[1]) if self.pieces else (min(self.places), max(self.places) + 1)

    @property
    def read_over(self):
        """The stretch the reads have to cover, and in which a piece can lie."""
        return self.frame.span if self.frame else self.span


class Frame:
    """The reading frame around the residues of a frameshift, from which the first residue that differs is told."""

    def __init__(self, of, first, last, shift, reference):
        self.first, self.last, self.strand = first, last, of["strand"]
        self.start = max(1, first - -(-shift // 3) - 1)                      # the codons before it that a repeat can reach
        codons = [codon_places(of, n) for n in range(self.start, last + 2)]
        self.places = [p for codon in codons if codon for p in codon]        # in the order of the transcript
        self.bases = codon_at(reference, of["chrom"], self.places, of["strand"])
        self.at = {p: n for n, p in enumerate(self.places)}
        self.span = (min(self.places), max(self.places) + 1)

    def residue_after(self, place, size, inserted):
        """The first residue that differs once a piece is put in before `place`, or taken out from it on; None
        where none of these codons differs or the piece lies outside the coding bases."""
        if size < 0:
            gone = {self.at[p] for p in range(place, place - size) if p in self.at}
            text = "".join(b for n, b in enumerate(self.bases) if n not in gone)
        else:
            at = self.at.get(place) if self.strand == "+" else self.at.get(place - 1)
            if at is None:
                return None
            text = self.bases[:at] + (inserted if self.strand == "+" else inserted.translate(shared.COMPLEMENT)[::-1]) + self.bases[at:]
        if text == self.bases:
            return None
        for n in range(0, min(len(text), len(self.bases)) - 2, 3):
            if CODE.get(text[n:n + 3], "?") != CODE.get(self.bases[n:n + 3], "?"):
                return self.start + n // 3
        return None

    def holds(self, place, size, inserted):
        found = self.residue_after(place, size, inserted)
        return found is not None and self.first <= found <= self.last


# ------------------------------------------------------------- where it lies

def transcripts(path, genes):
    """{gene: {transcript, chrom, strand, exons, coding}}: exons and coding as [start, end) in the
    order of the transcript. A gene placed at more than one place is left out."""
    out, twice = {}, set()
    with (gzip.open if str(path).endswith(".gz") else open)(path, "rt", encoding="utf-8") as fh:
        for row in csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"):
            if row["gene"] not in genes:
                continue
            if row["gene"] in out:
                twice.add(row["gene"])
            exons = list(zip(*([int(x) for x in row[c].split(",")] for c in ("exon_starts", "exon_ends"))))
            first, last = (int(row[c]) if row[c].isdigit() else 0 for c in ("coding_start", "coding_end"))
            coding = [(max(a, first), min(b, last)) for a, b in exons]
            out[row["gene"]] = dict(row, exons=exons, coding=coding)
    return {g: r for g, r in out.items() if g not in twice}


def codon_places(of, number):
    """The three places of a codon on the reference, in the order of the transcript, or None."""
    want, at, out = range(3 * number - 3, 3 * number), 0, []
    for a, b in of["coding"] if of["exons"] == sorted(of["exons"], reverse=of["strand"] == "-") else sorted(of["coding"], reverse=of["strand"] == "-"):
        size = max(0, b - a)
        for n in want:
            if at <= n < at + size:
                out.append(a + n - at if of["strand"] == "+" else b - 1 - (n - at))
        at += size
    return out if len(out) == 3 else None


def codon_at(reference, spot_chrom, places, strand):
    bases = "".join(reference.fetch(spot_chrom, p, p + 1).upper() for p in places)
    return bases if strand == "+" else bases.translate(shared.COMPLEMENT)


def place_row(row, known, regions, reference, shift):
    """[Spot] of one row of the hotspot table, or the reason it is not placed."""
    gene, name, kind = row["Gene"].strip(), row["Hotspot"].strip(), row["Match_Type"].strip()
    if kind == "fusion":
        return FUSION
    if kind.startswith("gene_"):
        return WHOLE_GENE
    of = known.get(gene)
    if of is None:
        return "the gene has no transcript, or more than one place, in the table of transcripts"
    residue, spread, exons = RESIDUE.search(name), RANGE.match(kind), EXONS.match(kind)
    frameshift = bool(residue and residue.group(3) == "fs")

    def region(first, last, place):
        ends = [codon_places(of, n) for n in (first, last)]
        if None in ends:
            return f"the transcript {of['transcript']} has no residue {last}"
        places = [p for codon in ends for p in codon]
        return stretch((min(places), max(places) + 1), place, Frame(of, first, last, shift, reference) if frameshift else None)

    def stretch(places, place, frame=None):
        return [Spot(gene, place, of["transcript"], of["strand"], of["chrom"], places, None, pieces, frame) for pieces in (SHORT, LONG)]
    if spread and frameshift:
        return region(int(spread.group(1)), int(spread.group(2)), f"residues {spread.group(1)} to {spread.group(2)}")
    if exons:
        numbers = [int(n) for n in exons.groups() if n]
        if max(numbers) > len(of["exons"]):
            return f"the transcript {of['transcript']} has no exon {max(numbers)}"
        parts = [c for c in (of["coding"][n - 1] for n in numbers) if c[1] > c[0]]
        if len(parts) != len(numbers):
            return f"an exon of {of['transcript']} the row names has no coding base"
        place = ("exons " if len(numbers) > 1 else "exon ") + " to ".join(str(n) for n in numbers)
        return stretch((min(p[0] for p in parts), max(p[1] for p in parts)), place)
    if kind.startswith(PIECES):
        found = [r for r in regions if (r["gene"], r["hotspot"]) == (gene, name)]
        if not found:
            return "the row names a region without its residues"
        return region(int(found[0]["first_residue"]), int(found[0]["last_residue"]), f"residues {found[0]['first_residue']} to {found[0]['last_residue']}")
    if spread:
        numbers, letter = range(int(spread.group(1)), int(spread.group(2)) + 1), None
    elif kind in ("residue", "specific_aa") and residue:
        numbers, letter = [int(residue.group(2))], residue.group(1)
    else:
        return "the row names no residue"
    if frameshift:
        return region(numbers[0], numbers[0], f"{letter}{numbers[0]}")
    out = []
    for number in numbers:
        places = codon_places(of, number)
        if places is None:
            return f"the transcript {of['transcript']} has no residue {number}"
        here = CODE.get(codon_at(reference, of["chrom"], places, of["strand"]), "?")
        if letter and here != letter:
            return f"residue {number} of {of['transcript']} is {here} and not {letter}"
        out.append(Spot(gene, f"{here}{number}", of["transcript"], of["strand"], of["chrom"], places, here, None, None))
    return out


def spaced(text):
    return text.strip().replace("_", " ")


def spots(rows, known, regions, reference, limits):
    """([Spot], [(gene, name, reason, rows, diseases)]): the hotspots, each once (a region twice, for its two
    lines), and the rows not placed."""
    held, left = {}, {}
    for row in rows:
        gene, name = row["Gene"].strip(), row["Hotspot"].strip()
        found = place_row(row, known, regions, reference, limits["allele_shift_bp"])
        for spot in found if isinstance(found, list) else ():
            spot = held.setdefault((gene, spot.pieces, spot.places if spot.pieces else tuple(spot.places)), spot)
            change = RESIDUE.search(name)
            spot.named.add(change.group(3) if change and change.group(3) not in (None, "fs") else None)
            spot.rows.append(name)
            spot.diseases.append(spaced(row["Disease_Context"]))
        if not isinstance(found, list):
            of = left.setdefault((gene, name, found), ([], []))
            of[0].append(name)
            of[1].append(spaced(row["Disease_Context"]))
    return list(held.values()), [(*key, *of) for key, of in left.items()]


# ------------------------------------------------------------- the reads

def codon_reads(bam, spot, limits, rules):
    """(reads by name, those with a base of low quality, those with a gap): each {name: (codon,
    reverse, read)}, the codon in the direction of the transcript."""
    good, low, gap = {}, {}, {}
    start, end = spot.span
    for read in bam.fetch(spot.chrom, start, end):
        if not shared.usable(read, limits) or read.reference_start > start or read.reference_end < end or read.query_name in good or read.query_name in low:
            continue
        walked = allele_molecules.Aligned(read)
        at = [query_place(walked, p) for p in spot.places]
        if None in at:
            gap[read.query_name] = (None, read.is_reverse, read)
            continue
        bases = "".join(read.query_sequence[q] for q in at).upper()
        codon = bases if spot.strand == "+" else bases.translate(shared.COMPLEMENT)
        poor = read.query_qualities is not None and min(read.query_qualities[q] for q in at) < rules["base_min_quality"]
        (low if poor else good)[read.query_name] = (codon, read.is_reverse, read)
    return good, low, gap


def query_place(walked, place):
    i = allele_molecules.bisect_right(walked.starts, place) - 1
    if i < 0 or place >= walked.blocks[i][1]:
        return None
    return walked.blocks[i][2] + place - walked.blocks[i][0]


def pieces_of(read):
    """[(place, length, inserted bases)] of the inserted and deleted pieces of a record."""
    place, at, out = read.reference_start, 0, []
    for op, n in read.cigartuples:
        if op in (0, 7, 8):
            place, at = place + n, at + n
        elif op in (2, 3):
            out.append((place, -n, ""))
            place += n
        elif op == 1:
            out.append((place, n, read.query_sequence[at:at + n].upper()))
            at += n
        elif op == 4:
            at += n
    return out


def wanted(spot, piece, rules):
    """Whether a piece is one of the line of this hotspot."""
    place, size, inserted = piece
    if (abs(size) < rules["piece_min_bp"]) != (spot.pieces == SHORT):
        return False
    return not spot.frame or size % 3 != 0 and spot.frame.holds(place, size, inserted)


def piece_reads(bam, spot, limits, rules):
    """{name: ([(place, length)], reverse, read)}: the reads that cover the region from end to end, or
    carry a piece in it."""
    out, (start, end) = {}, spot.read_over
    for read in bam.fetch(spot.chrom, start, end):
        if not shared.usable(read, limits) or read.query_name in out:
            continue
        gaps = [(p, n) for p, n, bases in pieces_of(read) if p < end and p - min(n, 0) > start and wanted(spot, (p, n, bases), rules)]
        if gaps or (read.reference_start <= start and read.reference_end >= end):
            out[read.query_name] = (gaps, read.is_reverse, read)
    return out


def near(one, other, limits):
    """Whether two pieces can be one allele, as bin/allele_molecules.py takes a read for one."""
    (p, n), (q, m) = one, other
    return (n > 0) == (m > 0) and abs(p - q) <= limits["allele_shift_bp"] and abs(n - m) <= max(abs(n), abs(m)) * limits["allele_length_pct"] // 100


def piece_changes(reads, limits):
    """[(place, length)]: the commonest pieces first, each standing for those near it."""
    counts = Counter(g for gaps, _r, _read in reads.values() for g in gaps)
    out = []
    for one in sorted(counts, key=lambda g: (-counts[g], g)):
        if not any(near(one, other, limits) for other in out):
            out.append(one)
    return out


def molecules_of(names, reads, pairing):
    pieces, pores = {}, {}
    for name in names:
        read = reads[name][2]
        pieces[name] = strand_pairs.pieces(read)
        pore = strand_pairs.pore_of({t: str(read.get_tag(t)) for t in allele_molecules.TAGS if read.has_tag(t)})
        if pore is not None:
            pores[name] = pore
    return len(names) - len(strand_pairs.strand_pairs(pieces, pores, *pairing))


# ------------------------------------------------------------- the callers

def called_rows(table, spot, shift):
    """The rows a caller calls near a hotspot, from the indexed table of all variants."""
    if table is None or spot.chrom not in table.contigs:
        return []
    start, end = spot.span
    out = []
    for line in table.fetch(spot.chrom, max(0, start - shift - 1), end + shift + 1):
        row = dict(zip(table.names, line.split("\t")))
        if row["VariantCaller_Count"].isdigit() and int(row["VariantCaller_Count"]):
            out.append(row)
    return out


def said_by(rows):
    """(the callers, the filters) of rows, in words."""
    if not rows:
        return NO_CALLER, NONE
    callers = sorted({c.strip() for r in rows for c in re.split(r"[,;|&]", r["Callers"]) if c.strip()})
    return ", ".join(callers), ", ".join(sorted({r["Filter"] for r in rows}))


def codon_callers(rows, spot, codon, reference_codon):
    """The rows that turn the codon of the reference into this one."""
    out = []
    for row in rows:
        ref, alt, start = row["Ref"].upper(), row["Alt"].upper(), int(row["Start"]) - 1
        if len(ref) != len(alt) or not allele_molecules.BASES.match(ref) or not allele_molecules.BASES.match(alt):
            continue
        made = list(reference_codon)
        for n, place in enumerate(spot.places):
            if start <= place < start + len(alt):
                made[n] = alt[place - start] if spot.strand == "+" else alt[place - start].translate(shared.COMPLEMENT)
        if "".join(made) == codon:
            out.append(row)
    return out


def piece_callers(rows, spot, piece, limits):
    out = []
    for row in rows:
        ref, alt, start = row["Ref"].upper(), row["Alt"].upper(), int(row["Start"]) - 1
        if not allele_molecules.BASES.match(ref) or not allele_molecules.BASES.match(alt):
            if row["Alt"].startswith("<") and piece[1] > 0 and spot.span[0] - 1 <= start <= spot.span[1]:
                out.append(row)
            continue
        same, before, after = allele_molecules.change_of(ref, alt)
        if len(after) != len(before) and near(piece, (start + same, len(after) - len(before)), limits):
            out.append(row)
    return out


# ------------------------------------------------------------- one hotspot

def share(k, n):
    return f"{100 * k / n:.1f}" if n else "0.0"


def cpg_kind(reference, spot, codon, own):
    """Whether every base that differs is C to T or G to A at a CpG of the reference."""
    turn = (lambda b: b) if spot.strand == "+" else (lambda b: b.translate(shared.COMPLEMENT))
    differ = [(p, turn(a), turn(b)) for p, a, b in zip(spot.places, own, codon) if a != b]
    return bool(differ) and all(shared.at_cpg(reference, spot.chrom, p, a, b) for p, a, b in differ)


def read_codon(spot, bam, normals, table, reference, limits, rules, words, pairing):
    """(counts of the hotspot, [change]) of a residue."""
    own = codon_at(reference, spot.chrom, spot.places, spot.strand)
    good, low, gap = codon_reads(bam, spot, limits, rules)
    theirs = [codon_reads(b, spot, limits, rules)[0] for _n, b in normals or []]
    rows, changes = called_rows(table, spot, 3), []
    seen = Counter(c for c, _r, _read in good.values() if c != own)
    for codon in list(seen) + sorted({c for c, _r, _read in low.values() if c != own} - set(seen)):
        with_it = [n for n, r in good.items() if r[0] == codon]
        amino = CODE.get(codon, "?")
        there = [(sum(1 for c in t.values() if c[0] == codon), len(t)) for t in theirs]
        if amino == spot.letter:
            row_change = "no: the amino acid stays"
        else:
            row_change = "yes" if None in spot.named or amino in spot.named else "no: another change at the residue"
        differ = [n for n in range(3) if codon[n] != own[n]]
        order = sorted(differ, key=lambda n: spot.places[n])
        turn = (lambda b: b) if spot.strand == "+" else (lambda b: b.translate(shared.COMPLEMENT))
        changes.append(dict(change=f"{spot.letter}{spot.place[1:]}{'=' if amino == spot.letter else amino}", codon=f"{own}>{codon}", row_change=row_change, names=with_it,
                            low_quality_reads=sum(1 for c in low.values() if c[0] == codon), called=codon_callers(rows, spot, codon, own),
                            cpg_change="yes" if cpg_kind(reference, spot, codon, own) else "no", there=there,
                            position=",".join(str(spot.places[n] + 1) for n in order), ref=",".join(turn(own[n]) for n in order), alt=",".join(turn(codon[n]) for n in order)))
    return dict(reads=good, low=len(low), gap=len(gap), there=[(sum(1 for c in t.values() if c[0] != own), len(t)) for t in theirs]), changes


def read_pieces(spot, bam, normals, table, reference, limits, rules, words, pairing):
    """The same of a region that is read for inserted and deleted pieces."""
    reads = piece_reads(bam, spot, limits, rules)
    theirs = [piece_reads(b, spot, limits, rules) for _n, b in normals or []]
    rows, changes = called_rows(table, spot, limits["allele_shift_bp"]), []
    for piece in piece_changes(reads, limits):
        place, size = piece

        def holds(of):
            return [n for n, (gaps, _r, _read) in of.items() if any(near(piece, g, limits) for g in gaps)]
        with_it = holds(reads)
        at = place + 1 if size < 0 else place
        what = f"{abs(size)} bp {'inserted' if size > 0 else 'deleted'} at {at}"
        changes.append(dict(change=what, codon=NONE, row_change="yes", names=with_it, low_quality_reads=0, called=piece_callers(rows, spot, piece, limits), cpg_change="no",
                            there=[(len(holds(t)), len(t)) for t in theirs], position=str(at), ref=NONE, alt=NONE))
    return dict(reads=reads, low=0, gap=0, there=[(sum(1 for c in t.values() if c[0]), len(t)) for t in theirs]), changes


def make(spot, *given):
    """(row of the hotspot, [row of a change])."""
    _bam, normals, _table, _reference, _limits, rules, words, pairing = given
    counts, changes = (read_pieces if spot.pieces else read_codon)(spot, *given)
    reads = counts["reads"]
    n, reverse = len(reads), sum(1 for r in reads.values() if r[1])
    name, out = spot.name(words), []
    for c in changes:
        k, back = len(c["names"]), sum(1 for x in c["names"] if reads[x][1])
        in_words, others, of = shared.in_normals(c["there"], rules, words)
        verdict = shared.word(k, n, others, of, rules) if k else shared.TOO_FEW
        callers, labels = said_by(c["called"])
        out.append(dict(hotspot=name, change=c["change"], codon=c["codon"], row_change=c["row_change"], reads=k, forward=k - back, reverse=back,
                        molecules=molecules_of(c["names"], reads, pairing), share_pct=share(k, n), low_quality_reads=c["low_quality_reads"], callers=callers, caller_filter=labels,
                        cpg_change=c["cpg_change"], normals=in_words if normals is not None else NONE, normals_changed=others, normals_reads=of,
                        word=words[verdict] if normals is not None else NONE, position=c["position"], ref=c["ref"], alt=c["alt"], verdict=verdict))
    out.sort(key=lambda r: (r["verdict"] != shared.ABOVE, r["row_change"] != "yes", -r["reads"], r["change"], r["codon"]))
    seen = [r for r in out if r["reads"]]
    changed = len({x for c in changes for x in c["names"]})
    every_in_words, *every = shared.in_normals(counts["there"], rules, words)
    state = READ if n >= rules["hotspot_min_reads"] else NOT_READ
    missed = min(100.0, -100 * math.log(1 - rules["missed_certainty_pct"] / 100) / n) if n else 100.0
    standing = STANDINGS[0] if any(r["verdict"] == shared.ABOVE for r in seen) else STANDINGS[1] if seen else STANDINGS[2] if state == READ else NOT_READ
    lead, largest = seen[0] if seen else None, f"{missed:.0f}" if missed >= 1 else f"{missed:.1f}"
    row = dict(hotspot=name, gene=spot.gene, place=spot.place, looked_for=words[spot.pieces] if spot.pieces else "the codon", rows=", ".join(dict.fromkeys(spot.rows)),
               diseases=", ".join(dict.fromkeys(spot.diseases)), transcript=spot.transcript, chrom=spot.chrom, start=spot.span[0] + 1, end=spot.span[1], strand=spot.strand, state=state,
               reason=NONE if state == READ else f"fewer than {rules['hotspot_min_reads']} reads", reads=n, reads_forward=n - reverse, reads_reverse=reverse,
               low_quality_reads=counts["low"], gap_reads=counts["gap"], changed_reads=changed, changes_n=len(seen),
               said=("not read: " if state != READ else "") + f"{changed} of {n} reads" + ("" if changed or state != READ else f"; up to {largest}% could be missed"), largest_missed_pct=NONE if changed else largest,
               said_normals=every_in_words if normals is not None else NONE,
               said_word=words[shared.word(changed, n, *every, rules) if changed else shared.TOO_FEW] if normals is not None else NONE,
               standing=standing, order=STANDINGS.index(standing) + 1,
               above_uncalled="yes" if any(r["verdict"] == shared.ABOVE and r["callers"] == NO_CALLER for r in seen) else "no",
               below_uncalled="yes" if any(r["callers"] == NO_CALLER for r in seen) and not any(r["verdict"] == shared.ABOVE and r["callers"] == NO_CALLER for r in seen) else "no",
               page_position=lead["position"].split(",")[0] if lead else (spot.span[0] + spot.span[1]) // 2 + 1,
               reads_only=READS_ONLY if lead and lead["callers"] == NO_CALLER else NONE,
               changes=";".join("|".join(str(r[c]) for c in ("change", "codon", "row_change", "reads", "share_pct", "forward", "reverse", "molecules", "low_quality_reads", "callers", "caller_filter",
                                                            "cpg_change", "normals", "word")) for r in out) or NONE)
    row.update({f"change{more}": NONE if lead is None else lead[c] for more, c in (("", "change"), ("_reads", "reads"), ("_share_pct", "share_pct"), ("_molecules", "molecules"), ("_callers", "callers"),
                                                                                  ("_normals", "normals"))}, word=NONE if lead is None else lead["word"],
               change_reads=lead["reads"] if lead else 0, change_share_pct=lead["share_pct"] if lead else "0.0",
               change_strands=NONE if lead is None else f"{lead['forward']} forward, {lead['reverse']} reverse")
    return row, out


def not_placed(gene, name, reason, rows, diseases):
    row = dict.fromkeys(HOTSPOT_COLUMNS, NONE)
    row.update(hotspot=f"{gene} {name}", gene=gene, place=name, rows=", ".join(dict.fromkeys(rows)), diseases=", ".join(dict.fromkeys(diseases)), state=NOT_PLACED, reason=reason, said=NOT_PLACED,
               standing=NOT_PLACED, order=len(STANDINGS), above_uncalled="no", below_uncalled="no")
    return row


class Table:
    """The indexed table of all variants of the sample."""

    def __init__(self, path):
        import pysam
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            header = next(ln for ln in fh if not ln.startswith("##") and (not ln.startswith("# ")))
        self.names = header.lstrip("#").rstrip("\n").split("\t")
        self.file = pysam.TabixFile(str(path))
        self.contigs = set(self.file.contigs)
        lacking = [c for c in ("Start", "Ref", "Alt", "Callers", "Filter", "VariantCaller_Count") if c not in self.names]
        if lacking:
            raise shared.ReadError(f"{Path(path).name}: no column {', '.join(lacking)}")

    def fetch(self, *where):
        return self.file.fetch(*where)


def write(path, columns, rows, head):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        fh.write(head)
        out = csv.DictWriter(fh, columns, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        out.writeheader()
        out.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("hotspots", "regions", "transcripts", "bam", "reference", "read-rules", "fact-rules", "rules", "output", "output-changes"):
        ap.add_argument("--" + name, required=True, type=Path)
    ap.add_argument("--variants", type=Path, help="The table of all variants of the sample, with its index; without it no caller is named.")
    ap.add_argument("--normals", type=Path, help="The table of the normals of the panel; without it nothing is compared.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    import pysam
    try:
        limits, (rules, words) = alignment_facts.load(args.fact_rules), shared.load_rules(args.read_rules)
        evidence = evidence_rules.load(args.rules)
        pairing = tuple(evidence_rules.needed(evidence, name, args.rules) for name in ("strand_pair_max_gap_s", "strand_pair_min_cover_pct"))
        rows = shared.rows_of(args.hotspots, ["Gene", "Hotspot", "Match_Type", "Disease_Context"])
        regions = shared.rows_of(args.regions, ["gene", "hotspot", "first_residue", "last_residue", "basis"])
        normal_record.use(args.reference)
        normals = shared.normals_of(args.normals, args.bam, lambda path: normal_record.opened(path, base_min_quality=rules["base_min_quality"]))
        table = Table(args.variants) if args.variants else None
        with pysam.AlignmentFile(str(args.bam)) as bam, pysam.FastaFile(str(args.reference)) as reference:
            placed, left = spots(rows, transcripts(args.transcripts, {r["Gene"].strip() for r in rows}), regions, reference, limits)
            made = [make(spot, bam, normals, table, reference, limits, rules, words, pairing) for spot in placed]
    except (alignment_facts.FactError, evidence_rules.RulesError, shared.ReadError, OSError, ValueError) as exc:
        sys.stderr.write(f"hotspot_reads: {exc}\n")
        return 1
    hotspots = [m[0] for m in made] + [not_placed(*one) for one in left]
    hotspots.sort(key=lambda r: (r["order"], -(r["change_reads"] if isinstance(r["change_reads"], int) else 0), r["gene"], r["start"] if isinstance(r["start"], int) else 0))
    head = (f"# The reads at every hotspot of the panel on GRCh38, whatever the callers say, and the same in {len(normals or [])} normals. No call is made from this and nothing is filtered by it.\n")
    write(args.output, HOTSPOT_COLUMNS, hotspots, head)
    write(args.output_changes, CHANGE_COLUMNS, [c for h in hotspots for row, changes in made if row is h for c in changes], head)
    count = Counter(h["standing"] for h in hotspots)
    sys.stderr.write("hotspot_reads: " + "; ".join(f"{s}: {count[s]}" for s in STANDINGS) + f"; {len(normals or [])} normals\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
