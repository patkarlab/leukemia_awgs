#!/usr/bin/env python3
"""
list_engine_phenotypes.py

Writes assets/pgx_engine_phenotypes.tsv: every phenotype the star-allele engine can give
for the entries whose class in force is prescriptive, and whether the table of the
sentences has a row for it. A maintainer's tool: run it when the engine's pin, a class or
a sentence changes.

    python3 tools/list_engine_phenotypes.py --image IMAGE@DIGEST [--engine-version 0.0.0]

The phenotype tables are read from the image of the engine, which must be on the machine;
nothing is fetched. The comment lines of the table stay.
"""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ASSETS = REPO / "assets"
FOLDER, JAR = "org/pharmgkb/pharmcat/phenotype", "/pharmcat/pharmcat.jar"
COLUMNS = ["entry", "phenotype", "sentence", "engine_version"]


def table(path):
    return list(csv.DictReader((ln for ln in Path(path).read_text().splitlines() if not ln.startswith("#")), delimiter="\t"))


def prescriptive(entries, overrides):
    """The entries whose class in force is prescriptive."""
    other = {r["entry"]: r["reporting_class"] for r in overrides}
    return [e["symbol"] for e in entries if other.get(e["symbol"], e["reporting_class"]) == "prescriptive"]


def sentence_of(entry, phenotype, meanings, words):
    """row, no dosing sentence or none held: what the step says for the phenotype."""
    plain = phenotype.lower()
    if words["no_dosing_phenotype"] in plain:
        return "no dosing sentence"
    held = {(m["entry"], m["phenotype"].lower()) for m in meanings if m["printed"] == "yes"}
    return "row" if (entry, plain.removeprefix(words["possible_phenotype"] + " ")) in held else "none held"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", required=True)
    ap.add_argument("--engine-version", required=True)
    ap.add_argument("--entries-table", type=Path, default=ASSETS / "aWGS_AL_v2_pgx_entries.tsv")
    ap.add_argument("--out", type=Path, default=ASSETS / "pgx_engine_phenotypes.tsv")
    args = ap.parse_args(argv)
    words = {r["key"]: r["value"] for r in table(ASSETS / "pgx_entry_words.tsv")}
    meanings, rows = table(ASSETS / "pgx_implications.tsv"), []
    for entry in prescriptive(table(args.entries_table), table(ASSETS / "pgx_reporting_overrides.tsv")):
        got = subprocess.run(["docker", "run", "--rm", "--network", "none", args.image, "unzip", "-p", JAR, f"{FOLDER}/{entry}.json"], capture_output=True, text=True, check=True)
        for phenotype in sorted({str(d["generesult"]) for d in json.loads(got.stdout)["diplotypes"]}):
            rows.append([entry, phenotype, sentence_of(entry, phenotype, meanings, words), args.engine_version])
    notes = [ln for ln in args.out.read_text().splitlines() if ln.startswith("#")] if args.out.exists() else []
    args.out.write_text("\n".join(notes + ["\t".join(r) for r in [COLUMNS] + rows]) + "\n")
    print(f"{len(rows)} phenotypes; none held: " + "; ".join(f"{r[0]} {r[1]}" for r in rows if r[2] == "none held"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
