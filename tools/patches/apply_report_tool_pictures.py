#!/usr/bin/env python3
"""
Report: the pictures of the methylation tool, drawn by the report (tool_pictures.py,
report_tool_pictures.js), wired into the builder, the check and the page. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/build_report.py": [
        ('''import table_view  # noqa: E402
''',
         '''import table_view  # noqa: E402
import tool_pictures  # noqa: E402
'''),
        ('''           "js/report_bar.js", "js/report_panels.js", "js/report_page.js")
''',
         '''           "js/report_tool_pictures.js", "js/report_bar.js", "js/report_panels.js", "js/report_page.js")
'''),
        ('''    except drawings.DrawingError as exc:
        raise BuildError(str(exc)) from exc
''',
         '''    except drawings.DrawingError as exc:
        raise BuildError(str(exc)) from exc
    pictured = None
'''),
        ('''        cfg.files["drawing_rules"] = args.assets / drawings.RULES_FILE
''',
         '''        cfg.files["drawing_rules"] = args.assets / drawings.RULES_FILE
        try:
            pictured, picture_files = tool_pictures.make(cfg, inputs, held, drawn["rules"])
        except (tool_pictures.PictureError, KeyError, ValueError) as exc:
            raise BuildError(f"the pictures of the methylation tool: {exc!r}") from exc
        drawing_files = {**drawing_files, **picture_files}
'''),
        ('''        "drawings": drawn, "case_cards": cards, "classifier_gaps": gaps,
''',
         '''        "drawings": drawn, "tool_pictures": pictured, "case_cards": cards, "classifier_gaps": gaps,
'''),
    ],
    "bin/report_builder/check_report.py": [
        ('''import table_view  # noqa: E402
''',
         '''import table_view  # noqa: E402
import tool_pictures  # noqa: E402
'''),
        ('''        entry, files = drawings.make(cfg, inputs, held, rule_files or {}, manifest.get("case"))
''',
         '''        entry, files = drawings.make(cfg, inputs, held, rule_files or {}, manifest.get("case"))
        pictured, more = tool_pictures.make(cfg, inputs, held, entry["rules"]) if entry else (None, {})
'''),
        ('''        problems.add("drawings", "the entry of the report is not the one its sources give")
''',
         '''        problems.add("drawings", "the entry of the report is not the one its sources give")
    if json.loads(json.dumps(pictured)) != manifest.get("tool_pictures"):
        problems.add("tool pictures", "the entry of the report is not the one its sources give")
    for name, (called, payload) in more.items():
        data = tool_pictures.read_figures(inputs.get(tool_pictures.SOURCE, []))
        for wrong in tool_pictures.check(payload, data)[:4]:
            problems.add("tool pictures", f"not as the file of the tool has it: {wrong}")
    files = {**files, **more}
'''),
    ],
    "bin/report_builder/drawings.py": [
        ('''               "drivers_shown", "genes_of_change")
NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within")
''',
         '''               "drivers_shown", "genes_of_change", "tool_genes", "tool_colour_steps")
NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within", "tool_z_span", "tool_group_spread")
'''),
    ],
    "bin/report_builder/final_report.py": [
        ('''    r"stroke-[a-z]+|opacity|transform|font-[a-z]+|text-anchor|dominant-baseline|paint-order|preserveAspectRatio|data-[a-z0-9-]+)$")
''',
         '''    r"stroke-[a-z]+|shape-rendering|opacity|transform|font-[a-z]+|text-anchor|dominant-baseline|paint-order|preserveAspectRatio|data-[a-z0-9-]+)$")
'''),
    ],
    "bin/report_builder/tab_parts.py": [
        ('''PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs", "filters", "record")
''',
         '''PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs", "filters", "record", "tool_pictures")
'''),
    ],
    "bin/report_builder/templates/index.html.j2": [
        ('''<script src="assets/js/report_drawings.js"></script>
''',
         '''<script src="assets/js/report_drawings.js"></script>
<script src="assets/js/report_tool_pictures.js"></script>
'''),
    ],
    "bin/report_builder/assets/js/report_drawings.js": [
        ('''              median: median, bases: bases, thousands: thousands, escape: esc, filled: filled, endText: endText, placeText: placeText };
''',
         '''              median: median, bases: bases, thousands: thousands, escape: esc, filled: filled, endText: endText, placeText: placeText,
              tools: { tag: tag, title: title, text: text, rect: rect, line: line, path: path, whole: whole, n1: n1, n2: n2 } };
'''),
    ],
    "bin/report_builder/assets/js/report_panels.js": [
        ('''        return chart ? { kind: kind, name: rest, tab: chart.tab, title: chart.title, findings: [] } : null;
      }
''',
         '''        return chart ? { kind: kind, name: rest, tab: chart.tab, title: chart.title, findings: [] } : null;
      }
      if (kind === "tool") {
        var held = toolOf(bar < 0 ? rest : rest.slice(0, bar)), part = bar < 0 ? null : (held && held.parts || []).filter(function (p) { return p[0] === rest.slice(bar + 1); })[0];
        return held && !held.why && (held.parts ? part : bar < 0) ? { kind: kind, name: held.id, part: part ? part[0] : null, tab: "methylation", title: held.title + (part ? ": " + part[1] : ""), findings: [], note: rules.label.tool_research } : null;
      }
'''),
        ('''      if (a.kind === "gene") { geneData(a.name, done); return; }
''',
         '''      if (a.kind === "gene") { geneData(a.name, done); return; }
      if (a.kind === "tool") { toolData(a.name, done); return; }
'''),
        ('''      if (a.kind === "gene") { return geneDrawings(a.name, a.gene, width, null).map(function (d) { return d.svg; }).join(""); }
''',
         '''      if (a.kind === "gene") { return geneDrawings(a.name, a.gene, width, null).map(function (d) { return d.svg; }).join(""); }
      if (a.kind === "tool") { return toolDrawing(a.name, a.part, a.title, width).svg; }
'''),
        ('''          });
        });
      });
    }

''',
         '''          });
        });
      });
    }

    /* ------------------------------------------ the pictures of the methylation tool */

    /* Which there are, and why one is not shown, is said by tool_pictures.py; the values
     * are those of the tool, or of its tables in this report. */
    var TOOL = root.ReportToolPictures, EXPRESSION = "methylation_expression", POPULATIONS = "methylation_populations", toolPart = {};
    var OF_TABLE = { expression: [EXPRESSION, ["gene_id", "zscore_vs_ref", "log2fc_vs_ref", "rnaseq_class"]], populations: [POPULATIONS, ["cell_type", "lineage", "share", "lower_95", "upper_95"]] };
    function toolOf(name) { return ((manifest.tool_pictures || {}).pictures || []).filter(function (p) { return p.id === name; })[0] || null; }
    function toolData(name, done) {
      var of = OF_TABLE[toolOf(name).kind];
      if (of) { columnsOf(of[0], of[1], done); } else { load([["tool", manifest.tool_pictures.file]], done); }
    }
    function toolRows(kind) {
      var id = OF_TABLE[kind][0], cells = OF_TABLE[kind][1].map(function (n) { return column(id, n); }), out = [], r;
      for (r = 0; r < P.tables[id].rows; r += 1) { out.push(cells.map(function (c) { return c.cell(r); })); }
      return out;
    }
    function toolDrawing(name, part, title, width) {
      var kind = toolOf(name).kind, v = { rules: rules, width: width, title: title }, held = P.drawn.tool || {};
      function one(list, by) { return list.filter(function (x) { return x[by] === part; })[0]; }
      if (kind === "expression") { v.rows = toolRows(kind).map(function (c) { return { name: c[0], z: num(c[1]), change: num(c[2]), about: c[3].replace(/_/g, " ") }; }); return TOOL.expression(v); }
      if (kind === "populations") { v.rows = toolRows(kind).map(function (c) { return { name: c[0].replace(/_/g, " "), group: c[1].replace(/_/g, " "), share: num(c[2]), low: num(c[3]), high: num(c[4]) }; }); return TOOL.populations(v); }
      if (kind === "signatures") { v.signature = one(held.signatures, "key"); return TOOL.signature(v); }
      if (kind === "flow") { v.tube = one(held.flow.tubes, "id"); return TOOL.flow(v); }
      if (kind === "map") { v.plane = one(held.map, "id"); return TOOL.map(v); }
      v.rows = held.phenotype.rows;
      return TOOL.phenotype(v);
    }
    function drawTools() {
      panel("tool_pictures").forEach(function (node) {
        if (!visible(node)) { return; }
        var all_ = (manifest.tool_pictures || {}).pictures || [], w = rules ? rules.label : {};
        clear(node);
        node.classList.add("cr-tools");
        if (!all_.length) { nothing(node, words.drawing_no_data); return; }
        all_.forEach(function (p) {
          var box = el("section", { class: "cr-tool", "data-picture": p.id }), at = toolPart[p.id] || p.start || ((p.parts || [])[0] || [null])[0], id = "tool:" + p.id + (p.parts ? "|" + at : "");
          node.appendChild(box);
          if (p.why) {
            box.appendChild(el("div", { class: "cr-line" }, [el("h3", { text: p.title })]));
            box.appendChild(el("p", { class: "cr-empty", "data-status": "not drawn", text: p.why }));
          } else {
            box.appendChild(el("div", { class: "cr-line" }, [el("h3", { text: p.title }), el("span", { class: "cr-research", text: w.tool_research }), el("span", { class: "cr-right" }, [drawingSwitch(id)])]));
            box.appendChild(el("p", { class: "cr-about", text: p.about }));
            if (p.parts && p.parts.length > 1) {
              box.appendChild(el("div", { class: "cr-chips", role: "group", "aria-label": p.title }, p.parts.map(function (one) {
                return el("button", { type: "button", class: "cr-tool-part", "data-act": "tool-part", "data-part-of": one[0], "aria-pressed": one[0] === at ? "true" : "false", text: one[1], onclick: function () { toolPart[p.id] = one[0]; drawTools(); } });
              })));
            } else if (p.parts) { box.appendChild(el("p", { class: "cr-tool-one", text: p.parts[0][1] })); }
            var place = el("div", { class: "dr-box" });
            box.appendChild(place);
            toolData(p.id, function (problem) {
              if (problem) { nothing(place, problem); return; }
              place.innerHTML = toolDrawing(p.id, p.parts ? at : null, about(id).title, Math.min(1100, width(node))).svg;
            });
          }
          if ((p.left || []).length) {
            box.appendChild(el("details", { class: "cr-tool-left" }, [el("summary", { text: fill(w.tool_left_out, { n: p.left.length }) }), el("ul", {}, p.left.map(function (l) { return el("li", { text: l[0] + ": " + l[1] }); }))]));
          }
        });
      });
    }

'''),
        ('''            out.push({ id: id, title: a.kind === "event" ? eventTitle(a.table, a.name) : a.title, caption: P.selection().caption(id), note: note || "", tab: a.tab,
''',
         '''            out.push({ id: id, title: a.kind === "event" ? eventTitle(a.table, a.name) : a.title, caption: P.selection().caption(id), note: note || a.note || "", tab: a.tab,
'''),
        ('''      if (node.querySelector('[data-panel="gaps"]')) { drawGaps(); }
''',
         '''      if (node.querySelector('[data-panel="gaps"]')) { drawGaps(); }
      if (node.querySelector('[data-panel="tool_pictures"]')) { drawTools(); }
'''),
        ('''      timer = window.setTimeout(function () { drawGenome(); drawChromosome(); drawGene(); drawCircle(); Object.keys(openedRow).forEach(function (id) { if (P.frames[id]) { openRow(P.frames[id], P.tables[id].rowOf(openedRow[id])); } }); }, 150);
''',
         '''      timer = window.setTimeout(function () { drawGenome(); drawChromosome(); drawGene(); drawCircle(); drawTools(); Object.keys(openedRow).forEach(function (id) { if (P.frames[id]) { openRow(P.frames[id], P.tables[id].rowOf(openedRow[id])); } }); }, 150);
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.cr-part-of { font-weight: 600; }
''',
         '''.cr-part-of { font-weight: 600; }
.cr-tools { padding: 0; border: 0; background: none; }
.cr-tool { background: #fff; border: 1px solid var(--cr-line); border-radius: 8px; padding: 10px 14px 12px; margin-bottom: 12px; }
.cr-research { font-size: 13px; color: #7a4b00; }
.cr-tool > .cr-chips { margin: 2px 0 8px; }
.cr-tool-part { height: 26px; padding: 0 10px; font: inherit; font-size: 13px; background: #fff; color: #45515d; border: 1px solid var(--cr-line); border-radius: 13px; cursor: pointer; }
.cr-tool-part[aria-pressed="true"] { background: #eaf1f8; border-color: var(--cr-link); color: var(--cr-link); font-weight: 600; }
.cr-tool .dr-box { max-width: 1240px; }
.cr-tool-one { font-weight: 600; margin: 0 0 6px; }
.cr-tool-left { font-size: 13px; color: #45515d; margin-top: 6px; }
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the pictures of the methylation tool, wired in", ".the pictures of the methylation tool, wired in.bak", EDITS))
