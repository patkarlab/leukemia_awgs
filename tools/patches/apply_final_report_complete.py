#!/usr/bin/env python3
"""
The final report of a case is complete, and no section is wider than a
printed A4 page.

It states the sample, the chosen hypothesis with its cards, lines and
picture, the included rows of each tab under the tab's name, the excluded
variants with the reason, the values in force of every filter and the
versions (assets/report_final.tsv). The rule report_columns names the columns
a plain table prints. A word of the language stays whole; an identifier or an
allele may break after a mark inside it.
"""

import sys

import patchlib

EDITS = {
    'bin/render_final_report.py': [
        (
            '\n'
            "The report proposes; the selection is the reader's. This script chooses no\n",
            '\n'
            'Beside the rows it states what every final report of the case states\n'
            '(assets/report_final.tsv): the sample, the row chosen in a table on which the\n'
            'reader chooses one with its lines and its picture, the values in force of\n'
            'every filter, and the versions. It is as wide as a printed A4 page.\n'
            '\n'
            "The report proposes; the selection is the reader's. This script chooses no\n",
        ),
        (
            'import final_report  # noqa: E402\n'
            '\n'
            '__version__ = "0.4.0"\n',
            'import final_report  # noqa: E402\n'
            'import table_view  # noqa: E402\n'
            'from markupsafe import Markup, escape  # noqa: E402\n'
            '\n'
            '__version__ = "0.5.0"\n',
        ),
        (
            '    return wording\n'
            '\n',
            '    return wording\n'
            '\n'
            '\n'
            'def carried(report, file):\n'
            '    """A picture of the report as an address that holds the picture itself,\n'
            '    or None."""\n'
            '    path = report / file\n'
            '    kind = MEDIA.get(path.suffix.lower())\n'
            '    if kind is None or not path.is_file():\n'
            '        return None\n'
            '    return f"data:{kind};base64," + base64.b64encode(path.read_bytes()).decode("ascii")\n'
            '\n'
            '\n'
            'def broken(text):\n'
            '    """A text of a cell with the places at which a long word may break."""\n'
            '    pieces = table_view.breakable(text)\n'
            '    out = Markup("")\n'
            '    for n, piece in enumerate(pieces):\n'
            '        if n and not pieces[n - 1][-1].isspace() and not piece[0].isspace():\n'
            '            out += Markup("<wbr>")\n'
            '        out += escape(piece)\n'
            '    return out\n'
            '\n',
        ),
        (
            '    pictures = {}\n'
            '    for section in model["sections"]:\n',
            '    pictures = {}\n'
            '    chosen_of = {choice["table"]: choice["key"] for choice in model["choices"]}\n'
            '    for section in model["sections"]:\n',
        ),
        (
            '            if not row.get("picture"):\n',
            '            # the picture of the chosen row stands above, with its lines\n'
            '            if not row.get("picture") or chosen_of.get(section["table"]) == row["key"]:\n',
        ),
        (
            '            path = args.report / row["picture"]\n'
            '            kind = MEDIA.get(path.suffix.lower())\n'
            '            if kind is None or not path.is_file():\n',
            '            data = carried(args.report, row["picture"])\n'
            '            if data is None:\n',
        ),
        (
            '                "said": f"{words.get(\'picture\', \'Picture\')} ({row[\'key\']})",\n'
            '                "data": f"data:{kind};base64,"\n'
            '                        + base64.b64encode(path.read_bytes()).decode("ascii")}\n',
            '                "said": f"{words.get(\'picture\', \'Picture\')} ({row[\'key\']})", "data": data}\n',
        ),
        (
            '        same = choice["key"] == choice["start"]\n'
            '        choices.append(dict(\n'
            '            choice, chosen=labels["chosen"],\n',
            '        same = choice["key"] == choice["start"]\n'
            '        data = carried(args.report, choice["picture"]) if choice["picture"] else None\n'
            '        if choice["picture"] and data is None:\n'
            '            sys.stderr.write(f"render_final_report: table {choice[\'table\']}, row {choice[\'key\']}: "\n'
            '                             f"no picture {choice[\'picture\']}\\n")\n'
            '            return 1\n'
            '        choices.append(dict(\n'
            '            choice, chosen=labels["chosen"], data=data, picture_said=labels.get("picture", "Picture"),\n',
        ),
        (
            '                      autoescape=True, undefined=StrictUndefined)\n'
            '    page = env.get_template("final_report.html.j2").render(\n',
            '                      autoescape=True, undefined=StrictUndefined)\n'
            '    env.filters["broken"] = broken\n'
            '    page = env.get_template("final_report.html.j2").render(\n',
        ),
        (
            '        not_chosen=not_chosen,\n',
            '        not_chosen=not_chosen, final=manifest.get("final"), filters=model["filters"],\n'
            '        labels=manifest.get("labels") or {}, tab_labels={t["id"]: t["label"] for t in manifest["tabs"]},\n'
            '        no_filter={t["id"]: ((t.get("form") or {}).get("labels") or {}).get("no_filter", "") for t in manifest["tables"]},\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.final-table { font-size: 0.85rem; width: auto; }\n',
            '/* The final report has the width of a printed page (A4 less its margins) on\n'
            '   the screen too: what the reader sees is what is printed. */\n'
            '#final-body { max-width: 190mm; }\n'
            '.final-table { font-size: 8pt; width: auto; max-width: 100%; }\n'
            '.final-table > :not(caption) > * > * { padding: 0.12rem 0.2rem; }\n'
            '.final-table td, .final-table th { overflow-wrap: break-word; }\n'
            '.final-heading { font-size: 1.1rem; font-weight: 600; margin: 1.1rem 0 0.35rem; border-bottom: 1px solid #adb5bd; break-after: avoid; }\n'
            '.final-items { display: grid; grid-template-columns: minmax(0, 14rem) minmax(0, 1fr); gap: 0.1rem 0.8rem; font-size: 9pt; margin: 0 0 0.5rem; }\n'
            '.final-items dt { font-weight: 400; color: #495057; }\n'
            '.final-items dd { margin: 0; min-width: 0; overflow-wrap: break-word; }\n'
            '.final-under { color: #6c757d; }\n'
            '.final-cards { font-size: 9pt; margin: 0 0 0.3rem; display: flex; flex-wrap: wrap; gap: 0.1rem 1.2rem; }\n'
            '.final-chosen-picture { margin: 0.5rem 0 0.8rem; break-inside: avoid; }\n'
            '.final-chosen-picture img { display: block; max-width: 100%; height: auto; border: 1px solid #dee2e6; }\n'
            '.final-chosen-picture figcaption { font-size: 0.8rem; color: #495057; margin-top: 0.2rem; }\n',
        ),
        (
            '\n'
            '@media print {\n',
            '\n'
            '@page { size: A4; margin: 10mm; }\n'
            '@media print {\n'
            '  .final-table tr { break-inside: avoid; }\n'
            '  .final h3 { break-after: avoid; }\n',
        ),
        (
            '  .final { padding: 0; }\n'
            '  .final-table { font-size: 8pt; }\n'
            '}\n',
            '  .final { padding: 0; }\n'
            '}\n',
        ),
    ],
    'bin/report_builder/assets/js/report_engine.js': [
        (
            '  function finalReport(tables, specs, selection, views, chosen) {\n',
            '  /* A text in the pieces between which a line may break. A word of the\n'
            '   * language stays whole. Any other run of letters, digits and marks that is\n'
            '   * longer than PIECE may break after each mark inside it (not after the comma\n'
            '   * of a number), and every PIECE letters where it holds none, so that no cell of a printed table asks for\n'
            '   * more room than a word. The pieces joined are the text. */\n'
            '  var PIECE = 10, WHOLE = /^[A-Za-z]{1,18}$/, BASES = /^[ACGTN]+$/;\n'
            '  function whole(word) { return word.length <= PIECE || (WHOLE.test(word) && !BASES.test(word)); }\n'
            '  function breakable(text) {\n'
            '    var out = [];\n'
            '    (String(text).match(/\\s+|\\S+/g) || []).forEach(function (word) {\n'
            '      if (/^\\s/.test(word) || whole(word) || whole(word.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9]+$/g, ""))) { out.push(word); return; }\n'
            '      word.match(/(?:,(?=\\d)|[^:;,_.\\/|)>=\\]\\-])*(?:(?!,\\d)[:;,_.\\/|)>=\\]\\-])+|(?:,(?=\\d)|[^:;,_.\\/|)>=\\]\\-])+/g).forEach(function (piece) {\n'
            '        if (whole(piece.replace(/[^A-Za-z0-9]+$/, ""))) { out.push(piece); return; }\n'
            '        for (var i = 0; i < piece.length; i += PIECE) { out.push(piece.slice(i, i + PIECE)); }\n'
            '      });\n'
            '    });\n'
            '    return out;\n'
            '  }\n'
            '\n'
            '  function finalReport(tables, specs, selection, views, chosen, final) {\n',
        ),
        (
            '    var titles = Object.create(null);\n'
            '    specs.forEach(function (spec) { titles[spec.id] = spec.title; });\n',
            '    var titles = Object.create(null);\n'
            '    function stated(spec, table, row, names) {\n'
            '      return names.map(function (name) {\n'
            '        return { name: name, label: (spec.labels && spec.labels[name]) || name, text: table.column(name).cell(row) };\n'
            '      });\n'
            '    }\n'
            '    function pictureAt(spec, table, row) {\n'
            '      var pictures = spec.pictures && table.has(spec.pictures.column) ? spec.pictures : null;\n'
            '      var file = pictures ? pictures.files[table.column(pictures.column).cell(row)] : null;\n'
            '      return file ? pictures.folder + "/" + file : null;\n'
            '    }\n'
            '    specs.forEach(function (spec) { titles[spec.id] = spec.title; });\n',
        ),
        (
            '        lines: spec.form.choice.lines.map(function (name) {\n'
            '          return { name: name, label: (spec.labels && spec.labels[name]) || name, text: table.column(name).cell(row) };\n'
            '        })\n',
            '        cards: stated(spec, table, row, spec.form.choice.cards || []),\n'
            '        lines: stated(spec, table, row, spec.form.choice.lines),\n'
            '        picture: pictureAt(spec, table, row)\n',
        ),
        (
            '    return { choices: choices, sections: sections, missing: missing, changed: changed, not_chosen: notChosen };\n',
            '    /* The values in force of every filter: of the tables the asset table\n'
            '     * names, whether or not a row of them is included. Without a view of\n'
            '     * its own a table stands as the report starts it. */\n'
            '    var filters = [];\n'
            '    ((final || {}).filters || []).forEach(function (id) {\n'
            '      var spec = specs.filter(function (s) { return s.id === id; })[0], view = views[id];\n'
            '      if (!spec) { return; }\n'
            '      var at = view ? view.filters || {} : spec.default_filters || {};\n'
            '      var order = view && view.sort ? view.sort : spec.default_sort || [];\n'
            '      filters.push({ table: id, tab: spec.tab, title: spec.title,\n'
            '                     view: describeView(spec.form, at, spec.labels).concat(describeSort(spec.form, order, spec.labels)),\n'
            '                     included: selection.count(id), excluded: selection.excludedKeys(id).length });\n'
            '    });\n'
            '    return { choices: choices, sections: sections, missing: missing, changed: changed, not_chosen: notChosen,\n'
            '             filters: filters };\n',
        ),
        (
            '    describeView: describeView,\n'
            '    describeSort: describeSort,\n',
            '    describeView: describeView,\n'
            '    breakable: breakable,\n'
            '    describeSort: describeSort,\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '      drawFinal(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys()));\n',
            '      drawFinal(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final));\n',
        ),
        (
            '      if (t.choice) { names = names.concat(t.form.choice.lines); }\n',
            '      if (t.choice) { names = names.concat(t.form.choice.cards || [], t.form.choice.lines); }\n',
        ),
        (
            '\n'
            '  function drawFinal(report) {\n'
            '    var box = document.getElementById("final-body");\n',
            '\n'
            '  /* A long word in a cell of the final report may break after each mark\n'
            '   * inside it, so that no table asks for more than the width of the page. */\n'
            '  function breakLong(node) {\n'
            '    var texts = [], walk = document.createTreeWalker(node, 4 /* text */);\n'
            '    while (walk.nextNode()) { texts.push(walk.currentNode); }\n'
            '    texts.forEach(function (t) {\n'
            '      var pieces = E.breakable(t.nodeValue);\n'
            '      if (pieces.length < 2) { return; }\n'
            '      pieces.forEach(function (piece, i) {\n'
            '        if (i && !/\\s$/.test(pieces[i - 1]) && !/^\\s/.test(piece)) { t.parentNode.insertBefore(document.createElement("wbr"), t); }\n'
            '        t.parentNode.insertBefore(document.createTextNode(piece), t);\n'
            '      });\n'
            '      t.parentNode.removeChild(t);\n'
            '    });\n'
            '  }\n'
            '\n'
            '  /* Items of the final report, one per line: the label, the value, and a\n'
            '   * second value after it. */\n'
            '  function statedList(items, attribute) {\n'
            '    var list = el("dl", { class: "final-items" });\n'
            '    items.forEach(function (item) {\n'
            '      var at = {}; at[attribute] = item.id || item.name;\n'
            '      list.appendChild(el("dt", { title: item.about || "", text: item.label }));\n'
            '      list.appendChild(el("dd", at, [item.text].concat(item.under ? [" ", el("span", { class: "final-under", text: "(" + item.under + ")" })] : [])));\n'
            '    });\n'
            '    return list;\n'
            '  }\n'
            '\n'
            '  function drawFinal(report) {\n'
            '    var box = document.getElementById("final-body"), always = manifest.final, general = manifest.labels || {};\n',
        ),
        (
            '      " · report build " + manifest.build + " · " + selection.count() + " rows included" }));\n'
            '    /* The row chosen in a table on which the reader chooses one is a\n',
            '      " · report build " + manifest.build + " · " + selection.count() + " rows included" }));\n'
            '    if (always && always.sample.length) {\n'
            '      box.appendChild(el("div", { class: "final-part", "data-part": "sample" }, [\n'
            '        el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: general.final_sample }), statedList(always.sample, "data-item")]));\n'
            '    }\n'
            '    /* The row chosen in a table on which the reader chooses one is a\n',
        ),
        (
            '        (!same && labels.rerun ? ". " + filled(labels.rerun, { key: choice.key }) : "")]));\n'
            '    });\n',
            '        (!same && labels.rerun ? ". " + filled(labels.rerun, { key: choice.key }) : "")]));\n'
            '      var more = el("div", { class: "final-part final-chosen", "data-choice-of": choice.table }, [\n'
            '        choice.cards.length ? el("p", { class: "final-cards" }, choice.cards.map(function (c) {\n'
            '          return el("span", { "data-card": c.name }, [c.label + " ", el("strong", { text: c.text })]); })) : "",\n'
            '        statedList(choice.lines, "data-line")]);\n'
            '      if (choice.picture) {\n'
            '        more.appendChild(el("figure", { class: "final-chosen-picture" }, [\n'
            '          el("img", { src: choice.picture.split("/").map(encodeURIComponent).join("/"), alt: labels.picture }),\n'
            '          el("figcaption", { text: labels.picture })]));\n'
            '      }\n'
            '      box.appendChild(more);\n'
            '    });\n',
        ),
        (
            '    }\n'
            '    report.sections.forEach(function (section) {\n',
            '    }\n'
            '    var tab = null, shownChoice = {};\n'
            '    report.choices.forEach(function (c) { shownChoice[c.table] = c.key; });\n'
            '    report.sections.forEach(function (section) {\n'
            '      if (section.tab !== tab) {\n'
            '        tab = section.tab;\n'
            '        box.appendChild(el("div", { class: "final-heading final-tab", role: "heading", "aria-level": "3", "data-tab-of": tab,\n'
            '          text: manifest.tabs.filter(function (t) { return t.id === tab; })[0].label }));\n'
            '      }\n',
        ),
        (
            '          if (!r.picture) { return; }\n',
            '          /* the picture of the chosen row stands above, with its lines */\n'
            '          if (!r.picture || shownChoice[section.table] === r.key) { return; }\n',
        ),
        (
            '    });\n'
            '    document.body.classList.add("final-open");\n',
            '    });\n'
            '    if (report.filters.length) {\n'
            '      box.appendChild(el("div", { class: "final-part", "data-part": "filters" }, [\n'
            '        el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: general.final_filters }),\n'
            '        el("p", { class: "final-view", text: general.final_filters_about }),\n'
            '        statedList(report.filters.map(function (f) {\n'
            '          return { id: f.table, label: f.title, text: f.view.length ? f.view.join(" \\u00b7 ") : labelsOf(specs[f.table]).no_filter,\n'
            '                   under: filled(general.final_counts, f) };\n'
            '        }), "data-filters-of")]));\n'
            '    }\n'
            '    if (always && always.versions.length) {\n'
            '      box.appendChild(el("div", { class: "final-part", "data-part": "versions" }, [\n'
            '        el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: general.final_versions }), statedList(always.versions, "data-item")]));\n'
            '    }\n'
            '    Array.prototype.forEach.call(box.querySelectorAll(".final-table thead, .final-table tbody, .final-items dd"), breakLong);\n'
            '    document.body.classList.add("final-open");\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            '                       {c["column"] for c in listed if c["final"]}, spec["key"],\n',
            '                       set(cfg.final_columns(tid)), spec["key"],\n',
        ),
        (
            '        final_columns=[c["column"] for c in listed if c["final"]],\n',
            '        final_columns=cfg.final_columns(tid),\n',
        ),
        (
            '        blocks = overview.read(args.assets, cfg)\n'
            '    except overview.OverviewError as exc:\n',
            '        blocks = overview.read(args.assets, cfg)\n'
            '        final = overview.read_final(args.assets, cfg)\n'
            '    except overview.OverviewError as exc:\n',
        ),
        (
            '        cfg.files["overview"] = args.assets / overview.FILE\n'
            '\n',
            '        cfg.files["overview"] = args.assets / overview.FILE\n'
            '    if final is not None:\n'
            '        cfg.files["final"] = args.assets / overview.FINAL_FILE\n'
            '\n',
        ),
        (
            '            words) if blocks is not None else None\n'
            '    except overview.OverviewError as exc:\n',
            '            words) if blocks is not None else None\n'
            '        manifest["final"] = overview.build_final(\n'
            '            final, held, entries, stated, report_values(manifest)) if final is not None else None\n'
            '    except overview.OverviewError as exc:\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            '            manifest.get("stated") or {}, build_report.report_values(manifest), words)))\n'
            '    except (overview.OverviewError, KeyError) as exc:\n',
            '            manifest.get("stated") or {}, build_report.report_values(manifest), words)))\n'
            '        final = overview.read_final(Path(assets), cfg)\n'
            '        want_final = None if final is None else json.loads(json.dumps(overview.build_final(\n'
            '            final, held, {t["id"]: t for t in manifest.get("tables", [])}, manifest.get("stated") or {},\n'
            '            build_report.report_values(manifest))))\n'
            '    except (overview.OverviewError, KeyError) as exc:\n',
        ),
        (
            '        problems.add("overview", "it does not state what the tables of the report hold")\n'
            '\n',
            '        problems.add("overview", "it does not state what the tables of the report hold")\n'
            '    if manifest.get("final") != want_final:\n'
            '        problems.add("final report", "what every final report states is not what the tables of the report hold")\n'
            '\n',
        ),
        (
            '                "final_columns": [c["column"] for c in listed if c["final"]],\n',
            '                "final_columns": cfg.final_columns(tid),\n',
        ),
    ],
    'bin/report_builder/final_report.py': [
        (
            '        lines = spec["form"]["choice"]["lines"]\n'
            '        cells_of = column_store.read_columns(\n',
            '        lines = spec["form"]["choice"]["lines"]\n'
            '        cards = spec["form"]["choice"].get("cards") or []\n'
            '        pictures = spec.get("pictures")\n'
            '        cells_of = column_store.read_columns(\n',
        ),
        (
            '            list(dict.fromkeys([column] + lines)))\n',
            '            list(dict.fromkeys([column] + cards + lines + ([pictures["column"]] if pictures else []))))\n',
        ),
        (
            '            "key": key, "start": spec["choice"]["start"],\n'
            '            "lines": [{"name": n, "label": labels.get(n, n), "text": cells_of[n][row]}\n',
            '            "key": key, "start": spec["choice"]["start"],\n'
            '            "cards": [{"name": n, "label": labels.get(n, n), "text": cells_of[n][row]}\n'
            '                      for n in cards],\n'
            '            "picture": f"{pictures[\'folder\']}/{pictures[\'files\'][cells_of[pictures[\'column\']][row]]}"\n'
            '                       if pictures and pictures["files"].get(cells_of[pictures["column"]][row]) else None,\n'
            '            "lines": [{"name": n, "label": labels.get(n, n), "text": cells_of[n][row]}\n',
        ),
        (
            '                    missing.append({"table": table, "key": entry["key"]})\n'
            '    return {"choices": choices, "sections": sections, "missing": missing,\n'
            '            "changed": changed, "not_chosen": not_chosen}\n',
            '                    missing.append({"table": table, "key": entry["key"]})\n'
            '    # The values in force of every filter: of the tables the asset table\n'
            '    # names, whether or not a row of them is included. Without a view of its\n'
            '    # own a table stands as the report starts it.\n'
            '    filters = []\n'
            '    for spec in (next((s for s in built if s["id"] == name), None)\n'
            '                 for name in (manifest.get("final") or {}).get("filters") or []):\n'
            '        if spec is None:\n'
            '            continue\n'
            '        view = views.get(spec["id"])\n'
            '        at = view.get("filters") or {} if view else spec.get("default_filters") or {}\n'
            '        sort = view["sort"] if view and view.get("sort") is not None else spec.get("default_sort") or []\n'
            '        taken = {entry["key"] for entry in once(selection["tables"].get(spec["id"]) or [])}\n'
            '        left = {entry["key"] for entry in once((selection.get("excluded") or {}).get(spec["id"]) or [])}\n'
            '        filters.append({"table": spec["id"], "tab": spec["tab"], "title": spec["title"],\n'
            '                        "view": table_view.describe_view(spec["form"], at, spec.get("labels") or {})\n'
            '                        + table_view.describe_sort(spec["form"], sort, spec.get("labels") or {}),\n'
            '                        "included": len(taken), "excluded": len(left - taken)})\n'
            '    return {"choices": choices, "sections": sections, "missing": missing,\n'
            '            "changed": changed, "not_chosen": not_chosen, "filters": filters}\n',
        ),
    ],
    'bin/report_builder/overview.py': [
        (
            '                    TABLE; it follows the choice\n'
            '              stated NAME           what the run states (--state)\n',
            '                    TABLE; it follows the choice\n'
            '              pairs TABLE COLUMN|COLUMN [where CONDITION]   the cells of\n'
            '                    these columns of the rows that meet it, side by side,\n'
            '                    each once\n'
            '              stated NAME           what the run states (--state)\n',
        ),
        (
            'An item whose table is not in the report reads "not run".\n'
            '"""\n',
            'An item whose table is not in the report reads "not run".\n'
            '\n'
            'What every final report of a case states beside the included rows is worked\n'
            'out by the same rules, from assets/report_final.tsv (read_final, build_final).\n'
            '"""\n',
        ),
        (
            'CELL = re.compile(r"^(cell|chosen) ([a-z][a-z0-9_]*)\\.([A-Za-z_][A-Za-z0-9_]*)(?: where (.+))?$")\n'
            'COUNT = re.compile(r"^count ([a-z][a-z0-9_]*)(?: where (.+))?$")\n',
            'CELL = re.compile(r"^(cell|chosen) ([a-z][a-z0-9_]*)\\.([A-Za-z_][A-Za-z0-9_]*)(?: where (.+))?$")\n'
            'PAIRS = re.compile(r"^pairs ([a-z][a-z0-9_]*) ([A-Za-z0-9_]+(?:\\|[A-Za-z0-9_]+)*)(?: where (.+))?$")\n'
            'COUNT = re.compile(r"^count ([a-z][a-z0-9_]*)(?: where (.+))?$")\n',
        ),
        (
            '        out = {"kind": "count", "table": table, "column": None,\n'
            '               "filters": report_config.parse_filter(condition, where) if condition else {}}\n',
            '        out = {"kind": "count", "table": table, "column": None,\n'
            '               "filters": report_config.parse_filter(condition, where) if condition else {}}\n'
            '    elif PAIRS.match(text):\n'
            '        table, columns, condition = PAIRS.match(text).groups()\n'
            '        out = {"kind": "pairs", "table": table, "columns": columns.split("|"),\n'
            '               "filters": report_config.parse_filter(condition, where) if condition else {}}\n',
        ),
        (
            '        return {"text": str(len(meeting(table, value["filters"], where)))}\n'
            '    if value["column"] not in table["names"]:\n',
            '        return {"text": str(len(meeting(table, value["filters"], where)))}\n'
            '    if value["kind"] == "pairs":\n'
            '        absent = [c for c in value["columns"] if c not in table["names"]]\n'
            '        if absent:\n'
            '            raise OverviewError(f"{where}: table {value[\'table\']} has no column {\', \'.join(absent)}")\n'
            '        cells = [table["column"](c) for c in value["columns"]]\n'
            '        said = dict.fromkeys(" ".join(c[r] for c in cells) for r in meeting(table, value["filters"], where))\n'
            '        return {"text": "; ".join(said) if said else NONE}\n'
            '    if value["column"] not in table["names"]:\n',
        ),
        (
            '        out.append(entry)\n'
            '    return out\n',
            '        out.append(entry)\n'
            '    return out\n'
            '\n'
            '\n'
            'FINAL_FILE = "report_final.tsv"\n'
            'FINAL_COLUMNS = ["part", "item", "order", "label", "value", "under", "about"]\n'
            'FINAL_PARTS = ("sample", "filters", "versions")\n'
            '\n'
            '\n'
            'def read_final(assets, cfg):\n'
            '    """What every final report states, from the asset table: {sample: [items],\n'
            '    versions: [items], filters: [tables]}, or None where the folder has none."""\n'
            '    path = assets / FINAL_FILE\n'
            '    if not path.is_file():\n'
            '        return None\n'
            '    tables = {t["id"]: t for t in cfg.tables}\n'
            '    parts = {part: [] for part in FINAL_PARTS}\n'
            '    for row in report_config.read_asset(path, FINAL_COLUMNS):\n'
            '        where = f"{FINAL_FILE}, {row[\'part\']}.{row[\'item\']}"\n'
            '        if row["part"] not in FINAL_PARTS:\n'
            '            raise OverviewError(f"{where}: part is one of {\', \'.join(FINAL_PARTS)}")\n'
            '        order = report_config.whole(row["order"], f"{where}, order")\n'
            '        if any(order == o or row["item"] == i for o, i, _held in parts[row["part"]]):\n'
            '            raise OverviewError(f"{where}: its order or its name is there twice")\n'
            '        if row["part"] == "filters":\n'
            '            names = [n.strip() for n in row["value"].split("|")]\n'
            '            wrong = [n for n in names if n not in tables]\n'
            '            if wrong or parts["filters"] or len(set(names)) != len(names):\n'
            '                raise OverviewError(f"{where}: one item, whose value names tables, each once"\n'
            '                                    + (f"; no table {\', \'.join(wrong)}" if wrong else ""))\n'
            '            held = names\n'
            '        else:\n'
            '            held = {"id": row["item"], "label": row["label"], "about": row["about"],\n'
            '                    "value": parse_value(row["value"], tables, where),\n'
            '                    "under": None if row["under"].strip() == NONE else parse_value(row["under"], tables, where)}\n'
            '            if any(v and v["kind"] == "chosen" for v in (held["value"], held["under"])):\n'
            '                raise OverviewError(f"{where}: the chosen row stands in every final report with its lines")\n'
            '        parts[row["part"]].append((order, row["item"], held))\n'
            '    out = {part: [held for _order, _item, held in sorted(parts[part], key=lambda p: p[0])] for part in FINAL_PARTS}\n'
            '    out["filters"] = out["filters"][0] if out["filters"] else []\n'
            '    return out\n'
            '\n'
            '\n'
            'def build_final(final, held, entries, stated, about) -> dict:\n'
            '    """What every final report states, for the manifest. A table of the\n'
            '    filters that is not in this report is left out."""\n'
            '    out = {"filters": [t for t in final["filters"] if entries[t]["status"] == "built" and entries[t].get("form")]}\n'
            '    for part in ("sample", "versions"):\n'
            '        out[part] = []\n'
            '        for item in final[part]:\n'
            '            where = f"{FINAL_FILE}, {part}.{item[\'id\']}"\n'
            '            under = value_of(item["under"], held, entries, stated, about, where)["text"] if item["under"] else NONE\n'
            '            out[part].append({"id": item["id"], "label": item["label"], "about": item["about"],\n'
            '                              "text": value_of(item["value"], held, entries, stated, about, where)["text"],\n'
            '                              "under": None if under == NONE else under})\n'
            '    return out\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '                are INDEX_OF_COLUMNS of build_report.py\n'
            '  file_links    COLUMN: the cell is a path under the output folder of the\n',
            '                are INDEX_OF_COLUMNS of build_report.py\n'
            '  report_columns  COLUMN|COLUMN: the columns of a plain table that the final\n'
            '                report prints, in this order, in the place of those marked\n'
            '                final_report in report_columns.tsv: a printed page has room\n'
            '                for about twelve\n'
            '  file_links    COLUMN: the cell is a path under the output folder of the\n',
        ),
        (
            '              "file_links")\n',
            '              "file_links", "report_columns")\n',
        ),
        (
            '                "blocks": None, "index_of": None, "file_links": None,\n',
            '                "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n',
        ),
        (
            '\n'
            '    def form_of(self, table):\n',
            '\n'
            '    def final_columns(self, table):\n'
            '        """The columns of a table that the final report prints."""\n'
            '        return self.form_of(table)["report_columns"] or [c["column"] for c in self.columns[table] if c["final"]]\n'
            '\n'
            '    def form_of(self, table):\n',
        ),
        (
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "file_links": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
        ),
        (
            '            form["index_of"] = listed\n'
            '        if "file_links" in of:\n',
            '            form["index_of"] = listed\n'
            '        if "report_columns" in of:\n'
            '            names = column_names(of["report_columns"], f"{where}, report_columns")\n'
            '            unknown = [n for n in names if n not in {c["column"] for c in self.columns.get(table, [])}]\n'
            '            if form["shape"] != "grid" or unknown:\n'
            '                raise ConfigError(f"{where}: report_columns stands on a plain table and names columns of "\n'
            '                                  f"report_columns.tsv" + (f"; not there: {\', \'.join(unknown)}" if unknown else ""))\n'
            '            form["report_columns"] = names\n'
            '        if "file_links" in of:\n',
        ),
    ],
    'bin/report_builder/table_view.py': [
        (
            '    return rows\n',
            '    return rows\n'
            '\n'
            '\n'
            '# Where a line of a printed cell may break (breakable of report_engine.js).\n'
            'PIECE = 10\n'
            'WHOLE_WORD = re.compile(r"[A-Za-z]{1,18}")\n'
            'BASES = re.compile(r"[ACGTN]+")\n'
            'MARKS = r":;,_./|)>=\\]\\-"\n'
            'INSIDE = rf"(?:,(?=\\d)|[^{MARKS}])"\n'
            '\n'
            '\n'
            'def stays_whole(word) -> bool:\n'
            '    return len(word) <= PIECE or bool(WHOLE_WORD.fullmatch(word) and not BASES.fullmatch(word))\n'
            '\n'
            '\n'
            'def breakable(text) -> list:\n'
            '    """A text in the pieces between which a line may break. A word of the\n'
            '    language stays whole. Any other run of letters, digits and marks that is\n'
            '    longer than PIECE may break after each mark inside it (not after the comma\n'
            '    of a number), and every PIECE letters where it holds none, so that no cell of a printed table asks for\n'
            '    more room than a word. The pieces joined are the text."""\n'
            '    out = []\n'
            '    for word in re.findall(r"\\s+|\\S+", str(text)):\n'
            '        if word[0].isspace() or stays_whole(word) \\\n'
            '                or stays_whole(re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", word)):\n'
            '            out.append(word)\n'
            '            continue\n'
            '        for piece in re.findall(rf"{INSIDE}*(?:(?!,\\d)[{MARKS}])+|{INSIDE}+", word):\n'
            '            if stays_whole(re.sub(r"[^A-Za-z0-9]+$", "", piece)):\n'
            '                out.append(piece)\n'
            '            else:\n'
            '                out += [piece[i:i + PIECE] for i in range(0, len(piece), PIECE)]\n'
            '    return out\n',
        ),
    ],
    'bin/report_builder/templates/final_report.html.j2': [
        (
            '{%- if part.kind == "strong" %}<strong>{{ part.text }}</strong> {% elif part.kind == "muted" %}<span class="muted">{{ part.text }}</span> {% elif part.kind == "small" %}<span class="small">{{ part.text }}</span>{% elif part.kind == "code" %}<code>{{ part.text }}</code>{% elif part.kind == "badge" %}<span class="badge {{ part.look }}">{{ part.text }}</span> {% elif part.kind == "flag" %}<span class="flag">{{ part.text }}</span>{% elif part.kind == "link" %}<a href="{{ part.href }}">{{ part.text }}</a>{% else %}{{ part.text }} {% endif %}\n'
            '{%- endfor -%}\n'
            '{%- endmacro %}\n',
            '{%- if part.kind == "strong" %}<strong>{{ part.text | broken }}</strong> {% elif part.kind == "muted" %}<span class="muted">{{ part.text | broken }}</span> {% elif part.kind == "small" %}<span class="small">{{ part.text | broken }}</span>{% elif part.kind == "code" %}<code>{{ part.text | broken }}</code>{% elif part.kind == "badge" %}<span class="badge {{ part.look }}">{{ part.text | broken }}</span> {% elif part.kind == "flag" %}<span class="flag">{{ part.text | broken }}</span>{% elif part.kind == "link" %}<a href="{{ part.href }}">{{ part.text | broken }}</a>{% else %}{{ part.text | broken }} {% endif %}\n'
            '{%- endfor -%}\n'
            '{%- endmacro %}\n'
            '{#- Items, one per line: the label, the value, a second value after it. -#}\n'
            '{%- macro items(list, attribute) %}\n'
            '<dl class="items">\n'
            '{%- for item in list %}\n'
            '  <dt title="{{ item.about }}">{{ item.label }}</dt><dd {{ attribute }}="{{ item.id }}">{{ item.text | broken }}{% if item.under %} <span class="muted">({{ item.under }})</span>{% endif %}</dd>\n'
            '{%- endfor %}\n'
            '</dl>\n'
            '{%- endmacro %}\n',
        ),
        (
            '  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; color: #212529; margin: 2rem; font-size: 14px; }\n',
            '  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; color: #212529; margin: 1.5rem auto; max-width: 190mm; font-size: 10pt; }\n',
        ),
        (
            '  table { border-collapse: collapse; margin-bottom: 1rem; }\n'
            '  th, td { border: 1px solid #ced4da; padding: 0.25rem 0.5rem; text-align: left; vertical-align: top; }\n',
            '  /* The page is as wide as a printed A4 page less its margins. */\n'
            '  table { border-collapse: collapse; margin-bottom: 1rem; font-size: 8pt; max-width: 100%; }\n'
            '  th, td { border: 1px solid #ced4da; padding: 0.12rem 0.2rem; text-align: left; vertical-align: top; overflow-wrap: break-word; }\n',
        ),
        (
            '  @media print { body { margin: 0.5cm; } h2 { break-after: avoid; } tr { break-inside: avoid; } }\n',
            '  .heading { font-size: 1.1rem; font-weight: 600; margin: 1.1rem 0 0.35rem; border-bottom: 1px solid #adb5bd; break-after: avoid; }\n'
            '  dl.items { display: grid; grid-template-columns: minmax(0, 14rem) minmax(0, 1fr); gap: 0.1rem 0.8rem; font-size: 9pt; margin: 0 0 0.5rem; }\n'
            '  dl.items dt { color: #495057; }\n'
            '  dl.items dd { margin: 0; min-width: 0; overflow-wrap: break-word; }\n'
            '  p.cards { font-size: 9pt; margin: 0 0 0.3rem; display: flex; flex-wrap: wrap; gap: 0.1rem 1.2rem; }\n'
            '  @page { size: A4; margin: 10mm; }\n'
            '  @media print { body { margin: 0; max-width: none; } h2 { break-after: avoid; } tr { break-inside: avoid; } }\n',
        ),
        (
            '{%- endif %}\n'
            '{%- for choice in choices %}\n'
            '<p class="view" data-choice="{{ choice.table }}">{{ choice.chosen }}: <strong>{{ choice.key }}</strong> ({{ choice.by }}){% if choice.rerun %}. {{ choice.rerun }}{% endif %}</p>\n'
            '{%- endfor %}\n',
            '{%- endif %}\n'
            '{%- if final and final.sample %}\n'
            '<div class="part" data-part="sample"><div class="heading" role="heading" aria-level="2">{{ labels.final_sample }}</div>\n'
            '{{- items(final.sample, "data-item") }}\n'
            '</div>\n'
            '{%- endif %}\n'
            '{%- for choice in choices %}\n'
            '<p class="view" data-choice="{{ choice.table }}">{{ choice.chosen }}: <strong>{{ choice.key }}</strong> ({{ choice.by }}){% if choice.rerun %}. {{ choice.rerun }}{% endif %}</p>\n'
            '<div class="part" data-choice-of="{{ choice.table }}">\n'
            '{%- if choice.cards %}\n'
            '<p class="cards">{% for card in choice.cards %}<span data-card="{{ card.name }}">{{ card.label }} <strong>{{ card.text }}</strong></span> {% endfor %}</p>\n'
            '{%- endif %}\n'
            '<dl class="items">\n'
            '{%- for line in choice.lines %}\n'
            '  <dt>{{ line.label }}</dt><dd data-line="{{ line.name }}">{{ line.text | broken }}</dd>\n'
            '{%- endfor %}\n'
            '</dl>\n'
            '{%- if choice.data %}\n'
            '<figure class="picture chosen"><img src="{{ choice.data }}" alt="{{ choice.picture_said }}"><figcaption>{{ choice.picture_said }}</figcaption></figure>\n'
            '{%- endif %}\n'
            '</div>\n'
            '{%- endfor %}\n',
        ),
        (
            '{%- endif %}\n'
            '{%- for section in sections %}\n',
            '{%- endif %}\n'
            '{%- set at = namespace(tab=none) %}\n'
            '{%- for section in sections %}\n'
            '{%- if section.tab != at.tab %}\n'
            '{%- set at.tab = section.tab %}\n'
            '<div class="heading tab" role="heading" aria-level="2" data-tab-of="{{ section.tab }}">{{ tab_labels[section.tab] }}</div>\n'
            '{%- endif %}\n',
        ),
        (
            '  <thead><tr>{% for heading in form.headings %}<th scope="col">{{ heading }}</th>{% endfor %}</tr></thead>\n',
            '  <thead><tr>{% for heading in form.headings %}<th scope="col">{{ heading | broken }}</th>{% endfor %}</tr></thead>\n',
        ),
        (
            '  <thead><tr>{% for heading in piece.headings %}<th scope="col">{{ heading }}</th>{% endfor %}</tr></thead>\n',
            '  <thead><tr>{% for heading in piece.headings %}<th scope="col">{{ heading | broken }}</th>{% endfor %}</tr></thead>\n',
        ),
        (
            '  <thead><tr>{% for column in section.columns %}<th scope="col" title="{{ column.name }}">{{ column.label }}</th>{% endfor %}</tr></thead>\n',
            '  <thead><tr>{% for column in section.columns %}<th scope="col" title="{{ column.name }}">{{ column.label | broken }}</th>{% endfor %}</tr></thead>\n',
        ),
        (
            '    <tr data-key="{{ row.key }}">{% for cell in row.cells %}<td>{{ cell }}</td>{% endfor %}</tr>\n',
            '    <tr data-key="{{ row.key }}">{% for cell in row.cells %}<td>{{ cell | broken }}</td>{% endfor %}</tr>\n',
        ),
        (
            '{%- endfor %}\n'
            '</body>\n',
            '{%- endfor %}\n'
            '{%- if filters %}\n'
            '<div class="part" data-part="filters"><div class="heading" role="heading" aria-level="2">{{ labels.final_filters }}</div>\n'
            '<p class="view">{{ labels.final_filters_about }}</p>\n'
            '<dl class="items">\n'
            '{%- for f in filters %}\n'
            '  <dt>{{ f.title }}</dt><dd data-filters-of="{{ f.table }}">{{ (f.view | join(" · ") if f.view else no_filter[f.table]) | broken }} <span class="muted">({{ labels.final_counts | replace("{included}", f.included) | replace("{excluded}", f.excluded) }})</span></dd>\n'
            '{%- endfor %}\n'
            '</dl>\n'
            '</div>\n'
            '{%- endif %}\n'
            '{%- if final and final.versions %}\n'
            '<div class="part" data-part="versions"><div class="heading" role="heading" aria-level="2">{{ labels.final_versions }}</div>\n'
            '{{- items(final.versions, "data-item") }}\n'
            '</div>\n'
            '{%- endif %}\n'
            '</body>\n',
        ),
    ],
    'tests/test_report_browser_tabs.py': [
        (
            '\n'
            'Every table of every tab\n',
            '\n'
            'Before anything is ticked\n'
            '-------------------------\n'
            '  0. the final report of the page as it     no row of any table; the sample, the\n'
            '     opens                                  chosen row, the values in force and\n'
            '                                            the versions stand there\n'
            'Every table of every tab\n',
        ),
        (
            'SAFE = "!~*\'()"          # what encodeURIComponent of the page leaves as it is\n'
            'MANY = 500               # more rows than this: the page asks before it includes them\n',
            'SAFE = "!~*\'()"          # what encodeURIComponent of the page leaves as it is\n'
            'A4 = 190 / 25.4 * 96      # the width of a printed A4 page less 10 mm on each side, in px\n'
            'MANY = 500               # more rows than this: the page asks before it includes them\n',
        ),
        (
            "           not_chosen: Array.from(body.querySelectorAll('#final-not-chosen li')).map(li => li.textContent),\n"
            "           none: !!body.querySelector('.final-none') };\n",
            "           not_chosen: Array.from(body.querySelectorAll('#final-not-chosen li')).map(li => li.textContent),\n"
            "           chosen: Array.from(body.querySelectorAll('.final-chosen')).map(d => [d.getAttribute('data-choice-of'),\n"
            "             Array.from(d.querySelectorAll('[data-card]')).map(c => [c.getAttribute('data-card'), c.querySelector('strong').textContent]),\n"
            "             Array.from(d.querySelectorAll('dd[data-line]')).map(l => [l.getAttribute('data-line'), l.textContent]),\n"
            "             d.querySelector('img') && d.querySelector('img').naturalWidth ? d.querySelector('img').getAttribute('src') : null]),\n"
            "           filters: Array.from(body.querySelectorAll('dd[data-filters-of]')).map(d => [d.getAttribute('data-filters-of'), d.textContent]),\n"
            "           always: Array.from(body.querySelectorAll('dd[data-item]')).map(d => [d.getAttribute('data-item'), d.textContent]),\n"
            "           widest: Array.from(body.querySelectorAll('table, figure img, dl')).map(t =>\n"
            "             [t.getAttribute('data-table') || t.className || t.tagName, t.getBoundingClientRect().width]),\n"
            "           none: !!body.querySelector('.final-none') };\n",
        ),
        (
            '        opened()\n'
            '\n',
            '        opened()\n'
            '\n'
            '        # ---- 0: nothing is in the final report before the reader includes it ------\n'
            '        seen["untouched"] = final()\n'
            '\n',
        ),
        (
            '                  got["choices"] == lines, f"{got[\'choices\']} for {lines}")\n'
            '            pictures = [[s["table"], r["key"], "/".join(quote(p, safe=SAFE) for p in r["picture"].split("/"))]\n'
            '                        for s in model["sections"] for r in s["rows"] if r.get("picture")]\n',
            '                  got["choices"] == lines, f"{got[\'choices\']} for {lines}")\n'
            '            # the picture of the chosen row stands with its lines, once\n'
            '            chosen_of = {one["table"]: one["key"] for one in model["choices"]}\n'
            '            check(f"{label}: the chosen row with its cards, its lines and its picture",\n'
            '                  got["chosen"] == [[one["table"], [[c["name"], c["text"]] for c in one["cards"]],\n'
            '                                     [[c["name"], c["text"]] for c in one["lines"]],\n'
            '                                     "/".join(quote(p, safe=SAFE) for p in one["picture"].split("/"))]\n'
            '                                    for one in model["choices"]], str(got["chosen"])[:400])\n'
            '            check(f"{label}: the values in force of every filter, whether or not a row is included",\n'
            '                  got["filters"] == [[f["table"], " · ".join(f["view"]) + f" ({f[\'included\']} included, "\n'
            '                                      f"{f[\'excluded\']} excluded)"] for f in model["filters"]]\n'
            '                  and len(got["filters"]) >= 5, f"{got[\'filters\']} for {model[\'filters\']}"[:700])\n'
            '            check(f"{label}: the sample and the versions, as the report holds them",\n'
            '                  got["always"] == [[i["id"], i["text"] + (f" ({i[\'under\']})" if i["under"] else "")]\n'
            '                                    for part in ("sample", "versions") for i in manifest["final"][part]],\n'
            '                  str(got["always"])[:400])\n'
            '            check(f"{label}: no section is wider than a printed A4 page",\n'
            '                  got["widest"] and max(w for _t, w in got["widest"]) <= A4 + 0.5, str(got["widest"])[:500])\n'
            '            pictures = [[s["table"], r["key"], "/".join(quote(p, safe=SAFE) for p in r["picture"].split("/"))]\n'
            '                        for s in model["sections"] for r in s["rows"] if r.get("picture")\n'
            '                        and r["key"] != chosen_of.get(s["table"])]\n',
        ),
        (
            '                               "--out", str(tmp / "final.html"), "--strict"], capture_output=True, text=True)\n'
            '        check("17 the command line makes the final report from the saved file, every row found",\n',
            '                               "--out", str(tmp / "final.html"), "--strict"], capture_output=True, text=True)\n'
            '        fresh = seen["untouched"]\n'
            '        check("0 nothing is in the final report before the reader includes it",\n'
            '              fresh["none"] and fresh["sections"] == [] and fresh["rows"] == [] and fresh["pictures"] == []\n'
            '              and len(fresh["chosen"]) == len(plan["choices"]) and fresh["always"], str(fresh)[:300])\n'
            '        check("17 the command line makes the final report from the saved file, every row found",\n',
        ),
        (
            '                  and len(re.findall(r\'<tr data-key="\', page)) == total, str(len(re.findall(r\'<tr data-key="\', page))))\n'
            '            inside = re.findall(r\'<figure class="picture" data-table="([^"]+)" data-key="([^"]+)">\\s*\'\n',
            '                  and len(re.findall(r\'<tr data-key="\', page)) == total, str(len(re.findall(r\'<tr data-key="\', page))))\n'
            '            check("17 and the values in force of every filter, the sample and the versions",\n'
            '                  [[t, html.unescape(re.sub(r"<[^>]+>", "", d)).strip()] for t, d in\n'
            '                   re.findall(r\'<dd data-filters-of="([^"]+)">(.*?)</dd>\', page, flags=re.S)] == everything["final"]["filters"]\n'
            '                  and [[t, html.unescape(re.sub(r"<[^>]+>", "", d)).strip()] for t, d in\n'
            '                       re.findall(r\'<dd data-item="([^"]+)">(.*?)</dd>\', page, flags=re.S)] == everything["final"]["always"])\n'
            '            inside = re.findall(r\'<figure class="picture" data-table="([^"]+)" data-key="([^"]+)">\\s*\'\n',
        ),
    ],
    'tests/test_report_builder.py': [
        (
            '                                  "changed": [], "not_chosen": []})\n',
            '                                  "changed": [], "not_chosen": [], "filters": []})\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '                 "not a table read from files"),\n'
            '                ("an empty cell",\n',
            '                 "not a table read from files"),\n'
            '                ("a printed column that the table does not list",\n'
            '                 ("report_forms.tsv", "gene_regions\\treport_columns\\tregion|", "gene_regions\\treport_columns\\tno_such_column|"),\n'
            '                 "no_such_column"),\n'
            '                ("an index of a table without pages",\n'
            '                 ("report_forms.tsv", "\\tindex_of\\tjunctions as ", "\\tindex_of\\tgene_regions as "), "index_of"),\n'
            '                ("a picture of a tab whose kind is no picture",\n'
            '                 ("report_tab_pictures.tsv", "\\tread_length_picture\\t", "\\tread_length_quality\\t"), "picture"),\n'
            '                ("an empty cell",\n',
        ),
    ],
    'tests/test_report_engine.py': [
        (
            'out.counter = E.counterText(6, 73, 2);\n'
            'const spec = jobs.spec, start = E.startingState(spec);\n',
            'out.counter = E.counterText(6, 73, 2);\n'
            'out.breaks = jobs.breaks.map(E.breakable);\n'
            'const spec = jobs.spec, start = E.startingState(spec);\n',
        ),
        (
            '        jobs = {"words": WORDS, "numbers": numbers, "natural": natural, "numeric": numeric,\n',
            '        # where a line of a printed cell may break, with answers written out\n'
            '        breaks = {"ctgB:40,060": ["ctgB:", "40,060"], "short": ["short"], "": [], "(hypothesis)": ["(hypothesis)"],\n'
            '                  "REF_00013.1:p.(Arg21Met)": ["REF_", "00013.", "1:", "p.", "(Arg21Met)"],\n'
            '                  "ACGTACGTACGT": ["ACGTACGTAC", "GT"], "two words": ["two", " ", "words"],\n'
            '                  "ab,cd,ef,gh,ij": ["ab,", "cd,", "ef,", "gh,", "ij"]}\n'
            '        random_breaks = ["".join(rng.choice("ab1,.;:_-/()[]>= \\tACGT") for _ in range(rng.randint(1, 60)))\n'
            '                         for _ in range(2000)]\n'
            '        jobs = {"words": WORDS, "breaks": list(breaks) + random_breaks, "numbers": numbers, "natural": natural, "numeric": numeric,\n',
        ),
        (
            '        out = json.loads(done.stdout)\n'
            '\n',
            '        out = json.loads(done.stdout)\n'
            '\n'
            '        # ---- 18 -------------------------------------------------------------\n'
            '        check("18 where a line of a printed cell may break", out["breaks"][:len(breaks)] == list(breaks.values()),\n'
            '              str(out["breaks"][:len(breaks)]))\n'
            '        check("18 the twin breaks the same, and the pieces joined are the text",\n'
            '              out["breaks"] == [table_view.breakable(t) for t in list(breaks) + random_breaks]\n'
            '              and ["".join(p) for p in out["breaks"]] == list(breaks) + random_breaks)\n'
            '\n',
        ),
    ],
    'tests/test_report_follow_columns.py': [
        (
            '            of, start, names = entry["following"]["table"], facts[tid]["start"], facts[tid]["names"]\n'
            '            other = next(k for k in facts[tid]["keys"] if k != start\n'
            '                         and cells_at(report, tid, k) != cells_at(report, tid, start))\n'
            '            followed = [n for n in entry["final_columns"] if n in names]\n',
            '            of, start, names = entry["following"]["table"], facts[tid]["start"], facts[tid]["names"]\n'
            '            followed = [n for n in entry["final_columns"] if n in names]\n'
            '            # a row whose printed columns read differently\n'
            '            other, column = next((k, n) for k in facts[tid]["keys"] if k != start for n in followed\n'
            '                                 if cells_at(report, tid, k)[n] != cells_at(report, tid, start)[n])\n',
        ),
        (
            '                       if cells_at(report, tid, other)[followed[0]][r] != plain[followed[0]][r])\n',
            '                       if cells_at(report, tid, other)[column][r] != plain[column][r])\n',
        ),
    ],
    'tests/test_report_forms.py': [
        (
            '                  \'data-form="events"\' in text and "ctgA:98-132" in text\n',
            '                  \'data-form="events"\' in text and "ctgA:98-132" in text.replace("<wbr>", "")\n',
        ),
    ],
    'tests/test_report_links.py': [
        (
            '              and "The drawing of the guess (2)" in text and "pictures/guesses" not in text)\n',
            '              and "The drawing of the guess</figcaption>" in text and "pictures/guesses" not in text)\n'
            '        check("17 the lines of the chosen row stand under it", "data-choice-of=" in text and "data-line=" in text)\n',
        ),
    ],
    'tests/test_report_overview.py': [
        (
            '                                             error, and nothing from outside\n'
            '\n',
            '                                             error, and nothing from outside\n'
            '\n'
            'What every final report states (assets/report_final.tsv)\n'
            '--------------------------------------------------------\n'
            '  14. the table of the repository            loads; a row that does not hold is\n'
            '                                             refused, with the reason\n'
            '\n',
        ),
        (
            '        check(f"2 {what} is refused", got is not None and said in got, got)\n'
            '    return cfg\n',
            '        check(f"2 {what} is refused", got is not None and said in got, got)\n'
            '\n'
            '    # what every final report states\n'
            '    final = overview.read_final(REPO / "assets", cfg)\n'
            '    check("14 the table of what every final report states loads, with its three parts",\n'
            '          final["sample"] and final["versions"] and len(final["filters"]) >= 5)\n'
            '    lines = [ln for ln in (REPO / "assets" / overview.FINAL_FILE).read_text().splitlines() if not ln.startswith("#")]\n'
            '    at = {name: n for n, name in enumerate(lines[0].split("\\t"))}\n'
            '    for what, item, column, value, said in (\n'
            '            ("a part that is not one", "sex", "part", "middle", "part is"),\n'
            '            ("a table of the filters that is not one", "filters", "value", "nothing", "no table"),\n'
            '            ("a value that is not read", "sex", "value", "the sex", "not read"),\n'
            '            ("a value of the chosen row", "sex", "value", "chosen cn_hypotheses.purity", "chosen row"),\n'
            '            ("two items at one place", "sex", "order", "2", "twice")):\n'
            '        cells = [ln.split("\\t") for ln in lines]\n'
            '        for row in cells:\n'
            '            if row[at["item"]] == item:\n'
            '                row[at[column]] = value\n'
            '        (assets / overview.FINAL_FILE).write_text("\\n".join("\\t".join(row) for row in cells) + "\\n")\n'
            '        try:\n'
            '            overview.read_final(assets, cfg)\n'
            '            got = None\n'
            '        except (overview.OverviewError, report_config.ConfigError) as exc:\n'
            '            got = str(exc)\n'
            '        check(f"14 {what} is refused", got is not None and said in got, got)\n'
            '    return cfg\n',
        ),
        (
            '              done.returncode != 0 and "overview" in done.stdout + done.stderr, done.stdout[-500:])\n'
            '        path.write_text(text)\n',
            '              done.returncode != 0 and "overview" in done.stdout + done.stderr, done.stdout[-500:])\n'
            '        held = json.loads(text.strip()[len(final_report.MANIFEST_CALL):-2])\n'
            '        held["final"]["versions"][0]["text"] = "another commit"\n'
            '        path.write_text(f"{final_report.MANIFEST_CALL}{json.dumps(held)});\\n")\n'
            '        done = checked(bent)\n'
            '        check("8 a version of the final report that the tables do not say fails",\n'
            '              done.returncode != 0 and "final report" in done.stdout + done.stderr, done.stdout[-500:])\n'
            '        path.write_text(text)\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                               'overview', 'tab_pictures'].collect { name ->\n",
            "                               'overview', 'tab_pictures', 'final'].collect { name ->\n",
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'final_report_complete_v1', '.finalreportcomplete.bak', EDITS))
