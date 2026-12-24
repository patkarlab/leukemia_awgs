#!/usr/bin/env python3
"""
gene_cnv_run.py

The readings of a run, side by side, on every row of a sample's table of
regions (<id>.gene_cnv.tsv of bin/call_gene_cnv.py with a rules table).

The gene-level step reads a sample against the other samples of its run.
Each sample's table said what that sample reads at a region and nothing of
what the others read there, so a region that reads a loss in every sample of
the run, which is more likely a property of the region or of the assay than
a change of every sample, looked like a finding in each.

This step is given the tables of every sample of the run, the sample's own
among them, and writes the sample's table once more with six columns:

  run_mate_calls              the call of the region in each run-mate's own
                              table
  run_mate_median_log2        its level there
  run_mate_copy_numbers       its copies there
  run_spread_log2             highest less lowest level among the samples
                              of the run that read the region
  same_reading_in_run         yes where every sample of the run has the
                              call of this row
  candidate_artefact_in_run   the rule the bins step of the copy number fit
                              uses for its bins, at the level of regions: a
                              call other than no change, the same in every
                              sample of the run and equally strong, is a
                              candidate artefact; a region that has no
                              level in the sample (its call is the wording
                              of the row level_not_assessed) says so

A run-mate in which the region is listed among those that cannot be read
has no reading there, and its cells say so. Run-mates stand in the order of
the run-mate columns the table already holds (those of what was measured),
which names no sample: the order is found by matching each of those columns
against the run-mates' own tables, so it cannot differ from them.

--segments: the segments of the region
--------------------------------------
The call of a row is read on the whole region. A change of part of a region
(some exons of a gene) moves the level of the whole region little, so the row
can read no change while the table of segments holds the change. Handed the
sample's table of segments (<id>.gene_cnv_segments.tsv, the one the junctions
were written into where that step ran), the step writes one more column:

  default_view_segments       the number of rows of that table that lie in
                              the region and are in its default view; 0
                              where there is none

A segment outside the default view is not counted; it stays in the table of
segments. The column says where to look and decides nothing. Without the
option the table is written without the column.

Nothing is decided and no row is dropped: the reader filters. Every limit
and wording is a row of the rules table of the gene-level step.
"""
import argparse
import sys
from pathlib import Path

import copy_number_tables as cnt
import gene_cnv_describe as describe

__version__ = "0.3.0"

RUN_COLUMNS = ["run_mate_calls", "run_mate_median_log2", "run_mate_copy_numbers", "run_spread_log2",
               "same_reading_in_run", "candidate_artefact_in_run"]
NEEDED = ["sample", "region", "median_log2", "copy_number", "call", "depth_over_autosomal_median",
          "run_mate_depths_over_autosomal_median"]
NEEDED_NOT_READ = ["sample", "region"]
SEGMENT_COLUMNS = ["default_view_segments"]
NEEDED_SEGMENTS = ["sample", "region", "default_view"]
# How far a run-mate's depth in the sample's table may lie from the depth in
# the run-mate's own table and still be the same figure: both are written to
# three decimals from the same alignment.
SAME_FIGURE = 0.0015
# Levels are written to three decimals; a spread that is the limit to that
# precision is at the limit, whatever the last bit of its difference.
AT_THE_LIMIT = 1e-9
YES, NO = "yes", "no"


def die(msg: str) -> None:
    cnt.die(f"readings of a run: {msg}")


def read_noted(path, needed) -> tuple:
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
    missing = [c for c in needed if c not in header]
    if missing:
        die(f"{path}: not a table of the gene-level step of a panel with a rules table; "
            f"no column {', '.join(missing)}")
    rows = []
    for cells in lines[1:]:
        if len(cells) != len(header):
            die(f"{path}: a row with {len(cells)} cells under {len(header)} columns")
        rows.append(dict(zip(header, cells)))
    return notes, header, rows


def one_sample(path, rows) -> str:
    samples = sorted({r["sample"] for r in rows})
    if len(samples) != 1:
        die(f"{path}: rows of {len(samples)} samples; one table holds one sample")
    return samples[0]


def number(text):
    try:
        return float(text)
    except ValueError:
        return None


class Mate:
    """A run-mate: what its own tables read, region by region."""

    def __init__(self, path, sample, rows):
        self.path, self.sample = Path(path), sample
        self.read = {r["region"]: r for r in rows}
        self.not_read = set()

    def figure(self, region):
        row = self.read.get(region)
        return number(row["depth_over_autosomal_median"]) if row else None


def in_column_order(own_rows: list, mates: list) -> list:
    """The run-mates in the order of the sample's run-mate columns. Each place
    of the column of depths is matched against every run-mate's own table,
    over the regions that both read; a place that fits no run-mate, or a
    run-mate that fits no place, is refused."""
    n_places = {len(r["run_mate_depths_over_autosomal_median"].split(";")) for r in own_rows}
    if n_places != {len(mates)}:
        die(f"the sample's table holds {sorted(n_places)} run-mate value(s) to a cell; "
            f"{len(mates)} run-mate table(s) were given")
    ordered, free = [], sorted(mates, key=lambda m: m.path.name)
    for place in range(len(mates)):
        fitting = []
        for mate in free:
            compared, same = 0, True
            for r in own_rows:
                mine = number(r["run_mate_depths_over_autosomal_median"].split(";")[place])
                theirs = mate.figure(r["region"])
                if mine is None or theirs is None:
                    continue
                compared += 1
                if abs(mine - theirs) > SAME_FIGURE:
                    same = False
                    break
            if same and compared:
                fitting.append(mate)
        if not fitting:
            die(f"run-mate column {place + 1} of the sample's table fits the table of no run-mate: "
                "the tables are not those of one run of the step")
        # Run-mates that cannot be told apart by their depth read alike; the
        # first by file name is taken.
        ordered.append(fitting[0])
        free.remove(fitting[0])
    return ordered


def segments_in_view(path, sample, regions) -> tuple:
    """The rows of the sample's table of segments, and how many of them are in
    the default view of that table, region by region."""
    _, _, listed = read_noted(path, NEEDED_SEGMENTS)
    in_view = {}
    for seg in listed:
        if seg["sample"] != sample:
            die(f"{path}: a segment of another sample than the one of the table of regions")
        if seg["region"] not in regions:
            die(f"{path}: a segment in the region {seg['region']}, which the sample's table of regions does "
                "not hold: the tables are not those of one run of the step")
        if seg["default_view"] not in (YES, NO):
            die(f"{path}: default_view reads '{seg['default_view']}'; {YES} or {NO} is what the step writes")
        if seg["default_view"] == YES:
            in_view[seg["region"]] = in_view.get(seg["region"], 0) + 1
    return len(listed), in_view


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--regions", required=True, type=Path, nargs="+",
                    help="The table of regions of every sample of the run, the sample's own among them.")
    ap.add_argument("--not-read", type=Path, nargs="*", default=[],
                    help="The tables of regions that cannot be read, of the samples that have one.")
    ap.add_argument("--segments", type=Path,
                    help="The sample's table of segments: every row of the table of regions then counts "
                         "the segments of its region that are in the default view of that table.")
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    rules = describe.read_rules(args.rules_table)
    min_samples = rules.i("run_same_reading_min_samples")
    max_spread = rules.f("run_same_reading_max_spread_log2")
    no_change, cover_call = rules.s("run_no_change_call"), rules.s("run_cover_call")
    not_read_word = rules.s("run_mate_not_read")
    no_level = rules.s("level_not_assessed")
    if min_samples < 2:
        die(f"run_same_reading_min_samples is {min_samples}: a reading in one sample is no reading of a run")
    if max_spread < 0:
        die(f"run_same_reading_max_spread_log2 is {max_spread}: a spread cannot be below 0")

    own, mates, by_sample = None, [], {}
    for path in args.regions:
        notes, header, rows = read_noted(path, NEEDED)
        if not rows:
            die(f"{path}: no row")
        sample = one_sample(path, rows)
        if sample in by_sample:
            die(f"{path}: a second table of the same sample as {by_sample[sample]}")
        by_sample[sample] = path
        if sample == args.sample:
            own = (notes, header, rows)
        else:
            mates.append(Mate(path, sample, rows))
    if own is None:
        die(f"none of the {len(args.regions)} table(s) is that of the sample")
    notes, header, rows = own
    if header[-len(describe.REFERENCE_COLUMNS):] != describe.REFERENCE_COLUMNS:
        die(f"{by_sample[args.sample]}: the columns of the reference are not the last")
    if any(c in header for c in RUN_COLUMNS + SEGMENT_COLUMNS):
        die(f"{by_sample[args.sample]}: the table holds the columns of this step already")
    for path in args.not_read:
        _, _, listed = read_noted(path, NEEDED_NOT_READ)
        if not listed:
            continue
        sample = one_sample(path, listed)
        for mate in mates:
            if mate.sample == sample:
                mate.not_read.update(r["region"] for r in listed)
                break
        else:
            if sample != args.sample:
                die(f"{path}: the table of a sample without a table of regions in this run")

    if mates:
        mates = in_column_order(rows, mates)
    n_samples = 1 + len(mates)
    few = (rules.s("run_not_assessed_few_samples").format(n=n_samples, needed=min_samples)
           if n_samples < min_samples else "")
    counts = {"same": 0, "candidate": 0}
    for r in rows:
        region, call = r["region"], r["call"]
        calls, levels, copies, read_levels = [], [], [], []
        own_level = number(r["median_log2"])
        if own_level is not None:
            read_levels.append(own_level)
        for mate in mates:
            theirs = mate.read.get(region)
            if theirs is None:
                if region not in mate.not_read:
                    die(f"{mate.path}: no row for the region {region}, read or not read")
                calls.append(not_read_word)
                levels.append(not_read_word)
                copies.append(not_read_word)
                continue
            calls.append(theirs["call"])
            levels.append(theirs["median_log2"])
            copies.append(theirs["copy_number"])
            level = number(theirs["median_log2"])
            if level is not None:
                read_levels.append(level)
        spread = max(read_levels) - min(read_levels) if len(read_levels) >= 2 else None
        r["run_mate_calls"] = ";".join(calls) or describe.NOT_APPLICABLE
        r["run_mate_median_log2"] = ";".join(levels) or describe.NOT_APPLICABLE
        r["run_mate_copy_numbers"] = ";".join(copies) or describe.NOT_APPLICABLE
        r["run_spread_log2"] = f"{spread:.3f}" if spread is not None else describe.NOT_APPLICABLE
        if few:
            r["same_reading_in_run"] = r["candidate_artefact_in_run"] = few
            continue
        same = all(c == call for c in calls)
        r["same_reading_in_run"] = YES if same else NO
        counts["same"] += same
        if call == no_level:
            r["candidate_artefact_in_run"] = rules.s("candidate_artefact_not_assessed")
        elif not same or call == no_change:
            r["candidate_artefact_in_run"] = rules.s("candidate_artefact_no")
        elif call == cover_call:
            r["candidate_artefact_in_run"] = rules.s("candidate_artefact_cover").format(call=call)
            counts["candidate"] += 1
        elif spread is not None and spread <= max_spread + AT_THE_LIMIT:
            r["candidate_artefact_in_run"] = rules.s("candidate_artefact_yes").format(
                call=call, spread=f"{spread:.3f}", limit=f"{max_spread:g}")
            counts["candidate"] += 1
        else:
            r["candidate_artefact_in_run"] = rules.s("candidate_artefact_no_spread").format(
                call=call, spread=f"{spread:.3f}" if spread is not None else describe.NOT_APPLICABLE,
                limit=f"{max_spread:g}")

    segment_columns, segment_notes, segment_facts, segment_tally = [], [], "", ""
    if args.segments:
        n_segments, in_view = segments_in_view(args.segments, args.sample, {r["region"] for r in rows})
        for r in rows:
            r[SEGMENT_COLUMNS[0]] = str(in_view.get(r["region"], 0))
        segment_columns = SEGMENT_COLUMNS
        segment_notes = [rules.s("note_region_segments")]
        n_in_view = sum(in_view.values())
        segment_facts = f"; {n_segments} row(s) in the table of segments, {n_in_view} in its default view"
        unchanged = sum(1 for r in rows if r["region"] in in_view and r["call"] == no_change)
        segment_tally = (f"; {n_in_view} of {n_segments} segment(s) in the default view, in {len(in_view)} "
                         f"region(s), {unchanged} of them with the call {no_change}")

    keep = len(header) - len(describe.REFERENCE_COLUMNS)
    columns = header[:keep] + RUN_COLUMNS + segment_columns + header[keep:]
    facts = [f"gene_cnv_run.py {__version__}; rules table {describe.rules_identity(args.rules_table)}; "
             f"{n_samples} sample(s) in the run{segment_facts}"]
    cnt.write_table(args.out, columns, rows,
                    notes=notes + [rules.s("note_run_readings")] + segment_notes + facts)
    sys.stderr.write(f"{args.sample}: {len(rows)} region(s), {len(mates)} run-mate(s); the same call in every "
                     f"sample of the run in {counts['same']}, candidate artefact in {counts['candidate']}"
                     f"{segment_tally} -> {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
