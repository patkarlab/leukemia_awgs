#!/usr/bin/env python3
"""
Report: which tablets of the outside services the final report prints is the choice of the reader, from a starting set of the table. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/render_final_report.py": [
        ('''        "drawings": drawings["made"], "build": selection.get("build"), "order": final_sheet.order_of(selection),
''',
         '''        "drawings": drawings["made"], "build": selection.get("build"), "order": final_sheet.order_of(selection), "tablets": final_sheet.tablets_of(selection),
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''def tablet_nodes(cell, tablets, labels) -> list:
    """What the outside services say, as coloured words (tabletNodes of report_sheet.js)."""
''',
         '''def tablets_of(selection) -> dict:
    """What a saved selection says of the tablets the final report prints:
    {parts: {part: {tablet: yes or no}}, rows: {"table|key": {tablet: yes or no}}}."""
    held = selection.get("tablets")
    held = held if isinstance(held, dict) else {}
    return {level: {str(name): {str(t): on for t, on in of.items() if isinstance(on, bool)}
                    for name, of in (held.get(level) if isinstance(held.get(level), dict) else {}).items() if isinstance(of, dict)}
            for level in ("parts", "rows")}


def keeps(tablets, saved, part, table, key):
    """Which tablets of a row are switched on: what the reader chose for the row, else for
    the part, else the starting set of the table. (keeps of report_sheet.js.)"""
    start = {t["id"] for t in (tablets or {}).get("tablets") or [] if table in t["final"]}
    own, all_ = saved["rows"].get(f"{table}|{key}") or {}, saved["parts"].get(part) or {}
    return lambda name: own.get(name, all_.get(name, name in start))


def tablet_nodes(cell, tablets, labels, keep=None) -> list:
    """What the outside services say, as coloured words (tabletNodes of report_sheet.js):
    those that are switched on and hold a record, or did not answer."""
'''),
        ('''    for t in service_tablets.said_of(cell, tablets, labels):
''',
         '''    for t in service_tablets.said_of(cell, tablets, labels):
        if t["level"] == "none" or keep and not keep(t["id"]):
            continue
'''),
        ('''def cell_nodes(pieces, get, styles, words, tablets=None, labels=None) -> list:
''',
         '''def cell_nodes(pieces, get, styles, words, tablets=None, labels=None, keep=None) -> list:
'''),
        ('''                out.append(["div", {"class": "fr-tablets"}, tablet_nodes(cell, tablets, labels)])
''',
         '''                out.append(["div", {"class": "fr-tablets"}, tablet_nodes(cell, tablets, labels, keep)])
'''),
        ('''        out += ([between] if out and not block else []) + one
    return out
''',
         '''        out += ([between] if out and not block else []) + one
    return out


def not_printed(told, parts, tablets, word) -> str:
    """The sources that were consulted for the rows of a part and are not printed, by
    part: those the reader leaves out, and those without a record; of how many of the
    rows, where others print it. One that did not answer was not consulted."""
    names, out = [(t["id"], t["label"]) for t in (tablets or {}).get("tablets") or []], []
    for part in parts:
        rows = told.get(part["id"]) if part["kind"] == "table" else None
        if not rows:
            continue

        def listed(wanted):
            found = [(name, label, sum(any(name == t and wanted(level, on) for t, level, on in row) for row in rows)) for name, label in names]
            some = {t for row in rows for t, level, on in row if on and level != "none"}      # printed for others
            return ", ".join(label if name not in some else f"{label} ({filled(word('final_tablets_of'), n=n, m=len(rows))})" for name, label, n in found if n)
        left = listed(lambda level, on: not on and level not in ("not asked", "failed"))
        without = listed(lambda level, on: on and level == "none")
        if left or without:
            out.append(f"{part['title']}: " + "; ".join(([left] if left else []) + ([f"{word('tablet_no_record')}: {without}"] if without else [])))
    return ". ".join(out)
'''),
        ('''    order = said.get("order") or {"blocks": [], "rows": {}}
''',
         '''    order = said.get("order") or {"blocks": [], "rows": {}}
    chosen_tablets = said.get("tablets") or {"parts": {}, "rows": {}}
    tablet_column = (manifest.get("tablets") or {}).get("column")
    told_tablets = {}    # {part: [[(tablet, level, switched on)] of each row]}
'''),
        ('''    def nodes(table, which, n, get):
''',
         '''    def nodes(table, which, n, get, keep=None):
'''),
        ('''        return cell_nodes(cells[table][which][n]["pieces"], get, styles, words, manifest.get("tablets"), labels) or [["span", {"class": "fr-small"}, [word("not_given")]]]
''',
         '''        return cell_nodes(cells[table][which][n]["pieces"], get, styles, words, manifest.get("tablets"), labels, keep) or [["span", {"class": "fr-small"}, [word("not_given")]]]
'''),
        ('''                            [["td", {}, nodes(table, "row", n, get)] for n in range(len(columns))]])
''',
         '''                            [["td", {}, nodes(table, "row", n, get)] for n in range(len(columns))]])
                keep = keeps(manifest.get("tablets"), chosen_tablets, part["id"], table, row["key"])
'''),
        ('''                    put.append(["tr", {"class": "fr-below", "data-under-of": table, "data-key": row["key"], "title": cell["about"]},
                                [["td", {"colspan": str(len(columns))}, nodes(table, "under", n, get)]]])
''',
         '''                    inside = nodes(table, "under", n, get, keep)
                    bare = inside == [["div", {"class": "fr-tablets"}, []]]
                    put.append(["tr", {"class": "fr-below fr-bare" if bare else "fr-below", "data-under-of": table, "data-key": row["key"], "title": cell["about"]},
                                [["td", {"colspan": str(len(columns))}, inside]]])
                cell = get(tablet_column) if tablet_column else None
                if cell and cell not in words and cell.startswith("["):
                    told_tablets.setdefault(part["id"], []).append([(t["id"], t["level"], keep(t["id"])) for t in service_tablets.said_of(cell, manifest["tablets"], labels)])
'''),
        ('''        fine.append(["p", {"data-part": "filters"}, [["b", {}, [word("final_filters_changed") + ": "]], "; ".join(told_of) or word("final_filters_none")]])
''',
         '''        fine.append(["p", {"data-part": "filters"}, [["b", {}, [word("final_filters_changed") + ": "]], "; ".join(told_of) or word("final_filters_none")]])
    left_out = not_printed(told_tablets, parts, manifest.get("tablets"), word)
    if left_out:
        fine.append(["p", {"data-part": "tablets"}, [["b", {}, [word("final_tablets_left") + ": "]], left_out]])
'''),
    ],
    "bin/report_builder/final_report.py": [
        ('''import column_store
''',
         '''import column_store
import service_tablets
'''),
        ('''                    continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                if name in saved and str(saved[name]) != cell:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": str(saved[name]), "is": cell})
''',
         '''                    continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                apart = service_tablets.told_apart(str(saved[name]), cell) if name in saved else None
                if apart:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": apart[0], "is": apart[1]})
'''),
        ('''                    "chosen": chosen[follows["table"]]})
                continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                if name in saved and str(saved[name]) != cell:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": str(saved[name]), "is": cell})
''',
         '''                    "chosen": chosen[follows["table"]]})
                continue
            cells = [cells_of[name][row] for name in spec["final_columns"]]
            saved = entry.get("cells") or {}
            for name, cell in zip(spec["final_columns"], cells):
                apart = service_tablets.told_apart(str(saved[name]), cell) if name in saved else None
                if apart:
                    changed.append({"table": spec["id"], "key": key, "column": name,
                                    "was": apart[0], "is": apart[1]})
'''),
    ],
    "bin/report_builder/service_tablets.py": [
        ('''  service_tablets   the tablets as JSON: [[tablet, words, level, text], ...]
''',
         '''  service_tablets   the tablets as JSON: [[tablet, words, level, text, says], ...]; says is
                    the side of the value: for, against, both, or "" for none
'''),
        ('''services disagree all of them are shown and none is chosen.
''',
         '''services disagree all of them are shown and none is chosen.

The tabs show every tablet. The final report prints the starting set, the column `final`
of report_tablets.tsv, until the reader chooses otherwise (keeps, final_sheet.py).
'''),
        ('''COLUMNS = ["tablet", "order", "label", "reads", "kind", "shows", "text", "tables", "about"]
RULE_COLUMNS = ["tablet", "order", "match", "value", "shown_as", "level", "basis"]
''',
         '''COLUMNS = ["tablet", "order", "label", "reads", "kind", "shows", "text", "tables", "final", "about"]
RULE_COLUMNS = ["tablet", "order", "match", "value", "shown_as", "level", "says", "basis"]
'''),
        ('''SAYS = ("strong", "warm")
''',
         '''SAYS = ("strong", "warm")
SIDES = ("for", "against", "both")
'''),
        ('''                        "tables": [t.strip() for t in row["tables"].split("|")], "about": row["about"]})
''',
         '''                        "tables": [t.strip() for t in row["tables"].split("|")], "about": row["about"],
                        "final": [] if row["final"].strip() == NONE else [t.strip() for t in row["final"].split("|")]})
        if not set(tablets[-1]["final"]) <= set(tablets[-1]["tables"]):
            raise TabletError(f"{where}: final names a table whose lines do not have the tablet")
'''),
        ('''            raise TabletError(f"{where}: the levels {', '.join(UNSTATED)} are those of the reasons, under the tablet {ALL}, and no others are")
''',
         '''            raise TabletError(f"{where}: the levels {', '.join(UNSTATED)} are those of the reasons, under the tablet {ALL}, and no others are")
        if row["says"] not in SIDES + (NONE,) or (row["level"] in UNSTATED and row["says"] != NONE):
            raise TabletError(f"{where}: says is {', '.join(SIDES)} or {NONE}, and {NONE} for a reason")
'''),
        ('''        """[id, words, level, text] of one tablet."""
        rules, found, states, said = self.rules[tablet["id"]], [], [], []
''',
         '''        """[id, words, level, text, says] of one tablet."""
        rules, found, states, said, sides = self.rules[tablet["id"]], [], [], [], set()
'''),
        ('''                rule = next(r for r in rules if r["match"] != "none" and fits(r, text))
''',
         '''                rule = next(r for r in rules if r["match"] != "none" and fits(r, text))
                sides |= {rule["says"]} - {NONE}
'''),
        ('''        return [tablet["id"], words, level, ". ".join(said)]
''',
         '''        return [tablet["id"], words, level, ". ".join(said), "both" if len(sides) > 1 else next(iter(sides), "")]
'''),
        ('''    """The tablets of a cell in words: [{id, level, said, title}] (tabletsOf of
''',
         '''    """The tablets of a cell in words: [{id, level, said, title, says}] (tabletsOf of
'''),
        ('''    for name, text, level, more in json.loads(cell):
''',
         '''    for name, text, level, more, *side in json.loads(cell):
'''),
        ('''        out.append({"id": name, "level": level, "said": known["label"] if known["kind"] == "flag" and level == "strong" else f"{known['label']} {said}",
''',
         '''        out.append({"id": name, "level": level, "says": side[0] if side else "", "said": known["label"] if known["kind"] == "flag" and level == "strong" else f"{known['label']} {said}",
'''),
        (r'''                    + (f"\n{known['about']}" if known["about"] else "")})
    return out


''',
         r'''                    + (f"\n{known['about']}" if known["about"] else "")})
    return out


def told_apart(was, now):
    """(was, now) of a cell that no longer reads as it did when the row was included, or
    None. Of a cell of tablets only the words count, and only those that differ are named:
    a colour or a side that a later table gives is no change of what a source says."""
    if was == now:
        return None
    try:
        a, b = ({t[0]: t[1] or t[2] for t in json.loads(c)} for c in (was, now)) if was.startswith("[[") and now.startswith("[[") else (None, None)
    except (ValueError, IndexError, TypeError):
        a = b = None
    if a is None:
        return was, now
    names = [n for n in dict.fromkeys([*a, *b]) if a.get(n) != b.get(n)]
    return tuple("; ".join(f"{n} {of.get(n, NONE)}" for n in names) for of in (a, b)) if names else None


'''),
        ('''    return {"column": ADDED[0], "tablets": [{"id": t["id"], "label": t["label"], "kind": t["kind"], "about": t["about"]} for t in held["tablets"]],
''',
         '''    return {"column": ADDED[0], "tablets": [{"id": t["id"], "label": t["label"], "kind": t["kind"], "about": t["about"], "final": t["final"]} for t in held["tablets"]],
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.fr-drawing { position: relative; }
''',
         '''.fr-drawing { position: relative; }
@media screen { .final .fr-bare { display: table-row; } }
.fr-switches { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 14px; margin: 6px 0 4px; font-size: 13px; }
.fr-switches .cr-button { padding: 2px 10px; min-height: 0; font-size: 13px; line-height: 1.4; }
.fr .tb[role="button"] { cursor: pointer; }
.fr .tb[role="button"]:hover { outline: 1px solid var(--cr-link); }
.fr .tb-out { background: #fff; border: 1px solid #d5dbe0; color: #5b6773; text-decoration: line-through; font-weight: 400; }
.fr-otherwise { color: #7a4a00; font-size: 12px; margin: 1px 0 3px; }
'''),
    ],
    "bin/report_builder/assets/css/final_report.css": [
        ('''.fr-below td { padding-top: 0; }
''',
         '''.fr-below td { padding-top: 0; }
.fr-bare { display: none; }
'''),
    ],
    "bin/report_builder/assets/js/report_engine.js": [
        ('''    this.order = { blocks: [], rows: {} };
  }
''',
         '''    this.order = { blocks: [], rows: {} };
    /* The tablets the final report prints, where the reader chose other than the
     * starting set: {parts: {part: {tablet: yes or no}}, rows: {"table|key": {...}}}. */
    this.tablets = { parts: {}, rows: {} };
  }

  /* Switches a tablet on or off, for a part of the final report or for one row. For a row
   * null takes its own choice back: it follows the part again. */
  Selection.prototype.setTablet = function (level, name, tablet, on) {
    var of = this.tablets[level][name] = this.tablets[level][name] || {};
    if (on === null) { delete of[tablet]; } else { of[tablet] = !!on; }
    if (!Object.keys(of).length) { delete this.tablets[level][name]; }
  };
  Selection.prototype.startTablets = function (part) { delete this.tablets.parts[part]; };
  Selection.prototype.hasTablets = function () { return Object.keys(this.tablets.parts).length + Object.keys(this.tablets.rows).length > 0; };
'''),
        ('''      this.standardOrder();
''',
         '''      this.standardOrder();
      this.tablets = { parts: {}, rows: {} };
'''),
        ('''    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
''',
         '''    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
    if (this.hasTablets()) { out.tablets = JSON.parse(JSON.stringify(this.tablets)); }
'''),
        ('''    Object.keys(order.rows || {}).forEach(function (part) { if (Array.isArray(order.rows[part])) { selection.order.rows[part] = order.rows[part].map(String); } });
''',
         '''    Object.keys(order.rows || {}).forEach(function (part) { if (Array.isArray(order.rows[part])) { selection.order.rows[part] = order.rows[part].map(String); } });
    ["parts", "rows"].forEach(function (level) {
      var held = data.tablets && typeof data.tablets === "object" ? data.tablets[level] || {} : {};
      Object.keys(held).forEach(function (name) {
        Object.keys(held[name] || {}).forEach(function (t) { if (typeof held[name][t] === "boolean") { selection.setTablet(level, name, t, held[name][t]); } });
      });
    });
'''),
        ('''        var saved = selection.tables[spec.id].get(key) || {};
        spec.final_columns.forEach(function (name, i) {
          if (name in saved && String(saved[name]) !== cells[i]) {
            changed.push({ table: spec.id, key: key, column: name, was: String(saved[name]), is: cells[i] });
          }
''',
         '''        var saved = selection.tables[spec.id].get(key) || {};
        spec.final_columns.forEach(function (name, i) {
          var apart = name in saved ? toldApart(String(saved[name]), cells[i]) : null;
          if (apart) { changed.push({ table: spec.id, key: key, column: name, was: apart[0], is: apart[1] }); }
'''),
        ('''        var saved = selection.excluded[spec.id].get(key).cells || {};
        spec.final_columns.forEach(function (name, i) {
          if (name in saved && String(saved[name]) !== cells[i]) {
            changed.push({ table: spec.id, key: key, column: name, was: String(saved[name]), is: cells[i] });
          }
''',
         '''        var saved = selection.excluded[spec.id].get(key).cells || {};
        spec.final_columns.forEach(function (name, i) {
          var apart = name in saved ? toldApart(String(saved[name]), cells[i]) : null;
          if (apart) { changed.push({ table: spec.id, key: key, column: name, was: apart[0], is: apart[1] }); }
'''),
        ('''  /* The tablets of a cell (service_tablets.py) in words: [{id, level, said, title}]. The
''',
         '''  /* The tablets of a cell (service_tablets.py) in words: [{id, level, said, title, says}]. The
'''),
        (r'''      return { id: t[0], level: level, said: known.kind === "flag" && level === "strong" ? known.label : known.label + " " + said,
        title: known.label + ": " + (level === "none" ? words.tablet_no_record : said) + (t[3] ? ". " + t[3] : "") + (known.about ? "\n" + known.about : "") };
    });
''',
         r'''      return { id: t[0], level: level, says: t[4] || "", said: known.kind === "flag" && level === "strong" ? known.label : known.label + " " + said,
        title: known.label + ": " + (level === "none" ? words.tablet_no_record : said) + (t[3] ? ". " + t[3] : "") + (known.about ? "\n" + known.about : "") };
    });
  }

  /* [was, now] of a cell that no longer reads as it did when the row was included, or
   * null (told_apart of service_tablets.py): of tablets only the words count. */
  function toldApart(was, now) {
    if (was === now) { return null; }
    var a = null, b = null;
    function words(cell) { var of = Object.create(null); JSON.parse(cell).forEach(function (t) { of[t[0]] = t[1] || t[2]; }); return of; }
    if (was.indexOf("[[") === 0 && now.indexOf("[[") === 0) { try { a = words(was); b = words(now); } catch (e) { a = null; } }
    if (!a) { return [was, now]; }
    var names = Object.keys(a).concat(Object.keys(b).filter(function (n) { return !(n in a); })).filter(function (n) { return a[n] !== b[n]; });
    return names.length ? [a, b].map(function (of) { return names.map(function (n) { return n + " " + (n in of ? of[n] : "none"); }).join("; "); }) : null;
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order };
''',
         '''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order, tablets: selection.tablets };
'''),
        ('''    onScreen(page, report);
''',
         '''    onScreen(page, report);
    tabletsOnScreen(page, report);
'''),
        ('''      movedNow = null;
    }
''',
         r'''      movedNow = null;
    }
    if (tabletNow) {       /* and so does the one who switched a tablet */
      var held = page.querySelector(tabletNow);
      if (held) { held.focus(); }
      tabletNow = null;
    }
  }

  /* ---- the tablets the final report prints */

  var tabletNow = null;
  /* On the screen every tablet of a row stands, one that is not printed pale and struck
   * through; a click takes it out or puts it back. Above the rows stand the switches of the
   * part. Where one that is left out says otherwise than one that is printed, the page says
   * so. Nothing of this is on paper. */
  function tabletsOnScreen(page, report) {
    var labels = manifest.labels || {}, column = (manifest.tablets || {}).column, cells = {};
    if (!column) { return; }
    report.sections.forEach(function (s) {
      var at = s.columns.map(function (c) { return c.name; }).indexOf(column);
      if (at >= 0) { s.rows.forEach(function (r) { cells[s.table + "|" + r.key] = r.cells[at]; }); }
    });
    function after(selector) { tabletNow = selector; remember(); openFinal(); }
    Array.prototype.forEach.call(page.querySelectorAll("[data-block]"), function (block) {
      var part = block.getAttribute("data-block"), there = {}, starts = {}, chosen = selection.tablets.parts[part] || {};
      Array.prototype.forEach.call(block.querySelectorAll(".fr-below"), function (tr) {
        var table = tr.getAttribute("data-under-of"), key = tr.getAttribute("data-key"), name = table + "|" + key, box = tr.querySelector(".fr-tablets");
        if (!box || !cells[name] || cells[name].charAt(0) !== "[") { return; }
        var keep = window.ReportSheet.keeps(manifest.tablets, selection.tablets, part, table, key), all = E.tabletsOf(cells[name], manifest.tablets, labels), printed = {};
        var follows = window.ReportSheet.keeps(manifest.tablets, { parts: selection.tablets.parts, rows: {} }, part, table, key);
        Array.prototype.forEach.call(box.querySelectorAll("[data-tablet]"), function (n) { printed[n.getAttribute("data-tablet")] = n; });
        clear(box);
        var behind = false;      /* a printed tablet stands before: the space between two is printed, any other is not */
        all.forEach(function (t) {
          there[t.id] = true;
          var node = printed[t.id], put = !!node;
          starts[t.id] = starts[t.id] || window.ReportSheet.keeps(manifest.tablets, { parts: {}, rows: {} }, part, table, key)(t.id);
          node = node || el("span", { class: "fr-screen tb tb-" + t.level.replace(/ /g, "-") + (t.level === "none" ? "" : " tb-out"), "data-tablet": t.id, title: t.title, text: t.said });
          if (box.childNodes.length) { box.appendChild(put && behind ? document.createTextNode(" ") : el("span", { class: "fr-screen", text: " " })); }
          behind = behind || put;
          box.appendChild(node);
          if (t.level === "none") { node.title += "\n" + labels.final_tablet_no_record; return; }
          node.setAttribute("role", "button");
          node.setAttribute("tabindex", "0");
          node.setAttribute("aria-pressed", String(put));
          node.title += "\n" + (put ? labels.final_tablet_take_out : labels.final_tablet_put_back);
          function turn() {
            var on = !keep(t.id);
            selection.setTablet("rows", name, t.id, on === follows(t.id) ? null : on);
            after('.fr-below[data-under-of="' + CSS.escape(table) + '"][data-key="' + CSS.escape(key) + '"] [data-tablet="' + CSS.escape(t.id) + '"]');
          }
          node.addEventListener("click", turn);
          node.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); turn(); } });
        });
        var shown = all.filter(function (t) { return printed[t.id]; }), other = all.filter(function (t) {
          return !printed[t.id] && t.says && shown.some(function (p) { return p.says && p.says !== "both" && p.says !== t.says; });
        });
        if (other.length) {
          box.parentNode.appendChild(el("div", { class: "fr-screen fr-otherwise", role: "note", text: filled(labels.final_tablets_otherwise, { list: other.map(function (t) { return t.said; }).join(", ") }) }));
        }
      });
      var names = manifest.tablets.tablets.filter(function (t) { return there[t.id]; });
      if (!names.length) { return; }
      var line = el("div", { class: "fr-screen fr-switches", role: "group", "aria-label": labels.final_tablets_choose }, [el("span", { class: "fr-label", text: labels.final_tablets_choose + ":" })]);
      names.forEach(function (t) {
        var box = el("input", { type: "checkbox", "data-tablet-switch": t.id, onchange: function () {
          selection.setTablet("parts", part, t.id, box.checked);
          after('[data-block="' + part + '"] [data-tablet-switch="' + CSS.escape(t.id) + '"]');
        } });
        box.checked = t.id in chosen ? chosen[t.id] : starts[t.id];
        line.appendChild(el("label", { class: "fr-tick", title: t.about }, [box, el("span", { text: t.label })]));
      });
      line.appendChild(el("button", { type: "button", class: "cr-button", "data-act": "tablets-start", title: labels.final_tablets_own_stay, text: labels.final_tablets_start, disabled: Object.keys(chosen).length ? null : "disabled",
        onclick: function () { selection.startTablets(part); after('[data-block="' + part + '"] [data-act="tablets-all"]'); } }));
      line.appendChild(el("button", { type: "button", class: "cr-button", "data-act": "tablets-all", title: labels.final_tablets_own_stay, text: labels.final_tablets_all,
        onclick: function () { names.forEach(function (t) { selection.setTablet("parts", part, t.id, true); }); after('[data-block="' + part + '"] [data-act="tablets-start"]'); } }));
      var heading = block.querySelector(".fr-heading");
      heading.parentNode.insertBefore(line, heading.nextSibling);
    });
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''  /* What the outside services say, as coloured words. */
  function tabletNodes(cell, tablets, labels) {
    return E.tabletsOf(cell, tablets, labels).reduce(function (out, t) {
''',
         '''  /* Which tablets of a row are switched on: what the reader chose for the row, else for
   * the part, else the starting set of the table. */
  function keeps(tablets, saved, part, table, key) {
    var start = ((tablets || {}).tablets || []).filter(function (t) { return t.final.indexOf(table) >= 0; }).map(function (t) { return t.id; });
    var own = saved.rows[table + "|" + key] || {}, all = saved.parts[part] || {};
    return function (name) { return name in own ? own[name] : name in all ? all[name] : start.indexOf(name) >= 0; };
  }

  /* What the outside services say, as coloured words: those that are switched on and hold
   * a record, or did not answer. */
  function tabletNodes(cell, tablets, labels, keep) {
    return E.tabletsOf(cell, tablets, labels).reduce(function (out, t) {
      if (t.level === "none" || (keep && !keep(t.id))) { return out; }
'''),
        ('''  function cellNodes(pieces, get, styles, isWord, tablets, labels) {
''',
         '''  function cellNodes(pieces, get, styles, isWord, tablets, labels, keep) {
'''),
        ('''        if (cell && !isWord(cell) && cell.charAt(0) === "[") { out.push(["div", { "class": "fr-tablets" }, tabletNodes(cell, tablets, labels)]); }
''',
         '''        if (cell && !isWord(cell) && cell.charAt(0) === "[") { out.push(["div", { "class": "fr-tablets" }, tabletNodes(cell, tablets, labels, keep)]); }
'''),
        ('''      out = out.concat(out.length && !block ? [between] : [], one);
    });
    return out;
''',
         '''      out = out.concat(out.length && !block ? [between] : [], one);
    });
    return out;
  }

  /* The sources that were consulted for the rows of a part and are not printed, by part
   * (not_printed of final_sheet.py). */
  function notPrinted(told, parts, tablets, word) {
    var names = ((tablets || {}).tablets || []);
    return parts.reduce(function (out, part) {
      var rows = part.kind === "table" ? told[part.id] : null;
      if (!rows) { return out; }
      function listed(wanted) {
        var some = function (id) { return rows.some(function (row) { return row.some(function (r) { return r[0] === id && r[2] && r[1] !== "none"; }); }); };   /* printed for others */
        return names.map(function (t) { return [t.label, rows.filter(function (row) { return row.some(function (r) { return r[0] === t.id && wanted(r[1], r[2]); }); }).length, t.id]; })
          .filter(function (f) { return f[1]; }).map(function (f) { return !some(f[2]) ? f[0] : f[0] + " (" + filled(word("final_tablets_of"), { n: f[1], m: rows.length }) + ")"; }).join(", ");
      }
      var left = listed(function (level, on) { return !on && level !== "not asked" && level !== "failed"; }), without = listed(function (level, on) { return on && level === "none"; });
      if (left || without) { out.push(part.title + ": " + [left, without ? word("tablet_no_record") + ": " + without : ""].filter(Boolean).join("; ")); }
      return out;
    }, []).join(". ");
'''),
        ('''    function nodes(table, which, n, get) {
      var made = cellNodes(cells[table][which][n].pieces, get, (specs[table].form || {}).styles || {}, isWord, manifest.tablets, labels);
''',
         '''    function nodes(table, which, n, get, keep) {
      var made = cellNodes(cells[table][which][n].pieces, get, (specs[table].form || {}).styles || {}, isWord, manifest.tablets, labels, keep);
'''),
        ('''    var order = said.order || { blocks: [], rows: {} };
''',
         '''    var order = said.order || { blocks: [], rows: {} };
    var chosenTablets = said.tablets || { parts: {}, rows: {} }, tabletColumn = (manifest.tablets || {}).column, toldTablets = {};   /* {part: [[[tablet, level, switched on]] of each row]} */
'''),
        ('''        listed.forEach(function (x) {
          take(x.table, x.row);
''',
         '''        listed.forEach(function (x) {
          take(x.table, x.row);
          var keep = keeps(manifest.tablets, chosenTablets, part.id, x.table, x.row.key), cell = tabletColumn ? x.get(tabletColumn) : null;
          if (cell && !isWord(cell) && cell.charAt(0) === "[") {
            (toldTablets[part.id] = toldTablets[part.id] || []).push(E.tabletsOf(cell, manifest.tablets, labels).map(function (t) { return [t.id, t.level, keep(t.id)]; }));
          }
'''),
        ('''              return ["tr", { "class": "fr-below", "data-under-of": x.table, "data-key": x.row.key, title: c.about }, [["td", { colspan: String(columns.length) }, nodes(x.table, "under", n, x.get)]]];
''',
         '''              var inside = nodes(x.table, "under", n, x.get, keep), bare = inside.length === 1 && inside[0][1]["class"] === "fr-tablets" && !inside[0][2].length;
              return ["tr", { "class": bare ? "fr-below fr-bare" : "fr-below", "data-under-of": x.table, "data-key": x.row.key, title: c.about }, [["td", { colspan: String(columns.length) }, inside]]];
'''),
        ('''      fine.push(["p", { "data-part": "filters" }, [["b", {}, [word("final_filters_changed") + ": "]], toldOf.join("; ") || word("final_filters_none")]]);
    }
''',
         '''      fine.push(["p", { "data-part": "filters" }, [["b", {}, [word("final_filters_changed") + ": "]], toldOf.join("; ") || word("final_filters_none")]]);
    }
    var leftOut = notPrinted(toldTablets, parts, manifest.tablets, word);
    if (leftOut) { fine.push(["p", { "data-part": "tablets" }, [["b", {}, [word("final_tablets_left") + ": "]], leftOut]]); }
'''),
        ('''  return { sheet: sheet, arranged: arranged, build: build, cellNodes: cellNodes };
''',
         '''  return { sheet: sheet, arranged: arranged, keeps: keeps, build: build, cellNodes: cellNodes };
'''),
    ],
    "tools/report_pictures.py": [
        ('''event, one of the printed final report, one of its page on the screen and one of an
''',
         '''event, one of the printed final report, two of its page on the screen and one of an
'''),
        ('''                    the reader moves its parts, drawings and rows with
''',
         '''                    the reader moves its parts, drawings and rows with
  final_tablets.png the small variants of that page: the switches of the sources,
                    one tablet of one variant taken out by a click
'''),
        ('''SCREEN = "final_screen.png"
''',
         '''SCREEN = "final_screen.png"
TABLETS = "final_tablets.png"
'''),
        ('''                        "drawings and rows"))
''',
         '''                        "drawings and rows"))
    out.append((TABLETS, "the small variants of the final report on the screen: which sources are printed, for all variants and "
                         "for one"))
'''),
        ('''        page.screenshot(path=str(out_dir / SCREEN), full_page=True, clip={"x": 0, "y": 0, "width": page.viewport_size["width"], "height": 1500})
''',
         '''        page.screenshot(path=str(out_dir / SCREEN), full_page=True, clip={"x": 0, "y": 0, "width": page.viewport_size["width"], "height": 1500})
        part = page.locator("#final-body [data-block]:has(.fr-switches)").first
        part.locator(".fr-below").last.locator("[role=button][aria-pressed=true]").nth(1).click()
        page.wait_for_timeout(900)
        part.screenshot(path=str(out_dir / TABLETS))
        part.locator(".fr-below").last.locator("[role=button]").nth(1).click()
        page.wait_for_timeout(900)
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "Report: the reader chooses the printed sources", ".Report: the reader chooses the printed sources.bak", EDITS))
