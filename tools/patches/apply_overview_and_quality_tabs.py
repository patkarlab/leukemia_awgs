#!/usr/bin/env python3
"""
The report of a case gets its Overview, Quality control, IGV and Files tabs,
and a run gets its page.

Pipeline: the versions table is collected before the report; PIPELINE_CHECKS
reads the output folder after it, SAMPLE_SHEET_ROW writes the row of the
sample sheet, RUN_INDEX writes the page of the run after the reports. The
quality files of a case and the records of the run are handed to the report.

Builder: the Overview from its asset table, the index of IGV pages, links to
the published files, pictures of a tab that belong to no row, cards on a
plain table; the check of a built report works each of them out again.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/css/report.css': [
        (
            '\n'
            '/* ---- the final report -------------------------------------------------- */\n',
            '\n'
            '/* ---- the Overview ------------------------------------------------------ */\n'
            '/* The case on one screen: blocks on twelve columns, every figure a link to\n'
            '   the tab that holds it. After the summary cards of the myeloma report. */\n'
            '.ov { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 0.5rem; font-size: 0.78rem; line-height: 1.35; }\n'
            '.ov-block { border: 1px solid var(--cr-line); border-radius: 0.4rem; padding: 0.35rem 0.7rem 0.4rem; background: #fff; min-width: 0; }\n'
            '.ov-block h3 { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.04em; color: #495057; font-weight: 700; margin: 0 0 0.3rem; }\n'
            '.ov a { color: inherit; text-decoration: none; }\n'
            '.ov a:hover { text-decoration: underline; color: #0a58ca; }\n'
            '.ov-cards { display: flex; flex-wrap: wrap; gap: 0.35rem 1.1rem; }\n'
            '.ov-card { min-width: 5rem; max-width: 100%; }\n'
            '.ov-label { font-size: 0.7rem; color: #6c757d; }\n'
            '.ov-card > .ov-value { font-size: 1.02rem; font-weight: 600; overflow-wrap: anywhere; }\n'
            '.ov-under, .ov-under .ov-value { font-size: 0.72rem; color: #6c757d; font-weight: 400; }\n'
            '.ov-lines { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 0.08rem 0.7rem; margin: 0; }\n'
            '.ov-lines dt { font-weight: 400; color: #6c757d; }\n'
            '.ov-lines dd { margin: 0; overflow-wrap: anywhere; }\n'
            '.ov-table { width: 100%; border-collapse: collapse; }\n'
            '.ov-table th { font-weight: 600; color: #6c757d; font-size: 0.7rem; }\n'
            '.ov-table th, .ov-table td { padding: 0.05rem 0.6rem 0.05rem 0; border-bottom: 1px solid #f1f3f5; vertical-align: top; text-align: left; overflow-wrap: break-word; }\n'
            '.ov-table .ov-n { font-variant-numeric: tabular-nums; }\n'
            '.ov-none { margin: 0; color: #6c757d; }\n'
            '.ov .ov-strong { color: #b02a37; font-weight: 700; }\n'
            '.ov .ov-warm { color: #997404; font-weight: 700; }\n'
            '.ov .ov-good { color: #146c43; font-weight: 600; }\n'
            '.ov .ov-cool { color: #0a58ca; font-weight: 600; }\n'
            '@media (max-width: 1100px) { .ov-block { grid-column: span 12 !important; } }\n'
            '\n'
            '/* ---- the final report -------------------------------------------------- */\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '    if (button) { button.textContent = "Final report (" + selection.count() + " included)"; }\n'
            '    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });\n',
            '    if (button) { button.textContent = "Final report (" + selection.count() + " included)"; }\n'
            '    drawOverview();\n'
            '    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });\n'
            '  }\n'
            '\n'
            "  /* What the Overview states of the reader's work: the rows included on each\n"
            '   * tab, and the cells of the row that is chosen in a table. */\n'
            '  function drawOverview() {\n'
            '    Array.prototype.forEach.call(document.querySelectorAll("[data-included-tab]"), function (cell) {\n'
            '      var tab = cell.getAttribute("data-included-tab"), n = 0;\n'
            '      manifest.tables.forEach(function (t) { if (t.tab === tab) { n += selection.count(t.id); } });\n'
            '      cell.textContent = String(n);\n'
            '    });\n'
            '    (manifest.overview || []).forEach(function (block) {\n'
            '      block.items.forEach(function (item) {\n'
            '        ["value", "under"].forEach(function (part) {\n'
            '          var value = item[part];\n'
            '          if (!value || !value.texts || !specs[value.table]) { return; }\n'
            '          var text = value.texts[chosenKey(value.table)];\n'
            '          Array.prototype.forEach.call(document.querySelectorAll(\'[data-block="\' + block.id + \'"] [data-item="\' + item.id +\n'
            '            \'"] [data-chosen-column="\' + value.column + \'"]\'), function (node) { node.textContent = text === undefined ? value.text : text; });\n'
            '        });\n'
            '      });\n'
            '    });\n',
        ),
        (
            '\n'
            '  Frame.prototype.cellNode = function (name, row) {\n'
            '    var text = this.table.column(name).cell(row), link = (this.spec.links || {})[name];\n'
            '    if (!link) {\n',
            '\n'
            '  /* A path of pages or files, each name of it written for an address. */\n'
            '  function pathOf(text) { return String(text).split("/").map(encodeURIComponent).join("/"); }\n'
            '\n'
            '  Frame.prototype.cellNode = function (name, row) {\n'
            '    var text = this.table.column(name).cell(row), link = (this.spec.links || {})[name];\n'
            '    if (this.form.file_links === name && manifest.published && !isWord(text) && !/\\/$/.test(text)) {\n'
            '      /* A file of the run, by the way from this report to the output folder. */\n'
            '      return el("td", { title: text }, [el("a", { href: manifest.published + pathOf(text), target: "_blank", rel: "noopener", text: text })]);\n'
            '    }\n'
            '    if (!link) {\n',
        ),
        (
            '      return el("td", {}, [el("a", { href: link.folder + "/" + encodeURIComponent(text) + at, target: "_blank", rel: "noopener",\n',
            '      return el("td", {}, [el("a", { href: link.folder + "/" + pathOf(text) + at, target: "_blank", rel: "noopener",\n',
        ),
        (
            '    });\n'
            '    var wanted = (window.location.hash.match(/tab=([a-z_]+)/) || [])[1];\n',
            '    });\n'
            '    Array.prototype.forEach.call(document.querySelectorAll("a[data-goto]"), function (link) {\n'
            '      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-goto")); window.scrollTo(0, 0); });\n'
            '    });\n'
            '    var wanted = (window.location.hash.match(/tab=([a-z_]+)/) || [])[1];\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'import igv_pages  # noqa: E402\n'
            'import report_config  # noqa: E402\n',
            'import igv_pages  # noqa: E402\n'
            'import overview  # noqa: E402\n'
            'import report_config  # noqa: E402\n',
        ),
        (
            '__version__ = "0.8.0"\n',
            '__version__ = "0.9.0"\n',
        ),
        (
            'NOT_RUN = "not run"\n'
            'NOT_STATED = "not stated"\n',
            'NOT_RUN = "not run"\n'
            '# The tab that states the case on one screen (assets/report_overview.tsv).\n'
            'OVERVIEW_TAB = "overview"\n'
            '# The class of a style of report_value_styles.tsv on the page.\n'
            'LOOKS = {"strong": "ov-strong", "warm": "ov-warm", "good": "ov-good", "cool": "ov-cool",\n'
            '         "plain": "", "text": ""}\n'
            'NOT_STATED = "not stated"\n',
        ),
        (
            'PICTURES = "pictures"\n'
            'BLOCKS = "_blocks"\n',
            'PICTURES = "pictures"\n'
            'TAB_PICTURES = "tab"\n'
            '# The columns of a table that lists the pages of other tables (rule index_of).\n'
            'INDEX_OF_COLUMNS = ("page", "page_of", "shows", "rows", "chromosome", "position", "file")\n'
            'INDEX_FOLDER = "igv"\n'
            'INDEX_NAMES = 4             # the rows of a page that are named one by one\n'
            'BLOCKS = "_blocks"\n',
        ),
        (
            '\n'
            'def figure(expression, tid, cfg, held, stated, words, where):\n',
            '\n'
            'def index_rows(tid, cfg, entries, held, wording):\n'
            '    """(names, {name: [cells]}) of a table that lists the pages of other\n'
            '    tables: one row per page the report holds, in the order of those\n'
            '    tables and then by file; the rows that open it, by the columns the\n'
            '    rule names; the place of the first of them. A page that no row opens\n'
            '    says so."""\n'
            '    out = {name: [] for name in INDEX_OF_COLUMNS}\n'
            '    for source, called, label_columns in cfg.form_of(tid)["index_of"]:\n'
            '        entry, table = entries.get(source) or {}, held.get(source)\n'
            '        if entry.get("status") != "built" or not entry.get("pages"):\n'
            '            continue\n'
            '        folder = entry["pages"]["folder"]\n'
            '        if not folder.startswith(INDEX_FOLDER + "/"):\n'
            '            raise BuildError(f"table {tid}: the pages of {source} are not under {INDEX_FOLDER}/")\n'
            '        absent = [c for c in label_columns if c not in table["names"]]\n'
            '        if absent:\n'
            '            raise BuildError(f"table {tid}: table {source} has no column {\', \'.join(absent)} "\n'
            '                             f"(index_of of report_forms.tsv)")\n'
            '        words = set(cfg.words) | {""}\n'
            '        labels = [table["column"](c) for c in label_columns]\n'
            '        opened = {}\n'
            '        for column, link in entry["links"].items():\n'
            '            cells = table["column"](column)\n'
            '            chromosome = table["column"](link["chromosome"]) if link["chromosome"] else None\n'
            '            places = [table["column"](p) for p in link["positions"]]\n'
            '            for r, page in enumerate(cells):\n'
            '                if page and page != wording["no_page"]:\n'
            '                    at = next((p[r] for p in places if table_view.to_number(p[r]) is not None), "")\n'
            '                    name = " ".join(dict.fromkeys(c[r] for c in labels if c[r] not in words))\n'
            '                    opened.setdefault(page, []).append(\n'
            '                        (r, name or "not named", chromosome[r] if chromosome else "", at))\n'
            '        for page in entry["pages"]["names"]:\n'
            '            rows = opened.get(page, [])\n'
            '            names = list(dict.fromkeys(name for _r, name, _c, _p in rows))\n'
            '            said = "; ".join(names[:INDEX_NAMES])\n'
            '            if len(names) > INDEX_NAMES:\n'
            '                said += f"; and {len(names) - INDEX_NAMES} more"\n'
            '            out["page"].append(f"{folder[len(INDEX_FOLDER) + 1:]}/{page}")\n'
            '            out["page_of"].append(called)\n'
            '            out["shows"].append(said or "no row of the table opens it")\n'
            '            out["rows"].append(str(len({r for r, _n, _c, _p in rows})))\n'
            '            out["chromosome"].append(rows[0][2] if rows and rows[0][2] else "not applicable")\n'
            '            out["position"].append(rows[0][3] if rows and rows[0][3] else "not applicable")\n'
            '            out["file"].append(page)\n'
            '    return list(INDEX_OF_COLUMNS), out\n'
            '\n'
            '\n'
            'def build_tab_pictures(cfg, inputs, out, wording, run_state=None):\n'
            '    """Copies the pictures of the tabs that belong to no row, and returns\n'
            '    their entries of the manifest."""\n'
            '    entries = []\n'
            '    for picture in cfg.tab_pictures:\n'
            '        entry = {name: picture[name] for name in ("id", "tab", "title", "order", "kind", "caption")}\n'
            '        given = inputs.get(picture["kind"], [])\n'
            '        if len(given) > 1:\n'
            '            raise BuildError(f"picture {picture[\'id\']}: {len(given)} files of kind {picture[\'kind\']}")\n'
            '        if not given:\n'
            '            entry.update(status="not run", reason=why_no_file([picture["kind"]], cfg, wording, run_state))\n'
            '        else:\n'
            '            target = out / PICTURES / TAB_PICTURES / f"{picture[\'id\']}{given[0].suffix}"\n'
            '            target.parent.mkdir(parents=True, exist_ok=True)\n'
            '            shutil.copyfile(given[0], target)\n'
            '            entry.update(status="built", file=target.relative_to(out).as_posix(),\n'
            '                         source={"file": given[0].name, "sha256": column_store.sha256_file(target)})\n'
            '        entries.append(entry)\n'
            '    return entries\n'
            '\n'
            '\n'
            'def report_values(manifest):\n'
            '    """What an item of the Overview may state of the report itself."""\n'
            '    return {"build": manifest["build"], "builder": manifest["builder"], "panel": manifest["panel"],\n'
            '            "igv.js": manifest["viewer"]["version"]}\n'
            '\n'
            '\n'
            'def figure(expression, tid, cfg, held, stated, words, where):\n',
        ),
        (
            '             "made_from": form["made_from"], "figures": figures}\n',
            '             "made_from": form["made_from"], "figures": figures,\n'
            '             "cards": [{"label": name, "value": fill(w, figures, f"{where}, card {name}")}\n'
            '                       for name, w in part("card")]}\n',
        ),
        (
            '                     follows=form["follows"], nothing=labels["no_filter"])\n',
            '                     follows=form["follows"], nothing=labels["no_filter"],\n'
            '                     file_links=form["file_links"])\n',
        ),
        (
            '        header=fill(part("header")[0][1], figures, f"{where}, header"),\n'
            '        cards=[{"label": name, "value": fill(w, figures, f"{where}, card {name}")}\n'
            '               for name, w in part("card")],\n'
            '        read=[[name, w] for name, w in part("read")],\n',
            '        header=fill(part("header")[0][1], figures, f"{where}, header"),\n'
            '        read=[[name, w] for name, w in part("read")],\n',
        ),
        (
            '        entry["made_from"] = form["made_from"]\n'
            '    else:\n',
            '        entry["made_from"] = form["made_from"]\n'
            '    elif form["index_of"]:\n'
            '        # A table that lists the pages of other tables: no source of its own.\n'
            '        names, cells = index_rows(tid, cfg, {t: e for t, (e, _h) in made.items()},\n'
            '                                  {t: h for t, (_e, h) in made.items()}, wording)\n'
            '        table = column_store.table_of(names, cells, len(cells[names[0]]))\n'
            '        sources, origin, added = [], [], list(names)\n'
            '        pages_folder, pages = INDEX_FOLDER, {name: () for name in cells["page"]}\n'
            '        entry["index_of"] = [source for source, _name, _columns in form["index_of"]]\n'
            '    else:\n',
        ),
        (
            '        widths={n: width(labels.get(n, n), table.column(n)) for n in table.names},\n',
            '        # A column of links is as wide as the word of its links, not as the\n'
            '        # names of the pages behind them.\n'
            '        widths={n: width(labels.get(n, n), [wording["no_page"], links[n]["text"]] if n in links\n'
            '                         else table.column(n)) for n in table.names},\n',
        ),
        (
            '    for turn in (0, 1, 2):\n',
            '    for turn in (0, 1, 2, 3):\n',
        ),
        (
            '            if (2 if form["made_from"] else 0 if form["choice"] else 1) == turn:\n',
            '            if (3 if form["index_of"] else 2 if form["made_from"]\n'
            '                    else 0 if form["choice"] else 1) == turn:\n',
        ),
        (
            '             for view in cfg.page_views]\n'
            '\n',
            '             for view in cfg.page_views]\n'
            '    pictures = build_tab_pictures(cfg, inputs, out, wording, run_state)\n'
            '    try:\n'
            '        blocks = overview.read(args.assets, cfg)\n'
            '    except overview.OverviewError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '    if blocks is not None:\n'
            '        cfg.files["overview"] = args.assets / overview.FILE\n'
            '\n',
        ),
        (
            '                              f"{shown[\'source\'][\'sha256\']}\\n".encode())\n'
            '    for table in tables:\n',
            '                              f"{shown[\'source\'][\'sha256\']}\\n".encode())\n'
            '    for picture in pictures:\n'
            '        if picture["status"] == "built":\n'
            '            digest.update(f"{picture[\'id\']}\\t{picture[\'source\'][\'sha256\']}\\n".encode())\n'
            '    published = (getattr(args, "published", None) or "").strip()\n'
            '    if published and not re.fullmatch(r"(\\.\\./)+([A-Za-z0-9_.-]+/)*", published):\n'
            '        raise BuildError(f"--published {published!r}: the way from the report\'s folder to the output "\n'
            '                         f"folder, ../ and names, ending in /")\n'
            '    digest.update(f"published {published}\\n".encode())\n'
            '    for table in tables:\n',
        ),
        (
            '                                     if x["tab"] == t["id"]], cfg, wording, run_state),\n'
            '             "tables": [x["id"] for x in tables if x["tab"] == t["id"]],\n',
            '                                     if x["tab"] == t["id"]], cfg, wording, run_state),\n'
            '             "pictures": [x["id"] for x in pictures if x["tab"] == t["id"]],\n'
            '             "tables": [x["id"] for x in tables if x["tab"] == t["id"]],\n',
        ),
        (
            '        "tables": tables, "figures": figures, "page_views": views}\n',
            '        "tables": tables, "figures": figures, "page_views": views,\n'
            '        "tab_pictures": pictures, "published": published}\n'
            '    try:\n'
            '        manifest["overview"] = overview.build(\n'
            '            blocks, cfg, held, entries, stated, report_values(manifest),\n'
            '            words) if blocks is not None else None\n'
            '    except overview.OverviewError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n',
        ),
        (
            '        [dict(x, is_figure=False, is_view=False) for x in tables if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=True, is_view=False) for x in figures if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=False, is_view=True) for x in views if x["tab"] == t["id"]],\n'
            '        key=lambda x: (x["order"], x["is_figure"], x["is_view"])) for t in tabs}\n',
            '        [dict(x, is_figure=False, is_view=False, is_picture=False) for x in tables if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=True, is_view=False, is_picture=False) for x in figures if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=False, is_view=True, is_picture=False) for x in views if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=False, is_view=False, is_picture=True) for x in pictures if x["tab"] == t["id"]],\n'
            '        key=lambda x: (x["order"], x["is_figure"], x["is_view"], x["is_picture"])) for t in tabs}\n',
        ),
        (
            '        titles={t["id"]: t["title"] for t in tables},\n'
            '        tabs=[dict(t, tables=items[t["id"]]) for t in tabs])\n',
            '        titles={t["id"]: t["title"] for t in tables},\n'
            '        overview=manifest["overview"], overview_tab=OVERVIEW_TAB, styles=LOOKS,\n'
            '        tab_labels={t["id"]: t["label"] for t in tabs},\n'
            '        tabs=[dict(t, tables=items[t["id"]]) for t in tabs])\n',
        ),
        (
            '                         "why; may be given several times")\n'
            '    ap.add_argument("--rule-file", action="append", default=[], metavar="NAME=PATH",\n',
            '                         "why; may be given several times")\n'
            '    ap.add_argument("--published", default="", metavar="../../",\n'
            '                    help="the way from the folder of the report to the output folder of the "\n'
            '                         "run: with it the list of files links each file")\n'
            '    ap.add_argument("--rule-file", action="append", default=[], metavar="NAME=PATH",\n',
        ),
        (
            '            report_config.ConfigError, table_view.ViewError) as exc:\n',
            '            report_config.ConfigError, table_view.ViewError, overview.OverviewError) as exc:\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            'import igv_pages  # noqa: E402\n'
            'import report_config  # noqa: E402\n',
            'import igv_pages  # noqa: E402\n'
            'import overview  # noqa: E402\n'
            'import report_config  # noqa: E402\n',
        ),
        (
            '                              f"exactly once (column {holds[0]})")\n'
            '\n',
            '                              f"exactly once (column {holds[0]})")\n'
            '\n'
            '\n'
            'def check_index(report, tid, cfg, entry, store, entries, held, wording, problems):\n'
            '    """A table that lists the pages of other tables: worked out again it is\n'
            '    the same, and every page it names lies in the report."""\n'
            '    try:\n'
            '        names, cells = build_report.index_rows(tid, cfg, entries, held, wording)\n'
            '    except (build_report.BuildError, KeyError) as exc:\n'
            '        problems.add(tid, f"it cannot be worked out again: {exc}")\n'
            '        return\n'
            '    if names != entry["columns"] or any(store.get(n) != cells[n] for n in names):\n'
            '        problems.add(tid, "its rows are not the pages the tables of the report open")\n'
            '    for page in store.get("page", []):\n'
            '        if not (Path(report) / build_report.INDEX_FOLDER / page).is_file():\n'
            '            problems.add(tid, f"the page {page} is not in the report")\n'
            '\n'
            '\n'
            'def check_overview(manifest, cfg, assets, held, words, problems):\n'
            '    """The Overview: worked out again from the tables as the page holds\n'
            '    them it is the same."""\n'
            '    try:\n'
            '        blocks = overview.read(Path(assets), cfg)\n'
            '        want = None if blocks is None else json.loads(json.dumps(overview.build(\n'
            '            blocks, cfg, held, {t["id"]: t for t in manifest.get("tables", [])},\n'
            '            manifest.get("stated") or {}, build_report.report_values(manifest), words)))\n'
            '    except (overview.OverviewError, KeyError) as exc:\n'
            '        problems.add("overview", f"it cannot be worked out again: {exc}")\n'
            '        return\n'
            '    if manifest.get("overview") != want:\n'
            '        problems.add("overview", "it does not state what the tables of the report hold")\n'
            '\n'
            '\n'
            'def check_tab_pictures(report, manifest, cfg, inputs, problems):\n'
            '    """The pictures of the tabs that belong to no row are the files given."""\n'
            '    entries = manifest.get("tab_pictures") or []\n'
            '    if [p["id"] for p in entries] != [p["id"] for p in cfg.tab_pictures]:\n'
            '        problems.add("tab pictures", "they are not those of the asset table")\n'
            '        return\n'
            '    for entry, wanted in zip(entries, cfg.tab_pictures):\n'
            '        given = inputs.get(wanted["kind"], [])\n'
            '        if (entry.get("status") == "built") != bool(given) or (not given and not entry.get("reason")):\n'
            '            problems.add(f"picture {wanted[\'id\']}", f"{len(given)} file(s) were given and it is "\n'
            '                                                    f"{entry.get(\'status\')!r}")\n'
            '            continue\n'
            '        if given:\n'
            '            path = Path(report) / (entry.get("file") or "")\n'
            '            if not path.is_file() or column_store.sha256_file(path) != column_store.sha256_file(given[0]):\n'
            '                problems.add(f"picture {wanted[\'id\']}", "it is not the file given")\n'
            '\n',
        ),
        (
            '    the files of the rows that can be chosen."""\n',
            '    the files of the rows that can be chosen, and the tables as the page\n'
            '    holds them."""\n',
        ),
        (
            '            check_made(tid, cfg, entry, store, held, words, wording, problems)\n'
            '            files, offset = [], rows\n',
            '            check_made(tid, cfg, entry, store, held, words, wording, problems)\n'
            '            files, offset = [], rows\n'
            '        if form["index_of"]:\n'
            '            check_index(report, tid, cfg, entry, store, entries, held, wording, problems)\n'
            '            files, offset = [], rows\n',
        ),
        (
            '    return followed\n',
            '    return followed, held\n',
        ),
        (
            '            wanted.append(("the line it is folded under", str(escape(form.get("line", "")))))\n'
            '        if form.get("shape") == "events":\n'
            '            wanted.append(("its header line", str(escape(form.get("header", "")))))\n'
            '            wanted += [(f"the card {card[\'label\']}",\n'
            '                        f\'<div class="cr-card-label">{escape(card["label"])}</div>\'\n'
            '                        f\'<div class="cr-card-value">{escape(card["value"])}</div>\')\n'
            '                       for card in form.get("cards", [])]\n'
            '            wanted += [(f"the key {name}", f"<summary>{escape(form[\'titles\'][name])}</summary>")\n',
            '            wanted.append(("the line it is folded under", str(escape(form.get("line", "")))))\n'
            '        wanted += [(f"the card {card[\'label\']}",\n'
            '                    f\'<div class="cr-card-label">{escape(card["label"])}</div>\'\n'
            '                    f\'<div class="cr-card-value">{escape(card["value"])}</div>\')\n'
            '                   for card in form.get("cards") or []]\n'
            '        if form.get("shape") == "events":\n'
            '            wanted.append(("its header line", str(escape(form.get("header", "")))))\n'
            '            wanted += [(f"the key {name}", f"<summary>{escape(form[\'titles\'][name])}</summary>")\n',
        ),
        (
            '    manifest["columns_followed"] = check_tables(\n'
            '        report, manifest, cfg, inputs, cfg.words, wording, problems, rule_files)\n'
            '    recorded = {name: read.get("sha256") for name, read\n',
            '    manifest["columns_followed"], held = check_tables(\n'
            '        report, manifest, cfg, inputs, cfg.words, wording, problems, rule_files)\n'
            '    check_overview(manifest, cfg, assets, held, cfg.words, problems)\n'
            '    check_tab_pictures(report, manifest, cfg, inputs, problems)\n'
            '    recorded = {name: read.get("sha256") for name, read\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '  assets/report_page_views.tsv     the pages of each view\n'
            '\n',
            '  assets/report_page_views.tsv     the pages of each view\n'
            '\n'
            'and, where a tab shows pictures that belong to no row of a table:\n'
            '\n'
            '  assets/report_tab_pictures.tsv   the pictures of each tab\n'
            '\n',
        ),
        (
            '                builder (--rule-file)\n'
            '\n',
            '                builder (--rule-file)\n'
            '\n'
            '  index_of      `TABLE as NAME label COLUMN|COLUMN; TABLE as NAME label COLUMN`:\n'
            '                the table has no rows of its own source: it lists every page\n'
            '                of those tables that the report holds, one row per page, with\n'
            '                the name the rule gives the table and the rows that open it. Its kinds are the kinds of their pages. Its columns\n'
            '                are INDEX_OF_COLUMNS of build_report.py\n'
            '  file_links    COLUMN: the cell is a path under the output folder of the\n'
            '                run; the page draws it as a link where the builder was told\n'
            '                the way there (--published)\n'
            '\n',
        ),
        (
            '              "pictures", "blocks", "copy_state", "copy_state_files")\n',
            '              "pictures", "blocks", "copy_state", "copy_state_files", "index_of",\n'
            '              "file_links")\n',
        ),
        (
            'FORM_COLUMNS = ["table", "rule", "value", "about"]\n'
            'EVENT_COLUMN_COLUMNS = ["table", "column", "how", "about"]\n',
            'FORM_COLUMNS = ["table", "rule", "value", "about"]\n'
            'TAB_PICTURE_COLUMNS = ["picture", "tab", "order", "title", "kind", "caption"]\n'
            'INDEX_OF = re.compile(r"^([a-z][a-z0-9_]*) as (.+?) label ([A-Za-z0-9_|]+)$")\n'
            'EVENT_COLUMN_COLUMNS = ["table", "column", "how", "about"]\n',
        ),
        (
            '        self.read_page_views(names, ids + [f["id"] for f in self.figures])\n'
            '\n',
            '        self.read_page_views(names, ids + [f["id"] for f in self.figures])\n'
            '        self.tab_pictures = []\n'
            '        self.read_tab_pictures(names)\n'
            '\n',
        ),
        (
            '                "blocks": None,\n',
            '                "blocks": None, "index_of": None, "file_links": None,\n',
        ),
        (
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "file_links": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
        ),
        (
            '            form["blocks"] = {"kind": kind}\n'
            '        if "copy_state_files" in of:\n',
            '            form["blocks"] = {"kind": kind}\n'
            '        if "index_of" in of:\n'
            '            listed = []\n'
            '            for item in of["index_of"].split(";"):\n'
            '                found = INDEX_OF.match(item.strip())\n'
            '                source = by_id.get(found.group(1)) if found else None\n'
            '                if not source or not source["pages"] or source["id"] == table \\\n'
            '                        or any(source["id"] == t for t, _n, _c in listed):\n'
            '                    raise ConfigError(f"{where}: index_of is TABLE as NAME label COLUMN|COLUMN; ..., "\n'
            '                                      f"each a table with pages, once")\n'
            '                listed.append((source["id"], found.group(2).strip(),\n'
            '                               column_names(found.group(3), f"{where}, index_of")))\n'
            '            kinds = [k for t, _n, _c in listed for k in page_kinds(by_id[t]["pages"])]\n'
            '            if made or form["shape"] != "grid" or by_id[table]["kinds"] != kinds \\\n'
            '                    or by_id[table]["pages"]:\n'
            '                raise ConfigError(f"{where}: index_of stands on a grid without pages of its own "\n'
            '                                  f"whose kinds are those of the pages it lists ({\'|\'.join(kinds)})")\n'
            '            form["index_of"] = listed\n'
            '        if "file_links" in of:\n'
            '            if made or form["shape"] != "grid":\n'
            '                raise ConfigError(f"{where}: file_links stands on a grid read from files")\n'
            '            form["file_links"] = column_name(of["file_links"], f"{where}, file_links")\n'
            '        if "copy_state_files" in of:\n',
        ),
        (
            '\n'
            '    def check_events(self, table, form, spec, where):\n',
            '\n'
            '    def read_tab_pictures(self, tabs):\n'
            '        """self.tab_pictures: the pictures of the tabs that belong to no row\n'
            '        of a table, from report_tab_pictures.tsv where the folder holds\n'
            '        it."""\n'
            '        path = self.assets / "report_tab_pictures.tsv"\n'
            '        if not path.is_file():\n'
            '            return\n'
            '        self.files["tab_pictures"] = path\n'
            '        for r in read_asset(path, TAB_PICTURE_COLUMNS):\n'
            '            where = f"report_tab_pictures.tsv, {r[\'picture\']}"\n'
            '            if not NAME.match(r["picture"]) or any(p["id"] == r["picture"] for p in self.tab_pictures):\n'
            '                raise ConfigError(f"{where}: not a name, or listed twice")\n'
            '            if r["tab"] not in tabs or self.inputs.get(r["kind"], {}).get("use") != "picture" \\\n'
            '                    or "*" in self.inputs[r["kind"]]["path"]:\n'
            '                raise ConfigError(f"{where}: a tab, and a kind of report_inputs.tsv that is one "\n'
            '                                  f"picture of a case")\n'
            '            self.tab_pictures.append({\n'
            '                "id": r["picture"], "tab": r["tab"], "title": r["title"], "kind": r["kind"],\n'
            '                "order": whole(r["order"], f"{where}, order"), "caption": r["caption"]})\n'
            '        self.tab_pictures.sort(key=lambda p: (tabs.index(p["tab"]), p["order"]))\n'
            '\n'
            '    def check_events(self, table, form, spec, where):\n',
        ),
    ],
    'bin/report_builder/templates/index.html.j2': [
        (
            '   frame is given its page when its tab is first opened. #}\n',
            '   frame is given its page when its tab is first opened.\n'
            '\n'
            '   The Overview (assets/report_overview.tsv) stands at the head of its tab:\n'
            '   blocks of figures, each a link to the tab that holds it. What follows the\n'
            '   reader (the row chosen in a table, the rows included) carries the name of\n'
            '   that table, and report_page.js writes it anew when it changes.\n'
            '\n'
            '   A picture that belongs to no row of a table (assets/report_tab_pictures.tsv)\n'
            '   stands among the tables of its tab. #}\n'
            '{#- A value of the Overview: a link to the tab that holds it. -#}\n'
            '{%- macro stated(item, value, part) -%}\n'
            '<a class="ov-value {{ styles[item.style] if part == "value" else "" }}" href="#tab={{ item.tab }}" data-goto="{{ item.tab }}" title="{{ item.about }}"\n'
            '{%- if value.table is defined %} data-chosen-of="{{ value.table }}" data-chosen-column="{{ value.column }}"{% endif %}>{{ value.text }}</a>\n'
            '{%- endmacro %}\n',
        ),
        (
            '{%- if not tab.tables %}\n',
            '{%- if tab.id == overview_tab and overview %}\n'
            '      <div class="ov" id="overview">\n'
            '{%- for block in overview %}\n'
            '        <section class="ov-block" data-block="{{ block.id }}" style="grid-column: span {{ block.width }}">\n'
            '          <h3>{{ block.title }}</h3>\n'
            '{%- if block.shape == "cards" %}\n'
            '          <div class="ov-cards">\n'
            '{%- for item in block["items"] %}\n'
            '            <div class="ov-card" data-item="{{ item.id }}">\n'
            '              <div class="ov-label" title="{{ item.about }}">{{ item.label }}</div>\n'
            '              {{ stated(item, item.value, "value") }}\n'
            '{%- if item.under %}\n'
            '              <div class="ov-under">{{ stated(item, item.under, "under") }}</div>\n'
            '{%- endif %}\n'
            '            </div>\n'
            '{%- endfor %}\n'
            '          </div>\n'
            '{%- elif block.shape == "lines" %}\n'
            '          <dl class="ov-lines">\n'
            '{%- for item in block["items"] %}\n'
            '            <dt title="{{ item.about }}">{{ item.label }}</dt>\n'
            '            <dd data-item="{{ item.id }}">{{ stated(item, item.value, "value") }}{% if item.under %} <span class="ov-under">{{ stated(item, item.under, "under") }}</span>{% endif %}</dd>\n'
            '{%- endfor %}\n'
            '          </dl>\n'
            '{%- elif block.shape == "rows" %}\n'
            '{%- set item = block["items"][0] %}\n'
            '{%- if item.status != "built" %}\n'
            '          <p class="ov-none">{{ item.status }}</p>\n'
            '{%- elif not item.rows %}\n'
            '          <p class="ov-none"><a href="#tab={{ item.tab }}" data-goto="{{ item.tab }}" title="{{ item.about }}">none</a></p>\n'
            '{%- else %}\n'
            '          <table class="ov-table" data-item="{{ item.id }}">\n'
            '            <thead><tr>{% for heading in item.headings %}<th scope="col">{{ heading }}</th>{% endfor %}</tr></thead>\n'
            '            <tbody>\n'
            '{%- for row in item.rows %}\n'
            '              <tr>{% for cell in row %}<td>{% if loop.first %}<a href="#tab={{ item.tab }}" data-goto="{{ item.tab }}" title="{{ item.about }}">{{ cell }}</a>{% else %}{{ cell }}{% endif %}</td>{% endfor %}</tr>\n'
            '{%- endfor %}\n'
            '            </tbody>\n'
            '          </table>\n'
            '{%- endif %}\n'
            '{%- else %}\n'
            '{%- set item = block["items"][0] %}\n'
            '          <table class="ov-table ov-tabs" data-item="{{ item.id }}" title="{{ item.about }}">\n'
            '            <thead><tr><th scope="col">Tab</th><th scope="col">Starting view</th><th scope="col">All rows</th><th scope="col">Included</th></tr></thead>\n'
            '            <tbody>\n'
            '{%- for line in item.tabs %}\n'
            '              <tr data-tab-row="{{ line.tab }}"><td><a href="#tab={{ line.tab }}" data-goto="{{ line.tab }}">{{ line.label }}</a></td>\n'
            '{%- if line.status == "built" %}\n'
            '                <td class="ov-n">{{ line.tables[0].start }}</td><td class="ov-n" title="{% for t in line.tables %}{{ t.title }}: {{ t.rows }}{{ "" if loop.last else "; " }}{% endfor %}">{{ line.tables[0].rows }}</td><td class="ov-n" data-included-tab="{{ line.tab }}">0</td></tr>\n'
            '{%- else %}\n'
            '                <td colspan="3">{{ line.status }}</td></tr>\n'
            '{%- endif %}\n'
            '{%- endfor %}\n'
            '            </tbody>\n'
            '          </table>\n'
            '{%- endif %}\n'
            '        </section>\n'
            '{%- endfor %}\n'
            '      </div>\n'
            '{%- elif not tab.tables %}\n',
        ),
        (
            '{%- if table.is_view %}\n',
            '{%- if table.is_picture %}\n'
            '      <section class="cr-table cr-tabpicture" id="picture-{{ table.id }}">\n'
            '        <h3>{{ table.title }}</h3>\n'
            '        <p class="cr-about">{{ table.caption }}</p>\n'
            '{%- if table.status == "built" %}\n'
            '        <img class="cr-picture" loading="lazy" src="{{ table.file }}" alt="{{ table.title }}">\n'
            '{%- else %}\n'
            '        <p class="cr-empty" data-status="{{ table.status }}">{{ table.status }}: {{ table.reason }}</p>\n'
            '{%- endif %}\n'
            '      </section>\n'
            '{%- elif table.is_view %}\n',
        ),
        (
            '        <p class="cr-formline">{{ form.header }}</p>\n'
            '        <div class="cr-cards">\n',
            '        <p class="cr-formline">{{ form.header }}</p>\n'
            '{%- endif %}\n'
            '{%- if form and form.cards %}\n'
            '        <div class="cr-cards">\n',
        ),
        (
            '          <summary>Made from the table &ldquo;{{ titles[table.made_from] }}&rdquo;: {{ table.rows }} rows, {{ table.columns | length }} columns, from {{ table.sources | sum(attribute="rows") }} rows of {{ table.sources | length }} file{{ "" if table.sources | length == 1 else "s" }}</summary>\n'
            '{%- else %}\n',
            '          <summary>Made from the table &ldquo;{{ titles[table.made_from] }}&rdquo;: {{ table.rows }} rows, {{ table.columns | length }} columns, from {{ table.sources | sum(attribute="rows") }} rows of {{ table.sources | length }} file{{ "" if table.sources | length == 1 else "s" }}</summary>\n'
            '{%- elif table.get("index_of") %}\n'
            '          <summary>Made from the pages of {{ table.index_of | length }} table{{ "" if table.index_of | length == 1 else "s" }} of this report: {{ table.rows }} pages</summary>\n'
            '{%- else %}\n',
        ),
    ],
    'conf/modules.config': [
        (
            "                       pattern: 'software_versions.tsv' ]\n"
            '    }\n',
            "                       pattern: 'software_versions.tsv' ]\n"
            '    }\n'
            '    // pipeline_checks_v1: what the run published, for each case, and the row\n'
            "    // of the sample sheet of each case, with the run's other records.\n"
            '    withName: PIPELINE_CHECKS {\n'
            '        publishDir = [ path: { "${params.outdir}/pipeline_info/checks" }, mode: \'copy\', overwrite: true,\n'
            '                       saveAs: { fn ->\n'
            "                           def ending = ['.pipeline_checks.tsv', '.published_files.tsv'].find { e -> fn.endsWith(e) }\n"
            '                           ending ? "${fn - ending}/${fn}" : null } ]\n'
            '    }\n'
            '    withName: SAMPLE_SHEET_ROW {\n'
            '        publishDir = [ path: { "${params.outdir}/pipeline_info/cases/${meta.id}" }, mode: \'copy\', overwrite: true,\n'
            "                       pattern: '*.sample_sheet.tsv' ]\n"
            '    }\n'
            '    // The page of the run, beside the folders of the reports.\n'
            '    withName: RUN_INDEX {\n'
            '        publishDir = [ path: { "${params.outdir}/report" }, mode: \'copy\', overwrite: true, pattern: \'index.html\' ]\n'
            '    }\n',
        ),
    ],
    'modules/local/report_case.nf': [
        (
            '\n'
            'process REPORT_CASE {\n',
            '\n'
            '//\n'
            '// The step runs after every other step of the run but the page of the run:\n'
            '// it reads the versions table and the checks of what was published. So it\n'
            '// does not send its versions to the topic (it would wait for itself); the\n'
            '// report states the version of its builder itself. The files of the case and\n'
            "// of the run are linked from the list of files by the way from the report's\n"
            '// folder to the output folder (--published): a report that is moved away\n'
            '// from the output folder keeps the list and loses those links.\n'
            '\n'
            'process REPORT_CASE {\n',
        ),
        (
            '    conda    params.conda_awgs_sv\n'
            '\n',
            '    conda    params.conda_awgs_sv\n'
            '    // By the content of the files, not by where they lie: the table of the\n'
            '    // published files is written anew in every run, and a run that published\n'
            '    // the same files builds no report again.\n'
            "    cache    'deep'\n"
            '\n',
        ),
        (
            '    path "versions.yml",                                  emit: versions, topic: versions\n',
            '    path "versions.yml",                                  emit: versions\n',
        ),
        (
            '        --state   "reference_hg38=${hg38_label}" \\\\\n'
            '        ${run_state_args} \\\\\n',
            '        --state   "reference_hg38=${hg38_label}" \\\\\n'
            '        --published ../../ \\\\\n'
            '        ${run_state_args} \\\\\n',
        ),
    ],
    'nextflow.config': [
        (
            '    skip_case_report       = false\n'
            '\n',
            '    skip_case_report       = false\n'
            '    // Seconds the step that reads the output folder (PIPELINE_CHECKS) waits\n'
            '    // at most for files that are still being published when the last step has\n'
            '    // ended. What is missing after that is a failed check in the report.\n'
            '    published_check_wait_s = 600\n'
            '    // The columns of the sample sheet that the report shows, with their labels.\n'
            '    sample_sheet_columns   = "${projectDir}/assets/sample_sheet_columns.tsv"\n'
            '\n',
        ),
    ],
    'subworkflows/local/enrichment.nf': [
        (
            '    report       = ENRICHMENT_CHECK.out.report     // [meta, run-report table]\n'
            '}\n',
            '    report       = ENRICHMENT_CHECK.out.report     // [meta, run-report table]\n'
            '    intervals    = ENRICHMENT_CHECK.out.intervals  // [meta, depth of each interval], where written\n'
            '}\n',
        ),
        (
            '    not_assessed = ENRICHMENT_STATUS.out.not_assessed\n'
            '}\n',
            '    not_assessed = ENRICHMENT_STATUS.out.not_assessed\n'
            '    realigned_depth = ENRICHMENT_RECHECK.out.depth   // [meta, depth table], where it was read again\n'
            '}\n',
        ),
    ],
    'subworkflows/local/panel_gate.nf': [
        (
            '        report   = channel.empty()\n'
            '    }\n',
            '        report   = channel.empty()\n'
            '        code_symbols = channel.empty()\n'
            '    }\n',
        ),
        (
            '        report = PANEL_CONSISTENCY.out.report\n'
            '    }\n',
            '        report = PANEL_CONSISTENCY.out.report\n'
            '        code_symbols = CODE_SYMBOLS.out.report\n'
            '    }\n',
        ),
        (
            '    report  = report      // [panel, findings table]\n'
            '}\n',
            '    report  = report      // [panel, findings table]\n'
            '    code_symbols = code_symbols   // the table of the code-symbol gate, once per run\n'
            '}\n',
        ),
    ],
    'subworkflows/local/t2t_track.nf': [
        (
            '    qc_summary    = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.summary\n'
            '    qc_xy_window  = params.skip_qc         ? Channel.empty() : QC_XY_WINDOW.out.table   // meta, the table; the gene-level step reads it\n',
            '    qc_summary    = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.summary\n'
            '    qc_pictures   = params.skip_qc         ? Channel.empty()\n'
            '                        : QC_ONTARGET.out.coverage_png.join(QC_ONTARGET.out.readlen_png).join(QC_ONTARGET.out.qscore_png) // meta, coverage, read length, read quality\n'
            '    qc_xy_window  = params.skip_qc         ? Channel.empty() : QC_XY_WINDOW.out.table   // meta, the table; the gene-level step reads it\n',
        ),
    ],
    'tests/test_collect_versions.py': [
        (
            'REPO = Path(__file__).resolve().parent.parent\n'
            'SCRIPT = REPO / "bin" / "collect_versions.py"\n',
            'REPO = Path(__file__).resolve().parent.parent\n'
            'AFTER_THE_TABLE = ("PIPELINE_CHECKS", "REPORT_CASE", "RUN_INDEX")\n'
            'SCRIPT = REPO / "bin" / "collect_versions.py"\n',
        ),
        (
            '    process = re.compile(r"^process\\s+(\\w+)\\s*\\{", re.M)\n'
            '    missing, silent, n_steps = [], [], 0\n',
            '    process = re.compile(r"^process\\s+(\\w+)\\s*\\{", re.M)\n'
            '    # The table is written once every step that sends to the topic has ended.\n'
            '    # A step that waits for the table and sent to the topic would wait for\n'
            '    # itself: these write their versions beside their results only.\n'
            '    missing, silent, n_steps = [], [], 0\n',
        ),
        (
            '            if tail.strip() != ", topic: versions":\n',
            '            if (tail.strip() == ", topic: versions") == (name in AFTER_THE_TABLE):\n',
        ),
        (
            '    check(f"every step sends it to the topic \'versions\' ({n_steps} steps)",\n',
            '    check(f"every step sends it to the topic \'versions\' ({n_steps} steps), but for "\n'
            '          f"those that wait for the table of versions",\n',
        ),
    ],
    'tests/test_copy_state.py': [
        (
            'check("the choice is handed to the selection step and to no other",\n',
            '# The table that shows the row of the sample sheet states the choice too; it\n'
            '# is made from the sheet and no step of the fit reads it.\n'
            'sheet_part = top.split("SAMPLE_SHEET_ROW(", 1)[1].split("\\n        )\\n", 1)[0] if "SAMPLE_SHEET_ROW(" in top else ""\n'
            'check("the choice is handed to the selection step and, for the table of the sheet\'s row, to no other",\n',
        ),
        (
            '      top.count("PREPARE_INPUT.out.copy_number_choice") == 1)\n',
            '      top.count("PREPARE_INPUT.out.copy_number_choice") == 2 and\n'
            '      sheet_part.count("PREPARE_INPUT.out.copy_number_choice") == 1, sheet_part[:300])\n',
        ),
    ],
    'tests/test_report_case_step.py': [
        (
            '          and \'path "versions.yml",                                  emit: versions, topic: versions\'\n'
            '          in module)\n',
            '          and \'path "versions.yml",                                  emit: versions\\n\' in module)\n'
            '    # The report shows the table of versions, which is written once every step\n'
            '    # that sends to the topic has ended: the step would wait for itself.\n'
            '    check("10 the step sends its versions to no topic", "topic:" not in module)\n',
        ),
        (
            '        read.update(page["kind"] for page in view["pages"])\n'
            '    check("12 every kind a table of the report reads is handed to the step",\n',
            '        read.update(page["kind"] for page in view["pages"])\n'
            '    # the pictures of a tab that belong to no row\n'
            '    read.update(picture["kind"] for picture in cfg.tab_pictures)\n'
            '    # the records of the run and of the panel, handed to every case, and the\n'
            '    # tables of the step that reads the published files\n'
            '    each = re.findall(r"forEachCase\\([^\\n]*?\'([a-z_]+)\'", workflow) \\\n'
            '        + re.findall(r"byCaseName\\([^\\n]*?\'([a-z_]+)\', \'\\.\\1\\.tsv\'\\)", workflow) \\\n'
            '        + re.findall(r"tuple\\(id, \'([a-z_]+)\', table\\)", workflow)\n'
            '    check("12 a kind is handed over once", len(set(handed + each)) == len(handed + each), str(sorted(handed + each)))\n'
            '    handed = handed + each\n'
            '    check("12 every kind a table of the report reads is handed to the step",\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '              all(cfg.inputs[k]["use"] == "table" for k in table["kinds"]),\n',
            '              all(cfg.inputs[k]["use"] == ("page" if (cfg.forms.get(table["id"]) or {}).get("index_of") else "table")\n'
            '                  for k in table["kinds"]),\n',
        ),
        (
            '        made_from = (cfg.forms.get(table["id"]) or {}).get("made_from")\n'
            '        pages_of = by_id[made_from] if made_from else table\n'
            '        for column in listed:\n',
            '        form = cfg.forms.get(table["id"]) or {}\n'
            '        made_from = form.get("made_from")\n'
            '        pages_of = by_id[made_from] if made_from else table\n'
            '        indexed = [by_id[name] for name, _called, _columns in form.get("index_of") or []]\n'
            '        for column in listed:\n',
        ),
        (
            '                      pages_of["pages"] is not None\n',
            '                      # an index of pages links below the folder that holds\n'
            '                      # the pages of every table it lists\n'
            '                      all(t["pages"][0].startswith(column["link"]["folder"] + "/") for t in indexed)\n'
            '                      if indexed else pages_of["pages"] is not None\n',
        ),
    ],
    'tests/test_report_inputs.py': [
        (
            '            rule["save"] = "base name"\n'
            '        elif re.search(r"\\?\\s*null\\s*:\\s*fn\\s*$", body.strip()):\n',
            '            rule["save"] = "base name"\n'
            '        elif re.search(r"\\?\\s*\\"\\$\\{fn - ending\\}/\\$\\{fn\\}\\"\\s*:\\s*null\\s*$", body.strip()):\n'
            '            # into a folder with the name of the sample, for the endings listed\n'
            '            rule["save"] = ("by sample", re.findall(r"\'([^\']+)\'", re.search(r"\\[([^\\]]*)\\]\\.find", body).group(1)))\n'
            '        elif re.search(r"\\?\\s*null\\s*:\\s*fn\\s*$", body.strip()):\n',
        ),
        (
            '    first = (path[len(folder) + 1:] if folder else path).split("/")[0]\n',
            '    below = path[len(folder) + 1:] if folder else path\n'
            '    if isinstance(rule["save"], tuple) and rule["save"][0] == "by sample":\n'
            '        return "" if below in [f"{ri.SAMPLE}/{ri.SAMPLE}{ending}" for ending in rule["save"][1]] \\\n'
            '            else "no name of the row is published for the endings %s" % ", ".join(rule["save"][1])\n'
            '    first = below.split("/")[0]\n',
        ),
        (
            '    check("15 no kind that is read names the tab of the list", wrong == [], str(wrong))\n',
            '    # the list itself is the one table of that tab\n'
            '    with open(REPO / "assets" / "report_tables.tsv") as fh:\n'
            '        cells = [line.rstrip("\\n").split("\\t") for line in fh if not line.startswith("#")]\n'
            '    at = {name: n for n, name in enumerate(cells[0])}\n'
            '    the_list = [kind for row in cells[1:] if row[at["tab"]] == files_tab for kind in row[at["kinds"]].split("|")]\n'
            '    check("15 no kind that is read names the tab of the list, but the list itself",\n'
            '          wrong == the_list and len(the_list) == 1, str((wrong, the_list)))\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '\n'
            'def collect_inputs(work):\n',
            '\n'
            '# ---------------------------------------------------------------- the quality\n'
            '# control of the made-up case, and what its run published.\n'
            '\n'
            'QUALITY_SEED = 20261227\n'
            'QUALITY_REGIONS = 24\n'
            'QUALITY_PANEL_REVISION = "made-up revision 2"\n'
            'SHEET_VALUES = {"sample_id": CASE, "panel": PANEL, "notes": "made-up case", "sex": "male",\n'
            '                "enrichment_bed_md5": "00000000", "enrichment_bed": "made_up_targets.bed"}\n'
            '\n'
            '\n'
            'def made_up_picture(path, values, title, across, up):\n'
            '    """A small bar picture of made-up values."""\n'
            '    import matplotlib\n'
            '    matplotlib.use("Agg")\n'
            '    from matplotlib import pyplot as plt\n'
            '    figure, axes = plt.subplots(figsize=(6.4, 2.6), dpi=80)\n'
            '    axes.bar(range(len(values)), values, color="#2a78d6")\n'
            '    axes.set(title=title, xlabel=across, ylabel=up)\n'
            '    figure.tight_layout()\n'
            '    path.parent.mkdir(parents=True, exist_ok=True)\n'
            '    figure.savefig(path, metadata={"Software": None})\n'
            '    plt.close(figure)\n'
            '\n'
            '\n'
            'def make_quality(work, python):\n'
            '    """The quality tables of the case: made up, but for the row of the\n'
            "    sample sheet, which the pipeline's own script writes. No blast\n"
            '    percentage and no age is stated."""\n'
            '    rng = random.Random(QUALITY_SEED)\n'
            '    published = work / "published"\n'
            '    qc = published / "t2t" / "qc" / CASE\n'
            '    sheet = published / "pipeline_info" / "cases" / CASE / f"{CASE}.sample_sheet.tsv"\n'
            '    sheet.parent.mkdir(parents=True, exist_ok=True)\n'
            '    run([python, str(REPO / "bin" / "sample_sheet_row.py"), "--case", CASE,\n'
            '         "--columns", str(REPO / "assets" / "sample_sheet_columns.tsv"),\n'
            '         *[part for column, value in SHEET_VALUES.items() for part in ("--value", f"{column}={value}")],\n'
            '         "--out", str(sheet)])\n'
            '\n'
            '    regions = []\n'
            '    for number in range(QUALITY_REGIONS):\n'
            '        contig, length = CONTIGS[number % len(CONTIGS)]\n'
            '        start = 1000 + (number * 2300) % (length - 4000)\n'
            '        depth = 12.4 if number == 7 else round(rng.uniform(24, 41), 2)\n'
            '        regions.append(dict(region=f"REGION{number + 1}", chrom=contig, start=start, end=start + 2000,\n'
            '                            span_bp=2000, mean_depth=depth, pct_ge_15x=38.5 if number == 7 else 100.0))\n'
            '    write_table(qc / f"{CASE}.region_coverage.tsv", list(regions[0]), regions)\n'
            '    depths = sorted(r["mean_depth"] for r in regions)\n'
            '    middle = (depths[len(depths) // 2 - 1] + depths[len(depths) // 2]) / 2\n'
            '    row = dict(sample=CASE, ontarget_reads=48211, median_read_length_bp=4105, mean_read_length_bp=4730,\n'
            '               read_length_N50_bp=6020, median_per_read_Q_basecaller=35.2, mean_per_read_Q_basecaller=33.9,\n'
            '               n_panel_regions=QUALITY_REGIONS, panel_mean_region_depth=round(sum(depths) / len(depths), 2),\n'
            '               panel_median_region_depth=round(middle, 2), n_regions_below_15x=sum(d < 15 for d in depths))\n'
            '    write_table(qc / f"{CASE}.readlen_qscore.tsv", list(row), [row])\n'
            '    made_up_picture(qc / f"{CASE}.region_coverage.png", [r["mean_depth"] for r in regions],\n'
            '                    "Made-up depth of the regions", "region", "mean depth")\n'
            '    made_up_picture(qc / f"{CASE}.readlen_hist.png", [rng.randint(100, 900) for _ in range(30)],\n'
            '                    "Made-up read lengths", "length class", "reads")\n'
            '    made_up_picture(qc / f"{CASE}.qscore_hist.png", [rng.randint(100, 900) for _ in range(30)],\n'
            '                    "Made-up read quality", "quality class", "reads")\n'
            '\n'
            '    sex = dict(sample=CASE, sex="male", sex_source="sheet", x_copies=1, y_copies=1, x_chromosome="chrX",\n'
            '               y_chromosome="chrY", sex_from_depth="male", x_to_autosome="0.512", y_to_autosome="0.397",\n'
            '               autosomal_reads=48211, measured_on="made-up alignment",\n'
            '               statement="male from the sample sheet; depth reads male (made-up figures)")\n'
            '    write_table(qc / f"{CASE}.sample_sex.tsv", list(sex), [sex], notes=("made up",))\n'
            '    common = dict(sample=CASE, sex_followed="male", sex_followed_source="sheet")\n'
            '    readings = [dict(common, reading=reading, measured_on=on, value=value, limit=limit, shows=shows, fits_sex=fits,\n'
            '                     against_sex_followed=against, reading_followed="no", value_from="made up", limit_from="made up")\n'
            '                for reading, on, value, limit, shows, fits, against in (\n'
            '                    ("depth of Y", "made-up alignment", "0.397", "male from 0.15", "Y is present", "male", "agrees"),\n'
            '                    ("depth of X", "made-up alignment", "0.512", "one copy below 0.75", "one copy of X", "male",\n'
            '                     "agrees"),\n'
            '                    ("heterozygous sites on X", REFERENCE, "0.14", "two parents from 0.10", "two parents\' X", "female",\n'
            '                     "disagrees"))]\n'
            '    write_table(qc / f"{CASE}.sample_sex_readings.tsv", list(readings[0]), readings)\n'
            '\n'
            '    status = dict(sample=CASE, panel=PANEL, enrichment_bed_md5="00000000", enrichment_bed_file="made_up_targets.bed",\n'
            '                  enrichment_revision=QUALITY_PANEL_REVISION, enrichment_reference="made-up", analysis_mode="restricted",\n'
            '                  added_targets="not assessed", focal_copy_number_added_intervals="not called", depth_check="agrees",\n'
            '                  depth_ratio_added="0.1420", depth_ratio_off_panel="0.1100", depth_check_input="made-up alignment",\n'
            '                  depth_check_note="", minknow_report_check="not_supplied", sheet_bed_name="made_up_targets.bed",\n'
            '                  note="made up")\n'
            '    write_table(qc / f"{CASE}.enrichment_status.tsv", list(status), [status])\n'
            '    depth = dict(sample=CASE, declared_md5="00000000", expected="not enriched", measured="not enriched",\n'
            '                 agreement="agrees", ratio_added="0.1420", ratio_off_panel="0.1100", median_depth_added="4.61",\n'
            '                 median_depth_panel="32.46", median_depth_panel_other_size="33.10", median_depth_off_panel="3.57",\n'
            '                 n_added=2, n_panel=QUALITY_REGIONS - 2, n_off_panel=6, size_range_bp="2000-2000", enriched_min="0.5",\n'
            '                 not_enriched_max="0.25", n_bam=1, note="")\n'
            '    write_table(qc / f"{CASE}.enrichment_depth.tsv", list(depth), [depth])\n'
            '    write_table(qc / f"{CASE}.minknow_report_bed.tsv",\n'
            '                "sample report bed_names_in_report expected_name agreement note".split(),\n'
            '                [dict(sample=CASE, report="", bed_names_in_report="", expected_name="made_up_targets.bed",\n'
            '                      agreement="not_supplied", note="")])\n'
            '    intervals = [{"class": kind, "chrom": r["chrom"], "start": r["start"], "end": r["end"], "name": r["region"],\n'
            '                  "length": 2000, "mean_depth": r["mean_depth"]}\n'
            '                 for kind, r in [("panel", r) for r in regions[2:]]]\n'
            '    intervals += [{"class": kind, "chrom": "ctgC", "start": 500 + 300 * k, "end": 700 + 300 * k, "name": name,\n'
            '                   "length": 200, "mean_depth": value}\n'
            '                  for k, (kind, name, value) in enumerate((("added", "TARGET1", 4.4), ("added", "TARGET2", 4.82),\n'
            '                                                           ("off_panel", "off_1", 3.5), ("off_panel", "off_2", 3.64)))]\n'
            '    write_table(qc / f"{CASE}.enrichment_depth_intervals.tsv", list(intervals[0]), intervals)\n'
            '    write_table(qc / f"{CASE}.not_assessed.tsv", "sample category name chrom start end reason".split(),\n'
            '                [dict(sample=CASE, category="made-up target", name=name, chrom="ctgC", start=start, end=start + 200,\n'
            '                      reason="the target file the sample was enriched with does not hold it")\n'
            '                 for name, start in (("TARGET1", 500), ("TARGET2", 800))])\n'
            '    window = dict(window="made-up window (GENE9)", statistic="depth of the window over that of the control intervals",\n'
            '                  reading_rule="made up", off_target_figure="3.57")\n'
            '    write_table(qc / f"{CASE}.xy_window_qc.tsv",\n'
            '                "sample test window statistic value rejected_below accepted_above reading reading_rule "\n'
            '                "window_figure on_target_figure off_target_figure".split(),\n'
            '                [dict(window, sample=CASE, test="depth", value="0.98", rejected_below="0.4", accepted_above="0.7",\n'
            '                      reading="kept", window_figure="31.8", on_target_figure="32.46"),\n'
            '                 dict(window, sample=CASE, test="read_length", statistic="mean read length of the window over that of the "\n'
            '                      "control intervals", value="1.01", rejected_below="0.5", accepted_above="0.8", reading="kept",\n'
            '                      window_figure="4777", on_target_figure="4730", off_target_figure="410")])\n'
            '\n'
            '    info = published / "pipeline_info"\n'
            '    write_table(info / "software_versions.tsv", "step step_path tool version".split(),\n'
            '                [dict(step=step, step_path=path, tool=tool, version=version) for step, path, tool, version in (\n'
            '                    ("pipeline", "pipeline", "leukemia_awgs", "constructed example"),\n'
            '                    ("pipeline", "pipeline", "Nextflow", "not run"),\n'
            '                    ("pipeline", "pipeline", "pipeline commit", "not run"),\n'
            '                    ("MADE_UP_STEP", "MADE_UP:MADE_UP_STEP", "made_up_tool", "1.0"))])\n'
            '    write_table(info / "panel_consistency" / f"{PANEL}.panel_consistency.tsv",\n'
            '                "panel check item status detail reason".split(),\n'
            '                [dict(panel=PANEL, check="not_analysed", item="TARGET1", status="accepted",\n'
            '                      detail="on one reference and not on the other", reason="made up")])\n'
            '    write_table(info / "code_symbols" / "code_symbols.tsv", "file line kind symbol status class phase text".split(),\n'
            '                [dict(file="made/up/file.py", line=1, kind="gene_symbol", symbol="GENE1", status="accepted",\n'
            '                      phase="none", text="made up", **{"class": "display_text"})])\n'
            '    return len(regions)\n'
            '\n'
            '\n'
            'def make_checks(work):\n'
            '    """The checks of the made-up run, one row for each status a check can\n'
            '    have, and the list of the files that are there."""\n'
            '    published = work / "published"\n'
            '    folder = published / "pipeline_info" / "checks" / CASE\n'
            '    tabs = report_inputs.load_tabs(str(work / "assets" / "report_tabs.tsv"))\n'
            '    kinds = report_inputs.load(str(work / "assets" / "report_inputs.tsv"), [t["tab"] for t in tabs])\n'
            '    there = sorted(p for p in published.rglob("*") if p.is_file())\n'
            '    files, held = [], {}\n'
            '    for path in there:\n'
            '        rel = str(path.relative_to(published))\n'
            '        kind = next((row for row in kinds if report_inputs.matches(row, rel, sample=CASE, panel=PANEL)), None)\n'
            '        if kind:\n'
            '            held.setdefault(kind["kind"], []).append(rel)\n'
            '        files.append(dict(path=rel, kind=kind["kind"] if kind else "no kind",\n'
            '                          scope="the run" if kind and kind["scope"] == "run" else "this case",\n'
            '                          step=" or ".join(report_inputs.steps_of(kind)) if kind else "not stated", bytes=path.stat().st_size,\n'
            '                          what=kind["what"] if kind else "no kind of the table of files describes this path"))\n'
            '    write_table(folder / f"{CASE}.published_files.tsv", "path kind scope step bytes what".split(), files)\n'
            '\n'
            '    def row(check, status, detail, scope="this case", step="not applicable", reading=".", count=".", path="."):\n'
            '        return dict(check=check, scope=scope, step=step, status=status, reading=reading, files=count, detail=detail,\n'
            '                    path=path)\n'
            '    checks = [row("pipeline_commit", "failed", "no commit is known: this case is made up and no pipeline was run",\n'
            '                  scope="the run", step="COLLECT_VERSIONS", reading="the run")]\n'
            '    for kind in kinds:\n'
            '        scope = "the run" if kind["scope"] == "run" else "this case"\n'
            '        step = " or ".join(report_inputs.steps_of(kind))\n'
            '        where = kind["path"].replace("{id}", CASE).replace("{panel}", PANEL)\n'
            '        if kind["kind"] in held:\n'
            '            count = len(held[kind["kind"]])\n'
            '            checks.append(row(kind["kind"], "passed", f"{count} file{\'s\' if count > 1 else \'\'}", scope, step, ".",\n'
            '                              count, where))\n'
            '        elif kind["required"] == "no":\n'
            '            checks.append(row(kind["kind"], "nothing written", "the step writes it only where it has something to write",\n'
            '                              scope, step, ".", 0, where))\n'
            '        else:\n'
            '            checks.append(row(kind["kind"], "not expected", "not part of the constructed example", scope, step, ".",\n'
            '                              0, where))\n'
            '    checks.append(row("files_no_kind_describes", "passed", "every file of the case is of a kind of the table", count=0))\n'
            '    write_table(folder / f"{CASE}.pipeline_checks.tsv",\n'
            '                "check scope step status reading files detail path".split(), checks)\n'
            '    return len(checks), len(files)\n'
            '\n'
            '\n'
            'def collect_inputs(work):\n',
        ),
        (
            '         "--state", f"reference_hg38={REFERENCE}", *run_state_arguments(work),\n'
            '         "--outdir", f"built_here/{CASE}"], cwd=work, env=env)\n',
            '         "--state", f"reference_hg38={REFERENCE}", *run_state_arguments(work),\n'
            '         "--published", "../published/",\n'
            '         "--outdir", f"built_here/{CASE}"], cwd=work, env=env)\n',
        ),
        (
            '\n'
            '  report/            the report, as the pipeline builds it for a case\n',
            '\n'
            'The tables and the pictures of the quality control tab are made up, and so\n'
            'are the checks of the run: no pipeline was run for this case, so the check\n'
            'that asks for the commit of the pipeline reads "failed", as it would for a\n'
            'run whose commit cannot be found. The list of files is that of published/,\n'
            'and its links open from this folder.\n'
            '\n'
            '  report/            the report, as the pipeline builds it for a case\n',
        ),
        (
            '    pgx_rows, pgx_positions, pgx_facts = make_pharmacogenomics(work, python)\n'
            '    kinds = collect_inputs(work)\n',
            '    pgx_rows, pgx_positions, pgx_facts = make_pharmacogenomics(work, python)\n'
            '    panel_regions = make_quality(work, python)\n'
            '    checks, listed_files = make_checks(work)\n'
            '    kinds = collect_inputs(work)\n',
        ),
        (
            '          f"pharmacogenomic rows {pgx_rows}, positions {pgx_positions}, depth facts {pgx_facts}; "\n'
            '          f"input files {kinds}")\n',
            '          f"pharmacogenomic rows {pgx_rows}, positions {pgx_positions}, depth facts {pgx_facts}; "\n'
            '          f"panel regions {panel_regions}, checks {checks}, files listed {listed_files}; "\n'
            '          f"input files {kinds}")\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "include { COLLECT_VERSIONS     } from '../modules/local/collect_versions.nf'\n"
            '\n',
            "include { COLLECT_VERSIONS     } from '../modules/local/collect_versions.nf'\n"
            "include { PIPELINE_CHECKS      } from '../modules/local/pipeline_checks.nf'\n"
            "include { SAMPLE_SHEET_ROW     } from '../modules/local/sample_sheet_row.nf'\n"
            "include { RUN_INDEX            } from '../modules/local/run_index.nf'\n"
            '\n',
        ),
        (
            '    return names.unique().sort()\n'
            '}\n',
            '    return names.unique().sort()\n'
            '}\n'
            '\n'
            '// A file that belongs to the run, or to a panel, for each case that gets a\n'
            '// report: [id, kind, file] rows of the files the report reads.\n'
            'def forEachCase(cases, kind, files) {\n'
            '    return cases.combine(files).map { row -> tuple(row[0], kind, row.last()) }\n'
            '}\n'
            '\n'
            '// The files a step wrote for every case at once, told apart by their names:\n'
            '// ID and the ending.\n'
            'def byCaseName(files, kind, ending) {\n'
            '    return files.flatten().map { one -> tuple(one.name - ending, kind, one) }\n'
            '}\n',
        ),
        (
            "                               'service_blocks', 'service_values'].collect { name ->\n",
            "                               'service_blocks', 'service_values',\n"
            "                               'overview', 'tab_pictures'].collect { name ->\n",
        ),
        (
            '\n'
            '    // 4b. case_report_v1. The report of a case, for a sample whose panel\n',
            '\n'
            '    // 4a. versions_table_v1. One table of the versions this run was made\n'
            "    //    with. Every step sends its versions.yml to the topic 'versions';\n"
            '    //    the step that reads the topic does not send to it, and neither may\n'
            '    //    a step that reads the table (it would wait for itself). The files\n'
            '    //    are joined by their text, each text once and sorted, so that the\n'
            '    //    same versions give the same input whatever the order the steps\n'
            '    //    finished in. The commit of the pipeline is read by the step itself\n'
            '    //    (pipeline_commit_v1), not stated here.\n'
            '    COLLECT_VERSIONS(\n'
            "        Channel.topic('versions')\n"
            "            .map { yml -> yml.text.endsWith('\\n') ? yml.text : yml.text + '\\n' }\n"
            '            .unique()\n'
            "            .collectFile(name: 'step_versions.yml', sort: true),\n"
            '        [ "${workflow.manifest.name}=${workflow.manifest.version}",\n'
            '          "Nextflow=${nextflow.version}" ]\n'
            '    )\n'
            '\n'
            '    //     What the run published (pipeline_checks_v1). The versions table\n'
            '    //     exists only when every other step has ended, so the step that\n'
            '    //     reads the output folder takes it as its first input; the report\n'
            '    //     of a case comes after that step, and the page of the run after\n'
            '    //     the reports. None of the three sends to the topic.\n'
            '    ch_checked_cases = PREPARE_INPUT.out.minknow_bams\n'
            '        .filter { meta, _inp -> hasCaseReport(meta) }\n'
            '        .map    { meta, _inp -> [meta.id, meta.panel, reportRunState(meta, reportConditionNames())] }\n'
            '        .toSortedList { a, b -> a[0] <=> b[0] }\n'
            '        .filter { cases -> cases }\n'
            '    if (!params.skip_case_report) {\n'
            '        PIPELINE_CHECKS(\n'
            '            COLLECT_VERSIONS.out.table,\n'
            '            ch_checked_cases,\n'
            '            file("${projectDir}/assets/report_inputs.tsv", checkIfExists: true),\n'
            '            file(params.outdir).toAbsolutePath().toString()\n'
            '        )\n'
            '        // The row of the sample sheet of each case, as the sheet states it.\n'
            '        SAMPLE_SHEET_ROW(\n'
            '            PREPARE_INPUT.out.sample_sex\n'
            '                .filter { meta, _sex -> hasCaseReport(meta) }\n'
            '                .join(PREPARE_INPUT.out.stated_values,      by: 0)\n'
            '                .join(PREPARE_INPUT.out.copy_number_choice, by: 0)\n'
            '                .map { meta, sex, stated, choice ->\n'
            '                    tuple(meta,\n'
            "                          [['sample_id', meta.id], ['panel', meta.panel],\n"
            "                           ['timepoint', meta.timepoint ?: ''], ['notes', meta.notes ?: ''],\n"
            "                           ['enrichment_bed_md5', meta.enrichment?.md5 ?: ''],\n"
            "                           ['enrichment_bed', meta.enrichment?.sheet_bed_name ?: ''],\n"
            "                           ['sex', sex], ['dna_index', stated.dna_index ?: ''],\n"
            "                           ['copy_number_hypothesis', choice]],\n"
            "                          stated.blast_percent ?: '.', stated.age_years ?: '.')\n"
            '                },\n'
            '            file(params.sample_sheet_columns, checkIfExists: true)\n'
            '        )\n'
            '    }\n'
            '\n'
            '    // 4b. case_report_v1. The report of a case, for a sample whose panel\n',
        ),
        (
            '        def report_kinds = [\n'
            '            junctions               : T2T_TRACK.out.published_junctions,\n',
            '        def report_kinds = [\n'
            '            sample_sheet            : SAMPLE_SHEET_ROW.out.table,\n'
            '            enrichment_status       : ENRICHMENT_RECORD.out.status,\n'
            '            not_assessed            : ENRICHMENT_RECORD.out.not_assessed,\n'
            '            enrichment_depth        : ENRICHMENT_GATE.out.depth,\n'
            '            enrichment_depth_realigned : ENRICHMENT_RECORD.out.realigned_depth,\n'
            '            enrichment_depth_intervals : ENRICHMENT_GATE.out.intervals,\n'
            '            enrichment_file_record  : ENRICHMENT_GATE.out.report,\n'
            '            sample_sex              : T2T_TRACK.out.sample_sex,\n'
            '            sample_sex_readings     : SAMPLE_SEX_READINGS.out.readings,\n'
            '            region_coverage         : T2T_TRACK.out.qc_coverage,\n'
            '            region_coverage_picture : params.skip_qc ? Channel.empty() : T2T_TRACK.out.qc_pictures.map { meta, coverage, _length, _quality -> tuple(meta, coverage) },\n'
            '            read_length_quality     : T2T_TRACK.out.qc_summary,\n'
            '            read_length_picture     : params.skip_qc ? Channel.empty() : T2T_TRACK.out.qc_pictures.map { meta, _coverage, length, _quality -> tuple(meta, length) },\n'
            '            read_quality_picture    : params.skip_qc ? Channel.empty() : T2T_TRACK.out.qc_pictures.map { meta, _coverage, _length, quality -> tuple(meta, quality) },\n'
            '            xy_window               : T2T_TRACK.out.qc_xy_window,\n'
            '            junctions               : T2T_TRACK.out.published_junctions,\n',
        ),
        (
            '        }\n'
            '        ch_report_cases = PREPARE_INPUT.out.minknow_bams\n',
            '        }\n'
            '        // The records of the run and of the panel, for every case; and what\n'
            '        // the step on the published files wrote for each.\n'
            '        def ch_ids = PREPARE_INPUT.out.minknow_bams\n'
            '            .filter { meta, _inp -> hasCaseReport(meta) }\n'
            '            .map    { meta, _inp -> meta }\n'
            '        ch_report_files = ch_report_files\n'
            "            .mix(forEachCase(ch_ids.map { meta -> meta.id }, 'software_versions', COLLECT_VERSIONS.out.table))\n"
            "            .mix(forEachCase(ch_ids.map { meta -> meta.id }, 'code_symbols', PANEL_GATE.out.code_symbols))\n"
            '            .mix(ch_ids.map { meta -> tuple(meta.panel, meta.id) }\n'
            '                     .combine(PANEL_GATE.out.report, by: 0)\n'
            "                     .map { _panel, id, table -> tuple(id, 'panel_consistency', table) })\n"
            "            .mix(byCaseName(PIPELINE_CHECKS.out.checks, 'pipeline_checks', '.pipeline_checks.tsv'))\n"
            "            .mix(byCaseName(PIPELINE_CHECKS.out.files,  'published_files', '.published_files.tsv'))\n"
            '        ch_report_cases = PREPARE_INPUT.out.minknow_bams\n',
        ),
        (
            '            file("${projectDir}/assets/vendor", checkIfExists: true)\n'
            '        )\n',
            '            file("${projectDir}/assets/vendor", checkIfExists: true)\n'
            '        )\n'
            '\n'
            '        // The page of the run: a link to each report, and what the checks\n'
            '        // said of it.\n'
            '        RUN_INDEX(\n'
            '            ch_checked_cases.map { cases -> cases.collect { row -> [row[0], row[1]] } },\n'
            '            REPORT_CASE.out.check.map { _meta, said -> said }\n'
            '                .mix(PIPELINE_CHECKS.out.checks.flatten())\n'
            '                .toSortedList { a, b -> a.name <=> b.name },\n'
            '            COLLECT_VERSIONS.out.table\n'
            '        )\n',
        ),
        (
            '        REPORT_ZIP(EMBED_REPORT_ASSETS.out.bundle)\n'
            '    }\n'
            '\n'
            '    // 6. versions_table_v1. One table of the versions this run was made\n'
            "    //    with. Every step sends its versions.yml to the topic 'versions';\n"
            '    //    the step that reads the topic does not send to it, and neither may\n'
            '    //    a step that reads the table (it would wait for itself). The files\n'
            '    //    are joined by their text, each text once and sorted, so that the\n'
            '    //    same versions give the same input whatever the order the steps\n'
            '    //    finished in. The commit of the pipeline is read by the step itself\n'
            '    //    (pipeline_commit_v1), not stated here.\n'
            '    COLLECT_VERSIONS(\n'
            "        Channel.topic('versions')\n"
            "            .map { yml -> yml.text.endsWith('\\n') ? yml.text : yml.text + '\\n' }\n"
            '            .unique()\n'
            "            .collectFile(name: 'step_versions.yml', sort: true),\n"
            '        [ "${workflow.manifest.name}=${workflow.manifest.version}",\n'
            '          "Nextflow=${nextflow.version}" ]\n'
            '    )\n'
            '}\n',
            '        REPORT_ZIP(EMBED_REPORT_ASSETS.out.bundle)\n'
            '    }\n'
            '}\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'overview_and_quality_tabs_v1', '.overviewandqualitytabs.bak', EDITS))
