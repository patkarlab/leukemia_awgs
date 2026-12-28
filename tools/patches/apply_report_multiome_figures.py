#!/usr/bin/env python3
"""
The pictures of the methylation tool from its file of figures alone: the marrow panel and its map, the markers and signatures that are shown, the lineage that stands first in the flow plots.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/assets/css/final_report.css": [
        ('''.fr-line { display: inline-block; width: 42mm; border-bottom: 0.6pt solid #17212b; }
''',
         r'''.fr-line { display: inline-block; width: 42mm; border-bottom: 0.6pt solid #17212b; }
.fr-line::before { content: "\200b"; } /* an empty line is as high in a field one can type in as on paper */
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.cr-research { font-size: 13px; color: #7a4b00; }
''',
         '''.cr-research { font-size: 13px; color: #7a4b00; }
p.cr-research { margin: 0 0 2px; }
'''),
    ],
    "bin/report_builder/assets/js/report_panels.js": [
        ('''    var TOOL = root.ReportToolPictures, EXPRESSION = "methylation_expression", POPULATIONS = "methylation_populations", toolPart = {};
    var OF_TABLE = { expression: [EXPRESSION, ["gene_id", "zscore_vs_ref", "log2fc_vs_ref", "rnaseq_class"]], populations: [POPULATIONS, ["cell_type", "lineage", "share", "lower_95", "upper_95"]] };
''',
         '''    var TOOL = root.ReportToolPictures, EXPRESSION = "methylation_expression", toolPart = {};
    var OF_TABLE = { expression: [EXPRESSION, ["gene_id", "zscore_vs_ref", "log2fc_vs_ref", "rnaseq_class"]] };
'''),
        ('''      if (kind === "populations") { v.rows = toolRows(kind).map(function (c) { return { name: c[0].replace(/_/g, " "), group: c[1].replace(/_/g, " "), share: num(c[2]), low: num(c[3]), high: num(c[4]) }; }); return TOOL.populations(v); }
''',
         '''      if (kind === "populations") { return TOOL.populations(Object.assign(v, held.populations)); }
      if (kind === "marrow_map") { v.plane = held.marrow_map; return TOOL.map(v); }
'''),
        ('''      if (kind === "flow") { v.tube = one(held.flow.tubes, "id"); return TOOL.flow(v); }
''',
         '''      if (kind === "flow") { v.tube = one(held.flow.tubes, "id"); v.times = held.flow.times; return TOOL.flow(v); }
'''),
    ],
    "bin/report_builder/assets/js/report_tool_pictures.js": [
        ('''  /* v: {tube, rules, width, title}. The predicted value of the sample with its spread;
''',
         '''  /* v: {tube, times: how many standard deviations an area reaches, rules, width, title}. The predicted value of the sample with its spread;
'''),
        ('''    var rules = v.rules, w = rules.label, W = v.width, columns = Math.max(2, Math.min(4, Math.floor(W / 210))), gap = 14, cw = (W - 8 - gap * (columns - 1)) / columns, box = cw - 44, high = box + 48, out = "", seen = [], drawn = [], times = rules.tool_group_spread;
''',
         '''    var rules = v.rules, w = rules.label, W = v.width, columns = Math.max(2, Math.min(4, Math.floor(W / 210))), gap = 14, cw = (W - 8 - gap * (columns - 1)) / columns, box = cw - 44, high = box + 48, out = "", seen = [], drawn = [], times = v.times;
'''),
        ('''  /* v: {plane, rules, width, title}. */
''',
         '''  /* v: {plane, rules, width, title}. A plane can have an area (strip), and its sample an
   * interval on each axis (spread) and an open mark, where its place is uncertain. */
'''),
        ('''    var i;
    for (i = Math.ceil(p.ends[0][0] / 2) * 2; i <= p.ends[0][1]; i += 2) { out += line(X(i), y0, X(i), y0 + high, GRID, 1) + text(X(i), y0 + high + 14, String(i), { size: 10.5, fill: SOFT, anchor: "middle" }); }
    for (i = Math.ceil(p.ends[1][0] / 2) * 2; i <= p.ends[1][1]; i += 2) { out += line(x0, Y(i), x0 + bw, Y(i), GRID, 1) + text(x0 - 5, Y(i) + 4, String(i), { size: 10.5, fill: SOFT, anchor: "end" }); }
''',
         '''    function ticks(ends) {
      var by = ends[1] - ends[0] > 4 ? 2 : ends[1] - ends[0] > 1.2 ? 0.5 : 0.2, list = [], k;
      for (k = Math.ceil(ends[0] / by - 1e-9); k * by <= ends[1] + 1e-9; k += 1) { list.push(Math.round(k * by * 10) / 10); }
      return list;
    }
    ticks(p.ends[0]).forEach(function (i) { out += line(X(i), y0, X(i), y0 + high, GRID, 1) + text(X(i), y0 + high + 14, String(i), { size: 10.5, fill: SOFT, anchor: "middle" }); });
    ticks(p.ends[1]).forEach(function (i) { out += line(x0, Y(i), x0 + bw, Y(i), GRID, 1) + text(x0 - 5, Y(i) + 4, String(i), { size: 10.5, fill: SOFT, anchor: "end" }); });
    if (p.strip) { out += rect(X(p.strip.x[0]), Y(p.strip.y[1]), X(p.strip.x[1]) - X(p.strip.x[0]), Y(p.strip.y[0]) - Y(p.strip.y[1]), p.strip.colour, { "fill-opacity": 0.2, "data-part": "strip" }); }
'''),
        ('''    out += tag("g", { "data-part": "own", "data-x": p.own[0], "data-y": p.own[1] }, title(fill(w.tool_plot_says, { x: "1", vx: n2(p.own[0]), y: "2", vy: n2(p.own[1]) })) +
''',
         '''    function held(q, k) { return Math.max(p.ends[k][0], Math.min(p.ends[k][1], q)); }
    var reach = (p.spread && p.spread[0] ? line(X(held(p.own[0] - p.spread[0], 0)), y, X(held(p.own[0] + p.spread[0], 0)), y, INK, 1.5) : "") + (p.spread && p.spread[1] ? line(x, Y(held(p.own[1] - p.spread[1], 1)), x, Y(held(p.own[1] + p.spread[1], 1)), INK, 1.5) : "");
    out += reach + (p.open ? tag("g", { "data-part": "own", "data-x": p.own[0], "data-y": p.own[1], "data-open": "yes" }, title(w.tool_open_mark) + tag("circle", { cx: n1(x), cy: n1(y), r: 7, fill: "#FFFFFF", stroke: INK, "stroke-width": 2.5 }) +
      text(x + (x > x0 + bw - 110 ? -12 : 12), y < y0 + 24 ? y + 18 : y - 9, w.tool_open_mark, { size: 12, weight: 700, anchor: x > x0 + bw - 110 ? "end" : "start", part: "open" })) : "");
    out += p.open ? "" : tag("g", { "data-part": "own", "data-x": p.own[0], "data-y": p.own[1] }, title(fill(w.tool_plot_says, { x: "1", vx: n2(p.own[0]), y: "2", vy: n2(p.own[1]) })) +
'''),
        ('''    out += tag("circle", { cx: n1(kx + 6), cy: n1(ky - 4), r: 5, fill: INK }) + text(kx + 18, ky, w.tool_key_sample, { size: 12, weight: 600 });
''',
         '''    out += tag("circle", p.open ? { cx: n1(kx + 6), cy: n1(ky - 4), r: 4.5, fill: "#FFFFFF", stroke: INK, "stroke-width": 2 } : { cx: n1(kx + 6), cy: n1(ky - 4), r: 5, fill: INK }) + text(kx + 18, ky, w.tool_key_sample, { size: 12, weight: 600 });
    if (p.strip) { ky += 20; out += rect(kx, ky - 10, 12, 12, p.strip.colour, { "fill-opacity": 0.3 }) + text(kx + 18, ky, p.strip.label, { size: 12 }); }
'''),
        ('''      out += tag("circle", { cx: n1(kx + 6), cy: n1(ky - 4), r: 4.5, fill: g.colour, "fill-opacity": 0.75 }) + tag("g", {}, title(g.about) + text(kx + 18, ky, short(g.name, side - 72, 12) + " (" + g.points.length + ")", { size: 12 }));
''',
         '''      out += tag("circle", { cx: n1(kx + 6), cy: n1(ky - 4), r: 4.5, fill: g.colour, "fill-opacity": 0.75 }) + tag("g", {}, title(g.about) + text(kx + 18, ky, short(g.name, side - 60, 12) + " (" + g.points.length + ")", { size: 12 }));
'''),
        ('''  /* v: {rows: [{name, group, share, low, high}], rules, width, title}. */
  function populations(v) {
    var rules = v.rules, w = rules.label, W = v.width, small = W < 500, nameW = Math.min(250, W * (small ? 0.45 : 0.3)), groupW = small ? 0 : Math.min(170, W * 0.2), room = W - nameW - groupW - (small ? 62 : 110), y = 26, out = "", most = 0;
    v.rows.forEach(function (r) { [r.share, r.high].forEach(function (x) { if (known(x)) { most = Math.max(most, x); } }); });
    var tick = most > 0.5 ? 0.2 : most > 0.2 ? 0.1 : 0.05, t, H = y + v.rows.length * 20;
    most = Math.max(tick, Math.min(1, Math.ceil(most / tick - 1e-9) * tick));
    function X(x) { return nameW + x / most * room; }
    for (t = 0; t <= most + 1e-9; t += tick) { out += line(X(t), y - 6, X(t), H, GRID, 1) + text(X(t), 13, Math.round(t * 100) + "%", { size: 10.5, fill: SOFT, anchor: "middle" }); }
    v.rows.forEach(function (r) {
      var m = y + 8, part = title(r.name + ": " + (known(r.share) ? fill(w.tool_population_says, { share: n1(r.share * 100), low: known(r.low) ? n1(r.low * 100) : "?", high: known(r.high) ? n1(r.high * 100) : "?" }) : w.tool_no_value));
      part += rect(0, y - 2, W, 20, "#FFFFFF", { "fill-opacity": 0 }) + text(nameW - 8, m + 4, short(r.name, nameW - 10, 12), { size: 12, anchor: "end" });
      if (known(r.share)) {
        part += rect(X(0), m - 5, Math.max(1, X(r.share) - X(0)), 10, rules.colour.tool_population, { rx: 1.5 });
        if (known(r.low) && known(r.high)) { part += line(X(r.low), m, X(r.high), m, INK, 1.5, { "data-part": "range" }) + line(X(r.low), m - 3, X(r.low), m + 3, INK, 1.5) + line(X(r.high), m - 3, X(r.high), m + 3, INK, 1.5); }
        part += text(Math.max(X(r.share), known(r.high) ? X(r.high) : 0) + 7, m + 4, n1(r.share * 100) + "%", { size: 11.5, weight: 600 });
      }
      if (!small) { part += text(W - 4, m + 4, short(r.group || "", groupW, 11), { size: 11, fill: SOFT, anchor: "end" }); }
      out += tag("g", { "data-population": r.name, "data-share": r.share }, part);
      y += 20;
''',
         '''  /* Words under a drawing, in as many lines as its width needs: {svg, high}. */
  function under(x, y, words, W, o) {
    var size = (o || {}).size || 11, most = Math.max(12, Math.floor((W - x - 4) / (size * 0.54))), held = [""];
    String(words).split(" ").forEach(function (word) {
      var last = held[held.length - 1];
      if (last && last.length + word.length + 1 > most) { held.push(word); } else { held[held.length - 1] = last ? last + " " + word : word; }
'''),
        ('''    out += text(nameW, H + 16, w.tool_population_scale, { size: 11, fill: SOFT, part: "scale" });
    return { svg: whole(W, H + 24, v.title, out, { "data-drawing": "populations" }), drawn: v.rows.map(function (r) { return [r.name, r.share, r.low, r.high]; }) };
''',
         '''    return { svg: held.map(function (l, i) { return text(x, y + i * (size + 4), l, Object.assign({ size: size, fill: SOFT }, o || {})); }).join(""), high: held.length * (size + 4) };
'''),
        ('''  var api = { expression: expression, signature: signature, phenotype: phenotype, flow: flow, map: map, populations: populations, ends: ends, step: step, colourOf: colourOf };
''',
         '''  /* v: {rows: [{line, label, part_of, share, lower_95, upper_95, word, few, reads}], reads, note,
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
'''),
    ],
    "bin/report_builder/build_report.py": [
        ('''import tool_pictures  # noqa: E402
''',
         '''import tool_pictures  # noqa: E402
import tool_tables  # noqa: E402
'''),
        ('''    except change_table.ChangeError as exc:
''',
         '''    except change_table.ChangeError as exc:
        raise BuildError(str(exc)) from exc


def said_of_use(cfg, tables):
    """{table: [words]}: what stands over a table of the tab on what its rows may be used
    for: the sentence of the asset table of the drawings where the description of the
    table holds it, and what the final report says beside its rows."""
    path, out = cfg.assets / drawings.RULES_FILE, {}
    research = drawings.read_rules(cfg.assets)["label"].get("tool_research", "") if path.is_file() else ""
    for table in tables:
        said = [research] if research and research in table["about"] else []
        for one in ((cfg.sheet or {}).get("cells", {}).get(table["id"], {}).get("beside") or []):
            words = "".join(p.get("text", "") for p in one["pieces"])
            said += [words] if words and words not in said else []
        if said and table["status"] == "built":
            out[table["id"]] = said
    return out


def tool_figures(cfg, inputs):
    """(the tables of tool_tables, the figures of the methylation tool of the case)."""
    try:
        return tool_pictures.figures_of(cfg, inputs)
    except report_config.ConfigError as exc:
        raise BuildError(str(exc)) from exc


def marrow_table(cfg, inputs):
    """(names, {name: [cells]}) of the table of the marrow panel of the methylation tool."""
    tables, figures = tool_figures(cfg, inputs)
    if tables is None:
        raise BuildError(f"panel_of of report_forms.tsv, and no {tool_tables.MARROW_FILE} among the asset tables")
    return tool_tables.marrow_table(tables, figures, drawings.read_rules(cfg.assets)["label"])


def shown_rows(tid, cfg, table, inputs):
    """(the table with the rows of the tool that the report shows, how many it leaves out):
    report_tool_rows.tsv. Without the file of figures a table that is held to one of its
    lists cannot be shown: None."""
    tables = tool_tables.read(cfg.assets)
    if tables is None or tid not in tables["rows"]:
        return table, 0
    figures = tool_figures(cfg, inputs)[1] if tool_tables.needs_figures(tables, tid) else {}
    if figures is None:
        return None, 0
    try:
        return tool_tables.shown(tables, tid, table, figures)
    except report_config.ConfigError as exc:
'''),
        ('''        entry["changes_of"] = form["changes_of"]["table"]
''',
         '''        entry["changes_of"] = form["changes_of"]["table"]
    elif form["panel_of"]:
        # The lines of the marrow panel, from the file of figures of the tool.
        names, cells = marrow_table(cfg, inputs)
        table = column_store.table_of(names, cells, len(cells[names[0]]))
        sources = [{"kind": kind, "file": path.name, "rows": 0, "columns": [],
                    "sha256": column_store.sha256_file(path)} for kind, path in files]
        origin, added = [], list(names)
        entry["panel_of"] = form["panel_of"]
'''),
        ('''        table, sources, origin, added = source_table(spec, cfg, files, case)
''',
         '''        table, sources, origin, added = source_table(spec, cfg, files, case)
        table, left = shown_rows(tid, cfg, table, inputs)
        if table is None:
            entry.update(status="not run", reason=why_no_file([tool_pictures.SOURCE], cfg, wording, run_state))
            return entry
        if left:
            entry["rows_not_shown"] = left
        added += [n for n in table.names if n not in added and n not in {c for s in sources for c in s["columns"]}]
'''),
        ('''        titles={t["id"]: t["title"] for t in tables},
''',
         '''        titles={t["id"]: t["title"] for t in tables}, uses=said_of_use(cfg, tables),
'''),
    ],
    "bin/report_builder/check_report.py": [
        ('''import tool_pictures  # noqa: E402
''',
         '''import tool_pictures  # noqa: E402
import tool_tables  # noqa: E402
'''),
        ('''                          "table of segments give")
''',
         '''                          "table of segments give")


def check_panel(tid, cfg, entry, store, inputs, problems):
    """The table of the marrow panel, made again from the file of figures of the tool; and
    its shares and its number of reads, looked up in that file by themselves."""
    try:
        names, cells = build_report.marrow_table(cfg, inputs)
    except build_report.BuildError as exc:
        problems.add(tid, f"it cannot be worked out again: {exc}")
        return
    if names != entry["columns"] or any(store.get(n) != cells[n] for n in names):
        problems.add(tid, "its rows are not the lines the file of figures of the tool gives")
    panel = (json.loads(inputs[entry["panel_of"]][0].read_text()).get("marrowPanel") or {})
    parts = list((panel.get("lines") or {}).values()) + [v for v in panel.values() if isinstance(v, dict) and "share" in v]
    known = {tuple(str(p.get(k) if p.get(k) is not None else "") for k in ("share_pct_rounded", "lower_95_rounded", "upper_95_rounded")) for p in parts}
    for r in range(entry["rows"]):
        three = tuple(store[k][r] for k in tool_tables.SHARES)
        if any(three) and three not in known:
            problems.add(tid, f"row {r + 1}: its share and interval are no line of the file of the tool")


def check_shown(tid, tables, store, rows, problems):
    """No row of the page holds a name that is not shown (report_tool_rows.tsv)."""
    names = tool_tables.hidden(tables)
    for name, cells in store.items():
        if name in ("marker", (tables or {"rows": {}})["rows"].get(tid, {}).get("column")) and names & set(cells):
            problems.add(tid, f"column {name} holds a name that the report does not show")
'''),
        ('''    by_id = {t["id"]: t for t in cfg.tables}
''',
         '''    by_id = {t["id"]: t for t in cfg.tables}
    tool_rules = tool_tables.read(cfg.assets)
'''),
        ('''                                  "does not say 'not run' with a reason")
''',
         r'''                                  "does not say 'not run' with a reason")
            continue
        if entry.get("status") == "not run" and entry.get("reason") and tool_tables.needs_figures(tool_rules, tid) \
                and not inputs.get(tool_pictures.SOURCE):
'''),
        ('''            check_changes(tid, cfg, form, entry, store, inputs, held, problems, groups, wording)
            files, offset = [], rows
''',
         '''            check_changes(tid, cfg, form, entry, store, inputs, held, problems, groups, wording)
            files, offset = [], rows
        if form["panel_of"]:
            check_panel(tid, cfg, entry, store, inputs, problems)
            files, offset = [], rows
'''),
        ('''            source = column_store.read_source(path)
''',
         '''            source, left = build_report.shown_rows(tid, cfg, column_store.read_source(path), inputs)
            if left != entry.get("rows_not_shown", 0):
                problems.add(tid, f"{left} rows of the tool are not shown, the report says {entry.get('rows_not_shown', 0)}")
            check_shown(tid, tool_rules, store, rows, problems)
'''),
        ('''        data = tool_pictures.read_figures(inputs.get(tool_pictures.SOURCE, []))
''',
         '''        data = tool_pictures.figures_of(cfg, inputs)[1]
'''),
    ],
    "bin/report_builder/drawings.py": [
        ('''NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within", "tool_z_span", "tool_group_spread", "final_words")
''',
         '''NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within", "tool_z_span", "final_words")
'''),
    ],
    "bin/report_builder/report_config.py": [
        ('''                (change_table.py)
''',
         '''                (change_table.py)
  panel_of      KIND: the rows are the lines of the marrow panel of the
                methylation tool, from its file of figures of that kind
                (tool_tables.py)
'''),
        ('''              "pictures", "blocks", "copy_state", "copy_state_files", "copies_here", "copies_of", "index_of", "changes_of", "drivers_of",
''',
         '''              "pictures", "blocks", "copy_state", "copy_state_files", "copies_here", "copies_of", "index_of", "changes_of", "panel_of", "drivers_of",
'''),
        ('''                "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None,
''',
         '''                "blocks": None, "index_of": None, "changes_of": None, "panel_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None,
'''),
        ('''            "detail": [], "choice": None, "follows": None, "pictures": None,
            "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None,
''',
         '''            "detail": [], "choice": None, "follows": None, "pictures": None,
            "blocks": None, "index_of": None, "changes_of": None, "panel_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None,
'''),
        ('''            form["changes_of"] = {"kind": kind, "table": source}
''',
         '''            form["changes_of"] = {"kind": kind, "table": source}
        if "panel_of" in of:
            kind = of["panel_of"]
            if made or kind not in self.inputs or by_id[table]["kinds"] != [kind]:
                raise ConfigError(f"{where}: panel_of is KIND, the one kind of the table")
            form["panel_of"] = kind
'''),
    ],
    "bin/report_builder/templates/index.html.j2": [
        ('''        <p class="cr-empty cr-absent" data-kind="{{ absent.kind }}">{{ not_in_table }}: {{ absent.reason }}</p>
{%- endfor %}
''',
         '''        <p class="cr-empty cr-absent" data-kind="{{ absent.kind }}">{{ not_in_table }}: {{ absent.reason }}</p>
{%- endfor %}
{%- if uses.get(item.id) %}
        <p class="cr-research" data-use-of="{{ item.id }}">{{ uses[item.id] | join(" ") }}</p>
{%- endif %}
'''),
    ],
    "bin/report_builder/tool_pictures.py": [
        ('''  assets/report_flow_plots.tsv      the pairs of markers of the virtual flow plots
  assets/report_drawing_rules.tsv   how many genes, colours, limits and words
''',
         '''  assets/report_drawing_rules.tsv   how many genes, colours, limits and words
  tool_tables.py                    the names that are not shown, the lines of the
                                    marrow panel, its maps, what stands first
'''),
        ('''The values of the tool come through one reader, `read_figures`: from a file of
figures (JSON, plain or compressed) or from the data its page carries
(window.__REPORT_DATA). Both have the same names (NAMES). A name that is missing
leaves out the pictures that need it, and the report says which.
''',
         '''The values of the tool come through one reader, `read_figures`, from the file of its
figures (<sample>.figures.json) and from no other file: the page of the tool is no
fallback. The file says what it is: `format` and `formatVersion` are looked at before
anything else, and a file of another format or version stops the builder. A part that
is missing leaves out the pictures that need it, and the report says which.
'''),
        ('''only where the tool says that it applies to the lineage. Neither the share of
blasts the sample sheet states nor a level the tool chose by it is handed on.
''',
         '''only where the tool shows it and says that it applies to the lineage. The share of
blasts the sample sheet states decides whether a map of the marrow panel is drawn; the
reader applies that rule and hands on what follows from it. Neither the share nor a
level the tool chose by it leaves the reader. Nothing the tool says on mutations,
fusions or copy number is read.
'''),
        ('''import gzip
''',
         ''''''),
        ('''import math
''',
         '''import math
import re
'''),
        ('''import report_config
''',
         '''import report_config
import tool_tables
'''),
        ('''FILE, FLOW_FILE = "report_tool_pictures.tsv", "report_flow_plots.tsv"
''',
         '''FILE = "report_tool_pictures.tsv"
'''),
        ('''FLOW_COLUMNS = ["tube", "label", "order", "gene_x", "name_x", "gene_y", "name_y"]
KINDS = ("expression", "signatures", "phenotype", "flow", "map", "populations")
NAMES = ("sample", "sig_detail", "vipt", "ellipses", "vip_ref_map", "vip_placement")
PAGE_MARK = "window.__REPORT_DATA"
SOURCE = "methylation_page"
''',
         '''KINDS = ("expression", "signatures", "phenotype", "flow", "map", "populations", "marrow_map")
NAMES = ("sample", "signature_rows", "sig_detail", "vipt", "ellipses", "gates", "vip_ref_map", "vip_placement", "marrowPanel")
SOURCE = "methylation_figures"
FORMAT, FORMAT_VERSION = "sparsh_multiome_figures", "1"
'''),
        ('''             "plot_axis_only", "is_entity_pointer", "no_call_allowed", "summary_continuous_only", "no_line_reading", "ref_q")
MISSING = 255                    # a cell of a reference case without a value
''',
         '''             "plot_axis_only", "is_entity_pointer", "no_call_allowed", "summary_continuous_only", "no_line_reading", "ref_q")
OF_PLACE = ("available", "qcFailed", "withheldLowBlast", "planes", "planeDisplay")
STATED = "statedBlastPct"        # read by `outcome` alone
ON_BLASTS = re.compile(r"stated_?blast|blast_?(pct|percent|level|given)|^level$", re.I)
MISSING = 255                    # a cell of a reference case without a value
DRAWN, OPEN, BY_RULE, NO_SCORE = "drawn", "open", "not drawn by the rule of the tool", "no score"
'''),
        ('''    """{pictures: [...], tubes: [...]}, or None where the folder of assets has none."""
    paths = [Path(assets) / FILE, Path(assets) / FLOW_FILE]
    if not all(p.is_file() for p in paths):
''',
         '''    """{pictures: [...], tables: what tool_tables holds}, or None where the folder of
    assets has none."""
    path, tables = Path(assets) / FILE, tool_tables.read(assets)
    if not path.is_file() or tables is None:
'''),
        ('''    for row in report_config.read_asset(paths[0], COLUMNS):
''',
         '''    for row in report_config.read_asset(path, COLUMNS):
'''),
        ('''    tubes = {}
    for row in report_config.read_asset(paths[1], FLOW_COLUMNS):
        tube = tubes.setdefault(row["tube"], {"id": row["tube"], "label": row["label"], "plots": []})
        if tube["label"] != row["label"]:
            raise PictureError(f"{FLOW_FILE}, {row['tube']}: one group of plots has one label")
        tube["plots"].append((report_config.whole(row["order"], f"{FLOW_FILE}, {row['tube']}"),
                              {k: row[k] for k in ("gene_x", "name_x", "gene_y", "name_y")}))
    for tube in tubes.values():
        tube["plots"] = [p for _n, p in sorted(tube["plots"], key=lambda t: t[0])]
    return {"pictures": [{k: v for k, v in p.items() if k != "order"} for p in pictures], "tubes": list(tubes.values())}
''',
         '''    return {"pictures": [{k: v for k, v in p.items() if k != "order"} for p in pictures], "tables": tables}
'''),
        ('''def kept(held):
    """The parts of what the tool wrote that the pictures are made of."""
    out = {n: held[n] for n in NAMES if n in held}
    if "sample" in out:
        own = out["sample"] or {}
        out["sample"] = {"qc": {"passed": (own.get("qc") or {}).get("passed")}, "defaultTubeId": own.get("defaultTubeId")}
    if "vipt" in out:
        out["vipt"] = [{k: m.get(k) for k in OF_MARKER} for m in out["vipt"] or []]
''',
         r'''def outcome(picture, maps, stated):
    """What the rule of the tool on the stated share of blasts leaves of a map: DRAWN,
    OPEN, BY_RULE, or NO_SCORE where the tool has no scores for it. The rule stands in
    the tool's file as a sentence, which has to name the number of the asset table."""
    rule = maps[picture["kind"]]["rule"]
    if f"{rule['from']:g}" not in re.findall(r"\d+", str(picture.get("rule") or "")):
        raise PictureError(f"the rule the tool writes beside its map {picture['kind']} does not name {rule['from']:g}, the number of "
                           f"{tool_tables.MAPS_FILE}: the rule has changed, and the table has to be read again")
    if not picture["scores_available"]:
        return NO_SCORE
    if rule["key"] == "open_below":
        return OPEN if stated is None or stated < rule["from"] else DRAWN
    return BY_RULE if stated is not None and stated < rule["from"] else DRAWN


def marrow_of(panel, maps, stated):
    """The marrow panel as the report reads it, or None where the tool wrote none."""
    if not isinstance(panel, dict):
        return None
    if panel["status"] not in (tool_tables.OK, tool_tables.FEW, tool_tables.OTHER_BUILD):
        raise PictureError(f"the marrow panel of the tool has a state this report does not know: {str(panel['status'])[:40]!r}")

    def line(own):
        return {"share": own.get("share_pct_rounded"), "lower_95": own.get("lower_95_rounded"), "upper_95": own.get("upper_95_rounded")}
    out = {"status": panel["status"], "gate_lineage": panel["gate_lineage"], "informative_reads": int(panel["informative_reads"]), "table_kind": panel.get("table_kind"),
           "lines": {}, "words": {k: v for k, v in panel.items() if k.endswith("_word")}, "picture": None}
    if panel["status"] != tool_tables.OK:
        return out
    out["lines"] = {name: line(own) for name, own in panel["lines"].items()}
    for name, own in panel.items():              # a line with reads of its own stands beside the others
        if isinstance(own, dict) and "informative_reads" in own and "share" in own:
            out["lines"][name] = dict(line(own), word=own.get("word"), reads=int(own["informative_reads"]), few=own["status"] == tool_tables.FEW)
    picture = panel.get("picture")
    if picture:
        if picture["kind"] not in maps:
            raise PictureError(f"the marrow panel of the tool brings a map this report does not know: {str(picture['kind'])[:40]!r}")
        one, says = maps[picture["kind"]], outcome(picture, maps, stated)
        out["picture"] = {"kind": picture["kind"], "outcome": says, "points": picture["points"] if says in (DRAWN, OPEN) else [],
                          "own": [picture[one[a]["key"]] for a in "xy"] if says in (DRAWN, OPEN) else None,
                          "spread": [picture[one[a]["spread"]] or 0 if one[a]["spread"] else 0 for a in "xy"] if says in (DRAWN, OPEN) else None}
'''),
        ('''def read_figures(paths):
    """{name: value} of what the tool wrote for its figures, or None where none of the
    files holds any: a file of figures goes before the page."""
''',
         '''def without_blasts(held):
    """The same without any entry named after the share of blasts."""
    if isinstance(held, dict):
        return {k: without_blasts(v) for k, v in held.items() if not ON_BLASTS.search(str(k))}
    return [without_blasts(v) for v in held] if isinstance(held, list) else held


def kept(held, tables):
    """The parts of what the tool wrote that the report is made of; a part the tool left
    empty is a part that is missing."""
    out = {n: held[n] for n in NAMES if held.get(n) is not None}
    stated = (held.get("vip_placement") or {}).get(STATED)
    names = tool_tables.hidden(tables)
    if "sample" in out:
        own = out["sample"]
        out["sample"] = {"qc": {"passed": (own.get("qc") or {}).get("passed")}, "lineage": (own.get("gateLineage") or {}).get("gate_lineage")}
    if "vipt" in out:
        out["vipt"] = [{k: m.get(k) for k in OF_MARKER} for m in out["vipt"] if m.get("cd") not in names]
    if "gates" in out:
        out["gates"] = {"ellipseSd": out["gates"]["ellipseSd"], "tubes": [
            {"id": t["id"], "label": t["baseLabel"], "gates": [{k: g[k] for k in ("gx", "cx", "gy", "cy")} for g in t["gates"] if not names & {g["cx"], g["cy"]}]}
            for t in out["gates"]["tubes"]]}
    if "vip_placement" in out:
        out["vip_placement"] = {k: out["vip_placement"].get(k) for k in OF_PLACE}
    if "signature_rows" in out:
        out["signature_rows"] = {"all_rows": out["signature_rows"].get("all_rows")}
    if "marrowPanel" in out:
        out["marrowPanel"] = marrow_of(out["marrowPanel"], tables["maps"], stated if isinstance(stated, (int, float)) else None)
    return without_blasts(out)


def read_figures(paths, tables):
    """{name: value} of the file of figures of the tool, or None where there is none.
    What the file says it is comes first: nothing else of another file is looked at."""
'''),
        ('''    for path in paths:
        if path.name.endswith((".json", ".json.gz")):
            with (gzip.open if path.name.endswith(".gz") else open)(path, "rt", encoding="utf-8") as fh:
                held = json.load(fh)
            if isinstance(held, dict) and any(n in held for n in NAMES):
                return kept(held)
    for path in paths:
        if path.suffix == ".html":
            text = path.read_text(encoding="utf-8")
            at = text.find(PAGE_MARK)
            if at < 0:
                continue
            try:
                held, _end = json.JSONDecoder().raw_decode(text, text.index("{", at))
            except ValueError as exc:
                raise PictureError(f"{path.name}: the data of the page cannot be read ({exc})") from exc
            return kept(held)
    return None
''',
         '''    if not paths:
        return None
    if len(paths) != 1:
        raise PictureError(f"one file of figures is read for a sample, not {len(paths)}")
    try:
        held = json.loads(paths[0].read_text(encoding="utf-8"))
    except ValueError as exc:
        raise PictureError(f"the file of figures of the tool cannot be read: {type(exc).__name__}") from exc
    says = [held.get(k) if isinstance(held, dict) else None for k in ("format", "formatVersion")]
    if says != [FORMAT, FORMAT_VERSION]:
        raise PictureError(f"the file of figures of the tool has format {str(says[0])[:60]!r} and formatVersion {str(says[1])[:20]!r}; "
                           f"this report reads format {FORMAT!r}, formatVersion {FORMAT_VERSION!r}")
    return kept(held, tables)


def figures_of(cfg, inputs):
    """(the tables of tool_tables, the figures of the case): (None, None) without the
    tables, (tables, None) without the file."""
    tables = tool_tables.read(cfg.assets)
    if tables is None:
        return None, None
    try:
        return tables, read_figures(inputs.get(SOURCE, []), tables)
    except (KeyError, TypeError, AttributeError) as exc:
        raise PictureError(f"the file of figures of the tool is not laid out as its version says: {exc!r}") from exc
'''),
        ('''    """(the signatures that apply, [[label, why not]])."""
    detail, out, left = data["sig_detail"], [], []
    for key, sig in detail["signatures"].items():
''',
         '''    """(the signatures that apply, [[label, why not]]), of those the tool shows and under
    the label it shows."""
    detail, out, left = data["sig_detail"], [], []
    labels = {str(i["key"]): str(i["label"]) for i in data["signature_rows"]["all_rows"] or []}
    for key, sig in detail["signatures"].items():
        if key not in labels:
            continue
        sig = dict(sig, label=labels[key])
'''),
        ('''def flow(data, tubes):
    """The plots of each group whose two markers the tool predicts."""
''',
         '''def flow(data, lineages):
    """The plots of each group of the tool whose two markers it predicts."""
'''),
        ('''    for tube in tubes:
''',
         '''    for tube in data["gates"]["tubes"]:
'''),
        ('''        for p in tube["plots"]:
            x, y = of(p["gene_x"]), of(p["gene_y"])
''',
         '''        for p in tube["gates"]:
            x, y = of(p["gx"]), of(p["gy"])
'''),
        ('''            ex, ey = data["ellipses"].get(p["gene_x"]), data["ellipses"].get(p["gene_y"])
            plots.append({"x": p["name_x"], "y": p["name_y"], "own": [rounded(x["l2"]), rounded(y["l2"])], "sd": [rounded(x["sd"]), rounded(y["sd"])],
''',
         '''            ex, ey = data["ellipses"].get(p["gx"]), data["ellipses"].get(p["gy"])
            plots.append({"x": p["cx"], "y": p["cy"], "own": [rounded(x["l2"]), rounded(y["l2"])], "sd": [rounded(x["sd"]), rounded(y["sd"])],
'''),
        ('''    start = (data.get("sample") or {}).get("defaultTubeId")
    return {"tubes": out, "start": start if any(t["id"] == start for t in out) else out[0]["id"] if out else None}
''',
         '''    start = (lineages.get((data.get("sample") or {}).get("lineage")) or {}).get("tube")
    return {"tubes": out, "times": data["gates"]["ellipseSd"], "start": start if any(t["id"] == start for t in out) else out[0]["id"] if out else None}


def populations(data, tables, words):
    """(the lines of the marrow panel with what is said under them, why there is none)."""
    panel = data["marrowPanel"]
    why = tool_tables.state_of(panel, words)
    if why:
        return None, why
    note = (tables["lineages"].get(panel["gate_lineage"]) or {}).get("note")
    return {"rows": tool_tables.lines_of(tables, panel), "reads": panel["informative_reads"], "note": note}, None


def marrow_map(data, tables, words):
    """(the map of the marrow panel, why there is none)."""
    panel = data["marrowPanel"]
    why = tool_tables.state_of(panel, words)
    if why:
        return None, why
    own = panel["picture"]
    if own is None:
        return None, words["tool_marrow_no_map"]
    if own["outcome"] in (BY_RULE, NO_SCORE):
        return None, words["tool_marrow_by_rule" if own["outcome"] == BY_RULE else "tool_marrow_no_score"]
    one, groups = tables["maps"][own["kind"]], []
    named = {g["key"] for g in one["groups"]}
    for g in one["groups"]:
        points = [[p[one["x"]["at"]], p[one["y"]["at"]]] for p in own["points"] if p[g["at"]] == g["key"] or g["key"] == "*" and p[g["at"]] not in named]
        groups.append({"name": g["label"], "about": g["label"], "colour": g["colour"], "points": points, "ring": None, "unnamed": False})
    lost = len(own["points"]) - sum(len(g["points"]) for g in groups)
    if lost:
        raise PictureError(f"the map {own['kind']} of the tool holds {lost} cases of a group that {tool_tables.MAPS_FILE} does not name")
    return {"id": own["kind"], "title": "", "x": one["x"]["label"], "y": one["y"]["label"], "ends": [one["x"]["ends"], one["y"]["ends"]], "own": own["own"],
            "spread": own["spread"], "open": own["outcome"] == OPEN, "strip": one["strip"] or None, "groups": groups, "cases": len(own["points"])}, None
'''),
        ('''    cfg.files["tool_pictures"], cfg.files["flow_plots"] = cfg.assets / FILE, cfg.assets / FLOW_FILE
''',
         '''    cfg.files["tool_pictures"] = cfg.assets / FILE
'''),
        ('''    data = read_figures(paths) if paths else None
''',
         '''    _tables, data = figures_of(cfg, inputs)
'''),
        ('''        lacking = [n for n in p["needs"] if (n[6:] not in built if n.startswith("table:") else n not in (data or {}))]
''',
         '''        lacking = [n for n in p["needs"] if (n[6:] not in built if n.startswith("table:") else n not in (data or {}) and n != "marrowPanel")]
'''),
        ('''            payload["flow"] = flow(data, held["tubes"])
''',
         '''            payload["flow"] = flow(data, held["tables"]["lineages"])
'''),
        ('''            one["parts"] = [[m["id"], m["title"]] for m in payload["map"]]
''',
         '''            one["parts"] = [[m["id"], m["title"]] for m in payload["map"]]
        elif p["kind"] in ("populations", "marrow_map"):
            made, one["why"] = (populations if p["kind"] == "populations" else marrow_map)(dict({"marrowPanel": None}, **data), held["tables"], words)
            if made:
                payload[p["kind"]] = made
'''),
        ('''            wrong.append(f"map {plane['id']}: a place")
''',
         '''            wrong.append(f"map {plane['id']}: a place")
    return wrong + check_marrow(payload, data)


def check_marrow(payload, data) -> list:
    wrong, panel = [], data.get("marrowPanel") or {}
    for row in (payload.get("populations") or {}).get("rows") or []:
        own = panel["lines"][row["line"]]
        if [row[k] for k in tool_tables.SHARES] != [own[k] for k in tool_tables.SHARES] or row["reads"] not in (own.get("reads"), panel["informative_reads"]):
            wrong.append(f"marrow panel, {row['line']}")
        if row["word"] and row["word"] not in [own.get("word"), *panel["words"].values()]:
            wrong.append(f"marrow panel, {row['line']}: its word is not the tool's")
    drawn = payload.get("marrow_map")
    if drawn:
        said = panel["picture"]
        want = sorted(tuple(sorted(x for x in p if not isinstance(x, str))) for p in said["points"])
        if want != sorted(tuple(sorted(p)) for g in drawn["groups"] for p in g["points"]) or drawn["own"] != said["own"] or drawn["open"] != (said["outcome"] == OPEN):
            wrong.append("marrow map: a place")
'''),
    ],
    "tools/make_report_example.py": [
        ('''              ("MADEUP_SIGNATURE_2", "caution", "-0.310", "MADEUP_COHORT_1 (n=40)", "38.5", "indeterminate | indeterminate"),
              ("MADEUP_SIGNATURE_3", "not assessed", "", "", "", ""))
''',
         '''              ("MADEUP_SIGNATURE_2", "caution", "-0.310", "MADEUP_COHORT_1 (n=40)", "38.5", "indeterminate | indeterminate"),
              ("MADEUP_SIGNATURE_RETIRED", "report", "0.700", "MADEUP_COHORT_1 (n=40)", "66.0", "high | high"),
              ("MADEUP_SIGNATURE_3", "not assessed", "", "", "", ""))
# A signature the tool goes on writing and no longer shows, and the words its page shows
# for the others.
RETIRED = "MADEUP_SIGNATURE_RETIRED"
SIGNATURE_LABELS = {"MADEUP_SIGNATURE_1": "Made-up signature one", "MADEUP_SIGNATURE_2": "Made-up signature two", "MADEUP_SIGNATURE_3": "Made-up signature three"}
'''),
        ('''HOTSPOT_COLUMNS = ("sample build site gene status spanning_reads mutant_reads other_net_change_reads "
                   "low_base_quality_reads indel_in_codon_reads more_than_one_change_reads "
                   "synonymous_change_reads changes_or_types display_changes base_qualities strands "
                   "read_names").split()
# site, gene, spanning reads, mutant reads
HOTSPOTS = (("MADEUP_SITE_1", "GENE1", "31", "0"), ("MADEUP_SITE_2", "GENE2", "28", "0"),
            ("MADEUP_SITE_3", "GENE2", "17", "0"))
POPULATION_COLUMNS = "sample cell_type lineage share lower_95 upper_95 informative_reads".split()
# cell type, lineage, share, lower bound, upper bound
POPULATIONS = (("MADEUP_CELL_TYPE_1", "MADEUP_LINEAGE_1", "0.6120", "0.5840", "0.6390"),
               ("MADEUP_CELL_TYPE_2", "MADEUP_LINEAGE_2", "0.2710", "0.2480", "0.2950"),
               ("MADEUP_CELL_TYPE_3", "MADEUP_LINEAGE_2", "0.1170", "0.1010", "0.1340"))
''',
         ''''''),
        ('''def tool_figures():
    """The values behind the pictures of the multiome tool, under the names its page
    has them (window.__REPORT_DATA): made up by a formula, no case behind any. The
    markers are those of the first plots of report_flow_plots.tsv, whatever they are."""
''',
         '''def not_shown():
    """The names of markers the report does not show (report_tool_rows.tsv)."""
    return next(row["values"] for row in read_table(REPO / "assets" / "report_tool_rows.tsv") if row["rule"] == "not").split("|")


def marrow_panel(lineage="T lineage", state="ok", wave=math.sin):
    """A made-up marrow panel in the layout of the tool's file of figures: the state ok,
    too_few_reads or not_grch37, or absent (the tool wrote none)."""
    if state == "absent":
        return None
    out = {"status": state, "gate_lineage": lineage, "informative_reads": 0 if state == "not_grch37" else 1204 if state == "too_few_reads" else 48210,
           "table_kind": None if state != "ok" else {"B lineage": "B table", "T lineage": "T table", "myeloid": "base table (R0s)"}.get(lineage, "R1"),
           "lines": None, "abnormal_b_word": None, "thymus_type_t": None, "thymus_map": None, "picture": None}
    if state != "ok":
        return out

    def line(share, low, high):
        return {"share": share, "lower_95": low, "upper_95": high, "share_pct_rounded": int(share + 0.5), "lower_95_rounded": int(low + 0.5), "upper_95_rounded": int(high + 0.5)}
    out["lines"] = {"T": line(61.42, 58.9, 63.51), "B": line(3.21, 2.4, 4.6), "normal_B": line(2.61, 1.9, 3.7), "abnormal_B": line(0.6, 0.0, 1.4),
                    "myeloid_with_erythroid": line(35.37, 33.2, 37.9), "monocytes": line(9.5, 7.72, 11.3), "other_myeloid_and_erythroid": line(25.87, 23.6, 28.2)}
    if lineage == "B lineage":
        out["abnormal_b_word"] = "made-up word on abnormal B"
    if lineage in ("T lineage", "not assigned"):
        out["thymus_type_t"] = dict(line(22.3, 19.4, 25.1), status="ok", informative_reads=9120, word="made-up word on thymus-type T")
    if lineage in ("T lineage", "myeloid"):
        t, kind = lineage == "T lineage", "t_map" if lineage == "T lineage" else "aml_map"
        spec = [row for row in read_table(REPO / "assets" / "report_tool_maps.tsv") if row["map"] == kind]
        x, y, rule = (next(row for row in spec if row["part"] == part) for part in ("axis_x", "axis_y", "rule"))
        codes = [row["key"].replace("*", "a code of none") for row in spec if row["part"] == "group"]
        points = []
        for i in range(120):
            point = [None, None, codes[i % len(codes)]]
            for axis, shift in ((x, 0), (y, 1)):
                low, high = float(axis["from"]), float(axis["to"])
                point[int(axis["at"]) - 1] = round(low + (high - low) * (0.5 + 0.42 * wave(1.3 * (i % len(codes)) + 2 * shift + 0.11 * wave(9.7 * i + shift))), 3)
            points.append(point)
        out["picture"] = {"kind": kind, "scores_available": True, "missing_reason": "", "points": points, "rule": f"Made-up rule at {rule['from']} percent stated blasts.",
                          x["key"]: 0.62 if t else -5.4, y["key"]: 0.31 if t else 1.2, **({x["spread"]: 0.04, y["spread"]: 0.12} if t else {})}
    return out


def tool_figures(lineage="T lineage", panel="ok", stated=None, version="1"):
    """The file of figures of the multiome tool: made up by a formula, no case behind any
    value. It holds a signature the tool no longer shows, and a marker the report does
    not show; what the report must not take from it says so."""
'''),
        ('''    pairs = [row for row in read_table(REPO / "assets" / "report_flow_plots.tsv") if row["tube"] in ("stem", "b")]
''',
         '''    signatures[RETIRED] = dict(signatures["MADEUP_SCORE_1"], key=RETIRED, label="Made-up signature the tool no longer shows")
    left_out = not_shown()[0]
    tubes = [("stem", "Made-up group of plots 1", ((1, 2), (3, 2), (4, 2), (5, 2))), ("b", "Made-up group of plots 2", ((6, 2), (6, 7), (8, 7), (9, 10))),
             ("t", "Made-up group of plots 3", ((11, 12), (3, 5), (11, 0), (1, 12))), ("myeloid", "Made-up group of plots 4", ((4, 5), (10, 1)))]
    def named(i):
        return {"g": f"GENE{i}" if i else "GENE_NOT_SHOWN", "c": f"MARKER{i}" if i else left_out}
    gates = [{"id": tube, "baseLabel": label, "mapping": "made up", "gates": [
        {"id": f"{tube}_{n}", "gx": named(x)["g"], "cx": named(x)["c"], "gy": named(y)["g"], "cy": named(y)["c"], "title": "made up"} for n, (x, y) in enumerate(plots)]}
        for tube, label, plots in tubes]
'''),
        ('''    for row in pairs:
        names.setdefault(row["gene_x"], row["name_x"])
        names.setdefault(row["gene_y"], row["name_y"])
''',
         '''    for tube in gates:
        for gate in tube["gates"]:
            names.setdefault(gate["gx"], gate["cx"])
            names.setdefault(gate["gy"], gate["cy"])
'''),
        ('''    planes = [f"plane{k}" for k in (1, 2, 3)]
''',
         '''    planes = [f"plane{k}" for k in (1, 2, 3)]
    listed = [{"key": key, "label": label} for key, label in SIGNATURE_LABELS.items()] + [
        {"key": key, "label": sig["label"] + ", as shown"} for key, sig in signatures.items() if key != RETIRED]
'''),
        ('''        "sample": {"qc": {"passed": True}, "defaultTubeId": "b", "statedBlastPct": "MADEUP_NOT_FOR_THE_REPORT"},
''',
         '''        "format": "sparsh_multiome_figures", "formatVersion": version, "packageVersion": "0.0.0", "modelLabel": "MADEUP_MODEL", "genomeBuild": "made-up reference",
        "gates": {"tubes": gates, "ellipseSd": 1.3, "axisRange": "made up", "line": "made up"}, "mapEncoding": "made up",
        "signature_rows": {"all_rows": listed, "rows": listed[:1], "not_assessed": listed[2:3], "default_hidden_rows": [], "stated_blast_pct": stated},
        "hotspot_reads": {"MADEUP_SITE_1": "MADEUP_NOT_FOR_THE_REPORT"}, "marrowPanel": marrow_panel(lineage, panel),
        "sample": {"qc": {"passed": True}, "gateLineage": {"gate_lineage": lineage, "gate_lineage_source": "made up", "gate_lineage_probability": 0.97}, "markerRule": "made up", "blastLevelUsed": "MADEUP_NOT_FOR_THE_REPORT"},
'''),
        ('''        "vip_placement": {"available": True, "qcFailed": False, "withheldLowBlast": False, "planes": {plane: [0.8 - k, 1.1] for k, plane in enumerate(planes)},
''',
         '''        "vip_placement": {"available": True, "qcFailed": False, "withheldLowBlast": False, "statedBlastPct": stated, "planes": {plane: [0.8 - k, 1.1] for k, plane in enumerate(planes)},
'''),
        ('''        if batch:                     # the values of its pictures, as the page of the tool carries them
            shown = shown.replace("</body>", f"<script>window.__REPORT_DATA = {json.dumps(tool_figures(), sort_keys=True)};</script></body>")
''',
         '''        if batch:                     # the page carries values as well, which the report does not read
            shown = shown.replace("</body>", f"<script>window.__REPORT_DATA = {json.dumps({'sample': {'qc': {'passed': True}}, 'vipt': 'MADEUP_NOT_FOR_THE_REPORT'})};</script></body>")
            (folder / f"{CASE}.figures.json").write_text(json.dumps(tool_figures(), sort_keys=True, ensure_ascii=False))
'''),
        ('''    for marker, gene, value, level, bound, reference in MARKERS:
''',
         '''    for marker, gene, value, level, bound, reference in MARKERS + ((not_shown()[0], "GENE9", "1.250", "MADEUP_LINEAGE_1", "0.900", "MADEUP_COHORT_1"),):
'''),
        ('''    rows = []
    for site, gene, spanning, mutant in HOTSPOTS:
        row = dict.fromkeys(HOTSPOT_COLUMNS, "")
        row.update(sample=CASE, build="made-up reference", site=site, gene=gene, status="ok", spanning_reads=spanning,
                   mutant_reads=mutant, other_net_change_reads="0", low_base_quality_reads="1",
                   indel_in_codon_reads="0", more_than_one_change_reads="0", synonymous_change_reads="0")
        rows.append(row)
    write_table(multiome / f"{CASE}.hotspot_reads.tsv", HOTSPOT_COLUMNS, rows)
    write_table(multiome / f"{CASE}.populations.tsv", POPULATION_COLUMNS,
                [dict(zip(POPULATION_COLUMNS, (CASE, cell, lineage, share, low, high, "5200")))
                 for cell, lineage, share, low, high in POPULATIONS])
''',
         ''''''),
    ],
    "workflows/al_awgs.nf": [
        ('''                               'tool_pictures', 'flow_plots'].collect { name ->
''',
         '''                               'tool_pictures', 'tool_rows', 'tool_marrow', 'tool_lineages',
                               'tool_maps'].collect { name ->
'''),
        ('''    //     them (markers, signature readings, predicted expression, the
    //     single-read check of its hotspot sites, the marrow populations).
    //     Where the add-on was given only the reads outside the targets, the
    //     table of what was left out comes with them, and the check of the
    //     hotspot sites does not: their reads were not given to the tool.
''',
         '''    //     them (markers, signature readings, predicted expression) and its
    //     file of figures, the one source of the pictures and of the marrow
    //     panel. Nothing on mutations is taken from this tool. Where it was
    //     given only the reads outside the targets, the table of what was
    //     left out comes with them.
'''),
        ('''            methylation_hotspot_reads : multiome_files.filter { meta, _files -> !readsOutsideTargets(meta) }
                                          .map { meta, files -> tuple(meta, filesEnding(files, '.hotspot_reads.tsv')) },
''',
         ''''''),
        ('''            methylation_populations : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.populations.tsv')) },
''',
         '''            methylation_figures     : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.figures.json')) },
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "report: pictures from the file of figures", ".report: pictures from the file of figures.bak", EDITS))
