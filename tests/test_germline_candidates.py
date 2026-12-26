#!/usr/bin/env python3
"""
test_germline_candidates.py

bin/germline_candidates.py and bin/select_sv_by_genes.py on constructed
tables with made-up symbols.

Small variants
  1. a row enters when its gene is marked and its Filter reads PASS,
     whichever caller calls it; an unmarked gene does not enter
  2. a marked gene's row with another label than PASS does not enter (a
     common polymorphism, a row written for a duplication call); nothing
     else decides
  3. zygosity from the genotype of the caller of the rules table;
     "not genotyped" when that caller does not call the row
  4. phase set and haplotype from the phased call file, matched by exact
     allele after normalisation; an unphased or absent record says so
  5. without a phased file the cells say why; none is empty
  6. the statement of the rules table is on every row and in a note
  7. the gene's row of the panel table is carried
  8. a caller the callers table does not know is refused
Structural variants
  9. a breakend inside a gene enters, whatever the type
 10. a spanning event enters only for the types of the rules table
 11. every column is kept, the statement is on every row, no cell is empty
"""
import csv
import gzip
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "germline_candidates.py"
SV = REPO / "bin" / "select_sv_by_genes.py"
CELLS = REPO / "bin" / "check_table_cells.py"
ENV_BIN = Path(os.environ.get("PYTHON", sys.executable)).parent
BCFTOOLS = str(ENV_BIN / "bcftools") if (ENV_BIN / "bcftools").exists() else "bcftools"
BGZIP = str(ENV_BIN / "bgzip") if (ENV_BIN / "bgzip").exists() else "bgzip"
NOTE = "Tumour sample, origin not proven; confirm on other tissue."
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def table(path):
    lines = [l for l in Path(path).read_text().splitlines() if not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    seq = "ACGTTGCAAGCTTAGGCATCGATCGGATCCATGCAAGTCCGATTACGGATCAAGCTTGCA" * 4
    (tmp / "ref.fa").write_text(">chrT\n" + seq + "\n")
    (tmp / "ref.fa.fai").write_text(f"chrT\t{len(seq)}\t6\t{len(seq)}\t{len(seq) + 1}\n")

    def base(pos):
        return seq[pos - 1]

    def other(pos):
        return "A" if base(pos) != "A" else "C"

    (tmp / "rules.tsv").write_text("# note\nkey\tvalue\ngene_column\tmarked\ncaller\tOne\n"
                                   f"origin_note\t{NOTE}\nsv_span_types\tDEL,DUP\n")
    (tmp / "callers.tsv").write_text("caller\tprefix\taf_tag\tnot_a_call\nOne\tone\tAF\tRefCall\nTwo\ttwo\tAF\tRefCall\n")
    (tmp / "genes.tsv").write_text(
        "# note\nsymbol\ttier\tcategory\troles\tdisease_context\tpurpose\thg38_chrom\thg38_gene_start\thg38_gene_end\t"
        "t2t_chrom\tt2t_gene_start\tt2t_gene_end\n"
        "GENEA\t1\tcat\tROLEA;ROLEB\tctx a\twhy a\tchrT\t0\t100\tchrU\t1000\t2000\n"
        "GENEB\t2\tcat\tROLEA\tctx b\twhy b\tchrT\t100\t200\tchrU\t5000\t6000\n")
    head = ["Sample", "Chr", "Start", "Ref", "Alt", "Callers", "one_GT", "two_GT", "Gene", "marked", "Filter",
            "max_population_frequency"]
    rows = [
        ["S", "chrT", "10", base(10), other(10), "One,Two", "0/1", "0/1", "GENEA", "yes", "PASS", "."],
        ["S", "chrT", "20", base(20), other(20), "One", "1/1", ".", "GENEA", "yes", "PASS", "0.004"],
        ["S", "chrT", "30", base(30), other(30), "One", "1/0", ".", "genea", "yes", "PASS", "."],
        ["S", "chrT", "40", base(40), other(40), "Two", ".", "0/1", "GENEA", "yes", "PASS", "."],
        ["S", "chrT", "50", base(50), other(50), "One", "0/1", ".", "GENEZ", "no", "PASS", "."],
        ["S", "chrT", "120", base(120), other(120), "One", "0/1", ".", "GENEB", "yes", "PASS", "."],
        ["S", "chrT", "130", base(130), other(130), "One", "0/1", ".", "GENEB", "yes", "PASS", "."],
        ["S", "chrT", "140", base(140), other(140), "One", ".", ".", "GENEB", "yes", "PASS", "."],
        ["S", "chrT", "150", base(150), other(150), "One", "0/1", ".", "GENEB", "yes", "COMMON_POLYMORPHISM", "0.4"],
        ["S", "chrT", "160", base(160), other(160), "One", "0/1", ".", "GENEB", "yes", "PASS_MADEUP_ITD", "."],
    ]
    text = "# first note\n" + "\t".join(head) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n"
    with gzip.open(tmp / "all.tsv.gz", "wt") as fh:
        fh.write(text)
    vcf = ["##fileformat=VCFv4.2", f"##contig=<ID=chrT,length={len(seq)}>",
           '##FORMAT=<ID=GT,Number=1,Type=String,Description="g">',
           '##FORMAT=<ID=PS,Number=1,Type=Integer,Description="p">',
           "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS"]
    for pos, gt, ps in ((10, "0|1", "10"), (20, "1/1", "."), (30, "1|0", "10"), (120, "0|1", "120"),
                        (130, "0/1", ".")):
        vcf.append(f"chrT\t{pos}\t.\t{base(pos)}\t{other(pos)}\t30\tPASS\t.\tGT:PS\t{gt}:{ps}")
    # same position as row 140, another allele: must not be read as that row's phase
    alt2 = "G" if other(140) != "G" and base(140) != "G" else "T"
    vcf.append(f"chrT\t140\t.\t{base(140)}\t{alt2}\t30\tPASS\t.\tGT:PS\t0|1:120")
    (tmp / "p.vcf").write_text("\n".join(vcf) + "\n")
    subprocess.run([BGZIP, "-f", str(tmp / "p.vcf")], check=True)
    subprocess.run([BCFTOOLS, "index", "-t", str(tmp / "p.vcf.gz")], check=True)

    def run(out, *extra, rules="rules.tsv"):
        p = subprocess.run([sys.executable, str(SCRIPT), "--table", str(tmp / "all.tsv.gz"),
                            "--rules-table", str(tmp / rules), "--genes-table", str(tmp / "genes.tsv"),
                            "--callers-table", str(tmp / "callers.tsv"), "--out", str(tmp / out),
                            "--out-counts", str(tmp / (out + ".counts")), "--bcftools", BCFTOOLS, *extra],
                           capture_output=True, text=True)
        return p, ({r["Start"]: r for r in table(tmp / out)} if p.returncode == 0 else {})

    p, g = run("g.tsv", "--phased-vcf", str(tmp / "p.vcf.gz"), "--fasta", str(tmp / "ref.fa"))
    check("exit 0", p.returncode == 0, p.stderr[-400:])
    check("the PASS rows of marked genes, whichever caller", sorted(g, key=int) ==
          ["10", "20", "30", "40", "120", "130", "140"], sorted(g))
    check("a row of a marked gene with another label than PASS does not enter", "150" not in g and "160" not in g)
    check("a row the genotyping caller does not call says so", g["40"]["zygosity"] == "not genotyped" and
          g["40"]["phase_set"] == "not phased", g["40"])
    check("a call without a genotype says so; another allele at its position is not its phase",
          g["140"]["zygosity"] == "not genotyped" and g["140"]["phase_set"] == "not phased", g["140"])
    check("every row reads PASS; no interpreting column added", all(r["Filter"] == "PASS" for r in g.values()) and
          not [c for c in g["10"] if "possible" in c], sorted(g["10"]))
    check("zygosity", (g["10"]["zygosity"], g["20"]["zygosity"], g["30"]["zygosity"]) ==
          ("heterozygous", "homozygous", "heterozygous"), [g[k]["zygosity"] for k in ("10", "20", "30")])
    check("phase set and haplotype", (g["10"]["phase_set"], g["10"]["haplotype"]) == ("10", "2") and
          (g["30"]["phase_set"], g["30"]["haplotype"]) == ("10", "1") and g["120"]["phase_set"] == "120",
          [(g[k]["phase_set"], g[k]["haplotype"]) for k in ("10", "30", "120")])
    check("unphased record says so", g["20"]["phase_set"] == "not phased" and g["130"]["haplotype"] == "not phased")
    check("statement on every row and in a note", all(r["origin_note"] == NOTE for r in g.values()) and
          any(l == "# " + NOTE for l in (tmp / "g.tsv").read_text().splitlines()))
    check("earlier notes kept", (tmp / "g.tsv").read_text().splitlines()[0] == "# first note")
    check("gene row carried, symbol case ignored", g["30"]["gene_tier"] == "1" and g["30"]["gene_roles"] == "ROLEA;ROLEB"
          and g["120"]["gene_purpose"] == "why b" and g["120"]["gene_disease_context"] == "ctx b", g["30"])
    check("every earlier column kept", all(g["10"][c] == v for c, v in zip(head, rows[0])))
    counts = dict(l.split("\t") for l in (tmp / "g.tsv.counts").read_text().splitlines()[1:])
    check("counts", counts["rows"] == "7" and counts["zygosity: homozygous"] == "1" and counts["phased"] == "3"
          and counts["zygosity: not genotyped"] == "2" and not [k for k in counts if k.startswith("Filter")], counts)
    q = subprocess.run([sys.executable, str(CELLS), "--table", str(tmp / "g.tsv")], capture_output=True, text=True)
    check("no empty cell", q.returncode == 0, q.stderr)

    p, g2 = run("g2.tsv")
    check("without a phased file the cells say why", p.returncode == 0 and
          all(r["phase_set"] == "not assessed: no phased call file" == r["haplotype"] for r in g2.values()), p.stderr)
    check("same rows without a phased file", sorted(g2) == sorted(g))
    (tmp / "rules2.tsv").write_text(f"key\tvalue\ngene_column\tmarked\ncaller\tNobody\norigin_note\t{NOTE}\n")
    p, _ = run("g3.tsv", rules="rules2.tsv")
    check("an unknown caller is refused", p.returncode != 0 and "Nobody" in p.stderr, p.stderr[-200:])
    (tmp / "rules3.tsv").write_text("key\tvalue\ngene_column\tmarked\ncaller\tOne\n")
    p, _ = run("g4.tsv", rules="rules3.tsv")
    check("rules without the statement are refused", p.returncode != 0 and "origin_note" in p.stderr, p.stderr[-200:])

    # structural variants; gene bodies on chrU: 1001-2000 and 5001-6000
    sh = ["sample", "sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b", "callers", "support_reads", "lesion"]
    srows = [["S", "a", "TRA", "chrU", "1500", "chrV", "9", "X", "2", ""],
             ["S", "b", "DEL", "chrU", "900", "chrU", "2100", "X", "9", "name"],
             ["S", "c", "INV", "chrU", "900", "chrU", "2100", "X", "9", ""],
             ["S", "d", "DEL", "chrU", "1900", "chrU", "5500", "X", "9", ""],
             ["S", "e", "DEL", "chrU", "3000", "chrU", "4000", "X", "9", ""],
             ["S", "f", "DUP", "chrU", "7000", "chrU", "900", "X", "9", ""],
             ["S", "g", "INS", "chrV", "1500", "chrV", "1500", "X", "9", ""],
             ["S", "h", "TRA", "chrV", "5", "chrU", "2000", "X", "1", ""],
             ["S", "i", "TRA", "chrV", "5", "chrU", "1000", "X", "1", ""]]
    (tmp / "sv.tsv").write_text("\t".join(sh) + "\n" + "\n".join("\t".join(r) for r in srows) + "\n")
    p = subprocess.run([sys.executable, str(SV), "--table", str(tmp / "sv.tsv"), "--genes-table", str(tmp / "genes.tsv"),
                        "--rules-table", str(tmp / "rules.tsv"), "--out", str(tmp / "svo.tsv")],
                       capture_output=True, text=True)
    check("structural: exit 0", p.returncode == 0, p.stderr)
    s = {r["sv_id"]: r for r in table(tmp / "svo.tsv")}
    check("structural: rows that touch a gene", sorted(s) == ["a", "b", "d", "f", "h"], sorted(s))
    check("breakend inside, any type", s["a"]["genes_touched"] == "GENEA (breakend inside)")
    check("spanned, for a type of the rules table only", s["b"]["genes_touched"] == "GENEA (spanned)" and "c" not in s)
    check("inside one gene, the other not spanned", s["d"]["genes_touched"] == "GENEA (breakend inside); GENEB (breakend inside)")
    check("span read whatever the order of the breakends",
          s["f"]["genes_touched"] == "GENEA (spanned); GENEB (spanned)", s["f"]["genes_touched"])
    check("gene body ends: last base inside, base before the first outside", "h" in s and "i" not in s)
    check("columns kept, statement on every row", all(s["b"][c] == v for c, v in zip(sh, srows[1])) and
          all(r["origin_note"] == NOTE for r in s.values()))
    q = subprocess.run([sys.executable, str(CELLS), "--table", str(tmp / "svo.tsv")], capture_output=True, text=True)
    check("structural: no empty cell", q.returncode == 0, q.stderr)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
