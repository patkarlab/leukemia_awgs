#!/usr/bin/env python3
"""
test_derive_gene_roles.py

bin/derive_gene_roles.py on a constructed bundle with made-up symbols.

  1. the entries that carry the role are taken, whatever other roles they have
  2. a role that is only part of another role's name is not taken
  3. the MD5 of the gene table read is in the header
  4. --check passes on the derived file and fails after an edit by hand or a
     change of the bundle
  5. an entry without an hg38 gene body, a role nobody carries, and a bundle
     without the gene table are refused
"""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "derive_gene_roles.py"
passed = failed = 0
HEAD = ["Symbol / region", "Tier", "Category", "Roles", "Disease context", "Purpose", "hg38 chrom",
        "hg38 gene start (0-based)", "hg38 gene end", "T2T chrom", "Gene start (0-based)", "Gene end"]


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def write(bundle, rows):
    (bundle / "scripts").mkdir(parents=True, exist_ok=True)
    (bundle / "scripts" / "genes_t2t.tsv").write_text(
        "\t".join(HEAD) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n")


def run(bundle, role, out, *extra):
    return subprocess.run([sys.executable, str(SCRIPT), "--bundle", str(bundle), "--role", role,
                           "--out", str(out), *extra], capture_output=True, text=True)


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    bundle = tmp / "bundle_x"
    rows = [["GENEA", "1", "cat one", "ROLEA", "ctx", "why  a", "chrT", "10", "20", "chrU", "11", "21"],
            ["GENEB", "2", "cat two", "ROLEB;ROLEA;ROLEC", "ctx", "", "chrT", "30", "40", "chrU", "31", "41"],
            ["GENEC", "2", "cat two", "ROLEAX", "ctx", "why c", "chrT", "50", "60", "chrU", "51", "61"],
            ["GENED", "1", "cat one", "ROLEB", "ctx", "why d", "chrT", "70", "80", "chrU", "71", "81"]]
    write(bundle, rows)
    out = tmp / "list.tsv"
    p = run(bundle, "ROLEA", out)
    check("exit 0", p.returncode == 0, p.stderr)
    body = [l.split("\t") for l in out.read_text().splitlines() if not l.startswith("#")]
    check("entries with the role taken", [r[0] for r in body[1:]] == ["GENEA", "GENEB"], body)
    check("a longer role name is another role", "GENEC" not in out.read_text())
    check("columns", body[0] == ["symbol", "tier", "category", "roles", "disease_context", "purpose", "hg38_chrom",
                                 "hg38_gene_start", "hg38_gene_end", "t2t_chrom", "t2t_gene_start", "t2t_gene_end"])
    check("values carried, spaces tidied, no empty cell", body[1][5] == "why a" and body[2][5] == "." and
          body[2][3] == "ROLEB;ROLEA;ROLEC" and body[1][6:] == ["chrT", "10", "20", "chrU", "11", "21"], body[1:])
    md5 = hashlib.md5((bundle / "scripts" / "genes_t2t.tsv").read_bytes()).hexdigest()
    check("MD5 of the source in the header", md5 in out.read_text() and "bundle_x" in out.read_text())
    check("--check passes", run(bundle, "ROLEA", out, "--check").returncode == 0)
    text = out.read_text()
    out.write_text(text.replace("GENEB\t2", "GENEB\t1"))
    check("--check fails after an edit by hand", run(bundle, "ROLEA", out, "--check").returncode == 1)
    out.write_text(text)
    write(bundle, rows + [["GENEE", "1", "cat", "ROLEA", "ctx", "", "chrT", "90", "99", "chrU", "91", "98"]])
    check("--check fails when the bundle changed", run(bundle, "ROLEA", out, "--check").returncode == 1)
    check("--check writes nothing", out.read_text() == text)
    write(bundle, rows + [["GENEF", "1", "cat", "ROLEA", "ctx", "", "", "", "", "chrU", "1", "2"]])
    p = run(bundle, "ROLEA", tmp / "x.tsv")
    check("an entry without an hg38 gene body is refused", p.returncode != 0 and "GENEF" in p.stderr, p.stderr)
    write(bundle, rows)
    p = run(bundle, "ROLEZ", tmp / "x.tsv")
    check("a role nobody carries is refused", p.returncode != 0 and "ROLEZ" in p.stderr, p.stderr)
    p = run(tmp / "nowhere", "ROLEA", tmp / "x.tsv")
    check("a bundle without the gene table is refused", p.returncode != 0, p.stderr)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
