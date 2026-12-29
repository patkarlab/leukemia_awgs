#!/usr/bin/env python3
"""
test_disease_scope.py

Checks that the fusion annotator takes its disease scope from the scope it is
given and not from the panel's name.

Why
---
The dictionary, anchor and lesion tables mark each row AML, ALL or BOTH (an
anchor row may be marked ANY: kept on a panel of scope ANY only). The
annotator used to compare that mark with the panel's name, so the unified
panel, which serves both diseases, could only be run by calling it ALL and
losing every AML row. The scope is now a property declared in the panel's
block of conf/panels.config: AML, ALL, or ANY for a panel that serves both.

Junctions are synthetic, placed from the coordinates in the aWGS_AL_v2 gene
BED. No patient data is involved.

What is checked
---------------
  1. in_scope(): BOTH rows always apply; ANY keeps every row; AML and ALL
     keep only their own.
  2. Loader counts: the rows kept under ANY are exactly the union of those
     kept under AML and under ALL, for the dictionary, the anchors and the
     lesion targets, and no row of any table is left out under ANY.
  3. A pair listed for one disease is named under that disease's scope and
     under ANY, and not under the other disease's scope. The pairs are read
     from the dictionary, not written here: the first row of each disease
     whose two partners are single genes on the panel in different
     intervals.
  4. The command line: a panel name other than AML or ALL without
     --disease-scope is refused; AML or ALL without it still works.

Usage
-----
    python3 tests/test_disease_scope.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fusion_labels as t  # noqa: E402  (shared helpers: Panel, check)

REPO = t.REPO
ASSETS = t.ASSETS
ANNOTATOR = REPO / "bin" / "annotate_al_fusions.py"


def table_rows(name):
    with open(ASSETS / name) as fh:
        lines = [ln for ln in fh if ln.strip() and not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def test_in_scope(ann):
    print("in_scope()")
    t.check("BOTH rows apply under every scope",
            all(ann.in_scope("BOTH", s) for s in ("AML", "ALL", "ANY")))
    t.check("ANY keeps AML and ALL rows",
            ann.in_scope("AML", "ANY") and ann.in_scope("ALL", "ANY"))
    t.check("AML scope keeps AML rows and drops ALL rows",
            ann.in_scope("AML", "AML") and not ann.in_scope("ALL", "AML"))
    t.check("ALL scope keeps ALL rows and drops AML rows",
            ann.in_scope("ALL", "ALL") and not ann.in_scope("AML", "ALL"))
    t.check("scope is case-insensitive", ann.in_scope("AML", "any"))


def test_loader_counts(ann):
    print("loaders under each scope")
    dic = {s: ann.load_dictionary(ASSETS / "al_fusion_dictionary.tsv", s)
           for s in ("AML", "ALL", "ANY")}
    n_rows = len(table_rows("al_fusion_dictionary.tsv"))
    t.check(f"dictionary: ANY keeps every row ({n_rows})",
            len(dic["ANY"]) == n_rows, f"kept {len(dic['ANY'])}")
    names = {s: {(e.row["partner_a"], e.row["partner_b"], e.row["disease"])
                 for e in dic[s]} for s in dic}
    t.check("dictionary: ANY is the union of AML and ALL",
            names["ANY"] == names["AML"] | names["ALL"])
    t.check("dictionary: AML scope holds no ALL row and the reverse",
            not any(d == "ALL" for *_, d in names["AML"])
            and not any(d == "AML" for *_, d in names["ALL"]))

    anc = {s: ann.load_anchors(ASSETS / "al_fusion_anchors.tsv", s)
           for s in ("AML", "ALL", "ANY")}
    # A row marked ANY is kept only under scope ANY: it is how an anchor is
    # kept off the single-disease panels, whose output is not to change.
    with open(ASSETS / "al_fusion_anchors.tsv") as fh:
        only_any = {tok for line in fh
                    if line.split("\t")[2:3] == ["ANY"]
                    for tok in ann.norm_tokens(line.split("\t")[0])}
    t.check("anchors: ANY is the union of AML and ALL, and of the rows "
            "marked ANY",
            set(anc["ANY"]) == set(anc["AML"]) | set(anc["ALL"]) | only_any,
            f"{len(anc['ANY'])} vs "
            f"{len(set(anc['AML']) | set(anc['ALL']) | only_any)}")
    t.check("anchors: the rows marked ANY are PTK2B alone, and neither "
            "disease's panel keeps it",
            only_any == ann.norm_tokens("PTK2B")
            and not only_any & (set(anc["AML"]) | set(anc["ALL"])),
            str(sorted(only_any)))
    t.check("anchors: ANY keeps more than either disease alone",
            len(anc["ANY"]) > max(len(anc["AML"]), len(anc["ALL"])))

    les = {s: ann.load_lesion_targets(ASSETS / "al_lesion_targets.tsv", s)
           for s in ("AML", "ALL", "ANY")}
    genes = {s: {x["gene"] for x in les[s]} for s in les}
    t.check("lesion targets: ANY is the union of AML and ALL",
            genes["ANY"] == genes["AML"] | genes["ALL"] and len(genes["ANY"]) > 0)


def first_testable_pair(panel, disease):
    """First dictionary row of `disease` whose partners are two single genes
    of the gene model lying in different panel intervals, and which no row
    of the other disease or of BOTH also names."""
    rows = table_rows("al_fusion_dictionary.tsv")
    for row in rows:
        if row["disease"].strip().upper() != disease:
            continue
        a, b = row["partner_a"].strip(), row["partner_b"].strip()
        if a not in panel.genes or b not in panel.genes:
            continue
        ra = panel.ann.region_for(*panel.inside(a), panel.panel)
        rb = panel.ann.region_for(*panel.inside(b), panel.panel)
        if ra is None or rb is None or ra == rb:
            continue
        shared = [r for r in rows if r is not row
                  and {r["partner_a"].strip(), r["partner_b"].strip()} == {a, b}]
        if shared:
            continue
        return a, b
    raise SystemExit(f"test setup: no testable {disease} pair in the dictionary")


def test_pair_follows_scope(ann):
    print("a disease-specific pair is named only in its scope")
    panels = {s: t.Panel(ann, s) for s in ("AML", "ALL", "ANY")}
    for disease, other in (("AML", "ALL"), ("ALL", "AML")):
        a, b = first_testable_pair(panels["ANY"], disease)
        named = {}
        for scope, p in panels.items():
            row = p.annotate("TRA", p.inside(a), p.inside(b))
            named[scope] = row["known_pair"] != ""
        t.check(f"{a}::{b} ({disease} row) is named under scope {disease}",
                named[disease])
        t.check(f"{a}::{b} ({disease} row) is named under scope ANY",
                named["ANY"])
        t.check(f"{a}::{b} ({disease} row) is not named under scope {other}",
                not named[other])


def run_cli(panel_name, scope, vcf, out):
    cmd = [sys.executable, str(ANNOTATOR),
           "--vcf", str(vcf),
           "--panel-bed", str(ASSETS / "aWGS_AL_v2_t2t_chr.bed"),
           "--gene-model", str(ASSETS / "aWGS_AL_v2_t2t_genes_chr.bed"),
           "--cytoband-bed", str(ASSETS / "chm13v2.0_cytobands_allchrs.bed"),
           "--dictionary", str(ASSETS / "al_fusion_dictionary.tsv"),
           "--anchors", str(ASSETS / "al_fusion_anchors.tsv"),
           "--panel", panel_name, "--sample", "synthetic",
           "--output", str(out)]
    if scope:
        cmd += ["--disease-scope", scope]
    return subprocess.run(cmd, capture_output=True, text=True)


def test_command_line():
    print("command line")
    with tempfile.TemporaryDirectory() as tmp:
        vcf = Path(tmp) / "empty.vcf"
        vcf.write_text("##fileformat=VCFv4.2\n"
                       "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n")
        out = Path(tmp) / "out.tsv"
        r = run_cli("AL_v2", None, vcf, out)
        t.check("panel AL_v2 without --disease-scope is refused",
                r.returncode != 0 and "--disease-scope is required" in r.stderr,
                f"exit {r.returncode}: {r.stderr[-200:]}")
        r = run_cli("AL_v2", "ANY", vcf, out)
        t.check("panel AL_v2 with --disease-scope ANY runs",
                r.returncode == 0 and "disease scope ANY" in r.stderr,
                f"exit {r.returncode}: {r.stderr[-200:]}")
        r = run_cli("ALL", None, vcf, out)
        t.check("panel ALL without --disease-scope takes scope ALL",
                r.returncode == 0 and "disease scope ALL" in r.stderr,
                f"exit {r.returncode}: {r.stderr[-200:]}")
        r = run_cli("AL_v2", "BOTH", vcf, out)
        t.check("an unknown scope is refused", r.returncode != 0)


def main() -> int:
    ann = t.load_annotator(ANNOTATOR)
    print(f"annotator under test: {ANNOTATOR} "
          f"(version {getattr(ann, '__version__', '?')})")
    test_in_scope(ann)
    test_loader_counts(ann)
    test_pair_follows_scope(ann)
    test_command_line()
    print(f"\n{t.PASSES} passed, {len(t.FAILURES)} failed")
    for f in t.FAILURES:
        print(f"  failed: {f}")
    return 1 if t.FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
