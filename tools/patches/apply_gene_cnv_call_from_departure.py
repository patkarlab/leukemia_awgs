#!/usr/bin/env python3
"""
Gene-level copy number: a segment is called from its departure from its own region.

  Third step of the gene-level fixes, for panels whose block names a rules
  table. The scan measures every window against the level of its region (the
  median of the region's reference-adjusted bins) and accepts it on that
  departure. The table, though, wrote call and copies from the departure
  plus that level. The level of a region holds whatever the reference adds
  to the region as a whole: with two run-mates, a chromosome that one of
  them has lost lifts every region on it by about 0.4. A segment below the
  level of its region could so be written "GAIN".

  bin/gene_cnv_describe.py (0.2.0 to 0.3.0)
      region_segments(): call and copy_number come from the departure. New
      columns departure_log2 and region_level_log2; median_log2 is still
      written and is their sum, as before.

  bin/call_gene_cnv.py (0.3.0 to 0.4.0)
      Version and description only.

  conf/panels.config
      Checksum of assets/gene_cnv_rules.tsv (the note line of the table of
      segments says which column the call is read from).

  tests/test_gene_cnv_segments.py
      23 checks. New: a window at 0.2 in a region whose level is 0.5 is a
      loss of 0.3 with 1.62 copies (it was "GAIN, 2.30"); in every row of
      the constructed sample the call follows the departure.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/call_gene_cnv.py': [('reader filters. Without the option the tables are byte for byte what they\nwere.\n', 'reader filters. A segment is called a loss or a gain, and given its copies,\nfrom its departure from the level of its own region. Without the option the\ntables are byte for byte what they were.\n'), ('__version__ = "0.3.0"\n', '__version__ = "0.4.0"\n')], 'bin/gene_cnv_describe.py': [('    outside the default view stays in the table with the reason.\n', '    outside the default view stays in the table with the reason;\n  - a segment is called from its departure from the level of its own region\n    (departure_log2). The level of a region is the median of its\n    reference-adjusted bins (region_level_log2); it holds whatever the\n    reference adds to the whole region, for instance a chromosome that a\n    run-mate has lost. The step without a rules table calls a segment from\n    the sum of the two (median_log2, still written), so that a segment below\n    the level of its region could read as a gain.\n'), ('\nimport copy_number_tables as cnt\n', '\nimport numpy as np\n\nimport copy_number_tables as cnt\n'), ('__version__ = "0.2.0"\n', '__version__ = "0.3.0"\n'), ('                     "median_log2", "copy_number", "call", "exons", "exon_support",\n', '                     "departure_log2", "region_level_log2", "median_log2", "copy_number",\n                     "call", "exons", "exon_support",\n'), ('    n_region = len(region.adjusted)\n    exon_needed = rules.s("default_view_exon_needed") == "yes"\n', '    n_region = len(region.adjusted)\n    # The level of the region: what the scan measures every window against.\n    region_level = float(np.nanmedian(region.adjusted)) if n_region else 0.0\n    exon_needed = rules.s("default_view_exon_needed") == "yes"\n'), ('        start, end = int(first), int(last) + scan.binsize\n        wording, d_start, d_end, numbers, exon_or_unannotated = exon_reading(\n', '        start, end = int(first), int(last) + scan.binsize\n        departure = level - region_level\n        wording, d_start, d_end, numbers, exon_or_unannotated = exon_reading(\n'), ('            "start": start, "end": end, "n_bins": n_bins, "span_bp": end - start,\n            "median_log2": f"{level:.3f}",\n', '            "start": start, "end": end, "n_bins": n_bins, "span_bp": end - start,\n            "departure_log2": f"{departure:.3f}", "region_level_log2": f"{region_level:.3f}",\n            "median_log2": f"{level:.3f}",\n'), ('            "copy_number": f"{copies_of(level, scan.purity):.2f}",\n            "call": "LOSS" if level < 0 else "GAIN",\n', '            "copy_number": f"{copies_of(departure, scan.purity):.2f}",\n            "call": "LOSS" if departure < 0 else "GAIN",\n')], 'conf/panels.config': [("                gene_cnv_rules  : '0648ecaf',\n", "                gene_cnv_rules  : 'fbea2631',\n")], 'tests/test_gene_cnv_segments.py': [('     rules table\n"""\n', '     rules table\n  4. a segment is called from its departure from the level of its own\n     region: below that level it is a loss, whatever the reference adds to\n     the region as a whole\n"""\n'), ('    same = ["region", "chrom", "start", "end", "n_bins", "span_bp", "median_log2", "copy_number", "call"]\n', '    same = ["region", "chrom", "start", "end", "n_bins", "span_bp", "median_log2"]\n'), ('          and len(rows) == 9, f"{len(rows)} rows, {len(rows_kept)} without the filter")\n    unannotated = [r for r in rows if r["region"] not in ("SIMA", "SIMD")]\n', '          and len(rows) == 9, f"{len(rows)} rows, {len(rows_kept)} without the filter")\n    check("every row: the departure is the level less the level of the region, and the call follows it",\n          all(abs(float(r["departure_log2"]) - (float(r["median_log2"]) - float(r["region_level_log2"]))) < 0.0015\n              and r["call"] == ("LOSS" if float(r["departure_log2"]) < 0 else "GAIN")\n              and abs(float(r["copy_number"]) - 2 * 2 ** float(r["departure_log2"])) < 0.006 for r in rows))\n    unannotated = [r for r in rows if r["region"] not in ("SIMA", "SIMD")]\n'), ('\nprint(f"{passed} passed, {failed} failed")\n', '\n# ---- 4. the call comes from the departure from the level of the region\n# A region that reads 0.5 as a whole (a run-mate has lost the chromosome) with a window at 0.2:\n# 0.3 below its region. Without a rules table that window was written "GAIN, 2.30 copies".\nlifted = describe.Region("S", "SIMQ", "chr1", positions, [0.0] * 20, [0.5] * 20, exons)\nrows = describe.region_segments(rules, lifted, scan, scanner_of([(4000, 6000, 0.2, 3)]), copies)\ncheck("a window below the level of its region is a loss",\n      rows[0]["call"] == "LOSS" and rows[0]["departure_log2"] == "-0.300"\n      and rows[0]["region_level_log2"] == "0.500" and rows[0]["median_log2"] == "0.200"\n      and rows[0]["copy_number"] == "1.62", str(rows[0]))\nrows = describe.region_segments(rules, lifted, scan, scanner_of([(4000, 6000, 0.9, 3)]), copies)\ncheck("a window above it is a gain, with the copies of its departure",\n      rows[0]["call"] == "GAIN" and rows[0]["departure_log2"] == "0.400" and rows[0]["copy_number"] == "2.64",\n      str(rows[0]))\n\nprint(f"{passed} passed, {failed} failed")\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "gene_cnv_call_from_departure_v1", ".pregcd.bak", EDITS))
