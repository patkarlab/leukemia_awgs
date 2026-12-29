#!/usr/bin/env python3
"""
classifier_gaps.py

What a methylation classifier cannot say: the lesions it has no class for
(assets/report_classifier_gaps.tsv), and which of them are found in the
sample. A classifier that was trained without a lesion gives the nearest class
it has; where the lesion is found by another way, the report says beside the
result that the classifier has no class for it. The page works the same out
(gaps of report_page.js) when the reader chooses another hypothesis; the printer
without a browser uses this module.
"""

from __future__ import annotations

from pathlib import Path

import column_store
import report_config
import table_view

FILE = "report_classifier_gaps.tsv"
COLUMNS = ["classifier", "lesion", "table", "where", "at_least", "only_where", "basis"]
# The table of the classifiers and the column that names the tool.
OF, NAME = "methylation_classifiers", "addon"


class GapError(Exception):
    pass


def read(cfg):
    """The rows of the asset table, or [] where the folder has none."""
    path = cfg.assets / FILE
    if not path.is_file():
        return []
    cfg.files["classifier_gaps"] = path
    tables, out = {t["id"] for t in cfg.tables}, []
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{FILE}, {row['classifier']}, {row['lesion']}"
        if row["table"] not in tables or OF not in tables:
            raise GapError(f"{where}: {row['table']} is no table of the report")
        out.append({"classifier": row["classifier"], "lesion": row["lesion"], "table": row["table"],
                    "filters": report_config.parse_filter(row["where"], f"{where}, where"),
                    "at_least": report_config.whole(row["at_least"], f"{where}, at_least"),
                    "only": report_config.parse_filter(row["only_where"], f"{where}, only_where")})
    return out


def check(gaps, entries):
    """The columns the rows read are columns of their tables."""
    for gap in gaps:
        for table, filters in ((gap["table"], gap["filters"]), (OF, gap["only"])):
            entry = entries.get(table) or {}
            absent = [c for c in filters if entry.get("status") == "built" and c not in entry["columns"]]
            if absent:
                raise GapError(f"{FILE}, {gap['lesion']}: table {table} has no column {', '.join(absent)}")


def rows_of(spec, report, filters, chosen, words):
    """The rows of the starting view of a table that meet `filters`."""
    follows = (spec.get("form") or {}).get("follows")
    view = dict(spec.get("default_filters") or {}, **filters)
    if follows and follows["table"] in chosen:
        view[follows["column"]] = {"kind": "in", "values": [chosen[follows["table"]]] + [
            v for v in [follows.get("every")] if v]}
    names = list(dict.fromkeys(list(view)))
    cells = column_store.read_columns(Path(report) / "data", spec["id"], spec["files"], spec["rows"], names)
    return list(table_view.evaluate(cells, {"filters": view, "sort": []}, words)) if names else list(range(spec["rows"]))


def found(manifest, report, chosen) -> dict:
    """{classifier: [lesion]}: the lesions found in the sample that the
    classifier has no class for, under the rows chosen ({table: key})."""
    specs = {t["id"]: t for t in manifest["tables"] if t["status"] == "built"}
    words, out = set(manifest["words"]), {}
    if OF not in specs:
        return out
    for gap in manifest.get("classifier_gaps") or []:
        if gap["table"] not in specs or gap["lesion"] in out.get(gap["classifier"], []):
            continue
        beside = dict(gap["only"], **{NAME: {"kind": "in", "values": [gap["classifier"]]}})
        if rows_of(dict(specs[OF], default_filters={}), report, beside, {}, words) \
                and len(rows_of(specs[gap["table"]], report, gap["filters"], chosen, words)) >= gap["at_least"]:
            out.setdefault(gap["classifier"], []).append(gap["lesion"])
    return out
