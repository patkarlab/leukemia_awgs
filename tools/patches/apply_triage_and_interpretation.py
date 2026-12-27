#!/usr/bin/env python3
"""
Every table of findings has the three states of the variant tabs, an included
finding and the case each have a field for the reader's interpretation, the
report opens on the Overview, and the final report states the values in force
once, in its closing section.
"""

import sys

import patchlib

EDITS = {
    'bin/render_final_report.py': [
        (
            'the folder of the report; above it stand the values of its row of filter\n'
            'controls that were in force when the selection was saved. A table the\n'
            'report shows as a browser is printed in the cells of its form: the included\n'
            'rows, each with the tier the reader gave it, then the rows the reader\n'
            'excluded, each with the reason; a table of which only rows were excluded is\n'
            'printed too.\n',
            'the folder of the report. A table the report shows as a browser is printed\n'
            'in the cells of its form, each row with the tier the reader gave it. Under\n'
            'the included rows of a table of findings stand the rows the reader excluded,\n'
            'each with the reason; a table of which only rows were excluded is printed\n'
            'too. What the reader wrote of a finding stands under its row, what the reader\n'
            'wrote of the case at the head; an empty field prints nothing.\n',
        ),
        (
            '__version__ = "0.5.0"\n',
            '__version__ = "0.6.0"\n',
        ),
        (
            '    printed, in_force, browsers = {}, {}, {}\n',
            '    columns_of, left_out, printed = {}, {}, {}\n'
            '    general = manifest.get("labels") or {}\n'
            '    chosen_keys = {choice["table"]: choice["key"] for choice in model["choices"]}\n',
        ),
        (
            '        if form:\n'
            '            in_force[section["table"]] = {"label": form["labels"]["in_force"],\n'
            '                                          "nothing": form["nothing"], "columns_of": ""}\n'
            '            of = section.get("columns_of")\n'
            '            if of:\n'
            '                in_force[section["table"]]["columns_of"] = " · " + filled(\n'
            '                    specs[of["table"]]["form"]["labels"]["follows_columns"],\n'
            '                    key=of["key"])\n'
            '        if form.get("shape") == "events":\n'
            '            printed[section["table"]] = dict(\n'
            '                final_report.printed_form(specs[section["table"]], section,\n'
            '                                          manifest["words"], prefix),\n'
            '                in_force=form["labels"]["in_force"], nothing=form["nothing"])\n'
            '        if form.get("shape") == "browser":\n',
            '        words = dict(general, **(form.get("labels") or {}))\n'
            '        # The columns that follow the chosen row are said to be of another row\n'
            '        # only where they are.\n'
            '        of = section.get("columns_of")\n'
            '        if of and chosen_keys.get(of["table"]) != of["key"]:\n'
            '            columns_of[section["table"]] = filled(\n'
            '                specs[of["table"]]["form"]["labels"]["follows_columns"], key=of["key"])\n'
            '        if form.get("shape", "grid") == "grid" and section.get("excluded"):\n'
            '            at = {c["name"]: n for n, c in enumerate(section["columns"])}\n'
            '            names = form["excluded_columns"]\n'
            '            left_out[section["table"]] = {\n'
            '                "title": words["excluded"], "headings": [section["columns"][at[n]]["label"] for n in names] + [words["reason"]],\n'
            '                "rows": [{"key": row["key"], "cells": [row["cells"][at[n]] for n in names],\n'
            '                          "reason": row["reason"] or words["not_given"]} for row in section["excluded"]]}\n'
            '        if form.get("shape") in ("browser", "events"):\n',
        ),
        (
            '                                                     manifest["words"], prefix, part),\n',
            '                                                     manifest["words"], prefix, part, words["not_given"]),\n',
        ),
        (
            '                          ("excluded", form["labels"]["excluded"],\n',
            '                          ("excluded", words["excluded"],\n',
        ),
        (
            '            browsers[section["table"]] = dict(in_force[section["table"]], pieces=pieces)\n',
            '            printed[section["table"]] = {"pieces": pieces, "shape": form["shape"]}\n',
        ),
        (
            '        printed=printed, in_force=in_force, browsers=browsers, choices=choices,\n',
            '        printed=printed, columns_of=columns_of, left_out=left_out, choices=choices,\n'
            '        case_interpretation=model["case_interpretation"],\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.final-warning { background: #fff3cd; border: 1px solid #ffe69c; padding: 0.75rem 1rem; margin: 0.75rem 0; }\n'
            '/* The final report has the width of a printed page (A4 less its margins) on\n',
            '.final-warning { background: #fff3cd; border: 1px solid #ffe69c; padding: 0.75rem 1rem; margin: 0.75rem 0; }\n'
            '/* The three states of a row of a table of findings. */\n'
            '.rt-states { display: flex; align-items: center; gap: 0.35rem; }\n'
            '.rt-states .rt-box { flex: 0 0 auto; margin: 0; }\n'
            '.rt-exclude { font-size: 0.72rem; line-height: 1.2; flex: 0 0 auto; }\n'
            '.rt-reason { height: 1.45rem; min-height: 0; padding: 0 0.35rem; font-size: 0.78rem; min-width: 0; }\n'
            '.ev-table .rt-states { flex-wrap: wrap; justify-content: center; gap: 0.2rem; width: 4.6rem; }\n'
            '.ev-table tr.rt-out .rt-states { width: 5.4rem; }\n'
            '.ev-table .rt-reason { flex: 1 1 100%; width: 100%; }\n'
            'tr.rt-out > td { color: #6c757d; background: #f8f9fa; }\n'
            '.rt-excluded-count { font-size: 0.85rem; }\n'
            '/* What the reader writes in the final report. */\n'
            '.final-note { margin: 0.2rem 0; font-size: 9pt; }\n'
            '.final-note-label { color: #495057; font-weight: 600; }\n'
            '.final-note-text { display: none; white-space: pre-wrap; overflow-wrap: anywhere; }\n'
            '.final-note-box { font-size: 9pt; resize: vertical; overflow: hidden; }\n'
            '.final-note-row > td { background: #fcfcfd; }\n'
            '/* The final report has the width of a printed page (A4 less its margins) on\n',
        ),
        (
            '@media print {\n'
            '  .final-table tr { break-inside: avoid; }\n',
            '@media print {\n'
            '  .final-note-box { display: none; }\n'
            '  .final-note-text { display: inline; }\n'
            '  .final-note.is-empty, .final-note-row.is-empty { display: none; }\n'
            '  .final-table tr { break-inside: avoid; }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_engine.js': [
        (
            '    this.tiers = Object.create(null);\n'
            '  }\n',
            '    this.tiers = Object.create(null);\n'
            '    /* What the reader wrote of an included finding, and of the case. The\n'
            '     * pipeline never writes here. */\n'
            '    this.interpretations = Object.create(null);\n'
            '    this.caseInterpretation = "";\n'
            '  }\n',
        ),
        (
            '\n'
            '  /* Clears the included rows of a table; without a table, everything. */\n',
            '\n'
            '  Selection.prototype.interpretation = function (table, key) {\n'
            '    var text = this.interpretations[table] ? this.interpretations[table].get(key) : undefined;\n'
            '    return text === undefined ? "" : text;\n'
            '  };\n'
            '\n'
            '  Selection.prototype.setInterpretation = function (table, key, text) {\n'
            '    if (!this.interpretations[table]) { this.interpretations[table] = new Map(); }\n'
            '    if (String(text).trim() === "") { this.interpretations[table].delete(key); }\n'
            '    else { this.interpretations[table].set(key, String(text)); }\n'
            '  };\n'
            '\n'
            '  /* Clears the included rows of a table; without a table, everything. */\n',
        ),
        (
            '      this.tiers = Object.create(null);\n'
            '    }\n',
            '      this.tiers = Object.create(null);\n'
            '      this.interpretations = Object.create(null);\n'
            '      this.caseInterpretation = "";\n'
            '    }\n',
        ),
        (
            '   * the excluded rows with their reasons, the tiers. */\n',
            '   * the excluded rows with their reasons, the tiers, the interpretations.\n'
            '   * What was written of the case stays. */\n',
        ),
        (
            '    names.forEach(function (t) { delete self.tables[t]; delete self.excluded[t]; delete self.tiers[t]; });\n',
            '    names.forEach(function (t) { delete self.tables[t]; delete self.excluded[t]; delete self.tiers[t]; delete self.interpretations[t]; });\n',
        ),
        (
            '    var self = this, out = { included: 0, excluded: 0, tiers: 0 };\n',
            '    var self = this, out = { included: 0, excluded: 0, tiers: 0, interpretations: 0 };\n',
        ),
        (
            '      if (self.tiers[t]) { self.tiers[t].forEach(function (text) { if (text !== "") { out.tiers++; } }); }\n'
            '    });\n',
            '      if (self.tiers[t]) { self.tiers[t].forEach(function (text) { if (text !== "") { out.tiers++; } }); }\n'
            '      if (self.interpretations[t]) { out.interpretations += self.interpretations[t].size; }\n'
            '    });\n',
        ),
        (
            '    if (Object.keys(tiers).length) { out.tiers = tiers; }\n'
            '    return out;\n',
            '    if (Object.keys(tiers).length) { out.tiers = tiers; }\n'
            '    var written = {};\n'
            '    Object.keys(this.interpretations).sort().forEach(function (t) {\n'
            '      if (!self.interpretations[t].size) { return; }\n'
            '      written[t] = {};\n'
            '      Array.from(self.interpretations[t].keys()).sort().forEach(function (key) { written[t][key] = self.interpretations[t].get(key); });\n'
            '    });\n'
            '    if (Object.keys(written).length) { out.interpretations = written; }\n'
            '    if (this.caseInterpretation.trim() !== "") { out.case_interpretation = this.caseInterpretation; }\n'
            '    return out;\n',
        ),
        (
            '    });\n'
            '    selection.choices = data.choices || {};\n',
            '    });\n'
            '    Object.keys(data.interpretations || {}).forEach(function (t) {\n'
            '      Object.keys(data.interpretations[t] || {}).forEach(function (key) { selection.setInterpretation(t, key, data.interpretations[t][key]); });\n'
            '    });\n'
            '    selection.caseInterpretation = String(data.case_interpretation || "");\n'
            '    selection.choices = data.choices || {};\n',
        ),
        (
            '          if (tier !== undefined) { held.tier = tier; }\n'
            '          return held;\n',
            '          if (tier !== undefined) { held.tier = tier; }\n'
            '          var written = spec.form && spec.form.findings ? selection.interpretation(spec.id, r.key) : "";\n'
            '          if (written !== "") { held.interpretation = written; }\n'
            '          return held;\n',
        ),
        (
            '    /* The values in force of every filter: of the tables the asset table\n'
            '     * names, whether or not a row of them is included. Without a view of\n'
            '     * its own a table stands as the report starts it. */\n'
            '    var filters = [];\n'
            '    ((final || {}).filters || []).forEach(function (id) {\n',
            '    /* The values in force of every filter, once: of the tables the asset\n'
            '     * table names, whether or not a row of them is included, then of any\n'
            '     * other table with a row in this report and controls or a starting\n'
            '     * filter. Without a view of its own a table stands as the report starts\n'
            '     * it. */\n'
            '    var filters = [], named = final ? (final.filters || []).slice() : [];\n'
            '    if (final) {\n'
            '      sections.forEach(function (section) {\n'
            '        var spec = specs.filter(function (s) { return s.id === section.table; })[0];\n'
            '        if (named.indexOf(spec.id) < 0 && spec.form && ((spec.form.controls || []).length || Object.keys((views[spec.id] || {}).filters || spec.default_filters || {}).length)) {\n'
            '          named.push(spec.id);\n'
            '        }\n'
            '      });\n'
            '    }\n'
            '    named.forEach(function (id) {\n',
        ),
        (
            '             filters: filters };\n',
            '             filters: filters, case_interpretation: selection.caseInterpretation.trim() === "" ? "" : selection.caseInterpretation };\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '    (children || []).forEach(function (c) {\n'
            '      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);\n',
            '    (children || []).forEach(function (c) {\n'
            '      if (c === null) { return; }\n'
            '      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);\n',
        ),
        (
            '    ]);\n'
            '    clear(this.root);\n',
            '    ]);\n'
            '    if (this.form.findings) {\n'
            '      this.excludedCount = el("span", { class: "text-muted rt-excluded-count" });\n'
            '      this.clearButton = clearTriageButton(this);\n'
            '      bar.insertBefore(this.excludedCount, this.counter.nextSibling);\n'
            '      bar.appendChild(this.clearButton);\n'
            '    }\n'
            '    clear(this.root);\n',
        ),
        (
            '    this.counter.textContent = E.counterText(this.rows.length, this.scope, selection.count(this.spec.id));\n'
            '    this.columnsButton.textContent = "Columns (" + this.state.shown.length + " of " + this.spec.columns.length + ")";\n',
            '    this.counter.textContent = E.counterText(this.rows.length, this.scope, selection.count(this.spec.id));\n'
            '    if (this.excludedCount) { drawTriage(this); }\n'
            '    this.columnsButton.textContent = "Columns (" + this.state.shown.length + " of " + this.spec.columns.length + ")";\n',
        ),
        (
            '    clear(this.colgroup); clear(this.headRow);\n'
            '    this.colgroup.appendChild(el("col", { style: "width:74px" }));\n'
            '    this.headRow.appendChild(el("th", { class: "rt-include", scope: "col", text: "Include" }));\n'
            '    var total = 74;\n',
            '    clear(this.colgroup); clear(this.headRow);\n'
            '    var total = this.stateWidth();\n'
            '    this.colgroup.appendChild(el("col", { style: "width:" + total + "px" }));\n'
            '    this.headRow.appendChild(el("th", { class: "rt-include", scope: "col", text: "Include" }));\n',
        ),
        (
            '\n'
            '  /* Draws the rows that are in view, and no others. */\n',
            '\n'
            '  /* A row of a table of findings has one of three states: included, excluded\n'
            '   * with a reason, or neither. The nodes of the cell that holds them: the\n'
            '   * box, the button, and for an excluded row the field of its reason. */\n'
            '  function stateNodes(frame, key, row) {\n'
            '    var id = frame.spec.id, labels = labelsOf(frame.spec), excluded = selection.isExcluded(id, key);\n'
            '    var box = el("input", { type: "checkbox", class: "form-check-input rt-box", "aria-label": "Include this row in the final report",\n'
            '      onchange: function () {\n'
            '        selection.set(id, key, box.checked, box.checked ? finalCells(id, row) : null);\n'
            '        remember(); frame.redraw();\n'
            '      } });\n'
            '    box.checked = selection.has(id, key);\n'
            '    var nodes = [box, el("button", { type: "button", class: "btn btn-sm py-0 rt-exclude " + (excluded ? "btn-secondary" : "btn-outline-secondary"),\n'
            '      "data-act": "exclude", "aria-pressed": excluded ? "true" : "false", text: labels.exclude,\n'
            '      onclick: function (ev) {\n'
            '        ev.stopPropagation();\n'
            '        var on = !selection.isExcluded(id, key);\n'
            '        selection.exclude(id, key, on, on ? finalCells(id, row) : null, "");\n'
            '        remember(); frame.redraw();\n'
            '        if (!on) { return; }\n'
            '        Array.prototype.forEach.call(frame.body.children, function (tr) {\n'
            '          var input = tr.getAttribute("data-key") === key ? tr.querySelector(".rt-reason") : null;\n'
            '          if (input) { input.focus(); }\n'
            '        });\n'
            '      } })];\n'
            '    if (excluded) {\n'
            '      var reason = el("input", { type: "text", class: "form-control form-control-sm rt-reason", "data-act": "reason", maxlength: "200",\n'
            '        "aria-label": labels.reason, placeholder: labels.reason, title: labels.reason, autocomplete: "off" });\n'
            '      reason.value = selection.reason(id, key);\n'
            '      reason.addEventListener("input", function () { selection.setReason(id, key, reason.value); remember(); });\n'
            '      nodes.push(reason);\n'
            '    }\n'
            '    return nodes;\n'
            '  }\n'
            '\n'
            '  /* The tables of the tab a frame stands on. */\n'
            '  function tablesOfTab(frame) {\n'
            '    return manifest.tables.filter(function (t) { return t.tab === frame.spec.tab && t.status === "built"; }).map(function (t) { return t.id; });\n'
            '  }\n'
            '\n'
            '  /* Clears what the reader decided on a tab, after one question: the included\n'
            '   * rows, the excluded rows with their reasons, the tiers, the\n'
            '   * interpretations. */\n'
            '  function clearTriage(frame) {\n'
            '    var names = tablesOfTab(frame), n = selection.triage(names);\n'
            '    if (!window.confirm(filled(labelsOf(frame.spec).clear_triage_sure, n))) { return; }\n'
            '    selection.clearTriage(names);\n'
            '    remember();\n'
            '    names.forEach(function (id) { if (frames[id]) { frames[id].redraw(); } });\n'
            '  }\n'
            '\n'
            '  function clearTriageButton(frame) {\n'
            '    return el("button", { type: "button", class: "btn btn-sm btn-outline-danger", "data-act": "clear-triage",\n'
            '      text: labelsOf(frame.spec).clear_triage, onclick: function () { clearTriage(frame); } });\n'
            '  }\n'
            '\n'
            '  function drawTriage(frame) {\n'
            '    var held = selection.triage(tablesOfTab(frame));\n'
            '    frame.excludedCount.textContent = filled(labelsOf(frame.spec).excluded_count, { n: thousands(selection.excludedKeys(frame.spec.id).length) });\n'
            '    frame.clearButton.disabled = !(held.included || held.excluded || held.tiers || held.interpretations);\n'
            '  }\n'
            '\n'
            '  Frame.prototype.redraw = function () {\n'
            '    if (this.form.findings && this.headRow) { this.drawHead(); }\n'
            '    this.draw(); this.drawChoice();\n'
            '  };\n'
            '\n'
            '  /* The width of the first column: room for the box; for the button too on a\n'
            '   * table of findings; for the reasons where a row is excluded. */\n'
            '  Frame.prototype.stateWidth = function () {\n'
            '    return !this.form.findings ? 74 : selection.excludedKeys(this.spec.id).length ? 330 : 116;\n'
            '  };\n'
            '\n'
            '  /* Draws the rows that are in view, and no others. */\n',
        ),
        (
            '          (key === picked ? " rt-chosen" : "") }, [el("td", { class: "rt-include" }, [box])]);\n',
            '          (selection.isExcluded(self.spec.id, key) ? " rt-out" : "") +\n'
            '          (key === picked ? " rt-chosen" : "") }, [self.form.findings\n'
            '            ? el("td", { class: "rt-include rt-state" }, [el("div", { class: "rt-states" }, stateNodes(self, key, row))])\n'
            '            : el("td", { class: "rt-include" }, [box])]);\n',
        ),
        (
            '          if (ev.target.tagName === "INPUT" || ev.target.tagName === "A") { return; }\n',
            '          if (ev.target.tagName === "INPUT" || ev.target.tagName === "A" || ev.target.tagName === "BUTTON") { return; }\n',
        ),
        (
            '    this.draw();\n'
            '    this.drawChoice();\n',
            '    this.redraw();\n',
        ),
        (
            '    this.counter = el("span", { class: "text-muted ev-count", role: "status" });\n'
            '    row.appendChild(this.counter);\n',
            '    this.counter = el("span", { class: "text-muted ev-count", role: "status" });\n'
            '    if (form.findings) {\n'
            '      this.excludedCount = el("span", { class: "text-muted rt-excluded-count" });\n'
            '      this.clearButton = clearTriageButton(this);\n'
            '      row.appendChild(this.clearButton);\n'
            '    }\n'
            '    row.appendChild(this.counter);\n'
            '    if (this.excludedCount) { row.appendChild(this.excludedCount); }\n',
        ),
        (
            '\n'
            '  EventFrame.prototype.drawCounter = function () {\n',
            '\n'
            '  EventFrame.prototype.redraw = function () { this.draw(); };\n'
            '\n'
            '  EventFrame.prototype.drawCounter = function () {\n'
            '    if (this.excludedCount) { drawTriage(this); }\n',
        ),
        (
            '    var tr = el("tr", { class: "ev-row" + (selection.has(this.spec.id, key) ? " rt-in" : "") + (this.opened[key] ? " ev-open" : ""),\n',
            '    var tr = el("tr", { class: "ev-row" + (selection.has(this.spec.id, key) ? " rt-in" : "") + (selection.isExcluded(this.spec.id, key) ? " rt-out" : "") + (this.opened[key] ? " ev-open" : ""),\n',
        ),
        (
            '          text: (self.opened[key] ? "▼" : "▶") + (n === "" ? "" : " " + n) })]));\n'
            '      } else if (cell.kind === "include") {\n',
            '          text: (self.opened[key] ? "▼" : "▶") + (n === "" ? "" : " " + n) })]));\n'
            '      } else if (cell.kind === "include" && self.form.findings) {\n'
            '        tr.appendChild(el("td", { class: "text-center rt-include rt-state" }, [el("div", { class: "rt-states" }, stateNodes(self, key, row))]));\n'
            '      } else if (cell.kind === "include") {\n',
        ),
        (
            '    this.clearButton = el("button", { type: "button", class: "btn btn-sm btn-outline-danger", "data-act": "clear-triage",\n'
            '      text: labels.clear_triage, onclick: function () { self.clearTriage(); } });\n',
            '    this.clearButton = clearTriageButton(this);\n',
        ),
        (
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
            '  BrowserFrame.prototype.redraw = function () { this.draw(); };\n',
        ),
        (
            '    this.excludedCount.textContent = filled(this.labels.excluded_count, { n: thousands(selection.excludedKeys(id).length) });\n'
            '    var held = selection.triage(this.ofTab());\n'
            '    this.clearButton.disabled = !(held.included || held.excluded || held.tiers);\n',
            '    drawTriage(this);\n',
        ),
        (
            '    section.columns.forEach(function (c, i) { at[c.name] = i; });\n'
            '    box.appendChild(el("p", { class: "final-view", "data-table": section.table,\n'
            '      text: labels.in_force + ": " + (section.view && section.view.length ? section.view.join(" · ") : labels.no_filter) +\n'
            '        (section.columns_of ? " · " + filled(labelsOf(specs[section.columns_of.table]).follows_columns, { key: section.columns_of.key }) : "") }));\n'
            '    function drawn(part, rows) {\n',
            '    section.columns.forEach(function (c, i) { at[c.name] = i; });\n'
            '    function drawn(part, rows) {\n',
        ),
        (
            '          return el("tr", { "data-key": r.key }, cells.map(function (c) {\n',
            '          var tr = el("tr", { "data-key": r.key }, cells.map(function (c) {\n',
        ),
        (
            '        }))]);\n',
            '          return part === "row" ? [tr, interpretationRow(spec, r, cells.length)] : [tr];\n'
            '        }).reduce(joined, []))]);\n',
        ),
        (
            '      box.appendChild(el("h4", { class: "final-excluded-title", "data-table": section.table,\n'
            '        text: labels.excluded + " (" + section.excluded.length + ")" }));\n'
            '      box.appendChild(drawn("excluded", section.excluded));\n'
            '    }\n'
            '  }\n'
            '\n',
            '      box.appendChild(excludedTitle(spec, section));\n'
            '      box.appendChild(drawn("excluded", section.excluded));\n'
            '    }\n'
            '  }\n'
            '\n'
            '  function joined(a, b) { return a.concat(b); }\n'
            '\n'
            '  function excludedTitle(spec, section) {\n'
            '    return el("h4", { class: "final-excluded-title", "data-table": section.table,\n'
            '      text: labelsOf(spec).excluded + " (" + section.excluded.length + ")" });\n'
            '  }\n'
            '\n'
            '  /* A field the reader writes into: on the screen a box that grows with its\n'
            '   * text, on paper the text alone, and nothing where it is empty. */\n'
            '  function noteField(label, text, attributes, write) {\n'
            '    var said = el("div", { class: "final-note-text", text: text });\n'
            '    var area = el("textarea", { class: "form-control form-control-sm final-note-box", rows: "1", "aria-label": label, placeholder: label });\n'
            '    Object.keys(attributes).forEach(function (n) { area.setAttribute(n, attributes[n]); });\n'
            '    area.value = text;\n'
            '    function grow() { area.style.height = "auto"; if (area.scrollHeight) { area.style.height = area.scrollHeight + 2 + "px"; } }\n'
            '    area.addEventListener("input", function () {\n'
            '      write(area.value); said.textContent = area.value; node.classList.toggle("is-empty", area.value.trim() === ""); grow(); remember();\n'
            '    });\n'
            '    var node = el("div", { class: "final-note" + (text.trim() === "" ? " is-empty" : "") }, [\n'
            '      el("span", { class: "final-note-label", text: label + ": " }), said, area]);\n'
            '    window.setTimeout(grow, 0);\n'
            '    return node;\n'
            '  }\n'
            '\n'
            '  /* Under an included finding: the field for what the reader makes of it. */\n'
            '  function interpretationRow(spec, r, width) {\n'
            '    if (!spec.form || !spec.form.findings) { return null; }\n'
            '    var labels = labelsOf(spec), field = noteField(labels.interpretation, r.interpretation || "",\n'
            '      { "data-interpretation-of": spec.id, "data-row": r.key },\n'
            '      function (text) { selection.setInterpretation(spec.id, r.key, text); });\n'
            '    return el("tr", { class: "final-note-row" + (field.classList.contains("is-empty") ? " is-empty" : ""),\n'
            '      oninput: function () { this.classList.toggle("is-empty", field.classList.contains("is-empty")); } }, [el("td", { colspan: width }, [field])]);\n'
            '  }\n'
            '\n',
        ),
        (
            '      " · report build " + manifest.build + " · " + selection.count() + " rows included" }));\n'
            '    if (always && always.sample.length) {\n',
            '      " · report build " + manifest.build + " · " + selection.count() + " rows included" }));\n'
            '    box.appendChild(noteField(general.case_interpretation, report.case_interpretation || "", { id: "case-interpretation" },\n'
            '      function (text) { selection.caseInterpretation = text; }));\n'
            '    if (always && always.sample.length) {\n',
        ),
        (
            '      box.appendChild(el("h3", { text: section.title + " (" + section.rows.length + ")" }));\n'
            '      if (spec.form && spec.form.shape === "browser") { browserSection(box, spec, section); return; }\n'
            '      if (!form) {\n'
            '        if (spec.form) {\n'
            '          var words = labelsOf(spec);\n'
            '          box.appendChild(el("p", { class: "final-view", "data-table": section.table,\n'
            '            text: words.in_force + ": " + (section.view && section.view.length ? section.view.join(" · ") : words.no_filter) +\n'
            '              (section.columns_of ? " · " + filled(labelsOf(specs[section.columns_of.table]).follows_columns, { key: section.columns_of.key }) : "") }));\n'
            '        }\n'
            '        table.appendChild(el("thead", {}, [el("tr", {}, section.columns.map(function (c) { return el("th", { scope: "col", title: c.name, text: c.label }); }))]));\n',
            '      box.appendChild(el("h3", { text: section.title + " (" + section.rows.length + ")" }));\n'
            '      /* The columns that follow the chosen row are said to be of another row\n'
            '       * only where they are. */\n'
            '      if (section.columns_of && shownChoice[section.columns_of.table] !== section.columns_of.key) {\n'
            '        box.appendChild(el("p", { class: "final-view", "data-table": section.table,\n'
            '          text: filled(labelsOf(specs[section.columns_of.table]).follows_columns, { key: section.columns_of.key }) }));\n'
            '      }\n'
            '      if (spec.form && spec.form.shape === "browser") { browserSection(box, spec, section); return; }\n'
            '      var at = {}, words = labelsOf(spec);\n'
            '      section.columns.forEach(function (c, i) { at[c.name] = i; });\n'
            '      if (!form) {\n'
            '        table.appendChild(el("thead", {}, [el("tr", {}, section.columns.map(function (c) { return el("th", { scope: "col", title: c.name, text: c.label }); }))]));\n',
        ),
        (
            '          return el("tr", { "data-key": r.key }, r.cells.map(function (c) { return el("td", { text: c }); }));\n'
            '        })));\n'
            '        box.appendChild(table);\n',
            '          return [el("tr", { "data-key": r.key }, r.cells.map(function (c) { return el("td", { text: c }); })), interpretationRow(spec, r, section.columns.length)];\n'
            '        }).reduce(joined, [])));\n'
            '        if (section.rows.length) { box.appendChild(table); }\n',
        ),
        (
            '        });\n'
            '        return;\n',
            '        });\n'
            '        if ((section.excluded || []).length) {\n'
            '          var names = spec.form.excluded_columns;\n'
            '          box.appendChild(excludedTitle(spec, section));\n'
            '          box.appendChild(el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": "excluded" }, [\n'
            '            el("thead", {}, [el("tr", {}, names.map(function (n) { return el("th", { scope: "col", title: n, text: section.columns[at[n]].label }); })\n'
            '              .concat([el("th", { scope: "col", text: words.reason })]))]),\n'
            '            el("tbody", {}, section.excluded.map(function (r) {\n'
            '              return el("tr", { "data-key": r.key }, names.map(function (n) { return el("td", { text: r.cells[at[n]] }); })\n'
            '                .concat([el("td", { "data-cell": "reason", text: r.reason || words.not_given })]));\n'
            '            }))]));\n'
            '        }\n'
            '        return;\n',
        ),
        (
            '       * row, without its controls, and the values that were in force. */\n'
            '      box.appendChild(el("p", { class: "final-view", "data-table": section.table,\n'
            '        text: form.labels.in_force + ": " + (section.view ? section.view.join(" · ") : form.nothing) }));\n'
            '      var cells = form.cells.row.filter(function (c) { return c.kind !== "open" && c.kind !== "include"; });\n'
            '      var at = {};\n'
            '      section.columns.forEach(function (c, i) { at[c.name] = i; });\n'
            '      var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true };\n'
            '      table.appendChild(el("thead", {}, [el("tr", {}, cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); }))]));\n'
            '      table.appendChild(el("tbody", {}, section.rows.map(function (r) {\n'
            '        function get(name) { return r.cells[at[name]]; }\n'
            '        return el("tr", { "data-key": r.key }, cells.map(function (c) {\n'
            '          var td = formCell(c, get, ctx);\n'
            '          td.setAttribute("data-cell", c.cell);\n'
            '          return td;\n'
            '        }));\n'
            '      })));\n'
            '      box.appendChild(table);\n',
            '       * row, without its controls; then the rows the reader excluded. */\n'
            '      function drawnEvents(part, rows, into) {\n'
            '        var cells = form.cells[part].filter(function (c) { return c.kind !== "open" && c.kind !== "include"; });\n'
            '        into.appendChild(el("thead", {}, [el("tr", {}, cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); }))]));\n'
            '        into.appendChild(el("tbody", {}, rows.map(function (r) {\n'
            '          function get(name) { return r.cells[at[name]]; }\n'
            '          var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true, reason: r.reason, nothing: words.not_given };\n'
            '          var tr = el("tr", { "data-key": r.key }, cells.map(function (c) {\n'
            '            var td = formCell(c, get, ctx);\n'
            '            td.setAttribute("data-cell", c.cell);\n'
            '            return td;\n'
            '          }));\n'
            '          return part === "row" ? [tr, interpretationRow(spec, r, cells.length)] : [tr];\n'
            '        }).reduce(joined, [])));\n'
            '        box.appendChild(into);\n'
            '      }\n'
            '      if (section.rows.length) { drawnEvents("row", section.rows, table); }\n'
            '      if ((section.excluded || []).length) {\n'
            '        box.appendChild(excludedTitle(spec, section));\n'
            '        drawnEvents("excluded", section.excluded, el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": "excluded" }));\n'
            '      }\n',
        ),
        (
            '    Array.prototype.forEach.call(box.querySelectorAll(".final-table thead, .final-table tbody, .final-items dd"), breakLong);\n',
            '    Array.prototype.forEach.call(box.querySelectorAll(".final-table thead, .final-table tbody tr[data-key], .final-items dd"), breakLong);\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            '        entry["line"] = fill(part("folded")[0][1], figures, f"{where}, folded")\n'
            '    if form["shape"] != "events":\n',
            '        entry["line"] = fill(part("folded")[0][1], figures, f"{where}, folded")\n'
            '    entry.update(findings=form["findings"], excluded_columns=form["excluded_columns"])\n'
            '    if form["shape"] != "events":\n',
        ),
    ],
    'bin/report_builder/final_report.py': [
        (
            '    tiers = selection.get("tiers") or {}\n'
            '    for spec in built:\n',
            '    tiers = selection.get("tiers") or {}\n'
            '    written = selection.get("interpretations") or {}\n'
            '    for spec in built:\n',
        ),
        (
            '        tier_of = tiers.get(spec["id"]) or {}\n'
            '        labels = spec.get("labels") or {}\n',
            '        tier_of = tiers.get(spec["id"]) or {}\n'
            '        said_of = {k: str(v) for k, v in (written.get(spec["id"]) or {}).items() if str(v).strip()} \\\n'
            '            if (spec.get("form") or {}).get("findings") else {}\n'
            '        labels = spec.get("labels") or {}\n',
        ),
        (
            '                          **({"tier": str(tier_of[key])} if key in tier_of else {}))\n',
            '                          **({"tier": str(tier_of[key])} if key in tier_of else {}),\n'
            '                          **({"interpretation": said_of[key]} if key in said_of else {}))\n',
        ),
        (
            '    # The values in force of every filter: of the tables the asset table\n'
            '    # names, whether or not a row of them is included. Without a view of its\n'
            '    # own a table stands as the report starts it.\n',
            '    # The values in force of every filter, once: of the tables the asset table\n'
            '    # names, whether or not a row of them is included, then of any other table\n'
            '    # with a row in this report and controls or a starting filter. Without a\n'
            '    # view of its own a table stands as the report starts it.\n',
        ),
        (
            '    for spec in (next((s for s in built if s["id"] == name), None)\n'
            '                 for name in (manifest.get("final") or {}).get("filters") or []):\n',
            '    named = list((manifest.get("final") or {}).get("filters") or [])\n'
            '    by_id = {s["id"]: s for s in built}\n'
            '    if manifest.get("final"):\n'
            '        for section in sections:\n'
            '            spec = by_id[section["table"]]\n'
            '            view = views.get(spec["id"])\n'
            '            at = (view or {}).get("filters")\n'
            '            at = at if at is not None else spec.get("default_filters") or {}\n'
            '            if spec["id"] not in named and spec.get("form") and (spec["form"].get("controls") or at):\n'
            '                named.append(spec["id"])\n'
            '    for spec in (by_id.get(name) for name in named):\n',
        ),
        (
            '            "changed": changed, "not_chosen": not_chosen, "filters": filters}\n',
            '            "changed": changed, "not_chosen": not_chosen, "filters": filters,\n'
            '            "case_interpretation": str(selection.get("case_interpretation") or "")\n'
            '            if str(selection.get("case_interpretation") or "").strip() else ""}\n',
        ),
        (
            'def printed_form(spec: dict, section: dict, words, prefix="", part="row") -> dict:\n',
            'def printed_form(spec: dict, section: dict, words, prefix="", part="row", not_given="") -> dict:\n',
        ),
        (
            '    rows, or, for a browser, "excluded", the rows the reader reviewed and\n',
            '    rows, or "excluded", the rows the reader reviewed and\n',
        ),
        (
            '    nothing = (form.get("labels") or {}).get("not_given", "")\n',
            '    nothing = (form.get("labels") or {}).get("not_given") or not_given\n',
        ),
        (
            '        rows.append({"key": row["key"], "cells": drawn})\n',
            '        rows.append(dict({"key": row["key"], "cells": drawn},\n'
            '                         **({"interpretation": row["interpretation"]} if row.get("interpretation") else {})))\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '                for about twelve\n'
            '  file_links    COLUMN: the cell is a path under the output folder of the\n',
            '                for about twelve\n'
            '  findings      yes: a row of the table is a finding. The reader includes it,\n'
            '                excludes it with a reason, or leaves it; an included row has a\n'
            "                field for the reader's interpretation in the final report. A\n"
            '                table shown as a browser is always one of findings\n'
            '  excluded_columns  COLUMN|COLUMN: the columns the final report prints of an\n'
            '                excluded row of a plain table of findings, before the reason;\n'
            '                a table shown as events has cells of the part excluded\n'
            '                (report_form_cells.tsv)\n'
            '  file_links    COLUMN: the cell is a path under the output folder of the\n',
        ),
        (
            '              "file_links", "report_columns")\n',
            '              "file_links", "report_columns", "findings", "excluded_columns")\n',
        ),
        (
            '                  "exclude", "reason", "tier", "excluded", "excluded_count",\n',
            '                  "tier",\n',
        ),
        (
            '                  "transcript_fields", "none_shown", "links", "not_given",\n'
            '                  "clear_triage", "clear_triage_sure")\n',
            '                  "transcript_fields", "none_shown", "links")\n',
        ),
        (
            '                "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n'
            '                "copy_state": None, "copy_state_files": None,\n',
            '                "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n'
            '                "findings": False, "excluded_columns": None,\n'
            '                "copy_state": None, "copy_state_files": None,\n',
        ),
        (
            '            elif form["cells"]["excluded"] or any(\n'
            '                    c["kind"] in OPEN_KINDS for c in form["controls"]):\n'
            '                raise ConfigError(f"{where}: cells of excluded rows, a list of ticks "\n'
            '                                  f"or a text box, and its shape is not browser")\n',
            '            elif any(c["kind"] in OPEN_KINDS for c in form["controls"]):\n'
            '                raise ConfigError(f"{where}: a list of ticks or a text box, and its "\n'
            '                                  f"shape is not browser")\n'
            '            elif form["cells"]["excluded"] and not (form["findings"] and shape == "events"):\n'
            '                raise ConfigError(f"{where}: cells of excluded rows, and it is neither a "\n'
            '                                  f"browser nor events that are findings")\n',
        ),
        (
            '            "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
            '            "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n'
            '            "findings": False, "excluded_columns": None,\n'
            '            "copy_state": None, "copy_state_files": None, "stats": {},\n',
        ),
        (
            '            form["report_columns"] = names\n'
            '        if "file_links" in of:\n',
            '            form["report_columns"] = names\n'
            '        form["findings"] = form["shape"] == "browser" \\\n'
            '            or yes_no(of.get("findings", "no"), f"{where}, findings")\n'
            '        if "excluded_columns" in of:\n'
            '            names = column_names(of["excluded_columns"], f"{where}, excluded_columns")\n'
            '            printed = form["report_columns"] or [c["column"] for c in self.columns.get(table, []) if c["final"]]\n'
            '            absent = [n for n in names if n not in printed]\n'
            '            if form["shape"] != "grid" or not form["findings"] or absent:\n'
            '                raise ConfigError(f"{where}: excluded_columns stands on a plain table of findings and names columns "\n'
            '                                  f"it prints" + (f"; not printed: {\', \'.join(absent)}" if absent else ""))\n'
            '            form["excluded_columns"] = names\n'
            '        elif form["shape"] == "grid" and form["findings"]:\n'
            '            raise ConfigError(f"{where}: findings, and no excluded_columns")\n'
            '        elif form["shape"] == "events" and form["findings"] and not form["cells"]["excluded"]:\n'
            '            raise ConfigError(f"{where}: findings, and no cells of the part excluded in report_form_cells.tsv")\n'
            '        if "file_links" in of:\n',
        ),
        (
            '                              f"report_form_cells.tsv")\n'
            '        texts = form["texts"]\n',
            '                              f"report_form_cells.tsv")\n'
            '        for cell in form["cells"]["excluded"]:\n'
            '            if cell["kind"] in ("open", "pages", "include", "index", "tier") or cell["sort"] \\\n'
            '                    or (cell["kind"] == "reason") == bool(cell["columns"]):\n'
            '                raise ConfigError(f"report_form_cells.tsv, {table}.excluded.{cell[\'cell\']}: a cell of an excluded "\n'
            '                                  f"event is printed, has no sort, and reads columns unless it is the reason")\n'
            '        texts = form["texts"]\n',
        ),
    ],
    'bin/report_builder/templates/final_report.html.j2': [
        (
            '</dl>\n'
            '{%- endmacro %}\n',
            '</dl>\n'
            '{%- endmacro %}\n'
            '{#- What the reader wrote of a finding, under its row; nothing where nothing was written. -#}\n'
            '{%- macro note(row, width) %}\n'
            '{%- if row.get("interpretation") %}\n'
            '    <tr class="note-row"><td colspan="{{ width }}"><span class="note-label">{{ labels.interpretation }}:</span> <span class="note" data-interpretation>{{ row.interpretation }}</span></td></tr>\n'
            '{%- endif %}\n'
            '{%- endmacro %}\n',
        ),
        (
            '  .flag { display: inline-block; border: 1px solid #ffc107; color: #997404; border-radius: 0.3rem; padding: 0.05rem 0.4rem; font-size: 0.8em; font-weight: 600; }\n'
            '  .heading { font-size: 1.1rem; font-weight: 600; margin: 1.1rem 0 0.35rem; border-bottom: 1px solid #adb5bd; break-after: avoid; }\n',
            '  .flag { display: inline-block; border: 1px solid #ffc107; color: #997404; border-radius: 0.3rem; padding: 0.05rem 0.4rem; font-size: 0.8em; font-weight: 600; }\n'
            '  .note { white-space: pre-wrap; overflow-wrap: anywhere; }\n'
            '  .note-label { color: #495057; font-weight: 600; }\n'
            '  .case-note { margin: 0.6rem 0; }\n'
            '  .heading { font-size: 1.1rem; font-weight: 600; margin: 1.1rem 0 0.35rem; border-bottom: 1px solid #adb5bd; break-after: avoid; }\n',
        ),
        (
            '<div class="warning" id="other-build">The selection was made on report build {{ selection_build }}; this report is build {{ build }}. Every included row was looked up again in the tables of this build.</div>\n'
            '{%- endif %}\n',
            '<div class="warning" id="other-build">The selection was made on report build {{ selection_build }}; this report is build {{ build }}. Every included row was looked up again in the tables of this build.</div>\n'
            '{%- endif %}\n'
            '{%- if case_interpretation %}\n'
            '<p class="case-note" id="case-interpretation"><span class="note-label">{{ labels.case_interpretation }}:</span> <span class="note">{{ case_interpretation }}</span></p>\n'
            '{%- endif %}\n',
        ),
        (
            '<h2>{{ section.title }} ({{ section.rows | length }})</h2>\n'
            '{%- if section.table in printed %}\n'
            '{%- set form = printed[section.table] %}\n'
            '<p class="view" data-table="{{ section.table }}">{{ form.in_force }}: {{ section.view | join(" · ") if section.view else form.nothing }}</p>\n'
            '<table data-table="{{ section.table }}" data-form="events">\n'
            '  <thead><tr>{% for heading in form.headings %}<th scope="col">{{ heading | broken }}</th>{% endfor %}</tr></thead>\n'
            '  <tbody>\n'
            '{%- for row in form.rows %}\n'
            '    <tr data-key="{{ row.key }}">\n'
            '{%- for cell in row.cells %}\n'
            '      <td data-cell="{{ cell.cell }}"{% if cell.end %} class="end"{% endif %}>{{ drawn(cell) }}</td>\n'
            '{%- endfor %}\n'
            '    </tr>\n'
            '{%- endfor %}\n'
            '  </tbody>\n'
            '</table>\n'
            '{%- elif section.table in browsers %}\n'
            '{%- set form = browsers[section.table] %}\n'
            '<p class="view" data-table="{{ section.table }}">{{ form.label }}: {{ section.view | join(" · ") if section.view else form.nothing }}{{ form.columns_of }}</p>\n'
            '{%- for piece in form.pieces %}\n',
            '<h2>{{ section.title }} ({{ section.rows | length }})</h2>\n'
            '{%- if section.table in columns_of %}\n'
            '<p class="view" data-table="{{ section.table }}">{{ columns_of[section.table] }}</p>\n'
            '{%- endif %}\n'
            '{%- if section.table in printed %}\n'
            '{%- set form = printed[section.table] %}\n'
            '{%- for piece in form.pieces %}\n',
        ),
        (
            '<table data-table="{{ section.table }}" data-form="browser" data-part="{{ piece.part }}">\n',
            '<table data-table="{{ section.table }}" data-form="{{ form.shape }}" data-part="{{ piece.part }}">\n',
        ),
        (
            '{%- for cell in row.cells %}\n'
            '      <td data-cell="{{ cell.cell }}"{% if cell.end %} class="end"{% endif %}>{{ drawn(cell) }}</td>\n'
            '{%- endfor %}\n'
            '    </tr>\n'
            '{%- endfor %}\n'
            '  </tbody>\n'
            '</table>\n'
            '{%- endfor %}\n',
            '{%- for cell in row.cells %}\n'
            '      <td data-cell="{{ cell.cell }}"{% if cell.end %} class="end"{% endif %}>{{ drawn(cell) }}</td>\n'
            '{%- endfor %}\n'
            '    </tr>\n'
            '{{- note(row, piece.headings | length) }}\n'
            '{%- endfor %}\n'
            '  </tbody>\n'
            '</table>\n'
            '{%- endfor %}\n',
        ),
        (
            '{%- if section.table in in_force %}\n'
            '<p class="view" data-table="{{ section.table }}">{{ in_force[section.table].label }}: {{ section.view | join(" · ") if section.view else in_force[section.table].nothing }}{{ in_force[section.table].columns_of }}</p>\n'
            '{%- endif %}\n',
            '{%- if section.rows %}\n',
        ),
        (
            '    <tr data-key="{{ row.key }}">{% for cell in row.cells %}<td>{{ cell | broken }}</td>{% endfor %}</tr>\n'
            '{%- endfor %}\n',
            '    <tr data-key="{{ row.key }}">{% for cell in row.cells %}<td>{{ cell | broken }}</td>{% endfor %}</tr>\n'
            '{{- note(row, section.columns | length) }}\n'
            '{%- endfor %}\n',
        ),
        (
            '</table>\n'
            '{%- for row in section.rows if (section.table, row.key) in pictures %}\n',
            '</table>\n'
            '{%- endif %}\n'
            '{%- for row in section.rows if (section.table, row.key) in pictures %}\n',
        ),
        (
            '{%- endfor %}\n'
            '{%- endif %}\n',
            '{%- endfor %}\n'
            '{%- if section.table in left_out %}\n'
            '{%- set left = left_out[section.table] %}\n'
            '<h3 data-table="{{ section.table }}" data-part="excluded">{{ left.title }} ({{ left.rows | length }})</h3>\n'
            '<table data-table="{{ section.table }}" data-part="excluded">\n'
            '  <thead><tr>{% for heading in left.headings %}<th scope="col">{{ heading | broken }}</th>{% endfor %}</tr></thead>\n'
            '  <tbody>\n'
            '{%- for row in left.rows %}\n'
            '    <tr data-key="{{ row.key }}">{% for cell in row.cells %}<td>{{ cell | broken }}</td>{% endfor %}<td data-cell="reason">{{ row.reason }}</td></tr>\n'
            '{%- endfor %}\n'
            '  </tbody>\n'
            '</table>\n'
            '{%- endif %}\n'
            '{%- endif %}\n',
        ),
    ],
    'tests/test_report_browser.py': [
        (
            '        page.goto(report.as_uri() + "/index.html")\n',
            '        page.goto(report.as_uri() + "/index.html#tab=" + plan["tab"])\n',
        ),
        (
            '                                 "e.querySelectorAll(\'tbody tr\').length])")\n',
            '                                 "e.querySelectorAll(\'tbody tr[data-key]\').length])")\n',
        ),
        (
            '            "#final-body p.final-view", "els => els.map(e => [e.getAttribute(\'data-table\'), e.textContent])")\n',
            '            "#final-body dd[data-filters-of]", "els => els.map(e => [e.getAttribute(\'data-filters-of\'), e.textContent])")\n'
            '        seen["final_above"] = page.eval_on_selector_all("#final-body p.final-view[data-table]", "els => els.map(e => e.textContent)")\n',
        ),
        (
            '            "#final-body table tbody tr",\n',
            '            "#final-body table tbody tr[data-key]",\n',
        ),
        (
            '        opens_on = next(tab["id"] for tab in manifest["tabs"] if tab["first"])\n',
            '        # the first tab with a table shown as events\n'
            '        opens_on = next((tab["id"] for tab in manifest["tabs"] for t in manifest["tables"] if t["tab"] == tab["id"]\n'
            '                         and (t.get("form") or {}).get("shape") == "events"), manifest["tabs"][0]["id"])\n',
        ),
        (
            '        plan = {"events": {}, "grid": None}\n',
            '        plan = {"events": {}, "grid": None, "tab": opens_on}\n',
        ),
        (
            '            line = (f"{form[\'labels\'][\'in_force\']}: "\n'
            '                    + " · ".join(table_view.describe_view(form, combined[tid], table["labels"])\n'
            '                                 + table_view.describe_sort(form, table["default_sort"],\n'
            '                                                            table["labels"])))\n',
            '            line = " · ".join(table_view.describe_view(form, combined[tid], table["labels"])\n'
            '                              + table_view.describe_sort(form, table["default_sort"], table["labels"]))\n',
        ),
        (
            '                      line in final_page, line)\n'
            '        events_seen = [v for v in seen["final_views"] if v[0] in {t["id"] for t in event_tables}]\n'
            '        check("17 a table of events prints the values that were in force",\n'
            '              events_seen == want_views, f"{events_seen} for {want_views}")\n',
            '                      line in final_page.replace("<wbr>", ""), line)\n'
            '        events_seen = [[v[0], v[1].rsplit(" (", 1)[0]] for v in seen["final_views"] if v[0] in {t["id"] for t in event_tables}]\n'
            '        check("17 the closing section prints the values that were in force on a table of events",\n'
            '              all(v in events_seen for v in want_views), f"{events_seen} for {want_views}")\n'
            '        check("17 and they stand there once: no line of them above a table",\n'
            '              seen["final_above"] == [] and len({v[0] for v in seen["final_views"]}) == len(seen["final_views"]),\n'
            '              str(seen["final_above"])[:300])\n',
        ),
        (
            '            # A plain table prints the values in force too: the page says what\n'
            '            # the same rules say in Python.\n',
            '            # So does a plain table with a row in the report and controls: the\n'
            '            # page says what the same rules say in Python.\n',
        ),
        (
            '                labels = table["form"]["labels"]\n'
            '                line = f"{labels[\'in_force\']}: " + (" · ".join(section["view"]) if section["view"]\n'
            '                                                    else labels["no_filter"])\n'
            '                check(f"17 {table[\'id\']}: a plain table prints the values that were in force",\n'
            '                      [table["id"], line] in seen["final_views"], line)\n',
            '                line = " · ".join(section["view"] or [])\n'
            '                stated = [v[1].rsplit(" (", 1)[0] for v in seen["final_views"] if v[0] == table["id"]]\n'
            '                if not table["form"]["controls"] and not stated:\n'
            '                    continue\n'
            '                check(f"17 {table[\'id\']}: a plain table\'s values that were in force stand in the closing section",\n'
            '                      stated == [line], f"{stated} for {line}")\n',
        ),
        (
            '                    check(f"17 {table[\'id\']}: the command line prints the same", line in final_page, line)\n',
            '                    check(f"17 {table[\'id\']}: the command line prints the same", line in final_page.replace("<wbr>", ""), line)\n',
        ),
    ],
    'tests/test_report_browser_tabs.py': [
        (
            "           cells: Array.from(body.querySelectorAll('table.final-table tbody tr')).map(tr =>\n",
            "           cells: Array.from(body.querySelectorAll('table.final-table tbody tr[data-key]')).map(tr =>\n",
        ),
        (
            "           rows: Array.from(body.querySelectorAll('table.final-table tbody tr')).map(tr =>\n",
            "           rows: Array.from(body.querySelectorAll('table.final-table tbody tr[data-key]')).map(tr =>\n",
        ),
        (
            '            check(f"{label}: and says which row they are of",\n'
            '                  len(views) == 1 and views[0].endswith(" · " + line), f"{views} for {line}")\n',
            '            said = [text for tid, text in got["choices"] if tid == rule["table"]]\n'
            '            check(f"{label}: the head of the report says which row they are of; the section only where it is another",\n'
            '                  views == [] and len(said) == 1 and f": {key} (" in said[0], f"{views} {said} for {line}")\n',
        ),
        (
            '            for mine, table in following:\n'
            '                line = filled(labels_of(by_id[mine["table"]])["follows_columns"], {"key": mine["other"]})\n'
            '                views = [html.unescape(re.sub(r"<[^>]+>", "", p)).strip() for t, p in\n'
            '                         re.findall(r\'<p class="view" data-table="([^"]+)">(.*?)</p>\', page, flags=re.S)\n'
            '                         if t == table["id"]]\n'
            '                check(f"23 {table[\'id\']}: the command line says which row its columns are of",\n'
            '                      len(views) == 1 and views[0].endswith(" · " + line), f"{views} for {line}")\n',
            '            check("23 the command line says it at the head too, and above no table",\n'
            '                  not re.findall(r\'<p class="view" data-table=\', page) and len(plain) == len(plan["choices"]), str(plain))\n',
        ),
    ],
    'tests/test_report_browser_variants.py': [
        (
            "           views: Array.from(body.querySelectorAll('p.final-view[data-table]')).map(p =>\n"
            "             [p.getAttribute('data-table'), p.textContent]),\n",
            "           above: Array.from(body.querySelectorAll('p.final-view[data-table]')).map(p => p.textContent),\n"
            "           views: Array.from(body.querySelectorAll('dd[data-filters-of]')).map(p =>\n"
            "             [p.getAttribute('data-filters-of'), p.textContent]),\n",
        ),
        (
            "             rows: Array.from(t.querySelectorAll('tbody tr')).map(tr => [tr.getAttribute('data-key'),\n",
            "             rows: Array.from(t.querySelectorAll('tbody tr[data-key]')).map(tr => [tr.getAttribute('data-key'),\n",
        ),
        (
            '                line = f"{labels_of(table)[\'in_force\']}: " + " · ".join(section.get("view") or [])\n'
            '                check(f"15 {tid}: above them the values that were in force", len(said) == 1\n'
            '                      and said[0].startswith(line), f"{said} for {line}")\n',
            '                line = " · ".join(section.get("view") or [])\n'
            '                check(f"15 {tid}: the values that were in force stand in the closing section, once", len(said) == 1\n'
            '                      and said[0].startswith(line) and not seen["final"]["above"], f"{said} for {line}")\n',
        ),
    ],
    'tests/test_report_builder.py': [
        (
            '                                  "changed": [], "not_chosen": [], "filters": []})\n',
            '                                  "changed": [], "not_chosen": [], "filters": [],\n'
            '                                  "case_interpretation": ""})\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '    check("11 one tab is first", [t["id"] for t in cfg.tabs if t["first"]] == ["rearrangements"])\n',
            '    check("11 one tab is first", [t["id"] for t in cfg.tabs if t["first"]] == ["overview"])\n',
        ),
        (
            '                 ("report_tabs.tsv", "Overview\\tno\\t", "Overview\\tyes\\t"), "first"),\n',
            '                 ("report_tabs.tsv", "Files\\tno\\t", "Files\\tyes\\t"), "first"),\n',
        ),
    ],
    'tests/test_report_forms.py': [
        (
            '            check("17 the page of the command prints the values in force",\n'
            '                  "In force: Show: a view of its own · Min callers 2 · Min reads 3 · Shown is no"\n'
            '                  in text,\n',
            '            check("17 the values in force do not stand above the table: they are in the closing section, where the report has one",\n'
            '                  "In force:" not in text,\n',
        ),
    ],
    'tests/test_report_variant_browser.py': [
        (
            '                 lambda lines: [ln for ln in lines if ln.split("\\t")[1:4:2] != ["label", "not_given"]],\n'
            '                 "no label not_given")):\n',
            '                 lambda lines: [ln for ln in lines if ln.split("\\t")[1:4:2] != ["label", "loading"]],\n'
            '                 "no label loading")):\n',
        ),
        (
            '            check("14 above each table the values that were in force",\n'
            '                  all(f\'<p class="view" data-table="{t["id"]}">{t["form"]["labels"]["in_force"]}: \' in page\n'
            '                      for t in shown))\n',
            '            check("14 the values that were in force do not stand above a table",\n'
            '                  not any(f\'<p class="view" data-table="{t["id"]}">\' in page for t in shown))\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'triage_and_interpretation_v1', '.triageandinterpretation.bak', EDITS))
