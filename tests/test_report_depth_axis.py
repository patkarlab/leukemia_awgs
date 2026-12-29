#!/usr/bin/env python3
"""
test_report_depth_axis.py

Tests the axis of the depth in the drawings of a chromosome, of the exons of a
gene and of a stretch at true scale (bin/report_builder/assets/js/
report_drawings.js), with the rules of assets/report_drawing_rules.tsv. The
drawings are made under node from made-up values. No patient data.

  1. the lines        0, 0.5, 1, 1.5 and 2 on both sides, each with its number
                      at its own height; 0 full and strong; 0.5 on both sides
                      dotted, in a colour no other line has
  2. the lower end    -2, whatever a dot with a copy left reads; lower only for
                      dots that stand for no copy, and never below the lowest
                      end the rules allow
  3. dots outside     none is lost: each is an arrow at the edge, counted and
                      said in words
  4. allele sites     without a site there is no frame of the allele share and
                      one line says why; with a site there is the frame and no
                      such line

node is taken from REPORT_TEST_ENV/bin or from the path.

Usage
-----
  python3 tests/test_report_depth_axis.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import drawings       # noqa: E402

DRAWINGS_JS = REPO / "bin/report_builder/assets/js/report_drawings.js"
DONE = [0, 0]
RUN = """
const D = require(process.argv[1]), jobs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(jobs.map(j => {
  const v = j.v; v.rules = jobs[0].rules;
  if (j.what === 'chromosome') { v.copiesAt = () => j.copies; }
  return D[j.what](v).svg;
})));
"""
CHROM = {"name": "chrA", "length": 100000000, "centromere": [40000000, 44000000],
         "bands": [[0, 40000000, "p1", "gneg"], [40000000, 44000000, "c", "acen"], [44000000, 100000000, "q1", "gpos50"]]}
GENE = {"starts": [1000, 3000, 5000], "ends": [1200, 3200, 5200], "strand": "+", "transcript": "TX_MADE_UP.1"}


def check(name, ok, more=""):
    DONE[0 if ok else 1] += 1
    if not ok:
        print(f"  FAILED: {name}  {str(more)[:500]}")


def of(n):
    return {"n": n, "one_parent": False}


def jobs(values, copies, sites):
    """The three drawings of the same values."""
    held = [{"pos": 1100 + 10 * i, "share": s, "reads": 20} for i, s in enumerate(sites)]
    yield {"what": "chromosome", "copies": of(copies), "v": {
        "chrom": CHROM, "key": "1", "depth": [{"start": i * 1000000, "end": (i + 1) * 1000000, "value": x} for i, x in enumerate(values)],
        "sites": [{"pos": 5000000 + s["pos"], "share": s["share"]} for s in held], "segments": [], "empty": []}}
    exons = [{"n": i + 1, "bins": [{"own": x, "mates": []} for x in values[i::3]], "sites": held if i == 0 else [], "copies": of(copies), "title": "e"} for i in range(3)]
    yield {"what": "geneExons", "v": {"name": "GENE1", "gene": GENE, "exons": exons, "brackets": []}}
    yield {"what": "stretch", "v": {"name": "GENE1", "start": 900, "end": 5400, "genes": [dict(GENE, name="GENE1")], "reference": "made up",
                                    "bins": [{"start": 1000 + 100 * i, "end": 1100 + 100 * i, "own": x, "copies": of(copies)} for i, x in enumerate(values)]}}


def lines_of(svg):
    """{value: (height, stroke, dashed, width)} and {height: number} of the axis."""
    lines, numbers = {}, {}
    for tag in re.findall(r"<line[^>]*data-axis-line=[^>]*>", svg):
        at = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        lines[float(at["data-axis-line"])] = (float(at["y1"]), at["stroke"], at.get("stroke-dasharray", ""), float(at["stroke-width"]))
    for y, said in re.findall(r'<text x="[^"]*" y="([^"]*)"[^>]*data-part="axis"[^>]*>([^<]*)<', svg):
        numbers[float(y)] = said
    return lines, numbers


def outside(svg):
    return sum(int(n) for n in re.findall(r'data-outside="[^"]*"[^>]*data-n="(\d+)"', svg))


def inside(svg):
    return sum(int(n) for n in re.findall(r'data-marks="(?:depth|bins)"[^>]*data-n="(\d+)"', svg))


def main():
    rules = drawings.read_rules(REPO / "assets")
    env = os.environ.get("REPORT_TEST_ENV", "")
    node = next((str(p) for p in ([Path(env) / "bin/node"] if env else []) if p.is_file()), None) or shutil.which("node")
    check("node is there (REPORT_TEST_ENV, or node on the path)", node is not None)
    usual = [0.1, -0.2, 0.0, 0.4, -0.6, 0.2, 0.3, -0.1, 0.05]
    cases = {"usual": (usual, 2, [0.5, 0.45]), "low with a copy left": (usual + [-3.4, -2.2, 2.6], 1, []),
             "no copy": (usual + [-3.4, -2.2], 0, []), "no copy, far below": (usual + [-9.0], 0, [])}
    asked = [dict(j, rules=rules, case=name) for name, given in cases.items() for j in jobs(*given)]
    ran = subprocess.run([node or "node", "-e", RUN, str(DRAWINGS_JS)], input=json.dumps(asked), capture_output=True, text=True)
    check("the drawings are made under node", ran.returncode == 0, ran.stderr[-500:])
    if ran.returncode:
        return finish()
    ends = {"usual": -2, "low with a copy left": -2, "no copy": -3.5, "no copy, far below": rules["axis_lowest"]}
    beyond = {"usual": 0, "low with a copy left": 3, "no copy": 0, "no copy, far below": 1}
    for job, svg in zip(asked, json.loads(ran.stdout)):
        name, (lines, numbers) = f"{job['case']}, {job['what']}", lines_of(svg)
        want = [i * 0.5 for i in range(int(ends[job["case"]] * 2), 5)]
        check(f"1 {name}: a line at each half, from {ends[job['case']]} to 2", sorted(lines) == want, sorted(lines))
        said = {v: numbers.get(round(y + 4, 1)) for v, (y, *_r) in lines.items()}
        check(f"1 {name}: each with its number", said == {v: ("+" if v > 0 else "") + f"{v:g}" for v in lines}, said)
        heights = [lines[v][0] for v in sorted(lines)]
        steps = {round(a - b, 1) for a, b in zip(heights, heights[1:])}
        check(f"1 {name}: at even steps that leave room for the numbers", max(steps) - min(steps) <= 0.11 and min(steps) >= 11, steps)
        check(f"1 {name}: 0 is full and the strongest", lines[0.0][2] == "" and lines[0.0][3] > max(lines[v][3] for v in lines if abs(v) not in (0, 0.5)), lines[0.0])
        dotted = {v for v in lines if lines[v][2]}
        check(f"1 {name}: 0.5 on both sides dotted, in a colour of its own", dotted == {-0.5, 0.5} and lines[0.5][1] == lines[-0.5][1]
              and lines[0.5][1] not in {lines[v][1] for v in lines if v not in dotted}, dotted)
        n = len(cases[job["case"]][0])
        check(f"3 {name}: every dot is drawn, {beyond[job['case']]} of them at the edge", (inside(svg), outside(svg)) == (n - beyond[job["case"]], beyond[job["case"]]), (inside(svg), outside(svg)))
        check(f"3 {name}: and said", ('data-part="outside"' in svg) == (beyond[job["case"]] > 0))
        if job["what"] == "stretch":
            continue
        sites = bool(cases[job["case"]][2])
        told = rules["label"]["no_sites_chromosome" if job["what"] == "chromosome" else "no_sites_gene"]
        check(f"4 {name}: the share of the alleles has a frame only where a site is", ('data-marks="sites"' in svg, told in svg) == (sites, not sites))
        check(f"4 {name}: one line says that there is none", svg.count('data-part="no-sites"') == (0 if sites else 1))
    return finish()


def finish():
    print(f"{DONE[0]} passed, {DONE[1]} failed")
    return 1 if DONE[1] else 0


if __name__ == "__main__":
    sys.exit(main())
