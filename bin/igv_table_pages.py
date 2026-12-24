#!/usr/bin/env python3
"""
igv_table_pages.py

Draws the IGV pages of the rows of one table of the case report, and writes
the index that says which page shows which row.

The table is one of assets/report_tables.tsv; its rows are read from the
source files the way the report builder reads them. Which rows get a page,
and in which order:

  1. the rows of the table's starting view, in its order;
  2. then the rows that a row of assets/report_page_rules.tsv names for the
     table (a condition, written as a starting view is), in the same order;
  3. until --max-rows rows are drawn.

No other row gets a page. The report says so in such a row and gives its
position as text.

A row is drawn where it lies: the chromosome column and the first position
column that holds a number, as the link column of the table names them
(assets/report_columns.tsv). A row without such a position gets no page.

One page per window, not one per row. Rows of one kind of file that lie on
one chromosome within twice --flanking of each other share a window, and a
window is one page that holds the reads once. A table whose rows crowd one
place (a hundred duplications of one exon) is then a page of a few megabytes
and not a hundred copies of the same reads.

Each kind of file is drawn on its own alignment (--alignment
KIND=BAM,FASTA): rows that are placed on one reference are not drawn on the
reads of another.

Output, under --out-dir:

  <sample>.<table>.<kind>.w<NN>.html   one page per window
  <sample>.<table>.pages.tsv           file, row, page: the source table of a
                                       row, its number in that table (the
                                       first row after the header is 1) and
                                       the page that shows it; written also
                                       when no page was drawn

The pages are made by igv-reports (create_report), which must be on the
path. The report builder rewrites them to load the report's own copy of the
viewer.

Usage
-----
  igv_table_pages.py --sample ID --table TABLE --assets DIR --out-dir DIR \\
      --source KIND=FILE [--source KIND=FILE ...] \\
      --alignment KIND=BAM,FASTA [--alignment KIND=BAM,FASTA ...] \\
      [--flanking 5000] [--max-rows 200] [--builder DIR]
"""

from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

__version__ = "0.2.0"

INDEX_COLUMNS = ("file", "row", "page")
PAGE_RULES = "report_page_rules.tsv"
PAGE_RULE_COLUMNS = ["table", "rows", "about"]


class PagesError(Exception):
    pass


def pairs(items, what):
    out = []
    for item in items:
        kind, equals, rest = item.partition("=")
        if not equals or not kind or not rest:
            raise PagesError(f"{what}: KIND=..., not {item!r}")
        out.append((kind, rest))
    return out


def locus(table, row, chromosome, positions, words):
    """(chromosome, position) of a row, or None: the chromosome cell and the
    first position column that holds a whole number."""
    chrom = table.cell(chromosome, row) if chromosome in table.names else ""
    if not chrom or chrom in words:
        return None
    for name in positions:
        cell = table.cell(name, row) if name in table.names else ""
        if cell.isdigit() and int(cell) > 0:
            return chrom, int(cell)
    return None


def page_rules(assets, report_config, cfg):
    """{table: [condition, ...]} of report_page_rules.tsv, each condition
    read the way a starting view is. A row for a table the report lacks,
    or for a table without pages, stops the step."""
    out = {}
    for number, row in enumerate(
            report_config.read_asset(Path(assets) / PAGE_RULES, PAGE_RULE_COLUMNS), 1):
        where = f"{PAGE_RULES}, row {number}"
        spec = next((t for t in cfg.tables if t["id"] == row["table"]), None)
        if spec is None:
            raise PagesError(f"{where}: no table {row['table']} in report_tables.tsv")
        if not spec["pages"]:
            raise PagesError(f"{where}: table {row['table']} has no pages")
        condition = report_config.parse_filter(row["rows"], f"{where}, rows")
        if not condition:
            raise PagesError(f"{where}: a condition, not {row['rows']!r}")
        out.setdefault(row["table"], []).append(condition)
    return out


def choose(table, spec, words, table_view, max_rows, also=()):
    """The rows that get a page, in their order: the starting view first,
    then the rows that meet one of the conditions `also`, up to max_rows.
    Returns (the rows chosen, the rows of the starting view, the rows a
    condition adds to them, how many rows the table has)."""
    view_columns = set(spec["default_filters"]) | {s["column"] for s in spec["default_sort"]}
    missing = sorted(n for n in view_columns if n not in table.names)
    if missing:
        raise PagesError(f"table {spec['id']}: column of the starting view not in "
                         f"the sources: {', '.join(missing)}")
    rule_columns = {name for condition in also for name in condition}
    missing = sorted(n for n in rule_columns if n not in table.names)
    if missing:
        raise PagesError(f"table {spec['id']}: column of a row of {PAGE_RULES} not "
                         f"in the sources: {', '.join(missing)}")
    columns = {n: table.column(n) for n in view_columns | rule_columns}
    if not view_columns:
        every = view = list(range(table.rows))
    else:
        view = list(table_view.evaluate(columns, {"filters": spec["default_filters"],
                                                  "sort": spec["default_sort"]}, words))
        every = list(table_view.evaluate(columns, {"filters": {},
                                                   "sort": spec["default_sort"]}, words)) \
            if spec["default_sort"] else list(range(table.rows))
    in_view = set(view)
    named = set()
    for condition in also:
        named |= set(table_view.evaluate(columns, {"filters": condition, "sort": []},
                                         words))
    added = named - in_view
    order = view + [r for r in every if r in added]
    return order[:max_rows] if max_rows else order, in_view, added, table.rows


def windows(placed, flanking):
    """[(kind, chromosome, first, last, [rows])] of rows placed as
    (row, kind, chromosome, position): rows of one kind and chromosome whose
    positions lie within twice the flank of the one before share a window."""
    out = []
    for row, kind, chrom, pos in sorted(placed, key=lambda p: (p[1], p[2], p[3], p[0])):
        last = out[-1] if out else None
        if last and last[0] == kind and last[1] == chrom and pos - last[3] <= 2 * flanking:
            last[3] = pos
            last[4].append(row)
        else:
            out.append([kind, chrom, pos, pos, [row]])
    return out


def draw(window, bam, fasta, out_html, flanking, title):
    """One page for one window, by igv-reports."""
    kind, chrom, first, last, rows = window
    work = Path(tempfile.mkdtemp(prefix="igv_table_pages_"))
    try:
        sites = work / "sites.tsv"
        with open(sites, "w", newline="") as fh:
            writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
            writer.writerow(["CHROM", "START", "END", "ROWS", "FIRST", "LAST"])
            writer.writerow([chrom, max(0, first - 1), last, len(rows), first, last])
        command = ["create_report", str(sites), "--sequence", "1", "--begin", "2",
                   "--end", "3", "--fasta", str(fasta), "--tracks", str(bam),
                   "--flanking", str(flanking), "--output", str(out_html),
                   "--title", title]
        done = subprocess.run(command, capture_output=True, text=True)
        if done.returncode != 0 or not Path(out_html).is_file():
            raise PagesError(f"create_report failed for {Path(out_html).name}:\n"
                             f"{' '.join(command)}\n{done.stdout[-2000:]}{done.stderr[-2000:]}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--table", required=True, help="a table of report_tables.tsv")
    ap.add_argument("--assets", required=True, type=Path)
    ap.add_argument("--source", action="append", default=[], metavar="KIND=FILE")
    ap.add_argument("--alignment", action="append", default=[], metavar="KIND=BAM,FASTA")
    ap.add_argument("--flanking", type=int, default=5000)
    ap.add_argument("--max-rows", type=int, default=200,
                    help="rows drawn at most; 0: no limit")
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--builder", type=Path,
                    default=Path(__file__).resolve().parent / "report_builder",
                    help="the folder of the report builder")
    ap.add_argument("--dry-run", action="store_true",
                    help="choose rows and windows and write the index; draw no page")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(args.builder))
    import build_report      # noqa: E402
    import column_store      # noqa: E402
    import report_config     # noqa: E402
    import table_view        # noqa: E402

    try:
        cfg = report_config.ReportConfig(args.assets)
        spec = next((t for t in cfg.tables if t["id"] == args.table), None)
        if spec is None:
            raise PagesError(f"no table {args.table} in report_tables.tsv")
        if not spec["pages"]:
            raise PagesError(f"table {args.table} has no pages (igv_pages is none)")
        links = [c for c in cfg.columns[args.table]
                 if c["link"] and c["link"]["folder"] == spec["pages"][0]]
        if len(links) != 1:
            raise PagesError(f"table {args.table}: {len(links)} link columns for "
                             f"{spec['pages'][0]}; this step draws the pages of a "
                             f"table with one")
        link = links[0]["link"]
        also = page_rules(args.assets, report_config, cfg).get(args.table, [])

        given = {}
        for kind, file in pairs(args.source, "--source"):
            if kind not in spec["kinds"]:
                raise PagesError(f"--source: {kind} is not a kind of table {args.table} "
                                 f"({', '.join(spec['kinds'])})")
            if not Path(file).is_file():
                raise PagesError(f"--source: not a file: {file}")
            given.setdefault(kind, []).append(Path(file))
        alignments = {}
        for kind, rest in pairs(args.alignment, "--alignment"):
            bam, comma, fasta = rest.partition(",")
            if not comma or not Path(bam).is_file() or not Path(fasta).is_file():
                raise PagesError(f"--alignment {kind}: BAM,FASTA, both files: {rest!r}")
            alignments[kind] = (Path(bam), Path(fasta))
        for kind in given:
            if kind not in alignments:
                raise PagesError(f"no --alignment for the kind {kind}")
        files = [(kind, path) for kind in spec["kinds"]
                 for path in sorted(given.get(kind, []), key=lambda p: p.name)]

        args.out_dir.mkdir(parents=True, exist_ok=True)
        index_path = args.out_dir / f"{args.sample}.{args.table}.pages.tsv"
        index, drawn, total = [], [], 0
        counts = {"rows": 0, "view": 0, "added": 0, "chosen": 0, "view_chosen": 0,
                  "placed": 0}
        if files:
            table, sources, origin, _added = build_report.source_table(
                spec, cfg, files, args.sample)
            words = set(cfg.words) | {""}
            order, in_view, added, counts["rows"] = choose(
                table, spec, cfg.words, table_view, args.max_rows, also)
            counts.update(view=len(in_view), added=len(added), chosen=len(order),
                          view_chosen=sum(r in in_view for r in order))
            kind_of = [source["kind"] for source in sources
                       for _ in range(source["rows"])]
            placed = []
            for row in order:
                where = locus(table, row, link["chromosome"], link["positions"], words)
                if where:
                    placed.append((row, kind_of[row], where[0], where[1]))
            counts["placed"] = len(placed)
            if placed and not args.dry_run and not shutil.which("create_report"):
                raise PagesError("create_report is not on the path (igv-reports)")
            number = {}
            for window in windows(placed, args.flanking):
                kind, chrom, first, last, rows = window
                number[kind] = number.get(kind, 0) + 1
                name = f"{args.sample}.{args.table}.{kind}.w{number[kind]:02d}.html"
                if not args.dry_run:
                    bam, fasta = alignments[kind]
                    draw(window, bam, fasta, args.out_dir / name, args.flanking,
                         f"{args.sample} {args.table} {chrom}:{first}-{last} "
                         f"({len(rows)} row{'' if len(rows) == 1 else 's'})")
                    total += (args.out_dir / name).stat().st_size
                drawn.append((name, kind, chrom, first, last, len(rows)))
                index.extend((origin[row][0], origin[row][1], name) for row in rows)
        with open(index_path, "w", newline="") as fh:
            writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
            writer.writerow(INDEX_COLUMNS)
            writer.writerows(sorted(index))
    except (PagesError, build_report.BuildError, column_store.StoreError,
            report_config.ConfigError, table_view.ViewError) as exc:
        sys.stderr.write(f"igv_table_pages: {exc}\n")
        return 1

    sys.stderr.write(
        f"igv_table_pages: {args.sample}, table {args.table}: {counts['rows']} row(s), "
        f"{counts['view']} in the starting view, {counts['added']} more by "
        f"{len(also)} row(s) of {PAGE_RULES}; {counts['chosen']} chosen "
        f"({counts['view_chosen']} of the starting view; limit "
        f"{args.max_rows or 'none'}), {counts['placed']} with a position; "
        f"{len(drawn)} page(s), {total} bytes\n")
    for name, kind, chrom, first, last, rows in drawn:
        sys.stderr.write(f"igv_table_pages:   {name}\t{kind}\t{chrom}:{first}-{last}\t"
                         f"{rows} row(s)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
