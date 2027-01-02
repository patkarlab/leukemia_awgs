#!/usr/bin/env python3
"""
test_images.py

The environments as images (assets/images.tsv, conf/images.config, tools/images.py). No image is started and podman is not needed.
  1  the configuration names the digests of the table, nothing is fetched, and every step has an image
  2  assets/step_software.tsv is what the modules say today
  3  the image of a step holds the environment the step uses without images, and is built on the image its script starts
  4  a built image has its recipe, and the recipe copies the places the configuration names; a step that needs a tool's image uses it both ways
  5  the lists that make an environment again name the same packages as assets/software/
  6  the table of licences has its columns and words
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bin")]
import images  # noqa: E402
import software_record  # noqa: E402

FULL = re.compile(r"^sha256:[0-9a-f]{64}$")


def held(rows, name):
    """Everything an image holds, with what it is built on."""
    row = rows[name]
    return {*images.parts(row), *(held(rows, row["from"]) if row["from"] in rows else {row["from"]})}


def main():
    failures = []

    def check(name, ok, detail=""):
        if not ok:
            failures.append(name)
            print(f"FAILED: {name} {detail}")

    rows = {r["name"]: r for r in images.table()}
    config = images.CONFIG.read_text(encoding="utf-8")
    named = re.findall(rf"{re.escape(images.PREFIX)}([\w-]+)@(\S+?)'", config)
    check("1 every image has its id and digest", all(FULL.match(r["id"]) and FULL.match(r["digest"]) for r in rows.values()), [n for n, r in rows.items() if not FULL.match(r["digest"])])
    check("1 the configuration names the digests of the table", named and all(n in rows and rows[n]["digest"] == d for n, d in named), named)
    check("1 and no other image", len(re.findall(r"container = ", config)) == len(named), len(named))
    check("1 nothing is fetched", "--pull=never" in config and "podman.registry" not in config)
    clair3 = re.search(r"withName: '([A-Z0-9_|]+)'\s*\{[^}]*clair3@[^}]*\}", config)          # docs/IMAGES.md, point 10
    check("1 Clair3 may not write beside its own code, as without the images", clair3 and "containerOptions = '--read-only'" in clair3[0] and {"CLAIR3_PHASED", "CLAIR3_REFERENCE_CALLS"} <= set(clair3[1].split("|")))
    used = {n for n, _d in named}
    check("1 no image without a use", {n for n in rows if n not in used and not any(r["from"] == n for r in rows.values())} == set())

    elsewhere = images.with_digests(config, [dict(r, digest="sha256:" + "0" * 64) for r in rows.values()])
    alone = images.digests_alone(config, [dict(r, digest="sha256:" + "0" * 64) for r in rows.values()])
    check("1 the file for another computer names every image and no parameter",
          alone.count("sha256:" + "0" * 64) == len(named) and "params." not in alone and alone.count("{") == alone.count("}"), alone[:300])
    check("1 on another computer its own digests, and nothing else of the configuration",
          elsewhere.count("sha256:" + "0" * 64) == len(named) and re.sub(r"sha256:[0-9a-f]+", "", elsewhere) == re.sub(r"sha256:[0-9a-f]+", "", config))
    steps = images.steps()
    check("2 the table of the steps is up to date: tools/images.py steps", [list(s) for s in steps] == [list(r.values()) for r in software_record.read_tsv(images.STEPS)])
    for step, environment, image, places, container in steps:
        has = held(rows, container) if container in rows else set()
        check(f"3 {step}", (environment in has or f"image:{container}" in has or environment == "none") and (image == "none" or f"image:{image}" in has), (environment, image, container))
    check("3 no step without an environment but the one with its own", [s[0] for s in steps if s[1] == "none" and "ichorcna_env_prefix" not in s[3]] == [])

    known = images.places()
    for name, row in rows.items():
        path = images.RECIPES / f"{name}.Containerfile"
        if not images.parts(row) and row["from"] != "host":
            check(f"4 {name}: no recipe, for it is the tool's own", not path.exists())
            continue
        text = path.read_text(encoding="utf-8")
        check(f"4 {name}: what it copies", [p for p in re.findall(r'^COPY \["([^"]+)"', text, re.M)] == [known[p][1] for p in images.parts(row)])
        check(f"4 {name}: on what it stands", text.startswith("FROM scratch" if row["from"] == "host" else f"FROM {images.PREFIX}{row['from'].replace('image:', 'from_')}:1\n"), text[:80])
        check(f"4 {name}: the tool", (images.LAUNCHER in text) == row["from"].startswith("image:"))
    modules = "".join(p.read_text(encoding="utf-8") for p in sorted((REPO / "modules").rglob("*.nf")))
    both = [b for b in re.findall(r"^process \w+ *\{.*?(?=^process |\Z)", modules, re.S | re.M) if "docker run" in b]
    check("4 a step that starts an image can do without", both and all("task.container" in b for b in both), [b.split()[1] for b in both if "task.container" not in b])

    for path in sorted((REPO / "assets/software").glob("*.packages.tsv")):
        name, want = path.name.removesuffix(".packages.tsv"), {}
        for r in software_record.read_tsv(path):
            want.setdefault({"pypi": "pip", "R": "r"}.get(r["from"], "conda"), set()).add((r["name"], r["version"]))
        for kind, packages in want.items():
            at = images.RECIPES / f"{name}.{kind}.txt"
            lines = [ln for ln in at.read_text(encoding="utf-8").splitlines() if not ln.startswith(("#", "@"))] if at.is_file() else []
            found = {tuple(ln.split("==")) if kind == "pip" else tuple(ln.split("\t")[:2]) if kind == "r"
                     else tuple(re.sub(r"(\.conda|\.tar\.bz2)?(#.*)?$", "", ln.rsplit("/", 1)[-1]).rsplit("-", 2)[:2]) for ln in lines}
            check(f"5 {at.name}", found == packages, sorted(found ^ packages)[:4])

    table = software_record.read_tsv(REPO / "assets/licences.tsv")
    check("6 the licences", table and all(r["pass_on"] in ("yes", "own", "no", "ask") and r["academic_only"] in ("yes", "no") and r["basis"] in ("on the server", "page", "open") for r in table))
    print("failed" if failures else "passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
