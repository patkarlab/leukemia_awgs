#!/usr/bin/env python3
"""
Report: every text of the final report can be written over where it stands. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/render_final_report.py": [
        ('''        "removed": final_sheet.removed_of(selection),
''',
         '''        "removed": final_sheet.removed_of(selection), "edits": final_sheet.edits_of(selection), "looks": final_sheet.looks_of(selection),
'''),
        ('''    tree = final_sheet.sheet(manifest, model, said)
''',
         '''    whole = final_sheet.whole(manifest, model, said)
    tree = whole["page"]
'''),
        ('''    if args.strict and (model["missing"] or model["changed"] or model["not_chosen"]):
''',
         r'''    for name in whole["waiting"]:
        sys.stderr.write(f"render_final_report: the original of the edited text {name} has changed: the edit is not applied; "
                         f"choose in the page of the report\n")
    if args.strict and (model["missing"] or model["changed"] or model["not_chosen"] or whole["waiting"]):
'''),
    ],
    "bin/report_builder/assets/css/final_report.css": [
        ('''.fr-blank { min-width: 26mm; border-bottom: 0.6pt solid #8a96a2; min-height: 11pt; }
''',
         '''.fr-blank { min-width: 26mm; border-bottom: 0.6pt solid #8a96a2; height: 12.6pt; overflow: hidden; }
'''),
        ('''.fr-line { display: inline-block; width: 42mm; border-bottom: 0.6pt solid #17212b; }
''',
         '''.fr-line { display: inline-block; width: 42mm; border-bottom: 0.6pt solid #17212b; }
.fr-regular { font-weight: 400; }
.fr-edited, .fr-typed { white-space: pre-wrap; overflow-wrap: anywhere; }
@media screen { .fr-edited { box-shadow: inset 0 -2px 0 #e0a526; } }      /* the mark of an edit: on the screen, not on paper */
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''  .cr-header, .final-bar, .ev-pair, .ch-tip { display: none !important; }
''',
         '''  .cr-header, .final-bar, .fr-write-tools, .ev-pair, .ch-tip { display: none !important; }
'''),
        ('''.fr-write { display: block; width: 100%; margin: 2px 0; padding: 3px 6px; border: 1px solid var(--cr-line); border-radius: 4px; background: #fcfcfd; font: inherit; font-size: 8.5pt; resize: vertical; overflow: hidden; }
@media screen { .final .fr-note[data-note-of], .final #case-interpretation { display: none; } }
''',
         '''/* a text the reader can write over, or types into */
@media screen {
.fr .fr-field { cursor: text; border-radius: 3px; outline: none; }
.fr .fr-field:hover { background: #eef5fc; box-shadow: 0 0 0 2px #eef5fc; }
.fr .fr-field:focus { background: #fff; box-shadow: 0 0 0 2px var(--cr-link); }
.fr td.fr-field:focus, .fr th.fr-field:focus { box-shadow: inset 0 0 0 2px var(--cr-link); }
.fr .fr-typed { display: inline-block; min-width: 26mm; min-height: 1.3em; }
.fr .fr-said.fr-typed { display: block; min-width: 0; }
.fr .fr-signed .fr-typed { min-width: 36mm; }
.fr .fr-typed:empty::before { content: attr(data-hint); color: #7c8894; font-weight: 400; font-style: italic; }
.final .fr-note.fr-screen { color: #45515d; }
}
#final-report { position: relative; }
.fr-write-tools { position: absolute; z-index: 25; display: inline-flex; gap: 2px; background: #17212b; border-radius: 6px; padding: 3px; }
.fr-write-tools[hidden] { display: none; }
.fr-write-tools button { border: 0; background: none; color: #fff; min-width: 28px; height: 26px; padding: 0 8px; border-radius: 4px; font-size: 13px; cursor: pointer; }
.fr-write-tools button:hover { background: #3a4754; }
.fr-waits { margin: 3px 0; padding: 5px 8px; border: 1px solid #b45309; border-radius: 6px; background: #fff7ed; color: #17212b; font-size: 12px; font-weight: 400; font-style: normal; text-transform: none; letter-spacing: 0; text-align: left; }
.fr-waits .cr-button { padding: 2px 10px; min-height: 0; font-size: 12.5px; line-height: 1.4; margin: 4px 6px 0 0; }
'''),
    ],
    "bin/report_builder/assets/js/report_engine.js": [
        ('''    this.removed = {};
  }
''',
         '''    this.removed = {};
    /* What the reader wrote over a text of the final report: {name of the text: {was: the
     * original it was written over, is: the text of the reader}}, both as runs [[text, looks]]
     * (report_sheet.js). The tables and the tabs never change by it. */
    this.edits = Object.create(null);
    /* The bold and italic of what the reader typed (the diagnosis, the interpretations): runs. */
    this.looks = Object.create(null);
  }

  /* Runs as a file may hold them: texts with looks of bold, italic, small and regular; null for anything else. */
  function runs(of) {
    if (!Array.isArray(of) || !of.every(function (r) { return Array.isArray(r) && r.length === 2 && typeof r[0] === "string" && typeof r[1] === "string"; })) { return null; }
    return of.map(function (r) { return [r[0], ["b", "i", "s", "r"].filter(function (x) { return r[1].indexOf(x) >= 0; }).join("")]; });
  }
  Selection.prototype.setEdit = function (name, was, is) { this.edits[name] = { was: runs(was), is: runs(is) }; };
  /* Takes the original back, of one text or of all. */
  Selection.prototype.dropEdit = function (name) { if (name === undefined) { this.edits = Object.create(null); } else { delete this.edits[name]; } };
  Selection.prototype.setLooks = function (name, of) {
    if (of && of.some(function (r) { return r[1] !== ""; })) { this.looks[name] = runs(of); } else { delete this.looks[name]; }
  };
'''),
        ('''      this.putBack();
''',
         '''      this.putBack();
      this.dropEdit();
      this.looks = Object.create(null);
'''),
        ('''    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
''',
         '''    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
    if (Object.keys(this.edits).length) { out.edits = JSON.parse(JSON.stringify(this.edits)); }
    if (Object.keys(this.looks).length) { out.looks = JSON.parse(JSON.stringify(this.looks)); }
'''),
        ('''    Object.keys(gone).forEach(function (name) { if (gone[name] === "part" || gone[name] === "empty") { selection.removed[name] = gone[name]; } });
''',
         '''    Object.keys(gone).forEach(function (name) { if (gone[name] === "part" || gone[name] === "empty") { selection.removed[name] = gone[name]; } });
    Object.keys(data.edits && typeof data.edits === "object" ? data.edits : {}).forEach(function (name) {
      var one = data.edits[name] || {};
      if (runs(one.was) && runs(one.is)) { selection.setEdit(name, one.was, one.is); }
    });
    Object.keys(data.looks && typeof data.looks === "object" ? data.looks : {}).forEach(function (name) { if (runs(data.looks[name])) { selection.setLooks(name, data.looks[name]); } });
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order, tablets: selection.tablets, removed: selection.removed };
''',
         '''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order, tablets: selection.tablets, removed: selection.removed, edits: selection.edits, looks: selection.looks };
'''),
        ('''    removable(page, made);
''',
         '''    removable(page, made);
    editable(page, made);
'''),
        ('''      }).concat([el("button", { type: "button", class: "cr-button", id: "final-put-back-all", text: labels.final_put_back_all, onclick: function () { made.removed.forEach(function (name) { selection.putBack(name); }); putBack(null); } })]) : [el("span", { text: labels.final_removed_none })])]));
''',
         r'''      }).concat([el("button", { type: "button", class: "cr-button", id: "final-put-back-all", text: labels.final_put_back_all, onclick: function () { made.removed.forEach(function (name) { selection.putBack(name); }); putBack(null); } })]) : [el("span", { text: labels.final_removed_none })])]));
    box.appendChild(el("span", { id: "final-edited" }));
    box.appendChild(el("button", { type: "button", class: "cr-button", id: "final-undo-edits", text: labels.final_undo_edits, onclick: function () {
      if (window.confirm(filled(labels.final_undo_edits_sure, { n: Object.keys(selection.edits).length }))) { selection.dropEdit(); focusAgain("#final-remove-empty"); remember(); openFinal(); }
    } }));
    countEdits(made);
  }

  /* ---- what the reader writes into the final report */

  /* The words of a field as runs [[text, looks]] (report_sheet.js), from the marks the browser
   * made of them; what stands on the screen only is left out. */
  function runsIn(field) {
    var out = [], breaks = false, bold = Number(window.getComputedStyle(field).fontWeight) >= 600;
    function put(text, looks) {
      if (!text) { return; }
      if (breaks && out.length) { text = "\n" + text; }
      breaks = false;
      if (out.length && out[out.length - 1][1] === looks) { out[out.length - 1][0] += text; } else { out.push([text, looks]); }
    }
    function walk(node, looks) {
      if (node.nodeType === 3) { put(node.nodeValue.replace(/\u200b/g, ""), looks); return; }
      if (node.nodeType !== 1 || node.classList.contains("fr-screen")) { return; }
      if (node.tagName === "BR") { put("\n", looks); return; }
      var of = {}, weight = node.style.fontWeight, slant = node.style.fontStyle, block = node.tagName === "DIV" || node.tagName === "P";
      ["b", "i", "s", "r"].forEach(function (x) { of[x] = looks.indexOf(x) >= 0; });
      if (node.tagName === "B" || node.tagName === "STRONG") { of.b = true; }
      if (node.tagName === "I" || node.tagName === "EM") { of.i = true; }
      if (node.classList.contains("fr-small")) { of.s = true; }
      if (node.classList.contains("fr-regular")) { of.r = true; }
      if (weight) { of.b = weight === "bold" || Number(weight) >= 600; of.r = !of.b && bold; }   /* "normal" says something in a bold place only */
      if (of.b) { of.r = false; }
      if (slant) { of.i = slant === "italic"; }
      breaks = breaks || block;
      Array.prototype.forEach.call(node.childNodes, function (n) { walk(n, ["b", "i", "s", "r"].filter(function (x) { return of[x]; }).join("")); });
      breaks = breaks || block;
    }
    Array.prototype.forEach.call(field.childNodes, function (n) { walk(n, ""); });
    if (out.length) { out[out.length - 1][0] = out[out.length - 1][0].replace(/\s+$/, ""); if (!out[out.length - 1][0]) { out.pop(); } }
    return out;
  }
  function textOf(runs) { return runs.map(function (r) { return r[0]; }).join(""); }
  function sameRuns(a, b) { return JSON.stringify(trimmed(a)) === JSON.stringify(trimmed(b)); }
  /* Runs with each gap one space, for a comparison: how the browser holds a gap is no edit. */
  function trimmed(runs) { return runs.map(function (r) { return [r[0].replace(/[^\S\n]+/g, " "), r[1]]; }).filter(function (r) { return r[0] !== ""; }); }
  function fill(field, runs) {
    Array.prototype.slice.call(field.childNodes).forEach(function (n) { if (n.nodeType !== 1 || !n.classList.contains("fr-screen")) { field.removeChild(n); } });
    var first = field.firstChild;
    window.ReportSheet.runNodes(runs).forEach(function (node) { field.insertBefore(window.ReportSheet.build(node, document), first); });
  }

  /* Makes a node a field the reader types into where it stands. `on` holds: write(runs), called at
   * every change; end(runs), when the reader leaves it; back, null or a function that takes the
   * original back. Pasted and dropped text comes in as words alone. */
  function field(node, label, on) {
    node.setAttribute("contenteditable", "true");
    node.setAttribute("role", "textbox");
    node.setAttribute("aria-label", label);
    node.setAttribute("aria-multiline", "true");
    node.setAttribute("spellcheck", "false");
    node.classList.add("fr-field");
    function words(ev, from) {
      ev.preventDefault();
      document.execCommand("insertText", false, (from ? from.getData("text/plain") : "").replace(/\r\n?/g, "\n"));
    }
    node.addEventListener("paste", function (ev) { words(ev, ev.clipboardData); });
    node.addEventListener("drop", function (ev) { if (!dragged) { node.focus(); words(ev, ev.dataTransfer); } });
    node.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") { ev.preventDefault(); document.execCommand("insertLineBreak"); }
      if (ev.key === "Escape") { node.blur(); }
    });
    node.addEventListener("focus", function () { if (on.begin) { on.begin(); } writeTools(node, on); });
    node.addEventListener("input", function () { on.write(runsIn(node)); });
    node.addEventListener("blur", function () { on.end(runsIn(node)); writeTools(null); });
  }

  /* The small bar over the field in use: bold, italic, back to the original. */
  function writeTools(node, on) {
    var labels = manifest.labels || {}, box = document.getElementById("final-write");
    clear(box);
    box.hidden = !node;
    if (!node) { return; }
    function button(act, text, title, run) {
      return el("button", { type: "button", "data-act": act, title: title, "aria-label": title, onmousedown: function (ev) { ev.preventDefault(); }, onclick: run }, [text]);
    }
    box.appendChild(button("bold", el("b", { text: "B" }), labels.final_bold, function () { document.execCommand("bold"); }));
    box.appendChild(button("italic", el("i", { text: "I" }), labels.final_italic, function () { document.execCommand("italic"); }));
    if (on.back) { box.appendChild(button("back", labels.final_edit_back, labels.final_edit_back, function () { on.back(); node.blur(); })); }
    var at = node.getBoundingClientRect(), of = document.getElementById("final-report").getBoundingClientRect();
    box.style.left = Math.max(0, at.left - of.left) + "px";
    box.style.top = at.top - of.top - box.offsetHeight - 3 + "px";
  }

  /* Every text of the page that has a name can be written over where it stands. An edit keeps the
   * original beside it, has a mark on the screen, and is taken back by one click. Where the
   * original has changed since, both stand and the reader chooses. */
  function editable(page, made) {
    var labels = manifest.labels || {};
    Array.prototype.forEach.call(page.querySelectorAll("[data-text]"), function (node) {
      var name = node.getAttribute("data-text"), original = made.texts[name], cut = node.closest(".fr-screen");
      if (cut && cut !== node && !cut.hasAttribute("data-block")) { return; }
      if (made.waiting.indexOf(name) >= 0) { node.appendChild(waits(name, original)); return; }
      function mark() {
        var on = name in selection.edits;
        node.classList.toggle("fr-edited", on);
        if (on) { node.title = filled(labels.final_edited, { was: window.ReportSheet.saidIn(original) }); } else { node.removeAttribute("title"); }
        countEdits(made);
      }
      var blank = ["fr-blank", "fr-line"].filter(function (c) { return node.classList.contains(c); });
      field(node, filled(labels.final_edit, { name: window.ReportSheet.saidIn(original).slice(0, 60) }), {
        write: function (runs) {
          if (sameRuns(runs, original)) { selection.dropEdit(name); } else { selection.setEdit(name, original, runs); }
          blank.forEach(function (c) { node.classList.toggle(c, !runs.length); });
          mark();
          remember();
        },
        end: function () { fill(node, name in selection.edits ? selection.edits[name].is : original); },
        back: function () { selection.dropEdit(name); fill(node, original); blank.forEach(function (c) { node.classList.add(c); }); mark(); remember(); }
      });
      if (name in selection.edits) { mark(); }
    });
    /* The text of the reader beside the original of today, and the two ways to go on. */
    function waits(name, original) {
      var one = selection.edits[name], S = window.ReportSheet;
      function choose(act, text, run) { return el("button", { type: "button", class: "cr-button", "data-act": act, text: text, onclick: function () { run(); focusAgain('[data-text="' + CSS.escape(name) + '"]'); remember(); openFinal(); } }); }
      return el("div", { class: "fr-screen fr-waits", role: "note", "data-waits": name }, [
        el("div", { text: labels.final_edit_changed }),
        el("div", {}, [el("b", { text: labels.final_edit_was + ": " }), S.saidIn(one.was)]), el("div", {}, [el("b", { text: labels.final_edit_now + ": " }), S.saidIn(original)]),
        el("div", {}, [el("b", { text: labels.final_edit_mine + ": " }), S.saidIn(one.is)]),
        choose("keep-edit", labels.final_edit_keep, function () { selection.setEdit(name, original, one.is); }), choose("take-original", labels.final_edit_take, function () { selection.dropEdit(name); })]);
    }
  }
  /* How many texts are edited, in the bar. */
  function countEdits(made) {
    var labels = manifest.labels || {}, box = document.getElementById("final-edited"), n = Object.keys(selection.edits).filter(function (name) { return made.lost.indexOf(name) < 0; }).length;
    if (!box) { return; }
    box.textContent = filled(labels.final_n_edited, { n: n }) + (made.waiting.length ? ", " + filled(labels.final_n_waiting, { n: made.waiting.length }) : "") +
      (made.lost.length ? ", " + filled(labels.final_n_lost, { n: made.lost.length }) : "");
    document.getElementById("final-undo-edits").disabled = !Object.keys(selection.edits).length;
'''),
        ('''  /* A field of the page the reader writes into: on the screen a box, on paper
   * the words of the page. `put` writes the words. */
  function writeInto(label, text, attributes, put) {
    var area = el("textarea", { class: "fr-screen fr-write", rows: "1", "aria-label": label, placeholder: label });
    Object.keys(attributes).forEach(function (name) { area.setAttribute(name, attributes[name]); });
    area.value = text;
    function grow() { area.style.height = "auto"; if (area.scrollHeight) { area.style.height = area.scrollHeight + 2 + "px"; } }
    area.addEventListener("input", function () { put(area.value); grow(); remember(); });
    window.setTimeout(grow, 0);
    return area;
''',
         '''  /* A place of the page the reader types into, where it prints. `name` is that of its looks
   * (typed of report_sheet.js), `open` what stands there while nothing is typed: words that print,
   * or none and then `label` as a hint on the screen. `put` takes the words, "" for none. */
  function typeInto(node, name, label, attributes, open, put) {
    Object.keys(attributes).forEach(function (a) { node.setAttribute(a, attributes[a]); });
    node.classList.add("fr-typed");
    node.setAttribute("data-hint", manifest.labels.final_type_here);
    function empty() { return node.classList.contains("fr-open"); }
    field(node, label, {
      begin: function () { if (open && empty()) { fill(node, []); } },
      write: function (runs) {
        var text = textOf(runs), none = text.trim() === "";
        put(none ? "" : text);
        selection.setLooks(name, none ? null : runs);
        if (open) { node.classList.toggle("fr-open", none); }
        remember();
      },
      end: function (runs) { fill(node, textOf(runs).trim() ? runs : open ? [[open, ""]] : []); }
    });
'''),
        ('''      function line(text) {
        var inside = (gene ? named.map(function (n) { return n.cloneNode(true); }).concat([" "]) : []).concat([el("span", { class: "fr-label", text: words + ": " }), text]);
        return row ? el("tr", { class: "fr-note", "data-note-of": table, "data-key": key }, [el("td", { colspan: node.children.length }, inside)])
                   : el("div", { class: "fr-note", "data-note-of": table, "data-key": key }, inside);
''',
         '''      if (!said) {           /* nothing typed yet: the line stands on the screen only */
        var inside = (gene ? named.map(function (n) { return n.cloneNode(true); }).concat([" "]) : []).concat([el("span", { class: "fr-label", text: words + ": " }), el("span", { class: "fr-typed" })]);
        said = row ? el("tr", { class: "fr-note fr-screen", "data-note-of": table, "data-key": key }, [el("td", { colspan: node.children.length }, inside)])
                   : el("div", { class: "fr-note fr-screen", "data-note-of": table, "data-key": key }, inside);
        Array.prototype.forEach.call(said.querySelectorAll("[data-text]"), function (n) { n.removeAttribute("data-text"); n.removeAttribute("contenteditable"); });
        if (gene) { below.appendChild(said); } else { node.parentNode.insertBefore(said, last.nextSibling); }
'''),
        ('''      var area = writeInto(gene ? name + ": " + words : words, selection.interpretation(table, key), { "data-interpretation-of": table, "data-row": key }, function (text) {
''',
         '''      typeInto(said.querySelector(".fr-typed"), table + "|" + key, gene ? name + ": " + words : words, { "data-interpretation-of": table, "data-row": key }, "", function (text) {
'''),
        ('''        if (said) { said.parentNode.removeChild(said); said = null; }
        if (text.trim() !== "") { said = line(text); if (gene) { below.insertBefore(said, area); } else { node.parentNode.insertBefore(said, last.nextSibling); } }
''',
         '''        said.classList.toggle("fr-screen", text === "");
'''),
        ('''      if (gene) { below.insertBefore(area, said ? said.nextSibling : null); return; }
      var holder = row ? el("tr", { class: "fr-screen" }, [el("td", { colspan: node.children.length }, [area])]) : area;
      node.parentNode.insertBefore(holder, (said || last).nextSibling);
''',
         ''''''),
        ('''      var words = page.querySelector("#final-" + name), empty = name === "diagnosis" ? labels.final_diagnosis_open : "";
      words.parentNode.insertBefore(writeInto(labels["final_write_" + name], selection.signed[name], { "data-writes": name }, function (text) {
''',
         '''      var words = page.querySelector("#final-" + name);
      if (!words) { return; }
      typeInto(words, name, labels["final_write_" + name], { "data-writes": name }, name === "diagnosis" ? labels.final_diagnosis_open : "", function (text) {
'''),
        ('''        words.textContent = text.trim() === "" ? empty : text;
        if (name === "diagnosis") { words.classList.toggle("fr-open", text.trim() === ""); } else { words.className = text.trim() === "" ? "fr-line" : ""; }
      }), words.nextSibling);
''',
         '''        if (name !== "diagnosis") { words.classList.toggle("fr-line", text === ""); }
      });
'''),
        ('''    whole.parentNode.insertBefore(writeInto(labels.case_interpretation, selection.caseInterpretation, { "data-writes": "case-interpretation" }, function (text) {
''',
         '''    if (!whole) { return; }
    typeInto(whole, "case", labels.case_interpretation, { "data-writes": "case-interpretation" }, labels.final_no_interpretation, function (text) {
'''),
        ('''      whole.textContent = text.trim() === "" ? labels.final_no_interpretation : text;
      whole.classList.toggle("fr-open", text.trim() === "");
      whole.parentNode.classList.toggle("fr-screen", text.trim() === "");   /* an empty box does not print */
    }), whole.nextSibling);
''',
         '''      whole.parentNode.classList.toggle("fr-screen", text === "");   /* an empty box does not print */
    });
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        (r'''    return nodes.map(words).join("").replace(/\s+/g, " ").trim();
  }

''',
         r'''    return nodes.map(words).join("").replace(/\s+/g, " ").trim();
  }

  /* The words of some nodes as runs, [[text, looks]]: looks holds b, i and s for bold, italic
   * and small, and r for regular words in a bold place. A block begins a line of its own. */
  var LOOKS = "bisr";
  function runsOf(nodes) {
    var out = [], breaks = false;
    function put(text, looks) {
      if (!text) { return; }
      if (breaks && out.length) { text = "\n" + text; }
      breaks = false;
      if (out.length && out[out.length - 1][1] === looks) { out[out.length - 1][0] += text; } else { out.push([text, looks]); }
    }
    function walk(node, looks) {
      if (typeof node === "string" || !Array.isArray(node)) { put(typeof node === "string" ? node : node["long"] || "", looks); return; }
      var block = node[0] === "div" || node[0] === "p", more = node[0] === "b" ? "b" : node[0] === "i" ? "i" : (node[1]["class"] || "").split(" ").indexOf("fr-small") >= 0 ? "s" : node[1]["class"] === "fr-regular" ? "r" : "";
      breaks = breaks || block;
      node[2].forEach(function (child) { walk(child, LOOKS.split("").filter(function (x) { return looks.indexOf(x) >= 0 || x === more; }).join("")); });
      breaks = breaks || block;
    }
    nodes.forEach(function (node) { walk(node, ""); });
    return out;
  }
  /* The nodes of runs: what runsOf reads. */
  function runNodes(runs) {
    return runs.map(function (r) {
      var node = r[0];
      if (r[1].indexOf("r") >= 0) { node = ["span", { "class": "fr-regular" }, [node]]; }
      if (r[1].indexOf("s") >= 0) { node = ["span", { "class": "fr-small" }, [node]]; }
      if (r[1].indexOf("i") >= 0) { node = ["i", {}, [node]]; }
      if (r[1].indexOf("b") >= 0) { node = ["b", {}, [node]]; }
      return node;
    });
  }
  /* The words of runs, for a comparison: without looks, each gap one space. */
  function saidIn(runs) { return runs.map(function (r) { return r[0]; }).join("").replace(/\s+/g, " ").trim(); }

'''),
        ('''  /* {page, parts, removed} (whole of final_sheet.py): the tree of the page, what of it can be
   * left out by its name, and what of this page the reader left out (said.removed). `model` is
''',
         '''  /* {page, parts, removed, texts, waiting, lost} (whole of final_sheet.py): the tree of the page,
   * what of it can be left out by its name, what of this page the reader left out (said.removed),
   * the original of every text the reader can write over (said.edits), by its name, the edits whose
   * original has changed, and those whose text this page does not have. `model` is
'''),
        ('''   * tablets, removed}. */
''',
         '''   * tablets, removed, edits, looks}. */
'''),
        ('''    var asked = said.removed || {}, named = {}, removed = [];
''',
         '''    var asked = said.removed || {}, named = {}, removed = [];
    var edits = said.edits || {}, looks = said.looks || {}, texts = {}, waiting = [];
    /* A node whose words the reader can write over, by its name. */
    function text(name, tag, attributes, inside) {
      texts[name] = runsOf(inside);
      var out = Object.assign({}, attributes, { "data-text": name }), one = Object.prototype.hasOwnProperty.call(edits, name) ? edits[name] : null;
      if (one && saidIn(one.was) !== saidIn(texts[name])) { waiting.push(name); }
      else if (one) {
        out["class"] = (out["class"] || "").split(" ").filter(function (c) { return c && c !== "fr-blank" && c !== "fr-line"; }).concat(["fr-edited"]).join(" ");
        inside = runNodes(one.is);
      }
      return [tag, out, inside];
    }
    /* What the reader typed, with its bold and italic while the words are the same. */
    function typed(name, words_) {
      var runs = Object.prototype.hasOwnProperty.call(looks, name) ? looks[name] : null;
      return runs && runs.map(function (r) { return r[0]; }).join("") === words_ && runs.length ? runNodes(runs) : [words_];
    }
'''),
        ('''    function note(row) {
      return row.interpretation ? [["span", { "class": "fr-label" }, [word("interpretation") + ": "]], row.interpretation] : null;
''',
         '''    function note(table, row) {
      return row.interpretation ? [["span", { "class": "fr-label" }, [word("interpretation") + ": "]], ["span", { "class": "fr-typed" }, typed(table + "|" + row.key, row.interpretation)]] : null;
'''),
        ('''    function heading(text, under) {
      return ["div", { "class": "fr-heading" }, [["h2", {}, [text]], ["span", { "class": "fr-under" }, [under || ""]]]];
''',
         '''    function heading(name, title, under) {
      return ["div", { "class": "fr-heading" }, [text(name + ":title", "h2", {}, [title])].concat(under ? [text(name + ":under", "span", { "class": "fr-under" }, [under])] : [])];
'''),
        ('''          out.push(["p", { "class": "fr-small", "data-follows": table }, [filled(specs[other.table].form.labels.follows_columns, { key: other.key })]]);
''',
         '''          out.push(text("follows:" + table, "p", { "class": "fr-small", "data-follows": table }, [filled(specs[other.table].form.labels.follows_columns, { key: other.key })]));
'''),
        ('''      return ["figure", Object.assign({ "class": "fr-drawing", "data-drawing-of": d.id }, inside ? { "data-cut": "block:" + DRAWING + d.id } : {}), [{ svg: d.svg }, ["figcaption", {}, [["b", {}, [d.title]], under]]]];
''',
         '''      return ["figure", Object.assign({ "class": "fr-drawing", "data-drawing-of": d.id }, inside ? { "data-cut": "block:" + DRAWING + d.id } : {}), [{ svg: d.svg }, text("drawing:" + d.id, "figcaption", {}, [["b", {}, [d.title]], under])]];
'''),
        ('''      ["div", {}, [["div", { "class": "fr-brand" }, [word("final_brand")]], ["h1", {}, [word("final_title")]]]],
''',
         '''      ["div", {}, [text("brand", "div", { "class": "fr-brand" }, [word("final_brand")]), text("title", "h1", {}, [word("final_title")])]],
'''),
        ('''        return ["div", { "data-field": f.id, "data-cut": "field:" + f.id }, [["dt", {}, [f.label]], ["dd", { "class": f.text ? "" : "fr-blank" }, [f.text || ""]]]];
''',
         '''        return ["div", { "data-field": f.id, "data-cut": "field:" + f.id }, [text("field:" + f.id + ":label", "dt", {}, [f.label]), text("field:" + f.id, "dd", { "class": f.text ? "" : "fr-blank" }, [f.text || ""])]];
'''),
        ('''        return [of_[2], at, kind === "quality" ? [a.label + " ", ["b", {}, [a.text]]] : [["b", {}, [a.label + ": "]], a.text]];
''',
         '''        var inside = kind === "quality" ? [a.label + " ", ["b", {}, [a.text]]] : [["b", {}, [a.label + ": "]], a.text];
        return [of_[2], at, a.stays ? inside : [text(kind + ":" + a.id, "span", {}, inside)]];
'''),
        ('''    wrong = wrong.filter(function (t) { return !goes("warning:" + t, t); });
    if (wrong.length) { page.push(["ul", { "class": "fr-warning", role: "alert" }, wrong.map(function (t) { return ["li", { "data-cut": "warning:" + t }, [t]]; })]); }
''',
         '''    var warned = page.length;
    /* The box of what no longer matches, before the circle; asked once every text has its name. */
    function warnings(list) {
      list = list.filter(function (t) { return !goes("warning:" + t, t); });
      return list.length ? [["ul", { "class": "fr-warning", role: "alert" }, list.map(function (t) { return ["li", { "data-cut": "warning:" + t }, [t]]; })]] : [];
    }
'''),
        ('''          ["div", { "class": "fr-label" }, [word("final_diagnosis")]],
          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open" }, [signed.diagnosis || word("final_diagnosis_open")]]]]])]].concat(
      goes("caption:circle", plain(caption)) ? [] : [["p", { "class": "fr-caption", "data-cut": "caption:circle" }, caption]])];
''',
         '''          text("diagnosis:label", "div", { "class": "fr-label" }, [word("final_diagnosis")]),
          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open" }, signed.diagnosis ? typed("diagnosis", signed.diagnosis) : [word("final_diagnosis_open")]]]]])]].concat(
      goes("caption:circle", plain(caption)) ? [] : [["p", { "class": "fr-caption", "data-cut": "caption:circle" }, [text("caption:circle", "span", {}, caption)]]])];
'''),
        ('''        return ["p", { "class": "fr-small", "data-beside": table }, cellNodes(c.pieces, function () { return null; }, {}, isWord)];
''',
         '''        return text("beside:" + table, "p", { "class": "fr-small", "data-beside": table }, cellNodes(c.pieces, function () { return null; }, {}, isWord));
'''),
        ('''      var listed = [];
''',
         '''      var listed = [], apart = false;   /* apart: its rows stand here only, each with its own text */
'''),
        ('''        var alone = !parts.some(function (p) { return p.kind !== "summary" && p.tables.some(function (t) { return t.table === x.table; }); });
''',
         '''        var alone = !parts.some(function (p) { return p.kind !== "summary" && p.tables.some(function (t) { return t.table === x.table; }); });
        apart = apart || alone;
'''),
        ('''        var text = note(x.row);
        listed.push([["div", { "class": "fr-one", "data-table": x.table, "data-key": x.row.key }, one]]
          .concat(text ? [["div", { "class": "fr-note", "data-note-of": x.table, "data-key": x.row.key }, text]] : []));
''',
         '''        listed.push([["div", { "class": "fr-one", "data-table": x.table, "data-key": x.row.key }, [text("cell:" + x.table + "|" + x.row.key + ":summary", "div", {}, one)]]]
          .concat(note(x.table, x.row) ? [["div", { "class": "fr-note", "data-note-of": x.table, "data-key": x.row.key }, note(x.table, x.row)]] : []));
'''),
        ('''        lines.push([part.id, [["tr", { "data-part": part.id, "data-cut": "line:" + part.id }, [["th", { scope: "row" }, [part.title]], ["td", {}, listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)]]]]]]);
''',
         '''        lines.push([part.id, [["tr", { "data-part": part.id, "data-cut": "line:" + part.id }, [text("line:" + part.id + ":title", "th", { scope: "row" }, [part.title]),
          apart ? ["td", {}, joined(listed, "; ").concat(inputNote(part))] : text("line:" + part.id, "td", {}, listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)])]]]]);
'''),
        ('''    blocks.push(["summary", ["div", { "class": "fr-two", "data-block": "summary" }, [left].concat(lines.length && !goes("summary:lines", word("final_summary")) ? [["div", { "class": "fr-summary", "data-cut": "summary:lines" }, [
      heading(word("final_summary")), ["table", {}, [["tbody", { "data-rows": "summary" }, inOrder("summary", lines)]]]]]] : [])]]);
''',
         '''    var beside_ = [["div", { "class": "fr-summary", "data-cut": "summary:lines" }, [
      heading("summary", word("final_summary")), ["table", {}, [["tbody", { "data-rows": "summary" }, inOrder("summary", lines)]]]]]];
    blocks.push(["summary", ["div", { "class": "fr-two", "data-block": "summary" }, [left].concat(lines.length && !goes("summary:lines", word("final_summary")) ? beside_ : [])]]);
'''),
        ('''        : [["p", { "class": "fr-small", "data-strip": "none", "data-cut": "copies:strip" }, [word("final_no_strip")]]];
      var wordsOf = goes("copies:changes", word("final_no_karyotype"), !!told) ? [] : [["p", { "class": "fr-small", "data-cut": "copies:changes" }, [word("final_no_karyotype")]]];
''',
         '''        : [["p", { "class": "fr-small", "data-strip": "none", "data-cut": "copies:strip" }, [text("copies:strip", "span", {}, [word("final_no_strip")])]]];
      var wordsOf = goes("copies:changes", word("final_no_karyotype"), !!told) ? [] : [["p", { "class": "fr-small", "data-cut": "copies:changes" }, [text("copies:changes", "span", {}, [word("final_no_karyotype")])]]];
'''),
        ('''        wordsOf = goes("copies:changes", told.head) ? [] : [["p", { "data-cut": "copies:changes" }, [["b", {}, [told.head + ": " + told.changes + "."]]].concat(
          told.parent ? [" " + told.parent.charAt(0).toUpperCase() + told.parent.slice(1) + "."] : [])]];
''',
         '''        wordsOf = goes("copies:changes", told.head) ? [] : [["p", { "data-cut": "copies:changes" }, [text("copies:changes", "span", {}, [["b", {}, [told.head + ": " + told.changes + "."]]].concat(
          told.parent ? [" " + told.parent.charAt(0).toUpperCase() + told.parent.slice(1) + "."] : []))]]];
'''),
        ('''          held.genes.push([["span", { "class": "fr-gene", "data-table": x.table, "data-key": x.row.key }, gene]]);
          if (note(x.row)) { written.push(["div", { "class": "fr-note", "data-note-of": x.table, "data-key": x.row.key }, gene.concat([" "], note(x.row))]); }
''',
         '''          held.genes.push([["span", { "class": "fr-gene", "data-table": x.table, "data-key": x.row.key }, [text("cell:" + x.table + "|" + x.row.key, "span", {}, gene)]]]);
          if (note(x.table, x.row)) { written.push(["div", { "class": "fr-note", "data-note-of": x.table, "data-key": x.row.key }, gene.concat([" "], note(x.table, x.row))]); }
'''),
        ('''            [["b", {}, [(b.state === "loss" ? "▼" : "▲") + " " + b.reading + ": "]]].concat(joined(b.genes, ", "))]);
''',
         '''            [text(name, "b", {}, [(b.state === "loss" ? "▼" : "▲") + " " + b.reading + ": "])].concat(joined(b.genes, ", "))]);
'''),
        ('''      if (told && note(chosenRow.row)) { right.push(["div", { "class": "fr-note" }, note(chosenRow.row)]); }
      if (right.length && goes("copies:iscn", plain(right))) { right = []; }
''',
         '''      if (right.length) { right = goes("copies:iscn", plain(right)) ? [] : [text("copies:iscn", "div", {}, right)]; }
      if (told && note(chosenRow.table, chosenRow.row)) { right.push(["div", { "class": "fr-note" }, note(chosenRow.table, chosenRow.row)]); }
'''),
        ('''      blocks.push([copiesPart.id, ["section", { "class": "fr-part", "data-part": copiesPart.id, "data-block": copiesPart.id }, [heading(word("final_copies"), under)].concat(body, [
''',
         '''      blocks.push([copiesPart.id, ["section", { "class": "fr-part", "data-part": copiesPart.id, "data-block": copiesPart.id }, [heading("block:" + copiesPart.id, word("final_copies"), under)].concat(body, [
'''),
        ('''        chosen && !same && own.rerun ? [["p", { "class": "fr-small" }, [filled(own.rerun, { key: chosen.key })]]] : [])]]);
''',
         '''        chosen && !same && own.rerun ? [text("copies:rerun", "p", { "class": "fr-small" }, [filled(own.rerun, { key: chosen.key })])] : [])]]);
'''),
        ('''      if (note(row)) { out.push(["tr", { "class": "fr-note", "data-note-of": table, "data-key": row.key }, [["td", { colspan: String(width) }, note(row)]]]); }
''',
         '''      if (note(table, row)) { out.push(["tr", { "class": "fr-note", "data-note-of": table, "data-key": row.key }, [["td", { colspan: String(width) }, note(table, row)]]]); }
'''),
        ('''          rows.push([x.table + "|" + x.row.key, lineOf(x.table, x.row, columns.length, columns.map(function (_c, n) { return ["td", {}, nodes(x.table, "row", n, x.get)]; }),
''',
         '''          rows.push([x.table + "|" + x.row.key, lineOf(x.table, x.row, columns.length, columns.map(function (c, n) { return text("cell:" + x.table + "|" + x.row.key + ":" + c.heading, "td", {}, nodes(x.table, "row", n, x.get)); }),
'''),
        ('''          ["thead", {}, [["tr", {}, columns.map(function (c) { return ["th", { scope: "col", title: c.about }, [c.heading]]; })]]],
''',
         '''          ["thead", {}, [["tr", {}, columns.map(function (c) { return text("head:" + part.id + ":" + c.heading, "th", { scope: "col", title: c.about }, [c.heading]); })]]],
'''),
        ('''      blocks.push([part.id, ["section", { "class": "fr-part", "data-part": part.id, "data-block": part.id }, [heading(part.title, (final.under || {})[part.id])]
        .concat(held.length ? held : [["p", { "class": "fr-small" }, [word("final_none_included")]]])]]);
''',
         '''      blocks.push([part.id, ["section", { "class": "fr-part", "data-part": part.id, "data-block": part.id }, [heading("block:" + part.id, part.title, (final.under || {})[part.id])]
        .concat(held.length ? held : [text("block:" + part.id + ":none", "p", { "class": "fr-small" }, [word("final_none_included")])])]]);
'''),
        ('''        drawn.push([section.table + "|" + row.key, lineOf(section.table, row, section.columns.length, row.cells.map(function (c, n) { return ["td", {}, [{ "long": shownAs((specs[section.table].form || {}).styles, section.columns[n].name, c) }]]; }))]);
''',
         '''        drawn.push([section.table + "|" + row.key, lineOf(section.table, row, section.columns.length, row.cells.map(function (c, n) { return text("cell:" + section.table + "|" + row.key + ":" + section.columns[n].name, "td", {}, [{ "long": shownAs((specs[section.table].form || {}).styles, section.columns[n].name, c) }]); }))]);
'''),
        ('''      rest = rest.concat([["h3", {}, [section.title]]], beside(section.table), [["table", { "class": "fr-table fr-wide" }, [
        ["thead", {}, [["tr", {}, section.columns.map(function (c) { return ["th", { scope: "col" }, [{ "long": c.label.replace(/_/g, " ") }]]; })]]],
''',
         '''      rest = rest.concat([text("title:" + section.table, "h3", {}, [section.title])], beside(section.table), [["table", { "class": "fr-table fr-wide" }, [
        ["thead", {}, [["tr", {}, section.columns.map(function (c) { return text("head:" + section.table + ":" + c.name, "th", { scope: "col" }, [{ "long": c.label.replace(/_/g, " ") }]); })]]],
'''),
        ('''    if (rest.length) { full.other = [word("final_other"), true]; blocks.push(["other", ["section", { "class": "fr-part", "data-part": "other", "data-block": "other" }, [heading(word("final_other"))].concat(rest)]]); }
''',
         '''    if (rest.length) { full.other = [word("final_other"), true]; blocks.push(["other", ["section", { "class": "fr-part", "data-part": "other", "data-block": "other" }, [heading("block:other", word("final_other"))].concat(rest)]]); }
'''),
        ('''      heading(word("case_interpretation")),
      ["p", { id: "case-interpretation", "class": model.case_interpretation ? "fr-said" : "fr-said fr-open" }, [model.case_interpretation || word("final_no_interpretation")]]]]]);
''',
         '''      heading("block:interpretation", word("case_interpretation")),
      ["p", { id: "case-interpretation", "class": model.case_interpretation ? "fr-said" : "fr-said fr-open" }, model.case_interpretation ? typed("case", model.case_interpretation) : [word("final_no_interpretation")]]]]]);
'''),
        ('''      var text = signed[name];
      return ["span", { "class": "fr-signed", "data-cut": "foot:" + name }, [["b", {}, [word("final_" + name) + ": "]], ["span", { id: "final-" + name, "class": text ? "" : "fr-line" }, [text]]]];
''',
         '''      var words_ = signed[name];
      return ["span", { "class": "fr-signed", "data-cut": "foot:" + name }, [text("foot:" + name, "b", {}, [word("final_" + name) + ": "]), ["span", { id: "final-" + name, "class": words_ ? "" : "fr-line" }, typed(name, words_)]]];
'''),
        ('''    return { page: ["article", { "class": "fr" }, page], parts: named, removed: removed };
''',
         '''    var box = warnings(wrong.concat(waiting.map(function (name) { return filled(word("final_edit_waits"), { text: saidIn(edits[name].is), was: saidIn(edits[name].was), now: saidIn(texts[name]) }); })));
    page = page.slice(0, warned).concat(box, page.slice(warned));
    return { page: ["article", { "class": "fr" }, page], parts: named, removed: removed, texts: texts, waiting: waiting,
             lost: Object.keys(edits).filter(function (name) { return !(name in texts) && !removed.some(function (r) { return name.indexOf(r) === 0 || (r.indexOf("row:") === 0 && name.indexOf(r.slice(4)) >= 0); }); }) };
'''),
        ('''  return { sheet: sheet, whole: whole, plain: plain, arranged: arranged, keeps: keeps, build: build, cellNodes: cellNodes };
''',
         '''  return { sheet: sheet, whole: whole, plain: plain, runNodes: runNodes, saidIn: saidIn, arranged: arranged, keeps: keeps, build: build, cellNodes: cellNodes };
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        (r'''    return re.sub(r"\s+", " ", "".join(map(words, nodes))).strip()


''',
         r'''    return re.sub(r"\s+", " ", "".join(map(words, nodes))).strip()


LOOKS_OF_TEXT = "bisr"      # bold, italic, small; regular, where the place itself is bold


def runs_of(nodes) -> list:
    """The words of some nodes as runs, [[text, looks]]: looks holds b, i and s for bold,
    italic and small, and r for regular words in a bold place. A block begins a line of its own. (runsOf of report_sheet.js.)"""
    out, breaks = [], [False]

    def put(text, looks):
        if text:
            if breaks[0] and out:
                text = "\n" + text
            breaks[0] = False
            if out and out[-1][1] == looks:
                out[-1][0] += text
            else:
                out.append([text, looks])

    def walk(node, looks):
        if isinstance(node, (str, dict)):
            put(node if isinstance(node, str) else node.get("long", ""), looks)
            return
        block = node[0] in ("div", "p")
        more = {"b"} if node[0] == "b" else {"i"} if node[0] == "i" else {
            x for x, name in (("s", "fr-small"), ("r", "fr-regular")) if name in node[1].get("class", "").split()}
        breaks[0] = breaks[0] or block
        for child in node[2]:
            walk(child, "".join(x for x in LOOKS_OF_TEXT if x in set(looks) | more))
        breaks[0] = breaks[0] or block
    for node in nodes:
        walk(node, "")
    return out


def run_nodes(runs) -> list:
    """The nodes of runs: what runs_of reads."""
    out = []
    for text, looks in runs:
        node = text
        for look, tag, attributes in (("r", "span", {"class": "fr-regular"}), ("s", "span", {"class": "fr-small"}), ("i", "i", {}), ("b", "b", {})):
            node = [tag, attributes, [node]] if look in looks else node
        out.append(node)
    return out


def said_in(runs) -> str:
    """The words of runs, for a comparison: without looks, each gap one space."""
    return re.sub(r"\s+", " ", "".join(text for text, _looks in runs)).strip()


def clean_runs(runs) -> list | None:
    """Runs from a file that comes from outside: texts, and the looks of LOOKS_OF_TEXT."""
    if not isinstance(runs, list) or not all(isinstance(r, list) and len(r) == 2 and isinstance(r[0], str) and isinstance(r[1], str) for r in runs):
        return None
    return [[text, "".join(x for x in LOOKS_OF_TEXT if x in looks)] for text, looks in runs]


def edits_of(selection) -> dict:
    """What the reader wrote over a text of the final report: {name of the text: {was: the
    original it stood for, is: the text of the reader}}, both as runs."""
    held, out = selection.get("edits"), {}
    for name, one in (held.items() if isinstance(held, dict) else ()):
        was, now = (clean_runs(one.get(k)) for k in ("was", "is")) if isinstance(one, dict) else (None, None)
        if was is not None and now is not None:
            out[str(name)] = {"was": was, "is": now}
    return out


def looks_of(selection) -> dict:
    """The bold and italic of what the reader typed: {name of the text: runs}."""
    held = selection.get("looks")
    made = {str(name): clean_runs(runs) for name, runs in held.items()} if isinstance(held, dict) else {}
    return {name: runs for name, runs in made.items() if runs is not None}


'''),
        ('''    """{page: the tree, parts: {name: {title, holds}}, removed: [name]}: the page, what of it can
''',
         '''    """{page: the tree, parts: {name: {title, holds}}, removed: [name], texts: {name: runs},
    waiting: [name], lost: [name]}: the page, what of it can
'''),
        ('''    and the last line of the foot are never left out."""
''',
         '''    and the last line of the foot are never left out.

    Every text but those two and what a selection that no longer matches says has a name (data-text)
    and can be written over (said.edits, edits_of): the reader signs, so that holds for measured values
    too. `texts` holds the originals. An edit is applied while its original is the one it was written
    over; where that has changed the page prints the original of today and says that an edit waits
    for a choice (`waiting`). `lost`: the edits of texts this page does not have."""
'''),
        ('''    asked, named, removed = said.get("removed") or {}, {}, []
''',
         '''    asked, named, removed = said.get("removed") or {}, {}, []
    edits, looks, texts, waiting = said.get("edits") or {}, said.get("looks") or {}, {}, []

    def text(name, tag, attributes, nodes_):
        """A node whose words the reader can write over, by its name."""
        texts[name] = runs_of(nodes_)
        out, one = dict(attributes, **{"data-text": name}), edits.get(name)
        if one and said_in(one["was"]) != said_in(texts[name]):
            waiting.append(name)
        elif one:
            out["class"] = " ".join([c for c in out.get("class", "").split() if c not in ("fr-blank", "fr-line")] + ["fr-edited"])
            nodes_ = run_nodes(one["is"])
        return [tag, out, nodes_]

    def typed(name, words_):
        """What the reader typed, with its bold and italic while the words are the same."""
        runs = looks.get(name)
        return run_nodes(runs) if runs and "".join(t for t, _l in runs) == words_ else [words_]
'''),
        ('''        return [["p", {"class": "fr-small", "data-beside": table}, cell_nodes(c["pieces"], lambda _n: None, {}, words)]
''',
         '''        return [text(f"beside:{table}", "p", {"class": "fr-small", "data-beside": table}, cell_nodes(c["pieces"], lambda _n: None, {}, words))
'''),
        ('''    def note(row):
        return [["span", {"class": "fr-label"}, [word("interpretation") + ": "]], row["interpretation"]] if row.get("interpretation") else None
''',
         '''    def note(table, row):
        return [["span", {"class": "fr-label"}, [word("interpretation") + ": "]],
                ["span", {"class": "fr-typed"}, typed(f"{table}|{row['key']}", row["interpretation"])]] if row.get("interpretation") else None
'''),
        ('''    def heading(text, under=""):
        return ["div", {"class": "fr-heading"}, [["h2", {}, [text]], ["span", {"class": "fr-under"}, [under]]]]
''',
         '''    def heading(name, title, under=""):
        return ["div", {"class": "fr-heading"}, [text(f"{name}:title", "h2", {}, [title])] + ([text(f"{name}:under", "span", {"class": "fr-under"}, [under])] if under else [])]
'''),
        ('''                text = filled(specs[other["table"]]["form"]["labels"]["follows_columns"], key=other["key"])
                out.append(["p", {"class": "fr-small", "data-follows": table}, [text]])
''',
         '''                out.append(text(f"follows:{table}", "p", {"class": "fr-small", "data-follows": table}, [filled(specs[other["table"]]["form"]["labels"]["follows_columns"], key=other["key"])]))
'''),
        ('''            {"svg": d["svg"]}, ["figcaption", {}, [["b", {}, [d["title"]]], under]]]]
''',
         '''            {"svg": d["svg"]}, text(f"drawing:{d['id']}", "figcaption", {}, [["b", {}, [d["title"]]], under])]]
'''),
        ('''        ["div", {}, [["div", {"class": "fr-brand"}, [word("final_brand")]], ["h1", {}, [word("final_title")]]]],
''',
         '''        ["div", {}, [text("brand", "div", {"class": "fr-brand"}, [word("final_brand")]), text("title", "h1", {}, [word("final_title")])]],
'''),
        ('''            ["div", {"data-field": f["id"], "data-cut": f"field:{f['id']}"}, [["dt", {}, [f["label"]]], ["dd", {"class": "" if f["text"] else "fr-blank"}, [f["text"] or ""]]]]
''',
         '''            ["div", {"data-field": f["id"], "data-cut": f"field:{f['id']}"}, [text(f"field:{f['id']}:label", "dt", {}, [f["label"]]), text(f"field:{f['id']}", "dd", {"class": "" if f["text"] else "fr-blank"}, [f["text"] or ""])]]
'''),
        ('''                                                  [a["label"] + " ", ["b", {}, [a["text"]]]] if kind == "quality" else [["b", {}, [a["label"] + ": "]], a["text"]]] for a in stand]])
''',
         '''                                                  (lambda inside, a=a, kind=kind: inside if a.get("stays") else [text(f"{kind}:{a['id']}", "span", {}, inside)])(
                                                      [a["label"] + " ", ["b", {}, [a["text"]]]] if kind == "quality" else [["b", {}, [a["label"] + ": "]], a["text"]])] for a in stand]])
'''),
        ('''    wrong = [t for t in wrong if not goes(f"warning:{t}", t)]
    if wrong:
        page.append(["ul", {"class": "fr-warning", "role": "alert"}, [["li", {"data-cut": f"warning:{t}"}, [t]] for t in wrong]])
''',
         '''    warned = len(page)

    def warnings(wrong):
        """The box of what no longer matches, before the circle; asked once every text has its name."""
        wrong = [t for t in wrong if not goes(f"warning:{t}", t)]
        return [["ul", {"class": "fr-warning", "role": "alert"}, [["li", {"data-cut": f"warning:{t}"}, [t]] for t in wrong]]] if wrong else []
'''),
        ('''                ["div", {"class": "fr-label"}, [word("final_diagnosis")]],
''',
         '''                text("diagnosis:label", "div", {"class": "fr-label"}, [word("final_diagnosis")]),
'''),
        ('''                 [signed["diagnosis"] or word("final_diagnosis_open")]]]]]],
        ] + ([] if goes("caption:circle", plain(caption)) else [["p", {"class": "fr-caption", "data-cut": "caption:circle"}, caption]])]
''',
         '''                 typed("diagnosis", signed["diagnosis"]) if signed["diagnosis"] else [word("final_diagnosis_open")]]]]]],
        ] + ([] if goes("caption:circle", plain(caption)) else [["p", {"class": "fr-caption", "data-cut": "caption:circle"}, [text("caption:circle", "span", {}, caption)]]])]
'''),
        ('''        listed = []
''',
         '''        listed, apart = [], False      # apart: its rows stand here only, each with its own text
'''),
        ('''            text = note(row) if alone else None
            listed.append([["div", {"class": "fr-one", "data-table": table, "data-key": row["key"]}, one]]
                          + ([["div", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]}, text]] if text else [])
''',
         '''            apart = apart or alone
            listed.append([["div", {"class": "fr-one", "data-table": table, "data-key": row["key"]}, [text(f"cell:{table}|{row['key']}:summary", "div", {}, one)]]]
                          + ([["div", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]}, note(table, row)]] if note(table, row) else [])
'''),
        ('''            lines.append((part["id"], [["tr", {"data-part": part["id"], "data-cut": f"line:{part['id']}"}, [["th", {"scope": "row"}, [part["title"]]],
                                                                         ["td", {}, joined(listed, "; ") + input_note(part) if listed else [none_of(part)]]]]]))
''',
         '''            lines.append((part["id"], [["tr", {"data-part": part["id"], "data-cut": f"line:{part['id']}"}, [text(f"line:{part['id']}:title", "th", {"scope": "row"}, [part["title"]]),
                (lambda inside: ["td", {}, inside] if apart else text(f"line:{part['id']}", "td", {}, inside))(joined(listed, "; ") + input_note(part) if listed else [none_of(part)])]]]))
'''),
        ('''        heading(word("final_summary")), ["table", {}, [["tbody", {"data-rows": "summary"}, in_order("summary", lines)]]]]]]
''',
         '''        heading("summary", word("final_summary")), ["table", {}, [["tbody", {"data-rows": "summary"}, in_order("summary", lines)]]]]]]
'''),
        ('''        body = [figure(strip, True)] if shown else [] if strip or goes("copies:strip", word("final_no_strip"), False) else [["p", {"class": "fr-small", "data-strip": "none", "data-cut": "copies:strip"}, [word("final_no_strip")]]]
        words_of = [] if goes("copies:changes", word("final_no_karyotype"), told) else [["p", {"class": "fr-small", "data-cut": "copies:changes"}, [word("final_no_karyotype")]]]
''',
         '''        body = [figure(strip, True)] if shown else [] if strip or goes("copies:strip", word("final_no_strip"), False) else [["p", {"class": "fr-small", "data-strip": "none", "data-cut": "copies:strip"}, [text("copies:strip", "span", {}, [word("final_no_strip")])]]]
        words_of = [] if goes("copies:changes", word("final_no_karyotype"), told) else [["p", {"class": "fr-small", "data-cut": "copies:changes"}, [text("copies:changes", "span", {}, [word("final_no_karyotype")])]]]
'''),
        ('''            words_of = [] if goes("copies:changes", told["head"]) else [["p", {"data-cut": "copies:changes"}, [["b", {}, [told["head"] + ": " + told["changes"] + "."]]] + ([" " + told["parent"][:1].upper() + told["parent"][1:] + "."] if told["parent"] else [])]]
''',
         '''            words_of = [] if goes("copies:changes", told["head"]) else [["p", {"data-cut": "copies:changes"}, [text("copies:changes", "span", {}, [["b", {}, [told["head"] + ": " + told["changes"] + "."]]] + ([" " + told["parent"][:1].upper() + told["parent"][1:] + "."] if told["parent"] else []))]]]
'''),
        ('''                    [["span", {"class": "fr-gene", "data-table": table, "data-key": row["key"]}, gene]])
                if note(row):
                    written.append(["div", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]}, gene + [" "] + note(row)])
''',
         '''                    [["span", {"class": "fr-gene", "data-table": table, "data-key": row["key"]}, [text(f"cell:{table}|{row['key']}", "span", {}, gene)]]])
                if note(table, row):
                    written.append(["div", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]}, gene + [" "] + note(table, row)])
'''),
        ('''                                 [["b", {}, [f"{mark} {reading}: "]]] + joined(genes, ", ")])
''',
         '''                                 [text(name, "b", {}, [f"{mark} {reading}: "])] + joined(genes, ", ")])
'''),
        ('''        if told and note(chosen_row[1]):
            right.append(["div", {"class": "fr-note"}, note(chosen_row[1])])
        if right and goes("copies:iscn", plain(right)):
            right = []
''',
         '''        if right:
            right = [] if goes("copies:iscn", plain(right)) else [text("copies:iscn", "div", {}, right)]
        if told and note(*chosen_row[:2]):
            right.append(["div", {"class": "fr-note"}, note(*chosen_row[:2])])
'''),
        ('''        blocks.append((copies_part["id"], ["section", {"class": "fr-part", "data-part": copies_part["id"], "data-block": copies_part["id"]}, [heading(word("final_copies"), under)] + body + [
''',
         '''        blocks.append((copies_part["id"], ["section", {"class": "fr-part", "data-part": copies_part["id"], "data-block": copies_part["id"]}, [heading(f"block:{copies_part['id']}", word("final_copies"), under)] + body + [
'''),
        ('''            + ([["p", {"class": "fr-small"}, [filled(own["rerun"], key=chosen["key"])]]] if chosen and not same and own.get("rerun") else [])]))
''',
         '''            + ([text("copies:rerun", "p", {"class": "fr-small"}, [filled(own["rerun"], key=chosen["key"])])] if chosen and not same and own.get("rerun") else [])]))
'''),
        ('''                            [["td", {}, nodes(table, "row", n, get)] for n in range(len(columns))]])
''',
         '''                            [text(f"cell:{table}|{row['key']}:{c['heading']}", "td", {}, nodes(table, "row", n, get)) for n, c in enumerate(columns)]])
'''),
        ('''                    told_tablets.setdefault(part["id"], []).append([(t["id"], t["level"], keep(t["id"])) for t in service_tablets.said_of(cell, manifest["tablets"], labels)])
                if note(row):
''',
         '''                    told_tablets.setdefault(part["id"], []).append([(t["id"], t["level"], keep(t["id"])) for t in service_tablets.said_of(cell, manifest["tablets"], labels)])
                if note(table, row):
'''),
        ('''                                [["td", {"colspan": str(len(columns))}, note(row)]]])
''',
         '''                                [["td", {"colspan": str(len(columns))}, note(table, row)]]])
'''),
        ('''                ["thead", {}, [["tr", {}, [["th", {"scope": "col", "title": c["about"]}, [c["heading"]]] for c in columns]]]],
''',
         '''                ["thead", {}, [["tr", {}, [text(f"head:{part['id']}:{c['heading']}", "th", {"scope": "col", "title": c["about"]}, [c["heading"]]) for c in columns]]]],
'''),
        ('''                                    [heading(part["title"], under)] + (body or [["p", {"class": "fr-small"}, [word("final_none_included")]]])]))
''',
         '''                                    [heading(f"block:{part['id']}", part["title"], under)] + (body or [text(f"block:{part['id']}:none", "p", {"class": "fr-small"}, [word("final_none_included")])])]))
'''),
        ('''                 [["td", {}, [{"long": shown_as(styles, c["name"], cell)}]] for c, cell in zip(section["columns"], row["cells"])]]]
''',
         '''                 [text(f"cell:{section['table']}|{row['key']}:{c['name']}", "td", {}, [{"long": shown_as(styles, c["name"], cell)}]) for c, cell in zip(section["columns"], row["cells"])]]]
'''),
        ('''                     [["td", {"colspan": str(len(section["columns"]))}, note(row)]]]] if note(row) else [])))
        rest += [["h3", {}, [section["title"]]]] + beside(section["table"]) + [["table", {"class": "fr-table fr-wide"}, [
            ["thead", {}, [["tr", {}, [["th", {"scope": "col"}, [{"long": c["label"].replace("_", " ")}]] for c in section["columns"]]]]],
''',
         '''                     [["td", {"colspan": str(len(section["columns"]))}, note(section["table"], row)]]]] if note(section["table"], row) else [])))
        rest += [text(f"title:{section['table']}", "h3", {}, [section["title"]])] + beside(section["table"]) + [["table", {"class": "fr-table fr-wide"}, [
            ["thead", {}, [["tr", {}, [text(f"head:{section['table']}:{c['name']}", "th", {"scope": "col"}, [{"long": c["label"].replace("_", " ")}]) for c in section["columns"]]]]],
'''),
        ('''        blocks.append(("other", ["section", {"class": "fr-part", "data-part": "other", "data-block": "other"}, [heading(word("final_other"))] + rest]))
''',
         '''        blocks.append(("other", ["section", {"class": "fr-part", "data-part": "other", "data-block": "other"}, [heading("block:other", word("final_other"))] + rest]))
'''),
        ('''        heading(word("case_interpretation")),
''',
         '''        heading("block:interpretation", word("case_interpretation")),
'''),
        ('''         [model["case_interpretation"] or word("final_no_interpretation")]]]]))
''',
         '''         typed("case", model["case_interpretation"]) if model["case_interpretation"] else [word("final_no_interpretation")]]]]))
'''),
        ('''        text = signed[name]
        return ["span", {"class": "fr-signed", "data-cut": f"foot:{name}"}, [["b", {}, [word("final_" + name) + ": "]],
                                                 ["span", {"id": "final-" + name, "class": "" if text else "fr-line"}, [text]]]]
''',
         '''        words_ = signed[name]
        return ["span", {"class": "fr-signed", "data-cut": f"foot:{name}"}, [text(f"foot:{name}", "b", {}, [word("final_" + name) + ": "]),
                                                 ["span", {"id": "final-" + name, "class": "" if words_ else "fr-line"}, typed(name, words_)]]]
'''),
        ('''    return {"page": ["article", {"class": "fr"}, page], "parts": named, "removed": removed}
''',
         '''    page[warned:warned] = warnings(wrong + [filled(word("final_edit_waits"), text=said_in(edits[name]["is"]), was=said_in(edits[name]["was"]), now=said_in(texts[name])) for name in waiting])
    return {"page": ["article", {"class": "fr"}, page], "parts": named, "removed": removed, "texts": texts, "waiting": waiting,
            "lost": [name for name in edits if name not in texts and not any(name.startswith(r) or r.startswith("row:") and r[4:] in name for r in removed)]}
'''),
    ],
    "bin/report_builder/templates/index.html.j2": [
        ('''  <div id="final-body"></div>
''',
         '''  <div id="final-body"></div>
  <div id="final-write" class="fr-write-tools" role="toolbar" hidden></div>
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "texts written over in the final report", ".texts written over in the final report.bak", EDITS))
