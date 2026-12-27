#!/usr/bin/env python3
"""
The tab Genes: the entries of the panel by purpose, and the findings of every tab by gene.

A button for each group of the panel, its genes, and beside them their variations of
every kind, each with the tick and the exclusion it has on its own tab. The group is
one more filter of the tab Variants.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/css/report.css': [
        (
            '  .final { padding: 0; }\n'
            '}\n',
            '  .final { padding: 0; }\n'
            '}\n'
            '\n'
            '/* the tab of the genes: the purposes, the genes, their variations */\n'
            '.cr-purposes { display: flex; flex-wrap: wrap; gap: 8px; }\n'
            '.cr-purposes > button { text-align: left; padding: 7px 14px; border: 1px solid var(--cr-line); border-radius: 7px; background: #fff; color: var(--cr-ink); font: inherit; cursor: pointer; }\n'
            '.cr-purposes > button strong { display: block; }\n'
            '.cr-purposes > button span { font-size: 12.5px; color: var(--cr-soft); }\n'
            '.cr-purposes > button[aria-pressed="true"] { background: #1b5a9e; border-color: #1b5a9e; color: #fff; }\n'
            '.cr-purposes > button[aria-pressed="true"] span { color: #e3edf8; }\n'
            '.cr-panel[data-panel="genes"] { background: transparent; border: 0; padding: 0; }\n'
            '.cr-genes-two { display: grid; gap: 12px; margin-top: 12px; grid-template-columns: minmax(458px, 34%) minmax(0, 1fr); align-items: start; }\n'
            '.cr-search { height: 30px; width: 11rem; padding: 0 9px; border: 1px solid var(--cr-line); border-radius: 6px; font: inherit; }\n'
            '.cr-box { max-height: 590px; overflow: auto; border: 1px solid var(--cr-line); border-radius: 6px; }\n'
            '.cr-genes-two h3 { font-weight: 600; font-size: 15.5px; margin: 0; }\n'
            '.cr-genes-two p { margin: 5px 0; }\n'
            '.cr-genetable, .cr-variations { width: 100%; border-collapse: collapse; font-size: 13.5px; }\n'
            '.cr-genetable thead th, .cr-variations thead th { position: sticky; top: 0; z-index: 1; background: #e9edf0; padding-top: 6px; padding-bottom: 6px; padding-left: 8px; padding-right: 8px; font-size: 12.5px; text-align: left; vertical-align: bottom; }\n'
            '.cr-genetable td, .cr-genetable tbody th, .cr-variations td, .cr-variations tbody th { padding: 5px 8px; border-top: 1px solid #e6eaee; text-align: left; vertical-align: top; }\n'
            '.cr-genetable tbody tr { cursor: pointer; }\n'
            '.cr-genetable tbody tr:hover > * { background: #f3f5f7; }\n'
            '.cr-genetable tbody tr[aria-selected="true"] > * { background: #e3edf8; }\n'
            '.cr-genetable { font-size: 13px; }\n'
            '.cr-genetable td:not(.cr-dots), .cr-genetable th:not(.cr-upright) { padding-left: 5px !important; padding-right: 3px !important; }\n'
            '.cr-genetable th.cr-upright { padding: 6px 2px; width: 19px; }\n'
            '.cr-knowncol { min-width: 175px; }\n'
            '.cr-upright span { writing-mode: vertical-rl; transform: rotate(180deg); font-weight: 400; white-space: nowrap; }\n'
            '.cr-genetable td.cr-dots { padding: 5px 2px; text-align: center; vertical-align: middle; }\n'
            '.cr-dots i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; border: 1px solid #c3cbd3; }\n'
            '.cr-dots i.on { background: #33414e; border-color: #33414e; }\n'
            '.cr-copies { white-space: nowrap; }\n'
            '.cr-small { font-size: 12.5px; color: var(--cr-soft); }\n'
            '.cr-kind { display: inline-block; padding: 1px 6px; border-radius: 4px; background: #e9edf0; font-size: 11.5px; font-weight: 600; white-space: nowrap; }\n'
            '.cr-reading { font-weight: 600; }\n'
            '.cr-outside > * { background: #fafbfc; }\n'
            '.cr-nothing { margin: 14px 0; }\n'
            '.cr-kinds > button[aria-pressed="true"], .cr-genes-two .cr-segment > button[aria-pressed="true"] { background: #fff; color: var(--cr-ink); font-weight: 600; }\n'
            '.cr-kinds { gap: 0; }\n'
            '.cr-genes-two .cr-states { flex-wrap: wrap; }\n'
            '.cr-known { border-left: 3px solid var(--cr-line); padding-left: 10px; margin: 8px 0; }\n'
            '.cr-known h4 { font-size: 13px; margin: 0 0 4px; }\n'
            '.cr-variations td.cr-change { min-width: 128px; }\n'
            '.cr-variations td.cr-support, .cr-variations td.cr-reading { min-width: 84px; }\n'
            '.cr-variations td.cr-change, .cr-variations td.cr-support, .cr-variations td.cr-reading { overflow-wrap: anywhere; }\n'
            '.cr-change .cr-kind { display: none; margin-bottom: 2px; }\n'
            '@media (max-width: 1400px) {\n'
            '  .cr-genetable { font-size: 12.5px; }\n'
            '  .cr-genetable td:not(.cr-dots), .cr-genetable th:not(.cr-upright) { padding-left: 4px !important; }\n'
            '  .cr-genetable thead th, .cr-genetable .cr-small { font-size: 11.5px; }\n'
            '  .cr-variations .cr-kindcol { display: none; }\n'
            '  .cr-change .cr-kind { display: table; }\n'
            '}\n',
        ),
    ],
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '\n'
            '    /* ------------------------------------------------------ the cards of the case */\n',
            '\n'
            '    /* ------------------------------------------------- the genes and their purposes */\n'
            '\n'
            '    /* The entries of the panel by their purpose (gene_groups), and beside them the\n'
            '     * findings of the other tabs that lie in them (gene_findings): the rows of the\n'
            '     * starting view of each tab, with the tick and the exclusion they have there. */\n'
            '    var genesView = { group: -1, search: "", only: false, pick: null, kind: -1, outside: false };\n'
            '    var DEPTHS = "qc_region_depth", LEFT_OUT = "not_assessed";\n'
            '    function genesData(done) {\n'
            '      var found = manifest.gene_findings || { rows: [] }, tables_ = {};\n'
            '      found.rows.forEach(function (f) { tables_[f.table] = 1; });\n'
            '      all([function (d) { if (ready) { genomeData(d); } else { d(null); } }, function (d) { columnsOf(REGIONS, ["region", "call", "copy_number", "copies_expected"], d); },\n'
            '        function (d) { columnsOf(DEPTHS, ["region", "mean_depth", "pct_at_15"], d); }, function (d) { columnsOf(LEFT_OUT, ["name", "reason"], d); }].concat(\n'
            '        Object.keys(tables_).map(function (id) { return function (d) { columnsOf(id, [], d); }; })), done);\n'
            '    }\n'
            '    /* The findings of the chosen hypothesis; those that follow none belong to all. */\n'
            '    function findingsNow() {\n'
            '      return (manifest.gene_findings || { rows: [] }).rows.filter(function (f) {\n'
            '        var follows = f.of === null ? null : (P.specs[f.table].form || {}).follows;\n'
            '        return !follows || f.of === P.chosenKey(follows.table) || f.of === follows.every;\n'
            '      });\n'
            '    }\n'
            '    function rowOfRegion(id, region) { return built(id) ? P.tables[id].rowOf(region) : -1; }\n'
            '    /* Why nothing can be said of an entry, or null: it is a target the run left out, or\n'
            '     * the region has no depth. */\n'
            '    function whyNotRead(entry) {\n'
            '      if (built(LEFT_OUT)) {\n'
            '        for (var r = 0; r < P.tables[LEFT_OUT].rows; r++) {\n'
            '          var name = column(LEFT_OUT, "name").cell(r);\n'
            '          if (name === entry.gene || entry.regions.indexOf(name) >= 0) { return column(LEFT_OUT, "reason").cell(r); }\n'
            '        }\n'
            '      }\n'
            '      var row = entry.regions.length ? rowOfRegion(DEPTHS, entry.regions[0]) : -1;\n'
            '      if (row < 0) { return words.no_depth_stated; }\n'
            '      return num(column(DEPTHS, "pct_at_15").cell(row)) > 0 ? null : fill(words.no_base_read, { depth: column(DEPTHS, "mean_depth").cell(row) });\n'
            '    }\n'
            '    function copiesOfEntry(entry) { return entry.regions.length ? (ready ? copiesOfRegion(entry.regions[0]) : null) : null; }\n'
            '    function countOf(n, one, many) { return P.thousands(n) + " " + (n === 1 ? one : many); }\n'
            '\n'
            '    function drawGenes() {\n'
            '      panel("genes").forEach(function (node) {\n'
            '        if (!visible(node)) { return; }\n'
            '        var held = manifest.gene_groups, found = manifest.gene_findings;\n'
            '        if (!held || !found) { nothing(node, words.no_gene_groups); return; }\n'
            '        genesData(function (problem) {\n'
            '          if (problem) { nothing(node, "data/" + problem); return; }\n'
            '          var v = genesView, rows = findingsNow(), of = Object.create(null), entry = Object.create(null), marks = Object.create(null);\n'
            '          held.genes.forEach(function (g) { entry[g.gene] = g; of[g.gene] = []; });\n'
            '          rows.forEach(function (f) { f.genes.forEach(function (g) { of[g].push(f); }); });\n'
            '          drivers().forEach(function (d) { if (!marks[d.gene]) { marks[d.gene] = d; } });\n'
            '          function inGroup(g, i) { return i < 0 || g.groups.indexOf(i) >= 0; }\n'
            '          function lies(f, i) { return i < 0 || f.genes.some(function (g) { return inGroup(entry[g], i); }); }\n'
            '          function again(more) { Object.keys(more).forEach(function (k) { v[k] = more[k]; }); drawGenes(); }\n'
            '          clear(node);\n'
            '\n'
            '          /* the purposes */\n'
            '          function purpose(i, name) {\n'
            '            var genes = held.genes.filter(function (g) { return inGroup(g, i); }).length, n = rows.filter(function (f) { return lies(f, i); }).length;\n'
            '            return el("button", { type: "button", "data-group": name, "aria-pressed": v.group === i ? "true" : "false", onclick: function () { again({ group: i, pick: null, outside: false }); } },\n'
            '              [el("strong", { text: name }), el("span", { text: countOf(genes, words.gene_one, words.gene_many) + ", " + countOf(n, words.finding_one, words.finding_many) })]);\n'
            '          }\n'
            '          node.appendChild(el("div", { class: "cr-card-box cr-purposes", role: "group", "aria-label": words.purposes }, [purpose(-1, words.all_purposes)].concat(held.groups.map(function (g, i) { return purpose(i, g.name); }))));\n'
            '\n'
            '          /* the genes */\n'
            '          var name = v.group < 0 ? words.all_purposes : held.groups[v.group].name, genes = held.genes.filter(function (g) { return inGroup(g, v.group); });\n'
            '          function has(g) { return of[g.gene].length > 0; }\n'
            '          var dots = held.groups.filter(function (g) { return g.dots; }), body = el("tbody");\n'
            '          function fillGenes() {\n'
            '            clear(body);\n'
            '            var asked = v.search.trim().toLowerCase(), list = genes.filter(function (g) { return (!v.only || has(g)) && g.gene.toLowerCase().indexOf(asked) >= 0; });\n'
            '            list.sort(function (a, b) { return Number(has(b)) - Number(has(a)) || P.E.naturalCompare(a.gene, b.gene); });\n'
            '            list.forEach(function (g) {\n'
            '              var c = copiesOfEntry(g), mark = marks[g.gene], other = c && c.n !== null && c.expected !== null && c.n !== c.expected, small = of[g.gene].length;\n'
            '              var shown = mark ? mark.copies : other || (c && c.one_parent) ? c : null, picked = v.pick === g.gene;\n'
            '              body.appendChild(el("tr", { "data-entry": g.gene, tabindex: "0", "aria-selected": picked ? "true" : "false", onclick: function () { again({ pick: picked ? null : g.gene }); },\n'
            '                onkeydown: function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); again({ pick: picked ? null : g.gene }); } } },\n'
            '                [el("th", { scope: "row" }, [el("em", { text: g.gene.replace(/_/g, " ") })]), el("td", { class: "cr-small", text: g.highlight.length ? words["role_" + g.highlight.slice().sort().join("_")] : "" })].concat(\n'
            '                  dots.map(function (d) { var yes = g.groups.indexOf(held.groups.indexOf(d)) >= 0; return el("td", { class: "cr-dots" }, [el("i", { class: yes ? "on" : "", title: d.name + ": " + (yes ? words.yes : words.no) })]); }),\n'
            '                  [el("td", { class: "cr-copies" }, shown ? [el("b", { style: "color:" + D.copyColour(rules, shown, "ink", true), text: (mark ? ARROW[mark.state] + " " : "") + (shown.n === null ? "?" : shown.n) })] : []),\n'
            '                   el("td", {}, whyNotRead(g) !== null && !has(g) ? [el("span", { class: "cr-small", text: words.not_assessed })] : small ? [el("b", { text: String(small) })] : [])])));\n'
            '            });\n'
            '            if (!list.length) { body.appendChild(el("tr", {}, [el("td", { colspan: String(4 + dots.length), text: words.no_gene_found })])); }\n'
            '          }\n'
            '          var search = el("input", { type: "search", class: "cr-search", placeholder: words.find_gene, "aria-label": words.find_gene, value: v.search, autocomplete: "off" });\n'
            '          search.addEventListener("input", function () { v.search = search.value; fillGenes(); });\n'
            '          fillGenes();\n'
            '          function choice(act, on, text, more) { return el("button", { type: "button", "data-act": act, "aria-pressed": on ? "true" : "false", text: text, onclick: function () { again(more); } }); }\n'
            '          var left = el("section", { class: "cr-card-box" }, [el("h3", { text: words.genes_heading + ": " + name }),\n'
            '            v.group < 0 ? null : el("p", { class: "cr-about", text: held.groups[v.group].note + ". " + words.several_groups }),\n'
            '            el("div", { class: "cr-line" }, [search, el("span", { class: "cr-segment" }, [choice("genes-all", !v.only, fill(words.all_n, { n: genes.length }), { only: false }),\n'
            '              choice("genes-found", v.only, words.with_finding + " " + genes.filter(has).length, { only: true })])]),\n'
            '            el("div", { class: "cr-box" }, [el("table", { class: "cr-genetable" }, [el("thead", {}, [el("tr", {}, [el("th", { text: words.gene }), el("th", { text: words.role })].concat(\n'
            '              dots.map(function (d) { return el("th", { class: "cr-upright" }, [el("span", { text: d.name })]); }), [el("th", { text: words.copies_heading }), el("th", { text: words.variants_heading })]))]), body])])].filter(Boolean));\n'
            '\n'
            '          /* their variations */\n'
            '          var there = v.pick ? of[v.pick] : v.outside ? rows : rows.filter(function (f) { return lies(f, v.group); });\n'
            '          var outside = v.group < 0 ? [] : rows.filter(function (f) { return !lies(f, v.group); });\n'
            '          var list = there.filter(function (f) { return v.kind < 0 || f.kind === v.kind; }), known = v.group < 0 ? [] : held.markers.filter(function (m) { return m.group === name; });\n'
            '          list = list.filter(function (f) { return lies(f, v.group); }).concat(list.filter(function (f) { return !lies(f, v.group); }));\n'
            '          function knownOf(names) {\n'
            '            return known.filter(function (m) { return names.indexOf(m.gene) >= 0; }).map(function (m) {\n'
            '              return el("div", { "data-known": m.gene }, [names.length > 1 ? el("em", { text: m.gene + ": " }) : null, el("strong", { text: m.therapy }), ", " + m.direction, el("div", { class: "cr-small", text: m.lesion })].filter(Boolean)); });\n'
            '          }\n'
            '          var heads = [words.include, words.gene, words.kind, words.change, words.share_or_copies, words.support, words.reading, known.length ? words.known_for_gene : words.groups_heading];\n'
            '          var right = el("section", { class: "cr-card-box", "data-variations": v.pick || name }, [\n'
            '            el("div", { class: "cr-line" }, [el("h3", {}, v.pick ? [words.variations_in + " ", el("em", { text: v.pick.replace(/_/g, " ") })] : [words.variations + ": " + name]),\n'
            '              v.pick ? el("button", { type: "button", class: "cr-link", "data-act": "whole-group", text: words.whole_group, onclick: function () { again({ pick: null }); } }) : null,\n'
            '              v.pick && ready && entry[v.pick].regions.length ? el("button", { type: "button", class: "cr-link", "data-act": "open-gene", text: words.open_gene, onclick: function () { openGene(entry[v.pick].regions[0], v.pick, true); } }) : null,\n'
            '              el("span", { class: "cr-segment cr-right cr-kinds" }, [choice("kind", v.kind < 0, words.all_kinds + " " + there.length, { kind: -1 })].concat(found.kinds.map(function (k, i) {\n'
            '                return choice("kind", v.kind === i, k + " " + there.filter(function (f) { return f.kind === i; }).length, { kind: i }); })))].filter(Boolean))]);\n'
            '          if (list.length) {\n'
            '            right.appendChild(el("div", { class: "cr-box" }, [el("table", { class: "cr-variations" }, [el("thead", {}, [el("tr", {}, heads.map(function (h) { return el("th", { class: h === words.kind ? "cr-kindcol" : null, text: h }); }))]),\n'
            '              el("tbody", {}, list.map(function (f) {\n'
            '                var row = P.tables[f.table].rowOf(f.key), ink = null, in_ = [];\n'
            '                if (f.table === DRIVERS || f.table === CHANGES) { var d = drivers().filter(function (x) { return x.table === f.table && x.row === row; })[0]; ink = d ? D.copyColour(rules, d.copies, "ink") : null; }\n'
            '                f.genes.forEach(function (g) { entry[g].groups.forEach(function (i) { if (in_.indexOf(i) < 0) { in_.push(i); } }); });\n'
            '                return el("tr", { "data-finding-of": f.table, "data-finding-key": f.key, class: lies(f, v.group) ? "" : "cr-outside" }, [el("td", {}, [stateOfRow(f.table, row)]),\n'
            '                  el("th", { scope: "row" }, [f.genes.length ? el("em", { text: f.genes.join(", ").replace(/_/g, " ") }) : el("span", { class: "cr-small", text: f.named.join(", ") || words.no_entry })]), el("td", { class: "cr-kindcol" }, [el("span", { class: "cr-kind", text: found.kinds[f.kind] })]),\n'
            '                  el("td", { class: "cr-change" }, [el("span", { class: "cr-kind", text: found.kinds[f.kind] }), el("strong", { style: ink ? "color:" + ink : null, text: f.change }), el("div", { class: "cr-small", text: f.detail })]), el("td", { style: ink ? "color:" + ink : null, text: f.value }),\n'
            '                  el("td", { class: "cr-support" }, [f.support, el("div", { class: "cr-small", text: f.callers })]), el("td", { class: "cr-reading", style: ink ? "color:" + ink : null, text: f.reading }),\n'
            '                  known.length ? el("td", { class: "cr-small cr-knowncol" }, knownOf(f.genes)) : el("td", { class: "cr-small", text: f.genes.length ? in_.sort(function (a, b) { return a - b; }).map(function (i) { return held.groups[i].name; }).join(", ") : words.no_entry })]);\n'
            '              }))])]));\n'
            '          } else if (v.pick) {\n'
            '            var one = entry[v.pick], why = whyNotRead(one), c = copiesOfEntry(one), depth = one.regions.length ? rowOfRegion(DEPTHS, one.regions[0]) : -1;\n'
            '            right.appendChild(el("p", { class: "cr-nothing", "data-state": there.length ? "other kind" : why === null ? "no variation" : "not assessed" }, there.length ? [el("strong", { text: words.no_variation_of_kind })]\n'
            '              : why !== null ? [el("strong", { text: words.not_assessed_gene }), " " + why] : [el("strong", { text: words.no_variation }), " " + fill(words.region_read, { depth: column(DEPTHS, "mean_depth").cell(depth), share: column(DEPTHS, "pct_at_15").cell(depth),\n'
            '                copies: c === null || c.n === null ? words.copies_not_settled : (c.one_parent ? words.copies_one_parent : c.n + " " + (c.n === 1 ? words.copy_one : words.copies)) + (c.expected !== null && c.expected !== c.n ? " (" + fill(words.copies_expected, { n: c.expected }) + ")" : "") })]));\n'
            '          } else { right.appendChild(el("p", { class: "cr-nothing", "data-state": "none" }, [el("strong", { text: v.kind < 0 ? words.no_variation_in_group : words.no_variation_of_kind })])); }\n'
            '          if (v.pick && known.length && !list.length && knownOf([v.pick]).length) { right.appendChild(el("div", { class: "cr-known" }, [el("h4", { text: words.known_for_gene })].concat(knownOf([v.pick])))); }\n'
            '          if (known.length) { right.appendChild(el("p", { class: "cr-small", text: words.known_is_not_reading })); }\n'
            '          if (outside.length && !v.pick) {\n'
            '            right.appendChild(el("p", { class: "cr-gap", "data-outside": outside.length }, [el("strong", { text: fill(outside.length === 1 ? words.outside_one : words.outside_many, { n: P.thousands(outside.length) }) + " " }),\n'
            '              el("button", { type: "button", class: "cr-link", "data-act": "outside", "aria-expanded": v.outside ? "true" : "false", text: v.outside ? words.hide_them : words.show_them, onclick: function () { again({ outside: !v.outside }); } })]));\n'
            '          }\n'
            '          /* what no gene can carry, and what the reader included beyond the starting views */\n'
            '          found.left_out.filter(function (x) { return x.of === null || x.of === key(); }).forEach(function (x) {\n'
            '            right.appendChild(el("p", { class: "cr-small", "data-left-out": x.table }, [fill(x.words, { n: x.n }) + ", ", el("button", { type: "button", class: "cr-link", text: words.on_their_tab, onclick: function () { P.showTab(P.specs[x.table].tab, P.partWith(P.specs[x.table].tab, x.table)); window.scrollTo(0, 0); } })]));\n'
            '          });\n'
            '          var beyond = 0, listed = Object.create(null);\n'
            '          found.rows.forEach(function (f) { listed[f.table + "\\u0001" + f.key] = 1; });\n'
            '          Object.keys(found.rows.reduce(function (o, f) { o[f.table] = 1; return o; }, {})).forEach(function (id) { P.selection().keys(id).forEach(function (k) { if (!listed[id + "\\u0001" + k] && !(id === CHANGES && P.isWord(column(CHANGES, "region").cell(P.tables[id].rowOf(k))))) { beyond++; } }); });\n'
            '          if (beyond) { right.appendChild(el("p", { class: "cr-small", "data-beyond": beyond, text: fill(words.included_beyond, { n: beyond }) })); }\n'
            '          right.appendChild(el("p", { class: "cr-small", text: words.findings_are }));\n'
            '          node.appendChild(el("div", { class: "cr-genes-two" }, [left, right]));\n'
            '          var on = body.querySelector(\'[aria-selected="true"]\');\n'
            '          if (on) { on.scrollIntoView({ block: "nearest" }); }\n'
            '        });\n'
            '      });\n'
            '    }\n'
            '\n'
            '    /* ------------------------------------------------------ the cards of the case */\n',
        ),
        (
            '      if (node.querySelector(\'[data-panel="gaps"]\')) { drawGaps(); }\n'
            '      if (node.querySelector(\'[data-panel="chromosome"]\')) { load(ready ? [fileOf("base")] : [], function () { drawChromosome(); drawGene(); }); }\n',
            '      if (node.querySelector(\'[data-panel="gaps"]\')) { drawGaps(); }\n'
            '      if (node.querySelector(\'[data-panel="genes"]\')) { drawGenes(); }\n'
            '      if (node.querySelector(\'[data-panel="chromosome"]\')) { load(ready ? [fileOf("base")] : [], function () { drawChromosome(); drawGene(); }); }\n',
        ),
        (
            '    function chosen(id) { if (id === HYP) { drawGenome(); drawChromosome(); drawGene(); drawCircle(); drawGaps(); drawCards(); } }\n',
            '    function chosen(id) { if (id === HYP) { drawGenome(); drawChromosome(); drawGene(); drawCircle(); drawGaps(); drawCards(); drawGenes(); } }\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'import follow_columns  # noqa: E402\n'
            'import gene_groups  # noqa: E402\n',
            'import follow_columns  # noqa: E402\n'
            'import gene_findings  # noqa: E402\n'
            'import gene_groups  # noqa: E402\n',
        ),
        (
            '    except gene_groups.GroupError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n',
            '    except gene_groups.GroupError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '\n'
            '\n'
            'def panel_regions(rule_files):\n'
            '    """The names of the regions of the panel, by the file of them; none without."""\n'
            '    files = drawings.REFERENCES["t2t"]["regions"]\n'
            '    return drawings.read_regions(rule_files[files]) if files in rule_files else {}\n'
            '\n'
            '\n'
            'def findings_of(cfg, groups, rule_files, held, entries):\n'
            '    """The findings the tab of the genes sorts (gene_findings.make), or None."""\n'
            '    try:\n'
            '        return gene_findings.make(gene_findings.read(cfg), groups, panel_regions(rule_files), held, entries, cfg.form_of, cfg.words)\n'
            '    except gene_findings.FindingError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n',
        ),
        (
            '        added.append(name)\n'
            '    following = follow_table(spec, cfg, table, made, inputs, case, rule_files or {},\n',
            '        added.append(name)\n'
            '    if form["groups_by"] and gene_findings.GROUPS_COLUMN not in table.names:\n'
            '        rule = form["groups_by"]\n'
            '        lacking = [c for c in rule["genes"] + [rule["region"]] if c and c not in table.names]\n'
            '        if lacking:\n'
            '            raise BuildError(f"table {tid}: no column {\', \'.join(lacking)} (groups_by of report_forms.tsv)")\n'
            '        table.add_column(gene_findings.GROUPS_COLUMN, gene_findings.group_cells(\n'
            '            groups, panel_regions(rule_files or {}), rule, table, words))\n'
            '        added.append(gene_findings.GROUPS_COLUMN)\n'
            '    following = follow_table(spec, cfg, table, made, inputs, case, rule_files or {},\n',
        ),
        (
            '        raise BuildError(str(exc)) from exc\n'
            '    if tab_blocks is not None:\n',
            '        raise BuildError(str(exc)) from exc\n'
            '    gene_finds = findings_of(cfg, groups, rule_files, held, entries)\n'
            '    if tab_blocks is not None:\n',
        ),
        (
            '        "gene_groups": None if groups is None else gene_groups.manifest_entry(\n'
            '            groups, drawings.read_regions(rule_files[drawings.REFERENCES["t2t"]["regions"]])\n'
            '            if drawings.REFERENCES["t2t"]["regions"] in rule_files else {}),\n',
            '        "gene_groups": None if groups is None else gene_groups.manifest_entry(groups, panel_regions(rule_files)),\n'
            '        "gene_findings": gene_finds,\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            'import final_report  # noqa: E402\n'
            'import igv_pages  # noqa: E402\n',
            'import final_report  # noqa: E402\n'
            'import gene_findings  # noqa: E402\n'
            'import igv_pages  # noqa: E402\n',
        ),
        (
            '        problems.add(tid, "its rows are not the genes the segments and report_gene_groups.tsv give")\n'
            '\n',
            '        problems.add(tid, "its rows are not the genes the segments and report_gene_groups.tsv give")\n'
            '\n'
            '\n'
            'def check_findings(manifest, cfg, held, rule_files, problems):\n'
            '    """What the tab of the genes sorts: made again from the tables of the page it is\n'
            '    the same, no row of a starting view is missing or stands twice, and the column of\n'
            '    the groups is that of the rows."""\n'
            '    entries = {t["id"]: t for t in manifest.get("tables", [])}\n'
            '    try:\n'
            '        groups = build_report.panel_groups(cfg, rule_files)\n'
            '        want = build_report.findings_of(cfg, groups, rule_files, held, entries)\n'
            '    except (build_report.BuildError, KeyError, ValueError) as exc:\n'
            '        problems.add("gene findings", f"cannot be worked out again: {exc}")\n'
            '        return\n'
            '    got = manifest.get("gene_findings")\n'
            '    if got != json.loads(json.dumps(want)):\n'
            '        problems.add("gene findings", "they are not the rows of the starting views the asset tables name")\n'
            '    if want is not None:\n'
            '        for row in gene_findings.read(cfg):\n'
            '            entry = entries.get(row["table"]) or {}\n'
            '            if entry.get("status") != "built":\n'
            '                continue\n'
            '            listed = [r["key"] for r in got["rows"] if r["table"] == row["table"]]\n'
            '            left = sum(x["n"] for x in got["left_out"] if x["table"] == row["table"])\n'
            '            if len(set(listed)) != len(listed) or len(listed) + left != entry["default_rows"]:\n'
            '                problems.add("gene findings", f"{row[\'table\']}: {len(listed)} rows and {left} left out by name, "\n'
            '                                              f"{entry[\'default_rows\']} in its starting view")\n'
            '    for tid, table in held.items():\n'
            '        rule = cfg.form_of(tid)["groups_by"]\n'
            '        if rule and gene_findings.GROUPS_COLUMN in (entries[tid].get("added") or []) \\\n'
            '                and table["column"](gene_findings.GROUPS_COLUMN) != gene_findings.group_cells(\n'
            '                    groups, build_report.panel_regions(rule_files), rule,\n'
            '                    column_store.table_of(table["names"], {n: table["column"](n) for n in table["names"]}, table["rows"]), cfg.words):\n'
            '            problems.add(tid, "the groups of its rows are not those of report_gene_groups.tsv")\n'
            '\n',
        ),
        (
            '    check_overview(manifest, cfg, assets, held, cfg.words, problems)\n'
            '    check_charts(manifest, cfg, held, problems)\n',
            '    check_overview(manifest, cfg, assets, held, cfg.words, problems)\n'
            '    check_findings(manifest, cfg, held, rule_files or {}, problems)\n'
            '    check_charts(manifest, cfg, held, problems)\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '                (gene_groups.py)\n'
            '  changes_of    KIND|TABLE: the rows are the changes of copy number, from the\n',
            '                (gene_groups.py)\n'
            '  groups_by     COLUMN|COLUMN or COLUMN: the table gets the column gene_groups,\n'
            '                the groups (report_gene_groups.tsv) of the entries of the\n'
            '                panel its rows name in the first columns, or, for a name\n'
            '                that is no entry, of the region in the last\n'
            '                (gene_findings.py)\n'
            '  changes_of    KIND|TABLE: the rows are the changes of copy number, from the\n',
        ),
        (
            '              "file_links", "report_columns", "findings", "excluded_columns")\n',
            '              "file_links", "report_columns", "findings", "excluded_columns", "groups_by")\n',
        ),
        (
            '                "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "file_links": None, "report_columns": None,\n',
            '                "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "groups_by": None, "file_links": None, "report_columns": None,\n',
        ),
        (
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "file_links": None, "report_columns": None,\n'
            '            "findings": False, "excluded_columns": None,\n',
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "groups_by": None, "file_links": None, "report_columns": None,\n'
            '            "findings": False, "excluded_columns": None,\n',
        ),
        (
            '            form["drivers_of"] = {"table": source, "changes": changes}\n'
            '        if "index_of" in of:\n',
            '            form["drivers_of"] = {"table": source, "changes": changes}\n'
            '        if "groups_by" in of:\n'
            '            named, _or, region = of["groups_by"].partition(" or ")\n'
            '            if made:\n'
            '                raise ConfigError(f"{where}: groups_by is a rule of a table read from files")\n'
            '            form["groups_by"] = {"genes": column_names(named, f"{where}, groups_by"),\n'
            '                                 "region": column_name(region, f"{where}, groups_by") if region else None}\n'
            '        if "index_of" in of:\n',
        ),
    ],
    'bin/report_builder/tab_parts.py': [
        (
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps")\n',
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes")\n',
        ),
    ],
    'tests/test_report_browser_drawings.py': [
        (
            '          const row = document.querySelector(\'.rt[data-table="\' + t + \'"] tr[data-key="\' + k + \'"]\'), p = document.querySelector(\'.cr-panel [data-state-of="\' + t + \'"][data-state-key="\' + k + \'"]\');\n',
            '          const row = document.querySelector(\'.rt[data-table="\' + t + \'"] tr[data-key="\' + k + \'"]\'), p = document.querySelector(\'.cr-panel:not([data-panel="genes"]) [data-state-of="\' + t + \'"][data-state-key="\' + k + \'"]\');\n',
        ),
        (
            '            place = f\'.cr-panel [data-state-of="{table}"][data-state-key={json.dumps(key)}]\'\n',
            '            place = f\'.cr-panel:not([data-panel="genes"]) [data-state-of="{table}"][data-state-key={json.dumps(key)}]\'\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '    check("11 nine tabs in their order",\n'
            '          [t["order"] for t in cfg.tabs] == list(range(1, 10)), str([t["id"] for t in cfg.tabs]))\n',
            '    check("11 ten tabs in their order",\n'
            '          [t["order"] for t in cfg.tabs] == list(range(1, 11)), str([t["id"] for t in cfg.tabs]))\n',
        ),
        (
            '                 ("report_tabs.tsv", "files\\t9\\t", "quality\\t9\\t"), "twice"),\n',
            '                 ("report_tabs.tsv", "files\\t10\\t", "quality\\t10\\t"), "twice"),\n',
        ),
    ],
    'tests/test_report_inputs.py': [
        (
            ' 14. both tables                                    load; nine tabs\n',
            ' 14. both tables                                    load; ten tabs\n',
        ),
        (
            '    check("14 nine tabs, numbered from 1",\n'
            '          [t["order"] for t in tabs] == [str(n) for n in range(1, 10)],\n',
            '    check("14 ten tabs, numbered from 1",\n'
            '          [t["order"] for t in tabs] == [str(n) for n in range(1, 11)],\n',
        ),
    ],
    'tests/test_report_parts.py': [
        (
            '                                              for its own gene\n'
            '"""\n',
            '                                              for its own gene\n'
            ' 10. the findings by gene (gene_findings.py)  every row of a starting view once,\n'
            '                                              under the entries it names or those\n'
            '                                              of its region; what belongs to none\n'
            '                                              is kept and counted\n'
            '"""\n',
        ),
        (
            'import change_table  # noqa: E402\n'
            'import gene_groups  # noqa: E402\n',
            'import change_table  # noqa: E402\n'
            'import column_store  # noqa: E402\n'
            'import gene_findings  # noqa: E402\n'
            'import gene_groups  # noqa: E402\n',
        ),
        (
            '\n'
            'GOOD = \'<svg class="dr" viewBox="0 0 10 10" width="100%" data-drawing="x"><g data-go="event:1"><title>a &lt; b</title><path d="M0 0L5 5" stroke="#000"/></g><text x="1" y="2">words &amp; more</text></svg>\'\n',
            '\n'
            'def findings(folder):\n'
            '    """What the tab of the genes sorts: rows of other tables, by the entries they name."""\n'
            '    cfg = Settings(folder)\n'
            '    cfg.columns = {"small": [], "whole": []}\n'
            '    groups = {"groups": [{"name": "One"}, {"name": "Two"}], "genes": {"G1": {"groups": [0]}, "G2": {"groups": [0, 1]}, "G3": {"groups": [1]}}, "markers": []}\n'
            '    rows = [[1, "Small", "small", "none", "none", "gene", "label", "{p|c}", "{c} ; {extra}", "{share}%", "{alt} of {alt+ref} reads", "none", "{class}"],\n'
            '            [2, "Whole", "whole", "region != not applicable", "{n} of whole chromosomes", "gene|also", "region", "{change}", "none", "{copies}", "none", "none", "none"]]\n'
            '    tsv(cfg.assets / gene_findings.FILE, gene_findings.COLUMNS, rows)\n'
            '    listed = gene_findings.read(cfg)\n'
            '    small = dict(id=["a", "b", "c", "d"], gene=["G1", "OLDNAME", "OTHER", "G3"], label=["G1", "G2,G3", "none", "G3"], p=["NP_1.1:p.(X1Y)", "none", "not assessed: why", "p.?"], c=["NM_1.1:c.1A>T", "c.2A>T", "c.3A>T", "c.4A>T"],\n'
            '                 extra=["none", "more", "none", "none"], share=["40", "none", "3", "4"], alt=["4", "2", "3", "1"], ref=["6", "none", "1", "1"], **{"class": ["VUS", "none", "VUS", "VUS"]}, view=["yes", "yes", "yes", "no"])\n'
            '    whole = dict(id=["1:x", "1:G1", "2:G1"], of=["1", "1", "2"], gene=["none", "G1/G2", "G1"], also=["none", "none", "none"], region=["not applicable", "G1", "G1"], change=["del", "loss", "loss"], copies=["1", "1", "0"])\n'
            '    held = {"small": dict(table(**small), names=list(small)), "whole": dict(table(**whole), names=list(whole))}\n'
            '    entries = {"small": {"status": "built", "key": ["id"], "default_filters": {"view": {"kind": "in", "values": ["yes"]}}, "default_sort": []},\n'
            '               "whole": {"status": "built", "key": ["id"], "default_filters": {}, "default_sort": []}}\n'
            '    forms = {"small": {"follows": None}, "whole": {"follows": {"table": "h", "column": "of"}}}.__getitem__\n'
            '    words = ["", "none", "not assessed", "not applicable"]\n'
            '    made = gene_findings.make(listed, groups, ["G1", "G2,G3"], held, entries, forms, words)\n'
            '    got = {r["key"]: r for r in made["rows"]}\n'
            '    check("10 the rows of the starting view, and no other", list(got) == ["a", "b", "c", "1:G1", "2:G1"], list(got))\n'
            '    check("10 by the entry a row names, else by its region of the panel, else by none, with the name it states",\n'
            '          [got[k]["genes"] for k in ("a", "b", "c", "1:G1")] == [["G1"], ["G2", "G3"], [], ["G1", "G2"]] and got["c"]["named"] == ["OTHER"], str([got[k]["genes"] for k in got]))\n'
            '    check("10 its cells: the first that states something, a sum, no sequence before a change; a part that states nothing is left out",\n'
            '          (got["a"]["change"], got["a"]["detail"], got["a"]["support"], got["b"]["change"], got["b"]["detail"], got["b"]["value"], got["b"]["support"], got["c"]["change"], got["b"]["reading"])\n'
            '          == ("p.(X1Y)", "c.1A>T", "4 of 10 reads", "c.2A>T", "c.2A>T, more", "", "", "c.3A>T", ""), str(got["b"]))\n'
            '    check("10 a row names the choice it belongs to", (got["a"]["of"], got["1:G1"]["of"], got["2:G1"]["of"]) == (None, "1", "2"))\n'
            '    check("10 what no gene can carry is counted, never dropped", made["left_out"] == [{"table": "whole", "of": "1", "n": 1, "words": "{n} of whole chromosomes"}], str(made["left_out"]))\n'
            '    cells_of = column_store.table_of(list(small), small, 4)\n'
            '    check("10 the groups of a row, for a filter", gene_findings.group_cells(groups, ["G1", "G2,G3"], {"genes": ["gene"], "region": "label"}, cells_of, words)\n'
            '          == ["One", "One;Two", gene_findings.NO_GROUP, "Two"])\n'
            '    for name, row in (("a table that is none", rows[0][:2] + ["nothing"] + rows[0][3:]), ("a condition without words for what it leaves out", rows[1][:4] + ["none"] + rows[1][5:])):\n'
            '        tsv(cfg.assets / gene_findings.FILE, gene_findings.COLUMNS, [row])\n'
            '        said = refused(lambda: gene_findings.read(cfg), gene_findings.FindingError)\n'
            '        check(f"10 {name} is refused", said is True, str(said))\n'
            '    held["small"]["names"] = [n for n in held["small"]["names"] if n != "class"]\n'
            '    said = refused(lambda: gene_findings.make(listed, groups, [], held, entries, forms, words), gene_findings.FindingError, "class")\n'
            '    check("10 a column the table does not have is refused, by name", said is True, str(said))\n'
            '\n'
            '\n'
            'GOOD = \'<svg class="dr" viewBox="0 0 10 10" width="100%" data-drawing="x"><g data-go="event:1"><title>a &lt; b</title><path d="M0 0L5 5" stroke="#000"/></g><text x="1" y="2">words &amp; more</text></svg>\'\n',
        ),
        (
            '        for name, part in (("parts", parts), ("cards", cards), ("changes", changes), ("drivers", drivers)):\n',
            '        for name, part in (("parts", parts), ("cards", cards), ("changes", changes), ("drivers", drivers), ("findings", findings)):\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '    names = [f"GENE{n}" for n in range(1, 9)] + [f"REGION{n}" for n in range(9, QUALITY_REGIONS + 1)]\n',
            '    names = [f"GENE{n}" for n in range(1, 9)] + [f"{\'GENE\' if 11 <= n <= 23 else \'REGION\'}{n}" for n in range(9, QUALITY_REGIONS + 1)]\n',
        ),
        (
            '                 for name, start in (("TARGET1", 500), ("TARGET2", 800))])\n',
            '                 for name, start in (("TARGET1", 500), ("TARGET2", 800), ("ARRAY_REGION", 1100))])\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                               'gene_groups', 'gene_group_notes', 'therapy_markers'].collect { name ->\n",
            "                               'gene_groups', 'gene_group_notes', 'therapy_markers',\n"
            "                               'gene_findings'].collect { name ->\n",
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_genes_tab_v1', '.reportgenestab.bak', EDITS))
