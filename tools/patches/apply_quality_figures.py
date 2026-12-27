#!/usr/bin/env python3
"""
The quality figures of a case and the Quality control tab drawn from them:
depth per base and per region, the lengths and the quality of the reads on the
panel, the whole run; four charts drawn in the page as vector graphics.
"""

import sys

import patchlib

EDITS = {
    'bin/qc_al_sample.py': [
        (
            'def run_mosdepth(bam, bed, sample, outdir, threshold, threads):\n',
            'def run_mosdepth(bam, bed, sample, outdir, threshold, threads, depth_counts=0):\n',
        ),
        (
            '                        excluding them would understate on-target coverage)\n'
            '    """\n',
            '                        excluding them would understate on-target coverage)\n'
            '\n'
            '    With depth_counts N the thresholds are every depth from 1 to N, in the\n'
            '    same pass: thresholds.bed.gz then holds, for every region, how many of its\n'
            '    bases have each depth or more, from which bin/qc_figures.py works out the\n'
            '    medians per base. The means of the regions are the same either way.\n'
            '    """\n',
        ),
        (
            '        "--thresholds", str(threshold),\n',
            '        "--thresholds", (",".join(str(d) for d in range(1, depth_counts + 1))\n'
            '                         if depth_counts else str(threshold)),\n',
        ),
        (
            '            # last column is the count of bases >= threshold\n',
            '            # the column of the threshold: the last one, unless every depth was\n'
            '            # counted\n'
            '            at = header.index("%dX" % threshold) if len(header) > 5 else -1\n',
        ),
        (
            '                bases_ge = int(f[-1])\n',
            '                bases_ge = int(f[at])\n',
        ),
        (
            'def ontarget_read_stats(bam, bed):\n',
            'def figures_rules(path, outdir, sample):\n'
            '    """(depths counted, table of reads, tag of the end reason) as the rules\n'
            '    table of the quality figures says; nothing without one."""\n'
            '    if not path:\n'
            '        return 0, None, None\n'
            '    with open(path) as fh:\n'
            '        rows = [ln.rstrip("\\n").split("\\t") for ln in fh if ln.strip() and not ln.startswith("#")]\n'
            '    rules = {r[0]: r[1] for r in rows[1:]}\n'
            '    tag = rules["end_reason_tag"]\n'
            '    return (int(rules["depth_count_max"]), os.path.join(outdir, "%s.panel_reads.tsv.gz" % sample),\n'
            '            None if tag == "none" else tag)\n'
            '\n'
            '\n'
            'def error_q(qualities):\n'
            '    """The quality of a read from the mean of the error probabilities of its\n'
            '    bases, as the basecaller and the cut-offs Q10 and Q20 mean it."""\n'
            '    return float(-10.0 * np.log10(np.mean(ERROR_OF_Q[qualities])))\n'
            '\n'
            '\n'
            'ERROR_OF_Q = 10.0 ** (-np.arange(256) / 10.0)\n'
            '\n'
            '\n'
            'def ontarget_read_stats(bam, bed, read_table=None, reason_tag=None):\n',
        ),
        (
            '    BED to fetch, which is far faster than scanning the whole BAM.\n'
            '    """\n',
            '    BED to fetch, which is far faster than scanning the whole BAM.\n'
            '\n'
            '    read_table: also writes one line per read, its length, its quality from\n'
            '    the mean error and why the sequencer ended it (the tag reason_tag of the\n'
            '    read; "." where it has none), for bin/qc_figures.py. No read name is in\n'
            '    it.\n'
            '    """\n'
            '    out = gzip.open(read_table, "wt", compresslevel=4) if read_table else None\n'
            '    if out:\n'
            '        out.write("length\\tq_mean_error\\tend_reason\\n")\n',
        ),
        (
            '                qmeans.append(float(np.mean(q)))\n'
            '    bf.close()\n',
            '                qmeans.append(float(np.mean(q)))\n'
            '            if out:\n'
            '                reason = r.get_tag(reason_tag) if reason_tag and r.has_tag(reason_tag) else "."\n'
            '                out.write("%s\\t%s\\t%s\\n" % (\n'
            '                    rl or 0, "%.2f" % error_q(np.asarray(q)) if q is not None and len(q) > 0 else ".", reason))\n'
            '    bf.close()\n'
            '    if out:\n'
            '        out.close()\n',
        ),
        (
            '    ap.add_argument("--threads", type=int, default=4, help="mosdepth threads")\n'
            '    args = ap.parse_args()\n',
            '    ap.add_argument("--threads", type=int, default=4, help="mosdepth threads")\n'
            '    ap.add_argument("--figures-rules", default=None, metavar="TABLE",\n'
            '                    help="also write what bin/qc_figures.py counts from, as this table says "\n'
            '                         "(assets/qc_figures_rules.tsv): <sample>.depth_counts.bed.gz, the bases of "\n'
            '                         "every region at every depth, from the same pass of mosdepth, and "\n'
            '                         "<sample>.panel_reads.tsv.gz, one line per read on the panel. The other "\n'
            '                         "outputs are the same with and without it")\n'
            '    args = ap.parse_args()\n'
            '    depth_counts, read_table, reason_tag = figures_rules(args.figures_rules, args.outdir, args.sample)\n',
        ),
        (
            '        args.bam, args.bed, args.sample, args.outdir, args.threshold, args.threads)\n',
            '        args.bam, args.bed, args.sample, args.outdir, args.threshold, args.threads,\n'
            '        depth_counts)\n'
            '    if depth_counts:\n'
            '        os.replace(thresholds_gz, os.path.join(args.outdir, "%s.depth_counts.bed.gz" % args.sample))\n'
            '        thresholds_gz = os.path.join(args.outdir, "%s.depth_counts.bed.gz" % args.sample)\n',
        ),
        (
            '    lengths, qmeans = ontarget_read_stats(args.bam, args.bed)\n',
            '    lengths, qmeans = ontarget_read_stats(args.bam, args.bed, read_table, reason_tag)\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.final-warning { background: #fff3cd; border: 1px solid #ffe69c; padding: 0.75rem 1rem; margin: 0.75rem 0; }\n'
            '/* The three states of a row of a table of findings. */\n',
            '.final-warning { background: #fff3cd; border: 1px solid #ffe69c; padding: 0.75rem 1rem; margin: 0.75rem 0; }\n'
            '/* Blocks and charts among the tables of a tab. */\n'
            '.cr-tabblock { margin-bottom: 1.1rem; }\n'
            '.cr-tabblock .ov-block { grid-column: span 12 !important; }\n'
            '.cr-tabblock .ov-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(8.4rem, 1fr)); gap: 0.5rem 0.8rem; }\n'
            '.cr-tabblock .ov-card > .ov-value { font-size: 1.15rem; }\n'
            '.cr-tabblock .ov-under .ov-value { font-size: 0.72rem; }\n'
            '.cr-raised .ov-block { border-color: #f1aeb5; }\n'
            '.cr-chart { margin-bottom: 1.2rem; }\n'
            '.ch { position: relative; min-height: 60px; }\n'
            '.ch svg { display: block; max-width: 100%; }\n'
            '.ch-panels { display: flex; flex-wrap: wrap; gap: 0.4rem 1rem; }\n'
            '.ch-axis { font-size: 10.5px; fill: #666; }\n'
            '.ch-text { font-size: 11px; fill: #191919; }\n'
            '.ch-halo { paint-order: stroke; stroke: #fff; stroke-width: 3px; stroke-linejoin: round; }\n'
            '.ch-legend { display: flex; flex-wrap: wrap; gap: 0.1rem 1.1rem; font-size: 0.78rem; color: #495057; min-height: 1.3rem; }\n'
            '.ch-legend svg { display: inline-block; vertical-align: -2px; margin-right: 0.25rem; }\n'
            '.ch-beyond { font-size: 0.8rem; color: #495057; margin: 0.2rem 0 0; }\n'
            '.ch-tip { position: absolute; z-index: 5; pointer-events: none; background: #fff; border: 1px solid #adb5bd; border-radius: 0.3rem; padding: 0.25rem 0.5rem; font-size: 0.78rem; box-shadow: 0 1px 4px rgba(0,0,0,0.15); white-space: nowrap; }\n'
            '.ch-tip[hidden] { display: none; }\n'
            '.ch-tip-label { color: #666; }\n'
            '.cr-unfold { margin-left: 0.6rem; }\n'
            '.cr-table:has(> details.cr-folded:not([open])) { margin-bottom: 0.5rem; }\n'
            'details:not([open]) > summary .cr-when-open, details[open] > summary .cr-when-shut { display: none; }\n'
            '/* The three states of a row of a table of findings. */\n',
        ),
        (
            '  .cr-header, .cr-layout, .final-bar button, .ev-pair { display: none !important; }\n',
            '  .cr-header, .cr-sidebar, .final-bar button, .ev-pair, .ch-tip { display: none !important; }\n'
            '  /* without the final report open, the tab in view is printed */\n'
            '  .cr-layout { display: block; }\n'
            '  .cr-main { padding: 0; }\n'
            '  .cr-chart { break-inside: avoid; }\n'
            '  .rt-bar, .ev-filters { display: none; }\n'
            '  body.final-open .cr-layout { display: none !important; }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_engine.js': [
        (
            '        if (row < 0) { missing.push({ table: spec.id, key: key }); return; }\n'
            '        var cells = spec.final_columns.map(function (name) { return table.column(name).cell(row); });\n',
            '        if (row < 0) { missing.push({ table: spec.id, key: key }); return; }\n'
            '        if (follows && follows.table in chosen && table.column(follows.column).cell(row) !== chosen[follows.table]) {\n'
            '          notChosen.push({ table: spec.id, key: key, belongs: table.column(follows.column).cell(row), of: follows.table,\n'
            '                           title: titles[follows.table] || follows.table, chosen: chosen[follows.table] });\n'
            '          return;\n'
            '        }\n'
            '        var cells = spec.final_columns.map(function (name) { return table.column(name).cell(row); });\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '  var figures = {};      // the figures of the page, by name\n'
            '  var chosen = {};       // id of a table on which a row is chosen -> the key of that row\n',
            '  var figures = {};      // the figures of the page, by name\n'
            '  var drawnCharts = {};          // {chart: the frame that draws it}\n'
            '  var chosen = {};       // id of a table on which a row is chosen -> the key of that row\n',
        ),
        (
            '\n'
            '  Frame.prototype.hideDetail = function () { this.detail = -1; this.detailBox.hidden = true; clear(this.detailBox); };\n',
            '\n'
            '  /* Goes to a row of the table: the row opened and in view. Where the view\n'
            '   * leaves it out the table goes back to the view that shows every row. */\n'
            '  Frame.prototype.goTo = function (row) {\n'
            '    var self = this, key = this.table.key(row);\n'
            '    function there() {\n'
            '      var at = self.rows.indexOf(row);\n'
            '      if (at < 0) { return; }\n'
            '      self.scroll.scrollTop = Math.max(0, (at - 3) * ROW);\n'
            '      if (self.detail !== row) { self.showDetail(row); } else { self.draw(); }\n'
            '      self.root.scrollIntoView({ block: "start", behavior: "instant" });\n'
            '      self.wentTo = key;\n'
            '    }\n'
            '    if (this.rows.indexOf(row) >= 0) { there(); return; }\n'
            '    this.state.filters = {}; clearBoxes(this);\n'
            '    var ready = this.drawCounter;\n'
            '    this.drawCounter = function () { self.drawCounter = ready; self.drawCounter(); window.setTimeout(there, 0); };\n'
            '    this.refresh();\n'
            '  };\n'
            '\n'
            '  Frame.prototype.hideDetail = function () { this.detail = -1; this.detailBox.hidden = true; clear(this.detailBox); };\n',
        ),
        (
            '   * and they leave the selection, or the choice stays as it was. */\n'
            '  function setChoice(tableId, key) {\n',
            '   * and they leave the selection, or the choice stays as it was. */\n'
            '  /* The charts that mark rows by a table that follows a choice. */\n'
            '  function lostAgain() {\n'
            '    Object.keys(drawnCharts).forEach(function (id) { var c = drawnCharts[id]; if (c.ready) { c.withLost(function () { c.draw(); }); } });\n'
            '  }\n'
            '\n'
            '  function setChoice(tableId, key) {\n',
        ),
        (
            '        if (row >= 0 && table.column(column).cell(row) !== key) { drop.push([t.id, k]); }\n'
            '      });\n'
            '    });\n'
            '    if (drop.length && !window.confirm(filled(labels.change_drops, { n: drop.length, key: old }))) {\n',
            '        if (row >= 0 && table.column(column).cell(row) !== key) { drop.push([t.id, k]); }\n'
            '      });\n'
            '      selection.excludedKeys(t.id).forEach(function (k) {\n'
            '        var row = table.rowOf(k);\n'
            '        if (row >= 0 && table.column(column).cell(row) !== key) { drop.push([t.id, k, true]); }\n'
            '      });\n'
            '    });\n'
            '    if (drop.length && !window.confirm(filled(labels.change_drops, { n: drop.length, key: old }))) {\n',
        ),
        (
            '    drop.forEach(function (d) { selection.set(d[0], d[1], false); });\n',
            '    drop.forEach(function (d) { if (d[2]) { selection.exclude(d[0], d[1], false); } else { selection.set(d[0], d[1], false); } });\n',
        ),
        (
            '    Object.keys(figures).forEach(function (id) { figures[id].draw(); });\n'
            '    return true;\n',
            '    Object.keys(figures).forEach(function (id) { figures[id].draw(); });\n'
            '    lostAgain();\n'
            '    return true;\n',
        ),
        (
            '    this.drawCounter();\n'
            '  };\n',
            '    this.drawCounter();\n'
            '  };\n'
            '\n'
            '  /* ------------------------------------------------------------------ */\n'
            '  /* a chart: vector graphics from one table                             */\n'
            '  /* ------------------------------------------------------------------ */\n'
            '\n'
            '  /* The name of the space SVG elements live in, asked of the browser: no file\n'
            '   * of a report holds an internet address, not even as a name. */\n'
            '  var SVG = (function () { var box = document.createElement("div"); box.innerHTML = "<svg></svg>"; return box.firstChild.namespaceURI; })();\n'
            '  var CHART = { mark: "#2a78d6", second: "#eb6834", ink: "#191919", soft: "#666666", grid: "#e7e7e7", band: "#f4f6f8" };\n'
            '  var PAPER = 718;                 /* the width of a printed A4 page less its margins, in px */\n'
            '\n'
            '  function svg(tag, attrs, children) {\n'
            '    var node = document.createElementNS(SVG, tag);\n'
            '    Object.keys(attrs || {}).forEach(function (k) {\n'
            '      if (k === "text") { node.textContent = attrs[k]; } else if (attrs[k] !== null) { node.setAttribute(k, attrs[k]); }\n'
            '    });\n'
            '    (children || []).forEach(function (c) { if (c) { node.appendChild(c); } });\n'
            '    return node;\n'
            '  }\n'
            '\n'
            '  function said(value) {\n'
            '    var n = Number(value);\n'
            '    if (isNaN(n)) { return String(value); }\n'
            '    return (Math.round(n * 100) / 100).toLocaleString("en-US", { maximumFractionDigits: 2 });\n'
            '  }\n'
            '\n'
            '  /* Round numbers from 0 to `end`, about `n` of them. */\n'
            '  function ticks(end, n) {\n'
            '    var raw = end / n, base = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));\n'
            '    var step = [1, 2, 5, 10].map(function (m) { return m * base; }).filter(function (s) { return s >= raw; })[0], out = [];\n'
            '    for (var v = 0; v <= end + step * 1e-6; v += step) { out.push(Math.round(v / step) * step); }\n'
            '    return out;\n'
            '  }\n'
            '\n'
            '  function short(n) {\n'
            '    return n >= 1e9 ? said(n / 1e9) + "G" : n >= 1e6 ? said(n / 1e6) + "M" : n >= 1e4 ? said(n / 1e3) + "k" : said(n);\n'
            '  }\n'
            '\n'
            '  /* How wide a text is in the letters of a chart. */\n'
            '  var measured = null;\n'
            '  function wide(text, px) {\n'
            '    if (!measured) { measured = document.createElement("canvas").getContext("2d"); }\n'
            '    measured.font = (px || 11) + "px " + (window.getComputedStyle(document.body).fontFamily || "sans-serif");\n'
            '    return measured.measureText(text).width;\n'
            '  }\n'
            '\n'
            '  function ChartFrame(root, chart) {\n'
            '    var self = this;\n'
            '    this.root = root; this.chart = chart;\n'
            '    this.tip = el("div", { class: "ch-tip", hidden: "hidden", role: "status" });\n'
            '    /* Drawn again for the width it has: when the window changes, and for\n'
            '     * paper when the page is printed. */\n'
            '    window.addEventListener("resize", function () { self.draw(); });\n'
            '    window.addEventListener("beforeprint", function () { self.paper = true; self.draw(); });\n'
            '    window.addEventListener("afterprint", function () { self.paper = false; self.draw(); });\n'
            '    var needed = Object.keys(chart.columns).map(function (part) { return chart.columns[part]; });\n'
            '    ensureColumns(chart.data, specs[chart.data].key.concat(needed), function (problem) {\n'
            '      if (problem) { self.fail(problem); return; }\n'
            '      self.ready = true;\n'
            '      self.withLost(function () { self.draw(); });\n'
            '    });\n'
            '  }\n'
            '\n'
            '  ChartFrame.prototype.fail = function (file) {\n'
            '    clear(this.root);\n'
            '    this.root.appendChild(el("p", { class: "cr-empty", text: "The data file data/" + file + " could not be loaded. The chart is not drawn." }));\n'
            '  };\n'
            '\n'
            '  /* The rows whose name is in the other table with the first number below the\n'
            '   * second. The columns that follow the row the reader chose are read as they\n'
            '   * read for it. */\n'
            '  ChartFrame.prototype.withLost = function (done) {\n'
            '    var self = this, lost = this.chart.lost;\n'
            '    this.lost = Object.create(null);\n'
            '    if (!lost || !specs[lost.table] || specs[lost.table].status !== "built") { done(); return; }\n'
            '    ensureColumns(lost.table, [lost.key, lost.less, lost.than], function (problem) {\n'
            '      if (!problem) {\n'
            '        var t = tables[lost.table], key = t.column(lost.key), less = t.column(lost.less), than = t.column(lost.than);\n'
            '        self.lost = Object.create(null);\n'
            '        for (var r = 0; r < t.rows; r++) {\n'
            '          var a = E.toNumber(less.cell(r)), b = E.toNumber(than.cell(r));\n'
            '          if (a < b) { self.lost[key.cell(r)] = less.cell(r) + " of " + than.cell(r); }\n'
            '        }\n'
            '      }\n'
            '      done();\n'
            '    });\n'
            '  };\n'
            '\n'
            '  ChartFrame.prototype.cells = function (part) {\n'
            '    var name = this.chart.columns[part], table = tables[this.chart.data];\n'
            '    if (!name) { return null; }\n'
            '    var column = table.column(name), out = [];\n'
            '    for (var r = 0; r < table.rows; r++) { out.push(column.cell(r)); }\n'
            '    return out;\n'
            '  };\n'
            '\n'
            '  ChartFrame.prototype.numbers = function (part) {\n'
            '    var cells = this.cells(part);\n'
            '    return cells ? cells.map(function (c) { return E.toNumber(c); }) : null;\n'
            '  };\n'
            '\n'
            '  ChartFrame.prototype.marked = function (part) {\n'
            '    var text = this.chart.values[part], n = text === undefined ? NaN : E.toNumber(text);\n'
            '    return isNaN(n) ? null : { value: n, label: this.chart.labels[part] };\n'
            '  };\n'
            '\n'
            '  ChartFrame.prototype.draw = function () {\n'
            '    if (!this.ready) { return; }\n'
            '    var width = this.paper ? PAPER : this.root.clientWidth;\n'
            '    if (!width) { return; }\n'
            '    clear(this.root);\n'
            '    this.drawn = { shape: this.chart.shape, width: width };\n'
            '    this["draw_" + this.chart.shape](width);\n'
            '    this.root.appendChild(this.tip);\n'
            '    this.tip.hidden = true;\n'
            '  };\n'
            '\n'
            '  /* The box under the pointer: lines of [label, value]. */\n'
            '  ChartFrame.prototype.show = function (x, y, title, lines) {\n'
            '    var tip = this.tip;\n'
            '    clear(tip); tip.hidden = false;\n'
            '    tip.appendChild(el("strong", { text: title }));\n'
            '    lines.forEach(function (l) { tip.appendChild(el("div", {}, [el("span", { class: "ch-tip-label", text: l[0] + " " }), l[1]])); });\n'
            '    var left = Math.min(Math.max(0, x + 12), this.root.clientWidth - tip.offsetWidth - 2);\n'
            '    if (left < x + 8 && x - tip.offsetWidth - 12 >= 0) { left = x - tip.offsetWidth - 12; }\n'
            '    tip.style.left = left + "px";\n'
            '    tip.style.top = Math.max(0, y - tip.offsetHeight - 10) + "px";\n'
            '  };\n'
            '\n'
            '  ChartFrame.prototype.hide = function () { this.tip.hidden = true; };\n'
            '\n'
            '  /* A line across a plot at a value of the vertical axis, with its words and\n'
            '   * its number at the left end, clear of the marks. */\n'
            '  function level(at, x0, x1, dashed, words, above, from) {\n'
            '    return svg("g", { class: "ch-level", "data-dashed": dashed ? "yes" : "no" }, [\n'
            '      svg("line", { x1: x0, x2: x1, y1: at, y2: at, stroke: CHART.ink, "stroke-width": 1.5, "stroke-dasharray": dashed ? "6 4" : null }),\n'
            '      svg("text", { x: from, y: at + (above ? -4 : 12), class: "ch-text ch-halo", text: words })]);\n'
            '  }\n'
            '\n'
            '  /* A line down a plot at a value of the horizontal axis; the words stand at\n'
            '   * the head, each on a line of its own (`row`), on the side that has room. */\n'
            '  function mast(x, top, bottom, right, dashed, words, row) {\n'
            '    var room = right - x > wide(words) + 8 || x - wide(words) < 0;\n'
            '    return svg("g", { class: "ch-mast", "data-dashed": dashed ? "yes" : "no" }, [\n'
            '      svg("line", { x1: x, x2: x, y1: top + row * 13 + 2, y2: bottom, stroke: CHART.ink, "stroke-width": 1.5, "stroke-dasharray": dashed ? "6 4" : null }),\n'
            '      svg("text", { x: x + (room ? 4 : -4), y: top + row * 13 + 11, "text-anchor": room ? "start" : "end", class: "ch-text ch-halo", text: words })]);\n'
            '  }\n'
            '\n'
            '  /* The marks of a chart from left to right: the words of the first stand\n'
            '   * highest, so that no line crosses the words of another. */\n'
            '  function inOrder(marks) { return marks.filter(function (e) { return e[0]; }).sort(function (a, b) { return a[0].value - b[0].value; }); }\n'
            '\n'
            '  /* A column of a class: square at the foot, with a gap to the next. */\n'
            '  function column(x0, x1, y0, y1, colour) {\n'
            '    var w = Math.max(0.6, x1 - x0 - (x1 - x0 > 4 ? 1.5 : 0.4));\n'
            '    return svg("rect", { x: x0, y: y1, width: w, height: Math.max(0, y0 - y1), fill: colour });\n'
            '  }\n'
            '\n'
            '  /* Every region as a dot, in the order of the table, with a line to the\n'
            '   * median; the lowest and those below the limit ringed and named; on the\n'
            '   * right the classes of the same values on the same axis. */\n'
            '  ChartFrame.prototype.draw_regions = function (width) {\n'
            '    var self = this, names = this.cells("name"), chroms = this.cells("chromosome"), heights = this.numbers("height");\n'
            '    var starts = this.cells("start"), ends = this.cells("end"), medians = this.cells("median"), shares = this.cells("share");\n'
            '    var solid = this.marked("solid"), dashed = this.marked("dashed"), labels = this.chart.labels, n = names.length;\n'
            '    /* no taller than half a screen, the key included */\n'
            '    var KEY = 46, height = this.paper ? 330 : Math.max(240, Math.min(460, Math.floor(window.innerHeight / 2) - KEY - 6));\n'
            '    var side = Math.min(120, width * 0.13), m = { left: 40, right: side + 14, top: 16, bottom: 20 };\n'
            '    var right = width - m.right, bottom = height - m.bottom, slot = (right - m.left) / Math.max(1, n);\n'
            '\n'
            '    /* A region far above the rest does not flatten the others: the axis ends\n'
            '     * above the rest, and that region stands at its edge with its value. */\n'
            '    var sorted = heights.slice().sort(function (a, b) { return a - b; }), typical = sorted[Math.floor(0.98 * (n - 1))];\n'
            '    var top = sorted[n - 1];\n'
            '    if (top > 1.6 * typical) { top = sorted.filter(function (v) { return v <= 1.6 * typical; }).pop(); }\n'
            '    top = Math.max(top * 1.06, solid ? solid.value * 1.1 : 0, dashed ? dashed.value * 1.2 : 0, 1);\n'
            '    function X(i) { return m.left + (i + 0.5) * slot; }\n'
            '    function Y(v) { return bottom - Math.min(v, top) / top * (bottom - m.top); }\n'
            '\n'
            '    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": this.chart.title });\n'
            '    /* the chromosomes: pale bands, each number once */\n'
            '    var bands = [], at = 0;\n'
            '    while (at < n) { var to = at; while (to < n && chroms[to] === chroms[at]) { to++; } bands.push([at, to, chroms[at].replace(/^chr/, "")]); at = to; }\n'
            '    bands.forEach(function (b, i) {\n'
            '      var x0 = m.left + b[0] * slot, x1 = m.left + b[1] * slot;\n'
            '      if (i % 2) { root.appendChild(svg("rect", { x: x0, y: m.top, width: x1 - x0, height: bottom - m.top, fill: CHART.band })); }\n'
            '      /* a number that has no room under its own band stands a line lower */\n'
            '      var tight = x1 - x0 < wide(b[2], 10.5) + 3;\n'
            '      root.appendChild(svg("text", { x: (x0 + x1) / 2, y: bottom + (tight && i % 2 ? 18 : 11), "text-anchor": "middle", class: "ch-axis", "data-chromosome": b[2], text: b[2] }));\n'
            '    });\n'
            '    ticks(top, 5).forEach(function (v) {\n'
            '      if (v > top) { return; }\n'
            '      root.appendChild(svg("line", { x1: m.left, x2: width - 4, y1: Y(v), y2: Y(v), stroke: CHART.grid }));\n'
            '      root.appendChild(svg("text", { x: m.left - 5, y: Y(v) + 3.5, "text-anchor": "end", class: "ch-axis", text: said(v) }));\n'
            '    });\n'
            '    root.appendChild(svg("text", { x: 2, y: 10, class: "ch-axis", text: labels.height || "" }));\n'
            '\n'
            '    /* which are named */\n'
            '    var lowest = heights.map(function (v, i) { return [v, i]; }).sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });\n'
            '    var named = {};\n'
            '    lowest.forEach(function (e, rank) { if (rank < self.chart.named || (dashed && e[0] < dashed.value)) { named[e[1]] = true; } });\n'
            '\n'
            '    var stems = svg("g", { class: "ch-stems" }), dots = svg("g", { class: "ch-dots" }), rings = svg("g", { class: "ch-rings" });\n'
            '    var words = svg("g", { class: "ch-names" }), taken = [], r = Math.max(1.8, Math.min(4, slot * 0.75));\n'
            '    var foot = solid ? Y(solid.value) : bottom;\n'
            '    names.forEach(function (name, i) {\n'
            '      var x = X(i), y = Y(heights[i]), over = heights[i] > top, lost = self.lost[name];\n'
            '      stems.appendChild(svg("line", { x1: x, x2: x, y1: foot, y2: y, stroke: lost ? CHART.second : CHART.mark, "stroke-width": 0.8, "stroke-opacity": 0.45 }));\n'
            '      var shape = over ? "M" + x + " " + (y - 5) + "l4.5 8h-9z"\n'
            '        : lost ? "M" + (x - r - 1) + " " + (y - r) + "h" + (2 * r + 2) + "l" + (-r - 1) + " " + (2 * r + 1.5) + "z" : null;\n'
            '      dots.appendChild(svg(shape ? "path" : "circle", shape\n'
            '        ? { d: shape, fill: lost ? CHART.second : CHART.mark, "data-region": name, "data-lost": lost ? "yes" : "no", "data-over": over ? "yes" : "no" }\n'
            '        : { cx: x, cy: y, r: r, fill: CHART.mark, "data-region": name, "data-lost": "no", "data-over": "no" }));\n'
            '      if (over) { words.appendChild(svg("text", { x: x + (x > right - 60 ? -8 : 8), y: y + 3, "text-anchor": x > right - 60 ? "end" : "start", class: "ch-text ch-halo", "data-over-value": name, text: name + " " + said(heights[i]) })); }\n'
            '      if (named[i]) {\n'
            '        rings.appendChild(svg("circle", { cx: x, cy: y, r: r + 3, fill: "none", stroke: CHART.ink, "stroke-width": 1.2, "data-ringed": name }));\n'
            '        taken.push([x - r - 4, y - r - 4, x + r + 4, y + r + 4]);\n'
            '      }\n'
            '    });\n'
            '    root.appendChild(stems);\n'
            '    /* The words of a line stand above or below it where they hide the fewest\n'
            '     * dots. */\n'
            '    var levels = svg("g", {});\n'
            '    [[solid, false], [dashed, true]].forEach(function (e) {\n'
            '      if (!e[0]) { return; }\n'
            '      var text = e[0].label + " " + said(e[0].value), w = wide(text) + 6, at = Y(e[0].value), best = null;\n'
            '      for (var x = m.left + 4; x + w < right; x += 8) {\n'
            '        [true, false].forEach(function (above) {\n'
            '          var y0 = above ? at - 14 : at + 2, hidden = 0;\n'
            '          heights.forEach(function (v, k) { if (X(k) > x - r && X(k) < x + w + r && Y(v) > y0 - r && Y(v) < y0 + 12 + r) { hidden++; } });\n'
            '          if (!best || hidden < best[0]) { best = [hidden, x, above]; }\n'
            '        });\n'
            '      }\n'
            '      best = best || [0, m.left + 4, true];\n'
            '      levels.appendChild(level(at, m.left, right, e[1], text, best[2], best[1]));\n'
            '      taken.push([best[1], best[2] ? at - 15 : at, best[1] + w, best[2] ? at : at + 15]);\n'
            '    });\n'
            '    root.appendChild(dots); root.appendChild(rings); root.appendChild(levels);\n'
            '\n'
            '    /* Names: each is tried close to its dot first, then further out, on\n'
            '     * either side, and stands where it meets no other name, no ring and no\n'
            '     * words of a line. What finds no room is written under the chart. */\n'
            '    var without = [];\n'
            '    Object.keys(named).map(Number).sort(function (a, b) { return heights[a] - heights[b]; }).forEach(function (i) {\n'
            '      var x = X(i), y = Y(heights[i]), w = wide(names[i]) + 6, spot = null;\n'
            '      for (var step = 0; step < 80 && !spot; step++) {\n'
            '        var d = step % 40, clear = step < 40;\n'
            '        [[1, 1], [-1, 1], [0, 1], [1, -1], [-1, -1], [0, -1]].some(function (s) {\n'
            '          var cy = y + s[1] * (r + 9 + d * 7), x0 = s[0] > 0 ? x + r + 2 + d * 2 : s[0] < 0 ? x - r - 2 - w - d * 2 : x - w / 2;\n'
            '          var box = [x0, cy - 6, x0 + w, cy + 6];\n'
            '          if (box[0] < m.left || box[2] > right || box[1] < m.top || box[3] > bottom) { return false; }\n'
            '          if (taken.some(function (t) { return box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1]; })) { return false; }\n'
            '          if (clear && heights.some(function (v, k) { return k !== i && X(k) > box[0] - r && X(k) < box[2] + r && Y(v) > box[1] - r && Y(v) < box[3] + r; })) { return false; }\n'
            '          spot = box; return true;\n'
            '        });\n'
            '      }\n'
            '      if (!spot) { without.push(i); return; }\n'
            '      taken.push(spot);\n'
            '      var mid = (spot[0] + spot[2]) / 2, near = Math.max(spot[0], Math.min(spot[2], x)), cy2 = (spot[1] + spot[3]) / 2;\n'
            '      if (Math.abs(cy2 - y) > r + 14 || Math.abs(near - x) > r + 8) {\n'
            '        words.appendChild(svg("line", { x1: x, y1: y + (cy2 > y ? r + 3 : -r - 3), x2: near, y2: cy2 > y ? spot[1] : spot[3], stroke: CHART.soft, "stroke-width": 0.7 }));\n'
            '      }\n'
            '      words.appendChild(svg("text", { x: mid, y: spot[3] - 2.5, "text-anchor": "middle", class: "ch-text ch-halo", "data-named": names[i], text: names[i] }));\n'
            '    });\n'
            '    root.appendChild(words);\n'
            '\n'
            '    /* the classes of the same values, on the same axis */\n'
            '    var step = ticks(top, 24)[1], classes = [], x0 = right + 12, most = 1;\n'
            '    heights.forEach(function (v) { var k = Math.floor(Math.min(v, top * 0.9999) / step); classes[k] = (classes[k] || 0) + 1; });\n'
            '    for (var c = 0; c < classes.length; c++) { most = Math.max(most, classes[c] || 0); }\n'
            '    var bars = svg("g", { class: "ch-classes" });\n'
            '    for (c = 0; c < classes.length; c++) {\n'
            '      if (!classes[c]) { continue; }\n'
            '      var ya = Y(c * step), yb = Y(Math.min(top, (c + 1) * step));\n'
            '      bars.appendChild(svg("rect", { x: x0, y: yb + 0.6, width: (width - 6 - x0) * classes[c] / most, height: Math.max(0.8, ya - yb - 1.2), fill: CHART.mark, "fill-opacity": 0.75, "data-from": c * step, "data-count": classes[c] }));\n'
            '    }\n'
            '    root.appendChild(bars);\n'
            '    root.appendChild(svg("line", { x1: x0, x2: x0, y1: m.top, y2: bottom, stroke: CHART.soft }));\n'
            '    root.appendChild(svg("text", { x: x0, y: 10, class: "ch-axis", text: labels.name || "" }));\n'
            '    root.appendChild(svg("text", { x: width - 6, y: bottom + 11, "text-anchor": "end", class: "ch-axis", text: "most " + most }));\n'
            '    [solid, dashed].forEach(function (v, i) {\n'
            '      if (v) { root.appendChild(svg("line", { x1: x0, x2: width - 4, y1: Y(v.value), y2: Y(v.value), stroke: CHART.ink, "stroke-width": 1.2, "stroke-dasharray": i ? "6 4" : null })); }\n'
            '    });\n'
            '    this.root.appendChild(root);\n'
            '\n'
            '    /* the key */\n'
            '    function sign(node, text) { return el("span", { class: "ch-key" }, [svg("svg", { width: 18, height: 14, "aria-hidden": "true" }, [node]), text]); }\n'
            '    var key = el("div", { class: "ch-legend" }, [\n'
            '      sign(svg("circle", { cx: 9, cy: 7, r: 3.5, fill: CHART.mark }), labels.data || "a region"),\n'
            '      this.chart.lost ? sign(svg("path", { d: "M4 3h10l-5 8z", fill: CHART.second }), labels.lost) : null,\n'
            '      sign(svg("circle", { cx: 9, cy: 7, r: 5, fill: "none", stroke: CHART.ink, "stroke-width": 1.2 }), labels.named || ""),\n'
            '      Object.keys(heights).some(function (i) { return heights[i] > top; }) ? sign(svg("path", { d: "M9 2l5 9h-10z", fill: CHART.mark }), "above the axis, with its value") : null]);\n'
            '    if (without.length) { key.appendChild(el("span", { class: "ch-without", text: "Ringed, no room for the name: " + without.map(function (i) { return names[i] + " " + said(heights[i]); }).join(", ") })); }\n'
            '    this.root.appendChild(key);\n'
            '    this.drawn.top = top; this.drawn.named = Object.keys(named).map(function (i) { return names[i]; }); this.drawn.without = without.map(function (i) { return names[i]; });\n'
            '\n'
            '    /* the pointer: the nearest region of its place on the axis */\n'
            '    function nearest(ev) {\n'
            '      var box = root.getBoundingClientRect(), x = ev.clientX - box.left, y = ev.clientY - box.top;\n'
            '      if (x < m.left || x > right || y < 0 || y > height) { return -1; }\n'
            '      var i = Math.max(0, Math.min(n - 1, Math.floor((x - m.left) / slot))), best = -1, least = 1e9;\n'
            '      for (var k = Math.max(0, i - 4); k <= Math.min(n - 1, i + 4); k++) {\n'
            '        var far = Math.pow(X(k) - x, 2) + Math.pow((Y(heights[k]) - y) / 3, 2);\n'
            '        if (far < least) { least = far; best = k; }\n'
            '      }\n'
            '      return best;\n'
            '    }\n'
            '    root.addEventListener("mousemove", function (ev) {\n'
            '      var i = nearest(ev);\n'
            '      if (i < 0) { self.hide(); root.style.cursor = ""; return; }\n'
            '      root.style.cursor = "pointer";\n'
            '      self.show(X(i), Y(heights[i]), names[i], [["Position", chroms[i] + ":" + thousands(starts[i]) + "-" + thousands(ends[i])], [labels.height || "Mean depth", said(heights[i])]]\n'
            '        .concat(medians ? [[labels.median || "Median", said(medians[i])]] : [], shares ? [[labels.share || "Share", said(shares[i]) + " %"]] : [],\n'
            '          self.lost[names[i]] ? [[labels.lost, self.lost[names[i]]]] : []));\n'
            '    });\n'
            '    root.addEventListener("mouseleave", function () { self.hide(); });\n'
            '    root.addEventListener("click", function (ev) {\n'
            '      var i = nearest(ev), frame = frames[self.chart.data];\n'
            '      if (i >= 0 && frame) { frame.goTo(i); }\n'
            '    });\n'
            '  };\n'
            '\n'
            '  /* The share of the bases at or above each depth. */\n'
            '  ChartFrame.prototype.draw_share = function (width) {\n'
            '    var self = this, depths = this.numbers("depth"), shares = this.numbers("height"), solid = this.marked("solid"), dashed = this.marked("dashed");\n'
            '    width = Math.min(width, 760);\n'
            '    var height = 250, m = { left: 40, right: 14, top: 34, bottom: 32 }, right = width - m.right, bottom = height - m.bottom;\n'
            '    var last = depths.length - 1;\n'
            '    for (var k = 0; k < depths.length; k++) { if (shares[k] < 0.5) { last = k; break; } }\n'
            '    /* a few very deep regions do not stretch the axis: it ends at three times\n'
            '     * the median, and what lies beyond is said */\n'
            '    var end = Math.max(solid ? Math.min(depths[last], solid.value * 3) : depths[last], dashed ? dashed.value * 1.2 : 1);\n'
            '    function X(v) { return m.left + v / end * (right - m.left); }\n'
            '    function Y(v) { return bottom - v / 100 * (bottom - m.top); }\n'
            '    function at(v) { var i = 0; while (i < depths.length - 1 && depths[i] < v) { i++; } return depths[i] < v ? 0 : shares[i]; }\n'
            '    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": this.chart.title });\n'
            '    [0, 25, 50, 75, 100].forEach(function (v) {\n'
            '      root.appendChild(svg("line", { x1: m.left, x2: right, y1: Y(v), y2: Y(v), stroke: CHART.grid }));\n'
            '      root.appendChild(svg("text", { x: m.left - 5, y: Y(v) + 3.5, "text-anchor": "end", class: "ch-axis", text: v + "%" }));\n'
            '    });\n'
            '    ticks(end, 8).forEach(function (v) { if (v <= end) { root.appendChild(svg("text", { x: X(v), y: bottom + 13, "text-anchor": "middle", class: "ch-axis", text: said(v) })); } });\n'
            '    root.appendChild(svg("text", { x: (m.left + right) / 2, y: height - 4, "text-anchor": "middle", class: "ch-axis", text: this.chart.labels.depth || "" }));\n'
            '    var path = "";\n'
            '    for (k = 0; k < depths.length && depths[k] <= end; k++) { path += (k ? "L" : "M") + X(depths[k]).toFixed(1) + " " + Y(shares[k]).toFixed(1); }\n'
            '    root.appendChild(svg("path", { d: path, fill: "none", stroke: CHART.mark, "stroke-width": 2, "stroke-linejoin": "round", class: "ch-curve" }));\n'
            '    inOrder([[solid, false], [dashed, true]]).forEach(function (e, row) {\n'
            '      root.appendChild(mast(X(e[0].value), 2, bottom, right, e[1], e[0].label + " " + said(e[0].value) + ": " + said(at(e[0].value)) + "%", row));\n'
            '      root.appendChild(svg("circle", { cx: X(e[0].value), cy: Y(at(e[0].value)), r: 4, fill: CHART.mark, stroke: "#fff", "stroke-width": 2 }));\n'
            '    });\n'
            '    this.root.appendChild(root);\n'
            '    if (depths[depths.length - 1] > end && at(end) > 0) { this.root.appendChild(el("p", { class: "ch-beyond", text: "Beyond the axis: " + said(at(end)) + "% of the panel bases, at " + said(end) + "x or more." })); }\n'
            '    this.drawn.end = end;\n'
            '    root.addEventListener("mousemove", function (ev) {\n'
            '      var x = ev.clientX - root.getBoundingClientRect().left, d = Math.round((x - m.left) / (right - m.left) * end);\n'
            '      if (d < 0 || d > end) { self.hide(); return; }\n'
            '      self.show(X(d), Y(at(d)), said(d) + "x or more", [["Share of the panel bases", said(at(d)) + " %"]]);\n'
            '    });\n'
            '    root.addEventListener("mouseleave", function () { self.hide(); });\n'
            '  };\n'
            '\n'
            '  /* One panel of classes, or two on the same axis: how many, and what they\n'
            '   * weigh. */\n'
            '  ChartFrame.prototype.draw_classes = function (width) {\n'
            '    var self = this, from = this.numbers("from"), below = this.numbers("below"), log = this.chart.axis === "log";\n'
            '    var on = this.cells("on_axis"), labels = this.chart.labels, panels = this.chart.columns.weight ? ["count", "weight"] : ["count"];\n'
            '    var rows = from.map(function (_v, i) { return i; }).filter(function (i) { return !on || on[i] === "yes"; });\n'
            '    var marks = inOrder([[this.marked("solid"), false], [this.marked("second_line"), false], [this.marked("limit"), true]]);\n'
            '    var narrow = width < 700 && !this.paper, wide = panels.length > 1 && !narrow ? Math.floor((width - 16) / 2) : Math.min(width, 760);\n'
            '    var holder = el("div", { class: "ch-panels" }), two = this.numbers("second_count"), split = two && two.some(function (v) { return !isNaN(v); });\n'
            '    this.drawn.panels = [];\n'
            '    if (!rows.length) { this.root.appendChild(el("p", { class: "cr-empty", text: "The table holds no class to draw." })); return; }\n'
            '    var lo = from[rows[0]], hi = below[rows[rows.length - 1]];\n'
            '    panels.forEach(function (part) {\n'
            '      var values = self.numbers(part), other = split ? self.numbers("second_" + part) : null;\n'
            '      var height = 230, m = { left: 46, right: 12, top: 18 + 13 * marks.length, bottom: 32 }, right = wide - m.right, bottom = height - m.bottom;\n'
            '      var most = Math.max.apply(null, rows.map(function (i) { return values[i]; })) || 1;\n'
            '      function X(v) { return m.left + (log ? Math.log(v / lo) / Math.log(hi / lo) : (v - lo) / (hi - lo)) * (right - m.left); }\n'
            '      function Y(v) { return bottom - v / most * (bottom - m.top); }\n'
            '      var root = svg("svg", { width: wide, height: height, viewBox: "0 0 " + wide + " " + height, role: "img", "data-panel": part, "aria-label": self.chart.title + ": " + (labels[part] || part) });\n'
            '      ticks(most, 4).forEach(function (v) {\n'
            '        if (v > most) { return; }\n'
            '        root.appendChild(svg("line", { x1: m.left, x2: right, y1: Y(v), y2: Y(v), stroke: CHART.grid }));\n'
            '        root.appendChild(svg("text", { x: m.left - 5, y: Y(v) + 3.5, "text-anchor": "end", class: "ch-axis", text: short(v) }));\n'
            '      });\n'
            '      (log ? [1, 2, 5].reduce(function (out, k) { for (var p = 1; p < 1e8; p *= 10) { out.push(k * p); } return out; }, []) : ticks(hi, 10))\n'
            '        .filter(function (v) { return v >= lo && v <= hi; }).forEach(function (v) {\n'
            '          root.appendChild(svg("line", { x1: X(v), x2: X(v), y1: bottom, y2: bottom + 3, stroke: CHART.soft }));\n'
            '          root.appendChild(svg("text", { x: X(v), y: bottom + 14, "text-anchor": "middle", class: "ch-axis", text: short(v) }));\n'
            '        });\n'
            '      root.appendChild(svg("text", { x: (m.left + right) / 2, y: height - 4, "text-anchor": "middle", class: "ch-axis", text: labels.from || "" }));\n'
            '      root.appendChild(svg("text", { x: 2, y: 10, class: "ch-text", text: labels[part] || part }));\n'
            '      var bars = svg("g", { class: "ch-bars" });\n'
            '      rows.forEach(function (i) {\n'
            '        var low = other ? other[i] || 0 : 0;\n'
            '        if (low) { bars.appendChild(column(X(from[i]), X(below[i]), bottom, Y(low), CHART.second)); }\n'
            '        if (values[i] - low > 0) { bars.appendChild(column(X(from[i]), X(below[i]), Y(low), Y(values[i]), CHART.mark)); }\n'
            '      });\n'
            '      root.appendChild(bars);\n'
            '      root.appendChild(svg("line", { x1: m.left, x2: right, y1: bottom, y2: bottom, stroke: CHART.soft }));\n'
            '      marks.forEach(function (e, row) {\n'
            '        if (e[0].value < lo || e[0].value > hi) { return; }\n'
            '        root.appendChild(mast(X(e[0].value), 14, bottom, right, e[1], e[0].label + " " + said(e[0].value), row));\n'
            '      });\n'
            '      holder.appendChild(root);\n'
            '      self.drawn.panels.push(part);\n'
            '      root.addEventListener("mousemove", function (ev) {\n'
            '        var box = root.getBoundingClientRect(), x = ev.clientX - box.left, i = -1;\n'
            '        rows.forEach(function (k) { if (x >= X(from[k]) && x < X(below[k])) { i = k; } });\n'
            '        if (i < 0) { self.hide(); return; }\n'
            '        var off = root.offsetLeft === undefined ? box.left - self.root.getBoundingClientRect().left : root.offsetLeft;\n'
            '        self.show(off + X(from[i]), Y(values[i]), said(from[i]) + " to " + said(below[i]), [[labels[part] || part, said(values[i])]].concat(other ? [[labels.second_count, said(other[i] || 0)]] : []));\n'
            '      });\n'
            '      root.addEventListener("mouseleave", function () { self.hide(); });\n'
            '    });\n'
            '    this.root.appendChild(holder);\n'
            '    if (split) {\n'
            '      this.root.appendChild(el("div", { class: "ch-legend" }, [["mark", labels.first || "kept"], ["second", labels.second_count]].map(function (e) {\n'
            '        return el("span", { class: "ch-key" }, [svg("svg", { width: 18, height: 14 }, [svg("rect", { x: 3, y: 2, width: 12, height: 10, fill: CHART[e[0]] })]), e[1]]);\n'
            '      })));\n'
            '    }\n'
            '    if (on) {\n'
            '      var counts = this.numbers("count"), under = 0, over = 0;\n'
            '      from.forEach(function (v, i) { if (on[i] === "yes") { return; } if (v < lo) { under += counts[i]; } else { over += counts[i]; } });\n'
            '      this.drawn.under = under; this.drawn.over = over;\n'
            '      this.root.appendChild(el("p", { class: "ch-beyond", text: "Beyond the axis: " + said(under) + " reads below " + said(lo) + ", " + said(over) + " at or above " + said(hi) + "." }));\n'
            '    }\n'
            '  };\n',
        ),
        (
            '      Object.keys(figures).forEach(function (id) { figures[id].draw(); });\n'
            '    };\n',
            '      Object.keys(figures).forEach(function (id) { figures[id].draw(); });\n'
            '      lostAgain();\n'
            '    };\n',
        ),
        (
            '    Object.keys(figures).forEach(function (f) { if (figures[f].fig.tab === id) { figures[f].draw(); } });\n'
            '    /* A view of pages is given its page when its tab is first opened. */\n',
            '    Object.keys(figures).forEach(function (f) { if (figures[f].fig.tab === id) { figures[f].draw(); } });\n'
            '    Object.keys(drawnCharts).forEach(function (c) { if (drawnCharts[c].chart.tab === id) { drawnCharts[c].draw(); } });\n'
            '    /* A view of pages is given its page when its tab is first opened. */\n',
        ),
        (
            '    });\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".pv[data-view]"), function (view) {\n',
            '    });\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".ch[data-chart]"), function (root) {\n'
            '      var chart = (manifest.charts || []).filter(function (c) { return c.id === root.getAttribute("data-chart"); })[0];\n'
            '      if (chart && chart.status === "built") { drawnCharts[chart.id] = new ChartFrame(root, chart); }\n'
            '    });\n'
            '    Array.prototype.forEach.call(document.querySelectorAll(".pv[data-view]"), function (view) {\n',
        ),
        (
            '    window.REPORT_PAGE = { frames: frames, tables: tables, figures: figures, selection: function () { return selection; },\n',
            '    window.REPORT_PAGE = { frames: frames, tables: tables, figures: figures, charts: drawnCharts, selection: function () { return selection; },\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'import igv_pages  # noqa: E402\n'
            'import overview  # noqa: E402\n',
            'import igv_pages  # noqa: E402\n'
            'import charts  # noqa: E402\n'
            'import overview  # noqa: E402\n',
        ),
        (
            'PICTURES = "pictures"\n'
            'TAB_PICTURES = "tab"\n'
            '# The columns of a table that lists the pages of other tables (rule index_of).\n',
            'PICTURES = "pictures"\n'
            '# The columns of a table that lists the pages of other tables (rule index_of).\n',
        ),
        (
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
            '    return entries\n',
            'def marked_thousands(text):\n'
            '    """A text with the marks of the thousands in its whole numbers of five\n'
            '    digits and more; the cell itself is not changed."""\n'
            '    return re.sub(r"(?<![\\w.,:-])\\d{4,}(?![\\w,:-]|\\.\\d)", lambda m: f"{int(m.group()):,}", str(text))\n',
        ),
        (
            '        entry["line"] = fill(part("folded")[0][1], figures, f"{where}, folded")\n',
            '        folded = dict(part("folded"))\n'
            '        entry["line"] = fill(folded["line"], figures, f"{where}, folded")\n'
            '        # the words of a button that unfolds it, and of the same button when\n'
            '        # it is open; a table without them has the line alone\n'
            '        entry["button"] = [folded["show"], folded["hide"]] if "show" in folded and "hide" in folded else None\n',
        ),
        (
            '             for view in cfg.page_views]\n'
            '    pictures = build_tab_pictures(cfg, inputs, out, wording, run_state)\n'
            '    try:\n'
            '        blocks = overview.read(args.assets, cfg)\n'
            '        final = overview.read_final(args.assets, cfg)\n',
            '             for view in cfg.page_views]\n'
            '    try:\n'
            '        blocks = overview.read(args.assets, cfg)\n'
            '        tab_blocks = overview.read(args.assets, cfg, overview.TAB_FILE)\n'
            '        final = overview.read_final(args.assets, cfg)\n',
        ),
        (
            '        cfg.files["overview"] = args.assets / overview.FILE\n'
            '    if final is not None:\n',
            '        cfg.files["overview"] = args.assets / overview.FILE\n'
            '    if tab_blocks is not None:\n'
            '        cfg.files["tab_blocks"] = args.assets / overview.TAB_FILE\n'
            '    if final is not None:\n',
        ),
        (
            '                              f"{shown[\'source\'][\'sha256\']}\\n".encode())\n'
            '    for picture in pictures:\n'
            '        if picture["status"] == "built":\n'
            '            digest.update(f"{picture[\'id\']}\\t{picture[\'source\'][\'sha256\']}\\n".encode())\n'
            '    published = (getattr(args, "published", None) or "").strip()\n',
            '                              f"{shown[\'source\'][\'sha256\']}\\n".encode())\n'
            '    published = (getattr(args, "published", None) or "").strip()\n',
        ),
        (
            '             "pictures": [x["id"] for x in pictures if x["tab"] == t["id"]],\n',
            '             "charts": [c["id"] for c in cfg.charts if c["tab"] == t["id"]],\n',
        ),
        (
            '        "tab_pictures": pictures, "published": published}\n',
            '        "published": published}\n',
        ),
        (
            '            words) if blocks is not None else None\n'
            '        manifest["final"] = overview.build_final(\n'
            '            final, held, entries, stated, report_values(manifest)) if final is not None else None\n'
            '    except overview.OverviewError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n',
            '            words) if blocks is not None else None\n'
            '        manifest["tab_blocks"] = overview.build(\n'
            '            tab_blocks, cfg, held, entries, stated, report_values(manifest),\n'
            '            words, overview.TAB_FILE) if tab_blocks is not None else None\n'
            '        manifest["charts"] = charts.build(cfg.charts, held, entries, stated, report_values(manifest))\n'
            '        manifest["final"] = overview.build_final(\n'
            '            final, held, entries, stated, report_values(manifest)) if final is not None else None\n'
            '    except (overview.OverviewError, charts.ChartError) as exc:\n'
            '        raise BuildError(str(exc)) from exc\n',
        ),
        (
            '                      autoescape=True, undefined=StrictUndefined)\n'
            '    # A tab shows its tables, its figures and its views of pages in one\n'
            '    # order (order of report_tables.tsv, of report_figures.tsv and of\n'
            '    # report_page_views.tsv).\n',
            '                      autoescape=True, undefined=StrictUndefined)\n'
            '    env.filters["marked"] = marked_thousands\n'
            '    # A tab shows its tables, its figures and its views of pages in one\n'
            '    # order (order of report_tables.tsv, of report_figures.tsv, of\n'
            '    # report_page_views.tsv, of report_charts.tsv, and block_order of\n'
            '    # report_tab_blocks.tsv).\n',
        ),
        (
            '        [dict(x, is_figure=False, is_view=False, is_picture=False) for x in tables if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=True, is_view=False, is_picture=False) for x in figures if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=False, is_view=True, is_picture=False) for x in views if x["tab"] == t["id"]]\n'
            '        + [dict(x, is_figure=False, is_view=False, is_picture=True) for x in pictures if x["tab"] == t["id"]],\n'
            '        key=lambda x: (x["order"], x["is_figure"], x["is_view"], x["is_picture"])) for t in tabs}\n',
            '        [dict(x, what=what) for what, listed in (("table", tables), ("figure", figures), ("view", views),\n'
            '                                                 ("block", manifest["tab_blocks"] or []), ("chart", manifest["charts"]))\n'
            '         for x in listed if x["tab"] == t["id"]],\n'
            '        key=lambda x: (x["order"], x["what"])) for t in tabs}\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            'import igv_pages  # noqa: E402\n'
            'import overview  # noqa: E402\n',
            'import igv_pages  # noqa: E402\n'
            'import charts  # noqa: E402\n'
            'import overview  # noqa: E402\n',
        ),
        (
            '        blocks = overview.read(Path(assets), cfg)\n'
            '        want = None if blocks is None else json.loads(json.dumps(overview.build(\n'
            '            blocks, cfg, held, {t["id"]: t for t in manifest.get("tables", [])},\n'
            '            manifest.get("stated") or {}, build_report.report_values(manifest), words)))\n',
            '        want = {}\n'
            '        for name, file in (("overview", overview.FILE), ("tab_blocks", overview.TAB_FILE)):\n'
            '            blocks = overview.read(Path(assets), cfg, file)\n'
            '            want[name] = None if blocks is None else json.loads(json.dumps(overview.build(\n'
            '                blocks, cfg, held, {t["id"]: t for t in manifest.get("tables", [])},\n'
            '                manifest.get("stated") or {}, build_report.report_values(manifest), words, file)))\n',
        ),
        (
            '    if manifest.get("overview") != want:\n'
            '        problems.add("overview", "it does not state what the tables of the report hold")\n'
            '    if manifest.get("final") != want_final:\n',
            '    if manifest.get("overview") != want["overview"]:\n'
            '        problems.add("overview", "it does not state what the tables of the report hold")\n'
            '    if manifest.get("tab_blocks") != want["tab_blocks"]:\n'
            '        problems.add("blocks of a tab", "they do not state what the tables of the report hold")\n'
            '    if manifest.get("final") != want_final:\n',
        ),
        (
            'def check_tab_pictures(report, manifest, cfg, inputs, problems):\n'
            '    """The pictures of the tabs that belong to no row are the files given."""\n'
            '    entries = manifest.get("tab_pictures") or []\n'
            '    if [p["id"] for p in entries] != [p["id"] for p in cfg.tab_pictures]:\n'
            '        problems.add("tab pictures", "they are not those of the asset table")\n',
            'def check_charts(manifest, cfg, held, problems):\n'
            '    """The charts: worked out again from the asset table and the tables as the\n'
            '    page holds them, the columns they draw and the values they mark are the\n'
            '    same."""\n'
            '    try:\n'
            '        want = json.loads(json.dumps(charts.build(\n'
            '            cfg.charts, held, {t["id"]: t for t in manifest.get("tables", [])},\n'
            '            manifest.get("stated") or {}, build_report.report_values(manifest))))\n'
            '    except (charts.ChartError, overview.OverviewError, KeyError) as exc:\n'
            '        problems.add("charts", f"they cannot be worked out again: {exc}")\n',
        ),
        (
            '    for entry, wanted in zip(entries, cfg.tab_pictures):\n'
            '        given = inputs.get(wanted["kind"], [])\n'
            '        if (entry.get("status") == "built") != bool(given) or (not given and not entry.get("reason")):\n'
            '            problems.add(f"picture {wanted[\'id\']}", f"{len(given)} file(s) were given and it is "\n'
            '                                                    f"{entry.get(\'status\')!r}")\n'
            '            continue\n'
            '        if given:\n'
            '            path = Path(report) / (entry.get("file") or "")\n'
            '            if not path.is_file() or column_store.sha256_file(path) != column_store.sha256_file(given[0]):\n'
            '                problems.add(f"picture {wanted[\'id\']}", "it is not the file given")\n',
            '    if manifest.get("charts") != want:\n'
            '        problems.add("charts", "what they draw is not what the asset table and the tables of the report give")\n',
        ),
        (
            '    check_tab_pictures(report, manifest, cfg, inputs, problems)\n',
            '    check_charts(manifest, cfg, held, problems)\n',
        ),
    ],
    'bin/report_builder/final_report.py': [
        (
            '            if row is None:\n'
            '                missing.append({"table": spec["id"], "key": key})\n'
            '                continue\n'
            '            cells = [cells_of[name][row] for name in spec["final_columns"]]\n',
            '            if row is None:\n'
            '                missing.append({"table": spec["id"], "key": key})\n'
            '                continue\n'
            '            if follows and follows["table"] in chosen \\\n'
            '                    and cells_of[follows["column"]][row] != chosen[follows["table"]]:\n'
            '                not_chosen.append({\n'
            '                    "table": spec["id"], "key": key, "belongs": cells_of[follows["column"]][row],\n'
            '                    "of": follows["table"], "title": titles.get(follows["table"], follows["table"]),\n'
            '                    "chosen": chosen[follows["table"]]})\n'
            '                continue\n'
            '            cells = [cells_of[name][row] for name in spec["final_columns"]]\n',
        ),
    ],
    'bin/report_builder/overview.py': [
        (
            '              stated NAME           what the run states (--state)\n'
            '              report NAME           of the report itself: build, builder,\n',
            '              stated NAME           what the run states (--state)\n'
            '              "WORDS" and one of these    the words stand before the value; both\n'
            '                    are left out where the value is not applicable\n'
            '              report NAME           of the report itself: build, builder,\n',
        ),
        (
            'An item whose table is not in the report reads "not run".\n'
            '\n',
            'An item whose table is not in the report reads "not run".\n'
            '\n'
            'The blocks of any other tab (assets/report_tab_blocks.tsv) have the same\n'
            'columns and rules; block_order is their place among the tables of the tab, and\n'
            'a block of the shape rows is left out of the page while no row meets it.\n'
            '\n',
        ),
        (
            'NOT_RUN = "not run"\n'
            'NOT_STATED = "not stated"\n'
            'FILE = "report_overview.tsv"\n'
            'COLUMNS = ["block", "block_order", "block_title", "shape", "width", "item", "order", "label",\n',
            'NOT_RUN = "not run"\n'
            'NOT_APPLICABLE = "not applicable"\n'
            'NOT_STATED = "not stated"\n'
            'FILE = "report_overview.tsv"\n'
            'TAB_FILE = "report_tab_blocks.tsv"\n'
            'COLUMNS = ["block", "block_order", "block_title", "shape", "width", "item", "order", "label",\n',
        ),
        (
            'LOOK = re.compile(r"^([a-z]+) unless (.+)$")\n'
            'REPORT_VALUES = ("build", "builder", "panel", "igv.js")\n',
            'LOOK = re.compile(r"^([a-z]+) unless (.+)$")\n'
            'WORDS = re.compile(r\'^"([^"]+)" (.+)$\')\n'
            'REPORT_VALUES = ("build", "builder", "panel", "igv.js")\n',
        ),
        (
            '    text = text.strip()\n'
            '    found = CELL.match(text)\n',
            '    text = text.strip()\n'
            '    before = WORDS.match(text)\n'
            '    if before:\n'
            '        return dict(parse_value(before.group(2), tables, where), words=before.group(1))\n'
            '    found = CELL.match(text)\n',
        ),
        (
            'def read(assets, cfg):\n',
            'def read(assets, cfg, file=FILE):\n',
        ),
        (
            '    path = assets / FILE\n',
            '    path = assets / file\n',
        ),
        (
            '        where = f"{FILE}, {row[\'block\']}.{row[\'item\']}"\n',
            '        where = f"{file}, {row[\'block\']}.{row[\'item\']}"\n',
        ),
        (
            '                raise OverviewError(f"{where}: it links to {row[\'tab\']}, and {table[\'id\']} is on {table[\'tab\']}")\n'
            '        if row["shape"] in ("rows", "tabs") and block["items"]:\n',
            '                raise OverviewError(f"{where}: it links to {row[\'tab\']}, and {table[\'id\']} is on {table[\'tab\']}")\n'
            '        if file == TAB_FILE and any(i["tab"] != row["tab"] for i in block["items"]):\n'
            '            raise OverviewError(f"{where}: a block stands on one tab")\n'
            '        if row["shape"] in ("rows", "tabs") and block["items"]:\n',
        ),
        (
            'def value_of(value, held, entries, stated, about, where) -> dict:\n'
            '    """{text} of a value; one that follows a choice also has {table, column,\n',
            'def value_of(value, held, entries, stated, about, where) -> dict:\n'
            '    """The value of an item, with the words that stand before it."""\n'
            '    made = plain_value(value, held, entries, stated, about, where)\n'
            '    if value.get("words"):\n'
            '        made["text"] = None if made["text"] == NOT_APPLICABLE else f"{value[\'words\']} {made[\'text\']}"\n'
            '    return made\n'
            '\n'
            '\n'
            'def plain_value(value, held, entries, stated, about, where) -> dict:\n'
            '    """{text} of a value; one that follows a choice also has {table, column,\n',
        ),
        (
            'def build(blocks, cfg, held, entries, stated, about, words) -> list:\n',
            'def build(blocks, cfg, held, entries, stated, about, words, file=FILE) -> list:\n',
        ),
        (
            '        entry = {name: block[name] for name in ("id", "title", "shape", "width")}\n'
            '        entry["items"] = []\n',
            '        entry = {name: block[name] for name in ("id", "title", "shape", "width")}\n'
            '        if file == TAB_FILE:\n'
            '            entry.update(tab=block["items"][0]["tab"], order=block["order"])\n'
            '        entry["items"] = []\n',
        ),
        (
            '            where = f"{FILE}, {block[\'id\']}.{item[\'id\']}"\n',
            '            where = f"{file}, {block[\'id\']}.{item[\'id\']}"\n',
        ),
        (
            '                made["under"] = value_of(item["under"], held, entries, stated, about, where) if item["under"] else None\n'
            '            entry["items"].append(made)\n',
            '                made["under"] = value_of(item["under"], held, entries, stated, about, where) if item["under"] else None\n'
            '                if made["under"] and made["under"]["text"] is None:\n'
            '                    made["under"] = None\n'
            '            entry["items"].append(made)\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '  assets/report_tab_pictures.tsv   the pictures of each tab\n',
            '  assets/report_charts.tsv         the charts of each tab (charts.py)\n',
        ),
        (
            'FORM_COLUMNS = ["table", "rule", "value", "about"]\n'
            'TAB_PICTURE_COLUMNS = ["picture", "tab", "order", "title", "kind", "caption"]\n'
            'INDEX_OF = re.compile(r"^([a-z][a-z0-9_]*) as (.+?) label ([A-Za-z0-9_|]+)$")\n',
            'FORM_COLUMNS = ["table", "rule", "value", "about"]\n'
            'INDEX_OF = re.compile(r"^([a-z][a-z0-9_]*) as (.+?) label ([A-Za-z0-9_|]+)$")\n',
        ),
        (
            '        self.tab_pictures = []\n'
            '        self.read_tab_pictures(names)\n',
            '        # it reads this module, so it is read here and not at the head\n'
            '        import charts\n'
            '        try:\n'
            '            self.charts = charts.read(self)\n'
            '        except (charts.ChartError, charts.overview.OverviewError) as exc:\n'
            '            raise ConfigError(str(exc)) from exc\n',
        ),
        (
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
            '\n'
            '    def check_events(self, table, form, spec, where):\n',
        ),
    ],
    'bin/report_builder/templates/index.html.j2': [
        (
            '   A picture that belongs to no row of a table (assets/report_tab_pictures.tsv)\n'
            '   stands among the tables of its tab. #}\n'
            '{#- A value of the Overview: a link to the tab that holds it. -#}\n'
            '{%- macro stated(item, value, part) -%}\n',
            '   A block of figures (assets/report_tab_blocks.tsv) and a chart\n'
            '   (assets/report_charts.tsv) stand among the tables of their tab. #}\n'
            '{#- A value of the Overview: a link to the tab that holds it; of a block on its own tab: no link. -#}\n'
            '{%- macro stated(item, value, part, marked=false, linked=true) -%}\n'
            '{%- set text = value.text | marked if marked else value.text %}\n'
            '{%- if linked -%}\n',
        ),
        (
            '{%- if value.table is defined %} data-chosen-of="{{ value.table }}" data-chosen-column="{{ value.column }}"{% endif %}>{{ value.text }}</a>\n',
            '{%- if value.table is defined %} data-chosen-of="{{ value.table }}" data-chosen-column="{{ value.column }}"{% endif %}>{{ text }}</a>\n'
            '{%- else -%}\n'
            '<span class="ov-value {{ styles[item.style] if part == "value" else "" }}" title="{{ item.about }}"\n'
            '{%- if value.table is defined %} data-chosen-of="{{ value.table }}" data-chosen-column="{{ value.column }}"{% endif %}>{{ text }}</span>\n'
            '{%- endif -%}\n'
            '{%- endmacro %}\n'
            '{#- One block: of the Overview, or of another tab. -#}\n'
            '{%- macro block_of(block, linked=true) %}\n'
            '        <section class="ov-block" data-block="{{ block.id }}" style="grid-column: span {{ block.width }}">\n'
            '          <h3>{{ block.title }}</h3>\n'
            '{%- if block.shape == "cards" %}\n'
            '          <div class="ov-cards">\n'
            '{%- for item in block["items"] %}\n'
            '            <div class="ov-card" data-item="{{ item.id }}">\n'
            '              <div class="ov-label" title="{{ item.about }}">{{ item.label }}</div>\n'
            '              {{ stated(item, item.value, "value", true, linked) }}\n'
            '{%- if item.under %}\n'
            '              <div class="ov-under">{{ stated(item, item.under, "under", true, linked) }}</div>\n'
            '{%- endif %}\n'
            '            </div>\n'
            '{%- endfor %}\n'
            '          </div>\n'
            '{%- elif block.shape == "lines" %}\n'
            '          <dl class="ov-lines">\n'
            '{%- for item in block["items"] %}\n'
            '            <dt title="{{ item.about }}">{{ item.label }}</dt>\n'
            '            <dd data-item="{{ item.id }}">{{ stated(item, item.value, "value", false, linked) }}{% if item.under %} <span class="ov-under">{{ stated(item, item.under, "under", false, linked) }}</span>{% endif %}</dd>\n'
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
            '              <tr>{% for cell in row %}<td>{% if loop.first and linked %}<a href="#tab={{ item.tab }}" data-goto="{{ item.tab }}" title="{{ item.about }}">{{ cell }}</a>{% else %}{{ cell }}{% endif %}</td>{% endfor %}</tr>\n'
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
            '        </section>\n',
        ),
        (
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
            '        </section>\n',
            '{{ block_of(block) }}\n',
        ),
        (
            '{%- if table.is_picture %}\n'
            '      <section class="cr-table cr-tabpicture" id="picture-{{ table.id }}">\n'
            '        <h3>{{ table.title }}</h3>\n'
            '        <p class="cr-about">{{ table.caption }}</p>\n'
            '{%- if table.status == "built" %}\n'
            '        <img class="cr-picture" loading="lazy" src="{{ table.file }}" alt="{{ table.title }}">\n'
            '{%- else %}\n'
            '        <p class="cr-empty" data-status="{{ table.status }}">{{ table.status }}: {{ table.reason }}</p>\n'
            '{%- endif %}\n',
            '{%- if table.what == "block" %}\n'
            '{%- if table.shape != "rows" or table["items"][0].rows %}\n'
            '      <div class="ov cr-tabblock{{ " cr-raised" if table.shape == "rows" else "" }}" id="block-{{ table.id }}">{{ block_of(table, false) }}\n'
            '      </div>\n'
            '{%- endif %}\n'
            '{%- elif table.what == "chart" %}\n'
            '      <section class="cr-table cr-chart" id="chart-{{ table.id }}">\n'
            '        <h3>{{ table.title }}</h3>\n'
            '        <p class="cr-about">{{ table.about }}</p>\n'
            '{%- if table.status == "built" %}\n'
            '        <div class="ch" data-chart="{{ table.id }}"><p class="cr-empty">Loading the chart.</p></div>\n'
            '{%- else %}\n'
            '        <p class="cr-empty" data-status="{{ table.status }}">{{ table.status }}: the table {{ titles[table.data] }} is not in this report</p>\n'
            '{%- endif %}\n',
        ),
        (
            '{%- elif table.is_view %}\n',
            '{%- elif table.what == "view" %}\n',
        ),
        (
            '{%- elif table.is_figure %}\n',
            '{%- elif table.what == "figure" %}\n',
        ),
        (
            '          <summary>{{ form.line }}</summary>\n',
            '          <summary>{{ form.line }}{% if form.button %} <span class="btn btn-sm btn-outline-secondary cr-unfold"><span class="cr-when-shut">{{ form.button[0] }}</span><span class="cr-when-open">{{ form.button[1] }}</span></span>{% endif %}</summary>\n',
        ),
    ],
    'conf/envs.config': [
        (
            '    withName: QC_ONTARGET          { conda = params.conda_awgs_sv }\n'
            '    withName: FOCAL_INTRAGENIC_DUP { conda = params.conda_awgs_sv }   // needs pysam\n',
            '    withName: QC_ONTARGET          { conda = params.conda_awgs_sv }\n'
            "    withName: 'QC_RUN_READS|QC_FIGURES' { conda = params.conda_awgs_sv }\n"
            '    withName: FOCAL_INTRAGENIC_DUP { conda = params.conda_awgs_sv }   // needs pysam\n',
        ),
    ],
    'conf/modules.config': [
        (
            '    }\n'
            '    withName: QC_ONTARGET {\n'
            '        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: \'copy\', overwrite: true ]\n',
            '    }\n'
            '    // What QC_FIGURES counts from stays in the work folder.\n'
            '    withName: QC_ONTARGET {\n'
            '        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: \'copy\', overwrite: true,\n'
            "                       saveAs: { fn -> fn.endsWith('.depth_counts.bed.gz') || fn.endsWith('.panel_reads.tsv.gz') ? null : fn } ]\n"
            '    }\n'
            '    withName: QC_FIGURES {\n'
            '        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: \'copy\', overwrite: true, pattern: \'*.qc_*.tsv\' ]\n',
        ),
    ],
    'conf/panels.config': [
        (
            '            qc_xy_window_rules = "${projectDir}/assets/qc_xy_window_rules.tsv"\n'
            '            // nanomonsv runs as a confirmation layer and adds its three\n',
            '            qc_xy_window_rules = "${projectDir}/assets/qc_xy_window_rules.tsv"\n'
            '            // The quality figures of a case (QC_RUN_READS, QC_FIGURES): what\n'
            '            // they are counted with. A panel without this key has the tables\n'
            '            // and pictures of QC_ONTARGET only.\n'
            '            qc_figures_rules   = "${projectDir}/assets/qc_figures_rules.tsv"\n'
            '            // nanomonsv runs as a confirmation layer and adds its three\n',
        ),
        (
            "                qc_xy_window_rules : '0416a1f7',\n"
            '            ]\n',
            "                qc_xy_window_rules : '0416a1f7',\n"
            "                qc_figures_rules : '0f49a72d',\n"
            '            ]\n',
        ),
    ],
    'modules/local/qc_ontarget.nf': [
        (
            '    tuple val(meta), path(bam), path(bai), path(panel_bed)\n',
            '    tuple val(meta), path(bam), path(bai), path(panel_bed), path(figures_rules)\n',
        ),
        (
            '    tuple val(meta), path("${meta.id}.qscore_hist.png"),      emit: qscore_png\n'
            '    path "versions.yml",                                       emit: versions, topic: versions\n',
            '    tuple val(meta), path("${meta.id}.qscore_hist.png"),      emit: qscore_png\n'
            '    // What QC_FIGURES counts from, for a panel whose block names\n'
            '    // qc_figures_rules: the bases of every region at every depth, from the\n'
            '    // same pass, and one line per read on the panel. Not published.\n'
            '    tuple val(meta), path("${meta.id}.region_coverage.tsv"), path("${meta.id}.depth_counts.bed.gz"), path("${meta.id}.panel_reads.tsv.gz"), emit: counts, optional: true\n'
            '    path "versions.yml",                                       emit: versions, topic: versions\n',
        ),
        (
            '    script:\n'
            '    """\n',
            '    script:\n'
            '    // Nothing is added to the command of a panel without the rules table.\n'
            '    def figures_arg = figures_rules.name == \'NO_FILE\' ? \'\' : " \\\\\\n        --figures-rules ${figures_rules}"\n'
            '    """\n',
        ),
        (
            '        --threads ${task.cpus}\n',
            '        --threads ${task.cpus}${figures_arg}\n',
        ),
    ],
    'subworkflows/local/t2t_track.nf': [
        (
            '        QC_ONTARGET(with_targets)\n',
            '        // For a panel whose block names qc_figures_rules the step also writes\n'
            '        // what the quality figures of the case are counted from.\n'
            '        QC_ONTARGET(with_targets.map { meta, bam, bai, bed ->\n'
            '            def rules = params.panels[meta.panel]?.qc_figures_rules\n'
            '            tuple(meta, bam, bai, bed, file(rules ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))\n'
            '        })\n',
        ),
        (
            '    qc_pictures   = params.skip_qc         ? Channel.empty()\n'
            '                        : QC_ONTARGET.out.coverage_png.join(QC_ONTARGET.out.readlen_png).join(QC_ONTARGET.out.qscore_png) // meta, coverage, read length, read quality\n',
            '    qc_counts     = params.skip_qc         ? Channel.empty() : QC_ONTARGET.out.counts      // meta, region table, bases at every depth, reads on the panel; where the panel has qc_figures_rules\n',
        ),
    ],
    'tests/test_qc_xy_window.py': [
        (
            '      re.search(r"if \\(!params\\.skip_qc\\) \\{\\s+QC_ONTARGET\\(with_targets\\)[^}]+?QC_XY_WINDOW\\(", flow, re.S) and\n',
            '      re.search(r"if \\(!params\\.skip_qc\\) \\{\\s+.+?QC_ONTARGET\\(with_targets\\.map .+?QC_XY_WINDOW\\(", flow, re.S) and\n',
        ),
    ],
    'tests/test_report_case_step.py': [
        (
            '        read.update(page["kind"] for page in view["pages"])\n'
            '    # the pictures of a tab that belong to no row\n'
            '    read.update(picture["kind"] for picture in cfg.tab_pictures)\n'
            '    # the records of the run and of the panel, handed to every case, and the\n',
            '        read.update(page["kind"] for page in view["pages"])\n'
            '    # the records of the run and of the panel, handed to every case, and the\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '                ("a picture of a tab whose kind is no picture",\n'
            '                 ("report_tab_pictures.tsv", "\\tread_length_picture\\t", "\\tread_length_quality\\t"), "picture"),\n',
            '                ("a chart of a table that is not there",\n'
            '                 ("report_charts.tsv", "\\tdata\\tqc_region_depth\\t", "\\tdata\\tno_such_table\\t"), "a table of the same tab"),\n'
            '                ("findings without columns for an excluded row",\n'
            '                 ("report_forms.tsv", "gene_regions\\texcluded_columns\\t", "gene_regions\\tstat:nothing\\t"), "no excluded_columns"),\n',
        ),
        (
            '                  order_on_tab[table["tab"]][0] != tid and len(form["texts"]["folded"]) == 1)\n',
            '                  order_on_tab[table["tab"]][0] != tid and [n for _o, n, _w in form["texts"]["folded"]] in (["line"], ["line", "show", "hide"]))\n',
        ),
    ],
    'tests/test_report_overview.py': [
        (
            'The Overview, the index of IGV pages, the links to published files and the\n'
            'pictures of a tab that belong to no row, in the report of a case. The report\n',
            'The Overview, the index of IGV pages and the links to published files, in the\n'
            'report of a case. The report\n',
        ),
        (
            '   8. a figure of the Overview changed, a    fails\n'
            '      picture of a tab exchanged\n',
            '   8. a figure of the Overview changed       fails\n',
        ),
        (
            '        count = page.locator(".ov [data-goto]").count()\n',
            '        count = page.locator("#overview [data-goto]").count()\n',
        ),
        (
            '            link = page.locator(".ov [data-goto]").nth(n)\n',
            '            link = page.locator("#overview [data-goto]").nth(n)\n',
        ),
        (
            '        reads, checks = one("t2t/qc/*/*.readlen_qscore.tsv")[0], one("pipeline_info/checks/*/*.pipeline_checks.tsv")\n',
            '        reads = {r["figure"]: r["value"] for r in one("t2t/qc/*/*.qc_figures.tsv")}\n'
            '        checks = one("pipeline_info/checks/*/*.pipeline_checks.tsv")\n',
        ),
        (
            '                ("quality", "depth"): reads["panel_median_region_depth"],\n'
            '                ("quality", "below"): reads["n_regions_below_15x"], ("quality", "n50"): reads["read_length_N50_bp"],\n',
            '                ("depth", "line"): reads["in_one_line"], ("quality", "below"): reads["regions_below_threshold"],\n',
        ),
        (
            '        path.write_text(text)\n'
            '        pictures = [p for p in manifest["tab_pictures"] if p["status"] == "built"]\n'
            '        check("8 the pictures of the tabs are in the report", len(pictures) >= 2, pictures)\n'
            '        shutil.copyfile(bent / pictures[0]["file"], bent / pictures[1]["file"])\n'
            '        done = checked(bent)\n'
            '        check("8 a picture of a tab that is another file fails",\n'
            '              done.returncode != 0 and pictures[1]["id"] in done.stdout + done.stderr, done.stdout[-500:])\n'
            '\n'
            '        # ---- 9 to 13 -------------------------------------------------------------------\n',
            '        path.write_text(text)\n'
            '        # ---- 9 to 13 -------------------------------------------------------------------\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            'import base64\n'
            'import gzip\n',
            'import base64\n'
            'import collections\n'
            'import gzip\n',
        ),
        (
            'QUALITY_REGIONS = 24\n',
            'QUALITY_REGIONS = 90\n'
            'QUALITY_RULES = REPO / "assets" / "qc_figures_rules.tsv"\n'
            '# Made-up depths of some regions: three below the threshold of 15 side by side,\n'
            '# one far above the rest.\n'
            'QUALITY_LEVELS = {"REGION31": 12.0, "REGION32": 9.0, "REGION33": 13.5, "REGION60": 260.0}\n',
        ),
        (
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
            '\n',
            '                "enrichment_bed_md5": "00000000", "enrichment_bed": "made_up_targets.bed"}\n'
            '\n',
        ),
        (
            '    regions = []\n'
            '    for number in range(QUALITY_REGIONS):\n'
            '        contig, length = CONTIGS[number % len(CONTIGS)]\n'
            '        start = 1000 + (number * 2300) % (length - 4000)\n'
            '        depth = 12.4 if number == 7 else round(rng.uniform(24, 41), 2)\n'
            '        regions.append(dict(region=f"REGION{number + 1}", chrom=contig, start=start, end=start + 2000,\n'
            '                            span_bp=2000, mean_depth=depth, pct_ge_15x=38.5 if number == 7 else 100.0))\n',
            '    # The depth of every base of every made-up region, the reads of the panel\n'
            '    # and those of the whole run are made up here; the figures and the tables\n'
            "    # of the pictures are counted from them by the pipeline's own script.\n"
            '    scratch = work / "quality"\n'
            '    scratch.mkdir()\n'
            '    names = [f"GENE{n}" for n in range(1, 9)] + [f"REGION{n}" for n in range(9, QUALITY_REGIONS + 1)]\n'
            '    top = int(next(line.split("\\t")[1] for line in QUALITY_RULES.read_text().splitlines()\n'
            '                   if line.startswith("depth_count_max\\t")))\n'
            '    levels = {**{n: rng.uniform(26, 44) for n in names}, **QUALITY_LEVELS}\n'
            '    regions, counts = [], [["#chrom", "start", "end", "region"] + [f"{d}X" for d in range(1, top + 1)]]\n'
            '    for number, name in enumerate(names):\n'
            '        contig, length = CONTIGS[number * len(CONTIGS) // len(names)]\n'
            '        start = 500 + (number * 1700) % (length - 4000)\n'
            '        span = 1200 + 100 * (number % 9)\n'
            '        depth = [max(0, round(rng.gauss(levels[name], 0.12 * levels[name]))) for _ in range(span)]\n'
            '        at_least = [0] * (top + 2)\n'
            '        for d in depth:\n'
            '            at_least[min(d, top)] += 1\n'
            '        for d in range(top - 1, -1, -1):\n'
            '            at_least[d] += at_least[d + 1]\n'
            '        regions.append(dict(region=name, chrom=contig, start=start, end=start + span, span_bp=span,\n'
            '                            mean_depth=round(sum(depth) / span, 2), pct_ge_15x=round(100 * at_least[15] / span, 1)))\n'
            '        counts.append([contig, start, start + span, name] + at_least[1:top + 1])\n',
        ),
        (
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
            '                    "Made-up read quality", "quality class", "reads")\n',
            '    with gzip.open(scratch / "counts.bed.gz", "wt") as fh:\n'
            '        fh.writelines("\\t".join(map(str, row)) + "\\n" for row in counts)\n'
            '    # reads on the panel: most of the size of a fragment, some cut short\n'
            '    on_panel = [round(rng.lognormvariate(8.5, 0.55)) for _ in range(3400)] \\\n'
            '        + [round(rng.lognormvariate(6.3, 0.25)) for _ in range(600)] + [61_000, 42]\n'
            '    with gzip.open(scratch / "reads.tsv.gz", "wt") as fh:\n'
            '        fh.write("length\\tq_mean_error\\tend_reason\\n")\n'
            '        fh.writelines(f"{length}\\t{rng.gauss(20.5, 2.6):.2f}\\t.\\n" for length in on_panel)\n'
            '    whole = on_panel + [round(rng.lognormvariate(6.3, 0.25)) for _ in range(40_000)]\n'
            '    each = collections.Counter(whole)\n'
            '    (scratch / "stats.txt").write_text(\n'
            '        f"SN\\tsequences:\\t{len(whole)}\\nSN\\ttotal length:\\t{sum(whole)}\\n"\n'
            '        + "".join(f"RL\\t{length}\\t{each[length]}\\n" for length in sorted(each)))\n',
        ),
        (
            '                      agreement="not_supplied", note="")])\n'
            '    intervals = [{"class": kind, "chrom": r["chrom"], "start": r["start"], "end": r["end"], "name": r["region"],\n',
            '                      agreement="not_supplied", note="")])\n'
            '    run([python, str(REPO / "bin" / "qc_figures.py"), "--case", CASE, "--regions", str(qc / f"{CASE}.region_coverage.tsv"),\n'
            '         "--depth-counts", str(scratch / "counts.bed.gz"), "--reads", str(scratch / "reads.tsv.gz"),\n'
            '         "--run-stats", str(scratch / "stats.txt"), "--enrichment", str(qc / f"{CASE}.enrichment_depth.tsv"),\n'
            '         "--rules", str(QUALITY_RULES), "--threshold", "15", "--out-dir", str(qc)],\n'
            '        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))\n'
            '    shutil.rmtree(scratch)\n'
            '    intervals = [{"class": kind, "chrom": r["chrom"], "start": r["start"], "end": r["end"], "name": r["region"],\n',
        ),
        (
            'The tables and the pictures of the quality control tab are made up, and so\n'
            'are the checks of the run: no pipeline was run for this case, so the check\n',
            'The depth of every base and the reads behind the quality control tab are\n'
            "made up; the figures are counted from them by the pipeline's own script\n"
            '(bin/qc_figures.py), and the page draws its pictures from those tables. The\n'
            'checks of the run are made up too: no pipeline was run for this case, so the check\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "include { IGV_SNAPSHOTS } from '../modules/local/igv_snapshots.nf'\n"
            "include { REPORT_CASE   } from '../modules/local/report_case.nf'\n",
            "include { IGV_SNAPSHOTS } from '../modules/local/igv_snapshots.nf'\n"
            "include { QC_FIGURES           } from '../modules/local/qc_figures.nf'\n"
            "include { QC_RUN_READS         } from '../modules/local/qc_run_reads.nf'\n"
            "include { REPORT_CASE   } from '../modules/local/report_case.nf'\n",
        ),
        (
            '\n'
            '    // The asset tables of the report of a case, for the steps that read\n',
            '\n'
            '    // The quality figures of a case, for a panel whose block names\n'
            '    // qc_figures_rules: depth per base, the lengths and the quality of the\n'
            '    // reads on the panel, the whole run. The depth on the panel over that off\n'
            '    // it is taken from the enrichment check, which stands after it here.\n'
            '    ch_qc_figures = [:]\n'
            '    if (!params.skip_qc && !params.skip_t2t_track) {\n'
            '        QC_RUN_READS(T2T_TRACK.out.t2t_bam_bai\n'
            '            .filter { meta, _bam, _bai -> params.panels[meta.panel]?.qc_figures_rules })\n'
            '        def ch_enrichment_depth = ENRICHMENT_GATE.out.depth\n'
            '            .mix(ENRICHMENT_RECORD.out.realigned_depth)\n'
            '            .groupTuple(by: 0)\n'
            '            .map { meta, tables -> tuple(meta, tables.sort { one -> one.name }) }\n'
            '        QC_FIGURES(T2T_TRACK.out.qc_counts\n'
            '            .join(QC_RUN_READS.out.stats)\n'
            '            .join(ch_enrichment_depth, remainder: true)\n'
            '            // a sample whose panel has no such figures\n'
            '            .filter { row -> row.size() > 4 && row[1] != null }\n'
            '            .map { row -> tuple(row[0], row[1], row[2], row[3], row[4], row[5] ?: [],\n'
            '                                file(params.panels[row[0].panel].qc_figures_rules, checkIfExists: true)) })\n'
            '        ch_qc_figures = [qc_figures: QC_FIGURES.out.figures, qc_region_depth: QC_FIGURES.out.regions,\n'
            '                         qc_depth_curve: QC_FIGURES.out.curve, qc_length_histogram: QC_FIGURES.out.lengths,\n'
            '                         qc_quality_histogram: QC_FIGURES.out.qualities]\n'
            '    }\n'
            '\n'
            '    // The asset tables of the report of a case, for the steps that read\n',
        ),
        (
            "                               'overview', 'tab_pictures', 'final'].collect { name ->\n",
            "                               'overview', 'final', 'tab_blocks', 'charts'].collect { name ->\n",
        ),
        (
            '            region_coverage         : T2T_TRACK.out.qc_coverage,\n'
            '            region_coverage_picture : params.skip_qc ? Channel.empty() : T2T_TRACK.out.qc_pictures.map { meta, coverage, _length, _quality -> tuple(meta, coverage) },\n'
            '            read_length_quality     : T2T_TRACK.out.qc_summary,\n'
            '            read_length_picture     : params.skip_qc ? Channel.empty() : T2T_TRACK.out.qc_pictures.map { meta, _coverage, length, _quality -> tuple(meta, length) },\n'
            '            read_quality_picture    : params.skip_qc ? Channel.empty() : T2T_TRACK.out.qc_pictures.map { meta, _coverage, _length, quality -> tuple(meta, quality) },\n',
            '            qc_figures              : ch_qc_figures.qc_figures ?: Channel.empty(),\n'
            '            qc_region_depth         : ch_qc_figures.qc_region_depth ?: Channel.empty(),\n'
            '            qc_depth_curve          : ch_qc_figures.qc_depth_curve ?: Channel.empty(),\n'
            '            qc_length_histogram     : ch_qc_figures.qc_length_histogram ?: Channel.empty(),\n'
            '            qc_quality_histogram    : ch_qc_figures.qc_quality_histogram ?: Channel.empty(),\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'quality_figures_v1', '.qualityfigures.bak', EDITS))
