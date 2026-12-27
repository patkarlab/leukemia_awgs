#!/usr/bin/env python3
"""
apply_variant_tabs_starting_state.py

The two variant tabs after the reply to Stop 4 (laboratory, 27 Dec 2026).

  - a list of ticks may start with values not ticked (`without VALUE`), and
    the line of the counter says how many rows such a start leaves out, with
    a button that shows them (rule left_out of assets/report_forms.tsv);
  - "Clear all triage" removes the included rows, the excluded rows, the
    reasons and the tiers of the tab after one question;
  - the list of cards and the opened row fill the window from where the list
    begins: beside each other on a wide window, one below the other on a
    narrow one;
  - the introduction of a table is short; the rest of it (how_to_read of
    assets/report_tables.tsv) is folded away under it.

  bin/report_builder   the reader of the asset tables, the builder, the
                       template, the engine, the page and its style
  tests                follow

The rows of the asset tables and the constructed example are changed in the
same commit.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/css/report.css': [
        (
            '.vb-excluded-count { margin-right: 0.5rem; font-variant-numeric: tabular-nums; }\n'
            '.vb-sort-label { display: inline-flex; align-items: center; gap: 0.35rem; margin: 0 0.3rem 0 0; font-size: 0.875rem; }\n',
            '.vb-excluded-count { margin-right: 0.5rem; font-variant-numeric: tabular-nums; }\n'
            '.vb-left-out { margin-right: 0.5rem; color: #495057; font-variant-numeric: tabular-nums; }\n'
            '.vb-left-out-toggle { font-size: 0.875rem; vertical-align: baseline; }\n'
            '.vb-sort-label { display: inline-flex; align-items: center; gap: 0.35rem; margin: 0 0.3rem 0 0; font-size: 0.875rem; }\n',
        ),
        (
            '.vb-scroll { flex: 3 1 0; min-width: 0; overflow-x: hidden; }\n',
            '/* The heights of the list and of the opened row are set by report_page.js\n'
            '   (fit): from where the list begins to the lower edge of the window. */\n'
            '.vb-scroll { flex: 5 1 0; min-width: 0; overflow-x: hidden; max-height: none; box-sizing: border-box; }\n',
        ),
        (
            '.vb-detail { flex: 2 1 0; min-width: 0; max-height: 68vh; overflow-y: auto; margin: 0; }\n',
            '.vb-detail { flex: 4 1 0; min-width: 0; overflow-y: auto; margin: 0; box-sizing: border-box; }\n',
        ),
        (
            '/* A narrow window: the opened row under the cards, which give it room. */\n'
            '@media (max-width: 1500px) {\n',
            '/* A narrow window: the opened row under the cards, which give it room\n'
            '   (NARROW of report_page.js is the same number). */\n'
            '@media (max-width: 1340px) {\n',
        ),
        (
            '  .vb-scroll, .vb-detail { flex: 0 0 auto; width: 100%; }\n'
            '  .vb-split.vb-opened .vb-scroll { max-height: 34vh; }\n'
            '  .vb-detail { max-height: none; }\n'
            '}\n',
            '  .vb-scroll, .vb-detail { flex: 0 0 auto; width: 100%; }\n'
            '}\n',
        ),
    ],
    'bin/report_builder/assets/js/report_engine.js': [
        (
            '\n'
            '  Selection.prototype.count = function (table) {\n',
            '\n'
            "  /* Clears all the reader's triage of the tables named: the included rows,\n"
            '   * the excluded rows with their reasons, the tiers. */\n'
            '  Selection.prototype.clearTriage = function (names) {\n'
            '    var self = this;\n'
            '    names.forEach(function (t) { delete self.tables[t]; delete self.excluded[t]; delete self.tiers[t]; });\n'
            '  };\n'
            '\n'
            '  /* How much there is to clear in the tables named: {included, excluded,\n'
            '   * tiers}, the tiers that hold a text. */\n'
            '  Selection.prototype.triage = function (names) {\n'
            '    var self = this, out = { included: 0, excluded: 0, tiers: 0 };\n'
            '    names.forEach(function (t) {\n'
            '      out.included += self.count(t);\n'
            '      out.excluded += self.excludedKeys(t).length;\n'
            '      if (self.tiers[t]) { self.tiers[t].forEach(function (text) { if (text !== "") { out.tiers++; } }); }\n'
            '    });\n'
            '    return out;\n'
            '  };\n'
            '\n'
            '  Selection.prototype.count = function (table) {\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '  var PIECES_KEPT = 6;   // the pieces of rows that stay unpacked\n'
            '  /* How the column that lists every transcript of a variant is written\n',
            '  var PIECES_KEPT = 6;   // the pieces of rows that stay unpacked\n'
            '  /* The list of cards and the opened row fill the window from where the list\n'
            '   * begins to its lower edge. On a window no wider than NARROW (report.css\n'
            '   * uses the same number) the opened row stands under the cards and takes\n'
            '   * more than half of that height. */\n'
            '  var NARROW = 1340;     // px\n'
            "  var LEAST = 0.6;       // the least share of the window's height they take\n"
            '  var MARGIN = 12;       // px left free under them\n'
            '  /* How the column that lists every transcript of a variant is written\n',
        ),
        (
            '    this.excludedCount = el("span", { class: "text-muted vb-excluded-count" });\n'
            '    this.message = el("div", { class: "rt-message", hidden: "hidden" });\n',
            '    this.excludedCount = el("span", { class: "text-muted vb-excluded-count" });\n'
            '    this.leftOut = this.browser.left_out ? el("span", { class: "vb-left-out" }) : null;\n'
            '    this.message = el("div", { class: "rt-message", hidden: "hidden" });\n',
        ),
        (
            '    this.filters = controlPanel(this, this.form, labels);\n'
            '    var bar = el("div", { class: "rt-bar" }, [\n'
            '      this.counter, this.excludedCount,\n',
            '    this.filters = controlPanel(this, this.form, labels);\n'
            '    this.clearButton = el("button", { type: "button", class: "btn btn-sm btn-outline-danger", "data-act": "clear-triage",\n'
            '      text: labels.clear_triage, onclick: function () { self.clearTriage(); } });\n'
            '    var bar = el("div", { class: "rt-bar" }, [\n'
            '      this.counter].concat(this.leftOut ? [this.leftOut] : [], [this.excludedCount,\n',
        ),
        (
            '        text: "Clear included", onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } })\n'
            '    ]);\n',
            '        text: "Clear included", onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } }),\n'
            '      this.clearButton\n'
            '    ]));\n',
        ),
        (
            '    this.scroll.addEventListener("keydown", function (ev) { self.keys(ev); });\n'
            '  };\n',
            '    this.scroll.addEventListener("keydown", function (ev) { self.keys(ev); });\n'
            '    window.addEventListener("resize", function () { self.draw(); });\n'
            '    /* A part of the introduction that is unfolded moves the list down. */\n'
            '    var section = this.root.parentNode;\n'
            '    while (section && !(section.classList && section.classList.contains("cr-tab"))) { section = section.parentNode; }\n'
            '    if (section) { section.addEventListener("toggle", function () { self.draw(); }, true); }\n'
            '  };\n'
            '\n'
            '  /* The height of the list and of the opened row: from the place of the list\n'
            '   * on the page to the lower edge of the window. */\n'
            '  BrowserFrame.prototype.fit = function () {\n'
            '    if (!this.split.offsetParent) { return; }\n'
            '    var from = this.split.getBoundingClientRect().top + window.pageYOffset;\n'
            '    var room = Math.round(Math.max(LEAST * window.innerHeight, window.innerHeight - from - MARGIN));\n'
            '    var opened = !this.detailBox.hidden, narrow = window.innerWidth <= NARROW;\n'
            '    var list = opened && narrow ? Math.round(room * 0.42) : room;\n'
            '    this.scroll.style.height = list + "px";\n'
            '    this.detailBox.style.height = (opened && narrow ? room - list - MARGIN : room) + "px";\n'
            '  };\n'
            '\n'
            '  /* What the line of the counter says of the rows a list of ticks leaves out\n'
            '   * when the page starts, with the button that shows them. */\n'
            '  BrowserFrame.prototype.drawLeftOut = function () {\n'
            '    var self = this, rule = this.browser.left_out;\n'
            '    if (!rule) { return; }\n'
            '    var control = this.controls[rule.control].control, n = 0;\n'
            '    this.table.column(control.column).counts().forEach(function (entry) { if (control.start.indexOf(entry.value) >= 0) { n += entry.count; } });\n'
            '    var off = E.readControls(this.viewForm.controls, this.state.filters).values[control.name] || [];\n'
            '    var out = control.start.every(function (value) { return off.indexOf(value) >= 0; });\n'
            '    clear(this.leftOut);\n'
            '    this.leftOut.setAttribute("data-left-out", out ? "yes" : "no");\n'
            '    this.leftOut.appendChild(document.createTextNode(filled(out ? rule.hidden : rule.shown, { n: thousands(n) }) + " "));\n'
            '    if (n) {\n'
            '      this.leftOut.appendChild(el("button", { type: "button", class: "btn btn-sm btn-link p-0 vb-left-out-toggle", "data-act": "left-out",\n'
            '        text: out ? rule.show : rule.hide,\n'
            '        onclick: function () { self.setControl(control.name, out ? null : control.start.slice()); } }));\n'
            '    }\n'
            '  };\n'
            '\n'
            '  /* The tables of the tab the frame stands on. */\n'
            '  BrowserFrame.prototype.ofTab = function () {\n'
            '    var tab = this.spec.tab;\n'
            '    return manifest.tables.filter(function (t) { return t.tab === tab && t.status === "built"; }).map(function (t) { return t.id; });\n'
            '  };\n'
            '\n'
            '  /* Clears what the reader decided on this tab, after one question: the\n'
            '   * included rows, the excluded rows with their reasons, the tiers. */\n'
            '  BrowserFrame.prototype.clearTriage = function () {\n'
            '    var names = this.ofTab(), n = selection.triage(names);\n'
            '    if (!window.confirm(filled(this.labels.clear_triage_sure, n))) { return; }\n'
            '    selection.clearTriage(names);\n'
            '    remember();\n'
            '    names.forEach(function (id) { if (frames[id]) { frames[id].draw(); if (frames[id].drawChoice) { frames[id].drawChoice(); } } });\n'
            '  };\n',
        ),
        (
            '      self.drawCounter();\n'
            '      self.offset = 0;\n',
            '      self.drawCounter();\n'
            '      self.drawLeftOut();\n'
            '      self.offset = 0;\n',
        ),
        (
            '    this.excludedCount.textContent = filled(this.labels.excluded_count, { n: thousands(selection.excludedKeys(id).length) });\n'
            '    this.root.querySelector(\'[data-act="reset"]\').disabled = E.sameState(this.state, E.startingState(this.spec));\n',
            '    this.excludedCount.textContent = filled(this.labels.excluded_count, { n: thousands(selection.excludedKeys(id).length) });\n'
            '    var held = selection.triage(this.ofTab());\n'
            '    this.clearButton.disabled = !(held.included || held.excluded || held.tiers);\n'
            '    this.root.querySelector(\'[data-act="reset"]\').disabled = E.sameState(this.state, E.startingState(this.spec));\n',
        ),
        (
            '    if (!this.ready) { return; }\n'
            '    var total = this.rows.length, g = this.geometry();\n',
            '    if (!this.ready) { return; }\n'
            '    this.fit();\n'
            '    var total = this.rows.length, g = this.geometry();\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            '__version__ = "0.7.0"\n',
            '__version__ = "0.8.0"\n',
        ),
        (
            'BLOCKS = "_blocks"\n'
            '# The label that says who chose a row that is not the one the pipeline\n',
            'BLOCKS = "_blocks"\n'
            '# The words above the folded part of an introduction: of the first table of\n'
            '# a tab, and of the others.\n'
            'HOW_TEXTS = ("how_to_read_tab", "how_to_read_table")\n'
            '# The label that says who chose a row that is not the one the pipeline\n',
        ),
        (
            '             "kinds": spec["kinds"]}\n',
            '             "how_to_read": spec["how_to_read"], "kinds": spec["kinds"]}\n',
        ),
        (
            '    general = general_labels(wording)\n'
            '    inputs = read_inputs(args.inputs, cfg)\n',
            '    general = general_labels(wording)\n'
            '    if any(spec["how_to_read"] for spec in cfg.tables):\n'
            '        for name in HOW_TEXTS:\n'
            '            if name not in wording:\n'
            '                raise BuildError(f"report_texts.tsv: no text {name}")\n'
            '    inputs = read_inputs(args.inputs, cfg)\n',
        ),
        (
            '        nothing_of_tab=wording.get("nothing_of_tab", ""),\n'
            '        titles={t["id"]: t["title"] for t in tables},\n',
            '        nothing_of_tab=wording.get("nothing_of_tab", ""),\n'
            '        how_titles=[wording.get(name, "") for name in HOW_TEXTS],\n'
            '        titles={t["id"]: t["title"] for t in tables},\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '                filtered\n'
            '\n',
            '                filtered\n'
            '  left_out      `CONTROL; words; words; button; button`: what the line of the\n'
            '                counter says of the rows a list of ticks leaves out when the\n'
            '                page starts: the words while they are left out and the words\n'
            '                while they are shown, each with {n}, the number of rows of\n'
            '                the table that hold such a value, then the button that shows\n'
            '                them and the one that leaves them out again\n'
            '\n',
        ),
        (
            'that was read wrongly shows the wrong rows without saying so.\n'
            '"""\n',
            'that was read wrongly shows the wrong rows without saying so.\n'
            '\n'
            'The introduction of a table is its cell about; what is longer than a reader\n'
            'takes in at a glance stands in the column how_to_read of report_tables.tsv\n'
            '(none, or no such column: nothing), which the page folds away.\n'
            '"""\n',
        ),
        (
            '# The kinds of control that start on every row and take no number: a list\n'
            '# of ticks and a text box.\n'
            'OPEN_KINDS = ("ticks", "contains")\n'
            '# The rules of a table shown as a browser: single rules, and rules with a\n',
            '# The kinds of control that take no number: a list of ticks and a text box.\n'
            'OPEN_KINDS = ("ticks", "contains")\n'
            '# A list of ticks may start with some of its values not ticked.\n'
            'WITHOUT = "without"\n'
            'HOW_TO_READ = "how_to_read"\n'
            '# The rules of a table shown as a browser: single rules, and rules with a\n',
        ),
        (
            '                 "tier_from", "rows_only")\n',
            '                 "tier_from", "rows_only", "left_out")\n',
        ),
        (
            '                  "transcript_fields", "none_shown", "links", "not_given")\n',
            '                  "transcript_fields", "none_shown", "links", "not_given",\n'
            '                  "clear_triage", "clear_triage_sure")\n',
        ),
        (
            '        tier = {"service": service, "label": label}\n'
            '    rows_only = []\n',
            '        tier = {"service": service, "label": label}\n'
            '    left_out = None\n'
            '    if "left_out" in rules:\n'
            '        control, hidden, shown, show, hide = parts("left_out", rules["left_out"], 5)\n'
            '        if not NAME.match(control) or "{n}" not in hidden or "{n}" not in shown:\n'
            '            raise ConfigError(f"{where}, left_out: CONTROL; words with {{n}}; words with "\n'
            '                              f"{{n}}; button; button, not {rules[\'left_out\']!r}")\n'
            '        left_out = {"control": control, "hidden": hidden, "shown": shown,\n'
            '                    "show": show, "hide": hide}\n'
            '    rows_only = []\n',
        ),
        (
            '            "rows_only": rows_only}\n',
            '            "rows_only": rows_only, "left_out": left_out}\n',
        ),
        (
            '                filters[column] = dict(filt)\n'
            '        elif control["start"] != ANY:\n',
            '                filters[column] = dict(filt)\n'
            '        elif control["kind"] == "ticks" and control["start"] != ANY:\n'
            '            filters[control["column"]] = dict(\n'
            '                {"kind": "not_in", "values": list(control["start"])},\n'
            '                **({"split": control["split"]} if control.get("split") else {}))\n'
            '        elif control["start"] != ANY:\n',
        ),
        (
            '                "kinds": kinds, "about": r["about"], "pages": pages,\n'
            '                "key": [k.strip() for k in r["key_columns"].split("|")],\n',
            '                "kinds": kinds, "about": r["about"], "pages": pages,\n'
            '                "how_to_read": None if (r.get(HOW_TO_READ) or NONE).strip() == NONE\n'
            '                else r[HOW_TO_READ].strip(),\n'
            '                "key": [k.strip() for k in r["key_columns"].split("|")],\n',
        ),
        (
            '                # A list of ticks and a text box start on every row. A list\n'
            '                # of ticks may read cells of several terms: `split TEXT`\n'
            '                # names what joins them.\n',
            '                # A text box starts on every row; a list of ticks does too,\n'
            '                # or with some of its values not ticked (`without VALUE |\n'
            '                # VALUE`). A list of ticks may read cells of several terms:\n'
            '                # `split TEXT` names what joins them.\n',
        ),
        (
            '                if r["start"] != ANY or (r["value"].strip() != NONE and not split):\n',
            '                start, (first, _space, rest) = r["start"].strip(), r["start"].strip().partition(" ")\n'
            '                off = [v.strip() for v in rest.split("|")] \\\n'
            '                    if r["kind"] == "ticks" and first == WITHOUT and rest.strip() else []\n'
            '                if (start != ANY and not (off and all(off))) \\\n'
            '                        or (r["value"].strip() != NONE and not split):\n',
        ),
        (
            '                                      f"starts on {ANY}; its value is {NONE}"\n',
            '                                      f"starts on {ANY}"\n'
            '                                      + (f" or on {WITHOUT} VALUE | VALUE" if r["kind"] == "ticks" else "")\n'
            '                                      + f"; its value is {NONE}"\n',
        ),
        (
            '                                    "start": ANY, "about": r["about"]}\n',
            '                                    "start": off or ANY, "about": r["about"]}\n',
        ),
        (
            '                                  f"final report")\n'
            '        if browser["tier"] and not form["blocks"]:\n',
            '                                  f"final report")\n'
            '        left = browser["left_out"]\n'
            '        if left and not any(c["name"] == left["control"] and c["kind"] == "ticks"\n'
            '                            and c["start"] != ANY for c in form["controls"]):\n'
            '            raise ConfigError(f"{where}: left_out: {left[\'control\']} is not a list of ticks "\n'
            '                              f"that starts with a value not ticked")\n'
            '        if browser["tier"] and not form["blocks"]:\n',
        ),
    ],
    'bin/report_builder/templates/index.html.j2': [
        (
            '        <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if events %}\n',
            '        <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if table.how_to_read %}\n'
            '        <details class="cr-key cr-how" data-key="how">\n'
            '          <summary>{{ how_titles[0] if loop.first else how_titles[1] }}</summary>\n'
            '          <p class="cr-key-body">{{ table.how_to_read }}</p>\n'
            '        </details>\n'
            '{%- endif %}\n'
            '{%- if events %}\n',
        ),
    ],
    'tests/test_igv_variant_pages.py': [
        (
            '        check("2 the starting view of the repository\'s table is every row, on the panel "\n'
            '              "first and then by gene",\n'
            '              spec["default_filters"] == {}\n',
            '        check("2 the starting view of the repository\'s table is the rows on the panel, by gene; "\n'
            '              "the rows off it are named by a row of the page rules, so that each of them gets "\n'
            '              "a page as well, after those",\n'
            '              spec["default_filters"] == {"on_panel": {"kind": "not_in", "values": ["no"]}}\n'
            '              and [report_config.parse_filter(r["rows"]) for r in report_config.read_asset(\n'
            '                  REPO / "assets" / "report_page_rules.tsv", ["table", "rows", "about"])\n'
            '                  if r["table"] == TABLE] == [{"on_panel": {"kind": "in", "values": ["no"]}}]\n',
        ),
    ],
    'tests/test_report_browser.py': [
        (
            '        page.click("details.cr-key >> nth=0 >> summary")\n',
            '        page.click("details.cr-key:not(.cr-how) >> nth=0 >> summary")\n',
        ),
        (
            '        page.evaluate("() => document.querySelectorAll(\'details.cr-key\').forEach(d => { d.open = true; })")\n',
            '        page.evaluate("() => document.querySelectorAll(\'details.cr-key:not(.cr-how)\').forEach(d => { d.open = true; })")\n',
        ),
        (
            '            "details.cr-key", "els => els.map(e => [e.getAttribute(\'data-key\'), "\n',
            '            "details.cr-key:not(.cr-how)", "els => els.map(e => [e.getAttribute(\'data-key\'), "\n',
        ),
    ],
    'tests/test_report_browser_tabs.py': [
        (
            '            if is_events(table) or not controls:\n',
            '            # the controls of a browser are held by test_report_browser_variants.py\n'
            '            if is_events(table) or is_browser(table) or not controls:\n',
        ),
    ],
    'tests/test_report_browser_variants.py': [
        (
            '  1. its tab is opened                      every row of the table is shown,\n',
            '  1. its tab is opened                      the rows of the starting state are\n'
            '                                            shown, the list reaches the lower\n'
            '                                            edge of the window, and the line of\n'
            '                                            the counter says how many rows the\n'
            '                                            state leaves out and shows them at a\n'
            '                                            click;\n',
        ),
        (
            '     "Clear included"                       none; the excluded rows stay\n'
            ' 15. the final report in the page, the      cell for cell what the command\n',
            '     "Clear included"                       none; the excluded rows stay\n'
            '     "Clear all triage"                     asks once; then no included row,\n'
            '                                            no excluded one, no reason and no\n'
            '                                            tier of the tab is left\n'
            ' 15. the final report in the page, the      cell for cell what the command\n',
        ),
        (
            "             label: box.querySelector('.vb-control-label').textContent,\n"
            "             ticks: Array.from(box.querySelectorAll('.vb-tick')).map(t =>\n",
            "             label: box.querySelector('.vb-control-label').textContent,\n"
            "             show: Array.from(box.querySelectorAll('button[data-show]')).map(b => [b.textContent, b.classList.contains('active')]),\n"
            "             ticks: Array.from(box.querySelectorAll('.vb-tick')).map(t =>\n",
        ),
        (
            "             [s.getAttribute('data-service'), s.getAttribute('data-state')]) };\n"
            '}"""\n'
            '\n'
            'OPENED_CELLS = """(id) => {\n',
            "             [s.getAttribute('data-service'), s.getAttribute('data-state')]) };\n"
            '}"""\n'
            '\n'
            'LEFT_OUT = """(id) => {\n'
            '  const e = document.querySelector(\'.rt[data-table="\' + id + \'"] .vb-left-out\');\n'
            '  if (!e) { return null; }\n'
            "  const b = e.querySelector('button');\n"
            "  return { text: e.firstChild.textContent.trim(), button: b ? b.textContent : null, out: e.getAttribute('data-left-out') };\n"
            '}"""\n'
            '\n'
            '# Where the list of cards and the opened row stand in the window.\n'
            'PLACES = """(id) => {\n'
            '  const root = document.querySelector(\'.rt[data-table="\' + id + \'"]\');\n'
            '  const box = q => { const r = root.querySelector(q).getBoundingClientRect();\n'
            '                     return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, height: r.height }; };\n'
            "  const d = root.querySelector('.vb-detail');\n"
            "  return { list: box('.vb-scroll'), detail: d.hidden ? null : box('.vb-detail'), window: window.innerHeight,\n"
            '           scrolled: window.pageYOffset };\n'
            '}"""\n'
            '\n'
            '# How many lines each introduction takes, and what is folded under it.\n'
            'INTRODUCTIONS = """() => Array.from(document.querySelectorAll(\'.cr-tab\')).map(tab => {\n'
            '  const hidden = tab.hidden; tab.hidden = false;\n'
            "  tab.querySelectorAll('details[data-folded]').forEach(d => { d.open = true; });\n"
            "  const out = Array.from(tab.querySelectorAll('section.cr-table')).map(s => {\n"
            "    const a = s.querySelector('.cr-about'), h = s.querySelector('details.cr-how');\n"
            '    return { id: s.id, lines: Math.round(a.getBoundingClientRect().height / parseFloat(getComputedStyle(a).lineHeight)),\n'
            "             folded: h ? [h.open, h.querySelector('summary').textContent, h.querySelector('p').textContent] : null }; });\n"
            '  tab.hidden = hidden;\n'
            "  return [tab.getAttribute('data-tab'), out];\n"
            '})"""\n'
            '\n'
            'OPENED_CELLS = """(id) => {\n',
        ),
        (
            '\n'
            '        page.goto(Path(report).as_uri() + "/index.html")\n'
            '        opened()\n'
            '\n',
            '\n'
            '        asked = []\n'
            '        page.on("dialog", lambda d: (asked.append(d.message), d.accept()))\n'
            '\n'
            '        page.goto(Path(report).as_uri() + "/index.html")\n'
            '        opened()\n'
            '        seen["introductions"] = page.evaluate(INTRODUCTIONS)\n'
            '\n',
        ),
        (
            '            e["cards"] = page.evaluate(CARDS, tid)\n'
            '\n',
            '            e["cards"] = page.evaluate(CARDS, tid)\n'
            '            e["left_out"] = [page.evaluate(LEFT_OUT, tid)]\n'
            '            e["places"] = page.evaluate(PLACES, tid)\n'
            '\n'
            '            def reset():\n'
            '                if page.is_enabled(sel(tid, \'[data-act="reset"]\')):\n'
            '                    page.click(sel(tid, \'[data-act="reset"]\'))\n'
            '\n'
            '            def ticked(name):\n'
            '                """The first tick of a list that is set."""\n'
            '                return sel(tid, f\'.vb-ticks[data-control="{name}"] input:checked >> nth=0\')\n'
            '\n'
            '            # ---- 2b: the show buttons ----\n'
            '            e["shows"] = []\n'
            '            for index in range(mine["shows"]):\n'
            '                page.click(sel(tid, f\'.vb-panel button[data-show="{index}"]\'))\n'
            '                e["shows"].append(state(tid))\n'
            '            reset()\n'
            '\n',
        ),
        (
            '            for name in mine["ticks"]:\n'
            '                first = sel(tid, f\'.vb-ticks[data-control="{name}"] input >> nth=0\')\n'
            '                value = page.get_attribute(first, "data-value")\n'
            '                page.uncheck(first)\n',
            '            for name in mine["ticks"]:\n'
            '                value = page.get_attribute(ticked(name), "data-value")\n'
            '                first = sel(tid, f\'.vb-ticks[data-control="{name}"] input[data-value={json.dumps(value)}]\')\n'
            '                page.uncheck(first)\n',
        ),
        (
            '                e["ticks"][name] = {"value": value, "one": one, "none": none, "all": state(tid)}\n'
            '\n',
            '                e["ticks"][name] = {"value": value, "one": one, "none": none, "all": state(tid)}\n'
            '                reset()\n'
            '\n',
        ),
        (
            '            if name:\n'
            '                first = sel(tid, f\'.vb-ticks[data-control="{name}"] input >> nth=0\')\n'
            '                value = page.get_attribute(first, "data-value")\n'
            '                page.uncheck(first)\n'
            '            page.fill(sel(tid, f\'input[data-control="{mine["both"]["number"][0]}"]\'), mine["both"]["number"][1])\n',
            '            if name:\n'
            '                value = page.get_attribute(ticked(name), "data-value")\n'
            '                page.uncheck(ticked(name))\n'
            '            page.fill(sel(tid, f\'input[data-control="{mine["both"]["number"][0]}"]\'), mine["both"]["number"][1])\n',
        ),
        (
            '\n'
            '            # ---- 8: every row opened ----\n',
            '\n'
            '            # ---- 7b: the rows the page starts without, shown by one click ----\n'
            '            if e["left_out"][0]:\n'
            '                page.click(sel(tid, \'[data-act="left-out"]\'))\n'
            '                e["left_out"] += [state(tid), page.evaluate(LEFT_OUT, tid)]\n'
            '                page.click(sel(tid, \'[data-act="left-out"]\'))\n'
            '                e["left_out"] += [state(tid), page.evaluate(LEFT_OUT, tid)]\n'
            '                page.click(sel(tid, \'[data-act="left-out"]\'))\n'
            '                page.wait_for_timeout(150)\n'
            '\n'
            '            # ---- 8: every row opened ----\n',
        ),
        (
            '            for at, key in enumerate(mine["rows"]):\n',
            '            for at, key in enumerate(mine["every"]):\n',
        ),
        (
            '                    one["copied"] = enabled[0]\n'
            '                e["opened"][key] = one\n',
            '                    one["copied"] = enabled[0]\n'
            '                if at == 0:\n'
            '                    e["beside"] = page.evaluate(PLACES, tid)\n'
            '                    page.set_viewport_size({"width": 1200, "height": 1000})\n'
            '                    page.wait_for_timeout(200)\n'
            '                    e["below"] = page.evaluate(PLACES, tid)\n'
            '                    page.set_viewport_size({"width": 1700, "height": 1000})\n'
            '                    page.wait_for_timeout(200)\n'
            '                e["opened"][key] = one\n',
        ),
        (
            '            e["closed"] = page.evaluate(DETAIL, tid) is None\n'
            '            to_row(tid, 0)\n',
            '            e["closed"] = page.evaluate(DETAIL, tid) is None\n'
            '            reset()\n'
            '            page.wait_for_timeout(150)\n'
            '            to_row(tid, 0)\n',
        ),
        (
            '            first = sel(tid, f\'.vb-ticks[data-control="{name}"] input >> nth=0\')\n'
            '            page.uncheck(first)\n',
            '            page.uncheck(ticked(name))\n',
        ),
        (
            '            page.wait_for_timeout(200)\n'
            '            # what is saved: the first row included with a tier, the second excluded\n'
            '            # with a reason, a third included without a word of the reader\n'
            '            if cards(tid)[a]["excluded"]:\n'
            '                page.click(card(tid, a, \'[data-act="exclude"]\'))\n'
            '            page.check(card(tid, a, "input.rt-box"))\n',
            '            page.wait_for_timeout(200)\n'
            '            # "Clear all triage": after one question no row of the tab is included or\n'
            '            # excluded, and no reason and no tier is left; what other tabs hold stays\n'
            '            if not cards(tid)[b]["included"]:\n'
            '                page.check(card(tid, b, "input.rt-box"))\n'
            '            if not cards(tid)[a]["excluded"]:\n'
            '                page.click(card(tid, a, \'[data-act="exclude"]\'))\n'
            '            page.wait_for_timeout(300)\n'
            '            held = "(t) => { const s = window.REPORT_PAGE.selection().toJSON({}); " \\\n'
            '                   "return [(s.tables[t] || []).length, ((s.excluded || {})[t] || []).length, " \\\n'
            '                   "Object.keys((s.tiers || {})[t] || {}).length]; }"\n'
            '            others = "(t) => { const s = window.REPORT_PAGE.selection(); return Object.keys(s.tables)" \\\n'
            '                     ".filter(n => n !== t).map(n => s.count(n)).reduce((x, y) => x + y, 0); }"\n'
            '            t["before_clear"] = [page.evaluate(held, tid), page.evaluate(others, tid)]\n'
            '            asked.clear()\n'
            '            page.click(sel(tid, \'[data-act="clear-triage"]\'))\n'
            '            page.wait_for_timeout(200)\n'
            '            t["clear_all"] = {"asked": list(asked), "held": page.evaluate(held, tid),\n'
            '                              "others": page.evaluate(others, tid), "state": state(tid),\n'
            '                              "off": page.is_disabled(sel(tid, \'[data-act="clear-triage"]\'))}\n'
            '            # what is saved: the first row included with a tier, the second excluded\n'
            '            # with a reason, a third included without a word of the reader\n'
            '            page.check(card(tid, a, "input.rt-box"))\n',
        ),
        (
            '        first = sel(tid, f\'.vb-ticks[data-control="{mine["tick"]}"] input >> nth=0\')\n',
            '        first = sel(tid, f\'.vb-control .vb-ticks[data-control="{mine["tick"]}"] label:nth-child(1) input\')\n',
        ),
        (
            '        key = page.get_attribute(sel(tid, "tr.vb-card >> nth=2"), "data-key")\n',
            '        # a card a reader sees whole: the cards drawn above the view are not clicked\n'
            '        key = page.evaluate("""(id) => {\n'
            '          const root = document.querySelector(\'.rt[data-table="\' + id + \'"]\');\n'
            "          const top = root.querySelector('.vb-scroll').getBoundingClientRect().top;\n"
            "          return Array.from(root.querySelectorAll('tr.vb-card'))\n"
            '            .find(e => e.getBoundingClientRect().top >= top).getAttribute(\'data-key\'); }""", tid)\n',
        ),
        (
            '    import final_report\n'
            '    import table_view\n',
            '    import final_report\n'
            '    import report_config\n'
            '    import table_view\n',
        ),
        (
            '\n'
            '        def typed_filter(table, name, number):\n',
            '\n'
            '        def starts(c):\n'
            '            """The filter a control sets when the page starts."""\n'
            '            return report_config.control_filters([c])\n'
            '\n'
            '        def typed_filter(table, name, number):\n',
        ),
        (
            '            for c in form["controls"]:\n'
            '                cells = store[tid][c["column"]]\n',
            '            for c in form["controls"]:\n'
            '                if c["kind"] == "show":\n'
            '                    continue\n'
            '                cells = store[tid][c["column"]]\n',
        ),
        (
            '                                   if s["sort"] == table["default_sort"]),\n'
            '                "rows": start, "blocks": bool(table.get("blocks"))})\n',
            '                                   if s["sort"] == table["default_sort"]),\n'
            '                "shows": sum(len(c["buttons"]) for c in form["controls"] if c["kind"] == "show"),\n'
            '                "every": keys_of(table, {}, table["default_sort"]),\n'
            '                "rows": start, "blocks": bool(table.get("blocks"))})\n',
        ),
        (
            '            big["key"] + [c["column"] for c in big_form["controls"]]\n',
            '            big["key"] + [n for c in big_form["controls"]\n'
            '                          for n in ([c["column"]] if c["kind"] != "show"\n'
            '                                    else [n for b in c["buttons"] for n in b["filters"]])]\n',
        ),
        (
            '            check(f"1 {tid}: every row of the table is shown, none included, none excluded, and Reset has "\n'
            '                  f"nothing to do",\n'
            '                  got["start"]["total"] == table["rows"] and got["start"]["counter"].endswith("; 0 included")\n',
            '            check(f"1 {tid}: the rows of the starting state are shown, none included, none excluded, and Reset "\n'
            '                  f"has nothing to do",\n'
            '                  got["start"]["total"] == table["default_rows"] and got["start"]["counter"].endswith("; 0 included")\n',
        ),
        (
            '                ticks = panel[c["name"]]["ticks"]\n'
            '                check(f"2 {tid}, {c[\'name\']}: a tick for each value of the column with the number of rows that "\n'
            '                      f"carry it, every one ticked",\n',
            '                ticks = panel[c["name"]]["ticks"]\n'
            '                off = [] if c["start"] == "any" else c["start"]\n'
            '                check(f"2 {tid}, {c[\'name\']}: a tick for each value of the column with the number of rows that "\n'
            '                      f"carry it, every one ticked but those the asset table starts without",\n',
        ),
        (
            '                      and all(on for _v, _n, on in ticks), f"{ticks[:4]} for {sorted(counts.items())[:4]}")\n',
            '                      and all(on == (v not in off) for v, _n, on in ticks),\n'
            '                      f"{ticks[:4]} for {sorted(counts.items())[:4]}")\n',
        ),
        (
            '\n'
            '            # ---- 3 ----------------------------------------------------------------\n',
            '\n'
            '            shows = [c for c in form["controls"] if c["kind"] == "show"]\n'
            '            for c in shows:\n'
            '                check(f"2 {tid}, {c[\'name\']}: its buttons, the one the page starts on marked",\n'
            '                      panel[c["name"]]["show"] == [[b["label"], b["start"]] for b in c["buttons"]],\n'
            '                      str(panel[c["name"]]["show"]))\n'
            '                for button, shown_state in zip(c["buttons"], got["shows"]):\n'
            '                    view_checks(f"2 {tid}, {c[\'name\']}: the button {button[\'label\']!r}", table, shown_state,\n'
            '                                dict(start_filters, **button["filters"]), start_sort)\n'
            '                check(f"2 {tid}, {c[\'name\']}: (a button leaves rows out and keeps some)",\n'
            '                      any(0 < s["total"] < table["rows"] for s in got["shows"]))\n'
            '\n'
            '            # ---- 1b: the rows the page starts without -------------------------------\n'
            '            rule = browser["left_out"]\n'
            '            check(f"1 {tid}: the line of the counter speaks of rows left out only where the form says so",\n'
            '                  bool(rule) == bool(got["left_out"][0]), str(got["left_out"][:1]))\n'
            '            if rule:\n'
            '                c = control(table, rule["control"])\n'
            '                n = sum(cell in c["start"] for cell in cells[c["column"]])\n'
            '                hidden = {"text": filled(rule["hidden"], {"n": n}), "button": rule["show"], "out": "yes"}\n'
            '                visible = {"text": filled(rule["shown"], {"n": n}), "button": rule["hide"], "out": "no"}\n'
            '                check(f"1 {tid}: it says how many rows the starting state leaves out (more than none here), with "\n'
            '                      f"the button that shows them", n > 0 and got["left_out"][0] == hidden, str(got["left_out"][0]))\n'
            '                every = {k: v for k, v in start_filters.items() if k != c["column"]}\n'
            '                view_checks(f"1 {tid}: one click shows them", table, got["left_out"][1], every, start_sort)\n'
            '                check(f"1 {tid}: the line then says so", got["left_out"][2] == visible, str(got["left_out"][2]))\n'
            '                view_checks(f"1 {tid}: the next click leaves them out again", table, got["left_out"][3], start_filters,\n'
            '                            start_sort)\n'
            '                check(f"1 {tid}: and the line says that", got["left_out"][4] == hidden, str(got["left_out"][4]))\n'
            '\n'
            '            # ---- 1c: the height of the window, beside and below ----------------------\n'
            '            at = got["places"]\n'
            '            check(f"1 {tid}: the list of cards reaches from its place to the lower edge of the window",\n'
            '                  at["scrolled"] == 0 and 0 <= at["window"] - at["list"]["bottom"] <= 20, str(at))\n'
            '            at = got["beside"]\n'
            '            check(f"8 {tid}: on a wide window the opened row stands beside the cards, as high as they are",\n'
            '                  at["detail"]["left"] >= at["list"]["right"] and abs(at["detail"]["top"] - at["list"]["top"]) < 1\n'
            '                  and abs(at["detail"]["height"] - at["list"]["height"]) < 1, str(at))\n'
            '            at = got["below"]\n'
            '            check(f"8 {tid}: on a narrow window it stands below them, and both together take that height",\n'
            '                  at["detail"]["top"] >= at["list"]["bottom"] and abs(at["detail"]["left"] - at["list"]["left"]) < 1\n'
            '                  and at["list"]["height"] > 150 and at["detail"]["height"] > at["list"]["height"]\n'
            '                  and abs(at["detail"]["bottom"] - at["list"]["top"]\n'
            '                          - max(0.6 * at["window"], at["window"] - at["list"]["top"] - at["scrolled"] - 12)) < 3,\n'
            '                  str(at))\n'
            '\n'
            '            # ---- 3 ----------------------------------------------------------------\n',
        ),
        (
            '                every = [v for v, _n, _on in panel[name]["ticks"]]\n'
            '                view_checks(f"3 {tid}, {name}: {e[\'value\']!r} unticked", table, e["one"],\n'
            '                            unticked(table, name, [e["value"]]), start_sort)\n',
            '                every = [v for v, _n, _on in panel[name]["ticks"]]\n'
            '                off = [v for v, _n, on in panel[name]["ticks"] if not on or v == e["value"]]\n'
            '                start_of = starts(control(table, name))\n'
            '                view_checks(f"3 {tid}, {name}: {e[\'value\']!r} unticked", table, e["one"],\n'
            '                            dict(start_filters, **unticked(table, name, off)), start_sort)\n',
        ),
        (
            '                view_checks(f"3 {tid}, {name}: none ticked", table, e["none"], unticked(table, name, every),\n'
            '                            start_sort)\n',
            '                view_checks(f"3 {tid}, {name}: none ticked", table, e["none"],\n'
            '                            dict(start_filters, **unticked(table, name, every)), start_sort)\n',
        ),
        (
            '                view_checks(f"3 {tid}, {name}: all ticked again", table, e["all"], start_filters, start_sort)\n',
            '                view_checks(f"3 {tid}, {name}: all ticked", table, e["all"],\n'
            '                            {k: v for k, v in start_filters.items() if k not in start_of}, start_sort)\n',
        ),
        (
            '                            {c["column"]: {"kind": "contains", "text": text}}, start_sort)\n',
            '                            dict(start_filters, **{c["column"]: {"kind": "contains", "text": text}}), start_sort)\n',
        ),
        (
            '                view_checks(f"4 {tid}, {name}: {typed} typed", table, e["typed"], typed_filter(table, name, typed),\n'
            '                            start_sort)\n',
            '                view_checks(f"4 {tid}, {name}: {typed} typed", table, e["typed"],\n'
            '                            dict(start_filters, **typed_filter(table, name, typed)), start_sort)\n',
        ),
        (
            '                            typed_filter(table, name, quick), start_sort)\n',
            '                            dict(start_filters, **typed_filter(table, name, quick)), start_sort)\n',
        ),
        (
            '            both = dict(typed_filter(table, mine["both"]["number"][0], mine["both"]["number"][1]))\n',
            '            both = dict(start_filters, **typed_filter(table, mine["both"]["number"][0], mine["both"]["number"][1]))\n',
        ),
        (
            '            check(f"5 {tid}: Reset ticks every value again and empties every box",\n',
            '            check(f"5 {tid}: Reset sets every list of ticks as the page started and empties every box",\n',
        ),
        (
            '                  and all(on for p in got["reset_panel"] for _v, _n, on in p["ticks"])\n',
            '                  and [p["ticks"] for p in got["reset_panel"]] == [p["ticks"] for p in got["panel"]]\n',
        ),
        (
            '            for key in mine["rows"]:\n',
            '            for key in mine["every"]:\n',
        ),
        (
            '            first = got["opened"][mine["rows"][0]]\n',
            '            first = got["opened"][mine["every"][0]]\n',
        ),
        (
            '            under = keys_of(table, unticked(table, name, [value]), start_sort)\n',
            '            under = keys_of(table, dict(start_filters, **unticked(table, name, [value])), start_sort)\n',
        ),
        (
            '                  and t["cleared"]["out"] == t["all_shown"]["out"], str(t["cleared"]["out"]))\n'
            '\n',
            '                  and t["cleared"]["out"] == t["all_shown"]["out"], str(t["cleared"]["out"]))\n'
            '            one, (before, elsewhere) = t["clear_all"], t["before_clear"]\n'
            '            check(f"14 {tid}: (before Clear all triage the tab holds an included row, an excluded one and tiers)",\n'
            '                  all(n > 0 for n in before), str(before))\n'
            '            check(f"14 {tid}: Clear all triage asks once, with the numbers, then no row of the tab is included or "\n'
            '                  f"excluded and no reason and no tier is left; the button is off, the rows shown stay",\n'
            '                  len(one["asked"]) == 1 and one["asked"][0].startswith(labels["clear_triage_sure"].split("{")[0])\n'
            '                  and str(before[0]) in one["asked"][0] and str(before[1]) in one["asked"][0]\n'
            '                  and one["held"] == [0, 0, 0] and one["off"] is True\n'
            '                  and one["state"]["counter"].endswith("; 0 included")\n'
            '                  and one["state"]["excluded"] == filled(labels["excluded_count"], {"n": 0})\n'
            '                  and one["state"]["total"] == table["default_rows"], str(one)[:400])\n'
            '            check(f"14 {tid}: what the other tabs hold stays", one["others"] == elsewhere,\n'
            '                  f"{one[\'others\']} for {elsewhere}")\n'
            '\n'
            '        # ---- the introductions -------------------------------------------------------\n'
            '        on_variants = {t["tab"] for t in shown}\n'
            '        long = [f"{tab}, {s[\'id\']}: {s[\'lines\']} lines" for tab, sections in seen["introductions"]\n'
            '                for s in sections if s["lines"] > (2 if tab in on_variants else 3)]\n'
            '        check("the introduction of a table is no longer than three lines of the page, two on the tabs of the "\n'
            '              "variants", not long and sum(len(s) for _t, s in seen["introductions"]) > 10, "; ".join(long))\n'
            '        folded = {s["id"]: s["folded"] for _t, sections in seen["introductions"] for s in sections if s["folded"]}\n'
            '        want = {f"table-{t[\'id\']}": t["how_to_read"] for t in manifest["tables"] if t.get("how_to_read")}\n'
            '        check("the rest of it stands under it, folded away, under words of the asset table",\n'
            '              {k: v[2] for k, v in folded.items()} == want and want\n'
            '              and all(v[0] is False and v[1].startswith("How to read this") for v in folded.values())\n'
            '              and all(folded[f"table-{t[\'id\']}"][1] == "How to read this tab" for t in shown),\n'
            '              str(sorted(set(want) ^ set(folded))))\n'
            '\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '        check(f"{where}: key columns are named", table["key"] and all(table["key"]))\n'
            '        if table["pages"]:\n',
            '        check(f"{where}: key columns are named", table["key"] and all(table["key"]))\n'
            '        # The page shows about 147 letters on a line of an introduction\n'
            '        # (tests/test_report_browser_variants.py counts the lines in the page).\n'
            '        most = 290 if cfg.form_of(table["id"])["shape"] == "browser" else 400\n'
            '        check(f"{where}: its introduction is short, {most} letters at most; the rest stands in how_to_read",\n'
            '              len(table["about"]) <= most, str(len(table["about"])))\n'
            '        if table["pages"]:\n',
        ),
    ],
    'tests/test_report_variant_browser.py': [
        (
            '        check(f"3 {tid}: every control starts on any: the page opens on every row of the table",\n'
            '              all(c["start"] == "any" for c in controls if c["kind"] != "show")\n'
            '              and tables[tid]["default_filters"] == {},\n'
            '              str(tables[tid]["default_filters"]))\n',
            '        started = {c["name"]: c["start"] for c in controls if c["kind"] != "show" and c["start"] != "any"}\n'
            '        left = browser["left_out"]\n'
            '        check(f"3 {tid}: every typed number and every text starts on any; a list of ticks that starts with a value "\n'
            '              f"not ticked is the one the line of the counter speaks of, and it is the whole starting view",\n'
            '              all(isinstance(value, list) for value in started.values())\n'
            '              and list(started) == ([left["control"]] if left else [])\n'
            '              and tables[tid]["default_filters"] == report_config.control_filters(controls),\n'
            '              f"{started} {tables[tid][\'default_filters\']}")\n',
        ),
        (
            '              refused("forms", lambda lines: lines) == "")\n'
            '        for label, file, change, want in (\n',
            '              refused("forms", lambda lines: lines) == "")\n'
            '        left_table = next(t for t in browsers if cfg.form_of(t)["browser"]["left_out"])\n'
            '        left_rule = cfg.form_of(left_table)["browser"]["left_out"]\n'
            '\n'
            '        def tick_start(text):\n'
            '            """Another start for the list of ticks the line of the counter speaks of."""\n'
            '            def change(lines):\n'
            '                out = []\n'
            '                for ln in lines:\n'
            '                    cells = ln.split("\\t")\n'
            '                    if cells[:2] == [left_table, left_rule["control"]]:\n'
            '                        cells[7] = text\n'
            '                    out.append("\\t".join(cells))\n'
            '                return out\n'
            '            return change\n'
            '        for label, file, change, want in (\n'
            '                ("a list of ticks that starts without a value, and a starting view that does not say so",\n'
            '                 "form_controls", tick_start("without yes"), "would not start on the starting view"),\n'
            '                ("a list of ticks whose start is neither any nor without values", "form_controls",\n'
            '                 tick_start("yes"), "starts on any or on without VALUE"),\n'
            '                ("a list of ticks that starts without nothing", "form_controls", tick_start("without"),\n'
            '                 "starts on any or on without VALUE"),\n'
            '                ("a line on rows left out by a control that leaves none out", "forms",\n'
            '                 with_rule("left_out", "min_callers; {n} out; {n} in; show; hide", left_table),\n'
            '                 "is not a list of ticks that starts with a value not ticked"),\n'
            '                ("a line on rows left out without their number", "forms",\n'
            '                 with_rule("left_out", left_rule["control"] + "; out; {n} in; show; hide", left_table),\n'
            '                 "words with {n}"),\n',
        ),
        (
            '            controls = form["controls"]\n',
            '            # the show buttons read no column of their own: the browser test\n'
            '            # presses each of them\n'
            '            controls = [c for c in form["controls"] if c["kind"] != "show"]\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_tabs_starting_state_v1', '.varianttabsstartingstate.bak', EDITS))
