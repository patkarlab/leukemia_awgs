#!/usr/bin/env python3
"""
test_small_variant_annotation.py

bin/join_variant_sources.py and bin/small_variant_table.py on constructed
files: two made-up frequency sources ("PopA genomes/exomes", extracts over a
region) and one classification source; made-up sequence, coordinates and
gene names.

join_variant_sources.py
  1. a row carries the values of the source record with its exact allele
  2. another allele at the same position carries nothing
  3. a multi-part FILTER is carried comma-joined
  4. a row outside the regions of an extract has no COVERED flag
  5. the self-test passes on sound sources and its report adds up
  6. a source without VERSION.tsv, and an unknown source, fail loudly
  7. versions and download dates are in the output header

small_variant_table.py
  8. every row comes out; highest population frequency is the highest over
     populations and over both sources
  9. status wording: absent from both; listed; fails its filter; not
     assessed outside the regions (never "absent")
 10. selection: by consequence; by a classification entry; refused above the
     frequency limit; kept above it by an "always" term; reason on every row
 11. VEP's own clinical significance is not a column
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JOIN = REPO / "bin" / "join_variant_sources.py"
TABLE = REPO / "bin" / "small_variant_table.py"
ENV_BIN = Path(os.environ.get("PYTHON", sys.executable)).parent
os.environ["PATH"] = f"{ENV_BIN}:{os.environ['PATH']}"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def write_vcf(path, info_defs, records, filters=("PASS", "f1", "f2")):
    plain = str(path)[:-3]
    with open(plain, "w") as fh:
        fh.write("##fileformat=VCFv4.2\n##contig=<ID=chrT,length=100000>\n")
        for f in filters:
            fh.write(f'##FILTER=<ID={f},Description="x">\n')
        for tag, typ in info_defs:
            fh.write(f'##INFO=<ID={tag},Number=1,Type={typ},Description="x">\n')
        fh.write("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n")
        for pos, vid, ref, alt, filt, info in sorted(records):
            fh.write(f"chrT\t{pos}\t{vid}\t{ref}\t{alt}\t.\t{filt}\t{info}\n")
    subprocess.run(["bgzip", "-f", plain], check=True)
    subprocess.run(["tabix", "-f", "-p", "vcf", str(path)], check=True)


def info_of(path):
    out = {}
    text = subprocess.run(["bcftools", "view", str(path)], capture_output=True, text=True, check=True).stdout
    head = [l for l in text.splitlines() if l.startswith("##")]
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        f = line.split("\t")
        out[(int(f[1]), f[3], f[4])] = dict((kv.split("=", 1) + ["yes"])[:2] for kv in f[7].split(";"))
    return head, out


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    pop = [("AC", "Integer"), ("AN", "Integer"), ("AF", "Float"), ("AF_x", "Float"), ("AF_y", "Float")]
    for name in ("g", "e"):
        (tmp / name).mkdir()
        (tmp / name / "regions.bed").write_text("chrT\t0\t5000\n")
        (tmp / name / "VERSION.tsv").write_text(f"version\tPopA v9\ndownloaded\t2026-01-0{1 if name == 'g' else 2}\nregions\tregions.bed\n")
    recs_g = [(100, ".", "A", "G", "PASS", "AC=5;AN=100;AF=0.05;AF_x=0.02;AF_y=0.3"),
              (100, ".", "A", "T", "PASS", "AC=1;AN=100;AF=0.01;AF_x=0.01;AF_y=0.0"),
              (200, ".", "C", "T", "f1;f2", "AC=0;AN=100;AF=0;AF_x=0;AF_y=0"),
              (300, ".", "G", "GA", "PASS", "AC=2;AN=100;AF=0.002;AF_x=0.004;AF_y=0.001"),
              (400, ".", "TCA", "T", "PASS", "AC=3;AN=100;AF=0.0003;AF_x=0.0001;AF_y=0.0002")]
    recs_g += [(1000 + 10 * i, ".", "A", "C", "PASS", f"AC={i};AN=1000;AF={i / 1000};AF_x={i / 500};AF_y=0") for i in range(1, 40)]
    recs_g += [(2000 + 10 * i, ".", "A", "AT", "PASS", f"AC={i};AN=1000;AF={i / 1000};AF_x=0;AF_y=0") for i in range(1, 20)]
    recs_g += [(3000 + 10 * i, ".", "AT", "A", "PASS", f"AC={i};AN=1000;AF={i / 1000};AF_x=0;AF_y=0") for i in range(1, 20)]
    write_vcf(tmp / "g" / "g.vcf.gz", pop, recs_g)
    recs_e = [(100, ".", "A", "G", "PASS", "AC=9;AN=100;AF=0.09;AF_x=0.5;AF_y=0.1"),
              (500, ".", "C", "G", "PASS", "AC=1;AN=100;AF=0.03;AF_x=0.03;AF_y=0.02")]
    recs_e += [(1000 + 10 * i, ".", "A", "C", "PASS", "AC=1;AN=10;AF=0.1;AF_x=0.1;AF_y=0") for i in range(1, 6)]
    recs_e += [(2000 + 10 * i, ".", "A", "AT", "PASS", "AC=1;AN=10;AF=0.1;AF_x=0.1;AF_y=0") for i in range(1, 6)]
    recs_e += [(3000 + 10 * i, ".", "AT", "A", "PASS", "AC=1;AN=10;AF=0.1;AF_x=0.1;AF_y=0") for i in range(1, 6)]
    write_vcf(tmp / "e" / "e.vcf.gz", pop, recs_e)
    (tmp / "c").mkdir()
    (tmp / "c" / "VERSION.tsv").write_text("version\tClass file of 2026-01-03, with a comma\ndownloaded\t2026-01-04\n")
    recs_c = [(500, "77", "C", "G", ".", "SIG=Benign;REV=two_stars"),
              (600, "78", "G", "A", ".", "SIG=Pathogenic/Likely_pathogenic;REV=one_star"),
              (700, "79", "T", "C", ".", "SIG=Uncertain_significance;REV=one_star")]
    recs_c += [(1000 + 10 * i, str(100 + i), "A", "C", ".", "SIG=Benign;REV=r") for i in range(1, 6)]
    recs_c += [(2000 + 10 * i, str(200 + i), "A", "AT", ".", "SIG=Benign;REV=r") for i in range(1, 6)]
    recs_c += [(3000 + 10 * i, str(300 + i), "AT", "A", ".", "SIG=Benign;REV=r") for i in range(1, 6)]
    write_vcf(tmp / "c" / "c.vcf.gz", [("SIG", "String"), ("REV", "String")], recs_c)
    (tmp / "sources.tsv").write_text(
        "# constructed\nsource\tprefix\tsite_columns\tfields\tpresent_by\tpopulation_fields\tgroup\tmember\n"
        "PopG\tpg\tFILTER\tAC,AN,AF,AF_x,AF_y\tFILTER\tAF_x,AF_y\tPopA v9\tgenomes\n"
        "PopE\tpe\tFILTER\tAC,AN,AF,AF_x,AF_y\tFILTER\tAF_x,AF_y\tPopA v9\texomes\n"
        "Class\tcl\tID\tSIG,REV\tID\t\t\t\n")
    (tmp / "regions.bed").write_text("chrT\t0\t5000\n")
    rows = [(100, ".", "A", "G", ".", "CALLED_BY=One"), (100, ".", "A", "C", ".", "CALLED_BY=One"),
            (200, ".", "C", "T", ".", "CALLED_BY=One"), (300, ".", "G", "GA", ".", "CALLED_BY=One"),
            (400, ".", "TCA", "T", ".", "CALLED_BY=One"), (500, ".", "C", "G", ".", "CALLED_BY=One"),
            (600, ".", "G", "A", ".", "CALLED_BY=One"), (700, ".", "T", "C", ".", "CALLED_BY=One"),
            (800, ".", "A", "T", ".", "CALLED_BY=One"), (9000, ".", "C", "A", ".", "CALLED_BY=One")]
    write_vcf(tmp / "in.vcf.gz", [("CALLED_BY", "String")], rows)
    src = ["--source", f"PopG={tmp}/g/g.vcf.gz", "--source", f"PopE={tmp}/e/e.vcf.gz",
           "--source", f"Class={tmp}/c/c.vcf.gz"]
    base = [sys.executable, str(JOIN), "--sources-table", str(tmp / "sources.tsv")]
    p = subprocess.run(base + src + ["--in-vcf", str(tmp / "in.vcf.gz"), "--out-vcf", str(tmp / "j.vcf.gz"),
                                     "--selftest", "5", "--selftest-regions", str(tmp / "regions.bed"),
                                     "--selftest-every", "1", "--selftest-report", str(tmp / "st.tsv")],
                       capture_output=True, text=True)
    check("join with self-test exits 0", p.returncode == 0, p.stderr[-400:])
    head, r = info_of(tmp / "j.vcf.gz")
    check("ten rows out", len(r) == 10, len(r))
    k = (100, "A", "G")
    check("exact allele, first source", r[k].get("pg_AF") == "0.05" and r[k].get("pg_AC") == "5" and r[k].get("pg_FILTER") == "PASS", r[k])
    check("exact allele, second source", r[k].get("pe_AF_x") == "0.5")
    check("other allele at the position carries nothing",
          not any(x.startswith(("pg_A", "pg_F", "pe_A", "pe_F")) for x in r[(100, "A", "C")]), r[(100, "A", "C")])
    check("multi-part FILTER comma-joined", r[(200, "C", "T")].get("pg_FILTER") == "f1,f2", r[(200, "C", "T")])
    check("insertion and deletion joined", r[(300, "G", "GA")].get("pg_AF_x") == "0.004" and r[(400, "TCA", "T")].get("pg_AC") == "3")
    check("classification source by ID", r[(600, "G", "A")].get("cl_ID") == "78" and r[(600, "G", "A")].get("cl_SIG") == "Pathogenic/Likely_pathogenic")
    check("covered flag inside regions", r[(800, "A", "T")].get("pg_COVERED") == "yes" and r[(800, "A", "T")].get("pe_COVERED") == "yes")
    check("no covered flag outside regions", "pg_COVERED" not in r[(9000, "C", "A")] and "pe_COVERED" not in r[(9000, "C", "A")])
    vs = [h for h in head if h.startswith("##variant_source=")]
    check("versions in header", len(vs) == 3 and any('downloaded="2026-01-04"' in h and "with a comma" in h for h in vs)
          and all('selftest="passed"' in h for h in vs), vs)
    st = [l.split("\t") for l in (tmp / "st.tsv").read_text().splitlines()[1:]]
    check("self-test report adds up", st and all(x[2] == x[3] for x in st) and
          {x[0] for x in st} == {"PopG", "PopE", "Class"}, st)
    check("self-test classes", {"single_nucleotide", "insertion", "deletion",
                                "allele_not_in_source_returns_nothing"} <= {x[1] for x in st if x[0] == "PopG"})
    (tmp / "n").mkdir()
    write_vcf(tmp / "n" / "n.vcf.gz", pop, recs_e)
    p = subprocess.run(base + ["--source", f"PopG={tmp}/n/n.vcf.gz", "--in-vcf", str(tmp / "in.vcf.gz"),
                               "--out-vcf", str(tmp / "x.vcf.gz")], capture_output=True, text=True)
    check("no VERSION.tsv fails", p.returncode == 1 and "VERSION.tsv" in p.stderr, p.stderr[-200:])
    p = subprocess.run(base + ["--source", f"Other={tmp}/g/g.vcf.gz", "--in-vcf", str(tmp / "in.vcf.gz"),
                               "--out-vcf", str(tmp / "x.vcf.gz")], capture_output=True, text=True)
    check("unknown source fails", p.returncode == 1 and "Other" in p.stderr)

    # ---- the table: add a constructed VEP annotation to the joined file
    fields = ("Allele|Consequence|IMPACT|SYMBOL|Gene|Feature|BIOTYPE|EXON|INTRON|HGVSc|HGVSp|"
              "Protein_position|Amino_acids|MANE_SELECT|MANE_PLUS_CLINICAL|CANONICAL|"
              "Existing_variation|SAS_AF|CLIN_SIG|HGVSg").split("|")
    cons = {100: "missense_variant", 200: "missense_variant", 300: "frameshift_variant",
            400: "intron_variant", 500: "intron_variant", 600: "synonymous_variant",
            700: "splice_region_variant&intron_variant", 800: "stop_gained", 9000: "missense_variant"}
    text = subprocess.run(["bcftools", "view", str(tmp / "j.vcf.gz")], capture_output=True, text=True).stdout
    with open(tmp / "v.vcf", "w") as fh:
        for line in text.splitlines():
            if line.startswith("#CHROM"):
                fh.write('##INFO=<ID=CSQ,Number=.,Type=String,Description="Consequence annotations. Format: '
                         + "|".join(fields) + '">\n')
            if not line.startswith("#"):
                f = line.split("\t")
                ann = dict.fromkeys(fields, "")
                ann.update(Allele=f[4], Consequence=cons[int(f[1])], SYMBOL="GENEQ", CLIN_SIG="pathogenic",
                           HGVSp="P1:p.Xaa1Yaa")
                f[7] += ";CSQ=" + "|".join(ann[x] for x in fields)
                line = "\t".join(f)
            fh.write(line + "\n")
    (tmp / "sel.tsv").write_text(
        "rule\tcolumn\tvalue\n"
        "select_consequence\tConsequence\tmissense_variant\n"
        "select_consequence\tConsequence\tframeshift_variant\n"
        "select_consequence\tConsequence\tstop_gained\n"
        "select_consequence\tConsequence\tsplice_region_variant\n"
        "select_present\tcl_ID\t\n"
        "max_frequency\tmax_population_frequency\t0.01\n"
        "always\tcl_SIG\tPathogenic\n")
    p = subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v.vcf"), "--sources-table",
                        str(tmp / "sources.tsv"), "--selection-table", str(tmp / "sel.tsv"),
                        "--sample", "S", "--out", str(tmp / "t.tsv")], capture_output=True, text=True)
    check("table exits 0", p.returncode == 0, p.stderr[-400:])
    lines = (tmp / "t.tsv").read_text().splitlines()
    notes = [l for l in lines if l.startswith("#")]
    body = [l.split("\t") for l in lines if not l.startswith("#")]
    t = {(int(x[2]), x[3], x[4]): dict(zip(body[0], x)) for x in body[1:]}
    check("every row out", len(t) == 10, len(t))
    check("versions above the header", sum("variant_source=" in n for n in notes) == 3)
    check("VEP significance not a column", "CLIN_SIG" not in body[0])
    a = t[(100, "A", "G")]
    check("highest population over both sources", float(a["max_population_frequency"]) == 0.5 and
          a["pg_highest_population"] == "AF_y" and float(a["pg_highest_population_AF"]) == 0.3 and
          a["pe_highest_population"] == "AF_x", a)
    check("refused above the limit", a["in_selection"] == "no" and "above 0.01" in a["selection_reason"], a["selection_reason"])
    b = t[(100, "A", "C")]
    check("absent from both, in words", b["population_status"] == "absent from PopA v9 genomes and exomes", b["population_status"])
    check("selected by consequence", b["in_selection"] == "yes" and b["selection_reason"] == "selected: consequence")
    c = t[(200, "C", "T")]
    check("failing its filter is not absent", "genomes fails its filter (f1,f2)" in c["population_status"] and
          not c["population_status"].startswith("absent"), c["population_status"])
    e = t[(500, "C", "G")]
    check("listed in one, absent in the other", e["population_status"] == "PopA v9: genomes absent; exomes listed", e["population_status"])
    check("classification entry above the limit, no always term: refused", e["in_selection"] == "no", e["selection_reason"])
    g = t[(600, "G", "A")]
    check("selected by classification entry", g["in_selection"] == "yes" and "cl_ID" in g["selection_reason"], g["selection_reason"])
    check("not selected: reason given", t[(400, "TCA", "T")]["in_selection"] == "no" and
          t[(400, "TCA", "T")]["selection_reason"].startswith("not selected: consequence outside"))
    check("consequence joined with &", t[(700, "T", "C")]["in_selection"] == "yes")
    o = t[(9000, "C", "A")]
    check("outside the regions: not assessed", o["population_status"] == "not assessed: outside the regions of the PopA v9 extract"
          and o["pg_COVERED"] == "no" and o["max_population_frequency"] == "", o["population_status"])
    check("a reason on every row", all(x["selection_reason"] for x in t.values()))

    # a column named under always_present keeps a common variant whatever its value
    (tmp / "sel3.tsv").write_text((tmp / "sel.tsv").read_text() + "always_present\tcl_REV\t\n")
    subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v.vcf"), "--sources-table",
                    str(tmp / "sources.tsv"), "--selection-table", str(tmp / "sel3.tsv"),
                    "--sample", "S", "--out", str(tmp / "t3.tsv")], check=True, capture_output=True)
    body3 = [l.split("\t") for l in (tmp / "t3.tsv").read_text().splitlines() if not l.startswith("#")]
    t3 = {(int(x[2]), x[3], x[4]): dict(zip(body3[0], x)) for x in body3[1:]}
    check("always_present keeps a common variant", t3[(500, "C", "G")]["in_selection"] == "yes" and
          t3[(500, "C", "G")]["selection_reason"] == "selected whatever the frequency: entry in cl_REV",
          t3[(500, "C", "G")]["selection_reason"])
    check("always_present changes nothing else", all(
        t3[k]["in_selection"] == t[k]["in_selection"] for k in t if k != (500, "C", "G")))

    # an "always" term keeps a common variant in the selection
    recs_c2 = recs_c + [(100, "80", "A", "G", ".", "SIG=Pathogenic;REV=one_star")]
    (tmp / "c2").mkdir()
    (tmp / "c2" / "VERSION.tsv").write_text("version\tv\ndownloaded\t2026-01-04\n")
    write_vcf(tmp / "c2" / "c.vcf.gz", [("SIG", "String"), ("REV", "String")], recs_c2)
    subprocess.run(base + ["--source", f"PopG={tmp}/g/g.vcf.gz", "--source", f"PopE={tmp}/e/e.vcf.gz",
                           "--source", f"Class={tmp}/c2/c.vcf.gz", "--in-vcf", str(tmp / "in.vcf.gz"),
                           "--out-vcf", str(tmp / "j2.vcf.gz")], check=True, capture_output=True)
    text = subprocess.run(["bcftools", "view", str(tmp / "j2.vcf.gz")], capture_output=True, text=True).stdout
    with open(tmp / "v2.vcf", "w") as fh:
        for line in text.splitlines():
            if line.startswith("#CHROM"):
                fh.write('##INFO=<ID=CSQ,Number=.,Type=String,Description="x. Format: ' + "|".join(fields) + '">\n')
            if not line.startswith("#"):
                f = line.split("\t")
                ann = dict.fromkeys(fields, "")
                ann.update(Allele=f[4], Consequence=cons[int(f[1])])
                f[7] += ";CSQ=" + "|".join(ann[x] for x in fields)
                line = "\t".join(f)
            fh.write(line + "\n")
    subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v2.vcf"), "--sources-table",
                    str(tmp / "sources.tsv"), "--selection-table", str(tmp / "sel.tsv"),
                    "--sample", "S", "--out", str(tmp / "t2.tsv")], check=True, capture_output=True)
    body = [l.split("\t") for l in (tmp / "t2.tsv").read_text().splitlines() if not l.startswith("#")]
    t2 = {(int(x[2]), x[3], x[4]): dict(zip(body[0], x)) for x in body[1:]}
    a = t2[(100, "A", "G")]
    check("always term keeps a common variant", a["in_selection"] == "yes" and
          a["selection_reason"] == "selected whatever the frequency: cl_SIG Pathogenic", a["selection_reason"])
    check("header says self-test not run when it was not",
          any('selftest="not run"' in l for l in (tmp / "t2.tsv").read_text().splitlines() if l.startswith("#")))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
