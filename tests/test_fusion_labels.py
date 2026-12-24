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
   interval. The situation tested: a P2RY8 breakend joined to a
   point 3.5 kb outside CRLF2, which on aWGS_AL_v2 is labelled
   'CRLF2,P2RY8,CSF2RA'. Before tools/patches/apply_comma_labels.py this got no name.
2. Reading the comma does not loosen the anchor rule: an anchor gene inside
   a merged interval does not fire for a breakend in that interval's flank.
3. The span guard still demotes a small event inside one merged interval.
4. The label tokeniser itself, including the legacy forms.
5. On the legacy ALL panel, where the interval is labelled 'TLX3/NPM1', a
   junction between the BCL11B flank and the TLX3 flank still takes the
   name of the BCL11B, TLX3 row. A second row for the same junction,
   BCL11B with TLX3_enhancer, was removed on 21 Dec 2026; this check is
   the evidence that nothing depended on it.
6. The type of the call against the type the name states. A deletion
   call between PAX5 and ZCCHC7, a pair named as an inversion, keeps
   the pair and loses the karyotype, entity and tier; the inversion
   call keeps them. A name that states no type, which includes every
   name in words, is never contradicted.
7. A name given through partner_b_band carries the flag "partner matched
   by band, not by gene" in the column match_flag, beside the name.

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

    def annotate(self, sv_type, a, b, support="9", strands=None):
        rec = self.ann.SvRecord(chrom=a[0], pos=a[1], sv_id="synthetic", sv_type=sv_type,
                                mate_chrom=b[0], mate_pos=b[1], filt="PASS",
                                info={"STRANDS": strands} if strands else {},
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


def test_call_type(ann):
    print("the type of the call against the type the name states")
    kinds = getattr(ann, "name_call_kinds", None)
    check("the annotator reads the type a name states",
          kinds is not None, "this annotator has no name_call_kinds")
    if kinds is None:
        return
    f = frozenset
    for name, want in [
        ("t(9;22)(q34.1;q11.2)", f({"INTER"})),
        ("t(X;14)/t(Y;14)(p22;q32)", f({"INTER"})),
        ("dic(9;12)(p13;p13)", f({"INTER"})),
        ("inv(9)(p13.2p13.2)", f({"INV"})),
        ("del(1)(p33p33)", f({"DEL"})),
        ("dup(22)(q12.3q12.3)", f({"DUP"})),
        ("inv(16)(p13.1q22)/t(16;16)", f({"INV", "DEL", "DUP"})),
        ("PAR1 deletion", None),
        ("der(17)", None),
        ("episomal amplification", None),
        ("intrachromosomal 5q rearrangement", None),
        ("", None),
    ]:
        got = kinds(name)
        check(f"{name or '(empty)'!r} states "
              f"{', '.join(sorted(want)) if want else 'no type'}",
              got == want, f"got {got!r}")

    p = Panel(ann, scope_arg(ann, "ALL"))
    row_of = {(e.row["partner_a"], e.row["partner_b"]): e.row for e in p.dic}
    untyped = [r["name"] for r in row_of.values() if kinds(r["name"]) is None]
    print(f"  {len(row_of) - len(untyped)} of {len(row_of)} dictionary names "
          f"state a type; the others: {', '.join(sorted(set(untyped)))}")

    def case(what, sv_type, a, b, pair, named, strands=None):
        """named=True: the row's own name and tier. False: the name kept,
        tier 'review' and the note."""
        dic_row = row_of[pair]
        row = p.annotate(sv_type, a, b, strands=strands)
        if named:
            check(f"{what}: named {dic_row['name']}, tier {dic_row['tier']}",
                  row["known_pair"] == dic_row["name"]
                  and row["tier"] == dic_row["tier"]
                  and row["match_quality"] == "full"
                  and row["reportable"] == "yes",
                  f"known_pair={row['known_pair']!r} tier={row['tier']!r} "
                  f"match_quality={row['match_quality']!r}")
        else:
            check(f"{what}: the name is kept, the tier is 'review'",
                  row["known_pair"] == dic_row["name"]
                  and row["tier"] == "review"
                  and row["match_quality"] == "type_mismatch",
                  f"known_pair={row['known_pair']!r} tier={row['tier']!r} "
                  f"match_quality={row['match_quality']!r}")
            check("... the note and the flag say the call type differs, and "
                  "the junction is still listed as reportable",
                  row["dict_notes"].startswith(
                      "call type differs from the named rearrangement")
                  and row["match_flag"].startswith("call type differs")
                  and row["reportable"] == "yes",
                  f"dict_notes={row['dict_notes']!r} "
                  f"reportable={row['reportable']!r}")
        return row

    pax5, zcc = p.inside("PAX5"), p.inside("ZCCHC7")
    check("setup: PAX5 and ZCCHC7 are named as an inversion, further apart "
          "than the row's span guard",
          row_of[("PAX5", "ZCCHC7")]["name"].startswith("inv(")
          and abs(pax5[1] - zcc[1])
          > int(row_of[("PAX5", "ZCCHC7")]["min_span_bp"]))
    case("a deletion call between PAX5 and ZCCHC7", "DEL", pax5, zcc,
         ("PAX5", "ZCCHC7"), named=False)
    case("an inversion call between PAX5 and ZCCHC7", "INV", pax5, zcc,
         ("PAX5", "ZCCHC7"), named=True)
    case("a duplication call between PAX5 and ZCCHC7", "DUP", pax5, zcc,
         ("PAX5", "ZCCHC7"), named=False)
    # The type is read from the orientation of the breakends (STRANDS in
    # the merged call file), not from the label a caller wrote.
    case("a deletion-type junction (+-) between PAX5 and ZCCHC7", "DEL",
         pax5, zcc, ("PAX5", "ZCCHC7"), named=False, strands="+-")
    case("a junction labelled INV whose orientation is +-", "INV",
         pax5, zcc, ("PAX5", "ZCCHC7"), named=False, strands="+-")
    case("a junction labelled DEL whose orientation is ++", "DEL",
         pax5, zcc, ("PAX5", "ZCCHC7"), named=True, strands="++")
    case("an inversion (--) between PAX5 and ZCCHC7", "INV",
         pax5, zcc, ("PAX5", "ZCCHC7"), named=True, strands="--")
    row = case("a breakend pair of duplication type (-+)", "BND",
               pax5, zcc, ("PAX5", "ZCCHC7"), named=False, strands="-+")
    check("... the note names the orientation it was read from",
          "by breakend orientation (-+)" in row["dict_notes"]
          and row["strands"] == "-+", row["dict_notes"])
    # Without orientation (a table of an older run) the label is all there is.
    row = case("a deletion call without orientation", "DEL", pax5, zcc,
               ("PAX5", "ZCCHC7"), named=False)
    check("... and the note says the type is the caller's label",
          "by the caller's label" in row["dict_notes"], row["dict_notes"])

    # A name in words states no type. For 'PAR1 deletion' the dictionary
    # gives it on this panel (a deletion, laboratory, 24 Dec 2026): an
    # inversion call is reviewed, a deletion call is the named rearrangement.
    par = (p.inside("P2RY8"), p.outside("CRLF2", 3500, towards="P2RY8"))
    case("an inversion call across PAR1 (the name is in words, the "
         "dictionary expects a deletion on this panel)",
         "INV", *par, ("P2RY8", "CRLF2"), named=False)
    case("a deletion call across PAR1", "DEL", *par, ("P2RY8", "CRLF2"),
         named=True)

    # inv(16)(p13.1q22)/t(16;16): the t(16;16) alternative is seen as a
    # deletion or a duplication on one reference chromosome.
    cbf = (p.inside("CBFB"), p.inside("MYH11"))
    for sv_type in ("INV", "DEL", "DUP"):
        case(f"CBFB with MYH11 as {sv_type}", sv_type, *cbf,
             ("CBFB", "MYH11"), named=True)
    case("an insertion call between CBFB and MYH11", "INS", *cbf,
         ("CBFB", "MYH11"), named=False)

    case("BCR with ABL1, a junction between two chromosomes", "TRA",
         p.inside("BCR"), p.inside("ABL1"), ("BCR", "ABL1"), named=True)
    # 'episomal amplification' states no type; the dictionary gives it in
    # expected_junction (a duplication, laboratory, 24 Dec 2026). A
    # duplication call is the named rearrangement, a deletion call is not.
    case("NUP214 with ABL1 as a duplication (the name states no type, the "
         "dictionary gives it)", "DUP",
         p.inside("NUP214"), p.inside("ABL1"), ("NUP214", "ABL1"), named=True)
    case("NUP214 with ABL1 as a deletion (the dictionary expects a "
         "duplication)", "DEL",
         p.inside("NUP214"), p.inside("ABL1"), ("NUP214", "ABL1"), named=False)
    # A breakend pair within one chromosome does not say which type it is.
    case("PAX5 with ZCCHC7 as a breakend pair (type not stated by the call)",
         "BND", pax5, zcc, ("PAX5", "ZCCHC7"), named=True)


def test_band_flag(ann):
    print("a name given through a band is flagged beside the name")
    flag = getattr(ann, "BAND_FLAG", None)
    check("the annotator has the flag text",
          flag == "partner matched by band, not by gene", f"{flag!r}")
    if flag is None:
        return
    p = Panel(ann, scope_arg(ann, "ALL"))
    row_of = {(e.row["partner_a"], e.row["partner_b"]): e.row for e in p.dic}

    def off_panel_point(band):
        """A point inside a band (written like 1q23.1) that is off the panel."""
        chrom = "chr" + band[:band.index("p") if "p" in band else band.index("q")]
        name = band[len(chrom) - 3:]
        for start, end, n in p.cyto.bands[chrom]:
            if n != name:
                continue
            step = max((end - start) // 50, 1)
            for pos in range(start + step, end, step):
                if ann.region_for(chrom, pos, p.panel) is None:
                    return chrom, pos
        raise SystemExit(f"test setup: no off-panel point in band {band}")

    for a, b in [("ETV6", "NTRK1"), ("GATAD2A", "HDAC9"), ("PDGFRB", "KANK1"),
                 ("IGH", "ID4"), ("JAK2", "USP25")]:
        dic_row = row_of.get((a, b))
        check(f"setup: the row {a}, {b} exists and gives a band for {b}",
              dic_row is not None and bool(dic_row["partner_b_band"]))
        if dic_row is None or not dic_row["partner_b_band"]:
            continue
        gene = "IGH_locus" if a == "IGH" else a
        if gene not in p.genes:
            # A locus has no gene feature: take the middle of its interval.
            region = [r for r in p.panel if "IGH" in r.name][0]
            side = (region.chrom, (region.start + region.end) // 2)
        else:
            side = p.inside(gene)
        row = p.annotate("TRA", side, off_panel_point(dic_row["partner_b_band"]))
        check(f"{a} with a point in {dic_row['partner_b_band']} takes the name "
              f"of the row {a}, {b}, and the flag",
              row["known_pair"] == dic_row["name"]
              and row["match_quality"] == "partial_band"
              and row["match_flag"] == flag
              and row["tier"] == dic_row["tier"] + "?",
              f"known_pair={row['known_pair']!r} "
              f"match_quality={row['match_quality']!r} "
              f"match_flag={row.get('match_flag')!r} tier={row['tier']!r}")

    row = p.annotate("TRA", p.inside("BCR"), p.inside("ABL1"))
    check("a name given by two genes carries no flag",
          row["match_quality"] == "full" and row["match_flag"] == "",
          f"match_flag={row.get('match_flag')!r}")
    row = p.annotate("DEL", p.inside("PAX5"), p.inside("ZCCHC7"))
    check("a type mismatch is flagged in the same column",
          row["match_flag"] == "call type differs from the named rearrangement",
          f"match_flag={row.get('match_flag')!r}")
    check("match_flag is a column of the output, beside known_pair",
          ann.COLUMNS.index("match_flag") == ann.COLUMNS.index("known_pair") + 1)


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


def test_anchor_windows(ann):
    print("per-anchor windows")
    import csv as _csv
    p = Panel(ann, scope_arg(ann, "ANY"))
    windows = ann.load_anchor_windows(ASSETS / "aWGS_AL_v2_anchor_windows.tsv")
    with open(ASSETS / "aWGS_AL_v2_anchor_windows.tsv") as fh:
        table = list(_csv.DictReader((l for l in fh if not l.startswith("#")),
                                     delimiter="\t"))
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

    check("setup: 16 window rows", len(table) == 16, str(len(table)))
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
    print("MECOM with MYC, THADA, CDK6 and ARID1B (review group H)")
    p = Panel(ann, scope_arg(ann, "ANY"))
    wanted = {"MYC": ("t(3;8)(q26.2;q24)", "8q24.21"),
              "THADA": ("t(2;3)(p21;q26)", "2p21"),
              "CDK6": ("t(3;7)(q26;q21)", "7q21.2"),
              "ARID1B": ("t(3;6)(q26.2;q25)", "6q25.3")}
    mecom = p.genes["MECOM"]
    # 100 kb upstream of the EVI1 promoter: MECOM is on the minus strand,
    # so upstream is beyond the end of the span.
    upstream = (mecom.chrom, mecom.end + 100000)
    if ann.gene_for(*upstream, p.model) is not None \
            or ann.region_for(*upstream, p.panel) is None:
        raise SystemExit("test setup: the point 100 kb upstream of EVI1 is "
                         "in a gene or off the panel")
    for partner, (name, band) in wanted.items():
        row = p.annotate("TRA", p.inside("MECOM"), p.inside(partner))
        check(f"MECOM joined to {partner}: {name}, defining, no band flag",
              row["known_pair"] == name and row["tier"] == "defining"
              and row["reportable"] == "yes" and row["match_flag"] == "",
              f"known_pair={row['known_pair']!r} tier={row['tier']!r} "
              f"flag={row['match_flag']!r}")
        g = p.genes[partner]
        point = None
        for pos in list(range(g.end + 600000, g.end + 3000000, 100000)) \
                + list(range(g.start - 600000, g.start - 3000000, -100000)):
            b = p.cyto.band_for(g.chrom, pos)
            if b and g.chrom[3:] + b == band \
                    and ann.region_for(g.chrom, pos, p.panel) is None:
                point = (g.chrom, pos)
                break
        if point is None:
            raise SystemExit(f"test setup: no off-panel point in {band}")
        row = p.annotate("TRA", upstream, point)
        check(f"MECOM 100 kb upstream of EVI1 with a mate in {band} outside "
              f"the {partner} interval: {name}, flagged as a band match",
              row["known_pair"] == name and row["reportable"] == "yes"
              and row["match_flag"] == ann.BAND_FLAG
              and row["match_quality"] == "partial_band",
              f"known_pair={row['known_pair']!r} flag={row['match_flag']!r} "
              f"quality={row['match_quality']!r}")
    myc = p.genes["MYC"]
    enhancer = (myc.chrom, myc.end + 1700000)
    # The point lies in the panel's CCDC26 entry, which covers the MYC
    # super-enhancer. No row pairs MECOM with CCDC26, so the name comes
    # through the band of the MYC row, flagged.
    row = p.annotate("TRA", upstream, enhancer)
    check("MECOM 100 kb upstream of the EVI1 promoter with the mate 1.7 Mb "
          "from MYC: reported and named t(3;8)(q26.2;q24)",
          row["known_pair"] == "t(3;8)(q26.2;q24)" and row["reportable"] == "yes"
          and row["match_flag"] == ann.BAND_FLAG,
          f"known_pair={row['known_pair']!r} reportable={row['reportable']!r}")
    row = p.annotate("TRA", upstream, ("chr8", myc.end + 3000000))
    check("the mate 3 Mb from MYC, in the next band: not named t(3;8)",
          row["known_pair"] != "t(3;8)(q26.2;q24)"
          or row["match_quality"] == "partial_arm",
          f"known_pair={row['known_pair']!r} quality={row['match_quality']!r}")


def test_mecom_ccdc26(ann):
    print("MECOM with a mate in the CCDC26 entry (MYC super-enhancer)")
    p = Panel(ann, scope_arg(ann, "ANY"))
    entry = [r for r in p.panel if r.name == "CCDC26"]
    if len(entry) != 1:
        raise SystemExit("test setup: the panel has no single CCDC26 entry")
    entry = entry[0]
    mecom = p.genes["MECOM"]
    sides = {"inside MECOM": p.inside("MECOM"),
             "100 kb upstream of the EVI1 promoter": (mecom.chrom,
                                                      mecom.end + 100000)}
    points = {"first base": entry.start, "middle": (entry.start + entry.end) // 2,
              "last base": entry.end - 1}
    for where, pos in points.items():
        band = p.cyto.band_for(entry.chrom, pos)
        if entry.chrom[3:] + band != "8q24.21":
            raise SystemExit(f"test setup: CCDC26 {where} lies in {band}")
        for side, mecom_end in sides.items():
            for a, b in ((mecom_end, (entry.chrom, pos)),
                         ((entry.chrom, pos), mecom_end)):
                row = p.annotate("TRA", a, b)
                check(f"{side} joined to the {where} of the CCDC26 entry"
                      f"{' (breakends swapped)' if a[0] == entry.chrom else ''}: "
                      "t(3;8)(q26.2;q24) by band, flagged, reported",
                      row["known_pair"] == "t(3;8)(q26.2;q24)"
                      and row["match_quality"] == "partial_band"
                      and row["match_flag"] == ann.BAND_FLAG
                      and row["tier"] == "defining?"
                      and row["reportable"] == "yes",
                      f"known_pair={row['known_pair']!r} "
                      f"quality={row['match_quality']!r} "
                      f"flag={row['match_flag']!r} tier={row['tier']!r}")


def test_with_row(ann):
    print("a row that depends on another call in the same sample")
    p = Panel(ann, scope_arg(ann, "ANY"))
    name, other = "del(13)(q12.2q12.2), FLT3 to PAN3", "del(17)(q21.31q21.31)"

    def rec(sv_id, a, b):
        return ann.SvRecord(chrom=a[0], pos=a[1], sv_id=sv_id, sv_type="DEL",
                            mate_chrom=b[0], mate_pos=b[1], filt="PASS",
                            info={"STRANDS": "+-"}, callers=["Severus"],
                            support="9")

    def run(records):
        rows = ann.annotate(records, p.panel, p.dic, p.anchors, "synthetic",
                            p.cyto, p.name, gene_model=p.model)
        return {r["sv_id"]: r for r in rows}

    d13 = rec("d13", p.outside("FLT3", 1216, towards="PAN3"), p.inside("PAN3"))
    d17 = rec("d17", p.inside("ATXN7L3"), p.inside("UBTF"))
    alone = run([d13])["d13"]
    check("the FLT3 to PAN3 deletion alone: named, tier emerging, not the "
          "CDX2/UBTF entity",
          alone["known_pair"] == name and alone["tier"] == "emerging"
          and "CDX2/UBTF" not in alone["entity"] and alone["reportable"] == "yes"
          and alone["dict_notes"].startswith(f"{other} is not called"),
          f"{alone['known_pair']!r} {alone['tier']!r} {alone['entity']!r}")
    both = run([d13, d17])
    check("setup: the UBTF deletion is named and reportable",
          both["d17"]["known_pair"] == other and both["d17"]["reportable"] == "yes"
          and both["d17"]["match_quality"] == "full",
          f"{both['d17']['known_pair']!r} {both['d17']['match_quality']!r}")
    check("with the UBTF deletion called in the same sample: tier defining, "
          "entity B-ALL, CDX2/UBTF",
          both["d13"]["known_pair"] == name and both["d13"]["tier"] == "defining"
          and both["d13"]["entity"] == "B-ALL, CDX2/UBTF"
          and both["d13"]["dict_notes"].startswith(f"{other} is called"),
          f"{both['d13']['tier']!r} {both['d13']['entity']!r}")
    check("the UBTF deletion's own row is unchanged by the rule",
          both["d17"]["tier"] == "defining", both["d17"]["tier"])
    g = p.genes["UBTF"]
    small = rec("d17s", (g.chrom, g.start + 100), (g.chrom, g.start + 600))
    low = run([d13, small])
    check("a small event inside UBTF does not count as the UBTF deletion",
          low["d13"]["tier"] == "emerging",
          f"{low['d13']['tier']!r} | {low.get('d17s', {}).get('known_pair')!r}")


def test_rows_groups_ab(ann):
    print("rows of review groups A and B")
    p = Panel(ann, scope_arg(ann, "ANY"))

    # One junction, one name: the 3q21 end may carry either label.
    names = set()
    for partner in ("GATA2", "RPN1"):
        row = p.annotate("INV", p.inside("MECOM"), p.inside(partner))
        names.add(row["known_pair"])
        check(f"MECOM joined to {partner} is the MECOM rearrangement, defining",
              row["tier"] == "defining" and row["reportable"] == "yes"
              and row["known_pair"].startswith("inv(3)"),
              f"known_pair={row['known_pair']!r} tier={row['tier']!r}")
    check("both labels give the same name", len(names) == 1, str(names))

    # PAN3 enhancer to CDX2: the CDX2-side end may carry the FLT3 label.
    row = p.annotate("DEL", p.outside("FLT3", 1000, towards="PAN3"), p.inside("PAN3"))
    check("a deletion from PAN3 to the PAN3 side of FLT3 is named, emerging",
          row["known_pair"] == "del(13)(q12.2q12.2), FLT3 to PAN3"
          and row["tier"] == "emerging"
          and row["reportable"] == "yes",
          f"labels {row['gene_a']} x {row['gene_b']}; known_pair={row['known_pair']!r} "
          f"match_quality={row['match_quality']!r}")
    a = p.inside("PAN3")
    row = p.annotate("DEL", a, (a[0], a[1] + 2000), support="2")
    check("a 2 kb deletion inside PAN3 takes no name",
          row["known_pair"] == "" and row["reportable"] == "no",
          f"known_pair={row['known_pair']!r} match_quality={row['match_quality']!r}")

    row = p.annotate("DEL", p.inside("ATXN7L3"), p.inside("UBTF"))
    check("a deletion from UBTF to ATXN7L3 is named, defining",
          row["known_pair"] == "del(17)(q21.31q21.31)" and row["tier"] == "defining",
          f"known_pair={row['known_pair']!r} match_quality={row['match_quality']!r}")

    # Names inferred from gene orientation state a call type.
    row = p.annotate("DUP", p.inside("SEC16A"), p.inside("NOTCH1"))
    check("a duplication-type junction of SEC16A and NOTCH1 is named",
          row["known_pair"] == "dup(9)(q34.3q34.3)" and row["tier"] == "emerging",
          f"known_pair={row['known_pair']!r} match_quality={row['match_quality']!r}")
    row = p.annotate("DEL", p.inside("SEC16A"), p.inside("NOTCH1"))
    check("a deletion between SEC16A and NOTCH1 keeps the name at tier 'review'",
          row["match_quality"] == "type_mismatch" and row["tier"] == "review"
          and row["known_pair"] == "dup(9)(q34.3q34.3)",
          f"known_pair={row['known_pair']!r} match_quality={row['match_quality']!r}")
    row = p.annotate("INV", p.inside("RARG"), p.inside("CPSF6"))
    check("an inversion joining CPSF6 and RARG is named",
          row["known_pair"] == "inv(12)(q13.13q15)" and row["tier"] == "emerging",
          f"known_pair={row['known_pair']!r}")
    row = p.annotate("TRA", p.inside("BCL11B"), p.inside("FOXF1"))
    check("BCL11B joined to FOXF1 is t(14;16)(q32;q24)",
          row["known_pair"] == "t(14;16)(q32;q24)", f"known_pair={row['known_pair']!r}")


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
    test_call_type(ann)
    test_band_flag(ann)
    test_rows_groups_ab(ann)
    test_mecom_partner_rows(ann)
    test_mecom_ccdc26(ann)
    test_with_row(ann)
    test_anchor_windows(ann)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  failed: {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
