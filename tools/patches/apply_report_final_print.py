#!/usr/bin/env python3
"""
The final report on paper: sizes, breaks between pages, and the same page from
the browser and from the command line.

The labels of the drawings are made for the width of the paper, a chart keeps
its own size, the summary may go on over the page while no row, drawing, head
or circle is split, and a reason in the place of a value is passed over for the
next column that states one.
"""

import sys

import patchlib

EDITS = {
    'bin/render_final_report.py': [
        (
            '<body>\n',
            '<body class="fr-page">\n',
        ),
    ],
    'bin/report_builder/assets/css/final_report.css': [
        (
            ' * points and no label of a drawing smaller than 6. */\n'
            '.fr { background: #fff; color: #17212b; width: 190mm; max-width: 100%; margin: 0 auto; box-sizing: border-box;\n',
            ' * points and no label of a drawing smaller than 6. */\n'
            '.fr-page { margin: 0; }\n'
            '.fr { background: #fff; color: #17212b; width: 190mm; max-width: 100%; margin: 0 auto; box-sizing: border-box;\n',
        ),
        (
            '.fr h1, .fr h2, .fr h3, .fr p, .fr dl, .fr dd, .fr figure { margin: 0; }\n'
            '.fr h1 { font-size: 16pt; font-weight: 700; line-height: 1.15; }\n',
            '.fr h1, .fr h2, .fr h3, .fr p, .fr dl, .fr dd, .fr figure { margin: 0; }\n'
            '.fr h2, .fr h3 { line-height: inherit; }\n'
            '.fr h1 { font-size: 16pt; font-weight: 700; line-height: 1.15; }\n',
        ),
        (
            '.fr-part[data-part="drugs"] th:nth-child(2) { width: 24mm; }\n'
            '.fr-wide { font-size: 8pt; }\n',
            '.fr-part[data-part="drugs"] th:nth-child(2) { width: 24mm; }\n'
            '.fr-part[data-part="variants"] td:nth-child(4) { white-space: nowrap; }\n'
            '.fr-wide { font-size: 8pt; }\n',
        ),
        (
            '.fr-drawing svg { display: block; width: 100%; height: auto; }\n',
            '.fr-drawing svg { display: block; max-width: 100%; height: auto; }\n',
        ),
        (
            '  .fr tr, .fr-two, .fr-head, .fr-drawing, .fr-drawing svg, .fr-karyotype > *, .fr-foot, .fr-signed, .fr-fine p { break-inside: avoid; }\n',
            '  .fr tr, .fr-ring, .fr-head, .fr-drawing, .fr-drawing svg, .fr-karyotype > *, .fr-foot, .fr-signed, .fr-fine p { break-inside: avoid; }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '    var PRINT = 960;                       /* the width a drawing is made at for the final report, in px */\n',
            '    var PRINT = 850;                       /* the width a drawing is made at for the final report, in px */\n',
        ),
        (
            '      if (!name) {\n',
            '      /* A gene without exons there, as a saved selection may name one: the\n'
            '       * stretch of the region is drawn. */\n'
            '      if (!name || !((P.drawn["genes:" + g.t2t[0]] || {})[name] || {}).t2t) {\n',
        ),
        (
            '    var CHART_WORDS = { "ch-axis": { "font-size": "10.5", fill: "#666666" }, "ch-text": { "font-size": "11", fill: "#191919" } };\n',
            '    var CHART_WORDS = { "ch-axis": { "font-size": "10.5", fill: "#666666" }, "ch-text": { "font-size": "11", fill: "#191919" },\n'
            '      "ch-halo": { "paint-order": "stroke", stroke: "#fff", "stroke-width": "3", "stroke-linejoin": "round" } };\n',
        ),
        (
            '          copy.setAttribute("class", "dr"); copy.setAttribute("font-family", "system-ui, sans-serif");\n',
            '          copy.setAttribute("class", "fr-chart"); copy.setAttribute("font-family", "system-ui, sans-serif");\n',
        ),
        (
            '        return inner ? \'<svg class="dr" font-family="system-ui, sans-serif" width="\' + PRINT + \'" height="\' + (y + 18) + \'" viewBox="0 0 \' + PRINT + " " + (y + 18) + \'">\' + inner + "</svg>" : "";\n',
            '        return inner ? \'<svg class="fr-chart" font-family="system-ui, sans-serif" width="\' + PRINT + \'" height="\' + (y + 18) + \'" viewBox="0 0 \' + PRINT + " " + (y + 18) + \'">\' + inner + "</svg>" : "";\n',
        ),
    ],
    'bin/report_builder/assets/js/report_sheet.js': [
        (
            '        body.split("/").some(function (name) {\n'
            '          var cell = get(name.replace(/#+$/, ""));\n'
            '          if (cell === null || cell === undefined || isWord(cell) || cell === "" || cell === ".") { return false; }\n'
            '          if (/#$/.test(name) && cell.indexOf(":") >= 0) { cell = cell.slice(cell.indexOf(":") + 1); }\n',
            '        body.split("/").some(function (name, n, names) {\n'
            '          var cell = get(name.replace(/#+$/, "")), stop = cell ? cell.indexOf(": ") : -1;\n'
            '          if (cell === null || cell === undefined || isWord(cell) || cell === "" || cell === ".") { return false; }\n'
            '          /* Why there is nothing: said by the last of several columns only. */\n'
            '          if (stop >= 0 && isWord(cell.slice(0, stop))) { if (n && n === names.length - 1) { text = cell; } return false; }\n'
            '          if (/#$/.test(name) && cell.indexOf(":") >= 0) { cell = cell.slice(cell.indexOf(":") + 1); }\n',
        ),
        (
            '    }\n'
            '    var out = [];\n'
            '    pieces.forEach(function (piece) {\n',
            '    }\n'
            '    var out = [], told = [];   /* a line that says a piece before it again is left out */\n'
            '    pieces.forEach(function (piece) {\n',
        ),
        (
            '      if (!out.length) { text = text.replace(/^[\\s,;:\\/–-]+/, ""); }\n'
            '      out.push(piece.look === "strong" ? ["b", {}, [text]]\n',
            '      if (!out.length) { text = text.replace(/^[\\s,;:\\/–-]+/, ""); }\n'
            '      if (piece.look === "line" && told.indexOf(text) >= 0) { return; }\n'
            '      told.push(text);\n'
            '      out.push(piece.look === "strong" ? ["b", {}, [text]]\n',
        ),
        (
            '\n'
            '  function joined(lists, between) {\n',
            '\n'
            '  /* The lists in one, with `between` between them; not after a block, which\n'
            '   * ends its line by itself. */\n'
            '  function joined(lists, between) {\n',
        ),
        (
            '    lists.forEach(function (one, n) { out = out.concat(n ? [between] : [], one); });\n',
            '    lists.forEach(function (one) {\n'
            '      var last = out[out.length - 1], block = Array.isArray(last) && last[0] === "div";\n'
            '      out = out.concat(out.length && !block ? [between] : [], one);\n'
            '    });\n',
        ),
    ],
    'bin/report_builder/final_sheet.py': [
        (
            '            text = None\n'
            '            for name in body.split("/"):\n',
            '            text, names = None, body.split("/")\n'
            '            for n, name in enumerate(names):\n',
        ),
        (
            '                if cell is None or cell in words or cell in ("", "."):\n'
            '                    continue\n',
            '                if cell is None or cell in words or cell in ("", "."):\n'
            '                    continue\n'
            '                if ": " in cell and cell.partition(": ")[0] in words:\n'
            '                    # Why there is nothing: said by the last of several columns only.\n'
            '                    if n and n == len(names) - 1:\n'
            '                        text = cell\n'
            '                    continue\n',
        ),
        (
            '\n'
            '    out = []\n'
            '    for piece in pieces:\n',
            '\n'
            '    out, told = [], set()   # a line that says a piece before it again is left out\n'
            '    for piece in pieces:\n',
        ),
        (
            '        text = text if out else LEAD.sub("", text)\n'
            '        out.append({"strong": ["b", {}, [text]], "gene": ["b", {}, [["i", {}, [text]]]],\n',
            '        text = text if out else LEAD.sub("", text)\n'
            '        if piece["look"] == "line" and text in told:\n'
            '            continue\n'
            '        told.add(text)\n'
            '        out.append({"strong": ["b", {}, [text]], "gene": ["b", {}, [["i", {}, [text]]]],\n',
        ),
        (
            'def joined(lists, between) -> list:\n'
            '    out = []\n'
            '    for n, one in enumerate(lists):\n'
            '        out += ([between] if n else []) + one\n',
            'def joined(lists, between) -> list:\n'
            '    """The lists in one, with `between` between them; not after a block, which\n'
            '    ends its line by itself."""\n'
            '    out = []\n'
            '    for one in lists:\n'
            '        block = out and isinstance(out[-1], list) and out[-1][0] == "div"\n'
            '        out += ([between] if out and not block else []) + one\n',
        ),
    ],
    'tests/test_report_sheet.py': [
        (
            '    ("only words", {}, ["only words"]),\n'
            '    ("{a}", {"a": "<b>&amp;"}, ["<b>&amp;"]),\n',
            '    ("only words", {}, ["only words"]),\n'
            '    # a reason in the place of a value: passed over, and said by the last of several columns only\n'
            '    ("{a/b}", {"a": "not assessed: a made up reason", "b": "second"}, ["second"]),\n'
            '    ("{a/b#}", {"a": "not assessed: one reason", "b": "not assessed: another"}, ["not assessed: another"]),\n'
            '    ("*{b}|-ClinVar: {a}", {"a": "not assessed: a made up reason", "b": "B"}, [["b", {}, ["B"]]]),\n'
            '    # a line that says again what stands before it\n'
            '    ("{a}|-{a/b}", {"a": "g.3A>G", "b": "c"}, ["g.3A>G"]),\n'
            '    ("{a}", {"a": "<b>&amp;"}, ["<b>&amp;"]),\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_final_print_v1', '.reportfinalprint.bak', EDITS))
