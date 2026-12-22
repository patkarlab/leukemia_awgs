#!/usr/bin/env python3
"""
apply_anchor_windows_asset.py

Make the per-anchor windows of aWGS_AL_v2 a gated asset of the panel.

Why
---
bin/derive_anchor_windows.py writes assets/aWGS_AL_v2_anchor_windows.tsv:
for each enhancer-class anchor, and for MECOM, the design flank the released
BED was built with. A later commit lets a breakend inside that window fire
the anchor. This commit only names the file in the panel block and makes the
first gate of a run check it, so the rule cannot be switched on over a
windows file that has drifted from the panel. No call changes.

Change
------
  conf/panels.config
      Key anchor_windows in the AL_v2 block. The legacy panels have no such
      key and keep the gene-body rule for every anchor.
      The file's checksum joins the block's md5 map, which the run
      verifies before anything else; regenerating the file therefore means
      updating the checksum in the same commit.
  bin/check_panel_consistency.py  (0.3.1 -> 0.4.0)
      --anchor-windows and --window-classes. With a windows file:
        anchor_window_unknown    a row names no anchor in scope
        anchor_window_duplicate  an anchor has two rows
        anchor_window_class      the row's class is not the anchor table's
        anchor_window_missing    an anchor of a window class has no row
        anchor_window_gene       the row's gene coordinates are not those
                                 of the per-gene BED
        anchor_window_off_panel  gene and window do not lie inside one
                                 merged interval, or the window is empty
  modules/local/panel_consistency.nf, subworkflows/local/panel_gate.nf
      The file reaches the check as one more optional element of the
      per-panel tuple (NO_FILE on a panel without the key).
  tests/test_panel_consistency.py
      Seven cases on the made-up panel.

Usage
-----
    python3 tools/patches/apply_anchor_windows_asset.py --check
    python3 tools/patches/apply_anchor_windows_asset.py
    python3 tools/patches/apply_anchor_windows_asset.py --revert

Backup: <file>.anchorwin.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

PANELS_CONFIG = [
    ('''            gene_model_t2t = "${projectDir}/assets/aWGS_AL_v2_t2t_genes_chr.bed"
''',
     '''            gene_model_t2t = "${projectDir}/assets/aWGS_AL_v2_t2t_genes_chr.bed"
            // The window around each enhancer-class anchor and MECOM: the
            // design flank of the entry, written from the bundle by
            // bin/derive_anchor_windows.py and checked by the panel gate.
            // A panel without this key uses the gene-body rule throughout.
            anchor_windows = "${projectDir}/assets/aWGS_AL_v2_anchor_windows.tsv"
'''),
    ('''                rev52_added_pgx : '83d8a5fd',
''',
     '''                rev52_added_pgx : '83d8a5fd',
                anchor_windows  : '7bdbf15b',
'''),
]

GATE = [
    ('__version__ = "0.3.1"', '__version__ = "0.4.0"'),
    ('''  lesion_gene_unknown         a lesion target is neither a feature of the
                              per-gene BED nor named on the panel
''',
     '''  lesion_gene_unknown         a lesion target is neither a feature of the
                              per-gene BED nor named on the panel

ANCHOR WINDOWS (--anchor-windows)
---------------------------------
The windows file gives, for some anchors, a window around the gene inside
which a breakend fires the anchor. --window-classes names the anchor classes
of which every anchor must have a row; an anchor of another class may have
one.

  anchor_window_unknown       a row names no anchor in scope
  anchor_window_duplicate     an anchor has more than one row
  anchor_window_class         the row's class is not the anchor table's
  anchor_window_missing       an anchor of a window class has no row
  anchor_window_gene          the row's chromosome, start or end is not
                              that of the feature in the per-gene BED
  anchor_window_off_panel     gene and window do not lie inside exactly
                              one merged interval, or the window is not two
                              whole numbers of which one is above zero
'''),
    ('''        --cytobands assets/chm13v2.0_cytobands_allchrs.bed \\\\
        --exceptions''',
     '''        --cytobands assets/chm13v2.0_cytobands_allchrs.bed \\\\
        --anchor-windows assets/aWGS_AL_v2_anchor_windows.tsv \\\\
        --exceptions'''),
    ('''DISEASE_SCOPES = ("AML", "ALL", "ANY")
''',
     '''DISEASE_SCOPES = ("AML", "ALL", "ANY")

# Anchor classes of which every anchor needs a window row, unless
# --window-classes says otherwise. The same default as
# bin/derive_anchor_windows.py --classes.
WINDOW_CLASSES = "enhancer_target,enhancer_hijack"
'''),
    ('''def main() -> int:
''',
     '''def check_anchor_windows(found, merged, genes, anchors, windows, classes):
    """The windows file against the anchor table, the gene model and the
    merged BED. Returns the number of window rows read."""
    klass = {}
    for row in anchors:
        name = (row.get("anchor") or "").strip()
        if name:
            klass.setdefault(name, (row.get("anchor_class") or "").strip())
    feature = {g[3].upper(): g[:3] for g in genes}
    rows = {}
    for row in windows:
        name = (row.get("anchor") or "").strip()
        if not name:
            continue
        if name in rows:
            found.add("anchor_window_duplicate", name,
                      "more than one window row")
            continue
        rows[name] = row
    for name, row in sorted(rows.items()):
        if name not in klass:
            found.add("anchor_window_unknown", name,
                      "has a window but is no anchor in scope")
            continue
        stated = (row.get("anchor_class") or "").strip()
        if stated != klass[name]:
            found.add("anchor_window_class", name,
                      f"the windows file says '{stated}', the anchor table "
                      f"'{klass[name]}'")
        try:
            chrom = (row.get("chrom") or "").strip()
            start, end = int(row["gene_start"]), int(row["gene_end"])
            left = int(row["window_left_bp"])
            right = int(row["window_right_bp"])
        except (KeyError, TypeError, ValueError):
            found.add("anchor_window_off_panel", name,
                      "coordinates or window are not whole numbers")
            continue
        if genes and feature.get(name.upper()) != (chrom, start, end):
            found.add("anchor_window_gene", name,
                      f"the windows file says {chrom}:{start}-{end}, the "
                      f"per-gene BED {feature.get(name.upper())}")
            continue
        if left < 0 or right < 0 or (left == 0 and right == 0):
            found.add("anchor_window_off_panel", name,
                      f"window of {left} and {right} bp")
            continue
        holders = [m for m in merged if m[0] == chrom
                   and m[1] <= start - left and end + right <= m[2]]
        if len(holders) != 1:
            found.add("anchor_window_off_panel", name,
                      f"{chrom}:{start - left}-{end + right} (gene with its "
                      f"window) lies inside {len(holders)} merged "
                      f"interval(s), not exactly one")
    for name in sorted(klass):
        if klass[name] in classes and name not in rows:
            found.add("anchor_window_missing", name,
                      f"anchor of class '{klass[name]}' without a window "
                      f"row")
    return len(rows)


def main() -> int:
'''),
    ('''    ap.add_argument("--exceptions", type=Path,
''',
     '''    ap.add_argument("--anchor-windows", type=Path,
                    help="Per-anchor windows file; checked against the "
                         "anchor table, the gene model and the merged BED.")
    ap.add_argument("--window-classes", default=WINDOW_CLASSES,
                    help="Anchor classes of which every anchor needs a "
                         "window row, comma separated (default: "
                         "%(default)s).")
    ap.add_argument("--exceptions", type=Path,
'''),
    ('''    found.close()
''',
     '''    if args.anchor_windows is not None:
        for path in (args.anchor_windows, args.anchors):
            if path is None or not Path(path).exists():
                sys.stderr.write(f"ERROR: --anchor-windows needs the "
                                 f"windows file and --anchors; not found: "
                                 f"{path}\\n")
                return 1
        n_win = check_anchor_windows(
            found, merged, genes, scoped(read_table(args.anchors), scope),
            read_table(args.anchor_windows),
            {c for c in args.window_classes.split(",") if c})
        print(f"  anchor windows: {n_win} rows checked")

    found.close()
'''),
]

SUBWORKFLOW = [
    ('''                      block.targets        ? file(block.targets,        checkIfExists: true) : no_file)
''',
     '''                      block.targets        ? file(block.targets,        checkIfExists: true) : no_file,
                      block.anchor_windows ? file(block.anchor_windows, checkIfExists: true) : no_file)
'''),
]

MODULE = [
    ('''path(targets, stageAs: 'targets/*')
''',
     '''path(targets, stageAs: 'targets/*'), path(windows, stageAs: 'anchor_windows/*')
'''),
    (''' * The cytoband BED places each dictionary partner on a chromosome arm, so
 * that the name of every row can be checked against where its partners lie.
''',
     ''' * The cytoband BED places each dictionary partner on a chromosome arm, so
 * that the name of every row can be checked against where its partners lie.
 *
 * The anchor windows file is the panel block's anchor_windows; a panel
 * without that key sends the placeholder and the check is not made.
'''),
    ('''    // placeholder inside its folder; compare the last path element.
    def gene_arg ''',
     '''    // placeholder inside its folder; compare the last path element.
    def window_arg  = windows.toString().tokenize('/').last()         != 'NO_FILE' ? "--anchor-windows ${windows}"          : ''
    def gene_arg '''),
    ('''    stub:
    def gene_arg ''',
     '''    stub:
    def window_arg  = windows.toString().tokenize('/').last()         != 'NO_FILE' ? "--anchor-windows ${windows}"          : ''
    def gene_arg '''),
    ('''        --cytobands ${cytobands} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    cat <<-END_VERSIONS''',
     '''        --cytobands ${cytobands} ${window_arg} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    cat <<-END_VERSIONS'''),
    ('''        --cytobands ${cytobands} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    echo ''',
     '''        --cytobands ${cytobands} ${window_arg} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    echo '''),
]

TESTS = [
    (''' 31. chromosomes of a name out of ISCN order         dictionary_name_order,
                                                     with and without
                                                     --cytobands
''',
     ''' 31. chromosomes of a name out of ISCN order         dictionary_name_order,
                                                     with and without
                                                     --cytobands
Anchor windows (--anchor-windows)
 32. every anchor of the class has a fitting window  no finding, rows counted
 33. a window that leaves the merged interval        anchor_window_off_panel
 34. an anchor of the class without a row            anchor_window_missing
 35. a row for something that is no anchor           anchor_window_unknown
 36. gene coordinates not those of the gene BED      anchor_window_gene
 37. class not that of the anchor table              anchor_window_class
 38. a row for an anchor of another class            no finding
'''),
    ('''    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")
''',
     '''    print("Anchor windows")
    win_header = ["anchor", "anchor_class", "chrom", "gene_start", "gene_end",
                  "window_left_bp", "window_right_bp"]
    good = [{"anchor": "GENEA", "anchor_class": "x", "chrom": "chr1",
             "gene_start": 2000, "gene_end": 4000,
             "window_left_bp": 1000, "window_right_bp": 1000},
            {"anchor": "LOC_locus", "anchor_class": "x", "chrom": "chr2",
             "gene_start": 2000, "gene_end": 8000,
             "window_left_bp": 1000, "window_right_bp": 500}]

    def windows(tag, rows, wanted, classes="x", counted=None):
        f = Fixture(root, tag)
        write_table(f.dir / "windows.tsv", win_header, rows,
                    comment="# made up\\n")
        p, out = f.run("--anchor-windows", str(f.dir / "windows.tsv"),
                       "--window-classes", classes)
        got = findings(out)
        ok = got == sorted(wanted) and p.returncode == (1 if wanted else 0)
        if counted is not None:
            ok = ok and f"anchor windows: {counted} rows checked" in p.stdout
        check(f"{tag}: {', '.join(c for c, _ in wanted) or 'no finding'}",
              ok, f"exit {p.returncode}; got {got}; {p.stdout[-200:]}")

    windows("windows_fit", good, [], counted=2)
    windows("windows_too_wide",
            [dict(good[0], window_left_bp=1001), good[1]],
            [("anchor_window_off_panel", "GENEA")])
    windows("windows_row_missing", good[:1],
            [("anchor_window_missing", "LOC_locus")])
    windows("windows_no_anchor", good + [dict(good[0], anchor="NOPE")],
            [("anchor_window_unknown", "NOPE")])
    windows("windows_gene_moved", [dict(good[0], gene_start=2001), good[1]],
            [("anchor_window_gene", "GENEA")])
    windows("windows_class", [dict(good[0], anchor_class="y"), good[1]],
            [("anchor_window_class", "GENEA")])
    windows("windows_other_class", good[:1], [], classes="y", counted=1)

    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")
'''),
]

EDITS = {
    "conf/panels.config": PANELS_CONFIG,
    "bin/check_panel_consistency.py": GATE,
    "subworkflows/local/panel_gate.nf": SUBWORKFLOW,
    "modules/local/panel_consistency.nf": MODULE,
    "tests/test_panel_consistency.py": TESTS,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "anchor_windows_asset_v1", ".anchorwin.bak",
                          EDITS))
