#!/usr/bin/env python3
"""
pgx_reference_regions.py

Regions for the reference-call run of the germline caller: a window around
every allele-defining position of the star-allele engine that belongs to an
entry of the panel's entries table. The caller is run over these windows
with its gVCF output, which gives a genotype with a depth where the sample
is reference; the engine needs that at every defining position.

The windows are the positions of the engine's own positions file (VCF; INFO
PX names the entry), each widened by reference_window_padding bases of the
rules table on both sides, merged where they touch. Nothing else of the
panel is called a second time, so the cost of the run does not grow with the
panel, and the main run of the caller is not changed.

Lead-in windows. The caller's merge of its gVCF drops the first reference
block of a chromosome that has no variant record in the run (seen with
Clair3 2.0.2 on three samples: the block is in the caller's temporary output
and absent from the merged file). With windows this small a chromosome often
has no variant, and the lost block can hold defining positions. A lead-in
window of reference_lead_in_length bases is therefore written
reference_lead_in_distance bases before the first window of every
chromosome: the block that may be lost lies there. A length of 0 writes no
lead-in. Whatever the caller does, a position without a reference block
stays a no call downstream; the lead-in only keeps positions from being lost
for that reason.

Output: BED (0-based start), with the entries of each window in column 4
("lead-in" for a lead-in window). No gene is named in this script.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pgx_prepare_calls import PrepError, read_positions, read_rules, read_tsv  # noqa: E402

__version__ = "0.1.0"

LEAD_IN = "lead-in"


def windows(positions, padding):
    """Merged (chrom, start0, end, entries) windows, in the order of the positions file."""
    order, by_chrom = [], {}
    for p in positions:
        if p["chrom"] not in by_chrom:
            order.append(p["chrom"])
            by_chrom[p["chrom"]] = []
        start = max(0, p["pos"] - 1 - padding)
        end = p["pos"] - 1 + len(p["ref"]) + padding
        by_chrom[p["chrom"]].append((start, end, p["entry"]))
    out = []
    for chrom in order:
        merged = []
        for start, end, entry in sorted(by_chrom[chrom]):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
                merged[-1][2].add(entry)
            else:
                merged.append([start, end, {entry}])
        out.extend((chrom, s, e, ",".join(sorted(names))) for s, e, names in merged)
    return out


def with_lead_ins(wins, distance, length):
    """A lead-in window before the first window of every chromosome (none when it does not fit)."""
    if length <= 0:
        return list(wins)
    out, seen = [], set()
    for chrom, start, end, names in wins:
        if chrom not in seen:
            seen.add(chrom)
            lead_end = start - distance
            if lead_end - length >= 0 and distance > 0:
                out.append((chrom, lead_end - length, lead_end, LEAD_IN))
        out.append((chrom, start, end, names))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--positions-vcf", required=True, type=Path, help="the engine's positions file")
    ap.add_argument("--entries-table", required=True, type=Path)
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        entries = {r["symbol"] for r in read_tsv(args.entries_table, ["symbol"])}
        rules = read_rules(args.rules_table)
        values = {}
        for key in ("reference_window_padding", "reference_lead_in_distance", "reference_lead_in_length"):
            if key not in rules:
                raise PrepError(f"{args.rules_table}: no value {key}")
            try:
                values[key] = int(rules[key])
            except ValueError:
                raise PrepError(f"{args.rules_table}: {key} is not a whole number")
            if values[key] < 0:
                raise PrepError(f"{args.rules_table}: {key} is negative")
        padding = values["reference_window_padding"]
        positions = read_positions(args.positions_vcf, entries)
        if not positions:
            raise PrepError(f"{args.positions_vcf}: no position of an entry of {args.entries_table.name}")
    except PrepError as exc:
        sys.exit(f"pgx_reference_regions: {exc}")
    wins = windows(positions, padding)
    rows = with_lead_ins(wins, values["reference_lead_in_distance"], values["reference_lead_in_length"])
    with open(args.out, "w") as out:
        for chrom, start, end, names in rows:
            out.write(f"{chrom}\t{start}\t{end}\t{names}\n")
    total = sum(e - s for _, s, e, _ in rows)
    sys.stderr.write(f"pgx_reference_regions: {len(positions)} position(s) of {len({p['entry'] for p in positions})} "
                     f"entries in {len(wins)} window(s) and {len(rows) - len(wins)} lead-in window(s), {total} bases\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
