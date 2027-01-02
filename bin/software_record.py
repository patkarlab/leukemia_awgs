#!/usr/bin/env python3
"""
software_record.py

With what the samples are read: every image, environment, program and tool of the pipeline, written down once and compared later.

  software_record.py make    --table assets/software.tsv --lists assets/software --versions software_versions.tsv
      fills the table anew from what lies on this computer, and writes the package list of each environment
  software_record.py compare --table assets/software.tsv --lists assets/software [--versions software_versions.tsv]
      says what is different on this computer, and in the versions a run wrote; ends with 1 where something is

The table (kind, name, version, parameter, identity). The parameter names the place in nextflow.config:
  image         identity: the digest of the image. The configuration has to ask for this digest, and the image has to lie on the computer
  environment   identity: the checksum of its package list, assets/software/<name>.packages.tsv (name, version, build, from, md5)
  program       a file outside the environments; identity: its checksum
  clone         a checked-out repository; identity: its commit
  tool          a program or a setting as the steps name it in software_versions.tsv; version: what they said, with '|' between two

The scripts of this repository are not in it: they carry the commit of the pipeline. tools/normals.py add uses the same functions: a healthy
person's sample that was read by other software than the normals would put the differences of the software into the limits and the lists.
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

__version__ = "0.1.0"

COLUMNS = ("kind", "name", "version", "parameter", "identity")
PACKAGES = ("name", "version", "build", "from", "md5")
KINDS = ("image", "environment", "program", "clone", "tool")
PIPELINE = "pipeline"                   # the step of the rows about the pipeline itself
NEXTFLOW = "Nextflow"
NOT_RUN = ("stub run", "note")


class SoftwareError(Exception):
    pass


def read_tsv(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))


def write_tsv(path, columns, rows, head=""):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(head)
        fh.writelines("\t".join(map(str, r)) + "\n" for r in (columns, *rows))


def parameters(*configs):
    """{name: text} of the parameters of nextflow.config that are texts; the first place counts, a profile stands below it. Another
    parameter in a text (the roots of the places) is filled in. A second file is read after the first."""
    out = {}
    for config in configs:
        for m in re.finditer(r"""^\s*(\w+)\s*=\s*(?:'([^'\n]*)'|"([^"\n]*)")""", Path(config).read_text(encoding="utf-8"), re.M):
            text = m[2] if m[3] is None else re.sub(r"\$\{params\.(\w+)\}", lambda p: out.get(p[1], p[0]), m[3])
            out.setdefault(m[1], text)
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for part in iter(lambda: fh.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def prefix_of(place):
    """An environment is named by its folder, or by a program in its bin folder."""
    p = Path(place)
    return p.parent.parent if p.parent.name == "bin" else p


def packages(prefix):
    """The packages of an environment: those conda wrote down, and the Python and R packages that came by another way."""
    prefix, rows, own = Path(prefix), set(), set()
    notes = sorted(prefix.glob("conda-meta/*.json"))
    if not notes:
        raise SoftwareError(f"{prefix.name}: no environment there")
    for path in notes:
        d = json.loads(path.read_text(encoding="utf-8"))
        parts = [p for p in re.sub(r"^\w+://", "", str(d.get("channel") or "")).split("/") if p and not re.match(r"(linux|osx|win)-|noarch$", p)]
        rows.add((d["name"], d["version"], d.get("build") or d.get("build_string") or "-", parts[-1] if parts else "-", d.get("md5") or "-"))
        own.update(d.get("files") or [])
    real = prefix.resolve()
    for folder in {Path(p).resolve() for p in glob.glob(str(real / "lib/python3*/site-packages"))}:
        for info in (*folder.glob("*.dist-info"), *folder.glob("*.egg-info")):
            at = info.relative_to(real).as_posix()
            if not any(f"{at}{end}" in own for end in ("", "/METADATA", "/PKG-INFO")):
                rows.add((*field(next((p for p in (info / "METADATA", info / "PKG-INFO", info) if p.is_file()), None), "Name", "Version"), "-", "pypi", "-"))
    for info in real.glob("lib/R/library/*/DESCRIPTION"):
        if info.relative_to(real).as_posix() not in own:
            rows.add((*field(info, "Package", "Version"), "-", "R", "-"))
    return sorted(rows)


def field(path, *names):
    text = path.read_text(encoding="utf-8", errors="replace") if path else ""
    return [(re.search(rf"^{n}:\s*(\S+)", text, re.M) or [None, "-"])[1] for n in names]


def list_sum(rows):
    return hashlib.sha256("".join("\t".join(r) + "\n" for r in rows).encode()).hexdigest()


def digests(image):
    """The digests under which an image lies on this computer; empty where it does not. Nothing is fetched."""
    done = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}} {{json .RepoDigests}}", image], text=True, capture_output=True)
    if done.returncode:
        return []
    own, _gap, named = done.stdout.strip().partition(" ")
    return [own, *(d.partition("@")[2] for d in json.loads(named) or [])]


def commit(folder):
    done = subprocess.run(["git", "-C", str(folder), "-c", f"safe.directory={folder}", "rev-parse", "HEAD"], text=True, capture_output=True)
    return done.stdout.strip()


def tools(rows):
    """{tool: the versions the steps said}. Left out: the scripts of the repository, and the rows about the pipeline itself."""
    out = {}
    for r in rows:
        name = r["tool"]
        if name in NOT_RUN or name.endswith(".py") or (r["step"] == PIPELINE and name != NEXTFLOW):
            continue
        out.setdefault(name, set()).add(r["version"])
    return out


def now(row, given, lists=None):
    """(version, identity) of one row on this computer; with lists the package list is written there."""
    place = given.get(row["parameter"])
    if not place:
        raise SoftwareError(f"{row['name']}: nextflow.config names no {row['parameter']}")
    if row["kind"] == "image":
        # a local image has no digest of a registry: its id is the pin, in the parameter beside it
        pin = place.partition("@")[2] or given.get(row["parameter"] + "_id", "")
        return row["version"], pin if pin and pin in digests(place) else f"not on this computer: {pin or place}"
    if row["kind"] == "environment":
        rows = packages(prefix_of(place))
        if lists:
            write_tsv(Path(lists) / f"{row['name']}.packages.tsv", PACKAGES, rows)
        return f"{len(rows)} packages", list_sum(rows)
    if row["kind"] == "program":
        return row["version"], sha256(place) if Path(place).is_file() else "not there"
    return row["version"], commit(place) or "not there"


def other_packages(name, lists, place):
    """What is different in an environment, in words; at most six packages by name."""
    then = {(r["name"], r["from"]): (r["version"], r["build"]) for r in read_tsv(Path(lists) / f"{name}.packages.tsv")}
    today = {(r[0], r[3]): (r[1], r[2]) for r in packages(prefix_of(place))}
    said = []
    for key in sorted(then.keys() | today.keys()):
        a, b = then.get(key), today.get(key)
        if a != b:
            said.append(f"{key[0]} {a[0]} is gone" if not b else f"{key[0]} {b[0]} is new" if not a else f"{key[0]} {a[0]} ({a[1]}) is {b[0]} ({b[1]}) now")
    return ", ".join(said[:6]) + (f" and {len(said) - 6} more" if len(said) > 6 else "")


def compare_now(table, given, lists):
    """[(kind, sentence)] of what is not as the table says, on this computer."""
    out = []
    for row in table:
        if row["kind"] == "tool":
            continue
        try:
            _version, identity = now(row, given)
        except SoftwareError as exc:
            out.append((row["kind"], str(exc)))
            continue
        if identity != row["identity"]:
            more = other_packages(row["name"], lists, given[row["parameter"]]) if row["kind"] == "environment" else f"{identity[:40]} in place of {row['identity'][:24]}"
            out.append((row["kind"], f"the {row['kind']} {row['name']} is another: {more or 'its package list'}"))
    return out


def compare_versions(table, rows):
    """([(kind, sentence)] of the tools that said another version, [tools the run did not have])."""
    said, out, missing = tools(rows), [], []
    for row in table:
        if row["kind"] != "tool":
            continue
        own = said.pop(row["name"], None)
        if own is None:
            missing.append(row["name"])
        elif own - set(row["version"].split("|")):
            out.append(("tool", f"{row['name']} {'|'.join(sorted(own))} in place of {row['version']}"))
    out += [("tool", f"{name} {'|'.join(sorted(own))} is not in the table") for name, own in sorted(said.items())]
    return out, missing


def read_table(path):
    rows = read_tsv(path)
    wrong = [r["name"] for r in rows if r["kind"] not in KINDS]
    if wrong or len({(r["kind"], r["name"]) for r in rows}) != len(rows):
        raise SoftwareError(f"{Path(path).name}: a row twice, or of no known kind: {', '.join(wrong) or 'twice'}")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("what", choices=("make", "compare"))
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--lists", required=True, type=Path)
    ap.add_argument("--versions", type=Path, help="software_versions.tsv of a run")
    ap.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "nextflow.config")
    a = ap.parse_args(argv)
    table, given = read_table(a.table), parameters(a.config)
    if a.what == "make":
        if not a.versions:
            raise SoftwareError("make needs --versions, the table of a run")
        a.lists.mkdir(exist_ok=True)
        head = "".join(ln for ln in open(a.table, encoding="utf-8") if ln.startswith("#"))
        rows = []
        for row in (r for r in table if r["kind"] != "tool"):
            version, identity = now(row, given, a.lists)
            rows.append((row["kind"], row["name"], version, row["parameter"], identity))
        rows += [("tool", name, "|".join(sorted(said)), "-", "-") for name, said in sorted(tools(read_tsv(a.versions)).items(), key=lambda t: t[0].lower())]
        write_tsv(a.table, COLUMNS, rows, head)
        print(f"{len(rows)} rows")
        return 0
    found = compare_now(table, given, a.lists)
    if a.versions:
        more, missing = compare_versions(table, read_tsv(a.versions))
        found += more
        if missing:
            print("not in this run: " + ", ".join(missing))
    for _kind, sentence in found:
        print(sentence)
    print("the same software" if not found else f"{len(found)} differences")
    return 1 if found else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (SoftwareError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
