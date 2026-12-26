#!/usr/bin/env python3
"""
apply_variant_browser_final.py

The final report written without a browser prints a table that is shown as a
browser as the page of the report prints it.

  final_report.py           printed_form() draws either part of a form: the
                            included rows, or the rows the reader excluded.
                            It knows the kinds of cell a browser adds (the
                            place of the row, the first of several columns
                            that states something, the tier and the reason
                            the reader wrote) and puts the marks of a row in
                            the cells the asset table places them in.
  render_final_report.py    a section of such a table: the values in force,
                            the included rows in the cells of the form, then
                            the excluded rows under their heading, each with
                            its reason.
  final_report.html.j2      the same; the parts of a cell are drawn by one
                            macro for an event table and for a browser. What
                            is printed for an event table is what was printed.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/final_report.py': [
        (
            'def printed_form(spec: dict, section: dict, words, prefix="") -> dict:\n'
            '    """The rows of a section of a table shown as events, as its form draws\n'
            '    them: {headings, rows: [{key, cells: [{cell, end, parts}]}]}. A part\n'
            '    is one piece of a cell, {kind, text} with a look for a badge and an\n'
            '    address for a link; the kinds are strong, text, muted, small, code,\n'
            '    badge, flag and link. `prefix` leads from the page that is written to\n'
            '    the folder of the report, so that the links to the IGV pages hold.\n'
            '    It draws what formCell() of report_page.js draws for the final report."""\n'
            '    form = spec["form"]\n'
            '    styles, units = form.get("styles") or {}, form.get("units") or {}\n'
            '    links = spec.get("links") or {}\n'
            '    words = set(words)\n'
            '    at = {c["name"]: i for i, c in enumerate(section["columns"])}\n'
            '    cells = [c for c in form["cells"]["row"] if c["kind"] not in ("open", "include")]\n',
            'def printed_form(spec: dict, section: dict, words, prefix="", part="row") -> dict:\n'
            '    """The rows of a section of a table shown as events or as a browser, as\n'
            '    its form draws them: {headings, rows: [{key, cells: [{cell, end,\n'
            '    parts}]}]}. A part is one piece of a cell, {kind, text} with a look for\n'
            '    a badge and an address for a link; the kinds are strong, text, muted,\n'
            '    small, code, badge, flag and link. `prefix` leads from the page that is\n'
            '    written to the folder of the report, so that the links to the IGV pages\n'
            '    hold. `part` is the part of the form that is drawn: "row", the included\n'
            '    rows, or, for a browser, "excluded", the rows the reader reviewed and\n'
            '    does not report. The marks of a browser stand in the cells its form\n'
            '    places them in. It draws what formCell() and browserSection() of\n'
            '    report_page.js draw for the final report."""\n'
            '    form = spec["form"]\n'
            '    styles, units = form.get("styles") or {}, form.get("units") or {}\n'
            '    links = spec.get("links") or {}\n'
            '    words = set(words)\n'
            '    at = {c["name"]: i for i, c in enumerate(section["columns"])}\n'
            '    cells = [c for c in form["cells"][part] if c["kind"] not in ("open", "include")]\n'
            '    marks = (form.get("browser") or {}).get("marks") or []\n'
            '    nothing = (form.get("labels") or {}).get("not_given", "")\n',
        ),
        (
            '    def draw(cell, get):\n'
            '        c, kind, parts, end = cell["columns"], cell["kind"], [], False\n'
            '        if kind == "side":\n',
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
            '        elif kind == "side":\n',
        ),
        (
            '    rows = []\n'
            '    for row in section["rows"]:\n'
            '        def get(name, row=row):\n'
            '            return row["cells"][at[name]]\n'
            '        rows.append({"key": row["key"], "cells": [draw(cell, get) for cell in cells]})\n'
            '    return {"headings": [c["heading"] for c in cells], "rows": rows}\n',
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
            '        rows.append({"key": row["key"], "cells": drawn})\n'
            '    return {"headings": [c["heading"] for c in cells], "rows": rows}\n',
        ),
    ],
    'bin/render_final_report.py': [
        (
            'controls that were in force when the selection was saved.\n',
            'controls that were in force when the selection was saved. A table the\n'
            'report shows as a browser is printed in the cells of its form: the included\n'
            'rows, each with the tier the reader gave it, then the rows the reader\n'
            'excluded, each with the reason; a table of which only rows were excluded is\n'
            'printed too.\n',
        ),
        (
            '    printed, in_force = {}, {}\n',
            '    printed, in_force, browsers = {}, {}, {}\n',
        ),
        (
            '        if form.get("shape") == "events":\n'
            '            printed[section["table"]] = dict(\n'
            '                final_report.printed_form(specs[section["table"]], section,\n'
            '                                          manifest["words"], prefix),\n'
            '                in_force=form["labels"]["in_force"], nothing=form["nothing"])\n',
            '        if form.get("shape") == "events":\n'
            '            printed[section["table"]] = dict(\n'
            '                final_report.printed_form(specs[section["table"]], section,\n'
            '                                          manifest["words"], prefix),\n'
            '                in_force=form["labels"]["in_force"], nothing=form["nothing"])\n'
            '        if form.get("shape") == "browser":\n'
            '            # The included rows, then the rows the reader excluded.\n'
            '            pieces = [dict(final_report.printed_form(specs[section["table"]], section,\n'
            '                                                     manifest["words"], prefix, part),\n'
            '                           part=part, title=title)\n'
            '                      for part, title, rows in (\n'
            '                          ("row", "", section["rows"]),\n'
            '                          ("excluded", form["labels"]["excluded"],\n'
            '                           section.get("excluded") or []))\n'
            '                      if rows]\n'
            '            browsers[section["table"]] = dict(in_force[section["table"]], pieces=pieces)\n',
        ),
        (
            '        printed=printed, in_force=in_force, choices=choices, not_chosen=not_chosen,\n',
            '        printed=printed, in_force=in_force, browsers=browsers, choices=choices,\n'
            '        not_chosen=not_chosen,\n',
        ),
    ],
    'bin/report_builder/templates/final_report.html.j2': [
        (
            '   bin/render_final_report.py from a saved selection and a built report. #}\n',
            '   bin/render_final_report.py from a saved selection and a built report. #}\n'
            '{#- The parts of one cell of a form. -#}\n'
            '{%- macro drawn(cell) -%}\n'
            '{%- for part in cell.parts -%}\n'
            '{%- if part.kind == "strong" %}<strong>{{ part.text }}</strong> {% elif part.kind == "muted" %}<span class="muted">{{ part.text }}</span> {% elif part.kind == "small" %}<span class="small">{{ part.text }}</span>{% elif part.kind == "code" %}<code>{{ part.text }}</code>{% elif part.kind == "badge" %}<span class="badge {{ part.look }}">{{ part.text }}</span> {% elif part.kind == "flag" %}<span class="flag">{{ part.text }}</span>{% elif part.kind == "link" %}<a href="{{ part.href }}">{{ part.text }}</a>{% else %}{{ part.text }} {% endif %}\n'
            '{%- endfor -%}\n'
            '{%- endmacro %}\n',
        ),
        (
            '      <td data-cell="{{ cell.cell }}"{% if cell.end %} class="end"{% endif %}>\n'
            '{%- for part in cell.parts -%}\n'
            '{%- if part.kind == "strong" %}<strong>{{ part.text }}</strong> {% elif part.kind == "muted" %}<span class="muted">{{ part.text }}</span> {% elif part.kind == "small" %}<span class="small">{{ part.text }}</span>{% elif part.kind == "code" %}<code>{{ part.text }}</code>{% elif part.kind == "badge" %}<span class="badge {{ part.look }}">{{ part.text }}</span> {% elif part.kind == "flag" %}<span class="flag">{{ part.text }}</span>{% elif part.kind == "link" %}<a href="{{ part.href }}">{{ part.text }}</a>{% else %}{{ part.text }} {% endif %}\n'
            '{%- endfor -%}\n'
            '      </td>\n'
            '{%- endfor %}\n'
            '    </tr>\n'
            '{%- endfor %}\n'
            '  </tbody>\n'
            '</table>\n'
            '{%- else %}\n',
            '      <td data-cell="{{ cell.cell }}"{% if cell.end %} class="end"{% endif %}>{{ drawn(cell) }}</td>\n'
            '{%- endfor %}\n'
            '    </tr>\n'
            '{%- endfor %}\n'
            '  </tbody>\n'
            '</table>\n'
            '{%- elif section.table in browsers %}\n'
            '{%- set form = browsers[section.table] %}\n'
            '<p class="view" data-table="{{ section.table }}">{{ form.label }}: {{ section.view | join(" · ") if section.view else form.nothing }}{{ form.columns_of }}</p>\n'
            '{%- for piece in form.pieces %}\n'
            '{%- if piece.title %}\n'
            '<h3 data-table="{{ section.table }}" data-part="{{ piece.part }}">{{ piece.title }} ({{ piece.rows | length }})</h3>\n'
            '{%- endif %}\n'
            '<table data-table="{{ section.table }}" data-form="browser" data-part="{{ piece.part }}">\n'
            '  <thead><tr>{% for heading in piece.headings %}<th scope="col">{{ heading }}</th>{% endfor %}</tr></thead>\n'
            '  <tbody>\n'
            '{%- for row in piece.rows %}\n'
            '    <tr data-key="{{ row.key }}">\n'
            '{%- for cell in row.cells %}\n'
            '      <td data-cell="{{ cell.cell }}"{% if cell.end %} class="end"{% endif %}>{{ drawn(cell) }}</td>\n'
            '{%- endfor %}\n'
            '    </tr>\n'
            '{%- endfor %}\n'
            '  </tbody>\n'
            '</table>\n'
            '{%- endfor %}\n'
            '{%- else %}\n',
        ),
        (
            '  h2 { font-size: 1.1rem; margin: 1.75rem 0 0.5rem; }\n',
            '  h2 { font-size: 1.1rem; margin: 1.75rem 0 0.5rem; }\n'
            '  h3 { font-size: 1rem; margin: 1rem 0 0.4rem; }\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_browser_final_v1', '.vbfinal.bak', EDITS))
