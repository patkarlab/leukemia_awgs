#!/usr/bin/env python3
"""
test_images_fixed.py

An image is fixed by its digest, or by its id where it was built here and no registry knows it. A name alone can mean another
image tomorrow. Looked at: every *_image in the configuration, and every place where a step starts or asks for an image.
  1  each parameter ends with @sha256 and 64 signs, or has a parameter <name>_id of that form beside it
  2  a step names its image by such a parameter, never by a name of its own, or in the profile images by a name with its digest
  3  assets/software.tsv names the same digests, so that a changed image is a changed table
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import software_record  # noqa: E402

FIXED = re.compile(r"^[\w./-]+@sha256:[0-9a-f]{64}$")
ID = re.compile(r"^sha256:[0-9a-f]{64}$")


def not_fixed(given):
    return [n for n, v in given.items() if n.endswith("_image") and not FIXED.match(v) and not ID.match(given.get(n + "_id", ""))]


def other_places(text):
    """What a step writes for its image where it is not ${params.<name>_image}: in docker run the first word that is no option, in container the word behind it."""
    found = []
    for m in re.finditer(r"docker\s+run\s+((?:.|\n)*?)\$\{params\.(\w+)\}", text):
        words = m[1].replace("\\", " ").split()
        named = [w for w in words if re.match(r"^[\w.-]+/[\w./-]+(:|@)[\w.:-]+$", w)]
        if named or not m[2].endswith("_image") and "_image}" not in text[m.end():m.end() + 400]:
            found.append(named[0] if named else m[2])
    for m in re.finditer(r"(?:^|\{)\s*container\s*=?\s*\{?\s*(['\"])([^'\"]+)\1", text, re.M):
        if not re.match(r"^\$\{params\.\w+_image\}$", m[2]) and not FIXED.match(m[2]):
            found.append(m[2])
    return found


def main():
    failures = []

    def check(name, ok, detail=""):
        if not ok:
            failures.append(name)
            print(f"FAILED: {name} {detail}")

    digest = "sha256:" + "a" * 64
    check("0 the test sees a name that can move", not_fixed({"x_image": "a/b:latest", "y_image": f"a/b@{digest}", "z_image": "local/c:v1", "z_image_id": digest, "w_image": "local/c:v1"}) == ["x_image", "w_image"])
    check("0 and one inside a step", other_places("docker run --rm \\\\\n -w /work \\\\\n a/b:latest \\\\\n x ${params.fasta}") == ["a/b:latest"] and other_places("    container 'a/b:1.0'\n") == ["a/b:1.0"]
          and other_places("    withName: X { container = 'a/b@-' }\n") == ["a/b@-"] and not other_places(f"    withName: X {{ container = 'a/b@{digest}' }}\n")
          and not other_places("docker run --rm -v ${params.cache_dir}:/x ${params.y_image} tool"))

    given = software_record.parameters(REPO / "nextflow.config")
    images = [n for n in given if n.endswith("_image")]
    check("1 the configuration names images", len(images) >= 6, images)
    check("1 each is fixed", not not_fixed(given), not_fixed(given))

    for path in (*sorted((REPO / "modules").rglob("*.nf")), *sorted((REPO / "subworkflows").rglob("*.nf")), *sorted((REPO / "conf").glob("*.config")), REPO / "main.nf", REPO / "nextflow.config"):
        if path.is_file():
            check(f"2 {path.relative_to(REPO)}", not other_places(path.read_text(encoding="utf-8")), other_places(path.read_text(encoding="utf-8")))

    table = {r["parameter"]: r["identity"] for r in software_record.read_table(REPO / "assets/software.tsv") if r["kind"] == "image"}
    check("3 the same digests in the table", table == {n: given[n].partition("@")[2] or given.get(n + "_id") for n in images}, sorted(set(images) ^ set(table)))
    print("failed" if failures else "passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
