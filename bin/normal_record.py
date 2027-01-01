#!/usr/bin/env python3
"""
normal_record.py

The small record of one normal: what the lists, the strand line, the reads at the hotspots, the known places and the
copy number need of a healthy person's sample, so that its alignments are not read again. Made once by
tools/normals.py; read by opened(), which gives what pysam.AlignmentFile gives.

A record is a folder:

  record.tsv             the head: version of the record, panel, bins, references, versions of the aligner and the pipeline, limits
  hg38.cram              every read on GRCh38 with its one place: bases, strand, mapping quality, inserted and deleted pieces.
                         Of the quality of a base only whether it is below base_min_quality. No clipped ends, no tags, a number for a name
  t2t.cram               every alignment to T2T-CHM13: place, strand, mapping quality, deletions, insertions of insertion_bp or more; of a
                         read that is split, clipped by clip_bp or broken by gap_bp every insertion, the clipped ends and the other parts (SA). No bases
  split_hg38.cram        of those reads all alignments to GRCh38, without bases,
                         with pore and time. So it can be said later whether such a read is whole there, and which two are one molecule
  results/               the tables of the run the lists are made from, in the folders of the run
  counts.tsv.gz, depth.tsv.gz     the bins of the copy number and of the gene-level step
  identity.tsv.gz        the genotypes at the sites the persons are compared by
  basecalling.tsv        the model, the software, the kit and the flow cell
  MD5SUMS.txt            the files

The number of a read that is split, clipped or broken is made from its name by a checksum, so it is the same in every file and on every
server; the name cannot be read from it. All others are counted through.

Position for position both files hold what the alignment holds, over the whole genome. Left out are reads that are not
placed, and duplicates and failed reads, which no step counts.

A record holds the variants of a healthy person: it is kept like the sequencer's files and is never put into a repository.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from array import array
from bisect import bisect_left
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cnv_normals        # noqa: E402
import normal_reads       # noqa: E402

__version__ = "0.1.0"
RULES = ("record_version", "insertion_bp", "clip_bp", "gap_bp", "stretch_bp", "slice_reads")
HEAD, SUMS = normal_reads.RECORD_HEAD, "MD5SUMS.txt"
HG38, T2T, SPLIT = "hg38.cram", "t2t.cram", "split_hg38.cram"
BELOW, NOT_BELOW = 2, 30                                 # the two qualities a base can have
PORE = ("ch", "mx", "st", "du")
LEFT_OUT = 0x4 | 0x100 | 0x200 | 0x400                   # not placed, secondary, failed, duplicate
# what two records, or a record and the tool that reads it, have to share. The commit of the pipeline is written down and not compared
COMPARED = ("record_version", "panel", "panel_t2t", "panel_hg38", "cnv_bins", "reference_t2t", "reference_hg38", "aligner_t2t", "aligner_hg38", "pipeline",
            "base_min_quality", "insertion_bp", "clip_bp", "gap_bp")
REFERENCE = {}


class RecordError(normal_reads.ReadError):
    pass


# ------------------------------------------------------------- reading

def use(reference):
    """The FASTA file of GRCh38 the bases of hg38.cram are told from; given once in every process that opens a record."""
    REFERENCE["hg38"] = str(reference)


def is_record(path):
    return Path(path).suffix == ".cram" and (Path(path).parent / HEAD).is_file()


def head_of(folder):
    """{key: value} of the head of a record."""
    _h, _c, rows = cnv_normals.read_table(Path(folder) / HEAD, ("key", "value"))
    return {r[0]: r[1] for r in rows}


def opened(path, **limits):
    """An alignment, or that part of a record. `limits` are the values the reader works with: a record made by others is refused."""
    import pysam
    if not is_record(path):
        return pysam.AlignmentFile(str(path))
    head = head_of(Path(path).parent)
    for name, value in dict(limits, record_version=1).items():
        if head.get(name) != str(value):
            raise RecordError(f"the record of normal {head.get('normal')} was made with {name} {head.get(name)} and not {value}: it has to be made again")
    if Path(path).name != HG38:
        return pysam.AlignmentFile(str(path))
    if "hg38" not in REFERENCE:
        raise RecordError("a record is read with the reference it was made with: none was given")
    return pysam.AlignmentFile(str(path), reference_filename=REFERENCE["hg38"])


def differences(one, other):
    """The values of two heads that have to be the same and are not."""
    return [f"{k}: {one.get(k, 'none')} and {other.get(k, 'none')}" for k in COMPARED if one.get(k) != other.get(k)]


# ------------------------------------------------------------- making

def number_of(name):
    return int.from_bytes(hashlib.blake2b(name.encode(), digest_size=7).digest(), "big")


def is_broken(cigar, rules):
    """Whether the read is clipped or broken by the limits."""
    return any(op in (4, 5) and n >= rules["clip_bp"] or op in (1, 2, 3) and n >= rules["gap_bp"] for op, n in cigar)


def plainer(cigar, insertion_bp=0):
    """The alignment with one sign for a match and a mismatch and one for a clipped end. With a limit its small insertions and its
    clipped ends are left out: of a read that is split or broken all stay, so that a place in it can be counted."""
    out = []
    for op, n in cigar:
        op = 0 if op in (7, 8) else 4 if op == 5 else op
        if op == 6 or insertion_bp and (op == 4 or op == 1 and n < insertion_bp):
            continue
        if out and out[-1][0] == op:
            out[-1] = (op, out[-1][1] + n)
        else:
            out.append((op, n))
    return out


def stretches(references, lengths, size):
    """[(contig, start, end)]: the genome in pieces; a read belongs to the one it starts in."""
    return [(c, a, min(a + size, n)) for c, n in zip(references, lengths) for a in range(0, n, size)]


def header_of(bam, sums=None):
    import pysam
    def contig(name, length):
        return dict(SN=name, LN=length, **(dict(M5=sums[name]) if sums else {}))
    runs = [dict(ID=f"run{i}") for i, _rg in enumerate(bam.header.to_dict().get("RG", []), 1)]
    return pysam.AlignmentHeader.from_dict(dict(HD=dict(VN="1.6", SO="coordinate"), SQ=[contig(n, x) for n, x in zip(bam.references, bam.lengths)], **(dict(RG=runs) if runs else {})))


def writer(path, header, reference, rules):
    import pysam
    options = [b"version=3.1", b"level=9", b"seqs_per_slice=%d" % rules["slice_reads"]]
    if not reference:
        return pysam.AlignmentFile(str(path), "wc", header=header, format_options=options + [b"no_ref=1"])
    return pysam.AlignmentFile(str(path), "wc", header=header, format_options=options, reference_filename=str(reference))


def record_like(read, header, name):
    import pysam
    out = pysam.AlignedSegment(header)
    out.query_name, out.flag, out.reference_id, out.reference_start, out.mapping_quality = name, read.flag & 0x810, read.reference_id, read.reference_start, read.mapping_quality
    return out


def t2t_stretch(job):
    """One stretch of T2T; gives the numbers of its reads that are split, clipped or broken."""
    import pysam
    path, n, (contig, start, end), target, rules, _reference, sums, *_hg38 = job
    found, own = array("Q"), 0
    with pysam.AlignmentFile(str(path)) as bam:
        header = header_of(bam, sums)
        with writer(target, header, None, rules) as out:
            for read in bam.fetch(contig, start, end):
                if read.flag & LEFT_OUT or read.reference_start < start:
                    continue
                parts = read.get_tag("SA") if read.has_tag("SA") else None
                kept = bool(parts) or is_broken(read.cigartuples, rules)
                own += 1
                if kept:
                    found.append(number_of(read.query_name))
                one = record_like(read, header, f"s{found[-1]}" if kept else f"{n}:{own}")
                one.cigartuples = plainer(read.cigartuples, 0 if kept else rules["insertion_bp"])
                if parts:
                    one.set_tag("SA", parts)
                out.write(one)
    return found


def hg38_stretch(job):
    """One stretch of GRCh38: its reads, and the alignments of the reads that T2T splits."""
    import pysam
    path, n, (contig, start, end), target, rules, reference, sums, numbers, low = job
    table = bytes(BELOW if q < low else NOT_BELOW for q in range(256))
    wanted = memoryview(Path(numbers).read_bytes()).cast("Q")
    own = 0
    with pysam.AlignmentFile(str(path)) as bam:
        header = header_of(bam, sums)
        runs = {rg["ID"]: f"run{i}" for i, rg in enumerate(bam.header.to_dict().get("RG", []), 1)}
        with writer(target, header, reference, rules) as out, writer(f"{target}.split", header, None, rules) as split:
            for read in bam.fetch(contig, start, end):
                if read.flag & LEFT_OUT or read.reference_start < start:
                    continue
                number = number_of(read.query_name)
                at = bisect_left(wanted, number)
                if at < len(wanted) and wanted[at] == number:
                    one = record_like(read, header, f"s{number}")
                    one.cigartuples = plainer(read.cigartuples)
                    if read.has_tag("SA"):
                        one.set_tag("SA", read.get_tag("SA"))
                    for tag in PORE:
                        if read.has_tag(tag):
                            one.set_tag(tag, *read.get_tag(tag, with_value_type=True))
                    if read.has_tag("RG") and read.get_tag("RG") in runs:
                        one.set_tag("RG", runs[read.get_tag("RG")])
                    split.write(one)
                if read.flag & normal_reads.SKIPPED or not read.query_sequence:
                    continue
                own += 1
                one = record_like(read, header, f"{n}:{own}")
                one.cigartuples = [c for c in read.cigartuples if c[0] not in (4, 5)]
                one.query_sequence = read.query_alignment_sequence
                if read.query_qualities is not None:
                    one.query_qualities = array("B", read.query_alignment_qualities.tobytes().translate(table))
                out.write(one)
    return own


def joined(parts, target):
    import pysam
    pysam.cat("-o", str(target), *map(str, parts), catch_stdout=False)
    for p in parts:
        Path(p).unlink()
    pysam.index(str(target))


def make_reads(t2t, hg38, reference, sums, folder, rules, low, threads):
    """The three files of reads of a record, in its folder. `reference`: GRCh38; `sums`: base_sums of both."""
    import pysam
    folder = Path(folder)
    parts = folder / "parts"
    parts.mkdir()
    numbers = parts / "numbers"
    with ProcessPoolExecutor(threads) as pool:
        for path, work, name in ((t2t, t2t_stretch, T2T), (hg38, hg38_stretch, HG38)):
            with pysam.AlignmentFile(str(path)) as bam:
                every = stretches(bam.references, bam.lengths, rules["stretch_bp"])
                held = {s.contig for s in bam.get_index_statistics() if s.mapped}
            jobs = [(path, n, s, parts / f"{n}.cram", rules, reference, sums[name == HG38], numbers, low) for n, s in enumerate(every, 1) if s[0] in held]
            found = list(pool.map(work, jobs))
            if name == T2T:
                numbers.write_bytes(array("Q", sorted(set().union(*found))).tobytes())
            joined([j[3] for j in jobs], folder / name)
            if name == HG38:
                joined([f"{j[3]}.split" for j in jobs], folder / SPLIT)
    numbers.unlink()
    parts.rmdir()


# ------------------------------------------------------------- the same record twice

def reads_in(path, reference=None):
    """Every read of a file as the steps see it."""
    import pysam
    with pysam.AlignmentFile(str(path), **(dict(reference_filename=str(reference)) if reference else {})) as bam:
        for r in bam:
            yield (r.query_name, r.flag, r.reference_name, r.reference_start, r.mapping_quality, r.cigarstring, r.query_sequence, r.query_qualities and r.query_qualities.tobytes(),
                   sorted((t, str(v)) for t, v in r.get_tags() if t not in ("MD", "NM")))


def compared(one, other, reference):
    """What differs between two records of one normal, made on two servers for example; [] where nothing does."""
    one, other = Path(one), Path(other)
    a, b = head_of(one), head_of(other)
    out = [f"{HEAD}: {k}" for k in sorted(set(a) | set(b)) if k not in ("made", "commit") and a.get(k) != b.get(k)]
    names = [{str(p.relative_to(f)) for p in f.rglob("*") if p.is_file() and p.suffix not in (".crai",) and p.name not in (HEAD, SUMS)} for f in (one, other)]
    out += [f"only in one of them: {n}" for n in sorted(names[0] ^ names[1])]
    for n in sorted(names[0] & names[1]):
        if n.endswith(".cram"):
            read = [reads_in(f / n, reference if n == HG38 else None) for f in (one, other)]
            at = 0
            while True:
                x, y = next(read[0], None), next(read[1], None)
                if x != y:
                    out.append(f"{n}: read {at + 1} differs")
                if x != y or x is None:
                    break
                at += 1
        elif cnv_normals.content_sha256(one / n) != cnv_normals.content_sha256(other / n):
            out.append(n)
    return out


def write_sums(folder):
    folder = Path(folder)
    lines = []
    for p in sorted(p for p in folder.rglob("*") if p.is_file() and p.name != SUMS):
        h = hashlib.md5()
        with open(p, "rb") as fh:
            while block := fh.read(1 << 22):
                h.update(block)
        lines.append(f"{h.hexdigest()}  {p.relative_to(folder)}\n")
    (folder / SUMS).write_text("".join(lines), encoding="utf-8")


def contig_sum(job):
    import pysam
    fasta, name = job
    with pysam.FastaFile(str(fasta)) as fa:
        return name, hashlib.md5(fa.fetch(name).upper().encode()).hexdigest()


def base_sums(fasta, threads=1):
    """{contig: the checksum of its bases} of a reference, whatever its lines look like."""
    import pysam
    with pysam.FastaFile(str(fasta)) as fa:
        jobs = [(fasta, name) for name in fa.references]
    with ProcessPoolExecutor(threads) as pool:
        return dict(pool.map(contig_sum, jobs, chunksize=8))


def sum_of(sums):
    return hashlib.sha256("".join(f"{k} {v}\n" for k, v in sums.items()).encode()).hexdigest()[:16]


def aligner_of(path):
    """The aligner and its version, from the head of an alignment."""
    import pysam
    with pysam.AlignmentFile(str(path)) as bam:
        said = [p for p in bam.header.to_dict().get("PG", []) if p.get("PN") == "minimap2"]
    return f"{said[0]['PN']} {said[0].get('VN', '')}" if said else "none"


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--same", nargs=2, required=True, type=Path, metavar=("RECORD", "RECORD"), help="Says whether two records of one normal are equal, read by read.")
    ap.add_argument("--reference-hg38", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    out = compared(*a.same, a.reference_hg38)
    csv.writer(sys.stdout, delimiter="\t", lineterminator="\n").writerows([[x] for x in out or ["equal"]])
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
