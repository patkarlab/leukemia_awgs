/* report_tool_pictures.js
 *
 * The pictures of the methylation tool as vector graphics: the genes the tool
 * marks by their predicted expression, a signature among the reference cases, the virtual
 * phenotype, the virtual flow plots, the reference map and the populations of
 * the marrow. Every function takes the values the tool wrote (tool_pictures.py)
 * and gives {svg, drawn}: the text of an svg element, and the values it shows,
 * by which a check holds the picture against the file. It reads no page and asks
 * nobody.
 *
 * Colours, limits and words are rows of assets/report_drawing_rules.tsv. Low is
 * blue and high is red in all of them, and each has its scale.
 */
(function (root) {
  "use strict";

  var D = root.ReportDrawings || (typeof require !== "undefined" ? require("./report_drawings.js") : null);
  var T = D.tools, tag = T.tag, title = T.title, text = T.text, rect = T.rect, line = T.line, path = T.path, whole = T.whole, n1 = T.n1, n2 = T.n2, fill = D.filled;
  var INK = "#17212B", SOFT = "#5B6773", GRID = "#E1E6EA", HAIR = "#C3CBD3", LINE = "#8A96A2";

  function known(x) { return x !== null && x !== undefined && !isNaN(x); }
  function signed(x) { return (x > 0 ? "+" : "") + n2(x); }
  function short(words, room, size) {
    var most = Math.floor(room / (size * 0.56));
    return words.length > most ? words.slice(0, Math.max(1, most - 1)) + "…" : words;
  }
  function hex(c) { return [1, 3, 5].map(function (i) { return parseInt(c.slice(i, i + 2), 16); }); }
  function between(a, b, t) {
    var x = hex(a), y = hex(b);
    return "#" + x.map(function (v, i) { return ("0" + Math.round(v + (y[i] - v) * t).toString(16)).slice(-2).toUpperCase(); }).join("");
  }
  /* The colour of a value from -1 (blue) over 0 to 1 (red), in steps. */
  function step(t, rules) { return Math.round(Math.max(-1, Math.min(1, t)) * rules.tool_colour_steps); }
  function colourOf(k, rules) {
    var t = k / rules.tool_colour_steps, c = rules.colour;
    return t < 0 ? between(c.tool_middle, c.tool_low, -t) : between(c.tool_middle, c.tool_high, t);
  }
  function scale(x, y, w, rules, left, middle, right, name, total) {
    var n = 2 * rules.tool_colour_steps + 1, out = "", i;
    for (i = 0; i < n; i += 1) { out += rect(x + w * i / n, y, w / n + 0.4, 9, colourOf(i - rules.tool_colour_steps, rules)); }
    var under = x + w + 10 + name.length * 6 > total;         /* a narrow drawing has the words under the colours */
    return out + text(x, y + 21, left, { size: 11, fill: SOFT }) + text(x + w / 2, y + 21, middle, { size: 11, fill: SOFT, anchor: "middle" }) +
      text(x + w, y + 21, right, { size: 11, fill: SOFT, anchor: "end" }) + text(under ? x : x + w + 10, under ? y + 36 : y + 9, name, { size: 11, fill: SOFT, part: "scale" });
  }

  /* -------------------- the genes the tool marks by their predicted expression */

  /* v: {rows: [{name, side, z, own, mean, correlation}], reference, rules, width, title}: the
   * genes the tool marks, and what it compared them with. The side is the mark of the tool. */
  function ends(rows) {
    var held = rows.slice().sort(function (a, b) { return b.z - a.z || (a.name < b.name ? -1 : 1); });
    return { up: held.filter(function (r) { return r.side === "+"; }), down: held.filter(function (r) { return r.side === "-"; }).reverse() };
  }
  function expression(v) {
    var rules = v.rules, w = rules.label, both = ends(v.rows), W = v.width, columns = W < 360 ? 1 : W < 560 ? 2 : W < 760 ? 3 : 4, gap = 22, cw = (W - 8 - gap * (columns - 1)) / columns;
    var most = Math.max.apply(null, both.up.concat(both.down).map(function (r) { return Math.abs(r.z); }).concat([1])), name = Math.min(92, cw * 0.42), room = cw - name - 44, y = 14, out = "";
    [["up", w.tool_up, 1, rules.colour.tool_high], ["down", w.tool_down, -1, rules.colour.tool_low]].forEach(function (side) {
      var list = both[side[0]], high = Math.ceil(list.length / columns);
      out += text(4, y, fill(side[1], { n: list.length }), { size: 13, weight: 700, part: "heading" });
      y += lines(fill(side[1], { n: list.length }), 13.5, W);
      y += 10;
      list.forEach(function (r, i) {
        var x = 4 + Math.floor(i / high) * (cw + gap), at = y + (i % high) * 14;
        out += tag("g", { "data-gene": r.name, "data-z": r.z }, title(r.name + ": " + fill(w.tool_gene_says, { z: signed(r.z), own: known(r.own) ? n2(r.own) : "?", mean: known(r.mean) ? n2(r.mean) : "?", correlation: known(r.correlation) ? n2(r.correlation) : "?" })) +
          rect(x, at, cw, 14, "#FFFFFF", { "fill-opacity": 0 }) + text(x + name - 5, at + 11, short(r.name, name - 6, 11), { size: 11, anchor: "end", italic: true }) +
          rect(x + name, at + 2.5, Math.max(1, room * Math.abs(r.z) / most), 9, side[3], { rx: 1.5 }) +
          text(x + name + Math.max(1, room * Math.abs(r.z) / most) + 4, at + 11, signed(r.z), { size: 10.5, fill: SOFT }));
      });
      if (!list.length) { out += text(4, y + 12, w.tool_no_gene, { size: 12, fill: SOFT }); }
      y += Math.max(1, high) * 14 + 26;
    });
    out += text(4, y - 8, w.tool_expression_scale, { size: 11, fill: SOFT, part: "scale" });
    y += lines(w.tool_expression_scale, 11, W) + 16;
    out += text(4, y - 8, v.reference, { size: 11, fill: SOFT, part: "reference" });
    y += lines(v.reference, 11, W);
    return { svg: whole(W, y, v.title, out, { "data-drawing": "expression" }), drawn: { up: both.up.map(function (r) { return [r.name, r.z]; }), down: both.down.map(function (r) { return [r.name, r.z]; }) } };
  }

  /* ----------------------------------- a signature among the reference cases */

  function bytes(packed) {
    var s = typeof atob === "function" ? atob(packed) : Buffer.from(packed, "base64").toString("binary"), out = new Uint8Array(s.length), i;
    for (i = 0; i < s.length; i += 1) { out[i] = s.charCodeAt(i); }
    return out;
  }
  /* The value of a cell, from -1 to 1 of the scale, and as it is read. */
  function valueOf(unit, byte) { return byte === 255 ? null : (byte - unit.zero) / unit.scale; }
  function place(unit, value, rules) { return value === null ? null : unit.of === "share" ? value * 2 - 1 : value / rules.tool_z_span; }

  /* v: {signature, rules, width, title, cutoffs}. The cases stand from the lowest score to the
   * highest, the sample between them at its place, wide enough to be seen. cutoffs: [{about, low, high}],
   * those that stand beside the signature, drawn over the curve. */
  var DASHES = ["none", "5 3", "2 3"];
  function signature(v) {
    var s = v.signature, rules = v.rules, w = rules.label, W = v.width, cells = bytes(s.cells), n = s.n, nameW = Math.min(118, W * 0.32), own = 14, x0 = nameW, room = W - nameW - 8 - own - 4;
    var rowH = s.rows.length > 50 ? 11 : 13, size = rowH > 11 ? 11 : 10, top = 88, cw = room / n, before = x0 + s.place * cw, after = before + own + 4, H = top + s.rows.length * rowH, out = "";
    var cuts = v.cutoffs || [], all = cuts.reduce(function (a, c) { return a.concat([c.low, c.high].filter(known)); }, []);
    var low = Math.min.apply(null, [s.own, s.scores[0]].concat(all)), high = Math.max.apply(null, [s.own, s.scores[n - 1]].concat(all)), span = high - low || 1;
    function Y(score) { return 70 - (score - low) / span * 48; }
    function X(c) { return c < s.place ? x0 + (c + 0.5) * cw : after + (c - s.place + 0.5) * cw; }
    /* the scores */
    out += text(nameW - 8, Y(low) + 4, n2(low), { size: 10.5, fill: SOFT, anchor: "end" }) + text(nameW - 8, Y(high) + 4, n2(high), { size: 10.5, fill: SOFT, anchor: "end" }) + text(nameW - 8, 50, w.tool_score, { size: 11, fill: SOFT, anchor: "end" });
    out += line(x0, 72, W - 8, 72, HAIR, 1);
    out += path(s.scores.map(function (y, c) { return (c ? "L" : "M") + n1(X(c)) + " " + n1(Y(y)); }).join(""), { fill: "none", stroke: LINE, "stroke-width": 1.5, "data-part": "scores" });
    cuts.forEach(function (c, i) {
      [["low", c.low], ["high", c.high]].forEach(function (one) {
        if (known(one[1])) { out += line(x0, Y(one[1]), W - 8, Y(one[1]), rules.colour["tool_" + one[0]], 1, { "stroke-dasharray": DASHES[i % DASHES.length], "data-part": "cutoff", "data-cutoff": one[0], "data-value": one[1] }); }
      });
    });
    var right = before > x0 + room * 0.6, middle = before + 2 + own / 2;
    out += tag("circle", { cx: n1(middle), cy: n1(Y(s.own)), r: 4.5, fill: INK, stroke: "#FFFFFF", "stroke-width": 1.5, "data-part": "sample-score" });
    var place_ = fill(w.tool_sample_at, { score: n2(s.own), place: s.place, n: D.thousands(n), percentile: known(s.percentile) ? n1(s.percentile) : "?" }), lift = lines(place_, 12, W);
    var says = lift ? text(4, 13, place_, { size: 12, weight: 600, part: "sample-says" }) : text(right ? middle - 9 : middle + 9, 13, fill(w.tool_sample_at, { score: n2(s.own), place: s.place, n: D.thousands(n), percentile: known(s.percentile) ? n1(s.percentile) : "?" }), { size: 12, weight: 600, anchor: right ? "end" : "start", part: "sample-says" });
    out += line(middle, 17, middle, Math.max(17, Y(s.own) - 6), INK, 1);
    /* the cells: one path for each colour, in the units of a case and a row */
    [[0, s.place, x0], [s.place, n, after]].forEach(function (side) {
      var d = {}, r, c, k, from, held;
      if (side[1] <= side[0]) { return; }
      for (r = 0; r < s.rows.length; r += 1) {
        held = null; from = side[0];
        for (c = side[0]; c <= side[1]; c += 1) {
          k = c < side[1] ? place(s.unit, valueOf(s.unit, cells[r * n + c]), rules) : undefined;
          k = k === undefined ? undefined : k === null ? "none" : step(k, rules);
          if (k !== held) {
            if (held !== null) { d[held] = (d[held] || "") + "M" + (from - side[0]) + " " + r + "h" + (c - from); }
            held = k; from = c;
          }
        }
      }
      out += tag("g", { transform: "translate(" + n1(side[2]) + " " + n1(top + rowH / 2) + ") scale(" + (cw).toFixed(5) + " " + rowH + ")", fill: "none", "stroke-width": 1, "shape-rendering": "crispEdges", "data-part": "cells", "data-cases": side[1] - side[0] },
        Object.keys(d).map(function (key) { return path(d[key], { stroke: key === "none" ? rules.colour.tool_none : colourOf(Number(key), rules), "data-step": key }); }).join(""));
    });
    /* the names and the sample */
    s.rows.forEach(function (row, r) {
      var y = top + r * rowH, at = place(s.unit, row.own, rules);
      out += text(nameW - 20, y + rowH - 2.5, short(row.name, nameW - 24, size), { size: size, anchor: "end", italic: true }) + text(nameW - 8, y + rowH - 2.5, row.side === "+" ? "+" : "−", { size: size, anchor: "middle", fill: SOFT });
      out += tag("g", { "data-gene": row.name, "data-value": row.own }, title(row.name + ": " + (row.own === null ? w.tool_no_value : s.unit.of === "share" ? fill(w.tool_share_says, { value: n2(row.own) }) : fill(w.tool_z_says, { value: signed(row.own) }))) +
        rect(before + 2, y, own, rowH, at === null ? rules.colour.tool_none : colourOf(step(at, rules), rules)));
    });
    out += rect(before + 2, top, own, s.rows.length * rowH, "none", { stroke: INK, "stroke-width": 1.5, "data-part": "sample" });
    var span_ = rules.tool_z_span, wideScale = Math.min(180, W - x0 - 12);
    out += s.unit.of === "share" ? scale(x0, H + 14, wideScale, rules, "0", "0.5", "1", w.tool_scale_share, W) : scale(x0, H + 14, wideScale, rules, "≤ −" + span_, "0", "≥ +" + span_, w.tool_scale_z, W);
    var y = H + (W < 560 ? 70 : 54);
    out += text(x0, y, fill(w.tool_rows_say, { n: D.thousands(n) }), { size: 11, fill: SOFT });
    /* what the marks mean */
    function square(colour) { return function (x, at) { return rect(x, at - 6, 12, 12, colour, { stroke: HAIR, "stroke-width": 1 }); }; }
    var signs = meaning([[18, function (x, at) { return square(colourOf(rules.tool_colour_steps, rules))(x, at); }, (s.unit.of === "share" ? w.sig_legend_share : w.sig_legend_z).split("; ")[0]],
      [18, function (x, at) { return square(colourOf(-rules.tool_colour_steps, rules))(x, at); }, (s.unit.of === "share" ? w.sig_legend_share : w.sig_legend_z).split("; ")[1]],
      [18, square(rules.colour.tool_none), w.sig_legend_none],
      [18, function (x, at) { return rect(x, at - 6, 12, 12, "none", { stroke: INK, "stroke-width": 1.5 }); }, w.sig_legend_sample]].concat(cuts.map(function (c, i) {
        return [32, function (x, at) { return line(x, at - 3, x + 26, at - 3, rules.colour.tool_high, 1.5, { "stroke-dasharray": DASHES[i % DASHES.length] }) + line(x, at + 3, x + 26, at + 3, rules.colour.tool_low, 1.5, { "stroke-dasharray": DASHES[i % DASHES.length] }); },
          fill(w.sig_legend_cutoffs, { group: c.about ? ", " + c.about : "" }) + ": " + [c.low, c.high].filter(known).map(n2).join(" / ")];
      })), W, y + 20);
    out += tag("g", { "data-part": "legend" }, signs.svg);
    y += 20 + signs.more + 8;
    return { svg: whole(W, y + 4 + lift, v.title, says + (lift ? tag("g", { transform: "translate(0 " + lift + ")" }, out) : out), { "data-drawing": "signature", "data-signature": s.key }),
             drawn: { place: s.place, cutoffs: cuts, own: s.rows.map(function (r) { return r.own; }), cells: cells } };
  }

  /* The height of the lines after the first that words take up in a drawing of the width W. */
  function lines(words, size, W) { return 14 * (Math.ceil(words.length * size * 0.58 / (W - 8)) - 1); }

  /* What the marks mean, in as many lines as it takes: {svg, more: the height of the
   * lines after the first}. items: [[the width of the mark, mark(x, y), words]]. */
  function meaning(items, W, y) {
    var k = 4, first = y, out = "";
    items.forEach(function (i) {
      if (k > 4 && k + i[0] + i[2].length * 6.1 > W) { k = 4; y += 20; }
      out += i[1](k, y) + text(k + i[0], y + 4, i[2], { size: 11, fill: SOFT });
      k += i[0] + i[2].length * 6.1 + 14;
      y += k === 4 ? 0 : lines(i[2], 11, W - i[0]);
    });
    return { svg: out, more: y - first };
  }

  /* ------------------------------------------------------ the virtual phenotype */

  function sideColour(reads, rules) { return reads === "above" ? rules.colour.tool_high : reads === "below" ? rules.colour.tool_low : reads === "borderline" ? rules.colour.tool_between : SOFT; }

  /* v: {rows, rules, width, title}. */
  function phenotype(v) {
    var rules = v.rules, w = rules.label, W = v.width, groups = [], columns = W < 760 ? 1 : 2, gap = 30, cw = (W - 8 - gap * (columns - 1)) / columns, rowH = 20, out = "", most = 1;
    v.rows.forEach(function (r) {
      var g = groups.filter(function (x) { return x.name === r.group; })[0];
      if (!g) { g = { name: r.group, rows: [] }; groups.push(g); }
      g.rows.push(r);
      [r.own === null ? null : r.own + (r.sd || 0), r.line].concat(r.reference || []).forEach(function (x) { if (known(x)) { most = Math.max(most, x); } });
    });
    most = Math.ceil(most);
    /* what the marks mean */
    var signs = meaning([[26, function (x, y) { return rect(x, y - 4, 20, 9, GRID, { stroke: HAIR, "stroke-width": 1, rx: 2 }); }, w.tool_key_reference],
      [26, function (x, y) { return line(x + 10, y - 8, x + 10, y + 8, INK, 1.5, { "stroke-dasharray": "3 2" }); }, w.tool_key_line]].concat(["below", "borderline", "above"].map(function (s) {
        return [26, function (x, y) { return tag("circle", { cx: n1(x + 12), cy: y, r: 4.5, fill: sideColour(s, rules) }); }, w["tool_reads_" + s]];
      })), W, 13);
    out += signs.svg;
    var total = v.rows.length * rowH + groups.length * 30, ys = [0, 0], c = 0, top = 34 + signs.more, nameW = 74, saysW = 88, room = cw - nameW - saysW;
    function X(x, value) { return x + nameW + Math.max(0, value) / most * room; }
    groups.forEach(function (g) {
      var high = g.rows.length * rowH + 30;
      if (c === 0 && columns === 2 && ys[0] > 0 && ys[0] + high / 2 > total / 2) { c = 1; }
      var x = 4 + c * (cw + gap), y = top + ys[c];
      out += text(x, y + 13, g.name, { size: 12.5, weight: 700 }) + line(x, y + 19, x + cw, y + 19, HAIR, 1);
      g.rows.forEach(function (r, i) {
        var at = y + 24 + i * rowH, m = at + rowH / 2, q = r.reference, ink = sideColour(r.reads, rules), part = "";
        part += title(r.name + " (" + r.gene + "): " + (r.own === null ? w.tool_marker_none : fill(w.tool_marker_says, { value: n2(r.own), sd: known(r.sd) ? n2(r.sd) : "?" })) + (r.line === null ? "" : ", " + fill(w.tool_line_says, { value: n2(r.line) })) + ", " + w["tool_reads_" + r.reads.replace(/ /g, "_")]);
        part += rect(x, at, cw, rowH, "#FFFFFF", { "fill-opacity": 0 }) + text(x + nameW - 8, m + 4, short(r.name, nameW - 8, 12), { size: 12, anchor: "end", weight: 600 });
        if (q && q.every(known)) {
          part += line(X(x, q[0]), m, X(x, q[4]), m, HAIR, 2) + rect(X(x, q[1]), m - 4.5, X(x, q[3]) - X(x, q[1]), 9, GRID, { stroke: HAIR, "stroke-width": 1, rx: 2 }) + line(X(x, q[2]), m - 4.5, X(x, q[2]), m + 4.5, LINE, 1.5);
        }
        if (r.line !== null) { part += line(X(x, r.line), m - 8, X(x, r.line), m + 8, INK, 1.5, { "stroke-dasharray": "3 2", "data-part": "line" }); }
        if (r.own !== null) {
          if (known(r.sd)) { part += line(X(x, r.own - r.sd), m, X(x, r.own + r.sd), m, ink, 2); }
          part += tag("circle", { cx: n1(X(x, r.own)), cy: n1(m), r: 4.5, fill: ink, stroke: "#FFFFFF", "stroke-width": 1.5, "data-part": "own" });
        }
        part += text(x + cw, m + 4, w["tool_reads_" + r.reads.replace(/ /g, "_")], { size: 11, fill: r.reads === "above" || r.reads === "below" || r.reads === "borderline" ? INK : SOFT, anchor: "end" });
        out += tag("g", { "data-marker": r.name, "data-value": r.own, "data-reads": r.reads }, part);
      });
      ys[c] += high;
    });
    var H = top + Math.max(ys[0], ys[1]) + 22;
    for (c = 0; c < columns; c += 1) {
      var from = 4 + c * (cw + gap);
      [0, most / 2, most].forEach(function (t) { out += text(X(from, t), H - 8, n1(t), { size: 10.5, fill: SOFT, anchor: "middle" }); });
      out += text(from + nameW - 8, H - 8, w.tool_log2_short, { size: 10.5, fill: SOFT, anchor: "end" });
    }
    return { svg: whole(W, H, v.title, out, { "data-drawing": "phenotype" }), drawn: v.rows.map(function (r) { return [r.name, r.own, r.line]; }) };
  }

  /* --------------------------------------------------------- virtual flow plots */

  /* v: {tube, times: how many standard deviations an area reaches, rules, width, title}. The predicted value of the sample with its spread;
   * the ellipses are the middle and spread of the lineages; no cell is made up. */
  function flow(v) {
    var rules = v.rules, w = rules.label, W = v.width, columns = Math.max(2, Math.min(4, Math.floor(W / 210))), gap = 14, cw = (W - 8 - gap * (columns - 1)) / columns, box = cw - 44, high = box + 48, out = "", seen = [], drawn = [], times = v.times;
    v.tube.plots.forEach(function (p) { p.groups.forEach(function (g) { if (seen.indexOf(g[0]) < 0) { seen.push(g[0]); } }); });
    var signs = meaning([[18, function (x, y) { return tag("circle", { cx: n1(x + 7), cy: y, r: 5, fill: INK }); }, w.tool_key_sample]].concat(seen.map(function (g) {
      return [18, function (x, y) { return tag("circle", { cx: n1(x + 7), cy: y, r: 6, fill: rules.colour["tool_group_" + g] || LINE, "fill-opacity": 0.13, stroke: rules.colour["tool_group_" + g] || LINE, "stroke-width": 1.2 }); }, w["tool_group_" + g] || g];
    }), [[18, function (x, y) { return line(x, y, x + 14, y, INK, 1, { "stroke-dasharray": "3 3" }); }, w.tool_key_line]]), W, 11), top = 30 + signs.more;
    out += signs.svg;
    v.tube.plots.forEach(function (p, i) {
      var x0 = 4 + (i % columns) * (cw + gap) + 38, y0 = top + Math.floor(i / columns) * (high + 8), part = "";
      function X(t) { return x0 + (t - p.ends[0][0]) / (p.ends[0][1] - p.ends[0][0]) * box; }
      function Y(t) { return y0 + box - (t - p.ends[1][0]) / (p.ends[1][1] - p.ends[1][0]) * box; }
      function W_(t) { return t / (p.ends[0][1] - p.ends[0][0]) * box; }
      function H_(t) { return t / (p.ends[1][1] - p.ends[1][0]) * box; }
      function held(t, a, b) { return Math.max(a, Math.min(b, t)); }
      part += rect(x0, y0, box, box, "#FFFFFF", { stroke: HAIR, "stroke-width": 1 });
      p.groups.forEach(function (g) {
        var rx = W_(g[2] * times), ry = H_(g[4] * times), cx = X(g[1]), cy = Y(g[3]);
        /* an ellipse that leaves the frame is drawn as the part of it that lies inside */
        var points = [], a;
        for (a = 0; a < 64; a += 1) { points.push(n1(held(cx + rx * Math.cos(a * Math.PI / 32), x0, x0 + box)) + "," + n1(held(cy + ry * Math.sin(a * Math.PI / 32), y0, y0 + box))); }
        part += tag("polygon", { points: points.join(" "), fill: rules.colour["tool_group_" + g[0]] || LINE, "fill-opacity": 0.13, stroke: rules.colour["tool_group_" + g[0]] || LINE, "stroke-width": 1.2, "data-group": g[0] });
      });
      if (p.line[0] !== null) { part += line(held(X(p.line[0]), x0, x0 + box), y0, held(X(p.line[0]), x0, x0 + box), y0 + box, INK, 1, { "stroke-dasharray": "3 3", "data-part": "line" }); }
      if (p.line[1] !== null) { part += line(x0, held(Y(p.line[1]), y0, y0 + box), x0 + box, held(Y(p.line[1]), y0, y0 + box), INK, 1, { "stroke-dasharray": "3 3", "data-part": "line" }); }
      var x = held(X(p.own[0]), x0, x0 + box), y = held(Y(p.own[1]), y0, y0 + box);
      if (known(p.sd[0])) { part += line(held(x - W_(p.sd[0]), x0, x0 + box), y, held(x + W_(p.sd[0]), x0, x0 + box), y, INK, 1.5); }
      if (known(p.sd[1])) { part += line(x, held(y - H_(p.sd[1]), y0, y0 + box), x, held(y + H_(p.sd[1]), y0, y0 + box), INK, 1.5); }
      part += tag("circle", { cx: n1(x), cy: n1(y), r: 5, fill: INK, stroke: "#FFFFFF", "stroke-width": 1.5, "data-part": "own" });
      [0, 5, 10].forEach(function (t) {
        if (t <= p.ends[0][1]) { part += text(X(t), y0 + box + 13, String(t), { size: 10, fill: SOFT, anchor: "middle" }); }
        if (t <= p.ends[1][1]) { part += text(x0 - 4, Y(t) + 3.5, String(t), { size: 10, fill: SOFT, anchor: "end" }); }
      });
      part += text(x0 + box / 2, y0 + box + 28, p.x + (p.not_for_lineage[0] ? " *" : ""), { size: 12, weight: 600, anchor: "middle" });
      part += tag("g", { transform: "translate(" + n1(x0 - 24) + " " + n1(y0 + box / 2) + ") rotate(-90)" }, text(0, 0, p.y + (p.not_for_lineage[1] ? " *" : ""), { size: 12, weight: 600, anchor: "middle" }));
      out += tag("g", { "data-plot": p.x + "|" + p.y, "data-x": p.own[0], "data-y": p.own[1] }, title(fill(w.tool_plot_says, { x: p.x, vx: n2(p.own[0]), y: p.y, vy: n2(p.own[1]) })) + part);
      drawn.push([p.x, p.y, p.own[0], p.own[1]]);
    });
    var H = top + Math.ceil(v.tube.plots.length / columns) * (high + 8);
    if (v.tube.plots.some(function (p) { return p.not_for_lineage[0] || p.not_for_lineage[1]; })) { out += text(4, H + 6, w.tool_star, { size: 11, fill: SOFT, part: "star" }); H += 14; }
    return { svg: whole(W, H, v.title, out, { "data-drawing": "flow", "data-tube": v.tube.id }), drawn: drawn };
  }

  /* --------------------------------------------------------- the reference map */

  /* v: {plane, rules, width, title}. A plane can have an area (strip), and its sample an
   * interval on each axis (spread) and an open mark, where its place is uncertain. */
  function map(v) {
    var p = v.plane, w = v.rules.label, W = v.width, under = W < 560, side = 222, bw = W - 40 - (under ? 12 : side), high = Math.min(bw * 0.72, 520), x0 = 40, y0 = 8, out = "", n = 0;
    function X(t) { return x0 + (t - p.ends[0][0]) / (p.ends[0][1] - p.ends[0][0]) * bw; }
    function Y(t) { return y0 + high - (t - p.ends[1][0]) / (p.ends[1][1] - p.ends[1][0]) * high; }
    function inside(q) { return q[0] >= p.ends[0][0] && q[0] <= p.ends[0][1] && q[1] >= p.ends[1][0] && q[1] <= p.ends[1][1]; }
    /* the area of a group: turned in the units of the map, then drawn; what leaves the frame is held at its edge */
    function around(e) {
      var turn = e[4] * Math.PI / 180, c = Math.cos(turn), s = Math.sin(turn), list = [], k, u, v_;
      for (k = 0; k < 72; k += 1) {
        u = e[2] * Math.cos(k * Math.PI / 36); v_ = e[3] * Math.sin(k * Math.PI / 36);
        list.push([Math.max(p.ends[0][0], Math.min(p.ends[0][1], e[0] + u * c - v_ * s)), Math.max(p.ends[1][0], Math.min(p.ends[1][1], e[1] + u * s + v_ * c))]);
      }
      return list;
    }
    out += rect(x0, y0, bw, high, "#FFFFFF", { stroke: HAIR, "stroke-width": 1 });
    function ticks(ends) {
      var by = ends[1] - ends[0] > 4 ? 2 : ends[1] - ends[0] > 1.2 ? 0.5 : 0.2, list = [], k;
      for (k = Math.ceil(ends[0] / by - 1e-9); k * by <= ends[1] + 1e-9; k += 1) { list.push(Math.round(k * by * 10) / 10); }
      return list;
    }
    ticks(p.ends[0]).forEach(function (i) { out += line(X(i), y0, X(i), y0 + high, GRID, 1) + text(X(i), y0 + high + 14, String(i), { size: 10.5, fill: SOFT, anchor: "middle" }); });
    ticks(p.ends[1]).forEach(function (i) { out += line(x0, Y(i), x0 + bw, Y(i), GRID, 1) + text(x0 - 5, Y(i) + 4, String(i), { size: 10.5, fill: SOFT, anchor: "end" }); });
    if (p.strip) { out += rect(X(p.strip.x[0]), Y(p.strip.y[1]), X(p.strip.x[1]) - X(p.strip.x[0]), Y(p.strip.y[0]) - Y(p.strip.y[1]), p.strip.colour, { "fill-opacity": 0.2, "data-part": "strip" }); }
    p.groups.forEach(function (g) {
      var points = g.points.filter(inside), d = "";
      n += g.points.length - points.length;
      if (g.ring) { out += tag("polygon", { points: around(g.ring).map(function (q) { return n1(X(q[0])) + "," + n1(Y(q[1])); }).join(" "), "data-ring": g.name, fill: g.colour, "fill-opacity": 0.07, stroke: g.colour, "stroke-opacity": 0.6, "stroke-width": 1 }); }
      points.forEach(function (q) { d += "M" + n1(X(q[0])) + " " + n1(Y(q[1])) + "h0"; });
      if (d) { out += path(d, { fill: "none", stroke: g.colour, "stroke-opacity": 0.6, "stroke-width": 4, "stroke-linecap": "round", "data-group": g.name, "data-cases": points.length }); }
    });
    var own = [Math.max(p.ends[0][0], Math.min(p.ends[0][1], p.own[0])), Math.max(p.ends[1][0], Math.min(p.ends[1][1], p.own[1]))], x = X(own[0]), y = Y(own[1]);
    function held(q, k) { return Math.max(p.ends[k][0], Math.min(p.ends[k][1], q)); }
    var reach = (p.spread && p.spread[0] ? line(X(held(p.own[0] - p.spread[0], 0)), y, X(held(p.own[0] + p.spread[0], 0)), y, INK, 1.5) : "") + (p.spread && p.spread[1] ? line(x, Y(held(p.own[1] - p.spread[1], 1)), x, Y(held(p.own[1] + p.spread[1], 1)), INK, 1.5) : "");
    out += reach + (p.open ? tag("g", { "data-part": "own", "data-x": p.own[0], "data-y": p.own[1], "data-open": "yes" }, title(w.tool_open_mark) + tag("circle", { cx: n1(x), cy: n1(y), r: 7, fill: "#FFFFFF", stroke: INK, "stroke-width": 2.5 }) +
      text(x + (x > x0 + bw - 110 ? -12 : 12), y < y0 + 24 ? y + 18 : y - 9, w.tool_open_mark, { size: 12, weight: 700, anchor: x > x0 + bw - 110 ? "end" : "start", part: "open" })) : "");
    out += p.open ? "" : tag("g", { "data-part": "own", "data-x": p.own[0], "data-y": p.own[1] }, title(fill(w.tool_plot_says, { x: "1", vx: n2(p.own[0]), y: "2", vy: n2(p.own[1]) })) +
      tag("circle", { cx: n1(x), cy: n1(y), r: 11, fill: "none", stroke: INK, "stroke-width": 2 }) + tag("circle", { cx: n1(x), cy: n1(y), r: 5, fill: INK, stroke: "#FFFFFF", "stroke-width": 1.5 }));
    out += text(x0 + bw / 2, y0 + high + 32, p.x, { size: 11.5, anchor: "middle" }) + tag("g", { transform: "translate(12 " + n1(y0 + high / 2) + ") rotate(-90)" }, text(0, 0, p.y, { size: 11.5, anchor: "middle" }));
    var kx = under ? x0 : x0 + bw + 16, ky = under ? y0 + high + 54 : y0 + 12;
    out += tag("circle", p.open ? { cx: n1(kx + 6), cy: n1(ky - 4), r: 4.5, fill: "#FFFFFF", stroke: INK, "stroke-width": 2 } : { cx: n1(kx + 6), cy: n1(ky - 4), r: 5, fill: INK }) + text(kx + 18, ky, w.tool_key_sample, { size: 12, weight: 600 });
    if (p.strip) { ky += 20; out += rect(kx, ky - 10, 12, 12, p.strip.colour, { "fill-opacity": 0.3 }) + text(kx + 18, ky, p.strip.label, { size: 12 }); }
    p.groups.forEach(function (g) {
      ky += 20;
      out += tag("circle", { cx: n1(kx + 6), cy: n1(ky - 4), r: 4.5, fill: g.colour, "fill-opacity": 0.75 }) + tag("g", {}, title(g.about) + text(kx + 18, ky, short(g.name, side - 60, 12) + " (" + g.points.length + ")", { size: 12 }));
    });
    if (n) { out += text(kx, ky + 24, fill(w.tool_map_outside, { n: n }), { size: 10.5, fill: SOFT }); }
    return { svg: whole(W, under ? ky + (n ? 34 : 12) : y0 + high + 40, v.title, out, { "data-drawing": "map", "data-plane": p.id }), drawn: { own: p.own, groups: p.groups.map(function (g) { return [g.name, g.points.length]; }) } };
  }

  /* ------------------------------------------------- the populations of the marrow */

  /* Words under a drawing, in as many lines as its width needs: {svg, high}. */
  function under(x, y, words, W, o) {
    var size = (o || {}).size || 11, most = Math.max(12, Math.floor((W - x - 4) / (size * 0.54))), held = [""];
    String(words).split(" ").forEach(function (word) {
      var last = held[held.length - 1];
      if (last && last.length + word.length + 1 > most) { held.push(word); } else { held[held.length - 1] = last ? last + " " + word : word; }
    });
    return { svg: held.map(function (l, i) { return text(x, y + i * (size + 4), l, Object.assign({ size: size, fill: SOFT }, o || {})); }).join(""), high: held.length * (size + 4) };
  }

  /* v: {rows: [{line, label, part_of, share, lower_95, upper_95, word, few, reads}], reads, note,
   * rules, width, title}. The shares are whole per cents, as the tool rounds them. */
  function populations(v) {
    var rules = v.rules, w = rules.label, W = v.width, small = W < 500, nameW = Math.min(230, W * (small ? 0.42 : 0.3)), says = small ? 100 : 118, wordW = small ? 0 : Math.min(290, W * 0.3), room = W - nameW - says - wordW - 8, y = 26, out = "", most = 0;
    v.rows.forEach(function (r) { [r.share, r.upper_95].forEach(function (x) { if (known(x)) { most = Math.max(most, x); } }); });
    var tick = most > 50 ? 20 : most > 20 ? 10 : 5, t, rowH = small && v.rows.some(function (r) { return r.word || r.few; }) ? 34 : 22, H = y + v.rows.length * rowH;
    most = Math.max(tick, Math.min(100, Math.ceil(most / tick) * tick));
    if (room / (most / tick) < 30) { tick = most; }
    function X(x) { return nameW + x / most * room; }
    for (t = 0; t <= most; t += tick) { out += line(X(t), y - 6, X(t), H, GRID, 1) + text(X(t), 13, t + "%", { size: 10.5, fill: SOFT, anchor: "middle" }); }
    v.rows.forEach(function (r) {
      var m = y + 9, whole_ = known(r.share) ? fill(w.tool_population_says, { share: r.share, low: known(r.lower_95) ? r.lower_95 : "?", high: known(r.upper_95) ? r.upper_95 : "?" }) : w.tool_no_value, word = r.few ? w.tool_marrow_line_few : r.word || "";
      var part = title(r.label + ": " + whole_ + (word ? ", " + word : "") + (r.reads !== v.reads ? ", " + fill(w.tool_marrow_reads, { n: D.thousands(r.reads) }) : ""));
      part += rect(0, y - 2, W, rowH, "#FFFFFF", { "fill-opacity": 0 }) + text(4 + (r.part_of ? 16 : 0), m + 4, short(r.label, nameW - 10 - (r.part_of ? 16 : 0), 12.5), { size: r.part_of ? 12 : 12.5, weight: r.part_of ? null : 600, fill: r.part_of ? SOFT : INK });
      if (known(r.share)) {
        part += rect(X(0), m - (r.part_of ? 4 : 5.5), Math.max(1, X(r.share) - X(0)), r.part_of ? 8 : 11, rules.colour[r.part_of ? "tool_population_part" : "tool_population"], { rx: 1.5 });
        if (known(r.lower_95) && known(r.upper_95)) { part += line(X(r.lower_95), m, X(r.upper_95), m, INK, 1.5, { "data-part": "range" }) + line(X(r.lower_95), m - 3, X(r.lower_95), m + 3, INK, 1.5) + line(X(r.upper_95), m - 3, X(r.upper_95), m + 3, INK, 1.5); }
        part += text(nameW + room + 12, m + 4, r.share + "%", { size: 12.5, weight: 600 }) + text(nameW + room + 50, m + 4, known(r.lower_95) && known(r.upper_95) ? fill(w.tool_population_range, { low: r.lower_95, high: r.upper_95 }) : "", { size: 11, fill: SOFT });
      }
      if (word) { part += small ? text(nameW, m + 17, short(word, W - nameW - 4, 11), { size: 11, part: "word" }) : text(nameW + room + says, m + 4, short(word, wordW, 11.5), { size: 11.5, part: "word" }); }
      out += tag("g", { "data-population": r.line, "data-share": r.share, "data-low": r.lower_95, "data-high": r.upper_95, "data-word": word || null }, part);
      y += rowH;
    });
    y = H + 16;
    [[w.tool_population_scale, "scale"], [fill(w.tool_marrow_reads, { n: D.thousands(v.reads) }) + ". " + w.tool_not_blast, "not-blast"], [v.note, "note"]].forEach(function (said) {
      if (!said[0]) { return; }
      var part = under(4, y, said[0], W, { part: said[1], fill: said[1] === "not-blast" ? INK : SOFT });
      out += part.svg; y += part.high + 2;
    });
    return { svg: whole(W, y - 6, v.title, out, { "data-drawing": "populations" }), drawn: v.rows.map(function (r) { return [r.line, r.share, r.lower_95, r.upper_95, r.word]; }) };
  }

  var api = { expression: expression, signature: signature, phenotype: phenotype, flow: flow, map: map, populations: populations, marrow_map: map, ends: ends, step: step, colourOf: colourOf };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; }
  root.ReportToolPictures = api;
})(typeof window === "undefined" ? globalThis : window);
