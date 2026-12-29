#!/usr/bin/env python3
"""
small_variant_facts.py

Writes the two small-variant tables as they are published: the table of
every row and the clinical table, each completed to the columns of the
column table and with this pipeline's facts about the place of a row after
the columns of the steps before.

The step applies no rule and removes no row. Filter comes with the tables
and is carried unchanged; a fact written here feeds no rule, no filter and
no label. Whether a variant matters is the reader's to decide.

Facts, on every row of both tables
----------------------------------
  panel_label, on_panel    the gene of the row is, or is not, a gene of the
                           panel BED (aliases resolved; the label is read
                           with the shared reader of panel labels)
  excluded_locus           the gene starts with a prefix of the table of
                           excluded loci
  <list>                   yes or no: the gene of the row is in a gene list
                           given with --gene-list <list>=<table> (first
                           column of the table; aliases resolved). The
                           column table holds one place for these columns.
  in_duplicated_region     yes or no: the bases of the row, from Start to
                           End, overlap a region of the table of duplicated
                           regions of the reference
  duplicated_region_copy   for such a row: how many regions of the table it
                           overlaps, and the copy most alike with its
                           identity and place

A fact on the rows labelled common
----------------------------------
  exact_allele_not_common  for a row the filter labelled as a common
                           polymorphism by its own highest frequency (Max_AF,
                           VEP's highest of any population): whether the
                           exact allele is common in the sources joined by
                           exact allele (max_population_frequency) at the
                           same value of the rules table. yes: it is listed
                           there at or below the value; no: above it; "no
                           record": those sources do not list the allele; not
                           assessed, with the reason, outside the regions
                           they were looked up in. The missing word on a row
                           with another label (every row of the clinical
                           table, therefore), and on a joined record that
                           takes the label from its components.

The table of duplicated regions is the table genomicSuperDups of the UCSC
Genome Browser as it is distributed: no header, the names of its columns in
the schema file beside it, and 0-based half-open intervals. It lists copies
of at least 1,000 bases that agree in 90 per cent of their bases or more;
a gene family whose members are less alike is not in it, and a row there
reads "no". Without the table both columns read "not assessed".

Completing. A column that the column table gives a table and that the table
handed in does not have belongs to a step that did not run (a switch of the
run). It is written at its place with "not assessed" and that reason, so
that the published tables have the same columns whatever was switched off.

Counts. The number of rows of the table of every row under each Filter
value, in the order of the rules, and the number of all rows.

Words and wordings are rows of the rules table (rule "facts"); the names
and the order of the columns come from the column table. No gene, caller or
position is named in this script.
"""

import argparse
import gzip
import re
import sys
from pathlib import Path

import filter_al_somatic_candidates as panel_reader
from small_variant_assets import AssetError, Columns, Rules
from small_variant_filter import FilterError, data_lines, new_header

__version__ = "0.2.0"

RULE = "facts"
STEP = "facts"
HEAD = "# "
TABLES = ("all_rows", "clinical")
PANEL, ON_PANEL, EXCLUDED = "panel_label", "on_panel", "excluded_locus"
IN_REGION, REGION_COPY = "in_duplicated_region", "duplicated_region_copy"
GENE_LISTS = "{gene_list}"
EXACT = "exact_allele_not_common"
MAX_AF, EXACT_AF, STATUS = "Max_AF", "max_population_frequency", "population_status"
COMMON = "common_polymorphism"
WRITES = (PANEL, ON_PANEL, EXCLUDED, GENE_LISTS, IN_REGION, REGION_COPY, EXACT)
READS = ("Chr", "Start", "End", "Gene", "Filter", MAX_AF, EXACT_AF, STATUS)
SCHEMA_COLUMN = re.compile(r"^\s*`([^`]+)`\s")
REGION_COLUMNS = ("chrom", "chromStart", "chromEnd", "otherChrom", "otherStart", "otherEnd",
                  "fracMatch")
BIN = 1 << 14


class FactsError(Exception):
    pass


def gene_lists(specs):
    """--gene-list NAME=TABLE -> {NAME: the symbols of the first column}."""
    lists = {}
    for spec in specs or []:
        name, _, path = spec.partition("=")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) or not path:
            raise FactsError("--gene-list wants NAME=TABLE, not '%s'" % spec)
        if name in lists:
            raise FactsError("the gene list %s is given twice" % name)
        with open(path) as handle:
            cells = [line.split("\t")[0].strip() for line in handle
                     if line.strip() and not line.startswith("#")]
        lists[name] = {canonical(symbol) for symbol in cells[1:] if symbol}
        if not lists[name]:
            raise FactsError("the gene list %s is empty" % path)
    return lists


def canonical(symbol):
    text = symbol.strip().upper()
    return (panel_reader.ALIAS_TO_SYMBOL or {}).get(text, text)


class Regions:
    """The table of duplicated regions, read by chromosome and place."""

    def __init__(self, table, schema):
        with open(schema) as handle:
            names = [found.group(1) for found in map(SCHEMA_COLUMN.match, handle) if found]
        absent = [name for name in REGION_COLUMNS if name not in names]
        if absent:
            raise FactsError("%s names no column %s" % (schema, ", ".join(absent)))
        at = [names.index(name) for name in REGION_COLUMNS]
        self.bins, self.read = {}, 0
        opener = gzip.open if str(table).endswith(".gz") else open
        with opener(table, "rt") as handle:
            for number, raw in enumerate(handle, start=1):
                cells = raw.rstrip("\n").split("\t")
                if len(cells) != len(names):
                    raise FactsError("%s: row %d has %d cells, the schema names %d columns"
                                     % (table, number, len(cells), len(names)))
                chrom, start, end, other, other_start, other_end, identity = (
                    cells[place] for place in at)
                try:
                    region = (int(start) + 1, int(end), float(identity), other,
                              int(other_start) + 1, int(other_end), identity)
                except ValueError:
                    raise FactsError("%s: row %d: a place or the identity is not a number"
                                     % (table, number))
                if region[0] > region[1]:
                    raise FactsError("%s: row %d: the region ends before it begins"
                                     % (table, number))
                for part in range(region[0] // BIN, region[1] // BIN + 1):
                    self.bins.setdefault((chrom, part), []).append(region)
                self.read += 1
        if not self.read:
            raise FactsError("%s holds no region" % table)

    def at(self, chrom, first, last):
        """The regions that overlap the bases first to last, each once."""
        found = set()
        for part in range(first // BIN, last // BIN + 1):
            for region in self.bins.get((chrom, part), ()):
                if region[0] <= last and region[1] >= first:
                    found.add(region)
        return found


def version_line(path):
    """What the version file beside a reference file says, on one line."""
    said = []
    with open(path) as handle:
        for raw in handle:
            cells = raw.rstrip("\n").split("\t")
            if len(cells) == 2 and cells[0].strip() and cells[1].strip():
                said.append("%s: %s" % (cells[0].strip(), cells[1].strip()))
    if not said:
        raise FactsError("%s says nothing" % path)
    return "; ".join(said)


class Facts:
    """What the step knows, and the cells of a row."""

    def __init__(self, rules, panel, excluded, lists, regions):
        self.rules, self.panel, self.excluded = rules, panel, excluded
        self.lists, self.regions = lists, regions
        self.yes, self.no = rules.value(RULE, "yes_word"), rules.value(RULE, "no_word")
        self.missing = rules.value("missing", "value")
        self.not_assessed = rules.values("missing", "prefix")[0]
        self.copy = rules.value(RULE, "duplicated_copy_template")
        self.no_table = "%s: %s" % (self.not_assessed, rules.value(RULE, "no_regions_table"))
        self.in_region = 0
        self.common, self.limit = rules.label(COMMON), rules.number(COMMON, "max_af_above")
        self.no_record = rules.value(RULE, "exact_no_record_word")
        self.exact = {}

    def exact_allele(self, row):
        """The cell of exact_allele_not_common of one row."""
        own = self.rules.number_of(row[MAX_AF])
        if row["Filter"] != self.common or own is None or own <= self.limit:
            return self.missing
        frequency = self.rules.number_of(row[EXACT_AF])
        if frequency is not None:
            cell = self.no if frequency > self.limit else self.yes
        elif row[STATUS].startswith(self.not_assessed):
            cell = row[STATUS]
        elif row[EXACT_AF].startswith(self.not_assessed):
            cell = row[EXACT_AF]
        else:
            cell = self.no_record
        self.exact[cell] = self.exact.get(cell, 0) + 1
        return cell

    def cells(self, row, where):
        """{column: cell} of the facts of one row."""
        gene = row["Gene"]
        label = panel_reader.resolve_panel_label(gene, self.panel, False)
        symbol = gene.strip().upper()
        cells = {
            PANEL: label or self.missing,
            ON_PANEL: self.yes if label else self.no,
            EXCLUDED: self.yes if symbol and any(symbol.startswith(prefix)
                                                 for prefix in self.excluded) else self.no,
            EXACT: self.exact_allele(row)}
        known = canonical(gene)
        for name, members in self.lists.items():
            cells[name] = self.yes if known and known in members else self.no
        if self.regions is None:
            cells[IN_REGION] = cells[REGION_COPY] = self.no_table
            return cells
        if not (row["Start"].isdigit() and row["End"].isdigit()):
            raise FactsError("%s: Start or End is not a whole number (%s, %s)"
                             % (where, row["Start"], row["End"]))
        first, last = sorted((int(row["Start"]), int(row["End"])))
        found = self.regions.at(row["Chr"], first, last)
        if not found:
            cells[IN_REGION], cells[REGION_COPY] = self.no, self.missing
            return cells
        best = max(found, key=lambda region: (region[2], -region[0], region[3], -region[4]))
        cells[IN_REGION] = self.yes
        cells[REGION_COPY] = self.copy.format(
            copies=len(found), identity=best[6], chrom=best[3], start=best[4], end=best[5])
        self.in_region += 1
        return cells


def plan(columns, table, header, lists, rules):
    """(the header to write, {added column: its fixed cell or None}).
    None stands for a column of the facts."""
    order = columns.order(table)
    mine = columns.written_by(STEP, table)
    if tuple(mine) != WRITES:
        raise FactsError("the column table gives the step %s the columns %s in %s; this "
                         "script writes %s" % (STEP, ", ".join(mine), table, ", ".join(WRITES)))
    facts = []
    for name in WRITES:
        facts.extend(lists if name == GENE_LISTS else [name])
    clash = [name for name in facts if name in header]
    if clash:
        raise FactsError("the %s table already has the column %s" % (table, ", ".join(clash)))
    step_of = {row["column"]: row["written_by"] for row in columns.rows}
    word = rules.values("missing", "prefix")[0]
    added, absent = {}, []
    for name in order:
        if "{" in name or name in header or step_of[name] == STEP:
            continue
        absent.append(name)
        added[name] = "%s: %s" % (word, rules.value(RULE, "step_did_not_run").format(
            step=step_of[name]))
    for name in facts:
        added[name] = None
    # The gene lists take the place the column table gives their group.
    at = order.index(GENE_LISTS)
    full = order[:at] + list(lists) + order[at + 1:]
    return new_header(header, absent + facts, full), added, absent


def write_table(path, out_path, table, columns, facts, lists, rules, said, counts=None):
    """One table, completed and with the facts; the number of rows, and the
    columns of steps that did not run."""
    head, header, handle = data_lines(path)
    with handle:
        missing = [name for name in READS if name not in header]
        if missing:
            raise FactsError("%s has no column %s" % (path, ", ".join(missing)))
        order, added, absent = plan(columns, table, header, lists, rules)
        place = {name: number for number, name in enumerate(header)}
        reads = [(name, place[name]) for name in READS]
        rows = 0
        with open(out_path, "w") as out:
            for line in head:
                out.write(line + "\n")
            out.write(HEAD + said + "\n")
            if absent:
                out.write(HEAD + "columns of steps that did not run, written as not assessed: "
                          + ", ".join(absent) + "\n")
            out.write("\t".join(order) + "\n")
            for number, raw in enumerate(handle, start=1):
                cells = raw.rstrip("\n").split("\t")
                if len(cells) != len(header):
                    raise FactsError("%s: row %d has %d cells, the header has %d"
                                     % (path, number, len(cells), len(header)))
                row = {name: cells[index] for name, index in reads}
                mine = facts.cells(row, "%s: row %d" % (path, number))
                values = dict(zip(header, cells))
                for name, fixed in added.items():
                    values[name] = mine[name] if fixed is None else fixed
                out.write("\t".join(values[name] for name in order) + "\n")
                rows += 1
                if counts is not None:
                    counts[row["Filter"]] = counts.get(row["Filter"], 0) + 1
    return rows, absent


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all-rows", required=True, help="the table of every row, of the filter")
    ap.add_argument("--clinical", required=True, help="the clinical table, of the last step")
    ap.add_argument("--panel-bed", required=True)
    ap.add_argument("--aliases")
    ap.add_argument("--excluded-loci")
    ap.add_argument("--gene-list", action="append", default=[], metavar="NAME=TABLE")
    ap.add_argument("--duplicated-regions", help="the table genomicSuperDups, as distributed")
    ap.add_argument("--duplicated-regions-schema", help="the schema file of that table")
    ap.add_argument("--duplicated-regions-version", help="the version file beside it")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--columns", required=True)
    ap.add_argument("--out-all", required=True)
    ap.add_argument("--out-clinical", required=True)
    ap.add_argument("--out-counts", required=True)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        columns = Columns(args.columns)
        panel = panel_reader.load_panel(args.panel_bed)
        panel_reader.ALIAS_TO_SYMBOL = panel_reader.load_aliases(args.aliases)
        excluded = panel_reader.load_excluded_loci(args.excluded_loci)
        lists = gene_lists(args.gene_list)
        regions, source = None, rules.value(RULE, "no_regions_table")
        if args.duplicated_regions:
            if not (args.duplicated_regions_schema and args.duplicated_regions_version):
                raise FactsError("--duplicated-regions needs its schema and its version file")
            regions = Regions(args.duplicated_regions, args.duplicated_regions_schema)
            source = "%d regions of %s (%s)" % (regions.read, Path(args.duplicated_regions).name,
                                                version_line(args.duplicated_regions_version))
        facts = Facts(rules, panel, excluded, lists, regions)
        said = ("small_variant_facts.py %s; facts added, no rule applied and no row removed; "
                "Filter is carried unchanged; gene lists: %s; duplicated regions: %s"
                % (__version__, ", ".join(lists) or "none", source))
        counts = {}
        rows_all, absent_all = write_table(args.all_rows, args.out_all, TABLES[0], columns,
                                           facts, lists, rules, said, counts)
        in_all = facts.in_region
        rows_clinical, absent_clinical = write_table(args.clinical, args.out_clinical, TABLES[1],
                                                     columns, facts, lists, rules, said)
        labels = [label for _, label in rules.labels()]
        unknown = sorted(set(counts) - set(labels))
        if unknown:
            raise FactsError("%s: Filter reads %s, which is no label of the rules"
                             % (args.all_rows, ", ".join(unknown)))
    except (AssetError, FilterError, FactsError, OSError, ValueError) as error:
        sys.stderr.write("small_variant_facts.py: %s\n" % error)
        return 1
    with open(args.out_counts, "w") as out:
        out.write("Filter\trows\n")
        for label in labels:
            out.write("%s\t%d\n" % (label, counts.get(label, 0)))
        out.write("%s\t%d\n" % (rules.value(RULE, "all_rows_word"), rows_all))
    sys.stderr.write("small_variant_facts.py: %d rows in the table of every row, %d of them in a "
                     "duplicated region; %d rows in the clinical table, %d in a duplicated "
                     "region; columns written as not assessed: %d and %d\n"
                     % (rows_all, in_all, rows_clinical, facts.in_region - in_all,
                        len(absent_all), len(absent_clinical)))
    sys.stderr.write("small_variant_facts.py: rows labelled %s by their own %s, by %s: %s\n"
                     % (facts.common, MAX_AF, EXACT,
                        ", ".join("%s %d" % pair for pair in sorted(facts.exact.items())) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
