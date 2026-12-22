#!/usr/bin/env python3
"""
apply_anchor_window_rule.py

Switch the per-anchor window on: on aWGS_AL_v2 a breakend inside the design
flank of an enhancer-class anchor, or of MECOM, fires that anchor.

Why
---
An anchor fired only for a breakend inside the gene body. TLX3, TLX1, LMO2,
TAL1, MEF2C and MYC are switched on by an enhancer brought next to them,
the immunoglobulin and T-cell receptor loci lend theirs, and MECOM breaks
outside the EVI1 span; with an unnamed partner such a junction was not
reported. The windows are those of assets/aWGS_AL_v2_anchor_windows.tsv,
derived from the bundle and gated. The rule lands after the derived
exclusion list and the support floor, which every window junction is
subject to (it is "anchor only" unless the dictionary names it).

The rule
--------
For an anchor with a window row:
  * a breakend inside the window and outside the gene body fires the
    anchor (anchor_rule "window", anchor_dist the distance to the gene);
  * unless the other breakend lies in the same window, gene body
    included: a junction with both ends at one locus has no partner. This
    also holds for a breakend inside the gene body whose mate lies in the
    window, which fired the anchor until now.
Every other anchor keeps the gene-body rule (anchor_rule "gene body").
Without a windows file, as on the legacy panels, nothing changes and the
two new columns read "gene body" and 0 where an anchor fires.

Change
------
  bin/annotate_al_fusions.py  (0.8.0 -> 0.9.0)
      --anchor-windows now drives the anchor rule as well as the floor
      exemption. New columns anchor_rule and anchor_dist, one value per
      anchor of the row, in the order of the column "anchor".
  bin/igv_snapshots.py
      The two columns are shown beside each junction.
  tests/test_fusion_labels.py
      test_anchor_windows: every window row inside and just outside, both
      ends in one window, the legacy panel, and MECOM 100 kb upstream of
      the EVI1 promoter with the mate 1.7 Mb from MYC.

No workflow file changes: the windows file has reached the annotator since
the support floor was added.

Usage
-----
    python3 tools/patches/apply_anchor_window_rule.py --check
    python3 tools/patches/apply_anchor_window_rule.py
    python3 tools/patches/apply_anchor_window_rule.py --revert

Backup: <file>.winrule.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

ANNOTATOR = [
    ('__version__ = "0.8.0"', '__version__ = "0.9.0"'),
    ('''    """[(tokens, anchor, chrom, window_start, window_end)] from the panel's
    anchor windows file (bin/derive_anchor_windows.py)."""
''',
     '''    """[(tokens, anchor, chrom, window_start, window_end, gene_start,
    gene_end)] from the panel's anchor windows file
    (bin/derive_anchor_windows.py)."""
'''),
    ('''            out.append((norm_tokens(row["anchor"]), row["anchor"],
                        row["chrom"], start - int(row["window_left_bp"]),
                        end + int(row["window_right_bp"])))
    return out
''',
     '''            out.append((norm_tokens(row["anchor"]), row["anchor"],
                        row["chrom"], start - int(row["window_left_bp"]),
                        end + int(row["window_right_bp"]), start, end))
    return out


def windows_at(windows, chrom, pos):
    """The window rows whose window, gene body included, holds this
    breakend."""
    if chrom is None or pos is None:
        return []
    return [w for w in windows or () if w[2] == chrom and w[3] <= pos <= w[4]]


def window_anchor_hits(anchors, windows, hits, ends):
    """Apply the per-anchor window to the gene-body hits of one junction.

    Returns (hits, rules, dists), aligned. A window anchor with both
    breakends in its window is dropped, however it fired. A breakend in a
    window and outside the gene body adds the anchor."""
    at = [windows_at(windows, chrom, pos) for chrom, pos in ends]
    both = {w[1] for w in at[0]} & {w[1] for w in at[1]}
    both_tok = set()
    for w in at[0]:
        if w[1] in both:
            both_tok |= w[0]
    kept = [h for h in hits if not (norm_tokens(h["anchor"]) & both_tok)]
    rules = ["gene body"] * len(kept)
    dists = ["0"] * len(kept)
    seen = {h["anchor"] for h in kept}
    for (chrom, pos), side in zip(ends, at):
        for tok, name, _c, _ws, _we, g_start, g_end in side:
            if name in both:
                continue
            dist = max(g_start - pos, pos - g_end, 0)
            if dist == 0:
                continue
            row = next((anchors[t] for t in sorted(tok) if t in anchors), None)
            if row is None or row["anchor"] in seen:
                continue
            seen.add(row["anchor"])
            kept.append(row)
            rules.append("window")
            dists.append(str(dist))
    return kept, rules, dists
'''),
    ('''    for tok, _anchor, w_chrom, w_start, w_end in windows or ():
''',
     '''    for tok, _anchor, w_chrom, w_start, w_end, _gs, _ge in windows or ():
'''),
    ('''        hits = anchor_hits(anchors, anchor_a, anchor_b)
''',
     '''        hits = anchor_hits(anchors, anchor_a, anchor_b)

        # The per-anchor window (aWGS_AL_v2): for an enhancer-class anchor
        # and MECOM, a breakend in the entry's design flank fires the
        # anchor, unless both breakends lie in that one window. Every
        # other anchor keeps the gene-body rule above.
        anchor_rules = ["gene body"] * len(hits)
        anchor_dists = ["0"] * len(hits)
        if windows:
            hits, anchor_rules, anchor_dists = window_anchor_hits(
                anchors, windows, hits,
                ((r.chrom, r.pos), (r.mate_chrom, r.mate_pos)))
'''),
    ('''            "anchor_class":    ",".join(h["anchor_class"] for h in hits),
''',
     '''            "anchor_class":    ",".join(h["anchor_class"] for h in hits),
            "anchor_rule":     ",".join(anchor_rules),
            "anchor_dist":     ",".join(anchor_dists),
'''),
    ('''    "anchor", "anchor_class", "reportable", "floor", "floor_basis",
''',
     '''    "anchor", "anchor_class", "anchor_rule", "anchor_dist",
    "reportable", "floor", "floor_basis",
'''),
    ('''                    help="The panel's anchor windows. A named junction with "
                         "a breakend in the window of its named gene is "
                         "exempt from the floor.")
''',
     '''                    help="The panel's anchor windows. A breakend inside "
                         "an anchor's window fires that anchor, unless both "
                         "breakends lie in it; and a named junction with a "
                         "breakend in the window of its named gene is "
                         "exempt from the floor. Without it every anchor "
                         "follows the gene-body rule.")
'''),
]

IGV = [
    ('''    "support_molecules",  # distinct molecules at the junction, from the BAM
''',
     '''    "anchor_rule",     # gene body or window, per anchor of the row
    "anchor_dist",     # distance of the breakend from the anchor gene
    "support_molecules",  # distinct molecules at the junction, from the BAM
'''),
]

REPLAY = [
    ('''    "floor", "floor_basis", "junction_callers", "evidence",
]
''',
     '''    "floor", "floor_basis", "junction_callers", "evidence",
    "anchor_rule", "anchor_dist",
]
'''),
]

TESTS = [
    ('''def test_mecom_partner_rows(ann):
''',
     '''def test_anchor_windows(ann):
    print("per-anchor windows")
    import csv as _csv
    p = Panel(ann, scope_arg(ann, "ANY"))
    windows = ann.load_anchor_windows(ASSETS / "aWGS_AL_v2_anchor_windows.tsv")
    with open(ASSETS / "aWGS_AL_v2_anchor_windows.tsv") as fh:
        table = list(_csv.DictReader((l for l in fh if not l.startswith("#")),
                                     delimiter="\\t"))
    off = ("chr4", 120000000)
    if ann.region_for(*off, p.panel) is not None:
        raise SystemExit("test setup: chr4:120,000,000 is on the panel now")

    def run(a, b, use_windows=True, panel=p):
        rec = ann.SvRecord(chrom=a[0], pos=a[1], sv_id="synthetic",
                           sv_type="TRA", mate_chrom=b[0], mate_pos=b[1],
                           filt="PASS", info={}, callers=["Severus"],
                           support="9")
        rows = ann.annotate([rec], panel.panel, panel.dic, panel.anchors,
                            "synthetic", panel.cyto, panel.name,
                            gene_model=panel.model,
                            windows=windows if use_windows else None)
        return rows[0] if rows else None

    def fires(row, anchor):
        """(rule, dist) with which `anchor` fired on this row, or None."""
        if row is None or not row["anchor"]:
            return None
        names = row["anchor"].split(",")
        if anchor not in names:
            return None
        i = names.index(anchor)
        return row["anchor_rule"].split(",")[i], row["anchor_dist"].split(",")[i]

    check("setup: 14 window rows", len(table) == 14, str(len(table)))
    for w in table:
        name, chrom = w["anchor"], w["chrom"]
        start, end = int(w["gene_start"]), int(w["gene_end"])
        left, right = int(w["window_left_bp"]), int(w["window_right_bp"])
        if right >= left:
            side, inside = right, (chrom, end + right - 1000)
            outside = (chrom, end + right + 1000)
        else:
            side, inside = left, (chrom, start - left + 1000)
            outside = (chrom, start - left - 1000)
        row = run(inside, off)
        check(f"{name}: a breakend {side - 1000} bp from the gene, inside "
              f"the window, fires the anchor and is reportable",
              fires(row, name) == ("window", str(side - 1000))
              and row["reportable"] == "yes",
              f"row={None if row is None else (row['anchor'], row['anchor_rule'], row['anchor_dist'], row['reportable'])}")
        row = run(outside, off)
        check(f"{name}: a breakend {side + 1000} bp from the gene, just "
              f"outside the window, does not fire it",
              fires(row, name) is None,
              f"row={None if row is None else (row['anchor'], row['anchor_rule'])}")
        row = run((chrom, (start + end) // 2), off)
        check(f"{name}: a breakend in the gene body fires it by the "
              f"gene-body rule",
              fires(row, name) == ("gene body", "0"),
              f"row={None if row is None else (row['anchor'], row['anchor_rule'])}")
        row = run(inside, (chrom, (start + end) // 2))
        check(f"{name}: both breakends in the one window, no anchor",
              fires(row, name) is None,
              f"row={None if row is None else (row['anchor'], row['anchor_rule'])}")

    tlx3 = p.genes["TLX3"]
    near_tlx3 = (tlx3.chrom, tlx3.end + 30000)
    row = run(near_tlx3, off, use_windows=False)
    check("without a windows file: 30 kb outside TLX3 fires nothing",
          fires(row, "TLX3") is None and row["reportable"] == "no"
          and row["anchor_rule"] == "", str(row["anchor"]))
    legacy = Panel(ann, scope_arg(ann, "ALL"), bed="ALL_panel_t2t_chr.bed",
                   genes="ALL_gene_model_t2t.bed", name="ALL")
    row = run(near_tlx3, off, use_windows=False, panel=legacy)
    # On the legacy panel the interval around TLX3 is a named region, not
    # a gene of its model, and has always fired its anchors anywhere
    # inside it. That is unchanged; only the wording of the rule is new.
    check("the legacy ALL panel, which has no windows: what fired before "
          "still fires, by the 'gene body' rule, never by a window",
          row is not None and row["anchor"] != ""
          and set(row["anchor_rule"].split(",")) == {"gene body"},
          str(None if row is None else (row["anchor"], row["anchor_rule"])))
    row = run(legacy.inside("MYC"), off, use_windows=False, panel=legacy)
    check("the legacy ALL panel: a gene-body anchor reads 'gene body', 0",
          fires(row, "MYC") == ("gene body", "0"), str(row["anchor_rule"]))

    kmt2a = p.outside("KMT2A", 20000)
    row = run(kmt2a, off)
    check("an anchor without a window row keeps the gene-body rule: 20 kb "
          "outside KMT2A fires nothing",
          fires(row, "KMT2A") is None, str(row["anchor"]))

    mecom = p.genes["MECOM"]
    myc = p.genes["MYC"]
    row = run((mecom.chrom, mecom.end + 100000),
              (myc.chrom, myc.end + 1700000))
    check("MECOM 100 kb upstream of the EVI1 promoter with the mate 1.7 Mb "
          "from MYC: reported, named t(3;8)(q26.2;q24), MECOM fires by its "
          "window",
          row["known_pair"] == "t(3;8)(q26.2;q24)" and row["reportable"] == "yes"
          and fires(row, "MECOM") == ("window", "100000"),
          f"{row['known_pair']} | {row['anchor']} | {row['anchor_rule']} | "
          f"{row['anchor_dist']}")


def test_mecom_partner_rows(ann):
'''),
    ('''    test_mecom_partner_rows(ann)
''',
     '''    test_mecom_partner_rows(ann)
    test_anchor_windows(ann)
'''),
]

EDITS = {
    "bin/annotate_al_fusions.py": ANNOTATOR,
    "bin/igv_snapshots.py": IGV,
    "tests/regression/replay_annotations.py": REPLAY,
    "tests/test_fusion_labels.py": TESTS,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "anchor_window_rule_v1", ".winrule.bak",
                          EDITS))
