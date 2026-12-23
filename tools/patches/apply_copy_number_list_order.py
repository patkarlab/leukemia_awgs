#!/usr/bin/env python3
"""
apply_copy_number_list_order.py

Two fixes to what the copy number steps write, found in their first run in
the pipeline. No number and no choice changes.

  bin/copy_number_bins.py (candidates), bin/copy_number_alleles.py (windows)
      The two lists across the samples of a run wrote the values of the
      samples in the order in which the tables were handed over, which in
      the pipeline is the order in which the tasks ended: two runs of the
      same samples could write the same list in two orders. The tables are
      now read in the order of their file names, and a note line of each
      list names that order.
  bin/copy_number_karyotype.py
      "changes are written against 1 copy", not "1 copies".
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/copy_number_alleles.py': [('    tables = [read_table(p) for p in args.window_tables]\n', '    paths = sorted(args.window_tables, key=lambda p: p.name)     # values per sample are written in this order\n    tables = [read_table(p) for p in paths]\n'), ('                       "sample of the run"])\n', '                       "sample of the run",\n                       "values per sample are in the order of these tables: " + "; ".join(p.name for p in paths)])\n')], 'bin/copy_number_bins.py': [('    tables = [read_table(p) for p in args.bin_tables]\n', '    paths = sorted(args.bin_tables, key=lambda p: p.name)     # values per sample are written in this order\n    tables = [read_table(p) for p in paths]\n'), ('                       f"of at most {spread_limit}. Listed for review; these bins stay in the fit."])\n', '                       f"of at most {spread_limit}. Listed for review; these bins stay in the fit.",\n                       "values per sample are in the order of these tables: " + "; ".join(p.name for p in paths)])\n')], 'bin/copy_number_karyotype.py': [('        tail.append(f"changes are written against {base} copies")\n', '        tail.append(f"changes are written against {base} cop{\'y\' if base == 1 else \'ies\'}")\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "copy_number_list_order_v1", ".cnorder.bak", EDITS))
