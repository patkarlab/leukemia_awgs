#!/usr/bin/env python3
"""
test_named_pairs_on_panel.py

Synthetic junctions through the annotation, for every panel of the present: each pair the fusion
dictionary of the panel names, whose two genes both lie on it, gets a break in each gene, and the
row the annotation writes must carry the name and the tier of the pair. The positions are read
from the panel files and none is typed here, nor is any pair. A panel whose folder is not on this
machine is skipped, and the line says so.

What a junction looks like follows from its name, as the annotation reads it (name_call_kinds,
expected_junction): between two chromosomes, or a deletion, a duplication or an inversion.
"""

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import annotate_al_fusions as ann      # noqa: E402

STRANDS = {"DEL": "+-", "DUP": "-+", "INV": "++"}
CONFIG = (REPO / "nextflow.config").read_text()
PASSES, FAILURES, SKIPPED = 0, [], []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])
        print("FAIL", FAILURES[-1])


def shared(param):
    """The table the run names where a panel has none of its own."""
    return Path(re.search(rf"^\s+{param}\s*=\s*[\"'](.+?)[\"']", CONFIG, re.M).group(1).replace("${projectDir}", str(REPO)))


def places(partner, regions, model):
    """[(chromosome, position)] of a partner: inside a feature of that name, at the places where
    the feature is the one a break is named after and the panel reads it, spread over it."""
    tokens, found = ann.norm_tokens(partner), []
    for reg in model:
        if not tokens & ann.norm_tokens(reg.name):
            continue
        step = max((reg.end - reg.start) // 40, 1)
        for pos in range(reg.start + step // 2 + 1, reg.end, step):
            named = ann.gene_for(reg.chrom, pos, model)
            if named and tokens & ann.norm_tokens(named) and ann.region_for(reg.chrom, pos, regions):
                found.append((reg.chrom, pos))
    return found


def middle(found):
    return found[len(found) // 2]


def break_of(entry, panel, regions, model):
    """(chrom, pos, kind, chrom, pos) of a junction as the row describes it, or None where one of
    its partners is not on the panel."""
    row = entry.row
    a, b = (places(row[side], regions, model) for side in ("partner_a", "partner_b"))
    if not a or not b:
        return None
    kinds = ann.name_call_kinds(row["name"]) or ann.expected_kinds(ann.expected_for(row, panel)) or set()
    if "INTER" not in kinds and {c for c, _p in a} & {c for c, _p in b}:
        both = sorted({c for c, _p in a} & {c for c, _p in b})[0]
        a, b = [x for x in a if x[0] == both], [x for x in b if x[0] == both]
        kind = next((k for k in STRANDS if k in kinds), "DEL")
        if int(row.get("min_span_bp") or 0):             # the widest the two genes allow
            ends = [(x, y) for x in (a[0], a[-1]) for y in (b[0], b[-1])]
            one, two = max(ends, key=lambda e: abs(e[0][1] - e[1][1]))
        else:
            one, two = middle(a), middle(b)
        one, two = sorted((one, two), key=lambda x: x[1])
        return *one, kind, *two
    apart = [(x, y) for x in (middle(a), a[0], a[-1]) for y in (middle(b), b[0], b[-1]) if x[0] != y[0]]
    if not apart:
        return *middle(a), "DEL", *middle(b)
    return *apart[0][0], "INTER", *apart[0][1]


def record(n, junction):
    chrom, pos, kind, other, end = junction
    common = "SUPP_VEC=1110;SUPP=3;CIPOS=0,0;CIEND=0,0"
    if kind == "INTER":
        return f"{chrom}\t{pos}\tpair{n}\tN\tN[{other}:{end}[\t60\tPASS\tSVTYPE=TRA;CHR2={other};END={end};STRANDS=+-;{common}\tGT:DV\t0/1:9\n"
    return f"{chrom}\t{pos}\tpair{n}\tN\t<{kind}>\t60\tPASS\tSVTYPE={kind};CHR2={other};END={end};STRANDS={STRANDS[kind]};SVLEN={end - pos};{common}\tGT:DV\t0/1:9\n"


def run(panel, tmp):
    def of(key, param):
        return panel_blocks.path(panel, key) or shared(param)
    dictionary, bed, model_bed = of("fusion_dictionary", "al_fusion_dict"), panel_blocks.path(panel, "t2t_chr"), panel_blocks.path(panel, "gene_model_t2t")
    scope = panel_blocks.value(panel, "disease_scope").strip("'")
    regions, model = ann.load_panel(bed), ann.load_gene_model(model_bed)
    entries = ann.load_dictionary(dictionary, scope)
    vcf, out, wanted = tmp / f"{panel}.vcf", tmp / f"{panel}.tsv", {}
    lines = ["##fileformat=VCFv4.2\n", "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tsynthetic\n"]
    for n, entry in enumerate(entries):
        junction = break_of(entry, panel, regions, model)
        if junction:
            wanted[f"pair{n}"] = entry.row
            lines.append(record(n, junction))
    vcf.write_text("".join(lines))
    command = [sys.executable, str(REPO / "bin" / "annotate_al_fusions.py"), "--vcf", vcf, "--panel-bed", bed, "--gene-model", model_bed, "--cytoband-bed", shared("cytoband_bed_t2t"),
               "--dictionary", dictionary, "--anchors", of("fusion_anchors", "al_fusion_anchors"), "--panel", panel, "--disease-scope", scope, "--sample", "synthetic",
               "--anchor-windows", panel_blocks.path(panel, "anchor_windows"), "--evidence-rules", panel_blocks.path(panel, "evidence_rules"), "--output", out]
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    check(f"{panel}: the annotation ran", done.returncode == 0, done.stderr[-500:])
    if done.returncode:
        return
    with open(out) as fh:
        got = {r["sv_id"]: r for r in csv.DictReader(fh, delimiter="\t")}
    check(f"{panel}: there are pairs with both genes on it", len(wanted) > 0)
    for key, row in wanted.items():
        pair, r = f"{panel}: {row['partner_a']} with {row['partner_b']}, {row['name']}", got.get(key)
        tiers = {row["tier"], (row.get("tier_with") or "").strip() or row["tier"]}
        check(pair, r is not None and r["known_pair"] == row["name"] and r["tier"] in tiers and r["match_quality"] == "full" and r["reportable"] == "yes",
              r and {k: r[k] for k in ("known_pair", "tier", "match_quality", "gene_a", "gene_b", "sv_type")})
    print(f"{panel}: {len(wanted)} of {len(entries)} named pairs have both genes on the panel")


def main():
    with tempfile.TemporaryDirectory(prefix="named_pairs_") as folder:
        for panel in panel_blocks.present():
            if panel_blocks.here(panel):
                run(panel, Path(folder))
            else:
                print(f"{panel}: its folder is not on this machine; skipped")
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
