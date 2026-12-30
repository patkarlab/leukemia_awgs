#!/usr/bin/env python3
"""
gene_cnv_junctions.py

Puts the junctions of the structural table beside the depth of the gene-level
copy number step, for a panel whose block names a rules table
(assets/gene_cnv_rules.tsv). A deletion or a duplication is seen twice in the
same alignment: as a junction, by the reads that cross it, and as a change of
depth between its ends. The two were written in two tables that did not know
of each other.

  <prefix>.gene_cnv_segments.tsv
      The table of segments of bin/call_gene_cnv.py, completed. Every row
      keeps its cells and gains the junctions of the structural table that
      have an end near one of its edges: their ids, types, which edge, the
      distances, the supporting reads, the molecules and the callers, or
      "none". A junction with one end at each edge of a segment is a match.
      A segment with a match that enough reads support is in the default
      view: the junction is in the sample's own reads, and says why a
      segment with bins without cover, with no exon, or one that the depth
      alone does not show, is worth a look. That holds for the mirror of a
      change in a run-mate too (laboratory decision of 23 Dec 2026): the
      row keeps that name in own_depth_reading, and its note says that it
      is in the default view by its junction and that call and copies are
      read against the run-mates. Both labels are shown. The limits are
      rows of the rules table. Nothing is dropped and no other cell is
      changed. Where the structural table says that a junction lies at a
      known place (column known_place), a segment with that junction at both
      edges carries the same words in a column of the same name.

  <prefix>.sv_depth_support.tsv
      One row for every junction of the types named in the rules table
      (deletion-like, duplication-like) that lies inside one panel region
      and spans enough whole bins: the depth of the bins between its ends
      against the depth of the bins beside it, in the sample and in each
      run-mate, and the segments it matches. The depth is the sample's own;
      no reference is used.

A junction whose two ends lie closer together than a limit of the rules table
is not looked at for the edges of a segment: an insertion or a deletion of a
few hundred bases beside an edge does not explain a change of depth over
several bins.

Evidence describes, the reader filters: no row of either table is left out
for what it reads. Nothing here names a gene, a sample or a coordinate; every
limit and wording is a row of the rules table.

  gene_cnv_junctions.py --segments SEGMENTS.tsv --bins BINS.tsv.gz \\
      --junctions ANNOTATED.tsv --rules-table RULES.tsv --sample ID --out-prefix ID
"""
from __future__ import annotations

import argparse
import bisect
import gzip
import sys
from pathlib import Path

import numpy as np

import copy_number_tables as cnt
import gene_cnv_describe as describe

__version__ = "0.3.0"

JUNCTION_COLUMNS = ["junction_match", "junctions", "junction_types", "junction_edges",
                    "junction_distances_bp", "junction_reads", "junction_molecules", "junction_callers"]
# The words of a known place (bin/known_places.py): there where the structural table has the column.
PLACE_COLUMN = "known_place"
# The completed columns stand before these, so that the default view stays at the end of a row.
BEFORE = "default_view"
DEPTH_COLUMNS = ["sample", "sv_id", "sv_type", "strands", "chrom", "start", "end", "span_bp", "region",
                 "support_reads", "support_molecules", "callers", "structural_default_view",
                 "bins_inside", "bins_beside", "covered_share_inside", "depth_inside_over_beside",
                 "log2_depth_inside_over_beside", "run_mate_depth_inside_over_beside",
                 "segments_at_both_edges", "segment_calls", "segment_departures_log2"]
NEEDED_SEGMENT_COLUMNS = ["sample", "region", "chrom", "start", "end", "call", "departure_log2",
                          "own_depth_reading", "default_view", "outside_default_view_because", "note"]
NEEDED_JUNCTION_COLUMNS = ["sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b"]
NEEDED_BIN_COLUMNS = ["region", "chrom", "start", "end", "depth", "covered", "reference_kind", "reference_n"]
NONE = describe.NO_VALUE


def die(msg: str) -> None:
    cnt.die(f"junctions beside the gene-level step: {msg}")


def read_described(path):
    """A table of the gene-level step: its note lines, its columns and its rows."""
    notes, lines = [], []
    with open(path) as fh:
        for line in fh:
            if line.startswith("# "):
                notes.append(line[2:].rstrip("\n"))
            elif line.strip():
                lines.append(line.rstrip("\n").split("\t"))
    if not lines:
        die(f"{path}: no header")
    header = lines[0]
    missing = [c for c in NEEDED_SEGMENT_COLUMNS if c not in header]
    if missing:
        die(f"{path}: not the table of segments of a panel with a rules table; no column {', '.join(missing)}")
    rows = []
    for cells in lines[1:]:
        if len(cells) != len(header):
            die(f"{path}: a row with {len(cells)} cells under {len(header)} columns")
        rows.append(dict(zip(header, cells)))
    return notes, header, rows


class Junction:
    """One row of the structural table: its two ends and what supports it."""

    def __init__(self, row: dict, not_assessed: str, index: int = 0):
        self.index = index            # its place in the table: an id may stand in two rows
        self.sv_id, self.sv_type = row["sv_id"], row["sv_type"]
        self.chrom_a, self.pos_a = row["chrom_a"], int(row["pos_a"])
        self.chrom_b, self.pos_b = row["chrom_b"], int(row["pos_b"])
        said = lambda key: (row.get(key) or "").strip() or not_assessed      # noqa: E731
        self.strands = said("strands")
        self.reads = said("support_reads")
        self.molecules = said("support_molecules")
        self.callers = (row.get("junction_callers") or "").strip() or said("callers")
        self.default_view = said("default_view")
        self.known_place = (row.get(PLACE_COLUMN) or "").strip()

    def same_chrom(self) -> bool:
        return self.chrom_a == self.chrom_b

    def span(self):
        return abs(self.pos_b - self.pos_a) if self.same_chrom() else None

    def interval(self):
        return min(self.pos_a, self.pos_b), max(self.pos_a, self.pos_b)


def read_junctions(path, not_assessed: str) -> list:
    rows = cnt.read_table(path)
    if rows:
        missing = [c for c in NEEDED_JUNCTION_COLUMNS if c not in rows[0]]
        if missing:
            die(f"{path}: not a structural table; no column {', '.join(missing)}")
    out = []
    for index, row in enumerate(rows):
        try:
            out.append(Junction(row, not_assessed, index))
        except ValueError:
            die(f"{path}: {row.get('sv_id', 'a row')}: a position that is not a number")
    return out


def read_bins(path):
    """The per-bin table: region -> (chrom, starts, ends, depth, covered, [run-mate values]),
    and what the table says of the reference."""
    regions, reference = {}, None
    with gzip.open(path, "rt") as fh:
        header = None
        for line in fh:
            if line.startswith("# "):
                continue
            cells = line.rstrip("\n").split("\t")
            if header is None:
                header = cells
                missing = [c for c in NEEDED_BIN_COLUMNS if c not in header]
                if missing:
                    die(f"{path}: not the per-bin table of the step; no column {', '.join(missing)}")
                at = {c: header.index(c) for c in NEEDED_BIN_COLUMNS}
                mates = [i for i, c in enumerate(header) if c.startswith("run_mate_")]
                continue
            if reference is None:
                reference = {"reference_kind": cells[at["reference_kind"]],
                             "reference_n": cells[at["reference_n"]]}
            regions.setdefault((cells[at["region"]], cells[at["chrom"]]), []).append((
                int(cells[at["start"]]), int(cells[at["end"]]), float(cells[at["depth"]]),
                cells[at["covered"]] == "yes", [number(cells[i]) for i in mates]))
    if header is None or reference is None:
        die(f"{path}: no bin")
    out = {}
    for key, values in regions.items():
        values.sort()
        out[key] = (np.array([v[0] for v in values]), np.array([v[1] for v in values]),
                    np.array([v[2] for v in values]), np.array([v[3] for v in values]),
                    np.array([v[4] for v in values], dtype=float).reshape(len(values), -1))
    return out, reference


def number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return float("nan")


class Ends:
    """The ends of the junctions that are looked at, by chromosome and position."""

    def __init__(self, junctions: list, min_span: int):
        self.by_chrom = {}
        self.looked_at = 0
        for j in junctions:
            span = j.span()
            if span is not None and span < min_span:
                continue
            self.looked_at += 1
            self.by_chrom.setdefault(j.chrom_a, []).append((j.pos_a, "a", j))
            self.by_chrom.setdefault(j.chrom_b, []).append((j.pos_b, "b", j))
        for ends in self.by_chrom.values():
            ends.sort(key=lambda e: (e[0], e[2].sv_id, e[2].index, e[1]))
        self.positions = {c: [e[0] for e in ends] for c, ends in self.by_chrom.items()}

    def near(self, chrom: str, position: int, tolerance: int) -> list:
        """(distance, which end, junction) for the ends within the tolerance of a position."""
        positions = self.positions.get(chrom, [])
        lo = bisect.bisect_left(positions, position - tolerance)
        hi = bisect.bisect_right(positions, position + tolerance)
        return [(abs(e[0] - position), e[1], e[2]) for e in self.by_chrom.get(chrom, [])[lo:hi]]


def junctions_of(segment: dict, ends: Ends, tolerance: int) -> list:
    """The junctions with an end near an edge of a segment, as (edge, distances, junction):
    edge is 'both' when one end lies at the start and the other at the end, else 'start' or
    'end'; a junction is given once. Those at both edges first, then by distance."""
    chrom, start, end = segment["chrom"], int(segment["start"]), int(segment["end"])
    at_start = {}
    for distance, which, j in ends.near(chrom, start, tolerance):
        at_start.setdefault(j.index, {})[which] = (distance, j)
    at_end = {}
    for distance, which, j in ends.near(chrom, end, tolerance):
        at_end.setdefault(j.index, {})[which] = (distance, j)
    found = []
    for index in sorted(set(at_start) | set(at_end)):
        s, e = at_start.get(index, {}), at_end.get(index, {})
        j = (list(s.values()) + list(e.values()))[0][1]
        # One end at the start and the other end at the end.
        pairs = [(s[x][0], e[y][0]) for x, y in (("a", "b"), ("b", "a")) if x in s and y in e]
        if pairs:
            best = min(pairs, key=sum)
            found.append(("both", best, j))
        elif s and (not e or min(v[0] for v in s.values()) <= min(v[0] for v in e.values())):
            found.append(("start", (min(v[0] for v in s.values()),), j))
        else:
            found.append(("end", (min(v[0] for v in e.values()),), j))
    found.sort(key=lambda f: (f[0] != "both", sum(f[1]), f[2].sv_id, f[2].index))
    return found


def complete_segments(rules: cnt.Rules, rows: list, ends: Ends) -> dict:
    """Adds the junction cells to every row, and the default view of a match. Returns the
    matches: place of a junction in its table -> the rows it lies at both edges of."""
    tolerance = rules.i("junction_edge_tolerance_bp")
    enters = rules.s("default_view_junction_at_both_edges") == "yes"
    min_reads = rules.f("default_view_junction_min_reads")
    mirror, mirror_note = rules.s("own_reading_mirror"), rules.s("note_mirror_with_junction")
    word = {k: rules.s(f"junction_edge_{k}") for k in ("both", "start", "end")}
    matches = {}
    for row in rows:
        found = junctions_of(row, ends, tolerance)
        both = [f for f in found if f[0] == "both"]
        row["junction_match"] = rules.s("junction_match_both" if both else
                                        "junction_match_one" if found else "junction_match_none")
        cells = {
            "junctions": [f[2].sv_id for f in found],
            "junction_types": [f[2].sv_type for f in found],
            "junction_edges": [word[f[0]] for f in found],
            "junction_distances_bp": [",".join(str(d) for d in f[1]) for f in found],
            "junction_reads": [f[2].reads for f in found],
            "junction_molecules": [f[2].molecules for f in found],
            "junction_callers": [f[2].callers for f in found],
        }
        for column, values in cells.items():
            row[column] = ";".join(values) if values else NONE
        # A segment is at a known place when a junction at both its edges is.
        row[PLACE_COLUMN] = next((f[2].known_place for f in both if f[2].known_place), NONE)
        for f in both:
            matches.setdefault(f[2].index, []).append(row)
        if enters and any(number(f[2].reads) >= min_reads for f in both):
            # A junction of the sample's own answers every reason. A mirror keeps its name in
            # own_depth_reading, and its note says what brought it in: both labels are shown.
            if row["default_view"] != "yes" and row["own_depth_reading"] == mirror:
                row["note"] = "; ".join(w for w in (row["note"], mirror_note) if w and w != NONE)
            row["default_view"] = "yes"
            row["outside_default_view_because"] = NONE
    return matches


def ratio(inside, beside) -> float:
    """Median of the bins inside over the median of the bins beside; nan where there is none."""
    inside, beside = inside[~np.isnan(inside)], beside[~np.isnan(beside)]
    if inside.size == 0 or beside.size == 0:
        return float("nan")
    low = float(np.median(beside))
    return float(np.median(inside)) / low if low > 0 else float("nan")


def depth_rows(rules: cnt.Rules, sample: str, junctions: list, bins: dict, matches: dict):
    """The rows of the table of depth beside junctions, and how many junctions of the types
    asked for lie inside one panel region but span too few whole bins for a row."""
    types = {t.strip() for t in rules.s("sv_depth_types").split(",") if t.strip()}
    beside_bp, min_bins = rules.i("sv_depth_beside_bp"), rules.i("sv_depth_min_bins")
    not_assessed = rules.s("depth_not_assessed")
    by_chrom = {}
    for (name, chrom), arrays in bins.items():
        by_chrom.setdefault(chrom, []).append((name, arrays))
    rows, too_short = [], 0

    def said(value: float, digits: int = 3) -> str:
        return not_assessed if np.isnan(value) else f"{value:.{digits}f}"

    for j in sorted(junctions, key=lambda j: (cnt.chrom_key(j.chrom_a), j.chrom_a, j.interval(), j.sv_id,
                                              j.index)):
        if j.sv_type not in types or not j.same_chrom():
            continue
        a, b = j.interval()
        for name, (starts, stops, depth, covered, mates) in sorted(by_chrom.get(j.chrom_a, []),
                                                                 key=lambda r: r[0]):
            if not (starts[0] <= a and b <= stops[-1]):
                continue
            inside = (starts >= a) & (stops <= b)
            if int(inside.sum()) < min_bins:
                too_short += 1
                continue
            beside = ((stops <= a) | (starts >= b)) & (stops > a - beside_bp) & (starts < b + beside_bp)
            own = ratio(depth[inside], depth[beside])
            matched = matches.get(j.index, [])
            rows.append({
                "sample": sample, "sv_id": j.sv_id, "sv_type": j.sv_type, "strands": j.strands,
                "chrom": j.chrom_a, "start": a, "end": b, "span_bp": b - a, "region": name,
                "support_reads": j.reads, "support_molecules": j.molecules, "callers": j.callers,
                "structural_default_view": j.default_view,
                "bins_inside": int(inside.sum()), "bins_beside": int(beside.sum()),
                "covered_share_inside": f"{float(np.mean(covered[inside])):.3f}",
                "depth_inside_over_beside": said(own),
                "log2_depth_inside_over_beside": said(np.log2(own) if own > 0 else float("nan")),
                "run_mate_depth_inside_over_beside": ";".join(
                    said(ratio(mates[inside, k], mates[beside, k])) for k in range(mates.shape[1]))
                    or describe.NOT_APPLICABLE,
                "segments_at_both_edges": ";".join(f"{r['start']}-{r['end']}" for r in matched) or NONE,
                "segment_calls": ";".join(r["call"] for r in matched) or NONE,
                "segment_departures_log2": ";".join(r["departure_log2"] for r in matched) or NONE,
            })
    return rows, too_short


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--segments", required=True, type=Path,
                    help="Table of segments of call_gene_cnv.py with a rules table.")
    ap.add_argument("--bins", required=True, type=Path, help="Per-bin table of the same run of the step.")
    ap.add_argument("--junctions", required=True, type=Path,
                    help="Structural table of the sample (<sample>.leukemia_annotated.tsv).")
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out-prefix", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    for path in (args.segments, args.bins, args.junctions, args.rules_table):
        if not path.exists():
            die(f"{path} not found")
    spath = Path(f"{args.out_prefix}.gene_cnv_segments.tsv")
    if spath.resolve() == args.segments.resolve():
        die("the completed table would be written over the table it is read from")

    rules = describe.read_rules(args.rules_table)
    notes, header, rows = read_described(args.segments)
    if any(c in header for c in JUNCTION_COLUMNS):
        die(f"{args.segments}: the table already has the cells of the junctions")
    junctions = read_junctions(args.junctions, rules.s("depth_not_assessed"))
    bins, reference = read_bins(args.bins)
    ends = Ends(junctions, rules.i("junction_min_span_bp"))

    before = sum(1 for r in rows if r["default_view"] == "yes")
    matches = complete_segments(rules, rows, ends)
    placed = [PLACE_COLUMN] if any(PLACE_COLUMN in row for row in cnt.read_table(args.junctions)[:1]) else []
    columns = header[:header.index(BEFORE)] + JUNCTION_COLUMNS + placed + header[header.index(BEFORE):]
    facts = [
        f"gene_cnv_junctions.py {__version__}; rules table {describe.rules_identity(args.rules_table)}",
        f"structural table: {len(junctions):,} row(s), {ends.looked_at:,} with ends at least "
        f"{rules.i('junction_min_span_bp'):,} bp apart or on two chromosomes; an edge and an end count as "
        f"near within {rules.i('junction_edge_tolerance_bp'):,} bp",
    ]
    args.out_prefix.parent.mkdir(parents=True, exist_ok=True)
    cnt.write_table(spath, columns, rows, notes=notes + [rules.s("note_segment_junctions")] + facts)

    depth, too_short = depth_rows(rules, args.sample, junctions, bins, matches)
    for row in depth:
        row.update(reference)
    dpath = Path(f"{args.out_prefix}.sv_depth_support.tsv")
    cnt.write_table(dpath, DEPTH_COLUMNS + describe.REFERENCE_COLUMNS, depth,
                    notes=notes[:1] + [rules.s("note_sv_depth")] + facts + [
                        f"junctions of the types {rules.s('sv_depth_types')} inside one panel region: "
                        f"{len(depth) + too_short:,}; with a row here {len(depth):,}; {too_short:,} span fewer than "
                        f"{rules.i('sv_depth_min_bins')} whole bins and have no row"])

    words = {k: rules.s(k) for k in ("junction_match_both", "junction_match_one")}
    after = sum(1 for r in rows if r["default_view"] == "yes")
    mirrors = sum(1 for r in rows if r["default_view"] == "yes"
                  and r["own_depth_reading"] == rules.s("own_reading_mirror"))
    sys.stderr.write(
        f"{args.sample}: {len(rows):,} segment(s); "
        + "; ".join(f"{sum(1 for r in rows if r['junction_match'] == w):,} with {w}" for w in words.values())
        + f"; default view {before:,} before, {after:,} now, {mirrors:,} of them a mirror with a junction "
          f"of its own\n"
        f"  {len(depth):,} junction(s) with depth beside -> {dpath}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
