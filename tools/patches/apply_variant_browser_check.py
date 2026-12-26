#!/usr/bin/env python3
"""
apply_variant_browser_check.py

The gate of reports reads a table that is shown as a browser.

Such a table is held twice: by column, as every table, and by row in
pieces, from which the page reads the columns of an opened row. The gate
reads the pieces back and holds them to the files by column, cell for cell;
a column the form holds by row only is read from the pieces and then held
to the source file with every other column. So a row that is opened shows
the cells of the source, and no cell of a piece holds anything the source
does not.

A table of another shape that carries pieces, pieces that do not hold every
column that follows no choice, a piece of another size or number, and a
column held by row only that the asset tables do not name are problems of
the report.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/check_report.py': [
        (
            '  made tables    a table made from another table of the report is worked\n',
            '  rows by row    a table shown as a browser is held by row as well, in\n'
            '                 pieces the page loads when a row is opened: the pieces\n'
            '                 hold every column that follows no choice, and their cells\n'
            '                 are the cells held by column; a column held by row only is\n'
            '                 read from the pieces and held to the source like the others\n'
            '  made tables    a table made from another table of the report is worked\n',
        ),
        (
            'def check_blocks(report, tid, cfg, entry, store, inputs, problems):\n',
            'def with_pieces(report, tid, cfg, entry, store, problems):\n'
            '    """The cells of a table as the page holds them, where the page holds\n'
            '    the rows by row as well (a table shown as a browser): `store` with the\n'
            '    columns that are held by row only, in the order of the manifest. The\n'
            '    pieces are read back on the way: each holds its rows of every column\n'
            '    that follows no choice, and the cells of a column that is also held by\n'
            '    column are the same in both."""\n'
            '    form = cfg.form_of(tid)\n'
            '    pieces = entry.get("pieces")\n'
            '    if form["shape"] != "browser":\n'
            '        if pieces or entry.get("rows_only"):\n'
            '            problems.add(tid, "it is not shown as a browser, and the report holds "\n'
            '                              "its rows by row")\n'
            '        return store\n'
            '    by_row = form["browser"]["rows_only"]\n'
            '    if entry.get("rows_only") != by_row:\n'
            '        problems.add(tid, "the columns it holds by row only are not those the "\n'
            '                          "asset table names (rows_only)")\n'
            '    following = set((entry.get("following") or {}).get("columns") or [])\n'
            '    wanted = [n for n in entry["columns"] if n not in following]\n'
            '    rows, size = entry["rows"], column_store.PIECE_ROWS\n'
            '    if not pieces or pieces.get("columns") != wanted or pieces.get("size") != size \\\n'
            '            or len(pieces.get("files") or []) != -(-rows // size):\n'
            '        problems.add(tid, f"its rows are not held by row as a browser reads them: "\n'
            '                          f"every column that follows no choice, {size} rows to "\n'
            '                          f"a piece")\n'
            '        return store\n'
            '    held = {name: [] for name in by_row if name in wanted}\n'
            '    differ = {}\n'
            '    for number, rel in enumerate(pieces["files"]):\n'
            '        try:\n'
            '            found, at, cells = column_store.read_piece(Path(report) / "data" / rel)\n'
            '        except (column_store.StoreError, OSError) as exc:\n'
            '            problems.add(tid, f"a piece of its rows cannot be read: {exc}")\n'
            '            return store\n'
            '        first = number * size\n'
            '        if found != tid or at != number or len(cells) != min(size, rows - first) \\\n'
            '                or any(len(row) != len(wanted) for row in cells):\n'
            '            problems.add(tid, f"{rel} is not piece {number} of its rows")\n'
            '            return store\n'
            '        for i, name in enumerate(wanted):\n'
            '            column = [row[i] for row in cells]\n'
            '            if name in held:\n'
            '                held[name].extend(column)\n'
            '            elif store.get(name, [])[first:first + len(cells)] != column:\n'
            '                differ[name] = differ.get(name, 0) + 1\n'
            '    for name, n in sorted(differ.items()):\n'
            '        problems.add(tid, f"column {name}: the cells its rows hold by row are not "\n'
            '                          f"the cells held by column ({n} piece(s))")\n'
            '    return {name: held[name] if name in held else store[name]\n'
            '            for name in entry["columns"] if name in held or name in store}\n'
            '\n'
            '\n'
            'def check_blocks(report, tid, cfg, entry, store, inputs, problems):\n',
        ),
        (
            '        except (column_store.StoreError, OSError, ValueError, KeyError) as exc:\n'
            '            problems.add(spec["id"], f"its data files cannot be read: {exc}")\n'
            '            continue\n',
            '        except (column_store.StoreError, OSError, ValueError, KeyError) as exc:\n'
            '            problems.add(spec["id"], f"its data files cannot be read: {exc}")\n'
            '            continue\n'
            '        stores[spec["id"]] = with_pieces(report, spec["id"], cfg, entry,\n'
            '                                         stores[spec["id"]], problems)\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_browser_check_v1', '.vbcheck.bak', EDITS))
