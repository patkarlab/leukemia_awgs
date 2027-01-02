#!/usr/bin/env python3
"""
test_software_record.py

bin/software_record.py on a made-up environment, and the table and the lists as they stand in the repository.
  1  the packages of an environment: of conda, and those that came by pip or by R, each once
  2  a changed, a new and a gone package are named; the same environment is the same
  3  a program, a clone and an image that are not there are differences, not errors
  4  the versions of a run: another version, an unknown tool, a tool that did not run; the repository's own scripts are left out
  5  the repository: every list belongs to a row, and its checksum is the one of the row
"""
import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import software_record as s  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    if not ok:
        FAILURES.append(name)
        print(f"FAILED: {name} {detail}")


def environment(at, one="1.0"):
    (at / "conda-meta").mkdir(parents=True, exist_ok=True)
    site = at / "lib/python3.10/site-packages"
    for folder in ("a-1.0.dist-info", "b-2.0.dist-info"):
        (site / folder).mkdir(parents=True, exist_ok=True)
        (site / folder / "METADATA").write_text(f"Metadata-Version: 2\nName: {folder[0]}\nVersion: {folder[2:5]}\n")
    if not (at / "lib/python3.1").exists():
        (at / "lib/python3.1").symlink_to("python3.10")
    for name in ("r1", "r2"):
        (at / f"lib/R/library/{name}").mkdir(parents=True, exist_ok=True)
        (at / f"lib/R/library/{name}/DESCRIPTION").write_text(f"Package: {name}\nVersion: 3\n")
    (at / "conda-meta/a.json").write_text(json.dumps(dict(name="a", version=one, build="py_0", channel="https://conda.anaconda.org/forge/linux-64", md5="x", files=["lib/python3.10/site-packages/a-1.0.dist-info/METADATA"])))
    (at / "conda-meta/r1.json").write_text(json.dumps(dict(name="r-r1", version="3", build="r_0", channel="forge", md5="y", files=["lib/R/library/r1/DESCRIPTION"])))
    return at


def main():
    with tempfile.TemporaryDirectory(prefix="software_") as folder:
        tmp = Path(folder)
        env = environment(tmp / "env")
        rows = s.packages(env)
        check("1 each package once, with its origin", rows == [("a", "1.0", "py_0", "forge", "x"), ("b", "2.0", "-", "pypi", "-"), ("r-r1", "3", "r_0", "forge", "y"), ("r2", "3", "-", "R", "-")], rows)
        (tmp / "prog").write_text("x")
        (tmp / "nextflow.config").write_text(f"params {{\n    conda_e = '{env}'\n    prog = '{tmp}/prog'\n    x_image = 'made/up@sha256:{'a' * 64}'\n    clone = '{tmp}/no'\n}}\nprofiles {{ t {{\n    prog = 'no'\n}} }}\n")
        (tmp / "t.tsv").write_text("# head\n" + "\t".join(s.COLUMNS) + "\nenvironment\te\t-\tconda_e\t-\nprogram\tprog\t1\tprog\t-\n")
        (tmp / "v.tsv").write_text("step\tstep_path\ttool\tversion\nA\tA\tone\t1\nB\tB\tone\t2\nA\tA\town.py\t7\npipeline\tpipeline\tNextflow\t25\npipeline\tpipeline\tpipeline commit\tabc\nA\tA\tstub run\tx\n")
        with contextlib.redirect_stdout(io.StringIO()):
            s.main(["make", "--table", str(tmp / "t.tsv"), "--lists", str(tmp / "lists"), "--versions", str(tmp / "v.tsv"), "--config", str(tmp / "nextflow.config")])
        made, given = s.read_table(tmp / "t.tsv"), s.parameters(tmp / "nextflow.config")
        check("1 the tools of the run, without the scripts", [(r["name"], r["version"]) for r in made if r["kind"] == "tool"] == [("Nextflow", "25"), ("one", "1|2")], made)
        check("1 the head stays", (tmp / "t.tsv").read_text().startswith("# head\n"))
        check("2 the same is the same", s.compare_now(made, given, tmp / "lists") == [])
        environment(env, "1.1")
        (env / "lib/python3.10/site-packages/b-2.0.dist-info/METADATA").write_text("Name: c\nVersion: 2.0\n")
        said = s.compare_now(made, given, tmp / "lists")
        check("2 what is different is named", said == [("environment", "the environment e is another: a 1.0 (py_0) is 1.1 (py_0) now, b 2.0 is gone, c 2.0 is new")], said)
        (tmp / "prog").unlink()
        gone = [dict(kind=k, name=k, version="1", parameter=p, identity="z") for k, p in (("program", "prog"), ("clone", "clone"), ("image", "x_image"), ("image", "no_image"))]
        held, s.digests = s.digests, lambda _i: []
        said = [t for _k, t in s.compare_now(gone, given, tmp)]
        s.digests = held
        check("3 what is not there is a difference", len(said) == 4 and "not there" in said[0] and "not there" in said[1] and "not on this computer" in said[2] and "names no no_image" in said[3], said)
        other = [dict(step="A", tool=t, version=v) for t, v in (("one", "3"), ("new", "1"), ("own.py", "8"))]
        found, missing = s.compare_versions(made, other)
        check("4 the versions of a run", [t for _k, t in found] == ["one 3 in place of 1|2", "new 1 is not in the table"] and missing == ["Nextflow"], (found, missing))
    table = s.read_table(REPO / "assets/software.tsv")
    lists = {p.name.partition(".packages")[0]: s.list_sum([tuple(r.values()) for r in s.read_tsv(p)]) for p in (REPO / "assets/software").glob("*.packages.tsv")}
    check("5 the lists and the table belong together", lists == {r["name"]: r["identity"] for r in table if r["kind"] == "environment"}, lists)
    known = s.parameters(REPO / "nextflow.config")
    check("5 every parameter is one of the configuration", not [r["name"] for r in table if r["kind"] != "tool" and r["parameter"] not in known])
    asked = {n for n in known if n.startswith("conda_") or n.endswith("_image")}
    # a step that runs for one panel alone says its tool in no run of the other: the steps are read, not a run
    blocks = [b for f in sorted((REPO / "modules/local").glob("*.nf")) for b in re.findall(r"<<-?\s*'?END_VERSIONS'?.*?\n(.*?)END_VERSIONS", f.read_text(encoding="utf-8"), re.S)]
    say = {m[1] for b in blocks for m in re.finditer(r"^\s+([A-Za-z][\w .-]*?): ", b, re.M) if not m[1].endswith(".py")} - set(s.NOT_RUN)
    say -= {"build_report_bundle", "embed_report_assets", "igv.js", "jinja2", "make_report_zip", "pandas", "zip"}          # they make the report, which the run of a normal leaves out
    say -= {"junction_evidence"}          # a note of a panel without rules of evidence, and no tool
    check("5 every tool a step says has its row", "cnvkit" in say and say <= {r["name"] for r in table if r["kind"] == "tool"}, sorted(say - {r["name"] for r in table if r["kind"] == "tool"}))
    check("5 every environment and image of the configuration has its row", asked <= {r["parameter"] for r in table}, sorted(asked - {r["parameter"] for r in table}))
    print("failed" if FAILURES else "passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
