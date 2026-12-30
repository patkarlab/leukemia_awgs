#!/usr/bin/env python3
"""
test_pharmacogenomics.py

bin/derive_pgx_entries.py, bin/pgx_prepare_calls.py,
bin/pgx_reference_regions.py, bin/pgx_table.py and
bin/check_retired_names.py on constructed files (made-up entries, variants
and classes).

derive_pgx_entries.py
  1. the sheet of a constructed workbook becomes the table; the class is the
     start of the sentence in lower case; the interval comes from the BED
  2. --check passes on its own output and fails after an edit
  3. an entry of the sheet without an interval, and one of the BED without a
     row of the sheet, are refused
pgx_prepare_calls.py
  4. a record of the phased call file with the verdict and the depth: variant
  5. another verdict, or a depth below the gate of the entry's class: no call
  6. no record: reference only when reference blocks of the gVCF cover every
     base of the reference allele at or above the gate; otherwise no call
     with the reason (depth, no block, block not genotyped as reference)
  7. nothing is written for a no call, a position of another gene, or a call
     that is no position of the engine: a missing position is never reference
 17. the genotype quality of the records used is written beside each state;
     a variant record of the gVCF that the call file does not have is a no
     call with that reason
  8. pairs: phased together (cis or trans, calls between counted), not phased
     together (the text of the table), not at issue, no call
 19. an entry on the X chromosome of the sex table, outside its two-copy
     regions, in a sample with one X: the gate is single_x_min_depth, the
     reference state and a homozygous variant are written as one allele, a
     heterozygous genotype is a no call; an entry inside a two-copy region,
     an entry on another chromosome, and every entry of a sample with two X
     or of undetermined sex keep the gates of their class and two alleles
pgx_reference_regions.py
 16. a window around every position of an entry of the panel, widened by the
     padding of the rules table, merged where they touch, entries named; a
     position of another gene gives no window; a lead-in window before the
     first window of a chromosome, none when its length is 0 or it does not
     fit; a missing value of the rules table is refused
pgx_table.py
  9. a result as the engine gives it; alternatives joined by OR
 10. not assessed: no call at a defining position (listed), gene depth,
     sub-panel depth by class and for all, engine without a diplotype
 11. an entry the engine has no call of its own for reads the no-caller text
 12. the override shows both classes; gates follow the class of the design
 13. pending allele classes: a row each, and named in the row of the entry;
     the two columns of the pending table that drive the depth facts change
     no cell of the table
 14. status, origin and copy number text on every row; no empty cell
 18. the gene depth on the alignment of the calls is shown beside the depth
     that gates, when given; the two sources are named in the notes
 20. sex and its source on every row; an entry present once: gene gate
     single_x_min_depth, result written as hemizygous; the engine returning
     two alleles for it, or a positions table that disagrees, is refused;
     undetermined sex is read as two copies and the row says so
check_retired_names.py
 15. a retired name as a whole allele name fails; a longer name, a sub-allele
     and the same name under another entry do not
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DERIVE = REPO / "bin" / "derive_pgx_entries.py"
PREP = REPO / "bin" / "pgx_prepare_calls.py"
TABLE = REPO / "bin" / "pgx_table.py"
RETIRED = REPO / "bin" / "check_retired_names.py"
REGIONS = REPO / "bin" / "pgx_reference_regions.py"
CELLS = REPO / "bin" / "check_table_cells.py"
ENV_BIN = Path(os.environ.get("PYTHON", sys.executable)).parent
BCFTOOLS = str(ENV_BIN / "bcftools") if (ENV_BIN / "bcftools").exists() else "bcftools"
BGZIP = str(ENV_BIN / "bgzip") if (ENV_BIN / "bgzip").exists() else "bgzip"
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


def run(*cmd):
    return subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True)


def xlsx(path, sheet, rows):
    """A minimal workbook: one sheet, every cell a shared string."""
    strings, cells = [], []
    for i, row in enumerate(rows, 1):
        line = ""
        for j, v in enumerate(row):
            if v == "":
                continue
            strings.append(v)
            line += f'<c r="{chr(65 + j)}{i}" t="s"><v>{len(strings) - 1}</v></c>'
        cells.append(f'<row r="{i}">{line}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml",
                   f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                   f'<sheets><sheet name="Other" sheetId="1" r:id="rId1"/><sheet name="{sheet}" sheetId="2" r:id="rId2"/>'
                   f'</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="x" Target="worksheets/sheet1.xml"/>'
                   '<Relationship Id="rId2" Type="x" Target="worksheets/sheet2.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>" + "".join(
            f"<si><r><t>{s[:1]}</t></r><r><t>{s[1:]}</t></r></si>" for s in strings) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData/></worksheet>")
        z.writestr("xl/worksheets/sheet2.xml", f"<worksheet {ns}><sheetData>{''.join(cells)}</sheetData></worksheet>")


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)

    # ---- derive_pgx_entries.py
    bundle = tmp / "bundle"
    (bundle / "docs").mkdir(parents=True)
    (bundle / "bed").mkdir()
    head = ["Gene / region", "Tier", "Added", "Drug class", "Reporting class", "Key variants", "Evidence",
            "Variant type", "Notes"]
    sheet = [head,
             ["GENEA", "1", "rev 1", "drug a", "CLASSONE - doses follow", "*2 rsA1", "level A", "SNP", ""],
             ["GENEB", "2", "rev 2", "drug b", "CLASS-TWO - context only", "rsB1", "", "SNP", "n"],
             ["", "", "", "", "", "", "", "", ""]]
    xlsx(bundle / "docs" / "AL_aWGS_panel_T2T.xlsx", "PGx", sheet)
    (bundle / "bed" / "g.bed").write_text("chrT\t10\t500\tGENEA\nchrT\t900\t1500\tGENEB\n")
    p = run(DERIVE, "--bundle", bundle, "--sheet", "PGx", "--genes-bed", "bed/g.bed", "--out", tmp / "entries0.tsv")
    check("derive: exit 0", p.returncode == 0, p.stderr)
    e = {r["symbol"]: r for r in table(tmp / "entries0.tsv")}
    check("derive: rows of the sheet, empty row skipped", sorted(e) == ["GENEA", "GENEB"], sorted(e))
    check("derive: class in lower case, sentence kept", e["GENEA"]["reporting_class"] == "classone" and
          e["GENEB"]["reporting_class"] == "class two" and
          e["GENEB"]["reporting_class_text"] == "CLASS-TWO - context only", e["GENEB"])
    check("derive: interval from the BED, columns carried", e["GENEB"]["hg38_start"] == "900" and
          e["GENEA"]["key_variants"] == "*2 rsA1" and e["GENEA"]["drug_class"] == "drug a")
    check("derive: what was read is stated", sum("docs/AL_aWGS_panel_T2T.xlsx" in l or "bed/g.bed" in l
                                                for l in (tmp / "entries0.tsv").read_text().splitlines()
                                                if l.startswith("#   ")) >= 2)
    p = run(DERIVE, "--bundle", bundle, "--sheet", "PGx", "--genes-bed", "bed/g.bed", "--out", tmp / "entries0.tsv", "--check")
    check("derive: --check passes on its own output", p.returncode == 0, p.stderr)
    (tmp / "entries0.tsv").write_text((tmp / "entries0.tsv").read_text().replace("classone", "classtwo"))
    p = run(DERIVE, "--bundle", bundle, "--sheet", "PGx", "--genes-bed", "bed/g.bed", "--out", tmp / "entries0.tsv", "--check")
    check("derive: --check fails after an edit", p.returncode == 1 and "differs" in p.stderr, p.stderr)
    (bundle / "bed" / "g2.bed").write_text("chrT\t10\t500\tGENEA\n")
    p = run(DERIVE, "--bundle", bundle, "--sheet", "PGx", "--genes-bed", "bed/g2.bed", "--out", tmp / "x.tsv")
    check("derive: entry without an interval refused", p.returncode == 1 and "GENEB" in p.stderr, p.stderr)
    (bundle / "bed" / "g3.bed").write_text((bundle / "bed" / "g.bed").read_text() + "chrT\t2000\t2100\tGENEQ\n")
    p = run(DERIVE, "--bundle", bundle, "--sheet", "PGx", "--genes-bed", "bed/g3.bed", "--out", tmp / "x.tsv")
    check("derive: interval without a row of the sheet refused", p.returncode == 1 and "GENEQ" in p.stderr, p.stderr)
    p = run(DERIVE, "--bundle", bundle, "--sheet", "Absent", "--genes-bed", "bed/g.bed", "--out", tmp / "x.tsv")
    check("derive: unknown sheet refused", p.returncode == 1 and "Absent" in p.stderr, p.stderr)

    # ---- pgx_prepare_calls.py
    cols = ("symbol\ttier\tadded\tdrug_class\treporting_class\treporting_class_text\tkey_variants\tevidence\tvariant_type"
            "\thg38_chrom\thg38_start\thg38_end")
    (tmp / "entries.tsv").write_text(
        "# note\n" + cols + "\n"
        "GENEA\t1\tr\tdrug a\tinformational\tI - x\tkv a\tev a\tSNP\tchrT\t0\t1000\n"
        "GENEB\t1\tr\tdrug b\tprescriptive\tP - x\tkv b\tev b\tSNP\tchrT\t1000\t2000\n"
        "GENEC\t2\tr\tdrug c\tresearch tier\tR - x\tkv c\tev c\tSNP\tchrT\t2000\t3000\n"
        "GENED\t2\tr\tdrug d\tinformational\tI - x\tkv d\tev d\tSNP\tchrT\t3000\t4000\n"
        "GENEE\t1\tr\tdrug e\tprescriptive\tP - x\tkv e\tev e\tSNP\tchrT\t4000\t5000\n"
        "GENEF\t1\tr\tdrug f\tinformational\tI - x\tkv f\tev f\tSNP\tchrT\t5000\t6000\n")

    # The table of sample_sex.py, constructed: the X chromosome is chrU here, present twice in either sex over chrU:1-150.
    def sex_file(name, sex, source="depth"):
        copies = {"male": "1", "female": "2"}.get(sex, "not determined")
        (tmp / name).write_text(
            "# note\nsample\tsex\tsex_source\tx_copies\ty_copies\tx_chromosome\ty_chromosome\t"
            "x_two_copy_regions_hg38\ty_masked_regions_hg38\tsex_from_depth\tx_to_autosome\t"
            "y_to_autosome\tautosomal_reads\tmeasured_on\tstatement\n"
            f"S\t{sex}\t{source}\t{copies}\t{ {'male': '1', 'female': '0'}.get(sex, 'not determined') }\tchrU\tchrV\t"
            f"chrU:1-150\tchrV:1-100\t{sex}\t0.5\t0.4\t5000000\ttest alignment\t"
            f"STATEMENT OF SEX {sex}\n")
        return tmp / name
    SEX_M, SEX_F, SEX_N = sex_file("sex_m.tsv", "male"), sex_file("sex_f.tsv", "female", "sample sheet"), \
        sex_file("sex_n.tsv", "not determined")
    STATUS, ORIGIN, CN = "status text of every row", "origin text of every row", "copy number text"
    (tmp / "rules.tsv").write_text(
        "# note\nkey\tvalue\nengine\tEngineX\nsubpanel_min_depth_any\t20\nsubpanel_min_depth:prescriptive\t30\n"
        "gene_min_depth:prescriptive\t25\ngene_min_depth:other\t20\nposition_min_depth:prescriptive\t25\n"
        "position_min_depth:other\t20\nsingle_x_min_depth\t13\nposition_caller_verdict\tPASS\nclass_note:prescriptive\tnote P\n"
        "class_note:informational\tnote I\nclass_note:research tier\tnote R\n"
        f"status\t{STATUS}\norigin_note\t{ORIGIN}\ncopy_number_note\t{CN}\nno_caller\tno caller text\n"
        "pending\tpending text\n")
    (tmp / "pairs.tsv").write_text(
        "entry\tvariant_a\tvariant_b\tname_a\tname_b\tdistance\tif_unphased\n"
        "GENEA\trsA1\trsA2\trsA1\tsecond (rsA2)\t100 b\tUNPHASED TEXT A.\n"
        "GENEA\trsA1\trsA8\trsA1\trsA8\t800 b\tUNPHASED TEXT B.\n"
        "GENEA\trsA2\trsA9\trsA2\trsA9\t750 b\tUNPHASED TEXT C.\n"
        "GENEB\trsB1\trsB2\trsB1\trsB2\t100 b\tUNPHASED TEXT D.\n"
        "GENEC\trsC1\trsC2\trsC1\trsC2\t20 b\tUNPHASED TEXT E.\n"
        "GENEC\trsC1\trsQ9\trsC1\trsQ9\t1 b\tUNPHASED TEXT F.\n")
    pos = ["##fileformat=VCFv4.2", '##INFO=<ID=PX,Number=.,Type=String,Description="Gene">',
           '##INFO=<ID=POI,Number=0,Type=Flag,Description="x">',
           '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
           "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tEngine"]
    for p_, i, r, a, info in ((100, "rsA1", "A", "G", "PX=GENEA"), (200, "rsA2", "C", "T", "PX=GENEA"),
                              (300, "rsA3", "ACGT", "A,ACGTCGT", "PX=GENEA"), (400, "rsA4", "G", "A", "PX=GENEA;POI"),
                              (450, "rsA5", "T", "C", "PX=GENEA"), (470, "rsA6", "T", "C", "PX=GENEA"),
                              (480, "rsA7", "T", "C", "PX=GENEA"), (500, "rsB1", "T", "C", "PX=GENEB"),
                              (600, "rsB2", "T", "C", "PX=GENEB"), (700, "rsZ1", "A", "C", "PX=GENEZ"),
                              (800, "rsC1", "A", "G", "PX=GENEC"), (820, "rsC2", "A", "G", "PX=GENEC"),
                              (900, "rsA8", "A", "G", "PX=GENEA"), (950, "rsA9", "A", "G", "PX=GENEA")):
        pos.append(f"chrT\t{p_}\t{i}\t{r}\t{a}\t.\tPASS\t{info}\tGT\t0/0")
    (tmp / "positions.vcf").write_text("\n".join(pos) + "\n")
    vh = ["##fileformat=VCFv4.2", "##contig=<ID=chrT,length=100000>",
          '##FILTER=<ID=LowQual,Description="x">', '##ALT=<ID=NON_REF,Description="x">',
          '##INFO=<ID=END,Number=1,Type=Integer,Description="x">',
          '##FORMAT=<ID=GT,Number=1,Type=String,Description="x">', '##FORMAT=<ID=GQ,Number=1,Type=Integer,Description="x">',
          '##FORMAT=<ID=DP,Number=1,Type=Integer,Description="x">', '##FORMAT=<ID=PS,Number=1,Type=Integer,Description="x">',
          '##FORMAT=<ID=MIN_DP,Number=1,Type=Integer,Description="x">',
          "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS"]
    var = [(100, "A", "G", "PASS", "GT:GQ:DP:PS", "0|1:30:40:90"), (150, "C", "G", "PASS", "GT:GQ:DP:PS", "1|0:30:40:90"),
           (160, "C", "G", "PASS", "GT:GQ:DP:PS", "1|1:30:40:90"), (170, "C", "G", "PASS", "GT:GQ:DP", "0/1:30:40"),
           (200, "C", "T", "PASS", "GT:GQ:DP:PS", "1|0:30:30:90"), (500, "T", "C", "LowQual", "GT:GQ:DP", "0/1:3:40"),
           (600, "T", "C", "PASS", "GT:GQ:DP", "0/1:30:22"), (800, "A", "G", "PASS", "GT:GQ:DP", "0/1:30:22"),
           (900, "A", "G", "PASS", "GT:GQ:DP", "0/1:30:40"), (950, "A", "G", "PASS", "GT:GQ:DP:PS", "0|1:30:40:940")]
    (tmp / "ph.vcf").write_text("\n".join(vh + [f"chrT\t{p_}\t.\t{r}\t{a}\t30\t{f}\tF\t{fmt}\t{s}"
                                              for p_, r, a, f, fmt, s in var]) + "\n")
    blocks = [(1, 99, "0/0", 35), (101, 299, "0/0", 30), (300, 301, "0/0", 30), (302, 399, "0/0", 25),
              (400, 440, "0/0", 40), (441, 460, "0/0", 5), (475, 490, "./.", 0), (501, 599, "0/0", 40),
              (601, 799, "0/0", 40), (801, 899, "0/0", 21), (901, 949, "0/0", 40)]
    g = [f"chrT\t{s}\t.\tN\t<NON_REF>\t0\t.\tEND={e_}\tGT:GQ:MIN_DP\t{gt}:50:{dp}" for s, e_, gt, dp in blocks]
    g += [f"chrT\t{p_}\t.\t{r}\t{a},<NON_REF>\t30\t{f}\t.\t{fmt.replace(':PS', '')}\t{s.rsplit(':', 1)[0] if 'PS' in fmt else s}"
          for p_, r, a, f, fmt, s in var]
    g.sort(key=lambda l: int(l.split("\t")[1]))
    (tmp / "g.vcf").write_text("\n".join(vh + g) + "\n")
    for f in ("ph.vcf", "g.vcf"):
        subprocess.run([BGZIP, "-f", str(tmp / f)], check=True)
        subprocess.run([BCFTOOLS, "index", "-t", str(tmp / (f + ".gz"))], check=True)
    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph.vcf.gz", "--gvcf", tmp / "g.vcf.gz",
            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv", "--sex-table", SEX_M,
            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in.vcf", "--out-positions", tmp / "pos.tsv",
            "--out-pairs", tmp / "pr.tsv")
    check("prepare: exit 0", p.returncode == 0, p.stderr[-400:])
    st = {r["id"]: r for r in table(tmp / "pos.tsv")}
    check("prepare: positions of the panel's entries only", "rsZ1" not in st and len(st) == 13, sorted(st))
    check("a sample with one X: entries on other chromosomes are read as two copies",
          {r["copies"] for r in st.values()} == {"2"}, {r["copies"] for r in st.values()})
    check("variant: record with verdict and depth", st["rsA1"]["state"] == "variant" and st["rsA1"]["genotype"] == "0|1"
          and st["rsA1"]["phase_set"] == "90" and st["rsA1"]["depth"] == "40", st["rsA1"])
    check("no call: another verdict of the caller", st["rsB1"]["state"] == "no call" and "LowQual" in st["rsB1"]["reason"], st["rsB1"])
    check("no call: depth below the gate of the class", st["rsB2"]["state"] == "no call" and
          "depth 22 below 25" in st["rsB2"]["reason"] and st["rsB2"]["min_depth"] == "25", st["rsB2"])
    check("the same depth passes the gate of another class", st["rsC1"]["state"] == "variant" and st["rsC1"]["min_depth"] == "20")
    check("reference: blocks over every base, the lowest depth counts", st["rsA3"]["state"] == "reference" and
          st["rsA3"]["depth"] == "25" and st["rsC2"]["state"] == "reference" and st["rsC2"]["depth"] == "21", st["rsA3"])
    check("no call: reference block below the gate", st["rsA5"]["state"] == "no call" and "depth 5 below 20" in st["rsA5"]["reason"])
    check("no call: no record and no block", st["rsA6"]["state"] == "no call" and "no reference block" in st["rsA6"]["reason"])
    check("no call: block not genotyped as reference", st["rsA7"]["state"] == "no call" and
          "not genotyped as reference" in st["rsA7"]["reason"], st["rsA7"])
    check("genotype quality: of the call record, of the blocks, not given without a record",
          (st["rsA1"]["genotype_quality"], st["rsA3"]["genotype_quality"], st["rsA6"]["genotype_quality"],
           st["rsB1"]["genotype_quality"]) == ("30", "50", "not given", "3"),
          [st[k]["genotype_quality"] for k in ("rsA1", "rsA3", "rsA6", "rsB1")])
    check("position of interest marked", st["rsA4"]["role"] == "position of interest" and st["rsA4"]["state"] == "reference"
          and st["rsA1"]["role"] == "allele-defining")
    body = [l.split("\t") for l in (tmp / "in.vcf").read_text().splitlines() if not l.startswith("#")]
    at = {int(x[1]): x for x in body}
    check("call file: variant and reference positions only", sorted(at) == [100, 200, 300, 400, 800, 820, 900, 950], sorted(at))
    check("call file: variant record with genotype and phase set", at[100][3:5] == ["A", "G"] and at[100][8] == "GT:PS:DP"
          and at[100][9] == "0|1:90:40", at[100])
    check("call file: reference genotype with the alleles of the engine", at[300][2:5] == ["rsA3", "ACGT", "A,ACGTCGT"]
          and at[300][9].startswith("0/0"), at[300])
    check("a missing position is never written as reference", not {450, 470, 480, 500, 600} & set(at))
    check("a call that is no position of the engine is not passed on", not {150, 160, 170, 700} & set(at))
    pr = {(r["variant_a"], r["variant_b"]): r["statement"] for r in table(tmp / "pr.tsv")}
    s1 = pr[("rsA1", "second (rsA2)")]
    check("pair phased together: trans, calls between counted", s1.startswith("phased by the caller") and
          "opposite chromosomes (trans)" in s1 and "1 other phased heterozygous call(s)" in s1 and "(90)" in s1, s1)
    check("pair not phased together: the text of the table", pr[("rsA1", "rsA8")].startswith("UNPHASED TEXT B.") and
          "0|1" in pr[("rsA1", "rsA8")] and pr[("rsA2", "rsA9")].startswith("UNPHASED TEXT C."), pr[("rsA2", "rsA9")])
    check("pair with a no call: not assessed", pr[("rsB1", "rsB2")].startswith("not assessed: no call at rsB1"), pr[("rsB1", "rsB2")])
    check("pair not both heterozygous: not at issue", pr[("rsC1", "rsC2")].startswith("phase not at issue"), pr[("rsC1", "rsC2")])
    check("pair with an unknown variant: not assessed", "rsQ9 is not a position of the engine" in pr[("rsC1", "rsQ9")])
    # a variant record of the gVCF that the call file does not have
    g3 = g + ["chrT\t400\t.\tG\tA,<NON_REF>\t30\tPASS\t.\tGT:GQ:DP\t0/1:28:40"]
    g3.sort(key=lambda l: int(l.split("\t")[1]))
    (tmp / "g3.vcf").write_text("\n".join(vh + g3) + "\n")
    subprocess.run([BGZIP, "-f", str(tmp / "g3.vcf")], check=True)
    subprocess.run([BCFTOOLS, "index", "-t", str(tmp / "g3.vcf.gz")], check=True)
    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph.vcf.gz", "--gvcf", tmp / "g3.vcf.gz",
            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv", "--sex-table", SEX_M,
            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in3.vcf", "--out-positions", tmp / "pos3.tsv",
            "--out-pairs", tmp / "pr3.tsv")
    st3 = {r["id"]: r for r in table(tmp / "pos3.tsv")} if p.returncode == 0 else {}
    check("no call: the gVCF has a variant record the call file does not have", st3.get("rsA4", {}).get("state") == "no call"
          and "variant record at chrT:400 (verdict PASS)" in st3["rsA4"]["reason"] and st3["rsA4"]["genotype_quality"] == "28",
          st3.get("rsA4"))
    check("that position is not written to the call file",
          not any(l.startswith("chrT\t400\t") for l in (tmp / "in3.vcf").read_text().splitlines()))
    check("every other position is as before",
          all(st3[k]["state"] == st[k]["state"] for k in st if k != "rsA4"))
    # cis
    (tmp / "ph2.vcf").write_text("\n".join(vh + [f"chrT\t{p_}\t.\t{r}\t{a}\t30\t{f}\tF\t{fmt}\t{s.replace('1|0:30:30', '0|1:30:30')}"
                                               for p_, r, a, f, fmt, s in var]) + "\n")
    subprocess.run([BGZIP, "-f", str(tmp / "ph2.vcf")], check=True)
    subprocess.run([BCFTOOLS, "index", "-t", str(tmp / "ph2.vcf.gz")], check=True)
    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph2.vcf.gz", "--gvcf", tmp / "g.vcf.gz",
            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv", "--sex-table", SEX_M,
            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in2.vcf", "--out-positions", tmp / "pos2.tsv",
            "--out-pairs", tmp / "pr2.tsv")
    check("pair phased together: cis", p.returncode == 0 and "same chromosome (cis)" in table(tmp / "pr2.tsv")[0]["statement"],
          p.stderr)

    # ---- one copy: GENEX on the X chromosome of the sex table outside its two-copy region, GENEY inside it
    (tmp / "entries_x.tsv").write_text(
        "# note\n" + cols + "\n"
        "GENEA\t1\tr\tdrug a\tinformational\tI - x\tkv a\tev a\tSNP\tchrT\t0\t1000\n"
        "GENEX\t1\tr\tdrug x\tprescriptive\tP - x\tkv x\tev x\tSNP\tchrU\t500\t900\n"
        "GENEY\t1\tr\tdrug y\tprescriptive\tP - x\tkv y\tev y\tSNP\tchrU\t100\t140\n")
    posx = pos[:5] + ["chrT\t100\trsA1\tA\tG\t.\tPASS\tPX=GENEA\tGT\t0/0"] + [
        f"chrU\t{p_}\t{i}\tA\tG\t.\tPASS\tPX={g_}\tGT\t0/0" for p_, i, g_ in (
            (120, "rsY1", "GENEY"), (600, "rsX1", "GENEX"), (650, "rsX2", "GENEX"), (700, "rsX3", "GENEX"),
            (750, "rsX4", "GENEX"), (800, "rsX5", "GENEX"))]
    (tmp / "positions_x.vcf").write_text("\n".join(posx) + "\n")
    vhx = vh[:2] + ["##contig=<ID=chrU,length=100000>", '##FORMAT=<ID=AF,Number=1,Type=Float,Description="x">'] + vh[2:]
    varx = [("chrT", 100, "GT:GQ:DP:PS", "0|1:30:40:90"), ("chrU", 650, "GT:GQ:DP:AF", "1/1:30:15:0.98"),
            ("chrU", 700, "GT:GQ:DP:AF", "0/1:30:40:0.31")]
    (tmp / "phx.vcf").write_text("\n".join(vhx + [f"{c}\t{p_}\t.\tA\tG\t30\tPASS\tF\t{fmt}\t{s}"
                                                 for c, p_, fmt, s in varx]) + "\n")
    blocksx = [("chrT", 1, 99, "0/0", 35), ("chrU", 100, 140, "0/0", 14), ("chrU", 590, 649, "0/0", 14),
               ("chrU", 651, 699, "0/0", 40), ("chrU", 701, 760, "0/0", 12), ("chrU", 790, 810, "./.", 30)]
    gx = [f"{c}\t{s}\t.\tN\t<NON_REF>\t0\t.\tEND={e_}\tGT:GQ:MIN_DP\t{gt}:50:{dp}" for c, s, e_, gt, dp in blocksx]
    gx += [f"{c}\t{p_}\t.\tA\tG,<NON_REF>\t30\tPASS\t.\t{fmt.replace(':PS', '')}\t{s.rsplit(':', 1)[0] if 'PS' in fmt else s}"
           for c, p_, fmt, s in varx]
    gx.sort(key=lambda l: (l.split("\t")[0], int(l.split("\t")[1])))
    (tmp / "gx.vcf").write_text("\n".join(vhx + gx) + "\n")
    for f_ in ("phx.vcf", "gx.vcf"):
        subprocess.run([BGZIP, "-f", str(tmp / f_)], check=True)
        subprocess.run([BCFTOOLS, "index", "-t", str(tmp / (f_ + ".gz"))], check=True)
    (tmp / "pairs_x.tsv").write_text("entry\tvariant_a\tvariant_b\tname_a\tname_b\tdistance\tif_unphased\n"
                                     "GENEX\trsX1\trsX2\trsX1\trsX2\t50 b\tUNPHASED TEXT X.\n")

    def prep_x(sex, tag, rules_file="rules.tsv"):
        q = run(PREP, "--positions-vcf", tmp / "positions_x.vcf", "--phased-vcf", tmp / "phx.vcf.gz", "--gvcf", tmp / "gx.vcf.gz",
                "--entries-table", tmp / "entries_x.tsv", "--rules-table", tmp / rules_file, "--pairs-table", tmp / "pairs_x.tsv",
                "--sex-table", sex, "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / f"in_{tag}.vcf",
                "--out-positions", tmp / f"pos_{tag}.tsv", "--out-pairs", tmp / f"pr_{tag}.tsv")
        return q, ({r["id"]: r for r in table(tmp / f"pos_{tag}.tsv")} if q.returncode == 0 else {})
    q, xm = prep_x(SEX_M, "xm")
    check("one X: exit 0", q.returncode == 0, q.stderr[-400:])
    check("one X: reference at the single-copy gate, written as one allele", xm["rsX1"]["state"] == "reference" and
          xm["rsX1"]["genotype"] == "0" and xm["rsX1"]["copies"] == "1" and xm["rsX1"]["min_depth"] == "13" and
          "one copy" in xm["rsX1"]["reason"], xm.get("rsX1"))
    check("one X: a homozygous variant is written as one allele, without a phase set", xm["rsX2"]["state"] == "variant" and
          xm["rsX2"]["genotype"] == "1" and xm["rsX2"]["phase_set"] == "." and xm["rsX2"]["depth"] == "15", xm.get("rsX2"))
    check("one X: a heterozygous genotype is a no call, with the allele fraction", xm["rsX3"]["state"] == "no call" and
          "heterozygous genotype 0/1 at chrU:700 where the sample has one copy, allele fraction 0.31" in xm["rsX3"]["reason"],
          xm.get("rsX3"))
    check("allele fraction: of the record of the call file as the caller gives it, not given where the record "
          "has none, not applicable where the call file has no record",
          (xm["rsX2"]["allele_fraction"], xm["rsX3"]["allele_fraction"], xm["rsA1"]["allele_fraction"],
           xm["rsX1"]["allele_fraction"]) == ("0.98", "0.31", "not given",
                                              "not applicable: no record of the call file at the position"),
          [xm[k]["allele_fraction"] for k in ("rsX2", "rsX3", "rsA1", "rsX1")])
    check("allele fraction: the column stands after the genotype, and no cell of it is empty",
          (tmp / "pos_xm.tsv").read_text().splitlines()[2].split("\t")[-3:] == ["genotype", "allele_fraction", "phase_set"]
          and all(r["allele_fraction"] for r in xm.values()), (tmp / "pos_xm.tsv").read_text().splitlines()[2])
    check("one X: below the single-copy gate, and a block not genotyped as reference: no call",
          "depth 12 below 13" in xm["rsX4"]["reason"] and "not genotyped as reference" in xm["rsX5"]["reason"]
          and xm["rsX4"]["state"] == xm["rsX5"]["state"] == "no call", (xm.get("rsX4"), xm.get("rsX5")))
    check("one X: an entry inside a two-copy region, and one on another chromosome, keep class gate and two alleles",
          xm["rsY1"]["copies"] == "2" and "depth 14 below 25" in xm["rsY1"]["reason"] and
          xm["rsA1"]["copies"] == "2" and xm["rsA1"]["genotype"] == "0|1", (xm.get("rsY1"), xm.get("rsA1")))
    bodyx = {(x[0], int(x[1])): x for x in (l.split("\t") for l in (tmp / "in_xm.vcf").read_text().splitlines()
                                            if not l.startswith("#"))}
    check("one X: call file holds one allele at every position of the entry, nothing for a no call",
          sorted(bodyx) == [("chrT", 100), ("chrU", 600), ("chrU", 650)] and bodyx[("chrU", 600)][8:] == ["GT:DP", "0:14"]
          and bodyx[("chrU", 650)][8:] == ["GT:DP", "1:15"] and bodyx[("chrT", 100)][9] == "0|1:90:40", sorted(bodyx))
    notes_x = [l for l in (tmp / "pos_xm.tsv").read_text().splitlines() if l.startswith("#")]
    check("one X: the positions table names sex, source and the entries read as present once",
          any("sex: male (depth)" in l and "present once: GENEX;" in l and "single_x_min_depth 13" in l for l in notes_x), notes_x)
    check("one X: a pair of the entry is not at issue", table(tmp / "pr_xm.tsv")[0]["statement"].startswith("phase not at issue"),
          table(tmp / "pr_xm.tsv")[0]["statement"])
    for sex_, tag_ in ((SEX_F, "xf"), (SEX_N, "xn")):
        q, xo = prep_x(sex_, tag_)
        check(f"two X or sex not determined ({tag_}): class gate, two alleles, heterozygous call kept",
              q.returncode == 0 and {r["copies"] for r in xo.values()} == {"2"} and "depth 14 below 25" in xo["rsX1"]["reason"]
              and "depth 15 below 25" in xo["rsX2"]["reason"] and xo["rsX3"]["state"] == "variant"
              and xo["rsX3"]["genotype"] == "0/1" and "present once: none;" in (tmp / f"pos_{tag_}.tsv").read_text(),
              (q.stderr[-200:], xo.get("rsX1")))
    (tmp / "rules_nox.tsv").write_text((tmp / "rules.tsv").read_text().replace("single_x_min_depth\t13\n", ""))
    q, _ = prep_x(SEX_M, "xbad", "rules_nox.tsv")
    check("a rules table without single_x_min_depth is refused", q.returncode == 1 and "single_x_min_depth" in q.stderr, q.stderr)
    (tmp / "sex_bad.tsv").write_text((tmp / "sex_m.tsv").read_text().replace("chrU:1-150", "chrU:1_150"))
    q, _ = prep_x(tmp / "sex_bad.tsv", "xbad2")
    check("a sex table with an unreadable region is refused", q.returncode == 1 and "chromosome:first-last" in q.stderr, q.stderr)

    # ---- pgx_reference_regions.py
    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",
            "--rules-table", tmp / "rules.tsv", "--out", tmp / "regions.bed")
    check("regions: no padding value in the rules table is refused", p.returncode != 0 and "reference_window_padding" in p.stderr, p.stderr)
    (tmp / "rules_nolead.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\t10\n")
    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",
            "--rules-table", tmp / "rules_nolead.tsv", "--out", tmp / "regions.bed")
    check("regions: no lead-in value in the rules table is refused", p.returncode != 0 and "reference_lead_in" in p.stderr, p.stderr)
    (tmp / "rules_pad.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\t10\n"
                                       "reference_lead_in_distance\t50\nreference_lead_in_length\t0\n")
    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",
            "--rules-table", tmp / "rules_pad.tsv", "--out", tmp / "regions.bed")
    got = [tuple(l.split("\t")) for l in (tmp / "regions.bed").read_text().splitlines()] if p.returncode == 0 else []
    want = [("chrT", "89", "110", "GENEA"), ("chrT", "189", "210", "GENEA"), ("chrT", "289", "313", "GENEA"),
            ("chrT", "389", "410", "GENEA"), ("chrT", "439", "510", "GENEA,GENEB"), ("chrT", "589", "610", "GENEB"),
            ("chrT", "789", "830", "GENEC"), ("chrT", "889", "910", "GENEA"), ("chrT", "939", "960", "GENEA")]
    check("regions: padded windows, merged where they touch, entries named", got == want, got)
    check("regions: a position of another gene gives no window", not any(int(a) <= 699 < int(b) for _, a, b, _ in got), got)
    def regions_with(distance, length):
        (tmp / "rules_lead.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\t10\n"
                                            f"reference_lead_in_distance\t{distance}\nreference_lead_in_length\t{length}\n")
        q = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",
                "--rules-table", tmp / "rules_lead.tsv", "--out", tmp / "regions_lead.bed")
        return [tuple(l.split("\t")) for l in (tmp / "regions_lead.bed").read_text().splitlines()] if q.returncode == 0 else []
    check("regions: a lead-in window before the first window of the chromosome",
          regions_with(50, 20) == [("chrT", "19", "39", "lead-in")] + want, regions_with(50, 20)[:2])
    check("regions: no lead-in when it does not fit before the first window", regions_with(80, 20) == want)
    (tmp / "rules_pad0.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\t0\n"
                                        "reference_lead_in_distance\t0\nreference_lead_in_length\t0\n")
    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",
            "--rules-table", tmp / "rules_pad0.tsv", "--out", tmp / "regions0.bed")
    got0 = [l.split("\t")[:3] for l in (tmp / "regions0.bed").read_text().splitlines()] if p.returncode == 0 else []
    check("regions: without padding a window is the reference allele", ["chrT", "299", "303"] in got0 and ["chrT", "99", "100"] in got0, got0)
    (tmp / "entries_none.tsv").write_text("# note\n" + cols + "\nGENEQ\t1\tr\tdrug q\tinformational\tI - x\tkv\tev\tSNP\n")
    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries_none.tsv",
            "--rules-table", tmp / "rules_pad.tsv", "--out", tmp / "regions_none.bed")
    check("regions: no position of any entry is refused", p.returncode != 0 and "no position" in p.stderr, p.stderr)

    # ---- pgx_table.py
    ph = ["sample", "entry", "chrom", "pos", "id", "ref", "alt", "role", "state", "reason", "depth", "min_depth",
          "genotype", "phase_set", "copies"]

    def prow(entry, pos_, vid, state, reason="r", role="allele-defining", copies="2"):
        return ["S", entry, "chrT", str(pos_), vid, "A", "G", role, state, reason, "30", "20", "0/0", ".", copies]
    prow_all = [prow("GENEA", 100, "rsA1", "variant"), prow("GENEA", 200, "rsA2", "reference"),
                prow("GENEA", 400, "rsA4", "no call", "why poi", "position of interest"),
                prow("GENEB", 500, "rsB1", "no call", "caller verdict LowQual at chrT:500"),
                prow("GENEB", 600, "rsB2", "no call", "depth 22 below 25"), prow("GENEB", 610, "rsB3", "reference"),
                prow("GENEC", 800, "rsC1", "variant"), prow("GENED", 850, "rsD1", "no call", "x"),
                prow("GENEE", 900, "rsE1", "reference"), prow("GENEF", 950, "rsF1", "reference")]
    (tmp / "p.tsv").write_text("# n\n" + "\t".join(ph) + "\n" + "\n".join("\t".join(r) for r in prow_all) + "\n")
    (tmp / "pp.tsv").write_text("sample\tentry\tvariant_a\tvariant_b\tstatement\nS\tGENEA\trsA1\trsA2\tSTATEMENT ONE\n"
                                "S\tGENEA\trsA1\trsA8\tSTATEMENT TWO\n")
    (tmp / "ov.tsv").write_text("# n\nentry\treporting_class\treason\nGENEE\tinformational\tREASON E\n")
    (tmp / "pend.tsv").write_text("# n\nentry\tallele_class\nGENEA\trepeat class\nGENED\tstructural class\nGENED\tsecond class\n")
    (tmp / "gd.tsv").write_text("chrT\t0\t1000\tGENEA\t40000\nchrT\t1000\t2000\tGENEB\t30000\nchrT\t2000\t3000\tGENEC\t21000\n"
                                "chrT\t3000\t4000\tGENED\t40000\nchrT\t4000\t5000\tGENEE\t22000\nchrT\t5000\t6000\tGENEF\t40000\n")

    def dip(label, phen, a1=("*1", "Normal function"), a2=("*3", "No function"), score=None):
        return {"label": label, "phenotypes": phen, "activityScore": score,
                "allele1": {"name": a1[0], "function": a1[1]}, "allele2": {"name": a2[0], "function": a2[1]}}
    report = {"dataVersion": "data-9", "genes": {
        "GENEA": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True,
                  "sourceDiplotypes": [dip("*1/*3", ["Intermediate"], score="1.0")],
                  "messages": [{"message": "first\nnote<br><br>of <a href=\"made-up\">two</a> lines, 3 < 4"}, {"message": "second note"}]},
        "GENEB": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True,
                  "sourceDiplotypes": [dip("*1/*1", ["Normal"])], "messages": []},
        "GENEC": {"callSource": "MATCHER", "phased": False, "effectivelyPhased": False,
                  "sourceDiplotypes": [dip("*1/*4", []), dip("*2/*3", [])], "messages": []},
        "GENED": {"callSource": "NONE", "phased": False, "effectivelyPhased": False,
                  "sourceDiplotypes": [dip("Unknown/Unknown", ["No Result"])], "messages": []},
        "GENEE": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True,
                  "sourceDiplotypes": [dip("*1/*1", ["Normal"])], "messages": []},
        "GENEF": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True,
                  "sourceDiplotypes": [dip("Unknown/Unknown", ["No Result"])], "messages": []},
        "GENEZ": {"callSource": "MATCHER", "sourceDiplotypes": [dip("*9/*9", ["x"])]}}}
    (tmp / "report.json").write_text(json.dumps(report))
    (tmp / "defs.tsv").write_text("gene\tallele_definition_date\nGENEA\t2026-01-02\nGENEZ\t2020-01-01\n")

    def make(out, sub_sum):
        (tmp / "sd.tsv").write_text(f"chrT\t0\t1000\tGENEA,GENEB\t{sub_sum}\nchrT\t5000\t6000\tGENEF\t{sub_sum}\n")
        p = run(TABLE, "--sample", "S", "--entries-table", tmp / "entries.tsv", "--overrides-table", tmp / "ov.tsv",
                "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",
                "--pairs", tmp / "pp.tsv", "--sex-table", SEX_M, "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",
                "--engine-report", tmp / "report.json", "--engine-version", "EngineX 9.9", "--definitions", tmp / "defs.tsv",
                "--out", tmp / out)
        return p, ({(r["entry"], r["allele_class"]): r for r in table(tmp / out)} if p.returncode == 0 else {})
    p, t = make("t.tsv", 35000)
    check("table: exit 0", p.returncode == 0, p.stderr[-400:])
    a = t[("GENEA", ".")]
    check("one row per entry and per pending class", len(t) == 9 and ("GENEZ", ".") not in t, sorted(t))
    check("result as the engine gives it", a["diplotype"] == "*1/*3" and a["phenotype"] == "Intermediate" and
          a["activity_score"] == "1.0" and a["allele_function"] == "*1: Normal function; *3: No function" and
          a["engine_phased"] == "yes" and a["not_assessed_reason"] == ".", a)
    check("a no call at a position of interest does not gate", a["positions_defining"] == "2" and a["positions_no_call"] == "0")
    check("engine, versions and notes", a["engine"] == "EngineX" and a["engine_version"] == "EngineX 9.9" and
          a["engine_data_version"] == "data-9" and a["allele_definition_date"] == "2026-01-02" and
          a["engine_notes"] == "first note of two lines, 3 < 4 | second note", a["engine_notes"])
    check("phase statements of the entry's pairs", a["phase_statement"] ==
          "rsA1 with rsA2: STATEMENT ONE | rsA1 with rsA8: STATEMENT TWO", a["phase_statement"])
    b = t[("GENEB", ".")]
    check("not assessed: no call at defining positions, listed", b["diplotype"] == "not assessed" == b["phenotype"] and
          "2 of 3 allele-defining positions" in b["not_assessed_reason"] and
          b["no_call_positions"] == "chrT:500 rsB1 (caller verdict LowQual at chrT:500); chrT:600 rsB2 (depth 22 below 25)", b)
    c = t[("GENEC", ".")]
    check("alternatives joined by OR, phenotype not assigned", c["diplotype"] == "*1/*4 OR *2/*3" and
          c["phenotype"] == "not assigned by the engine" and c["engine_phased"] == "no" and
          c["class_note"] == "note R" and c["reporting_class"] == "research tier", c)
    dd = t[("GENED", ".")]
    check("no caller of its own: the text of the rules table, no gate applied", dd["diplotype"] == "no caller text" and
          dd["not_assessed_reason"] == "." and dd["engine"] == "." and dd["positions_defining"] == ".", dd)
    ee = t[("GENEE", ".")]
    check("override: both classes and the reason; gate of the design class", ee["reporting_class"] == "informational" and
          ee["reporting_class_design"] == "prescriptive" and ee["class_reason"] == "REASON E" and ee["class_note"] == "note I"
          and ee["diplotype"] == "not assessed" and "gene interval 22.0 below 25" in ee["not_assessed_reason"], ee)
    check("engine without a diplotype: not assessed", t[("GENEF", ".")]["not_assessed_reason"] == "the engine returned no diplotype")
    check("pending: a row per allele class", t[("GENEA", "repeat class")]["diplotype"] == "pending text" and
          t[("GENED", "second class")]["row_type"] == "allele class" and t[("GENED", "structural class")]["drug_class"] == "drug d")
    check("pending classes named in the row of the entry", a["pending_allele_classes"] ==
          "repeat class: pending validation, a result without it is not a negative one" and b["pending_allele_classes"] == ".")
    # The pending table with the two columns that drive the depth facts: the table step reads neither.
    plain_pending = (tmp / "pend.tsv").read_text()
    (tmp / "pend.tsv").write_text(
        "# n\nentry\tallele_class\tdepth_facts\tcompare_with\nGENEA\trepeat class\tno\tnot applicable\n"
        "GENED\tstructural class\tyes\tGENEA\nGENED\tsecond class\tno\tnot applicable\n")
    p_marked, _t_marked = make("t_marked.tsv", 35000)
    (tmp / "pend.tsv").write_text(plain_pending)
    check("pending: the columns of the depth facts change no cell of the table", p_marked.returncode == 0 and
          (tmp / "t_marked.tsv").read_bytes() == (tmp / "t.tsv").read_bytes(), p_marked.stderr[-300:])
    check("status, origin and copy number text on every row", all(
        r["status"] == STATUS and r["origin_note"] == ORIGIN and r["copy_number_note"] == CN for r in t.values()))
    check("sex and its source on every row; entries on other chromosomes read as two copies", all(
        r["sex"] == "male" and r["sex_source"] == "depth" and r["copies"] == "2" for r in t.values()))
    q = run(CELLS, "--table", tmp / "t.tsv")
    check("no empty cell", q.returncode == 0, q.stderr)
    notes = [l for l in (tmp / "t.tsv").read_text().splitlines() if l.startswith("#")]
    check("header: engine, data, dates of the panel's entries only, status", "EngineX 9.9" in notes[0] and "data-9" in notes[0]
          and "GENEA 2026-01-02" in notes[1] and "GENEZ" not in notes[1] and STATUS in notes[2], notes[:3])
    check("no depth of the call alignment given: the cell reads '.'", a["gene_mean_depth_calls"] == ".", a["gene_mean_depth_calls"])
    (tmp / "gdc.tsv").write_text("chrT\t0\t1000\tGENEA\t500\nchrT\t1000\t2000\tGENEB\t30000\n")
    (tmp / "sd.tsv").write_text("chrT\t0\t1000\tGENEA,GENEB\t35000\nchrT\t5000\t6000\tGENEF\t35000\n")
    p = run(TABLE, "--sample", "S", "--entries-table", tmp / "entries.tsv", "--overrides-table", tmp / "ov.tsv",
            "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",
            "--pairs", tmp / "pp.tsv", "--sex-table", SEX_M, "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",
            "--call-gene-depth", tmp / "gdc.tsv", "--depth-source", "SOURCE ONE", "--call-depth-source", "SOURCE TWO",
            "--engine-report", tmp / "report.json", "--engine-version", "EngineX 9.9", "--definitions", tmp / "defs.tsv",
            "--out", tmp / "tc.tsv")
    tc = {(r["entry"], r["allele_class"]): r for r in table(tmp / "tc.tsv")} if p.returncode == 0 else {}
    check("depth on the alignment of the calls beside the depth that gates",
          p.returncode == 0 and tc[("GENEA", ".")]["gene_mean_depth_calls"] == "0.5" and tc[("GENEA", ".")]["gene_mean_depth"] == "40.0"
          and tc[("GENEA", ".")]["diplotype"] == a["diplotype"] and tc[("GENEC", ".")]["gene_mean_depth_calls"] == ".", p.stderr[-300:])
    notes_c = [l for l in (tmp / "tc.tsv").read_text().splitlines() if l.startswith("#")]
    check("the two depth sources are named in the notes", any("(the gates): SOURCE ONE" in l for l in notes_c)
          and any("(no gate): SOURCE TWO" in l for l in notes_c), notes_c)
    check("no empty cell with the extra depth", run(CELLS, "--table", tmp / "tc.tsv").returncode == 0)
    p, t2 = make("t2.tsv", 28000)
    check("sub-panel below the gate of a class: that class not assessed, others keep their result",
          "sub-panel 28.0 below 30" in t2[("GENEB", ".")]["not_assessed_reason"] and t2[("GENEA", ".")]["diplotype"] == "*1/*3"
          and "sub-panel 28.0 below 30" in t2[("GENEE", ".")]["not_assessed_reason"], t2[("GENEB", ".")]["not_assessed_reason"])
    p, t3 = make("t3.tsv", 15000)
    check("sub-panel below the floor: no result at all", all(
        "below 20: no pharmacogenomic result" in t3[(g_, ".")]["not_assessed_reason"]
        for g_ in ("GENEA", "GENEB", "GENEC", "GENEE", "GENEF")) and t3[("GENED", ".")]["diplotype"] == "no caller text")
    (tmp / "ovbad.tsv").write_text("entry\treporting_class\treason\nGENEQ\tinformational\tx\n")
    p = run(TABLE, "--sample", "S", "--entries-table", tmp / "entries.tsv", "--overrides-table", tmp / "ovbad.tsv",
            "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",
            "--pairs", tmp / "pp.tsv", "--sex-table", SEX_M, "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",
            "--engine-report", tmp / "report.json", "--engine-version", "v", "--out", tmp / "bad.tsv")
    check("an override for an entry the panel does not have is refused", p.returncode == 1 and "GENEQ" in p.stderr, p.stderr)

    # ---- pgx_table.py, an entry present once (GENEX) beside one inside a two-copy region (GENEY)
    def px_rows(copies_x):
        return "# n\n" + "\t".join(ph) + "\n" + "\n".join("\t".join(r) for r in (
            prow("GENEA", 100, "rsA1", "variant"), prow("GENEX", 600, "rsX1", "reference", copies=copies_x),
            prow("GENEX", 650, "rsX2", "variant", copies=copies_x), prow("GENEY", 120, "rsY1", "reference"))) + "\n"
    (tmp / "px1.tsv").write_text(px_rows("1"))
    (tmp / "px2.tsv").write_text(px_rows("2"))
    (tmp / "ppx.tsv").write_text("sample\tentry\tvariant_a\tvariant_b\tstatement\n")
    (tmp / "ovx.tsv").write_text("entry\treporting_class\treason\n")
    (tmp / "pendx.tsv").write_text("entry\tallele_class\n")
    (tmp / "gdx.tsv").write_text("chrT\t0\t1000\tGENEA\t40000\nchrU\t500\t900\tGENEX\t5600\nchrU\t100\t140\tGENEY\t1200\n")
    (tmp / "sdx.tsv").write_text("chrT\t0\t1000\tGENEA\t35000\n")
    one = {"label": "*1", "phenotypes": ["Normal"], "activityScore": None,
           "allele1": {"name": "*1", "function": "Normal function"}, "allele2": None}

    def table_x(sex, positions_file, x_dips, out):
        rep = {"dataVersion": "data-9", "genes": {
            "GENEA": report["genes"]["GENEA"],
            "GENEX": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True, "sourceDiplotypes": x_dips,
                      "messages": []},
            "GENEY": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True,
                      "sourceDiplotypes": [dip("*1/*1", ["Normal"])], "messages": []}}}
        (tmp / "report_x.json").write_text(json.dumps(rep))
        q = run(TABLE, "--sample", "S", "--entries-table", tmp / "entries_x.tsv", "--overrides-table", tmp / "ovx.tsv",
                "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pendx.tsv", "--positions", tmp / positions_file,
                "--pairs", tmp / "ppx.tsv", "--sex-table", sex, "--gene-depth", tmp / "gdx.tsv",
                "--subpanel-depth", tmp / "sdx.tsv", "--engine-report", tmp / "report_x.json", "--engine-version", "EngineX 9.9",
                "--out", tmp / out)
        return q, ({r["entry"]: r for r in table(tmp / out)} if q.returncode == 0 else {})
    q, tx = table_x(SEX_M, "px1.tsv", [one], "tx.tsv")
    check("one X: table exits 0", q.returncode == 0, q.stderr[-400:])
    gx_ = tx.get("GENEX", {})
    check("one X: the result is one allele, written as hemizygous", gx_.get("diplotype") == "*1 (hemizygous)" and
          gx_.get("phenotype") == "Normal" and gx_.get("allele_function") == "*1: Normal function", gx_)
    check("one X: gene gate is single_x_min_depth (14.0 passes 13, would fail 25)", gx_.get("gene_mean_depth") == "14.0" and
          gx_.get("gene_min_depth") == "13" and gx_.get("not_assessed_reason") == ".", gx_)
    check("one X: column copies says what the entry was read as", gx_.get("copies", "").startswith("1: one chrU in this sample")
          and "hemizygous" in gx_["copies"] and tx["GENEY"]["copies"] == "2" and tx["GENEA"]["copies"] == "2" and
          tx["GENEY"]["gene_min_depth"] == "25" and tx["GENEY"]["diplotype"] == "*1/*1", (gx_.get("copies"), tx.get("GENEY")))
    notes_tx = [l for l in (tmp / "tx.tsv").read_text().splitlines() if l.startswith("#")]
    check("one X: the notes carry the statement on sex and the single-copy rule",
          any(l == "# sex: STATEMENT OF SEX male" for l in notes_tx) and
          any("outside chrU:1-150" in l and "gate 13" in l and "hemizygous" in l for l in notes_tx), notes_tx)
    check("one X: no empty cell", run(CELLS, "--table", tmp / "tx.tsv").returncode == 0)
    q, _ = table_x(SEX_M, "px1.tsv", [dip("*1/*1", ["Normal"])], "tx_bad.tsv")
    check("one X: an engine result of two alleles is refused", q.returncode == 1 and "two alleles" in q.stderr, q.stderr)
    q, _ = table_x(SEX_M, "px2.tsv", [one], "tx_bad2.tsv")
    check("a positions table that reads the entry differently from the sex table is refused",
          q.returncode == 1 and "positions table" in q.stderr, q.stderr)
    q, tf = table_x(SEX_F, "px2.tsv", [dip("*1/*1", ["Normal"])], "tf.tsv")
    check("two X: class gate (14.0 below 25), sex from the sample sheet on every row", q.returncode == 0 and
          "gene interval 14.0 below 25" in tf["GENEX"]["not_assessed_reason"] and tf["GENEX"]["copies"] == "2" and
          all(r["sex"] == "female" and r["sex_source"] == "sample sheet" for r in tf.values()), (q.stderr[-200:], tf.get("GENEX")))
    q, tn = table_x(SEX_N, "px2.tsv", [dip("*1/*1", ["Normal"])], "tn.tsv")
    check("sex not determined: read as two copies, and the row says so", q.returncode == 0 and
          tn["GENEX"]["copies"].startswith("not determined: read as 2") and tn["GENEX"]["gene_min_depth"] == "25" and
          tn["GENEY"]["copies"] == "2" and tn["GENEX"]["sex"] == "not determined", (q.stderr[-200:], tn.get("GENEX")))

    # ---- check_retired_names.py
    (tmp / "ret.tsv").write_text("# n\nentry\tretired\tcurrent\nGENEA\t*1A\t*1\nGENEA\t*2\t*3.002\nGENEB\t*17\tnone\n")

    def retired(rows):
        (tmp / "rt.tsv").write_text("# n\nentry\tdiplotype\tphenotype\n" + "\n".join("\t".join(r) for r in rows) + "\n")
        return run(RETIRED, "--table", tmp / "rt.tsv", "--retired", tmp / "ret.tsv", "--entry-column", "entry",
                   "--columns", "diplotype,phenotype")
    p = retired([["GENEA", "*1/*5", "x"], ["GENEA", "*20/*2.001", "x"], ["GENEA", "*3.002/*1", "x"],
                 ["GENEC", "*1A/*2", "*17"], ["GENEB", "*170/*1", "x"]])
    check("retired: longer names, sub-alleles and other entries pass", p.returncode == 0, p.stderr)
    p = retired([["GENEA", "*1A/*5", "x"]])
    check("retired: whole name fails and is named", p.returncode == 1 and "*1A" in p.stderr and "GENEA" in p.stderr, p.stderr)
    p = retired([["GENEA", "*5/*2", "x"], ["GENEB", "*1/*1", "carries *17 here"]])
    check("retired: found at the end of a cell and in another column", p.returncode == 1 and
          p.stderr.count("retired name") == 2, p.stderr)
    p = run(RETIRED, "--table", tmp / "rt.tsv", "--retired", tmp / "ret.tsv", "--entry-column", "entry", "--columns", "absent")
    check("retired: a column that is not there is an error, not a pass", p.returncode == 2, p.stderr)

real = REPO / "assets"
ents = {r["symbol"]: r for r in table(real / "aWGS_AL_v2_pgx_entries.tsv")}
for f, col in (("pgx_reporting_overrides.tsv", "entry"), ("pgx_phase_pairs.tsv", "entry"),
               ("pgx_pending_alleles.tsv", "entry"), ("pgx_retired_nomenclature.tsv", "entry")):
    stray = sorted({r[col] for r in table(real / f)} - set(ents))
    check(f"the pipeline's {f}: every entry is an entry of the panel", not stray, stray)
pend = table(real / "pgx_pending_alleles.tsv")
check("the pipeline's pending table: a class is marked for the depth facts or not, and nothing else",
      all(r.get("depth_facts") in ("yes", "no") for r in pend), [r.get("depth_facts") for r in pend])
check("the pipeline's pending table: a marked class names the entry to compare with, an entry of the panel that "
      "is not its own; no other class names one",
      all((r["compare_with"] in ents and r["compare_with"] != r["entry"]) if r["depth_facts"] == "yes"
          else r["compare_with"] == "not applicable" for r in pend), [(r["entry"], r.get("compare_with")) for r in pend])
check("the pipeline's pending table: entry and class name one row", len({(r["entry"], r["allele_class"]) for r in pend}) == len(pend))
rl = {r["key"]: r["value"] for r in table(real / "pgx_rules.tsv")}
classes = {r["reporting_class"] for r in ents.values()}
check("the pipeline's rules: a note for every class of the panel", all(f"class_note:{c}" in rl for c in classes), classes)
check("the pipeline's rules: the depth gates of the sequencing procedure",
      (rl["subpanel_min_depth_any"], rl["subpanel_min_depth:prescriptive"], rl["gene_min_depth:prescriptive"]) == ("20", "30", "25"))
check("the pipeline's rules: the gate of an entry present once", rl.get("single_x_min_depth") == "13", rl.get("single_x_min_depth"))
check("the pipeline's entries: every entry has an interval", all(
    r["hg38_chrom"] and r["hg38_start"].isdigit() and r["hg38_end"].isdigit() for r in ents.values()))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
