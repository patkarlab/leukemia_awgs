#!/usr/bin/env python3
"""
check_report.py

Checks a built case report against the files it was built from and against
the asset tables. A report that fails any check is not published: the step
that builds it runs this check on the folder after moving it, and exits
non-zero.

What is checked, without a browser:

  the tables     every table of assets/report_tables.tsv is in the report,
                 built or "not run" with its reason; for a built table the
                 rows in the page are the rows of the source files, cell
                 for cell and in their order; every column of every source
                 is a column of the page (so it is in the chooser); the
                 row keys are there and no two rows share one, so every
                 row can be included; the starting view (filter, sort,
                 columns) is the one the asset tables state, and it shows
                 the rows those rules give
  rows by row    a table shown as a browser is held by row as well, in
                 pieces the page loads when a row is opened: the pieces
                 hold every column that follows no choice, and their cells
                 are the cells held by column; a column held by row only is
                 read from the pieces and held to the source like the others
  made tables    a table made from another table of the report is worked
                 out again from the cells of that table as the page holds
                 them, and is the same cell for cell; every row of that
                 table is in exactly one row of it
  the forms      the figures, the wording, the cells and the controls of
                 every table are what the asset tables and the tables of the
                 report give, worked out again; the header line, the cards,
                 the keys and the folded line are on the page
  choices        a table on which the reader chooses a row starts on the row
                 the pipeline's file names, worked out again from that file;
                 a table that follows it holds the column that says which
                 choice a row belongs to, and names no choice the first
                 table does not hold
  pictures       the pictures of the rows of a table are the files given,
                 byte for byte, and each belongs to a row
  columns that follow a choice
                 the columns of a table that follow the row chosen in
                 another table are worked out again, for every row that can
                 be chosen, from the files of that row and the rules files
                 of the pipeline, and are the cells the report holds for
                 that row; the table as it stands holds those of the row
                 the pipeline selected, which the check of the rows holds
                 to the source cell for cell
  drawings       what the page draws from (data/drawing/) is made again from the
                 sources and is the same, byte for byte
  the tabs       every tab of assets/report_tabs.tsv is in the page, in its
                 order
  the pages      every page given is in the report (the IGV pages of the
                 rows of a table, the page a tool wrote for the sample); every
                 link of a table names a page that is there; a page with the
                 viewer loads it
                 from the report's own copy and tells it to ask no host for
                 a list of genomes; the header of the reads a page packs
                 holds no program line and no comment line; no text a page
                 holds (the page, its sessions, the parts it packs that are
                 text, the headers of its reads) holds a path that begins
                 with a folder at the top of the machine the check runs on
  no network     no file the report wrote holds an internet address; every
                 script, stylesheet and link of the page and of the IGV
                 pages is a path inside the report folder that exists
  carried files  the scripts, the stylesheets and the viewer in the report
                 have the checksums the manifest records, and those are the
                 checksums of the repository's files
  pages of tools the pages another tool wrote for the sample, which a tab
                 shows whole: each is in the folder the asset table names,
                 byte for byte the file the report was handed, holds no
                 path of this machine, and links nothing outside the report

The check reads the report through the same data files the page loads; it
does not read anything the builder kept in memory. Run on a folder other
than the one the report was built in, it also shows that the report can be
moved.

Usage
-----
  check_report.py --report DIR --inputs inputs.tsv --assets assets/ \\
      --vendor assets/vendor/ [--case ID] [--rule-file NAME=PATH ...]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_report  # noqa: E402
import column_store  # noqa: E402
import event_table  # noqa: E402
import facts_beside  # noqa: E402
import partly_covered  # noqa: E402
import final_report  # noqa: E402
import gene_findings  # noqa: E402
import igv_pages  # noqa: E402
import input_notes  # noqa: E402
import charts  # noqa: E402
import drawings  # noqa: E402
import overview  # noqa: E402
import report_config  # noqa: E402
import risk_group  # noqa: E402
import service_blocks  # noqa: E402
import service_tablets  # noqa: E402
import tab_parts  # noqa: E402
import table_view  # noqa: E402
import tool_pictures  # noqa: E402
import tool_tables  # noqa: E402

# igv_page_parts.py is a script of bin/, the folder above the builder's. The
# gate of reports (bin/check_report_interactive.py) has that folder on its
# path; run on its own, this script finds it one folder up. Where it is not
# found the check of the pages says so and fails.
sys.path.append(str(HERE.parent))
try:
    import igv_page_parts  # noqa: E402
except ImportError:
    igv_page_parts = None

__version__ = "0.6.0"

ADDRESS = re.compile(r"https?://|ftp://")
CSS_ADDRESS = re.compile(r"url\(\s*[\"']?\s*//")
REFERENCE = re.compile(r"""<(?:script|link|a|img|iframe)\b[^>]*?\b(?:src|href)\s*=\s*["']([^"']*)["']""",
                       re.I)
OTHER_PROJECTS = ("assets/css/bootstrap.min.css", "assets/css/bootstrap.LICENSE",
                  "igv/viewer/")
TEXT_SUFFIXES = (".html", ".js", ".css", ".json", ".tsv", ".txt")


class Problems(list):
    def add(self, where, what):
        self.append(f"{where}: {what}")


def own_files(report):
    """The files of the report that the builder wrote, not those of other
    projects it carries."""
    for path in sorted(Path(report).rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(report).as_posix()
        if any(rel == other or rel.startswith(other) for other in OTHER_PROJECTS):
            continue
        yield rel, path


def columns_made(entry):
    """The columns of a table that was made, without those that are added to a table
    after it is there: that of partly_covered.py, which check_partly holds, and that of
    risk_group.py, which check_risk holds."""
    return [n for n in entry["columns"] if n not in (partly_covered.COLUMN, risk_group.COLUMN)]


def check_partly(manifest, cfg, held, rule_files, problems):
    """The genes that cannot be read as a whole are those of the table of the panel, and
    every row that names one, and no other row, carries its words."""
    try:
        listed = build_report.partly_of(rule_files, build_report.panel_groups(cfg, rule_files))
    except build_report.BuildError as exc:
        problems.add("partly covered genes", str(exc))
        return
    if manifest.get("partly_covered") != listed:
        problems.add("partly covered genes", "they are not those of the table of the panel")
    for tid, table in held.items():
        rule = cfg.form_of(tid)["partly_covered"]
        if (partly_covered.COLUMN in table["names"]) != bool(rule):
            problems.add(tid, f"the column {partly_covered.COLUMN} stands where report_forms.tsv has the rule, and nowhere else")
        elif rule:
            names = [c for c, _alone in rule]
            try:
                want = partly_covered.cells(tid, rule, column_store.table_of(names, {n: table["column"](n) for n in names}, table["rows"]), listed, cfg.words)
            except (partly_covered.PartlyCoveredError, KeyError) as exc:
                problems.add(tid, f"column {partly_covered.COLUMN}: {exc}")
                continue
            if table["column"](partly_covered.COLUMN) != want:
                problems.add(tid, f"column {partly_covered.COLUMN}: the words are not those the table of the panel gives for its rows")


def check_risk(manifest, cfg, held, risk, inputs, wording, problems):
    """The card of the risk group, made again from the tables of the page, is the same, and
    the words beside the tier of a pair are those of the dictionary."""
    entries, tables = {t["id"]: t for t in manifest.get("tables", [])}, risk[2]
    try:
        want = build_report.risk_card(cfg, risk, held, entries, inputs, manifest.get("gene_findings"), wording)
    except (build_report.BuildError, KeyError, ValueError) as exc:
        problems.add("risk group", f"cannot be worked out again: {exc}")
        return
    if manifest.get("risk") != json.loads(json.dumps(want)):
        problems.add("risk group", "the card is not what the tables of the page and of the panel give")
    for tid, table in held.items():
        rule = cfg.form_of(tid)["risk_words"]
        if (risk_group.COLUMN in table["names"]) != bool(rule and tables):
            problems.add(tid, f"the column {risk_group.COLUMN} stands where the panel has rules for the disease group of the sample, and nowhere else")
        elif rule and tables and table["column"](risk_group.COLUMN) != risk_group.cells(
                tables, rule, column_store.table_of(list(rule), {n: table["column"](n) for n in rule}, table["rows"])):
            problems.add(tid, f"column {risk_group.COLUMN}: the words are not those of the dictionary")


def check_facts(cfg, held, inputs, problems):
    """The columns of facts_from, read again from the files of their kind, are the same."""
    for tid, table in held.items():
        for rule in cfg.form_of(tid)["facts_from"]:
            try:
                want = facts_beside.cells(tid, rule, column_store.table_of(rule["key"], {n: table["column"](n) for n in rule["key"]}, table["rows"]), inputs)
            except (facts_beside.FactsError, KeyError) as exc:
                problems.add(tid, f"the facts beside its rows: {exc}")
                continue
            for name, cells in want.items():
                if name not in table["names"] or table["column"](name) != cells:
                    problems.add(tid, f"column {name}: the cells are not those of the files of {rule['kind']}")
    for tid, table in held.items():
        rule = cfg.form_of(tid)["added_line"]
        if rule:
            names = [n for n in (rule["where"], rule["unless"]) if n in table["names"]]
            want = facts_beside.line_cells(rule, column_store.table_of(names, {n: table["column"](n) for n in names}, table["rows"])) if names \
                else [facts_beside.NONE] * table["rows"]
            if rule["column"] not in table["names"] or table["column"](rule["column"]) != want:
                problems.add(tid, f"column {rule['column']}: the words do not stand in the rows the rule names")


def check_made(tid, cfg, entry, store, held, words, wording, problems, rule_files=None):
    """A table made from another: worked out again from the cells of that
    table as the page holds them, it is the same cell for cell, and every
    row of that table is in exactly one of its rows."""
    form = cfg.forms[tid]
    source = form["made_from"]
    if entry.get("made_from") != source:
        problems.add(tid, f"the asset tables make it from {source}, the report "
                          f"from {entry.get('made_from')}")
    if source not in held:
        problems.add(tid, f"it is made from table {source}, which the report "
                          f"does not hold")
        return
    try:
        names, cells = build_report.derive_table(tid, cfg, held[source], words, wording, rule_files)
    except build_report.BuildError as exc:
        problems.add(tid, f"it cannot be worked out again from table {source}: {exc}")
        return
    if names != columns_made(entry):
        problems.add(tid, "its columns are not the columns the asset tables make")
    for name in names:
        if name in store and store[name] != cells[name]:
            problems.add(tid, f"column {name}: the cells of the page are not the "
                              f"cells worked out from table {source}")
    holds = [name for name, how in form["specs"]
             if event_table.parse_how(how)[0] == "rows"]
    if holds and holds[0] in store:
        try:
            seen = sorted(int(x) for cell in store[holds[0]] for x in cell.split(","))
        except ValueError:
            seen = None
        if seen != list(range(held[source]["rows"])):
            problems.add(tid, f"its rows do not hold every row of table {source} "
                              f"exactly once (column {holds[0]})")


def check_index(report, tid, cfg, entry, store, entries, held, wording, problems):
    """A table that lists the pages of other tables: worked out again it is
    the same, and every page it names lies in the report."""
    try:
        names, cells = build_report.index_rows(tid, cfg, entries, held, wording)
    except (build_report.BuildError, KeyError) as exc:
        problems.add(tid, f"it cannot be worked out again: {exc}")
        return
    if names != columns_made(entry) or any(store.get(n) != cells[n] for n in names):
        problems.add(tid, "its rows are not the pages the tables of the report open")
    for page in store.get("page", []):
        if not (Path(report) / build_report.INDEX_FOLDER / page).is_file():
            problems.add(tid, f"the page {page} is not in the report")


def check_changes(tid, cfg, form, entry, store, inputs, held, problems, groups, wording, rule_files):
    """The table of the changes of copy number: made again from the records of
    the hypotheses and the table of segments of the page it is the same."""
    try:
        names, cells = build_report.changes_table(cfg, form, inputs, held, groups, wording, None, rule_files)
    except build_report.BuildError as exc:
        problems.add(tid, f"it cannot be worked out again: {exc}")
        return
    if names != columns_made(entry) or any(store.get(n) != cells[n] for n in names):
        problems.add(tid, "its rows are not the changes the records of the hypotheses and the "
                          "table of segments give")


def check_panel(tid, cfg, entry, store, inputs, problems):
    """The table of the marrow panel, made again from the file of figures of the tool; and
    its shares and its number of reads, looked up in that file by themselves."""
    try:
        names, cells = build_report.marrow_table(cfg, inputs)
    except build_report.BuildError as exc:
        problems.add(tid, f"it cannot be worked out again: {exc}")
        return
    if names != columns_made(entry) or any(store.get(n) != cells[n] for n in names):
        problems.add(tid, "its rows are not the lines the file of figures of the tool gives")
    panel = (json.loads(inputs[entry["panel_of"]][0].read_text()).get("marrowPanel") or {})
    parts = list((panel.get("lines") or {}).values()) + [v for v in panel.values() if isinstance(v, dict) and "share" in v]
    known = {tuple(str(p.get(k) if p.get(k) is not None else "") for k in ("share_pct_rounded", "lower_95_rounded", "upper_95_rounded")) for p in parts}
    for r in range(entry["rows"]):
        three = tuple(store[k][r] for k in tool_tables.SHARES)
        if any(three) and three not in known:
            problems.add(tid, f"row {r + 1}: its share and interval are no line of the file of the tool")


def check_shown(tid, tables, store, rows, problems):
    """No row of the page holds a name that is not shown (report_tool_rows.tsv)."""
    names = tool_tables.hidden(tables)
    for name, cells in store.items():
        if name in ("marker", (tables or {"rows": {}})["rows"].get(tid, {}).get("column")) and names & set(cells):
            problems.add(tid, f"column {name} holds a name that the report does not show")


def check_drivers(tid, cfg, form, entry, store, held, problems, groups, rule_files):
    """The table of the drivers, made again from the segments of the page, the
    groups of the asset tables and the regions of the panel, is the same."""
    try:
        names, cells = build_report.drivers_table(cfg, form, held, groups, rule_files)
    except (build_report.BuildError, KeyError, ValueError) as exc:
        problems.add(tid, f"it cannot be worked out again: {exc}")
        return
    if names != columns_made(entry) or any(store.get(n) != cells[n] for n in names):
        problems.add(tid, "its rows are not the genes the segments and report_gene_groups.tsv give")


def check_findings(manifest, cfg, held, rule_files, problems, wording):
    """What the tab of the genes sorts: made again from the tables of the page it is
    the same, no row of a starting view is missing or stands twice, and the column of
    the groups is that of the rows."""
    entries = {t["id"]: t for t in manifest.get("tables", [])}
    try:
        groups = build_report.panel_groups(cfg, rule_files)
        want = build_report.findings_of(cfg, groups, rule_files, held, entries)
    except (build_report.BuildError, KeyError, ValueError) as exc:
        problems.add("gene findings", f"cannot be worked out again: {exc}")
        return
    got = manifest.get("gene_findings")
    if got != json.loads(json.dumps(want)):
        problems.add("gene findings", "they are not the rows of the starting views the asset tables name")
    if want is not None:
        for row in gene_findings.read(cfg):
            entry = entries.get(row["table"]) or {}
            if entry.get("status") != "built":
                continue
            named = [(r["key"], r["of"]) for r in got["rows"] if r["table"] == row["table"]]
            listed = sorted({key for key, _of in named})        # a row whose cells follow the choice stands once for each
            left = sum(x["n"] for x in got["left_out"] if x["table"] == row["table"])
            if len(set(named)) != len(named) or len(listed) + left != entry["default_rows"]:
                problems.add("gene findings", f"{row['table']}: {len(listed)} rows and {left} left out by name, "
                                              f"{entry['default_rows']} in its starting view")
    for tid, table in held.items():
        form, added = cfg.form_of(tid), entries[tid].get("added") or []
        rule = form["entries_by"]
        if rule and gene_findings.ENTRIES_COLUMN in added \
                and table["column"](gene_findings.ENTRIES_COLUMN) != gene_findings.entry_cells(
                    groups, build_report.panel_regions(rule_files), rule,
                    column_store.table_of(table["names"], {n: table["column"](n) for n in table["names"]}, table["rows"]), cfg.words):
            problems.add(tid, "the entries of its rows are not those of panel_virtual_panels.tsv")
        rule = form["other_transcript"]
        if rule:
            made = build_report.transcript_cells(tid, rule, column_store.table_of(
                table["names"], {n: table["column"](n) for n in table["names"]}, table["rows"]), wording)
            if any(table["column"](n) != cells for n, cells in made.items()):
                problems.add(tid, "the transcripts named beside consequence and description are not those of its cells")


def check_bar(manifest, cfg, held, problems, inputs, rule_files, wording):
    """The filters above the tables are those of report_filter_bar.tsv; what the outside
    services say of every row, worked out again from their answers, is what stands there."""
    entries = {t["id"]: t for t in manifest.get("tables", [])}
    try:
        if manifest.get("filter_bar") != json.loads(json.dumps(build_report.bar_of(cfg, build_report.panel_groups(cfg, rule_files), entries))):
            problems.add("filters of two tabs", "they are not those of report_filter_bar.tsv")
        tablets, run_state = build_report.tablets_of(cfg), build_report.read_run_state(manifest.get("run_state") or None)
        if manifest.get("tablets") != (None if tablets is None else json.loads(json.dumps(service_tablets.manifest_entry(tablets)))):
            problems.add("tablets of the services", "they are not those of report_tablets.tsv and report_tablet_rules.tsv")
        for tid, table in held.items():
            added = entries[tid].get("added") or []
            if tablets is None or not cfg.form_of(tid)["tablets"] or service_tablets.ADDED[0] not in added:
                continue
            names = [n for n in table["names"] if n not in service_tablets.ADDED]
            again = build_report.tablet_cells(tid, cfg, column_store.table_of(names, {n: table["column"](n) for n in names}, table["rows"]),
                                              inputs, tablets, wording, run_state)
            for name, cells in again.items():
                wrong = sum(a != b for a, b in zip(cells, table["column"](name)))
                if wrong:
                    problems.add(tid, f"{wrong} cells of {name} are not what the answers of the services give")
    except build_report.BuildError as exc:
        problems.add("filters of two tabs", f"they cannot be worked out again: {exc}")


def check_group(manifest, cfg, inputs, rule_files, problems):
    """The virtual panel the report opens on is the one the sample sheet names, and the page says it."""
    try:
        groups = build_report.panel_groups(cfg, rule_files)
        if manifest.get("disease_group") != build_report.group_of(inputs, groups, manifest.get("filter_bar"), manifest.get("labels") or {}):
            problems.add("disease group", "it is not the one the row of the sample sheet names")
    except build_report.BuildError as exc:
        problems.add("disease group", f"it cannot be read again: {exc}")


def check_drugs(manifest, cfg, held, problems):
    """The groups of drugs are those of the asset table, and every entry has one of them."""
    try:
        want = build_report.drug_groups_of(cfg, held)
    except build_report.BuildError as exc:
        problems.add("groups of drugs", str(exc))
        return
    if manifest.get("drug_groups") != want:
        problems.add("groups of drugs", "they are not those of report_drug_groups.tsv")


def check_overview(manifest, cfg, assets, held, words, problems, inputs, rule_files, of_group=None):
    """The blocks of figures, worked out again from the tables as the page holds
    them, are the same; so are the parts of the tabs and the cards of the case."""
    try:
        blocks = overview.read(Path(assets), cfg)
        want = None if blocks is None else json.loads(json.dumps(overview.build(
            blocks, cfg, held, {t["id"]: t for t in manifest.get("tables", [])},
            manifest.get("stated") or {}, build_report.report_values(manifest), words)))
        parts = tab_parts.read(cfg, blocks)
        cards = tab_parts.read_cards(cfg)
        tab_parts.check_cards(cards, {t["id"]: t for t in manifest.get("tables", [])})
        final = overview.read_final(Path(assets), cfg)
        notes = build_report.notes_of(cfg, inputs, of_group)
        want_final = None if final is None else json.loads(json.dumps(overview.build_final(
            final, held, {t["id"]: t for t in manifest.get("tables", [])}, manifest.get("stated") or {},
            build_report.report_values(manifest), input_notes.on_sheet(cfg.sheet, notes), build_report.final_copies(cfg, inputs, rule_files),
            (manifest.get("labels") or {}).get("final_filter_off", ""), build_report.final_sizes(cfg))))
    except (overview.OverviewError, tab_parts.PartError, build_report.BuildError, KeyError) as exc:
        problems.add("blocks of a tab", f"they cannot be worked out again: {exc}")
        return
    if [[t["id"], [[p["id"], p["title"], p["items"]] for p in t.get("parts", [])]] for t in manifest.get("tabs", [])] \
            != [[t["id"], [[p["id"], p["title"], [list(i) for i in p["items"]]] for p in parts if p["tab"] == t["id"]]]
                for t in cfg.tabs]:
        problems.add("parts of a tab", "what stands in them is not what the asset table says")
    if [t.get("input_notes") or [] for t in manifest.get("tables", [])] \
            != [notes["table"].get(t["id"], []) if t["status"] == "built" else [] for t in manifest.get("tables", [])] \
            or [p.get("input_notes") or [] for v in manifest.get("page_views", []) for p in v["pages"]] \
            != [notes["page"].get(p["id"], []) if p["status"] == "built" else [] for v in manifest.get("page_views", []) for p in v["pages"]]:
        problems.add("what a tool was given", "it does not stand beside every result as the asset table says")
    if manifest.get("case_cards") != json.loads(json.dumps(cards)):
        problems.add("cards of the case", "they are not those of the asset table")
    if manifest.get("tab_blocks") != want:
        problems.add("blocks of a tab", "they do not state what the tables of the report hold")
    if manifest.get("final") != want_final:
        problems.add("final report", "what every final report states is not what the tables of the report hold")


def check_charts(manifest, cfg, held, problems):
    """The charts: worked out again from the asset table and the tables as the
    page holds them, the columns they draw and the values they mark are the
    same."""
    try:
        want = json.loads(json.dumps(charts.build(
            cfg.charts, held, {t["id"]: t for t in manifest.get("tables", [])},
            manifest.get("stated") or {}, build_report.report_values(manifest))))
    except (charts.ChartError, overview.OverviewError, KeyError) as exc:
        problems.add("charts", f"they cannot be worked out again: {exc}")
        return
    if manifest.get("charts") != want:
        problems.add("charts", "what they draw is not what the asset table and the tables of the report give")


class StoreTable:
    """A table of the page as the builder's functions read a table: its
    names and the cells of a column."""

    def __init__(self, store, rows=None):
        self.names = list(store)
        self.column = store.__getitem__
        self.rows = rows


def with_pieces(report, tid, cfg, entry, store, problems):
    """The cells of a table as the page holds them, where the page holds
    the rows by row as well (a table shown as a browser): `store` with the
    columns that are held by row only, in the order of the manifest. The
    pieces are read back on the way: each holds its rows of every column
    that follows no choice, and the cells of a column that is also held by
    column are the same in both."""
    form = cfg.form_of(tid)
    pieces = entry.get("pieces")
    if form["shape"] != "browser":
        if pieces or entry.get("rows_only"):
            problems.add(tid, "it is not shown as a browser, and the report holds "
                              "its rows by row")
        return store
    by_row = form["browser"]["rows_only"]
    if entry.get("rows_only") != by_row:
        problems.add(tid, "the columns it holds by row only are not those the "
                          "asset table names (rows_only)")
    following = set((entry.get("following") or {}).get("columns") or [])
    wanted = [n for n in entry["columns"] if n not in following]
    rows, size = entry["rows"], column_store.PIECE_ROWS
    if not pieces or pieces.get("columns") != wanted or pieces.get("size") != size \
            or len(pieces.get("files") or []) != -(-rows // size):
        problems.add(tid, f"its rows are not held by row as a browser reads them: "
                          f"every column that follows no choice, {size} rows to "
                          f"a piece")
        return store
    held = {name: [] for name in by_row if name in wanted}
    differ = {}
    for number, rel in enumerate(pieces["files"]):
        try:
            found, at, cells = column_store.read_piece(Path(report) / "data" / rel)
        except (column_store.StoreError, OSError) as exc:
            problems.add(tid, f"a piece of its rows cannot be read: {exc}")
            return store
        first = number * size
        if found != tid or at != number or len(cells) != min(size, rows - first) \
                or any(len(row) != len(wanted) for row in cells):
            problems.add(tid, f"{rel} is not piece {number} of its rows")
            return store
        for i, name in enumerate(wanted):
            column = [row[i] for row in cells]
            if name in held:
                held[name].extend(column)
            elif store.get(name, [])[first:first + len(cells)] != column:
                differ[name] = differ.get(name, 0) + 1
    for name, n in sorted(differ.items()):
        problems.add(tid, f"column {name}: the cells its rows hold by row are not "
                          f"the cells held by column ({n} piece(s))")
    return {name: held[name] if name in held else store[name]
            for name in entry["columns"] if name in held or name in store}


def check_blocks(report, tid, cfg, entry, store, inputs, problems):
    """What the outside services said of the rows of a table is what the
    answers file of the case and the two asset tables state, block for
    block and row for row; a report that was handed no answers file says
    so in every block."""
    held = entry.get("blocks")
    if not held:
        problems.add(tid, "the asset tables give it blocks, the report none")
        return
    try:
        want = build_report.row_blocks(
            tid, cfg, StoreTable(store), inputs,
            build_report.general_labels(build_report.texts(cfg)), held.get("reason"))
    except (build_report.BuildError, service_blocks.BlockError, KeyError) as exc:
        problems.add(tid, f"its blocks cannot be worked out again: {exc}")
        return
    cells = want.pop("cells")
    if {k: v for k, v in held.items() if k != "files"} != want:
        problems.add(tid, "its blocks are not of the services, the key and the "
                          "answers file the asset tables and the files given state")
        return
    try:
        there = column_store.read_columns(Path(report) / "data", held["id"],
                                          held["files"], entry["rows"])
    except (column_store.StoreError, KeyError, OSError, ValueError) as exc:
        problems.add(tid, f"its blocks cannot be read back: {exc}")
        return
    for service in want["services"]:
        differ = sum(1 for a, b in zip(there.get(service, []), cells[service]) if a != b)
        if differ or len(there.get(service, [])) != len(cells[service]):
            problems.add(tid, f"the blocks of {service} differ from what the "
                              f"answers file states in {differ} row(s)")


def check_links(report, tid, cfg, entry, store, stores, inputs, case, problems):
    """The choice, the table a table follows, the pictures of its rows and
    what the outside services said of them are what the asset tables and
    the files given state."""
    form = cfg.form_of(tid)
    if form["blocks"]:
        check_blocks(report, tid, cfg, entry, store, inputs, problems)
    elif entry.get("blocks"):
        problems.add(tid, "the report gives it blocks, the asset tables none")
    for name, work in (("choice", build_report.choice_start),
                       ("pictures", build_report.row_pictures)):
        if not form[name]:
            if entry.get(name):
                problems.add(tid, f"the report gives it {name}, the asset tables none")
            continue
        try:
            want = work(tid, cfg, StoreTable(store), inputs) if name == "choice" \
                else work(tid, cfg, StoreTable(store), inputs, case)
        except (build_report.BuildError, KeyError) as exc:
            problems.add(tid, f"its {name} cannot be worked out again: {exc}")
            continue
        if entry.get(name) != want:
            problems.add(tid, f"its {name} is not what the asset tables and the "
                              f"files given state")
    if form["pictures"] and entry.get("pictures"):
        folder = Path(report) / entry["pictures"]["folder"]
        given = {p.name: p for p in inputs.get(form["pictures"]["kind"], [])
                 if p.name in entry["pictures"]["files"].values()}
        there = sorted(p.name for p in folder.glob("*")) if folder.is_dir() else []
        if there != sorted(given):
            problems.add(tid, f"{len(given)} picture(s) were given, {len(there)} are "
                              f"in {entry['pictures']['folder']}")
        for name in there:
            if name in given and column_store.sha256_file(folder / name) != \
                    column_store.sha256_file(given[name]):
                problems.add(tid, f"the picture {name} is not the file given")
    if form["follows"]:
        source, column = form["follows"]["table"], form["follows"]["column"]
        if column not in store:
            problems.add(tid, f"it follows table {source} by column {column}, "
                              f"which is not in the page")
        elif source in stores:
            keys = set(stores[source].get(cfg.form_of(source)["choice"]["column"], []))
            strays = sorted(set(store[column]) - keys - {form["follows"].get("every")})
            if strays:
                problems.add(tid, f"{len(strays)} value(s) of column {column} name no "
                                  f"row of table {source} (first: {strays[0]!r})")


def following_of(report, tid, entry, store):
    """The columns of a table that follow a choice, for every row that can be chosen, as
    the report holds them; None where none do."""
    following = entry.get("following")
    if not following:
        return None
    names = following["columns"]
    return {"columns": names, "start": following["start"], "cells": {
        key: {n: store[n] for n in names} if key == following["start"] else column_store.read_columns(
            Path(report) / "data", tid, files, entry["rows"], names, {n: key for n in names})
        for key, files in following["files"].items()}}


def check_following(report, spec, cfg, entry, store, stores, inputs, case,
                    rule_files, wording, problems, held_tables=None, groups=None):
    """The columns of a table that follow the row chosen in another table
    are, for every row that can be chosen, what the files of that row and
    the rules files of the pipeline give. Returns the number of columns
    held to them, over all rows that can be chosen."""
    tid = spec["id"]
    source = cfg.form_of(tid)["copies_of"]
    rule = cfg.form_of(tid)["copy_state"] or (source in stores and cfg.form_of(source)["copy_state"])
    following = entry.get("following")
    if not rule:
        if following:
            problems.add(tid, "the report gives it columns that follow a choice, "
                              "the asset tables none")
        return 0
    of = rule["table"]
    keys = stores[of].get(cfg.form_of(of)["choice"]["column"]) if of in stores else None
    try:
        want = build_report.followed_columns(
            spec, cfg, StoreTable(store, entry["rows"]), keys, inputs, case,
            rule_files, wording, held_tables, groups)
    except (build_report.BuildError, KeyError) as exc:
        problems.add(tid, f"the columns that follow the row chosen in {of} cannot "
                          f"be worked out again: {exc}")
        return 0
    names = want["columns"]
    absent = [n for n in names if n not in store]
    if absent:
        problems.add(tid, f"column {', '.join(absent)} of the copy state is not in "
                          f"the page")
        return 0
    if keys is None:
        if following:
            problems.add(tid, f"table {of} was not built, and the report says its "
                              f"columns follow a row chosen there")
        added = set(entry.get("added") or [])
        differ = [n for n in names if n in added and store[n] != want["cells"][None][n]]
        if differ:
            problems.add(tid, f"column {', '.join(differ)}: table {of} was not "
                              f"built, and the cells do not say so")
        return 0
    if not following or following.get("table") != of \
            or following.get("columns") != names \
            or following.get("start") != want["start"] \
            or list(following.get("files") or {}) != list(keys):
        problems.add(tid, f"what the report says of the columns that follow the "
                          f"row chosen in {of} is not what the asset tables and "
                          f"the files given state")
        return 0
    held = 0
    for key in keys:
        files = following["files"][key]
        try:
            if key == want["start"]:
                if files != {n: entry["files"][n] for n in names}:
                    problems.add(tid, f"the columns of {key!r}, the row the pipeline "
                                      f"selected, are not those of the table as it "
                                      f"stands")
                    continue
                cells = store
            else:
                cells = column_store.read_columns(
                    Path(report) / "data", tid, files, entry["rows"], names,
                    {n: key for n in names})
        except (column_store.StoreError, OSError, ValueError, KeyError) as exc:
            problems.add(tid, f"the columns of {key!r} cannot be read: {exc}")
            continue
        differ = [n for n in names if cells[n] != want["cells"][key][n]]
        if differ:
            problems.add(tid, f"column {', '.join(differ)} as held for {key!r} is "
                              f"not what the files of that row give")
        held += len(names) - len(differ)
    return held


def check_tables(report, manifest, cfg, inputs, words, wording, problems,
                 rule_files=None):
    """Returns the number of columns that follow a choice and were held to
    the files of the rows that can be chosen, and the tables as the page
    holds them."""
    followed = 0
    entries = {t["id"]: t for t in manifest.get("tables", [])}
    try:
        groups = build_report.panel_groups(cfg, rule_files or {})
    except build_report.BuildError as exc:
        problems.add("gene groups", str(exc))
        groups = None
    if [t["id"] for t in manifest.get("tables", [])] != [t["id"] for t in cfg.tables]:
        problems.add("tables", f"the report holds {sorted(entries)}, the asset "
                               f"table {[t['id'] for t in cfg.tables]}")
    by_id = {t["id"]: t for t in cfg.tables}
    tool_rules = tool_tables.read(cfg.assets)
    # The tables as the page holds them, read once: a table made from
    # another and the figures of a form are worked out from these.
    stores, held = {}, {}
    for spec in cfg.tables:
        entry = entries.get(spec["id"])
        if entry is None or entry.get("status") != "built":
            continue
        try:
            stores[spec["id"]] = column_store.read_columns(
                Path(report) / "data", spec["id"], entry["files"], entry["rows"])
        except (column_store.StoreError, OSError, ValueError, KeyError) as exc:
            problems.add(spec["id"], f"its data files cannot be read: {exc}")
            continue
        stores[spec["id"]] = with_pieces(report, spec["id"], cfg, entry,
                                         stores[spec["id"]], problems)
        held[spec["id"]] = build_report.held_table(
            entry["rows"], list(stores[spec["id"]]), stores[spec["id"]].__getitem__,
            [s["file"] for s in entry.get("sources") or []])
        form = cfg.form_of(spec["id"])
        if form["copies_here"] or form["copies_of"]:
            try:
                held[spec["id"]]["following"] = following_of(report, spec["id"], entry, stores[spec["id"]])
            except (column_store.StoreError, OSError, ValueError, KeyError) as exc:
                problems.add(spec["id"], f"the columns that follow a choice cannot be read: {exc}")
    for spec in cfg.tables:
        tid = spec["id"]
        entry = entries.get(tid)
        if entry is None:
            continue
        files = [(kind, path) for kind in spec["kinds"] for path in inputs.get(kind, [])]
        if not files:
            if entry.get("status") != "not run" or not entry.get("reason"):
                problems.add(tid, "no file of its kinds was given, and the report "
                                  "does not say 'not run' with a reason")
            continue
        if entry.get("status") == "not run" and entry.get("reason") and tool_tables.needs_figures(tool_rules, tid) \
                and not inputs.get(tool_pictures.SOURCE):
            continue
        if entry.get("status") != "built":
            problems.add(tid, f"{len(files)} file(s) were given and the table is "
                              f"{entry.get('status')!r}")
            continue
        if tid not in stores:
            continue
        # A table read from several kinds of file names the kinds that were
        # not given, each with the reason; a table made from another leaves
        # that to the table it is made from.
        lacking = [] if cfg.form_of(tid)["made_from"] else \
            [kind for kind in spec["kinds"] if not inputs.get(kind)]
        absent = entry.get("absent") or []
        if [part.get("kind") for part in absent] != lacking \
                or not all(part.get("reason") for part in absent):
            problems.add(tid, f"no file of {lacking or 'no kind'} was given; the report "
                              f"names {[part.get('kind') for part in absent] or 'none'} "
                              f"as not in the table, each with a reason")

        rows = entry["rows"]
        store = stores[tid]
        if list(store) != entry["columns"]:
            problems.add(tid, "the data files and the manifest name different columns")
        added = set(entry.get("added") or [])
        form = cfg.form_of(tid)
        made_from = form["made_from"]

        # The form of the table is what the asset tables and the tables of
        # the report give.
        try:
            want = json.loads(json.dumps(build_report.form_entry(
                tid, cfg, held, manifest.get("stated") or {}, words,
                build_report.general_labels(wording))))
        except build_report.BuildError as exc:
            problems.add(tid, f"its form cannot be worked out again: {exc}")
            want = None
        if want is not None and entry.get("form") != want:
            differ = sorted(k for k in set(want) | set(entry.get("form") or {})
                            if (entry.get("form") or {}).get(k) != want.get(k))
            problems.add(tid, f"its form is not what the asset tables and the "
                              f"tables of the report give ({', '.join(differ)})")
        check_links(report, tid, cfg, entry, store, stores, inputs,
                    manifest.get("case"), problems)
        followed += check_following(report, spec, cfg, entry, store, stores, inputs,
                                    manifest.get("case"), rule_files or {}, wording,
                                    problems, held, groups)

        # The rows of the page are the rows of the source files; those of a
        # table made from another are worked out again from that table.
        offset, origin = 0, []
        if made_from:
            check_made(tid, cfg, entry, store, held, words, wording, problems, rule_files)
            files, offset = [], rows
        if form["changes_of"]:
            check_changes(tid, cfg, form, entry, store, inputs, held, problems, groups, wording, rule_files)
            files, offset = [], rows
        if form["panel_of"]:
            check_panel(tid, cfg, entry, store, inputs, problems)
            files, offset = [], rows
        if form["drivers_of"]:
            check_drivers(tid, cfg, form, entry, store, held, problems, groups, rule_files or {})
            files, offset = [], rows
        if form["index_of"]:
            check_index(report, tid, cfg, entry, store, entries, held, wording, problems)
            files, offset = [], rows
        for kind, path in files:
            source, left, away = build_report.shown_rows(tid, cfg, column_store.read_source(path), inputs)
            if left != entry.get("rows_not_shown", 0):
                problems.add(tid, f"{left} rows of the tool are not shown, the report says {entry.get('rows_not_shown', 0)}")
            if away != entry.get("columns_not_shown", []) or set(away) & set(store):
                problems.add(tid, f"{len(away)} columns of the tool are not shown, the report leaves out {len(entry.get('columns_not_shown', []))}")
            check_shown(tid, tool_rules, store, rows, problems)
            origin.extend((path.name, r + 1) for r in range(source.rows))
            label = build_report.source_label(cfg, kind, manifest["case"], path.name)
            where = f"{tid}, {path.name}"
            for name in source.names:
                if name not in store:
                    problems.add(where, f"column {name} of the source is not in the page")
                    continue
                if store[name][offset:offset + source.rows] != source.column(name):
                    problems.add(where, f"column {name}: the cells of the page are "
                                        f"not the cells of the source")
            for name in store:
                if name in source.names or name in added:
                    continue
                cells = set(store[name][offset:offset + source.rows])
                if cells - {"not applicable"}:
                    problems.add(where, f"column {name} is not in this source and "
                                        f"its rows do not read 'not applicable'")
            if build_report.PART_COLUMN in added:
                part = set(store[build_report.PART_COLUMN][offset:offset + source.rows])
                named = set(store[build_report.LABEL_COLUMN][offset:offset + source.rows])
                if part - {kind} or named - {label}:
                    problems.add(where, "its rows do not say which file they are from")
            offset += source.rows
        if offset != rows:
            problems.add(tid, f"{rows} rows in the page, {offset} in the sources")

        # Every row can be included: it has a key of its own.
        if entry.get("key") != spec["key"]:
            problems.add(tid, "the row key is not the one the asset table states")
        elif all(k in store for k in spec["key"]):
            keys = {"|".join(store[k][r] for k in spec["key"]) for r in range(rows)}
            if len(keys) != rows:
                problems.add(tid, f"{rows - len(keys)} row(s) share a key with another; "
                                  f"they could not be included one by one")
        else:
            problems.add(tid, "a key column is not in the page")

        # The starting view is the asset table's.
        listed = cfg.columns[tid]
        want = {"default_filters": spec["default_filters"],
                "default_sort": spec["default_sort"],
                "default_columns": [c["column"] for c in listed if c["shown"]],
                "final_columns": cfg.final_columns(tid), "results": cfg.results(tid),
                "labels": {c["column"]: c["label"] for c in listed}}
        for name, value in want.items():
            if entry.get(name) != value:
                problems.add(tid, f"{name} is not what the asset tables state")
        needed = set(spec["default_filters"]) | {s["column"] for s in spec["default_sort"]}
        if needed <= set(store):
            shown = table_view.evaluate({n: store[n]
                                         for n in needed | set(spec["key"])
                                         if n in store},
                                        {"filters": spec["default_filters"],
                                         "sort": spec["default_sort"]}, words)
            if entry.get("default_rows") != len(shown):
                problems.add(tid, f"the starting view shows {len(shown)} rows by the "
                                  f"asset table's rule, the manifest says "
                                  f"{entry.get('default_rows')}")
        else:
            problems.add(tid, "a column of the starting view is not in the page")

        # Pages and links. The links of a table made from another lead to
        # the pages of that table.
        pages_of = spec["pages"] or (by_id[made_from]["pages"] if made_from else None)
        if pages_of:
            folder = pages_of[0]
            given_files = [p for kind in report_config.page_kinds(pages_of)
                           for p in inputs.get(kind, [])]
            given = sorted(p.name for p in given_files if p.suffix == ".html")
            there = sorted(p.name for p in (Path(report) / folder).glob("*.html"))
            if spec["pages"] and given != there:
                problems.add(tid, f"{len(given)} page(s) were given, {len(there)} are "
                                  f"in {folder}")
            for column in listed:
                link = column["link"]
                if not link or column["column"] not in store:
                    continue
                if link["folder"] != folder:
                    problems.add(tid, f"column {column['column']} links to "
                                      f"{link['folder']}, the pages are in {folder}")
                absent = sorted({c for c in store[column["column"]]
                                 if c and c != wording["no_page"] and c not in there})
                if absent:
                    problems.add(tid, f"column {column['column']} names {len(absent)} "
                                      f"page(s) that are not in the report "
                                      f"(first: {absent[0]})")
                if made_from or column["column"] not in added or len(origin) != rows:
                    continue
                # A link column the builder filled: each cell is the page the
                # index of the pages gives for that row, or says there is none.
                index = build_report.page_index(given_files)
                if store[column["column"]] != build_report.link_cells(
                        origin, index, wording["no_page"]):
                    problems.add(tid, f"column {column['column']}: its cells are not "
                                      f"the pages the index gives for the rows")
    return followed, held


def check_page(report, manifest, cfg, problems):
    index = Path(report) / "index.html"
    if not index.is_file():
        problems.add("index.html", "not there")
        return
    text = index.read_text()
    tabs = re.findall(r'<a class="cr-tablink" href="#tab=([a-z_]+)"', text)
    if tabs != [t["id"] for t in cfg.tabs]:
        problems.add("index.html", f"its tab bar is {tabs}, the asset table "
                                   f"{[t['id'] for t in cfg.tabs]}")
    for tab in cfg.tabs:
        if f'<section class="cr-tab" data-tab="{tab["id"]}"' not in text:
            problems.add("index.html", f"no section for tab {tab['id']}")
    # A tab none of whose tables and figures is in the report says so once,
    # with the reason; a tab that holds one of them does not.
    held = manifest.get("tables", []) + manifest.get("page_views", [])
    for tab in manifest.get("tabs", []):
        items = [x for x in held if x.get("tab") == tab.get("id")]
        nothing = bool(items) and not any(x.get("status") == "built" for x in items)
        said = tab.get("absent") or ""
        if bool(said) != nothing:
            problems.add("index.html", f"tab {tab.get('id')}: "
                         + ("nothing of it is in the report and the manifest gives no reason"
                            if nothing else "the manifest gives a reason for a tab that holds a table"))
        elif said and f'<p class="cr-empty cr-tab-absent">' not in text.split(
                f'<section class="cr-tab" data-tab="{tab.get("id")}"', 1)[-1].split("</h2>", 1)[-1][:900]:
            problems.add("index.html", f"tab {tab.get('id')}: the reason nothing of it is "
                                       f"in the report is not at the top of the tab")
    for view in manifest.get("page_views", []):
        frame = f'<div class="pv" data-view="{view["id"]}">'
        if (frame in text) != (view.get("status") == "built"):
            problems.add("index.html", f"view {view['id']} is {view.get('status')} "
                                       f"and its frame is {'there' if frame in text else 'not there'}")
        if view.get("status") != "built" and (view.get("reason") or "") not in text:
            problems.add("index.html", f"view {view['id']}: the reason none of its "
                                       f"pages is shown is not on the page")
        for shown in view.get("pages", []):
            if shown.get("status") == "built":
                if f'data-page="{shown.get("file")}"' not in text:
                    problems.add("index.html", f"view {view['id']}: no button for the "
                                               f"page {shown.get('id')}")
            # A view of which no page is shown says why once, for all its kinds; each page is
            # then named there by its kind, and has a line of its own only beside a page that is shown.
            elif (shown.get("reason") or "") not in text if view.get("status") == "built" else (shown.get("kind") or "") not in (view.get("reason") or ""):
                problems.add("index.html", f"view {view['id']}, page {shown.get('id')}: the "
                                           f"reason it is not shown is not on the page")
    for table in manifest.get("tables", []):
        frame = f'<div class="rt" data-table="{table["id"]}">'
        if (frame in text) != (table.get("status") == "built"):
            problems.add("index.html", f"table {table['id']} is {table.get('status')} "
                                       f"and its frame is {'there' if frame in text else 'not there'}")
        if table.get("status") != "built" and (table.get("reason") or "") not in text:
            problems.add("index.html", f"table {table['id']}: the reason it was not "
                                       f"built is not on the page")
        form = table.get("form") or {}
        if table.get("status") != "built" or not form:
            continue
        # What the form states is on the page, in the words of the manifest.
        from markupsafe import escape
        wanted = []
        if form.get("folded"):
            wanted.append(("the line it is folded under",
                           f'<details class="cr-folded" data-folded="{table["id"]}">'))
            wanted.append(("the line it is folded under", str(escape(form.get("line", "")))))
        wanted += [(f"the card {card['label']}",
                    f'<div class="cr-card-label">{escape(card["label"])}</div>'
                    f'<div class="cr-card-value">{escape(card["value"])}</div>')
                   for card in form.get("cards") or []]
        if form.get("header"):
            wanted.append(("its header line", str(escape(form["header"]))))
        wanted += [("the line its rows say once", f'data-once="{table["id"]}">{escape(said)}</p>') for said in form.get("said_once") or []]
        if form.get("shape") == "events":
            wanted += [(f"the key {name}", f"<summary>{escape(form['titles'][name])}</summary>")
                       for name in ("read", "columns", "detail")]
        for what, piece in wanted:
            if piece not in text:
                problems.add("index.html", f"table {table['id']}: {what} is not on "
                                           f"the page")


def check_no_network(report, problems):
    report = Path(report)
    for rel, path in own_files(report):
        if not rel.endswith(TEXT_SUFFIXES):
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            problems.add(rel, "not a text file")
            continue
        found = ADDRESS.search(text) or (rel.endswith(".css") and CSS_ADDRESS.search(text))
        if found:
            problems.add(rel, f"holds an internet address ({text[found.start():found.start() + 60]!r})")
        if not rel.endswith(".html"):
            continue
        for target in REFERENCE.findall(text):
            if target.startswith(("#", "data:", "javascript:")) or target == "":
                continue
            if "${" in target:
                # the text of a script that writes a link when it runs, not a link
                continue
            plain = target.split("#", 1)[0].split("?", 1)[0]
            if re.match(r"[A-Za-z][A-Za-z0-9+.\-]*:", plain) or plain.startswith("/"):
                problems.add(rel, f"refers to {target!r}, which is not a path inside the report")
                continue
            resolved = (path.parent / plain).resolve()
            if report.resolve() not in resolved.parents and resolved != report.resolve():
                problems.add(rel, f"refers to {target!r}, which is outside the report")
            elif not resolved.exists():
                problems.add(rel, f"refers to {target!r}, which is not there")


def check_drawings(report, manifest, cfg, inputs, held, rule_files, problems):
    """What the page draws from is made again from the sources and has to be
    what the files hold, byte for byte; the folder holds no other file.
    Returns the number of events, sites and bins held to their sources."""
    try:
        entry, files = drawings.make(cfg, inputs, held, rule_files or {}, manifest.get("case"))
        pictured, more = tool_pictures.make(cfg, inputs, held, entry["rules"], rule_files or {}) if entry else (None, {})
    except (drawings.DrawingError, KeyError, ValueError) as exc:
        problems.add("drawings", f"cannot be made again: {exc}")
        return {}
    if json.loads(json.dumps(entry)) != manifest.get("drawings"):
        problems.add("drawings", "the entry of the report is not the one its sources give")
    if json.loads(json.dumps(pictured)) != manifest.get("tool_pictures"):
        problems.add("tool pictures", "the entry of the report is not the one its sources give")
    for name, (called, payload) in more.items():
        data = tool_pictures.figures_of(cfg, inputs)[1]
        for wrong in tool_pictures.check(payload, data)[:4]:
            problems.add("tool pictures", f"not as the file of the tool has it: {wrong}")
    if pictured and pictured.get("signatures"):
        for wrong in tool_pictures.check_signatures(manifest.get("tool_pictures"), tool_pictures.figures_of(cfg, inputs)[1])[:4]:
            problems.add("tool pictures", f"not as the file of the tool has it: {wrong}")
    files = {**files, **more}
    folder = Path(report) / "data" / drawings.FOLDER
    there = {p.name for p in folder.iterdir()} if folder.is_dir() else set()
    if there != set(files):
        problems.add("drawings", f"the files are {len(there)}, the sources give {len(files)} "
                                 f"({', '.join(sorted(there ^ set(files))[:4])})")
    for name in sorted(there & set(files)):
        if (folder / name).read_text() != drawings.file_text(*files[name]):
            problems.add("drawings", f"{name} is not what its sources give")
    return (entry or {}).get("counts") or {}


def check_page_views(report, manifest, cfg, inputs, problems):
    """The pages another tool wrote, which a tab shows whole: the views of
    the manifest are the asset table's; each page that is shown lies in the
    folder the asset table names and is byte for byte the file the report
    was handed; none holds a path of this machine. That a page links
    nothing outside the report is the check of every page of the report
    (check_no_network)."""
    report = Path(report)
    case = manifest.get("case") or ""
    views = {view.get("id"): view for view in manifest.get("page_views", [])}
    if list(views) != [view["id"] for view in cfg.page_views]:
        problems.add("manifest", f"its views of pages are {list(views)}, the asset "
                                 f"table's {[view['id'] for view in cfg.page_views]}")
        return
    roots = igv_page_parts.machine_roots() if igv_page_parts else []
    for wanted in cfg.page_views:
        view = views[wanted["id"]]
        pages = {shown.get("id"): shown for shown in view.get("pages", [])}
        if view.get("tab") != wanted["tab"] or list(pages) != [p["id"] for p in wanted["pages"]]:
            problems.add("manifest", f"view {wanted['id']}: its tab or its pages are "
                                     f"not the asset table's")
            continue
        for page in wanted["pages"]:
            shown = pages[page["id"]]
            where = f"view {wanted['id']}, page {page['id']}"
            given = [f for f in inputs.get(page["kind"], [])
                     if not f.name.endswith(build_report.PAGE_INDEX_SUFFIX)]
            if (shown.get("status") == "built") != (len(given) == 1):
                problems.add("manifest", f"{where}: it is {shown.get('status')} and the "
                                         f"report was handed {len(given)} file(s) of kind "
                                         f"{page['kind']}")
                continue
            if shown.get("status") != "built":
                continue
            rel = (Path(page["folder"].replace("{case}", case)) / given[0].name).as_posix()
            path = report / rel
            if shown.get("file") != rel or not path.is_file():
                problems.add(rel, f"{where}: the page is not where the asset table puts it")
                continue
            sha = column_store.sha256_file(path)
            if sha != column_store.sha256_file(given[0]) \
                    or sha != (shown.get("source") or {}).get("sha256"):
                problems.add(rel, f"{where}: not byte for byte the page the report was handed")
            if igv_page_parts is None:
                problems.add(rel, "igv_page_parts.py of bin/ was not found: the page was "
                                  "not searched for paths of the machine")
                continue
            try:
                found = igv_page_parts.server_paths(path.read_text(), roots)
            except UnicodeDecodeError:
                problems.add(rel, "not a text file")
                continue
            if found:
                problems.add(rel, f"holds a path of the machine ({len(found)} of them); "
                                  f"the step that published the page should have stopped")


def check_packed(rel, text, roots, problems):
    """What a page packs: no program or comment line in the header of its
    reads, and no path of this machine in anything it holds as text."""
    try:
        headers = igv_page_parts.alignment_headers(text)
        parts = list(igv_page_parts.texts(text))
    except igv_page_parts.PartsError as exc:
        problems.add(rel, f"what the page packs could not be read ({exc})")
        return
    kinds = sorted({line[:3] for _session, _track, header in headers
                    for line in header.split("\n")
                    if line.startswith(tuple(k.decode() for k in igv_page_parts.DROPPED_LINES))})
    if kinds:
        problems.add(rel, f"the header of the reads it packs holds {' and '.join(kinds)} "
                          f"lines (the command line of a program names files of the "
                          f"machine it ran on)")
    paths = sorted({p for _what, part in parts for p in igv_page_parts.server_paths(part, roots)})
    if paths:
        problems.add(rel, f"holds a path of the machine ({paths[0]!r}"
                          + (f" and {len(paths) - 1} more" if len(paths) > 1 else "") + ")")


def check_pages(report, manifest, problems):
    viewer = manifest.get("viewer") or {}
    name = Path(viewer.get("file", "")).name
    pages = sorted((Path(report) / "igv").rglob("*.html"))
    roots = igv_page_parts.machine_roots() if igv_page_parts else []
    if pages and igv_page_parts is None:
        problems.add("igv", "igv_page_parts.py of bin/ was not found: the pages were not "
                            "searched for program lines and for paths of the machine")
    for path in pages:
        rel = path.relative_to(report).as_posix()
        text = path.read_text()
        if igv_page_parts is not None:
            check_packed(rel, text, roots, problems)
        loads = re.findall(r'<script\s+src="([^"]*)"', text)
        mine = [s for s in loads if s == name or s.endswith("/" + name)]
        if "igv.createBrowser" in text or mine:
            # The one copy of the case: whatever way the path is written, it
            # has to lead to igv/viewer/ of this report.
            want = (Path(report) / viewer.get("file", "")).resolve()
            leads = [(path.parent / s).resolve() for s in mine]
            if leads != [want]:
                problems.add(rel, f"loads its viewer from {loads}, not from the "
                                  f"report's copy ({viewer.get('file', '')})")
            if "loadDefaultGenomes: false" not in text:
                problems.add(rel, "does not tell the viewer to ask no host for a list "
                                  "of genomes")


def check_carried(report, manifest, vendor, problems):
    for rel, recorded in sorted((manifest.get("carried") or {}).items()):
        path = Path(report) / rel
        if not path.is_file():
            problems.add(rel, "recorded in the manifest and not there")
        elif column_store.sha256_file(path) != recorded:
            problems.add(rel, "is not the file the manifest records")
    own = {"assets/" + rel: HERE / "assets" / rel for rel in build_report.CARRIED}
    try:
        rows = igv_pages.vendored(Path(vendor))
    except igv_pages.PagesError as exc:
        problems.add("carried files", str(exc))
        rows = {}
    if "igv.js" in rows:
        own[f"{igv_pages.VIEWER_FOLDER}/{Path(rows['igv.js']['file']).name}"] = \
            Path(vendor) / rows["igv.js"]["file"]
    if "bootstrap css" in rows:
        own["assets/css/bootstrap.min.css"] = Path(vendor) / rows["bootstrap css"]["file"]
    carried = manifest.get("carried") or {}
    for rel, source in sorted(own.items()):
        if rel not in carried:
            problems.add(rel, "not recorded in the manifest")
        elif carried[rel] != column_store.sha256_file(source):
            problems.add(rel, "is not the repository's file")


def check(report, inputs_file, assets, vendor, case=None, rule_files=None):
    """The problems of a built report: an empty list when it passes."""
    problems = Problems()
    report = Path(report)
    try:
        manifest = final_report.read_manifest(report)
    except final_report.FinalError as exc:
        problems.add("manifest", str(exc))
        return problems, None
    cfg = report_config.ReportConfig(assets)
    wording = build_report.texts(cfg)
    inputs = build_report.read_inputs(inputs_file, cfg)
    build_report.fit_columns(cfg, inputs)
    try:
        risk = build_report.risk_of(cfg, inputs, rule_files or {}, build_report.panel_groups(cfg, rule_files or {}))
    except build_report.BuildError as exc:
        problems.add("risk group", str(exc))
        risk = (None, None, None)
    if case is not None and manifest.get("case") != case:
        problems.add("manifest", f"the report is of case {manifest.get('case')}, not {case}")
    if set(manifest.get("words") or {}) != set(cfg.words) | {""}:
        problems.add("manifest", "the words that are not a value are not the asset table's")
    manifest["columns_followed"], held = check_tables(
        report, manifest, cfg, inputs, cfg.words, wording, problems, rule_files)
    check_overview(manifest, cfg, assets, held, cfg.words, problems, inputs, rule_files, risk[1])
    check_partly(manifest, cfg, held, rule_files or {}, problems)
    check_risk(manifest, cfg, held, risk, inputs, wording, problems)
    check_facts(cfg, held, inputs, problems)
    check_findings(manifest, cfg, held, rule_files or {}, problems, wording)
    check_bar(manifest, cfg, held, problems, inputs, rule_files or {}, wording)
    check_group(manifest, cfg, inputs, rule_files or {}, problems)
    check_drugs(manifest, cfg, held, problems)
    check_charts(manifest, cfg, held, problems)
    recorded = {name: read.get("sha256") for name, read
                in (manifest.get("rule_files") or {}).items()}
    if recorded != {name: column_store.sha256_file(path)
                    for name, path in (rule_files or {}).items()}:
        problems.add("manifest", "the rules files it records are not the rules "
                                 "files handed to the check")
    if manifest.get("labels") != build_report.general_labels(wording):
        problems.add("manifest", "the words every table has are not the asset table's")
    manifest["drawing_counts"] = check_drawings(report, manifest, cfg, inputs, held, rule_files, problems)
    check_page_views(report, manifest, cfg, inputs, problems)
    check_page(report, manifest, cfg, problems)
    check_no_network(report, problems)
    check_pages(report, manifest, problems)
    check_carried(report, manifest, vendor, problems)
    return problems, manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", required=True, type=Path)
    ap.add_argument("--inputs", required=True, type=Path)
    ap.add_argument("--assets", required=True, type=Path)
    ap.add_argument("--vendor", required=True, type=Path)
    ap.add_argument("--case", default=None)
    ap.add_argument("--rule-file", action="append", default=[], metavar="NAME=PATH",
                    help="a file of the pipeline's rules, as the builder was "
                         "handed it; may be given several times")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        problems, manifest = check(args.report, args.inputs, args.assets, args.vendor,
                                   args.case,
                                   build_report.read_rule_files(args.rule_file))
    except (build_report.BuildError, report_config.ConfigError,
            column_store.StoreError, event_table.EventError) as exc:
        sys.stderr.write(f"check_report: {exc}\n")
        return 1
    for problem in problems:
        print(f"FAIL  {problem}")
    if problems:
        print(f"check_report: {len(problems)} problem(s) in {args.report}")
        return 1
    built = [t for t in manifest["tables"] if t["status"] == "built"]
    print(f"check_report: passed: case {manifest['case']}, build {manifest['build']}; "
          f"{len(built)} table(s) built, "
          f"{len(manifest['tables']) - len(built)} not run; "
          f"{sum(t['rows'] for t in built)} rows equal their sources; "
          + "".join(f"{manifest['drawing_counts'][n]} {n} drawn as their sources give them; "
                    for n in ("events", "sites", "bins") if n in manifest["drawing_counts"])
          + f"{sum((t['pages'] or {}).get('count', 0) for t in built)} linked page(s); "
          f"no internet address"
          + (f"; {manifest['columns_followed']} column(s) that follow a choice equal "
             f"what the files of each row give" if manifest["columns_followed"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
