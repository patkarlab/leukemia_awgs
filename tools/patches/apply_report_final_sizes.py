#!/usr/bin/env python3
"""
Part E of docs/layout_drawing/v4/WORK.md: the size of every drawing of the final report, saved with the selection, with words that stay readable
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/assets/css/final_report.css": [
        ('''.fr-drawing svg { display: block; max-width: 100%; height: auto; }
.fr-drawing[data-drawing-of="circle"] svg { width: 62%; }
''',
         '''.fr-drawing svg { display: block; width: 100%; height: auto; }
.fr-drawing svg.fr-chart { width: auto; max-width: 100%; }
.fr-beside { display: inline-block; vertical-align: top; box-sizing: border-box; padding-right: 11px; }
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.fr-drawing { position: relative; }
''',
         '''.fr-drawing { position: relative; }
/* the size of a drawing: the handle at its corner, and the buttons */
.fr-grip { position: absolute; right: -7px; bottom: -7px; width: 16px; height: 16px; border: 2px solid #fff; border-radius: 4px; background: var(--cr-link); box-shadow: 0 0 0 1px var(--cr-link); cursor: nwse-resize; touch-action: none; z-index: 3; }
.fr-beside .fr-grip { right: 2px; }
.fr-grip:focus-visible { outline: 3px solid #e0a526; outline-offset: 2px; }
.fr-sizes { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; margin-top: 3px; font-size: 12px; color: #45515d; }
.fr-sizes .cr-button { padding: 1px 8px; min-height: 0; font-size: 12px; line-height: 1.4; }
.fr-sizes .cr-button[aria-pressed="true"] { background: var(--cr-link); color: #fff; }
.fr-size-now { margin-left: auto; }
'''),
    ],
    "bin/report_builder/assets/js/report_drawings.js": [
        ('''  /* What each colour means; gives the width it took. */
  function copyKeyLine(rules, x, y, size) {
    var out = "", at = x;
''',
         '''  /* What each colour means, in as many lines as it takes up to `right`: {svg, more: the height of the lines after the first}. */
  function copyKeyLine(rules, x, y, size, right) {
    var out = "", at = x, first = y;
'''),
        ('''      var words = rules.label["copies_" + k[0].replace(" ", "_")];
''',
         '''      var words = rules.label["copies_" + k[0].replace(" ", "_")];
      if (at > x && at + 13 + wide(words, size) > right) { at = x; y += size + 5; }
'''),
        ('''    return tag("g", { "data-key-line": "copies" }, out);
''',
         '''    return { svg: tag("g", { "data-key-line": "copies" }, out), more: y - first };
'''),
        ('''    out += copyKeyLine(rules, left, bottom + 32, 11.5);
    return { svg: whole(W, bottom + 42, v.title || "", out, { "data-drawing": "genome", "data-chosen": v.key }), at: at, perBase: perBase, left: left, right: right };
''',
         '''    var signs = copyKeyLine(rules, left, bottom + 32, 11.5, W);
    out += signs.svg;
    return { svg: whole(W, bottom + 42 + signs.more, v.title || "", out, { "data-drawing": "genome", "data-chosen": v.key }), at: at, perBase: perBase, left: left, right: right };
'''),
        ('''    for (var m = 0; m * 1e6 <= c.length; m += stepMb) { out += text(left + m * 1e6 * per, foot, m + (m ? "" : " Mb"), { size: 10.5, fill: SOFT, anchor: m ? "middle" : "start" }); }
    out += copyKeyLine(rules, left, foot + 18, 11);
    return { svg: whole(W, foot + 28, v.title || "", out, { "data-drawing": "chromosome", "data-chrom": c.name, "data-chosen": v.key, "data-bins": v.small ? "small" : "large" }), left: left, right: right, perBase: per };
''',
         '''    for (var m = 0; m * 1e6 <= c.length; m += stepMb) { out += text(left + m * 1e6 * per, foot, m + (m ? "" : " Mb"), { size: 10.5, fill: SOFT, anchor: m ? "middle" : "start", part: "tick" }); }
    var signs = copyKeyLine(rules, left, foot + 18, 11, W);
    out += signs.svg;
    return { svg: whole(W, foot + 28 + signs.more, v.title || "", out, { "data-drawing": "chromosome", "data-chrom": c.name, "data-chosen": v.key, "data-bins": v.small ? "small" : "large" }), left: left, right: right, perBase: per };
'''),
        ('''      var said = b.label, room = Math.max(x1 - x0, right - x0);
''',
         '''      var said = b.label, room = Math.max(x1 - x0, right - x0);
      while (said.indexOf(",") > 0 && wide(said, 11.5) > room) { said = said.slice(0, said.lastIndexOf(",")); }   /* the last things first; all of it is in the title and the table */
'''),
        ('''      out += line(X(p), foot - 10, X(p), foot - 6, HAIR, 1) + text(X(p), foot + 5, thousands(p), { size: 10.5, fill: SOFT, anchor: X(p) > right - 40 ? "end" : X(p) < left + 40 ? "start" : "middle" });
''',
         '''      out += line(X(p), foot - 10, X(p), foot - 6, HAIR, 1) + text(X(p), foot + 5, thousands(p), { size: 10.5, fill: SOFT, anchor: X(p) > right - 40 ? "end" : X(p) < left + 40 ? "start" : "middle", part: "tick" });
'''),
        ('''    out += line(x + w + 8, y - 2, breakAt - 6, y - 2, SOFT, 1) + path("M" + n1(x + w + 13) + " " + n1(y - 5) + "l-5 3l5 3M" + n1(breakAt - 11) + " " + n1(y - 5) + "l5 3l-5 3", { fill: "none", stroke: SOFT });
''',
         '''    if (breakAt - x - w > wide(bases(end.distance), 12)) { out += line(x + w + 8, y - 2, breakAt - 6, y - 2, SOFT, 1) + path("M" + n1(x + w + 13) + " " + n1(y - 5) + "l-5 3l5 3M" + n1(breakAt - 11) + " " + n1(y - 5) + "l5 3l-5 3", { fill: "none", stroke: SOFT }); }
'''),
        ('''    out += text(x + whole1 + 20, y + 6, placeText(a.pos <= b.pos ? a : b), { size: 12 }) + text(x + whole1 + 20, y + 22, (m.kind === "insertion" ? "" : filled(rules.label.to, { place: thousands(Math.max(a.pos, b.pos)), size: bases(Math.abs(b.pos - a.pos)) })), { size: 12, fill: SOFT });
''',
         '''    /* where it lies: beside the chromosome, or under it where the drawing is narrow */
    var beside = W - x - whole1 - 20 > 180, sx = beside ? x + whole1 + 20 : x, sy = beside ? y + 6 : y + 42;
    y += beside ? 0 : 36;
    out += text(sx, sy, placeText(a.pos <= b.pos ? a : b), { size: 12 }) + text(sx, sy + 16, (m.kind === "insertion" ? "" : filled(rules.label.to, { place: thousands(Math.max(a.pos, b.pos)), size: bases(Math.abs(b.pos - a.pos)) })), { size: 12, fill: SOFT });
'''),
    ],
    "bin/report_builder/assets/js/report_engine.js": [
        ('''     * drawing starts outside it, and including a finding includes none. */
    this.drawings = Object.create(null);
''',
         '''     * drawing starts outside it, and including a finding includes none. */
    this.drawings = Object.create(null);
    /* The sizes the reader gave them in the final report: {id: percent of the width of the page}. */
    this.sizes = Object.create(null);
'''),
        ('''      this.drawings = Object.create(null);
''',
         '''      this.drawings = Object.create(null);
      this.sizes = Object.create(null);
'''),
        ('''    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }
''',
         '''    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }
    if (Object.keys(this.sizes).length) { out.drawing_sizes = Object.assign({}, this.sizes); }
'''),
        ('''    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });
''',
         '''    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });
    var sizes = data.drawing_sizes && typeof data.drawing_sizes === "object" ? data.drawing_sizes : {};
    Object.keys(sizes).forEach(function (id) { if (typeof sizes[id] === "number" && sizes[id] > 0 && sizes[id] <= 100) { selection.sizes[id] = Math.round(sizes[id]); } });
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''  /* With `once` the chart is drawn a single time at the width of a printed
   * page, for the final report, and once() is called. */
  function ChartFrame(root, chart, once) {
''',
         '''  /* With `once` the chart is drawn a single time, for the final report, at `width` or
   * the width of a printed page, and once() is called. */
  function ChartFrame(root, chart, once, width) {
'''),
        ('''    if (once) { this.paper = true; }
''',
         '''    if (once) { this.paper = true; this.width = width; }
'''),
        ('''    var width = this.paper ? PAPER : this.root.clientWidth;
''',
         '''    var width = this.width || (this.paper ? PAPER : this.root.clientWidth);
'''),
        ('''    var narrow = width < 700 && !this.paper, wide = panels.length > 1 && !narrow ? Math.floor((width - 16) / 2) : Math.min(width, 760);
''',
         '''    var narrow = width < (this.paper ? 520 : 700), wide = panels.length > 1 && !narrow ? Math.floor((width - 16) / 2) : Math.min(width, 760);
'''),
        ('''          return { id: d.id, title: d.title, said: [d.chosen, d.note].filter(Boolean), caption: d.caption || "", svg: d.svg };
''',
         '''          return { id: d.id, title: d.title, said: [d.chosen, d.note].filter(Boolean), caption: d.caption || "", size: d.size, svg: d.svg };
'''),
        ('''      } })]));
  }

  function onScreen(page, report, made) {
''',
         '''      } })]));
  }

  /* Under each drawing its sizes, and at its corner the handle that draws it larger or smaller. */
  function sizeTools(page) {
    var labels = manifest.labels || {}, sizes = (manifest.final || {}).sizes;
    if (!sizes || !panels) { return; }
    Array.prototype.forEach.call(page.querySelectorAll("figure[data-drawing-of]"), function (figure) {
      var id = figure.getAttribute("data-drawing-of"), holder = figure.closest("[data-size]"), size = Number(holder.getAttribute("data-size")), named = shownWords(figure.querySelector("figcaption b") || figure);
      function held(n) { return Math.min(100, Math.max(sizes.least, Math.round(n))); }
      function put(n, again) {
        n = held(n);
        focusAgain('figure[data-drawing-of="' + id + '"] ' + again);
        if (n === size) { holder.style.width = n + "%"; return; }
        selection.sizes[id] = n;
        remember(); openFinal();
      }
      var grip = el("span", { class: "fr-screen fr-grip", role: "slider", tabindex: "0", "aria-label": labels.final_size_grip + " " + named, title: labels.final_size_grip,
        "aria-valuemin": String(sizes.least), "aria-valuemax": "100", "aria-valuenow": String(size), "aria-valuetext": size + " %" });
      grip.addEventListener("keydown", function (ev) {
        var way = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[ev.key];
        if (way) { ev.preventDefault(); put(size + way * sizes.step, ".fr-grip"); }
      });
      grip.addEventListener("pointerdown", function (ev) {
        var box = holder.getBoundingClientRect(), whole = box.width * 100 / size, now = size;
        ev.preventDefault();
        grip.setPointerCapture(ev.pointerId);
        function move(e) { now = held((e.clientX - box.left) / whole * 100); holder.style.width = now + "%"; shown.textContent = now + " %"; }
        function end(e) { grip.removeEventListener("pointermove", move); grip.removeEventListener("pointerup", end); grip.removeEventListener("pointercancel", end); put(e.type === "pointerup" ? now : size, ".fr-grip"); }
        grip.addEventListener("pointermove", move); grip.addEventListener("pointerup", end); grip.addEventListener("pointercancel", end);
      });
      var shown = el("span", { class: "fr-size-now", text: size + " %" });
      figure.appendChild(grip);
      figure.appendChild(el("div", { class: "fr-screen fr-sizes", role: "group", "aria-label": labels.final_size + ": " + named }, [el("span", { text: labels.final_size + ":" })].concat(sizes.choices.map(function (n) {
        return el("button", { type: "button", class: "cr-button", "data-size-to": String(n), "aria-pressed": String(n === size), text: n + " %", onclick: function () { put(n, '[data-size-to="' + n + '"]'); } });
      }), [el("span", { text: labels.final_size_or }), shown])));
    });
  }

  function onScreen(page, report, made) {
    sizeTools(page);
'''),
        ('''      drawChart: function (holder, chart, done) { return new ChartFrame(holder, chart, done); }
''',
         '''      drawChart: function (holder, chart, done, width) { return new ChartFrame(holder, chart, done, width); }
'''),
    ],
    "bin/report_builder/assets/js/report_panels.js": [
        ('''    var PRINT = 850;                       /* the width a drawing is made at for the final report, in px */
''',
         '''    var PRINT = 850;                       /* the width a chart is drawn at before it is cut to its size in the final report, in px */
    var PAPER = 718, GROW = 1.11;          /* the width of the paper within its margins, in px; and so much wider a drawing is made */
'''),
        ('''    function chartText(id, done) {
''',
         '''    function chartText(id, wide, done) {
'''),
        ('''        var x = 0, y = 0, inner = "";
''',
         '''        var x = 0, y = 0, inner = "", lines = 1;
'''),
        ('''          if (x && x + w > PRINT) { x = 0; y += 18; }
''',
         '''          if (x && x + w > wide) { x = 0; y += 18 * lines; }
          lines = Math.max(1, Math.ceil((w - 16) / wide));
'''),
        ('''        return inner ? '<svg class="fr-chart" font-family="system-ui, sans-serif" width="' + PRINT + '" height="' + (y + 18) + '" viewBox="0 0 ' + PRINT + " " + (y + 18) + '">' + inner + "</svg>" : "";
''',
         '''        return inner ? '<svg class="fr-chart" font-family="system-ui, sans-serif" width="' + wide + '" height="' + (y + 18 * lines) + '" viewBox="0 0 ' + wide + " " + (y + 18 * lines) + '">' + inner + "</svg>" : "";
'''),
        ('''      var holder = el("div", { class: "cr-offstage" });
''',
         '''      var holder = el("div", { class: "cr-offstage", style: "width: " + wide + "px" });
'''),
        ('''      P.drawChart(holder, chart, function () { take(holder); document.body.removeChild(holder); });
''',
         '''      P.drawChart(holder, chart, function () { take(holder); document.body.removeChild(holder); }, wide);
    }

    /* Words wider than their drawing go on in further lines; the drawing gets the height they need. */
    function folded(svg, t, scale) {
      t.setAttribute("text-anchor", "start");
      var frame = svg.getBoundingClientRect(), b = t.getBoundingClientRect(), from = b.left - frame.left < frame.width * 0.3 ? Math.max(b.left, frame.left + 2) : frame.left + 2, x = String(Math.round((parseFloat(t.getAttribute("x")) + (from - b.left) / scale) * 10) / 10);
      var size = parseFloat(t.getAttribute("font-size")) || 12, words = t.textContent.split(" "), most = Math.floor(t.textContent.length * (frame.right - from - 2) / b.width), lines = [""];
      words.forEach(function (w) {
        if (lines[lines.length - 1] && (lines[lines.length - 1] + " " + w).length > most) { lines.push(""); }
        lines[lines.length - 1] += (lines[lines.length - 1] ? " " : "") + w;
      });
      t.textContent = "";
      lines.forEach(function (l, i) {
        var part = document.createElementNS(svg.namespaceURI, "tspan");
        part.setAttribute("x", x); if (i) { part.setAttribute("dy", String(Math.round(size * 12) / 10)); }
        part.textContent = l; t.appendChild(part);
      });
      var box = svg.viewBox.baseVal, foot = Math.ceil((t.getBoundingClientRect().bottom - frame.top) / scale) + 2;
      if (foot > box.height) { svg.setAttribute("viewBox", "0 0 " + box.width + " " + foot); }
    }

    /* The words of a drawing that prints `room` px wide: none smaller than the size on paper
     * the rules ask for. What touches another then moves up or down by its own height, and is
     * left out where there is no room; what runs over an edge moves in. */
    function legible(svg, room) {
      var holder = el("div", { class: "cr-offstage fr-drawing", style: "width: " + room + "px; position: absolute; margin: 0" }), least = ((manifest.final.sizes || {}).words || 0) / 0.75, any = false;
      holder.innerHTML = svg;
      document.body.appendChild(holder);
      Array.prototype.forEach.call(holder.querySelectorAll("svg"), function (one) {
        var box = one.getBoundingClientRect(), scale = box.width / one.viewBox.baseVal.width, kept = [];
        if (!scale) { return; }
        /* What is drawn and small enough to be hidden by a word that moves over it. */
        var marks = Array.prototype.map.call(one.querySelectorAll("rect, path, circle, line"), function (n) { return n.getAttribute("fill") === "transparent" || n.getAttribute("stroke") === "transparent" ? null : n.getBoundingClientRect(); })
          .filter(function (b) { return b && b.width * b.height < box.width * box.height * 0.2; });
        function hides(b) { return marks.filter(function (m) { return b.x0 < m.right && m.left < b.x1 && b.y0 < m.bottom && m.top < b.y1; }).length; }
        function place(t) { var b = t.getBoundingClientRect(), slack = b.height * 0.18; return { x0: b.left, x1: b.right, y0: b.top + slack, y1: b.bottom - slack }; }
        function touches(b) { return kept.some(function (k) { return b.x0 < k.x1 + 2 && k.x0 < b.x1 + 2 && b.y0 < k.y1 - 0.5 && k.y0 < b.y1 - 0.5; }); }
        function by(b, y) { return { x0: b.x0, x1: b.x1, y0: b.y0 + y, y1: b.y1 + y }; }
        Array.prototype.forEach.call(one.querySelectorAll("text"), function (t) {
          var size = parseFloat(t.getAttribute("font-size")) || 12, b, high, free;
          if (size * scale < least) { t.setAttribute("font-size", String(Math.ceil(least / scale * 10) / 10)); any = true; }
          b = place(t);
          if (b.x1 === b.x0) { return; }
          if (b.x1 - b.x0 > box.width && !t.children.length && !t.getAttribute("transform")) { folded(one, t, scale); b = place(t); any = true; }
          var over = b.x0 < box.left ? box.left - b.x0 : b.x1 > box.right ? box.right - b.x1 : 0;
          if (over && !t.getAttribute("transform")) { t.setAttribute("x", String(Math.round((parseFloat(t.getAttribute("x")) + over / scale) * 10) / 10)); b = place(t); any = true; }
          if (touches(b)) {
            high = b.y1 - b.y0 + 1;
            free = t.getAttribute("transform") || t.children.length || ["tick", "axis"].indexOf(t.getAttribute("data-part")) >= 0 || t.classList.contains("ch-axis") ? [] : [-high, high].filter(function (y) { var m = by(b, y); return m.y0 > box.top && m.y1 < box.bottom && !touches(m); }).sort(function (p, q) { return hides(by(b, p)) - hides(by(b, q)); });
            any = true;
            if (!free.length) { t.parentNode.removeChild(t); return; }
            t.setAttribute("y", String(Math.round((parseFloat(t.getAttribute("y")) + free[0] / scale) * 10) / 10));
            b = by(b, free[0]);
          }
          kept.push(b);
        });
      });
      svg = any ? holder.innerHTML : svg;
      document.body.removeChild(holder);
      return svg;
'''),
        ('''        var a = about(id);
''',
         '''        var a = about(id);
        var size = root.ReportSheet.sizeOf(manifest, P.selection().sizes[id], id), room = PAPER * size / 100 - (size <= root.ReportSheet.BESIDE ? 11 : 0), wide = Math.round(room * GROW);
'''),
        ('''            a = about(id);
''',
         '''            a = about(id);
            svg = legible(svg, room);
'''),
        ('''                       findings: a.findings, under_choice: a.under_choice || null, hypothesis: a.follows ? key() : null, chosen: a.follows ? chosenWords() : "", svg: svg });
''',
         '''                       findings: a.findings, under_choice: a.under_choice || null, hypothesis: a.follows ? key() : null, chosen: a.follows ? chosenWords() : "", size: size, svg: svg });
'''),
        ('''        if (a.kind === "chart") { chartText(a.name, one); return; }
        prepare(id, function (problem) { one(problem ? null : make(id, PRINT, { print: true }), a.kind === "circle" ? rules.label.placed_by_share_circle : ""); });
''',
         '''        if (a.kind === "chart") { chartText(a.name, wide, one); return; }
        prepare(id, function (problem) { one(problem ? null : make(id, wide, { print: true }), a.kind === "circle" ? rules.label.placed_by_share_circle : ""); });
'''),
        ('''            if (d.id === one.id) { ["title", "note", "tab", "findings", "under_choice", "hypothesis", "chosen", "svg"].forEach(function (n) { one[n] = d[n]; }); }
''',
         '''            if (d.id === one.id) { ["title", "note", "tab", "findings", "under_choice", "hypothesis", "chosen", "size", "svg"].forEach(function (n) { one[n] = d[n]; }); }
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''  var DRAWING = "drawing:";
''',
         '''  var DRAWING = "drawing:";
  var BESIDE = 50;        /* percent: drawings up to this size stand side by side */

  /* The size of a drawing in percent of the width of the page: the reader's, or the one it
   * starts with (final.sizes). (size_of of final_sheet.py.) */
  function sizeOf(manifest, own, name) {
    var sizes = (manifest.final || {}).sizes || { least: 100, of: {} };
    return Math.floor(Math.min(100, Math.max(sizes.least, typeof own === "number" ? own : name in sizes.of ? sizes.of[name] : 100)));
  }
'''),
        ('''        }
      });
      return out;
    }
''',
         '''        }
      });
      return out;
    }
    /* What holds a drawing, at the size of the drawing; small ones stand side by side. */
    function sized(d, name, attributes) {
      var size = sizeOf(manifest, d.size, d.id);
      return Object.assign({ "class": name + (size <= BESIDE ? " fr-beside" : ""), "data-size": String(size) }, size < 100 ? { style: "width: " + size + "%" } : {}, attributes);
    }
'''),
        ('''      return ["figure", Object.assign({ "class": "fr-drawing", "data-drawing-of": d.id }, inside ? { "data-cut": "block:" + DRAWING + d.id } : {}), [{ svg: d.svg }, text("drawing:" + d.id, "figcaption", {}, [["b", {}, [d.title]], under])]];
''',
         '''      var held = { "data-drawing-of": d.id };
      return ["figure", inside ? sized(d, "fr-drawing", Object.assign(held, { "data-cut": "block:" + DRAWING + d.id })) : Object.assign({ "class": "fr-drawing" }, held), [{ svg: d.svg }, text("drawing:" + d.id, "figcaption", {}, [["b", {}, [d.title]], under])]];
'''),
        ('''      below[home].push([DRAWING + d.id, ["section", { "class": "fr-part fr-picture", "data-part": "drawings", "data-block": DRAWING + d.id }, [figure(d)]]]);
''',
         '''      below[home].push([DRAWING + d.id, ["section", sized(d, "fr-part fr-picture", { "data-part": "drawings", "data-block": DRAWING + d.id }), [figure(d)]]]);
'''),
        ('''  return { sheet: sheet, whole: whole, plain: plain, runNodes: runNodes, saidIn: saidIn, arranged: arranged, keeps: keeps, fitted: fitted, fitStyle: fitStyle, build: build, cellNodes: cellNodes };
''',
         '''  return { sheet: sheet, whole: whole, plain: plain, runNodes: runNodes, saidIn: saidIn, arranged: arranged, keeps: keeps, fitted: fitted, fitStyle: fitStyle, sizeOf: sizeOf, BESIDE: BESIDE, build: build, cellNodes: cellNodes };
'''),
    ],
    "bin/report_builder/assets/js/report_tool_pictures.js": [
        ('''  function scale(x, y, w, rules, left, middle, right, name) {
''',
         '''  function scale(x, y, w, rules, left, middle, right, name, total) {
'''),
        ('''    for (i = 0; i < n; i += 1) { out += rect(x + w * i / n, y, w / n + 0.4, 9, colourOf(i - rules.tool_colour_steps, rules)); }
''',
         '''    for (i = 0; i < n; i += 1) { out += rect(x + w * i / n, y, w / n + 0.4, 9, colourOf(i - rules.tool_colour_steps, rules)); }
    var under = x + w + 10 + name.length * 6 > total;         /* a narrow drawing has the words under the colours */
'''),
        ('''      text(x + w, y + 21, right, { size: 11, fill: SOFT, anchor: "end" }) + text(x + w + 10, y + 9, name, { size: 11, fill: SOFT, part: "scale" });
''',
         '''      text(x + w, y + 21, right, { size: 11, fill: SOFT, anchor: "end" }) + text(under ? x : x + w + 10, under ? y + 36 : y + 9, name, { size: 11, fill: SOFT, part: "scale" });
'''),
        ('''    var rules = v.rules, w = rules.label, both = ends(v.rows, rules.tool_genes), W = v.width, columns = W < 760 ? 3 : 4, gap = 22, cw = (W - 8 - gap * (columns - 1)) / columns;
''',
         '''    var rules = v.rules, w = rules.label, both = ends(v.rows, rules.tool_genes), W = v.width, columns = W < 360 ? 1 : W < 560 ? 2 : W < 760 ? 3 : 4, gap = 22, cw = (W - 8 - gap * (columns - 1)) / columns;
'''),
        ('''      out += text(4, y, fill(side[1], { n: list.length }), { size: 13, weight: 700, part: "heading" });
''',
         '''      out += text(4, y, fill(side[1], { n: list.length }), { size: 13, weight: 700, part: "heading" });
      y += lines(fill(side[1], { n: list.length }), 13.5, W);
'''),
        ('''    var s = v.signature, rules = v.rules, w = rules.label, W = v.width, cells = bytes(s.cells), n = s.n, nameW = 118, own = 14, x0 = nameW, room = W - nameW - 8 - own - 4;
''',
         '''    var s = v.signature, rules = v.rules, w = rules.label, W = v.width, cells = bytes(s.cells), n = s.n, nameW = Math.min(118, W * 0.32), own = 14, x0 = nameW, room = W - nameW - 8 - own - 4;
'''),
        ('''    out += text(right ? middle - 9 : middle + 9, 13, fill(w.tool_sample_at, { score: n2(s.own), place: s.place, n: D.thousands(n), percentile: known(s.percentile) ? n1(s.percentile) : "?" }), { size: 12, weight: 600, anchor: right ? "end" : "start", part: "sample-says" });
''',
         '''    var place_ = fill(w.tool_sample_at, { score: n2(s.own), place: s.place, n: D.thousands(n), percentile: known(s.percentile) ? n1(s.percentile) : "?" }), lift = lines(place_, 12, W);
    var says = lift ? text(4, 13, place_, { size: 12, weight: 600, part: "sample-says" }) : text(right ? middle - 9 : middle + 9, 13, fill(w.tool_sample_at, { score: n2(s.own), place: s.place, n: D.thousands(n), percentile: known(s.percentile) ? n1(s.percentile) : "?" }), { size: 12, weight: 600, anchor: right ? "end" : "start", part: "sample-says" });
'''),
        ('''    var span_ = rules.tool_z_span;
    out += s.unit.of === "share" ? scale(x0, H + 14, 180, rules, "0", "0.5", "1", w.tool_scale_share) : scale(x0, H + 14, 180, rules, "≤ −" + span_, "0", "≥ +" + span_, w.tool_scale_z);
    out += text(x0, H + 54, fill(w.tool_rows_say, { n: D.thousands(n) }), { size: 11, fill: SOFT });
    return { svg: whole(W, H + 62, v.title, out, { "data-drawing": "signature", "data-signature": s.key }),
             drawn: { place: s.place, own: s.rows.map(function (r) { return r.own; }), cells: cells } };
''',
         '''    var span_ = rules.tool_z_span, wideScale = Math.min(180, W - x0 - 12);
    out += s.unit.of === "share" ? scale(x0, H + 14, wideScale, rules, "0", "0.5", "1", w.tool_scale_share, W) : scale(x0, H + 14, wideScale, rules, "≤ −" + span_, "0", "≥ +" + span_, w.tool_scale_z, W);
    out += text(x0, H + (W < 560 ? 70 : 54), fill(w.tool_rows_say, { n: D.thousands(n) }), { size: 11, fill: SOFT });
    return { svg: whole(W, H + (W < 560 ? 78 : 62) + lift, v.title, says + (lift ? tag("g", { transform: "translate(0 " + lift + ")" }, out) : out), { "data-drawing": "signature", "data-signature": s.key }),
             drawn: { place: s.place, own: s.rows.map(function (r) { return r.own; }), cells: cells } };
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
'''),
        ('''    var total = v.rows.length * rowH + groups.length * 30, ys = [0, 0], c = 0, top = 34, nameW = 74, saysW = 88, room = cw - nameW - saysW;
''',
         '''    /* what the marks mean */
    var signs = meaning([[26, function (x, y) { return rect(x, y - 4, 20, 9, GRID, { stroke: HAIR, "stroke-width": 1, rx: 2 }); }, w.tool_key_reference],
      [26, function (x, y) { return line(x + 10, y - 8, x + 10, y + 8, INK, 1.5, { "stroke-dasharray": "3 2" }); }, w.tool_key_line]].concat(["below", "borderline", "above"].map(function (s) {
        return [26, function (x, y) { return tag("circle", { cx: n1(x + 12), cy: y, r: 4.5, fill: sideColour(s, rules) }); }, w["tool_reads_" + s]];
      })), W, 13);
    out += signs.svg;
    var total = v.rows.length * rowH + groups.length * 30, ys = [0, 0], c = 0, top = 34 + signs.more, nameW = 74, saysW = 88, room = cw - nameW - saysW;
'''),
        ('''    /* what the marks mean */
    var y1 = 13, k = 4;
    function sign(mark, words) { out += mark + text(k + 26, y1 + 4, words, { size: 11, fill: SOFT }); k += 26 + words.length * 6.1 + 14; }
    sign(rect(k, y1 - 4, 20, 9, GRID, { stroke: HAIR, "stroke-width": 1, rx: 2 }), w.tool_key_reference);
    sign(line(k + 10, y1 - 8, k + 10, y1 + 8, INK, 1.5, { "stroke-dasharray": "3 2" }), w.tool_key_line);
    ["below", "borderline", "above"].forEach(function (s) { sign(tag("circle", { cx: n1(k + 12), cy: y1, r: 4.5, fill: sideColour(s, rules) }), w["tool_reads_" + s]); });
''',
         ''''''),
        ('''    var rules = v.rules, w = rules.label, W = v.width, columns = Math.max(2, Math.min(4, Math.floor(W / 210))), gap = 14, cw = (W - 8 - gap * (columns - 1)) / columns, box = cw - 44, high = box + 48, out = "", seen = [], drawn = [], times = rules.tool_group_spread;
''',
         '''    var rules = v.rules, w = rules.label, W = v.width, columns = Math.max(2, Math.min(4, Math.floor(W / 210))), gap = 14, cw = (W - 8 - gap * (columns - 1)) / columns, box = cw - 44, high = box + 48, out = "", seen = [], drawn = [], times = rules.tool_group_spread;
    v.tube.plots.forEach(function (p) { p.groups.forEach(function (g) { if (seen.indexOf(g[0]) < 0) { seen.push(g[0]); } }); });
    var signs = meaning([[18, function (x, y) { return tag("circle", { cx: n1(x + 7), cy: y, r: 5, fill: INK }); }, w.tool_key_sample]].concat(seen.map(function (g) {
      return [18, function (x, y) { return tag("circle", { cx: n1(x + 7), cy: y, r: 6, fill: rules.colour["tool_group_" + g] || LINE, "fill-opacity": 0.13, stroke: rules.colour["tool_group_" + g] || LINE, "stroke-width": 1.2 }); }, w["tool_group_" + g] || g];
    }), [[18, function (x, y) { return line(x, y, x + 14, y, INK, 1, { "stroke-dasharray": "3 3" }); }, w.tool_key_line]]), W, 11), top = 30 + signs.more;
    out += signs.svg;
'''),
        ('''      var x0 = 4 + (i % columns) * (cw + gap) + 38, y0 = 30 + Math.floor(i / columns) * (high + 8), part = "";
''',
         '''      var x0 = 4 + (i % columns) * (cw + gap) + 38, y0 = top + Math.floor(i / columns) * (high + 8), part = "";
'''),
        ('''        if (seen.indexOf(g[0]) < 0) { seen.push(g[0]); }
''',
         ''''''),
        ('''    var k = 4;
    function sign(mark, words) { out += mark + text(k + 18, 15, words, { size: 11, fill: SOFT }); k += 18 + words.length * 6.1 + 14; }
    sign(tag("circle", { cx: n1(k + 7), cy: 11, r: 5, fill: INK }), w.tool_key_sample);
    seen.forEach(function (g) { sign(tag("circle", { cx: n1(k + 7), cy: 11, r: 6, fill: rules.colour["tool_group_" + g] || LINE, "fill-opacity": 0.13, stroke: rules.colour["tool_group_" + g] || LINE, "stroke-width": 1.2 }), w["tool_group_" + g] || g); });
    sign(line(k, 11, k + 14, 11, INK, 1, { "stroke-dasharray": "3 3" }), w.tool_key_line);
    var H = 30 + Math.ceil(v.tube.plots.length / columns) * (high + 8);
''',
         '''    var H = top + Math.ceil(v.tube.plots.length / columns) * (high + 8);
'''),
        ('''    var p = v.plane, w = v.rules.label, W = v.width, side = 222, bw = W - 40 - side, high = Math.min(bw * 0.72, 520), x0 = 40, y0 = 8, out = "", n = 0;
''',
         '''    var p = v.plane, w = v.rules.label, W = v.width, under = W < 560, side = 222, bw = W - 40 - (under ? 12 : side), high = Math.min(bw * 0.72, 520), x0 = 40, y0 = 8, out = "", n = 0;
'''),
        ('''    var kx = x0 + bw + 16, ky = y0 + 12;
''',
         '''    var kx = under ? x0 : x0 + bw + 16, ky = under ? y0 + high + 54 : y0 + 12;
'''),
        ('''    return { svg: whole(W, y0 + high + 40, v.title, out, { "data-drawing": "map", "data-plane": p.id }), drawn: { own: p.own, groups: p.groups.map(function (g) { return [g.name, g.points.length]; }) } };
''',
         '''    return { svg: whole(W, under ? ky + (n ? 34 : 12) : y0 + high + 40, v.title, out, { "data-drawing": "map", "data-plane": p.id }), drawn: { own: p.own, groups: p.groups.map(function (g) { return [g.name, g.points.length]; }) } };
'''),
        ('''    var rules = v.rules, w = rules.label, W = v.width, nameW = Math.min(250, W * 0.3), groupW = Math.min(170, W * 0.2), room = W - nameW - groupW - 110, y = 26, out = "", most = 0;
''',
         '''    var rules = v.rules, w = rules.label, W = v.width, small = W < 500, nameW = Math.min(250, W * (small ? 0.45 : 0.3)), groupW = small ? 0 : Math.min(170, W * 0.2), room = W - nameW - groupW - (small ? 62 : 110), y = 26, out = "", most = 0;
'''),
        ('''      part += text(W - 4, m + 4, short(r.group || "", groupW, 11), { size: 11, fill: SOFT, anchor: "end" });
''',
         '''      if (!small) { part += text(W - 4, m + 4, short(r.group || "", groupW, 11), { size: 11, fill: SOFT, anchor: "end" }); }
'''),
    ],
    "bin/report_builder/build_report.py": [
        ('''        raise BuildError(f"the karyotype records of the final report cannot be read: {exc!r}") from exc
''',
         '''        raise BuildError(f"the karyotype records of the final report cannot be read: {exc!r}") from exc


def final_sizes(cfg):
    """The sizes of a drawing of the final report, in percent of the width of the page
    (report_drawing_rules.tsv): {choices, least, step, of: {drawing: the size it starts with}, words: points}."""
    rules = drawings.read_rules(cfg.assets) or {}
    return {"choices": rules.get("final_sizes") or [100], "least": rules.get("final_size_least") or 100, "step": rules.get("final_size_step") or 1,
            "of": rules.get("final_size") or {}, "words": rules.get("final_words") or 0}
'''),
        ('''            final_copies(cfg, inputs, rule_files), manifest["labels"].get("final_filter_off", "")) if final is not None else None
''',
         '''            final_copies(cfg, inputs, rule_files), manifest["labels"].get("final_filter_off", ""), final_sizes(cfg)) if final is not None else None
'''),
    ],
    "bin/report_builder/check_report.py": [
        ('''            (manifest.get("labels") or {}).get("final_filter_off", ""))))
''',
         '''            (manifest.get("labels") or {}).get("final_filter_off", ""), build_report.final_sizes(cfg))))
'''),
    ],
    "bin/report_builder/drawings.py": [
        ('''               "drivers_shown", "genes_of_change", "tool_genes", "tool_colour_steps")
NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within", "tool_z_span", "tool_group_spread")
OF = ("colour", "copies", "ink", "tint", "level", "label", "word", "call")
''',
         '''               "drivers_shown", "genes_of_change", "tool_genes", "tool_colour_steps", "final_size_least", "final_size_step")
NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within", "tool_z_span", "tool_group_spread", "final_words")
OF = ("colour", "copies", "ink", "tint", "level", "label", "word", "call", "final_size")
'''),
        ('''            held, name = out[head], rest
''',
         '''            held, name = out[head], rest
            if head == "final_size":
                value = report_config.whole(value, f"{RULES_FILE}, {row['rule']}")
'''),
        ('''                value = number
''',
         '''                value = number
            elif name == "final_sizes":
                value = [report_config.whole(v.strip(), f"{RULES_FILE}, {name}") for v in value.split(",")]
'''),
        ('''                                                      "junction_both", "highlight_exon_needed", "x_chromosome") if n not in out]
''',
         '''                                                      "junction_both", "highlight_exon_needed", "x_chromosome", "final_sizes") if n not in out]
'''),
    ],
    "bin/report_builder/final_report.py": [
        ('''    title, said, caption, svg}], lacking: [id]}. One the file does not carry is
''',
         '''    title, said, caption, size, svg}], lacking: [id]}. One the file does not carry is
'''),
        ('''            "caption": str(d.get("caption") or ""), "svg": safe_drawing(str(d["svg"]), f"drawing {name}")}))
''',
         '''            "caption": str(d.get("caption") or ""), "size": d.get("size"), "svg": safe_drawing(str(d["svg"]), f"drawing {name}")}))
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''    return {"circle": held if held in CIRCLES else None, "big": big if isinstance(big, bool) else None}


''',
         '''    return {"circle": held if held in CIRCLES else None, "big": big if isinstance(big, bool) else None}


BESIDE = 50         # percent: drawings up to this size stand side by side


def size_of(manifest, own, name) -> int:
    """The size of a drawing in percent of the width of the page: the reader's, or the one it
    starts with (final.sizes). (sizeOf of report_sheet.js.)"""
    sizes = (manifest.get("final") or {}).get("sizes") or {"least": 100, "of": {}}
    held = own if isinstance(own, (int, float)) and not isinstance(own, bool) else sizes["of"].get(name, 100)
    return int(min(100, max(sizes["least"], held)))


'''),
        ('''    what the reader drew: {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, order: {blocks, rows}, the order the reader
''',
         '''    what the reader drew: {drawings: [{id, title, said, caption, size, svg}], gaps: {table: {key: text}}, order: {blocks, rows}, the order the reader
'''),
        ('''                out.append(text(f"follows:{table}", "p", {"class": "fr-small", "data-follows": table}, [filled(specs[other["table"]]["form"]["labels"]["follows_columns"], key=other["key"])]))
        return out

''',
         '''                out.append(text(f"follows:{table}", "p", {"class": "fr-small", "data-follows": table}, [filled(specs[other["table"]]["form"]["labels"]["follows_columns"], key=other["key"])]))
        return out

    def sized(d, name, attributes):
        """What holds a drawing, at the size of the drawing; small ones stand side by side."""
        size = size_of(manifest, d.get("size"), d["id"])
        return dict({"class": name + (" fr-beside" if size <= BESIDE else ""), "data-size": str(size)}, **({"style": f"width: {size}%"} if size < 100 else {}), **attributes)

'''),
        ('''        return ["figure", dict({"class": "fr-drawing", "data-drawing-of": d["id"]}, **({"data-cut": f"block:{DRAWING}{d['id']}"} if inside else {})), [
''',
         '''        held = {"data-drawing-of": d["id"]}
        return ["figure", sized(d, "fr-drawing", dict(held, **{"data-cut": f"block:{DRAWING}{d['id']}"})) if inside else dict({"class": "fr-drawing"}, **held), [
'''),
        ('''        below[home].append((DRAWING + d["id"], ["section", {"class": "fr-part fr-picture", "data-part": "drawings", "data-block": DRAWING + d["id"]}, [figure(d)]]))
''',
         '''        below[home].append((DRAWING + d["id"], ["section", sized(d, "fr-part fr-picture", {"data-part": "drawings", "data-block": DRAWING + d["id"]}), [figure(d)]]))
'''),
    ],
    "bin/report_builder/overview.py": [
        ('''def build_final(final, held, entries, stated, about, sheet=None, copies=None, filter_off="") -> dict:
''',
         '''def build_final(final, held, entries, stated, about, sheet=None, copies=None, filter_off="", sizes=None) -> dict:
'''),
        ('''        out["sections"] = [s for s in out["sections"] if s["tables"]]
''',
         '''        out["sections"] = [s for s in out["sections"] if s["tables"]]
    if sizes:
        out["sizes"] = sizes
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the size of drawings", ".the size of drawings.bak", EDITS))
