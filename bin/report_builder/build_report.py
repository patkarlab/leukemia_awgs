#!/usr/bin/env python3
"""
build_report.py

Builds the report of one case: a folder that holds a page, the data of its
tables, the IGV pages of the case and one copy of the IGV viewer.

  <outdir>/index.html         the page: the tab bar and a frame per table
  <outdir>/assets/            the stylesheets and the two scripts of the page,
                              with the licences of the files of other projects
  <outdir>/data/manifest.js   what the report holds: tabs, tables, columns,
                              starting views, sources with their checksums
  <outdir>/data/<table>/      the rows of each table, by column
  <outdir>/igv/viewer/        the IGV viewer, once per case
  <outdir>/igv/<folder>/      the IGV pages, rewritten to load that copy

What the report shows is not written here. The tabs, the tables with their
row keys and starting views, the labelled columns and the wording come from
the asset tables (assets/report_*.tsv); the files come from the pipeline's
steps, each with the kind assets/report_inputs.tsv gives it:

  --inputs FILE     two columns, kind and path, one line per file

Rules the builder keeps:
  - every row and every column of a source file is in the report; a table
    is never shortened to its starting view;
  - a table whose kind has no file is in the report as "not run", with the
    reason; a tab is never left out;
  - two rows with the same key, a column the asset tables name that the
    source does not have, or a link to a page that was not given: the
    builder stops and says which.

Usage
-----
  build_report.py --case ID --panel PANEL --inputs inputs.tsv \\
      --assets assets/ --vendor assets/vendor/ --outdir report/ID
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import column_store  # noqa: E402
import igv_pages  # noqa: E402
import report_config  # noqa: E402
import table_view  # noqa: E402

__version__ = "0.1.1"

MANIFEST_CALL = "REPORT_DATA.manifest("
PART_COLUMN = "table_part"
LABEL_COLUMN = "source_label"
PAGE_INDEX_SUFFIX = ".pages.tsv"
INDEX_COLUMNS = ("file", "row", "page")
INCLUDE_WIDTH = 74


class BuildError(Exception):
    pass


def no_scheme(address):
    """An address as a record: without its scheme, so that no file the
    report writes holds an address a browser could load."""
    return re.sub(r"^https?://", "", address)


def read_inputs(path, cfg):
    """{kind: [paths]} of the inputs file."""
    out = {}
    with open(path, newline="") as fh:
        for number, row in enumerate(csv.reader(fh, delimiter="\t"), 1):
            if not row or row[0].startswith("#") or row == ["kind", "path"]:
                continue
            if len(row) != 2:
                raise BuildError(f"{path}, line {number}: kind and path, "
                                 f"not {len(row)} cells")
            kind, file = row[0].strip(), Path(row[1].strip())
            if kind not in cfg.inputs:
                raise BuildError(f"{path}, line {number}: no kind {kind} in "
                                 f"report_inputs.tsv")
            if not file.is_file():
                raise BuildError(f"{path}, line {number}: not a file: {file}")
            out.setdefault(kind, []).append(file)
    for files in out.values():
        files.sort(key=lambda p: p.name)
    return out


def texts(cfg):
    rows = report_config.read_asset(cfg.assets / "report_texts.tsv",
                                    ["text", "wording"])
    return {r["text"]: r["wording"] for r in rows}


def source_label(cfg, kind, case, name):
    found = cfg.kind_pattern(kind, case).match(name)
    if not found or not found.groups():
        return "not stated"
    return ".".join(g for g in found.groups() if g) or "not stated"


def width(label, cells):
    """A column width in px from its label and its cells."""
    step = max(1, len(cells) // 2000)
    lengths = sorted(len(c) for c in cells[::step]) or [0]
    typical = lengths[int(0.9 * (len(lengths) - 1))]
    chars = max(len(label), min(typical, 40))
    return max(84, min(360, round(chars * 8.4 + 50)))


def page_index(files):
    """{(source file, row): page name} from the index files among the page
    files. An index is a table with the columns file, row and page: the
    name of a source table, the number of a row of it (the first row after
    the header is 1) and the page that shows that row. The step that makes
    the pages writes it; the builder does not work out which page shows
    which row."""
    index = {}
    for file in files:
        if not file.name.endswith(PAGE_INDEX_SUFFIX):
            continue
        table = column_store.read_source(file)
        need = [c for c in INDEX_COLUMNS if c not in table.names]
        if need:
            raise BuildError(f"{file.name}: no column {', '.join(need)}")
        for r in range(table.rows):
            row = table.cell("row", r)
            if not row.isdigit() or int(row) < 1:
                raise BuildError(f"{file.name}, line {r + 1}: row {row!r} is not "
                                 f"the number of a row")
            where = (table.cell("file", r), int(row))
            if where in index:
                raise BuildError(f"{file.name}: two pages for row {row} of "
                                 f"{where[0]}")
            index[where] = table.cell("page", r)
    return index


def link_cells(origin, index, none):
    """The cells of a link column the builder fills: the page of each row
    by the index, or the wording for a row without a page."""
    return [index.get(where, none) for where in origin]


def source_table(spec, cfg, files, case):
    """The rows of a table of the report as its source files hold them:
    (the table, the record of each source, the source file and the number
    of each row in it, the columns that were added). `files` is a list of
    (kind, path) in the order of the table's kinds. The step that draws
    the pages of a table reads its rows through this function too, so that
    it sees the rows the report shows."""
    sources, parts, origin = [], [], []
    for kind, path in files:
        table = column_store.read_source(path)
        origin.extend((path.name, r + 1) for r in range(table.rows))
        sources.append({"kind": kind, "file": path.name, "rows": table.rows,
                        "columns": list(table.names),
                        "sha256": column_store.sha256_file(path)})
        parts.append(({PART_COLUMN: kind,
                       LABEL_COLUMN: source_label(cfg, kind, case, path.name)},
                      table))
    added = []
    if len(spec["kinds"]) == 1 and len(parts) == 1:
        table = parts[0][1]
    else:
        table = column_store.join_sources(parts)
        added = [PART_COLUMN, LABEL_COLUMN]
    return table, sources, origin, added


def build_table(spec, cfg, inputs, case, out, viewer, words, wording):
    """Writes one table and returns its entry of the manifest."""
    tid = spec["id"]
    entry = {"id": tid, "tab": spec["tab"], "title": spec["title"],
             "about": spec["about"], "kinds": spec["kinds"]}
    files = [(kind, path) for kind in spec["kinds"]
             for path in inputs.get(kind, [])]
    if not files:
        entry.update(status="not run",
                     reason=f"{wording['not_run']} ({', '.join(spec['kinds'])})")
        return entry
    table, sources, origin, added = source_table(spec, cfg, files, case)

    listed = cfg.columns[tid]
    links = {c["column"]: c["link"] for c in listed if c["link"]}
    pages, index = {}, {}
    if spec["pages"]:
        folder, kind = spec["pages"]
        given = inputs.get(kind, [])
        pages = igv_pages.copy_pages(
            [p for p in given if p.suffix == ".html"], out, folder, viewer)
        index = page_index(given)
        names = {path.name for _kind, path in files}
        strays = sorted({f"{file}, row {row}" for file, row in index
                         if file not in names or (file, row) not in set(origin)})
        if strays:
            raise BuildError(f"table {tid}: the index of its pages names "
                             f"{len(strays)} row(s) that are not in its sources "
                             f"(first: {strays[0]})")
    for name, link in links.items():
        if name in table.names:
            continue
        # A link column the source does not have: the builder fills it from
        # the index of the pages, row by row. A row without a page says so
        # in words; the cell is not left empty.
        table.add_column(name, link_cells(origin, index, wording["no_page"]))
        added.append(name)

    def need(names, what):
        missing = [n for n in names if n not in table.names]
        if missing:
            raise BuildError(f"table {tid}: {what} {', '.join(missing)} not in "
                             f"the source ({', '.join(s['file'] for s in sources)})")

    need(spec["key"], "key column")
    need(list(spec["default_filters"]), "column of the default filter")
    need([s["column"] for s in spec["default_sort"]], "column of the default sort")
    need([c["column"] for c in listed], "column of report_columns.tsv")
    for name, link in links.items():
        need([link["chromosome"]] + link["positions"], f"locus column of {name}")

    keys = {}
    for r in range(table.rows):
        key = "|".join(table.cell(c, r) for c in spec["key"])
        if key in keys:
            raise BuildError(f"table {tid}: rows {keys[key] + 1} and {r + 1} "
                             f"have the same key {key!r} "
                             f"({' | '.join(spec['key'])})")
        keys[key] = r

    for name, link in links.items():
        if not spec["pages"] or link["folder"] != spec["pages"][0]:
            raise BuildError(f"table {tid}: column {name} links to "
                             f"{link['folder']}, which is not the folder of "
                             f"the table's pages")
        absent = sorted({c for c in table.values[table.names.index(name)]
                         if c and c != wording["no_page"] and c not in pages})
        if absent:
            raise BuildError(f"table {tid}: column {name} names {len(absent)} "
                             f"page(s) that were not given to the report "
                             f"(first: {absent[0]})")
        link["none"] = wording["no_page"]

    files_of = column_store.write_columns(table, tid, out / "data")
    labels = {c["column"]: c["label"] for c in listed}
    start = {"filters": spec["default_filters"], "sort": spec["default_sort"]}
    needed = set(start["filters"]) | {s["column"] for s in start["sort"]}
    shown = table_view.evaluate({n: table.column(n) for n in needed},
                                start, words) if needed else list(range(table.rows))
    entry.update(
        status="built", rows=table.rows, columns=table.names, key=spec["key"],
        files=files_of, sources=sources, notes=table.notes, added=added,
        labels=labels,
        meanings={c["column"]: c["meaning"] for c in listed},
        links=links,
        widths={n: width(labels.get(n, n), table.column(n)) for n in table.names},
        default_filters=spec["default_filters"],
        default_sort=spec["default_sort"],
        default_columns=[c["column"] for c in listed if c["shown"]],
        final_columns=[c["column"] for c in listed if c["final"]],
        default_rows=len(shown),
        pages={"folder": spec["pages"][0], "count": len(pages),
               "names": sorted(pages),
               "addresses_dropped": sorted({no_scheme(a) for d in pages.values()
                                            for a in d})}
        if spec["pages"] else None)
    return entry


def build(args) -> int:
    from jinja2 import Environment, FileSystemLoader, StrictUndefined

    cfg = report_config.ReportConfig(args.assets)
    wording = texts(cfg)
    for name in ("final_statement", "no_page", "not_run"):
        if name not in wording:
            raise BuildError(f"report_texts.tsv: no text {name}")
    inputs = read_inputs(args.inputs, cfg)
    out = args.outdir
    if out.exists() and any(out.iterdir()):
        raise BuildError(f"{out} is not empty: a report is built into a "
                         f"folder of its own")
    out.mkdir(parents=True, exist_ok=True)
    words = cfg.words

    carried_rows = igv_pages.vendored(args.vendor)
    for name in ("igv.js", "bootstrap css"):
        if name not in carried_rows:
            raise BuildError(f"{igv_pages.VENDORED}: no row {name}")
    viewer = igv_pages.copy_viewer(args.vendor, out, carried_rows)
    tables = [build_table(spec, cfg, inputs, args.case, out, viewer, words,
                          wording) for spec in cfg.tables]

    for sub in ("css", "js"):
        (out / "assets" / sub).mkdir(parents=True, exist_ok=True)
    carried = {}
    for rel in ("css/report.css", "js/report_engine.js", "js/report_page.js"):
        shutil.copyfile(HERE / "assets" / rel, out / "assets" / rel)
        carried["assets/" + rel] = column_store.sha256_file(out / "assets" / rel)
    style = carried_rows["bootstrap css"]
    shutil.copyfile(args.vendor / style["file"],
                    out / "assets" / "css" / "bootstrap.min.css")
    carried["assets/css/bootstrap.min.css"] = style["sha256"]
    licence = carried_rows.get("bootstrap licence")
    if licence:
        shutil.copyfile(args.vendor / licence["file"],
                        out / "assets" / "css" / "bootstrap.LICENSE")
    viewer_rel = f"{igv_pages.VIEWER_FOLDER}/{Path(viewer['file']).name}"
    carried[viewer_rel] = viewer["sha256"]
    others = [{"name": r["name"], "version": r["version"], "licence": r["licence"],
               "source": no_scheme(r["source"]), "sha256": r["sha256"],
               "fetched": r["fetched"]}
              for r in carried_rows.values()]

    digest = hashlib.sha256()
    for table in tables:
        for source in table.get("sources", []):
            digest.update(f"{table['id']}\t{source['file']}\t{source['sha256']}\n".encode())
    for name in sorted(cfg.files):
        digest.update(column_store.sha256_file(cfg.files[name]).encode())
    for rel in sorted(carried):
        digest.update(carried[rel].encode())
    build_id = digest.hexdigest()[:12]

    tabs = [{"id": t["id"], "label": t["label"], "first": t["first"],
             "empty": t["empty"],
             "tables": [x["id"] for x in tables if x["tab"] == t["id"]]}
            for t in cfg.tabs]
    manifest = {
        "format": "case report, version 1", "builder": __version__,
        "case": args.case, "panel": args.panel, "build": build_id,
        "words": {w: 1 for w in [""] + words},
        "final_statement": wording["final_statement"],
        "viewer": {"file": viewer_rel, "version": viewer["version"],
                   "licence": viewer["licence"], "sha256": viewer["sha256"]},
        "carried": carried, "other_projects": others, "tabs": tabs,
        "tables": tables}
    (out / "data").mkdir(exist_ok=True)
    (out / "data" / "manifest.js").write_text(
        MANIFEST_CALL + json.dumps(manifest, ensure_ascii=True, indent=1) + ");\n")

    env = Environment(loader=FileSystemLoader(str(HERE / "templates")),
                      autoescape=True, undefined=StrictUndefined)
    by_id = {t["id"]: t for t in tables}
    page = env.get_template("index.html.j2").render(
        case=args.case, panel=args.panel, build=build_id,
        final_statement=wording["final_statement"],
        tabs=[dict(t, tables=[by_id[i] for i in t["tables"]]) for t in tabs])
    (out / "index.html").write_text(page)

    for table in tables:
        if table["status"] == "built":
            sys.stderr.write(
                f"build_report: table {table['id']}: {table['rows']} rows, "
                f"{len(table['columns'])} columns, {table['default_rows']} in "
                f"the starting view"
                + (f", {table['pages']['count']} page(s)" if table["pages"] else "")
                + "\n")
        else:
            sys.stderr.write(f"build_report: table {table['id']}: "
                             f"{table['status']}\n")
    sys.stderr.write(f"build_report: case {args.case}, build {build_id} -> {out}\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True)
    ap.add_argument("--panel", required=True)
    ap.add_argument("--inputs", required=True, type=Path)
    ap.add_argument("--assets", required=True, type=Path,
                    help="the folder of the asset tables report_*.tsv")
    ap.add_argument("--vendor", required=True, type=Path,
                    help="the folder of the files of other projects, with "
                         "its VENDORED.tsv")
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        return build(args)
    except (BuildError, column_store.StoreError, igv_pages.PagesError,
            report_config.ConfigError, table_view.ViewError) as exc:
        sys.stderr.write(f"build_report: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
