/* report_sheet.js
 *
 * The page of the final report: what stands on it and in which order, as a
 * tree of marks and words. final_sheet.py works out the same tree for the
 * printer without a browser; the two are held to each other by
 * tests/test_report_sheet.py, so that both print one page. What the reader
 * writes into the page and takes out of it on the screen is added by
 * report_page.js and is not printed.
 *
 * A node of the tree is a text; or [tag, {attribute: value}, [nodes]]; or
 * {svg: text}, a drawing; or {long: text}, a text of a wide table that may
 * break inside a long word.
 *
 * The software writes no diagnosis: the page prints what the reader typed.
 * No page and no network in the first part: the same file runs under node.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("./report_engine.js"), require("./report_signatures.js"));
  } else {
    root.ReportSheet = factory(root.ReportEngine, root.ReportSignatures);
  }
})(typeof self !== "undefined" ? self : this, function (E, S) {
  "use strict";

  var TIER = "reader_tier";

  function filled(wording, values) {
    Object.keys(values).forEach(function (name) { wording = wording.split("{" + name + "}").join(String(values[name])); });
    return wording;
  }

  /* A number of bases in words: one decimal from a thousand and from a million on. */
  function sizeWords(text) {
    var t = String(text).trim();
    if (!/^[0-9]+$/.test(t)) { return String(text); }
    var n = Number(t), of = n >= 1000000 ? [1000000, "Mb"] : n >= 1000 ? [1000, "kb"] : null;
    if (!of) { return n + " base" + (n === 1 ? "" : "s"); }
    var tenths = Math.floor((n * 10 + of[0] / 2) / of[0]);
    return thousands(Math.floor(tenths / 10)) + (tenths % 10 ? "." + tenths % 10 : "") + " " + of[1];
  }

  function thousands(text) {
    var t = String(text).trim();
    return /^[0-9]+$/.test(t) ? t.replace(/\B(?=([0-9]{3})+(?![0-9]))/g, ",") : String(text);
  }

  /* A cell as its value styles show it. */
  function shownAs(styles, name, cell) {
    var of = (styles || {})[name] || {};
    return Object.prototype.hasOwnProperty.call(of, cell) ? of[cell].shown_as : E.wordsInside(of, cell);
  }

  /* Which tablets of a row are switched on: what the reader chose for the row, else for
   * the part, else the starting set of the table. */
  function keeps(tablets, saved, part, table, key) {
    var start = ((tablets || {}).tablets || []).filter(function (t) { return t.final.indexOf(table) >= 0; }).map(function (t) { return t.id; });
    var own = saved.rows[table + "|" + key] || {}, all = saved.parts[part] || {};
    return function (name) { return name in own ? own[name] : name in all ? all[name] : start.indexOf(name) >= 0; };
  }

  /* What the outside services say, as coloured words: those that are switched on and hold
   * a record, or did not answer. */
  function tabletNodes(cell, tablets, labels, keep) {
    return E.tabletsOf(cell, tablets, labels).reduce(function (out, t) {
      if (t.level === "none" || (keep && !keep(t.id))) { return out; }
      return out.concat(out.length ? [" "] : [], [["span", { "class": "tb tb-" + t.level.replace(/ /g, "-"), "data-tablet": t.id, title: t.title }, [t.said]]]);
    }, []);
  }
  /* The nodes of a cell: its pieces, one whose columns state nothing left out. */
  function cellNodes(pieces, get, styles, isWord, tablets, labels, keep) {
    function value(inside) {
      var colon = inside.indexOf(":"), body = colon < 0 ? inside : inside.slice(0, colon), rest = colon < 0 ? "" : inside.slice(colon + 1), text = null;
      if (body.indexOf("+") >= 0) {
        var numbers = body.split("+").map(function (n) { return E.toNumber(get(n)); });
        if (numbers.some(function (n) { return n === null || isNaN(n); })) { return null; }
        text = String(Math.trunc(numbers.reduce(function (a, b) { return a + b; }, 0)));
      } else {
        body.split("/").some(function (name, n, names) {
          if (name.charAt(0) === '"') { text = name.replace(/"/g, ""); return true; }   /* words of its own, where no column before states anything */
          var cell = get(name.replace(/#+$/, "")), stop = cell ? cell.indexOf(": ") : -1;
          if (cell === null || cell === undefined || isWord(cell) || cell === "" || cell === ".") { return false; }
          /* Why there is nothing: said by the last of several columns only. */
          if (stop >= 0 && isWord(cell.slice(0, stop))) { if (n && n === names.length - 1) { text = cell; } return false; }
          if (/#$/.test(name) && cell.indexOf(":") >= 0) { cell = cell.slice(cell.indexOf(":") + 1); }
          text = shownAs(styles, name, cell);
          return true;
        });
        if (text === null) { return null; }
      }
      if (rest === "length") { return sizeWords(text); }
      if (rest) {
        var cut = rest.indexOf(":");
        return thousands(text) + " " + (text === "1" ? rest.slice(0, cut) : rest.slice(cut + 1));
      }
      return thousands(text).replace(/\b([A-Z][A-Za-z0-9.-]*),(?=[A-Z])/g, "$1, ");   /* names in a list without a space */
    }
    var out = [], told = [];   /* a line that says a piece before it again is left out */
    pieces.forEach(function (piece) {
      if (piece.look === "tablets") {
        var cell = get(piece.text.replace(/[{}]/g, ""));
        if (cell && !isWord(cell) && cell.charAt(0) === "[") { out.push(["div", { "class": "fr-tablets" }, tabletNodes(cell, tablets, labels, keep)]); }
        return;
      }
      /* The comma or dash before the first piece goes; the sign of a value stays. */
      var lost = false, text = (out.length ? piece.text : piece.text.replace(/^[\s,;:\/–-]+/, "")).replace(/\{([^{}]+)\}/g, function (_all, inside) {
        var v = value(inside);
        if (v === null) { lost = true; return ""; }
        return v;
      });
      if (lost) { return; }
      if (piece.look === "line" && told.indexOf(text) >= 0) { return; }
      told.push(text);
      out.push(piece.look === "strong" ? ["b", {}, [text]]
        : piece.look === "gene" ? ["b", {}, [["i", {}, [text]]]]
        : piece.look === "small" ? ["span", { "class": "fr-small" }, [text]]
        : piece.look === "line" ? ["div", { "class": "fr-small" }, [text]] : text);
    });
    return out;
  }

  /* The columns a piece of a cell reads (names_in of final_sheet.py). */
  function namesIn(piece) {
    return (piece.match(/\{[^{}]+\}/g) || []).reduce(function (out, inside) {
      return out.concat(inside.slice(1, -1).split(":")[0].split(/[\/+]/).filter(function (n) { return n.charAt(0) !== '"'; }).map(function (n) { return n.replace(/#+$/, ""); }));
    }, []);
  }

  /* The lists in one, with `between` between them; not after a block, which
   * ends its line by itself. */
  function joined(lists, between) {
    var out = [];
    lists.forEach(function (one) {
      var last = out[out.length - 1], block = Array.isArray(last) && last[0] === "div";
      out = out.concat(out.length && !block ? [between] : [], one);
    });
    return out;
  }

  /* The sources that were consulted for the rows of a part and are not printed, by part
   * (not_printed of final_sheet.py). */
  function notPrinted(told, parts, tablets, word) {
    var names = ((tablets || {}).tablets || []);
    return parts.reduce(function (out, part) {
      var rows = part.kind === "table" ? told[part.id] : null;
      if (!rows) { return out; }
      function listed(wanted) {
        var some = function (id) { return rows.some(function (row) { return row.some(function (r) { return r[0] === id && r[2] && r[1] !== "none"; }); }); };   /* printed for others */
        return names.map(function (t) { return [t.label, rows.filter(function (row) { return row.some(function (r) { return r[0] === t.id && wanted(r[1], r[2]); }); }).length, t.id]; })
          .filter(function (f) { return f[1]; }).map(function (f) { return !some(f[2]) ? f[0] : f[0] + " (" + filled(word("final_tablets_of"), { n: f[1], m: rows.length }) + ")"; }).join(", ");
      }
      var left = listed(function (level, on) { return !on && level !== "not asked" && level !== "failed"; }), without = listed(function (level, on) { return on && level === "none"; });
      if (left || without) { out.push(part.title + ": " + [left, without ? word("tablet_no_record") + ": " + without : ""].filter(Boolean).join("; ")); }
      return out;
    }, []).join(". ");
  }

  /* Before the name of a drawing, where it stands among the parts of the page. */
  var DRAWING = "drawing:";
  var TITLE = 60;         /* the letters of a title a notice names a part by */
  /* Whether a drawing of copy number holds copy numbers (copies_in of final_sheet.py), and whether a
   * drawing holds rearrangements, which it shows without them too (arcs_in). */
  function copiesIn(d) { return !/^<svg[^>]*\sdata-copy-number="none"/.test(d.svg); }
  function arcsIn(d) { return /^<svg[^>]*\sdata-events="[1-9]/.test(d.svg); }
  var BESIDE = 50;        /* percent: drawings up to this size stand side by side */

  /* The size of a drawing in percent of the width of the page: the reader's, or the one it
   * starts with (final.sizes). (size_of of final_sheet.py.) */
  function sizeOf(manifest, own, name) {
    var sizes = (manifest.final || {}).sizes || { least: 100, of: {} };
    return Math.floor(Math.min(100, Math.max(sizes.least, typeof own === "number" ? own : name in sizes.of ? sizes.of[name] : 100)));
  }

  /* The names of `standard` in the order the reader gave them. One that has come
   * since stands behind the one it follows in the standard order; one that is gone
   * is left out. Without a saved order the standard order. */
  function arranged(standard, saved) {
    var out = [];
    (saved || []).forEach(function (name) { if (standard.indexOf(name) >= 0 && out.indexOf(name) < 0) { out.push(name); } });
    standard.forEach(function (name, n) {
      if (out.indexOf(name) >= 0) { return; }
      var before = standard.slice(0, n).filter(function (p) { return out.indexOf(p) >= 0; }).pop();
      out.splice(before === undefined ? 0 : out.indexOf(before) + 1, 0, name);
    });
    return out;
  }

  /* The words of some nodes, in one line. */
  function plain(nodes) {
    function words(node) {
      if (typeof node === "string") { return node; }
      if (!Array.isArray(node)) { return node["long"] || ""; }
      var text = node[2].map(words).join("");
      return ["div", "p", "td", "th", "tr", "dt", "dd"].indexOf(node[0]) >= 0 ? " " + text + " " : text;
    }
    return nodes.map(words).join("").replace(/\s+/g, " ").trim();
  }

  /* Every word of a node that is printed, those of a drawing too (printed_words of final_sheet.py). */
  function printedWords(node) {
    if (typeof node === "string") { return node; }
    if (!Array.isArray(node)) { return "svg" in node ? node.svg.replace(/<title[^>]*>[^<]*<\/title>|<[^>]*>/g, " ") : node["long"]; }
    return (node[1]["class"] || "").split(" ").indexOf("fr-screen") >= 0 ? "" : " " + node[2].map(printedWords).join(" ") + " ";
  }

  /* The words of some nodes as runs, [[text, looks]]: looks holds b, i and s for bold, italic
   * and small, and r for regular words in a bold place. A block begins a line of its own. */
  var LOOKS = "bisr";
  function runsOf(nodes) {
    var out = [], breaks = false;
    function put(text, looks) {
      if (!text) { return; }
      if (breaks && out.length) { text = "\n" + text; }
      breaks = false;
      if (out.length && out[out.length - 1][1] === looks) { out[out.length - 1][0] += text; } else { out.push([text, looks]); }
    }
    function walk(node, looks) {
      if (typeof node === "string" || !Array.isArray(node)) { put(typeof node === "string" ? node : node["long"] || "", looks); return; }
      var block = node[0] === "div" || node[0] === "p", more = node[0] === "b" ? "b" : node[0] === "i" ? "i" : (node[1]["class"] || "").split(" ").indexOf("fr-small") >= 0 ? "s" : node[1]["class"] === "fr-regular" ? "r" : "";
      breaks = breaks || block;
      node[2].forEach(function (child) { walk(child, LOOKS.split("").filter(function (x) { return looks.indexOf(x) >= 0 || x === more; }).join("")); });
      breaks = breaks || block;
    }
    nodes.forEach(function (node) { walk(node, ""); });
    return out;
  }
  /* The nodes of runs: what runsOf reads. */
  function runNodes(runs) {
    return runs.map(function (r) {
      var node = r[0];
      if (r[1].indexOf("r") >= 0) { node = ["span", { "class": "fr-regular" }, [node]]; }
      if (r[1].indexOf("s") >= 0) { node = ["span", { "class": "fr-small" }, [node]]; }
      if (r[1].indexOf("i") >= 0) { node = ["i", {}, [node]]; }
      if (r[1].indexOf("b") >= 0) { node = ["b", {}, [node]]; }
      return node;
    });
  }
  /* The words of runs, for a comparison: without looks, each gap one space. */
  function saidIn(runs) { return runs.map(function (r) { return r[0]; }).join("").replace(/\s+/g, " ").trim(); }

  /* ---- the circle of page 1 (final_sheet.py), 400 units across: the edge the arcs start from */

  var EDGE = 143;
  /* The angle of an end of a rearrangement on the circle, or null: it lies on the other
   * reference, and is placed by its share of the arm. */
  function angleOf(places, layout, chrom, position) {
    if (position === null || isNaN(position) || !Object.prototype.hasOwnProperty.call(layout, chrom) || !Object.prototype.hasOwnProperty.call(places.chroms, chrom)) { return null; }
    var on = places.chroms[chrom][0], other = places.chroms[chrom][1], length = on[0], c0 = on[1][0], c1 = on[1][1], own = other[0], o0 = other[1][0], o1 = other[1][1], there;
    if (position <= o0) { there = position / Math.max(1, o0) * c0; }
    else if (position >= o1) { there = c1 + (position - o1) / Math.max(1, own - o1) * (length - c1); }
    else { there = c0 + (position - o0) / Math.max(1, o1 - o0) * (c1 - c0); }
    return layout[chrom][0] + Math.min(1, there / length) * layout[chrom][1];
  }
  /* The arcs of the rearrangements, in the band between the inner ring and the text in the
   * middle, which ends at `reach`: the longest deepest, each at a depth of its own, none flatter
   * than what can be seen. */
  function arcs(events, reach) {
    var deepest = Math.max(8, EDGE - reach - 5), step = Math.min(5, (deepest - 8) / Math.max(1, events.length - 1)), depth = null;
    function way(e) { var d = e.b - e.a; return d > Math.PI ? d - 2 * Math.PI : d < -Math.PI ? d + 2 * Math.PI : d; }
    return events.slice().sort(function (x, y) { return Math.abs(way(y)) - Math.abs(way(x)); }).map(function (e) {
      var d = way(e), a = e.a, path = [], n, r;
      depth = depth === null ? Math.min(deepest, 16 + Math.abs(d) * 9) : Math.max(8, Math.min(depth - step, 16 + Math.abs(d) * 9));
      if (Math.abs(d) < 0.06) { a = a + d / 2 - 0.03; d = 0.06; }      /* two ends in one place: wide enough to be seen */
      for (n = 0; n <= 40; n++) {
        r = EDGE - depth * Math.pow(Math.max(0, Math.sin(Math.PI * n / 40)), 0.55);
        path.push((200 + r * Math.sin(a + d * n / 40)).toFixed(1) + " " + (200 - r * Math.cos(a + d * n / 40)).toFixed(1));
      }
      return '<g data-arc="' + e.key + '"><path d="M' + path.join("L") + '" fill="none" stroke="' + e.colour + '" stroke-width="2.6"' + (e.hollow ? ' stroke-dasharray="7 3"' : "") + "/>" +
        [a, a + d].map(function (q) { return '<circle cx="' + (200 + EDGE * Math.sin(q)).toFixed(1) + '" cy="' + (200 - EDGE * Math.cos(q)).toFixed(1) + '" r="3.6" fill="' + (e.hollow ? "#FFFFFF" : e.colour) + '" stroke="' + e.colour + '" stroke-width="1.4"/>'; }).join("") + "</g>";
    }).join("");
  }
  /* How the words in the middle fit into the circle: {size: points, width: points, reach: units,
   * fits}. A long diagnosis gets smaller type down to 8 points, then more lines, and the arcs keep to
   * what is left of the band; one that fills the circle comes down to 7. One that is longer still
   * (fits: no) stands under the circle. */
  var NARROW = "iIjlrtf.,;:'|!()[]/- ", WIDE = "mwMW%@", POINTS = 73 / 25.4 * 72 / 400, OPEN_SIZE = 8.5;
  function fitted(text, largest) {
    function wide(word) {
      return Array.from(word).reduce(function (s, c) { return s + (NARROW.indexOf(c) >= 0 ? 0.34 : WIDE.indexOf(c) >= 0 || c >= "\u1100" ? 1 : c !== c.toLowerCase() ? 0.78 : 0.61); }, 0);
    }
    function lines(size, width) {
      var count = 0;
      text.split("\n").forEach(function (line) {
        var room = width;
        count += 1;
        line.split(" ").forEach(function (word) {
          var w = wide(word) * size;
          if (w > room && room < width) { room = width; count += 1; }
          while (w > width) { w -= width - size; count += 1; }                /* a word longer than a line breaks */
          room -= w + wide(" ") * size;
        });
      });
      return count;
    }
    var tries = [[10.5, 104], [10, 104], [9.5, 104], [9, 104], [8.5, 104], [8, 104], [8, 112], [8, 120], [8, 128], [7.5, 128], [7, 128]], i, n, half, radius, width;
    for (i = 0; i < tries.length; i++) {
      if (largest && tries[i][0] > largest) { continue; }
      for (n = 1; n < 40; n++) {
        half = (11 + n * tries[i][0] * 1.25) / 2; radius = tries[i][1] * POINTS;
        width = 2 * Math.sqrt(Math.max(0, radius * radius - half * half)) - wide(" ") * tries[i][0];
        if (width < 70) { break; }
        if (lines(tries[i][0], width) <= n) { return { size: tries[i][0], width: width, reach: tries[i][1], fits: true }; }
      }
    }
    return { size: 8, width: 73 / 25.4 * 72, reach: 104, fits: false };
  }
  function fitStyle(size) { return "font-size:" + size.size + "pt;max-width:" + size.width.toFixed(1) + "pt"; }

  function sheet(manifest, model, said) { return whole(manifest, model, said).page; }

  /* {page, others, notices, withheld, parts, removed, texts, waiting, lost, sources, circle, big, fine, ring} (whole of final_sheet.py; fit too): the tree of the page,
   * what of it can be left out by its name, what of this page the reader left out (said.removed),
   * the original of every text the reader can write over (said.edits), by its name, the edits whose
   * original has changed, the included rows that belong to another choice (others), the edits whose text this page does not have, and the sources that were
   * consulted and are not printed. withheld: the included drawings that are not printed because they have
   * no copy number. fine(words) gives the small print again for the words the page
   * holds by now: the abbreviations that occur in them. circle and big: what stands around the
   * final diagnosis, and whether the large circle is printed; ring(text) gives the drawing around
   * a final diagnosis that reads `text`, and fit(text) its type. `model` is what
   * finalReport() of report_engine.js gives; `said` holds what the reader wrote and drew:
   * {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, order,
   * tablets, removed, edits, looks, circle, big}. */
  function whole(manifest, model, said) {
    var final = manifest.final || {}, signed = model.signed, labels = manifest.labels || {}, words = manifest.words || {}, specs = Object.create(null), of = Object.create(null), choice = Object.create(null);
    manifest.tables.forEach(function (t) { specs[t.id] = t; });
    model.sections.forEach(function (s) { of[s.table] = s; });
    model.choices.forEach(function (c) { choice[c.table] = c; });
    var parts = final.sections || [], cells = final.cells || {}, taken = Object.create(null);

    var asked = said.removed || {}, named = {}, removed = [];
    var edits = said.edits || {}, looks = said.looks || {}, texts = {}, waiting = [];
    /* A node whose words the reader can write over, by its name. */
    function text(name, tag, attributes, inside) {
      texts[name] = runsOf(inside);
      var out = Object.assign({}, attributes, { "data-text": name }), one = Object.prototype.hasOwnProperty.call(edits, name) ? edits[name] : null;
      if (one && saidIn(one.was) !== saidIn(texts[name])) { waiting.push(name); }
      else if (one) {
        out["class"] = (out["class"] || "").split(" ").filter(function (c) { return c && c !== "fr-blank" && c !== "fr-line"; }).concat(["fr-edited"]).join(" ");
        inside = runNodes(one.is);
      }
      return [tag, out, inside];
    }
    /* What the reader typed, with its bold and italic while the words are the same. */
    function typed(name, words_) {
      var runs = Object.prototype.hasOwnProperty.call(looks, name) ? looks[name] : null;
      return runs && runs.map(function (r) { return r[0]; }).join("") === words_ && runs.length ? runNodes(runs) : [words_];
    }
    /* Whether the reader left out the part of this name. `holds`: whether it holds anything. */
    function goes(name, title, holds) {
      named[name] = { title: title, holds: holds !== false };
      var out = asked[name] === "part" || (asked[name] === "empty" && holds === false);
      if (out && removed.indexOf(name) < 0) { removed.push(name); }
      return out;
    }

    function isWord(text) { return Object.prototype.hasOwnProperty.call(words, text); }
    function word(name) { return labels[name] || ""; }
    function take(table, row) { taken[JSON.stringify([table, row.key])] = true; }
    function getter(table, row) {
      var at = Object.create(null);
      specs[table].final_columns.forEach(function (name, i) { at[name] = i; });
      return function (name) { return name === TIER ? String(row.tier || "") : name in at ? row.cells[at[name]] : null; };
    }
    /* A row by the words of its cells. */
    function nameOf(table, row, get) {
      var of_ = cells[table] || {}, which = ["summary", "row"].filter(function (w) { return (of_[w] || []).length; })[0];
      return which ? plain(nodes(table, which, 0, get)) : specs[table].title + ": " + row.key;
    }
    /* Whether the reader left out an included row. */
    function rowGoes(table, row, get) { return goes("row:" + table + "|" + row.key, nameOf(table, row, get)); }
    /* The included rows of a part that the reader did not leave out: [{table, row, get}];
     * with `every` those as well. */
    function rowsOf(part, every) {
      var out = [];
      part.tables.forEach(function (held) {
        ((of[held.table] || {}).rows || []).forEach(function (row) {
          var get = getter(held.table, row);
          if (Object.keys(held.filters).every(function (column) { return E.cellPasses(held.filters[column], get(column) || ""); }) && (every || !rowGoes(held.table, row, get))) {
            out.push({ table: held.table, row: row, get: get });
          }
        });
      });
      return out;
    }
    function nodes(table, which, n, get, keep) {
      var made = cellNodes(cells[table][which][n].pieces, get, (specs[table].form || {}).styles || {}, isWord, manifest.tablets, labels, keep);
      return made.length ? made : [["span", { "class": "fr-small" }, [word("not_given")]]];
    }
    /* The name of an event under the circle; a piece whose words the name holds already is left out. */
    function arcName(pieces, get) {
      var out = [];
      pieces.forEach(function (piece) {
        var one = cellNodes([piece], get, {}, isWord), rest = plain(one).split(/[\s,;:\/–()-]+/).filter(Boolean), there = plain(out);
        if (one.length && !(out.length && rest.every(function (w) { return there.indexOf(w) >= 0; }))) { out = out.concat(out.length ? [", "] : [], one); }
      });
      return out;
    }
    function note(table, row) {
      return row.interpretation ? [["span", { "class": "fr-label" }, [word("interpretation") + ": "]], ["span", { "class": "fr-typed" }, typed(table + "|" + row.key, row.interpretation)]] : null;
    }
    function heading(name, title, under) {
      return ["div", { "class": "fr-heading" }, [text(name + ":title", "h2", {}, [title])].concat(under ? [text(name + ":under", "span", { "class": "fr-under" }, [under])] : [])];
    }
    /* Where printed columns that follow the chosen row are of another row: one sentence, which the reader
     * can neither write over nor leave out. `printed`: whether a column of a table is printed. The summary
     * holds the chosen row as well, so there the sentence names the table (follows_in_summary). */
    function follows(list, printed, label) {
      var out = [];
      list.forEach(function (table, n) {
        var other = (of[table] || {}).columns_of, own, said_;
        if (list.indexOf(table) !== n || !other || !choice[other.table] || choice[other.table].key === other.key || !specs[table].following.columns.some(function (c) { return printed(table, c); })) { return; }
        own = specs[other.table].form.labels;
        said_ = filled(own[label || "follows_printed"] || own.follows_columns, { key: other.key, chosen: choice[other.table].key, title: specs[table].title });
        if (!out.some(function (node) { return node[2][0] === said_; })) { out.push(["p", { "class": "fr-small", "data-follows": table }, [said_]]); }
      });
      return out;
    }
    /* Whether the cells of these parts read a column of a table. */
    function inCells(which) {
      return function (table, column) {
        return which.some(function (w) { return ((cells[table] || {})[w] || []).some(function (c) { return c.pieces.some(function (piece) { return namesIn(piece.text).indexOf(column) >= 0; }); }); });
      };
    }
    function tableOf(x) { return x.table; }
    /* What holds a drawing, at the size of the drawing; small ones stand side by side. */
    function sized(d, name, attributes) {
      var size = sizeOf(manifest, d.size, d.id);
      return Object.assign({ "class": name + (size <= BESIDE ? " fr-beside" : ""), "data-size": String(size) }, size < 100 ? { style: "width: " + size + "%" } : {}, attributes);
    }
    function figure(d, inside) {
      var said = d.said.concat(d.caption ? [d.caption] : []);
      var under = said.map(function (t, i) { return ". " + t.replace(/\.+$/, i === said.length - 1 ? "." : ""); }).join("");
      var held = { "data-drawing-of": d.id };
      var bare = copiesIn(d) ? [] : [["p", { "class": "fr-caption", "data-only-arcs": d.id }, [word("final_only_arcs")]]];
      return ["figure", inside ? sized(d, "fr-drawing", Object.assign(held, { "data-cut": "block:" + DRAWING + d.id })) : Object.assign({ "class": "fr-drawing" }, held), [{ svg: d.svg }].concat(bare, [text("drawing:" + d.id, "figcaption", {}, [["b", {}, [d.title]], under])])];
    }

    var order = said.order || { blocks: [], rows: {} };
    var chosenTablets = said.tablets || { parts: {}, rows: {} }, tabletColumn = (manifest.tablets || {}).column, toldTablets = {};   /* {part: [[[tablet, level, switched on]] of each row]} */
    var blocks = [];   /* [name, node]: the parts and drawings that can be moved, in the standard order */
    var full = {};   /* {name of a block: [its title, whether it holds anything]} */
    /* The groups of lines ([name, [line]]) of a part, as the reader put them. */
    function inOrder(name, groups) {
      var held = {};
      groups.forEach(function (g) { held[g[0]] = g[1]; });
      return arranged(groups.map(function (g) { return g[0]; }), order.rows[name]).reduce(function (a, key) { return a.concat(held[key]); }, []);
    }

    /* The chosen hypothesis, where the reader included it. */
    var copiesPart = parts.filter(function (p) { return p.kind === "karyotype"; })[0] || null, chosen = null, chosenRow = null, copiesTable = null;
    if (copiesPart) {
      copiesTable = copiesPart.tables[0].table;
      chosen = choice[copiesTable] || null;
      chosenRow = rowsOf(copiesPart).filter(function (x) { return chosen && x.row.key === chosen.key; })[0] || null;
    }
    var made = final.copies || { words: {}, circles: {}, blank: null, places: null };
    var told = chosenRow ? made.words[chosen.key] || null : null;

    /* ---- the head */
    var page = [["header", { "class": "fr-head" }, [
      ["div", {}, [text("brand", "div", { "class": "fr-brand" }, [word("final_brand")]), text("title", "h1", {}, [word("final_title")])]],
      ["dl", { "class": "fr-fields" }, (final.field || [{ id: "case", label: word("final_case"), text: manifest["case"] }]).filter(function (f) { return !goes("field:" + f.id, f.label); }).map(function (f) {
        return ["div", { "data-field": f.id, "data-cut": "field:" + f.id }, [text("field:" + f.id + ":label", "dt", {}, [f.label]), text("field:" + f.id, "dd", { "class": f.text ? "" : "fr-blank" }, [f.text || ""])]];
      })]]]];
    [["quality", "fr-quality", "span", "data-figure"], ["always", "fr-always", "p", "data-always"]].forEach(function (of_) {
      var kind = of_[0], stand = (final[kind] || []).filter(function (a) { return a.stays || !goes(kind + ":" + a.id, a.label); });
      if (!stand.length) { return; }
      page.push(["div", { "class": of_[1] }, stand.map(function (a) {
        var at = {};
        at[of_[3]] = a.id;
        if (!a.stays) { at["data-cut"] = kind + ":" + a.id; }
        var inside = kind === "quality" ? [a.label + " ", ["b", {}, [a.text]]] : [["b", {}, [a.label + ": "]], a.text];
        return [of_[2], at, a.stays ? inside : [text(kind + ":" + a.id, "span", {}, inside)]];
      })]);
    });

    /* ---- the circle beside the summary */
    var places = made.places || null, met = [];      /* met: the events with a place, in the order of all that are included */
    var layout = places ? places.layouts[chosenRow && places.with_y.indexOf(chosen.key) >= 0 ? "with" : "without"] : {};
    parts.forEach(function (part) {
      if (part.kind !== "summary" || !places) { return; }
      rowsOf(part, true).forEach(function (x) {
        var ofArc = (final.arcs || {})[x.table], name = x.table + "|" + x.row.key;
        if (!ofArc || met.some(function (m) { return m.name === name; })) { return; }
        var ends = ofArc.ends.map(function (e) { return angleOf(places, layout, x.get(e[0]), E.toNumber(x.get(e[1]))); });
        if (ends.indexOf(null) < 0) { met.push({ name: name, n: met.length, ends: ends, said: arcName(ofArc.name, x.get), out: rowGoes(x.table, x.row, x.get) }); }
      });
    });
    var mode = said.circle || (met.some(function (m) { return !m.out; }) ? "rearrangements" : "copies"), events = [], underCircle = [];
    (mode === "rearrangements" ? met : []).forEach(function (m) {
      if (m.out || goes("arc:" + m.name, plain(m.said))) { return; }
      var colours = final.arc_colours, known = m.n < 2 * colours.length, colour = known ? colours[m.n % colours.length] : "#5B6773", hollow = known ? m.n >= colours.length : true;
      events.push({ key: m.name.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;"), a: m.ends[0], b: m.ends[1], colour: colour, hollow: hollow });
      underCircle.push(["p", { "class": "fr-arc", "data-cut": "arc:" + m.name }, [
        ["span", { "class": "fr-dot", style: "border-color:" + colour + (hollow ? "" : ";background:" + colour) }, []], text("arc:" + m.name, "span", {}, m.said)]]);
    });
    /* Without the copies of the chosen hypothesis the circle holds the rearrangements alone, or is not printed. */
    var coloured = (chosenRow ? made.circles[chosen.key] : null) || null, uncoloured = mode !== "none" && !coloured && !!made.blank;
    var bare = mode === "none" ? null : coloured || (events.length ? made.blank : null) || null, size = fit(signed.diagnosis), caption = [];
    function fit(diagnosis) { return diagnosis ? fitted(diagnosis) : fitted(word("final_diagnosis_open"), OPEN_SIZE); }
    function ringOf(reach) { return bare ? bare.replace("</svg>", arcs(events, reach) + "</svg>") : null; }
    var ring = ringOf(size.reach);
    if (told) {
      caption = [["b", {}, [told.count]], chosen.cards.filter(function (c) { return (final.circle_cards || []).indexOf(c.name) >= 0; })
        .map(function (c) { return " · " + c.label.toLowerCase() + " " + c.text; }).join("")];
    }
    var left = ["div", { "class": "fr-circle" }, [
      ["div", { "class": size.fits ? "fr-ring" : "fr-ring fr-under" }, (ring ? [{ svg: ring }] : []).concat([
        ["div", { "class": "fr-diagnosis" }, [
          text("diagnosis:label", "div", { "class": "fr-label" }, [word("final_diagnosis")]),
          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open", style: ring ? fitStyle(size) : "" }, signed.diagnosis ? typed("diagnosis", signed.diagnosis) : [word("final_diagnosis_open")]]]]])]].concat(underCircle,
      uncoloured && ring ? [["p", { "class": "fr-caption", "data-only-arcs": "page" }, [word("final_only_arcs")]]] : [],
      mode === "none" || !caption.length || goes("caption:circle", plain(caption)) ? [] : [["p", { "class": "fr-caption", "data-cut": "caption:circle" }, [text("caption:circle", "span", {}, caption)]]])];
    /* What a line without a row says: rows are included below, or none is. */
    function noneOf(part) {
      var below = parts.filter(function (p) { return part.below && p.id === part.below; });
      return below.length && rowsOf(below[0]).length ? part.none_met : word("final_none");
    }
    /* Whether the reader left out every row a part held: then it goes with its heading. */
    function emptied(part) { return rowsOf(part, true).length > 0 && !rowsOf(part).length; }
    /* What a line says of what its tool was given (input_notes.py). */
    function inputNote(part) {
      return (part.notes || []).map(function (t) { return ["div", { "class": "fr-small", "data-input-note": part.id }, [t]]; });
    }
    function beside(table) {
      return ((cells[table] || {}).beside || []).map(function (c) {
        return text("beside:" + table, "p", { "class": "fr-small", "data-beside": table }, cellNodes(c.pieces, function () { return null; }, {}, isWord));
      });
    }
    var lines = [], inLines = [];   /* inLines: the tables whose rows a line of the summary names */
    parts.forEach(function (part) {
      if (part.kind !== "summary") { return; }
      var listed = [], apart = false;   /* apart: its rows stand here only, each with its own text */
      rowsOf(part).forEach(function (x) {
        if (copiesPart && x.table === copiesTable) {
          if (told && x.row.key === chosen.key) { listed.push([["b", {}, [told.names]], ", " + told.summary]); }
          return;
        }
        take(x.table, x.row);
        var one = nodes(x.table, "summary", 0, x.get), gap = ((said.gaps || {})[x.table] || {})[x.row.key];
        if (gap) { one.push(["div", { "class": "fr-small", "data-gap-of": x.row.key }, [gap]]); }
        /* A finding that no other part prints keeps what the reader wrote of it. */
        var alone = !parts.some(function (p) { return p.kind !== "summary" && p.tables.some(function (t) { return t.table === x.table; }); });
        apart = apart || alone;
        if (!alone) { listed.push(one); return; }
        listed.push([["div", { "class": "fr-one", "data-table": x.table, "data-key": x.row.key }, [text("cell:" + x.table + "|" + x.row.key + ":summary", "div", {}, one)]]]
          .concat(note(x.table, x.row) ? [["div", { "class": "fr-note", "data-note-of": x.table, "data-key": x.row.key }, note(x.table, x.row)]] : []));
      });
      if (emptied(part) && !listed.length) { return; }
      var nothing = !listed.length && noneOf(part) === word("final_none");
      if ((listed.length || part.empty) && !goes("line:" + part.id, part.title, !nothing)) {
        inLines = inLines.concat(rowsOf(part).map(tableOf));
        lines.push([part.id, [["tr", { "data-part": part.id, "data-cut": "line:" + part.id }, [text("line:" + part.id + ":title", "th", { scope: "row" }, [part.title]),
          apart ? ["td", {}, joined(listed, "; ").concat(inputNote(part))] : text("line:" + part.id, "td", {}, listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)])]]]]);
      }
    });
    var beside_ = [["div", { "class": "fr-summary", "data-cut": "summary:lines" }, [
      heading("summary", word("final_summary")), ["table", {}, [["tbody", { "data-rows": "summary" }, inOrder("summary", lines)]]]].concat(follows(inLines, inCells(["summary"]), "follows_in_summary"))]];
    blocks.push(["summary", ["div", { "class": ring ? "fr-two" : "fr-two fr-no-circle", "data-block": "summary" }, [left].concat(lines.length && !goes("summary:lines", word("final_summary")) ? beside_ : [])]]);

    /* ---- the card of the risk group, where the reader included it */
    parts.forEach(function (part) {
      if (part.kind !== "risk") { return; }
      (model.risk || []).forEach(function (one) {
        var risk = manifest.risk, name = risk.table + "|" + one.key, t = risk.texts, now = risk.by[one.of], title = filled(t.title, { disease: risk.disease });
        if (goes("row:" + name, title)) { return; }
        full[part.id] = [title, true];
        function put(of, tag, attributes, words_) { return text("cell:" + name + ":" + of, tag, attributes, [words_]); }
        function small(of, words_) { return put(of, "p", { "class": "fr-small" }, words_); }
        function lesions(state) { return now.lesions.filter(function (x) { return x.state === state; }); }
        var listed = lesions("found").concat(lesions("not read")), absent = lesions("absent").map(function (x) { return x.words; }).join("; ");
        var inside = [["p", {}, [put("group", "b", {}, now.results.group)].concat(now.double_hit ? [" ", put("double_hit", "b", {}, filled(t.double_hit, { n: String(now.criteria.length) }))] : [], [" ", put("cells", "span", {}, now.results.cells)])]];
        if (now.rule) { inside.push(put("rule", "p", {}, t.rule + ": " + now.rule + ". " + t.reference + ": " + now.reference)); }
        now.added.forEach(function (words_, n) { inside.push(put("added" + n, "p", {}, words_)); });
        inside.push(listed.length ? ["table", { "class": "fr-table" }, [
          ["thead", {}, [["tr", {}, ["lesion", "read_as", "evidence"].map(function (h) { return put("head_" + h, "th", { scope: "col" }, t[h]); })]]],
          ["tbody", {}, listed.map(function (x) { return ["tr", { "data-lesion": x.lesion }, [put(x.lesion + ":words", "td", {}, x.words), put(x.lesion + ":state", "td", {}, t[x.state === "found" ? "found" : "unread"]), put(x.lesion + ":said", "td", {}, x.said)]]; })]]]
          : put("none", "p", {}, t.none_found));
        if (absent) { inside.push(small("absent", t.absent.charAt(0).toUpperCase() + t.absent.slice(1) + ": " + absent + ".")); }
        [risk.legend, risk.material + " " + risk.time_point].concat(risk.always, now.read_under ? [now.read_under] : []).forEach(function (words_, n) { inside.push(small("note" + n, words_)); });
        blocks.push([part.id, ["section", { "class": "fr-part", "data-part": part.id, "data-block": part.id }, [heading("block:" + part.id, title), ["div", { "class": "fr-risk", "data-cut": "row:" + name }, inside]]]]);
      });
    });

    /* ---- copy number: the strip, the karyotype, the genes */
    /* a drawing of copy number that has none is not printed, unless it shows rearrangements too */
    var drawings = (said.drawings || []).filter(function (d) { return copiesIn(d) || arcsIn(d); }), bareOnes = (said.drawings || []).filter(function (d) { return !copiesIn(d); });
    var strip = drawings.filter(function (d) { return d.id === "genome"; })[0] || null;
    var movedOut = !!strip && (!copiesPart || order.blocks.indexOf(DRAWING + "genome") >= 0);   /* moved out of the part */
    if (copiesPart) {
      var shown = strip && !movedOut ? !goes("block:" + DRAWING + "genome", strip.title) : false;
      var body = shown ? [figure(strip, true)] : [], wordsOf = [];
      if (told) {
        take(chosenRow.table, chosenRow.row);
        wordsOf = goes("copies:changes", told.head) ? [] : [["p", { "data-cut": "copies:changes" }, [text("copies:changes", "span", {}, [["b", {}, [told.head + ": " + told.changes + "."]]].concat(
          told.parent ? [" " + told.parent.charAt(0).toUpperCase() + told.parent.slice(1) + "."] : []))]]];
      }
      parts.forEach(function (part) {
        if (part.kind !== "drivers") { return; }
        var by = [], written = [];
        rowsOf(part).forEach(function (x) {
          take(x.table, x.row);
          var reading = x.get("reading"), state = x.get("state"), held = by.filter(function (b) { return b.reading === reading && b.state === state; })[0];
          if (!held) { held = { reading: reading, state: state, genes: [] }; by.push(held); }
          var gene = nodes(x.table, "row", 0, x.get);
          held.genes.push([["span", { "class": "fr-gene", "data-table": x.table, "data-key": x.row.key }, [text("cell:" + x.table + "|" + x.row.key, "span", {}, gene)]]]);
          if (note(x.table, x.row)) { written.push(["div", { "class": "fr-note", "data-note-of": x.table, "data-key": x.row.key }, gene.concat([" "], note(x.table, x.row))]); }
        });
        by.forEach(function (b) {
          var name = "copies:" + b.reading + "|" + b.state;
          if (goes(name, (b.state === "loss" ? "▼" : "▲") + " " + b.reading)) { return; }
          wordsOf.push(["p", { "class": "fr-driver fr-" + (b.state === "loss" ? "loss" : "gain"), "data-cut": name },
            [text(name, "b", {}, [(b.state === "loss" ? "▼" : "▲") + " " + b.reading + ": "])].concat(joined(b.genes, ", "))]);
        });
        wordsOf = wordsOf.concat(written);
      });
      var right = told ? nodes(chosenRow.table, "row", 0, chosenRow.get) : [];
      if (right.length) { right = goes("copies:iscn", plain(right)) ? [] : [text("copies:iscn", "div", {}, right)]; }
      if (told && note(chosenRow.table, chosenRow.row)) { right.push(["div", { "class": "fr-note" }, note(chosenRow.table, chosenRow.row)]); }
      full[copiesPart.id] = [word("final_copies"), !!told || !!strip || parts.some(function (p) { return p.kind === "drivers" && rowsOf(p).length; })];
      var same = !!chosen && chosen.key === chosen.start, own = chosen ? specs[chosen.table].form.labels : {};
      var under = chosen ? own.chosen + ": " + chosen.key + " (" + (same ? own.chosen_start : filled(own.chosen_other, { start: chosen.start })) + ")" : "";
      blocks.push([copiesPart.id, ["section", { "class": "fr-part", "data-part": copiesPart.id, "data-block": copiesPart.id }, [heading("block:" + copiesPart.id, word("final_copies"), under)].concat(body, wordsOf.length || right.length ? [
        ["div", { "class": "fr-karyotype" }, [["div", { "class": "fr-words" }, wordsOf], ["div", Object.assign({ "class": "fr-iscn" }, right.length ? { "data-cut": "copies:iscn" } : {}), right]]]] : [])]]);
    }

    /* ---- the tables of the findings */
    /* The lines of a part in the reader's order, under the heading of their group. */
    function grouped(part, columns, lines, met) {
      var groups = cells[part.tables[0].table].group || [];
      if (!groups.length) { return inOrder(part.id, lines); }
      return groups.reduce(function (out, group, n) {
        var mine = inOrder(part.id, lines.filter(function (l) { return met[l[0]] === n; }));
        return mine.length ? out.concat([["tr", { "class": "fr-group" }, [text("group:" + part.id + ":" + group.heading, "th", { colspan: String(columns), scope: "colgroup", title: group.about }, [group.heading])]]], mine) : out;
      }, []);
    }
    function lineOf(table, row, width, drawn, below) {
      var out = [["tr", { "data-table": table, "data-key": row.key }, drawn]].concat(below || []);
      if (note(table, row)) { out.push(["tr", { "class": "fr-note", "data-note-of": table, "data-key": row.key }, [["td", { colspan: String(width) }, note(table, row)]]]); }
      return out;
    }
    parts.forEach(function (part) {
      if (part.kind !== "table") { return; }
      var listed = rowsOf(part), held = [];
      if (!listed.length && (!part.empty || emptied(part))) { return; }
      full[part.id] = [part.title, listed.length > 0];
      if (listed.length) {
        var columns = cells[part.tables[0].table].row, rows = [], metGroup = {};
        listed.forEach(function (x) {
          take(x.table, x.row);
          /* the first group whose condition the row meets, else the last */
          var groups = cells[x.table].group || [], met = groups.findIndex(function (g) { return Object.keys(g.filters).every(function (c) { return E.cellPasses(g.filters[c], x.get(c) || ""); }); });
          metGroup[x.table + "|" + x.row.key] = met < 0 ? groups.length - 1 : met;
          var keep = keeps(manifest.tablets, chosenTablets, part.id, x.table, x.row.key), cell = tabletColumn ? x.get(tabletColumn) : null;
          if (cell && !isWord(cell) && cell.charAt(0) === "[") {
            (toldTablets[part.id] = toldTablets[part.id] || []).push(E.tabletsOf(cell, manifest.tablets, labels).map(function (t) { return [t.id, t.level, keep(t.id)]; }));
          }
          rows.push([x.table + "|" + x.row.key, lineOf(x.table, x.row, columns.length, columns.map(function (c, n) { return text("cell:" + x.table + "|" + x.row.key + ":" + c.heading, "td", {}, nodes(x.table, "row", n, x.get)); }),
            (cells[x.table].under || []).map(function (c, n) {
              var inside = nodes(x.table, "under", n, x.get, keep), bare = inside.length === 1 && inside[0][1]["class"] === "fr-tablets" && !inside[0][2].length;
              return ["tr", { "class": bare ? "fr-below fr-bare" : "fr-below", "data-under-of": x.table, "data-key": x.row.key, title: c.about }, [["td", { colspan: String(columns.length) }, inside]]];
            }))]);
        });
        held = [["table", { "class": "fr-table" }, [
          ["thead", {}, [["tr", {}, columns.map(function (c) { return text("head:" + part.id + ":" + c.heading, "th", { scope: "col", title: c.about }, [c.heading]); })]]],
          ["tbody", { "data-rows": part.id }, grouped(part, columns.length, rows, metGroup)]]]].concat(follows(listed.map(tableOf), inCells(["row", "under"])));
        // what must be read with the rows of one of its tables
        listed.map(tableOf).filter(function (t, n, all) { return all.indexOf(t) === n; }).forEach(function (t) { held = held.concat(beside(t)); });
      }
      blocks.push([part.id, ["section", { "class": "fr-part", "data-part": part.id, "data-block": part.id }, [heading("block:" + part.id, part.title, (final.under || {})[part.id])]
        .concat(held.length ? held : [text("block:" + part.id + ":none", "p", { "class": "fr-small" }, [word("final_none_included")])])]]);
    });

    /* ---- the included signatures of the methylation tool */
    var sigs = S.of(manifest) || { rows: [] };
    parts.forEach(function (part) {
      if (part.kind !== "signatures") { return; }
      var own = (model.signatures || []).map(function (one) { return S.rowOf(manifest, one.key); }).filter(function (row) { return !goes("row:" + S.TABLE + "|" + row.key, row.title); });
      if (!own.length) { return; }
      var w = sigs.words, heads = ["signature", "reading", "score", "cutoffs", "meaning"], lines = [];
      full[part.id] = [part.title, true];
      function small(words_) { return ["span", { "class": "fr-small" }, [words_]]; }
      /* A field of a signature (resolved of report_signatures.js). */
      function put(f, tag, attributes) {
        var inside = f.original ? [f.original] : [];
        if (Object.prototype.hasOwnProperty.call(edits, f.name) && !f.edited && !f.waiting) {      /* a cutoff that is no number */
          texts[f.name] = runsOf(inside);
          return [tag || "span", Object.assign({}, attributes, { "data-text": f.name }), inside];
        }
        return text(f.name, tag || "span", attributes || {}, inside);
      }
      function around(wording, f) {
        var at = wording.indexOf("{value}");
        return [wording.slice(0, at), put(f), wording.slice(at + 7)].filter(function (t) { return t !== ""; });
      }
      function cutoffs(r, limit) {
        var age = r.about ? [small(r.about + ": ")] : [];
        var said = limit ? [["div", {}, age.concat(around(w.sig_at_least, r.high))]] : [["div", {}, age.concat(around(w.sig_low, r.low))], ["div", {}, age.concat(around(w.sig_high, r.high))]];
        return said.concat(r.mine ? [["div", { "class": "fr-small" }, [w.sig_reader_cutoff + " " + (r.tools ? filled(w.sig_tools, { cutoffs: r.tools }) : w.sig_tools_none)]]] : []);
      }
      own.forEach(function (row) {
        var one = S.resolved(row, edits, w), basis = [];
        var shown = one.readings.map(function (r) { return ["div", {}, [put(r.word, "span", { "class": "sig sig-" + S.lookOf(sigs, r) })].concat(r.about ? [small(" " + r.about)] : [])]; });
        var cuts = one.readings.reduce(function (a, r) { return r.cut ? a.concat(cutoffs(r, one.limit)) : a; }, []);
        var says = one.meanings.map(function (m) { return ["div", {}, (one.meanings.length > 1 ? [small(m.word + ": ")] : []).concat([put(m.field)])]; });
        one.readings.forEach(function (r) { if (r.cut && !r.mine && r.basis && basis.indexOf(r.basis) < 0) { basis.push(r.basis); } });
        one.of_word.forEach(function (f) { if (f.runs.length) { shown.push(["div", { "class": "fr-small", "data-of-word": row.key }, [put(f)]]); } });
        var under = (one.limits.runs.length ? [["div", {}, [["span", { "class": "fr-label" }, [w.sig_head_limits + ": "]], put(one.limits)]]] : [])
          .concat(one.lines.concat([one.note]).filter(function (f) { return f.runs.length; }).map(function (f) { return ["div", {}, [put(f)]]; }),
            basis.map(function (t) { return ["div", {}, [filled(w.sig_cutoffs_of, { basis: t })]]; }),
            one.source.runs.length ? [["div", {}, [["span", { "class": "fr-label" }, [w.sig_head_source + ": "]], put(one.source)]]] : []);
        lines.push([S.TABLE + "|" + row.key, [
          ["tr", { "data-table": S.TABLE, "data-key": row.key }, [["td", {}, [put(one.title, "b")]], ["td", {}, shown], ["td", {}, [put(one.score), ["div", { "class": "fr-small" }, [put(one.place)]]]],
            ["td", {}, cuts.length ? cuts : [small(w.sig_no_reading)]], ["td", {}, says]]]]
          .concat(under.length ? [["tr", { "class": "fr-below", "data-under-of": S.TABLE, "data-key": row.key }, [["td", { colspan: String(heads.length), "class": "fr-small" }, under]]]] : [])]);
      });
      blocks.push([part.id, ["section", { "class": "fr-part", "data-part": part.id, "data-block": part.id }, [
        heading("block:" + part.id, part.title, sigs.research),
        ["table", { "class": "fr-table fr-signatures" }, [
          ["thead", {}, [["tr", {}, heads.map(function (h) { return text("head:" + part.id + ":" + h, "th", { scope: "col" }, [w["sig_head_" + h]]); })]]],
          ["tbody", { "data-rows": part.id }, inOrder(part.id, lines)]]]]]]);
    });

    /* ---- the included rows no part names, with the columns of their table */
    var rest = [];
    model.sections.forEach(function (section) {
      var rows = section.rows.filter(function (r) { return !taken[JSON.stringify([section.table, r.key])] && !rowGoes(section.table, r, getter(section.table, r)); }), drawn = [];
      if (!rows.length) { return; }
      rows.forEach(function (row) {
        drawn.push([section.table + "|" + row.key, lineOf(section.table, row, section.columns.length, row.cells.map(function (c, n) { return text("cell:" + section.table + "|" + row.key + ":" + section.columns[n].name, "td", {}, [{ "long": shownAs((specs[section.table].form || {}).styles, section.columns[n].name, c) }]); }))]);
      });
      rest = rest.concat([text("title:" + section.table, "h3", {}, [section.title])], beside(section.table), [["table", { "class": "fr-table fr-wide" }, [
        ["thead", {}, [["tr", {}, section.columns.map(function (c) { return text("head:" + section.table + ":" + c.name, "th", { scope: "col" }, [{ "long": c.label.replace(/_/g, " ") }]); })]]],
        ["tbody", { "data-rows": section.table }, inOrder(section.table, drawn)]]]], follows([section.table], function (_table, column) { return section.columns.some(function (c) { return c.name === column; }); }));
    });
    if (rest.length) { full.other = [word("final_other"), true]; blocks.push(["other", ["section", { "class": "fr-part", "data-part": "other", "data-block": "other" }, [heading("block:other", word("final_other"))].concat(rest)]]); }

    /* ---- the drawings, what the reader made of the case, the foot */
    var big = typeof said.big === "boolean" ? said.big : !events.length;
    var names = blocks.map(function (b) { return b[0]; }), below = {};   /* the drawings under the last part that names their kind */
    names.forEach(function (n) { below[n] = []; });
    drawings.forEach(function (d) {
      if ((d.id === "genome" && !movedOut) || (d.id === "circle" && !big)) { return; }
      var homes = parts.filter(function (p) { return names.indexOf(p.id) >= 0 && (p.drawings || []).some(function (k) { return d.id === k || (/[:|]$/.test(k) && d.id.indexOf(k) === 0); }); })
        .map(function (p) { return names.indexOf(p.id); });
      var home = names[homes.length ? Math.max.apply(null, homes) : names.length - 1];
      full[DRAWING + d.id] = [d.title, true];
      below[home].push([DRAWING + d.id, ["section", sized(d, "fr-part fr-picture", { "data-part": "drawings", "data-block": DRAWING + d.id }), [figure(d)]]]);
    });
    blocks = blocks.reduce(function (a, b) { return a.concat([b], below[b[0]]); }, []);
    full.interpretation = [word("case_interpretation"), true];   /* an empty one is not printed, and stands on the screen to be written into */
    blocks.push(["interpretation", ["section", { "class": model.case_interpretation ? "fr-part" : "fr-part fr-screen", "data-part": "interpretation", "data-block": "interpretation" }, [
      heading("block:interpretation", word("case_interpretation")),
      ["p", { id: "case-interpretation", "class": model.case_interpretation ? "fr-said" : "fr-said fr-open" }, model.case_interpretation ? typed("case", model.case_interpretation) : [word("final_no_interpretation")]]]]]);
    var node = {};
    blocks.forEach(function (b) { node[b[0]] = b[1]; });
    arranged(blocks.map(function (b) { return b[0]; }), order.blocks).forEach(function (name) { if (!full[name] || !goes("block:" + name, full[name][0], full[name][1])) { page.push(node[name]); } });
    function lineFor(name) {
      var words_ = signed[name];
      return ["span", { "class": "fr-signed", "data-cut": "foot:" + name }, [text("foot:" + name, "b", {}, [word("final_" + name) + ": "]), ["span", { id: "final-" + name, "class": words_ ? "" : "fr-line" }, typed(name, words_)]]];
    }
    page.push(["footer", { "class": "fr-foot" }, [["div", {}, ["reviewer", "date"].filter(function (n) { return !goes("foot:" + n, word("final_" + n)); }).map(lineFor)], ["b", {}, [word("final_no_diagnosis")]]]]);
    /* The small print: the abbreviations that occur in the words of the page. */
    function fine(onPage) {
      var held = (final.abbreviations || []).filter(function (a) { return a.words.some(function (w) { return new RegExp("(^|[^A-Za-z0-9])" + w + "(?![A-Za-z0-9])").test(onPage); }); });
      if (!held.length || goes("fine:abbreviations", word("final_abbreviations_title"))) { return []; }
      held = held.filter(function (a) { return !goes("abbr:" + a.id, a.id); }).map(function (a) {
        return [["span", { "data-abbreviation": a.id, "data-cut": "abbr:" + a.id }, [text("abbr:" + a.id, "span", {}, [a.id + ", " + a.meaning])]]];
      });
      return held.length ? [["div", { "class": "fr-fine" }, [["p", { "data-cut": "fine:abbreviations" }, [text("fine:abbreviations", "b", {}, [word("final_abbreviations_title") + ": "])].concat(joined(held, "; "), ["."])]]]] : [];
    }
    page = page.concat(fine(printedWords(["div", {}, page])));

    /* ---- what the page does not say */
    var stands = Object.create(null), there = Object.create(null);   /* {name of a text: the titles of what it stands in}, and what is on the page */
    (function walk(node, within) {
      if (!Array.isArray(node)) { return; }
      var at = node[1], block = at["data-block"], table = at["data-table"] || at["data-under-of"] || at["data-note-of"];
      var name = block ? "block:" + block : at["data-cut"] || (table && "data-key" in at ? "row:" + table + "|" + at["data-key"] : "");
      var title = block === "summary" ? word("final_summary") : (Object.prototype.hasOwnProperty.call(named, name) ? named[name] : {}).title;
      if (at["data-cut"]) { there[at["data-cut"]] = true; }
      if (at["data-drawing-of"]) { there[DRAWING + at["data-drawing-of"]] = true; }
      if (title && within.indexOf(title) < 0) { within = within.concat([title]); }
      if ("data-text" in at && !(at["data-text"] in stands)) { stands[at["data-text"]] = within; }
      node[2].forEach(function (child) { walk(child, within); });
    }(["div", {}, page], []));
    waiting = waiting.filter(function (name, n) { return waiting.indexOf(name) === n && name in stands; });
    var notices = waiting.map(function (name) {
      var titles = stands[name].slice(0, 1).concat(stands[name].slice(1).slice(-1)).map(function (t) { var held = Array.from(t); return held.length <= TITLE ? t : held.slice(0, TITLE).join("").replace(/\s+$/, "") + "…"; });
      return { kind: "waits", name: name, part: titles.join(": ") || word("final_page_head"), said: filled(word("final_edit_waits"), { text: saidIn(edits[name].is), was: saidIn(edits[name].was), now: saidIn(texts[name]) }) };
    });
    if (uncoloured) {
      notices.push({ kind: "circle", name: "", part: "", said: filled(word(ring ? "final_circle_arcs" : "final_circle_out"), { why: word(chosen && !chosenRow ? "final_why_karyotype" : "final_why_no_copies") }) });
    }
    var withheld = [];
    bareOnes.forEach(function (d) {
      if (asked["block:" + DRAWING + d.id] === "part" || (d.id === "circle" && !big)) { return; }   /* the reader left it out */
      if (!arcsIn(d)) { withheld.push(d.id); }
      notices.push({ kind: "drawing", name: d.id, part: "", said: filled(word(arcsIn(d) ? "final_drawing_arcs" : "final_drawing_out"), { title: d.title, why: word("final_why_no_copies") }) });
    });
    var lacking = copiesPart ? [["final_no_strip", there[DRAWING + "genome"] || withheld.indexOf("genome") >= 0], ["final_no_karyotype", there["copies:changes"] || there["copies:iscn"]]].filter(function (l) { return !l[1]; }).map(function (l) { return word(l[0]); }) : [];
    if (lacking.length) { notices.push({ kind: "lacking", name: "", part: "", said: (lacking.length === 2 && word("final_no_strip_karyotype")) || lacking.join(" ") }); }
    if (chosen && chosen.key !== chosen.start && specs[chosen.table].form.labels.rerun) {
      notices.push({ kind: "rerun", name: "", part: "", said: filled(specs[chosen.table].form.labels.rerun, { key: chosen.key }) });
    }
    /* the edits of a signature that stands on its tab only are not lost */
    var elsewhere = Object.keys(edits).filter(function (name) { return !(name in texts) && sigs.rows.some(function (r) { return name.indexOf(S.nameOf(r.key, "")) === 0; }); });
    /* the included rows that belong to another choice: the page says nothing of them */
    var others = model.not_chosen.filter(function (n) { return !n.excluded; }).map(function (n) {
      return { table: n.table, key: n.key, of: n.of, belongs: n.belongs, name: nameOf(n.table, n, getter(n.table, n)) };
    });
    return { page: ["article", { "class": "fr" }, page], others: others, notices: notices, elsewhere: elsewhere, sources: notPrinted(toldTablets, parts, manifest.tablets, word), circle: mode, withheld: withheld, big: big, fine: fine,
             ring: function (diagnosis) { return ringOf(fit(diagnosis).reach); }, fit: fit, parts: named, removed: removed, texts: texts, waiting: waiting.slice(),
             lost: Object.keys(edits).filter(function (name) { return !(name in texts) && elsewhere.indexOf(name) < 0 && !removed.some(function (r) { return name.indexOf(r) === 0 || (r.indexOf("row:") === 0 && name.indexOf(r.slice(4)) >= 0); }); }) };
  }

  /* What is said outside the page of the included rows that belong to another choice (`others` of
   * whole): [{of, said, list, rows}], one for each table on which a row is chosen. The word for
   * the choice is the label choice_word of that table (said_of_others of final_sheet.py). */
  function saidOfOthers(manifest, others) {
    var general = manifest.labels || {}, specs = Object.create(null), out = [];
    manifest.tables.forEach(function (t) { specs[t.id] = t; });
    others.forEach(function (n) { if (!out.some(function (o) { return o.of === n.of; })) { out.push({ of: n.of }); } });
    out.forEach(function (o) {
      var choice = specs[o.of].form.labels.choice_word;
      o.rows = others.filter(function (n) { return n.of === o.of; });
      o.said = filled(o.rows.length === 1 ? general.final_others_one : general.final_others_many, { n: String(o.rows.length), choice: choice });
      o.list = o.rows.map(function (n) { return filled(general.final_others_row, { name: n.name, choice: choice, belongs: n.belongs, title: specs[n.table].title }); });
    });
    return out;
  }

  /* ---------------------------------------------------- the tree, on the page */

  function build(node, document) {
    if (typeof node === "string") { return document.createTextNode(node); }
    if (!Array.isArray(node)) {
      var part = document.createDocumentFragment();
      if ("svg" in node) {
        var holder = document.createElement("div");
        holder.innerHTML = node.svg;
        while (holder.firstChild) { part.appendChild(holder.firstChild); }
        return part;
      }
      var pieces = E.breakable(node["long"]);
      pieces.forEach(function (piece, n) {
        if (n && !/\s$/.test(pieces[n - 1]) && !/^\s/.test(piece)) { part.appendChild(document.createElement("wbr")); }
        part.appendChild(document.createTextNode(piece));
      });
      return part;
    }
    var made = document.createElement(node[0]);
    Object.keys(node[1]).forEach(function (name) { if (node[1][name] !== "") { made.setAttribute(name, node[1][name]); } });
    node[2].forEach(function (child) { made.appendChild(build(child, document)); });
    return made;
  }

  return { sheet: sheet, whole: whole, saidOfOthers: saidOfOthers, plain: plain, runNodes: runNodes, saidIn: saidIn, arranged: arranged, keeps: keeps, fitted: fitted, fitStyle: fitStyle, sizeOf: sizeOf, BESIDE: BESIDE, build: build, cellNodes: cellNodes };
});
