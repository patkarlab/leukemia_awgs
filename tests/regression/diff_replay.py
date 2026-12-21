#!/usr/bin/env python3
"""
diff_replay.py

Compare two outputs of replay_annotations.py and list every junction whose
annotation differs: calls gained, calls lost, and calls whose name, tier,
anchor or lesion changed.

"Gained" means reportable went from no to yes; "lost" the reverse. A junction
present in only one file (the panel configuration changed which junctions are
on-panel) is listed as added or dropped.

Exit status is 0 when the two files agree and 1 when they differ, so it can
be used as a gate: a change that was not meant to alter a call must exit 0.
Pass --expect-changes when differences are the point and only the listing is
wanted.

The listing is patient-derived (coordinates). It goes to stdout; do not paste
it into a tracked file. Sample names are already hashed by the replay.

Usage
-----
    diff_replay.py before.tsv after.tsv
    diff_replay.py before.tsv after.tsv --expect-changes --summary-only
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter

KEY = ("result_set", "case", "sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b")
WATCH = ("gene_a", "gene_b", "known_pair", "tier", "match_quality",
         "anchor", "lesion", "reportable")


def load(path):
    """Rows keyed by junction. The anchor column is compared as a set: up to
    and including the copy of the annotator at 3a476c2, the order of two
    anchors on one row followed Python's per-process string hashing and so
    differed between two runs of the same code on the same input."""
    out = {}
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            row["anchor"] = ",".join(sorted(x for x in row.get("anchor", "").split(",") if x))
            k = tuple(row.get(c, "") for c in KEY)
            n = 0
            while (k + (n,)) in out:      # identical keys within a table
                n += 1
            out[k + (n,)] = row
    return out


def show(row):
    return (f"{row['result_set']} {row['case']} {row['sv_type']} "
            f"{row['chrom_a']}:{row['pos_a']}-{row['chrom_b']}:{row['pos_b']} "
            f"reads={row.get('support_reads', '')} callers={row.get('callers', '')}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--expect-changes", action="store_true",
                    help="exit 0 even when the files differ")
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()

    a, b = load(args.before), load(args.after)
    counts, lines = Counter(), []

    for k in sorted(set(a) | set(b)):
        ra, rb = a.get(k), b.get(k)
        if ra is None:
            counts["added (junction only in after)"] += 1
            lines.append(f"ADDED    {show(rb)} | {rb['gene_a']} x {rb['gene_b']} "
                         f"name={rb['known_pair'] or '-'} anchor={rb['anchor'] or '-'} "
                         f"reportable={rb['reportable']}")
            continue
        if rb is None:
            counts["dropped (junction only in before)"] += 1
            lines.append(f"DROPPED  {show(ra)} | {ra['gene_a']} x {ra['gene_b']} "
                         f"name={ra['known_pair'] or '-'} anchor={ra['anchor'] or '-'} "
                         f"reportable={ra['reportable']}")
            continue
        changed = [c for c in WATCH if ra.get(c, "") != rb.get(c, "")]
        if not changed:
            continue
        if ra["reportable"] != rb["reportable"]:
            kind = "GAINED " if rb["reportable"] == "yes" else "LOST   "
            counts["gained (reportable no -> yes)" if rb["reportable"] == "yes"
                   else "lost (reportable yes -> no)"] += 1
        else:
            kind = "CHANGED"
            counts["changed (reportable unchanged)"] += 1
        detail = "; ".join(f"{c}: '{ra.get(c, '')}' -> '{rb.get(c, '')}'" for c in changed)
        lines.append(f"{kind}  {show(rb)} | {detail}")

    print(f"before: {len(a)} junctions   after: {len(b)} junctions")
    if not counts:
        print("identical: no junction differs in " + ", ".join(WATCH))
        return 0
    for k, v in sorted(counts.items()):
        print(f"  {v:6d}  {k}")
    if not args.summary_only:
        print()
        for ln in lines:
            print(ln)
    return 0 if args.expect_changes else 1


if __name__ == "__main__":
    sys.exit(main())
