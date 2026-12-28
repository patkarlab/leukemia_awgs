#!/usr/bin/env python3
"""
Part D of docs/layout_drawing/v4/WORK.md: the circle around the final diagnosis
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/render_final_report.py": [
        ('''        "removed": final_sheet.removed_of(selection), "edits": final_sheet.edits_of(selection), "looks": final_sheet.looks_of(selection),
''',
         '''        "removed": final_sheet.removed_of(selection), "edits": final_sheet.edits_of(selection), "looks": final_sheet.looks_of(selection), **final_sheet.circle_of(selection),
'''),
    ],
    "bin/report_builder/assets/css/final_report.css": [
        ('''.fr-two { display: grid; grid-template-columns: 62mm minmax(0, 1fr); gap: 6mm; margin-top: 7pt; }
.fr-ring { position: relative; width: 62mm; }
''',
         '''.fr-two { display: grid; grid-template-columns: 73mm minmax(0, 1fr); gap: 6mm; margin-top: 7pt; }
.fr-ring { position: relative; width: 73mm; }
'''),
        ('''.fr-diagnosis { position: absolute; left: 21%; right: 21%; top: 22%; bottom: 22%; display: flex; flex-direction: column; justify-content: center; text-align: center; }
.fr-ring > .fr-diagnosis:only-child { position: static; padding: 12mm 0; }
.fr-diagnosis .fr-said { color: #b91c1c; font-weight: 700; font-size: 9.5pt; overflow-wrap: anywhere; white-space: pre-wrap; }
''',
         '''.fr-diagnosis { position: absolute; left: 16%; right: 16%; top: 16%; bottom: 16%; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; }
.fr-no-circle { grid-template-columns: minmax(0, 1fr); gap: 3mm; }
.fr-no-circle .fr-ring { width: auto; }
.fr-ring > .fr-diagnosis:only-child { position: static; padding: 3mm 0; }
.fr-no-circle .fr-diagnosis .fr-said { font-size: 13pt; }
.fr-arc { font-size: 8pt; line-height: 1.3; padding-left: 5mm; text-indent: -3.4mm; overflow-wrap: anywhere; position: relative; }
.fr-arc > [data-text] { text-indent: 0; }
.fr-dot { display: inline-block; width: 2.1mm; height: 2.1mm; border: 0.5mm solid; border-radius: 50%; margin-right: 1.3mm; text-indent: 0; }
.fr-diagnosis .fr-said { color: #b91c1c; font-weight: 700; font-size: 10.5pt; line-height: 1.25; overflow-wrap: anywhere; white-space: pre-wrap; }
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''#final-tools { display: contents; }
''',
         '''#final-tools { display: contents; }
.fr-choice { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; }
.fr-choice button[aria-pressed="true"] { background: var(--cr-link); color: #fff; }
'''),
    ],
    "bin/report_builder/assets/js/report_engine.js": [
        ('''    /* The bold and italic of what the reader typed (the diagnosis, the interpretations): runs. */
    this.looks = Object.create(null);
''',
         '''    /* The bold and italic of what the reader typed (the diagnosis, the interpretations): runs. */
    this.looks = Object.create(null);
    /* What stands around the final diagnosis ("copies", "rearrangements" or "none"), and whether the
     * large circle is printed; null while the reader chose nothing: the starting choice. */
    this.circle = null;
    this.big = null;
'''),
        ('''    if (Object.keys(this.looks).length) { out.looks = JSON.parse(JSON.stringify(this.looks)); }
''',
         '''    if (Object.keys(this.looks).length) { out.looks = JSON.parse(JSON.stringify(this.looks)); }
    if (this.circle) { out.circle = this.circle; }
    if (this.big !== null) { out.big_circle = this.big; }
'''),
        ('''    Object.keys(data.looks && typeof data.looks === "object" ? data.looks : {}).forEach(function (name) { if (runs(data.looks[name])) { selection.setLooks(name, data.looks[name]); } });
''',
         '''    Object.keys(data.looks && typeof data.looks === "object" ? data.looks : {}).forEach(function (name) { if (runs(data.looks[name])) { selection.setLooks(name, data.looks[name]); } });
    selection.circle = ["copies", "rearrangements", "none"].indexOf(data.circle) >= 0 ? data.circle : null;
    selection.big = typeof data.big_circle === "boolean" ? data.big_circle : null;
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''    var said = { drawings: [], gaps: {}, order: selection.order, tablets: selection.tablets, removed: selection.removed, edits: selection.edits, looks: selection.looks };
''',
         '''    var said = { drawings: [], gaps: {}, order: selection.order, tablets: selection.tablets, removed: selection.removed, edits: selection.edits, looks: selection.looks, circle: selection.circle, big: selection.big };
'''),
        ('''    onScreen(page, report);
''',
         '''    onScreen(page, report, made);
'''),
        ('''    var labels = manifest.labels || {}, box = document.getElementById("final-tools"), bare = Object.keys(made.parts).filter(function (name) { return !made.parts[name].holds && made.removed.indexOf(name) < 0; });
    clear(box);
''',
         '''    var labels = manifest.labels || {}, box = document.getElementById("final-tools"), bare = Object.keys(made.parts).filter(function (name) { return !made.parts[name].holds && made.removed.indexOf(name) < 0; });
    clear(box);
    box.appendChild(el("span", { class: "fr-choice", role: "group", "aria-label": labels.final_circle, id: "final-circle" }, [el("span", { text: labels.final_circle })].concat([
      el("span", { class: "cr-segment" }, ["copies", "rearrangements", "none"].map(function (name) {
        return el("button", { type: "button", "data-circle": name, "aria-pressed": String(made.circle === name), text: labels["final_circle_" + name],
          onclick: function () { selection.circle = name; focusAgain('[data-circle="' + name + '"]'); remember(); openFinal(); } });
      }))])));
'''),
        ('''  function onScreen(page, report) {
    var labels = manifest.labels || {};
''',
         '''  /* The button that brings the large circle back under the part that names it, or leaves it out. */
  function bigCircle(page, made) {
    var labels = manifest.labels || {}, home = (manifest.final.sections || []).filter(function (p) { return (p.drawings || []).indexOf("circle") >= 0; })[0];
    var part = home && page.querySelector('[data-block="' + home.id + '"]'), there = !!page.querySelector('[data-block="drawing:circle"]');
    if (!part || !panels || !panels.has("circle")) { return; }
    part.appendChild(el("p", { class: "fr-screen fr-tools" }, [el("button", { type: "button", class: "cr-button", id: "final-big", "aria-pressed": String(there), text: there ? labels.final_big_out : labels.final_big_add,
      onclick: function () {
        selection.big = !there;
        if (!there) { selection.setDrawing("circle", true); selection.putBack("block:drawing:circle"); }
        focusAgain("#final-big"); remember(); openFinal();
      } })]));
  }

  function onScreen(page, report, made) {
    var labels = manifest.labels || {};
    bigCircle(page, made);
'''),
        ('''        if (name !== "diagnosis") { words.classList.toggle("fr-line", text === ""); }
''',
         '''        if (name !== "diagnosis") { words.classList.toggle("fr-line", text === ""); return; }
        /* The type follows the length of the diagnosis, and the arcs keep out of it. */
        var ring = made.ring(text), old = page.querySelector(".fr-ring > svg");
        if (!ring || !old) { return; }
        words.setAttribute("style", text ? window.ReportSheet.fitStyle(window.ReportSheet.fitted(text)) : "");
        old.parentNode.replaceChild(window.ReportSheet.build({ svg: ring }, document), old);
'''),
    ],
    "bin/report_builder/assets/js/report_panels.js": [
        ('''    return { shown: shown, changed: changed, filtered: drawGenes, barCounts: function () { return genesCounts; }, chosen: chosen, viewed: viewed, openRow: openRow, rowClicked: rowClicked, carry: carry, loaded: changed, printed: printed,
''',
         '''    return { shown: shown, changed: changed, filtered: drawGenes, barCounts: function () { return genesCounts; }, chosen: chosen, viewed: viewed, openRow: openRow, rowClicked: rowClicked, carry: carry, loaded: changed, printed: printed, has: function (id) { return !!about(id); },
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        (r'''  function saidIn(runs) { return runs.map(function (r) { return r[0]; }).join("").replace(/\s+/g, " ").trim(); }

''',
         r'''  function saidIn(runs) { return runs.map(function (r) { return r[0]; }).join("").replace(/\s+/g, " ").trim(); }

  /* ---- the circle of page 1 (final_sheet.py), 400 units across: the edge the arcs start from */

  var EDGE = 143;
  /* The angle of an end of a rearrangement on the circle, or null: it lies on the other
   * reference, and is placed by its share of the arm. */
  function angleOf(places, layout, chrom, position) {
    if (position === null || isNaN(position) || !Object.prototype.hasOwnProperty.call(layout, chrom) || !Object.prototype.hasOwnProperty.call(places.chroms, chrom)) { return null; }
    var on = places.chroms[chrom][0], other = places.chroms[chrom][1], length = on[0], c0 = on[1][0], c1 = on[1][1], own = other[0], o0 = other[1][0], o1 = other[1][1], there;
    if (position <= o0) { there = position / Math.max(1, o0) * c0; }
    else if (position >= o1) { there = c1 + (position - o1) / Math.max(1, own - o1) * (length - c1); }
    else { there = c0 + (position - o0) / Math.max(1, o1 - o0) * (c1 - c0); }
    return layout[chrom][0] + Math.min(1, there / length) * layout[chrom][1];
  }
  /* The arcs of the rearrangements, in the band between the inner ring and the text in the
   * middle, which ends at `reach`: the longest deepest, each at a depth of its own, none flatter
   * than what can be seen. */
  function arcs(events, reach) {
    var deepest = Math.max(8, EDGE - reach - 5), step = Math.min(5, (deepest - 8) / Math.max(1, events.length - 1)), depth = null;
    function way(e) { var d = e.b - e.a; return d > Math.PI ? d - 2 * Math.PI : d < -Math.PI ? d + 2 * Math.PI : d; }
    return events.slice().sort(function (x, y) { return Math.abs(way(y)) - Math.abs(way(x)); }).map(function (e) {
      var d = way(e), a = e.a, path = [], n, r;
      depth = depth === null ? Math.min(deepest, 16 + Math.abs(d) * 9) : Math.max(8, Math.min(depth - step, 16 + Math.abs(d) * 9));
      if (Math.abs(d) < 0.06) { a = a + d / 2 - 0.03; d = 0.06; }      /* two ends in one place: wide enough to be seen */
      for (n = 0; n <= 40; n++) {
        r = EDGE - depth * Math.pow(Math.max(0, Math.sin(Math.PI * n / 40)), 0.55);
        path.push((200 + r * Math.sin(a + d * n / 40)).toFixed(1) + " " + (200 - r * Math.cos(a + d * n / 40)).toFixed(1));
      }
      return '<g data-arc="' + e.key + '"><path d="M' + path.join("L") + '" fill="none" stroke="' + e.colour + '" stroke-width="2.6"' + (e.hollow ? ' stroke-dasharray="7 3"' : "") + "/>" +
        [a, a + d].map(function (q) { return '<circle cx="' + (200 + EDGE * Math.sin(q)).toFixed(1) + '" cy="' + (200 - EDGE * Math.cos(q)).toFixed(1) + '" r="3.6" fill="' + (e.hollow ? "#FFFFFF" : e.colour) + '" stroke="' + e.colour + '" stroke-width="1.4"/>'; }).join("") + "</g>";
    }).join("");
  }
  /* How the final diagnosis fits into the circle: {size: points, width: points, reach: units}.
   * A long one gets smaller type down to 8 points, then more lines, and the arcs keep to what is
   * left of the band; one that fills the circle comes down to 7. */
  var NARROW = "iIjlrtf.,;:'|!()[]/- ", WIDE = "mwMW%@", POINTS = 73 / 25.4 * 72 / 400;
  function fitted(text) {
    function wide(word) {
      return Array.from(word).reduce(function (s, c) { return s + (NARROW.indexOf(c) >= 0 ? 0.34 : WIDE.indexOf(c) >= 0 ? 0.92 : c !== c.toLowerCase() ? 0.72 : 0.6); }, 0);
    }
    function lines(size, width) {
      var count = 0;
      text.split("\n").forEach(function (line) {
        var room = width;
        count += 1;
        line.split(" ").forEach(function (word) {
          var w = wide(word) * size;
          if (w > room && room < width) { room = width; count += 1; }
          while (w > width) { w -= width; count += 1; }                /* a word longer than a line breaks */
          room -= w + wide(" ") * size;
        });
      });
      return count;
    }
    var tries = [[10.5, 104], [10, 104], [9.5, 104], [9, 104], [8.5, 104], [8, 104], [8, 112], [8, 120], [8, 126], [8, 132], [7.5, 132], [7, 132]], i, n, half, radius, width;
    for (i = 0; i < tries.length; i++) {
      for (n = 1; n < 40; n++) {
        half = (11 + n * tries[i][0] * 1.25) / 2; radius = tries[i][1] * POINTS;
        width = 2 * Math.sqrt(Math.max(0, radius * radius - half * half));
        if (width < 70) { break; }
        if (lines(tries[i][0], width) <= n) { return { size: tries[i][0], width: width, reach: tries[i][1] }; }
      }
    }
    return { size: 7, width: 100, reach: 132 };
  }
  function fitStyle(size) { return "font-size:" + size.size + "pt;max-width:" + size.width.toFixed(1) + "pt"; }

'''),
        ('''  /* {page, parts, removed, texts, waiting, lost, sources, fine} (whole of final_sheet.py): the tree of the page,
''',
         '''  /* {page, parts, removed, texts, waiting, lost, sources, circle, big, fine, ring} (whole of final_sheet.py): the tree of the page,
'''),
        ('''   * holds by now: the abbreviations that occur in them. `model` is
''',
         '''   * holds by now: the abbreviations that occur in them. circle and big: what stands around the
   * final diagnosis, and whether the large circle is printed; ring(text) gives the drawing around
   * a final diagnosis that reads `text`. `model` is
'''),
        ('''   * tablets, removed, edits, looks}. */
''',
         '''   * tablets, removed, edits, looks, circle, big}. */
'''),
        ('''      return made.length ? made : [["span", { "class": "fr-small" }, [word("not_given")]]];
    }
''',
         r'''      return made.length ? made : [["span", { "class": "fr-small" }, [word("not_given")]]];
    }
    /* The name of an event under the circle; a piece whose words the name holds already is left out. */
    function arcName(pieces, get) {
      var out = [];
      pieces.forEach(function (piece) {
        var one = cellNodes([piece], get, {}, isWord), rest = plain(one).split(/[\s,;:\/–()-]+/).filter(Boolean), there = plain(out);
        if (one.length && !(out.length && rest.every(function (w) { return there.indexOf(w) >= 0; }))) { out = out.concat(out.length ? [", "] : [], one); }
      });
      return out;
    }
'''),
        ('''    var made = final.copies || { words: {}, circles: {}, blank: null };
''',
         '''    var made = final.copies || { words: {}, circles: {}, blank: null, places: null };
'''),
        ('''    var ring = (chosenRow ? made.circles[chosen.key] : null) || made.blank, caption = [];
''',
         '''    var places = made.places || null, met = [];      /* met: the events with a place, in the order of all that are included */
    var layout = places ? places.layouts[chosenRow && places.with_y.indexOf(chosen.key) >= 0 ? "with" : "without"] : {};
    parts.forEach(function (part) {
      if (part.kind !== "summary" || !places) { return; }
      rowsOf(part, true).forEach(function (x) {
        var ofArc = (final.arcs || {})[x.table], name = x.table + "|" + x.row.key;
        if (!ofArc || met.some(function (m) { return m.name === name; })) { return; }
        var ends = ofArc.ends.map(function (e) { return angleOf(places, layout, x.get(e[0]), E.toNumber(x.get(e[1]))); });
        if (ends.indexOf(null) < 0) { met.push({ name: name, n: met.length, ends: ends, said: arcName(ofArc.name, x.get), out: rowGoes(x.table, x.row, x.get) }); }
      });
    });
    var mode = said.circle || (met.some(function (m) { return !m.out; }) ? "rearrangements" : "copies"), events = [], underCircle = [];
    (mode === "rearrangements" ? met : []).forEach(function (m) {
      if (m.out || goes("arc:" + m.name, plain(m.said))) { return; }
      var colours = final.arc_colours, known = m.n < 2 * colours.length, colour = known ? colours[m.n % colours.length] : "#5B6773", hollow = known ? m.n >= colours.length : true;
      events.push({ key: m.name.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;"), a: m.ends[0], b: m.ends[1], colour: colour, hollow: hollow });
      underCircle.push(["p", { "class": "fr-arc", "data-cut": "arc:" + m.name }, [
        ["span", { "class": "fr-dot", style: "border-color:" + colour + (hollow ? "" : ";background:" + colour) }, []], text("arc:" + m.name, "span", {}, m.said)]]);
    });
    var bare = mode === "none" ? null : (chosenRow ? made.circles[chosen.key] : null) || made.blank, size = fitted(signed.diagnosis), caption = [];
    function ringOf(reach) { return bare ? bare.replace("</svg>", arcs(events, reach) + "</svg>") : null; }
    var ring = ringOf(size.reach);
'''),
        ('''          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open" }, signed.diagnosis ? typed("diagnosis", signed.diagnosis) : [word("final_diagnosis_open")]]]]])]].concat(
      goes("caption:circle", plain(caption)) ? [] : [["p", { "class": "fr-caption", "data-cut": "caption:circle" }, [text("caption:circle", "span", {}, caption)]]])];
''',
         '''          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open", style: ring && signed.diagnosis ? fitStyle(size) : "" }, signed.diagnosis ? typed("diagnosis", signed.diagnosis) : [word("final_diagnosis_open")]]]]])]].concat(underCircle,
      mode === "none" || goes("caption:circle", plain(caption)) ? [] : [["p", { "class": "fr-caption", "data-cut": "caption:circle" }, [text("caption:circle", "span", {}, caption)]]])];
'''),
        ('''    blocks.push(["summary", ["div", { "class": "fr-two", "data-block": "summary" }, [left].concat(lines.length && !goes("summary:lines", word("final_summary")) ? beside_ : [])]]);
''',
         '''    blocks.push(["summary", ["div", { "class": ring ? "fr-two" : "fr-two fr-no-circle", "data-block": "summary" }, [left].concat(lines.length && !goes("summary:lines", word("final_summary")) ? beside_ : [])]]);
'''),
        ('''    /* ---- the drawings, what the reader made of the case, the foot */
''',
         '''    /* ---- the drawings, what the reader made of the case, the foot */
    var big = typeof said.big === "boolean" ? said.big : !events.length;
'''),
        ('''      if (d.id === "genome" && !movedOut) { return; }
''',
         '''      if ((d.id === "genome" && !movedOut) || (d.id === "circle" && !big)) { return; }
'''),
        ('''    return { page: ["article", { "class": "fr" }, page], sources: notPrinted(toldTablets, parts, manifest.tablets, word), fine: fine, parts: named, removed: removed, texts: texts, waiting: waiting,
''',
         '''    return { page: ["article", { "class": "fr" }, page], sources: notPrinted(toldTablets, parts, manifest.tablets, word), circle: mode, big: big, fine: fine,
             ring: function (diagnosis) { return ringOf(fitted(diagnosis).reach); }, parts: named, removed: removed, texts: texts, waiting: waiting,
'''),
        ('''  return { sheet: sheet, whole: whole, plain: plain, runNodes: runNodes, saidIn: saidIn, arranged: arranged, keeps: keeps, build: build, cellNodes: cellNodes };
''',
         '''  return { sheet: sheet, whole: whole, plain: plain, runNodes: runNodes, saidIn: saidIn, arranged: arranged, keeps: keeps, fitted: fitted, fitStyle: fitStyle, build: build, cellNodes: cellNodes };
'''),
    ],
    "bin/report_builder/build_report.py": [
        ('''    file, rules = drawings.REFERENCES["hg38"]["bands"], drawings.read_rules(cfg.assets)
''',
         '''    rules, files = drawings.read_rules(cfg.assets), rule_files or {}
    on = {name: drawings.read_bands(files[of["bands"]]) if of["bands"] in files else None for name, of in drawings.REFERENCES.items()}
'''),
        ('''                                  drawings.read_bands(rule_files[file]) if file in (rule_files or {}) else None, rules)
''',
         '''                                  on["hg38"], rules, on["t2t"])
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''  assets/report_abbreviations.tsv    the abbreviations the small print explains
''',
         '''  assets/report_abbreviations.tsv    the abbreviations the small print explains
  assets/report_final_arcs.tsv       the rearrangements drawn in the circle of page 1
'''),
        ('''ABBREVIATIONS_FILE = "report_abbreviations.tsv"
''',
         '''ABBREVIATIONS_FILE = "report_abbreviations.tsv"
ARCS_FILE = "report_final_arcs.tsv"
'''),
        ('''ABBREVIATION_COLUMNS = ["abbreviation", "order", "words", "meaning", "about"]
''',
         '''ABBREVIATION_COLUMNS = ["abbreviation", "order", "words", "meaning", "about"]
ARC_COLUMNS = ["table", "chrom_a", "place_a", "chrom_b", "place_b", "name", "about"]
CIRCLES = ("copies", "rearrangements", "none")      # what stands around the final diagnosis
'''),
        ('''    return [one for _n, one in sorted(out, key=lambda o: o[0])]


''',
         '''    return [one for _n, one in sorted(out, key=lambda o: o[0])]


def pieces_of(said) -> list:
    """The pieces of a cell, joined by |, each with its look."""
    return [{"look": LOOKS.get(piece[:1], "text"), "text": piece[1:] if piece[:1] in LOOKS else piece} for piece in said.split("|")]


def read_arcs(path, known) -> dict:
    """The tables whose included rows are drawn as arcs: {table: {ends: [[chromosome, place], ...]
    as columns, name: pieces}}; none where the folder of assets has no such table."""
    out = {}
    for row in report_config.read_asset(path, ARC_COLUMNS) if path.is_file() else []:
        if row["table"] not in known or row["table"] in out:
            raise SheetError(f"{ARCS_FILE}, {row['table']}: a table of report_tables.tsv, once")
        out[row["table"]] = {"ends": [[row["chrom_a"], row["place_a"]], [row["chrom_b"], row["place_b"]]], "name": pieces_of(row["name"])}
    return out


'''),
        ('''    columns, words, abbreviations}; None where the folder of assets has none. `columns` gives
''',
         '''    columns, words, abbreviations, arcs}; None where the folder of assets has none. `columns` gives
'''),
        ('''        pieces = []
        for piece in row["said"].split("|"):
            look = LOOKS.get(piece[:1])
            pieces.append({"look": look or "text", "text": piece[1:] if look else piece})
            needed.setdefault(row["table"], []).extend(n for n in names_in(piece) if n != TIER)
''',
         '''        pieces = pieces_of(row["said"])
        needed.setdefault(row["table"], []).extend(n for piece in pieces for n in names_in(piece["text"]) if n != TIER)
'''),
        ('''                del cell["order"]
''',
         '''                del cell["order"]
    arcs_of = read_arcs(assets / ARCS_FILE, known)
    for table, of in arcs_of.items():
        needed.setdefault(table, []).extend([c for end in of["ends"] for c in end] + [n for piece in of["name"] for n in names_in(piece["text"])])
'''),
        ('''            "cells": cells, "columns": needed, "words": words, "abbreviations": read_abbreviations(assets / ABBREVIATIONS_FILE)}
''',
         '''            "cells": cells, "columns": needed, "words": words, "abbreviations": read_abbreviations(assets / ABBREVIATIONS_FILE), "arcs": arcs_of}
'''),
        ('''            "parent": ", ".join(parent), "count": count, "summary": ", ".join(said)}


''',
         '''            "parent": ", ".join(parent), "count": count, "summary": ", ".join(said)}


# The circle of page 1, in units of its drawing (400 across): the ring of the chromosomes, the
# ring of the copies inside it, and the edge the arcs of the rearrangements start from.
CHROMOSOMES, COPIES, NAMES, EDGE = (170, 160), (155, 147, 145), 184, 143


def ring_part(a, b, outer, inner, colour) -> str:
    """A piece of a ring, from one angle to another (clockwise from the top)."""
    def at(angle, radius):
        return f"{200 + radius * math.sin(angle):.1f} {200 - radius * math.cos(angle):.1f}"
    large = 1 if b - a > math.pi else 0
    return (f'<path fill="{colour}" d="M{at(a, outer)}A{outer} {outer} 0 {large} 1 {at(b, outer)}'
            f'L{at(b, inner)}A{inner} {inner} 0 {large} 0 {at(a, inner)}Z"/>')


def layout_of(chroms) -> dict:
    """Where each chromosome lies on the circle: {name: [first angle, width]}."""
    gap, out, start = 0.022, {}, 0.011
    turn, total = 2 * math.pi - len(chroms) * gap, sum(c["length"] for c in chroms)
    for c in chroms:
        out[c["name"]] = [start, c["length"] / total * turn]
        start += out[c["name"]][1] + gap
    return out


'''),
        ('''    """The circle of the chromosomes: a change with more copies than expected
    lies outside it, one with fewer inside, one with every copy of one parent on
    it."""
    ring, middle, gap = 118, 150, 0.03
    turn = 2 * math.pi - len(chroms) * gap
    total = sum(c["length"] for c in chroms)

    def at(angle, radius):
        return f"{middle + radius * math.sin(angle):.1f} {middle - radius * math.cos(angle):.1f}"

    def arc(a, b, radius, colour, width):
        return (f'<path d="M{at(a, radius)}A{radius} {radius} 0 {1 if b - a > math.pi else 0} 1 {at(b, radius)}" '
                f'fill="none" stroke="{colour}" stroke-width="{width}"/>')

    out, start = [], gap / 2
''',
         '''    """The circle of the chromosomes; a change has the colour of its copies on the inner ring."""
    out, at = [], layout_of(chroms)
'''),
        ('''        width = c["length"] / total * turn
        out.append(arc(start, start + width, ring, "#C3CBD3", 5))
''',
         '''        start, width = at[c["name"]]
        out.append(ring_part(start, start + width, *CHROMOSOMES, "#AEB7C0") + ring_part(start, start + width, *COPIES[:2], "#EDF0F2"))
'''),
        ('''            copies = "one parent" if x["kind"] == "one parent" else str(min(6, x["copies"]))
            radius = ring + (9 if x["kind"] == "gain" else -9 if x["kind"] == "loss" else 0)
            out.append(arc(a, b, radius, rules["copies"][copies], 8))
        x, y = at(start + width / 2, ring + 26).split()
        out.append(f'<text x="{x}" y="{float(y) + 4:.1f}" text-anchor="middle" font-size="11" '
                   f'font-weight="{700 if own else 400}" fill="{"#17212B" if own else "#5B6773"}">{short(c["name"])}</text>')
        start += width + gap
    return ('<svg viewBox="-6 -6 312 312" role="img" aria-label="The chromosomes in a circle: gains outside, losses inside">'
''',
         '''            out.append(ring_part(a, b, COPIES[0], COPIES[2], rules["copies"]["one parent" if x["kind"] == "one parent" else str(min(6, x["copies"]))]))
        x, y = 200 + NAMES * math.sin(start + width / 2), 200 - NAMES * math.cos(start + width / 2)
        out.append(f'<text x="{x:.1f}" y="{y + 4.8:.1f}" text-anchor="middle" font-size="13.5" '
                   f'font-weight="{700 if own else 400}" fill="{"#17212B" if own else "#46535F"}">{short(c["name"])}</text>')
    return ('<svg viewBox="0 0 400 400" role="img" aria-label="The chromosomes in a circle, with the changes of copy number">'
'''),
        ('''def copies(asset, records, chroms, rules) -> dict:
''',
         '''def copies(asset, records, chroms, rules, others=None) -> dict:
'''),
        ('''    blank: the circle without a change}. A Y chromosome is drawn where the sex
    chromosomes of the record name it."""
    out = {"words": {}, "circles": {}, "blank": None}
''',
         '''    blank: the circle without a change, places: what an end of a rearrangement is placed by}. A Y chromosome is drawn where the sex
    chromosomes of the record name it. `others`: the chromosomes of the other reference, on
    which the rearrangements lie. places holds chroms, {chromosome: [[length, centromere] on the reference of the
    circle, then on the other]}, layouts with and without Y, and with_y, the hypotheses drawn with it. arc_colours: the colours of the rearrangements
    (report_drawing_rules.tsv, colour.arc_N), in their order."""
    out = {"words": {}, "circles": {}, "blank": None, "places": None, "arc_colours": []}
'''),
        ('''        out["blank"] = circle([c for c in chroms if short(c["name"]) != "Y"], [], rules)
''',
         '''        no_y = [c for c in chroms if short(c["name"]) != "Y"]
        out["blank"] = circle(no_y, [], rules)
        out["arc_colours"] = [colour for name, colour in sorted((rules.get("colour") or {}).items()) if name.startswith("arc_")]
        there = {c["name"]: c for c in others or []}
        out["places"] = {"chroms": {c["name"]: [[of["length"], list(of["centromere"])] for of in (c, there[c["name"]])] for c in chroms if c["name"] in there},
                         "layouts": {"without": layout_of(no_y), "with": layout_of(chroms)}, "with_y": []}
'''),
        ('''            out["circles"][key] = circle([c for c in chroms if has_y or short(c["name"]) != "Y"], [
''',
         '''            out["places"]["with_y"] += [key] if has_y else []
            out["circles"][key] = circle(chroms if has_y else no_y, [
'''),
        ('''                for a in record.get("abnormalities") or [] if a["kind"] in ("loss", "gain", "one parent")], rules)
    return out
''',
         r'''                for a in record.get("abnormalities") or [] if a["kind"] in ("loss", "gain", "one parent")], rules)
    return out


def angle_of(places, layout, chrom, position):
    """The angle of an end of a rearrangement on the circle, or None: it lies on the other
    reference, and is placed by its share of the arm (angleOf of report_sheet.js)."""
    if position is None or chrom not in layout or chrom not in places["chroms"]:
        return None
    (length, (c0, c1)), (own, (o0, o1)) = places["chroms"][chrom]
    if position <= o0:
        there = position / max(1, o0) * c0
    elif position >= o1:
        there = c1 + (position - o1) / max(1, own - o1) * (length - c1)
    else:
        there = c0 + (position - o0) / max(1, o1 - o0) * (c1 - c0)
    start, width = layout[chrom]
    return start + min(1, there / length) * width


def arcs(events, reach) -> str:
    """The arcs of the rearrangements, in the band between the inner ring and the text in the
    middle, which ends at `reach`: the longest deepest, each at a depth of its own, none flatter
    than what can be seen. events: [{key, a, b, colour, hollow}] (arcs of report_sheet.js)."""
    made, deepest = [], max(8, EDGE - reach - 5)
    step, depth = min(5, (deepest - 8) / max(1, len(events) - 1)), None

    def way(e):
        d = e["b"] - e["a"]
        return d - 2 * math.pi if d > math.pi else d + 2 * math.pi if d < -math.pi else d
    for e in sorted(events, key=lambda e: -abs(way(e))):
        d, a = way(e), e["a"]
        depth = min(deepest, 16 + abs(d) * 9) if depth is None else max(8, min(depth - step, 16 + abs(d) * 9))
        if abs(d) < 0.06:                       # two ends in one place: wide enough to be seen
            a, d = a + d / 2 - 0.03, 0.06
        path = "L".join(f"{200 + r * math.sin(a + d * n / 40):.1f} {200 - r * math.cos(a + d * n / 40):.1f}"
                        for n in range(41) for r in [EDGE - depth * max(0.0, math.sin(math.pi * n / 40)) ** 0.55])
        made.append(f'<g data-arc="{e["key"]}"><path d="M{path}" fill="none" stroke="{e["colour"]}" stroke-width="2.6"{" stroke-dasharray=" + chr(34) + "7 3" + chr(34) if e["hollow"] else ""}/>'
                    + "".join(f'<circle cx="{200 + EDGE * math.sin(q):.1f}" cy="{200 - EDGE * math.cos(q):.1f}" r="3.6" fill="{"#FFFFFF" if e["hollow"] else e["colour"]}" stroke="{e["colour"]}" stroke-width="1.4"/>'
                              for q in (a, a + d)) + "</g>")
    return "".join(made)


# The size of a letter as a share of the type size, bold: narrow, wide, capital, any other.
NARROW, WIDE = set("iIjlrtf.,;:'|!()[]/- "), set("mwMW%@")
MILLIMETRES, POINTS = 73, 73 / 25.4 * 72 / 400           # the circle on paper, and points to a unit of it


def fitted(text) -> dict:
    """How the final diagnosis fits into the circle: {size: points, width: points, reach: units}.
    A long one gets smaller type down to 8 points, then more lines, and the arcs keep to what is
    left of the band; one that fills the circle comes down to 7. (fitted of report_sheet.js.)"""
    def wide(word):
        return sum(0.34 if c in NARROW else 0.92 if c in WIDE else 0.72 if c.isupper() else 0.6 for c in word)

    def lines(size, width):
        count = 0
        for line in text.split("\n"):
            room, count = width, count + 1
            for word in line.split(" "):
                w = wide(word) * size
                if w > room and room < width:
                    room, count = width, count + 1
                while w > width:                # a word longer than a line breaks
                    w, count = w - width, count + 1
                room -= w + wide(" ") * size
        return count
    for size, reach in [(s, 104) for s in (10.5, 10, 9.5, 9, 8.5, 8)] + [(8, r) for r in (112, 120, 126, 132)] + [(7.5, 132), (7, 132)]:
        for n in range(1, 40):
            half, radius = (11 + n * size * 1.25) / 2, reach * POINTS
            width = 2 * math.sqrt(max(0, radius * radius - half * half))
            if width < 70:
                break
            if lines(size, width) <= n:
                return {"size": size, "width": width, "reach": reach}
    return {"size": 7, "width": 100, "reach": 132}
'''),
        ('''    return [[text, "".join(x for x in LOOKS_OF_TEXT if x in looks)] for text, looks in runs]


''',
         '''    return [[text, "".join(x for x in LOOKS_OF_TEXT if x in looks)] for text, looks in runs]


def circle_of(selection) -> dict:
    """What the reader chose of the circles: {circle: what stands around the final diagnosis, or
    None for the starting choice; big: whether the large circle is printed, or None}."""
    held, big = selection.get("circle"), selection.get("big_circle")
    return {"circle": held if held in CIRCLES else None, "big": big if isinstance(big, bool) else None}


'''),
        ('''    waiting: [name], lost: [name], sources: text}: the page, what of it can
''',
         '''    waiting: [name], lost: [name], sources: text, circle: name, big: yes or no}: the page, what of it can
'''),
        ('''    that were consulted and are not printed; the tab Files says them."""
''',
         '''    that were consulted and are not printed; the tab Files says them.

    `circle`: what stands around the final diagnosis (said.circle, else the rearrangements where
    one is included, else the copy number). `big`: whether the large circle is printed (said.big,
    else where page 1 does not hold the rearrangements)."""
'''),
        ('''        return cell_nodes(cells[table][which][n]["pieces"], get, styles, words, manifest.get("tablets"), labels, keep) or [["span", {"class": "fr-small"}, [word("not_given")]]]

''',
         r'''        return cell_nodes(cells[table][which][n]["pieces"], get, styles, words, manifest.get("tablets"), labels, keep) or [["span", {"class": "fr-small"}, [word("not_given")]]]

    def arc_name(pieces, get):
        """The name of an event under the circle; a piece whose words the name holds already is left out."""
        out = []
        for piece in pieces:
            one = cell_nodes([piece], get, {}, words)
            rest = [w for w in re.split(r"[\s,;:/–()-]+", plain(one)) if w]
            if one and not (out and all(w in plain(out) for w in rest)):
                out += [", "] + one if out else one
        return out

'''),
        ('''    ring = (made["circles"].get(chosen["key"]) if chosen_row else None) or made["blank"]
''',
         '''    places, met = made.get("places"), {}      # met: {(table, key): (place in the list of all included, angles, name, left out)}
    layout = places["layouts"]["with" if chosen_row and chosen["key"] in places["with_y"] else "without"] if places else {}
    for part in parts:
        for table, row, get in rows_of(part, True) if part["kind"] == "summary" and places else []:
            of_arc = (final.get("arcs") or {}).get(table)
            if of_arc and (table, row["key"]) not in met:
                ends = [angle_of(places, layout, get(chrom), table_view.to_number(get(place))) for chrom, place in of_arc["ends"]]
                if None not in ends:
                    met[(table, row["key"])] = len(met), ends, arc_name(of_arc["name"], get), row_goes(table, row, get)
    mode = said.get("circle") or ("rearrangements" if any(not out for _n, _ends, _name, out in met.values()) else "copies")
    events, under_circle = [], []
    for (table, key), (n, ends, name, out) in met.items() if mode == "rearrangements" else ():
        if out or goes(f"arc:{table}|{key}", plain(name)):
            continue
        colours = final["arc_colours"]
        colour, hollow = (colours[n % len(colours)], n >= len(colours)) if n < 2 * len(colours) else ("#5B6773", True)
        events.append({"key": f"{table}|{key}".replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;"), "a": ends[0], "b": ends[1], "colour": colour, "hollow": hollow})
        under_circle.append(["p", {"class": "fr-arc", "data-cut": f"arc:{table}|{key}"}, [
            ["span", {"class": "fr-dot", "style": f"border-color:{colour}" + ("" if hollow else f";background:{colour}")}, []], text(f"arc:{table}|{key}", "span", {}, name)]])
    size = fitted(signed["diagnosis"])
    ring = (made["circles"].get(chosen["key"]) if chosen_row else None) or made["blank"] if mode != "none" else None
    ring = ring.replace("</svg>", arcs(events, size["reach"]) + "</svg>") if ring else None
'''),
        ('''                ["div", {"id": "final-diagnosis", "class": "fr-said" if signed["diagnosis"] else "fr-said fr-open"},
''',
         '''                ["div", {"id": "final-diagnosis", "class": "fr-said" if signed["diagnosis"] else "fr-said fr-open",
                         "style": f"font-size:{size['size']:g}pt;max-width:{size['width']:.1f}pt" if ring and signed["diagnosis"] else ""},
'''),
        ('''        ] + ([] if goes("caption:circle", plain(caption)) else [["p", {"class": "fr-caption", "data-cut": "caption:circle"}, [text("caption:circle", "span", {}, caption)]]])]
''',
         '''        ] + under_circle + ([] if mode == "none" or goes("caption:circle", plain(caption)) else [["p", {"class": "fr-caption", "data-cut": "caption:circle"}, [text("caption:circle", "span", {}, caption)]]])]
'''),
        ('''    blocks.append(("summary", ["div", {"class": "fr-two", "data-block": "summary"}, [left] + (right if lines and not goes("summary:lines", word("final_summary")) else [])]))
''',
         '''    blocks.append(("summary", ["div", {"class": "fr-two" if ring else "fr-two fr-no-circle", "data-block": "summary"}, [left] + (right if lines and not goes("summary:lines", word("final_summary")) else [])]))
'''),
        ('''    # ---- the drawings, what the reader made of the case, the foot
''',
         '''    # ---- the drawings, what the reader made of the case, the foot
    big = said["big"] if said.get("big") is not None else not events
'''),
        ('''        if d["id"] == "genome" and not moved_out:
''',
         '''        if d["id"] == "genome" and not moved_out or d["id"] == "circle" and not big:
'''),
        ('''    return {"page": ["article", {"class": "fr"}, page], "sources": not_printed(told_tablets, parts, manifest.get("tablets"), word), "parts": named, "removed": removed, "texts": texts, "waiting": waiting,
''',
         '''    return {"page": ["article", {"class": "fr"}, page], "sources": not_printed(told_tablets, parts, manifest.get("tablets"), word), "circle": mode, "big": big, "parts": named, "removed": removed, "texts": texts, "waiting": waiting,
'''),
    ],
    "bin/report_builder/overview.py": [
        ('''                   cells=sheet["cells"], copies=copies, abbreviations=sheet["abbreviations"])
''',
         '''                   cells=sheet["cells"], copies=copies, abbreviations=sheet["abbreviations"], arcs=sheet["arcs"], arc_colours=(copies or {}).get("arc_colours") or ["#5B6773"])
'''),
    ],
    "bin/report_builder/report_config.py": [
        ('''                              karyotype_words=assets / final_sheet.WORDS_FILE, abbreviations=assets / final_sheet.ABBREVIATIONS_FILE)
''',
         '''                              karyotype_words=assets / final_sheet.WORDS_FILE, abbreviations=assets / final_sheet.ABBREVIATIONS_FILE,
                              final_arcs=assets / final_sheet.ARCS_FILE)
'''),
    ],
    "workflows/al_awgs.nf": [
        ('''                               'final_sections', 'final_cells', 'karyotype_words', 'abbreviations',
''',
         '''                               'final_sections', 'final_cells', 'karyotype_words', 'abbreviations', 'final_arcs',
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the circle on page 1", ".the circle on page 1.bak", EDITS))
