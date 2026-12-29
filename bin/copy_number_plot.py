#!/usr/bin/env python3
"""
copy_number_plot.py

One picture per hypothesis of the copy number fit: what was measured, with
what the hypothesis predicts drawn over it.

  depth        log2 ratio of every 1 Mb bin that the fit used (dots), and the
               level that each segment of the hypothesis predicts at the
               purity of the hypothesis (lines)
  on target    share of reads of the alternate allele at every on-target site
               that the fit read, corrected for the reference bias of the
               sample (dots), and the two levels that the segment's ratio of
               parents predicts, the minor share and one minus it (lines)
  off target   share of two-read sites whose two reads differ, in blocks of
               at least two_read_min_region_sites sites within one arm, with
               its 95% interval (dots and bars), and the share that the
               segment's ratio of parents predicts (lines)

The dots are measured values. They are the same in every picture of one
sample; only the lines and the labels change with the hypothesis. A line is
coloured by the state of its segment: the copies of the segment against the
copies expected under the hypothesis (loss, gain, one parent at the copies
expected, or unchanged). Every change of the karyotype line is written above
the picture at its place. The line writes a change against the copies of the
chromosome or arm that holds it, so a label can stand over a line of another
colour: a part named as gained inside a chromosome counted as lost can hold
the copies expected.

The picture decides nothing and computes no result. It draws the tables of
bin/copy_number_fit.py: <sample>.cn_h<k>.segments.tsv and
<sample>.cn_h<k>.karyotype.json of every row of <sample>.cn_hypotheses.tsv.

The dots are also written as three tables, once per sample, so that the
report of a case can draw the same three panels in its page and lay the
lines of any hypothesis over them:

  <sample>.cn_track_depth.tsv      one row per bin that the fit used: its
                                   place and its log2 ratio
  <sample>.cn_track_on_target.tsv  one row per on-target site that is drawn:
                                   its place, its reads and the share of
                                   reads of the alternate allele after the
                                   correction for the reference bias
  <sample>.cn_track_two_read.tsv   one row per block of the off-target
                                   panel: its place, its sites, the share
                                   whose two reads differ and its interval

A panel that is not drawn has a table without rows, whose notes say why.

  measured()         the dots, from the tables of the bins and alleles steps
  plan_hypothesis()  the lines and labels of one hypothesis, as numbers
  write_tracks()     the dots as the three tables
  draw()             the picture
The first three are tested without a picture.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import Rules, chrom_key, die, number, read_table, wilson_interval, write_table  # noqa: E402
from copy_number_karyotype import expected_of, state_of  # noqa: E402

__version__ = "0.3.0"

# Colours and sizes of the drawing. They carry no result.
INK, INK_SECOND, GRID, AXIS, DOT = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#8a8a8a"
KIND_COLOUR = {"unchanged": INK, "loss": "#257de0", "gain": "#ec4647", "one parent": "#008a17"}
KIND_LEGEND = {"unchanged": "predicted: copies unchanged", "loss": "predicted: loss", "gain": "predicted: gain",
               "one parent": "predicted: one parent, copies unchanged"}
DEPTH_AXIS_MIN_HALF_RANGE, DEPTH_AXIS_MAX_HALF_RANGE = 1.5, 3.0
TWO_READ_AXIS_MIN_TOP, TWO_READ_AXIS_MAX_TOP = 0.20, 0.40
LABEL_ROWS = 3           # rows of labels above the picture; a label takes the lowest row that is free
LABEL_CHAR_SHARE = 0.0052  # width of one character of a label as a share of the x axis

TRACK_DEPTH_COLUMNS = ["chrom", "start", "end", "log2_ratio"]
TRACK_ON_TARGET_COLUMNS = ["chrom", "pos", "ref_reads", "alt_reads", "alt_share_corrected"]
TRACK_TWO_READ_COLUMNS = ["chrom", "arm", "start", "end", "sites_two_reads", "sites_two_reads_differ",
                          "rate", "interval_low", "interval_high"]


def layout(bin_rows: list) -> dict:
    """Place of every chromosome on the x axis, in megabases, in genome order."""
    ends = {}
    for r in bin_rows:
        ends[r["chrom"]] = max(ends.get(r["chrom"], 0), int(r["end"]))
    order = sorted(ends, key=chrom_key)
    offset, x = {}, 0.0
    for c in order:
        offset[c] = x
        x += ends[c] / 1e6
    return {"order": order, "offset": offset, "end": ends, "total": x}


def reference_bias(calibration_path):
    """Weight of reads of the alternate allele from <sample>.cn_calibration.tsv, or None."""
    if not calibration_path or not Path(calibration_path).is_file():
        return None
    for r in read_table(calibration_path):
        if r["item"].startswith("reference bias"):
            return number(r["value"])
    return None


def measured(bins_path, two_read_path, sites_path, excluded_windows_path, calibration_path, rules: Rules) -> dict:
    """Everything that is drawn as dots: the same for every hypothesis of the sample."""
    bin_rows = read_table(bins_path)
    if not bin_rows:
        die(f"{bins_path}: no bin")
    lay = layout(bin_rows)
    off = lay["offset"]
    used = [r for r in bin_rows if r["used"] == "yes" and number(r["log2_ratio"]) is not None]
    used.sort(key=lambda r: (chrom_key(r["chrom"]), int(r["start"])))
    used_keys = {(r["chrom"], int(r["start"])) for r in used}
    out = {
        "layout": lay,
        "male": {r.get("x_normal_copies", "2") for r in bin_rows} == {"1"},
        "depth_x": np.array([off[r["chrom"]] + (int(r["start"]) + int(r["end"])) / 2e6 for r in used]),
        "depth_y": np.array([float(r["log2_ratio"]) for r in used]),
        "depth_rows": [{"chrom": r["chrom"], "start": r["start"], "end": r["end"], "log2_ratio": r["log2_ratio"]}
                       for r in used],
        "site_rows": [], "two_read_note": "" if two_read_path else "no off-target allele counts were given",
        "blocks": [], "block_sites": rules.i("two_read_min_region_sites"),
        "site_x": np.zeros(0), "site_y": np.zeros(0), "bias": None, "on_target_note": "",
    }
    # off target: consecutive used bins of one arm are pooled until the block holds enough sites
    if two_read_path:
        counts = {(r["chrom"], int(r["start"])): (int(r["sites_two_reads"]), int(r["sites_two_reads_differ"]))
                  for r in read_table(two_read_path)}
        by_arm = {}
        for r in used:
            by_arm.setdefault((r["chrom"], r["arm"]), []).append(r)
        for (chrom, arm), rows in by_arm.items():
            arm_blocks, cur = [], None
            for r in rows:
                n, d = counts.get((chrom, int(r["start"])), (0, 0))
                if cur is None:
                    cur = {"chrom": chrom, "arm": arm, "start": int(r["start"]), "end": int(r["end"]),
                           "sites": 0, "differ": 0}
                cur["end"] = int(r["end"])
                cur["sites"] += n
                cur["differ"] += d
                if cur["sites"] >= out["block_sites"]:
                    arm_blocks.append(cur)
                    cur = None
            if cur is not None and arm_blocks:          # what is left of the arm joins its last block
                last = arm_blocks[-1]
                last["end"] = cur["end"]
                last["sites"] += cur["sites"]
                last["differ"] += cur["differ"]
            # an arm with fewer sites in all than one block is not drawn
            for b in arm_blocks:
                low, high = wilson_interval(b["differ"], b["sites"])
                b.update(rate=b["differ"] / b["sites"], low=low, high=high,
                         x=off[chrom] + (b["start"] + b["end"]) / 2e6)
            out["blocks"] += arm_blocks
    # on target: the sites the fit read, each corrected for the bias the fit measured
    bias = reference_bias(calibration_path)
    out["bias"] = bias
    if not sites_path:
        out["on_target_note"] = "no on-target allele counts were given"
    elif bias is None:
        out["on_target_note"] = "the fit measured no reference bias: on-target allele counts are not drawn"
    else:
        spans = {}
        if excluded_windows_path:
            for r in read_table(excluded_windows_path):
                spans.setdefault(r["chrom"], []).append((int(r["start"]), int(r["end"])))
        size, min_depth = rules.i("bin_size_bp"), rules.i("on_target_min_depth")
        xs, ys = [], []
        for r in read_table(sites_path):
            ref, alt = int(r["ref_reads"]), int(r["alt_reads"])
            pos = int(r["pos"])
            if ref + alt < min_depth or (r["chrom"], ((pos - 1) // size) * size) not in used_keys:
                continue
            if any(s <= pos - 1 < e for s, e in spans.get(r["chrom"], ())):
                continue
            share = alt / (ref + alt)
            xs.append(off[r["chrom"]] + pos / 1e6)
            ys.append(share / (share + (1.0 - share) * bias))
            out["site_rows"].append({"chrom": r["chrom"], "pos": str(pos), "ref_reads": str(ref),
                                     "alt_reads": str(alt), "alt_share_corrected": f"{ys[-1]:.4f}"})
        out["site_x"], out["site_y"] = np.array(xs), np.array(ys)
        if not xs:
            out["on_target_note"] = "no on-target site of sufficient depth in a bin that the fit used"
    return out


def write_tracks(meas: dict, prefix: str, rules: Rules) -> dict:
    """The dots of the three panels as tables: what measured() holds, row for row. Returns the
    number of rows of each."""
    made = f"copy_number_plot.py {__version__}; measured values, the same for every hypothesis of the sample"
    write_table(f"{prefix}.cn_track_depth.tsv", TRACK_DEPTH_COLUMNS, meas["depth_rows"], notes=[
        f"{made}; the log2 ratio of every bin that the fit used"])
    bias = "not measured" if meas["bias"] is None else f"{meas['bias']:.3f}"
    notes = [f"{made}; on-target sites of at least {rules.i('on_target_min_depth')} reads in a bin that the fit "
             f"used, outside the windows left out of the allele readings",
             f"alt_share_corrected: reads of the alternate allele over all reads, with the weight {bias} of an "
             f"alternate read against a reference read that the fit measured in this sample"]
    if meas["on_target_note"]:
        notes.append(f"no row: {meas['on_target_note']}")
    write_table(f"{prefix}.cn_track_on_target.tsv", TRACK_ON_TARGET_COLUMNS, meas["site_rows"], notes=notes)
    blocks = sorted(meas["blocks"], key=lambda b: (chrom_key(b["chrom"]), b["start"]))
    rows = [{"chrom": b["chrom"], "arm": b["arm"], "start": str(b["start"]), "end": str(b["end"]),
             "sites_two_reads": str(b["sites"]), "sites_two_reads_differ": str(b["differ"]),
             "rate": f"{b['rate']:.4f}", "interval_low": f"{b['low']:.4f}", "interval_high": f"{b['high']:.4f}"}
            for b in blocks]
    notes = [f"{made}; sites covered by exactly two reads, pooled over consecutive used bins of one arm until a "
             f"block holds {meas['block_sites']} sites; what is left of an arm joins its last block; an arm with "
             f"fewer sites in all has no row",
             "rate: the share of the sites whose two reads differ, with its 95% interval"]
    if meas["two_read_note"]:
        notes.append(f"no row: {meas['two_read_note']}")
    write_table(f"{prefix}.cn_track_two_read.tsv", TRACK_TWO_READ_COLUMNS, rows, notes=notes)
    return {"depth": len(meas["depth_rows"]), "on_target": len(meas["site_rows"]), "two_read": len(rows)}


def plan_hypothesis(lay: dict, seg_rows: list, karyotype: dict, male: bool, x_name: str) -> dict:
    """Lines (x from, x to, level, kind) of the three panels and the labels of one hypothesis."""
    off = lay["offset"]
    abnormalities = karyotype.get("abnormalities", [])
    baseline = int(karyotype["baseline_copies"])
    if "x_copies_expected" not in karyotype:
        die("a karyotype record has no 'x_copies_expected': it was written before the table of sex complements")
    x_expected = int(karyotype["x_copies_expected"])
    lines = {"depth": [], "on_target": [], "two_read": []}
    for r in seg_rows:
        if r["chrom"] not in off:
            continue
        x0, x1 = off[r["chrom"]] + int(r["start"]) / 1e6, off[r["chrom"]] + int(r["end"]) / 1e6
        kind = state_of(r, expected_of(r["chrom"], baseline, x_name, x_expected), male and r["chrom"] == x_name)
        level = number(r["log2_predicted"])
        if level is not None:
            lines["depth"].append((x0, x1, level, kind))
        share = number(r["on_target_predicted"])
        if share is not None:
            lines["on_target"].append((x0, x1, share, kind))
            if abs(share - 0.5) > 1e-9:
                lines["on_target"].append((x0, x1, 1.0 - share, kind))
        rate = number(r["two_read_predicted"])
        if rate is not None:
            lines["two_read"].append((x0, x1, rate, kind))
    labels = [(off[a["chrom"]] + (int(a["start"]) + int(a["end"])) / 2e6, a["label"], a["kind"])
              for a in abnormalities if a["chrom"] in off]
    labels.sort()
    return {"lines": lines, "labels": labels, "kinds": sorted({k for v in lines.values() for *_x, k in v})}


def draw(meas: dict, plan: dict, header: list, footer: str, out_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    lay = meas["layout"]
    head_lines = [ln for block in header for ln in textwrap.wrap(block, 175)[:3]]
    top = 0.955 - 0.021 * len(head_lines)
    fig = plt.figure(figsize=(16, 10), dpi=150, facecolor="white")
    grid = fig.add_gridspec(4, 1, height_ratios=[0.6, 3.0, 3.0, 2.2], hspace=0.14,
                            left=0.05, right=0.985, top=top, bottom=0.085)
    ax_lab = fig.add_subplot(grid[0])
    ax_depth = fig.add_subplot(grid[1], sharex=ax_lab)
    ax_on = fig.add_subplot(grid[2], sharex=ax_lab)
    ax_two = fig.add_subplot(grid[3], sharex=ax_lab)
    for i, text in enumerate(head_lines):
        fig.text(0.05, 0.975 - 0.021 * i, text, va="top", ha="left", color=INK if i < 2 else INK_SECOND,
                 fontsize=13 if i == 0 else 9.5, weight="bold" if i == 0 else "normal")
    fig.text(0.05, 0.008, "\n".join(textwrap.wrap(footer, 215)), va="bottom", ha="left", color=INK_SECOND,
             fontsize=7.5, linespacing=1.35)

    def frame(ax, title, ylabel):
        ax.set_title(title, loc="left", fontsize=9.5, color=INK, pad=4)
        ax.set_ylabel(ylabel, fontsize=9, color=INK_SECOND)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for c in lay["order"][1:]:
            ax.axvline(lay["offset"][c], color=GRID, linewidth=0.8, zorder=0)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(AXIS)
        ax.tick_params(axis="y", colors=INK_SECOND, labelsize=8, length=0)
        ax.tick_params(axis="x", length=0, labelbottom=False)

    def levels(ax, rows):
        for x0, x1, y, kind in rows:
            ax.plot([x0, x1], [y, y], color=KIND_COLOUR[kind], linewidth=2.0, solid_capstyle="butt", zorder=3)

    # changes of the karyotype line, each at its place
    ax_lab.set_axis_off()
    ax_lab.set_ylim(0, 1)
    rows = [[] for _ in range(LABEL_ROWS)]           # spans taken in each row of labels
    char = lay["total"] * LABEL_CHAR_SHARE
    hidden = 0
    for x, text, kind in plan["labels"]:
        width = char * (len(text) + 2)
        x0 = min(max(x - width / 2.0, 0.0), max(lay["total"] - width, 0.0))
        row = next((i for i, taken in enumerate(rows) if all(x0 >= e or x0 + width <= s for s, e in taken)), None)
        if row is None:
            hidden += 1
            continue
        rows[row].append((x0, x0 + width))
        y = 0.10 + row * (0.84 / LABEL_ROWS)
        ax_lab.plot([x, x], [0.0, 0.07], color=KIND_COLOUR.get(kind, INK), linewidth=2.0, solid_capstyle="butt")
        if row:
            ax_lab.plot([x, x], [0.07, y], color=AXIS, linewidth=0.8)
        ax_lab.text(x0 + width / 2.0, y, text, ha="center", va="bottom", fontsize=9, color=INK)
    if hidden:
        ax_lab.text(lay["total"], 1.0, f"{hidden} more change(s) not written here: see the karyotype file",
                    ha="right", va="bottom", fontsize=8, color=INK_SECOND)

    # depth
    frame(ax_depth, "Depth: log2 ratio of every 1 Mb bin the fit used (dots), and the level the hypothesis "
          "predicts for each segment (lines)", "log2 ratio")
    y = meas["depth_y"]
    predicted = [row[2] for row in plan["lines"]["depth"]]
    half = max([DEPTH_AXIS_MIN_HALF_RANGE] + [abs(v) + 0.3 for v in predicted])
    half = min(half, DEPTH_AXIS_MAX_HALF_RANGE)
    inside = np.abs(y) <= half
    ax_depth.scatter(meas["depth_x"][inside], y[inside], s=4, color=DOT, alpha=0.7, linewidths=0, rasterized=True)
    for sign, marker in ((1, "^"), (-1, "v")):
        beyond = (~inside) & (np.sign(y) == sign)
        if beyond.any():
            ax_depth.scatter(meas["depth_x"][beyond], np.full(int(beyond.sum()), sign * half * 0.985), s=14,
                             marker=marker, color=DOT, linewidths=0, clip_on=False)
    levels(ax_depth, plan["lines"]["depth"])
    ax_depth.set_ylim(-half, half)

    # on target
    frame(ax_on, "On target: share of reads of the alternate allele at every site the fit read, corrected for the "
          "reference bias (dots), and the two levels the ratio of parents predicts (lines)", "alternate share")
    if len(meas["site_x"]):
        ax_on.scatter(meas["site_x"], meas["site_y"], s=1.6, color=DOT, alpha=0.22, linewidths=0, rasterized=True)
        levels(ax_on, plan["lines"]["on_target"])
    else:
        ax_on.text(0.5, 0.5, meas["on_target_note"], transform=ax_on.transAxes, ha="center", va="center",
                   fontsize=9.5, color=INK_SECOND)
    ax_on.set_ylim(-0.03, 1.03)
    ax_on.set_yticks([0, 0.25, 0.5, 0.75, 1.0])

    # off target
    frame(ax_two, f"Off target: share of two-read sites whose two reads differ, per block of at least "
          f"{meas['block_sites']} sites within one arm, with its 95% interval (dots and bars), and the share the "
          "ratio of parents predicts (lines)", "share that differ")
    blocks = meas["blocks"]
    top_two = TWO_READ_AXIS_MIN_TOP
    if blocks:
        bx = np.array([b["x"] for b in blocks])
        rate = np.array([b["rate"] for b in blocks])
        low, high = np.array([b["low"] for b in blocks]), np.array([b["high"] for b in blocks])
        top_two = min(TWO_READ_AXIS_MAX_TOP, max(TWO_READ_AXIS_MIN_TOP, float(np.percentile(high, 99)) * 1.1))
        ax_two.errorbar(bx, rate, yerr=[np.clip(rate - low, 0.0, None), np.clip(high - rate, 0.0, None)],
                        fmt="o", markersize=2.6, color=DOT,
                        ecolor=AXIS, elinewidth=0.8, zorder=2)
        levels(ax_two, plan["lines"]["two_read"])
    else:
        ax_two.text(0.5, 0.5, "no block of two-read sites of sufficient size", transform=ax_two.transAxes,
                    ha="center", va="center", fontsize=9.5, color=INK_SECOND)
    ax_two.set_ylim(0, top_two)
    ax_two.set_xlim(0, lay["total"])
    ax_two.tick_params(axis="x", labelbottom=True, labelsize=8, colors=INK_SECOND)
    ax_two.set_xticks([lay["offset"][c] + lay["end"][c] / 2e6 for c in lay["order"]])
    ax_two.set_xticklabels([c[3:] if c.startswith("chr") else c for c in lay["order"]])
    ax_two.set_xlabel("chromosome", fontsize=9, color=INK_SECOND)

    kinds = ["unchanged"] + [k for k in ("loss", "gain", "one parent") if k in plan["kinds"]]
    handles = [Line2D([], [], marker="o", linestyle="none", markersize=4, color=DOT, label="measured")]
    handles += [Line2D([], [], color=KIND_COLOUR[k], linewidth=2.0, label=KIND_LEGEND[k]) for k in kinds]
    fig.legend(handles=handles, loc="upper right", bbox_to_anchor=(0.985, 0.995), ncol=len(handles), frameon=False,
               fontsize=8.5, labelcolor=INK_SECOND, handlelength=1.6, columnspacing=1.4)
    fig.savefig(out_path, facecolor="white")
    plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--index", required=True, type=Path, help="<sample>.cn_hypotheses.tsv")
    ap.add_argument("--fit-dir", required=True, type=Path, help="folder with the files of every hypothesis")
    ap.add_argument("--bins", required=True, type=Path, help="<sample>.cn_bins.tsv")
    ap.add_argument("--two-read", type=Path, help="<sample>.cn_two_read_bins.tsv")
    ap.add_argument("--on-target-sites", type=Path, help="<sample>.cn_on_target_sites.tsv.gz")
    ap.add_argument("--excluded-windows", type=Path, help="run list of windows left out of the allele readings")
    ap.add_argument("--calibration", type=Path, help="<sample>.cn_calibration.tsv")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    # matplotlib keeps a cache; it is kept with the output and not in the home directory
    os.environ.setdefault("MPLCONFIGDIR", str(args.out_dir / ".matplotlib"))
    index = read_table(args.index)
    if not index:
        die(f"{args.index}: no hypothesis")
    meas = measured(args.bins, args.two_read, args.on_target_sites, args.excluded_windows, args.calibration, rules)
    tracks = write_tracks(meas, str(args.out_dir / args.sample), rules)
    bias = "not measured" if meas["bias"] is None else f"{meas['bias']:.3f}"
    footer = ("Dots are measured and are the same in every picture of this sample; lines are what this hypothesis "
              "predicts at its purity. "
              f"Weight of alternate reads used for the correction: {bias}. Bins and sites that the fit left out are "
              "not drawn. Triangles at the edge of the depth panel are bins beyond its range.")
    x_name = rules.s("sex_x_chromosome")
    written = 0
    for row in sorted(index, key=lambda r: int(r["hypothesis"])):
        k = int(row["hypothesis"])
        seg_path = args.fit_dir / f"{args.sample}.cn_h{k}.segments.tsv"
        kar_path = args.fit_dir / f"{args.sample}.cn_h{k}.karyotype.json"
        if not seg_path.is_file() or not kar_path.is_file():
            die(f"hypothesis {k} of {args.index.name} has no segments or no karyotype file in {args.fit_dir}")
        with open(kar_path) as fh:
            karyotype = json.load(fh)
        plan = plan_hypothesis(meas["layout"], read_table(seg_path), karyotype, meas["male"], x_name)
        is_default = row["default"] == "yes"
        header = [
            f"{args.sample}: copy number, hypothesis {k} of {len(index)}"
            + (" (the default of the rule)" if is_default else ""),
            row["karyotype"],
            f"ploidy {row['ploidy']}; purity {row['purity']}; "
            + (f"default decided by {row['what_decided_the_default']}" if is_default
               else f"against the default: {row['relation_to_default']}"),
        ]
        draw(meas, plan, header, footer, args.out_dir / f"{args.sample}.cn_h{k}.genome.png")
        written += 1
    print(f"{args.sample}: {written} picture(s), one per hypothesis; track tables: {tracks['depth']} bins, "
          f"{tracks['on_target']} on-target sites, {tracks['two_read']} off-target blocks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
