#!/usr/bin/env python3
"""
run_annovar_tables.py

Run ANNOVAR (table_annovar.pl) on a call file with a list of its tables, and
write its answers keyed by the record of the call file.

The command is that of the targeted pipeline (patkarlab/nf-core-tspipe,
bin/annotate.py at commit 1199a60):

    perl table_annovar.pl <vcf> <tables folder> -buildver <build>
         -out <prefix> -remove -protocol <names> -operation <kinds>
         -nastring . -vcfinput

The tables
----------
--protocol name:kind[,name:kind...], kind g (by gene), f (by allele) or r
(by region), in the order they are given. Which tables are used is a
parameter of the run; no table is named here.

Before ANNOVAR is started every file it will read is looked for:
<folder>/<build>_<name>.txt for each table and, for a table by gene, the
transcript sequences <folder>/<build>_<name>Mrna.fa. A file that is not
there is named and the script stops (exit 1): a table that is silently
absent would leave its columns empty without a visible failure.

Keying the answers to the records
---------------------------------
ANNOVAR writes insertions and deletions in its own form (position past the
anchor base, "-" for the absent allele), so its own coordinates do not match
the record. With -vcfinput it copies the record after its answers, in
columns named Otherinfo<n>. The record's chromosome is found there as the
targeted pipeline finds it: the first of those columns that holds the row's
chromosome, is followed by a position, and has alleles three and four
columns on. A row whose record is not found is counted; the script stops
when there is one, since such a row cannot be joined to its variant.

Output
------
--out-table  chrom, pos, ref, alt of the record, then ANNOVAR's own five
             coordinate columns under the prefix annovar_, then every
             answer column as ANNOVAR names it. ANNOVAR's "." (no answer)
             is kept.
--out-tables one row per table: its name, kind, file, bytes and the time
             the file was last changed.
"""

import argparse
import csv
import datetime
import gzip
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

__version__ = "0.1.0"

KINDS = ("g", "f", "r")
ALLELE = re.compile(r"(?:[ACGTNacgtn]+|\*)")
OWN = ("Chr", "Start", "End", "Ref", "Alt")
KEY = ("chrom", "pos", "ref", "alt")


class AnnovarError(Exception):
    pass


def parse_protocol(text):
    tables = []
    for part in str(text).split(","):
        name, colon, kind = part.strip().partition(":")
        if not name or not colon or kind not in KINDS:
            raise AnnovarError("protocol entry '%s' is not name:kind with kind "
                               "g, f or r" % part)
        if name in [t[0] for t in tables]:
            raise AnnovarError("table %s is named twice" % name)
        tables.append((name, kind))
    if not tables:
        raise AnnovarError("no table is named")
    return tables


def table_files(folder, build, tables):
    """[(name, kind, [files])] of the files ANNOVAR reads; raises with the
    name of the first file that is not there."""
    found = []
    for name, kind in tables:
        files = [Path(folder) / ("%s_%s.txt" % (build, name))]
        if kind == "g":
            files.append(Path(folder) / ("%s_%sMrna.fa" % (build, name)))
        for path in files:
            if not path.is_file():
                raise AnnovarError("ANNOVAR table file not found: %s (table %s)"
                                   % (path, name))
        found.append((name, kind, files))
    return found


def record_key(row, other):
    """(chrom, pos, ref, alt) of the record ANNOVAR copied into the row, or
    None."""
    chrom = (row.get("Chr") or "").strip()
    if not chrom:
        return None
    for i in range(len(other) - 4):
        value = (row.get(other[i]) or "").strip()
        if value != chrom and value != chrom.replace("chr", "") and "chr" + value != chrom:
            continue
        pos = (row.get(other[i + 1]) or "").strip()
        if not pos.isdigit() or int(pos) <= 0:
            continue
        ref = (row.get(other[i + 3]) or "").strip()
        alt = (row.get(other[i + 4]) or "").strip()
        if not (ALLELE.fullmatch(ref) and ALLELE.fullmatch(alt)):
            continue
        return chrom, pos, ref, alt
    return None


def other_columns(names):
    other = [n for n in names if n and n.startswith("Otherinfo")]
    try:
        other.sort(key=lambda n: int(n[len("Otherinfo"):] or 0))
    except ValueError:
        other.sort()
    return other


def keyed_table(multianno, out_path):
    """Write the keyed table; returns (rows, rows without a record)."""
    rows, lost = 0, 0
    with open(multianno, newline="") as handle, open(out_path, "w") as out:
        reader = csv.reader(handle, delimiter="\t")
        try:
            names = next(reader)
        except StopIteration:
            raise AnnovarError("%s is empty" % multianno)
        for column in OWN:
            if column not in names:
                raise AnnovarError("%s has no column %s" % (multianno, column))
        other = other_columns(names)
        answers = [n for n in names if n not in OWN and n not in other]
        out.write("\t".join(list(KEY) + ["annovar_" + c for c in OWN] + answers) + "\n")
        for cells in reader:
            # the copied record can hold more cells than the header names
            row = dict(zip(names, cells))
            extra = cells[len(names):]
            for number, cell in enumerate(extra):
                row["Otherinfo_extra%d" % number] = cell
            more = other + ["Otherinfo_extra%d" % n for n in range(len(extra))]
            key = record_key(row, more)
            rows += 1
            if key is None:
                lost += 1
                continue
            out.write("\t".join(list(key) + [row.get(c, ".") or "." for c in OWN]
                                + [row.get(c, ".") or "." for c in answers]) + "\n")
    return rows, lost


def plain_vcf(path, folder):
    """ANNOVAR reads a plain call file: a compressed one is unpacked."""
    path = Path(path)
    if path.suffix != ".gz":
        return path
    target = Path(folder) / path.name[:-len(".gz")]
    with gzip.open(path, "rb") as source, open(target, "wb") as out:
        shutil.copyfileobj(source, out)
    return target


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Run ANNOVAR with a list of tables and key its answers "
                    "to the records of the call file.")
    ap.add_argument("--vcf", required=True)
    ap.add_argument("--annovar-dir", required=True,
                    help="folder that holds table_annovar.pl")
    ap.add_argument("--db", required=True, help="folder of the tables")
    ap.add_argument("--build", required=True)
    ap.add_argument("--protocol", required=True, help="name:kind[,name:kind...]")
    ap.add_argument("--out-prefix", required=True)
    ap.add_argument("--out-table", required=True)
    ap.add_argument("--out-tables", required=True)
    ap.add_argument("--perl", default="perl")
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)

    try:
        tables = parse_protocol(args.protocol)
        script = Path(args.annovar_dir) / "table_annovar.pl"
        if not script.is_file():
            raise AnnovarError("ANNOVAR script not found: %s" % script)
        files = table_files(args.db, args.build, tables)
        with open(args.out_tables, "w") as out:
            out.write("table\tkind\tfile\tbytes\tlast_changed\n")
            for name, kind, paths in files:
                for path in paths:
                    stat = os.stat(path)
                    changed = datetime.datetime.fromtimestamp(
                        stat.st_mtime).strftime("%Y-%m-%d")
                    out.write("\t".join([name, kind, path.name, str(stat.st_size),
                                         changed]) + "\n")
        work = Path(args.out_prefix).resolve().parent
        work.mkdir(parents=True, exist_ok=True)
        vcf = plain_vcf(args.vcf, work)
        command = [args.perl, str(script), str(vcf), str(args.db),
                   "-buildver", args.build, "-out", args.out_prefix, "-remove",
                   "-protocol", ",".join(name for name, _ in tables),
                   "-operation", ",".join(kind for _, kind in tables),
                   "-nastring", ".", "-vcfinput"]
        done = subprocess.run(command, capture_output=True, text=True)
        sys.stderr.write(done.stderr[-4000:])
        if done.returncode != 0:
            raise AnnovarError("ANNOVAR ended with exit %d" % done.returncode)
        multianno = Path("%s.%s_multianno.txt" % (args.out_prefix, args.build))
        if not multianno.is_file() or multianno.stat().st_size == 0:
            raise AnnovarError("ANNOVAR wrote no table (%s)" % multianno)
        rows, lost = keyed_table(multianno, args.out_table)
        if lost:
            raise AnnovarError("%d of %d rows of ANNOVAR carry no record of the "
                               "call file" % (lost, rows))
    except (AnnovarError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    print("[run_annovar_tables] %d rows, every one keyed to its record; tables: %s"
          % (rows, ", ".join("%s (%s)" % t for t in tables)), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
