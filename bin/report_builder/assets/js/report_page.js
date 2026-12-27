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
 * A figure (FigureFrame) draws the tracks the manifest gives it on one
 * axis, one under the other, from the values of their data files, and over
 * them the rows of a table of the report that belong to the chosen row.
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
  var SPARE = 12;        // rows drawn above and below what is in view
  var LIST = 40;         // a column with at most this many distinct values is filtered by a list
  var MANY = 500;        // including more rows than this at once is asked about first

  var manifest = null;
  var tables = {};       // id -> E.Table
  var specs = {};        // id -> the table's entry of the manifest
  var frames = {};       // id -> Frame
  var figures = {};      // the figures of the page, by name
  var drawnCharts = {};          // {chart: the frame that draws it}
  var chosen = {};       // id of a table on which a row is chosen -> the key of that row
  var selection = new E.Selection();
  var files = {};        // file -> "loading" | "loaded" | "failed"
  var kept = {};         // table -> key of a row that can be chosen -> column -> what its file holds
  var placed = {};       // table -> column that follows a choice -> the key whose cells the table holds
  var waiting = {};      // file -> [callbacks]
  var pieceText = {};    // table -> number of a piece of its rows -> the piece as its file holds it
  var pieceRowsOf = {};  // table -> [{number, rows}]: the pieces that were unpacked last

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
   * that row are loaded before done is called. */
  function ensureColumns(tableId, names, done) {
    var table = tables[tableId], spec = specs[tableId], need = [];
    var key = spec.following ? followKey(spec) : null;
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

  /* The state of every table: the values of its controls are filters of
   * this state, so a saved selection carries the values in force and the
   * final report can print them. */
  function views() {
    var out = {};
    Object.keys(frames).forEach(function (id) {
      out[id] = { filters: frames[id].state.filters, sort: frames[id].state.sort };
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
      var loaded = spec.key.every(function (n) { return table.has(n); });
      var row = loaded ? table.rowOf(key) : -1;
      spec.form.choice.lines.forEach(function (name) {
        if (row >= 0 && table.has(name)) { lines[name] = table.column(name).cell(row); }
      });
      out[id] = { key: key, start: spec.choice.start, lines: lines };
    });
    return out;
  }

  function about() {
    return { case: manifest.case, build: manifest.build, saved: new Date().toISOString(),
             choices: { views: views(), chosen: chosenRecord() } };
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
    if (button) { button.textContent = "Final report (" + selection.count() + " included)"; }
    drawOverview();
    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });
  }

  /* What the Overview states of the reader's work: the rows included on each
   * tab, and the cells of the row that is chosen in a table. */
  function drawOverview() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-included-tab]"), function (cell) {
      var tab = cell.getAttribute("data-included-tab"), n = 0;
      manifest.tables.forEach(function (t) { if (t.tab === tab) { n += selection.count(t.id); } });
      cell.textContent = String(n);
    });
    (manifest.overview || []).forEach(function (block) {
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
      out[follows.column] = { kind: "in", values: [chosenKey(follows.table)] };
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
    this.columnsButton = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "columns",
      onclick: function () { self.toggleChooser(); } });
    this.controlsRow = (this.form.controls || []).length ? controlRow(this, this.form, this.labels) : null;
    this.choiceBox = this.spec.choice ? el("div", { class: "cr-choice", "data-choice": this.spec.id }) : null;
    var bar = el("div", { class: "rt-bar" }, [
      this.counter,
      el("button", { type: "button", class: "btn btn-sm btn-outline-primary", "data-act": "reset", text: "Reset view",
        title: "Back to the starting view: its rows, its columns and its order",
        onclick: function () { self.reset(); } }),
      this.columnsButton,
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-default",
        text: "Include the default view", title: "Includes every row of the starting view of this table",
        onclick: function () { self.includeDefault(); } }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-shown",
        text: "Include all shown", onclick: function () { self.includeRows(self.rows); } }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",
        text: "Clear included", onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); self.drawChoice(); } })
    ]);
    if (this.form.findings) {
      this.excludedCount = el("span", { class: "text-muted rt-excluded-count" });
      this.clearButton = clearTriageButton(this);
      bar.insertBefore(this.excludedCount, this.counter.nextSibling);
      bar.appendChild(this.clearButton);
    }
    clear(this.root);
    [bar, this.controlsRow, this.message, this.chips, this.panel, this.scroll, this.choiceBox, this.detailBox].forEach(function (n) {
      if (n) { self.root.appendChild(n); }
    });
    this.scroll.addEventListener("scroll", function () { self.draw(); });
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
    });
    ensureColumns(this.spec.id, names, function (problem) {
      if (problem) { self.fail(problem); return; }
      if (self.spec.choice && self.table.rowOf(chosenKey(self.spec.id)) < 0) { delete chosen[self.spec.id]; }
      self.rows = E.evaluate(self.table, self.effective(state));
      self.scope = Object.keys(forced).length ? E.evaluate(self.table, { filters: forced, sort: [] }).length : self.table.rows;
      showControls(self, E.readControls(self.viewForm.controls, state.filters));
      self.drawHead();
      self.drawChips();
      self.drawCounter();
      self.scroll.scrollTop = 0;
      self.draw();
      self.drawChoice();
      if (self.spec.choice) { remember(); }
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
    this.counter.textContent = E.counterText(this.rows.length, this.scope, selection.count(this.spec.id));
    if (this.excludedCount) { drawTriage(this); }
    this.columnsButton.textContent = "Columns (" + this.state.shown.length + " of " + this.spec.columns.length + ")";
    var reset = this.root.querySelector('[data-act="reset"]');
    reset.disabled = E.sameState(this.state, E.startingState(this.spec));
  };

  Frame.prototype.width = function (name) { return (this.spec.widths || {})[name] || 140; };

  Frame.prototype.drawHead = function () {
    var self = this, sort = {};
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

  Frame.prototype.cellNode = function (name, row) {
    var text = this.table.column(name).cell(row), link = (this.spec.links || {})[name];
    if (this.form.file_links === name && manifest.published && !isWord(text) && !/\/$/.test(text)) {
      /* A file of the run, by the way from this report to the output folder. */
      return el("td", { title: text }, [el("a", { href: manifest.published + pathOf(text), target: "_blank", rel: "noopener", text: text })]);
    }
    if (!link) {
      /* A value the asset tables give a look is drawn with it; the cell
       * keeps the value itself in its title. */
      var style = styleOf(this.form.styles, name, text);
      if (style && LOOK[style.style]) { return el("td", { title: text }, [el("span", { class: LOOK[style.style], text: style.shown_as })]); }
      return el("td", { title: text, text: style ? style.shown_as : text });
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
    frame.excludedCount.textContent = filled(labelsOf(frame.spec).excluded_count, { n: thousands(selection.excludedKeys(frame.spec.id).length) });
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
    var view = this.scroll.clientHeight || 600;
    var first = Math.max(0, Math.floor(this.scroll.scrollTop / ROW) - SPARE);
    var last = Math.min(total, first + Math.ceil(view / ROW) + 2 * SPARE);
    var fixed = this.spec.choice ? 2 : 1, picked = this.spec.choice ? chosenKey(this.spec.id) : null;
    clear(this.body);
    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + first * ROW + "px" }, [el("td", { colspan: shown.length + fixed })]));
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
          self.showDetail(row);
        });
        self.body.appendChild(tr);
      })(this.rows[i]);
    }
    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + (total - last) * ROW + "px" }, [el("td", { colspan: shown.length + fixed })]));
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
    if (!this.choiceBox) { return; }
    var self = this, spec = this.spec, table = this.table, labels = this.labels;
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
    ensureColumns(this.spec.id, E.columnsNeeded(start), function (problem) {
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
      self.scroll.scrollTop = Math.max(0, (at - 3) * ROW);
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
   * text), the rest under a last heading; without groups, one list. */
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

  /* The controls of a form as one row: the show buttons, the steps and
   * the boxes. `frame` sets a control with setControl(name, value); what
   * was built is kept in frame.controls. */
  function controlRow(frame, form, labels) {
    var row = el("div", { class: "ev-filters" });
    frame.controls = {};
    form.controls.forEach(function (c) {
      var parts = controlParts(frame, c, labels);
      if (c.kind === "show") {
        row.appendChild(el("span", { class: "ev-control" }, [
          el("span", { class: "text-muted", text: labels.show + ":" })].concat(parts)));
        return;
      }
      row.appendChild(el("span", { class: "ev-control ev-gap" }, [
        el("span", { class: "text-muted", text: c.label, title: c.about })].concat(parts)));
    });
    return row;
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
    return [box, quick];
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

  /* Chooses a row. The included rows of the tables that follow, which
   * belong to another row, would no longer be shown: the reader is asked,
   * and they leave the selection, or the choice stays as it was. */
  /* The charts that mark rows by a table that follows a choice. */
  function lostAgain() {
    Object.keys(drawnCharts).forEach(function (id) { var c = drawnCharts[id]; if (c.ready) { c.withLost(function () { c.draw(); }); } });
  }

  function setChoice(tableId, key) {
    var old = chosenKey(tableId), labels = labelsOf(specs[tableId]), drop = [];
    if (key === old) { return true; }
    followers(tableId).forEach(function (t) {
      var table = tables[t.id], column = t.form.follows.column;
      selection.keys(t.id).forEach(function (k) {
        var row = table.rowOf(k);
        if (row >= 0 && table.column(column).cell(row) !== key) { drop.push([t.id, k]); }
      });
      selection.excludedKeys(t.id).forEach(function (k) {
        var row = table.rowOf(k);
        if (row >= 0 && table.column(column).cell(row) !== key) { drop.push([t.id, k, true]); }
      });
    });
    if (drop.length && !window.confirm(filled(labels.change_drops, { n: drop.length, key: old }))) {
      frames[tableId].draw();
      return false;
    }
    drop.forEach(function (d) { if (d[2]) { selection.exclude(d[0], d[1], false); } else { selection.set(d[0], d[1], false); } });
    chosen[tableId] = key;
    remember();
    frames[tableId].draw();
    frames[tableId].drawChoice();
    followers(tableId).forEach(function (t) { frames[t.id].hideDetail(); frames[t.id].refresh(); });
    dependents(tableId).forEach(followChoice);
    Object.keys(figures).forEach(function (id) { figures[id].draw(); });
    lostAgain();
    return true;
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
    var style = styleOf(styles, column, value);
    return style ? style.shown_as : value;
  }

  function badgeNode(styles, column, value, title) {
    var style = styleOf(styles, column, value);
    return el("span", { class: LOOK[style ? style.style : "plain"] || "ev-words", title: title || null,
      text: style ? style.shown_as : value });
  }

  function withUnit(form, column, text) {
    return thousands(text) + ((form.units || {})[column] ? " " + form.units[column] : "");
  }

  /* The cells among `columns` that state something, each with its unit
   * and in the words of the report, on one small line. */
  function smallLine(form, styles, columns, get) {
    var parts = [];
    columns.forEach(function (c) {
      var text = get(c);
      if (!isWord(text)) { parts.push(withUnit(form, c, shownAs(styles, c, text))); }
    });
    return parts.length ? el("div", { class: "small text-muted", text: parts.join(" · ") }) : null;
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
   *   print    true in the final report: links and words, no control */
  function formCell(cell, get, ctx) {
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
      if (ctx.print) {
        sides.forEach(function (s) {
          td.appendChild(s.href ? el("a", { href: s.href, target: "_blank", rel: "noopener", text: s.label })
                                : el("span", { class: "text-muted", text: s.label + ": " + s.none }));
          td.appendChild(el("div", { class: "small text-muted", text: s.locus }));
        });
      } else if (!built.length) {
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
      return el("td", { class: "text-end" + (isWord(text) ? " small text-muted" : ""), text: withUnit(form, c[0], text) });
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
    if (cell.kind === "tier" || cell.kind === "reason") {
      /* What the reader wrote; a row the reader wrote nothing for says so. */
      text = ctx[cell.kind] === undefined || ctx[cell.kind] === null ? "" : String(ctx[cell.kind]);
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
    this.opened = {};          // key -> true: the rows whose records are shown
    this.cells = this.form.cells.row;
    this.ready = false;        // true once the columns are loaded and the rows worked out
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
    var self = this, form = this.form, row = controlRow(this, form, form.labels);
    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-primary ev-gap", "data-act": "include-shown",
      text: form.labels.include_shown, onclick: function () { self.includeRows(self.rows); } }));
    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",
      text: form.labels.clear, onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } }));
    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-primary", "data-act": "reset",
      text: form.labels.reset, title: "Back to the starting view: its rows and its order", onclick: function () { self.reset(); } }));
    this.counter = el("span", { class: "text-muted ev-count", role: "status" });
    if (form.findings) {
      this.excludedCount = el("span", { class: "text-muted rt-excluded-count" });
      this.clearButton = clearTriageButton(this);
      row.appendChild(this.clearButton);
    }
    row.appendChild(this.counter);
    if (this.excludedCount) { row.appendChild(this.excludedCount); }
    this.inForce = el("div", { class: "ev-inforce" });
    this.message = el("div", { class: "rt-message", hidden: "hidden" });
    this.headRow = el("tr");
    this.body = el("tbody");
    this.more = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary ev-more", "data-act": "more", hidden: "hidden",
      onclick: function () { self.limit += self.form.rows_drawn; self.draw(); } });
    clear(this.root);
    [row, this.inForce, this.message,
     el("div", { class: "table-responsive" }, [el("table", { class: "table table-sm table-hover align-middle ev-table" },
       [el("thead", {}, [this.headRow]), this.body])]),
     this.more].forEach(function (n) { self.root.appendChild(n); });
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
    this.counter.textContent = this.words("count", { shown: this.rows.length, rows: this.table.rows,
      included: selection.count(this.spec.id) });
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
    this.opened = {};
    this.clearBoxes();
    this.refresh();
  };

  EventFrame.prototype.clearBoxes = function () { clearBoxes(this); };

  EventFrame.prototype.drawChoice = function () { /* a table shown as events has no chosen row */ };

  EventFrame.prototype.hideDetail = function () { this.opened = {}; };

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
    var tr = el("tr", { class: "ev-row" + (selection.has(this.spec.id, key) ? " rt-in" : "") + (selection.isExcluded(this.spec.id, key) ? " rt-out" : "") + (this.opened[key] ? " ev-open" : ""),
      "data-key": key });
    var ctx = this.context(row);
    this.cells.forEach(function (cell) {
      if (cell.kind === "open") {
        var n = cell.columns.length ? get(cell.columns[0]) : "";
        tr.appendChild(el("td", { class: "text-nowrap ev-toggle" }, [el("button", { type: "button", class: "btn btn-sm btn-link p-0",
          "data-act": "open", "aria-expanded": self.opened[key] ? "true" : "false",
          text: (self.opened[key] ? "▼" : "▶") + (n === "" ? "" : " " + n) })]));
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

  EventFrame.prototype.toggle = function (row) {
    var self = this, key = this.table.key(row), source = this.form.made_from;
    if (this.opened[key]) { delete this.opened[key]; this.draw(); return; }
    this.opened[key] = true;
    if (!source) { this.draw(); return; }
    ensureColumns(source, specs[source].columns, function (problem) {
      if (problem) { self.fail(problem); return; }
      self.draw();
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
    var box = el("td", { colspan: this.cells.length, class: "ev-detail-box" }, [cellList(this.spec, rest, get, form.styles)]);
    var tr = el("tr", { class: "ev-detail", "data-detail": table.key(row) }, [box]);
    if (!source || !form.columns.rows || !tables[source]) { return tr; }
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
    return tr;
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
        if (this.opened[this.table.key(row)]) { this.body.appendChild(this.detailNode(row)); }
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

  function ChartFrame(root, chart) {
    var self = this;
    this.root = root; this.chart = chart;
    this.tip = el("div", { class: "ch-tip", hidden: "hidden", role: "status" });
    /* Drawn again for the width it has: when the window changes, and for
     * paper when the page is printed. */
    window.addEventListener("resize", function () { self.draw(); });
    window.addEventListener("beforeprint", function () { self.paper = true; self.draw(); });
    window.addEventListener("afterprint", function () { self.paper = false; self.draw(); });
    var needed = Object.keys(chart.columns).map(function (part) { return chart.columns[part]; });
    ensureColumns(chart.data, specs[chart.data].key.concat(needed), function (problem) {
      if (problem) { self.fail(problem); return; }
      self.ready = true;
      self.withLost(function () { self.draw(); });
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
    var width = this.paper ? PAPER : this.root.clientWidth;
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
          var box = [x0, cy - 6, x0 + w, cy + 6];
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
      var i = nearest(ev), frame = frames[self.chart.data];
      if (i >= 0 && frame) { frame.goTo(i); }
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
    var narrow = width < 700 && !this.paper, wide = panels.length > 1 && !narrow ? Math.floor((width - 16) / 2) : Math.min(width, 760);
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
  /* a figure: tracks on one axis                                        */
  /* ------------------------------------------------------------------ */

  /* The colour of a look, on the white of the page: those of the printed
   * picture of the pipeline. */
  var INK = { strong: "#ec4647", cool: "#257de0", good: "#008a17", warm: "#b98900", plain: "#343a40", text: "#343a40" };
  var MEASURED = "rgba(73, 80, 87, 0.5)";
  var TRACK = { height: 150, left: 56, right: 10, top: 8, bottom: 18, foot: 16 };

  function numbersOf(column) {
    var numbers = column.numbers(), codes = column.codes;
    return function (row) { return numbers[codes ? codes[row] : 0]; };
  }

  /* Steps of a scale that read well: 1, 2 or 5 times a power of ten. */
  function niceStep(span, about) {
    var raw = span / Math.max(1, about), power = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), part = raw / power;
    return (part < 1.5 ? 1 : part < 3.5 ? 2 : part < 7.5 ? 5 : 10) * power;
  }

  function trimmed(number) { return String(Number(number.toPrecision(6))); }

  function FigureFrame(root, fig) {
    this.root = root;
    this.fig = fig;
    this.view = null;        // null: the whole genome; or the name of a chromosome
    this.tracks = [];        // {track, canvas, x0, x1, y, low, high, chrom, order}
    this.ready = false;
    this.drawn = {};         // track -> what was last drawn, for the tests and the readout
    this.build();
    this.load();
  }

  /* The table whose chosen row decides what is drawn over the tracks. */
  FigureFrame.prototype.choiceTable = function () {
    var found = null;
    this.fig.tracks.forEach(function (t) {
      var spec = t.overlay ? specs[t.overlay.table] : null;
      if (!found && spec && spec.status === "built" && spec.form.follows) { found = spec.form.follows.table; }
    });
    return found && specs[found] && specs[found].status === "built" ? found : null;
  };

  FigureFrame.prototype.words = function () {
    var owner = this.choiceTable();
    return merged(manifest.labels, owner ? specs[owner].form.labels : null);
  };

  FigureFrame.prototype.build = function () {
    var self = this;
    this.pager = el("div", { class: "fig-pager btn-group btn-group-sm flex-wrap", role: "group" });
    this.legend = el("div", { class: "fig-legend" });
    this.message = el("div", { class: "rt-message", hidden: "hidden" });
    this.readout = el("div", { class: "fig-readout", role: "status", text: manifest.labels.figure_place });
    clear(this.root);
    [this.pager, this.legend, this.message].forEach(function (n) { self.root.appendChild(n); });
    this.fig.tracks.forEach(function (track) {
      if (track.status !== "built") {
        self.root.appendChild(el("p", { class: "cr-empty fig-notrun", "data-track": track.id, text: track.title + ": " + track.status + ": " + track.reason }));
        return;
      }
      var canvas = el("canvas", { class: "fig-canvas", role: "img", "aria-label": track.title + ". " + track.about });
      var cross = el("div", { class: "fig-cross", hidden: "hidden" });
      var held = { track: track, canvas: canvas, cross: cross };
      self.tracks.push(held);
      self.root.appendChild(el("div", { class: "fig-track", "data-track": track.id }, [
        el("div", { class: "fig-title", title: track.about }, [el("strong", { text: track.title }),
          el("span", { class: "text-muted", text: track.data.rows ? "" : " " + (track.notes || []).join(" ") })]),
        el("div", { class: "fig-plot" }, [canvas, cross])]));
      canvas.addEventListener("mousemove", function (ev) { self.point(held, ev); });
      canvas.addEventListener("mouseleave", function () { self.unpoint(); });
    });
    this.root.appendChild(this.readout);
    window.addEventListener("resize", function () { self.draw(); });
  };

  FigureFrame.prototype.fail = Frame.prototype.fail;

  /* Loads the values of the tracks and the columns of the tables that are
   * drawn over them. */
  FigureFrame.prototype.load = function () {
    var self = this, wanted = [];
    this.tracks.forEach(function (held) {
      var track = held.track, over = track.overlay;
      wanted.push([track.data.id, track.data.columns]);
      if (over) {
        var names = [over.value, over.chrom, over.start, over.end, over.state], spec = specs[over.table];
        if (spec.form.follows) { names.push(spec.form.follows.column); }
        wanted.push([over.table, names]);
      }
    });
    var left = wanted.length, failed = null;
    if (!left) { this.ready = true; return; }
    wanted.forEach(function (w) {
      ensureColumns(w[0], w[1], function (problem) {
        failed = failed || problem;
        if (--left === 0) {
          if (failed) { self.fail(failed); return; }
          self.prepare();
          self.ready = true;
          self.draw();
        }
      });
    });
  };

  /* The axis: the chromosomes the tracks and what is drawn over them
   * name, in the order a reader expects, each as long as the furthest
   * place any of them holds on it. */
  FigureFrame.prototype.prepare = function () {
    var self = this, reach = Object.create(null);
    function see(name, place) { if (!isNaN(place) && !(reach[name] >= place)) { reach[name] = place; } }
    this.tracks.forEach(function (held) {
      var track = held.track, table = tables[track.data.id], roles = track.roles;
      var chrom = table.column(roles.chrom), start = numbersOf(table.column(roles.start));
      var end = roles.end ? numbersOf(table.column(roles.end)) : start;
      for (var r = 0; r < table.rows; r++) { see(chrom.cell(r), end(r)); }
      var over = track.overlay;
      if (over) {
        var from = tables[over.table], names = from.column(over.chrom), ends = numbersOf(from.column(over.end));
        for (var s = 0; s < from.rows; s++) { see(names.cell(s), ends(s)); }
      }
    });
    this.names = Object.keys(reach).sort(E.naturalCompare);
    this.offset = Object.create(null);
    this.length = reach;
    this.total = 0;
    this.names.forEach(function (name) { self.offset[name] = self.total; self.total += reach[name]; });
    this.tracks.forEach(function (held) {
      var track = held.track, table = tables[track.data.id], roles = track.roles, n = table.rows;
      var chrom = table.column(roles.chrom), start = numbersOf(table.column(roles.start));
      var end = roles.end ? numbersOf(table.column(roles.end)) : null;
      var value = numbersOf(table.column(roles.value));
      var low = roles.low ? numbersOf(table.column(roles.low)) : null, high = roles.high ? numbersOf(table.column(roles.high)) : null;
      held.x0 = new Float64Array(n); held.x1 = end ? new Float64Array(n) : null; held.y = new Float64Array(n);
      held.low = low ? new Float64Array(n) : null; held.high = high ? new Float64Array(n) : null;
      held.table = table; held.chrom = chrom;
      /* which chromosome a mark is on, by its place in the axis: a view
       * of one chromosome holds its marks and no mark of its neighbours,
       * whatever lies exactly where the two meet */
      held.where = new Uint16Array(n);
      var place = Object.create(null);
      self.names.forEach(function (name, i) { place[name] = i; });
      var rising = true;
      for (var r = 0; r < n; r++) {
        var at = self.offset[chrom.cell(r)];
        held.where[r] = place[chrom.cell(r)];
        held.x0[r] = at + start(r);
        if (end) { held.x1[r] = at + end(r); }
        held.y[r] = value(r);
        if (low) { held.low[r] = low(r); held.high[r] = high(r); }
        if (r && held.x0[r] < held.x0[r - 1]) { rising = false; }
      }
      held.order = new Uint32Array(n);
      for (var i = 0; i < n; i++) { held.order[i] = i; }
      if (!rising) { held.order.sort(function (a, b) { return held.x0[a] - held.x0[b]; }); }
    });
    clear(this.pager);
    function button(label, view) {
      self.pager.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-view": view === null ? "" : view,
        text: label, onclick: function () { self.view = view; self.draw(); } }));
    }
    button(manifest.labels.figure_whole, null);
    this.names.forEach(function (name) { button(name.replace(/^chr/, ""), name); });
  };

  /* The rows of the table drawn over a track that belong to the chosen
   * row: [{chrom, x0, x1, value, state}]. */
  FigureFrame.prototype.over = function (track) {
    var over = track.overlay, out = [];
    if (!over) { return out; }
    var spec = specs[over.table], table = tables[over.table], follows = spec.form.follows;
    var wanted = follows && specs[follows.table].status === "built" ? chosenKey(follows.table) : null;
    var by = follows ? table.column(follows.column) : null;
    var chrom = table.column(over.chrom), start = numbersOf(table.column(over.start)), end = numbersOf(table.column(over.end));
    var value = numbersOf(table.column(over.value)), state = table.column(over.state);
    for (var r = 0; r < table.rows; r++) {
      if (by && wanted !== null && by.cell(r) !== wanted) { continue; }
      var at = this.offset[chrom.cell(r)], v = value(r);
      if (at === undefined || isNaN(v) || isNaN(start(r)) || isNaN(end(r))) { continue; }
      out.push({ chrom: chrom.cell(r), x0: at + start(r), x1: at + end(r), value: v, state: state.cell(r) });
    }
    return out;
  };

  FigureFrame.prototype.stateStyle = function (track, state) {
    var over = track.overlay;
    return (((this.fig.styles || {})[over.table] || {})[over.state] || {})[state] || null;
  };

  /* The scale of a track over the part of the axis in view. */
  FigureFrame.prototype.scale = function (held, only, lines) {
    var range = held.track.range, lo = Infinity, hi = -Infinity, n = held.y.length;
    function see(v) { if (!isNaN(v)) { if (v < lo) { lo = v; } if (v > hi) { hi = v; } } }
    if (range.kind !== "fixed") {
      for (var r = 0; r < n; r++) {
        if (only >= 0 && held.where[r] !== only) { continue; }
        see(held.y[r]);
        if (held.high) { see(held.high[r]); see(held.low[r]); }
      }
      lines.forEach(function (l) { see(l.value); });
    }
    if (range.kind === "fixed") { return [range.low, range.high]; }
    if (range.kind === "symmetric") {
      var most = Math.max(Math.abs(lo), Math.abs(hi));
      most = !isFinite(most) ? range.low : Math.min(range.high, Math.max(range.low, most * 1.05));
      return [-most, most];
    }
    return [0, !isFinite(hi) ? range.low : Math.min(range.high, Math.max(range.low, hi * 1.05))];
  };

  FigureFrame.prototype.draw = function () {
    if (!this.ready || !this.root.offsetParent) { return; }
    var self = this, words = this.words(), owner = this.choiceTable();
    var from = this.view === null ? 0 : this.offset[this.view];
    var to = this.view === null ? this.total : from + this.length[this.view];
    var width = Math.max(480, this.root.clientWidth), ratio = window.devicePixelRatio || 1;
    Array.prototype.forEach.call(this.pager.children, function (b) {
      b.classList.toggle("active", b.getAttribute("data-view") === (self.view === null ? "" : self.view));
    });
    this.from = from; this.to = to;
    var seen = Object.create(null), only = this.view === null ? -1 : this.names.indexOf(this.view);
    this.tracks.forEach(function (held, index) {
      var track = held.track, last = index === self.tracks.length - 1;
      var height = TRACK.height + (last ? TRACK.foot : 0), canvas = held.canvas;
      canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
      canvas.style.width = width + "px"; canvas.style.height = height + "px";
      var g = canvas.getContext("2d");
      g.setTransform(ratio, 0, 0, ratio, 0, 0);
      g.clearRect(0, 0, width, height);
      var left = TRACK.left, right = width - TRACK.right, top = TRACK.top, bottom = TRACK.height - TRACK.bottom;
      var lines = self.over(track).filter(function (l) { return self.view === null || l.chrom === self.view; });
      var mirrored = track.overlay && track.overlay.mirror;
      var scale = self.scale(held, only, lines);
      function X(x) { return left + (x - from) / (to - from) * (right - left); }
      function Y(v) { return bottom - (Math.min(scale[1], Math.max(scale[0], v)) - scale[0]) / (scale[1] - scale[0]) * (bottom - top); }
      held.X = X; held.plot = { left: left, right: right, top: top, bottom: bottom };

      /* the scale: a few lines across, their values at the left */
      g.font = "11px system-ui, sans-serif"; g.textBaseline = "middle"; g.textAlign = "right";
      var step = niceStep(scale[1] - scale[0], 4);
      for (var v = Math.ceil(scale[0] / step - 1e-9) * step; v <= scale[1] + step * 1e-9; v += step) {
        g.strokeStyle = Math.abs(v) < step * 1e-6 ? "#adb5bd" : "#e9ecef"; g.lineWidth = 1;
        g.beginPath(); g.moveTo(left, Math.round(Y(v)) + 0.5); g.lineTo(right, Math.round(Y(v)) + 0.5); g.stroke();
        g.fillStyle = "#6c757d"; g.fillText(trimmed(v), left - 6, Y(v));
      }
      /* the chromosomes: a line where one ends; their names under the last track */
      g.textAlign = "center"; g.textBaseline = "top";
      self.names.forEach(function (name) {
        var a = self.offset[name], b = a + self.length[name];
        if (b < from || a > to) { return; }
        if (b <= to) {
          g.strokeStyle = "#ced4da"; g.lineWidth = 1;
          g.beginPath(); g.moveTo(Math.round(X(b)) + 0.5, top); g.lineTo(Math.round(X(b)) + 0.5, bottom); g.stroke();
        }
        if (last && self.view === null && X(b) - X(a) > 16) {
          g.fillStyle = "#495057"; g.fillText(name.replace(/^chr/, ""), (X(a) + X(b)) / 2, bottom + 4);
        }
      });
      if (last && self.view !== null) {
        var mb = niceStep((to - from) / 1e6, 8);
        g.fillStyle = "#495057";
        for (var m = 0; m * 1e6 <= to - from; m += mb) { g.fillText(trimmed(m) + " Mb", X(from + m * 1e6), bottom + 4); }
      }
      g.strokeStyle = "#adb5bd"; g.lineWidth = 1; g.strokeRect(left + 0.5, top + 0.5, right - left - 1, bottom - top - 1);

      /* the measured values */
      var points = 0, n = held.y.length;
      g.fillStyle = MEASURED; g.strokeStyle = MEASURED; g.lineWidth = 1;
      for (var r = 0; r < n; r++) {
        var x0 = held.x0[r], x1 = held.x1 ? held.x1[r] : x0, y = held.y[r];
        if ((only >= 0 && held.where[r] !== only) || isNaN(y)) { continue; }
        points++;
        var a = Math.max(left, X(x0)), b = Math.min(right, X(x1));
        if (held.high) {
          g.beginPath(); g.moveTo((a + b) / 2, Y(held.low[r])); g.lineTo((a + b) / 2, Y(held.high[r])); g.stroke();
        }
        g.fillRect(a - (b - a < 2 ? 1 : 0), Y(y) - 1, Math.max(2, b - a), 2);
      }
      /* what the chosen row predicts, drawn over them */
      lines.forEach(function (l) {
        var style = self.stateStyle(track, l.state), look = style ? style.style : "plain";
        seen[l.state] = { look: look, text: style ? style.shown_as : l.state };
        g.strokeStyle = INK[look] || INK.plain; g.lineWidth = 2;
        (mirrored ? [l.value, 1 - l.value] : [l.value]).forEach(function (value) {
          g.beginPath(); g.moveTo(Math.max(left, X(l.x0)), Y(value)); g.lineTo(Math.min(right, X(l.x1)), Y(value)); g.stroke();
        });
      });
      self.drawn[track.id] = { points: points, lines: lines.length, scale: scale, view: self.view,
                               chosen: owner ? chosenKey(owner) : null };
    });
    /* the key: the measured values, then the states that are in view */
    clear(this.legend);
    this.legend.appendChild(el("span", { class: "fig-key" }, [el("span", { class: "fig-swatch", style: "background:" + MEASURED }), " " + words.figure_measured]));
    if (owner) {
      this.legend.appendChild(el("span", { class: "fig-key fig-key-chosen", "data-chosen": chosenKey(owner),
        text: filled(words.figure_predicted, { key: chosenKey(owner) }) + ":" }));
    }
    Object.keys(seen).sort().forEach(function (state) {
      self.legend.appendChild(el("span", { class: "fig-key", "data-state": state }, [
        el("span", { class: "fig-swatch fig-line", style: "background:" + (INK[seen[state].look] || INK.plain) }), " " + seen[state].text]));
    });
    this.unpoint();
  };

  /* The place under the pointer and what each track holds there. */
  FigureFrame.prototype.point = function (held, ev) {
    var self = this, box = held.canvas.getBoundingClientRect(), px = ev.clientX - box.left, plot = held.plot;
    if (!plot || px < plot.left || px > plot.right) { this.unpoint(); return; }
    var x = this.from + (px - plot.left) / (plot.right - plot.left) * (this.to - this.from);
    this.tracks.forEach(function (t) { t.cross.hidden = false; t.cross.style.left = px + "px"; });
    this.readout.textContent = this.read(x, (this.to - this.from) / (plot.right - plot.left) * 6);
  };

  FigureFrame.prototype.unpoint = function () {
    this.tracks.forEach(function (t) { t.cross.hidden = true; });
    this.readout.textContent = manifest.labels.figure_place;
  };

  /* What the figure holds at a place of the axis, in words: the place,
   * and for each track the measured value nearest to it (no further than
   * `near`) and what is drawn over the track there. */
  FigureFrame.prototype.read = function (x, near) {
    var self = this, words = this.words(), name = null;
    this.names.forEach(function (n) { if (x >= self.offset[n] && x <= self.offset[n] + self.length[n]) { name = name || n; } });
    if (name === null) { return manifest.labels.figure_place; }
    var parts = [name + ":" + thousands(String(Math.round(x - this.offset[name])))];
    this.tracks.forEach(function (held) {
      var order = held.order, lo = 0, hi = order.length - 1, best = -1, text = [];
      while (lo <= hi) {
        var mid = (lo + hi) >> 1;
        if (held.x0[order[mid]] <= x) { best = mid; lo = mid + 1; } else { hi = mid - 1; }
      }
      /* of the chromosome the place is on: never a mark or a line of its
       * neighbour, whatever lies exactly where the two meet */
      var pick = -1, far = near, on = self.names.indexOf(name);
      [best, best + 1].forEach(function (i) {
        if (i < 0 || i >= order.length) { return; }
        var r = order[i], d = held.x1 && x >= held.x0[r] && x <= held.x1[r] ? 0 : Math.abs(held.x0[r] - x);
        if (held.where[r] === on && d <= far && !isNaN(held.y[r])) { far = d; pick = r; }
      });
      text.push(pick < 0 ? words.figure_nothing : words.figure_measured + " " + trimmed(held.y[pick]));
      self.over(held.track).forEach(function (l) {
        if (l.chrom !== name || x < l.x0 || x > l.x1) { return; }
        var style = self.stateStyle(held.track, l.state);
        text.push(filled(words.figure_predicted, { key: self.choiceTable() ? chosenKey(self.choiceTable()) : "" }).trim() + " " +
          trimmed(l.value) + " (" + (style ? style.shown_as : l.state) + ")");
      });
      parts.push(held.track.title + ": " + text.join("; "));
    });
    return parts.join(" · ");
  };

  /* ------------------------------------------------------------------ */
  /* a table shown as a browser                                          */
  /* ------------------------------------------------------------------ */

  /* The form follows the variant browser of nf-core-tspipe: a panel of
   * filters, a menu of sorts, one card per row and, beside the cards, the
   * row that is opened. A row has one of three states: included, excluded
   * with a reason, neither. What a card shows, its marks, the links and
   * the buttons of an opened row and every word of the form are in the
   * manifest, from the asset tables; nothing here names a column.
   *
   * Only the cards in view are in the page. As cards, a table of some
   * hundred thousand rows is taller than a browser scrolls: beyond SPACE
   * the frame keeps its own place among the cards (offset) and moves the
   * bar in proportion, so that the wheel and the keys still move card by
   * card and the bar still reaches the last row. */
  var CARD = 100;        // the height of a card in px, as in report.css
  var CARD_SPARE = 4;    // cards drawn above and below what is in view
  var SPACE = 6000000;   // the tallest list a browser is given to scroll, in px
  var PIECES_KEPT = 6;   // the pieces of rows that stay unpacked
  /* The list of cards and the opened row fill the window from where the list
   * begins to its lower edge. On a window no wider than NARROW (report.css
   * uses the same number) the opened row stands under the cards and takes
   * more than half of that height. */
  var NARROW = 1340;     // px
  var LEAST = 0.6;       // the least share of the window's height they take
  var MARGIN = 12;       // px left free under them
  /* How the column that lists every transcript of a variant is written
   * (bin/merge_variant_annotations.py, in the form of nf-core-tspipe): its
   * entries joined by ENTRY, the fields of an entry by FIELD, the flags of
   * the last field by FLAG. */
  var ENTRY = ";", FIELD = "|", FLAG = "+";

  /* A cell that states something: not a word of the report that stands
   * for no value. */
  function stated(text) { return !isWord(text); }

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
  function transcriptsNode(text, labels) {
    var entries = stated(text) ? text.split(ENTRY) : [], head = labels.transcript_fields.split("|");
    return el("details", { class: "vb-transcripts", "data-transcripts": String(entries.length) }, [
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
    var self = this, labels = this.labels;
    this.viewForm.browser = this.browser;
    this.counter = el("span", { class: "rt-counter", role: "status" });
    this.excludedCount = el("span", { class: "text-muted vb-excluded-count" });
    this.leftOut = this.browser.left_out ? el("span", { class: "vb-left-out" }) : null;
    this.message = el("div", { class: "rt-message", hidden: "hidden" });
    this.chips = el("div", { class: "rt-chips" });
    this.body = el("tbody");
    this.cards = el("table", { class: "vb-cards" }, [
      el("colgroup", {}, [el("col", { class: "vb-col-state" }), el("col"), el("col", { class: "vb-col-side" })]), this.body]);
    this.space = el("div", { class: "vb-space" }, [this.cards]);
    this.scroll = el("div", { class: "rt-scroll vb-scroll", tabindex: "0" }, [this.space]);
    this.detailBox = el("div", { class: "rt-detail vb-detail", hidden: "hidden" });
    this.split = el("div", { class: "vb-split" }, [this.scroll, this.detailBox]);
    this.sortMenu = el("select", { class: "form-select form-select-sm vb-sort", "data-act": "sort", "aria-label": labels.sort_by,
      onchange: function () {
        self.state.sort = JSON.parse(JSON.stringify(self.browser.sorts[Number(self.sortMenu.value)].sort));
        self.refresh();
      } });
    this.browser.sorts.forEach(function (s, i) { self.sortMenu.appendChild(el("option", { value: String(i), text: s.label })); });
    this.otherSort = el("option", { value: "-1", text: labels.custom, hidden: "hidden" });
    this.sortMenu.appendChild(this.otherSort);
    this.filters = controlPanel(this, this.form, labels);
    this.clearButton = clearTriageButton(this);
    var bar = el("div", { class: "rt-bar" }, [
      this.counter].concat(this.leftOut ? [this.leftOut] : [], [this.excludedCount,
      el("label", { class: "vb-sort-label" }, [el("span", { class: "text-muted", text: labels.sort_by }), this.sortMenu]),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-shown",
        text: "Include all shown", onclick: function () { self.includeRows(self.rows); } }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",
        text: "Clear included", onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } }),
      this.clearButton
    ]));
    clear(this.root);
    this.root.appendChild(el("div", { class: "vb" }, [this.filters,
      el("div", { class: "vb-main" }, [bar, this.message, this.chips, this.split])]));
    this.scroll.addEventListener("scroll", function () { self.scrolled(); });
    this.scroll.addEventListener("wheel", function (ev) { self.wheel(ev); }, { passive: false });
    this.scroll.addEventListener("keydown", function (ev) { self.keys(ev); });
    window.addEventListener("resize", function () { self.draw(); });
    /* A part of the introduction that is unfolded moves the list down. */
    var section = this.root.parentNode;
    while (section && !(section.classList && section.classList.contains("cr-tab"))) { section = section.parentNode; }
    if (section) { section.addEventListener("toggle", function () { self.draw(); }, true); }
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
    var names = E.columnsNeeded(this.state).concat(this.spec.key, this.spec.final_columns, this.browser.columns);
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
    ensureColumns(this.spec.id, this.needed(), function (problem) {
      if (problem) { self.fail(problem); return; }
      self.rows = E.evaluate(self.table, self.effective(state));
      self.scope = self.table.rows;
      self.ready = true;
      fillTicks(self);
      showControls(self, E.readControls(self.viewForm.controls, state.filters));
      self.drawChips();
      self.drawCounter();
      self.drawLeftOut();
      self.offset = 0;
      self.at = 0;
      self.scroll.scrollTop = 0;
      self.draw();
    });
  };

  BrowserFrame.prototype.drawCounter = function () {
    var id = this.spec.id, named = E.namedSort(this.viewForm, this.state.sort);
    /* A browser can hold hundreds of thousands of rows: its numbers carry
     * the marks of their thousands. */
    this.counter.textContent = E.counterText(thousands(this.rows.length), thousands(this.scope), thousands(selection.count(id)));
    drawTriage(this);
    this.root.querySelector('[data-act="reset"]').disabled = E.sameState(this.state, E.startingState(this.spec));
    this.otherSort.hidden = named >= 0;
    this.sortMenu.value = String(named);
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
    var view = this.scroll.clientHeight || 600, full = this.rows.length * CARD;
    var space = Math.min(full, SPACE);
    return { view: view, full: full, space: space, last: Math.max(0, full - view),
             scale: full > space && space > view ? (full - view) / (space - view) : 1 };
  };

  BrowserFrame.prototype.scrolled = function () {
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
    if (g.scale === 1 || ev.ctrlKey) { return; }
    ev.preventDefault();
    this.moveTo(this.offset + (ev.deltaMode === 1 ? ev.deltaY * 40 : ev.deltaMode === 2 ? ev.deltaY * g.view : ev.deltaY));
  };

  BrowserFrame.prototype.keys = function (ev) {
    var g = this.geometry(), page = Math.max(CARD, g.view - CARD);
    if (g.scale === 1 || ev.target !== this.scroll) { return; }
    var by = { ArrowDown: CARD, ArrowUp: -CARD, PageDown: page, PageUp: -page }[ev.key];
    if (ev.key === "Home") { ev.preventDefault(); this.moveTo(0); }
    else if (ev.key === "End") { ev.preventDefault(); this.moveTo(g.last); }
    else if (by) { ev.preventDefault(); this.moveTo(this.offset + by); }
  };

  /* Draws the cards that are in view, and no others. */
  BrowserFrame.prototype.draw = function () {
    if (!this.ready) { return; }
    this.fit();
    var total = this.rows.length, g = this.geometry();
    this.space.style.height = (total ? g.space : CARD) + "px";
    var offset = Math.max(0, Math.min(this.offset, g.last));
    var first = Math.max(0, Math.floor(offset / CARD) - CARD_SPARE);
    var last = Math.min(total, Math.ceil((offset + g.view) / CARD) + CARD_SPARE);
    this.cards.style.top = (this.scroll.scrollTop + first * CARD - offset) + "px";
    clear(this.body);
    for (var i = first; i < last; i++) { this.body.appendChild(this.cardNode(this.rows[i])); }
    if (!total) { this.body.appendChild(el("tr", { class: "rt-none" }, [el("td", { colspan: "3", text: this.labels.none_shown })])); }
  };

  BrowserFrame.prototype.get = function (row) {
    var table = this.table;
    return function (name) { return table.column(name).cell(row); };
  };

  /* The change a card and an opened row are headed by: the first of the
   * columns the form names that states something. */
  BrowserFrame.prototype.mainText = function (get) {
    var main = "";
    this.browser.card.main.forEach(function (name) { if (main === "" && stated(get(name))) { main = get(name); } });
    return main;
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

  BrowserFrame.prototype.cardNode = function (row) {
    var self = this, id = this.spec.id, key = this.table.key(row), get = this.get(row);
    var browser = this.browser, card = browser.card, styles = this.form.styles, labels = this.labels;
    var included = selection.has(id, key), excluded = selection.isExcluded(id, key);
    var box = el("input", { type: "checkbox", class: "rt-box", "aria-label": "Include this row in the final report",
      onchange: function () { self.include(row, key, box.checked); } });
    box.checked = included;
    var state = el("td", { class: "rt-include" }, [el("div", { class: "vb-cell" }, [
      el("label", { class: "vb-include" }, [box, "Include"]),
      el("button", { type: "button", class: "btn btn-sm py-0 vb-exclude " + (excluded ? "btn-secondary" : "btn-outline-secondary"),
        "data-act": "exclude", "aria-pressed": excluded ? "true" : "false", text: labels.exclude,
        onclick: function () { self.exclude(row, key, !selection.isExcluded(id, key)); } })])]);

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
    function ownBox(what, label, length, write) {
      var input = el("input", { type: "text", class: "form-control form-control-sm vb-" + what, "data-act": what,
        "aria-label": label, maxlength: String(length), autocomplete: "off" });
      input.addEventListener("input", function () { write(input.value); remember(); });
      own.appendChild(el("label", { class: "vb-own-label" }, [el("span", { class: "text-muted", text: label }), input]));
      return input;
    }
    if (included) {
      ownBox("tier", labels.tier, 60, function (text) { selection.setTier(id, key, text); }).value = selection.tier(id, key) || "";
    } else if (excluded) {
      ownBox("reason", labels.reason, 200, function (text) { selection.setReason(id, key, text); }).value = selection.reason(id, key);
    }
    lines.push(own);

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
    tr.addEventListener("click", function (ev) {
      var tag = ev.target.tagName;
      if (tag === "INPUT" || tag === "A" || tag === "BUTTON" || tag === "LABEL" || ev.target.parentNode.tagName === "LABEL") { return; }
      self.showDetail(row);
    });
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

  /* Excludes a row, with a reason the reader writes on its card, or ends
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

  /* The row that is opened, beside the cards: the marks that apply, each
   * with what it means; the page of the row, the links out of the report
   * and the buttons that copy a cell; every column of the row; every
   * transcript; what the outside services said. */
  BrowserFrame.prototype.showDetail = function (row) {
    var self = this, browser = this.browser, get = this.get(row);
    if (this.detail === row) { this.hideDetail(); this.draw(); return; }
    this.detail = row;
    clear(this.detailBox);
    this.detailBox.hidden = false;
    this.split.classList.add("vb-opened");
    var title = [el("strong", { text: get(browser.card.title) })], main = this.mainText(get);
    if (main) { title.push(" ", el("span", { class: "vb-change", text: main })); }
    this.detailBox.appendChild(el("div", { class: "rt-panel-head" }, [
      el("span", { class: "vb-detail-title", "data-key": this.table.key(row) }, title),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "detail-close", text: "Close",
        onclick: function () { self.hideDetail(); self.draw(); } })]));
    var said = browser.marks.filter(function (mark) { return meets(mark.test, get); });
    if (said.length) {
      this.detailBox.appendChild(el("div", { class: "vb-detail-marks" }, said.map(function (mark) {
        return el("div", {}, [markNode(mark, get), " ", el("span", { class: "text-muted", text: mark.about })]);
      })));
    }
    var tools = el("div", { class: "vb-tools", "aria-label": this.labels.links });
    this.detailBox.appendChild(tools);
    this.drawTools(tools, row, get);
    var cells = el("div", { class: "vb-detail-cells" }, [el("p", { class: "small text-muted", text: this.labels.loading })]);
    this.detailBox.appendChild(cells);
    this.drawBlocks(row);
    this.draw();
    this.drawCells(cells, row);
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
        box.appendChild(groupedCells(self.form, labels, names, function (name) { return self.label(name); },
          function (name) { return cells[name]; }));
        if (browser.transcripts && browser.transcripts in cells) { box.appendChild(transcriptsNode(cells[browser.transcripts], labels)); }
      });
    });
  };

  /* The section of a table shown as a browser in the final report: the
   * values in force, the included rows in the cells of its form, then the
   * rows that were reviewed and are not reported, each with its reason. */
  function browserSection(box, spec, section) {
    var form = spec.form, labels = labelsOf(spec), at = {};
    section.columns.forEach(function (c, i) { at[c.name] = i; });
    function drawn(part, rows) {
      var cells = form.cells[part];
      return el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": part }, [
        el("thead", {}, [el("tr", {}, cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); }))]),
        el("tbody", {}, rows.map(function (r, n) {
          function get(name) { return r.cells[at[name]]; }
          var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true,
                      index: n + 1, tier: r.tier, reason: r.reason, nothing: labels.not_given };
          var tr = el("tr", { "data-key": r.key }, cells.map(function (c) {
            var td = formCell(c, get, ctx);
            td.setAttribute("data-cell", c.cell);
            form.browser.marks.forEach(function (mark) {
              if (mark.places.indexOf(c.cell) < 0 || !meets(mark.test, get)) { return; }
              td.appendChild(document.createTextNode(" "));
              td.appendChild(markNode(mark, get));
            });
            return td;
          }));
          return part === "row" ? [tr, interpretationRow(spec, r, cells.length)] : [tr];
        }).reduce(joined, []))]);
    }
    if (section.rows.length) { box.appendChild(drawn("row", section.rows)); }
    if ((section.excluded || []).length) {
      box.appendChild(excludedTitle(spec, section));
      box.appendChild(drawn("excluded", section.excluded));
    }
  }

  function joined(a, b) { return a.concat(b); }

  function excludedTitle(spec, section) {
    return el("h4", { class: "final-excluded-title", "data-table": section.table,
      text: labelsOf(spec).excluded + " (" + section.excluded.length + ")" });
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

  /* Under an included finding: the field for what the reader makes of it. */
  function interpretationRow(spec, r, width) {
    if (!spec.form || !spec.form.findings) { return null; }
    var labels = labelsOf(spec), field = noteField(labels.interpretation, r.interpretation || "",
      { "data-interpretation-of": spec.id, "data-row": r.key },
      function (text) { selection.setInterpretation(spec.id, r.key, text); });
    return el("tr", { class: "final-note-row" + (field.classList.contains("is-empty") ? " is-empty" : ""),
      oninput: function () { this.classList.toggle("is-empty", field.classList.contains("is-empty")); } }, [el("td", { colspan: width }, [field])]);
  }

  function finalSpecs() {
    return manifest.tables.filter(function (t) { return t.status === "built"; });
  }

  function openFinal() {
    /* The tables with included rows, and the tables on which a row is
     * chosen: the chosen row is stated in the report whatever is included. */
    var withRows = finalSpecs().filter(function (t) {
      return selection.count(t.id) > 0 || selection.excludedKeys(t.id).length > 0 || t.choice;
    });
    var left = withRows.length, failed = null;
    function show() {
      if (failed) { window.alert("The data file data/" + failed + " could not be loaded; the final report cannot be shown."); return; }
      drawFinal(E.finalReport(tables, finalSpecs(), selection, views(), chosenKeys(), manifest.final));
    }
    if (!left) { show(); return; }
    /* The columns the rows are printed from, and those their order is
     * read from: the sort of the table in the page. */
    var seen = views();
    withRows.forEach(function (t) {
      var sort = (seen[t.id] && seen[t.id].sort) || t.default_sort || [];
      var names = t.key.concat(t.final_columns);
      if (t.form && t.form.follows) { names.push(t.form.follows.column); }
      if (t.choice) { names = names.concat(t.form.choice.cards || [], t.form.choice.lines); }
      if (t.pictures) { names.push(t.pictures.column); }
      sort.forEach(function (s) { if (t.files[s.column] && names.indexOf(s.column) < 0) { names.push(s.column); } });
      ensureColumns(t.id, names, function (problem) {
        failed = failed || problem;
        if (--left === 0) { show(); }
      });
    });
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

  function drawFinal(report) {
    var box = document.getElementById("final-body"), always = manifest.final, general = manifest.labels || {};
    clear(box);
    box.appendChild(el("p", { class: "final-about", text: manifest.final_statement }));
    box.appendChild(el("p", { class: "final-about", text: "Case " + manifest.case + " · panel " + manifest.panel +
      " · report build " + manifest.build + " · " + selection.count() + " rows included" }));
    box.appendChild(noteField(general.case_interpretation, report.case_interpretation || "", { id: "case-interpretation" },
      function (text) { selection.caseInterpretation = text; }));
    if (always && always.sample.length) {
      box.appendChild(el("div", { class: "final-part", "data-part": "sample" }, [
        el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: general.final_sample }), statedList(always.sample, "data-item")]));
    }
    /* The row chosen in a table on which the reader chooses one is a
     * value in force of the report: the included rows of the tables that
     * follow it were read under it. Its own cells are in the report where
     * the reader included the row. */
    report.choices.forEach(function (choice) {
      var labels = labelsOf(specs[choice.table]), same = choice.key === choice.start;
      box.appendChild(el("p", { class: "final-view final-choice", "data-choice": choice.table }, [
        labels.chosen + ": ", el("strong", { text: choice.key }),
        " (" + (same ? labels.chosen_start : filled(labels.chosen_other, { start: choice.start })) + ")" +
        (!same && labels.rerun ? ". " + filled(labels.rerun, { key: choice.key }) : "")]));
      var more = el("div", { class: "final-part final-chosen", "data-choice-of": choice.table }, [
        choice.cards.length ? el("p", { class: "final-cards" }, choice.cards.map(function (c) {
          return el("span", { "data-card": c.name }, [c.label + " ", el("strong", { text: c.text })]); })) : "",
        statedList(choice.lines, "data-line")]);
      if (choice.picture) {
        more.appendChild(el("figure", { class: "final-chosen-picture" }, [
          el("img", { src: choice.picture.split("/").map(encodeURIComponent).join("/"), alt: labels.picture }),
          el("figcaption", { text: labels.picture })]));
      }
      box.appendChild(more);
    });
    if (report.not_chosen.length) {
      var other = el("ul");
      report.not_chosen.forEach(function (n) { other.appendChild(el("li", { text: filled(labelsOf(specs[n.of]).not_chosen, n) })); });
      box.appendChild(el("div", { class: "final-warning", id: "final-not-chosen", role: "alert" }, [other]));
    }
    if (!report.sections.length) {
      box.appendChild(el("p", { class: "final-none", text: "No row is included. Tick Include on the rows that belong in the final report." }));
    }
    if (report.missing.length || report.changed.length) {
      var warn = el("div", { class: "final-warning", role: "alert" }, [el("strong", { text: "The tables have changed since this selection was made." })]);
      var list = el("ul");
      report.missing.forEach(function (m) { list.appendChild(el("li", { text: "Table " + m.table + ": the included row " + m.key + " is no longer in the table. It is not in this report." })); });
      report.changed.forEach(function (c) { list.appendChild(el("li", { text: "Table " + c.table + ", row " + c.key + ", " + c.column + ": was “" + c.was + "”, is now “" + c.is + "”." })); });
      warn.appendChild(list);
      box.appendChild(warn);
    }
    var tab = null, shownChoice = {};
    report.choices.forEach(function (c) { shownChoice[c.table] = c.key; });
    report.sections.forEach(function (section) {
      if (section.tab !== tab) {
        tab = section.tab;
        box.appendChild(el("div", { class: "final-heading final-tab", role: "heading", "aria-level": "3", "data-tab-of": tab,
          text: manifest.tabs.filter(function (t) { return t.id === tab; })[0].label }));
      }
      var spec = specs[section.table], form = spec.form && spec.form.shape === "events" ? spec.form : null;
      var table = el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table });
      box.appendChild(el("h3", { text: section.title + " (" + section.rows.length + ")" }));
      /* The columns that follow the chosen row are said to be of another row
       * only where they are. */
      if (section.columns_of && shownChoice[section.columns_of.table] !== section.columns_of.key) {
        box.appendChild(el("p", { class: "final-view", "data-table": section.table,
          text: filled(labelsOf(specs[section.columns_of.table]).follows_columns, { key: section.columns_of.key }) }));
      }
      if (spec.form && spec.form.shape === "browser") { browserSection(box, spec, section); return; }
      var at = {}, words = labelsOf(spec);
      section.columns.forEach(function (c, i) { at[c.name] = i; });
      if (!form) {
        table.appendChild(el("thead", {}, [el("tr", {}, section.columns.map(function (c) { return el("th", { scope: "col", title: c.name, text: c.label }); }))]));
        table.appendChild(el("tbody", {}, section.rows.map(function (r) {
          return [el("tr", { "data-key": r.key }, r.cells.map(function (c) { return el("td", { text: c }); })), interpretationRow(spec, r, section.columns.length)];
        }).reduce(joined, [])));
        if (section.rows.length) { box.appendChild(table); }
        section.rows.forEach(function (r) {
          /* the picture of the chosen row stands above, with its lines */
          if (!r.picture || shownChoice[section.table] === r.key) { return; }
          var said = labelsOf(spec).picture + " (" + r.key + ")";
          box.appendChild(el("figure", { class: "final-picture", "data-table": section.table, "data-key": r.key }, [
            el("img", { src: r.picture.split("/").map(encodeURIComponent).join("/"), alt: said }),
            el("figcaption", { text: said })]));
        });
        if ((section.excluded || []).length) {
          var names = spec.form.excluded_columns;
          box.appendChild(excludedTitle(spec, section));
          box.appendChild(el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": "excluded" }, [
            el("thead", {}, [el("tr", {}, names.map(function (n) { return el("th", { scope: "col", title: n, text: section.columns[at[n]].label }); })
              .concat([el("th", { scope: "col", text: words.reason })]))]),
            el("tbody", {}, section.excluded.map(function (r) {
              return el("tr", { "data-key": r.key }, names.map(function (n) { return el("td", { text: r.cells[at[n]] }); })
                .concat([el("td", { "data-cell": "reason", text: r.reason || words.not_given })]));
            }))]));
        }
        return;
      }
      /* A table shown as events is printed in its form: the cells of the
       * row, without its controls; then the rows the reader excluded. */
      function drawnEvents(part, rows, into) {
        var cells = form.cells[part].filter(function (c) { return c.kind !== "open" && c.kind !== "include"; });
        into.appendChild(el("thead", {}, [el("tr", {}, cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); }))]));
        into.appendChild(el("tbody", {}, rows.map(function (r) {
          function get(name) { return r.cells[at[name]]; }
          var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true, reason: r.reason, nothing: words.not_given };
          var tr = el("tr", { "data-key": r.key }, cells.map(function (c) {
            var td = formCell(c, get, ctx);
            td.setAttribute("data-cell", c.cell);
            return td;
          }));
          return part === "row" ? [tr, interpretationRow(spec, r, cells.length)] : [tr];
        }).reduce(joined, [])));
        box.appendChild(into);
      }
      if (section.rows.length) { drawnEvents("row", section.rows, table); }
      if ((section.excluded || []).length) {
        box.appendChild(excludedTitle(spec, section));
        drawnEvents("excluded", section.excluded, el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table, "data-part": "excluded" }));
      }
    });
    if (report.filters.length) {
      box.appendChild(el("div", { class: "final-part", "data-part": "filters" }, [
        el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: general.final_filters }),
        el("p", { class: "final-view", text: general.final_filters_about }),
        statedList(report.filters.map(function (f) {
          return { id: f.table, label: f.title, text: f.view.length ? f.view.join(" \u00b7 ") : labelsOf(specs[f.table]).no_filter,
                   under: filled(general.final_counts, f) };
        }), "data-filters-of")]));
    }
    if (always && always.versions.length) {
      box.appendChild(el("div", { class: "final-part", "data-part": "versions" }, [
        el("div", { class: "final-heading", role: "heading", "aria-level": "3", text: general.final_versions }), statedList(always.versions, "data-item")]));
    }
    Array.prototype.forEach.call(box.querySelectorAll(".final-table thead, .final-table tbody tr[data-key], .final-items dd"), breakLong);
    document.body.classList.add("final-open");
    document.getElementById("final-report").hidden = false;
    window.scrollTo(0, 0);
  }

  function closeFinal() {
    document.body.classList.remove("final-open");
    document.getElementById("final-report").hidden = true;
  }

  function saveSelection() {
    var text = JSON.stringify(selection.toJSON(about()), null, 2) + "\n";
    var link = el("a", { href: URL.createObjectURL(new Blob([text], { type: "application/json" })),
      download: manifest.case + ".selection.json" });
    document.body.appendChild(link); link.click(); document.body.removeChild(link);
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
      Object.keys(frames).forEach(function (id) {
        if (saved[id]) { frames[id].take(saved[id]); } else { frames[id].refresh(); }
      });
      remember();
      Object.keys(figures).forEach(function (id) { figures[id].draw(); });
      lostAgain();
    };
    reader.readAsText(file);
  }

  /* ------------------------------------------------------------------ */
  /* the page                                                            */
  /* ------------------------------------------------------------------ */

  function showTab(id) {
    Array.prototype.forEach.call(document.querySelectorAll("[data-tab]"), function (node) {
      var on = node.getAttribute("data-tab") === id;
      if (node.classList.contains("nav-link")) { node.classList.toggle("active", on); node.setAttribute("aria-current", on ? "page" : "false"); }
      else { node.hidden = !on; }
    });
    Object.keys(frames).forEach(function (t) { if (specs[t].tab === id) { frames[t].draw(); } });
    Object.keys(figures).forEach(function (f) { if (figures[f].fig.tab === id) { figures[f].draw(); } });
    Object.keys(drawnCharts).forEach(function (c) { if (drawnCharts[c].chart.tab === id) { drawnCharts[c].draw(); } });
    /* A view of pages is given its page when its tab is first opened. */
    Array.prototype.forEach.call(document.querySelectorAll('.cr-tab[data-tab="' + id + '"] .pv[data-view]'), function (view) {
      var frame = view.querySelector("iframe.pv-frame");
      if (frame && !frame.getAttribute("src")) { showPage(view, frame.getAttribute("data-src")); }
    });
    try { window.history.replaceState(null, "", "#tab=" + id); } catch (e) { /* a page that cannot keep its place */ }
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
    /* The values of the tracks of the figures are held like tables. */
    (manifest.figures || []).forEach(function (fig) {
      fig.tracks.forEach(function (track) {
        if (track.status !== "built") { return; }
        specs[track.data.id] = { id: track.data.id, files: track.data.files };
        tables[track.data.id] = new E.Table({ id: track.data.id, rows: track.data.rows, columns: track.data.columns, key: [] });
      });
    });
    recall();
    Array.prototype.forEach.call(document.querySelectorAll(".nav-link[data-tab]"), function (link) {
      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-tab")); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("a[data-goto]"), function (link) {
      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-goto")); window.scrollTo(0, 0); });
    });
    var wanted = (window.location.hash.match(/tab=([a-z_]+)/) || [])[1];
    var first = manifest.tabs.filter(function (t) { return t.id === wanted; })[0] || manifest.tabs.filter(function (t) { return t.first; })[0] || manifest.tabs[0];
    showTab(first.id);
    Array.prototype.forEach.call(document.querySelectorAll(".rt[data-table]"), function (root) {
      var spec = specs[root.getAttribute("data-table")];
      if (!spec || spec.status !== "built") { return; }
      var shape = spec.form ? spec.form.shape : "";
      frames[spec.id] = shape === "events" ? new EventFrame(root, spec)
        : shape === "browser" ? new BrowserFrame(root, spec) : new Frame(root, spec);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".fig[data-figure]"), function (root) {
      var fig = (manifest.figures || []).filter(function (f) { return f.id === root.getAttribute("data-figure"); })[0];
      if (fig && fig.status === "built") { figures[fig.id] = new FigureFrame(root, fig); }
    });
    Array.prototype.forEach.call(document.querySelectorAll(".ch[data-chart]"), function (root) {
      var chart = (manifest.charts || []).filter(function (c) { return c.id === root.getAttribute("data-chart"); })[0];
      if (chart && chart.status === "built") { drawnCharts[chart.id] = new ChartFrame(root, chart); }
    });
    Array.prototype.forEach.call(document.querySelectorAll(".pv[data-view]"), function (view) {
      Array.prototype.forEach.call(view.querySelectorAll("button.pv-pick"), function (button) {
        button.addEventListener("click", function () { showPage(view, button.getAttribute("data-page")); });
      });
    });
    /* A table that starts folded away is drawn again when it is unfolded:
     * what is in view can only be worked out once it has a height. */
    Array.prototype.forEach.call(document.querySelectorAll("details[data-folded]"), function (fold) {
      fold.addEventListener("toggle", function () {
        var frame = frames[fold.getAttribute("data-folded")];
        if (fold.open && frame) { frame.draw(); }
      });
    });
    document.getElementById("final-open").addEventListener("click", openFinal);
    document.getElementById("final-close").addEventListener("click", closeFinal);
    document.getElementById("final-print").addEventListener("click", function () { window.print(); });
    document.getElementById("selection-save").addEventListener("click", saveSelection);
    document.getElementById("selection-load").addEventListener("change", function (ev) {
      if (ev.target.files.length) { loadSelection(ev.target.files[0]); }
      ev.target.value = "";
    });
    remember();
    window.REPORT_PAGE = { frames: frames, tables: tables, figures: figures, charts: drawnCharts, selection: function () { return selection; },
                           showTab: showTab, chosen: chosenKeys, choose: setChoice };
  }

  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); }
  else { start(); }
})();
