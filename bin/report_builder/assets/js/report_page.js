/* report_page.js
 *
 * The page of a case report: the tab bar, one frame per table, and the
 * selection. Everything a frame works out (which rows show, in which order,
 * what is included) is asked of report_engine.js; this file draws it and
 * listens to the reader.
 *
 * A table has one of two frames. The grid (Frame) shows any table: every
 * column can be sorted, filtered and chosen; where its form has controls
 * it has their row above it, and where the reader chooses a row of it
 * (its form has a choice) each row has a button for that and the lines of
 * the chosen row stand under the table. A table that follows such a table
 * shows the rows of the chosen row; a table some of whose columns follow
 * the chosen row (following of its entry) shows those columns as they read
 * for that row, and the cells saved with its included rows are those of
 * that row. The form of events
 * (EventFrame) shows a table the manifest gives a form of that shape: one
 * row per event with its two sides, a row of filter controls, group
 * headings, and the records of a row under it when it is opened. Which
 * cells the form has, which controls, their values and every word of it
 * are in the manifest, from the asset tables; nothing here names a gene, a
 * caller or a column.
 *
 * A table the manifest gives the shape of a browser (BrowserFrame) shows
 * one card per row beside a panel of filters, and the columns of the row
 * that is opened beside the cards; a row is included, excluded with a
 * reason, or neither. Its rows are held by row as well, in pieces, and the
 * columns of an opened row are read from the piece the row lies in.
 *
 * The genome, the chromosomes, the genes and the events are drawn by
 * report_panels.js, which this file hands what it needs (page, in start).
 *
 * The data of a table sit beside the page as script files (data/). A page
 * opened from a disk may load scripts but may not read files, so each file
 * is one call of REPORT_DATA and is loaded when its columns are first
 * needed. A file that holds columns as they read for one row that can be
 * chosen names that row in its call; the page keeps what such a file holds
 * and puts into the table the columns of the row that is chosen. Nothing is
 * fetched from the internet.
 */
(function () {
  "use strict";

  var E = window.ReportEngine;
  var ROW = 30;          // the height of a row in px, as in report.css
  var TABLET_LINE = 24, TABLETS_LEAST = 300;   // a row of tablets, and the least room for them, in px
  var SPARE = 12;        // rows drawn above and below what is in view
  var LIST = 40;         // a column with at most this many distinct values is filtered by a list
  var MANY = 500;        // including more rows than this at once is asked about first

  var manifest = null;
  var tables = {};       // id -> E.Table
  var specs = {};        // id -> the table's entry of the manifest
  var frames = {};       // id -> Frame
  var drawnCharts = {};          // {chart: the frame that draws it}
  var chosen = {};       // id of a table on which a row is chosen -> the key of that row
  var selection = new E.Selection();
  var files = {};        // file -> "loading" | "loaded" | "failed"
  var kept = {};         // table -> key of a row that can be chosen -> column -> what its file holds
  var placed = {};       // table -> column that follows a choice -> the key whose cells the table holds
  var waiting = {};      // file -> [callbacks]
  var pieceText = {};    // table -> number of a piece of its rows -> the piece as its file holds it
  var pieceRowsOf = {};  // table -> [{number, rows}]: the pieces that were unpacked last
  var drawn = {};        // name of a file of the drawings -> what it holds
  var savedViews = {};   // table -> the view saved with a selection, until its frame is made
  var panels = null;     // report_panels.js, once the page has started

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") { node.textContent = attrs[k]; }
      else if (k === "class") { node.className = attrs[k]; }
      else if (k.slice(0, 2) === "on") { node.addEventListener(k.slice(2), attrs[k]); }
      else if (attrs[k] !== null && attrs[k] !== undefined && attrs[k] !== false) { node.setAttribute(k, attrs[k]); }
    });
    (children || []).forEach(function (c) {
      if (c === null) { return; }
      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return node;
  }

  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }

  function merged(a, b) {
    var out = {};
    [a, b].forEach(function (o) { Object.keys(o || {}).forEach(function (k) { out[k] = o[k]; }); });
    return out;
  }

  /* The words of a table: those every table has, and its own in their place. */
  function labelsOf(spec) { return merged(manifest.labels, spec && spec.form ? spec.form.labels : null); }

  function filled(text, values) {
    text = String(text === undefined || text === null ? "" : text);
    Object.keys(values || {}).forEach(function (k) { text = text.split("{" + k + "}").join(String(values[k])); });
    return text;
  }

  /* ------------------------------------------------------------------ */
  /* the data files                                                      */
  /* ------------------------------------------------------------------ */

  window.REPORT_DATA = {
    manifest: function (m) { manifest = m; },
    columns: function (tableId, columns, key) {
      var table = tables[tableId], spec = specs[tableId];
      Object.keys(columns).forEach(function (name) {
        if (isFollowing(spec, name)) {
          /* A column that follows a choice: kept for the row it is of. The
           * table as it stands holds the columns of the row the report
           * starts on, and its files name no row. */
          var of = key === undefined ? spec.following.start : key;
          kept[tableId] = kept[tableId] || {};
          kept[tableId][of] = kept[tableId][of] || {};
          kept[tableId][of][name] = columns[name];
          return;
        }
        if (table.has(name)) { return; }
        table.add(E.Column.fromPayload(name, columns[name], table.rows, {
          type: (spec.types || {})[name] || "",
          words: manifest.words
        }));
      });
    },
    /* What the drawings are made from (data/drawing/). */
    drawing: function (name, payload) { drawn[name] = payload; },
    /* One piece of the rows of a table that is shown as a browser: kept as
     * its file holds it, and unpacked when a row of it is opened. */
    piece: function (tableId, number, text) {
      pieceText[tableId] = pieceText[tableId] || {};
      pieceText[tableId][number] = text;
    }
  };

  function loadFile(file, done) {
    if (files[file] === "loaded") { done(null); return; }
    if (files[file] === "failed") { done(file); return; }
    (waiting[file] = waiting[file] || []).push(done);
    if (files[file] === "loading") { return; }
    files[file] = "loading";
    var script = document.createElement("script");
    function finish(state) {
      files[file] = state;
      var list = waiting[file]; waiting[file] = [];
      list.forEach(function (cb) { cb(state === "loaded" ? null : file); });
    }
    script.onload = function () { finish("loaded"); };
    script.onerror = function () { finish("failed"); };
    script.src = "data/" + file;
    document.head.appendChild(script);
  }

  /* A column of a table that follows the row chosen in another table. */
  function isFollowing(spec, name) {
    return !!(spec && spec.following && spec.following.columns.indexOf(name) >= 0);
  }

  /* The key of the row whose columns a table shows where some of its
   * columns follow a choice: the chosen row, or the row the report starts
   * on where the report holds no columns for the chosen one. */
  function followKey(spec) {
    var following = spec.following, key = chosenKey(following.table);
    return following.files[key] ? key : following.start;
  }

  /* Puts into a table the columns that follow a choice, as they read for
   * the row `key`, from what their files held. */
  function placeFollowing(tableId, names, key) {
    var table = tables[tableId], spec = specs[tableId], held = (kept[tableId] || {})[key] || {};
    placed[tableId] = placed[tableId] || {};
    names.forEach(function (name) {
      if (!isFollowing(spec, name) || placed[tableId][name] === key || !held[name]) { return; }
      table.add(E.Column.fromPayload(name, held[name], table.rows, {
        type: (spec.types || {})[name] || "",
        words: manifest.words
      }));
      placed[tableId][name] = key;
    });
  }

  /* Calls done(null) once the named columns of a table are loaded, or
   * done(file) with the first file that could not be loaded. A column that
   * follows a choice is loaded as it reads for the chosen row; where
   * another row was chosen while its file was on its way, the columns of
   * that row are loaded before done is called. The columns of that kind the
   * table holds already are brought to the chosen row with them, so a table
   * never holds cells of two rows. */
  function ensureColumns(tableId, names, done) {
    var table = tables[tableId], spec = specs[tableId], need = [];
    var key = spec.following ? followKey(spec) : null;
    if (spec.following) {
      names = names.concat(Object.keys(placed[tableId] || {}).filter(function (name) { return placed[tableId][name] !== key && names.indexOf(name) < 0; }));
    }
    names.forEach(function (name) {
      var file = spec.files[name];
      if (isFollowing(spec, name)) {
        if ((placed[tableId] || {})[name] === key || ((kept[tableId] || {})[key] || {})[name]) { return; }
        file = spec.following.files[key][name];
      } else if (table.has(name)) { return; }
      if (file && need.indexOf(file) < 0) { need.push(file); }
    });
    function finish(problem) {
      if (!problem && spec.following) {
        if (followKey(spec) !== key) { ensureColumns(tableId, names, done); return; }
        placeFollowing(tableId, names, key);
      }
      done(problem);
    }
    if (!need.length) { finish(null); return; }
    var left = need.length, failed = null;
    need.forEach(function (file) {
      loadFile(file, function (problem) {
        failed = failed || problem;
        if (--left === 0) { finish(failed); }
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* the selection                                                       */
  /* ------------------------------------------------------------------ */

  function storageKey() { return "case-report-selection:" + manifest.case; }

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
  /* The state the report opens with, and that of a saved selection. One that was saved
   * before the sample sheet named this disease group does not take the group's place. */
  function openBar() { return ReportBar.opening(bar, manifest.disease_group); }
  function groupName() { return manifest.disease_group ? manifest.disease_group.name : null; }
  function takeBar(saved) {
    if (bar) { barState = saved && (!groupName() || saved.group === groupName()) ? ReportBar.take(bar, manifest.gene_groups, saved.state) : openBar(); }
  }
  function drawBars(node) {
    Array.prototype.forEach.call(node.querySelectorAll('.cr-panel[data-panel="filters"]'), function (place) {
      if (!bar || place.firstChild) { return; }
      barsDrawn.push({ place: place, say: ReportBar.draw(place, bar, { el: el, words: manifest.labels, thousands: thousands, fill: filled, groups: manifest.gene_groups,
        state: function () { return barState; }, set: setBar, clear: clearBar, atStart: barAtStart, group: manifest.disease_group || null }) });
    });
    barCounts();
  }
  function barCounts() {
    barsDrawn.forEach(function (b) {
      if (!b.place.offsetParent) { return; }
      var table = b.place.closest(".cr-part").querySelector(".rt[data-table]"), frame = table ? frames[table.getAttribute("data-table")] : null, words = manifest.labels;
      b.say(frame ? (frame.ready ? { shown: [[frame.rows.length, frame.table.rows, words.small_variants]], hidden: frame.barredN.hidden, unknown: frame.barredN.unknown, no_gene: frame.barredN.no_gene, included: frame.barredN.included, outside: frame.barredN.outside } : null)
        : panels ? panels.barCounts() : null);
    });
  }

  /* The state of every table: the values of its controls are filters of
   * this state, so a saved selection carries the values in force and the
   * final report can print them. */
  function views() {
    var out = {};
    manifest.tables.forEach(function (t) {
      if (t.status !== "built") { return; }
      var state = frames[t.id] ? frames[t.id].state : savedViews[t.id] || E.startingState(t);
      out[t.id] = { filters: state.filters || {}, sort: state.sort || [] };
    });
    return out;
  }

  /* The key of the row that is chosen in a table on which the reader
   * chooses one: the row the report starts on until another is chosen. */
  function chosenKey(tableId) { return chosen[tableId] !== undefined ? chosen[tableId] : specs[tableId].choice.start; }

  function chosenKeys() {
    var out = {};
    manifest.tables.forEach(function (t) { if (t.status === "built" && t.choice) { out[t.id] = chosenKey(t.id); } });
    return out;
  }

  /* What a saved selection holds of each choice: the key of the chosen
   * row, the key the report started on, and the lines of the chosen row. */
  function chosenRecord() {
    var out = {};
    Object.keys(chosenKeys()).forEach(function (id) {
      var spec = specs[id], table = tables[id], key = chosenKey(id), lines = {};
      var row = table.holds() ? table.rowOf(key) : -1;
      spec.form.choice.lines.forEach(function (name) {
        if (row >= 0 && table.has(name)) { lines[name] = table.column(name).cell(row); }
      });
      out[id] = { key: key, start: spec.choice.start, lines: lines };
    });
    return out;
  }

  /* The included rows of a table that the final report leaves out because they belong to another
   * row of the table they follow than the chosen one, by their keys; of the table on which the row is
   * chosen, every included row but the chosen one. They stay included, and are in the
   * report again when their row is chosen. None is known before the column that tells is loaded. */
  function ofOther(id) {
    var spec = specs[id], table = tables[id], follows = spec && spec.form && spec.form.follows, now = chosenKeys();
    if (id in now) { return selection.keys(id).filter(function (key) { return key !== now[id] && (!table.holds() || table.rowOf(key) >= 0); }); }
    if (!follows || spec.status !== "built" || !table.holds([follows.column])) { return []; }
    return selection.keys(id).filter(function (key) {
      var row = table.rowOf(key);
      return row >= 0 && !!E.belongsToOther(spec, table, row, now);
    });
  }

  /* How many included rows of a table print; without a table, of all. */
  function printing(id) {
    if (id !== undefined) { return selection.count(id) - ofOther(id).length; }
    return manifest.tables.reduce(function (n, t) { return n - ofOther(t.id).length; }, selection.count());
  }

  /* How many included rows stand among those a table can show: the table on which a row is chosen shows them all. */
  function inView(id) { return id in chosenKeys() ? selection.count(id) : printing(id); }

  /* Takes the ticks out of the rows a table shows; those of another choice are not in view and stay. */
  function clearIncluded(spec) {
    var stay = spec.id in chosenKeys() ? [] : ofOther(spec.id);
    if (!stay.length) { selection.clear(spec.id); return; }
    selection.keys(spec.id).forEach(function (key) { if (stay.indexOf(key) < 0) { selection.set(spec.id, key, false); } });
  }

  function withBar(choices) {
    if (bar) { choices.filter_bar = { state: barState, said: ReportBar.said(bar, barState) }; if (groupName()) { choices.filter_bar.group = groupName(); } }
    return choices;
  }

  function about() {
    return { case: manifest.case, build: manifest.build, saved: new Date().toISOString(),
             choices: withBar({ views: views(), chosen: chosenRecord() }) };
  }

  /* Takes over the rows chosen when a selection was saved. A key the
   * table no longer holds is passed over: the table stays on the row the
   * report starts on. */
  function takeChosen(saved) {
    chosen = {};
    Object.keys(saved || {}).forEach(function (id) {
      var spec = specs[id];
      if (spec && spec.status === "built" && spec.choice && saved[id] && saved[id].key !== undefined) { chosen[id] = String(saved[id].key); }
    });
  }

  function remember() {
    try { window.localStorage.setItem(storageKey(), JSON.stringify(selection.toJSON(about()))); }
    catch (e) { /* a browser that keeps nothing: the selection lives until the page is closed */ }
    var button = document.getElementById("final-open");
    if (button) {
      var n = printing(), d = selection.drawingIds().length, words = manifest.labels;
      button.textContent = filled(words.final_button, { findings: filled(n === 1 ? words.one_finding : words.n_findings, { n: thousands(n) }),
        drawings: filled(d === 1 ? words.one_drawing : words.n_drawings, { n: d }) });
    }
    drawBlocks();
    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });
    if (panels) { panels.changed(); }
    barCounts();
  }

  /* What the blocks of figures state of the reader's work: the rows included
   * on each tab, and the cells of the row that is chosen in a table. */
  function drawBlocks() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-included-tab]"), function (cell) {
      var tab = cell.getAttribute("data-included-tab"), n = 0;
      manifest.tables.forEach(function (t) { if (t.tab === tab) { n += printing(t.id); } });
      cell.textContent = String(n);
    });
    (manifest.tab_blocks || []).forEach(function (block) {
      block.items.forEach(function (item) {
        ["value", "under"].forEach(function (part) {
          var value = item[part];
          if (!value || !value.texts || !specs[value.table]) { return; }
          var text = value.texts[chosenKey(value.table)];
          Array.prototype.forEach.call(document.querySelectorAll('[data-block="' + block.id + '"] [data-item="' + item.id +
            '"] [data-chosen-column="' + value.column + '"]'), function (node) { node.textContent = text === undefined ? value.text : text; });
        });
      });
    });
  }

  function recall() {
    try {
      var text = window.localStorage.getItem(storageKey());
      if (text) {
        selection = E.Selection.fromJSON(JSON.parse(text), { case: manifest.case });
        takeChosen((selection.choices || {}).chosen);
        takeBar((selection.choices || {}).filter_bar);
      }
    } catch (e) { selection = new E.Selection(); chosen = {}; }
  }

  function finalCells(tableId, row) {
    var cells = {}, table = tables[tableId];
    specs[tableId].final_columns.forEach(function (name) { cells[name] = table.column(name).cell(row); });
    return cells;
  }

  /* ------------------------------------------------------------------ */
  /* one table                                                           */
  /* ------------------------------------------------------------------ */

  function Frame(root, spec) {
    this.root = root;
    this.spec = spec;
    this.table = tables[spec.id];
    this.form = spec.form || {};
    this.labels = labelsOf(spec);
    this.viewForm = { controls: this.form.controls || [], labels: this.labels, cells: { row: [] } };
    this.state = E.startingState(spec);
    this.rows = new Uint32Array(0);
    this.scope = this.table.rows;   // the rows the table can show: all, or those of the chosen row it follows
    this.open = null;       // the panel that is open: "columns", or a column's filter
    this.detail = -1;
    this.controls = {};
    this.build();
    this.refresh();
  }

  Frame.prototype.label = function (name) { return (this.spec.labels || {})[name] || name; };

  /* The filter a table that follows another always carries: the rows of
   * the row chosen there. It is no part of the state of the table, so
   * "reset" and the starting view do not touch it. */
  Frame.prototype.forced = function () {
    var follows = this.form.follows, out = {};
    if (follows && specs[follows.table] && specs[follows.table].status === "built") {
      out[follows.column] = { kind: "in", values: [chosenKey(follows.table)].concat(follows.every ? [follows.every] : []) };
    }
    return out;
  };

  Frame.prototype.effective = function (state) {
    return { filters: merged(state.filters, this.forced()), sort: state.sort, shown: state.shown };
  };

  Frame.prototype.build = function () {
    var self = this;
    this.counter = el("span", { class: "rt-counter", role: "status" });
    this.message = el("div", { class: "rt-message", hidden: "hidden" });
    this.chips = el("div", { class: "rt-chips" });
    this.panel = el("div", { class: "rt-panel", hidden: "hidden" });
    this.colgroup = el("colgroup");
    this.headRow = el("tr");
    this.body = el("tbody");
    this.scroll = el("div", { class: "rt-scroll", tabindex: "0" }, [
      el("table", { class: "rt-grid" }, [this.colgroup, el("thead", {}, [this.headRow]), this.body])
    ]);
    this.detailBox = el("div", { class: "rt-detail", hidden: "hidden" });
    this.moreColumns = el("span", { class: "rt-more-columns", role: "status" });
    this.columnsButton = linkButton("columns", manifest.labels.columns, function () { self.toggleChooser(); });
    this.choiceBox = this.spec.choice ? el("div", { class: "cr-choice", "data-choice": this.spec.id }) : null;
    if (this.form.findings) {
      this.excludedCount = el("span", { class: "text-muted rt-excluded-count" });
      this.clearButton = clearTriageButton(this);
    }
    var line = controlLine(this, this.form.controls || [], this.labels, [
      menuButton("include-default", "Include the default view", function () { self.includeDefault(); }, "Includes every row of the starting view of this table"),
      menuButton("include-shown", "Include all shown", function () { self.includeRows(self.rows); }),
      menuButton("include-none", "Clear included", function () { clearIncluded(self.spec); remember(); self.draw(); self.drawChoice(); }),
      this.clearButton], [
      this.moreColumns,
      linkButton("reset", manifest.labels.reset, function () { self.reset(); }, "Back to the starting view: its rows, its columns and its order"),
      this.columnsButton]);
    clear(this.root);
    [line, this.message, this.panel, this.scroll, this.choiceBox, this.detailBox].forEach(function (n) {
      if (n) { self.root.appendChild(n); }
    });
    inForceBox(this.spec.id).appendChild(this.chips);
    this.scroll.addEventListener("scroll", function () { self.draw(); self.sayMore(); });
    window.addEventListener("resize", function () { if (self.headRow && self.root.offsetParent) { self.drawHead(); } });
  };

  Frame.prototype.fail = function (file) {
    this.message.hidden = false;
    this.message.textContent = "The data file data/" + file + " could not be loaded. The table is not complete; " +
      "the report folder may have been moved without its data folder.";
  };

  /* Loads what the state needs, works out the rows and draws. */
  Frame.prototype.refresh = function () {
    var self = this, state = this.state;
    var forced = this.forced();
    var names = E.columnsNeeded(state).concat(state.shown, this.spec.key, this.spec.final_columns, Object.keys(forced));
    if (this.spec.choice) { names = names.concat(this.form.choice.lines, this.form.choice.cards || []); }
    if (this.spec.pictures) { names.push(this.spec.pictures.column); }
    state.shown.forEach(function (name) {
      var link = (self.spec.links || {})[name];
      if (link) { names = names.concat(link.chromosome ? [link.chromosome] : [], link.positions); }
      names = names.concat(remarksOf(self.form, name));
    });
    ensureColumns(this.spec.id, names, function (problem) {
      if (problem) { self.fail(problem); return; }
      if (self.spec.choice) { stillThere(self.spec.id); }
      self.rows = E.evaluate(self.table, self.effective(state));
      self.scope = Object.keys(forced).length ? E.evaluate(self.table, { filters: forced, sort: [] }).length : self.table.rows;
      showControls(self, E.readControls(self.viewForm.controls, state.filters));
      self.drawHead();
      self.drawChips();
      self.drawCounter();
      self.scroll.scrollTop = 0;
      self.draw();
      self.drawChoice();
      if (self.spec.choice || self.form.follows) { remember(); }
    });
  };

  Frame.prototype.setControl = function (name, value) {
    E.setControl(this.viewForm.controls, this.state.filters, name, value);
    this.refresh();
  };

  /* Takes over a view that was saved with a selection. */
  Frame.prototype.take = function (view) {
    this.state.filters = JSON.parse(JSON.stringify(view.filters || {}));
    this.state.sort = JSON.parse(JSON.stringify(view.sort || []));
    clearBoxes(this);
    this.refresh();
  };

  Frame.prototype.drawCounter = function () {
    this.counter.textContent = E.shortCounter(thousands(this.rows.length), thousands(this.scope), inView(this.spec.id));
    this.counter.title = E.counterText(this.rows.length, this.scope, inView(this.spec.id));
    if (this.excludedCount) { drawTriage(this); }
    this.columnsButton.title = this.state.shown.length + " of " + this.spec.columns.length + " columns are shown";
    var reset = this.root.querySelector('[data-act="reset"]');
    reset.disabled = E.sameState(this.state, E.startingState(this.spec));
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

  Frame.prototype.width = function (name) { return (this.fitted || {})[name] || (this.spec.widths || {})[name] || 140; };

  /* The columns a table starts with stand side by side in the room there is:
   * the wide ones give way, none below the room its heading takes. Columns
   * that leave room are given it. A reader who adds columns gets them at their
   * own width, and the table scrolls. */
  Frame.prototype.fit = function () {
    var self = this, shown = this.state.shown, room = this.scroll.clientWidth - this.stateWidth() - (this.spec.choice ? 74 : 0) - 2;
    this.fitted = null;
    if (room < 200 || !shown.length) { return; }
    if (shown.some(isTablets)) { this.fitTablets(room); return; }
    var own = shown.map(function (n) { return self.width(n); }), out = {}, longest = 0, held = this.table.has(shown[0]) ? this.table.column(shown[0]) : null;
    /* the first column names the row: it takes the room its longest name needs */
    for (var i = 0; held && i < Math.min(200, this.rows.length); i++) { longest = Math.max(longest, shownAs(this.form.styles, shown[0], held.cell(this.rows[i])).length); }
    own[0] = Math.max(own[0], Math.min(Math.max(360, Math.round(room * 0.45)), Math.round(longest * 8 + 30)));
    var total = own.reduce(function (a, b) { return a + b; }, 0);
    if (total <= room) {
      if (total <= room * 0.45) { out[shown[0]] = own[0]; this.fitted = out; }
      if (total > room * 0.45) { shown.forEach(function (n, i) { out[n] = Math.floor(own[i] * room / total); }); this.fitted = out; }
      return;
    }
    var start = E.startingState(this.spec).shown;
    if (shown.length > start.length || shown.some(function (n) { return start.indexOf(n) < 0; })) { return; }
    var least = shown.map(function (n, i) { return i ? Math.min(own[i], Math.max(84, Math.round(self.label(n).length * 7.6 + 44))) : own[0]; });
    var give = total - room, spare = own.reduce(function (a, w, i) { return a + w - least[i]; }, 0);
    if (spare <= 0) { return; }
    var part = Math.min(1, give / spare);
    shown.forEach(function (n, i) { out[n] = Math.floor(own[i] - (own[i] - least[i]) * part); });
    this.fitted = out;
  };

  /* How many columns lie to the right of what is in view: said on the line of
   * the controls, so that none is overlooked. */
  Frame.prototype.sayMore = function () {
    var edge = this.scroll.getBoundingClientRect().right, n = 0;
    if (edge) { Array.prototype.forEach.call(this.headRow.children, function (th) { if (th.getBoundingClientRect().right > edge + 6) { n++; } }); }
    this.moreColumns.textContent = n ? filled(manifest.labels.more_columns, { n: n }) : "";
  };

  Frame.prototype.drawHead = function () {
    var self = this, sort = {};
    this.fit();
    this.state.sort.forEach(function (s, i) { sort[s.column] = (s.dir === "desc" ? "▼" : "▲") + (self.state.sort.length > 1 ? String(i + 1) : ""); });
    clear(this.colgroup); clear(this.headRow);
    var total = this.stateWidth();
    this.colgroup.appendChild(el("col", { style: "width:" + total + "px" }));
    this.headRow.appendChild(el("th", { class: "rt-include", scope: "col", text: "Include" }));
    if (this.spec.choice) {
      total += 74;
      this.colgroup.appendChild(el("col", { style: "width:74px" }));
      this.headRow.appendChild(el("th", { class: "rt-choose", scope: "col", text: this.labels.choose }));
    }
    this.state.shown.forEach(function (name) {
      total += self.width(name);
      self.colgroup.appendChild(el("col", { style: "width:" + self.width(name) + "px" }));
      var filtered = name in self.state.filters;
      self.headRow.appendChild(el("th", { scope: "col", "data-column": name, title: (self.spec.meanings || {})[name] || name }, [
        el("button", { type: "button", class: "rt-sort", "data-column": name, title: "Sort by this column (Shift for a second column)",
          onclick: function (ev) { self.sortBy(name, ev.shiftKey); } }, [self.label(name) + (sort[name] ? " " + sort[name] : "")]),
        el("button", { type: "button", class: "rt-filter" + (filtered ? " rt-on" : ""), "data-column": name,
          title: "Filter this column", "aria-label": "Filter " + self.label(name), text: "▾",
          onclick: function () { self.toggleFilter(name); } })
      ]));
    });
    this.scroll.querySelector("table").style.width = total + "px";
    this.sayMore();
  };

  Frame.prototype.filterText = function (name) {
    return E.filterText(this.label(name), this.state.filters[name]);
  };

  /* The values in force, always on the page: the chosen row the table
   * follows, the value of each control, every other filter with a button
   * that takes it away, and the sort. */
  Frame.prototype.drawChips = function () {
    var self = this, controls = this.viewForm.controls, follows = this.form.follows;
    var read = E.readControls(controls, this.state.filters), some = false;
    clear(this.chips);
    this.chips.appendChild(el("span", { class: "rt-chips-label", text: this.labels.in_force + ": " }));
    function words(text, name) {
      some = true;
      self.chips.appendChild(el("span", { class: "rt-inforce", "data-part": name, text: text }));
    }
    if (follows && follows.column in this.forced()) {
      words(filled(labelsOf(specs[follows.table]).follows, { key: chosenKey(follows.table) }), "follows");
    }
    if (this.spec.following) {
      words(filled(labelsOf(specs[this.spec.following.table]).follows_columns, { key: followKey(this.spec) }), "follows-columns");
    }
    controls.forEach(function (c) { words(E.controlText(self.viewForm, c, read), c.name); });
    read.other.forEach(function (name) {
      some = true;
      self.chips.appendChild(el("span", { class: "rt-chip", "data-column": name }, [
        self.filterText(name),
        el("button", { type: "button", title: "Remove this filter", "aria-label": "Remove the filter on " + self.label(name), text: "×",
          onclick: function () { delete self.state.filters[name]; self.refresh(); } })
      ]));
    });
    E.describeSort(this.viewForm, this.state.sort, this.spec.labels).forEach(function (text) { words(text, "sort"); });
    if (!some) { this.chips.appendChild(el("span", { class: "rt-nofilter", text: this.labels.no_filter })); }
  };

  /* A path of pages or files, each name of it written for an address. */
  function pathOf(text) { return String(text).split("/").map(encodeURIComponent).join("/"); }

  /* What must be read with a cell (rule remarks of report_forms.tsv): the cells of other
   * columns of its row that state something, small beneath it. Beneath a cell that
   * states nothing nothing stands. */
  function remarkNode(form, name, get, as) {
    var said = isWord(get(name)) ? [] : remarksOf(form, name).map(get).filter(function (text) { return text !== undefined && text !== null && !isWord(text); });
    return said.length ? el(as || "div", { class: "small rt-remark", "data-remark-of": name, text: said.join(" ") }) : null;
  }
  function remarksOf(form, name) { return ((form || {}).remarks || {})[name] || []; }

  Frame.prototype.cellNode = function (name, row) {
    var table = this.table, td = this.plainCell(name, row), remark = remarkNode(this.form, name, function (c) { return table.column(c).cell(row); });
    if (remark) { td.appendChild(remark); }
    return td;
  };

  Frame.prototype.plainCell = function (name, row) {
    var text = this.table.column(name).cell(row), link = (this.spec.links || {})[name];
    if (this.form.file_links === name && manifest.published && !isWord(text) && !/\/$/.test(text)) {
      /* A file of the run, by the way from this report to the output folder. */
      return el("td", { title: text }, [el("a", { href: manifest.published + pathOf(text), target: "_blank", rel: "noopener", text: text })]);
    }
    if (isTablets(name)) { return el("td", { class: "vb-tablets" }, [tabletsNode(text)]); }
    if (!link) {
      /* A value the asset tables give a look is drawn with it; the cell
       * keeps the value itself in its title. */
      var style = styleOf(this.form.styles, name, text);
      if (style && LOOK[style.style]) { return el("td", { title: text }, [el("span", { class: LOOK[style.style], text: style.shown_as })]); }
      var said = style ? style.shown_as : E.wordsInside((this.form.styles || {})[name], text);
      /* beside tablets there is no room for the name of the sequence: it stands in the title */
      return el("td", { title: said, text: this.state.shown.some(isTablets) ? said.replace(SEQUENCE, "") : said });
    }
    /* The locus of the row: the chromosome and the first of the position
     * columns that holds a number in this row. */
    var table = this.table, position = "";
    link.positions.forEach(function (c) {
      var cell = table.column(c).cell(row);
      if (position === "" && !isNaN(E.toNumber(cell))) { position = cell; }
    });
    /* A link to a page that shows no place of the genome (the page of a
     * tool) has no locus: the page opens as it is, and a row without a page
     * says so and nothing more. */
    var chromosome = link.chromosome ? table.column(link.chromosome).cell(row) : "";
    if (!link.chromosome) {
      if (text && text !== link.none) {
        return el("td", {}, [el("a", { href: link.folder + "/" + encodeURIComponent(text), target: "_blank", rel: "noopener",
          title: text, text: link.text || "open" })]);
      }
      return el("td", { class: "rt-nopage", title: link.none || "no page built", text: link.none || "no page built" });
    }
    if (text && text !== link.none) {
      /* The page opens at the row: it reads the place after # in its address. */
      var at = position === "" ? "" : "#at=" + encodeURIComponent(chromosome) + ":" + encodeURIComponent(position);
      return el("td", {}, [el("a", { href: link.folder + "/" + pathOf(text) + at, target: "_blank", rel: "noopener",
        title: text + (position === "" ? "" : " at " + chromosome + ":" + position), text: link.text || "open" })]);
    }
    /* No page: the locus as text. */
    var locus = chromosome + (position === "" ? "" : ":" + position);
    return el("td", { class: "rt-nopage", title: (link.none || "no page built") + "; " + locus,
      text: (link.none || "no page built") + " · " + locus });
  };

  /* A row of a table of findings has one of three states: included, excluded
   * with a reason, or neither. The nodes of the cell that holds them: the
   * box, the button, and for an excluded row the field of its reason. */
  function stateNodes(frame, key, row) {
    var id = frame.spec.id, labels = labelsOf(frame.spec), excluded = selection.isExcluded(id, key);
    var box = el("input", { type: "checkbox", class: "form-check-input rt-box", "aria-label": "Include this row in the final report",
      onchange: function () {
        selection.set(id, key, box.checked, box.checked ? finalCells(id, row) : null);
        remember(); frame.redraw();
      } });
    box.checked = selection.has(id, key);
    var nodes = [box, el("button", { type: "button", class: "btn btn-sm py-0 rt-exclude " + (excluded ? "btn-secondary" : "btn-outline-secondary"),
      "data-act": "exclude", "aria-pressed": excluded ? "true" : "false", text: labels.exclude,
      onclick: function (ev) {
        ev.stopPropagation();
        var on = !selection.isExcluded(id, key);
        selection.exclude(id, key, on, on ? finalCells(id, row) : null, "");
        remember(); frame.redraw();
        if (!on) { return; }
        Array.prototype.forEach.call(frame.body.children, function (tr) {
          var input = tr.getAttribute("data-key") === key ? tr.querySelector(".rt-reason") : null;
          if (input) { input.focus(); }
        });
      } })];
    if (excluded) {
      var reason = el("input", { type: "text", class: "form-control form-control-sm rt-reason", "data-act": "reason", maxlength: "200",
        "aria-label": labels.reason, placeholder: labels.reason, title: labels.reason, autocomplete: "off" });
      reason.value = selection.reason(id, key);
      reason.addEventListener("input", function () { selection.setReason(id, key, reason.value); remember(); });
      nodes.push(reason);
    }
    return nodes;
  }

  /* The tables of the tab a frame stands on. */
  function tablesOfTab(frame) {
    return manifest.tables.filter(function (t) { return t.tab === frame.spec.tab && t.status === "built"; }).map(function (t) { return t.id; });
  }

  /* Clears what the reader decided on a tab, after one question: the included
   * rows, the excluded rows with their reasons, the tiers, the
   * interpretations. */
  function clearTriage(frame) {
    var names = tablesOfTab(frame), n = selection.triage(names);
    if (!window.confirm(filled(labelsOf(frame.spec).clear_triage_sure, n))) { return; }
    selection.clearTriage(names);
    remember();
    names.forEach(function (id) { if (frames[id]) { frames[id].redraw(); } });
  }

  function clearTriageButton(frame) {
    return el("button", { type: "button", class: "btn btn-sm btn-outline-danger", "data-act": "clear-triage",
      text: labelsOf(frame.spec).clear_triage, onclick: function () { clearTriage(frame); } });
  }

  function drawTriage(frame) {
    var held = selection.triage(tablesOfTab(frame));
    var out = selection.excludedKeys(frame.spec.id).length;
    frame.excludedCount.textContent = out ? filled(labelsOf(frame.spec).excluded_count, { n: thousands(out) }) : "";
    frame.clearButton.disabled = !(held.included || held.excluded || held.tiers || held.interpretations);
  }

  Frame.prototype.redraw = function () {
    if (this.form.findings && this.headRow) { this.drawHead(); }
    this.draw(); this.drawChoice();
  };

  /* The width of the first column: room for the box; for the button too on a
   * table of findings; for the reasons where a row is excluded. */
  Frame.prototype.stateWidth = function () {
    return !this.form.findings ? 74 : selection.excludedKeys(this.spec.id).length ? 330 : 116;
  };

  /* Draws the rows that are in view, and no others. */
  Frame.prototype.draw = function () {
    var self = this, total = this.rows.length, shown = this.state.shown;
    var view = this.scroll.clientHeight || 600, high = this.rowHeight();
    var first = Math.max(0, Math.floor(this.scroll.scrollTop / high) - SPARE);
    var last = Math.min(total, first + Math.ceil(view / high) + 2 * SPARE);
    var fixed = this.spec.choice ? 2 : 1, picked = this.spec.choice ? chosenKey(this.spec.id) : null;
    clear(this.body);
    this.body.style.setProperty("--cr-row", high + "px");
    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + first * high + "px" }, [el("td", { colspan: shown.length + fixed })]));
    for (var i = first; i < last; i++) {
      (function (row) {
        var key = self.table.key(row);
        var box = el("input", { type: "checkbox", class: "rt-box", "aria-label": "Include this row in the final report",
          onchange: function () {
            selection.set(self.spec.id, key, box.checked, box.checked ? finalCells(self.spec.id, row) : null);
            remember(); tr.classList.toggle("rt-in", box.checked); self.drawChoice();
          } });
        box.checked = selection.has(self.spec.id, key);
        var tr = el("tr", { "data-key": key, class: (box.checked ? "rt-in" : "") + (row === self.detail ? " rt-open" : "") +
          (selection.isExcluded(self.spec.id, key) ? " rt-out" : "") +
          (key === picked ? " rt-chosen" : "") }, [self.form.findings
            ? el("td", { class: "rt-include rt-state" }, [el("div", { class: "rt-states" }, stateNodes(self, key, row))])
            : el("td", { class: "rt-include" }, [box])]);
        if (self.spec.choice) {
          var radio = el("input", { type: "radio", class: "rt-radio", name: "choose-" + self.spec.id, "aria-label": self.labels.choose + " " + key,
            onchange: function () { if (radio.checked) { setChoice(self.spec.id, key); } } });
          radio.checked = key === picked;
          tr.appendChild(el("td", { class: "rt-choose" }, [radio]));
        }
        shown.forEach(function (name) { tr.appendChild(self.cellNode(name, row)); });
        tr.addEventListener("click", function (ev) {
          if (ev.target.tagName === "INPUT" || ev.target.tagName === "A" || ev.target.tagName === "BUTTON") { return; }
          if (panels && panels.rowClicked(self, row)) { return; }
          self.showDetail(row);
        });
        self.body.appendChild(tr);
      })(this.rows[i]);
    }
    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + (total - last) * high + "px" }, [el("td", { colspan: shown.length + fixed })]));
    if (!total) {
      this.body.appendChild(el("tr", { class: "rt-none" }, [el("td", { colspan: shown.length + fixed,
        text: "No row of this table passes the filters above. The table has " + this.scope + " rows." })]));
    }
  };

  function copyText(text, button) {
    function done() { button.setAttribute("data-copied", "yes"); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    } else { fallback(); }
    function fallback() {
      var area = el("textarea", { class: "cr-copy-area" });
      area.value = text; document.body.appendChild(area); area.select();
      try { document.execCommand("copy"); done(); } catch (e) { /* a browser that copies nothing */ }
      document.body.removeChild(area);
    }
  }

  /* Under a table on which the reader chooses a row: the chosen row, who
   * chose it, its lines with a button that copies each, an Include box
   * that is the box of that row, and the picture of the row. */
  Frame.prototype.drawChoice = function () {
    var self = this, spec = this.spec, table = this.table, labels = this.labels;
    /* before its columns are loaded: refresh draws it once they are */
    if (!this.choiceBox || !table.holds(this.form.choice.lines.concat(this.form.choice.cards || []))) { return; }
    var key = chosenKey(spec.id), row = table.rowOf(key);
    clear(this.choiceBox);
    if (row < 0) { return; }
    var same = key === spec.choice.start;
    var box = el("input", { type: "checkbox", class: "rt-box", "data-act": "include-chosen",
      onchange: function () { selection.set(spec.id, key, box.checked, box.checked ? finalCells(spec.id, row) : null); remember(); self.draw(); } });
    box.checked = selection.has(spec.id, key);
    this.choiceBox.appendChild(el("div", { class: "cr-choice-head" }, [
      el("strong", { class: "cr-choice-key", "data-key": key, text: labels.chosen + ": " + key }),
      el("span", { class: "text-muted cr-choice-by", text: " (" + (same ? labels.chosen_start : filled(labels.chosen_other, { start: spec.choice.start })) + ")" }),
      el("label", { class: "cr-choice-include" }, [box, " Include"])
    ]));
    if ((this.form.choice.cards || []).length) {
      this.choiceBox.appendChild(el("div", { class: "cr-choice-cards" }, this.form.choice.cards.map(function (name) {
        return el("div", { class: "cr-choice-card", "data-card": name, title: (spec.meanings || {})[name] || name }, [
          el("div", { class: "cr-choice-card-label", text: self.label(name) }),
          el("div", { class: "cr-choice-card-value", text: table.column(name).cell(row) })]);
      })));
    }
    var lines = el("dl", { class: "cr-choice-lines" });
    this.form.choice.lines.forEach(function (name) {
      var text = table.column(name).cell(row);
      var button = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary py-0", "data-copy": name, text: labels.copy,
        onclick: function () { copyText(text, button); } });
      lines.appendChild(el("dt", { title: (spec.meanings || {})[name] || name, text: self.label(name) }));
      lines.appendChild(el("dd", { "data-line": name }, [el("span", { class: "cr-choice-text", text: text }), " ", button]));
    });
    this.choiceBox.appendChild(lines);
    if (!same && labels.rerun) {
      this.choiceBox.appendChild(el("p", { class: "cr-choice-rerun text-muted", text: filled(labels.rerun, { key: key }) }));
    }
    var picture = this.pictureOf(row);
    if (picture) {
      this.choiceBox.appendChild(el("details", { class: "cr-choice-picture" }, [el("summary", { text: labels.picture }), picture]));
    }
  };

  /* The picture of a row, where the table has pictures and the row one. */
  Frame.prototype.pictureOf = function (row) {
    var pictures = this.spec.pictures;
    if (!pictures || !this.table.has(pictures.column)) { return null; }
    var cell = this.table.column(pictures.column).cell(row), file = pictures.files[cell];
    return file ? el("img", { class: "cr-picture", loading: "lazy", src: pictures.folder + "/" + encodeURIComponent(file),
      alt: this.labels.picture + ": " + this.table.key(row) }) : null;
  };

  Frame.prototype.sortBy = function (name, add) {
    /* One click sorts by the column, a second turns the order, a third
     * takes the column out of the sort. With Shift the column is added to
     * the columns already sorted by; without, it replaces them. */
    var sort = this.state.sort, at = -1;
    sort.forEach(function (s, i) { if (s.column === name) { at = i; } });
    var next = at < 0 ? "asc" : sort[at].dir === "asc" ? "desc" : null;
    if (add) {
      if (at < 0) { sort.push({ column: name, dir: "asc" }); }
      else if (next) { sort[at].dir = next; }
      else { sort.splice(at, 1); }
    } else {
      this.state.sort = next ? [{ column: name, dir: next }] : [];
    }
    this.refresh();
  };

  Frame.prototype.reset = function () {
    this.state = E.startingState(this.spec);
    clearBoxes(this);
    this.closePanel();
    this.hideDetail();
    this.refresh();
  };

  Frame.prototype.includeRows = function (rows) {
    if (rows.length > MANY && !window.confirm("Include " + rows.length + " rows of this table in the final report?")) { return; }
    for (var i = 0; i < rows.length; i++) {
      selection.set(this.spec.id, this.table.key(rows[i]), true, finalCells(this.spec.id, rows[i]));
    }
    remember();
    this.redraw();
  };

  Frame.prototype.includeDefault = function () {
    var self = this, start = this.effective(E.startingState(this.spec));
    ensureColumns(this.spec.id, E.columnsNeeded(start).concat(this.spec.key, this.spec.final_columns), function (problem) {
      if (problem) { self.fail(problem); return; }
      self.includeRows(E.evaluate(self.table, start));
    });
  };

  Frame.prototype.closePanel = function () { this.open = null; this.panel.hidden = true; clear(this.panel); };

  /* The chooser: every column of the source table, shown or not. */
  Frame.prototype.toggleChooser = function () {
    var self = this;
    if (this.open === "columns") { this.closePanel(); return; }
    this.open = "columns"; clear(this.panel); this.panel.hidden = false;
    var list = el("div", { class: "rt-columns" });
    var search = el("input", { type: "search", class: "form-control form-control-sm", placeholder: "Find a column", "aria-label": "Find a column" });
    function fill() {
      var want = search.value.toLowerCase();
      clear(list);
      self.spec.columns.forEach(function (name) {
        if (want && name.toLowerCase().indexOf(want) < 0 && self.label(name).toLowerCase().indexOf(want) < 0) { return; }
        var box = el("input", { type: "checkbox", "data-column": name, onchange: function () {
          var at = self.state.shown.indexOf(name);
          if (box.checked && at < 0) { self.state.shown.push(name); }
          if (!box.checked && at >= 0) { self.state.shown.splice(at, 1); }
          self.refresh();
        } });
        box.checked = self.state.shown.indexOf(name) >= 0;
        list.appendChild(el("label", { title: (self.spec.meanings || {})[name] || "" }, [box, " " + self.label(name),
          self.label(name) !== name ? el("span", { class: "rt-name", text: " " + name }) : ""]));
      });
    }
    search.addEventListener("input", fill);
    this.panel.appendChild(el("div", { class: "rt-panel-head" }, [
      el("strong", { text: "Columns of this table (" + this.spec.columns.length + ")" }), search,
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "all-columns", text: "Show every column",
        onclick: function () { self.state.shown = self.spec.columns.slice(); self.refresh(); fill(); } }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "start-columns", text: "Starting columns",
        onclick: function () { self.state.shown = E.startingState(self.spec).shown; self.refresh(); fill(); } }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text: "Close", onclick: function () { self.closePanel(); } })
    ]));
    this.panel.appendChild(list);
    fill();
  };

  /* The filter of one column: a list of its values when they are few, a
   * range for numbers, text otherwise. */
  Frame.prototype.toggleFilter = function (name) {
    var self = this;
    if (this.open === name) { this.closePanel(); return; }
    this.open = name; clear(this.panel); this.panel.hidden = false;
    ensureColumns(this.spec.id, [name], function (problem) {
      if (problem) { self.fail(problem); return; }
      var column = self.table.column(name), now = self.state.filters[name] || null;
      var body = el("div", { class: "rt-filter-body" }), read;
      if (column.values.length <= LIST) {
        var boxes = [];
        column.counts().forEach(function (entry) {
          var box = el("input", { type: "checkbox", value: entry.value });
          box.checked = !now || (now.kind === "in" ? now.values.indexOf(entry.value) >= 0
                                : now.kind === "not_in" ? now.values.indexOf(entry.value) < 0 : true);
          boxes.push(box);
          body.appendChild(el("label", {}, [box, " " + (entry.value === "" ? "(empty)" : entry.value),
            el("span", { class: "rt-name", text: " " + entry.count })]));
        });
        body.insertBefore(el("div", { class: "rt-allnone" }, [
          el("button", { type: "button", class: "btn btn-sm btn-link", text: "all", onclick: function () { boxes.forEach(function (b) { b.checked = true; }); } }),
          el("button", { type: "button", class: "btn btn-sm btn-link", text: "none", onclick: function () { boxes.forEach(function (b) { b.checked = false; }); } })
        ]), body.firstChild);
        read = function () {
          var values = boxes.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
          return values.length === boxes.length ? null : { kind: "in", values: values };
        };
      } else if (column.isNumeric()) {
        var min = el("input", { type: "number", step: "any", class: "form-control form-control-sm", "data-part": "min", "aria-label": "at least" });
        var max = el("input", { type: "number", step: "any", class: "form-control form-control-sm", "data-part": "max", "aria-label": "at most" });
        var keep = el("input", { type: "checkbox", "data-part": "words" });
        if (now && now.kind === "range") { min.value = now.min === null || now.min === undefined ? "" : now.min; max.value = now.max === null || now.max === undefined ? "" : now.max; }
        keep.checked = !(now && now.words === "drop");
        body.appendChild(el("label", {}, ["at least ", min]));
        body.appendChild(el("label", {}, ["at most ", max]));
        body.appendChild(el("label", {}, [keep, " keep the rows that hold no number"]));
        read = function () {
          if (min.value === "" && max.value === "") { return null; }
          return { kind: "range", min: min.value === "" ? null : Number(min.value), max: max.value === "" ? null : Number(max.value),
                   words: keep.checked ? "keep" : "drop" };
        };
      } else {
        var text = el("input", { type: "search", class: "form-control form-control-sm", "data-part": "text", placeholder: "contains", "aria-label": "contains" });
        if (now && now.kind === "contains") { text.value = now.text; }
        body.appendChild(el("label", {}, ["contains ", text]));
        read = function () { return text.value === "" ? null : { kind: "contains", text: text.value }; };
      }
      function apply() {
        var filter = read();
        if (filter) { self.state.filters[name] = filter; } else { delete self.state.filters[name]; }
        self.closePanel();
        self.refresh();
      }
      body.addEventListener("keydown", function (ev) { if (ev.key === "Enter") { apply(); } });
      self.panel.appendChild(el("div", { class: "rt-panel-head" }, [
        el("strong", { text: "Filter: " + self.label(name) }),
        el("span", { class: "rt-name", text: column.values.length + " distinct values in " + self.table.rows + " rows" }),
        el("button", { type: "button", class: "btn btn-sm btn-primary", "data-act": "apply", text: "Apply", onclick: apply }),
        el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "clear", text: "No filter on this column",
          onclick: function () { delete self.state.filters[name]; self.closePanel(); self.refresh(); } }),
        el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text: "Close", onclick: function () { self.closePanel(); } })
      ]));
      self.panel.appendChild(body);
    });
  };

  /* Goes to a row of the table: the row opened and in view. Where the view
   * leaves it out the table goes back to the view that shows every row. */
  Frame.prototype.goTo = function (row) {
    var self = this, key = this.table.key(row);
    function there() {
      var at = self.rows.indexOf(row);
      if (at < 0) { return; }
      self.scroll.scrollTop = Math.max(0, (at - 3) * self.rowHeight());
      if (self.detail !== row) { self.showDetail(row); } else { self.draw(); }
      self.root.scrollIntoView({ block: "start", behavior: "instant" });
      self.wentTo = key;
    }
    if (this.rows.indexOf(row) >= 0) { there(); return; }
    this.state.filters = {}; clearBoxes(this);
    var ready = this.drawCounter;
    this.drawCounter = function () { self.drawCounter = ready; self.drawCounter(); window.setTimeout(there, 0); };
    this.refresh();
  };

  Frame.prototype.hideDetail = function () { this.detail = -1; this.detailBox.hidden = true; clear(this.detailBox); };

  /* Every column of one row, shown or not. */
  Frame.prototype.showDetail = function (row) {
    var self = this;
    if (this.detail === row) { this.hideDetail(); this.draw(); return; }
    this.detail = row;
    var loaded = this.spec.columns.filter(function (name) { return self.table.has(name); });
    var rest = this.spec.columns.length - loaded.length;
    clear(this.detailBox); this.detailBox.hidden = false;
    var head = el("div", { class: "rt-panel-head" }, [
      el("strong", { text: "Row " + this.table.key(row) + ": " + loaded.length + " of " + this.spec.columns.length + " columns" }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text: "Close", onclick: function () { self.hideDetail(); self.draw(); } })
    ]);
    if (rest) {
      head.insertBefore(el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "load-all",
        text: "Load the other " + rest + " columns", onclick: function () {
          ensureColumns(self.spec.id, self.spec.columns, function (problem) {
            if (problem) { self.fail(problem); return; }
            self.detail = -1; self.showDetail(row);
          });
        } }), head.lastChild);
    }
    var list = groupedCells(this.form, this.labels, loaded, function (name) { return self.label(name); },
      function (name) { return self.table.column(name).cell(row); });
    this.detailBox.appendChild(head);
    var picture = this.pictureOf(row);
    if (picture) { this.detailBox.appendChild(picture); }
    this.detailBox.appendChild(list);
    this.drawBlocks(row);
    this.draw();
  };

  /* The cells of one row as a list under the headings the form gives (a
   * column under the first group one of whose names it fits, a * for any
   * text), the rest under a last heading; without groups, one list. What must be read
   * with a cell (rule remarks) stands beneath it. */
  function groupedCells(form, labels, names, labelOf, valueOf) {
    var groups = (form.detail || []).map(function (g) {
      return { heading: g.heading, names: [], tests: g.patterns.map(function (p) {
        return new RegExp("^" + p.split("*").map(function (s) { return s.replace(/[^A-Za-z0-9_]/g, "\\$&"); }).join(".*") + "$");
      }) };
    });
    var other = { heading: labels.detail_other, names: [] };
    names.forEach(function (name) {
      var mine = groups.filter(function (g) { return g.tests.some(function (t) { return t.test(name); }); })[0] || other;
      mine.names.push(name);
    });
    var list = el("dl", { class: "rt-cells" });
    groups.concat([other]).forEach(function (g) {
      if (!g.names.length) { return; }
      if (groups.length) { list.appendChild(el("div", { class: "rt-cells-group", "data-group": g.heading, text: g.heading })); }
      g.names.forEach(function (name) {
        list.appendChild(el("dt", { title: name, text: labelOf(name) }));
        list.appendChild(el("dd", { text: valueOf(name) }));
        var remark = remarkNode(form, name, valueOf, "dd");
        if (remark) { list.appendChild(remark); }
      });
    });
    return list;
  }

  /* What the outside services said of the opened row, one block per
   * service, under its columns. The blocks are loaded when a row is first
   * opened. */
  Frame.prototype.drawBlocks = function (row) {
    var self = this, blocks = this.spec.blocks;
    if (!blocks) { return; }
    var box = el("div", { class: "rt-blocks", "data-blocks": blocks.id }, [
      el("div", { class: "rt-cells-group", text: this.labels.blocks })]);
    this.detailBox.appendChild(box);
    ensureColumns(blocks.id, blocks.services, function (problem) {
      if (problem) { self.fail(problem); return; }
      if (self.detail !== row) { return; }
      blocks.services.forEach(function (service) {
        box.appendChild(blockOf(service, JSON.parse(tables[blocks.id].column(service).cell(row)), self.labels));
      });
    });
  };

  /* A value of a block: in its style where it has one. Every text of a
   * block is written as text, never as markup. */
  function blockValue(text, style) {
    return style && LOOK[style] ? el("span", { class: LOOK[style], text: text }) : document.createTextNode(text);
  }

  /* The block of one service for one row: its rows, or, where the service
   * gave no answer, the state and the reason. */
  function blockOf(service, block, labels) {
    var node = el("section", { class: "rt-block", "data-service": service, "data-state": block.state }, [
      el("div", { class: "rt-block-head", text: block.heading })]);
    if (!block.rows.length) {
      node.appendChild(el("p", { class: "rt-block-state",
        text: block.state + (block.note && !isWord(block.note) ? ": " + block.note : "") }));
      return node;
    }
    var list = el("dl", { class: "rt-cells rt-block-rows" });
    block.rows.forEach(function (r) {
      if (r.k === "row") {
        list.appendChild(el("dt", { text: r.l }));
        list.appendChild(el("dd", {}, [blockValue(r.v, r.s)].concat(
          r.t ? [el("span", { class: "rt-block-after", text: " " + r.t })] : [])));
      } else if (r.k === "para") {
        list.appendChild(el("dt", { text: r.l }));
        list.appendChild(el("dd", { class: "rt-block-para", text: r.v }));
      } else if (r.k === "fold") {
        var head = r.h.length ? r.h : [labels.blocks_field, labels.blocks_value];
        list.appendChild(el("dd", { class: "rt-block-fold" }, [el("details", {}, [
          el("summary", { text: r.l }),
          el("table", { class: "table table-sm rt-block-table" }, [
            el("thead", {}, [el("tr", {}, head.map(function (h) { return el("th", { text: h }); }))]),
            el("tbody", {}, r.r.map(function (cells) {
              return el("tr", {}, cells.map(function (c) { return el("td", {}, [blockValue(c.v, c.s)]); }));
            }))])])]));
      } else if (r.k === "foot") {
        list.appendChild(el("dd", { class: "rt-block-foot", text: r.v }));
      }
    });
    node.appendChild(list);
    return node;
  }

  /* ------------------------------------------------------------------ */
  /* the row of controls of a form, and the chosen row                   */
  /* ------------------------------------------------------------------ */

  function linkButton(act, words, click, title) {
    return el("button", { type: "button", class: "cr-link", "data-act": act, title: title || null, text: words, onclick: click });
  }
  function menuButton(act, words, click, title) {
    return el("button", { type: "button", class: "cr-menu-item", "data-act": act, title: title || null, text: words, onclick: click });
  }

  /* The place behind "How to read this" where a table says which values are
   * in force. */
  function inForceBox(id) { return document.querySelector('[data-inforce="' + id + '"]') || el("div"); }

  /* The link that opens what a table is, how it is read, where it is from and
   * the values in force. */
  function howButton(id) {
    var box = document.getElementById("how-" + id);
    if (!box) { return null; }
    var button = linkButton("how", manifest.labels.how, function () {
      box.hidden = !box.hidden;
      button.setAttribute("aria-expanded", box.hidden ? "false" : "true");
      window.dispatchEvent(new Event("resize"));
    });
    button.setAttribute("aria-expanded", "false");
    return button;
  }

  /* The menu that takes rows into the final report or out of it. */
  function selectMenu(choices) {
    var menu = el("details", { class: "cr-menu" }, [el("summary", { text: manifest.labels.select }), el("div", { class: "cr-menu-box" }, choices.filter(Boolean))]);
    menu.addEventListener("click", function (ev) { if (ev.target.tagName === "BUTTON") { menu.open = false; } });
    return menu;
  }

  /* The one line above the rows of a table: its controls, those with no room
   * behind "More filters"; at the right the counter, the menu that takes rows
   * into the final report, and the links. `frame` sets a control with
   * setControl(name, value); what was built is kept in frame.controls. */
  function controlLine(frame, controls, labels, choices, links) {
    var words = manifest.labels, more = null, rest = controls.filter(function (c) { return c.place === "more"; });
    frame.controls = {};
    var line = el("div", { class: "cr-line" }, controlNodes(frame, controls.filter(function (c) { return c.place !== "more"; }), labels));
    if (rest.length) {
      more = el("div", { class: "cr-more", hidden: "hidden" }, controlNodes(frame, rest, labels));
      var button = el("button", { type: "button", class: "cr-button", "data-act": "more-filters", "aria-expanded": "false", text: words.more_filters,
        onclick: function () { more.hidden = !more.hidden; button.setAttribute("aria-expanded", more.hidden ? "false" : "true"); } });
      line.appendChild(button);
    }
    line.appendChild(el("span", { class: "cr-right" }, [frame.counter, frame.excludedCount || null, selectMenu(choices)].concat(links, [howButton(frame.spec.id)])));
    return el("div", { class: "cr-controls" }, [line, more]);
  }

  /* The controls of a form, each with its words before it. */
  function controlNodes(frame, controls, labels) {
    return controls.map(function (c) {
      var parts = controlParts(frame, c, labels);
      if (c.kind === "show") { return el("span", { class: "ev-control", title: labels.show }, parts); }
      return el("span", { class: "ev-control" }, [el("span", { class: "text-muted", text: c.label, title: c.about })].concat(parts));
    });
  }

  /* The controls of a form as a panel, one under the other, with the
   * button that returns to the starting view: the panel beside the cards
   * of a browser. */
  function controlPanel(frame, form, labels) {
    var panel = el("aside", { class: "ev-filters vb-panel", "aria-label": labels.filters });
    frame.controls = {};
    panel.appendChild(el("div", { class: "vb-panel-head" }, [el("strong", { text: labels.filters }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-primary", "data-act": "reset", text: "Reset view",
        title: "Back to the starting view: its rows and its order", onclick: function () { frame.reset(); } })]));
    form.controls.forEach(function (c) {
      panel.appendChild(el("div", { class: "vb-control", "data-kind": c.kind }, [
        el("div", { class: "vb-control-label", title: c.about || null, text: c.kind === "show" ? labels.show : c.label })
      ].concat(controlParts(frame, c, labels))));
    });
    return panel;
  }

  /* What one control is made of, after its label: the buttons of a set of
   * show buttons or of steps, the box of a number with the buttons that
   * fill it, a list of ticks, the box of a text. What was built is kept in
   * frame.controls. */
  function controlParts(frame, c, labels) {
    if (c.kind === "show") {
      var group = el("div", { class: "btn-group btn-group-sm", role: "group", "data-control": c.name });
      c.buttons.forEach(function (b, i) {
        group.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-show": String(i), title: b.about,
          text: b.label, onclick: function () { frame.setControl(c.name, i); } }));
      });
      frame.controls[c.name] = { control: c, group: group };
      return [group];
    }
    if (c.kind === "steps") {
      var steps = el("div", { class: "btn-group btn-group-sm", role: "group", "data-control": c.name });
      c.values.forEach(function (v) {
        steps.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-value": String(v), text: String(v),
          onclick: function () { frame.setControl(c.name, v); } }));
      });
      frame.controls[c.name] = { control: c, group: steps };
      return [steps];
    }
    if (c.kind === "ticks") {
      /* A list of ticks holds the values of its column: it is filled once
       * the column is loaded (fillTicks). */
      var list = el("div", { class: "vb-ticks", "data-control": c.name });
      var ticks = { control: c, list: list, boxes: null };
      frame.controls[c.name] = ticks;
      return [el("span", { class: "vb-allnone" }, [
        el("button", { type: "button", class: "btn btn-sm btn-link p-0", "data-act": "ticks-all", text: labels.ticks_all,
          onclick: function () { frame.setControl(c.name, null); } }), " ",
        el("button", { type: "button", class: "btn btn-sm btn-link p-0", "data-act": "ticks-none", text: labels.ticks_none,
          onclick: function () { frame.setControl(c.name, (ticks.boxes || []).map(function (b) { return b.value; })); } })]), list];
    }
    if (c.kind === "contains") {
      var text = el("input", { type: "search", class: "form-control form-control-sm vb-text", "data-control": c.name,
        "aria-label": c.label, autocomplete: "off" });
      text.addEventListener("input", function () { frame.setControl(c.name, text.value === "" ? null : text.value); });
      frame.controls[c.name] = { control: c, text: text };
      return [text];
    }
    /* A box: the reader types a number, a whole one or, for a lowest
     * and a highest value, any number that is not below zero; the
     * buttons beside it only fill the box. An empty box is "any". */
    var box = el("input", { type: "text", inputmode: E.anyNumber(c) ? "decimal" : "numeric", autocomplete: "off", size: "5",
      class: "form-control form-control-sm ev-box", "data-control": c.name, "aria-label": c.label, placeholder: labels.any,
      title: E.anyNumber(c) ? (labels.any_number || manifest.labels.any_number) : labels.whole_number });
    box.addEventListener("input", function () { typed(frame, c.name, box); });
    var quick = el("div", { class: "btn-group btn-group-sm", role: "group", "data-fill": c.name });
    c.values.forEach(function (v) {
      quick.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-value": String(v),
        text: v === "any" ? labels.any : String(v),
        onclick: function () { box.value = v === "any" ? "" : String(v); typed(frame, c.name, box); } }));
    });
    frame.controls[c.name] = { control: c, box: box };
    return c.place === "more" ? [box, quick] : [box];
  }

  /* Fills the lists of ticks of a frame whose columns are loaded: one tick
   * per value of the column, or per term where the cells hold several, each
   * with the number of rows of the table that carry it, the commonest
   * first. A list is filled once. */
  function fillTicks(frame) {
    Object.keys(frame.controls).forEach(function (name) {
      var held = frame.controls[name], c = held.control;
      if (c.kind !== "ticks" || held.boxes || !frame.table.has(c.column)) { return; }
      var counts = Object.create(null), order = [];
      frame.table.column(c.column).counts().forEach(function (entry) {
        var terms = c.split ? entry.value.split(c.split) : [entry.value];
        terms.forEach(function (term, i) {
          if (terms.indexOf(term) !== i) { return; }
          if (!(term in counts)) { counts[term] = 0; order.push(term); }
          counts[term] += entry.count;
        });
      });
      order.sort(function (a, b) { return counts[b] - counts[a] || E.naturalCompare(a, b); });
      held.boxes = order.map(function (value) {
        var box = el("input", { type: "checkbox", "data-value": value });
        box.value = value;
        box.checked = true;
        box.addEventListener("change", function () {
          var off = held.boxes.filter(function (b) { return !b.checked; }).map(function (b) { return b.value; });
          frame.setControl(name, off.length ? off : null);
        });
        held.list.appendChild(el("label", { class: "vb-tick", title: value }, [box,
          el("span", { class: "vb-tick-text", text: value === "" ? "(empty)" : shownAs(frame.form.styles, c.column, value) }),
          el("span", { class: "rt-name", text: thousands(counts[value]) })]));
        return box;
      });
    });
  }

  /* What a reader typed into a box: empty is any, a number of the kind
   * the control takes is its value; anything else is marked and changes
   * nothing. */
  function typed(frame, name, box) {
    var text = box.value.trim(), control = frame.controls[name].control;
    var number = E.anyNumber(control) ? /^(\d+\.?\d*|\.\d+)$/ : /^\d+$/;
    if (text !== "" && !number.test(text)) { box.classList.add("is-invalid"); return; }
    box.classList.remove("is-invalid");
    frame.setControl(name, text === "" ? null : Number(text));
  }

  /* The controls show the values in force, as `read` reads them back
   * from the filters. */
  function showControls(frame, read) {
    Object.keys(frame.controls).forEach(function (name) {
      var held = frame.controls[name], c = held.control;
      if (c.kind === "show") {
        Array.prototype.forEach.call(held.group.children, function (b, i) { b.classList.toggle("active", i === read.show); });
      } else if (c.kind === "steps") {
        Array.prototype.forEach.call(held.group.children, function (b) {
          b.classList.toggle("active", Number(b.getAttribute("data-value")) === read.values[name]);
        });
      } else if (c.kind === "ticks") {
        var off = read.values[name] || [];
        (held.boxes || []).forEach(function (b) { b.checked = off.indexOf(b.value) < 0; });
      } else if (c.kind === "contains") {
        var wanted = read.values[name] === null ? "" : read.values[name];
        if (held.text.value !== wanted) { held.text.value = wanted; }
      } else {
        /* A box whose text is not a number of its kind keeps what was
         * typed, marked; the line of the values in force says what holds.
         * A text that reads as the value in force is left as typed ("0."
         * on the way to "0.5"). */
        var value = read.values[name] === null ? "" : String(read.values[name]), text = held.box.value.trim();
        var same = text === value || (text !== "" && value !== "" && Number(text) === Number(value));
        if (!held.box.classList.contains("is-invalid") && !same) { held.box.value = value; }
      }
    });
  }

  function clearBoxes(frame) {
    Object.keys(frame.controls).forEach(function (name) {
      if (frame.controls[name].box) { frame.controls[name].box.classList.remove("is-invalid"); frame.controls[name].box.value = ""; }
      if (frame.controls[name].text) { frame.controls[name].text.value = ""; }
    });
  }

  /* The tables that show the rows of the row chosen in a table. */
  function followers(tableId) {
    return manifest.tables.filter(function (t) {
      return t.status === "built" && t.form && t.form.follows && t.form.follows.table === tableId && frames[t.id];
    });
  }

  /* The tables some of whose columns follow the row chosen in a table. */
  function dependents(tableId) {
    return manifest.tables.filter(function (t) {
      return t.status === "built" && t.following && t.following.table === tableId && frames[t.id];
    });
  }

  /* The columns of a table that follow a choice, as they read for the row
   * that is chosen now: those the table holds are loaded again for that
   * row, the cells saved with its included rows are taken from them, and
   * the table is drawn again. An included row stays included: it is the
   * same finding, read under another row of the other table. */
  function followChoice(t) {
    var table = tables[t.id];
    var names = t.following.columns.filter(function (name) { return table.has(name); });
    ensureColumns(t.id, names.concat(t.key, t.final_columns), function (problem) {
      if (problem) { frames[t.id].fail(problem); return; }
      selection.keys(t.id).forEach(function (k) {
        var row = table.rowOf(k);
        if (row >= 0) { selection.set(t.id, k, true, finalCells(t.id, row)); }
      });
      selection.excludedKeys(t.id).forEach(function (k) {
        var row = table.rowOf(k);
        if (row >= 0) { selection.exclude(t.id, k, true, finalCells(t.id, row), selection.reason(t.id, k)); }
      });
      remember();
      frames[t.id].hideDetail();
      frames[t.id].refresh();
    });
  }

  /* The charts that mark rows by a table that follows a choice. */
  function lostAgain() {
    Object.keys(drawnCharts).forEach(function (id) { var c = drawnCharts[id]; if (c.ready) { c.withLost(function () { c.draw(); }); } });
  }

  /* A chosen row that is no longer in its loaded table: the report starts on its own again, and
   * the final report says so until the reader accepts it or chooses another. */
  function stillThere(tableId) {
    if (chosen[tableId] === undefined || tables[tableId].rowOf(chosen[tableId]) >= 0) { return; }
    selection.gone[tableId] = chosen[tableId];
    delete chosen[tableId];
    followers(tableId).forEach(function (t) { if (frames[t.id]) { frames[t.id].hideDetail(); frames[t.id].refresh(); } });
    dependents(tableId).forEach(followChoice);
    lostAgain();
    if (panels) { panels.chosen(tableId); }
  }

  /* Chooses a row. The included and excluded rows of the tables that follow keep their marks: those that
   * belong to another row are not in the final report, which says so on the screen (drawOthers), and
   * are in it again when their row is chosen. */
  function setChoice(tableId, key) {
    if (key === chosenKey(tableId)) { return; }
    chosen[tableId] = key;
    delete selection.gone[tableId];
    remember();
    if (frames[tableId]) { frames[tableId].draw(); frames[tableId].drawChoice(); }
    followers(tableId).forEach(function (t) { frames[t.id].hideDetail(); frames[t.id].refresh(); });
    dependents(tableId).forEach(followChoice);
    lostAgain();
    drawCounts();
    if (panels) { panels.chosen(tableId); }
  }

  /* ------------------------------------------------------------------ */
  /* a table shown as events                                             */
  /* ------------------------------------------------------------------ */

  var LOOK = { strong: "badge bg-danger", warm: "badge bg-warning text-dark", good: "badge bg-success",
               cool: "badge bg-primary", plain: "badge bg-secondary", text: "" };

  function isWord(text) { return !!manifest.words[text]; }

  /* A whole number with its thousands marked; any other cell as it is. */
  function thousands(text) {
    var t = String(text).trim();
    return /^\d+$/.test(t) ? t.replace(/\B(?=(\d{3})+(?!\d))/g, ",") : String(text);
  }

  function styleOf(styles, column, value) { return ((styles || {})[column] || {})[value] || null; }

  function shownAs(styles, column, value) {
    var style = styleOf(styles, column, value), of = (styles || {})[column];
    if (style || !of || isWord(value)) { return style ? style.shown_as : value; }
    return E.wordsInside(of, value);
  }

  function badgeNode(styles, column, value, title) {
    var style = styleOf(styles, column, value);
    return el("span", { class: LOOK[style ? style.style : "plain"] || "ev-words", title: title || null,
      text: style ? style.shown_as : value });
  }

  function withUnit(form, column, text) {
    return ((form.before || {})[column] ? form.before[column] + " " : "") + thousands(text) + ((form.units || {})[column] ? " " + form.units[column] : "");
  }

  /* The cells among `columns` that state something, each with its unit
   * and in the words of the report, on one small line. */
  function smallLine(form, styles, columns, get) {
    var parts = [], own = [];
    columns.forEach(function (c) {
      var text = get(c);
      if (!isWord(text)) { ((form.before || {})[c] ? own : parts).push(withUnit(form, c, shownAs(styles, c, text))); }
    });
    /* A cell with words before it stands on a line of its own. */
    return parts.length + own.length ? el("div", { class: "small text-muted" + (own.length ? " ev-lines" : "") },
      (parts.length ? [el("div", { text: parts.join(" · ") })] : []).concat(own.map(function (t) { return el("div", { text: t }); }))) : null;
  }

  function locusText(chromosome, start, end) {
    var text = chromosome + ":" + thousands(start);
    return (end === undefined || isWord(end) || end === start) ? text : text + "-" + thousands(end);
  }

  /* The address of an IGV page of the report, opened at a place. */
  function pageAddress(link, page, chromosome, position) {
    var at = isNaN(E.toNumber(position)) ? "" : "#at=" + encodeURIComponent(chromosome) + ":" + encodeURIComponent(position);
    return link.folder + "/" + encodeURIComponent(page) + at;
  }

  function hasPage(link, page) { return !!page && page !== link.none && !isWord(page); }

  /* One end with its page: {label, locus, href}; href is null where no
   * page was built for it. */
  function pageSide(link, page, chromosome, position, label) {
    return { label: label, locus: chromosome + (isNaN(E.toNumber(position)) ? "" : ":" + thousands(position)),
             href: link && hasPage(link, page) ? pageAddress(link, page, chromosome, position) : null,
             none: (link && link.none) || "no page built" };
  }

  /* Two IGV pages side by side over the report, as the myeloma report
   * shows the two breakends of an event; each can be opened on its own. */
  function openPair(title, sides) {
    var old = document.getElementById("igv-pair");
    if (old) { old.parentNode.removeChild(old); }
    var panes = sides.map(function (side, i) {
      var head = el("div", { class: "ev-pair-head" }, [el("strong", { text: side.label }),
        el("span", { class: "text-muted", text: " " + side.locus + " " })]);
      if (!side.href) {
        return el("div", { class: "ev-pair-pane", "data-side": String(i) }, [head,
          el("p", { class: "ev-pair-none", text: side.none + " · " + side.locus })]);
      }
      head.appendChild(el("a", { href: side.href, target: "_blank", rel: "noopener", text: "open in a tab of its own" }));
      return el("div", { class: "ev-pair-pane", "data-side": String(i) }, [head,
        el("iframe", { src: side.href, title: side.label + " " + side.locus })]);
    });
    function close() { var box = document.getElementById("igv-pair"); if (box) { box.parentNode.removeChild(box); } }
    document.body.appendChild(el("div", { id: "igv-pair", class: "ev-pair", role: "dialog", "aria-label": title }, [
      el("div", { class: "ev-pair-bar" }, [el("strong", { text: title }),
        el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "pair-close", text: "Close", onclick: close })]),
      el("div", { class: "ev-pair-panes" }, panes)
    ]));
  }

  /* The cell of a form, of whatever kind. `get` gives the text of a
   * column for the row or the record that is drawn; `ctx` says what else
   * the kind needs:
   *   form     the form of the table (units, labels)
   *   styles   how the values of the columns are drawn
   *   links    {column: link}: the links of the table the columns are of
   *   title    what the cell is about, for a pair of pages
   *   print    true in the list of excluded rows: the reason of a flag in
   *            words, not under the pointer
   * What must be read with the first column (rule remarks) stands beneath. */
  function formCell(cell, get, ctx) {
    var td = drawnCell(cell, get, ctx), remark = cell.columns.length ? remarkNode(ctx.form, cell.columns[0], get) : null;
    if (remark) { td.appendChild(remark); }
    return td;
  }

  function drawnCell(cell, get, ctx) {
    var c = cell.columns, form = ctx.form, styles = ctx.styles, td, text, line;
    if (cell.kind === "side") {
      td = el("td", { class: "ev-side" }, [el("strong", { text: get(c[0]) }), " ",
        el("span", { class: "text-muted small", text: isWord(get(c[1])) ? "" : get(c[1]) }),
        el("div", { class: "small text-muted", text: locusText(get(c[2]), get(c[3]), get(c[4])) })]);
      return td;
    }
    if (cell.kind === "breakend") {
      var chromosome = get(c[2]), position = get(c[3]), link = (ctx.links || {})[c[6]];
      td = el("td", { class: "ev-side" }, [el("strong", { text: get(c[0]) }), " ",
        el("span", { class: "text-muted small", text: isWord(get(c[1])) ? "" : get(c[1]) }),
        el("div", { class: "small text-muted", text: locusText(chromosome, position) +
          " (" + thousands(get(c[4])) + "-" + thousands(get(c[5])) + ")" })]);
      if (link && hasPage(link, get(c[6]))) {
        td.appendChild(el("a", { class: "btn btn-outline-primary btn-sm py-0 px-2 ev-igv", target: "_blank", rel: "noopener",
          href: pageAddress(link, get(c[6]), chromosome, position), title: get(c[6]) + " at " + locusText(chromosome, position),
          text: "IGV" }));
      } else {
        td.appendChild(el("span", { class: "small text-muted ev-nopage", text: (link && link.none) || "no page built" }));
      }
      return td;
    }
    if (cell.kind === "pages") {
      td = el("td", { class: "ev-pages" });
      var sides = c.map(function (name) {
        var l = (ctx.links || {})[name];
        return l ? pageSide(l, get(name), get(l.chromosome), get(l.positions[0]), l.text || name) : null;
      }).filter(function (s) { return s; });
      var built = sides.filter(function (s) { return s.href; });
      if (!built.length) {
        td.appendChild(el("span", { class: "small text-muted ev-nopage", text: sides.length ? sides[0].none : "",
          title: sides.map(function (s) { return s.locus; }).join(" / ") }));
      } else if (sides.length === 1) {
        td.appendChild(el("a", { class: "btn btn-outline-primary btn-sm py-0 px-2 ev-igv", href: built[0].href, target: "_blank",
          rel: "noopener", title: built[0].locus, text: "IGV" }));
      } else {
        td.appendChild(el("button", { type: "button", class: "btn btn-outline-primary btn-sm py-0 px-2 ev-igv", text: "IGV",
          title: sides.map(function (s) { return s.locus; }).join(" / "),
          onclick: function (ev) { ev.stopPropagation(); openPair(ctx.title ? ctx.title() : "IGV", sides); } }));
      }
      return td;
    }
    if (cell.kind === "stack") {
      text = get(c[0]);
      td = el("td", isWord(text) ? { class: "small text-muted" } : {}, [withUnit(form, c[0], shownAs(styles, c[0], text))]);
      line = smallLine(form, styles, c.slice(1), get);
      if (line) { td.appendChild(line); }
      return td;
    }
    if (cell.kind === "named") {
      text = get(c[0]);
      if (isWord(text)) { return el("td", { class: "small text-muted", text: text }); }
      td = el("td", { class: "ev-named" }, [el("strong", { text: text })]);
      if (c[1] && !isWord(get(c[1]))) { td.appendChild(document.createTextNode(" ")); td.appendChild(badgeNode(styles, c[1], get(c[1]))); }
      line = smallLine(form, styles, c.slice(2), get);
      if (line) { td.appendChild(line); }
      return td;
    }
    if (cell.kind === "number") {
      text = get(c[0]);
      td = el("td", { class: "text-end" + (isWord(text) ? " small text-muted" : ""), text: withUnit(form, c[0], text) });
      line = isWord(text) ? null : smallLine(form, styles, c.slice(1), get);
      if (line) { td.appendChild(line); }
      return td;
    }
    if (cell.kind === "count") {
      return el("td", { class: "ev-names" }, [thousands(get(c[0])) + " ",
        el("span", { class: "small text-muted", text: isWord(get(c[1])) ? "" : get(c[1]).replace(/,(?=\S)/g, ", ") })]);
    }
    if (cell.kind === "code") {
      text = get(c[0]);
      return isWord(text) ? el("td", { class: "small text-muted", text: text })
                          : el("td", {}, [el("code", { class: "small", text: text })]);
    }
    if (cell.kind === "badge") {
      td = el("td", {}, [badgeNode(styles, c[0], get(c[0]))]);
      line = smallLine(form, styles, c.slice(1), get);
      if (line) { td.appendChild(line); }
      return td;
    }
    if (cell.kind === "flag") {
      td = el("td", { class: "ev-flag" });
      if (get(c[0]) === "yes") {
        td.appendChild(el("span", { class: "badge border text-warning border-warning bg-transparent", title: c[1] ? get(c[1]) : null,
          text: form.labels.flag }));
        if (ctx.print && c[1]) { td.appendChild(el("div", { class: "small text-muted", text: get(c[1]) })); }
      }
      return td;
    }
    if (cell.kind === "index") { return el("td", { class: "text-end", text: String(ctx.index) }); }
    if (cell.kind === "reason") {
      /* What the reader wrote; a row the reader wrote nothing for says so. */
      text = ctx.reason === undefined || ctx.reason === null ? "" : String(ctx.reason);
      return el("td", text === "" ? { class: "small text-muted" } : {}, [text === "" ? ctx.nothing : text]);
    }
    if (cell.kind === "first") {
      /* The first of its columns that states something; where none does,
       * the first as it reads. */
      text = "";
      c.forEach(function (name) { if (text === "" && !isWord(get(name))) { text = get(name); } });
      if (text === "") { text = get(c[0]); }
      return el("td", isWord(text) ? { class: "small text-muted" } : {}, [text]);
    }
    text = c.length ? get(c[0]) : "";
    return el("td", isWord(text) ? { class: "small text-muted" } : {}, [withUnit(form, c[0], shownAs(styles, c[0], text))]);
  }

  function EventFrame(root, spec) {
    this.root = root;
    this.spec = spec;
    this.form = spec.form;
    this.table = tables[spec.id];
    this.isEvents = true;
    this.state = E.startingState(spec);
    this.rows = new Uint32Array(0);
    this.order = [];
    this.limit = this.form.rows_drawn;
    this.picked = null;        // the key of the row that is opened under the table
    this.cells = this.form.cells.row;
    this.ready = false;        // true once the columns are loaded and the rows worked out
    frames[spec.id] = this;    // where the columns are held already, the first drawing asks for the frame of its table
    this.build();
    this.refresh();
  }

  EventFrame.prototype.label = function (name) { return (this.spec.labels || {})[name] || name; };

  EventFrame.prototype.words = function (name, values) {
    var text = this.form.labels[name] || "";
    Object.keys(values || {}).forEach(function (k) { text = text.split("{" + k + "}").join(String(values[k])); });
    return text;
  };

  EventFrame.prototype.build = function () {
    var self = this, form = this.form;
    this.counter = el("span", { class: "text-muted ev-count", role: "status" });
    if (form.findings) {
      this.excludedCount = el("span", { class: "text-muted rt-excluded-count" });
      this.clearButton = clearTriageButton(this);
    }
    var row = controlLine(this, form.controls, form.labels, [
      menuButton("include-shown", form.labels.include_shown, function () { self.includeRows(self.rows); }),
      menuButton("include-none", form.labels.clear, function () { clearIncluded(self.spec); remember(); self.draw(); }),
      this.clearButton], [
      linkButton("reset", manifest.labels.reset, function () { self.reset(); }, "Back to the starting view: its rows and its order")]);
    this.inForce = el("div", { class: "ev-inforce" });
    inForceBox(this.spec.id).appendChild(this.inForce);
    this.message = el("div", { class: "rt-message", hidden: "hidden" });
    this.headRow = el("tr");
    this.body = el("tbody");
    this.more = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary ev-more", "data-act": "more", hidden: "hidden",
      onclick: function () { self.limit += self.form.rows_drawn; self.draw(); } });
    clear(this.root);
    /* The rows stand in a frame of their own, so that the opened event is in
     * view under them; the circle of the genome stands beside it. */
    this.besides = el("div", { class: "ev-body" }, [el("div", { class: "ev-scroll", tabindex: "0" }, [el("table", { class: "table table-sm table-hover align-middle ev-table" },
      [el("thead", {}, [this.headRow]), this.body]), this.more])]);
    [row, this.message, this.besides].forEach(function (n) { self.root.appendChild(n); });
  };

  EventFrame.prototype.fail = Frame.prototype.fail;

  EventFrame.prototype.setControl = function (name, value) {
    E.setControl(this.form.controls, this.state.filters, name, value);
    this.limit = this.form.rows_drawn;
    this.refresh();
  };

  EventFrame.prototype.refresh = function () {
    var self = this;
    ensureColumns(this.spec.id, this.spec.columns, function (problem) {
      if (problem) { self.fail(problem); return; }
      self.rows = E.evaluate(self.table, self.state);
      var group = self.form.columns.group;
      self.order = E.groupOrder(self.rows, group ? self.table.column(group) : null, manifest.words);
      self.ready = true;
      self.drawControls();
      self.drawHead();
      self.draw();
      remember();
      if (panels) { panels.viewed(self); }
    });
  };

  /* The controls show the values in force, read back from the filters. */
  EventFrame.prototype.drawControls = function () {
    showControls(this, E.readControls(this.form.controls, this.state.filters));
    var parts = E.describeView(this.form, this.state.filters, this.spec.labels)
      .concat(E.describeSort(this.form, this.state.sort, this.spec.labels));
    this.inForce.textContent = this.form.labels.in_force + ": " + parts.join(" · ");
    this.root.querySelector('[data-act="reset"]').disabled = E.sameState(this.state, E.startingState(this.spec));
  };

  EventFrame.prototype.redraw = function () { this.draw(); };

  EventFrame.prototype.drawCounter = function () {
    if (this.excludedCount) { drawTriage(this); }
    this.counter.textContent = E.shortCounter(thousands(this.rows.length), thousands(this.table.rows), printing(this.spec.id));
    this.counter.title = this.words("count", { shown: this.rows.length, rows: this.table.rows, included: printing(this.spec.id) });
  };

  EventFrame.prototype.drawHead = function () {
    var self = this, sort = {};
    this.state.sort.forEach(function (s) { sort[s.column] = s.dir === "desc" ? " ▼" : " ▲"; });
    clear(this.headRow);
    this.cells.forEach(function (cell) {
      var th = el("th", { scope: "col", title: cell.about, "data-cell": cell.cell,
        class: cell.kind === "number" ? "text-end" : null });
      if (cell.sort) {
        th.appendChild(el("button", { type: "button", class: "rt-sort", "data-sort": cell.sort.column,
          title: "Sort by this column; a second click turns the order, a third takes the sort away (Shift for a second column)",
          onclick: function (ev) { self.sortBy(cell.sort, ev.shiftKey); } }, [cell.heading + (sort[cell.sort.column] || "")]));
      } else {
        th.textContent = cell.heading;
      }
      self.headRow.appendChild(th);
    });
  };

  /* The first click sorts in the direction the form gives the column, the
   * second turns the order, the third takes the column out of the sort. */
  EventFrame.prototype.sortBy = function (wanted, add) {
    var sort = this.state.sort, at = -1, other = wanted.dir === "asc" ? "desc" : "asc";
    sort.forEach(function (s, i) { if (s.column === wanted.column) { at = i; } });
    var next = at < 0 ? wanted.dir : sort[at].dir === wanted.dir ? other : null;
    if (add) {
      if (at < 0) { sort.push({ column: wanted.column, dir: next }); }
      else if (next) { sort[at].dir = next; }
      else { sort.splice(at, 1); }
    } else {
      this.state.sort = next ? [{ column: wanted.column, dir: next }] : [];
    }
    this.refresh();
  };

  EventFrame.prototype.reset = function () {
    this.state = E.startingState(this.spec);
    this.limit = this.form.rows_drawn;
    this.clearBoxes();
    this.refresh();
  };

  EventFrame.prototype.clearBoxes = function () { clearBoxes(this); };

  EventFrame.prototype.drawChoice = function () { /* a table shown as events has no chosen row */ };

  EventFrame.prototype.hideDetail = function () { /* the opened row stands in its own panel */ };

  /* Takes over a view that was saved with a selection. */
  EventFrame.prototype.take = function (view) {
    this.state.filters = JSON.parse(JSON.stringify(view.filters || {}));
    this.state.sort = JSON.parse(JSON.stringify(view.sort || []));
    this.limit = this.form.rows_drawn;
    this.clearBoxes();
    this.refresh();
  };

  EventFrame.prototype.includeRows = function (rows) {
    if (rows.length > MANY && !window.confirm(this.words("many", { n: rows.length }))) { return; }
    for (var i = 0; i < rows.length; i++) {
      selection.set(this.spec.id, this.table.key(rows[i]), true, finalCells(this.spec.id, rows[i]));
    }
    remember();
    this.draw();
  };

  EventFrame.prototype.context = function (row) {
    var self = this;
    return { form: this.form, styles: this.form.styles, links: this.spec.links || {},
             title: function () { return self.spec.title + ": " + self.table.key(row); } };
  };

  EventFrame.prototype.rowNode = function (row) {
    var self = this, table = this.table, key = table.key(row);
    function get(name) { return table.column(name).cell(row); }
    var tr = el("tr", { class: "ev-row" + (selection.has(this.spec.id, key) ? " rt-in" : "") + (selection.isExcluded(this.spec.id, key) ? " rt-out" : "") + (this.picked === key ? " ev-open" : ""),
      "data-key": key });
    var ctx = this.context(row);
    this.cells.forEach(function (cell) {
      if (cell.kind === "open") {
        var n = cell.columns.length ? get(cell.columns[0]) : "";
        tr.appendChild(el("td", { class: "text-nowrap ev-toggle" }, [el("button", { type: "button", class: "btn btn-sm btn-link p-0",
          "data-act": "open", "aria-pressed": self.picked === key ? "true" : "false",
          text: (self.picked === key ? "▼" : "▶") + (n === "" ? "" : " " + n) })]));
      } else if (cell.kind === "include" && self.form.findings) {
        tr.appendChild(el("td", { class: "text-center rt-include rt-state" }, [el("div", { class: "rt-states" }, stateNodes(self, key, row))]));
      } else if (cell.kind === "include") {
        var box = el("input", { type: "checkbox", class: "form-check-input rt-box", "aria-label": "Include this row in the final report",
          onchange: function () {
            selection.set(self.spec.id, key, box.checked, box.checked ? finalCells(self.spec.id, row) : null);
            remember(); tr.classList.toggle("rt-in", box.checked);
          } });
        box.checked = selection.has(self.spec.id, key);
        tr.appendChild(el("td", { class: "text-center rt-include" }, [box]));
      } else {
        var td = formCell(cell, get, ctx);
        td.setAttribute("data-cell", cell.cell);
        tr.appendChild(td);
      }
    });
    tr.addEventListener("click", function (ev) {
      var tag = ev.target.tagName;
      if (tag === "INPUT" || tag === "A" || (tag === "BUTTON" && ev.target.getAttribute("data-act") !== "open")) { return; }
      self.toggle(row);
    });
    return tr;
  };

  /* Opens a row: it is marked in the table, and the panel under the table
   * draws it and holds its fields. */
  EventFrame.prototype.toggle = function (row) {
    var self = this, source = this.form.made_from;
    this.picked = this.table.key(row);
    function open() { self.draw(); if (panels) { panels.openRow(self, row); } }
    if (!source) { open(); return; }
    ensureColumns(source, specs[source].columns, function (problem) {
      if (problem) { self.fail(problem); return; }
      open();
    });
  };

  /* A list of the cells of a row or a record, each under its label, with
   * what the column means when the pointer rests on the label. */
  function cellList(spec, names, get, styles) {
    var list = el("dl", { class: "rt-cells" });
    names.forEach(function (name) {
      list.appendChild(el("dt", { title: ((spec.meanings || {})[name] || "") + " (" + name + ")", text: (spec.labels || {})[name] || name }));
      list.appendChild(el("dd", { text: shownAs(styles, name, get(name)) }));
    });
    return list;
  }

  /* What an opened row shows: the cells of the event that the row does not
   * draw, then its records, each on a line of its own with both of its
   * ends and a link to the page of each, then every other column of the
   * record. */
  EventFrame.prototype.detailNode = function (row) {
    var self = this, form = this.form, table = this.table, source = form.made_from;
    function get(name) { return table.column(name).cell(row); }
    var drawn = {};
    this.cells.forEach(function (cell) { if (cell.kind !== "flag") { cell.columns.forEach(function (c) { drawn[c] = true; }); } });
    var held = [form.columns.rows, form.columns.sides];
    var rest = this.spec.columns.filter(function (name) { return !drawn[name] && held.indexOf(name) < 0; });
    var box = el("div", { class: "ev-detail-box", "data-detail": table.key(row) }, [cellList(this.spec, rest, get, form.styles)]);
    if (!source || !form.columns.rows || !tables[source]) { return box; }
    var from = tables[source], fromSpec = specs[source];
    var records = get(form.columns.rows).split(",").map(Number);
    var sides = form.columns.sides ? get(form.columns.sides).split(",") : [];
    var cells = form.cells.record, ctx = { form: form, styles: form.record_styles, links: fromSpec.links || {} };
    box.appendChild(el("h4", { class: "ev-detail-title", text: form.titles.records + " (" + records.length + ")" }));
    var lines = el("tbody");
    if (cells.length) {
      box.appendChild(el("div", { class: "table-responsive" }, [el("table", { class: "table table-sm ev-records" }, [
        el("thead", {}, [el("tr", {}, cells.map(function (cell) { return el("th", { scope: "col", title: cell.about, text: cell.heading }); }))]),
        lines])]));
    }
    records.forEach(function (record, i) {
      var first = sides[i] || "a", second = first === "a" ? "b" : "a";
      function of(name) { return from.column(name).cell(record); }
      var shown = {};
      if (cells.length) {
        var line = el("tr", { class: "ev-record", "data-record": String(record) });
        var which = 0;
        cells.forEach(function (cell) {
          /* A cell of an end is drawn for side A of the event, then for
           * side B: the letter in its columns is the record's own. */
          var letter = cell.kind === "breakend" ? (which++ === 0 ? first : second) : "";
          var named = { cell: cell.cell, kind: cell.kind, columns: cell.columns.map(function (c) { return c.replace("?", letter); }) };
          named.columns.forEach(function (c) { shown[c] = true; });
          var td = formCell(named, of, ctx);
          td.setAttribute("data-cell", cell.cell);
          line.appendChild(td);
        });
        lines.appendChild(line);
      }
      var others = fromSpec.columns.filter(function (name) { return !shown[name]; });
      var fold = el("details", { class: "ev-other", "data-record": String(record) }, [
        el("summary", { text: form.titles.other + " (" + others.length + ")" })]);
      var filled = false;
      function fillOthers() { if (!filled) { filled = true; fold.appendChild(cellList(fromSpec, others, of)); } }
      fold.addEventListener("toggle", function () { if (fold.open) { fillOthers(); } });
      if (records.length === 1 || !cells.length) { fold.open = true; fillOthers(); }
      if (cells.length) { lines.appendChild(el("tr", { class: "ev-record-other" }, [el("td", { colspan: cells.length }, [fold])])); }
      else { box.appendChild(fold); }
    });
    return box;
  };

  /* Draws the rows in view, up to the number the form draws at once. */
  EventFrame.prototype.draw = function () {
    var self = this, form = this.form, drawn = 0, total = this.rows.length;
    if (!this.ready) { return; }
    var sizes = form.columns.group_size ? this.table.column(form.columns.group_size) : null;
    clear(this.body);
    for (var g = 0; g < this.order.length && drawn < this.limit; g++) {
      var entry = this.order[g];
      if (entry.group !== null && entry.rows.length > 1) {
        var all = sizes ? Number(sizes.cell(entry.rows[0])) : entry.rows.length;
        this.body.appendChild(el("tr", { class: "ev-group table-light", "data-group": entry.group }, [
          el("td", { colspan: this.cells.length, class: "small" }, [
            el("strong", { text: this.words("group", { group: entry.group }) }), " · " +
            (all > entry.rows.length ? this.words("partners_of", { n: entry.rows.length, m: all })
                                     : this.words("partners", { n: entry.rows.length }))])]));
      }
      for (var i = 0; i < entry.rows.length && drawn < this.limit; i++, drawn++) {
        var row = entry.rows[i];
        this.body.appendChild(this.rowNode(row));
      }
    }
    if (!total) {
      this.body.appendChild(el("tr", { class: "rt-none" }, [el("td", { colspan: this.cells.length, text: form.labels.none_shown })]));
    }
    var left = total - drawn;
    this.more.hidden = left <= 0;
    this.more.textContent = this.words("more", { n: Math.min(left, form.rows_drawn), m: left });
    this.drawCounter();
  };

  /* ------------------------------------------------------------------ */
  /* a chart: vector graphics from one table                             */
  /* ------------------------------------------------------------------ */

  /* The name of the space SVG elements live in, asked of the browser: no file
   * of a report holds an internet address, not even as a name. */
  var SVG = (function () { var box = document.createElement("div"); box.innerHTML = "<svg></svg>"; return box.firstChild.namespaceURI; })();
  var CHART = { mark: "#2a78d6", second: "#eb6834", ink: "#191919", soft: "#666666", grid: "#e7e7e7", band: "#f4f6f8" };
  var PAPER = 718;                 /* the width of a printed A4 page less its margins, in px */

  function svg(tag, attrs, children) {
    var node = document.createElementNS(SVG, tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") { node.textContent = attrs[k]; } else if (attrs[k] !== null) { node.setAttribute(k, attrs[k]); }
    });
    (children || []).forEach(function (c) { if (c) { node.appendChild(c); } });
    return node;
  }

  function said(value) {
    var n = Number(value);
    if (isNaN(n)) { return String(value); }
    return (Math.round(n * 100) / 100).toLocaleString("en-US", { maximumFractionDigits: 2 });
  }

  /* Round numbers from 0 to `end`, about `n` of them. */
  function ticks(end, n) {
    var raw = end / n, base = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
    var step = [1, 2, 5, 10].map(function (m) { return m * base; }).filter(function (s) { return s >= raw; })[0], out = [];
    for (var v = 0; v <= end + step * 1e-6; v += step) { out.push(Math.round(v / step) * step); }
    return out;
  }

  function short(n) {
    return n >= 1e9 ? said(n / 1e9) + "G" : n >= 1e6 ? said(n / 1e6) + "M" : n >= 1e4 ? said(n / 1e3) + "k" : said(n);
  }

  /* How wide a text is in the letters of a chart. */
  var measured = null;
  function wide(text, px) {
    if (!measured) { measured = document.createElement("canvas").getContext("2d"); }
    measured.font = (px || 11) + "px " + (window.getComputedStyle(document.body).fontFamily || "sans-serif");
    return measured.measureText(text).width;
  }

  /* With `once` the chart is drawn a single time, for the final report, at `width` or
   * the width of a printed page, and once() is called. */
  function ChartFrame(root, chart, once, width) {
    var self = this;
    this.root = root; this.chart = chart;
    this.tip = el("div", { class: "ch-tip", hidden: "hidden", role: "status" });
    /* Drawn again for the width it has: when the window changes, and for
     * paper when the page is printed. */
    if (once) { this.paper = true; this.width = width; }
    else { window.addEventListener("resize", function () { self.draw(); }); }
    if (!once) { window.addEventListener("beforeprint", function () { self.paper = true; self.draw(); }); }
    if (!once) { window.addEventListener("afterprint", function () { self.paper = false; self.draw(); }); }
    var needed = Object.keys(chart.columns).map(function (part) { return chart.columns[part]; });
    ensureColumns(chart.data, specs[chart.data].key.concat(needed), function (problem) {
      if (problem) { self.fail(problem); return; }
      self.ready = true;
      self.withLost(function () { self.draw(); if (once) { once(); } });
    });
  }

  ChartFrame.prototype.fail = function (file) {
    clear(this.root);
    this.root.appendChild(el("p", { class: "cr-empty", text: "The data file data/" + file + " could not be loaded. The chart is not drawn." }));
  };

  /* The rows whose name is in the other table with the first number below the
   * second. The columns that follow the row the reader chose are read as they
   * read for it. */
  ChartFrame.prototype.withLost = function (done) {
    var self = this, lost = this.chart.lost;
    this.lost = Object.create(null);
    if (!lost || !specs[lost.table] || specs[lost.table].status !== "built") { done(); return; }
    ensureColumns(lost.table, [lost.key, lost.less, lost.than], function (problem) {
      if (!problem) {
        var t = tables[lost.table], key = t.column(lost.key), less = t.column(lost.less), than = t.column(lost.than);
        self.lost = Object.create(null);
        for (var r = 0; r < t.rows; r++) {
          var a = E.toNumber(less.cell(r)), b = E.toNumber(than.cell(r));
          if (a < b) { self.lost[key.cell(r)] = less.cell(r) + " of " + than.cell(r); }
        }
      }
      done();
    });
  };

  ChartFrame.prototype.cells = function (part) {
    var name = this.chart.columns[part], table = tables[this.chart.data];
    if (!name) { return null; }
    var column = table.column(name), out = [];
    for (var r = 0; r < table.rows; r++) { out.push(column.cell(r)); }
    return out;
  };

  ChartFrame.prototype.numbers = function (part) {
    var cells = this.cells(part);
    return cells ? cells.map(function (c) { return E.toNumber(c); }) : null;
  };

  ChartFrame.prototype.marked = function (part) {
    var text = this.chart.values[part], n = text === undefined ? NaN : E.toNumber(text);
    return isNaN(n) ? null : { value: n, label: this.chart.labels[part] };
  };

  ChartFrame.prototype.draw = function () {
    if (!this.ready) { return; }
    var width = this.width || (this.paper ? PAPER : this.root.clientWidth);
    if (!width) { return; }
    clear(this.root);
    this.drawn = { shape: this.chart.shape, width: width };
    this["draw_" + this.chart.shape](width);
    this.root.appendChild(this.tip);
    this.tip.hidden = true;
  };

  /* The box under the pointer: lines of [label, value]. */
  ChartFrame.prototype.show = function (x, y, title, lines) {
    var tip = this.tip;
    clear(tip); tip.hidden = false;
    tip.appendChild(el("strong", { text: title }));
    lines.forEach(function (l) { tip.appendChild(el("div", {}, [el("span", { class: "ch-tip-label", text: l[0] + " " }), l[1]])); });
    var left = Math.min(Math.max(0, x + 12), this.root.clientWidth - tip.offsetWidth - 2);
    if (left < x + 8 && x - tip.offsetWidth - 12 >= 0) { left = x - tip.offsetWidth - 12; }
    tip.style.left = left + "px";
    tip.style.top = Math.max(0, y - tip.offsetHeight - 10) + "px";
  };

  ChartFrame.prototype.hide = function () { this.tip.hidden = true; };

  /* A line across a plot at a value of the vertical axis, with its words and
   * its number at the left end, clear of the marks. */
  function level(at, x0, x1, dashed, words, above, from) {
    return svg("g", { class: "ch-level", "data-dashed": dashed ? "yes" : "no" }, [
      svg("line", { x1: x0, x2: x1, y1: at, y2: at, stroke: CHART.ink, "stroke-width": 1.5, "stroke-dasharray": dashed ? "6 4" : null }),
      svg("text", { x: from, y: at + (above ? -4 : 12), class: "ch-text ch-halo", text: words })]);
  }

  /* A line down a plot at a value of the horizontal axis; the words stand at
   * the head, each on a line of its own (`row`), on the side that has room. */
  function mast(x, top, bottom, right, dashed, words, row) {
    var room = right - x > wide(words) + 8 || x - wide(words) < 0;
    return svg("g", { class: "ch-mast", "data-dashed": dashed ? "yes" : "no" }, [
      svg("line", { x1: x, x2: x, y1: top + row * 13 + 2, y2: bottom, stroke: CHART.ink, "stroke-width": 1.5, "stroke-dasharray": dashed ? "6 4" : null }),
      svg("text", { x: x + (room ? 4 : -4), y: top + row * 13 + 11, "text-anchor": room ? "start" : "end", class: "ch-text ch-halo", text: words })]);
  }

  /* The marks of a chart from left to right: the words of the first stand
   * highest, so that no line crosses the words of another. */
  function inOrder(marks) { return marks.filter(function (e) { return e[0]; }).sort(function (a, b) { return a[0].value - b[0].value; }); }

  /* A column of a class: square at the foot, with a gap to the next. */
  function column(x0, x1, y0, y1, colour) {
    var w = Math.max(0.6, x1 - x0 - (x1 - x0 > 4 ? 1.5 : 0.4));
    return svg("rect", { x: x0, y: y1, width: w, height: Math.max(0, y0 - y1), fill: colour });
  }

  /* Every region as a dot, in the order of the table, with a line to the
   * median; the lowest and those below the limit ringed and named; on the
   * right the classes of the same values on the same axis. */
  ChartFrame.prototype.draw_regions = function (width) {
    var self = this, names = this.cells("name"), chroms = this.cells("chromosome"), heights = this.numbers("height");
    var starts = this.cells("start"), ends = this.cells("end"), medians = this.cells("median"), shares = this.cells("share");
    var solid = this.marked("solid"), dashed = this.marked("dashed"), labels = this.chart.labels, n = names.length;
    /* no taller than half a screen, the key included */
    var KEY = 46, height = this.paper ? 330 : Math.max(240, Math.min(460, Math.floor(window.innerHeight / 2) - KEY - 6));
    var side = Math.min(120, width * 0.13), m = { left: 40, right: side + 14, top: 16, bottom: 20 };
    var right = width - m.right, bottom = height - m.bottom, slot = (right - m.left) / Math.max(1, n);

    /* A region far above the rest does not flatten the others: the axis ends
     * above the rest, and that region stands at its edge with its value. */
    var sorted = heights.slice().sort(function (a, b) { return a - b; }), typical = sorted[Math.floor(0.98 * (n - 1))];
    var top = sorted[n - 1];
    if (top > 1.6 * typical) { top = sorted.filter(function (v) { return v <= 1.6 * typical; }).pop(); }
    top = Math.max(top * 1.06, solid ? solid.value * 1.1 : 0, dashed ? dashed.value * 1.2 : 0, 1);
    function X(i) { return m.left + (i + 0.5) * slot; }
    function Y(v) { return bottom - Math.min(v, top) / top * (bottom - m.top); }

    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": this.chart.title });
    /* the chromosomes: pale bands, each number once */
    var bands = [], at = 0;
    while (at < n) { var to = at; while (to < n && chroms[to] === chroms[at]) { to++; } bands.push([at, to, chroms[at].replace(/^chr/, "")]); at = to; }
    bands.forEach(function (b, i) {
      var x0 = m.left + b[0] * slot, x1 = m.left + b[1] * slot;
      if (i % 2) { root.appendChild(svg("rect", { x: x0, y: m.top, width: x1 - x0, height: bottom - m.top, fill: CHART.band })); }
      /* a number that has no room under its own band stands a line lower */
      var tight = x1 - x0 < wide(b[2], 10.5) + 3;
      root.appendChild(svg("text", { x: (x0 + x1) / 2, y: bottom + (tight && i % 2 ? 18 : 11), "text-anchor": "middle", class: "ch-axis", "data-chromosome": b[2], text: b[2] }));
    });
    ticks(top, 5).forEach(function (v) {
      if (v > top) { return; }
      root.appendChild(svg("line", { x1: m.left, x2: width - 4, y1: Y(v), y2: Y(v), stroke: CHART.grid }));
      root.appendChild(svg("text", { x: m.left - 5, y: Y(v) + 3.5, "text-anchor": "end", class: "ch-axis", text: said(v) }));
    });
    root.appendChild(svg("text", { x: 2, y: 10, class: "ch-axis", text: labels.height || "" }));

    /* which are named */
    var lowest = heights.map(function (v, i) { return [v, i]; }).sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
    var named = {};
    lowest.forEach(function (e, rank) { if (rank < self.chart.named || (dashed && e[0] < dashed.value)) { named[e[1]] = true; } });

    var stems = svg("g", { class: "ch-stems" }), dots = svg("g", { class: "ch-dots" }), rings = svg("g", { class: "ch-rings" });
    var words = svg("g", { class: "ch-names" }), taken = [], r = Math.max(1.8, Math.min(4, slot * 0.75));
    var foot = solid ? Y(solid.value) : bottom;
    names.forEach(function (name, i) {
      var x = X(i), y = Y(heights[i]), over = heights[i] > top, lost = self.lost[name];
      stems.appendChild(svg("line", { x1: x, x2: x, y1: foot, y2: y, stroke: lost ? CHART.second : CHART.mark, "stroke-width": 0.8, "stroke-opacity": 0.45 }));
      var shape = over ? "M" + x + " " + (y - 5) + "l4.5 8h-9z"
        : lost ? "M" + (x - r - 1) + " " + (y - r) + "h" + (2 * r + 2) + "l" + (-r - 1) + " " + (2 * r + 1.5) + "z" : null;
      dots.appendChild(svg(shape ? "path" : "circle", shape
        ? { d: shape, fill: lost ? CHART.second : CHART.mark, "data-region": name, "data-lost": lost ? "yes" : "no", "data-over": over ? "yes" : "no" }
        : { cx: x, cy: y, r: r, fill: CHART.mark, "data-region": name, "data-lost": "no", "data-over": "no" }));
      if (over) { words.appendChild(svg("text", { x: x + (x > right - 60 ? -8 : 8), y: y + 3, "text-anchor": x > right - 60 ? "end" : "start", class: "ch-text ch-halo", "data-over-value": name, text: name + " " + said(heights[i]) })); }
      if (named[i]) {
        rings.appendChild(svg("circle", { cx: x, cy: y, r: r + 3, fill: "none", stroke: CHART.ink, "stroke-width": 1.2, "data-ringed": name }));
        taken.push([x - r - 4, y - r - 4, x + r + 4, y + r + 4]);
      }
    });
    root.appendChild(stems);
    /* The words of a line stand above or below it where they hide the fewest
     * dots. */
    var levels = svg("g", {});
    [[solid, false], [dashed, true]].forEach(function (e) {
      if (!e[0]) { return; }
      var text = e[0].label + " " + said(e[0].value), w = wide(text) + 6, at = Y(e[0].value), best = null;
      for (var x = m.left + 4; x + w < right; x += 8) {
        [true, false].forEach(function (above) {
          var y0 = above ? at - 14 : at + 2, hidden = 0;
          heights.forEach(function (v, k) { if (X(k) > x - r && X(k) < x + w + r && Y(v) > y0 - r && Y(v) < y0 + 12 + r) { hidden++; } });
          if (!best || hidden < best[0]) { best = [hidden, x, above]; }
        });
      }
      best = best || [0, m.left + 4, true];
      levels.appendChild(level(at, m.left, right, e[1], text, best[2], best[1]));
      taken.push([best[1], best[2] ? at - 15 : at, best[1] + w, best[2] ? at : at + 15]);
    });
    root.appendChild(dots); root.appendChild(rings); root.appendChild(levels);

    /* Names: each is tried close to its dot first, then further out, on
     * either side, and stands where it meets no other name, no ring and no
     * words of a line. What finds no room is written under the chart. */
    var without = [];
    Object.keys(named).map(Number).sort(function (a, b) { return heights[a] - heights[b]; }).forEach(function (i) {
      var x = X(i), y = Y(heights[i]), w = wide(names[i]) + 6, spot = null;
      for (var step = 0; step < 80 && !spot; step++) {
        var d = step % 40, clear = step < 40;
        [[1, 1], [-1, 1], [0, 1], [1, -1], [-1, -1], [0, -1]].some(function (s) {
          var cy = y + s[1] * (r + 9 + d * 7), x0 = s[0] > 0 ? x + r + 2 + d * 2 : s[0] < 0 ? x - r - 2 - w - d * 2 : x - w / 2;
          var box = [x0, cy - 7, x0 + w, cy + 7];
          if (box[0] < m.left || box[2] > right || box[1] < m.top || box[3] > bottom) { return false; }
          if (taken.some(function (t) { return box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1]; })) { return false; }
          if (clear && heights.some(function (v, k) { return k !== i && X(k) > box[0] - r && X(k) < box[2] + r && Y(v) > box[1] - r && Y(v) < box[3] + r; })) { return false; }
          spot = box; return true;
        });
      }
      if (!spot) { without.push(i); return; }
      taken.push(spot);
      var mid = (spot[0] + spot[2]) / 2, near = Math.max(spot[0], Math.min(spot[2], x)), cy2 = (spot[1] + spot[3]) / 2;
      if (Math.abs(cy2 - y) > r + 14 || Math.abs(near - x) > r + 8) {
        words.appendChild(svg("line", { x1: x, y1: y + (cy2 > y ? r + 3 : -r - 3), x2: near, y2: cy2 > y ? spot[1] : spot[3], stroke: CHART.soft, "stroke-width": 0.7 }));
      }
      words.appendChild(svg("text", { x: mid, y: spot[3] - 2.5, "text-anchor": "middle", class: "ch-text ch-halo", "data-named": names[i], text: names[i] }));
    });
    root.appendChild(words);

    /* the classes of the same values, on the same axis */
    var step = ticks(top, 24)[1], classes = [], x0 = right + 12, most = 1;
    heights.forEach(function (v) { var k = Math.floor(Math.min(v, top * 0.9999) / step); classes[k] = (classes[k] || 0) + 1; });
    for (var c = 0; c < classes.length; c++) { most = Math.max(most, classes[c] || 0); }
    var bars = svg("g", { class: "ch-classes" });
    for (c = 0; c < classes.length; c++) {
      if (!classes[c]) { continue; }
      var ya = Y(c * step), yb = Y(Math.min(top, (c + 1) * step));
      bars.appendChild(svg("rect", { x: x0, y: yb + 0.6, width: (width - 6 - x0) * classes[c] / most, height: Math.max(0.8, ya - yb - 1.2), fill: CHART.mark, "fill-opacity": 0.75, "data-from": c * step, "data-count": classes[c] }));
    }
    root.appendChild(bars);
    root.appendChild(svg("line", { x1: x0, x2: x0, y1: m.top, y2: bottom, stroke: CHART.soft }));
    root.appendChild(svg("text", { x: x0, y: 10, class: "ch-axis", text: labels.name || "" }));
    root.appendChild(svg("text", { x: width - 6, y: bottom + 11, "text-anchor": "end", class: "ch-axis", text: "most " + most }));
    [solid, dashed].forEach(function (v, i) {
      if (v) { root.appendChild(svg("line", { x1: x0, x2: width - 4, y1: Y(v.value), y2: Y(v.value), stroke: CHART.ink, "stroke-width": 1.2, "stroke-dasharray": i ? "6 4" : null })); }
    });
    this.root.appendChild(root);

    /* the key */
    function sign(node, text) { return el("span", { class: "ch-key" }, [svg("svg", { width: 18, height: 14, "aria-hidden": "true" }, [node]), text]); }
    var key = el("div", { class: "ch-legend" }, [
      sign(svg("circle", { cx: 9, cy: 7, r: 3.5, fill: CHART.mark }), labels.data || "a region"),
      this.chart.lost ? sign(svg("path", { d: "M4 3h10l-5 8z", fill: CHART.second }), labels.lost) : null,
      sign(svg("circle", { cx: 9, cy: 7, r: 5, fill: "none", stroke: CHART.ink, "stroke-width": 1.2 }), labels.named || ""),
      Object.keys(heights).some(function (i) { return heights[i] > top; }) ? sign(svg("path", { d: "M9 2l5 9h-10z", fill: CHART.mark }), "above the axis, with its value") : null]);
    if (without.length) { key.appendChild(el("span", { class: "ch-without", text: "Ringed, no room for the name: " + without.map(function (i) { return names[i] + " " + said(heights[i]); }).join(", ") })); }
    this.root.appendChild(key);
    this.drawn.top = top; this.drawn.named = Object.keys(named).map(function (i) { return names[i]; }); this.drawn.without = without.map(function (i) { return names[i]; });

    /* the pointer: the nearest region of its place on the axis */
    function nearest(ev) {
      var box = root.getBoundingClientRect(), x = ev.clientX - box.left, y = ev.clientY - box.top;
      if (x < m.left || x > right || y < 0 || y > height) { return -1; }
      var i = Math.max(0, Math.min(n - 1, Math.floor((x - m.left) / slot))), best = -1, least = 1e9;
      for (var k = Math.max(0, i - 4); k <= Math.min(n - 1, i + 4); k++) {
        var far = Math.pow(X(k) - x, 2) + Math.pow((Y(heights[k]) - y) / 3, 2);
        if (far < least) { least = far; best = k; }
      }
      return best;
    }
    root.addEventListener("mousemove", function (ev) {
      var i = nearest(ev);
      if (i < 0) { self.hide(); root.style.cursor = ""; return; }
      root.style.cursor = "pointer";
      self.show(X(i), Y(heights[i]), names[i], [["Position", chroms[i] + ":" + thousands(starts[i]) + "-" + thousands(ends[i])], [labels.height || "Mean depth", said(heights[i])]]
        .concat(medians ? [[labels.median || "Median", said(medians[i])]] : [], shares ? [[labels.share || "Share", said(shares[i]) + " %"]] : [],
          self.lost[names[i]] ? [[labels.lost, self.lost[names[i]]]] : []));
    });
    root.addEventListener("mouseleave", function () { self.hide(); });
    root.addEventListener("click", function (ev) {
      var i = nearest(ev), frame = frameOf(self.chart.data);
      if (i >= 0 && frame) { showTable(self.chart.data); frame.goTo(i); }
    });
  };

  /* The share of the bases at or above each depth. */
  ChartFrame.prototype.draw_share = function (width) {
    var self = this, depths = this.numbers("depth"), shares = this.numbers("height"), solid = this.marked("solid"), dashed = this.marked("dashed");
    width = Math.min(width, 760);
    var height = 250, m = { left: 40, right: 14, top: 34, bottom: 32 }, right = width - m.right, bottom = height - m.bottom;
    var last = depths.length - 1;
    for (var k = 0; k < depths.length; k++) { if (shares[k] < 0.5) { last = k; break; } }
    /* a few very deep regions do not stretch the axis: it ends at three times
     * the median, and what lies beyond is said */
    var end = Math.max(solid ? Math.min(depths[last], solid.value * 3) : depths[last], dashed ? dashed.value * 1.2 : 1);
    function X(v) { return m.left + v / end * (right - m.left); }
    function Y(v) { return bottom - v / 100 * (bottom - m.top); }
    function at(v) { var i = 0; while (i < depths.length - 1 && depths[i] < v) { i++; } return depths[i] < v ? 0 : shares[i]; }
    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": this.chart.title });
    [0, 25, 50, 75, 100].forEach(function (v) {
      root.appendChild(svg("line", { x1: m.left, x2: right, y1: Y(v), y2: Y(v), stroke: CHART.grid }));
      root.appendChild(svg("text", { x: m.left - 5, y: Y(v) + 3.5, "text-anchor": "end", class: "ch-axis", text: v + "%" }));
    });
    ticks(end, 8).forEach(function (v) { if (v <= end) { root.appendChild(svg("text", { x: X(v), y: bottom + 13, "text-anchor": "middle", class: "ch-axis", text: said(v) })); } });
    root.appendChild(svg("text", { x: (m.left + right) / 2, y: height - 4, "text-anchor": "middle", class: "ch-axis", text: this.chart.labels.depth || "" }));
    var path = "";
    for (k = 0; k < depths.length && depths[k] <= end; k++) { path += (k ? "L" : "M") + X(depths[k]).toFixed(1) + " " + Y(shares[k]).toFixed(1); }
    root.appendChild(svg("path", { d: path, fill: "none", stroke: CHART.mark, "stroke-width": 2, "stroke-linejoin": "round", class: "ch-curve" }));
    inOrder([[solid, false], [dashed, true]]).forEach(function (e, row) {
      root.appendChild(mast(X(e[0].value), 2, bottom, right, e[1], e[0].label + " " + said(e[0].value) + ": " + said(at(e[0].value)) + "%", row));
      root.appendChild(svg("circle", { cx: X(e[0].value), cy: Y(at(e[0].value)), r: 4, fill: CHART.mark, stroke: "#fff", "stroke-width": 2 }));
    });
    this.root.appendChild(root);
    if (depths[depths.length - 1] > end && at(end) > 0) { this.root.appendChild(el("p", { class: "ch-beyond", text: "Beyond the axis: " + said(at(end)) + "% of the panel bases, at " + said(end) + "x or more." })); }
    this.drawn.end = end;
    root.addEventListener("mousemove", function (ev) {
      var x = ev.clientX - root.getBoundingClientRect().left, d = Math.round((x - m.left) / (right - m.left) * end);
      if (d < 0 || d > end) { self.hide(); return; }
      self.show(X(d), Y(at(d)), said(d) + "x or more", [["Share of the panel bases", said(at(d)) + " %"]]);
    });
    root.addEventListener("mouseleave", function () { self.hide(); });
  };

  /* One panel of classes, or two on the same axis: how many, and what they
   * weigh. */
  ChartFrame.prototype.draw_classes = function (width) {
    var self = this, from = this.numbers("from"), below = this.numbers("below"), log = this.chart.axis === "log";
    var on = this.cells("on_axis"), labels = this.chart.labels, panels = this.chart.columns.weight ? ["count", "weight"] : ["count"];
    var rows = from.map(function (_v, i) { return i; }).filter(function (i) { return !on || on[i] === "yes"; });
    var marks = inOrder([[this.marked("solid"), false], [this.marked("second_line"), false], [this.marked("limit"), true]]);
    var narrow = width < (this.paper ? 520 : 700), wide = panels.length > 1 && !narrow ? Math.floor((width - 16) / 2) : Math.min(width, 760);
    var holder = el("div", { class: "ch-panels" }), two = this.numbers("second_count"), split = two && two.some(function (v) { return !isNaN(v); });
    this.drawn.panels = [];
    if (!rows.length) { this.root.appendChild(el("p", { class: "cr-empty", text: "The table holds no class to draw." })); return; }
    var lo = from[rows[0]], hi = below[rows[rows.length - 1]];
    panels.forEach(function (part) {
      var values = self.numbers(part), other = split ? self.numbers("second_" + part) : null;
      var height = 230, m = { left: 46, right: 12, top: 18 + 13 * marks.length, bottom: 32 }, right = wide - m.right, bottom = height - m.bottom;
      var most = Math.max.apply(null, rows.map(function (i) { return values[i]; })) || 1;
      function X(v) { return m.left + (log ? Math.log(v / lo) / Math.log(hi / lo) : (v - lo) / (hi - lo)) * (right - m.left); }
      function Y(v) { return bottom - v / most * (bottom - m.top); }
      var root = svg("svg", { width: wide, height: height, viewBox: "0 0 " + wide + " " + height, role: "img", "data-panel": part, "aria-label": self.chart.title + ": " + (labels[part] || part) });
      ticks(most, 4).forEach(function (v) {
        if (v > most) { return; }
        root.appendChild(svg("line", { x1: m.left, x2: right, y1: Y(v), y2: Y(v), stroke: CHART.grid }));
        root.appendChild(svg("text", { x: m.left - 5, y: Y(v) + 3.5, "text-anchor": "end", class: "ch-axis", text: short(v) }));
      });
      (log ? [1, 2, 5].reduce(function (out, k) { for (var p = 1; p < 1e8; p *= 10) { out.push(k * p); } return out; }, []) : ticks(hi, 10))
        .filter(function (v) { return v >= lo && v <= hi; }).forEach(function (v) {
          root.appendChild(svg("line", { x1: X(v), x2: X(v), y1: bottom, y2: bottom + 3, stroke: CHART.soft }));
          root.appendChild(svg("text", { x: X(v), y: bottom + 14, "text-anchor": "middle", class: "ch-axis", text: short(v) }));
        });
      root.appendChild(svg("text", { x: (m.left + right) / 2, y: height - 4, "text-anchor": "middle", class: "ch-axis", text: labels.from || "" }));
      root.appendChild(svg("text", { x: 2, y: 10, class: "ch-text", text: labels[part] || part }));
      var bars = svg("g", { class: "ch-bars" });
      rows.forEach(function (i) {
        var low = other ? other[i] || 0 : 0;
        if (low) { bars.appendChild(column(X(from[i]), X(below[i]), bottom, Y(low), CHART.second)); }
        if (values[i] - low > 0) { bars.appendChild(column(X(from[i]), X(below[i]), Y(low), Y(values[i]), CHART.mark)); }
      });
      root.appendChild(bars);
      root.appendChild(svg("line", { x1: m.left, x2: right, y1: bottom, y2: bottom, stroke: CHART.soft }));
      marks.forEach(function (e, row) {
        if (e[0].value < lo || e[0].value > hi) { return; }
        root.appendChild(mast(X(e[0].value), 14, bottom, right, e[1], e[0].label + " " + said(e[0].value), row));
      });
      holder.appendChild(root);
      self.drawn.panels.push(part);
      root.addEventListener("mousemove", function (ev) {
        var box = root.getBoundingClientRect(), x = ev.clientX - box.left, i = -1;
        rows.forEach(function (k) { if (x >= X(from[k]) && x < X(below[k])) { i = k; } });
        if (i < 0) { self.hide(); return; }
        var off = root.offsetLeft === undefined ? box.left - self.root.getBoundingClientRect().left : root.offsetLeft;
        self.show(off + X(from[i]), Y(values[i]), said(from[i]) + " to " + said(below[i]), [[labels[part] || part, said(values[i])]].concat(other ? [[labels.second_count, said(other[i] || 0)]] : []));
      });
      root.addEventListener("mouseleave", function () { self.hide(); });
    });
    this.root.appendChild(holder);
    if (split) {
      this.root.appendChild(el("div", { class: "ch-legend" }, [["mark", labels.first || "kept"], ["second", labels.second_count]].map(function (e) {
        return el("span", { class: "ch-key" }, [svg("svg", { width: 18, height: 14 }, [svg("rect", { x: 3, y: 2, width: 12, height: 10, fill: CHART[e[0]] })]), e[1]]);
      })));
    }
    if (on) {
      var counts = this.numbers("count"), under = 0, over = 0;
      from.forEach(function (v, i) { if (on[i] === "yes") { return; } if (v < lo) { under += counts[i]; } else { over += counts[i]; } });
      this.drawn.under = under; this.drawn.over = over;
      this.root.appendChild(el("p", { class: "ch-beyond", text: "Beyond the axis: " + said(under) + " reads below " + said(lo) + ", " + said(over) + " at or above " + said(hi) + "." }));
    }
  };

  /* ------------------------------------------------------------------ */
  /* a table shown as a browser                                          */
  /* ------------------------------------------------------------------ */

  /* The table of the small variants, one line for each: include and exclude, the gene,
   * the change with its consequence, the measures of the asset table, and what the outside
   * services say as tablets. A click on a heading sorts, a click on a line opens the whole
   * record. What a line shows, its marks, the links and the buttons of an opened row and
   * every word of the form are in the manifest, from the asset tables; nothing here names
   * a column.
   *
   * A table of up to FLOW rows is in the page whole, each line as tall as its tablets
   * need. Of a longer one only the lines in view are, all of one height: beyond SPACE the
   * frame keeps its own place among the lines (offset) and moves the bar in proportion, so
   * that the wheel and the keys still move line by line and the bar still reaches the last
   * row. */
  var LINE = 54;         // the height of a line in px, as in report.css
  var LINE_SPARE = 6;    // lines drawn above and below what is in view
  var FLOW = 600;        // up to so many rows every line is in the page, as tall as it needs
  var SPACE = 6000000;   // the tallest list a browser is given to scroll, in px
  var PIECES_KEPT = 6;   // the pieces of rows that stay unpacked
  /* The list and the opened row fill the window from where the list begins to
   * its lower edge. On a window no wider than NARROW (report.css uses the same
   * number) the opened row stands under the list and takes more than half of
   * that height. */
  var NARROW = 1900;     // px
  var LEAST = 0.6;       // the least share of the window's height they take
  var MARGIN = 12;       // px left free under them
  /* How the column that lists every transcript of a variant is written
   * (bin/merge_variant_annotations.py, in the form of nf-core-tspipe): its
   * entries joined by ENTRY, the fields of an entry by FIELD, the flags of
   * the last field by FLAG. */
  var ENTRY = ";", FIELD = "|", FLAG = "+";
  /* The name of a sequence before its change: it stands in the opened record. */
  var SEQUENCE = /^[^\s:]+:(?=[cgnp]\.)/;

  /* A cell that states something: not a word of the report that stands
   * for no value, nor such a word with its reason after a colon. */
  function unsaid(text) { return isWord(text) || (/^[^:]+: /.test(text) && isWord(text.slice(0, text.indexOf(":")))); }
  function stated(text) { return !unsaid(text); }

  /* Whether a row meets the condition of a mark or of a link. */
  function meets(test, get) {
    if (!test) { return true; }
    var text = get(test.column);
    return test.stated ? stated(text) : E.cellPasses(test.filter, text);
  }

  function cellsOf(names, get) {
    var values = {};
    names.forEach(function (name) { values[name] = get(name); });
    return values;
  }

  /* A mark of a row, as a badge with what it means when the pointer rests
   * on it. */
  function markNode(mark, get) {
    return el("span", { class: (LOOK[mark.style] || "vb-mark-text") + " vb-mark", "data-mark": mark.name,
      title: mark.about || null, text: filled(mark.label, cellsOf(mark.columns, get)) });
  }

  /* A measure of a line in words. {A+B} is the sum of two cells; a measure none of whose
   * cells states anything reads as its first cell stands. */
  function measureText(m, get) {
    if (!m.columns.some(function (n) { return stated(get(n)); })) { return get(m.columns[0]); }
    /* A part in square brackets is left out where a column of it states nothing. */
    var wording = m.wording.replace(/\[([^\[\]]*)\]/g, function (_all, part) {
      return (part.match(/\{[^{}]+\}/g) || []).every(function (n) { return stated(get(n.slice(1, -1))); }) ? part : "";
    });
    return wording.replace(/\{([^{}]+)\}/g, function (_all, name) {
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
  }

  /* The value of the row of a block that carries the label: null where
   * the block has no such row or the row states nothing. */
  function blockLine(block, label, missing) {
    var found = null;
    (block.rows || []).forEach(function (r) { if (found === null && r.k === "row" && r.l === label) { found = String(r.v); } });
    return found === null || found === missing || isWord(found) ? null : found;
  }

  /* A link out of the report: the address of the asset table, which is
   * written without its scheme, with the cells of the row in its braces.
   * The page loads nothing from it; a reader who follows it leaves the
   * report. */
  function outLink(link, values) {
    var address = link.address;
    Object.keys(values).forEach(function (k) { address = address.split("{" + k + "}").join(encodeURIComponent(values[k])); });
    return el("a", { class: "btn btn-sm btn-outline-secondary vb-link", "data-link": link.label, target: "_blank",
      rel: "noopener noreferrer", href: "https:" + "/" + "/" + address, text: link.label });
  }

  /* The rows of one piece of a table: done(rows), or done(null, file)
   * where the file of the piece could not be loaded and done(null) where
   * this browser cannot unpack it. The pieces unpacked last are kept. */
  function pieceRows(spec, number, done) {
    var kept = pieceRowsOf[spec.id] = pieceRowsOf[spec.id] || [];
    for (var i = 0; i < kept.length; i++) { if (kept[i].number === number) { done(kept[i].rows); return; } }
    loadFile(spec.pieces.files[number], function (problem) {
      var text = (pieceText[spec.id] || {})[number];
      if (problem || text === undefined) { done(null, problem || spec.pieces.files[number]); return; }
      if (typeof DecompressionStream !== "function") { done(null); return; }
      var raw = window.atob(text), bytes = new Uint8Array(raw.length);
      for (var b = 0; b < raw.length; b++) { bytes[b] = raw.charCodeAt(b); }
      new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text().then(function (json) {
        var rows = JSON.parse(json);
        kept.push({ number: number, rows: rows });
        if (kept.length > PIECES_KEPT) { kept.shift(); }
        done(rows);
      }, function () { done(null); });
    });
  }

  /* Every transcript of a variant as a table, folded. */
  function transcriptsNode(text, labels, open) {
    var entries = stated(text) ? text.split(ENTRY) : [], head = labels.transcript_fields.split("|");
    return el("details", { class: "vb-transcripts", "data-transcripts": String(entries.length), open: open ? "open" : null }, [
      el("summary", { text: labels.transcripts + " (" + entries.length + ")" }),
      el("table", { class: "table table-sm rt-block-table" }, [
        el("thead", {}, [el("tr", {}, head.map(function (h) { return el("th", { scope: "col", text: h }); }))]),
        el("tbody", {}, entries.map(function (entry) {
          var fields = entry.split(FIELD);
          return el("tr", {}, head.map(function (_h, i) {
            var cell = fields[i] === undefined ? "" : fields[i];
            return el("td", { text: i === head.length - 1 ? cell.split(FLAG).join(", ") : cell });
          }));
        }))])]);
  }

  function BrowserFrame(root, spec) {
    this.browser = spec.form.browser;
    this.offset = 0;       // how far down the cards the view stands, in px of cards
    this.at = 0;           // where the bar stands for it
    this.ready = false;    // true once the columns are loaded and the rows worked out
    Frame.call(this, root, spec);
  }

  BrowserFrame.prototype = Object.create(Frame.prototype);
  BrowserFrame.prototype.isBrowser = true;

  BrowserFrame.prototype.build = function () {
    var self = this;
    this.viewForm.browser = this.browser;
    this.barred = !!bar && ReportBar.columns(bar, this.spec.id).length > 0;   // the filters above two tabs read this table
    this.includedFirst = 0;
    this.counter = el("span", { class: "rt-counter", role: "status" });
    this.excludedCount = el("span", { class: "text-muted vb-excluded-count" });
    this.leftOut = this.browser.left_out ? el("span", { class: "vb-left-out" }) : null;
    this.message = el("div", { class: "rt-message", hidden: "hidden" });
    this.chips = el("div", { class: "rt-chips" });
    this.body = el("tbody");
    this.headRow = null;
    this.heads = el("tr");
    this.headline = el("table", { class: "vb-cards vb-headline" }, [this.widths(), el("thead", {}, [this.heads])]);
    this.cards = el("table", { class: "vb-cards" }, [this.widths(), this.body]);
    this.space = el("div", { class: "vb-space" }, [this.cards]);
    this.scroll = el("div", { class: "rt-scroll vb-scroll", tabindex: "0" }, [this.headline, this.space]);
    this.detailBox = el("div", { class: "rt-detail vb-detail", hidden: "hidden" });
    this.split = el("div", { class: "vb-split" }, [this.scroll, this.detailBox]);
    this.filters = controlPanel(this, this.form, this.labels);
    this.filters.hidden = true;
    this.moreButton = el("button", { type: "button", class: "cr-link vb-more", "data-act": "more-filters", "aria-expanded": "false", text: manifest.labels.more_filters,
      onclick: function () {
        self.filters.hidden = !self.filters.hidden;
        self.moreButton.setAttribute("aria-expanded", self.filters.hidden ? "false" : "true");
        self.draw();
      } });
    this.clearButton = clearTriageButton(this);
    var line = el("div", { class: "cr-line" }, [
      this.moreButton, this.counter, this.leftOut, this.excludedCount,
      el("span", { class: "cr-right" }, [selectMenu([
        menuButton("include-shown", "Include all shown", function () { self.includeRows(self.rows); }),
        menuButton("include-none", "Clear included", function () { clearIncluded(self.spec); remember(); self.draw(); }),
        this.clearButton]), howButton(this.spec.id)])]);
    clear(this.root);
    this.root.appendChild(el("div", { class: "vb" }, [this.filters,
      el("div", { class: "vb-main" }, [line, this.message, this.split])]));
    inForceBox(this.spec.id).appendChild(this.chips);
    this.scroll.addEventListener("scroll", function () { self.scrolled(); });
    this.scroll.addEventListener("wheel", function (ev) { self.wheel(ev); }, { passive: false });
    this.scroll.addEventListener("keydown", function (ev) { self.keys(ev); });
    window.addEventListener("resize", function () { self.draw(); });
    /* A part of the introduction that is unfolded moves the list down. */
    var section = this.root.parentNode;
    while (section && !(section.classList && section.classList.contains("cr-tab"))) { section = section.parentNode; }
    if (section) { section.addEventListener("toggle", function () { self.draw(); }, true); }
  };

  /* The widths of the columns of a line, the same above and in the list. */
  BrowserFrame.prototype.widths = function () {
    return el("colgroup", {}, ["state", "gene", "change"].concat(this.browser.card.measures.map(function (m) { return m.columns.length > 2 ? "measures" : "measure"; }), this.browser.tablets ? ["tablets"] : [])
      .map(function (name) { return el("col", { class: "vb-col-" + name }); }));
  };

  /* What a click on each heading sorts by. */
  BrowserFrame.prototype.headings = function () {
    var card = this.browser.card, words = manifest.labels;
    return [{ name: "include", text: words.include }, { name: "gene", text: this.label(card.title), columns: [card.title] }, { name: "change", text: words.change, columns: card.main }]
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
  };

  /* The height of the list and of the opened row: from the place of the list
   * on the page to the lower edge of the window. */
  BrowserFrame.prototype.fit = function () {
    if (!this.split.offsetParent) { return; }
    var from = this.split.getBoundingClientRect().top + window.pageYOffset;
    var room = Math.round(Math.max(LEAST * window.innerHeight, window.innerHeight - from - MARGIN));
    var opened = !this.detailBox.hidden, narrow = window.innerWidth <= NARROW;
    var list = opened && narrow ? Math.round(room * 0.42) : room;
    this.scroll.style.height = list + "px";
    this.detailBox.style.height = (opened && narrow ? room - list - MARGIN : room) + "px";
  };

  /* What the line of the counter says of the rows a list of ticks leaves out
   * when the page starts, with the button that shows them. */
  BrowserFrame.prototype.drawLeftOut = function () {
    var self = this, rule = this.browser.left_out;
    if (!rule) { return; }
    var control = this.controls[rule.control].control, n = 0;
    this.table.column(control.column).counts().forEach(function (entry) { if (control.start.indexOf(entry.value) >= 0) { n += entry.count; } });
    var off = E.readControls(this.viewForm.controls, this.state.filters).values[control.name] || [];
    var out = control.start.every(function (value) { return off.indexOf(value) >= 0; });
    clear(this.leftOut);
    this.leftOut.setAttribute("data-left-out", out ? "yes" : "no");
    this.leftOut.appendChild(document.createTextNode(filled(out ? rule.hidden : rule.shown, { n: thousands(n) }) + " "));
    if (n) {
      this.leftOut.appendChild(el("button", { type: "button", class: "btn btn-sm btn-link p-0 vb-left-out-toggle", "data-act": "left-out",
        text: out ? rule.show : rule.hide,
        onclick: function () { self.setControl(control.name, out ? null : control.start.slice()); } }));
    }
  };

  BrowserFrame.prototype.redraw = function () { this.draw(); };

  /* The columns the frame needs before it can draw: those of its state,
   * of its controls, of its cards and of the final report. */
  BrowserFrame.prototype.needed = function () {
    var names = E.columnsNeeded(this.state).concat(this.spec.key, this.spec.final_columns, this.browser.columns,
      this.barred ? ReportBar.columns(bar, this.spec.id) : [], this.barred && this.browser.entries ? [this.browser.entries] : []);
    (this.form.controls || []).forEach(function (c) {
      if (c.kind === "show") { c.buttons.forEach(function (b) { names = names.concat(Object.keys(b.filters)); }); }
      else { names.push(c.column); }
    });
    var link = this.browser.card.page ? (this.spec.links || {})[this.browser.card.page] : null;
    if (link) { names = names.concat(link.chromosome ? [link.chromosome] : [], link.positions); }
    return names;
  };

  BrowserFrame.prototype.refresh = function () {
    var self = this, state = this.state;
    this.stale = false;
    ensureColumns(this.spec.id, this.needed(), function (problem) {
      if (problem) { self.fail(problem); return; }
      self.rows = self.inView(E.evaluate(self.table, self.effective(state)));
      self.scope = self.table.rows;
      self.ready = true;
      fillTicks(self);
      showControls(self, E.readControls(self.viewForm.controls, state.filters));
      self.drawHeadings();
      self.drawChips();
      self.drawCounter();
      self.drawLeftOut();
      self.offset = 0;
      self.at = 0;
      self.scroll.scrollTop = 0;
      self.draw();
      if (self.barred) { barCounts(); }
    });
  };

  /* The rows the filters above the tabs leave in view; what they hide, and the rows they
   * could not judge, are counted (barred_n). */
  BrowserFrame.prototype.inView = function (rows) {
    var self = this, id = this.spec.id, table = this.table, out = [], n = this.barredN = { hidden: 0, unknown: 0, no_gene: 0, included: 0 };
    /* What the virtual panels alone leave out, for a report that opened on one of them. */
    var wider = manifest.disease_group && ReportBar.panelsOn(bar || [], barState || {}) ? ReportBar.rowTest(bar, ReportBar.withoutPanels(bar, barState), manifest.gene_groups, id, unsaid) : null;
    if (wider) { n.outside = 0; }
    if (this.barred) {
      var test = ReportBar.rowTest(bar, barState, manifest.gene_groups, id, unsaid), names = ReportBar.columns(bar, id), columns = {}, held = Object.create(null);
      names.concat([this.browser.entries, this.browser.card.title]).forEach(function (c) { columns[c] = table.column(c); });
      Array.prototype.forEach.call(rows, function (row) {
        var cell = columns[self.browser.entries].cell(row), genes = held[cell] || (held[cell] = ReportBar.entriesOf(cell));
        function get(c) { return columns[c].cell(row); }
        var named = genes.length ? [] : [columns[self.browser.card.title].cell(row)], says = test(get, genes, named);
        if (wider && says !== "in" && says !== "unknown" && ["in", "unknown"].indexOf(wider(get, genes, named)) >= 0) { n.outside++; }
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

  BrowserFrame.prototype.drawCounter = function () {
    var id = this.spec.id;
    /* A browser can hold hundreds of thousands of rows: its numbers carry
     * the marks of their thousands. */
    this.counter.textContent = E.shortCounter(thousands(this.rows.length), thousands(this.scope), printing(this.spec.id));
    this.counter.title = E.counterText(thousands(this.rows.length), thousands(this.scope), thousands(printing(this.spec.id)));
    drawTriage(this);
    this.root.querySelector('[data-act="reset"]').disabled = E.sameState(this.state, E.startingState(this.spec));
  };

  BrowserFrame.prototype.reset = function () {
    this.state = E.startingState(this.spec);
    clearBoxes(this);
    this.hideDetail();
    this.refresh();
  };

  /* How tall the cards are and how tall the list the browser scrolls:
   * scale is how many px of cards one px of the bar stands for. */
  BrowserFrame.prototype.geometry = function () {
    var view = (this.scroll.clientHeight || 600) - this.headline.offsetHeight, full = this.rows.length * LINE;
    var space = Math.min(full, SPACE);
    return { view: view, full: full, space: space, last: Math.max(0, full - view),
             scale: full > space && space > view ? (full - view) / (space - view) : 1 };
  };

  /* Whether every line is in the page, as tall as it needs. */
  BrowserFrame.prototype.flows = function () { return this.rows.length <= FLOW; };

  BrowserFrame.prototype.scrolled = function () {
    if (this.flows()) { return; }
    var top = this.scroll.scrollTop;
    if (Math.abs(top - this.at) >= 1) { this.at = top; this.offset = top * this.geometry().scale; }
    this.draw();
  };

  BrowserFrame.prototype.moveTo = function (offset) {
    var g = this.geometry();
    this.offset = Math.max(0, Math.min(offset, g.last));
    this.scroll.scrollTop = this.offset / g.scale;
    this.at = this.scroll.scrollTop;
    this.draw();
  };

  /* Where the list is taller than the browser is given to scroll, the
   * wheel and the keys move by cards; elsewhere the browser scrolls. */
  BrowserFrame.prototype.wheel = function (ev) {
    var g = this.geometry();
    if (this.flows() || g.scale === 1 || ev.ctrlKey) { return; }
    ev.preventDefault();
    this.moveTo(this.offset + (ev.deltaMode === 1 ? ev.deltaY * 40 : ev.deltaMode === 2 ? ev.deltaY * g.view : ev.deltaY));
  };

  BrowserFrame.prototype.keys = function (ev) {
    var g = this.geometry(), page = Math.max(LINE, g.view - LINE);
    if (this.flows() || g.scale === 1 || ev.target !== this.scroll) { return; }
    var by = { ArrowDown: LINE, ArrowUp: -LINE, PageDown: page, PageUp: -page }[ev.key];
    if (ev.key === "Home") { ev.preventDefault(); this.moveTo(0); }
    else if (ev.key === "End") { ev.preventDefault(); this.moveTo(g.last); }
    else if (by) { ev.preventDefault(); this.moveTo(this.offset + by); }
  };

  /* Draws the lines: all of a short table, of a long one those in view. */
  BrowserFrame.prototype.draw = function () {
    if (this.stale) { this.refresh(); return; }
    if (!this.ready) { return; }
    this.fit();
    var total = this.rows.length, flows = this.flows(), g = this.geometry(), first = 0, last = total, top = this.scroll.scrollTop;
    this.space.style.height = flows ? "" : g.space + "px";
    this.cards.classList.toggle("vb-fixed", !flows);
    if (!flows) {
      var offset = Math.max(0, Math.min(this.offset, g.last));
      first = Math.max(0, Math.floor(offset / LINE) - LINE_SPARE);
      last = Math.min(total, Math.ceil((offset + g.view) / LINE) + LINE_SPARE);
      this.cards.style.top = (top + first * LINE - offset) + "px";
    } else { this.cards.style.top = ""; }
    clear(this.body);
    for (var i = first; i < last; i++) { this.body.appendChild(this.lineNode(this.rows[i])); }
    if (!total) { this.body.appendChild(el("tr", { class: "rt-none" }, [el("td", { colspan: String(this.headings().length), text: this.labels.none_shown })])); }
    if (flows && this.scroll.scrollTop !== top) { this.scroll.scrollTop = top; }
  };

  BrowserFrame.prototype.get = function (row) {
    var table = this.table;
    return function (name) { return table.column(name).cell(row); };
  };

  /* The change a line and an opened row are headed by: the first of the
   * columns the form names that states something. */
  BrowserFrame.prototype.mainText = function (get) {
    var column = this.mainColumn(get);
    return column === null ? "" : get(column);
  };
  BrowserFrame.prototype.mainColumn = function (get) {
    var named = this.browser.card.main.filter(function (name) { return stated(get(name)); });
    return named.length ? named[0] : null;
  };

  /* What must be read with a column (rule remarks of report_forms.tsv), on the same line. */
  BrowserFrame.prototype.besideNode = function (column, get) {
    var said = column === null ? [] : remarksOf(this.form, column).map(get).filter(function (text) { return text && !isWord(text); });
    return said.length ? [" ", el("span", { class: "vb-remark", "data-remark-of": column, text: "(" + said.join("; ") + ")" })] : [];
  };

  /* The page of a row, opened at its place; a row without a page says so,
   * and `long` adds its place. */
  BrowserFrame.prototype.pageNode = function (get, long) {
    var card = this.browser.card, link = (this.spec.links || {})[card.page], page = get(card.page), position = "";
    var chromosome = link.chromosome ? get(link.chromosome) : "";
    link.positions.forEach(function (c) { if (position === "" && !isNaN(E.toNumber(get(c)))) { position = get(c); } });
    var place = chromosome + (position === "" ? "" : ":" + position);
    if (hasPage(link, page)) {
      return el("a", { class: "btn btn-outline-primary btn-sm py-0 px-2 ev-igv vb-page", target: "_blank", rel: "noopener",
        href: pageAddress(link, page, chromosome, position), title: page + (place ? " at " + place : ""), text: this.labels.page });
    }
    return el("span", { class: "small text-muted vb-nopage", title: place, text: this.labels.no_page + (long && place ? " · " + place : "") });
  };

  /* The cells of a line after the gene: the change with its consequence and the marks of
   * the line, the measures, the tablets. The tab of the genes draws the same. */
  BrowserFrame.prototype.lineCells = function (row, under) {
    var get = this.get(row), browser = this.browser, card = browser.card, styles = this.form.styles, main = this.mainText(get), l = card.locus;
    var locus = l.length ? get(l[0]) + ":" + get(l[1]) + " " + get(l[2]) + ">" + get(l[3]) : "";
    var said = [el("strong", { class: "vb-change", title: (main ? main + " " : "") + locus, text: main.replace(SEQUENCE, "") || locus })].concat(this.besideNode(this.mainColumn(get), get));
    if (card.subtitle && stated(get(card.subtitle))) { said.push(" ", el("span", { class: "vb-subtitle", text: shownAs(styles, card.subtitle, get(card.subtitle)) })); said = said.concat(this.besideNode(card.subtitle, get)); }
    browser.marks.forEach(function (mark) { if (mark.places.indexOf("line") >= 0 && meets(mark.test, get)) { said.push(" ", markNode(mark, get)); } });
    var ofTitle = remarkNode(this.form, card.title, get);
    return [el("td", { class: "vb-what" }, said.concat(ofTitle ? [ofTitle] : [], under ? [under] : []))].concat(card.measures.map(function (m) { return el("td", { class: "vb-measure", text: measureText(m, get) }); }),
      browser.tablets ? [el("td", { class: "vb-tablets" }, [tabletsNode(get(browser.tablets.column))])] : []);
  };

  BrowserFrame.prototype.lineNode = function (row) {
    var self = this, id = this.spec.id, key = this.table.key(row), get = this.get(row), labels = this.labels;
    var included = selection.has(id, key), excluded = selection.isExcluded(id, key);
    var box = el("input", { type: "checkbox", class: "rt-box", "aria-label": "Include this row in the final report",
      onchange: function () { self.include(row, key, box.checked); } });
    box.checked = included;
    var state = el("td", { class: "rt-include" }, [box,
      el("button", { type: "button", class: "vb-exclude" + (excluded ? " vb-exclude-on" : ""),
        "data-act": "exclude", "aria-pressed": excluded ? "true" : "false", text: labels.exclude,
        onclick: function () { self.exclude(row, key, !selection.isExcluded(id, key)); } })]);
    /* The reader's own words under the change: the tier of an included row, the reason
     * of an excluded one. */
    var own = null;
    function ownBox(what, label, length, write) {
      var input = el("input", { type: "text", class: "form-control form-control-sm vb-" + what, "data-act": what,
        "aria-label": label, maxlength: String(length), autocomplete: "off" });
      input.addEventListener("input", function () { write(input.value); remember(); });
      own = el("div", { class: "vb-own" }, [el("label", { class: "vb-own-label" }, [el("span", { class: "text-muted", text: label }), input])]);
      return input;
    }
    if (included) {
      ownBox("tier", labels.tier, 60, function (text) { selection.setTier(id, key, text); }).value = selection.tier(id, key) || "";
    } else if (excluded) {
      ownBox("reason", labels.reason, 200, function (text) { selection.setReason(id, key, text); }).value = selection.reason(id, key);
    }
    var tr = el("tr", { "data-key": key, tabindex: "0", class: "vb-card" + (included ? " rt-in" : "") + (excluded ? " vb-out" : "") +
      (row === this.detail ? " rt-open" : "") }, [state, el("th", { scope: "row", class: "vb-title" }, [el("em", { text: get(this.browser.card.title) })])].concat(this.lineCells(row, own)));
    tr.addEventListener("click", function (ev) {
      if (ev.target.closest("input, a, button, label")) { return; }
      self.showDetail(row);
    });
    tr.addEventListener("keydown", function (ev) { if (ev.key === "Enter" && ev.target === tr) { self.showDetail(row); } });
    return tr;
  };

  /* Includes a row or ends its inclusion. A row that is included for the
   * first time takes the tier the service of the form answered. */
  BrowserFrame.prototype.include = function (row, key, on) {
    var self = this;
    selection.set(this.spec.id, key, on, on ? finalCells(this.spec.id, row) : null);
    remember();
    this.draw();
    if (on) { this.startTier([row], function () { remember(); self.draw(); }); }
  };

  /* Excludes a row, with a reason the reader writes in its line, or ends
   * its exclusion. */
  BrowserFrame.prototype.exclude = function (row, key, on) {
    selection.exclude(this.spec.id, key, on, on ? finalCells(this.spec.id, row) : null, "");
    remember();
    this.draw();
    if (!on) { return; }
    Array.prototype.forEach.call(this.body.children, function (tr) {
      var input = tr.getAttribute("data-key") === key ? tr.querySelector(".vb-reason") : null;
      if (input) { input.focus(); }
    });
  };

  BrowserFrame.prototype.includeRows = function (rows) {
    var self = this;
    Frame.prototype.includeRows.call(this, rows);
    this.startTier(Array.prototype.slice.call(rows), function () { remember(); self.draw(); });
  };

  /* The tier of the rows among `rows` that are included and have none
   * yet: what the service the form names answered for the row, where it
   * gave a tier. done() is called when a tier was set. */
  BrowserFrame.prototype.startTier = function (rows, done) {
    var self = this, from = this.browser.tier, blocks = this.spec.blocks, id = this.spec.id;
    if (!from || !blocks || blocks.services.indexOf(from.service) < 0) { return; }
    rows = rows.filter(function (row) { return selection.tier(id, self.table.key(row)) === undefined; });
    if (!rows.length) { return; }
    ensureColumns(blocks.id, [from.service], function (problem) {
      if (problem) { self.fail(problem); return; }
      var some = false;
      rows.forEach(function (row) {
        var key = self.table.key(row);
        if (!selection.has(id, key) || selection.tier(id, key) !== undefined) { return; }
        var text = blockLine(JSON.parse(tables[blocks.id].column(from.service).cell(row)), from.label, blocks.missing);
        if (text !== null) { selection.setTier(id, key, text); some = true; }
      });
      if (some) { done(); }
    });
  };

  BrowserFrame.prototype.hideDetail = function () {
    this.detail = -1;
    this.detailBox.hidden = true;
    clear(this.detailBox);
    this.split.classList.remove("vb-opened");
  };

  /* The row that is opened: the page of the row, the links out of the report and the
   * buttons that copy a cell; what the outside services said, first the tablets and then
   * their blocks; the place and what CAVA gives; the marks that apply, each with what it
   * means; every column of the row; every transcript. */
  BrowserFrame.prototype.showDetail = function (row) {
    var self = this, browser = this.browser, get = this.get(row);
    if (this.detail === row) { this.hideDetail(); this.draw(); return; }
    this.detail = row;
    clear(this.detailBox);
    this.detailBox.hidden = false;
    this.split.classList.add("vb-opened");
    var title = [el("strong", { text: get(browser.card.title) })], main = this.mainText(get);
    if (main) { title = title.concat([" ", el("span", { class: "vb-change", text: main })], this.besideNode(this.mainColumn(get), get)); }
    this.detailBox.appendChild(el("div", { class: "rt-panel-head" }, [
      el("span", { class: "vb-detail-title", "data-key": this.table.key(row) }, title),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "detail-close", text: "Close",
        onclick: function () { self.hideDetail(); self.draw(); } })]));
    var ofTitle = remarkNode(this.form, browser.card.title, get);
    if (ofTitle) { this.detailBox.appendChild(ofTitle); }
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
    var said = browser.marks.filter(function (mark) { return meets(mark.test, get); });
    if (said.length) {
      this.detailBox.appendChild(el("div", { class: "vb-detail-marks" }, said.map(function (mark) {
        return el("div", {}, [markNode(mark, get), " ", el("span", { class: "text-muted", text: mark.about })]);
      })));
    }
    var cells = el("div", { class: "vb-detail-cells" }, [el("p", { class: "small text-muted", text: this.labels.loading })]);
    this.detailBox.appendChild(cells);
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
  };

  BrowserFrame.prototype.drawTools = function (tools, row, get) {
    var self = this, browser = this.browser, blocks = this.spec.blocks;
    if (browser.card.page) { tools.appendChild(this.pageNode(get, true)); }
    browser.links.forEach(function (link) {
      if (!meets(link.test, get)) { return; }
      var values = cellsOf(link.columns, get);
      if (!link.blocks.length) { tools.appendChild(outLink(link, values)); return; }
      /* A link that reads what a service answered is drawn once the
       * blocks are loaded, and only where the service gave the value. */
      if (!blocks) { return; }
      var place = el("span", { class: "vb-link-place" });
      tools.appendChild(place);
      ensureColumns(blocks.id, blocks.services, function (problem) {
        if (problem || self.detail !== row) { return; }
        var all = link.blocks.every(function (b) {
          var text = blocks.services.indexOf(b.service) < 0 ? null
            : blockLine(JSON.parse(tables[blocks.id].column(b.service).cell(row)), b.label, blocks.missing);
          values[b.service + "/" + b.label] = text;
          return text !== null;
        });
        if (all) { place.appendChild(outLink(link, values)); }
      });
    });
    browser.copies.forEach(function (copy) {
      var text = get(copy.column);
      var button = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary vb-copy", "data-copy": copy.column,
        title: stated(text) ? text : null, disabled: stated(text) ? null : "disabled", text: copy.label,
        onclick: function () { copyText(text, button); } });
      tools.appendChild(button);
    });
  };

  /* Every column of the opened row, from the piece of rows it lies in;
   * the columns that follow a choice from their own files, as they read
   * for the chosen row. */
  BrowserFrame.prototype.drawCells = function (box, row) {
    var self = this, spec = this.spec, labels = this.labels, browser = this.browser;
    var following = spec.following ? spec.following.columns : [];
    var number = Math.floor(row / spec.pieces.size), place = row % spec.pieces.size;
    pieceRows(spec, number, function (rows, problem) {
      ensureColumns(spec.id, following, function (failed) {
        if (self.detail !== row) { return; }
        clear(box);
        if (failed) { self.fail(failed); }
        var cells = {};
        if (rows) {
          spec.pieces.columns.forEach(function (name, i) { cells[name] = rows[place][i]; });
        } else {
          /* Without the piece: the columns the table holds, and why the
           * others are not shown. */
          box.appendChild(el("p", { class: "rt-message vb-no-rows", text: problem
            ? "The data file data/" + problem + " could not be loaded." : labels.no_inflate }));
          spec.columns.forEach(function (name) { if (self.table.has(name)) { cells[name] = self.table.column(name).cell(row); } });
        }
        following.forEach(function (name) { if (self.table.has(name)) { cells[name] = self.table.column(name).cell(row); } });
        var names = spec.columns.filter(function (name) { return name in cells && name !== browser.transcripts; });
        var every = browser.transcripts && browser.transcripts in cells ? transcriptsNode(cells[browser.transcripts], labels, browser.transcripts_first) : null;
        if (every && browser.transcripts_first) { box.appendChild(every); }
        box.appendChild(groupedCells(self.form, labels, names, function (name) { return self.label(name); },
          function (name) { return cells[name]; }));
        if (every && !browser.transcripts_first) { box.appendChild(every); }
      });
    });
  };

  function joined(a, b) { return a.concat(b); }

  /* The rows of a table that were reviewed and are not reported, each with its
   * reason, in the form of the table. They stand in the tab Files; the final
   * report prints what the reader included. */
  function excludedTable(spec, section) {
    var form = spec.form, words = labelsOf(spec), at = {}, printed = form.shape === "events" || form.shape === "browser";
    section.columns.forEach(function (c, i) { at[c.name] = i; });
    var cells = printed ? form.cells.excluded.filter(function (c) { return c.kind !== "open" && c.kind !== "include"; }) : null, names = form.excluded_columns;
    var heads = printed ? cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); })
      : names.map(function (n) { return el("th", { scope: "col", title: n, text: section.columns[at[n]].label }); }).concat([el("th", { scope: "col", text: words.reason })]);
    return el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": "excluded" }, [
      el("thead", {}, [el("tr", {}, heads)]),
      el("tbody", {}, section.excluded.map(function (r, n) {
        function get(name) { return r.cells[at[name]]; }
        if (!printed) {
          return el("tr", { "data-key": r.key }, names.map(function (name) { return el("td", { text: get(name) }, [remarkNode(form, name, get)]); })
            .concat([el("td", { "data-cell": "reason", text: r.reason || words.not_given })]));
        }
        var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true, index: n + 1, reason: r.reason, nothing: words.not_given };
        return el("tr", { "data-key": r.key }, cells.map(function (c) {
          var td = formCell(c, get, ctx);
          td.setAttribute("data-cell", c.cell);
          ((form.browser || {}).marks || []).forEach(function (mark) {
            if (mark.places.indexOf(c.cell) < 0 || !meets(mark.test, get)) { return; }
            td.appendChild(document.createTextNode(" "));
            td.appendChild(markNode(mark, get));
          });
          return td;
        }));
      }))]);
  }

  /* A field the reader writes into: on the screen a box that grows with its
   * text, on paper the text alone, and nothing where it is empty. */
  function noteField(label, text, attributes, write) {
    var said = el("div", { class: "final-note-text", text: text });
    var area = el("textarea", { class: "form-control form-control-sm final-note-box", rows: "1", "aria-label": label, placeholder: label });
    Object.keys(attributes).forEach(function (n) { area.setAttribute(n, attributes[n]); });
    area.value = text;
    function grow() { area.style.height = "auto"; if (area.scrollHeight) { area.style.height = area.scrollHeight + 2 + "px"; } }
    area.addEventListener("input", function () {
      write(area.value); said.textContent = area.value; node.classList.toggle("is-empty", area.value.trim() === ""); grow(); remember();
    });
    var node = el("div", { class: "final-note" + (text.trim() === "" ? " is-empty" : "") }, [
      el("span", { class: "final-note-label", text: label + ": " }), said, area]);
    window.setTimeout(grow, 0);
    return node;
  }

  function finalSpecs() {
    return manifest.tables.filter(function (t) { return t.status === "built"; });
  }

  /* Gives the model of the final report, once the columns it reads are there. */
  function withFinal(done, without) {
    /* The tables with included rows, and the tables on which a row is
     * chosen: the chosen row is stated in the report whatever is included. */
    function rowsOf() {
      return finalSpecs().filter(function (t) { return selection.count(t.id) > 0 || selection.excludedKeys(t.id).length > 0 || t.choice; });
    }
    var withRows = rowsOf(), left = withRows.length, failed = null;
    function show() {
      if (failed && without) { without(); return; }
      if (failed) { window.alert("The data file data/" + failed + " could not be loaded; the final report cannot be shown."); return; }
      finalSpecs().forEach(function (t) { if (t.choice) { stillThere(t.id); } });
      done(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final, withBar({}).filter_bar, window.ReportSignatures.of(manifest), manifest.risk));
    }
    if (!left) { show(); return; }
    /* The columns the rows are printed from, and those their order is
     * read from: the sort of the table in the page. */
    var seen = views();
    function columnsFor(t) {
      var sort = (seen[t.id] && seen[t.id].sort) || t.default_sort || [];
      var names = t.key.concat(t.final_columns);
      if (t.form && t.form.follows) { names.push(t.form.follows.column); }
      if (t.choice) { names = names.concat(t.form.choice.cards || [], t.form.choice.lines); }
      sort.forEach(function (s) { if (t.files[s.column] && names.indexOf(s.column) < 0) { names.push(s.column); } });
      return names;
    }
    withRows.forEach(function (t) {
      ensureColumns(t.id, columnsFor(t), function (problem) {
        failed = failed || problem;
        if (--left > 0) { return; }
        /* a row included while the files were on their way may ask for more */
        var wait = failed ? [] : rowsOf().filter(function (one) { return !tables[one.id].holds(columnsFor(one)); });
        if (wait.length) { withFinal(done, without); } else { show(); }
      });
    });
  }

  /* What the reader wrote and drew, for the page: the drawings made for paper,
   * and under a classifier what it has no class for. */
  function withSaid(done) {
    var said = { drawings: [], gaps: {}, order: selection.order, tablets: selection.tablets, removed: selection.removed, edits: selection.edits, looks: selection.looks, circle: selection.circle, big: selection.big };
    gaps(function (found) {
      var of = said.gaps[GAPS_OF] = {};
      Object.keys(found).forEach(function (name) { of[name] = filled(manifest.labels.no_class_for, { lesion: found[name].join("; ") }); });
      if (!panels) { done(said); return; }
      panels.printed(function (list) {
        said.drawings = list.map(function (d) {
          return { id: d.id, title: d.title, said: [d.chosen, d.note].filter(Boolean), caption: d.caption || "", size: d.size, svg: d.svg };
        });
        done(said);
      });
    });
  }

  function openFinal() {
    withFinal(function (report) { withSaid(function (said) { drawFinal(report, said); }); });
  }

  /* A long word in a cell of the final report may break after each mark
   * inside it, so that no table asks for more than the width of the page. */
  function breakLong(node) {
    var texts = [], walk = document.createTreeWalker(node, 4 /* text */);
    while (walk.nextNode()) { texts.push(walk.currentNode); }
    texts.forEach(function (t) {
      var pieces = E.breakable(t.nodeValue);
      if (pieces.length < 2) { return; }
      pieces.forEach(function (piece, i) {
        if (i && !/\s$/.test(pieces[i - 1]) && !/^\s/.test(piece)) { t.parentNode.insertBefore(document.createElement("wbr"), t); }
        t.parentNode.insertBefore(document.createTextNode(piece), t);
      });
      t.parentNode.removeChild(t);
    });
  }

  /* Items of the final report, one per line: the label, the value, and a
   * second value after it. */
  function statedList(items, attribute) {
    var list = el("dl", { class: "final-items" });
    items.forEach(function (item) {
      var at = {}; at[attribute] = item.id || item.name;
      list.appendChild(el("dt", { title: item.about || "", text: item.label }));
      list.appendChild(el("dd", at, [item.text].concat(item.under ? [" ", el("span", { class: "final-under", text: "(" + item.under + ")" })] : [])));
    });
    return list;
  }

  /* The page of the final report (report_sheet.js), with what only the screen
   * has: a box to take a finding out and the fields the reader writes into. */
  function drawFinal(report, said) {
    var box = document.getElementById("final-body"), labels = manifest.labels || {}, n = printing();
    var made = window.ReportSheet.whole(manifest, report, said), page = window.ReportSheet.build(made.page, document), d = selection.drawingIds().length - made.withheld.length;
    var top = document.body.classList.contains("final-open") ? window.pageYOffset : 0;
    clear(box);
    box.appendChild(el("p", { class: "fr-screen", id: "final-count", text: filled(labels.final_holds, {
      findings: filled(n === 1 ? labels.one_finding : labels.n_findings, { n: thousands(n) }), drawings: filled(d === 1 ? labels.one_drawing : labels.n_drawings, { n: d }) }) }));
    box.appendChild(el("p", { class: "fr-screen", id: "final-order" }, [labels.final_order_about + " ", el("button", { type: "button", class: "cr-button", id: "final-standard-order",
      disabled: selection.hasOrder() ? null : "disabled", text: labels.final_standard_order, onclick: function () { selection.standardOrder(); remember(); openFinal(); } })]));
    drawOpen(box, report, made);
    drawWaits(box, made);
    drawOthers(box, made);
    made.notices.forEach(function (one) {
      if (one.kind !== "waits") { box.appendChild(el("div", { class: "fr-screen fr-notice", "data-notice": one.kind, role: "status", text: one.said })); }
    });
    box.appendChild(page);
    onPage = function () { return smallPrint(page, made); };
    removable(page, made);
    editable(page, made);
    onScreen(page, report, made);
    tabletsOnScreen(page, report);
    movable(page);
    drawTools(made);
    box.setAttribute("data-drawings", String(said.drawings.length));
    document.body.classList.add("final-open");
    document.getElementById("final-report").hidden = false;
    window.scrollTo(0, top);
    if (movedNow) {        /* the reader who moved a part by a button stays on it */
      var again = Array.prototype.filter.call(page.querySelectorAll(".fr-move"), function (m) { return m.getAttribute("data-moves") === movedNow.name && m.getAttribute("data-moves-in") === (movedNow.part || ""); })[0];
      var button = again && (again.querySelector('[data-act="' + movedNow.act + '"]:not(:disabled)') || again.querySelector("button:not(:disabled)"));
      if (button) { button.focus(); }
      movedNow = null;
    }
    if (tabletNow) {       /* and so does the one who switched a tablet or left a part out */
      var held = document.querySelector("#final-report " + tabletNow);
      if (held) { held.focus(); }
      tabletNow = null;
    }
  }

  /* What the reader has not accepted yet: the results that differ from those selected, and the rows
   * that are no longer in their table. One line above the page, on the screen only, with the list
   * and a button that stores the new values; another wording is used and not said. */
  function openItems(report, made) {
    var labels = manifest.labels || {}, n = report.changed.length, gone = report.missing.length;
    function named(m) { var part = made && made.parts["row:" + m.table + "|" + m.key]; return part ? part.title : m.key.split("|").join(" "); }
    var read = window.ReportSignatures.of(manifest) || { words: {} };
    var risk = manifest.risk && { of: manifest.risk.table, title: filled(manifest.risk.texts.title, { disease: manifest.risk.disease }), texts: manifest.risk.texts };
    function title(m) { return (specs[m.table] || {}).title || (risk && m.table === risk.of && risk.title) || (m.table === window.ReportSignatures.TABLE && read.title) || m.table; }
    function column(c) { return specs[c.table] ? (specs[c.table].labels || {})[c.column] || c.column : (risk && c.table === risk.of && risk.texts[c.column]) || read.words["sig_head_" + c.column] || c.column; }
    return {
      of: JSON.stringify([report.changed, report.missing]),
      said: [n ? filled(n === 1 ? labels.final_differs_one : labels.final_differs_many, { n: thousands(n) }) : "",
             gone ? filled(gone === 1 ? labels.final_gone_one : labels.final_gone_many, { n: thousands(gone) }) : ""].filter(Boolean).join(" "),
      list: report.changed.map(function (c) {
        return filled(labels.final_differs, { name: named(c), column: column(c), was: c.was, is: c.is, title: title(c) });
      }).concat(report.missing.map(function (m) { return filled(labels.final_gone, { name: named(m), title: title(m) }); }))
    };
  }
  function drawOpen(box, report, made) {
    var open = openItems(report, made), labels = manifest.labels || {};
    lastOpen = open;
    if (!open.said) { return; }
    box.appendChild(el("div", { class: "fr-screen", id: "final-differs", role: "status" }, [el("strong", { text: open.said }), " ",
      el("button", { type: "button", class: "cr-button", id: "final-accept", text: labels.final_accept, onclick: function () { accept(report); } }),
      el("details", {}, [el("summary", { text: labels.final_show_them }), el("ul", {}, open.list.map(function (t) { return el("li", { text: t }); }))])]));
  }
  /* The edits that wait because their original has changed: above the page, on the screen only, each with
   * the part it stands in and a button that goes to it, where both texts stand and the reader chooses. */
  function drawWaits(box, made) {
    var labels = manifest.labels || {}, list = made.notices.filter(function (one) { return one.kind === "waits"; });
    if (!list.length) { return; }
    box.appendChild(el("div", { class: "fr-screen fr-notice", id: "final-waits", "data-notice": "waits", role: "status" }, list.map(function (one) {
      return el("div", { "data-waits-for": one.name }, [el("strong", { text: one.part + ": " }), labels.final_edit_waits_here + " ",
        el("button", { type: "button", class: "cr-button", "data-act": "go-to", "aria-label": labels.final_go_to + ": " + one.part, text: labels.final_go_to, onclick: function () {
          var at = document.querySelector('#final-body .fr-waits[data-waits="' + CSS.escape(one.name) + '"]');
          at.scrollIntoView({ block: "center", behavior: "instant" });
          at.querySelector("button").focus({ preventScroll: true });
        } })]);
    })));
  }
  /* The included rows that belong to another choice than the one the report is printed for: one line above
   * the page, on the screen only, with the list and a button that takes their ticks out. Nothing is
   * asked: the rows are in the report again when their row is chosen. */
  function drawOthers(box, made) {
    var labels = manifest.labels || {};
    window.ReportSheet.saidOfOthers(manifest, made.others).forEach(function (one) {
      box.appendChild(el("div", { class: "fr-screen fr-others", "data-others-of": one.of, role: "status" }, [el("strong", { text: one.said }),
        el("details", {}, [el("summary", { text: labels.final_show_them }), el("ul", {}, one.list.map(function (t) { return el("li", { text: t }); })),
          el("button", { type: "button", class: "cr-button", "data-act": "others-out", text: labels.final_others_out, onclick: function () {
            one.rows.forEach(function (n) { selection.set(n.table, n.key, false); });
            remember();
            one.rows.forEach(function (n) { if (frames[n.table]) { frames[n.table].redraw(); } });
            openFinal();
          } })])]));
    });
  }
  function accept(report) {
    selection.accept(report);
    remember();
    openFinal();
  }
  /* Before the page is printed or the selection is saved with something open: asked once, and
   * never again for the same list. */
  var lastOpen = null, askedOf = null;
  function evenSo(open, go) {
    if (!open.said || open.of === askedOf) { go(); return; }
    askedOf = open.of;
    if (window.confirm(filled(manifest.labels.final_open_sure, { said: open.said }))) { go(); }
  }

  /* What brings the small print up to date. */
  var onPage = null;

  /* The small print again after the reader wrote into the page: the abbreviations that occur by
   * now, as they come out when the page is worked out from the start. */
  function smallPrint(page, made) {
    var words = [], walk = document.createTreeWalker(page, 4 /* text */), old = page.querySelector(".fr-fine");
    while (walk.nextNode()) { if (!walk.currentNode.parentNode.closest(".fr-screen, .fr-fine, title")) { words.push(walk.currentNode.nodeValue); } }
    function names(node) { return node ? Array.prototype.map.call(node.querySelectorAll("[data-abbreviation]"), function (n) { return n.getAttribute("data-abbreviation"); }).join("|") : ""; }
    var tree = made.fine(words.join(" "))[0], node = tree ? window.ReportSheet.build(tree, document) : null;
    if (names(node) === names(old)) { return; }
    if (old) { page.removeChild(old); }
    if (node) { page.appendChild(node); removable(node, made); editable(node, made); }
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
    box.appendChild(el("span", { class: "fr-choice", role: "group", "aria-label": labels.final_circle, id: "final-circle" }, [el("span", { text: labels.final_circle })].concat([
      el("span", { class: "cr-segment" }, ["copies", "rearrangements", "none"].map(function (name) {
        return el("button", { type: "button", "data-circle": name, "aria-pressed": String(made.circle === name), text: labels["final_circle_" + name],
          onclick: function () { selection.circle = name; focusAgain('[data-circle="' + name + '"]'); remember(); openFinal(); } });
      }))])));
    box.appendChild(el("button", { type: "button", class: "cr-button", id: "final-remove-empty", disabled: bare.length ? null : "disabled", text: labels.final_remove_empty, onclick: function () { leave(bare, true); } }));
    box.appendChild(el("details", { class: "fr-removed", id: "final-removed" }, [
      el("summary", { text: filled(labels.final_removed, { n: made.removed.length }) }),
      el("div", { class: "fr-removed-list" }, made.removed.length ? made.removed.map(function (name) {
        return el("div", { "data-removed": name }, [el("span", { text: made.parts[name].title }), el("button", { type: "button", class: "cr-button", "aria-label": labels.final_put_back + ": " + made.parts[name].title, text: labels.final_put_back, onclick: function () { putBack(name); } })]);
      }).concat([el("button", { type: "button", class: "cr-button", id: "final-put-back-all", text: labels.final_put_back_all, onclick: function () { made.removed.forEach(function (name) { selection.putBack(name); }); putBack(null); } })]) : [el("span", { text: labels.final_removed_none })])]));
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
    field.style.whiteSpace = runs.some(function (r) { return r[0].indexOf("\n") >= 0; }) ? "pre-wrap" : "";      /* its lines stay lines */
    Array.prototype.slice.call(field.childNodes).forEach(function (n) { if (n.nodeType !== 1 || !n.classList.contains("fr-screen")) { field.removeChild(n); } });
    var first = field.firstChild;
    window.ReportSheet.runNodes(runs).forEach(function (node) { field.insertBefore(window.ReportSheet.build(node, document), first); });
  }

  /* Makes a node a field the reader types into where it stands. `on` holds: write(runs), called at
   * every change; end(runs), when the reader leaves it; back, null or a function that takes the
   * original back; bare, for a field outside the final report, without the small bar over it. Pasted and dropped text comes in as words alone. */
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
    node.addEventListener("focus", function () { if (on.begin) { on.begin(); } if (!on.bare) { writeTools(node, on); } });
    node.addEventListener("input", function () { on.write(runsIn(node)); });
    node.addEventListener("blur", function () { on.end(runsIn(node)); if (on.bare) { return; } writeTools(null); if (!node.closest(".fr-fine")) { onPage(); } });
  }

  /* Runs once the click that took the reader out of a field is over: drawing the page again before
   * would take away what is clicked. */
  var pressed = false;
  document.addEventListener("pointerdown", function () { pressed = true; }, true);
  ["pointerup", "pointercancel"].forEach(function (n) { document.addEventListener(n, function () { pressed = false; }, true); });
  function settled(run) {
    function go() { ["pointerup", "pointercancel"].forEach(function (n) { document.removeEventListener(n, go, true); }); window.setTimeout(run, 0); }
    if (!pressed) { window.setTimeout(run, 0); return; }
    ["pointerup", "pointercancel"].forEach(function (n) { document.addEventListener(n, go, true); });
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
      var blank = ["fr-blank", "fr-line"].filter(function (c) { return node.classList.contains(c); }), before = null, wrote = false;
      /* A word or a cutoff of a signature changes its other words: the page is drawn again. */
      function steered() {
        var was = before;
        before = null;
        if (!was || JSON.stringify(was[name]) === JSON.stringify(selection.edits[name]) || !window.ReportSignatures.settle(manifest, name, was, selection)) { return; }
        remember();
        settled(function () {
          var at = document.activeElement, there = at && at.closest("#final-report") ? at.getAttribute("data-text") : null;
          if (there) { focusAgain('[data-text="' + CSS.escape(there) + '"]'); }
          if (document.body.classList.contains("final-open")) { openFinal(); }
        });
      }
      field(node, filled(labels.final_edit, { name: window.ReportSheet.saidIn(original).slice(0, 60) }), {
        begin: function () { before = JSON.parse(JSON.stringify(selection.edits)); wrote = false; },
        write: function (runs) {
          wrote = true;
          if (sameRuns(runs, original)) { selection.dropEdit(name); } else { selection.setEdit(name, original, runs); }
          blank.forEach(function (c) { node.classList.toggle(c, !runs.length); });
          mark();
          remember();
        },
        end: function () { steered(); if (wrote) { fill(node, name in selection.edits ? selection.edits[name].is : original); } },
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
    var labels = manifest.labels || {}, box = document.getElementById("final-edited"), n = Object.keys(selection.edits).filter(function (name) { return made.lost.indexOf(name) < 0 && made.elsewhere.indexOf(name) < 0; }).length;
    if (!box) { return; }
    box.textContent = filled(labels.final_n_edited, { n: n }) + (made.waiting.length ? ", " + filled(labels.final_n_waiting, { n: made.waiting.length }) : "") +
      (made.lost.length ? ", " + filled(labels.final_n_lost, { n: made.lost.length }) : "");
    document.getElementById("final-undo-edits").disabled = !Object.keys(selection.edits).length;
  }

  /* ---- the tablets the final report prints */

  var tabletNow = null;
  function focusAgain(selector) { tabletNow = selector; }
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
  }

  /* The chosen hypothesis was ticked or taken out in the final report itself. */
  function putInFinal(table, key, on) {
    ensureColumns(table, specs[table].key.concat(specs[table].final_columns), function (problem) {
      if (problem) { return; }
      selection.set(table, key, on, on ? finalCells(table, tables[table].rowOf(key)) : null);
      remember();
      if (frames[table]) { frames[table].redraw(); }
      openFinal();
    });
  }

  function tickOf(table, key, text) {
    var box = el("input", { type: "checkbox", "data-final-of": table, "data-final-key": key, onchange: function () { putInFinal(table, key, box.checked); } });
    box.checked = selection.has(table, key);
    return el("label", { class: "fr-screen fr-tick", title: text }, [box, el("span", { text: text })]);
  }

  /* A place of the page the reader types into, where it prints. `name` is that of its looks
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
  }

  /* The button that brings the large circle back under the part that names it, or leaves it out. */
  function bigCircle(page, made) {
    var labels = manifest.labels || {}, home = (manifest.final.sections || []).filter(function (p) { return (p.drawings || []).indexOf("circle") >= 0; })[0];
    var part = home && page.querySelector('[data-block="' + home.id + '"]'), there = !!page.querySelector('[data-block="drawing:circle"]') || made.withheld.indexOf("circle") >= 0;
    if (!part || !panels || !panels.has("circle")) { return; }
    part.appendChild(el("p", { class: "fr-screen fr-tools" }, [el("button", { type: "button", class: "cr-button", id: "final-big", "aria-pressed": String(there), text: there ? labels.final_big_out : labels.final_big_add,
      onclick: function () {
        selection.big = !there;
        if (!there) { selection.setDrawing("circle", true); selection.putBack("block:drawing:circle"); }
        focusAgain("#final-big"); remember(); openFinal();
      } })]));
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
    var labels = manifest.labels || {};
    bigCircle(page, made);
    /* Under each finding the field for what the reader makes of it. */
    Array.prototype.forEach.call(page.querySelectorAll("[data-table][data-key]"), function (node) {
      var table = node.getAttribute("data-table"), key = node.getAttribute("data-key"), row = node.tagName === "TR";
      var gene = node.tagName === "SPAN", name = gene ? shownWords(node) : "";
      var named = gene ? Array.prototype.filter.call(node.childNodes, function (n) { return !(n.classList && n.classList.contains("fr-screen")); }).map(function (n) { return n.cloneNode(true); }) : [];
      if (!specs[table] || !specs[table].form || !specs[table].form.findings) { return; }
      var words = labelsOf(specs[table]).interpretation, below = gene ? node.closest(".fr-words") : null;
      var said = Array.prototype.filter.call((below || node.parentNode).children, function (n) {
        return n.getAttribute("data-note-of") === table && n.getAttribute("data-key") === key;
      })[0] || null;
      var last = node;   /* what the services say stands under the row, the words of the reader under both */
      while (row && last.nextSibling && last.nextSibling.getAttribute("data-under-of") === table && last.nextSibling.getAttribute("data-key") === key) { last = last.nextSibling; }
      if (!said) {           /* nothing typed yet: the line stands on the screen only */
        var inside = (gene ? named.map(function (n) { return n.cloneNode(true); }).concat([" "]) : []).concat([el("span", { class: "fr-label", text: words + ": " }), el("span", { class: "fr-typed" })]);
        said = row ? el("tr", { class: "fr-note fr-screen", "data-note-of": table, "data-key": key }, [el("td", { colspan: node.children.length }, inside)])
                   : el("div", { class: "fr-note fr-screen", "data-note-of": table, "data-key": key }, inside);
        Array.prototype.forEach.call(said.querySelectorAll("[data-text]"), function (n) { n.removeAttribute("data-text"); n.removeAttribute("contenteditable"); });
        if (gene) { below.appendChild(said); } else { node.parentNode.insertBefore(said, last.nextSibling); }
      }
      typeInto(said.querySelector(".fr-typed"), table + "|" + key, gene ? name + ": " + words : words, { "data-interpretation-of": table, "data-row": key }, "", function (text) {
        selection.setInterpretation(table, key, text);
        said.classList.toggle("fr-screen", text === "");
      });
    });
    /* The chosen hypothesis and the drawing of the genome, where they stand. */
    var copies = page.querySelector('[data-part="karyotype"]');
    if (copies && report.choices.length) {
      var choice = report.choices[0], tools = el("div", { class: "fr-screen fr-tools" }, [tickOf(choice.table, choice.key, labels.final_with_karyotype)]);
      if (panels) {
        var draw = el("input", { type: "checkbox", id: "final-strip", onchange: function () { selection.setDrawing("genome", draw.checked); remember(); openFinal(); } });
        draw.checked = selection.hasDrawing("genome");
        tools.appendChild(el("label", { class: "fr-tick" }, [draw, el("span", { text: labels.final_with_strip })]));
      }
      copies.insertBefore(tools, copies.children[1] || null);
    }
    /* The final diagnosis, the reviewer and the day: typed here, saved with the selection. */
    ["diagnosis", "reviewer", "date"].forEach(function (name) {
      var words = page.querySelector("#final-" + name);
      if (!words) { return; }
      typeInto(words, name, labels["final_write_" + name], { "data-writes": name }, name === "diagnosis" ? labels.final_diagnosis_open : "", function (text) {
        selection.signed[name] = text;
        if (name !== "diagnosis") { words.classList.toggle("fr-line", text === ""); return; }
        /* The type follows the length of the diagnosis, and the arcs keep out of it. */
        var ring = made.ring(text), old = page.querySelector(".fr-ring > svg");
        if (!ring || !old) { return; }
        words.setAttribute("style", window.ReportSheet.fitStyle(made.fit(text)));
        old.parentNode.classList.toggle("fr-under", !made.fit(text).fits);
        old.parentNode.replaceChild(window.ReportSheet.build({ svg: ring }, document), old);
      });
    });
    var whole = page.querySelector("#case-interpretation");
    if (!whole) { return; }
    typeInto(whole, "case", labels.case_interpretation, { "data-writes": "case-interpretation" }, labels.final_no_interpretation, function (text) {
      selection.caseInterpretation = text;
      whole.parentNode.classList.toggle("fr-screen", text === "");   /* an empty box does not print */
    });
  }

  /* What the final report rests on, in the tab Files: the values in force of
   * every filter, the versions, and the rows the reader reviewed and does not
   * report. */
  function drawRecord(node) {
    withFinal(function (report) {
      var labels = manifest.labels || {}, always = manifest.final || {};
      clear(node);
      function part(name, title, inside) {
        node.appendChild(el("div", { class: "final-part", "data-part": name }, [el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: title })].concat(inside)));
      }
      if (report.filters.length) {
        part("filters", labels.final_filters, [el("p", { class: "final-view", text: labels.final_filters_about }), statedList(((report.bar || []).length ? [{ id: "bar", label: labels.filters_of_two_tabs, text: report.bar.join(" \u00b7 ") }] : []).concat(report.filters.map(function (f) {
          return { id: f.table, label: f.title, text: f.view.length ? f.view.join(" \u00b7 ") : labelsOf(specs[f.table]).no_filter, under: filled(labels.final_counts, f) };
        })), "data-filters-of")]);
      }
      var sources = window.ReportSheet.whole(manifest, report, { order: selection.order, tablets: selection.tablets, removed: selection.removed }).sources;
      if (sources) { part("sources", labels.final_tablets_left, [el("p", { class: "final-view", text: sources })]); }
      if ((always.versions || []).length) { part("versions", labels.final_versions, [statedList(always.versions, "data-item")]); }
      var left = report.sections.filter(function (s) { return (s.excluded || []).length; });
      part("excluded", labels.excluded, left.length ? left.map(function (s) {
        return [el("h4", { text: s.title + " (" + s.excluded.length + ")" }), excludedTable(specs[s.table], s)];
      }).reduce(joined, []) : [el("p", { class: "final-none", text: labels.excluded_none })]);
      Array.prototype.forEach.call(node.querySelectorAll(".final-table thead, .final-table tbody tr[data-key], .final-items dd"), breakLong);
    });
  }

  function closeFinal() {
    document.body.classList.remove("final-open");
    document.getElementById("final-report").hidden = true;
    if (panels) { panels.back(); }
  }

  /* The file of a selection also carries each included drawing as it stands
   * in the final report, so that the report can be printed without a browser
   * (bin/render_final_report.py); what the browser remembers does not. */
  function saveSelection() {
    withFinal(function (report) { evenSo(openItems(report), gatherSelection); }, gatherSelection);
  }

  function gatherSelection() {
    var choices = Object.keys(chosenKeys()), left = choices.length;
    function next() { if (--left <= 0) { writeSelection(); } }
    if (!left) { next(); }
    /* the file names each choice with its lines, which its table holds */
    choices.forEach(function (id) { ensureColumns(id, specs[id].key.concat(specs[id].form.choice.lines), next); });
  }

  function writeSelection() {
    var data = selection.toJSON(about());
    selection.build = manifest.build;
    function write() {
      var text = JSON.stringify(data, null, 2) + "\n";
      var link = el("a", { href: URL.createObjectURL(new Blob([text], { type: "application/json" })),
        download: manifest.case + ".selection.json" });
      document.body.appendChild(link); link.click(); document.body.removeChild(link);
    }
    if (panels && (data.drawings || []).length) { panels.carry(data.drawings, write); } else { write(); }
  }

  function loadSelection(file) {
    var reader = new FileReader();
    reader.onload = function () {
      try {
        selection = E.Selection.fromJSON(JSON.parse(String(reader.result)), { case: manifest.case });
      } catch (e) {
        window.alert("The selection was not loaded: " + e.message);
        return;
      }
      /* The views and the chosen rows saved with the selection: a table
       * takes the values that were in force when the selection was saved,
       * and a table on which a row is chosen the row that was chosen. */
      var saved = (selection.choices || {}).views || {};
      takeChosen((selection.choices || {}).chosen);
      takeBar((selection.choices || {}).filter_bar);
      savedViews = {};
      Object.keys(saved).forEach(function (id) { if (!frames[id]) { savedViews[id] = saved[id]; } });
      Object.keys(frames).forEach(function (id) {
        if (saved[id]) { frames[id].take(saved[id]); } else { frames[id].refresh(); }
      });
      framesOfSelection();
      remember();
        lostAgain();
      if (panels) { Object.keys(chosenKeys()).forEach(function (id) { panels.chosen(id); }); panels.loaded(); }
      barCounts();
    };
    reader.readAsText(file);
  }

  /* ------------------------------------------------------------------ */
  /* the page                                                            */
  /* ------------------------------------------------------------------ */

  /* The frame of a table: made when its part is first seen, or when a row of
   * it is in the selection. */
  function frameOf(id) {
    if (frames[id]) { return frames[id]; }
    var spec = specs[id], root = document.querySelector('.rt[data-table="' + id + '"]');
    if (!spec || spec.status !== "built" || !root) { return null; }
    var shape = spec.form ? spec.form.shape : "";
    frames[id] = shape === "events" ? new EventFrame(root, spec)
      : shape === "browser" ? new BrowserFrame(root, spec) : new Frame(root, spec);
    if (savedViews[id]) { var view = savedViews[id]; delete savedViews[id]; frames[id].take(view); }
    return frames[id];
  }

  function framesOfSelection() {
    manifest.tables.forEach(function (t) {
      if (t.status === "built" && (selection.count(t.id) || selection.excludedKeys(t.id).length)) { frameOf(t.id); }
    });
  }

  var tabInView = null, partOf = {};     // tab -> the part in view

  function partNode(tab, part) { return document.querySelector('.cr-tab[data-tab="' + tab + '"] > .cr-part[data-part="' + part + '"]'); }

  /* The part of a tab that holds a table, a chart or a view. */
  function partWith(tab, name) {
    var found = null;
    manifest.tabs.forEach(function (t) {
      if (t.id === tab) { t.parts.forEach(function (p) { if (p.items.some(function (i) { return i[1] === name; })) { found = found || p.id; } }); }
    });
    return found;
  }

  /* Shows a part of a tab and draws what stands in it. */
  function showPart(tab, part) {
    var section = document.querySelector('.cr-tab[data-tab="' + tab + '"]'), node = partNode(tab, part);
    if (!node) { return; }
    partOf[tab] = part;
    Array.prototype.forEach.call(section.children, function (child) {
      if (child.classList.contains("cr-part")) { child.hidden = child !== node; }
      if (child.classList.contains("cr-parts")) {
        Array.prototype.forEach.call(child.children, function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-part") === part ? "true" : "false"); });
      }
    });
    Array.prototype.forEach.call(node.querySelectorAll(".rt[data-table]"), function (root) {
      var fold = root.parentNode.closest("details.cr-folded");
      if (fold && !fold.open) { return; }
      var id = root.getAttribute("data-table"), there = frames[id], frame = frameOf(id);
      if (there && frame) { if (frame.headRow && !frame.isEvents) { frame.drawHead(); } frame.draw(); }
    });
    Array.prototype.forEach.call(node.querySelectorAll(".ch[data-chart]"), function (root) {
      var id = root.getAttribute("data-chart"), chart = (manifest.charts || []).filter(function (c) { return c.id === id; })[0];
      if (drawnCharts[id]) { drawnCharts[id].draw(); }
      else if (chart && chart.status === "built") { drawnCharts[id] = new ChartFrame(root, chart); }
    });
    /* A view of pages is given its page when its part is first opened. */
    Array.prototype.forEach.call(node.querySelectorAll(".pv[data-view]"), function (view) {
      var frame = view.querySelector("iframe.pv-frame");
      if (frame && !frame.getAttribute("src")) { showPage(view, frame.getAttribute("data-src")); }
    });
    if (panels) { panels.shown(node); }
    drawBars(node);
    var record = node.querySelector('[data-panel="record"]');
    if (record) { drawRecord(record); }
  }

  function showTab(id, part) {
    Array.prototype.forEach.call(document.querySelectorAll(".cr-tablink[data-tab], .cr-tab[data-tab]"), function (node) {
      var on = node.getAttribute("data-tab") === id;
      if (node.classList.contains("cr-tablink")) { node.classList.toggle("active", on); node.setAttribute("aria-current", on ? "page" : "false"); }
      else { node.hidden = !on; }
    });
    tabInView = id;
    var tab = manifest.tabs.filter(function (t) { return t.id === id; })[0];
    showPart(id, part || partOf[id] || (tab.parts[0] || {}).id);
    try { window.history.replaceState(null, "", "#tab=" + id); } catch (e) { /* a page that cannot keep its place */ }
  }

  /* Brings a table into view: its tab, its part, unfolded where it is folded. */
  function showTable(id) {
    var spec = specs[id];
    showTab(spec.tab, partWith(spec.tab, id));
    var fold = document.querySelector('details[data-folded="' + id + '"]');
    if (fold && !fold.open) { fold.open = true; }
    return frameOf(id);
  }

  /* The number beside the words of a tab: the rows a reader starts on. Where a
   * card of the case shows the table, the rows of that card. */
  function drawCounts() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-count-of]"), function (node) {
      var spec = specs[node.getAttribute("data-count-of")], card = null;
      if (!spec || spec.status !== "built") { return; }
      (manifest.case_cards || []).forEach(function (c) { if (c.table === spec.id) { card = c; } });
      startingRows(spec, card ? card.filters : {}, [], function (rows) { node.textContent = rows === null ? "" : thousands(rows.length); });
    });
  }

  /* The rows of the starting view of a table that meet further filters, for
   * the row that is chosen where the table follows one; null where its data
   * could not be loaded. `names` are the columns the caller reads. */
  function startingRows(spec, filters, names, done) {    /* done(rows, null) or done(null, file) */
    var state = E.startingState(spec), follows = spec.form && spec.form.follows, all = merged(state.filters, filters);
    if (follows && specs[follows.table] && specs[follows.table].status === "built") {
      all[follows.column] = { kind: "in", values: [chosenKey(follows.table)].concat(follows.every ? [follows.every] : []) };
    }
    var want = { filters: all, sort: state.sort, shown: [] };
    ensureColumns(spec.id, E.columnsNeeded(want).concat(spec.key, names), function (problem) {
      done(problem ? null : E.evaluate(tables[spec.id], want), problem);
    });
  }

  /* What a methylation classifier cannot say (report_classifier_gaps.tsv):
   * done({classifier: [lesion]}), the lesions found in the sample, under the
   * hypothesis that is chosen, that it has no class for. The printer without a
   * browser works out the same (classifier_gaps.py). */
  var GAPS_OF = "methylation_classifiers", GAPS_NAME = "addon";
  function gaps(done) {
    var list = manifest.classifier_gaps || [], out = {}, left = list.length, of = specs[GAPS_OF];
    if (!left || !of || of.status !== "built") { done(out); return; }
    var found = list.map(function () { return false; });
    function end() {
      list.forEach(function (g, i) {
        if (found[i] && (out[g.classifier] || []).indexOf(g.lesion) < 0) { (out[g.classifier] = out[g.classifier] || []).push(g.lesion); }
      });
      done(out);
    }
    list.forEach(function (g, i) {
      var beside = merged(g.only, {});
      beside[GAPS_NAME] = { kind: "in", values: [g.classifier] };
      ensureColumns(GAPS_OF, Object.keys(beside), function (problem) {
        var there = !problem && E.evaluate(tables[GAPS_OF], { filters: beside, sort: [] }).length;
        if (!there || !specs[g.table] || specs[g.table].status !== "built") { if (--left === 0) { end(); } return; }
        startingRows(specs[g.table], g.filters, [], function (rows) { found[i] = !!rows && rows.length >= g.at_least; if (--left === 0) { end(); } });
      });
    });
  }

  /* One page of a view of pages in its frame: the page another tool wrote,
   * from the report's own folder. The button of the page is marked and the
   * link beside the buttons opens the same page in a window of its own. */
  function showPage(view, file) {
    var frame = view.querySelector("iframe.pv-frame");
    var open = view.querySelector("a.pv-open");
    frame.setAttribute("src", file);
    frame.setAttribute("data-shown", file);
    if (open) { open.setAttribute("href", file); }
    Array.prototype.forEach.call(view.querySelectorAll("button.pv-pick"), function (button) {
      var on = button.getAttribute("data-page") === file;
      button.classList.toggle("active", on);
      button.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function start() {
    if (!manifest) {
      document.getElementById("report-problem").hidden = false;
      return;
    }
    manifest.tables.forEach(function (spec) {
      specs[spec.id] = spec;
      if (spec.status === "built") {
        tables[spec.id] = new E.Table({ id: spec.id, rows: spec.rows, columns: spec.columns, key: spec.key });
        /* What the outside services said of each row is held like a table
         * of its own: one column per service, row for row. */
        if (spec.blocks) {
          specs[spec.blocks.id] = { id: spec.blocks.id, files: spec.blocks.files };
          tables[spec.blocks.id] = new E.Table({ id: spec.blocks.id, rows: spec.rows, columns: spec.blocks.services, key: [] });
        }
      }
    });
    if (manifest.filter_bar && manifest.gene_groups) { bar = manifest.filter_bar; barState = openBar(); }
    recall();
    Array.prototype.forEach.call(document.querySelectorAll(".cr-tablink[data-tab]"), function (link) {
      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-tab")); });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".cr-parts > button[data-part]"), function (button) {
      button.addEventListener("click", function () { showPart(button.closest(".cr-tab").getAttribute("data-tab"), button.getAttribute("data-part")); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("a[data-goto]"), function (link) {
      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-goto")); window.scrollTo(0, 0); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("button[data-how]"), function (button) {
      var box = document.getElementById("how-" + button.getAttribute("data-how"));
      button.addEventListener("click", function () { box.hidden = !box.hidden; });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".pv[data-view]"), function (view) {
      Array.prototype.forEach.call(view.querySelectorAll("button.pv-pick"), function (button) {
        button.addEventListener("click", function () { showPage(view, button.getAttribute("data-page")); });
      });
    });
    /* What the panels ask of the page (report_panels.js). */
    var page = {
      manifest: manifest, E: E, el: el, clear: clear, filled: filled, thousands: thousands, tables: tables, specs: specs, frames: frames, charts: drawnCharts,
      selection: function () { return selection; }, remember: remember, finalCells: finalCells, remarkNode: remarkNode, remarksOf: remarksOf, ensureColumns: ensureColumns, loadFile: loadFile, drawn: drawn, showTable: showTable,
      chosenKey: chosenKey, choose: setChoice, breakLong: breakLong, gaps: gaps, gapsName: GAPS_NAME, gapsOf: GAPS_OF, showTab: showTab, showPart: showPart, partWith: partWith, startingRows: startingRows, stateNodes: stateNodes,
      bar: function () { return bar; }, barState: function () { return barState; }, barCounts: barCounts, tabletsNode: tabletsNode,
      noteField: noteField, field: field, fill: fill, settled: settled, shownAs: shownAs, styleOf: styleOf, isWord: isWord, unsaid: unsaid, pageAddress: pageAddress, hasPage: hasPage, labelsOf: labelsOf, frameOf: frameOf,
      drawChart: function (holder, chart, done, width) { return new ChartFrame(holder, chart, done, width); }
    };
    if (window.ReportPanels) { panels = window.ReportPanels(page); }
    framesOfSelection();
    var wanted = (window.location.hash.match(/tab=([a-z_]+)/) || [])[1];
    var first = manifest.tabs.filter(function (t) { return t.id === wanted; })[0] || manifest.tabs.filter(function (t) { return t.first; })[0] || manifest.tabs[0];
    showTab(first.id);
    drawCounts();
    /* A table that starts folded away is drawn again when it is unfolded:
     * what is in view can only be worked out once it has a height. */
    Array.prototype.forEach.call(document.querySelectorAll("details[data-folded]"), function (fold) {
      fold.addEventListener("toggle", function () {
        var id = fold.getAttribute("data-folded"), there = frames[id];
        if (fold.open && frameOf(id) && there) { there.draw(); }
      });
    });
    document.getElementById("final-open").addEventListener("click", openFinal);
    document.getElementById("final-close").addEventListener("click", closeFinal);
    document.getElementById("final-print").addEventListener("click", function () { evenSo(lastOpen, function () { window.print(); }); });
    document.getElementById("selection-save").addEventListener("click", saveSelection);
    document.getElementById("selection-load").addEventListener("change", function (ev) {
      if (ev.target.files.length) { loadSelection(ev.target.files[0]); }
      ev.target.value = "";
    });
    remember();
    window.REPORT_PAGE = { frames: frames, tables: tables, charts: drawnCharts, selection: function () { return selection; },
                           showTab: showTab, showPart: showPart, showTable: showTable, chosen: chosenKeys, choose: setChoice, panels: panels, frameOf: frameOf,
                           bar: function () { return barState; }, setBar: setBar };
  }

  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); }
  else { start(); }
})();
