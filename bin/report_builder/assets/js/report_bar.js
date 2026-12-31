/* report_bar.js
 *
 * The filters above the tables of the tabs Genes and Variants. Their controls come from
 * the manifest (assets/report_filter_bar.tsv, read by filter_bar.py), and so do the
 * virtual panels and the uses of the genes (panel_virtual_panels.tsv). One state serves
 * both tabs. Nothing here names a gene, a panel or a column.
 *
 * A filter chooses what is in view and changes no finding. A row whose cell says nothing a
 * filter can judge is kept, and counted; what is hidden is counted as well, and an included
 * finding stays in the final report when a filter hides it.
 *
 * The first half works without a page, for the tests. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) { module.exports = factory(require("./report_engine.js")); }
  else { root.ReportBar = factory(root.ReportEngine); }
})(typeof self !== "undefined" ? self : this, function (E) {
  "use strict";

  var JOIN = ";", NONE = "none", ABSENT = ".";

  /* ---------------------------------------------------------------- the state */

  function startOf(c) {
    if (c.kind === "panels") { return { on: [], all: false }; }
    if (c.kind === "uses") { return null; }
    if (c.kind === "text") { return ""; }
    return c.start;
  }
  function start(bar) {
    var out = {};
    bar.forEach(function (c) { out[c.name] = startOf(c); });
    return out;
  }
  /* The state a report opens with where the sample sheet names a disease group: the start,
   * with the button of that virtual panel chosen. `group` is the entry of the manifest. */
  function opening(bar, group) {
    var out = start(bar);
    if (group && group.control) { out[group.control] = { on: [group.name], all: false }; }
    return out;
  }
  /* The same state with no virtual panel chosen: what the panels alone leave out is the
   * difference of the two. */
  function withoutPanels(bar, state) {
    var out = JSON.parse(JSON.stringify(state));
    bar.forEach(function (c) { if (c.kind === "panels") { out[c.name] = startOf(c); } });
    return out;
  }
  function panelsOn(bar, state) { return bar.some(function (c) { return c.kind === "panels" && state[c.name].on.length > 0; }); }
  function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

  /* The state of a saved selection: what the controls of this report do not know is
   * passed over. */
  function take(bar, groups, saved) {
    var out = start(bar);
    bar.forEach(function (c) {
      var v = (saved || {})[c.name];
      if (v === undefined || v === null && c.kind !== "least" && c.kind !== "most") { return; }
      if (c.kind === "panels") {
        out[c.name] = { on: groups.groups.map(function (g) { return g.name; }).filter(function (n) { return (v.on || []).indexOf(n) >= 0; }), all: !!v.all };
      } else if (c.kind === "uses") { if (c.options.some(function (o) { return o.label === v; })) { out[c.name] = v; } }
      else if (c.kind === "choice") { if (c.options[v]) { out[c.name] = v; } }
      else if (c.kind === "text") { out[c.name] = String(v); }
      else if (c.kind === "hide" || c.kind === "only") { out[c.name] = !!v; }
      else if (v === null || isFinite(Number(v))) { out[c.name] = v === null ? null : Number(v); }
    });
    return out;
  }

  /* The filters that differ from the start, in words, for the final report. */
  function said(bar, state) {
    var out = [];
    bar.forEach(function (c) {
      var v = state[c.name], name = c.label || c.line;
      if (same(v, startOf(c)) || (c.kind === "panels" && !v.on.length)) { return; }
      if (c.kind === "panels") { out.push(name + ": " + v.on.join(", ") + (v.on.length > 1 ? " (" + c.options[v.all ? 1 : 0].label + ")" : "")); }
      else if (c.kind === "hide" || c.kind === "only") { out.push(v ? c.label : c.label + ": off"); }
      else if (c.kind === "least" || c.kind === "most") {
        var named = c.options.filter(function (o) { return o.value === v; })[0];
        out.push(name + ": " + (named ? named.label : v));
      } else if (c.kind === "choice") { out.push(name + ": " + c.options[v].label); }
      else { out.push(name + ": " + v); }
    });
    return out;
  }

  /* ----------------------------------------------------------- what is in view */

  /* The columns of a table its filters read. */
  function columns(bar, table) {
    var out = [];
    bar.forEach(function (c) { (c.reads[table] || []).forEach(function (n) { if (out.indexOf(n) < 0) { out.push(n); } }); });
    return out;
  }

  /* Whether a gene meets the filters of the genes: every one of them. `name` alone, for a
   * gene that is no entry of the panel, meets a text and nothing else. */
  function geneTest(bar, state, groups) {
    var held = Object.create(null), panels = null, uses = null, text = "";
    groups.genes.forEach(function (g) { held[g.gene] = g; });
    bar.forEach(function (c) {
      var v = state[c.name];
      if (c.kind === "panels" && v.on.length) { panels = { all: v.all, on: v.on.map(function (n) { return groups.groups.map(function (g) { return g.name; }).indexOf(n); }) }; }
      if (c.kind === "uses" && v !== null) {
        var wanted = c.options.filter(function (o) { return o.label === v; })[0].uses;
        uses = wanted.map(function (n) { return groups.uses.map(function (u) { return u.name; }).indexOf(n); });
      }
      if (c.kind === "text") { text = v.trim().toLowerCase(); }
    });
    function meets(name) {
      var g = held[name];
      if ((panels || uses) && !g) { return false; }
      if (panels && !(panels.all ? panels.on.every(function (i) { return g.groups.indexOf(i) >= 0; }) : panels.on.some(function (i) { return g.groups.indexOf(i) >= 0; }))) { return false; }
      if (uses && !uses.some(function (i) { return g.uses.indexOf(i) >= 0; })) { return false; }
      return !text || name.toLowerCase().indexOf(text) >= 0;
    }
    meets.active = !!(panels || uses || text);
    return meets;
  }

  /* true, false, or null where the cells say nothing the filter can judge. */
  function judge(c, v, get, columnsOf, isWord) {
    var text = get(columnsOf[0]), n;
    if (c.kind === "least") {
      if (v === null || v <= 0) { return true; }
      n = isWord(text) ? NaN : E.toNumber(text);
      if (isNaN(n)) { return null; }
      if (n >= v) { return true; }
      var more = columnsOf[1] === undefined ? 0 : E.toNumber(get(columnsOf[1]));
      return more > 0 && n + more >= v ? null : false;
    }
    if (c.kind === "most") {
      if (v === null || text === ABSENT) { return true; }
      n = isWord(text) ? NaN : E.toNumber(text);
      return isNaN(n) ? null : n <= v;
    }
    /* "none" is an answer; every other word of the report for no value is not one. */
    function unsaid(cell) { return isWord(cell) && cell !== NONE; }
    if (c.kind === "hide") { return !v || (unsaid(text) ? null : text !== c.options[0].value); }
    if (c.kind === "only") { return !v || text === c.options[0].value || (unsaid(text) ? null : false); }
    var filters = c.options[v].filters, out = true;
    Object.keys(filters).forEach(function (name) {
      var cell = get(name);
      if (unsaid(cell)) { if (out) { out = null; } } else if (!E.cellPasses(filters[name], cell)) { out = false; }
    });
    return out;
  }

  /* The test of the rows of one table: test(get, genes) gives "in", "unknown" (in view,
   * and a filter could not judge it), "out", or "no gene" (left out because none of its
   * genes is on the panel). `genes` are its entries of the panel, `named` other names. */
  function rowTest(bar, state, groups, table, isWord) {
    var active = bar.filter(function (c) { return c.reads[table]; }), meets = geneTest(bar, state, groups);
    function test(get, genes, named) {
      var unknown = false;
      if (meets.active && !genes.some(meets) && !(named || []).some(meets)) { return genes.length ? "out" : "no gene"; }
      for (var i = 0; i < active.length; i++) {
        var says = judge(active[i], state[active[i].name], get, active[i].reads[table], isWord);
        if (says === false) { return "out"; }
        if (says === null) { unknown = true; }
      }
      return unknown ? "unknown" : "in";
    }
    test.genes = meets;
    return test;
  }

  function entriesOf(cell) { return cell === NONE || cell === "" ? [] : cell.split(JOIN); }

  /* ------------------------------------------------------------- on the page */

  /* The bar drawn into `node`. `ctx`: el, words, thousands, groups, state(), set(state),
   * clear() and atStart() for all filters, those of the tables among them; group, the
   * disease group the report opened on, or null: its line stands beside the buttons and
   * counts what lies outside the panels chosen.
   * Gives say(counts), which writes the line of the numbers and marks the buttons. */
  function draw(node, bar, ctx) {
    var el = ctx.el, lines = [], at = Object.create(null), marks = [];
    function put(name, value) { var next = JSON.parse(JSON.stringify(ctx.state())); next[name] = value; ctx.set(next); }
    function chip(c, text, title, on, press, n) {
      var button = el("button", { type: "button", class: "cr-chip", "data-value": text, title: title || null, "aria-pressed": "false", onclick: press },
        n === undefined ? [text] : [text, " ", el("span", { class: "cr-chip-n", text: String(n) })]);
      marks.push(function (state) { button.setAttribute("aria-pressed", on(state[c.name]) ? "true" : "false"); });
      return button;
    }
    function countOf(test) { return ctx.groups.genes.filter(test).length; }
    function several(c, nodes) { return el("span", { class: "cr-chips", role: "group", "aria-label": c.label || c.line, "data-filter": c.name, title: c.about }, nodes); }
    /* What the disease group of the sample sheet does to the view, and the way out of it. */
    var beside = null;
    function groupLine(c) {
      var line = el("span", { class: "cr-bar-group", role: "status", "data-disease-group": ctx.group.name }), w = ctx.words;
      function link(act, text, press) { return el("button", { type: "button", class: "cr-link", "data-act": act, text: text, onclick: press }); }
      beside = function (counts) {
        var v = ctx.state()[c.name], here = v.on.indexOf(ctx.group.name) >= 0;
        while (line.firstChild) { line.removeChild(line.firstChild); }
        line.appendChild(el("span", { text: ctx.fill(here ? w.group_opened : w.group_named, { group: ctx.group.name }) }));
        if (v.on.length && counts && counts.outside !== undefined) {
          line.appendChild(el("strong", { "data-count": "outside", "data-n": String(counts.outside), text: counts.outside ? ctx.fill(w.group_outside, { n: ctx.thousands(counts.outside) }) : w.group_none_outside }));
        }
        if (v.on.length) { line.appendChild(link("group-all", w.group_show_all, function () { put(c.name, startOf(c)); })); }
        if (!here || v.on.length > 1) { line.appendChild(link("group-only", ctx.fill(w.group_show_it, { group: ctx.group.name }), function () { put(c.name, { on: [ctx.group.name], all: false }); })); }
      };
      return line;
    }
    function control(c) {
      var head = c.label ? [el("span", { class: "cr-chips-label", text: c.label })] : [];
      if (c.kind === "panels") {
        return [several(c, ctx.groups.groups.map(function (g, i) {
          return chip(c, g.name, g.note, function (v) { return v.on.indexOf(g.name) >= 0; }, function () {
            var v = ctx.state()[c.name], on = ctx.groups.groups.map(function (x) { return x.name; }).filter(function (n) { return (v.on.indexOf(n) >= 0) !== (n === g.name); });
            put(c.name, { on: on, all: v.all });
          }, countOf(function (x) { return x.groups.indexOf(i) >= 0; }));
        })), el("span", { class: "cr-chips", role: "group", "aria-label": c.line, "data-filter": c.name + "-all" }, c.options.map(function (o) {
          return chip(c, o.label, null, function (v) { return v.all === o.all; }, function () { put(c.name, { on: ctx.state()[c.name].on, all: o.all }); });
        }))].concat(ctx.group && ctx.group.control === c.name ? [groupLine(c)] : []);
      }
      if (c.kind === "uses") {
        var names = ctx.groups.uses.map(function (u) { return u.name; });
        return [several(c, c.options.map(function (o) {
          var of = o.uses.map(function (u) { return names.indexOf(u); });
          return chip(c, o.label, o.uses.map(function (u, i) { return u + ": " + ctx.groups.uses[of[i]].note; }).join("; "), function (v) { return v === o.label; },
            function () { put(c.name, ctx.state()[c.name] === o.label ? null : o.label); }, countOf(function (x) { return of.some(function (i) { return x.uses.indexOf(i) >= 0; }); }));
        }))];
      }
      if (c.kind === "hide" || c.kind === "only") {
        return [several(c, [chip(c, c.label, c.about, function (v) { return v; }, function () { put(c.name, !ctx.state()[c.name]); })])];
      }
      if (c.kind === "text") {
        var text = el("input", { type: "search", class: "cr-search", "data-filter": c.name, placeholder: c.label, "aria-label": c.label, title: c.about, autocomplete: "off" });
        text.addEventListener("input", function () { put(c.name, text.value); });
        marks.push(function (state) { if (text !== document.activeElement || state[c.name] === "") { text.value = state[c.name]; } });
        return [text];
      }
      var nodes = c.options.map(function (o, i) {
        var value = c.kind === "choice" ? i : o.value;
        return chip(c, o.label, null, function (v) { return v === value; }, function () { put(c.name, value); });
      });
      if (c.box) {
        var box = el("input", { type: "number", min: "0", step: "1", class: "cr-number", "data-filter-box": c.name, "aria-label": c.label, title: c.about });
        box.addEventListener("input", function () { if (box.value !== "" && isFinite(Number(box.value))) { put(c.name, Number(box.value)); } });
        marks.push(function (state) { if (box !== document.activeElement) { box.value = state[c.name] === null ? "" : String(state[c.name]); } });
        nodes.push(box);
      }
      return [several(c, head.concat(nodes))];
    }
    bar.forEach(function (c) {
      if (!at[c.line]) { at[c.line] = { name: c.line, nodes: [] }; lines.push(at[c.line]); }
      at[c.line].nodes = at[c.line].nodes.concat(control(c));
    });
    var count = el("span", { class: "cr-bar-count", role: "status" }), off = el("button", { type: "button", class: "cr-link", "data-act": "filters-clear", text: ctx.words.clear_all_filters, onclick: function () { ctx.clear(); } });
    /* The last line says what is in view, and gives it back. */
    lines[lines.length - 1].nodes = [count, off].concat(lines[lines.length - 1].nodes);
    node.appendChild(el("div", { class: "cr-bar" }, lines.map(function (l) {
      return el("div", { class: "cr-bar-line" }, [el("span", { class: "cr-bar-name", text: l.name }), el("div", { class: "cr-bar-set" }, l.nodes)]);
    })));
    /* counts: {shown: [[n, of, words]], hidden, unknown, no_gene, included, outside} */
    return function (counts) {
      var state = ctx.state(), w = ctx.words, fill = ctx.fill, n = ctx.thousands;
      marks.forEach(function (m) { m(state); });
      if (beside) { beside(counts); }
      off.disabled = ctx.atStart();
      while (count.firstChild) { count.removeChild(count.firstChild); }
      if (!counts) { return; }
      count.appendChild(el("strong", { "data-count": "shown", text: counts.shown.map(function (x) { return fill(w.n_of_n, { n: n(x[0]), of: n(x[1]), what: x[2] }); }).join(", ") }));
      [["hidden", w.filters_hide], ["no_gene", w.filters_no_gene], ["unknown", w.filters_unknown], ["included", w.filters_included]].forEach(function (x) {
        if (counts[x[0]]) { count.appendChild(el("span", { class: x[0] === "included" ? "cr-bar-warn" : "", "data-count": x[0], "data-n": String(counts[x[0]]), text: fill(x[1], { n: n(counts[x[0]]) }) })); }
      });
    };
  }

  return { start: start, opening: opening, withoutPanels: withoutPanels, panelsOn: panelsOn, same: same, take: take, said: said, columns: columns, geneTest: geneTest, rowTest: rowTest, entriesOf: entriesOf, draw: draw };
});
