/* report_signatures.js
 *
 * A signature of the methylation tool as the tab and the final report show it, with what
 * the reader wrote over it: the same as resolved() of signature_rows.py, which holds the
 * rules. Both read the entry signature_rows.py put into the manifest and the edits of
 * the selection (sig:KEY:FIELD); tests/test_report_signatures.py holds the two to each other.
 */
(function (root) {
  "use strict";

  var TABLE = "tool_signatures", PREFIX = "sig:", NONE = "none", NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)$/;

  function filled(wording, values) {
    Object.keys(values).forEach(function (name) { wording = wording.split("{" + name + "}").join(String(values[name])); });
    return wording;
  }
  function gaps(text) { return String(text).replace(/\s+/g, " ").trim(); }
  function saidIn(runs) { return gaps(runs.map(function (r) { return r[0]; }).join("")); }

  /* The number a reader wrote, or null (number of signature_rows.py). */
  function number(text) {
    var t = String(text).replace(/\s+/g, "").replace(/−/g, "-").replace(/,/g, ".");
    return NUMBER.test(t) ? Number(t) : null;
  }
  function atOf(score, low, high, limit) {
    if (limit) { return score >= high ? "above" : "below"; }
    return score > high ? "above" : score < low ? "below" : "between";
  }
  function cutText(words, low, high, limit) {
    return limit ? filled(words.sig_at_least, { value: high }) : filled(words.sig_low, { value: low }) + ", " + filled(words.sig_high, { value: high });
  }
  function nameOf(key, field) { return PREFIX + key + ":" + field; }
  function first(list, test) { return list.filter(test)[0] || null; }

  function resolved(row, edits, words) {
    function field(name, original) {
      var full = nameOf(row.key, name), held = edits[full], fits = Boolean(held) && saidIn(held.was) === gaps(original);
      return { name: full, original: original, runs: fits ? held.is : original ? [[original, ""]] : [], edited: fits, waiting: Boolean(held) && !fits };
    }
    var out = { key: row.key, state: row.state, title: field("title", row.title), place: field("place", row.place), limits: field("limits", row.limits), source: field("source", row.source),
                note: field("note", row.note), score: field("score", row.said), readings: [], meanings: [], limit: row.limit, own_cutoff: false };
    row.readings.forEach(function (r) {
      var tail = r.group ? ":" + r.group : "", word = r.word, value = {}, low = field("low" + tail, r.low || ""), high = field("high" + tail, r.high || "");
      [["low", low], ["high", high]].forEach(function (one) {
        var f = one[1], own = f.edited ? number(saidIn(f.runs)) : null;
        if (f.edited && own === null) { f.runs = f.original ? [[f.original, ""]] : []; f.edited = false; }      /* a cutoff that is no number is none */
        value[one[0]] = own !== null ? own : r[one[0]] === null ? null : Number(r[one[0]]);
      });
      var mine = low.edited || high.edited, found = first(row.words, function (w) { return w.word === word; }), at = found ? found.at : NONE, whole = value.high !== null && (row.limit || value.low !== null);
      if (mine && whole && row.score !== null) {
        at = atOf(row.score, value.low, value.high, row.limit);
        found = first(row.words, function (w) { return w.at === at; });
        word = found ? found.word : word;
      }
      var shown = field("word" + tail, word), said = saidIn(shown.runs);
      function same(w) { return w.word.toLowerCase() === said.toLowerCase(); }
      if (shown.edited) { found = first(row.words, same); at = found ? found.at : NONE; }
      out.own_cutoff = out.own_cutoff || mine;
      out.readings.push({ group: r.group, about: r.about, word: shown, at: at, low: low, high: high, cut: whole ? [value.low, value.high] : null, basis: r.basis, mine: mine,
                          tools: r.high !== null ? cutText(words, r.low, r.high, row.limit) : "" });
      if (said && !out.meanings.some(same)) {
        found = first(row.words, same);
        out.meanings.push({ word: said, about: r.about, field: field("meaning:" + said.toLowerCase(), (found && found.meaning) || words.sig_no_meaning) });
      }
    });
    var apart = {};
    out.readings.forEach(function (r) { apart[saidIn(r.word.runs).toLowerCase()] = 1; });
    function each(kind) { return row[kind].map(function (said, n) { return field(kind + ":" + n, said); }); }
    out.lines = each("cautions");
    if (Object.keys(apart).length > 1) { out.lines.push(field("differ", words.sig_differ)); }
    out.of_word = each("says");       /* stands beside the word wherever the word stands */
    return out;
  }
  function lookOf(entry, reading) {
    var said = saidIn(reading.word.runs).toLowerCase();
    return Object.prototype.hasOwnProperty.call(entry.looks, said) ? entry.looks[said] : { above: "high", below: "low", between: "indeterminate" }[reading.at] || NONE;
  }

  /* The signatures of a report: {rows, words, none}, or null. */
  function of(manifest) { return (manifest.tool_pictures || {}).signatures || null; }
  function rowOf(manifest, key) { return first((of(manifest) || { rows: [] }).rows, function (r) { return r.key === key; }); }

  /* An edit of a word chosen by hand stands when a cutoff changes: what it was written over is
   * the word of now. `edits` are those of the selection, as they were before the change. */
  function wordStands(row, before, edits, words) {
    var was = resolved(row, before, words), bare = {};
    Object.keys(edits).forEach(function (n) { bare[n] = edits[n]; });
    was.readings.forEach(function (r) { if (r.word.edited) { delete bare[r.word.name]; } });
    var now = resolved(row, bare, words);
    was.readings.forEach(function (r, n) { if (r.word.edited && edits[r.word.name]) { edits[r.word.name] = { was: now.readings[n].word.runs, is: edits[r.word.name].is }; } });
  }

  /* The signature and the field an edit is of: {key, field}, or null. */
  function partOf(manifest, name) {
    var row = first((of(manifest) || { rows: [] }).rows, function (r) { return name.indexOf(nameOf(r.key, "")) === 0; });
    return row ? { row: row, field: name.slice(nameOf(row.key, "").length) } : null;
  }
  /* After the reader changed the text `name`: one that is no number is no cutoff, and a lower one
   * that lies above the higher is none; a word chosen by hand stands. Gives whether the page is to be drawn again:
   * the word, the cutoffs and the meaning hang together. */
  function settle(manifest, name, before, selection) {
    var part = partOf(manifest, name), words = (of(manifest) || {}).words, one = selection.edits[name];
    if (!part || !/^(word|low|high)(:|$)/.test(part.field)) { return false; }
    if (!/^word/.test(part.field)) {
      if (one && number(saidIn(one.is)) === null) { selection.dropEdit(name); }
      if (resolved(part.row, selection.edits, words).readings.some(function (r) { return r.cut && r.cut[0] !== null && r.cut[0] > r.cut[1]; })) {
        if (before[name]) { selection.edits[name] = before[name]; } else { selection.dropEdit(name); }
        window.alert(words.sig_cut_order);
      }
      wordStands(part.row, before, selection.edits, words);
    }
    return true;
  }

  /* ------------------------------------------------------------ on the tab */

  var BAND = { high: "#f5cdc9", low: "#cfe0f3", indeterminate: "#fff0bd", average: "#e6eaee", none: "#e6eaee" }, INK = "#17212b";
  function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;"); }
  /* A reading on its scale: the bands of the cutoffs, the sample at its score. */
  function scale(row, reading, words, looks) {
    var cut = reading.cut, held = [row.score].concat(row.span || [], cut || []).filter(function (x) { return x !== null && x !== undefined; });
    var a = Math.min.apply(null, held), b = Math.max.apply(null, held), room = (b - a) * 0.08 || 1, out = "";
    a -= room; b += room;
    function X(v) { return 30 + (v - a) / (b - a) * 460; }
    function text(x, y, t, anchor, more) { return '<text x="' + x.toFixed(1) + '" y="' + y + '" text-anchor="' + anchor + '" font-size="12" fill="' + INK + '"' + (more || "") + ">" + esc(t) + "</text>"; }
    function band(from, to, at) {
      var word = first(row.words, function (w) { return w.at === at; }), look = word && looks[word.word.toLowerCase()] || { above: "high", below: "low", between: "indeterminate" }[at];
      out += '<rect data-band="' + at + '" x="' + from.toFixed(1) + '" y="34" width="' + Math.max(0, to - from).toFixed(1) + '" height="18" fill="' + BAND[look] + '"/>';
      if (word && to - from > word.word.length * 7 + 8) { out += text((from + to) / 2, 47, word.word, "middle"); }
    }
    if (!cut) { out += '<rect x="30" y="34" width="460" height="18" fill="' + BAND.none + '"/>'; }
    else if (cut[0] === null) { band(30, X(cut[1]), "below"); band(X(cut[1]), 490, "above"); out += text(X(cut[1]), 68, saidIn(reading.high.runs), "middle"); }
    else {
      band(30, X(cut[0]), "below"); band(X(cut[0]), X(cut[1]), "between"); band(X(cut[1]), 490, "above");
      out += text(X(cut[0]), 68, saidIn(reading.low.runs), "end") + text(X(cut[1]), 68, saidIn(reading.high.runs), "start");
    }
    var at = X(row.score);
    out += '<path d="M' + at.toFixed(1) + ' 32l-6 -9h12z" fill="' + INK + '"/><line data-score="' + row.score + '" x1="' + at.toFixed(1) + '" x2="' + at.toFixed(1) + '" y1="30" y2="54" stroke="' + INK + '" stroke-width="2.5"/>' +
      text(Math.min(440, Math.max(80, at)), 17, filled(words.sig_this_sample, { score: row.said }), "middle", ' font-weight="700"');
    return '<svg viewBox="0 0 520 76" width="100%" role="img" aria-label="' + esc(filled(words.sig_this_sample, { score: row.said })) + '">' + out + "</svg>";
  }

  /* The table of the signatures, the card of the one that is chosen and the list of those the tool
   * does not assess. P is what report_page.js hands to the panels; h.picture(row) gives
   * the nodes of the picture of a signature, or null. */
  function panel(P, h) {
    var chosen, el = P.el, entry = of(P.manifest), w = entry.words, node = null, open = {};

    function edits() { return P.selection().edits; }
    function copy() { return JSON.parse(JSON.stringify(edits())); }
    function origin(f) { return f.original ? [[f.original, ""]] : []; }
    function again() {
      var held = node.contains(document.activeElement) ? document.activeElement : null, name = held && held.getAttribute("data-edit"), part = held && held.closest("[data-sig]");
      draw(node);
      if (name && part) {
        held = first(Array.prototype.slice.call(node.querySelectorAll("[data-edit]")), function (n) { return n.getAttribute("data-edit") === name && n.closest("[data-sig]").getAttribute("data-sig") === part.getAttribute("data-sig"); });
        if (held) { held.focus(); }
      }
    }
    function changed(name, before) { settle(P.manifest, name, before, P.selection()); P.remember(); again(); }
    function undo(f) {
      return f.edited ? el("button", { type: "button", class: "cr-sig-undo", "data-undo": f.name, title: w.sig_undo_one, "aria-label": w.sig_undo_one, text: "\u21b6",
        onclick: function () { var before = copy(); P.selection().dropEdit(f.name); changed(f.name, before); } }) : null;
    }
    function mark(at, f, on) {
      at.classList.toggle("fr-edited", on);
      if (on) { at.title = filled(w.sig_edited, { was: f.original || "\u2013" }); } else { at.removeAttribute("title"); }
    }
    /* A text the reader writes over where it stands; where its original has changed since, both stand. */
    function put(f, label) {
      var at = el("span", { "data-edit": f.name }), before = null, box = el("span", { class: "cr-sig-field" }, [at, undo(f)]);
      P.fill(at, f.runs);
      if (f.waiting) {
        var mine = edits()[f.name];
        box.appendChild(el("span", { class: "cr-sig-waits", role: "note" }, [filled(w.sig_waits, { mine: saidIn(mine.is) }) + " ",
          el("button", { type: "button", class: "cr-button", "data-act": "keep-edit", text: w.sig_keep, onclick: function () { var was = copy(); P.selection().setEdit(f.name, origin(f), mine.is); changed(f.name, was); } }), " ",
          el("button", { type: "button", class: "cr-button", "data-act": "take-original", text: w.sig_take, onclick: function () { var was = copy(); P.selection().dropEdit(f.name); changed(f.name, was); } })]));
        return box;
      }
      mark(at, f, f.edited);
      P.field(at, label, { bare: true,
        begin: function () { before = copy(); },
        write: function (runs) {
          if (saidIn(runs) === gaps(f.original) && runs.every(function (r) { return !r[1]; })) { P.selection().dropEdit(f.name); } else { P.selection().setEdit(f.name, origin(f), runs); }
          mark(at, f, f.name in edits());
          P.remember();
        },
        end: function () { if (before && JSON.stringify(before) !== JSON.stringify(edits())) { var was = before; P.settled(function () { changed(f.name, was); }); } before = null; } });
      return box;
    }
    function chip(r) { return el("span", { class: "sig sig-" + lookOf(entry, r) + (r.word.edited ? " fr-edited" : ""), title: r.word.edited ? filled(w.sig_edited, { was: r.word.original }) : null, text: saidIn(r.word.runs) }); }
    function chips(one) { return one.readings.map(function (r) { return el("div", {}, [chip(r), r.about ? el("small", { text: " " + r.about }) : null]); }); }
    function cutLines(one) {
      var out = [];
      one.readings.forEach(function (r) {
        if (!r.cut) { return; }
        var age = r.about ? r.about + ": " : "";
        if (one.limit) { out.push(el("div", { text: age + filled(w.sig_at_least, { value: saidIn(r.high.runs) }) })); }
        else { out.push(el("div", { text: age + filled(w.sig_low, { value: saidIn(r.low.runs) }) }), el("div", { text: filled(w.sig_high, { value: saidIn(r.high.runs) }) })); }
        if (r.mine) { out.push(el("div", { class: "cr-sig-mine", text: w.sig_reader_cutoff })); }
      });
      return out.length ? out : [w.sig_no_reading];
    }
    function meanings(one) {
      return one.meanings.map(function (m) { return el("div", {}, [one.meanings.length > 1 ? el("small", { text: m.word + ": " }) : null, put(m.field, w.sig_head_meaning)]); });
    }
    function tick(row) {
      var box = el("input", { type: "checkbox", class: "rt-box", "data-tick-of": TABLE, "data-tick-key": row.key, "aria-label": w.sig_head_report + ": " + row.title,
        onchange: function () { P.selection().set(TABLE, row.key, box.checked, box.checked ? Object.assign({}, row.results) : null); P.remember(); } });
      box.checked = P.selection().has(TABLE, row.key);
      return box;
    }
    function choose(row, one) {
      return el("button", { type: "button", class: "cr-sig-name", "data-act": "signature", "data-key": row.key, "aria-expanded": String(chosen === row.key), text: saidIn(one.title.runs), onclick: function () { pick(row.key); } });
    }
    function pick(key) {
      chosen = key; draw(node);
      var on = first(Array.prototype.slice.call(node.querySelectorAll(".cr-sig-name")), function (b) { return b.getAttribute("data-key") === key; });
      if (on) { on.focus(); }
    }
    function line(row) {
      var one = resolved(row, edits(), w);
      return el("tr", { "data-sig-row": row.key, class: chosen === row.key ? "cr-sig-on" : null, onclick: function (ev) { if (!ev.target.closest("[contenteditable], input, button")) { pick(row.key); } } }, [
        el("td", {}, [tick(row)]), el("td", {}, [choose(row, one)]), el("td", {}, chips(one).concat(one.of_word.map(function (f) { return el("div", { class: "cr-sig-of-word", text: saidIn(f.runs) }); }))), el("td", { text: saidIn(one.score.runs) }), el("td", { class: "cr-sig-soft" }, cutLines(one)),
        el("td", { class: "cr-sig-soft", text: saidIn(one.place.runs) }), el("td", {}, meanings(one))]);
    }
    /* The word of a reading, chosen by hand. */
    function wordOf(row, r) {
      var list = row.words.map(function (x) { return x.word; }).concat(entry.choices, [saidIn(r.word.runs)]).filter(function (x, i, all) { return all.indexOf(x) === i; });
      var box = el("select", { "data-edit": r.word.name, "aria-label": w.sig_head_reading + (r.about ? ", " + r.about : ""), onchange: function () {
        var before = copy();
        if (box.value === r.word.original) { P.selection().dropEdit(r.word.name); } else { P.selection().setEdit(r.word.name, origin(r.word), [[box.value, ""]]); }
        changed(r.word.name, before);
      } }, list.map(function (x) { return el("option", { value: x, text: x }); }));
      box.value = saidIn(r.word.runs);
      return box;
    }
    function cutBox(row, f, label, about) {
      var held = number(saidIn(f.runs)), box = el("input", { type: "number", step: String(Math.pow(10, -row.digits)), class: "cr-sig-cut" + (f.edited ? " fr-edited" : ""), "data-edit": f.name, "aria-label": label + (about ? ", " + about : ""),
        title: f.edited ? filled(w.sig_edited, { was: f.original || "\u2013" }) : null, onchange: function () {
          var before = copy(), now = number(box.value);
          if (now === null || f.original && now === number(f.original)) { P.selection().dropEdit(f.name); } else { P.selection().setEdit(f.name, origin(f), [[box.value.trim(), ""]]); }
          changed(f.name, before);
        } });
      box.value = held === null ? "" : saidIn(f.runs).replace(/\u2212/g, "-").replace(",", ".");
      return el("label", {}, [label + " ", box, undo(f)]);
    }
    function reading(row, one, r) {
      return el("div", { class: "cr-sig-reading", "data-group": r.group }, [r.about ? el("div", { class: "cr-sig-k", text: r.about }) : null,
        row.score === null ? null : (function () { var at = el("div", { class: "cr-sig-scale" }); at.innerHTML = scale(row, r, w, entry.looks); return at; }()),
        el("div", { class: "cr-sig-cuts" }, one.limit ? [cutBox(row, r.high, w.sig_least_field, r.about)] : [cutBox(row, r.low, w.sig_low_field, r.about), cutBox(row, r.high, w.sig_high_field, r.about)]),
        el("p", { class: "cr-sig-soft" }, r.mine ? [el("b", { text: w.sig_reader_cutoff }), " " + (r.tools ? filled(w.sig_tools, { cutoffs: r.tools }) : w.sig_tools_none)] : [r.cut && r.basis ? filled(w.sig_cutoffs_of, { basis: r.basis }) : r.cut ? "" : w.sig_no_reading])]);
    }
    function more(name, title, inside) {
      var box = el("details", { "data-more": name }, [el("summary", { text: title })].concat(inside));
      box.open = !!open[name];
      box.addEventListener("toggle", function () { open[name] = box.open; });
      return box;
    }
    function k(text) { return el("div", { class: "cr-sig-k", text: text }); }
    function card(row) {
      var one = resolved(row, edits(), w), soft = "cr-sig-soft", gone = row.unread, cautions = one.lines.filter(function (f) { return f.name.indexOf(nameOf(row.key, "cautions")) === 0; });
      var left = one.readings.map(function (r) { return reading(row, one, r); });
      left.push(el("p", { class: soft }, [w.sig_head_score + ": ", put(one.score, w.sig_head_score), " \u00b7 " + w.sig_head_place + ": ", put(one.place, w.sig_head_place)]));
      one.lines.forEach(function (f) { left.push(el("p", { class: cautions.indexOf(f) >= 0 || /:differ$/.test(f.name) ? "cr-sig-warn" : soft }, [put(f, w.sig_head_limits)])); });
      if (row.note || one.note.runs.length) {
        left.push(el("div", { class: "cr-sig-warn", "data-unread": gone ? gone.total - gone.read : 0 }, [put(one.note, w.sig_head_limits),
          gone && gone.names.length ? more("names", filled(w.sig_names, { n: gone.names.length }), [el("ul", {}, gone.names.map(function (n) { return el("li", { text: n[0] + (n[1] ? " (" + w.sig_name_design + ")" : "") }); }))]) : null]));
      } else if (row.count) { left.push(el("p", { class: soft, text: row.count })); }
      var right = [k(w.sig_head_meaning)].concat(meanings(one), [k(w.sig_head_limits), put(one.limits, w.sig_head_limits), k(w.sig_head_source), put(one.source, w.sig_head_source)]);
      if (row.tool_says.length) { right.push(more("tool", w.sig_tool_text, row.tool_says.map(function (t) { return el("p", { class: soft, text: t }); }))); }
      var head = [el("h4", {}, [put(one.title, w.sig_head_signature)])];
      one.readings.forEach(function (r) { head.push(el("span", { class: "cr-sig-word" }, [r.about ? el("small", { text: r.about + " " }) : null, chip(r), " ", wordOf(row, r), undo(r.word)])); });
      one.of_word.forEach(function (f) { head.push(el("p", { class: "cr-sig-of-word" }, [put(f, w.sig_head_limits)])); });
      return el("div", { class: "cr-sig-card", "data-sig": "card", "data-card": row.key }, [el("div", { class: "cr-sig-head" }, head), el("div", { class: "cr-sig-two" }, [el("div", {}, left), el("div", {}, right)])]
        .concat(row.curve ? [el("p", { class: soft, "data-part": "curve", text: row.curve })] : [], row.span ? h.picture(row) : row.state === "not assessed" ? [] : [el("p", { class: soft, text: w.sig_no_picture })]));
    }
    function draw(at) {
      node = at;
      P.clear(node);
      var read = entry.rows.filter(function (r) { return r.state !== "not assessed"; }), left = entry.rows.filter(function (r) { return r.state === "not assessed"; });
      var mine = Object.keys(edits()).filter(function (n) { return partOf(P.manifest, n); });
      if (chosen === undefined) { chosen = read.length ? read[0].key : null; }
      node.appendChild(el("p", { class: "cr-sig-soft" }, [w.sig_about + " ", el("button", { type: "button", class: "cr-button", "data-act": "undo-signatures", disabled: mine.length ? null : "disabled", text: w.sig_undo,
        onclick: function () { if (window.confirm(filled(P.manifest.labels.final_undo_edits_sure, { n: mine.length }))) { mine.forEach(function (n) { P.selection().dropEdit(n); }); P.remember(); again(); } } })]));
      if (entry.none) { node.appendChild(el("p", { class: "cr-empty", "data-status": "none assessed", text: entry.none })); }
      if (read.length) {
        node.appendChild(el("div", { class: "cr-sig-wrap", "data-sig": "table" }, [el("table", { class: "cr-sig-table" }, [
          el("thead", {}, [el("tr", {}, ["report", "signature", "reading", "score", "cutoffs", "place", "meaning"].map(function (n) { return el("th", { scope: "col", "data-heading": n, text: w["sig_head_" + n] }); }))]),
          el("tbody", {}, read.map(line))])]));
      }
      var row = chosen ? rowOf(P.manifest, chosen) : null;
      if (row && row.state !== "not assessed") { node.appendChild(card(row)); }
      if (left.length) {
        node.appendChild(more("left", filled(w.sig_left, { n: left.length }), [el("p", { class: "cr-sig-soft", text: w.sig_left_about }), el("ul", { class: "cr-sig-left" }, left.map(function (r) {
          var one = resolved(r, edits(), w);
          return el("li", { "data-sig-row": r.key }, [tick(r), " ", choose(r, one), " "].concat(one.readings.map(chip), [" ", el("small", { text: one.meanings.map(function (m) { return saidIn(m.field.runs); }).join(" ") })]));
        }))]));
        if (row && row.state === "not assessed") { node.appendChild(card(row)); }
      }
    }
    return { draw: draw, chosen: function () { return chosen; }, pick: pick };
  }

  root.ReportSignatures = { TABLE: TABLE, PREFIX: PREFIX, resolved: resolved, of: of, rowOf: rowOf, number: number, atOf: atOf, saidIn: saidIn, filled: filled, lookOf: lookOf, wordStands: wordStands, nameOf: nameOf, partOf: partOf, settle: settle, scale: scale, panel: panel };
  if (typeof module !== "undefined" && module.exports) { module.exports = root.ReportSignatures; }
}(typeof window !== "undefined" ? window : globalThis));
