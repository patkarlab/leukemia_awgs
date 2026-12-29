#!/usr/bin/env python3
"""
modified_base_gate.py

Input gate of every step that reads DNA methylation from the reads. The
methylation calls are the modified-base tags (MM with ML, or the older Mm
with Ml) that the basecaller writes when a modified-base model was used. A
run basecalled without such a model carries none, and a methylation tool has
nothing to read.

The gate looks at the first primary alignments of the file (--reads of them)
and writes one row:

  status   "assessed" when at least one read examined carries both tags and
           names a modification of --required-base (C by default);
           "not assessed: no methylation calls" otherwise.

The exit code is 0 in both cases: a run without methylation calls is not a
failed run. A file that cannot be read is an error (exit 1).

Nothing in this script is specific to a tool, a panel or a sample.
"""
import argparse
import sys
from collections import Counter

__version__ = "0.1.0"

ASSESSED = "assessed"
NOT_ASSESSED = "not assessed: no methylation calls"
COLUMNS = ["sample", "status", "reads_examined", "reads_with_modified_bases", "fraction",
           "modifications", "required_base"]


def modification_codes(mm_value):
    """'C+h?,3,1;C+m?,0;' -> ['C+h', 'C+m'] (base, strand, code; the '?' or '.' flag dropped)."""
    out = []
    for part in str(mm_value).split(";"):
        head = part.split(",")[0].strip()
        if head:
            out.append(head.rstrip("?."))
    return out


def examine(records, limit):
    """records: an iterable of (flag, tags) with tags a dict; primary alignments only."""
    examined = tagged = 0
    codes = Counter()
    for flag, tags in records:
        if flag & 0x900:                       # secondary or supplementary: the read is counted once
            continue
        examined += 1
        mm = tags.get("MM", tags.get("Mm"))
        ml = tags.get("ML", tags.get("Ml"))
        if mm is not None and ml is not None and len(ml) > 0:
            tagged += 1
            codes.update(set(modification_codes(mm)))
        if examined >= limit:
            break
    return examined, tagged, codes


def verdict(examined, tagged, codes, required_base):
    if examined == 0 or tagged == 0:
        return NOT_ASSESSED
    if not any(c.startswith(required_base) for c in codes):
        return NOT_ASSESSED
    return ASSESSED


def bam_records(path):
    import pysam                                   # only needed when a file is read
    with pysam.AlignmentFile(str(path), "rb", check_sq=False) as fh:
        for read in fh:
            yield read.flag, dict(read.get_tags())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bam", required=True)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--reads", type=int, default=20000, help="primary alignments to examine")
    ap.add_argument("--required-base", default="C", help="the base whose modification must be named")
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    if args.reads < 1:
        sys.exit("modified_base_gate: --reads must be at least 1")
    try:
        examined, tagged, codes = examine(bam_records(args.bam), args.reads)
    except (OSError, ValueError) as exc:
        sys.exit(f"modified_base_gate: {args.bam} cannot be read: {exc}")
    status = verdict(examined, tagged, codes, args.required_base)
    row = {
        "sample": args.sample,
        "status": status,
        "reads_examined": examined,
        "reads_with_modified_bases": tagged,
        "fraction": f"{tagged / examined:.4f}" if examined else ".",
        "modifications": ",".join(sorted(codes)) if codes else ".",
        "required_base": args.required_base,
    }
    with open(args.out, "w") as out:
        out.write("\t".join(COLUMNS) + "\n")
        out.write("\t".join(str(row[c]) for c in COLUMNS) + "\n")
    sys.stderr.write(f"modified_base_gate: {status} ({tagged} of {examined} reads carry modified-base tags)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
