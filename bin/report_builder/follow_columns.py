#!/usr/bin/env python3
"""
follow_columns.py

The columns of a table that follow the row chosen in another table: the
copy state of every hypothesis of the copy number fit at the rows of a
table.

The pipeline completes some of its tables with the copy state of the
hypothesis it selected (bin/copy_state.py): total and minor copies, the
change that covers the row, the share of cells, the allele fractions a
heterozygous variant is expected to show. The reader of the report may
choose any hypothesis of the index. So that the page can show the columns
of the hypothesis that is chosen, the builder works the same columns out
for every hypothesis, here.

Nothing is computed that the pipeline does not compute. The classes of
bin/copy_state.py are used as they are, with the rules files of the
pipeline (the builder is handed them, --rule-file), and each hypothesis is
read as the pipeline reads the one it selected:

  the segments       the file of the hypothesis, each row saying which
                     hypothesis it is of (as the selecting step writes it)
  the karyotype      the record of the hypothesis, as it is
  the bins           the bins of the fit
  the selection      for the hypothesis the pipeline selected, the record
                     of the selecting step, so that the columns say who
                     selected it in the pipeline's own words; for any
                     other, a record that says the reader chose it in the
                     report, and which one the pipeline selected

The rules of a table (rule copy_state of assets/report_forms.tsv) are those
of the step of the pipeline that completes it: the parts of the columns
table, how the interval of a row is found (a label looked up in a file of
intervals, or a position) and the columns of a measured level. Where the
source of the table holds the columns, the builder compares what it worked
out for the hypothesis the pipeline selected with the cells of the source
and stops if one differs (build_report.py): a report whose columns follow
the choice then rests on the same reading as the tables of the pipeline.
"""

from __future__ import annotations

import bisect
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = ("copy_state.py", "copy_number_tables.py")
# The two scripts of the pipeline, once they are found (scripts()).
copy_state = None
copy_number_tables = None

# The files of the pipeline's rules every table with such columns needs, by
# the name of the parameter or of the key of the panel block that names
# each. A table read by label needs its file of intervals as well.
RULE_FILES = ("copy_state_columns", "copy_number_rules", "karyotype_sex_complement")
ROLES = ("segments", "karyotype", "bins")
SELECTION_COLUMNS = ["sample", "hypothesis", "hypotheses_in_index", "selected_by"]
# The cells that say which hypothesis the columns are of stand in a row
# that has no interval as well.
WITHOUT_INTERVAL = ("hypothesis", "selected_by", "resolution")


class FollowError(Exception):
    pass


def scripts():
    """Finds copy_state.py and copy_number_tables.py, scripts of bin/: in
    the folder above the builder's, or where a step of the pipeline finds
    its scripts, on the PATH. A report without a table that needs them is
    built without them."""
    global copy_state, copy_number_tables
    if copy_state is not None:
        return
    folders = [HERE.parent] + [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    for folder in folders:
        if all((folder / name).is_file() for name in SCRIPTS):
            sys.path.append(str(folder))
            break
    else:
        raise FollowError(f"{' and '.join(SCRIPTS)} of bin/ were found neither in the "
                          f"folder above the builder's nor on the PATH")
    import copy_number_tables as tables_script
    import copy_state as state_script
    copy_state, copy_number_tables = state_script, tables_script


def engine(call, *args, **kwargs):
    """A call of the pipeline's scripts. They stop the program with a
    message; here that is an error of the builder."""
    try:
        return call(*args, **kwargs)
    except SystemExit as exc:
        raise FollowError(str(exc.code)) from exc


def needed_files(rule):
    """The names of the rules files a table with this rule needs."""
    return list(RULE_FILES) + ([rule["label"]["intervals"]] if rule["label"] else [])


def columns_of(rule, rule_files):
    """(the columns table, the handles of the parts of the rule, the names
    of their columns)."""
    scripts()
    cols = engine(copy_state.Columns, rule_files["copy_state_columns"])
    unknown = [p for p in rule["parts"] if p not in copy_state.PARTS]
    if unknown:
        raise FollowError(f"copy_state: no part {', '.join(unknown)} "
                          f"(parts: {', '.join(copy_state.PARTS)})")
    parts = tuple(p for p in copy_state.PARTS if p in rule["parts"])
    handles = cols.handles(parts)
    return cols, handles, [cols.name(h) for h in handles]


def not_assessed(rule, rows, rule_files):
    """(names, {name: [cells]}) of the columns where the copy number
    section wrote nothing for the case: the wording of the pipeline for
    that, in every row."""
    cols, _handles, names = columns_of(rule, rule_files)
    word = cols.w("not_assessed_no_result")
    return names, {name: [word] * rows for name in names}


def one_file(inputs, kind, what, label_of=None, key=None):
    """The one file of a kind; with `key`, the one whose name holds the key
    where the path of the kind has its *."""
    given = inputs.get(kind, [])
    if key is not None:
        given = [p for p in given if label_of(kind, p.name) == key]
    if len(given) != 1:
        raise FollowError(f"{len(given)} files of kind {kind}"
                          + (f" for {key!r}" if key is not None else "")
                          + f"; {what} is read from one")
    return given[0]


class Places:
    """Where on a chromosome what a hypothesis holds at a position can
    change: the edges of its segments, of its changes and of the bins. Two
    positions between the same two edges read the same."""

    def __init__(self, state):
        edges = {}
        for chrom, segments in state.segments.items():
            for seg in segments:
                edges.setdefault(chrom, set()).update((seg.start, seg.end))
        for change in state.changes:
            edges.setdefault(change.chrom, set()).update((change.start, change.end))
        for chrom, bins in state.bins.items():
            for start, end, _used in bins:
                edges.setdefault(chrom, set()).update((start, end))
        self.edges = {chrom: sorted(found) for chrom, found in edges.items()}

    def of(self, chrom, start):
        return chrom, bisect.bisect_right(self.edges.get(chrom, ()), start)


def state_cells(state, cols, handles, table, rule, intervals):
    """{handle: [cells]} of one hypothesis at the rows of a table, as
    main() of copy_state.py fills them."""
    rows = table.rows
    measured = None
    if rule["measured"]:
        measured = (table.column(rule["measured"]["log2"]),
                    table.column(rule["measured"]["expected"]))
    if rule["label"]:
        labels = table.column(rule["label"]["column"])
        where = [intervals.get(label) for label in labels]
        place = labels
    else:
        chroms = table.column(rule["position"]["chrom"])
        positions = table.column(rule["position"]["pos"])
        where = [(chrom, int(pos) - 1, int(pos)) if pos.isdigit() and int(pos) > 0 else None
                 for chrom, pos in zip(chroms, positions)]
        places = Places(state)
        place = [places.of(w[0], w[1]) if w else None for w in where]
    without = copy_state.Answer(state, ".", 0, 0, [], []).cells(cols)
    without.update({h: cols.w("not_assessed_no_interval") for h in handles
                    if h not in WITHOUT_INTERVAL})
    out = {h: [] for h in handles}
    seen = {}
    for r in range(rows):
        if where[r] is None:
            cells = without
        else:
            found = seen.get(place[r])
            if found is None:
                answer = state.at(*where[r])
                found = (answer, answer.cells(cols))
                # A position no segment reaches is read against the nearest
                # one, with its distance: it reads for itself alone.
                if answer.pieces or answer.nearest is None or rule["label"]:
                    seen[place[r]] = found
            answer, cells = found
            if measured:
                cells = dict(cells)
                cells.update(answer.mean_cells(cols, measured[0][r], measured[1][r]))
        for h in handles:
            out[h].append(cells[h])
    return out


def compute(rule, roles, choice, table, keys, inputs, case, label_of, rule_files,
            chosen_wording, more=None):
    """{names, start, cells: {key: {name: [cells]}}}: the columns of the
    rule for every key, the row of each hypothesis of the index.

    `roles` names the kinds of the files of a hypothesis (rule
    copy_state_files of the table of hypotheses), `choice` the kind and the
    column that say which hypothesis the pipeline selected, `label_of(kind,
    file name)` what stands at the * of the path of a kind, and
    `chosen_wording` who selected a hypothesis that is not the pipeline's
    ({start}: the pipeline's). `more(table, intervals of the rows, state,
    karyotype record)` gives further columns read from the same state."""
    cols, handles, names = columns_of(rule, rule_files)
    rules = engine(copy_number_tables.Rules, rule_files["copy_number_rules"])
    record_file = one_file(inputs, choice["kind"], "the hypothesis the pipeline selected")
    record = engine(copy_number_tables.read_table, record_file)
    if len(record) != 1 or any(c not in record[0] for c in SELECTION_COLUMNS):
        raise FollowError(f"{record_file.name} is not one row with the columns "
                          f"{', '.join(SELECTION_COLUMNS)}")
    record = record[0]
    start = record[choice["kind_column"]]
    if start not in keys:
        raise FollowError(f"{record_file.name} names {start!r}, which is not a row of "
                          f"the table the columns follow")
    bins = one_file(inputs, roles["bins"], "the bins of the fit")
    intervals = engine(copy_state.read_intervals, rule_files[rule["label"]["intervals"]]) \
        if rule["label"] else {}
    cells = {}
    with tempfile.TemporaryDirectory(prefix="follow_columns_") as tmp:
        tmp = Path(tmp)
        for n, key in enumerate(keys):
            segments = one_file(inputs, roles["segments"], "the segments of a hypothesis",
                                label_of, key)
            karyotype = one_file(inputs, roles["karyotype"],
                                 "the karyotype record of a hypothesis", label_of, key)
            # The segments as the selecting step writes those of the
            # hypothesis it selects: each row says which hypothesis it is of.
            rows = engine(copy_number_tables.read_table, segments)
            marked = tmp / f"{n}.segments.tsv"
            engine(copy_number_tables.write_table, marked,
                   ["hypothesis"] + (list(rows[0]) if rows else []),
                   [dict(r, hypothesis=key) for r in rows])
            selected = record_file
            if key != start:
                selected = tmp / f"{n}.selected.tsv"
                engine(copy_number_tables.write_table, selected, SELECTION_COLUMNS, [{
                    "sample": record["sample"], "hypothesis": key,
                    "hypotheses_in_index": record["hypotheses_in_index"],
                    "selected_by": chosen_wording.replace("{start}", start)}])
            state = engine(copy_state.CopyState, case, {
                "selected": selected, "segments": marked, "karyotype": karyotype,
                "bins": bins}, rules, rule_files["karyotype_sex_complement"])
            by_handle = engine(state_cells, state, cols, handles, table, rule, intervals)
            empty = [cols.name(h) for h in handles if "" in by_handle[h]]
            if empty:
                raise FollowError(f"an empty cell in column {', '.join(empty)} "
                                  f"for {key!r}")
            cells[key] = {cols.name(h): by_handle[h] for h in handles}
            if more is not None:
                found = more(table, [intervals.get(label) for label in table.column(rule["label"]["column"])], state, karyotype)
                names = names + [n for n in found if n not in names]
                cells[key].update(found)
    return {"names": names, "start": start, "cells": cells}
