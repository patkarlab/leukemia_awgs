#!/usr/bin/env python3
"""
junction_ids.py

Says, for every row of an annotated table of junctions, which rows are one
junction, how far the nearest other junction lies, and which junctions
between two chromosomes are one exchange. It describes: no row is removed
and no rule of the pipeline reads these columns. They are for the reader of
the report, which groups nothing itself.

One junction is often written as several rows, one per caller, a few bases
apart. The distance within which two rows are the same junction is one row
of the evidence rules (junction_tolerance_bp of assets/al_evidence_rules.tsv),
the same row that the count of molecules and the callers of a junction are
read with (bin/count_junction_molecules.py). No other value is used here.

Columns added
-------------
  junction_id          the same for the rows of one junction: rows between
                       the same two chromosomes whose two breakends both lie
                       within the distance, joined in chains (a row joins a
                       junction when it is that close to any of its rows).
                       With --by-type only rows that describe the same thing
                       are joined, as the molecules are counted. Numbered in
                       the order of the genome, so the same table gives the
                       same ids.
  junction_rows        the number of rows of that junction
  nearest_junction_bp  the distance to the nearest other junction between
                       the same two chromosomes: for two rows the larger of
                       their two breakend distances, for two junctions the
                       smallest over their rows. A junction of another kind
                       at the same two places reads 0. The two junctions of
                       one exchange that lie further apart than the distance
                       above are found by this column.
  nearest_junction_id  the id of that junction

  exchange_id          the same for the junctions between two chromosomes
                       that are one exchange: the rows that the merged
                       translocation table writes as one row. Their pairing
                       distance is another row of the same rules
                       (exchange_pairing_bp), and the clusters are made by
                       the functions of bin/merge_translocations.py itself,
                       with its two other rules (an anchor with dispersed
                       breakpoints, --anchors; the same two chromosome arms
                       within --event-max-spread). That step checks that
                       its rows are these ids. A row that is not a junction
                       between two chromosomes reads "not applicable".

A row without two positions reads "not assessed" in the first four columns.
A junction with no other on its two chromosomes reads "none" in the third
and fourth.

Usage
-----
  junction_ids.py --table S.described.tsv --rules assets/al_evidence_rules.tsv \\
      --output S.leukemia_annotated.tsv [--by-type] \\
      [--anchors assets/al_fusion_anchors.tsv] [--event-max-spread N]
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import count_junction_molecules as counting  # noqa: E402
import evidence_rules  # noqa: E402
import merge_translocations as merge  # noqa: E402

__version__ = "0.2.0"

JUNCTION_COLUMNS = ["junction_id", "junction_rows", "nearest_junction_bp",
                    "nearest_junction_id"]
EXCHANGE_COLUMN = "exchange_id"
NOT_ASSESSED = "not assessed"
NOT_APPLICABLE = "not applicable"
NONE = "none"


def chrom_key(chrom):
    """Chromosomes in the order of the genome: 1 to 22, X, Y, then the rest
    by name."""
    name = chrom[3:] if chrom.lower().startswith("chr") else chrom
    if name.isdigit():
        return (0, int(name), "")
    return (1, {"X": 0, "Y": 1, "M": 2, "MT": 2}.get(name.upper(), 99), name)


def junctions(rows, tolerance, by_type=False):
    """(group of each row, groups): the group is a number, or None for a row
    without two positions; groups maps the number to the row indices. Rows
    are one junction when they lie between the same two chromosomes, with
    by_type describe the same thing, and both breakends are within the
    tolerance; chains are followed."""
    keyed = [counting.ends(r) for r in rows]
    buckets = {}
    for i, e in enumerate(keyed):
        if e is not None:
            kind = counting.row_class(rows[i]) if by_type else ""
            buckets.setdefault((e[0][0], e[1][0], kind), []).append(i)
    parent = list(range(len(rows)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for idx in buckets.values():
        idx.sort(key=lambda i: keyed[i][0][1])
        for n, i in enumerate(idx):
            for j in idx[n + 1:]:
                if keyed[j][0][1] - keyed[i][0][1] > tolerance:
                    break
                if abs(keyed[j][1][1] - keyed[i][1][1]) <= tolerance:
                    parent[find(i)] = find(j)
    groups = {}
    for i, e in enumerate(keyed):
        if e is not None:
            groups.setdefault(find(i), []).append(i)

    def first(members):
        e = [keyed[i] for i in members]
        return (chrom_key(e[0][0][0]), min(x[0][1] for x in e),
                chrom_key(e[0][1][0]), min(x[1][1] for x in e),
                counting.row_class(rows[members[0]]) if by_type else "",
                min(members))

    ordered = sorted(groups.values(), key=first)
    numbered = {n + 1: members for n, members in enumerate(ordered)}
    of_row = [None] * len(rows)
    for n, members in numbered.items():
        for i in members:
            of_row[i] = n
    return of_row, numbered, keyed


def nearest(numbered, keyed):
    """junction number -> (distance, number of the nearest other junction
    between the same two chromosomes), or None where there is no other."""
    by_pair = {}
    for n, members in numbered.items():
        e = keyed[members[0]]
        by_pair.setdefault((e[0][0], e[1][0]), []).append(n)
    out = {}
    for group in by_pair.values():
        points = {n: [(keyed[i][0][1], keyed[i][1][1]) for i in numbered[n]]
                  for n in group}
        for n in group:
            best = None
            for m in group:
                if m == n:
                    continue
                d = min(max(abs(a - c), abs(b - e))
                        for a, b in points[n] for c, e in points[m])
                if best is None or (d, m) < best:
                    best = (d, m)
            out[n] = best
    return out


def label(n, width):
    return f"J{n:0{width}d}"


def describe(rows, tolerance, by_type=False):
    """The four cells of every row, as a list of dicts in the order of the
    rows, and the number of junctions."""
    of_row, numbered, keyed = junctions(rows, tolerance, by_type)
    near = nearest(numbered, keyed)
    width = max(4, len(str(len(numbered))))
    cells = []
    for n in of_row:
        if n is None:
            cells.append(dict.fromkeys(JUNCTION_COLUMNS, NOT_ASSESSED))
            continue
        other = near.get(n)
        cells.append({
            "junction_id": label(n, width),
            "junction_rows": str(len(numbered[n])),
            "nearest_junction_bp": NONE if other is None else str(other[0]),
            "nearest_junction_id": NONE if other is None else label(other[1], width),
        })
    return cells, len(numbered)


def exchanges(rows, pairing, partner_tol, spread, dispersed):
    """(exchange id of each row, number of exchanges). The rows the merge
    reads as junctions between two chromosomes are clustered by the merge's
    own functions; every other row reads "not applicable". Numbered in the
    order of the genome."""
    between = []
    for i, r in enumerate(rows):
        if (r.get("sv_type") or "").strip() == "TRA":
            copy = dict(r)
            copy["_ends"] = merge.canonical_ends(copy)
            copy["_row"] = i
            between.append(copy)
    clusters = merge.exchange_clusters(between, pairing, partner_tol, spread,
                                       dispersed)

    def first(members):
        e = [m["_ends"] for m in members]
        return (merge.chrom_sort_key(e[0][0][0]), min(x[0][1] for x in e),
                merge.chrom_sort_key(e[0][1][0]), min(x[1][1] for x in e),
                min(m["_row"] for m in members))

    ordered = sorted(clusters.values(), key=first)
    width = max(4, len(str(len(ordered))))
    out = [NOT_APPLICABLE] * len(rows)
    for n, members in enumerate(ordered, 1):
        for m in members:
            out[m["_row"]] = f"E{n:0{width}d}"
    return out, len(ordered)


def exchange_note(pairing, spread):
    return (f"# exchange_id: the junctions between two chromosomes that are "
            f"one exchange, as the merged translocation table writes them in "
            f"one row: both breakends within {pairing} bp "
            f"(exchange_pairing_bp of the evidence rules), then the two other "
            f"rules of the merge (an anchor with dispersed breakpoints "
            f"collapsed on the partner side; the same two chromosome arms "
            f"within {spread} bp). Other rows read \"{NOT_APPLICABLE}\"\n")


def unequal_support(rows, cells):
    """The junctions whose rows do not all carry the same callers of the
    junction or the same count of molecules: the callers are united around
    each row and the count is taken once per junction from its first row,
    so a chain of rows can differ within one id. A count for the log."""
    seen = {}
    for row, cell in zip(rows, cells):
        if cell["junction_id"] == NOT_ASSESSED or row.get("reportable") != "yes":
            continue
        seen.setdefault(cell["junction_id"], set()).add(
            ((row.get("junction_callers") or "").strip(),
             (row.get("support_molecules") or "").strip()))
    return sum(1 for values in seen.values() if len(values) > 1)


def note(tolerance, by_type):
    kind = ", describing the same thing," if by_type else ""
    return (f"# junction_id, junction_rows: the rows of one junction: rows "
            f"between the same two chromosomes{kind} whose two breakends both "
            f"lie within {tolerance} bp (junction_tolerance_bp of the evidence "
            f"rules), joined in chains. nearest_junction_bp, "
            f"nearest_junction_id: the nearest other junction between the "
            f"same two chromosomes, by the larger of the two breakend "
            f"distances; a junction of another kind at the same two places "
            f"reads 0. These columns describe; no rule reads them\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--by-type", action="store_true",
                    help="Join only rows that describe the same thing, as "
                         "count_junction_molecules.py counts with the same "
                         "option.")
    merge_defaults = merge.build_parser()
    ap.add_argument("--anchors", default=None,
                    help="The anchor table: its rows with dispersed "
                         "breakpoints, for the exchanges. Without it no "
                         "anchor is dispersed, as in the merge.")
    ap.add_argument("--event-max-spread", type=int,
                    default=merge_defaults.get_default("event_max_spread"),
                    help="The spread within which junctions joining the same "
                         "two chromosome arms are one exchange [the default "
                         "of merge_translocations.py].")
    ap.add_argument("--ig-partner-tol", type=int,
                    default=merge_defaults.get_default("ig_partner_tol"),
                    help="The tolerance on the partner side of a dispersed "
                         "anchor [the default of merge_translocations.py].")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    try:
        rules = evidence_rules.load(args.rules)
    except evidence_rules.RulesError as exc:
        sys.stderr.write(f"junction_ids: {exc}\n")
        return 1
    dispersed = merge.load_dispersed_anchors(args.anchors)
    with open(args.table) as fh:
        notes = counting.leading_notes(fh)
        reader = csv.DictReader(fh, delimiter="\t")
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    for need in ("chrom_a", "pos_a", "chrom_b", "pos_b"):
        if rows and need not in columns:
            sys.stderr.write(f"junction_ids: {args.table} has no column "
                             f"'{need}'\n")
            return 1

    tolerance = rules["junction_tolerance_bp"]
    cells, n_junctions = describe(rows, tolerance, args.by_type)
    for row, cell in zip(rows, cells):
        row.update(cell)
    pairing = rules["exchange_pairing_bp"]
    ids, n_exchanges = exchanges(rows, pairing, args.ig_partner_tol,
                                 args.event_max_spread, dispersed)
    for row, value in zip(rows, ids):
        row[EXCHANGE_COLUMN] = value
    markers = ("# junction_id, junction_rows:", f"# {EXCHANGE_COLUMN}:")
    notes = [n for n in notes if not n.startswith(markers)]
    notes.append(note(tolerance, args.by_type))
    notes.append(exchange_note(pairing, args.event_max_spread))

    out_cols = columns + [c for c in JUNCTION_COLUMNS + [EXCHANGE_COLUMN]
                          if c not in columns]
    with open(args.output, "w", newline="") as fh:
        fh.writelines(notes)
        w = csv.DictWriter(fh, fieldnames=out_cols, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    sys.stderr.write(
        f"junction_ids: {len(rows)} rows in {n_junctions} junctions at "
        f"{tolerance} bp; {unequal_support(rows, cells)} junction(s) whose "
        f"reportable rows differ in callers or molecules; "
        f"{sum(v != NOT_APPLICABLE for v in ids)} rows between two "
        f"chromosomes in {n_exchanges} exchanges at {pairing} bp -> "
        f"{args.output}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
