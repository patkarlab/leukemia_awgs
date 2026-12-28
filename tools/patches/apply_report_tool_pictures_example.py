#!/usr/bin/env python3
"""
The constructed example: made-up values of the methylation tool, and the picture of the part
that shows them. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "tools/make_report_example.py": [
        ('''import zlib
''',
         '''import zlib
from array import array
'''),
        ('''    return {cells[0]: cells[1] for cells in lines[1:]}


''',
         r'''    return {cells[0]: cells[1] for cells in lines[1:]}


def read_table(path):
    """[{column: cell}] of a table of the repository's rules."""
    with open(path) as fh:
        lines = [line.rstrip("\n").split("\t") for line in fh if line.strip() and not line.startswith("#")]
    return [dict(zip(lines[0], cells)) for cells in lines[1:]]


'''),
        (r'''            f"<title>{title}</title></head>\n<body><h1>{title}</h1>{body}</body></html>\n")


''',
         r'''            f"<title>{title}</title></head>\n<body><h1>{title}</h1>{body}</body></html>\n")


def packed(kind, values):
    return base64.b64encode(array(kind, values).tobytes()).decode()


def tool_figures():
    """The values behind the pictures of the multiome tool, under the names its page
    has them (window.__REPORT_DATA): made up by a formula, no case behind any. The
    markers are those of the first plots of report_flow_plots.tsv, whatever they are."""
    def wave(i, j, size):
        return size * math.sin(1.7 * i + 0.61 * j + 0.013 * i * j)
    n = 90
    genes = [f"GENE{i}" for i in range(1, 21)]
    means, sds = [round(3 + wave(i, 1, 2), 4) for i in range(20)], [round(1 + 0.02 * i, 4) for i in range(20)]
    scores = {key: [round(wave(c, turn, 1.4) + 0.004 * c, 4) for c in range(n)] for turn, key in enumerate(("MADEUP_SCORE_1", "MADEUP_SCORE_2"), 3)}
    cells = [max(-127, min(127, round(30 * (wave(i, c, 1.6) + (0.9 if i % 3 else -0.9) * scores["MADEUP_SCORE_1"][c])))) for i in range(20) for c in range(n)]
    signatures = {}
    for number, key in enumerate(scores):
        own = genes[number * 4:number * 4 + 12]
        signatures[key] = {
            "key": key, "label": f"Made-up signature {number + 1}", "applicable": True, "ref_lineage": "MADEUP_LINEAGE_1", "ref_n": n,
            "sample_score": (0.9, -2.5)[number], "sample_pct": (81.1, 0.0)[number], "cut_minus1_sd": -1.0, "cut_plus1_sd": 1.0,
            "genes": [{"gene": g, "weight": 1.0, "direction": "+" if i % 3 else "-", "sample_log2tpm1": None if i == 5 else round(means[genes.index(g)] + wave(i, 7, 2.4), 4)}
                      for i, g in enumerate(own)] + [{"gene": "GENE_NOT_IN_COHORT", "weight": 1.0, "direction": "-", "sample_log2tpm1": 1.0}]}
    regions = [f"MADEUP_REGION_{i}" for i in range(1, 9)]
    shares = [round(0.45 + wave(c, 11, 0.3), 4) for c in range(n)]
    signatures["MADEUP_REGIONS"] = {
        "key": "MADEUP_REGIONS", "label": "Made-up signature of regions", "kind": "jung84_regions", "applicable": True, "has_region_values": True,
        "ref_lineage": "MADEUP_LINEAGE_1", "ref_n": n, "sample_score": 0.52, "sample_pct": 66.7,
        "regions": [{"region_id": name, "gene": genes[i], "label": genes[i] + (" (R1)" if i == 2 else ""), "direction": "+" if i % 2 else "-",
                     "sample_value": None if i == 4 else round(0.5 + wave(i, 3, 0.45), 4), "has_read": i != 4} for i, name in enumerate(regions)],
        "jung84_ref": {"n_cases": n, "scores_f32_b64": packed("f", shares), "region_ids": regions, "beta_scale": 10000, "missing_sentinel": 65535,
                       "beta_u16_b64": packed("H", [65535 if (i * c) % 41 == 40 else round(10000 * (0.5 + wave(i, c, 0.45))) for i in range(8) for c in range(n)])}}
    signatures["MADEUP_OTHER"] = {"key": "MADEUP_OTHER", "label": "Made-up signature of another lineage", "applicable": False, "ref_lineage": "MADEUP_LINEAGE_2",
                                  "sample_score": 0.4, "sample_pct": 60.0, "genes": []}
    pairs = [row for row in read_table(REPO / "assets" / "report_flow_plots.tsv") if row["tube"] in ("stem", "b")]
    names = {}
    for row in pairs:
        names.setdefault(row["gene_x"], row["name_x"])
        names.setdefault(row["gene_y"], row["name_y"])
    markers = []
    for i, (gene, name) in enumerate(names.items()):
        value, bound = round(4 + wave(i, 2, 3.4), 2), round(3.2 + wave(i, 5, 0.8), 2)
        state = {2: "borderline", 4: "not for the lineage", 6: "no line", 8: "by method", 10: "no call"}.get(i)
        markers.append({
            "cd": name, "gene": gene, "sym": gene, "g7": f"Made-up group {i % 4 + 1}", "plot_genes": [gene], "sd": 0.35,
            "l2": round(bound + 0.3, 2) if state == "borderline" else None if state == "by method" else value, "nb": None if state == "no line" else bound, "biaxial_nb": None if state == "no line" else bound,
            "default_not_assessed": state == "not for the lineage", "not_assessed_by_method": state == "by method", "plot_axis_only": False, "is_entity_pointer": False,
            "summary_continuous_only": False, "no_line_reading": False, "no_call_allowed": state == "no call", "blast_level_used": "MADEUP_NOT_FOR_THE_REPORT",
            "ref_q": {"gene": gene, "q10": 0.6, "q25": 1.4, "q50": round(3 + wave(i, 1, 1), 2), "q75": 5.6, "q90": 7.1}})
    ellipses = {gene: {"b": [-0.8, 10.4], "lin": {name: [round(4.5 + wave(i, j, 3), 2), round(1 + 0.1 * j, 2)] for j, name in enumerate(("AML", "BALL", "TALL", "MPAL"))}}
                for i, gene in enumerate(names)}
    codes = [i % 3 for i in range(150)]
    places = [round(100 * (2.2 * math.cos(2.1 * code + plane) * (1 if axis else -1) + wave(i, 3 * plane + axis, 0.8)))
              for i, code in enumerate(codes) for plane in range(3) for axis in range(2)]
    territories = [{"idx": k, "name": f"Made-up group of cases {k + 1}", "short": f"Group {k + 1}", "color": colour, "edge": colour, "n": 50, "noLabel": k == 2}
                   for k, colour in enumerate(("#b45309", "#0284c7", "#7c3aed"))]
    planes = [f"plane{k}" for k in (1, 2, 3)]
    return {
        "sample": {"qc": {"passed": True}, "defaultTubeId": "b", "statedBlastPct": "MADEUP_NOT_FOR_THE_REPORT"},
        "sig_detail": {"sample_id": CASE, "eff_lineage": "MADEUP_LINEAGE_1", "signatures": signatures, "cohorts": {"MADEUP_LINEAGE_1": {
            "n_cases": n, "genes": genes, "gene_means": means, "gene_sds": sds, "z_scale": 30.0, "z_int8_b64": packed("b", cells),
            "sig_scores_f32_b64": {key: packed("f", held) for key, held in scores.items()}}}},
        "vipt": markers, "ellipses": ellipses,
        "vip_ref_map": {
            "nRef": len(codes), "coordsI16B64": packed("h", places), "codesU8B64": base64.b64encode(bytes(codes)).decode(), "territories": territories,
            "ellipses": {plane: [{"idx": k, "cx": round(-2.2 * math.cos(2.1 * k + p), 2), "cy": round(2.2 * math.cos(2.1 * k + p), 2), "rx": 1.1, "ry": 0.9, "ang": 20 * k} for k in range(3)]
                         for p, plane in enumerate(planes)},
            "planesMeta": [{"id": plane, "title": f"Made-up plane {k + 1}", "xLabel": "Made-up axis 1", "yLabel": "Made-up axis 2", "xLim": [-4, 4], "yLim": [-4, 4],
                            "focusIdx": [0, 1, 2] if k != 1 else [0, 1]} for k, plane in enumerate(planes)]},
        "vip_placement": {"available": True, "qcFailed": False, "withheldLowBlast": False, "planes": {plane: [0.8 - k, 1.1] for k, plane in enumerate(planes)},
                          "planeDisplay": {plane: {"muted": k == 2} for k, plane in enumerate(planes)}}}


'''),
        ('''        (folder / f"{CASE}.{page}.html").write_text(tool_page(
            f"Made-up page of the add-on {addon}", [made, "The report shows this page whole, in a frame of the tab."], batch))
''',
         '''        shown = tool_page(f"Made-up page of the add-on {addon}", [made, "The report shows this page whole, in a frame of the tab."], batch)
        if batch:                     # the values of its pictures, as the page of the tool carries them
            shown = shown.replace("</body>", f"<script>window.__REPORT_DATA = {json.dumps(tool_figures(), sort_keys=True)};</script></body>")
        (folder / f"{CASE}.{page}.html").write_text(shown)
'''),
    ],
    "tools/report_pictures.py": [
        ('''                    and a region that has no gene
''',
         '''                    and a region that has no gene
  methylation_pictures.png
                    the pictures of the methylation tool, drawn by the report
'''),
        ('''          ("copy_number_region.png", "a region without a gene, at true scale by its bins"))
''',
         '''          ("copy_number_region.png", "a region without a gene, at true scale by its bins"))
TOOL = ("methylation_pictures.png", "the pictures of the methylation tool, drawn by the report from its values (all made up)")
'''),
        ('''    out += LEVELS
''',
         '''    out += LEVELS
    if manifest.get("tool_pictures"):
        out.append(TOOL)
'''),
        ('''    return {"gene": gene, "exon": sum(exons) // len(exons), "region": next(n for n in placed if n not in genes),
''',
         '''    tool = next(([t["id"], p["id"]] for t in manifest["tabs"] for p in t["parts"] if ["panel", "tool_pictures"] in p["items"]), None)
    return {"tool": tool if manifest.get("tool_pictures") else None, "gene": gene, "exon": sum(exons) // len(exons), "region": next(n for n in placed if n not in genes),
'''),
        ('''        panel("gene", "copy_number").screenshot(path=str(out_dir / LEVELS[2][0]))
''',
         '''        panel("gene", "copy_number").screenshot(path=str(out_dir / LEVELS[2][0]))

        # ---- the pictures of the methylation tool ------------------------------
        if plan["tool"]:
            page.evaluate("([t, p]) => window.REPORT_PAGE.showTab(t, p)", plan["tool"])
            page.wait_for_selector(".cr-tool svg")
            page.wait_for_timeout(900)
            # the head of the page stays in view when it is scrolled: not over a picture
            page.evaluate("() => { document.querySelector('.cr-header').style.position = 'static'; }")
            panel("tool_pictures", plan["tool"][0]).screenshot(path=str(out_dir / TOOL[0]))
            page.evaluate("() => { document.querySelector('.cr-header').style.position = ''; }")
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the methylation pictures in the constructed example", ".the methylation pictures in the constructed example.bak", EDITS))
