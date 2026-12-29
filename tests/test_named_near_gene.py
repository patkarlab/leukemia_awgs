#!/usr/bin/env python3
"""
test_named_near_gene.py

Tests the rule for a named junction in the default view: the name waives
the caller condition and not the molecule condition.
bin/annotate_al_fusions.py measures each breakend of a junction the
dictionary names against what the name rests on (named_near_gene,
named_near_basis), and bin/describe_junction_evidence.py reads the result
for default_view and says why in default_view_reason. (Laboratory,
24 Dec 2026: the distance comes from the junction's own window in the anchor
windows table where it has one; the fallback is the row
named_gene_fallback_bp of the evidence rules; a partner matched by band
counts as matched; the ruling of 21 Dec 2026 stands, a window does not
exempt a junction from the molecules.)

Every gene, locus, window, coordinate and count is made up. No patient data.

The measurement (annotate_al_fusions.named_near)
------------------------------------------------
  1. both breakends in their genes                      yes
  2. a gene without a window, at the fallback           yes; one base on, no
  3. a gene with a window, far beyond the fallback      yes inside the window;
                                                        one base on, no
  4. a window smaller than the fallback                 the window decides,
                                                        the fallback is not
                                                        read
  5. a window of two sizes                              each side its own
  6. a locus with a window and no gene-model feature    measured by its row
  7. a merged label carrying both names on both ends    both assignments tried
  8. a name given through a band                        the gene side
                                                        measured, the band
                                                        side by the band
                                                        match; the arm only:
                                                        not assessed
  9. no dictionary name                                 not applicable
 10. a breakend without a position; a label that        not assessed
     names nothing that can be measured
 11. one end far and the other not measured             no
The default view (describe_junction_evidence)
---------------------------------------------
 12. named and at its genes, the molecules of the       yes, "caller
     default view from any number of callers            condition waived";
                                                        the evidence text is
                                                        unchanged
 12b. named and at its genes, fewer molecules           no, whatever the
                                                        callers; the reason
                                                        says molecules
 12c. the two values                                    read from the rules
 12d. a call whose type contradicts its name            nothing waived; by
                                                        support as any row
 13. support and name                                   yes, both reasons
 14. named, not at its genes, or not assessed           by support only
 15. a row that is not reportable                       "", "", not applicable
 16. a table without the annotator's column             by support only
The scripts
-----------
 17. the annotator with --evidence-rules                the two columns after
                                                        the others, then the
                                                        column of the anchor's
                                                        end (tests/
                                                        test_anchor_side.py);
                                                        without it the header
                                                        is the one it always
                                                        wrote
 18. the annotator with rules that lack the row         stops
 19. describe on a table                                default_view_reason
                                                        after default_view;
                                                        no cell empty on a
                                                        reportable row
 20. the module and the workflow                        the rules reach the
                                                        annotator for a panel
                                                        that has them
 21. the repository's rules table                       has the row, a whole
                                                        number of bases

Usage
-----
    python3 tests/test_named_near_gene.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ASSETS = REPO / "assets"
ANNOTATOR = REPO / "bin" / "annotate_al_fusions.py"
DESCRIBE = REPO / "bin" / "describe_junction_evidence.py"
sys.path.insert(0, str(REPO / "bin"))
import annotate_al_fusions as ann  # noqa: E402
import describe_junction_evidence as describe  # noqa: E402
import evidence_rules  # noqa: E402

PASSES = 0
FAILURES = []
FALLBACK = 100_000


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


# A made-up gene model, on made-up chromosomes.
MODEL = [
    ann.PanelRegion("chr1", 1_000_000, 1_050_000, "GENEA"),
    ann.PanelRegion("chr2", 5_000_000, 5_020_000, "GENEB"),
    ann.PanelRegion("chr3", 9_000_000, 9_100_000, "GENEW"),     # has a window
    ann.PanelRegion("chr4", 3_000_000, 3_010_000, "GENES"),     # a small window
    ann.PanelRegion("chr6", 2_000_000, 2_040_000, "GENEP"),
    ann.PanelRegion("chr6", 2_400_000, 2_430_000, "GENEQ"),
]


def window(anchor, chrom, g_start, g_end, left, right):
    """A row of the anchor windows table as the annotator loads it."""
    return (ann.norm_tokens(anchor), anchor, chrom, g_start - left,
            g_end + right, g_start, g_end)


WINDOWS = [
    window("GENEW", "chr3", 9_000_000, 9_100_000, 1_500_000, 1_500_000),
    window("GENES", "chr4", 3_000_000, 3_010_000, 50_000, 50_000),
    window("LOCUSX_locus", "chr7", 4_000_000, 5_000_000, 500_000, 6_000),
]


def entry(a, b, band=""):
    return ann.DictEntry(ann.norm_tokens(a), ann.norm_tokens(b), band,
                         {"partner_a": a, "partner_b": b, "name": f"{a}/{b}"})


DICTIONARY = [entry("GENEA", "GENEB"), entry("GENEA", "GENEW"),
              entry("GENEA", "GENES"), entry("LOCUSX", "GENEB"),
              entry("GENEP", "GENEQ"), entry("GENEW", "chr5-band", "5q31.1"),
              entry("GENEA", "GENEZ")]


def pair(a, b):
    return next(e.row for e in DICTIONARY
                if e.row["partner_a"] == a and e.row["partner_b"] == b)


def near(a, b, row, label_a, label_b, quality="full", fallback=FALLBACK,
         windows=WINDOWS, bands=()):
    rec = ann.SvRecord(chrom=a[0], pos=a[1], sv_id="made_up", sv_type="TRA",
                       mate_chrom=b[0], mate_pos=b[1], filt="PASS", info={})
    return ann.named_near(rec, row, quality, DICTIONARY, label_a, label_b,
                          MODEL, windows, fallback, *bands)


def described(molecules, callers, rules=None, **cells):
    row = {"reportable": "yes", "sv_id": "made_up",
           "junction_callers": callers, "support_molecules": str(molecules)}
    row.update(cells)
    return describe.decide_with_reason(row, rules or RULES)


RULES = {"min_molecules": 3, "min_callers": 2,
         "callers_counted": ("sniffles", "cutesv", "severus")}


def main() -> int:
    print("The measurement")
    ab = pair("GENEA", "GENEB")
    got = near(("chr1", 1_020_000), ("chr2", 5_010_000), ab, "GENEA", "GENEB")
    check("both breakends in their genes: yes",
          got == ("yes", "in GENEA; in GENEB"), str(got))

    at = near(("chr1", 1_020_000), ("chr2", 5_020_000 + FALLBACK), ab,
              "GENEA", "GENEB")
    over = near(("chr1", 1_020_000), ("chr2", 5_020_000 + FALLBACK + 1), ab,
                "GENEA", "GENEB")
    check("a gene without a window: yes at the fallback, no one base on, "
          "and the basis gives the distance and the limit",
          at == ("yes", "in GENEA; 100000 bp from GENEB (no window: limit "
                        "100000 bp)")
          and over == ("no", "in GENEA; 100001 bp from GENEB (no window: "
                             "limit 100000 bp)"), f"{at} {over}")
    below = near(("chr1", 1_000_000 - 30_000), ("chr2", 5_010_000), ab,
                 "GENEA", "GENEB", fallback=20_000)
    check("the limit is the value handed in: 30,000 bp is beyond 20,000",
          below == ("no", "30000 bp from GENEA (no window: limit 20000 bp); "
                          "in GENEB"), str(below))

    aw = pair("GENEA", "GENEW")
    inside = near(("chr1", 1_020_000), ("chr3", 9_000_000 - 455_000), aw,
                  "GENEA", "GENEW")
    edge = near(("chr1", 1_020_000), ("chr3", 9_000_000 - 1_500_000), aw,
                "GENEA", "GENEW")
    beyond = near(("chr1", 1_020_000), ("chr3", 9_000_000 - 1_500_001), aw,
                  "GENEA", "GENEW")
    check("a gene with a window: yes 455,000 bp away, far beyond the "
          "fallback, and the basis names the window",
          inside == ("yes", "in GENEA; 455000 bp from GENEW (its window: "
                            "1500000 bp)"), str(inside))
    check("... yes at the edge of the window, no one base on",
          edge[0] == "yes" and beyond == (
              "no", "in GENEA; 1500001 bp from GENEW (its window: 1500000 "
                    "bp)"), f"{edge} {beyond}")
    unwindowed = near(("chr1", 1_020_000), ("chr3", 9_000_000 - 455_000), aw,
                      "GENEA", "GENEW", windows=[])
    check("... and without the windows table the same breakend is "
          "measured by the fallback: no",
          unwindowed == ("no", "in GENEA; 455000 bp from GENEW (no window: "
                               "limit 100000 bp)"), str(unwindowed))

    small = near(("chr1", 1_020_000), ("chr4", 3_010_000 + 80_000),
                 pair("GENEA", "GENES"), "GENEA", "GENES")
    check("a window smaller than the fallback decides: 80,000 bp from a "
          "gene with a window of 50,000 is no, and the fallback is not read",
          small == ("no", "in GENEA; 80000 bp from GENES (its window: 50000 "
                          "bp)"), str(small))

    xb = pair("LOCUSX", "GENEB")
    left = near(("chr7", 4_000_000 - 400_000), ("chr2", 5_010_000), xb,
                "LOCUSX_locus", "GENEB")
    right = near(("chr7", 5_000_000 + 7_000), ("chr2", 5_010_000), xb,
                 "LOCUSX_locus", "GENEB")
    within = near(("chr7", 4_500_000), ("chr2", 5_010_000), xb,
                  "LOCUSX_locus", "GENEB")
    check("a window of two sizes: 400,000 bp before the locus is inside "
          "its 500,000, 7,000 bp after it is beyond its 6,000",
          left == ("yes", "400000 bp from LOCUSX_locus (its window: 500000 "
                          "bp); in GENEB")
          and right == ("no", "7000 bp from LOCUSX_locus (its window: 6000 "
                              "bp); in GENEB"), f"{left} {right}")
    check("a locus with a window and no feature in the gene model is "
          "measured by its row",
          within == ("yes", "in LOCUSX_locus; in GENEB"), str(within))

    pq = pair("GENEP", "GENEQ")
    merged = "GENEP,GENEQ,GENER"
    both = near(("chr6", 2_100_000), ("chr6", 2_420_000), pq, merged, merged)
    turned = near(("chr6", 2_420_000), ("chr6", 2_100_000), pq, merged, merged)
    far = near(("chr6", 2_200_000), ("chr6", 2_420_000), pq, merged, merged)
    check("a merged label carrying both names on both ends: the "
          "assignment that fits is taken, whichever end is written first",
          both == ("yes", "60000 bp from GENEP (no window: limit 100000 "
                          "bp); in GENEQ")
          and turned == ("yes", "in GENEQ; 60000 bp from GENEP (no window: "
                                "limit 100000 bp)"), f"{both} {turned}")
    check("... and where neither fits, the nearer reading is shown: no",
          far[0] == "no" and "160000 bp from GENEP" in far[1], str(far))

    wb = pair("GENEW", "chr5-band")
    by_band = "(partner matched by band 5q31.1, not by gene)"
    band = near(("chr3", 9_050_000), ("chr5", 140_000_000), wb, "GENEW",
                "5q31.1", quality="partial_band", bands=("3p21.1", "5q31.1"))
    check("a name given through a band: the gene side is measured, the "
          "band side counts by the band match, and the basis says so",
          band == ("yes", f"in GENEW; in band 5q31.1 {by_band}"), str(band))
    turned = near(("chr5", 140_000_000), ("chr3", 9_050_000), wb, "5q31.1",
                  "GENEW", quality="partial_band", bands=("5q31.1", "3p21.1"))
    check("... whichever end carries the gene",
          turned == ("yes", f"in band 5q31.1 {by_band}; in GENEW"),
          str(turned))
    in_window = near(("chr3", 9_000_000 - 455_000), ("chr5", 140_000_000),
                     wb, "GENEW,GENEV", "5q31.1", quality="partial_band",
                     bands=("3p21.1", "5q31.1"))
    off_window = near(("chr3", 9_000_000 - 1_500_001), ("chr5", 140_000_000),
                      wb, "GENEW,GENEV", "5q31.1", quality="partial_band",
                      bands=("3p21.1", "5q31.1"))
    check("... the gene side by its window: yes 455,000 bp away, no one "
          "base beyond the window",
          in_window == ("yes", "455000 bp from GENEW (its window: 1500000 "
                               f"bp); in band 5q31.1 {by_band}")
          and off_window == ("no", "1500001 bp from GENEW (its window: "
                                   f"1500000 bp); in band 5q31.1 {by_band}"),
          f"{in_window} {off_window}")
    arm = near(("chr3", 9_050_000), ("chr5", 170_000_000), wb, "GENEW",
               "5q35.1", quality="partial_arm", bands=("3p21.1", "5q35.1"))
    check("a partner matched at the chromosome arm only: not assessed, "
          "and the basis says so",
          arm == ("not assessed", ann.ARM_FLAG)
          and ann.ARM_FLAG == ann.BAND_FLAG + " (chromosome arm only)",
          str(arm))
    no_band = near(("chr3", 9_050_000), ("chr5", 140_000_000), wb, "GENEW",
                   "5q31.1", quality="partial_band")
    other = near(("chr3", 9_050_000), ("chr5", 170_000_000), wb, "GENEW",
                 "5q35.1", quality="partial_band", bands=("3p21.1", "5q35.1"))
    check("a band match whose bands are not given, or do not match the "
          "row: not assessed, nothing placed",
          no_band == other == ("not assessed", "partners not placed on the "
                                               "breakends"),
          f"{no_band} {other}")
    none = near(("chr1", 1_020_000), ("chr2", 5_010_000), None, "GENEA",
                "GENEB")
    check("no dictionary name: not applicable, both cells",
          none == ("not applicable", "not applicable"), str(none))

    open_end = near(("chr1", 1_020_000), (None, None), ab, "GENEA", "GENEB")
    unknown = near(("chr1", 1_020_000), ("chr9", 1_000_000),
                   pair("GENEA", "GENEZ"), "GENEA", "GENEZ")
    check("a breakend without a position: not assessed",
          open_end == ("not assessed", "in GENEA; breakend without a "
                                       "position"), str(open_end))
    check("a label that names nothing in the gene model or the windows: "
          "not assessed",
          unknown == ("not assessed", "in GENEA; distance to the named gene "
                                      "not measured"), str(unknown))
    far_open = near(("chr1", 1_000_000 - 300_000), ("chr9", 1_000_000),
                    pair("GENEA", "GENEZ"), "GENEA", "GENEZ")
    check("one end far and the other not measured: no",
          far_open[0] == "no" and "300000 bp from GENEA" in far_open[1],
          str(far_open))
    unplaced = near(("chr1", 1_020_000), ("chr2", 5_010_000), ab, "GENEA",
                    "GENEQ")
    check("labels that do not carry the two partners: not assessed",
          unplaced == ("not assessed", "partners not placed on the "
                                       "breakends"), str(unplaced))
    check("every answer fills both cells",
          all(a and b for a, b in (got, at, over, inside, beyond, small,
                                   left, right, within, both, far, band,
                                   turned, in_window, off_window, arm,
                                   no_band, none, open_end, unknown,
                                   unplaced)))

    print("The default view")
    text = "2 molecules; 1 caller (SAVANA); 0 counted for the default view"
    waived = "named near its gene: caller condition waived"
    too_few = "named near its gene: molecules below the default view"
    got = described(3, "SAVANA", named_near_gene="yes")
    check("named and at its genes, 3 molecules from SAVANA alone: in the "
          "default view, the caller condition waived; the evidence text is "
          "what it was",
          got == ("3 molecules; 1 caller (SAVANA); 0 counted for the "
                  "default view", "yes", waived), str(got))
    got = described(26, "Severus", named_near_gene="yes")
    check("... 26 molecules from one counted caller: the same",
          got[1:] == ("yes", waived), str(got))
    got = described(2, "SAVANA", named_near_gene="yes")
    check("named and at its genes, 2 molecules from SAVANA alone: not in "
          "the default view, and the reason says molecules",
          got == (text, "no", too_few), str(got))
    got = described(2, "Sniffles,CuteSV,Severus", named_near_gene="yes")
    check("... 2 molecules from 3 counted callers: not in the default "
          "view; the name does not waive the molecules",
          got[1:] == ("no", too_few), str(got))
    five = dict(RULES, min_molecules=5)
    one = dict(RULES, min_callers=1)
    check("the molecule condition is the value of the rules: at "
          "min_molecules 5 a named junction with 4 is out and with 5 is in",
          described(4, "SAVANA", five, named_near_gene="yes")[1:]
          == ("no", too_few)
          and described(5, "SAVANA", five, named_near_gene="yes")[1:]
          == ("yes", waived))
    check("the caller condition is the value of the rules: at min_callers "
          "1 one counted caller is support, and nothing is waived",
          described(3, "Severus", one, named_near_gene="yes")[1:]
          == ("yes", "support; named near its gene")
          and described(3, "Severus", one, named_near_gene="no")[1:]
          == ("yes", "support"))
    not_waived = ("named near its gene, call type differs from the name: "
                  "caller condition not waived")
    got = described(26, "Severus", named_near_gene="yes",
                    match_quality="type_mismatch")
    check("named and at its genes, the call type contradicts the name, 26 "
          "molecules from one counted caller: not in the default view, "
          "and the reason says the caller condition was not waived",
          got[1:] == ("no", not_waived), str(got))
    got = [described(26, "Severus", named_near_gene="yes", match_quality=q)[1:]
           for q in ("full", "partial_band", "")]
    check("... any other match quality: waived",
          all(g == ("yes", waived) for g in got), str(got))
    got = described(9, "Sniffles,Severus", named_near_gene="yes",
                    match_quality="type_mismatch")
    check("... with 2 counted callers it is in the default view by its "
          "support, as any row",
          got[1:] == ("yes", "support; named near its gene"), str(got))
    got = described(2, "Severus", named_near_gene="yes",
                    match_quality="type_mismatch")
    check("... and below the molecules the reason says molecules",
          got[1:] == ("no", too_few), str(got))
    got = described(9, "Sniffles,Severus", named_near_gene="yes")
    check("9 molecules from 2 counted callers, named and at its genes: "
          "both reasons",
          got[1:] == ("yes", "support; named near its gene"), str(got))
    by_support = [described(2, "SAVANA", named_near_gene=v)
                  for v in ("no", "not assessed", "not applicable", "")]
    check("named and not at its genes, not assessed, or not named: by "
          "support only, here not in the default view",
          all(g == (text, "no", "support below the default view")
              for g in by_support), str(by_support))
    by_support = [described(3, "Sniffles,CuteSV", named_near_gene=v)[1:]
                  for v in ("no", "not assessed", "not applicable")]
    check("... and with 3 molecules from 2 counted callers in it, by "
          "support", all(g == ("yes", "support") for g in by_support),
          str(by_support))
    by_support = [described(26, "Severus", named_near_gene=v)[1:]
                  for v in ("no", "not assessed", "not applicable", "")]
    check("... and 26 molecules from one counted caller are not in it: "
          "nothing is waived for a junction that is not at its genes",
          all(g == ("no", "support below the default view")
              for g in by_support), str(by_support))
    got = describe.decide_with_reason(
        {"reportable": "no", "named_near_gene": "yes"}, RULES)
    check("a row that is not reportable: no evidence, no default view, "
          "reason not applicable", got == ("", "", "not applicable"), str(got))
    got = described(2, "SAVANA")
    check("a table without the annotator's column: by support only",
          got == (text, "no", "support below the default view"), str(got))
    check("decide() still answers with the first two cells",
          describe.decide({"reportable": "yes", "sv_id": "made_up",
                           "junction_callers": "SAVANA",
                           "support_molecules": "2",
                           "named_near_gene": "yes"}, RULES) == (text, "no"))

    print("The scripts")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        vcf = tmp / "empty.vcf"
        vcf.write_text("##fileformat=VCFv4.2\n"
                       "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n")

        def annotator(out, *more):
            return subprocess.run(
                [sys.executable, str(ANNOTATOR), "--vcf", str(vcf),
                 "--panel-bed", str(ASSETS / "aWGS_AL_v2_t2t_chr.bed"),
                 "--gene-model", str(ASSETS / "aWGS_AL_v2_t2t_genes_chr.bed"),
                 "--cytoband-bed", str(ASSETS / "chm13v2.0_cytobands_allchrs.bed"),
                 "--dictionary", str(ASSETS / "al_fusion_dictionary.tsv"),
                 "--anchors", str(ASSETS / "al_fusion_anchors.tsv"),
                 "--panel", "AL_v2", "--disease-scope", "ANY",
                 "--sample", "made_up", "--output", str(out), *more],
                capture_output=True, text=True)

        r1 = annotator(tmp / "plain.tsv")
        r2 = annotator(tmp / "rules.tsv", "--evidence-rules",
                       str(ASSETS / "al_evidence_rules.tsv"))
        plain = (tmp / "plain.tsv").read_text().rstrip("\n").split("\t") \
            if r1.returncode == 0 else []
        with_rules = (tmp / "rules.tsv").read_text().rstrip("\n").split("\t") \
            if r2.returncode == 0 else []
        check("the annotator without the option writes the header it "
              "always wrote", plain == ann.COLUMNS, f"{r1.stderr[-200:]}")
        check("... and with --evidence-rules the two columns follow the "
              "others, and the column of the anchor's end follows them",
              with_rules == ann.COLUMNS + ann.NEAR_COLUMNS
              + [ann.ANCHOR_SIDE_COLUMN]
              and "within 100000 bp" in r2.stderr, f"{r2.stderr[-300:]}")
        lacking = tmp / "lacking.tsv"
        lacking.write_text("".join(
            line + "\n" for line in
            (ASSETS / "al_evidence_rules.tsv").read_text().splitlines()
            if not line.startswith("named_gene_fallback_bp")))
        r3 = annotator(tmp / "none.tsv", "--evidence-rules", str(lacking))
        check("rules without the row named_gene_fallback_bp: the annotator "
              "stops and says which row",
              r3.returncode != 0 and "named_gene_fallback_bp" in r3.stderr,
              f"{r3.returncode} {r3.stderr[-200:]}")

        cols = ["sv_id", "reportable", "known_pair", "named_near_gene",
                "named_near_basis", "junction_callers", "support_molecules",
                "chrom_a", "pos_a", "chrom_b", "pos_b"]
        rows = [
            dict(sv_id="n1", reportable="yes", known_pair="GENEA/GENEB",
                 named_near_gene="yes", named_near_basis="in GENEA; in GENEB",
                 junction_callers="SAVANA", support_molecules="2"),
            dict(sv_id="n2", reportable="yes", known_pair="GENEA/GENEB",
                 named_near_gene="no", named_near_basis="made up",
                 junction_callers="SAVANA", support_molecules="2"),
            dict(sv_id="n3", reportable="yes", known_pair="",
                 named_near_gene="not applicable",
                 named_near_basis="not applicable",
                 junction_callers="Sniffles,Severus", support_molecules="5"),
            dict(sv_id="n4", reportable="no", known_pair="",
                 named_near_gene="not applicable",
                 named_near_basis="not applicable"),
            dict(sv_id="n5", reportable="yes", known_pair="GENEA/GENEB",
                 named_near_gene="yes", named_near_basis="in GENEA; in GENEB",
                 junction_callers="Severus", support_molecules="26"),
        ]
        for i, r in enumerate(rows):
            r.update(chrom_a="chr1", pos_a=str(1_000_000 + 10_000 * i),
                     chrom_b="chr2", pos_b=str(5_000_000 + 10_000 * i))
        table = tmp / "counted.tsv"
        with open(table, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t",
                               lineterminator="\n", restval="")
            w.writeheader()
            w.writerows(rows)
        out = tmp / "described.tsv"
        res = subprocess.run(
            [sys.executable, str(DESCRIBE), "--table", str(table), "--rules",
             str(ASSETS / "al_evidence_rules.tsv"), "--output", str(out)],
            capture_output=True, text=True)
        got, header = [], []
        if res.returncode == 0:
            with open(out, newline="") as fh:
                reader = csv.DictReader(fh, delimiter="\t")
                got, header = list(reader), list(reader.fieldnames)
        check("describe on a table: default_view_reason follows "
              "default_view",
              header[len(cols):] == ["evidence", "default_view",
                                     "default_view_reason", "igv_page_a",
                                     "igv_page_b"], f"{header} {res.stderr[-200:]}")
        check("... the five rows read no for the molecules, no, yes by "
              "support, not applicable, and yes with the caller condition "
              "waived",
              [(g["default_view"], g["default_view_reason"]) for g in got]
              == [("no", too_few),
                  ("no", "support below the default view"),
                  ("yes", "support"), ("", "not applicable"),
                  ("yes", waived)],
              str([(g["default_view"], g["default_view_reason"]) for g in got]))
        check("... the reason is never empty, and the log counts the row "
              "that is in the default view with the caller condition waived",
              all(g["default_view_reason"] for g in got)
              and "1 with the caller condition waived" in res.stderr,
              res.stderr[-300:])
        check("... a named row has its pages whether or not it is in the "
              "default view",
              [bool(g["igv_page_a"]) for g in got]
              == [True, True, True, False, True],
              str([g["igv_page_a"] for g in got]))

    module = (REPO / "modules" / "local" / "annotate_al_fusions.nf").read_text()
    workflow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
    check("the module gives the rules to a panel that has them and nothing "
          "to every other panel, and names the script the annotator imports",
          "path(evidence_rules, stageAs: 'evidence_rules/*')" in module
          and "'NO_FILE' ? '' : \"--evidence-rules ${evidence_rules}\"" in module
          and "${rules_arg}" in module and "evidence_rules.py" in module)
    check("the workflow hands the panel's evidence rules to the annotator",
          re.search(r"ANNOTATE_AL_FUSIONS\((?:.|\n){0,1200}?"
                    r"file\(params\.panels\[meta\.panel\]\.evidence_rules",
                    workflow) is not None)
    try:
        value = evidence_rules.load(
            ASSETS / "al_evidence_rules.tsv")["named_gene_fallback_bp"]
    except (evidence_rules.RulesError, KeyError) as exc:
        value = str(exc)
    check("the repository's rules table has the row, a whole number of "
          "bases above zero", isinstance(value, int) and value > 0, str(value))
    script = (REPO / "bin" / "annotate_al_fusions.py").read_text()
    describe_text = DESCRIBE.read_text()
    check("neither script holds a distance of its own for the rule",
          not re.search(r"\b100_?000\b", script)
          and not re.search(r"\b100_?000\b", describe_text))

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
