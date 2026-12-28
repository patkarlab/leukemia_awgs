#!/usr/bin/env python3
"""
Report: every part of the final report can be left out and put back. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/render_final_report.py": [
        ('''        "drawings": drawings["made"], "build": selection.get("build"), "order": final_sheet.order_of(selection), "tablets": final_sheet.tablets_of(selection),
''',
         '''        "drawings": drawings["made"], "build": selection.get("build"), "order": final_sheet.order_of(selection), "tablets": final_sheet.tablets_of(selection),
        "removed": final_sheet.removed_of(selection),
'''),
    ],
    "bin/report_builder/assets/css/final_report.css": [
        ('''.fr-page { margin: 0; }
''',
         '''.fr-page { margin: 0; }
.fr-page .fr-screen { display: none; }
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.fr-own > .fr-tick { margin: 0; justify-content: center; }
.fr-own > .fr-tick span { display: none; }
.fr-gene > .fr-tick { margin: 0 3px 0 0; }
.fr-gene > .fr-tick span { display: none; }
.fr-one > .fr-tick { float: right; margin: 0 0 0 6px; }
''',
         '''/* the small x that leaves a part out */
.fr-x { border: 0; background: none; padding: 0 4px; margin: 0 0 0 3px; font: 15px/1.1 system-ui, sans-serif; color: #7c8894; cursor: pointer; border-radius: 4px; vertical-align: baseline; }
.fr-x:hover, .fr-x:focus-visible { color: #b3261e; background: #fbeceb; }
.fr-one > .fr-x { float: right; margin: 0 0 0 6px; }
.fr-drawing > .fr-x, .fr-picture > .fr-x { position: absolute; right: 0; top: 0; z-index: 2; }
.fr-heading > .fr-x { align-self: center; }
/* beside a small piece it shows itself when the pointer or the keyboard is there */
:is(.fr-fields, .fr-quality, .fr-always, .fr-words, .fr-iscn, .fr-signed, .fr-caption, .fr-foot, .fr-fine) .fr-x { opacity: 0; position: absolute; margin: 0; }
:is(.fr-fields, .fr-quality, .fr-always, .fr-words, .fr-iscn, .fr-signed, .fr-caption, .fr-foot, .fr-fine) .fr-gene > .fr-x { opacity: 0.75; position: static; }
:is([data-cut], .fr-gene):hover > .fr-x, .fr-x:focus-visible { opacity: 1 !important; }
#final-tools { display: contents; }
.final-bar { position: sticky; top: 0; z-index: 20; flex-wrap: wrap; background: #fff; border-bottom: 1px solid var(--cr-line); margin: -1.25rem -1.5rem 1rem; padding: 0.55rem 1.5rem; }
.fr-removed { position: relative; font-size: 14px; }
.fr-removed > summary { cursor: pointer; padding: 5px 4px; }
.fr-removed-list { position: absolute; z-index: 21; min-width: 320px; max-width: 480px; max-height: 60vh; overflow: auto; background: #fff; border: 1px solid var(--cr-line); border-radius: 8px; padding: 8px 12px; box-shadow: 0 6px 18px rgba(23, 33, 43, 0.14); }
.fr-removed-list > div { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 3px 0; border-bottom: 1px solid #edf0f2; }
.fr-removed-list .cr-button { padding: 2px 10px; min-height: 0; font-size: 13px; line-height: 1.4; }
'''),
    ],
    "bin/report_builder/assets/js/report_engine.js": [
        ('''     * starting set: {parts: {part: {tablet: yes or no}}, rows: {"table|key": {...}}}. */
    this.tablets = { parts: {}, rows: {} };
  }
''',
         '''     * starting set: {parts: {part: {tablet: yes or no}}, rows: {"table|key": {...}}}. */
    this.tablets = { parts: {}, rows: {} };
    /* What the reader left out of the final report, by its name (report_sheet.js):
     * {name: "part" or "empty"}. What was left out because it held nothing ("empty")
     * comes back as soon as it holds something. The rows stay included. */
    this.removed = {};
  }

  Selection.prototype.leaveOut = function (name, empty) { this.removed[name] = empty ? "empty" : "part"; };
  /* Puts one part back, or without a name every part. */
  Selection.prototype.putBack = function (name) { if (name === undefined) { this.removed = {}; } else { delete this.removed[name]; } };
'''),
        ('''  Selection.prototype.setDrawing = function (id, on) {
''',
         '''  Selection.prototype.setDrawing = function (id, on) {
    this.putBack("block:drawing:" + id);
'''),
        ('''    if (!this.tables[table]) { this.tables[table] = new Map(); }
''',
         '''    if (!this.tables[table]) { this.tables[table] = new Map(); }
    this.putBack("row:" + table + "|" + key);
'''),
        ('''      this.standardOrder();
''',
         '''      this.standardOrder();
      this.putBack();
'''),
        ('''    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
''',
         '''    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
    if (Object.keys(this.removed).length) { out.removed = Object.assign({}, this.removed); }
'''),
        ('''        Object.keys(held[name] || {}).forEach(function (t) { if (typeof held[name][t] === "boolean") { selection.setTablet(level, name, t, held[name][t]); } });
      });
    });
''',
         '''        Object.keys(held[name] || {}).forEach(function (t) { if (typeof held[name][t] === "boolean") { selection.setTablet(level, name, t, held[name][t]); } });
      });
    });
    var gone = data.removed && typeof data.removed === "object" ? data.removed : {};
    Object.keys(gone).forEach(function (name) { if (gone[name] === "part" || gone[name] === "empty") { selection.removed[name] = gone[name]; } });
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order, tablets: selection.tablets };
''',
         '''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order, tablets: selection.tablets, removed: selection.removed };
'''),
        ('''    var page = window.ReportSheet.build(window.ReportSheet.sheet(manifest, report, said), document);
''',
         '''    var made = window.ReportSheet.whole(manifest, report, said), page = window.ReportSheet.build(made.page, document);
'''),
        ('''    box.appendChild(page);
''',
         '''    box.appendChild(page);
    removable(page, made);
'''),
        ('''    movable(page);
''',
         '''    movable(page);
    drawTools(made);
'''),
        ('''    if (tabletNow) {       /* and so does the one who switched a tablet */
      var held = page.querySelector(tabletNow);
''',
         '''    if (tabletNow) {       /* and so does the one who switched a tablet or left a part out */
      var held = document.querySelector("#final-report " + tabletNow);
'''),
        ('''      tabletNow = null;
    }
  }

''',
         r'''      tabletNow = null;
    }
  }

  /* ---- what the reader leaves out of the final report */

  /* Leaves parts out, or puts one or every part back, and draws the page again. */
  function leave(names, empty) { names.forEach(function (name) { selection.leaveOut(name, empty); }); focusAgain("#final-removed > summary"); remember(); openFinal(); }
  function putBack(name) { selection.putBack(name); focusAgain("#final-removed > summary"); remember(); openFinal(); }

  /* A small x beside every line, section, row and drawing, and beside every other piece the
   * page names (data-cut). A section that holds included rows asks first. On the screen only. */
  function removable(page, made) {
    var labels = manifest.labels || {};
    function cross(name, sure) {
      var part = made.parts[name];
      return el("button", { type: "button", class: "fr-screen fr-x", "data-leaves": name, title: filled(labels.final_leave_out, { name: part.title }), "aria-label": filled(labels.final_leave_out, { name: part.title }), text: "\u00d7",
        onclick: function () {
          var n = sure ? sure() : 0;
          if (n && !window.confirm(filled(labels.final_leave_out_sure, { name: part.title, n: n }))) { return; }
          leave([name], !part.holds);
        } });
    }
    function own(tr, name) { tr.appendChild(el("td", { class: "fr-screen fr-own" }, [cross(name)])); }
    Array.prototype.forEach.call(page.querySelectorAll("[data-cut], [data-table][data-key], [data-block]"), function (node) {
      var block = node.getAttribute("data-block"), name = node.getAttribute("data-cut") || (block ? "block:" + block : "row:" + node.getAttribute("data-table") + "|" + node.getAttribute("data-key"));
      if (!made.parts[name]) { return; }
      if (node.tagName === "TR") { own(node, name); return; }
      var heading = block || name === "summary:lines" ? node.querySelector(".fr-heading") : null;
      if (heading) {
        heading.appendChild(cross(name, function () {
          var held = {};
          Array.prototype.forEach.call(node.querySelectorAll("[data-table][data-key]"), function (n) { held[n.getAttribute("data-table") + "|" + n.getAttribute("data-key")] = true; });
          return block ? Object.keys(held).length : 0;
        }));
        return;
      }
      node.appendChild(cross(name));
    });
    Array.prototype.forEach.call(page.querySelectorAll("table"), function (t) {
      if (t.querySelector(".fr-own")) { Array.prototype.forEach.call(t.querySelectorAll("thead tr"), function (tr) { tr.appendChild(el("td", { class: "fr-screen fr-own" })); }); }
    });
  }

  /* The tools of the bar above the page: what is left out, by name, and back again. */
  function drawTools(made) {
    var labels = manifest.labels || {}, box = document.getElementById("final-tools"), bare = Object.keys(made.parts).filter(function (name) { return !made.parts[name].holds && made.removed.indexOf(name) < 0; });
    clear(box);
    box.appendChild(el("button", { type: "button", class: "cr-button", id: "final-remove-empty", disabled: bare.length ? null : "disabled", text: labels.final_remove_empty, onclick: function () { leave(bare, true); } }));
    box.appendChild(el("details", { class: "fr-removed", id: "final-removed" }, [
      el("summary", { text: filled(labels.final_removed, { n: made.removed.length }) }),
      el("div", { class: "fr-removed-list" }, made.removed.length ? made.removed.map(function (name) {
        return el("div", { "data-removed": name }, [el("span", { text: made.parts[name].title }), el("button", { type: "button", class: "cr-button", "aria-label": labels.final_put_back + ": " + made.parts[name].title, text: labels.final_put_back, onclick: function () { putBack(name); } })]);
      }).concat([el("button", { type: "button", class: "cr-button", id: "final-put-back-all", text: labels.final_put_back_all, onclick: function () { made.removed.forEach(function (name) { selection.putBack(name); }); putBack(null); } })]) : [el("span", { text: labels.final_removed_none })])]));
  }

'''),
        ('''  var tabletNow = null;
''',
         '''  var tabletNow = null;
  function focusAgain(selector) { tabletNow = selector; }
'''),
        ('''  /* A row was ticked or taken out in the final report itself. */
''',
         '''  /* The chosen hypothesis was ticked or taken out in the final report itself. */
'''),
        ('''    /* Each finding with its own switch, and the field for what the reader makes of it. */
''',
         '''    /* Under each finding the field for what the reader makes of it. */
'''),
        ('''      var gene = node.tagName === "SPAN", name = gene ? node.textContent : "";
      var named = gene ? Array.prototype.map.call(node.childNodes, function (n) { return n.cloneNode(true); }) : [];
      if (row) { node.appendChild(el("td", { class: "fr-screen fr-own" }, [tickOf(table, key, labels.final_take_out)])); }
      else { node.insertBefore(tickOf(table, key, labels.final_take_out), node.firstChild); }
''',
         '''      var gene = node.tagName === "SPAN", name = gene ? shownWords(node) : "";
      var named = gene ? Array.prototype.filter.call(node.childNodes, function (n) { return !(n.classList && n.classList.contains("fr-screen")); }).map(function (n) { return n.cloneNode(true); }) : [];
'''),
        ('''    });
    /* The heading of the column of the switches, and an empty cell in every other row. */
    Array.prototype.forEach.call(page.querySelectorAll("table"), function (t) {
      if (!t.querySelector(".fr-own")) { return; }
      Array.prototype.forEach.call(t.querySelectorAll("thead tr"), function (tr) { tr.appendChild(el("th", { class: "fr-screen fr-own", text: labels.final_take_out })); });
''',
         ''''''),
        ('''      whole.classList.toggle("fr-open", text.trim() === "");
''',
         '''      whole.classList.toggle("fr-open", text.trim() === "");
      whole.parentNode.classList.toggle("fr-screen", text.trim() === "");   /* an empty box does not print */
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''  /* The page. `model` is what finalReport() of report_engine.js gives; `said`
   * holds what the reader wrote and drew: {diagnosis, reviewer, date, drawings:
   * [{id, title, said, caption, svg}], gaps: {table: {key: text}}, build}. */
  function sheet(manifest, model, said) {
''',
         r'''  /* The words of some nodes, in one line. */
  function plain(nodes) {
    function words(node) {
      if (typeof node === "string") { return node; }
      if (!Array.isArray(node)) { return node["long"] || ""; }
      var text = node[2].map(words).join("");
      return ["div", "p", "td", "th", "tr", "dt", "dd"].indexOf(node[0]) >= 0 ? " " + text + " " : text;
    }
    return nodes.map(words).join("").replace(/\s+/g, " ").trim();
  }

  function sheet(manifest, model, said) { return whole(manifest, model, said).page; }

  /* {page, parts, removed} (whole of final_sheet.py): the tree of the page, what of it can be
   * left out by its name, and what of this page the reader left out (said.removed). `model` is
   * what finalReport() of report_engine.js gives; `said` holds what the reader wrote and drew:
   * {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, build, order,
   * tablets, removed}. */
  function whole(manifest, model, said) {
'''),
        ('''    var parts = final.sections || [], cells = final.cells || {}, taken = Object.create(null);
''',
         '''    var parts = final.sections || [], cells = final.cells || {}, taken = Object.create(null);

    var asked = said.removed || {}, named = {}, removed = [];
    /* Whether the reader left out the part of this name. `holds`: whether it holds anything. */
    function goes(name, title, holds) {
      named[name] = { title: title, holds: holds !== false };
      var out = asked[name] === "part" || (asked[name] === "empty" && holds === false);
      if (out && removed.indexOf(name) < 0) { removed.push(name); }
      return out;
    }
'''),
        ('''    /* The included rows of a part: [{table, row, get}]. */
    function rowsOf(part) {
''',
         '''    /* Whether the reader left out an included row, by the words of its cells. */
    function rowGoes(table, row, get) {
      var of_ = cells[table] || {}, which = ["summary", "row"].filter(function (w) { return (of_[w] || []).length; })[0];
      return goes("row:" + table + "|" + row.key, which ? plain(nodes(table, which, 0, get)) : specs[table].title + ": " + row.key);
    }
    /* The included rows of a part that the reader did not leave out: [{table, row, get}];
     * with `every` those as well. */
    function rowsOf(part, every) {
'''),
        ('''          if (Object.keys(held.filters).every(function (column) { return E.cellPasses(held.filters[column], get(column) || ""); })) {
''',
         '''          if (Object.keys(held.filters).every(function (column) { return E.cellPasses(held.filters[column], get(column) || ""); }) && (every || !rowGoes(held.table, row, get))) {
'''),
        ('''    function figure(d) {
''',
         '''    function figure(d, inside) {
'''),
        ('''      return ["figure", { "class": "fr-drawing", "data-drawing-of": d.id }, [{ svg: d.svg }, ["figcaption", {}, [["b", {}, [d.title]], under]]]];
''',
         '''      return ["figure", Object.assign({ "class": "fr-drawing", "data-drawing-of": d.id }, inside ? { "data-cut": "block:" + DRAWING + d.id } : {}), [{ svg: d.svg }, ["figcaption", {}, [["b", {}, [d.title]], under]]]];
'''),
        ('''    var blocks = [];   /* [name, node]: the parts and drawings that can be moved, in the standard order */
''',
         '''    var blocks = [];   /* [name, node]: the parts and drawings that can be moved, in the standard order */
    var full = {};   /* {name of a block: [its title, whether it holds anything]} */
'''),
        ('''      ["dl", { "class": "fr-fields" }, (final.field || [{ id: "case", label: word("final_case"), text: manifest["case"] }]).map(function (f) {
        return ["div", { "data-field": f.id }, [["dt", {}, [f.label]], ["dd", { "class": f.text ? "" : "fr-blank" }, [f.text || ""]]]];
''',
         '''      ["dl", { "class": "fr-fields" }, (final.field || [{ id: "case", label: word("final_case"), text: manifest["case"] }]).filter(function (f) { return !goes("field:" + f.id, f.label); }).map(function (f) {
        return ["div", { "data-field": f.id, "data-cut": "field:" + f.id }, [["dt", {}, [f.label]], ["dd", { "class": f.text ? "" : "fr-blank" }, [f.text || ""]]]];
'''),
        ('''    if ((final.quality || []).length) {
      page.push(["div", { "class": "fr-quality" }, final.quality.map(function (q) {
        return ["span", { "data-figure": q.id }, [q.label + " ", ["b", {}, [q.text]]]];
''',
         '''    [["quality", "fr-quality", "span", "data-figure"], ["always", "fr-always", "p", "data-always"]].forEach(function (of_) {
      var kind = of_[0], stand = (final[kind] || []).filter(function (a) { return a.stays || !goes(kind + ":" + a.id, a.label); });
      if (!stand.length) { return; }
      page.push(["div", { "class": of_[1] }, stand.map(function (a) {
        var at = {};
        at[of_[3]] = a.id;
        if (!a.stays) { at["data-cut"] = kind + ":" + a.id; }
        return [of_[2], at, kind === "quality" ? [a.label + " ", ["b", {}, [a.text]]] : [["b", {}, [a.label + ": "]], a.text]];
'''),
        ('''    }
    if ((final.always || []).length) {
      page.push(["div", { "class": "fr-always" }, final.always.map(function (a) {
        return ["p", { "data-always": a.id }, [["b", {}, [a.label + ": "]], a.text]];
      })]);
    }
''',
         '''    });
'''),
        ('''    if (wrong.length) { page.push(["ul", { "class": "fr-warning", role: "alert" }, wrong.map(function (t) { return ["li", {}, [t]]; })]); }
''',
         '''    wrong = wrong.filter(function (t) { return !goes("warning:" + t, t); });
    if (wrong.length) { page.push(["ul", { "class": "fr-warning", role: "alert" }, wrong.map(function (t) { return ["li", { "data-cut": "warning:" + t }, [t]]; })]); }
'''),
        ('''          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open" }, [signed.diagnosis || word("final_diagnosis_open")]]]]])],
      ["p", { "class": "fr-caption" }, caption]]];
''',
         '''          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open" }, [signed.diagnosis || word("final_diagnosis_open")]]]]])]].concat(
      goes("caption:circle", plain(caption)) ? [] : [["p", { "class": "fr-caption", "data-cut": "caption:circle" }, caption]])];
'''),
        ('''      return below.length && rowsOf(below[0]).length ? part.none_met : word("final_none");
    }
''',
         '''      return below.length && rowsOf(below[0]).length ? part.none_met : word("final_none");
    }
    /* Whether the reader left out every row a part held: then it goes with its heading. */
    function emptied(part) { return rowsOf(part, true).length > 0 && !rowsOf(part).length; }
'''),
        ('''      if (listed.length || part.empty) {
        lines.push([part.id, [["tr", { "data-part": part.id }, [["th", { scope: "row" }, [part.title]], ["td", {}, listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)]]]]]]);
''',
         '''      if (emptied(part) && !listed.length) { return; }
      var nothing = !listed.length && noneOf(part) === word("final_none");
      if ((listed.length || part.empty) && !goes("line:" + part.id, part.title, !nothing)) {
        lines.push([part.id, [["tr", { "data-part": part.id, "data-cut": "line:" + part.id }, [["th", { scope: "row" }, [part.title]], ["td", {}, listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)]]]]]]);
'''),
        ('''    blocks.push(["summary", ["div", { "class": "fr-two", "data-block": "summary" }, [left, ["div", { "class": "fr-summary" }, [
      heading(word("final_summary")), ["table", {}, [["tbody", { "data-rows": "summary" }, inOrder("summary", lines)]]]]]]]]);
''',
         '''    blocks.push(["summary", ["div", { "class": "fr-two", "data-block": "summary" }, [left].concat(lines.length && !goes("summary:lines", word("final_summary")) ? [["div", { "class": "fr-summary", "data-cut": "summary:lines" }, [
      heading(word("final_summary")), ["table", {}, [["tbody", { "data-rows": "summary" }, inOrder("summary", lines)]]]]]] : [])]]);
'''),
        ('''      var body = movedOut ? [] : [strip ? figure(strip) : ["p", { "class": "fr-small", "data-strip": "none" }, [word("final_no_strip")]]];
      var wordsOf = [["p", { "class": "fr-small" }, [word("final_no_karyotype")]]];
''',
         '''      var shown = strip && !movedOut ? !goes("block:" + DRAWING + "genome", strip.title) : false;
      var body = shown ? [figure(strip, true)] : strip || goes("copies:strip", word("final_no_strip"), false) ? []
        : [["p", { "class": "fr-small", "data-strip": "none", "data-cut": "copies:strip" }, [word("final_no_strip")]]];
      var wordsOf = goes("copies:changes", word("final_no_karyotype"), !!told) ? [] : [["p", { "class": "fr-small", "data-cut": "copies:changes" }, [word("final_no_karyotype")]]];
'''),
        ('''        wordsOf = [["p", {}, [["b", {}, [told.head + ": " + told.changes + "."]]].concat(
''',
         '''        wordsOf = goes("copies:changes", told.head) ? [] : [["p", { "data-cut": "copies:changes" }, [["b", {}, [told.head + ": " + told.changes + "."]]].concat(
'''),
        ('''          wordsOf.push(["p", { "class": "fr-driver fr-" + (b.state === "loss" ? "loss" : "gain") },
''',
         '''          var name = "copies:" + b.reading + "|" + b.state;
          if (goes(name, (b.state === "loss" ? "▼" : "▲") + " " + b.reading)) { return; }
          wordsOf.push(["p", { "class": "fr-driver fr-" + (b.state === "loss" ? "loss" : "gain"), "data-cut": name },
'''),
        ('''      if (told && note(chosenRow.row)) { right.push(["div", { "class": "fr-note" }, note(chosenRow.row)]); }
''',
         '''      if (told && note(chosenRow.row)) { right.push(["div", { "class": "fr-note" }, note(chosenRow.row)]); }
      if (right.length && goes("copies:iscn", plain(right))) { right = []; }
      full[copiesPart.id] = [word("final_copies"), !!told || !!strip || parts.some(function (p) { return p.kind === "drivers" && rowsOf(p).length; })];
'''),
        ('''        ["div", { "class": "fr-karyotype" }, [["div", { "class": "fr-words" }, wordsOf], ["div", { "class": "fr-iscn" }, right]]]],
''',
         '''        ["div", { "class": "fr-karyotype" }, [["div", { "class": "fr-words" }, wordsOf], ["div", Object.assign({ "class": "fr-iscn" }, right.length ? { "data-cut": "copies:iscn" } : {}), right]]]],
'''),
        ('''      if (!listed.length && !part.empty) { return; }
''',
         '''      if (!listed.length && (!part.empty || emptied(part))) { return; }
      full[part.id] = [part.title, listed.length > 0];
'''),
        ('''      var rows = section.rows.filter(function (r) { return !taken[JSON.stringify([section.table, r.key])]; }), drawn = [];
''',
         '''      var rows = section.rows.filter(function (r) { return !taken[JSON.stringify([section.table, r.key])] && !rowGoes(section.table, r, getter(section.table, r)); }), drawn = [];
'''),
        ('''    if (rest.length) { blocks.push(["other", ["section", { "class": "fr-part", "data-part": "other", "data-block": "other" }, [heading(word("final_other"))].concat(rest)]]); }
''',
         '''    if (rest.length) { full.other = [word("final_other"), true]; blocks.push(["other", ["section", { "class": "fr-part", "data-part": "other", "data-block": "other" }, [heading(word("final_other"))].concat(rest)]]); }
'''),
        ('''      var home = names[homes.length ? Math.max.apply(null, homes) : names.length - 1];
''',
         '''      var home = names[homes.length ? Math.max.apply(null, homes) : names.length - 1];
      full[DRAWING + d.id] = [d.title, true];
'''),
        ('''    blocks.push(["interpretation", ["section", { "class": "fr-part", "data-part": "interpretation", "data-block": "interpretation" }, [
''',
         '''    full.interpretation = [word("case_interpretation"), true];   /* an empty one is not printed, and stands on the screen to be written into */
    blocks.push(["interpretation", ["section", { "class": model.case_interpretation ? "fr-part" : "fr-part fr-screen", "data-part": "interpretation", "data-block": "interpretation" }, [
'''),
        ('''    arranged(blocks.map(function (b) { return b[0]; }), order.blocks).forEach(function (name) { page.push(node[name]); });
''',
         '''    arranged(blocks.map(function (b) { return b[0]; }), order.blocks).forEach(function (name) { if (!full[name] || !goes("block:" + name, full[name][0], full[name][1])) { page.push(node[name]); } });
'''),
        ('''      return ["span", { "class": "fr-signed" }, [["b", {}, [word("final_" + name) + ": "]], ["span", { id: "final-" + name, "class": text ? "" : "fr-line" }, [text]]]];
''',
         '''      return ["span", { "class": "fr-signed", "data-cut": "foot:" + name }, [["b", {}, [word("final_" + name) + ": "]], ["span", { id: "final-" + name, "class": text ? "" : "fr-line" }, [text]]]];
'''),
        ('''    page.push(["footer", { "class": "fr-foot" }, [["div", {}, [lineFor("reviewer"), lineFor("date")]], ["b", {}, [word("final_no_diagnosis")]]]]);
''',
         '''    page.push(["footer", { "class": "fr-foot" }, [["div", {}, ["reviewer", "date"].filter(function (n) { return !goes("foot:" + n, word("final_" + n)); }).map(lineFor)], ["b", {}, [word("final_no_diagnosis")]]]]);
'''),
        ('''    return ["article", { "class": "fr" }, page];
''',
         '''    return { page: ["article", { "class": "fr" }, page], parts: named, removed: removed };
'''),
        ('''  return { sheet: sheet, arranged: arranged, keeps: keeps, build: build, cellNodes: cellNodes };
''',
         '''  return { sheet: sheet, whole: whole, plain: plain, arranged: arranged, keeps: keeps, build: build, cellNodes: cellNodes };
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''    return {"blocks": [str(b) for b in held.get("blocks") or []], "rows": {str(b): [str(k) for k in names or []] for b, names in rows.items()}}


''',
         r'''    return {"blocks": [str(b) for b in held.get("blocks") or []], "rows": {str(b): [str(k) for k in names or []] for b, names in rows.items()}}


def removed_of(selection) -> dict:
    """What the reader left out of the final report: {name: "part" or "empty"}. A part that
    was left out because it held nothing ("empty") comes back as soon as it holds something."""
    held = selection.get("removed")
    return {str(name): how for name, how in held.items() if how in ("part", "empty")} if isinstance(held, dict) else {}


def plain(nodes) -> str:
    """The words of some nodes, in one line (plain of report_sheet.js)."""
    def words(node):
        if isinstance(node, str):
            return node
        if isinstance(node, dict):
            return node.get("long", "")
        text = "".join(map(words, node[2]))
        return f" {text} " if node[0] in ("div", "p", "td", "th", "tr", "dt", "dd") else text
    return re.sub(r"\s+", " ", "".join(map(words, nodes))).strip()


'''),
        ('''    """The page. `model` is what final_report.final_model() gives; `said` holds
''',
         '''    """The page: the tree that whole() gives."""
    return whole(manifest, model, said)["page"]


def whole(manifest, model, said) -> dict:
    """{page: the tree, parts: {name: {title, holds}}, removed: [name]}: the page, what of it can
    be left out by its name, with how many included rows it holds (None: it holds nothing), and
    what of this page the reader left out (said.removed, removed_of). `model` is what final_report.final_model() gives; `said` holds
'''),
        ('''    the reviewer and the small print keep their places."""
''',
         '''    the reviewer and the small print keep their places.

    What is left out is absent with its heading. A row that is left out is absent wherever the
    page would name it; its table keeps it included. A failed check (stays, report_final.tsv)
    and the last line of the foot are never left out."""
'''),
        ('''    blocks = []          # [(name, node)]: the parts and drawings that can be moved, in the standard order
    taken = set()
''',
         '''    blocks = []          # [(name, node)]: the parts and drawings that can be moved, in the standard order
    full = {}            # {name of a block: (its title, whether it holds anything)}
    taken = set()
    asked, named, removed = said.get("removed") or {}, {}, []

    def goes(name, title, holds=True):
        """Whether the reader left out the part of this name. `holds`: whether it holds anything."""
        named[name] = {"title": title, "holds": bool(holds)}
        out = asked.get(name) == "part" or asked.get(name) == "empty" and not holds
        if out and name not in removed:
            removed.append(name)
        return out
'''),
        ('''    def rows_of(part):
        """The included rows of a part: [(table, row, get)]."""
''',
         '''    def row_goes(table, row, get):
        """Whether the reader left out an included row, by the words of its cells."""
        said_ = cells.get(table) or {}
        which = next((w for w in ("summary", "row") if said_.get(w)), None)
        return goes(f"row:{table}|{row['key']}", plain(nodes(table, which, 0, get)) if which else f"{specs[table]['title']}: {row['key']}")

    def rows_of(part, every=False):
        """The included rows of a part that the reader did not leave out: [(table, row, get)];
        with `every` those as well."""
'''),
        ('''                if all(table_view.passes(f, get(column) or "") for column, f in held["filters"].items()):
''',
         '''                if all(table_view.passes(f, get(column) or "") for column, f in held["filters"].items()) and (every or not row_goes(held["table"], row, get)):
'''),
        ('''        return part["none_met"] if below and rows_of(below[0]) else word("final_none")
''',
         '''        return part["none_met"] if below and rows_of(below[0]) else word("final_none")

    def emptied(part):
        """Whether the reader left out every row a part held: then it goes with its heading."""
        return bool(rows_of(part, True)) and not rows_of(part)
'''),
        ('''    def figure(d):
''',
         '''    def figure(d, inside=False):
'''),
        ('''        return ["figure", {"class": "fr-drawing", "data-drawing-of": d["id"]}, [
''',
         '''        return ["figure", dict({"class": "fr-drawing", "data-drawing-of": d["id"]}, **({"data-cut": f"block:{DRAWING}{d['id']}"} if inside else {})), [
'''),
        ('''            ["div", {"data-field": f["id"]}, [["dt", {}, [f["label"]]], ["dd", {"class": "" if f["text"] else "fr-blank"}, [f["text"] or ""]]]]
            for f in final.get("field") or [{"id": "case", "label": word("final_case"), "text": manifest["case"]}]]]]]]
    if final.get("quality"):
        page.append(["div", {"class": "fr-quality"}, [
            ["span", {"data-figure": q["id"]}, [q["label"] + " ", ["b", {}, [q["text"]]]]] for q in final["quality"]]])
    if final.get("always"):
        page.append(["div", {"class": "fr-always"}, [
            ["p", {"data-always": a["id"]}, [["b", {}, [a["label"] + ": "]], a["text"]]] for a in final["always"]]])
''',
         '''            ["div", {"data-field": f["id"], "data-cut": f"field:{f['id']}"}, [["dt", {}, [f["label"]]], ["dd", {"class": "" if f["text"] else "fr-blank"}, [f["text"] or ""]]]]
            for f in final.get("field") or [{"id": "case", "label": word("final_case"), "text": manifest["case"]}] if not goes(f"field:{f['id']}", f["label"])]]]]]
    for kind, box, tag, attribute in (("quality", "fr-quality", "span", "data-figure"), ("always", "fr-always", "p", "data-always")):
        stand = [a for a in final.get(kind) or [] if a.get("stays") or not goes(f"{kind}:{a['id']}", a["label"])]
        if stand:
            page.append(["div", {"class": box}, [[tag, dict({attribute: a["id"]}, **({} if a.get("stays") else {"data-cut": f"{kind}:{a['id']}"})),
                                                  [a["label"] + " ", ["b", {}, [a["text"]]]] if kind == "quality" else [["b", {}, [a["label"] + ": "]], a["text"]]] for a in stand]])
'''),
        ('''    wrong += [filled(specs[n["of"]]["form"]["labels"]["not_chosen"], **n) for n in model["not_chosen"]]
''',
         '''    wrong += [filled(specs[n["of"]]["form"]["labels"]["not_chosen"], **n) for n in model["not_chosen"]]
    wrong = [t for t in wrong if not goes(f"warning:{t}", t)]
'''),
        ('''        page.append(["ul", {"class": "fr-warning", "role": "alert"}, [["li", {}, [t]] for t in wrong]])
''',
         '''        page.append(["ul", {"class": "fr-warning", "role": "alert"}, [["li", {"data-cut": f"warning:{t}"}, [t]] for t in wrong]])
'''),
        ('''        ["p", {"class": "fr-caption"}, caption]]]
''',
         '''        ] + ([] if goes("caption:circle", plain(caption)) else [["p", {"class": "fr-caption", "data-cut": "caption:circle"}, caption]])]
'''),
        ('''        if listed or part["empty"]:
            lines.append((part["id"], [["tr", {"data-part": part["id"]}, [["th", {"scope": "row"}, [part["title"]]],
''',
         '''        if emptied(part) and not listed:
            continue
        nothing = not listed and none_of(part) == word("final_none")
        if (listed or part["empty"]) and not goes(f"line:{part['id']}", part["title"], not nothing):
            lines.append((part["id"], [["tr", {"data-part": part["id"], "data-cut": f"line:{part['id']}"}, [["th", {"scope": "row"}, [part["title"]]],
'''),
        ('''    blocks.append(("summary", ["div", {"class": "fr-two", "data-block": "summary"}, [left, ["div", {"class": "fr-summary"}, [
        heading(word("final_summary")), ["table", {}, [["tbody", {"data-rows": "summary"}, in_order("summary", lines)]]]]]]]))
''',
         '''    right = [["div", {"class": "fr-summary", "data-cut": "summary:lines"}, [
        heading(word("final_summary")), ["table", {}, [["tbody", {"data-rows": "summary"}, in_order("summary", lines)]]]]]]
    blocks.append(("summary", ["div", {"class": "fr-two", "data-block": "summary"}, [left] + (right if lines and not goes("summary:lines", word("final_summary")) else [])]))
'''),
        ('''        body = [] if moved_out else [figure(strip)] if strip else [["p", {"class": "fr-small", "data-strip": "none"}, [word("final_no_strip")]]]
        words_of = [["p", {"class": "fr-small"}, [word("final_no_karyotype")]]]
''',
         '''        shown = strip and not goes(f"block:{DRAWING}genome", strip["title"]) if not moved_out else False
        body = [figure(strip, True)] if shown else [] if strip or goes("copies:strip", word("final_no_strip"), False) else [["p", {"class": "fr-small", "data-strip": "none", "data-cut": "copies:strip"}, [word("final_no_strip")]]]
        words_of = [] if goes("copies:changes", word("final_no_karyotype"), told) else [["p", {"class": "fr-small", "data-cut": "copies:changes"}, [word("final_no_karyotype")]]]
'''),
        ('''            words_of = [["p", {}, [["b", {}, [told["head"] + ": " + told["changes"] + "."]]] + ([" " + told["parent"][:1].upper() + told["parent"][1:] + "."] if told["parent"] else [])]]
''',
         '''            words_of = [] if goes("copies:changes", told["head"]) else [["p", {"data-cut": "copies:changes"}, [["b", {}, [told["head"] + ": " + told["changes"] + "."]]] + ([" " + told["parent"][:1].upper() + told["parent"][1:] + "."] if told["parent"] else [])]]
'''),
        ('''                mark = "▼" if state == "loss" else "▲"
                words_of.append(["p", {"class": f"fr-driver fr-{'loss' if state == 'loss' else 'gain'}"},
''',
         '''                mark, name = "▼" if state == "loss" else "▲", f"copies:{reading}|{state}"
                if goes(name, f"{mark} {reading}"):
                    continue
                words_of.append(["p", {"class": f"fr-driver fr-{'loss' if state == 'loss' else 'gain'}", "data-cut": name},
'''),
        ('''            right.append(["div", {"class": "fr-note"}, note(chosen_row[1])])
''',
         '''            right.append(["div", {"class": "fr-note"}, note(chosen_row[1])])
        if right and goes("copies:iscn", plain(right)):
            right = []
'''),
        ('''        under = f"{own['chosen']}: {chosen['key']} ({own['chosen_start'] if same else filled(own['chosen_other'], start=chosen['start'])})" if chosen else ""
''',
         '''        under = f"{own['chosen']}: {chosen['key']} ({own['chosen_start'] if same else filled(own['chosen_other'], start=chosen['start'])})" if chosen else ""
        full[copies_part["id"]] = word("final_copies"), bool(told or strip or any(rows_of(p) for p in parts if p["kind"] == "drivers"))
'''),
        ('''            ["div", {"class": "fr-karyotype"}, [["div", {"class": "fr-words"}, words_of], ["div", {"class": "fr-iscn"}, right]]]]
''',
         '''            ["div", {"class": "fr-karyotype"}, [["div", {"class": "fr-words"}, words_of], ["div", dict({"class": "fr-iscn"}, **({"data-cut": "copies:iscn"} if right else {})), right]]]]
'''),
        ('''        if not listed and not part["empty"]:
            continue
''',
         '''        if not listed and (not part["empty"] or emptied(part)):
            continue
        full[part["id"]] = part["title"], bool(listed)
'''),
        ('''        rows = [r for r in section["rows"] if (section["table"], r["key"]) not in taken]
''',
         '''        rows = [r for r in section["rows"] if (section["table"], r["key"]) not in taken and not row_goes(section["table"], r, getter(section["table"], r))]
'''),
        ('''            ["tbody", {"data-rows": section["table"]}, in_order(section["table"], lines)]]]] + follows([section["table"]])
    if rest:
''',
         '''            ["tbody", {"data-rows": section["table"]}, in_order(section["table"], lines)]]]] + follows([section["table"]])
    if rest:
        full["other"] = word("final_other"), True
'''),
        ('''        home = max(homes, key=list(below).index) if homes else list(below)[-1]
''',
         '''        home = max(homes, key=list(below).index) if homes else list(below)[-1]
        full[DRAWING + d["id"]] = d["title"], True
'''),
        ('''    blocks.append(("interpretation", ["section", {"class": "fr-part", "data-part": "interpretation", "data-block": "interpretation"}, [
''',
         '''    full["interpretation"] = word("case_interpretation"), True      # an empty one is not printed, and stands on the screen to be written into
    blocks.append(("interpretation", ["section", {"class": "fr-part" if model["case_interpretation"] else "fr-part fr-screen", "data-part": "interpretation", "data-block": "interpretation"}, [
'''),
        ('''    page += [held[name] for name in arranged([name for name, _node in blocks], order["blocks"])]
''',
         '''    page += [held[name] for name in arranged([name for name, _node in blocks], order["blocks"]) if name not in full or not goes(f"block:{name}", *full[name])]
'''),
        ('''        return ["span", {"class": "fr-signed"}, [["b", {}, [word("final_" + name) + ": "]],
''',
         '''        return ["span", {"class": "fr-signed", "data-cut": f"foot:{name}"}, [["b", {}, [word("final_" + name) + ": "]],
'''),
        ('''    page.append(["footer", {"class": "fr-foot"}, [["div", {}, [line_of("reviewer"), line_of("date")]], ["b", {}, [word("final_no_diagnosis")]]]])
''',
         '''    page.append(["footer", {"class": "fr-foot"}, [["div", {}, [line_of(n) for n in ("reviewer", "date") if not goes(f"foot:{n}", word("final_" + n))]], ["b", {}, [word("final_no_diagnosis")]]]])
'''),
        ('''    return ["article", {"class": "fr"}, page]
''',
         '''    return {"page": ["article", {"class": "fr"}, page], "parts": named, "removed": removed}
'''),
    ],
    "bin/report_builder/overview.py": [
        ('''FINAL_COLUMNS = ["part", "item", "order", "label", "value", "unit", "under", "about"]
''',
         '''FINAL_COLUMNS = ["part", "item", "order", "label", "value", "unit", "under", "stays", "about"]
'''),
        ('''            held = {"id": row["item"], "label": "" if row["label"] == NONE else row["label"], "about": row["about"],
''',
         '''            if row["stays"] not in ("yes", "no"):
                raise OverviewError(f"{where}: stays is yes or no")
            held = {"id": row["item"], "stays": row["stays"] == "yes", "label": "" if row["label"] == NONE else row["label"], "about": row["about"],
'''),
        ('''            made = {"id": item["id"], "label": item["label"], "about": item["about"]}
''',
         '''            made = {"id": item["id"], "label": item["label"], "about": item["about"]}
            if item["stays"] and text != "0" and text not in nothing:
                made["stays"] = True
'''),
    ],
    "bin/report_builder/templates/index.html.j2": [
        ('''    <button type="button" class="cr-button" id="final-close">Back to the report</button>
''',
         '''    <button type="button" class="cr-button" id="final-close">Back to the report</button>
    <span id="final-tools"></span>
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "parts left out of the final report", ".parts left out of the final report.bak", EDITS))
