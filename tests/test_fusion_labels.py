#!/usr/bin/env python3
"""
test_fusion_labels.py

Regression test for how the fusion annotator reads panel labels on
aWGS_AL_v2, where merged intervals are named with commas.

Every junction here is synthetic. Positions are derived at run time from the
per-gene BED (gene start, gene end, an offset), never from a patient, so the
test holds no patient data and follows the panel if coordinates move.

What it pins down
-----------------
1. A dictionary pair is named when one breakend is in the flank of a merged
   interval. The case that prompted the test: a P2RY8 breakend joined to a
   point 3.5 kb outside CRLF2, which on aWGS_AL_v2 is labelled
   'CRLF2,P2RY8,CSF2RA'. Before bin/apply_comma_labels.py this got no name.
2. Reading the comma does not loosen the anchor rule: an anchor gene inside
   a merged interval does not fire for a breakend in that interval's flank.
3. The span guard still demotes a small event inside one merged interval.
4. The label tokeniser itself, including the legacy forms.
5. On the legacy ALL panel, where the interval is labelled 'TLX3/NPM1', a
   junction between the BCL11B flank and the TLX3 flank still takes the
   name of the BCL11B, TLX3 row. A second row for the same junction,
   BCL11B with TLX3_enhancer, was removed on 21 Dec 2026; this check is
   the evidence that nothing depended on it.

Run
---
    python3 tests/test_fusion_labels.py
    python3 tests/test_fusion_labels.py --annotator /path/to/another/copy.py

Exit status 0 when every check passes, 1 otherwise. Pointing --annotator at
the copy from before the patch makes group 1 fail, which is the evidence
that the test detects the fault.
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ASSETS = REPO / "assets"

FAILURES = []
PASSES = 0


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}" + (f"\n        {detail}" if detail else ""))


def load_annotator(path: Path):
    path = path.resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("annotator_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["annotator_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


class Panel:
    """aWGS_AL_v2 as the annotator sees it, with helpers to place breakends."""

    def __init__(self, ann, scope, bed="aWGS_AL_v2_t2t_chr.bed",
                 genes="aWGS_AL_v2_t2t_genes_chr.bed", name="AL_v2"):
        self.ann = ann
        self.name = name
        self.panel = ann.load_panel(ASSETS / bed)
        self.model = ann.load_gene_model(ASSETS / genes)
        self.cyto = ann.load_cytobands(ASSETS / "chm13v2.0_cytobands_allchrs.bed")
        self.dic = ann.load_dictionary(ASSETS / "al_fusion_dictionary.tsv", scope)
        self.anchors = ann.load_anchors(ASSETS / "al_fusion_anchors.tsv", scope)
        self.genes = {r.name: r for r in self.model}

    def inside(self, gene):
        g = self.genes[gene]
        return g.chrom, (g.start + g.end) // 2

    def outside(self, gene, offset, towards=None):
        """A point `offset` bp beyond one end of `gene`. With `towards`, the
        end facing that gene is used. The point must lie in no gene body and
        inside a panel interval, or the test setup is wrong and says so."""
        g = self.genes[gene]
        if towards is not None:
            t = self.genes[towards]
            ends = [g.end + offset] if t.start >= g.end else [g.start - offset]
        else:
            ends = [g.end + offset, g.start - offset]
        for pos in ends:
            if (self.ann.gene_for(g.chrom, pos, self.model) is None
                    and self.ann.region_for(g.chrom, pos, self.panel) is not None):
                return g.chrom, pos
        raise SystemExit(
            f"test setup: no flank point {offset} bp outside {gene} that is on "
            f"the panel and in no gene body; the panel has changed, revise the "
            f"offset")

    def label(self, chrom, pos):
        region = self.ann.region_for(chrom, pos, self.panel)
        return self.ann.characterize_side(chrom, pos, region, self.cyto, self.model)[0]

    def annotate(self, sv_type, a, b, support="9"):
        rec = self.ann.SvRecord(chrom=a[0], pos=a[1], sv_id="synthetic", sv_type=sv_type,
                                mate_chrom=b[0], mate_pos=b[1], filt="PASS", info={},
                                callers=["Severus"], support=support)
        rows = self.ann.annotate([rec], self.panel, self.dic, self.anchors,
                                 "synthetic", self.cyto, self.name,
                                 gene_model=self.model)
        if len(rows) != 1:
            raise SystemExit(f"test setup: expected one annotated row, got {len(rows)}")
        return rows[0]


def test_tokeniser():
    print("label tokeniser (bin/panel_labels.py)")
    sys.path.insert(0, str(REPO / "bin"))
    import panel_labels as pl
    check("comma-joined label splits into its genes",
          pl.norm_tokens("CRLF2,P2RY8,CSF2RA") == {"CRLF2", "P2RY8", "CSF2RA"})
    check("legacy slash label unchanged",
          pl.norm_tokens("TAL1/STIL") == {"TAL1", "STIL"})
    check("legacy underscore label unchanged",
          pl.norm_tokens("PAR1_CRLF2_P2RY8") == {"PAR1", "CRLF2", "P2RY8"})
    check("region suffix dropped", pl.norm_tokens("IGH_locus") == {"IGH"})
    check("suffix dropped inside a comma label",
          pl.norm_tokens("TRB_LOCUS,PRSS1,PRSS2") == {"TRB", "PRSS1", "PRSS2"})
    check("hyphenated symbols stay whole and distinct",
          pl.norm_tokens("NKX2-1") == {"NKX2-1"}
          and not (pl.norm_tokens("NKX2-1") & pl.norm_tokens("NKX2-5")))
    check("split_compound keeps constituent names exact",
          pl.split_compound("TRB_LOCUS,PRSS1,PRSS2") == ["TRB_LOCUS", "PRSS1", "PRSS2"])
    check("split_compound leaves a slash label whole",
          pl.split_compound("TLX3/NPM1") == ["TLX3/NPM1"])
    check("is_compound", pl.is_compound("TLX3,NPM1") and not pl.is_compound("MYC"))


def scope_arg(ann, wanted):
    """Before --disease-scope exists the loaders filter on a panel name, and
    only 'AML' or 'ALL' mean anything; afterwards 'ANY' keeps every row."""
    params = list(inspect.signature(ann.load_dictionary).parameters)
    return "ANY" if any("scope" in p for p in params[1:]) else wanted


def test_named_pairs(ann):
    print("dictionary pairs with one breakend in the flank of a merged interval")
    p = Panel(ann, scope_arg(ann, "ALL"))

    a, b = p.inside("P2RY8"), p.outside("CRLF2", 3500, towards="P2RY8")
    check("setup: the CRLF2-side breakend takes a comma-joined label",
          "," in p.label(*b), f"label is {p.label(*b)!r}")
    row = p.annotate("DEL", a, b)
    check("P2RY8 with 3.5 kb outside CRLF2 is named",
          row["known_pair"] != "" and row["match_quality"] == "full",
          f"labels {row['gene_a']} x {row['gene_b']}; known_pair={row['known_pair']!r} "
          f"match_quality={row['match_quality']!r}")
    check("... as a defining entity and reportable",
          row["tier"] == "defining" and row["reportable"] == "yes",
          f"tier={row['tier']!r} reportable={row['reportable']!r}")
    check("... with the distance to the nearest constituent gene reported",
          row["gene_b_dist"] == "3500", f"gene_b_dist={row['gene_b_dist']!r}")

    for what, a, b in [
        ("STIL with 5 kb outside TAL1",
         p.inside("STIL"), p.outside("TAL1", 5000, towards="STIL")),
        ("EBF1 with 10 kb outside PDGFRB",
         p.inside("EBF1"), p.outside("PDGFRB", 10000)),
        ("BCL11B enhancer (1 Mb from the gene) with 30 kb outside TLX3",
         p.outside("BCL11B", 1_000_000), p.outside("TLX3", 30000)),
        ("NABP1 with RARA", p.inside("NABP1"), p.inside("RARA")),
        ("IKZF2 with NOTCH1", p.inside("IKZF2"), p.inside("NOTCH1")),
    ]:
        row = p.annotate("DEL" if a[0] == b[0] else "TRA", a, b)
        check(f"{what} is named and reportable",
              row["known_pair"] != "" and row["reportable"] == "yes",
              f"labels {row['gene_a']} x {row['gene_b']}; known_pair={row['known_pair']!r} "
              f"reportable={row['reportable']!r}")


def test_legacy_all_panel(ann):
    print("the legacy ALL panel: BCL11B with TLX3, one row since 21 Dec 2026")
    params = list(inspect.signature(ann.load_dictionary).parameters)
    if not any("scope" in p for p in params[1:]):
        print("  skipped: this annotator has no disease scope")
        return
    p = Panel(ann, "ALL", bed="ALL_panel_t2t_chr.bed",
              genes="ALL_gene_model_t2t.bed", name="ALL")
    names = {(e.row.get("partner_a"), e.row.get("partner_b")): e.row.get("name")
             for e in p.dic}
    want = names.get(("BCL11B", "TLX3"))
    check("setup: the dictionary has one BCL11B, TLX3 row and no "
          "TLX3_enhancer row",
          bool(want) and ("BCL11B", "TLX3_enhancer") not in names, f"{want!r}")
    b = p.genes["BCL11B"]
    for what, a, c in [
        ("400 kb beyond BCL11B with 30 kb outside TLX3",
         (b.chrom, b.end + 400_000), p.outside("TLX3", 30000)),
        ("400 kb before BCL11B with 30 kb outside TLX3",
         (b.chrom, b.start - 400_000), p.outside("TLX3", 30000)),
        ("inside BCL11B with inside TLX3",
         p.inside("BCL11B"), p.inside("TLX3")),
    ]:
        check(f"setup: {what}: both ends are on the legacy panel",
              ann.region_for(*a, p.panel) is not None
              and ann.region_for(*c, p.panel) is not None)
        row = p.annotate("TRA", a, c)
        check(f"{what} takes the row's name, defining and reportable",
              row["known_pair"] == want and row["tier"] == "defining"
              and row["match_quality"] == "full" and row["reportable"] == "yes",
              f"labels {row['gene_a']} x {row['gene_b']}; "
              f"known_pair={row['known_pair']!r} tier={row['tier']!r} "
              f"reportable={row['reportable']!r}")


def test_anchor_rule(ann):
    print("anchor rule is not loosened by reading the comma")
    p = Panel(ann, scope_arg(ann, "ALL"))
    off_panel = ("chr5", 60_000_000)
    check("setup: the partner position is off the panel",
          ann.region_for(*off_panel, p.panel) is None)

    # KMT2A, PAX5 and ETV6 are anchors for the ALL scope and each sits in a
    # comma-labelled merged interval.
    for gene, offset in (("KMT2A", 20000), ("PAX5", 40000), ("ETV6", 300000)):
        b = p.outside(gene, offset)
        check(f"setup: {offset} bp outside {gene} takes a comma-joined label",
              "," in p.label(*b), f"label is {p.label(*b)!r}")
        row = p.annotate("TRA", off_panel, b, support="2")
        check(f"off-panel partner with {offset} bp outside {gene}: no anchor",
              row["anchor"] == "" and row["reportable"] == "no",
              f"anchor={row['anchor']!r} reportable={row['reportable']!r}")
        row = p.annotate("TRA", off_panel, p.inside(gene), support="2")
        check(f"off-panel partner with a breakend inside {gene}: anchor fires",
              gene in row["anchor"].split(",") and row["reportable"] == "yes",
              f"anchor={row['anchor']!r} reportable={row['reportable']!r}")

    # KAT6A and NPM1: anchors since the marks of 21 Dec 2026. NPM1 shares a
    # merged interval with TLX3, so its flank must not fire the anchor.
    for gene in ("KAT6A", "NPM1"):
        row = p.annotate("TRA", off_panel, p.inside(gene), support="2")
        check(f"off-panel partner with a breakend inside {gene}: anchor fires",
              gene in row["anchor"].split(",") and row["reportable"] == "yes",
              f"anchor={row['anchor']!r} reportable={row['reportable']!r}")
    row = p.annotate("TRA", off_panel, p.outside("NPM1", 20000), support="2")
    check("off-panel partner with 20 kb outside NPM1: no anchor",
          row["anchor"] == "" and row["reportable"] == "no",
          f"anchor={row['anchor']!r} reportable={row['reportable']!r}")


def test_span_guard(ann):
    print("span guard inside one merged interval")
    p = Panel(ann, scope_arg(ann, "ALL"))
    b = p.outside("CRLF2", 3500, towards="P2RY8")
    a = (b[0], b[1] + 20000 if p.ann.gene_for(b[0], b[1] + 20000, p.model) is None
         else b[1] - 20000)
    row = p.annotate("DEL", a, b, support="2")
    check("a 20 kb deletion inside the PAR1 interval is not named",
          row["known_pair"] == "" and row["reportable"] == "no",
          f"labels {row['gene_a']} x {row['gene_b']}; known_pair={row['known_pair']!r} "
          f"match_quality={row['match_quality']!r} reportable={row['reportable']!r}")

    # The 4q12 deletion is named only when it runs from FIP1L1 to PDGFRA.
    row = p.annotate("DEL", p.inside("FIP1L1"), p.inside("PDGFRA"))
    check("a deletion from FIP1L1 to PDGFRA is named and reportable",
          row["known_pair"] != "" and row["match_quality"] == "full"
          and row["reportable"] == "yes",
          f"known_pair={row['known_pair']!r} match_quality={row['match_quality']!r} "
          f"reportable={row['reportable']!r}")
    b = p.outside("PDGFRA", 30000)
    row = p.annotate("DEL", (b[0], b[1] - 2000), b, support="2")
    check("a 2 kb deletion in the flank of PDGFRA takes no name",
          row["known_pair"] == "" and row["reportable"] == "no",
          f"labels {row['gene_a']} x {row['gene_b']}; known_pair={row['known_pair']!r} "
          f"match_quality={row['match_quality']!r} reportable={row['reportable']!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--annotator", type=Path,
                    default=REPO / "bin" / "annotate_al_fusions.py")
    args = ap.parse_args()

    test_tokeniser()
    ann = load_annotator(args.annotator)
    print(f"annotator under test: {args.annotator} "
          f"(version {getattr(ann, '__version__', '?')})")
    test_named_pairs(ann)
    test_anchor_rule(ann)
    test_span_guard(ann)
    test_legacy_all_panel(ann)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  failed: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
