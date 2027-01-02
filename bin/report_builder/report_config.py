#!/usr/bin/env python3
"""
report_config.py

Reads the asset tables that say what the report of a case shows:

  assets/report_tabs.tsv      the tabs, in the order of the tab bar
  assets/report_tables.tsv    the tables: source, row key, starting view
  assets/report_columns.tsv   labels, starting columns, final report, links
  assets/report_words.tsv     the cells that are not a value
  assets/report_inputs.tsv    the kinds of file a run publishes

and, for the tables that have a form (all six, or none):

  assets/report_forms.tsv          the rules of a table made from another,
                                   the shape it is shown in, its figures
  assets/report_event_columns.tsv  the columns of a table made from another
  assets/report_form_cells.tsv     the cells of the form of events
  assets/report_form_controls.tsv  its row of filter controls
  assets/report_form_texts.tsv     its wording
  assets/report_value_styles.tsv   how a value is shown, and its rank

and, where a tab shows the pages another tool wrote, whole:

  assets/report_page_views.tsv     the pages of each view

and, where a tab shows pictures that belong to no row of a table:

  assets/report_charts.tsv         the charts of each tab (charts.py)
  assets/report_tab_parts.tsv      what stands in which part of a tab
                                   (tab_parts.py)
  assets/report_case_cards.tsv     the cards of the tab of the case

A form also says how the tables of a report hang together (rules of
report_forms.tsv):

  choice        on one table: the reader chooses one row of it; the value
                is the column that names the row, which is the key of the
                table
  choice_start  the row the report starts on: KIND.COLUMN, the cell of the
                one-row file of that kind, else COLUMN = VALUE, the row of
                the table that holds that value
  choice_lines  columns of the chosen row that the page prints under the
                table, each with a button that copies it, joined by |
  choice_cards  columns of the chosen row that the page shows as cards
                above those lines, joined by |
  follows       on another table: TABLE by COLUMN. The table shows the rows
                whose cell in COLUMN names the row chosen in TABLE; COLUMN
                is one of its key columns, or the key names it. TABLE by
                COLUMN or WORD: the rows whose cell is WORD belong to every
                row that can be chosen
  drivers_of    SEGMENTS|CHANGES: the rows are the genes marked in
                report_gene_groups.tsv that lie in a segment with fewer or
                more copies than expected, for every hypothesis
                (gene_groups.py)
  tablets       KIND: the table gets the columns of service_tablets.py, what the
                outside services say of each row, from the answers file of that
                kind and from its own cells
  entries_by    COLUMN|COLUMN or COLUMN: the table gets the column panel_entries,
                the entries of the panel (panel_virtual_panels.tsv) of the
                panel its rows name in the first columns, or, for a name
                that is no entry, of the region in the last
                (gene_findings.py)
  starts_on     KIND; BUTTON or KIND; BUTTON; COLUMN|COLUMN: a case with a file of that
                kind starts on that show button of the table; a case without it has
                not the columns named last, nor a button that reads them
                (facts_beside.py)
  changes_of    KIND|TABLE or KIND|TABLE|VERDICTS: the rows are the changes of copy number, from the
                karyotype records of that kind and the segments of that table
                (change_table.py)
  panel_of      KIND: the rows are the lines of the marrow panel of the
                methylation tool, from its file of figures of that kind
                (tool_tables.py)
  pictures      KIND by COLUMN: each row has the picture of that kind whose
                file name holds the cell of COLUMN where the path of the
                kind has its *
  blocks        KIND: each row has, under its columns when it is opened,
                what the outside services said of it, one block per
                service. KIND is the answers file of the case
                (bin/report_variant_services.py), which names the columns
                whose cells are the key of a row; how a block is drawn is
                assets/report_service_blocks.tsv and
                assets/report_service_values.tsv (service_blocks.py)
  copy_state_files  on a table with a choice whose rows are the hypotheses
                of the copy number fit: the kinds of the files of one
                hypothesis, `segments KIND; karyotype KIND; bins KIND`. The
                paths of the first two have one *, which names the row
  copy_state    on another table: the columns of the copy state that the
                pipeline writes for the hypothesis it selected are worked
                out for every row of TABLE and follow the row chosen there
                (follow_columns.py). `TABLE; parts PART,PART; label COLUMN
                in FILE` or `position COLUMN COLUMN`; `measured COLUMN
                COLUMN` with the part mean_copies; `after COLUMN` says
                where the columns stand in a table whose source does not
                hold them. FILE is the name of a rules file handed to the
                builder (--rule-file)

  copies_here   on a table of regions with copy_state, a label and a measured level:
                `CALL RATIO`, the columns of the call and of the level against the
                own chromosome. The copies of each region under every hypothesis,
                with the reason, are written beside the copy state
                (region_copies.py)
  copies_of     on a table with changes_of: the table with copies_here whose
                regions its rows lie in. The copies of a stretch inside a region
                are those of the region times its level, and follow the choice

  index_of      `TABLE as NAME label COLUMN|COLUMN; TABLE as NAME label COLUMN`:
                the table has no rows of its own source: it lists every page
                of those tables that the report holds, one row per page, with
                the name the rule gives the table and the rows that open it. Its kinds are the kinds of their pages. Its columns
                are INDEX_OF_COLUMNS of build_report.py
  report_columns  COLUMN|COLUMN: the columns of a plain table that the final
                report prints, in this order, in the place of those marked
                final_report in report_columns.tsv: a printed page has room
                for about twelve
  findings      yes: a row of the table is a finding. The reader includes it,
                excludes it with a reason, or leaves it; an included row has a
                field for the reader's interpretation in the final report. A
                table shown as a browser is always one of findings
  excluded_columns  COLUMN|COLUMN: the columns the list of excluded rows
                (part record of the tab Files) gives of an excluded row of a
                plain table of findings, before the reason;
                a table shown as events has cells of the part excluded
                (report_form_cells.tsv)
  remarks       COLUMN = REMARK|REMARK; COLUMN = REMARK: wherever the page
                draws a cell of COLUMN in a list (a plain table, a card of the
                front page, the heading of an opened row), what the columns
                REMARK state stands small beneath it, so that the cell is not
                read without it. A cell that states nothing draws nothing, and
                a REMARK the table does not have (a panel without the table it
                comes from) is left out
  other_transcript  COLUMN = NAME|NAME; COLUMN = DESCRIPTION; ... against CHANGE:
                the table gets these columns (transcript_notes.py). The first
                names the transcript of the consequence, from the columns NAME;
                each other one the transcript of a description, both only where
                the two differ. Nothing is written where the change of the
                description reads as that of the column CHANGE
  risk_words    NAME: SIDE + SIDE: the table gets the column risk_words,
                what the dictionary of the panel says of a named pair for the
                risk group of the disease the sample sheet names
                (risk_group.py). A report of another sample has no such
                column, here, in report_columns.tsv and in remarks.
  partly_covered  COLUMN|only COLUMN: the table gets the column
                partly_covered, the words of the panel for a gene the row names
                that the run cannot read as a whole (partly_covered.py). A cell
                of COLUMN may hold several names; with "only" it counts where it
                is one name, since a longer cell there is the label of a region.
                Every row reads none on a panel without such a table
  facts_from    KIND; KEY|KEY; COLUMN|COLUMN: the table gets these columns from
                the files of that kind, the columns KEY naming the row in both
                (facts_beside.py). A row the files do not name reads "not
                counted". A table may have more of them, each with a name after
                a colon (facts_from:NAME). With a fourth part, "; only with the
                file", a case without such a file does not get the columns
  added_line    COLUMN: COLUMN = VALUE unless COLUMN = VALUE => WORDS: the table
                gets the first column, which holds the words in every row where
                the first condition holds and the second does not
                (facts_beside.py)
  said_once     COLUMN: what the rows say there, each text once: a line over the
                table and on its card. Nothing where no row says anything
  file_links    COLUMN: the cell is a path under the output folder of the
                run; the page draws it as a link where the builder was told
                the way there (--published)

A table shown as a browser (shape browser) has one line per row, headings
that sort, a panel of filters and three states per row; a click on a line
opens the whole record. Its rules:

  sort:N        the words for a sort where the report states the sort in
                force: `Label; column:asc, column:desc`, or `Label; none` for
                the order of the file. The starting sort of the table is one
                of them
  card_title    the column a line shows first, in bold
  card_subtitle the column after the change (its words from
                report_value_styles.tsv)
  card_main     COLUMN|COLUMN: the change, the first of these that states
                something
  card_locus    CHROMOSOME|POSITION|REFERENCE|ALTERNATE: the place and the
                change, in the opened record
  card_line     `Label; COLUMN|COLUMN; words`: a line of the opened record,
                the cells that state something after the label, or the words
                where none does
  card_measure:N  `Heading; wording` with {COLUMN}, or {COLUMN+COLUMN} for
                the sum of two: one column of the line, sorted by the first
                column it names. [words {COLUMN}] is left out where the
                column states nothing
  card_page     the link column whose page the opened record links
  mark:NAME     a badge: `places; label; style; condition`. places are line,
                record (each stands there with what it means whatever its
                places are) or the name of a cell of an excluded row,
                joined by |; the label may hold {COLUMN}; the condition is
                `COLUMN stated` or one condition of a default_filter; the
                about cell of the row is what the pointer shows
  link:N        a link out of the report: `Label; address; condition`. The
                address is written without its scheme and may hold {COLUMN}
                and {SERVICE/label of a row of its block}; the condition is
                as for a mark, or always. The page makes a link of it when
                a row is opened and loads nothing from it
  copy:N        `Label; COLUMN`: a button that copies the cell
  transcripts   the column that holds every transcript of the row, entries
                joined by ; and fields by |. "COLUMN first": the list stands
                open above the other columns of the row, not folded below
  tier_from     `SERVICE; label of a row of its block`: what the tier of a
                row is filled with when the row is first included
  rows_only     COLUMN|COLUMN: columns that are held by row only; they are
                shown under an opened row and can be neither sorted nor
                filtered
  left_out      `CONTROL; words; words; button; button`: what the line of the
                counter says of the rows a list of ticks leaves out when the
                page starts: the words while they are left out and the words
                while they are shown, each with {n}, the number of rows of
                the table that hold such a value, then the button that shows
                them and the one that leaves them out again

The starting view of a table is written in words in report_tables.tsv and
turned here into the form the page works with (report_engine.js):

  default_filter   column = a | b      the cell is one of the values
                   column != a | b     the cell is none of the values
                   column >= 3         a number at least 3; a cell that is
                   column <= 3         not a number is kept
                   column ~ text       the cell contains the text
                   conditions joined by ;   none: every row
  default_sort     column:asc, column:desc  none: the order of the file

A row that does not read as one of these stops the builder: a starting view
that was read wrongly shows the wrong rows without saying so.

The introduction of a table is its cell about; what is longer than a reader
takes in at a glance stands in the column how_to_read of report_tables.tsv
(none, or no such column: nothing), which the page folds away.
"""

from __future__ import annotations

import csv
import os
import re
import sys

import facts_beside
from pathlib import Path

NONE = "none"
TAB_COLUMNS = ["tab", "order", "title", "first", "empty"]
TABLE_COLUMNS = ["table", "tab", "order", "title", "kinds", "key_columns",
                 "default_filter", "default_sort", "igv_pages", "about"]
COLUMN_COLUMNS = ["table", "column", "order", "label", "shown",
                  "final_report", "compared", "link", "meaning"]
COMPARED = ("result", "wording")
WORD_COLUMNS = ["word", "meaning"]
INPUT_COLUMNS = ["kind", "scope", "path", "step", "required", "use", "tabs"]
# When the step of a kind runs (assets/report_inputs.tsv). A table of kinds
# without this column is read as well: the report then knows no condition.
EXPECTED = "expected"
FORM_FILES = ("forms", "event_columns", "form_cells", "form_controls",
              "form_texts", "value_styles")
PAGE_VIEW_COLUMNS = ["view", "tab", "order", "title", "about", "page", "page_order",
                     "kind", "folder", "label", "page_about"]
PAGE_FOLDER = re.compile(r"^[A-Za-z0-9_{}-][A-Za-z0-9_.{}-]*(/[A-Za-z0-9_{}-][A-Za-z0-9_.{}-]*)*$")
CHOICE_START = re.compile(r"^([a-z][a-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*) else "
                          r"([A-Za-z_][A-Za-z0-9_]*) = (.+)$")
BY = re.compile(r"^([a-z][a-z0-9_]*) by ([A-Za-z_][A-Za-z0-9_]*)$")
BY_OR = re.compile(r"^([a-z][a-z0-9_]*) by ([A-Za-z_][A-Za-z0-9_]*)(?: or (.+))?$")
PLACES = ("line", "more")
LINK_RULES = ("choice", "choice_start", "choice_lines", "choice_cards", "follows",
              "pictures", "blocks", "copy_state", "copy_state_files", "copies_here", "copies_of", "index_of", "changes_of", "panel_of", "drivers_of",
              "file_links", "report_columns", "findings", "excluded_columns", "entries_by", "tablets", "remarks", "other_transcript", "partly_covered", "risk_words", "facts_from", "added_line", "starts_on", "said_once")
BLOCK_FILES = ("service_blocks", "service_values")
COPY_STATE_ROLES = ("segments", "karyotype", "bins")
COLUMN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")
FORM_COLUMNS = ["table", "rule", "value", "about"]
INDEX_OF = re.compile(r"^([a-z][a-z0-9_]*) as (.+?) label ([A-Za-z0-9_|]+)$")
EVENT_COLUMN_COLUMNS = ["table", "column", "how", "about"]
CELL_COLUMNS = ["table", "part", "cell", "order", "heading", "kind", "columns",
                "sort", "about"]
CONTROL_COLUMNS = ["table", "control", "order", "kind", "label", "column",
                   "value", "start", "about"]
FORM_TEXT_COLUMNS = ["table", "part", "order", "name", "wording"]
STYLE_COLUMNS = ["table", "column", "value", "shown_as", "style", "rank"]
SHAPES = ("events", "grid", "browser")
CELL_PARTS = ("row", "record", "excluded")
CELL_KINDS = ("open", "pages", "side", "breakend", "stack", "named", "number",
              "count", "code", "badge", "flag", "text", "include",
              "first", "index", "reason")
# The kinds of cell of a row of a browser that is not reported.
PRINT_KINDS = ("stack", "named", "number", "count", "code", "badge", "text",
               "first", "index", "reason")
CONTROL_KINDS = ("show", "steps", "box", "lowest", "highest", "ticks", "contains")
# The kinds of control that take no number: a list of ticks and a text box.
OPEN_KINDS = ("ticks", "contains")
# A list of ticks may start with some of its values not ticked.
WITHOUT = "without"
HOW_TO_READ = "how_to_read"
# The rules of a table shown as a browser: single rules, and rules with a
# name or an order after a colon.
BROWSER_RULES = ("card_title", "card_subtitle", "card_badge", "card_main",
                 "card_locus", "card_line", "card_page", "transcripts",
                 "tier_from", "rows_only", "left_out")
BROWSER_LISTS = ("sort:", "card_measure:", "mark:", "link:", "copy:")
MARK_PLACES = ("line", "record")
STATED = "stated"
ALWAYS = "always"
PLACEHOLDER = re.compile(r"\{([^{}]+)\}")
ADDRESS = re.compile(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,}/[^\s]*$")
# The words the page of a browser asks for, by name.
BROWSER_LABELS = ("without", "filters", "ticks_all", "ticks_none",
                  "tier",
                  "page", "no_page", "loading", "no_inflate", "transcripts",
                  "transcript_fields", "none_shown", "links")
# The kinds of control a reader types into: a box and a lowest value set the
# lowest value of their column, a highest value the highest; a box takes
# whole numbers, the other two any number that is not below zero.
TYPED_KINDS = ("box", "lowest", "highest")
ANY_NUMBER_KINDS = ("lowest", "highest")
STYLES = ("strong", "warm", "good", "cool", "plain", "text")
TEXT_PARTS = ("header", "card", "read", "title", "label", "unit", "before", "folded")
# A rule of a table shown as a grid that names one group of the columns of
# an opened row: detail:ORDER, with the value "Heading; COLUMN|COLUMN", where
# a * in a column name stands for any text.
DETAIL = "detail:"
DETAIL_PATTERN = re.compile(r"[A-Za-z0-9_*]+$")
ANY = "any"
# The words the page of a table of events asks for, by name.
EVENT_TITLES = ("read", "columns", "detail", "records", "other")
EVENT_LABELS = ("show", "include_shown", "clear", "reset", "count", "in_force",
                "any", "more", "none_shown", "group", "partners", "partners_of",
                "flag", "many", "sorted", "whole_number", "custom")
NAME = re.compile(r"[a-z][a-z0-9_]*$")
CONDITION = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(!=|>=|<=|=|~)\s*(.*?)\s*$")


class ConfigError(Exception):
    pass


def inputs_grammar():
    """bin/report_inputs.py, the script of the pipeline that holds the
    grammar of the cells of assets/report_inputs.tsv: in the folder above
    the builder's, or where a step of the pipeline finds its scripts, on
    the PATH."""
    here = Path(__file__).resolve().parent
    folders = [here.parent] + [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    for folder in folders:
        if (folder / "report_inputs.py").is_file():
            if str(folder) not in sys.path:
                sys.path.append(str(folder))
            import report_inputs
            return report_inputs
    raise ConfigError("report_inputs.py of bin/ was found neither in the folder "
                      "above the builder's nor on the PATH")


def read_asset(path, columns):
    """The rows of an asset table as dictionaries. '#' lines are notes. A
    missing column or an empty cell stops the builder."""
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"asset table not found: {path}")
    with open(path, newline="") as fh:
        lines = [ln for ln in fh if not ln.startswith("#")]
    reader = csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE)
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    if missing:
        raise ConfigError(f"{path.name}: no column {', '.join(missing)}")
    rows = list(reader)
    for number, row in enumerate(rows, 1):
        for c in columns:
            if (row.get(c) or "").strip() == "":
                raise ConfigError(f"{path.name}, row {number}: empty cell in "
                                  f"column {c}")
    return rows


def per_table(rows, file):
    """The rows of an asset table of the forms, one per table: a row whose
    table cell names several tables, their names joined by |, stands for
    each of them. So tables with the same content share a row."""
    for r in rows:
        named = [t.strip() for t in r["table"].split("|")]
        if len(set(named)) != len(named):
            raise ConfigError(f"{file}, {r['table']}: a table is named twice")
        for table in named:
            yield dict(r, table=table)


def yes_no(text, where):
    if text not in ("yes", "no"):
        raise ConfigError(f"{where}: yes or no, not {text!r}")
    return text == "yes"


def whole(text, where):
    try:
        return int(text)
    except ValueError:
        raise ConfigError(f"{where}: a whole number, not {text!r}") from None


def not_below_zero(text, where):
    """A number that is not below zero: whole numbers as int."""
    try:
        number = float(text)
    except ValueError:
        number = None
    if number is None or not 0 <= number < float("inf"):
        raise ConfigError(f"{where}: a number that is not below zero, not "
                          f"{text!r}")
    return int(number) if number == int(number) else number


def parse_filter(text, where="default_filter"):
    """{column: filter} of a default_filter cell."""
    filters = {}
    if text.strip() == NONE:
        return filters
    for part in text.split(";"):
        found = CONDITION.match(part)
        if not found or found.group(3) == "":
            raise ConfigError(f"{where}: not a condition: {part.strip()!r}")
        column, sign, rest = found.groups()
        if sign in ("=", "!="):
            if column in filters:
                raise ConfigError(f"{where}: two conditions on {column}")
            filters[column] = {
                "kind": "in" if sign == "=" else "not_in",
                "values": [v.strip() for v in rest.split("|")]}
        elif sign == "~":
            if column in filters:
                raise ConfigError(f"{where}: two conditions on {column}")
            filters[column] = {"kind": "contains", "text": rest}
        else:
            try:
                number = float(rest)
            except ValueError:
                raise ConfigError(f"{where}: {column} {sign} takes a number, "
                                  f"not {rest!r}") from None
            number = int(number) if number == int(number) else number
            now = filters.setdefault(column, {"kind": "range", "min": None,
                                              "max": None, "words": "keep"})
            side = "min" if sign == ">=" else "max"
            if now["kind"] != "range" or now[side] is not None:
                raise ConfigError(f"{where}: two conditions on {column}")
            now[side] = number
    return filters


def parse_sort(text, where="default_sort"):
    """[{column, dir}] of a default_sort cell."""
    if text.strip() == NONE:
        return []
    out = []
    for part in text.split(","):
        column, _, way = part.strip().partition(":")
        way = way or "asc"
        if not re.match(r"[A-Za-z_][A-Za-z0-9_]*$", column) or way not in ("asc", "desc"):
            raise ConfigError(f"{where}: not column:asc or column:desc: "
                              f"{part.strip()!r}")
        if any(s["column"] == column for s in out):
            raise ConfigError(f"{where}: {column} named twice")
        out.append({"column": column, "dir": way})
    return out


def parse_link(text, where="link"):
    """None, or {folder, chromosome, positions, text} of a link cell. A
    link to a page that shows no place of the genome (the page of a tool)
    says locus:none: its chromosome is None and it has no position."""
    if text.strip() == NONE:
        return None
    parts = {}
    for part in text.split(";"):
        name, colon, value = part.strip().partition(":")
        if not colon or name in parts or not value.strip():
            raise ConfigError(f"{where}: not name:value: {part.strip()!r}")
        parts[name] = value.strip()
    if sorted(parts) != ["locus", "pages", "text"]:
        raise ConfigError(f"{where}: a link is pages:...; locus:...; text:...")
    folder = parts["pages"].strip("/")
    if folder.startswith(".") or "//" in folder or ":" in folder:
        raise ConfigError(f"{where}: pages is a folder under the report")
    if parts["locus"] == NONE:
        return {"folder": folder, "chromosome": None, "positions": [],
                "text": parts["text"]}
    chromosome, comma, positions = parts["locus"].partition(",")
    if not comma or not positions.strip():
        raise ConfigError(f"{where}: locus is chromosome column, position "
                          f"column(s), or none")
    return {"folder": folder, "chromosome": chromosome.strip(),
            "positions": [p.strip() for p in positions.split("/")],
            "text": parts["text"]}


def locus_columns(link):
    """The columns that give the place a link opens its page at; none for
    a link to a page that shows no place."""
    return ([link["chromosome"]] if link["chromosome"] else []) + link["positions"]


def parse_cell_sort(text, where="sort"):
    """None, or {column, dir} of the sort cell of a form cell: the column a
    click on the heading sorts on and the direction of the first click."""
    if text.strip() == NONE:
        return None
    found = parse_sort(text, where)
    if len(found) != 1:
        raise ConfigError(f"{where}: one column:asc or column:desc, not {text!r}")
    return found[0]


def minimum(number):
    """The filter of a lowest value: the one a reader would set on the
    column, rows without a number kept."""
    return {"kind": "range", "min": number, "max": None, "words": "keep"}


def maximum(number):
    """The filter of a highest value, rows without a number kept."""
    return {"kind": "range", "min": None, "max": number, "words": "keep"}


def parse_detail(rules, shape, where):
    """[{heading, patterns}] of the rules detail:ORDER of a form, in their
    order: the groups the columns of an opened row are listed under."""
    groups = []
    for rule, value in rules.items():
        if not rule.startswith(DETAIL):
            continue
        at = f"{where}, {rule}"
        if shape not in ("grid", "browser"):
            raise ConfigError(f"{at}: the groups of an opened row stand on a "
                              f"table shown as a grid or as a browser")
        heading, semicolon, columns = value.partition(";")
        patterns = [c.strip() for c in columns.split("|")]
        if not semicolon or not heading.strip() or not all(
                DETAIL_PATTERN.match(p) for p in patterns):
            raise ConfigError(f"{at}: Heading; COLUMN|COLUMN, a * for any text in "
                              f"a column name, not {value!r}")
        groups.append((whole(rule[len(DETAIL):], f"{at}, its order"),
                       {"heading": heading.strip(), "patterns": patterns}))
    if len({order for order, _group in groups}) != len(groups) \
            or len({group["heading"] for _order, group in groups}) != len(groups):
        raise ConfigError(f"{where}: two groups of an opened row with the same "
                          f"order or the same heading")
    return [group for _order, group in sorted(groups, key=lambda g: g[0])]


def is_browser_rule(rule):
    return rule in BROWSER_RULES or rule.startswith(BROWSER_LISTS)


def column_name(text, where):
    name = text.strip()
    if not COLUMN_NAME.match(name):
        raise ConfigError(f"{where}: not a column name: {text!r}")
    return name


def column_names(text, where):
    names = [column_name(part, where) for part in text.split("|")]
    if len(set(names)) != len(names):
        raise ConfigError(f"{where}: a column is named twice")
    return names


def parse_test(text, where):
    """{column, stated} or {column, filter} of the condition of a mark or of
    a link: `COLUMN stated`, the cell states something, or one condition in
    the words of a default_filter."""
    words = text.split()
    if len(words) == 2 and words[1] == STATED:
        return {"column": column_name(words[0], where), "stated": True}
    filters = parse_filter(text, where)
    if len(filters) != 1:
        raise ConfigError(f"{where}: one condition, or COLUMN {STATED}, not {text!r}")
    column, filt = next(iter(filters.items()))
    return {"column": column, "stated": False, "filter": filt}


def placeholders(text):
    """The names between braces of a wording: columns, and SERVICE/label for
    a row of the block of a service."""
    return PLACEHOLDER.findall(text)


def parse_browser(rules, where):
    """What the page needs to draw a table as a browser, from the rules of
    its form: {sorts, card, marks, links, copies, transcripts, tier,
    rows_only}."""
    def ordered(prefix):
        found = []
        for rule, value in rules.items():
            if rule.startswith(prefix):
                found.append((whole(rule[len(prefix):], f"{where}, {rule}, its order"),
                              rule, value))
        if len({order for order, _rule, _value in found}) != len(found):
            raise ConfigError(f"{where}: two rules {prefix}N with the same order")
        return [(rule, value) for _order, rule, value in sorted(found)]

    def parts(rule, value, n):
        got = [p.strip() for p in value.split(";")]
        if len(got) != n or not all(got):
            raise ConfigError(f"{where}, {rule}: {n} parts joined by ;, not {value!r}")
        return got

    def one(rule, required=False):
        if rule not in rules or rules[rule].strip() == NONE:
            if required:
                raise ConfigError(f"{where}: a browser has the rule {rule}")
            return None
        return column_name(rules[rule], f"{where}, {rule}")

    sorts = []
    for rule, value in ordered("sort:"):
        label, text = parts(rule, value, 2)
        sorts.append({"label": label, "sort": parse_sort(text, f"{where}, {rule}")})
    if not sorts or len({s["label"] for s in sorts}) != len(sorts):
        raise ConfigError(f"{where}: a browser has a menu of sorts (sort:N), each "
                          f"with a label of its own")
    card = {"title": one("card_title", True), "subtitle": one("card_subtitle"),
            "badge": one("card_badge"), "page": one("card_page"),
            "main": [], "locus": [], "line": None, "measures": []}
    if "card_main" in rules:
        card["main"] = column_names(rules["card_main"], f"{where}, card_main")
    if "card_locus" in rules:
        card["locus"] = column_names(rules["card_locus"], f"{where}, card_locus")
        if len(card["locus"]) != 4:
            raise ConfigError(f"{where}, card_locus: CHROMOSOME|POSITION|REFERENCE|"
                              f"ALTERNATE, not {rules['card_locus']!r}")
    if "card_line" in rules:
        label, columns, none = parts("card_line", rules["card_line"], 3)
        card["line"] = {"label": label, "none": none,
                        "columns": column_names(columns, f"{where}, card_line")}
    for rule, value in ordered("card_measure:"):
        heading, wording = parts(rule, value, 2)
        names = [part for name in placeholders(wording) for part in name.split("+")]
        if not names:
            raise ConfigError(f"{where}, {rule}: `Heading; wording` with a {{COLUMN}}, not "
                              f"{value!r}")
        card["measures"].append({
            "heading": heading, "wording": wording,
            "columns": list(dict.fromkeys(column_name(n, f"{where}, {rule}") for n in names))})
    marks = []
    for rule, value in rules.items():
        if not rule.startswith("mark:") or "\u0000" in rule:
            continue
        name = rule[len("mark:"):]
        at = f"{where}, {rule}"
        if not NAME.match(name):
            raise ConfigError(f"{at}: not a name: {name!r}")
        places, label, style, test = parts(rule, value, 4)
        places = [p.strip() for p in places.split("|")]
        if style not in STYLES or not all(NAME.match(p) for p in places) \
                or len(set(places)) != len(places):
            raise ConfigError(f"{at}: places; label; style; condition, with a style "
                              f"of {', '.join(STYLES)}, not {value!r}")
        marks.append({"name": name, "places": places, "label": label, "style": style,
                      "test": parse_test(test, at),
                      "columns": [column_name(n, at) for n in placeholders(label)],
                      "about": rules.get(f"{rule}\u0000about", "")})
    links = []
    for rule, value in ordered("link:"):
        at = f"{where}, {rule}"
        label, address, test = parts(rule, value, 3)
        if not ADDRESS.match(PLACEHOLDER.sub("x", address)) or "//" in address:
            raise ConfigError(f"{at}: an address without its scheme, host/path, "
                              f"not {address!r}")
        names = placeholders(address)
        links.append({
            "label": label, "address": address,
            "columns": [column_name(n, at) for n in names if "/" not in n],
            "blocks": [dict(zip(("service", "label"), n.split("/", 1)))
                       for n in names if "/" in n],
            "test": None if test == ALWAYS else parse_test(test, at)})
    copies = []
    for rule, value in ordered("copy:"):
        label, column = parts(rule, value, 2)
        copies.append({"label": label,
                       "column": column_name(column, f"{where}, {rule}")})
    tier = None
    if "tier_from" in rules:
        service, label = parts("tier_from", rules["tier_from"], 2)
        tier = {"service": service, "label": label}
    left_out = None
    if "left_out" in rules:
        control, hidden, shown, show, hide = parts("left_out", rules["left_out"], 5)
        if not NAME.match(control) or "{n}" not in hidden or "{n}" not in shown:
            raise ConfigError(f"{where}, left_out: CONTROL; words with {{n}}; words with "
                              f"{{n}}; button; button, not {rules['left_out']!r}")
        left_out = {"control": control, "hidden": hidden, "shown": shown,
                    "show": show, "hide": hide}
    rows_only = []
    if "rows_only" in rules and rules["rows_only"].strip() != NONE:
        rows_only = column_names(rules["rows_only"], f"{where}, rows_only")
    listed = rules.get("transcripts", "")
    return {"sorts": sorts, "card": card, "marks": marks, "links": links,
            "copies": copies, "transcripts": column_name(listed.removesuffix(" first"), f"{where}, transcripts") if listed else None,
            "transcripts_first": listed.endswith(" first"), "tier": tier,
            "rows_only": rows_only, "left_out": left_out}


def browser_columns(browser):
    """The columns a card, a mark, a link and a button of a browser read:
    each has to be a column of the table that is held by column."""
    card = browser["card"]
    names = [card["title"], card["subtitle"], card["badge"], card["page"]]
    names += card["main"] + card["locus"]
    names += card["line"]["columns"] if card["line"] else []
    for measure in card["measures"]:
        names += measure["columns"]
    for mark in browser["marks"]:
        names += [mark["test"]["column"]] + mark["columns"]
    for link in browser["links"]:
        names += link["columns"] + ([link["test"]["column"]] if link["test"] else [])
    names += [copy["column"] for copy in browser["copies"]]
    return list(dict.fromkeys(n for n in names if n))


def control_filters(controls):
    """{column: filter}: the filters the controls of a form set when the
    page starts."""
    filters = {}
    for control in controls:
        if control["kind"] == "show":
            start = [b for b in control["buttons"] if b["start"]][0]
            for column, filt in start["filters"].items():
                filters[column] = dict(filt)
        elif control["kind"] == "ticks" and control["start"] != ANY:
            filters[control["column"]] = dict(
                {"kind": "not_in", "values": list(control["start"])},
                **({"split": control["split"]} if control.get("split") else {}))
        elif control["start"] != ANY:
            filters[control["column"]] = (
                maximum(control["start"]) if control["kind"] == "highest"
                else minimum(control["start"]))
    return filters


def parse_pages(text, where="igv_pages"):
    """None, or (folder under the report, kind of file) of an igv_pages
    cell. The pages of a table whose rows come from several kinds of file
    may come from several kinds too, joined by |; page_kinds() lists
    them."""
    if text.strip() == NONE:
        return None
    folder, equals, kind = text.strip().partition("=")
    folder = folder.strip().strip("/")
    kinds = [k.strip() for k in kind.split("|")]
    if (not equals or not all(NAME.match(k) for k in kinds) or len(set(kinds)) != len(kinds)
            or not folder or folder.startswith(".") or ":" in folder):
        raise ConfigError(f"{where}: folder=kind, not {text!r}")
    return folder, "|".join(kinds)


def page_kinds(pages):
    """The kinds of file the pages of a table are read from."""
    return pages[1].split("|") if pages else []


class ReportConfig:
    def __init__(self, assets):
        assets = Path(assets)
        self.assets = assets
        self.files = {name: assets / f"report_{name}.tsv"
                      for name in ("tabs", "tables", "columns", "words", "inputs")}
        self.inputs = {r["kind"]: r for r in
                       read_asset(self.files["inputs"], INPUT_COLUMNS)}
        # The conditions under which the step of a kind runs: (what, name,
        # wanted) triples, an empty list for a step that always runs, None
        # where the table of kinds does not say.
        stated = any(EXPECTED in row for row in self.inputs.values())
        for kind, row in self.inputs.items():
            row["conditions"] = None
            if stated:
                if not (row.get(EXPECTED) or "").strip():
                    raise ConfigError(f"report_inputs.tsv, kind {kind}: empty cell "
                                      f"in column {EXPECTED}")
                try:
                    row["conditions"] = inputs_grammar().parse_expected(row[EXPECTED])
                except ValueError as exc:
                    raise ConfigError(f"report_inputs.tsv, kind {kind}: {exc}") from exc
        self.words = [r["word"] for r in
                      read_asset(self.files["words"], WORD_COLUMNS)]

        self.tabs = []
        for r in read_asset(self.files["tabs"], TAB_COLUMNS):
            if not NAME.match(r["tab"]):
                raise ConfigError(f"report_tabs.tsv: not a tab name: {r['tab']!r}")
            self.tabs.append({"id": r["tab"], "label": r["title"],
                              "order": whole(r["order"], f"tab {r['tab']}, order"),
                              "first": yes_no(r["first"], f"tab {r['tab']}, first"),
                              "empty": r["empty"], "count": (r.get("count") or NONE).strip()})
        self.tabs.sort(key=lambda t: t["order"])
        names = [t["id"] for t in self.tabs]
        if len(set(names)) != len(names):
            raise ConfigError("report_tabs.tsv: a tab is named twice")
        if sum(t["first"] for t in self.tabs) != 1:
            raise ConfigError("report_tabs.tsv: exactly one tab is first")

        self.tables = []
        for r in read_asset(self.files["tables"], TABLE_COLUMNS):
            where = f"report_tables.tsv, table {r['table']}"
            if not NAME.match(r["table"]):
                raise ConfigError(f"{where}: not a table name")
            if r["tab"] not in names:
                raise ConfigError(f"{where}: no tab {r['tab']}")
            kinds = [k.strip() for k in r["kinds"].split("|")]
            for kind in kinds:
                if kind not in self.inputs:
                    raise ConfigError(f"{where}: no kind {kind} in "
                                      f"report_inputs.tsv")
            pages = parse_pages(r["igv_pages"], f"{where}, igv_pages")
            for kind in page_kinds(pages):
                if kind not in self.inputs:
                    raise ConfigError(f"{where}: no kind {kind} in "
                                      f"report_inputs.tsv")
            self.tables.append({
                "id": r["table"], "tab": r["tab"], "title": r["title"],
                "order": whole(r["order"], f"{where}, order"),
                "kinds": kinds, "about": r["about"], "pages": pages,
                "how_to_read": None if (r.get(HOW_TO_READ) or NONE).strip() == NONE
                else r[HOW_TO_READ].strip(),
                "key": [k.strip() for k in r["key_columns"].split("|")],
                "default_filters": parse_filter(r["default_filter"],
                                                f"{where}, default_filter"),
                "default_sort": parse_sort(r["default_sort"],
                                           f"{where}, default_sort")})
        self.tables.sort(key=lambda t: (names.index(t["tab"]), t["order"]))
        ids = [t["id"] for t in self.tables]
        if len(set(ids)) != len(ids):
            raise ConfigError("report_tables.tsv: a table is named twice")

        self.columns = {t: [] for t in ids}
        for r in read_asset(self.files["columns"], COLUMN_COLUMNS):
            where = f"report_columns.tsv, {r['table']}.{r['column']}"
            # One row may stand for the same column of several tables: their
            # names with | between them.
            named = [t.strip() for t in r["table"].split("|")]
            if len(set(named)) != len(named):
                raise ConfigError(f"{where}: a table is named twice")
            for table in named:
                if table not in self.columns:
                    raise ConfigError(f"{where}: no table {table}")
                if r["compared"] not in COMPARED:
                    raise ConfigError(f"{where}, compared: {r['compared']!r} is not one of {', '.join(COMPARED)}")
                if any(c["column"] == r["column"] for c in self.columns[table]):
                    raise ConfigError(f"{where}: listed twice"
                                      + (f" for {table}" if len(named) > 1 else ""))
                self.columns[table].append({
                    "column": r["column"], "label": r["label"],
                    "order": whole(r["order"], f"{where}, order"),
                    "shown": yes_no(r["shown"], f"{where}, shown"),
                    "final": yes_no(r["final_report"], f"{where}, final_report"),
                    "compared": r["compared"],
                    "link": parse_link(r["link"], f"{where}, link"),
                    "meaning": r["meaning"]})
        for listed in self.columns.values():
            listed.sort(key=lambda c: c["order"])
        self.forms = {}
        self.styles = {}
        self.read_forms(ids)
        # The parts of the final report and what they say of a row; None where
        # the folder of assets has no such tables. It reads its rows with the
        # functions of this module.
        import final_sheet
        self.sheet = final_sheet.read(assets, self.tables, lambda t: {c["column"] for c in self.columns.get(t, [])})
        if self.sheet:
            self.files.update(final_sections=assets / final_sheet.SECTIONS_FILE, final_cells=assets / final_sheet.CELLS_FILE,
                              karyotype_words=assets / final_sheet.WORDS_FILE, abbreviations=assets / final_sheet.ABBREVIATIONS_FILE,
                              final_arcs=assets / final_sheet.ARCS_FILE)
        self.page_views = []
        self.read_page_views(names, ids)
        # it reads this module, so it is read here and not at the head
        import charts
        try:
            self.charts = charts.read(self)
        except (charts.ChartError, charts.overview.OverviewError) as exc:
            raise ConfigError(str(exc)) from exc

    def read_forms(self, ids):
        """self.forms: {table: form} for the tables that have a row in
        report_forms.tsv. The six asset tables are read together or not at
        all: a folder that holds some of them and not the others stops the
        builder."""
        paths = {name: self.assets / f"report_{name}.tsv" for name in FORM_FILES}
        there = [name for name in FORM_FILES if paths[name].is_file()]
        if not there:
            return
        if len(there) != len(FORM_FILES):
            absent = [f"report_{n}.tsv" for n in FORM_FILES if n not in there]
            raise ConfigError(f"the asset tables of the forms are not all there: "
                              f"no {', '.join(absent)}")
        self.files.update(paths)

        def table_of(row, file):
            if row["table"] not in ids:
                raise ConfigError(f"{file}: no table {row['table']} in "
                                  f"report_tables.tsv")
            return row["table"]

        rules = {}
        for r in per_table(read_asset(paths["forms"], FORM_COLUMNS), "report_forms.tsv"):
            of = rules.setdefault(table_of(r, "report_forms.tsv"), {})
            if r["rule"] in of:
                raise ConfigError(f"report_forms.tsv, table {r['table']}: rule "
                                  f"{r['rule']} twice")
            of[r["rule"]] = r["value"]
            if r["rule"].startswith("mark:"):
                # What the pointer shows on a badge is the about cell of its row.
                of[r["rule"] + "\u0000about"] = r["about"]
        specs = {}
        for r in per_table(read_asset(paths["event_columns"], EVENT_COLUMN_COLUMNS),
                           "report_event_columns.tsv"):
            specs.setdefault(table_of(r, "report_event_columns.tsv"), []).append(
                (r["column"], r["how"]))
        cells = {}
        for r in per_table(read_asset(paths["form_cells"], CELL_COLUMNS),
                           "report_form_cells.tsv"):
            where = f"report_form_cells.tsv, {r['table']}.{r['part']}.{r['cell']}"
            if r["part"] not in CELL_PARTS or r["kind"] not in CELL_KINDS:
                raise ConfigError(f"{where}: part {r['part']!r}, kind {r['kind']!r}")
            part = cells.setdefault(table_of(r, "report_form_cells.tsv"),
                                    {p: [] for p in CELL_PARTS})[r["part"]]
            if any(c["cell"] == r["cell"] for c in part):
                raise ConfigError(f"{where}: listed twice")
            part.append({
                "cell": r["cell"], "order": whole(r["order"], f"{where}, order"),
                "heading": r["heading"], "kind": r["kind"],
                "columns": [] if r["columns"].strip() == NONE
                else [c.strip() for c in r["columns"].split("|")],
                "sort": parse_cell_sort(r["sort"], f"{where}, sort"),
                "about": r["about"]})
        for parts in cells.values():
            for part in parts.values():
                part.sort(key=lambda c: c["order"])
        controls = {}
        for r in per_table(read_asset(paths["form_controls"], CONTROL_COLUMNS),
                           "report_form_controls.tsv"):
            where = f"report_form_controls.tsv, {r['table']}.{r['control']}"
            if r["kind"] not in CONTROL_KINDS:
                raise ConfigError(f"{where}: no kind {r['kind']!r}")
            of = controls.setdefault(table_of(r, "report_form_controls.tsv"), {})
            order = whole(r["order"], f"{where}, order")
            place = (r.get("place") or PLACES[0]).strip()
            if place not in PLACES:
                raise ConfigError(f"{where}: place is one of {', '.join(PLACES)}")
            if r["kind"] == "show":
                control = of.setdefault(r["control"], {
                    "name": r["control"], "kind": "show", "order": order, "place": place,
                    "buttons": []})
                if control["kind"] != "show":
                    raise ConfigError(f"{where}: listed twice")
                control["order"] = min(control["order"], order)
                control["buttons"].append({
                    "label": r["label"], "order": order, "about": r["about"],
                    "condition": r["value"],
                    "filters": parse_filter(r["value"], f"{where}, value"),
                    "start": yes_no(r["start"], f"{where}, start")})
                continue
            if r["control"] in of:
                raise ConfigError(f"{where}: listed twice")
            if r["kind"] in OPEN_KINDS:
                # A text box starts on every row; a list of ticks does too,
                # or with some of its values not ticked (`without VALUE |
                # VALUE`). A list of ticks may read cells of several terms:
                # `split TEXT` names what joins them.
                word, _space, text = r["value"].strip().partition(" ")
                split = text.strip() if r["kind"] == "ticks" and word == "split" else ""
                start, (first, _space, rest) = r["start"].strip(), r["start"].strip().partition(" ")
                off = [v.strip() for v in rest.split("|")] \
                    if r["kind"] == "ticks" and first == WITHOUT and rest.strip() else []
                if (start != ANY and not (off and all(off))) \
                        or (r["value"].strip() != NONE and not split):
                    raise ConfigError(f"{where}: a control of the kind {r['kind']} "
                                      f"starts on {ANY}"
                                      + (f" or on {WITHOUT} VALUE | VALUE" if r["kind"] == "ticks" else "")
                                      + f"; its value is {NONE}"
                                      + (" or split TEXT" if r["kind"] == "ticks" else ""))
                of[r["control"]] = {"name": r["control"], "kind": r["kind"],
                                    "order": order, "place": place, "label": r["label"],
                                    "column": r["column"], "values": [],
                                    "start": off or ANY, "about": r["about"]}
                if split:
                    of[r["control"]]["split"] = split
                continue
            values = [v.strip() for v in r["value"].split("|")]
            if r["kind"] == "steps":
                values = [whole(v, f"{where}, value") for v in values]
                start = whole(r["start"], f"{where}, start")
                if start not in values:
                    raise ConfigError(f"{where}: its start {start} is not one "
                                      f"of its values")
            else:
                number = not_below_zero if r["kind"] in ANY_NUMBER_KINDS else whole
                values = [v if v == ANY else number(v, f"{where}, value")
                          for v in values]
                start = r["start"] if r["start"] == ANY \
                    else number(r["start"], f"{where}, start")
            of[r["control"]] = {"name": r["control"], "kind": r["kind"],
                                "order": order, "place": place, "label": r["label"],
                                "column": r["column"], "values": values,
                                "start": start, "about": r["about"]}
        texts = {}
        for r in per_table(read_asset(paths["form_texts"], FORM_TEXT_COLUMNS),
                           "report_form_texts.tsv"):
            where = f"report_form_texts.tsv, {r['table']}.{r['part']}.{r['name']}"
            if r["part"] not in TEXT_PARTS:
                raise ConfigError(f"{where}: no part {r['part']!r}")
            part = texts.setdefault(table_of(r, "report_form_texts.tsv"),
                                    {}).setdefault(r["part"], [])
            if any(name == r["name"] for _o, name, _w in part):
                raise ConfigError(f"{where}: listed twice")
            part.append((whole(r["order"], f"{where}, order"), r["name"],
                         r["wording"]))
        for parts in texts.values():
            for part in parts.values():
                part.sort()
        for r in per_table(read_asset(paths["value_styles"], STYLE_COLUMNS),
                           "report_value_styles.tsv"):
            where = f"report_value_styles.tsv, {r['table']}.{r['column']}.{r['value']}"
            if r["style"] not in STYLES:
                raise ConfigError(f"{where}: no style {r['style']!r}")
            of = self.styles.setdefault(table_of(r, "report_value_styles.tsv"),
                                        {}).setdefault(r["column"], {})
            if r["value"] in of:
                raise ConfigError(f"{where}: listed twice")
            of[r["value"]] = {"shown_as": r["shown_as"], "style": r["style"],
                              "rank": whole(r["rank"], f"{where}, rank")}

        by_id = {t["id"]: t for t in self.tables}
        for table in list(specs) + list(cells) + list(controls):
            if table not in rules:
                raise ConfigError(f"table {table} has columns, cells or controls "
                                  f"of a form and no row in report_forms.tsv")
        for table, of in rules.items():
            where = f"report_forms.tsv, table {table}"
            shape = of.get("shape")
            if shape not in SHAPES:
                raise ConfigError(f"{where}: shape is one of {', '.join(SHAPES)}")
            source = of.get("made_from")
            if source is not None:
                if source not in by_id or source == table or "made_from" in rules.get(source, {}):
                    raise ConfigError(f"{where}: made_from {source} is not a "
                                      f"table read from files")
                if by_id[source]["kinds"] != by_id[table]["kinds"]:
                    raise ConfigError(f"{where}: its kinds are not the kinds of "
                                      f"{source}, the table it is made from")
                if by_id[table]["pages"]:
                    raise ConfigError(f"{where}: a table made from another has "
                                      f"no pages of its own")
                if not specs.get(table):
                    raise ConfigError(f"{where}: made from {source}, and no "
                                      f"column in report_event_columns.tsv")
            elif table in specs:
                raise ConfigError(f"{where}: columns in report_event_columns.tsv "
                                  f"and no rule made_from")
            stray = sorted(k for k in of if is_browser_rule(k)) if shape != "browser" else []
            if stray:
                raise ConfigError(f"{where}: {', '.join(stray)}: a rule of a browser "
                                  f"on a table of the shape {shape}")
            form = {
                "shape": shape, "made_from": source,
                "folded": yes_no(of.get("folded", "no"), f"{where}, folded"),
                "rules": {k: v for k, v in of.items()
                          if not k.startswith("stat:") and not k.startswith(DETAIL)
                          and k not in ("shape", "folded", "made_from", "rows_drawn")
                          and k.split(":")[0] not in LINK_RULES and not is_browser_rule(k)
                          and "\u0000" not in k},
                "detail": parse_detail(of, shape, where),
                "choice": None, "follows": None, "pictures": None,
                "blocks": None, "index_of": None, "changes_of": None, "panel_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None, "remarks": {}, "other_transcript": None, "partly_covered": [], "risk_words": None, "facts_from": [], "added_line": None, "starts_on": None, "said_once": None,
                "findings": False, "excluded_columns": None,
                "copy_state": None, "copy_state_files": None, "copies_here": None, "copies_of": None,
                "stats": {k[5:]: v for k, v in of.items() if k.startswith("stat:")},
                "rows_drawn": whole(of.get("rows_drawn", "200"), f"{where}, rows_drawn"),
                "specs": specs.get(table, []),
                "cells": cells.get(table, {p: [] for p in CELL_PARTS}),
                "controls": sorted(controls.get(table, {}).values(),
                                   key=lambda c: c["order"]),
                "texts": texts.get(table, {})}
            for control in form["controls"]:
                if control["kind"] == "show":
                    control["buttons"].sort(key=lambda b: b["order"])
                    if sum(b["start"] for b in control["buttons"]) != 1:
                        raise ConfigError(f"{where}: control {control['name']}: "
                                          f"exactly one button is the start")
            self.read_links(table, of, form, by_id, rules, where)
            if shape == "browser":
                form["browser"] = parse_browser(of, where)
                self.check_browser(table, form, by_id[table], where)
            elif any(c["kind"] in OPEN_KINDS for c in form["controls"]):
                raise ConfigError(f"{where}: a list of ticks or a text box, and its "
                                  f"shape is not browser")
            elif form["cells"]["excluded"] and not (form["findings"] and shape == "events"):
                raise ConfigError(f"{where}: cells of excluded rows, and it is neither a "
                                  f"browser nor events that are findings")
            elif shape == "events":
                self.check_events(table, form, by_id[table], where)
            elif form["cells"]["row"]:
                raise ConfigError(f"{where}: cells, and its shape is not events")
            elif form["controls"]:
                self.check_controls(form, by_id[table], where)
            if form["folded"] and not form["texts"].get("folded"):
                raise ConfigError(f"{where}: folded, and no text folded in "
                                  f"report_form_texts.tsv")
            self.forms[table] = form

    def final_columns(self, table):
        """The columns of a table that the final report prints: those of its
        rows, and those the cells of the page are made from."""
        own = self.form_of(table)["report_columns"] or [c["column"] for c in self.columns[table] if c["final"]]
        return list(dict.fromkeys(own + (self.sheet["columns"].get(table, []) if self.sheet else [])))

    def leave_out(self, table, columns):
        """Takes columns out of a table for one case: they are neither listed nor printed."""
        away = set(columns)
        self.columns[table] = [c for c in self.columns[table] if c["column"] not in away]
        form = self.forms.get(table)
        if form and form["report_columns"]:
            form["report_columns"] = [n for n in form["report_columns"] if n not in away]
        if self.sheet:
            import final_sheet
            final_sheet.leave_out(self.sheet, table, away)

    def results(self, table):
        """The columns of the final report that hold a result. Only these are compared with
        what stood there when the reader selected the row; a column that is not listed counts
        as one."""
        wording = {c["column"] for c in self.columns[table] if c["compared"] == "wording"}
        return [name for name in self.final_columns(table) if name not in wording]

    def form_of(self, table):
        """The form of a table: the one report_forms.tsv gives it, or that
        of a plain open grid."""
        return self.forms.get(table) or {
            "shape": "grid", "made_from": None, "folded": False, "rules": {},
            "detail": [], "choice": None, "follows": None, "pictures": None,
            "blocks": None, "index_of": None, "changes_of": None, "panel_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None, "remarks": {}, "other_transcript": None, "partly_covered": [], "risk_words": None, "facts_from": [], "added_line": None, "starts_on": None, "said_once": None,
            "findings": False, "excluded_columns": None,
            "copy_state": None, "copy_state_files": None, "copies_here": None, "copies_of": None, "stats": {},
            "rows_drawn": 200, "specs": [],
            "cells": {part: [] for part in CELL_PARTS}, "controls": [],
            "texts": {}}

    def read_links(self, table, of, form, by_id, rules, where):
        """The rules that tie tables together: a choice, a table that
        follows it, the pictures of the rows."""
        made = form["made_from"] is not None
        if "choice" in of:
            column = of["choice"].strip()
            if made or form["shape"] != "grid" or by_id[table]["key"] != [column]:
                raise ConfigError(f"{where}: choice {column}: the table is a grid "
                                  f"read from files whose key is that column")
            found = CHOICE_START.match(of.get("choice_start", "").strip())
            if not found:
                raise ConfigError(f"{where}: choice_start is KIND.COLUMN else "
                                  f"COLUMN = VALUE")
            kind, kind_column, else_column, else_value = found.groups()
            if kind not in self.inputs:
                raise ConfigError(f"{where}: choice_start: no kind {kind} in "
                                  f"report_inputs.tsv")
            lines = [c.strip() for c in of.get("choice_lines", "").split("|") if c.strip()]
            cards = [c.strip() for c in of.get("choice_cards", "").split("|") if c.strip()]
            form["choice"] = {"column": column, "kind": kind,
                              "kind_column": kind_column,
                              "else_column": else_column,
                              "else_value": else_value.strip(), "lines": lines,
                              "cards": cards}
        elif "choice_start" in of or "choice_lines" in of or "choice_cards" in of:
            raise ConfigError(f"{where}: choice_start, choice_lines or "
                              f"choice_cards, and no rule choice")
        if "follows" in of:
            found = BY_OR.match(of["follows"].strip())
            if not found or made:
                raise ConfigError(f"{where}: follows is TABLE by COLUMN, on a "
                                  f"table read from files")
            source, column, every = found.groups()
            if "choice" not in rules.get(source, {}) or source == table:
                raise ConfigError(f"{where}: follows {source}: that table has no "
                                  f"rule choice")
            if column not in by_id[table]["key"] and "changes_of" not in of and "drivers_of" not in of:
                raise ConfigError(f"{where}: follows by {column}: the column is "
                                  f"not one of the key columns of the table, so a "
                                  f"row would not say which choice it belongs to")
            if column in by_id[table]["default_filters"]:
                raise ConfigError(f"{where}: follows by {column}, and the "
                                  f"starting view filters that column as well")
            form["follows"] = {"table": source, "column": column}
            if every:
                form["follows"]["every"] = every.strip()
        if "pictures" in of:
            found = BY_OR.match(of["pictures"].strip())
            if not found or made:
                raise ConfigError(f"{where}: pictures is KIND by COLUMN, or KIND by "
                                  f"COLUMN or KIND, on a table read from files")
            kind, column, apart = found.groups()
            if apart and (apart not in self.inputs or "*" in self.inputs[apart]["path"]):
                raise ConfigError(f"{where}: pictures ... or {apart}: a kind of "
                                  f"report_inputs.tsv with one file for a case")
            if kind not in self.inputs or self.inputs[kind]["path"].count("*") != 1:
                raise ConfigError(f"{where}: pictures {kind}: a kind of "
                                  f"report_inputs.tsv whose path has one *")
            form["pictures"] = {"kind": kind, "column": column}
            if apart:
                form["pictures"]["apart"] = apart
        if "blocks" in of:
            kind = of["blocks"].strip()
            if made or kind not in self.inputs or "*" in self.inputs[kind]["path"]:
                raise ConfigError(f"{where}: blocks is KIND, a kind of "
                                  f"report_inputs.tsv with one file for a case, on "
                                  f"a table read from files")
            for name in BLOCK_FILES:
                path = self.assets / f"report_{name}.tsv"
                if not path.is_file():
                    raise ConfigError(f"{where}: blocks, and no {path.name} "
                                      f"among the asset tables")
                self.files[name] = path
            form["blocks"] = {"kind": kind}
        if "changes_of" in of:
            kind, _bar, source = of["changes_of"].partition("|")
            source, _bar, verdicts = source.partition("|")
            if verdicts and (verdicts not in by_id or verdicts in (source, table)):
                raise ConfigError(f"{where}: changes_of: no table {verdicts}")
            if made or kind not in self.inputs or source not in by_id or source == table \
                    or by_id[table]["kinds"] != [kind] + by_id[source]["kinds"]:
                raise ConfigError(f"{where}: changes_of is KIND|TABLE, and the kinds of the table are "
                                  f"that kind and those of {source}")
            form["changes_of"] = {"kind": kind, "table": source, "verdicts": verdicts or None}
        if "panel_of" in of:
            kind = of["panel_of"]
            if made or kind not in self.inputs or by_id[table]["kinds"] != [kind]:
                raise ConfigError(f"{where}: panel_of is KIND, the one kind of the table")
            form["panel_of"] = kind
        if "drivers_of" in of:
            source, _bar, changes = of["drivers_of"].partition("|")
            if made or source not in by_id or changes not in by_id or table in (source, changes) \
                    or by_id[table]["kinds"] != by_id[source]["kinds"]:
                raise ConfigError(f"{where}: drivers_of is SEGMENTS|CHANGES, two tables of the report, and the kinds of "
                                  f"the table are those of the first")
            form["drivers_of"] = {"table": source, "changes": changes}
        if "entries_by" in of:
            named, _or, region = of["entries_by"].partition(" or ")
            if made:
                raise ConfigError(f"{where}: entries_by is a rule of a table read from files")
            form["entries_by"] = {"genes": column_names(named, f"{where}, entries_by"),
                                  "region": column_name(region, f"{where}, entries_by") if region else None}
        if "tablets" in of:
            if made or of["tablets"] not in self.inputs:
                raise ConfigError(f"{where}: tablets is a kind of report_inputs.tsv, and a rule of a table read from files")
            form["tablets"] = of["tablets"]
        if "other_transcript" in of:
            items, _against, change = of["other_transcript"].partition(" against ")
            listed = []
            for item in items.split(";"):
                name, equals, columns = (p.strip() for p in item.partition("="))
                if not equals:
                    raise ConfigError(f"{where}: other_transcript is COLUMN = NAME|NAME; COLUMN = DESCRIPTION; ... against CHANGE")
                listed.append((column_name(name, f"{where}, other_transcript"), column_names(columns, f"{where}, other_transcript")))
            if made or len(listed) < 2 or len({n for n, _c in listed}) < len(listed) or any(len(c) != 1 for _n, c in listed[1:]):
                raise ConfigError(f"{where}: other_transcript stands on a table read from files, and names one column for the consequence and "
                                  f"one for each description")
            form["other_transcript"] = {"columns": listed, "change": column_name(change.strip(), f"{where}, other_transcript")}
        for item in of["partly_covered"].split("|") if "partly_covered" in of else ():
            words = item.split()
            alone = len(words) == 2 and words[0] == "only"
            if len(words) != 1 + alone:
                raise ConfigError(f"{where}: partly_covered is COLUMN or only COLUMN, joined by |")
            form["partly_covered"].append((column_name(words[-1], f"{where}, partly_covered"), alone))
        if "risk_words" in of:
            name, colon, sides = of["risk_words"].partition(":")
            sides = [s.strip() for s in sides.split("+")]
            if not colon or len(sides) != 2:
                raise ConfigError(f"{where}: risk_words is NAME: SIDE + SIDE, the columns of the name of a pair and of its two sides")
            form["risk_words"] = tuple(column_name(c.strip(), f"{where}, risk_words") for c in [name, *sides])
        for rule in sorted(k for k in of if k.split(":")[0] == "facts_from"):
            said = [p.strip() for p in of[rule].split(";")]
            only = said[3:] == [facts_beside.ONLY_WITH]
            if made or len(said) != 3 + only or said[0] not in self.inputs:
                raise ConfigError(f"{where}: facts_from is KIND; KEY|KEY; COLUMN|COLUMN, with a kind of report_inputs.tsv, and a rule of "
                                  f"a table read from files; a fourth part can only read \"{facts_beside.ONLY_WITH}\"")
            form["facts_from"].append({"kind": said[0], "key": column_names(said[1], f"{where}, facts_from"),
                                       "columns": column_names(said[2], f"{where}, facts_from"), "only_with": only})
        if "starts_on" in of:
            said = [p.strip() for p in of["starts_on"].split(";")]
            show = next((c for c in form["controls"] if c["kind"] == "show"), None)
            if len(said) not in (2, 3) or said[0] not in self.inputs or not show or said[1] not in [b["label"] for b in show["buttons"]]:
                raise ConfigError(f"{where}: starts_on is KIND; BUTTON or KIND; BUTTON; COLUMN|COLUMN, with a kind of report_inputs.tsv and one "
                                  f"of the show buttons of the table")
            form["starts_on"] = {"kind": said[0], "button": said[1],
                                 "columns": column_names(said[2], f"{where}, starts_on") if len(said) == 3 else [],
                                 "facts": {c for r in form["facts_from"] if r["only_with"] for c in r["columns"]}}
        if "added_line" in of:
            form["added_line"] = facts_beside.parse_line(of["added_line"])
            if made or not form["added_line"]:
                raise ConfigError(f"{where}: added_line is COLUMN: COLUMN = VALUE unless COLUMN = VALUE => WORDS, and a rule of a table read from files")
        if "said_once" in of:
            if form["shape"] != "grid":
                raise ConfigError(f"{where}: said_once stands on a grid")
            form["said_once"] = column_name(of["said_once"], f"{where}, said_once")
        if "index_of" in of:
            listed = []
            for item in of["index_of"].split(";"):
                found = INDEX_OF.match(item.strip())
                source = by_id.get(found.group(1)) if found else None
                if not source or not source["pages"] or source["id"] == table \
                        or any(source["id"] == t for t, _n, _c in listed):
                    raise ConfigError(f"{where}: index_of is TABLE as NAME label COLUMN|COLUMN; ..., "
                                      f"each a table with pages, once")
                listed.append((source["id"], found.group(2).strip(),
                               column_names(found.group(3), f"{where}, index_of")))
            kinds = [k for t, _n, _c in listed for k in page_kinds(by_id[t]["pages"])]
            if made or form["shape"] != "grid" or by_id[table]["kinds"] != kinds \
                    or by_id[table]["pages"]:
                raise ConfigError(f"{where}: index_of stands on a grid without pages of its own "
                                  f"whose kinds are those of the pages it lists ({'|'.join(kinds)})")
            form["index_of"] = listed
        if "report_columns" in of:
            names = column_names(of["report_columns"], f"{where}, report_columns")
            unknown = [n for n in names if n not in {c["column"] for c in self.columns.get(table, [])}]
            if form["shape"] != "grid" or unknown:
                raise ConfigError(f"{where}: report_columns stands on a plain table and names columns of "
                                  f"report_columns.tsv" + (f"; not there: {', '.join(unknown)}" if unknown else ""))
            form["report_columns"] = names
        form["findings"] = form["shape"] == "browser" \
            or yes_no(of.get("findings", "no"), f"{where}, findings")
        if "excluded_columns" in of:
            names = column_names(of["excluded_columns"], f"{where}, excluded_columns")
            printed = form["report_columns"] or [c["column"] for c in self.columns.get(table, []) if c["final"]]
            absent = [n for n in names if n not in printed]
            if form["shape"] != "grid" or not form["findings"] or absent:
                raise ConfigError(f"{where}: excluded_columns stands on a plain table of findings and names columns "
                                  f"it prints" + (f"; not printed: {', '.join(absent)}" if absent else ""))
            form["excluded_columns"] = names
        elif form["shape"] == "grid" and form["findings"]:
            raise ConfigError(f"{where}: findings, and no excluded_columns")
        elif form["shape"] == "events" and form["findings"] and not form["cells"]["excluded"]:
            raise ConfigError(f"{where}: findings, and no cells of the part excluded in report_form_cells.tsv")
        for item in of["remarks"].split(";") if "remarks" in of else ():
            name, equals, listed = (p.strip() for p in item.partition("="))
            if not equals or name in form["remarks"]:
                raise ConfigError(f"{where}: remarks is COLUMN = COLUMN|COLUMN; ..., each first column once")
            form["remarks"][column_name(name, f"{where}, remarks")] = column_names(listed, f"{where}, remarks")
        if "file_links" in of:
            if made or form["shape"] != "grid":
                raise ConfigError(f"{where}: file_links stands on a grid read from files")
            form["file_links"] = column_name(of["file_links"], f"{where}, file_links")
        if "copy_state_files" in of:
            roles = {}
            for item in of["copy_state_files"].split(";"):
                words = item.split()
                if len(words) != 2 or words[0] not in COPY_STATE_ROLES \
                        or words[0] in roles or words[1] not in self.inputs:
                    raise ConfigError(f"{where}: copy_state_files is "
                                      + "; ".join(f"{r} KIND" for r in COPY_STATE_ROLES)
                                      + ", each a kind of report_inputs.tsv")
                roles[words[0]] = words[1]
            named = [r for r in ("segments", "karyotype")
                     if self.inputs.get(roles.get(r), {}).get("path", "").count("*") != 1]
            if "choice" not in of or len(roles) != len(COPY_STATE_ROLES) or named:
                raise ConfigError(f"{where}: copy_state_files stands on a table with "
                                  f"a rule choice and names the kinds of "
                                  f"{', '.join(COPY_STATE_ROLES)}; the paths of the "
                                  f"segments and of the karyotype have one *")
            form["copy_state_files"] = roles
        if "copy_state" in of:
            if form["shape"] not in ("grid", "browser"):
                raise ConfigError(f"{where}: copy_state stands on a table shown as "
                                  f"a grid or as a browser")
            form["copy_state"] = self.read_copy_state(table, of["copy_state"], made,
                                                      rules, where)
        if "copies_here" in of:
            named, state = of["copies_here"].split(), form["copy_state"] or {}
            if len(named) != 2 or any(not COLUMN_NAME.match(n) for n in named) or not state.get("label") or not state.get("measured"):
                raise ConfigError(f"{where}: copies_here is CALL RATIO, two columns, on a table whose copy_state "
                                  f"has a label and a measured level")
            form["copies_here"] = {"call": named[0], "ratio": named[1], "level": state["measured"]["log2"],
                                   "expected": state["measured"]["expected"]}
        if "copies_of" in of:
            if "copies_here" not in rules.get(of["copies_of"], {}) or "changes_of" not in of:
                raise ConfigError(f"{where}: copies_of names a table with the rule copies_here, on a table with changes_of")
            form["copies_of"] = of["copies_of"]

    def read_copy_state(self, table, text, made, rules, where):
        """The rule copy_state of a table, read."""
        items = [i.split() for i in text.split(";") if i.strip()]
        rule = {"table": None, "parts": [], "label": None, "position": None,
                "measured": None, "after": None}
        problem = None
        if items and len(items[0]) == 1:
            rule["table"] = items[0][0]
        for words in items[1:]:
            word, rest = words[0], words[1:]
            if any(not COLUMN_NAME.match(w) for w in rest
                   if not (word == "parts" or w == "in")):
                problem = f"{' '.join(words)!r}"
            elif word == "parts" and len(rest) == 1 and not rule["parts"]:
                rule["parts"] = [p for p in rest[0].split(",") if p]
            elif word == "label" and len(rest) == 3 and rest[1] == "in" \
                    and not rule["label"]:
                rule["label"] = {"column": rest[0], "intervals": rest[2]}
            elif word == "position" and len(rest) == 2 and not rule["position"]:
                rule["position"] = {"chrom": rest[0], "pos": rest[1]}
            elif word == "measured" and len(rest) == 2 and not rule["measured"]:
                rule["measured"] = {"log2": rest[0], "expected": rest[1]}
            elif word == "after" and len(rest) == 1 and not rule["after"]:
                rule["after"] = rest[0]
            else:
                problem = f"{' '.join(words)!r}"
        if problem or not rule["table"] or not rule["parts"] \
                or bool(rule["label"]) == bool(rule["position"]) \
                or bool(rule["measured"]) != ("mean_copies" in rule["parts"]):
            raise ConfigError(
                f"{where}: copy_state is TABLE; parts PART,PART; label COLUMN in "
                f"FILE or position COLUMN COLUMN; measured COLUMN COLUMN with the "
                f"part mean_copies and only with it; after COLUMN"
                + (f" (not read: {problem})" if problem else ""))
        source = rule["table"]
        if made or source == table or "copy_state_files" not in rules.get(source, {}):
            raise ConfigError(f"{where}: copy_state {source}: on a table read from "
                              f"files, and {source} is a table with the rule "
                              f"copy_state_files")
        return rule

    def read_page_views(self, tabs, taken):
        """self.page_views: the views that show pages another tool wrote,
        whole and from the report's own folder, each with its pages, from
        report_page_views.tsv where the folder holds it. A page is the one
        file of its kind that is no index of pages; the folder says where
        the report keeps it ({case} is the case), so that two pages that
        link each other lie as their tool laid them."""
        path = self.assets / "report_page_views.tsv"
        if not path.is_file():
            return
        self.files["page_views"] = path
        views, places = {}, set()
        for r in read_asset(path, PAGE_VIEW_COLUMNS):
            where = f"report_page_views.tsv, {r['view']}.{r['page']}"
            if not NAME.match(r["view"]) or not NAME.match(r["page"]):
                raise ConfigError(f"{where}: not a name")
            if r["view"] in taken:
                raise ConfigError(f"{where}: a table has that name")
            if r["tab"] not in tabs:
                raise ConfigError(f"{where}: no tab {r['tab']}")
            if r["kind"] not in self.inputs:
                raise ConfigError(f"{where}: no kind {r['kind']} in "
                                  f"report_inputs.tsv")
            if self.inputs[r["kind"]]["use"] != "page":
                raise ConfigError(f"{where}: the kind {r['kind']} is not a page "
                                  f"in report_inputs.tsv")
            folder = r["folder"].strip()
            if not PAGE_FOLDER.match(folder) or folder.replace("{case}", "").count("{") \
                    or folder.replace("{case}", "").count("}"):
                raise ConfigError(f"{where}: folder is a path below the report, "
                                  f"with {{case}} for the case, not {folder!r}")
            view = views.setdefault(r["view"], {
                "id": r["view"], "tab": r["tab"], "title": r["title"],
                "order": whole(r["order"], f"{where}, order"),
                "about": r["about"], "pages": []})
            if (view["tab"], view["title"], view["about"]) != \
                    (r["tab"], r["title"], r["about"]) or \
                    view["order"] != whole(r["order"], f"{where}, order"):
                raise ConfigError(f"{where}: the rows of one view differ in "
                                  f"tab, order, title or about")
            if any(p["id"] == r["page"] for p in view["pages"]):
                raise ConfigError(f"{where}: listed twice")
            if r["kind"] in places:
                raise ConfigError(f"{where}: the kind {r['kind']} is shown twice")
            places.add(r["kind"])
            view["pages"].append({
                "id": r["page"], "order": whole(r["page_order"], f"{where}, page_order"),
                "kind": r["kind"], "folder": folder, "label": r["label"],
                "about": r["page_about"]})
        for view in views.values():
            view["pages"].sort(key=lambda p: p["order"])
        self.page_views = sorted(views.values(),
                                 key=lambda v: (tabs.index(v["tab"]), v["order"]))

    def check_events(self, table, form, spec, where):
        """A table shown as events has its cells and its words, and its
        controls start on the starting view of the table."""
        if not form["cells"]["row"]:
            raise ConfigError(f"{where}: shape events, and no cell in "
                              f"report_form_cells.tsv")
        for cell in form["cells"]["excluded"]:
            if cell["kind"] in ("open", "pages", "include", "index") or cell["sort"] \
                    or (cell["kind"] == "reason") == bool(cell["columns"]):
                raise ConfigError(f"report_form_cells.tsv, {table}.excluded.{cell['cell']}: a cell of an excluded "
                                  f"event is printed, has no sort, and reads columns unless it is the reason")
        texts = form["texts"]
        for part, names in (("title", EVENT_TITLES), ("label", EVENT_LABELS)):
            have = {name for _o, name, _w in texts.get(part, [])}
            absent = [n for n in names if n not in have]
            if absent:
                raise ConfigError(f"report_form_texts.tsv, table {table}: no "
                                  f"{part} {', '.join(absent)}")
        if len(texts.get("header", [])) != 1:
            raise ConfigError(f"report_form_texts.tsv, table {table}: one header "
                              f"line")
        self.check_controls(form, spec, where)

    def check_browser(self, table, form, spec, where):
        """A table shown as a browser has the cells of its excluded rows,
        its words and a menu of sorts that holds its starting sort; a mark
        stands at the head or the foot of a card or in a cell that is
        there."""
        browser = form["browser"]
        if form["made_from"] or form["choice"] or form["follows"] or form["pictures"]:
            raise ConfigError(f"{where}: a browser is read from files, and has "
                              f"neither a choice nor pictures")
        if not form["cells"]["excluded"] or form["cells"]["row"] or form["cells"]["record"]:
            raise ConfigError(f"{where}: shape browser: cells of the part "
                              f"excluded in report_form_cells.tsv, and none "
                              f"of the parts row and record")
        named = set()
        for cell in form["cells"]["excluded"]:
            if cell["kind"] not in PRINT_KINDS or cell["sort"]:
                raise ConfigError(
                    f"report_form_cells.tsv, {table}.excluded.{cell['cell']}: a "
                    f"cell of a browser is one of {', '.join(PRINT_KINDS)} and "
                    f"has no sort")
            if (cell["kind"] in ("index", "reason")) == bool(cell["columns"]):
                raise ConfigError(
                    f"report_form_cells.tsv, {table}.excluded.{cell['cell']}: the "
                    f"kinds index and reason read no column, every other "
                    f"kind at least one")
            named.add(cell["cell"])
        have = {name for _o, name, _w in form["texts"].get("label", [])}
        absent = [n for n in BROWSER_LABELS if n not in have]
        if absent:
            raise ConfigError(f"report_form_texts.tsv, table {table}: no label "
                              f"{', '.join(absent)}")
        if not any(s["sort"] == spec["default_sort"] for s in browser["sorts"]):
            raise ConfigError(f"{where}: default_sort of report_tables.tsv is none "
                              f"of the sorts of its menu: the page would not start "
                              f"on the starting view")
        for mark in browser["marks"]:
            stray = [p for p in mark["places"] if p not in MARK_PLACES and p not in named]
            if stray:
                raise ConfigError(f"{where}, mark:{mark['name']}: no place "
                                  f"{', '.join(stray)}: line, record or a cell of "
                                  f"an excluded row")
        left = browser["left_out"]
        if left and not any(c["name"] == left["control"] and c["kind"] == "ticks"
                            and c["start"] != ANY for c in form["controls"]):
            raise ConfigError(f"{where}: left_out: {left['control']} is not a list of ticks "
                              f"that starts with a value not ticked")
        if browser["tier"] and not form["blocks"]:
            raise ConfigError(f"{where}: tier_from, and the table has no rule blocks")
        if any(link["blocks"] for link in browser["links"]) and not form["blocks"]:
            raise ConfigError(f"{where}: a link reads the block of a service, and "
                              f"the table has no rule blocks")
        self.check_controls(form, spec, where)

    def check_controls(self, form, spec, where):
        """The controls of a form do not contradict each other and start on
        the starting view of the table."""
        shown, lowest = set(), set()
        for control in form["controls"]:
            if control["kind"] == "show":
                for button in control["buttons"]:
                    shown |= set(button["filters"])
            elif control["column"] in lowest:
                raise ConfigError(f"{where}: two controls on {control['column']}")
            else:
                lowest.add(control["column"])
        if sum(c["kind"] == "show" for c in form["controls"]) > 1:
            raise ConfigError(f"{where}: more than one set of show buttons")
        if shown & lowest:
            raise ConfigError(f"{where}: {', '.join(sorted(shown & lowest))} is "
                              f"both in a show button and in a lowest or a "
                              f"highest value")
        start = control_filters(form["controls"])
        if start != spec["default_filters"]:
            raise ConfigError(
                f"{where}: the controls start on {start}, and default_filter of "
                f"report_tables.tsv is {spec['default_filters']}: the page would "
                f"not start on the starting view")

    def kind_pattern(self, kind, case):
        """The file name of a kind for a case, as a pattern: the last part
        of its path with {id} filled in. Each * is a group."""
        name = self.inputs[kind]["path"].rstrip("/").rsplit("/", 1)[-1]
        name = name.replace("{id}", case)
        return re.compile("^" + "(.*)".join(re.escape(p) for p in name.split("*")) + "$")
