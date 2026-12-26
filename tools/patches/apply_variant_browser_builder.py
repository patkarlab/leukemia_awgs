#!/usr/bin/env python3
"""
apply_variant_browser_builder.py

The builder of a case report writes a table that is shown as a browser.

  column_store.py   A column can be left out of the files by column (skip of
                    write_columns). The rows of a table can be written once
                    more by row, in pieces of 256 rows: write_pieces() and
                    read_piece(). A piece is one script the page loads when a
                    row of it is opened, so that the columns of one row of a
                    table of some hundred thousand rows are read without
                    loading every column of the table.
  build_report.py   The form of such a table carries its cells, as the final
                    report prints them, and what its cards, marks, links and
                    buttons read. The columns they read are checked before
                    anything is written: each is a column of the table that
                    is held by column and does not follow a choice; a mark
                    that stands in a cell of the final report reads columns
                    that are printed in it; the page of a card is a link
                    column; a row of the block of a service that the tier or
                    a link reads is a row of report_service_blocks.tsv. A
                    column the form holds by row only (rows_only) is written
                    in the pieces and not by column. The blocks of the
                    services say which word stands where a service gave no
                    value.

The files of every other table are what they were.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/column_store.py': [
        (
            'One thing is changed on the way: an internet address in a cell is held\n',
            'A table that is shown as a browser is also written by row, in pieces of\n'
            'some hundred rows each: the page shows every column of a row that is\n'
            'opened, and reads them from the piece the row lies in. A piece holds its\n'
            'rows as lists of cells in the order of the columns the manifest names, as\n'
            'JSON that is packed with gzip and written as base64:\n'
            '\n'
            '  data/<table>/rows/p00000.js   REPORT_DATA.piece("<table>", 0, "<base64>");\n'
            '\n'
            'A column that is read under an opened row only is left out of the files by\n'
            'column and stands in the pieces alone.\n'
            '\n'
            'One thing is changed on the way: an internet address in a cell is held\n',
        ),
        (
            'CALL = "REPORT_DATA.columns("\n',
            'CALL = "REPORT_DATA.columns("\n'
            'PIECE_CALL = "REPORT_DATA.piece("\n'
            'PIECE_FOLDER = "rows"\n'
            'PIECE_ROWS = 256\n',
        ),
        (
            'def write_columns(table: ColumnTable, table_id: str, folder: Path,\n'
            '                  part=None, key=None) -> dict:\n'
            '    """Writes the table under folder/<table_id>/ and returns {column: file},\n'
            '    the file of each column relative to `folder`.\n',
            'def write_columns(table: ColumnTable, table_id: str, folder: Path,\n'
            '                  part=None, key=None, skip=()) -> dict:\n'
            '    """Writes the table under folder/<table_id>/ and returns {column: file},\n'
            '    the file of each column relative to `folder`. The columns named in\n'
            '    `skip` are not written and are not in what is returned.\n',
        ),
        (
            '    files = {}\n'
            '    if table.rows * len(table.names) <= ONE_FILE_CELLS:\n'
            '        columns = {name: payload(table.values[i], table.codes[i], table.rows)\n'
            '                   for i, name in enumerate(table.names)}\n'
            '        (out / ONE_FILE).write_text(file_text(table_id, columns, key))\n'
            '        files = {name: f"{under}/{ONE_FILE}" for name in table.names}\n'
            '    else:\n'
            '        for i, name in enumerate(table.names):\n'
            '            rel = f"{under}/c{i:04d}.js"\n',
            '    files = {}\n'
            '    skip = set(skip)\n'
            '    if table.rows * len(table.names) <= ONE_FILE_CELLS:\n'
            '        columns = {name: payload(table.values[i], table.codes[i], table.rows)\n'
            '                   for i, name in enumerate(table.names) if name not in skip}\n'
            '        (out / ONE_FILE).write_text(file_text(table_id, columns, key))\n'
            '        files = {name: f"{under}/{ONE_FILE}" for name in columns}\n'
            '    else:\n'
            '        for i, name in enumerate(table.names):\n'
            '            if name in skip:\n'
            '                continue\n'
            '            rel = f"{under}/c{i:04d}.js"\n',
        ),
        (
            'def table_of(names, cells, rows) -> ColumnTable:\n',
            'def piece_text(table_id, number, rows) -> str:\n'
            '    """One piece of the rows of a table as the script the page loads: the\n'
            '    rows as lists of cells, written as JSON, packed with gzip (without a\n'
            '    time, so that the same rows give the same file) and held as base64."""\n'
            '    text = json.dumps(rows, ensure_ascii=True, separators=(",", ":"))\n'
            '    packed = gzip.compress(text.encode("ascii"), compresslevel=6, mtime=0)\n'
            '    return (PIECE_CALL + json.dumps(table_id) + "," + str(number) + ","\n'
            '            + json.dumps(base64.b64encode(packed).decode("ascii")) + ");\\n")\n'
            '\n'
            '\n'
            'def write_pieces(table: ColumnTable, table_id: str, folder: Path, names,\n'
            '                 size=PIECE_ROWS) -> dict:\n'
            '    """Writes the rows of the table once more by row, under\n'
            '    folder/<table_id>/rows/, `size` rows to a piece, and returns {size,\n'
            '    columns, files}: the columns a row of a piece holds, in their order,\n'
            '    and the file of each piece relative to `folder`. Row r lies in piece\n'
            '    r // size, at place r % size."""\n'
            '    if not re.fullmatch(r"[a-z][a-z0-9_]*", table_id):\n'
            '        raise StoreError(f"not a table id: {table_id!r}")\n'
            '    absent = [n for n in names if n not in table.names]\n'
            '    if absent or size < 1:\n'
            '        raise StoreError(f"table {table_id}: the pieces of its rows name columns "\n'
            '                         f"it does not have ({\', \'.join(absent)}), or no size")\n'
            '    (folder / table_id / PIECE_FOLDER).mkdir(parents=True, exist_ok=True)\n'
            '    held = [(table.values[table.names.index(n)], table.codes[table.names.index(n)])\n'
            '            for n in names]\n'
            '    files = []\n'
            '    for number, first in enumerate(range(0, table.rows, size)):\n'
            '        columns = [[values[c] for c in codes[first:first + size]]\n'
            '                   for values, codes in held]\n'
            '        rel = f"{table_id}/{PIECE_FOLDER}/p{number:05d}.js"\n'
            '        (folder / rel).write_text(piece_text(table_id, number, list(zip(*columns))))\n'
            '        files.append(rel)\n'
            '    return {"size": size, "columns": list(names), "files": files}\n'
            '\n'
            '\n'
            'def read_piece(path) -> tuple:\n'
            '    """(table id, number, rows) of one piece of the rows of a table; a row\n'
            '    is the list of its cells."""\n'
            '    text = Path(path).read_text()\n'
            '    if not text.startswith(PIECE_CALL) or not text.rstrip().endswith(");"):\n'
            '        raise StoreError(f"{path}: not a piece of the rows of a table")\n'
            '    try:\n'
            '        body = json.loads("[" + text.rstrip()[len(PIECE_CALL):-2] + "]")\n'
            '        table_id, number, packed = body\n'
            '        rows = json.loads(gzip.decompress(base64.b64decode(packed)).decode("ascii"))\n'
            '    except (ValueError, TypeError, OSError, EOFError) as exc:\n'
            '        raise StoreError(f"{path}: not a piece of the rows of a table: {exc}") from exc\n'
            '    if not isinstance(rows, list) or not all(\n'
            '            isinstance(row, list) and all(isinstance(c, str) for c in row)\n'
            '            for row in rows):\n'
            '        raise StoreError(f"{path}: a piece holds rows of cells that are text")\n'
            '    return table_id, number, rows\n'
            '\n'
            '\n'
            'def table_of(names, cells, rows) -> ColumnTable:\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            '    if form["shape"] != "events":\n'
            '        labels = dict(general)\n'
            '        labels.update(dict(part("label")))\n'
            '        entry.update(controls=form["controls"], labels=labels,\n'
            '                     detail=form["detail"],\n'
            '                     cells={name: [] for name in form["cells"]},\n',
            '    if form["shape"] != "events":\n'
            '        labels = dict(general)\n'
            '        labels.update(dict(part("label")))\n'
            '        browser = form["shape"] == "browser"\n'
            '        # A browser carries the cells its final report prints, and what its\n'
            '        # cards, marks, links and buttons read; a grid has no cells.\n'
            '        if browser:\n'
            '            entry["browser"] = dict(form["browser"], columns=report_config.\n'
            '                                    browser_columns(form["browser"]))\n'
            '        entry.update(controls=form["controls"], labels=labels,\n'
            '                     detail=form["detail"],\n'
            '                     cells=form["cells"] if browser\n'
            '                     else {name: [] for name in ("row", "record")},\n',
        ),
        (
            '    "cells": cells}\n'
            '\n'
            '\n'
            'def read_rule_files(items):\n',
            '    "cells": cells}\n'
            '\n'
            '\n'
            'def browser_problems(tid, cfg, table_names, key, final, following):\n'
            '    """What stops a table from being drawn as a browser, as a list of\n'
            '    sentences: a column its cards, marks, links, buttons, controls or sorts\n'
            '    read is not a column of the table, follows a choice (a card is drawn\n'
            '    once) or is held by row only; a column that is held by row only is a\n'
            '    key column or printed in the final report; a mark that stands in a cell\n'
            '    of the final report reads a column that is not printed in it; the page\n'
            '    of a card is not a link column; the tier or a link reads a row of the\n'
            '    block of a service that the block table does not have."""\n'
            '    form = cfg.form_of(tid)\n'
            '    browser = form["browser"]\n'
            '    by_row = browser["rows_only"]\n'
            '    read = set(report_config.browser_columns(browser))\n'
            '    read |= {s["column"] for entry in browser["sorts"] for s in entry["sort"]}\n'
            '    for control in form["controls"]:\n'
            '        read |= {control["column"]} if control["kind"] != "show" else \\\n'
            '            {c for b in control["buttons"] for c in b["filters"]}\n'
            '    problems = [f"the browser reads column {n}, which the table does not have"\n'
            '                for n in sorted(read) if n not in table_names]\n'
            '    problems += [f"the browser reads column {n}, which follows a choice; a card "\n'
            '                 f"is drawn once" for n in sorted(read & set(following))]\n'
            '    problems += [f"column {n} is held by row only (rows_only) and a card, a "\n'
            '                 f"control or a sort reads it" for n in by_row if n in read]\n'
            '    problems += [f"column {n} is held by row only (rows_only) and is a key "\n'
            '                 f"column or printed in the final report"\n'
            '                 for n in by_row if n in key or n in final]\n'
            '    problems += [f"rows_only: no column {n}" for n in by_row if n not in table_names]\n'
            '    problems += [f"rows_only: column {n} follows a choice" for n in by_row\n'
            '                 if n in following]\n'
            '    if browser["transcripts"] and browser["transcripts"] not in table_names:\n'
            '        problems.append(f"transcripts: no column {browser[\'transcripts\']}")\n'
            '    page = browser["card"]["page"]\n'
            '    if page and page not in {c["column"] for c in cfg.columns[tid] if c["link"]}:\n'
            '        problems.append(f"card_page: {page} is not a column with a link "\n'
            '                        f"(report_columns.tsv)")\n'
            '    printed = {c["cell"] for part in ("row", "excluded") for c in form["cells"][part]}\n'
            '    for mark in browser["marks"]:\n'
            '        if not printed & set(mark["places"]):\n'
            '            continue\n'
            '        problems += [f"mark {mark[\'name\']} stands in a cell of the final report "\n'
            '                     f"and reads column {n}, which is not printed in it"\n'
            '                     for n in [mark["test"]["column"]] + mark["columns"]\n'
            '                     if n not in final]\n'
            '    wanted = [dict(browser["tier"], of="tier_from")] if browser["tier"] else []\n'
            '    wanted += [dict(b, of=f"the link {link[\'label\']}")\n'
            '               for link in browser["links"] for b in link["blocks"]]\n'
            '    if wanted:\n'
            '        try:\n'
            '            blocks = service_blocks.read_blocks(cfg.files["service_blocks"])\n'
            '        except service_blocks.BlockError as exc:\n'
            '            raise BuildError(f"table {tid}: {exc}") from exc\n'
            '        problems += [f"{b[\'of\']}: the block of {b[\'service\']} has no row "\n'
            '                     f"{b[\'label\']!r} (report_service_blocks.tsv)" for b in wanted\n'
            '                     if b["label"] not in {r["label"] for r in\n'
            '                                           blocks.get(b["service"], [])[1:]}]\n'
            '    return problems\n'
            '\n'
            '\n'
            'def read_rule_files(items):\n',
        ),
        (
            'def check_form_columns(tid, cfg, table_names, source_names, final):\n'
            '    """The columns the form of a table reads are there: the cells of a row\n'
            '    read columns of the table, each printed in the final report; the cells\n'
            '    of a record read columns of the table it is made from; a control\n'
            '    filters a column of the table; the lines of a choice are columns."""\n'
            '    form = cfg.form_of(tid)\n'
            '    problems = []\n'
            '    for cell in form["cells"]["row"]:\n'
            '        names = cell["columns"] + ([cell["sort"]["column"]] if cell["sort"] else [])\n'
            '        problems += [f"cell {cell[\'cell\']}: no column {n}" for n in names\n'
            '                     if n not in table_names]\n'
            '        problems += [f"cell {cell[\'cell\']}: column {n} is not printed in the "\n'
            '                     f"final report (final_report of report_columns.tsv)"\n'
            '                     for n in cell["columns"] if n in table_names and n not in final]\n',
            'def check_form_columns(tid, cfg, table_names, source_names, final, key=(),\n'
            '                       following=()):\n'
            '    """The columns the form of a table reads are there: the cells of a row\n'
            '    read columns of the table, each printed in the final report, and so do\n'
            '    the cells of an excluded row; the cells of a record read columns of the\n'
            '    table it is made from; a control filters a column of the table; the\n'
            '    lines of a choice are columns. A table shown as a browser has the\n'
            '    columns its cards read (browser_problems); `key` is the key of the\n'
            '    table and `following` its columns that follow a choice."""\n'
            '    form = cfg.form_of(tid)\n'
            '    problems = []\n'
            '    for part in ("row", "excluded"):\n'
            '        for cell in form["cells"][part]:\n'
            '            names = cell["columns"] + ([cell["sort"]["column"]] if cell["sort"] else [])\n'
            '            problems += [f"cell {cell[\'cell\']}: no column {n}" for n in names\n'
            '                         if n not in table_names]\n'
            '            problems += [f"cell {cell[\'cell\']}: column {n} is not printed in the "\n'
            '                         f"final report (final_report of report_columns.tsv)"\n'
            '                         for n in cell["columns"]\n'
            '                         if n in table_names and n not in final]\n'
            '    if form["shape"] == "browser":\n'
            '        problems += browser_problems(tid, cfg, table_names, key, final, following)\n',
        ),
        (
            '    check_form_columns(tid, cfg, table.names, source_names or table.names,\n'
            '                       {c["column"] for c in listed if c["final"]})\n',
            '    check_form_columns(tid, cfg, table.names, source_names or table.names,\n'
            '                       {c["column"] for c in listed if c["final"]}, spec["key"],\n'
            '                       following["columns"] if following else ())\n',
        ),
        (
            '    files_of = column_store.write_columns(table, tid, out / "data")\n'
            '    if following:\n',
            '    # A table shown as a browser is written by row as well, in pieces: the\n'
            '    # page reads the columns of an opened row from the piece the row lies\n'
            '    # in. The columns that follow a choice are not in the pieces (they read\n'
            '    # differently for every row that can be chosen); a column the form holds\n'
            '    # by row only is in the pieces alone.\n'
            '    by_row = form["browser"]["rows_only"] if form["shape"] == "browser" else []\n'
            '    files_of = column_store.write_columns(table, tid, out / "data", skip=by_row)\n'
            '    pieces = None\n'
            '    if form["shape"] == "browser":\n'
            '        follows = set(following["columns"]) if following else set()\n'
            '        pieces = column_store.write_pieces(\n'
            '            table, tid, out / "data", [n for n in table.names if n not in follows])\n'
            '    if following:\n',
        ),
        (
            '        default_rows=len(shown), choice=chosen, pictures=pictures, blocks=blocks,\n'
            '        following=following,\n',
            '        default_rows=len(shown), choice=chosen, pictures=pictures, blocks=blocks,\n'
            '        following=following, pieces=pieces, rows_only=by_row,\n',
        ),
        (
            '        return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,\n'
            '                "key": [], "given": False, "reason": reason or "", "cells": cells}\n',
            '        return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,\n'
            '                "key": [], "given": False, "reason": reason or "", "missing": "",\n'
            '                "cells": cells}\n',
        ),
        (
            '    return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,\n'
            '            "key": list(held["key_columns"]), "given": True, "reason": "",\n'
            '            "cells": cells}\n',
            '    return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,\n'
            '            "key": list(held["key_columns"]), "given": True, "reason": "",\n'
            '            "missing": words["missing"], "cells": cells}\n',
        ),
        (
            '    blocks (rule blocks of report_forms.tsv): {kind, id, services, key,\n'
            '    given, reason, cells}. `cells` is {service: [the block of each row, as\n'
            '    JSON]}; the builder writes them as the columns of a table of their\n'
            '    own and keeps the rest in the manifest.\n',
            '    blocks (rule blocks of report_forms.tsv): {kind, id, services, key,\n'
            '    given, reason, missing, cells}. `cells` is {service: [the block of\n'
            '    each row, as JSON]}; the builder writes them as the columns of a table\n'
            '    of their own and keeps the rest in the manifest. `missing` is the word\n'
            '    the answers file writes where a service gave no value: from such a\n'
            '    line the page draws no link and fills no tier.\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_browser_builder_v1', '.vbbuilder.bak', EDITS))
