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
as the junction records of several callers are one junction.

Nothing is filtered and no finding is changed by these columns.
"""

from __future__ import annotations

import column_store

NOT_COUNTED = "not counted"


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
