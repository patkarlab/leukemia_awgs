/* report_engine.js
 *
 * The logic of every table of the case report: columns, filters, sorting,
 * row keys, the selection and the final report. No page, no network and no
 * library: the same file runs in the browser and under node, where the tests
 * run it (tests/test_report_engine.py).
 *
 * A table is held by column. A column is the list of its distinct values, in
 * the order they first occur, and one number per row that says which value
 * the row holds. A filter is decided once per distinct value and a sort ranks
 * the distinct values, so a table of some hundred thousand rows is filtered
 * and sorted by going over small numbers only.
 *
 * Rules that hold for every table:
 *   - a sort puts the cells that are not a value (the words of the report,
 *     such as "not assessed") last, whichever way the column is sorted, and
 *     never drops them;
 *   - in a column of numbers every cell that is not a number sorts last in
 *     the same way;
 *   - a filter on a number keeps the rows whose cell is not a number, unless
 *     the reader asks to drop them: a row is not hidden because it could not
 *     be measured;
 *   - rows that are equal in the sort keep the order of the source file.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ReportEngine = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var NUMBER = /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i;

  function toNumber(text) {
    var t = String(text).trim();
    return NUMBER.test(t) ? Number(t) : NaN;
  }

  /* Text in the order a reader expects: runs of digits by their value, so
   * that chr2 comes before chr10; capital and small letters together. */
  function naturalCompare(a, b) {
    var x = String(a).toLowerCase(), y = String(b).toLowerCase();
    var i = 0, j = 0;
    while (i < x.length && j < y.length) {
      var cx = x.charCodeAt(i), cy = y.charCodeAt(j);
      var dx = cx >= 48 && cx <= 57, dy = cy >= 48 && cy <= 57;
      if (dx && dy) {
        var si = i, sj = j;
        while (i < x.length && x.charCodeAt(i) >= 48 && x.charCodeAt(i) <= 57) { i++; }
        while (j < y.length && y.charCodeAt(j) >= 48 && y.charCodeAt(j) <= 57) { j++; }
        var nx = x.slice(si, i).replace(/^0+(?=\d)/, "");
        var ny = y.slice(sj, j).replace(/^0+(?=\d)/, "");
        if (nx.length !== ny.length) { return nx.length - ny.length; }
        if (nx !== ny) { return nx < ny ? -1 : 1; }
      } else {
        if (cx !== cy) { return cx - cy; }
        i++; j++;
      }
    }
    if (x.length - i !== y.length - j) { return (x.length - i) - (y.length - j); }
    return a < b ? -1 : a > b ? 1 : 0;
  }

  /* The numbers of a column from the text of a data file: width 0 is a
   * column with one value in every row. */
  function decodeCodes(payload, rows) {
    if (!payload.w) { return null; }
    var raw = atob(payload.b);
    var bytes = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i++) { bytes[i] = raw.charCodeAt(i); }
    if (bytes.length !== rows * payload.w) {
      throw new Error("a column of " + rows + " rows holds " + bytes.length / payload.w + " cells");
    }
    if (payload.w === 1) { return bytes; }
    var view = new DataView(bytes.buffer);
    var out = payload.w === 2 ? new Uint16Array(rows) : new Uint32Array(rows);
    for (var r = 0; r < rows; r++) {
      out[r] = payload.w === 2 ? view.getUint16(2 * r, true) : view.getUint32(4 * r, true);
    }
    return out;
  }

  function Column(name, values, codes, rows, options) {
    options = options || {};
    this.name = name;
    this.values = values;
    this.codes = codes;            // null: values[0] in every row
    this.rows = rows;
    this.declared = options.type || "";
    this.words = options.words || {};
    this._numbers = null;
    this._numeric = null;
  }

  Column.fromPayload = function (name, payload, rows, options) {
    return new Column(name, payload.v, decodeCodes(payload, rows), rows, options);
  };

  Column.fromCells = function (name, cells, options) {
    var index = Object.create(null), values = [], codes = new Uint32Array(cells.length);
    for (var i = 0; i < cells.length; i++) {
      var cell = String(cells[i]);
      if (!(cell in index)) { index[cell] = values.length; values.push(cell); }
      codes[i] = index[cell];
    }
    return new Column(name, values, codes, cells.length, options);
  };

  Column.prototype.cell = function (row) {
    return this.values[this.codes ? this.codes[row] : 0];
  };

  Column.prototype.numbers = function () {
    if (!this._numbers) {
      this._numbers = new Float64Array(this.values.length);
      for (var i = 0; i < this.values.length; i++) { this._numbers[i] = toNumber(this.values[i]); }
    }
    return this._numbers;
  };

  /* A column of numbers: declared so, or every cell that is not a word of
   * the report is a number and there is at least one. */
  Column.prototype.isNumeric = function () {
    if (this._numeric === null) {
      if (this.declared === "number") { this._numeric = true; }
      else if (this.declared === "text") { this._numeric = false; }
      else {
        var numbers = this.numbers(), some = false, all = true;
        for (var i = 0; i < this.values.length; i++) {
          if (!isNaN(numbers[i])) { some = true; }
          else if (!this.words[this.values[i]]) { all = false; break; }
        }
        this._numeric = some && all;
      }
    }
    return this._numeric;
  };

  /* How many rows hold each distinct value: {value, count}, in the order
   * the column sorts them. */
  Column.prototype.counts = function (rows) {
    var n = new Uint32Array(this.values.length), i;
    if (!this.codes) { n[0] = rows ? rows.length : this.rows; }
    else if (rows) { for (i = 0; i < rows.length; i++) { n[this.codes[rows[i]]]++; } }
    else { for (i = 0; i < this.rows; i++) { n[this.codes[i]]++; } }
    var order = this.order(), out = [];
    for (i = 0; i < order.length; i++) {
      out.push({ value: this.values[order[i]], count: n[order[i]] });
    }
    return out;
  };

  /* The distinct values in ascending order, the cells that are not a value
   * last. */
  Column.prototype.order = function () {
    var self = this, numeric = this.isNumeric(), numbers = this.numbers();
    var index = [];
    for (var i = 0; i < this.values.length; i++) { index.push(i); }
    function last(i) { return numeric ? isNaN(numbers[i]) : !!self.words[self.values[i]]; }
    index.sort(function (a, b) {
      var la = last(a), lb = last(b);
      if (la !== lb) { return la ? 1 : -1; }
      if (!la && numeric && numbers[a] !== numbers[b]) { return numbers[a] - numbers[b]; }
      return naturalCompare(self.values[a], self.values[b]);
    });
    index.firstLast = index.length;
    for (var k = 0; k < index.length; k++) {
      if (last(index[k])) { index.firstLast = k; break; }
    }
    return index;
  };

  /* The rank of each distinct value for a sort: the values in the asked
   * direction, then the cells that are not a value, in one order whichever
   * the direction. */
  Column.prototype.ranks = function (descending) {
    var order = this.order(), ranks = new Uint32Array(this.values.length);
    var values = order.firstLast;
    for (var k = 0; k < order.length; k++) {
      ranks[order[k]] = k < values ? (descending ? values - 1 - k : k) : k;
    }
    return ranks;
  };

  /* One filter decided for every distinct value: 1 keeps the rows that hold
   * it. */
  Column.prototype.passes = function (filter) {
    var pass = new Uint8Array(this.values.length), i, wanted, numbers;
    if (filter.kind === "in" || filter.kind === "not_in") {
      wanted = Object.create(null);
      for (i = 0; i < filter.values.length; i++) { wanted[String(filter.values[i])] = true; }
      for (i = 0; i < this.values.length; i++) {
        pass[i] = (this.values[i] in wanted) === (filter.kind === "in") ? 1 : 0;
      }
    } else if (filter.kind === "contains") {
      var text = String(filter.text).toLowerCase();
      for (i = 0; i < this.values.length; i++) {
        pass[i] = this.values[i].toLowerCase().indexOf(text) >= 0 ? 1 : 0;
      }
    } else if (filter.kind === "range") {
      numbers = this.numbers();
      var min = filter.min === null || filter.min === undefined || filter.min === "" ? -Infinity : Number(filter.min);
      var max = filter.max === null || filter.max === undefined || filter.max === "" ? Infinity : Number(filter.max);
      if (isNaN(min) || isNaN(max)) { throw new Error("a range of column " + this.name + " that is not a number"); }
      for (i = 0; i < this.values.length; i++) {
        pass[i] = isNaN(numbers[i]) ? (filter.words === "drop" ? 0 : 1)
                                    : (numbers[i] >= min && numbers[i] <= max ? 1 : 0);
      }
    } else {
      throw new Error("a filter of a kind that is not known: " + filter.kind);
    }
    return pass;
  };

  function Table(spec) {
    this.id = spec.id;
    this.rows = spec.rows;
    this.names = spec.columns.slice();
    this.keyColumns = spec.key || [];
    this.columns = Object.create(null);
    this._keys = null;
  }

  Table.prototype.add = function (column) {
    if (column.rows !== this.rows) {
      throw new Error("column " + column.name + " of table " + this.id + " has " + column.rows + " rows, the table " + this.rows);
    }
    this.columns[column.name] = column;
  };

  Table.prototype.has = function (name) { return name in this.columns; };

  Table.prototype.column = function (name) {
    if (!(name in this.columns)) {
      throw new Error("column " + name + " of table " + this.id + " is not loaded");
    }
    return this.columns[name];
  };

  /* The key of a row: the cells of the key columns, joined. */
  Table.prototype.key = function (row) {
    var parts = [];
    for (var i = 0; i < this.keyColumns.length; i++) {
      parts.push(this.column(this.keyColumns[i]).cell(row));
    }
    return parts.join("|");
  };

  Table.prototype.rowOf = function (key) {
    if (!this._keys) {
      this._keys = new Map();
      for (var i = 0; i < this.rows; i++) {
        var k = this.key(i);
        if (this._keys.has(k)) { throw new Error("two rows of table " + this.id + " have the key " + k); }
        this._keys.set(k, i);
      }
    }
    var found = this._keys.get(key);
    return found === undefined ? -1 : found;
  };

  /* The columns a state needs before it can be worked out. */
  function columnsNeeded(state) {
    var names = Object.keys(state.filters || {});
    (state.sort || []).forEach(function (s) {
      if (names.indexOf(s.column) < 0) { names.push(s.column); }
    });
    return names;
  }

  /* The rows a state shows, in the order it shows them. */
  function evaluate(table, state) {
    var filters = state.filters || {}, sort = state.sort || [];
    var rows = table.rows, keep = new Uint8Array(rows), i, n = rows;
    keep.fill(1);
    Object.keys(filters).forEach(function (name) {
      var column = table.column(name), pass = column.passes(filters[name]);
      if (!column.codes) {
        if (!pass[0]) { keep.fill(0); }
        return;
      }
      var codes = column.codes;
      for (var r = 0; r < rows; r++) { if (keep[r] && !pass[codes[r]]) { keep[r] = 0; } }
    });
    n = 0;
    for (i = 0; i < rows; i++) { n += keep[i]; }
    var out = new Uint32Array(n), at = 0;
    for (i = 0; i < rows; i++) { if (keep[i]) { out[at++] = i; } }
    var keys = [];
    sort.forEach(function (s) {
      var column = table.column(s.column);
      if (column.codes) { keys.push({ codes: column.codes, ranks: column.ranks(s.dir === "desc") }); }
    });
    if (keys.length) {
      out.sort(function (a, b) {
        for (var k = 0; k < keys.length; k++) {
          var d = keys[k].ranks[keys[k].codes[a]] - keys[k].ranks[keys[k].codes[b]];
          if (d) { return d; }
        }
        return a - b;
      });
    }
    return out;
  }

  function counterText(shown, total, included) {
    return "showing " + shown + " of " + total + " rows; " + included + " included";
  }

  /* The starting state of a table, as the asset tables give it: a copy, so
   * that "reset" always returns to the same state. */
  function startingState(spec) {
    return JSON.parse(JSON.stringify({
      filters: spec.default_filters || {},
      sort: spec.default_sort || [],
      shown: spec.default_columns || []
    }));
  }

  function sameState(a, b) {
    return JSON.stringify([a.filters, a.sort, a.shown]) === JSON.stringify([b.filters, b.sort, b.shown]);
  }

  /* The selection of a case: the keys of the included rows of each table,
   * with the cells that go into the final report as they were when the row
   * was included. */
  function Selection() { this.tables = Object.create(null); }

  Selection.prototype.has = function (table, key) {
    return !!(this.tables[table] && this.tables[table].has(key));
  };

  Selection.prototype.set = function (table, key, included, cells) {
    if (!this.tables[table]) { this.tables[table] = new Map(); }
    if (included) { this.tables[table].set(key, cells || {}); }
    else { this.tables[table].delete(key); }
  };

  Selection.prototype.clear = function (table) {
    if (table === undefined) { this.tables = Object.create(null); }
    else { delete this.tables[table]; }
  };

  Selection.prototype.count = function (table) {
    if (table !== undefined) { return this.tables[table] ? this.tables[table].size : 0; }
    var n = 0, self = this;
    Object.keys(this.tables).forEach(function (t) { n += self.tables[t].size; });
    return n;
  };

  Selection.prototype.keys = function (table) {
    return this.tables[table] ? Array.from(this.tables[table].keys()) : [];
  };

  Selection.FORMAT = "case report selection, version 1";

  Selection.prototype.toJSON = function (about) {
    var out = { format: Selection.FORMAT, case: about.case, build: about.build,
                saved: about.saved || "", choices: about.choices || {}, tables: {} };
    var self = this;
    Object.keys(this.tables).sort().forEach(function (t) {
      if (!self.tables[t].size) { return; }
      out.tables[t] = Array.from(self.tables[t].entries()).map(function (e) {
        return { key: e[0], cells: e[1] };
      });
    });
    return out;
  };

  /* Reads a saved selection. A file that is not a selection, or is of
   * another case, is refused with the reason. */
  Selection.fromJSON = function (data, about) {
    if (!data || data.format !== Selection.FORMAT || typeof data.tables !== "object") {
      throw new Error("this file is not a selection of a case report");
    }
    if (about && about.case !== undefined && data.case !== about.case) {
      throw new Error("this selection is of case " + data.case + ", the report is of case " + about.case);
    }
    var selection = new Selection();
    Object.keys(data.tables).forEach(function (t) {
      data.tables[t].forEach(function (entry) { selection.set(t, entry.key, true, entry.cells || {}); });
    });
    selection.choices = data.choices || {};
    selection.build = data.build;
    return selection;
  };

  /* The final report of a selection: for each table, in the order given,
   * the included rows in the order of the source file, with the columns
   * marked for the final report. A key that the table no longer holds, and
   * a row whose cells differ from the cells saved with the selection, are
   * listed and not silently dropped or shown as unchanged. So is every row
   * of a table the selection names and the report does not hold. */
  function finalReport(tables, specs, selection) {
    var sections = [], missing = [], changed = [];
    specs.forEach(function (spec) {
      var keys = selection.keys(spec.id);
      if (!keys.length) { return; }
      var table = tables[spec.id], rows = [];
      keys.forEach(function (key) {
        var row = table.rowOf(key);
        if (row < 0) { missing.push({ table: spec.id, key: key }); return; }
        var cells = spec.final_columns.map(function (name) { return table.column(name).cell(row); });
        var saved = selection.tables[spec.id].get(key) || {};
        spec.final_columns.forEach(function (name, i) {
          if (name in saved && String(saved[name]) !== cells[i]) {
            changed.push({ table: spec.id, key: key, column: name, was: String(saved[name]), is: cells[i] });
          }
        });
        rows.push({ row: row, key: key, cells: cells });
      });
      rows.sort(function (a, b) { return a.row - b.row; });
      sections.push({
        table: spec.id, tab: spec.tab, title: spec.title,
        columns: spec.final_columns.map(function (name) {
          return { name: name, label: (spec.labels && spec.labels[name]) || name };
        }),
        rows: rows.map(function (r) { return { key: r.key, cells: r.cells }; })
      });
    });
    var held = Object.create(null);
    specs.forEach(function (spec) { held[spec.id] = true; });
    Object.keys(selection.tables).sort().forEach(function (t) {
      if (held[t]) { return; }
      selection.keys(t).forEach(function (key) { missing.push({ table: t, key: key }); });
    });
    return { sections: sections, missing: missing, changed: changed };
  }

  return {
    toNumber: toNumber,
    naturalCompare: naturalCompare,
    decodeCodes: decodeCodes,
    Column: Column,
    Table: Table,
    columnsNeeded: columnsNeeded,
    evaluate: evaluate,
    counterText: counterText,
    startingState: startingState,
    sameState: sameState,
    Selection: Selection,
    finalReport: finalReport
  };
});
