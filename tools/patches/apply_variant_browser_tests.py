#!/usr/bin/env python3
"""
apply_variant_browser_tests.py

Three tests of the report follow the tables that are shown as a browser.

  tests/test_report_browser_tabs.py    A browser draws the columns that
                                       follow the chosen row where a row is
                                       opened, and prints an included row in
                                       the cells of its form: the checks of
                                       the columns that follow a choice read
                                       the opened row, and hold the printed
                                       row to what the command line prints.
                                       The opened row of a browser is headed
                                       by the title of its card and lists
                                       every column but the one of every
                                       transcript, which it shows as a table;
                                       that table is held to the cell.
  tests/test_report_config.py          a rule of a browser that several
                                       tables share is read into the browser
                                       of the form of each.
  tests/test_report_service_blocks.py  the manifest names the word a block
                                       writes for a value the service did
                                       not give.
"""

import sys

import patchlib

EDITS = {
    'tests/test_report_browser_tabs.py': [
        (
            '                                            the chosen row (in the page,\n'
            '                                            from the saved file, opened\n'
            '                                            again, loaded)\n',
            '                                            the chosen row (in the page,\n'
            '                                            from the saved file, opened\n'
            '                                            again, loaded). A table shown\n'
            '                                            as a browser draws those\n'
            '                                            columns in the row that is\n'
            '                                            opened, and prints the row in\n'
            '                                            the cells of its form\n',
        ),
        (
            '                                            gives, the cells of the row;\n'
            '                                            the click closes it\n',
            '                                            gives, the cells of the row;\n'
            '                                            the click closes it. A browser\n'
            '                                            heads the row by the title of\n'
            '                                            its card and shows the column\n'
            '                                            of every transcript as a table\n',
        ),
        (
            '            return {"grid": grid(dep["id"]),\n'
            '                    "held": page.evaluate(HELD, {"id": dep["id"], "columns": dep["columns"]}),\n'
            '                    "drawn": page.evaluate(DRAWN, sel(dep["id"]))}\n',
            '            drawn = page.evaluate(DRAWN, sel(dep["id"]))\n'
            '            if dep["browser"]:\n'
            '                # A browser draws the columns that follow the chosen row\n'
            '                # where a row is opened: the first card is opened and read.\n'
            '                key = first_key({"id": dep["id"]})\n'
            '                page.click(sel(dep["id"], rows + " td:nth-child(3) >> nth=0"))\n'
            '                page.wait_for_selector(sel(dep["id"], ".vb-detail-cells dl.rt-cells"))\n'
            '                drawn = {"columns": dep["columns"],\n'
            '                         "rows": [[key, page.evaluate(OPENED, sel(dep["id"]))["cells"]]]}\n'
            '                page.click(sel(dep["id"], \'[data-act="detail-close"]\'))\n'
            '            return {"grid": grid(dep["id"]),\n'
            '                    "held": page.evaluate(HELD, {"id": dep["id"], "columns": dep["columns"]}),\n'
            '                    "drawn": drawn}\n',
        ),
        (
            '            page.click(sel(tid, rows + " td:nth-child(3) >> nth=0"))\n'
            '            page.wait_for_timeout(200)\n'
            '            e["first"] = page.evaluate(OPENED, sel(tid))\n',
            '            page.click(sel(tid, rows + " td:nth-child(3) >> nth=0"))\n'
            '            page.wait_for_timeout(200)\n'
            '            if mine["browser"]:\n'
            '                # the columns of an opened row of a browser come from its piece of rows\n'
            '                page.wait_for_selector(sel(tid, ".vb-detail-cells dl.rt-cells"))\n'
            '                e["transcripts"] = page.eval_on_selector_all(\n'
            '                    sel(tid, ".vb-transcripts tbody tr"),\n'
            '                    "els => els.map(tr => Array.from(tr.children).map(td => td.textContent))")\n'
            '            e["first"] = page.evaluate(OPENED, sel(tid))\n',
        ),
        (
            '                "dependents": [{"id": t["id"], "tab": t["tab"], "columns": t["following"]["columns"]}\n'
            '                               for t in built if t.get("following")\n',
            '                "dependents": [{"id": t["id"], "tab": t["tab"], "columns": t["following"]["columns"],\n'
            '                                "browser": is_browser(t)}\n'
            '                               for t in built if t.get("following")\n',
        ),
        (
            '        plan["detail"] = [{"table": t["id"], "tab": t["tab"]} for t in built\n'
            '                          if (t.get("form") or {}).get("detail") and view_rows(t, start)]\n',
            '        plan["detail"] = [{"table": t["id"], "tab": t["tab"], "browser": is_browser(t)} for t in built\n'
            '                          if (t.get("form") or {}).get("detail") and view_rows(t, start)]\n',
        ),
        (
            '        def is_events(table):\n'
            '            return (table.get("form") or {}).get("shape") == "events"\n'
            '\n'
            '        def labels_of(table):\n',
            '        def is_events(table):\n'
            '            return (table.get("form") or {}).get("shape") == "events"\n'
            '\n'
            '        def is_browser(table):\n'
            '            return (table.get("form") or {}).get("shape") == "browser"\n'
            '\n'
            '        def by_row(table):\n'
            '            """The columns a browser holds by row only, read from its pieces\n'
            '            of rows."""\n'
            '            pieces = table["pieces"]\n'
            '            cells = [r for file in pieces["files"]\n'
            '                     for r in column_store.read_piece(report / "data" / file)[2]]\n'
            '            return {n: [r[pieces["columns"].index(n)] for r in cells] for n in table["rows_only"]}\n'
            '\n'
            '        def labels_of(table):\n',
        ),
        (
            '            mine = [c for c in got["cells"] if c[0] == table["id"] and c[1] == row_key]\n'
            '            followed = [n for n in table["final_columns"] if n in rule["columns"]]\n'
            '            ok = len(mine) == 1 and mine[0][2] == table["final_columns"] and all(\n'
            '                cell == (want[name][row] if name in rule["columns"] else store[table["id"]][name][row])\n'
            '                for name, cell in zip(mine[0][2], mine[0][3]))\n',
            '            mine = [c for c in got["cells"] if c[0] == table["id"] and c[1] == row_key]\n'
            '            followed = [n for n in table["final_columns"] if n in rule["columns"]]\n'
            '            if is_browser(table):\n'
            '                # A browser prints the row in the cells of its form: what\n'
            '                # the command line prints for the cells as they read for\n'
            '                # the chosen row. The place of the row and its tier are\n'
            "                # the reader's (tests/test_report_browser_variants.py).\n"
            '                cells = [want[name][row] if name in rule["columns"] else store[table["id"]][name][row]\n'
            '                         for name in table["final_columns"]]\n'
            '                printed = final_report.printed_form(\n'
            '                    table, {"columns": [{"name": n} for n in table["final_columns"]],\n'
            '                            "rows": [{"key": row_key, "cells": cells}]}, words)["rows"][0]["cells"]\n'
            '                form = [c for c in table["form"]["cells"]["row"]]\n'
            '                ok = len(mine) == 1 and len(mine[0][3]) == len(printed) and all(\n'
            '                    cell["kind"] in ("index", "tier")\n'
            '                    or "".join(text.split()) == "".join("".join(p["text"] for p in one["parts"]).split())\n'
            '                    for cell, text, one in zip(form, mine[0][3], printed))\n'
            '            else:\n'
            '                ok = len(mine) == 1 and mine[0][2] == table["final_columns"] and all(\n'
            '                    cell == (want[name][row] if name in rule["columns"] else store[table["id"]][name][row])\n'
            '                    for name, cell in zip(mine[0][2], mine[0][3]))\n',
        ),
        (
            '                check(f"24 {tid} ({step}): the head counts the columns listed",\n'
            '                      f"{len(names)} of {len(table[\'columns\'])} columns" in one["head"], one["head"])\n'
            '            every = [n for _heading, listed in (got["all"] or {"groups": []})["groups"] for n in listed]\n'
            '            check(f"24 {tid}: with the other columns loaded, every column of the table is listed",\n'
            '                  sorted(every) == sorted(table["columns"]), f"{len(every)} of {len(table[\'columns\'])}")\n',
            '                if is_browser(table):\n'
            '                    check(f"24 {tid} ({step}): the head names the row by the title of its card",\n'
            '                          one["head"] == store[tid][table["form"]["browser"]["card"]["title"]][row], one["head"])\n'
            '                else:\n'
            '                    check(f"24 {tid} ({step}): the head counts the columns listed",\n'
            '                          f"{len(names)} of {len(table[\'columns\'])} columns" in one["head"], one["head"])\n'
            '            every = [n for _heading, listed in (got["all"] or {"groups": []})["groups"] for n in listed]\n'
            '            if is_browser(table):\n'
            '                listed = table["form"]["browser"]["transcripts"]\n'
            '                check(f"24 {tid}: every column of the table is listed but the one of every transcript",\n'
            '                      sorted(every) == sorted(n for n in table["columns"] if n != listed),\n'
            '                      f"{len(every)} of {len(table[\'columns\'])}")\n'
            '                cell = by_row(table)[listed][row]\n'
            '                want = [] if cell in words else [\n'
            '                    entry.split("|")[:5] + [", ".join(entry.split("|")[5].split("+"))]\n'
            '                    for entry in cell.split(";")]\n'
            '                check(f"24 {tid}: that column is shown as a table, one line per transcript, its fields in "\n'
            '                      f"their cells", bool(want) and got.get("transcripts") == want,\n'
            '                      f"{got.get(\'transcripts\')} for {want}")\n'
            '            else:\n'
            '                check(f"24 {tid}: with the other columns loaded, every column of the table is listed",\n'
            '                      sorted(every) == sorted(table["columns"]), f"{len(every)} of {len(table[\'columns\'])}")\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '        elif cells[1] == "shape":\n'
            '            ok = all(cfg.forms[t]["shape"] == cells[2] for t in tables)\n',
            '        elif cells[1] == "shape":\n'
            '            ok = all(cfg.forms[t]["shape"] == cells[2] for t in tables)\n'
            '        elif rc.is_browser_rule(cells[1]):\n'
            '            # A rule of a browser is read into the browser of the form\n'
            '            # (tests/test_report_variant_browser.py holds each to its row).\n'
            '            ok = all(cfg.forms[t]["shape"] == "browser" and cfg.forms[t].get("browser") for t in tables)\n',
        ),
    ],
    'tests/test_report_service_blocks.py': [
        (
            '              "kind": "answers", "id": "calls_blocks", "services": ["Alpha", "Beta"],\n'
            '              "key": ["Chr", "Start", "Ref", "Alt"], "given": True, "reason": ""}, held)\n',
            '              "kind": "answers", "id": "calls_blocks", "services": ["Alpha", "Beta"],\n'
            '              "key": ["Chr", "Start", "Ref", "Alt"], "given": True, "reason": "",\n'
            '              "missing": "."}, held)\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_browser_tests_v1', '.vbtests.bak', EDITS))
