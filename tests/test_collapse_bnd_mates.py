#!/usr/bin/env python3
"""
test_collapse_bnd_mates.py

bin/collapse_bnd_mates.py on a constructed VCF:

  1. a pair of BND mates is collapsed to one record
  2. the mate kept is the one that sorts first by the header's contig order
  3. a BND whose mate is absent passes through
  4. a BND without MATEID passes through
  5. a record that is not a BND passes through
  6. a file without mates comes out byte-identical

No patient data: every coordinate is made up.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "collapse_bnd_mates.py"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  ok    {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}\n        {detail}")


HEADER = ("##fileformat=VCFv4.2\n##contig=<ID=chr3,length=200000000>\n"
          "##contig=<ID=chr14,length=100000000>\n"
          '##INFO=<ID=SVTYPE,Number=1,Type=String,Description="">\n'
          '##INFO=<ID=MATEID,Number=1,Type=String,Description="">\n'
          "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n")


def rec(chrom, pos, ident, alt, info):
    return f"{chrom}\t{pos}\t{ident}\tN\t{alt}\t60\tPASS\t{info}\n"


def run(text):
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "in.vcf", Path(tmp) / "out.vcf"
        src.write_text(text)
        res = subprocess.run([sys.executable, str(SCRIPT), str(src),
                              "--output", str(out)],
                             capture_output=True, text=True)
        if res.returncode != 0:
            raise SystemExit(f"collapse_bnd_mates failed: {res.stderr}")
        return out.read_text()


def ids(text):
    return [l.split("\t")[2] for l in text.splitlines() if not l.startswith("#")]


def main():
    print("collapse of breakend mates before the merge")
    # The mate on chr14 is written first; chr3 sorts first in the header.
    mated = (rec("chr14", 5000, "b", "]chr3:1000]N", "SVTYPE=BND;MATEID=a")
             + rec("chr3", 1000, "a", "N[chr14:5000[", "SVTYPE=BND;MATEID=b"))
    orphan = rec("chr3", 2000, "c", "N[chr14:7000[", "SVTYPE=BND;MATEID=zz")
    single = rec("chr3", 3000, "d", "N[chr14:8000[", "SVTYPE=BND")
    dele = rec("chr3", 4000, "e", "<DEL>", "SVTYPE=DEL")
    out = ids(run(HEADER + mated + orphan + single + dele))
    check("a pair of mates becomes one record", ("a" in out) != ("b" in out),
          str(out))
    check("the mate kept sorts first in the header's contig order",
          "a" in out and "b" not in out, str(out))
    check("a BND whose mate is absent passes through", "c" in out, str(out))
    check("a BND without MATEID passes through", "d" in out, str(out))
    check("a record that is not a BND passes through", "e" in out, str(out))
    plain = HEADER + single + dele
    check("a file without mates comes out unchanged", run(plain) == plain)
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
