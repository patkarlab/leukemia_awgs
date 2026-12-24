/* report_page.js
 *
 * The page of a case report: the tab bar, one frame per table, and the
 * selection. Everything a frame works out (which rows show, in which order,
 * what is included) is asked of report_engine.js; this file draws it and
 * listens to the reader.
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

  function about() {
    return { case: manifest.case, build: manifest.build, saved: new Date().toISOString(), choices: {} };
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
    var f = this.state.filters[name];
    if (f.kind === "in") { return this.label(name) + " is " + f.values.map(function (v) { return v === "" ? "(empty)" : v; }).join(" or "); }
    if (f.kind === "not_in") { return this.label(name) + " is not " + f.values.map(function (v) { return v === "" ? "(empty)" : v; }).join(" or "); }
    if (f.kind === "contains") { return this.label(name) + " contains “" + f.text + "”"; }
    var parts = [];
    if (f.min !== null && f.min !== undefined && f.min !== "") { parts.push("≥ " + f.min); }
    if (f.max !== null && f.max !== undefined && f.max !== "") { parts.push("≤ " + f.max); }
    return this.label(name) + " " + parts.join(" and ") + (f.words === "drop" ? "" : " (rows without a number kept)");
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
  /* the final report                                                    */
  /* ------------------------------------------------------------------ */

  function finalSpecs() {
    return manifest.tables.filter(function (t) { return t.status === "built"; });
  }

  function openFinal() {
    var withRows = finalSpecs().filter(function (t) { return selection.count(t.id) > 0; });
    var left = withRows.length, failed = null;
    function show() {
      if (failed) { window.alert("The data file data/" + failed + " could not be loaded; the final report cannot be shown."); return; }
      drawFinal(E.finalReport(tables, finalSpecs(), selection));
    }
    if (!left) { show(); return; }
    withRows.forEach(function (t) {
      ensureColumns(t.id, t.key.concat(t.final_columns), function (problem) {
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
      var table = el("table", { class: "table table-sm table-bordered final-table", "data-table": section.table });
      table.appendChild(el("thead", {}, [el("tr", {}, section.columns.map(function (c) { return el("th", { scope: "col", title: c.name, text: c.label }); }))]));
      table.appendChild(el("tbody", {}, section.rows.map(function (r) {
        return el("tr", { "data-key": r.key }, r.cells.map(function (c) { return el("td", { text: c }); }));
      })));
      box.appendChild(el("h3", { text: section.title + " (" + section.rows.length + ")" }));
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
      if (spec && spec.status === "built") { frames[spec.id] = new Frame(root, spec); }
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
