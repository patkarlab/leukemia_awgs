#!/usr/bin/env python3
"""
test_places.py

The fixed places of the server and the reference files (nextflow.config, assets/reference_files.tsv, bin/check_places.py).
  1  a place of the server stands in the roots of nextflow.config and nowhere else in the configuration, the workflow or the steps
  2  every parameter with a place under a root is a row of the table of files, or software of assets/software.tsv, or named below with its reason
  3  the table: a root and a path, all columns filled, nothing of the locked panel and no normal
  4  the program: the same, a changed file, a missing one, a root elsewhere, the checksum of several files, and the copy for another computer
"""
import contextlib
import io
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import check_places  # noqa: E402
import software_record  # noqa: E402

PLACE = re.compile(r"/(?:goast|home)\b")
# parameters whose place is not in the table of this repository
ELSEWHERE = {"image_store": "the images", "variant_service_cache": "written by the runs", "ichorcna_extdata": "inside the environment ichorcna", "hg38_mmi": "not there: the step makes the index itself"}
PRIVATE = ("root_panel", "root_normals")


def code(path):
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    return [ln for ln in text.splitlines() if not re.match(r"\s*(//|#)", ln)]


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            return check_places.main([str(a) for a in args]), out.getvalue()
        except SystemExit as exc:
            return exc.code, out.getvalue()


def main():
    failures = []

    def check(name, ok, detail=""):
        if not ok:
            failures.append(name)
            print(f"FAILED: {name} {detail}")

    files = [REPO / "nextflow.config", REPO / "main.nf", *(p for d in ("conf", "modules", "subworkflows", "workflows") for p in sorted((REPO / d).rglob("*")) if p.suffix in (".nf", ".config"))]
    found = [(p.relative_to(REPO).as_posix(), ln.strip()[:90]) for p in files for ln in code(p) if PLACE.search(ln.split(" // ")[0]) and not re.match(r"\s*root_\w+\s*=", ln)]
    check("1 no place outside the roots", not found, found)

    given = software_record.parameters(REPO / "nextflow.config")
    roots = {n: v for n, v in given.items() if n.startswith("root_")}
    table = software_record.read_tsv(REPO / "assets/reference_files.tsv")
    covered = [f"{given[r['parameter']]}/{part}" for r in table for part in r["path"].split(" + ")]
    software = {r["parameter"] for r in software_record.read_table(REPO / "assets/software.tsv")}

    def under(place, root):
        return place == root or place.startswith(root + "/")

    def known(place):
        for c in covered:
            stem = c.split("*")[0]
            if under(place, c) or under(c, place) or ("*" in c and place.startswith(stem)):
                return True
        return False

    text = (REPO / "nextflow.config").read_text(encoding="utf-8")
    missing = []
    for name, value in re.findall(r"^\s*(\w+)\s*[=:]\s*\"(\$\{params\.root_\w+\}[^\"]*)\"", text, re.M):
        root = re.match(r"\$\{params\.(\w+)\}", value)[1]
        place = re.sub(r"\$\{params\.(\w+)\}", lambda m: given[m[1]], value)
        if name not in software and name not in ELSEWHERE and root not in PRIVATE and root != "root_work" and not known(place):
            missing.append((name, value))
    check("2 every file a parameter names is in the table", not missing, missing)

    check("3 the columns", all(set(r) == set(check_places.COLUMNS) and all(r.values()) for r in table))
    check("3 a root of the configuration", all(r["parameter"] in roots for r in table), [r["parameter"] for r in table if r["parameter"] not in roots])
    private = [r["path"] for r in table if r["parameter"] in PRIVATE or under(given[r["parameter"]] + "/" + r["path"], given["root_panel"]) or re.search(r"heme", r["path"], re.I)]
    check("3 nothing of the locked panel", not private, private)
    check("3 each with its checksum", all(re.match(r"^[0-9a-f]{64}$", r["sha256"]) and int(r["files"]) and int(r["bytes"]) for r in table))

    sources = [r for r in table if r["path"].startswith(("gnomad/", "clinvar/"))]
    check("3 a source of frequencies or of ClinVar comes with its VERSION.tsv, and gnomAD with its regions: bin/join_variant_sources.py reads them beside the file",
          len(sources) >= 2 and all("VERSION.tsv" in r["path"] and ("regions" in r["path"] or r["path"].startswith("clinvar/")) for r in sources), [r["path"] for r in sources])
    step = (REPO / "modules" / "local" / "ichorcna.nf").read_text(encoding="utf-8")
    check("3 the script of ichorCNA gets its table of chromosomes from the step, which stops without it",
          re.search(r"export ICHORCNA_SEQINFO_RDS=\$\{params\.ichorcna_seqinfo\}\s+\[ -s .*\|\| \{ .*exit 1; \}", step) and step.index("ICHORCNA_SEQINFO_RDS") < step.index("params.ichorcna_run_script"))

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for name, content in (("a/one.txt", "1\n"), ("a/b/two.txt", "2\n"), ("c.txt", "3\n"), ("d.x.vcf", "4\n"), ("d.y.vcf", "5\n")):
            (t / "here" / name).parent.mkdir(parents=True, exist_ok=True)
            (t / "here" / name).write_text(content)
        (t / "x.config").write_text(f"params {{\n    root_x = '{t}/here'\n}}\n")
        head = "# a head\n"
        software_record.write_tsv(t / "t.tsv", check_places.COLUMNS, [["root_x", p, "w", "v", "0", "0", "-", "f", "l"] for p in ("a", "c.txt", "d.*.vcf", "c.txt + a/one.txt")], head)
        base = ("--table", t / "t.tsv", "--config", t / "x.config")
        check("4 made", run("make", *base)[0] == 0)
        rows = software_record.read_tsv(t / "t.tsv")
        check("4 how many", [r["files"] for r in rows] == ["2", "1", "2", "2"] and (t / "t.tsv").read_text().startswith(head), rows)
        check("4 one file has its own checksum", rows[1]["sha256"] == software_record.sha256(t / "here/c.txt"))
        check("4 the same", run("check", *base, "--sums")[0] == 0)
        (t / "here/a/.git").mkdir()
        (t / "here/a/.git/HEAD").write_text("a commit\n")
        (t / "here/.git").write_text("of the folder above\n")
        code_, said = run("copy", *base, "--root", f"root_x={t}/copy")
        got = sorted(p.relative_to(t / "copy").as_posix() for p in (t / "copy").rglob("*") if p.is_file())
        check("4 the copy: the files of the table and the record of a clone, nothing else", code_ == 0 and got == ["a/.git/HEAD", "a/b/two.txt", "a/one.txt", "c.txt", "d.x.vcf", "d.y.vcf"], got)
        check("4 the copy is the same", run("check", *base, "--sums", "--root", f"root_x={t}/copy")[0] == 0)
        check("4 no copy without a folder", run("copy", *base)[0] not in (0, 1))
        (t / "here/c.txt").write_text("9\n")
        check("4 a change of the same size is seen with the checksums alone", run("check", *base)[0] == 0 and run("check", *base, "--sums")[0] == 1)
        (t / "here").rename(t / "there")
        code_, said = run("check", *base)
        check("4 missing", code_ == 1 and said.count("NOT THERE") == 4, said)
        check("4 a root elsewhere", run("check", *base, "--root", f"root_x={t}/there")[0] == 0)
        check("4 an unknown root", run("check", *base, "--root", f"root_y={t}/there")[0] not in (0, 1))
    print("failed" if failures else "passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
