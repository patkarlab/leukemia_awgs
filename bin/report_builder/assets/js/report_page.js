/* report_page.js
 *
 * The page of a case report: the tab bar, one frame per table, and the
 * selection. Everything a frame works out (which rows show, in which order,
 * what is included) is asked of report_engine.js; this file draws it and
 * listens to the reader.
 *
 * A table has one of two frames. The grid (Frame) shows any table: every
 * column can be sorted, filtered and chosen. The form of events
 * (EventFrame) shows a table the manifest gives a form of that shape: one
 * row per event with its two sides, a row of filter controls, group
 * headings, and the records of a row under it when it is opened. Which
 * cells the form has, which controls, their values and every word of it
 * are in the manifest, from the asset tables; nothing here names a gene, a
 * caller or a column.
 *
 * The data of a table sit beside the page as script files (data/). A page
 * opened from a disk may load scripts but may not read files, so each file
 * is one call of REPORT_DATA and is loaded when its columns are first
 * needed. Nothing is fetched from the internet.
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
  var selection = new E.Selection();
  var files = {};        // file -> "loading" | "loaded" | "failed"
  var waiting = {};      // file -> [callbacks]

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") { node.textContent = attrs[k]; }
      else if (k === "class") { node.className = attrs[k]; }
      else if (k.slice(0, 2) === "on") { node.addEventListener(k.slice(2), attrs[k]); }
      else if (attrs[k] !== null && attrs[k] !== undefined && attrs[k] !== false) { node.setAttribute(k, attrs[k]); }
    });
    (children || []).forEach(function (c) {
      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return node;
  }

  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }

  /* ------------------------------------------------------------------ */
  /* the data files                                                      */
  /* ------------------------------------------------------------------ */

  window.REPORT_DATA = {
    manifest: function (m) { manifest = m; },
    columns: function (tableId, columns) {
      var table = tables[tableId], spec = specs[tableId];
      Object.keys(columns).forEach(function (name) {
        if (table.has(name)) { return; }
        table.add(E.Column.fromPayload(name, columns[name], table.rows, {
          type: (spec.types || {})[name] || "",
          words: manifest.words
        }));
      });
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

  /* Calls done(null) once the named columns of a table are loaded, or
   * done(file) with the first file that could not be loaded. */
  function ensureColumns(tableId, names, done) {
    var table = tables[tableId], spec = specs[tableId], need = [];
    names.forEach(function (name) {
      var file = spec.files[name];
      if (!table.has(name) && file && need.indexOf(file) < 0) { need.push(file); }
    });
    if (!need.length) { done(null); return; }
    var left = need.length, failed = null;
    need.forEach(function (file) {
      loadFile(file, function (problem) {
        failed = failed || problem;
        if (--left === 0) { done(failed); }
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* the selection                                                       */
  /* ------------------------------------------------------------------ */

  function storageKey() { return "case-report-selection:" + manifest.case; }

  /* The state of every table shown as events: the values of its row of
   * controls are filters of this state, so a saved selection carries the
   * values in force and the final report can print them. */
  function views() {
    var out = {};
    Object.keys(frames).forEach(function (id) {
      if (frames[id].isEvents) { out[id] = { filters: frames[id].state.filters, sort: frames[id].state.sort }; }
    });
    return out;
  }

  function about() {
    return { case: manifest.case, build: manifest.build, saved: new Date().toISOString(), choices: { views: views() } };
  }

  function remember() {
    try { window.localStorage.setItem(storageKey(), JSON.stringify(selection.toJSON(about()))); }
    catch (e) { /* a browser that keeps nothing: the selection lives until the page is closed */ }
    var button = document.getElementById("final-open");
    if (button) { button.textContent = "Final report (" + selection.count() + " included)"; }
    Object.keys(frames).forEach(function (id) { frames[id].drawCounter(); });
  }

  function recall() {
    try {
      var text = window.localStorage.getItem(storageKey());
      if (text) { selection = E.Selection.fromJSON(JSON.parse(text), { case: manifest.case }); }
    } catch (e) { selection = new E.Selection(); }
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
    this.state = E.startingState(spec);
    this.rows = new Uint32Array(0);
    this.open = null;       // the panel that is open: "columns", or a column's filter
    this.detail = -1;
    this.build();
    this.refresh();
  }

  Frame.prototype.label = function (name) { return (this.spec.labels || {})[name] || name; };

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
        text: "Include the rows shown", onclick: function () { self.includeRows(self.rows); } }),
      el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",
        text: "Clear included", onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } })
    ]);
    clear(this.root);
    [bar, this.message, this.chips, this.panel, this.scroll, this.detailBox].forEach(function (n) { self.root.appendChild(n); });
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
    var names = E.columnsNeeded(state).concat(state.shown, this.spec.key, this.spec.final_columns);
    state.shown.forEach(function (name) {
      var link = (self.spec.links || {})[name];
      if (link) { names = names.concat([link.chromosome], link.positions); }
    });
    ensureColumns(this.spec.id, names, function (problem) {
      if (problem) { self.fail(problem); return; }
      self.rows = E.evaluate(self.table, state);
      self.drawHead();
      self.drawChips();
      self.drawCounter();
      self.scroll.scrollTop = 0;
      self.draw();
    });
  };

  Frame.prototype.drawCounter = function () {
    this.counter.textContent = E.counterText(this.rows.length, this.table.rows, selection.count(this.spec.id));
    this.columnsButton.textContent = "Columns (" + this.state.shown.length + " of " + this.spec.columns.length + ")";
    var reset = this.root.querySelector('[data-act="reset"]');
    reset.disabled = E.sameState(this.state, E.startingState(this.spec));
  };

  Frame.prototype.width = function (name) { return (this.spec.widths || {})[name] || 140; };

  Frame.prototype.drawHead = function () {
    var self = this, sort = {};
    this.state.sort.forEach(function (s, i) { sort[s.column] = (s.dir === "desc" ? "▼" : "▲") + (self.state.sort.length > 1 ? String(i + 1) : ""); });
    clear(this.colgroup); clear(this.headRow);
    this.colgroup.appendChild(el("col", { style: "width:74px" }));
    this.headRow.appendChild(el("th", { class: "rt-include", scope: "col", text: "Include" }));
    var total = 74;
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

  Frame.prototype.drawChips = function () {
    var self = this, names = Object.keys(this.state.filters);
    clear(this.chips);
    if (!names.length) {
      this.chips.appendChild(el("span", { class: "rt-nofilter", text: "No filter: every row of the table is shown." }));
      return;
    }
    this.chips.appendChild(el("span", { class: "rt-chips-label", text: "Rows shown where: " }));
    names.forEach(function (name) {
      self.chips.appendChild(el("span", { class: "rt-chip", "data-column": name }, [
        self.filterText(name),
        el("button", { type: "button", title: "Remove this filter", "aria-label": "Remove the filter on " + self.label(name), text: "×",
          onclick: function () { delete self.state.filters[name]; self.refresh(); } })
      ]));
    });
  };

  Frame.prototype.cellNode = function (name, row) {
    var text = this.table.column(name).cell(row), link = (this.spec.links || {})[name];
    if (!link) { return el("td", { title: text, text: text }); }
    /* The locus of the row: the chromosome and the first of the position
     * columns that holds a number in this row. */
    var table = this.table, position = "";
    link.positions.forEach(function (c) {
      var cell = table.column(c).cell(row);
      if (position === "" && !isNaN(E.toNumber(cell))) { position = cell; }
    });
    var chromosome = table.column(link.chromosome).cell(row);
    if (text && text !== link.none) {
      /* The page opens at the row: it reads the place after # in its address. */
      var at = position === "" ? "" : "#at=" + encodeURIComponent(chromosome) + ":" + encodeURIComponent(position);
      return el("td", {}, [el("a", { href: link.folder + "/" + encodeURIComponent(text) + at, target: "_blank", rel: "noopener",
        title: text + (position === "" ? "" : " at " + chromosome + ":" + position), text: link.text || "open" })]);
    }
    /* No page: the locus as text. */
    var locus = chromosome + (position === "" ? "" : ":" + position);
    return el("td", { class: "rt-nopage", title: (link.none || "no page built") + "; " + locus,
      text: (link.none || "no page built") + " · " + locus });
  };

  /* Draws the rows that are in view, and no others. */
  Frame.prototype.draw = function () {
    var self = this, total = this.rows.length, shown = this.state.shown;
    var view = this.scroll.clientHeight || 600;
    var first = Math.max(0, Math.floor(this.scroll.scrollTop / ROW) - SPARE);
    var last = Math.min(total, first + Math.ceil(view / ROW) + 2 * SPARE);
    clear(this.body);
    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + first * ROW + "px" }, [el("td", { colspan: shown.length + 1 })]));
    for (var i = first; i < last; i++) {
      (function (row) {
        var key = self.table.key(row);
        var box = el("input", { type: "checkbox", class: "rt-box", "aria-label": "Include this row in the final report",
          onchange: function () { selection.set(self.spec.id, key, box.checked, box.checked ? finalCells(self.spec.id, row) : null); remember(); tr.classList.toggle("rt-in", box.checked); } });
        box.checked = selection.has(self.spec.id, key);
        var tr = el("tr", { "data-key": key, class: (box.checked ? "rt-in" : "") + (row === self.detail ? " rt-open" : "") },
          [el("td", { class: "rt-include" }, [box])]);
        shown.forEach(function (name) { tr.appendChild(self.cellNode(name, row)); });
        tr.addEventListener("click", function (ev) {
          if (ev.target.tagName === "INPUT" || ev.target.tagName === "A") { return; }
          self.showDetail(row);
        });
        self.body.appendChild(tr);
      })(this.rows[i]);
    }
    this.body.appendChild(el("tr", { class: "rt-pad", style: "height:" + (total - last) * ROW + "px" }, [el("td", { colspan: shown.length + 1 })]));
    if (!total) {
      this.body.appendChild(el("tr", { class: "rt-none" }, [el("td", { colspan: shown.length + 1,
        text: "No row of this table passes the filters above. The table has " + this.table.rows + " rows." })]));
    }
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
    this.draw();
  };

  Frame.prototype.includeDefault = function () {
    var self = this, start = E.startingState(this.spec);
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
    var list = el("dl", { class: "rt-cells" });
    loaded.forEach(function (name) {
      list.appendChild(el("dt", { title: name, text: self.label(name) }));
      list.appendChild(el("dd", { text: self.table.column(name).cell(row) }));
    });
    this.detailBox.appendChild(head);
    this.detailBox.appendChild(list);
    this.draw();
  };

  /* ------------------------------------------------------------------ */
  /* a table shown as events                                             */
  /* ------------------------------------------------------------------ */

  var LOOK = { strong: "badge bg-danger", warm: "badge bg-warning text-dark", good: "badge bg-success",
               plain: "badge bg-secondary", text: "" };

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
    var self = this, form = this.form, row = el("div", { class: "ev-filters" });
    this.controls = {};
    form.controls.forEach(function (c) {
      if (c.kind === "show") {
        var group = el("div", { class: "btn-group btn-group-sm", role: "group", "data-control": c.name });
        c.buttons.forEach(function (b, i) {
          group.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-show": String(i), title: b.about,
            text: b.label, onclick: function () { self.setControl(c.name, i); } }));
        });
        row.appendChild(el("span", { class: "ev-control" }, [
          el("span", { class: "text-muted", text: form.labels.show + ":" }), group]));
        self.controls[c.name] = { control: c, group: group };
        return;
      }
      var held = el("span", { class: "ev-control ev-gap" }, [el("span", { class: "text-muted", text: c.label, title: c.about })]);
      row.appendChild(held);
      if (c.kind === "steps") {
        var steps = el("div", { class: "btn-group btn-group-sm", role: "group", "data-control": c.name });
        c.values.forEach(function (v) {
          steps.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-value": String(v), text: String(v),
            onclick: function () { self.setControl(c.name, v); } }));
        });
        held.appendChild(steps);
        self.controls[c.name] = { control: c, group: steps };
        return;
      }
      /* A box: the reader types any whole number; the buttons beside it
       * only fill the box. An empty box is "any". */
      var box = el("input", { type: "text", inputmode: "numeric", autocomplete: "off", size: "5", class: "form-control form-control-sm ev-box",
        "data-control": c.name, "aria-label": c.label, placeholder: form.labels.any, title: form.labels.whole_number });
      box.addEventListener("input", function () { self.typed(c.name, box); });
      var quick = el("div", { class: "btn-group btn-group-sm", role: "group", "data-fill": c.name });
      c.values.forEach(function (v) {
        quick.appendChild(el("button", { type: "button", class: "btn btn-outline-secondary", "data-value": String(v),
          text: v === "any" ? form.labels.any : String(v),
          onclick: function () { box.value = v === "any" ? "" : String(v); self.typed(c.name, box); } }));
      });
      held.appendChild(box);
      held.appendChild(quick);
      self.controls[c.name] = { control: c, box: box };
    });
    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-primary ev-gap", "data-act": "include-shown",
      text: form.labels.include_shown, onclick: function () { self.includeRows(self.rows); } }));
    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", "data-act": "include-none",
      text: form.labels.clear, onclick: function () { selection.clear(self.spec.id); remember(); self.draw(); } }));
    row.appendChild(el("button", { type: "button", class: "btn btn-sm btn-outline-primary", "data-act": "reset",
      text: form.labels.reset, title: "Back to the starting view: its rows and its order", onclick: function () { self.reset(); } }));
    this.counter = el("span", { class: "text-muted ev-count", role: "status" });
    row.appendChild(this.counter);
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

  /* What a reader typed into a box: empty is any, a whole number is the
   * lowest value; anything else is marked and changes nothing. */
  EventFrame.prototype.typed = function (name, box) {
    var text = box.value.trim();
    if (text !== "" && !/^\d+$/.test(text)) { box.classList.add("is-invalid"); return; }
    box.classList.remove("is-invalid");
    this.setControl(name, text === "" ? null : Number(text));
  };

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
    var self = this, read = E.readControls(this.form.controls, this.state.filters);
    Object.keys(this.controls).forEach(function (name) {
      var held = self.controls[name], c = held.control;
      if (c.kind === "show") {
        Array.prototype.forEach.call(held.group.children, function (b, i) { b.classList.toggle("active", i === read.show); });
      } else if (c.kind === "steps") {
        Array.prototype.forEach.call(held.group.children, function (b) {
          b.classList.toggle("active", Number(b.getAttribute("data-value")) === read.values[name]);
        });
      } else {
        /* A box whose text is not a whole number keeps what was typed,
         * marked; the line of the values in force says what holds. */
        var value = read.values[name] === null ? "" : String(read.values[name]);
        if (!held.box.classList.contains("is-invalid") && held.box.value.trim() !== value) { held.box.value = value; }
      }
    });
    var parts = E.describeView(this.form, this.state.filters, this.spec.labels)
      .concat(E.describeSort(this.form, this.state.sort, this.spec.labels));
    this.inForce.textContent = this.form.labels.in_force + ": " + parts.join(" · ");
    this.root.querySelector('[data-act="reset"]').disabled = E.sameState(this.state, E.startingState(this.spec));
  };

  EventFrame.prototype.drawCounter = function () {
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

  EventFrame.prototype.clearBoxes = function () {
    Object.keys(this.controls).forEach(function (name) {
      if (this.controls[name].box) { this.controls[name].box.classList.remove("is-invalid"); this.controls[name].box.value = ""; }
    }, this);
  };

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
    var tr = el("tr", { class: "ev-row" + (selection.has(this.spec.id, key) ? " rt-in" : "") + (this.opened[key] ? " ev-open" : ""),
      "data-key": key });
    var ctx = this.context(row);
    this.cells.forEach(function (cell) {
      if (cell.kind === "open") {
        var n = cell.columns.length ? get(cell.columns[0]) : "";
        tr.appendChild(el("td", { class: "text-nowrap ev-toggle" }, [el("button", { type: "button", class: "btn btn-sm btn-link p-0",
          "data-act": "open", "aria-expanded": self.opened[key] ? "true" : "false",
          text: (self.opened[key] ? "▼" : "▶") + (n === "" ? "" : " " + n) })]));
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

  function finalSpecs() {
    return manifest.tables.filter(function (t) { return t.status === "built"; });
  }

  function openFinal() {
    var withRows = finalSpecs().filter(function (t) { return selection.count(t.id) > 0; });
    var left = withRows.length, failed = null;
    function show() {
      if (failed) { window.alert("The data file data/" + failed + " could not be loaded; the final report cannot be shown."); return; }
      drawFinal(E.finalReport(tables, finalSpecs(), selection, views()));
    }
    if (!left) { show(); return; }
    /* The columns the rows are printed from, and those their order is
     * read from: the sort of the table in the page. */
    var seen = views();
    withRows.forEach(function (t) {
      var sort = (seen[t.id] && seen[t.id].sort) || t.default_sort || [];
      var names = t.key.concat(t.final_columns);
      sort.forEach(function (s) { if (t.files[s.column] && names.indexOf(s.column) < 0) { names.push(s.column); } });
      ensureColumns(t.id, names, function (problem) {
        failed = failed || problem;
        if (--left === 0) { show(); }
      });
    });
  }

  function drawFinal(report) {
    var box = document.getElementById("final-body");
    clear(box);
    box.appendChild(el("p", { class: "final-about", text: manifest.final_statement }));
    box.appendChild(el("p", { class: "final-about", text: "Case " + manifest.case + " · panel " + manifest.panel +
      " · report build " + manifest.build + " · " + selection.count() + " rows included" }));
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
    report.sections.forEach(function (section) {
      var spec = specs[section.table], form = spec.form && spec.form.shape === "events" ? spec.form : null;
      var table = el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table });
      box.appendChild(el("h3", { text: section.title + " (" + section.rows.length + ")" }));
      if (!form) {
        table.appendChild(el("thead", {}, [el("tr", {}, section.columns.map(function (c) { return el("th", { scope: "col", title: c.name, text: c.label }); }))]));
        table.appendChild(el("tbody", {}, section.rows.map(function (r) {
          return el("tr", { "data-key": r.key }, r.cells.map(function (c) { return el("td", { text: c }); }));
        })));
        box.appendChild(table);
        return;
      }
      /* A table shown as events is printed in its form: the cells of the
       * row, without its controls, and the values that were in force. */
      box.appendChild(el("p", { class: "final-view", "data-table": section.table,
        text: form.labels.in_force + ": " + (section.view ? section.view.join(" · ") : form.nothing) }));
      var cells = form.cells.row.filter(function (c) { return c.kind !== "open" && c.kind !== "include"; });
      var at = {};
      section.columns.forEach(function (c, i) { at[c.name] = i; });
      var ctx = { form: form, styles: form.styles, links: spec.links || {}, print: true };
      table.appendChild(el("thead", {}, [el("tr", {}, cells.map(function (c) { return el("th", { scope: "col", title: c.about, text: c.heading }); }))]));
      table.appendChild(el("tbody", {}, section.rows.map(function (r) {
        function get(name) { return r.cells[at[name]]; }
        return el("tr", { "data-key": r.key }, cells.map(function (c) {
          var td = formCell(c, get, ctx);
          td.setAttribute("data-cell", c.cell);
          return td;
        }));
      })));
      box.appendChild(table);
    });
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
      /* The views saved with the selection: a table shown as events takes
       * the values that were in force when the selection was saved. */
      var saved = (selection.choices || {}).views || {};
      Object.keys(frames).forEach(function (id) {
        if (frames[id].isEvents && saved[id]) { frames[id].take(saved[id]); }
      });
      remember();
      Object.keys(frames).forEach(function (id) { frames[id].draw(); });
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
    try { window.history.replaceState(null, "", "#tab=" + id); } catch (e) { /* a page that cannot keep its place */ }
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
      }
    });
    recall();
    Array.prototype.forEach.call(document.querySelectorAll(".nav-link[data-tab]"), function (link) {
      link.addEventListener("click", function (ev) { ev.preventDefault(); showTab(link.getAttribute("data-tab")); });
    });
    var wanted = (window.location.hash.match(/tab=([a-z_]+)/) || [])[1];
    var first = manifest.tabs.filter(function (t) { return t.id === wanted; })[0] || manifest.tabs.filter(function (t) { return t.first; })[0] || manifest.tabs[0];
    showTab(first.id);
    Array.prototype.forEach.call(document.querySelectorAll(".rt[data-table]"), function (root) {
      var spec = specs[root.getAttribute("data-table")];
      if (!spec || spec.status !== "built") { return; }
      frames[spec.id] = spec.form && spec.form.shape === "events" ? new EventFrame(root, spec) : new Frame(root, spec);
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
    window.REPORT_PAGE = { frames: frames, tables: tables, selection: function () { return selection; }, showTab: showTab };
  }

  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); }
  else { start(); }
})();
