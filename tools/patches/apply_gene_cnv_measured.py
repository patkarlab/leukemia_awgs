#!/usr/bin/env python3
"""
Gene-level copy number: every region row holds what was measured.

A region with cover in too few of its bins in the sample, and in enough of
them in the reference, is written as HOMOZYGOUS_LOSS. Its level was a
value fixed beforehand (log2 -3.0 less the level of the chromosome), its
ratio 0.000 and its copies 0.00, whatever the depth was. The row said
nothing of how empty the region is, nor of what the run-mates show there.

With a rules table every row of the table of regions now holds what was
measured over its bins, and the row of such a region holds measured values
in the place of the fixed ones.

  bin/gene_cnv_describe.py 0.8.0
    measured_cells: over the bins of a region, the median depth of the
    sample (median_depth), that depth over the sample's autosomal median
    (depth_over_autosomal_median) and the share of the bins with cover
    (covered_share); and for every run-mate the last two, each against
    the run-mate's own autosomal median
    (run_mate_depths_over_autosomal_median, run_mate_covered_shares), in
    the order of the other run-mate columns, which names no sample. A
    run-mate without a value over the bins reads "not assessed"; with no
    run-mate the cells read "not applicable".
  bin/call_gene_cnv.py 0.9.0
    The five cells on every row of <id>.gene_cnv.tsv. The row of a region
    that is empty here and has cover in the reference: median_log2,
    log2_vs_panel, ratio and copy_number are those of its bins, as on
    every other row (a bin without reads is taken at 0.01x before the
    logarithm, so the level of an empty region is a floor and the depth
    beside it is the measurement). The call is unchanged: it follows from
    the rule of cover alone, and the note of the table now says so.
    The table of regions that cannot be read gets the run-mates' two
    columns, so that "empty here and in the reference" can be seen in the
    figures.
    The head of every table states the two limits of that rule (a bin
    counts as covered at 0.25 of the autosomal median; a region is read
    where at least 0.5 of its bins are covered) and the floor.

Nothing is decided by the new cells. The call of no row changes, and a
panel without a rules table writes its three tables byte for byte as
before, the fixed value included.

Why this matters for reading the table: the fixed value hid what kind of
row this is. A region at the edge of the rule of cover (depth near a
quarter of the autosomal median in every sample of the run) read "0.00
copies" exactly like a region with no read at all.

assets/gene_cnv_rules.tsv: the notes of the two tables name the columns
and say what the row of such a region holds.

tests/test_gene_cnv_measured.py: 36 checks on constructed input: the
cells from constructed depths (a run-mate without a median, without a
value, with a value in some bins; no run-mate); the step on a constructed
run: the sample's cells against the per-bin table, the run-mates' against
its run-mate columns and in the same order; run-mates given in the other
order; the empty region (level, ratio and copies as measured, not the
fixed value; no cover here, cover in both run-mates); the region that is
not enriched; one run-mate and none; no column without a rules table; the
head of the tables and the notes. tests/test_gene_cnv.py follows the new
columns and the measured cells of the empty region.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/call_gene_cnv.py': [('before and no copies are stated there.\n\n', 'before and no copies are stated there.\n\nWith a rules table every row of the table of regions also holds what was\nmeasured over its bins: the median depth, that depth over the autosomal\nmedian and the share of bins with cover, in the sample and in every run-mate.\nA region that is empty here and has cover in the reference is then written\nwith the level, ratio and copies that were measured, not with a fixed value.\n\n'), ('__version__ = "0.8.0"\n', '__version__ = "0.9.0"\n'), ('        place = places.get(name)\n        if place is not None and not place.read:\n', '        place = places.get(name)\n        # With a rules table: what was measured over the bins of the region,\n        # in the sample and in every run-mate. Written on every row.\n        measured = (gene_cnv_describe.measured_cells(\n            rules, depths, auto_med, args.min_covered_fraction, mates, mate_medians, chrom, pos)\n            if rules else {})\n        mate_measured = {c: measured[c] for c in gene_cnv_describe.RUN_MATE_MEASURED_COLUMNS\n                         if c in measured}\n        if place is not None and not place.read:\n'), ('                "reason": rules.s("uninformative_none_expected").format(basis=place.basis),\n            })\n            continue\n        if frac_cov < args.min_covered_bins:\n', '                "reason": rules.s("uninformative_none_expected").format(basis=place.basis),\n            })\n            uninformative[-1].update(mate_measured)\n            continue\n        if frac_cov < args.min_covered_bins:\n'), ('                    gene_rows[-1].update(place.cells(rules))\n                continue\n', '                    gene_rows[-1].update(place.cells(rules))\n                if rules:\n                    # With a rules table the row holds what was measured, as\n                    # every other row does: the level of the region\'s bins\n                    # (a bin without reads is taken at the floor of the\n                    # logarithm), not a value fixed beforehand.\n                    raw = float(np.median(l2))\n                    level = raw - chrom_base.get(chrom, 0.0)\n                    gene_rows[-1].update({\n                        "median_log2": f"{level:.3f}",\n                        "log2_vs_panel": f"{raw:.3f}",\n                        "ratio": f"{2 ** level:.3f}",\n                        "copy_number": place.copy_number(rules, cn_from_log2(level, args.purity)),\n                    })\n                    gene_rows[-1].update(measured)\n                continue\n'), ('                           "homozygous deletion are indistinguishable"),\n            })\n            continue\n\n', '                           "homozygous deletion are indistinguishable"),\n            })\n            uninformative[-1].update(mate_measured)\n            continue\n\n'), ('            gene_rows[-1]["copy_number"] = place.copy_number(rules, cn_from_log2(med, args.purity))\n        # Segment threshold is the larger of the global floor and this\n', '            gene_rows[-1]["copy_number"] = place.copy_number(rules, cn_from_log2(med, args.purity))\n            gene_rows[-1].update(measured)\n        # Segment threshold is the larger of the global floor and this\n'), ('            f"a bin counts as covered at {args.min_covered_fraction} of the autosomal median",\n', '            f"a bin counts as covered at {args.min_covered_fraction} of the autosomal median; "\n            f"a region is read where at least {args.min_covered_bins} of its bins are covered; "\n            f"a bin without reads is taken at {gene_cnv_describe.DEPTH_FLOOR}x before the logarithm",\n')], 'bin/gene_cnv_describe.py': [('__version__ = "0.7.0"\n', '__version__ = "0.8.0"\n'), ('                 "used_as_baseline"] + EXPECTED_COLUMNS\nREGION_COLUMNS = ["sample", "region", "chrom", "start", "end", "n_bins", "median_log2",\n', '                 "used_as_baseline"] + EXPECTED_COLUMNS\n# What was measured over the bins of a region: in the sample, and in every\n# run-mate in the order of the other run-mate columns (no name is written).\nRUN_MATE_MEASURED_COLUMNS = ["run_mate_depths_over_autosomal_median", "run_mate_covered_shares"]\nMEASURED_COLUMNS = ["median_depth", "depth_over_autosomal_median",\n                    "covered_share"] + RUN_MATE_MEASURED_COLUMNS\nREGION_COLUMNS = ["sample", "region", "chrom", "start", "end", "n_bins", "median_log2",\n'), ('                  "n_reference_samples"] + EXPECTED_COLUMNS\n', '                  "n_reference_samples"] + EXPECTED_COLUMNS + MEASURED_COLUMNS\n'), ('UNINFORMATIVE_COLUMNS = ["sample", "region", "chrom", "n_bins", "frac_bins_covered",\n                         "median_depth", "autosomal_median_depth", "reason"]\n', 'UNINFORMATIVE_COLUMNS = (["sample", "region", "chrom", "n_bins", "frac_bins_covered",\n                          "median_depth", "autosomal_median_depth"]\n                         + RUN_MATE_MEASURED_COLUMNS + ["reason"])\n'), ('                f"{len(self.mates_covered)} with cover")\n\n', '                f"{len(self.mates_covered)} with cover")\n\n\ndef measured_cells(rules: cnt.Rules, depths, autosomal_median: float, covered_fraction: float,\n                   mates: list, medians: list, chrom: str, positions) -> dict:\n    """What was measured over the bins of a region. In the sample: the\n    median depth of its bins, that depth over the sample\'s autosomal median,\n    and the share of the bins that have cover. In every run-mate: the last\n    two, each against the run-mate\'s own autosomal median. mates are depths\n    keyed by (chrom, start); a run-mate without a value over these bins, or\n    without an autosomal median, reads as not assessed."""\n    not_assessed = rules.s("depth_not_assessed")\n    mate_depths, mate_shares = [], []\n    for mate, median in zip(mates, medians):\n        depth = np.array([mate.get((chrom, int(p)), np.nan) for p in positions], dtype=float)\n        if not median > 0 or np.all(np.isnan(depth)):\n            mate_depths.append(not_assessed)\n            mate_shares.append(not_assessed)\n            continue\n        mate_depths.append(f"{float(np.nanmedian(depth)) / median:.3f}")\n        with np.errstate(invalid="ignore"):\n            mate_shares.append(f"{float(np.mean(depth >= median * covered_fraction)):.3f}")\n    depths = np.asarray(depths, dtype=float)\n    return {\n        "median_depth": f"{float(np.median(depths)):.1f}",\n        "depth_over_autosomal_median": f"{float(np.median(depths)) / autosomal_median:.3f}",\n        "covered_share": f"{float(np.mean(depths >= autosomal_median * covered_fraction)):.3f}",\n        "run_mate_depths_over_autosomal_median": ";".join(mate_depths) or NOT_APPLICABLE,\n        "run_mate_covered_shares": ";".join(mate_shares) or NOT_APPLICABLE,\n    }\n\n')], 'conf/panels.config': [("                gene_cnv_rules  : '29a1a461',\n", "                gene_cnv_rules  : '6dd5b40e',\n")], 'tests/test_gene_cnv.py': [('NOT_STATED = "not stated: the copies expected here are not determined"\nSTATEMENT = ("# reference: run-mates, the 2 other sample(s) of the same run, panel and enrichment; "\n', 'NOT_STATED = "not stated: the copies expected here are not determined"\n# What was measured over the bins of a region, written with a rules table:\n# in the sample, and the last two of these in every run-mate.\nRUN_MATE_MEASURED = ["run_mate_depths_over_autosomal_median", "run_mate_covered_shares"]\nMEASURED = ["median_depth", "depth_over_autosomal_median", "covered_share"] + RUN_MATE_MEASURED\n# The cells of a region that is empty here and has cover in the reference:\n# fixed values without a rules table, what was measured with one.\nEMPTY_HERE = ("median_log2", "log2_vs_panel", "ratio", "copy_number")\nSTATEMENT = ("# reference: run-mates, the 2 other sample(s) of the same run, panel and enrichment; "\n'), ('            check(f"{name}: the columns are the old ones, those of what was expected and the two of the reference",\n                  header == header_old + expected + ["reference_kind", "reference_n"], str(header))\n', '            wanted = (header_old[:-1] + RUN_MATE_MEASURED + header_old[-1:] if name == "gene_cnv_uninformative"\n                      else header_old + expected + (MEASURED if name == "gene_cnv" else []))\n            check(f"{name}: the columns are the old ones, those of what was expected and measured, and the two "\n                  "of the reference", header == wanted + ["reference_kind", "reference_n"], str(header))\n'), ('            # no copies are stated, and every other cell is as it was.\n            same = [{c: (NOT_STATED if c == "copy_number" and r["chrom"] == "chrX" else (r[c] or "none"))\n                     for c in header_old} for r in rows_old]\n            check(f"{name}: the rows are those written without the rules table, but for the copies on X",\n                  [{c: r[c] for c in header_old} for r in rows] == same)\n', '            # no copies are stated. The row of a region that is empty here\n            # holds what was measured. Every other cell is as it was.\n\n            def as_before(old_row, new_row, c):\n                if c == "copy_number" and old_row["chrom"] == "chrX":\n                    return NOT_STATED\n                if old_row.get("call") == "HOMOZYGOUS_LOSS" and c in EMPTY_HERE:\n                    return new_row[c]\n                return old_row[c] or "none"\n\n            check(f"{name}: as many rows as without the rules table", len(rows) == len(rows_old))\n            same = [{c: as_before(r, n, c) for c in header_old} for r, n in zip(rows_old, rows)]\n            check(f"{name}: the rows are those written without the rules table, but for the copies on X and "\n                  "the measured cells of an empty region", [{c: r[c] for c in header_old} for r in rows] == same)\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "gene_cnv_measured_v1", ".gene_cnv_measured.bak", EDITS))
