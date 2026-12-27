#!/usr/bin/env python3
"""
Copy number in the report: colours by copies, bins of 100 kb, highlighted genes.

A dot has the colour of the copies the chosen hypothesis gives its place, on every
drawing and in print. One more counting step makes bins of 100 kb for the drawing of a
chromosome and for nothing else. Tumour suppressors with fewer copies than the
hypothesis expects and oncogenes with more are named above the genome and marked on
the chromosome.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/css/report.css': [
        (
            '.cr-parts > button[aria-pressed="true"] { background: #fff; color: var(--cr-ink); font-weight: 600; }\n',
            '.cr-parts > button[aria-pressed="true"], .cr-bins > button[aria-pressed="true"] { background: #fff; color: var(--cr-ink); font-weight: 600; }\n',
        ),
        (
            '.rt-more-columns { color: #7a4b00; font-size: 12.5px; }\n'
            '.cr-gap { margin: 2px 0 6px; font-weight: 400; font-size: 13px; color: #7a4b00; }\n',
            '.rt-more-columns { color: #7a4b00; font-size: 12.5px; }\n'
            '.cr-drivers { gap: 5px 7px; flex-wrap: wrap; }\n'
            '.cr-driver-kind { font-size: 13px; margin-right: 4px; }\n'
            '.cr-chip { border: 1px solid; border-radius: 5px; padding: 2px 8px; font: inherit; font-size: 12.5px; cursor: pointer; white-space: nowrap; }\n'
            '.cr-chip em { font-weight: 700; }\n'
            '.cr-bins > button:disabled { color: #8a96a2; cursor: default; }\n'
            '.cr-part-of { font-weight: 600; }\n'
            '.cr-gap { margin: 2px 0 6px; font-weight: 400; font-size: 13px; color: #7a4b00; }\n',
        ),
    ],
    'bin/report_builder/assets/js/report_drawings.js': [
        (
            '  }\n'
            '  function colourOf(rules, state) { return rules.colour[state] || rules.colour["not assessed"]; }\n'
            '  function niceStep(span, about) {\n',
            '  }\n'
            '  function niceStep(span, about) {\n',
        ),
        (
            '\n'
            '  /* ------------------------------------------------------------ genome */\n',
            '\n'
            '  /* ------------------------------------------------------------ copies */\n'
            '\n'
            '  /* The colour of a number of copies under the chosen hypothesis: `which` is copies\n'
            '   * (a dot), ink (words) or tint (the ground of a button). Null: not settled. Two\n'
            '   * copies of one parent have a colour of their own where `allelic` is asked. */\n'
            '  function copyKey(c, allelic) {\n'
            '    if (!c || c.n === null || c.n === undefined || isNaN(c.n)) { return "not settled"; }\n'
            '    return allelic && c.one_parent ? "one parent" : String(Math.min(6, Math.max(0, Math.round(c.n))));\n'
            '  }\n'
            '  function copyColour(rules, c, which, allelic) {\n'
            '    var held = rules[which || "copies"], k = copyKey(c, allelic);\n'
            '    return held[k] || (which === "ink" ? INK : which === "tint" ? "#FFFFFF" : held["not settled"]);\n'
            '  }\n'
            '\n'
            '  /* Dots of one track: gathered by colour, each colour one path; a dot that is not\n'
            '   * settled is hollow. Dots that fall on one half of a point are drawn once. */\n'
            '  function dotTrack(rules) {\n'
            '    var held = {}, seen = Object.create(null), all = Object.create(null);\n'
            '    return {\n'
            '      add: function (c, x, y, allelic) {\n'
            '        var k = copyKey(c, allelic), a = Math.round(x * 2) / 2, b = Math.round(y * 2) / 2, id = k + a + "," + b;\n'
            '        all[k] = (all[k] || 0) + 1;\n'
            '        if (seen[id]) { return; }\n'
            '        seen[id] = 1; (held[k] = held[k] || []).push([a, b]);\n'
            '      },\n'
            '      svg: function (width, name) {\n'
            '        return ["2", "not settled", "one parent", "0", "1", "3", "4", "5", "6"].filter(function (k) { return held[k]; }).map(function (k) {\n'
            '          var usual = k === "2", w = usual ? width : width * 1.3, colour = rules.copies[k], d = "";\n'
            '          if (k === "not settled") {\n'
            '            var r = Math.max(1.2, w * 0.45);\n'
            '            held[k].forEach(function (p) { d += "M" + n1(p[0] - r) + " " + p[1] + "a" + n1(r) + " " + n1(r) + " 0 1 0 " + n1(2 * r) + " 0a" + n1(r) + " " + n1(r) + " 0 1 0 " + n1(-2 * r) + " 0"; });\n'
            '            return path(d, { fill: "#FFFFFF", stroke: colour, "stroke-width": n1(Math.max(0.7, r * 0.4)), "data-marks": name, "data-copies": k, "data-n": all[k] });\n'
            '          }\n'
            '          held[k].forEach(function (p) { d += "M" + p[0] + " " + p[1] + "h.01"; });\n'
            '          return path(d, { stroke: colour, "stroke-opacity": usual ? 0.6 : 0.9, "stroke-width": n1(w), "stroke-linecap": "round", fill: "none", "data-marks": name, "data-copies": k, "data-n": all[k] });\n'
            '        }).join("");\n'
            '      }\n'
            '    };\n'
            '  }\n'
            '\n'
            '  /* The lines at which one to four copies lie under the hypothesis. */\n'
            '  function copyLevels(v, x0, x1, Y, size) {\n'
            '    var last = null;\n'
            '    return [2, 1, 3, 4].map(function (n) {\n'
            '      var at = v.levelOf ? v.levelOf(n) : null;\n'
            '      if (at === null || at < v.rules.depth_low || at > v.rules.depth_high) { return ""; }\n'
            '      var y = Y(at), room = last === null || last.every(function (o) { return Math.abs(o - y) >= 10; });\n'
            '      if (room) { last = (last || []).concat([y]); }\n'
            '      return line(x0, y, x1, y, v.rules.level[String(n)], 1, { "stroke-dasharray": "5 4", "data-level-line": n }) + (room ? text(x1 + 5, y + 4, n + "n", { size: size || 11.5, fill: SOFT }) : "");\n'
            '    }).join("");\n'
            '  }\n'
            '\n'
            '  /* The level the hypothesis gives each segment, dark over the dots: in the depth,\n'
            '   * and in the allele share on both sides of one half. */\n'
            '  function segmentLines(list, X, depthY, shareY) {\n'
            '    var d = "";\n'
            '    list.forEach(function (s) {\n'
            '      var x0 = X(s.chrom, s.start), x1 = Math.max(x0 + 3, X(s.chrom, s.end));\n'
            '      if (s.depth !== null && !isNaN(s.depth)) { d += "M" + n1(x0) + " " + n1(depthY(s.depth)) + "H" + n1(x1); }\n'
            '      if (s.share !== null && !isNaN(s.share) && s.copies && s.copies.n !== 0) {\n'
            '        (Math.abs(s.share - 0.5) < 0.01 ? [0.5] : [s.share, 1 - s.share]).forEach(function (b) { d += "M" + n1(x0) + " " + n1(shareY(b)) + "H" + n1(x1); });\n'
            '      }\n'
            '    });\n'
            '    return path(d, { stroke: "#0F172A", "stroke-width": 2.4, fill: "none", "data-lines": "predicted", "data-segments": list.length });\n'
            '  }\n'
            '\n'
            '  /* What each colour means; gives the width it took. */\n'
            '  function copyKeyLine(rules, x, y, size) {\n'
            '    var out = "", at = x;\n'
            '    [["0", 0], ["1", 1], ["2", 2], ["3", 3], ["4", 4], ["5", 5], ["6", 6], ["one parent", null], ["not settled", null]].forEach(function (k) {\n'
            '      var words = rules.label["copies_" + k[0].replace(" ", "_")];\n'
            '      out += tag("circle", k[0] === "not settled" ? { cx: n1(at + 4), cy: n1(y), r: 3.8, fill: "#FFFFFF", stroke: rules.copies[k[0]], "stroke-width": 1.5 } : { cx: n1(at + 4), cy: n1(y), r: 4.3, fill: rules.copies[k[0]] }) +\n'
            '        text(at + 13, y + 4, words, { size: size, fill: "#33414E", part: "key" });\n'
            '      at += 24 + wide(words, size) * 1.04;\n'
            '    });\n'
            '    return tag("g", { "data-key-line": "copies" }, out);\n'
            '  }\n'
            '\n'
            '  /* A name on the plot, on a white edge that keeps it apart from the dots. */\n'
            '  function halo(x, y, inner, o) {\n'
            '    return "<text" + attrs({ x: n1(x), y: n1(y), "font-size": o.size, "font-weight": 700, fill: o.fill, "text-anchor": o.anchor || "middle", stroke: "#FFFFFF", "stroke-width": 3.6, "paint-order": "stroke",\n'
            '      "stroke-linejoin": "round", "data-part": o.part }) + ">" + inner + "</text>";\n'
            '  }\n'
            '\n'
            '  /* ------------------------------------------------------------ genome */\n',
        ),
        (
            '  /* v: {chroms, rules, width, title, key (of the hypothesis), depth: [{chrom,\n'
            '   * start, end, value, panel}], arms: [{chrom, start, end, depth, share}],\n'
            '   * segments: [{chrom, start, end, depth, share, state}], sites (the grid of\n'
            '   * the builder), changes: [{name, chrom, start, end, kind}], arcs: [{key, name,\n'
            '   * a: {chrom, arm, share}, b}], chosen (a chromosome)} */\n',
            '  /* v: {chroms, rules, width, title, key (of the hypothesis), depth: [{chrom, start,\n'
            '   * end, value}] (one dot each), copiesAt(chrom, place) -> {n, one_parent, expected},\n'
            '   * levelOf(copies) -> log2, segments: [{chrom, start, end, depth, share, copies}],\n'
            '   * sites (the grid of the builder), changes: [{name, chrom, start, end, copies,\n'
            '   * genes}], arcs: [{key, name, short, a: {chrom, arm, share}, b}], chosen (a\n'
            '   * chromosome), low (a lower drawing), print} */\n',
        ),
        (
            '    var W = v.width || 1340, left = 52, right = W - 6, rules = v.rules, gap = 4;\n'
            '    var total = v.chroms.reduce(function (s, c) { return s + c.length; }, 0);\n'
            '    var perBase = (right - left - gap * (v.chroms.length - 1)) / total, at = Object.create(null), x = left;\n'
            '    v.chroms.forEach(function (c) { at[c.name] = { x: x, c: c }; x += c.length * perBase + gap; });\n',
            '    var W = v.width || 1340, left = 58, right = W - 30, rules = v.rules, k = v.low ? 0.74 : 0.9;\n'
            '    var total = v.chroms.reduce(function (s, c) { return s + c.length; }, 0), perBase = (right - left) / total, at = Object.create(null), x = left;\n'
            '    v.chroms.forEach(function (c) { at[c.name] = { x: x, c: c }; x += c.length * perBase; });\n',
        ),
        (
            '    var out = "", y = 4, arcTop = 44, lanes = [], named_ = arcs.length && (v.print || arcs.length <= rules.arc_names);\n',
            '    var out = "", y = 4, arcTop = 40, lanes = [], named_ = arcs.length && (v.print || arcs.length <= rules.arc_names);\n',
        ),
        (
            '        var lift = Math.min(arcTop * 1.25, 14 + Math.abs(xb - xa) / 9);\n',
            '        var lift = Math.min(arcTop * 1.25, 14 + Math.abs(xb - xa) / 9), d = "M" + n1(xa) + " " + n1(base) + "Q" + n1((xa + xb) / 2) + " " + n1(base - lift * 1.6) + " " + n1(xb) + " " + n1(base);\n',
        ),
        (
            '          path("M" + n1(xa) + " " + n1(base) + "Q" + n1((xa + xb) / 2) + " " + n1(base - lift * 1.6) + " " + n1(xb) + " " + n1(base),\n'
            '            { fill: "none", stroke: rules.colour.event, "stroke-width": 1.8, "data-arc": a.key }) +\n'
            '          path("M" + n1(xa) + " " + n1(base) + "Q" + n1((xa + xb) / 2) + " " + n1(base - lift * 1.6) + " " + n1(xb) + " " + n1(base),\n'
            '            { fill: "none", stroke: "transparent", "stroke-width": 9 }));\n',
            '          path(d, { fill: "none", stroke: rules.colour.event, "stroke-width": 1.8, "data-arc": a.key }) + path(d, { fill: "none", stroke: "transparent", "stroke-width": 9 }));\n',
        ),
        (
            '    /* the names of the changes, on as many lines as keep them apart */\n'
            '    var ends = [], list = (v.changes || []).filter(function (c) { return at[c.chrom]; });\n'
            '    list.forEach(function (c) {\n'
            '      var middle = X(c.chrom, (c.start + c.end) / 2), half = wide(c.name, 11.5) / 2 + 5;\n'
            '      middle = Math.min(right - half, Math.max(left + half, middle));\n'
            '      var row = 0;\n'
            '      while (ends[row] !== undefined && ends[row] > middle - half) { row++; }\n'
            '      ends[row] = middle + half;\n'
            '      c.row = row; c.middle = middle;\n'
            '    });\n'
            '    var nameTop = y;\n'
            '    y += ends.length * 14 + (ends.length ? 4 : 0);\n'
            '    list.forEach(function (c) {\n'
            '      out += tag("g", { "data-go": "change:" + c.name, "class": "dr-go" }, text(c.middle, nameTop + 11 + c.row * 14, c.name,\n'
            '        { size: 11.5, anchor: "middle", weight: 600, fill: colourOf(rules, c.kind), part: "change" }));\n'
            '    });\n'
            '    var depthTop = y + 2, depthEnd = depthTop + 92, shareTop = depthEnd + 12, shareEnd = shareTop + 68;\n'
            '    var low = rules.depth_low, high = rules.depth_high;\n',
            '    var top = y + 2, step = 54 * k, zero = top + 20 + (rules.depth_high) * step, floor = zero - rules.depth_low * step, shareTop = floor + 14, shareEnd = shareTop + 104 * k;\n'
            '    function depthY(value) { return zero - Math.max(rules.depth_low, Math.min(rules.depth_high, value)) * step; }\n'
            '    function shareY(value) { return shareEnd - 4 - value * (shareEnd - shareTop - 8); }\n'
            '    var bottom = shareEnd + 2;\n',
        ),
        (
            '      if (v.chosen === c.name) { out += rect(a - 1, depthTop - 1, w + 2, shareEnd - depthTop + 20, "#EAF1F8"); }\n'
            '      else if (i % 2) { out += rect(a, depthTop, w, shareEnd - depthTop, "#F7F8FA"); }\n',
            '      if (v.chosen === c.name) { out += rect(a, top, w, bottom - top, "#E3EDF8"); } else if (i % 2) { out += rect(a, top, w, bottom - top, "#F6F8FA"); }\n'
            '      if (i) { out += line(a, top, a, bottom, "#D5DADF", 1); }\n',
        ),
        (
            '    out += scale(left, right, depthTop, depthEnd, low, high, [-2, -1, 0, 1].filter(function (m) { return m >= low && m <= high; }), 0);\n'
            '    out += scale(left, right, shareTop, shareEnd, 0, 1, [0, 0.5, 1], 0.5);\n'
            '    var on = [], off = [];\n',
            '    out += rect(left, top, right - left, bottom - top, "none", { stroke: "#64748B", "stroke-width": 1 }) + line(left, floor + 7, right, floor + 7, "#64748B", 1);\n'
            '    out += copyLevels(v, left, right, depthY) + line(left, shareY(0.5), right, shareY(0.5), SOFT, 1, { "stroke-dasharray": "5 4", opacity: 0.6 });\n'
            '    var depth = dotTrack(rules), share = dotTrack(rules), most = {};\n',
        ),
        (
            '      (b.panel ? on : off).push([X(b.chrom, b.start), yOf(b.value, low, high, depthTop, depthEnd), (b.end - b.start) * perBase]);\n',
            '      var m = (b.start + b.end) / 2, c = v.copiesAt(b.chrom, m), n = copyKey(c);\n'
            '      depth.add(c, X(b.chrom, m), depthY(b.value));\n'
            '      var held = most[b.chrom] = most[b.chrom] || {}; (held[n] = held[n] || { n: 0, c: c }).n++;\n',
        ),
        (
            '    out += marks(off, 1.4, rules.colour.measured_off, { "data-marks": "depth-off" }) + marks(on, 1.4, rules.colour.measured_on, { "data-marks": "depth-on" });\n'
            '    var points = [], grid = v.sites;\n'
            '    if (grid) {\n',
            '    if (v.sites) {\n',
        ),
        (
            '        var list = grid.columns[c.name] || [];\n',
            '        var list = v.sites.columns[c.name] || [];\n',
        ),
        (
            '          points.push([X(c.name, (list[i] + 0.5) * grid.step), yOf(list[i + 1] / grid.levels, 0, 1, shareTop, shareEnd)]);\n',
            '          var place = (list[i] + 0.5) * v.sites.step;\n'
            '          share.add(v.copiesAt(c.name, place), X(c.name, place), shareY(list[i + 1] / v.sites.levels), true);\n',
        ),
        (
            '    out += marks(points, 1, rules.colour.site, { "data-marks": "sites", opacity: 0.55 });\n'
            '    out += levels(v, X, at, rules, { low: low, high: high, top: depthTop, bottom: depthEnd }, { top: shareTop, bottom: shareEnd });\n',
            '    out += depth.svg(2.6 * (v.low ? 0.9 : 1), "depth") + share.svg(1.9, "sites") + segmentLines((v.segments || []).filter(function (s) { return at[s.chrom]; }), X, depthY, shareY);\n',
        ),
        (
            '      var a = at[c.name].x, w = c.length * perBase, narrow = w < 17;\n'
            '      out += text(a + w / 2, shareEnd + 14, bare(c.name), { size: narrow ? 9.5 : 12, anchor: "middle", weight: v.chosen === c.name ? 700 : null });\n'
            '      out += tag("rect", { x: n1(a), y: n1(depthTop), width: n1(w), height: n1(shareEnd - depthTop + 18), fill: "transparent",\n'
            '        "data-go": "chrom:" + c.name, "class": "dr-go" }, title(filled(rules.label.chromosome, { name: bare(c.name) })));\n',
            '      var a = at[c.name].x, w = c.length * perBase, held = most[c.name], best = held ? Object.keys(held).sort(function (p, q) { return held[q].n - held[p].n; })[0] : null;\n'
            '      if (best) {\n'
            '        var one = held[best].c, other = one && one.expected !== null && one.n !== one.expected;\n'
            '        out += text(a + w / 2, top + 14, best === "not settled" ? "?" : best, { size: w < 17 ? 10 : 12, anchor: "middle", weight: other ? 700 : null, fill: other ? copyColour(rules, one, "ink") : "#7C8894", part: "most" });\n'
            '      }\n'
            '      out += text(a + w / 2, bottom + 15, bare(c.name), { size: w < 17 ? 10 : 12.5, anchor: "middle", weight: v.chosen === c.name ? 700 : null, fill: "#33414E" });\n'
            '      out += tag("rect", { x: n1(a), y: n1(top), width: n1(w), height: n1(bottom - top + 18), fill: "transparent", "data-go": "chrom:" + c.name, "class": "dr-go" }, title(filled(rules.label.chromosome, { name: bare(c.name) })));\n',
        ),
        (
            '    out += named(left + 4, depthTop + 11, rules.label.depth) + named(left + 4, shareTop + 14, rules.label.share);\n'
            '    return { svg: whole(W, shareEnd + 20, v.title || "", out, { "data-drawing": "genome", "data-chosen": v.key }), at: at, perBase: perBase,\n'
            '             left: left, right: right, tracks: { depth: [depthTop, depthEnd], share: [shareTop, shareEnd] } };\n',
            '    out += changeNames(v, X, { left: left, right: right, top: top + 22, floor: floor, depthY: depthY, half: shareY(0.5), shareTop: shareTop });\n'
            '    [1, 0, -1].forEach(function (m) { out += text(left - 6, depthY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });\n'
            '    out += text(2, top + 14, rules.label.depth_short, { size: 11.5, fill: SOFT, part: "track" }) + text(2, top + 27, rules.label.log2, { size: 11.5, fill: SOFT }) + text(2, shareY(0.75) + 4, rules.label.share_short, { size: 11.5, fill: SOFT, part: "track" });\n'
            '    [0, 0.5, 1].forEach(function (m) { out += text(left - 6, shareY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });\n'
            '    out += copyKeyLine(rules, left, bottom + 32, 11.5);\n'
            '    return { svg: whole(W, bottom + 42, v.title || "", out, { "data-drawing": "genome", "data-chosen": v.key }), at: at, perBase: perBase, left: left, right: right };\n',
        ),
        (
            '  /* The lines over the measured values: the level of each segment under the\n'
            '   * hypothesis, broad and in the colour of its state, and on it the median of\n'
            '   * what was measured in each arm, thin and dark. */\n'
            '  function levels(v, X, at, rules, depth, share) {\n'
            '    var out = "", under = "", over = "";\n'
            '    (v.segments || []).forEach(function (s) {\n'
            '      if (!at[s.chrom]) { return; }\n'
            '      var x0 = X(s.chrom, s.start), x1 = Math.max(x0 + 1.5, X(s.chrom, s.end)), colour = colourOf(rules, s.state), o = { opacity: s.state === "unchanged" ? 0.28 : 0.85, "data-level": s.state };\n'
            '      if (s.depth !== null && !isNaN(s.depth)) { under += line(x0, yOf(s.depth, depth.low, depth.high, depth.top, depth.bottom), x1, yOf(s.depth, depth.low, depth.high, depth.top, depth.bottom), colour, 4.5, o); }\n'
            '      if (s.share !== null && !isNaN(s.share)) {\n'
            '        [s.share, 1 - s.share].forEach(function (y, i) { if (i && y === s.share) { return; } under += line(x0, yOf(y, 0, 1, share.top, share.bottom), x1, yOf(y, 0, 1, share.top, share.bottom), colour, 4.5, o); });\n'
            '      }\n'
            '    });\n'
            '    (v.arms || []).forEach(function (a) {\n'
            '      if (!at[a.chrom]) { return; }\n'
            '      var x0 = X(a.chrom, a.start), x1 = X(a.chrom, a.end), o = { "data-median": a.chrom + a.arm };\n'
            '      if (a.depth !== null && !isNaN(a.depth)) { over += line(x0, yOf(a.depth, depth.low, depth.high, depth.top, depth.bottom), x1, yOf(a.depth, depth.low, depth.high, depth.top, depth.bottom), rules.colour.median, 1.6, o); }\n'
            '      if (a.share !== null && !isNaN(a.share)) {\n'
            '        [a.share, 1 - a.share].forEach(function (y, i) { if (i && y === a.share) { return; } over += line(x0, yOf(y, 0, 1, share.top, share.bottom), x1, yOf(y, 0, 1, share.top, share.bottom), rules.colour.median, 1.6, o); });\n'
            '      }\n'
            '    });\n'
            '    out = tag("g", { "data-lines": "predicted" }, under) + tag("g", { "data-lines": "measured" }, over);\n'
            '    return out;\n',
            '  /* The names of the changes, each beside its level in the colour of its copies:\n'
            '   * under a loss, over a gain, over the middle of the allele track where both copies\n'
            '   * are of one parent. A name takes the nearest place that is free. */\n'
            '  function changeNames(v, X, f) {\n'
            '    var held = [], out = "", size = 11.5;\n'
            '    (v.changes || []).forEach(function (c) {\n'
            '      var genes = v.print ? [] : (c.genes || []), words = c.name + (genes.length ? " " + genes.join(", ") : ""), half = wide(words, size) / 2 + 3, middle = X(c.chrom, (c.start + c.end) / 2);\n'
            '      var xs = [middle, middle - half * 0.7, middle + half * 0.7, middle - half * 1.3, middle + half * 1.3].map(function (m) { return Math.min(f.right - half, Math.max(f.left + half, m)); });\n'
            '      var from, way, places = [], one = c.copies && c.copies.one_parent;\n'
            '      if (one) { from = f.half - 9; way = -13; } else { from = f.depthY(c.level === null || c.level === undefined ? 0 : c.level) + (c.kind === "loss" ? 19 : -11); way = c.kind === "loss" ? 14 : -14; }\n'
            '      for (var i = 0; i < 9; i++) { places.push(from + way * i); }\n'
            '      for (i = 1; i < 12; i++) { places.push(from - way * i); }\n'
            '      var low = one ? f.shareTop + 10 : f.top + 6, high = one ? f.half + 40 : f.floor - 2, best = null;\n'
            '      places.filter(function (y) { return y >= low && y <= high; }).some(function (y) {\n'
            '        return xs.some(function (m) {\n'
            '          var hit = held.filter(function (o) { return Math.abs(o[0] - m) < o[2] + half && Math.abs(o[1] - y) < 13; }).length;\n'
            '          if (best === null || hit < best[2]) { best = [m, y, hit]; }\n'
            '          return hit === 0;\n'
            '        });\n'
            '      });\n'
            '      best = best || [xs[0], low, 0];\n'
            '      held.push([best[0], best[1], half]);\n'
            '      out += tag("g", { "data-go": "change:" + c.name, "class": "dr-go" }, halo(best[0], best[1], esc(c.name) + (genes.length ? tag("tspan", { "font-style": "italic", "font-weight": 600 }, esc(" " + genes.join(", "))) : ""),\n'
            '        { size: size, fill: one ? v.rules.ink["one parent"] : copyColour(v.rules, c.copies, "ink"), part: "change" }));\n'
            '    });\n'
            '    return out;\n',
        ),
        (
            '  /* v: {chrom, rules, width, title, key, depth, arms, segments, sites: [{pos,\n'
            '   * share}], twoRead: [{start, end, value, low, high}], regions: [{name, start,\n'
            '   * end, state, call}], ends: [{key, name, place}], bandNames} */\n',
            '  /* v: {chrom, rules, width, title, key, depth: [{start, end, value}] of the size of\n'
            '   * bin that is chosen, small (whether they are the small ones), copiesAt, levelOf,\n'
            '   * segments, sites: [{pos, share}], twoRead: [{start, end, value, low, high}],\n'
            '   * regions: [{name, start, end, drivers: [{gene, state, copies}], inner: [{text,\n'
            '   * copies}], call}], ends: [{key, name, place}], empty: [arm], region (the one that\n'
            '   * is open)} */\n',
        ),
        (
            '    var W = v.width || 1340, left = 64, right = W - 10, c = v.chrom, rules = v.rules, per = (right - left) / c.length;\n'
            '    var at = {}; at[c.name] = { x: left, c: c };\n',
            '    var W = v.width || 1340, left = 58, right = W - 30, c = v.chrom, rules = v.rules, per = (right - left) / c.length;\n',
        ),
        (
            '    var low = rules.depth_low, high = rules.depth_high, out = "";\n'
            '    var d = [18, 148], s = [172, 280], t = [304, 374], middle = [left + c.centromere[0] * per, left + c.centromere[1] * per];\n'
            '    out += rect(middle[0], d[0], middle[1] - middle[0], t[1] - d[0], "#F3F0ED", { title: rules.label.centromere });\n'
            '    out += scale(left, right, d[0], d[1], low, high, [-2, -1, 0, 1].filter(function (m) { return m >= low && m <= high; }), 0);\n'
            '    out += scale(left, right, s[0], s[1], 0, 1, [0, 0.5, 1], 0.5);\n',
            '    var out = "", step = 50, d0 = 14, zero = d0 + 12 + rules.depth_high * step, d1 = zero - rules.depth_low * step + 4, s0 = d1 + 8, s1 = s0 + 112, t0 = s1 + 10, t1 = t0 + 66;\n'
            '    function depthY(value) { return zero - Math.max(rules.depth_low, Math.min(rules.depth_high, value)) * step; }\n'
            '    function shareY(value) { return s1 - 5 - value * (s1 - s0 - 10); }\n',
        ),
        (
            '    out += scale(left, right, t[0], t[1], 0, top, [0, top], 0);\n'
            '    out += text(left, d[0] - 6, rules.label.depth + ", " + rules.label.bins_1mb, { size: 12, fill: SOFT, part: "track" });\n'
            '    out += text(left, s[0] - 7, rules.label.share, { size: 12, fill: SOFT, part: "track" });\n'
            '    out += text(left, t[0] - 7, rules.label.two_read, { size: 12, fill: SOFT, part: "track" });\n'
            '    var on = [], off = [];\n'
            '    (v.depth || []).forEach(function (b) {\n'
            '      if (b.value === null) { return; }\n'
            '      (b.panel ? on : off).push([X(0, b.start), yOf(b.value, low, high, d[0], d[1]), Math.max(2, (b.end - b.start) * per - 0.5)]);\n',
            '    function twoY(value) { return t1 - 4 - Math.min(top, value) / top * (t1 - t0 - 8); }\n'
            '    var middle = [left + c.centromere[0] * per, left + c.centromere[1] * per];\n'
            '    out += rect(middle[0], d0, middle[1] - middle[0], t1 - d0, "#F1EDE9", { title: rules.label.centromere });\n'
            '    [[d0, d1], [s0, s1], [t0, t1]].forEach(function (b) { out += rect(left, b[0], right - left, b[1] - b[0], "none", { stroke: "#64748B" }); });\n'
            '    out += copyLevels(v, left, right, depthY) + line(left, shareY(0.5), right, shareY(0.5), SOFT, 1, { "stroke-dasharray": "5 4", opacity: 0.6 });\n'
            '    var depth = dotTrack(rules), share = dotTrack(rules), two = dotTrack(rules);\n'
            '    (v.depth || []).forEach(function (b) { if (b.value !== null) { var m = (b.start + b.end) / 2; depth.add(v.copiesAt(c.name, m), X(0, m), depthY(b.value)); } });\n'
            '    (v.sites || []).forEach(function (p) { share.add(v.copiesAt(c.name, p.pos), X(0, p.pos), shareY(p.share), true); });\n'
            '    var bars = "";\n'
            '    (v.twoRead || []).forEach(function (b) {\n'
            '      var m = (b.start + b.end) / 2, a = v.copiesAt(c.name, b.start + 1), z = v.copiesAt(c.name, b.end - 1), one = copyKey(a, true) === copyKey(z, true) ? a : null;   /* a block over two levels is not settled */\n'
            '      if (b.low !== null && b.high !== null) { bars += line(X(0, m), twoY(b.low), X(0, m), twoY(b.high), HAIR, 1); }\n'
            '      bars += line(X(0, b.start), twoY(b.value), X(0, b.end), twoY(b.value), HAIR, 1);\n'
            '      two.add(one, X(0, m), twoY(b.value), true);\n',
        ),
        (
            '    out += marks(off, 2.4, rules.colour.measured_off, { "data-marks": "depth-off" }) + marks(on, 2.4, rules.colour.measured_on, { "data-marks": "depth-on" });\n'
            '    out += marks((v.sites || []).map(function (p) { return [X(0, p.pos), yOf(p.share, 0, 1, s[0], s[1])]; }), 1.8, rules.colour.site, { "data-marks": "sites", opacity: 0.6 });\n'
            '    (v.twoRead || []).forEach(function (b) {\n'
            '      var x = X(0, (b.start + b.end) / 2);\n'
            '      if (b.low !== null && b.high !== null) { out += line(x, yOf(b.low, 0, top, t[0], t[1]), x, yOf(b.high, 0, top, t[0], t[1]), HAIR, 1); }\n'
            '      out += line(X(0, b.start), yOf(b.value, 0, top, t[0], t[1]), X(0, b.end), yOf(b.value, 0, top, t[0], t[1]), rules.colour.measured_on, 2, { "data-marks": "two-read" });\n'
            '    });\n'
            '    out += levels(v, X, at, rules, { low: low, high: high, top: d[0], bottom: d[1] }, { top: s[0], bottom: s[1] });\n',
            '    out += depth.svg(v.small ? 3 : 4.6, "depth") + share.svg(2.6, "sites") + bars + two.svg(4.8, "two-read");\n'
            '    out += segmentLines((v.segments || []).filter(function (s) { return s.chrom === c.name; }), X, depthY, shareY);\n',
        ),
        (
            '      out += rect(a, d[0], b - a, t[1] - d[0], "#FFFFFF", { opacity: 0.7 });\n'
            '      out += text((a + b) / 2, (d[0] + d[1]) / 2 + 4, b - a > 100 ? arm + " " + rules.label.arm_not_assessed : arm, { anchor: "middle", fill: SOFT, part: "not-assessed" });\n'
            '    });\n'
            '    /* the ends of rearrangements in view: marked on the axis; the junction lies\n',
            '      if (b - a > 4) { out += rect(a, d0, b - a, t1 - d0, "#FFFFFF", { opacity: 0.7 }) + text((a + b) / 2, (d0 + d1) / 2 + 4, b - a > 100 ? arm + " " + rules.label.arm_not_assessed : arm, { anchor: "middle", fill: SOFT, part: "not-assessed" }); }\n'
            '    });\n'
            '    [1, 0, -1].forEach(function (m) { out += text(left - 6, depthY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });\n'
            '    [0, 0.5, 1].forEach(function (m) { out += text(left - 6, shareY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });\n'
            '    [0, top].forEach(function (m) { out += text(left - 6, twoY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });\n'
            '    [[rules.label.depth_short, d0 + 14], [rules.label.log2, d0 + 27], [rules.label.share_short, shareY(0.75) + 4], [rules.label.two_read_short, t0 + 28], [rules.label.two_read_rate, t0 + 41]].forEach(function (w) { out += text(2, w[1], w[0], { size: 11, fill: SOFT, part: "track" }); });\n'
            '    /* the ends of rearrangements in view: marked on the axis; the junction lies\n',
        ),
        (
            '    var y = t[1] + 24, bar = 20;\n',
            '    var y = t1 + 20, bar = 20;\n',
        ),
        (
            '        line(x, d[0], x, y, rules.colour.side_b, 1, { "stroke-dasharray": "3 3" }) +\n'
            '        path("M" + n1(x - 6) + " " + n1(y - 13) + "h12l-6 11z", { fill: rules.colour.side_b }));\n',
            '        line(x, d0, x, y, rules.colour.event, 1, { "stroke-dasharray": "3 3" }) + path("M" + n1(x - 6) + " " + n1(y - 13) + "h12l-6 11z", { fill: rules.colour.event }));\n',
        ),
        (
            '    /* a mark for every region of the panel */\n'
            '    var geneY = nameY + 8;\n',
            '    /* A mark for every region of the panel: a triangle and the name for a driver, a\n'
            '     * coloured dot under the mark for any other change inside the region. */\n'
            '    var geneY = nameY + 8, lanes = [], deep = 0;\n'
            '    out += text(2, geneY + 9, rules.label.genes, { size: 11, fill: SOFT });\n',
        ),
        (
            '      var x0 = left + g.start * per, w = Math.max(3, (g.end - g.start) * per), colour = colourOf(rules, g.state);\n'
            '      out += rect(x0, geneY, w, 12, g.state === "unchanged" ? LINE : colour, { "data-go": "gene:" + g.name, "class": "dr-go", "data-region": g.name, title: g.name.split(",").join(", ") + (g.call ? ": " + g.call : "") });\n'
            '      out += line(x0 + w / 2, d[0], x0 + w / 2, geneY, g.state === "unchanged" ? "transparent" : colour, 1, { opacity: 0.25 });\n'
            '      /* a change inside the region, whatever the region reads as a whole */\n'
            '      if ((g.inner || []).length) {\n'
            '        out += tag("path", { d: "M" + n1(x0 + w / 2 - 4) + " " + n1(geneY + 21) + "h8l-4 -7z", fill: colourOf(rules, g.inner[0].state), "data-inner": g.name, "data-go": "gene:" + g.name, "class": "dr-go" },\n'
            '          title(g.inner.map(function (c) { return c.text; }).join("; ")));\n'
            '      }\n'
            '    });\n'
            '    var foot = geneY + 36, step = niceStep(c.length / 1e6, 10);\n'
            '    for (var m = 0; m * 1e6 <= c.length; m += step) { out += text(left + m * 1e6 * per, foot, m + (m ? "" : " Mb"), { size: 10.5, fill: SOFT, anchor: m ? "middle" : "start" }); }\n'
            '    return { svg: whole(W, foot + 8, v.title || "", out, { "data-drawing": "chromosome", "data-chrom": c.name, "data-chosen": v.key }), left: left, right: right, perBase: per,\n'
            '             tracks: { depth: d, share: s, twoRead: t } };\n',
            '      var x0 = left + g.start * per, w = Math.max(2.4, (g.end - g.start) * per), m = x0 + w / 2, said = g.name.split(",").join(", ") + (g.call ? ": " + g.call : ""), inner = (g.inner || []).map(function (i) { return i.text; });\n'
            '      if (v.region === g.name) { out += line(m, d0, m, geneY, "#1B5A9E", 1, { "stroke-dasharray": "2 3" }); }\n'
            '      var marks_ = "", names = g.drivers || [];\n'
            '      if (names.length) {\n'
            '        var f = names[0], colour = copyColour(rules, f.copies, "ink"), words = names.map(function (n) { return n.gene; }).join(", "), half = wide(words, 11.5) / 2 + 4, lane = 0;\n'
            '        marks_ = path(f.state === "loss" ? "M" + n1(m - 5) + " " + n1(geneY) + "h10l-5 9z" : "M" + n1(m - 5) + " " + n1(geneY + 9) + "h10l-5 -9z", { fill: colour });\n'
            '        var mid = Math.min(right - half + 4, Math.max(left + half - 4, m));\n'
            '        while (lanes[lane] !== undefined && lanes[lane] > mid - half) { lane++; }\n'
            '        lanes[lane] = mid + half; deep = Math.max(deep, lane + 1);\n'
            '        marks_ += text(mid, geneY + 22 + lane * 13, words, { size: 11.5, italic: true, weight: 700, anchor: "middle", fill: colour, part: "driver" });\n'
            '      } else {\n'
            '        marks_ = rect(x0, geneY, w, 9, LINE);\n'
            '        if (inner.length) { marks_ += tag("circle", { cx: n1(m), cy: n1(geneY + 15), r: 3, fill: copyKey(g.inner[0].copies) === "not settled" ? "#FFFFFF" : copyColour(rules, g.inner[0].copies), stroke: copyColour(rules, g.inner[0].copies), "stroke-width": 1.3 }); deep = Math.max(deep, 1); }\n'
            '      }\n'
            '      out += tag("g", { "data-go": "gene:" + g.name, "class": "dr-go", "data-region": g.name, "data-driver": names.length ? names[0].state : null, "data-inner": inner.length ? g.name : null }, title([said].concat(inner).join("; ")) + marks_ + rect(x0 - 3, geneY - 2, w + 6, 24, "transparent"));\n'
            '    });\n'
            '    var foot = geneY + 24 + deep * 13, stepMb = niceStep(c.length / 1e6, 10);\n'
            '    for (var m = 0; m * 1e6 <= c.length; m += stepMb) { out += text(left + m * 1e6 * per, foot, m + (m ? "" : " Mb"), { size: 10.5, fill: SOFT, anchor: m ? "middle" : "start" }); }\n'
            '    out += copyKeyLine(rules, left, foot + 18, 11);\n'
            '    return { svg: whole(W, foot + 28, v.title || "", out, { "data-drawing": "chromosome", "data-chrom": c.name, "data-chosen": v.key, "data-bins": v.small ? "small" : "large" }), left: left, right: right, perBase: per };\n',
        ),
        (
            '    var points = [], sites = [], lines = "";\n',
            '    var bins = dotTrack(rules), sites = dotTrack(rules), lines = "";\n',
        ),
        (
            '        points.push([x0 + w * (k + 1) / (e.bins.length + 1) - 1.6, yOf(b.own, low, high, d[0], d[1])]);\n',
            '        bins.add(e.copies, x0 + w * (k + 1) / (e.bins.length + 1), yOf(b.own, low, high, d[0], d[1]));\n',
        ),
        (
            '      e.sites.forEach(function (p, k) { sites.push([x0 + w * (k + 1) / (e.sites.length + 1) - 1.4, yOf(p.share, 0, 1, s[0], s[1])]); });\n',
            '      e.sites.forEach(function (p, k) { sites.add(e.copies, x0 + w * (k + 1) / (e.sites.length + 1), yOf(p.share, 0, 1, s[0], s[1]), true); });\n',
        ),
        (
            '        lines += line(x0 + w * 0.1, y, x0 + w * 0.9, y, colourOf(rules, e.state || "unchanged"), 2.6, { "data-exon-median": e.n });\n',
            '        lines += line(x0 + w * 0.1, y, x0 + w * 0.9, y, copyKey(e.copies) === "2" ? INK : copyColour(rules, e.copies, "ink"), 2.2, { "data-exon-median": e.n, "data-copies": copyKey(e.copies) });\n',
        ),
        (
            '    out += lines + marks(points.map(function (p) { return [p[0] - 1, p[1]]; }), 5.6, "#FFFFFF", {}) + marks(points, 3.6, rules.colour.event, { "data-marks": "bins" }) + marks(sites, 2.8, rules.colour.site, { "data-marks": "sites" });\n',
            '    out += lines + bins.svg(w < 14 ? 3 : 4.4, "bins") + sites.svg(3.4, "sites");\n',
        ),
        (
            '      var x0 = left + (b.from - 1) * w + Math.min(3, w * 0.15), x1 = left + b.to * w - Math.min(3, w * 0.15), y = 14 + b.row * 26 + 12, colour = colourOf(rules, b.state);\n',
            '      var x0 = left + (b.from - 1) * w + Math.min(3, w * 0.15), x1 = left + b.to * w - Math.min(3, w * 0.15), y = 14 + b.row * 26 + 12, colour = copyColour(rules, b.copies, "ink");\n',
        ),
        (
            '      out += rect(X(b.start), d[0], Math.max(2, X(b.end) - X(b.start)), d[1] - d[0] + 30, colourOf(rules, b.state), { opacity: 0.12, title: b.title || b.label, "data-bracket": b.label });\n',
            '      out += rect(X(b.start), d[0], Math.max(2, X(b.end) - X(b.start)), d[1] - d[0] + 30, copyColour(rules, b.copies), { opacity: 0.1, title: b.title || b.label, "data-bracket": b.label });\n',
        ),
        (
            '      out += marks(bins.map(function (b) { return [X(b.start), yOf(b.own, low, high, d[0], d[1]), Math.max(1, X(b.end) - X(b.start))]; }), 2, rules.colour.measured_on, { "data-marks": "bins" });\n',
            '      var scaled = dotTrack(rules);\n'
            '      bins.forEach(function (b) { scaled.add(b.copies, X((b.start + b.end) / 2), yOf(b.own, low, high, d[0], d[1])); });\n'
            '      out += scaled.svg(bins.length > 400 ? 2.4 : 3.4, "bins");\n',
        ),
        (
            '    var w = Math.min(46, (width - 30) / (n + twice)), every = Math.max(1, Math.ceil(20 / w)), at = x, out = "", colour = kind === "deletion" ? rules.colour.loss : rules.colour.gain;\n',
            '    var w = Math.min(46, (width - 30) / (n + twice)), every = Math.max(1, Math.ceil(20 / w)), at = x, out = "", colour = kind === "deletion" ? rules.ink["1"] : rules.ink["3"];\n',
        ),
        (
            '      var look = m.kind === "deletion" ? rules.colour.loss : m.kind === "duplication" ? rules.colour.gain : rules.colour.side_b;\n',
            '      var look = m.kind === "deletion" ? rules.ink["1"] : m.kind === "duplication" ? rules.ink["3"] : rules.colour.side_b;\n',
        ),
        (
            '      if (s.state === "unchanged" || !at[s.chrom]) { return; }\n',
            '      if (s.state === "unchanged" || !at[s.chrom]) { return; }   /* what is as expected has no colour on the ring */\n',
        ),
        (
            '      out += tag("path", { d: ring(R - 21, R - 12, q0 + s.start * per, q0 + s.end * per), fill: colourOf(rules, s.state), "data-ring": s.state }, title(bare(s.chrom) + ":" + thousands(s.start) + " to " + thousands(s.end) + ", " + s.state));\n',
            '      out += tag("path", { d: ring(R - 21, R - 12, q0 + s.start * per, q0 + s.end * per), fill: copyColour(rules, s.copies, "copies", true), "data-ring": copyKey(s.copies, true) }, title(bare(s.chrom) + ":" + thousands(s.start) + " to " + thousands(s.end) + ", " + copyKey(s.copies, true)));\n',
        ),
        (
            '  var api = { genome: genome, chromosome: chromosome, geneExons: geneExons, stretch: stretch, event: event, circle: circle, shareOf: shareOf, atShare: atShare,\n',
            '  var api = { copyKey: copyKey, copyColour: copyColour, genome: genome, chromosome: chromosome, geneExons: geneExons, stretch: stretch, event: event, circle: circle, shareOf: shareOf, atShare: atShare,\n',
        ),
    ],
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '        INNER = "gene_segments", CHANGES = "cn_changes", EVENTS = "rearrangement_events", REPEATS = "duplication_rows";\n',
            '        INNER = "gene_segments", CHANGES = "cn_changes", EVENTS = "rearrangement_events", REPEATS = "duplication_rows", DRIVERS = "cn_drivers";\n',
        ),
        (
            '    var CHANGE_COLUMNS = ["region", "chrom", "change", "state", "copies", "junction", "hypothesis", "place"];\n'
            '    var ARM_COLUMNS = ["source_label", "chrom", "start", "end", "arms", "log2_median", "log2_predicted", "on_target_minor_share", "on_target_predicted", "state_against_expected"];\n',
            '    var CHANGE_COLUMNS = ["region", "chrom", "change", "state", "copies", "copies_expected", "junction", "hypothesis", "place", "gene", "reading", "exons", "start", "end"];\n'
            '    var DRIVER_COLUMNS = ["hypothesis", "gene", "reading", "state", "copies", "copies_expected", "minor_copies", "change", "band", "chrom", "region", "place"];\n'
            '    var SEGMENT_COLUMNS = ["source_label", "chrom", "start", "end", "arms", "log2_predicted", "on_target_predicted", "state_against_expected", "total_copies", "minor_copies", "copies_expected"];\n'
            '    var ARM_COLUMNS = ["source_label", "chrom", "start", "end", "arms", "log2_median", "log2_predicted", "on_target_minor_share", "on_target_predicted", "state_against_expected", "total_copies", "minor_copies", "copies_expected"];\n',
        ),
        (
            '    }\n'
            '    function segmentRows(only) {\n',
            '    }\n'
            '    /* What the hypothesis says of a segment: the copies, what is expected there, and\n'
            '     * whether both copies are of one parent. */\n'
            '    function copiesOfRow(id, r) {\n'
            '      var n = num(column(id, "total_copies").cell(r)), minor = num(column(id, "minor_copies").cell(r));\n'
            '      return { n: n, minor: minor, expected: num(column(id, "copies_expected").cell(r)), state: column(id, "state_against_expected").cell(r), one_parent: n === 2 && minor === 0 };\n'
            '    }\n'
            '    function segmentRows(only) {\n',
        ),
        (
            '        return { row: r, chrom: column(SEGMENTS, "chrom").cell(r), start: num(column(SEGMENTS, "start").cell(r)), end: num(column(SEGMENTS, "end").cell(r)),\n'
            '                 depth: num(column(SEGMENTS, "log2_predicted").cell(r)), share: num(column(SEGMENTS, "on_target_predicted").cell(r)),\n'
            '                 state: column(SEGMENTS, "state_against_expected").cell(r) };\n'
            '      });\n'
            '    }\n',
            '        var chrom = column(SEGMENTS, "chrom").cell(r), depth = num(column(SEGMENTS, "log2_predicted").cell(r));\n'
            '        return { row: r, chrom: chrom, start: num(column(SEGMENTS, "start").cell(r)), end: num(column(SEGMENTS, "end").cell(r)),\n'
            '                 depth: depth === null ? null : depth + shiftOf(chrom), share: num(column(SEGMENTS, "on_target_predicted").cell(r)),\n'
            '                 state: column(SEGMENTS, "state_against_expected").cell(r), copies: copiesOfRow(SEGMENTS, r) };\n'
            '      });\n'
            '    }\n'
            '    /* The copies at a place of GRCh38 under the chosen hypothesis; null where no\n'
            '     * segment lies. */\n'
            '    var segmentsAt = null, segmentsFor = null;\n'
            '    function copiesAt(chrom, place) {\n'
            '      if (segmentsFor !== key()) {\n'
            '        segmentsFor = key(); segmentsAt = Object.create(null);\n'
            '        segmentRows().forEach(function (s) { (segmentsAt[s.chrom] = segmentsAt[s.chrom] || []).push(s); });\n'
            '      }\n'
            '      var list = segmentsAt[chrom] || [];\n'
            '      for (var i = 0; i < list.length; i++) { if (place >= list[i].start && place < list[i].end) { return list[i].copies; } }\n'
            '      return null;\n'
            '    }\n'
            '    /* The pipeline writes the depth of X against the copies of X of a normal cell. It\n'
            '     * is drawn against two copies, as the autosomes are: moved by one step, so that\n'
            '     * the expected number of copies lies on its own line and its height means the\n'
            '     * same on every chromosome. */\n'
            '    var normalX = null;\n'
            '    function shiftOf(chrom) {\n'
            '      if (chrom !== rules.x_chromosome) { return 0; }\n'
            '      if (normalX === null) { normalX = built(BINS) && P.tables[BINS].rows ? num(column(BINS, "x_normal_copies").cell(0)) || 2 : 2; }\n'
            '      var row = built(HYP) ? P.tables[HYP].rowOf(key()) : -1, p = row < 0 ? null : num(column(HYP, "purity").cell(row));\n'
            '      return Math.log(((p === null ? 1 : p) * normalX + 2 * (1 - (p === null ? 1 : p))) / 2) / Math.LN2;\n'
            '    }\n'
            '    /* The depth at which a number of copies lies under the hypothesis: the share of\n'
            '     * the leukaemia and its ploidy decide it. */\n'
            '    function levelOf(n) {\n'
            '      var row = built(HYP) ? P.tables[HYP].rowOf(key()) : -1;\n'
            '      if (row < 0) { return null; }\n'
            '      var p = num(column(HYP, "purity").cell(row)), ploidy = num(column(HYP, "ploidy").cell(row));\n'
            '      if (p === null || ploidy === null) { return null; }\n'
            '      return Math.log(Math.max(1e-3, (p * n + 2 * (1 - p)) / (p * ploidy + 2 * (1 - p)))) / Math.LN2;\n'
            '    }\n'
            '    /* The copies read inside a gene, a number with decimals: settled where it lies\n'
            '     * near a whole one. */\n'
            '    function copiesInside(text, expected) {\n'
            '      var n = num(text), whole = n === null ? null : Math.round(n);\n'
            '      return { n: n === null || Math.abs(n - whole) > rules.copies_within ? null : whole, minor: null, expected: expected === undefined ? null : expected, one_parent: false };\n'
            '    }\n',
        ),
        (
            '      var c = ["chrom", "start", "end", "log2_ratio", "panel_bp", "used"].map(function (n) { return column(BINS, n); }), out = [];\n',
            '      var c = ["chrom", "start", "end", "log2_ratio", "used"].map(function (n) { return column(BINS, n); }), out = [];\n',
        ),
        (
            '        if (c[5].cell(r) !== "yes" || (only && c[0].cell(r) !== only)) { continue; }\n'
            '        out.push({ chrom: c[0].cell(r), start: num(c[1].cell(r)), end: num(c[2].cell(r)), value: num(c[3].cell(r)), panel: num(c[4].cell(r)) > 0 });\n',
            '        if (c[4].cell(r) !== "yes" || (only && c[0].cell(r) !== only)) { continue; }\n'
            '        var value = num(c[3].cell(r));\n'
            '        out.push({ chrom: c[0].cell(r), start: num(c[1].cell(r)), end: num(c[2].cell(r)), value: value === null ? null : value + shiftOf(c[0].cell(r)) });\n',
        ),
        (
            '    function changesNow() { return (P.drawn.base.changes || {})[key()] || []; }\n',
            '    /* The bins of 100 kb of a chromosome; they serve the drawing alone. */\n'
            '    var smallBins = true;\n'
            '    function fineBins(name) {\n'
            '      var held = (P.drawn["chrom:" + name] || {}).fine, at = 0, size = (P.drawn.base.fine || {}).size;\n'
            '      if (!held) { return []; }\n'
            '      return held.start.map(function (step, i) { at += step; return { start: at, end: at + size, value: held.value[i] / UNITS + shiftOf(name) }; });\n'
            '    }\n'
            '    function changesNow() {\n'
            '      return ((P.drawn.base.changes || {})[key()] || []).map(function (c) {\n'
            '        var one = { n: c.total, minor: c.minor, expected: c.against, one_parent: c.kind === "one parent" && c.total === 2 }, level = levelOf(c.total);\n'
            '        return Object.assign({}, c, { copies: one, level: level });\n'
            '      });\n'
            '    }\n'
            '\n'
            '    /* ------------------------------------------------------------- the drivers */\n'
            '\n'
            '    /* A tumour suppressor with fewer copies than the chosen hypothesis expects, or an\n'
            '     * oncogene with more: the genes of the altered segments (cn_drivers), and the\n'
            '     * changes inside a gene that carry the same reading (cn_changes), those with a\n'
            '     * junction at both edges first. */\n'
            '    function drivers(only) {\n'
            '      var out = [], late = [], r, k = key();\n'
            '      if (built(CHANGES)) {\n'
            '        for (r = 0; r < P.tables[CHANGES].rows; r++) {\n'
            '          var reading = column(CHANGES, "reading").cell(r);\n'
            '          if (P.isWord(reading) || reading === "none") { continue; }\n'
            '          var region = column(CHANGES, "region").cell(r), exons = column(CHANGES, "exons").cell(r), copies = column(CHANGES, "copies").cell(r), both = column(CHANGES, "junction").cell(r) === rules.junction_both;\n'
            '          (both ? out : late).push({ table: CHANGES, row: r, place: num(column(CHANGES, "place").cell(r)), gene: column(CHANGES, "gene").cell(r), region: region, state: column(CHANGES, "state").cell(r), reading: reading,\n'
            '            chrom: regionChrom(region), copies: copiesInside(copies, num(column(CHANGES, "copies_expected").cell(r))), \n'
            '            said: (/^[0-9, -]+$/.test(exons) ? (/^[0-9]+$/.test(exons) ? words.exon_one : words.exons) + " " + exons + ", " : "") + copies + " " + words.copies, more: both ? words.with_junction : "" });\n'
            '        }\n'
            '        [out, late].forEach(function (list) { list.sort(function (a, b) { return a.place - b.place; }); });\n'
            '      }\n'
            '      if (built(DRIVERS)) {\n'
            '        var held = [];\n'
            '        for (r = 0; r < P.tables[DRIVERS].rows; r++) {\n'
            '          if (column(DRIVERS, "hypothesis").cell(r) !== k) { continue; }\n'
            '          var n = num(column(DRIVERS, "copies").cell(r));\n'
            '          held.push({ table: DRIVERS, row: r, place: num(column(DRIVERS, "place").cell(r)), gene: column(DRIVERS, "gene").cell(r), region: column(DRIVERS, "region").cell(r), state: column(DRIVERS, "state").cell(r), reading: column(DRIVERS, "reading").cell(r),\n'
            '            chrom: column(DRIVERS, "chrom").cell(r), change: column(DRIVERS, "change").cell(r), copies: { n: n, expected: num(column(DRIVERS, "copies_expected").cell(r)), one_parent: false },\n'
            '            said: column(DRIVERS, "band").cell(r) + ", " + n + " " + (n === 1 ? words.copy_one : words.copies) });\n'
            '        }\n'
            '        held.sort(function (a, b) { return a.place - b.place; });\n'
            '        out = out.concat(held);\n'
            '      }\n'
            '      out = out.concat(late);\n'
            '      return only ? out.filter(function (d) { return d.chrom === only; }) : out;\n'
            '    }\n'
            '    function regionChrom(region) { var g = placeOf(region); return g ? (g.hg38 || g.t2t)[0] : null; }\n'
            '    var ARROW = { loss: "\\u25bc", gain: "\\u25b2" };\n'
            '    var allDrivers = {};\n'
            '    /* The buttons of the drivers: one row for each kind, the most telling first. */\n'
            '    function driverRows(only, again) {\n'
            '      var list = drivers(only);\n'
            '      return ["loss", "gain"].map(function (state) {\n'
            '        var mine = list.filter(function (d) { return d.state === state; }), name = state + (only || ""), open_ = allDrivers[name], most = rules.drivers_shown;\n'
            '        if (!mine.length) { return null; }\n'
            '        return el("div", { class: "cr-line cr-drivers", "data-drivers": state }, [el("strong", { class: "cr-driver-kind", text: ARROW[state] + " " + mine[0].reading })].concat(\n'
            '          mine.slice(0, open_ ? mine.length : most).map(function (d) {\n'
            '            return el("button", { type: "button", class: "cr-chip", "data-driver": d.gene, "data-copies": D.copyKey(d.copies), title: d.reading + ": " + d.gene + ", " + d.said + (d.change || d.more ? ", " + (d.change || d.more) : ""),\n'
            '              style: "border-color:" + D.copyColour(rules, d.copies) + ";color:" + D.copyColour(rules, d.copies, "ink") + ";background:" + D.copyColour(rules, d.copies, "tint"), onclick: function () { openGene(d.region, d.gene, true); } },\n'
            '              [el("em", { text: d.gene }), " " + d.said]);\n'
            '          }), mine.length > most ? [el("button", { type: "button", class: "cr-link", "data-act": "all-drivers", "aria-expanded": open_ ? "true" : "false", text: open_ ? words.show_fewer : fill(words.all_n, { n: mine.length }),\n'
            '            onclick: function () { allDrivers[name] = !open_; again(); } })] : []));\n'
            '      });\n'
            '    }\n',
        ),
        (
            '      all([function (d) { load([fileOf("base")], d); }, function (d) { columnsOf(ARMS, ARM_COLUMNS, d); }, function (d) { columnsOf(SEGMENTS, ARM_COLUMNS, d); },\n'
            '           function (d) { columnsOf(BINS, ["chrom", "start", "end", "log2_ratio", "panel_bp", "used"], d); }, function (d) { columnsOf(CHANGES, CHANGE_COLUMNS, d); },\n',
            '      all([function (d) { load([fileOf("base")], d); }, function (d) { columnsOf(ARMS, ARM_COLUMNS, d); }, function (d) { columnsOf(SEGMENTS, SEGMENT_COLUMNS, d); }, function (d) { columnsOf(DRIVERS, DRIVER_COLUMNS, d); },\n'
            '           function (d) { columnsOf(BINS, ["chrom", "start", "end", "log2_ratio", "used", "x_normal_copies"], d); }, function (d) { columnsOf(CHANGES, CHANGE_COLUMNS, d); },\n',
        ),
        (
            '      return D.genome({ chroms: P.drawn.base.references.hg38, rules: rules, width: width, key: key(), title: words.drawing_genome + ". " + chosenWords(),\n'
            '        depth: depthBins(), arms: armRows().filter(function (a) { return a.arm === "p" || a.arm === "q"; }), segments: segmentRows(), sites: P.drawn.base.sites,\n'
            '        changes: changesNow().map(function (c) { return Object.assign({}, c); }), arcs: eventsInView(true), chosen: (extra || {}).chosen, print: (extra || {}).print });\n',
            '      extra = extra || {};\n'
            '      var of = {};\n'
            '      drivers().forEach(function (d) { if (d.change) { (of[d.change] = of[d.change] || []).push(d.gene); } });\n'
            '      return D.genome({ chroms: P.drawn.base.references.hg38, rules: rules, width: width, key: key(), title: words.drawing_genome + ". " + chosenWords(), depth: depthBins(), copiesAt: copiesAt, levelOf: levelOf,\n'
            '        segments: segmentRows(), sites: P.drawn.base.sites, changes: changesNow().map(function (c) { return Object.assign({}, c, { genes: (of[c.name] || []).slice(0, rules.genes_of_change) }); }),\n'
            '        arcs: eventsInView(true), chosen: extra.chosen, print: extra.print, low: extra.low });\n',
        ),
        (
            '          var box = svgBox(genomeDrawing(width(node), { chosen: node.closest(\'[data-tab="copy_number"]\') ? chrom : null }).svg);\n',
            '          driverRows(null, drawGenome).forEach(function (n) { if (n) { node.appendChild(n); } });\n'
            '          var box = svgBox(genomeDrawing(width(node), node.closest(\'[data-tab="copy_number"]\') ? { chosen: chrom } : { low: true }).svg);\n',
        ),
        (
            '          var changes = changesNow();\n'
            '          node.appendChild(el("div", { class: "cr-line cr-changes" }, [el("span", { class: "text-muted", text: words.changes })].concat(\n'
            '            changes.length ? changes.map(function (c) {\n'
            '              return el("button", { type: "button", class: "cr-button", "data-change": c.name, "data-state": c.kind, style: "color:" + (rules.colour[c.kind] || ""), text: c.name, onclick: function () { openChange(c); } });\n'
            '            }) : [el("span", { text: words.no_changes })], [el("span", { class: "text-muted cr-right", text: words.genome_hint })])));\n'
            '          var inside = junctionChanges();\n'
            '          if (inside.length) {\n',
            '          /* the names on the drawing open their chromosome; a change inside a gene has\n'
            '           * no name there and stands here */\n'
            '          var inside = junctionChanges(), last = [el("span", { class: "text-muted cr-right", text: words.genome_hint })];\n'
            '          if (!changesNow().length) { last.unshift(el("span", { "data-none": "changes", text: words.no_changes })); }\n'
            '          if (!inside.length) { node.appendChild(el("div", { class: "cr-line cr-changes" }, last)); }\n'
            '          else {\n',
        ),
        (
            '                return el("button", { type: "button", class: "cr-button", "data-change-in": c.region, "data-state": c.state, style: "color:" + (rules.colour[c.state] || ""), text: c.text, onclick: function () { openGene(c.region, null, true); } });\n',
            '                return el("button", { type: "button", class: "cr-button", "data-change-in": c.region, "data-state": c.state, style: "color:" + D.copyColour(rules, c.copies, "ink"), text: c.text, onclick: function () { openGene(c.region, null, true); } });\n',
        ),
        (
            '                text: allInside ? words.show_fewer : fill(words.all_n, { n: inside.length }), onclick: function () { allInside = !allInside; drawGenome(); } })] : [])));\n'
            '          }\n'
            '          node.appendChild(legend());\n'
            '        });\n',
            '                text: allInside ? words.show_fewer : fill(words.all_n, { n: inside.length }), onclick: function () { allInside = !allInside; drawGenome(); } })] : [], last)));\n'
            '          }\n'
            '        });\n',
        ),
        (
            '        out.push({ place: num(column(CHANGES, "place").cell(r)), region: column(CHANGES, "region").cell(r), state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r) });\n',
            '        out.push({ place: num(column(CHANGES, "place").cell(r)), region: column(CHANGES, "region").cell(r), state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r), copies: copiesInside(column(CHANGES, "copies").cell(r)) });\n',
        ),
        (
            '      return k === P.specs[HYP].choice.start ? fill(words.hypothesis_start, { entry: entry }) : entry;\n'
            '    }\n'
            '    function legend() {\n'
            '      var states = {};\n'
            '      segmentRows().forEach(function (s) { states[s.state] = 1; });\n'
            '      return el("div", { class: "cr-legend" }, [["measured_on", rules.label.on_panel], ["measured_off", rules.label.off_panel]].map(function (m) {\n'
            '        return el("span", {}, [el("i", { style: "background:" + rules.colour[m[0]] }), m[1]]); }).concat(\n'
            '        [el("span", {}, [el("i", { class: "dr-thin", style: "background:" + rules.colour.median }), rules.label.arm_median])],\n'
            '        [el("span", { text: fill(rules.label.predicted, { key: key() }) + ":" })],\n'
            '        Object.keys(states).sort().map(function (s) { return el("span", { "data-state": s }, [el("i", { class: "dr-broad", style: "background:" + (rules.colour[s] || rules.colour["not assessed"]) }), s]); })));\n'
            '    }\n',
            '      return k === P.specs[HYP].choice.start ? fill(words.hypothesis_start, { entry: entry }) : entry;\n'
            '    }\n',
        ),
        (
            '      all([genomeData, function (d) { load([fileOf("chrom", name)], d); }, function (d) { columnsOf(REGIONS, ["region", "call", "copy_number"], d); },\n',
            '      all([genomeData, function (d) { load([fileOf("chrom", name)], d); }, function (d) { columnsOf(REGIONS, ["region", "call", "copy_number", "copies_expected"], d); },\n',
        ),
        (
            '      return changesIn(region).map(function (r) { return { state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r) }; });\n',
            '      return changesIn(region).map(function (r) { return { state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r), copies: copiesInside(column(CHANGES, "copies").cell(r)) }; });\n',
        ),
        (
            '      var there = {};\n',
            '      var there = {}, small = useSmall(name), of = drivers(name);\n',
        ),
        (
            '        depth: depthBins(name), arms: arms.filter(function (a) { return a.arm === "p" || a.arm === "q"; }), segments: segmentRows(name), sites: sitesOn(name),\n',
            '        depth: small ? fineBins(name) : depthBins(name), small: small, copiesAt: copiesAt, levelOf: levelOf, segments: segmentRows(name), sites: sitesOn(name), region: (gene || {}).region,\n',
        ),
        (
            '        regions: regionsOn(name, "hg38").map(function (g) { return { name: g.name, start: g.hg38[1], end: g.hg38[2], state: stateOf(g.name), call: callOf(g.name), inner: innerOf(g.name) }; }),\n'
            '        ends: ends, empty: ["p", "q"].filter(function (a) { return !there[a]; }) });\n'
            '    }\n',
            '        regions: regionsOn(name, "hg38").map(function (g) {\n'
            '          var mine = [];\n'
            '          of.forEach(function (d) { if (d.region === g.name && !mine.some(function (m) { return m.gene === d.gene; })) { mine.push(d); } });\n'
            '          return { name: g.name, start: g.hg38[1], end: g.hg38[2], drivers: mine, call: callOf(g.name), inner: innerOf(g.name) };\n'
            '        }),\n'
            '        ends: ends, empty: ["p", "q"].filter(function (a) { return !there[a]; }) });\n'
            '    }\n'
            '    /* Which size of bin a chromosome is drawn with: the small ones where the run\n'
            '     * counted them and the reader did not choose otherwise. */\n'
            '    function useSmall(name) { return smallBins && !!((P.drawn["chrom:" + name] || {}).fine); }\n'
            '    /* The line of the bins: how many dots, the switch, and whether the small ones\n'
            '     * scatter more than one copy makes. */\n'
            '    function binLine(name) {\n'
            '      var there = !!((P.drawn["chrom:" + name] || {}).fine), small = useSmall(name), n = (small ? fineBins(name) : depthBins(name)).length, step = Math.abs((levelOf(3) || 0) - (levelOf(2) || 0)), scatter = (P.drawn.base.fine || {}).scatter;\n'
            '      if (!n) { return []; }\n'
            '      function pick(on, text) {\n'
            '        return el("button", { type: "button", "data-act": on ? "bins-small" : "bins-large", "aria-pressed": small === on ? "true" : "false", disabled: on && !there ? "disabled" : null, title: on && !there ? words.no_small_bins : null, text: text,\n'
            '          onclick: function () { smallBins = on; drawChromosome(); } });\n'
            '      }\n'
            '      return [el("span", { class: "text-muted", "data-dots": n, text: fill(words.dots_of_depth, { n: P.thousands(n) }) }), el("span", { class: "cr-segment cr-bins" }, [pick(false, words.bins_large), pick(true, words.bins_small)]),\n'
            '        small && scatter && step && scatter > step ? el("span", { class: "cr-gap", "data-noisy": "yes", text: fill(words.small_bins_noisy, { scatter: scatter, step: Math.round(step * 100) / 100 }) }) : null].filter(Boolean);\n'
            '    }\n',
        ),
        (
            '            el("span", { class: "text-muted", text: chosenWords() }),\n',
            '            el("span", { class: "text-muted", text: chosenWords() })].concat(binLine(name), [\n',
        ),
        (
            '              el("button", { type: "button", class: "cr-button", "data-act": "next", text: words.next, onclick: function () { step(1); } })])]));\n',
            '              el("button", { type: "button", class: "cr-button", "data-act": "next", text: words.next, onclick: function () { step(1); } })])])));\n'
            '          driverRows(name, drawChromosome).forEach(function (n) { if (n) { node.appendChild(n); } });\n',
        ),
        (
            '            return el("button", { type: "button", "data-region": g.name, "data-state": stateOf(g.name), "aria-pressed": g.name === (gene || {}).region ? "true" : "false",\n'
            '              style: "border-color:" + (stateOf(g.name) === "unchanged" ? "" : rules.colour[stateOf(g.name)]) + ";color:" + (stateOf(g.name) === "unchanged" ? "" : rules.colour[stateOf(g.name)]),\n'
            '              "data-inner": innerOf(g.name).length || null, title: [callOf(g.name) || words.not_read].concat(innerOf(g.name).map(function (c) { return c.text; })).join("; "),\n'
            '              text: g.name.split(",").join(", "), onclick: function () { openGene(g.name, null, true); } },\n'
            '              innerOf(g.name).length ? [el("i", { class: "cr-inner", style: "background:" + (rules.colour[innerOf(g.name)[0].state] || "") })] : null); })));\n',
            '            var d = drivers(name).filter(function (x) { return x.region === g.name; })[0], inner = innerOf(g.name);\n'
            '            return el("button", { type: "button", "data-region": g.name, "data-state": stateOf(g.name), "data-driver": d ? d.state : null, "aria-pressed": g.name === (gene || {}).region ? "true" : "false",\n'
            '              style: d ? "border-color:" + D.copyColour(rules, d.copies) + ";color:" + D.copyColour(rules, d.copies, "ink") + ";font-weight:700" : null,\n'
            '              "data-inner": inner.length || null, title: [callOf(g.name) || words.not_read].concat(inner.map(function (c) { return c.text; })).join("; "), onclick: function () { openGene(g.name, null, true); } },\n'
            '              [(d ? ARROW[d.state] + " " : "") + g.name.split(",").join(", "), !d && inner.length ? el("i", { class: "cr-inner", style: "background:" + D.copyColour(rules, inner[0].copies) }) : null]); })));\n',
        ),
        (
            '        var state = column(ARMS, "state_against_expected").cell(held.row);\n',
            '        var state = column(ARMS, "state_against_expected").cell(held.row), own = copiesOfRow(ARMS, held.row);\n',
        ),
        (
            '            if (!i && state !== "unchanged") { td.style.color = rules.colour[state] || ""; td.style.fontWeight = "600"; td.textContent += ", " + state; }\n',
            '            if (!i) {\n'
            '              td.setAttribute("data-copies", D.copyKey(own, true));\n'
            '              if (state !== "unchanged") { td.style.color = D.copyColour(rules, own, "ink", true); td.style.fontWeight = "600"; td.textContent += ", " + state; }\n'
            '              else if (own.expected === 1 && own.n === 1 && name === rules.x_chromosome) { td.textContent += ", " + words.one_x; }\n'
            '              segmentRows(name).filter(function (s) { return s.start < held.end && s.end > held.start && D.copyKey(s.copies, true) !== D.copyKey(own, true); }).forEach(function (s) {\n'
            '                td.appendChild(el("span", { class: "cr-part-of", "data-part-copies": D.copyKey(s.copies, true), style: "color:" + D.copyColour(rules, s.copies, "ink", true), text: "; " + fill(words.part_of_arm, {\n'
            '                  copies: s.copies.one_parent ? words.copies_one_parent : (s.copies.n === null ? "?" : s.copies.n) + " " + (s.copies.n === 1 ? words.copy_one : words.copies), from: Math.round(Math.max(s.start, held.start) / 1e6), to: Math.round(Math.min(s.end, held.end) / 1e6) }) }));\n'
            '              });\n'
            '            }\n',
        ),
        (
            '      var bins = depthBins(name), sites = sitesOn(name), bands = base().hg38[name].bands;\n',
            '      var bins = useSmall(name) ? fineBins(name) : depthBins(name), sites = sitesOn(name), bands = base().hg38[name].bands;\n',
        ),
        (
            '        line.textContent = name + ":" + D.thousands(place) + (band ? ", " + name.replace(/^chr/, "") + band[2] : "") + "; " + rules.label.depth + " " + (b ? b.value : words.nothing_here) + "; " +\n',
            '        line.textContent = name + ":" + D.thousands(place) + (band ? ", " + name.replace(/^chr/, "") + band[2] : "") + "; " + ((copiesAt(name, place) || {}).n === undefined ? "" : words.copies + " " + (copiesAt(name, place).n === null ? "?" : copiesAt(name, place).n) + "; ") + rules.label.depth + " " + (b ? Math.round(b.value * 1000) / 1000 : words.nothing_here) + "; " +\n',
        ),
        (
            '        all([function (d) { load([fileOf("chrom", t || h), fileOf("genes", t || h), fileOf("chrom", h), fileOf("genes", h)], d); },\n',
            '        all([genomeData, function (d) { load([fileOf("chrom", t || h), fileOf("genes", t || h), fileOf("chrom", h), fileOf("genes", h)], d); },\n',
        ),
        (
            '          out.push({ start: num(get(INNER, "start")), end: num(get(INNER, "end")), state: state, shown: shown,\n',
            '          out.push({ start: num(get(INNER, "start")), end: num(get(INNER, "end")), state: state, shown: shown, copies: copiesInside(get(INNER, "copy_number")),\n',
        ),
        (
            '            out.push({ start: from, end: to, state: "gain", shown: true, label: words.duplication + ", " + D.bases(to - from) + ", " + get(REPEATS, "reads") + " " + words.reads,\n',
            '            out.push({ start: from, end: to, state: "gain", shown: true, copies: { n: 3, one_parent: false }, label: words.duplication + ", " + D.bases(to - from) + ", " + get(REPEATS, "reads") + " " + words.reads,\n',
        ),
        (
            '\n'
            '    function exonModel(region, name) {\n'
            '      var g = placeOf(region), both = (P.drawn["genes:" + g.t2t[0]] || {})[name], on = both.t2t, other = both.hg38, bins = binsOf(region), brackets = bracketsOf(region);\n',
            '\n'
            '    /* The copies of a region under the chosen hypothesis, by the segment its middle\n'
            '     * lies in on GRCh38; of a region without a place there, by its own reading. */\n'
            '    function copiesOfRegion(region) {\n'
            '      var g = placeOf(region), r = built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1, found = g && g.hg38 ? copiesAt(g.hg38[0], (g.hg38[1] + g.hg38[2]) / 2) : null;\n'
            '      return found || (r < 0 ? null : copiesInside(column(REGIONS, "copy_number").cell(r), num(column(REGIONS, "copies_expected").cell(r))));\n'
            '    }\n'
            '    function binsInCopies(region, brackets) {\n'
            '      var whole = copiesOfRegion(region), inner = brackets.filter(function (b) { return b.label.indexOf(words.duplication) !== 0; });\n'
            '      return binsOf(region).map(function (b) { return Object.assign(b, { copies: (inner.filter(function (x) { return overlap(x, b); })[0] || { copies: whole }).copies }); });\n'
            '    }\n'
            '\n'
            '    function exonModel(region, name) {\n'
            '      var g = placeOf(region), both = (P.drawn["genes:" + g.t2t[0]] || {})[name], on = both.t2t, other = both.hg38, brackets = bracketsOf(region), bins = binsInCopies(region, brackets), whole = copiesOfRegion(region);\n',
        ),
        (
            '        e.state = over ? over.state : "unchanged";\n'
            '        e.own = D.median(e.bins.map(function (b) { return b.own; }));\n',
            '        e.state = over ? over.state : "unchanged";\n'
            '        e.copies = over && over.label.indexOf(words.duplication) !== 0 ? over.copies : whole;\n'
            '        e.own = D.median(e.bins.map(function (b) { return b.own; }));\n',
        ),
        (
            '      var g = placeOf(region), bins = binsOf(region), out = [];\n',
            '      var g = placeOf(region), bins = binsInCopies(region, bracketsOf(region)), out = [];\n',
        ),
        (
            '          var region = want.region, names = genesOf(region), name = want.name || names[0] || "", row = built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1, g = placeOf(region);\n',
            '          var region = want.region, names = genesOf(region), name = names.indexOf(want.name) >= 0 ? want.name : names[0] || "", row = built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1, g = placeOf(region);\n',
        ),
        (
            '    function rowClicked(frame, row) {\n'
            '      if (frame.spec.id !== CHANGES || !ready) { return false; }\n',
            '    function rowClicked(frame, row) {\n'
            '      if (frame.spec.id === DRIVERS && ready) { openGene(column(DRIVERS, "region").cell(row), column(DRIVERS, "gene").cell(row), true); return true; }\n'
            '      if (frame.spec.id !== CHANGES || !ready) { return false; }\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'import follow_columns  # noqa: E402\n'
            'import igv_pages  # noqa: E402\n',
            'import follow_columns  # noqa: E402\n'
            'import gene_groups  # noqa: E402\n'
            'import igv_pages  # noqa: E402\n',
        ),
        (
            'def changes_table(form, inputs, held):\n',
            'def changes_table(form, inputs, held, groups=None):\n',
        ),
        (
            '        return change_table.make(inputs.get(rule["kind"], []), held.get(rule["table"]))\n'
            '    except change_table.ChangeError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '\n'
            '\n',
            '        return change_table.make(inputs.get(rule["kind"], []), held.get(rule["table"]), groups)\n'
            '    except change_table.ChangeError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '\n'
            '\n'
            'def panel_groups(cfg, rule_files):\n'
            '    """The groups of the entries of the panel (gene_groups.read), held against\n'
            '    the regions of the panel where their file was handed over; or None."""\n'
            '    try:\n'
            '        groups = gene_groups.read(cfg)\n'
            '        files = drawings.REFERENCES["t2t"]["regions"]\n'
            '        if groups is not None and files in rule_files:\n'
            '            gene_groups.check_panel(groups, drawings.read_regions(rule_files[files]))\n'
            '        return groups\n'
            '    except gene_groups.GroupError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '\n'
            '\n'
            'def drivers_table(form, held, groups, rule_files):\n'
            '    """(names, {name: [cells]}) of the table of the drivers; without the groups,\n'
            '    the segments, the bands or the regions of the panel it has no row."""\n'
            '    rule, files = form["drivers_of"], drawings.REFERENCES["hg38"]\n'
            '    segments = held.get(rule["table"])\n'
            '    if groups is None or segments is None or any(files[k] not in rule_files for k in ("bands", "regions")):\n'
            '        return list(gene_groups.DRIVER_COLUMNS), {n: [] for n in gene_groups.DRIVER_COLUMNS}\n'
            '    bands = drawings.read_bands(rule_files[files["bands"]])\n'
            '    regions = drawings.read_regions(rule_files[files["regions"]], {c["name"] for c in bands})\n'
            '    return gene_groups.drivers(groups, regions, bands, segments, held.get(rule["changes"]))\n'
            '\n'
            '\n',
        ),
        (
            '                rule_files=None, run_state=None):\n',
            '                rule_files=None, run_state=None, groups=None):\n',
        ),
        (
            '        names, cells = changes_table(form, inputs, {t: h for t, (_e, h) in made.items()})\n',
            '        names, cells = changes_table(form, inputs, {t: h for t, (_e, h) in made.items()}, groups)\n',
        ),
        (
            '        entry["changes_of"] = form["changes_of"]["table"]\n'
            '    elif form["index_of"]:\n',
            '        entry["changes_of"] = form["changes_of"]["table"]\n'
            '    elif form["drivers_of"]:\n'
            '        # The genes marked for a loss or a gain in the segments of the report.\n'
            '        names, cells = drivers_table(form, {t: h for t, (_e, h) in made.items()}, groups, rule_files or {})\n'
            '        table = column_store.table_of(names, cells, len(cells[names[0]]))\n'
            '        sources, origin, added = [], [], list(names)\n'
            '        entry["drivers_of"] = form["drivers_of"]["table"]\n'
            '    elif form["index_of"]:\n',
        ),
        (
            '    made, entries = {}, {}\n'
            '    for turn in (0, 1, 2, 3):\n',
            '    made, entries = {}, {}\n'
            '    groups = panel_groups(cfg, rule_files)\n'
            '    for turn in (0, 1, 2, 3):\n',
        ),
        (
            '            if (3 if form["index_of"] else 2 if form["made_from"] or form["changes_of"]\n',
            '            if (3 if form["index_of"] or form["drivers_of"] else 2 if form["made_from"] or form["changes_of"]\n',
        ),
        (
            '                    rule_files, run_state)\n',
            '                    rule_files, run_state, groups)\n',
        ),
        (
            '        "drawings": drawn, "case_cards": cards, "classifier_gaps": gaps,\n'
            '        "published": published}\n',
            '        "drawings": drawn, "case_cards": cards, "classifier_gaps": gaps,\n'
            '        "gene_groups": None if groups is None else gene_groups.manifest_entry(\n'
            '            groups, drawings.read_regions(rule_files[drawings.REFERENCES["t2t"]["regions"]])\n'
            '            if drawings.REFERENCES["t2t"]["regions"] in rule_files else {}),\n'
            '        "published": published}\n',
        ),
    ],
    'bin/report_builder/change_table.py': [
        (
            '1,000 bases, whatever the hypothesis, and stand under EVERY.\n',
            '1,000 bases, whatever the hypothesis, and stand under EVERY. Each names the gene it\n'
            'is read for and, where that gene is marked for such a change\n'
            '(report_gene_groups.tsv), the reading: a tumour suppressor that is lost or an\n'
            'oncogene that is gained.\n',
        ),
        (
            '\n'
            'EVERY = "every hypothesis"\n',
            '\n'
            'import gene_groups\n'
            '\n'
            'EVERY = "every hypothesis"\n',
        ),
        (
            '           "chrom", "start", "end", "found_in", "region", "exons", "iscn_karyotype", "iscn_sequence_based", "place"]\n',
            '           "chrom", "start", "end", "found_in", "region", "gene", "reading", "exons", "iscn_karyotype", "iscn_sequence_based", "place"]\n',
        ),
        (
            '                chrom=a["chrom"], start=a["start"], end=a["end"], found_in=IN_GENOME, region="not applicable",\n'
            '                exons="not applicable", iscn_karyotype=said(term.get("karyotype_style"), "not stated"),\n',
            '                chrom=a["chrom"], start=a["start"], end=a["end"], found_in=IN_GENOME, region="not applicable",\n'
            '                gene="not applicable", reading="not applicable",\n'
            '                exons="not applicable", iscn_karyotype=said(term.get("karyotype_style"), "not stated"),\n',
        ),
        (
            'def gene_rows(held) -> list:\n',
            'def gene_rows(held, groups=None) -> list:\n',
        ),
        (
            '        "junctions", "junction_reads", "junction_molecules", "default_view")}\n',
            '        "junctions", "junction_reads", "junction_molecules", "default_view", "transcript_gene")}\n',
        ),
        (
            '        junction = cells["junction_match"][r]\n'
            '        rows.append((JUNCTIONS.get(junction, 3), r, dict(\n',
            '        junction = cells["junction_match"][r]\n'
            '        gene, reading = gene_groups.reading_of(groups, cells["region"][r], cells["transcript_gene"][r], state)\n'
            '        rows.append((JUNCTIONS.get(junction, 3), r, dict(\n',
        ),
        (
            '            region=cells["region"][r], exons=exons, iscn_karyotype="not stated", iscn_sequence_based="not stated", place=0)))\n',
            '            region=cells["region"][r], gene=gene, reading=reading, exons=exons, iscn_karyotype="not stated", iscn_sequence_based="not stated", place=0)))\n',
        ),
        (
            'def make(karyotypes, segments):\n',
            'def make(karyotypes, segments, groups=None):\n',
        ),
        (
            '        rows = genome_rows(karyotypes) + gene_rows(segments)\n',
            '        rows = genome_rows(karyotypes) + gene_rows(segments, groups)\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            'def check_changes(tid, form, entry, store, inputs, held, problems):\n',
            'def check_changes(tid, form, entry, store, inputs, held, problems, groups=None):\n',
        ),
        (
            '        names, cells = build_report.changes_table(form, inputs, held)\n',
            '        names, cells = build_report.changes_table(form, inputs, held, groups)\n',
        ),
        (
            '                          "table of segments give")\n'
            '\n',
            '                          "table of segments give")\n'
            '\n'
            '\n'
            'def check_drivers(tid, form, entry, store, held, problems, groups, rule_files):\n'
            '    """The table of the drivers, made again from the segments of the page, the\n'
            '    groups of the asset tables and the regions of the panel, is the same."""\n'
            '    try:\n'
            '        names, cells = build_report.drivers_table(form, held, groups, rule_files)\n'
            '    except (build_report.BuildError, KeyError, ValueError) as exc:\n'
            '        problems.add(tid, f"it cannot be worked out again: {exc}")\n'
            '        return\n'
            '    if names != entry["columns"] or any(store.get(n) != cells[n] for n in names):\n'
            '        problems.add(tid, "its rows are not the genes the segments and report_gene_groups.tsv give")\n'
            '\n',
        ),
        (
            '    entries = {t["id"]: t for t in manifest.get("tables", [])}\n'
            '    if [t["id"] for t in manifest.get("tables", [])] != [t["id"] for t in cfg.tables]:\n',
            '    entries = {t["id"]: t for t in manifest.get("tables", [])}\n'
            '    try:\n'
            '        groups = build_report.panel_groups(cfg, rule_files or {})\n'
            '    except build_report.BuildError as exc:\n'
            '        problems.add("gene groups", str(exc))\n'
            '        groups = None\n'
            '    if [t["id"] for t in manifest.get("tables", [])] != [t["id"] for t in cfg.tables]:\n',
        ),
        (
            '            check_changes(tid, form, entry, store, inputs, held, problems)\n',
            '            check_changes(tid, form, entry, store, inputs, held, problems, groups)\n'
            '            files, offset = [], rows\n'
            '        if form["drivers_of"]:\n'
            '            check_drivers(tid, form, entry, store, held, problems, groups, rule_files or {})\n',
        ),
    ],
    'bin/report_builder/drawings.py': [
        (
            'import json\n'
            'import re\n',
            'import json\n'
            'import math\n'
            'import re\n',
        ),
        (
            'WHOLE_RULES = ("sites_columns", "sites_levels", "events_per_file", "event_spread_bp", "genes_named", "edge_near_bp", "arc_names", "changes_shown")\n'
            'NUMBER_RULES = ("depth_low", "depth_high", "gene_depth_low", "gene_depth_high")\n'
            'OF = ("colour", "label", "word", "call")\n',
            'WHOLE_RULES = ("sites_columns", "sites_levels", "events_per_file", "event_spread_bp", "genes_named", "edge_near_bp", "arc_names", "changes_shown",\n'
            '               "drivers_shown", "genes_of_change")\n'
            'NUMBER_RULES = ("depth_low", "depth_high", "gene_depth_low", "gene_depth_high", "copies_within")\n'
            'OF = ("colour", "copies", "ink", "tint", "level", "label", "word", "call")\n'
            'COLOURS = ("colour", "copies", "ink", "tint", "level")\n'
            'COPIES = ("0", "1", "2", "3", "4", "5", "6", "one parent", "not settled")\n'
            'STATES = ("gain", "loss", "unchanged", "not assessed")\n',
        ),
        (
            '              "t2t": {"bands": "cytoband_bed_t2t", "regions": "t2t_chr", "exons": "transcript_exons_t2t"}}\n'
            'SITES, BINS, KARYOTYPES = "cn_track_on_target", "gene_bins", "cn_hypothesis_karyotype"\n',
            '              "t2t": {"bands": "cytoband_bed_t2t", "regions": "t2t_chr", "exons": "transcript_exons_t2t"}}\n'
            'FINE = "cn_fine_bins"\n'
            'SITES, BINS, KARYOTYPES = "cn_track_on_target", "gene_bins", "cn_hypothesis_karyotype"\n',
        ),
        (
            '            if head == "colour" and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):\n',
            '            if head in COLOURS and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):\n',
        ),
        (
            '            elif name not in ("orientation_columns", "hg38_part", "junction_both"):\n',
            '            elif name not in ("orientation_columns", "hg38_part", "junction_both", "x_chromosome"):\n',
        ),
        (
            '                                                      "junction_both") if n not in out]\n'
            '    unknown = sorted(set(out["call"].values()) - set(out["colour"]))\n',
            '                                                      "junction_both", "x_chromosome") if n not in out]\n'
            '    unknown = sorted(set(out["call"].values()) - set(STATES))\n'
            '    absent += [f"{kind}.{n}" for kind in ("copies", "ink") for n in COPIES if n not in out[kind]]\n',
        ),
        (
            '                           else f"{RULES_FILE}: no colour for the state {\', \'.join(unknown)}")\n',
            '                           else f"{RULES_FILE}: the state of a call is {\', \'.join(STATES)}, not {\', \'.join(unknown)}")\n',
        ),
        (
            'def read_regions(path, known) -> dict:\n',
            'def read_regions(path, known=None) -> dict:\n',
        ),
        (
            '    lie on a chromosome with bands."""\n',
            '    lie on a chromosome with bands; all of them where `known` is not given."""\n',
        ),
        (
            '        if len(cells) < 4 or line.startswith(("#", "track")) or cells[0] not in known:\n',
            '        if len(cells) < 4 or line.startswith(("#", "track")) or (known is not None and cells[0] not in known):\n',
        ),
        (
            '            region["start"] = steps(region["start"])\n'
            '    return out\n'
            '\n'
            '\n',
            '            region["start"] = steps(region["start"])\n'
            '    return out\n'
            '\n'
            '\n'
            'def fine_of(inputs) -> tuple:\n'
            '    """({chrom: {start, value, panel}}, {size, bins, scatter}) of the bins of 100 kb\n'
            '    that are used: the value in units, as the file gives it, nothing smoothed. The\n'
            '    scatter is the spread between neighbours of the autosomes; the page says so\n'
            '    where it is wider than the step between two numbers of copies."""\n'
            '    source, out, steps_, size = one_file(inputs, FINE), {}, [], None\n'
            '    if source is None:\n'
            '        return {}, None\n'
            '    cells = {n: source.column(n) for n in ("chrom", "start", "end", "panel_bp", "used", "log2_ratio")}\n'
            '    last = None\n'
            '    for r in range(source.rows):\n'
            '        if cells["used"][r] != "yes":\n'
            '            last = None\n'
            '            continue\n'
            '        value = in_units(cells["log2_ratio"][r])\n'
            '        if value is None:\n'
            '            last = None\n'
            '            continue\n'
            '        chrom, start = cells["chrom"][r], int(cells["start"][r])\n'
            '        size = size or int(cells["end"][r]) - start\n'
            '        held = out.setdefault(chrom, {"start": [], "value": [], "panel": []})\n'
            '        held["start"].append(start)\n'
            '        held["value"].append(value)\n'
            '        held["panel"].append(1 if int(cells["panel_bp"][r]) else 0)\n'
            '        if last and last[0] == chrom and last[1] + size == start and chrom[3:].isdigit():\n'
            '            steps_.append(abs(value - last[2]))\n'
            '        last = (chrom, start, value)\n'
            '    for held in out.values():\n'
            '        held["start"] = steps(held["start"])\n'
            '    steps_.sort()\n'
            '    scatter = round(1.4826 * steps_[len(steps_) // 2] / math.sqrt(2) / UNITS, 4) if steps_ else None\n'
            '    return out, {"size": size, "bins": sum(len(h["value"]) for h in out.values()), "scatter": scatter}\n'
            '\n'
            '\n',
        ),
        (
            '    sites, bins, two_read = sites_of(inputs), bins_of(inputs), two_read_of(inputs)\n'
            '    models, at = events_of(held, exons, rules, rules["word"],\n',
            '    sites, bins, two_read = sites_of(inputs), bins_of(inputs), two_read_of(inputs)\n'
            '    fine, of_fine = fine_of(inputs)\n'
            '    models, at = events_of(held, exons, rules, rules["word"],\n',
        ),
        (
            '        "sites": sites_grid(sites, bands["hg38"], rules)})}\n',
            '        "sites": sites_grid(sites, bands["hg38"], rules), "fine": of_fine})}\n',
        ),
        (
            '            "two_read": two_read.get(chrom, [])})\n',
            '            "two_read": two_read.get(chrom, []), "fine": fine.get(chrom)})\n',
        ),
    ],
    'bin/report_builder/report_config.py': [
        (
            '                row that can be chosen\n'
            '  changes_of    KIND|TABLE: the rows are the changes of copy number, from the\n',
            '                row that can be chosen\n'
            '  drivers_of    SEGMENTS|CHANGES: the rows are the genes marked in\n'
            '                report_gene_groups.tsv that lie in a segment with fewer or\n'
            '                more copies than expected, for every hypothesis\n'
            '                (gene_groups.py)\n'
            '  changes_of    KIND|TABLE: the rows are the changes of copy number, from the\n',
        ),
        (
            '              "pictures", "blocks", "copy_state", "copy_state_files", "index_of", "changes_of",\n',
            '              "pictures", "blocks", "copy_state", "copy_state_files", "index_of", "changes_of", "drivers_of",\n',
        ),
        (
            '                "blocks": None, "index_of": None, "changes_of": None, "file_links": None, "report_columns": None,\n',
            '                "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "file_links": None, "report_columns": None,\n',
        ),
        (
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "changes_of": None, "file_links": None, "report_columns": None,\n'
            '            "findings": False, "excluded_columns": None,\n',
            '            "detail": [], "choice": None, "follows": None, "pictures": None,\n'
            '            "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "file_links": None, "report_columns": None,\n'
            '            "findings": False, "excluded_columns": None,\n',
        ),
        (
            '            if column not in by_id[table]["key"] and "changes_of" not in of:\n',
            '            if column not in by_id[table]["key"] and "changes_of" not in of and "drivers_of" not in of:\n',
        ),
        (
            '            form["changes_of"] = {"kind": kind, "table": source}\n'
            '        if "index_of" in of:\n',
            '            form["changes_of"] = {"kind": kind, "table": source}\n'
            '        if "drivers_of" in of:\n'
            '            source, _bar, changes = of["drivers_of"].partition("|")\n'
            '            if made or source not in by_id or changes not in by_id or table in (source, changes) \\\n'
            '                    or by_id[table]["kinds"] != by_id[source]["kinds"]:\n'
            '                raise ConfigError(f"{where}: drivers_of is SEGMENTS|CHANGES, two tables of the report, and the kinds of "\n'
            '                                  f"the table are those of the first")\n'
            '            form["drivers_of"] = {"table": source, "changes": changes}\n'
            '        if "index_of" in of:\n',
        ),
    ],
    'conf/modules.config': [
        (
            "    withName: 'COPY_NUMBER_BINS|COPY_NUMBER_ALLELES|COPY_NUMBER_PLOT|COPY_NUMBER_SELECT|COPY_NUMBER_RUN_MATES|COPY_NUMBER_CROSSCHECK' {\n",
            "    withName: 'COPY_NUMBER_BINS|COPY_NUMBER_FINE_BINS|COPY_NUMBER_ALLELES|COPY_NUMBER_PLOT|COPY_NUMBER_SELECT|COPY_NUMBER_RUN_MATES|COPY_NUMBER_CROSSCHECK' {\n",
        ),
    ],
    'nextflow.config': [
        (
            "    copy_number_bin_table       = 'reference_bins_1000kb.GRCh38.tsv'\n"
            "    copy_number_two_read_sites  = 'omni25_biallelic_snps_grch37_grch38.npz'\n",
            "    copy_number_bin_table       = 'reference_bins_1000kb.GRCh38.tsv'\n"
            '    // The bins of 100 kb the report draws a chromosome with; made by\n'
            '    // tools/make_fine_reference_bins.py from the source of the table above.\n'
            '    copy_number_fine_bins       = "${projectDir}/assets/reference_bins_100kb.GRCh38.tsv.gz"\n'
            "    copy_number_two_read_sites  = 'omni25_biallelic_snps_grch37_grch38.npz'\n",
        ),
    ],
    'subworkflows/local/copy_number.nf': [
        (
            '//   COPY_NUMBER_BINS              per sample: reads per 1 Mb bin, corrected\n'
            '//   COPY_NUMBER_ALLELES           per sample: two-read counts off target,\n',
            '//   COPY_NUMBER_BINS              per sample: reads per 1 Mb bin, corrected\n'
            '//   COPY_NUMBER_FINE_BINS         per sample: the same per 100 kb bin, for the\n'
            '//                                 drawing of the report alone\n'
            '//   COPY_NUMBER_ALLELES           per sample: two-read counts off target,\n',
        ),
        (
            "include { COPY_NUMBER_BINS             } from '../../modules/local/copy_number_bins.nf'\n"
            "include { COPY_NUMBER_CANDIDATE_BINS   } from '../../modules/local/copy_number_bins.nf'\n",
            "include { COPY_NUMBER_BINS             } from '../../modules/local/copy_number_bins.nf'\n"
            "include { COPY_NUMBER_FINE_BINS        } from '../../modules/local/copy_number_fine_bins.nf'\n"
            "include { COPY_NUMBER_CANDIDATE_BINS   } from '../../modules/local/copy_number_bins.nf'\n",
        ),
        (
            '    COPY_NUMBER_ALLELES(samples, rules, exclude, refs_table)\n'
            '\n',
            '    COPY_NUMBER_ALLELES(samples, rules, exclude, refs_table)\n'
            '\n'
            '    // The bins of 100 kb serve the drawing of a chromosome and nothing else.\n'
            '    COPY_NUMBER_FINE_BINS(\n'
            '        samples\n'
            '            .join(COPY_NUMBER_BINS.out.bins,   by: 0)\n'
            '            .join(COPY_NUMBER_BINS.out.record, by: 0),\n'
            '        rules, exclude, file(params.copy_number_fine_bins, checkIfExists: true)\n'
            '    )\n'
            '\n',
        ),
        (
            '    bins_record   = COPY_NUMBER_BINS.out.record                  // meta, the record of the counting step\n'
            '    two_read_bins = COPY_NUMBER_ALLELES.out.counts               // meta, the two-read bin table of the allele step\n',
            '    bins_record   = COPY_NUMBER_BINS.out.record                  // meta, the record of the counting step\n'
            "    fine_bins     = COPY_NUMBER_FINE_BINS.out.bins               // meta, the bins of 100 kb, for the report's drawing\n"
            '    two_read_bins = COPY_NUMBER_ALLELES.out.counts               // meta, the two-read bin table of the allele step\n',
        ),
    ],
    'tests/test_constructed_case.py': [
        (
            '    check("1 the zip is small enough to keep in the repository (under 5 MB)",\n'
            '          ZIP.stat().st_size < 5_000_000, str(ZIP.stat().st_size))\n',
            '    check("1 the zip is small enough to keep in the repository (under 6 MB)",\n'
            '          ZIP.stat().st_size < 6_000_000, str(ZIP.stat().st_size))\n',
        ),
    ],
    'tests/test_report_browser_drawings.py': [
        (
            '  6. the genome                             a median line for every arm with\n'
            '                                            data, a level for every segment\n'
            '                                            of the hypothesis, an arc for\n'
            '                                            every event between chromosomes,\n'
            '                                            a button for every change\n',
            '  6. the genome                             a line for every segment of the\n'
            '                                            hypothesis, an arc for every\n'
            '                                            event between chromosomes, a\n'
            '                                            name for every change\n',
        ),
        (
            "           medians: all('[data-median]', 'data-median'), levels: all('[data-level]', 'data-level'), arcs: all('path[data-arc]', 'data-arc'),\n",
            '           segments: Number((s.querySelector(\'[data-lines="predicted"]\') || {dataset: {}}).dataset.segments || 0), copies: all(\'[data-marks]\', \'data-copies\'),\n'
            '           changes: all(\'[data-go^="change:"]\', \'data-go\').map(x => x.slice(7)), levels: all(\'[data-level-line]\', \'data-level-line\'), arcs: all(\'path[data-arc]\', \'data-arc\'),\n',
        ),
        (
            '        seen["genome"] = svg("genome")\n'
            '        seen["changes"] = page.eval_on_selector_all(panel("genome", "copy_number", "[data-change]"), "els => els.map(e => [e.dataset.change, e.dataset.state])")\n'
            '        seen["change_opened"] = {}\n',
            '        seen["genome"] = svg("genome")\n'
            '        seen["change_opened"] = {}\n',
        ),
        (
            '            page.click(panel("genome", "copy_number", f\'[data-change="{change["name"]}"]\'))\n'
            '            page.wait_for_timeout(400)\n',
            '            click_in(panel("genome", "copy_number", f\'[data-go="change:{change["name"]}"]\'))\n',
        ),
        (
            '            return {"genome": svg("genome"), "chromosome": svg("chromosome"), "menu": page.input_value(panel("genome", "copy_number", \'[data-act="hypothesis"]\')),\n'
            '                    "changes": page.eval_on_selector_all(panel("genome", "copy_number", "[data-change]"), "els => els.map(e => e.dataset.change)"),\n'
            '                    "arms": page.eval_on_selector_all(panel("chromosome", "copy_number", "tr[data-arm]"), "els => els.map(e => Array.from(e.children).map(c => c.textContent))"),\n',
            '            return {"genome": svg("genome"), "chromosome": svg("chromosome"), "menu": page.input_value(panel("genome", "copy_number", \'[data-act="hypothesis"]\')),\n'
            '                    "arms": page.eval_on_selector_all(panel("chromosome", "copy_number", "tr[data-arm]"), "els => els.map(e => Array.from(e.children).map(c => c.textContent))"),\n',
        ),
        (
            '        # a part that starts with pictures or figures shows those first\n',
            '        # a part that starts with pictures or figures shows those first; the tab\n'
            '        # of copy number starts with the drawing of the genome, which is its own answer\n',
        ),
        (
            '               if t["first"] and t["first"] > HIGH - 40 and starts[where] not in ("chart", "block")]\n',
            '               if t["first"] and t["first"] > HIGH - 40 and starts[where] not in ("chart", "block") and (where, t["table"]) != ("copy_number/genome", "cn_changes")]\n',
        ),
        (
            '        arm_names = sorted(arms["chrom"][r] + arms["arms"][r] for r in of(arms, start) if arms["arms"][r] in ("p", "q"))\n'
            '        check("6 the genome: a median line for every arm with data, over the depth and over the allele share where it was measured",\n'
            '              set(g["medians"]) == set(arm_names) and len(g["medians"]) > len(arm_names), (sorted(set(arm_names) ^ set(g["medians"]))))\n'
            '        check("6 a level for every segment of the hypothesis, in the look of its state",\n'
            '              {segments["state_against_expected"][r] for r in of(segments, start)} == set(g["levels"]) and len(g["levels"]) >= len(of(segments, start)),\n'
            '              (len(g["levels"]), len(of(segments, start))))\n',
            '        check("6 the genome: a line for every segment of the hypothesis, and the levels of one to four copies",\n'
            '              g["segments"] == len(of(segments, start)) and g["levels"] == ["2", "1", "3", "4"], (g["segments"], len(of(segments, start)), g["levels"]))\n',
        ),
        (
            '        check("6 a button for every change, in its colour group", seen["changes"] == [[c["name"], c["kind"]] for c in changes[start]], seen["changes"])\n'
            '        check("6 the button opens its chromosome", seen["change_opened"] == {c["name"]: c["chrom"] for c in changes[start]}, seen["change_opened"])\n'
            '        check("6 the Case tab shows the same genome", seen["genome_case"]["levels"] == g["levels"] and seen["genome_case"]["arcs"] == g["arcs"])\n',
            '        check("6 every change has its name on the drawing", sorted(g["changes"]) == sorted(c["name"] for c in changes[start]) and g["changes"], g["changes"])\n'
            '        check("6 the name opens its chromosome", seen["change_opened"] == {c["name"]: c["chrom"] for c in changes[start]}, seen["change_opened"])\n'
            '        check("6 the Case tab shows the same genome", seen["genome_case"]["segments"] == g["segments"] and seen["genome_case"]["changes"] == g["changes"] and seen["genome_case"]["arcs"] == g["arcs"])\n',
        ),
        (
            '                  and got["changes"] == [c["name"] for c in changes[name]]\n',
            '                  and sorted(got["genome"]["changes"]) == sorted(c["name"] for c in changes[name])\n',
        ),
        (
            '                  (got["genome"]["chosen"], got["menu"], got["karyotype"], got["changes"], got["rows"]))\n',
            '                  (got["genome"]["chosen"], got["menu"], got["karyotype"], got["genome"]["changes"], got["rows"]))\n',
        ),
    ],
    'tests/test_report_case_step.py': [
        (
            '    read.update((drawings.SITES, drawings.BINS, drawings.KARYOTYPES, drawings.TWO_READ))\n',
            '    read.update((drawings.SITES, drawings.BINS, drawings.KARYOTYPES, drawings.TWO_READ, drawings.FINE))\n',
        ),
    ],
    'tests/test_report_config.py': [
        (
            '              follows["table"] in chosen_on and (follows["column"] in table["key"] or form["changes_of"]), str(follows))\n',
            '              follows["table"] in chosen_on and (follows["column"] in table["key"] or form["changes_of"] or form["drivers_of"]), str(follows))\n',
        ),
        (
            '              follows["column"] in {c["column"] for c in cfg.columns[tid] if c["final"] or form["changes_of"]})\n',
            '              follows["column"] in {c["column"] for c in cfg.columns[tid] if c["final"] or form["changes_of"] or form["drivers_of"]})\n',
        ),
    ],
    'tests/test_report_drawing_data.py': [
        (
            '        for name, old, new in (("a colour", "colour.gain\\t#B4530A", "colour.gain\\torange"), ("a state", "call.GAIN\\tgain", "call.GAIN\\tmore"),\n',
            '        for name, old, new in (("a colour", "copies.3\\t#d97706", "copies.3\\torange"), ("a colour that is missing", "copies.not settled\\t", "copies.unsettled\\t"), ("a state", "call.GAIN\\tgain", "call.GAIN\\tmore"),\n',
        ),
    ],
    'tests/test_report_overview.py': [
        (
            '    state = """() => ({ karyotype: Array.from(document.querySelectorAll(\'.cr-tab[data-tab="case"] [data-panel="genome"] .cr-karyotype, .cr-tab[data-tab="case"] [data-panel="genome"] .cr-line strong\')).map(n => n.textContent),\n',
            '    state = """() => ({ karyotype: Array.from(document.querySelectorAll(\'.cr-tab[data-tab="case"] [data-panel="genome"] .cr-karyotype, .cr-tab[data-tab="case"] [data-panel="genome"] .cr-line:not(.cr-drivers) strong\')).map(n => n.textContent),\n',
        ),
    ],
    'tests/test_report_parts.py': [
        (
            'Three small parts of the report builder, each on made-up data:\n',
            'Small parts of the report builder, each on made-up data:\n',
        ),
        (
            '                                              adaptive sampling data."\n'
            '"""\n',
            '                                              adaptive sampling data."\n'
            '  8. the groups of a panel (gene_groups.py)   their order, a gene in several; an\n'
            '                                              entry without a row and a row\n'
            '                                              without an entry stop the report\n'
            '  9. the genes that are highlighted           a mark for loss below what the\n'
            '                                              hypothesis expects, for gain above:\n'
            '                                              one X of a man is no loss, near\n'
            '                                              three copies three is the baseline,\n'
            '                                              and a change inside a gene is read\n'
            '                                              for its own gene\n'
            '"""\n',
        ),
        (
            'import change_table  # noqa: E402\n'
            'import event_table  # noqa: E402\n',
            'import change_table  # noqa: E402\n'
            'import gene_groups  # noqa: E402\n'
            'import event_table  # noqa: E402\n',
        ),
        (
            '            "copy_number": ["3.0", "1.1", "1.0"], "copies_expected": ["2"] * 3, "exons": ["2-4", "7", "none"], "junction_match": ["none", "a junction at both edges", "none"],\n',
            '            "copy_number": ["3.0", "1.1", "1.0"], "copies_expected": ["2"] * 3, "exons": ["2-4", "7", "none"], "transcript_gene": ["none"] * 3, "junction_match": ["none", "a junction at both edges", "none"],\n',
        ),
        (
            '    check("3 a record that cannot be read is refused", said is True, str(said))\n'
            '\n',
            '    check("3 a record that cannot be read is refused", said is True, str(said))\n'
            '\n'
            '\n'
            'def table(**columns):\n'
            '    return {"rows": len(next(iter(columns.values()))), "column": lambda n: columns[n]}\n'
            '\n'
            '\n'
            'def drivers(folder):\n'
            '    """The purposes of the entries of a panel, and the genes that are highlighted.\n'
            '    Every name is made up."""\n'
            '    cfg = Settings(folder)\n'
            '    groups = [["TS1", "One|Two", "loss", "b"], ["ON1", "One", "gain", "b"], ["TSX", "Two", "loss", "b"], ["ONX", "Two", "gain", "b"], ["BOTH", "One", "loss|gain", "b"], ["PLAIN", "One", "none", "none"]]\n'
            '    notes, markers = [["Two", 2, "yes", "second"], ["One", 1, "no", "first"]], [["Two", "TS1", "a drug", "resistance", "a lesion"]]\n'
            '\n'
            '    def write(rows=groups, order=notes, known=markers):\n'
            '        for file, columns, held in ((gene_groups.FILES["groups"], gene_groups.COLUMNS, rows), (gene_groups.FILES["notes"], gene_groups.NOTE_COLUMNS, order),\n'
            '                                    (gene_groups.FILES["markers"], gene_groups.MARKER_COLUMNS, known)):\n'
            '            tsv(cfg.assets / file, columns, held)\n'
            '        return gene_groups.read(cfg)\n'
            '    held = write()\n'
            '    check("8 the groups in the order of their table, a gene in several", [g["name"] for g in held["groups"]] == ["One", "Two"] and held["genes"]["TS1"]["groups"] == [0, 1], str(held))\n'
            '    names = ["TS1", "ON1,BOTH", "TSX", "ONX", "PLAIN"]\n'
            '    check("8 every entry of the panel has a row, and every row an entry", gene_groups.check_panel(held, names) is None)\n'
            '    for name, listed, words in (("an entry without a row", names + ["NEW"], ["without a row", "NEW"]), ("a row without an entry", names[1:], ["without an entry", "TS1"])):\n'
            '        said = refused(lambda listed=listed: gene_groups.check_panel(held, listed), gene_groups.GroupError, *words)\n'
            '        check(f"8 {name} stops the report, by name", said is True, str(said))\n'
            '    for name, more in (("a gene listed twice", dict(rows=groups + groups[:1])), ("a group without a note", dict(rows=[["TS1", "Three", "loss", "b"]] + groups[1:])),\n'
            '                       ("a mark that is none", dict(rows=[["TS1", "One", "less", "b"]] + groups[1:])), ("a marker of a gene outside its group", dict(known=[["Two", "ON1", "a", "b", "c"]]))):\n'
            '        said = refused(lambda more=more: write(**more), gene_groups.GroupError)\n'
            '        check(f"8 {name} is refused", said is True, str(said))\n'
            '    held = write()\n'
            '\n'
            '    # a man: X has one copy and is expected to; hypothesis 1 lies near two copies, hypothesis 2 near three\n'
            '    places = {"TS1": [["chr1", 100, 200]], "ON1,BOTH": [["chr2", 100, 200]], "TSX": [["chrX", 100, 200]], "ONX": [["chrX", 500, 600]], "PLAIN": [["chr1", 120, 130]]}\n'
            '    bands = [{"name": c, "bands": [[0, 1000, "p1", "gneg"]]} for c in ("chr1", "chr2", "chrX")]\n'
            '    seg = []\n'
            '    for h, base, x, one, two in ((1, 2, 1, 1, 3), (2, 3, 1, 2, 4)):\n'
            '        for chrom, copies, against in (("chr1", one, base), ("chr2", two, base), ("chrX", x, x)):\n'
            '            seg.append((str(h), chrom, "0", "1000", str(copies), "0", str(against), "loss" if copies < against else "gain" if copies > against else "unchanged"))\n'
            '    columns = ("source_label", "chrom", "start", "end", "total_copies", "minor_copies", "copies_expected", "state_against_expected")\n'
            '    named = table(hypothesis=["1"], chrom=["chr1"], start=["0"], end=["1000"], change=["del(1p)"], region=["not applicable"])\n'
            '\n'
            '    def made(rows):\n'
            '        names_, cells = gene_groups.drivers(held, places, bands, table(**dict(zip(columns, map(list, zip(*rows))))), named)\n'
            '        return [dict(zip(names_, r)) for r in zip(*(cells[n] for n in names_))]\n'
            '    rows = made(seg)\n'
            '    check("9 fewer copies of a gene marked loss, more of a gene marked gain; a gene without a mark never",\n'
            '          {(r["hypothesis"], r["gene"], r["state"], r["copies"]) for r in rows} == {("1", "TS1", "loss", "1"), ("1", "ON1", "gain", "3"), ("1", "BOTH", "gain", "3"),\n'
            '           ("2", "TS1", "loss", "2"), ("2", "ON1", "gain", "4"), ("2", "BOTH", "gain", "4")}, str([(r["hypothesis"], r["gene"], r["state"], r["copies"]) for r in rows]))\n'
            '    check("9 one X of a man is no loss", not [r for r in rows if r["chrom"] == "chrX"])\n'
            '    check("9 near three copies, two copies are a loss and three are what is expected", all(r["copies_expected"] == "3" for r in rows if r["hypothesis"] == "2"))\n'
            '    check("9 the change it lies in, by its name; without one it says so", [r["change"] for r in rows if r["gene"] == "TS1"] == ["del(1p)", "not named"] and rows[0]["band"] == "1p1", str(rows[0]))\n'
            '    rows = made([(a, b, c, d, "0" if b == "chrX" else e, f, g, "loss" if b == "chrX" else h) for a, b, c, d, e, f, g, h in seg])\n'
            '    check("9 no copy of the one X of a man is a loss, and stands first", rows[0]["gene"] == "TSX" and rows[0]["copies"] == "0", str(rows[0]))\n'
            '    rows = made([(a, b, c, d, "2" if b == "chrX" else e, f, g, "gain" if b == "chrX" else h) for a, b, c, d, e, f, g, h in seg])\n'
            '    check("9 two copies of X in a man are a gain", ("1", "ONX", "2", "1") in {(r["hypothesis"], r["gene"], r["copies"], r["copies_expected"]) for r in rows})\n'
            '    check("9 a loss inside a gene is read for the gene the step names, else for the marked entry of the region",\n'
            '          gene_groups.reading_of(held, "ON1,BOTH", "none", "loss") == ("BOTH", "Tumour suppressor gene loss")\n'
            '          and gene_groups.reading_of(held, "ON1,BOTH", "ON1", "loss") == ("ON1", "none") and gene_groups.reading_of(held, "ON1,BOTH", "ON1", "gain") == ("ON1", "Oncogene gain")\n'
            '          and gene_groups.reading_of(None, "ON1,BOTH", "ON1", "gain") == ("ON1", "none"))\n'
            '\n',
        ),
        (
            '        for name, part in (("parts", parts), ("cards", cards), ("changes", changes)):\n',
            '        for name, part in (("parts", parts), ("cards", cards), ("changes", changes), ("drivers", drivers)):\n',
        ),
    ],
    'tests/test_report_triage.py': [
        (
            '              sorted(set(found) - {"outside_classifiers", "cn_changes"}) == sorted(FINDINGS), set(found) ^ set(FINDINGS))\n',
            '              sorted(set(found) - {"outside_classifiers", "cn_changes", "cn_drivers"}) == sorted(FINDINGS), set(found) ^ set(FINDINGS))\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '    "GENE19": ("chr7", 102_000_000, "+", 20, 140, 6_000, (1, 20)),\n'
            '}\n',
            '    "GENE19": ("chr7", 102_000_000, "+", 20, 140, 6_000, (1, 20)),\n'
            '    # one gene in each of the other numbers of copies a drawing has a colour for\n'
            '    "GENE20": ("chr13", 48_000_000, "+", 8, 120, 4_000, (1, 8)),\n'
            '    "GENE21": ("chr21", 36_000_000, "-", 9, 150, 8_000, (2, 9)),\n'
            '    "GENE22": ("chr14", 60_000_000, "+", 5, 140, 3_000, (1, 5)),\n'
            '    "GENE23": ("chr19", 40_000_000, "+", 7, 130, 2_500, (1, 7)),\n'
            '}\n',
        ),
        (
            'SEG_CALL = {1: "HETD", 2: "NEUT", 3: "GAIN"}\n',
            'SEG_CALL = {0: "HOMD", 1: "HETD", 2: "NEUT", 3: "GAIN", 4: "AMP", 5: "HLAMP", 6: "HLAMP"}\n',
        ),
        (
            '    # One copy more of chr8; 60 Mb of the long arm of chr5 lost; the first\n'
            '    # 30 Mb of chr9 of one parent at two copies.\n'
            '    cn = sim.copies(bins, male, {"chr8": 3}, [("chr5", 70 * MB, 130 * MB, 1.0)])\n',
            '    # One copy more of chr8, two of chr14; 60 Mb of the long arm of chr5 lost, 6 Mb\n'
            '    # of chr13 on both; five copies of a part of chr19 and six of a part of chr21;\n'
            '    # the first 30 Mb of chr9 of one parent at two copies.\n'
            '    cn = sim.copies(bins, male, {"chr8": 3, "chr14": 4}, [\n'
            '        ("chr5", 70 * MB, 130 * MB, 1.0), ("chr13", 45 * MB, 51 * MB, 0.0), ("chr19", 36 * MB, 46 * MB, 5.0), ("chr21", 33 * MB, 41 * MB, 6.0)])\n',
        ),
        (
            '    minor[cn == 3] = 1\n'
            '    minor[(bins["chrom"] == "chr9") & (bins["end"] <= 30 * MB)] = 0\n',
            '    minor[cn == 3] = 1\n'
            '    minor[cn >= 5] = 1\n'
            '    minor[(bins["chrom"] == "chr9") & (bins["end"] <= 30 * MB)] = 0\n',
        ),
        (
            '                "\\t".join(str(r[c]) for c in columns) + "\\n" for r in sites)).encode())\n'
            '\n',
            '                "\\t".join(str(r[c]) for c in columns) + "\\n" for r in sites)).encode())\n'
            '\n'
            '    # The bins of 100 kb, by the script of the pipeline: the reads of each bin of 1 Mb\n'
            '    # fall into its ten by chance.\n'
            '    fine = work / "reads" / "fine_bins"\n'
            '    fine.mkdir(parents=True)\n'
            '    drawn = np.random.default_rng(CN_SEED + 3)\n'
            '    reference, reads_of = [], []\n'
            '    for i in range(len(bins["chrom"])):\n'
            '        for part in range(10):\n'
            '            a = int(bins["start"][i]) + part * MB // 10\n'
            '            reference.append([bins["chrom"][i], a, a + MB // 10, f"{bins[\'gc\'][i]:.4f}", f"{bins[\'map\'][i]:.4f}", f"{bins[\'reptime\'][i]:.4f}",\n'
            '                              bool(bins["is_centromere_or_gap"][i]), bins["arm"][i]])\n'
            '            reads_of.append([bins["chrom"][i], a, int(drawn.poisson(counts[i]))])\n'
            '    for name, head, rows in (("reference", "chrom start end gc map reptime is_centromere_or_gap arm", reference), ("counts", "chrom start raw_reads", reads_of)):\n'
            '        (fine / f"{name}.tsv").write_text("\\t".join(head.split()) + "\\n" + "".join("\\t".join(str(c) for c in r) + "\\n" for r in rows))\n'
            '    (fine / "record.json").write_text(json.dumps({"x_normal_copies": 1 if male else 2}))\n'
            '    run([python, str(REPO / "bin" / "copy_number_fine_bins.py"), "--sample", CASE, "--counts", str((fine / "counts.tsv").relative_to(work)),\n'
            '         "--bins", str((fine / "reference.tsv").relative_to(work)), "--coarse-bins", str(rel / f"{CASE}.cn_bins.tsv"),\n'
            '         "--coarse-record", str((fine / "record.json").relative_to(work)), "--rules", str(REPO / "assets" / "copy_number_rules.tsv"),\n'
            '         "--out", str(rel / f"{CASE}.cn_fine_bins.tsv.gz"), "--json", str(rel / f"{CASE}.cn_fine_bins.json")], cwd=work)\n'
            '\n',
        ),
        (
            '            parts += [(ch, 0, 70, 2), (ch, 70, 130, 1), (ch, 130, length, 2)]\n'
            '        elif ch != "chrX":\n',
            '            parts += [(ch, 0, 70, 2), (ch, 70, 130, 1), (ch, 130, length, 2)]\n'
            '        elif ch in ("chr13", "chr19", "chr21"):\n'
            '            a, b, copies = {"chr13": (45, 51, 0), "chr19": (36, 46, 5), "chr21": (33, 41, 6)}[ch]\n'
            '            parts += [(ch, 0, a, 2), (ch, a, b, copies), (ch, b, length, 2)]\n'
            '        elif ch != "chrX":\n',
        ),
        (
            '            parts.append((ch, 0, length, 3 if ch == "chr8" else 2))\n',
            '            parts.append((ch, 0, length, {"chr8": 3, "chr14": 4}.get(ch, 2)))\n',
        ),
        (
            '            log2 = np.log2(copies / 2.0) * CN_PURITY\n',
            '            log2 = np.log2(max(copies, 0.1) / 2.0) * CN_PURITY\n',
        ),
        (
            'REGION_LEVELS = {"GENE2": 0.43, "GENE3": -0.62, "GENE8": 0.41}\n',
            'REGION_LEVELS = {"GENE2": 0.43, "GENE3": -0.62, "GENE8": 0.41, "GENE20": -1.74, "GENE21": 1.26, "GENE22": 0.77, "GENE23": 1.04}\n',
        ),
        (
            '        ("sparsh_multiome", "a made-up lesion found once and asked for twice", "cn_changes", "change = +8", 2, "none", "made up")],\n'
            '}\n',
            '        ("sparsh_multiome", "a made-up lesion found once and asked for twice", "cn_changes", "change = +8", 2, "none", "made up")],\n'
            "    # The groups are those of the report; the genes are the example's. A gene marked\n"
            '    # for a loss lies on the one X of a man, one where both copies are of one parent:\n'
            '    # neither is a driver.\n'
            '    "report_gene_groups.tsv": [("gene", "groups", "highlight", "highlight_basis")] + [\n'
            '        (gene, groups, mark, "none" if mark == "none" else "made up") for gene, groups, mark in (\n'
            '            ("GENE1", "Leukemia|Germline", "none"), ("GENE2", "Leukemia|Myeloid", "gain"), ("GENE3", "Leukemia|MDS/MPN|Myeloid", "loss"),\n'
            '            ("GENE4", "Lymphoma|Germline", "loss"), ("GENE5", "Leukemia", "none"), ("GENE6", "Lymphoma", "gain"), ("GENE7", "Leukemia|Lymphoma", "loss"),\n'
            '            ("GENE8", "Myeloid", "none"), ("GENE11", "Leukemia|Lymphoma", "loss"), ("GENE12", "Leukemia", "none"), ("GENE13", "Leukemia|Myeloid|Germline|Therapy resistance", "loss"),\n'
            '            ("GENE14", "Leukemia|Therapy resistance", "gain"), ("GENE15", "Leukemia", "loss"), ("GENE16", "Other", "none"), ("GENE17", "Myeloid", "gain"),\n'
            '            ("GENE18", "Myeloid|MDS/MPN", "none"), ("GENE19", "Other", "none"), ("GENE20", "Leukemia|Lymphoma|Myeloma", "loss"), ("GENE21", "Leukemia|Myeloid", "gain"),\n'
            '            ("GENE22", "Lymphoma|Therapy resistance", "gain"), ("GENE23", "Leukemia|Germline", "loss|gain"), ("ARRAY_REGION", "Other", "none"))],\n'
            '    "report_therapy_markers.tsv": [\n'
            '        ("group", "gene", "therapy", "direction", "lesion"),\n'
            '        ("Therapy resistance", "GENE13", "a made-up drug", "resistance", "a made-up mutation or deletion"),\n'
            '        ("Therapy resistance", "GENE13", "another made-up drug", "inferior outcome", "a made-up deletion"),\n'
            '        ("Therapy resistance", "GENE14", "a made-up drug", "target", "a made-up duplication"),\n'
            '        ("Therapy resistance", "GENE22", "a made-up inhibitor", "resistance", "a made-up mutation")],\n'
            '}\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                               'classifier_gaps'].collect { name ->\n",
            "                               'classifier_gaps',\n"
            "                               'gene_groups', 'gene_group_notes', 'therapy_markers'].collect { name ->\n",
        ),
        (
            '            cn_bins                 : cn_ran ? COPY_NUMBER.out.bins               : Channel.empty(),\n'
            '            cn_calibration          : cn_ran ? COPY_NUMBER.out.calibration        : Channel.empty(),\n',
            '            cn_bins                 : cn_ran ? COPY_NUMBER.out.bins               : Channel.empty(),\n'
            '            cn_fine_bins            : cn_ran ? COPY_NUMBER.out.fine_bins          : Channel.empty(),\n'
            '            cn_calibration          : cn_ran ? COPY_NUMBER.out.calibration        : Channel.empty(),\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_copy_colours_v1', '.reportcopycolours.bak', EDITS))
