#!/usr/bin/env python3
"""
qc_xy_window.py

Were the reads of a panel window rejected during sequencing because the
sequencer's reference held the same sequence on a second chromosome?

Part of the X chromosome is carried by the Y chromosome too. With adaptive
sampling the sequencer decides on the first few hundred bases of a read
whether it lies in an interval of the enrichment file. If its reference
holds that part on both chromosomes and the interval file lists it on X
only, a read of a panel window there is placed on X or on Y by chance, and
on Y it is off target and rejected. The pipeline cannot see the sequencer's
settings. It can see what they did to the reads, on its own alignment, whose
reference masks that part of Y so that all reads of the window lie on X.

Two tests, those of the panel bundle (qc/par1_depth_test.sh and
qc/par1_readlen_test.sh), and their reading together:

  depth        mean depth of the window over the median of the mean depths
               of the autosomal panel intervals of a minimum length
               (samtools bedcov). Rejection halves it; so does the loss of
               one copy of the window.
  read_length  mean read length in the window, as the share of the way from
               the mean off target to the mean on target. A rejected read is
               short, an accepted one long. A change of copies does not move
               this value.
  both         low depth with short reads is rejection; low depth with reads
               of full length is a change of copies.

The window is every panel interval that touches a region of X that the sex
rules table gives as read twice in either sex for the reference of the
alignment. The tests are read only where that table gives a masked part of Y
for the reference and no read of the alignment lies in it.

Output: <sample>.xy_window_qc.tsv, three rows (depth, read_length, both), no
empty cell. Beside every reading stands the key of the row of the rules
table that gave it (reading_rule): the wording of a reading can change, its
key does not. The step describes and gates nothing. One step reads the
table: the gene-level copy number step takes from it the share of the reads
of the window that were kept (reading_rule of the row both, value of the row
depth). Every limit and wording is a row of the rules table; chromosomes and
regions come from the sex rules table; no interval is named here.

Usage
    qc_xy_window.py --sample ID --bam ID.t2t.bam --panel-bed panel.bed \\
        --sex-rules sample_sex_rules.tsv --reference t2t \\
        --rules-table qc_xy_window_rules.tsv --out ID.xy_window_qc.tsv
"""
import argparse
import hashlib
import statistics
import sys
import tempfile
from pathlib import Path

import copy_number_tables as cnt
import sample_sex

__version__ = "0.2.0"

COLUMNS = ["sample", "test", "window", "statistic", "value", "rejected_below", "accepted_above", "reading",
           "reading_rule", "window_figure", "on_target_figure", "off_target_figure", "window_n", "on_target_n", "off_target_n",
           "window_short_read_share", "on_target_short_read_share", "off_target_short_read_share",
           "window_reads_capped", "reads_in_masked_part", "interval_file_declared", "interval_file_written_for",
           "measured_on"]
DEPTH, LENGTH, BOTH = "depth", "read_length", "both"
NOT_APPLICABLE = "not applicable"
NOT_ASSESSED = "not assessed"
# What a test says: its value lies below the lower limit, above the upper
# one, between the two, or the test could not be read.
REJECTED, ACCEPTED, BETWEEN, UNREAD = "rejected", "accepted", "between", "unread"
# Records that are no read of their own, or lie nowhere (samtools view -F
# 0x904: unmapped, secondary, supplementary).
NOT_A_PLACED_READ = 0x904


def die(msg: str) -> None:
    sys.exit(f"window on X and Y: {msg}")


def regions(cell: str) -> list:
    """[(chromosome, first, last)] of a cell of the sex rules table (1-based, inclusive)."""
    out = []
    for item in cell.split(","):
        item = item.strip()
        if item in ("", "."):
            continue
        chrom, _, span = item.partition(":")
        first, _, last = span.partition("-")
        out.append((chrom, int(first), int(last)))
    return out


def touches(interval, listed) -> bool:
    """Whether a BED interval (0-based start, end exclusive) touches one of the regions."""
    chrom, start, end = interval[0], interval[1], interval[2]
    return any(c == chrom and start < last and end > first - 1 for c, first, last in listed)


def by_name_and_start(intervals) -> list:
    """Intervals in the order of chromosome name (as text) and start, as 'sort -k1,1 -k2,2n' puts them."""
    return sorted(intervals, key=lambda iv: (iv[0], iv[1]))


def spread_evenly(controls: list, wanted: int) -> list:
    """Up to 'wanted' of the controls, one in every len // wanted in the order of name and start, from
    the first. The bundle's script takes none when that step is 1; here the first 'wanted' are taken."""
    ordered = by_name_and_start(controls)
    step = max(1, len(ordered) // wanted)
    return [iv for i, iv in enumerate(ordered) if i % step == 0][:wanted]


def off_target_stretches(panel: list, lengths: dict, autosomes: list, clear: int, min_gap: int, size: int,
                         wanted: int) -> list:
    """Stretches of the autosomes far from every panel interval: each panel interval is widened by 'clear'
    on both sides, and every gap longer than 'min_gap' that is left holds one stretch of 'size' from its
    middle. The first 'wanted' in the order of chromosome name and start."""
    out = []
    for chrom in sorted(lengths):
        if chrom not in autosomes:
            continue
        widened = sorted((max(0, s - clear), min(lengths[chrom], e + clear)) for c, s, e, _ in panel if c == chrom)
        merged = []
        for s, e in widened:
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        at = 0
        for s, e in merged + [[lengths[chrom], lengths[chrom]]]:
            if s - at > min_gap:
                middle = (at + s) // 2
                out.append((chrom, middle, middle + size, ""))
            at = max(at, e)
    return out[:wanted]


def mean_depths(bam_path, intervals: list, min_mapq: int) -> list:
    """Mean depth of each interval: 'samtools bedcov -Q min_mapq', the sum of the depth at every position
    over the length of the interval."""
    import pysam
    if not intervals:
        return []
    with tempfile.NamedTemporaryFile("w", suffix=".bed", delete=False) as bed:
        for i, (chrom, start, end, _) in enumerate(intervals):
            bed.write(f"{chrom}\t{start}\t{end}\t{i}\n")
    try:
        text = pysam.bedcov("-Q", str(min_mapq), bed.name, str(bam_path))
    finally:
        Path(bed.name).unlink()
    means = [None] * len(intervals)
    for line in text.strip().split("\n"):
        cells = line.split("\t")
        start, end, i, total = int(cells[1]), int(cells[2]), int(cells[3]), float(cells[-1])
        means[i] = total / (end - start)
    if any(m is None for m in means):
        die(f"{bam_path}: samtools bedcov gave no depth for {sum(m is None for m in means)} interval(s)")
    return means


class Lengths:
    """The reads of a set of intervals: how many, how long."""

    def __init__(self, bam, intervals: list, min_mapq: int, most: int, short: int):
        self.lengths, self.capped = [], 0
        for chrom, start, end, _ in intervals:
            taken = 0
            for read in bam.fetch(chrom, start, end):
                if read.flag & NOT_A_PLACED_READ or read.mapping_quality < min_mapq:
                    continue
                if taken == most:
                    self.capped += 1
                    break
                self.lengths.append(read.query_length)
                taken += 1
        self.n = len(self.lengths)
        self.mean = sum(self.lengths) / self.n if self.n else None
        self.short_share = sum(1 for x in self.lengths if x < short) / self.n if self.n else None

    def figure(self) -> str:
        return f"{self.mean:.0f}" if self.n else NOT_ASSESSED

    def share(self) -> str:
        return f"{self.short_share:.2f}" if self.n else NOT_ASSESSED


def read_as(cells: dict, rules, key: str, **words) -> None:
    """The reading of a row: the wording of one row of the rules table, and
    beside it the key of that row."""
    cells["reading"] = rules.s(key).format(**words)
    cells["reading_rule"] = key


def verdict(value: float, low: float, high: float) -> str:
    return REJECTED if value < low else ACCEPTED if value > high else BETWEEN


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--bam", required=True, type=Path, help="The sample's alignment, indexed.")
    ap.add_argument("--panel-bed", required=True, type=Path,
                    help="The intervals the run enriched, named as the alignment names its chromosomes.")
    ap.add_argument("--sex-rules", required=True, type=Path,
                    help="The sex rules table: the chromosomes, and for the reference of the alignment the "
                         "regions of X read twice in either sex and the masked part of Y.")
    ap.add_argument("--reference", required=True, help="Label of the alignment's reference in the sex rules table.")
    ap.add_argument("--measured-on", default="", help="What the alignment is called in the table; default: its label.")
    ap.add_argument("--declared-file", default="", help="The interval file the sample sheet declares for the run.")
    ap.add_argument("--declared-for", default="", help="The reference that interval file is written for.")
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    import pysam
    rules = cnt.Rules(args.rules_table)
    try:
        sex_rules = sample_sex.read_rules(args.sex_rules)
    except sample_sex.SexError as e:
        die(str(e))
    if args.reference not in sex_rules["references"]:
        die(f"{args.sex_rules}: no regions for the reference '{args.reference}' "
            f"(it holds {', '.join(sex_rules['references'])})")
    x, y = sex_rules["x_chromosome"], sex_rules["y_chromosome"]
    autosomes = [a for a in sex_rules["autosomes"].split(",") if a]
    two_copy = regions(sex_rules[sample_sex.X_REGIONS + args.reference])
    masked = regions(sex_rules[sample_sex.Y_REGIONS + args.reference])

    min_mapq, control_length = rules.i("min_mapq"), rules.i("control_min_length_bp")
    depth_low, depth_high = rules.f("depth_rejected_below"), rules.f("depth_accepted_above")
    length_low, length_high = rules.f("length_rejected_below"), rules.f("length_accepted_above")
    for name, low, high in (("depth", depth_low, depth_high), ("length", length_low, length_high)):
        if not low <= high:
            die(f"{args.rules_table}: {name}_rejected_below ({low:g}) lies above {name}_accepted_above ({high:g})")
    short = rules.i("short_read_bp")

    panel = cnt.read_bed(args.panel_bed)
    bam = pysam.AlignmentFile(str(args.bam))
    lengths = dict(zip(bam.references, bam.lengths))
    unknown = sorted({c for c, _, _, _ in panel if c not in lengths})
    if unknown:
        die(f"{args.panel_bed}: {len(unknown)} chromosome(s) that the alignment does not hold "
            f"({', '.join(unknown[:3])}): the intervals are not named as the alignment names its chromosomes")
    if x not in lengths:
        die(f"{args.bam}: no chromosome {x}")

    window = [iv for iv in panel if iv[0] == x and touches(iv, two_copy)]
    controls = [iv for iv in panel if iv[0] in autosomes and iv[2] - iv[1] >= control_length]
    window_text = ("; ".join(f"{c}:{s + 1}-{e}" + (f" ({name})" if name else "") for c, s, e, name in window)
                   or rules.s("window_none"))
    in_masked = sum(bam.count(c, first - 1, last) for c, first, last in masked if c in lengths)

    row = {t: {c: NOT_APPLICABLE for c in COLUMNS} for t in (DEPTH, LENGTH, BOTH)}
    for test, cells in row.items():
        cells.update({
            "sample": args.sample, "test": test, "window": window_text,
            "reads_in_masked_part": str(in_masked),
            "interval_file_declared": args.declared_file or rules.s("not_declared"),
            "interval_file_written_for": args.declared_for or rules.s("not_declared"),
            "measured_on": args.measured_on or args.reference,
        })
    row[DEPTH].update({"statistic": rules.s("statistic_depth").format(length=control_length),
                       "rejected_below": f"{depth_low:g}", "accepted_above": f"{depth_high:g}"})
    row[LENGTH].update({"statistic": rules.s("statistic_read_length"),
                        "rejected_below": f"{length_low:g}", "accepted_above": f"{length_high:g}"})
    row[BOTH]["statistic"] = rules.s("statistic_both")
    says = {DEPTH: UNREAD, LENGTH: UNREAD}

    # What stops both tests.
    stop, why = "", {}
    if not window:
        stop, why = "not_assessed_no_window", {"x": x, "y": y}
    elif not masked:
        stop, why = "not_assessed_nothing_masked", {"y": y}
    elif in_masked:
        stop, why = "not_assessed_reads_in_masked", {"n": in_masked, "y": y}

    if stop:
        for test in (DEPTH, LENGTH):
            row[test]["value"] = NOT_ASSESSED
        for test in (DEPTH, LENGTH, BOTH):
            read_as(row[test], rules, stop, **why)
    else:
        # ---- depth
        cells = row[DEPTH]
        cells.update({"window_n": str(len(window)), "on_target_n": str(len(controls))})
        needed = rules.i("depth_min_controls")
        if len(controls) < needed:
            cells["value"] = NOT_ASSESSED
            read_as(cells, rules, "not_assessed_few_controls", n=len(controls), length=control_length,
                    needed=needed)
        else:
            depths = mean_depths(args.bam, window + controls, min_mapq)
            in_window = sum(depths[:len(window)]) / len(window)
            of_controls = depths[len(window):]
            centre = statistics.median(of_controls)
            cells.update({"window_figure": f"{in_window:.1f}", "on_target_figure": f"{centre:.1f}"})
            share = rules.f("depth_controls_low_share")
            low_controls = sum(1 for d in of_controls if d < share * in_window)
            if in_window == 0:
                cells["value"] = NOT_ASSESSED
                read_as(cells, rules, "not_assessed_no_depth")
            elif low_controls > rules.f("depth_controls_low_majority") * len(of_controls):
                cells["value"] = NOT_ASSESSED
                read_as(cells, rules, "not_assessed_controls_low", low=low_controls, n=len(of_controls),
                        share=f"{share:g}")
            else:
                ratio = in_window / centre
                says[DEPTH] = verdict(ratio, depth_low, depth_high)
                cells["value"] = f"{ratio:.3f}"
                read_as(cells, rules, f"depth_{says[DEPTH]}", value=f"{ratio:.3f}",
                        limit=f"{depth_low if says[DEPTH] == REJECTED else depth_high:g}",
                        low=f"{depth_low:g}", high=f"{depth_high:g}")

        # ---- read length
        cells = row[LENGTH]
        most = rules.i("length_max_reads_per_interval")
        classes = {
            "window": Lengths(bam, window, min_mapq, most, short),
            "on_target": Lengths(bam, spread_evenly(controls, rules.i("length_on_target_intervals")),
                                 min_mapq, most, short),
            "off_target": Lengths(bam, off_target_stretches(
                panel, lengths, autosomes, rules.i("length_off_target_clear_bp"),
                rules.i("length_off_target_min_gap_bp"), rules.i("length_off_target_window_bp"),
                rules.i("length_off_target_intervals")), min_mapq, most, short),
        }
        for name, reads in classes.items():
            cells.update({f"{name}_figure": reads.figure(), f"{name}_n": str(reads.n),
                          f"{name}_short_read_share": reads.share()})
        cells["window_reads_capped"] = rules.s("capped_yes" if classes["window"].capped else "capped_no")
        empty = [name for name, reads in classes.items() if not reads.n]
        if empty:
            cells["value"] = NOT_ASSESSED
            read_as(cells, rules, "not_assessed_no_reads", where=rules.s(f"where_{empty[0]}"))
        elif classes["on_target"].mean <= classes["off_target"].mean:
            cells["value"] = NOT_ASSESSED
            read_as(cells, rules, "not_assessed_no_contrast", on=classes["on_target"].figure(),
                    off=classes["off_target"].figure())
        else:
            way = ((classes["window"].mean - classes["off_target"].mean)
                   / (classes["on_target"].mean - classes["off_target"].mean))
            says[LENGTH] = verdict(way, length_low, length_high)
            cells["value"] = f"{way:.3f}"
            read_as(cells, rules, f"length_{says[LENGTH]}", value=f"{way:.3f}",
                    limit=f"{length_low if says[LENGTH] == REJECTED else length_high:g}",
                    low=f"{length_low:g}", high=f"{length_high:g}")

        # ---- the two together
        names = {DEPTH: rules.s("name_depth"), LENGTH: rules.s("name_read_length")}
        unread = [names[t] for t in (DEPTH, LENGTH) if says[t] == UNREAD]
        between = [names[t] for t in (DEPTH, LENGTH) if says[t] == BETWEEN]
        if unread:
            read_as(row[BOTH], rules, "both_not_assessed", tests=" and ".join(unread))
        elif between:
            read_as(row[BOTH], rules, "both_undecided", tests=" and ".join(between))
        elif says[DEPTH] == REJECTED and says[LENGTH] == REJECTED:
            read_as(row[BOTH], rules, "both_rejected")
        elif says[DEPTH] == ACCEPTED and says[LENGTH] == ACCEPTED:
            read_as(row[BOTH], rules, "both_accepted")
        elif says[DEPTH] == REJECTED:
            read_as(row[BOTH], rules, "both_depth_alone")
        else:
            read_as(row[BOTH], rules, "both_length_alone")

    digest = hashlib.md5(Path(args.rules_table).read_bytes()).hexdigest()[:8]
    notes = [
        rules.s("note_table").format(measured_on=args.measured_on or args.reference, x=x, y=y),
        rules.s("note_depth"),
        rules.s("note_read_length").format(short=short),
        rules.s("note_both"),
        rules.s("note_reading_rule"),
        rules.s("note_validity").format(x=x, y=y),
        f"qc_xy_window.py {__version__}; rules table {Path(args.rules_table).name}, MD5 {digest}; "
        f"sex rules table {Path(args.sex_rules).name}, reference {args.reference}",
    ]
    cnt.write_table(args.out, COLUMNS, [row[DEPTH], row[LENGTH], row[BOTH]], notes=notes)
    sys.stderr.write(f"{args.sample}: window {window_text}; depth {row[DEPTH]['value']}, read length "
                     f"{row[LENGTH]['value']}; {row[BOTH]['reading']} -> {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
