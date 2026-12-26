#!/usr/bin/env python3
"""
apply_variant_browser_engine.py

The logic the browser of the two variant tabs needs, in the engine of the
page (report_engine.js) and in its twins in Python (table_view.py,
final_report.py). The twins are changed together so that the page and the
final report without a browser stay one rule.

  1. A filter that leaves values out may read a cell of several terms. With
     `split` it names the text that joins them, and a cell is kept when one
     of its terms is not among the values left out. Without `split` it is
     the filter it was.
  2. Two kinds of control. A list of ticks sets a filter that leaves out
     the values that are not ticked; a text box sets a filter on text the
     cell contains. Both read back from the filters like every other
     control, so "reset", the values in force and a saved view work as
     before. controlText / control_text says one control in words; the
     values in force of the page and of the final report use it.
  3. A sort that is one of the named sorts of a form (form.browser.sorts)
     is said by its name.
  4. The selection holds, beside the included rows, the rows the reader
     reviewed and does not report, each with its cells and the reason, and
     a tier per row. Both are optional parts of the same file: a selection
     without them reads and writes as it did. A row is in one state:
     including it ends its exclusion and excluding it ends its inclusion.
  5. The final report of a table lists its excluded rows after its included
     rows, each with the reason, and gives each included row its tier where
     one is set. A table with excluded rows only has a section too.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/js/report_engine.js': [
        (
            '      for (i = 0; i < this.values.length; i++) {\n'
            '        pass[i] = (this.values[i] in wanted) === (filter.kind === "in") ? 1 : 0;\n'
            '      }\n',
            '      /* A filter that leaves values out may read a cell of several terms,\n'
            '       * joined by the text it names (split): the cell is kept when one of\n'
            '       * its terms is not among the values left out. */\n'
            '      var split = filter.kind === "not_in" && filter.split ? String(filter.split) : "";\n'
            '      for (i = 0; i < this.values.length; i++) {\n'
            '        if (split) {\n'
            '          pass[i] = this.values[i].split(split).some(function (term) { return !(term in wanted); }) ? 1 : 0;\n'
            '        } else {\n'
            '          pass[i] = (this.values[i] in wanted) === (filter.kind === "in") ? 1 : 0;\n'
            '        }\n'
            '      }\n',
        ),
        (
            '  function Table(spec) {\n'
            '    this.id = spec.id;\n',
            '  /* One filter decided for one cell. */\n'
            '  function cellPasses(filter, text) {\n'
            '    return new Column("", [String(text)], null, 1).passes(filter)[0] === 1;\n'
            '  }\n'
            '\n'
            '  function Table(spec) {\n'
            '    this.id = spec.id;\n',
        ),
        (
            '    return f.kind + "|" + f.values.map(String).join("\\u0001");\n'
            '  }\n',
            '    return f.kind + "|" + f.values.map(String).join("\\u0001") +\n'
            '      (f.kind === "not_in" && f.split ? "\\u0002" + f.split : "");\n'
            '  }\n',
        ),
        (
            '      var f = filters[c.column];\n'
            '      out.values[c.name] = null;\n'
            '      if (!f) { return; }\n'
            '      var mine = side(c), other = mine === "min" ? "max" : "min";\n',
            '      var f = filters[c.column];\n'
            '      out.values[c.name] = null;\n'
            '      if (!f) { return; }\n'
            '      if (c.kind === "ticks") {\n'
            '        /* A list of ticks reads the values that are not ticked. */\n'
            '        if (f.kind === "not_in" && (f.split || "") === (c.split || "")) {\n'
            '          out.values[c.name] = f.values.map(String);\n'
            '          accounted[c.column] = true;\n'
            '        }\n'
            '        return;\n'
            '      }\n'
            '      if (c.kind === "contains") {\n'
            '        if (f.kind === "contains") { out.values[c.name] = String(f.text); accounted[c.column] = true; }\n'
            '        return;\n'
            '      }\n'
            '      var mine = side(c), other = mine === "min" ? "max" : "min";\n',
        ),
        (
            '  /* Sets one control in the filters: for the show buttons the index of a\n'
            '   * button, for a lowest or a highest value a number, or null for any. */\n',
            '  /* Sets one control in the filters: for the show buttons the index of a\n'
            '   * button, for a lowest or a highest value a number, for a list of ticks\n'
            '   * the values that are not ticked, for a text box its text; null for any. */\n',
        ),
        (
            '      } else if (value === null) {\n'
            '        delete filters[c.column];\n'
            '      } else {\n'
            '        filters[c.column] = bound(c, value);\n'
            '      }\n',
            '      } else if (value === null) {\n'
            '        delete filters[c.column];\n'
            '      } else if (c.kind === "ticks") {\n'
            '        if (!value.length) { delete filters[c.column]; return; }\n'
            '        filters[c.column] = { kind: "not_in", values: value.map(String) };\n'
            '        if (c.split) { filters[c.column].split = c.split; }\n'
            '      } else if (c.kind === "contains") {\n'
            '        if (String(value) === "") { delete filters[c.column]; return; }\n'
            '        filters[c.column] = { kind: "contains", text: String(value) };\n'
            '      } else {\n'
            '        filters[c.column] = bound(c, value);\n'
            '      }\n',
        ),
        (
            '    if (f.kind === "not_in") { return label + " is not " + f.values.map(shown).join(" or "); }\n',
            '    if (f.kind === "not_in" && f.split) { return label + " has a term other than " + f.values.map(shown).join(" or "); }\n'
            '    if (f.kind === "not_in") { return label + " is not " + f.values.map(shown).join(" or "); }\n',
        ),
        (
            '  /* The values in force, in words: one entry per control, in their order,\n'
            '   * then one for every filter no control accounts for. `form` is the form\n'
            '   * of the table (its controls and its labels), `labels` the labels of\n'
            '   * its columns. */\n'
            '  function describeView(form, filters, labels) {\n'
            '    var read = readControls(form.controls, filters || {}), parts = [];\n'
            '    form.controls.forEach(function (c) {\n'
            '      if (c.kind === "show") {\n'
            '        parts.push(form.labels.show + ": " + (read.show >= 0 ? c.buttons[read.show].label : form.labels.custom));\n'
            '      } else {\n'
            '        parts.push(c.label + " " + (read.values[c.name] === null ? form.labels.any : read.values[c.name]));\n'
            '      }\n'
            '    });\n',
            '  /* One control in words, as `read` reads it back from the filters. */\n'
            '  function controlText(form, c, read) {\n'
            '    if (c.kind === "show") {\n'
            '      return form.labels.show + ": " + (read.show >= 0 ? c.buttons[read.show].label : form.labels.custom);\n'
            '    }\n'
            '    var value = read.values[c.name];\n'
            '    if (value === null) { return c.label + " " + form.labels.any; }\n'
            '    if (c.kind === "ticks") { return c.label + " " + form.labels.without + " " + value.join(", "); }\n'
            '    if (c.kind === "contains") { return c.label + " \\u201c" + value + "\\u201d"; }\n'
            '    return c.label + " " + value;\n'
            '  }\n'
            '\n'
            '  /* The values in force, in words: one entry per control, in their order,\n'
            '   * then one for every filter no control accounts for. `form` is the form\n'
            '   * of the table (its controls and its labels), `labels` the labels of\n'
            '   * its columns. */\n'
            '  function describeView(form, filters, labels) {\n'
            '    var read = readControls(form.controls, filters || {}), parts = [];\n'
            '    form.controls.forEach(function (c) { parts.push(controlText(form, c, read)); });\n',
        ),
        (
            '  function describeSort(form, sort, labels) {\n'
            '    return (sort || []).map(function (s) {\n',
            '  function describeSort(form, sort, labels) {\n'
            '    /* A sort that is one of the named sorts of the form is said by its\n'
            '     * name. */\n'
            '    var named = namedSort(form, sort);\n'
            '    if (named >= 0 && (sort || []).length) { return [form.labels.sorted + " " + form.browser.sorts[named].label]; }\n'
            '    return (sort || []).map(function (s) {\n',
        ),
        (
            '  /* The sort in force, in words, one entry per column: the heading of the\n'
            '   * cell that sorts on the column, or the label of the column, and the\n'
            '   * direction. */\n',
            '  /* The place of a sort among the named sorts of a form (form.browser.sorts),\n'
            '   * -1 where it is none of them or the form names none. */\n'
            '  function namedSort(form, sort) {\n'
            '    var menu = (form.browser || {}).sorts || [], wanted = JSON.stringify((sort || []).map(function (s) {\n'
            '      return [s.column, s.dir === "desc" ? "desc" : "asc"];\n'
            '    }));\n'
            '    for (var i = 0; i < menu.length; i++) {\n'
            '      var mine = JSON.stringify(menu[i].sort.map(function (s) { return [s.column, s.dir === "desc" ? "desc" : "asc"]; }));\n'
            '      if (mine === wanted) { return i; }\n'
            '    }\n'
            '    return -1;\n'
            '  }\n'
            '\n'
            '  /* The sort in force, in words, one entry per column: the heading of the\n'
            '   * cell that sorts on the column, or the label of the column, and the\n'
            '   * direction. */\n',
        ),
        (
            '  /* The selection of a case: the keys of the included rows of each table,\n'
            '   * with the cells that go into the final report as they were when the row\n'
            '   * was included. */\n'
            '  function Selection() { this.tables = Object.create(null); }\n',
            '  /* The selection of a case: the keys of the included rows of each table,\n'
            '   * with the cells that go into the final report as they were when the row\n'
            '   * was included. Beside them, where a table has the three states, the\n'
            '   * rows the reader reviewed and does not report (excluded), each with its\n'
            '   * cells and the reason, and the tier the reader gives a row (tiers). A\n'
            '   * row is in one state: including it ends its exclusion, excluding it its\n'
            '   * inclusion. */\n'
            '  function Selection() {\n'
            '    this.tables = Object.create(null);\n'
            '    this.excluded = Object.create(null);\n'
            '    this.tiers = Object.create(null);\n'
            '  }\n',
        ),
        (
            '    if (included) { this.tables[table].set(key, cells || {}); }\n'
            '    else { this.tables[table].delete(key); }\n'
            '  };\n'
            '\n'
            '  Selection.prototype.clear = function (table) {\n'
            '    if (table === undefined) { this.tables = Object.create(null); }\n'
            '    else { delete this.tables[table]; }\n'
            '  };\n',
            '    if (included) {\n'
            '      this.tables[table].set(key, cells || {});\n'
            '      if (this.excluded[table]) { this.excluded[table].delete(key); }\n'
            '    }\n'
            '    else { this.tables[table].delete(key); }\n'
            '  };\n'
            '\n'
            '  Selection.prototype.isExcluded = function (table, key) {\n'
            '    return !!(this.excluded[table] && this.excluded[table].has(key));\n'
            '  };\n'
            '\n'
            '  /* Excludes a row with a reason, or ends its exclusion. */\n'
            '  Selection.prototype.exclude = function (table, key, excluded, cells, reason) {\n'
            '    if (!this.excluded[table]) { this.excluded[table] = new Map(); }\n'
            '    if (excluded) {\n'
            '      this.excluded[table].set(key, { cells: cells || {}, reason: reason === undefined || reason === null ? "" : String(reason) });\n'
            '      if (this.tables[table]) { this.tables[table].delete(key); }\n'
            '    }\n'
            '    else { this.excluded[table].delete(key); }\n'
            '  };\n'
            '\n'
            '  Selection.prototype.reason = function (table, key) {\n'
            '    return this.isExcluded(table, key) ? this.excluded[table].get(key).reason : "";\n'
            '  };\n'
            '\n'
            '  Selection.prototype.setReason = function (table, key, reason) {\n'
            '    if (this.isExcluded(table, key)) { this.excluded[table].get(key).reason = String(reason); }\n'
            '  };\n'
            '\n'
            '  Selection.prototype.excludedKeys = function (table) {\n'
            '    return this.excluded[table] ? Array.from(this.excluded[table].keys()) : [];\n'
            '  };\n'
            '\n'
            '  /* The tier of a row: its text, or undefined where none was ever set. */\n'
            '  Selection.prototype.tier = function (table, key) {\n'
            '    return this.tiers[table] ? this.tiers[table].get(key) : undefined;\n'
            '  };\n'
            '\n'
            '  Selection.prototype.setTier = function (table, key, text) {\n'
            '    if (!this.tiers[table]) { this.tiers[table] = new Map(); }\n'
            '    if (text === null || text === undefined) { this.tiers[table].delete(key); }\n'
            '    else { this.tiers[table].set(key, String(text)); }\n'
            '  };\n'
            '\n'
            '  /* Clears the included rows of a table; without a table, everything. */\n'
            '  Selection.prototype.clear = function (table) {\n'
            '    if (table === undefined) {\n'
            '      this.tables = Object.create(null);\n'
            '      this.excluded = Object.create(null);\n'
            '      this.tiers = Object.create(null);\n'
            '    }\n'
            '    else { delete this.tables[table]; }\n'
            '  };\n',
        ),
        (
            '        return { key: e[0], cells: e[1] };\n'
            '      });\n'
            '    });\n'
            '    return out;\n'
            '  };\n',
            '        return { key: e[0], cells: e[1] };\n'
            '      });\n'
            '    });\n'
            '    /* The excluded rows and the tiers are written where there are some: a\n'
            '     * selection without them is the file it always was. */\n'
            '    var excluded = {}, tiers = {};\n'
            '    Object.keys(this.excluded).sort().forEach(function (t) {\n'
            '      if (!self.excluded[t].size) { return; }\n'
            '      excluded[t] = Array.from(self.excluded[t].entries()).map(function (e) {\n'
            '        return { key: e[0], cells: e[1].cells, reason: e[1].reason };\n'
            '      });\n'
            '    });\n'
            '    Object.keys(this.tiers).sort().forEach(function (t) {\n'
            '      if (!self.tiers[t].size) { return; }\n'
            '      tiers[t] = {};\n'
            '      Array.from(self.tiers[t].keys()).sort().forEach(function (key) { tiers[t][key] = self.tiers[t].get(key); });\n'
            '    });\n'
            '    if (Object.keys(excluded).length) { out.excluded = excluded; }\n'
            '    if (Object.keys(tiers).length) { out.tiers = tiers; }\n'
            '    return out;\n'
            '  };\n',
        ),
        (
            '      data.tables[t].forEach(function (entry) { selection.set(t, entry.key, true, entry.cells || {}); });\n'
            '    });\n',
            '      data.tables[t].forEach(function (entry) { selection.set(t, entry.key, true, entry.cells || {}); });\n'
            '    });\n'
            '    Object.keys(data.excluded || {}).forEach(function (t) {\n'
            '      (data.excluded[t] || []).forEach(function (entry) {\n'
            '        if (!selection.has(t, entry.key)) { selection.exclude(t, entry.key, true, entry.cells || {}, entry.reason); }\n'
            '      });\n'
            '    });\n'
            '    Object.keys(data.tiers || {}).forEach(function (t) {\n'
            '      Object.keys(data.tiers[t] || {}).forEach(function (key) { selection.setTier(t, key, data.tiers[t][key]); });\n'
            '    });\n',
        ),
        (
            '   * known. A view without a sort is a table the reader took the sort from:\n'
            '   * its rows stand as in the table. */\n'
            '  function chosenKeys(specs, selection, chosen) {\n',
            '   * known. A view without a sort is a table the reader took the sort from:\n'
            '   * its rows stand as in the table.\n'
            '   *\n'
            '   * A table with excluded rows lists them after its included rows, in the\n'
            '   * same order, each with its reason (excluded of its section); an included\n'
            '   * row carries its tier where one is set. A table with excluded rows only\n'
            '   * has a section without rows. */\n'
            '  function chosenKeys(specs, selection, chosen) {\n',
        ),
        (
            '      var keys = selection.keys(spec.id);\n'
            '      if (!keys.length) { return; }\n'
            '      var table = tables[spec.id], rows = [], view = views[spec.id];\n',
            '      var keys = selection.keys(spec.id), left = selection.excludedKeys(spec.id);\n'
            '      if (!keys.length && !left.length) { return; }\n'
            '      var table = tables[spec.id], rows = [], out = [], view = views[spec.id];\n',
        ),
        (
            '        var file = pictures ? pictures.files[table.column(pictures.column).cell(row)] : null;\n'
            '        rows.push({ row: row, key: key, cells: cells, picture: file ? pictures.folder + "/" + file : null });\n'
            '      });\n'
            '      if (!rows.length) { return; }\n'
            '      var at = Object.create(null);\n'
            '      sortRows(table, rows.map(function (r) { return r.row; }), sort).forEach(function (row, n) { at[row] = n; });\n'
            '      rows.sort(function (a, b) { return at[a.row] - at[b.row]; });\n',
            '        var file = pictures ? pictures.files[table.column(pictures.column).cell(row)] : null;\n'
            '        rows.push({ row: row, key: key, cells: cells, picture: file ? pictures.folder + "/" + file : null });\n'
            '      });\n'
            '      left.forEach(function (key) {\n'
            '        var row = table.rowOf(key);\n'
            '        if (row < 0) { missing.push({ table: spec.id, key: key }); return; }\n'
            '        var cells = spec.final_columns.map(function (name) { return table.column(name).cell(row); });\n'
            '        var saved = selection.excluded[spec.id].get(key).cells || {};\n'
            '        spec.final_columns.forEach(function (name, i) {\n'
            '          if (name in saved && String(saved[name]) !== cells[i]) {\n'
            '            changed.push({ table: spec.id, key: key, column: name, was: String(saved[name]), is: cells[i] });\n'
            '          }\n'
            '        });\n'
            '        out.push({ row: row, key: key, cells: cells, reason: selection.reason(spec.id, key) });\n'
            '      });\n'
            '      if (!rows.length && !out.length) { return; }\n'
            '      var at = Object.create(null);\n'
            '      sortRows(table, rows.concat(out).map(function (r) { return r.row; }), sort).forEach(function (row, n) { at[row] = n; });\n'
            '      rows.sort(function (a, b) { return at[a.row] - at[b.row]; });\n'
            '      out.sort(function (a, b) { return at[a.row] - at[b.row]; });\n',
        ),
        (
            '          var out = { key: r.key, cells: r.cells };\n'
            '          if (spec.pictures) { out.picture = r.picture; }\n'
            '          return out;\n'
            '        })\n'
            '      };\n',
            '          var held = { key: r.key, cells: r.cells }, tier = selection.tier(spec.id, r.key);\n'
            '          if (spec.pictures) { held.picture = r.picture; }\n'
            '          if (tier !== undefined) { held.tier = tier; }\n'
            '          return held;\n'
            '        })\n'
            '      };\n'
            '      if (out.length) {\n'
            '        section.excluded = out.map(function (r) { return { key: r.key, cells: r.cells, reason: r.reason }; });\n'
            '      }\n',
        ),
        (
            '      selection.keys(t).forEach(function (key) { missing.push({ table: t, key: key }); });\n'
            '    });\n',
            '      selection.keys(t).forEach(function (key) { missing.push({ table: t, key: key }); });\n'
            '    });\n'
            '    Object.keys(selection.excluded).sort().forEach(function (t) {\n'
            '      if (held[t]) { return; }\n'
            '      selection.excludedKeys(t).forEach(function (key) { missing.push({ table: t, key: key }); });\n'
            '    });\n',
        ),
        (
            '    filterKey: filterKey,\n'
            '    readControls: readControls,\n'
            '    setControl: setControl,\n'
            '    filterText: filterText,\n'
            '    describeView: describeView,\n',
            '    filterKey: filterKey,\n'
            '    cellPasses: cellPasses,\n'
            '    readControls: readControls,\n'
            '    setControl: setControl,\n'
            '    filterText: filterText,\n'
            '    controlText: controlText,\n'
            '    namedSort: namedSort,\n'
            '    describeView: describeView,\n',
        ),
    ],
    'bin/report_builder/table_view.py': [
        (
            '    if kind == "not_in":\n'
            '        return cell not in [str(v) for v in filt["values"]]\n',
            '    if kind == "not_in":\n'
            '        # A cell of several terms, joined by the text the filter names\n'
            '        # (split): kept when one of its terms is not among the values.\n'
            '        if filt.get("split"):\n'
            '            values = {str(v) for v in filt["values"]}\n'
            '            return any(term not in values for term in cell.split(str(filt["split"])))\n'
            '        return cell not in [str(v) for v in filt["values"]]\n',
        ),
        (
            '    return filt["kind"] + "|" + "\\u0001".join(str(v) for v in filt["values"])\n',
            '    return (filt["kind"] + "|" + "\\u0001".join(str(v) for v in filt["values"])\n'
            '            + ("\\u0002" + str(filt["split"])\n'
            '               if filt["kind"] == "not_in" and filt.get("split") else ""))\n',
        ),
        (
            '        filt = filters.get(control["column"])\n'
            '        out["values"][control["name"]] = None\n'
            '        if not filt:\n'
            '            continue\n'
            '        mine = control_side(control)\n',
            '        filt = filters.get(control["column"])\n'
            '        out["values"][control["name"]] = None\n'
            '        if not filt:\n'
            '            continue\n'
            '        if control["kind"] == "ticks":\n'
            '            # A list of ticks reads the values that are not ticked.\n'
            '            if filt.get("kind") == "not_in" \\\n'
            '                    and (filt.get("split") or "") == (control.get("split") or ""):\n'
            '                out["values"][control["name"]] = [str(v) for v in filt["values"]]\n'
            '                accounted.add(control["column"])\n'
            '            continue\n'
            '        if control["kind"] == "contains":\n'
            '            if filt.get("kind") == "contains":\n'
            '                out["values"][control["name"]] = str(filt["text"])\n'
            '                accounted.add(control["column"])\n'
            '            continue\n'
            '        mine = control_side(control)\n',
        ),
        (
            '    if filt["kind"] == "not_in":\n'
            '        return f"{label} is not " + " or ".join(shown(v) for v in filt["values"])\n',
            '    if filt["kind"] == "not_in" and filt.get("split"):\n'
            '        return f"{label} has a term other than " + " or ".join(shown(v) for v in filt["values"])\n'
            '    if filt["kind"] == "not_in":\n'
            '        return f"{label} is not " + " or ".join(shown(v) for v in filt["values"])\n',
        ),
        (
            'def describe_view(form, filters, labels=None) -> list:\n'
            '    """The values in force, in words (describeView of report_engine.js)."""\n'
            '    filters = filters or {}\n'
            '    read = read_controls(form["controls"], filters)\n'
            '    parts = []\n'
            '    for control in form["controls"]:\n'
            '        if control["kind"] == "show":\n'
            '            parts.append(form["labels"]["show"] + ": "\n'
            '                         + (control["buttons"][read["show"]]["label"]\n'
            '                            if read["show"] >= 0 else form["labels"]["custom"]))\n'
            '        else:\n'
            '            value = read["values"][control["name"]]\n'
            '            parts.append(f"{control[\'label\']} "\n'
            '                         + (form["labels"]["any"] if value is None else _plain(value)))\n'
            '    for name in read["other"]:\n',
            'def control_text(form, control, read) -> str:\n'
            '    """One control in words, as `read` reads it back from the filters\n'
            '    (controlText of report_engine.js)."""\n'
            '    if control["kind"] == "show":\n'
            '        return form["labels"]["show"] + ": " + (\n'
            '            control["buttons"][read["show"]]["label"]\n'
            '            if read["show"] >= 0 else form["labels"]["custom"])\n'
            '    value = read["values"][control["name"]]\n'
            '    if value is None:\n'
            '        return f"{control[\'label\']} {form[\'labels\'][\'any\']}"\n'
            '    if control["kind"] == "ticks":\n'
            '        return f"{control[\'label\']} {form[\'labels\'][\'without\']} " + ", ".join(value)\n'
            '    if control["kind"] == "contains":\n'
            '        return f"{control[\'label\']} \\u201c{value}\\u201d"\n'
            '    return f"{control[\'label\']} {_plain(value)}"\n'
            '\n'
            '\n'
            'def named_sort(form, sort) -> int:\n'
            '    """The place of a sort among the named sorts of a form\n'
            '    (form.browser.sorts), -1 where it is none of them or the form names\n'
            '    none (namedSort of report_engine.js)."""\n'
            '    def plain(entries):\n'
            '        return [(s["column"], "desc" if s.get("dir") == "desc" else "asc")\n'
            '                for s in entries or []]\n'
            '    for i, entry in enumerate((form.get("browser") or {}).get("sorts") or []):\n'
            '        if plain(entry["sort"]) == plain(sort):\n'
            '            return i\n'
            '    return -1\n'
            '\n'
            '\n'
            'def describe_view(form, filters, labels=None) -> list:\n'
            '    """The values in force, in words (describeView of report_engine.js)."""\n'
            '    filters = filters or {}\n'
            '    read = read_controls(form["controls"], filters)\n'
            '    parts = [control_text(form, control, read) for control in form["controls"]]\n'
            '    for name in read["other"]:\n',
        ),
        (
            '    parts = []\n'
            '    for s in sort or []:\n'
            '        cell = next((c for c in form["cells"]["row"]\n',
            '    named = named_sort(form, sort)\n'
            '    if named >= 0 and sort:\n'
            '        return [f"{form[\'labels\'][\'sorted\']} {form[\'browser\'][\'sorts\'][named][\'label\']}"]\n'
            '    parts = []\n'
            '    for s in sort or []:\n'
            '        cell = next((c for c in form["cells"]["row"]\n',
        ),
    ],
    'bin/report_builder/final_report.py': [
        (
            '    for spec in built:\n'
            '        entries = once(selection["tables"].get(spec["id"]) or [])\n'
            '        if not entries:\n'
            '            continue\n',
            '    tiers = selection.get("tiers") or {}\n'
            '    for spec in built:\n'
            '        entries = once(selection["tables"].get(spec["id"]) or [])\n'
            '        # The rows the reader reviewed and does not report: a row that is\n'
            '        # also included counts as included, as the page reads it.\n'
            '        taken = {entry["key"] for entry in entries}\n'
            '        left = [entry for entry in once((selection.get("excluded") or {}).get(spec["id"]) or [])\n'
            '                if entry["key"] not in taken]\n'
            '        if not entries and not left:\n'
            '            continue\n',
        ),
        (
            '            rows.append((row, key, cells,\n'
            '                         f"{pictures[\'folder\']}/{file}" if file else None))\n'
            '        if not rows:\n'
            '            continue\n'
            '        at = {row: n for n, row in enumerate(table_view.sort_rows(\n'
            '            [r[0] for r in rows], cells_of, sort, manifest.get("words") or ()))}\n'
            '        rows.sort(key=lambda r: at[r[0]])\n',
            '            rows.append((row, key, cells,\n'
            '                         f"{pictures[\'folder\']}/{file}" if file else None))\n'
            '        out = []\n'
            '        for entry in left:\n'
            '            key = entry["key"]\n'
            '            row = row_of.get(key)\n'
            '            if row is None:\n'
            '                missing.append({"table": spec["id"], "key": key})\n'
            '                continue\n'
            '            cells = [cells_of[name][row] for name in spec["final_columns"]]\n'
            '            saved = entry.get("cells") or {}\n'
            '            for name, cell in zip(spec["final_columns"], cells):\n'
            '                if name in saved and str(saved[name]) != cell:\n'
            '                    changed.append({"table": spec["id"], "key": key, "column": name,\n'
            '                                    "was": str(saved[name]), "is": cell})\n'
            '            out.append((row, key, cells, str(entry.get("reason") or "")))\n'
            '        if not rows and not out:\n'
            '            continue\n'
            '        at = {row: n for n, row in enumerate(table_view.sort_rows(\n'
            '            [r[0] for r in rows + out], cells_of, sort, manifest.get("words") or ()))}\n'
            '        rows.sort(key=lambda r: at[r[0]])\n'
            '        out.sort(key=lambda r: at[r[0]])\n'
            '        tier_of = tiers.get(spec["id"]) or {}\n',
        ),
        (
            '            "rows": [dict({"key": key, "cells": cells},\n'
            '                          **({"picture": picture} if pictures else {}))\n'
            '                     for _row, key, cells, picture in rows]}\n',
            '            "rows": [dict({"key": key, "cells": cells},\n'
            '                          **({"picture": picture} if pictures else {}),\n'
            '                          **({"tier": str(tier_of[key])} if key in tier_of else {}))\n'
            '                     for _row, key, cells, picture in rows]}\n'
            '        if out:\n'
            '            section["excluded"] = [{"key": key, "cells": cells, "reason": reason}\n'
            '                                   for _row, key, cells, reason in out]\n',
        ),
        (
            '    for table in sorted(selection["tables"]):\n'
            '        if table not in known:\n'
            '            for entry in once(selection["tables"][table] or []):\n'
            '                missing.append({"table": table, "key": entry["key"]})\n',
            '    for table in sorted(selection["tables"]):\n'
            '        if table not in known:\n'
            '            for entry in once(selection["tables"][table] or []):\n'
            '                missing.append({"table": table, "key": entry["key"]})\n'
            '    for table in sorted(selection.get("excluded") or {}):\n'
            '        if table not in known:\n'
            '            taken = {entry["key"] for entry in once(selection["tables"].get(table) or [])}\n'
            '            for entry in once(selection["excluded"][table] or []):\n'
            '                if entry["key"] not in taken:\n'
            '                    missing.append({"table": table, "key": entry["key"]})\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_browser_engine_v1', '.vbengine.bak', EDITS))
