#!/usr/bin/env python3
"""The table of the files a run publishes, and of what the report reads.

One row per kind of file: where a step publishes it under the output
folder, which step, when that step runs, whether the file must then be
there, how the report uses it and which tabs read it. This module is the
one reader of that table; the grammar of its cells is written here and
nowhere else.

Cells
-----
kind      a short name, unique: lower case letters, digits, underscores.
scope     "sample" (one per sample; the path names {id}) or "run".
path      the published path under the output folder. {id} is the sample,
          {panel} the panel. A "*" stands for any text inside one name of
          the path. A path that ends in "/" is a folder with all it holds.
step      the step that publishes the file. Several steps joined by "|"
          where the keys of a panel decide which of them publishes it.
          "Nextflow" for the records that Nextflow writes itself.
expected  when the step runs, for a run that builds the report: "always",
          or conditions joined by " and ". A condition is the name of a
          parameter (it is on), "not" and a parameter (it is off),
          "panel" and a key of the panel block (the panel names it), or
          "not panel" and such a key (the panel does not name it).
required  "yes": when the step runs the file is there. "no": the step
          writes it only where it has something to write.
use       "table" (its rows are a table of a tab), "facts" (values are
          read from it), "drawn" (its values are drawn in the page),
          "picture", "page" (a page that is linked) or "listed" (shown in
          the list of files and read by nothing).
tabs      the tabs that read it, by their key in the table of tabs,
          joined by ",". A kind that is "listed" names the files tab.
what      one line for the reader.

Called as a command it reads the table (and the table of tabs, when one
is given), prints the number of kinds and exits 1 on the first error.
"""

import argparse
import re
import sys

__version__ = "0.3.0"

COLUMNS = ("kind", "scope", "path", "step", "expected", "required", "use",
           "tabs", "what")
SCOPES = ("sample", "run")
REQUIRED = ("yes", "no")
USES = ("table", "facts", "drawn", "picture", "page", "listed")
LISTED = "listed"
ALWAYS = "always"
SELF_WRITTEN = "Nextflow"
SAMPLE = "{id}"
PANEL = "{panel}"

TAB_COLUMNS = ("tab", "order", "title", "first", "empty")
YES_NO = ("yes", "no")

_KIND = re.compile(r"^[a-z][a-z0-9_]*$")
_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
_STEP = re.compile(r"^[A-Z][A-Z0-9_]*$")
_WORDS = ("always", "and", "not", "panel")
_PLACEHOLDER = re.compile(r"\{[^}]*\}")


def _rows(path, columns, may=()):
    """The rows of a table with comment lines, as (line number, dict). The
    columns named in `may` may stand after the others."""
    header = None
    with open(path) as handle:
        for number, line in enumerate(handle, 1):
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            cells = line.split("\t")
            if header is None:
                if tuple(cells) not in (tuple(columns), tuple(columns) + tuple(may)):
                    raise ValueError(
                        "%s line %d: the columns are %s, expected %s"
                        % (path, number, ", ".join(cells), ", ".join(columns)))
                header = cells
                continue
            if len(cells) != len(header):
                raise ValueError("%s line %d: %d cells, expected %d"
                                 % (path, number, len(cells), len(header)))
            for name, cell in zip(header, cells):
                if cell.strip() == "" or cell != cell.strip():
                    raise ValueError(
                        "%s line %d: the cell of %s is empty or padded"
                        % (path, number, name))
            yield number, dict(zip(header, cells))
    if header is None:
        raise ValueError("%s: no header line" % path)


def load_tabs(path):
    """The tabs of the report in their order: a list of dicts.

    first is "yes" on the one tab the report opens on; empty is what a tab
    says while no table of it is in the report.
    """
    tabs, seen, orders = [], set(), set()
    for number, row in _rows(path, TAB_COLUMNS, may=("count",)):
        where = "%s line %d" % (path, number)
        if not _NAME.match(row["tab"]):
            raise ValueError("%s: tab %r is not a key" % (where, row["tab"]))
        if row["tab"] in seen:
            raise ValueError("%s: tab %r is there twice" % (where, row["tab"]))
        if not row["order"].isdigit() or row["order"] in orders:
            raise ValueError("%s: order %r is not a number of its own"
                             % (where, row["order"]))
        if row["first"] not in YES_NO:
            raise ValueError("%s: first is %r, not yes or no"
                             % (where, row["first"]))
        seen.add(row["tab"])
        orders.add(row["order"])
        tabs.append(row)
    if not tabs:
        raise ValueError("%s: no tab" % path)
    opened = [row["tab"] for row in tabs if row["first"] == "yes"]
    if len(opened) != 1:
        raise ValueError("%s: one tab is first, not %d (%s)"
                         % (path, len(opened), ", ".join(opened) or "none"))
    tabs.sort(key=lambda row: int(row["order"]))
    return tabs


def _is_name(word):
    return bool(_NAME.match(word)) and word not in _WORDS


def parse_expected(text):
    """The conditions of an expected cell: (what, name, wanted) triples.

    what is "parameter" or "panel". An empty list is "always".
    """
    if text == ALWAYS:
        return []
    conditions = []
    for part in text.split(" and "):
        words = part.split(" ")
        if len(words) == 1 and _is_name(words[0]):
            conditions.append(("parameter", words[0], True))
        elif len(words) == 2 and words[0] == "not" and _is_name(words[1]):
            conditions.append(("parameter", words[1], False))
        elif len(words) == 2 and words[0] == "panel" and _is_name(words[1]):
            conditions.append(("panel", words[1], True))
        elif len(words) == 3 and words[:2] == ["not", "panel"] and _is_name(words[2]):
            conditions.append(("panel", words[2], False))
        else:
            raise ValueError("condition %r is not read" % part)
    return conditions


def unmet(conditions, parameters, panel):
    """The conditions that do not hold, as the words of the table.

    parameters: name -> value of the run. panel: key -> value of the panel
    block of the sample. A name that is absent counts as off.
    """
    words = []
    for what, name, wanted in conditions:
        if what == "panel":
            if bool(panel.get(name)) != wanted:
                words.append(("panel %s" if wanted else "not panel %s") % name)
        elif bool(parameters.get(name)) != wanted:
            words.append(name if wanted else "not %s" % name)
    return words


def steps_of(row):
    """The steps a row names."""
    return row["step"].split("|")


def fill(path, sample=None, panel=None):
    """The path with the sample and the panel written in."""
    if sample is not None:
        path = path.replace(SAMPLE, sample)
    if panel is not None:
        path = path.replace(PANEL, panel)
    return path


def as_regex(path, sample=None, panel=None):
    """A compiled pattern for the published paths a row describes.

    A placeholder that is not given matches any text inside one name.
    """
    folder = path.endswith("/")
    out = []
    for piece in re.split(r"(\*|\{id\}|\{panel\})", path):
        if piece == "*":
            out.append("[^/]*")
        elif piece == SAMPLE:
            out.append(re.escape(sample) if sample is not None else "[^/]+")
        elif piece == PANEL:
            out.append(re.escape(panel) if panel is not None else "[^/]+")
        else:
            out.append(re.escape(piece))
    return re.compile("^" + "".join(out) + (".+" if folder else "") + "$")


def matches(row, published, sample=None, panel=None):
    """True when a published path (relative, "/"-joined) is of this kind."""
    return bool(as_regex(row["path"], sample, panel).match(published))


def load(path, tabs=None):
    """The rows of the table, checked: a list of dicts in file order.

    tabs: the keys of the table of tabs. When given, every tab a row
    names must be one of them.
    """
    rows, kinds, paths = [], set(), set()
    for number, row in _rows(path, COLUMNS):
        where = "%s line %d" % (path, number)
        if not _KIND.match(row["kind"]):
            raise ValueError("%s: kind %r is not a name" % (where, row["kind"]))
        if row["kind"] in kinds:
            raise ValueError("%s: kind %r is there twice" % (where, row["kind"]))
        if row["path"] in paths:
            raise ValueError("%s: path %r is there twice" % (where, row["path"]))
        if row["scope"] not in SCOPES:
            raise ValueError("%s: scope %r" % (where, row["scope"]))
        if row["required"] not in REQUIRED:
            raise ValueError("%s: required %r" % (where, row["required"]))
        if row["use"] not in USES:
            raise ValueError("%s: use %r" % (where, row["use"]))
        target = row["path"]
        if target.startswith("/") or "//" in target or ".." in target.split("/"):
            raise ValueError("%s: path %r is not a path under the output "
                             "folder" % (where, target))
        for placeholder in _PLACEHOLDER.findall(target):
            if placeholder not in (SAMPLE, PANEL):
                raise ValueError("%s: placeholder %s is not known"
                                 % (where, placeholder))
        if (row["scope"] == "sample") != (SAMPLE in target):
            raise ValueError("%s: a path names %s when, and only when, its "
                             "scope is sample" % (where, SAMPLE))
        for step in steps_of(row):
            if step != SELF_WRITTEN and not _STEP.match(step):
                raise ValueError("%s: step %r is not a step name"
                                 % (where, step))
        try:
            row["conditions"] = parse_expected(row["expected"])
        except ValueError as problem:
            raise ValueError("%s: %s" % (where, problem))
        named = row["tabs"].split(",")
        if len(set(named)) != len(named):
            raise ValueError("%s: a tab is named twice" % where)
        if tabs is not None:
            for tab in named:
                if tab not in tabs:
                    raise ValueError("%s: tab %r is not in the table of tabs"
                                     % (where, tab))
        row["tab_list"] = named
        kinds.add(row["kind"])
        paths.add(row["path"])
        rows.append(row)
    if not rows:
        raise ValueError("%s: no row" % path)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("table", help="the table of inputs")
    parser.add_argument("--tabs", help="the table of tabs")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    try:
        keys = None
        if args.tabs:
            keys = [row["tab"] for row in load_tabs(args.tabs)]
        rows = load(args.table, keys)
    except (OSError, ValueError) as problem:
        print("report_inputs: %s" % problem, file=sys.stderr)
        return 1
    read = sum(1 for row in rows if row["use"] != LISTED)
    print("%d kinds: %d read by a tab, %d listed%s"
          % (len(rows), read, len(rows) - read,
             "; %d tabs" % len(keys) if keys is not None else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
