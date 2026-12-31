#!/usr/bin/env python3
"""
test_small_variant_exons.py

bin/small_variant_exons.py, the step that chooses the rows of the table of
every small-variant row that the report carries, bin/derive_exon_intervals.py,
which makes the table of exons, and the module and the assets of both. Made-up
genes, transcripts, coordinates and descriptions.

  1. the bases beside an exon   on both strands: 11, 10 and 1 bases before an
                                exon, its first and last base, 1, 10 and 11
                                after it; only the two at 11 are left out
  2. rows of several bases      a deletion that begins 30 bases outside and
                                ends inside the margin; one that spans an
                                exon; an insertion at the edge of the margin
                                and one base further out; a joined record of
                                which one base is in the margin
  3. what else keeps a row      an exon that does not code; a gene outside the
                                panel; an intronic row ClinVar calls
                                pathogenic, one it calls benign; an intronic
                                hotspot; a consequence on another transcript;
                                a splice term whose impact is the lowest; a
                                term VEP's list lacks; an exon only VEP knows;
                                a Filter that passes; a chromosome without
                                exons; a row without annotation
  4. the table                  the kept rows are unchanged, cell for cell, in
                                their order, with one column more
  5. the counts                 per Filter value and over all: in = kept +
                                left out
  6. the step stops             a row that would be left out and has a protein
                                change, an impact, an unknown Filter; a table
                                that has the column already; exons out of
                                order; a wrong term in the rules
  7. the assets                 the margin and its basis; every term of VEP
                                has an impact; the table of exons names its
                                source and is in order
  8. the table of exons         made from a small annotation: joined where
                                exons overlap or touch, coding without an
                                exon, other sequences left out
  9. the module and the run     the step reads the table that is published,
                                the report reads the rows the step kept, and
                                the full table is still published
"""

import gzip
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN, ASSETS = REPO / "bin", REPO / "assets"
STEP, DERIVE = BIN / "small_variant_exons.py", BIN / "derive_exon_intervals.py"
RULES, IMPACTS = ASSETS / "small_variant_rules.tsv", ASSETS / "vep_consequence_impacts.tsv"
sys.path.insert(0, str(BIN))
import small_variant_exons as step  # noqa: E402
from small_variant_assets import Rules, Severity, read_table  # noqa: E402

PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


NAMES = ["Sample", "Chr", "Start", "End", "Ref", "Alt", "Gene", "Consequence", "HGVSc", "HGVSp", "IMPACT", "ClinVar_ANNOVAR",
         "CAVA_HGVSc", "CAVA_HGVSp", "VEP_Transcripts", "Filter", "clinvar_CLNSIG", "clinvar_ONC", "clinvar_SCI", "on_panel"]
# Two made-up exons, bases 1001 to 1100 and 5001 to 5100; the second chromosome has one too.
EXONS = [("chr1", 1000, 1100), ("chr1", 5000, 5100), ("chr2", 200, 300)]
HOTSPOTS = [("GENE_H", "R20", "residue"), ("GENE_D", "c.300+77A>G", "coding_change")]


def entry(terms="intron_variant", coding="", protein="", kind="protein_coding"):
    return "|".join(("ENST_MADE_UP", kind, terms, coding, protein, ""))


def row(start, ref="A", alt="G", **cells):
    out = dict.fromkeys(NAMES, ".")
    out.update(Sample="MADEUP_SAMPLE_LABEL_7", Chr="chr1", Start=start, End=start + len(ref) - 1, Ref=ref, Alt=alt, Gene="GENE_A",
               Consequence="intron_variant", IMPACT="MODIFIER", VEP_Transcripts=entry(), Filter="COMMON_POLYMORPHISM", on_panel="yes")
    out.update(cells)
    return out


def write(path, names, rows, notes=()):
    text = "".join(f"# {n}\n" for n in notes) + "\t".join(names) + "\n" \
        + "".join("\t".join(str(r[n]) for n in names) + "\n" for r in rows)
    if str(path).endswith(".gz"):
        with gzip.open(path, "wt") as fh:
            fh.write(text)
    else:
        path.write_text(text)
    return path


def read(path):
    lines = [x.split("\t") for x in path.read_text().splitlines() if not x.startswith("# ")]
    return lines[0], [dict(zip(lines[0], x)) for x in lines[1:]]


class Bench:
    """A folder with the made-up inputs of the step."""

    def __init__(self, folder):
        self.folder, self.turn = Path(folder), 0
        self.exons = write(self.folder / "exons.tsv.gz", ["chrom", "start", "end"],
                           [dict(zip(("chrom", "start", "end"), e)) for e in EXONS], ["annotation: made up"])
        self.hotspots = write(self.folder / "hotspots.tsv", ["Gene", "Hotspot", "Match_Type", "Always_Exempt"],
                              [dict(zip(("Gene", "Hotspot", "Match_Type", "Always_Exempt"), h + ("no",))) for h in HOTSPOTS])

    def run(self, rows, names=NAMES, **other):
        self.turn += 1
        table = write(self.folder / f"every_{self.turn}.tsv.gz", names, rows, ["a head line"])
        out, counts = self.folder / f"kept_{self.turn}.tsv", self.folder / f"counts_{self.turn}.tsv"
        given = {"exons": self.exons, "impacts": IMPACTS, "hotspots": self.hotspots, "rules": RULES, **other}
        done = subprocess.run([sys.executable, str(STEP), "--all-rows", str(table), "--out", str(out), "--out-counts", str(counts)]
                              + [x for name, path in given.items() for x in (f"--{name}", str(path))], capture_output=True, text=True)
        self.out, self.counts, self.said = out, counts, done.stderr
        return done.returncode

    def because(self, **cells):
        """What keeps one row, or None where it is left out."""
        code = self.run([row(**cells)])
        if code:
            return "stopped: " + self.said
        found = read(self.out)[1]
        return found[0]["kept_because"] if found else None


def main():
    rules = Rules(RULES)
    words = {key: rules.value("report_rows", "because_" + key).format(margin=rules.integer("report_rows", "margin_bp")) for key in step.BECAUSE}
    with tempfile.TemporaryDirectory(prefix="variant_exons_") as folder:
        bench = Bench(folder)

        # ---- 1 ---------------------------------------------------------------
        for strand in "+-":
            for first, last in ((1001, 1100), (5001, 5100)):
                places = {"11 before": first - 11, "10 before": first - 10, "1 before": first - 1, "the first base": first,
                          "the last base": last, "1 after": last + 1, "10 after": last + 10, "11 after": last + 11}
                for name, at in places.items():
                    outside = first - at if at < first else max(0, at - last)
                    # what VEP writes of it: the offset runs with the transcript
                    sign = "-" if (at < first) == (strand == "+") else "+"
                    coding = f"ENST_MADE_UP:c.{120 if outside else 125}{f'{sign}{outside}' if outside else ''}A>G"
                    said = bench.because(start=at, VEP_Transcripts=entry(coding=coding), HGVSc=coding)
                    if outside == 11:
                        check(f"1 {name}, strand {strand}, exon at {first}: left out", said is None, said)
                    else:
                        check(f"1 {name}, strand {strand}, exon at {first}: stays", said is not None and words["exon"] in said, said)
        said = bench.because(start=990)
        check("1 without a description of VEP the table of exons decides alone: 11 before", said is None, said)
        check("1 and 10 before", bench.because(start=991) == words["exon"])

        # ---- 2 ---------------------------------------------------------------
        check("2 a deletion that begins 30 bases outside and ends inside the margin", bench.because(start=971, ref="A" * 25, alt="A") == words["exon"])
        check("2 one that ends a base before the margin is left out", bench.because(start=966, ref="A" * 25, alt="A") is None)
        check("2 a deletion that spans the exon", bench.because(start=900, ref="A" * 400, alt="A") == words["exon"])
        check("2 an insertion between the last base outside and the first of the margin", bench.because(start=990, alt="ACC") == words["exon"])
        check("2 a base further out it is left out", bench.because(start=989, alt="ACC") is None)
        check("2 an insertion after the last base of the margin", bench.because(start=1110, alt="ACC") == words["exon"])
        check("2 a base further out it is left out, on this side too", bench.because(start=1111, alt="ACC") is None)
        check("2 a duplication written as a word has the base after it too", bench.because(start=989, ref="AA", alt="<ITD>") == words["exon"])
        check("2 a joined record of which one base is in the margin", bench.because(start=1110, ref="AC", alt="GT") == words["exon"])
        check("2 a joined record beyond it", bench.because(start=1111, ref="AC", alt="GT") is None)

        # ---- 3 ---------------------------------------------------------------
        far = 3000
        check("3 far from an exon, without anything else, a row is left out", bench.because(start=far) is None)
        said = bench.because(start=250, Chr="chr2", Gene="GENE_N", Consequence="non_coding_transcript_exon_variant",
                             VEP_Transcripts=entry("non_coding_transcript_exon_variant", "ENST_MADE_UP:n.50A>G", kind="lncRNA"))
        check("3 an exon that does not code", said is not None and said.startswith(words["exon"]), said)
        check("3 a gene outside the panel", bench.because(start=1050, on_panel="no", Gene="GENE_O") == words["exon"])
        for column, cell in (("clinvar_CLNSIG", "Pathogenic"), ("clinvar_CLNSIG", "Likely_pathogenic"), ("ClinVar_ANNOVAR", "Pathogenic"),
                             ("clinvar_CLNSIG", "Conflicting_classifications_of_pathogenicity"), ("clinvar_ONC", "Oncogenic"),
                             ("clinvar_ONC", "Likely_oncogenic"), ("clinvar_SCI", "Tier_I_-_Strong"), ("clinvar_SCI", "Tier_II_-_Potential")):
            said = bench.because(start=far, **{column: cell})
            check(f"3 an intronic row with {column} {cell}", said == words["clinvar"], said)
        for column, cell in (("clinvar_CLNSIG", "Benign"), ("clinvar_CLNSIG", "Uncertain_significance"), ("clinvar_SCI", "Tier_III_-_Unknown"),
                             ("clinvar_SCI", "Tier_IV_-_Benign/Likely_benign"), ("clinvar_CLNSIG", "no_classification_for_the_single_variant")):
            said = bench.because(start=far, **{column: cell})
            check(f"3 an intronic row with {column} {cell} is left out", said is None, said)
        said = bench.because(start=far, Gene="GENE_D", HGVSc="ENST_MADE_UP:c.300+77A>G")
        check("3 an intronic hotspot, by its description", said == words["hotspot"], said)
        check("3 the same description in another gene is none", bench.because(start=far, HGVSc="ENST_MADE_UP:c.300+77A>G") is None)
        said = bench.because(start=far, Gene="GENE_H", VEP_Transcripts=entry("intron_variant") + ";" + entry("missense_variant", "", "ENSP_MADE_UP:p.Arg20Gly"))
        check("3 a hotspot residue on another transcript, with its consequence", said == words["consequence"] + "; " + words["hotspot"], said)
        said = bench.because(start=far, VEP_Transcripts=entry() + ";" + entry("missense_variant"))
        check("3 a consequence on a transcript that is not the one shown", said == words["consequence"], said)
        said = bench.because(start=far, VEP_Transcripts=entry("splice_made_up_variant&intron_variant"))
        check("3 a splice term", said == words["consequence"], said)
        check("3 a term the list of VEP lacks", bench.because(start=far, VEP_Transcripts=entry("a_new_variant")) == words["consequence"])
        said = bench.because(start=far, VEP_Transcripts=entry("non_coding_transcript_exon_variant", kind="lncRNA"))
        check("3 an exon that only VEP knows", said == words["exon_vep"], said)
        for offset, there in (("+10", True), ("-10", True), ("+11", False), ("-11", False), ("+5_120+300", True)):
            said = bench.because(start=far, VEP_Transcripts=entry(coding=f"ENST_MADE_UP:c.120{offset}A>G"))
            check(f"3 an intron of a transcript that only VEP knows, {offset}", said == (words["exon_vep"] if there else None), said)
        check("3 a number of the untranslated part is no distance", bench.because(start=far, VEP_Transcripts=entry(coding="ENST_MADE_UP:c.-4+581C>G")) is None)
        check("3 a row that passes the filter", bench.because(start=far, Filter="PASS") == words["pass"])
        check("3 a chromosome without exons", bench.because(start=far, Chr="chrUn_made_up") == words["not_judged"])
        said = bench.because(start=far, Consequence=".", VEP_Transcripts=".", IMPACT=".")
        check("3 a row without annotation", said == words["not_judged"], said)
        check("3 between genes a row has a consequence and no transcript: it is judged",
              bench.because(start=far, Consequence="intergenic_variant", VEP_Transcripts=".") is None)

        # ---- 4, 5 ------------------------------------------------------------
        rows = [row(1050), row(far, Filter="LOW_IMPACT"), row(1111), row(5000, Filter="PASS"), row(far, Filter="PASS"),
                row(far, Filter="LOW_IMPACT", clinvar_CLNSIG="Pathogenic")]
        code = bench.run(rows)
        names, kept = read(bench.out)
        check("4 the step ends well", code == 0, bench.said)
        check("4 the columns are those that came in and one more", names == NAMES + ["kept_because"], names)
        want = [{n: str(rows[at][n]) for n in NAMES} for at in (0, 3, 4, 5)]
        check("4 the kept rows are unchanged, in their order", [{n: r[n] for n in NAMES} for r in kept] == want)
        head = [x for x in bench.out.read_text().splitlines() if x.startswith("# ")]
        check("4 the head lines are kept, and one says what was done, from which exons and where the rest is",
              head[0] == "# a head line" and len(head) == 2 and "annotation: made up" in head[1] and f"every_{bench.turn}.tsv.gz" in head[1], head)
        _names, counts = read(bench.counts)
        by = {r["Filter"]: tuple(int(r[n]) for n in ("rows", "kept", "left_out")) for r in counts}
        check("5 the counts, by Filter value", by["PASS"] == (2, 2, 0) and by["LOW_IMPACT"] == (2, 1, 1) and by["COMMON_POLYMORPHISM"] == (2, 1, 1)
              and by["all rows"] == (6, 4, 2), by)
        check("5 every label of the rules has a line, in their order, then all rows",
              [r["Filter"] for r in counts] == [label for _k, label in rules.labels()] + ["all rows"])
        check("5 in = kept + left out in every line", all(a == b + c for a, b, c in by.values()))
        check("5 the margin stands beside them", {r["margin_bp"] for r in counts} == {"10"})

        # ---- 6 ---------------------------------------------------------------
        check("6 a protein change that no rule keeps stops the step", bench.run([row(far, HGVSp="NP_MADE_UP:p.Ala1Val")]) == 1 and "protein change" in bench.said, bench.said)
        check("6 and one on another transcript", bench.run([row(far, VEP_Transcripts=entry(protein="NP_MADE_UP:p.Ala1Val"))]) == 1, bench.said)
        check("6 an impact is a rule of its own, so that such a row stays", bench.because(start=far, IMPACT="LOW") == words["consequence"])
        check("6 an unknown Filter stops it", bench.run([row(1050, Filter="MADE_UP_LABEL")]) == 1 and "MADE_UP_LABEL" in bench.said, bench.said)
        check("6 a table that has the column already", bench.run([dict(row(1050), kept_because="x")], NAMES + ["kept_because"]) == 1, bench.said)
        check("6 a table without a column it reads", bench.run([row(1050)], [n for n in NAMES if n != "clinvar_ONC"]) == 1 and "clinvar_ONC" in bench.said, bench.said)
        check("6 a place that is no number", bench.run([row(1050, End="none")]) == 1, bench.said)
        wrong = write(bench.folder / "wrong.tsv", ["chrom", "start", "end"], [dict(zip(("chrom", "start", "end"), e)) for e in (EXONS[1], EXONS[0])])
        check("6 exons out of order", bench.run([row(1050)], exons=wrong) == 1 and "order" in bench.said, bench.said)
        text = RULES.read_text().replace("\texon_term\tmature_miRNA_variant\t", "\texon_term\tmade_up_term\t")
        (bench.folder / "rules.tsv").write_text(text)
        check("6 a term in the rules that VEP does not have", bench.run([row(1050)], rules=bench.folder / "rules.tsv") == 1 and "made_up_term" in bench.said, bench.said)

        # ---- 7 ---------------------------------------------------------------
        check("7 the margin is 10, with its basis", rules.integer("report_rows", "margin_bp") == 10
              and any(r["key"] == "margin_bp" and "laboratory" in r["note"] for r in rules.rows if r["rule"] == "report_rows"))
        _names, listed = read_table(IMPACTS, need=("term", "impact"))
        impacts = {r["term"]: r["impact"] for r in listed}
        check("7 the impacts are the four words of VEP", set(impacts.values()) == {"HIGH", "MODERATE", "LOW", "MODIFIER"} and len(impacts) == len(listed))
        check("7 the head names the version and the file", all(x in IMPACTS.read_text() for x in ("VEP 113", "source_md5: ", "Constants.pm")))
        severity = [r["term"] for r in read_table(ASSETS / "small_variant_consequence_severity.tsv", need=("term",))[1]]
        check("7 every term the severity table orders has an impact", not set(severity) - set(impacts), sorted(set(severity) - set(impacts)))
        exons = step.Exons(ASSETS / "exon_intervals_hg38.tsv.gz")
        check("7 the table of exons is in order and names its annotation", "24b731562b9d4cae9e37b23404b5be16" in exons.source() and exons.read > 300000, exons.source())
        check("7 it has every chromosome", set(exons.first) == {f"chr{c}" for c in [*range(1, 23), "X", "Y", "M"]}, sorted(exons.first))
        inside = missing = 0
        with open(ASSETS / "aWGS_AL_v2_coding_exons_hg38.tsv") as fh:
            for line in fh:
                cells = line.split("\t")
                if line.startswith("#") or cells[0] == "chrom":
                    continue
                inside += 1
                missing += not (exons.near(cells[0], int(cells[1]) + 1, int(cells[1]) + 1, 0) and exons.near(cells[0], int(cells[2]), int(cells[2]), 0))
        check("7 both ends of every coding exon of the panel lie in it", inside > 1000 and not missing, (inside, missing))

        # ---- 8 ---------------------------------------------------------------
        def feature(sequence, kind, first, last, attrs):
            return "\t".join((sequence, "made_up", kind, str(first), str(last), ".", "+", ".", attrs))
        gff = bench.folder / "small.gff"
        gff.write_text("\n".join(["#!genome-build MADEUP", feature("NC_1.1", "region", 1, 9000, "ID=a;genome=chromosome;chromosome=1"),
                                  feature("NC_2.1", "region", 1, 900, "ID=b;genome=mitochondrion"),
                                  feature("NW_1.1", "region", 1, 900, "ID=c;genome=genomic"),
                                  feature("NC_1.1", "exon", 101, 200, "ID=e1;Parent=rna-1"), feature("NC_1.1", "exon", 151, 260, "ID=e2;Parent=rna-2"),
                                  feature("NC_1.1", "exon", 261, 300, "ID=e3;Parent=rna-3"), feature("NC_1.1", "exon", 302, 310, "ID=e4;Parent=rna-3"),
                                  feature("NC_1.1", "gene", 1, 9000, "ID=g"), feature("NC_2.1", "CDS", 11, 40, "ID=cds;Parent=gene-m"),
                                  feature("NW_1.1", "exon", 1, 50, "ID=e5;Parent=rna-4")]) + "\n")
        made = bench.folder / "small_exons.tsv.gz"
        done = subprocess.run([sys.executable, str(DERIVE), "--gff", str(gff), "--out", str(made)], capture_output=True, text=True)
        lines = gzip.open(made, "rt").read().splitlines() if made.exists() else []
        check("8 exons that overlap or touch are one, the others stand apart, a coding stretch without an exon counts, other sequences do not",
              [x for x in lines if not x.startswith("#")] == ["chrom\tstart\tend", "chr1\t100\t300", "chr1\t301\t310", "chrM\t10\t40"], (lines, done.stderr))
        check("8 the head says what was read and what was left out", any("4 on 2 chromosomes; left out: 1 on other sequences" in x for x in lines), lines[:8])

    # ---- 9 -------------------------------------------------------------------
    track = (REPO / "subworkflows" / "local" / "hg38_track.nf").read_text()
    module = (REPO / "modules" / "local" / "exons_small_variants.nf").read_text()
    published = (REPO / "conf" / "modules.config").read_text()
    flow = (REPO / "workflows" / "al_awgs.nf").read_text()
    call = track[track.index("EXONS_SMALL_VARIANTS("):]
    check("9 the step reads the table that the last step of the path wrote", "FACTS_SMALL_VARIANTS.out.all.map {" in call[:120], call[:120])
    check("9 the module names the script it imports", "#   small_variant_assets.py" in module and "stub:" in module)
    check("9 the report is handed the rows the step kept", re.search(r"variants_all\s+: HG38_TRACK\.out\.small_variants_exons,", flow) is not None)
    check("9 a run that expects variants looks for them in the table of every row", "CHECK_EXPECTED_VARIANTS(ch_small_variants," in track
          and "ch_small_variants = FACTS_SMALL_VARIANTS.out.all" in track)
    block = published[published.index("withName: EXONS_SMALL_VARIANTS {"):][:400]
    check("9 its three files are published", "{exons.tsv.gz,exons.tsv.gz.tbi,exon_counts.tsv}" in block, block)
    inputs = {x.split("\t")[0]: x.split("\t") for x in (ASSETS / "report_inputs.tsv").read_text().splitlines() if x and not x.startswith("#")}
    check("9 the table of every row is still published and listed", inputs["variants_every_row"][2].endswith("{id}.small_variants.all.tsv.gz")
          and inputs["variants_every_row"][6] == "listed" and inputs["variants_all"][2].endswith("{id}.small_variants.exons.tsv.gz"))
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
