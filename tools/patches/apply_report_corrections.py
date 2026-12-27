#!/usr/bin/env python3
"""
Corrections of the report's layout.

The finding of a gene is the change inside it, marked on its chromosome and named
by a button; a tick shows everywhere at once; an event is always named; the
printed events begin with the event; every chromosome opens; columns fit at 1280
and 1440 points; lesions a classifier has no class for stand beside its result.
"""

import sys

import patchlib

EDITS = {
    'bin/render_final_report.py': [
        (
            'import column_store  # noqa: E402\n'
            'import final_report  # noqa: E402\n',
            'import column_store  # noqa: E402\n'
            'import classifier_gaps  # noqa: E402\n'
            'import final_report  # noqa: E402\n',
        ),
        (
            '    return wording\n'
            '\n',
            '    return wording\n'
            '\n'
            '\n'
            'def shown_as(specs, table, column, value):\n'
            '    """A value in the words of the report (report_value_styles.tsv)."""\n'
            '    styles = (specs[table].get("form") or {}).get("styles") or {}\n'
            '    return ((styles.get(column) or {}).get(value) or {}).get("shown_as", value)\n'
            '\n',
        ),
        (
            '        drawings=drawings)\n',
            '        drawings=drawings, gaps={classifier_gaps.OF: [\n'
            '            (shown_as(specs, classifier_gaps.OF, classifier_gaps.NAME, name), filled(general["no_class_for"], lesion="; ".join(lesions)))\n'
            '            for name, lesions in sorted(classifier_gaps.found(manifest, args.report, chosen_keys).items())\n'
            '            if any(r["key"] == name for s in model["sections"] if s["table"] == classifier_gaps.OF for r in s["rows"])]}\n'
            '            if "no_class_for" in general else {})\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.cr-arms thead th, .cr-rows thead th { font-size: 12px; font-weight: 500; color: var(--cr-soft); padding-top: 2px; }\n'
            '.cr-rows { table-layout: fixed; }\n'
            '.cr-rows th:first-child, .cr-rows td:first-child { width: 28px; }\n'
            '.cr-rows tbody th, .cr-rows tbody td { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }\n',
            '.cr-arms thead th, .cr-rows thead th { font-size: 12px; font-weight: 500; color: var(--cr-soft); padding-top: 2px; }\n'
            '.cr-rows th:first-child, .cr-rows td:first-child { width: 28px; }\n'
            '.cr-rows tbody th, .cr-rows tbody td { vertical-align: top; }   /* a name is never cut, and breaks at its marks only */\n'
            '.cr-clamp { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; }\n'
            '.cr-states { display: inline-flex; gap: 6px; align-items: center; }\n'
            '.cr-states .rt-reason { width: 15rem; }\n'
            '.cr-findings { gap: 4px 18px; flex-wrap: wrap; }\n'
            '.cr-finding { display: inline-flex; gap: 6px; align-items: center; }\n'
            '.rt-more-columns:empty { display: none; }\n'
            '.rt-more-columns { color: #7a4b00; font-size: 12.5px; }\n'
            '.cr-gap { margin: 2px 0 6px; font-weight: 400; font-size: 13px; color: #7a4b00; }\n'
            '.final-gap { margin: 2px 0 6px; font-size: 12px; }\n'
            '.cr-inner { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-left: 5px; vertical-align: 1px; }\n',
        ),
        (
            '.ev-table .ev-igv { margin-top: 0.15rem; }\n'
            '.ev-table .small { line-height: 1.25; }\n',
            '.ev-table .ev-igv { margin-top: 0.15rem; }\n'
            '/* on a narrower window the events and their circle still stand side by side */\n'
            '@media (max-width: 1399px) {\n'
            '  .ev-body > .cr-panel { flex-basis: 200px; }\n'
            '  .ev-table { font-size: 12px; }\n'
            '  .ev-table thead th .rt-sort { white-space: normal; }\n'
            '  .ev-table td.ev-side { min-width: 6.2rem; }\n'
            '  .ev-table td.ev-named { min-width: 7rem; }\n'
            '  .ev-table .btn-sm, .ev-table .badge { padding-left: 0.3rem; padding-right: 0.3rem; }\n'
            '  .ev-table > :not(caption) > * > * { padding-left: 0.3rem; padding-right: 0.3rem; }\n'
            '}\n'
            '.ev-table .small { line-height: 1.25; }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_drawings.js': [
        (
            '    var out = "", y = 4, arcTop = 44;\n',
            '    var out = "", y = 4, arcTop = 44, lanes = [], named_ = arcs.length && (v.print || arcs.length <= rules.arc_names);\n'
            '    /* the names of the arcs stand over them, on as many lines as keep them apart */\n'
            '    if (named_) {\n'
            '      arcs.forEach(function (a) {\n'
            '        var half = wide(a.short, 11) / 2 + 5, m = (X(a.a.chrom, atShare(at[a.a.chrom].c, a.a)) + X(a.b.chrom, atShare(at[a.b.chrom].c, a.b))) / 2, row = 0;\n'
            '        m = Math.min(right - half, Math.max(left + half, m));\n'
            '        while ((lanes[row] || []).some(function (o) { return Math.abs(o[0] - m) < o[1] + half; })) { row++; }\n'
            '        (lanes[row] = lanes[row] || []).push([m, half]);\n'
            '        a.nameAt = [m, row];\n'
            '      });\n'
            '      y += lanes.length * 13;\n'
            '    }\n',
        ),
        (
            '      var base = y + arcTop;\n'
            '      arcs.forEach(function (a) {\n',
            '      var base = y + arcTop;\n'
            '      if (named_) { arcs.forEach(function (a) { out += tag("g", { "data-go": "event:" + a.key, "class": "dr-go" }, text(a.nameAt[0], 13 + a.nameAt[1] * 13, a.short, { size: 11, anchor: "middle", weight: 600, fill: rules.colour.event, part: "arc-name" })); }); }\n'
            '      arcs.forEach(function (a) {\n',
        ),
        (
            '      out += line(x0 + w / 2, d[0], x0 + w / 2, geneY, g.state === "unchanged" ? "transparent" : colour, 1, { opacity: 0.25 });\n'
            '    });\n'
            '    var foot = geneY + 26, step = niceStep(c.length / 1e6, 10);\n',
            '      out += line(x0 + w / 2, d[0], x0 + w / 2, geneY, g.state === "unchanged" ? "transparent" : colour, 1, { opacity: 0.25 });\n'
            '      /* a change inside the region, whatever the region reads as a whole */\n'
            '      if ((g.inner || []).length) {\n'
            '        out += tag("path", { d: "M" + n1(x0 + w / 2 - 4) + " " + n1(geneY + 21) + "h8l-4 -7z", fill: colourOf(rules, g.inner[0].state), "data-inner": g.name, "data-go": "gene:" + g.name, "class": "dr-go" },\n'
            '          title(g.inner.map(function (c) { return c.text; }).join("; ")));\n'
            '      }\n'
            '    });\n'
            '    var foot = geneY + 36, step = niceStep(c.length / 1e6, 10);\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '    this.detailBox = el("div", { class: "rt-detail", hidden: "hidden" });\n'
            '    this.columnsButton = linkButton("columns", manifest.labels.columns, function () { self.toggleChooser(); });\n',
            '    this.detailBox = el("div", { class: "rt-detail", hidden: "hidden" });\n'
            '    this.moreColumns = el("span", { class: "rt-more-columns", role: "status" });\n'
            '    this.columnsButton = linkButton("columns", manifest.labels.columns, function () { self.toggleChooser(); });\n',
        ),
        (
            '      this.clearButton], [\n'
            '      linkButton("reset", manifest.labels.reset, function () { self.reset(); }, "Back to the starting view: its rows, its columns and its order"),\n',
            '      this.clearButton], [\n'
            '      this.moreColumns,\n'
            '      linkButton("reset", manifest.labels.reset, function () { self.reset(); }, "Back to the starting view: its rows, its columns and its order"),\n',
        ),
        (
            '    this.scroll.addEventListener("scroll", function () { self.draw(); });\n',
            '    this.scroll.addEventListener("scroll", function () { self.draw(); self.sayMore(); });\n',
        ),
        (
            '    var own = shown.map(function (n) { return self.width(n); }), total = own.reduce(function (a, b) { return a + b; }, 0), out = {};\n'
            '    if (total <= room) {\n'
            '      if (total > room * 0.45) { shown.forEach(function (n, i) { out[n] = Math.floor(own[i] * room / total); }); this.fitted = out; }\n',
            '    var own = shown.map(function (n) { return self.width(n); }), out = {}, longest = 0, held = this.table.has(shown[0]) ? this.table.column(shown[0]) : null;\n'
            '    /* the first column names the row: it takes the room its longest name needs */\n'
            '    for (var i = 0; held && i < Math.min(200, this.rows.length); i++) { longest = Math.max(longest, shownAs(this.form.styles, shown[0], held.cell(this.rows[i])).length); }\n'
            '    own[0] = Math.max(own[0], Math.min(Math.max(360, Math.round(room * 0.45)), Math.round(longest * 8 + 30)));\n'
            '    var total = own.reduce(function (a, b) { return a + b; }, 0);\n'
            '    if (total <= room) {\n'
            '      if (total <= room * 0.45) { out[shown[0]] = own[0]; this.fitted = out; }\n'
            '      if (total > room * 0.45) { shown.forEach(function (n, i) { out[n] = Math.floor(own[i] * room / total); }); this.fitted = out; }\n',
        ),
        (
            '    var least = shown.map(function (n, i) { return Math.min(own[i], Math.max(84, Math.round(self.label(n).length * 7.6 + 44))); });\n',
            '    var least = shown.map(function (n, i) { return i ? Math.min(own[i], Math.max(84, Math.round(self.label(n).length * 7.6 + 44))) : own[0]; });\n',
        ),
        (
            '    this.fitted = out;\n'
            '  };\n',
            '    this.fitted = out;\n'
            '  };\n'
            '\n'
            '  /* How many columns lie to the right of what is in view: said on the line of\n'
            '   * the controls, so that none is overlooked. */\n'
            '  Frame.prototype.sayMore = function () {\n'
            '    var edge = this.scroll.getBoundingClientRect().right, n = 0;\n'
            '    if (edge) { Array.prototype.forEach.call(this.headRow.children, function (th) { if (th.getBoundingClientRect().right > edge + 6) { n++; } }); }\n'
            '    this.moreColumns.textContent = n ? filled(manifest.labels.more_columns, { n: n }) : "";\n'
            '  };\n',
        ),
        (
            '    this.scroll.querySelector("table").style.width = total + "px";\n'
            '  };\n',
            '    this.scroll.querySelector("table").style.width = total + "px";\n'
            '    this.sayMore();\n'
            '  };\n',
        ),
        (
            '    });\n'
            '    if (report.filters.length) {\n',
            '    });\n'
            '    finalGaps(box);\n'
            '    if (report.filters.length) {\n',
        ),
        (
            '    window.scrollTo(0, 0);\n'
            '  }\n',
            '    window.scrollTo(0, 0);\n'
            '  }\n'
            '\n'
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
            '    });\n'
            '  }\n',
        ),
        (
            '\n'
            '  /* One page of a view of pages in its frame: the page another tool wrote,\n',
            '\n'
            '  /* What a methylation classifier cannot say (report_classifier_gaps.tsv):\n'
            '   * done({classifier: [lesion]}), the lesions found in the sample, under the\n'
            '   * hypothesis that is chosen, that it has no class for. The printer without a\n'
            '   * browser works out the same (classifier_gaps.py). */\n'
            '  var GAPS_OF = "methylation_classifiers", GAPS_NAME = "addon";\n'
            '  function gaps(done) {\n'
            '    var list = manifest.classifier_gaps || [], out = {}, left = list.length, of = specs[GAPS_OF];\n'
            '    if (!left || !of || of.status !== "built") { done(out); return; }\n'
            '    var found = list.map(function () { return false; });\n'
            '    function end() {\n'
            '      list.forEach(function (g, i) {\n'
            '        if (found[i] && (out[g.classifier] || []).indexOf(g.lesion) < 0) { (out[g.classifier] = out[g.classifier] || []).push(g.lesion); }\n'
            '      });\n'
            '      done(out);\n'
            '    }\n'
            '    list.forEach(function (g, i) {\n'
            '      var beside = merged(g.only, {});\n'
            '      beside[GAPS_NAME] = { kind: "in", values: [g.classifier] };\n'
            '      ensureColumns(GAPS_OF, Object.keys(beside), function (problem) {\n'
            '        var there = !problem && E.evaluate(tables[GAPS_OF], { filters: beside, sort: [] }).length;\n'
            '        if (!there || !specs[g.table] || specs[g.table].status !== "built") { if (--left === 0) { end(); } return; }\n'
            '        startingRows(specs[g.table], g.filters, [], function (rows) { found[i] = !!rows && rows.length >= g.at_least; if (--left === 0) { end(); } });\n'
            '      });\n'
            '    });\n'
            '  }\n'
            '\n'
            '  /* One page of a view of pages in its frame: the page another tool wrote,\n',
        ),
        (
            '      chosenKey: chosenKey, choose: setChoice, showTab: showTab, showPart: showPart, partWith: partWith, startingRows: startingRows, stateNodes: stateNodes,\n',
            '      chosenKey: chosenKey, choose: setChoice, breakLong: breakLong, gaps: gaps, gapsName: GAPS_NAME, gapsOf: GAPS_OF, showTab: showTab, showPart: showPart, partWith: partWith, startingRows: startingRows, stateNodes: stateNodes,\n',
        ),
    ],
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '    function key() { return built(HYP) ? P.chosenKey(HYP) : null; }\n'
            '    var ARM_COLUMNS = ["source_label", "chrom", "start", "end", "arms", "log2_median", "log2_predicted", "on_target_minor_share", "on_target_predicted", "state_against_expected"];\n',
            '    function key() { return built(HYP) ? P.chosenKey(HYP) : null; }\n'
            '    var CHANGE_COLUMNS = ["region", "chrom", "change", "state", "copies", "junction", "hypothesis", "place"];\n'
            '    var ARM_COLUMNS = ["source_label", "chrom", "start", "end", "arms", "log2_median", "log2_predicted", "on_target_minor_share", "on_target_predicted", "state_against_expected"];\n',
        ),
        (
            '           function (d) { columnsOf(BINS, ["chrom", "start", "end", "log2_ratio", "panel_bp", "used"], d); },\n',
            '           function (d) { columnsOf(BINS, ["chrom", "start", "end", "log2_ratio", "panel_bp", "used"], d); }, function (d) { columnsOf(CHANGES, CHANGE_COLUMNS, d); },\n',
        ),
        (
            '    var SIDES = ["event_id", "known_pair", "side_a_name", "side_b_name", "side_a_chrom", "side_a_start", "side_b_chrom", "side_b_start", "sv_type"];\n',
            '    var SIDES = ["event_id", "event_name", "side_a_name", "side_b_name", "side_a_chrom", "side_a_start", "side_b_chrom", "side_b_start", "sv_type"];\n',
        ),
        (
            '      if (id === EVENTS) { return P.isWord(get("known_pair")) ? get("side_a_name") + (get("side_a_name") === get("side_b_name") ? "" : " / " + get("side_b_name")) : get("known_pair"); }\n'
            '      return get("gene");\n',
            '      return id === EVENTS ? get("event_name") : get("gene") + " " + words.duplication;\n',
        ),
        (
            '        return { key: P.tables[EVENTS].key(r), name: eventName(EVENTS, r) + ", " + get("sv_type"), a: a, b: b, between: get("side_a_chrom") !== get("side_b_chrom") };\n',
            '        return { key: P.tables[EVENTS].key(r), short: eventName(EVENTS, r), name: eventName(EVENTS, r) + ", " + get("sv_type"), a: a, b: b, between: get("side_a_chrom") !== get("side_b_chrom") };\n',
        ),
        (
            '        changes: changesNow().map(function (c) { return Object.assign({}, c); }), arcs: eventsInView(true), chosen: (extra || {}).chosen });\n',
            '        changes: changesNow().map(function (c) { return Object.assign({}, c); }), arcs: eventsInView(true), chosen: (extra || {}).chosen, print: (extra || {}).print });\n',
        ),
        (
            '      box.checked = P.selection().has(id, k);\n'
            '      return box;\n'
            '    }\n'
            '\n',
            '      box.checked = P.selection().has(id, k);\n'
            '      return box;\n'
            '    }\n'
            '\n'
            '    /* The box and the button of a finding of a table, as in the table itself; a\n'
            '     * tick there shows here at once and the other way round (changed). */\n'
            '    function stateOfRow(id, row) {\n'
            '      var box = el("span", { class: "cr-states", "data-state-of": id, "data-state-key": P.tables[id].key(row) }), frame = P.frameOf(id);\n'
            '      if (frame) { P.stateNodes(frame, P.tables[id].key(row), row).forEach(function (n) { box.appendChild(n); }); }\n'
            '      return box;\n'
            '    }\n'
            '    function statesAgain() {\n'
            '      Array.prototype.forEach.call(document.querySelectorAll("[data-state-of]"), function (box) {\n'
            '        var id = box.getAttribute("data-state-of"), k = box.getAttribute("data-state-key"), row = P.tables[id].rowOf(k), write = box.querySelector(".rt-reason");\n'
            '        if (row < 0 || (write && write === document.activeElement && P.selection().isExcluded(id, k))) { return; }\n'
            '        clear(box);\n'
            '        P.stateNodes(P.frameOf(id), k, row).forEach(function (n) { box.appendChild(n); });\n'
            '      });\n'
            '    }\n'
            '\n',
        ),
        (
            '            }) : [el("span", { text: words.no_changes })], [el("span", { class: "text-muted cr-right", text: words.genome_hint })])));\n'
            '          node.appendChild(legend());\n'
            '        });\n'
            '      });\n'
            '    }\n'
            '    function hypothesisText(k, n) {\n',
            '            }) : [el("span", { text: words.no_changes })], [el("span", { class: "text-muted cr-right", text: words.genome_hint })])));\n'
            '          var inside = junctionChanges();\n'
            '          if (inside.length) {\n'
            '            node.appendChild(el("div", { class: "cr-line cr-changes", "data-changes": "genes" }, [el("span", { class: "text-muted", text: words.changes_in_genes })].concat(\n'
            '              inside.slice(0, allInside ? inside.length : rules.changes_shown).map(function (c) {\n'
            '                return el("button", { type: "button", class: "cr-button", "data-change-in": c.region, "data-state": c.state, style: "color:" + (rules.colour[c.state] || ""), text: c.text, onclick: function () { openGene(c.region, null, true); } });\n'
            '              }), inside.length > rules.changes_shown ? [el("button", { type: "button", class: "cr-link", "data-act": "all-changes", "aria-expanded": allInside ? "true" : "false",\n'
            '                text: allInside ? words.show_fewer : fill(words.all_n, { n: inside.length }), onclick: function () { allInside = !allInside; drawGenome(); } })] : [])));\n'
            '          }\n'
            '          node.appendChild(legend());\n'
            '        });\n'
            '      });\n'
            '    }\n'
            '    /* The changes inside genes with a junction at both edges, in the order of the\n'
            '     * table of the changes. */\n'
            '    var allInside = false;\n'
            '    function junctionChanges() {\n'
            '      var out = [], r;\n'
            '      if (!built(CHANGES)) { return out; }\n'
            '      for (r = 0; r < P.tables[CHANGES].rows; r++) {\n'
            '        if (P.isWord(column(CHANGES, "region").cell(r)) || column(CHANGES, "junction").cell(r) !== rules.junction_both) { continue; }\n'
            '        out.push({ place: num(column(CHANGES, "place").cell(r)), region: column(CHANGES, "region").cell(r), state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r) });\n'
            '      }\n'
            '      return out.sort(function (a, b) { return a.place - b.place; });\n'
            '    }\n'
            '    function hypothesisText(k, n) {\n',
        ),
        (
            '           function (d) { columnsOf(CHANGES, ["chrom", "region"], d); }, function (d) { columnsOf(ARMS, armCells().map(function (c) { return c.column; }).concat(P.specs[ARMS] && built(ARMS) ? P.specs[ARMS].final_columns : []), d); }], done);\n',
            '           function (d) { columnsOf(CHANGES, CHANGE_COLUMNS, d); }, function (d) { columnsOf(ARMS, armCells().map(function (c) { return c.column; }).concat(P.specs[ARMS] && built(ARMS) ? P.specs[ARMS].final_columns : []), d); }], done);\n',
        ),
        (
            '    function stateOf(region) { var c = callOf(region); return c === null ? "not assessed" : rules.call[c] || "not assessed"; }\n'
            '    function regionsOn(name, reference) {\n',
            '    function stateOf(region) { var c = callOf(region); return c === null ? "not assessed" : rules.call[c] || "not assessed"; }\n'
            '    /* The changes inside a region, whether or not the region reads one as a whole. */\n'
            '    function innerOf(region) {\n'
            '      return changesIn(region).map(function (r) { return { state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r) }; });\n'
            '    }\n'
            '    function regionsOn(name, reference) {\n',
        ),
        (
            '        regions: regionsOn(name, "hg38").map(function (g) { return { name: g.name, start: g.hg38[1], end: g.hg38[2], state: stateOf(g.name), call: callOf(g.name) }; }),\n',
            '        regions: regionsOn(name, "hg38").map(function (g) { return { name: g.name, start: g.hg38[1], end: g.hg38[2], state: stateOf(g.name), call: callOf(g.name), inner: innerOf(g.name) }; }),\n',
        ),
        (
            '          node.appendChild(armTable(name));\n',
            '          if (!armRows(name).length && !depthBins(name).length) { node.appendChild(el("p", { class: "cr-empty", "data-status": "no data", text: words.chromosome_no_data })); }\n'
            '          else { node.appendChild(armTable(name)); }\n',
        ),
        (
            '              title: callOf(g.name) || words.not_read, text: g.name.split(",").join(", "), onclick: function () { openGene(g.name, null, true); } }); })));\n',
            '              "data-inner": innerOf(g.name).length || null, title: [callOf(g.name) || words.not_read].concat(innerOf(g.name).map(function (c) { return c.text; })).join("; "),\n'
            '              text: g.name.split(",").join(", "), onclick: function () { openGene(g.name, null, true); } },\n'
            '              innerOf(g.name).length ? [el("i", { class: "cr-inner", style: "background:" + (rules.colour[innerOf(g.name)[0].state] || "") })] : null); })));\n',
        ),
        (
            '             function (d) { columnsOf(CHANGES, ["region", "chrom"], d); },\n',
            '             function (d) { columnsOf(CHANGES, CHANGE_COLUMNS, d); },\n',
        ),
        (
            '            el("span", { class: "cr-right" }, [row < 0 ? null : el("label", { class: "cr-field" }, [words.finding + " ", tickOf(REGIONS, row)]), drawingSwitch(id)])]));\n',
            '            el("span", { class: "cr-right" }, [drawingSwitch(id)])]));\n'
            '          node.appendChild(findingLine(region));\n',
        ),
        (
            '    }\n'
            '    /* The line of an exon that was clicked. */\n',
            '    }\n'
            '    /* What can be included of a region: each change found inside it, by its name;\n'
            '     * the region itself only where it reads a change as a whole. */\n'
            '    function changesIn(region) {\n'
            '      var out = [], r;\n'
            '      if (!built(CHANGES)) { return out; }\n'
            '      for (r = 0; r < P.tables[CHANGES].rows; r++) { if (column(CHANGES, "region").cell(r) === region) { out.push(r); } }\n'
            '      return out;\n'
            '    }\n'
            '    function findingsOf(region) {\n'
            '      var out = changesIn(region).map(function (r) { return { table: CHANGES, row: r, text: column(CHANGES, "change").cell(r) }; });\n'
            '      var r = built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1, state = stateOf(region);\n'
            '      if (!out.length && r >= 0 && state !== "unchanged" && state !== "not assessed") { out.push({ table: REGIONS, row: r, text: region.split(",").join(", ") + " " + state }); }\n'
            '      return out;\n'
            '    }\n'
            '    function findingLine(region) {\n'
            '      var found = findingsOf(region);\n'
            '      return el("div", { class: "cr-line cr-findings" }, [el("span", { class: "text-muted", text: words.finding })].concat(found.length\n'
            '        ? found.map(function (f) { return el("span", { class: "cr-finding", "data-finding": f.table }, [stateOfRow(f.table, f.row), " ", el("strong", { text: f.text })]); })\n'
            '        : [el("span", { class: "cr-none", text: words.no_finding_here })]));\n'
            '    }\n'
            '\n'
            '    /* The line of an exon that was clicked. */\n',
        ),
        (
            '          var frame = P.frames[EVENTS], made = circleDrawing(340, { chosen: frame ? frame.picked : null }), n = viewRows().length, on = eventsInView(false).length;\n',
            '          var frame = P.frames[EVENTS], made = circleDrawing(window.innerWidth < 1400 ? 216 : 340, { chosen: frame ? frame.picked : null }), n = viewRows().length, on = eventsInView(false).length;\n',
        ),
        (
            '            el("span", { class: "cr-field" }, [words.finding + " "].concat(P.stateNodes(frame, k, row)))])]));\n',
            '            el("span", { class: "cr-field" }, [words.finding + " ", stateOfRow(id, row)])])]));\n',
        ),
        (
            '\n'
            '    /* ------------------------------------------------------ the cards of the case */\n',
            '\n'
            '    /* -------------------------------------- what a classifier has no class for */\n'
            '\n'
            '    function drawGaps() {\n'
            '      panel("gaps").forEach(function (node) {\n'
            '        if (!visible(node)) { return; }\n'
            '        P.gaps(function (found) {\n'
            '          clear(node);\n'
            '          var names = Object.keys(found).sort();\n'
            '          node.classList.toggle("cr-shut", !names.length);\n'
            '          names.forEach(function (n) {\n'
            '            node.appendChild(el("p", { class: "cr-gap", "data-gap-of": n }, [el("strong", { text: P.shownAs((P.specs[P.gapsOf].form || {}).styles, P.gapsName, n) + ": " }), fill(words.no_class_for, { lesion: found[n].join("; ") })]));\n'
            '          });\n'
            '        });\n'
            '      });\n'
            '    }\n'
            '\n'
            '    /* ------------------------------------------------------ the cards of the case */\n',
        ),
        (
            '        else {\n'
            '          /* a column takes its share of the width by the longest text it holds */\n'
            '          var share = card.columns.map(function (c) {\n'
            '            var most = 0;\n'
            '            Array.prototype.forEach.call(rows.slice(0, shown), function (row) { most = Math.max(most, String(P.shownAs((spec.form || {}).styles, c.column, cellText(c, row))).length); });\n'
            '            return Math.max(8, Math.min(30, most));\n'
            '          }), whole = share.reduce(function (a, b) { return a + b; }, 0);\n'
            '          box.appendChild(el("table", { class: "cr-rows" }, [\n'
            '            el("colgroup", {}, [el("col", { style: "width:28px" })].concat(share.map(function (s) { return el("col", { style: "width:" + (100 * s / whole).toFixed(1) + "%" }); }))),\n',
            '        else {\n'
            '          box.appendChild(el("table", { class: "cr-rows" }, [\n',
        ),
        (
            '                var text = cellText(c, row), said = P.shownAs((spec.form || {}).styles, c.column, text);\n'
            '                return el(i ? "td" : "th", { scope: i ? null : "row", title: text, class: P.isWord(text) ? "text-muted" : null, text: said });\n',
            '                var text = cellText(c, row), said = P.shownAs((spec.form || {}).styles, c.column, text).replace(/^[^:\\s]+:(?=[cgp]\\.)/, "");   /* the change, without its sequence; the pointer shows both */\n'
            '                var node = el(i ? "td" : "th", { scope: i ? null : "row", title: text, class: P.isWord(text) ? "text-muted" : null }, [i ? el("div", { class: "cr-clamp", text: said }) : said]);\n'
            '                P.breakLong(i ? node.firstChild : node);\n'
            '                return node;\n',
        ),
        (
            '            }))]));\n'
            '        }\n',
            '            }))]));\n'
            '        }\n'
            '        if (card.table === P.gapsOf) {\n'
            '          P.gaps(function (found) {\n'
            '            Object.keys(found).forEach(function (n) {\n'
            '              var tr = box.querySelector(\'tr[data-key="\' + n + \'"]\');\n'
            '              if (tr && !tr.querySelector(".cr-gap")) { tr.children[1].appendChild(el("div", { class: "cr-gap", "data-gap-of": n, text: fill(words.no_class_for, { lesion: found[n].join("; ") }) })); }\n'
            '            });\n'
            '          });\n'
            '        }\n',
        ),
        (
            '        prepare(id, function (problem) { one(problem ? null : make(id, PRINT), a.kind === "circle" ? rules.label.placed_by_share_circle : ""); });\n',
            '        prepare(id, function (problem) { one(problem ? null : make(id, PRINT, { print: true }), a.kind === "circle" ? rules.label.placed_by_share_circle : ""); });\n',
        ),
        (
            '      if (node.querySelector(\'[data-panel="cards"]\')) { drawCards(); }\n'
            '      if (node.querySelector(\'[data-panel="chromosome"]\')) { load(ready ? [fileOf("base")] : [], function () { drawChromosome(); drawGene(); }); }\n',
            '      if (node.querySelector(\'[data-panel="cards"]\')) { drawCards(); }\n'
            '      if (node.querySelector(\'[data-panel="gaps"]\')) { drawGaps(); }\n'
            '      if (node.querySelector(\'[data-panel="chromosome"]\')) { load(ready ? [fileOf("base")] : [], function () { drawChromosome(); drawGene(); }); }\n',
        ),
        (
            '      Array.prototype.forEach.call(document.querySelectorAll("[data-switch]"), showSwitch);\n'
            '      Array.prototype.forEach.call(document.querySelectorAll("input[data-tick-of]"), function (box) { box.checked = P.selection().has(box.getAttribute("data-tick-of"), box.getAttribute("data-tick-key")); });\n',
            '      Array.prototype.forEach.call(document.querySelectorAll("[data-switch]"), showSwitch);\n'
            '      statesAgain();\n'
            '      Array.prototype.forEach.call(document.querySelectorAll("input[data-tick-of]"), function (box) { box.checked = P.selection().has(box.getAttribute("data-tick-of"), box.getAttribute("data-tick-key")); });\n',
        ),
        (
            '    function chosen(id) { if (id === HYP) { drawGenome(); drawChromosome(); drawGene(); drawCircle(); } }\n',
            '    function chosen(id) { if (id === HYP) { drawGenome(); drawChromosome(); drawGene(); drawCircle(); drawGaps(); drawCards(); } }\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'import charts  # noqa: E402\n'
            'import drawings  # noqa: E402\n',
            'import charts  # noqa: E402\n'
            'import classifier_gaps  # noqa: E402\n'
            'import drawings  # noqa: E402\n',
        ),
        (
            '    except (overview.OverviewError, tab_parts.PartError) as exc:\n',
            '        gaps = classifier_gaps.read(cfg)\n'
            '        classifier_gaps.check(gaps, entries)\n'
            '    except (overview.OverviewError, tab_parts.PartError, classifier_gaps.GapError,\n'
            '            report_config.ConfigError) as exc:\n',
        ),
        (
            '        "drawings": drawn, "case_cards": cards,\n',
            '        "drawings": drawn, "case_cards": cards, "classifier_gaps": gaps,\n',
        ),
    ],
    'bin/report_builder/drawings.py': [
        (
            'WHOLE_RULES = ("sites_columns", "sites_levels", "events_per_file", "event_spread_bp", "genes_named", "edge_near_bp")\n',
            'WHOLE_RULES = ("sites_columns", "sites_levels", "events_per_file", "event_spread_bp", "genes_named", "edge_near_bp", "arc_names", "changes_shown")\n',
        ),
        (
            '            elif name not in ("orientation_columns", "hg38_part"):\n',
            '            elif name not in ("orientation_columns", "hg38_part", "junction_both"):\n',
        ),
        (
            '    absent = [n for n in WHOLE_RULES + NUMBER_RULES + ("element_classes", "orientation_columns", "arm_columns", "hg38_part")\n'
            '              if n not in out]\n',
            '    absent = [n for n in WHOLE_RULES + NUMBER_RULES + ("element_classes", "orientation_columns", "arm_columns", "hg38_part",\n'
            '                                                      "junction_both") if n not in out]\n',
        ),
        (
            '        absent = [n for n in ("record_rows", "record_sides", "event_id", "known_pair", "side_a_name", "side_b_name")\n',
            '        absent = [n for n in ("record_rows", "record_sides", "event_id", "event_name", "side_a_name", "side_b_name")\n',
        ),
        (
            '        columns_of = {n: table["column"](n) for n in ("record_rows", "record_sides", "event_id", "known_pair")}\n',
            '        columns_of = {n: table["column"](n) for n in ("record_rows", "record_sides", "event_id", "event_name")}\n',
        ),
        (
            '            own, name = event_records(records, row, columns_of), columns_of["known_pair"][row]\n',
            '            own, name = event_records(records, row, columns_of), columns_of["event_name"][row]\n',
        ),
        (
            '        if places or chrom in bins or chrom in two_read:\n'
            '            files[f"{chrom}.js"] = (f"chrom:{chrom}", {\n'
            '                "sites": {"pos": steps(places), "share": shares}, "bins": bins.get(chrom, {}),\n'
            '                "two_read": two_read.get(chrom, [])})\n'
            '            entry["files"]["chrom"][chrom] = f"{chrom}.js"\n',
            '        # every chromosome opens: one without data says so in its place\n'
            '        files[f"{chrom}.js"] = (f"chrom:{chrom}", {\n'
            '            "sites": {"pos": steps(places), "share": shares}, "bins": bins.get(chrom, {}),\n'
            '            "two_read": two_read.get(chrom, [])})\n'
            '        entry["files"]["chrom"][chrom] = f"{chrom}.js"\n',
        ),
    ],
    'bin/report_builder/event_table.py': [
        (
            '  named COLUMN             the cell of the first record that states `name`\n'
            '  first_of A|B             the first stated cell of the lead record among\n',
            '  named COLUMN             the cell of the first record that states `name`\n'
            '  called COLUMN; P; B; T; KIND=WORD, ...\n'
            '                           the name of the row in words, never empty: the cell\n'
            '                           of the first record that states COLUMN (`name`);\n'
            '                           where none does, its two ends by their names (the\n'
            '                           pattern P) or, where an end has none, by its band\n'
            '                           (the pattern B), and the word for the kind of change\n'
            '                           in column T of the lead record. Ends that share a\n'
            '                           name are named once; ends on two chromosomes are\n'
            '                           joined by " / "\n'
            '  first_of A|B             the first stated cell of the lead record among\n',
        ),
        (
            '\n'
            '    def make(self, how, arg, key, by, rows, ends, one_chromosome, group,\n',
            '\n'
            '    def called(self, arg, rows, ends, one_chromosome):\n'
            '        """The name of a row: its name in the dictionary, else its ends and\n'
            '        the kind of change."""\n'
            '        parts = [p.strip() for p in arg.split(";")]\n'
            '        if len(parts) != 5 or not all(parts):\n'
            '            raise EventError(f"{self.where}: called is COLUMN; NAME_PATTERN; BAND_PATTERN; "\n'
            '                             f"KIND_COLUMN; KIND=WORD, ...: {arg!r}")\n'
            '        column, name, band, kind, words = parts\n'
            '        for r in rows:\n'
            '            if self.stated(self.cell(column, r)):\n'
            '                return self.cell(column, r)\n'
            '        lead, found = rows[0], []\n'
            '        for which in ENDS:\n'
            '            letter = self.side_letter(which, ends, lead)\n'
            '            cells = [self.cell(sided(p, letter), lead) for p in (name, band)]\n'
            '            found.append(next(([t.strip() for t in c.split(",")] for c in cells if self.stated(c)), []))\n'
            '        word = dict(tuple(x.strip() for x in w.split("=", 1)) for w in words.split(",") if "=" in w) \\\n'
            '            .get(self.cell(kind, lead), self.cell(kind, lead))\n'
            '        first, second = found\n'
            '        if set(first) <= set(second) or set(second) <= set(first) or one_chromosome:\n'
            '            shown = ", ".join(dict.fromkeys(first + second))\n'
            '        else:\n'
            '            shown = f"{\', \'.join(first)} / {\', \'.join(second)}"\n'
            '        return f"{shown} {word}".strip()\n'
            '\n'
            '    def make(self, how, arg, key, by, rows, ends, one_chromosome, group,\n',
        ),
        (
            '            return None\n'
            '        if how in ("first_of", "first_of_name"):\n',
            '            return None\n'
            '        if how == "called":\n'
            '            return self.called(arg, rows, ends, one_chromosome)\n'
            '        if how in ("first_of", "first_of_name"):\n',
        ),
    ],
    'bin/report_builder/tab_parts.py': [
        (
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards")\n',
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps")\n',
        ),
    ],
    'bin/report_builder/templates/final_report.html.j2': [
        (
            '{%- endif %}\n'
            '{%- if section.table in left_out %}\n',
            '{%- endif %}\n'
            '{%- for name, said in gaps.get(section.table, []) %}\n'
            '<p class="gap" data-gap-of="{{ name }}">{{ name }}: {{ said }}</p>\n'
            '{%- endfor %}\n'
            '{%- if section.table in left_out %}\n',
        ),
    ],
    'tests/test_constructed_case.py': [
        (
            '                   if files.get(f"{TOP}/assets/{p.name}") != p.read_bytes())\n',
            '                   if p.name not in maker.MADE_ASSETS and files.get(f"{TOP}/assets/{p.name}") != p.read_bytes())\n',
        ),
    ],
    'tests/test_report_browser_drawings.py': [
        (
            ' 22. nothing is asked of any host           and no error of the page\n'
            '\n',
            ' 22. nothing is asked of any host           and no error of the page\n'
            'The corrections\n'
            '---------------\n'
            ' 23. a gene with a change inside            its finding is that change, by\n'
            '                                            its name, and never the neutral\n'
            '                                            region; the change is marked on\n'
            '                                            the chromosome\n'
            ' 24. changes with a junction at both edges  a button each under the genome, six\n'
            '                                            at the most, then "All N"\n'
            ' 25. a tick, an exclusion in a table        shows at once in the panel below,\n'
            '                                            and the other way round\n'
            ' 26. an event without a dictionary name     is named from itself, in the table,\n'
            '                                            on the card, over the genome, in\n'
            '                                            print; the arcs carry their names\n'
            ' 27. the printed events                     begin with the event; no IGV and no\n'
            '                                            Flag column\n'
            ' 28. the chromosome without data            opens and says why\n'
            ' 29. 1280 and 1440 points                   no column of a table of findings is\n'
            '                                            out of view, no name is cut; any\n'
            '                                            other table says how many columns\n'
            '                                            lie to the right\n'
            ' 30. a lesion a classifier has no class for stands beside its result: on the\n'
            '                                            card, on the tab, in print\n'
            '\n',
        ),
        (
            "                      height: f.getBoundingClientRect().height, cut: getComputedStyle(f).breakInside, words: f.querySelector('figcaption').textContent }; }),\n"
            "           count: body.dataset.drawings, pictures: body.querySelectorAll('svg, img, canvas, figure').length };\n",
            "                      height: f.getBoundingClientRect().height, cut: getComputedStyle(f).breakInside, words: f.querySelector('figcaption').textContent }; }),\n"
            '           events: Array.from(body.querySelectorAll(\'.final-table[data-table="rearrangement_events"] thead th\')).map(h => h.textContent),\n'
            '           arcs: Array.from(body.querySelectorAll(\'[data-part="arc-name"]\')).map(t => t.textContent),\n'
            "           count: body.dataset.drawings, pictures: body.querySelectorAll('svg, img, canvas, figure').length };\n",
        ),
        (
            '        seen["levels"].append(levels())\n'
            '\n',
            '        seen["levels"].append(levels())\n'
            '\n'
            '        # ---- 23-25, 28 -------------------------------------------------------------\n'
            '        region, name = plan["inner_neutral"]\n'
            '        page.evaluate("(c) => REPORT_PAGE.panels.openChromosome(c, false)", name)\n'
            '        page.wait_for_timeout(500)\n'
            '        c = seen["corrections"] = {"inner": [region, page.eval_on_selector_all(panel("chromosome", "copy_number", "[data-inner]"), "els => els.map(e => e.dataset.inner)")]}\n'
            '        page.click(panel("chromosome", "copy_number", f\'.cr-genes [data-region="{region}"]\'))\n'
            '        page.wait_for_timeout(600)\n'
            '        found = panel("gene", "copy_number", ".cr-findings")\n'
            '        c["finding"] = page.eval_on_selector_all(found + " [data-state-of]", "els => els.map(e => [e.dataset.stateOf, e.dataset.stateKey])")\n'
            '        c["finding_text"] = page.inner_text(found)\n'
            '        states = """([t, k]) => { const f = e => e ? [!!(e.querySelector(\'input[type=checkbox]\') || {}).checked, (e.querySelector(\'[data-act=\\"exclude\\"]\') || {getAttribute: () => null}).getAttribute(\'aria-pressed\')] : null;\n'
            '          const row = document.querySelector(\'.rt[data-table="\' + t + \'"] tr[data-key="\' + k + \'"]\'), p = document.querySelector(\'.cr-panel [data-state-of="\' + t + \'"][data-state-key="\' + k + \'"]\');\n'
            '          return [f(row), f(p)]; }"""\n'
            '        c["states"] = []\n'
            '        for table, key, where in (["cn_changes", plan["inner_key"], "copy_number"], [EVENTS, plan["end"][1], "rearrangements"]):\n'
            '            if table == EVENTS:\n'
            '                page.evaluate("([t, k]) => REPORT_PAGE.panels.openEvent(t, k)", [table, key])\n'
            '                page.wait_for_timeout(600)\n'
            '            row = f\'.rt[data-table="{table}"] tr[data-key={json.dumps(key)}]\'\n'
            '            place = f\'.cr-panel [data-state-of="{table}"][data-state-key={json.dumps(key)}]\'\n'
            '            got = [page.evaluate(states, [table, key])]\n'
            '            for act in (row + " input[type=checkbox]", place + " input[type=checkbox]", place + \' [data-act="exclude"]\', row + \' [data-act="exclude"]\'):\n'
            '                page.click(act)\n'
            '                page.wait_for_timeout(250)\n'
            '                got.append(page.evaluate(states, [table, key]))\n'
            '            c["states"].append([table, got])\n'
            '        tab("copy_number")\n'
            '        buttons = panel("genome", "copy_number", "[data-change-in]")\n'
            '        c["buttons"] = [page.eval_on_selector_all(buttons, "els => els.map(e => e.textContent)")]\n'
            '        more_inside = page.query_selector(panel("genome", "copy_number", \'[data-act="all-changes"]\'))\n'
            '        c["all_words"] = more_inside.inner_text() if more_inside else None\n'
            '        if more_inside:\n'
            '            more_inside.click()\n'
            '            page.wait_for_timeout(500)\n'
            '            c["buttons"].append(page.eval_on_selector_all(buttons, "els => els.map(e => e.textContent)"))\n'
            '        page.click(buttons + " >> nth=0")\n'
            '        page.wait_for_timeout(600)\n'
            '        c["button_opens"] = page.get_attribute(panel("gene", "copy_number", "h3"), "data-gene")\n'
            '        c["empty_hit"] = click_in(panel("genome", "copy_number", f\'[data-go="chrom:{plan["no_data"]}"]\'))\n'
            '        c["empty"] = [page.get_attribute(panel("chromosome", "copy_number", "h3"), "data-chrom"), page.inner_text(panel("chromosome", "copy_number", \'[data-status="no data"]\'))]\n'
            '        c["arc_names"] = page.eval_on_selector_all(panel("genome", "copy_number", \'[data-part="arc-name"]\'), "els => els.map(e => e.textContent)")\n'
            '        tab("methylation")\n'
            '        c["gaps"] = page.eval_on_selector_all(\'.cr-tab[data-tab="methylation"] .cr-gap\', "els => els.map(e => [e.dataset.gapOf, e.textContent])")\n'
            '        tab("case")\n'
            '        c["gaps_case"] = page.eval_on_selector_all(\'.cr-tab[data-tab="case"] .cr-gap\', "els => els.map(e => [e.dataset.gapOf, e.textContent])")\n'
            '        c["card_names"] = page.eval_on_selector_all(f\'[data-card-of="{EVENTS}"] tbody th\', "els => els.map(e => e.textContent)")\n'
            '        # ---- 29 --------------------------------------------------------------------\n'
            '        c["widths"] = {}\n'
            '        for wide in (1280, 1440):\n'
            '            page.set_viewport_size({"width": wide, "height": HIGH})\n'
            '            page.wait_for_timeout(300)\n'
            '            seen_at = c["widths"][str(wide)] = []\n'
            '            for name_, parts in plan["tabs"]:\n'
            '                for part in parts:\n'
            '                    page.evaluate("([t, p]) => { REPORT_PAGE.showTab(t, p); }", [name_, part])\n'
            '                    page.wait_for_timeout(450)\n'
            '                    seen_at += page.evaluate("""() => Array.from(document.querySelectorAll(\'.cr-tab:not([hidden]) > .cr-part:not([hidden]) .rt[data-table]\')).filter(r => r.offsetParent).map(r => {\n'
            "                      const s = r.querySelector('.rt-scroll'), q = r.querySelector('.rt-grid'), e = r.querySelector('.ev-scroll'), t = r.querySelector('.ev-table'), m = r.querySelector('.rt-more-columns');\n"
            '                      return [r.dataset.table, q && s ? q.offsetWidth - s.clientWidth : t && e ? t.offsetWidth - e.clientWidth : 0,\n'
            '                              Array.from(r.querySelectorAll(\'tbody tr[data-key] > :nth-child(2)\')).filter(x => x.scrollWidth > x.clientWidth + 1).length, m ? m.textContent : \'\']; })""")\n'
            '                page.evaluate("([t, p]) => { REPORT_PAGE.showTab(t, p); }", [name_, parts[0]])\n'
            '        page.set_viewport_size({"width": WIDE, "height": HIGH})\n'
            '\n',
        ),
        (
            '                "chart_part": [chart[0]["tab"], part_of[chart[0]["id"]]], "ticks": [["cn_changes", gene_row], [EVENTS, end_key]]}\n'
            '        out = tmp / "seen.json"\n',
            '                "chart_part": [chart[0]["tab"], part_of[chart[0]["id"]]], "ticks": [["cn_changes", gene_row], [EVENTS, end_key]]}\n'
            '        regions_ = cells("gene_regions")\n'
            '        inner_row = next(r for r in range(len(change_keys)) if change_cells["region"][r] in in_both\n'
            '                         and rules["call"][regions_["call"][keys("gene_regions").index(change_cells["region"][r])]] == "unchanged")\n'
            '        plan.update(inner_neutral=[change_cells["region"][inner_row], by_place[change_cells["region"][inner_row]]["hg38"][0]], inner_key=change_keys[inner_row],\n'
            '                    no_data=next(c["name"] for c in base["references"]["hg38"] if not of(arms, start, c["name"])))\n'
            '        out = tmp / "seen.json"\n',
        ),
        (
            '\n'
            '        # ---- 22 -----------------------------------------------------------------------------------\n',
            '\n'
            '        # ---- 23-30 --------------------------------------------------------------------------------\n'
            '        c = seen["corrections"]\n'
            '        region = plan["inner_neutral"][0]\n'
            '        check("23 (the region reads no change as a whole)", rules["call"][cells("gene_regions")["call"][keys("gene_regions").index(region)]] == "unchanged")\n'
            '        check("23 the finding of the gene is the change inside it, by its name, never the region", c["finding"] == [["cn_changes", plan["inner_key"]]]\n'
            '              and change_cells["change"][change_keys.index(plan["inner_key"])] in c["finding_text"], (c["finding"], c["finding_text"]))\n'
            '        check("23 the change is marked on its chromosome", region in c["inner"][1], c["inner"])\n'
            '        both = [change_cells["change"][r] for r in sorted(range(len(change_keys)), key=lambda r: int(change_cells["place"][r])) if change_cells["junction"][r] == rules["junction_both"]]\n'
            '        most = rules["changes_shown"]\n'
            '        check("24 a button for each change with a junction at both edges, six at the most, then all of them", len(both) > most and c["buttons"] == [both[:most], both]\n'
            '              and c["all_words"] == words["all_n"].replace("{n}", str(len(both))), (c["buttons"], c["all_words"], both))\n'
            '        check("24 a click opens its gene", bool(c["button_opens"]), c["button_opens"])\n'
            '        for table, got in c["states"]:\n'
            '            want = [[False, "false"], [True, "false"], [False, "false"], [False, "true"], [False, "false"]]\n'
            '            check(f"25 {table}: a tick and an exclusion show in the table and in the panel at once, set in either", got == [[w, w] for w in want], got)\n'
            '        named = ev["event_name"]\n'
            '        check("26 every event has a name of its own", all(n and n not in manifest["words"] and "not stated" not in n for n in named)\n'
            '              and any(k in manifest["words"] for k in ev["known_pair"]), named[:5])\n'
            '        check("26 the card and the arcs over the genome carry it", c["card_names"] == [named[event_keys.index(k)] for k in in_view[:len(c["card_names"])]]\n'
            '              and sorted(c["arc_names"]) == sorted(named[event_keys.index(k)] for k in between), (c["card_names"], c["arc_names"]))\n'
            '        check("26 in print the arcs carry their names", sorted(seen["final_on"]["arcs"]) == sorted(named[event_keys.index(k)] for k in between), seen["final_on"]["arcs"])\n'
            '        heads = seen["final_on"]["events"]\n'
            '        check("27 the printed events begin with the event, without IGV and Flag", heads and heads[0] == "Event" and not {"IGV", "Flag"} & set(heads), heads)\n'
            '        check("28 the chromosome without data opens on a click and says why", c["empty_hit"] and c["empty"] == [plan["no_data"], words["chromosome_no_data"]], c["empty"])\n'
            '        FINDINGS = {EVENTS, REPEATS, "cn_changes", "variants_pass", "variants_all", "germline_candidates", "pharmacogenomics", "methylation_classifiers"}\n'
            '        for wide, listed in c["widths"].items():\n'
            '            bad = [x for x in listed if x[0] in FINDINGS and (x[1] > 2 or x[2])]\n'
            '            check(f"29 at {wide} points no column of a table of findings is out of view and no name is cut", not bad and FINDINGS <= {x[0] for x in listed}, bad)\n'
            '            bad = [x for x in listed if x[1] > 12 and not x[3] and x[0] not in FINDINGS]\n'
            '            check(f"29 at {wide} points any other table says how many columns lie to the right", not bad, bad)\n'
            '        import classifier_gaps\n'
            '        gaps = {k: words["no_class_for"].replace("{lesion}", "; ".join(v)) for k, v in classifier_gaps.found(manifest, report, {HYP: start}).items()}\n'
            '        check("30 (a classifier without a class for a lesion that is found, and rows that are not met)", len(gaps) == 1 and len(next(iter(gaps.values())).split(";")) == 2\n'
            '              and len({g["lesion"] for g in manifest["classifier_gaps"]}) == 4, gaps)\n'
            '        check("30 the page says so beside the result, on the tab and on the card", [[k, t] for k, t in c["gaps_case"]] == [[k, v] for k, v in gaps.items()]\n'
            '              and len(c["gaps"]) == 1 and c["gaps"][0][0] in gaps and c["gaps"][0][1].endswith(gaps[c["gaps"][0][0]]), (c["gaps"], c["gaps_case"]))\n'
            '\n'
            '        # ---- 22 -----------------------------------------------------------------------------------\n',
        ),
    ],
    'tests/test_report_parts.py': [
        (
            '                                              is named\n'
            '"""\n',
            '                                              is named\n'
            ' 6. the name of an event                      that of the dictionary, else its\n'
            '     (event_table.py, called)                 genes once, or its bands, and the\n'
            '                                              kind of change; never a word for\n'
            '                                              nothing\n'
            '  7. a sentence that is not printed           no table, script or example of the\n'
            '                                              report holds "Not validated on\n'
            '                                              adaptive sampling data."\n'
            '"""\n',
        ),
        (
            'import json\n'
            'import sys\n',
            'import json\n'
            'import re\n'
            'import sys\n'
            'import zipfile\n',
        ),
        (
            'import change_table  # noqa: E402\n'
            'import final_report  # noqa: E402\n',
            'import change_table  # noqa: E402\n'
            'import event_table  # noqa: E402\n'
            'import final_report  # noqa: E402\n',
        ),
        (
            '\n'
            'def main():\n',
            '\n'
            'def names():\n'
            '    columns = ["id", "name", "gene_a", "gene_b", "band_a", "band_b", "chrom_a", "chrom_b", "kind", "reads"]\n'
            '    rows = [["1", "not stated", "G1", "G1", "p1", "p1", "A", "A", "DEL", "9"], ["2", "not stated", "G1,G2", "G2", "p1", "p2", "A", "A", "DUP", "8"],\n'
            '            ["3", "not stated", "G1", "G3", "p1", "q2", "A", "B", "TRA", "7"], ["4", "not stated", "not stated", "not stated", "Ap1", "Bq2", "A", "B", "TRA", "6"],\n'
            '            ["5", "t(A;B)", "G1", "G3", "p1", "q2", "A", "B", "TRA", "5"], ["6", "not stated", "G1", "not stated", "p1", "Aq3", "A", "A", "INV", "4"],\n'
            '            ["7", "not stated", "G1", "G4", "p1", "p1", "A", "A", "ODD", "3"]]\n'
            '    held = {c: [r[n] for r in rows] for n, c in enumerate(columns)}\n'
            '    rules = {"key": "id", "lead": "reads:desc", "sides": "chrom_?", "side_a": "first:chrom_?", "name": "name", "nothing": "not stated"}\n'
            '    specs = [("row", "key"), ("called", "called name; gene_?; band_?; kind; DEL=deletion, DUP=duplication, INV=inversion, TRA=translocation")]\n'
            '    try:\n'
            '        made = event_table.derive(held, len(rows), rules, specs, words=("not stated",))\n'
            '        got = dict(zip(made[1]["row"], made[1]["called"]))\n'
            '    except Exception as exc:                 # said by the check below\n'
            '        got = repr(exc)\n'
            '    check("6 a name of the dictionary, genes once, two chromosomes apart, bands where there is no gene, an unknown kind as it is",\n'
            '          got == {"1": "G1 deletion", "2": "G1, G2 duplication", "3": "G1 / G3 translocation", "4": "Ap1 / Bq2 translocation", "5": "t(A;B)", "6": "G1, Aq3 inversion", "7": "G1, G4 ODD"}, str(got))\n'
            '\n'
            '\n'
            'def sentence():\n'
            '    wrong = re.compile(rb"not validated on adaptive", re.I)\n'
            '    there = [p for folder in ("assets", "bin", "modules", "workflows") for p in (REPO / folder).rglob("*")\n'
            '             if p.is_file() and p.suffix in (".tsv", ".py", ".js", ".j2", ".nf", ".css", ".html") and wrong.search(p.read_bytes())]\n'
            '    with zipfile.ZipFile(REPO / "tests" / "constructed_case" / "constructed_case.zip") as zf:\n'
            '        there += [n for n in zf.namelist() if wrong.search(zf.read(n))]\n'
            '    check("7 the sentence stands nowhere", not there, str(there[:3]))\n'
            '    check("7 the statement of use stays", "Research use only: this result does not feed the classification." in (REPO / "assets" / "report_columns.tsv").read_text())\n'
            '\n'
            '\n'
            'def main():\n',
        ),
        (
            '    drawings()\n'
            '    for failure in FAILURES:\n',
            '    drawings()\n'
            '    names()\n'
            '    sentence()\n'
            '    for failure in FAILURES:\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '    "GENE19": [(4, 5, 0.38, "mirror of a change in a run-mate", None)],\n'
            '}\n',
            '    "GENE19": [(4, 5, 0.38, "mirror of a change in a run-mate", None)],\n'
            '    # with these there are more changes with a junction at both edges than a\n'
            '    # report has buttons for\n'
            '    "GENE11": [(2, 3, -0.58, "shown by the sample\'s own depth",\n'
            '                ("ID_141_1", "DEL", "both edges", "160;140", 9, 9, "Sniffles,CuteSV"))],\n'
            '    "GENE12": [(5, 7, -0.61, "shown by the sample\'s own depth",\n'
            '                ("ID_142_1", "DEL", "both edges", "160;140", 11, 11, "Sniffles,CuteSV"))],\n'
            '    "GENE17": [(3, 4, 0.44, "shown by the sample\'s own depth",\n'
            '                ("ID_143_1", "DUP", "both edges", "160;140", 8, 8, "Sniffles,CuteSV"))],\n'
            '    "GENE18": [(9, 12, -0.6, "shown by the sample\'s own depth",\n'
            '                ("ID_144_1", "DEL", "both edges", "160;140", 10, 10, "Sniffles,CuteSV"))],\n'
            '    "GENE15": [(2, 4, 0.47, "shown by the sample\'s own depth",\n'
            '                ("ID_145_1", "DUP", "both edges", "160;140", 7, 7, "Sniffles,CuteSV"))],\n'
            '}\n',
        ),
        (
            '    return out + [(chrom, start, start + size, name)]\n'
            '\n',
            '    return out + [(chrom, start, start + size, name)]\n'
            '\n'
            '\n'
            'def numbered(gene, first, last):\n'
            '    """The exons of a stretch by their numbers on the transcript: the stretch is\n'
            '    given in the order of the reference."""\n'
            '    _chrom, _start, strand, count, *_rest = CHROMOSOME_GENES[gene]\n'
            '    return f"{first}-{last}" if strand == "+" else f"{count + 1 - last}-{count + 1 - first}"\n'
            '\n',
        ),
        (
            '        inside_of[gene] = [(bin_of(exons[a - 1][0]), bin_of(exons[b - 1][1] - 1) - bin_of(exons[a - 1][0]) + 1, departure, own, f"{a}-{b}", junction) for a, b, departure, own, junction in held]\n',
            '        inside_of[gene] = [(bin_of(exons[a - 1][0]), bin_of(exons[b - 1][1] - 1) - bin_of(exons[a - 1][0]) + 1, departure, own, numbered(gene, a, b), junction) for a, b, departure, own, junction in held]\n',
        ),
        (
            '\n'
            'def build_report(work, python):\n',
            '\n'
            '# The asset tables whose rows name genes or lesions of the real panel. The example\n'
            '# has genes of its own, so it is built with rows of its own in their place: the\n'
            '# same columns, made-up content.\n'
            'MADE_ASSETS = {\n'
            '    "report_classifier_gaps.tsv": [\n'
            '        ("classifier", "lesion", "table", "where", "at_least", "only_where", "basis"),\n'
            '        ("sparsh", "a made-up lesion of GENE1", "rearrangement_events", "side_a_name ~ GENE1", 1, "none", "made up"),\n'
            '        ("sparsh", "a made-up lesion of chromosome 5", "cn_changes", "change ~ del(5q", 1, "class_call ~ MADEUP", "made up"),\n'
            '        ("sparsh", "a made-up lesion that is not found", "rearrangement_events", "side_a_name ~ NO_SUCH_GENE", 1, "none", "made up"),\n'
            '        ("sparsh_multiome", "a made-up lesion found once and asked for twice", "cn_changes", "change = +8", 2, "none", "made up")],\n'
            '}\n'
            '\n'
            '\n'
            'def made_assets(work):\n'
            '    """Writes the example\'s own rows over the asset tables that name genes."""\n'
            '    for name, rows in MADE_ASSETS.items():\n'
            '        (work / "assets" / name).write_text(\n'
            '            "# made up for the constructed example\\n" + "\\n".join("\\t".join(str(c) for c in row) for row in rows) + "\\n")\n'
            '\n'
            '\n'
            'def build_report(work, python):\n',
        ),
        (
            '    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")\n'
            '    for file in RULE_FILES.values():\n',
            '    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")\n'
            '    made_assets(work)\n'
            '    for file in RULE_FILES.values():\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                               'drawing_rules', 'tab_parts', 'case_cards'].collect { name ->\n",
            "                               'drawing_rules', 'tab_parts', 'case_cards',\n"
            "                               'classifier_gaps'].collect { name ->\n",
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_corrections_v1', '.reportcorrections.bak', EDITS))
