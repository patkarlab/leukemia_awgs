#!/usr/bin/env python3
"""
disease_group.py

The disease group a sample sheet names (column disease_group), one of the virtual panels
of the panel. The report opens with the button of that panel chosen and says so. It is a
starting view and no more: no table is made smaller, the findings outside the group are
counted beside the buttons, and "Clear all filters" shows every gene.

What else a disease group brings is a row of report_disease_groups.tsv: what its samples
are made of, the share of tumour cells that is low for them, the sentences of the risk rules
that always stand on the card (risk_group.py), and words over one table.

It is read from the row of the sample sheet that the report has for its tab of the case.
Without a value there is no entry in the manifest and the report opens on all genes.
"""

from __future__ import annotations

import report_config

KIND = "sample_sheet"
COLUMN = "disease_group"
COLUMNS = ["item", "column", "value", "about"]
# What the sheet's table writes for a cell that states nothing (bin/sample_sheet_row.py).
NOT_STATED = "not stated"
FILE = "report_disease_groups.tsv"
NOTE_COLUMNS = ["group", "material", "low_share", "low_words", "always", "table", "table_words", "basis"]
TEXTS = ("group_opened", "group_named", "group_outside", "group_none_outside", "group_show_all", "group_show_it", "group_header")


class DiseaseGroupError(Exception):
    pass


def notes(cfg, name):
    """The row of the asset table for a disease group: {material, low_share, low_words, always,
    table, table_words}; None without one."""
    path = cfg.assets / FILE
    if not path.is_file():
        return None
    cfg.files["disease_groups"] = path
    rows = report_config.read_asset(path, NOTE_COLUMNS)
    if len({r["group"] for r in rows}) != len(rows):
        raise DiseaseGroupError(f"{FILE}: a group is listed twice")
    for row in rows:
        where = f"{FILE}, {row['group']}"
        try:
            row["low_share"] = float(row["low_share"])
        except ValueError:
            raise DiseaseGroupError(f"{where}: low_share is a number of percent") from None
        if row["table"] not in cfg.columns:
            raise DiseaseGroupError(f"{where}: no table {row['table']}")
        row["always"] = [s.strip() for s in row["always"].split("|")]
    return next((r for r in rows if r["group"].casefold() == name.casefold()), None)


def read(inputs, groups, bar, labels):
    """{name, note, control} of the group, or None where the sheet names none. `control`
    is the filter of the virtual panels that starts on it, None where the report has no
    such filter."""
    files = inputs.get(KIND) or []
    if not files:
        return None
    try:
        rows = report_config.read_asset(files[0], COLUMNS)
    except report_config.ConfigError as exc:
        raise DiseaseGroupError(str(exc)) from exc
    stated = [r["value"].strip() for r in rows if r["column"] == COLUMN and r["value"].strip() != NOT_STATED]
    if not stated:
        return None
    known = {g["name"]: g for g in groups["groups"]} if groups else {}
    if len(stated) != 1 or stated[0] not in known:
        raise DiseaseGroupError(f"{files[0].name}: {COLUMN} is {', '.join(stated)}; the virtual panels are {', '.join(known) or 'none'}")
    lacking = [name for name in TEXTS if name not in labels]
    if lacking:
        raise DiseaseGroupError(f"report_texts.tsv: no text label_{', label_'.join(lacking)}")
    control = next((c["name"] for c in bar or [] if c["kind"] == "panels"), None)
    return {"name": stated[0], "note": known[stated[0]]["note"], "control": control}
