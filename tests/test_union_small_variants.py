#!/usr/bin/env python3
"""
test_union_small_variants.py

bin/union_small_variants.py on constructed call files of three made-up
callers (the callers table is constructed here too):

  1. a variant one caller calls makes a row, whatever its quality verdict
  2. a not-a-call record alone makes no row
  3. a not-a-call record is carried as that caller's verdict where another
     caller calls the variant
  4. a site with two alleles is split; each allele is its own row with its
     own read count
  5. an indel written right-shifted by one caller meets the left-aligned
     record of another on one row
  6. two files of one caller are read as one call set
  7. the counts file accounts for every record read
  8. a caller missing from the table, and a missing file, fail loudly

No patient data: sequence and coordinates are made up.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "union_small_variants.py"
ENV_BIN = Path(os.environ.get("PYTHON", sys.executable)).parent
BCFTOOLS = str(ENV_BIN / "bcftools") if (ENV_BIN / "bcftools").exists() else "bcftools"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


SEQ = "ACGTTGCAAGCTTAGCCATGACACACACACTTGGATCCGATTACAGGCTAACGTAGCTAGGATCCAT" * 3
HEADER = """##fileformat=VCFv4.2
##contig=<ID=chrT,length={n}>
##FILTER=<ID=PASS,Description="ok">
##FILTER=<ID=LowQual,Description="low">
##FILTER=<ID=RefCall,Description="ref">
##FILTER=<ID=NoCall,Description="none">
##FORMAT=<ID=GT,Number=1,Type=String,Description="g">
##FORMAT=<ID=DP,Number=1,Type=Integer,Description="d">
##FORMAT=<ID=AD,Number=R,Type=Integer,Description="a">
##FORMAT=<ID={af},Number=A,Type=Float,Description="f">
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS
"""


def vcf(path, af_tag, records):
    with open(path, "w") as fh:
        fh.write(HEADER.format(n=len(SEQ), af=af_tag))
        for pos, ref, alt, qual, filt, gt, dp, ad, af in records:
            assert SEQ[pos - 1:pos - 1 + len(ref)] == ref, (pos, ref)
            fh.write(f"chrT\t{pos}\t.\t{ref}\t{alt}\t{qual}\t{filt}\t.\tGT:DP:AD:{af_tag}\t{gt}:{dp}:{ad}:{af}\n")


def run(tmp, callers, expect=0):
    cmd = [sys.executable, str(SCRIPT), "--sample", "S", "--callers-table", str(tmp / "callers.tsv"),
           "--fasta", str(tmp / "ref.fa"), "--out-vcf", str(tmp / "u.vcf"),
           "--out-counts", str(tmp / "u.counts.tsv"), "--bcftools", BCFTOOLS]
    for c in callers:
        cmd += ["--caller", c]
    p = subprocess.run(cmd, capture_output=True, text=True)
    check(f"exit {expect}: {callers}", (p.returncode == 0) == (expect == 0), p.stderr[-300:])
    return p


def rows(path):
    out = {}
    for line in open(path):
        if line.startswith("#"):
            continue
        f = line.rstrip("\n").split("\t")
        out[(int(f[1]), f[3], f[4])] = dict(kv.split("=", 1) for kv in f[7].split(";"))
    return out


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "ref.fa").write_text(">chrT\n" + SEQ + "\n")
    (tmp / "ref.fa.fai").write_text(f"chrT\t{len(SEQ)}\t6\t{len(SEQ)}\t{len(SEQ) + 1}\n")
    (tmp / "callers.tsv").write_text(
        "# constructed\ncaller\tprefix\taf_tag\tnot_a_call\n"
        "One\tone\tAF\tRefCall\nTwo\ttwo\tAF\tRefCall\nThree\tthree\tVAF\tRefCall,NoCall\n")
    # the AC repeat starts at 22 (1-based): ...ATG ACACACACAC TT
    rep = SEQ.index("ACACACACAC") + 1
    a = SEQ[rep - 2]
    r60 = SEQ[59]
    a60 = "G" if r60 != "G" else "T"
    vcf(tmp / "one.vcf", "AF", [
        (5, "T", "C", 30, "PASS", "0/1", 40, "20,20", 0.5),          # called by One, Two verdict LowQual
        (10, "G", "A", 3, "LowQual", "0/1", 40, "36,4", 0.1),        # low quality, alone: still a row
        (15, "G", "A,T", 30, "PASS", "1/2", 40, "2,18,20", "0.45,0.5"),  # two alleles
        (rep - 1, a + "AC", a, 20, "PASS", "0/1", 30, "15,15", 0.5),     # deletion, left-aligned
        (50, "A", "T", 2, "RefCall", "0/0", 40, "39,1", 0.02),       # not a call, nobody calls it
    ])
    vcf(tmp / "two_a.vcf", "AF", [(5, "T", "C", 4, "LowQual", "0/1", 38, "20,18", 0.47)])
    vcf(tmp / "two_b.vcf", "AF", [
        # the same deletion written at the right end of the repeat
        (rep + 7, "CAC", "C", 9, "PASS", "0/1", 28, "14,14", 0.5)])
    vcf(tmp / "three.vcf", "VAF", [
        (5, "T", "C", 0, "RefCall", "0/0", 41, "21,20", 0.49),       # verdict only, carried
        (10, "G", "A", 0, "NoCall", "./.", 39, "35,4", 0.1),         # verdict only, carried
        (50, "A", "T", 0, "NoCall", "./.", 40, "39,1", 0.02),        # dropped with One's RefCall
        (60, r60, a60, 12, "PASS", "0/1", 40, "30,10", 0.25),        # Three alone
    ])
    callers = [f"One={tmp}/one.vcf", f"Two={tmp}/two_a.vcf", f"Two={tmp}/two_b.vcf", f"Three={tmp}/three.vcf"]
    run(tmp, callers)
    r = rows(tmp / "u.vcf")
    check("six rows", len(r) == 6, sorted(r))
    k = (5, "T", "C")
    check("row called by One and Two", r[k]["CALLED_BY"] == "One,Two" and r[k]["N_CALLED"] == "2", r.get(k))
    check("Three's verdict carried", r[k]["CALLERS"] == "One,Two,Three" and r[k]["three_FILTER"] == "RefCall")
    check("figures per caller", r[k]["one_ALT"] == "20" and r[k]["two_ALT"] == "18" and
          r[k]["two_FILTER"] == "LowQual" and r[k]["three_AF"] == "0.49" and r[k]["one_DP"] == "40")
    k = (10, "G", "A")
    check("low-quality call alone is a row", r[k]["CALLED_BY"] == "One" and r[k]["one_FILTER"] == "LowQual")
    check("NoCall carried beside it", r[k]["three_FILTER"] == "NoCall" and r[k]["N_CALLED"] == "1")
    check("not-a-call alone: no row", (50, "A", "T") not in r)
    check("two alleles split", r[(15, "G", "A")]["one_ALT"] == "18" and r[(15, "G", "T")]["one_ALT"] == "20",
          [x for x in r if x[0] == 15])
    check("allele fraction per allele", r[(15, "G", "A")]["one_AF"] == "0.45" and r[(15, "G", "T")]["one_AF"] == "0.5")
    dels = [x for x in r if len(x[1]) == 3 and len(x[2]) == 1]
    check("shifted deletion on one row", len(dels) == 1 and r[dels[0]]["CALLED_BY"] == "One,Two", dels)
    check("caller alone", r[(60, r60, a60)]["CALLED_BY"] == "Three" and r[(60, r60, a60)]["three_AF"] == "0.25")
    counts = [l.rstrip("\n").split("\t") for l in open(tmp / "u.counts.tsv")]
    head = counts[0]
    by = {c[1]: dict(zip(head, c)) for c in counts[1:]}
    for name, read in (("One", 6), ("Two", 2), ("Three", 4)):
        c = by[name]
        total = sum(int(c[x]) for x in head[3:])
        check(f"counts add up for {name}", int(c["records_read"]) == read == total, c)
    check("verdict-only count", by["Three"]["rows_carried_as_verdict_only"] == "2" and
          by["Three"]["not_a_call_and_no_other_caller_calls_it"] == "1")
    check("union count", by["(union)"]["rows_called"] == "6")
    check("order of rows", [x[0] for x in rows(tmp / "u.vcf")] == sorted(x[0] for x in r))
    p = run(tmp, [f"Four={tmp}/one.vcf"], expect=1)
    check("unknown caller named", "Four" in p.stderr)
    p = run(tmp, [f"One={tmp}/absent.vcf"], expect=1)
    check("missing file named", "absent.vcf" in p.stderr)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
