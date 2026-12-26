#!/usr/bin/env python3
"""
test_join_variant_sources.py

bin/join_variant_sources.py on constructed files: two made-up frequency
sources ("PopA genomes/exomes", extracts over a region) and one
classification source; made-up sequence, coordinates and gene names. The
script joins the sources to the call records by exact allele, inside the
VEP step of the small-variant path (modules/local/vep_small_variants.nf).

  1. a row carries the values of the source record with its exact allele
  2. another allele at the same position carries nothing
  3. a multi-part FILTER is carried comma-joined
  4. a row outside the regions of an extract has no COVERED flag
  5. the self-test passes on sound sources and its report adds up
  6. a source without VERSION.tsv, and an unknown source, fail loudly
  7. versions and download dates are in the output header

These checks stood in tests/test_small_variant_annotation.py beside those of
the table script that the path no longer has.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JOIN = REPO / "bin" / "join_variant_sources.py"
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

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
