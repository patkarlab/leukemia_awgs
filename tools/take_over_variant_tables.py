#!/usr/bin/env python3
"""
take_over_variant_tables.py

Take the small-variant tables of the targeted pipeline over into assets/,
each with its provenance, or check that the tables in assets/ are still what
was taken over.

A maintainer's tool, not a pipeline step: it lives in tools/, which is not on
the path of any task.

What is taken over
------------------
From a clone of the targeted pipeline (--source), at the commit the clone
stands on:

  hotspots   assets/myeloid_hotspots.tsv
             -> assets/small_variant_hotspots.tsv
  blacklist  references/blacklist_file.tsv
             -> assets/small_variant_blacklist.tsv
  severity   the consequence ranking in bin/annotate.py
             -> assets/small_variant_consequence_severity.tsv
  cava       assets/cava/cava_config.template.txt and the five files of
             assets/cava/mane-1.5-grch38-refseq/
             -> assets/cava/, with assets/cava/TAKEN_OVER.tsv

Only these named files are opened. No folder of the clone is listed, so
nothing else of it can be read by this tool.

Rows are taken over as they stand. A table of this repository carries, above
the rows, comment lines that begin "# " and name the repository, the path,
the commit, the commit that last changed the file, and the checksum of the
file as it stood there. Columns of this repository's own stand after the
source's columns and are named in the line "# own_columns:".

  hotspots   own columns Always_Exempt and Changed_Here. The values of
             Always_Exempt are kept from the table in assets/ when the tool
             is run again; a row that is new gets "no". Changed_Here says
             what this repository changed after the take-over: "no", "added"
             for a row that is not in the source, or "was <column>=<value>"
             (several joined by "; ") for a row whose cells were changed.
             The source is rebuilt by taking added rows out and putting the
             earlier values back. The tool does not write over a table that
             carries such changes.
  blacklist  own column derived_from_assay, the value of --assay on every
             row. The source's header line, which begins "#", is written
             without the "#"; its "##" lines are kept.

Checking (--check, needs no clone)
----------------------------------
From each table in assets/ the source file is rebuilt (own comment lines and
own columns taken off) and its checksum compared with the one recorded in
the table. The files of assets/cava/ are compared with TAKEN_OVER.tsv. Any
difference is named and the tool exits 1.

Usage
-----
    python3 tools/take_over_variant_tables.py --source <clone> --assay <text>
    python3 tools/take_over_variant_tables.py --check
"""

import argparse
import datetime
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

__version__ = "0.1.0"

REPOSITORY = "patkarlab/nf-core-tspipe"

HOTSPOT_SOURCE = "assets/myeloid_hotspots.tsv"
HOTSPOT_TABLE = "small_variant_hotspots.tsv"
HOTSPOT_OWN = "Always_Exempt"
HOTSPOT_CHANGED = "Changed_Here"
HOTSPOT_OWN_COLUMNS = (HOTSPOT_OWN, HOTSPOT_CHANGED)
HOTSPOT_KEY = ("Gene", "Hotspot", "Match_Type", "Disease_Context")

BLACKLIST_SOURCE = "references/blacklist_file.tsv"
BLACKLIST_TABLE = "small_variant_blacklist.tsv"
BLACKLIST_OWN = "derived_from_assay"

SEVERITY_SOURCE = "bin/annotate.py"
SEVERITY_TABLE = "small_variant_consequence_severity.tsv"
SEVERITY_START = "CONSEQUENCE_RANK = {"
SEVERITY_END = "])"

CAVA_SOURCES = (
    "assets/cava/cava_config.template.txt",
    "assets/cava/mane-1.5-grch38-refseq/CAVA_MANE_1.5_GRCh38_REFSEQ.cesis",
    "assets/cava/mane-1.5-grch38-refseq/CAVA_MANE_1.5_GRCh38_REFSEQ.gz",
    "assets/cava/mane-1.5-grch38-refseq/CAVA_MANE_1.5_GRCh38_REFSEQ.gz.tbi",
    "assets/cava/mane-1.5-grch38-refseq/CAVA_MANE_1.5_GRCh38_REFSEQ.txt",
    "assets/cava/mane-1.5-grch38-refseq/PROVENANCE.txt",
)
CAVA_RECORD = "cava/TAKEN_OVER.tsv"

HOTSPOT_TEXT = """\
# Hotspot table of the small-variant filter.
# The rows are those of the targeted pipeline, taken over as they stand.
#
# How the filter reads it, as the targeted pipeline's filter does:
#   - a row whose Match_Type is "residue" or "specific_aa" is used when its
#     Hotspot begins with at most one capital letter and then a number; that
#     number is the residue. The amino acid change is not compared, also for
#     "specific_aa" rows.
#   - a row whose Match_Type is "residue_<first>_<last>" gives a range of
#     residues.
#   - every other row is not read by the filter. The rows that are not read
#     are listed, with what would make each of them work, in
#     docs/SMALL_VARIANT_PROPOSED_HOTSPOT_ROWS.tsv. None of those proposals
#     is applied until the laboratory marks it.
#   A variant lies at a hotspot residue when its gene is in the table and the
#   residue number of its protein change lies at one of the gene's residues
#   or in one of its ranges. Such a variant is not labelled CLINVAR_BENIGN or
#   NON_REPORTABLE_CONSEQUENCE, and, unless its consequence is synonymous,
#   not LOW_CALLERS or LOW_DEPTH.
#
# Always_Exempt (this repository's own column): "yes" on a row whose residue
#   is exempt from LOW_CALLERS, LOW_DEPTH and NO_CALLER_INFO whatever the
#   consequence. The targeted pipeline has this as a test for one gene and
#   two residues in its code (bin/variant_filter.py, lines 626 to 631, 643);
#   here it is a value of the table, and no gene is named in code.
#
# Changed_Here (this repository's own column): "no" on a row that stands as
#   it was taken over; "added" on a row that is not in the source; "was
#   <column>=<value>" on a row of which a cell was changed here, with the
#   value it had.
#
# Changes to rows go through tools/apply_review_rows.py, each on the
# laboratory's mark. The table is written and checked by
# tools/take_over_variant_tables.py: its check takes the changes made here
# back and compares the rest with the source.
"""

BLACKLIST_TEXT = """\
# Blacklist of the small-variant filter.
# The rows are those of the targeted pipeline, taken over whole. A row that
# is hit is labelled BLACKLIST and keeps its place in the all-rows table,
# with the reason. Every run reports the hits that would otherwise be PASS.
#
# match_mode "exact": position, reference and alternate allele must agree.
# match_mode "region_indel": any insertion or deletion that overlaps the
#   region; single-base changes in the region are not hit.
#
# derived_from_assay (this repository's own column): the assay whose samples
#   the row was derived from. No row was derived from this assay: the
#   builder from normal samples is not run until the laboratory says this
#   assay has enough normal samples.
#
# The "##" lines below, also those among the rows, are the source's own.
"""

SEVERITY_TEXT = """\
# Severity order of the consequence terms, most severe first. Of the
# transcripts VEP reports for a variant one is chosen: the MANE Select
# transcript when there is one, then the most severe consequence by this
# order, then VEP's own pick, then the order of VEP's output. A term that is
# not listed ranks after every listed one.
# The order is that of the targeted pipeline (Ensembl's own order of
# severity), taken over as it stands.
"""


class TakeOverError(Exception):
    pass


def md5_bytes(data):
    return hashlib.md5(data).hexdigest()


def git(source, *args):
    out = subprocess.run(["git", "-C", str(source)] + list(args),
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise TakeOverError("git %s failed in the clone: %s"
                            % (" ".join(args), out.stderr.strip()))
    return out.stdout.strip()


def provenance(source, path, data):
    """The comment lines that say where a file came from."""
    head = git(source, "rev-parse", "HEAD")
    head_date = git(source, "log", "-1", "--format=%cs", "HEAD")
    last = git(source, "log", "-1", "--format=%h (%cs)", "--", path)
    if not last:
        raise TakeOverError("%s has no commit in the clone" % path)
    if git(source, "status", "--porcelain", "--", path):
        raise TakeOverError("%s differs from its commit in the clone" % path)
    return [
        "# source_repository: %s" % REPOSITORY,
        "# source_path: %s" % path,
        "# source_commit: %s (%s)" % (head, head_date),
        "# source_last_changed: %s" % last,
        "# source_md5: %s" % md5_bytes(data),
        "# taken_over: %s" % datetime.date.today().isoformat(),
    ]


def own_lines(text):
    return [line.rstrip() for line in text.splitlines()]


def recorded(lines, key):
    """The value of one provenance line of a table."""
    for line in lines:
        if line.startswith("# %s:" % key):
            return line.split(":", 1)[1].strip()
    raise TakeOverError("no line '# %s:' in the table" % key)


def split_table(text):
    """Own comment lines, the source's comment lines, header, rows."""
    if not text.endswith("\n"):
        raise TakeOverError("the table does not end with a line end")
    own, kept, body = [], [], []
    for line in text[:-1].split("\n"):
        if line == "#" or line.startswith("# "):
            if body:
                raise TakeOverError("a comment line stands below the header")
            own.append(line)
        elif line.startswith("#"):
            if body:
                raise TakeOverError("a comment line stands below the header")
            kept.append(line)
        else:
            body.append(line)
    if not body:
        raise TakeOverError("the table has no header line")
    return own, kept, body[0], body[1:]


# ---------------------------------------------------------------- hotspots --

def hotspot_rebuild(text):
    """The source file, rebuilt from the table of this repository."""
    own, kept, header, rows = split_table(text)
    if kept:
        raise TakeOverError("unexpected comment line: %s" % kept[0])
    names = header.split("\t")
    width = len(HOTSPOT_OWN_COLUMNS)
    if tuple(names[-width:]) != HOTSPOT_OWN_COLUMNS:
        raise TakeOverError("the last columns are not %s"
                            % ", ".join(HOTSPOT_OWN_COLUMNS))
    source_names = names[:-width]
    out = ["\t".join(source_names)]
    for number, row in enumerate(rows, start=1):
        cells = row.split("\t")
        if len(cells) != len(names):
            raise TakeOverError("row %d has %d cells, the header %d"
                                % (number, len(cells), len(names)))
        exempt, changed = cells[-width:]
        if exempt not in ("yes", "no"):
            raise TakeOverError("row %d: %s is '%s', not yes or no"
                                % (number, HOTSPOT_OWN, exempt))
        cells = cells[:-width]
        if changed == "added":
            continue
        if changed.startswith("was "):
            for pair in changed[len("was "):].split("; "):
                column, equals, value = pair.partition("=")
                if not equals or column not in source_names:
                    raise TakeOverError("row %d: %s entry '%s' is not "
                                        "<column>=<value> of a source column"
                                        % (number, HOTSPOT_CHANGED, pair))
                cells[source_names.index(column)] = value
        elif changed != "no":
            raise TakeOverError("row %d: %s is '%s'"
                                % (number, HOTSPOT_CHANGED, changed))
        out.append("\t".join(cells))
    return own, ("\n".join(out) + "\n").encode()


def hotspot_write(source, assets):
    data = (source / HOTSPOT_SOURCE).read_bytes()
    text = data.decode()
    if not text.endswith("\n") or "\r" in text:
        raise TakeOverError("%s: unexpected line ends" % HOTSPOT_SOURCE)
    lines = text[:-1].split("\n")
    names = lines[0].split("\t")
    for column in HOTSPOT_KEY:
        if column not in names:
            raise TakeOverError("%s has no column %s" % (HOTSPOT_SOURCE, column))
    for column in HOTSPOT_OWN_COLUMNS:
        if column in names:
            raise TakeOverError("%s already has a column %s"
                                % (HOTSPOT_SOURCE, column))
    kept_values = {}
    target = assets / HOTSPOT_TABLE
    if target.exists():
        _, _, old_header, old_rows = split_table(target.read_text())
        old_names = old_header.split("\t")
        changed_here = 0
        for row in old_rows:
            cells = dict(zip(old_names, row.split("\t")))
            changed_here += cells[HOTSPOT_CHANGED] != "no"
            kept_values[tuple(cells[c] for c in HOTSPOT_KEY)] = cells[HOTSPOT_OWN]
        if changed_here:
            raise TakeOverError(
                "%s carries %d row(s) changed or added in this repository; "
                "it is not written over" % (HOTSPOT_TABLE, changed_here))
    out = own_lines(HOTSPOT_TEXT) + ["#"]
    out += provenance(source, HOTSPOT_SOURCE, data)
    out += ["# own_columns: %s" % ", ".join(HOTSPOT_OWN_COLUMNS)]
    out.append("\t".join(names + list(HOTSPOT_OWN_COLUMNS)))
    kept = 0
    for number, row in enumerate(lines[1:], start=2):
        cells = row.split("\t")
        if len(cells) != len(names):
            raise TakeOverError("%s line %d has %d cells, the header %d"
                                % (HOTSPOT_SOURCE, number, len(cells), len(names)))
        key = tuple(dict(zip(names, cells))[c] for c in HOTSPOT_KEY)
        value = kept_values.get(key, "no")
        kept += value == "yes"
        out.append("\t".join(cells + [value, "no"]))
    new_text = "\n".join(out) + "\n"
    if hotspot_rebuild(new_text)[1] != data:
        raise TakeOverError("the hotspot table does not rebuild its source")
    target.write_text(new_text)
    return "%s: %d rows, %d with %s yes" % (HOTSPOT_TABLE, len(lines) - 1,
                                            kept, HOTSPOT_OWN)


# --------------------------------------------------------------- blacklist --

def blacklist_rebuild(text):
    """The source file, rebuilt from the table of this repository. The
    source's "##" lines stand where they stood, also among the rows."""
    if not text.endswith("\n"):
        raise TakeOverError("the table does not end with a line end")
    own, out, names, number = [], [], None, 0
    for line in text[:-1].split("\n"):
        if line.startswith("##"):
            out.append(line)
        elif line == "#" or line.startswith("# "):
            if names is not None:
                raise TakeOverError("an own comment line stands below the "
                                    "header")
            own.append(line)
        elif names is None:
            names = line.split("\t")
            if names[-1] != BLACKLIST_OWN:
                raise TakeOverError("the last column is not %s" % BLACKLIST_OWN)
            out.append("#" + "\t".join(names[:-1]))
        else:
            number += 1
            cells = line.split("\t")
            if len(cells) != len(names):
                raise TakeOverError("row %d has %d cells, the header %d"
                                    % (number, len(cells), len(names)))
            if not cells[-1].strip():
                raise TakeOverError("row %d: %s is empty"
                                    % (number, BLACKLIST_OWN))
            out.append("\t".join(cells[:-1]))
    if names is None:
        raise TakeOverError("the table has no header line")
    return own, ("\n".join(out) + "\n").encode()


def blacklist_write(source, assets, assay):
    data = (source / BLACKLIST_SOURCE).read_bytes()
    text = data.decode()
    if not text.endswith("\n") or "\r" in text:
        raise TakeOverError("%s: unexpected line ends" % BLACKLIST_SOURCE)
    out = own_lines(BLACKLIST_TEXT) + ["#"]
    out += provenance(source, BLACKLIST_SOURCE, data)
    out += ["# own_columns: %s" % BLACKLIST_OWN]
    names, rows = None, 0
    for number, line in enumerate(text[:-1].split("\n"), start=1):
        if line.startswith("##"):
            out.append(line)
        elif names is None:
            if not line.startswith("#"):
                raise TakeOverError("%s line %d: a row above the header"
                                    % (BLACKLIST_SOURCE, number))
            names = line[1:].split("\t")
            out.append("\t".join(names + [BLACKLIST_OWN]))
        elif line.startswith("#") or not line.strip():
            raise TakeOverError("%s line %d: a line that is neither a row "
                                "nor a '##' line" % (BLACKLIST_SOURCE, number))
        else:
            if len(line.split("\t")) != len(names):
                raise TakeOverError("%s line %d: %d cells, the header %d"
                                    % (BLACKLIST_SOURCE, number,
                                       len(line.split("\t")), len(names)))
            out.append(line + "\t" + assay)
            rows += 1
    if names is None:
        raise TakeOverError("%s has no header line" % BLACKLIST_SOURCE)
    new_text = "\n".join(out) + "\n"
    if blacklist_rebuild(new_text)[1] != data:
        raise TakeOverError("the blacklist does not rebuild its source")
    (assets / BLACKLIST_TABLE).write_text(new_text)
    return "%s: %d rows" % (BLACKLIST_TABLE, rows)


# ---------------------------------------------------------------- severity --

def severity_terms(text):
    """The terms of the ranking, in order, with the lines they stand on."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line.startswith(SEVERITY_START)]
    if len(starts) != 1:
        raise TakeOverError("%s: '%s' found %d times"
                            % (SEVERITY_SOURCE, SEVERITY_START, len(starts)))
    terms, end = [], None
    for i in range(starts[0] + 1, len(lines)):
        line = lines[i].strip()
        if line == SEVERITY_END:
            end = i
            break
        found = re.fullmatch(r'"([A-Za-z0-9_]+)",', line)
        if found:
            terms.append(found.group(1))
        elif not line.startswith("name: i for i, name in enumerate(["):
            raise TakeOverError("%s line %d: not a term: %s"
                                % (SEVERITY_SOURCE, i + 1, line))
    if end is None or not terms:
        raise TakeOverError("%s: the ranking has no end or no term"
                            % SEVERITY_SOURCE)
    if len(set(terms)) != len(terms):
        raise TakeOverError("%s: a term stands twice" % SEVERITY_SOURCE)
    return terms, starts[0] + 1, end + 1


def severity_write(source, assets):
    data = (source / SEVERITY_SOURCE).read_bytes()
    terms, first, last = severity_terms(data.decode())
    out = own_lines(SEVERITY_TEXT) + ["#"]
    out += provenance(source, SEVERITY_SOURCE, data)
    out += ["# source_lines: %d to %d" % (first, last),
            "# terms_md5: %s" % md5_bytes("\n".join(terms).encode())]
    out.append("rank\tterm")
    out += ["%d\t%s" % (rank, term) for rank, term in enumerate(terms)]
    (assets / SEVERITY_TABLE).write_text("\n".join(out) + "\n")
    return "%s: %d terms" % (SEVERITY_TABLE, len(terms))


def severity_check(text):
    own, kept, header, rows = split_table(text)
    if kept or header != "rank\tterm":
        raise TakeOverError("unexpected comment or header line")
    terms = []
    for number, row in enumerate(rows):
        rank, term = row.split("\t")
        if rank != str(number):
            raise TakeOverError("rank %s stands at place %d" % (rank, number))
        terms.append(term)
    return own, md5_bytes("\n".join(terms).encode())


# -------------------------------------------------------------------- cava --

def cava_target(path):
    return path[len("assets/"):]


def cava_write(source, assets):
    head = git(source, "rev-parse", "HEAD")
    head_date = git(source, "log", "-1", "--format=%cs", "HEAD")
    out = ["# Files of CAVA taken over from the targeted pipeline: the",
           "# configuration template and the transcript catalogue (MANE 1.5,",
           "# RefSeq identifiers, GRCh38). How the catalogue was built is in",
           "# mane-1.5-grch38-refseq/PROVENANCE.txt, the source's own note.",
           "# Written and checked by tools/take_over_variant_tables.py.",
           "#",
           "# source_repository: %s" % REPOSITORY,
           "# source_commit: %s (%s)" % (head, head_date),
           "# taken_over: %s" % datetime.date.today().isoformat(),
           "file\tbytes\tmd5\tsource_path\tsource_last_changed"]
    for path in CAVA_SOURCES:
        data = (source / path).read_bytes()
        if git(source, "status", "--porcelain", "--", path):
            raise TakeOverError("%s differs from its commit in the clone" % path)
        last = git(source, "log", "-1", "--format=%h (%cs)", "--", path)
        target = assets / cava_target(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / path, target)
        out.append("\t".join([cava_target(path)[len("cava/"):], str(len(data)),
                              md5_bytes(data), path, last]))
    (assets / CAVA_RECORD).write_text("\n".join(out) + "\n")
    return "cava: %d files" % len(CAVA_SOURCES)


def cava_check(assets):
    _, kept, header, rows = split_table((assets / CAVA_RECORD).read_text())
    names = header.split("\t")
    problems = []
    listed = set()
    for row in rows:
        cells = dict(zip(names, row.split("\t")))
        listed.add(cells["file"])
        path = assets / "cava" / cells["file"]
        if not path.is_file():
            problems.append("cava/%s is missing" % cells["file"])
            continue
        data = path.read_bytes()
        if md5_bytes(data) != cells["md5"] or str(len(data)) != cells["bytes"]:
            problems.append("cava/%s is not the file that was taken over"
                            % cells["file"])
    present = {str(p.relative_to(assets / "cava"))
               for p in (assets / "cava").rglob("*") if p.is_file()}
    for extra in sorted(present - listed - {"TAKEN_OVER.tsv"}):
        problems.append("cava/%s is not in TAKEN_OVER.tsv" % extra)
    return problems, len(rows)


# -------------------------------------------------------------------- main --

def check(assets):
    problems, lines = [], []
    for name, rebuild in ((HOTSPOT_TABLE, hotspot_rebuild),
                          (BLACKLIST_TABLE, blacklist_rebuild)):
        try:
            own, data = rebuild((assets / name).read_text())
            if md5_bytes(data) != recorded(own, "source_md5"):
                problems.append("%s: its rows are not the rows that were "
                                "taken over" % name)
            lines.append("%s: rows as taken over at %s"
                         % (name, recorded(own, "source_commit")))
        except (TakeOverError, OSError) as error:
            problems.append("%s: %s" % (name, error))
    try:
        own, terms_md5 = severity_check((assets / SEVERITY_TABLE).read_text())
        if terms_md5 != recorded(own, "terms_md5"):
            problems.append("%s: its terms are not the terms that were "
                            "taken over" % SEVERITY_TABLE)
        lines.append("%s: terms as taken over at %s"
                     % (SEVERITY_TABLE, recorded(own, "source_commit")))
    except (TakeOverError, OSError, ValueError) as error:
        problems.append("%s: %s" % (SEVERITY_TABLE, error))
    try:
        cava_problems, count = cava_check(assets)
        problems += cava_problems
        lines.append("cava: %d files compared" % count)
    except (TakeOverError, OSError) as error:
        problems.append("cava: %s" % error)
    return problems, lines


def main():
    ap = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path,
                    help="clone of the targeted pipeline")
    ap.add_argument("--assets", type=Path,
                    default=Path(__file__).resolve().parent.parent / "assets",
                    help="assets folder of this repository")
    ap.add_argument("--assay", default=None,
                    help="the assay the blacklist rows were derived from")
    ap.add_argument("--check", action="store_true",
                    help="compare the tables in assets/ with what was taken "
                         "over; needs no clone")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    if args.check:
        problems, lines = check(args.assets)
        for line in lines:
            print(line)
        for problem in problems:
            print("NOT AS TAKEN OVER: " + problem, file=sys.stderr)
        return 1 if problems else 0

    if args.source is None or not args.assay:
        ap.error("--source and --assay are needed, or --check")
    try:
        print(hotspot_write(args.source, args.assets))
        print(blacklist_write(args.source, args.assets, args.assay))
        print(severity_write(args.source, args.assets))
        print(cava_write(args.source, args.assets))
    except (TakeOverError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    problems, _ = check(args.assets)
    for problem in problems:
        print("NOT AS TAKEN OVER: " + problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
