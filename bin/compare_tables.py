#!/usr/bin/env python3
"""
compare_tables.py

Compares one tab-separated table between two pipeline output trees and says
which rows were lost, gained or changed. Used by compare_t2t_outputs.sh and
compare_hg38_outputs.sh for every result that is a table.

Rows are compared as a multiset over the columns the two files share, so
row order does not matter and a duplicated row counts twice.

  --key    columns that identify a row (for example the two breakpoints of a
           junction). A key present on both sides with different content is
           reported once as CHANGED, with the columns that differ, instead
           of as one row lost and one gained.
  --show   columns printed for each row listed; default: the key columns,
           or the whole row.
  --ignore columns left out of the comparison (a run date, a path).

A column present on one side only is itself a difference and is named.

Exit status
-----------
  0   the tables hold the same rows
  1   they differ, or the file exists on one side only
  3   the file is absent or empty on both sides: nothing was compared

The rows of a patient's table are printed to the terminal. Do not paste the
output into a tracked file.

Usage
-----
  compare_tables.py --label "annotated junctions" \
      --old OLD/t2t/fusions/S.leukemia_annotated.tsv \
      --new NEW/t2t/fusions/S.leukemia_annotated.tsv \
      --key sv_type,chrom_a,pos_a,chrom_b,pos_b \
      --show gene_a,gene_b,known_pair,tier,anchor,reportable
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

__version__ = "0.1.0"


def read(path):
    """(header, rows) or None when the file is absent or empty."""
    if not path or not os.path.isfile(path) or os.path.getsize(path) == 0:
        return None
    with open(path, newline="") as fh:
        lines = [l.rstrip("\r\n") for l in fh]
    lines = [l for l in lines if l.strip()]
    # Lines that start with '# ' at the head of a table are notes, not rows.
    while lines and lines[0].startswith("# "):
        lines.pop(0)
    if not lines:
        return None
    header = lines[0].split("\t")
    rows = []
    for line in lines[1:]:
        f = line.split("\t")
        f += [""] * (len(header) - len(f))
        rows.append(dict(zip(header, f)))
    return header, rows


def columns(arg):
    return [c.strip() for c in (arg or "").split(",") if c.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", required=True)
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--key", default="")
    ap.add_argument("--show", default="")
    ap.add_argument("--ignore", default="")
    ap.add_argument("--max-show", type=int, default=25,
                    help="Rows listed per kind of difference [25].")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    old, new = read(args.old), read(args.new)
    label = f"  {args.label:<46}"
    if old is None and new is None:
        print(f"{label} {'NA':>12} {'NA':>12}   (absent on both sides)")
        return 3
    if old is None or new is None:
        side = "new" if old is None else "old"
        n = len((new or old)[1])
        o_txt = "NA" if old is None else str(n)
        n_txt = "NA" if new is None else str(n)
        print(f"{label} {o_txt:>12} {n_txt:>12}   <-- present on the {side} "
              f"side only")
        return 1

    (oh, orows), (nh, nrows) = old, new
    ignore = set(columns(args.ignore))
    shared = [c for c in oh if c in nh and c not in ignore]
    only_old_cols = [c for c in oh if c not in nh and c not in ignore]
    only_new_cols = [c for c in nh if c not in oh and c not in ignore]
    key = [c for c in columns(args.key) if c in shared]
    show = [c for c in columns(args.show) if c in shared] or key or shared

    def ident(row):
        return tuple(row.get(c, "") for c in shared)

    oc, nc = Counter(ident(r) for r in orows), Counter(ident(r) for r in nrows)
    lost = list((oc - nc).elements())
    gained = list((nc - oc).elements())

    changed = []
    if key and (lost or gained):
        kidx = [shared.index(c) for c in key]

        def keyof(t):
            return tuple(t[i] for i in kidx)
        lost_by, gained_by = {}, {}
        for t in lost:
            lost_by.setdefault(keyof(t), []).append(t)
        for t in gained:
            gained_by.setdefault(keyof(t), []).append(t)
        lost, gained = [], []
        for k, members in lost_by.items():
            partners = gained_by.get(k, [])
            # Pair off one-to-one; what is left over is lost or gained.
            while members and partners:
                changed.append((members.pop(0), partners.pop(0)))
            lost.extend(members)
        for members in gained_by.values():
            gained.extend(members)

    differs = bool(lost or gained or changed or only_old_cols or only_new_cols)
    summary = []
    if lost:
        summary.append(f"lost {len(lost)}")
    if gained:
        summary.append(f"gained {len(gained)}")
    if changed:
        summary.append(f"changed {len(changed)}")
    if only_old_cols:
        summary.append("columns dropped: " + ", ".join(only_old_cols))
    if only_new_cols:
        summary.append("columns added: " + ", ".join(only_new_cols))
    flag = ("   <-- " + "; ".join(summary)) if differs else ""
    print(f"{label} {len(orows):>12} {len(nrows):>12}{flag}")

    def fmt(t):
        return "  ".join(f"{c}={t[shared.index(c)]}" for c in show)

    for word, rows in (("LOST", lost), ("GAINED", gained)):
        for t in rows[:args.max_show]:
            print(f"      {word:<8} {fmt(t)}")
        if len(rows) > args.max_show:
            print(f"      {word:<8} ... and {len(rows) - args.max_show} more")
    for o, n in changed[:args.max_show]:
        diffs = "  ".join(f"{c}: {o[i]} -> {n[i]}"
                          for i, c in enumerate(shared) if o[i] != n[i])
        print(f"      CHANGED  {fmt(o)}  |  {diffs}")
    if len(changed) > args.max_show:
        print(f"      CHANGED  ... and {len(changed) - args.max_show} more")

    return 1 if differs else 0


if __name__ == "__main__":
    sys.exit(main())
