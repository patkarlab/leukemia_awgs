#!/usr/bin/env python3
"""
test_report_drawing_data.py

What the drawings of the report are drawn from: the models of the events
(bin/report_builder/event_drawings.py), the files of the drawing data
(bin/report_builder/drawings.py) and the rules table
(assets/report_drawing_rules.tsv). Every gene, exon and record is made up.

  1. orientation   both junctions of an exchange; an end the record states the
                   other way round; callers of both pairs, or a record that
                   says its callers differ: not settled; a caller that leaves
                   open which it saw; no caller that states one
  2. joined gene   on both strands, for each pair of signs; both ends keep the
                   start, or the end: none, with the reason; a break in an exon
                   cuts it; the reciprocal junction
  3. frame         kept and lost, counted by hand; nothing where a break lies
                   in an exon, an exon is not coding, or a coding sequence is
                   no whole number of codons
  4. one chromosome  exons missing, repeated, turned; two genes joined by a
                   loss; an insertion; signs that do not fit the type
  5. partners      an element, a band, a gene at a distance: no joined gene and
                   the distance of the table; more than two places
  6. the files     bins and sites as the source gives them, steps and units
                   undone; the grid holds every site; no place of one reference
                   under the other; a chromosome that is not known
  7. the rules     a colour, a rule or a state that is not known stops it
  8. the assets    the repository's rules are read; every word the page asks
                   for is there
  9. stumps        a transcript placed by its sequence: the exon of which the
                   reference holds a part only, which end that is where the
                   coding sequence settles it, and the words of the drawing
"""

import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin")]
import drawings  # noqa: E402
import event_drawings as ed  # noqa: E402

PASSES, FAILURES = 0, []
RULES = drawings.read_rules(REPO / "assets")
WORDS = RULES["word"]
CALLERS = ["orientation_one", "orientation_two"]


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:500]}")


# gene: chromosome, strand, exons on the reference, coding ends. The exons of a
# gene are 90 bases long and coding from the middle of the first to the middle
# of the last, which makes a whole number of codons; NF is one base longer.
def gene(name, chrom, strand, start, count=6, size=90, gap=910, coding=True):
    exons = [(start + n * (size + gap), start + n * (size + gap) + size) for n in range(count)]
    order = exons if strand == "+" else exons[::-1]
    return "\t".join(map(str, (chrom, exons[0][0], exons[-1][1], strand, name, f"TX_{name}", "made up", count,
                               ",".join(str(a) for a, _ in order), ",".join(str(b) for _, b in order),
                               exons[0][0] + 45 if coding else "none", exons[-1][1] - 45 if coding else "none")))


HEAD = "chrom\tstart\tend\tstrand\tgene\ttranscript\tbasis\texons\texon_starts\texon_ends\tcoding_start\tcoding_end"
GENES = [gene("PLUS", "chr1", "+", 10000), gene("MINUS", "chr2", "-", 20000), gene("OTHER", "chr2", "+", 60000),
         gene("NEXT", "chr1", "+", 40000), gene("ODD", "chr3", "+", 10000, size=91), gene("SILENT", "chr3", "+", 40000, coding=False)]


def record(kind, a, b, one="", two="", swapped=False, reads=9, **cells):
    ends = {"a": b, "b": a} if swapped else {"a": a, "b": b}
    held = {"sv_type": kind, "support_reads": str(reads), "orientation_one": one, "orientation_two": two, "anchor": "",
            "anchor_class": "", "caller_orientations_agree": "yes"}
    for side, (chrom, pos, label, source) in ends.items():
        held.update({f"chrom_{side}": chrom, f"pos_{side}": str(pos), f"gene_{side}": label, f"gene_{side}_source": source,
                     f"band_{side}": "band"})
    held.update(cells)
    return {"cells": held, "swapped": swapped, "a": (a[0], a[1]), "b": (b[0], b[1])}


def model(records, exons):
    return ed.event_model("KEY", "name", records, CALLERS, exons, RULES, WORDS, "t2t")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "exons.tsv").write_text("# made up\n" + HEAD + "\n" + "\n".join(GENES) + "\n")
        ex = ed.Exons(tmp / "exons.tsv")
        plus3 = ("chr1", 12500, "PLUS", "panel")         # after exon 3 of PLUS
        minus = ("chr2", 22500, "MINUS", "panel")        # on the reverse strand: after exon 3, before exon 4
        other2 = ("chr2", 61500, "OTHER", "panel")       # after exon 2 of OTHER

        # ---- 1
        m = model([record("TRA", plus3, other2, "+-"), record("TRA", plus3, other2, "-+", reads=3)], ex)
        check("1 both junctions of an exchange, the one with more reads first",
              m["settled"] and [j["signs"] for j in m["junctions"]] == ["+-", "-+"], m)
        m = model([record("TRA", plus3, other2, "-+", swapped=True)], ex)
        check("1 an end stated the other way round is turned", [j["signs"] for j in m["junctions"]] == ["+-"], m["junctions"])
        for name, records in (("callers of both pairs", [record("TRA", plus3, other2, "+-", "++")]),
                              ("a record that says its callers differ",
                               [record("TRA", plus3, other2, "+-", caller_orientations_agree="no")])):
            m = model(records, ex)
            check(f"1 {name}: only the breaks", not m["settled"] and not m["junctions"] and m["why"] == WORDS["callers_disagree"]
                  and len(m["ends"]) == 2, m)
        m = model([record("TRA", plus3, other2, "one strand (+- or -+)")], ex)
        check("1 which of two is left open", not m["settled"] and m["why"] == WORDS["orientation_open"])
        m = model([record("TRA", plus3, other2, "one strand (+- or -+)", "-+")], ex)
        check("1 a second caller settles it", m["settled"] and [j["signs"] for j in m["junctions"]] == ["-+"])
        m = model([record("TRA", plus3, other2, "caller not in the row")], ex)
        check("1 no caller states one", not m["settled"] and m["why"] == WORDS["orientation_none"])

        # ---- 2: + keeps what lies before the break, - what lies after it
        def joined(sign, a, b):
            return model([record("TRA", a, b, sign)], ex)["junctions"][0].get("joined")
        j = joined("+-", plus3, other2)
        check("2 both on the forward strand", (j["five"]["gene"], j["five"]["exon"], j["three"]["gene"], j["three"]["exon"])
              == ("PLUS", 3, "OTHER", 3), j)
        j = joined("-+", plus3, other2)
        check("2 the reciprocal junction", (j["five"]["gene"], j["five"]["exon"], j["three"]["gene"], j["three"]["exon"])
              == ("OTHER", 2, "PLUS", 4), j)
        j = joined("++", plus3, minus)
        check("2 the reverse strand keeps its end before the break", (j["five"]["gene"], j["five"]["exon"], j["three"]["gene"],
              j["three"]["exon"]) == ("PLUS", 3, "MINUS", 4), j)
        check("2 both keep the start", joined("+-", plus3, minus) == {"why": WORDS["both_keep_start"]}, joined("+-", plus3, minus))
        check("2 both keep the end", joined("-+", plus3, minus) == {"why": WORDS["both_keep_end"]})
        j = joined("+-", ("chr1", 12050, "PLUS", "panel"), other2)
        check("2 a break in an exon cuts it, and nothing is said of the frame", j["five"]["cut"] and j["five"]["exon"] == 3 and "frame" not in j, j)

        # ---- 3: before exon n of a gene stand 45 + 90 (n - 2) coding bases: always a whole number of codons
        check("3 kept", joined("+-", plus3, other2).get("frame") == "kept")
        first, second = ex.of("PLUS", "chr1"), ed.Transcript(dict(zip(HEAD.split("\t"), gene("SHIFT", "chr2", "+", 0, size=91).split("\t"))))
        second.coding = (44, second.coding[1])          # 47 + 91 k coding bases; the whole is 6 x 91 - 44 - 45 = 457
        check("3 nothing where a coding sequence is no whole number of codons", ed.frame_of(first, 3, second, 3) is None)
        second.coding = (45, second.exons[-1][1] - 45)  # 46 + 4 x 91 + 46 = 456, a multiple of three
        check("3 lost: 45 + 2 x 90 bases before, 46 + 91 before the other", sum(second.coding_bases()) % 3 == 0
              and ed.frame_of(first, 3, second, 3) == ("kept" if 137 % 3 == 225 % 3 else "lost") == "lost", second.coding_bases())
        j = joined("+-", plus3, ("chr3", 42500, "SILENT", "panel"))
        check("3 nothing for a gene without coding sequence", "five" in j and "frame" not in j, j)

        # ---- 4
        def within(kind, sign, a, b, label="PLUS"):
            return model([record(kind, ("chr1", a, label, "panel"), ("chr1", b, label, "panel"), sign, sv_len="77")], ex)
        m = within("DEL", "+-", 11500, 13500)
        check("4 exons missing, with the frame", m["stretch"]["inside"] == {"gene": "PLUS", "exons": [3, 4], "of": 6, "frame": "kept"}, m)
        m = within("DUP", "-+", 11500, 13500)
        check("4 exons repeated, nothing said of the frame", m["kind"] == "duplication" and m["stretch"]["inside"] == {"gene": "PLUS", "exons": [3, 4], "of": 6})
        m = within("INV", "++; --", 11500, 13500)
        check("4 both junctions of an inversion", m["both_junctions"] and m["kind"] == "inversion", m)
        check("4 one junction of an inversion", within("INV", "++", 11500, 13500)["both_junctions"] is False)
        m = model([record("DEL", plus3, ("chr1", 41500, "NEXT", "panel"), "+-")], ex)
        j = m["junctions"][0]["joined"]
        check("4 two genes joined by a loss", (j["five"]["gene"], j["five"]["exon"], j["three"]["gene"], j["three"]["exon"])
              == ("PLUS", 3, "NEXT", 3), m)
        m = within("INS", "no orientation (insertion)", 12500, 12500)
        check("4 an insertion has its length and no junction", m["kind"] == "insertion" and m["length"] == "77" and not m["junctions"])
        check("4 signs that do not fit the type", not within("DEL", "++", 11500, 13500)["settled"])
        check("4 a type that is not known", within("BND", "+-", 11500, 13500)["why"] == WORDS["type_unknown"])

        # ---- 5
        far = ("chr1", 19000, "PLUS", "panel")
        m = model([record("TRA", far, ("chr2", 90000, "2q1", "cytoband"), "+-", anchor="PLUS", anchor_class="enhancer_hijack")], ex)
        check("5 an element and a place without a gene", m["element"] and "joined" not in m["junctions"][0]
              and m["ends"][0]["distance"] == 19000 - 15090 and m["ends"][1]["gene"] is None, m)
        m = model([record("TRA", plus3, other2, "+-", anchor="PLUS", anchor_class="enhancer_hijack")], ex)
        check("5 the class of an element inside two genes: still no joined gene", m["element"] and "joined" not in m["junctions"][0])
        m = model([record("TRA", plus3, other2, "+-"), record("TRA", plus3, ("chr3", 10500, "ODD", "panel"), "+-")], ex)
        check("5 more than two places", not m["settled"] and m["why"] == WORDS["more_partners"] and len(m["ends"]) == 3, m)

        # ---- 6
        (tmp / "bands.bed").write_text("chr1\t0\t40000\tp1\tgneg\nchr1\t40000\t45000\tp1\tacen\nchr1\t45000\t50000\tq1\tacen\n"
                                       "chr1\t50000\t100000\tq1\tgpos50\nchrM\t0\t16000\tnone\tgneg\n")
        (tmp / "regions.bed").write_text("chr1\t9000\t16000\tPLUS\nchrM\t1\t5\tELSE\n")
        (tmp / "sites.tsv").write_text("chrom\tpos\tref_reads\talt_reads\talt_share_corrected\nchr1\t300\t9\t9\t0.5000\n"
                                       "chr1\t100\t9\t9\t0.4871\nchr1\t99999\t0\t9\t1.0000\n")
        with gzip.open(tmp / "bins.tsv.gz", "wt") as fh:
            fh.write("region\tchrom\tstart\tend\tdepth\tcovered\tdepth_over_autosomal_median\tlog2_own\tlog2_reference_adjusted\t"
                     "run_mate_1\nPLUS\tchr1\t10000\t11000\t9\tyes\t1\t-0.1234\t0.5\t0.9\nPLUS\tchr1\t11000\t11500\t9\tyes\t1\tnot assessed\t0.5\t0.9\n")
        inputs = {"cn_track_on_target": [tmp / "sites.tsv"], "gene_bins": [tmp / "bins.tsv.gz"]}
        rule_files = {}
        for files in drawings.REFERENCES.values():
            rule_files.update({files["bands"]: tmp / "bands.bed", files["regions"]: tmp / "regions.bed", files["exons"]: tmp / "exons.tsv"})

        class Settings:
            assets = REPO / "assets"
        entry, files = drawings.make(Settings, inputs, {}, rule_files, "CASE")
        payload = files["chr1.js"][1]
        places = [sum(payload["sites"]["pos"][:n + 1]) for n in range(len(payload["sites"]["pos"]))]
        check("6 every site in the order of places, as the source gives it",
              list(zip(places, payload["sites"]["share"])) == [(100, 4871), (300, 5000), (99999, 10000)], payload["sites"])
        region = payload["bins"]["PLUS"]
        check("6 the bins, a cell that is no number is null", region["own"] == [-1234, None] and region["start"] == [10000, 1000]
              and region["size"] == [1000, 500] and region["mates"] == [[9000, 9000]], region)
        grid = files["base.js"][1]["sites"]
        points = list(zip(grid["columns"]["chr1"][::2], grid["columns"]["chr1"][1::2]))
        check("6 the grid holds every site", points == sorted({((p - 1) // grid["step"], round(v * grid["levels"] / 10000))
              for p, v in ((100, 4871), (300, 5000), (99999, 10000))}), (points, grid["step"]))
        check("6 a sequence without a centromere is no chromosome, and its region is left out",
              [c["name"] for c in files["base.js"][1]["references"]["t2t"]] == ["chr1"]
              and [r["name"] for r in files["base.js"][1]["regions"]] == ["PLUS"])
        entry2, _ = drawings.make(Settings, inputs, {}, {k: v for k, v in rule_files.items() if "exons_t2t" not in k}, "CASE")
        check("6 a reference file that was not handed over is named", entry2["status"] == "not run"
              and entry2["missing"] == [{"reference": "t2t", "files": ["transcript_exons_t2t"]}], entry2["missing"])
        text = drawings.file_text(*files["base.js"])
        check("6 the file is one call of the page", text.startswith(drawings.CALL) and json.loads(text[text.index(",") + 1:-3]) is not None)

        # ---- 7
        rows = (REPO / "assets" / drawings.RULES_FILE).read_text()
        for name, old, new in (("a colour", "copies.3\t#d97706", "copies.3\torange"), ("a colour that is missing", "copies.not settled\t", "copies.unsettled\t"), ("a state", "call.GAIN\tgain", "call.GAIN\tmore"),
                               ("a rule", "genes_named\t24", "genes_shown\t24"), ("a rule listed twice", "genes_named\t24\t", "genes_named\t24\tx\ngenes_named\t24\t")):
            (tmp / "assets").mkdir(exist_ok=True)
            assert old in rows
            (tmp / "assets" / drawings.RULES_FILE).write_text(rows.replace(old, new, 1))
            try:
                drawings.read_rules(tmp / "assets")
                check(f"7 {name} stops it", False)
            except drawings.DrawingError:
                check(f"7 {name} stops it", True)
        check("7 a folder without the table has no drawings", drawings.read_rules(tmp) is None)

        # ---- 9
        def told(strand, coding, stump, placed="placed by sequence; made up", stump_coding=("none", "none")):
            """The stumps of a transcript of two exons, the second of 1,000 bases on the other reference."""
            whole = [(5000, 5100), (1000, 2000)] if strand == "-" else [(1000, 1100), (3000, 4000)]
            rows = [(whole, "made up", coding), ([whole[0], stump], placed, stump_coding)]
            tables = []
            for n, (held, basis, ends) in enumerate(rows):
                low, high = min(a for a, _ in held), max(b for _, b in held)
                (tmp / f"stump{n}.tsv").write_text(HEAD + "\n" + "\t".join(map(str, (
                    "chrX", low, high, strand, "STUMP", "TX_S.1", basis, 2, ",".join(str(a) for a, _ in held),
                    ",".join(str(b) for _, b in held), *ends))) + "\n")
                tables.append(ed.Exons(tmp / f"stump{n}.tsv"))
            ed.mark_stumps(tables)
            return tables[1].of("STUMP", "chrX").record().get("stumps"), tables[0].of("STUMP", "chrX").record().get("stumps")
        check("9 the last bases, reverse strand", told("-", (1700, 1900), (1000, 1600)) == ({2: {"held": 600, "part": "last"}}, None), told("-", (1700, 1900), (1000, 1600)))
        check("9 the last bases, forward strand", told("+", (3100, 3300), (3400, 4000))[0] == {2: {"held": 600, "part": "last"}})
        check("9 the first bases", told("+", (3700, 3900), (3000, 3600))[0] == {2: {"held": 600, "part": "first"}})
        check("9 the coding sequence settles nothing", told("+", (3100, 3900), (3000, 3600))[0] == {2: {"held": 600, "part": "some"}})
        check("9 a stump with coding bases", told("+", (3100, 3300), (3000, 3600), stump_coding=(3100, 3300))[0] == {2: {"held": 600, "part": "some"}})
        check("9 a transcript the annotation places has none", told("+", (3100, 3300), (3400, 4000), placed="made up")[0] is None)
        check("9 a whole transcript has none", told("+", (3100, 3300), (3000, 4000))[0] is None)
        node = shutil.which("node", path=os.pathsep.join([os.path.join(os.environ.get("REPORT_TEST_ENV", "/goast/leukemia_awgs_refs/envs/report_test"), "bin"), os.environ.get("PATH", "")]))
        if node:
            held = {"chrom": "chrX", "strand": "-", "transcript": "TX_S.1", "starts": [5000, 1000], "ends": [5100, 1600], "coding": None}
            jobs = []
            for stumps in ({"2": {"held": 600, "part": "last"}}, None):
                g = dict(held, **({"stumps": stumps} if stumps else {}))
                loss = {"key": "K", "name": "made up", "kind": "deletion", "settled": True, "why": "", "element": True, "junctions": [],
                        "ends": [{"chrom": "chrX", "pos": p, "band": "p", "label": "STUMP", "gene": "STUMP", "inside": True, "distance": 0, "element": False} for p in (4000, 5500)],
                        "stretch": {"start": 4000, "end": 5400, "genes": 1, "touched": [{"gene": "STUMP", "exons": [1, 1], "of": 2, "whole": False}],
                                    "inside": {"gene": "STUMP", "exons": [1, 1], "of": 2}}}
                chroms = {"chrX": {"name": "chrX", "length": 10000, "centromere": [6000, 7000], "bands": [[0, 6000, "p", "gneg"], [6000, 7000, "c", "acen"], [7000, 10000, "q", "gneg"]]}}
                exons = [{"n": n, "bins": [], "sites": [], "title": "t"} for n in (1, 2)]
                jobs += [["event", {"model": loss, "chroms": chroms, "genes": {"chrX": {"STUMP": g}}, "rules": RULES}],
                         ["geneExons", {"name": "STUMP", "gene": g, "rules": RULES, "exons": exons}],
                         ["stretch", {"start": 0, "end": 9000, "genes": [dict(g, name="STUMP")], "rules": RULES, "reference": "made up"}]]
            done = subprocess.run([node, "-e", "const D = require(process.argv[1]); console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0, 'utf8')).map(j => D[j[0]](j[1]).svg)));",
                                   str(REPO / "bin/report_builder/assets/js/report_drawings.js")], input=json.dumps(jobs), capture_output=True, text=True)
            svgs = json.loads(done.stdout) if done.returncode == 0 else [""] * 6
            said = RULES["label"]["stump_last"].replace("{bases}", "600")
            check("9 the drawing says it under its exons, once", all(s.count(f">STUMP, exon 2, {said}</text>") == 1 for s in svgs[:2]), done.stderr or [s.count(said) for s in svgs])
            check("9 the title of the exon says it", f"<title>exon 2, {said}</title>" in svgs[0] and f"<title>exon 2, {said}</title>" in svgs[2])
            check("9 a gene without a stump says nothing of it", all(s and "stump" not in s for s in svgs[3:]))

    # ---- 8
    script = (REPO / "bin" / "report_builder" / "assets" / "js" / "report_drawings.js").read_text()
    asked = {("label", n) for n in re.findall(r"rules\.label\.([a-z0-9_]+)", script)} | {("word", n) for n in re.findall(r"rules\.word\.([a-z0-9_]+)", script)} \
        | {("colour", n) for n in re.findall(r"rules\.colour\.([a-z0-9_]+)", script)}
    absent = sorted(f"{a}.{b}" for a, b in asked if b not in RULES[a])
    check("8 every word and colour the drawings ask for is a row of the table", asked and not absent, absent)
    check("8 every word the models use is a row", all(n in WORDS for n in re.findall(
        r'words\["([a-z_]+)"\]', (REPO / "bin" / "report_builder" / "event_drawings.py").read_text())))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    code = main()
    print(f"test_report_drawing_data: {PASSES} passed, {len(FAILURES)} failed")
    sys.exit(code)
