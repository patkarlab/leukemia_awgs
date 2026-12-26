#!/usr/bin/env python3
"""
apply_report_service_blocks.py

The report of a case shows, under an opened row of the clinical table of
small variants, what four outside services said of the variant.

Why
---
The services were asked by a step of the small-variant path and their
answers were columns of the variant table. They are now asked when the
report is built, by a step of its own (bin/report_variant_services.py),
which writes one answers file per case: for every row and service an
answer, "no record", or "not assessed" with the reason. The report has to
show that file, and the builder had no way to hang anything but a picture
on a row.

Change
------
  bin/report_builder/report_config.py
        a new rule of assets/report_forms.tsv, blocks KIND: the rows of the
        table have blocks, drawn from the answers file of that kind. The
        two asset tables that say how a block is drawn become files of the
        configuration, so the build id follows them.
  bin/report_builder/build_report.py
        row_blocks(): reads the answers file and the two asset tables and
        draws, with service_blocks.py, the block of every service for every
        row; an entry of the file that belongs to no row, or a row without
        an entry, stops the builder. The blocks are written with the column
        store as a table of their own beside the table (data/<table>_blocks),
        one column per service; an internet address in an answer is held
        without its scheme, as in every cell of the store. A report that
        was handed no answers file says so in every block, with the run's
        reason. Four words of the page become general labels.
  bin/report_builder/check_report.py
        check_blocks(): works the blocks out again from the files given and
        compares them with what the report holds, row for row.
  bin/report_builder/assets/js/report_page.js
        the opened row draws its blocks under its columns: the rows of a
        block, a folded table where the asset table asks for one, or the
        state and the reason where the service gave no answer. Every text
        is written as text.
  bin/report_builder/assets/css/report.css
        the look of a block.

Use
---
  python3 tools/patches/apply_report_service_blocks.py --check
  python3 tools/patches/apply_report_service_blocks.py
  python3 tools/patches/apply_report_service_blocks.py --revert
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/report_config.py': [
        (
            '  pictures      KIND by COLUMN: each row has the picture of that kind whose\n'
            '                file name holds the cell of COLUMN where the path of the\n'
            '                kind has its *\n',
            '  pictures      KIND by COLUMN: each row has the picture of that kind whose\n'
            '                file name holds the cell of COLUMN where the path of the\n'
            '                kind has its *\n'
            '  blocks        KIND: each row has, under its columns when it is opened,\n'
            '                what the outside services said of it, one block per\n'
            '                service. KIND is the answers file of the case\n'
            '                (bin/report_variant_services.py), which names the columns\n'
            '                whose cells are the key of a row; how a block is drawn is\n'
            '                assets/report_service_blocks.tsv and\n'
            '                assets/report_service_values.tsv (service_blocks.py)\n',
        ),
        (
            'LINK_RULES = ("choice", "choice_start", "choice_lines", "choice_cards", "follows",\n'
            '              "pictures", "copy_state", "copy_state_files")\n',
            'LINK_RULES = ("choice", "choice_start", "choice_lines", "choice_cards", "follows",\n'
            '              "pictures", "blocks", "copy_state", "copy_state_files")\n'
            'BLOCK_FILES = ("service_blocks", "service_values")\n',
        ),
        (
            '                "choice": None, "follows": None, "pictures": None,\n'
            '                "copy_state": None, "copy_state_files": None,\n'
            '                "stats": {k[5:]: v for k, v in of.items() if k.startswith("stat:")},\n',
            '                "choice": None, "follows": None, "pictures": None,\n'
            '                "blocks": None,\n'
            '                "copy_state": None, "copy_state_files": None,\n'
            '                "stats": {k[5:]: v for k, v in of.items() if k.startswith("stat:")},\n',
        ),
        (
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
        ),
        (
            '            form["pictures"] = {"kind": kind, "column": column}\n',
            '            form["pictures"] = {"kind": kind, "column": column}\n'
            '        if "blocks" in of:\n'
            '            kind = of["blocks"].strip()\n'
            '            if made or kind not in self.inputs or "*" in self.inputs[kind]["path"]:\n'
            '                raise ConfigError(f"{where}: blocks is KIND, a kind of "\n'
            '                                  f"report_inputs.tsv with one file for a case, on "\n'
            '                                  f"a table read from files")\n'
            '            for name in BLOCK_FILES:\n'
            '                path = self.assets / f"report_{name}.tsv"\n'
            '                if not path.is_file():\n'
            '                    raise ConfigError(f"{where}: blocks, and no {path.name} "\n'
            '                                      f"among the asset tables")\n'
            '                self.files[name] = path\n'
            '            form["blocks"] = {"kind": kind}\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            '  <outdir>/pictures/<table>/  the pictures of the rows of a table that has\n'
            '                              them (rule pictures of assets/report_forms.tsv)\n',
            '  <outdir>/pictures/<table>/  the pictures of the rows of a table that has\n'
            '                              them (rule pictures of assets/report_forms.tsv)\n'
            '  <outdir>/data/<table>_blocks/  what the outside services said of each row\n'
            '                              of a table that has such blocks (rule blocks),\n'
            '                              one column per service, row for row\n',
        ),
        (
            'import report_config  # noqa: E402\n'
            'import table_view  # noqa: E402\n'
            '\n'
            '__version__ = "0.6.0"\n',
            'import report_config  # noqa: E402\n'
            'import service_blocks  # noqa: E402\n'
            'import table_view  # noqa: E402\n'
            '\n'
            '__version__ = "0.7.0"\n',
        ),
        (
            'PICTURES = "pictures"\n',
            'PICTURES = "pictures"\n'
            'BLOCKS = "_blocks"\n',
        ),
        (
            '                  "copy", "follows", "follows_columns", "chosen_in_report", "change_drops", "not_chosen", "picture",\n',
            '                  "copy", "follows", "follows_columns", "chosen_in_report", "change_drops", "not_chosen", "picture",\n'
            '                  "blocks", "blocks_field", "blocks_value", "blocks_not_assessed",\n',
        ),
        (
            'def read_rule_files(items):\n',
            'def row_blocks(tid, cfg, table, inputs, labels, reason=None):\n'
            '    """What the outside services said of each row of a table that has such\n'
            '    blocks (rule blocks of report_forms.tsv): {kind, id, services, key,\n'
            '    given, reason, cells}. `cells` is {service: [the block of each row, as\n'
            '    JSON]}; the builder writes them as the columns of a table of their\n'
            '    own and keeps the rest in the manifest.\n'
            '\n'
            '    The blocks are drawn from the answers file of the case by the two\n'
            '    asset tables (service_blocks.py). The key of a row is the cells of the\n'
            '    columns the answers file names, joined by a colon. An entry of the\n'
            '    file that belongs to no row, or a row without an entry, stops the\n'
            '    builder. A report that was handed no answers file says so in every\n'
            '    block, with `reason`: why the run wrote none."""\n'
            '    rule = cfg.form_of(tid)["blocks"]\n'
            '    files = inputs.get(rule["kind"], [])\n'
            '    if len(files) > 1:\n'
            '        raise BuildError(f"table {tid}: {len(files)} files of the kind "\n'
            '                         f"{rule[\'kind\']}; a case has one")\n'
            '    try:\n'
            '        blocks = service_blocks.read_blocks(cfg.files["service_blocks"])\n'
            '        values = service_blocks.read_values(cfg.files["service_values"], blocks)\n'
            '        held = service_blocks.read_answers(files[0]) if files else None\n'
            '    except service_blocks.BlockError as exc:\n'
            '        raise BuildError(f"table {tid}: {exc}") from exc\n'
            '    rows = len(table.column(table.names[0])) if table.names else 0\n'
            '\n'
            '    def cell(block):\n'
            '        return column_store.SCHEME.sub("", json.dumps(\n'
            '            block, ensure_ascii=True, sort_keys=True, separators=(",", ":")))\n'
            '\n'
            '    if held is None:\n'
            '        services = list(blocks)\n'
            '        cells = {service: [cell({"heading": blocks[service][0]["label"],\n'
            '                                 "state": labels["blocks_not_assessed"],\n'
            '                                 "note": reason or "", "rows": []})] * rows\n'
            '                 for service in services}\n'
            '        return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,\n'
            '                "key": [], "given": False, "reason": reason or "", "cells": cells}\n'
            '    services = [s["service"] for s in held["services"]]\n'
            '    words = held.get("words") or {}\n'
            '    absent = [c for c in held["key_columns"] if c not in table.names]\n'
            '    if absent or not isinstance(words.get("answer"), str) \\\n'
            '            or not isinstance(words.get("missing"), str):\n'
            '        raise BuildError(f"table {tid}: the answers file {files[0].name} names "\n'
            '                         f"key columns the table does not have "\n'
            '                         f"({\', \'.join(absent)}), or not its words")\n'
            '    columns = [table.column(c) for c in held["key_columns"]]\n'
            '    keys = [":".join(column[r] for column in columns) for r in range(rows)]\n'
            '    stray = sorted(set(held["variants"]) - set(keys))\n'
            '    lacking = sorted(set(keys) - set(held["variants"]))\n'
            '    if stray or lacking:\n'
            '        raise BuildError(f"table {tid}: the answers file {files[0].name} holds "\n'
            '                         f"{len(stray)} entry(ies) that belong to no row and "\n'
            '                         f"lacks {len(lacking)} row(s) (first: "\n'
            '                         f"{(stray + lacking)[0]})")\n'
            '    draw = service_blocks.Blocks(blocks, values, words["missing"])\n'
            '    try:\n'
            '        drawn = {key: {service: cell(draw.block(service, entries[service],\n'
            '                                                words["answer"]))\n'
            '                       for service in services}\n'
            '                 for key, entries in held["variants"].items()}\n'
            '    except service_blocks.BlockError as exc:\n'
            '        raise BuildError(f"table {tid}: {exc}") from exc\n'
            '    cells = {service: [drawn[key][service] for key in keys] for service in services}\n'
            '    return {"kind": rule["kind"], "id": tid + BLOCKS, "services": services,\n'
            '            "key": list(held["key_columns"]), "given": True, "reason": "",\n'
            '            "cells": cells}\n'
            '\n'
            '\n'
            'def read_rule_files(items):\n',
        ),
        (
            '            shutil.copyfile(path, out / pictures["folder"] / path.name)\n'
            '\n'
            '    files_of = column_store.write_columns(table, tid, out / "data")\n',
            '            shutil.copyfile(path, out / pictures["folder"] / path.name)\n'
            '    blocks = None\n'
            '    if form["blocks"]:\n'
            '        blocks = row_blocks(\n'
            '            tid, cfg, table, inputs, general_labels(wording),\n'
            '            None if inputs.get(form["blocks"]["kind"]) else why_no_file(\n'
            '                [form["blocks"]["kind"]], cfg, wording, run_state))\n'
            '        blocks["files"] = column_store.write_columns(\n'
            '            column_store.table_of(blocks["services"], blocks.pop("cells"),\n'
            '                                  table.rows), blocks["id"], out / "data")\n'
            '\n'
            '    files_of = column_store.write_columns(table, tid, out / "data")\n',
        ),
        (
            '        default_rows=len(shown), choice=chosen, pictures=pictures,\n',
            '        default_rows=len(shown), choice=chosen, pictures=pictures, blocks=blocks,\n',
        ),
        (
            '                digest.update(f"{table[\'id\']}\\t{cell}\\t{column_store.sha256_file(out / table[\'pictures\'][\'folder\'] / name)}\\n".encode())\n',
            '                digest.update(f"{table[\'id\']}\\t{cell}\\t{column_store.sha256_file(out / table[\'pictures\'][\'folder\'] / name)}\\n".encode())\n'
            '        if table.get("blocks"):\n'
            '            for rel in sorted(set(table["blocks"]["files"].values())):\n'
            '                digest.update(f"{table[\'blocks\'][\'id\']}\\t{rel}\\t{column_store.sha256_file(out / \'data\' / rel)}\\n".encode())\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            'import report_config  # noqa: E402\n'
            'import table_view  # noqa: E402\n',
            'import report_config  # noqa: E402\n'
            'import service_blocks  # noqa: E402\n'
            'import table_view  # noqa: E402\n',
        ),
        (
            'def check_links(report, tid, cfg, entry, store, stores, inputs, case, problems):\n'
            '    """The choice, the table a table follows and the pictures of its rows\n'
            '    are what the asset tables and the files given state."""\n'
            '    form = cfg.form_of(tid)\n',
            'def check_blocks(report, tid, cfg, entry, store, inputs, problems):\n'
            '    """What the outside services said of the rows of a table is what the\n'
            '    answers file of the case and the two asset tables state, block for\n'
            '    block and row for row; a report that was handed no answers file says\n'
            '    so in every block."""\n'
            '    held = entry.get("blocks")\n'
            '    if not held:\n'
            '        problems.add(tid, "the asset tables give it blocks, the report none")\n'
            '        return\n'
            '    try:\n'
            '        want = build_report.row_blocks(\n'
            '            tid, cfg, StoreTable(store), inputs,\n'
            '            build_report.general_labels(build_report.texts(cfg)), held.get("reason"))\n'
            '    except (build_report.BuildError, service_blocks.BlockError, KeyError) as exc:\n'
            '        problems.add(tid, f"its blocks cannot be worked out again: {exc}")\n'
            '        return\n'
            '    cells = want.pop("cells")\n'
            '    if {k: v for k, v in held.items() if k != "files"} != want:\n'
            '        problems.add(tid, "its blocks are not of the services, the key and the "\n'
            '                          "answers file the asset tables and the files given state")\n'
            '        return\n'
            '    try:\n'
            '        there = column_store.read_columns(Path(report) / "data", held["id"],\n'
            '                                          held["files"], entry["rows"])\n'
            '    except (column_store.StoreError, KeyError, OSError, ValueError) as exc:\n'
            '        problems.add(tid, f"its blocks cannot be read back: {exc}")\n'
            '        return\n'
            '    for service in want["services"]:\n'
            '        differ = sum(1 for a, b in zip(there.get(service, []), cells[service]) if a != b)\n'
            '        if differ or len(there.get(service, [])) != len(cells[service]):\n'
            '            problems.add(tid, f"the blocks of {service} differ from what the "\n'
            '                              f"answers file states in {differ} row(s)")\n'
            '\n'
            '\n'
            'def check_links(report, tid, cfg, entry, store, stores, inputs, case, problems):\n'
            '    """The choice, the table a table follows, the pictures of its rows and\n'
            '    what the outside services said of them are what the asset tables and\n'
            '    the files given state."""\n'
            '    form = cfg.form_of(tid)\n'
            '    if form["blocks"]:\n'
            '        check_blocks(report, tid, cfg, entry, store, inputs, problems)\n'
            '    elif entry.get("blocks"):\n'
            '        problems.add(tid, "the report gives it blocks, the asset tables none")\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '        tables[spec.id] = new E.Table({ id: spec.id, rows: spec.rows, columns: spec.columns, key: spec.key });\n'
            '      }\n'
            '    });\n',
            '        tables[spec.id] = new E.Table({ id: spec.id, rows: spec.rows, columns: spec.columns, key: spec.key });\n'
            '        /* What the outside services said of each row is held like a table\n'
            '         * of its own: one column per service, row for row. */\n'
            '        if (spec.blocks) {\n'
            '          specs[spec.blocks.id] = { id: spec.blocks.id, files: spec.blocks.files };\n'
            '          tables[spec.blocks.id] = new E.Table({ id: spec.blocks.id, rows: spec.rows, columns: spec.blocks.services, key: [] });\n'
            '        }\n'
            '      }\n'
            '    });\n',
        ),
        (
            '    if (picture) { this.detailBox.appendChild(picture); }\n'
            '    this.detailBox.appendChild(list);\n'
            '    this.draw();\n'
            '  };\n',
            '    if (picture) { this.detailBox.appendChild(picture); }\n'
            '    this.detailBox.appendChild(list);\n'
            '    this.drawBlocks(row);\n'
            '    this.draw();\n'
            '  };\n'
            '\n'
            '  /* What the outside services said of the opened row, one block per\n'
            '   * service, under its columns. The blocks are loaded when a row is first\n'
            '   * opened. */\n'
            '  Frame.prototype.drawBlocks = function (row) {\n'
            '    var self = this, blocks = this.spec.blocks;\n'
            '    if (!blocks) { return; }\n'
            '    var box = el("div", { class: "rt-blocks", "data-blocks": blocks.id }, [\n'
            '      el("div", { class: "rt-cells-group", text: this.labels.blocks })]);\n'
            '    this.detailBox.appendChild(box);\n'
            '    ensureColumns(blocks.id, blocks.services, function (problem) {\n'
            '      if (problem) { self.fail(problem); return; }\n'
            '      if (self.detail !== row) { return; }\n'
            '      blocks.services.forEach(function (service) {\n'
            '        box.appendChild(blockOf(service, JSON.parse(tables[blocks.id].column(service).cell(row)), self.labels));\n'
            '      });\n'
            '    });\n'
            '  };\n'
            '\n'
            '  /* A value of a block: in its style where it has one. Every text of a\n'
            '   * block is written as text, never as markup. */\n'
            '  function blockValue(text, style) {\n'
            '    return style && LOOK[style] ? el("span", { class: LOOK[style], text: text }) : document.createTextNode(text);\n'
            '  }\n'
            '\n'
            '  /* The block of one service for one row: its rows, or, where the service\n'
            '   * gave no answer, the state and the reason. */\n'
            '  function blockOf(service, block, labels) {\n'
            '    var node = el("section", { class: "rt-block", "data-service": service, "data-state": block.state }, [\n'
            '      el("div", { class: "rt-block-head", text: block.heading })]);\n'
            '    if (!block.rows.length) {\n'
            '      node.appendChild(el("p", { class: "rt-block-state",\n'
            '        text: block.state + (block.note && !isWord(block.note) ? ": " + block.note : "") }));\n'
            '      return node;\n'
            '    }\n'
            '    var list = el("dl", { class: "rt-cells rt-block-rows" });\n'
            '    block.rows.forEach(function (r) {\n'
            '      if (r.k === "row") {\n'
            '        list.appendChild(el("dt", { text: r.l }));\n'
            '        list.appendChild(el("dd", {}, [blockValue(r.v, r.s)].concat(\n'
            '          r.t ? [el("span", { class: "rt-block-after", text: " " + r.t })] : [])));\n'
            '      } else if (r.k === "para") {\n'
            '        list.appendChild(el("dt", { text: r.l }));\n'
            '        list.appendChild(el("dd", { class: "rt-block-para", text: r.v }));\n'
            '      } else if (r.k === "fold") {\n'
            '        var head = r.h.length ? r.h : [labels.blocks_field, labels.blocks_value];\n'
            '        list.appendChild(el("dd", { class: "rt-block-fold" }, [el("details", {}, [\n'
            '          el("summary", { text: r.l }),\n'
            '          el("table", { class: "table table-sm rt-block-table" }, [\n'
            '            el("thead", {}, [el("tr", {}, head.map(function (h) { return el("th", { text: h }); }))]),\n'
            '            el("tbody", {}, r.r.map(function (cells) {\n'
            '              return el("tr", {}, cells.map(function (c) { return el("td", {}, [blockValue(c.v, c.s)]); }));\n'
            '            }))])])]));\n'
            '      } else if (r.k === "foot") {\n'
            '        list.appendChild(el("dd", { class: "rt-block-foot", text: r.v }));\n'
            '      }\n'
            '    });\n'
            '    node.appendChild(list);\n'
            '    return node;\n'
            '  }\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.cr-picture { display: block; max-width: 100%; height: auto; margin: 0.4rem 0; border: 1px solid #dee2e6; }\n',
            '.cr-picture { display: block; max-width: 100%; height: auto; margin: 0.4rem 0; border: 1px solid #dee2e6; }\n'
            '/* What the outside services said of an opened row: one block per service. */\n'
            '.rt-blocks { margin-top: 0.6rem; font-size: 0.85rem; }\n'
            '.rt-block { margin: 0.4rem 0; padding: 0.4rem 0.6rem; background: #f8f9fa; border-left: 3px solid #6c757d; }\n'
            '.rt-block-head { margin: 0 0 0.25rem; font-size: 0.75rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em; color: #495057; }\n'
            '.rt-block-state { margin: 0; color: #495057; }\n'
            '.rt-block-rows { max-height: none; overflow: visible; }\n'
            '.rt-block-after { color: #495057; }\n'
            '.rt-block-fold, .rt-block-foot { grid-column: 1 / -1; }\n'
            '.rt-block-foot { color: #495057; font-size: 0.8rem; }\n'
            '.rt-block-table { width: auto; font-size: 0.8rem; margin: 0.25rem 0 0; }\n'
            '.rt-block-table td, .rt-block-table th { word-break: break-word; }\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_service_blocks_v1', '.service_blocks.bak', EDITS))
