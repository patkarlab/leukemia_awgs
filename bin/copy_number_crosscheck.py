#!/usr/bin/env python3
"""
copy_number_crosscheck.py

The selected hypothesis of the copy number fit beside the segments of
R ichorCNA, region by region. R ichorCNA keeps running unchanged; this step
reads its segment file and changes nothing in it.

How the two are compared (general rules; the numbers are rows of the rules
table):

  grid        the bins of the sample's bin table. A bin belongs to the
              segment of each method whose span holds it; a bin in no
              segment of a method is 'not read' by that method.
  the fit     the state of the segment by its own copies against the copies
              expected under the selected hypothesis: loss, gain, one parent
              (the copies expected, all from one parent) or unchanged. The
              copies expected are written beside it: the baseline of the
              hypothesis; for X the copies that the table of sex
              complements gives, as the karyotype record carries them
              (x_copies_expected). The karyotype line can
              name the same segment otherwise, because it writes a change
              against the copies of the chromosome or arm that holds it.
  R ichorCNA  loss, gain or unchanged against its own baseline: the copy
              number that holds most of its autosomal bins.
  regions     neighbouring bins with the same pair of segments are one
              region. A region is written where at least one method calls a
              change; where both call none it is counted, not written.

Each method is read against its own baseline, so a hypothesis at four copies
with a segment at three agrees in direction with R ichorCNA at two copies
with the same segment at one. Copies are written for both; only directions
are compared. Neither method is called correct.

  <sample>.cn_crosscheck.tsv           one row per region with a change:
                                       hypothesis, selected by, position,
                                       state and log2 of each method, and
                                       the agreement
  <sample>.cn_crosscheck.summary.tsv   one row: megabases by agreement, and
                                       for the changed segments of each
                                       method of at least min_segment_bins
                                       how many the other shows with the
                                       same direction over at least half
                                       their length

The tumour fraction of R ichorCNA is not read and not written.
Without a segment file of R ichorCNA the tables are written all the same,
and say that it was not assessed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import Rules, chrom_key, die, number, read_table, write_table  # noqa: E402
from copy_number_karyotype import expected_of, state_of  # noqa: E402

__version__ = "0.2.0"

NOT_READ = "not read"
NOT_ASSESSED = "not assessed"
CHANGED = ("loss", "gain")
ICHORCNA_COLUMNS = ["chrom", "start", "end", "num.mark", "seg.median.logR", "copy.number", "call",
                    "subclone.status", "Corrected_Copy_Number", "Corrected_Call"]
COLUMNS = ["sample", "hypothesis", "selected_by", "chrom", "start", "end", "size_mb", "arms",
           "fit_state", "fit_total_copies", "fit_minor_copies", "fit_baseline_copies", "fit_log2_median",
           "ichorcna_state", "ichorcna_copies", "ichorcna_call", "ichorcna_baseline_copies",
           "ichorcna_log2_median", "ichorcna_subclonal", "agreement"]
AGREEMENTS = ["both: same direction", "both: opposite direction", "the fit only", "R ichorCNA only",
              "one parent at unchanged copies: no change of depth claimed by either",
              "R ichorCNA only (the fit: one parent at unchanged copies)",
              "the fit; not read by R ichorCNA", "R ichorCNA; not read by the fit",
              "one parent at unchanged copies; not read by R ichorCNA"]
SUMMARY_COLUMNS = ["sample", "hypothesis", "selected_by", "karyotype", "ichorcna_assessed",
                   "mb_read_by_both", "mb_both_unchanged", "mb_same_direction", "mb_opposite_direction",
                   "mb_fit_only", "mb_ichorcna_only", "mb_one_parent_at_unchanged_copies",
                   "mb_fit_change_not_read_by_ichorcna", "mb_ichorcna_change_not_read_by_fit",
                   "min_segment_mb", "ichorcna_changed_segments", "of_these_same_direction_in_fit",
                   "of_these_not_read_by_fit", "fit_changed_segments", "of_these_same_direction_in_ichorcna",
                   "of_these_not_read_by_ichorcna",
                   "chromosomes_not_read_by_ichorcna", "statement"]


def read_ichorcna(path) -> list:
    """Segments of R ichorCNA: chrom, start (0-based), end, marks, log2, copies, call, subclonal."""
    rows = []
    with open(path) as fh:
        header = fh.readline().rstrip("\n").split("\t")
        missing = [c for c in ICHORCNA_COLUMNS if c not in header]
        if missing:
            die(f"{path}: not a segment file of R ichorCNA; no column {', '.join(missing)}")
        for ln in fh:
            if not ln.strip():
                continue
            r = dict(zip(header, ln.rstrip("\n").split("\t")))
            copies = number(r["Corrected_Copy_Number"])
            if copies is None:
                copies = number(r["copy.number"])
            rows.append({"chrom": r["chrom"], "start": int(float(r["start"])) - 1, "end": int(float(r["end"])),
                         "marks": int(float(r["num.mark"])), "log2": number(r["seg.median.logR"]),
                         "copies": None if copies is None else int(round(copies)),
                         "call": r["Corrected_Call"] if r["Corrected_Call"] not in ("", "NA") else r["call"],
                         "subclonal": "yes" if r["subclone.status"].strip().upper() == "TRUE" else "no"})
    return rows


def ichorcna_baseline(segments: list, x_name: str):
    """The copy number that holds most of the autosomal bins of R ichorCNA."""
    marks = {}
    for s in segments:
        if s["chrom"] != x_name and s["copies"] is not None:
            marks[s["copies"]] = marks.get(s["copies"], 0) + s["marks"]
    if not marks:
        return None
    return sorted(marks.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def state_of_ichorcna(seg: dict, baseline) -> str:
    if seg["copies"] is None or baseline is None:
        return NOT_READ
    return "loss" if seg["copies"] < baseline else "gain" if seg["copies"] > baseline else "unchanged"


def holder(segments: list):
    """chrom -> list of (start, end, index), for the look-up of the segment that holds a bin."""
    by = {}
    for i, s in enumerate(segments):
        by.setdefault(s["chrom"], []).append((int(s["start"]), int(s["end"]), i))
    return by


def held_by(by: dict, chrom: str, start: int, end: int):
    mid = (start + end) // 2
    for s, e, i in by.get(chrom, ()):
        if s <= mid < e:
            return i
    return None


def agreement_of(fit: str, ich: str) -> str:
    if fit in CHANGED and ich in CHANGED:
        return AGREEMENTS[0] if fit == ich else AGREEMENTS[1]
    if fit in CHANGED:
        return AGREEMENTS[2] if ich == "unchanged" else AGREEMENTS[6]
    if fit == "one parent":
        return AGREEMENTS[4] if ich == "unchanged" else AGREEMENTS[5] if ich in CHANGED else AGREEMENTS[8]
    if ich in CHANGED:
        return AGREEMENTS[3] if fit == "unchanged" else AGREEMENTS[7]
    return ""


def compare(bin_rows: list, fit_segments: list, fit_states: list, ich_segments: list, ich_states: list):
    """Regions over the grid of bins: (chrom, start, end, arms, fit index or None, ichorCNA index or None)."""
    fit_by, ich_by = holder(fit_segments), holder(ich_segments)
    regions = []
    for b in bin_rows:
        chrom, start, end = b["chrom"], int(b["start"]), int(b["end"])
        key = (held_by(fit_by, chrom, start, end), held_by(ich_by, chrom, start, end))
        last = regions[-1] if regions else None
        if last is not None and last["chrom"] == chrom and last["key"] == key and last["end"] == start:
            last["end"] = end
            last["seen"].add(b["arm"])
        else:
            regions.append({"chrom": chrom, "start": start, "end": end, "seen": {b["arm"]}, "key": key})
    for r in regions:
        i, j = r["key"]
        r["fit"] = NOT_READ if i is None else fit_states[i]
        r["ich"] = NOT_READ if j is None else ich_states[j]
        r["agreement"] = agreement_of(r["fit"], r["ich"])
        r["arms"] = "".join(a for a in ("p", "q") if a in r["seen"]) or "centromere"
    return regions


def found_by_other(segments: list, states: list, regions: list, side: str, other: str, min_bp: int):
    """Changed segments of one method of at least min_bp; how many of them the other method shows
    with the same direction over at least half their length, and how many it does not read over at
    least half their length."""
    n = same = unread = 0
    at = 0 if side == "fit" else 1
    for i, s in enumerate(segments):
        if states[i] not in CHANGED or int(s["end"]) - int(s["start"]) < min_bp:
            continue
        n += 1
        mine = [r for r in regions if r["key"][at] == i]
        length = sum(r["end"] - r["start"] for r in mine)
        if length and 2 * sum(r["end"] - r["start"] for r in mine if r[other] == states[i]) >= length:
            same += 1
        elif length and 2 * sum(r["end"] - r["start"] for r in mine if r[other] == NOT_READ) >= length:
            unread += 1
    return n, same, unread


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--selected", required=True, type=Path, help="<sample>.cn_selected.tsv")
    ap.add_argument("--segments", required=True, type=Path, help="<sample>.cn_selected.segments.tsv")
    ap.add_argument("--karyotype", required=True, type=Path, help="<sample>.cn_selected.karyotype.json")
    ap.add_argument("--bins", required=True, type=Path, help="<sample>.cn_bins.tsv")
    ap.add_argument("--ichorcna-seg", type=Path, default=None,
                    help="<sample>.seg.txt of R ichorCNA; without it the tables say 'not assessed'")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    x_name = rules.s("sex_x_chromosome")
    min_bp = rules.i("min_segment_bins") * rules.i("bin_size_bp")

    selected = read_table(args.selected)
    if len(selected) != 1:
        die(f"{args.selected}: {len(selected)} rows; the selection is one row")
    sel = selected[0]
    fit_segments = read_table(args.segments)
    if not fit_segments:
        die(f"{args.segments}: no segment")
    wrong = {r["hypothesis"] for r in fit_segments} - {sel["hypothesis"]}
    if wrong:
        die(f"{args.segments}: holds hypothesis {', '.join(sorted(wrong))}, the selection is {sel['hypothesis']}")
    with open(args.karyotype) as fh:
        karyotype = json.load(fh)
    if int(karyotype["hypothesis"]) != int(sel["hypothesis"]):
        die(f"{args.karyotype}: holds hypothesis {karyotype['hypothesis']}, the selection is {sel['hypothesis']}")
    baseline = int(karyotype["baseline_copies"])
    bin_rows = sorted(read_table(args.bins), key=lambda r: (chrom_key(r["chrom"]), int(r["start"])))
    male = {r.get("x_normal_copies", "2") for r in bin_rows} == {"1"}
    if "x_copies_expected" not in karyotype:
        die(f"{args.karyotype}: the record has no 'x_copies_expected': it was written before the table of sex "
            "complements")
    fit_refs = [expected_of(s["chrom"], baseline, x_name, karyotype["x_copies_expected"]) for s in fit_segments]
    fit_states = [state_of(s, ref, male and s["chrom"] == x_name) for s, ref in zip(fit_segments, fit_refs)]

    assessed = args.ichorcna_seg is not None and args.ichorcna_seg.is_file() and args.ichorcna_seg.stat().st_size > 0
    ich_segments = read_ichorcna(args.ichorcna_seg) if assessed else []
    ich_base = ichorcna_baseline(ich_segments, x_name)
    ich_states = [state_of_ichorcna(s, ich_base) for s in ich_segments]

    regions = compare(bin_rows, fit_segments, fit_states, ich_segments, ich_states)

    def show(value):
        return NOT_ASSESSED if value is None else value

    rows = []
    for r in regions:
        if not r["agreement"]:
            continue
        i, j = r["key"]
        f = fit_segments[i] if i is not None else None
        s = ich_segments[j] if j is not None else None
        not_ich = NOT_ASSESSED if not assessed else NOT_READ
        rows.append({
            "sample": args.sample, "hypothesis": sel["hypothesis"], "selected_by": sel["selected_by"],
            "chrom": r["chrom"], "start": r["start"], "end": r["end"],
            "size_mb": f"{(r['end'] - r['start']) / 1e6:.0f}", "arms": r["arms"],
            "fit_state": r["fit"],
            "fit_total_copies": f["total_copies"] if f else NOT_READ,
            "fit_minor_copies": f["minor_copies"] if f else NOT_READ,
            "fit_baseline_copies": fit_refs[i] if f else NOT_READ,
            "fit_log2_median": f["log2_median"] if f else NOT_READ,
            "ichorcna_state": r["ich"] if s else not_ich,
            "ichorcna_copies": show(s["copies"]) if s else not_ich,
            "ichorcna_call": s["call"] if s else not_ich,
            "ichorcna_baseline_copies": show(ich_base) if assessed else NOT_ASSESSED,
            "ichorcna_log2_median": (f"{s['log2']:.4f}" if s["log2"] is not None else NOT_ASSESSED) if s else not_ich,
            "ichorcna_subclonal": s["subclonal"] if s else not_ich,
            "agreement": r["agreement"] if assessed else
            (f"{'one parent at unchanged copies' if r['fit'] == 'one parent' else 'the fit'}; "
             "R ichorCNA not assessed: no segment file"),
        })

    def mb(test) -> str:
        return f"{sum(r['end'] - r['start'] for r in regions if test(r)) / 1e6:.0f}"

    read_both = lambda r: r["fit"] != NOT_READ and r["ich"] != NOT_READ  # noqa: E731
    n_ich, ich_same, ich_unread = found_by_other(ich_segments, ich_states, regions, "ich", "fit", min_bp)
    n_fit, fit_same, fit_unread = found_by_other(fit_segments, fit_states, regions, "fit", "ich", min_bp)
    ich_chroms = {s["chrom"] for s in ich_segments}
    not_by_ich = [c for c in sorted({s["chrom"] for s in fit_segments}, key=chrom_key) if c not in ich_chroms]
    if not assessed:
        statement = "R ichorCNA not assessed: no segment file; the changes of the fit are listed alone"
    else:
        parts = [f"changed segments of R ichorCNA of at least {min_bp / 1e6:.0f} Mb: {n_ich}"
                 + (f", {ich_same} with the same direction in the fit, {ich_unread} not read by the fit"
                    if n_ich else ""),
                 f"changed segments of the fit of at least {min_bp / 1e6:.0f} Mb: {n_fit}"
                 + (f", {fit_same} with the same direction in R ichorCNA, {fit_unread} not read by R ichorCNA"
                    if n_fit else "")]
        if not_by_ich:
            parts.append(f"{', '.join(not_by_ich)} not read by R ichorCNA")
        statement = "; ".join(parts) + "; neither method is called correct"
    summary = {
        "sample": args.sample, "hypothesis": sel["hypothesis"], "selected_by": sel["selected_by"],
        "karyotype": sel["karyotype"], "ichorcna_assessed": "yes" if assessed else "no",
        "mb_read_by_both": mb(read_both) if assessed else NOT_ASSESSED,
        "mb_both_unchanged": mb(lambda r: r["fit"] == "unchanged" and r["ich"] == "unchanged")
        if assessed else NOT_ASSESSED,
        "mb_same_direction": mb(lambda r: r["agreement"] == AGREEMENTS[0]) if assessed else NOT_ASSESSED,
        "mb_opposite_direction": mb(lambda r: r["agreement"] == AGREEMENTS[1]) if assessed else NOT_ASSESSED,
        "mb_fit_only": mb(lambda r: r["agreement"] == AGREEMENTS[2]) if assessed else NOT_ASSESSED,
        "mb_ichorcna_only": mb(lambda r: r["agreement"] in (AGREEMENTS[3], AGREEMENTS[5]))
        if assessed else NOT_ASSESSED,
        "mb_one_parent_at_unchanged_copies": mb(lambda r: r["fit"] == "one parent"),
        "mb_fit_change_not_read_by_ichorcna": mb(lambda r: r["agreement"] == AGREEMENTS[6])
        if assessed else NOT_ASSESSED,
        "mb_ichorcna_change_not_read_by_fit": mb(lambda r: r["agreement"] == AGREEMENTS[7])
        if assessed else NOT_ASSESSED,
        "min_segment_mb": f"{min_bp / 1e6:.0f}",
        "ichorcna_changed_segments": n_ich if assessed else NOT_ASSESSED,
        "of_these_same_direction_in_fit": ich_same if assessed else NOT_ASSESSED,
        "of_these_not_read_by_fit": ich_unread if assessed else NOT_ASSESSED,
        "fit_changed_segments": n_fit,
        "of_these_same_direction_in_ichorcna": fit_same if assessed else NOT_ASSESSED,
        "of_these_not_read_by_ichorcna": fit_unread if assessed else NOT_ASSESSED,
        "chromosomes_not_read_by_ichorcna": (", ".join(not_by_ich) or "none") if assessed else NOT_ASSESSED,
        "statement": statement,
    }
    head = (f"selected hypothesis {sel['hypothesis']} ({sel['selected_by']}): {sel['karyotype']}")
    notes = [f"copy_number_crosscheck.py {__version__}; the selected hypothesis of the fit beside the segments of "
             "R ichorCNA", head,
             "each method is read against its own baseline; directions are compared, copies are written; "
             "neither method is called correct",
             "regions where both methods call no change are counted in the summary table, not written here",
             statement]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_table(args.out_dir / f"{args.sample}.cn_crosscheck.tsv", COLUMNS, rows, notes=notes)
    write_table(args.out_dir / f"{args.sample}.cn_crosscheck.summary.tsv", SUMMARY_COLUMNS, [summary],
                notes=notes[:3])
    print(f"{args.sample}: {len(rows)} region(s) with a change; {statement}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
