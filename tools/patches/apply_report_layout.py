#!/usr/bin/env python3
"""
The new layout of the report of a case, with its drawings.

Nine tabs in one row, each in parts; one line of controls above the rows of a
table, the rest behind "More filters" and "How to read this"; the cards of the
case. The genome, a chromosome, a gene, an exon, the circle and every event are
drawn in the page from published tables, each with a switch of its own that
takes it into the final report. The old figure and the Overview go.
"""

import sys

import patchlib

EDITS = {
    'bin/render_final_report.py': [
        (
            'reader chooses one with its lines and its picture, the values in force of\n'
            'every filter, and the versions. It is as wide as a printed A4 page.\n',
            'reader chooses one with its lines, the values in force of every filter, and\n'
            'the versions. It is as wide as a printed A4 page.\n'
            '\n'
            'The drawings the reader included stand where the page of the report prints\n'
            'them: under the chosen row, under their finding, or in a section of their own.\n'
            'The file of the selection carries each as vector graphics, as it was drawn\n'
            'when the selection was saved; a drawing that holds anything but marks and words\n'
            'is refused.\n',
        ),
        (
            'import argparse\n'
            'import base64\n'
            'import json\n',
            'import argparse\n'
            'import json\n',
        ),
        (
            '__version__ = "0.6.0"\n'
            '\n'
            '# The kinds of picture a report holds, by the ending of the file.\n'
            'MEDIA = {".png": "image/png", ".svg": "image/svg+xml", ".jpg": "image/jpeg",\n'
            '         ".jpeg": "image/jpeg"}\n'
            '\n',
            '__version__ = "0.7.0"\n',
        ),
        (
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
            '\n',
            '    return wording\n'
            '\n',
        ),
        (
            '        model = final_report.final_model(manifest, args.report, selection)\n'
            '    except (final_report.FinalError, column_store.StoreError) as exc:\n',
            '        model = final_report.final_model(manifest, args.report, selection)\n'
            '        drawings = final_report.drawings_of(manifest, model, selection)\n'
            '    except (final_report.FinalError, column_store.StoreError) as exc:\n',
        ),
        (
            '            printed[section["table"]] = {"pieces": pieces, "shape": form["shape"]}\n'
            '    # The picture of an included row is carried in the page itself, so that\n'
            '    # the page can be sent or printed without the folder of the report.\n'
            '    pictures = {}\n'
            '    chosen_of = {choice["table"]: choice["key"] for choice in model["choices"]}\n'
            '    for section in model["sections"]:\n'
            '        words = (specs[section["table"]].get("form") or {}).get("labels") or {}\n'
            '        for row in section["rows"]:\n'
            '            # the picture of the chosen row stands above, with its lines\n'
            '            if not row.get("picture") or chosen_of.get(section["table"]) == row["key"]:\n'
            '                continue\n'
            '            data = carried(args.report, row["picture"])\n'
            '            if data is None:\n'
            '                sys.stderr.write(f"render_final_report: table {section[\'table\']}, row "\n'
            '                                 f"{row[\'key\']}: no picture {row[\'picture\']}\\n")\n'
            '                return 1\n'
            '            pictures[(section["table"], row["key"])] = {\n'
            '                "said": f"{words.get(\'picture\', \'Picture\')} ({row[\'key\']})", "data": data}\n'
            '\n'
            '    # The row chosen in a table on which the reader chooses one is a value\n',
            '            printed[section["table"]] = {"pieces": pieces, "shape": form["shape"]}\n'
            '    # The row chosen in a table on which the reader chooses one is a value\n',
        ),
        (
            '        same = choice["key"] == choice["start"]\n'
            '        data = carried(args.report, choice["picture"]) if choice["picture"] else None\n'
            '        if choice["picture"] and data is None:\n'
            '            sys.stderr.write(f"render_final_report: table {choice[\'table\']}, row {choice[\'key\']}: "\n'
            '                             f"no picture {choice[\'picture\']}\\n")\n'
            '            return 1\n'
            '        choices.append(dict(\n'
            '            choice, chosen=labels["chosen"], data=data, picture_said=labels.get("picture", "Picture"),\n',
            '        same = choice["key"] == choice["start"]\n'
            '        choices.append(dict(\n'
            '            choice, chosen=labels["chosen"],\n',
        ),
        (
            '        pictures=pictures)\n',
            '        drawings=drawings)\n',
        ),
        (
            '        sys.stderr.write(f"render_final_report: {line}\\n")\n'
            '    if args.strict and (model["missing"] or model["changed"] or model["not_chosen"]):\n',
            '        sys.stderr.write(f"render_final_report: {line}\\n")\n'
            '    for name in drawings["lacking"]:\n'
            '        sys.stderr.write(f"render_final_report: the drawing {name} is included and the file does not carry it; "\n'
            '                         f"save the selection again in the page of the report\\n")\n'
            '    if args.strict and (model["missing"] or model["changed"] or model["not_chosen"]):\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '   The layout follows the myeloma report: a bar of tabs down the left, the\n'
            "   tab's content to the right. Colours are Bootstrap's own. */\n",
            '   A white head with one row of tabs, a light page, and white cards on it. A\n'
            '   table is one line of controls and its rows; what it is stands behind a link. */\n',
        ),
        (
            '  --cr-sidebar: 230px;\n'
            '  --cr-muted: #f8f9fa;\n'
            '  --cr-line: #dee2e6;\n',
            '  --cr-ink: #17212b;\n'
            '  --cr-soft: #5b6773;\n'
            '  --cr-page: #f3f5f7;\n'
            '  --cr-muted: #f3f5f7;\n'
            '  --cr-line: #dce1e6;\n'
            '  --cr-field: #c3cbd3;\n'
            '  --cr-link: #1b5a9e;\n',
        ),
        (
            'body { background: #fff; margin: 0; }\n',
            'body { background: var(--cr-page); color: var(--cr-ink); margin: 0; font-size: 14px; line-height: 1.4; font-variant-numeric: tabular-nums; }\n',
        ),
        (
            '.cr-header {\n'
            '  display: flex; align-items: center; justify-content: space-between; gap: 1rem;\n'
            '  background: #212529; color: #fff; padding: 0.5rem 1rem;\n'
            '  position: sticky; top: 0; z-index: 30;\n',
            '.cr-header { background: #fff; border-bottom: 1px solid var(--cr-line); position: sticky; top: 0; z-index: 30; }\n'
            '.cr-top { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 18px; padding: 8px 28px 0; }\n'
            '.cr-case { font-weight: 700; font-size: 18px; }\n'
            '.cr-meta { color: var(--cr-soft); }\n'
            '.cr-build { font-size: 12px; }\n'
            '.cr-actions { margin-left: auto; display: flex; gap: 8px; align-items: center; }\n'
            '.cr-button {\n'
            '  height: 32px; padding: 0 12px; margin: 0; font: inherit; line-height: 30px; background: #fff; color: var(--cr-ink);\n'
            '  border: 1px solid var(--cr-field); border-radius: 6px; cursor: pointer; white-space: nowrap;\n',
        ),
        (
            '.cr-case { font-weight: 600; font-size: 1.1rem; margin-right: 0.75rem; }\n'
            '.cr-meta { color: #ced4da; font-size: 0.85rem; }\n'
            '.cr-actions { display: flex; gap: 0.5rem; align-items: center; }\n'
            '.cr-file { margin: 0; cursor: pointer; }\n'
            '.cr-file input { position: absolute; width: 1px; height: 1px; opacity: 0; }\n'
            '\n',
            '.cr-button:hover { border-color: var(--cr-soft); }\n'
            '.cr-button.cr-primary { background: var(--cr-link); border-color: var(--cr-link); color: #fff; font-weight: 600; }\n'
            '.cr-button.active { background: #eaf1f8; border-color: var(--cr-link); }\n'
            '.cr-file input { position: absolute; width: 1px; height: 1px; opacity: 0; }\n'
            '.cr-tabs { display: flex; flex-wrap: wrap; gap: 0 24px; padding: 4px 28px 0; font-weight: 500; }\n'
            '.cr-tablink { color: #45515d; text-decoration: none; padding: 7px 0 8px; border-bottom: 3px solid transparent; }\n'
            '.cr-tablink:hover { color: var(--cr-ink); }\n'
            '.cr-tablink.active { color: var(--cr-ink); border-bottom-color: var(--cr-link); }\n'
            '.cr-n { color: var(--cr-soft); font-weight: 400; }\n'
            '\n',
        ),
        (
            '.cr-layout { display: flex; align-items: flex-start; }\n'
            '.cr-sidebar {\n'
            '  width: var(--cr-sidebar); flex: 0 0 var(--cr-sidebar);\n'
            '  min-height: calc(100vh - 48px); background: var(--cr-muted);\n'
            '  border-right: 1px solid var(--cr-line); padding: 1rem 0.75rem;\n'
            '  position: sticky; top: 48px;\n',
            '.cr-main { padding: 10px 28px 28px; }\n'
            '.cr-proposes { margin: 18px 0 0; font-size: 12px; color: var(--cr-soft); }\n'
            '.cr-hidden { position: absolute; width: 1px; height: 1px; margin: 0; overflow: hidden; clip-path: inset(50%); }\n'
            '/* the switch between the parts of a tab */\n'
            '.cr-parts, .cr-segment { display: inline-flex; background: #e3e8ec; border-radius: 7px; padding: 2px; }\n'
            '.cr-parts { margin-bottom: 8px; }\n'
            '.cr-parts > button, .cr-segment > button {\n'
            '  height: 28px; padding: 0 12px; font: inherit; border: 0; border-radius: 5px; background: transparent; color: #45515d; cursor: pointer;\n',
        ),
        (
            '.cr-sidebar .nav-link { color: #343a40; padding: 0.4rem 0.75rem; }\n'
            '.cr-sidebar .nav-link.active { background-color: #0d6efd; color: #fff; }\n'
            '.cr-proposes { margin: 1.5rem 0.25rem 0; font-size: 0.78rem; color: #6c757d; }\n',
            '.cr-segment > button { height: 26px; padding: 0 10px; }\n'
            '.cr-parts > button[aria-pressed="true"] { background: #fff; color: var(--cr-ink); font-weight: 600; }\n'
            '.cr-part > * { margin-bottom: 12px; }\n',
        ),
        (
            '.cr-main { flex: 1 1 auto; min-width: 0; padding: 1.25rem 1.5rem 3rem; }\n'
            '.cr-tab h2 { font-size: 1.4rem; margin-bottom: 1rem; }\n'
            '.cr-table { margin-bottom: 2.5rem; }\n'
            '.cr-table h3 { font-size: 1.1rem; margin-bottom: 0.25rem; }\n'
            '.cr-about { color: #495057; max-width: 70rem; margin-bottom: 0.4rem; }\n'
            '.cr-source { font-size: 0.85rem; color: #495057; margin-bottom: 0.5rem; }\n'
            '.cr-source summary { cursor: pointer; }\n',
            '/* the one line above the rows of a table, and above a drawing */\n'
            '.cr-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; margin-bottom: 8px; }\n'
            '.cr-right { margin-left: auto; display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; }\n'
            '.cr-link { border: 0; background: transparent; padding: 0; font: inherit; color: var(--cr-link); cursor: pointer; white-space: nowrap; }\n'
            '.cr-link:hover { text-decoration: underline; }\n'
            '.cr-link:disabled { color: #8a96a2; cursor: default; text-decoration: none; }\n'
            '.cr-menu { position: relative; }\n'
            '.cr-menu > summary { list-style: none; color: var(--cr-link); cursor: pointer; }\n'
            '.cr-menu > summary::-webkit-details-marker { display: none; }\n'
            '.cr-menu > summary::after { content: " \\25be"; }\n'
            '.cr-menu-box { position: absolute; right: 0; top: 1.7rem; z-index: 12; background: #fff; border: 1px solid var(--cr-field); border-radius: 6px; padding: 4px; box-shadow: 0 4px 14px rgba(23, 33, 43, 0.14); }\n'
            '.cr-menu-item, .cr-menu-box .btn { display: block; width: 100%; border: 0; background: #fff; text-align: left; font: inherit; color: var(--cr-ink); padding: 5px 10px; border-radius: 4px; white-space: nowrap; cursor: pointer; }\n'
            '.cr-menu-item:hover, .cr-menu-box .btn:hover:not(:disabled) { background: #eaf1f8; color: var(--cr-ink); }\n'
            '.cr-more { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 16px; margin-bottom: 8px; padding: 8px 10px; background: #fff; border: 1px solid var(--cr-line); border-radius: 6px; }\n'
            '.cr-more[hidden] { display: none; }\n'
            '.cr-how { background: #fff; border: 1px solid var(--cr-line); border-radius: 8px; padding: 12px 16px; margin: 8px 0; }\n'
            '.cr-inforce { margin: 6px 0; }\n'
            '\n'
            '/* cards, panels and drawings */\n'
            '.cr-panel, .cr-card-box { background: #fff; border: 1px solid var(--cr-line); border-radius: 8px; padding: 10px 14px 8px; }\n'
            '.cr-panel:empty, .cr-panel.cr-shut { display: none; }\n'
            '.cr-panel[data-panel="cards"] { background: transparent; border: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-start; }\n'
            '.cr-side { flex: 1 1 520px; min-width: 0; display: flex; flex-direction: column; gap: 12px; }\n'
            '.cr-side:first-child { flex-grow: 1.25; }\n'
            '.cr-line h3 { font-size: 16px; font-weight: 700; margin: 0; }\n'
            '.cr-card-box h3 { font-size: 15px; }\n'
            '.cr-line h3.cr-karyotype { font-size: 17px; overflow-wrap: anywhere; }\n'
            '.cr-field { display: inline-flex; align-items: center; gap: 6px; margin: 0; color: #45515d; }\n'
            '.cr-select { height: 30px; font: inherit; border: 1px solid var(--cr-field); border-radius: 6px; background: #fff; color: var(--cr-ink); padding: 0 6px; max-width: 19rem; }\n'
            '.cr-switch { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; color: #45515d; font-size: 13px; }\n'
            '.cr-switch [data-act="drawing-yes"][aria-pressed="true"] { background: var(--cr-link); color: #fff; font-weight: 600; }\n'
            '.cr-switch [data-act="drawing-no"][aria-pressed="true"] { background: #fff; color: var(--cr-ink); font-weight: 600; }\n'
            '.cr-caption { width: 17rem; height: 28px; font: inherit; font-size: 13px; border: 1px solid var(--cr-field); border-radius: 6px; padding: 0 8px; }\n'
            '.cr-caption[hidden] { display: none; }\n'
            '.dr-box { overflow-x: auto; }\n'
            '.dr { display: block; width: 100%; height: auto; }\n'
            '.dr-go { cursor: pointer; }\n'
            '.cr-offstage { position: absolute; left: -200vw; top: 0; width: 960px; }\n'
            '.cr-legend { display: flex; flex-wrap: wrap; gap: 2px 16px; font-size: 12px; color: var(--cr-soft); margin: 4px 0 2px; }\n'
            '.cr-legend i { display: inline-block; width: 12px; height: 8px; border-radius: 1px; margin-right: 5px; }\n'
            '.cr-legend i.dr-thin { height: 2px; vertical-align: 3px; }\n'
            '.cr-legend i.dr-broad { height: 4px; vertical-align: 2px; }\n'
            '.cr-changes { margin: 6px 0 2px; }\n'
            '.cr-changes .cr-button { height: 28px; line-height: 26px; font-weight: 600; }\n'
            '.cr-genes { display: flex; flex-wrap: wrap; gap: 4px; margin: 6px 0; }\n'
            '.cr-genes button { height: 25px; padding: 0 8px; font: inherit; font-size: 12.5px; font-style: italic; background: #fff; color: #45515d; border: 1px solid var(--cr-line); border-radius: 5px; cursor: pointer; }\n'
            '.cr-genes button[aria-pressed="true"] { background: #eaf1f8; border-color: var(--cr-link); color: var(--cr-ink); font-weight: 600; }\n'
            '.cr-genes button:not([data-state="unchanged"])[data-state] { font-weight: 600; }\n'
            '.cr-readout { font-size: 13px; color: #45515d; min-height: 1.3rem; margin: 2px 0 4px; }\n'
            '.cr-arms, .cr-rows { width: 100%; border-collapse: collapse; margin-bottom: 6px; }\n'
            '.cr-arms th, .cr-arms td, .cr-rows th, .cr-rows td { padding: 5px 10px 5px 0; border-bottom: 1px solid #e6eaee; text-align: left; vertical-align: middle; }\n'
            '.cr-arms thead th, .cr-rows thead th { font-size: 12px; font-weight: 500; color: var(--cr-soft); padding-top: 2px; }\n'
            '.cr-rows { table-layout: fixed; }\n'
            '.cr-rows th:first-child, .cr-rows td:first-child { width: 28px; }\n'
            '.cr-rows tbody th, .cr-rows tbody td { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }\n'
            '.cr-rows tbody tr { cursor: pointer; }\n'
            '.cr-rows tbody tr:hover > * { background: #f3f5f7; }\n'
            '.cr-arms tbody th, .cr-rows tbody th { font-weight: 600; }\n'
            '.cr-also { margin: 4px 0 0; font-size: 13px; }\n'
            '.cr-exon { display: flex; flex-wrap: wrap; gap: 4px 20px; margin: 6px 0 4px; }\n'
            '.cr-support { display: flex; flex-wrap: wrap; gap: 4px 22px; margin-top: 8px; padding-top: 8px; border-top: 1px solid #e6eaee; }\n'
            '.cr-fields { margin: 8px 0; }\n'
            '.cr-fields > summary { cursor: pointer; color: var(--cr-link); }\n'
            '.cr-chart .cr-about { font-size: 13px; }\n'
            '/* the rows of the events in a frame of their own, the circle beside them */\n'
            '.ev-body { display: flex; gap: 14px; align-items: flex-start; }\n'
            '.ev-scroll { flex: 1 1 auto; min-width: 0; max-height: 372px; overflow: auto; border: 1px solid #e6eaee; border-radius: 6px; }\n'
            '.ev-body > .cr-panel { flex: 0 0 316px; border: 0; padding: 0; }\n'
            '.ev-body > .cr-panel .cr-about { font-size: 12.5px; margin: 2px 0 0; }\n'
            '@media (max-width: 1100px) { .ev-body { display: block; } }\n'
            '\n'
            '.cr-table { background: #fff; border: 1px solid var(--cr-line); border-radius: 8px; padding: 10px 14px; min-width: 0; }\n'
            '.cr-table h3 { font-size: 15px; font-weight: 700; margin-bottom: 6px; }\n'
            '.cr-about { color: #45515d; max-width: 78rem; margin-bottom: 0.4rem; }\n'
            '.cr-source { font-size: 13px; color: #45515d; }\n'
            '.cr-source p { margin: 4px 0; }\n',
        ),
        (
            '  background: var(--cr-muted); border: 1px dashed #adb5bd; border-radius: 0.5rem;\n'
            '  padding: 1rem 1.25rem; color: #495057; max-width: 60rem;\n',
            '  background: var(--cr-muted); border: 1px dashed #a7b1bb; border-radius: 6px;\n'
            '  padding: 10px 14px; color: #45515d; max-width: 70rem; margin: 0;\n',
        ),
        (
            '.rt-chips { font-size: 0.85rem; margin-bottom: 0.35rem; min-height: 1.7rem; }\n',
            '.rt-chips { font-size: 0.85rem; margin-bottom: 0.35rem; }\n',
        ),
        (
            '  max-height: 68vh; overflow: auto; border: 1px solid var(--cr-line); border-radius: 0.375rem;\n'
            '}\n'
            '.rt-grid { table-layout: fixed; border-collapse: separate; border-spacing: 0; font-size: 0.85rem; margin: 0; }\n',
            '  max-height: 66vh; overflow: auto; border: 1px solid var(--cr-line); border-radius: 0.375rem;\n'
            '}\n'
            '#table-cn_changes .rt-scroll { max-height: 232px; }\n'
            '.rt-grid { table-layout: fixed; border-collapse: separate; border-spacing: 0; font-size: 0.85rem; margin: 0; }\n',
        ),
        (
            '\n'
            '.ev-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; font-size: 0.875rem; margin: 0.6rem 0 0.3rem; }\n'
            '.ev-filters .ev-gap { margin-left: 0.5rem; }\n'
            '.ev-control { display: inline-flex; align-items: center; gap: 0.4rem; white-space: nowrap; }\n'
            '.ev-filters .ev-count { margin-left: auto; font-variant-numeric: tabular-nums; }\n',
            '\n'
            '.ev-control { display: inline-flex; align-items: center; gap: 0.4rem; white-space: nowrap; }\n'
            '.ev-control .btn { padding: 0.2rem 0.55rem; font-size: 0.85rem; }\n',
        ),
        (
            '.ev-table { font-size: 0.875rem; }\n'
            '.ev-table thead th { background: #e9ecef; vertical-align: bottom; }\n',
            '.ev-table { font-size: 13px; margin: 0; }\n'
            '.ev-table thead th { background: #eef1f4; vertical-align: bottom; position: sticky; top: 0; z-index: 2; }\n',
        ),
        (
            '.ev-table td.ev-side { min-width: 9rem; }\n'
            '.ev-table td.ev-named { min-width: 11rem; }\n'
            '.ev-table td.ev-names { min-width: 7rem; }\n',
            '.ev-table td.ev-side { min-width: 8.6rem; }\n'
            '.ev-table td.ev-named { min-width: 10rem; }\n',
        ),
        (
            '.ev-detail-box { background: #fff; padding: 0.6rem 0.9rem 0.9rem 2.2rem !important; box-shadow: inset 3px 0 0 #0d6efd; }\n',
            '.ev-detail-box { background: #fff; padding: 0.5rem 0 0.2rem; }\n',
        ),
        (
            '/* ---- the Overview ------------------------------------------------------ */\n'
            '/* The case on one screen: blocks on twelve columns, every figure a link to\n'
            '   the tab that holds it. After the summary cards of the myeloma report. */\n',
            '/* ---- blocks of figures ------------------------------------------------- */\n'
            '/* On twelve columns, every figure a link to the tab that holds it. */\n',
        ),
        (
            '.ov .ov-cool { color: #0a58ca; font-weight: 600; }\n'
            '@media (max-width: 1100px) { .ov-block { grid-column: span 12 !important; } }\n',
            '.ov .ov-cool { color: #0a58ca; font-weight: 600; }\n'
            '.ov.cr-oneline .ov-block { padding: 6px 14px; border-color: var(--cr-line); }\n'
            '.ov-line { display: flex; flex-wrap: wrap; gap: 2px 22px; font-size: 13px; }\n'
            '.ov-line .ov-label { font-size: 13px; }\n'
            '.ov-line .ov-value { font-weight: 600; }\n'
            '@media (max-width: 1100px) { .ov-block { grid-column: span 12 !important; } }\n',
        ),
        (
            '.final-cards { font-size: 9pt; margin: 0 0 0.3rem; display: flex; flex-wrap: wrap; gap: 0.1rem 1.2rem; }\n'
            '.final-chosen-picture { margin: 0.5rem 0 0.8rem; break-inside: avoid; }\n'
            '.final-chosen-picture img { display: block; max-width: 100%; height: auto; border: 1px solid #dee2e6; }\n'
            '.final-chosen-picture figcaption { font-size: 0.8rem; color: #495057; margin-top: 0.2rem; }\n'
            '.final-view { color: #495057; font-size: 0.875rem; margin-bottom: 0.4rem; }\n',
            '.final-cards { font-size: 9pt; margin: 0 0 0.3rem; display: flex; flex-wrap: wrap; gap: 0.1rem 1.2rem; }\n'
            '.final-view { color: #495057; font-size: 0.875rem; margin-bottom: 0.4rem; }\n',
        ),
        (
            'body.final-open .cr-layout { display: none; }\n',
            '.final { background: #fff; min-height: 100vh; }\n'
            '.final-drawing { margin: 0.5rem 0 0.7rem; }\n'
            '.final-drawing svg { display: block; width: 100%; height: auto; }\n'
            '.final-drawing[data-drawing-of="circle"] svg { width: 62%; }\n'
            '.final-drawing figcaption { font-size: 8.5pt; color: #45515d; margin-top: 0.2rem; }\n'
            '.final-caption { color: var(--cr-ink); }\n'
            'body.final-open .cr-main, body.final-open .cr-header { display: none; }\n',
        ),
        (
            '.cr-choice-card-value { font-size: 1.05rem; font-weight: 600; color: #212529; }\n'
            '.final-picture { margin: 0.6rem 0 1rem; break-inside: avoid; }\n'
            '.final-picture img { display: block; max-width: 100%; height: auto; border: 1px solid #dee2e6; }\n'
            '.final-picture figcaption { font-size: 0.8rem; color: #495057; margin-top: 0.2rem; }\n'
            '.cr-choice-lines { display: grid; grid-template-columns: max-content 1fr; gap: 0.15rem 0.9rem; margin: 0.4rem 0 0.2rem; font-size: 0.9rem; }\n',
            '.cr-choice-card-value { font-size: 1.05rem; font-weight: 600; color: #212529; }\n'
            '.cr-choice-lines { display: grid; grid-template-columns: max-content 1fr; gap: 0.15rem 0.9rem; margin: 0.4rem 0 0.2rem; font-size: 0.9rem; }\n',
        ),
        (
            '\n'
            '/* a figure: tracks on one axis */\n'
            '.fig { max-width: 100rem; }\n'
            '/* A view of pages: the pages another tool wrote, one at a time in a frame. */\n',
            '\n'
            '/* A view of pages: the pages another tool wrote, one at a time in a frame. */\n',
        ),
        (
            '.pv-frame { width: 100%; height: 82vh; border: 1px solid #ced4da; border-radius: 0.25rem; background: #fff; }\n'
            '.fig-pager { margin-bottom: 0.4rem; }\n'
            '.fig-pager .btn { padding: 0.1rem 0.45rem; font-size: 0.8rem; }\n'
            '.fig-legend { display: flex; flex-wrap: wrap; gap: 0.9rem; font-size: 0.8rem; color: #343a40; margin-bottom: 0.2rem; }\n'
            '.fig-swatch { display: inline-block; width: 0.7rem; height: 0.7rem; vertical-align: -0.05rem; border-radius: 0.1rem; }\n'
            '.fig-swatch.fig-line { width: 1.2rem; height: 0.2rem; vertical-align: 0.2rem; }\n'
            '.fig-title { font-size: 0.85rem; margin-top: 0.3rem; }\n'
            '.fig-plot { position: relative; }\n'
            '.fig-canvas { display: block; }\n'
            '.fig-cross { position: absolute; top: 0; bottom: 0; width: 1px; background: #212529; opacity: 0.55; pointer-events: none; }\n'
            '.fig-readout { font-size: 0.85rem; color: #212529; min-height: 2.6rem; margin-top: 0.3rem; font-variant-numeric: tabular-nums; }\n'
            '.final-choice strong { color: #212529; }\n',
            '.pv-frame { width: 100%; height: 82vh; border: 1px solid #ced4da; border-radius: 0.25rem; background: #fff; }\n'
            '.final-choice strong { color: #212529; }\n',
        ),
        (
            '  max-height: calc(100vh - 72px); overflow-y: auto; position: sticky; top: 60px;\n',
            '  max-height: calc(100vh - 104px); overflow-y: auto; position: sticky; top: 92px;\n',
        ),
        (
            '  .cr-header, .cr-sidebar, .final-bar button, .ev-pair, .ch-tip { display: none !important; }\n'
            '  /* without the final report open, the tab in view is printed */\n'
            '  .cr-layout { display: block; }\n'
            '  .cr-main { padding: 0; }\n'
            '  .cr-chart { break-inside: avoid; }\n'
            '  .rt-bar, .ev-filters { display: none; }\n'
            '  body.final-open .cr-layout { display: none !important; }\n',
            '  .cr-header, .final-bar button, .ev-pair, .ch-tip { display: none !important; }\n'
            '  body { background: #fff; }\n'
            '  /* without the final report open, the tab in view is printed */\n'
            '  .cr-main { padding: 0; }\n'
            '  .cr-chart, .cr-panel { break-inside: avoid; }\n'
            '  .cr-card-box, .cr-panel, .cr-table { border: 0; padding: 0; }\n'
            '  .cr-parts, .cr-controls, .cr-switch { display: none; }\n'
            '  body.final-open .cr-main { display: none !important; }\n'
            '  /* a drawing is never cut by the end of a page */\n'
            '  .final-drawing, .final-drawing-row, .final-drawing svg { break-inside: avoid; }\n'
            '  .final-drawing svg { -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_drawings.js': [
        (
            '\n'
            '  /* ------------------------------------------------------------ genome */\n',
            '\n'
            '  /* The name of a track, inside it at the left, on the white of the page. */\n'
            '  function named(x, y, words) {\n'
            '    return rect(x - 2, y - 10, wide(words, 11) + 6, 13, "#FFFFFF", { opacity: 0.85 }) + text(x, y, words, { size: 11, fill: SOFT, part: "track" });\n'
            '  }\n'
            '\n'
            '  /* ------------------------------------------------------------ genome */\n',
        ),
        (
            '    var ends = [], named = (v.changes || []).filter(function (c) { return at[c.chrom]; });\n'
            '    named.forEach(function (c) {\n',
            '    var ends = [], list = (v.changes || []).filter(function (c) { return at[c.chrom]; });\n'
            '    list.forEach(function (c) {\n',
        ),
        (
            '    y += ends.length * 14 + (ends.length ? 4 : 0);\n'
            '    named.forEach(function (c) {\n'
            '      out += tag("g", { "data-go": "change:" + c.name, "class": "dr-go" }, text(c.middle, nameTop + 11 + c.row * 14, c.name,\n',
            '    y += ends.length * 14 + (ends.length ? 4 : 0);\n'
            '    list.forEach(function (c) {\n'
            '      out += tag("g", { "data-go": "change:" + c.name, "class": "dr-go" }, text(c.middle, nameTop + 11 + c.row * 14, c.name,\n',
        ),
        (
            '    out += scale(left, right, shareTop, shareEnd, 0, 1, [0, 0.5, 1], 0.5);\n'
            '    out += text(left, depthTop - 3, "", {});\n'
            '    var on = [], off = [];\n',
            '    out += scale(left, right, shareTop, shareEnd, 0, 1, [0, 0.5, 1], 0.5);\n'
            '    var on = [], off = [];\n',
        ),
        (
            '        "data-go": "chrom:" + c.name, "class": "dr-go" }, title("chromosome " + bare(c.name)));\n',
            '        "data-go": "chrom:" + c.name, "class": "dr-go" }, title(filled(rules.label.chromosome, { name: bare(c.name) })));\n',
        ),
        (
            '    out += text(4, depthTop + 11, rules.label.depth, { size: 11, fill: SOFT, part: "track" }) + text(4, shareTop - 2, rules.label.share, { size: 11, fill: SOFT, part: "track" });\n',
            '    out += named(left + 4, depthTop + 11, rules.label.depth) + named(left + 4, shareTop + 14, rules.label.share);\n',
        ),
        (
            '    out += rect(middle[0], d[0], middle[1] - middle[0], t[1] - d[0], "#F3F0ED", { title: "centromere" });\n',
            '    out += rect(middle[0], d[0], middle[1] - middle[0], t[1] - d[0], "#F3F0ED", { title: rules.label.centromere });\n',
        ),
        (
            '    out += scale(left, right, s[0], s[1], 0, 1, [0, 0.5, 1], 0.5);\n'
            '    out += text(4, d[0] - 4, rules.label.depth, { size: 11, fill: SOFT, part: "track" }) + text(4, s[0] - 6, rules.label.share, { size: 11, fill: SOFT, part: "track" });\n'
            '    if (v.expected !== undefined && v.expected !== null) { out += ""; }\n'
            '    var points = [], sites = [], lines = "";\n',
            '    out += scale(left, right, s[0], s[1], 0, 1, [0, 0.5, 1], 0.5);\n'
            '    var points = [], sites = [], lines = "";\n',
        ),
        (
            '    out += marks(points, 3.2, rules.colour.measured_on, { "data-marks": "bins" }) + marks(sites, 2.8, rules.colour.site, { "data-marks": "sites" }) + lines;\n',
            '    out += lines + marks(points.map(function (p) { return [p[0] - 1, p[1]]; }), 5.6, "#FFFFFF", {}) + marks(points, 3.6, rules.colour.event, { "data-marks": "bins" }) + marks(sites, 2.8, rules.colour.site, { "data-marks": "sites" });\n',
        ),
        (
            '    });\n'
            '    var every = Math.max(1, Math.ceil(20 / w));\n',
            '    });\n'
            '    out += named(left + 4, d[1] - 5, rules.label.depth) + named(left + 4, s[0] + 12, rules.label.share);\n'
            '    var every = Math.max(1, Math.ceil(20 / w));\n',
        ),
        (
            '      out += marks(bins.map(function (b) { return [X(b.start), yOf(b.own, low, high, d[0], d[1]), (b.end - b.start) * per]; }), 2, rules.colour.measured_on, { "data-marks": "bins" });\n',
            '      out += marks(bins.map(function (b) { return [X(b.start), yOf(b.own, low, high, d[0], d[1]), Math.max(1, X(b.end) - X(b.start))]; }), 2, rules.colour.measured_on, { "data-marks": "bins" });\n',
        ),
        (
            '      out += tag("g", { "data-gene": g.name }, title(g.name + (g.transcript ? ", " + g.transcript : "") + ", " + g.starts.length + " exons, strand " + g.strand) +\n',
            '      out += tag("g", { "data-gene": g.name }, title(filled(rules.label.gene_title, { gene: g.name, transcript: g.transcript || "", n: g.starts.length, strand: g.strand })) +\n',
        ),
        (
            '    return text(x, y - 8, "chromosome " + bare(end.chrom), { size: 12.5, weight: 600 }) + ideogram(c, rules, x, y, 20, w) +\n',
            '    return text(x, y - 8, filled(rules.label.chromosome, { name: bare(end.chrom) }), { size: 12.5, weight: 600 }) + ideogram(c, rules, x, y, 20, w) +\n',
        ),
        (
            '      tag("tspan", { "font-style": "italic" }, esc(head)) + (label ? tag("tspan", { "font-weight": 400, fill: SOFT, "font-size": 12 }, esc("  " + label)) : "") +\n'
            '      (j.frame ? tag("tspan", { "font-weight": 400, fill: SOFT, "font-size": 12, "data-frame": j.frame }, esc("  " + rules.label["reading_" + j.frame])) : ""));\n',
            '      tag("tspan", { "font-style": "italic" }, esc(head)) + (label ? tag("tspan", { "font-weight": 400, fill: SOFT, "font-size": 12 }, esc(", " + label)) : "") +\n'
            '      (j.frame ? tag("tspan", { "font-weight": 400, fill: SOFT, "font-size": 12, "data-frame": j.frame }, esc(", " + rules.label["reading_" + j.frame])) : ""));\n',
        ),
        (
            '      out += line(x, y + 11, x + width, y + 11, LINE, 1.4) + line(breakAt, y - 6, breakAt, y + 28, colour, 2.4, { "data-break": "1" }) +\n'
            '        text(x, y + 34, (end.label && end.label !== end.band ? end.label + ": " : "") + endText(end, rules), { fill: SOFT, part: "element" });\n',
            '      var middle = x + width / 2;\n'
            '      out += line(x, y + 11, x + width, y + 11, LINE, 1.4) + line(middle, y - 6, middle, y + 28, colour, 2.4, { "data-break": "1" }) +\n'
            '        text(x, y + 40, (end.label && end.label !== end.band ? end.label + ": " : "") + endText(end, rules), { fill: SOFT, part: "element" });\n',
        ),
        (
            '      out += text(from + 2, y - 15, (hit[0] === hit[1] ? filled(rules.label.exon, { n: hit[0] }) : "exons " + hit[0] + " to " + hit[1]) + " " + rules.label[kind === "deletion" ? "missing" : "repeated"] +\n',
            '      out += text(from + 2, y - 15, (hit[0] === hit[1] ? filled(rules.label.exon, { n: hit[0] }) : filled(rules.label.exons, { from: hit[0], to: hit[1] })) + " " + rules.label[kind === "deletion" ? "missing" : "repeated"] +\n',
        ),
        (
            '    out += text(x, y - 8, "chromosome " + bare(a.chrom), { size: 12.5, weight: 600 }) + ideogram(c, rules, x, y, 20, whole1);\n',
            '    out += text(x, y - 8, filled(rules.label.chromosome, { name: bare(a.chrom) }), { size: 12.5, weight: 600 }) + ideogram(c, rules, x, y, 20, whole1);\n',
        ),
        (
            '    out += text(x + whole1 + 20, y + 6, placeText(a.pos <= b.pos ? a : b), { size: 12 }) + text(x + whole1 + 20, y + 22, (m.kind === "insertion" ? "" : "to " + thousands(Math.max(a.pos, b.pos)) + ", " + bases(Math.abs(b.pos - a.pos))), { size: 12, fill: SOFT });\n',
            '    out += text(x + whole1 + 20, y + 6, placeText(a.pos <= b.pos ? a : b), { size: 12 }) + text(x + whole1 + 20, y + 22, (m.kind === "insertion" ? "" : filled(rules.label.to, { place: thousands(Math.max(a.pos, b.pos)), size: bases(Math.abs(b.pos - a.pos)) })), { size: 12, fill: SOFT });\n',
        ),
        (
            '      if (held) { out += stretchAround(a.pos, a.pos, [held], inside.gene); }\n',
            '      if (held) { out += stretchAround(a.pos, a.pos, [Object.assign({ name: inside.gene }, held)]); }\n',
        ),
        (
            '      out += text(x, y, inside.gene, { size: 14, italic: true, weight: 600 }) + text(x + wide(inside.gene, 14) + 12, y, held.transcript, { size: 12, fill: SOFT });\n',
            '      out += text(x, y, inside.gene, { size: 14, italic: true, weight: 600 }) + text(x + wide(inside.gene, 14) * 1.2 + 12, y, held.transcript, { size: 12, fill: SOFT });\n',
        ),
        (
            '      t += text(Math.min(X(start) + 4, x + room - 220), y - 5, m.kind + ", " + bases(end - start), { size: 12, weight: 600, fill: look, part: "affected" });\n',
            '      if (m.kind !== "insertion") { t += text(Math.min(X(start) + 4, x + room - 220), y - 5, rules.label["kind_" + m.kind] + ", " + bases(end - start), { size: 12, weight: 600, fill: look, part: "affected" }); }\n',
        ),
        (
            '      t += text(base + side + span / 2, y + 88, bases(s.end - s.start) + (near.length && near.length === s.genes && near.length < 9 ? ": " + near.join(", ") : ", " + s.genes + " genes"), { size: 12, anchor: "middle", fill: SOFT, part: "affected" });\n'
            '      y += 112;\n',
            '      t += text(base + side + span / 2, y + 88, bases(s.end - s.start) + (near.length && near.length === s.genes && near.length < 9 ? ": " + near.join(", ") : ", " + filled(rules.label.n_genes, { n: s.genes })), { size: 12, anchor: "middle", fill: SOFT, part: "affected" });\n'
            '      y += 122;\n',
        ),
        (
            '      out += tag("path", { d: ring(R - 9, R, q0, q1), fill: "#AEB7C0", "data-chrom": c.name }, title("chromosome " + bare(c.name)));\n',
            '      out += tag("path", { d: ring(R - 9, R, q0, q1), fill: "#AEB7C0", "data-chrom": c.name }, title(filled(rules.label.chromosome, { name: bare(c.name) })));\n',
        ),
    ],
    'bin/report_builder/assets/js/report_engine.js': [
        (
            '\n'
            '  /* The starting state of a table, as the asset tables give it: a copy, so\n',
            '\n'
            '  /* The same on the one line above a table: the rows in view of those there\n'
            '   * are, and how many are included where some are. */\n'
            '  function shortCounter(shown, total, included) { return shown + " of " + total + (included ? ", " + included + " included" : ""); }\n'
            '\n'
            '  /* The starting state of a table, as the asset tables give it: a copy, so\n',
        ),
        (
            '    this.caseInterpretation = "";\n'
            '  }\n',
            '    this.caseInterpretation = "";\n'
            '    /* The drawings the reader takes into the final report: {id: caption}. A\n'
            '     * drawing starts outside it, and including a finding includes none. */\n'
            '    this.drawings = Object.create(null);\n'
            '  }\n'
            '\n'
            '  Selection.prototype.hasDrawing = function (id) { return id in this.drawings; };\n'
            '  Selection.prototype.setDrawing = function (id, on) {\n'
            '    if (!on) { delete this.drawings[id]; } else if (!(id in this.drawings)) { this.drawings[id] = ""; }\n'
            '  };\n'
            '  Selection.prototype.caption = function (id) { return this.drawings[id] || ""; };\n'
            '  Selection.prototype.setCaption = function (id, text) { if (id in this.drawings) { this.drawings[id] = String(text); } };\n'
            '  Selection.prototype.drawingIds = function () { return Object.keys(this.drawings); };\n',
        ),
        (
            '      this.caseInterpretation = "";\n'
            '    }\n',
            '      this.caseInterpretation = "";\n'
            '      this.drawings = Object.create(null);\n'
            '    }\n',
        ),
        (
            '    if (this.caseInterpretation.trim() !== "") { out.case_interpretation = this.caseInterpretation; }\n'
            '    return out;\n',
            '    if (this.caseInterpretation.trim() !== "") { out.case_interpretation = this.caseInterpretation; }\n'
            '    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }\n'
            '    return out;\n',
        ),
        (
            '    selection.caseInterpretation = String(data.case_interpretation || "");\n'
            '    selection.choices = data.choices || {};\n',
            '    selection.caseInterpretation = String(data.case_interpretation || "");\n'
            '    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });\n'
            '    selection.choices = data.choices || {};\n',
        ),
        (
            '    }\n'
            '    function pictureAt(spec, table, row) {\n'
            '      var pictures = spec.pictures && table.has(spec.pictures.column) ? spec.pictures : null;\n'
            '      var file = pictures ? pictures.files[table.column(pictures.column).cell(row)] : null;\n'
            '      return file ? pictures.folder + "/" + file : null;\n'
            '    }\n'
            '    specs.forEach(function (spec) { titles[spec.id] = spec.title; });\n',
            '    }\n'
            '    specs.forEach(function (spec) { titles[spec.id] = spec.title; });\n',
        ),
        (
            '        lines: stated(spec, table, row, spec.form.choice.lines),\n'
            '        picture: pictureAt(spec, table, row)\n',
            '        lines: stated(spec, table, row, spec.form.choice.lines)\n',
        ),
        (
            '      var follows = spec.form && spec.form.follows;\n'
            '      /* A table whose rows have pictures: the picture of an included row\n'
            '       * belongs to the report, by its path in the folder of the report. */\n'
            '      var pictures = spec.pictures && table.has(spec.pictures.column) ? spec.pictures : null;\n'
            '      keys.forEach(function (key) {\n',
            '      var follows = spec.form && spec.form.follows;\n'
            '      keys.forEach(function (key) {\n',
        ),
        (
            '          if (belongs !== chosen[follows.table]) {\n',
            '          if (belongs !== chosen[follows.table] && belongs !== follows.every) {\n',
        ),
        (
            '        var file = pictures ? pictures.files[table.column(pictures.column).cell(row)] : null;\n'
            '        rows.push({ row: row, key: key, cells: cells, picture: file ? pictures.folder + "/" + file : null });\n',
            '        rows.push({ row: row, key: key, cells: cells });\n',
        ),
        (
            '        if (follows && follows.table in chosen && table.column(follows.column).cell(row) !== chosen[follows.table]) {\n',
            '        if (follows && follows.table in chosen && table.column(follows.column).cell(row) !== chosen[follows.table] &&\n'
            '            table.column(follows.column).cell(row) !== follows.every) {\n',
        ),
        (
            '          var held = { key: r.key, cells: r.cells }, tier = selection.tier(spec.id, r.key);\n'
            '          if (spec.pictures) { held.picture = r.picture; }\n'
            '          if (tier !== undefined) { held.tier = tier; }\n',
            '          var held = { key: r.key, cells: r.cells }, tier = selection.tier(spec.id, r.key);\n'
            '          if (tier !== undefined) { held.tier = tier; }\n',
        ),
        (
            '    counterText: counterText,\n'
            '    startingState: startingState,\n',
            '    counterText: counterText,\n'
            '    shortCounter: shortCounter,\n'
            '    startingState: startingState,\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            ' * A figure (FigureFrame) draws the tracks the manifest gives it on one\n'
            ' * axis, one under the other, from the values of their data files, and over\n'
            ' * them the rows of a table of the report that belong to the chosen row.\n',
            ' * The genome, the chromosomes, the genes and the events are drawn by\n'
            ' * report_panels.js, which this file hands what it needs (page, in start).\n',
        ),
        (
            '  var frames = {};       // id -> Frame\n'
            '  var figures = {};      // the figures of the page, by name\n'
            '  var drawnCharts = {};          // {chart: the frame that draws it}\n',
            '  var frames = {};       // id -> Frame\n'
            '  var drawnCharts = {};          // {chart: the frame that draws it}\n',
        ),
        (
            '  var pieceRowsOf = {};  // table -> [{number, rows}]: the pieces that were unpacked last\n'
            '\n',
            '  var pieceRowsOf = {};  // table -> [{number, rows}]: the pieces that were unpacked last\n'
            '  var drawn = {};        // name of a file of the drawings -> what it holds\n'
            '  var savedViews = {};   // table -> the view saved with a selection, until its frame is made\n'
            '  var panels = null;     // report_panels.js, once the page has started\n'
            '\n',
        ),
        (
            '    },\n'
            '    /* One piece of the rows of a table that is shown as a browser: kept as\n',
            '    },\n'
            '    /* What the drawings are made from (data/drawing/). */\n'
            '    drawing: function (name, payload) { drawn[name] = payload; },\n'
            '    /* One piece of the rows of a table that is shown as a browser: kept as\n',
        ),
        (
            '   * that row are loaded before done is called. */\n',
            '   * that row are loaded before done is called. The columns of that kind the\n'
            '   * table holds already are brought to the chosen row with them, so a table\n'
            '   * never holds cells of two rows. */\n',
        ),
        (
            '    var key = spec.following ? followKey(spec) : null;\n'
            '    names.forEach(function (name) {\n',
            '    var key = spec.following ? followKey(spec) : null;\n'
            '    if (spec.following) {\n'
            '      names = names.concat(Object.keys(placed[tableId] || {}).filter(function (name) { return placed[tableId][name] !== key && names.indexOf(name) < 0; }));\n'
            '    }\n'
            '    names.forEach(function (name) {\n',
        ),
        (
            '    Object.keys(frames).forEach(function (id) {\n'
            '      out[id] = { filters: frames[id].state.filters, sort: frames[id].state.sort };\n',
            '    manifest.tables.forEach(function (t) {\n'
            '      if (t.status !== "built") { return; }\n'
            '      var state = frames[t.id] ? frames[t.id].state : savedViews[t.id] || E.startingState(t);\n'
            '      out[t.id] = { filters: state.filters || {}, sort: state.sort || [] };\n',
        ),
        (
            '    if (button) { button.textContent = "Final report (" + selection.count() + " included)"; }\n'
            '    drawOverview();\n'
            '    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });\n'
            '  }\n',
            '    if (button) {\n'
            '      var n = selection.count(), d = selection.drawingIds().length, words = manifest.labels;\n'
            '      button.textContent = filled(words.final_button, { findings: filled(n === 1 ? words.one_finding : words.n_findings, { n: thousands(n) }),\n'
            '        drawings: filled(d === 1 ? words.one_drawing : words.n_drawings, { n: d }) });\n'
            '    }\n'
            '    drawBlocks();\n'
            '    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });\n'
            '    if (panels) { panels.changed(); }\n'
            '  }\n',
        ),
        (
            "  /* What the Overview states of the reader's work: the rows included on each\n"
            '   * tab, and the cells of the row that is chosen in a table. */\n'
            '  function drawOverview() {\n',
            "  /* What the blocks of figures state of the reader's work: the rows included\n"
            '   * on each tab, and the cells of the row that is chosen in a table. */\n'
            '  function drawBlocks() {\n',
        ),
        (
            '    (manifest.overview || []).forEach(function (block) {\n',
            '    (manifest.tab_blocks || []).forEach(function (block) {\n',
        ),
        (
            '      out[follows.column] = { kind: "in", values: [chosenKey(follows.table)] };\n',
            '      out[follows.column] = { kind: "in", values: [chosenKey(follows.table)].concat(follows.every ? [follows.every] : []) };\n',
        ),
        (
            '    this.columnsButton = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "columns",\n'
            '      onclick: function () { self.toggleChooser(); } });\n'
            '    this.controlsRow = (this.form.controls || []).length ? controlRow(this, this.form, this.labels) : null;\n'
            '    this.choiceBox = this.spec.choice ? el("div", { class: "cr-choice", "data-choice": this.spec.id }) : null;\n'
            '    var bar = el("div", { class: "rt-bar" }, [\n'
            '      this.counter,\n'
            '      el("button", { type: "button", class: "btn btn-sm btn-outline-primary", "data-act": "reset", text: "Reset view",\n'
            '        title: "Back to the starting view: its rows, its columns and its order",\n'
            '        onclick: function () { self.reset(); } }),\n'
            '      this.columnsButton,\n'
            '      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-default",\n'
            '        text: "Include the default view", title: "Includes every row of the starting view of this table",\n'
            '        onclick: function () { self.includeDefault(); } }),\n'
            '      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-shown",\n'
            '        text: "Include all shown", onclick: function () { self.includeRows(self.rows); } }),\n'
            '      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",\n'
            '        text: "Clear included", onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); self.drawChoice(); } })\n'
            '    ]);\n'
            '    if (this.form.findings) {\n',
            '    this.columnsButton = linkButton("columns", manifest.labels.columns, function () { self.toggleChooser(); });\n'
            '    this.choiceBox = this.spec.choice ? el("div", { class: "cr-choice", "data-choice": this.spec.id }) : null;\n'
            '    if (this.form.findings) {\n',
        ),
        (
            '      this.clearButton = clearTriageButton(this);\n'
            '      bar.insertBefore(this.excludedCount, this.counter.nextSibling);\n'
            '      bar.appendChild(this.clearButton);\n'
            '    }\n',
            '      this.clearButton = clearTriageButton(this);\n'
            '    }\n'
            '    var line = controlLine(this, this.form.controls || [], this.labels, [\n'
            '      menuButton("include-default", "Include the default view", function () { self.includeDefault(); }, "Includes every row of the starting view of this table"),\n'
            '      menuButton("include-shown", "Include all shown", function () { self.includeRows(self.rows); }),\n'
            '      menuButton("include-none", "Clear included", function () { selection.clear(self.spec.id); remember(); self.draw(); self.drawChoice(); }),\n'
            '      this.clearButton], [\n'
            '      linkButton("reset", manifest.labels.reset, function () { self.reset(); }, "Back to the starting view: its rows, its columns and its order"),\n'
            '      this.columnsButton]);\n',
        ),
        (
            '    [bar, this.controlsRow, this.message, this.chips, this.panel, this.scroll, this.choiceBox, this.detailBox].forEach(function (n) {\n',
            '    [line, this.message, this.panel, this.scroll, this.choiceBox, this.detailBox].forEach(function (n) {\n',
        ),
        (
            '    });\n'
            '    this.scroll.addEventListener("scroll", function () { self.draw(); });\n',
            '    });\n'
            '    inForceBox(this.spec.id).appendChild(this.chips);\n'
            '    this.scroll.addEventListener("scroll", function () { self.draw(); });\n'
            '    window.addEventListener("resize", function () { if (self.headRow && self.root.offsetParent) { self.drawHead(); } });\n',
        ),
        (
            '    this.counter.textContent = E.counterText(this.rows.length, this.scope, selection.count(this.spec.id));\n',
            '    this.counter.textContent = E.shortCounter(thousands(this.rows.length), thousands(this.scope), selection.count(this.spec.id));\n'
            '    this.counter.title = E.counterText(this.rows.length, this.scope, selection.count(this.spec.id));\n',
        ),
        (
            '    this.columnsButton.textContent = "Columns (" + this.state.shown.length + " of " + this.spec.columns.length + ")";\n',
            '    this.columnsButton.title = this.state.shown.length + " of " + this.spec.columns.length + " columns are shown";\n',
        ),
        (
            '  Frame.prototype.width = function (name) { return (this.spec.widths || {})[name] || 140; };\n',
            '  Frame.prototype.width = function (name) { return (this.fitted || {})[name] || (this.spec.widths || {})[name] || 140; };\n'
            '\n'
            '  /* The columns a table starts with stand side by side in the room there is:\n'
            '   * the wide ones give way, none below the room its heading takes. Columns\n'
            '   * that leave room are given it. A reader who adds columns gets them at their\n'
            '   * own width, and the table scrolls. */\n'
            '  Frame.prototype.fit = function () {\n'
            '    var self = this, shown = this.state.shown, room = this.scroll.clientWidth - this.stateWidth() - (this.spec.choice ? 74 : 0) - 2;\n'
            '    this.fitted = null;\n'
            '    if (room < 200 || !shown.length) { return; }\n'
            '    var own = shown.map(function (n) { return self.width(n); }), total = own.reduce(function (a, b) { return a + b; }, 0), out = {};\n'
            '    if (total <= room) {\n'
            '      if (total > room * 0.45) { shown.forEach(function (n, i) { out[n] = Math.floor(own[i] * room / total); }); this.fitted = out; }\n'
            '      return;\n'
            '    }\n'
            '    var start = E.startingState(this.spec).shown;\n'
            '    if (shown.length > start.length || shown.some(function (n) { return start.indexOf(n) < 0; })) { return; }\n'
            '    var least = shown.map(function (n, i) { return Math.min(own[i], Math.max(84, Math.round(self.label(n).length * 7.6 + 44))); });\n'
            '    var give = total - room, spare = own.reduce(function (a, w, i) { return a + w - least[i]; }, 0);\n'
            '    if (spare <= 0) { return; }\n'
            '    var part = Math.min(1, give / spare);\n'
            '    shown.forEach(function (n, i) { out[n] = Math.floor(own[i] - (own[i] - least[i]) * part); });\n'
            '    this.fitted = out;\n'
            '  };\n',
        ),
        (
            '    var self = this, sort = {};\n'
            '    this.state.sort.forEach(function (s, i) { sort[s.column] = (s.dir === "desc" ? "▼" : "▲") + (self.state.sort.length > 1 ? String(i + 1) : ""); });\n',
            '    var self = this, sort = {};\n'
            '    this.fit();\n'
            '    this.state.sort.forEach(function (s, i) { sort[s.column] = (s.dir === "desc" ? "▼" : "▲") + (self.state.sort.length > 1 ? String(i + 1) : ""); });\n',
        ),
        (
            '    frame.excludedCount.textContent = filled(labelsOf(frame.spec).excluded_count, { n: thousands(selection.excludedKeys(frame.spec.id).length) });\n',
            '    var out = selection.excludedKeys(frame.spec.id).length;\n'
            '    frame.excludedCount.textContent = out ? filled(labelsOf(frame.spec).excluded_count, { n: thousands(out) }) : "";\n',
        ),
        (
            '          if (ev.target.tagName === "INPUT" || ev.target.tagName === "A" || ev.target.tagName === "BUTTON") { return; }\n'
            '          self.showDetail(row);\n',
            '          if (ev.target.tagName === "INPUT" || ev.target.tagName === "A" || ev.target.tagName === "BUTTON") { return; }\n'
            '          if (panels && panels.rowClicked(self, row)) { return; }\n'
            '          self.showDetail(row);\n',
        ),
        (
            '  /* The controls of a form as one row: the show buttons, the steps and\n'
            '   * the boxes. `frame` sets a control with setControl(name, value); what\n'
            '   * was built is kept in frame.controls. */\n'
            '  function controlRow(frame, form, labels) {\n'
            '    var row = el("div", { class: "ev-filters" });\n'
            '    frame.controls = {};\n'
            '    form.controls.forEach(function (c) {\n'
            '      var parts = controlParts(frame, c, labels);\n'
            '      if (c.kind === "show") {\n'
            '        row.appendChild(el("span", { class: "ev-control" }, [\n'
            '          el("span", { class: "text-muted", text: labels.show + ":" })].concat(parts)));\n'
            '        return;\n'
            '      }\n'
            '      row.appendChild(el("span", { class: "ev-control ev-gap" }, [\n'
            '        el("span", { class: "text-muted", text: c.label, title: c.about })].concat(parts)));\n'
            '    });\n'
            '    return row;\n'
            '  }\n',
            '  function linkButton(act, words, click, title) {\n'
            '    return el("button", { type: "button", class: "cr-link", "data-act": act, title: title || null, text: words, onclick: click });\n'
            '  }\n'
            '  function menuButton(act, words, click, title) {\n'
            '    return el("button", { type: "button", class: "cr-menu-item", "data-act": act, title: title || null, text: words, onclick: click });\n'
            '  }\n'
            '\n'
            '  /* The place behind "How to read this" where a table says which values are\n'
            '   * in force. */\n'
            '  function inForceBox(id) { return document.querySelector(\'[data-inforce="\' + id + \'"]\') || el("div"); }\n'
            '\n'
            '  /* The link that opens what a table is, how it is read, where it is from and\n'
            '   * the values in force. */\n'
            '  function howButton(id) {\n'
            '    var box = document.getElementById("how-" + id);\n'
            '    if (!box) { return null; }\n'
            '    var button = linkButton("how", manifest.labels.how, function () {\n'
            '      box.hidden = !box.hidden;\n'
            '      button.setAttribute("aria-expanded", box.hidden ? "false" : "true");\n'
            '      window.dispatchEvent(new Event("resize"));\n'
            '    });\n'
            '    button.setAttribute("aria-expanded", "false");\n'
            '    return button;\n'
            '  }\n'
            '\n'
            '  /* The menu that takes rows into the final report or out of it. */\n'
            '  function selectMenu(choices) {\n'
            '    var menu = el("details", { class: "cr-menu" }, [el("summary", { text: manifest.labels.select }), el("div", { class: "cr-menu-box" }, choices.filter(Boolean))]);\n'
            '    menu.addEventListener("click", function (ev) { if (ev.target.tagName === "BUTTON") { menu.open = false; } });\n'
            '    return menu;\n'
            '  }\n'
            '\n'
            '  /* The one line above the rows of a table: its controls, those with no room\n'
            '   * behind "More filters"; at the right the counter, the menu that takes rows\n'
            '   * into the final report, and the links. `frame` sets a control with\n'
            '   * setControl(name, value); what was built is kept in frame.controls. */\n'
            '  function controlLine(frame, controls, labels, choices, links) {\n'
            '    var words = manifest.labels, more = null, rest = controls.filter(function (c) { return c.place === "more"; });\n'
            '    frame.controls = {};\n'
            '    var line = el("div", { class: "cr-line" }, controlNodes(frame, controls.filter(function (c) { return c.place !== "more"; }), labels));\n'
            '    if (rest.length) {\n'
            '      more = el("div", { class: "cr-more", hidden: "hidden" }, controlNodes(frame, rest, labels));\n'
            '      var button = el("button", { type: "button", class: "cr-button", "data-act": "more-filters", "aria-expanded": "false", text: words.more_filters,\n'
            '        onclick: function () { more.hidden = !more.hidden; button.setAttribute("aria-expanded", more.hidden ? "false" : "true"); } });\n'
            '      line.appendChild(button);\n'
            '    }\n'
            '    line.appendChild(el("span", { class: "cr-right" }, [frame.counter, frame.excludedCount || null, selectMenu(choices)].concat(links, [howButton(frame.spec.id)])));\n'
            '    return el("div", { class: "cr-controls" }, [line, more]);\n'
            '  }\n'
            '\n'
            '  /* The controls of a form, each with its words before it. */\n'
            '  function controlNodes(frame, controls, labels) {\n'
            '    return controls.map(function (c) {\n'
            '      var parts = controlParts(frame, c, labels);\n'
            '      if (c.kind === "show") { return el("span", { class: "ev-control", title: labels.show }, parts); }\n'
            '      return el("span", { class: "ev-control" }, [el("span", { class: "text-muted", text: c.label, title: c.about })].concat(parts));\n'
            '    });\n'
            '  }\n',
        ),
        (
            '    return [box, quick];\n',
            '    return c.place === "more" ? [box, quick] : [box];\n',
        ),
        (
            '        if (row >= 0 && table.column(column).cell(row) !== key) { drop.push([t.id, k]); }\n',
            '        if (row >= 0 && table.column(column).cell(row) !== key && table.column(column).cell(row) !== t.form.follows.every) { drop.push([t.id, k]); }\n',
        ),
        (
            '        if (row >= 0 && table.column(column).cell(row) !== key) { drop.push([t.id, k, true]); }\n',
            '        if (row >= 0 && table.column(column).cell(row) !== key && table.column(column).cell(row) !== t.form.follows.every) { drop.push([t.id, k, true]); }\n',
        ),
        (
            '      frames[tableId].draw();\n',
            '      if (frames[tableId]) { frames[tableId].draw(); }\n'
            '      if (panels) { panels.changed(); }\n',
        ),
        (
            '    frames[tableId].draw();\n'
            '    frames[tableId].drawChoice();\n',
            '    if (frames[tableId]) { frames[tableId].draw(); frames[tableId].drawChoice(); }\n',
        ),
        (
            '    dependents(tableId).forEach(followChoice);\n'
            '    Object.keys(figures).forEach(function (id) { figures[id].draw(); });\n'
            '    lostAgain();\n',
            '    dependents(tableId).forEach(followChoice);\n'
            '    lostAgain();\n'
            '    drawCounts();\n'
            '    if (panels) { panels.chosen(tableId); }\n',
        ),
        (
            '    this.opened = {};          // key -> true: the rows whose records are shown\n',
            '    this.picked = null;        // the key of the row that is opened under the table\n',
        ),
        (
            '    var self = this, form = this.form, row = controlRow(this, form, form.labels);\n'
            '    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-primary ev-gap", "data-act": "include-shown",\n'
            '      text: form.labels.include_shown, onclick: function () { self.includeRows(self.rows); } }));\n'
            '    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",\n'
            '      text: form.labels.clear, onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } }));\n'
            '    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-primary", "data-act": "reset",\n'
            '      text: form.labels.reset, title: "Back to the starting view: its rows and its order", onclick: function () { self.reset(); } }));\n',
            '    var self = this, form = this.form;\n',
        ),
        (
            '      this.clearButton = clearTriageButton(this);\n'
            '      row.appendChild(this.clearButton);\n'
            '    }\n'
            '    row.appendChild(this.counter);\n'
            '    if (this.excludedCount) { row.appendChild(this.excludedCount); }\n'
            '    this.inForce = el("div", { class: "ev-inforce" });\n'
            '    this.message = el("div", { class: "rt-message", hidden: "hidden" });\n',
            '      this.clearButton = clearTriageButton(this);\n'
            '    }\n'
            '    var row = controlLine(this, form.controls, form.labels, [\n'
            '      menuButton("include-shown", form.labels.include_shown, function () { self.includeRows(self.rows); }),\n'
            '      menuButton("include-none", form.labels.clear, function () { selection.clear(self.spec.id); remember(); self.draw(); }),\n'
            '      this.clearButton], [\n'
            '      linkButton("reset", manifest.labels.reset, function () { self.reset(); }, "Back to the starting view: its rows and its order")]);\n'
            '    this.inForce = el("div", { class: "ev-inforce" });\n'
            '    inForceBox(this.spec.id).appendChild(this.inForce);\n'
            '    this.message = el("div", { class: "rt-message", hidden: "hidden" });\n',
        ),
        (
            '    [row, this.inForce, this.message,\n'
            '     el("div", { class: "table-responsive" }, [el("table", { class: "table table-sm table-hover align-middle ev-table" },\n'
            '       [el("thead", {}, [this.headRow]), this.body])]),\n'
            '     this.more].forEach(function (n) { self.root.appendChild(n); });\n',
            '    /* The rows stand in a frame of their own, so that the opened event is in\n'
            '     * view under them; the circle of the genome stands beside it. */\n'
            '    this.besides = el("div", { class: "ev-body" }, [el("div", { class: "ev-scroll", tabindex: "0" }, [el("table", { class: "table table-sm table-hover align-middle ev-table" },\n'
            '      [el("thead", {}, [this.headRow]), this.body]), this.more])]);\n'
            '    [row, this.message, this.besides].forEach(function (n) { self.root.appendChild(n); });\n',
        ),
        (
            '      remember();\n'
            '    });\n',
            '      remember();\n'
            '      if (panels) { panels.viewed(self); }\n'
            '    });\n',
        ),
        (
            '    this.counter.textContent = this.words("count", { shown: this.rows.length, rows: this.table.rows,\n'
            '      included: selection.count(this.spec.id) });\n',
            '    this.counter.textContent = E.shortCounter(thousands(this.rows.length), thousands(this.table.rows), selection.count(this.spec.id));\n'
            '    this.counter.title = this.words("count", { shown: this.rows.length, rows: this.table.rows, included: selection.count(this.spec.id) });\n',
        ),
        (
            '    this.state = E.startingState(this.spec);\n'
            '    this.limit = this.form.rows_drawn;\n'
            '    this.opened = {};\n'
            '    this.clearBoxes();\n'
            '    this.refresh();\n',
            '    this.state = E.startingState(this.spec);\n'
            '    this.limit = this.form.rows_drawn;\n'
            '    this.clearBoxes();\n'
            '    this.refresh();\n',
        ),
        (
            '  EventFrame.prototype.hideDetail = function () { this.opened = {}; };\n',
            '  EventFrame.prototype.hideDetail = function () { /* the opened row stands in its own panel */ };\n',
        ),
        (
            '    var tr = el("tr", { class: "ev-row" + (selection.has(this.spec.id, key) ? " rt-in" : "") + (selection.isExcluded(this.spec.id, key) ? " rt-out" : "") + (this.opened[key] ? " ev-open" : ""),\n',
            '    var tr = el("tr", { class: "ev-row" + (selection.has(this.spec.id, key) ? " rt-in" : "") + (selection.isExcluded(this.spec.id, key) ? " rt-out" : "") + (this.picked === key ? " ev-open" : ""),\n',
        ),
        (
            '          "data-act": "open", "aria-expanded": self.opened[key] ? "true" : "false",\n'
            '          text: (self.opened[key] ? "▼" : "▶") + (n === "" ? "" : " " + n) })]));\n',
            '          "data-act": "open", "aria-pressed": self.picked === key ? "true" : "false",\n'
            '          text: (self.picked === key ? "▼" : "▶") + (n === "" ? "" : " " + n) })]));\n',
        ),
        (
            '\n'
            '  EventFrame.prototype.toggle = function (row) {\n'
            '    var self = this, key = this.table.key(row), source = this.form.made_from;\n'
            '    if (this.opened[key]) { delete this.opened[key]; this.draw(); return; }\n'
            '    this.opened[key] = true;\n'
            '    if (!source) { this.draw(); return; }\n',
            '\n'
            '  /* Opens a row: it is marked in the table, and the panel under the table\n'
            '   * draws it and holds its fields. */\n'
            '  EventFrame.prototype.toggle = function (row) {\n'
            '    var self = this, source = this.form.made_from;\n'
            '    this.picked = this.table.key(row);\n'
            '    function open() { self.draw(); if (panels) { panels.openRow(self, row); } }\n'
            '    if (!source) { open(); return; }\n',
        ),
        (
            '      if (problem) { self.fail(problem); return; }\n'
            '      self.draw();\n'
            '    });\n',
            '      if (problem) { self.fail(problem); return; }\n'
            '      open();\n'
            '    });\n',
        ),
        (
            '    var box = el("td", { colspan: this.cells.length, class: "ev-detail-box" }, [cellList(this.spec, rest, get, form.styles)]);\n'
            '    var tr = el("tr", { class: "ev-detail", "data-detail": table.key(row) }, [box]);\n'
            '    if (!source || !form.columns.rows || !tables[source]) { return tr; }\n',
            '    var box = el("div", { class: "ev-detail-box", "data-detail": table.key(row) }, [cellList(this.spec, rest, get, form.styles)]);\n'
            '    if (!source || !form.columns.rows || !tables[source]) { return box; }\n',
        ),
        (
            '      else { box.appendChild(fold); }\n'
            '    });\n'
            '    return tr;\n'
            '  };\n'
            '\n',
            '      else { box.appendChild(fold); }\n'
            '    });\n'
            '    return box;\n'
            '  };\n'
            '\n',
        ),
        (
            '        this.body.appendChild(this.rowNode(row));\n'
            '        if (this.opened[this.table.key(row)]) { this.body.appendChild(this.detailNode(row)); }\n'
            '      }\n',
            '        this.body.appendChild(this.rowNode(row));\n'
            '      }\n',
        ),
        (
            '  function ChartFrame(root, chart) {\n',
            '  /* With `once` the chart is drawn a single time at the width of a printed\n'
            '   * page, for the final report, and once() is called. */\n'
            '  function ChartFrame(root, chart, once) {\n',
        ),
        (
            '    window.addEventListener("resize", function () { self.draw(); });\n'
            '    window.addEventListener("beforeprint", function () { self.paper = true; self.draw(); });\n'
            '    window.addEventListener("afterprint", function () { self.paper = false; self.draw(); });\n',
            '    if (once) { this.paper = true; }\n'
            '    else { window.addEventListener("resize", function () { self.draw(); }); }\n'
            '    if (!once) { window.addEventListener("beforeprint", function () { self.paper = true; self.draw(); }); }\n'
            '    if (!once) { window.addEventListener("afterprint", function () { self.paper = false; self.draw(); }); }\n',
        ),
        (
            '      self.withLost(function () { self.draw(); });\n',
            '      self.withLost(function () { self.draw(); if (once) { once(); } });\n',
        ),
        (
            '          var box = [x0, cy - 6, x0 + w, cy + 6];\n',
            '          var box = [x0, cy - 7, x0 + w, cy + 7];\n',
        ),
        (
            '      var i = nearest(ev), frame = frames[self.chart.data];\n'
            '      if (i >= 0 && frame) { frame.goTo(i); }\n',
            '      var i = nearest(ev), frame = frameOf(self.chart.data);\n'
            '      if (i >= 0 && frame) { showTable(self.chart.data); frame.goTo(i); }\n',
        ),
        (
            '    }\n'
            '  };\n'
            '\n'
            '  /* ------------------------------------------------------------------ */\n'
            '  /* a figure: tracks on one axis                                        */\n'
            '  /* ------------------------------------------------------------------ */\n'
            '\n'
            '  /* The colour of a look, on the white of the page: those of the printed\n'
            '   * picture of the pipeline. */\n'
            '  var INK = { strong: "#ec4647", cool: "#257de0", good: "#008a17", warm: "#b98900", plain: "#343a40", text: "#343a40" };\n'
            '  var MEASURED = "rgba(73, 80, 87, 0.5)";\n'
            '  var TRACK = { height: 150, left: 56, right: 10, top: 8, bottom: 18, foot: 16 };\n'
            '\n'
            '  function numbersOf(column) {\n'
            '    var numbers = column.numbers(), codes = column.codes;\n'
            '    return function (row) { return numbers[codes ? codes[row] : 0]; };\n'
            '  }\n'
            '\n'
            '  /* Steps of a scale that read well: 1, 2 or 5 times a power of ten. */\n'
            '  function niceStep(span, about) {\n'
            '    var raw = span / Math.max(1, about), power = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), part = raw / power;\n'
            '    return (part < 1.5 ? 1 : part < 3.5 ? 2 : part < 7.5 ? 5 : 10) * power;\n'
            '  }\n'
            '\n'
            '  function trimmed(number) { return String(Number(number.toPrecision(6))); }\n'
            '\n'
            '  function FigureFrame(root, fig) {\n'
            '    this.root = root;\n'
            '    this.fig = fig;\n'
            '    this.view = null;        // null: the whole genome; or the name of a chromosome\n'
            '    this.tracks = [];        // {track, canvas, x0, x1, y, low, high, chrom, order}\n'
            '    this.ready = false;\n'
            '    this.drawn = {};         // track -> what was last drawn, for the tests and the readout\n'
            '    this.build();\n'
            '    this.load();\n'
            '  }\n'
            '\n'
            '  /* The table whose chosen row decides what is drawn over the tracks. */\n'
            '  FigureFrame.prototype.choiceTable = function () {\n'
            '    var found = null;\n'
            '    this.fig.tracks.forEach(function (t) {\n'
            '      var spec = t.overlay ? specs[t.overlay.table] : null;\n'
            '      if (!found && spec && spec.status === "built" && spec.form.follows) { found = spec.form.follows.table; }\n'
            '    });\n'
            '    return found && specs[found] && specs[found].status === "built" ? found : null;\n'
            '  };\n'
            '\n'
            '  FigureFrame.prototype.words = function () {\n'
            '    var owner = this.choiceTable();\n'
            '    return merged(manifest.labels, owner ? specs[owner].form.labels : null);\n'
            '  };\n'
            '\n'
            '  FigureFrame.prototype.build = function () {\n'
            '    var self = this;\n'
            '    this.pager = el("div", { class: "fig-pager btn-group btn-group-sm flex-wrap", role: "group" });\n'
            '    this.legend = el("div", { class: "fig-legend" });\n'
            '    this.message = el("div", { class: "rt-message", hidden: "hidden" });\n'
            '    this.readout = el("div", { class: "fig-readout", role: "status", text: manifest.labels.figure_place });\n'
            '    clear(this.root);\n'
            '    [this.pager, this.legend, this.message].forEach(function (n) { self.root.appendChild(n); });\n'
            '    this.fig.tracks.forEach(function (track) {\n'
            '      if (track.status !== "built") {\n'
            '        self.root.appendChild(el("p", { class: "cr-empty fig-notrun", "data-track": track.id, text: track.title + ": " + track.status + ": " + track.reason }));\n'
            '        return;\n'
            '      }\n'
            '      var canvas = el("canvas", { class: "fig-canvas", role: "img", "aria-label": track.title + ". " + track.about });\n'
            '      var cross = el("div", { class: "fig-cross", hidden: "hidden" });\n'
            '      var held = { track: track, canvas: canvas, cross: cross };\n'
            '      self.tracks.push(held);\n'
            '      self.root.appendChild(el("div", { class: "fig-track", "data-track": track.id }, [\n'
            '        el("div", { class: "fig-title", title: track.about }, [el("strong", { text: track.title }),\n'
            '          el("span", { class: "text-muted", text: track.data.rows ? "" : " " + (track.notes || []).join(" ") })]),\n'
            '        el("div", { class: "fig-plot" }, [canvas, cross])]));\n'
            '      canvas.addEventListener("mousemove", function (ev) { self.point(held, ev); });\n'
            '      canvas.addEventListener("mouseleave", function () { self.unpoint(); });\n'
            '    });\n'
            '    this.root.appendChild(this.readout);\n'
            '    window.addEventListener("resize", function () { self.draw(); });\n'
            '  };\n'
            '\n'
            '  FigureFrame.prototype.fail = Frame.prototype.fail;\n'
            '\n'
            '  /* Loads the values of the tracks and the columns of the tables that are\n'
            '   * drawn over them. */\n'
            '  FigureFrame.prototype.load = function () {\n'
            '    var self = this, wanted = [];\n'
            '    this.tracks.forEach(function (held) {\n'
            '      var track = held.track, over = track.overlay;\n'
            '      wanted.push([track.data.id, track.data.columns]);\n'
            '      if (over) {\n'
            '        var names = [over.value, over.chrom, over.start, over.end, over.state], spec = specs[over.table];\n'
            '        if (spec.form.follows) { names.push(spec.form.follows.column); }\n'
            '        wanted.push([over.table, names]);\n'
            '      }\n'
            '    });\n'
            '    var left = wanted.length, failed = null;\n'
            '    if (!left) { this.ready = true; return; }\n'
            '    wanted.forEach(function (w) {\n'
            '      ensureColumns(w[0], w[1], function (problem) {\n'
            '        failed = failed || problem;\n'
            '        if (--left === 0) {\n'
            '          if (failed) { self.fail(failed); return; }\n'
            '          self.prepare();\n'
            '          self.ready = true;\n'
            '          self.draw();\n'
            '        }\n'
            '      });\n'
            '    });\n'
            '  };\n'
            '\n'
            '  /* The axis: the chromosomes the tracks and what is drawn over them\n'
            '   * name, in the order a reader expects, each as long as the furthest\n'
            '   * place any of them holds on it. */\n'
            '  FigureFrame.prototype.prepare = function () {\n'
            '    var self = this, reach = Object.create(null);\n'
            '    function see(name, place) { if (!isNaN(place) && !(reach[name] >= place)) { reach[name] = place; } }\n'
            '    this.tracks.forEach(function (held) {\n'
            '      var track = held.track, table = tables[track.data.id], roles = track.roles;\n'
            '      var chrom = table.column(roles.chrom), start = numbersOf(table.column(roles.start));\n'
            '      var end = roles.end ? numbersOf(table.column(roles.end)) : start;\n'
            '      for (var r = 0; r < table.rows; r++) { see(chrom.cell(r), end(r)); }\n'
            '      var over = track.overlay;\n'
            '      if (over) {\n'
            '        var from = tables[over.table], names = from.column(over.chrom), ends = numbersOf(from.column(over.end));\n'
            '        for (var s = 0; s < from.rows; s++) { see(names.cell(s), ends(s)); }\n'
            '      }\n'
            '    });\n'
            '    this.names = Object.keys(reach).sort(E.naturalCompare);\n'
            '    this.offset = Object.create(null);\n'
            '    this.length = reach;\n'
            '    this.total = 0;\n'
            '    this.names.forEach(function (name) { self.offset[name] = self.total; self.total += reach[name]; });\n'
            '    this.tracks.forEach(function (held) {\n'
            '      var track = held.track, table = tables[track.data.id], roles = track.roles, n = table.rows;\n'
            '      var chrom = table.column(roles.chrom), start = numbersOf(table.column(roles.start));\n'
            '      var end = roles.end ? numbersOf(table.column(roles.end)) : null;\n'
            '      var value = numbersOf(table.column(roles.value));\n'
            '      var low = roles.low ? numbersOf(table.column(roles.low)) : null, high = roles.high ? numbersOf(table.column(roles.high)) : null;\n'
            '      held.x0 = new Float64Array(n); held.x1 = end ? new Float64Array(n) : null; held.y = new Float64Array(n);\n'
            '      held.low = low ? new Float64Array(n) : null; held.high = high ? new Float64Array(n) : null;\n'
            '      held.table = table; held.chrom = chrom;\n'
            '      /* which chromosome a mark is on, by its place in the axis: a view\n'
            '       * of one chromosome holds its marks and no mark of its neighbours,\n'
            '       * whatever lies exactly where the two meet */\n'
            '      held.where = new Uint16Array(n);\n'
            '      var place = Object.create(null);\n'
            '      self.names.forEach(function (name, i) { place[name] = i; });\n'
            '      var rising = true;\n'
            '      for (var r = 0; r < n; r++) {\n'
            '        var at = self.offset[chrom.cell(r)];\n'
            '        held.where[r] = place[chrom.cell(r)];\n'
            '        held.x0[r] = at + start(r);\n'
            '        if (end) { held.x1[r] = at + end(r); }\n'
            '        held.y[r] = value(r);\n'
            '        if (low) { held.low[r] = low(r); held.high[r] = high(r); }\n'
            '        if (r && held.x0[r] < held.x0[r - 1]) { rising = false; }\n'
            '      }\n'
            '      held.order = new Uint32Array(n);\n'
            '      for (var i = 0; i < n; i++) { held.order[i] = i; }\n'
            '      if (!rising) { held.order.sort(function (a, b) { return held.x0[a] - held.x0[b]; }); }\n'
            '    });\n'
            '    clear(this.pager);\n'
            '    function button(label, view) {\n'
            '      self.pager.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-view": view === null ? "" : view,\n'
            '        text: label, onclick: function () { self.view = view; self.draw(); } }));\n'
            '    }\n'
            '    button(manifest.labels.figure_whole, null);\n'
            '    this.names.forEach(function (name) { button(name.replace(/^chr/, ""), name); });\n'
            '  };\n'
            '\n'
            '  /* The rows of the table drawn over a track that belong to the chosen\n'
            '   * row: [{chrom, x0, x1, value, state}]. */\n'
            '  FigureFrame.prototype.over = function (track) {\n'
            '    var over = track.overlay, out = [];\n'
            '    if (!over) { return out; }\n'
            '    var spec = specs[over.table], table = tables[over.table], follows = spec.form.follows;\n'
            '    var wanted = follows && specs[follows.table].status === "built" ? chosenKey(follows.table) : null;\n'
            '    var by = follows ? table.column(follows.column) : null;\n'
            '    var chrom = table.column(over.chrom), start = numbersOf(table.column(over.start)), end = numbersOf(table.column(over.end));\n'
            '    var value = numbersOf(table.column(over.value)), state = table.column(over.state);\n'
            '    for (var r = 0; r < table.rows; r++) {\n'
            '      if (by && wanted !== null && by.cell(r) !== wanted) { continue; }\n'
            '      var at = this.offset[chrom.cell(r)], v = value(r);\n'
            '      if (at === undefined || isNaN(v) || isNaN(start(r)) || isNaN(end(r))) { continue; }\n'
            '      out.push({ chrom: chrom.cell(r), x0: at + start(r), x1: at + end(r), value: v, state: state.cell(r) });\n'
            '    }\n'
            '    return out;\n'
            '  };\n'
            '\n'
            '  FigureFrame.prototype.stateStyle = function (track, state) {\n'
            '    var over = track.overlay;\n'
            '    return (((this.fig.styles || {})[over.table] || {})[over.state] || {})[state] || null;\n'
            '  };\n'
            '\n'
            '  /* The scale of a track over the part of the axis in view. */\n'
            '  FigureFrame.prototype.scale = function (held, only, lines) {\n'
            '    var range = held.track.range, lo = Infinity, hi = -Infinity, n = held.y.length;\n'
            '    function see(v) { if (!isNaN(v)) { if (v < lo) { lo = v; } if (v > hi) { hi = v; } } }\n'
            '    if (range.kind !== "fixed") {\n'
            '      for (var r = 0; r < n; r++) {\n'
            '        if (only >= 0 && held.where[r] !== only) { continue; }\n'
            '        see(held.y[r]);\n'
            '        if (held.high) { see(held.high[r]); see(held.low[r]); }\n'
            '      }\n'
            '      lines.forEach(function (l) { see(l.value); });\n'
            '    }\n'
            '    if (range.kind === "fixed") { return [range.low, range.high]; }\n'
            '    if (range.kind === "symmetric") {\n'
            '      var most = Math.max(Math.abs(lo), Math.abs(hi));\n'
            '      most = !isFinite(most) ? range.low : Math.min(range.high, Math.max(range.low, most * 1.05));\n'
            '      return [-most, most];\n'
            '    }\n'
            '    return [0, !isFinite(hi) ? range.low : Math.min(range.high, Math.max(range.low, hi * 1.05))];\n'
            '  };\n'
            '\n'
            '  FigureFrame.prototype.draw = function () {\n'
            '    if (!this.ready || !this.root.offsetParent) { return; }\n'
            '    var self = this, words = this.words(), owner = this.choiceTable();\n'
            '    var from = this.view === null ? 0 : this.offset[this.view];\n'
            '    var to = this.view === null ? this.total : from + this.length[this.view];\n'
            '    var width = Math.max(480, this.root.clientWidth), ratio = window.devicePixelRatio || 1;\n'
            '    Array.prototype.forEach.call(this.pager.children, function (b) {\n'
            '      b.classList.toggle("active", b.getAttribute("data-view") === (self.view === null ? "" : self.view));\n'
            '    });\n'
            '    this.from = from; this.to = to;\n'
            '    var seen = Object.create(null), only = this.view === null ? -1 : this.names.indexOf(this.view);\n'
            '    this.tracks.forEach(function (held, index) {\n'
            '      var track = held.track, last = index === self.tracks.length - 1;\n'
            '      var height = TRACK.height + (last ? TRACK.foot : 0), canvas = held.canvas;\n'
            '      canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);\n'
            '      canvas.style.width = width + "px"; canvas.style.height = height + "px";\n'
            '      var g = canvas.getContext("2d");\n'
            '      g.setTransform(ratio, 0, 0, ratio, 0, 0);\n'
            '      g.clearRect(0, 0, width, height);\n'
            '      var left = TRACK.left, right = width - TRACK.right, top = TRACK.top, bottom = TRACK.height - TRACK.bottom;\n'
            '      var lines = self.over(track).filter(function (l) { return self.view === null || l.chrom === self.view; });\n'
            '      var mirrored = track.overlay && track.overlay.mirror;\n'
            '      var scale = self.scale(held, only, lines);\n'
            '      function X(x) { return left + (x - from) / (to - from) * (right - left); }\n'
            '      function Y(v) { return bottom - (Math.min(scale[1], Math.max(scale[0], v)) - scale[0]) / (scale[1] - scale[0]) * (bottom - top); }\n'
            '      held.X = X; held.plot = { left: left, right: right, top: top, bottom: bottom };\n'
            '\n'
            '      /* the scale: a few lines across, their values at the left */\n'
            '      g.font = "11px system-ui, sans-serif"; g.textBaseline = "middle"; g.textAlign = "right";\n'
            '      var step = niceStep(scale[1] - scale[0], 4);\n'
            '      for (var v = Math.ceil(scale[0] / step - 1e-9) * step; v <= scale[1] + step * 1e-9; v += step) {\n'
            '        g.strokeStyle = Math.abs(v) < step * 1e-6 ? "#adb5bd" : "#e9ecef"; g.lineWidth = 1;\n'
            '        g.beginPath(); g.moveTo(left, Math.round(Y(v)) + 0.5); g.lineTo(right, Math.round(Y(v)) + 0.5); g.stroke();\n'
            '        g.fillStyle = "#6c757d"; g.fillText(trimmed(v), left - 6, Y(v));\n'
            '      }\n'
            '      /* the chromosomes: a line where one ends; their names under the last track */\n'
            '      g.textAlign = "center"; g.textBaseline = "top";\n'
            '      self.names.forEach(function (name) {\n'
            '        var a = self.offset[name], b = a + self.length[name];\n'
            '        if (b < from || a > to) { return; }\n'
            '        if (b <= to) {\n'
            '          g.strokeStyle = "#ced4da"; g.lineWidth = 1;\n'
            '          g.beginPath(); g.moveTo(Math.round(X(b)) + 0.5, top); g.lineTo(Math.round(X(b)) + 0.5, bottom); g.stroke();\n'
            '        }\n'
            '        if (last && self.view === null && X(b) - X(a) > 16) {\n'
            '          g.fillStyle = "#495057"; g.fillText(name.replace(/^chr/, ""), (X(a) + X(b)) / 2, bottom + 4);\n'
            '        }\n'
            '      });\n'
            '      if (last && self.view !== null) {\n'
            '        var mb = niceStep((to - from) / 1e6, 8);\n'
            '        g.fillStyle = "#495057";\n'
            '        for (var m = 0; m * 1e6 <= to - from; m += mb) { g.fillText(trimmed(m) + " Mb", X(from + m * 1e6), bottom + 4); }\n'
            '      }\n'
            '      g.strokeStyle = "#adb5bd"; g.lineWidth = 1; g.strokeRect(left + 0.5, top + 0.5, right - left - 1, bottom - top - 1);\n'
            '\n'
            '      /* the measured values */\n'
            '      var points = 0, n = held.y.length;\n'
            '      g.fillStyle = MEASURED; g.strokeStyle = MEASURED; g.lineWidth = 1;\n'
            '      for (var r = 0; r < n; r++) {\n'
            '        var x0 = held.x0[r], x1 = held.x1 ? held.x1[r] : x0, y = held.y[r];\n'
            '        if ((only >= 0 && held.where[r] !== only) || isNaN(y)) { continue; }\n'
            '        points++;\n'
            '        var a = Math.max(left, X(x0)), b = Math.min(right, X(x1));\n'
            '        if (held.high) {\n'
            '          g.beginPath(); g.moveTo((a + b) / 2, Y(held.low[r])); g.lineTo((a + b) / 2, Y(held.high[r])); g.stroke();\n'
            '        }\n'
            '        g.fillRect(a - (b - a < 2 ? 1 : 0), Y(y) - 1, Math.max(2, b - a), 2);\n'
            '      }\n'
            '      /* what the chosen row predicts, drawn over them */\n'
            '      lines.forEach(function (l) {\n'
            '        var style = self.stateStyle(track, l.state), look = style ? style.style : "plain";\n'
            '        seen[l.state] = { look: look, text: style ? style.shown_as : l.state };\n'
            '        g.strokeStyle = INK[look] || INK.plain; g.lineWidth = 2;\n'
            '        (mirrored ? [l.value, 1 - l.value] : [l.value]).forEach(function (value) {\n'
            '          g.beginPath(); g.moveTo(Math.max(left, X(l.x0)), Y(value)); g.lineTo(Math.min(right, X(l.x1)), Y(value)); g.stroke();\n'
            '        });\n'
            '      });\n'
            '      self.drawn[track.id] = { points: points, lines: lines.length, scale: scale, view: self.view,\n'
            '                               chosen: owner ? chosenKey(owner) : null };\n'
            '    });\n'
            '    /* the key: the measured values, then the states that are in view */\n'
            '    clear(this.legend);\n'
            '    this.legend.appendChild(el("span", { class: "fig-key" }, [el("span", { class: "fig-swatch", style: "background:" + MEASURED }), " " + words.figure_measured]));\n'
            '    if (owner) {\n'
            '      this.legend.appendChild(el("span", { class: "fig-key fig-key-chosen", "data-chosen": chosenKey(owner),\n'
            '        text: filled(words.figure_predicted, { key: chosenKey(owner) }) + ":" }));\n'
            '    }\n'
            '    Object.keys(seen).sort().forEach(function (state) {\n'
            '      self.legend.appendChild(el("span", { class: "fig-key", "data-state": state }, [\n'
            '        el("span", { class: "fig-swatch fig-line", style: "background:" + (INK[seen[state].look] || INK.plain) }), " " + seen[state].text]));\n'
            '    });\n'
            '    this.unpoint();\n'
            '  };\n'
            '\n'
            '  /* The place under the pointer and what each track holds there. */\n'
            '  FigureFrame.prototype.point = function (held, ev) {\n'
            '    var self = this, box = held.canvas.getBoundingClientRect(), px = ev.clientX - box.left, plot = held.plot;\n'
            '    if (!plot || px < plot.left || px > plot.right) { this.unpoint(); return; }\n'
            '    var x = this.from + (px - plot.left) / (plot.right - plot.left) * (this.to - this.from);\n'
            '    this.tracks.forEach(function (t) { t.cross.hidden = false; t.cross.style.left = px + "px"; });\n'
            '    this.readout.textContent = this.read(x, (this.to - this.from) / (plot.right - plot.left) * 6);\n'
            '  };\n'
            '\n'
            '  FigureFrame.prototype.unpoint = function () {\n'
            '    this.tracks.forEach(function (t) { t.cross.hidden = true; });\n'
            '    this.readout.textContent = manifest.labels.figure_place;\n'
            '  };\n'
            '\n'
            '  /* What the figure holds at a place of the axis, in words: the place,\n'
            '   * and for each track the measured value nearest to it (no further than\n'
            '   * `near`) and what is drawn over the track there. */\n'
            '  FigureFrame.prototype.read = function (x, near) {\n'
            '    var self = this, words = this.words(), name = null;\n'
            '    this.names.forEach(function (n) { if (x >= self.offset[n] && x <= self.offset[n] + self.length[n]) { name = name || n; } });\n'
            '    if (name === null) { return manifest.labels.figure_place; }\n'
            '    var parts = [name + ":" + thousands(String(Math.round(x - this.offset[name])))];\n'
            '    this.tracks.forEach(function (held) {\n'
            '      var order = held.order, lo = 0, hi = order.length - 1, best = -1, text = [];\n'
            '      while (lo <= hi) {\n'
            '        var mid = (lo + hi) >> 1;\n'
            '        if (held.x0[order[mid]] <= x) { best = mid; lo = mid + 1; } else { hi = mid - 1; }\n'
            '      }\n'
            '      /* of the chromosome the place is on: never a mark or a line of its\n'
            '       * neighbour, whatever lies exactly where the two meet */\n'
            '      var pick = -1, far = near, on = self.names.indexOf(name);\n'
            '      [best, best + 1].forEach(function (i) {\n'
            '        if (i < 0 || i >= order.length) { return; }\n'
            '        var r = order[i], d = held.x1 && x >= held.x0[r] && x <= held.x1[r] ? 0 : Math.abs(held.x0[r] - x);\n'
            '        if (held.where[r] === on && d <= far && !isNaN(held.y[r])) { far = d; pick = r; }\n'
            '      });\n'
            '      text.push(pick < 0 ? words.figure_nothing : words.figure_measured + " " + trimmed(held.y[pick]));\n'
            '      self.over(held.track).forEach(function (l) {\n'
            '        if (l.chrom !== name || x < l.x0 || x > l.x1) { return; }\n'
            '        var style = self.stateStyle(held.track, l.state);\n'
            '        text.push(filled(words.figure_predicted, { key: self.choiceTable() ? chosenKey(self.choiceTable()) : "" }).trim() + " " +\n'
            '          trimmed(l.value) + " (" + (style ? style.shown_as : l.state) + ")");\n'
            '      });\n'
            '      parts.push(held.track.title + ": " + text.join("; "));\n'
            '    });\n'
            '    return parts.join(" · ");\n'
            '  };\n',
            '    }\n'
            '  };\n',
        ),
        (
            '    var bar = el("div", { class: "rt-bar" }, [\n'
            '      this.counter].concat(this.leftOut ? [this.leftOut] : [], [this.excludedCount,\n',
            '    var bar = el("div", { class: "cr-line" }, [\n'
            '      this.counter, this.leftOut, this.excludedCount,\n',
        ),
        (
            '      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-shown",\n'
            '        text: "Include all shown", onclick: function () { self.includeRows(self.rows); } }),\n'
            '      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",\n'
            '        text: "Clear included", onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } }),\n'
            '      this.clearButton\n'
            '    ]));\n',
            '      el("span", { class: "cr-right" }, [selectMenu([\n'
            '        menuButton("include-shown", "Include all shown", function () { self.includeRows(self.rows); }),\n'
            '        menuButton("include-none", "Clear included", function () { selection.clear(self.spec.id); remember(); self.draw(); }),\n'
            '        this.clearButton]), howButton(this.spec.id)])]);\n',
        ),
        (
            '      el("div", { class: "vb-main" }, [bar, this.message, this.chips, this.split])]));\n',
            '      el("div", { class: "vb-main" }, [bar, this.message, this.split])]));\n'
            '    inForceBox(this.spec.id).appendChild(this.chips);\n',
        ),
        (
            '    this.counter.textContent = E.counterText(thousands(this.rows.length), thousands(this.scope), thousands(selection.count(id)));\n',
            '    this.counter.textContent = E.shortCounter(thousands(this.rows.length), thousands(this.scope), selection.count(id));\n'
            '    this.counter.title = E.counterText(thousands(this.rows.length), thousands(this.scope), thousands(selection.count(id)));\n',
        ),
        (
            '      drawFinal(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final));\n'
            '    }\n',
            '      drawFinal(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final));\n'
            '      if (panels) { panels.final(document.getElementById("final-body")); }\n'
            '    }\n',
        ),
        (
            '      if (t.choice) { names = names.concat(t.form.choice.cards || [], t.form.choice.lines); }\n'
            '      if (t.pictures) { names.push(t.pictures.column); }\n'
            '      sort.forEach(function (s) { if (t.files[s.column] && names.indexOf(s.column) < 0) { names.push(s.column); } });\n',
            '      if (t.choice) { names = names.concat(t.form.choice.cards || [], t.form.choice.lines); }\n'
            '      sort.forEach(function (s) { if (t.files[s.column] && names.indexOf(s.column) < 0) { names.push(s.column); } });\n',
        ),
        (
            '      " · report build " + manifest.build + " · " + selection.count() + " rows included" }));\n',
            '      " · report build " + manifest.build + " · " + selection.count() + " rows included" +\n'
            '      (selection.drawingIds().length ? " · " + selection.drawingIds().length + " drawings" : "") }));\n',
        ),
        (
            '        statedList(choice.lines, "data-line")]);\n'
            '      if (choice.picture) {\n'
            '        more.appendChild(el("figure", { class: "final-chosen-picture" }, [\n'
            '          el("img", { src: choice.picture.split("/").map(encodeURIComponent).join("/"), alt: labels.picture }),\n'
            '          el("figcaption", { text: labels.picture })]));\n'
            '      }\n'
            '      box.appendChild(more);\n',
            '        statedList(choice.lines, "data-line")]);\n'
            '      box.appendChild(more);\n',
        ),
        (
            '        if (section.rows.length) { box.appendChild(table); }\n'
            '        section.rows.forEach(function (r) {\n'
            '          /* the picture of the chosen row stands above, with its lines */\n'
            '          if (!r.picture || shownChoice[section.table] === r.key) { return; }\n'
            '          var said = labelsOf(spec).picture + " (" + r.key + ")";\n'
            '          box.appendChild(el("figure", { class: "final-picture", "data-table": section.table, "data-key": r.key }, [\n'
            '            el("img", { src: r.picture.split("/").map(encodeURIComponent).join("/"), alt: said }),\n'
            '            el("figcaption", { text: said })]));\n'
            '        });\n'
            '        if ((section.excluded || []).length) {\n',
            '        if (section.rows.length) { box.appendChild(table); }\n'
            '        if ((section.excluded || []).length) {\n',
        ),
        (
            '        var cells = form.cells[part].filter(function (c) { return c.kind !== "open" && c.kind !== "include"; });\n',
            '        var printed = part === "row" && (form.cells.final || []).length ? "final" : part;\n'
            '        var cells = form.cells[printed].filter(function (c) { return c.kind !== "open" && c.kind !== "include"; });\n',
        ),
        (
            '\n'
            '  function saveSelection() {\n'
            '    var text = JSON.stringify(selection.toJSON(about()), null, 2) + "\\n";\n'
            '    var link = el("a", { href: URL.createObjectURL(new Blob([text], { type: "application/json" })),\n'
            '      download: manifest.case + ".selection.json" });\n'
            '    document.body.appendChild(link); link.click(); document.body.removeChild(link);\n',
            '\n'
            '  /* The file of a selection also carries each included drawing as it stands\n'
            '   * in the final report, so that the report can be printed without a browser\n'
            '   * (bin/render_final_report.py); what the browser remembers does not. */\n'
            '  function saveSelection() {\n'
            '    var data = selection.toJSON(about());\n'
            '    function write() {\n'
            '      var text = JSON.stringify(data, null, 2) + "\\n";\n'
            '      var link = el("a", { href: URL.createObjectURL(new Blob([text], { type: "application/json" })),\n'
            '        download: manifest.case + ".selection.json" });\n'
            '      document.body.appendChild(link); link.click(); document.body.removeChild(link);\n'
            '    }\n'
            '    if (panels && (data.drawings || []).length) { panels.carry(data.drawings, write); } else { write(); }\n',
        ),
        (
            '      takeChosen((selection.choices || {}).chosen);\n'
            '      Object.keys(frames).forEach(function (id) {\n',
            '      takeChosen((selection.choices || {}).chosen);\n'
            '      savedViews = {};\n'
            '      Object.keys(saved).forEach(function (id) { if (!frames[id]) { savedViews[id] = saved[id]; } });\n'
            '      Object.keys(frames).forEach(function (id) {\n',
        ),
        (
            '      });\n'
            '      remember();\n'
            '      Object.keys(figures).forEach(function (id) { figures[id].draw(); });\n'
            '      lostAgain();\n',
            '      });\n'
            '      framesOfSelection();\n'
            '      remember();\n'
            '        lostAgain();\n'
            '      if (panels) { Object.keys(chosenKeys()).forEach(function (id) { panels.chosen(id); }); panels.loaded(); }\n',
        ),
        (
            '  function showTab(id) {\n'
            '    Array.prototype.forEach.call(document.querySelectorAll("[data-tab]"), function (node) {\n'
            '      var on = node.getAttribute("data-tab") === id;\n'
            '      if (node.classList.contains("nav-link")) { node.classList.toggle("active", on); node.setAttribute("aria-current", on ? "page" : "false"); }\n'
            '      else { node.hidden = !on; }\n',
            '  /* The frame of a table: made when its part is first seen, or when a row of\n'
            '   * it is in the selection. */\n'
            '  function frameOf(id) {\n'
            '    if (frames[id]) { return frames[id]; }\n'
            '    var spec = specs[id], root = document.querySelector(\'.rt[data-table="\' + id + \'"]\');\n'
            '    if (!spec || spec.status !== "built" || !root) { return null; }\n'
            '    var shape = spec.form ? spec.form.shape : "";\n'
            '    frames[id] = shape === "events" ? new EventFrame(root, spec)\n'
            '      : shape === "browser" ? new BrowserFrame(root, spec) : new Frame(root, spec);\n'
            '    if (savedViews[id]) { var view = savedViews[id]; delete savedViews[id]; frames[id].take(view); }\n'
            '    return frames[id];\n'
            '  }\n'
            '\n'
            '  function framesOfSelection() {\n'
            '    manifest.tables.forEach(function (t) {\n'
            '      if (t.status === "built" && (selection.count(t.id) || selection.excludedKeys(t.id).length)) { frameOf(t.id); }\n',
        ),
        (
            '    Object.keys(frames).forEach(function (t) { if (specs[t].tab === id) { frames[t].draw(); } });\n'
            '    Object.keys(figures).forEach(function (f) { if (figures[f].fig.tab === id) { figures[f].draw(); } });\n'
            '    Object.keys(drawnCharts).forEach(function (c) { if (drawnCharts[c].chart.tab === id) { drawnCharts[c].draw(); } });\n'
            '    /* A view of pages is given its page when its tab is first opened. */\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(\'.cr-tab[data-tab="\' + id + \'"] .pv[data-view]\'), function (view) {\n',
            '  }\n'
            '\n'
            '  var tabInView = null, partOf = {};     // tab -> the part in view\n'
            '\n'
            '  function partNode(tab, part) { return document.querySelector(\'.cr-tab[data-tab="\' + tab + \'"] > .cr-part[data-part="\' + part + \'"]\'); }\n'
            '\n'
            '  /* The part of a tab that holds a table, a chart or a view. */\n'
            '  function partWith(tab, name) {\n'
            '    var found = null;\n'
            '    manifest.tabs.forEach(function (t) {\n'
            '      if (t.id === tab) { t.parts.forEach(function (p) { if (p.items.some(function (i) { return i[1] === name; })) { found = found || p.id; } }); }\n'
            '    });\n'
            '    return found;\n'
            '  }\n'
            '\n'
            '  /* Shows a part of a tab and draws what stands in it. */\n'
            '  function showPart(tab, part) {\n'
            '    var section = document.querySelector(\'.cr-tab[data-tab="\' + tab + \'"]\'), node = partNode(tab, part);\n'
            '    if (!node) { return; }\n'
            '    partOf[tab] = part;\n'
            '    Array.prototype.forEach.call(section.children, function (child) {\n'
            '      if (child.classList.contains("cr-part")) { child.hidden = child !== node; }\n'
            '      if (child.classList.contains("cr-parts")) {\n'
            '        Array.prototype.forEach.call(child.children, function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-part") === part ? "true" : "false"); });\n'
            '      }\n'
            '    });\n'
            '    Array.prototype.forEach.call(node.querySelectorAll(".rt[data-table]"), function (root) {\n'
            '      var fold = root.parentNode.closest("details.cr-folded");\n'
            '      if (fold && !fold.open) { return; }\n'
            '      var id = root.getAttribute("data-table"), there = frames[id], frame = frameOf(id);\n'
            '      if (there && frame) { if (frame.headRow && !frame.isEvents) { frame.drawHead(); } frame.draw(); }\n'
            '    });\n'
            '    Array.prototype.forEach.call(node.querySelectorAll(".ch[data-chart]"), function (root) {\n'
            '      var id = root.getAttribute("data-chart"), chart = (manifest.charts || []).filter(function (c) { return c.id === id; })[0];\n'
            '      if (drawnCharts[id]) { drawnCharts[id].draw(); }\n'
            '      else if (chart && chart.status === "built") { drawnCharts[id] = new ChartFrame(root, chart); }\n'
            '    });\n'
            '    /* A view of pages is given its page when its part is first opened. */\n'
            '    Array.prototype.forEach.call(node.querySelectorAll(".pv[data-view]"), function (view) {\n',
        ),
        (
            '    });\n'
            '    try { window.history.replaceState(null, "", "#tab=" + id); } catch (e) { /* a page that cannot keep its place */ }\n',
            '    });\n'
            '    if (panels) { panels.shown(node); }\n'
            '  }\n'
            '\n'
            '  function showTab(id, part) {\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".cr-tablink[data-tab], .cr-tab[data-tab]"), function (node) {\n'
            '      var on = node.getAttribute("data-tab") === id;\n'
            '      if (node.classList.contains("cr-tablink")) { node.classList.toggle("active", on); node.setAttribute("aria-current", on ? "page" : "false"); }\n'
            '      else { node.hidden = !on; }\n'
            '    });\n'
            '    tabInView = id;\n'
            '    var tab = manifest.tabs.filter(function (t) { return t.id === id; })[0];\n'
            '    showPart(id, part || partOf[id] || (tab.parts[0] || {}).id);\n'
            '    try { window.history.replaceState(null, "", "#tab=" + id); } catch (e) { /* a page that cannot keep its place */ }\n'
            '  }\n'
            '\n'
            '  /* Brings a table into view: its tab, its part, unfolded where it is folded. */\n'
            '  function showTable(id) {\n'
            '    var spec = specs[id];\n'
            '    showTab(spec.tab, partWith(spec.tab, id));\n'
            '    var fold = document.querySelector(\'details[data-folded="\' + id + \'"]\');\n'
            '    if (fold && !fold.open) { fold.open = true; }\n'
            '    return frameOf(id);\n'
            '  }\n'
            '\n'
            '  /* The number beside the words of a tab: the rows a reader starts on. Where a\n'
            '   * card of the case shows the table, the rows of that card. */\n'
            '  function drawCounts() {\n'
            '    Array.prototype.forEach.call(document.querySelectorAll("[data-count-of]"), function (node) {\n'
            '      var spec = specs[node.getAttribute("data-count-of")], card = null;\n'
            '      if (!spec || spec.status !== "built") { return; }\n'
            '      (manifest.case_cards || []).forEach(function (c) { if (c.table === spec.id) { card = c; } });\n'
            '      startingRows(spec, card ? card.filters : {}, [], function (rows) { node.textContent = rows === null ? "" : thousands(rows.length); });\n'
            '    });\n'
            '  }\n'
            '\n'
            '  /* The rows of the starting view of a table that meet further filters, for\n'
            '   * the row that is chosen where the table follows one; null where its data\n'
            '   * could not be loaded. `names` are the columns the caller reads. */\n'
            '  function startingRows(spec, filters, names, done) {\n'
            '    var state = E.startingState(spec), follows = spec.form && spec.form.follows, all = merged(state.filters, filters);\n'
            '    if (follows && specs[follows.table] && specs[follows.table].status === "built") {\n'
            '      all[follows.column] = { kind: "in", values: [chosenKey(follows.table)].concat(follows.every ? [follows.every] : []) };\n'
            '    }\n'
            '    var want = { filters: all, sort: state.sort, shown: [] };\n'
            '    ensureColumns(spec.id, E.columnsNeeded(want).concat(spec.key, names), function (problem) {\n'
            '      done(problem ? null : E.evaluate(tables[spec.id], want));\n'
            '    });\n',
        ),
        (
            '    /* The values of the tracks of the figures are held like tables. */\n'
            '    (manifest.figures || []).forEach(function (fig) {\n'
            '      fig.tracks.forEach(function (track) {\n'
            '        if (track.status !== "built") { return; }\n'
            '        specs[track.data.id] = { id: track.data.id, files: track.data.files };\n'
            '        tables[track.data.id] = new E.Table({ id: track.data.id, rows: track.data.rows, columns: track.data.columns, key: [] });\n'
            '      });\n',
            '    recall();\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".cr-tablink[data-tab]"), function (link) {\n'
            '      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-tab")); });\n',
        ),
        (
            '    recall();\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".nav-link[data-tab]"), function (link) {\n'
            '      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-tab")); });\n',
            '    Array.prototype.forEach.call(document.querySelectorAll(".cr-parts > button[data-part]"), function (button) {\n'
            '      button.addEventListener("click", function () { showPart(button.closest(".cr-tab").getAttribute("data-tab"), button.getAttribute("data-part")); });\n',
        ),
        (
            '    var wanted = (window.location.hash.match(/tab=([a-z_]+)/) || [])[1];\n'
            '    var first = manifest.tabs.filter(function (t) { return t.id === wanted; })[0] || manifest.tabs.filter(function (t) { return t.first; })[0] || manifest.tabs[0];\n'
            '    showTab(first.id);\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".rt[data-table]"), function (root) {\n'
            '      var spec = specs[root.getAttribute("data-table")];\n'
            '      if (!spec || spec.status !== "built") { return; }\n'
            '      var shape = spec.form ? spec.form.shape : "";\n'
            '      frames[spec.id] = shape === "events" ? new EventFrame(root, spec)\n'
            '        : shape === "browser" ? new BrowserFrame(root, spec) : new Frame(root, spec);\n'
            '    });\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".fig[data-figure]"), function (root) {\n'
            '      var fig = (manifest.figures || []).filter(function (f) { return f.id === root.getAttribute("data-figure"); })[0];\n'
            '      if (fig && fig.status === "built") { figures[fig.id] = new FigureFrame(root, fig); }\n'
            '    });\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".ch[data-chart]"), function (root) {\n'
            '      var chart = (manifest.charts || []).filter(function (c) { return c.id === root.getAttribute("data-chart"); })[0];\n'
            '      if (chart && chart.status === "built") { drawnCharts[chart.id] = new ChartFrame(root, chart); }\n',
            '    Array.prototype.forEach.call(document.querySelectorAll("button[data-how]"), function (button) {\n'
            '      var box = document.getElementById("how-" + button.getAttribute("data-how"));\n'
            '      button.addEventListener("click", function () { box.hidden = !box.hidden; });\n',
        ),
        (
            '    });\n'
            '    /* A table that starts folded away is drawn again when it is unfolded:\n',
            '    });\n'
            '    /* What the panels ask of the page (report_panels.js). */\n'
            '    var page = {\n'
            '      manifest: manifest, E: E, el: el, clear: clear, filled: filled, thousands: thousands, tables: tables, specs: specs, frames: frames, charts: drawnCharts,\n'
            '      selection: function () { return selection; }, remember: remember, finalCells: finalCells, ensureColumns: ensureColumns, loadFile: loadFile, drawn: drawn,\n'
            '      chosenKey: chosenKey, choose: setChoice, showTab: showTab, showPart: showPart, partWith: partWith, startingRows: startingRows, stateNodes: stateNodes,\n'
            '      noteField: noteField, shownAs: shownAs, styleOf: styleOf, isWord: isWord, pageAddress: pageAddress, hasPage: hasPage, labelsOf: labelsOf, frameOf: frameOf,\n'
            '      drawChart: function (holder, chart, done) { return new ChartFrame(holder, chart, done); }\n'
            '    };\n'
            '    if (window.ReportPanels) { panels = window.ReportPanels(page); }\n'
            '    framesOfSelection();\n'
            '    var wanted = (window.location.hash.match(/tab=([a-z_]+)/) || [])[1];\n'
            '    var first = manifest.tabs.filter(function (t) { return t.id === wanted; })[0] || manifest.tabs.filter(function (t) { return t.first; })[0] || manifest.tabs[0];\n'
            '    showTab(first.id);\n'
            '    drawCounts();\n'
            '    /* A table that starts folded away is drawn again when it is unfolded:\n',
        ),
        (
            '        var frame = frames[fold.getAttribute("data-folded")];\n'
            '        if (fold.open && frame) { frame.draw(); }\n',
            '        var id = fold.getAttribute("data-folded"), there = frames[id];\n'
            '        if (fold.open && frameOf(id) && there) { there.draw(); }\n',
        ),
        (
            '    window.REPORT_PAGE = { frames: frames, tables: tables, figures: figures, charts: drawnCharts, selection: function () { return selection; },\n'
            '                           showTab: showTab, chosen: chosenKeys, choose: setChoice };\n',
            '    window.REPORT_PAGE = { frames: frames, tables: tables, charts: drawnCharts, selection: function () { return selection; },\n'
            '                           showTab: showTab, showPart: showPart, showTable: showTable, chosen: chosenKeys, choose: setChoice, panels: panels, frameOf: frameOf };\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            '  <outdir>/index.html         the page: the tab bar and a frame per table\n'
            '  <outdir>/assets/            the stylesheets and the two scripts of the page,\n',
            '  <outdir>/index.html         the page: the row of tabs and a frame per table\n'
            '  <outdir>/assets/            the stylesheets and the scripts of the page,\n',
        ),
        (
            '                              (drawings.py)\n'
            '  <outdir>/data/figure_*/     the values of each track of each figure the\n'
            '                              page draws (assets/report_figures.tsv), by\n'
            '                              column as well\n'
            '  <outdir>/pictures/<table>/  the pictures of the rows of a table that has\n',
            '                              (drawings.py)\n'
            '  <outdir>/pictures/<table>/  the pictures of the rows of a table that has\n',
        ),
        (
            "    row the pipeline's own file names; a figure draws the values of its\n"
            '    source files, every row of them, and works nothing out;\n',
            "    row the pipeline's own file names; a drawing is made in the page from\n"
            '    published values (drawings.py), and works out no finding of its own;\n',
        ),
        (
            'import igv_pages  # noqa: E402\n'
            'import charts  # noqa: E402\n',
            'import igv_pages  # noqa: E402\n'
            'import change_table  # noqa: E402\n'
            'import charts  # noqa: E402\n',
        ),
        (
            'import service_blocks  # noqa: E402\n'
            'import table_view  # noqa: E402\n',
            'import service_blocks  # noqa: E402\n'
            'import tab_parts  # noqa: E402\n'
            'import table_view  # noqa: E402\n',
        ),
        (
            '__version__ = "0.9.0"\n',
            '__version__ = "0.10.0"\n',
        ),
        (
            'NOT_RUN = "not run"\n'
            '# The tab that states the case on one screen (assets/report_overview.tsv).\n'
            'OVERVIEW_TAB = "overview"\n'
            '# The class of a style of report_value_styles.tsv on the page.\n',
            'NOT_RUN = "not run"\n'
            '# The class of a style of report_value_styles.tsv on the page.\n',
        ),
        (
            '                  "blocks", "blocks_field", "blocks_value", "blocks_not_assessed",\n'
            '                  "figure_whole", "figure_measured",\n'
            '                  "figure_predicted", "figure_nothing", "figure_place")\n',
            '                  "blocks", "blocks_field", "blocks_value", "blocks_not_assessed",)\n',
        ),
        (
            '    """The kinds of file a table, a view of pages or a figure of the\n'
            '    manifest reads."""\n'
            '    return item["kinds"] if "kinds" in item else [t["kind"] for t in item["tracks"]]\n',
            '    """The kinds of file a table or a view of pages of the manifest\n'
            '    reads."""\n'
            '    return item["kinds"]\n',
        ),
        (
            '    tables and figures read, said once. Empty where the tab has no table,\n',
            '    tables and views read, said once. Empty where the tab has no table,\n',
        ),
        (
            '    return list(INDEX_OF_COLUMNS), out\n'
            '\n',
            '    return list(INDEX_OF_COLUMNS), out\n'
            '\n'
            '\n'
            'def changes_table(form, inputs, held):\n'
            '    """(names, {name: [cells]}) of the table of the changes of copy number."""\n'
            '    rule = form["changes_of"]\n'
            '    try:\n'
            '        return change_table.make(inputs.get(rule["kind"], []), held.get(rule["table"]))\n'
            '    except change_table.ChangeError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '\n',
        ),
        (
            '    for part in ("row", "excluded"):\n',
            '    for part in ("row", "excluded", "final"):\n',
        ),
        (
            '        entry["made_from"] = form["made_from"]\n'
            '    elif form["index_of"]:\n',
            '        entry["made_from"] = form["made_from"]\n'
            '    elif form["changes_of"]:\n'
            '        # The changes of copy number, from the records of the hypotheses and\n'
            '        # the table of segments of the report.\n'
            '        names, cells = changes_table(form, inputs, {t: h for t, (_e, h) in made.items()})\n'
            '        table = column_store.table_of(names, cells, len(cells[names[0]]))\n'
            '        sources = [{"kind": kind, "file": path.name, "rows": 0, "columns": [],\n'
            '                    "sha256": column_store.sha256_file(path)} for kind, path in files]\n'
            '        origin, added = [], list(names)\n'
            '        entry["changes_of"] = form["changes_of"]["table"]\n'
            '    elif form["index_of"]:\n',
        ),
        (
            '\n'
            'def track_columns(track):\n'
            '    """The columns of its source that a track draws, in the order the page\n'
            '    reads them."""\n'
            '    return [track[role] for role in ("chrom", "start", "end", "value", "low", "high")\n'
            '            if track[role]]\n'
            '\n'
            '\n'
            'def figure_data_id(figure, track):\n'
            '    return f"{report_config.FIGURE_PREFIX}{figure}_{track}"\n'
            '\n'
            '\n'
            'def build_figure(figure, cfg, inputs, out, wording, entries, run_state=None):\n'
            '    """Writes the values of the tracks of one figure and returns its entry\n'
            '    of the manifest. A track draws the rows of one file, all of them, from\n'
            '    the columns report_figures.tsv names; a track whose kind has no file is\n'
            '    "not run" with the reason. `entries` holds the tables of the report:\n'
            '    what a track draws over its values is read from one of them."""\n'
            '    entry = {"id": figure["id"], "tab": figure["tab"], "title": figure["title"],\n'
            '             "order": figure["order"], "about": figure["about"], "tracks": []}\n'
            '    for track in figure["tracks"]:\n'
            '        where = f"figure {figure[\'id\']}, track {track[\'id\']}"\n'
            '        item = {"id": track["id"], "title": track["title"], "about": track["about"],\n'
            '                "kind": track["kind"], "range": track["range"],\n'
            '                "overlay": track["overlay"],\n'
            '                "roles": {role: track[role] for role in\n'
            '                          ("chrom", "start", "end", "value", "low", "high")}}\n'
            '        overlay = track["overlay"]\n'
            '        if overlay:\n'
            '            table = entries[overlay["table"]]\n'
            '            if table["status"] == "built":\n'
            '                absent = [overlay[c] for c in ("value", "chrom", "start", "end", "state")\n'
            '                          if overlay[c] not in table["columns"]]\n'
            '                if absent:\n'
            '                    raise BuildError(f"{where}: table {overlay[\'table\']} has no "\n'
            '                                     f"column {\', \'.join(absent)}")\n'
            '            else:\n'
            '                item["overlay"] = None\n'
            '        given = inputs.get(track["kind"], [])\n'
            '        if not given:\n'
            '            item.update(status="not run",\n'
            '                        reason=why_no_file([track["kind"]], cfg, wording, run_state))\n'
            '            entry["tracks"].append(item)\n'
            '            continue\n'
            '        if len(given) != 1:\n'
            '            raise BuildError(f"{where}: {len(given)} files of kind "\n'
            '                             f"{track[\'kind\']}; a track draws one")\n'
            '        source = column_store.read_source(given[0])\n'
            '        names = track_columns(track)\n'
            '        absent = [n for n in names if n not in source.names]\n'
            '        if absent:\n'
            '            raise BuildError(f"{where}: {given[0].name} has no column "\n'
            '                             f"{\', \'.join(absent)}")\n'
            '        drawn = column_store.ColumnTable(names)\n'
            '        for i, name in enumerate(names):\n'
            '            at = source.names.index(name)\n'
            '            drawn.values[i], drawn.codes[i] = source.values[at], source.codes[at]\n'
            '        drawn.rows = source.rows\n'
            '        data_id = figure_data_id(figure["id"], track["id"])\n'
            '        item.update(\n'
            '            status="built", notes=source.notes,\n'
            '            data={"id": data_id, "rows": drawn.rows, "columns": names,\n'
            '                  "files": column_store.write_columns(drawn, data_id, out / "data")},\n'
            '            source={"kind": track["kind"], "file": given[0].name,\n'
            '                    "rows": source.rows,\n'
            '                    "sha256": column_store.sha256_file(given[0])})\n'
            '        entry["tracks"].append(item)\n'
            '    built = [t for t in entry["tracks"] if t["status"] == "built"]\n'
            '    entry["status"] = "built" if built else "not run"\n'
            '    if not built:\n'
            '        entry["reason"] = why_no_file([t["kind"] for t in entry["tracks"]], cfg,\n'
            '                                      wording, run_state)\n'
            '    # How the states of what is drawn over the tracks are shown: the styles\n'
            '    # of the state column of the table it is read from.\n'
            '    entry["styles"] = {}\n'
            '    for item in entry["tracks"]:\n'
            '        overlay = item["overlay"]\n'
            '        if overlay:\n'
            '            entry["styles"].setdefault(overlay["table"], {})[overlay["state"]] = \\\n'
            '                cfg.styles.get(overlay["table"], {}).get(overlay["state"], {})\n'
            '    return entry\n'
            '\n'
            '\n'
            'def build_page_view(view, cfg, inputs, out, case, wording, run_state=None):\n',
            '\n'
            'def build_page_view(view, cfg, inputs, out, case, wording, run_state=None):\n',
        ),
        (
            '            if (3 if form["index_of"] else 2 if form["made_from"]\n',
            '            if (3 if form["index_of"] else 2 if form["made_from"] or form["changes_of"]\n',
        ),
        (
            '                                       general)\n'
            '    figures = [build_figure(figure, cfg, inputs, out, wording, entries, run_state)\n'
            '               for figure in cfg.figures]\n'
            '    views = [build_page_view(view, cfg, inputs, out, args.case, wording, run_state)\n',
            '                                       general)\n'
            '    views = [build_page_view(view, cfg, inputs, out, args.case, wording, run_state)\n',
        ),
        (
            '        blocks = overview.read(args.assets, cfg)\n'
            '        tab_blocks = overview.read(args.assets, cfg, overview.TAB_FILE)\n',
            '        tab_blocks = overview.read(args.assets, cfg)\n',
        ),
        (
            '    except overview.OverviewError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '    if blocks is not None:\n'
            '        cfg.files["overview"] = args.assets / overview.FILE\n'
            '    if tab_blocks is not None:\n',
            '        parts = tab_parts.read(cfg, tab_blocks)\n'
            '        cards = tab_parts.read_cards(cfg)\n'
            '        tab_parts.check_cards(cards, entries)\n'
            '    except (overview.OverviewError, tab_parts.PartError) as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '    if tab_blocks is not None:\n',
        ),
        (
            '    for rel in ("css/report.css", "js/report_engine.js", "js/report_drawings.js", "js/report_page.js"):\n',
            '    for rel in ("css/report.css", "js/report_engine.js", "js/report_drawings.js", "js/report_panels.js",\n'
            '                "js/report_page.js"):\n',
        ),
        (
            '            digest.update(f"{table[\'id\']}\\t{source[\'file\']}\\t{source[\'sha256\']}\\n".encode())\n'
            '    for figure in figures:\n'
            '        for track in figure["tracks"]:\n'
            '            if track["status"] == "built":\n'
            '                digest.update(f"{figure[\'id\']}\\t{track[\'id\']}\\t"\n'
            '                              f"{track[\'source\'][\'file\']}\\t"\n'
            '                              f"{track[\'source\'][\'sha256\']}\\n".encode())\n'
            '    for view in views:\n',
            '            digest.update(f"{table[\'id\']}\\t{source[\'file\']}\\t{source[\'sha256\']}\\n".encode())\n'
            '    for view in views:\n',
        ),
        (
            '             "absent": why_no_table([x for x in tables + figures + views\n'
            '                                     if x["tab"] == t["id"]], cfg, wording, run_state),\n'
            '             "charts": [c["id"] for c in cfg.charts if c["tab"] == t["id"]],\n'
            '             "tables": [x["id"] for x in tables if x["tab"] == t["id"]],\n'
            '             "figures": [x["id"] for x in figures if x["tab"] == t["id"]],\n'
            '             "page_views": [x["id"] for x in views if x["tab"] == t["id"]]}\n',
            '             "absent": why_no_table([x for x in tables + views\n'
            '                                     if x["tab"] == t["id"]], cfg, wording, run_state),\n'
            '             "count": None if t["count"] == NONE else t["count"],\n'
            '             "parts": [{"id": p["id"], "title": p["title"], "items": [list(i) for i in p["items"]]}\n'
            '                       for p in parts if p["tab"] == t["id"]],\n'
            '             "charts": [c["id"] for c in cfg.charts if c["tab"] == t["id"]],\n'
            '             "tables": [x["id"] for x in tables if x["tab"] == t["id"]],\n'
            '             "page_views": [x["id"] for x in views if x["tab"] == t["id"]]}\n',
        ),
        (
            '        "tables": tables, "figures": figures, "page_views": views,\n'
            '        "drawings": drawn,\n',
            '        "tables": tables, "page_views": views,\n'
            '        "drawings": drawn, "case_cards": cards,\n',
        ),
        (
            '    try:\n'
            '        manifest["overview"] = overview.build(\n'
            '            blocks, cfg, held, entries, stated, report_values(manifest),\n'
            '            words) if blocks is not None else None\n'
            '        manifest["tab_blocks"] = overview.build(\n',
            '    try:\n'
            '        manifest["tab_blocks"] = overview.build(\n',
        ),
        (
            '            words, overview.TAB_FILE) if tab_blocks is not None else None\n',
            '            words) if tab_blocks is not None else None\n',
        ),
        (
            '    # A tab shows its tables, its figures and its views of pages in one\n'
            '    # order (order of report_tables.tsv, of report_figures.tsv, of\n'
            '    # report_page_views.tsv, of report_charts.tsv, and block_order of\n'
            '    # report_tab_blocks.tsv).\n'
            '    items = {t["id"]: sorted(\n'
            '        [dict(x, what=what) for what, listed in (("table", tables), ("figure", figures), ("view", views),\n'
            '                                                 ("block", manifest["tab_blocks"] or []), ("chart", manifest["charts"]))\n'
            '         for x in listed if x["tab"] == t["id"]],\n'
            '        key=lambda x: (x["order"], x["what"])) for t in tabs}\n',
            '    # What stands on a tab, part by part (report_tab_parts.tsv). A block of the\n'
            '    # shape rows is left out while it has no row.\n'
            '    there = {}\n'
            '    for what, listed in (("table", tables), ("view", views),\n'
            '                         ("block", manifest["tab_blocks"] or []), ("chart", manifest["charts"])):\n'
            '        there.update({(what, x["id"]): dict(x, what=what) for x in listed})\n'
            '    laid = []\n'
            '    for tab in tabs:\n'
            '        laid.append(dict(tab, parts=[dict(part, items=[\n'
            '            there.get((what, name)) or {"what": what, "id": name} for what, name in part["items"]])\n'
            '            for part in tab["parts"]]))\n',
        ),
        (
            '        overview=manifest["overview"], overview_tab=OVERVIEW_TAB, styles=LOOKS,\n'
            '        tab_labels={t["id"]: t["label"] for t in tabs},\n'
            '        tabs=[dict(t, tables=items[t["id"]]) for t in tabs])\n',
            '        facts=[b for b in manifest["tab_blocks"] or [] if b["shape"] == "facts"], styles=LOOKS,\n'
            '        tab_labels={t["id"]: t["label"] for t in tabs}, tabs=laid)\n',
        ),
        (
            '            else f"{p[\'id\']} {p[\'status\']}" for p in view["pages"]) + "\\n")\n'
            '    for figure in figures:\n'
            '        sys.stderr.write(f"build_report: figure {figure[\'id\']}: " + "; ".join(\n'
            '            f"{t[\'id\']} {t[\'data\'][\'rows\']} rows" if t["status"] == "built"\n'
            '            else f"{t[\'id\']} {t[\'status\']}" for t in figure["tracks"]) + "\\n")\n'
            '    for table in tables:\n',
            '            else f"{p[\'id\']} {p[\'status\']}" for p in view["pages"]) + "\\n")\n'
            '    for table in tables:\n',
        ),
    ],
    'bin/report_builder/charts.py': [
        (
            '          a value it marks (VALUES): written as in report_overview.tsv, with\n',
            '          a value it marks (VALUES): written as in report_tab_blocks.tsv, with\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            '  drawn figures  every figure of assets/report_figures.tsv is in the report\n'
            '                 and on the page; the values of each of its tracks are the\n'
            '                 cells of the source file, cell for cell and in their order\n',
            '  drawings       what the page draws from (data/drawing/) is made again from the\n'
            '                 sources and is the same, byte for byte\n',
        ),
        (
            'import service_blocks  # noqa: E402\n'
            'import table_view  # noqa: E402\n',
            'import service_blocks  # noqa: E402\n'
            'import tab_parts  # noqa: E402\n'
            'import table_view  # noqa: E402\n',
        ),
        (
            '\n'
            'def check_overview(manifest, cfg, assets, held, words, problems):\n'
            '    """The Overview: worked out again from the tables as the page holds\n'
            '    them it is the same."""\n',
            '\n'
            'def check_changes(tid, form, entry, store, inputs, held, problems):\n'
            '    """The table of the changes of copy number: made again from the records of\n'
            '    the hypotheses and the table of segments of the page it is the same."""\n'
            '    try:\n'
            '        names, cells = build_report.changes_table(form, inputs, held)\n'
            '    except build_report.BuildError as exc:\n'
            '        problems.add(tid, f"it cannot be worked out again: {exc}")\n'
            '        return\n'
            '    if names != entry["columns"] or any(store.get(n) != cells[n] for n in names):\n'
            '        problems.add(tid, "its rows are not the changes the records of the hypotheses and the "\n'
            '                          "table of segments give")\n'
            '\n'
            '\n'
            'def check_overview(manifest, cfg, assets, held, words, problems):\n'
            '    """The blocks of figures, worked out again from the tables as the page holds\n'
            '    them, are the same; so are the parts of the tabs and the cards of the case."""\n',
        ),
        (
            '        want = {}\n'
            '        for name, file in (("overview", overview.FILE), ("tab_blocks", overview.TAB_FILE)):\n'
            '            blocks = overview.read(Path(assets), cfg, file)\n'
            '            want[name] = None if blocks is None else json.loads(json.dumps(overview.build(\n'
            '                blocks, cfg, held, {t["id"]: t for t in manifest.get("tables", [])},\n'
            '                manifest.get("stated") or {}, build_report.report_values(manifest), words, file)))\n',
            '        blocks = overview.read(Path(assets), cfg)\n'
            '        want = None if blocks is None else json.loads(json.dumps(overview.build(\n'
            '            blocks, cfg, held, {t["id"]: t for t in manifest.get("tables", [])},\n'
            '            manifest.get("stated") or {}, build_report.report_values(manifest), words)))\n'
            '        parts = tab_parts.read(cfg, blocks)\n'
            '        cards = tab_parts.read_cards(cfg)\n'
            '        tab_parts.check_cards(cards, {t["id"]: t for t in manifest.get("tables", [])})\n',
        ),
        (
            '    except (overview.OverviewError, KeyError) as exc:\n'
            '        problems.add("overview", f"it cannot be worked out again: {exc}")\n',
            '    except (overview.OverviewError, tab_parts.PartError, KeyError) as exc:\n'
            '        problems.add("blocks of a tab", f"they cannot be worked out again: {exc}")\n',
        ),
        (
            '    if manifest.get("overview") != want["overview"]:\n'
            '        problems.add("overview", "it does not state what the tables of the report hold")\n'
            '    if manifest.get("tab_blocks") != want["tab_blocks"]:\n',
            '    if [[t["id"], [[p["id"], p["title"], p["items"]] for p in t.get("parts", [])]] for t in manifest.get("tabs", [])] \\\n'
            '            != [[t["id"], [[p["id"], p["title"], [list(i) for i in p["items"]]] for p in parts if p["tab"] == t["id"]]]\n'
            '                for t in cfg.tabs]:\n'
            '        problems.add("parts of a tab", "what stands in them is not what the asset table says")\n'
            '    if manifest.get("case_cards") != json.loads(json.dumps(cards)):\n'
            '        problems.add("cards of the case", "they are not those of the asset table")\n'
            '    if manifest.get("tab_blocks") != want:\n',
        ),
        (
            '            strays = sorted(set(store[column]) - keys)\n',
            '            strays = sorted(set(store[column]) - keys - {form["follows"].get("every")})\n',
        ),
        (
            '    return held\n'
            '\n'
            '\n'
            'def check_figures(report, manifest, cfg, inputs, wording, problems):\n'
            '    """Every figure of the asset table is in the report; the values of a\n'
            '    track are the cells of its source. Returns the number of rows held to\n'
            '    their sources."""\n'
            '    entries = {f["id"]: f for f in manifest.get("figures", [])}\n'
            '    if [f["id"] for f in manifest.get("figures", [])] != [f["id"] for f in cfg.figures]:\n'
            '        problems.add("figures", f"the report holds {sorted(entries)}, the asset "\n'
            '                                f"table {[f[\'id\'] for f in cfg.figures]}")\n'
            '    tables = {t["id"]: t for t in manifest.get("tables", [])}\n'
            '    equal = 0\n'
            '    for figure in cfg.figures:\n'
            '        entry = entries.get(figure["id"])\n'
            '        if entry is None:\n'
            '            continue\n'
            '        where = f"figure {figure[\'id\']}"\n'
            '        try:\n'
            '            want = json.loads(json.dumps(build_report.build_figure(\n'
            '                figure, cfg, {}, Path(report), wording, tables)))\n'
            '        except build_report.BuildError as exc:\n'
            '            problems.add(where, f"it cannot be worked out again: {exc}")\n'
            '            continue\n'
            '        tracks = {t["id"]: t for t in entry.get("tracks", [])}\n'
            '        for name in ("tab", "title", "order", "about", "styles"):\n'
            '            if entry.get(name) != want[name]:\n'
            '                problems.add(where, f"{name} is not what the asset tables state")\n'
            '        if list(tracks) != [t["id"] for t in want["tracks"]]:\n'
            '            problems.add(where, "its tracks are not those of the asset table")\n'
            '            continue\n'
            '        drawn = 0\n'
            '        for track, stated in zip(figure["tracks"], want["tracks"]):\n'
            '            item = tracks[track["id"]]\n'
            '            at = f"{where}, track {track[\'id\']}"\n'
            '            for name in ("title", "about", "kind", "range", "overlay", "roles"):\n'
            '                if item.get(name) != stated[name]:\n'
            '                    problems.add(at, f"{name} is not what the asset tables state")\n'
            '            given = inputs.get(track["kind"], [])\n'
            '            if not given:\n'
            '                if item.get("status") != "not run" or not item.get("reason"):\n'
            '                    problems.add(at, "no file of its kind was given, and the "\n'
            '                                     "report does not say \'not run\' with a reason")\n'
            '                continue\n'
            '            if item.get("status") != "built" or len(given) != 1:\n'
            '                problems.add(at, f"{len(given)} file(s) were given and the track "\n'
            '                                 f"is {item.get(\'status\')!r}")\n'
            '                continue\n'
            '            drawn += 1\n'
            '            source = column_store.read_source(given[0])\n'
            '            data = item["data"]\n'
            '            names = build_report.track_columns(track)\n'
            '            if data.get("columns") != names or data.get("rows") != source.rows \\\n'
            '                    or data.get("id") != build_report.figure_data_id(figure["id"], track["id"]):\n'
            '                problems.add(at, "its data are not the columns and rows of "\n'
            '                                 f"{given[0].name}")\n'
            '                continue\n'
            '            try:\n'
            '                store = column_store.read_columns(Path(report) / "data", data["id"],\n'
            '                                                  data["files"], data["rows"])\n'
            '            except (column_store.StoreError, OSError, ValueError, KeyError) as exc:\n'
            '                problems.add(at, f"its data files cannot be read: {exc}")\n'
            '                continue\n'
            '            for name in names:\n'
            '                if name not in source.names or store[name] != source.column(name):\n'
            '                    problems.add(at, f"column {name}: the values of the page are "\n'
            '                                     f"not the cells of {given[0].name}")\n'
            '            if item.get("source", {}).get("sha256") != column_store.sha256_file(given[0]):\n'
            '                problems.add(at, "the checksum of its source is not the file\'s")\n'
            '            equal += source.rows\n'
            '        if (entry.get("status") == "built") != bool(drawn):\n'
            '            problems.add(where, f"{drawn} track(s) can be drawn and the figure is "\n'
            '                                f"{entry.get(\'status\')!r}")\n'
            '    return equal\n'
            '\n',
            '    return held\n'
            '\n',
        ),
        (
            '            check_made(tid, cfg, entry, store, held, words, wording, problems)\n'
            '            files, offset = [], rows\n',
            '            check_made(tid, cfg, entry, store, held, words, wording, problems)\n'
            '            files, offset = [], rows\n'
            '        if form["changes_of"]:\n'
            '            check_changes(tid, form, entry, store, inputs, held, problems)\n'
            '            files, offset = [], rows\n',
        ),
        (
            '    tabs = re.findall(r\'<a class="nav-link" href="#tab=([a-z_]+)"\', text)\n',
            '    tabs = re.findall(r\'<a class="cr-tablink" href="#tab=([a-z_]+)"\', text)\n',
        ),
        (
            '    held = manifest.get("tables", []) + manifest.get("figures", []) \\\n'
            '        + manifest.get("page_views", [])\n',
            '    held = manifest.get("tables", []) + manifest.get("page_views", [])\n',
        ),
        (
            '                f\'<section class="cr-tab" data-tab="{tab.get("id")}"\', 1)[-1].split("</h2>", 1)[-1][:400]:\n',
            '                f\'<section class="cr-tab" data-tab="{tab.get("id")}"\', 1)[-1].split("</h2>", 1)[-1][:900]:\n',
        ),
        (
            '                                       f"in the report is not at the top of the tab")\n'
            '    for figure in manifest.get("figures", []):\n'
            '        frame = f\'<div class="fig" data-figure="{figure["id"]}">\'\n'
            '        if (frame in text) != (figure.get("status") == "built"):\n'
            '            problems.add("index.html", f"figure {figure[\'id\']} is {figure.get(\'status\')} "\n'
            '                                       f"and its frame is {\'there\' if frame in text else \'not there\'}")\n'
            '        if figure.get("status") != "built" and (figure.get("reason") or "") not in text:\n'
            '            problems.add("index.html", f"figure {figure[\'id\']}: the reason it was "\n'
            '                                       f"not drawn is not on the page")\n'
            '    for view in manifest.get("page_views", []):\n',
            '                                       f"in the report is not at the top of the tab")\n'
            '    for view in manifest.get("page_views", []):\n',
        ),
        (
            '        problems.add("manifest", "the words every table has are not the asset table\'s")\n'
            '    manifest["track_rows_equal"] = check_figures(report, manifest, cfg, inputs,\n'
            '                                                 wording, problems)\n'
            '    manifest["drawing_counts"] = check_drawings(report, manifest, cfg, inputs, held, rule_files, problems)\n',
            '        problems.add("manifest", "the words every table has are not the asset table\'s")\n'
            '    manifest["drawing_counts"] = check_drawings(report, manifest, cfg, inputs, held, rule_files, problems)\n',
        ),
        (
            '          f"{sum(t[\'rows\'] for t in built)} rows equal their sources; "\n'
            '          f"{sum(1 for f in manifest.get(\'figures\', []) for t in f[\'tracks\'] if t[\'status\'] == \'built\')} "\n'
            '          f"track(s) drawn, {manifest[\'track_rows_equal\']} rows equal their sources; "\n'
            '          + "".join(f"{manifest[\'drawing_counts\'][n]} {n} drawn as their sources give them; "\n',
            '          f"{sum(t[\'rows\'] for t in built)} rows equal their sources; "\n'
            '          + "".join(f"{manifest[\'drawing_counts\'][n]} {n} drawn as their sources give them; "\n',
        ),
    ],
    'bin/report_builder/drawings.py': [
        (
            'SITES, BINS, KARYOTYPES = "cn_track_on_target", "gene_bins", "cn_hypothesis_karyotype"\n'
            'MATE = re.compile(r"^run_mate_\\d+$")\n',
            'SITES, BINS, KARYOTYPES = "cn_track_on_target", "gene_bins", "cn_hypothesis_karyotype"\n'
            'TWO_READ = "cn_track_two_read"\n'
            'MATE = re.compile(r"^run_mate_\\d+$")\n',
        ),
        (
            'EVENTS, RECORDS, DUPLICATIONS = "rearrangement_events", "junctions", "duplication_rows"\n'
            '# The part of the duplication table that lies on GRCh38; the others lie on T2T.\n'
            'ON_HG38 = "tandem_duplications"\n'
            '\n',
            'EVENTS, RECORDS, DUPLICATIONS = "rearrangement_events", "junctions", "duplication_rows"\n'
            '\n',
        ),
        (
            '            elif name != "orientation_columns":\n',
            '            elif name == "arm_columns":\n'
            '                value = [dict(zip(("column", "heading"), (c.partition("=")[0].strip(), c.partition("=")[2].strip())))\n'
            '                         for c in value.split("|")]\n'
            '                if any(not c["column"] or not c["heading"] for c in value):\n'
            '                    raise DrawingError(f"{RULES_FILE}, {name}: COLUMN=HEADING joined by |")\n'
            '            elif name not in ("orientation_columns", "hg38_part"):\n',
        ),
        (
            '    absent = [n for n in WHOLE_RULES + NUMBER_RULES + ("element_classes", "orientation_columns") if n not in out]\n',
            '    absent = [n for n in WHOLE_RULES + NUMBER_RULES + ("element_classes", "orientation_columns", "arm_columns", "hg38_part")\n'
            '              if n not in out]\n',
        ),
        (
            '        out[name] = ([p for p, _ in sites], [v for _, v in sites])\n'
            '    return out\n',
            '        out[name] = ([p for p, _ in sites], [v for _, v in sites])\n'
            '    return out\n'
            '\n'
            '\n'
            'def two_read_of(inputs) -> dict:\n'
            '    """{chrom: [[start, end, rate, low, high], ...]} of the off-target rate."""\n'
            '    table = one_file(inputs, TWO_READ)\n'
            '    if table is None:\n'
            '        return {}\n'
            '    cells = [table.column(n) for n in ("chrom", "start", "end", "rate", "interval_low", "interval_high")]\n'
            '    out = {}\n'
            '    for r in range(table.rows):\n'
            '        rate = table_view.to_number(cells[3][r])\n'
            '        if rate is not None:\n'
            '            out.setdefault(cells[0][r], []).append(\n'
            '                [int(cells[1][r]), int(cells[2][r]), rate] + [table_view.to_number(c[r]) for c in cells[4:]])\n'
            '    return out\n',
        ),
        (
            '            reference = "hg38" if cells["kind"][row] == ON_HG38 else "t2t"\n',
            '            reference = "hg38" if cells["kind"][row] == rules["hg38_part"] else "t2t"\n',
        ),
        (
            '    sites, bins = sites_of(inputs), bins_of(inputs)\n',
            '    sites, bins, two_read = sites_of(inputs), bins_of(inputs), two_read_of(inputs)\n',
        ),
        (
            '        if places or chrom in bins:\n',
            '        if places or chrom in bins or chrom in two_read:\n',
        ),
        (
            '                "sites": {"pos": steps(places), "share": shares}, "bins": bins.get(chrom, {})})\n',
            '                "sites": {"pos": steps(places), "share": shares}, "bins": bins.get(chrom, {}),\n'
            '                "two_read": two_read.get(chrom, [])})\n',
        ),
    ],
    'bin/report_builder/final_report.py': [
        (
            'import urllib.parse\n'
            'from pathlib import Path\n',
            'import urllib.parse\n'
            'import xml.etree.ElementTree as ElementTree\n'
            'from pathlib import Path\n',
        ),
        (
            '        cards = spec["form"]["choice"].get("cards") or []\n'
            '        pictures = spec.get("pictures")\n'
            '        cells_of = column_store.read_columns(\n',
            '        cards = spec["form"]["choice"].get("cards") or []\n'
            '        cells_of = column_store.read_columns(\n',
        ),
        (
            '            list(dict.fromkeys([column] + cards + lines + ([pictures["column"]] if pictures else []))))\n',
            '            list(dict.fromkeys([column] + cards + lines)))\n',
        ),
        (
            '                      for n in cards],\n'
            '            "picture": f"{pictures[\'folder\']}/{pictures[\'files\'][cells_of[pictures[\'column\']][row]]}"\n'
            '                       if pictures and pictures["files"].get(cells_of[pictures["column"]][row]) else None,\n'
            '            "lines": [{"name": n, "label": labels.get(n, n), "text": cells_of[n][row]}\n',
            '                      for n in cards],\n'
            '            "lines": [{"name": n, "label": labels.get(n, n), "text": cells_of[n][row]}\n',
        ),
        (
            '        sort = [s for s in sort if s["column"] in spec["files"]]\n'
            '        # A table whose rows have pictures: the picture of an included row\n'
            '        # belongs to the report, by its path in the folder of the report.\n'
            '        pictures = spec.get("pictures")\n'
            '        names = list(dict.fromkeys(spec["key"] + spec["final_columns"]\n',
            '        sort = [s for s in sort if s["column"] in spec["files"]]\n'
            '        names = list(dict.fromkeys(spec["key"] + spec["final_columns"]\n',
        ),
        (
            '                                   + ([follows["column"]] if follows else [])\n'
            '                                   + ([pictures["column"]] if pictures else [])))\n',
            '                                   + ([follows["column"]] if follows else [])))\n',
        ),
        (
            '                if belongs != chosen[follows["table"]]:\n',
            '                if belongs not in (chosen[follows["table"]], follows.get("every")):\n',
        ),
        (
            '            file = pictures["files"].get(cells_of[pictures["column"]][row]) \\\n'
            '                if pictures else None\n'
            '            rows.append((row, key, cells,\n'
            '                         f"{pictures[\'folder\']}/{file}" if file else None))\n',
            '            rows.append((row, key, cells))\n',
        ),
        (
            '                    and cells_of[follows["column"]][row] != chosen[follows["table"]]:\n',
            '                    and cells_of[follows["column"]][row] not in (chosen[follows["table"]], follows.get("every")):\n',
        ),
        (
            '            "rows": [dict({"key": key, "cells": cells},\n'
            '                          **({"picture": picture} if pictures else {}),\n'
            '                          **({"tier": str(tier_of[key])} if key in tier_of else {}),\n',
            '            "rows": [dict({"key": key, "cells": cells},\n'
            '                          **({"tier": str(tier_of[key])} if key in tier_of else {}),\n',
        ),
        (
            '                     for _row, key, cells, picture in rows]}\n',
            '                     for _row, key, cells in rows]}\n',
        ),
        (
            '\n'
            'def thousands(text) -> str:\n',
            '\n'
            '# What a drawing of a saved selection may be made of: marks and words, nothing\n'
            '# that loads, links or runs.\n'
            'SHAPES = {"svg", "g", "path", "rect", "line", "circle", "ellipse", "polyline", "polygon", "text", "tspan", "title"}\n'
            'ATTRIBUTES = re.compile(\n'
            '    r"^(class|role|aria-label|d|x|y|x1|x2|y1|y2|dx|dy|r|rx|ry|cx|cy|width|height|points|viewBox|fill|fill-opacity|stroke|"\n'
            '    r"stroke-[a-z]+|opacity|transform|font-[a-z]+|text-anchor|dominant-baseline|paint-order|preserveAspectRatio|data-[a-z0-9-]+)$")\n'
            '\n'
            '\n'
            'def safe_drawing(text, where) -> str:\n'
            '    """The svg elements of a drawing, written anew from what they are made of.\n'
            '    An element or an attribute that a drawing of the report does not have is\n'
            '    refused: the file of a selection comes from outside."""\n'
            '    if "<!" in text or "<?" in text:\n'
            '        raise FinalError(f"{where}: this is no drawing of a report")\n'
            '    try:\n'
            '        tree = ElementTree.fromstring(f"<drawing>{text}</drawing>")\n'
            '    except ElementTree.ParseError as exc:\n'
            '        raise FinalError(f"{where}: the drawing cannot be read ({exc})") from exc\n'
            '    if any(child.tag != "svg" for child in tree) or not len(tree):\n'
            '        raise FinalError(f"{where}: this is no drawing of a report")\n'
            '    for node in tree.iter():\n'
            '        if node is tree:\n'
            '            continue\n'
            '        wrong = [a for a, v in node.attrib.items() if not ATTRIBUTES.match(a) or "url(" in v.lower() or "script:" in v.lower()]\n'
            '        if node.tag not in SHAPES or wrong:\n'
            '            raise FinalError(f"{where}: the drawing holds {node.tag if node.tag not in SHAPES else wrong[0]!r}, "\n'
            '                             f"which no drawing of a report has")\n'
            '    return "".join(ElementTree.tostring(child, encoding="unicode", short_empty_elements=False) for child in tree)\n'
            '\n'
            '\n'
            'def drawings_of(manifest: dict, model: dict, selection: dict) -> dict:\n'
            '    """The drawings of a saved selection where the page of the report prints them:\n'
            '    {choice: {table: [drawing]}, row: {(table, key): [drawing]}, rest: [drawing],\n'
            '    lacking: [id], count}. Under the chosen row, under the first of its findings\n'
            '    that is in the report, or in a section of their own in the order of the tabs."""\n'
            '    order = [t["id"] for t in manifest["tabs"]]\n'
            '    out = {"choice": {}, "row": {}, "rest": [], "lacking": [], "count": 0}\n'
            '    there = {(s["table"], r["key"]) for s in model["sections"] for r in s["rows"]}\n'
            '    chosen = {c["table"] for c in model["choices"]}\n'
            '    for d in selection.get("drawings") or []:\n'
            '        name = str(d.get("id") or "")\n'
            '        if not d.get("svg"):\n'
            '            out["lacking"].append(name)\n'
            '            continue\n'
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
            'def thousands(text) -> str:\n',
        ),
        (
            '    cells = [c for c in form["cells"][part] if c["kind"] not in ("open", "include")]\n',
            '    printed = "final" if part == "row" and form["cells"].get("final") else part\n'
            '    cells = [c for c in form["cells"][printed] if c["kind"] not in ("open", "include")]\n',
        ),
    ],
    'bin/report_builder/overview.py': [
        (
            'The tab that states the case on one screen, from assets/report_overview.tsv.\n',
            'The blocks of figures of the report, from assets/report_tab_blocks.tsv: what\n'
            'stands in which part of a tab is report_tab_parts.tsv.\n',
        ),
        (
            'Every figure on it is read from a table of the report, by the rules written\n',
            'Every figure in them is read from a table of the report, by the rules written\n',
        ),
        (
            'the tables do not say, so the tab states nothing its other tabs do not show.\n',
            'the tables do not say, so a block states nothing its table does not show.\n',
        ),
        (
            '            lines   one line per item, the label before the value\n'
            '            rows    the rows of a table, as a small table; the block has one\n',
            '            lines   one line per item, the label before the value\n'
            '            line    the items side by side on one line, each with its label\n'
            '            facts   values without labels, beside the name of the case\n'
            '            rows    the rows of a table, as a small table; the block has one\n',
        ),
        (
            'The blocks of any other tab (assets/report_tab_blocks.tsv) have the same\n'
            'columns and rules; block_order is their place among the tables of the tab, and\n'
            'a block of the shape rows is left out of the page while no row meets it.\n',
            'A block of the shape rows is left out of the page while no row meets it.\n',
        ),
        (
            'NOT_STATED = "not stated"\n'
            'FILE = "report_overview.tsv"\n'
            'TAB_FILE = "report_tab_blocks.tsv"\n',
            'NOT_STATED = "not stated"\n'
            'TAB_FILE = "report_tab_blocks.tsv"\n',
        ),
        (
            'SHAPES = ("cards", "lines", "rows", "tabs")\n',
            'SHAPES = ("cards", "lines", "line", "facts", "rows", "tabs")\n',
        ),
        (
            'def read(assets, cfg, file=FILE):\n',
            'def read(assets, cfg, file=TAB_FILE):\n',
        ),
        (
            '                raise OverviewError(f"{where}: it links to {row[\'tab\']}, and {table[\'id\']} is on {table[\'tab\']}")\n'
            '        if file == TAB_FILE and any(i["tab"] != row["tab"] for i in block["items"]):\n'
            '            raise OverviewError(f"{where}: a block stands on one tab")\n'
            '        if row["shape"] in ("rows", "tabs") and block["items"]:\n',
            '                raise OverviewError(f"{where}: it links to {row[\'tab\']}, and {table[\'id\']} is on {table[\'tab\']}")\n'
            '        if row["shape"] in ("rows", "tabs") and block["items"]:\n',
        ),
        (
            'def build(blocks, cfg, held, entries, stated, about, words, file=FILE) -> list:\n',
            'def build(blocks, cfg, held, entries, stated, about, words, file=TAB_FILE) -> list:\n',
        ),
        (
            '        if file == TAB_FILE:\n'
            '            entry.update(tab=block["items"][0]["tab"], order=block["order"])\n',
            '        entry["order"] = block["order"]\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '\n'
            'and, where the report draws a figure in its page:\n'
            '\n'
            '  assets/report_figures.tsv        the tracks of each figure\n'
            '\n'
            'and, where a tab shows the pages another tool wrote, whole:\n',
            '\n'
            'and, where a tab shows the pages another tool wrote, whole:\n',
        ),
        (
            '  assets/report_charts.tsv         the charts of each tab (charts.py)\n'
            '\n',
            '  assets/report_charts.tsv         the charts of each tab (charts.py)\n'
            '  assets/report_tab_parts.tsv      what stands in which part of a tab\n'
            '                                   (tab_parts.py)\n'
            '  assets/report_case_cards.tsv     the cards of the tab of the case\n'
            '\n',
        ),
        (
            '                is one of its key columns\n',
            '                is one of its key columns, or the key names it. TABLE by\n'
            '                COLUMN or WORD: the rows whose cell is WORD belong to every\n'
            '                row that can be chosen\n'
            '  changes_of    KIND|TABLE: the rows are the changes of copy number, from the\n'
            '                karyotype records of that kind and the segments of that table\n'
            '                (change_table.py)\n',
        ),
        (
            '              "form_texts", "value_styles")\n'
            'FIGURE_COLUMNS = ["figure", "tab", "order", "title", "about", "track",\n'
            '                  "track_order", "track_title", "kind", "chrom", "start", "end",\n'
            '                  "value", "low", "high", "range", "overlay", "track_about"]\n'
            'PAGE_VIEW_COLUMNS = ["view", "tab", "order", "title", "about", "page", "page_order",\n',
            '              "form_texts", "value_styles")\n'
            'PAGE_VIEW_COLUMNS = ["view", "tab", "order", "title", "about", "page", "page_order",\n',
        ),
        (
            'PAGE_FOLDER = re.compile(r"^[A-Za-z0-9_{}-][A-Za-z0-9_.{}-]*(/[A-Za-z0-9_{}-][A-Za-z0-9_.{}-]*)*$")\n'
            'RANGES = ("fixed", "symmetric", "from_zero")\n'
            'OVERLAY = re.compile(r"^([a-z][a-z0-9_]*)\\.([A-Za-z_][A-Za-z0-9_]*)( mirror)? at "\n'
            '                     r"([A-Za-z_][A-Za-z0-9_]*),([A-Za-z_][A-Za-z0-9_]*),"\n'
            '                     r"([A-Za-z_][A-Za-z0-9_]*) by ([A-Za-z_][A-Za-z0-9_]*)$")\n'
            'CHOICE_START = re.compile(r"^([a-z][a-z0-9_]*)\\.([A-Za-z_][A-Za-z0-9_]*) else "\n',
            'PAGE_FOLDER = re.compile(r"^[A-Za-z0-9_{}-][A-Za-z0-9_.{}-]*(/[A-Za-z0-9_{}-][A-Za-z0-9_.{}-]*)*$")\n'
            'CHOICE_START = re.compile(r"^([a-z][a-z0-9_]*)\\.([A-Za-z_][A-Za-z0-9_]*) else "\n',
        ),
        (
            'BY = re.compile(r"^([a-z][a-z0-9_]*) by ([A-Za-z_][A-Za-z0-9_]*)$")\n'
            'LINK_RULES = ("choice", "choice_start", "choice_lines", "choice_cards", "follows",\n'
            '              "pictures", "blocks", "copy_state", "copy_state_files", "index_of",\n',
            'BY = re.compile(r"^([a-z][a-z0-9_]*) by ([A-Za-z_][A-Za-z0-9_]*)$")\n'
            'BY_OR = re.compile(r"^([a-z][a-z0-9_]*) by ([A-Za-z_][A-Za-z0-9_]*)(?: or (.+))?$")\n'
            'PLACES = ("line", "more")\n'
            'LINK_RULES = ("choice", "choice_start", "choice_lines", "choice_cards", "follows",\n'
            '              "pictures", "blocks", "copy_state", "copy_state_files", "index_of", "changes_of",\n',
        ),
        (
            'COLUMN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")\n'
            'FIGURE_PREFIX = "figure_"\n'
            'FORM_COLUMNS = ["table", "rule", "value", "about"]\n',
            'COLUMN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")\n'
            'FORM_COLUMNS = ["table", "rule", "value", "about"]\n',
        ),
        (
            'CELL_PARTS = ("row", "record", "excluded")\n',
            'CELL_PARTS = ("row", "record", "excluded", "final")\n',
        ),
        (
            '                              "empty": r["empty"]})\n',
            '                              "empty": r["empty"], "count": (r.get("count") or NONE).strip()})\n',
        ),
        (
            '            if not NAME.match(r["table"]) or r["table"].startswith(FIGURE_PREFIX):\n'
            '                raise ConfigError(f"{where}: not a table name (a name that begins "\n'
            '                                  f"with {FIGURE_PREFIX} is kept for the data of "\n'
            '                                  f"the figures)")\n',
            '            if not NAME.match(r["table"]):\n'
            '                raise ConfigError(f"{where}: not a table name")\n',
        ),
        (
            '        self.read_forms(ids)\n'
            '        self.figures = []\n'
            '        self.read_figures(names, ids)\n'
            '        self.page_views = []\n'
            '        self.read_page_views(names, ids + [f["id"] for f in self.figures])\n',
            '        self.read_forms(ids)\n'
            '        self.page_views = []\n'
            '        self.read_page_views(names, ids)\n',
        ),
        (
            '            order = whole(r["order"], f"{where}, order")\n'
            '            if r["kind"] == "show":\n',
            '            order = whole(r["order"], f"{where}, order")\n'
            '            place = (r.get("place") or PLACES[0]).strip()\n'
            '            if place not in PLACES:\n'
            '                raise ConfigError(f"{where}: place is one of {\', \'.join(PLACES)}")\n'
            '            if r["kind"] == "show":\n',
        ),
        (
            '                    "name": r["control"], "kind": "show", "order": order,\n',
            '                    "name": r["control"], "kind": "show", "order": order, "place": place,\n',
        ),
        (
            '                                    "order": order, "label": r["label"],\n',
            '                                    "order": order, "place": place, "label": r["label"],\n',
        ),
        (
            '            of[r["control"]] = {"name": r["control"], "kind": r["kind"],\n'
            '                                "order": order, "label": r["label"],\n'
            '                                "column": r["column"], "values": values,\n',
            '            of[r["control"]] = {"name": r["control"], "kind": r["kind"],\n'
            '                                "order": order, "place": place, "label": r["label"],\n'
            '                                "column": r["column"], "values": values,\n',
        ),
        (
            '                "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n',
            '                "blocks": None, "index_of": None, "changes_of": None, "file_links": None, "report_columns": None,\n',
        ),
        (
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "file_links": None, "report_columns": None,\n'
            '            "findings": False, "excluded_columns": None,\n',
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "changes_of": None, "file_links": None, "report_columns": None,\n'
            '            "findings": False, "excluded_columns": None,\n',
        ),
        (
            '            found = BY.match(of["follows"].strip())\n',
            '            found = BY_OR.match(of["follows"].strip())\n',
        ),
        (
            '            source, column = found.groups()\n',
            '            source, column, every = found.groups()\n',
        ),
        (
            '            if column not in by_id[table]["key"]:\n',
            '            if column not in by_id[table]["key"] and "changes_of" not in of:\n',
        ),
        (
            '            form["follows"] = {"table": source, "column": column}\n'
            '        if "pictures" in of:\n',
            '            form["follows"] = {"table": source, "column": column}\n'
            '            if every:\n'
            '                form["follows"]["every"] = every.strip()\n'
            '        if "pictures" in of:\n',
        ),
        (
            '            form["blocks"] = {"kind": kind}\n'
            '        if "index_of" in of:\n',
            '            form["blocks"] = {"kind": kind}\n'
            '        if "changes_of" in of:\n'
            '            kind, _bar, source = of["changes_of"].partition("|")\n'
            '            if made or kind not in self.inputs or source not in by_id or source == table \\\n'
            '                    or by_id[table]["kinds"] != [kind] + by_id[source]["kinds"]:\n'
            '                raise ConfigError(f"{where}: changes_of is KIND|TABLE, and the kinds of the table are "\n'
            '                                  f"that kind and those of {source}")\n'
            '            form["changes_of"] = {"kind": kind, "table": source}\n'
            '        if "index_of" in of:\n',
        ),
        (
            '\n'
            '    def read_figures(self, tabs, ids):\n'
            '        """self.figures: the figures drawn in the page, each with its tracks,\n'
            '        from report_figures.tsv where the folder holds it."""\n'
            '        path = self.assets / "report_figures.tsv"\n'
            '        if not path.is_file():\n'
            '            return\n'
            '        self.files["figures"] = path\n'
            '        figures = {}\n'
            '        for r in read_asset(path, FIGURE_COLUMNS):\n'
            '            where = f"report_figures.tsv, {r[\'figure\']}.{r[\'track\']}"\n'
            '            if not NAME.match(r["figure"]) or not NAME.match(r["track"]):\n'
            '                raise ConfigError(f"{where}: not a name")\n'
            '            if r["figure"] in ids:\n'
            '                raise ConfigError(f"{where}: a table has that name")\n'
            '            if r["tab"] not in tabs:\n'
            '                raise ConfigError(f"{where}: no tab {r[\'tab\']}")\n'
            '            if r["kind"] not in self.inputs:\n'
            '                raise ConfigError(f"{where}: no kind {r[\'kind\']} in "\n'
            '                                  f"report_inputs.tsv")\n'
            '            figure = figures.setdefault(r["figure"], {\n'
            '                "id": r["figure"], "tab": r["tab"], "title": r["title"],\n'
            '                "order": whole(r["order"], f"{where}, order"),\n'
            '                "about": r["about"], "tracks": []})\n'
            '            if (figure["tab"], figure["title"], figure["about"]) != \\\n'
            '                    (r["tab"], r["title"], r["about"]) or \\\n'
            '                    figure["order"] != whole(r["order"], f"{where}, order"):\n'
            '                raise ConfigError(f"{where}: the rows of one figure differ in "\n'
            '                                  f"tab, order, title or about")\n'
            '            if any(t["id"] == r["track"] for t in figure["tracks"]):\n'
            '                raise ConfigError(f"{where}: listed twice")\n'
            '            words = r["range"].split()\n'
            '            try:\n'
            '                numbers = [float(w) for w in words[1:]]\n'
            '            except ValueError:\n'
            '                numbers = []\n'
            '            if not words or words[0] not in RANGES or len(numbers) != 2 \\\n'
            '                    or numbers[0] >= numbers[1]:\n'
            '                raise ConfigError(f"{where}: range is one of {\', \'.join(RANGES)} "\n'
            '                                  f"and two rising numbers, not {r[\'range\']!r}")\n'
            '            overlay = None\n'
            '            if r["overlay"].strip() != NONE:\n'
            '                found = OVERLAY.match(r["overlay"].strip())\n'
            '                if not found or found.group(1) not in ids:\n'
            '                    raise ConfigError(f"{where}: overlay is TABLE.COLUMN [mirror] "\n'
            '                                      f"at CHROM,START,END by STATE, of a table of "\n'
            '                                      f"the report, or none")\n'
            '                overlay = {"table": found.group(1), "value": found.group(2),\n'
            '                           "mirror": bool(found.group(3)),\n'
            '                           "chrom": found.group(4), "start": found.group(5),\n'
            '                           "end": found.group(6), "state": found.group(7)}\n'
            '\n'
            '            def column(name):\n'
            '                return None if r[name].strip() == NONE else r[name].strip()\n'
            '\n'
            '            if (column("low") is None) != (column("high") is None):\n'
            '                raise ConfigError(f"{where}: low and high are given together")\n'
            '            figure["tracks"].append({\n'
            '                "id": r["track"], "order": whole(r["track_order"], f"{where}, track_order"),\n'
            '                "title": r["track_title"], "kind": r["kind"],\n'
            '                "chrom": r["chrom"].strip(), "start": r["start"].strip(),\n'
            '                "end": column("end"), "value": r["value"].strip(),\n'
            '                "low": column("low"), "high": column("high"),\n'
            '                "range": {"kind": words[0], "low": numbers[0], "high": numbers[1]},\n'
            '                "overlay": overlay, "about": r["track_about"]})\n'
            '        for figure in figures.values():\n'
            '            figure["tracks"].sort(key=lambda t: t["order"])\n'
            '        self.figures = sorted(figures.values(),\n'
            '                              key=lambda f: (tabs.index(f["tab"]), f["order"]))\n'
            '\n'
            '    def read_page_views(self, tabs, taken):\n',
            '\n'
            '    def read_page_views(self, tabs, taken):\n',
        ),
        (
            '            if r["view"] in taken:\n'
            '                raise ConfigError(f"{where}: a table or a figure has that name")\n'
            '            if r["tab"] not in tabs:\n',
            '            if r["view"] in taken:\n'
            '                raise ConfigError(f"{where}: a table has that name")\n'
            '            if r["tab"] not in tabs:\n',
        ),
    ],
    'bin/report_builder/templates/final_report.html.j2': [
        (
            '{%- endif %}\n'
            '{%- endmacro %}\n',
            '{%- endif %}\n'
            '{%- endmacro %}\n'
            "{#- An included drawing: vector graphics, its title, what it was drawn under, and the reader's caption. -#}\n"
            '{%- macro drawing(d) %}\n'
            '<figure class="drawing" data-drawing-of="{{ d.id }}">{{ d.svg | safe }}<figcaption><strong>{{ d.title }}</strong>{% for text in d.said %}. {{ text }}{% endfor %}{% if d.caption %}. <span class="caption">{{ d.caption }}</span>{% endif %}</figcaption></figure>\n'
            '{%- endmacro %}\n'
            '{%- macro drawings_under(table, row, width) %}\n'
            '{%- for d in drawings.row.get((table, row.key), []) %}\n'
            '    <tr class="drawing-row"><td colspan="{{ width }}">{{ drawing(d) }}</td></tr>\n'
            '{%- endfor %}\n'
            '{%- endmacro %}\n',
        ),
        (
            '  figure.picture { margin: 0.6rem 0 1rem; break-inside: avoid; }\n'
            '  figure.picture img { display: block; max-width: 100%; height: auto; border: 1px solid #dee2e6; }\n'
            '  figure.picture figcaption { font-size: 0.8rem; color: #495057; margin-top: 0.2rem; }\n',
            '  figure.drawing { margin: 0.5rem 0 0.7rem; break-inside: avoid; }\n'
            '  figure.drawing svg { display: block; width: 100%; height: auto; -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n'
            '  figure.drawing[data-drawing-of="circle"] svg { width: 62%; }\n'
            '  figure.drawing figcaption { font-size: 8.5pt; color: #495057; margin-top: 0.2rem; }\n'
            '  figure.drawing .caption { color: #212529; }\n',
        ),
        (
            '<p class="about">Panel {{ panel }} &middot; report build {{ build }} &middot; {{ included }} row{{ "" if included == 1 else "s" }} included</p>\n',
            '<p class="about">Panel {{ panel }} &middot; report build {{ build }} &middot; {{ included }} row{{ "" if included == 1 else "s" }} included{% if drawings.count %} &middot; {{ drawings.count }} drawing{{ "" if drawings.count == 1 else "s" }}{% endif %}</p>\n',
        ),
        (
            '{%- if choice.data %}\n'
            '<figure class="picture chosen"><img src="{{ choice.data }}" alt="{{ choice.picture_said }}"><figcaption>{{ choice.picture_said }}</figcaption></figure>\n'
            '{%- endif %}\n',
            '{%- for d in drawings.choice.get(choice.table, []) %}\n'
            '{{- drawing(d) }}\n'
            '{%- endfor %}\n',
        ),
        (
            '{{- note(row, piece.headings | length) }}\n'
            '{%- endfor %}\n',
            '{{- note(row, piece.headings | length) }}\n'
            '{%- if piece.part == "row" %}{{ drawings_under(section.table, row, piece.headings | length) }}{% endif %}\n'
            '{%- endfor %}\n',
        ),
        (
            '{{- note(row, section.columns | length) }}\n'
            '{%- endfor %}\n',
            '{{- note(row, section.columns | length) }}\n'
            '{{- drawings_under(section.table, row, section.columns | length) }}\n'
            '{%- endfor %}\n',
        ),
        (
            '{%- endif %}\n'
            '{%- for row in section.rows if (section.table, row.key) in pictures %}\n'
            '{%- set picture = pictures[(section.table, row.key)] %}\n'
            '<figure class="picture" data-table="{{ section.table }}" data-key="{{ row.key }}">\n'
            '  <img src="{{ picture.data }}" alt="{{ picture.said }}">\n'
            '  <figcaption>{{ picture.said }}</figcaption>\n'
            '</figure>\n'
            '{%- endfor %}\n'
            '{%- if section.table in left_out %}\n',
            '{%- endif %}\n'
            '{%- if section.table in left_out %}\n',
        ),
        (
            '{%- endfor %}\n'
            '{%- if filters %}\n',
            '{%- endfor %}\n'
            '{%- if drawings.rest %}\n'
            '<div class="part" data-part="drawings"><div class="heading" role="heading" aria-level="2">{{ labels.drawings }}</div>\n'
            '{%- for d in drawings.rest %}\n'
            '{{- drawing(d) }}\n'
            '{%- endfor %}\n'
            '</div>\n'
            '{%- endif %}\n'
            '{%- if filters %}\n',
        ),
    ],
    'bin/report_builder/templates/index.html.j2': [
        (
            '   A table with a form (assets/report_forms.tsv) gets what the form states,\n'
            "   in the order of the myeloma report's Rearrangements tab: for a table\n"
            '   shown as events the header line, the cards and the three folded keys\n'
            '   above its frame; for a table that starts folded the line it is folded\n'
            '   under. Every word of these comes from the asset tables.\n',
            '   The tabs stand in one row under the head; a tab has parts\n'
            '   (assets/report_tab_parts.tsv), one in view at a time, with a switch where\n'
            '   there are several. A part holds tables, charts, views of pages, blocks of\n'
            '   figures and panels. A panel is a place report_panels.js draws into: the\n'
            '   genome, a chromosome, a gene, the circle, an event, the cards of the case.\n',
        ),
        (
            '   A figure (assets/report_figures.tsv) stands among the tables of its tab\n'
            '   at the place its order gives it: a frame that report_page.js draws the\n'
            '   tracks into, from the data files of the figure.\n',
            '   A table is one line of controls and its rows. What it is, how it is read,\n'
            '   where it is from and the values in force stand behind one link, "How to read\n'
            '   this", which report_page.js puts on that line. Every word comes from the asset\n'
            '   tables.\n',
        ),
        (
            '   A view of pages (assets/report_page_views.tsv) stands there the same\n'
            '   way: the pages another tool wrote for the sample, copied into the report\n'
            '   as they were written and shown whole in a frame, one at a time. The\n'
            '   frame is given its page when its tab is first opened.\n',
            '   A view of pages (assets/report_page_views.tsv) shows the pages another tool\n'
            '   wrote for the sample, copied into the report as they were written, whole in a\n'
            '   frame, one at a time. The frame is given its page when it is first seen.\n',
        ),
        (
            '   The Overview (assets/report_overview.tsv) stands at the head of its tab:\n'
            '   blocks of figures, each a link to the tab that holds it. What follows the\n'
            '   reader (the row chosen in a table, the rows included) carries the name of\n'
            '   that table, and report_page.js writes it anew when it changes.\n'
            '\n'
            '   A block of figures (assets/report_tab_blocks.tsv) and a chart\n'
            '   (assets/report_charts.tsv) stand among the tables of their tab. #}\n'
            '{#- A value of the Overview: a link to the tab that holds it; of a block on its own tab: no link. -#}\n',
            '   A block of figures (assets/report_tab_blocks.tsv) states cells of tables, each\n'
            '   a link to the tab that holds it. What follows the reader (the row chosen in a\n'
            '   table, the rows included) carries the name of that table, and report_page.js\n'
            '   writes it anew when it changes. #}\n'
            '{#- A value of a block: a link to the tab that holds it; on that tab itself: no link. -#}\n',
        ),
        (
            '{#- One block: of the Overview, or of another tab. -#}\n'
            '{%- macro block_of(block, linked=true) %}\n'
            '        <section class="ov-block" data-block="{{ block.id }}" style="grid-column: span {{ block.width }}">\n'
            '          <h3>{{ block.title }}</h3>\n'
            '{%- if block.shape == "cards" %}\n',
            '{#- One block of figures. `at` is the tab it stands on. -#}\n'
            '{%- macro block_of(block, at) %}\n'
            '        <section class="ov-block" data-block="{{ block.id }}" style="grid-column: span {{ block.width }}">\n'
            '{%- if block.shape != "line" %}\n'
            '          <h3>{{ block.title }}</h3>\n'
            '{%- endif %}\n'
            '{%- if block.shape == "line" %}\n'
            '          <div class="ov-line">\n'
            '{%- for item in block["items"] %}\n'
            '            <span data-item="{{ item.id }}" title="{{ item.about }}"><span class="ov-label">{{ item.label }}</span> {{ stated(item, item.value, "value", true, item.tab != at) }}</span>\n'
            '{%- endfor %}\n'
            '          </div>\n'
            '{%- elif block.shape == "cards" %}\n',
        ),
        (
            '              {{ stated(item, item.value, "value", true, linked) }}\n',
            '              {{ stated(item, item.value, "value", true, item.tab != at) }}\n',
        ),
        (
            '              <div class="ov-under">{{ stated(item, item.under, "under", true, linked) }}</div>\n',
            '              <div class="ov-under">{{ stated(item, item.under, "under", true, item.tab != at) }}</div>\n',
        ),
        (
            '            <dd data-item="{{ item.id }}">{{ stated(item, item.value, "value", false, linked) }}{% if item.under %} <span class="ov-under">{{ stated(item, item.under, "under", false, linked) }}</span>{% endif %}</dd>\n',
            '            <dd data-item="{{ item.id }}">{{ stated(item, item.value, "value", false, item.tab != at) }}{% if item.under %} <span class="ov-under">{{ stated(item, item.under, "under", false, item.tab != at) }}</span>{% endif %}</dd>\n',
        ),
        (
            '              <tr>{% for cell in row %}<td>{% if loop.first and linked %}<a href="#tab={{ item.tab }}" data-goto="{{ item.tab }}" title="{{ item.about }}">{{ cell }}</a>{% else %}{{ cell }}{% endif %}</td>{% endfor %}</tr>\n',
            '              <tr>{% for cell in row %}<td>{% if loop.first and item.tab != at %}<a href="#tab={{ item.tab }}" data-goto="{{ item.tab }}" title="{{ item.about }}">{{ cell }}</a>{% else %}{{ cell }}{% endif %}</td>{% endfor %}</tr>\n',
        ),
        (
            '<body>\n'
            '<header class="cr-header">\n'
            '  <div class="cr-title">\n',
            '<body>\n'
            '{%- macro how(table) %}\n'
            '        <div class="cr-how" id="how-{{ table.id }}" hidden>\n'
            '          <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if table.how_to_read %}\n'
            '          <p class="cr-about">{{ table.how_to_read }}</p>\n'
            '{%- endif %}\n'
            '{%- set form = table.get("form") %}\n'
            '{%- if form and form.shape == "events" %}\n'
            '          <p class="cr-formline">{{ form.header }}</p>\n'
            '{%- endif %}\n'
            '{%- if form and form.cards %}\n'
            '          <div class="cr-cards">\n'
            '{%- for card in form.cards %}\n'
            '            <div class="cr-card"><div class="cr-card-label">{{ card.label }}</div><div class="cr-card-value">{{ card.value }}</div></div>\n'
            '{%- endfor %}\n'
            '          </div>\n'
            '{%- endif %}\n'
            '{%- if form and form.shape == "events" %}\n'
            '          <details class="cr-key" data-key="read">\n'
            '            <summary>{{ form.titles.read }}</summary>\n'
            '            <div class="cr-key-body">\n'
            '{%- for head, text in form.read %}\n'
            '              <p><strong>{{ head }}.</strong> {{ text }}</p>\n'
            '{%- endfor %}\n'
            '            </div>\n'
            '          </details>\n'
            '          <details class="cr-key" data-key="columns">\n'
            '            <summary>{{ form.titles.columns }}</summary>\n'
            '            <table class="table table-sm table-borderless cr-key-body">\n'
            '              <tbody>\n'
            '{%- for head, text in form.column_key %}\n'
            '                <tr><td class="text-nowrap"><code>{{ head }}</code></td><td>{{ text }}</td></tr>\n'
            '{%- endfor %}\n'
            '              </tbody>\n'
            '            </table>\n'
            '          </details>\n'
            '          <details class="cr-key" data-key="detail">\n'
            '            <summary>{{ form.titles.detail }}</summary>\n'
            '            <table class="table table-sm table-borderless cr-key-body">\n'
            '              <tbody>\n'
            '{%- for label, column, meaning in form.detail_key %}\n'
            '                <tr><td class="text-nowrap">{{ label }}</td><td class="text-nowrap"><code>{{ column }}</code></td><td>{{ meaning }}</td></tr>\n'
            '{%- endfor %}\n'
            '              </tbody>\n'
            '            </table>\n'
            '          </details>\n'
            '{%- endif %}\n'
            '{%- if table.status == "built" %}\n'
            '          <div class="cr-inforce" data-inforce="{{ table.id }}"></div>\n'
            '          <div class="cr-source">\n'
            '{%- if table.get("made_from") %}\n'
            '            <p>Made from the table &ldquo;{{ titles[table.made_from] }}&rdquo;: {{ table.rows }} rows, {{ table.columns | length }} columns, from {{ table.sources | sum(attribute="rows") }} rows of {{ table.sources | length }} file{{ "" if table.sources | length == 1 else "s" }}</p>\n'
            '{%- elif table.get("changes_of") %}\n'
            '            <p>Made from the karyotype record of every hypothesis and the table &ldquo;{{ titles[table.changes_of] }}&rdquo;: {{ table.rows }} rows, {{ table.columns | length }} columns</p>\n'
            '{%- elif table.get("index_of") %}\n'
            '            <p>Made from the pages of {{ table.index_of | length }} table{{ "" if table.index_of | length == 1 else "s" }} of this report: {{ table.rows }} pages</p>\n'
            '{%- else %}\n'
            '            <p>Source: {{ table.sources | length }} file{{ "" if table.sources | length == 1 else "s" }}, {{ table.rows }} rows, {{ table.columns | length }} columns</p>\n'
            '{%- endif %}\n'
            '            <ul>\n'
            '{%- for source in table.sources %}\n'
            '              <li><code>{{ source.file }}</code> ({{ source.kind }}){% if source.rows %}: {{ source.rows }} rows{% endif %}</li>\n'
            '{%- endfor %}\n'
            '            </ul>\n'
            '{%- if table.notes %}\n'
            '            <p>Notes of the source:</p>\n'
            '            <ul class="cr-notes">\n'
            '{%- for note in table.notes %}\n'
            '              <li>{{ note }}</li>\n'
            '{%- endfor %}\n'
            '            </ul>\n'
            '{%- endif %}\n'
            '          </div>\n'
            '{%- endif %}\n'
            '        </div>\n'
            '{%- endmacro %}\n'
            '<header class="cr-header">\n'
            '  <div class="cr-top">\n',
        ),
        (
            '    <span class="cr-meta">panel {{ panel }} &middot; report build {{ build }}</span>\n',
            '    <span class="cr-meta">panel {{ panel }}{% for block in facts %}{% for item in block["items"] %}, {{ item.value.text }}{% endfor %}{% endfor %}<span class="cr-build">, report build {{ build }}</span></span>\n'
            '    <div class="cr-actions">\n'
            '      <label class="cr-button cr-file" title="Reads the ticks, the drawings and the texts from a file saved earlier">Load\n'
            '        <input type="file" id="selection-load" accept=".json,application/json">\n'
            '      </label>\n'
            '      <button type="button" class="cr-button" id="selection-save" title="Writes the ticks, the drawings and the texts to a file">Save</button>\n'
            '      <button type="button" class="cr-button cr-primary" id="final-open">Final report: 0 findings, 0 drawings</button>\n'
            '    </div>\n',
        ),
        (
            '  <div class="cr-actions">\n'
            '    <button type="button" class="btn btn-sm btn-primary" id="final-open">Final report (0 included)</button>\n'
            '    <button type="button" class="btn btn-sm btn-outline-light" id="selection-save" title="Writes the included rows to a file">Save selection</button>\n'
            '    <label class="btn btn-sm btn-outline-light cr-file" title="Reads the included rows from a file saved earlier">Load selection\n'
            '      <input type="file" id="selection-load" accept=".json,application/json">\n'
            '    </label>\n'
            '  </div>\n',
            '  <nav class="cr-tabs" aria-label="Tabs of the report">\n'
            '{%- for tab in tabs %}\n'
            '    <a class="cr-tablink" href="#tab={{ tab.id }}" data-tab="{{ tab.id }}">{{ tab.label }}{% if tab.count %} <span class="cr-n" data-count-of="{{ tab.count }}"></span>{% endif %}</a>\n'
            '{%- endfor %}\n'
            '  </nav>\n',
        ),
        (
            '</div>\n'
            '<div class="cr-layout">\n'
            '  <nav class="cr-sidebar" aria-label="Tabs of the report">\n'
            '    <ul class="nav nav-pills flex-column">\n'
            '{%- for tab in tabs %}\n'
            '      <li class="nav-item"><a class="nav-link" href="#tab={{ tab.id }}" data-tab="{{ tab.id }}">{{ tab.label }}</a></li>\n',
            '</div>\n'
            '<main class="cr-main">\n'
            '{%- for tab in tabs %}\n'
            '  <section class="cr-tab" data-tab="{{ tab.id }}" hidden>\n'
            '    <h2 class="cr-hidden">{{ tab.label }}</h2>\n'
            '{%- if tab.parts | length > 1 %}\n'
            '    <div class="cr-parts" role="group" aria-label="Parts of this tab">\n'
            '{%- for part in tab.parts %}\n'
            '      <button type="button" data-part="{{ part.id }}" aria-pressed="{{ "true" if loop.first else "false" }}">{{ part.title }}</button>\n',
        ),
        (
            '    </ul>\n'
            '    <p class="cr-proposes">{{ final_statement }}</p>\n'
            '  </nav>\n'
            '  <main class="cr-main">\n'
            '{%- for tab in tabs %}\n'
            '    <section class="cr-tab" data-tab="{{ tab.id }}" hidden>\n'
            '      <h2>{{ tab.label }}</h2>\n'
            '{%- if tab.id == overview_tab and overview %}\n'
            '      <div class="ov" id="overview">\n'
            '{%- for block in overview %}\n'
            '{{ block_of(block) }}\n'
            '{%- endfor %}\n'
            '      </div>\n'
            '{%- elif not tab.tables %}\n'
            '      <p class="cr-empty">{{ tab.empty }}</p>\n',
            '    </div>\n',
        ),
        (
            '      <p class="cr-empty cr-tab-absent">{{ nothing_of_tab }}: {{ tab.absent }}</p>\n',
            '    <p class="cr-empty cr-tab-absent">{{ nothing_of_tab }}: {{ tab.absent }}</p>\n'
            '{%- elif not tab.parts or not tab.parts | map(attribute="items") | map("length") | sum %}\n'
            '    <p class="cr-empty">{{ tab.empty }}</p>\n',
        ),
        (
            '{%- for table in tab.tables %}\n'
            '{%- if table.what == "block" %}\n'
            '{%- if table.shape != "rows" or table["items"][0].rows %}\n'
            '      <div class="ov cr-tabblock{{ " cr-raised" if table.shape == "rows" else "" }}" id="block-{{ table.id }}">{{ block_of(table, false) }}\n',
            '{%- for part in tab.parts %}\n'
            '    <div class="cr-part" data-part="{{ part.id }}"{% if not loop.first %} hidden{% endif %}>\n'
            '{%- for item in part["items"] %}\n'
            '{%- if item.what == "panel" %}\n'
            '      <section class="cr-panel" data-panel="{{ item.id }}"></section>\n'
            '{%- elif item.what == "block" %}\n'
            '{%- if item.shape != "rows" or item["items"][0].rows %}\n'
            '      <div class="ov cr-tabblock{{ " cr-raised" if item.shape == "rows" else "" }}{{ " cr-oneline" if item.shape == "line" else "" }}" id="block-{{ item.id }}">{{ block_of(item, tab.id) }}\n',
        ),
        (
            '{%- elif table.what == "chart" %}\n'
            '      <section class="cr-table cr-chart" id="chart-{{ table.id }}">\n'
            '        <h3>{{ table.title }}</h3>\n'
            '        <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if table.status == "built" %}\n'
            '        <div class="ch" data-chart="{{ table.id }}"><p class="cr-empty">Loading the chart.</p></div>\n',
            '{%- elif item.what == "chart" %}\n'
            '      <section class="cr-card-box cr-chart" id="chart-{{ item.id }}">\n'
            '        <div class="cr-line"><h3>{{ item.title }}</h3><span class="cr-switch" data-drawing="chart:{{ item.id }}"></span></div>\n'
            '        <p class="cr-about">{{ item.about }}</p>\n'
            '{%- if item.status == "built" %}\n'
            '        <div class="ch" data-chart="{{ item.id }}"><p class="cr-empty">Loading the chart.</p></div>\n',
        ),
        (
            '        <p class="cr-empty" data-status="{{ table.status }}">{{ table.status }}: the table {{ titles[table.data] }} is not in this report</p>\n',
            '        <p class="cr-empty" data-status="{{ item.status }}">{{ item.status }}: the table {{ titles[item.data] }} is not in this report</p>\n',
        ),
        (
            '{%- elif table.what == "view" %}\n'
            '      <section class="cr-table cr-pageview" id="view-{{ table.id }}">\n'
            '        <h3>{{ table.title }}</h3>\n'
            '        <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if table.status == "built" %}\n'
            '{%- set shown = table.pages | selectattr("status", "equalto", "built") | list %}\n'
            '        <details class="cr-source">\n'
            '          <summary>Source: {{ shown | length }} of {{ table.pages | length }} page{{ "" if table.pages | length == 1 else "s" }}, each as its tool wrote it</summary>\n'
            '          <ul>\n'
            '{%- for page in table.pages %}\n'
            '{%- if page.status == "built" %}\n'
            '            <li>{{ page.label }}: <code>{{ page.source.file }}</code> ({{ page.kind }}), {{ page.source.bytes }} bytes, sha256 <code>{{ page.source.sha256 }}</code>. {{ page.about }}</li>\n'
            '{%- else %}\n'
            '            <li>{{ page.label }}: {{ page.status }}: {{ page.reason }}. {{ page.about }}</li>\n'
            '{%- endif %}\n'
            '{%- endfor %}\n'
            '          </ul>\n'
            '        </details>\n'
            '{%- for page in table.pages %}\n',
            '{%- elif item.what == "view" %}\n'
            '      <section class="cr-table cr-pageview" id="view-{{ item.id }}">\n'
            '{%- if item.status == "built" %}\n'
            '{%- set shown = item.pages | selectattr("status", "equalto", "built") | list %}\n'
            '{%- for page in item.pages %}\n',
        ),
        (
            '        <div class="pv" data-view="{{ table.id }}">\n'
            '          <div class="pv-bar">\n',
            '        <div class="pv" data-view="{{ item.id }}">\n'
            '          <div class="cr-line pv-bar">\n',
        ),
        (
            '            <button type="button" class="btn btn-sm btn-outline-secondary pv-pick" data-page="{{ page.file }}" title="{{ page.about }}">{{ page.label }}</button>\n',
            '            <button type="button" class="cr-button pv-pick" data-page="{{ page.file }}" title="{{ page.about }}">{{ page.label }}</button>\n',
        ),
        (
            '            <a class="pv-open" target="_blank" rel="noopener" href="{{ shown[0].file }}">Open this page in a window of its own</a>\n',
            '            <span class="cr-right"><a class="pv-open" target="_blank" rel="noopener" href="{{ shown[0].file }}">Open this page in a window of its own</a>\n'
            '            <button type="button" class="cr-link" data-how="{{ item.id }}">How to read this</button></span>\n',
        ),
        (
            '          <iframe class="pv-frame" title="{{ table.title }}" data-src="{{ shown[0].file }}"></iframe>\n',
            '          <div class="cr-how" id="how-{{ item.id }}" hidden>\n'
            '            <p class="cr-about">{{ item.title }}. {{ item.about }}</p>\n'
            '            <p>Source: {{ shown | length }} of {{ item.pages | length }} page{{ "" if item.pages | length == 1 else "s" }}, each as its tool wrote it</p>\n'
            '            <ul>\n'
            '{%- for page in item.pages %}\n'
            '{%- if page.status == "built" %}\n'
            '              <li>{{ page.label }}: <code>{{ page.source.file }}</code> ({{ page.kind }}), {{ page.source.bytes }} bytes, sha256 <code>{{ page.source.sha256 }}</code>. {{ page.about }}</li>\n'
            '{%- else %}\n'
            '              <li>{{ page.label }}: {{ page.status }}: {{ page.reason }}. {{ page.about }}</li>\n'
            '{%- endif %}\n'
            '{%- endfor %}\n'
            '            </ul>\n'
            '          </div>\n'
            '          <iframe class="pv-frame" title="{{ item.title }}" data-src="{{ shown[0].file }}"></iframe>\n',
        ),
        (
            '        <p class="cr-empty" data-status="{{ table.status }}">{{ table.status }}: {{ table.reason }}</p>\n'
            '{%- endif %}\n'
            '      </section>\n'
            '{%- elif table.what == "figure" %}\n'
            '      <section class="cr-table cr-figure" id="figure-{{ table.id }}">\n'
            '        <h3>{{ table.title }}</h3>\n'
            '        <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if table.status == "built" %}\n'
            '        <details class="cr-source">\n'
            '          <summary>Source: {{ table.tracks | selectattr("status", "equalto", "built") | list | length }} of {{ table.tracks | length }} track{{ "" if table.tracks | length == 1 else "s" }} drawn</summary>\n'
            '          <ul>\n'
            '{%- for track in table.tracks %}\n'
            '{%- if track.status == "built" %}\n'
            '            <li>{{ track.title }}: <code>{{ track.source.file }}</code> ({{ track.kind }}), {{ track.source.rows }} rows. {{ track.about }}</li>\n'
            '{%- else %}\n'
            '            <li>{{ track.title }}: {{ track.status }}: {{ track.reason }}</li>\n'
            '{%- endif %}\n'
            '{%- endfor %}\n'
            '          </ul>\n'
            '        </details>\n'
            '        <div class="fig" data-figure="{{ table.id }}"><p class="cr-empty">Loading the figure.</p></div>\n'
            '{%- else %}\n'
            '        <p class="cr-empty" data-status="{{ table.status }}">{{ table.status }}: {{ table.reason }}</p>\n',
            '        <h3>{{ item.title }}</h3>\n'
            '        <p class="cr-empty" data-status="{{ item.status }}">{{ item.status }}: {{ item.reason }}</p>\n',
        ),
        (
            '{%- set form = table.get("form") %}\n'
            '{%- set events = form and form.shape == "events" %}\n'
            '      <section class="cr-table{{ " cr-events" if events else "" }}" id="table-{{ table.id }}">\n',
            '{%- set form = item.get("form") %}\n'
            '      <section class="cr-table{{ " cr-events" if form and form.shape == "events" else "" }}" id="table-{{ item.id }}">\n',
        ),
        (
            '        <details class="cr-folded" data-folded="{{ table.id }}">\n',
            '        <details class="cr-folded" data-folded="{{ item.id }}">\n',
        ),
        (
            '        <h3>{{ table.title }}</h3>\n'
            '{%- if events %}\n'
            '        <p class="cr-formline">{{ form.header }}</p>\n',
            '        <h3{% if loop.first or (part["items"][0].what in ("panel", "block") and loop.index == 2) %} class="cr-hidden"{% endif %}>{{ item.title }}</h3>\n'
            '{%- for absent in item.get("absent") or [] %}\n'
            '        <p class="cr-empty cr-absent" data-kind="{{ absent.kind }}">{{ not_in_table }}: {{ absent.reason }}</p>\n'
            '{%- endfor %}\n'
            '{%- if item.status == "built" %}\n'
            '        <div class="rt" data-table="{{ item.id }}"><p class="cr-empty">Loading the table.</p></div>\n'
            '{%- else %}\n'
            '        <p class="cr-empty" data-status="{{ item.status }}">{{ item.status }}: {{ item.reason }}</p>\n',
        ),
        (
            '{%- if form and form.cards %}\n'
            '        <div class="cr-cards">\n'
            '{%- for card in form.cards %}\n'
            '          <div class="cr-card"><div class="cr-card-label">{{ card.label }}</div><div class="cr-card-value">{{ card.value }}</div></div>\n'
            '{%- endfor %}\n'
            '        </div>\n'
            '{%- endif %}\n'
            '        <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if table.how_to_read %}\n'
            '        <details class="cr-key cr-how" data-key="how">\n'
            '          <summary>{{ how_titles[0] if loop.first else how_titles[1] }}</summary>\n'
            '          <p class="cr-key-body">{{ table.how_to_read }}</p>\n'
            '        </details>\n'
            '{%- endif %}\n'
            '{%- if events %}\n'
            '        <details class="cr-key" data-key="read">\n'
            '          <summary>{{ form.titles.read }}</summary>\n'
            '          <div class="cr-key-body">\n'
            '{%- for head, text in form.read %}\n'
            '            <p><strong>{{ head }}.</strong> {{ text }}</p>\n'
            '{%- endfor %}\n'
            '          </div>\n'
            '        </details>\n'
            '        <details class="cr-key" data-key="columns">\n'
            '          <summary>{{ form.titles.columns }}</summary>\n'
            '          <table class="table table-sm table-borderless cr-key-body">\n'
            '            <tbody>\n'
            '{%- for head, text in form.column_key %}\n'
            '              <tr><td class="text-nowrap"><code>{{ head }}</code></td><td>{{ text }}</td></tr>\n'
            '{%- endfor %}\n'
            '            </tbody>\n'
            '          </table>\n'
            '        </details>\n'
            '        <details class="cr-key" data-key="detail">\n'
            '          <summary>{{ form.titles.detail }}</summary>\n'
            '          <table class="table table-sm table-borderless cr-key-body">\n'
            '            <tbody>\n'
            '{%- for label, column, meaning in form.detail_key %}\n'
            '              <tr><td class="text-nowrap">{{ label }}</td><td class="text-nowrap"><code>{{ column }}</code></td><td>{{ meaning }}</td></tr>\n'
            '{%- endfor %}\n'
            '            </tbody>\n'
            '          </table>\n'
            '        </details>\n'
            '{%- endif %}\n'
            '{%- if table.status == "built" %}\n'
            '        <details class="cr-source">\n'
            '{%- if table.get("made_from") %}\n'
            '          <summary>Made from the table &ldquo;{{ titles[table.made_from] }}&rdquo;: {{ table.rows }} rows, {{ table.columns | length }} columns, from {{ table.sources | sum(attribute="rows") }} rows of {{ table.sources | length }} file{{ "" if table.sources | length == 1 else "s" }}</summary>\n'
            '{%- elif table.get("index_of") %}\n'
            '          <summary>Made from the pages of {{ table.index_of | length }} table{{ "" if table.index_of | length == 1 else "s" }} of this report: {{ table.rows }} pages</summary>\n'
            '{%- else %}\n'
            '          <summary>Source: {{ table.sources | length }} file{{ "" if table.sources | length == 1 else "s" }}, {{ table.rows }} rows, {{ table.columns | length }} columns</summary>\n'
            '{%- endif %}\n'
            '          <ul>\n'
            '{%- for source in table.sources %}\n'
            '            <li><code>{{ source.file }}</code> ({{ source.kind }}): {{ source.rows }} rows</li>\n'
            '{%- endfor %}\n'
            '          </ul>\n'
            '{%- if table.notes %}\n'
            '          <p>Notes of the source:</p>\n'
            '          <ul class="cr-notes">\n'
            '{%- for note in table.notes %}\n'
            '            <li>{{ note }}</li>\n'
            '{%- endfor %}\n'
            '          </ul>\n'
            '{%- endif %}\n'
            '        </details>\n'
            '{%- for part in table.absent %}\n'
            '        <p class="cr-empty cr-absent" data-kind="{{ part.kind }}">{{ not_in_table }}: {{ part.reason }}</p>\n'
            '{%- endfor %}\n'
            '        <div class="rt" data-table="{{ table.id }}"><p class="cr-empty">Loading the table.</p></div>\n'
            '{%- else %}\n'
            '        <p class="cr-empty" data-status="{{ table.status }}">{{ table.status }}: {{ table.reason }}</p>\n'
            '{%- endif %}\n',
            '{{ how(item) }}\n',
        ),
        (
            '{%- endfor %}\n'
            '    </section>\n'
            '{%- endfor %}\n'
            '  </main>\n'
            '</div>\n',
            '{%- endfor %}\n'
            '    </div>\n'
            '{%- endfor %}\n'
            '  </section>\n'
            '{%- endfor %}\n'
            '  <p class="cr-proposes">{{ final_statement }}</p>\n'
            '</main>\n',
        ),
        (
            '    <button type="button" class="btn btn-sm btn-primary" id="final-print">Print</button>\n'
            '    <button type="button" class="btn btn-sm btn-outline-secondary" id="final-close">Back to the report</button>\n',
            '    <button type="button" class="cr-button cr-primary" id="final-print">Print</button>\n'
            '    <button type="button" class="cr-button" id="final-close">Back to the report</button>\n',
        ),
        (
            '<script src="assets/js/report_engine.js"></script>\n'
            '<script src="assets/js/report_page.js"></script>\n',
            '<script src="assets/js/report_engine.js"></script>\n'
            '<script src="assets/js/report_drawings.js"></script>\n'
            '<script src="assets/js/report_panels.js"></script>\n'
            '<script src="assets/js/report_page.js"></script>\n',
        ),
    ],
    'bin/report_inputs.py': [
        (
            'def _rows(path, columns):\n'
            '    """The rows of a table with comment lines, as (line number, dict)."""\n',
            'def _rows(path, columns, may=()):\n'
            '    """The rows of a table with comment lines, as (line number, dict). The\n'
            '    columns named in `may` may stand after the others."""\n',
        ),
        (
            '                if tuple(cells) != tuple(columns):\n',
            '                if tuple(cells) not in (tuple(columns), tuple(columns) + tuple(may)):\n',
        ),
        (
            '    for number, row in _rows(path, TAB_COLUMNS):\n',
            '    for number, row in _rows(path, TAB_COLUMNS, may=("count",)):\n',
        ),
    ],
    'tests/test_constructed_case.py': [
        (
            '            r"(\\d+ track\\(s\\) drawn, \\d+ rows equal their sources; )?\\d+ linked page\\(s\\); "\n',
            '            r"([1-9]\\d* (events|sites|bins) drawn as their sources give them; ){3}\\d+ linked page\\(s\\); "\n',
        ),
    ],
    'tests/test_methylation_addon.py': [
        (
            'check("25 a row per classifier shows the call, its level, its score, the quality gate and the status line",\n'
            '      shown[:1] == ["addon"]\n'
            '      and [c for c in shown if c in ("class_call", "call_level", "call_score", "tool_quality_check",\n'
            '                                     "tool_message", "tool_options")]\n'
            '      == ["class_call", "call_level", "call_score", "tool_quality_check", "tool_message", "tool_options"],\n'
            '      shown)\n',
            'check("25 a row per classifier shows its name, the class, the score and the quality gate, and nothing more",\n'
            '      shown == ["addon", "class_call", "call_score", "tool_quality_check"], shown)\n'
            'behind = [c["column"] for c in cfg.columns["methylation_classifiers"] if not c["shown"]]\n'
            'check("25 the level, the message and the status line stand behind Columns and in the final report",\n'
            '      {"status", "call_level", "tool_message", "tool_options"} <= set(behind)\n'
            '      and {"status", "call_level", "tool_message", "tool_options"} <= set(cfg.final_columns("methylation_classifiers")), behind)\n',
        ),
    ],
    'tests/test_report_browser.py': [
        (
            'A table kept as a grid (folded away below)\n',
            'A table kept as a grid\n',
        ),
        (
            "  const out = { count: root.querySelector('.ev-count').textContent,\n"
            "                inforce: root.querySelector('.ev-inforce').textContent,\n",
            "  const out = { count: root.querySelector('.ev-count').title, short: root.querySelector('.ev-count').textContent,\n"
            '                inforce: document.querySelector(\'[data-inforce="\' + root.dataset.table + \'"] .ev-inforce\').textContent,\n',
        ),
        (
            "  root.querySelectorAll('.ev-filters [data-control]').forEach(node => {\n",
            "  root.querySelectorAll('.cr-controls [data-control]').forEach(node => {\n",
        ),
        (
            "           fields: box.querySelectorAll('dl.rt-cells')[0].querySelectorAll('dt').length };\n",
            "           fields: box.querySelectorAll('dl.rt-cells')[0].querySelectorAll('dt').length,\n"
            '           drawn: !!box.closest(\'.cr-panel\').querySelector(\'svg[data-drawing="event"]\') };\n',
        ),
        (
            '            return page.inner_text(sel(table, ".rt-counter"))\n',
            '            return page.get_attribute(sel(table, ".rt-counter"), "title")\n'
            '\n'
            '        def view(table):\n'
            '            """Brings a table into view, wherever it stands on its tab."""\n'
            '            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", table)\n'
            '            page.wait_for_selector(sel(table, "tbody tr"), state="attached")\n'
            '            page.wait_for_timeout(150)\n'
            '\n'
            '        def menu(table, act):\n'
            '            page.click(sel(table, ".cr-menu > summary"))\n'
            '            page.click(sel(table, f\'[data-act="{act}"]\'))\n'
            '\n'
            '        def how(table):\n'
            '            if page.evaluate("(id) => document.getElementById(\'how-\' + id).hidden", table):\n'
            '                page.click(sel(table, \'[data-act="how"]\'))\n'
            '\n'
            '        def in_force(table, rest):\n'
            '            return f\'[data-inforce="{table}"] {rest}\'\n'
            '\n'
            '        def panel(table, rest=""):\n'
            '            return f\'.cr-part:has(.rt[data-table="{table}"]) .cr-panel[data-panel="event"]{rest}\'\n',
        ),
        (
            '\n'
            '        def unfold(open_them=True):\n'
            '            page.evaluate("(on) => document.querySelectorAll(\'details[data-folded]\')"\n'
            '                          ".forEach(d => { d.open = on; })", open_them)\n'
            '            page.wait_for_timeout(300)\n'
            '\n'
            '        def show(table, index):\n',
            '\n'
            '        def show(table, index):\n',
        ),
        (
            '            page.click(sel(table, f\'[data-fill="{name}"] [data-value="{value}"]\'))\n',
            '            # a box on the one line of controls has no buttons beside it\n'
            '            if page.query_selector(sel(table, f\'[data-fill="{name}"]\')):\n'
            '                page.click(sel(table, f\'[data-fill="{name}"] [data-value="{value}"]\'))\n'
            '            else:\n'
            '                typed(table, name, "" if value == "any" else str(value))\n',
        ),
        (
            '            page.wait_for_selector(sel(tid, ".ev-table tbody tr"))\n',
            '            view(tid)\n',
        ),
        (
            '            if opened is not None:\n'
            '                page.click(sel(tid, f\'tr.ev-row[data-key="{opened}"] [data-act="open"]\'))\n'
            '                page.wait_for_selector(sel(tid, f\'tr.ev-detail[data-detail="{opened}"]\'))\n'
            '                got["detail"] = page.evaluate(DETAIL, sel(tid, f\'tr.ev-detail[data-detail="{opened}"]\'))\n',
            '            if opened is not None:\n'
            '                got["first_open"] = page.get_attribute(panel(tid), "data-row")\n'
            '                page.click(sel(tid, f\'tr.ev-row[data-key="{opened}"] [data-act="open"]\'))\n'
            '                page.wait_for_selector(panel(tid, f\'[data-row="{opened}"] h3\'))\n'
            '                page.click(panel(tid, " details.cr-fields > summary"))\n'
            '                box = panel(tid, f\' .ev-detail-box[data-detail="{opened}"]\')\n'
            '                page.wait_for_selector(box)\n'
            '                got["detail"] = page.evaluate(DETAIL, box)\n',
        ),
        (
            '                link = sel(tid, f\'tr.ev-detail[data-detail="{opened}"] a.ev-igv >> nth=0\')\n',
            '                link = f"{box} a.ev-igv >> nth=0"\n',
        ),
        (
            '                page.click(sel(tid, f\'tr.ev-row[data-key="{opened}"] [data-act="open"]\'))\n'
            '                got["closed"] = page.query_selector(sel(tid, "tr.ev-detail")) is None\n',
            '                rows = page.eval_on_selector_all(sel(tid, "tr.ev-row"), "els => els.map(e => [e.dataset.key, e.classList.contains(\'ev-open\')])")\n'
            '                got["marked"] = [key for key, on in rows if on]\n'
            '                other = next((key for key, on in rows if not on), None)\n'
            '                if other:\n'
            '                    page.click(sel(tid, f\'tr.ev-row[data-key="{other}"] [data-act="open"]\'))\n'
            '                    page.wait_for_selector(panel(tid, f\'[data-row="{other}"] h3\'))\n'
            '                    got["other_marked"] = [other, page.eval_on_selector_all(sel(tid, "tr.ev-row.ev-open"), "els => els.map(e => e.dataset.key)")]\n',
        ),
        (
            '                page.click(sel(tid, \'[data-act="include-none"]\'))\n'
            '            page.click(sel(tid, \'[data-act="include-shown"]\'))\n',
            '                menu(tid, "include-none")\n'
            '            menu(tid, "include-shown")\n',
        ),
        (
            '        # ---- grids: 12-15 --------------------------------------------------------\n'
            '        unfold()\n'
            '        for table in grids:\n',
            '        # ---- grids: 12-15 --------------------------------------------------------\n'
            '        for table in grids:\n',
        ),
        (
            '            page.wait_for_selector(sel(tid, "tbody tr"), state="attached")\n',
            '            view(tid)\n',
        ),
        (
            '            first = grids[0]["id"]\n'
            '            t = seen["tables"][first]\n',
            '            first = grids[0]["id"]\n'
            '            view(first)\n'
            '            how(first)\n'
            '            t = seen["tables"][first]\n',
        ),
        (
            '            page.click(sel(first, ".rt-chip button"))\n',
            '            page.click(in_force(first, ".rt-chip button"))\n',
        ),
        (
            '            t["chips"] = page.inner_text(sel(first, ".rt-chips"))\n',
            '            t["chips"] = page.inner_text(in_force(first, ".rt-chips"))\n',
        ),
        (
            '            tid = table["id"]\n'
            '            if not seen["tables"][tid]["start_keys"]:\n'
            '                page.click(sel(tid, ".rt-chip button"))\n',
            '            tid = table["id"]\n'
            '            view(tid)\n'
            '            if not seen["tables"][tid]["start_keys"]:\n'
            '                how(tid)\n'
            '                page.click(in_force(tid, ".rt-chip button"))\n',
        ),
        (
            '                                    "final": page.inner_text("#final-open")})\n'
            '            page.click(sel(tid, \'[data-act="include-none"]\'))\n'
            '            if not seen["tables"][tid]["start_keys"]:\n',
            '                                    "final": page.inner_text("#final-open")})\n'
            '            menu(tid, "include-none")\n'
            '            if not seen["tables"][tid]["start_keys"]:\n',
        ),
        (
            '        for table in grids:\n'
            '            if table["include_start"]:\n'
            '                page.click(sel(table["id"], \'[data-act="include-default"]\'))\n',
            '        for table in grids:\n'
            '            view(table["id"])\n'
            '            if table["include_start"]:\n'
            '                menu(table["id"], "include-default")\n',
        ),
        (
            '        seen["final_included"] = page.inner_text("#final-open")\n'
            '        unfold(False)\n'
            '\n',
            '        seen["final_included"] = page.inner_text("#final-open")\n'
            '\n',
        ),
        (
            '            tid = table["id"]\n'
            '            for name, value in plan["events"][tid]["together"]:\n',
            '            tid = table["id"]\n'
            '            view(tid)\n'
            '            for name, value in plan["events"][tid]["together"]:\n',
        ),
        (
            '                    typed(tid, name, str(value))\n'
            '            page.click(sel(tid, \'[data-act="include-none"]\'))\n'
            '            page.click(sel(tid, \'[data-act="include-shown"]\'))\n'
            '            seen["events"][tid]["before_save"] = state(tid)\n',
            '                    typed(tid, name, str(value))\n'
            '            menu(tid, "include-none")\n'
            '            menu(tid, "include-shown")\n'
            '            seen["events"][tid]["before_save"] = state(tid)\n',
        ),
        (
            '        page.wait_for_selector("#final-report:not([hidden])")\n',
            '        page.wait_for_selector("#final-body[data-drawings]")\n',
        ),
        (
            '        page.wait_for_selector(sel(first_events or tables[0]["id"], "tbody tr"))\n'
            '        seen["final_after_reload"] = page.inner_text("#final-open")\n',
            '        page.wait_for_selector(sel(first_events or tables[0]["id"], "tbody tr"))\n'
            '        for table in event_tables:\n'
            '            view(table["id"])\n'
            '        seen["final_after_reload"] = page.inner_text("#final-open")\n',
        ),
        (
            '            seen["events"][table["id"]]["after_reload"] = state(table["id"])\n'
            '        unfold()\n'
            '        for table in tables:\n'
            '            page.click(sel(table["id"], \'[data-act="include-none"]\'))\n'
            '        unfold(False)\n',
            '            seen["events"][table["id"]]["after_reload"] = state(table["id"])\n'
            '        for table in tables:\n'
            '            view(table["id"])\n'
            '            menu(table["id"], "include-none")\n',
        ),
        (
            '        page.click("details.cr-key:not(.cr-how) >> nth=0 >> summary")\n'
            '        shot(page, "10_a_key_opened.png")\n'
            '        page.evaluate("() => document.querySelectorAll(\'details.cr-key:not(.cr-how)\').forEach(d => { d.open = true; })")\n',
            '        if event_tables:\n'
            '            view(event_tables[0]["id"])\n'
            '            how(event_tables[0]["id"])\n'
            '            page.click(f\'#how-{event_tables[0]["id"]} details.cr-key >> nth=0 >> summary\')\n'
            '            shot(page, "10_a_key_opened.png")\n'
            '        page.evaluate("() => document.querySelectorAll(\'.cr-how details.cr-key\').forEach(d => { d.open = true; })")\n',
        ),
        (
            '            "details.cr-key:not(.cr-how)", "els => els.map(e => [e.getAttribute(\'data-key\'), "\n',
            '            ".cr-how details.cr-key", "els => els.map(e => [e.getAttribute(\'data-key\'), "\n',
        ),
        (
            '            return stop()\n'
            '\n',
            '            return stop()\n'
            '\n'
            '        def final_words(n):\n'
            '            words_of = manifest["labels"]\n'
            '            return words_of["final_button"].replace("{findings}", words_of["one_finding"] if n == 1 else words_of["n_findings"].replace("{n}", str(n))) \\\n'
            '                .replace("{drawings}", words_of["n_drawings"].replace("{n}", "0"))\n'
            '\n',
        ),
        (
            '            # ---- 9 ----------------------------------------------------------------\n'
            '            if todo["open"] is not None:\n',
            '            # ---- 9 ----------------------------------------------------------------\n'
            '            # The made-up contigs have bands on the first reference only: a row of\n'
            '            # the part that lies on the second has no drawing, and says so.\n'
            '            on_hg38 = manifest["drawings"]["rules"]["hg38_part"]\n'
            '            if todo["open"] is not None:\n',
        ),
        (
            '                check(f"9 {tid}: a second click closes the row", got.get("closed") is True)\n',
            '                check(f"9 {tid}: the first row is open at the start", got.get("first_open") == got["start"]["rows"][0][1]\n'
            '                      or got["start"]["rows"][0][0] == "group" and got.get("first_open") == got["start"]["rows"][1][1], str(got.get("first_open")))\n'
            '                check(f"9 {tid}: the opened row is drawn and marked; another one takes its place",\n'
            '                      detail.get("drawn") is ("kind" not in cells_of or cells_of["kind"][row] != on_hg38)\n'
            '                      and got.get("marked") == [todo["open"]]\n'
            '                      and ("other_marked" not in got or got["other_marked"][1] == [got["other_marked"][0]]),\n'
            '                      str((detail.get("drawn"), got.get("marked"), got.get("other_marked"))))\n',
        ),
        (
            '                      and got["after_one"]["final"] == f"Final report ({total_included + 1} included)",\n',
            '                      and got["after_one"]["final"] == final_words(total_included + 1),\n',
        ),
        (
            '            check(f"12 {tid}: unfolded, the counter of its starting view",\n',
            '            check(f"12 {tid}: the counter of its starting view",\n',
        ),
        (
            '            check(f"12 {tid}: it is kept folded, under a line that says what it holds",\n'
            '                  folded is True and bool(table["form"].get("line")), str(table.get("form"))[:120])\n',
            '            check(f"12 {tid}: folded, it stands under a line that says what it holds",\n'
            '                  not folded or bool(table["form"].get("line")), str(table.get("form"))[:120])\n',
        ),
        (
            '                  and one["final"] == f"Final report ({total_included + 1} included)",\n',
            '                  and one["final"] == final_words(total_included + 1),\n',
        ),
        (
            '              seen["final_included"] == f"Final report ({total_included} included)",\n',
            '              seen["final_included"] == final_words(total_included),\n',
        ),
        (
            '              == f"Final report ({total_included} included)", seen["final_before_save"])\n',
            '              == final_words(total_included), seen["final_before_save"])\n',
        ),
        (
            '                sides = [c for c in table["form"]["cells"]["row"] if c["kind"] == "side"]\n',
            '                sides = [c for c in table["form"]["cells"]["final"] or table["form"]["cells"]["row"] if c["kind"] == "side"]\n',
        ),
        (
            '        check("19 the selection can be cleared", seen["final_cleared"] == "Final report (0 included)",\n',
            '        check("19 the selection can be cleared", seen["final_cleared"] == final_words(0),\n',
        ),
    ],
    'tests/test_report_browser_tabs.py': [
        (
            'chooses, the tables that follow that row, and the figures.\n',
            'chooses and the tables that follow that row. The drawings are held by\n'
            'tests/test_report_browser_drawings.py.\n',
        ),
        (
            '  1. its tab is shown, the table unfolded   it has rows, an Include box on\n',
            '  1. its tab and its part are shown         it has rows, an Include box on\n',
        ),
        (
            '                                            and the choice changes\n'
            'The figure\n'
            '----------\n'
            '  9. the whole genome                       every track draws every value\n'
            '                                            of its source; over each track\n'
            '                                            the lines of the chosen row;\n'
            '                                            the scale the asset table gives\n'
            ' 10. one chromosome, by its button          the values and the lines of\n'
            '                                            that chromosome and no other;\n'
            '                                            the key names the states in view\n'
            ' 11. the pointer over a track               the place, and for each track\n'
            '                                            the value measured there and\n'
            '                                            what the chosen row says there;\n'
            '                                            the pointer away: nothing read\n'
            ' 12. another row is chosen                  the measured values stay; the\n'
            '                                            lines are those of that row\n'
            'A plain table with a row of controls\n',
            '                                            and the choice changes\n'
            'A plain table with a row of controls\n',
        ),
        (
            '                                            one section per table, and the\n'
            '                                            picture of an included row\n'
            '                                            that has one, drawn\n',
            '                                            one section per table; no\n'
            '                                            picture and no drawing that\n'
            '                                            was not included\n',
        ),
        (
            '                                            line of the chosen row, the\n'
            '                                            pictures inside the file\n',
            '                                            line of the chosen row, no\n'
            '                                            picture either\n',
        ),
        (
            'import json\n'
            'import math\n'
            'import os\n',
            'import json\n'
            'import os\n',
        ),
        (
            "  const out = { counter: root.querySelector('.rt-counter').textContent,\n",
            '  const held = document.querySelector(\'[data-inforce="\' + root.getAttribute(\'data-table\') + \'"]\');\n'
            "  const out = { counter: root.querySelector('.rt-counter').title,\n",
        ),
        (
            "                inforce: Array.from(root.querySelectorAll('.rt-chips .rt-inforce'))\n",
            "                inforce: Array.from(held.querySelectorAll('.rt-inforce'))\n",
        ),
        (
            "                chips: Array.from(root.querySelectorAll('.rt-chips .rt-chip')).map(e => e.getAttribute('data-column')),\n",
            "                chips: Array.from(held.querySelectorAll('.rt-chip')).map(e => e.getAttribute('data-column')),\n",
        ),
        (
            "  root.querySelectorAll('.ev-filters [data-control]').forEach(node => {\n",
            "  root.querySelectorAll('.cr-controls [data-control]').forEach(node => {\n",
        ),
        (
            '\n'
            'FIGURE = """(id) => {\n'
            '  const held = window.REPORT_PAGE.figures[id];\n'
            '  const root = document.querySelector(\'.fig[data-figure="\' + id + \'"]\');\n'
            '  function inked(canvas) {\n'
            "    /* read from a copy made for reading, so that the page's own canvas is left as it is */\n"
            "    const copy = document.createElement('canvas');\n"
            '    copy.width = canvas.width; copy.height = canvas.height;\n'
            "    const g = copy.getContext('2d', { willReadFrequently: true });\n"
            '    g.drawImage(canvas, 0, 0);\n'
            '    const data = g.getImageData(0, 0, copy.width, copy.height).data;\n'
            '    let n = 0;\n'
            '    for (let i = 3; i < data.length; i += 4) { if (data[i]) { n++; } }\n'
            '    return n;\n'
            '  }\n'
            '  return { drawn: JSON.parse(JSON.stringify(held.drawn)),\n'
            "           pager: Array.from(root.querySelectorAll('.fig-pager button')).map(b => [b.getAttribute('data-view'),\n"
            "             b.textContent, b.classList.contains('active')]),\n"
            "           key: Array.from(root.querySelectorAll('.fig-legend .fig-key')).map(k => [k.getAttribute('data-state'),\n"
            "             k.getAttribute('data-chosen'), k.textContent.trim()]),\n"
            "           readout: root.querySelector('.fig-readout').textContent,\n"
            "           tracks: Array.from(root.querySelectorAll('.fig-track')).map(t => [t.getAttribute('data-track'),\n"
            "             t.querySelector('.fig-title strong').textContent, inked(t.querySelector('canvas'))]),\n"
            "           not_run: Array.from(root.querySelectorAll('.fig-notrun')).map(p => p.getAttribute('data-track')) };\n"
            '}"""\n'
            '\n'
            'HELD = """(arg) => {\n',
            '\n'
            'HELD = """(arg) => {\n',
        ),
        (
            "           pictures: Array.from(body.querySelectorAll('figure.final-picture')).map(f => [f.getAttribute('data-table'),\n"
            "             f.getAttribute('data-key'), f.querySelector('img').getAttribute('src'), f.querySelector('img').naturalWidth,\n"
            "             f.querySelector('figcaption').textContent]),\n",
            "           pictures: body.querySelectorAll('img, figure, svg').length,\n",
        ),
        (
            "             Array.from(d.querySelectorAll('dd[data-line]')).map(l => [l.getAttribute('data-line'), l.textContent]),\n"
            "             d.querySelector('img') && d.querySelector('img').naturalWidth ? d.querySelector('img').getAttribute('src') : null]),\n",
            "             Array.from(d.querySelectorAll('dd[data-line]')).map(l => [l.getAttribute('data-line'), l.textContent])]),\n",
        ),
        (
            "           widest: Array.from(body.querySelectorAll('table, figure img, dl')).map(t =>\n",
            "           widest: Array.from(body.querySelectorAll('table, dl')).map(t =>\n",
        ),
        (
            '    seen = {"tables": {}, "choice": {}, "figures": {}, "controls": {}, "all": {}, "following": {},\n',
            '    seen = {"tables": {}, "choice": {}, "controls": {}, "all": {}, "following": {},\n',
        ),
        (
            '            page.click(f\'.nav-link[data-tab="{tab}"]\')\n'
            '            page.wait_for_timeout(200)\n'
            '\n',
            '            page.evaluate("(t) => { window.REPORT_PAGE.showTab(t); }", tab)\n'
            '            page.wait_for_timeout(200)\n'
            '\n'
            '        def view(table_id):\n'
            '            """The table as a reader reaches it: its tab, its part, unfolded."""\n'
            '            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", table_id)\n'
            '            page.wait_for_timeout(200)\n'
            '\n'
            '        def menu(table_id, act):\n'
            '            page.click(sel(table_id, ".cr-menu > summary"))\n'
            '            page.click(sel(table_id, f\'[data-act="{act}"]\'))\n'
            '\n',
        ),
        (
            '            return page.inner_text(sel(table["id"], ".ev-count" if table["events"] else ".rt-counter"))\n',
            '            return page.get_attribute(sel(table["id"], ".ev-count" if table["events"] else ".rt-counter"), "title")\n',
        ),
        (
            '                while page.query_selector(sel(table["id"], ".rt-chip button")):\n'
            '                    page.click(sel(table["id"], ".rt-chip button >> nth=0"))\n',
            '                chip = f\'[data-inforce="{table["id"]}"] .rt-chip button\'\n'
            '                if page.is_hidden(f\'#how-{table["id"]}\'):\n'
            '                    page.click(sel(table["id"], \'[data-act="how"]\'))\n'
            '                while page.query_selector(chip):\n'
            '                    page.click(chip + " >> nth=0")\n'
            '                    page.wait_for_timeout(150)\n',
        ),
        (
            '            try:\n'
            '                page.wait_for_function("() => Array.from(document.querySelectorAll(\'#final-body img\'))"\n'
            '                                       ".every(i => i.complete)", timeout=20000)\n'
            '            except Exception as exc:\n'
            '                seen["errors"].append(f"a picture of the final report did not load: {str(exc)[:160]}")\n',
            '            page.wait_for_selector("#final-body[data-drawings]", state="attached")\n',
        ),
        (
            '            return page.evaluate(GRID, sel(table_id))\n'
            '\n'
            '        def figure(fig_id):\n'
            '            return page.evaluate(FIGURE, fig_id)\n'
            '\n',
            '            return page.evaluate(GRID, sel(table_id))\n'
            '\n',
        ),
        (
            '            that are drawn."""\n'
            '            go(dep["tab"])\n'
            '            has_rows({"id": dep["id"]}, 5000)\n',
            '            that are drawn."""\n'
            '            view(dep["id"])\n'
            '            has_rows({"id": dep["id"]}, 5000)\n',
        ),
        (
            '                page.click(sel(dep["id"], \'[data-act="detail-close"]\'))\n'
            '            return {"grid": grid(dep["id"]),\n',
            '                page.click(sel(dep["id"], \'[data-act="detail-close"]\'))\n'
            '            elif not set(dep["columns"]) & set(drawn["columns"]):\n'
            '                # none of those columns is among the ones in view: the first\n'
            '                # row is opened, which lists every column, and read\n'
            '                key, cell = first_key({"id": dep["id"]}), sel(dep["id"], rows + " td:nth-child(3) >> nth=0")\n'
            '                page.click(cell)\n'
            '                load = sel(dep["id"], \'.rt-detail [data-act="load-all"]\')\n'
            '                page.wait_for_selector(sel(dep["id"], ".rt-detail:not([hidden]) dl.rt-cells"))\n'
            '                if page.query_selector(load):\n'
            '                    page.click(load)\n'
            '                    page.wait_for_function("(q) => !document.querySelector(q)", arg=load)\n'
            '                drawn = {"columns": dep["columns"],\n'
            '                         "rows": [[key, page.evaluate(OPENED, sel(dep["id"]))["cells"]]]}\n'
            '                page.click(cell)\n'
            '            return {"grid": grid(dep["id"]),\n',
        ),
        (
            '            if found:\n'
            '                go(choice["tab"])\n'
            '            return found\n',
            '            if found:\n'
            '                view(choice["table"])\n'
            '            return found\n'
            '\n'
            '        def follower(table_id):\n'
            '            view(table_id)\n'
            '            return grid(table_id)\n'
            '\n'
            '        def followers(choice):\n'
            '            found = {f: follower(f) for f in choice["followers"]}\n'
            '            view(choice["table"])\n'
            '            return found\n',
        ),
        (
            '                    "followers": {f: grid(f) for f in choice["followers"]},\n'
            '                    "figures": {f: figure(f) for f in choice["figures"]},\n',
            '                    "followers": followers(choice),\n',
        ),
        (
            '        for view in plan["views"]:\n'
            '            vid = view["id"]\n',
            '        for pages in plan["views"]:\n'
            '            vid = pages["id"]\n',
        ),
        (
            '            go(view["tab"])\n',
            "            # a reader's way: the button of the tab, then the button of its part\n"
            '            page.click(f\'.cr-tablink[data-tab="{pages["tab"]}"]\')\n'
            '            page.click(f\'.cr-tab[data-tab="{pages["tab"]}"] .cr-parts [data-part="{pages["part"]}"]\')\n'
            '            page.wait_for_timeout(200)\n',
        ),
        (
            '            for file in view["pages"]:\n',
            '            for file in pages["pages"]:\n',
        ),
        (
            '            for link in view["links"]:\n',
            '            for link in pages["links"]:\n',
        ),
        (
            '                tid = table["id"]\n'
            '                e = seen["tables"][tid] = {"widened": False, "row": True}\n',
            '                tid = table["id"]\n'
            '                view(tid)\n'
            '                e = seen["tables"][tid] = {"widened": False, "row": True}\n',
        ),
        (
            '                    e["buttons"][act] = node.inner_text() if node else None\n',
            '                    e["buttons"][act] = node.text_content() if node else None\n',
        ),
        (
            '                page.click(sel(tid, \'[data-act="include-shown"]\'))\n',
            '                menu(tid, "include-shown")\n',
        ),
        (
            '                page.click(sel(tid, \'[data-act="include-none"]\'))\n',
            '                menu(tid, "include-none")\n',
        ),
        (
            '        # ---- 9-11: the figures, under the row the report starts on ---------------\n'
            '        for fig in plan["figures"]:\n'
            '            fid = fig["id"]\n'
            '            go(fig["tab"])\n'
            '            root = f\'.fig[data-figure="{fid}"]\'\n'
            '            page.wait_for_function("(id) => window.REPORT_PAGE.figures[id] && "\n'
            '                                   "Object.keys(window.REPORT_PAGE.figures[id].drawn).length > 0", arg=fid)\n'
            '            e = seen["figures"][fid] = {"whole": figure(fid), "views": {}}\n'
            '            shot(page, f"tabs_02_{fid}_whole.png")\n'
            '\n'
            '            def pointed(at):\n'
            '                canvas = root + " .fig-track canvas >> nth=0"\n'
            '                box = page.locator(canvas).bounding_box()\n'
            '                page.hover(canvas, position={"x": box["width"] * at, "y": box["height"] / 2})\n'
            '                page.wait_for_timeout(150)\n'
            '                text = page.inner_text(root + " .fig-readout")\n'
            '                crosses = page.eval_on_selector_all(root + " .fig-cross", "els => els.filter(c => !c.hidden).length")\n'
            '                page.mouse.move(2, 2)\n'
            '                page.wait_for_timeout(150)\n'
            '                return {"at": at, "width": box["width"], "text": text, "crosses": crosses,\n'
            '                        "away": page.inner_text(root + " .fig-readout")}\n'
            '\n'
            '            e["whole_pointed"] = [pointed(at) for at in fig["points"]]\n'
            '            for name in fig["views"]:\n'
            '                page.click(root + f" .fig-pager button[data-view={json.dumps(name)}]")\n'
            '                page.wait_for_timeout(250)\n'
            '                view = figure(fid)\n'
            '                view["pointed"] = [pointed(at) for at in fig["points"]]\n'
            '                e["views"][name] = view\n'
            '            shot(page, f"tabs_03_{fid}_one_chromosome.png")\n'
            '            page.click(root + \' .fig-pager button[data-view=""]\')\n'
            '            page.wait_for_timeout(250)\n'
            '            e["whole_again"] = figure(fid)\n'
            '\n'
            '        # ---- 5-8, 12: the row a reader chooses -----------------------------------\n',
            '        # ---- 5-8: the row a reader chooses ---------------------------------------\n',
        ),
        (
            '            cid = choice["table"]\n'
            '            go(choice["tab"])\n'
            '            e = seen["choice"][cid] = {"start": snapshot(choice)}\n',
            '            cid = choice["table"]\n'
            '            view(choice["table"])\n'
            '            e = seen["choice"][cid] = {"start": snapshot(choice)}\n',
        ),
        (
            '                follower = {"id": choice["followers"][0], "events": False}\n'
            '                e["held_key"] = first_key(follower)\n'
            '                page.check(first_box(follower))\n'
            '                e["held_header"] = header()\n'
            '                answer["yes"], at = False, len(seen["dialogs"])\n',
            '                held = {"id": choice["followers"][0], "events": False}\n'
            '                view(held["id"])\n'
            '                e["held_key"] = first_key(held)\n'
            '                page.check(first_box(held))\n'
            '                e["held_header"] = header()\n'
            '                view(cid)\n'
            '                answer["yes"], at = False, len(seen["dialogs"])\n',
        ),
        (
            '                e["refused_held"] = page.is_checked(first_box(follower))\n',
            '                view(held["id"])\n'
            '                e["refused_held"] = page.is_checked(first_box(held))\n'
            '                view(cid)\n',
        ),
        (
            '                go(dep["tab"])\n',
            '                view(dep["id"])\n',
        ),
        (
            '                at = len(seen["dialogs"])\n'
            '                go(choice["tab"])\n'
            '                choose(cid, choice["other"])\n',
            '                at = len(seen["dialogs"])\n'
            '                view(choice["table"])\n'
            '                choose(cid, choice["other"])\n',
        ),
        (
            '                e["header_other"] = header()\n'
            '                e["held_other"] = page.is_checked(box_of(dep["id"], key))\n',
            '                e["header_other"] = header()\n'
            '                view(dep["id"])\n'
            '                e["held_other"] = page.is_checked(box_of(dep["id"], key))\n',
        ),
        (
            '                e["final_other"] = final()\n'
            '                go(choice["tab"])\n'
            '                choose(cid, choice["start"])\n',
            '                e["final_other"] = final()\n'
            '                view(choice["table"])\n'
            '                choose(cid, choice["start"])\n',
        ),
        (
            '                e["final_back"] = final()\n'
            '                page.uncheck(box_of(dep["id"], key))\n',
            '                e["final_back"] = final()\n'
            '                view(dep["id"])\n'
            '                page.uncheck(box_of(dep["id"], key))\n',
        ),
        (
            '            tid = mine["table"]\n'
            '            go(mine["tab"])\n'
            '            e = seen["controls"][tid] = {"start": grid(tid), "show": {}}\n',
            '            tid = mine["table"]\n'
            '            view(tid)\n'
            '            # what has no room on the line stands behind "More filters"\n'
            '            if page.query_selector(sel(tid, \'[data-act="more-filters"]\')):\n'
            '                page.click(sel(tid, \'[data-act="more-filters"]\'))\n'
            '            e = seen["controls"][tid] = {"start": grid(tid), "show": {}}\n',
        ),
        (
            '                page.click(sel(tid, f\'[data-fill="{name}"] [data-value="{box["quick"]}"]\'))\n',
            '                # a box on the one line of controls has no buttons beside it\n'
            '                if page.query_selector(sel(tid, f\'[data-fill="{name}"]\')):\n'
            '                    page.click(sel(tid, f\'[data-fill="{name}"] [data-value="{box["quick"]}"]\'))\n'
            '                else:\n'
            '                    page.fill(sel(tid, f\'input[data-control="{name}"]\'), box["quick"])\n',
        ),
        (
            '            tid = mine["table"]\n'
            '            go(mine["tab"])\n'
            '            e = seen["detail"][tid] = {"key": first_key({"id": tid})}\n',
            '            tid = mine["table"]\n'
            '            view(tid)\n'
            '            e = seen["detail"][tid] = {"key": first_key({"id": tid})}\n',
        ),
        (
            '        for choice in plan["choices"]:\n'
            '            go(choice["tab"])\n'
            '            choose(choice["table"], choice["other"])\n',
            '        for choice in plan["choices"]:\n'
            '            view(choice["table"])\n'
            '            choose(choice["table"], choice["other"])\n',
        ),
        (
            '                    continue\n'
            '                if seen["tables"][table["id"]]["widened"]:\n',
            '                    continue\n'
            '                view(table["id"])\n'
            '                if seen["tables"][table["id"]]["widened"]:\n',
        ),
        (
            '        for choice in plan["choices"]:\n'
            '            go(choice["tab"])\n'
            '            strip = f\'.cr-choice[data-choice="{choice["table"]}"] [data-act="include-chosen"]\'\n',
            '        for choice in plan["choices"]:\n'
            '            view(choice["table"])\n'
            '            strip = f\'.cr-choice[data-choice="{choice["table"]}"] [data-act="include-chosen"]\'\n',
        ),
        (
            '        for choice in plan["choices"]:\n'
            '            go(choice["tab"])\n'
            '        everything["reloaded"] = state()\n',
            '        for choice in plan["choices"]:\n'
            '            view(choice["table"])\n'
            '        everything["reloaded"] = state()\n',
        ),
        (
            '        for choice in plan["choices"]:\n'
            '            go(choice["tab"])\n'
            '        everything["cleared"] = state()\n',
            '        for choice in plan["choices"]:\n'
            '            view(choice["table"])\n'
            '        everything["cleared"] = state()\n',
        ),
        (
            '                 for t in built}\n'
            '        figures = [f for f in manifest.get("figures") or [] if f["status"] == "built"]\n'
            '\n',
            '                 for t in built}\n'
            '\n',
        ),
        (
            '            return {rule["column"]: {"kind": "in", "values": [chosen[rule["table"]]]}} if rule else {}\n',
            '            return {rule["column"]: {"kind": "in", "values": [chosen[rule["table"]]] + [\n'
            '                v for v in [rule.get("every")] if v]}} if rule else {}\n',
        ),
        (
            '              "columns follow it, a figure, and tables on more than one tab)",\n'
            '              bool(choice_tables) and any(follows(t) for t in built) and bool(figures)\n',
            '              "columns follow it, and tables on more than one tab)",\n'
            '              bool(choice_tables) and any(follows(t) for t in built)\n',
        ),
        (
            '        plan = {"tabs": [], "choices": [], "figures": [], "controls": []}\n',
            '        plan = {"tabs": [], "choices": [], "controls": []}\n',
        ),
        (
            '                               and t["following"]["table"] == table["id"]],\n'
            '                "figures": [f["id"] for f in figures if f["tab"] == table["tab"]]})\n'
            '\n'
            '        track_cells = {}\n'
            '        axis = {}\n'
            '        for fig in figures:\n'
            '            names = set()\n'
            '            for track in fig["tracks"]:\n'
            '                if track["status"] != "built":\n'
            '                    continue\n'
            '                data = track["data"]\n'
            '                cells = column_store.read_columns(report / "data", data["id"], data["files"], data["rows"])\n'
            '                track_cells[(fig["id"], track["id"])] = cells\n'
            '                names.update(cells[track["roles"]["chrom"]])\n'
            '                if track["overlay"]:\n'
            '                    names.update(store[track["overlay"]["table"]][track["overlay"]["chrom"]])\n'
            '            axis[fig["id"]] = sorted(names, key=functools.cmp_to_key(table_view.natural_compare))\n'
            '            # the chromosomes looked at one by one: those the lines of a row\n'
            '            # that can be chosen change on, and one more\n'
            '            changed = []\n'
            '            for track in fig["tracks"]:\n'
            '                over = track.get("overlay") if track["status"] == "built" else None\n'
            '                if not over:\n'
            '                    continue\n'
            '                cells = store[over["table"]]\n'
            '                for row in range(by_id[over["table"]]["rows"]):\n'
            '                    style = (((fig.get("styles") or {}).get(over["table"]) or {}).get(over["state"]) or {}) \\\n'
            '                        .get(cells[over["state"]][row])\n'
            '                    if style and style["style"] != "text" and cells[over["chrom"]][row] not in changed:\n'
            '                        changed.append(cells[over["chrom"]][row])\n'
            '            views = [n for n in axis[fig["id"]] if n in changed][:3]\n'
            '            views += [n for n in axis[fig["id"]] if n not in views][:1]\n'
            '            plan["figures"].append({"id": fig["id"], "tab": fig["tab"], "views": views,\n'
            '                                    "points": [0.31, 0.62]})\n'
            '        for table in built:\n',
            '                               and t["following"]["table"] == table["id"]]})\n'
            '\n'
            '        for table in built:\n',
        ),
        (
            '            plan["views"].append({"id": view["id"], "tab": view["tab"], "pages": files, "links": links})\n',
            '            part = next(p["id"] for t in manifest["tabs"] for p in t["parts"] if ["view", view["id"]] in p["items"])\n'
            '            plan["views"].append({"id": view["id"], "tab": view["tab"], "part": part, "pages": files, "links": links})\n',
        ),
        (
            '            return f"Final report ({n} included)"\n',
            '            words_of = manifest["labels"]\n'
            '            findings = words_of["one_finding"] if n == 1 else words_of["n_findings"].replace("{n}", f"{n:,}")\n'
            '            return words_of["final_button"].replace("{findings}", findings) \\\n'
            '                .replace("{drawings}", words_of["n_drawings"].replace("{n}", "0"))\n',
        ),
        (
            '        # ---- the chosen row: what the strip, the followers and the figure must show --\n',
            '        # ---- the chosen row: what the strip and the followers must show --------------\n',
        ),
        (
            '        def overlay_lines(fig, track, chosen, view=None):\n'
            '            over = track["overlay"]\n'
            '            if not over:\n'
            '                return []\n'
            '            table = by_id[over["table"]]\n'
            '            cells, rule, out = store[over["table"]], follows(table), []\n'
            '            for row in range(table["rows"]):\n'
            '                if rule and cells[rule["column"]][row] != chosen[rule["table"]]:\n'
            '                    continue\n'
            '                value, a, b = (number(cells[over[n]][row]) for n in ("value", "start", "end"))\n'
            '                if math.isnan(value) or math.isnan(a) or math.isnan(b):\n'
            '                    continue\n'
            '                if view is None or cells[over["chrom"]][row] == view:\n'
            '                    out.append({"chrom": cells[over["chrom"]][row], "start": a, "end": b, "value": value,\n'
            '                                "state": cells[over["state"]][row]})\n'
            '            return out\n'
            '\n'
            '        def state_text(fig, track, state):\n'
            '            over = track["overlay"]\n'
            '            style = (((fig.get("styles") or {}).get(over["table"]) or {}).get(over["state"]) or {}).get(state)\n'
            '            return style["shown_as"] if style else state\n'
            '\n'
            '        def drawn_wanted(fig, track, chosen, view=None):\n'
            '            cells, roles = track_cells[(fig["id"], track["id"])], track["roles"]\n'
            '            rows = [r for r in range(track["data"]["rows"]) if view is None or cells[roles["chrom"]][r] == view]\n'
            '            values = [number(cells[roles["value"]][r]) for r in rows]\n'
            '            lines = overlay_lines(fig, track, chosen, view)\n'
            '            reach = [v for v in values if not math.isnan(v)]\n'
            '            for role in ("low", "high"):\n'
            '                if roles.get(role):\n'
            '                    reach += [v for v in (number(cells[roles[role]][r]) for r in rows) if not math.isnan(v)]\n'
            '            reach += [line["value"] for line in lines]\n'
            '            rng = track["range"]\n'
            '            if rng["kind"] == "fixed":\n'
            '                scale = [rng["low"], rng["high"]]\n'
            '            elif rng["kind"] == "symmetric":\n'
            '                most = max(abs(min(reach)), abs(max(reach))) if reach else float("inf")\n'
            '                most = rng["low"] if math.isinf(most) else min(rng["high"], max(rng["low"], most * 1.05))\n'
            '                scale = [-most, most]\n'
            '            else:\n'
            '                scale = [0, min(rng["high"], max(rng["low"], max(reach) * 1.05)) if reach else rng["low"]]\n'
            '            owner = next((follows(by_id[t["overlay"]["table"]])["table"] for t in fig["tracks"]\n'
            '                          if t["status"] == "built" and t.get("overlay")\n'
            '                          and follows(by_id[t["overlay"]["table"]])), None)\n'
            '            return {"points": sum(1 for v in values if not math.isnan(v)), "lines": len(lines),\n'
            '                    "scale": scale, "view": view, "chosen": chosen[owner] if owner else None}\n'
            '\n'
            '        def drawn_same(got, want):\n'
            '            return (got is not None and got["points"] == want["points"] and got["lines"] == want["lines"]\n'
            '                    and got["view"] == want["view"] and got["chosen"] == want["chosen"]\n'
            '                    and all(abs(a - b) < 1e-9 for a, b in zip(got["scale"], want["scale"])))\n'
            '\n'
            '        def key_wanted(fig, chosen, view=None):\n'
            '            states = {}\n'
            '            for track in fig["tracks"]:\n'
            '                if track["status"] != "built":\n'
            '                    continue\n'
            '                for line in overlay_lines(fig, track, chosen, view):\n'
            '                    states[line["state"]] = state_text(fig, track, line["state"])\n'
            '            return [[s, states[s]] for s in sorted(states)]\n'
            '\n'
            '        def figure_checks(label, fig, got, chosen, view=None):\n'
            '            for track in fig["tracks"]:\n'
            '                if track["status"] != "built":\n'
            '                    continue\n'
            '                want = drawn_wanted(fig, track, chosen, view)\n'
            '                check(f"{label}: track {track[\'id\']} draws the values of its source and the lines of the chosen row",\n'
            '                      drawn_same(got["drawn"].get(track["id"]), want),\n'
            '                      f"{got[\'drawn\'].get(track[\'id\'])} for {want}")\n'
            '            check(f"{label}: the key names the measured values, the chosen row and the states in view",\n'
            '                  [[k[0], k[2]] for k in got["key"] if k[0] is not None] == key_wanted(fig, chosen, view)\n'
            '                  and len(got["key"]) >= 1 and got["key"][0][2] == manifest["labels"]["figure_measured"],\n'
            '                  f"{got[\'key\']} for {key_wanted(fig, chosen, view)}")\n'
            '            check(f"{label}: every track is drawn on its canvas",\n'
            '                  [t[0] for t in got["tracks"]] == [t["id"] for t in fig["tracks"] if t["status"] == "built"]\n'
            '                  and all(t[2] > 0 for t in got["tracks"])\n'
            '                  and [t[1] for t in got["tracks"]] == [t["title"] for t in fig["tracks"] if t["status"] == "built"],\n'
            '                  str(got["tracks"]))\n'
            '            active = [b[0] for b in got["pager"] if b[2]]\n'
            '            check(f"{label}: the button of the view is the one marked", active == ["" if view is None else view],\n'
            '                  str(active))\n'
            '\n'
            '        def readout_checks(label, fig, pointed, chosen, view=None):\n'
            '            away = manifest["labels"]["figure_place"]\n'
            '            built_tracks = [t for t in fig["tracks"] if t["status"] == "built"]\n'
            '            owner = next((follows(by_id[t["overlay"]["table"]])["table"] for t in built_tracks\n'
            '                          if t.get("overlay") and follows(by_id[t["overlay"]["table"]])), None)\n'
            '            words_of = labels_of(by_id[owner]) if owner else manifest["labels"]\n'
            '            for one in pointed:\n'
            '                parts = one["text"].split(" · ")\n'
            '                place = re.fullmatch(r"(.+):([0-9,]+)", parts[0])\n'
            '                check(f"{label}: the pointer at {one[\'at\']} reads a place of the axis, and a line marks it on "\n'
            '                      "every track", bool(place) and place.group(1) in axis[fig["id"]]\n'
            '                      and (view is None or place.group(1) == view) and one["crosses"] == len(built_tracks)\n'
            '                      and len(parts) == 1 + len(built_tracks), one["text"][:200])\n'
            '                check(f"{label}: the pointer away, nothing is read", one["away"] == away, one["away"][:120])\n'
            '                if not place or len(parts) != 1 + len(built_tracks):\n'
            '                    continue\n'
            '                name, at = place.group(1), int(place.group(2).replace(",", ""))\n'
            '                for track, part in zip(built_tracks, parts[1:]):\n'
            '                    cells, roles = track_cells[(fig["id"], track["id"])], track["roles"]\n'
            '                    said = part[len(track["title"]) + 2:].split("; ") if part.startswith(track["title"] + ": ") else None\n'
            '                    check(f"{label}: at {one[\'at\']} track {track[\'id\']} speaks under its title", said is not None,\n'
            '                          part[:120])\n'
            '                    if said is None:\n'
            '                        continue\n'
            '                    ends = [number(c) for c, n in zip(cells[roles["end"] or roles["start"]], cells[roles["chrom"]])\n'
            '                            if n == name]\n'
            '                    reach = max(ends) if ends else 0.0\n'
            '                    near = reach / 40 if view is not None else reach / 4\n'
            '                    measured = {as_the_page_writes(number(cells[roles["value"]][r]))\n'
            '                                for r in range(track["data"]["rows"])\n'
            '                                if cells[roles["chrom"]][r] == name\n'
            '                                and not math.isnan(number(cells[roles["value"]][r]))\n'
            '                                and number(cells[roles["start"]][r]) - near <= at\n'
            '                                <= number(cells[roles["end"] or roles["start"]][r]) + near}\n'
            '                    first = said[0]\n'
            '                    check(f"{label}: at {one[\'at\']} track {track[\'id\']} reads a value measured near that place, "\n'
            '                          "or says there is none",\n'
            '                          first == words_of["figure_nothing"]\n'
            '                          or (first.startswith(words_of["figure_measured"] + " ")\n'
            '                              and first[len(words_of["figure_measured"]) + 1:] in measured),\n'
            '                          f"{first} at {name}:{at}")\n'
            '                    want = [filled(words_of["figure_predicted"], {"key": chosen[owner] if owner else ""}).strip()\n'
            '                            + f" {as_the_page_writes(line[\'value\'])} ({state_text(fig, track, line[\'state\'])})"\n'
            '                            for line in overlay_lines(fig, track, chosen, name)\n'
            '                            if line["start"] <= at <= line["end"]]\n'
            '                    check(f"{label}: at {one[\'at\']} track {track[\'id\']} reads what the chosen row says there",\n'
            '                          said[1:] == want, f"{said[1:]} for {want} at {name}:{at}")\n'
            '\n'
            '        # ---- 9-11: the figures ------------------------------------------------------\n'
            '        for fig in figures:\n'
            '            got = seen["figures"].get(fig["id"])\n'
            '            check(f"9 {fig[\'id\']}: the figure was drawn", got is not None)\n'
            '            if got is None:\n'
            '                continue\n'
            '            mine = next(f for f in plan["figures"] if f["id"] == fig["id"])\n'
            '            figure_checks(f"9 {fig[\'id\']}, the whole genome", fig, got["whole"], start)\n'
            '            check(f"9 {fig[\'id\']}: one button for the whole genome and one for each chromosome, in their order",\n'
            '                  [[b[0], b[1]] for b in got["whole"]["pager"]]\n'
            '                  == [["", manifest["labels"]["figure_whole"]]]\n'
            '                  + [[n, re.sub(r"^chr", "", n)] for n in axis[fig["id"]]], str(got["whole"]["pager"])[:300])\n'
            '            check(f"9 {fig[\'id\']}: a track that was not run says so",\n'
            '                  got["whole"]["not_run"] == [t["id"] for t in fig["tracks"] if t["status"] != "built"],\n'
            '                  str(got["whole"]["not_run"]))\n'
            '            readout_checks(f"11 {fig[\'id\']}, the whole genome", fig, got["whole_pointed"], start)\n'
            '            for name in mine["views"]:\n'
            '                figure_checks(f"10 {fig[\'id\']}, {name}", fig, got["views"][name], start, name)\n'
            '                readout_checks(f"11 {fig[\'id\']}, {name}", fig, got["views"][name]["pointed"], start, name)\n'
            '            check(f"10 {fig[\'id\']}: the chromosomes looked at differ in what is drawn over them",\n'
            '                  len({json.dumps(key_wanted(fig, start, n)) for n in mine["views"]}) > 1, str(mine["views"]))\n'
            '            figure_checks(f"10 {fig[\'id\']}, the whole genome again", fig, got["whole_again"], start)\n'
            '\n'
            '        # ---- 5-8, 12: the row a reader chooses ---------------------------------------\n',
            '        # ---- 5-8: the row a reader chooses -------------------------------------------\n',
        ),
        (
            '                form = [c for c in table["form"]["cells"]["row"]]\n',
            '                form = [c for c in table["form"]["cells"].get("final") or table["form"]["cells"]["row"]]\n',
        ),
        (
            '                      f"{str(wanted[\'keys\'])[:120]}")\n'
            '            for fid in mine["figures"]:\n'
            '                fig = next(f for f in figures if f["id"] == fid)\n'
            '                figure_checks(f"{label}, figure {fid}", fig, got["figures"][fid], chosen)\n'
            '\n',
            '                      f"{str(wanted[\'keys\'])[:120]}")\n'
            '\n',
        ),
        (
            '                      for f in mine["followers"]), str(mine["followers"]))\n'
            '            for fid in mine["figures"]:\n'
            '                fig = next(f for f in figures if f["id"] == fid)\n'
            '                check(f"12 {cid}, figure {fid}: the measured values stay, the lines are those of the row chosen",\n'
            '                      all(got["start"]["figures"][fid]["drawn"][t]["points"]\n'
            '                          == got["other"]["figures"][fid]["drawn"][t]["points"]\n'
            '                          for t in got["start"]["figures"][fid]["drawn"])\n'
            '                      and any(overlay_lines(fig, t, start) != overlay_lines(fig, t, other)\n'
            '                              for t in fig["tracks"] if t["status"] == "built"), fid)\n'
            '            if mine["followers"]:\n',
            '                      for f in mine["followers"]), str(mine["followers"]))\n'
            '            if mine["followers"]:\n',
        ),
        (
            '            # the picture of the chosen row stands with its lines, once\n'
            '            chosen_of = {one["table"]: one["key"] for one in model["choices"]}\n'
            '            check(f"{label}: the chosen row with its cards, its lines and its picture",\n',
            '            check(f"{label}: the chosen row with its cards and its lines",\n',
        ),
        (
            '                                     [[c["name"], c["text"]] for c in one["lines"]],\n'
            '                                     "/".join(quote(p, safe=SAFE) for p in one["picture"].split("/"))]\n',
            '                                     [[c["name"], c["text"]] for c in one["lines"]]]\n',
        ),
        (
            '            pictures = [[s["table"], r["key"], "/".join(quote(p, safe=SAFE) for p in r["picture"].split("/"))]\n'
            '                        for s in model["sections"] for r in s["rows"] if r.get("picture")\n'
            '                        and r["key"] != chosen_of.get(s["table"])]\n'
            '            check(f"{label}: the picture of every included row that has one, drawn, under its own words",\n'
            '                  [p[:3] for p in got["pictures"]] == pictures and all(p[3] > 0 for p in got["pictures"])\n'
            '                  and all(p[4] == f"{labels_of(by_id[p[0]])[\'picture\']} ({p[1]})" for p in got["pictures"]),\n'
            '                  f"{got[\'pictures\']} for {pictures}")\n',
            '            check(f"{label}: no picture and no drawing the reader did not include", got["pictures"] == 0,\n'
            '                  str(got["pictures"]))\n',
        ),
        (
            '                  got["not_chosen"] == wanted, f"{got[\'not_chosen\']} for {wanted}")\n'
            '            return pictures\n'
            '\n'
            '        pictures = final_checks("16 the final report in the page", everything["final"], model)\n',
            '                  got["not_chosen"] == wanted, f"{got[\'not_chosen\']} for {wanted}")\n'
            '\n'
            '        final_checks("16 the final report in the page", everything["final"], model)\n',
        ),
        (
            '        check("16 a row with a picture is among the included rows, and every table has its section",\n'
            '              bool(pictures) and [s["table"] for s in model["sections"]]\n',
            '        check("16 (a row whose table has pictures is among the included rows), and every table has its section",\n'
            '              any(by_id[tid].get("pictures") for tid in ticked) and [s["table"] for s in model["sections"]]\n',
        ),
        (
            '              fresh["none"] and fresh["sections"] == [] and fresh["rows"] == [] and fresh["pictures"] == []\n',
            '              fresh["none"] and fresh["sections"] == [] and fresh["rows"] == [] and fresh["pictures"] == 0\n',
        ),
        (
            '            inside = re.findall(r\'<figure class="picture" data-table="([^"]+)" data-key="([^"]+)">\\s*\'\n'
            '                                r\'<img src="(data:image/[a-z+]+;base64,)\', page)\n'
            '            check("17 and carries the pictures inside the file",\n'
            '                  [[t, html.unescape(k)] for t, k, _ in inside] == [p[:2] for p in pictures], str(inside)[:300])\n',
            '            check("17 and no picture either", "<img" not in page and "<figure" not in page and "<svg" not in page)\n',
        ),
    ],
    'tests/test_report_browser_variants.py': [
        (
            "  return { counter: root.querySelector('.rt-counter').textContent,\n",
            "  return { counter: root.querySelector('.rt-counter').title,\n",
        ),
        (
            "           inforce: Array.from(root.querySelectorAll('.rt-chips .rt-inforce'))\n",
            '           inforce: Array.from(document.querySelectorAll(\'[data-inforce="\' + arg.id + \'"] .rt-inforce\'))\n',
        ),
        (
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
            '\n',
            '# What stands behind "How to read this" of each table: closed at the start, and\n'
            '# opened by the link on the line of its controls.\n'
            'INTRODUCTIONS = """(ids) => ids.map(id => {\n'
            '  window.REPORT_PAGE.showTable(id);\n'
            '  const box = document.getElementById(\'how-\' + id), root = document.querySelector(\'.rt[data-table="\' + id + \'"]\');\n'
            '  const button = root.querySelector(\'[data-act="how"]\'), was = box.hidden;\n'
            '  if (button) { button.click(); }\n'
            '  const now = box.hidden;\n'
            '  if (button) { button.click(); }\n'
            '  return { id: id, link: button ? button.textContent : null, was: was, now: now, again: box.hidden,\n'
            "           texts: Array.from(box.querySelectorAll('.cr-about')).map(p => p.textContent) };\n"
            '})"""\n'
            '\n'
            '# The first row of a table of another tab, ticked by its box.\n'
            'TICK_ONE = """(id) => {\n'
            '  window.REPORT_PAGE.showTable(id);\n'
            '  const box = document.querySelector(\'.rt[data-table="\' + id + \'"] input.rt-box\');\n'
            '  box.click();\n'
            '}"""\n'
            '\n',
        ),
        (
            "               Array.from(tr.children).map(td => [td.getAttribute('data-cell'), td.textContent])]) })) };\n"
            '}"""\n'
            '\n'
            '\n',
            "               Array.from(tr.children).map(td => [td.getAttribute('data-cell'), td.textContent])]) })) };\n"
            '}"""\n'
            '\n'
            '\n'
            'def included_in(words):\n'
            '    """The number of findings the button of the final report states."""\n'
            '    return int(re.search(r"\\d+", words).group(0))\n'
            '\n'
            '\n',
        ),
        (
            '        def go(tab):\n'
            '            page.click(f\'.nav-link[data-tab="{tab}"]\')\n',
            '        def go(table):\n'
            '            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", table)\n',
        ),
        (
            '\n'
            '        asked = []\n',
            '\n'
            '        def menu(table, act):\n'
            '            """A choice of the menu that takes rows into the final report."""\n'
            '            page.click(sel(table, ".cr-menu > summary"))\n'
            '            page.click(sel(table, f\'[data-act="{act}"]\'))\n'
            '\n'
            '        asked = []\n',
        ),
        (
            '        seen["introductions"] = page.evaluate(INTRODUCTIONS)\n',
            '        seen["introductions"] = page.evaluate(INTRODUCTIONS, plan["introductions"])\n',
        ),
        (
            '            e = seen["tables"][tid] = {}\n'
            '            go(mine["tab"])\n'
            '            page.wait_for_selector(sel(tid, "tr.vb-card"))\n',
            '            e = seen["tables"][tid] = {}\n'
            '            go(mine["id"])\n'
            '            page.wait_for_selector(sel(tid, "tr.vb-card"))\n',
        ),
        (
            '            page.click(sel(tid, \'[data-act="include-shown"]\'))\n',
            '            menu(tid, "include-shown")\n',
        ),
        (
            '            page.click(sel(tid, \'[data-act="include-none"]\'))\n',
            '            menu(tid, "include-none")\n',
        ),
        (
            '            others = "(t) => { const s = window.REPORT_PAGE.selection(); return Object.keys(s.tables)" \\\n'
            '                     ".filter(n => n !== t).map(n => s.count(n)).reduce((x, y) => x + y, 0); }"\n'
            '            t["before_clear"] = [page.evaluate(held, tid), page.evaluate(others, tid)]\n',
            '            others = "(t) => window.REPORT_PAGE.selection().count(t)"\n'
            '            page.evaluate(TICK_ONE, plan["elsewhere"])\n'
            '            page.wait_for_timeout(300)\n'
            '            go(tid)\n'
            '            t["before_clear"] = [page.evaluate(held, tid), page.evaluate(others, plan["elsewhere"])]\n',
        ),
        (
            '            page.click(sel(tid, \'[data-act="clear-triage"]\'))\n',
            '            menu(tid, "clear-triage")\n',
        ),
        (
            '                              "others": page.evaluate(others, tid), "state": state(tid),\n'
            '                              "off": page.is_disabled(sel(tid, \'[data-act="clear-triage"]\'))}\n'
            '            # what is saved: the first row included with a tier, the second excluded\n',
            '                              "others": page.evaluate(others, plan["elsewhere"]), "state": state(tid),\n'
            '                              "off": page.is_disabled(sel(tid, \'[data-act="clear-triage"]\'))}\n'
            '            page.evaluate(TICK_ONE, plan["elsewhere"])     # its box once more: out again\n'
            '            page.wait_for_timeout(200)\n'
            '\n'
            '        # The browsers stand on one tab, and "Clear all triage" clears the tab:\n'
            '        # what is saved is chosen after it was pressed on the last of them.\n'
            '        for mine in plan["browsers"]:\n'
            '            tid, (a, b) = mine["id"], mine["rows"][:2]\n'
            '            t = seen["tables"][tid]["triage"]\n'
            '            go(tid)\n'
            '            page.wait_for_selector(sel(tid, "tr.vb-card"))\n'
            '            to_row(tid, 0)\n'
            '            # what is saved: the first row included with a tier, the second excluded\n',
        ),
        (
            '        for mine in plan["browsers"]:\n'
            '            go(mine["tab"])\n'
            '            page.wait_for_selector(sel(mine["id"], "tr.vb-card"))\n',
            '        for mine in plan["browsers"]:\n'
            '            go(mine["id"])\n'
            '            page.wait_for_selector(sel(mine["id"], "tr.vb-card"))\n',
        ),
        (
            '        changed = "(a) => document.querySelector(a.q) && document.querySelector(a.q).textContent !== a.was"\n',
            '        changed = "(a) => document.querySelector(a.q) && document.querySelector(a.q).title !== a.was"\n',
        ),
        (
            '            return {"q": counter, "was": page.inner_text(counter)}\n',
            '            return {"q": counter, "was": page.get_attribute(counter, "title")}\n',
        ),
        (
            '        page.wait_for_function("(id) => window.REPORT_PAGE && window.REPORT_PAGE.frames[id] "\n'
            '                               "&& window.REPORT_PAGE.frames[id].ready", arg=tid, timeout=120000)\n'
            '        times["the page opened, the table ready"] = round(time.perf_counter() - started, 3)\n',
            '        page.wait_for_function("() => window.REPORT_PAGE && window.REPORT_PAGE.selection()", timeout=120000)\n'
            '        times["the page opened"] = round(time.perf_counter() - started, 3)\n',
        ),
        (
            '        timed("the tab opened", lambda: page.click(f\'.nav-link[data-tab="{mine["tab"]}"]\'),\n',
            '        timed("the tab opened", lambda: go(tid),\n',
        ),
        (
            '              sort_said, {"q": sel(tid, \'.rt-inforce[data-part="sort"]\'), "text": mine["sort"][1]})\n',
            '              sort_said, {"q": f\'[data-inforce="{tid}"] .rt-inforce[data-part="sort"]\', "text": mine["sort"][1]})\n',
        ),
        (
            '                        if s["sort"] and s["sort"] != big["default_sort"] and s["sort"][0].get("dir") == "desc")\n'
            '        plan["large"] = {"id": big["id"], "tab": big["tab"], "tick": big_tick["name"],\n',
            '                        if s["sort"] and s["sort"] != big["default_sort"] and s["sort"][0].get("dir") == "desc")\n'
            '        plan["elsewhere"] = next(t["id"] for t in manifest["tables"] if t["status"] == "built" and t["default_rows"]\n'
            '                                 and (t.get("form") or {}).get("shape") != "browser"\n'
            '                                 and t["tab"] not in {b["tab"] for b in shown})\n'
            '        plan["introductions"] = [t["id"] for t in manifest["tables"] if t["status"] == "built"]\n'
            '        plan["large"] = {"id": big["id"], "tab": big["tab"], "tick": big_tick["name"],\n',
        ),
        (
            '                  and got["start"]["excluded"] == filled(labels["excluded_count"], {"n": 0})\n',
            '                  and got["start"]["excluded"] == ""\n',
        ),
        (
            '            base = int(re.search(r"\\((\\d+) included\\)", t["base"]).group(1))\n',
            '            base = included_in(t["base"])\n',
        ),
        (
            '                return text == f"Final report ({base + more} included)"\n',
            '                return included_in(text) == base + more\n',
        ),
        (
            '                  and t["excluded_included"]["state"]["excluded"] == filled(labels["excluded_count"], {"n": 0})\n',
            '                  and t["excluded_included"]["state"]["excluded"] == ""\n',
        ),
        (
            '                  and t["neither"]["state"]["excluded"] == filled(labels["excluded_count"], {"n": 0})\n',
            '                  and t["neither"]["state"]["excluded"] == ""\n',
        ),
        (
            '                  and one["state"]["excluded"] == filled(labels["excluded_count"], {"n": 0})\n',
            '                  and one["state"]["excluded"] == ""\n',
        ),
        (
            '            check(f"14 {tid}: what the other tabs hold stays", one["others"] == elsewhere,\n',
            '            check(f"14 {tid}: what the other tabs hold stays", one["others"] == elsewhere == 1,\n',
        ),
        (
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
            '              str(sorted(set(want) ^ set(folded))))\n',
            '        link = manifest["labels"]["how"]\n'
            '        wrong = [e["id"] for e in seen["introductions"]\n'
            '                 if (e["was"], e["now"], e["again"], e["link"]) != (True, False, True, link)]\n'
            '        check("what a table is and how it is read stands behind one link: closed at the start, opened and closed "\n'
            '              "by it", not wrong and len(seen["introductions"]) > 10, "; ".join(wrong))\n'
            '        about = {t["id"]: [t[k] for k in ("about", "how_to_read") if t.get(k)] for t in manifest["tables"]}\n'
            '        wrong = [e["id"] for e in seen["introductions"] if e["texts"] != about[e["id"]]]\n'
            '        check("behind it stand the words of the asset table", not wrong\n'
            '              and any(len(e["texts"]) == 2 for e in seen["introductions"]), "; ".join(wrong))\n',
        ),
        (
            '              seen["again_header"] == seen["header"] and f"({2 * len(shown)} included)" in seen["header"],\n',
            '              seen["again_header"] == seen["header"] and included_in(seen["header"]) == 2 * len(shown),\n',
        ),
        (
            '              "1 included" in got["included"][0] and got["included"][1].endswith("; 1 included"), str(got["included"]))\n',
            '              included_in(got["included"][0]) == 1 and got["included"][1].endswith("; 1 included"), str(got["included"]))\n',
        ),
    ],
    'tests/test_report_builder.py': [
        (
            '              re.findall(r\'<a class="nav-link" href="#tab=([a-z_]+)"\', page) == ["events", "notes"])\n',
            '              re.findall(r\'<a class="cr-tablink" href="#tab=([a-z_]+)"\', page) == ["events", "notes"])\n',
        ),
        (
            '                     \'<a class="nav-link" href="#tab=notes"\', \'<a class="nav-link" href="#tab=gone"\')),\n',
            '                     \'<a class="cr-tablink" href="#tab=notes"\', \'<a class="cr-tablink" href="#tab=gone"\')),\n',
        ),
        (
            '              done.returncode == 0 and f\'<h2>Events</h2>\\n      <p class="cr-empty cr-tab-absent">\'\n',
            '              done.returncode == 0 and f\'<h2 class="cr-hidden">Events</h2>\\n    <p class="cr-empty cr-tab-absent">\'\n',
        ),
    ],
    'tests/test_report_case_step.py': [
        (
            '    # services said of the rows, the tracks of a figure\n',
            '    # services said of the rows, the records the changes are read from\n',
        ),
        (
            '    for figure in cfg.figures:\n'
            '        read.update(track["kind"] for track in figure["tracks"])\n',
            '        read.update([form["changes_of"]["kind"]] if form["changes_of"] else [])\n',
        ),
        (
            '    read.update((drawings.SITES, drawings.BINS, drawings.KARYOTYPES))\n',
            '    read.update((drawings.SITES, drawings.BINS, drawings.KARYOTYPES, drawings.TWO_READ))\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            'Rows that are chosen, tables that follow, pictures and figures\n',
            'Rows that are chosen, tables that follow, pictures, and the parts of tabs\n',
        ),
        (
            ' 25. a figure                             is on a tab, beside no table of\n'
            '                                          its order; its tracks read kinds\n'
            '                                          that are drawn; what is drawn\n'
            '                                          over a track is a column of a\n'
            '                                          table of the report, coloured by\n'
            '                                          a column that has styles\n',
            ' 25. a tab                                has parts; every table, chart, view and\n'
            '                                           block stands in one of them and in\n'
            '                                           no other; a panel stands somewhere;\n'
            '                                           the cards of the case read listed\n'
            '                                           columns; a control has its place\n',
        ),
        (
            '    check("11 twelve tabs in their order",\n'
            '          [t["order"] for t in cfg.tabs] == list(range(1, 13)), str([t["id"] for t in cfg.tabs]))\n'
            '    check("11 one tab is first", [t["id"] for t in cfg.tabs if t["first"]] == ["overview"])\n',
            '    check("11 nine tabs in their order",\n'
            '          [t["order"] for t in cfg.tabs] == list(range(1, 10)), str([t["id"] for t in cfg.tabs]))\n'
            '    check("11 one tab is first", [t["id"] for t in cfg.tabs if t["first"]] == ["case"])\n',
        ),
        (
            '        check(f"{where}: on a tab", table["tab"] in tabs)\n'
            '        check(f"{where}: its kinds are tables of the inputs",\n'
            '              all(cfg.inputs[k]["use"] == ("page" if (cfg.forms.get(table["id"]) or {}).get("index_of") else "table")\n',
            '        check(f"{where}: on a tab", table["tab"] in tabs)\n'
            '        changes = (cfg.forms.get(table["id"]) or {}).get("changes_of")\n'
            '        check(f"{where}: its kinds are tables of the inputs",\n'
            '              all(cfg.inputs[k]["use"] == ("page" if (cfg.forms.get(table["id"]) or {}).get("index_of")\n'
            '                                           else "facts" if changes and k == changes["kind"] else "table")\n',
        ),
        (
            '                 ("report_columns.tsv", "junctions|germline_gene_sv\\tsv_type\\t", "no_such_table\\tsv_type\\t"),\n',
            '                 ("report_columns.tsv", "junctions\\tsv_type\\t", "no_such_table\\tsv_type\\t"),\n',
        ),
        (
            '                 ("report_tabs.tsv", "files\\t12\\t", "igv\\t12\\t"), "twice"),\n',
            '                 ("report_tabs.tsv", "files\\t9\\t", "quality\\t9\\t"), "twice"),\n',
        ),
        (
            '              follows["table"] in chosen_on and follows["column"] in table["key"], str(follows))\n',
            '              follows["table"] in chosen_on and (follows["column"] in table["key"] or form["changes_of"]), str(follows))\n',
        ),
        (
            '              follows["column"] in {c["column"] for c in cfg.columns[tid] if c["final"]})\n',
            '              follows["column"] in {c["column"] for c in cfg.columns[tid] if c["final"] or form["changes_of"]})\n',
        ),
        (
            '    check("25 the repository has a figure", len(cfg.figures) > 0)\n'
            '    for figure in cfg.figures:\n'
            '        fid = figure["id"]\n'
            '        orders = [t["order"] for t in cfg.tables if t["tab"] == figure["tab"]]\n'
            '        check(f"25 {fid}: no table of its tab has its order", figure["order"] not in orders,\n'
            '              f"{figure[\'order\']} {orders}")\n'
            '        check(f"25 {fid}: its tracks are in their order, each named once",\n'
            '              [t["order"] for t in figure["tracks"]] == sorted({t["order"] for t in figure["tracks"]}))\n'
            '        for track in figure["tracks"]:\n'
            '            where = f"25 {fid}.{track[\'id\']}"\n'
            '            check(f"{where}: it reads a kind that is drawn", cfg.inputs[track["kind"]]["use"] == "drawn",\n'
            '                  track["kind"])\n'
            '            over = track["overlay"]\n'
            '            if over:\n'
            '                names = {c["column"] for c in cfg.columns[over["table"]]}\n'
            '                needed = [over[k] for k in ("value", "chrom", "start", "end", "state")]\n'
            '                check(f"{where}: what is drawn over it reads listed columns of {over[\'table\']}",\n'
            '                      all(n in names for n in needed), str([n for n in needed if n not in names]))\n'
            '                check(f"{where}: the column that colours it has styles",\n'
            '                      over["state"] in cfg.styles.get(over["table"], {}), over["state"])\n'
            '                check(f"{where}: a mirrored line is drawn on a scale from 0 to 1",\n'
            '                      not over["mirror"] or (track["range"]["kind"] == "fixed"\n'
            '                                             and (track["range"]["low"], track["range"]["high"]) == (0, 1)))\n',
            '    # ---- 25: what stands on a tab\n'
            '    import overview\n'
            '    import tab_parts\n'
            '    blocks = overview.read(REPO / "assets", cfg)\n'
            '    parts = tab_parts.read(cfg, blocks)\n'
            '    placed = [name for part in parts for what, name in part["items"] if what != "panel"]\n'
            '    check("25 every table, chart, view and block stands in one part and in no other",\n'
            '          sorted(placed) == sorted([t["id"] for t in cfg.tables] + [c["id"] for c in cfg.charts] + [v["id"] for v in cfg.page_views]\n'
            '                                   + [b["id"] for b in blocks if b["shape"] != "facts"]), str(placed))\n'
            '    check("25 the parts of a tab are in their order, and every tab has one",\n'
            '          {p["tab"] for p in parts} == {t["id"] for t in cfg.tabs}\n'
            '          and all([p["order"] for p in parts if p["tab"] == t["id"]] == sorted({p["order"] for p in parts if p["tab"] == t["id"]})\n'
            '                  for t in cfg.tabs))\n'
            '    check("25 every panel stands somewhere", {n for p in parts for w, n in p["items"] if w == "panel"} == set(tab_parts.PANELS))\n'
            '    cards = tab_parts.read_cards(cfg)\n'
            '    listed = {t: {c["column"] for c in cols} for t, cols in cfg.columns.items()}\n'
            '    check("25 a card shows a table of findings with a tick, at most six rows, by listed columns",\n'
            '          bool(cards) and all(c["most"] == 6 and cfg.form_of(c["table"])["findings"] or c["table"].startswith("variants")\n'
            '                              for c in cards)\n'
            '          and all(x["column"] in listed[c["table"]] for c in cards for x in c["columns"]))\n'
            '    counted = {t["count"] for t in cfg.tabs if t["count"] != "none"}\n'
            '    check("25 what a tab counts is a table of the report", counted <= set(by_id), str(counted))\n'
            '    check("25 a control stands on the line or behind More filters, the show buttons on the line",\n'
            '          all(c["place"] in ("line", "more") and (c["kind"] != "show" or c["place"] == "line")\n'
            '              for f in cfg.forms.values() for c in f["controls"]))\n',
        ),
        (
            '        several = next(cells[0] for cells in detail_lines if "|" in cells[0])\n'
            '        fig = cfg.figures[0]\n'
            '        track = next(t for t in fig["tracks"] if t["overlay"])\n'
            '        range_cell = "{kind} {low:g} {high:g}".format(**track["range"])\n'
            '        line = lambda *cells: "\\t".join(str(c) for c in cells)\n',
            '        several = next(cells[0] for cells in detail_lines if "|" in cells[0])\n'
            '        line = lambda *cells: "\\t".join(str(c) for c in cells)\n',
        ),
        (
            '                ("a table whose name starts like the data of a figure",\n'
            '                 [("report_tables.tsv", line(follower, by_id[follower]["tab"]),\n'
            '                   line("figure_" + follower, by_id[follower]["tab"]))], "figure_"),\n'
            '                ("a figure on a tab that is not there",\n'
            '                 [("report_figures.tsv", line(fig["id"], fig["tab"], fig["order"]),\n'
            '                   line(fig["id"], "no_such_tab", fig["order"]))], "no_such_tab"),\n'
            '                ("a figure with the name of a table",\n'
            '                 [("report_figures.tsv", line(fig["id"], fig["tab"], fig["order"]),\n'
            '                   line(one, fig["tab"], fig["order"]))], "a table has that name"),\n'
            '                ("a track of a kind that is not one",\n'
            '                 [("report_figures.tsv", line(track["title"], track["kind"]), line(track["title"], "no_such_kind"))],\n'
            '                 "no_such_kind"),\n'
            '                ("a scale that is not one",\n'
            '                 [("report_figures.tsv", line(range_cell, track["overlay"]["table"] + "."),\n'
            '                   line("wide 0 1", track["overlay"]["table"] + "."))], "range is one of"),\n'
            '                ("a scale that does not rise",\n'
            '                 [("report_figures.tsv", line(range_cell, track["overlay"]["table"] + "."),\n'
            '                   line(track["range"]["kind"] + " 2 1", track["overlay"]["table"] + "."))], "two rising numbers"),\n'
            '                ("lines drawn from a table that is not there",\n'
            '                 [("report_figures.tsv", line(range_cell, track["overlay"]["table"] + "."),\n'
            '                   line(range_cell, "no_such_table."))], "of a table of"),\n'
            '                ("an interval with one end",\n'
            '                 [("report_figures.tsv", line("interval_low", "interval_high"), line("interval_low", "none"))],\n'
            '                 "low and high are given together"),\n'
            '                ("the rows of one figure with two titles",\n'
            '                 [("report_figures.tsv", line(fig["id"], fig["tab"], fig["order"], fig["title"]),\n'
            '                   line(fig["id"], fig["tab"], fig["order"], "Another title"))], "differ in"),\n',
            '                ("a control in a place that is not one",\n'
            '                 [("report_form_controls.tsv", line(follower, "min_sites", 2, "line"), line(follower, "min_sites", 2, "above"))],\n'
            '                 "place is one of"),\n'
            '                ("changes of a kind that is not one",\n'
            '                 [("report_forms.tsv", line("cn_changes", "changes_of", "cn_hypothesis_karyotype|"),\n'
            '                   line("cn_changes", "changes_of", "no_such_kind|"))], "changes_of is KIND|TABLE"),\n',
        ),
        (
            '                 [("report_form_controls.tsv", line(follower, "min_sites", 2, "box", "Min sites", "on_target_sites"),\n'
            '                   line(follower, "least_sites", 3, "steps", "Sites", "on_target_sites", "20|40", 20, "made up")\n'
            '                   + "\\n" + line(follower, "min_sites", 2, "box", "Min sites", "on_target_sites"))],\n',
            '                 [("report_form_controls.tsv", line(follower, "min_sites", 2, "line", "box", "Min sites", "on_target_sites"),\n'
            '                   line(follower, "least_sites", 3, "line", "steps", "Sites", "on_target_sites", "20|40", 20, "made up")\n'
            '                   + "\\n" + line(follower, "min_sites", 2, "line", "box", "Min sites", "on_target_sites"))],\n',
        ),
    ],
    'tests/test_report_inputs.py': [
        (
            ' 14. both tables                                    load; twelve tabs\n',
            ' 14. both tables                                    load; nine tabs\n',
        ),
        (
            '    check("14 twelve tabs, numbered from 1",\n'
            '          [t["order"] for t in tabs] == [str(n) for n in range(1, 13)],\n',
            '    check("14 nine tabs, numbered from 1",\n'
            '          [t["order"] for t in tabs] == [str(n) for n in range(1, 10)],\n',
        ),
        (
            '    # the list itself is the one table of that tab\n',
            '    # beside the list itself stands the index of the IGV pages of the case\n',
        ),
        (
            '    check("15 no kind that is read names the tab of the list, but the list itself",\n'
            '          wrong == the_list and len(the_list) == 1, str((wrong, the_list)))\n',
            '    check("15 no kind that is read names the tab of the list, but the list itself and the IGV pages",\n'
            '          set(the_list) <= set(wrong) and all(k in the_list or k.startswith("igv_") for k in wrong)\n'
            '          and [k for k in the_list if not k.startswith("igv_")] == ["published_files"], str((wrong, the_list)))\n',
        ),
    ],
    'tests/test_report_links.py': [
        (
            'of rows, and the figures drawn in the page (bin/report_builder).\n',
            'of rows, and the parts of a tab (bin/report_builder).\n',
        ),
        (
            '"parts" each guess is made of, a drawing of two of the guesses and two\n'
            'tracks of "marks". No patient data.\n',
            '"parts" each guess is made of, a part that belongs to every guess, and a\n'
            'drawing of two of the guesses. No patient data.\n',
        ),
        (
            '  6. a figure                             its tracks hold the values of\n'
            '                                          their source files; what is drawn\n'
            '                                          over them is named; the colours\n'
            '                                          are the styles of the table\n'
            '  7. a track whose file was not given     is "not run", and the page says so\n',
            '  6. the parts of the tab                 each table stands in its part, the\n'
            '                                          first part in view; a table in no\n'
            '                                          part, or in two, is refused\n'
            '  7. a file of a later kind not given     is "not run", and the page says so\n',
        ),
        (
            '  9. a starting row, a picture, a         each fails the check, which says\n'
            '     value of a track or a figure that    where\n'
            '     were changed after the build\n',
            '  9. a starting row, a picture or a       each fails the check, which says\n'
            '     part that were changed after the     where\n'
            '     build\n',
        ),
        (
            ' 14. an included row with a picture       carries the path of its picture\n',
            ' 14. an included row with a picture       names no picture: including a row\n'
            '                                          does not include what is drawn of it\n',
        ),
        (
            '                                          needs, the rows of another choice\n'
            '                                          and the picture; --strict fails on\n'
            '                                          rows of another choice\n',
            '                                          needs and the rows of another\n'
            '                                          choice, and no picture; --strict\n'
            '                                          fails on rows of another choice\n',
        ),
        (
            'import report_config  # noqa: E402\n'
            '\n',
            'import report_config  # noqa: E402\n'
            'import tab_parts  # noqa: E402\n'
            '\n',
        ),
        (
            'def write_assets(folder):\n',
            'def write_assets(folder, parts=None):\n',
        ),
        (
            '        ["marks", "case", "made/{id}.marks.tsv", "DRAW_GUESSES", "no", "drawn", "states"],\n'
            '        ["spans", "case", "made/{id}.spans.tsv", "DRAW_GUESSES", "no", "drawn", "states"],\n',
            '        ["marks", "case", "made/{id}.marks.tsv", "DRAW_GUESSES", "no", "table", "states"],\n',
        ),
        (
            '         "A table that follows nothing."]])\n',
            '         "A table that follows nothing."],\n'
            '        ["marks", "states", 5, "Marks", "marks", "chrom|pos", "none", "none", "none",\n'
            '         "What was measured."]])\n',
        ),
        (
            '        ["others", "name", 1, "Name", "yes", "yes", "none", "The name of the row."]])\n',
            '        ["others", "name", 1, "Name", "yes", "yes", "none", "The name of the row."],\n'
            '        ["marks", "chrom", 1, "Contig", "yes", "yes", "none", "Where the mark lies."],\n'
            '        ["marks", "pos", 2, "Place", "yes", "yes", "none", "Its place."]])\n',
        ),
        (
            '        ["parts", "follows", "guesses by source_label", "The parts of the chosen guess."]])\n',
            '        ["parts", "follows", "guesses by source_label or all", "The parts of the chosen guess, and those of every guess."]])\n',
        ),
        (
            '    tsv(folder / "report_figures.tsv", report_config.FIGURE_COLUMNS, [\n'
            '        ["tracks", "states", 2, "Marks and spans", "What was measured, and the chosen guess over it.",\n'
            '         "marks", 1, "Marks", "marks", "chrom", "pos", "none", "share", "none", "none",\n'
            '         "fixed 0 1", "parts.level mirror at chrom,start,end by state", "One mark per place."],\n'
            '        ["tracks", "states", 2, "Marks and spans", "What was measured, and the chosen guess over it.",\n'
            '         "spans", 2, "Spans", "spans", "chrom", "start", "end", "rate", "rate_low", "rate_high",\n'
            '         "from_zero 0.2 1", "parts.level at chrom,start,end by state", "One line per span."]])\n',
            '    tsv(folder / "report_tab_parts.tsv", tab_parts.COLUMNS, parts or [\n'
            '        ["states", "first", 1, "Guesses", "guesses|parts"], ["states", "second", 2, "The rest", "others|marks"]])\n',
        ),
        (
            '         "3": [["ctgA", "0", "900", "0.5", "same"]]}\n',
            '         "3": [["ctgA", "0", "900", "0.5", "same"]],\n'
            '         # the parts that belong to every guess\n'
            '         "all": [["ctgC", "0", "80", "0.5", "same"]]}\n',
        ),
        (
            '        [["ctgB", str(30 + 90 * n), f"{(n * 53 % 100) / 100:.2f}", str(9 + n)] for n in range(4)]\n'
            'SPAN_HEADER = ["chrom", "start", "end", "rate", "rate_low", "rate_high"]\n'
            'SPANS = [["ctgA", "0", "300", "0.10", "0.05", "0.16"], ["ctgA", "300", "900", "0.31", "0.22", "0.40"],\n'
            '         ["ctgB", "0", "400", "0.12", "0.07", "0.18"]]\n'
            '\n'
            '\n'
            'def write_case(root, taken="2", guesses=GUESSES, parts=PARTS, spans=True):\n',
            '        [["ctgB", str(30 + 90 * n), f"{(n * 53 % 100) / 100:.2f}", str(9 + n)] for n in range(4)]\n'
            '\n'
            'def write_case(root, taken="2", guesses=GUESSES, parts=PARTS, marks=True):\n',
        ),
        (
            '    table("marks", f"{CASE}.marks.tsv", MARK_HEADER, MARKS)\n'
            '    if spans:\n'
            '        table("spans", f"{CASE}.spans.tsv", SPAN_HEADER, SPANS)\n',
            '    if marks:\n'
            '        table("marks", f"{CASE}.marks.tsv", MARK_HEADER, MARKS)\n',
        ),
        (
            '              and parts["form"]["follows"] == {"table": "guesses", "column": "source_label"},\n',
            '              and parts["form"]["follows"] == {"table": "guesses", "column": "source_label", "every": "all"},\n',
        ),
        (
            '              == PNG_ONE + b"\\n")\n'
            '        figure = manifest["figures"][0]\n'
            '        marks, spans = figure["tracks"]\n'
            '        check("6 the figure is of its tab, built, with its tracks in their order",\n'
            '              (figure["id"], figure["tab"], figure["status"], figure["order"]) == ("tracks", "states", "built", 2)\n'
            '              and [t["id"] for t in figure["tracks"]] == ["marks", "spans"], str(figure)[:200])\n'
            '        check("6 the tab lists it beside its tables",\n'
            '              manifest["tabs"][0]["figures"] == ["tracks"]\n'
            '              and manifest["tabs"][0]["tables"] == ["guesses", "parts", "others"])\n'
            '        check("6 a track of points: its columns by what they are",\n'
            '              marks["roles"] == {"chrom": "chrom", "start": "pos", "end": None, "value": "share",\n'
            '                                 "low": None, "high": None}, str(marks["roles"]))\n'
            '        check("6 a track of spans with an interval",\n'
            '              spans["roles"] == {"chrom": "chrom", "start": "start", "end": "end", "value": "rate",\n'
            '                                 "low": "rate_low", "high": "rate_high"}, str(spans["roles"]))\n'
            '        held = base.column_store.read_columns(report / "data", marks["data"]["id"], marks["data"]["files"],\n'
            '                                              marks["data"]["rows"], ["chrom", "pos", "share"])\n'
            '        check("6 the values of a track are the cells of its source file, row for row",\n'
            '              marks["data"]["rows"] == len(MARKS)\n'
            '              and list(zip(held["chrom"], held["pos"], held["share"])) == [tuple(r[:3]) for r in MARKS])\n'
            '        check("6 only the columns that are drawn are carried",\n'
            '              sorted(marks["data"]["files"]) == ["chrom", "pos", "share"], str(sorted(marks["data"]["files"])))\n'
            '        check("6 what is drawn over a track: the column of the table, mirrored or not, and the column "\n'
            '              "that colours it",\n'
            '              marks["overlay"] == {"table": "parts", "value": "level", "mirror": True, "chrom": "chrom",\n'
            '                                   "start": "start", "end": "end", "state": "state"}\n'
            '              and spans["overlay"]["mirror"] is False, str(marks["overlay"]))\n'
            '        check("6 the scales as the table of figures gives them",\n'
            '              marks["range"] == {"kind": "fixed", "low": 0.0, "high": 1.0}\n'
            '              and spans["range"] == {"kind": "from_zero", "low": 0.2, "high": 1.0})\n'
            '        check("6 the colours are the styles of the column that names the state",\n'
            '              figure["styles"]["parts"]["state"]["down"]["style"] == "cool"\n'
            '              and figure["styles"]["parts"]["state"]["up"]["style"] == "strong", str(figure["styles"]))\n'
            '        page = (report / "index.html").read_text()\n'
            '        check("6 the page has the figure between the tables of its tab, in the order of the asset tables",\n'
            '              page.index(\'data-table="guesses"\') < page.index(\'data-figure="tracks"\')\n'
            '              < page.index(\'data-table="parts"\'))\n',
            '              == PNG_ONE + b"\\n")\n'
            '        page = (report / "index.html").read_text()\n'
            '        check("6 the manifest and the page have the parts of the tab with what stands in them",\n'
            '              [[p["id"], [i[1] for i in p["items"]]] for p in manifest["tabs"][0]["parts"]]\n'
            '              == [["first", ["guesses", "parts"]], ["second", ["others", "marks"]]]\n'
            '              and page.index(\'data-part="first">\') < page.index(\'data-table="guesses"\') < page.index(\'data-table="parts"\')\n'
            '              < page.index(\'data-part="second" hidden>\') < page.index(\'data-table="others"\') < page.index(\'data-table="marks"\'))\n'
            '        for name, rows, word in (\n'
            '                ("a table in no part", [["states", "first", 1, "Guesses", "guesses|parts|others"]], "in no part of a tab: marks"),\n'
            '                ("a table in two parts", [["states", "first", 1, "Guesses", "guesses|parts|marks"],\n'
            '                                          ["states", "second", 2, "The rest", "others|marks"]], "too"),\n'
            '                ("a panel that is not one", [["states", "first", 1, "Guesses", "guesses|parts|others|marks|panel:nothing"]], "a panel is one of")):\n'
            '            folder = tmp / ("parts_" + name.replace(" ", "_"))\n'
            '            write_assets(folder, rows)\n'
            '            done = base.build(inputs, folder, tmp / "refused" / name.replace(" ", "_") / CASE, CASE)\n'
            '            check(f"6 {name} is refused", done.returncode != 0 and word in done.stderr, done.stderr[-300:])\n',
        ),
        (
            '        check("8 the report as built passes its check", said.returncode == 0, said.stdout[-900:])\n'
            '        check("8 the check counts the tracks and the rows it held against their sources",\n'
            '              f"2 track(s) drawn, {len(MARKS) + len(SPANS)} rows equal their sources" in said.stdout,\n'
            '              said.stdout[-300:])\n'
            '\n'
            '        # ---- 2, 3, 7 --------------------------------------------------------\n'
            '        inputs_b = write_case(tmp / "case_b", taken=None, spans=False)\n',
            '        check("8 the report as built passes its check", said.returncode == 0, said.stdout[-900:])\n'
            '        # ---- 2, 3, 7 --------------------------------------------------------\n'
            '        inputs_b = write_case(tmp / "case_b", taken=None, marks=False)\n',
        ),
        (
            '            track = manifest_b["figures"][0]["tracks"][1]\n'
            '            check("7 a track whose file was not given is not run, with the reason",\n'
            '                  track["status"] == "not run" and "no file" in track["reason"], str(track)[:200])\n'
            '            check("7 the other track is drawn", manifest_b["figures"][0]["tracks"][0]["status"] == "built")\n',
            '            marks_b = base.table_of(manifest_b, "marks")\n'
            '            check("7 a table whose file was not given is not run, with the reason, and the page says so",\n'
            '                  marks_b["status"] == "not run" and "no file" in marks_b["reason"]\n'
            '                  and marks_b["reason"] in (report_b / "index.html").read_text(), str(marks_b)[:200])\n',
        ),
        (
            '        def value_changed(copy):\n'
            '            file = copy / "data" / marks["data"]["files"]["share"]\n'
            '            text = file.read_text()\n'
            '            assert MARKS[0][2] in text\n'
            '            file.write_text(text.replace(MARKS[0][2], "0.99", 1))\n'
            '\n'
            '        def scale_changed(copy):\n'
            '            base.change_manifest(copy, lambda m: m["figures"][0]["tracks"][0]["range"].update(high=2.0))\n'
            '\n'
            '        def figure_gone(copy):\n'
            '            base.change_manifest(copy, lambda m: m["figures"].clear())\n',
            '        def part_changed(copy):\n'
            '            base.change_manifest(copy, lambda m: m["tabs"][0]["parts"].pop())\n',
        ),
        (
            '                                   ("a value of a track", value_changed, "marks"),\n'
            '                                   ("the scale of a track", scale_changed, "tracks"),\n'
            '                                   ("the figure taken out of the manifest", figure_gone, "figure")):\n',
            '                                   ("a part of the tab taken out", part_changed, "parts of a tab")):\n',
        ),
        (
            '        of_two = [key("2", r) for r in PARTS["2"]]\n'
            '        asked = [\n',
            '        of_two = [key("2", r) for r in PARTS["2"]]\n'
            '        of_every = [key("all", r) for r in PARTS["all"]]\n'
            '        asked = [\n',
        ),
        (
            '            selection(manifest, {"parts": of_two}, chosen={"guesses": "9"}),\n'
            '        ]\n',
            '            selection(manifest, {"parts": of_two}, chosen={"guesses": "9"}),\n'
            '            selection(manifest, {"parts": of_one[:1] + of_every}, chosen={"guesses": "3"}),\n'
            '        ]\n',
        ),
        (
            '        none, two, one, with_picture, gone = models\n',
            '        none, two, one, with_picture, gone, every = models\n',
        ),
        (
            '        rows = with_picture["sections"][0]["rows"]\n'
            '        check("14 an included row with a picture carries its path in the report; one without, none",\n'
            '              [(r["key"], r["picture"]) for r in rows]\n'
            '              == [("2", f"pictures/guesses/{CASE}.g2.drawing.png"), ("3", None)], str(rows))\n'
            '        check("14 a table without pictures has no such cell",\n'
            '              all("picture" not in r for r in two["sections"][0]["rows"]))\n',
            '        check("13 a part that belongs to every guess is printed whatever is chosen, one of another guess is not",\n'
            '              [r["key"] for r in every["sections"][0]["rows"]] == of_every\n'
            '              and [n["key"] for n in every["not_chosen"]] == of_one[:1], str(every)[:300])\n'
            '        check("14 an included row whose table has pictures names none: including a row does not include what is "\n'
            '              "drawn of it", [r["key"] for r in with_picture["sections"][0]["rows"]] == ["2", "3"]\n'
            '              and "picture" not in json.dumps(with_picture), str(with_picture["sections"])[:300])\n',
        ),
        (
            '                                                 {"guesses": "2"}, {"guesses": "9"}],\n',
            '                                                 {"guesses": "2"}, {"guesses": "9"}, {"guesses": "3"}],\n',
        ),
        (
            '              and all(f"row {k} belongs to guess 2, not to guess 1" in text for k in of_two))\n'
            '        ran, text = render(1)\n',
            '              and all(f"row {k} belongs to guess 2, not to guess 1" in text for k in of_two))\n'
            '        (tmp / "other_chosen.json").write_text(json.dumps(selection(manifest, {"guesses": ["2"]}, chosen={"guesses": "1"})))\n'
            '        ran, text = render(1)\n',
        ),
        (
            '        check("17 the picture of an included row is carried in the page itself",\n'
            '              text.count("<figure") == 1 and "data:image/png;base64," in text\n'
            '              and "The drawing of the guess</figcaption>" in text and "pictures/guesses" not in text)\n',
            '        check("17 the final report holds no picture the reader did not include, of the chosen row or of an "\n'
            '              "included one", ran.returncode == 0 and "<figure" not in text and "image/png" not in text\n'
            '              and "pictures/guesses" not in text)\n'
            '        ran, text = render(0, "--selection", tmp / "other_chosen.json")\n'
            '        check("17 nor under another choice", "<figure" not in text and "image/png" not in text)\n',
        ),
    ],
    'tests/test_report_overview.py': [
        (
            'The Overview, the index of IGV pages and the links to published files, in the\n'
            'report of a case. The report\n'
            'is the constructed example (tests/constructed_case/constructed_case.zip): a\n'
            'made up report that no patient ever was.\n',
            'The blocks of figures, the index of IGV pages and the links to published\n'
            'files, in the report of a case. The report is the constructed example\n'
            '(tests/constructed_case/constructed_case.zip): a made up report that no\n'
            'patient ever was.\n',
        ),
        (
            'The asset table of the Overview (assets/report_overview.tsv)\n',
            'The asset table of the blocks (assets/report_tab_blocks.tsv)\n',
        ),
        (
            '   1. the table of the repository            loads; every tab with a table is\n'
            '                                             in the block of tabs\n',
            '   1. the table of the repository            loads, with a line of quality\n'
            '                                             figures, lines, cards, rows, and\n'
            '                                             the rows of every tab\n',
        ),
        (
            '   3. every figure of the Overview           is what the published files say,\n',
            '   3. every figure of the blocks             is what the published files say,\n',
        ),
        (
            '   4. a run whose commit is not known        the Overview says so, drawn as\n',
            '   4. a run whose commit is not known        the block says so, drawn as\n',
        ),
        (
            '   8. a figure of the Overview changed       fails\n',
            '   8. a figure of a block changed            fails\n',
        ),
        (
            '   9. every link of the Overview             opens the tab that holds what it\n',
            '   9. every link of a block                  opens the tab that holds what it\n',
        ),
        (
            '  10. another hypothesis is chosen           the lines of the Overview are\n'
            '                                             those of that hypothesis\n'
            '  11. a row is included                      the Overview counts it on its tab\n',
            '  10. another hypothesis is chosen           the card of the genome states the\n'
            '                                             karyotype and purity of that one\n'
            '  11. a row is included                      the rows of each tab count it\n',
        ),
        (
            '  13. the tab                                fits a window of 1500 by 1080; no\n'
            '                                             error, and nothing from outside\n',
            '  13. the page                               no error, and nothing from outside\n',
        ),
        (
            '    state = """() => ({ chosen: Array.from(document.querySelectorAll(\'[data-chosen-column]\')).map(n => [n.getAttribute(\'data-chosen-column\'), n.textContent]),\n',
            '    state = """() => ({ karyotype: Array.from(document.querySelectorAll(\'.cr-tab[data-tab="case"] [data-panel="genome"] .cr-karyotype, .cr-tab[data-tab="case"] [data-panel="genome"] .cr-line strong\')).map(n => n.textContent),\n',
        ),
        (
            '        page.goto(f"file://{report}/index.html#tab=overview")\n'
            '        page.wait_for_selector(".ov-block")\n'
            '        page.wait_for_timeout(500)\n'
            '        seen["height"] = page.evaluate("() => document.documentElement.scrollHeight")\n',
            '        page.goto(f"file://{report}/index.html#tab=case")\n'
            '        page.wait_for_selector(\'.cr-tab[data-tab="case"] [data-panel="genome"] .cr-karyotype\')\n',
        ),
        (
            '        count = page.locator("#overview [data-goto]").count()\n'
            '        for n in range(count):\n'
            '            page.evaluate("() => window.REPORT_PAGE.showTab(\'overview\')")\n'
            '            link = page.locator("#overview [data-goto]").nth(n)\n',
            '        links = page.evaluate("""() => Array.from(document.querySelectorAll(\'.ov [data-goto]\')).map(n =>\n'
            '            [n.closest(\'.cr-tab\').dataset.tab, n.closest(\'.cr-part\').dataset.part])""")\n'
            '        for n, (tab, part) in enumerate(links):\n'
            '            page.evaluate("([t, p]) => window.REPORT_PAGE.showTab(t, p)", [tab, part])\n'
            '            link = page.locator(".ov [data-goto]").nth(n)\n',
        ),
        (
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'copy_number\')")\n'
            '        radios = page.locator(\'.rt[data-table="cn_hypotheses"] input.rt-radio\')\n'
            '        radios.nth(1).click()\n',
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'copy_number\', \'hypotheses\')")\n'
            '        page.locator(\'.rt[data-table="cn_hypotheses"] input.rt-radio\').nth(1).click()\n',
        ),
        (
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'igv\')")\n'
            '        page.wait_for_selector(\'.rt[data-table="igv_index"] tbody tr[data-key]\')\n'
            '        page.locator(\'.rt[data-table="igv_index"] tbody td.rt-include input\').nth(1).check()\n'
            '        href = page.locator(\'.rt[data-table="igv_index"] tbody a\').nth(1).get_attribute("href")\n'
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'files\')")\n',
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'files\', \'igv\')")\n'
            '        page.wait_for_selector(\'.rt[data-table="igv_index"] tbody tr[data-key]\')\n'
            '        href = page.locator(\'.rt[data-table="igv_index"] tbody a\').nth(1).get_attribute("href")\n'
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'files\', \'files\')")\n',
        ),
        (
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'overview\')")\n'
            '        page.wait_for_timeout(300)\n',
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'germline\')")\n'
            '        page.locator(\'.rt[data-table="germline_candidates"] tbody .rt-include input\').nth(1).check()\n'
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'case\')")\n'
            '        page.wait_for_timeout(500)\n',
        ),
        (
            '    check("1 it has lines, rows and the tabs", {"lines", "rows", "tabs"} <= kinds, kinds)\n'
            '    head = (REPO / "assets" / overview.FILE).read_text().splitlines()\n',
            '    check("1 it has every shape", kinds == set(overview.SHAPES), kinds)\n'
            '    head = (REPO / "assets" / overview.TAB_FILE).read_text().splitlines()\n',
        ),
        (
            '        (assets / overview.FILE).write_text("\\n".join(lines) + "\\n")\n',
            '        (assets / overview.TAB_FILE).write_text("\\n".join(lines) + "\\n")\n',
        ),
        (
            '        blocks = {b["id"]: b for b in manifest["overview"]}\n'
            '        items = {(b["id"], i["id"]): i for b in manifest["overview"] for i in b["items"]}\n',
            '        blocks = {b["id"]: b for b in manifest["tab_blocks"]}\n'
            '        items = {(b["id"], i["id"]): i for b in manifest["tab_blocks"] for i in b["items"]}\n',
        ),
        (
            '                ("quality", "sex"): sex["sex"], ("quality", "sex_depth"): sex["sex_from_depth"],\n'
            '                ("quality", "enrichment"): status["depth_check"],\n'
            '                ("quality", "not_assessed"): str(len(one("t2t/qc/*/*.not_assessed.tsv"))),\n'
            '                ("depth", "line"): reads["in_one_line"], ("quality", "below"): reads["regions_below_threshold"],\n'
            '                ("checks", "failed"): str(len(failed)), ("checks", "which"): ", ".join(failed) or "none",\n'
            '                ("checks", "passed"): str(sum(r["status"] == "passed" for r in checks)),\n'
            '                ("checks", "commit"): commit, ("checks", "builder"): manifest["builder"]}.items():\n',
            '                ("qc_sample", "sex"): sex["sex"], ("qc_sample", "sex_depth"): sex["sex_from_depth"],\n'
            '                ("qc_sample", "enrichment"): status["depth_check"], ("case_facts", "sex"): sex["sex"],\n'
            '                ("quality_line", "not_assessed"): str(len(one("t2t/qc/*/*.not_assessed.tsv"))),\n'
            '                ("quality_line", "below"): reads["regions_below_threshold"],\n'
            '                ("quality_line", "median_depth"): reads["median_depth_per_base"],\n'
            '                ("quality_line", "share_at_15"): reads["share_at_15"],\n'
            '                ("quality_line", "fragment_median"): reads["fragment_median"],\n'
            '                ("quality_line", "fragment_n50"): reads["fragment_n50"],\n'
            '                ("quality_line", "quality"): reads["median_read_quality"],\n'
            '                ("quality_line", "passed"): str(sum(r["status"] == "passed" for r in checks)),\n'
            '                ("qc_run", "failed"): str(len(failed)), ("qc_run", "which"): ", ".join(failed) or "none",\n'
            '                ("qc_run", "passed"): str(sum(r["status"] == "passed" for r in checks)),\n'
            '                ("qc_run", "commit"): commit, ("qc_run", "builder"): manifest["builder"]}.items():\n',
        ),
        (
            '        sheet = [[r["item"], r["value"]] for r in one("pipeline_info/cases/*/*.sample_sheet.tsv")\n'
            '                 if r["value"] != "not stated"]\n'
            '        check("3 the sample sheet: what it states and no more", blocks["sheet"]["items"][0]["rows"] == sheet)\n'
            '        events = cells("rearrangement_events")\n'
            '        first = blocks["events"]["items"][0]\n'
            '        start = [n for n, v in enumerate(events["default_view"]) if v == "yes"]\n'
            '        check("3 the events are those of the default view",\n'
            '              sorted(first["rows"]) == sorted([events[c][n] for c in first["columns"]] for n in start)\n'
            '              and len(start) > 0, first["rows"])\n'
            '        chosen = items[("copy_number", "iscn_k")]["value"]\n',
            '        check("3 a check that failed stands at the head of the tab of the case, and no other check",\n'
            '              [r[0] for r in blocks["raised"]["items"][0]["rows"]] == failed and len(failed) > 0)\n',
        ),
        (
            '        check("3 the lines of the chosen hypothesis, and of each that can be chosen",\n'
            '              chosen["texts"] == dict(zip(hypotheses["hypothesis"], hypotheses["iscn_karyotype"]))\n'
            '              and chosen["text"] == chosen["texts"][by_id["cn_hypotheses"]["choice"]["start"]])\n'
            '        said = {t["tab"]: t["tables"] for t in blocks["tabs"]["items"][0]["tabs"]}\n',
            '        said = {t["tab"]: t["tables"] for t in blocks["rows_of_tabs"]["items"][0]["tabs"]}\n',
        ),
        (
            '              set(said) == {t["tab"] for t in manifest["tables"]} and\n',
            '              set(said) == {t["tab"] for t in manifest["tables"]} - {"quality", "files"} and\n',
        ),
        (
            '              "pipeline_commit" in failed and items[("checks", "commit")]["under"]["text"] == "failed"\n'
            '              and items[("checks", "commit")]["style"] == "strong" and items[("checks", "failed")]["style"] == "strong")\n',
            '              "pipeline_commit" in failed and items[("qc_run", "commit")]["under"]["text"] == "failed"\n'
            '              and items[("qc_run", "commit")]["style"] == "strong" and items[("qc_run", "failed")]["style"] == "strong")\n',
        ),
        (
            '        # ---- 7, 8 --------------------------------------------------------------------\n'
            '        def checked(target):\n'
            '            rules = [part for file in sorted((top / "rules").iterdir()) for part in ("--rule-file", {\n'
            '                "constructed_panel_copy_number_intervals.bed": "hg38", "constructed_panel_pgx_genes_hg38.bed":\n'
            '                "pgx_genes_hg38"}.get(file.name, file.stem) + f"=rules/{file.name}")]\n',
            '        # ---- 7, 8 --------------------------------------------------------------------\n'
            '        sys.path.insert(0, str(REPO / "tools"))\n'
            '        import make_report_example\n'
            '\n'
            '        def checked(target):\n'
            '            rules = make_report_example.rule_file_arguments()\n',
        ),
        (
            '        for block in held["overview"]:\n',
            '        for block in held["tab_blocks"]:\n',
        ),
        (
            '                if (block["id"], item["id"]) == ("checks", "failed"):\n',
            '                if (block["id"], item["id"]) == ("qc_run", "failed"):\n',
        ),
        (
            '        check("8 a figure of the Overview that the tables do not say fails",\n'
            '              done.returncode != 0 and "overview" in done.stdout + done.stderr, done.stdout[-500:])\n',
            '        check("8 a figure of a block that the tables do not say fails",\n'
            '              done.returncode != 0 and "blocks of a tab" in done.stdout + done.stderr, done.stdout[-500:])\n',
        ),
        (
            '                check("9 every link of the Overview opens its tab", len(seen["links"]) >= len(items)\n',
            '                check("9 every link of a block opens its tab", len(seen["links"]) >= 14\n',
        ),
        (
            '                check("10 the lines are those of the hypothesis chosen",\n'
            '                      key != chosen["text"] and len(seen["after"]["chosen"]) >= 5 and\n'
            '                      all(text == hypotheses[column][n] for column, text in seen["after"]["chosen"]) and\n'
            '                      seen["after"]["chosen"] != seen["start"]["chosen"], seen["after"]["chosen"])\n',
            '                check("10 the card of the genome states the hypothesis chosen",\n'
            '                      key != by_id["cn_hypotheses"]["choice"]["start"]\n'
            '                      and seen["after"]["karyotype"] == [hypotheses[c][n] for c in ("iscn_karyotype", "purity", "ploidy")]\n'
            '                      and seen["after"]["karyotype"] != seen["start"]["karyotype"], (seen["start"], seen["after"]))\n',
        ),
        (
            '                      dict(seen["start"]["included"])["igv"] == "0" and dict(seen["after"]["included"])["igv"] == "1"\n'
            '                      and dict(seen["after"]["included"])["files"] == "0", seen["after"]["included"])\n',
            '                      dict(seen["start"]["included"])["germline"] == "0" and dict(seen["after"]["included"])["germline"] == "1"\n'
            '                      and dict(seen["after"]["included"])["methylation"] == "0", seen["after"]["included"])\n',
        ),
        (
            '                    for text, href in seen["files"]), seen["files"][:3])\n'
            '                check("13 the tab fits one screen", seen["height"] <= 1080, seen["height"])\n'
            '                check("13 no error, and nothing from outside", not seen["errors"] and not seen["outside"],\n',
            '                    for text, href in seen["files"]), seen["files"][:3])\n'
            '                check("13 no error, and nothing from outside", not seen["errors"] and not seen["outside"],\n',
        ),
    ],
    'tests/test_report_page_views.py': [
        (
            '                                          a name no table and no figure has,\n',
            '                                          a name no table has,\n',
        ),
        (
            '        taken = {t["id"] for t in cfg.tables} | {f["id"] for f in cfg.figures}\n',
            '        taken = {t["id"] for t in cfg.tables}\n',
        ),
        (
            '            check(f"1 {vid}: on a tab, under a name no table and no figure has",\n',
            '            check(f"1 {vid}: on a tab, under a name no table has",\n',
        ),
        (
            '            orders = [t["order"] for t in cfg.tables if t["tab"] == view["tab"]] \\\n'
            '                + [f["order"] for f in cfg.figures if f["tab"] == view["tab"]]\n'
            '            check(f"1 {vid}: no table and no figure of its tab has its order",\n',
            '            orders = [t["order"] for t in cfg.tables if t["tab"] == view["tab"]]\n'
            '            check(f"1 {vid}: no table of its tab has its order",\n',
        ),
        (
            '                 "a table or a figure has that name"),\n',
            '                 "a table has that name"),\n',
        ),
    ],
    'tests/test_report_pictures.py': [
        (
            '        want += ["final_report.png", "igv_page.png"]\n',
            '        want += ["copy_number_chromosome.png", "copy_number_gene.png", "copy_number_region.png"]\n'
            '        sys.path.insert(0, str(TOOL.parent))\n'
            '        import report_pictures\n'
            '        events = [name for name, _key, _shows in report_pictures.events_of(report_pictures.zip_drawings())]\n'
            '        check("2. one picture of every kind of event: between two chromosomes and inside one, a deletion, a "\n'
            '              "duplication, an inversion, an insertion, at an element, with a reciprocal junction, not settled",\n'
            '              all(any(part in name for name in events) for part in (\n'
            '                  "between", "within", "deletion", "duplication", "inversion", "insertion", "element", "reciprocal",\n'
            '                  "not_settled", "more_than_two")), str(events))\n'
            '        want += events + ["final_report.png", "igv_page.png"]\n',
        ),
        (
            '              "the final report and an IGV page",\n',
            '              "the levels under the genome, the final report and an IGV page",\n',
        ),
    ],
    'tests/test_report_quality_tab.py': [
        (
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'quality_control\')")\n'
            '        page.wait_for_selector("#chart-qc_quality svg")\n',
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'quality\')")\n'
            '        page.wait_for_selector("#chart-qc_quality .ch svg")\n',
        ),
        (
            '        seen["order"] = page.evaluate("""() => Array.from(document.querySelector(\'section.cr-tab[data-tab="quality_control"]\').children)\n'
            '            .filter(n => n.id).map(n => n.id)""")\n',
            '        seen["order"] = page.evaluate("""() => Array.from(document.querySelectorAll(\'section.cr-tab[data-tab="quality"] > .cr-part\')).map(p =>\n'
            '            [p.dataset.part, Array.from(p.children).filter(n => n.id).map(n => n.id)])""")\n',
        ),
        (
            '        seen["folded"] = page.evaluate("() => { const d = document.querySelector(\'#table-pipeline_checks details.cr-folded\'); return [d.open, d.querySelector(\'summary\').innerText]; }")\n'
            '        page.click("#table-pipeline_checks .cr-unfold")\n',
            '        seen["folded"] = page.evaluate("() => { const d = document.querySelector(\'#table-pipeline_checks details.cr-folded\'); return [d.open, d.querySelector(\'summary\').innerText]; }")\n'
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'quality\', \'run\')")\n'
            '        page.click("#table-pipeline_checks .cr-unfold")\n',
        ),
        (
            '        page.click("#table-pipeline_checks .cr-unfold")\n'
            '        seen["regions"] = page.evaluate(REGIONS)\n',
            '        page.click("#table-pipeline_checks .cr-unfold")\n'
            '        page.evaluate("() => window.REPORT_PAGE.showTab(\'quality\', \'figures\')")\n'
            '        page.wait_for_timeout(200)\n'
            '        seen["regions"] = page.evaluate(REGIONS)\n',
        ),
        (
            '        page.click(\'.rt[data-table="qc_region_depth"] [data-fill="max_depth"] [data-value="15"]\')\n',
            '        page.fill(\'.rt[data-table="qc_region_depth"] [data-control="max_depth"]\', "15")\n',
        ),
        (
            '        seen["graphics"] = page.evaluate("""() => { const t = document.querySelector(\'section.cr-tab[data-tab="quality_control"]\');\n',
            '        seen["graphics"] = page.evaluate("""() => { const t = document.querySelector(\'section.cr-tab[data-tab="quality"]\');\n',
        ),
        (
            '        # another hypothesis\n'
            '        page.evaluate("() => window.REPORT_PAGE.choose(\'cn_hypotheses\', window.REPORT_PAGE.tables.cn_hypotheses.column(\'hypothesis\').cell(2))")\n',
            '        # another hypothesis\n'
            '        page.evaluate("() => window.REPORT_PAGE.frameOf(\'gene_regions\')")\n'
            '        page.wait_for_timeout(300)\n'
            '        page.evaluate("() => window.REPORT_PAGE.choose(\'cn_hypotheses\', window.REPORT_PAGE.tables.cn_hypotheses.column(\'hypothesis\').cell(2))")\n',
        ),
        (
            '        seen["paper"] = page.evaluate("""() => [Array.from(document.querySelectorAll(\'section.cr-tab[data-tab="quality_control"] .ch svg[role="img"]\')).map(s => s.getBoundingClientRect().width),\n'
            '            getComputedStyle(document.querySelector(\'.cr-sidebar\') || document.querySelector(\'.cr-header\')).display, document.querySelector(\'#chart-qc_regions\').offsetHeight > 0, document.documentElement.scrollWidth]""")\n',
            '        seen["paper"] = page.evaluate("""() => [Array.from(document.querySelectorAll(\'section.cr-tab[data-tab="quality"] .ch svg[role="img"]\')).map(s => s.getBoundingClientRect().width),\n'
            '            getComputedStyle(document.querySelector(\'.cr-header\')).display, document.querySelector(\'#chart-qc_regions\').offsetHeight > 0, document.documentElement.scrollWidth]""")\n',
        ),
        (
            '          len(cfg.charts) == 4 and {c["tab"] for c in cfg.charts} == {"quality_control"})\n',
            '          len(cfg.charts) == 4 and {c["tab"] for c in cfg.charts} == {"quality"})\n',
        ),
        (
            '        check("2 the Overview and the final report carry the line",\n'
            '              any(i.get("value", {}).get("text") == line for b in manifest["overview"] for i in b["items"])\n'
            '              and any(i["text"] == line for i in manifest["final"]["sample"]))\n',
            '        quality_line = {i["id"]: i["value"]["text"] for b in manifest["tab_blocks"] if b["id"] == "quality_line" for i in b["items"]}\n'
            '        check("2 the tab of the case carries the figures on one line, the final report the published line",\n'
            '              all(quality_line[k] == figures[v] for k, v in dict(\n'
            '                  median_depth="median_depth_per_base", share_at_15="share_at_15", fragment_median="fragment_median",\n'
            '                  fragment_n50="fragment_n50", quality="median_read_quality", below="regions_below_threshold").items())\n'
            '              and any(i["text"] == line for i in manifest["final"]["sample"]), quality_line)\n',
        ),
        (
            '        names = {"constructed_panel_copy_number_intervals.bed": "hg38", "constructed_panel_pgx_genes_hg38.bed": "pgx_genes_hg38"}\n'
            '        rules = [p for f in sorted((top / "rules").iterdir()) for p in ("--rule-file", f"{names.get(f.name, f.stem)}=rules/{f.name}")]\n',
            '        sys.path.insert(0, str(REPO / "tools"))\n'
            '        import make_report_example\n'
            '        rules = make_report_example.rule_file_arguments()\n',
        ),
        (
            '        order = seen["order"]\n'
            '        wanted = ["block-qc_raised", "block-qc_cards", "chart-qc_regions", "chart-qc_depth", "chart-qc_lengths", "chart-qc_quality",\n'
            '                  "table-qc_region_depth", "table-enrichment_status", "table-sample_sex", "table-xy_window", "table-software_versions",\n'
            '                  "table-panel_consistency", "table-code_symbols", "table-pipeline_checks"]\n'
            '        check("4 the order of the tab", [x for x in order if x in wanted] == wanted and order[-1] == wanted[-1], order)\n',
            '        order = dict(seen["order"])\n'
            '        check("4 the first part of the tab: what failed, the cards, the charts, the depth of each region",\n'
            '              seen["order"][0][0] == "figures" and order["figures"] == [\n'
            '                  "block-qc_raised", "block-qc_cards", "chart-qc_regions", "chart-qc_depth", "chart-qc_lengths",\n'
            '                  "chart-qc_quality", "block-qc_way", "table-qc_region_depth"], order["figures"])\n'
            '        check("4 the other parts: enrichment and sex, then the run with its versions, gates and checks",\n'
            '              order["enrichment"][0] == "table-enrichment_status" and {"table-sample_sex", "table-xy_window"} <= set(order["enrichment"])\n'
            '              and order["run"][-4:] == ["table-software_versions", "table-panel_consistency", "table-code_symbols", "table-pipeline_checks"]\n'
            '              and "table-sample_sheet" in order["run"], order)\n',
        ),
    ],
    'tests/test_report_service_blocks.py': [
        (
            '    tsv(folder / "report_value_styles.tsv", report_config.STYLE_COLUMNS, [])\n'
            '    tsv(folder / "report_figures.tsv", report_config.FIGURE_COLUMNS, [])\n'
            '    tables(folder, blocks, values)\n',
            '    tsv(folder / "report_value_styles.tsv", report_config.STYLE_COLUMNS, [])\n'
            '    tables(folder, blocks, values)\n',
        ),
    ],
    'tests/test_report_triage.py': [
        (
            '        def opened():\n'
            '            page.evaluate("() => document.querySelectorAll(\'details[data-folded]\').forEach(d => { d.open = true; })")\n',
            '        def opened(tid):\n'
            '            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", tid)\n',
        ),
        (
            '\n'
            '        opened()\n'
            '        seen["empty"] = final()\n',
            '\n'
            '        seen["empty"] = final()\n',
        ),
        (
            '            page.evaluate("(tab) => window.REPORT_PAGE.showTab(tab)", table["tab"])\n',
            '            opened(tid)\n',
        ),
        (
            '        fields = page.locator("[data-interpretation-of]")\n',
            '        fields = page.locator("#final-body [data-interpretation-of]")\n',
        ),
        (
            '        page.wait_for_function("() => window.REPORT_PAGE")\n'
            '        opened()\n'
            '        seen["cleared"] = final()\n',
            '        page.wait_for_function("() => window.REPORT_PAGE")\n'
            '        seen["cleared"] = final()\n',
        ),
        (
            '        page.evaluate("(tab) => window.REPORT_PAGE.showTab(tab)", tab["tab"])\n',
            '        opened(tab["id"])\n'
            '        page.locator(f\'.rt[data-table="{tab["id"]}"] .cr-menu > summary\').click()\n',
        ),
        (
            '              sorted(set(found) - {"outside_classifiers"}) == sorted(FINDINGS), set(found) ^ set(FINDINGS))\n',
            '              sorted(set(found) - {"outside_classifiers", "cn_changes"}) == sorted(FINDINGS), set(found) ^ set(FINDINGS))\n',
        ),
    ],
    'tests/test_report_variant_browser.py': [
        (
            '                cells = next(ln for ln in lines if ln.split("\\t")[3:4] == ["ticks"]).split("\\t")\n'
            '                cells[0], cells[1], cells[5] = table, "made_up", cfg.columns[table][0]["column"]\n',
            '                cells = next(ln for ln in lines if ln.split("\\t")[4:5] == ["ticks"]).split("\\t")\n'
            '                cells[0], cells[1], cells[6] = table, "made_up", cfg.columns[table][0]["column"]\n',
        ),
        (
            '                        cells[7] = text\n',
            '                        cells[8] = text\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '    sites = sim.on_target_rows(bins, cn, minor, male, CN_PURITY, CN_SEED + 2, per_window=70)\n'
            '    columns = list(sites[0])\n',
            '    sites = sim.on_target_rows(bins, cn, minor, male, CN_PURITY, CN_SEED + 2, per_window=70)\n'
            '    # Three sites in every other exon of two of the made-up genes, so that the\n'
            '    # drawing of a gene has sites; each reads as both parents in equal number.\n'
            '    for gene in ("GENE13", "GENE14"):\n'
            '        chrom = CHROMOSOME_GENES[gene][0]\n'
            '        for n, (start, end) in enumerate(made_exons(gene, "hg38")[::2]):\n'
            '            for k in range(3):\n'
            '                alternate = 14 + (n * 7 + k * 5) % 13\n'
            '                sites.append(dict(sites[0], chrom=chrom, pos=start + 20 + 30 * k, window=gene, arm="q",\n'
            '                                  ref_reads=40 - alternate, alt_reads=alternate))\n'
            '    order = {c: n for n, c in enumerate(dict.fromkeys(bins["chrom"]))}\n'
            '    sites.sort(key=lambda r: (order[r["chrom"]], r["pos"]))\n'
            '    columns = list(sites[0])\n',
        ),
        (
            '        inside_of[gene] = [((exons[a - 1][0] - first_base) // REGION_BIN, (exons[b - 1][1] - exons[a - 1][0]) // REGION_BIN + 1,\n'
            '                            departure, own, f"{a}-{b}", junction) for a, b, departure, own, junction in held]\n',
            '        def bin_of(base):\n'
            '            return (base - first_base) // REGION_BIN\n'
            '        inside_of[gene] = [(bin_of(exons[a - 1][0]), bin_of(exons[b - 1][1] - 1) - bin_of(exons[a - 1][0]) + 1, departure, own, f"{a}-{b}", junction) for a, b, departure, own, junction in held]\n',
        ),
    ],
    'tools/report_pictures.py': [
        (
            'one more of a tab whose table is shown as cards, with a card opened, one of\n'
            'the final report and one of an IGV page.\n',
            'one more of a tab whose table is shown as cards, with a card opened, one of a\n'
            'chromosome, of a gene and of a region without a gene, one of every kind of\n'
            'event, one of the printed final report and one of an IGV page.\n',
        ),
        (
            '  final_report.png  the final report after the first row that every table\n'
            '                    shows was included, and the second row of each table\n'
            '                    shown as a browser excluded with a made-up reason;\n'
            '                    nothing enters it by itself\n',
            '  copy_number_chromosome.png, copy_number_gene.png, copy_number_region.png\n'
            '                    the three levels under the genome: the chromosome of a\n'
            '                    gene with a change inside, that gene with an exon opened,\n'
            '                    and a region that has no gene\n'
            '  event_KIND.png    the drawing of one event of every kind the example holds:\n'
            '                    between two chromosomes, inside one, a deletion, a\n'
            '                    duplication, an inversion, an insertion; with an element,\n'
            '                    with a reciprocal junction, and not settled\n'
            '  final_report.png  the printed final report, its A4 pages side by side: two\n'
            '                    rows of the starting view of every table with a card on\n'
            '                    the tab of the case, one row excluded with a made-up\n'
            '                    reason, and drawings with captions\n',
        ),
        (
            '  --width N        width of the page in page pixels (1500)\n',
            '  --width N        width of the page in page pixels (1440)\n',
        ),
        (
            'import os\n'
            'import struct\n',
            'import os\n'
            'import shutil\n'
            'import struct\n',
        ),
        (
            'VERSION = "0.2.0"\n',
            'VERSION = "0.3.0"\n',
        ),
        (
            'PNG = b"\\x89PNG\\r\\n\\x1a\\n"\n'
            'REASON = "a reason the reader wrote (made up for this picture)"\n',
            'PNG = b"\\x89PNG\\r\\n\\x1a\\n"\n'
            'LEVELS = (("copy_number_chromosome.png", "one chromosome: its arms, both tracks, the bands and the regions of the panel"),\n'
            '          ("copy_number_gene.png", "one gene exon by exon and at true scale, with an exon opened"),\n'
            '          ("copy_number_region.png", "a region without a gene, at true scale by its bins"))\n'
            'EVENTS = "rearrangement_events"\n'
            'REASON = "a reason the reader wrote (made up for this picture)"\n',
        ),
        (
            '\n'
            'def tab_name(number, tab):\n',
            '\n'
            'def called(text):\n'
            '    """The value a file under data/drawing/ hands to the page."""\n'
            '    return json.loads(text[text.index(",") + 1:text.rindex(")")])\n'
            '\n'
            '\n'
            'def zip_drawings():\n'
            '    """{key: model} of the events, and the file of the regions, of the example."""\n'
            '    with zipfile.ZipFile(ZIP) as zf:\n'
            '        at = f"{TOP}/report/data/drawing/"\n'
            '        index = called(zf.read(at + "index.js").decode()).get(EVENTS) or {}\n'
            '        models = [m for n in sorted(x for x in zf.namelist() if x.startswith(at + "events_"))\n'
            '                  for m in called(zf.read(n).decode())]\n'
            '    return {key: models[n] for key, n in index.items()}\n'
            '\n'
            '\n'
            'def events_of(models):\n'
            '    """One event of every kind: [(file name, key, what it shows)]. Of several of a\n'
            '    kind the one with the most to draw is taken."""\n'
            '    found = {}\n'
            '    for key, m in models.items():\n'
            '        settled, element, both = m["settled"], bool(m.get("element")), len(m.get("junctions") or []) > 1\n'
            '        if m["kind"] == "not drawn":\n'
            '            continue\n'
            '        name = "event_" + m["kind"] + ("" if settled else "_not_settled") + ("_element" if element else "") + ("_reciprocal" if both else "")\n'
            '        if not settled and len({(e["chrom"], e["pos"]) for e in m["ends"]}) > 2:\n'
            '            name = "event_more_than_two_places"\n'
            '        weight = len(json.dumps(m)) + 100000 * bool((m.get("stretch") or {}).get("inside", {}).get("frame")) \\\n'
            '            + 1000 * len((m.get("stretch") or {}).get("touched") or [])\n'
            '        shows = f"an event of the kind \\"{m[\'kind\']}\\"" + ("" if settled else f", not settled: {m[\'why\']}") \\\n'
            '            + (", at an enhancer, a locus or no gene" if element else "") + (", with its reciprocal junction" if both else "")\n'
            '        if name not in found or weight > found[name][0]:\n'
            '            found[name] = (weight, key, shows)\n'
            '    return [(name + ".png", key, shows) for name, (_w, key, shows) in sorted(found.items())]\n'
            '\n'
            '\n'
            'def tab_name(number, tab):\n',
        ),
        (
            'def expected(manifest):\n',
            'def expected(manifest, models):\n',
        ),
        (
            '    out.append((FINAL, "the final report after the first row that every table shows was included, and "\n'
            '                       "the second row of each table shown as a browser excluded with a made-up reason"))\n',
            '    out += LEVELS\n'
            '    out += [(name, shows) for name, _key, shows in events_of(models)]\n'
            '    out.append((FINAL, "the printed final report, page by page: findings of every tab, one row excluded with a "\n'
            '                       "made-up reason, and included drawings with captions"))\n',
        ),
        (
            '    return out\n'
            '\n',
            '    return out\n'
            '\n'
            '\n'
            'def plan_of(report, manifest, models):\n'
            '    """What is opened and drawn, chosen from the example itself: a gene with a\n'
            '    change inside it and a junction, a region of the panel without a gene, one event\n'
            '    of every kind, and what the final report is made of."""\n'
            '    sys.path.insert(0, str(REPO / "bin" / "report_builder"))\n'
            '    import column_store\n'
            '    data = report / "data"\n'
            '    specs = {t["id"]: t for t in manifest["tables"]}\n'
            '    spec = specs["cn_changes"]\n'
            '    cells = column_store.read_columns(data, spec["id"], spec["files"], spec["rows"])\n'
            '    base = called((data / "drawing" / "base.js").read_text())\n'
            '    genes = {}\n'
            '    for file in manifest["drawings"]["files"]["genes"].values():\n'
            '        genes.update(called((data / "drawing" / Path(file).name).read_text()))\n'
            '    placed = {r["name"]: r for r in base["regions"] if r["t2t"] and r["hg38"]}\n'
            '    row = next(r for r in range(spec["rows"]) if cells["region"][r] in genes and cells["region"][r] in placed)\n'
            '    gene, events = cells["region"][row], events_of(models)\n'
            '    exons = [int(n) for n in cells["exons"][row].split("-")]\n'
            '    fused = next(k for n, k, _s in events if n.startswith("event_between") and "element" not in n and "settled" not in n)\n'
            '    return {"gene": gene, "exon": sum(exons) // len(exons), "region": next(n for n in placed if n not in genes),\n'
            '            "events": [[n, k] for n, k, _s in events], "change": "|".join(cells[k][row] for k in spec["key"]),\n'
            '            "drawings": [["genome", "A caption the reader wrote (made up for this picture)"], ["circle", ""], [f"event:{EVENTS}|{fused}", ""],\n'
            '                         [f"gene:{gene}|{gene}", "The exons that are missing"]]\n'
            '            + [["chart:" + c["id"], ""] for c in manifest["charts"][:1] if c["status"] == "built"]}\n'
            '\n',
        ),
        (
            '    report, out_dir = Path(report).resolve(), Path(out_dir)\n'
            '    manifest = manifest_of((report / "data" / "manifest.js").read_text())\n',
            '    report, out_dir = Path(report).resolve(), Path(out_dir)\n'
            '    plan = json.loads(os.environ["REPORT_PICTURES"])\n'
            '    manifest = manifest_of((report / "data" / "manifest.js").read_text())\n',
        ),
        (
            '        ctx = browser.new_context(viewport={"width": width, "height": 1000},\n',
            '        ctx = browser.new_context(viewport={"width": width, "height": 820},\n',
        ),
        (
            '            page.click(f\'a.nav-link[data-tab="{tab}"]\')\n',
            '            page.click(f\'.cr-tablink[data-tab="{tab}"]\')\n',
        ),
        (
            '                page.wait_for_timeout(1000)      # the answers of the services are drawn\n'
            '                page.screenshot(path=str(out_dir / opened_name(number, tab["id"])), full_page=True)\n',
            '                page.wait_for_timeout(1000)      # the answers of the services are drawn\n'
            '                page.evaluate("() => window.scrollTo(0, 0)")\n'
            '                page.screenshot(path=str(out_dir / opened_name(number, tab["id"])), full_page=True)\n',
        ),
        (
            '        # ---- the final report: the first row every table shows; of a table\n'
            '        # with three states per row, the second row excluded with a reason ----\n',
            '        # ---- under the genome: a chromosome, a gene, a region without one -----\n'
            '        def panel(name, tab):\n'
            '            return page.locator(f\'.cr-tab[data-tab="{tab}"] .cr-part:not([hidden]) .cr-panel[data-panel="{name}"]\').first\n'
            '\n'
            '        open_tab("copy_number")\n'
            '        page.evaluate("(r) => window.REPORT_PAGE.panels.openGene(r, null, true)", plan["gene"])\n'
            '        page.wait_for_timeout(900)\n'
            '        panel("chromosome", "copy_number").screenshot(path=str(out_dir / LEVELS[0][0]))\n'
            '        page.evaluate("""(n) => document.querySelector(\'.cr-tab[data-tab="copy_number"] [data-go="exon:\' + n + \'"]\')\n'
            '                         .dispatchEvent(new MouseEvent(\'click\', { bubbles: true }))""", plan["exon"])\n'
            '        page.wait_for_timeout(600)\n'
            '        panel("gene", "copy_number").screenshot(path=str(out_dir / LEVELS[1][0]))\n'
            '        page.evaluate("(r) => window.REPORT_PAGE.panels.openGene(r, null, true)", plan["region"])\n'
            '        page.wait_for_timeout(900)\n'
            '        panel("gene", "copy_number").screenshot(path=str(out_dir / LEVELS[2][0]))\n'
            '\n'
            '        # ---- one event of every kind ------------------------------------------\n'
            '        open_tab("rearrangements")\n'
            '        for name, key in plan["events"]:\n'
            '            page.evaluate("([t, k]) => window.REPORT_PAGE.panels.openEvent(t, k)", [EVENTS, key])\n'
            '            page.wait_for_selector(f\'.cr-panel[data-panel="event"][data-row={json.dumps(key)}]\')\n'
            '            page.wait_for_timeout(400)\n'
            '            panel("event", "rearrangements").screenshot(path=str(out_dir / name))\n'
            '\n'
            '        # ---- the final report: two rows of every table with a card, one row\n'
            '        # excluded with a reason, drawings with captions, printed -------------\n',
        ),
        (
            '        for tab in manifest["tabs"]:\n'
            '            open_tab(tab["id"])\n'
            '            included += page.evaluate(\n'
            '                """tab => {\n'
            '                    let n = 0;\n'
            '                    const section = document.querySelector(\'section.cr-tab[data-tab="\' + tab + \'"]\');\n'
            '                    const seen = new Set();\n'
            '                    section.querySelectorAll(\'td.rt-include input[type="checkbox"]\').forEach(box => {\n'
            "                        const table = box.closest('table');\n"
            '                        if (seen.has(table) || !box.getClientRects().length) { return; }\n'
            '                        seen.add(table);\n'
            '                        if (!box.checked) { box.click(); }\n'
            '                        n += 1;\n'
            '                    });\n'
            '                    return n;\n'
            '                }""", tab["id"])\n'
            '            for table in browsers_of(manifest, tab["id"]):\n'
            '                second = f\'.rt[data-table="{table}"] tr.vb-card >> nth=1\'\n'
            '                page.wait_for_timeout(500)       # the cards are drawn again with the included row\n'
            '                if page.locator(second).count():\n'
            '                    page.click(second + \' >> [data-act="exclude"]\')\n'
            '                    page.keyboard.type(REASON)\n'
            '                    excluded += 1\n',
            '        for card in manifest["case_cards"]:\n'
            '            box = f\'.rt[data-table="{card["table"]}"] \'\n'
            '            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", card["table"])\n'
            '            page.wait_for_timeout(700)\n'
            '            for n in range(min(2, page.locator(box + "tr[data-key] input.rt-box").count())):\n'
            '                page.check(box + f"tr[data-key] input.rt-box >> nth={n}")\n'
            '                page.wait_for_timeout(200)\n'
            '                included += 1\n'
            '            if not excluded and page.locator(box + \'tr.vb-card >> nth=2 >> [data-act="exclude"]\').count():\n'
            '                page.click(box + \'tr.vb-card >> nth=2 >> [data-act="exclude"]\')\n'
            '                page.keyboard.type(REASON)\n'
            '                excluded += 1\n'
            '        page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", "cn_changes")\n'
            '        page.wait_for_timeout(700)\n'
            '        page.check(f\'.rt[data-table="cn_changes"] tr[data-key={json.dumps(plan["change"])}] input.rt-box\')\n'
            '        included += 1\n'
            '        page.evaluate("""(list) => { const s = window.REPORT_PAGE.selection();\n'
            '          list.forEach(d => { s.setDrawing(d[0], true); s.setCaption(d[0], d[1]); }); }""", plan["drawings"])\n',
        ),
        (
            '        page.wait_for_selector("#final-report:not([hidden])")\n',
            '        page.wait_for_selector("#final-body[data-drawings]", state="attached")\n',
        ),
        (
            '        page.screenshot(path=str(out_dir / FINAL), full_page=True)\n',
            '        page.pdf(path=str(out_dir / "final.pdf"), format="A4", prefer_css_page_size=True, print_background=True)\n'
            '        subprocess.run(["pdftoppm", "-png", "-r", "96", str(out_dir / "final.pdf"), str(out_dir / "page")], check=True)\n'
            '        sheets = sorted(out_dir.glob("page-*.png"))\n'
            '        pages = browser.new_context(viewport={"width": 3 * 794 + 80, "height": 1123}, device_scale_factor=1).new_page()\n'
            '        (out_dir / "sheets.html").write_text(\n'
            '            "<body style=\'margin:20px;background:#8a8f94;display:flex;flex-wrap:wrap;gap:20px\'>"\n'
            '            + "".join(f"<img src=\'{f.name}\' width=\'794\'>" for f in sheets))\n'
            '        pages.goto((out_dir / "sheets.html").as_uri())\n'
            '        pages.wait_for_timeout(500)\n'
            '        pages.screenshot(path=str(out_dir / FINAL), full_page=True)\n',
        ),
        (
            '    names = expected(zip_manifest())\n',
            '    names = expected(zip_manifest(), zip_drawings())\n',
        ),
        (
            '    ap.add_argument("--width", type=int, default=1500, help="width of the page in page pixels")\n',
            '    ap.add_argument("--width", type=int, default=1440, help="width of the page in page pixels")\n',
        ),
        (
            '        opened = sum(1 for name in want if name.endswith("_opened.png"))\n',
            '        def count(start, end=""):\n'
            '            return sum(1 for name in want if name.startswith(start) and name.endswith(end + ".png"))\n'
            '        opened = count("tab_", "_opened")\n',
        ),
        (
            '              f"one of each of its {len(want) - 2 - opened} tab(s), {opened} of a tab with the first card "\n'
            '              f"of its table opened, the final report and an IGV page")\n',
            '              f"one of each of its {count(\'tab_\') - opened} tab(s), {opened} of a tab with the first card "\n'
            '              f"of its table opened, {len(LEVELS)} of the levels under the genome, {count(\'event_\')} of the kinds of "\n'
            '              f"events, the printed final report and an IGV page")\n',
        ),
        (
            '    names = expected(manifest)\n',
            '    if shutil.which("pdftoppm") is None:\n'
            '        return fail("pdftoppm is not there; it makes the pages of the printed report into a picture")\n'
            '    models = zip_drawings()\n'
            '    names = expected(manifest, models)\n',
        ),
        (
            '        taken.mkdir()\n'
            '        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),\n',
            '        taken.mkdir()\n'
            '        plan = plan_of(report, manifest, models)\n'
            '        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),\n',
        ),
        (
            '                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))\n',
            '                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"),\n'
            '                                       REPORT_PICTURES=json.dumps(plan)))\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                               'value_styles', 'figures', 'page_views',\n",
            "                               'value_styles', 'page_views',\n",
        ),
        (
            "                               'overview', 'final', 'tab_blocks', 'charts',\n"
            "                               'drawing_rules'].collect { name ->\n",
            "                               'final', 'tab_blocks', 'charts',\n"
            "                               'drawing_rules', 'tab_parts', 'case_cards'].collect { name ->\n",
        ),
        (
            '            cn_hypothesis_picture   : cn_ran ? COPY_NUMBER.out.plots              : Channel.empty(),\n'
            '            cn_track_depth          : cn_tracks.map { meta, depth, _sites, _blocks -> tuple(meta, depth) },\n'
            '            cn_track_on_target      : cn_tracks.map { meta, _depth, sites, _blocks -> tuple(meta, sites) },\n',
            '            cn_hypothesis_picture   : cn_ran ? COPY_NUMBER.out.plots              : Channel.empty(),\n'
            '            cn_track_on_target      : cn_tracks.map { meta, _depth, sites, _blocks -> tuple(meta, sites) },\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_layout_v1', '.reportlayout.bak', EDITS))
