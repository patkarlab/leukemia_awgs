#!/usr/bin/env python3
"""
facts_beside.py

Facts that a step of their own reads from the alignments, beside the findings they are of.
The rule `facts_from` of assets/report_forms.tsv says for a table

  KIND; KEY|KEY; COLUMN|COLUMN

the kind of file the facts are in (assets/report_inputs.tsv), the columns that name a row
both in the table and in that file, and the columns the table gets. A row of the table that
the file does not name, and every row where the run wrote no such file, reads NOT_COUNTED,
a word of report_words.tsv. The file has one row for each key; the table may have several,
as the junction records of several callers are one junction. A table that gets facts from
several kinds of file has a rule for each: facts_from, facts_from:NAME. A rule that ends in
"; only with the file" gives a case without a file of that kind no column at all: the
step does not run for its panel, and a column of "not counted" would say nothing.

Nothing is filtered and no finding is changed by these columns.

The rule `added_line` of the same table

  COLUMN: COLUMN = VALUE unless COLUMN = VALUE => WORDS

gives the table one column more: the words, in every row where the first condition holds and the
second does not, else NONE. It is how a table says that what is known of a place is not
borne out by the reads. A column the table does not have (a panel without the
table it comes from) holds in no row.
"""

from __future__ import annotations

import re

import column_store

NOT_COUNTED = "not counted"
NONE = "none"
ONLY_WITH = "only with the file"
ADDED_LINE = re.compile(r"^(\w+): (\w+) = (.+?) unless (\w+) = (.+?) => (.+)$")


class FactsError(Exception):
    pass


def cells(tid, rule, table, inputs):
    """{column: its cells} for the rows of a table, from the files of the rule's kind."""
    where = f"table {tid}, facts_from of report_forms.tsv"
    lacking = [c for c in rule["key"] if c not in table.names]
    if lacking:
        raise FactsError(f"{where}: no column {', '.join(lacking)}")
    said = {}
    for path in inputs.get(rule["kind"], []):
        source = column_store.read_source(path)
        absent = [c for c in rule["key"] + rule["columns"] if c not in source.names]
        if absent:
            raise FactsError(f"{where}: {path.name} has no column {', '.join(absent)}")
        for key, of in zip(zip(*(source.column(c) for c in rule["key"])), zip(*(source.column(c) for c in rule["columns"]))):
            if key in said:
                raise FactsError(f"{where}: {path.name} names a row twice")
            said[key] = of
    none = (NOT_COUNTED,) * len(rule["columns"])
    rows = [said.get(key, none) for key in zip(*(table.column(c) for c in rule["key"]))]
    return {name: [row[n] for row in rows] for n, name in enumerate(rule["columns"])}


def without_file(cfg, inputs):
    """Takes the columns of every rule that asks for its file out of the tables of `cfg`, where the case has none."""
    for tid, form in cfg.forms.items():
        gone = [r for r in form["facts_from"] if r["only_with"] and not inputs.get(r["kind"])]
        if gone:
            cfg.leave_out(tid, [c for r in gone for c in r["columns"]])
            form["facts_from"] = [r for r in form["facts_from"] if r not in gone]


def parse_line(text):
    """The rule added_line, or None where it is not written as above."""
    found = ADDED_LINE.match(text.strip())
    return dict(zip(("column", "where", "is", "unless", "reads", "words"), found.groups())) if found else None


def line_cells(rule, table):
    """The cells of the column that the rule added_line makes."""
    def of(name):
        return table.column(name) if name in table.names else [""] * table.rows
    return [rule["words"] if one == rule["is"] and other != rule["reads"] else NONE for one, other in zip(of(rule["where"]), of(rule["unless"]))]
