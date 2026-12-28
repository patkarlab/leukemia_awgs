#!/usr/bin/env python3
"""
The copies of a gene are those of the chosen hypothesis, on every table.

The gene-level step reads a region against its own chromosome. On a chromosome that is
lost as a whole every gene reads "no change" and a level near two, which the report
printed as copies. The builder now makes the columns copies_here, copies_here_said,
copies_measured_here and against_own_chromosome (region_copies.py; rule copies_here of
report_forms.tsv) for every hypothesis; the copies of a stretch inside a gene (rule
copies_of) and of the highlighted genes are those of the region under the hypothesis.
The check of a built report works them out again.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

B = "bin/report_builder/"
EDITS = {
    B + "report_config.py": [
        ("""  index_of      `TABLE as NAME label COLUMN|COLUMN; TABLE as NAME label COLUMN`:
""", """  copies_here   on a table of regions with copy_state, a label and a measured level:
                `CALL RATIO`, the columns of the call and of the level against the
                own chromosome. The copies of each region under every hypothesis,
                with the reason, are written beside the copy state
                (region_copies.py)
  copies_of     on a table with changes_of: the table with copies_here whose
                regions its rows lie in. The copies of a stretch inside a region
                are those of the region times its level, and follow the choice

  index_of      `TABLE as NAME label COLUMN|COLUMN; TABLE as NAME label COLUMN`:
"""),
        ("""              "pictures", "blocks", "copy_state", "copy_state_files", "index_of", "changes_of", "drivers_of",
""", """              "pictures", "blocks", "copy_state", "copy_state_files", "copies_here", "copies_of", "index_of", "changes_of", "drivers_of",
"""),
        ("""                "copy_state": None, "copy_state_files": None,
                "stats": {k[5:]""", """                "copy_state": None, "copy_state_files": None, "copies_here": None, "copies_of": None,
                "stats": {k[5:]"""),
        ("""            "copy_state": None, "copy_state_files": None, "stats": {},
""", """            "copy_state": None, "copy_state_files": None, "copies_here": None, "copies_of": None, "stats": {},
"""),
        ("""            form["copy_state"] = self.read_copy_state(table, of["copy_state"], made,
                                                      rules, where)
""", """            form["copy_state"] = self.read_copy_state(table, of["copy_state"], made,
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
"""),
    ],
    B + "follow_columns.py": [
        ("""def compute(rule, roles, choice, table, keys, inputs, case, label_of, rule_files,
            chosen_wording):
""", """def compute(rule, roles, choice, table, keys, inputs, case, label_of, rule_files,
            chosen_wording, more=None):
"""),
        ("""    `chosen_wording` who selected a hypothesis that is not the pipeline's
    ({start}: the pipeline's).\"\"\"
""", """    `chosen_wording` who selected a hypothesis that is not the pipeline's
    ({start}: the pipeline's). `more(table, intervals of the rows, state,
    karyotype record)` gives further columns read from the same state.\"\"\"
"""),
        ("""            cells[key] = {cols.name(h): by_handle[h] for h in handles}
    return {"names": names, "start": start, "cells": cells}
""", """            cells[key] = {cols.name(h): by_handle[h] for h in handles}
            if more is not None:
                found = more(table, [intervals.get(label) for label in table.column(rule["label"]["column"])], state, karyotype)
                names = names + [n for n in found if n not in names]
                cells[key].update(found)
    return {"names": names, "start": start, "cells": cells}
"""),
    ],
    B + "change_table.py": [
        ("""import gene_groups""", """import gene_groups
import region_copies"""),
        ("""def gene_rows(held, groups=None) -> list:
""", """def gene_rows(held, groups=None, here=None, words=None) -> list:
"""),
        ("""        gene, reading = gene_groups.reading_of(""", """        copies, against = cells["copy_number"][r], cells["copies_expected"][r]
        if here is not None:    # the copies of the region under the hypothesis, times the level of the stretch
            whole, normal = here.get(cells["region"][r], (words["here_not_settled"], against))
            copies, against = region_copies.part_of(whole, copies, against, words), normal
        gene, reading = gene_groups.reading_of("""),
        ("""state=state, size=size_text(size), size_bp=size, copies=cells["copy_number"][r],
            copies_expected=cells["copies_expected"][r], major_minor""", """state=state, size=size_text(size), size_bp=size, copies=copies,
            copies_expected=against, major_minor"""),
        ("""def make(karyotypes, segments, groups=None):
    \"\"\"(names, {name: [cells]}): the changes in the genome by hypothesis, then the
    segments inside genes, those with a junction at their edges first.\"\"\"
""", """def make(karyotypes, segments, groups=None, here=None, words=None):
    \"\"\"(names, {name: [cells]}): the changes in the genome by hypothesis, then the
    segments inside genes, those with a junction at their edges first. `here` gives
    {region: (copies, copies expected)} under one hypothesis (region_copies.py); the
    copies of a segment are then those of its region times its level.\"\"\"
"""),
        ("""gene_rows(segments, groups)
""", """gene_rows(segments, groups, here, words)
"""),
    ],
    B + "gene_groups.py": [
        ("""def drivers(held, regions, bands, segments, changes):
    \"\"\"(names, {name: [cells]}) of the table of the drivers. `regions` is
    {region: [[chrom, start, end], ...]} on the reference of the segments.\"\"\"
""", """def drivers(held, regions, bands, segments, changes, here=None):
    \"\"\"(names, {name: [cells]}) of the table of the drivers. `regions` is
    {region: [[chrom, start, end], ...]} on the reference of the segments.
    `here(hypothesis, region)` gives the copies of the region the report says
    everywhere (region_copies.py), None where it says none.\"\"\"
"""),
        ("""                copies, against = (table_view.to_number(column[n][r]) for n in ("total_copies", "copies_expected"))
""", """                said = (here(hypothesis, region) if here else None) or column["total_copies"][r]
                copies, against = table_view.to_number(said), table_view.to_number(column["copies_expected"][r])
"""),
        ("""                apart = abs((copies or 0) - (against or 0))
""", """                apart = abs((table_view.to_number(column["total_copies"][r]) if copies is None else copies or 0) - (against or 0))
"""),
        ("""                    copies=column["total_copies"][r], copies_expected""", """                    copies=said, copies_expected"""),
    ],
    B + "gene_findings.py": [
        ("""A table that follows the row chosen in another gives the rows of every row that can be
chosen; each names the one it is of.
""", """A table that follows the row chosen in another gives the rows of every row that can be
chosen; each names the one it is of. A row that belongs to every one of them is given
once for each where a cell it says follows the choice.
"""),
        ("""        columns = {}

        def column(name):
            if name not in columns:
                columns[name] = table["column"](name)
            return columns[name]
        follows = forms(row["table"]).get("follows")
""", """        columns, following = {}, table.get("following")

        def column(name, key=None):
            if key is not None and name in following["columns"]:
                return following["cells"][key][name]
            if name not in columns:
                columns[name] = table["column"](name)
            return columns[name]
        follows = forms(row["table"]).get("follows")
        moves = bool(following) and any(c in following["columns"] for c in columns_of(row))
"""),
        ("""            def cell(name, r=r):
                return column(name)[r]
            named = names_in([cell(c) for c in row["genes"]], words)
            region = cell(row["region"]) if row["region"] else ""
            here = entries_for(groups, regions, named, region)
            out.append(dict({c: fill(t, cell, words) for c, t in row["cells"].items()},
                            kind=kinds.index(row["kind"]), table=row["table"], key="|".join(cell(k) for k in entry["key"]),
                            of=of, genes=here, named=[n for n in dict.fromkeys(named) if n not in here] if not here else []))
""", """            keys = [None] if not moves else [of] if of in following["cells"] else list(following["cells"])
            for chosen in keys:
                def cell(name, r=r, chosen=chosen):
                    return column(name, chosen)[r]
                named = names_in([cell(c) for c in row["genes"]], words)
                region = cell(row["region"]) if row["region"] else ""
                here = entries_for(groups, regions, named, region)
                out.append(dict({c: fill(t, cell, words) for c, t in row["cells"].items()},
                                kind=kinds.index(row["kind"]), table=row["table"], key="|".join(cell(k) for k in entry["key"]),
                                of=of if chosen is None else chosen, genes=here,
                                named=[n for n in dict.fromkeys(named) if n not in here] if not here else []))
"""),
    ],
    B + "build_report.py": [
        ("""import overview  # noqa: E402
""", """import overview  # noqa: E402
import region_copies  # noqa: E402
"""),
        ("""def held_table(rows, names, column, sources):
""", """def held_table(rows, names, column, sources, following=None):
"""),
        ("""    the names of the files it was read from. The builder hands in the
    tables it holds, the check the tables it reads back from the report.\"\"\"
    return {"rows": rows, "names": list(names), "column": column,
            "sources": list(sources)}
""", """    the names of the files it was read from. The builder hands in the
    tables it holds, the check the tables it reads back from the report.
    `following` holds the columns that follow a choice for every row that
    can be chosen: {columns, start, cells: {key: {column: [cells]}}}.\"\"\"
    return {"rows": rows, "names": list(names), "column": column,
            "sources": list(sources), "following": following}
"""),
        ("""def changes_table(form, inputs, held, groups=None):
    \"\"\"(names, {name: [cells]}) of the table of the changes of copy number.\"\"\"
    rule = form["changes_of"]
    try:
        return change_table.make(inputs.get(rule["kind"], []), held.get(rule["table"]), groups)
    except change_table.ChangeError as exc:
        raise BuildError(str(exc)) from exc
""", """def copies_here_of(cfg, regions, name, key=None):
    \"\"\"{region: (copies, copies expected)} of a held table with the rule copies_here, for
    one row that can be chosen; without `key` as the table stands.\"\"\"
    cells = regions["following"]["cells"][key] if key is not None else {n: regions["column"](n) for n in region_copies.COLUMNS}
    labels = regions["column"](cfg.form_of(name)["copy_state"]["label"]["column"])
    return dict(zip(labels, zip(cells["copies_here"], cells["copies_here_expected"])))


def region_words(wording):
    try:
        return region_copies.words_of(general_labels(wording))
    except region_copies.RegionError as exc:
        raise BuildError(str(exc)) from exc


def changes_table(cfg, form, inputs, held, groups, wording, key=None):
    \"\"\"(names, {name: [cells]}) of the table of the changes of copy number, as they
    read for the row the pipeline selected, or for `key`.\"\"\"
    rule, name = form["changes_of"], form["copies_of"]
    here = copies_here_of(cfg, held[name], name, key) if name and name in held else None
    try:
        return change_table.make(inputs.get(rule["kind"], []), held.get(rule["table"]), groups, here,
                                 region_words(wording) if here is not None else None)
    except change_table.ChangeError as exc:
        raise BuildError(str(exc)) from exc
"""),
        ("""def drivers_table(form, held, groups, rule_files):
    \"\"\"(names, {name: [cells]}) of the table of the drivers; without the groups,
    the segments, the bands or the regions of the panel it has no row.\"\"\"
""", """def drivers_table(cfg, form, held, groups, rule_files):
    \"\"\"(names, {name: [cells]}) of the table of the drivers; without the groups,
    the segments, the bands or the regions of the panel it has no row. Their copies are
    those of their region where a table of the report says them (rule copies_here).\"\"\"
"""),
        ("""    return gene_groups.drivers(groups, regions, bands, segments, held.get(rule["changes"]))
""", """    said = next(({key: copies_here_of(cfg, table, name, key) for key in table["following"]["cells"]}
                 for name, table in held.items() if cfg.form_of(name)["copies_here"] and table["following"]), {})
    return gene_groups.drivers(groups, regions, bands, segments, held.get(rule["changes"]),
                               lambda key, region: said.get(key, {}).get(region, (None,))[0])
"""),
        ("""def followed_columns(spec, cfg, table, keys, inputs, case, rule_files, wording):
""", """def followed_columns(spec, cfg, table, keys, inputs, case, rule_files, wording, held=None, groups=None):
"""),
        ("""    through this function, from the table as the page holds it.\"\"\"
    tid = spec["id"]
    rule = cfg.form_of(tid)["copy_state"]
""", """    through this function, from the table as the page holds it. The copies of
    a table of changes (rule copies_of) are read from the table of the regions
    in `held`.\"\"\"
    tid = spec["id"]
    form = cfg.form_of(tid)
    if form["copies_of"]:
        regions = (held or {}).get(form["copies_of"]) or {}
        keys = list((regions.get("following") or {}).get("cells") or [None])
        cells = {key: changes_table(cfg, form, inputs, held, groups, wording, key)[1] for key in keys}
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
"""),
        ("""            names, cells = follow_columns.not_assessed(rule, table.rows, rule_files)
""", """            names, cells = follow_columns.not_assessed(rule, table.rows, rule_files)
            if reading:
                cells.update(reading(table))
                names = names + list(region_copies.COLUMNS)
"""),
        ("""                in cfg.form_of(of)["texts"].get("label", [])})[CHOSEN_IN_REPORT])
""", """                in cfg.form_of(of)["texts"].get("label", [])})[CHOSEN_IN_REPORT], reading)
"""),
        ("""def follow_table(spec, cfg, table, made, inputs, case, rule_files, wording, added):
""", """def follow_table(spec, cfg, table, made, inputs, case, rule_files, wording, added, groups=None):
"""),
        ("""    tid = spec["id"]
    rule = cfg.form_of(tid)["copy_state"]
    of = rule["table"]
    keys = made[of][1]["column"](cfg.form_of(of)["choice"]["column"]) \\
        if of in made else None
    found = followed_columns(spec, cfg, table, keys, inputs, case, rule_files, wording)
    names, start = found["columns"], found["start"]
    cells = found["cells"][start]
    held = [n for n in names if n in table.names]
""", """    tid, own = spec["id"], cfg.form_of(spec["id"])
    rule = own["copy_state"] or cfg.form_of(own["copies_of"])["copy_state"]
    of = rule["table"]
    keys = made[of][1]["column"](cfg.form_of(of)["choice"]["column"]) \\
        if of in made else None
    found = followed_columns(spec, cfg, table, keys, inputs, case, rule_files, wording,
                             {t: h for t, (_e, h) in made.items()}, groups)
    every, start = found["columns"], found["start"]
    cells = found["cells"][start]
    names = [n for n in every if n not in region_copies.COLUMNS]
    held = [n for n in names if n in table.names]
"""),
        ("""        added.extend(names)
    if keys is None:
        return None
    return {"table": of, "columns": names, "start": start, "cells": found["cells"]}
""", """        added.extend(names)
    for name in every:          # the copies of the region: the builder's own columns
        if name not in names:
            table.add_column(name, cells[name])
            added.append(name)
    if keys is None or start is None:
        return None
    return {"table": of, "columns": every, "start": start, "cells": found["cells"]}
"""),
        ("""        names, cells = changes_table(form, inputs, {t: h for t, (_e, h) in made.items()}, groups)
""", """        names, cells = changes_table(cfg, form, inputs, {t: h for t, (_e, h) in made.items()}, groups, wording)
"""),
        ("""        names, cells = drivers_table(form, {t: h for t, (_e, h) in made.items()}, groups, rule_files or {})
""", """        names, cells = drivers_table(cfg, form, {t: h for t, (_e, h) in made.items()}, groups, rule_files or {})
"""),
        ("""                             wording, added) if form["copy_state"] else None
""", """                             wording, added, groups) if form["copy_state"] or form["copies_of"] and form["copies_of"] in made else None
    whole = dict(following) if following and (form["copies_here"] or form["copies_of"]) else None
"""),
        ("""                                   [s["file"] for s in sources]))
    labels = {""", """                                   [s["file"] for s in sources], whole))
    labels = {"""),
        ("""PAGE_INDEX_SUFFIX = ".pages.tsv"
""", """PAGE_INDEX_SUFFIX = ".pages.tsv"
# The columns of the changes of copy number that follow the chosen hypothesis.
MOVING = ("copies", "copies_expected")
"""),
    ],
    B + "check_report.py": [
        ("""            listed = [r["key"] for r in got["rows"] if r["table"] == row["table"]]
""", """            named = [(r["key"], r["of"]) for r in got["rows"] if r["table"] == row["table"]]
            listed = sorted({key for key, _of in named})        # a row whose cells follow the choice stands once for each
"""),
        ("""            if len(set(listed)) != len(listed) or len(listed) + left""", """            if len(set(named)) != len(named) or len(listed) + left"""),
        ("""def check_changes(tid, form, entry, store, inputs, held, problems, groups=None):
""", """def check_changes(tid, cfg, form, entry, store, inputs, held, problems, groups, wording):
"""),
        ("""        names, cells = build_report.changes_table(form, inputs, held, groups)
""", """        names, cells = build_report.changes_table(cfg, form, inputs, held, groups, wording)
"""),
        ("""def check_drivers(tid, form, entry, store, held, problems, groups, rule_files):
""", """def check_drivers(tid, cfg, form, entry, store, held, problems, groups, rule_files):
"""),
        ("""        names, cells = build_report.drivers_table(form, held, groups, rule_files)
""", """        names, cells = build_report.drivers_table(cfg, form, held, groups, rule_files)
"""),
        ("""def check_following(report, spec, cfg, entry, store, stores, inputs, case,
                    rule_files, wording, problems):
""", """def following_of(report, tid, entry, store):
    \"\"\"The columns of a table that follow a choice, for every row that can be chosen, as
    the report holds them; None where none do.\"\"\"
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
"""),
        ("""    rule = cfg.form_of(tid)["copy_state"]
    following = entry.get("following")
""", """    source = cfg.form_of(tid)["copies_of"]
    rule = cfg.form_of(tid)["copy_state"] or (source in stores and cfg.form_of(source)["copy_state"])
    following = entry.get("following")
"""),
        ("""            spec, cfg, StoreTable(store, entry["rows"]), keys, inputs, case,
            rule_files, wording)
""", """            spec, cfg, StoreTable(store, entry["rows"]), keys, inputs, case,
            rule_files, wording, held_tables, groups)
"""),
        ("""            [s["file"] for s in entry.get("sources") or []])
    for spec in cfg.tables:
""", """            [s["file"] for s in entry.get("sources") or []])
        form = cfg.form_of(spec["id"])
        if form["copies_here"] or form["copies_of"]:
            try:
                held[spec["id"]]["following"] = following_of(report, spec["id"], entry, stores[spec["id"]])
            except (column_store.StoreError, OSError, ValueError, KeyError) as exc:
                problems.add(spec["id"], f"the columns that follow a choice cannot be read: {exc}")
    for spec in cfg.tables:
"""),
        ("""                                    manifest.get("case"), rule_files or {}, wording,
                                    problems)
""", """                                    manifest.get("case"), rule_files or {}, wording,
                                    problems, held, groups)
"""),
        ("""            check_changes(tid, form, entry, store, inputs, held, problems, groups)
""", """            check_changes(tid, cfg, form, entry, store, inputs, held, problems, groups, wording)
"""),
        ("""            check_drivers(tid, form, entry, store, held, problems, groups, rule_files or {})
""", """            check_drivers(tid, cfg, form, entry, store, held, problems, groups, rule_files or {})
"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "report_region_copies_v1", ".regioncopies.bak", EDITS))
