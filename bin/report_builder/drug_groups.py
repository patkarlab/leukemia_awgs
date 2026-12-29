#!/usr/bin/env python3
"""
drug_groups.py

The groups of drugs of the tab Pharmacogenomics, in the order of their buttons
(assets/report_drug_groups.tsv). Which entry belongs to which group is a column of
the table of the entries (bin/pgx_entries.py); a group of an entry that is not in
the list stops the builder.
"""

from __future__ import annotations

import report_config

FILE = "report_drug_groups.tsv"
COLUMNS = ["group", "order"]
TABLE, COLUMN, JOIN = "pgx_entries", "drug_groups", "|"


class DrugGroupError(Exception):
    pass


def read(cfg):
    """The names of the groups in their order, or None where the folder of assets has
    no list."""
    path = cfg.assets / FILE
    if not path.is_file():
        return None
    cfg.files["drug_groups"] = path
    rows = sorted((report_config.whole(r["order"], f"{FILE}, {r['group']}"), r["group"]) for r in report_config.read_asset(path, COLUMNS))
    names = [name for _order, name in rows]
    if len(set(names)) != len(names) or len({order for order, _name in rows}) != len(rows):
        raise DrugGroupError(f"{FILE}: a group or a place is listed twice")
    return names


def make(cfg, held):
    """The entry of the manifest: the groups, held against the cells of the entries."""
    names, table = read(cfg), held.get(TABLE)
    if names is not None and table is not None and table["rows"]:
        if COLUMN not in table["names"]:
            raise DrugGroupError(f"{TABLE}: no column {COLUMN}")
        strange = sorted({g for cell in table["column"](COLUMN) for g in cell.split(JOIN)} - set(names))
        if strange:
            raise DrugGroupError(f"{FILE}: no row for the group {', '.join(strange)}")
    return names
