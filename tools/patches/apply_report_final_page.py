#!/usr/bin/env python3
"""
The page of the final report, in the order of the drawing of the laboratory.

One page is worked out as a tree, by final_sheet.py for the command line and by
report_sheet.js in the browser (new files, not in this patch), from three asset
tables. The template of the earlier page, bin/report_builder/templates/
final_report.html.j2, is removed. The values in force of every filter, every
version and the excluded rows stand in the tab Files.
"""

import sys

import patchlib

EDITS = {
    'bin/render_final_report.py': [
        (
            'The page that comes out needs no script and no other file. It holds the rows\n'
            'the reader included, in the order of their tables, with the columns the\n'
            'asset tables mark for the final report; the same rows and the same columns\n'
            'the page of the report shows under "Final report". A table the report shows\n'
            'as events is printed in that form: both sides of each event with start and\n'
            'end, its name, its support, and the links to its IGV pages, which lead into\n'
            'the folder of the report. A table the report shows as a browser is printed\n'
            'in the cells of its form, each row with the tier the reader gave it. Under\n'
            'the included rows of a table of findings stand the rows the reader excluded,\n'
            'each with the reason; a table of which only rows were excluded is printed\n'
            'too. What the reader wrote of a finding stands under its row, what the reader\n'
            'wrote of the case at the head; an empty field prints nothing.\n',
            'The page that comes out needs no script and no other file. It is the page the\n'
            'report shows under "Final report", laid out by the same rules from the same\n'
            'asset tables (bin/report_builder/final_sheet.py): the fields of the patient, the\n'
            'line of quality, the circle of the chromosomes beside the diagnostic summary,\n'
            'the strip of the genome with the karyotype, the tables of the findings, the\n'
            'drawings, and what the reader wrote. It holds the rows the reader included and\n'
            'no other; a part without one says so.\n',
        ),
        (
            'at the head of the page and on the standard error. With --strict any of the\n',
            'on the page and on the standard error. With --strict any of the\n',
        ),
        (
            'Beside the rows it states what every final report of the case states\n'
            '(assets/report_final.tsv): the sample, the row chosen in a table on which the\n'
            'reader chooses one with its lines, the values in force of every filter, and\n'
            'the versions. It is as wide as a printed A4 page.\n'
            '\n'
            'The drawings the reader included stand where the page of the report prints\n'
            'them: under the chosen row, under their finding, or in a section of their own.\n'
            'The file of the selection carries each as vector graphics, as it was drawn\n'
            'when the selection was saved; a drawing that holds anything but marks and words\n'
            'is refused.\n',
            'The file of the selection carries each included drawing as vector graphics, as\n'
            'it was drawn when the selection was saved; a drawing that holds anything but\n'
            'marks and words is refused.\n',
        ),
        (
            'import json\n'
            'import os\n'
            'import sys\n',
            'import json\n'
            'import sys\n',
        ),
        (
            'import table_view  # noqa: E402\n'
            'from markupsafe import Markup, escape  # noqa: E402\n',
            'import final_sheet  # noqa: E402\n'
            'from markupsafe import escape  # noqa: E402\n',
        ),
        (
            '__version__ = "0.7.0"\n',
            '__version__ = "0.8.0"\n',
        ),
        (
            'def filled(wording, **values):\n'
            '    """The wording with each {name} replaced by its value."""\n'
            '    for name, value in values.items():\n'
            '        wording = wording.replace("{" + name + "}", str(value))\n'
            '    return wording\n'
            '\n'
            '\n'
            'def shown_as(specs, table, column, value):\n'
            '    """A value in the words of the report (report_value_styles.tsv)."""\n'
            '    styles = (specs[table].get("form") or {}).get("styles") or {}\n'
            '    return ((styles.get(column) or {}).get(value) or {}).get("shown_as", value)\n'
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
            '    return out\n',
            'PAGE = """<!DOCTYPE html>\n'
            '<html lang="en">\n'
            '<head>\n'
            '<meta charset="utf-8">\n'
            '<title>{title}: {case}</title>\n'
            '<style>\n'
            '{style}</style>\n'
            '</head>\n'
            '<body>\n'
            '{page}\n'
            '</body>\n'
            '</html>\n'
            '"""\n',
        ),
        (
            '        drawings = final_report.drawings_of(manifest, model, selection)\n',
            '        drawings = final_report.drawings_of(manifest, selection)\n',
        ),
        (
            '    # A table shown as events is printed in its form. The links of its\n'
            '    # cells lead from the page that is written into the folder of the report.\n'
            '    prefix = os.path.relpath(args.report.resolve(), args.out.resolve().parent)\n'
            '    prefix = "" if prefix == "." else prefix.replace(os.sep, "/") + "/"\n'
            '    specs = {t["id"]: t for t in manifest["tables"]}\n'
            '    columns_of, left_out, printed = {}, {}, {}\n'
            '    general = manifest.get("labels") or {}\n'
            '    chosen_keys = {choice["table"]: choice["key"] for choice in model["choices"]}\n'
            '    for section in model["sections"]:\n'
            '        form = specs[section["table"]].get("form") or {}\n'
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
            '        if form.get("shape") in ("browser", "events"):\n'
            '            # The included rows, then the rows the reader excluded.\n'
            '            pieces = [dict(final_report.printed_form(specs[section["table"]], section,\n'
            '                                                     manifest["words"], prefix, part, words["not_given"]),\n'
            '                           part=part, title=title)\n'
            '                      for part, title, rows in (\n'
            '                          ("row", "", section["rows"]),\n'
            '                          ("excluded", words["excluded"],\n'
            '                           section.get("excluded") or []))\n'
            '                      if rows]\n'
            '            printed[section["table"]] = {"pieces": pieces, "shape": form["shape"]}\n'
            '    # The row chosen in a table on which the reader chooses one is a value\n'
            '    # in force of the report: every included row of the tables that follow\n'
            '    # it was read under it. Its own cells are in the report where the\n'
            '    # reader included the row, like those of any other row.\n'
            '    choices = []\n'
            '    for choice in model["choices"]:\n'
            '        labels = specs[choice["table"]]["form"]["labels"]\n'
            '        same = choice["key"] == choice["start"]\n'
            '        choices.append(dict(\n'
            '            choice, chosen=labels["chosen"],\n'
            '            by=labels["chosen_start"] if same\n'
            '            else filled(labels["chosen_other"], start=choice["start"]),\n'
            '            rerun="" if same or not labels.get("rerun")\n'
            '            else filled(labels["rerun"], key=choice["key"])))\n'
            '    not_chosen = [filled(specs[n["of"]]["form"]["labels"]["not_chosen"], **n)\n'
            '                  for n in model["not_chosen"]]\n'
            '\n'
            '    from jinja2 import Environment, FileSystemLoader, StrictUndefined\n'
            '    env = Environment(loader=FileSystemLoader(str(HERE / "report_builder" / "templates")),\n'
            '                      autoescape=True, undefined=StrictUndefined)\n'
            '    env.filters["broken"] = broken\n'
            '    page = env.get_template("final_report.html.j2").render(\n'
            '        case=manifest["case"], panel=manifest["panel"], build=manifest["build"],\n'
            '        final_statement=manifest["final_statement"],\n'
            '        included=final_report.included(selection),\n'
            '        saved=selection.get("saved") or "not stated",\n'
            '        selection_build=selection.get("build") or "not stated",\n'
            '        sections=model["sections"], missing=model["missing"], changed=model["changed"],\n'
            '        printed=printed, columns_of=columns_of, left_out=left_out, choices=choices,\n'
            '        case_interpretation=model["case_interpretation"],\n'
            '        not_chosen=not_chosen, final=manifest.get("final"), filters=model["filters"],\n'
            '        labels=manifest.get("labels") or {}, tab_labels={t["id"]: t["label"] for t in manifest["tabs"]},\n'
            '        no_filter={t["id"]: ((t.get("form") or {}).get("labels") or {}).get("no_filter", "") for t in manifest["tables"]},\n'
            '        drawings=drawings, gaps={classifier_gaps.OF: [\n'
            '            (shown_as(specs, classifier_gaps.OF, classifier_gaps.NAME, name), filled(general["no_class_for"], lesion="; ".join(lesions)))\n'
            '            for name, lesions in sorted(classifier_gaps.found(manifest, args.report, chosen_keys).items())\n'
            '            if any(r["key"] == name for s in model["sections"] if s["table"] == classifier_gaps.OF for r in s["rows"])]}\n'
            '            if "no_class_for" in general else {})\n',
            '    general, specs = manifest.get("labels") or {}, {t["id"]: t for t in manifest["tables"]}\n'
            '    chosen = {choice["table"]: choice["key"] for choice in model["choices"]}\n'
            '    said = {\n'
            '        "diagnosis": "", "reviewer": "", "date": "", "drawings": drawings["made"], "build": selection.get("build"),\n'
            '        "gaps": {classifier_gaps.OF: {\n'
            '            name: final_sheet.filled(general["no_class_for"], lesion="; ".join(lesions))\n'
            '            for name, lesions in classifier_gaps.found(manifest, args.report, chosen).items()}} if "no_class_for" in general else {}}\n'
            '    tree = final_sheet.sheet(manifest, model, said)\n'
            '    style = (HERE / "report_builder" / "assets" / "css" / "final_report.css").read_text()\n'
            '    page = PAGE.format(case=escape(manifest["case"]), title=escape(general.get("final_title") or "Final report"),\n'
            '                       style=style, page=final_sheet.markup(tree))\n',
        ),
        (
            '    for line in not_chosen:\n',
            '    for line in [final_sheet.filled(specs[n["of"]]["form"]["labels"]["not_chosen"], **n) for n in model["not_chosen"]]:\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.cr-gap { margin: 2px 0 6px; font-weight: 400; font-size: 13px; color: #7a4b00; }\n'
            '.final-gap { margin: 2px 0 6px; font-size: 12px; }\n'
            '.cr-inner { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-left: 5px; vertical-align: 1px; }\n',
            '.cr-gap { margin: 2px 0 6px; font-weight: 400; font-size: 13px; color: #7a4b00; }\n'
            '.cr-inner { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-left: 5px; vertical-align: 1px; }\n',
        ),
        (
            '.final-bar h2 { font-size: 1.4rem; margin: 0 1rem 0 0; }\n'
            '.final-about { color: #495057; margin-bottom: 0.3rem; }\n'
            '.final-warning { background: #fff3cd; border: 1px solid #ffe69c; padding: 0.75rem 1rem; margin: 0.75rem 0; }\n'
            '/* Blocks and charts among the tables of a tab. */\n',
            '.final-bar h2 { font-size: 1.4rem; margin: 0 1rem 0 0; }\n'
            '/* Blocks and charts among the tables of a tab. */\n',
        ),
        (
            '.final-note-row > td { background: #fcfcfd; }\n'
            '/* The final report has the width of a printed page (A4 less its margins) on\n'
            '   the screen too: what the reader sees is what is printed. */\n'
            '#final-body { max-width: 190mm; }\n',
            '/* The rows the reader excluded, in the tab Files. */\n',
        ),
        (
            '.final-under { color: #6c757d; }\n'
            '.final-cards { font-size: 9pt; margin: 0 0 0.3rem; display: flex; flex-wrap: wrap; gap: 0.1rem 1.2rem; }\n'
            '.final-view { color: #495057; font-size: 0.875rem; margin-bottom: 0.4rem; }\n'
            '.final h3 { font-size: 1.1rem; margin-top: 1.5rem; }\n'
            '.final { background: #fff; min-height: 100vh; }\n'
            '.final-drawing { margin: 0.5rem 0 0.7rem; }\n'
            '.final-drawing svg { display: block; width: 100%; height: auto; }\n'
            '.final-drawing[data-drawing-of="circle"] svg { width: 62%; }\n'
            '.final-drawing figcaption { font-size: 8.5pt; color: #45515d; margin-top: 0.2rem; }\n'
            '.final-caption { color: var(--cr-ink); }\n'
            'body.final-open .cr-main, body.final-open .cr-header { display: none; }\n',
            '.final-under { color: #6c757d; }\n'
            '.final-view { color: #495057; font-size: 0.875rem; margin-bottom: 0.4rem; }\n'
            '.final { background: #fff; min-height: 100vh; }\n'
            'body.final-open .cr-main, body.final-open .cr-header { display: none; }\n',
        ),
        (
            '.pv-frame { width: 100%; height: 82vh; border: 1px solid #ced4da; border-radius: 0.25rem; background: #fff; }\n'
            '.final-choice strong { color: #212529; }\n'
            '\n',
            '.pv-frame { width: 100%; height: 82vh; border: 1px solid #ced4da; border-radius: 0.25rem; background: #fff; }\n'
            '\n',
        ),
        (
            '.vb-transcripts td, .vb-transcripts th { word-break: break-word; }\n'
            '.final-excluded-title { font-size: 1rem; margin-top: 1rem; }\n'
            '/* A narrow window: the opened row under the cards, which give it room\n',
            '.vb-transcripts td, .vb-transcripts th { word-break: break-word; }\n'
            '/* A narrow window: the opened row under the cards, which give it room\n',
        ),
        (
            '  .final-note.is-empty, .final-note-row.is-empty { display: none; }\n',
            '  .final-note.is-empty { display: none; }\n',
        ),
        (
            '  .final h3, .final-excluded-title, .final-view { break-after: avoid; break-inside: avoid; }\n'
            '  .cr-header, .final-bar button, .ev-pair, .ch-tip { display: none !important; }\n',
            '  .cr-header, .final-bar, .ev-pair, .ch-tip { display: none !important; }\n',
        ),
        (
            '  body.final-open .cr-main { display: none !important; }\n'
            '  /* a drawing is never cut by the end of a page */\n'
            '  .final-drawing, .final-drawing-row, .final-drawing svg { break-inside: avoid; }\n'
            '  .final-drawing svg { -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n'
            '  .final { padding: 0; }\n',
            '  body.final-open .cr-main { display: none !important; }\n'
            '  .final { padding: 0; }\n',
        ),
        (
            '  .cr-change .cr-kind { display: table; }\n'
            '}\n',
            '  .cr-change .cr-kind { display: table; }\n'
            '}\n'
            '\n'
            '/* the final report on the screen: what only the screen has. The page itself is\n'
            '   styled by final_report.css. */\n'
            '.final { background: #eef1f3; }\n'
            '.final .fr { padding: 9mm 10mm; width: 210mm; max-width: 100%; border: 1px solid var(--cr-line); }\n'
            '#final-count { max-width: 210mm; margin: 0 auto 10px; color: var(--cr-soft); }\n'
            '.fr-tick { display: inline-flex; align-items: center; gap: 4px; margin: 0 8px 0 0; font-size: 8pt; color: #45515d; cursor: pointer; }\n'
            '[data-table][data-key] > td > .fr-tick { float: right; margin: 0 0 0 6px; }\n'
            '.fr-gene > .fr-tick { margin: 0 3px 0 0; }\n'
            '.fr-gene > .fr-tick span { display: none; }\n'
            '.fr-one > .fr-tick { float: right; margin: 0 0 0 6px; }\n'
            '.fr-tools { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 3px 0; }\n'
            '.fr-write { display: block; width: 100%; margin: 2px 0; padding: 3px 6px; border: 1px solid var(--cr-line); border-radius: 4px; background: #fcfcfd; font: inherit; font-size: 8.5pt; resize: vertical; overflow: hidden; }\n'
            '@media screen { .final .fr-note[data-note-of], .final #case-interpretation { display: none; } .final .fr { overflow-x: auto; } }\n'
            '@media print { .final { background: #fff; } .final .fr { border: 0; padding: 0; width: auto; } }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '   *   print    true in the final report: links and words, no control */\n',
            '   *   print    true in the list of excluded rows: the reason of a flag in\n'
            '   *            words, not under the pointer */\n',
        ),
        (
            '      if (ctx.print) {\n'
            '        sides.forEach(function (s) {\n'
            '          td.appendChild(s.href ? el("a", { href: s.href, target: "_blank", rel: "noopener", text: s.label })\n'
            '                                : el("span", { class: "text-muted", text: s.label + ": " + s.none }));\n'
            '          td.appendChild(el("div", { class: "small text-muted", text: s.locus }));\n'
            '        });\n'
            '      } else if (!built.length) {\n',
            '      if (!built.length) {\n',
        ),
        (
            '    if (cell.kind === "tier" || cell.kind === "reason") {\n',
            '    if (cell.kind === "reason") {\n',
        ),
        (
            '      text = ctx[cell.kind] === undefined || ctx[cell.kind] === null ? "" : String(ctx[cell.kind]);\n',
            '      text = ctx.reason === undefined || ctx.reason === null ? "" : String(ctx.reason);\n',
        ),
        (
            '\n'
            '  /* The section of a table shown as a browser in the final report: the\n'
            '   * values in force, the included rows in the cells of its form, then the\n'
            '   * rows that were reviewed and are not reported, each with its reason. */\n'
            '  function browserSection(box, spec, section) {\n'
            '    var form = spec.form, labels = labelsOf(spec), at = {};\n'
            '    section.columns.forEach(function (c, i) { at[c.name] = i; });\n'
            '    function drawn(part, rows) {\n'
            '      var cells = form.cells[part];\n'
            '      return el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": part }, [\n'
            '        el("thead", {}, [el("tr", {}, cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); }))]),\n'
            '        el("tbody", {}, rows.map(function (r, n) {\n'
            '          function get(name) { return r.cells[at[name]]; }\n'
            '          var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true,\n'
            '                      index: n + 1, tier: r.tier, reason: r.reason, nothing: labels.not_given };\n'
            '          var tr = el("tr", { "data-key": r.key }, cells.map(function (c) {\n'
            '            var td = formCell(c, get, ctx);\n'
            '            td.setAttribute("data-cell", c.cell);\n'
            '            form.browser.marks.forEach(function (mark) {\n'
            '              if (mark.places.indexOf(c.cell) < 0 || !meets(mark.test, get)) { return; }\n'
            '              td.appendChild(document.createTextNode(" "));\n'
            '              td.appendChild(markNode(mark, get));\n'
            '            });\n'
            '            return td;\n'
            '          }));\n'
            '          return part === "row" ? [tr, interpretationRow(spec, r, cells.length)] : [tr];\n'
            '        }).reduce(joined, []))]);\n'
            '    }\n'
            '    if (section.rows.length) { box.appendChild(drawn("row", section.rows)); }\n'
            '    if ((section.excluded || []).length) {\n'
            '      box.appendChild(excludedTitle(spec, section));\n'
            '      box.appendChild(drawn("excluded", section.excluded));\n'
            '    }\n'
            '  }\n'
            '\n'
            '  function joined(a, b) { return a.concat(b); }\n',
            '\n'
            '  function joined(a, b) { return a.concat(b); }\n',
        ),
        (
            '  function excludedTitle(spec, section) {\n'
            '    return el("h4", { class: "final-excluded-title", "data-table": section.table,\n'
            '      text: labelsOf(spec).excluded + " (" + section.excluded.length + ")" });\n',
            '  /* The rows of a table that were reviewed and are not reported, each with its\n'
            '   * reason, in the form of the table. They stand in the tab Files; the final\n'
            '   * report prints what the reader included. */\n'
            '  function excludedTable(spec, section) {\n'
            '    var form = spec.form, words = labelsOf(spec), at = {}, printed = form.shape === "events" || form.shape === "browser";\n'
            '    section.columns.forEach(function (c, i) { at[c.name] = i; });\n'
            '    var cells = printed ? form.cells.excluded.filter(function (c) { return c.kind !== "open" && c.kind !== "include"; }) : null, names = form.excluded_columns;\n'
            '    var heads = printed ? cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); })\n'
            '      : names.map(function (n) { return el("th", { scope: "col", title: n, text: section.columns[at[n]].label }); }).concat([el("th", { scope: "col", text: words.reason })]);\n'
            '    return el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": "excluded" }, [\n'
            '      el("thead", {}, [el("tr", {}, heads)]),\n'
            '      el("tbody", {}, section.excluded.map(function (r, n) {\n'
            '        function get(name) { return r.cells[at[name]]; }\n'
            '        if (!printed) {\n'
            '          return el("tr", { "data-key": r.key }, names.map(function (name) { return el("td", { text: get(name) }); })\n'
            '            .concat([el("td", { "data-cell": "reason", text: r.reason || words.not_given })]));\n'
            '        }\n'
            '        var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true, index: n + 1, reason: r.reason, nothing: words.not_given };\n'
            '        return el("tr", { "data-key": r.key }, cells.map(function (c) {\n'
            '          var td = formCell(c, get, ctx);\n'
            '          td.setAttribute("data-cell", c.cell);\n'
            '          ((form.browser || {}).marks || []).forEach(function (mark) {\n'
            '            if (mark.places.indexOf(c.cell) < 0 || !meets(mark.test, get)) { return; }\n'
            '            td.appendChild(document.createTextNode(" "));\n'
            '            td.appendChild(markNode(mark, get));\n'
            '          });\n'
            '          return td;\n'
            '        }));\n'
            '      }))]);\n',
        ),
        (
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
            '\n'
            '  function finalSpecs() {\n',
            '\n'
            '  function finalSpecs() {\n',
        ),
        (
            '  function openFinal() {\n',
            '  /* Gives the model of the final report, once the columns it reads are there. */\n'
            '  function withFinal(done) {\n',
        ),
        (
            '      drawFinal(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final));\n'
            '      if (panels) { panels.final(document.getElementById("final-body")); }\n',
            '      done(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final));\n',
        ),
        (
            '        if (--left === 0) { show(); }\n'
            '      });\n'
            '    });\n'
            '  }\n'
            '\n'
            '  /* A long word in a cell of the final report may break after each mark\n',
            '        if (--left === 0) { show(); }\n'
            '      });\n'
            '    });\n'
            '  }\n'
            '\n'
            '  /* What the reader wrote and drew, for the page: the drawings made for paper,\n'
            '   * and under a classifier what it has no class for. */\n'
            '  function withSaid(done) {\n'
            '    var said = { diagnosis: "", reviewer: "", date: "", drawings: [], gaps: {}, build: null };\n'
            '    gaps(function (found) {\n'
            '      var of = said.gaps[GAPS_OF] = {};\n'
            '      Object.keys(found).forEach(function (name) { of[name] = filled(manifest.labels.no_class_for, { lesion: found[name].join("; ") }); });\n'
            '      if (!panels) { done(said); return; }\n'
            '      panels.printed(function (list) {\n'
            '        said.drawings = list.map(function (d) {\n'
            '          return { id: d.id, title: d.title, said: [d.chosen, d.note].filter(Boolean), caption: d.caption || "", svg: d.svg };\n'
            '        });\n'
            '        done(said);\n'
            '      });\n'
            '    });\n'
            '  }\n'
            '\n'
            '  function openFinal() {\n'
            '    withFinal(function (report) { withSaid(function (said) { drawFinal(report, said); }); });\n'
            '  }\n'
            '\n'
            '  /* A long word in a cell of the final report may break after each mark\n',
        ),
        (
            '  function drawFinal(report) {\n'
            '    var box = document.getElementById("final-body"), always = manifest.final, general = manifest.labels || {};\n',
            '  /* The page of the final report (report_sheet.js), with what only the screen\n'
            '   * has: a box to take a finding out and the fields the reader writes into. */\n'
            '  function drawFinal(report, said) {\n'
            '    var box = document.getElementById("final-body"), labels = manifest.labels || {}, n = selection.count(), d = selection.drawingIds().length;\n'
            '    var top = document.body.classList.contains("final-open") ? window.pageYOffset : 0;\n',
        ),
        (
            '    box.appendChild(el("p", { class: "final-about", text: manifest.final_statement }));\n'
            '    box.appendChild(el("p", { class: "final-about", text: "Case " + manifest.case + " · panel " + manifest.panel +\n'
            '      " · report build " + manifest.build + " · " + selection.count() + " rows included" +\n'
            '      (selection.drawingIds().length ? " · " + selection.drawingIds().length + " drawings" : "") }));\n'
            '    box.appendChild(noteField(general.case_interpretation, report.case_interpretation || "", { id: "case-interpretation" },\n'
            '      function (text) { selection.caseInterpretation = text; }));\n'
            '    if (always && always.sample.length) {\n'
            '      box.appendChild(el("div", { class: "final-part", "data-part": "sample" }, [\n'
            '        el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: general.final_sample }), statedList(always.sample, "data-item")]));\n'
            '    }\n'
            '    /* The row chosen in a table on which the reader chooses one is a\n'
            '     * value in force of the report: the included rows of the tables that\n'
            '     * follow it were read under it. Its own cells are in the report where\n'
            '     * the reader included the row. */\n'
            '    report.choices.forEach(function (choice) {\n'
            '      var labels = labelsOf(specs[choice.table]), same = choice.key === choice.start;\n'
            '      box.appendChild(el("p", { class: "final-view final-choice", "data-choice": choice.table }, [\n'
            '        labels.chosen + ": ", el("strong", { text: choice.key }),\n'
            '        " (" + (same ? labels.chosen_start : filled(labels.chosen_other, { start: choice.start })) + ")" +\n'
            '        (!same && labels.rerun ? ". " + filled(labels.rerun, { key: choice.key }) : "")]));\n'
            '      var more = el("div", { class: "final-part final-chosen", "data-choice-of": choice.table }, [\n'
            '        choice.cards.length ? el("p", { class: "final-cards" }, choice.cards.map(function (c) {\n'
            '          return el("span", { "data-card": c.name }, [c.label + " ", el("strong", { text: c.text })]); })) : "",\n'
            '        statedList(choice.lines, "data-line")]);\n'
            '      box.appendChild(more);\n'
            '    });\n'
            '    if (report.not_chosen.length) {\n'
            '      var other = el("ul");\n'
            '      report.not_chosen.forEach(function (n) { other.appendChild(el("li", { text: filled(labelsOf(specs[n.of]).not_chosen, n) })); });\n'
            '      box.appendChild(el("div", { class: "final-warning", id: "final-not-chosen", role: "alert" }, [other]));\n'
            '    }\n'
            '    if (!report.sections.length) {\n'
            '      box.appendChild(el("p", { class: "final-none", text: "No row is included. Tick Include on the rows that belong in the final report." }));\n'
            '    }\n'
            '    if (report.missing.length || report.changed.length) {\n'
            '      var warn = el("div", { class: "final-warning", role: "alert" }, [el("strong", { text: "The tables have changed since this selection was made." })]);\n'
            '      var list = el("ul");\n'
            '      report.missing.forEach(function (m) { list.appendChild(el("li", { text: "Table " + m.table + ": the included row " + m.key + " is no longer in the table. It is not in this report." })); });\n'
            '      report.changed.forEach(function (c) { list.appendChild(el("li", { text: "Table " + c.table + ", row " + c.key + ", " + c.column + ": was “" + c.was + "”, is now “" + c.is + "”." })); });\n'
            '      warn.appendChild(list);\n'
            '      box.appendChild(warn);\n'
            '    }\n'
            '    var tab = null, shownChoice = {};\n'
            '    report.choices.forEach(function (c) { shownChoice[c.table] = c.key; });\n'
            '    report.sections.forEach(function (section) {\n'
            '      if (section.tab !== tab) {\n'
            '        tab = section.tab;\n'
            '        box.appendChild(el("div", { class: "final-heading final-tab", role: "heading", "aria-level": "3", "data-tab-of": tab,\n'
            '          text: manifest.tabs.filter(function (t) { return t.id === tab; })[0].label }));\n'
            '      }\n'
            '      var spec = specs[section.table], form = spec.form && spec.form.shape === "events" ? spec.form : null;\n'
            '      var table = el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table });\n'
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
            '        table.appendChild(el("thead", {}, [el("tr", {}, section.columns.map(function (c) { return el("th", { scope: "col", title: c.name, text: c.label }); }))]));\n'
            '        table.appendChild(el("tbody", {}, section.rows.map(function (r) {\n'
            '          return [el("tr", { "data-key": r.key }, r.cells.map(function (c) { return el("td", { text: c }); })), interpretationRow(spec, r, section.columns.length)];\n'
            '        }).reduce(joined, [])));\n'
            '        if (section.rows.length) { box.appendChild(table); }\n'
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
            '        return;\n'
            '      }\n'
            '      /* A table shown as events is printed in its form: the cells of the\n'
            '       * row, without its controls; then the rows the reader excluded. */\n'
            '      function drawnEvents(part, rows, into) {\n'
            '        var printed = part === "row" && (form.cells.final || []).length ? "final" : part;\n'
            '        var cells = form.cells[printed].filter(function (c) { return c.kind !== "open" && c.kind !== "include"; });\n'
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
            '      }\n'
            '    });\n'
            '    finalGaps(box);\n'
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
            '    Array.prototype.forEach.call(box.querySelectorAll(".final-table thead, .final-table tbody tr[data-key], .final-items dd"), breakLong);\n',
            '    box.appendChild(el("p", { class: "fr-screen", id: "final-count", text: filled(labels.final_holds, {\n'
            '      findings: filled(n === 1 ? labels.one_finding : labels.n_findings, { n: thousands(n) }), drawings: filled(d === 1 ? labels.one_drawing : labels.n_drawings, { n: d }) }) }));\n'
            '    var page = window.ReportSheet.build(window.ReportSheet.sheet(manifest, report, said), document);\n'
            '    box.appendChild(page);\n'
            '    onScreen(page, report);\n'
            '    box.setAttribute("data-drawings", String(said.drawings.length));\n',
        ),
        (
            '    window.scrollTo(0, 0);\n',
            '    window.scrollTo(0, top);\n',
        ),
        (
            '  /* Under the printed classifiers: what each has no class for. */\n'
            '  function finalGaps(box) {\n'
            '    gaps(function (found) {\n'
            '      var after = box.querySelector(\'.final-table[data-table="\' + GAPS_OF + \'"]\');\n'
            '      if (!after) { return; }\n'
            '      Object.keys(found).sort().forEach(function (name) {\n'
            '        var row = tables[GAPS_OF].rowOf(name);\n'
            '        if (row < 0 || !selection.has(GAPS_OF, name)) { return; }\n'
            '        after.parentNode.insertBefore(el("p", { class: "final-gap", "data-gap-of": name, text: shownAs((specs[GAPS_OF].form || {}).styles, GAPS_NAME, name) + ": " +\n'
            '          filled(manifest.labels.no_class_for, { lesion: found[name].join("; ") }) }), after.nextSibling);\n'
            '      });\n'
            '    });\n',
            '  /* A row was ticked or taken out in the final report itself. */\n'
            '  function putInFinal(table, key, on) {\n'
            '    ensureColumns(table, specs[table].key.concat(specs[table].final_columns), function (problem) {\n'
            '      if (problem) { return; }\n'
            '      selection.set(table, key, on, on ? finalCells(table, tables[table].rowOf(key)) : null);\n'
            '      remember();\n'
            '      if (frames[table]) { frames[table].redraw(); }\n'
            '      openFinal();\n'
            '    });\n'
            '  }\n'
            '\n'
            '  function tickOf(table, key, text) {\n'
            '    var box = el("input", { type: "checkbox", "data-final-of": table, "data-final-key": key, onchange: function () { putInFinal(table, key, box.checked); } });\n'
            '    box.checked = selection.has(table, key);\n'
            '    return el("label", { class: "fr-screen fr-tick", title: text }, [box, el("span", { text: text })]);\n'
            '  }\n'
            '\n'
            '  /* A field of the page the reader writes into: on the screen a box, on paper\n'
            '   * the words of the page. `put` writes the words. */\n'
            '  function writeInto(label, text, attributes, put) {\n'
            '    var area = el("textarea", { class: "fr-screen fr-write", rows: "1", "aria-label": label, placeholder: label });\n'
            '    Object.keys(attributes).forEach(function (name) { area.setAttribute(name, attributes[name]); });\n'
            '    area.value = text;\n'
            '    function grow() { area.style.height = "auto"; if (area.scrollHeight) { area.style.height = area.scrollHeight + 2 + "px"; } }\n'
            '    area.addEventListener("input", function () { put(area.value); grow(); remember(); });\n'
            '    window.setTimeout(grow, 0);\n'
            '    return area;\n'
            '  }\n'
            '\n'
            '  function onScreen(page, report) {\n'
            '    var labels = manifest.labels || {};\n'
            '    /* Each finding with its own switch, and the field for what the reader makes of it. */\n'
            '    Array.prototype.forEach.call(page.querySelectorAll("[data-table][data-key]"), function (node) {\n'
            '      var table = node.getAttribute("data-table"), key = node.getAttribute("data-key"), row = node.tagName === "TR", place = row ? node.lastChild : node;\n'
            '      var gene = node.tagName === "SPAN", name = gene ? node.textContent : "";\n'
            '      var named = gene ? Array.prototype.map.call(node.childNodes, function (n) { return n.cloneNode(true); }) : [];\n'
            '      place.insertBefore(tickOf(table, key, labels.final_take_out), place.firstChild);\n'
            '      if (!specs[table].form || !specs[table].form.findings) { return; }\n'
            '      var words = labelsOf(specs[table]).interpretation, below = gene ? node.closest(".fr-words") : null;\n'
            '      var said = Array.prototype.filter.call((below || node.parentNode).children, function (n) {\n'
            '        return n.getAttribute("data-note-of") === table && n.getAttribute("data-key") === key;\n'
            '      })[0] || null;\n'
            '      function line(text) {\n'
            '        var inside = (gene ? named.map(function (n) { return n.cloneNode(true); }).concat([" "]) : []).concat([el("span", { class: "fr-label", text: words + ": " }), text]);\n'
            '        return row ? el("tr", { class: "fr-note", "data-note-of": table, "data-key": key }, [el("td", { colspan: node.children.length }, inside)])\n'
            '                   : el("div", { class: "fr-note", "data-note-of": table, "data-key": key }, inside);\n'
            '      }\n'
            '      var area = writeInto(gene ? name + ": " + words : words, selection.interpretation(table, key), { "data-interpretation-of": table, "data-row": key }, function (text) {\n'
            '        selection.setInterpretation(table, key, text);\n'
            '        if (said) { said.parentNode.removeChild(said); said = null; }\n'
            '        if (text.trim() !== "") { said = line(text); if (gene) { below.insertBefore(said, area); } else { node.parentNode.insertBefore(said, node.nextSibling); } }\n'
            '      });\n'
            '      if (gene) { below.insertBefore(area, said ? said.nextSibling : null); return; }\n'
            '      var holder = row ? el("tr", { class: "fr-screen" }, [el("td", { colspan: node.children.length }, [area])]) : area;\n'
            '      node.parentNode.insertBefore(holder, (said || node).nextSibling);\n'
            '    });\n'
            '    /* The chosen hypothesis and the drawing of the genome, where they stand. */\n'
            '    var copies = page.querySelector(\'[data-part="karyotype"]\');\n'
            '    if (copies && report.choices.length) {\n'
            '      var choice = report.choices[0], tools = el("div", { class: "fr-screen fr-tools" }, [tickOf(choice.table, choice.key, labels.final_with_karyotype)]);\n'
            '      if (panels) {\n'
            '        var draw = el("input", { type: "checkbox", id: "final-strip", onchange: function () { selection.setDrawing("genome", draw.checked); remember(); openFinal(); } });\n'
            '        draw.checked = selection.hasDrawing("genome");\n'
            '        tools.appendChild(el("label", { class: "fr-tick" }, [draw, el("span", { text: labels.final_with_strip })]));\n'
            '      }\n'
            '      copies.insertBefore(tools, copies.children[1] || null);\n'
            '    }\n'
            '    var whole = page.querySelector("#case-interpretation");\n'
            '    whole.parentNode.insertBefore(writeInto(labels.case_interpretation, selection.caseInterpretation, { "data-writes": "case-interpretation" }, function (text) {\n'
            '      selection.caseInterpretation = text;\n'
            '      whole.textContent = text.trim() === "" ? labels.final_no_interpretation : text;\n'
            '      whole.classList.toggle("fr-open", text.trim() === "");\n'
            '    }), whole.nextSibling);\n'
            '  }\n'
            '\n'
            '  /* What the final report rests on, in the tab Files: the values in force of\n'
            '   * every filter, the versions, and the rows the reader reviewed and does not\n'
            '   * report. */\n'
            '  function drawRecord(node) {\n'
            '    withFinal(function (report) {\n'
            '      var labels = manifest.labels || {}, always = manifest.final || {};\n'
            '      clear(node);\n'
            '      function part(name, title, inside) {\n'
            '        node.appendChild(el("div", { class: "final-part", "data-part": name }, [el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: title })].concat(inside)));\n'
            '      }\n'
            '      if (report.filters.length) {\n'
            '        part("filters", labels.final_filters, [el("p", { class: "final-view", text: labels.final_filters_about }), statedList(report.filters.map(function (f) {\n'
            '          return { id: f.table, label: f.title, text: f.view.length ? f.view.join(" \\u00b7 ") : labelsOf(specs[f.table]).no_filter, under: filled(labels.final_counts, f) };\n'
            '        }), "data-filters-of")]);\n'
            '      }\n'
            '      if ((always.versions || []).length) { part("versions", labels.final_versions, [statedList(always.versions, "data-item")]); }\n'
            '      var left = report.sections.filter(function (s) { return (s.excluded || []).length; });\n'
            '      part("excluded", labels.excluded, left.length ? left.map(function (s) {\n'
            '        return [el("h4", { text: s.title + " (" + s.excluded.length + ")" }), excludedTable(specs[s.table], s)];\n'
            '      }).reduce(joined, []) : [el("p", { class: "final-none", text: labels.excluded_none })]);\n'
            '      Array.prototype.forEach.call(node.querySelectorAll(".final-table thead, .final-table tbody tr[data-key], .final-items dd"), breakLong);\n'
            '    });\n',
        ),
        (
            '    if (panels) { panels.shown(node); }\n'
            '  }\n',
            '    if (panels) { panels.shown(node); }\n'
            '    var record = node.querySelector(\'[data-panel="record"]\');\n'
            '    if (record) { drawRecord(record); }\n'
            '  }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '    }\n'
            '    function figureOf(d) {\n'
            '      var box = el("figure", { class: "final-drawing", "data-drawing-of": d.id });\n'
            '      box.innerHTML = d.svg;\n'
            '      box.appendChild(el("figcaption", {}, [el("strong", { text: d.title }), [d.chosen, d.note].filter(Boolean).map(function (t) { return ". " + t; }).join(""), d.caption ? el("span", { class: "final-caption", text: ". " + d.caption }) : null]));\n'
            '      return box;\n'
            '    }\n'
            '    /* Puts the included drawings into the final report: under their finding\n'
            '     * where it is in the report, else in a section of their own. */\n'
            '    function final(box) {\n'
            '      printed(function (list) {\n'
            '        var rest = [];\n'
            '        list.forEach(function (d) {\n'
            '          var chosen = d.under_choice ? box.querySelector(\'.final-chosen[data-choice-of="\' + d.under_choice + \'"]\') : null, row = null;\n'
            '          if (chosen) { chosen.appendChild(figureOf(d)); return; }\n'
            '          d.findings.forEach(function (f) {\n'
            '            if (row) { return; }\n'
            '            Array.prototype.forEach.call(box.querySelectorAll(\'.final-table[data-table="\' + f[0] + \'"]:not([data-part="excluded"]) tr[data-key]\'), function (tr) { if (tr.getAttribute("data-key") === f[1]) { row = row || tr; } });\n'
            '          });\n'
            '          if (!row) { rest.push(d); return; }\n'
            '          var after = row.nextSibling;\n'
            '          while (after && !after.hasAttribute("data-key")) { after = after.nextSibling; }\n'
            '          row.parentNode.insertBefore(el("tr", { class: "final-drawing-row" }, [el("td", { colspan: row.children.length }, [figureOf(d)])]), after);\n'
            '        });\n'
            '        if (rest.length) {\n'
            '          var part = el("div", { class: "final-part", "data-part": "drawings" }, [el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: words.drawings })].concat(rest.map(figureOf)));\n'
            '          box.insertBefore(part, box.querySelector(\'.final-part[data-part="filters"]\') || box.querySelector(\'.final-part[data-part="versions"]\') || null);\n'
            '        }\n'
            '        box.setAttribute("data-drawings", String(list.length));\n'
            '      });\n'
            '    }\n'
            '    /* Gives the drawings of a saved file what the printer without a browser\n',
            '    }\n'
            '    /* Gives the drawings of a saved file what the printer without a browser\n',
        ),
        (
            '    return { shown: shown, changed: changed, chosen: chosen, viewed: viewed, openRow: openRow, rowClicked: rowClicked, final: final, carry: carry, loaded: changed, printed: printed,\n',
            '    return { shown: shown, changed: changed, chosen: chosen, viewed: viewed, openRow: openRow, rowClicked: rowClicked, carry: carry, loaded: changed, printed: printed,\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'import change_table  # noqa: E402\n'
            'import charts  # noqa: E402\n',
            'import change_table  # noqa: E402\n'
            'import final_sheet  # noqa: E402\n'
            'import charts  # noqa: E402\n',
        ),
        (
            'BRACKETS = re.compile(r"\\[([^\\[\\]]*)\\]")\n'
            'LABEL = "label_"\n',
            'BRACKETS = re.compile(r"\\[([^\\[\\]]*)\\]")\n'
            '# The styles and scripts of the page, copied into every report.\n'
            'CARRIED = ("css/report.css", "css/final_report.css", "js/report_engine.js", "js/report_sheet.js", "js/report_drawings.js",\n'
            '           "js/report_panels.js", "js/report_page.js")\n'
            'LABEL = "label_"\n',
        ),
        (
            '\n'
            'def marked_thousands(text):\n',
            '\n'
            'def final_copies(cfg, inputs, rule_files):\n'
            '    """What the final report says and draws of each hypothesis of the copy\n'
            '    number fit, from the karyotype records the table of the changes is made\n'
            '    from; None where the page has no such part."""\n'
            '    kinds = [f["changes_of"]["kind"] for f in cfg.forms.values() if f["changes_of"]]\n'
            '    if not cfg.sheet or not kinds:\n'
            '        return None\n'
            '    file, rules = drawings.REFERENCES["hg38"]["bands"], drawings.read_rules(cfg.assets)\n'
            '    try:\n'
            '        return final_sheet.copies(cfg.sheet, inputs.get(kinds[0], []),\n'
            '                                  drawings.read_bands(rule_files[file]) if file in (rule_files or {}) else None, rules)\n'
            '    except (KeyError, ValueError) as exc:\n'
            '        raise BuildError(f"the karyotype records of the final report cannot be read: {exc!r}") from exc\n'
            '\n'
            '\n'
            'def marked_thousands(text):\n',
        ),
        (
            '    return {"build": manifest["build"], "builder": manifest["builder"], "panel": manifest["panel"],\n',
            '    return {"build": manifest["build"], "builder": manifest["builder"], "case": manifest["case"], "panel": manifest["panel"],\n',
        ),
        (
            '    for part in ("row", "excluded", "final"):\n',
            '    for part in ("row", "excluded"):\n',
        ),
        (
            '    for rel in ("css/report.css", "js/report_engine.js", "js/report_drawings.js", "js/report_panels.js",\n'
            '                "js/report_page.js"):\n',
            '    for rel in CARRIED:\n',
        ),
        (
            '            final, held, entries, stated, report_values(manifest)) if final is not None else None\n',
            '            final, held, entries, stated, report_values(manifest), cfg.sheet,\n'
            '            final_copies(cfg, inputs, rule_files)) if final is not None else None\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            'def check_overview(manifest, cfg, assets, held, words, problems):\n',
            'def check_overview(manifest, cfg, assets, held, words, problems, inputs, rule_files):\n',
        ),
        (
            '            build_report.report_values(manifest))))\n'
            '    except (overview.OverviewError, tab_parts.PartError, KeyError) as exc:\n',
            '            build_report.report_values(manifest), cfg.sheet, build_report.final_copies(cfg, inputs, rule_files))))\n'
            '    except (overview.OverviewError, tab_parts.PartError, build_report.BuildError, KeyError) as exc:\n',
        ),
        (
            '    own = {"assets/css/report.css": HERE / "assets" / "css" / "report.css",\n'
            '           "assets/js/report_engine.js": HERE / "assets" / "js" / "report_engine.js",\n'
            '           "assets/js/report_page.js": HERE / "assets" / "js" / "report_page.js"}\n',
            '    own = {"assets/" + rel: HERE / "assets" / rel for rel in build_report.CARRIED}\n',
        ),
        (
            '    check_overview(manifest, cfg, assets, held, cfg.words, problems)\n',
            '    check_overview(manifest, cfg, assets, held, cfg.words, problems, inputs, rule_files)\n',
        ),
    ],
    'bin/report_builder/final_report.py': [
        (
            'import re\n'
            'import urllib.parse\n'
            'import xml.etree.ElementTree as ElementTree\n',
            'import re\n'
            'import xml.etree.ElementTree as ElementTree\n',
        ),
        (
            'def drawings_of(manifest: dict, model: dict, selection: dict) -> dict:\n'
            '    """The drawings of a saved selection where the page of the report prints them:\n'
            '    {choice: {table: [drawing]}, row: {(table, key): [drawing]}, rest: [drawing],\n'
            '    lacking: [id], count}. Under the chosen row, under the first of its findings\n'
            '    that is in the report, or in a section of their own in the order of the tabs."""\n',
            'def drawings_of(manifest: dict, selection: dict) -> dict:\n'
            '    """The drawings of a saved selection, in the order of the tabs: {made: [{id,\n'
            '    title, said, caption, svg}], lacking: [id]}. One the file does not carry is\n'
            '    lacking."""\n',
        ),
        (
            '    out = {"choice": {}, "row": {}, "rest": [], "lacking": [], "count": 0}\n'
            '    there = {(s["table"], r["key"]) for s in model["sections"] for r in s["rows"]}\n'
            '    chosen = {c["table"] for c in model["choices"]}\n',
            '    out, lacking = [], []\n',
        ),
        (
            '            out["lacking"].append(name)\n',
            '            lacking.append(name)\n',
        ),
        (
            '        one = {"id": name, "svg": safe_drawing(str(d["svg"]), f"drawing {name}"), "title": str(d.get("title") or ""),\n'
            '               "said": [str(t) for t in (d.get("chosen"), d.get("note")) if t], "caption": str(d.get("caption") or ""),\n'
            '               "tab": d.get("tab")}\n'
            '        out["count"] += 1\n'
            '        under = next((tuple(f) for f in d.get("findings") or [] if tuple(f) in there), None)\n'
            '        if d.get("under_choice") in chosen:\n'
            '            out["choice"].setdefault(d["under_choice"], []).append(one)\n'
            '        elif under:\n'
            '            out["row"].setdefault(under, []).append(one)\n'
            '        else:\n'
            '            out["rest"].append(one)\n'
            '    out["rest"].sort(key=lambda d: order.index(d["tab"]) if d["tab"] in order else len(order))\n'
            '    return out\n'
            '\n'
            '\n'
            'def thousands(text) -> str:\n'
            '    """A whole number with its thousands marked; any other cell as it is\n'
            '    (thousands of report_page.js)."""\n'
            '    t = str(text).strip()\n'
            '    if not re.fullmatch(r"[0-9]+", t):\n'
            '        return str(text)\n'
            '    return re.sub(r"\\B(?=([0-9]{3})+(?![0-9]))", ",", t)\n'
            '\n'
            '\n'
            'def printed_form(spec: dict, section: dict, words, prefix="", part="row", not_given="") -> dict:\n'
            '    """The rows of a section of a table shown as events or as a browser, as\n'
            '    its form draws them: {headings, rows: [{key, cells: [{cell, end,\n'
            '    parts}]}]}. A part is one piece of a cell, {kind, text} with a look for\n'
            '    a badge and an address for a link; the kinds are strong, text, muted,\n'
            '    small, code, badge, flag and link. `prefix` leads from the page that is\n'
            '    written to the folder of the report, so that the links to the IGV pages\n'
            '    hold. `part` is the part of the form that is drawn: "row", the included\n'
            '    rows, or "excluded", the rows the reader reviewed and\n'
            '    does not report. The marks of a browser stand in the cells its form\n'
            '    places them in. It draws what formCell() and browserSection() of\n'
            '    report_page.js draw for the final report."""\n'
            '    form = spec["form"]\n'
            '    styles, units = form.get("styles") or {}, form.get("units") or {}\n'
            '    links = spec.get("links") or {}\n'
            '    words = set(words)\n'
            '    at = {c["name"]: i for i, c in enumerate(section["columns"])}\n'
            '    printed = "final" if part == "row" and form["cells"].get("final") else part\n'
            '    cells = [c for c in form["cells"][printed] if c["kind"] not in ("open", "include")]\n'
            '    marks = (form.get("browser") or {}).get("marks") or []\n'
            '    nothing = (form.get("labels") or {}).get("not_given") or not_given\n'
            '\n'
            '    def style_of(column, value):\n'
            '        return (styles.get(column) or {}).get(value)\n'
            '\n'
            '    def shown_as(column, value):\n'
            '        style = style_of(column, value)\n'
            '        return style["shown_as"] if style else value\n'
            '\n'
            '    def with_unit(column, text):\n'
            '        return thousands(text) + (f" {units[column]}" if units.get(column) else "")\n'
            '\n'
            '    def badge(column, value):\n'
            '        style = style_of(column, value)\n'
            '        return {"kind": "badge", "text": style["shown_as"] if style else value,\n'
            '                "look": style["style"] if style else "plain"}\n'
            '\n'
            '    def small_line(columns, get):\n'
            '        parts = [with_unit(c, shown_as(c, get(c))) for c in columns\n'
            '                 if get(c) not in words]\n'
            '        return [{"kind": "small", "text": " · ".join(parts)}] if parts else []\n'
            '\n'
            '    def locus(chromosome, start, end=None):\n'
            '        text = f"{chromosome}:{thousands(start)}"\n'
            '        return text if end is None or end in words or end == start \\\n'
            '            else f"{text}-{thousands(end)}"\n'
            '\n'
            '    def draw(cell, get, row, number):\n'
            '        c, kind, parts, end = cell["columns"], cell["kind"], [], False\n'
            '        if kind == "index":\n'
            '            parts, end = [{"kind": "text", "text": str(number)}], True\n'
            '        elif kind in ("tier", "reason"):\n'
            '            # What the reader wrote; a row the reader wrote nothing for says so.\n'
            '            text = str(row.get(kind) or "")\n'
            '            parts = [{"kind": "text", "text": text}] if text \\\n'
            '                else [{"kind": "muted", "text": nothing}]\n'
            '        elif kind == "first":\n'
            '            # The first of its columns that states something; where none\n'
            '            # does, the first as it reads.\n'
            '            text = next((get(name) for name in c if get(name) not in words), get(c[0]))\n'
            '            parts = [{"kind": "muted" if text in words else "text", "text": text}]\n'
            '        elif kind == "side":\n'
            '            parts = [{"kind": "strong", "text": get(c[0])}]\n'
            '            if get(c[1]) not in words:\n'
            '                parts.append({"kind": "muted", "text": get(c[1])})\n'
            '            parts.append({"kind": "small", "text": locus(get(c[2]), get(c[3]), get(c[4]))})\n'
            '        elif kind == "pages":\n'
            '            for name in c:\n'
            '                link = links.get(name)\n'
            '                if not link:\n'
            '                    continue\n'
            '                page = get(name)\n'
            '                chromosome = get(link["chromosome"]) if link["chromosome"] else ""\n'
            '                position = get(link["positions"][0]) if link["positions"] else ""\n'
            '                numbered = re.fullmatch(r"[-+]?(\\d+\\.?\\d*|\\.\\d+)(e[-+]?\\d+)?", position.strip(), re.I)\n'
            '                label = link.get("text") or name\n'
            '                if page and page != link.get("none") and page not in words:\n'
            '                    where = (f"#at={urllib.parse.quote(chromosome, safe=\'\')}:"\n'
            '                             f"{urllib.parse.quote(position, safe=\'\')}") if numbered else ""\n'
            '                    parts.append({"kind": "link", "text": label,\n'
            '                                  "href": f"{prefix}{link[\'folder\']}/"\n'
            '                                          f"{urllib.parse.quote(page, safe=\'\')}{where}"})\n'
            '                else:\n'
            '                    parts.append({"kind": "muted",\n'
            '                                  "text": f"{label}: {link.get(\'none\') or \'no page built\'}"})\n'
            '                if link["chromosome"]:\n'
            '                    parts.append({"kind": "small", "text": chromosome\n'
            '                                  + (f":{thousands(position)}" if numbered else "")})\n'
            '        elif kind == "stack":\n'
            '            text = get(c[0])\n'
            '            parts = [{"kind": "muted" if text in words else "text",\n'
            '                      "text": with_unit(c[0], shown_as(c[0], text))}] + small_line(c[1:], get)\n'
            '        elif kind == "named":\n'
            '            text = get(c[0])\n'
            '            if text in words:\n'
            '                parts = [{"kind": "muted", "text": text}]\n'
            '            else:\n'
            '                parts = [{"kind": "strong", "text": text}]\n'
            '                if len(c) > 1 and get(c[1]) not in words:\n'
            '                    parts.append(badge(c[1], get(c[1])))\n'
            '                parts += small_line(c[2:], get)\n'
            '        elif kind == "number":\n'
            '            text, end = get(c[0]), True\n'
            '            parts = [{"kind": "muted" if text in words else "text",\n'
            '                      "text": with_unit(c[0], text)}]\n'
            '        elif kind == "count":\n'
            '            parts = [{"kind": "text", "text": thousands(get(c[0]))}]\n'
            '            if get(c[1]) not in words:\n'
            '                parts.append({"kind": "muted",\n'
            '                              "text": re.sub(r",(?=\\S)", ", ", get(c[1]))})\n'
            '        elif kind == "code":\n'
            '            text = get(c[0])\n'
            '            parts = [{"kind": "muted" if text in words else "code", "text": text}]\n'
            '        elif kind == "badge":\n'
            '            parts = [badge(c[0], get(c[0]))] + small_line(c[1:], get)\n'
            '        elif kind == "flag":\n'
            '            if get(c[0]) == "yes":\n'
            '                parts = [{"kind": "flag", "text": form["labels"]["flag"]}]\n'
            '                if len(c) > 1:\n'
            '                    parts.append({"kind": "small", "text": get(c[1])})\n'
            '        else:\n'
            '            text = get(c[0]) if c else ""\n'
            '            parts = [{"kind": "muted" if text in words else "text",\n'
            '                      "text": with_unit(c[0] if c else "", shown_as(c[0] if c else "", text))}]\n'
            '        return {"cell": cell["cell"], "end": end, "parts": parts}\n'
            '\n'
            '    def stands(mark, get):\n'
            '        """Whether a mark stands on the row (meets() of report_page.js)."""\n'
            '        test = mark.get("test")\n'
            '        if not test:\n'
            '            return True\n'
            '        text = get(test["column"])\n'
            '        return text not in words if test["stated"] else table_view.passes(test["filter"], text)\n'
            '\n'
            '    rows = []\n'
            '    for number, row in enumerate(section["rows"] if part == "row"\n'
            '                                 else section.get("excluded") or [], 1):\n'
            '        def get(name, row=row):\n'
            '            return row["cells"][at[name]]\n'
            '        drawn = []\n'
            '        for cell in cells:\n'
            '            one = draw(cell, get, row, number)\n'
            '            for mark in marks:\n'
            '                if cell["cell"] in mark["places"] and stands(mark, get):\n'
            '                    label = mark["label"]\n'
            '                    for name in mark["columns"]:\n'
            '                        label = label.replace("{" + name + "}", get(name))\n'
            '                    one["parts"].append({"kind": "badge", "text": label,\n'
            '                                         "look": mark["style"]})\n'
            '            drawn.append(one)\n'
            '        rows.append(dict({"key": row["key"], "cells": drawn},\n'
            '                         **({"interpretation": row["interpretation"]} if row.get("interpretation") else {})))\n'
            '    return {"headings": [c["heading"] for c in cells], "rows": rows}\n',
            '        out.append((order.index(d.get("tab")) if d.get("tab") in order else len(order), {\n'
            '            "id": name, "title": str(d.get("title") or ""), "said": [str(t) for t in (d.get("chosen"), d.get("note")) if t],\n'
            '            "caption": str(d.get("caption") or ""), "svg": safe_drawing(str(d["svg"]), f"drawing {name}")}))\n'
            '    out.sort(key=lambda d: d[0])\n'
            '    return {"made": [d for _tab, d in out], "lacking": lacking}\n',
        ),
    ],
    'bin/report_builder/overview.py': [
        (
            'REPORT_VALUES = ("build", "builder", "panel", "igv.js")\n',
            'FIXED = re.compile(r\'^fixed "([^"]+)"$\')\n'
            'REPORT_VALUES = ("build", "builder", "case", "panel", "igv.js")\n',
        ),
        (
            '    text = text.strip()\n'
            '    before = WORDS.match(text)\n',
            '    text = text.strip()\n'
            '    fixed = FIXED.match(text)\n'
            '    if fixed:\n'
            '        return {"kind": "fixed", "text": fixed.group(1), "table": None}\n'
            '    before = WORDS.match(text)\n',
        ),
        (
            '    texts: {key of a row that can be chosen: text}}."""\n'
            '    if value["kind"] == "stated":\n',
            '    texts: {key of a row that can be chosen: text}}."""\n'
            '    if value["kind"] == "fixed":\n'
            '        return {"text": value["text"]}\n'
            '    if value["kind"] == "stated":\n',
        ),
        (
            'FINAL_COLUMNS = ["part", "item", "order", "label", "value", "under", "about"]\n'
            'FINAL_PARTS = ("sample", "filters", "versions")\n',
            'FINAL_COLUMNS = ["part", "item", "order", "label", "value", "unit", "under", "about"]\n'
            'FINAL_PARTS = ("field", "quality", "always", "under", "circle", "filters", "versions")\n'
            'LISTS = {"filters": "tables", "circle": "columns"}   # one item, whose value names several\n',
        ),
        (
            '    """What every final report states, from the asset table: {sample: [items],\n'
            '    versions: [items], filters: [tables]}, or None where the folder has none."""\n',
            '    """What every final report states beside the rows the reader included, from\n'
            '    the asset table: {part: [items]}, the filters and the figures of the circle\n'
            '    as lists of names; None where the folder has no such table."""\n',
        ),
        (
            '        if row["part"] == "filters":\n',
            '        if row["part"] in LISTS:\n',
        ),
        (
            '            wrong = [n for n in names if n not in tables]\n'
            '            if wrong or parts["filters"] or len(set(names)) != len(names):\n'
            '                raise OverviewError(f"{where}: one item, whose value names tables, each once"\n',
            '            wrong = [n for n in names if n not in tables] if row["part"] == "filters" else []\n'
            '            if wrong or parts[row["part"]] or len(set(names)) != len(names):\n'
            '                raise OverviewError(f"{where}: one item, whose value names {LISTS[row[\'part\']]}, each once"\n',
        ),
        (
            '            held = {"id": row["item"], "label": row["label"], "about": row["about"],\n'
            '                    "value": parse_value(row["value"], tables, where),\n',
            '            held = {"id": row["item"], "label": "" if row["label"] == NONE else row["label"], "about": row["about"],\n'
            '                    "value": parse_value(row["value"], tables, where), "unit": "" if row["unit"] == NONE else row["unit"],\n',
        ),
        (
            '    out["filters"] = out["filters"][0] if out["filters"] else []\n',
            '    for part in LISTS:\n'
            '        out[part] = out[part][0] if out[part] else []\n',
        ),
        (
            'def build_final(final, held, entries, stated, about) -> dict:\n',
            'def with_unit(text, unit) -> str:\n'
            '    """A value with its unit: a sign stands at the value, a word after it. Of a\n'
            '    unit A|B, A alone is said of a count of 0, and B of any other."""\n'
            '    if "|" in unit:\n'
            '        none, _, some = unit.partition("|")\n'
            '        return none if text == "0" else f"{text} {some}"\n'
            '    text = re.sub(r"\\B(?=([0-9]{3})+(?![0-9]))", ",", text) if re.fullmatch(r"[0-9]+", text) else text\n'
            '    return f"{text}{unit}" if unit in ("", "%", "x") else f"{text} {unit}"\n'
            '\n'
            '\n'
            'def build_final(final, held, entries, stated, about, sheet=None, copies=None) -> dict:\n',
        ),
        (
            '    filters that is not in this report is left out."""\n'
            '    out = {"filters": [t for t in final["filters"] if entries[t]["status"] == "built" and entries[t].get("form")]}\n'
            '    for part in ("sample", "versions"):\n',
            '    filters that is not in this report is left out; a field of the patient that\n'
            '    is not stated is a blank line; what is always printed is left out where\n'
            '    there is none. `sheet` holds the parts and cells of the page\n'
            '    (final_sheet.read) and `copies` what it says and draws of each hypothesis."""\n'
            '    out = {"filters": [t for t in final["filters"] if entries[t]["status"] == "built" and entries[t].get("form")],\n'
            '           "circle_cards": final["circle"], "under": {}}\n'
            '    nothing = (NONE, NOT_RUN, NOT_APPLICABLE, NOT_STATED, None)\n'
            '    for part in ("field", "quality", "always", "versions"):\n',
        ),
        (
            '            under = value_of(item["under"], held, entries, stated, about, where)["text"] if item["under"] else NONE\n'
            '            out[part].append({"id": item["id"], "label": item["label"], "about": item["about"],\n'
            '                              "text": value_of(item["value"], held, entries, stated, about, where)["text"],\n'
            '                              "under": None if under == NONE else under})\n',
            '            text = value_of(item["value"], held, entries, stated, about, where)["text"]\n'
            '            under = value_of(item["under"], held, entries, stated, about, where)["text"] if item["under"] else None\n'
            '            under = None if under in nothing else under\n'
            '            made = {"id": item["id"], "label": item["label"], "about": item["about"]}\n'
            '            if part == "field":\n'
            '                made["text"] = "" if text in nothing else with_unit(text, item["unit"])\n'
            '            elif part == "always":\n'
            '                if text == "0" or text in nothing:\n'
            '                    continue\n'
            '                made["text"] = with_unit(text, item["unit"]) + (f": {under}" if under else "")\n'
            '            else:\n'
            '                made["text"] = text if text in nothing else with_unit(text, item["unit"])\n'
            '            if part == "versions":\n'
            '                made["under"] = under\n'
            '            out[part].append(made)\n'
            '    # The words beside the heading of a part: NAME of the part, then what is counted.\n'
            '    for item in final["under"]:\n'
            '        text = value_of(item["value"], held, entries, stated, about, f"{FINAL_FILE}, under.{item[\'id\']}")["text"]\n'
            '        if text not in nothing:\n'
            '            out["under"].setdefault(item["id"].partition(".")[0], []).append(f"{text} {item[\'label\']}".strip())\n'
            '    out["under"] = {name: " \\u00b7 ".join(said) for name, said in out["under"].items()}\n'
            '    if sheet:\n'
            '        out.update(sections=[dict(s, tables=[t for t in s["tables"] if entries[t["table"]]["status"] == "built"]) for s in sheet["sections"]],\n'
            '                   cells=sheet["cells"], copies=copies)\n'
            '        out["sections"] = [s for s in out["sections"] if s["tables"]]\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '  excluded_columns  COLUMN|COLUMN: the columns the final report prints of an\n'
            '                excluded row of a plain table of findings, before the reason;\n',
            '  excluded_columns  COLUMN|COLUMN: the columns the list of excluded rows\n'
            '                (part record of the tab Files) gives of an excluded row of a\n'
            '                plain table of findings, before the reason;\n',
        ),
        (
            '                head, foot or the name of a cell of the final report,\n',
            '                head, foot or the name of a cell of an excluded row,\n',
        ),
        (
            'CELL_PARTS = ("row", "record", "excluded", "final")\n',
            'CELL_PARTS = ("row", "record", "excluded")\n',
        ),
        (
            '              "first", "index", "tier", "reason")\n'
            '# The kinds of cell a browser prints in the final report: a table of\n'
            '# included rows (part row) and one of excluded rows (part excluded).\n',
            '              "first", "index", "reason")\n'
            '# The kinds of cell of a row of a browser that is not reported.\n',
        ),
        (
            '               "first", "index", "tier", "reason")\n',
            '               "first", "index", "reason")\n',
        ),
        (
            '        self.read_forms(ids)\n'
            '        self.page_views = []\n',
            '        self.read_forms(ids)\n'
            '        # The parts of the final report and what they say of a row; None where\n'
            '        # the folder of assets has no such tables. It reads its rows with the\n'
            '        # functions of this module.\n'
            '        import final_sheet\n'
            '        self.sheet = final_sheet.read(assets, self.tables, lambda t: {c["column"] for c in self.columns.get(t, [])})\n'
            '        if self.sheet:\n'
            '            self.files.update(final_sections=assets / final_sheet.SECTIONS_FILE, final_cells=assets / final_sheet.CELLS_FILE,\n'
            '                              karyotype_words=assets / final_sheet.WORDS_FILE)\n'
            '        self.page_views = []\n',
        ),
        (
            '        """The columns of a table that the final report prints."""\n'
            '        return self.form_of(table)["report_columns"] or [c["column"] for c in self.columns[table] if c["final"]]\n',
            '        """The columns of a table that the final report prints: those of its\n'
            '        rows, and those the cells of the page are made from."""\n'
            '        own = self.form_of(table)["report_columns"] or [c["column"] for c in self.columns[table] if c["final"]]\n'
            '        return list(dict.fromkeys(own + (self.sheet["columns"].get(table, []) if self.sheet else [])))\n',
        ),
        (
            '            if cell["kind"] in ("open", "pages", "include", "index", "tier") or cell["sort"] \\\n',
            '            if cell["kind"] in ("open", "pages", "include", "index") or cell["sort"] \\\n',
        ),
        (
            '        """A table shown as a browser has the cells of its final report,\n',
            '        """A table shown as a browser has the cells of its excluded rows,\n',
        ),
        (
            '        if not form["cells"]["row"] or form["cells"]["record"]:\n'
            '            raise ConfigError(f"{where}: shape browser: the cells of the final "\n'
            '                              f"report in report_form_cells.tsv (part row), and "\n'
            '                              f"none of the part record")\n',
            '        if not form["cells"]["excluded"] or form["cells"]["row"] or form["cells"]["record"]:\n'
            '            raise ConfigError(f"{where}: shape browser: cells of the part "\n'
            '                              f"excluded in report_form_cells.tsv, and none "\n'
            '                              f"of the parts row and record")\n',
        ),
        (
            '        for part in ("row", "excluded"):\n'
            '            for cell in form["cells"][part]:\n'
            '                if cell["kind"] not in PRINT_KINDS or cell["sort"]:\n'
            '                    raise ConfigError(\n'
            '                        f"report_form_cells.tsv, {table}.{part}.{cell[\'cell\']}: a "\n'
            '                        f"cell of a browser is one of {\', \'.join(PRINT_KINDS)} and "\n'
            '                        f"has no sort")\n'
            '                if cell["kind"] in ("index", "tier", "reason") and cell["columns"] \\\n'
            '                        or cell["kind"] not in ("index", "tier", "reason") \\\n'
            '                        and not cell["columns"]:\n'
            '                    raise ConfigError(\n'
            '                        f"report_form_cells.tsv, {table}.{part}.{cell[\'cell\']}: the "\n'
            '                        f"kinds index, tier and reason read no column, every other "\n'
            '                        f"kind at least one")\n'
            '                named.add(cell["cell"])\n',
            '        for cell in form["cells"]["excluded"]:\n'
            '            if cell["kind"] not in PRINT_KINDS or cell["sort"]:\n'
            '                raise ConfigError(\n'
            '                    f"report_form_cells.tsv, {table}.excluded.{cell[\'cell\']}: a "\n'
            '                    f"cell of a browser is one of {\', \'.join(PRINT_KINDS)} and "\n'
            '                    f"has no sort")\n'
            '            if (cell["kind"] in ("index", "reason")) == bool(cell["columns"]):\n'
            '                raise ConfigError(\n'
            '                    f"report_form_cells.tsv, {table}.excluded.{cell[\'cell\']}: the "\n'
            '                    f"kinds index and reason read no column, every other "\n'
            '                    f"kind at least one")\n'
            '            named.add(cell["cell"])\n',
        ),
        (
            '                                  f"{\', \'.join(stray)}: head, foot or a cell of the "\n'
            '                                  f"final report")\n',
            '                                  f"{\', \'.join(stray)}: head, foot or a cell of "\n'
            '                                  f"an excluded row")\n',
        ),
    ],
    'bin/report_builder/tab_parts.py': [
        (
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs")\n',
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs", "record")\n',
        ),
    ],
    'bin/report_builder/templates/index.html.j2': [
        (
            '<link rel="stylesheet" href="assets/css/report.css">\n'
            '</head>\n',
            '<link rel="stylesheet" href="assets/css/report.css">\n'
            '<link rel="stylesheet" href="assets/css/final_report.css">\n'
            '</head>\n',
        ),
        (
            '<script src="assets/js/report_engine.js"></script>\n'
            '<script src="assets/js/report_drawings.js"></script>\n',
            '<script src="assets/js/report_engine.js"></script>\n'
            '<script src="assets/js/report_sheet.js"></script>\n'
            '<script src="assets/js/report_drawings.js"></script>\n',
        ),
    ],
    'tests/test_report_browser.py': [
        (
            'from urllib.parse import quote\n'
            '\n',
            'from urllib.parse import quote\n'
            '\n'
            'sys.path.insert(0, str(Path(__file__).resolve().parent))\n'
            'import final_report_page  # noqa: E402\n'
            '\n',
        ),
        (
            '        seen["final_sections"] = page.eval_on_selector_all(\n'
            '            "#final-body h3", "els => els.map(e => e.textContent)")\n'
            '        seen["final_rows"] = page.eval_on_selector_all(\n'
            '            "#final-body table", "els => els.map(e => [e.getAttribute(\'data-table\'), "\n'
            '                                 "e.querySelectorAll(\'tbody tr[data-key]\').length])")\n'
            '        seen["final_views"] = page.eval_on_selector_all(\n'
            '            "#final-body dd[data-filters-of]", "els => els.map(e => [e.getAttribute(\'data-filters-of\'), e.textContent])")\n'
            '        seen["final_above"] = page.eval_on_selector_all("#final-body p.final-view[data-table]", "els => els.map(e => e.textContent)")\n'
            '        seen["final_cells"] = page.eval_on_selector_all(\n'
            '            "#final-body table tbody tr[data-key]",\n'
            '            "els => els.map(tr => [tr.parentNode.parentNode.getAttribute(\'data-table\'), "\n'
            '            "tr.getAttribute(\'data-key\'), Array.from(tr.children).map(td => "\n'
            '            "[td.getAttribute(\'data-cell\'), td.textContent, "\n'
            '            "Array.from(td.querySelectorAll(\'a\')).map(a => a.getAttribute(\'href\'))])])")\n',
            '        seen["final_page"] = page.evaluate(final_report_page.READ)\n',
        ),
        (
            '        page.click("#final-close")\n'
            '\n',
            '        page.click("#final-close")\n'
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'files\', \'record\')")\n'
            '        page.wait_for_selector(\'.cr-part:not([hidden]) [data-panel="record"] [data-part="excluded"]\')\n'
            '        seen["final_views"] = page.evaluate(final_report_page.RECORD)["filters"]\n'
            '        view(first_events or tables[0]["id"])\n'
            '\n',
        ),
        (
            '        check("17 the final report: one section per table with rows, with their number",\n'
            '              seen["final_sections"] == [f"{t[\'title\']} ({len(included_rows[t[\'id\']])})"\n'
            '                                         for t in with_rows], str(seen["final_sections"]))\n'
            '        check("17 and the rows themselves",\n'
            '              seen["final_rows"] == [[t["id"], len(included_rows[t["id"]])] for t in with_rows],\n'
            '              str(seen["final_rows"]))\n',
            '        told = final_report_page.read(final_page) if final_page else {"rows": []}\n'
            '        got = seen["final_page"]\n'
            '        wanted = {(t["id"], key_of(t, r)) for t in with_rows for r in included_rows[t["id"]]}\n'
            '        apart = {t["id"] for t in built if t["choice"]}\n'
            '        check("17 the final report holds every included row, and no other",\n'
            '              {tuple(r[:2]) for r in got["rows"]} == {w for w in wanted if w[0] not in apart}, len(got["rows"]))\n'
            '        check("17 the page of the browser is that of the command line: rows cell for cell, parts, lines, words",\n'
            '              all(told.get(k) == got[k] for k in got), [k for k in got if told.get(k) != got[k]])\n',
        ),
        (
            '            want_views.append([tid, line])\n'
            '            if final_page is not None:\n'
            '                check(f"17 {tid}: the command line prints the same values in force",\n'
            '                      line in final_page.replace("<wbr>", ""), line)\n'
            '        events_seen = [[v[0], v[1].rsplit(" (", 1)[0]] for v in seen["final_views"] if v[0] in {t["id"] for t in event_tables}]\n'
            '        check("17 the closing section prints the values that were in force on a table of events",\n',
            '            want_views.append([tid, line])\n'
            '        events_seen = [[v[0], v[1].rsplit(" (", 1)[0]] for v in seen["final_views"] if v[0] in {t["id"] for t in event_tables}]\n'
            '        check("17 the tab Files gives the values that are in force on a table of events",\n',
        ),
        (
            '        check("17 and they stand there once: no line of them above a table",\n'
            '              seen["final_above"] == [] and len({v[0] for v in seen["final_views"]}) == len(seen["final_views"]),\n'
            '              str(seen["final_above"])[:300])\n',
            '        check("17 and they stand there once",\n'
            '              len({v[0] for v in seen["final_views"]}) == len(seen["final_views"]), str(seen["final_views"])[:300])\n',
        ),
        (
            '                check(f"17 {table[\'id\']}: a plain table\'s values that were in force stand in the closing section",\n'
            '                      stated == [line], f"{stated} for {line}")\n'
            '                if final_page is not None:\n'
            '                    check(f"17 {table[\'id\']}: the command line prints the same", line in final_page.replace("<wbr>", ""), line)\n'
            '            for section in model["sections"]:\n',
            '                check(f"17 {table[\'id\']}: a plain table\'s values that are in force stand there too",\n'
            '                      stated == [line], f"{stated} for {line}")\n'
            '            for section in model["sections"]:\n',
        ),
        (
            '                printed = final_report.printed_form(table, section, words)\n'
            '                page_rows = [r for r in seen["final_cells"] if r[0] == table["id"]]\n'
            '                check(f"17 {table[\'id\']}: the rows are printed in the form, the rows of the command line",\n'
            '                      [r[1] for r in page_rows] == [r["key"] for r in printed["rows"]],\n'
            '                      str([r[1] for r in page_rows]))\n',
            '                page_rows = [r for r in got["rows"] if r[0] == table["id"] and len(r[2]) > 1]\n',
        ),
        (
            '                      [r[1] for r in page_rows] == in_tab, f"{[r[1] for r in page_rows]} for {in_tab}")\n'
            '                unlike = []\n'
            '                for page_row, row in zip(page_rows, printed["rows"]):\n'
            '                    for (cell, text, hrefs), mine in zip(page_row[2], row["cells"]):\n'
            '                        want_text = "".join(p["text"] for p in mine["parts"])\n'
            '                        want_hrefs = [p["href"] for p in mine["parts"] if p["kind"] == "link"]\n'
            '                        if (cell != mine["cell"] or squeezed(text) != squeezed(want_text)\n'
            '                                or hrefs != want_hrefs):\n'
            '                            unlike.append(f"{page_row[1]}.{cell}: {text!r} {hrefs} for "\n'
            '                                          f"{want_text!r} {want_hrefs}")\n'
            '                check(f"17 {table[\'id\']}: cell for cell what the command line prints, links included",\n'
            '                      not unlike and len(page_rows) > 0, "; ".join(unlike[:3]))\n'
            '                sides = [c for c in table["form"]["cells"]["final"] or table["form"]["cells"]["row"] if c["kind"] == "side"]\n'
            '                check(f"17 {table[\'id\']}: a side is printed with its start and its end",\n'
            '                      all(len(c["columns"]) == 5 for c in sides) and len(sides) >= 1)\n'
            '\n',
            '                      [r[1] for r in page_rows] == in_tab, f"{[r[1] for r in page_rows]} for {in_tab}")\n'
            '\n',
        ),
    ],
    'tests/test_report_browser_drawings.py': [
        (
            "  return { drawings: Array.from(body.querySelectorAll('.final-drawing')).map(f => {\n"
            "             const row = f.closest('tr.final-drawing-row'), svg = Array.from(f.querySelectorAll('svg')).map(s => s.getBoundingClientRect());\n"
            '             let above = row ? row.previousElementSibling : null;\n'
            "             while (above && !above.hasAttribute('data-key')) { above = above.previousElementSibling; }\n"
            "             return { id: f.dataset.drawingOf, under: above ? [above.closest('table').dataset.table, above.dataset.key]\n"
            "                        : f.closest('.final-chosen') ? ['chosen', f.closest('.final-chosen').dataset.choiceOf]\n"
            "                        : f.closest('.final-part') ? ['section', f.closest('.final-part').dataset.part] : null,\n",
            "  return { drawings: Array.from(body.querySelectorAll('.fr-drawing')).map(f => {\n"
            "             const svg = Array.from(f.querySelectorAll('svg')).map(s => s.getBoundingClientRect());\n"
            "             return { id: f.dataset.drawingOf, under: f.closest('.fr-part').dataset.part,\n",
        ),
        (
            '           events: Array.from(body.querySelectorAll(\'.final-table[data-table="rearrangement_events"] thead th\')).map(h => h.textContent),\n',
            '           events: Array.from(body.querySelectorAll(\'[data-part="rearrangements"] tr[data-key]\')).map(r => r.dataset.key),\n',
        ),
        (
            "           count: body.dataset.drawings, pictures: body.querySelectorAll('svg, img, canvas, figure').length };\n",
            "           count: body.dataset.drawings, pictures: body.querySelectorAll('.fr-part svg, .fr-part img, .fr-part canvas, .fr-part figure').length };\n",
        ),
        (
            '            on.emulate_media(media="print")\n'
            '            got = on.evaluate(FINAL)\n'
            '            on.emulate_media(media="screen")\n'
            '            on.click("#final-close")\n',
            '            on.emulate_media(media="print")\n'
            '            seen_size = on.viewport_size\n'
            '            on.set_viewport_size({"width": 718, "height": 1000})\n'
            '            got = on.evaluate(FINAL)\n'
            '            on.emulate_media(media="screen")\n'
            '            on.set_viewport_size(seen_size)\n'
            '            on.click("#final-close")\n',
        ),
        (
            '        check("16 the genome stands with the chosen hypothesis", where.get("genome") == ["chosen", HYP], where.get("genome"))\n'
            '        check("16 a drawing whose finding is included stands under it", where.get(switches[3]) == ["cn_changes", gene_row] and where.get(switches[4]) == [EVENTS, end_key], where)\n'
            '        rest = [d["id"] for d in on if d["under"] == ["section", "drawings"]]\n'
            '        tab_of = {"circle": "rearrangements", "chromosome": "copy_number", "chart": "quality"}\n',
            '        check("16 the genome stands with the karyotype", where.get("genome") == "karyotype", where.get("genome"))\n'
            '        rest = [d["id"] for d in on if d["under"] == "drawings"]\n'
            '        tab_of = {"circle": "rearrangements", "event": "rearrangements", "chromosome": "copy_number", "gene": "copy_number", "chart": "quality"}\n',
        ),
        (
            '        check("16 the others stand in a section of their own, in the order of the tabs", len(rest) == n - 3 and places == sorted(places), rest)\n',
            '        check("16 the others stand in a section of their own, in the order of the tabs", len(rest) == n - 1 and places == sorted(places), rest)\n',
        ),
        (
            '                check(f"18 the command line, nothing switched on ({name}): no trace of a drawing", ran.returncode == 0 and text and not found and "<svg" not in text and "<figure" not in text, found)\n',
            '                check(f"18 the command line, nothing switched on ({name}): no trace of a drawing", ran.returncode == 0 and text and not found and "<figure" not in text and text.count("<svg") == 1, found)\n',
        ),
        (
            '        heads = seen["final_on"]["events"]\n'
            '        check("27 the printed events begin with the event, without IGV and Flag", heads and heads[0] == "Event" and not {"IGV", "Flag"} & set(heads), heads)\n',
            '        check("27 the printed event is the one the reader included", seen["final_on"]["events"] == [end_key], seen["final_on"]["events"])\n',
        ),
    ],
    'tests/test_report_browser_tabs.py': [
        (
            '\n'
            'REPO = Path(__file__).resolve().parent.parent\n',
            '\n'
            'sys.path.insert(0, str(Path(__file__).resolve().parent))\n'
            'import final_report_page  # noqa: E402\n'
            '\n'
            'REPO = Path(__file__).resolve().parent.parent\n',
        ),
        (
            'FINAL = """() => {\n'
            "  const body = document.getElementById('final-body');\n"
            "  return { sections: Array.from(body.querySelectorAll('h3')).map(e => e.textContent),\n"
            "           views: Array.from(body.querySelectorAll('p.final-view[data-table]')).map(p =>\n"
            "             [p.getAttribute('data-table'), p.textContent]),\n"
            "           cells: Array.from(body.querySelectorAll('table.final-table tbody tr[data-key]')).map(tr =>\n"
            "             [tr.parentNode.parentNode.getAttribute('data-table'), tr.getAttribute('data-key'),\n"
            "              Array.from(tr.parentNode.parentNode.querySelectorAll('thead th')).map(th => th.getAttribute('title')),\n"
            '              Array.from(tr.children).map(td => td.textContent)]),\n'
            "           rows: Array.from(body.querySelectorAll('table.final-table tbody tr[data-key]')).map(tr =>\n"
            "             [tr.parentNode.parentNode.getAttribute('data-table'), tr.getAttribute('data-key')]),\n"
            "           choices: Array.from(body.querySelectorAll('p.final-choice')).map(p => [p.getAttribute('data-choice'), p.textContent]),\n"
            "           pictures: body.querySelectorAll('img, figure, svg').length,\n"
            "           not_chosen: Array.from(body.querySelectorAll('#final-not-chosen li')).map(li => li.textContent),\n"
            "           chosen: Array.from(body.querySelectorAll('.final-chosen')).map(d => [d.getAttribute('data-choice-of'),\n"
            "             Array.from(d.querySelectorAll('[data-card]')).map(c => [c.getAttribute('data-card'), c.querySelector('strong').textContent]),\n"
            "             Array.from(d.querySelectorAll('dd[data-line]')).map(l => [l.getAttribute('data-line'), l.textContent])]),\n"
            "           filters: Array.from(body.querySelectorAll('dd[data-filters-of]')).map(d => [d.getAttribute('data-filters-of'), d.textContent]),\n"
            "           always: Array.from(body.querySelectorAll('dd[data-item]')).map(d => [d.getAttribute('data-item'), d.textContent]),\n"
            "           widest: Array.from(body.querySelectorAll('table, dl')).map(t =>\n"
            "             [t.getAttribute('data-table') || t.className || t.tagName, t.getBoundingClientRect().width]),\n"
            "           none: !!body.querySelector('.final-none') };\n"
            '}"""\n',
            'FINAL = """() => { const body = document.getElementById(\'final-body\'), root = body.querySelector(\'article.fr\'); return Object.assign((""" + final_report_page.READ + """)(), {\n'
            "  pictures: root.querySelectorAll('.fr-part img, .fr-part figure, .fr-part svg').length,\n"
            '  chosen: (root.querySelector(\'[data-part="karyotype"] .fr-under\') || {}).textContent, lines_of_chosen: Array.from(root.querySelector(\'.fr-iscn\').childNodes).map(n => n.textContent),\n'
            "  follows: Array.from(root.querySelectorAll('[data-follows]')).map(p => [p.dataset.follows, p.textContent]),\n"
            '  widest: Array.from(root.querySelectorAll(\'table, dl\')).map(t => [t.className || t.tagName, t.getBoundingClientRect().width]) }); }"""\n',
        ),
        (
            '    import final_report\n'
            '    import report_config as rc\n',
            '    import final_report\n'
            '    import final_sheet\n'
            '    import report_config as rc\n',
        ),
        (
            '            check(f"2 {tid}: the final report holds that row in the section of the table, and nothing else",\n'
            '                  got["final_ticked"]["rows"] == [[tid, got["key"]]]\n'
            '                  and got["final_ticked"]["sections"] == [f"{table[\'title\']} (1)"]\n'
            '                  and not got["final_ticked"]["none"],\n'
            '                  f"{got[\'final_ticked\'][\'rows\']} {got[\'final_ticked\'][\'sections\']}")\n',
            '            apart = tid in {c["table"] for c in plan["choices"]}\n'
            '            check(f"2 {tid}: the final report holds that row, and nothing else",\n'
            '                  bool(got["final_ticked"]["lines_of_chosen"]) if apart\n'
            '                  else {tuple(r[:2]) for r in got["final_ticked"]["rows"]} == {(tid, got["key"])}, f"{got[\'final_ticked\'][\'rows\']}"[:300])\n',
        ),
        (
            '                  got["unticked"] == counted(0) and got["final_unticked"]["rows"] == []\n'
            '                  and got["final_unticked"]["sections"] == [] and got["final_unticked"]["none"],\n'
            '                  f"{got[\'unticked\']} {got[\'final_unticked\'][\'rows\']}")\n',
            '                  got["unticked"] == counted(0) and got["final_unticked"]["rows"] == [] and got["final_unticked"]["lines_of_chosen"] == [],\n'
            '                  f"{got[\'unticked\']} {got[\'final_unticked\'][\'rows\']}"[:300])\n',
        ),
        (
            '\n'
            '        def final_following(label, table, got, key, row_key):\n',
            '\n'
            '        parts_of = {t["table"]: s["kind"] for s in reversed(manifest["final"]["sections"]) for t in s["tables"]}\n'
            '        labels_general = manifest["labels"]\n'
            '\n'
            '        def printed_cells(table, cells):\n'
            '            """The cells of a row on the page of the final report: what\n'
            '            assets/report_final_cells.tsv says of it, or its columns where no\n'
            '            part of the page names its table."""\n'
            '            if table["id"] not in parts_of:\n'
            '                return [" ".join(cells[n].split()) for n in table["final_columns"]]\n'
            '            of = manifest["final"]["cells"][table["id"]]\n'
            '            return [" ".join("".join(final_report_page.text_of(n) for n in final_sheet.cell_nodes(\n'
            '                c["pieces"], cells.get, table["form"]["styles"], set(words))).split()) or labels_general["not_given"]\n'
            '                    for c in of.get("row") or of["summary"]]\n'
            '\n'
            '        def final_following(label, table, got, key, row_key):\n',
        ),
        (
            '            cells are those of the row `key`, and the section says so."""\n',
            '            cells are those of the row `key`, and the page says so."""\n',
        ),
        (
            '            mine = [c for c in got["cells"] if c[0] == table["id"] and c[1] == row_key]\n',
            '            mine = [c for c in got["rows"] if c[0] == table["id"] and c[1] == row_key]\n',
        ),
        (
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
            '                form = [c for c in table["form"]["cells"].get("final") or table["form"]["cells"]["row"]]\n'
            '                ok = len(mine) == 1 and len(mine[0][3]) == len(printed) and all(\n'
            '                    cell["kind"] in ("index", "tier")\n'
            '                    or "".join(text.split()) == "".join("".join(p["text"] for p in one["parts"]).split())\n'
            '                    for cell, text, one in zip(form, mine[0][3], printed))\n'
            '            else:\n'
            '                ok = len(mine) == 1 and mine[0][2] == table["final_columns"] and all(\n'
            '                    cell == (want[name][row] if name in rule["columns"] else store[table["id"]][name][row])\n'
            '                    for name, cell in zip(mine[0][2], mine[0][3]))\n'
            '            check(f"{label}: the final report prints the row of {table[\'id\']} with its columns as they read "\n'
            '                  f"for the chosen row",\n'
            '                  bool(followed) and ok, f"{mine[:1]} for {[want[n][row] for n in followed]}")\n',
            '            cells = {name: want[name][row] if name in rule["columns"] else store[table["id"]][name][row]\n'
            '                     for name in table["final_columns"]}\n'
            "            # The last cell of a variant begins with its tier, which is the reader's (tests/test_report_browser_variants.py).\n"
            '            wanted = printed_cells(table, cells)\n'
            '            ok = bool(mine) and any(len(c[2]) == len(wanted) and c[2][:-1] == wanted[:-1]\n'
            '                                    and c[2][-1].endswith("" if wanted[-1] == labels_general["not_given"] else wanted[-1]) for c in mine)\n',
        ),
        (
            '            views = [text for tid, text in got["views"] if tid == table["id"]]\n'
            '            said = [text for tid, text in got["choices"] if tid == rule["table"]]\n'
            '            check(f"{label}: the head of the report says which row they are of; the section only where it is another",\n'
            '                  views == [] and len(said) == 1 and f": {key} (" in said[0], f"{views} {said} for {line}")\n',
            '            check(f"{label}: the page says which row is chosen, and no line that the columns are of another",\n'
            '                  f": {key} (" in got["chosen"] and got["follows"] == [], f"{got[\'chosen\']} {got[\'follows\']} for {line}")\n',
        ),
        (
            '            check(f"{label}: one section per table, with the number of its rows",\n'
            '                  got["sections"] == [f"{s[\'title\']} ({len(s[\'rows\'])})" for s in model["sections"]],\n'
            '                  f"{got[\'sections\']}")\n'
            '            check(f"{label}: and its rows, in the order of the table",\n'
            '                  got["rows"] == [[s["table"], r["key"]] for s in model["sections"] for r in s["rows"]],\n'
            '                  str(got["rows"])[:300])\n'
            '            lines = []\n'
            '            for one in model["choices"]:\n'
            '                labels = labels_of(by_id[one["table"]])\n'
            '                same = one["key"] == one["start"]\n'
            '                lines.append([one["table"], f"{labels[\'chosen\']}: {one[\'key\']} ("\n'
            '                              + (labels["chosen_start"] if same\n'
            '                                 else filled(labels["chosen_other"], {"start": one["start"]})) + ")"\n'
            '                              + ("" if same or not labels.get("rerun")\n'
            '                                 else ". " + filled(labels["rerun"], {"key": one["key"]}))])\n'
            '            check(f"{label}: the chosen row is a value in force of the report, with how a rerun follows it",\n'
            '                  got["choices"] == lines, f"{got[\'choices\']} for {lines}")\n'
            '            check(f"{label}: the chosen row with its cards and its lines",\n'
            '                  got["chosen"] == [[one["table"], [[c["name"], c["text"]] for c in one["cards"]],\n'
            '                                     [[c["name"], c["text"]] for c in one["lines"]]]\n'
            '                                    for one in model["choices"]], str(got["chosen"])[:400])\n'
            '            check(f"{label}: the values in force of every filter, whether or not a row is included",\n'
            '                  got["filters"] == [[f["table"], " · ".join(f["view"]) + f" ({f[\'included\']} included, "\n'
            '                                      f"{f[\'excluded\']} excluded)"] for f in model["filters"]]\n'
            '                  and len(got["filters"]) >= 5, f"{got[\'filters\']} for {model[\'filters\']}"[:700])\n'
            '            check(f"{label}: the sample and the versions, as the report holds them",\n'
            '                  got["always"] == [[i["id"], i["text"] + (f" ({i[\'under\']})" if i["under"] else "")]\n'
            '                                    for part in ("sample", "versions") for i in manifest["final"][part]],\n'
            '                  str(got["always"])[:400])\n',
            '            held = {(s["table"], r["key"]) for s in model["sections"] for r in s["rows"]}\n'
            '            chosen_rows = {(c["table"], c["key"]) for c in model["choices"]}\n'
            '            check(f"{label}: every included row stands on the page, and no other",\n'
            '                  {tuple(r[:2]) for r in got["rows"]} == held - chosen_rows, str({tuple(r[:2]) for r in got["rows"]} ^ held)[:300])\n'
            '            one = model["choices"][0]\n'
            '            labels, same = labels_of(by_id[one["table"]]), one["key"] == one["start"]\n'
            '            check(f"{label}: the chosen row is said beside its heading",\n'
            '                  got["chosen"] == f"{labels[\'chosen\']}: {one[\'key\']} (" + (labels["chosen_start"] if same\n'
            '                                                                         else filled(labels["chosen_other"], {"start": one["start"]})) + ")", got["chosen"])\n'
            '            lines = {c["name"]: c["text"] for c in one["lines"]}\n'
            '            check(f"{label}: and its lines where it is included", got["lines_of_chosen"] == (\n'
            '                [lines["iscn_karyotype"], lines["iscn_sequence_based"]] if (one["table"], one["key"]) in held else []), got["lines_of_chosen"])\n',
        ),
        (
            '            check(f"{label}: the included rows that belong to a row that is not chosen are said, row by row",\n'
            '                  got["not_chosen"] == wanted, f"{got[\'not_chosen\']} for {wanted}")\n',
            '            check(f"{label}: the included rows that belong to a row that is not chosen are said at the head, row by row",\n'
            '                  got["warnings"][len(model["changed"]):] == [" ".join(w.split()) for w in wanted], f"{got[\'warnings\']} for {wanted}"[:500])\n',
        ),
        (
            '              fresh["none"] and fresh["sections"] == [] and fresh["rows"] == [] and fresh["pictures"] == 0\n'
            '              and len(fresh["chosen"]) == len(plan["choices"]) and fresh["always"], str(fresh)[:300])\n',
            '              fresh["rows"] == [] and fresh["pictures"] == 0 and fresh["lines_of_chosen"] == [] and fresh["lines"], str(fresh)[:300])\n',
        ),
        (
            '            plain = [[t, html.unescape(re.sub(r"<[^>]+>", "", p)).strip()] for t, p in\n'
            '                     re.findall(r\'<p class="view" data-choice="([^"]+)">(.*?)</p>\', page, flags=re.S)]\n'
            '            check("17 it prints the same line of the chosen row", plain == everything["final"]["choices"],\n'
            '                  f"{plain} for {everything[\'final\'][\'choices\']}")\n'
            '            check("23 the command line says it at the head too, and above no table",\n'
            '                  not re.findall(r\'<p class="view" data-table=\', page) and len(plain) == len(plan["choices"]), str(plain))\n'
            '            check("17 the same sections with the same rows",\n'
            '                  all(f"{s[\'title\']} ({len(s[\'rows\'])})" in html.unescape(page) for s in model["sections"])\n'
            '                  and len(re.findall(r\'<tr data-key="\', page)) == total, str(len(re.findall(r\'<tr data-key="\', page))))\n'
            '            check("17 and the values in force of every filter, the sample and the versions",\n'
            '                  [[t, html.unescape(re.sub(r"<[^>]+>", "", d)).strip()] for t, d in\n'
            '                   re.findall(r\'<dd data-filters-of="([^"]+)">(.*?)</dd>\', page, flags=re.S)] == everything["final"]["filters"]\n'
            '                  and [[t, html.unescape(re.sub(r"<[^>]+>", "", d)).strip()] for t, d in\n'
            '                       re.findall(r\'<dd data-item="([^"]+)">(.*?)</dd>\', page, flags=re.S)] == everything["final"]["always"])\n'
            '            check("17 and no picture either", "<img" not in page and "<figure" not in page and "<svg" not in page)\n',
            '            told = final_report_page.read(page)\n'
            '            check("17 the page of the command line is that of the browser: rows cell for cell, parts, lines, words",\n'
            '                  all(told[k] == everything["final"][k] for k in told), [k for k in told if told[k] != everything["final"][k]])\n'
            '            check("17 and no picture either", "<img" not in page and "<figure" not in page)\n',
        ),
    ],
    'tests/test_report_browser_variants.py': [
        (
            'from pathlib import Path\n'
            '\n',
            'from pathlib import Path\n'
            '\n'
            'sys.path.insert(0, str(Path(__file__).resolve().parent))\n'
            'import final_report_page  # noqa: E402\n'
            '\n',
        ),
        (
            'FINAL = """() => {\n'
            "  const body = document.getElementById('final-body');\n"
            "  return { sections: Array.from(body.querySelectorAll('h3')).map(e => e.textContent),\n"
            "           above: Array.from(body.querySelectorAll('p.final-view[data-table]')).map(p => p.textContent),\n"
            "           views: Array.from(body.querySelectorAll('dd[data-filters-of]')).map(p =>\n"
            "             [p.getAttribute('data-filters-of'), p.textContent]),\n"
            "           titles: Array.from(body.querySelectorAll('.final-excluded-title')).map(h =>\n"
            "             [h.getAttribute('data-table'), h.textContent]),\n"
            "           tables: Array.from(body.querySelectorAll('table.final-table[data-part]')).map(t => ({\n"
            "             table: t.getAttribute('data-table'), part: t.getAttribute('data-part'),\n"
            "             headings: Array.from(t.querySelectorAll('thead th')).map(th => th.textContent),\n"
            "             rows: Array.from(t.querySelectorAll('tbody tr[data-key]')).map(tr => [tr.getAttribute('data-key'),\n"
            "               Array.from(tr.children).map(td => [td.getAttribute('data-cell'), td.textContent])]) })) };\n"
            '}"""\n',
            'FINAL = final_report_page.READ\n',
        ),
        (
            '            page.click("#final-close")\n'
            '            return got\n',
            '            page.click("#final-close")\n'
            '            return got\n'
            '\n'
            '        def record():\n'
            '            """What the tab Files says; the tab in view before is in view again."""\n'
            '            at = page.evaluate("() => location.hash")\n'
            '            page.evaluate("() => window.REPORT_PAGE.showTab(\'files\', \'record\')")\n'
            '            page.wait_for_selector(\'.cr-part:not([hidden]) [data-panel="record"] [data-part="excluded"]\')\n'
            '            got = page.evaluate(final_report_page.RECORD)\n'
            '            page.evaluate("(h) => { location.hash = h; }", at)\n'
            '            page.wait_for_timeout(300)\n'
            '            return got\n',
        ),
        (
            '        seen["final"] = final()\n'
            '        with page.expect_download() as download:\n',
            '        seen["final"] = final()\n'
            '        seen["record"] = record()\n'
            '        with page.expect_download() as download:\n',
        ),
        (
            '            def part(final, name):\n'
            '                return next((x for x in final["tables"] if x["table"] == tid and x["part"] == name), None)\n'
            '\n'
            '            def cell(row, name):\n'
            '                return next(text for c, text in row[1] if c == name)\n'
            '\n'
            '            tier_cell = next(c["cell"] for c in form["cells"]["row"] if c["kind"] == "tier")\n'
            '            reason_cell = next(c["cell"] for c in form["cells"]["excluded"] if c["kind"] == "reason")\n',
            '            def lines(final):\n'
            '                """The rows of the table in its part of the page: [key, the cell that begins with the tier]."""\n'
            '                return [[k, cells[-1]] for t_id, k, cells in final["rows"] if t_id == tid and len(cells) > 1]\n',
        ),
        (
            '            rows = (part(one["final"], "row") or {"rows": []})["rows"]\n'
            '            check(f"9 {tid}: the final report holds the row, with that tier or the words that none is stated",\n'
            '                  [r[0] for r in rows] == [a] and cell(rows[0], tier_cell) == (tier or labels["not_given"]),\n'
            '                  str(rows)[:300])\n'
            '            rows = (part(t["tier"]["final"], "row") or {"rows": []})["rows"]\n',
            '            check(f"9 {tid}: the final report holds the row, with that tier where there is one",\n'
            '                  [r[0] for r in lines(one["final"])] == [a] and lines(one["final"])[0][1].startswith(tier or ""), str(lines(one["final"]))[:300])\n'
            '            rows = lines(t["tier"]["final"])\n',
        ),
        (
            '                  t["tier"]["card"]["tier"] == "a made-up tier" and [r[0] for r in rows] == [a]\n'
            '                  and cell(rows[0], tier_cell) == "a made-up tier", str(rows)[:300])\n'
            '            check(f"11 {tid}: unticked, the row is neither included nor excluded and the final report has lost it",\n',
            '                  t["tier"]["card"]["tier"] == "a made-up tier" and [r[0] for r in rows] == [a]\n'
            '                  and rows[0][1].startswith("a made-up tier"), str(rows)[:300])\n'
            '            check(f"11 {tid}: unticked, the row is neither included nor excluded and the final report has lost it",\n',
        ),
        (
            '                  and part(t["unticked"]["final"], "row") is None and header_says(t["unticked"]["header"], 0),\n',
            '                  and lines(t["unticked"]["final"]) == [] and header_says(t["unticked"]["header"], 0),\n',
        ),
        (
            '            rows = (part(t["again"]["final"], "row") or {"rows": []})["rows"]\n',
            '            rows = lines(t["again"]["final"])\n',
        ),
        (
            '                  t["again"]["card"]["tier"] == "a made-up tier" and [r[0] for r in rows] == [a]\n'
            '                  and cell(rows[0], tier_cell) == "a made-up tier", str(rows)[:300])\n'
            '            one = t["excluded"]\n',
            '                  t["again"]["card"]["tier"] == "a made-up tier" and [r[0] for r in rows] == [a]\n'
            '                  and rows[0][1].startswith("a made-up tier"), str(rows)[:300])\n'
            '            one = t["excluded"]\n',
        ),
        (
            '            out_rows = (part(one["final"], "excluded") or {"rows": []})["rows"]\n'
            '            check(f"12 {tid}: the final report lists it under the heading of the form with its number, and the "\n'
            '                  f"reason as the reader wrote it, as text",\n'
            '                  [r[0] for r in out_rows] == [b] and cell(out_rows[0], reason_cell) == "a made-up reason <b>"\n'
            '                  and [tid, f"{labels[\'excluded\']} (1)"] in one["final"]["titles"]\n'
            '                  and [r[0] for r in part(one["final"], "row")["rows"]] == [a], str(out_rows)[:300])\n',
            '            check(f"12 {tid}: the final report holds the included row and not the excluded one",\n'
            '                  [r[0] for r in lines(one["final"])] == [a], str(lines(one["final"]))[:300])\n',
        ),
        (
            '                check(f"15 {tid}: the page heads the section by the number of its included rows",\n'
            '                      f"{table[\'title\']} ({len(section[\'rows\'])})" in seen["final"]["sections"],\n'
            '                      str(seen["final"]["sections"]))\n'
            '                for name in ("row", "excluded"):\n'
            '                    printed = final_report.printed_form(table, section, manifest["words"], part=name)\n'
            '                    page_part = next((x for x in seen["final"]["tables"]\n'
            '                                      if x["table"] == tid and x["part"] == name), {"headings": [], "rows": []})\n'
            '                    check(f"15 {tid}, {name}: the headings of the form, the rows in the order of the table",\n'
            '                          page_part["headings"] == printed["headings"]\n'
            '                          and [r[0] for r in page_part["rows"]] == [r["key"] for r in printed["rows"]],\n'
            '                          f"{[r[0] for r in page_part[\'rows\']]} for {[r[\'key\'] for r in printed[\'rows\']]}")\n'
            '                    unlike = []\n'
            '                    for page_row, row in zip(page_part["rows"], printed["rows"]):\n'
            '                        for (cell_name, text), want in zip(page_row[1], row["cells"]):\n'
            '                            want_text = "".join(p["text"] for p in want["parts"])\n'
            '                            if cell_name != want["cell"] or squeezed(text) != squeezed(want_text):\n'
            '                                unlike.append(f"{page_row[0]}.{cell_name}: {text!r} for {want_text!r}")\n'
            '                    check(f"15 {tid}, {name}: cell for cell what the command line prints: the place, the cells "\n'
            '                          f"of the form, the marks, the tier or the reason",\n'
            '                          not unlike and bool(page_part["rows"]), "; ".join(unlike[:3]))\n'
            '                said = [text for t_id, text in seen["final"]["views"] if t_id == tid]\n',
            '                listed = next((t for t in seen["record"]["excluded"] if t["table"] == tid), {"headings": [], "rows": []})\n'
            '                check(f"15 {tid}: the tab Files lists the excluded row under the headings of the form, with the reason as text",\n'
            '                      listed["headings"] == [c["heading"] for c in form["cells"]["excluded"]]\n'
            '                      and listed["rows"] == [[b, "a made-up reason <b>"]] and f"{table[\'title\']} (1)" in seen["record"]["titles"], str(listed)[:300])\n'
            '                said = [text for t_id, text in seen["record"]["filters"] if t_id == tid]\n',
        ),
        (
            '                check(f"15 {tid}: the values that were in force stand in the closing section, once", len(said) == 1\n'
            '                      and said[0].startswith(line) and not seen["final"]["above"], f"{said} for {line}")\n',
            '                check(f"15 {tid}: and the values that are in force, once", len(said) == 1 and said[0].startswith(line), f"{said} for {line}")\n',
        ),
        (
            '                check("15 with the excluded rows of each table under the heading of its form, the reason as text",\n'
            '                      all(f\'data-part="excluded">{t["form"]["labels"]["excluded"]} (1)</h3>\' in text for t in shown)\n'
            '                      and text.count("a made-up reason &lt;b&gt;") == len(shown) and "<b>" not in text)\n',
            '                told = final_report_page.read(text)\n'
            '                check("15 the page of the command line is that of the browser", all(told[k] == seen["final"][k] for k in told), [k for k in told if told[k] != seen["final"][k]])\n'
            '                check("15 with no excluded row and no reason", "a made-up reason" not in text and text.count("a made-up tier") >= len(shown))\n',
        ),
    ],
    'tests/test_report_builder.py': [
        (
            'ADDRESS = re.compile(r"https?://")\n'
            '\n',
            'ADDRESS = re.compile(r"https?://")\n'
            'WARNED = re.compile(r\'<ul class="fr-warning"[^>]*>(.*?)</ul>\', re.S)\n'
            '\n',
        ),
        (
            '        check("18 the page holds the rows and the statement",\n'
            '              \'<tr data-key="E1"><td>TRA</td><td>ctgA</td><td>1200</td><td>24</td></tr>\' in final\n'
            '              and "This report proposes and signs off nothing." in final\n'
            '              and "3 rows included" in final and "<h2>Events (2)</h2>" in final)\n',
            '        check("18 the page holds the rows, table by table",\n'
            '              \'<tr data-table="events" data-key="E1"><td>TRA</td><td>ctgA</td><td>1200</td><td>24</td></tr>\' in final\n'
            '              and len(re.findall(r"<tr data-table=", final)) == 3 and "<h3>Events</h3>" in final, final[-1500:])\n',
        ),
        (
            '              \'id="stale"\' not in final and \'id="other-build"\' not in final)\n',
            '              \'class="fr-warning"\' not in final)\n',
        ),
        (
            '              \'id="stale"\' in warned and \'id="other-build"\' in warned\n'
            '              and "the included row E99 is no longer in the table" in warned\n'
            '              and warned.index(\'id="stale"\') < warned.index("<h2>"))\n',
            '              "E99" in WARNED.search(warned).group(1) and "0123456789ab" in WARNED.search(warned).group(1)\n'
            '              and warned.index(\'class="fr-warning"\') < warned.index("<table"), str(WARNED.search(warned))[:300])\n',
        ),
    ],
    'tests/test_report_forms.py': [
        (
            ' 17. the rows are printed in the form         both sides with start and end,\n'
            '                                              the links to the IGV pages\n'
            '                                              from where the page is written\n',
            ' 17. the page of the command line             the rows of a table no part of\n'
            '                                              the page names, cell by cell\n',
        ),
        (
            'from pathlib import Path\n'
            '\n',
            'from pathlib import Path\n'
            '\n'
            'sys.path.insert(0, str(Path(__file__).resolve().parent))\n'
            'import final_report_page  # noqa: E402\n'
            '\n',
        ),
        (
            '\n'
            '        printed = final_report.printed_form(events, section, manifest["words"], "the_report/")\n'
            '        check("17 the rows are printed in the form: the cells of a row but the controls",\n'
            '              printed["headings"] == ["IGV", "Side A", "Side B", "Name / tier", "Reads", "Callers",\n'
            '                                      "Confirmed", "Flag"]\n'
            '              and [r["key"] for r in printed["rows"]] == ["X1", "J4"], str(printed["headings"]))\n'
            '        cells = {c["cell"]: c["parts"] for c in printed["rows"][0]["cells"]}\n'
            '        check("17 a side: the name, the band, then the chromosome with start and end",\n'
            '              [p["text"] for p in cells["side_a"]] == ["LOCUSA", "Ap1", "ctgA:98-132"]\n'
            '              and [p["text"] for p in cells["side_b"]] == ["LOCUSB", "Bp1", "ctgB:498-522"],\n'
            '              str(cells["side_a"]))\n'
            '        check("17 the links to the IGV pages, from where the page is written, at the place of each end",\n'
            '              [(p["text"], p.get("href")) for p in cells["pages"] if p["kind"] == "link"]\n'
            '              == [("Page A", "the_report/igv/records/R1.A.html#at=ctgA:100"),\n'
            '                  ("Page B", "the_report/igv/records/R1.B.html#at=ctgB:500")], str(cells["pages"]))\n'
            '        check("17 the name with its tier, the reads with their unit, the callers, the flag with its reason",\n'
            '              [(p["kind"], p["text"]) for p in cells["name"]] == [("strong", "t(A;B)"), ("badge", "top")]\n'
            '              and cells["reads"][0]["text"] == "20 reads"\n'
            '              and [p["text"] for p in cells["callers"]] == ["3", "two, three, one"]\n'
            '              and [(p["kind"], p["text"]) for p in cells["flag"]]\n'
            '              == [("flag", "flag"), ("small", "matched in part (1 of 2 records)")],\n'
            '              f"{cells[\'name\']} {cells[\'reads\']} {cells[\'callers\']} {cells[\'flag\']}")\n'
            '        other_row = {c["cell"]: c["parts"] for c in printed["rows"][1]["cells"]}\n'
            '        check("17 a row without a page says so for each end, with the place",\n'
            '              [p["text"] for p in other_row["pages"]]\n'
            '              == [f"Page A: {NO_PAGE}", "ctgA:800", f"Page B: {NO_PAGE}", "ctgC:50"],\n'
            '              str(other_row["pages"]))\n'
            '        saved = tmp / "saved.selection.json"\n',
            '\n'
            '        saved = tmp / "saved.selection.json"\n',
        ),
        (
            '            check("17 the values in force do not stand above the table: they are in the closing section, where the report has one",\n'
            '                  "In force:" not in text,\n'
            '                  text[text.find("In force"):][:160])\n'
            '            check("17 and the rows in the form, with links that hold from where it was written",\n'
            '                  \'data-form="events"\' in text and "ctgA:98-132" in text.replace("<wbr>", "")\n'
            '                  and re.search(r\'href="\\.\\./moved/igv/records/R1\\.A\\.html#at=ctgA:100"\', text)\n'
            '                  is not None, str(re.findall(r\'href="[^"]*R1[^"]*"\', text)[:2]))\n',
            '            told = final_report_page.read(text)\n'
            '            rows = [r for r in told["rows"] if r[0] == section["table"]]\n'
            '            check("17 a table no part of the page names prints its rows with its columns, in the order of the table",\n'
            '                  [r[1:] for r in rows] == [[r["key"], [" ".join(c.split()) for c in r["cells"]]] for r in section["rows"]], str(rows)[:400])\n',
        ),
    ],
    'tests/test_report_links.py': [
        (
            '        check("17 it states the chosen row in the words of the table, and the row the step took",\n'
            '              \'data-choice="guesses"\' in text and "Chosen guess" in text\n'
            '              and "chosen here; the step took guess 2" in text, text[:0])\n'
            '        check("17 and what a rerun needs", "For a rerun write 1 into the sheet" in text)\n'
            '        check("17 the rows of another choice are listed, each with the guess it belongs to",\n'
            '              \'id="not-chosen"\' in text\n'
            '              and all(f"row {k} belongs to guess 2, not to guess 1" in text for k in of_two))\n'
            '        (tmp / "other_chosen.json").write_text(json.dumps(selection(manifest, {"guesses": ["2"]}, chosen={"guesses": "1"})))\n'
            '        ran, text = render(1)\n'
            '        check("17 on the starting row no rerun is spoken of", "For a rerun" not in text\n'
            '              and "the row the pipeline selected" in text)\n'
            '        ran, text = render(3)\n',
            '        check("17 the rows of another choice are listed at the head, each with the guess it belongs to",\n'
            '              all(f"row {k} belongs to guess 2, not to guess 1" in text for k in of_two)\n'
            '              and text.index("belongs to guess 2") < text.index("<table"))\n'
            '        (tmp / "other_chosen.json").write_text(json.dumps(selection(manifest, {"guesses": ["2"]}, chosen={"guesses": "1"})))\n'
            '        ran, text = render(3)\n'
            '        check("17 nothing is said of another choice where the rows are of the chosen one", "belongs to guess" not in text)\n',
        ),
        (
            '        check("17 nor under another choice", "<figure" not in text and "image/png" not in text)\n'
            '        check("17 the lines of the chosen row stand under it", "data-choice-of=" in text and "data-line=" in text)\n'
            '        ran, _text = render(1, "--strict")\n',
            '        check("17 nor under another choice", "<figure" not in text and "image/png" not in text)\n'
            '        ran, _text = render(1, "--strict")\n',
        ),
    ],
    'tests/test_report_overview.py': [
        (
            '    check("14 the table of what every final report states loads, with its three parts",\n'
            '          final["sample"] and final["versions"] and len(final["filters"]) >= 5)\n',
            '    check("14 the table of what every final report states loads, with its parts",\n'
            '          final["field"] and final["quality"] and final["always"] and final["versions"] and len(final["filters"]) >= 5)\n',
        ),
        (
            '            ("two items at one place", "sex", "order", "2", "twice")):\n',
            '            ("two items at one place", "sex", "order", "1", "twice")):\n',
        ),
    ],
    'tests/test_report_parts.py': [
        (
            '  5. where a saved drawing is printed         under the chosen row, under the\n'
            '     (final_report.drawings_of)               first of its findings that is in\n'
            '                                              the report, or in the section of\n'
            '                                              the drawings, by the order of the\n'
            '                                              tabs; one the file does not carry\n'
            '                                              is named\n',
            '  5. the drawings of a saved selection        by the order of the tabs, each with\n'
            '     in the final report                      its title and its caption; one the\n'
            '     (final_report.drawings_of)               file does not carry is named\n',
        ),
        (
            '    manifest = {"tabs": [{"id": "one"}, {"id": "two"}]}\n'
            '    model = {"sections": [{"table": "a", "rows": [{"key": "k2"}]}], "choices": [{"table": "c"}]}\n'
            '\n',
            '    manifest = {"tabs": [{"id": "one"}, {"id": "two"}]}\n'
            '\n',
        ),
        (
            '    got = final_report.drawings_of(manifest, model, {"drawings": [\n'
            '        one("late"), one("early", tab="one"), one("found", findings=[["a", "k1"], ["a", "k2"]], caption="<b>"), one("gone", findings=[["a", "k1"]]),\n'
            '        one("chosen", under_choice="c"), {"id": "bare"}]})\n'
            '    check("5 under the chosen row, and under the first of its findings that is in the report",\n'
            '          [d["id"] for d in got["choice"]["c"]] == ["chosen"] and [d["id"] for d in got["row"][("a", "k2")]] == ["found"] and got["row"][("a", "k2")][0]["caption"] == "<b>", str(got)[:300])\n'
            '    check("5 the others in the order of the tabs", [d["id"] for d in got["rest"]] == ["early", "late", "gone"], str([d["id"] for d in got["rest"]]))\n'
            '    check("5 one the file does not carry is named, and none is counted for it", got["lacking"] == ["bare"] and got["count"] == 5, str(got["lacking"]))\n'
            '    none = final_report.drawings_of(manifest, model, {})\n'
            '    check("5 a selection without drawings", none["count"] == 0 and not none["rest"] and not none["row"] and not none["choice"], str(none))\n',
            '    got = final_report.drawings_of(manifest, {"drawings": [\n'
            '        one("late"), one("early", tab="one"), one("found", findings=[["a", "k1"], ["a", "k2"]], caption="<b>"), one("chosen", under_choice="c", chosen="guess 1"), {"id": "bare"}]})\n'
            '    check("5 the drawings in the order of the tabs", [d["id"] for d in got["made"]] == ["early", "late", "found", "chosen"], str([d["id"] for d in got["made"]]))\n'
            '    check("5 each with its title, its caption and the choice it is of", got["made"][2]["caption"] == "<b>" and got["made"][3]["said"] == ["guess 1"]\n'
            '          and all(d["svg"].startswith("<svg") for d in got["made"]), str(got)[:300])\n'
            '    check("5 one the file does not carry is named, and none is printed for it", got["lacking"] == ["bare"], str(got["lacking"]))\n'
            '    check("5 a selection without drawings", final_report.drawings_of(manifest, {}) == {"made": [], "lacking": []})\n',
        ),
    ],
    'tests/test_report_quality_tab.py': [
        (
            '              [(i["id"], i["value"]["text"]) for i in block["items"]] == [(k, figures[v]) for k, v in want.items()], block["items"][:2])\n'
            '        line = figures["in_one_line"]\n'
            '        quality_line = {i["id"]: i["value"]["text"] for b in manifest["tab_blocks"] if b["id"] == "quality_line" for i in b["items"]}\n'
            '        check("2 the tab of the case carries the figures on one line, the final report the published line",\n',
            '              [(i["id"], i["value"]["text"]) for i in block["items"]] == [(k, figures[v]) for k, v in want.items()], block["items"][:2])\n'
            '        quality_line = {i["id"]: i["value"]["text"] for b in manifest["tab_blocks"] if b["id"] == "quality_line" for i in b["items"]}\n'
            '        check("2 the tab of the case carries the figures on one line, the final report its own of the same figures",\n',
        ),
        (
            '              and any(i["text"] == line for i in manifest["final"]["sample"]), quality_line)\n',
            '              and [i["text"] for i in manifest["final"]["quality"] if i["id"] in ("depth", "share", "n50")]\n'
            '              == [f"{figures[\'median_depth_per_base\']}x", f"{figures[\'share_at_15\']}%", f"{int(float(figures[\'fragment_n50\'])):,} bases"], quality_line)\n',
        ),
    ],
    'tests/test_report_triage.py': [
        (
            '  4. the final report                       under each table its included rows,\n'
            '                                            then "Excluded: reviewed, not\n'
            '                                            reported" with the reason\n',
            '  4. the final report                       every included row, each with a\n'
            '                                            switch of its own, and no excluded\n'
            '                                            one; the tab Files lists those with\n'
            '                                            their reasons\n',
        ),
        (
            '  8. the command line                       prints the same rows, reasons and\n',
            '  8. the command line                       prints the same rows and\n',
        ),
        (
            '                                            the words on the case stay\n',
            '                                            the words on the case stay. A\n'
            '                                            finding taken out by its switch in\n'
            '                                            the final report is gone from it\n',
        ),
        (
            '\n'
            'import html\n'
            'import json\n',
            '\n'
            'import json\n',
        ),
        (
            'from pathlib import Path\n'
            '\n',
            'from pathlib import Path\n'
            '\n'
            'sys.path.insert(0, str(Path(__file__).resolve().parent))\n'
            'import final_report_page  # noqa: E402\n'
            '\n',
        ),
        (
            'FINAL = """() => { const b = document.getElementById(\'final-body\'); return {\n'
            '  included: Array.from(b.querySelectorAll(\'table.final-table:not([data-part="excluded"]) tr[data-key]\')).map(tr =>\n'
            "    [tr.closest('table').dataset.table, tr.dataset.key]),\n"
            '  excluded: Array.from(b.querySelectorAll(\'table.final-table[data-part="excluded"] tr[data-key]\')).map(tr =>\n'
            '    [tr.closest(\'table\').dataset.table, tr.dataset.key, tr.querySelector(\'[data-cell="reason"]\').textContent]),\n'
            "  titles: Array.from(b.querySelectorAll('.final-excluded-title')).map(h => [h.dataset.table, h.textContent]),\n",
            'FINAL = """() => { const b = document.getElementById(\'final-body\'); return Object.assign((""" + final_report_page.READ + """)(), {\n',
        ),
        (
            "  of_case: b.querySelector('#case-interpretation').value,\n"
            "  widest: Math.max(...Array.from(b.querySelectorAll('table')).map(t => t.getBoundingClientRect().width)),\n"
            '  printed: Array.from(b.querySelectorAll(\'.final-note\')).filter(n => n.getClientRects().length).map(n => n.innerText.trim()) }; }"""\n',
            '  of_case: b.querySelector(\'[data-writes="case-interpretation"]\').value,\n'
            "  switches: Array.from(b.querySelectorAll('[data-final-of]')).map(a => [a.dataset.finalOf, a.dataset.finalKey, a.checked]),\n"
            "  shown: Array.from(b.querySelectorAll('textarea, input')).filter(n => n.getClientRects().length).length,\n"
            '  widest: Math.max(...Array.from(b.querySelectorAll(\'table\')).map(t => t.getBoundingClientRect().width)) }); }"""\n',
        ),
        (
            '            return got\n'
            '\n',
            '            return got\n'
            '\n'
            '        def record():\n'
            '            page.evaluate("() => window.REPORT_PAGE.showTab(\'files\', \'record\')")\n'
            '            page.wait_for_selector(\'.cr-part:not([hidden]) [data-panel="record"] [data-part="excluded"]\')\n'
            '            return page.evaluate(final_report_page.RECORD)\n'
            '\n',
        ),
        (
            '        page.fill("#case-interpretation", "Made-up words on the case <i>\\nin two lines.")\n',
            '        page.fill(\'[data-writes="case-interpretation"]\', "Made-up words on the case <i>\\nin two lines.")\n',
        ),
        (
            '        page.emulate_media(media="screen")\n'
            '        page.set_viewport_size({"width": 1500, "height": 950})\n',
            '        page.emulate_media(media="screen")\n'
            '        page.click("#final-close")\n'
            '        seen["record"] = record()\n'
            '        page.set_viewport_size({"width": 1500, "height": 950})\n',
        ),
        (
            '        page.click("#final-close")\n'
            '        tab = next(t for t in tables if t["findings"])\n',
            '        page.click("#final-close")\n'
            '        seen["loaded_record"] = record()\n'
            '        tab = next(t for t in tables if t["findings"])\n',
        ),
        (
            '        seen["after_clear"] = dict(final(), tab=tab["tab"])\n'
            '        browser.close()\n',
            '        seen["after_clear"] = dict(final(), tab=tab["tab"])\n'
            '        # A row taken out in the final report itself, by its own switch.\n'
            "        switch = page.locator('#final-body [data-final-of]:checked').nth(0)\n"
            '        seen["taken_out"] = [switch.get_attribute("data-final-of"), switch.get_attribute("data-final-key")]\n'
            '        switch.click()\n'
            '        page.wait_for_timeout(900)\n'
            '        seen["after_taken_out"] = page.evaluate(FINAL)\n'
            '        page.click("#final-close")\n'
            '        seen["cleared_record"] = record()\n'
            '        browser.close()\n',
        ),
        (
            '        follow_dropped = [r for r in included if r not in before["included"]]\n'
            '        check("4 every included row is in the final report", not follow_dropped, follow_dropped)\n'
            '        check("4 and every excluded row, with its reason, under its own heading",\n'
            '              sorted(before["excluded"]) == sorted(excluded)\n'
            '              and all(text == "Excluded: reviewed, not reported (1)" for _t, text in before["titles"])\n'
            '              and len(before["titles"]) == len(excluded), (before["excluded"][:3], before["titles"][:3]))\n',
            '\n'
            '        def on_page(got):\n'
            '            """Every included row that can be taken out on the page: each finding, and the chosen hypothesis."""\n'
            '            return [r[:2] for r in got["switches"] if r[2]]\n'
            '        dropped = [r for r in included if r not in on_page(before)]\n'
            '        check("4 every included row is in the final report, each with a switch of its own", not dropped, dropped)\n'
            '        check("4 no excluded row is in it", not [r for r in excluded if r[:2] in [n[:2] for n in before["rows"]]])\n'
            '        listed = [[t["table"], *r] for t in seen["record"]["excluded"] for r in t["rows"]]\n'
            '        check("4 the tab Files lists every excluded row with its reason, table by table with its number",\n'
            '              sorted(listed) == sorted(excluded) and len(seen["record"]["titles"]) == len(excluded)\n'
            '              and all(t.endswith(" (1)") for t in seen["record"]["titles"]), (listed[:3], seen["record"]["titles"][:3]))\n',
        ),
        (
            '              and all(f[2] == "" for f in before["fields"]) and before["of_case"] == "", before["fields"][:4])\n',
            '              and all(f[2] == "" for f in before["fields"]) and before["of_case"] == "", (len(before["fields"]), [r for r in included if r[0] in found and r not in [f[:2] for f in before["fields"]]]))\n',
        ),
        (
            '              seen["empty"]["of_case"] == "" and seen["empty"]["fields"] == [] and seen["empty"]["included"] == [])\n',
            '              seen["empty"]["of_case"] == "" and seen["empty"]["fields"] == [] and seen["empty"]["rows"] == [])\n',
        ),
        (
            '        said = sorted(re.sub(r"\\s+", " ", t) for t in seen["paper"]["printed"])\n'
            '        want = sorted([f"Interpretation of this finding: {t}" for t in texts]\n'
            '                      + ["Interpretation of the case: Made-up words on the case <i> in two lines."])\n',
            '        paper = seen["paper"]\n'
            '        said = sorted(text for _t, _k, text in paper["notes"])\n',
        ),
        (
            '              said == want and 0 < len(texts) < len(written["fields"]), (said[:3], want[:3]))\n',
            '              len(said) == len(texts) and 0 < len(texts) < len(written["fields"])\n'
            '              and all(any(s.endswith(f"Interpretation of this finding: {t}") for s in said) for t in texts)\n'
            '              and paper["texts"]["case"] == "Made-up words on the case <i> in two lines.", (said[:3], texts[:3]))\n'
            '        check("6 and no field, box or switch", paper["shown"] == 0, paper["shown"])\n',
        ),
        (
            '              seen["cleared"]["included"] == [] and seen["cleared"]["excluded"] == [] and seen["cleared"]["of_case"] == "")\n',
            '              seen["cleared"]["rows"] == [] and on_page(seen["cleared"]) == [] and seen["cleared"]["of_case"] == "")\n',
        ),
        (
            '              all(seen["loaded"][part] == written[part] for part in ("included", "excluded", "fields", "of_case")))\n',
            '              all(seen["loaded"][part] == paper[part] for part in ("rows", "notes", "fields", "of_case", "switches"))\n'
            '              and seen["loaded_record"] == seen["record"])\n',
        ),
        (
            '            parts = re.findall(r\'<table data-table="([^"]+)"([^>]*)>(.*?)</table>\', text, flags=re.S)\n'
            '            keys = [[t, html.unescape(k)] for t, a, body in parts if \'data-part="excluded"\' not in a\n'
            '                    for k in re.findall(r\'<tr data-key="([^"]*)"\', body)]\n'
            '            left = [[t, html.unescape(k), html.unescape(re.sub(r"<[^>]+>", "", r)).strip()] for t, a, body in parts\n'
            '                    if \'data-part="excluded"\' in a\n'
            '                    for k, r in re.findall(r\'<tr data-key="([^"]*)">.*?<td data-cell="reason"[^>]*>(.*?)</td>\', body, flags=re.S)]\n'
            '            check("8 the same included rows", keys == written["included"], keys[:3])\n'
            '            check("8 the same excluded rows with their reasons", left == written["excluded"], (left[:3], written["excluded"][:3]))\n'
            '            check("8 the same interpretations, as text, and none for an empty field",\n'
            '                  [html.unescape(t) for t in re.findall(r"data-interpretation>(.*?)</span>", text, flags=re.S)] == texts\n'
            '                  and text.count("Interpretation of this finding") == len(texts))\n'
            '            check("8 the words on the case at the head, as text",\n'
            '                  "Made-up words on the case &lt;i&gt;\\nin two lines." in text\n'
            '                  and text.index(\'id="case-interpretation"\') < text.index("<table"))\n',
            '            told = final_report_page.read(text)\n'
            '            check("8 the same rows, cell for cell", told["rows"] == paper["rows"], str([(a, b) for a, b in zip(told["rows"], paper["rows"]) if a != b][:2]))\n'
            '            check("8 the same interpretations, as text, and none for an empty field", told["notes"] == paper["notes"] and "Made-up words on the case &lt;i&gt;\\nin two lines." in text\n'
            '                  and text.count("Interpretation of this finding") == len(texts), told["notes"][:2])\n'
            '            check("8 the same parts, the same lines at the head, the same words on the case",\n'
            '                  all(told[k] == paper[k] for k in ("parts", "lines", "warnings", "texts")), [(told[k], paper[k]) for k in ("parts", "lines", "warnings", "texts") if told[k] != paper[k]][:1])\n'
            '            check("8 no reason of an excluded row", "made-up reason" not in text)\n',
        ),
        (
            '        check("8 fields that hold spaces only print nothing", (tmp / "blank.html").is_file()\n'
            '              and "Interpretation of" not in (tmp / "blank.html").read_text())\n',
            '        told = final_report_page.read((tmp / "blank.html").read_text()) if (tmp / "blank.html").is_file() else {"notes": None}\n'
            '        check("8 fields that hold spaces only print nothing", told["notes"] == [] and told["texts"]["case"] == seen["empty"]["texts"]["case"], told["notes"])\n',
        ),
        (
            '              all(after[part] == [r for r in written[part] if r[0] not in gone] for part in ("included", "excluded", "fields"))\n'
            '              and after["of_case"] == written["of_case"] and any(r[0] in gone for r in written["included"]), after["included"][:4])\n',
            '              all(after[part] == [r for r in paper[part] if r[0] not in gone] for part in ("rows", "notes", "fields", "switches") if part != "switches")\n'
            '              and after["of_case"] == written["of_case"] and any(r[0] in gone for r in paper["rows"])\n'
            '              and [t["table"] for t in seen["cleared_record"]["excluded"]] == [t["table"] for t in seen["record"]["excluded"] if t["table"] not in gone], after["rows"][:4])\n'
            '        out_of = seen["taken_out"]\n'
            '        check("9 a finding taken out by its switch in the final report is gone from it, and nothing else is",\n'
            '              seen["after_taken_out"]["rows"] == [r for r in after["rows"] if r[:2] != out_of]\n'
            '              and [s for s in seen["after_taken_out"]["switches"] if s[2]] == [s for s in after["switches"] if s[2] and s[:2] != out_of], out_of)\n',
        ),
    ],
    'tests/test_report_variant_browser.py': [
        (
            ' 13. the cells of a form, drawn                    the place, the first\n'
            '                                                   column that states\n'
            '                                                   something, the tier and\n'
            '                                                   the reason, "not stated",\n'
            '                                                   the marks in their cells\n'
            ' 14. the example, a saved selection                the included rows, then the\n'
            '                                                   excluded ones under their\n'
            '                                                   heading, each table once\n',
            ' 14. the example, a saved selection                the included rows with the\n'
            '                                                   tier of the one that has\n'
            '                                                   it, and no excluded one\n',
        ),
        (
            'from pathlib import Path\n'
            '\n',
            'from pathlib import Path\n'
            '\n'
            'sys.path.insert(0, str(Path(__file__).resolve().parent))\n'
            'import final_report_page  # noqa: E402\n'
            '\n',
        ),
        (
            '        kinds = {part: [c["kind"] for c in form["cells"][part]] for part in ("row", "excluded")}\n'
            '        check(f"1 {tid}: the cells of its final report end on the tier, those of an excluded row on the reason, "\n'
            '              f"and both begin with the place of the row",\n'
            '              kinds["row"][:1] == ["index"] and kinds["row"][-1:] == ["tier"]\n'
            '              and kinds["excluded"][:1] == ["index"] and kinds["excluded"][-1:] == ["reason"]\n'
            '              and not form["cells"]["record"], str(kinds))\n',
            '        kinds = [c["kind"] for c in form["cells"]["excluded"]]\n'
            '        check(f"1 {tid}: the cells of an excluded row begin with the place of the row and end on the reason, and it has "\n'
            '              f"no others", kinds[:1] == ["index"] and kinds[-1:] == ["reason"]\n'
            '              and not form["cells"]["record"] and not form["cells"]["row"], str(kinds))\n',
        ),
        (
            '\n'
            '        # ---- 13 ---------------------------------------------------------------\n'
            '        made_spec = {"links": {}, "form": {\n'
            '            "styles": {}, "labels": {"not_given": "nothing written"},\n'
            '            "cells": {\n'
            '                "row": [{"cell": "number", "heading": "#", "kind": "index", "columns": []},\n'
            '                        {"cell": "what", "heading": "What", "kind": "first", "columns": ["a", "b"]},\n'
            '                        {"cell": "tier", "heading": "Tier", "kind": "tier", "columns": []}],\n'
            '                "excluded": [{"cell": "number", "heading": "#", "kind": "index", "columns": []},\n'
            '                             {"cell": "what", "heading": "What", "kind": "first", "columns": ["a", "b"]},\n'
            '                             {"cell": "why", "heading": "Why", "kind": "reason", "columns": []}]},\n'
            '            "browser": {"marks": [\n'
            '                {"name": "one", "places": ["head", "what"], "label": "said of {b}", "style": "warm",\n'
            '                 "columns": ["b"], "test": {"column": "c", "stated": False,\n'
            '                                            "filter": {"kind": "in", "values": ["yes"]}}},\n'
            '                {"name": "two", "places": ["what"], "label": "stated", "style": "plain", "columns": [],\n'
            '                 "test": {"column": "c", "stated": True}},\n'
            '                {"name": "three", "places": ["foot"], "label": "never in a cell", "style": "cool",\n'
            '                 "columns": [], "test": None}]}}}\n'
            '        section = {"columns": [{"name": n, "label": n} for n in ("a", "b", "c")],\n'
            '                   "rows": [{"key": "k1", "cells": ["A1", "B1", "yes"], "tier": "made-up tier"},\n'
            '                            {"key": "k2", "cells": [".", "B2", "."]},\n'
            '                            {"key": "k3", "cells": [".", "not assessed", "no"], "tier": ""}],\n'
            '                   "excluded": [{"key": "k4", "cells": ["A4", "B4", "."], "reason": "made-up reason"},\n'
            '                                {"key": "k5", "cells": ["A5", "B5", "."], "reason": ""}]}\n'
            '        drawn = final_report.printed_form(made_spec, section, [".", "not assessed", ""])\n'
            '\n'
            '        def texts(row):\n'
            '            return [[(p["kind"], p["text"]) + ((p["look"],) if p["kind"] == "badge" else ()) for p in c["parts"]]\n'
            '                    for c in row["cells"]]\n'
            '\n'
            '        check("13 the headings of the form", drawn["headings"] == ["#", "What", "Tier"])\n'
            '        check("13 the place of the row; the first column that states something; the tier; the marks that "\n'
            '              "stand on the row, in the cell the form places them in",\n'
            '              texts(drawn["rows"][0]) == [[("text", "1")],\n'
            '                                          [("text", "A1"), ("badge", "said of B1", "warm"), ("badge", "stated", "plain")],\n'
            '                                          [("text", "made-up tier")]], str(texts(drawn["rows"][0])))\n'
            '        check("13 the second column where the first states nothing; no mark that does not stand; a row "\n'
            '              "without a tier says so",\n'
            '              texts(drawn["rows"][1]) == [[("text", "2")], [("text", "B2")], [("muted", "nothing written")]],\n'
            '              str(texts(drawn["rows"][1])))\n'
            '        check("13 where no column states anything, the first as it reads; an empty tier says so",\n'
            '              texts(drawn["rows"][2]) == [[("text", "3")], [("muted", "."), ("badge", "stated", "plain")],\n'
            '                                          [("muted", "nothing written")]], str(texts(drawn["rows"][2])))\n'
            '        out_rows = final_report.printed_form(made_spec, section, [".", "not assessed", ""], part="excluded")\n'
            '        check("13 the excluded rows in their own cells, each with its reason, counted from one",\n'
            '              out_rows["headings"] == ["#", "What", "Why"]\n'
            '              and [texts(r) for r in out_rows["rows"]] == [\n'
            '                  [[("text", "1")], [("text", "A4")], [("text", "made-up reason")]],\n'
            '                  [[("text", "2")], [("text", "A5")], [("muted", "nothing written")]]],\n'
            '              str([texts(r) for r in out_rows["rows"]]))\n'
            '        check("13 the place of a row is at the end of its cell, as a number is",\n'
            '              drawn["rows"][0]["cells"][0]["end"] and not drawn["rows"][0]["cells"][1]["end"])\n'
            '\n'
            '        # ---- 14 ---------------------------------------------------------------\n',
            '\n'
            '        # ---- 14 ---------------------------------------------------------------\n',
        ),
        (
            '        marked = next(r for r in range(one["rows"]) if any(\n'
            '            c["cell"] in m["places"] and (\n'
            '                columns[one["id"]][m["test"]["column"]][r] not in manifest["words"] if m["test"]["stated"]\n'
            '                else table_view.passes(m["test"]["filter"], columns[one["id"]][m["test"]["column"]][r]))\n'
            '            for m in one["form"]["browser"]["marks"] for c in one["form"]["cells"]["row"]))\n',
            '        marked = 0\n',
        ),
        (
            '            def printed(table, part):\n'
            '                found = re.search(rf\'<table data-table="{table}" data-form="browser" data-part="{part}">(.*?)</table>\',\n'
            '                                  page, flags=re.S)\n'
            '                return found.group(1) if found else None\n'
            '\n'
            '            rows_one, out_one = printed(one["id"], "row"), printed(one["id"], "excluded")\n'
            '            check("14 the page: the table of the included rows in the cells of the form, with its headings",\n'
            '                  rows_one is not None\n'
            '                  and re.findall(r\'<th scope="col">(.*?)</th>\', rows_one)\n'
            '                  == [c["heading"] for c in one["form"]["cells"]["row"]]\n'
            '                  and len(re.findall(r"<tr data-key=", rows_one)) == 2, str(rows_one)[:200])\n'
            '            check("14 the tier the reader wrote, and for the row without one the words of the form",\n'
            '                  rows_one is not None and "made-up tier" in rows_one\n'
            '                  and f\'<span class="muted">{one["form"]["labels"]["not_given"]}</span>\' in rows_one)\n'
            '            check("14 a mark that stands on an included row is printed in its cell",\n'
            '                  rows_one is not None and \'<span class="badge \' in rows_one, str(rows_one)[:300])\n'
            '            check("14 then the heading of the excluded rows with their number, and their table with the reason, "\n'
            '                  "written as text",\n'
            '                  out_one is not None\n'
            '                  and f\'data-part="excluded">{one["form"]["labels"]["excluded"]} (1)</h3>\' in page\n'
            '                  and "made-up reason &lt;not markup&gt;" in out_one\n'
            '                  and re.findall(r\'<th scope="col">(.*?)</th>\', out_one)\n'
            '                  == [c["heading"] for c in one["form"]["cells"]["excluded"]], str(out_one)[:300])\n'
            '            check("14 the table of which only a row was excluded: its heading counts no row, no table of "\n'
            '                  "included rows, the excluded row, the reason said to be not stated",\n'
            '                  f\'<h2>{two["title"]} (0)</h2>\' in page and printed(two["id"], "row") is None\n'
            '                  and printed(two["id"], "excluded") is not None\n'
            '                  and two["form"]["labels"]["not_given"] in printed(two["id"], "excluded"))\n'
            '            check("14 the values that were in force do not stand above a table",\n'
            '                  not any(f\'<p class="view" data-table="{t["id"]}">\' in page for t in shown))\n',
            '            told = final_report_page.read(page)\n'
            '            mine = [[k, cells] for t, k, cells in told["rows"] if t == one["id"] and len(cells) > 1]\n'
            '            check("14 the page: the included rows, the one with a tier says it, the other does not",\n'
            '                  sorted(k for k, _c in mine) == sorted(e["key"] for e in selection["tables"][one["id"]])\n'
            '                  and [c[-1].startswith("made-up tier") for k, c in mine if k == entry(one, marked)["key"]] == [True]\n'
            '                  and page.count("made-up tier") == 1, str(mine)[:300])\n'
            '            check("14 no excluded row, no reason, no row of a table of which only a row was excluded",\n'
            '                  "made-up reason" not in page and not [r for r in told["rows"] if r[0] == two["id"]])\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                               'gene_findings', 'drug_groups'].collect { name ->\n",
            "                               'gene_findings', 'drug_groups',\n"
            "                               'final_sections', 'final_cells', 'karyotype_words'].collect { name ->\n",
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_final_page_v1', '.reportfinalpage.bak', EDITS))
