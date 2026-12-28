#!/usr/bin/env python3
"""
Report: every part, drawing and row of the final report can be moved, and the order is saved with the selection. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/render_final_report.py": [
        ('''        "drawings": drawings["made"], "build": selection.get("build"),
''',
         '''        "drawings": drawings["made"], "build": selection.get("build"), "order": final_sheet.order_of(selection),
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''SECTION_COLUMNS = ["section", "order", "kind", "title", "tables", "empty", "below", "none_met", "about"]
''',
         '''# Before the name of a drawing, where it stands among the parts of the page.
DRAWING = "drawing:"
SECTION_COLUMNS = ["section", "order", "kind", "title", "tables", "empty", "below", "none_met", "drawings", "about"]
'''),
        ('''                         "none_met": "" if row["none_met"] == report_config.NONE else row["none_met"]})
''',
         '''                         "none_met": "" if row["none_met"] == report_config.NONE else row["none_met"],
                         "drawings": [] if row["drawings"].strip() == report_config.NONE else [d.strip() for d in row["drawings"].split(";")]})
'''),
        ('''        out += ([between] if out and not block else []) + one
    return out


''',
         '''        out += ([between] if out and not block else []) + one
    return out


def arranged(standard, saved) -> list:
    """The names of `standard` in the order the reader gave them. One that has come
    since stands behind the one it follows in the standard order; one that is gone is
    left out. Without a saved order the standard order."""
    there = set(standard)
    out = [name for name in dict.fromkeys(saved or []) if name in there]
    for n, name in enumerate(standard):
        if name not in out:
            before = next((p for p in reversed(standard[:n]) if p in out), None)
            out.insert(out.index(before) + 1 if before is not None else 0, name)
    return out


def order_of(selection) -> dict:
    """The order a saved selection holds: {blocks: [name], rows: {block: [name]}}."""
    held = selection.get("order")
    held = held if isinstance(held, dict) else {}
    rows = held.get("rows") if isinstance(held.get("rows"), dict) else {}
    return {"blocks": [str(b) for b in held.get("blocks") or []], "rows": {str(b): [str(k) for k in names or []] for b, names in rows.items()}}


'''),
        ('''    the report the selection was made on, or None}."""
''',
         '''    the report the selection was made on, or None, order: {blocks, rows}, the order the reader
    gave the parts, the drawings and the rows (order_of)}. The head, the failed checks, the line of
    the reviewer and the small print keep their places."""
'''),
        ('''    signed = model["signed"]
    taken = set()
''',
         '''    signed = model["signed"]
    order = said.get("order") or {"blocks": [], "rows": {}}
    blocks = []          # [(name, node)]: the parts and drawings that can be moved, in the standard order
    taken = set()

    def in_order(name, groups):
        """The groups of lines ([(name, [line])]) of a part, as the reader put them."""
        held = dict(groups)
        return [line for key in arranged([key for key, _lines in groups], order["rows"].get(name)) for line in held[key]]
'''),
        ('''            lines.append(["tr", {"data-part": part["id"]}, [["th", {"scope": "row"}, [part["title"]]],
                                                            ["td", {}, joined(listed, "; ") + input_note(part) if listed else [none_of(part)]]]])
    page.append(["div", {"class": "fr-two"}, [left, ["div", {"class": "fr-summary"}, [
        heading(word("final_summary")), ["table", {}, [["tbody", {}, lines]]]]]]])
''',
         '''            lines.append((part["id"], [["tr", {"data-part": part["id"]}, [["th", {"scope": "row"}, [part["title"]]],
                                                                         ["td", {}, joined(listed, "; ") + input_note(part) if listed else [none_of(part)]]]]]))
    blocks.append(("summary", ["div", {"class": "fr-two", "data-block": "summary"}, [left, ["div", {"class": "fr-summary"}, [
        heading(word("final_summary")), ["table", {}, [["tbody", {"data-rows": "summary"}, in_order("summary", lines)]]]]]]]))
'''),
        ('''    strip = next((d for d in said.get("drawings") or [] if d["id"] == "genome"), None)
''',
         '''    strip = next((d for d in said.get("drawings") or [] if d["id"] == "genome"), None)
    moved_out = bool(strip) and (not copies_part or DRAWING + "genome" in order["blocks"])      # moved out of the part
'''),
        ('''        body = [figure(strip)] if strip else [["p", {"class": "fr-small", "data-strip": "none"}, [word("final_no_strip")]]]
''',
         '''        body = [] if moved_out else [figure(strip)] if strip else [["p", {"class": "fr-small", "data-strip": "none"}, [word("final_no_strip")]]]
'''),
        ('''        page.append(["section", {"class": "fr-part", "data-part": copies_part["id"]}, [heading(word("final_copies"), under)] + body + [
''',
         '''        blocks.append((copies_part["id"], ["section", {"class": "fr-part", "data-part": copies_part["id"], "data-block": copies_part["id"]}, [heading(word("final_copies"), under)] + body + [
'''),
        ('''            + ([["p", {"class": "fr-small"}, [filled(own["rerun"], key=chosen["key"])]]] if chosen and not same and own.get("rerun") else [])])
''',
         '''            + ([["p", {"class": "fr-small"}, [filled(own["rerun"], key=chosen["key"])]]] if chosen and not same and own.get("rerun") else [])]))
'''),
        ('''                lines.append(["tr", {"data-table": table, "data-key": row["key"]},
                              [["td", {}, nodes(table, "row", n, get)] for n in range(len(columns))]])
''',
         '''                lines.append((f"{table}|{row['key']}", []))
                put = lines[-1][1]
                put.append(["tr", {"data-table": table, "data-key": row["key"]},
                            [["td", {}, nodes(table, "row", n, get)] for n in range(len(columns))]])
'''),
        ('''                    lines.append(["tr", {"class": "fr-below", "data-under-of": table, "data-key": row["key"], "title": cell["about"]},
                                  [["td", {"colspan": str(len(columns))}, nodes(table, "under", n, get)]]])
''',
         '''                    put.append(["tr", {"class": "fr-below", "data-under-of": table, "data-key": row["key"], "title": cell["about"]},
                                [["td", {"colspan": str(len(columns))}, nodes(table, "under", n, get)]]])
'''),
        ('''                    lines.append(["tr", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]},
                                  [["td", {"colspan": str(len(columns))}, note(row)]]])
''',
         '''                    put.append(["tr", {"class": "fr-note", "data-note-of": table, "data-key": row["key"]},
                                [["td", {"colspan": str(len(columns))}, note(row)]]])
'''),
        ('''                ["tbody", {}, lines]]]] + follows([t["table"] for t in part["tables"]])
        page.append(["section", {"class": "fr-part", "data-part": part["id"]},
                     [heading(part["title"], under)] + (body or [["p", {"class": "fr-small"}, [word("final_none_included")]]])])
''',
         '''                ["tbody", {"data-rows": part["id"]}, in_order(part["id"], lines)]]]] + follows([t["table"] for t in part["tables"]])
        blocks.append((part["id"], ["section", {"class": "fr-part", "data-part": part["id"], "data-block": part["id"]},
                                    [heading(part["title"], under)] + (body or [["p", {"class": "fr-small"}, [word("final_none_included")]]])]))
'''),
        ('''            lines.append(["tr", {"data-table": section["table"], "data-key": row["key"]},
                          [["td", {}, [{"long": shown_as(styles, c["name"], cell)}]] for c, cell in zip(section["columns"], row["cells"])]])
            if note(row):
                lines.append(["tr", {"class": "fr-note", "data-note-of": section["table"], "data-key": row["key"]},
                              [["td", {"colspan": str(len(section["columns"]))}, note(row)]]])
''',
         '''            lines.append((f"{section['table']}|{row['key']}", [
                ["tr", {"data-table": section["table"], "data-key": row["key"]},
                 [["td", {}, [{"long": shown_as(styles, c["name"], cell)}]] for c, cell in zip(section["columns"], row["cells"])]]]
                + ([["tr", {"class": "fr-note", "data-note-of": section["table"], "data-key": row["key"]},
                     [["td", {"colspan": str(len(section["columns"]))}, note(row)]]]] if note(row) else [])))
'''),
        ('''            ["tbody", {}, lines]]]] + follows([section["table"]])
''',
         '''            ["tbody", {"data-rows": section["table"]}, in_order(section["table"], lines)]]]] + follows([section["table"]])
'''),
        ('''        page.append(["section", {"class": "fr-part", "data-part": "other"}, [heading(word("final_other"))] + rest])
''',
         '''        blocks.append(("other", ["section", {"class": "fr-part", "data-part": "other", "data-block": "other"}, [heading(word("final_other"))] + rest]))
'''),
        ('''    others = [d for d in said.get("drawings") or [] if not (copies_part and d["id"] == "genome")]
    if others:
        page.append(["section", {"class": "fr-part", "data-part": "drawings"}, [heading(word("drawings"))] + [figure(d) for d in others]])
    page.append(["section", {"class": "fr-part", "data-part": "interpretation"}, [
''',
         '''    below = {name: [] for name, _node in blocks}        # the drawings under the last part that names their kind
    for d in said.get("drawings") or []:
        if d["id"] == "genome" and not moved_out:
            continue
        homes = [p["id"] for p in parts if p["id"] in below and any(d["id"] == k or k.endswith(":") and d["id"].startswith(k) for k in p.get("drawings") or [])]
        home = max(homes, key=list(below).index) if homes else list(below)[-1]
        below[home].append((DRAWING + d["id"], ["section", {"class": "fr-part fr-picture", "data-part": "drawings", "data-block": DRAWING + d["id"]}, [figure(d)]]))
    blocks = [one for name, node in blocks for one in [(name, node)] + below[name]]
    blocks.append(("interpretation", ["section", {"class": "fr-part", "data-part": "interpretation", "data-block": "interpretation"}, [
'''),
        ('''         [model["case_interpretation"] or word("final_no_interpretation")]]]])
''',
         '''         [model["case_interpretation"] or word("final_no_interpretation")]]]]))
    held = dict(blocks)
    page += [held[name] for name in arranged([name for name, _node in blocks], order["blocks"])]
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.fr-one > .fr-tick { float: right; margin: 0 0 0 6px; }
''',
         '''.fr-one > .fr-tick { float: right; margin: 0 0 0 6px; }
.fr [data-block] { position: relative; }
.fr .fr-own { position: relative; }
#final-order { max-width: 210mm; margin: 0 auto 10px; color: var(--cr-soft); font-size: 13px; }
.fr-move { position: absolute; left: -17mm; top: 0; display: inline-flex; flex-wrap: wrap; width: 46px; justify-content: center; background: #fff; border: 1px solid var(--cr-line); border-radius: 6px; padding: 2px; z-index: 2; }
.fr-move-row { left: calc(100% + 10mm + 6px); top: 0; width: auto; flex-wrap: nowrap; }
.fr-part > .fr-drawing > .fr-move { top: 16px; } .fr-picture > .fr-drawing > .fr-move { top: 0; }
.fr-move button, .fr-handle { width: 20px; height: 22px; padding: 0; border: 0; background: none; color: #45515d; font: 11px/22px system-ui, sans-serif; text-align: center; border-radius: 4px; }
.fr-handle { cursor: grab; font-size: 15px; }
.fr-move button:hover:not(:disabled), .fr-handle:hover { background: #eaf1f8; color: var(--cr-link); }
.fr-move button:disabled { color: #c3cbd3; }
.fr-drop-before { box-shadow: 0 -3px 0 0 var(--cr-link); }
.fr-drop-behind { box-shadow: 0 3px 0 0 var(--cr-link); }
.fr-drawing { position: relative; }
'''),
        ('''@media screen { .final .fr-note[data-note-of], .final #case-interpretation { display: none; } .final .fr { overflow-x: auto; } }
''',
         '''@media screen { .final .fr-note[data-note-of], .final #case-interpretation { display: none; } }
@media screen and (max-width: 1040px) { .final .fr { overflow-x: auto; } .final .fr-move { position: static; width: auto; margin: 0 0 4px; } .final .fr-move-row { flex-wrap: wrap; width: 46px; } }
'''),
    ],
    "bin/report_builder/assets/js/report_engine.js": [
        ('''     * drawing starts outside it, and including a finding includes none. */
    this.drawings = Object.create(null);
  }
''',
         '''     * drawing starts outside it, and including a finding includes none. */
    this.drawings = Object.create(null);
    /* The order the reader gave the parts, the drawings and the rows of the final
     * report: the names of the parts, and for each part the names of its rows. */
    this.order = { blocks: [], rows: {} };
  }

  /* Puts one name of a list before (or behind) another, and keeps the list as the
   * order of the parts, or of the rows of a part. */
  Selection.prototype.move = function (part, names, name, to) {
    var list = names.filter(function (n) { return n !== name; });
    list.splice(Math.max(0, Math.min(list.length, to)), 0, name);
    if (part === null) { this.order.blocks = list; } else { this.order.rows[part] = list; }
  };
  Selection.prototype.standardOrder = function () { this.order = { blocks: [], rows: {} }; };
  Selection.prototype.hasOrder = function () { return this.order.blocks.length > 0 || Object.keys(this.order.rows).length > 0; };
'''),
        ('''      this.drawings = Object.create(null);
''',
         '''      this.drawings = Object.create(null);
      this.standardOrder();
'''),
        ('''    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }
''',
         '''    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }
    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
'''),
        ('''    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });
''',
         '''    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });
    var order = data.order && typeof data.order === "object" ? data.order : {};
    selection.order.blocks = Array.isArray(order.blocks) ? order.blocks.map(String) : [];
    Object.keys(order.rows || {}).forEach(function (part) { if (Array.isArray(order.rows[part])) { selection.order.rows[part] = order.rows[part].map(String); } });
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''    var said = { drawings: [], gaps: {}, build: selection.build || null };
''',
         '''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order };
'''),
        ('''    var page = window.ReportSheet.build(window.ReportSheet.sheet(manifest, report, said), document);
''',
         '''    var page = window.ReportSheet.build(window.ReportSheet.sheet(manifest, report, said), document);
    box.appendChild(el("p", { class: "fr-screen", id: "final-order" }, [labels.final_order_about + " ", el("button", { type: "button", class: "cr-button", id: "final-standard-order",
      disabled: selection.hasOrder() ? null : "disabled", text: labels.final_standard_order, onclick: function () { selection.standardOrder(); remember(); openFinal(); } })]));
'''),
        ('''    onScreen(page, report);
''',
         '''    onScreen(page, report);
    movable(page);
'''),
        ('''    window.scrollTo(0, top);
''',
         r'''    window.scrollTo(0, top);
    if (movedNow) {        /* the reader who moved a part by a button stays on it */
      var again = Array.prototype.filter.call(page.querySelectorAll(".fr-move"), function (m) { return m.getAttribute("data-moves") === movedNow.name && m.getAttribute("data-moves-in") === (movedNow.part || ""); })[0];
      var button = again && (again.querySelector('[data-act="' + movedNow.act + '"]:not(:disabled)') || again.querySelector("button:not(:disabled)"));
      if (button) { button.focus(); }
      movedNow = null;
    }
  }

  /* ---- the order of the parts, the drawings and the rows of the final report */

  var movedNow = null, dragged = null;
  /* The name of a line of a part: that of the row it belongs to. */
  function rowName(tr) {
    var table = tr.getAttribute("data-table") || tr.getAttribute("data-under-of") || tr.getAttribute("data-note-of");
    return table ? table + "|" + tr.getAttribute("data-key") : tr.getAttribute("data-part");
  }
  function shownWords(node) {
    if (!node) { return ""; }
    var copy = node.cloneNode(true);
    Array.prototype.forEach.call(copy.querySelectorAll(".fr-screen, svg"), function (n) { n.parentNode.removeChild(n); });
    return copy.textContent.replace(/\s+/g, " ").trim().slice(0, 80);
  }
  /* Puts a handle, an arrow up, an arrow down and "to the top" beside every part and
   * drawing and every row that has another beside it. On the screen only. */
  function movable(page) {
    var labels = manifest.labels || {};
    function blocks() { return Array.prototype.filter.call(page.children, function (n) { return n.hasAttribute("data-block"); }).map(function (n) { return n.getAttribute("data-block"); }); }
    function rows(body) { return Array.prototype.filter.call(body.children, function (tr) { return tr.hasAttribute("data-table") || tr.hasAttribute("data-part"); }).map(rowName); }
    function put(part, names, name, to, act, title) {
      selection.move(part, names, name, to);
      var list = part === null ? selection.order.blocks : selection.order.rows[part];
      movedNow = act ? { part: part, name: name, act: act } : null;
      document.getElementById("final-moved").textContent = filled(labels.final_moved, { name: title, n: list.indexOf(name) + 1, m: list.length });
      remember();
      openFinal();
    }
    /* `at` is the place of the name in the list, or, for a drawing inside a part, that of the part. */
    function tools(part, names, name, title, inside) {
      var at = names.indexOf(inside === undefined ? name : inside), last = names.length - 1, own = inside === undefined;
      function button(act, sign, words, to, off) {
        return el("button", { type: "button", "data-act": act, title: filled(words, { name: title }), "aria-label": filled(words, { name: title }), disabled: off ? "disabled" : null, text: sign,
          onclick: function () { put(part, names, name, to, act, title); } });
      }
      var handle = el("span", { class: "fr-handle", draggable: "true", "aria-hidden": "true", title: labels.final_move_handle, text: "\u2807" });
      handle.addEventListener("dragstart", function (ev) {
        dragged = { part: part, names: names, name: name, title: title };
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", name);
        var whole = handle.closest(part === null ? "[data-block]" : "tr");
        if (whole && ev.dataTransfer.setDragImage) { ev.dataTransfer.setDragImage(whole, 0, 0); }
      });
      handle.addEventListener("dragend", function () { dragged = null; mark(null); });
      return el("span", { class: "fr-screen fr-move" + (part === null ? "" : " fr-move-row"), "data-moves": name, "data-moves-in": part || "", role: "group" }, [handle,
        button("move-up", "\u25b2", labels.final_move_up, own ? at - 1 : at, own && at === 0),
        button("move-down", "\u25bc", labels.final_move_down, at + 1, own && at === last),
        button("move-top", "\u2912", labels.final_move_top, 0, own && at === 0)]);
    }
    function mark(node, behind) {
      Array.prototype.forEach.call(page.querySelectorAll(".fr-drop-before, .fr-drop-behind"), function (n) { n.classList.remove("fr-drop-before", "fr-drop-behind"); });
      if (node) { node.classList.add(behind ? "fr-drop-behind" : "fr-drop-before"); }
    }
    /* Where what is dragged would come to stand: {node, name, behind}. */
    function over(ev) {
      if (!dragged) { return null; }
      var node, name, box;
      if (dragged.part === null) { node = ev.target.closest("[data-block]"); name = node && node.getAttribute("data-block"); }
      else {
        node = ev.target.closest("tr");
        if (!node || !node.parentNode.hasAttribute("data-rows") || node.parentNode.getAttribute("data-rows") !== dragged.part) { return null; }
        while (node && !node.hasAttribute("data-table") && !node.hasAttribute("data-part")) { node = node.previousElementSibling; }
        name = node && rowName(node);
      }
      if (!node || !page.contains(node) || name === dragged.name) { return null; }
      box = node.getBoundingClientRect();
      return { node: node, name: name, behind: ev.clientY > box.top + box.height / 2 };
    }
    page.addEventListener("dragover", function (ev) { var at = over(ev); mark(at && at.node, at && at.behind); if (at) { ev.preventDefault(); } });
    page.addEventListener("drop", function (ev) {
      var at = over(ev), d = dragged;
      if (!at) { return; }
      ev.preventDefault();
      dragged = null;
      put(d.part, d.names, d.name, d.names.filter(function (n) { return n !== d.name; }).indexOf(at.name) + (at.behind ? 1 : 0), null, d.title);
    });
    var names = blocks();
    Array.prototype.forEach.call(page.children, function (node) {
      if (!node.hasAttribute("data-block")) { return; }
      node.insertBefore(tools(null, names, node.getAttribute("data-block"), shownWords(node.querySelector("h2") || node.querySelector("figcaption b"))), node.firstChild);
    });
    var strip = page.querySelector('[data-part="karyotype"] > [data-drawing-of]');
    if (strip) { strip.insertBefore(tools(null, names, "drawing:" + strip.getAttribute("data-drawing-of"), shownWords(strip.querySelector("figcaption b")), "karyotype"), strip.firstChild); }
    Array.prototype.forEach.call(page.querySelectorAll("tbody[data-rows]"), function (body) {
      var list = rows(body), part = body.getAttribute("data-rows");
      if (list.length < 2) { return; }
      Array.prototype.forEach.call(body.children, function (tr) {
        if (!tr.hasAttribute("data-table") && !tr.hasAttribute("data-part")) { return; }
        var holder = tr.querySelector(".fr-own") || tr.appendChild(el("td", { class: "fr-screen fr-own" }));
        holder.appendChild(tools(part, list, rowName(tr), shownWords(tr.children[0])));
      });
    });
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''      out = out.concat(out.length && !block ? [between] : [], one);
    });
    return out;
  }

''',
         '''      out = out.concat(out.length && !block ? [between] : [], one);
    });
    return out;
  }

  /* Before the name of a drawing, where it stands among the parts of the page. */
  var DRAWING = "drawing:";

  /* The names of `standard` in the order the reader gave them. One that has come
   * since stands behind the one it follows in the standard order; one that is gone
   * is left out. Without a saved order the standard order. */
  function arranged(standard, saved) {
    var out = [];
    (saved || []).forEach(function (name) { if (standard.indexOf(name) >= 0 && out.indexOf(name) < 0) { out.push(name); } });
    standard.forEach(function (name, n) {
      if (out.indexOf(name) >= 0) { return; }
      var before = standard.slice(0, n).filter(function (p) { return out.indexOf(p) >= 0; }).pop();
      out.splice(before === undefined ? 0 : out.indexOf(before) + 1, 0, name);
    });
    return out;
  }

'''),
        ('''      return ["figure", { "class": "fr-drawing", "data-drawing-of": d.id }, [{ svg: d.svg }, ["figcaption", {}, [["b", {}, [d.title]], under]]]];
''',
         '''      return ["figure", { "class": "fr-drawing", "data-drawing-of": d.id }, [{ svg: d.svg }, ["figcaption", {}, [["b", {}, [d.title]], under]]]];
    }

    var order = said.order || { blocks: [], rows: {} };
    var blocks = [];   /* [name, node]: the parts and drawings that can be moved, in the standard order */
    /* The groups of lines ([name, [line]]) of a part, as the reader put them. */
    function inOrder(name, groups) {
      var held = {};
      groups.forEach(function (g) { held[g[0]] = g[1]; });
      return arranged(groups.map(function (g) { return g[0]; }), order.rows[name]).reduce(function (a, key) { return a.concat(held[key]); }, []);
'''),
        ('''        lines.push(["tr", { "data-part": part.id }, [["th", { scope: "row" }, [part.title]], ["td", {}, listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)]]]]);
''',
         '''        lines.push([part.id, [["tr", { "data-part": part.id }, [["th", { scope: "row" }, [part.title]], ["td", {}, listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)]]]]]]);
'''),
        ('''    page.push(["div", { "class": "fr-two" }, [left, ["div", { "class": "fr-summary" }, [
      heading(word("final_summary")), ["table", {}, [["tbody", {}, lines]]]]]]]);
''',
         '''    blocks.push(["summary", ["div", { "class": "fr-two", "data-block": "summary" }, [left, ["div", { "class": "fr-summary" }, [
      heading(word("final_summary")), ["table", {}, [["tbody", { "data-rows": "summary" }, inOrder("summary", lines)]]]]]]]]);
'''),
        ('''    var drawings = said.drawings || [], strip = drawings.filter(function (d) { return d.id === "genome"; })[0] || null;
''',
         '''    var drawings = said.drawings || [], strip = drawings.filter(function (d) { return d.id === "genome"; })[0] || null;
    var movedOut = !!strip && (!copiesPart || order.blocks.indexOf(DRAWING + "genome") >= 0);   /* moved out of the part */
'''),
        ('''      var body = [strip ? figure(strip) : ["p", { "class": "fr-small", "data-strip": "none" }, [word("final_no_strip")]]];
''',
         '''      var body = movedOut ? [] : [strip ? figure(strip) : ["p", { "class": "fr-small", "data-strip": "none" }, [word("final_no_strip")]]];
'''),
        ('''      page.push(["section", { "class": "fr-part", "data-part": copiesPart.id }, [heading(word("final_copies"), under)].concat(body, [
''',
         '''      blocks.push([copiesPart.id, ["section", { "class": "fr-part", "data-part": copiesPart.id, "data-block": copiesPart.id }, [heading(word("final_copies"), under)].concat(body, [
'''),
        ('''        chosen && !same && own.rerun ? [["p", { "class": "fr-small" }, [filled(own.rerun, { key: chosen.key })]]] : [])]);
''',
         '''        chosen && !same && own.rerun ? [["p", { "class": "fr-small" }, [filled(own.rerun, { key: chosen.key })]]] : [])]]);
'''),
        ('''          rows = rows.concat(lineOf(x.table, x.row, columns.length, columns.map(function (_c, n) { return ["td", {}, nodes(x.table, "row", n, x.get)]; }),
''',
         '''          rows.push([x.table + "|" + x.row.key, lineOf(x.table, x.row, columns.length, columns.map(function (_c, n) { return ["td", {}, nodes(x.table, "row", n, x.get)]; }),
'''),
        ('''            })));
''',
         '''            }))]);
'''),
        ('''          ["tbody", {}, rows]]]].concat(follows(part.tables.map(function (t) { return t.table; })));
''',
         '''          ["tbody", { "data-rows": part.id }, inOrder(part.id, rows)]]]].concat(follows(part.tables.map(function (t) { return t.table; })));
'''),
        ('''      page.push(["section", { "class": "fr-part", "data-part": part.id }, [heading(part.title, (final.under || {})[part.id])]
        .concat(held.length ? held : [["p", { "class": "fr-small" }, [word("final_none_included")]]])]);
''',
         '''      blocks.push([part.id, ["section", { "class": "fr-part", "data-part": part.id, "data-block": part.id }, [heading(part.title, (final.under || {})[part.id])]
        .concat(held.length ? held : [["p", { "class": "fr-small" }, [word("final_none_included")]]])]]);
'''),
        ('''        drawn = drawn.concat(lineOf(section.table, row, section.columns.length, row.cells.map(function (c, n) { return ["td", {}, [{ "long": shownAs((specs[section.table].form || {}).styles, section.columns[n].name, c) }]]; })));
''',
         '''        drawn.push([section.table + "|" + row.key, lineOf(section.table, row, section.columns.length, row.cells.map(function (c, n) { return ["td", {}, [{ "long": shownAs((specs[section.table].form || {}).styles, section.columns[n].name, c) }]]; }))]);
'''),
        ('''        ["tbody", {}, drawn]]]], follows([section.table]));
''',
         '''        ["tbody", { "data-rows": section.table }, inOrder(section.table, drawn)]]]], follows([section.table]));
'''),
        ('''    if (rest.length) { page.push(["section", { "class": "fr-part", "data-part": "other" }, [heading(word("final_other"))].concat(rest)]); }
''',
         '''    if (rest.length) { blocks.push(["other", ["section", { "class": "fr-part", "data-part": "other", "data-block": "other" }, [heading(word("final_other"))].concat(rest)]]); }
'''),
        ('''    var others = drawings.filter(function (d) { return !(copiesPart && d.id === "genome"); });
    if (others.length) { page.push(["section", { "class": "fr-part", "data-part": "drawings" }, [heading(word("drawings"))].concat(others.map(figure))]); }
    page.push(["section", { "class": "fr-part", "data-part": "interpretation" }, [
''',
         '''    var names = blocks.map(function (b) { return b[0]; }), below = {};   /* the drawings under the last part that names their kind */
    names.forEach(function (n) { below[n] = []; });
    drawings.forEach(function (d) {
      if (d.id === "genome" && !movedOut) { return; }
      var homes = parts.filter(function (p) { return names.indexOf(p.id) >= 0 && (p.drawings || []).some(function (k) { return d.id === k || (/:$/.test(k) && d.id.indexOf(k) === 0); }); })
        .map(function (p) { return names.indexOf(p.id); });
      var home = names[homes.length ? Math.max.apply(null, homes) : names.length - 1];
      below[home].push([DRAWING + d.id, ["section", { "class": "fr-part fr-picture", "data-part": "drawings", "data-block": DRAWING + d.id }, [figure(d)]]]);
    });
    blocks = blocks.reduce(function (a, b) { return a.concat([b], below[b[0]]); }, []);
    blocks.push(["interpretation", ["section", { "class": "fr-part", "data-part": "interpretation", "data-block": "interpretation" }, [
'''),
        ('''      ["p", { id: "case-interpretation", "class": model.case_interpretation ? "fr-said" : "fr-said fr-open" }, [model.case_interpretation || word("final_no_interpretation")]]]]);
''',
         '''      ["p", { id: "case-interpretation", "class": model.case_interpretation ? "fr-said" : "fr-said fr-open" }, [model.case_interpretation || word("final_no_interpretation")]]]]]);
    var node = {};
    blocks.forEach(function (b) { node[b[0]] = b[1]; });
    arranged(blocks.map(function (b) { return b[0]; }), order.blocks).forEach(function (name) { page.push(node[name]); });
'''),
        ('''  return { sheet: sheet, build: build, cellNodes: cellNodes };
''',
         '''  return { sheet: sheet, arranged: arranged, build: build, cellNodes: cellNodes };
'''),
    ],
    "bin/report_builder/templates/index.html.j2": [
        ('''    <button type="button" class="cr-button" id="final-close">Back to the report</button>
  </div>
''',
         '''    <button type="button" class="cr-button" id="final-close">Back to the report</button>
  </div>
  <span id="final-moved" class="visually-hidden" aria-live="polite"></span>
'''),
    ],
    "tools/report_pictures.py": [
        ('''event, one of the printed final report and one of an IGV page.
''',
         '''event, one of the printed final report, one of its page on the screen and one of an
IGV page.
'''),
        ('''                    reason, and drawings with captions
''',
         '''                    reason, and drawings with captions
  final_screen.png  the upper part of the same report on the screen, with what
                    the reader moves its parts, drawings and rows with
'''),
        ('''FINAL = "final_report.png"
''',
         '''FINAL = "final_report.png"
SCREEN = "final_screen.png"
'''),
        ('''                       "made-up reason, and included drawings with captions"))
''',
         '''                       "made-up reason, and included drawings with captions"))
    out.append((SCREEN, "the upper part of the final report on the screen: the handle and the arrows that move its parts, "
                        "drawings and rows"))
'''),
        ('''        page.wait_for_timeout(300)
''',
         '''        page.wait_for_timeout(300)
        page.screenshot(path=str(out_dir / SCREEN), full_page=True, clip={"x": 0, "y": 0, "width": page.viewport_size["width"], "height": 1500})
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "Report: the reader orders the final report", ".Report: the reader orders the final report.bak", EDITS))
