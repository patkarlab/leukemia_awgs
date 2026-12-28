#!/usr/bin/env python3
"""
Report: one depth axis for the drawings of a chromosome, a gene and its exons, a line for each
half step, and one line of words in place of an empty B-allele frame. Applied once,
28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/drawings.py": [
        ('''NUMBER_RULES = ("depth_low", "depth_high", "gene_depth_low", "gene_depth_high", "copies_within")
''',
         '''NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within")
'''),
    ],
    "bin/report_builder/assets/js/report_drawings.js": [
        ('''      out += line(x0, y, x1, y, v === zero ? HAIR : GRID, 1) + text(x0 - 8, y + 4, String(v), { size: 11, fill: SOFT, anchor: "end" });
    });
    return out;
  }
''',
         '''      out += line(x0, y, x1, y, v === zero ? HAIR : GRID, 1) + text(x0 - 8, y + 4, String(v), { size: 11, fill: SOFT, anchor: "end" });
    });
    return out;
  }
  /* The axis of the depth of a chromosome, of the exons of a gene and of a stretch: the
   * same steps and lines on each. It ends at axis_low; lower only where a point stands
   * for no copy and lies lower, down to axis_lowest at most. A point outside is drawn at
   * the edge (dotTrack). points: [{value, copies}] */
  function depthAxis(rules, points) {
    var low = rules.axis_low, values = [];
    points.forEach(function (p) {
      if (p.value !== null && !isNaN(p.value) && copyKey(p.copies) === "0" && p.value < low) { low = Math.max(rules.axis_lowest, Math.floor(p.value / rules.axis_step) * rules.axis_step); }
    });
    for (var i = Math.round(low / rules.axis_step); i <= Math.round(rules.axis_high / rules.axis_step); i++) { values.push(i * rules.axis_step); }
    return { low: low, high: rules.axis_high, values: values };
  }
  /* The lines of the axis with their numbers: `under` lies below the dots; `over`, the
   * line at 0 and the dotted ones, above whatever else is drawn under the dots. */
  function axisLines(axis, rules, x0, x1, Y) {
    var out = { under: "", over: "" };
    axis.values.forEach(function (v) {
      var y = Y(v), dotted = Math.abs(v) === rules.axis_dotted, zero = v === 0;
      out[dotted || zero ? "over" : "under"] += line(x0, y, x1, y, dotted ? rules.colour.axis_dotted : zero ? INK : HAIR, zero || dotted ? 1.4 : 0.8, { "stroke-dasharray": dotted ? "2 4" : null, "data-axis-line": v }) +
        text(x0 - 8, y + 4, (v > 0 ? "+" : "") + v, { size: 11, fill: dotted ? rules.colour.axis_dotted_ink : "#33414E", weight: dotted || zero ? 700 : null, anchor: "end", part: "axis" });
    });
    return out;
  }
  /* How many dots lie outside the axis: said at the upper right of the track. */
  function outsideNote(track, rules, right, top) {
    var n = track.outside();
    return n ? text(right - 4, top + 12, filled(rules.label.outside_axis, { n: thousands(n) }), { size: 11, fill: SOFT, anchor: "end", part: "outside" }) : "";
  }
'''),
        ('''    var held = {}, seen = Object.create(null), all = Object.create(null);
    return {
''',
         '''    var held = {}, seen = Object.create(null), all = Object.create(null), edge = {}, n = 0;
    return {
      /* A dot whose value lies outside the axis: a small arrow at the edge, -1 below, 1 above. */
      beyond: function (c, x, y, side) {
        var k = copyKey(c), a = Math.round(x * 2) / 2, of = edge[k] = edge[k] || { at: {}, n: 0 };
        of.at[a + "," + side] = [a, y, side]; of.n++; n++;
      },
      outside: function () { return n; },
'''),
        ('''          return path(d, { stroke: colour, "stroke-opacity": usual ? 0.6 : 0.9, "stroke-width": n1(w), "stroke-linecap": "round", fill: "none", "data-marks": name, "data-copies": k, "data-n": all[k] });
''',
         '''          return path(d, { stroke: colour, "stroke-opacity": usual ? 0.6 : 0.9, "stroke-width": n1(w), "stroke-linecap": "round", fill: "none", "data-marks": name, "data-copies": k, "data-n": all[k] });
        }).join("") + Object.keys(edge).map(function (k) {
          var d = Object.keys(edge[k].at).map(function (i) { var p = edge[k].at[i]; return "M" + n1(p[0] - 3.5) + " " + n1(p[1] - p[2]) + "h7l-3.5 " + (p[2] > 0 ? -6 : 6) + "z"; }).join("");
          return tag("path", { d: d, fill: k === "not settled" ? "#FFFFFF" : rules.copies[k], stroke: rules.copies[k], "stroke-width": 0.8, "data-outside": name, "data-copies": k, "data-n": edge[k].n }, title(rules.label.outside_mark));
'''),
        ('''    };
  }

''',
         '''    };
  }

  /* A dot of the depth: at its height, or as an arrow at the edge of the axis. */
  function depthDot(track, axis, p, x, Y) {
    if (p.value < axis.low) { track.beyond(p.copies, x, Y(axis.low), -1); }
    else if (p.value > axis.high) { track.beyond(p.copies, x, Y(axis.high), 1); }
    else { track.add(p.copies, x, Y(p.value)); }
  }

'''),
        ('''  function copyLevels(v, x0, x1, Y, size) {
''',
         '''  function copyLevels(v, x0, x1, Y, size, low, high) {
'''),
        ('''      if (at === null || at < v.rules.depth_low || at > v.rules.depth_high) { return ""; }
''',
         '''      if (at === null || at < (low === undefined ? v.rules.depth_low : low) || at > (high === undefined ? v.rules.depth_high : high)) { return ""; }
'''),
        ('''      if (s.share !== null && !isNaN(s.share) && s.copies && s.copies.n !== 0) {
''',
         '''      if (shareY && s.share !== null && !isNaN(s.share) && s.copies && s.copies.n !== 0) {
'''),
        ('''    var W = v.width || 1340, left = 58, right = W - 30, c = v.chrom, rules = v.rules, per = (right - left) / c.length;
''',
         '''    var W = v.width || 1340, left = 70, right = W - 30, c = v.chrom, rules = v.rules, per = (right - left) / c.length;
'''),
        ('''    var out = "", step = 50, d0 = 14, zero = d0 + 12 + rules.depth_high * step, d1 = zero - rules.depth_low * step + 4, s0 = d1 + 8, s1 = s0 + 112, t0 = s1 + 10, t1 = t0 + 66;
    function depthY(value) { return zero - Math.max(rules.depth_low, Math.min(rules.depth_high, value)) * step; }
''',
         '''    var points = (v.depth || []).filter(function (b) { return b.value !== null; }).map(function (b) { var m = (b.start + b.end) / 2; return { at: m, value: b.value, copies: v.copiesAt(c.name, m) }; });
    var axis = depthAxis(rules, points), shared = (v.sites || []).length > 0;
    var out = "", step = 50, d0 = 14, zero = d0 + 10 + axis.high * step, d1 = zero - axis.low * step + 10, s0 = d1 + 8, s1 = s0 + (shared ? 112 : 16), t0 = s1 + 10, t1 = t0 + 66;
    function depthY(value) { return zero - Math.max(axis.low, Math.min(axis.high, value)) * step; }
'''),
        ('''    [[d0, d1], [s0, s1], [t0, t1]].forEach(function (b) { out += rect(left, b[0], right - left, b[1] - b[0], "none", { stroke: "#64748B" }); });
    out += copyLevels(v, left, right, depthY) + line(left, shareY(0.5), right, shareY(0.5), SOFT, 1, { "stroke-dasharray": "5 4", opacity: 0.6 });
''',
         '''    [[d0, d1]].concat(shared ? [[s0, s1]] : [], [[t0, t1]]).forEach(function (b) { out += rect(left, b[0], right - left, b[1] - b[0], "none", { stroke: "#64748B" }); });
    var lines = axisLines(axis, rules, left, right, depthY);
    out += lines.under + copyLevels(v, left, right, depthY, undefined, axis.low, axis.high) + lines.over;
    out += shared ? line(left, shareY(0.5), right, shareY(0.5), SOFT, 1, { "stroke-dasharray": "5 4", opacity: 0.6 }) : text(left + 4, s0 + 12, rules.label.no_sites_chromosome, { size: 11, fill: SOFT, part: "no-sites" });
'''),
        ('''    (v.depth || []).forEach(function (b) { if (b.value !== null) { var m = (b.start + b.end) / 2; depth.add(v.copiesAt(c.name, m), X(0, m), depthY(b.value)); } });
''',
         '''    points.forEach(function (p) { depthDot(depth, axis, p, X(0, p.at), depthY); });
'''),
        ('''    out += segmentLines((v.segments || []).filter(function (s) { return s.chrom === c.name; }), X, depthY, shareY);
''',
         '''    out += segmentLines((v.segments || []).filter(function (s) { return s.chrom === c.name; }), X, depthY, shared ? shareY : null) + outsideNote(depth, rules, right, d0);
'''),
        ('''    [1, 0, -1].forEach(function (m) { out += text(left - 6, depthY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });
    [0, 0.5, 1].forEach(function (m) { out += text(left - 6, shareY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });
''',
         '''    if (shared) { [0, 0.5, 1].forEach(function (m) { out += text(left - 6, shareY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); }); }
'''),
        ('''    [[rules.label.depth_short, d0 + 14], [rules.label.log2, d0 + 27], [rules.label.share_short, shareY(0.75) + 4], [rules.label.two_read_short, t0 + 28], [rules.label.two_read_rate, t0 + 41]].forEach(function (w) { out += text(2, w[1], w[0], { size: 11, fill: SOFT, part: "track" }); });
''',
         '''    [[rules.label.depth_short, d0 + 14], [rules.label.log2, d0 + 27]].concat(shared ? [[rules.label.share_short, shareY(0.75) + 4]] : [], [[rules.label.two_read_short, t0 + 28], [rules.label.two_read_rate, t0 + 41]]).forEach(function (w) { out += text(2, w[1], w[0], { size: 11, fill: SOFT, part: "track" }); });
'''),
        ('''    var low = rules.gene_depth_low, high = rules.gene_depth_high, lanes = [], out = "";
''',
         '''    var points = [];
    v.exons.forEach(function (e) { e.bins.forEach(function (b) { if (b.own !== null) { points.push({ value: b.own, copies: e.copies }); } }); });
    var axis = depthAxis(rules, points), low = axis.low, high = axis.high, lanes = [], out = "", shared = v.exons.some(function (e) { return e.sites.length > 0; });
'''),
        ('''    var top = 14 + lanes.length * 26, d = [top + 6, top + 146], s = [d[1] + 24, d[1] + 104], box = s[1] + 14;
    out += scale(left, right, d[0], d[1], low, high, [-3, -2, -1, 0, 1, 2].filter(function (m) { return m >= low && m <= high; }), 0);
    out += scale(left, right, s[0], s[1], 0, 1, [0, 0.5, 1], 0.5);
''',
         '''    var top = 14 + lanes.length * 26, d = [top + 6, top + 6 + (high - low) * 36], s = shared ? [d[1] + 24, d[1] + 104] : [d[1] + 8, d[1] + 24], box = s[1] + 14;
    function depthY(value) { return yOf(value, low, high, d[0], d[1]); }
    var lineOf = axisLines(axis, rules, left, right, depthY);
    if (shared) { out += scale(left, right, s[0], s[1], 0, 1, [0, 0.5, 1], 0.5); }
'''),
        ('''        bins.add(e.copies, x0 + w * (k + 1) / (e.bins.length + 1), yOf(b.own, low, high, d[0], d[1]));
''',
         '''        depthDot(bins, axis, { value: b.own, copies: e.copies }, x0 + w * (k + 1) / (e.bins.length + 1), depthY);
'''),
        ('''    out += lines + bins.svg(w < 14 ? 3 : 4.4, "bins") + sites.svg(3.4, "sites");
''',
         '''    out += lineOf.under + lineOf.over + lines + bins.svg(w < 14 ? 3 : 4.4, "bins") + sites.svg(3.4, "sites") + outsideNote(bins, rules, right, d[0]);
'''),
        ('''    out += named(left + 4, d[1] - 5, rules.label.depth) + named(left + 4, s[0] + 12, rules.label.share);
''',
         '''    out += named(left + 4, d[0] + 13, rules.label.depth) + (shared ? named(left + 4, s[0] + 12, rules.label.share) : text(left + 4, s[0] + 12, v.noSites || rules.label.no_sites_gene, { size: 11, fill: SOFT, part: "no-sites" }));
'''),
        ('''    var low = rules.gene_depth_low, high = rules.gene_depth_high, bins = (v.bins || []).filter(function (b) { return b.own !== null; });
    var top = 18, d = bins.length ? [top, top + (v.tall ? 130 : 70)] : [top, top];
''',
         '''    var bins = (v.bins || []).filter(function (b) { return b.own !== null; }), axis = depthAxis(rules, bins.map(function (b) { return { value: b.own, copies: b.copies }; }));
    var top = 18, d = bins.length ? [top, top + (axis.high - axis.low) * (v.tall ? 36 : 28)] : [top, top];
    function depthY(value) { return yOf(value, axis.low, axis.high, d[0], d[1]); }
'''),
        ('''      out += scale(left, right, d[0], d[1], low, high, [low, 0, high], 0);
      var scaled = dotTrack(rules);
      bins.forEach(function (b) { scaled.add(b.copies, X((b.start + b.end) / 2), yOf(b.own, low, high, d[0], d[1])); });
      out += scaled.svg(bins.length > 400 ? 2.4 : 3.4, "bins");
''',
         '''      var scaled = dotTrack(rules), lines = axisLines(axis, rules, left, right, depthY);
      out += lines.under + lines.over;
      bins.forEach(function (b) { depthDot(scaled, axis, { value: b.own, copies: b.copies }, X((b.start + b.end) / 2), depthY); });
      out += scaled.svg(bins.length > 400 ? 2.4 : 3.4, "bins") + named(left + 4, d[0] + 11, rules.label.depth) + outsideNote(scaled, rules, right, d[0]);
'''),
    ],
    "bin/report_builder/assets/js/report_panels.js": [
        ('''      return { on: on, other: other, same: same, exons: exons, brackets: brackets };
''',
         '''      /* Why the drawing has no allele sites: none in the gene, none in its exons, or the
       * exons of the two references cannot be told one from the other. */
      var ends = same ? [Math.min.apply(null, other.starts), Math.max.apply(null, other.ends)] : null, inGene = !!ends && sites.some(function (s) { return s.pos > ends[0] && s.pos <= ends[1]; });
      var none = !same ? fill(rules.label.sites_not_given, { t2t: on.starts.length, hg38: other ? other.starts.length : 0 }) : inGene ? rules.label.no_sites_exons : rules.label.no_sites_gene;
      return { on: on, other: other, same: same, exons: exons, brackets: brackets, noSites: none };
'''),
        ('''      out.push(D.geneExons({ name: name, gene: m.on, rules: rules, width: w, title: name + ", " + m.on.transcript, chosen: picked, exons: m.exons, brackets: m.brackets.filter(function (b) { return b.from; }) }));
''',
         '''      out.push(D.geneExons({ name: name, gene: m.on, rules: rules, width: w, title: name + ", " + m.on.transcript, chosen: picked, exons: m.exons, noSites: m.noSites, brackets: m.brackets.filter(function (b) { return b.from; }) }));
'''),
        ('''            node.appendChild(el("p", { class: "cr-about", text: m.same ? rules.label.sites_by_number : fill(rules.label.sites_not_given, { t2t: m.on.starts.length, hg38: m.other ? m.other.starts.length : 0 }) }));
''',
         '''            if (m.exons.some(function (e) { return e.sites.length > 0; })) { node.appendChild(el("p", { class: "cr-about", text: rules.label.sites_by_number })); }
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the depth axis of the drawings", ".the depth axis of the drawings.bak", EDITS))
