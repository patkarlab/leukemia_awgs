#!/usr/bin/env python3
"""
Report: the page's side of the bar of filters, one line for a variant, the tablets of the
outside services. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/assets/js/report_engine.js": [
        ('''  function finalReport(tables, specs, selection, views, chosen, final) {
''',
         '''  function finalReport(tables, specs, selection, views, chosen, final, bar) {
    bar = bar || (selection.choices || {}).filter_bar;
'''),
        ('''    return { choices: choices, sections: sections, missing: missing, changed: changed, not_chosen: notChosen,
             filters: filters, case_interpretation: selection.caseInterpretation.trim() === "" ? "" : selection.caseInterpretation, signed: selection.signedText() };
''',
         r'''    return { choices: choices, sections: sections, missing: missing, changed: changed, not_chosen: notChosen, bar: bar ? (bar.said || []).map(String) : [],
             filters: filters, case_interpretation: selection.caseInterpretation.trim() === "" ? "" : selection.caseInterpretation, signed: selection.signedText() };
  }

  /* The tablets of a cell (service_tablets.py) in words: [{id, level, said, title}]. The
   * page and the final report write the same. */
  function tabletsOf(cell, tablets, words) {
    var of = Object.create(null);
    ((tablets || {}).tablets || []).forEach(function (t) { of[t.id] = t; });
    return JSON.parse(cell).map(function (t) {
      var known = of[t[0]] || { label: t[0], kind: "", about: "" }, level = t[2];
      var said = level === "none" ? "\u2013" : level === "not asked" ? words.tablet_not_asked : level === "failed" ? words.tablet_failed : t[1];
      return { id: t[0], level: level, said: known.kind === "flag" && level === "strong" ? known.label : known.label + " " + said,
        title: known.label + ": " + (level === "none" ? words.tablet_no_record : said) + (t[3] ? ". " + t[3] : "") + (known.about ? "\n" + known.about : "") };
    });
'''),
        ('''    toNumber: toNumber,
''',
         '''    toNumber: toNumber,
    tabletsOf: tabletsOf,
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''  var ROW = 30;          // the height of a row in px, as in report.css
''',
         '''  var ROW = 30;          // the height of a row in px, as in report.css
  var TABLET_LINE = 24, TABLETS_LEAST = 300;   // a row of tablets, and the least room for them, in px
'''),
        ('''  function storageKey() { return "case-report-selection:" + manifest.case; }

''',
         '''  function storageKey() { return "case-report-selection:" + manifest.case; }

  /* The filters above the tables of two tabs (report_bar.js): one state for both. A table
   * they read is worked out again when it is next in view. */
  var ReportBar = window.ReportBar, bar = null, barState = null, barsDrawn = [];
  function setBar(state) {
    barState = state;
    remember();
    Object.keys(frames).forEach(function (id) {
      var f = frames[id];
      if (!f.barred) { return; }
      if (f.root.offsetParent) { f.refresh(); } else { f.stale = true; }
    });
    if (panels) { panels.filtered(); }
    barCounts();
  }
  /* "Clear all filters" takes the detailed filters of the tables away as well; the order
   * of their rows stays. */
  function detailedStart(id) { return JSON.stringify(E.startingState(specs[id]).filters || {}); }
  function barredFrames() { return Object.keys(frames).filter(function (id) { return frames[id].barred; }); }
  function clearBar() {
    barredFrames().forEach(function (id) {
      var f = frames[id];
      if (JSON.stringify(f.state.filters || {}) === detailedStart(id)) { return; }
      f.state = Object.assign({}, f.state, { filters: E.startingState(f.spec).filters });
      clearBoxes(f);
    });
    setBar(ReportBar.start(bar));
  }
  function barAtStart() {
    return ReportBar.same(barState, ReportBar.start(bar)) && barredFrames().every(function (id) { return JSON.stringify(frames[id].state.filters || {}) === detailedStart(id); });
  }
  function takeBar(saved) { if (bar) { barState = ReportBar.take(bar, manifest.gene_groups, (saved || {}).state); } }
  function drawBars(node) {
    Array.prototype.forEach.call(node.querySelectorAll('.cr-panel[data-panel="filters"]'), function (place) {
      if (!bar || place.firstChild) { return; }
      barsDrawn.push({ place: place, say: ReportBar.draw(place, bar, { el: el, words: manifest.labels, thousands: thousands, fill: filled, groups: manifest.gene_groups,
        state: function () { return barState; }, set: setBar, clear: clearBar, atStart: barAtStart }) });
    });
    barCounts();
  }
  function barCounts() {
    barsDrawn.forEach(function (b) {
      if (!b.place.offsetParent) { return; }
      var table = b.place.closest(".cr-part").querySelector(".rt[data-table]"), frame = table ? frames[table.getAttribute("data-table")] : null, words = manifest.labels;
      b.say(frame ? (frame.ready ? { shown: [[frame.rows.length, frame.table.rows, words.small_variants]], hidden: frame.barredN.hidden, unknown: frame.barredN.unknown, no_gene: frame.barredN.no_gene, included: frame.barredN.included } : null)
        : panels ? panels.barCounts() : null);
    });
  }

'''),
        ('''      out[id] = { key: key, start: spec.choice.start, lines: lines };
    });
    return out;
  }

''',
         '''      out[id] = { key: key, start: spec.choice.start, lines: lines };
    });
    return out;
  }

  function withBar(choices) {
    if (bar) { choices.filter_bar = { state: barState, said: ReportBar.said(bar, barState) }; }
    return choices;
  }

'''),
        ('''             choices: { views: views(), chosen: chosenRecord() } };
''',
         '''             choices: withBar({ views: views(), chosen: chosenRecord() }) };
'''),
        ('''    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });
    if (panels) { panels.changed(); }
''',
         '''    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });
    if (panels) { panels.changed(); }
    barCounts();
'''),
        ('''        takeChosen((selection.choices || {}).chosen);
''',
         '''        takeChosen((selection.choices || {}).chosen);
        takeBar((selection.choices || {}).filter_bar);
'''),
        ('''    reset.disabled = E.sameState(this.state, E.startingState(this.spec));
  };

''',
         '''    reset.disabled = E.sameState(this.state, E.startingState(this.spec));
  };

  /* A column of tablets takes the room the others leave, and its lines as many rows of
   * tablets as that room asks for. */
  function isTablets(name) { return !!manifest.tablets && manifest.tablets.column === name; }
  Frame.prototype.fitTablets = function (room) {
    var self = this, out = {}, others = 0, at = "";
    this.state.shown.forEach(function (n) {
      if (isTablets(n)) { at = n; return; }
      var cells = self.table.has(n) ? self.table.column(n) : null, longest = 0;
      for (var r = 0; cells && r < Math.min(200, self.rows.length); r++) { longest = Math.max(longest, shownAs(self.form.styles, n, cells.cell(self.rows[r])).replace(SEQUENCE, "").length); }
      out[n] = Math.min(230, Math.max(Math.round(self.label(n).length * 8.4 + 50), longest * 8 + 18));
      others += out[n];
    });
    out[at] = Math.max(TABLETS_LEAST, room - others);
    this.fitted = out;
  };
  Frame.prototype.rowHeight = function () {
    var name = this.state.shown.filter(isTablets)[0], longest = 0;
    if (!name || !this.table.has(name)) { return ROW; }
    var cells = this.table.column(name), room = this.width(name) - 20;
    for (var i = 0; i < Math.min(200, this.rows.length); i++) {
      var line = 1, x = 0;
      tabletsOf(cells.cell(this.rows[i])).forEach(function (t) { var w = t.said.length * 6.9 + 20; if (x + w > room) { line++; x = 0; } x += w; });
      longest = Math.max(longest, line);
    }
    return Math.max(ROW, longest * TABLET_LINE + 8);
  };

'''),
        ('''    if (room < 200 || !shown.length) { return; }
''',
         '''    if (room < 200 || !shown.length) { return; }
    if (shown.some(isTablets)) { this.fitTablets(room); return; }
'''),
        ('''      return el("td", { title: text }, [el("a", { href: manifest.published + pathOf(text), target: "_blank", rel: "noopener", text: text })]);
    }
''',
         '''      return el("td", { title: text }, [el("a", { href: manifest.published + pathOf(text), target: "_blank", rel: "noopener", text: text })]);
    }
    if (isTablets(name)) { return el("td", { class: "vb-tablets" }, [tabletsNode(text)]); }
'''),
        ('''      return el("td", { title: said, text: said });
''',
         '''      /* beside tablets there is no room for the name of the sequence: it stands in the title */
      return el("td", { title: said, text: this.state.shown.some(isTablets) ? said.replace(SEQUENCE, "") : said });
'''),
        ('''    var view = this.scroll.clientHeight || 600;
    var first = Math.max(0, Math.floor(this.scroll.scrollTop / ROW) - SPARE);
    var last = Math.min(total, first + Math.ceil(view / ROW) + 2 * SPARE);
''',
         '''    var view = this.scroll.clientHeight || 600, high = this.rowHeight();
    var first = Math.max(0, Math.floor(this.scroll.scrollTop / high) - SPARE);
    var last = Math.min(total, first + Math.ceil(view / high) + 2 * SPARE);
'''),
        ('''    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + first * ROW + "px" }, [el("td", { colspan: shown.length + fixed })]));
''',
         '''    this.body.style.setProperty("--cr-row", high + "px");
    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + first * high + "px" }, [el("td", { colspan: shown.length + fixed })]));
'''),
        ('''    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + (total - last) * ROW + "px" }, [el("td", { colspan: shown.length + fixed })]));
''',
         '''    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + (total - last) * high + "px" }, [el("td", { colspan: shown.length + fixed })]));
'''),
        ('''      self.scroll.scrollTop = Math.max(0, (at - 3) * ROW);
''',
         '''      self.scroll.scrollTop = Math.max(0, (at - 3) * self.rowHeight());
'''),
        ('''  /* The form follows the variant browser of nf-core-tspipe: a panel of
   * filters, a menu of sorts, one card per row and, beside the cards, the
   * row that is opened. A row has one of three states: included, excluded
   * with a reason, neither. What a card shows, its marks, the links and
   * the buttons of an opened row and every word of the form are in the
   * manifest, from the asset tables; nothing here names a column.
''',
         '''  /* The table of the small variants, one line for each: include and exclude, the gene,
   * the change with its consequence, the measures of the asset table, and what the outside
   * services say as tablets. A click on a heading sorts, a click on a line opens the whole
   * record. What a line shows, its marks, the links and the buttons of an opened row and
   * every word of the form are in the manifest, from the asset tables; nothing here names
   * a column.
'''),
        ('''   * Only the cards in view are in the page. As cards, a table of some
   * hundred thousand rows is taller than a browser scrolls: beyond SPACE
   * the frame keeps its own place among the cards (offset) and moves the
   * bar in proportion, so that the wheel and the keys still move card by
   * card and the bar still reaches the last row. */
  var CARD = 100;        // the height of a card in px, as in report.css
  var CARD_SPARE = 4;    // cards drawn above and below what is in view
''',
         '''   * A table of up to FLOW rows is in the page whole, each line as tall as its tablets
   * need. Of a longer one only the lines in view are, all of one height: beyond SPACE the
   * frame keeps its own place among the lines (offset) and moves the bar in proportion, so
   * that the wheel and the keys still move line by line and the bar still reaches the last
   * row. */
  var LINE = 54;         // the height of a line in px, as in report.css
  var LINE_SPARE = 6;    // lines drawn above and below what is in view
  var FLOW = 600;        // up to so many rows every line is in the page, as tall as it needs
'''),
        ('''  /* The list of cards and the opened row fill the window from where the list
   * begins to its lower edge. On a window no wider than NARROW (report.css
   * uses the same number) the opened row stands under the cards and takes
   * more than half of that height. */
  var NARROW = 1340;     // px
''',
         '''  /* The list and the opened row fill the window from where the list begins to
   * its lower edge. On a window no wider than NARROW (report.css uses the same
   * number) the opened row stands under the list and takes more than half of
   * that height. */
  var NARROW = 1900;     // px
'''),
        ('''  var ENTRY = ";", FIELD = "|", FLAG = "+";
''',
         r'''  var ENTRY = ";", FIELD = "|", FLAG = "+";
  /* The name of a sequence before its change: it stands in the opened record. */
  var SEQUENCE = /^[^\s:]+:(?=[cgnp]\.)/;
'''),
        ('''   * for no value. */
  function stated(text) { return !isWord(text); }
''',
         '''   * for no value, nor such a word with its reason after a colon. */
  function unsaid(text) { return isWord(text) || (/^[^:]+: /.test(text) && isWord(text.slice(0, text.indexOf(":")))); }
  function stated(text) { return !unsaid(text); }
'''),
        ('''      title: mark.about || null, text: filled(mark.label, cellsOf(mark.columns, get)) });
''',
         r'''      title: mark.about || null, text: filled(mark.label, cellsOf(mark.columns, get)) });
  }

  /* A measure of a line in words. {A+B} is the sum of two cells; a measure none of whose
   * cells states anything reads as its first cell stands. */
  function measureText(m, get) {
    if (!m.columns.some(function (n) { return stated(get(n)); })) { return get(m.columns[0]); }
    return m.wording.replace(/\{([^{}]+)\}/g, function (_all, name) {
      var numbers = name.split("+").map(function (n) { return E.toNumber(get(n)); });
      return name.indexOf("+") < 0 ? get(name) : numbers.some(isNaN) ? get(name.split("+")[0]) : String(numbers.reduce(function (a, b) { return a + b; }, 0));
    });
  }

  /* What the outside services say of a variant, as small coloured words
   * (service_tablets.py). The words carry the meaning, the colour repeats it: a service
   * without a record has a dash, one that was not asked or failed says so. */
  function tabletsOf(cell) { return stated(cell) ? E.tabletsOf(cell, manifest.tablets, manifest.labels) : []; }
  function tabletsNode(cell) {
    return el("span", { class: "tb-set" }, tabletsOf(cell).map(function (t) {
      return el("span", { class: "tb tb-" + t.level.replace(/ /g, "-"), "data-tablet": t.id, "data-level": t.level, title: t.title, text: t.said });
    }).reduce(function (out, n) { return out.concat(out.length ? [" ", n] : [n]); }, []));
'''),
        ('''    var self = this, labels = this.labels;
    this.viewForm.browser = this.browser;
''',
         '''    var self = this;
    this.viewForm.browser = this.browser;
    this.barred = !!bar && ReportBar.columns(bar, this.spec.id).length > 0;   // the filters above two tabs read this table
    this.includedFirst = 0;
'''),
        ('''    this.cards = el("table", { class: "vb-cards" }, [
      el("colgroup", {}, [el("col", { class: "vb-col-state" }), el("col"), el("col", { class: "vb-col-side" })]), this.body]);
''',
         '''    this.headRow = null;
    this.heads = el("tr");
    this.headline = el("table", { class: "vb-cards vb-headline" }, [this.widths(), el("thead", {}, [this.heads])]);
    this.cards = el("table", { class: "vb-cards" }, [this.widths(), this.body]);
'''),
        ('''    this.scroll = el("div", { class: "rt-scroll vb-scroll", tabindex: "0" }, [this.space]);
''',
         '''    this.scroll = el("div", { class: "rt-scroll vb-scroll", tabindex: "0" }, [this.headline, this.space]);
'''),
        ('''    this.sortMenu = el("select", { class: "form-select form-select-sm vb-sort", "data-act": "sort", "aria-label": labels.sort_by,
      onchange: function () {
        self.state.sort = JSON.parse(JSON.stringify(self.browser.sorts[Number(self.sortMenu.value)].sort));
        self.refresh();
''',
         '''    this.filters = controlPanel(this, this.form, this.labels);
    this.filters.hidden = true;
    this.moreButton = el("button", { type: "button", class: "cr-link vb-more", "data-act": "more-filters", "aria-expanded": "false", text: manifest.labels.more_filters,
      onclick: function () {
        self.filters.hidden = !self.filters.hidden;
        self.moreButton.setAttribute("aria-expanded", self.filters.hidden ? "false" : "true");
        self.draw();
'''),
        ('''    this.browser.sorts.forEach(function (s, i) { self.sortMenu.appendChild(el("option", { value: String(i), text: s.label })); });
    this.otherSort = el("option", { value: "-1", text: labels.custom, hidden: "hidden" });
    this.sortMenu.appendChild(this.otherSort);
    this.filters = controlPanel(this, this.form, labels);
''',
         ''''''),
        ('''    var bar = el("div", { class: "cr-line" }, [
      this.counter, this.leftOut, this.excludedCount,
      el("label", { class: "vb-sort-label" }, [el("span", { class: "text-muted", text: labels.sort_by }), this.sortMenu]),
''',
         '''    var line = el("div", { class: "cr-line" }, [
      this.moreButton, this.counter, this.leftOut, this.excludedCount,
'''),
        ('''      el("div", { class: "vb-main" }, [bar, this.message, this.split])]));
''',
         '''      el("div", { class: "vb-main" }, [line, this.message, this.split])]));
'''),
        ('''    if (section) { section.addEventListener("toggle", function () { self.draw(); }, true); }
''',
         r'''    if (section) { section.addEventListener("toggle", function () { self.draw(); }, true); }
  };

  /* The widths of the columns of a line, the same above and in the list. */
  BrowserFrame.prototype.widths = function () {
    return el("colgroup", {}, ["state", "gene", "change"].concat(this.browser.card.measures.map(function () { return "measure"; }), this.browser.tablets ? ["tablets"] : [])
      .map(function (name) { return el("col", { class: "vb-col-" + name }); }));
  };

  /* What a click on each heading sorts by. */
  BrowserFrame.prototype.headings = function () {
    var card = this.browser.card, words = manifest.labels;
    return [{ name: "include", text: words.include }, { name: "gene", text: words.gene, columns: [card.title] }, { name: "change", text: words.change, columns: card.main }]
      .concat(card.measures.map(function (m, i) { return { name: "measure-" + (i + 1), text: m.heading, columns: [m.columns[0]], down: true }; }),
        this.browser.tablets ? [{ name: "tablets", text: words.services_say, columns: [this.browser.tablets.sort], down: true }] : []);
  };

  BrowserFrame.prototype.drawHeadings = function () {
    var self = this, sort = this.state.sort[0], first = this.includedFirst;
    clear(this.heads);
    this.headings().forEach(function (h) {
      var way = h.columns ? (!first && sort && sort.column === h.columns[0] ? sort.dir === "desc" ? -1 : 1 : 0) : first;
      self.heads.appendChild(el("th", { scope: "col", "data-heading": h.name, "aria-sort": way > 0 ? "ascending" : way < 0 ? "descending" : "none" }, [
        el("button", { type: "button", class: "cr-sort", "data-act": "sort", onclick: function () { self.sortBy(h, way); } }, [h.text, el("span", { class: "cr-sort-way", "aria-hidden": "true", text: way > 0 ? " \u25b2" : way < 0 ? " \u25bc" : "" })])]));
    });
  };

  /* A click on a heading: sorted by it, and the other way round at the next click. The
   * included rows can stand first or last; that is no part of the view of the table. */
  BrowserFrame.prototype.sortBy = function (h, way) {
    if (!h.columns) { this.includedFirst = way < 0 ? 1 : -1; this.refresh(); return; }
    var dir = way === 0 ? (h.down ? "desc" : "asc") : way < 0 ? "asc" : "desc", start = E.startingState(this.spec).sort;
    this.includedFirst = 0;
    this.state.sort = dir === "desc" && start.length && start[0].column === h.columns[0] && start[0].dir === "desc" ? start
      : h.columns.map(function (c) { return { column: c, dir: dir }; });
    this.refresh();
'''),
        ('''    var names = E.columnsNeeded(this.state).concat(this.spec.key, this.spec.final_columns, this.browser.columns);
''',
         '''    var names = E.columnsNeeded(this.state).concat(this.spec.key, this.spec.final_columns, this.browser.columns,
      this.barred ? ReportBar.columns(bar, this.spec.id) : [], this.barred && this.browser.entries ? [this.browser.entries] : []);
'''),
        ('''  BrowserFrame.prototype.refresh = function () {
    var self = this, state = this.state;
''',
         '''  BrowserFrame.prototype.refresh = function () {
    var self = this, state = this.state;
    this.stale = false;
'''),
        ('''      if (problem) { self.fail(problem); return; }
      self.rows = E.evaluate(self.table, self.effective(state));
''',
         '''      if (problem) { self.fail(problem); return; }
      self.rows = self.inView(E.evaluate(self.table, self.effective(state)));
'''),
        ('''      fillTicks(self);
      showControls(self, E.readControls(self.viewForm.controls, state.filters));
''',
         '''      fillTicks(self);
      showControls(self, E.readControls(self.viewForm.controls, state.filters));
      self.drawHeadings();
'''),
        ('''      self.at = 0;
      self.scroll.scrollTop = 0;
      self.draw();
    });
  };

''',
         '''      self.at = 0;
      self.scroll.scrollTop = 0;
      self.draw();
      if (self.barred) { barCounts(); }
    });
  };

  /* The rows the filters above the tabs leave in view; what they hide, and the rows they
   * could not judge, are counted (barred_n). */
  BrowserFrame.prototype.inView = function (rows) {
    var self = this, id = this.spec.id, table = this.table, out = [], n = this.barredN = { hidden: 0, unknown: 0, no_gene: 0, included: 0 };
    if (this.barred) {
      var test = ReportBar.rowTest(bar, barState, manifest.gene_groups, id, unsaid), names = ReportBar.columns(bar, id), columns = {}, held = Object.create(null);
      names.concat([this.browser.entries, this.browser.card.title]).forEach(function (c) { columns[c] = table.column(c); });
      Array.prototype.forEach.call(rows, function (row) {
        var cell = columns[self.browser.entries].cell(row), genes = held[cell] || (held[cell] = ReportBar.entriesOf(cell));
        var says = test(function (c) { return columns[c].cell(row); }, genes, genes.length ? [] : [columns[self.browser.card.title].cell(row)]);
        if (says === "in" || says === "unknown") { out.push(row); if (says === "unknown") { n.unknown++; } } else { n[says === "out" ? "hidden" : "no_gene"]++; }
      });
      var there = Object.create(null);
      out.forEach(function (row) { there[row] = 1; });
      n.included = selection.keys(id).filter(function (key) { var row = table.rowOf(key); return row >= 0 && !there[row]; }).length;
      n.hidden = table.rows - out.length;
      rows = Uint32Array.from(out);
    }
    if (this.includedFirst) {
      var first = this.includedFirst, parts = [[], []];
      Array.prototype.forEach.call(rows, function (row) { parts[selection.has(id, table.key(row)) === (first < 0) ? 0 : 1].push(row); });
      rows = Uint32Array.from(parts[0].concat(parts[1]));
    }
    return rows;
  };

'''),
        ('''    var id = this.spec.id, named = E.namedSort(this.viewForm, this.state.sort);
''',
         '''    var id = this.spec.id;
'''),
        ('''    this.otherSort.hidden = named >= 0;
    this.sortMenu.value = String(named);
''',
         ''''''),
        ('''    var view = this.scroll.clientHeight || 600, full = this.rows.length * CARD;
''',
         '''    var view = (this.scroll.clientHeight || 600) - this.headline.offsetHeight, full = this.rows.length * LINE;
'''),
        ('''             scale: full > space && space > view ? (full - view) / (space - view) : 1 };
  };

  BrowserFrame.prototype.scrolled = function () {
''',
         '''             scale: full > space && space > view ? (full - view) / (space - view) : 1 };
  };

  /* Whether every line is in the page, as tall as it needs. */
  BrowserFrame.prototype.flows = function () { return this.rows.length <= FLOW; };

  BrowserFrame.prototype.scrolled = function () {
    if (this.flows()) { return; }
'''),
        ('''    if (g.scale === 1 || ev.ctrlKey) { return; }
''',
         '''    if (this.flows() || g.scale === 1 || ev.ctrlKey) { return; }
'''),
        ('''    var g = this.geometry(), page = Math.max(CARD, g.view - CARD);
    if (g.scale === 1 || ev.target !== this.scroll) { return; }
    var by = { ArrowDown: CARD, ArrowUp: -CARD, PageDown: page, PageUp: -page }[ev.key];
''',
         '''    var g = this.geometry(), page = Math.max(LINE, g.view - LINE);
    if (this.flows() || g.scale === 1 || ev.target !== this.scroll) { return; }
    var by = { ArrowDown: LINE, ArrowUp: -LINE, PageDown: page, PageUp: -page }[ev.key];
'''),
        ('''  /* Draws the cards that are in view, and no others. */
  BrowserFrame.prototype.draw = function () {
''',
         '''  /* Draws the lines: all of a short table, of a long one those in view. */
  BrowserFrame.prototype.draw = function () {
    if (this.stale) { this.refresh(); return; }
'''),
        ('''    var total = this.rows.length, g = this.geometry();
    this.space.style.height = (total ? g.space : CARD) + "px";
    var offset = Math.max(0, Math.min(this.offset, g.last));
    var first = Math.max(0, Math.floor(offset / CARD) - CARD_SPARE);
    var last = Math.min(total, Math.ceil((offset + g.view) / CARD) + CARD_SPARE);
    this.cards.style.top = (this.scroll.scrollTop + first * CARD - offset) + "px";
''',
         '''    var total = this.rows.length, flows = this.flows(), g = this.geometry(), first = 0, last = total, top = this.scroll.scrollTop;
    this.space.style.height = flows ? "" : g.space + "px";
    this.cards.classList.toggle("vb-fixed", !flows);
    if (!flows) {
      var offset = Math.max(0, Math.min(this.offset, g.last));
      first = Math.max(0, Math.floor(offset / LINE) - LINE_SPARE);
      last = Math.min(total, Math.ceil((offset + g.view) / LINE) + LINE_SPARE);
      this.cards.style.top = (top + first * LINE - offset) + "px";
    } else { this.cards.style.top = ""; }
'''),
        ('''    for (var i = first; i < last; i++) { this.body.appendChild(this.cardNode(this.rows[i])); }
    if (!total) { this.body.appendChild(el("tr", { class: "rt-none" }, [el("td", { colspan: "3", text: this.labels.none_shown })])); }
''',
         '''    for (var i = first; i < last; i++) { this.body.appendChild(this.lineNode(this.rows[i])); }
    if (!total) { this.body.appendChild(el("tr", { class: "rt-none" }, [el("td", { colspan: String(this.headings().length), text: this.labels.none_shown })])); }
    if (flows && this.scroll.scrollTop !== top) { this.scroll.scrollTop = top; }
'''),
        ('''  /* The change a card and an opened row are headed by: the first of the
''',
         '''  /* The change a line and an opened row are headed by: the first of the
'''),
        ('''  BrowserFrame.prototype.cardNode = function (row) {
    var self = this, id = this.spec.id, key = this.table.key(row), get = this.get(row);
    var browser = this.browser, card = browser.card, styles = this.form.styles, labels = this.labels;
''',
         '''  /* The cells of a line after the gene: the change with its consequence and the marks of
   * the line, the measures, the tablets. The tab of the genes draws the same. */
  BrowserFrame.prototype.lineCells = function (row, under) {
    var get = this.get(row), browser = this.browser, card = browser.card, styles = this.form.styles, main = this.mainText(get), l = card.locus;
    var locus = l.length ? get(l[0]) + ":" + get(l[1]) + " " + get(l[2]) + ">" + get(l[3]) : "";
    var said = [el("strong", { class: "vb-change", title: (main ? main + " " : "") + locus, text: main.replace(SEQUENCE, "") || locus })];
    if (card.subtitle && stated(get(card.subtitle))) { said.push(" ", el("span", { class: "vb-subtitle", text: shownAs(styles, card.subtitle, get(card.subtitle)) })); }
    browser.marks.forEach(function (mark) { if (mark.places.indexOf("line") >= 0 && meets(mark.test, get)) { said.push(" ", markNode(mark, get)); } });
    return [el("td", { class: "vb-what" }, said.concat(under ? [under] : []))].concat(card.measures.map(function (m) { return el("td", { class: "vb-measure", text: measureText(m, get) }); }),
      browser.tablets ? [el("td", { class: "vb-tablets" }, [tabletsNode(get(browser.tablets.column))])] : []);
  };

  BrowserFrame.prototype.lineNode = function (row) {
    var self = this, id = this.spec.id, key = this.table.key(row), get = this.get(row), labels = this.labels;
'''),
        ('''    var state = el("td", { class: "rt-include" }, [el("div", { class: "vb-cell" }, [
      el("label", { class: "vb-include" }, [box, "Include"]),
      el("button", { type: "button", class: "btn btn-sm py-0 vb-exclude " + (excluded ? "btn-secondary" : "btn-outline-secondary"),
''',
         '''    var state = el("td", { class: "rt-include" }, [box,
      el("button", { type: "button", class: "vb-exclude" + (excluded ? " vb-exclude-on" : ""),
'''),
        ('''        onclick: function () { self.exclude(row, key, !selection.isExcluded(id, key)); } })])]);

    var head = [el("strong", { class: "vb-title", text: get(card.title) })];
    if (card.subtitle && stated(get(card.subtitle))) {
      head.push(" ", el("span", { class: "vb-subtitle", text: shownAs(styles, card.subtitle, get(card.subtitle)) }));
    }
    if (card.badge && stated(get(card.badge))) { head.push(" ", badgeNode(styles, card.badge, get(card.badge))); }
    browser.marks.forEach(function (mark) {
      if (mark.places.indexOf("head") >= 0 && meets(mark.test, get)) { head.push(" ", markNode(mark, get)); }
    });
    if (card.page) { head.push(" ", this.pageNode(get, false)); }
    var main = this.mainText(get), l = card.locus;
    var locus = l.length ? get(l[0]) + ":" + get(l[1]) + " " + get(l[2]) + ">" + get(l[3]) : "";
    var lines = [el("div", { class: "vb-line vb-head" }, head),
      el("div", { class: "vb-line", title: (main ? main + " " : "") + locus }, [
        el("span", { class: "vb-change", text: main }), main ? " " : "", el("span", { class: "text-muted", text: locus })])];
    if (card.line) {
      var parts = card.line.columns.map(get).filter(stated);
      var said = card.line.label + (parts.length ? " " + parts.join(" · ") : ": " + card.line.none);
      lines.push(el("div", { class: "vb-line small text-muted", title: said, text: said }));
    }
    /* The last line of a card is the reader's: the tier of an included
     * row, the reason of an excluded one. */
    var own = el("div", { class: "vb-line vb-own" });
''',
         '''        onclick: function () { self.exclude(row, key, !selection.isExcluded(id, key)); } })]);
    /* The reader's own words under the change: the tier of an included row, the reason
     * of an excluded one. */
    var own = null;
'''),
        ('''      own.appendChild(el("label", { class: "vb-own-label" }, [el("span", { class: "text-muted", text: label }), input]));
''',
         '''      own = el("div", { class: "vb-own" }, [el("label", { class: "vb-own-label" }, [el("span", { class: "text-muted", text: label }), input])]);
'''),
        ('''    lines.push(own);

    var foot = [];
    browser.marks.forEach(function (mark) {
      if (mark.places.indexOf("foot") >= 0 && meets(mark.test, get)) { foot.push(markNode(mark, get), " "); }
    });
    var side = [el("div", { class: "vb-line vb-foot" }, foot)].concat(card.measures.map(function (m) {
      /* A measure none of whose cells states anything reads as its first
       * word and the cell as it is. */
      var some = m.columns.some(function (n) { return stated(get(n)); });
      return el("div", { class: "vb-line vb-measure", text: some ? filled(m.wording, cellsOf(m.columns, get))
        : m.wording.split("{")[0] + get(m.columns[0]) });
    }));

    var tr = el("tr", { "data-key": key, class: "vb-card" + (included ? " rt-in" : "") + (excluded ? " vb-out" : "") +
      (row === this.detail ? " rt-open" : "") }, [state,
      el("td", { class: "vb-body" }, [el("div", { class: "vb-cell" }, lines)]),
      el("td", { class: "vb-side" }, [el("div", { class: "vb-cell" }, side)])]);
''',
         '''    var tr = el("tr", { "data-key": key, tabindex: "0", class: "vb-card" + (included ? " rt-in" : "") + (excluded ? " vb-out" : "") +
      (row === this.detail ? " rt-open" : "") }, [state, el("th", { scope: "row", class: "vb-title" }, [el("em", { text: get(this.browser.card.title) })])].concat(this.lineCells(row, own)));
'''),
        ('''      var tag = ev.target.tagName;
      if (tag === "INPUT" || tag === "A" || tag === "BUTTON" || tag === "LABEL" || ev.target.parentNode.tagName === "LABEL") { return; }
      self.showDetail(row);
    });
''',
         '''      if (ev.target.closest("input, a, button, label")) { return; }
      self.showDetail(row);
    });
    tr.addEventListener("keydown", function (ev) { if (ev.key === "Enter" && ev.target === tr) { self.showDetail(row); } });
'''),
        ('''  /* Excludes a row, with a reason the reader writes on its card, or ends
''',
         '''  /* Excludes a row, with a reason the reader writes in its line, or ends
'''),
        ('''  /* The row that is opened, beside the cards: the marks that apply, each
   * with what it means; the page of the row, the links out of the report
   * and the buttons that copy a cell; every column of the row; every
   * transcript; what the outside services said. */
''',
         '''  /* The row that is opened: the page of the row, the links out of the report and the
   * buttons that copy a cell; what the outside services said, first the tablets and then
   * their blocks; the place and what CAVA gives; the marks that apply, each with what it
   * means; every column of the row; every transcript. */
'''),
        ('''        onclick: function () { self.hideDetail(); self.draw(); } })]));
''',
         r'''        onclick: function () { self.hideDetail(); self.draw(); } })]));
    var tools = el("div", { class: "vb-tools", "aria-label": this.labels.links });
    this.detailBox.appendChild(tools);
    this.drawTools(tools, row, get);
    if (browser.tablets) { this.detailBox.appendChild(el("div", { class: "vb-detail-tablets" }, [tabletsNode(get(browser.tablets.column))])); }
    this.drawBlocks(row);
    var card = browser.card, l = card.locus, lines = [];
    if (l.length) { lines.push(get(l[0]) + ":" + get(l[1]) + " " + get(l[2]) + ">" + get(l[3])); }
    if (card.line) {
      var parts = card.line.columns.map(get).filter(stated);
      lines.push(card.line.label + (parts.length ? " " + parts.join(" \u00b7 ") : ": " + card.line.none));
    }
    this.detailBox.appendChild(el("div", { class: "vb-detail-lines" }, lines.map(function (text) { return el("div", { text: text }); })));
'''),
        ('''    }
    var tools = el("div", { class: "vb-tools", "aria-label": this.labels.links });
    this.detailBox.appendChild(tools);
    this.drawTools(tools, row, get);
''',
         '''    }
'''),
        ('''    this.detailBox.appendChild(cells);
    this.drawBlocks(row);
    this.draw();
    this.drawCells(cells, row);
''',
         '''    this.detailBox.appendChild(cells);
    this.draw();
    this.keepInView(row);
    this.drawCells(cells, row);
  };

  /* An opened row takes room from the list: its line stays in view. */
  BrowserFrame.prototype.keepInView = function (row) {
    var at = Array.prototype.indexOf.call(this.rows, row), room = this.scroll.clientHeight, head = this.headline.offsetHeight;
    if (at < 0 || !room) { return; }
    if (!this.flows()) {
      var view = room - head, top = at * LINE;
      if (top < this.offset || top + LINE > this.offset + view) { this.moveTo(top + LINE - view); }
      return;
    }
    var line = this.body.children[at].getBoundingClientRect(), list = this.scroll.getBoundingClientRect();
    if (line.top < list.top + head) { this.scroll.scrollTop += line.top - list.top - head; }
    else if (line.bottom > list.bottom) { this.scroll.scrollTop += Math.min(line.bottom - list.bottom, line.top - list.top - head); }
'''),
        ('''      done(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final));
''',
         '''      done(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final, withBar({}).filter_bar));
'''),
        ('''      var saved = (selection.choices || {}).views || {};
      takeChosen((selection.choices || {}).chosen);
''',
         '''      var saved = (selection.choices || {}).views || {};
      takeChosen((selection.choices || {}).chosen);
      takeBar((selection.choices || {}).filter_bar);
'''),
        ('''      if (panels) { Object.keys(chosenKeys()).forEach(function (id) { panels.chosen(id); }); panels.loaded(); }
''',
         '''      if (panels) { Object.keys(chosenKeys()).forEach(function (id) { panels.chosen(id); }); panels.loaded(); }
      barCounts();
'''),
        ('''    if (panels) { panels.shown(node); }
''',
         '''    if (panels) { panels.shown(node); }
    drawBars(node);
'''),
        ('''        }
      }
    });
''',
         '''        }
      }
    });
    if (manifest.filter_bar && manifest.gene_groups) { bar = manifest.filter_bar; barState = ReportBar.start(bar); }
'''),
        ('''      noteField: noteField, shownAs: shownAs, styleOf: styleOf, isWord: isWord, pageAddress: pageAddress, hasPage: hasPage, labelsOf: labelsOf, frameOf: frameOf,
''',
         '''      bar: function () { return bar; }, barState: function () { return barState; }, barCounts: barCounts, tabletsNode: tabletsNode,
      noteField: noteField, shownAs: shownAs, styleOf: styleOf, isWord: isWord, unsaid: unsaid, pageAddress: pageAddress, hasPage: hasPage, labelsOf: labelsOf, frameOf: frameOf,
'''),
        ('''                           showTab: showTab, showPart: showPart, showTable: showTable, chosen: chosenKeys, choose: setChoice, panels: panels, frameOf: frameOf };
''',
         '''                           showTab: showTab, showPart: showPart, showTable: showTable, chosen: chosenKeys, choose: setChoice, panels: panels, frameOf: frameOf,
                           bar: function () { return barState; }, setBar: setBar };
'''),
    ],
    "bin/report_builder/assets/js/report_panels.js": [
        ('''    /* The entries of the panel by their purpose (gene_groups), and beside them the
     * findings of the other tabs that lie in them (gene_findings): the rows of the
     * starting view of each tab, with the tick and the exclusion they have there. */
    var genesView = { group: -1, search: "", only: false, pick: null, kind: -1, outside: false };
''',
         '''    /* The entries of the panel that pass the filters above, and beside them the findings of
     * the other tabs that lie in them (gene_findings): the rows of the starting view of
     * each tab that the filters leave, with the tick and the exclusion they have there. */
    var genesView = { only: true, pick: null, kind: -1, sort: { genes: ["gene", 1], other: ["order", 1], small: ["sources", -1] } }, genesCounts = null;
    var TABLETS = "service_tablets", SOURCES = "service_sources";
'''),
        ('''        Object.keys(tables_).map(function (id) { return function (d) { columnsOf(id, [], d); }; })), done);
''',
         '''        Object.keys(tables_).map(function (id) { return function (d) {
          columnsOf(id, (P.bar() ? root.ReportBar.columns(P.bar(), id) : []).concat([TABLETS, SOURCES].filter(function (n) { return built(id) && P.specs[id].columns.indexOf(n) >= 0; })), d); }; })), done);
'''),
        ('''    function copiesOfEntry(entry) { return entry.regions.length ? (ready ? copiesOfRegion(entry.regions[0]) : null) : null; }
''',
         r'''    function copiesOfEntry(entry) { return entry.regions.length ? (ready ? copiesOfRegion(entry.regions[0]) : null) : null; }

    function firstNumber(text) { var m = String(text).match(/\d+(\.\d+)?/); return m ? Number(m[0]) : null; }
    /* Sorted by what `value` gives, the other way round where `way` is -1; a row without a
     * number stands last both ways, and equal rows keep their order. */
    function sorted(list, value, way) {
      return list.map(function (x, i) { return { x: x, i: i, v: value(x) }; }).sort(function (a, b) {
        if (a.v === null || b.v === null) { return Number(a.v === null) - Number(b.v === null) || a.i - b.i; }
        var c = typeof a.v === "number" ? a.v - b.v : P.E.naturalCompare(String(a.v), String(b.v));
        return c * way || a.i - b.i;
      }).map(function (s) { return s.x; });
    }
    /* Opens a finding where it stands in full. */
    function openFinding(f) {
      var row = P.tables[f.table].rowOf(f.key), frame;
      if (f.table === DRIVERS || f.table === CHANGES) { if (rowClicked({ spec: P.specs[f.table] }, row)) { return; } }
      if ((P.specs[f.table].form || {}).shape === "events") { openEvent(f.table, f.key); return; }
      P.showTab(P.specs[f.table].tab, P.partWith(P.specs[f.table].tab, f.table));
      frame = P.frameOf(f.table);
      if (frame) { P.ensureColumns(f.table, P.specs[f.table].columns.filter(function (c) { return (frame.browser ? frame.browser.columns : []).indexOf(c) >= 0; }), function () { if (frame.detail !== row) { frame.showDetail(row); } frame.detailBox.scrollIntoView({ block: "nearest" }); }); }
    }

'''),
        ('''          var v = genesView, rows = findingsNow(), of = Object.create(null), entry = Object.create(null), marks = Object.create(null);
''',
         '''          var v = genesView, rows = findingsNow(), of = Object.create(null), entry = Object.create(null), marks = Object.create(null), tests = {};
          var bar = P.bar() || [], state = P.barState() || {}, meets = root.ReportBar.geneTest(bar, state, held), counts = { hidden: 0, unknown: 0, no_gene: 0, included: 0 };
          var scrolls = Array.prototype.map.call(node.querySelectorAll(".cr-box"), function (b) { return b.scrollTop; });
'''),
        ('''          rows.forEach(function (f) { f.genes.forEach(function (g) { of[g].push(f); }); });
''',
         ''''''),
        ('''          function inGroup(g, i) { return i < 0 || g.groups.indexOf(i) >= 0; }
          function lies(f, i) { return i < 0 || f.genes.some(function (g) { return inGroup(entry[g], i); }); }
          function again(more) { Object.keys(more).forEach(function (k) { v[k] = more[k]; }); drawGenes(); }
''',
         '''          function again(more) { Object.keys(more).forEach(function (k) { v[k] = more[k]; }); drawGenes(); }
          function told(f) { return P.specs[f.table].columns.indexOf(TABLETS) >= 0; }
          rows.forEach(function (f, i) {
            f.order = i;
            f.row = P.tables[f.table].rowOf(f.key);
            tests[f.table] = tests[f.table] || root.ReportBar.rowTest(bar, state, held, f.table, P.unsaid);
            var says = tests[f.table](function (c) { return column(f.table, c).cell(f.row); }, f.genes, f.genes.length ? [] : f.named);
            f.shown = says === "in" || says === "unknown";
            if (says === "unknown") { counts.unknown++; }
            if (says === "no gene") { counts.no_gene++; }
            if (!f.shown) { counts.hidden++; if (P.selection().has(f.table, f.key)) { counts.included++; } return; }
            f.genes.forEach(function (g) { if (meets(g)) { of[g].push(f); } });
          });
          var shown = rows.filter(function (f) { return f.shown; });
          counts.shown = [[shown.filter(told).length, rows.filter(told).length, words.small_variants], [shown.filter(function (f) { return !told(f); }).length, rows.filter(function (f) { return !told(f); }).length, words.other_findings]];
          genesCounts = counts;
          if (v.pick && !meets(v.pick)) { v.pick = null; }
'''),
        ('''          /* the purposes */
          function purpose(i, name) {
            var genes = held.genes.filter(function (g) { return inGroup(g, i); }).length, n = rows.filter(function (f) { return lies(f, i); }).length;
            return el("button", { type: "button", "data-group": name, "aria-pressed": v.group === i ? "true" : "false", onclick: function () { again({ group: i, pick: null, outside: false }); } },
              [el("strong", { text: name }), el("span", { text: countOf(genes, words.gene_one, words.gene_many) + ", " + countOf(n, words.finding_one, words.finding_many) })]);
''',
         '''          function heading(list, name, text, down, cls) {
            var now = v.sort[list], way = now[0] === name ? now[1] : 0;
            return el("th", { scope: "col", class: cls || null, "data-heading": name, "aria-sort": way > 0 ? "ascending" : way < 0 ? "descending" : "none" }, [
              el("button", { type: "button", class: "cr-sort", "data-act": "sort", onclick: function () { v.sort[list] = [name, way ? -way : down ? -1 : 1]; drawGenes(); } }, [text, el("span", { class: "cr-sort-way", "aria-hidden": "true", text: way > 0 ? " ▲" : way < 0 ? " ▼" : "" })])]);
'''),
        ('''          node.appendChild(el("div", { class: "cr-card-box cr-purposes", role: "group", "aria-label": words.purposes }, [purpose(-1, words.all_purposes)].concat(held.groups.map(function (g, i) { return purpose(i, g.name); }))));
''',
         '''          function choice(act, on, text, more) { return el("button", { type: "button", "data-act": act, "aria-pressed": on ? "true" : "false", text: text, onclick: function () { again(more); } }); }
'''),
        ('''          var name = v.group < 0 ? words.all_purposes : held.groups[v.group].name, genes = held.genes.filter(function (g) { return inGroup(g, v.group); });
          function has(g) { return of[g.gene].length > 0; }
          var dots = held.groups.filter(function (g) { return g.dots; }), body = el("tbody");
          function fillGenes() {
            clear(body);
            var asked = v.search.trim().toLowerCase(), list = genes.filter(function (g) { return (!v.only || has(g)) && g.gene.toLowerCase().indexOf(asked) >= 0; });
            list.sort(function (a, b) { return Number(has(b)) - Number(has(a)) || P.E.naturalCompare(a.gene, b.gene); });
            list.forEach(function (g) {
              var c = copiesOfEntry(g), mark = marks[g.gene], other = c && c.n !== null && c.expected !== null && c.n !== c.expected, small = of[g.gene].length;
              var loud = mark || other || (c && c.one_parent), picked = v.pick === g.gene;
              var parts = !ready || !g.regions.length ? [] : changesIn(g.regions[0]).filter(function (r) { return column(CHANGES, "gene").cell(r) === g.gene; }).map(function (r) { return column(CHANGES, "copies").cell(r); });
              body.appendChild(el("tr", { "data-entry": g.gene, tabindex: "0", "aria-selected": picked ? "true" : "false", onclick: function () { again({ pick: picked ? null : g.gene }); },
                onkeydown: function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); again({ pick: picked ? null : g.gene }); } } },
                [el("th", { scope: "row" }, [el("em", { text: g.gene.replace(/_/g, " ") })]), el("td", { class: "cr-small", text: g.highlight.length ? words["role_" + g.highlight.slice().sort().join("_")] : "" })].concat(
                  dots.map(function (d) { var yes = g.groups.indexOf(held.groups.indexOf(d)) >= 0; return el("td", { class: "cr-dots" }, [el("i", { class: yes ? "on" : "", title: d.name + ": " + (yes ? words.yes : words.no) })]); }),
                  [el("td", { class: "cr-copies", "data-copies": c ? numberOf(c) : null, title: g.regions.length ? regionSays(g.regions[0], "copies_here_said") : null }, !c ? [] : [loud && c.n !== null
                    ? el("b", { style: "color:" + D.copyColour(rules, mark ? mark.copies : c, "ink", true), text: (mark ? ARROW[mark.state] + " " : "") + c.n })
                    : el("span", { class: "cr-small", text: numberOf(c) }), parts.length ? el("div", { class: "cr-small", text: fill(words.part_copies, { copies: parts.join(", ") }) }) : null].filter(Boolean)),
                   el("td", {}, whyNotRead(g) !== null && !has(g) ? [el("span", { class: "cr-small", text: words.not_assessed })] : small ? [el("b", { text: String(small) })] : [])])));
            });
            if (!list.length) { body.appendChild(el("tr", {}, [el("td", { colspan: String(4 + dots.length), text: words.no_gene_found })])); }
          }
          var search = el("input", { type: "search", class: "cr-search", placeholder: words.find_gene, "aria-label": words.find_gene, value: v.search, autocomplete: "off" });
          search.addEventListener("input", function () { v.search = search.value; fillGenes(); });
          fillGenes();
          function choice(act, on, text, more) { return el("button", { type: "button", "data-act": act, "aria-pressed": on ? "true" : "false", text: text, onclick: function () { again(more); } }); }
          var left = el("section", { class: "cr-card-box" }, [el("h3", { text: words.genes_heading + ": " + name }),
            v.group < 0 ? null : el("p", { class: "cr-about", text: held.groups[v.group].note + ". " + words.several_groups }),
            el("div", { class: "cr-line" }, [search, el("span", { class: "cr-segment" }, [choice("genes-all", !v.only, fill(words.all_n, { n: genes.length }), { only: false }),
              choice("genes-found", v.only, words.with_finding + " " + genes.filter(has).length, { only: true })])]),
            el("div", { class: "cr-box" }, [el("table", { class: "cr-genetable" }, [el("thead", {}, [el("tr", {}, [el("th", { text: words.gene }), el("th", { text: words.role })].concat(
              dots.map(function (d) { return el("th", { class: "cr-upright" }, [el("span", { text: d.name })]); }), [el("th", { text: words.copies_heading }), el("th", { text: words.variants_heading })]))]), body])])].filter(Boolean));
''',
         '''          var genes = held.genes.filter(function (g) { return meets(g.gene); }), with_ = genes.filter(function (g) { return of[g.gene].length; }), body = el("tbody");
          var typed = bar.some(function (c) { return c.kind === "text" && state[c.name].trim() !== ""; }), listed_ = v.only && !typed ? with_ : genes;
          function roleOf(g) { return g.highlight.length ? words["role_" + g.highlight.slice().sort().join("_")] : ""; }
          function copiesNow(g) { var mark = marks[g.gene], c = mark ? mark.copies : copiesOfEntry(g); return c && c.n !== null ? c.n : null; }
          sorted(sorted(listed_, function (g) { return g.gene; }, 1), { gene: function (g) { return g.gene; }, role: function (g) { return roleOf(g) || null; }, copies: copiesNow, findings: function (g) { return of[g.gene].length || null; } }[v.sort.genes[0]], v.sort.genes[1]).forEach(function (g) {
            var c = copiesOfEntry(g), mark = marks[g.gene], other = c && c.n !== null && c.expected !== null && c.n !== c.expected, small = of[g.gene].length;
            var loud = mark || other || (c && c.one_parent), picked = v.pick === g.gene;
            var parts = !ready || !g.regions.length ? [] : changesIn(g.regions[0]).filter(function (r) { return column(CHANGES, "gene").cell(r) === g.gene; }).map(function (r) { return column(CHANGES, "copies").cell(r); });
            body.appendChild(el("tr", { "data-entry": g.gene, tabindex: "0", "aria-selected": picked ? "true" : "false", onclick: function () { again({ pick: picked ? null : g.gene }); },
              onkeydown: function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); again({ pick: picked ? null : g.gene }); } } },
              [el("th", { scope: "row" }, [el("em", { text: g.gene.replace(/_/g, " ") })]), el("td", { class: "cr-small", text: roleOf(g) }),
                el("td", { class: "cr-copies", "data-copies": c ? numberOf(c) : null, title: g.regions.length ? regionSays(g.regions[0], "copies_here_said") : null }, !c ? [] : [loud && c.n !== null
                  ? el("b", { style: "color:" + D.copyColour(rules, mark ? mark.copies : c, "ink", true), text: (mark ? ARROW[mark.state] + " " : "") + c.n })
                  : el("span", { class: "cr-small", text: numberOf(c) }), parts.length ? el("div", { class: "cr-small", text: fill(words.part_copies, { copies: parts.join(", ") }) }) : null].filter(Boolean)),
                el("td", {}, whyNotRead(g) !== null && !small ? [el("span", { class: "cr-small", text: words.not_assessed })] : small ? [el("b", { text: String(small) })] : [])]));
          });
          if (!body.children.length) { body.appendChild(el("tr", {}, [el("td", { colspan: "4", text: words.no_gene_found })])); }
          var left = el("section", { class: "cr-card-box" }, [el("div", { class: "cr-line" }, [el("h3", { text: words.genes_heading }),
              el("span", { class: "cr-segment cr-right" }, [choice("genes-found", v.only && !typed, words.with_finding + " " + with_.length, { only: true }), choice("genes-all", !v.only || typed, fill(words.all_n, { n: genes.length }), { only: false })])]),
            el("div", { class: "cr-box" }, [el("table", { class: "cr-genetable" }, [el("thead", {}, [el("tr", {}, [heading("genes", "gene", words.gene), heading("genes", "role", words.role), heading("genes", "copies", words.copies_heading), heading("genes", "findings", words.variants_heading, true)])]), body])])]);
'''),
        ('''          /* their variations */
          var there = v.pick ? of[v.pick] : v.outside ? rows : rows.filter(function (f) { return lies(f, v.group); });
          var outside = v.group < 0 ? [] : rows.filter(function (f) { return !lies(f, v.group); });
          var list = there.filter(function (f) { return v.kind < 0 || f.kind === v.kind; }), known = v.group < 0 ? [] : held.markers.filter(function (m) { return m.group === name; });
          list = list.filter(function (f) { return lies(f, v.group); }).concat(list.filter(function (f) { return !lies(f, v.group); }));
          function knownOf(names) {
            return known.filter(function (m) { return names.indexOf(m.gene) >= 0; }).map(function (m) {
              return el("div", { "data-known": m.gene }, [names.length > 1 ? el("em", { text: m.gene + ": " }) : null, el("strong", { text: m.therapy }), ", " + m.direction, el("div", { class: "cr-small", text: m.lesion })].filter(Boolean)); });
          }
          var heads = [words.include, words.gene, words.kind, words.change, words.share_or_copies, words.support, words.reading, known.length ? words.known_for_gene : words.groups_heading];
          var right = el("section", { class: "cr-card-box", "data-variations": v.pick || name }, [
            el("div", { class: "cr-line" }, [el("h3", {}, v.pick ? [words.variations_in + " ", el("em", { text: v.pick.replace(/_/g, " ") })] : [words.variations + ": " + name]),
              v.pick ? el("button", { type: "button", class: "cr-link", "data-act": "whole-group", text: words.whole_group, onclick: function () { again({ pick: null }); } }) : null,
''',
         '''          /* their findings */
          var there = v.pick ? of[v.pick] : shown, list = there.filter(function (f) { return v.kind < 0 || f.kind === v.kind; });
          var right = el("section", { class: "cr-card-box", "data-variations": v.pick || "all" }, [
            el("div", { class: "cr-line" }, [el("h3", {}, v.pick ? [words.findings_in + " ", el("em", { text: v.pick.replace(/_/g, " ") })] : [words.findings_heading]),
              v.pick ? el("button", { type: "button", class: "cr-link", "data-act": "whole-group", text: words.show_all_genes, onclick: function () { again({ pick: null }); } }) : null,
'''),
        ('''          if (list.length) {
            right.appendChild(el("div", { class: "cr-box" }, [el("table", { class: "cr-variations" }, [el("thead", {}, [el("tr", {}, heads.map(function (h) { return el("th", { class: h === words.kind ? "cr-kindcol" : null, text: h }); }))]),
              el("tbody", {}, list.map(function (f) {
                var row = P.tables[f.table].rowOf(f.key), ink = null, in_ = [];
                if (f.table === DRIVERS || f.table === CHANGES) { var d = drivers().filter(function (x) { return x.table === f.table && x.row === row; })[0]; ink = d ? D.copyColour(rules, d.copies, "ink") : null; }
                f.genes.forEach(function (g) { entry[g].groups.forEach(function (i) { if (in_.indexOf(i) < 0) { in_.push(i); } }); });
                return el("tr", { "data-finding-of": f.table, "data-finding-key": f.key, class: lies(f, v.group) ? "" : "cr-outside" }, [el("td", {}, [stateOfRow(f.table, row)]),
                  el("th", { scope: "row" }, [f.genes.length ? el("em", { text: f.genes.join(", ").replace(/_/g, " ") }) : el("span", { class: "cr-small", text: f.named.join(", ") || words.no_entry })]), el("td", { class: "cr-kindcol" }, [el("span", { class: "cr-kind", text: found.kinds[f.kind] })]),
                  el("td", { class: "cr-change" }, [el("span", { class: "cr-kind", text: found.kinds[f.kind] }), el("strong", { style: ink ? "color:" + ink : null, text: f.change }), el("div", { class: "cr-small", text: f.detail })]), el("td", { style: ink ? "color:" + ink : null, text: f.value }),
                  el("td", { class: "cr-evidence" }, [f.support, el("div", { class: "cr-small", text: f.callers })]), el("td", { class: "cr-reading", style: ink ? "color:" + ink : null, text: f.reading }),
                  known.length ? el("td", { class: "cr-small cr-knowncol" }, knownOf(f.genes)) : el("td", { class: "cr-small", text: f.genes.length ? in_.sort(function (a, b) { return a - b; }).map(function (i) { return held.groups[i].name; }).join(", ") : words.no_entry })]);
              }))])]));
          } else if (v.pick) {
            var one = entry[v.pick], why = whyNotRead(one), c = copiesOfEntry(one), depth = one.regions.length ? rowOfRegion(DEPTHS, one.regions[0]) : -1;
            right.appendChild(el("p", { class: "cr-nothing", "data-state": there.length ? "other kind" : why === null ? "no variation" : "not assessed" }, there.length ? [el("strong", { text: words.no_variation_of_kind })]
''',
         '''          function names(f) { return f.genes.join(", ").replace(/_/g, " "); }
          var VALUES = { order: function (f) { return f.order; }, include: function (f) { return P.selection().has(f.table, f.key) ? 1 : 0; }, gene: function (f) { return names(f) || null; }, kind: function (f) { return found.kinds[f.kind]; },
            change: function (f) { return f.change; }, value: function (f) { return firstNumber(f.value); }, support: function (f) { return firstNumber(f.support); }, callers: function (f) { return firstNumber(f.callers); },
            reading: function (f) { return f.reading || null; }, sources: function (f) { return P.E.toNumber(column(f.table, SOURCES).cell(f.row)); } };
          function line(f, small) {
            var ink = null, d = f.table === DRIVERS || f.table === CHANGES ? drivers().filter(function (x) { return x.table === f.table && x.row === f.row; })[0] : null;
            if (d) { ink = "color:" + D.copyColour(rules, d.copies, "ink"); }
            var who = el(small ? "th" : "td", { scope: small ? "row" : null, class: "cr-who" }, [f.genes.length ? el("em", { text: names(f) }) : el("span", { class: "cr-small", text: f.named.join(", ") || words.no_entry })]);
            var what = el(small ? "td" : "th", { scope: small ? null : "row", class: "cr-change" }, [el("strong", { style: ink, text: f.change }), el("div", { class: "cr-small", text: (small && found.kinds[f.kind] !== found.kinds[firstSmall] ? found.kinds[f.kind] + ". " : "") + f.detail })]);
            var tr = el("tr", { "data-finding-of": f.table, "data-finding-key": f.key, tabindex: "0" }, [el("td", { class: "cr-in" }, [stateOfRow(f.table, f.row)])].concat(
              small ? [who, what] : [el("td", { class: "cr-kindcol" }, [el("span", { class: "cr-kind", text: found.kinds[f.kind] })]), what, who],
              [el("td", { style: ink, text: f.value }), el("td", { class: "cr-evidence", text: f.support }), el("td", { text: f.callers.replace(/^[^:]*: /, "") }),
                small ? el("td", { class: "vb-tablets" }, [P.tabletsNode(column(f.table, TABLETS).cell(f.row))]) : el("td", { class: "cr-reading", style: ink, text: f.reading })]));
            tr.addEventListener("click", function (ev) { if (!ev.target.closest("input, a, button, label, .cr-states")) { openFinding(f); } });
            tr.addEventListener("keydown", function (ev) { if (ev.key === "Enter" && ev.target === tr) { openFinding(f); } });
            return tr;
          }
          var small = list.filter(told), others = list.filter(function (f) { return !told(f); }), firstSmall = Math.min.apply(null, rows.filter(told).map(function (f) { return f.kind; }));
          function tableOf(name, title, list_, heads, isSmall) {
            var by = v.sort[name], rows_ = by[0] === "sources" ? sorted(sorted(list_, VALUES.gene, 1), VALUES.sources, by[1]) : sorted(list_, VALUES[by[0]], by[1]);
            return el("div", { class: "cr-box cr-box-" + name }, [el("table", { class: "cr-variations cr-variations-" + name, "aria-label": title, "data-list": name }, [el("thead", {}, [el("tr", {}, heads)]), el("tbody", {}, rows_.map(function (f) { return line(f, isSmall); }))])]);
          }
          if (others.length) {
            right.appendChild(tableOf("other", words.other_findings, others, [heading("other", "include", words.include, true), heading("other", "kind", words.kind, false, "cr-kindcol"), heading("other", "change", words.change), heading("other", "gene", words.genes_heading), heading("other", "value", words.copies_heading), heading("other", "support", words.support, true), heading("other", "callers", words.callers, true), heading("other", "reading", words.reading)], false));
          }
          if (small.length) {
            right.appendChild(tableOf("small", words.small_variants, small, [heading("small", "include", words.include, true), heading("small", "gene", words.gene), heading("small", "change", words.change), heading("small", "value", words.share, true), heading("small", "support", words.heading_reads, true), heading("small", "callers", words.callers, true), heading("small", "sources", words.services_say, true)], true));
          }
          if (!list.length && v.pick) {
            var one = entry[v.pick], why = whyNotRead(one), c = copiesOfEntry(one), depth = one.regions.length ? rowOfRegion(DEPTHS, one.regions[0]) : -1, hid = rows.filter(function (f) { return !f.shown && f.genes.indexOf(v.pick) >= 0; }).length;
            right.appendChild(el("p", { class: "cr-nothing", "data-state": there.length ? "other kind" : hid ? "hidden" : why === null ? "no variation" : "not assessed" }, there.length ? [el("strong", { text: words.no_variation_of_kind })]
              : hid ? [el("strong", { text: words.none_passes }), " " + fill(words.filters_hide, { n: hid }) + "."]
'''),
        ('''          } else { right.appendChild(el("p", { class: "cr-nothing", "data-state": "none" }, [el("strong", { text: v.kind < 0 ? words.no_variation_in_group : words.no_variation_of_kind })])); }
          if (v.pick && known.length && !list.length && knownOf([v.pick]).length) { right.appendChild(el("div", { class: "cr-known" }, [el("h4", { text: words.known_for_gene })].concat(knownOf([v.pick])))); }
          if (known.length) { right.appendChild(el("p", { class: "cr-small", text: words.known_is_not_reading })); }
          if (outside.length && !v.pick) {
            right.appendChild(el("p", { class: "cr-gap", "data-outside": outside.length }, [el("strong", { text: fill(outside.length === 1 ? words.outside_one : words.outside_many, { n: P.thousands(outside.length) }) + " " }),
              el("button", { type: "button", class: "cr-link", "data-act": "outside", "aria-expanded": v.outside ? "true" : "false", text: v.outside ? words.hide_them : words.show_them, onclick: function () { again({ outside: !v.outside }); } })]));
''',
         '''          } else if (!list.length) { right.appendChild(el("p", { class: "cr-nothing", "data-state": "none" }, [el("strong", { text: v.kind < 0 ? words.none_passes : words.no_variation_of_kind })])); }
          /* what is known of the genes of a virtual panel that is chosen, or of the gene */
          var panelsOn = bar.filter(function (c) { return c.kind === "panels"; }).reduce(function (out, c) { return out.concat(state[c.name].on); }, []);
          var known = held.markers.filter(function (m) { return v.pick ? m.gene === v.pick : panelsOn.indexOf(m.group) >= 0 && meets(m.gene) && of[m.gene].length; });
          if (known.length) {
            right.appendChild(el("div", { class: "cr-known" }, [el("h4", { text: words.known_for_gene })].concat(known.map(function (m) {
              return el("div", { "data-known": m.gene }, [v.pick ? null : el("em", { text: m.gene + ": " }), el("strong", { text: m.therapy }), ", " + m.direction, el("div", { class: "cr-small", text: m.lesion })].filter(Boolean)); }))));
            right.appendChild(el("p", { class: "cr-small", text: words.known_is_not_reading }));
'''),
        ('''          node.appendChild(el("div", { class: "cr-genes-two" }, [left, right]));
          var on = body.querySelector('[aria-selected="true"]');
          if (on) { on.scrollIntoView({ block: "nearest" }); }
''',
         '''          node.appendChild(el("div", { class: "cr-genes-two" }, [left, right]));
          Array.prototype.forEach.call(node.querySelectorAll(".cr-box"), function (b, i) { if (scrolls[i]) { b.scrollTop = scrolls[i]; } });
          P.barCounts();
'''),
        ('''    return { shown: shown, changed: changed, chosen: chosen, viewed: viewed, openRow: openRow, rowClicked: rowClicked, carry: carry, loaded: changed, printed: printed,
''',
         '''    return { shown: shown, changed: changed, filtered: drawGenes, barCounts: function () { return genesCounts; }, chosen: chosen, viewed: viewed, openRow: openRow, rowClicked: rowClicked, carry: carry, loaded: changed, printed: printed,
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''      var toldOf = model.filters.filter(function (f) { return f.changed.length; }).map(function (f) { return f.title + ": " + f.changed.join(", "); });
''',
         '''      var toldOf = model.filters.filter(function (f) { return f.changed.length; }).map(function (f) { return f.title + ": " + f.changed.join(", "); });
      if ((model.bar || []).length) { toldOf.unshift(word("filters_of_two_tabs") + ": " + model.bar.join(", ")); }
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.rt-grid tbody tr.rt-open td { box-shadow: inset 0 2px 0 #0d6efd, inset 0 -2px 0 #0d6efd; }
''',
         '''.rt-grid tbody tr.rt-open td { box-shadow: inset 0 2px 0 #0d6efd, inset 0 -2px 0 #0d6efd; }
.rt-grid td.vb-tablets { white-space: normal; padding-top: 4px; }
'''),
        ('''.vb-sort-label { display: inline-flex; align-items: center; gap: 0.35rem; margin: 0 0.3rem 0 0; font-size: 0.875rem; }
.vb-sort { width: auto; display: inline-block; }
''',
         ''''''),
        ('''.vb-scroll { flex: 5 1 0; min-width: 0; overflow-x: hidden; max-height: none; box-sizing: border-box; }
''',
         '''.vb-scroll { flex: 5 1 0; min-width: 0; overflow-x: auto; max-height: none; box-sizing: border-box; }
'''),
        ('''.vb-cards {
  position: absolute; left: 0; top: 0; width: 100%; table-layout: fixed;
  border-collapse: separate; border-spacing: 0; font-size: 0.85rem; margin: 0;
}
.vb-col-state { width: 6.4rem; }
.vb-col-side { width: 10rem; }
/* The height of a card; report_page.js uses the same number (CARD). */
.vb-cards td { height: 100px; padding: 0; vertical-align: top; border-bottom: 1px solid #dee2e6; box-sizing: border-box; }
.vb-cell { height: 99px; overflow: hidden; padding: 7px 10px; }
.vb-line { height: 21px; line-height: 21px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
/* The first line of a card: the title, the badges and the link to the page
   keep their width; the words between them give way. */
.vb-head { display: flex; align-items: center; gap: 0.35rem; }
.vb-head > * { flex: 0 0 auto; }
.vb-head > .vb-subtitle { flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; }
''',
         '''.vb-cards { width: 100%; min-width: 62rem; table-layout: fixed; border-collapse: separate; border-spacing: 0; font-size: 13.5px; margin: 0; }
.vb-cards.vb-fixed { position: absolute; left: 0; top: 0; }
.vb-headline { position: sticky; top: 0; z-index: 2; }
.vb-headline th { background: #e9edf0; padding: 6px 10px; font-size: 12.5px; text-align: left; vertical-align: bottom; border-bottom: 1px solid var(--cr-line); }
.vb-col-state { width: 6.2rem; }
.vb-col-gene { width: 7rem; }
.vb-col-change { width: 21%; }
.vb-col-measure { width: 5.4rem; }
.vb-cards td, .vb-cards tbody th { padding: 6px 10px; vertical-align: top; border-bottom: 1px solid #e6eaee; background: #fff; text-align: left; }
/* The height of a line of a long table; report_page.js uses the same number (LINE). */
.vb-fixed td, .vb-fixed tbody th { height: 54px; box-sizing: border-box; padding-top: 5px; padding-bottom: 0; }
.vb-fixed tr.vb-card { height: 54px; }
.vb-fixed .vb-what { max-height: 54px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.vb-fixed .vb-tablets { overflow: hidden; white-space: nowrap; }
'''),
        ('''.vb-cards tr.vb-card:hover td { background: #f8f9fa; }
.vb-cards tr.rt-in td { background: #d1e7dd; }
.vb-cards tr.vb-out td { background: #f1f3f5; color: #6c757d; }
.vb-cards tr.rt-open td { box-shadow: inset 0 2px 0 #0d6efd, inset 0 -2px 0 #0d6efd; }
''',
         '''.vb-cards tr.vb-card:hover > * { background: #f3f5f7; }
.vb-cards tr.rt-in > * { background: #e2f1e7; }
.vb-cards tr.vb-out > * { background: #f1f3f5; color: #5b6773; }
.vb-cards tr.rt-open > * { background: #e3edf8; }
.vb-cards tr.vb-card:focus-visible, .cr-variations tr:focus-visible { outline: 2px solid var(--cr-link); outline-offset: -2px; }
'''),
        ('''.vb-cards td.rt-include { border-right: 1px solid #dee2e6; }
.vb-include { display: flex; align-items: center; gap: 0.35rem; margin: 0 0 0.4rem; font-size: 0.8rem; cursor: pointer; }
.vb-exclude { font-size: 0.75rem; }
.vb-side { text-align: right; font-variant-numeric: tabular-nums; }
.vb-title { font-size: 0.95rem; }
.vb-subtitle { color: #495057; }
.vb-change { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
''',
         '''.vb-cards td.rt-include { white-space: nowrap; }
.vb-cards .rt-include .rt-box { margin-right: 7px; vertical-align: middle; }
.vb-exclude { border: 1px solid transparent; border-radius: 4px; background: transparent; padding: 0 4px; font-size: 11.5px; color: #5b6773; }
.vb-exclude:hover, .vb-exclude:focus-visible { border-color: var(--cr-line); }
.vb-exclude-on { background: #5b6773; color: #fff; }
.vb-measure { font-variant-numeric: tabular-nums; }
.vb-title { font-weight: 700; overflow-wrap: anywhere; }
.vb-what { overflow-wrap: anywhere; }
.vb-subtitle { color: #495057; font-size: 12.5px; }
.vb-detail-lines { font-size: 0.85rem; margin: 0.5rem 0; }
.vb-detail-tablets { margin: 0 0 0.6rem; }
.vb-own { margin-top: 4px; }
'''),
        ('''/* A narrow window: the opened row under the cards, which give it room
   (NARROW of report_page.js is the same number). */
@media (max-width: 1340px) {
''',
         '''/* Unless the window is very wide the opened row stands under the list, which gives it
   room (NARROW of report_page.js is the same number). */
@media (max-width: 1900px) {
'''),
        ('''/* the tab of the genes: the purposes, the genes, their variations */
.cr-purposes { display: flex; flex-wrap: wrap; gap: 8px; }
.cr-purposes > button { text-align: left; padding: 7px 14px; border: 1px solid var(--cr-line); border-radius: 7px; background: #fff; color: var(--cr-ink); font: inherit; cursor: pointer; }
.cr-purposes > button strong { display: block; }
.cr-purposes > button span { font-size: 12.5px; color: var(--cr-soft); }
.cr-purposes > button[aria-pressed="true"] { background: #1b5a9e; border-color: #1b5a9e; color: #fff; }
.cr-purposes > button[aria-pressed="true"] span { color: #e3edf8; }
.cr-panel[data-panel="genes"] { background: transparent; border: 0; padding: 0; }
.cr-genes-two { display: grid; gap: 12px; margin-top: 12px; grid-template-columns: minmax(458px, 34%) minmax(0, 1fr); align-items: start; }
''',
         '''/* the filters above the tables of two tabs */
.cr-bar { display: grid; gap: 6px; font-size: 13px; }
.cr-bar-line { display: grid; grid-template-columns: 7.6rem minmax(0, 1fr); gap: 8px; align-items: baseline; }
.cr-bar-name { font-weight: 700; font-size: 12.5px; }
.cr-bar-set { display: flex; flex-wrap: wrap; align-items: center; gap: 5px 18px; }
.cr-chips { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 5px; }
.cr-chips-label { margin-right: 2px; }
.cr-chip { border: 1px solid #aeb9c3; border-radius: 14px; background: #fff; color: var(--cr-ink); padding: 2px 10px; font: inherit; font-size: 13px; line-height: 1.45; cursor: pointer; }
.cr-chip:hover { background: #f3f5f7; }
.cr-chip-n { color: var(--cr-soft); font-variant-numeric: tabular-nums; }
.cr-chip[aria-pressed="true"] { background: #1b5a9e; border-color: #1b5a9e; color: #fff; }
.cr-chip[aria-pressed="true"] .cr-chip-n { color: #e3edf8; }
.cr-number { width: 4.6rem; height: 28px; padding: 0 6px; border: 1px solid #aeb9c3; border-radius: 6px; font: inherit; font-size: 13px; }
.cr-bar-count { display: flex; flex-wrap: wrap; gap: 3px 18px; font-size: 13px; }
.cr-bar-count .cr-bar-warn { color: #7a4b00; font-weight: 600; }
.cr-sort { border: 0; background: transparent; padding: 0; font: inherit; font-weight: 700; color: inherit; cursor: pointer; text-align: left; }
.cr-sort:hover { text-decoration: underline; }
.cr-sort { white-space: nowrap; }
.cr-sort-way { font-size: 10px; }
.cr-variations .cr-states { display: inline-flex; flex-wrap: nowrap; align-items: center; gap: 5px; }
.cr-variations .rt-exclude { padding: 0 4px; font-size: 11.5px; line-height: 1.5; border-color: transparent; }
.cr-variations .rt-exclude:hover { border-color: var(--cr-line); }
.cr-variations .rt-exclude.btn-outline-secondary { color: #5b6773; background: transparent; }
.cr-variations .cr-states:has(.rt-reason) { flex-wrap: wrap; max-width: 9rem; }

/* what the outside services say, in the line of a variant: the words carry the meaning */
.tb { display: inline-block; border: 1px solid transparent; border-radius: 4px; padding: 0 6px; margin: 0 0 3px; font-size: 11.5px; font-weight: 600; line-height: 1.6; white-space: nowrap; }
.tb-strong { background: #b3261e; border-color: #b3261e; color: #fff; }
.tb-warm { background: #fbe3e1; border-color: #e7a7a1; color: #8c1d18; }
.tb-uncertain { background: #fdf1c9; border-color: #dcc36a; color: #654a00; }
.tb-benign { background: #dff2e4; border-color: #9fceab; color: #14532d; }
.tb-neutral { background: #e9edf0; border-color: #e9edf0; color: #33414e; }
.tb-none { background: #fff; border-color: #d5dbe0; color: #5b6773; font-weight: 400; }
.tb-not-asked, .tb-failed { background: #fff; border: 1px dashed #6d5a94; color: #54407d; font-weight: 400; font-style: italic; }

/* the tab of the genes: the genes, their findings */
.cr-genes-two { display: grid; gap: 12px; margin-top: 12px; grid-template-columns: minmax(330px, 24%) minmax(0, 1fr); align-items: start; }
'''),
        ('''.cr-genetable td:not(.cr-dots), .cr-genetable th:not(.cr-upright) { padding-left: 5px !important; padding-right: 3px !important; }
.cr-genetable th.cr-upright { padding: 6px 2px; width: 19px; }
.cr-knowncol { min-width: 175px; }
.cr-upright span { writing-mode: vertical-rl; transform: rotate(180deg); font-weight: 400; white-space: nowrap; }
.cr-genetable td.cr-dots { padding: 5px 2px; text-align: center; vertical-align: middle; }
.cr-dots i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; border: 1px solid #c3cbd3; }
.cr-dots i.on { background: #33414e; border-color: #33414e; }
''',
         '''.cr-genetable td, .cr-genetable th { padding-left: 7px; padding-right: 4px; }
'''),
        ('''.cr-outside > * { background: #fafbfc; }
''',
         '''.cr-variations th .cr-small { font-weight: 400; }
'''),
        ('''.cr-genes-two .cr-states { flex-wrap: wrap; }
''',
         '''.cr-box-other { max-height: 330px; margin-bottom: 12px; }
.cr-variations tbody tr { cursor: pointer; }
.cr-variations tbody tr:hover > * { background: #f3f5f7; }
.cr-variations .vb-tablets { min-width: 260px; }
'''),
        ('''  .cr-genetable td:not(.cr-dots), .cr-genetable th:not(.cr-upright) { padding-left: 4px !important; }
''',
         ''''''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the filter bar and the tablets, page", ".the filter bar and the tablets, page.bak", EDITS))
