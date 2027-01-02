#!/usr/bin/env python3
"""
build_report.py

Builds the report of one case: a folder that holds a page, the data of its
tables, the IGV pages of the case and one copy of the IGV viewer.

  <outdir>/index.html         the page: the row of tabs and a frame per table
  <outdir>/assets/            the stylesheets and the scripts of the page,
                              with the licences of the files of other projects
  <outdir>/data/manifest.js   what the report holds: tabs, tables, columns,
                              starting views, sources with their checksums
  <outdir>/data/<table>/      the rows of each table, by column; a table
                              that is made from another table of the report
                              (assets/report_forms.tsv) is written the same
                              way, so the page and the check read it alike
  <outdir>/data/<table>/at_NN/  the columns of a table that follow the row
                              chosen in another table, as they read for
                              each row that can be chosen there
  <outdir>/data/drawing/      what the page draws the genome, the chromosomes,
                              the genes and the rearrangements from
                              (drawings.py)
  <outdir>/pictures/<table>/  the pictures of the rows of a table that has
                              them (rule pictures of assets/report_forms.tsv)
  <outdir>/data/<table>_blocks/  what the outside services said of each row
                              of a table that has such blocks (rule blocks),
                              one column per service, row for row
  <outdir>/igv/viewer/        the IGV viewer, once per case
  <outdir>/igv/<folder>/      the IGV pages, rewritten to load that copy

What the report shows is not written here. The tabs, the tables with their
row keys and starting views, the labelled columns and the wording come from
the asset tables (assets/report_*.tsv); the files come from the pipeline's
steps, each with the kind assets/report_inputs.tsv gives it:

  --inputs FILE     two columns, kind and path, one line per file
  --state NAME=VALUE  a statement about the run that no file of the case
                    holds (the name of a reference, say); a figure of a
                    form may print it (stated NAME). Given any number of
                    times.
  --rule-file NAME=PATH  a file of the pipeline's rules, by the name of the
                    parameter or of the key of the panel block that names
                    it. The builder computes with such a file only where it
                    repeats a step of the pipeline for every row a reader
                    may choose (follow_columns.py). Given any number of
                    times.

Rules the builder keeps:
  - every row and every column of a source file is in the report; a table
    is never shortened to its starting view;
  - a table whose kind has no file is in the report as "not run", with the
    reason; a tab is never left out;
  - two rows with the same key, a column the asset tables name that the
    source does not have, or a link to a page that was not given: the
    builder stops and says which;
  - a table made from another is worked out from the cells of that table
    and from nothing else (event_table.py): the report groups rows by the
    ids the pipeline wrote and does no grouping of its own;
  - a table on which the reader chooses a row (rule choice) starts on the
    row the pipeline's own file names; a drawing is made in the page from
    published values (drawings.py), and works out no finding of its own;
  - the columns of a table that follow the row chosen in another table
    (rule copy_state) are worked out for every such row with the
    pipeline's own script and rules; for the row the pipeline selected
    they have to be the cells of the source, or the builder stops.

Usage
-----
  build_report.py --case ID --panel PANEL --inputs inputs.tsv \\
      --assets assets/ --vendor assets/vendor/ --outdir report/ID \\
      [--state NAME=VALUE ...] [--rule-file NAME=PATH ...]
"""

from __future__ import annotations

import argparse
import csv
import functools
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import column_store  # noqa: E402
import event_drawings  # noqa: E402
import event_table  # noqa: E402
import disease_group  # noqa: E402
import filter_bar  # noqa: E402
import follow_columns  # noqa: E402
import drug_groups  # noqa: E402
import gene_findings  # noqa: E402
import gene_groups  # noqa: E402
import igv_pages  # noqa: E402
import change_table  # noqa: E402
import final_sheet  # noqa: E402
import charts  # noqa: E402
import classifier_gaps  # noqa: E402
import input_notes  # noqa: E402
import drawings  # noqa: E402
import overview  # noqa: E402
import region_copies  # noqa: E402
import risk_group  # noqa: E402
import report_config  # noqa: E402
import service_blocks  # noqa: E402
import service_tablets  # noqa: E402
import tab_parts  # noqa: E402
import table_view  # noqa: E402
import tool_pictures  # noqa: E402
import tool_tables  # noqa: E402
import transcript_notes  # noqa: E402
import facts_beside  # noqa: E402
import partly_covered  # noqa: E402

__version__ = "0.10.0"

MANIFEST_CALL = "REPORT_DATA.manifest("
PART_COLUMN = "table_part"
LABEL_COLUMN = "source_label"
PAGE_INDEX_SUFFIX = ".pages.tsv"
# The places of the genes of the panel on T2T-CHM13, by the key of the panel block.
GENE_MODEL = "gene_model_t2t"
# The table of the single-gene lesions, which gives a lesion its tier.
LESIONS = "lesion_targets"
# The columns of the changes of copy number that follow the chosen hypothesis.
MOVING = ("copies", "copies_expected")
INDEX_COLUMNS = ("file", "row", "page")
INCLUDE_WIDTH = 74
NOT_RUN = "not run"
# The class of a style of report_value_styles.tsv on the page.
LOOKS = {"strong": "ov-strong", "warm": "ov-warm", "good": "ov-good", "cool": "ov-cool",
         "plain": "", "text": ""}
NOT_STATED = "not stated"
NONE = "none"
BRACES = re.compile(r"\{([a-z_]+)\}")
BRACKETS = re.compile(r"\[([^\[\]]*)\]")
# The styles and scripts of the page, copied into every report.
CARRIED = ("css/report.css", "css/final_report.css", "js/report_engine.js", "js/report_sheet.js", "js/report_drawings.js",
           "js/report_tool_pictures.js", "js/report_signatures.js", "js/report_bar.js", "js/report_panels.js", "js/report_page.js")
LABEL = "label_"
# The words every table and every figure of the page needs, whatever its
# form: report_texts.tsv holds each as label_NAME.
GENERAL_LABELS = ("show", "in_force", "any", "custom", "sorted", "whole_number",
                  "any_number", "detail_other",
                  "no_filter", "choose", "chosen", "chosen_start", "chosen_other",
                  "copy", "follows", "follows_columns", "follows_printed", "follows_in_summary",
                  "chosen_in_report", "choice_word", "picture",
                  "blocks", "blocks_field", "blocks_value", "blocks_not_assessed",)
PICTURES = "pictures"
# The columns of a table that lists the pages of other tables (rule index_of).
INDEX_OF_COLUMNS = ("page", "page_of", "shows", "rows", "chromosome", "position", "file")
INDEX_FOLDER = "igv"
INDEX_NAMES = 4             # the rows of a page that are named one by one
BLOCKS = "_blocks"
# The words above the folded part of an introduction: of the first table of
# a tab, and of the others.
HOW_TEXTS = ("how_to_read_tab", "how_to_read_table")
# The label that says who chose a row that is not the one the pipeline
# selected ({start}: the pipeline's): that of the table the row is chosen
# in, or the general one.
CHOSEN_IN_REPORT = "chosen_in_report"
KEY_FOLDER = "at_{:02d}"


class BuildError(Exception):
    pass


def no_scheme(address):
    """An address as a record: without its scheme, so that no file the
    report writes holds an address a browser could load."""
    return re.sub(r"^https?://", "", address)


RUN_STATE_VALUES = {"parameter": {"on": True, "off": False},
                    "panel": {"yes": True, "no": False}}
RUN_STATE_TEXTS = ("not_run_because", "condition_off", "condition_on", "condition_panel")
# Needed only where a step waits for a key the panel block does not name.
NOT_PANEL_TEXT = "condition_not_panel"


def read_run_state(items):
    """What the run says of the conditions under which its steps run
    (--run-state): {"parameter": {name: on or not}, "panel": {key: named or
    not}}. None when the run says nothing: the report then gives the
    general reason for a table without a file."""
    if not items:
        return None
    state = {what: {} for what in RUN_STATE_VALUES}
    for item in items:
        what, colon, rest = item.partition(":")
        name, equals, value = rest.partition("=")
        if (what not in state or not colon or not equals
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name)
                or value not in RUN_STATE_VALUES[what] or name in state[what]):
            raise BuildError(f"--run-state {item!r}: parameter:NAME=on|off or "
                             f"panel:KEY=yes|no, each name once")
        state[what][name] = RUN_STATE_VALUES[what][value]
    return state


def check_run_state(run_state, cfg):
    """A run that states its conditions states every one that
    report_inputs.tsv names, and no other: a reason is never built on half
    of what the step of a kind waits for."""
    rows = cfg.inputs.values()
    if any(row.get("conditions") is None for row in rows):
        raise BuildError("--run-state: report_inputs.tsv has no column expected, "
                         "so the conditions of the steps are not known")
    named = {(what, name) for row in rows for what, name, _wanted in row["conditions"]}
    stated = {(what, name) for what, names in run_state.items() for name in names}
    if named != stated:
        def listed(pairs):
            return ", ".join(f"{what}:{name}" for what, name in sorted(pairs)) or "none"
        raise BuildError(f"--run-state: the conditions that report_inputs.tsv names and the "
                         f"run does not state: {listed(named - stated)}; stated and not "
                         f"named there: {listed(stated - named)}")


def why_no_file(kinds, cfg, wording, run_state):
    """Why no file of these kinds was given. Where the run states its
    conditions and the step of a kind has one that the run did not meet:
    the step and the condition, in the words of report_texts.tsv. For any
    other kind the general words: the report does not guess."""
    said = {}
    for kind in kinds:
        row = cfg.inputs[kind]
        unmet = []
        conditions = row.get("conditions") if run_state is not None else None
        for what, name, wanted in conditions or []:
            holds = run_state[what][name]
            if what == "panel":
                if holds != wanted:
                    unmet.append(wording["condition_panel" if wanted else NOT_PANEL_TEXT]
                                 .replace("{name}", name))
            elif holds != wanted:
                unmet.append(wording["condition_off" if wanted else "condition_on"]
                             .replace("{name}", name))
        said.setdefault((row["step"], tuple(unmet)) if unmet else None, []).append(kind)
    parts = []
    for key, named in said.items():
        if key is None:
            parts.append(f"{wording['not_run']} ({', '.join(named)})")
        else:
            step, unmet = key
            parts.append(wording["not_run_because"]
                         .replace("{step}", ", ".join(step.split("|")))
                         .replace("{conditions}", "; ".join(unmet))
                         + f" ({', '.join(named)})")
    return "; ".join(parts)


def kinds_of(item):
    """The kinds of file a table or a view of pages of the manifest
    reads."""
    return item["kinds"]


def why_no_table(items, cfg, wording, run_state):
    """Why a tab holds nothing: the reason for all the kinds of file its
    tables and views read, said once. Empty where the tab has no table,
    or where one of them is in the report."""
    if not items or any(item["status"] == "built" for item in items):
        return ""
    kinds = []
    for item in items:
        kinds.extend(kind for kind in kinds_of(item) if kind not in kinds)
    return why_no_file(kinds, cfg, wording, run_state)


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


def general_labels(wording):
    """{name: wording} of the words every table needs (label_NAME of
    report_texts.tsv)."""
    labels = {name[len(LABEL):]: text for name, text in wording.items()
              if name.startswith(LABEL)}
    absent = [name for name in GENERAL_LABELS if name not in labels]
    if absent:
        raise BuildError("report_texts.tsv: no text "
                         + ", ".join(LABEL + name for name in absent))
    return labels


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
    # One file of one kind is the table as it stands. Several files, or a
    # table that follows the row chosen in another (its rows say which file
    # they are from, and that names the row), are joined, and each row
    # says which kind and which file it is from.
    if len(spec["kinds"]) == 1 and len(parts) == 1 \
            and not cfg.form_of(spec["id"])["follows"]:
        table = parts[0][1]
    else:
        table = column_store.join_sources(parts)
        added = [PART_COLUMN, LABEL_COLUMN]
    return table, sources, origin, added


def held_table(rows, names, column, sources, following=None):
    """A table as the figures and the forms read it: its number of rows, the
    names of its columns, a function that gives the cells of a column, and
    the names of the files it was read from. The builder hands in the
    tables it holds, the check the tables it reads back from the report.
    `following` holds the columns that follow a choice for every row that
    can be chosen: {columns, start, cells: {key: {column: [cells]}}}."""
    return {"rows": rows, "names": list(names), "column": column,
            "sources": list(sources), "following": following}


def lesion_tiers(rule_files):
    """{label: tier} of the table of the single-gene lesions, where it was handed over."""
    path = (rule_files or {}).get(LESIONS)
    if path is None:
        return {}
    lines = [ln.split("\t") for ln in Path(path).read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    at = {name: n for n, name in enumerate(lines[0])}
    if not {"label", "tier"} <= set(at):
        raise BuildError(f"{Path(path).name}: no column label or tier")
    return {cells[at["label"]]: cells[at["tier"]] for cells in lines[1:]}


def derive_table(tid, cfg, source, words, wording, rule_files=None):
    """(names, {name: [cells]}) of a table made from another: `source` is
    the held table it is made from."""
    form = cfg.forms[tid]
    ranks = {column: {value: {"rank": style["rank"]} for value, style in of.items()}
             for column, of in cfg.styles.get(tid, {}).items()}
    try:
        return event_table.derive(
            {name: source["column"](name) for name in source["names"]},
            source["rows"], form["rules"], form["specs"], ranks, words,
            wording["no_page"], f"table {tid}", lesion_tiers(rule_files))
    except event_table.EventError as exc:
        raise BuildError(str(exc)) from exc


def index_rows(tid, cfg, entries, held, wording):
    """(names, {name: [cells]}) of a table that lists the pages of other
    tables: one row per page the report holds, in the order of those
    tables and then by file; the rows that open it, by the columns the
    rule names; the place of the first of them. A page that no row opens
    says so."""
    out = {name: [] for name in INDEX_OF_COLUMNS}
    for source, called, label_columns in cfg.form_of(tid)["index_of"]:
        entry, table = entries.get(source) or {}, held.get(source)
        if entry.get("status") != "built" or not entry.get("pages"):
            continue
        folder = entry["pages"]["folder"]
        if not folder.startswith(INDEX_FOLDER + "/"):
            raise BuildError(f"table {tid}: the pages of {source} are not under {INDEX_FOLDER}/")
        absent = [c for c in label_columns if c not in table["names"]]
        if absent:
            raise BuildError(f"table {tid}: table {source} has no column {', '.join(absent)} "
                             f"(index_of of report_forms.tsv)")
        words = set(cfg.words) | {""}
        labels = [table["column"](c) for c in label_columns]
        opened = {}
        for column, link in entry["links"].items():
            cells = table["column"](column)
            chromosome = table["column"](link["chromosome"]) if link["chromosome"] else None
            places = [table["column"](p) for p in link["positions"]]
            for r, page in enumerate(cells):
                if page and page != wording["no_page"]:
                    at = next((p[r] for p in places if table_view.to_number(p[r]) is not None), "")
                    name = " ".join(dict.fromkeys(c[r] for c in labels if c[r] not in words))
                    opened.setdefault(page, []).append(
                        (r, name or "not named", chromosome[r] if chromosome else "", at))
        for page in entry["pages"]["names"]:
            rows = opened.get(page, [])
            names = list(dict.fromkeys(name for _r, name, _c, _p in rows))
            said = "; ".join(names[:INDEX_NAMES])
            if len(names) > INDEX_NAMES:
                said += f"; and {len(names) - INDEX_NAMES} more"
            out["page"].append(f"{folder[len(INDEX_FOLDER) + 1:]}/{page}")
            out["page_of"].append(called)
            out["shows"].append(said or "no row of the table opens it")
            out["rows"].append(str(len({r for r, _n, _c, _p in rows})))
            out["chromosome"].append(rows[0][2] if rows and rows[0][2] else "not applicable")
            out["position"].append(rows[0][3] if rows and rows[0][3] else "not applicable")
            out["file"].append(page)
    return list(INDEX_OF_COLUMNS), out


def copies_here_of(cfg, regions, name, key=None):
    """{region: (copies, copies expected)} of a held table with the rule copies_here, for
    one row that can be chosen; without `key` as the table stands."""
    cells = regions["following"]["cells"][key] if key is not None else {n: regions["column"](n) for n in region_copies.COLUMNS}
    labels = regions["column"](cfg.form_of(name)["copy_state"]["label"]["column"])
    return dict(zip(labels, zip(cells["copies_here"], cells["copies_here_expected"])))


def region_words(wording):
    try:
        return region_copies.words_of(general_labels(wording))
    except region_copies.RegionError as exc:
        raise BuildError(str(exc)) from exc


@functools.lru_cache(maxsize=2)
def gene_places(model, exons):
    """{gene: [(chrom, start, end), ...]} on the reference of the segments: from the gene
    model of the panel, and, for a gene it does not hold, from its transcript."""
    held = {}
    if exons:
        for listed in event_drawings.Exons(exons).by_gene.values():
            for one in listed:
                held.setdefault(one.gene, []).append((one.chrom, one.start, one.end))
    if model:
        held.update({gene: [tuple(p) for p in listed] for gene, listed in drawings.read_regions(model).items()})
    return held


def places_of(rule_files):
    files = rule_files or {}
    return gene_places(files.get(GENE_MODEL), files.get(drawings.REFERENCES["t2t"]["exons"]))


def changes_table(cfg, form, inputs, held, groups, wording, key=None, rule_files=None):
    """(names, {name: [cells]}) of the table of the changes of copy number, as they
    read for the row the pipeline selected, or for `key`."""
    rule, name = form["changes_of"], form["copies_of"]
    here = copies_here_of(cfg, held[name], name, key) if name and name in held else None
    try:
        return change_table.make(inputs.get(rule["kind"], []), held.get(rule["table"]), groups, here,
                                 region_words(wording) if here is not None else None, places_of(rule_files),
                                 held.get(rule["verdicts"]) if rule["verdicts"] else None, change_table.read_names(cfg))
    except change_table.ChangeError as exc:
        raise BuildError(str(exc)) from exc


def said_of_use(cfg, tables):
    """{table: [words]}: what stands over a table of the tab on what its rows may be used
    for: the sentence of the asset table of the drawings where the description of the
    table holds it, and what the final report says beside its rows."""
    path, out = cfg.assets / drawings.RULES_FILE, {}
    research = drawings.read_rules(cfg.assets)["label"].get("tool_research", "") if path.is_file() else ""
    for table in tables:
        said = [research] if research and research in table["about"] else []
        for one in ((cfg.sheet or {}).get("cells", {}).get(table["id"], {}).get("beside") or []):
            words = "".join(p.get("text", "") for p in one["pieces"])
            said += [words] if words and words not in said else []
        if said and table["status"] == "built":
            out[table["id"]] = said
    return out


def tool_figures(cfg, inputs):
    """(the tables of tool_tables, the figures of the methylation tool of the case)."""
    try:
        return tool_pictures.figures_of(cfg, inputs)
    except report_config.ConfigError as exc:
        raise BuildError(str(exc)) from exc


def marrow_table(cfg, inputs):
    """(names, {name: [cells]}) of the table of the marrow panel of the methylation tool."""
    tables, figures = tool_figures(cfg, inputs)
    if tables is None:
        raise BuildError(f"panel_of of report_forms.tsv, and no {tool_tables.MARROW_FILE} among the asset tables")
    return tool_tables.marrow_table(tables, figures, drawings.read_rules(cfg.assets)["label"])


def shown_rows(tid, cfg, table, inputs):
    """(the table with the rows and the columns of the tool that the report shows, how many rows
    and which columns it leaves out): report_tool_rows.tsv. Without the file of figures a table
    that is held to one of its lists cannot be shown: None."""
    tables = tool_tables.read(cfg.assets)
    if tables is None or tid not in tables["rows"] and tid not in tables["columns"]:
        return table, 0, []
    figures = tool_figures(cfg, inputs)[1] if tool_tables.needs_figures(tables, tid) or tid in tables["columns"] else {}
    if figures is None and tool_tables.needs_figures(tables, tid):
        return None, 0, []
    try:
        table, left = tool_tables.shown(tables, tid, table, figures)
        table, away = tool_tables.shown_columns(tables, tid, table, figures)
        return table, left, away
    except report_config.ConfigError as exc:
        raise BuildError(str(exc)) from exc


def fit_columns(cfg, inputs):
    """Takes the columns of the methylation tool that this case does not show, and those of a
    step that does not run for its panel, out of the tables of `cfg`: what is listed, printed and
    asked for is then what is there."""
    facts_beside.without_file(cfg, inputs)
    facts_beside.start_on(cfg, inputs)
    tables, figures = tool_figures(cfg, inputs)
    for tid in (tables or {"columns": {}})["columns"]:
        if tid in cfg.columns:
            cfg.leave_out(tid, tool_tables.columns_left(tables, tid, figures))


def risk_of(cfg, inputs, rule_files, groups):
    """(the disease group of the sheet, the row of its words, the tables of the risk group)
    of a case, each None where there is none. Where the tables are not those of the sample's
    disease group, the column of their words is taken out of the tables of `cfg`."""
    try:
        group = disease_group.read(inputs, groups, None, general_labels(texts(cfg)))
        notes = None if group is None else disease_group.notes(cfg, group["name"])
        tables = risk_group.read(rule_files)
    except (disease_group.DiseaseGroupError, risk_group.RiskError, report_config.ConfigError) as exc:
        raise BuildError(str(exc)) from exc
    if not risk_group.applies(tables, group):
        tables = None
        for tid in cfg.columns:
            if any(c["column"] == risk_group.COLUMN for c in cfg.columns[tid]):
                cfg.leave_out(tid, [risk_group.COLUMN])
    elif notes is None:
        raise BuildError(f"{disease_group.FILE}: no row {group['name']}, for which the panel has rules of a risk group")
    return group, notes, tables


def risk_card(cfg, risk, held, entries, inputs, finds, wording):
    """The card of the risk group (risk_group.make), or None."""
    _group, notes, tables = risk
    if tables is None:
        return None
    labels = general_labels(wording)
    lacking = [n for n in risk_group.TEXTS if "risk_" + n not in labels]
    if lacking:
        raise BuildError("report_texts.tsv: no text label_risk_" + ", label_risk_".join(lacking))
    sheet = report_config.read_asset(inputs[disease_group.KIND][0], disease_group.COLUMNS)
    stated = {r["column"]: r["value"] for r in sheet if r["value"] != disease_group.NOT_STATED}
    when, measured = stated.get("timepoint", ""), stated.get(risk_group.MEASURED)
    if measured is not None and not 0 < (table_view.to_number(measured) or 0) <= 100:
        raise BuildError(f"the sample sheet: {risk_group.MEASURED} is a number above 0 up to 100")
    try:
        found = risk_group.Findings(tables, held, entries, {n: labels["risk_" + n] for n in risk_group.TEXTS}, cfg.words,
                                    (drawings.read_rules(cfg.assets) or {}).get("copies_within"), finds, table_view.to_number(measured or ""))
        return risk_group.make(tables, risk[0], notes, found, when)
    except (risk_group.RiskError, KeyError) as exc:
        raise BuildError(f"risk group: {exc}") from exc


def notes_of(cfg, inputs, of_group=None):
    """What stands beside the results: what a tool was given, what the methylation tool
    compared its values with, and what holds for the samples of a disease group."""
    notes = input_notes.given(cfg, inputs)
    if of_group is not None:
        notes["table"].setdefault(of_group["table"], []).append(of_group["table_words"])
    tables, figures = tool_figures(cfg, inputs)
    if figures:
        for tid, said in tool_tables.notes(tables, figures, drawings.read_rules(cfg.assets)["label"]).items():
            notes["table"].setdefault(tid, []).append(said)
    return notes


def panel_groups(cfg, rule_files):
    """The groups of the entries of the panel (gene_groups.read), held against
    the regions of the panel where their file was handed over; or None."""
    try:
        groups = gene_groups.read(cfg)
        files = drawings.REFERENCES["t2t"]["regions"]
        if groups is not None and files in rule_files:
            gene_groups.check_panel(groups, drawings.read_regions(rule_files[files]))
        return groups
    except gene_groups.GroupError as exc:
        raise BuildError(str(exc)) from exc


def panel_regions(rule_files):
    """The names of the regions of the panel, by the file of them; none without."""
    files = drawings.REFERENCES["t2t"]["regions"]
    return drawings.read_regions(rule_files[files]) if files in rule_files else {}


def partly_of(rule_files, groups):
    """The genes of the panel that cannot be read as a whole (partly_covered.read)."""
    try:
        return partly_covered.read(rule_files, groups)
    except partly_covered.PartlyCoveredError as exc:
        raise BuildError(str(exc)) from exc


def findings_of(cfg, groups, rule_files, held, entries):
    """The findings the tab of the genes sorts (gene_findings.make), or None."""
    try:
        return gene_findings.make(gene_findings.read(cfg), groups, panel_regions(rule_files), held, entries, cfg.form_of, cfg.words)
    except gene_findings.FindingError as exc:
        raise BuildError(str(exc)) from exc


def tablets_of(cfg):
    """The tablets of the outside services (service_tablets.read), or None."""
    try:
        return service_tablets.read(cfg)
    except service_tablets.TabletError as exc:
        raise BuildError(str(exc)) from exc


def tablet_cells(tid, cfg, table, inputs, tablets, wording, run_state):
    """The columns of service_tablets.py for a table: from the answers file of the case
    and the cells of the table, by the two tables of the blocks and of the tablets."""
    kind = cfg.form_of(tid)["tablets"]
    files = inputs.get(kind, [])
    try:
        blocks = service_blocks.read_blocks(cfg.files["service_blocks"])
        values = service_blocks.read_values(cfg.files["service_values"], blocks)
        answers = service_blocks.read_answers(files[0]) if files else None
        missing = (answers or {}).get("words", {}).get("missing", "")
        made = service_tablets.cells_of(tablets, tid, table, answers, service_blocks.Blocks(blocks, values, missing), cfg.words,
                                        "" if files else why_no_file([kind], cfg, wording, run_state))
    except (service_blocks.BlockError, service_tablets.TabletError) as exc:
        raise BuildError(f"table {tid}: {exc}") from exc
    return {name: [column_store.SCHEME.sub("", c) for c in cells] for name, cells in made.items()}


def transcript_cells(tid, rule, table, wording):
    """{column: [cells]}: the transcripts of consequence and description where they differ."""
    lacking = [c for c in [rule["change"]] + [c for _n, listed in rule["columns"] for c in listed] if c not in table.names]
    if lacking:
        raise BuildError(f"table {tid}: no column {', '.join(lacking)} (other_transcript of report_forms.tsv)")
    if "other_transcript" not in wording:
        raise BuildError("report_texts.tsv: no text other_transcript")
    return transcript_notes.make(rule, table, wording["other_transcript"])


def bar_of(cfg, groups, entries):
    """The filters above the tables of two tabs (filter_bar.read), or None."""
    try:
        bar = filter_bar.read(cfg)
        if bar is not None:
            filter_bar.check(bar, groups, entries)
        return bar
    except (filter_bar.BarError, report_config.ConfigError) as exc:
        raise BuildError(str(exc)) from exc


def group_of(inputs, groups, bar, labels):
    """The disease group the sample sheet names (disease_group.read), or None."""
    try:
        return disease_group.read(inputs, groups, bar, labels)
    except disease_group.DiseaseGroupError as exc:
        raise BuildError(str(exc)) from exc


def drug_groups_of(cfg, held):
    """The groups of drugs of the tab of the pharmacogenomic entries, or None."""
    try:
        return drug_groups.make(cfg, held)
    except drug_groups.DrugGroupError as exc:
        raise BuildError(str(exc)) from exc


def drivers_table(cfg, form, held, groups, rule_files):
    """(names, {name: [cells]}) of the table of the drivers; without the groups,
    the segments, the bands or the regions of the panel it has no row. Their copies are
    those of their region where a table of the report says them (rule copies_here)."""
    rule, files = form["drivers_of"], drawings.REFERENCES["hg38"]
    segments = held.get(rule["table"])
    if groups is None or segments is None or any(files[k] not in rule_files for k in ("bands", "regions")):
        return list(gene_groups.DRIVER_COLUMNS), {n: [] for n in gene_groups.DRIVER_COLUMNS}
    bands = drawings.read_bands(rule_files[files["bands"]])
    regions = drawings.read_regions(rule_files[files["regions"]], {c["name"] for c in bands})
    said = next(({key: copies_here_of(cfg, table, name, key) for key in table["following"]["cells"]}
                 for name, table in held.items() if cfg.form_of(name)["copies_here"] and table["following"]), {})
    return gene_groups.drivers(groups, regions, bands, segments, held.get(rule["changes"]),
                               lambda key, region: said.get(key, {}).get(region, (None,))[0])


def final_copies(cfg, inputs, rule_files):
    """What the final report says and draws of each hypothesis of the copy
    number fit, from the karyotype records the table of the changes is made
    from; None where the page has no such part."""
    kinds = [f["changes_of"]["kind"] for f in cfg.forms.values() if f["changes_of"]]
    if not cfg.sheet or not kinds:
        return None
    rules, files = drawings.read_rules(cfg.assets), rule_files or {}
    on = {name: drawings.read_bands(files[of["bands"]]) if of["bands"] in files else None for name, of in drawings.REFERENCES.items()}
    try:
        return final_sheet.copies(cfg.sheet, inputs.get(kinds[0], []),
                                  on["hg38"], rules, on["t2t"])
    except (KeyError, ValueError) as exc:
        raise BuildError(f"the karyotype records of the final report cannot be read: {exc!r}") from exc


def final_sizes(cfg):
    """The sizes of a drawing of the final report, in percent of the width of the page
    (report_drawing_rules.tsv): {choices, least, step, of: {drawing: the size it starts with}, words: points}."""
    rules = drawings.read_rules(cfg.assets) or {}
    return {"choices": rules.get("final_sizes") or [100], "least": rules.get("final_size_least") or 100, "step": rules.get("final_size_step") or 1,
            "of": rules.get("final_size") or {}, "words": rules.get("final_words") or 0}


def marked_thousands(text):
    """A text with the marks of the thousands in its whole numbers of five
    digits and more; the cell itself is not changed."""
    return re.sub(r"(?<![\w.,:-])\d{4,}(?![\w,:-]|\.\d)", lambda m: f"{int(m.group()):,}", str(text))


def report_values(manifest):
    """What an item of the Overview may state of the report itself."""
    return {"build": manifest["build"], "builder": manifest["builder"], "case": manifest["case"], "panel": manifest["panel"],
            "igv.js": manifest["viewer"]["version"]}


def figure(expression, tid, cfg, held, stated, words, where):
    """One figure of a form (stat:NAME of assets/report_forms.tsv), as
    text."""
    kind, _, rest = expression.strip().partition(" ")
    rest = rest.strip()
    not_a_value = set(words) | {""}
    known = {t["id"] for t in cfg.tables}

    def other(name):
        if name not in known:
            raise BuildError(f"{where}: no table {name} in report_tables.tsv")
        return held.get(name)

    def cells_of(text):
        name, dot, column = text.partition(".")
        table = other(name)
        if not dot or not column:
            raise BuildError(f"{where}: TABLE.COLUMN, not {text!r}")
        if table is None:
            return None
        if column not in table["names"]:
            raise BuildError(f"{where}: table {name} has no column {column}")
        return table["column"](column)

    def meeting(condition):
        filters = report_config.parse_filter(condition, where)
        own, rows = held[tid], list(range(held[tid]["rows"]))
        for column, filt in filters.items():
            if column not in own["names"]:
                raise BuildError(f"{where}: no column {column}")
            cells = own["column"](column)
            rows = [r for r in rows if table_view.passes(filt, cells[r])]
        return rows

    if kind == "rows":
        table = other(rest)
        return NOT_RUN if table is None else str(table["rows"])
    if kind == "distinct":
        cells = cells_of(rest)
        return NOT_RUN if cells is None else \
            str(len({c for c in cells if c not in not_a_value}))
    if kind == "tokens":
        cells = cells_of(rest)
        if cells is None:
            return NOT_RUN
        seen = []
        for cell in dict.fromkeys(cells):
            for token in (t.strip() for t in cell.split(",")):
                if token not in not_a_value and token not in seen:
                    seen.append(token)
        return ", ".join(seen) or NONE
    if kind == "source":
        table = other(rest)
        return NOT_RUN if table is None else ", ".join(table["sources"])
    if kind == "stated":
        return stated.get(rest, NOT_STATED)
    if kind == "count":
        return str(len(meeting(rest)))
    if kind == "cell":
        place, word, condition = (p.strip() for p in rest.partition(" where "))
        filters = report_config.parse_filter(condition, where) if word else {}
        cells = cells_of(place)
        if not filters:
            raise BuildError(f"{where}: cell TABLE.COLUMN where CONDITION, not {rest!r}")
        if cells is None:
            return NOT_RUN
        tests = [(cells_of(f"{place.partition('.')[0]}.{column}"), filt) for column, filt in filters.items()]
        met = [cell for r, cell in enumerate(cells) if all(table_view.passes(filt, of[r]) for of, filt in tests)]
        if len(met) != 1:
            raise BuildError(f"{where}: {len(met)} rows meet {condition!r}, one is needed")
        return met[0]
    if kind == "names":
        column, word, condition = rest.partition(" where ")
        column, _with, beside = (p.strip() for p in column.partition(" with "))
        besides = [c.strip() for c in beside.split("|")] if beside else []
        if not word or any(c not in held[tid]["names"] for c in [column] + besides):
            raise BuildError(f"{where}: names COLUMN [with COLUMN|COLUMN] where CONDITION, with "
                             f"columns of the table: {rest!r}")
        cells = held[tid]["column"](column)
        said = [" ".join(c for c in of if c not in not_a_value) for of in zip(*(held[tid]["column"](c) for c in besides))] or [""] * len(cells)
        seen = list(dict.fromkeys(cells[r] + (f" ({said[r]})" if said[r] else "")
                                  for r in meeting(condition) if cells[r] not in not_a_value))
        return ", ".join(seen) or NONE
    if kind == "groups":
        made = [name for name, how in cfg.forms[tid]["specs"]
                if event_table.parse_how(how)[0] == "group"]
        if not rest.isdigit() or not made:
            raise BuildError(f"{where}: groups N, on a table with a column "
                             f"made with group: {rest!r}")
        sizes = {}
        for cell in held[tid]["column"](made[0]):
            if cell not in not_a_value:
                sizes[cell] = sizes.get(cell, 0) + 1
        return str(sum(1 for n in sizes.values() if n >= int(rest)))
    raise BuildError(f"{where}: no figure {kind!r}")


def fill(wording, figures, where):
    """The wording with its figures: every name in braces is a figure.
    Words in square brackets are left out when every figure named in them
    is 0, so that a wording can count what is not shown without saying
    "and 0 more"."""
    def one(found):
        if found.group(1) not in figures:
            raise BuildError(f"{where}: no figure {found.group(1)} "
                             f"(stat:{found.group(1)} of report_forms.tsv)")
        return figures[found.group(1)]

    out, at = [], 0
    for found in BRACKETS.finditer(wording):
        out.append(BRACES.sub(one, wording[at:found.start()]))
        names = BRACES.findall(found.group(1))
        if not names:
            raise BuildError(f"{where}: square brackets that name no figure: "
                             f"{found.group(0)!r}")
        words = BRACES.sub(one, found.group(1))
        if any(figures[name] != "0" for name in names):
            out.append(words)
        at = found.end()
    out.append(BRACES.sub(one, wording[at:]))
    return "".join(out)


def said_once(cells):
    """The texts of a column, each once, in the order of the rows; a cell that states nothing says nothing."""
    return [text for text in dict.fromkeys(cells) if text not in (NONE, "not assessed")]


def remarks_of(tid, form, names):
    """{column: [the columns whose words stand beneath its cells]}: the rule remarks of a
    table, without the columns the table does not have."""
    absent = [column for column in form["remarks"] if column not in names]
    if absent:
        raise BuildError(f"table {tid}: no column {', '.join(absent)} (remarks of report_forms.tsv)")
    kept = {column: [n for n in listed if n in names] for column, listed in form["remarks"].items()}
    return {column: listed for column, listed in kept.items() if listed}


def remarked(columns, remarks):
    """The columns with those that have to be read with them."""
    return list(dict.fromkeys(columns + [n for column in columns for n in remarks.get(column, [])]))


def form_entry(tid, cfg, held, stated, words, general):
    """What the page needs to show a table: its figures, its wording with
    the figures filled in, its controls, its words and how its values are
    drawn; for a table shown as events its cells as well. `general` holds
    the words every table has (general_labels); a table's own label of the
    same name stands in its place."""
    form = cfg.form_of(tid)
    where = f"table {tid}"
    figures = {name: figure(expression, tid, cfg, held, stated, words,
                            f"{where}, stat:{name}")
               for name, expression in form["stats"].items()}
    texts = form["texts"]
    controls = facts_beside.counted(form["controls"], lambda name: held[tid]["column"](name), held[tid]["rows"])

    def part(name):
        return [(n, w) for _order, n, w in texts.get(name, [])]

    entry = {"shape": form["shape"], "folded": form["folded"],
             "made_from": form["made_from"], "figures": figures,
             "cards": [{"label": name, "value": fill(w, figures, f"{where}, card {name}")}
                       for name, w in part("card")]}
    if form["folded"]:
        folded = dict(part("folded"))
        entry["line"] = fill(folded["line"], figures, f"{where}, folded")
        # the words of a button that unfolds it, and of the same button when
        # it is open; a table without them has the line alone
        entry["button"] = [folded["show"], folded["hide"]] if "show" in folded and "hide" in folded else None
    entry.update(findings=form["findings"], excluded_columns=form["excluded_columns"],
                 remarks=remarks_of(tid, form, held[tid]["names"]))
    if form["said_once"] and form["said_once"] in held[tid]["names"]:
        entry["said_once"] = said_once(held[tid]["column"](form["said_once"]))
    if form["shape"] != "events":
        labels = dict(general)
        labels.update(dict(part("label")))
        browser = form["shape"] == "browser"
        # A browser carries the cells its final report prints, and what its
        # lines, marks, links and buttons read; a grid has no cells.
        if browser:
            of_table = held[tid]["names"]
            told = service_tablets.ADDED[0] in of_table
            entry["browser"] = dict(form["browser"], columns=remarked(report_config.browser_columns(form["browser"]), entry["remarks"])
                                    + (list(service_tablets.ADDED[:2]) if told else []),
                                    entries=gene_findings.ENTRIES_COLUMN if gene_findings.ENTRIES_COLUMN in of_table else None,
                                    tablets={"column": service_tablets.ADDED[0], "sort": service_tablets.ADDED[1]} if told else None)
        entry.update(controls=controls, labels=labels,
                     detail=form["detail"],
                     cells=form["cells"] if browser
                     else {name: [] for name in ("row", "record")},
                     styles=cfg.styles.get(tid, {}),
                     choice={"column": form["choice"]["column"],
                             "lines": form["choice"]["lines"],
                             "cards": form["choice"]["cards"]}
                     if form["choice"] else None,
                     follows=form["follows"], nothing=labels["no_filter"],
                     file_links=form["file_links"])
        if part("header"):
            entry["header"] = marked_thousands(fill(part("header")[0][1], figures, f"{where}, header"))
        return entry
    source = form["made_from"] or tid
    made = {}
    for name, how in form["specs"]:
        made.setdefault(event_table.parse_how(how)[0], name)
    entry.update(
        rows_drawn=form["rows_drawn"],
        header=fill(part("header")[0][1], figures, f"{where}, header"),
        read=[[name, w] for name, w in part("read")],
        titles=dict(part("title")), labels=dict(part("label")),
        units=dict(part("unit")), before=dict(part("before")),
        cells=form["cells"], controls=controls,
        column_key=[[c["heading"], c["about"]] for c in form["cells"]["row"]],
        detail_key=[[c["label"], c["column"], c["meaning"]]
                    for c in cfg.columns[source]],
        styles=cfg.styles.get(tid, {}),
        record_styles=cfg.styles.get(source, {}) if form["made_from"] else {},
        columns={"group": made.get("group"), "group_size": made.get("group_size"),
                 "rows": made.get("rows"), "sides": made.get("record_sides")},
        nothing=form["rules"].get("nothing", NOT_STATED))
    return entry


def choice_start(tid, cfg, table, inputs):
    """{start, by} of a table on which the reader chooses a row: the key of
    the row the page starts on, and what named it. The row is the one the
    pipeline's own file names (KIND.COLUMN of the rule choice_start); where
    no file of that kind was given, the one row that holds the value the
    rule states."""
    choice = cfg.form_of(tid)["choice"]
    keys = table.column(choice["column"])
    given = inputs.get(choice["kind"], [])
    if given:
        if len(given) != 1:
            raise BuildError(f"table {tid}: {len(given)} files of kind "
                             f"{choice['kind']}; the row the page starts on is "
                             f"named by one")
        named = column_store.read_source(given[0])
        if choice["kind_column"] not in named.names or named.rows != 1:
            raise BuildError(f"table {tid}: {given[0].name} is not one row with "
                             f"a column {choice['kind_column']}")
        start = named.cell(choice["kind_column"], 0)
        by = f"{given[0].name}, {choice['kind_column']}"
        if start not in keys:
            raise BuildError(f"table {tid}: {by} names {start!r}, which is not "
                             f"a row of the table")
        return {"start": start, "by": by}
    if choice["else_column"] not in table.names:
        raise BuildError(f"table {tid}: no column {choice['else_column']} "
                         f"(choice_start of report_forms.tsv)")
    marked = [keys[r] for r, cell in enumerate(table.column(choice["else_column"]))
              if cell == choice["else_value"]]
    if len(marked) != 1:
        raise BuildError(f"table {tid}: {len(marked)} rows hold "
                         f"{choice['else_column']} = {choice['else_value']}; the "
                         f"page starts on one")
    return {"start": marked[0],
            "by": f"{choice['else_column']} = {choice['else_value']}"}


def row_pictures(tid, cfg, table, inputs, case):
    """{column, kind, files: {cell: file name}} of a table whose rows have
    pictures: the picture of a row is the file of the kind whose name holds
    the row's cell where the path of the kind has its *. A picture that
    belongs to no row stops the builder; a row without one has none. The
    step can write rows apart that could not be read (the kind after `or`):
    a picture of one of them is left out, as its row is."""
    rule = cfg.form_of(tid)["pictures"]
    if rule["column"] not in table.names:
        raise BuildError(f"table {tid}: no column {rule['column']} (pictures "
                         f"of report_forms.tsv)")
    cells, apart = set(table.column(rule["column"])), set()
    for path in inputs.get(rule.get("apart"), []):
        with open(path, encoding="utf-8", newline="") as lines:
            apart |= {row.get(rule["column"]) for row in
                      csv.DictReader((x for x in lines if not x.startswith("#")), delimiter="\t")}
    files = {}
    for path in inputs.get(rule["kind"], []):
        label = source_label(cfg, rule["kind"], case, path.name)
        if label in files:
            raise BuildError(f"table {tid}: two pictures for {label!r}")
        if label not in cells and label in apart:
            continue
        if label not in cells:
            raise BuildError(f"table {tid}: the picture {path.name} belongs to "
                             f"no row (no {rule['column']} {label!r})")
        files[label] = path.name
    return {"column": rule["column"], "kind": rule["kind"],
            "folder": f"{PICTURES}/{tid}", "files": dict(sorted(files.items()))}


def row_blocks(tid, cfg, table, inputs, labels, reason=None):
    """What the outside services said of each row of a table that has such
    blocks (rule blocks of report_forms.tsv): {kind, id, services, key,
    given, reason, missing, cells}. `cells` is {service: [the block of
    each row, as JSON]}; the builder writes them as the columns of a table
    of their own and keeps the rest in the manifest. `missing` is the word
    the answers file writes where a service gave no value: from such a
    line the page draws no link and fills no tier.

    The blocks are drawn from the answers file of the case by the two
    asset tables (service_blocks.py). The key of a row is the cells of the
    columns the answers file names, joined by a colon. An entry of the
    file that belongs to no row, or a row without an entry, stops the
    builder. A report that was handed no answers file says so in every
    block, with `reason`: why the run wrote none."""
    rule = cfg.form_of(tid)["blocks"]
    files = inputs.get(rule["kind"], [])
    if len(files) > 1:
        raise BuildError(f"table {tid}: {len(files)} files of the kind "
                         f"{rule['kind']}; a case has one")
    try:
        blocks = service_blocks.read_blocks(cfg.files["service_blocks"])
        values = service_blocks.read_values(cfg.files["service_values"], blocks)
        held = service_blocks.read_answers(files[0]) if files else None
    except service_blocks.BlockError as exc:
        raise BuildError(f"table {tid}: {exc}") from exc
    rows = len(table.column(table.names[0])) if table.names else 0

    def cell(block):
        return column_store.SCHEME.sub("", json.dumps(
            block, ensure_ascii=True, sort_keys=True, separators=(",", ":")))

    if held is None:
        services = list(blocks)
        cells = {service: [cell({"heading": blocks[service][0]["label"],
                                 "state": labels["blocks_not_assessed"],
                                 "note": reason or "", "rows": []})] * rows
                 for service in services}
        return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,
                "key": [], "given": False, "reason": reason or "", "missing": "",
                "cells": cells}
    services = [s["service"] for s in held["services"]]
    words = held.get("words") or {}
    absent = [c for c in held["key_columns"] if c not in table.names]
    if absent or not isinstance(words.get("answer"), str) \
            or not isinstance(words.get("missing"), str):
        raise BuildError(f"table {tid}: the answers file {files[0].name} names "
                         f"key columns the table does not have "
                         f"({', '.join(absent)}), or not its words")
    columns = [table.column(c) for c in held["key_columns"]]
    keys = [":".join(column[r] for column in columns) for r in range(rows)]
    stray = sorted(set(held["variants"]) - set(keys))
    lacking = sorted(set(keys) - set(held["variants"]))
    if stray or lacking:
        raise BuildError(f"table {tid}: the answers file {files[0].name} holds "
                         f"{len(stray)} entry(ies) that belong to no row and "
                         f"lacks {len(lacking)} row(s) (first: "
                         f"{(stray + lacking)[0]})")
    draw = service_blocks.Blocks(blocks, values, words["missing"])
    try:
        drawn = {key: {service: cell(draw.block(service, entries[service],
                                                words["answer"]))
                       for service in services}
                 for key, entries in held["variants"].items()}
    except service_blocks.BlockError as exc:
        raise BuildError(f"table {tid}: {exc}") from exc
    cells = {service: [drawn[key][service] for key in keys] for service in services}
    return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,
            "key": list(held["key_columns"]), "given": True, "reason": "",
            "missing": words["missing"], "cells": cells}


def browser_problems(tid, cfg, table_names, key, final, following):
    """What stops a table from being drawn as a browser, as a list of
    sentences: a column its cards, marks, links, buttons, controls or sorts
    read is not a column of the table, follows a choice (a card is drawn
    once) or is held by row only; a column that is held by row only is a
    key column or printed in the final report; a mark that stands in a cell
    of the final report reads a column that is not printed in it; the page
    of a card is not a link column; the tier or a link reads a row of the
    block of a service that the block table does not have."""
    form = cfg.form_of(tid)
    browser = form["browser"]
    by_row = browser["rows_only"]
    read = set(report_config.browser_columns(browser))
    read |= {s["column"] for entry in browser["sorts"] for s in entry["sort"]}
    for control in form["controls"]:
        read |= {control["column"]} if control["kind"] != "show" else \
            {c for b in control["buttons"] for c in b["filters"]}
    problems = [f"the browser reads column {n}, which the table does not have"
                for n in sorted(read) if n not in table_names]
    problems += [f"the browser reads column {n}, which follows a choice; a card "
                 f"is drawn once" for n in sorted(read & set(following))]
    problems += [f"column {n} is held by row only (rows_only) and a card, a "
                 f"control or a sort reads it" for n in by_row if n in read]
    problems += [f"column {n} is held by row only (rows_only) and is a key "
                 f"column or printed in the final report"
                 for n in by_row if n in key or n in final]
    problems += [f"rows_only: no column {n}" for n in by_row if n not in table_names]
    problems += [f"rows_only: column {n} follows a choice" for n in by_row
                 if n in following]
    if browser["transcripts"] and browser["transcripts"] not in table_names:
        problems.append(f"transcripts: no column {browser['transcripts']}")
    page = browser["card"]["page"]
    if page and page not in {c["column"] for c in cfg.columns[tid] if c["link"]}:
        problems.append(f"card_page: {page} is not a column with a link "
                        f"(report_columns.tsv)")
    printed = {c["cell"] for part in ("row", "excluded") for c in form["cells"][part]}
    for mark in browser["marks"]:
        if not printed & set(mark["places"]):
            continue
        problems += [f"mark {mark['name']} stands in a cell of the final report "
                     f"and reads column {n}, which is not printed in it"
                     for n in [mark["test"]["column"]] + mark["columns"]
                     if n not in final]
    wanted = [dict(browser["tier"], of="tier_from")] if browser["tier"] else []
    wanted += [dict(b, of=f"the link {link['label']}")
               for link in browser["links"] for b in link["blocks"]]
    if wanted:
        try:
            blocks = service_blocks.read_blocks(cfg.files["service_blocks"])
        except service_blocks.BlockError as exc:
            raise BuildError(f"table {tid}: {exc}") from exc
        problems += [f"{b['of']}: the block of {b['service']} has no row "
                     f"{b['label']!r} (report_service_blocks.tsv)" for b in wanted
                     if b["label"] not in {r["label"] for r in
                                           blocks.get(b["service"], [])[1:]}]
    return problems


def read_rule_files(items):
    """{name: path} of the rules files handed to the builder."""
    out = {}
    for item in items or []:
        name, equals, path = item.partition("=")
        if not equals or not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name in out:
            raise BuildError(f"--rule-file {item!r}: NAME=PATH, each name once")
        if not Path(path).is_file():
            raise BuildError(f"--rule-file {name}: not a file: {path}")
        out[name] = Path(path)
    return out


def followed_columns(spec, cfg, table, keys, inputs, case, rule_files, wording, held=None, groups=None):
    """The columns of a table that follow the row chosen in another table
    (rule copy_state), worked out: {columns, start, cells: {key: {column:
    [cells]}}}. `keys` holds the rows that can be chosen, in the order of
    that table; it is None where that table was not built, and the cells
    are then those of the one key None: the pipeline's words for a case
    without a result. The check of a built report works them out again
    through this function, from the table as the page holds it. The copies of
    a table of changes (rule copies_of) are read from the table of the regions
    in `held`."""
    tid = spec["id"]
    form = cfg.form_of(tid)
    if form["copies_of"]:
        regions = (held or {}).get(form["copies_of"]) or {}
        keys = list((regions.get("following") or {}).get("cells") or [None])
        cells = {key: changes_table(cfg, form, inputs, held, groups, wording, key, rule_files)[1] for key in keys}
        return {"columns": list(MOVING), "start": (regions.get("following") or {}).get("start"),
                "cells": {key: {n: of[n] for n in MOVING} for key, of in cells.items()}}
    rule, reading = form["copy_state"], None
    if form["copies_here"]:
        try:
            limits = drawings.read_rules(cfg.assets)
        except drawings.DrawingError as exc:
            raise BuildError(str(exc)) from exc
        if limits is None:
            raise BuildError(f"table {tid}: the rule copies_here needs {drawings.RULES_FILE}")
        words_ = region_words(wording)

        def reading(table, where=None, state=None, karyotype=None):
            return region_copies.cells(form["copies_here"], words_, limits["copies_within"], limits["call"], table, where, state, karyotype)
    of = rule["table"]
    absent = [n for n in follow_columns.needed_files(rule) if n not in rule_files]
    if absent:
        raise BuildError(f"table {tid}: its columns follow the row chosen in "
                         f"{of}, and the rules file {', '.join(absent)} was not "
                         f"handed over (--rule-file)")
    read = [rule["label"]["column"]] if rule["label"] else list(rule["position"].values())
    for column in read + list((rule["measured"] or {}).values()):
        if column not in table.names:
            raise BuildError(f"table {tid}: no column {column} (copy_state of "
                             f"report_forms.tsv)")
    try:
        if keys is None:
            names, cells = follow_columns.not_assessed(rule, table.rows, rule_files)
            if reading:
                cells.update(reading(table))
                names = names + list(region_copies.COLUMNS)
            return {"columns": names, "start": None, "cells": {None: cells}}
        choice = cfg.form_of(of)["choice"]
        found = follow_columns.compute(
            rule, cfg.form_of(of)["copy_state_files"], choice, table, keys, inputs,
            case, lambda kind, name: source_label(cfg, kind, case, name), rule_files,
            dict(general_labels(wording), **{
                name: text for _order, name, text
                in cfg.form_of(of)["texts"].get("label", [])})[CHOSEN_IN_REPORT], reading)
    except follow_columns.FollowError as exc:
        raise BuildError(f"table {tid}: {exc}") from exc
    if any(n in spec["key"] for n in found["names"]):
        raise BuildError(f"table {tid}: a column that follows a choice is a key "
                         f"column of the table")
    return {"columns": found["names"], "start": found["start"], "cells": found["cells"]}


def follow_table(spec, cfg, table, made, inputs, case, rule_files, wording, added, groups=None):
    """Completes a table whose columns follow the row chosen in another
    table and returns {table, columns, start, cells}, or None where that
    table was not built.

    Where the source holds the columns, the cells worked out for the row
    the pipeline selected have to be the cells of the source. Where it
    does not, the table gains them, as they read for that row; where the
    other table was not built, in the pipeline's words for a case without
    a result."""
    tid, own = spec["id"], cfg.form_of(spec["id"])
    rule = own["copy_state"] or cfg.form_of(own["copies_of"])["copy_state"]
    of = rule["table"]
    keys = made[of][1]["column"](cfg.form_of(of)["choice"]["column"]) \
        if of in made else None
    found = followed_columns(spec, cfg, table, keys, inputs, case, rule_files, wording,
                             {t: h for t, (_e, h) in made.items()}, groups)
    every, start = found["columns"], found["start"]
    cells = found["cells"][start]
    names = [n for n in every if n not in region_copies.COLUMNS]
    held = [n for n in names if n in table.names]
    if held and len(held) != len(names):
        raise BuildError(f"table {tid}: its source holds {', '.join(held)} and not "
                         f"the other columns of the copy state")
    if held and keys is not None:
        differ = [n for n in names if table.column(n) != cells[n]]
        if differ:
            raise BuildError(
                f"table {tid}: column {', '.join(differ)}, worked out for "
                f"{start!r}, the row the pipeline selected, is not the column of "
                f"the source: the builder and the step of the pipeline did not "
                f"read the same rules or the same files")
    if not held:
        if rule["after"] and rule["after"] not in table.names:
            raise BuildError(f"table {tid}: no column {rule['after']} (copy_state "
                             f"of report_forms.tsv)")
        at = table.names.index(rule["after"]) + 1 if rule["after"] else len(table.names)
        for n, name in enumerate(names):
            table.add_column(name, cells[name], at + n)
        added.extend(names)
    for name in every:          # the copies of the region: the builder's own columns
        if name not in names:
            table.add_column(name, cells[name])
            added.append(name)
    if keys is None or start is None:
        return None
    return {"table": of, "columns": every, "start": start, "cells": found["cells"]}


def check_form_columns(tid, cfg, table_names, source_names, final, key=(),
                       following=()):
    """The columns the form of a table reads are there: the cells of a row
    read columns of the table, each printed in the final report, and so do
    the cells of an excluded row; the cells of a record read columns of the
    table it is made from; a control filters a column of the table; the
    lines of a choice are columns. A table shown as a browser has the
    columns its cards read (browser_problems); `key` is the key of the
    table and `following` its columns that follow a choice."""
    form = cfg.form_of(tid)
    problems = []
    for part in ("row", "excluded"):
        for cell in form["cells"][part]:
            names = cell["columns"] + ([cell["sort"]["column"]] if cell["sort"] else [])
            problems += [f"cell {cell['cell']}: no column {n}" for n in names
                         if n not in table_names]
            problems += [f"cell {cell['cell']}: column {n} is not printed in the "
                         f"final report (final_report of report_columns.tsv)"
                         for n in cell["columns"]
                         if n in table_names and n not in final]
    if form["shape"] == "browser":
        problems += browser_problems(tid, cfg, table_names, key, final, following)
    for cell in form["cells"]["record"]:
        for pattern in cell["columns"]:
            ends = event_table.ENDS if "?" in pattern else ("",)
            for end in ends:
                name = pattern.replace("?", end)
                if name not in source_names:
                    problems.append(f"record cell {cell['cell']}: the table it is "
                                    f"made from has no column {name}")
    for control in form["controls"]:
        names = [control["column"]] if control["kind"] != "show" else \
            sorted({c for b in control["buttons"] for c in b["filters"]})
        problems += [f"control {control['name']}: no column {n}" for n in names
                     if n not in table_names]
    if form["choice"]:
        problems += [f"choice: no column {n}"
                     for n in form["choice"]["lines"] + form["choice"]["cards"]
                     if n not in table_names]
    for link in (c["link"] for c in cfg.columns[tid]
                 if c["link"] and c["final"] and form["shape"] == "events"):
        problems += [f"a link in the final report needs column {n} in it"
                     for n in report_config.locus_columns(link)
                     if n not in final]
    if problems:
        raise BuildError(f"table {tid}: its form cannot be drawn: "
                         + "; ".join(problems))


def build_table(spec, cfg, inputs, case, out, viewer, words, wording, made=None,
                rule_files=None, run_state=None, groups=None, tablets=None, partly=(), risk=None):
    """Writes one table and returns its entry of the manifest. `made` holds
    the tables written so far, {id: (entry, held table)}; a table that is
    made from another reads that table there, and so does a table whose
    columns follow the row chosen in another."""
    made = {} if made is None else made
    tid = spec["id"]
    form = cfg.form_of(tid)
    entry = {"id": tid, "tab": spec["tab"], "title": spec["title"],
             "order": spec["order"], "about": spec["about"],
             "how_to_read": spec["how_to_read"], "kinds": spec["kinds"]}
    files = [(kind, path) for kind in spec["kinds"]
             for path in inputs.get(kind, [])]
    if not files:
        entry.update(status="not run",
                     reason=why_no_file(spec["kinds"], cfg, wording, run_state))
        return entry
    # A table read from several kinds of file, some of which were not
    # given: it is built from the others, and says which part it lacks and
    # why. A table made from another leaves that to the table it is made
    # from.
    entry["absent"] = [] if form.get("made_from") else [
        {"kind": kind, "reason": why_no_file([kind], cfg, wording, run_state)}
        for kind in spec["kinds"] if not inputs.get(kind)]

    listed = cfg.columns[tid]
    links = {c["column"]: c["link"] for c in listed if c["link"]}
    pages, index = {}, {}
    pages_folder = spec["pages"][0] if spec["pages"] else None
    source_names = None
    if form.get("made_from"):
        # A table made from another: its rows are worked out from the cells
        # of that table; its links lead to that table's pages.
        source_entry, source = made[form["made_from"]]
        names, cells = derive_table(tid, cfg, source, words, wording, rule_files)
        table = column_store.ColumnTable(names)
        for r in range(len(cells[names[0]]) if names else 0):
            table.add_row([cells[name][r] for name in names])
        sources, origin, added = source_entry["sources"], [], list(names)
        source_names = source["names"]
        if source_entry["pages"]:
            pages_folder = source_entry["pages"]["folder"]
            pages = {name: () for name in source_entry["pages"]["names"]}
        entry["made_from"] = form["made_from"]
    elif form["changes_of"]:
        # The changes of copy number, from the records of the hypotheses and
        # the table of segments of the report.
        names, cells = changes_table(cfg, form, inputs, {t: h for t, (_e, h) in made.items()}, groups, wording, None, rule_files)
        table = column_store.table_of(names, cells, len(cells[names[0]]))
        sources = [{"kind": kind, "file": path.name, "rows": 0, "columns": [],
                    "sha256": column_store.sha256_file(path)} for kind, path in files]
        origin, added = [], list(names)
        entry["changes_of"] = form["changes_of"]["table"]
    elif form["panel_of"]:
        # The lines of the marrow panel, from the file of figures of the tool.
        names, cells = marrow_table(cfg, inputs)
        table = column_store.table_of(names, cells, len(cells[names[0]]))
        sources = [{"kind": kind, "file": path.name, "rows": 0, "columns": [],
                    "sha256": column_store.sha256_file(path)} for kind, path in files]
        origin, added = [], list(names)
        entry["panel_of"] = form["panel_of"]
    elif form["drivers_of"]:
        # The genes marked for a loss or a gain in the segments of the report.
        names, cells = drivers_table(cfg, form, {t: h for t, (_e, h) in made.items()}, groups, rule_files or {})
        table = column_store.table_of(names, cells, len(cells[names[0]]))
        sources, origin, added = [], [], list(names)
        entry["drivers_of"] = form["drivers_of"]["table"]
    elif form["index_of"]:
        # A table that lists the pages of other tables: no source of its own.
        names, cells = index_rows(tid, cfg, {t: e for t, (e, _h) in made.items()},
                                  {t: h for t, (_e, h) in made.items()}, wording)
        table = column_store.table_of(names, cells, len(cells[names[0]]))
        sources, origin, added = [], [], list(names)
        pages_folder, pages = INDEX_FOLDER, {name: () for name in cells["page"]}
        entry["index_of"] = [source for source, _name, _columns in form["index_of"]]
    else:
        table, sources, origin, added = source_table(spec, cfg, files, case)
        table, left, away = shown_rows(tid, cfg, table, inputs)
        if table is None:
            entry.update(status="not run", reason=why_no_file([tool_pictures.SOURCE], cfg, wording, run_state))
            return entry
        if left:
            entry["rows_not_shown"] = left
        if away:
            entry["columns_not_shown"] = away
        added += [n for n in table.names if n not in added and n not in {c for s in sources for c in s["columns"]}]
    if spec["pages"]:
        folder = spec["pages"][0]
        given = [path for kind in report_config.page_kinds(spec["pages"])
                 for path in inputs.get(kind, [])]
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
    if form["entries_by"] and gene_findings.ENTRIES_COLUMN not in table.names:
        rule = form["entries_by"]
        lacking = [c for c in rule["genes"] + [rule["region"]] if c and c not in table.names]
        if lacking:
            raise BuildError(f"table {tid}: no column {', '.join(lacking)} (entries_by of report_forms.tsv)")
        table.add_column(gene_findings.ENTRIES_COLUMN, gene_findings.entry_cells(
            groups, panel_regions(rule_files or {}), rule, table, words))
        added.append(gene_findings.ENTRIES_COLUMN)
    if form["tablets"] and tablets and service_tablets.ADDED[0] not in table.names:
        for name, cells in tablet_cells(tid, cfg, table, inputs, tablets, wording, run_state).items():
            table.add_column(name, cells)
            added.append(name)
    if form["other_transcript"]:
        for name, cells in transcript_cells(tid, form["other_transcript"], table, wording).items():
            table.add_column(name, cells)
            added.append(name)
    for rule in form["facts_from"]:
        try:
            for name, cells in facts_beside.cells(tid, rule, table, inputs).items():
                table.add_column(name, cells)
                added.append(name)
        except facts_beside.FactsError as exc:
            raise BuildError(str(exc)) from exc
    if form["added_line"]:
        table.add_column(form["added_line"]["column"], facts_beside.line_cells(form["added_line"], table))
        added.append(form["added_line"]["column"])
    if form["partly_covered"]:
        try:
            table.add_column(partly_covered.COLUMN, partly_covered.cells(tid, form["partly_covered"], table, partly, words))
        except partly_covered.PartlyCoveredError as exc:
            raise BuildError(str(exc)) from exc
        added.append(partly_covered.COLUMN)
    if form["risk_words"] and risk:
        try:
            table.add_column(risk_group.COLUMN, risk_group.cells(risk, form["risk_words"], table))
        except risk_group.RiskError as exc:
            raise BuildError(f"table {tid}: {exc}") from exc
        added.append(risk_group.COLUMN)
    following = follow_table(spec, cfg, table, made, inputs, case, rule_files or {},
                             wording, added, groups) if form["copy_state"] or form["copies_of"] and form["copies_of"] in made else None
    whole = dict(following) if following and (form["copies_here"] or form["copies_of"]) else None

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
        need(report_config.locus_columns(link), f"locus column of {name}")

    keys = {}
    for r in range(table.rows):
        key = "|".join(table.cell(c, r) for c in spec["key"])
        if key in keys:
            raise BuildError(f"table {tid}: rows {keys[key] + 1} and {r + 1} "
                             f"have the same key {key!r} "
                             f"({' | '.join(spec['key'])})")
        keys[key] = r

    for name, link in links.items():
        if pages_folder is None or link["folder"] != pages_folder:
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

    check_form_columns(tid, cfg, table.names, source_names or table.names,
                       set(cfg.final_columns(tid)), spec["key"],
                       following["columns"] if following else ())
    if form["follows"] and form["follows"]["column"] not in table.names:
        raise BuildError(f"table {tid}: no column {form['follows']['column']} "
                         f"(follows of report_forms.tsv)")
    chosen = choice_start(tid, cfg, table, inputs) if form["choice"] else None
    pictures = row_pictures(tid, cfg, table, inputs, case) if form["pictures"] else None
    if pictures:
        (out / pictures["folder"]).mkdir(parents=True, exist_ok=True)
        for path in inputs.get(pictures["kind"], []):
            if path.name in pictures["files"].values():
                shutil.copyfile(path, out / pictures["folder"] / path.name)
    blocks = None
    if form["blocks"]:
        blocks = row_blocks(
            tid, cfg, table, inputs, general_labels(wording),
            None if inputs.get(form["blocks"]["kind"]) else why_no_file(
                [form["blocks"]["kind"]], cfg, wording, run_state))
        blocks["files"] = column_store.write_columns(
            column_store.table_of(blocks["services"], blocks.pop("cells"),
                                  table.rows), blocks["id"], out / "data")

    # A table shown as a browser is written by row as well, in pieces: the
    # page reads the columns of an opened row from the piece the row lies
    # in. The columns that follow a choice are not in the pieces (they read
    # differently for every row that can be chosen); a column the form holds
    # by row only is in the pieces alone.
    by_row = form["browser"]["rows_only"] if form["shape"] == "browser" else []
    files_of = column_store.write_columns(table, tid, out / "data", skip=by_row)
    pieces = None
    if form["shape"] == "browser":
        follows = set(following["columns"]) if following else set()
        pieces = column_store.write_pieces(
            table, tid, out / "data", [n for n in table.names if n not in follows])
    if following:
        # The table as it stands holds the columns of the row the pipeline
        # selected; those of every other row are written beside it.
        names = following["columns"]
        files = {}
        for n, (key, cells) in enumerate(following.pop("cells").items(), 1):
            files[key] = {name: files_of[name] for name in names} \
                if key == following["start"] else column_store.write_columns(
                    column_store.table_of(names, cells, table.rows), tid,
                    out / "data", KEY_FOLDER.format(n), key)
        following["files"] = files
    made[tid] = (entry, held_table(table.rows, table.names, table.column,
                                   [s["file"] for s in sources], whole))
    labels = {c["column"]: c["label"] for c in listed}
    start = {"filters": spec["default_filters"], "sort": spec["default_sort"]}
    needed = set(start["filters"]) | {s["column"] for s in start["sort"]}
    shown = table_view.evaluate({n: table.column(n) for n in needed},
                                start, words) if needed else list(range(table.rows))
    entry.update(
        status="built", rows=table.rows, columns=table.names, key=spec["key"],
        files=files_of, sources=sources,
        notes=[] if form.get("made_from") else table.notes, added=added,
        labels=labels,
        meanings={c["column"]: c["meaning"] for c in listed},
        links=links,
        # A column of links is as wide as the word of its links, not as the
        # names of the pages behind them.
        widths={n: width(labels.get(n, n), [wording["no_page"], links[n]["text"]] if n in links
                         else table.column(n)) for n in table.names},
        default_filters=spec["default_filters"],
        default_sort=spec["default_sort"],
        default_columns=[c["column"] for c in listed if c["shown"]],
        final_columns=cfg.final_columns(tid), results=cfg.results(tid),
        default_rows=len(shown), choice=chosen, pictures=pictures, blocks=blocks,
        following=following, pieces=pieces, rows_only=by_row,
        pages={"folder": spec["pages"][0], "count": len(pages),
               "names": sorted(pages),
               "addresses_dropped": sorted({no_scheme(a) for d in pages.values()
                                            for a in d})}
        if spec["pages"] else None)
    return entry


def build_page_view(view, cfg, inputs, out, case, wording, run_state=None):
    """Copies the pages of one view into the report and returns its entry
    of the manifest. A page is the file another tool wrote for the sample:
    it is copied byte for byte into the folder report_page_views.tsv names,
    so that pages that link each other lie as their tool laid them, and the
    report shows it whole in a frame. The index of pages that may come with
    a kind is not a page. A page whose kind has no file is "not run" with
    the reason."""
    entry = {"id": view["id"], "tab": view["tab"], "title": view["title"],
             "order": view["order"], "about": view["about"], "pages": [],
             "kinds": [page["kind"] for page in view["pages"]]}
    for page in view["pages"]:
        where = f"view {view['id']}, page {page['id']}"
        item = {"id": page["id"], "label": page["label"], "about": page["about"],
                "kind": page["kind"]}
        given = [f for f in inputs.get(page["kind"], [])
                 if not f.name.endswith(PAGE_INDEX_SUFFIX)]
        if not given:
            item.update(status="not run",
                        reason=why_no_file([page["kind"]], cfg, wording, run_state))
            entry["pages"].append(item)
            continue
        if len(given) != 1:
            raise BuildError(f"{where}: {len(given)} files of kind "
                             f"{page['kind']}; a view shows one page of a kind")
        folder = Path(page["folder"].replace("{case}", case))
        if folder.is_absolute() or ".." in folder.parts:
            raise BuildError(f"{where}: the folder leaves the report ({folder})")
        target = out / folder / given[0].name
        if target.exists():
            raise BuildError(f"{where}: two pages would be {folder / given[0].name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(given[0], target)
        item.update(status="built", file=(folder / given[0].name).as_posix(),
                    source={"kind": page["kind"], "file": given[0].name,
                            "bytes": target.stat().st_size,
                            "sha256": column_store.sha256_file(target)})
        entry["pages"].append(item)
    built = [p for p in entry["pages"] if p["status"] == "built"]
    entry["status"] = "built" if built else "not run"
    if not built:
        entry["reason"] = why_no_file(entry["kinds"], cfg, wording, run_state)
    return entry


def build(args) -> int:
    from jinja2 import Environment, FileSystemLoader, StrictUndefined

    cfg = report_config.ReportConfig(args.assets)
    wording = texts(cfg)
    for name in ("final_statement", "no_page", "not_run"):
        if name not in wording:
            raise BuildError(f"report_texts.tsv: no text {name}")
    run_state = read_run_state(getattr(args, "run_state", None))
    if run_state is not None:
        waits_for_none = any(what == "panel" and not wanted for row in cfg.inputs.values()
                             for what, _name, wanted in row.get("conditions") or [])
        for name in RUN_STATE_TEXTS + ("not_in_table",) \
                + ((NOT_PANEL_TEXT,) if waits_for_none else ()):
            if name not in wording:
                raise BuildError(f"report_texts.tsv: no text {name}")
        check_run_state(run_state, cfg)
    general = general_labels(wording)
    if any(spec["how_to_read"] for spec in cfg.tables):
        for name in HOW_TEXTS:
            if name not in wording:
                raise BuildError(f"report_texts.tsv: no text {name}")
    inputs = read_inputs(args.inputs, cfg)
    fit_columns(cfg, inputs)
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
    rule_files = read_rule_files(getattr(args, "rule_file", None))
    stated = {}
    for item in args.state or []:
        name, equals, value = item.partition("=")
        if not equals or not re.fullmatch(r"[a-z][a-z0-9_]*", name) \
                or not value.strip() or name in stated:
            raise BuildError(f"--state {item!r}: NAME=VALUE, each name once")
        stated[name] = value.strip()
    # The tables on which a row is chosen first (the columns of another
    # table may follow that row), then the other tables read from files,
    # then the tables made from them, then the forms, whose figures may
    # count the rows of any table.
    made, entries = {}, {}
    groups = panel_groups(cfg, rule_files)
    partly = partly_of(rule_files, groups)
    risk = risk_of(cfg, inputs, rule_files, groups)
    tablets = tablets_of(cfg)
    for turn in (0, 1, 2, 3):
        for spec in cfg.tables:
            form = cfg.form_of(spec["id"])
            if (3 if form["index_of"] or form["drivers_of"] else 2 if form["made_from"] or form["changes_of"]
                    else 0 if form["choice"] else 1) == turn:
                entries[spec["id"]] = build_table(
                    spec, cfg, inputs, args.case, out, viewer, words, wording, made,
                    rule_files, run_state, groups, tablets, partly, risk[2])
    tables = [entries[spec["id"]] for spec in cfg.tables]
    if any(table.get("absent") for table in tables) and "not_in_table" not in wording:
        raise BuildError("report_texts.tsv: no text not_in_table")
    held = {tid: table for tid, (_entry, table) in made.items()}
    for table in tables:
        if table["status"] == "built":
            table["form"] = form_entry(table["id"], cfg, held, stated, words,
                                       general)
    views = [build_page_view(view, cfg, inputs, out, args.case, wording, run_state)
             for view in cfg.page_views]
    try:
        drawn, drawing_files = drawings.make(cfg, inputs, held, rule_files, args.case)
    except drawings.DrawingError as exc:
        raise BuildError(str(exc)) from exc
    pictured = None
    if drawn is not None:
        cfg.files["drawing_rules"] = args.assets / drawings.RULES_FILE
        try:
            pictured, picture_files = tool_pictures.make(cfg, inputs, held, drawn["rules"], rule_files)
        except (tool_pictures.PictureError, KeyError, ValueError) as exc:
            raise BuildError(f"the pictures of the methylation tool: {exc!r}") from exc
        drawing_files = {**drawing_files, **picture_files}
        drawings.write(drawing_files, out)
    try:
        tab_blocks = overview.read(args.assets, cfg)
        final = overview.read_final(args.assets, cfg)
        parts = tab_parts.read(cfg, tab_blocks)
        cards = tab_parts.read_cards(cfg)
        tab_parts.check_cards(cards, entries)
        gaps = classifier_gaps.read(cfg)
        classifier_gaps.check(gaps, entries)
        notes = notes_of(cfg, inputs, risk[1])
        input_notes.beside(notes, tables, views)
    except (overview.OverviewError, tab_parts.PartError, classifier_gaps.GapError,
            report_config.ConfigError) as exc:
        raise BuildError(str(exc)) from exc
    gene_finds = findings_of(cfg, groups, rule_files, held, entries)
    card = risk_card(cfg, risk, held, entries, inputs, gene_finds, wording)
    bar = bar_of(cfg, groups, entries)
    opened = group_of(inputs, groups, bar, general)
    if tab_blocks is not None:
        cfg.files["tab_blocks"] = args.assets / overview.TAB_FILE
    if final is not None:
        cfg.files["final"] = args.assets / overview.FINAL_FILE

    for sub in ("css", "js"):
        (out / "assets" / sub).mkdir(parents=True, exist_ok=True)
    carried = {}
    for rel in CARRIED:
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
    for view in views:
        for shown in view["pages"]:
            if shown["status"] == "built":
                digest.update(f"{view['id']}\t{shown['id']}\t{shown['file']}\t"
                              f"{shown['source']['sha256']}\n".encode())
    for name in sorted(drawing_files):
        digest.update(f"drawing {name}\t{column_store.sha256_file(out / 'data' / drawings.FOLDER / name)}\n".encode())
    for place, items in sorted(notes.items()):
        for item, said in sorted(items.items()):
            digest.update(f"note {place}\t{item}\t{'; '.join(said)}\n".encode())
    published = (getattr(args, "published", None) or "").strip()
    if published and not re.fullmatch(r"(\.\./)+([A-Za-z0-9_.-]+/)*", published):
        raise BuildError(f"--published {published!r}: the way from the report's folder to the output "
                         f"folder, ../ and names, ending in /")
    digest.update(f"published {published}\n".encode())
    for table in tables:
        if table.get("pictures"):
            for cell, name in table["pictures"]["files"].items():
                digest.update(f"{table['id']}\t{cell}\t{column_store.sha256_file(out / table['pictures']['folder'] / name)}\n".encode())
        if table.get("blocks"):
            for rel in sorted(set(table["blocks"]["files"].values())):
                digest.update(f"{table['blocks']['id']}\t{rel}\t{column_store.sha256_file(out / 'data' / rel)}\n".encode())
    for name in sorted(cfg.files):
        digest.update(column_store.sha256_file(cfg.files[name]).encode())
    for rel in sorted(carried):
        digest.update(carried[rel].encode())
    for name in sorted(stated):
        digest.update(f"{name}={stated[name]}\n".encode())
    run_stated = sorted(getattr(args, "run_state", None) or [])
    for item in run_stated:
        digest.update(f"run state {item}\n".encode())
    rules_read = {name: {"file": path.name, "sha256": column_store.sha256_file(path)}
                  for name, path in sorted(rule_files.items())}
    for name, read in rules_read.items():
        digest.update(f"{name}\t{read['sha256']}\n".encode())
    build_id = digest.hexdigest()[:12]

    tabs = [{"id": t["id"], "label": t["label"], "first": t["first"],
             "empty": t["empty"],
             "absent": why_no_table([x for x in tables + views
                                     if x["tab"] == t["id"]], cfg, wording, run_state),
             "count": None if t["count"] == NONE else t["count"],
             "parts": [{"id": p["id"], "title": p["title"], "items": [list(i) for i in p["items"]]}
                       for p in parts if p["tab"] == t["id"]],
             "charts": [c["id"] for c in cfg.charts if c["tab"] == t["id"]],
             "tables": [x["id"] for x in tables if x["tab"] == t["id"]],
             "page_views": [x["id"] for x in views if x["tab"] == t["id"]]}
            for t in cfg.tabs]
    if any(t["absent"] for t in tabs) and "nothing_of_tab" not in wording:
        raise BuildError("report_texts.tsv: no text nothing_of_tab")
    manifest = {
        "format": "case report, version 1", "builder": __version__,
        "case": args.case, "panel": args.panel, "build": build_id,
        "words": {w: 1 for w in [""] + words},
        "final_statement": wording["final_statement"],
        "labels": general, "stated": stated, "run_state": run_stated,
        "rule_files": rules_read,
        "viewer": {"file": viewer_rel, "version": viewer["version"],
                   "licence": viewer["licence"], "sha256": viewer["sha256"]},
        "carried": carried, "other_projects": others, "tabs": tabs,
        "tables": tables, "page_views": views,
        "drawings": drawn, "tool_pictures": pictured, "case_cards": cards, "classifier_gaps": gaps,
        "gene_groups": None if groups is None else gene_groups.manifest_entry(groups, panel_regions(rule_files)),
        "filter_bar": bar, "tablets": None if tablets is None else service_tablets.manifest_entry(tablets),
        "disease_group": opened, "risk": card, "partly_covered": partly,
        "gene_findings": gene_finds, "drug_groups": drug_groups_of(cfg, held),
        "published": published}
    try:
        manifest["tab_blocks"] = overview.build(
            tab_blocks, cfg, held, entries, stated, report_values(manifest),
            words) if tab_blocks is not None else None
        manifest["charts"] = charts.build(cfg.charts, held, entries, stated, report_values(manifest))
        manifest["final"] = overview.build_final(
            final, held, entries, stated, report_values(manifest), input_notes.on_sheet(cfg.sheet, notes),
            final_copies(cfg, inputs, rule_files), manifest["labels"].get("final_filter_off", ""), final_sizes(cfg)) if final is not None else None
    except (overview.OverviewError, charts.ChartError) as exc:
        raise BuildError(str(exc)) from exc
    (out / "data").mkdir(exist_ok=True)
    (out / "data" / "manifest.js").write_text(
        MANIFEST_CALL + json.dumps(manifest, ensure_ascii=True, indent=1) + ");\n")

    env = Environment(loader=FileSystemLoader(str(HERE / "templates")),
                      autoescape=True, undefined=StrictUndefined)
    env.filters["marked"] = marked_thousands
    # What stands on a tab, part by part (report_tab_parts.tsv). A block of the
    # shape rows is left out while it has no row.
    there = {}
    for what, listed in (("table", tables), ("view", views),
                         ("block", manifest["tab_blocks"] or []), ("chart", manifest["charts"])):
        there.update({(what, x["id"]): dict(x, what=what) for x in listed})
    laid = []
    for tab in tabs:
        laid.append(dict(tab, parts=[dict(part, items=[
            there.get((what, name)) or {"what": what, "id": name} for what, name in part["items"]])
            for part in tab["parts"]]))
    page = env.get_template("index.html.j2").render(
        case=args.case, panel=args.panel, build=build_id,
        group_said="" if opened is None else fill(wording["label_group_header"], {"group": opened["name"]}, "the disease group"),
        final_statement=wording["final_statement"],
        not_in_table=wording.get("not_in_table", ""),
        nothing_of_tab=wording.get("nothing_of_tab", ""),
        how_titles=[wording.get(name, "") for name in HOW_TEXTS],
        titles={t["id"]: t["title"] for t in tables}, uses=said_of_use(cfg, tables),
        facts=[b for b in manifest["tab_blocks"] or [] if b["shape"] == "facts"], styles=LOOKS,
        tab_labels={t["id"]: t["label"] for t in tabs}, tabs=laid)
    (out / "index.html").write_text(page)

    for line in ((pictured or {}).get("signatures") or {}).get("log") or []:
        sys.stderr.write(f"build_report: signature {line}\n")
    for view in views:
        sys.stderr.write(f"build_report: view {view['id']}: " + "; ".join(
            f"{p['id']} {p['source']['bytes']} bytes" if p["status"] == "built"
            else f"{p['id']} {p['status']}" for p in view["pages"]) + "\n")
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
    ap.add_argument("--state", action="append", default=[], metavar="NAME=VALUE",
                    help="a statement about the run that a figure of a form "
                         "may print (stated NAME); may be given several times")
    ap.add_argument("--run-state", action="append", default=[],
                    metavar="parameter:NAME=on|off or panel:KEY=yes|no",
                    help="whether a condition under which a step of the run "
                         "runs (column expected of report_inputs.tsv) holds in "
                         "this run: a parameter is on or off, the panel block "
                         "of the sample names a key or not. With it, a table "
                         "without a file says which step did not run and "
                         "why; may be given several times")
    ap.add_argument("--published", default="", metavar="../../",
                    help="the way from the folder of the report to the output folder of the "
                         "run: with it the list of files links each file")
    ap.add_argument("--rule-file", action="append", default=[], metavar="NAME=PATH",
                    help="a file of the pipeline's rules, by the name of the "
                         "parameter or panel key that names it; may be given "
                         "several times")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        return build(args)
    except (BuildError, column_store.StoreError, igv_pages.PagesError,
            report_config.ConfigError, table_view.ViewError, overview.OverviewError) as exc:
        sys.stderr.write(f"build_report: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
