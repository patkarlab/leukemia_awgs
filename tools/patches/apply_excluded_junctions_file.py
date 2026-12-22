#!/usr/bin/env python3
"""
apply_excluded_junctions_file.py

The junctions the exclusion list drops are written to a file of their own,
so that the dashboard can show them behind a switch (B5).

What
----
  * bin/annotate_al_fusions.py (0.13.0): --excluded-output FILE writes the
    dropped junctions with the columns of the table and two more,
    excluded_reason and excluded_patients ("3 of 9 patients" for a row of a
    derived list, empty for a row of the hand-kept list). excluded_detail()
    returns both; excluded_reason() is unchanged for its callers.
  * modules/local/annotate_al_fusions.nf: <id>.excluded_junctions.tsv is
    written, and published beside the fusion tables, for a panel that has
    a derived exclusion list (aWGS_AL_v2). A legacy panel gets no new file.

The main table is byte for byte the same with or without the option: the
exclusion list is unchanged, and so is what it drops.

Usage
-----
    python3 tools/patches/apply_excluded_junctions_file.py --check
    python3 tools/patches/apply_excluded_junctions_file.py
    python3 tools/patches/apply_excluded_junctions_file.py --revert

Backup: <file>.exclfile.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/annotate_al_fusions.py': [('__version__ = "0.12.0"\n', '__version__ = "0.13.0"\n'), ('                override = mark.startswith("exclude")\n                if mark.startswith("keep") or (named and not override):\n', '                override = mark.startswith("exclude")\n                patients = f[5].strip() if len(f) > 7 else ""\n                if mark.startswith("keep") or (named and not override):\n'), ('                out.setdefault((ca, cb), []).append((pa, pb, tol, note, override))\n                out.setdefault((cb, ca), []).append((pb, pa, tol, note, override))\n', '                out.setdefault((ca, cb), []).append(\n                    (pa, pb, tol, note, override, patients))\n                out.setdefault((cb, ca), []).append(\n                    (pb, pa, tol, note, override, patients))\n'), ('    """Why this junction is excluded, or None.\n', '    """Why this junction is excluded, or None. See excluded_detail()."""\n    detail = excluded_detail(excl, row)\n    return detail[0] if detail else None\n\n\ndef excluded_detail(excl, row):\n    """(why, patients) for a junction that is excluded, or None. `patients`\n    is the count a derived list gives ("3 of 9 patients"), empty for a row\n    of the hand-kept list.\n'), ('    for pa, pb, tol, note, override in excl.get(\n', '    for pa, pb, tol, note, override, patients in excl.get(\n'), ('                return note or "base-identical junction seen in unrelated patients"\n', '                return (note or "base-identical junction seen in unrelated "\n                        "patients"), patients\n'), ('                         "follows the gene-body rule.")\n    ap.add_argument("--excluded-tol", type=int, default=50,\n', '                         "follows the gene-body rule.")\n    ap.add_argument("--excluded-output", type=Path, default=None,\n                    help="Write the junctions the exclusion list drops to "\n                         "this TSV: the columns of the table, then "\n                         "excluded_reason and excluded_patients. For "\n                         "display only; the main table is the same with or "\n                         "without it.")\n    ap.add_argument("--excluded-tol", type=int, default=50,\n'), ('            why = excluded_reason(excl, r)\n            (dropped if why else keep).append((r, why))\n', '            detail = excluded_detail(excl, r)\n            if detail:\n                r = dict(r, excluded_reason=detail[0],\n                         excluded_patients=detail[1])\n            (dropped if detail else keep).append(\n                (r, detail[0] if detail else None))\n'), ('        w.writerows([r for r, _ in keep])\n\n', '        w.writerows([r for r, _ in keep])\n\n    if args.excluded_output is not None:\n        with open(args.excluded_output, "w", newline="") as fh:\n            w = csv.DictWriter(\n                fh, fieldnames=COLUMNS + ["excluded_reason",\n                                          "excluded_patients"],\n                delimiter="\\t", lineterminator="\\n", extrasaction="ignore")\n            w.writeheader()\n            w.writerows([r for r, _ in dropped])\n\n')], 'modules/local/annotate_al_fusions.nf': [('    tuple val(meta), path("${meta.id}.al_fusions.tsv"), emit: tsv\n    path "versions.yml",                                emit: versions\n', '    tuple val(meta), path("${meta.id}.al_fusions.tsv"), emit: tsv\n    // The junctions the exclusion list dropped, for the dashboard\'s\n    // switch. Written only for a panel with a derived exclusion list.\n    tuple val(meta), path("${meta.id}.excluded_junctions.tsv"), emit: excluded, optional: true\n    path "versions.yml",                                emit: versions\n'), ('    def derived_arg = excluded_derived.toString().tokenize(\'/\').last() == \'NO_FILE\' ? \'\' : "${excluded_derived}"\n    // The panel\'s anchor windows; a panel without them sends the\n', '    def derived_arg = excluded_derived.toString().tokenize(\'/\').last() == \'NO_FILE\' ? \'\' : "${excluded_derived}"\n    def excluded_out = derived_arg ? "--excluded-output ${meta.id}.excluded_junctions.tsv" : \'\'\n    // The panel\'s anchor windows; a panel without them sends the\n'), ('        ${lesion_arg} ${windows_arg} \\\\\n', '        ${lesion_arg} ${windows_arg} ${excluded_out} \\\\\n')], 'tests/test_excluded_junctions.py': [(' 23. outside the tolerance                             kept\n\n', ' 23. outside the tolerance                             kept\n 24. the patient count of a dropped junction           given for a derived\n                                                       row, empty for a row\n                                                       of the hand list\n\n'), ('          ann.excluded_reason(both, j("chr1", 1201, "chr5", 9000)) is None)\n\n', '          ann.excluded_reason(both, j("chr1", 1201, "chr5", 9000)) is None)\n    detail = ann.excluded_detail(both, j("chr1", 1100, "chr5", 8900))\n    check("the patient count of a derived row is given beside the reason",\n          detail is not None and detail[1] == "3 of 9 patients"\n          and detail[0] == ann.excluded_reason(both, j("chr1", 1100, "chr5",\n                                                       8900)), str(detail))\n    detail = ann.excluded_detail(legacy, j("chr10", 1000, "chr11", 9000))\n    check("a row of the hand list has a reason and no patient count",\n          detail == ("by hand", ""), str(detail))\n    check("a junction that is kept has no detail",\n          ann.excluded_detail(both, j("chr1", 1201, "chr5", 9000)) is None)\n\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "excluded_junctions_file_v1", ".exclfile.bak", EDITS))
