#!/usr/bin/env python3
"""
type_breakends_by_orientation.py

Before the merge of the structural variant callers: write a breakend whose two
ends lie on one chromosome, and whose orientation is that of a deletion or of
a tandem duplication, as a record of that type.

Why
---
Callers do not agree on how they write a junction inside one chromosome. Some
write a deletion as a typed record (SVTYPE=DEL with END); some write every
junction as a pair of breakends (SVTYPE=BND, the mate in ALT), whatever it is.
SURVIVOR reads a breakend with both ends on one chromosome as an inversion,
with the strands of an inversion, without looking at its orientation. With
"same type required" in the merge, the breakend of a deletion then cannot
join the deletion records of the other callers. It forms a second row, typed
INV, at the same two positions, and takes into that row any low-support
inversion record another caller has there.

The orientation of a breakend is in its ALT field (VCF 4.2, section 5.4),
whatever the caller:

    ALT       this end   mate end
    t[p[         +          -       the piece right of p follows t
    t]p]         +          +       the piece left of p, reversed, follows t
    ]p]t         -          +       the piece left of p precedes t
    [p[t         -          -       the piece right of p, reversed, precedes t

Taking the end with the lower position first:

    + -   the left piece ends, the right piece begins: a deletion
    - +   the right piece is followed by the left piece: a tandem duplication
    + +   or  - -   an inversion junction

What is changed
---------------
Only a record with SVTYPE=BND (or TRA), a mate in ALT on the same chromosome,
and orientation + - or - +. It is written at the lower position as

    ALT     <DEL> or <DUP>
    INFO    SVTYPE=DEL or DUP; END=<higher position>; SVLEN (negative for a
            deletion); STRANDS=+- or -+; BND_ALT=<the ALT as the caller
            wrote it>; every other field of the caller kept

Its mate, where the file holds it (linked by MATEID or MATE_ID, or found at
the mate position pointing back), is dropped: one junction, one record.

Not changed: a breakend between two chromosomes; a breakend with an inversion
orientation (SURVIVOR already reads it as an inversion); every record that is
not a breakend; a breakend whose ALT cannot be read. The caller's own file is
not touched: this runs on the copy that enters the merge.

No gene, locus or sample is named here; the rule is the orientation.

Usage
-----
    type_breakends_by_orientation.py <in.vcf[.gz]> --output out.vcf

Standard library only.
"""

import argparse
import gzip
import re
import sys

VERSION = "0.1.0"

# (this end, mate end) for the four forms of a breakend ALT
_ALT_FORMS = (
    (re.compile(r"^[^\[\]]+\[([^\[\]]+):(\d+)\[$"), "+", "-"),
    (re.compile(r"^[^\[\]]+\]([^\[\]]+):(\d+)\]$"), "+", "+"),
    (re.compile(r"^\]([^\[\]]+):(\d+)\][^\[\]]+$"), "-", "+"),
    (re.compile(r"^\[([^\[\]]+):(\d+)\[[^\[\]]+$"), "-", "-"),
)
ORIENTATION_TYPE = {"+-": "DEL", "-+": "DUP", "++": "INV", "--": "INV"}
RETYPED = ("DEL", "DUP")


def open_any(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path, "rt")


def read_breakend(alt):
    """(mate chromosome, mate position, this end, mate end) of a breakend
    ALT, or None where the ALT is not one of the four forms."""
    for pattern, here, there in _ALT_FORMS:
        m = pattern.match(alt)
        if m:
            return m.group(1), int(m.group(2)), here, there
    return None


def orientation(pos, mate_pos, here, there):
    """The two signs with the end of the lower position first."""
    return here + there if pos <= mate_pos else there + here


def junction_type(chrom, pos, alt):
    """(type, orientation, lower position, higher position) of a breakend
    with both ends on `chrom`; None for a breakend between chromosomes or an
    ALT that is not a breakend. The type is DEL, DUP or INV."""
    seen = read_breakend(alt)
    if seen is None:
        return None
    mate_chrom, mate_pos, here, there = seen
    if mate_chrom != chrom:
        return None
    code = orientation(pos, mate_pos, here, there)
    return ORIENTATION_TYPE[code], code, min(pos, mate_pos), max(pos, mate_pos)


def record_class(svtype, chrom, pos, alt):
    """What one record of a caller describes: DEL, DUP, INV, INS, or TRA for
    a junction between two chromosomes. A breakend within one chromosome is
    read by its orientation, as above; a typed record by its type. Used by
    the steps after the merge that go back to the callers' own files, so
    that they read a record the way the merge was given it."""
    t = (svtype or "").upper()
    if t in ("BND", "TRA"):
        seen = junction_type(chrom, pos, alt or "")
        return seen[0] if seen else "TRA"
    for kind in ("DEL", "DUP", "INV", "INS"):
        if t.startswith(kind):
            return kind
    return t


def row_class(sv_type, chrom_a, chrom_b, strands):
    """What one row of the annotated table describes, in the same words.
    Within one chromosome the orientation decides where the row has one
    (as the annotator's type check does); an insertion has none of its
    own. '' where the row says neither."""
    t = (sv_type or "").upper()
    if chrom_a and chrom_b and chrom_a != chrom_b:
        return "TRA"
    if t.startswith("INS"):
        return "INS"
    if strands in ORIENTATION_TYPE:
        return ORIENTATION_TYPE[strands]
    for kind in ("DEL", "DUP", "INV"):
        if t.startswith(kind):
            return kind
    return ""


def info_get(info, *keys):
    for part in info.split(";"):
        for key in keys:
            if part.startswith(key + "="):
                return part[len(key) + 1:]
    return None


def rewrite_info(info, svtype, code, lo, hi, alt):
    """The caller's INFO with the type, the end, the length and the strands
    of the typed record; the original ALT kept as BND_ALT."""
    drop = ("SVTYPE=", "END=", "SVLEN=", "STRANDS=", "BND_ALT=", "MATEID=", "MATE_ID=")
    kept = [p for p in info.split(";") if p and p != "." and not p.startswith(drop)]
    length = hi - lo
    new = [f"SVTYPE={svtype}", f"END={hi}",
           f"SVLEN={-length if svtype == 'DEL' else length}",
           f"STRANDS={code}", f"BND_ALT={alt}"]
    return ";".join(new + kept)


HEADER_LINES = (
    '##ALT=<ID=DEL,Description="Deletion">',
    '##ALT=<ID=DUP,Description="Duplication">',
    '##INFO=<ID=BND_ALT,Number=1,Type=String,Description="ALT of the breakend record this '
    'typed record was written from (type_breakends_by_orientation.py)">',
)


def convert(lines):
    """(output lines, counts). `lines` are the lines of a VCF, with their
    line ends."""
    counts = {"records": 0, "retyped_DEL": 0, "retyped_DUP": 0, "mates_dropped": 0,
              "inversion_orientation_kept": 0, "between_chromosomes_kept": 0,
              "unreadable_alt_kept": 0}
    header, body = [], []
    for line in lines:
        (header if line.startswith("#") else body).append(line)

    parsed = []
    for line in body:
        cols = line.rstrip("\n").split("\t")
        if len(cols) < 8:
            parsed.append((line, None))
            continue
        counts["records"] += 1
        svtype = info_get(cols[7], "SVTYPE") or ""
        if svtype not in ("BND", "TRA"):
            parsed.append((line, None))
            continue
        seen = junction_type(cols[0], int(cols[1]), cols[4])
        if seen is None:
            if read_breakend(cols[4]) is None:
                counts["unreadable_alt_kept"] += 1
            else:
                counts["between_chromosomes_kept"] += 1
            parsed.append((line, None))
            continue
        if seen[0] not in RETYPED:
            counts["inversion_orientation_kept"] += 1
            parsed.append((line, None))
            continue
        parsed.append((line, (cols, seen)))

    # One record per junction: of two retyped records that describe the same
    # junction (the two mates), the first in the file is written.
    written = set()
    out = []
    for line, item in parsed:
        if item is None:
            out.append(line)
            continue
        cols, (svtype, code, lo, hi) = item
        key = (cols[0], lo, hi, code)
        mate = info_get(cols[7], "MATEID", "MATE_ID")
        pair = (key, frozenset((cols[2], mate))) if mate else None
        if pair is not None and pair in written:
            counts["mates_dropped"] += 1
            continue
        if pair is not None:
            written.add(pair)
        new = list(cols)
        if int(cols[1]) != lo:
            new[1] = str(lo)
            new[3] = "N"
        new[4] = f"<{svtype}>"
        new[7] = rewrite_info(cols[7], svtype, code, lo, hi, cols[4])
        counts[f"retyped_{svtype}"] += 1
        out.append("\t".join(new) + "\n")

    if header and (counts["retyped_DEL"] or counts["retyped_DUP"]):
        have = set(h.rstrip("\n") for h in header)
        extra = [h + "\n" for h in HEADER_LINES if h not in have]
        header = header[:-1] + extra + header[-1:]
    return header + out, counts


def main():
    ap = argparse.ArgumentParser(
        description="Write same-chromosome breakends with a deletion or duplication "
                    "orientation as typed records, before the caller merge.")
    ap.add_argument("vcf")
    ap.add_argument("--output", required=True)
    ap.add_argument("--version", action="version", version=f"type_breakends_by_orientation.py {VERSION}")
    args = ap.parse_args()
    with open_any(args.vcf) as fh:
        lines, counts = convert(fh.readlines())
    with open(args.output, "w") as out:
        out.writelines(lines)
    sys.stderr.write("type_breakends_by_orientation: " + "; ".join(
        f"{k.replace('_', ' ')} {v}" for k, v in counts.items()) + "\n")


if __name__ == "__main__":
    main()
