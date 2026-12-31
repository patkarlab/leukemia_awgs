#!/usr/bin/env python3
"""
partly_covered.py

Genes of a panel that the run cannot read as a whole, with the words of the
laboratory for each. The table is the panel's own: the key partly_covered_genes
of its block (conf/panels.config) names it, with the columns

  gene    an entry of the panel, each once
  words   what the reader is told
  basis   where that is taken from; a table without this column says nothing of it.
          Any further column of the table is the panel's and is not read

The words stand beside the gene in the list of the genes, in every row that
names it (the column partly_covered, by the rule of that name in
report_forms.tsv), in the final report where such a row is included, and once on
the tab of the quality. A panel without the table prints nothing. Nothing is
filtered and no finding is changed by it.
"""

from __future__ import annotations

import gene_findings
import report_config

KEY = "partly_covered_genes"
COLUMNS = ["gene", "words"]
BASIS = "basis"
COLUMN = "partly_covered"
# A cell of the column in a row that names no such gene: a word of report_words.tsv.
NOT_LISTED = "none"


class PartlyCoveredError(Exception):
    pass


def read(rule_files, groups=None):
    """[{gene, words, basis}] of the table of the panel; [] where it has none. Each
    gene is an entry of the panel where its entries are known."""
    path = (rule_files or {}).get(KEY)
    if path is None:
        return []
    try:
        rows = [dict({c: row[c].strip() for c in COLUMNS}, basis=(row.get(BASIS) or "").strip())
                for row in report_config.read_asset(path, COLUMNS)]
    except report_config.ConfigError as exc:
        raise PartlyCoveredError(str(exc)) from exc
    genes = [row["gene"] for row in rows]
    twice = sorted({g for g in genes if genes.count(g) > 1})
    if twice:
        raise PartlyCoveredError(f"{KEY}: listed twice: {', '.join(twice)}")
    absent = [g for g in genes if groups is not None and g not in groups["genes"]]
    if absent:
        raise PartlyCoveredError(f"{KEY}: no entry of the panel: {', '.join(absent)}")
    return rows


def cells(tid, rule, table, listed, words):
    """The cells of the column. `rule` is [(column, alone)]: a cell of the column names
    genes; with `alone` it does so only where it is one name, since a longer cell there is
    the label of a region and not a statement about each of its genes."""
    lacking = [c for c, _alone in rule if c not in table.names]
    if lacking:
        raise PartlyCoveredError(f"table {tid}: no column {', '.join(lacking)} (partly_covered of report_forms.tsv)")
    said = {row["gene"]: row["words"] for row in listed}
    if not said:
        return [NOT_LISTED] * table.rows
    held, words, out = [(table.column(c), alone) for c, alone in rule], set(words), []
    for r in range(table.rows):
        named = []
        for column, alone in held:
            named += [column[r].strip()] if alone else gene_findings.names_in([column[r]], words)
        out.append(" ".join(said[g] for g in dict.fromkeys(named) if g in said) or NOT_LISTED)
    return out
