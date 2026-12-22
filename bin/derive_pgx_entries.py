#!/usr/bin/env python3
"""
derive_pgx_entries.py

Derives, from the workbook of the panel bundle, the table of the panel's
pharmacogenomic entries with the reporting class of each, and writes it as an
asset table. The list and the classes are properties of the panel design, so
they are read from the bundle and never typed.

  bin/derive_pgx_entries.py --bundle <bundle> --sheet PGx \\
      --genes-bed bed/aWGS_AL_v2_pgx_genes_hg38.bed \\
      --out assets/aWGS_AL_v2_pgx_entries.tsv

The sheet gives one row per entry with its reporting class as a sentence that
starts with the class in capitals ("PRESCRIPTIVE - guideline dosing"). Written
per entry: symbol, tier, the revision that added it, drug class, the class in
lower case (reporting_class), the sentence as written (reporting_class_text),
key variants, evidence, variant type, and the gene interval on hg38 from the
BED named by --genes-bed (0-based start). The MD5 of both files read is
written into the header, so the table states what it was derived from.

--check derives again and compares with the file already there; it exits 1
when they differ (the bundle changed, or the table was edited by hand).

The workbook is read with the standard library alone (an .xlsx file is a zip
of XML parts). No gene and no class is named in this script.
"""
import argparse
import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

__version__ = "0.1.0"
WORKBOOK = "docs/AL_aWGS_panel_T2T.xlsx"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/package/2006/relationships"}
# column of the sheet -> column of the asset table
COLUMNS = [("Gene / region", "symbol"), ("Tier", "tier"), ("Added", "added"), ("Drug class", "drug_class"),
           ("Reporting class", "reporting_class_text"), ("Key variants", "key_variants"),
           ("Evidence", "evidence"), ("Variant type", "variant_type")]


class DeriveError(Exception):
    pass


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def column_index(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_sheet(workbook, sheet):
    """Rows of a sheet as lists of strings (empty string for an empty cell)."""
    with zipfile.ZipFile(workbook) as z:
        book = ElementTree.fromstring(z.read("xl/workbook.xml"))
        rels = ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = {r.get("Id"): r.get("Target") for r in rels.findall("p:Relationship", NS)}
        part = None
        for s in book.find("m:sheets", NS):
            if s.get("name") == sheet:
                part = target[s.get(f"{{{NS['r']}}}id")]
        if part is None:
            raise DeriveError(f"{workbook}: no sheet named '{sheet}'")
        part = part.lstrip("/")
        part = part if part.startswith("xl/") else "xl/" + part
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        rows = []
        for row in ElementTree.fromstring(z.read(part)).iter(f"{{{NS['m']}}}row"):
            cells = {}
            for c in row.findall("m:c", NS):
                v = c.find("m:v", NS)
                if c.get("t") == "s" and v is not None:
                    text = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    text = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
                else:
                    text = v.text if v is not None and v.text is not None else ""
                    if re.fullmatch(r"-?\d+\.0", text):
                        text = text[:-2]
                cells[column_index(c.get("r"))] = " ".join(text.split())
            if cells:
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows


def derive(bundle, sheet, genes_bed):
    workbook = Path(bundle) / WORKBOOK
    bed = Path(bundle) / genes_bed
    for f in (workbook, bed):
        if not f.is_file():
            raise DeriveError(f"{f} not found")
    rows = read_sheet(workbook, sheet)
    header = rows[0]
    missing = [c for c, _ in COLUMNS if c not in header]
    if missing:
        raise DeriveError(f"{workbook}, sheet {sheet}: column(s) missing: {', '.join(missing)}")
    idx = {c: header.index(c) for c, _ in COLUMNS}
    spans = {}
    for ln in open(bed):
        if ln.strip() and not ln.startswith("#"):
            c = ln.rstrip("\n").split("\t")
            for name in c[3].split(","):
                if name in spans:
                    raise DeriveError(f"{bed}: {name} twice")
                spans[name] = (c[0], c[1], c[2])
    out, seen = [], set()
    for r in rows[1:]:
        r = r + [""] * (len(header) - len(r))
        rec = {new: r[idx[old]] for old, new in COLUMNS}
        if not rec["symbol"]:
            continue
        if rec["symbol"] in seen:
            raise DeriveError(f"sheet {sheet}: {rec['symbol']} twice")
        seen.add(rec["symbol"])
        text = rec["reporting_class_text"]
        if " - " not in text:
            raise DeriveError(f"sheet {sheet}: {rec['symbol']}: reporting class '{text}' has no ' - '")
        rec["reporting_class"] = text.split(" - ", 1)[0].lower().replace("-", " ")
        if rec["symbol"] not in spans:
            raise DeriveError(f"{rec['symbol']} of sheet {sheet} is not in {bed}")
        rec["hg38_chrom"], rec["hg38_start"], rec["hg38_end"] = spans[rec["symbol"]]
        out.append(rec)
    extra = sorted(set(spans) - seen)
    if extra:
        raise DeriveError(f"{bed}: not in sheet {sheet}: {', '.join(extra)}")
    cols = ["symbol", "tier", "added", "drug_class", "reporting_class", "reporting_class_text", "key_variants",
            "evidence", "variant_type", "hg38_chrom", "hg38_start", "hg38_end"]
    classes = sorted({r["reporting_class"] for r in out})
    buf = io.StringIO()
    buf.write(f"# Pharmacogenomic entries of the panel with their reporting class, as the panel bundle\n"
              f"# gives them (workbook sheet {sheet}).\n"
              f"# GENERATED, do not edit by hand:\n"
              f"#   bin/derive_pgx_entries.py --bundle <{Path(bundle).name}> --sheet {sheet} --genes-bed {genes_bed}\n"
              f"# Read from:\n#   {md5(workbook)}  {WORKBOOK}\n#   {md5(bed)}  {genes_bed}\n"
              f"# {len(out)} entries; classes: {', '.join(classes)}. What a pipeline step does with a\n"
              f"# class is written in that step and its rules table, not here.\n")
    buf.write("\t".join(cols) + "\n")
    for r in out:
        buf.write("\t".join(r[c] for c in cols) + "\n")
    return buf.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", required=True, type=Path, help="directory of the panel bundle")
    ap.add_argument("--sheet", required=True, help="sheet of the bundle's workbook")
    ap.add_argument("--genes-bed", required=True, help="BED of the entries' gene intervals, relative to the bundle")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--check", action="store_true", help="compare with --out instead of writing it")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        text = derive(args.bundle, args.sheet, args.genes_bed)
    except DeriveError as exc:
        sys.stderr.write(f"derive_pgx_entries: {exc}\n")
        return 1
    if args.check:
        if not args.out.is_file() or args.out.read_text() != text:
            sys.stderr.write(f"derive_pgx_entries: {args.out} differs from what the bundle gives\n")
            return 1
        sys.stderr.write(f"derive_pgx_entries: {args.out} matches the bundle\n")
        return 0
    args.out.write_text(text)
    n = sum(1 for ln in text.splitlines() if ln and not ln.startswith("#")) - 1
    sys.stderr.write(f"derive_pgx_entries: {n} entries -> {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
