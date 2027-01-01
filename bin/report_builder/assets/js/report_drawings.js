/* report_drawings.js
 *
 * The drawings of a case report as vector graphics: the genome, a
 * chromosome, a gene exon by exon, a stretch at true scale, a rearrangement,
 * and the circle of the genome. Every function takes values and gives the
 * text of an svg element with the places it was drawn at; it reads no page
 * and asks nobody, so the same values give the same drawing on the screen,
 * in the final report and in a test.
 *
 * Colours, limits and words come with the values (assets/
 * report_drawing_rules.tsv); nothing here names a gene, a caller or a
 * sample. A place of one reference is never put on an axis of the other: a
 * function that needs both takes the share of the arm.
 *
 * What can be clicked carries data-go (what it opens: chrom:NAME, gene:NAME,
 * event:KEY, exon:N); the page listens for it. A title inside a mark is what
 * the reader sees when the pointer rests on it.
 */
(function (root) {
  "use strict";

  var FONT = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif";
  var INK = "#17212B", SOFT = "#5B6773", LINE = "#8A96A2", GRID = "#E1E6EA", HAIR = "#C3CBD3";

  function esc(text) {
    return String(text === undefined || text === null ? "" : text)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function n1(x) { return String(Math.round(x * 10) / 10); }
  function n2(x) { return String(Math.round(x * 100) / 100); }
  function attrs(o) {
    return Object.keys(o || {}).map(function (k) {
      return o[k] === null || o[k] === undefined || o[k] === false ? "" : " " + k + '="' + esc(o[k]) + '"';
    }).join("");
  }
  function tag(name, o, inner) { return "<" + name + attrs(o) + (inner === undefined ? "/>" : ">" + inner + "</" + name + ">"); }
  function title(text) { return text ? "<title>" + esc(text) + "</title>" : ""; }
  function text(x, y, words, o) {
    o = o || {};
    return "<text" + attrs({ x: n1(x), y: n1(y), "font-size": o.size || 12, fill: o.fill || INK, "text-anchor": o.anchor,
      "font-weight": o.weight, "font-style": o.italic ? "italic" : null, "data-part": o.part }) + ">" + esc(words) + "</text>";
  }
  function rect(x, y, w, h, fill, o) {
    o = o || {};
    var a = { x: n1(x), y: n1(y), width: n1(Math.max(0, w)), height: n1(Math.max(0, h)), fill: fill };
    Object.keys(o).forEach(function (k) { if (k !== "title") { a[k] = o[k]; } });
    return o.title ? tag("rect", a, title(o.title)) : tag("rect", a);
  }
  function line(x0, y0, x1, y1, stroke, width, o) {
    return tag("line", Object.assign({ x1: n1(x0), y1: n1(y0), x2: n1(x1), y2: n1(y1), stroke: stroke, "stroke-width": width || 1 }, o || {}));
  }
  function path(d, o) { return tag("path", Object.assign({ d: d }, o || {})); }

  function thousands(x) { return String(Math.round(x)).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  /* A length in the unit a reader expects. */
  function bases(x) {
    var a = Math.abs(x);
    return a >= 1e6 ? n2(x / 1e6) + " Mb" : a >= 1e4 ? n1(x / 1e3) + " kb" : thousands(x) + (a === 1 ? " base" : " bases");
  }
  function filled(words, values) {
    return String(words === undefined ? "" : words).replace(/\{([a-z0-9_]+)\}/g, function (all, k) {
      return values && values[k] !== undefined ? String(values[k]) : all;
    });
  }
  function bare(chrom) { return String(chrom).replace(/^chr/, ""); }
  function median(list) {
    var a = list.filter(function (x) { return x !== null && x !== undefined && !isNaN(x); }).sort(function (x, y) { return x - y; });
    if (!a.length) { return null; }
    var m = a.length >> 1;
    return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
  }
  function niceStep(span, about) {
    var raw = span / Math.max(1, about), power = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), part = raw / power;
    return (part < 1.5 ? 1 : part < 3.5 ? 2 : part < 7.5 ? 5 : 10) * power;
  }
  /* The width of a text in px, near enough to keep names apart. */
  function wide(words, size) { return String(words).length * (size || 12) * 0.56; }

  /* A drawing of copy number for which the report holds none (v.no_copies) says so on its outermost
   * element, data-copy-number="none": the final report does not print it (report_sheet.js, final_sheet.py). */
  function noCopies(v, o) { return Object.assign(o, { "data-copy-number": v.no_copies ? "none" : null }); }

  function whole(width, height, label, inner, o) {
    return tag("svg", Object.assign({ "class": "dr", viewBox: "0 0 " + n1(width) + " " + n1(height), role: "img", "aria-label": label,
      "data-width": n1(width), "data-height": n1(height), "font-family": FONT }, o || {}), inner);
  }

  /* Places a share of an arm on the axis of a chromosome of the other
   * reference, or gives the share of a place. */
  function shareOf(chrom, position) {
    var c = chrom.centromere;
    if (position <= c[0]) { return { arm: "p", share: c[0] ? position / c[0] : 0 }; }
    if (position >= c[1]) { return { arm: "q", share: (position - c[1]) / Math.max(1, chrom.length - c[1]) }; }
    return { arm: "c", share: (position - c[0]) / Math.max(1, c[1] - c[0]) };
  }
  function atShare(chrom, s) {
    var c = chrom.centromere;
    return s.arm === "p" ? s.share * c[0] : s.arm === "q" ? c[1] + s.share * (chrom.length - c[1]) : c[0] + s.share * (c[1] - c[0]);
  }

  /* ------------------------------------------------------------ tracks */

  /* A scale at the left of a track, with a line across at each step. */
  function scale(x0, x1, top, bottom, low, high, marks, zero) {
    var out = "";
    marks.forEach(function (v) {
      var y = bottom - (v - low) / (high - low) * (bottom - top);
      out += line(x0, y, x1, y, v === zero ? HAIR : GRID, 1) + text(x0 - 8, y + 4, String(v), { size: 11, fill: SOFT, anchor: "end" });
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
  function yOf(value, low, high, top, bottom) { return bottom - (Math.min(high, Math.max(low, value)) - low) / (high - low) * (bottom - top); }

  /* Many small marks as one path: marks that fall on one half of a point are
   * drawn once. */
  function marks(points, width, colour, o) {
    var seen = Object.create(null), d = "";
    points.forEach(function (p) {
      var x = Math.round(p[0] * 2) / 2, y = Math.round(p[1] * 2) / 2, w = Math.max(width, Math.round((p[2] || 0) * 2) / 2), key = x + "," + y + "," + w;
      if (seen[key]) { return; }
      seen[key] = 1;
      d += "M" + x + " " + y + "h" + w;
    });
    return d ? path(d, Object.assign({ stroke: colour, "stroke-width": width, fill: "none" }, o || {})) : "";
  }

  /* The name of a track, inside it at the left, on the white of the page. */
  function named(x, y, words) {
    return rect(x - 2, y - 10, wide(words, 11) + 6, 13, "#FFFFFF", { opacity: 0.85 }) + text(x, y, words, { size: 11, fill: SOFT, part: "track" });
  }

  /* ------------------------------------------------------------ copies */

  /* The colour of a number of copies under the chosen hypothesis: `which` is copies
   * (a dot), ink (words) or tint (the ground of a button). Null: not settled. Two
   * copies of one parent have a colour of their own where `allelic` is asked. */
  function copyKey(c, allelic) {
    if (!c || c.n === null || c.n === undefined || isNaN(c.n)) { return "not settled"; }
    return allelic && c.one_parent ? "one parent" : String(Math.min(6, Math.max(0, Math.round(c.n))));
  }
  function copyColour(rules, c, which, allelic) {
    var held = rules[which || "copies"], k = copyKey(c, allelic);
    return held[k] || (which === "ink" ? INK : which === "tint" ? "#FFFFFF" : held["not settled"]);
  }

  /* Dots of one track: gathered by colour, each colour one path; a dot that is not
   * settled is hollow. Dots that fall on one half of a point are drawn once. */
  function dotTrack(rules) {
    var held = {}, seen = Object.create(null), all = Object.create(null), edge = {}, n = 0;
    return {
      /* A dot whose value lies outside the axis: a small arrow at the edge, -1 below, 1 above. */
      beyond: function (c, x, y, side) {
        var k = copyKey(c), a = Math.round(x * 2) / 2, of = edge[k] = edge[k] || { at: {}, n: 0 };
        of.at[a + "," + side] = [a, y, side]; of.n++; n++;
      },
      outside: function () { return n; },
      add: function (c, x, y, allelic) {
        var k = copyKey(c, allelic), a = Math.round(x * 2) / 2, b = Math.round(y * 2) / 2, id = k + a + "," + b;
        all[k] = (all[k] || 0) + 1;
        if (seen[id]) { return; }
        seen[id] = 1; (held[k] = held[k] || []).push([a, b]);
      },
      svg: function (width, name) {
        return ["2", "not settled", "one parent", "0", "1", "3", "4", "5", "6"].filter(function (k) { return held[k]; }).map(function (k) {
          var usual = k === "2", w = usual ? width : width * 1.3, colour = rules.copies[k], d = "";
          if (k === "not settled") {
            var r = Math.max(1.2, w * 0.45);
            held[k].forEach(function (p) { d += "M" + n1(p[0] - r) + " " + p[1] + "a" + n1(r) + " " + n1(r) + " 0 1 0 " + n1(2 * r) + " 0a" + n1(r) + " " + n1(r) + " 0 1 0 " + n1(-2 * r) + " 0"; });
            return path(d, { fill: "#FFFFFF", stroke: colour, "stroke-width": n1(Math.max(0.7, r * 0.4)), "data-marks": name, "data-copies": k, "data-n": all[k] });
          }
          held[k].forEach(function (p) { d += "M" + p[0] + " " + p[1] + "h.01"; });
          return path(d, { stroke: colour, "stroke-opacity": usual ? 0.6 : 0.9, "stroke-width": n1(w), "stroke-linecap": "round", fill: "none", "data-marks": name, "data-copies": k, "data-n": all[k] });
        }).join("") + Object.keys(edge).map(function (k) {
          var d = Object.keys(edge[k].at).map(function (i) { var p = edge[k].at[i]; return "M" + n1(p[0] - 3.5) + " " + n1(p[1] - p[2]) + "h7l-3.5 " + (p[2] > 0 ? -6 : 6) + "z"; }).join("");
          return tag("path", { d: d, fill: k === "not settled" ? "#FFFFFF" : rules.copies[k], stroke: rules.copies[k], "stroke-width": 0.8, "data-outside": name, "data-copies": k, "data-n": edge[k].n }, title(rules.label.outside_mark));
        }).join("");
      }
    };
  }

  /* A dot of the depth: at its height, or as an arrow at the edge of the axis. */
  function depthDot(track, axis, p, x, Y) {
    if (p.value < axis.low) { track.beyond(p.copies, x, Y(axis.low), -1); }
    else if (p.value > axis.high) { track.beyond(p.copies, x, Y(axis.high), 1); }
    else { track.add(p.copies, x, Y(p.value)); }
  }

  /* The lines at which one to four copies lie under the hypothesis. */
  function copyLevels(v, x0, x1, Y, size, low, high) {
    var last = null;
    return [2, 1, 3, 4].map(function (n) {
      var at = v.levelOf ? v.levelOf(n) : null;
      if (at === null || at < (low === undefined ? v.rules.depth_low : low) || at > (high === undefined ? v.rules.depth_high : high)) { return ""; }
      var y = Y(at), room = last === null || last.every(function (o) { return Math.abs(o - y) >= 10; });
      if (room) { last = (last || []).concat([y]); }
      return line(x0, y, x1, y, v.rules.level[String(n)], 1, { "stroke-dasharray": "5 4", "data-level-line": n }) + (room ? text(x1 + 5, y + 4, n + "n", { size: size || 11.5, fill: SOFT }) : "");
    }).join("");
  }

  /* The level the hypothesis gives each segment, dark over the dots: in the depth,
   * and in the allele share on both sides of one half. */
  function segmentLines(list, X, depthY, shareY) {
    var d = "";
    list.forEach(function (s) {
      var x0 = X(s.chrom, s.start), x1 = Math.max(x0 + 3, X(s.chrom, s.end));
      if (s.depth !== null && !isNaN(s.depth)) { d += "M" + n1(x0) + " " + n1(depthY(s.depth)) + "H" + n1(x1); }
      if (shareY && s.share !== null && !isNaN(s.share) && s.copies && s.copies.n !== 0) {
        (Math.abs(s.share - 0.5) < 0.01 ? [0.5] : [s.share, 1 - s.share]).forEach(function (b) { d += "M" + n1(x0) + " " + n1(shareY(b)) + "H" + n1(x1); });
      }
    });
    return path(d, { stroke: "#0F172A", "stroke-width": 2.4, fill: "none", "data-lines": "predicted", "data-segments": list.length });
  }

  /* What each colour means, in as many lines as it takes up to `right`: {svg, more: the height of the lines after the first}. */
  function copyKeyLine(rules, x, y, size, right) {
    var out = "", at = x, first = y;
    [["0", 0], ["1", 1], ["2", 2], ["3", 3], ["4", 4], ["5", 5], ["6", 6], ["one parent", null], ["not settled", null]].forEach(function (k) {
      var words = rules.label["copies_" + k[0].replace(" ", "_")];
      if (at > x && at + 13 + wide(words, size) > right) { at = x; y += size + 5; }
      out += tag("circle", k[0] === "not settled" ? { cx: n1(at + 4), cy: n1(y), r: 3.8, fill: "#FFFFFF", stroke: rules.copies[k[0]], "stroke-width": 1.5 } : { cx: n1(at + 4), cy: n1(y), r: 4.3, fill: rules.copies[k[0]] }) +
        text(at + 13, y + 4, words, { size: size, fill: "#33414E", part: "key" });
      at += 24 + wide(words, size) * 1.04;
    });
    return { svg: tag("g", { "data-key-line": "copies" }, out), more: y - first };
  }

  /* A name on the plot, on a white edge that keeps it apart from the dots. */
  function halo(x, y, inner, o) {
    return "<text" + attrs({ x: n1(x), y: n1(y), "font-size": o.size, "font-weight": 700, fill: o.fill, "text-anchor": o.anchor || "middle", stroke: "#FFFFFF", "stroke-width": 3.6, "paint-order": "stroke",
      "stroke-linejoin": "round", "data-part": o.part }) + ">" + inner + "</text>";
  }

  /* ------------------------------------------------------------ genome */

  /* v: {chroms, rules, width, title, key (of the hypothesis), depth: [{chrom, start,
   * end, value}] (one dot each), copiesAt(chrom, place) -> {n, one_parent, expected},
   * levelOf(copies) -> log2, segments: [{chrom, start, end, depth, share, copies}],
   * sites (the grid of the builder), changes: [{name, chrom, start, end, copies,
   * genes}], arcs: [{key, name, short, a: {chrom, arm, share}, b}], chosen (a
   * chromosome), low (a lower drawing), print} */
  function genome(v) {
    var W = v.width || 1340, left = 58, right = W - 30, rules = v.rules, k = v.low ? 0.74 : 0.9;
    var total = v.chroms.reduce(function (s, c) { return s + c.length; }, 0), perBase = (right - left) / total, at = Object.create(null), x = left;
    v.chroms.forEach(function (c) { at[c.name] = { x: x, c: c }; x += c.length * perBase; });
    function X(chrom, place) { return at[chrom].x + place * perBase; }
    var arcs = (v.arcs || []).filter(function (a) { return at[a.a.chrom] && at[a.b.chrom]; });
    var out = "", y = 4, arcTop = 40, lanes = [], named_ = arcs.length && (v.print || arcs.length <= rules.arc_names);
    /* the names of the arcs stand over them, on as many lines as keep them apart */
    if (named_) {
      arcs.forEach(function (a) {
        var half = wide(a.short, 11) / 2 + 5, m = (X(a.a.chrom, atShare(at[a.a.chrom].c, a.a)) + X(a.b.chrom, atShare(at[a.b.chrom].c, a.b))) / 2, row = 0;
        m = Math.min(right - half, Math.max(left + half, m));
        while ((lanes[row] || []).some(function (o) { return Math.abs(o[0] - m) < o[1] + half; })) { row++; }
        (lanes[row] = lanes[row] || []).push([m, half]);
        a.nameAt = [m, row];
      });
      y += lanes.length * 13;
    }
    if (arcs.length) {
      var base = y + arcTop;
      if (named_) { arcs.forEach(function (a) { out += tag("g", { "data-go": "event:" + a.key, "class": "dr-go" }, text(a.nameAt[0], 13 + a.nameAt[1] * 13, a.short, { size: 11, anchor: "middle", weight: 600, fill: rules.colour.event, part: "arc-name" })); }); }
      arcs.forEach(function (a) {
        var xa = X(a.a.chrom, atShare(at[a.a.chrom].c, a.a)), xb = X(a.b.chrom, atShare(at[a.b.chrom].c, a.b));
        var lift = Math.min(arcTop * 1.25, 14 + Math.abs(xb - xa) / 9), d = "M" + n1(xa) + " " + n1(base) + "Q" + n1((xa + xb) / 2) + " " + n1(base - lift * 1.6) + " " + n1(xb) + " " + n1(base);
        out += tag("g", { "data-go": "event:" + a.key, "class": "dr-go" }, title(a.name + ". " + rules.label.placed_by_share) +
          path(d, { fill: "none", stroke: rules.colour.event, "stroke-width": 1.8, "data-arc": a.key }) + path(d, { fill: "none", stroke: "transparent", "stroke-width": 9 }));
      });
      y = base + 4;
    }
    var top = y + 2, step = 54 * k, zero = top + 20 + (rules.depth_high) * step, floor = zero - rules.depth_low * step, shareTop = floor + 14, shareEnd = shareTop + 104 * k;
    function depthY(value) { return zero - Math.max(rules.depth_low, Math.min(rules.depth_high, value)) * step; }
    function shareY(value) { return shareEnd - 4 - value * (shareEnd - shareTop - 8); }
    var bottom = shareEnd + 2;
    v.chroms.forEach(function (c, i) {
      var a = at[c.name].x, w = c.length * perBase;
      if (v.chosen === c.name) { out += rect(a, top, w, bottom - top, "#E3EDF8"); } else if (i % 2) { out += rect(a, top, w, bottom - top, "#F6F8FA"); }
      if (i) { out += line(a, top, a, bottom, "#D5DADF", 1); }
    });
    out += rect(left, top, right - left, bottom - top, "none", { stroke: "#64748B", "stroke-width": 1 }) + line(left, floor + 7, right, floor + 7, "#64748B", 1);
    out += copyLevels(v, left, right, depthY) + line(left, shareY(0.5), right, shareY(0.5), SOFT, 1, { "stroke-dasharray": "5 4", opacity: 0.6 });
    var depth = dotTrack(rules), share = dotTrack(rules), most = {};
    (v.depth || []).forEach(function (b) {
      if (!at[b.chrom] || b.value === null) { return; }
      var m = (b.start + b.end) / 2, c = v.copiesAt(b.chrom, m), n = copyKey(c);
      depth.add(c, X(b.chrom, m), depthY(b.value));
      var held = most[b.chrom] = most[b.chrom] || {}; (held[n] = held[n] || { n: 0, c: c }).n++;
    });
    if (v.sites) {
      v.chroms.forEach(function (c) {
        var list = v.sites.columns[c.name] || [];
        for (var i = 0; i < list.length; i += 2) {
          var place = (list[i] + 0.5) * v.sites.step;
          share.add(v.copiesAt(c.name, place), X(c.name, place), shareY(list[i + 1] / v.sites.levels), true);
        }
      });
    }
    out += depth.svg(2.6 * (v.low ? 0.9 : 1), "depth") + share.svg(1.9, "sites") + segmentLines((v.segments || []).filter(function (s) { return at[s.chrom]; }), X, depthY, shareY);
    v.chroms.forEach(function (c) {
      var a = at[c.name].x, w = c.length * perBase, held = most[c.name], best = held ? Object.keys(held).sort(function (p, q) { return held[q].n - held[p].n; })[0] : null;
      if (best) {
        var one = held[best].c, other = one && one.expected !== null && one.n !== one.expected;
        out += text(a + w / 2, top + 14, best === "not settled" ? "?" : best, { size: w < 17 ? 10 : 12, anchor: "middle", weight: other ? 700 : null, fill: other ? copyColour(rules, one, "ink") : "#7C8894", part: "most" });
      }
      out += text(a + w / 2, bottom + 15, bare(c.name), { size: w < 17 ? 10 : 12.5, anchor: "middle", weight: v.chosen === c.name ? 700 : null, fill: "#33414E" });
      out += tag("rect", { x: n1(a), y: n1(top), width: n1(w), height: n1(bottom - top + 18), fill: "transparent", "data-go": "chrom:" + c.name, "class": "dr-go" }, title(filled(rules.label.chromosome, { name: bare(c.name) })));
    });
    out += changeNames(v, X, { left: left, right: right, top: top + 22, floor: floor, depthY: depthY, half: shareY(0.5), shareTop: shareTop });
    [1, 0, -1].forEach(function (m) { out += text(left - 6, depthY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });
    out += text(2, top + 14, rules.label.depth_short, { size: 11.5, fill: SOFT, part: "track" }) + text(2, top + 27, rules.label.log2, { size: 11.5, fill: SOFT }) + text(2, shareY(0.75) + 4, rules.label.share_short, { size: 11.5, fill: SOFT, part: "track" });
    [0, 0.5, 1].forEach(function (m) { out += text(left - 6, shareY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });
    var signs = copyKeyLine(rules, left, bottom + 32, 11.5, W);
    out += signs.svg;
    return { svg: whole(W, bottom + 42 + signs.more, v.title || "", out, noCopies(v, { "data-drawing": "genome", "data-chosen": v.key })), at: at, perBase: perBase, left: left, right: right };
  }

  /* The names of the changes, each beside its level in the colour of its copies:
   * under a loss, over a gain, over the middle of the allele track where both copies
   * are of one parent. A name takes the nearest place that is free. */
  function changeNames(v, X, f) {
    var held = [], out = "", size = 11.5;
    (v.changes || []).forEach(function (c) {
      var genes = v.print ? [] : (c.genes || []), words = c.name + (genes.length ? " " + genes.join(", ") : ""), half = wide(words, size) / 2 + 3, middle = X(c.chrom, (c.start + c.end) / 2);
      var xs = [middle, middle - half * 0.7, middle + half * 0.7, middle - half * 1.3, middle + half * 1.3].map(function (m) { return Math.min(f.right - half, Math.max(f.left + half, m)); });
      var from, way, places = [], one = c.copies && c.copies.one_parent;
      if (one) { from = f.half - 9; way = -13; } else { from = f.depthY(c.level === null || c.level === undefined ? 0 : c.level) + (c.kind === "loss" ? 19 : -11); way = c.kind === "loss" ? 14 : -14; }
      for (var i = 0; i < 9; i++) { places.push(from + way * i); }
      for (i = 1; i < 12; i++) { places.push(from - way * i); }
      var low = one ? f.shareTop + 10 : f.top + 6, high = one ? f.half + 40 : f.floor - 2, best = null;
      places.filter(function (y) { return y >= low && y <= high; }).some(function (y) {
        return xs.some(function (m) {
          var hit = held.filter(function (o) { return Math.abs(o[0] - m) < o[2] + half && Math.abs(o[1] - y) < 13; }).length;
          if (best === null || hit < best[2]) { best = [m, y, hit]; }
          return hit === 0;
        });
      });
      best = best || [xs[0], low, 0];
      held.push([best[0], best[1], half]);
      out += tag("g", { "data-go": "change:" + c.name, "class": "dr-go" }, halo(best[0], best[1], esc(c.name) + (genes.length ? tag("tspan", { "font-style": "italic", "font-weight": 600 }, esc(" " + genes.join(", "))) : ""),
        { size: size, fill: one ? v.rules.ink["one parent"] : copyColour(v.rules, c.copies, "ink"), part: "change" }));
    });
    return out;
  }

  /* -------------------------------------------------------- one chromosome */

  /* A chromosome as its bands, from x0 over `width` px. */
  function ideogram(c, rules, x0, y, height, width, o) {
    o = o || {};
    var per = width / c.length, out = "", mid = y + height / 2, left = x0, right = x0 + width, r = Math.min(height / 2, 7);
    var ca = x0 + c.centromere[0] * per, cb = x0 + c.centromere[1] * per, cm = (ca + cb) / 2;
    c.bands.forEach(function (b) {
      if (b[3] === "acen") { return; }
      out += rect(x0 + b[0] * per, y, (b[1] - b[0]) * per + 0.3, height, rules.colour["band." + b[3]] || "#FFFFFF", { title: bare(c.name) + b[2] });
    });
    out += path("M" + n1(ca) + " " + n1(y) + "L" + n1(cm) + " " + n1(mid) + "L" + n1(ca) + " " + n1(y + height) + "Z", { fill: rules.colour["band.acen"] });
    out += path("M" + n1(cb) + " " + n1(y) + "L" + n1(cm) + " " + n1(mid) + "L" + n1(cb) + " " + n1(y + height) + "Z", { fill: rules.colour["band.acen"] });
    function half(a, b, roundLeft) {
      if (b - a < 1) { return ""; }
      var q = Math.min(r, (b - a) / 2);
      return roundLeft
        ? "M" + n1(b) + " " + n1(y) + "H" + n1(a + q) + "Q" + n1(a) + " " + n1(y) + " " + n1(a) + " " + n1(mid) + "Q" + n1(a) + " " + n1(y + height) + " " + n1(a + q) + " " + n1(y + height) + "H" + n1(b)
        : "M" + n1(a) + " " + n1(y) + "H" + n1(b - q) + "Q" + n1(b) + " " + n1(y) + " " + n1(b) + " " + n1(mid) + "Q" + n1(b) + " " + n1(y + height) + " " + n1(b - q) + " " + n1(y + height) + "H" + n1(a);
    }
    out += path(half(left, ca, true) + half(cb, right, false), { fill: "none", stroke: o.stroke || SOFT, "stroke-width": o.strokeWidth || 1 });
    return out;
  }

  /* v: {chrom, rules, width, title, key, depth: [{start, end, value}] of the size of
   * bin that is chosen, small (whether they are the small ones), copiesAt, levelOf,
   * segments, sites: [{pos, share}], twoRead: [{start, end, value, low, high}],
   * regions: [{name, start, end, drivers: [{gene, state, copies}], inner: [{text,
   * copies}], call}], ends: [{key, name, place}], empty: [arm], region (the one that
   * is open)} */
  function chromosome(v) {
    var W = v.width || 1340, left = 70, right = W - 30, c = v.chrom, rules = v.rules, per = (right - left) / c.length;
    function X(chrom, place) { return left + place * per; }
    var points = (v.depth || []).filter(function (b) { return b.value !== null; }).map(function (b) { var m = (b.start + b.end) / 2; return { at: m, value: b.value, copies: v.copiesAt(c.name, m) }; });
    var axis = depthAxis(rules, points), shared = (v.sites || []).length > 0;
    var out = "", step = 50, d0 = 14, zero = d0 + 10 + axis.high * step, d1 = zero - axis.low * step + 10, s0 = d1 + 8, s1 = s0 + (shared ? 112 : 16), t0 = s1 + 10, t1 = t0 + 66;
    function depthY(value) { return zero - Math.max(axis.low, Math.min(axis.high, value)) * step; }
    function shareY(value) { return s1 - 5 - value * (s1 - s0 - 10); }
    var top = 0.05;
    (v.twoRead || []).forEach(function (b) { top = Math.max(top, b.high || b.value || 0); });
    top = Math.ceil(top * 20) / 20;
    function twoY(value) { return t1 - 4 - Math.min(top, value) / top * (t1 - t0 - 8); }
    var middle = [left + c.centromere[0] * per, left + c.centromere[1] * per];
    out += rect(middle[0], d0, middle[1] - middle[0], t1 - d0, "#F1EDE9", { title: rules.label.centromere });
    [[d0, d1]].concat(shared ? [[s0, s1]] : [], [[t0, t1]]).forEach(function (b) { out += rect(left, b[0], right - left, b[1] - b[0], "none", { stroke: "#64748B" }); });
    var lines = axisLines(axis, rules, left, right, depthY);
    out += lines.under + copyLevels(v, left, right, depthY, undefined, axis.low, axis.high) + lines.over;
    out += shared ? line(left, shareY(0.5), right, shareY(0.5), SOFT, 1, { "stroke-dasharray": "5 4", opacity: 0.6 }) : text(left + 4, s0 + 12, rules.label.no_sites_chromosome, { size: 11, fill: SOFT, part: "no-sites" });
    var depth = dotTrack(rules), share = dotTrack(rules), two = dotTrack(rules);
    points.forEach(function (p) { depthDot(depth, axis, p, X(0, p.at), depthY); });
    (v.sites || []).forEach(function (p) { share.add(v.copiesAt(c.name, p.pos), X(0, p.pos), shareY(p.share), true); });
    var bars = "";
    (v.twoRead || []).forEach(function (b) {
      var m = (b.start + b.end) / 2, a = v.copiesAt(c.name, b.start + 1), z = v.copiesAt(c.name, b.end - 1), one = copyKey(a, true) === copyKey(z, true) ? a : null;   /* a block over two levels is not settled */
      if (b.low !== null && b.high !== null) { bars += line(X(0, m), twoY(b.low), X(0, m), twoY(b.high), HAIR, 1); }
      bars += line(X(0, b.start), twoY(b.value), X(0, b.end), twoY(b.value), HAIR, 1);
      two.add(one, X(0, m), twoY(b.value), true);
    });
    out += depth.svg(v.small ? 3 : 4.6, "depth") + share.svg(2.6, "sites") + bars + two.svg(4.8, "two-read");
    out += segmentLines((v.segments || []).filter(function (s) { return s.chrom === c.name; }), X, depthY, shared ? shareY : null) + outsideNote(depth, rules, right, d0);
    (v.empty || []).forEach(function (arm) {
      var a = arm === "p" ? left : middle[1], b = arm === "p" ? middle[0] : right;
      if (b - a > 4) { out += rect(a, d0, b - a, t1 - d0, "#FFFFFF", { opacity: 0.7 }) + text((a + b) / 2, (d0 + d1) / 2 + 4, b - a > 100 ? arm + " " + rules.label.arm_not_assessed : arm, { anchor: "middle", fill: SOFT, part: "not-assessed" }); }
    });
    if (shared) { [0, 0.5, 1].forEach(function (m) { out += text(left - 6, shareY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); }); }
    [0, top].forEach(function (m) { out += text(left - 6, twoY(m) + 4, String(m), { size: 11, anchor: "end", fill: SOFT }); });
    [[rules.label.depth_short, d0 + 14], [rules.label.log2, d0 + 27]].concat(shared ? [[rules.label.share_short, shareY(0.75) + 4]] : [], [[rules.label.two_read_short, t0 + 28], [rules.label.two_read_rate, t0 + 41]]).forEach(function (w) { out += text(2, w[1], w[0], { size: 11, fill: SOFT, part: "track" }); });
    /* the stretches with one allele: a bar under the tracks, in the colour of their copies */
    var alone = v.oneAllele || [], under = alone.length ? 14 : 0;
    if (under) { out += text(2, t1 + 13, rules.label.one_allele, { size: 11, fill: SOFT, part: "track" }); }
    alone.forEach(function (s) {
      out += tag("g", { "data-one-allele": copyKey(s.copies, true) }, title(s.says) + rect(X(0, s.start), t1 + 5, Math.max(2.4, (s.end - s.start) * per), 9, copyColour(rules, s.copies, "copies", true)));
    });
    /* the ends of rearrangements in view: marked on the axis; the junction lies
     * on the other reference, so each stands at its share of the arm */
    var y = t1 + 20 + under, bar = 20;
    (v.ends || []).forEach(function (e) {
      var x = left + atShare(c, e.place) * per;
      out += tag("g", { "data-go": "event:" + e.key, "class": "dr-go", "data-end": e.key }, title(e.name + ". " + rules.label.placed_by_share) +
        line(x, d0, x, y, rules.colour.event, 1, { "stroke-dasharray": "3 3" }) + path("M" + n1(x - 6) + " " + n1(y - 13) + "h12l-6 11z", { fill: rules.colour.event }));
    });
    out += ideogram(c, rules, left, y, bar, right - left);
    /* names of the bands that have room */
    var last = -1e9, nameY = y + bar + 14;
    c.bands.forEach(function (b) {
      var m = left + (b[0] + b[1]) / 2 * per, w = wide(b[2], 10.5);
      if (b[3] === "acen" || (b[1] - b[0]) * per < w * 0.62 || m - w / 2 < last + 4) { return; }
      last = m + w / 2;
      out += text(m, nameY, b[2], { size: 10.5, fill: SOFT, anchor: "middle", part: "band" });
    });
    /* A mark for every region of the panel: a triangle and the name for a driver, a
     * coloured dot under the mark for any other change inside the region. */
    var geneY = nameY + 8, lanes = [], deep = 0;
    out += text(2, geneY + 9, rules.label.genes, { size: 11, fill: SOFT });
    (v.regions || []).forEach(function (g) {
      var x0 = left + g.start * per, w = Math.max(2.4, (g.end - g.start) * per), m = x0 + w / 2, said = g.name.split(",").join(", ") + (g.call ? ": " + g.call : ""), inner = (g.inner || []).map(function (i) { return i.text; });
      if (v.region === g.name) { out += line(m, d0, m, geneY, "#1B5A9E", 1, { "stroke-dasharray": "2 3" }); }
      var marks_ = "", names = g.drivers || [];
      if (names.length) {
        var f = names[0], colour = copyColour(rules, f.copies, "ink"), words = names.map(function (n) { return n.gene; }).join(", "), half = wide(words, 11.5) / 2 + 4, lane = 0;
        marks_ = path(f.state === "loss" ? "M" + n1(m - 5) + " " + n1(geneY) + "h10l-5 9z" : "M" + n1(m - 5) + " " + n1(geneY + 9) + "h10l-5 -9z", { fill: colour });
        var mid = Math.min(right - half + 4, Math.max(left + half - 4, m));
        while (lanes[lane] !== undefined && lanes[lane] > mid - half) { lane++; }
        lanes[lane] = mid + half; deep = Math.max(deep, lane + 1);
        marks_ += text(mid, geneY + 22 + lane * 13, words, { size: 11.5, italic: true, weight: 700, anchor: "middle", fill: colour, part: "driver" });
      } else {
        marks_ = rect(x0, geneY, w, 9, LINE);
        if (inner.length) { marks_ += tag("circle", { cx: n1(m), cy: n1(geneY + 15), r: 3, fill: copyKey(g.inner[0].copies) === "not settled" ? "#FFFFFF" : copyColour(rules, g.inner[0].copies), stroke: copyColour(rules, g.inner[0].copies), "stroke-width": 1.3 }); deep = Math.max(deep, 1); }
      }
      out += tag("g", { "data-go": "gene:" + g.name, "class": "dr-go", "data-region": g.name, "data-driver": names.length ? names[0].state : null, "data-inner": inner.length ? g.name : null }, title([said].concat(inner).join("; ")) + marks_ + rect(x0 - 3, geneY - 2, w + 6, 24, "transparent"));
    });
    var foot = geneY + 24 + deep * 13, stepMb = niceStep(c.length / 1e6, 10);
    for (var m = 0; m * 1e6 <= c.length; m += stepMb) { out += text(left + m * 1e6 * per, foot, m + (m ? "" : " Mb"), { size: 10.5, fill: SOFT, anchor: m ? "middle" : "start", part: "tick" }); }
    var signs = copyKeyLine(rules, left, foot + 18, 11, W);
    out += signs.svg;
    return { svg: whole(W, foot + 28 + signs.more, v.title || "", out, noCopies(v, { "data-drawing": "chromosome", "data-chrom": c.name, "data-chosen": v.key, "data-bins": v.small ? "small" : "large" })), left: left, right: right, perBase: per };
  }

  /* --------------------------------------------------------------- a gene */

  /* The strands and coding parts of exons as boxes: a coding part is as high
   * as the box, a part outside the coding sequence is lower. */
  function exonBox(x, y, w, h, coding, colour, o) {
    var inset = coding ? 0 : h * 0.22;
    return rect(x, y + inset, w, h - 2 * inset, colour, o);
  }
  /* The title of an exon that is drawn without its number, where it is a stump. */
  function stumped(rules, gene, n) { return stumpOf(rules, gene, n) ? { title: exonName(rules, gene, n) } : {}; }
  function codes(gene, i) {
    return !!gene.coding && gene.starts[i] < gene.coding[1] && gene.ends[i] > gene.coding[0];
  }

  /* An exon of a transcript by its number, and what is to be said beside it
   * where the reference holds a part of it only (gene.stumps). */
  function stumpOf(rules, gene, n) {
    var s = gene && gene.stumps && gene.stumps[n];
    return s ? filled(rules.label["stump_" + s.part], { bases: thousands(s.held) }) : "";
  }
  function exonName(rules, gene, n) {
    var said = stumpOf(rules, gene, n);
    return filled(rules.label.exon, { n: n }) + (said ? ", " + said : "");
  }
  /* The lines of a gene of which exons are stumps: one for each of them that is drawn. */
  function stumpLines(rules, name, gene, from, to) {
    return Object.keys((gene && gene.stumps) || {}).map(Number).filter(function (n) { return n >= from && n <= to; })
      .map(function (n) { return name + ", " + exonName(rules, gene, n); });
  }

  /* v: {name, gene (exons on T2T-CHM13), rules, width, title, exons: [{n, bins:
   * [{own, mates, against, depth}], sites: [{pos, share, reads}], short,
   * level}], brackets: [{from, to, label, state, title}], note, chosen} */
  function geneExons(v) {
    var W = v.width || 1340, left = 64, right = W - 10, rules = v.rules, n = v.exons.length, w = (right - left) / n;
    var points = [];
    v.exons.forEach(function (e) { e.bins.forEach(function (b) { if (b.own !== null) { points.push({ value: b.own, copies: e.copies }); } }); });
    var axis = depthAxis(rules, points), low = axis.low, high = axis.high, lanes = [], out = "", shared = v.exons.some(function (e) { return e.sites.length > 0; });
    (v.brackets || []).forEach(function (b) {
      var row = 0;
      while (lanes[row] !== undefined && lanes[row] >= b.from) { row++; }
      lanes[row] = b.to; b.row = row;
    });
    var top = 14 + lanes.length * 26, d = [top + 6, top + 6 + (high - low) * 36], s = shared ? [d[1] + 24, d[1] + 104] : [d[1] + 8, d[1] + 24], box = s[1] + 14;
    function depthY(value) { return yOf(value, low, high, d[0], d[1]); }
    var lineOf = axisLines(axis, rules, left, right, depthY);
    if (shared) { out += scale(left, right, s[0], s[1], 0, 1, [0, 0.5, 1], 0.5); }
    var bins = dotTrack(rules), sites = dotTrack(rules), lines = "";
    v.exons.forEach(function (e, i) {
      var x0 = left + i * w;
      if (i % 2) { out += rect(x0, d[0], w, box + 18 - d[0], "#F7F8FA"); }
      if (v.chosen === e.n) { out += rect(x0, d[0], w, box + 18 - d[0], "#EAF1F8"); }
      e.bins.forEach(function (b, k) {
        if (b.own === null) { return; }
        depthDot(bins, axis, { value: b.own, copies: e.copies }, x0 + w * (k + 1) / (e.bins.length + 1), depthY);
      });
      e.sites.forEach(function (p, k) { sites.add(e.copies, x0 + w * (k + 1) / (e.sites.length + 1), yOf(p.share, 0, 1, s[0], s[1]), true); });
      var m = median(e.bins.map(function (b) { return b.own; }));
      if (m !== null) {
        var y = yOf(m, low, high, d[0], d[1]);
        lines += line(x0 + w * 0.1, y, x0 + w * 0.9, y, copyKey(e.copies) === "2" ? INK : copyColour(rules, e.copies, "ink"), 2.2, { "data-exon-median": e.n, "data-copies": copyKey(e.copies) });
      }
    });
    out += lineOf.under + lineOf.over + lines + bins.svg(w < 14 ? 3 : 4.4, "bins") + sites.svg(3.4, "sites") + outsideNote(bins, rules, right, d[0]);
    (v.brackets || []).forEach(function (b) {
      var x0 = left + (b.from - 1) * w + Math.min(3, w * 0.15), x1 = left + b.to * w - Math.min(3, w * 0.15), y = 14 + b.row * 26 + 12, colour = copyColour(rules, b.copies, "ink");
      var said = b.label, room = Math.max(x1 - x0, right - x0);
      while (said.indexOf(",") > 0 && wide(said, 11.5) > room) { said = said.slice(0, said.lastIndexOf(",")); }   /* the last things first; all of it is in the title and the table */
      while (said.length > 4 && wide(said, 11.5) > room) { said = said.slice(0, -2); }
      out += tag("g", { "data-bracket": b.from + "-" + b.to }, title(b.title || b.label) +
        path("M" + n1(x0) + " " + n1(y + 6) + "V" + n1(y) + "H" + n1(x1) + "V" + n1(y + 6), { fill: "none", stroke: colour, "stroke-width": 1.8 }) +
        text(Math.min(x0, right - wide(said, 11.5)), y - 4, said, { size: 11.5, fill: colour, weight: 600 }));
    });
    out += named(left + 4, d[0] + 13, rules.label.depth) + (shared ? named(left + 4, s[0] + 12, rules.label.share) : text(left + 4, s[0] + 12, v.noSites || rules.label.no_sites_gene, { size: 11, fill: SOFT, part: "no-sites" }));
    var every = Math.max(1, Math.ceil(20 / w));
    v.exons.forEach(function (e, i) {
      var x0 = left + i * w, pad = Math.min(3, w * 0.14);
      out += line(x0, box + 7, x0 + w, box + 7, LINE, 1);
      out += exonBox(x0 + pad, box, w - 2 * pad, 14, codes(v.gene, i), v.chosen === e.n ? rules.colour.side_a : INK);
      if (i % every === 0 || i === n - 1 && n % every > every / 2) { out += text(x0 + w / 2, box + 29, String(e.n), { size: 11, anchor: "middle", fill: v.chosen === e.n ? INK : SOFT, weight: v.chosen === e.n ? 700 : null, part: "exon" }); }
      out += tag("rect", { x: n1(x0), y: n1(d[0]), width: n1(w), height: n1(box + 32 - d[0]), fill: "transparent", "data-go": "exon:" + e.n, "class": "dr-go" }, title(e.title));
    });
    var more = stumpLines(rules, v.name, v.gene, 1, n);
    more.forEach(function (said, i) { out += text(left, box + 48 + i * 16, said, { size: 12, fill: SOFT, part: "stump" }); });
    return { svg: whole(W, box + 38 + more.length * 16, v.title || "", out, noCopies(v, { "data-drawing": "gene", "data-gene": v.name })), left: left, right: right, width: w };
  }

  /* A stretch at true scale: the bins of the sample, the genes with exons and
   * introns, brackets, and the scale of the reference named.
   * v: {name, start, end, bins: [{start, end, own, title}], genes: [{name,
   * strand, starts, ends, coding}], brackets: [{start, end, state, label}],
   * reference, rules, width, title, marks: [{pos, label}]} */
  function stretch(v) {
    var W = v.width || 1340, left = 64, right = W - 10, rules = v.rules, per = (right - left) / Math.max(1, v.end - v.start), out = "";
    function X(p) { return left + (Math.min(v.end, Math.max(v.start, p)) - v.start) * per; }
    var bins = (v.bins || []).filter(function (b) { return b.own !== null; }), axis = depthAxis(rules, bins.map(function (b) { return { value: b.own, copies: b.copies }; }));
    var top = 18, d = bins.length ? [top, top + (axis.high - axis.low) * (v.tall ? 36 : 28)] : [top, top];
    function depthY(value) { return yOf(value, axis.low, axis.high, d[0], d[1]); }
    out += text(left, 11, filled(rules.label.true_scale, { reference: v.reference }), { size: 11, fill: SOFT, part: "reference" });
    (v.brackets || []).forEach(function (b) {
      out += rect(X(b.start), d[0], Math.max(2, X(b.end) - X(b.start)), d[1] - d[0] + 30, copyColour(rules, b.copies), { opacity: 0.1, title: b.title || b.label, "data-bracket": b.label });
    });
    if (bins.length) {
      var scaled = dotTrack(rules), lines = axisLines(axis, rules, left, right, depthY);
      out += lines.under + lines.over;
      bins.forEach(function (b) { depthDot(scaled, axis, { value: b.own, copies: b.copies }, X((b.start + b.end) / 2), depthY); });
      out += scaled.svg(bins.length > 400 ? 2.4 : 3.4, "bins") + named(left + 4, d[0] + 11, rules.label.depth) + outsideNote(scaled, rules, right, d[0]);
    } else if (v.none) { out += text(left, d[1] + 12, v.none, { fill: SOFT }); }
    var rows = [], y = d[1] + (bins.length ? 14 : 20);
    (v.genes || []).forEach(function (g) {
      var a = X(Math.min.apply(null, g.starts)), b = X(Math.max.apply(null, g.ends)), row = 0, w = wide(g.name, 11.5) + 8;
      if (b <= left + 0.1 || a >= right - 0.1) { return; }
      var from = Math.max(left, a - w);
      while (rows[row] !== undefined && rows[row] > from - 6) { row++; }
      rows[row] = Math.max(b, a + w);
      var gy = y + row * 24;
      out += tag("g", { "data-gene": g.name }, title(filled(rules.label.gene_title, { gene: g.name, transcript: g.transcript || "", n: g.starts.length, strand: g.strand })) +
        line(a, gy + 8, b, gy + 8, LINE, 1) + arrows(a, b, gy + 8, g.strand) +
        g.starts.map(function (s, i) { return exonBox(X(s), gy, Math.max(1.4, X(g.ends[i]) - X(s)), 16, codes(g, i), INK, stumped(rules, g, i + 1)); }).join("") +
        (a - w + 8 >= left ? text(a - 6, gy + 12, g.name, { size: 11.5, italic: true, anchor: "end" })
          : b + w <= right ? text(b + 6, gy + 12, g.name, { size: 11.5, italic: true })
          : text(left + 4, gy - 3, g.name, { size: 11.5, italic: true })));
    });
    (v.marks || []).forEach(function (m) {
      out += line(X(m.pos), d[0], X(m.pos), y + rows.length * 24, rules.colour.side_b, 1.4, { "stroke-dasharray": "4 3", "data-break": m.pos });
      if (m.label) { out += text(X(m.pos) + 4, d[0] + 10, m.label, { size: 11, fill: rules.colour.side_b }); }
    });
    var foot = y + Math.max(1, rows.length) * 24 + 12, step = niceStep(v.end - v.start, 6);
    out += line(left, foot - 10, right, foot - 10, HAIR, 1);
    for (var p = Math.ceil(v.start / step) * step; p <= v.end; p += step) {
      out += line(X(p), foot - 10, X(p), foot - 6, HAIR, 1) + text(X(p), foot + 5, thousands(p), { size: 10.5, fill: SOFT, anchor: X(p) > right - 40 ? "end" : X(p) < left + 40 ? "start" : "middle", part: "tick" });
    }
    return { svg: whole(W, foot + 12, v.title || "", out, noCopies(v, { "data-drawing": "stretch" })), left: left, right: right, perBase: per, start: v.start };
  }

  function arrows(a, b, y, strand) {
    var out = "", step = 46;
    for (var x = a + step / 2; x < b - 6; x += step) {
      out += strand === "+" ? "M" + n1(x) + " " + n1(y - 3) + "l4 3l-4 3" : "M" + n1(x + 4) + " " + n1(y - 3) + "l-4 3l4 3";
    }
    return out ? path(out, { fill: "none", stroke: LINE, "stroke-width": 1 }) : "";
  }

  /* ------------------------------------------------------ a rearrangement */

  function placeText(end) { return (end.band ? end.band + ", " : "") + end.chrom + ":" + thousands(end.pos); }

  /* What an end lies at, in words. */
  function endText(end, rules) {
    if (!end.gene) { return end.lies_in ? filled(rules.label.lies_in, { gene: end.lies_in }) : rules.label.no_named_gene; }
    return end.inside ? filled(rules.label.inside, { gene: end.gene }) : filled(rules.label.distance, { n: bases(end.distance), gene: end.gene });
  }

  /* A chromosome with a break: its name, its bands and a mark. */
  function broken(end, chroms, rules, x, y, width, longest, colour) {
    var c = chroms[end.chrom], w = width * c.length / longest, at = x + end.pos / c.length * w;
    return text(x, y - 8, filled(rules.label.chromosome, { name: bare(end.chrom) }), { size: 12.5, weight: 600 }) + ideogram(c, rules, x, y, 20, w) +
      line(at, y - 6, at, y + 26, colour, 2.4, { "data-break": end.chrom + ":" + end.pos }) +
      text(Math.min(x + width - 4, Math.max(x, at)), y + 40, placeText(end), { size: 11.5, fill: colour, weight: 600, anchor: at - x > w * 0.6 ? "end" : at - x < w * 0.4 ? "start" : "middle" });
  }

  /* The pieces of the chromosome a junction makes: the part each end keeps,
   * with the break at the junction. A piece that has to be turned is drawn from
   * its break outwards. */
  function derivative(junction, a, b, chroms, rules, x, y, width, longest, label) {
    var ca = chroms[a.chrom], cb = chroms[b.chrom], signs = junction.signs;
    var first = signs.charAt(0) === "+" ? [0, junction.a] : [junction.a, ca.length], second = signs.charAt(1) === "-" ? [junction.b, cb.length] : [0, junction.b];
    var pieces = [{ c: ca, from: first[0], to: first[1], turned: signs.charAt(0) === "-", colour: rules.colour.side_a },
                  { c: cb, from: second[0], to: second[1], turned: signs.charAt(1) === "+", colour: rules.colour.side_b }];
    if (pieces[0].turned && pieces[1].turned) { pieces = [pieces[1], pieces[0]]; pieces.forEach(function (p) { p.turned = false; }); }
    var held = pieces.filter(function (p) { return p.from <= p.c.centromere[0] && p.to >= p.c.centromere[1]; });
    var name = held.length === 1 ? filled(rules.label.derivative, { name: bare(held[0].c.name) }) : held.length ? rules.label.two_centromeres : rules.label.no_centromere;
    var out = text(x, y - 8, name + (label ? ", " + label : ""), { size: 12.5, weight: 600, part: "derivative" }), at = x;
    pieces.forEach(function (p, i) {
      var w = (p.to - p.from) / longest * width, per = w / Math.max(1, p.to - p.from);
      function X(place) { return p.turned ? at + (p.to - place) * per : at + (place - p.from) * per; }
      p.c.bands.forEach(function (band) {
        var s = Math.max(band[0], p.from), e = Math.min(band[1], p.to);
        if (e <= s) { return; }
        var x0 = Math.min(X(s), X(e));
        out += rect(x0, y, (e - s) * per + 0.3, 20, band[3] === "acen" ? rules.colour["band.acen"] : rules.colour["band." + band[3]] || "#FFFFFF", { title: bare(p.c.name) + band[2] });
      });
      out += rect(at, y, w, 20, "none", { stroke: p.colour, "stroke-width": 2, "data-piece": p.c.name });
      if (w > 24) { out += text(at + w / 2, y + 34, bare(p.c.name) + (p.turned ? ", " + rules.label.turned : ""), { size: 11, fill: p.colour, anchor: "middle", weight: 600 }); }
      at += w;
    });
    return out;
  }

  /* The exons of a joined gene at equal width, with the numbers they have on
   * their own transcripts. */
  function joined(j, rules, x, y, width, label, genes) {
    var five = j.five, three = j.three, count = five.exon + (three.exons - three.exon + 1);
    var w = Math.min(46, (width - 70) / count), out = "", every = Math.max(1, Math.ceil(20 / w)), at = x;
    var head = five.gene + "::" + three.gene;
    out += tag("text", { x: n1(x), y: n1(y - 12), "font-size": 14, "font-weight": 600, fill: INK, "data-part": "joined" },
      tag("tspan", { "font-style": "italic" }, esc(head)) + (label ? tag("tspan", { "font-weight": 400, fill: SOFT, "font-size": 12 }, esc(", " + label)) : "") +
      (j.frame ? tag("tspan", { "font-weight": 400, fill: SOFT, "font-size": 12, "data-frame": j.frame }, esc(", " + rules.label["reading_" + j.frame])) : ""));
    out += line(x, y + 11, x + w * count + 26, y + 11, LINE, 1);
    function draw(from, to, colour, cutAt, gene) {
      for (var n = from; n <= to; n++) {
        var pad = Math.min(3, w * 0.14), cut = n === cutAt;
        out += rect(at + pad, y, w - 2 * pad, 22, cut ? "#FFFFFF" : colour, { stroke: colour, "stroke-width": cut ? 1.6 : 0, "stroke-dasharray": cut ? "3 2" : null, "data-exon": n,
          title: exonName(rules, gene, n) + (cut ? ", " + rules.label.cut : "") });
        if ((n - from) % every === 0 || n === to || n === cutAt) { out += text(at + w / 2, y + 36, String(n), { size: 11, anchor: "middle", fill: SOFT }); }
        at += w;
      }
    }
    out += text(x, y + 52, five.gene, { size: 12, italic: true, fill: rules.colour.side_a, weight: 600 });
    draw(1, five.exon, rules.colour.side_a, five.cut ? five.exon : null, genes[0]);
    out += line(at + 13, y - 6, at + 13, y + 40, INK, 1.8, { "data-junction": "1" });
    at += 26;
    out += text(at, y + 52, three.gene, { size: 12, italic: true, fill: rules.colour.side_b, weight: 600 });
    draw(three.exon, three.exons, rules.colour.side_b, three.cut ? three.exon : null, genes[1]);
    return out;
  }

  /* A partner that is an element, a locus or no gene: the gene, the break and
   * the distance between them; no joined gene. */
  function elementEnd(end, gene, rules, x, y, width, colour) {
    var out = text(x, y - 12, placeText(end), { size: 12, fill: colour, weight: 600 }), breakAt = x + width - 14;
    if (!end.gene) {
      var middle = x + width / 2;
      out += line(x, y + 11, x + width, y + 11, LINE, 1.4) + line(middle, y - 6, middle, y + 28, colour, 2.4, { "data-break": "1" }) +
        text(x, y + 40, (end.label && end.label !== end.band ? end.label + ": " : "") + endText(end, rules), { fill: SOFT, part: "element" });
      return out;
    }
    if (end.inside) {
      out += line(x, y + 11, x + width, y + 11, LINE, 1.4);
      out += gene ? miniGene(gene, x + 10, y, width - 20) : rect(x + 10, y, width - 20, 22, "#E9EDF0");
      var share = gene ? (end.pos - Math.min.apply(null, gene.starts)) / (Math.max.apply(null, gene.ends) - Math.min.apply(null, gene.starts)) : 0.5;
      var at = x + 10 + share * (width - 20);
      out += line(at, y - 6, at, y + 28, colour, 2.4, { "data-break": "1" }) + text(x, y + 40, endText(end, rules), { part: "element" });
      return out;
    }
    var w = Math.min(190, width * 0.42);
    out += line(x, y + 11, x + width, y + 11, LINE, 1.4);
    out += gene ? miniGene(gene, x, y, w) : rect(x, y, w, 22, "#E9EDF0");
    out += text(x, y + 40, end.gene, { size: 13, italic: true, weight: 600 });
    if (breakAt - x - w > wide(bases(end.distance), 12)) { out += line(x + w + 8, y - 2, breakAt - 6, y - 2, SOFT, 1) + path("M" + n1(x + w + 13) + " " + n1(y - 5) + "l-5 3l5 3M" + n1(breakAt - 11) + " " + n1(y - 5) + "l5 3l-5 3", { fill: "none", stroke: SOFT }); }
    out += text((x + w + breakAt) / 2, y - 6, bases(end.distance), { size: 12, anchor: "middle", weight: 600, part: "distance" });
    out += line(breakAt, y - 6, breakAt, y + 28, colour, 2.4, { "data-break": "1" });
    return out;
  }
  function miniGene(g, x, y, w) {
    var a = Math.min.apply(null, g.starts), b = Math.max.apply(null, g.ends), per = w / Math.max(1, b - a);
    return line(x, y + 11, x + w, y + 11, LINE, 1) + arrows(x, x + w, y + 11, g.strand) +
      g.starts.map(function (s, i) { return exonBox(x + (s - a) * per, y + 1, Math.max(1.6, (g.ends[i] - s) * per), 20, codes(g, i), INK); }).join("");
  }

  /* The exons of one gene at equal width: what is missing is hollow, what is
   * repeated is drawn twice. */
  function oneGene(inside, gene, kind, rules, x, y, width) {
    var n = gene.starts.length, hit = inside.exons, twice = kind === "duplication" && hit.length ? hit[1] - hit[0] + 1 : 0;
    var w = Math.min(46, (width - 30) / (n + twice)), every = Math.max(1, Math.ceil(20 / w)), at = x, out = "", colour = kind === "deletion" ? rules.ink["1"] : rules.ink["3"];
    out += line(x, y + 11, x + w * (n + twice), y + 11, LINE, 1);
    function one(i, look, note) {
      var pad = Math.min(3, w * 0.14), hollow = look === "missing";
      out += rect(at + pad, y, w - 2 * pad, 22, hollow ? rules.colour.missing : look === "repeated" ? colour : INK,
        { stroke: hollow ? colour : null, "stroke-width": hollow ? 1.6 : null, "stroke-dasharray": hollow ? "3 2" : null, "data-exon": i, "data-look": look,
          title: exonName(rules, gene, i) + (note ? ", " + note : "") });
      if ((i - 1) % every === 0 || i === n || (hit.length && (i === hit[0] || i === hit[1]))) { out += text(at + w / 2, y + 36, String(i), { size: 11, anchor: "middle", fill: look === "kept" ? SOFT : colour, weight: look === "kept" ? null : 600 }); }
      at += w;
    }
    var from = 0, to = 0;
    for (var i = 1; i <= n; i++) {
      var within = hit.length && i >= hit[0] && i <= hit[1];
      if (within && i === hit[0]) { from = at; }
      one(i, within ? (kind === "deletion" ? "missing" : "repeated") : "kept", within ? rules.label[kind === "deletion" ? "missing" : "repeated"] : "");
      if (within && i === hit[1]) {
        if (twice) { for (var k = hit[0]; k <= hit[1]; k++) { one(k, "repeated", rules.label.repeated); } }
        to = at;
      }
    }
    if (hit.length) {
      out += path("M" + n1(from + 2) + " " + n1(y - 4) + "V" + n1(y - 10) + "H" + n1(to - 2) + "V" + n1(y - 4), { fill: "none", stroke: colour, "stroke-width": 1.8 });
      out += text(from + 2, y - 15, (hit[0] === hit[1] ? filled(rules.label.exon, { n: hit[0] }) : filled(rules.label.exons, { from: hit[0], to: hit[1] })) + " " + rules.label[kind === "deletion" ? "missing" : "repeated"] +
        (inside.frame ? ", " + rules.label["reading_" + inside.frame] : ""), { size: 12.5, weight: 600, fill: colour, part: "affected" });
    }
    return out;
  }

  /* v: {model, chroms ({name: chromosome of the reference the junction lies
   * on}), genes ({chrom: {gene: exons}}), rules, width, title} */
  function event(v) {
    var m = v.model, rules = v.rules, W = v.width || 1340, out = "", x = 24, room = W - 48, y = 34, stumps = [];
    function gene(name, chrom) { return ((v.genes[chrom] || {})[name] || null); }
    function endOf(e, x, y, w, colour) {
      var held = e.gene && gene(e.gene, e.chrom);
      if (held) { shown(e.gene, held, 1, held.starts.length); }
      return elementEnd(e, held, rules, x, y, w, colour);
    }
    /* what is said once under the drawing, of the exons it shows */
    function shown(name, held, from, to) {
      stumpLines(rules, name, held, from, to).forEach(function (said) { if (stumps.indexOf(said) < 0) { stumps.push(said); } });
    }
    var a = m.ends[0], b = m.ends[1] || a;
    if (m.kind === "between" || m.ends.length > 2) {
      var longest = m.ends.reduce(function (s, e) { return Math.max(s, v.chroms[e.chrom].length); }, 0), each = (room - 40 * (m.ends.length - 1)) / Math.min(m.ends.length, 4);
      m.ends.forEach(function (e, i) {
        if (i && i % 4 === 0) { y += 84; }
        out += broken(e, v.chroms, rules, x + (i % 4) * (each + 40), y, each, longest, i % 2 ? rules.colour.side_b : rules.colour.side_a);
      });
      y += 78;
      if (!m.settled) { return done(note(m.why)); }
      var spans = m.junctions.map(function (j) {
        var one = j.signs.charAt(0) === "+" ? j.a : v.chroms[a.chrom].length - j.a, two = j.signs.charAt(1) === "-" ? v.chroms[b.chrom].length - j.b : j.b;
        return one + two;
      });
      var most = Math.max.apply(null, spans.concat([longest])), half = m.junctions.length > 1 ? (room - 40) / 2 : room * 0.62;
      m.junctions.forEach(function (j, i) { out += derivative(j, a, b, v.chroms, rules, x + i * (half + 40), y + 8, half, most, i ? rules.label.reciprocal : ""); });
      y += 78;
      if (m.element) {
        var w = (room - 60) / 2;
        out += endOf(a, x, y + 12, w, rules.colour.side_a) + endOf(b, x + w + 60, y + 12, w, rules.colour.side_b);
        y += 66;
        return done(note(filled(rules.label.no_joined, { why: rules.word.partner_element })));
      }
      return genesOf();
    }
    /* inside one chromosome */
    var c = v.chroms[a.chrom], whole1 = room * 0.62, x0 = x + Math.min(a.pos, b.pos) / c.length * whole1, x1 = x + Math.max(a.pos, b.pos) / c.length * whole1;
    out += text(x, y - 8, filled(rules.label.chromosome, { name: bare(a.chrom) }), { size: 12.5, weight: 600 }) + ideogram(c, rules, x, y, 20, whole1);
    out += rect(x0 - 1.5, y - 5, Math.max(3, x1 - x0 + 3), 30, "none", { stroke: rules.colour.side_b, "stroke-width": 2.2, "data-place": a.chrom });
    /* where it lies: beside the chromosome, or under it where the drawing is narrow */
    var beside = W - x - whole1 - 20 > 180, sx = beside ? x + whole1 + 20 : x, sy = beside ? y + 6 : y + 42;
    y += beside ? 0 : 36;
    out += text(sx, sy, placeText(a.pos <= b.pos ? a : b), { size: 12 }) + text(sx, sy + 16, (m.kind === "insertion" ? "" : filled(rules.label.to, { place: thousands(Math.max(a.pos, b.pos)), size: bases(Math.abs(b.pos - a.pos)) })), { size: 12, fill: SOFT });
    y += 56;
    if (!m.settled) { return done(note(m.why)); }
    var s = m.stretch, inside = s && s.inside, held = inside && gene(inside.gene, a.chrom);
    if (m.kind === "insertion") {
      out += text(x, y, filled(rules.label.inserted, { n: thousands(m.length || 0) }), { part: "inserted" });
      y += 14;
      if (held) { out += stretchAround(a.pos, a.pos, [Object.assign({ name: inside.gene }, held)]); }
      return done("");
    }
    if (m.kind === "inversion") {
      out += turned();
      if (m.both_junctions === false) { out += note(rules.label.one_junction); }
      return genesOf(true);
    }
    if (held && inside.exons.length) {
      out += text(x, y, inside.gene, { size: 14, italic: true, weight: 600 }) + text(x + wide(inside.gene, 14) * 1.2 + 12, y, held.transcript, { size: 12, fill: SOFT });
      y += 36;
      out += oneGene(inside, held, m.kind, rules, x, y, room);
      shown(inside.gene, held, 1, held.starts.length);
      y += 50;
    } else {
      out += stretchAround(s.start, s.end, s.touched.map(function (t) { return Object.assign({ name: t.gene }, gene(t.gene, a.chrom)); }).filter(function (g) { return g.starts; }));
      if (s.genes > s.touched.length) { out += note(filled(rules.label.more_genes, { n: s.genes, shown: s.touched.length })); }
    }
    if (m.element && (!inside || !inside.exons.length) && m.junctions.length) {
      var ew = (room - 60) / 2;
      y += 22;
      out += endOf(a, x, y, ew, rules.colour.side_a) + endOf(b, x + ew + 60, y, ew, rules.colour.side_b);
      y += 52;
    }
    return genesOf(true);

    function note(words) { var t = text(x, y + 6, words, { fill: SOFT, part: "note" }); y += 20; return t; }
    function done(more) { stumps.forEach(function (said) { more += note(said); }); return { svg: whole(W, y + 14, v.title || m.name, out + more, { "data-drawing": "event", "data-event": m.key, "data-kind": m.kind, "data-settled": m.settled ? "yes" : "no" }) }; }
    function genesOf(quiet) {
      m.junctions.forEach(function (j, i) {
        if (!j.joined) { return; }
        if (!j.joined.five) {
          if (!quiet) { out += note((i ? rules.label.reciprocal + ": " : "") + filled(rules.label.no_joined, { why: j.joined.why })); }
          return;
        }
        y += 24;
        var five = j.joined.five, three = j.joined.three, pair = [gene(five.gene, five.chrom), gene(three.gene, three.chrom)];
        out += joined(j.joined, rules, x, y, room, i ? rules.label.reciprocal : "", pair);
        shown(five.gene, pair[0], 1, five.exon);
        shown(three.gene, pair[1], three.exon, three.exons);
        y += 64;
      });
      return done("");
    }
    function stretchAround(start, end, genes) {
      var around = Math.max(2000, (end - start) * 0.35), from = start - around, to = end + around, per = room / (to - from), t = "", rows = [];
      if (genes.length === 1) {
        from = Math.min(from, Math.min.apply(null, genes[0].starts) - 1000); to = Math.max(to, Math.max.apply(null, genes[0].ends) + 1000); per = room / (to - from);
      }
      function X(p) { return x + (Math.min(to, Math.max(from, p)) - from) * per; }
      var look = m.kind === "deletion" ? rules.ink["1"] : m.kind === "duplication" ? rules.ink["3"] : rules.colour.side_b;
      t += rect(X(start), y, Math.max(2, X(end) - X(start)), 14, m.kind === "deletion" ? "#FFFFFF" : look, { stroke: look, "stroke-width": 1.6, "stroke-dasharray": m.kind === "deletion" ? "4 3" : null, "data-stretch": m.kind });
      t += line(x, y + 7, X(start), y + 7, INK, 3) + line(X(end), y + 7, x + room, y + 7, INK, 3);
      if (m.kind !== "insertion") { t += text(Math.min(X(start) + 4, x + room - 220), y - 5, rules.label["kind_" + m.kind] + ", " + bases(end - start), { size: 12, weight: 600, fill: look, part: "affected" }); }
      genes.forEach(function (g) {
        var s0 = X(Math.min.apply(null, g.starts)), e0 = X(Math.max.apply(null, g.ends)), row = 0, w = Math.max(e0 - s0, wide(g.name, 11));
        while (rows[row] !== undefined && rows[row] > s0 - 8) { row++; }
        rows[row] = s0 + w;
        shown(g.name, g, 1, g.starts.length);
        var gy = y + 26 + row * 34;
        t += tag("g", { "data-gene": g.name }, line(s0, gy + 6, e0, gy + 6, LINE, 1) + arrows(s0, e0, gy + 6, g.strand) +
          g.starts.map(function (st, i) { var gone = m.kind === "deletion" && st < end && g.ends[i] > start; return exonBox(X(st), gy, Math.max(1.4, X(g.ends[i]) - X(st)), 12, codes(g, i), gone ? "#FFFFFF" : INK, Object.assign(gone ? { stroke: look, "stroke-width": 1 } : {}, stumped(rules, g, i + 1))); }).join("") +
          text(Math.min(s0, x + room - wide(g.name, 11)), gy + 24, g.name, { size: 11, italic: true }));
      });
      y += 34 + rows.length * 34;
      return t;
    }
    function turned() {
      /* the region before and after, the turned stretch between its neighbours */
      var t = "", span = room * 0.5, side = (room - span) / 2 - 60, base = x + 60, near = s.touched.map(function (g) { return g.gene; });
      [rules.label.before, rules.label.after].forEach(function (label, k) {
        var yy = y + k * 46;
        t += text(x, yy + 15, label, { fill: SOFT }) + rect(base, yy, side, 20, "#D5DADF") + rect(base + side + span, yy, side, 20, "#D5DADF") +
          rect(base + side, yy, span, 20, rules.colour.side_a, { opacity: 0.85, "data-turned": k ? "yes" : "no" });
        var d = "";
        for (var q = base + side + 24; q < base + side + span - 14; q += 44) { d += k ? "M" + n1(q + 8) + " " + n1(yy + 5) + "l-6 5l6 5" : "M" + n1(q) + " " + n1(yy + 5) + "l6 5l-6 5"; }
        t += path(d, { fill: "none", stroke: "#FFFFFF", "stroke-width": 1.8 });
        var low = a.pos <= b.pos ? a : b, high = a.pos <= b.pos ? b : a;
        [[low, base + side, "end"], [high, base + side + span, "start"]].forEach(function (e, i) {
          t += line(e[1], yy - 4, e[1], yy + 24, rules.colour.side_b, 2.2);
          if (!k) { t += text(e[1], yy - 8, placeText(e[0]), { size: 11.5, fill: rules.colour.side_b, weight: 600, anchor: i ? "start" : "end" }); }
        });
      });
      t += text(base + side + span / 2, y + 88, bases(s.end - s.start) + (near.length && near.length === s.genes && near.length < 9 ? ": " + near.join(", ") : ", " + filled(rules.label.n_genes, { n: s.genes })), { size: 12, anchor: "middle", fill: SOFT, part: "affected" });
      y += 122;
      if (m.element) {
        var ew = (room - 60) / 2, low = a.pos <= b.pos ? a : b, high = a.pos <= b.pos ? b : a;
        t += endOf(low, x, y, ew, rules.colour.side_a) + endOf(high, x + ew + 60, y, ew, rules.colour.side_b);
        y += 56;
      }
      return t;
    }
  }

  /* ----------------------------------------------------- the circle */

  /* v: {chroms, rules, width, title, events: [{key, name, a: {chrom, arm, share},
   * b}], segments: [{chrom, start, end, state}], no_copies (no ring of the copies), chosen} */
  function circle(v) {
    var W = v.width || 400, mid = W / 2, R = mid - 20, rules = v.rules, gap = 0.018, out = "";
    var total = v.chroms.reduce(function (s, c) { return s + c.length; }, 0), per = (2 * Math.PI - gap * v.chroms.length) / total, at = Object.create(null), angle = -Math.PI / 2;
    v.chroms.forEach(function (c) { at[c.name] = { from: angle, c: c }; angle += c.length * per + gap; });
    function P(r, q) { return n1(mid + r * Math.cos(q)) + " " + n1(mid + r * Math.sin(q)); }
    function ring(r0, r1, q0, q1) {
      var large = q1 - q0 > Math.PI ? 1 : 0;
      return "M" + P(r1, q0) + "A" + n1(r1) + " " + n1(r1) + " 0 " + large + " 1 " + P(r1, q1) + "L" + P(r0, q1) + "A" + n1(r0) + " " + n1(r0) + " 0 " + large + " 0 " + P(r0, q0) + "Z";
    }
    v.chroms.forEach(function (c) {
      var q0 = at[c.name].from, q1 = q0 + c.length * per, qm = (q0 + q1) / 2;
      out += tag("path", { d: ring(R - 9, R, q0, q1), fill: "#AEB7C0", "data-chrom": c.name }, title(filled(rules.label.chromosome, { name: bare(c.name) })));
      out += path(ring(R - 9, R, q0 + c.centromere[0] * per, q0 + c.centromere[1] * per), { fill: rules.colour["band.acen"] });
      if (!v.no_copies) { out += path(ring(R - 20, R - 13, q0, q1), { fill: "#EDF0F2" }); }   /* an empty ring reads as no change */
      out += text(mid + (R + 11) * Math.cos(qm), mid + (R + 11) * Math.sin(qm) + 4, bare(c.name), { size: 10.5, anchor: "middle", fill: SOFT });
    });
    (v.segments || []).forEach(function (s) {
      if (s.state === "unchanged" || !at[s.chrom]) { return; }   /* what is as expected has no colour on the ring */
      var q0 = at[s.chrom].from;
      out += tag("path", { d: ring(R - 21, R - 12, q0 + s.start * per, q0 + s.end * per), fill: copyColour(rules, s.copies, "copies", true), "data-ring": copyKey(s.copies, true) }, title(bare(s.chrom) + ":" + thousands(s.start) + " to " + thousands(s.end) + ", " + copyKey(s.copies, true)));
    });
    var inner = R - 25, many = v.events.length > 60, body = "", last = "";
    v.events.forEach(function (e) {
      if (!at[e.a.chrom] || !at[e.b.chrom]) { return; }
      var qa = at[e.a.chrom].from + atShare(at[e.a.chrom].c, e.a) * per, qb = at[e.b.chrom].from + atShare(at[e.b.chrom].c, e.b) * per, on = v.chosen === e.key;
      var near = Math.abs(qa - qb) < 0.05, d = near ? "M" + P(inner, qa) + "L" + P(inner - 14, (qa + qb) / 2) + "L" + P(inner, qb)
        : "M" + P(inner, qa) + "Q" + P(inner * (Math.abs(qa - qb) < 0.6 ? 0.72 : 0.12), (qa + qb) / 2) + " " + P(inner, qb);
      var one = tag("g", { "data-go": "event:" + e.key, "class": "dr-go", "data-arc": e.key }, title(e.name) +
        path(d, { fill: "none", stroke: on ? rules.colour.side_b : rules.colour.event, "stroke-width": on ? 3.4 : many ? 0.8 : 2, opacity: on ? 1 : many ? 0.45 : 0.85 }) +
        path(d, { fill: "none", stroke: "transparent", "stroke-width": many ? 3 : 10 }));
      if (on) { last = one; } else { body += one; }
    });
    return { svg: whole(W, W, v.title || "", title(rules.label.placed_by_share_circle) + out + body + last, noCopies(v, { "data-drawing": "circle", "data-events": v.events.length })) };
  }

  var api = { copyKey: copyKey, copyColour: copyColour, genome: genome, chromosome: chromosome, geneExons: geneExons, stretch: stretch, event: event, circle: circle, exonName: exonName, shareOf: shareOf, atShare: atShare,
              median: median, bases: bases, thousands: thousands, escape: esc, filled: filled, endText: endText, placeText: placeText,
              tools: { tag: tag, title: title, text: text, rect: rect, line: line, path: path, whole: whole, n1: n1, n2: n2 } };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; }
  root.ReportDrawings = api;
})(typeof window === "undefined" ? globalThis : window);
