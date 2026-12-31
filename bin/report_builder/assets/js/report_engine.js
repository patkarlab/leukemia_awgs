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

  /* The number a cell holds, or NaN. A cell with one number for each of two
   * references, "99.1 | 99.5", is read by the first. */
  function toNumber(text) {
    var t = String(text).trim();
    if (t.indexOf(" | ") >= 0) {
      var both = t.split(" | ").map(function (p) { return p.trim(); });
      if (both.every(function (p) { return NUMBER.test(p); })) { t = both[0]; }
    }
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
      /* A filter that leaves values out may read a cell of several terms,
       * joined by the text it names (split): the cell is kept when one of
       * its terms is not among the values left out. */
      var split = filter.kind === "not_in" && filter.split ? String(filter.split) : "";
      for (i = 0; i < this.values.length; i++) {
        if (split) {
          pass[i] = this.values[i].split(split).some(function (term) { return !(term in wanted); }) ? 1 : 0;
        } else {
          pass[i] = (this.values[i] in wanted) === (filter.kind === "in") ? 1 : 0;
        }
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

  /* One filter decided for one cell. */
  function cellPasses(filter, text) {
    return new Column("", [String(text)], null, 1).passes(filter)[0] === 1;
  }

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
    if (this.keyColumns.indexOf(column.name) >= 0) { this._keys = null; }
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

  /* Whether the named columns are loaded, and those of the key with them: before
   * that the table can say nothing of a row, not even that it has none. */
  Table.prototype.holds = function (names) { return this.keyColumns.concat(names || []).every(this.has, this); };

  /* The row of a key, -1 where the table has none. The list of the keys is kept
   * once it is complete: a question that comes before the key is loaded is an
   * error, and leaves nothing behind for the next one. */
  Table.prototype.rowOf = function (key) {
    if (!this._keys) {
      var keys = new Map();
      for (var i = 0; i < this.rows; i++) {
        var k = this.key(i);
        if (keys.has(k)) { throw new Error("two rows of table " + this.id + " have the key " + k); }
        keys.set(k, i);
      }
      if (!this.holds()) { throw new Error("the key of table " + this.id + " is not loaded"); }
      this._keys = keys;
    }
    var found = this._keys.get(key);
    return found === undefined ? -1 : found;
  };

  /* The columns a state needs before it can be worked out. */
  /* A text with every word its value styles know as they show it: a call in capitals,
   * a name with an underscore (words_inside of final_sheet.py). */
  function wordsInside(of, text) {
    return String(text).replace(/[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+|[A-Z]{2,}/g, function (word) {
      return of && Object.prototype.hasOwnProperty.call(of, word) ? of[word].shown_as : word;
    });
  }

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

  /* ------------------------------------------------------------------ */
  /* the row of controls of a table shown as events                      */
  /* ------------------------------------------------------------------ */

  /* A control sets a filter of the table, the same filter a reader could
   * set on the column: a show button the conditions written for it, a
   * lowest or a highest value a range that keeps the rows without a
   * number. So the state of a table stays its filters and its sort,
   * "reset" returns to the starting view, and the values in force can
   * always be read back from the filters. */
  function minimum(number) { return { kind: "range", min: number, max: null, words: "keep" }; }

  /* The side of the range a control with a number sets: a highest value
   * the upper one, every other kind the lower one. */
  function side(control) { return control.kind === "highest" ? "max" : "min"; }

  /* A control of the kinds "lowest" and "highest" takes any number that is
   * not below zero; the kinds "steps" and "box" take whole numbers. */
  function anyNumber(control) { return control.kind === "lowest" || control.kind === "highest"; }

  function bound(control, number) {
    return side(control) === "max" ? { kind: "range", min: null, max: number, words: "keep" } : minimum(number);
  }

  function unset(value) { return value === null || value === undefined || value === ""; }

  /* A filter as one text, for comparing two of them. */
  function filterKey(f) {
    if (!f) { return ""; }
    if (f.kind === "range") {
      return "range|" + (unset(f.min) ? "" : Number(f.min)) + "|" + (unset(f.max) ? "" : Number(f.max)) +
        "|" + (f.words === "drop" ? "drop" : "keep");
    }
    if (f.kind === "contains") { return "contains|" + f.text; }
    return f.kind + "|" + f.values.map(String).join("\u0001") +
      (f.kind === "not_in" && f.split ? "\u0002" + f.split : "");
  }

  /* The columns the show buttons of a set decide. */
  function showColumns(control) {
    var names = [];
    control.buttons.forEach(function (b) {
      Object.keys(b.filters).forEach(function (n) { if (names.indexOf(n) < 0) { names.push(n); } });
    });
    return names;
  }

  /* What the controls read from the filters of a state: show, the index
   * of the button whose conditions are the ones in force (-1: none);
   * values, for each lowest or highest value its number (null: any);
   * other, the columns that carry a filter no control accounts for. */
  function readControls(controls, filters) {
    var out = { show: -1, values: {}, other: [] }, accounted = Object.create(null);
    controls.forEach(function (c) {
      if (c.kind === "show") {
        var columns = showColumns(c);
        c.buttons.forEach(function (b, i) {
          if (out.show >= 0) { return; }
          var same = columns.every(function (n) { return filterKey(b.filters[n]) === filterKey(filters[n]); });
          if (same) { out.show = i; }
        });
        if (out.show >= 0) { columns.forEach(function (n) { accounted[n] = true; }); }
        return;
      }
      var f = filters[c.column];
      out.values[c.name] = null;
      if (!f) { return; }
      if (c.kind === "ticks") {
        /* A list of ticks reads the values that are not ticked. */
        if (f.kind === "not_in" && (f.split || "") === (c.split || "")) {
          out.values[c.name] = f.values.map(String);
          accounted[c.column] = true;
        }
        return;
      }
      if (c.kind === "contains") {
        if (f.kind === "contains") { out.values[c.name] = String(f.text); accounted[c.column] = true; }
        return;
      }
      var mine = side(c), other = mine === "min" ? "max" : "min";
      if (f.kind === "range" && unset(f[other]) && f.words !== "drop" && !unset(f[mine]) &&
          Number(f[mine]) >= 0 && (anyNumber(c) || Number(f[mine]) === Math.floor(Number(f[mine])))) {
        out.values[c.name] = Number(f[mine]);
        accounted[c.column] = true;
      }
    });
    Object.keys(filters).forEach(function (n) { if (!accounted[n]) { out.other.push(n); } });
    return out;
  }

  /* Sets one control in the filters: for the show buttons the index of a
   * button, for a lowest or a highest value a number, for a list of ticks
   * the values that are not ticked, for a text box its text; null for any. */
  function setControl(controls, filters, name, value) {
    controls.forEach(function (c) {
      if (c.name !== name) { return; }
      if (c.kind === "show") {
        showColumns(c).forEach(function (n) { delete filters[n]; });
        var wanted = c.buttons[value].filters;
        Object.keys(wanted).forEach(function (n) { filters[n] = JSON.parse(JSON.stringify(wanted[n])); });
      } else if (value === null) {
        delete filters[c.column];
      } else if (c.kind === "ticks") {
        if (!value.length) { delete filters[c.column]; return; }
        filters[c.column] = { kind: "not_in", values: value.map(String) };
        if (c.split) { filters[c.column].split = c.split; }
      } else if (c.kind === "contains") {
        if (String(value) === "") { delete filters[c.column]; return; }
        filters[c.column] = { kind: "contains", text: String(value) };
      } else {
        filters[c.column] = bound(c, value);
      }
    });
    return filters;
  }

  /* A filter in words. */
  function filterText(label, f) {
    function shown(v) { return v === "" ? "(empty)" : String(v); }
    if (f.kind === "in") { return label + " is " + f.values.map(shown).join(" or "); }
    if (f.kind === "not_in" && f.split) { return label + " has a term other than " + f.values.map(shown).join(" or "); }
    if (f.kind === "not_in") { return label + " is not " + f.values.map(shown).join(" or "); }
    if (f.kind === "contains") { return label + " contains “" + f.text + "”"; }
    var parts = [];
    if (!unset(f.min)) { parts.push("≥ " + Number(f.min)); }
    if (!unset(f.max)) { parts.push("≤ " + Number(f.max)); }
    return label + " " + parts.join(" and ") + (f.words === "drop" ? "" : " (rows without a number kept)");
  }

  /* One control in words, as `read` reads it back from the filters. */
  function controlText(form, c, read) {
    if (c.kind === "show") {
      return form.labels.show + ": " + (read.show >= 0 ? c.buttons[read.show].label : form.labels.custom);
    }
    var value = read.values[c.name];
    if (value === null) { return c.label + " " + form.labels.any; }
    if (c.kind === "ticks") { return c.label + " " + form.labels.without + " " + value.join(", "); }
    if (c.kind === "contains") { return c.label + " \u201c" + value + "\u201d"; }
    return c.label + " " + value;
  }

  /* The values in force, in words: one entry per control, in their order,
   * then one for every filter no control accounts for. `form` is the form
   * of the table (its controls and its labels), `labels` the labels of
   * its columns. */
  function describeView(form, filters, labels) {
    var read = readControls(form.controls, filters || {}), parts = [];
    form.controls.forEach(function (c) { parts.push(controlText(form, c, read)); });
    read.other.forEach(function (n) { parts.push(filterText((labels || {})[n] || n, filters[n])); });
    return parts;
  }

  /* The values of the filters that are not those a table starts with, in
   * words: of its controls, then of its other filters; `off` words a filter of
   * the start that is not in force. */
  function describeChanged(form, filters, start, labels, off) {
    var now = describeView(form, filters, labels), then = describeView(form, start, labels), n = form.controls.length;
    var out = now.slice(0, n).filter(function (text, i) { return text !== then[i]; });
    now.slice(n).forEach(function (text) { if (then.indexOf(text, n) < 0) { out.push(text); } });
    readControls(form.controls, start || {}).other.forEach(function (name, i) {
      if (!((filters || {})[name])) { out.push(String(off).split("{value}").join(then[n + i])); }
    });
    return out;
  }

  /* The place of a sort among the named sorts of a form (form.browser.sorts),
   * -1 where it is none of them or the form names none. */
  function namedSort(form, sort) {
    var menu = (form.browser || {}).sorts || [], wanted = JSON.stringify((sort || []).map(function (s) {
      return [s.column, s.dir === "desc" ? "desc" : "asc"];
    }));
    for (var i = 0; i < menu.length; i++) {
      var mine = JSON.stringify(menu[i].sort.map(function (s) { return [s.column, s.dir === "desc" ? "desc" : "asc"]; }));
      if (mine === wanted) { return i; }
    }
    return -1;
  }

  /* The sort in force, in words, one entry per column: the heading of the
   * cell that sorts on the column, or the label of the column, and the
   * direction. */
  function describeSort(form, sort, labels) {
    /* A sort that is one of the named sorts of the form is said by its
     * name. */
    var named = namedSort(form, sort);
    if (named >= 0 && (sort || []).length) { return [form.labels.sorted + " " + form.browser.sorts[named].label]; }
    return (sort || []).map(function (s) {
      var cell = ((form.cells || {}).row || []).filter(function (c) { return c.sort && c.sort.column === s.column; })[0];
      return form.labels.sorted + " " + (cell ? cell.heading : ((labels || {})[s.column] || s.column)) +
        (s.dir === "desc" ? " \u25BC" : " \u25B2");
    });
  }

  /* The rows in the order a sort puts them: by the rank of their cells in
   * each column of the sort, then as they stand in the table. A column of
   * the sort that the table does not hold is passed over. */
  function sortRows(table, rows, sort) {
    var keys = [];
    (sort || []).forEach(function (s) {
      if (!table.has(s.column)) { return; }
      var column = table.column(s.column);
      if (column.codes) { keys.push({ codes: column.codes, ranks: column.ranks(s.dir === "desc") }); }
    });
    return Array.prototype.slice.call(rows).sort(function (a, b) {
      for (var k = 0; k < keys.length; k++) {
        var d = keys[k].ranks[keys[k].codes[a]] - keys[k].ranks[keys[k].codes[b]];
        if (d) { return d; }
      }
      return a - b;
    });
  }

  /* The rows in the order a table with group headings shows them: as they
   * are sorted, the rows of one group drawn together at the place of the
   * first of them. `column` holds the group of each row; a row whose cell
   * is not a value stands alone. Returns [{group, rows}]. */
  function groupOrder(rows, column, words) {
    var out = [], at = Object.create(null);
    for (var i = 0; i < rows.length; i++) {
      var group = column ? column.cell(rows[i]) : "";
      if (!column || (words || {})[group] || group === "") { out.push({ group: null, rows: [rows[i]] }); }
      else if (group in at) { out[at[group]].rows.push(rows[i]); }
      else { at[group] = out.length; out.push({ group: group, rows: [rows[i]] }); }
    }
    return out;
  }

  function counterText(shown, total, included) {
    return "showing " + shown + " of " + total + " rows; " + included + " included";
  }

  /* The same on the one line above a table: the rows in view of those there
   * are, and how many are included where some are. */
  function shortCounter(shown, total, included) { return shown + " of " + total + (included ? ", " + included + " included" : ""); }

  /* The starting state of a table, as the asset tables give it: a copy, so
   * that "reset" always returns to the same state. */
  function startingState(spec) {
    return JSON.parse(JSON.stringify({
      filters: spec.default_filters || {},
      sort: spec.default_sort || [],
      shown: spec.default_columns || []
    }));
  }

  /* Two states are the same when they hold the same filters, whatever the
   * order they were set in, the same sort and the same columns. */
  function sameState(a, b) {
    function filters(s) {
      return Object.keys(s.filters || {}).sort().map(function (n) { return n + "=" + filterKey(s.filters[n]); }).join("\u0002");
    }
    return filters(a) === filters(b) && JSON.stringify([a.sort, a.shown]) === JSON.stringify([b.sort, b.shown]);
  }

  /* The selection of a case: the keys of the included rows of each table,
   * with the cells that go into the final report as they were when the row
   * was included. Beside them, where a table has the three states, the
   * rows the reader reviewed and does not report (excluded), each with its
   * cells and the reason, and the tier the reader gives a row (tiers). A
   * row is in one state: including it ends its exclusion, excluding it its
   * inclusion. */
  function Selection() {
    this.tables = Object.create(null);
    this.excluded = Object.create(null);
    this.tiers = Object.create(null);
    /* What the reader wrote of an included finding, and of the case. The
     * pipeline never writes here. */
    this.interpretations = Object.create(null);
    this.caseInterpretation = "";
    /* The final diagnosis, who reviewed the case and the day, as the reader
     * types them. The software fills none of them. */
    this.signed = { diagnosis: "", reviewer: "", date: "" };
    /* The drawings the reader takes into the final report: {id: caption}. A
     * drawing starts outside it, and including a finding includes none. */
    this.drawings = Object.create(null);
    /* The sizes the reader gave them in the final report: {id: percent of the width of the page}. */
    this.sizes = Object.create(null);
    /* The order the reader gave the parts, the drawings and the rows of the final
     * report: the names of the parts, and for each part the names of its rows. */
    this.order = { blocks: [], rows: {} };
    /* The tablets the final report prints, where the reader chose other than the
     * starting set: {parts: {part: {tablet: yes or no}}, rows: {"table|key": {...}}}. */
    this.tablets = { parts: {}, rows: {} };
    /* What the reader left out of the final report, by its name (report_sheet.js):
     * {name: "part" or "empty"}. What was left out because it held nothing ("empty")
     * comes back as soon as it holds something. The rows stay included. */
    this.removed = {};
    /* What the reader wrote over a text of the final report: {name of the text: {was: the
     * original it was written over, is: the text of the reader}}, both as runs [[text, looks]]
     * (report_sheet.js). The tables and the tabs never change by it. */
    this.edits = Object.create(null);
    /* The bold and italic of what the reader typed (the diagnosis, the interpretations): runs. */
    this.looks = Object.create(null);
    /* What stands around the final diagnosis ("copies", "rearrangements" or "none"), and whether the
     * large circle is printed; null while the reader chose nothing: the starting choice. */
    this.circle = null;
    this.big = null;
    /* The rows the reader had chosen (a hypothesis) that are no longer in their table: {table: key},
     * until the reader accepts it or chooses another. */
    this.gone = {};
  }

  /* Runs as a file may hold them: texts with looks of bold, italic, small and regular; null for anything else. */
  function runs(of) {
    if (!Array.isArray(of) || !of.every(function (r) { return Array.isArray(r) && r.length === 2 && typeof r[0] === "string" && typeof r[1] === "string"; })) { return null; }
    return of.map(function (r) { return [r[0], ["b", "i", "s", "r"].filter(function (x) { return r[1].indexOf(x) >= 0; }).join("")]; });
  }
  Selection.prototype.setEdit = function (name, was, is) { this.edits[name] = { was: runs(was), is: runs(is) }; };
  /* Takes the original back, of one text or of all. */
  Selection.prototype.dropEdit = function (name) { if (name === undefined) { this.edits = Object.create(null); } else { delete this.edits[name]; } };
  Selection.prototype.setLooks = function (name, of) {
    if (of && of.some(function (r) { return r[1] !== ""; })) { this.looks[name] = runs(of); } else { delete this.looks[name]; }
  };

  Selection.prototype.leaveOut = function (name, empty) { this.removed[name] = empty ? "empty" : "part"; };
  /* Puts one part back, or without a name every part. */
  Selection.prototype.putBack = function (name) { if (name === undefined) { this.removed = {}; } else { delete this.removed[name]; } };

  /* Switches a tablet on or off, for a part of the final report or for one row. For a row
   * null takes its own choice back: it follows the part again. */
  Selection.prototype.setTablet = function (level, name, tablet, on) {
    var of = this.tablets[level][name] = this.tablets[level][name] || {};
    if (on === null) { delete of[tablet]; } else { of[tablet] = !!on; }
    if (!Object.keys(of).length) { delete this.tablets[level][name]; }
  };
  Selection.prototype.startTablets = function (part) { delete this.tablets.parts[part]; };
  Selection.prototype.hasTablets = function () { return Object.keys(this.tablets.parts).length + Object.keys(this.tablets.rows).length > 0; };

  /* Puts one name of a list before (or behind) another, and keeps the list as the
   * order of the parts, or of the rows of a part. */
  Selection.prototype.move = function (part, names, name, to) {
    var list = names.filter(function (n) { return n !== name; });
    list.splice(Math.max(0, Math.min(list.length, to)), 0, name);
    if (part === null) { this.order.blocks = list; } else { this.order.rows[part] = list; }
  };
  Selection.prototype.standardOrder = function () { this.order = { blocks: [], rows: {} }; };
  Selection.prototype.hasOrder = function () { return this.order.blocks.length > 0 || Object.keys(this.order.rows).length > 0; };

  Selection.prototype.hasDrawing = function (id) { return id in this.drawings; };
  Selection.prototype.setDrawing = function (id, on) {
    this.putBack("block:drawing:" + id);
    if (!on) { delete this.drawings[id]; } else if (!(id in this.drawings)) { this.drawings[id] = ""; }
  };
  Selection.prototype.caption = function (id) { return this.drawings[id] || ""; };
  Selection.prototype.setCaption = function (id, text) { if (id in this.drawings) { this.drawings[id] = String(text); } };
  Selection.prototype.drawingIds = function () { return Object.keys(this.drawings); };

  Selection.prototype.has = function (table, key) {
    return !!(this.tables[table] && this.tables[table].has(key));
  };

  Selection.prototype.set = function (table, key, included, cells) {
    if (!this.tables[table]) { this.tables[table] = new Map(); }
    this.putBack("row:" + table + "|" + key);
    if (included) {
      this.tables[table].set(key, cells || {});
      if (this.excluded[table]) { this.excluded[table].delete(key); }
    }
    else { this.tables[table].delete(key); }
  };

  Selection.prototype.isExcluded = function (table, key) {
    return !!(this.excluded[table] && this.excluded[table].has(key));
  };

  /* Excludes a row with a reason, or ends its exclusion. */
  Selection.prototype.exclude = function (table, key, excluded, cells, reason) {
    if (!this.excluded[table]) { this.excluded[table] = new Map(); }
    if (excluded) {
      this.excluded[table].set(key, { cells: cells || {}, reason: reason === undefined || reason === null ? "" : String(reason) });
      if (this.tables[table]) { this.tables[table].delete(key); }
    }
    else { this.excluded[table].delete(key); }
  };

  Selection.prototype.reason = function (table, key) {
    return this.isExcluded(table, key) ? this.excluded[table].get(key).reason : "";
  };

  Selection.prototype.setReason = function (table, key, reason) {
    if (this.isExcluded(table, key)) { this.excluded[table].get(key).reason = String(reason); }
  };

  Selection.prototype.excludedKeys = function (table) {
    return this.excluded[table] ? Array.from(this.excluded[table].keys()) : [];
  };

  /* The tier of a row: its text, or undefined where none was ever set. */
  Selection.prototype.tier = function (table, key) {
    return this.tiers[table] ? this.tiers[table].get(key) : undefined;
  };

  Selection.prototype.setTier = function (table, key, text) {
    if (!this.tiers[table]) { this.tiers[table] = new Map(); }
    if (text === null || text === undefined) { this.tiers[table].delete(key); }
    else { this.tiers[table].set(key, String(text)); }
  };

  /* What the reader typed that states something: {diagnosis, reviewer, date}. */
  Selection.prototype.signedText = function () {
    var out = {}, self = this;
    ["diagnosis", "reviewer", "date"].forEach(function (name) { out[name] = self.signed[name].trim() === "" ? "" : self.signed[name]; });
    return out;
  };

  Selection.prototype.interpretation = function (table, key) {
    var text = this.interpretations[table] ? this.interpretations[table].get(key) : undefined;
    return text === undefined ? "" : text;
  };

  Selection.prototype.setInterpretation = function (table, key, text) {
    if (!this.interpretations[table]) { this.interpretations[table] = new Map(); }
    if (String(text).trim() === "") { this.interpretations[table].delete(key); }
    else { this.interpretations[table].set(key, String(text)); }
  };

  /* Clears the included rows of a table; without a table, everything. */
  Selection.prototype.clear = function (table) {
    if (table === undefined) {
      this.tables = Object.create(null);
      this.excluded = Object.create(null);
      this.tiers = Object.create(null);
      this.interpretations = Object.create(null);
      this.caseInterpretation = "";
      this.signed = { diagnosis: "", reviewer: "", date: "" };
      this.drawings = Object.create(null);
      this.sizes = Object.create(null);
      this.standardOrder();
      this.putBack();
      this.dropEdit();
      this.looks = Object.create(null);
      this.tablets = { parts: {}, rows: {} };
      this.gone = {};
    }
    else { delete this.tables[table]; }
  };

  /* Clears all the reader's triage of the tables named: the included rows,
   * the excluded rows with their reasons, the tiers, the interpretations.
   * What was written of the case stays. */
  Selection.prototype.clearTriage = function (names) {
    var self = this;
    names.forEach(function (t) { delete self.tables[t]; delete self.excluded[t]; delete self.tiers[t]; delete self.interpretations[t]; });
  };

  /* How much there is to clear in the tables named: {included, excluded,
   * tiers}, the tiers that hold a text. */
  Selection.prototype.triage = function (names) {
    var self = this, out = { included: 0, excluded: 0, tiers: 0, interpretations: 0 };
    names.forEach(function (t) {
      out.included += self.count(t);
      out.excluded += self.excludedKeys(t).length;
      if (self.tiers[t]) { self.tiers[t].forEach(function (text) { if (text !== "") { out.tiers++; } }); }
      if (self.interpretations[t]) { out.interpretations += self.interpretations[t].size; }
    });
    return out;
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
    /* The excluded rows and the tiers are written where there are some: a
     * selection without them is the file it always was. */
    var excluded = {}, tiers = {};
    Object.keys(this.excluded).sort().forEach(function (t) {
      if (!self.excluded[t].size) { return; }
      excluded[t] = Array.from(self.excluded[t].entries()).map(function (e) {
        return { key: e[0], cells: e[1].cells, reason: e[1].reason };
      });
    });
    Object.keys(this.tiers).sort().forEach(function (t) {
      if (!self.tiers[t].size) { return; }
      tiers[t] = {};
      Array.from(self.tiers[t].keys()).sort().forEach(function (key) { tiers[t][key] = self.tiers[t].get(key); });
    });
    if (Object.keys(excluded).length) { out.excluded = excluded; }
    if (Object.keys(tiers).length) { out.tiers = tiers; }
    var written = {};
    Object.keys(this.interpretations).sort().forEach(function (t) {
      if (!self.interpretations[t].size) { return; }
      written[t] = {};
      Array.from(self.interpretations[t].keys()).sort().forEach(function (key) { written[t][key] = self.interpretations[t].get(key); });
    });
    if (Object.keys(written).length) { out.interpretations = written; }
    if (this.caseInterpretation.trim() !== "") { out.case_interpretation = this.caseInterpretation; }
    var signed = this.signedText();
    if (signed.diagnosis || signed.reviewer || signed.date) { out.signed = signed; }
    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }
    if (Object.keys(this.sizes).length) { out.drawing_sizes = Object.assign({}, this.sizes); }
    if (this.hasOrder()) { out.order = { blocks: this.order.blocks.slice(), rows: Object.assign({}, this.order.rows) }; }
    if (Object.keys(this.edits).length) { out.edits = JSON.parse(JSON.stringify(this.edits)); }
    if (Object.keys(this.looks).length) { out.looks = JSON.parse(JSON.stringify(this.looks)); }
    if (this.circle) { out.circle = this.circle; }
    if (this.big !== null) { out.big_circle = this.big; }
    if (Object.keys(this.removed).length) { out.removed = Object.assign({}, this.removed); }
    if (Object.keys(this.gone).length) { out.gone_choices = Object.assign({}, this.gone); }
    if (this.hasTablets()) { out.tablets = JSON.parse(JSON.stringify(this.tablets)); }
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
    Object.keys(data.excluded || {}).forEach(function (t) {
      (data.excluded[t] || []).forEach(function (entry) {
        if (!selection.has(t, entry.key)) { selection.exclude(t, entry.key, true, entry.cells || {}, entry.reason); }
      });
    });
    Object.keys(data.tiers || {}).forEach(function (t) {
      Object.keys(data.tiers[t] || {}).forEach(function (key) { selection.setTier(t, key, data.tiers[t][key]); });
    });
    Object.keys(data.interpretations || {}).forEach(function (t) {
      Object.keys(data.interpretations[t] || {}).forEach(function (key) { selection.setInterpretation(t, key, data.interpretations[t][key]); });
    });
    selection.caseInterpretation = String(data.case_interpretation || "");
    Object.keys(selection.signed).forEach(function (name) { selection.signed[name] = String((data.signed || {})[name] || ""); });
    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });
    var sizes = data.drawing_sizes && typeof data.drawing_sizes === "object" ? data.drawing_sizes : {};
    Object.keys(sizes).forEach(function (id) { if (typeof sizes[id] === "number" && sizes[id] > 0 && sizes[id] <= 100) { selection.sizes[id] = Math.round(sizes[id]); } });
    var order = data.order && typeof data.order === "object" ? data.order : {};
    selection.order.blocks = Array.isArray(order.blocks) ? order.blocks.map(String) : [];
    Object.keys(order.rows || {}).forEach(function (part) { if (Array.isArray(order.rows[part])) { selection.order.rows[part] = order.rows[part].map(String); } });
    ["parts", "rows"].forEach(function (level) {
      var held = data.tablets && typeof data.tablets === "object" ? data.tablets[level] || {} : {};
      Object.keys(held).forEach(function (name) {
        Object.keys(held[name] || {}).forEach(function (t) { if (typeof held[name][t] === "boolean") { selection.setTablet(level, name, t, held[name][t]); } });
      });
    });
    var gone = data.removed && typeof data.removed === "object" ? data.removed : {};
    Object.keys(gone).forEach(function (name) { if (gone[name] === "part" || gone[name] === "empty") { selection.removed[name] = gone[name]; } });
    Object.keys(data.edits && typeof data.edits === "object" ? data.edits : {}).forEach(function (name) {
      var one = data.edits[name] || {};
      if (runs(one.was) && runs(one.is)) { selection.setEdit(name, one.was, one.is); }
    });
    Object.keys(data.looks && typeof data.looks === "object" ? data.looks : {}).forEach(function (name) { if (runs(data.looks[name])) { selection.setLooks(name, data.looks[name]); } });
    selection.circle = ["copies", "rearrangements", "none"].indexOf(data.circle) >= 0 ? data.circle : null;
    selection.big = typeof data.big_circle === "boolean" ? data.big_circle : null;
    Object.keys(data.gone_choices && typeof data.gone_choices === "object" ? data.gone_choices : {}).forEach(function (t) { selection.gone[t] = String(data.gone_choices[t]); });
    selection.choices = data.choices || {};
    selection.build = data.build;
    return selection;
  };

  /* Accepts what a final report (finalReport) found to differ from the selection: every row in it
   * keeps the cells the tables hold by now, and a row that is no longer in its table leaves the
   * selection. What the reader wrote stays: an edit whose original changed waits for its own choice. */
  Selection.prototype.accept = function (report) {
    var self = this;
    report.sections.forEach(function (section) {
      function cellsOf(row) { var of = {}; section.columns.forEach(function (c, i) { of[c.name] = row.cells[i]; }); return of; }
      section.rows.forEach(function (row) { self.tables[section.table].set(row.key, cellsOf(row)); });
      (section.excluded || []).forEach(function (row) { self.excluded[section.table].get(row.key).cells = cellsOf(row); });
    });
    (report.signatures || []).forEach(function (row) { self.tables[SIGNATURES].set(row.key, Object.assign({}, row.cells)); });
    (report.risk || []).forEach(function (row) { self.tables[RISK].set(row.key, Object.assign({}, row.cells)); });
    this.gone = {};
    report.missing.forEach(function (m) {
      if (self.tables[m.table]) { self.tables[m.table].delete(m.key); }
      if (self.excluded[m.table]) { self.excluded[m.table].delete(m.key); }
    });
  };

  /* The final report of a selection: for each table, in the order given,
   * the included rows in the order of the source file, with the columns
   * marked for the final report. A key that the table no longer holds, and
   * a row whose results (the columns `results` of its table) differ from the
   * cells saved with the selection, are listed; another wording is not. So is every row
   * of a table the selection names and the report does not hold.
   *
   * A table also says which values of its controls, which other filters
   * and which sort were in force: `views` gives the state of each table,
   * {table: {filters, sort}}; without it the views saved with the
   * selection are read. The entry is null where no view is known.
   *
   * A table on which the reader chooses a row (its form has a choice) is
   * listed under choices with the key of the chosen row and the lines of
   * that row the form names: `chosen` gives the key per table, {table:
   * key}; without it the keys saved with the selection are read, and where
   * none is saved the row the report starts on. A chosen row that is no longer
   * there is listed as missing, and the row the report starts on stands for it. A table that follows such
   * a table shows the rows of the chosen row only: an included or excluded row
   * that belongs to another is listed under not_chosen with its cells and is not in
   * the report; the selection keeps it. A table some of whose columns follow the chosen row
   * (following of its entry) is printed with those columns as the tables
   * hold them, which the page loads for the chosen row; its section says
   * which row that is (columns_of).
   *
   * The rows of a table stand in the order of the table in the page: the
   * sort of its view, the starting sort of the table where no view is
   * known. A view without a sort is a table the reader took the sort from:
   * its rows stand as in the table.
   *
   * A table with excluded rows lists them after its included rows, in the
   * same order, each with its reason (excluded of its section); an included
   * row carries its tier where one is set. A table with excluded rows only
   * has a section without rows. */
  function chosenKeys(specs, selection, chosen) {
    var saved = (selection.choices || {}).chosen || {}, out = {};
    specs.forEach(function (spec) {
      if (!spec.choice) { return; }
      out[spec.id] = chosen && chosen[spec.id] !== undefined ? chosen[spec.id]
        : saved[spec.id] && saved[spec.id].key !== undefined ? String(saved[spec.id].key) : spec.choice.start;
    });
    return out;
  }

  /* The row of another table that a row belongs to, where that is not the row chosen there: {of,
   * belongs}; null where the row is printed. `chosen` is {table: key}. The column that tells is loaded. */
  function belongsToOther(spec, table, row, chosen, key) {
    if (spec.choice && key !== undefined) { return spec.id in chosen && key !== chosen[spec.id] ? { of: spec.id, belongs: key } : null; }
    var follows = spec.form && spec.form.follows;
    if (!follows || !(follows.table in chosen)) { return null; }
    var belongs = table.column(follows.column).cell(row);
    return belongs === chosen[follows.table] || belongs === follows.every ? null : { of: follows.table, belongs: belongs };
  }

  /* A text in the pieces between which a line may break. A word of the
   * language stays whole. Any other run of letters, digits and marks that is
   * longer than PIECE may break after each mark inside it (not after the comma
   * of a number), and every PIECE letters where it holds none, so that no cell of a printed table asks for
   * more room than a word. The pieces joined are the text. */
  var PIECE = 10, WHOLE = /^[A-Za-z]{1,18}$/, BASES = /^[ACGTN]+$/;
  function whole(word) { return word.length <= PIECE || (WHOLE.test(word) && !BASES.test(word)); }
  function breakable(text) {
    var out = [];
    (String(text).match(/\s+|\S+/g) || []).forEach(function (word) {
      if (/^\s/.test(word) || whole(word) || whole(word.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9]+$/g, ""))) { out.push(word); return; }
      word.match(/(?:,(?=\d)|[^:;,_.\/|)>=\]\-])*(?:(?!,\d)[:;,_.\/|)>=\]\-])+|(?:,(?=\d)|[^:;,_.\/|)>=\]\-])+/g).forEach(function (piece) {
        if (whole(piece.replace(/[^A-Za-z0-9]+$/, ""))) { out.push(piece); return; }
        for (var i = 0; i < piece.length; i += PIECE) { out.push(piece.slice(i, i + PIECE)); }
      });
    });
    return out;
  }

  /* The included signatures of the methylation tool stand in the selection as the rows of a table
   * do, under this name; their results are in the manifest (signature_rows.py). */
  var SIGNATURES = "tool_signatures";
  /* So does the card of the risk group (risk_group.py): one row, its results those of the chosen hypothesis. */
  var RISK = "risk_group";

  function finalReport(tables, specs, selection, views, chosen, final, bar, signatures, risk) {
    bar = bar || (selection.choices || {}).filter_bar;
    var sections = [], missing = [], changed = [], choices = [], notChosen = [];
    views = views || (selection.choices || {}).views || {};
    chosen = chosenKeys(specs, selection, chosen);
    var titles = Object.create(null);
    function stated(spec, table, row, names) {
      return names.map(function (name) {
        return { name: name, label: (spec.labels && spec.labels[name]) || name, text: table.column(name).cell(row) };
      });
    }
    specs.forEach(function (spec) { titles[spec.id] = spec.title; });
    specs.forEach(function (spec) {
      if (!spec.choice) { return; }
      if (spec.id in selection.gone) { missing.push({ table: spec.id, key: selection.gone[spec.id] }); }
      var table = tables[spec.id], key = chosen[spec.id], row = table.rowOf(key);
      if (row < 0) {
        missing.push({ table: spec.id, key: key });
        key = chosen[spec.id] = spec.choice.start; row = table.rowOf(key);
        if (row < 0) { return; }
      }
      choices.push({
        table: spec.id, tab: spec.tab, title: spec.title, key: key, start: spec.choice.start,
        cards: stated(spec, table, row, spec.form.choice.cards || []),
        lines: stated(spec, table, row, spec.form.choice.lines)
      });
    });
    specs.forEach(function (spec) {
      var keys = selection.keys(spec.id), left = selection.excludedKeys(spec.id);
      if (!keys.length && !left.length) { return; }
      var table = tables[spec.id], rows = [], out = [], view = views[spec.id];
      var sort = ((view && view.sort) ? view.sort : (spec.default_sort || []))
        .filter(function (s) { return table.has(s.column); });
      function ofOther(row, key, cells, excluded) {
        var other = belongsToOther(spec, table, row, chosen, excluded ? undefined : key);
        if (other) {
          notChosen.push({ table: spec.id, key: key, belongs: other.belongs, of: other.of, title: titles[other.of] || other.of,
                           chosen: chosen[other.of], cells: cells, excluded: excluded });
        }
        return !!other;
      }
      keys.forEach(function (key) {
        var row = table.rowOf(key);
        if (row < 0) { missing.push({ table: spec.id, key: key }); return; }
        var cells = spec.final_columns.map(function (name) { return table.column(name).cell(row); });
        if (ofOther(row, key, cells, false)) { return; }
        var saved = selection.tables[spec.id].get(key) || {};
        spec.final_columns.forEach(function (name, i) {
          var apart = name in saved && (spec.results || spec.final_columns).indexOf(name) >= 0 ? toldApart(String(saved[name]), cells[i]) : null;
          if (apart) { changed.push({ table: spec.id, key: key, column: name, was: apart[0], is: apart[1] }); }
        });
        rows.push({ row: row, key: key, cells: cells });
      });
      left.forEach(function (key) {
        var row = table.rowOf(key);
        if (row < 0) { missing.push({ table: spec.id, key: key }); return; }
        var cells = spec.final_columns.map(function (name) { return table.column(name).cell(row); });
        if (ofOther(row, key, cells, true)) { return; }
        var saved = selection.excluded[spec.id].get(key).cells || {};
        spec.final_columns.forEach(function (name, i) {
          var apart = name in saved && (spec.results || spec.final_columns).indexOf(name) >= 0 ? toldApart(String(saved[name]), cells[i]) : null;
          if (apart) { changed.push({ table: spec.id, key: key, column: name, was: apart[0], is: apart[1] }); }
        });
        out.push({ row: row, key: key, cells: cells, reason: selection.reason(spec.id, key) });
      });
      if (!rows.length && !out.length) { return; }
      var at = Object.create(null);
      sortRows(table, rows.concat(out).map(function (r) { return r.row; }), sort).forEach(function (row, n) { at[row] = n; });
      rows.sort(function (a, b) { return at[a.row] - at[b.row]; });
      out.sort(function (a, b) { return at[a.row] - at[b.row]; });
      var section = {
        table: spec.id, tab: spec.tab, title: spec.title,
        columns: spec.final_columns.map(function (name) {
          return { name: name, label: (spec.labels && spec.labels[name]) || name };
        }),
        rows: rows.map(function (r) {
          var held = { key: r.key, cells: r.cells }, tier = selection.tier(spec.id, r.key);
          if (tier !== undefined) { held.tier = tier; }
          var written = spec.form && spec.form.findings ? selection.interpretation(spec.id, r.key) : "";
          if (written !== "") { held.interpretation = written; }
          return held;
        })
      };
      if (out.length) {
        section.excluded = out.map(function (r) { return { key: r.key, cells: r.cells, reason: r.reason }; });
      }
      if (spec.form) {
        section.view = view ? describeView(spec.form, view.filters || {}, spec.labels)
          .concat(describeSort(spec.form, sort, spec.labels)) : null;
      }
      if (spec.following && spec.following.table in chosen) {
        var of = chosen[spec.following.table];
        section.columns_of = { table: spec.following.table, key: spec.following.files[of] ? of : spec.following.start };
      }
      sections.push(section);
    });
    var held = Object.create(null), read = [];
    specs.forEach(function (spec) { held[spec.id] = true; });
    if (signatures) {
      held[SIGNATURES] = true;
      signatures.rows.forEach(function (row) {
        if (!selection.has(SIGNATURES, row.key)) { return; }
        var saved = selection.tables[SIGNATURES].get(row.key) || {};
        Object.keys(row.results).forEach(function (name) {
          if (name in saved && String(saved[name]) !== row.results[name]) { changed.push({ table: SIGNATURES, key: row.key, column: name, was: String(saved[name]), is: row.results[name] }); }
        });
        read.push({ key: row.key, cells: Object.assign({}, row.results) });
      });
      selection.keys(SIGNATURES).forEach(function (key) {
        if (!signatures.rows.some(function (row) { return row.key === key; })) { missing.push({ table: SIGNATURES, key: key }); }
      });
    }
    var card = [];
    if (risk) {
      held[RISK] = true;
      var of = risk.follows ? chosen[risk.follows] || "" : "";
      selection.keys(RISK).forEach(function (key) {
        if (key !== risk.key || !risk.by[of]) { missing.push({ table: RISK, key: key }); return; }
        var now = risk.by[of].results, was = selection.tables[RISK].get(key) || {};
        Object.keys(now).forEach(function (name) {
          if (name in was && String(was[name]) !== now[name]) { changed.push({ table: RISK, key: key, column: name, was: String(was[name]), is: now[name] }); }
        });
        card.push({ key: key, of: of, cells: Object.assign({}, now) });
      });
    }
    Object.keys(selection.tables).sort().forEach(function (t) {
      if (held[t]) { return; }
      selection.keys(t).forEach(function (key) { missing.push({ table: t, key: key }); });
    });
    Object.keys(selection.excluded).sort().forEach(function (t) {
      if (held[t]) { return; }
      selection.excludedKeys(t).forEach(function (key) { missing.push({ table: t, key: key }); });
    });
    /* The values in force of every filter, once: of the tables the asset
     * table names, whether or not a row of them is included, then of any
     * other table with a row in this report and controls or a starting
     * filter. Without a view of its own a table stands as the report starts
     * it. */
    var filters = [], named = final ? (final.filters || []).slice() : [];
    if (final) {
      sections.forEach(function (section) {
        var spec = specs.filter(function (s) { return s.id === section.table; })[0];
        if (named.indexOf(spec.id) < 0 && spec.form && ((spec.form.controls || []).length || Object.keys((views[spec.id] || {}).filters || spec.default_filters || {}).length)) {
          named.push(spec.id);
        }
      });
    }
    named.forEach(function (id) {
      var spec = specs.filter(function (s) { return s.id === id; })[0], view = views[id];
      if (!spec) { return; }
      var at = view ? view.filters || {} : spec.default_filters || {};
      var order = view && view.sort ? view.sort : spec.default_sort || [];
      filters.push({ table: id, tab: spec.tab, title: spec.title,
                     view: describeView(spec.form, at, spec.labels).concat(describeSort(spec.form, order, spec.labels)),
                     changed: describeChanged(spec.form, at, spec.default_filters || {}, spec.labels, final.filter_off || "{value}"),
                     included: selection.count(id), excluded: selection.excludedKeys(id).length });
    });
    return { choices: choices, sections: sections, signatures: read, risk: card, missing: missing, changed: changed, not_chosen: notChosen, bar: bar ? (bar.said || []).map(String) : [],
             filters: filters, case_interpretation: selection.caseInterpretation.trim() === "" ? "" : selection.caseInterpretation, signed: selection.signedText() };
  }

  /* The tablets of a cell (service_tablets.py) in words: [{id, level, said, title, says}]. The
   * page and the final report write the same. */
  function tabletsOf(cell, tablets, words) {
    var of = Object.create(null);
    ((tablets || {}).tablets || []).forEach(function (t) { of[t.id] = t; });
    return JSON.parse(cell).map(function (t) {
      var known = of[t[0]] || { label: t[0], kind: "", about: "" }, level = t[2];
      var said = level === "none" ? "\u2013" : level === "not asked" ? words.tablet_not_asked : level === "failed" ? words.tablet_failed : t[1];
      return { id: t[0], level: level, says: t[4] || "", said: known.kind === "flag" && level === "strong" ? known.label : known.label + " " + said,
        title: known.label + ": " + (level === "none" ? words.tablet_no_record : said) + (t[3] ? ". " + t[3] : "") + (known.about ? "\n" + known.about : "") };
    });
  }

  /* [was, now] of a cell that no longer reads as it did when the row was included, or
   * null (told_apart of service_tablets.py): of tablets only the words count. */
  function toldApart(was, now) {
    if (was === now) { return null; }
    var a = null, b = null;
    function words(cell) { var of = Object.create(null); JSON.parse(cell).forEach(function (t) { of[t[0]] = t[1] || t[2]; }); return of; }
    if (was.indexOf("[[") === 0 && now.indexOf("[[") === 0) { try { a = words(was); b = words(now); } catch (e) { a = null; } }
    if (!a) { return [was, now]; }
    var names = Object.keys(a).concat(Object.keys(b).filter(function (n) { return !(n in a); })).filter(function (n) { return a[n] !== b[n]; });
    return names.length ? [a, b].map(function (of) { return names.map(function (n) { return n + " " + (n in of ? of[n] : "none"); }).join("; "); }) : null;
  }

  return {
    toNumber: toNumber,
    tabletsOf: tabletsOf,
    naturalCompare: naturalCompare,
    decodeCodes: decodeCodes,
    Column: Column,
    Table: Table,
    wordsInside: wordsInside,
    columnsNeeded: columnsNeeded,
    evaluate: evaluate,
    minimum: minimum,
    anyNumber: anyNumber,
    filterKey: filterKey,
    cellPasses: cellPasses,
    readControls: readControls,
    setControl: setControl,
    filterText: filterText,
    controlText: controlText,
    namedSort: namedSort,
    describeView: describeView,
    breakable: breakable,
    describeSort: describeSort,
    sortRows: sortRows,
    groupOrder: groupOrder,
    counterText: counterText,
    shortCounter: shortCounter,
    startingState: startingState,
    sameState: sameState,
    Selection: Selection,
    chosenKeys: chosenKeys,
    belongsToOther: belongsToOther,
    finalReport: finalReport
  };
});
