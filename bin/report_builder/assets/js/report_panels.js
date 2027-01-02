/* report_panels.js
 *
 * The panels of a case report: the cards of the case, the genome, a
 * chromosome, a gene with its exons, the circle and an event. A panel reads
 * the tables of the page and the files under data/drawing/, asks
 * report_drawings.js for the drawing, and listens to the reader. Each drawing
 * has a switch of its own that takes it into the final report; the switch of a
 * drawing and the tick of a finding know nothing of each other.
 *
 * A drawing has a name: genome, circle, chromosome:CHROM, gene:REGION|GENE,
 * event:TABLE|KEY, chart:NAME. The same name on two tabs is one drawing with
 * one switch. From its name alone a drawing can be made again (make), so a
 * selection that is loaded, the final report and the saved file do not depend
 * on what the reader opened before.
 *
 * Which columns, limits, colours and words there are is in the manifest, from
 * the asset tables; nothing here names a gene, a caller or a sample.
 */
(function (root) {
  "use strict";

  root.ReportPanels = function (P) {
    var D = root.ReportDrawings, el = P.el, clear = P.clear, manifest = P.manifest, words = manifest.labels;
    var drawings = manifest.drawings || { status: "not run", files: {}, missing: [], rules: null }, rules = drawings.rules;
    var ready = !!rules && drawings.status === "built";
    var PRINT = 850;                       /* the width a chart is drawn at before it is cut to its size in the final report, in px */
    var PAPER = 718, GROW = 1.11;          /* the width of the paper within its margins, in px; and so much wider a drawing is made */
    var UNITS = 10000;
    var chrom = null, gene = null, exon = null, openedRow = {};
    var HYP = "cn_hypotheses", ARMS = "cn_arms", SEGMENTS = "cn_segments", BINS = "cn_bins", REGIONS = "gene_regions",
        REGION_COLUMNS = ["region", "call", "copies_expected", "copies_here", "copies_here_expected", "copies_here_said", "copies_measured_here", "against_own_chromosome", "copy_number_total_copies", "copy_number_minor_copies"],
        INNER = "gene_segments", CHANGES = "cn_changes", EVENTS = "rearrangement_events", REPEATS = "duplication_rows", DRIVERS = "cn_drivers", ALONE = "one_allele";

    function built(id) { return P.specs[id] && P.specs[id].status === "built"; }
    function num(text) { var n = P.E.toNumber(text); return isNaN(n) ? null : n; }
    function fill(text, values) { return D.filled(text, values); }
    function column(id, name) { return P.tables[id].column(name); }
    /* Whether a table is there with its key and the named columns loaded. */
    function holds(id, names) { return built(id) && P.tables[id].holds(names); }

    /* ---------------------------------------------------- the files */

    var baseIndex = null;
    function base() {
      if (!baseIndex) {
        var b = P.drawn.base;
        baseIndex = { hg38: {}, t2t: {}, regions: b.regions };
        ["hg38", "t2t"].forEach(function (r) { b.references[r].forEach(function (c) { baseIndex[r][c.name] = c; }); });
      }
      return baseIndex;
    }

    /* Loads files of the drawings by name, then calls done(problem). */
    function load(names, done) {
      var need = names.filter(function (n) { return n && !P.drawn[n[0]]; }), left = need.length, failed = null;
      if (!left) { done(null); return; }
      need.forEach(function (n) { P.loadFile("drawing/" + n[1], function (problem) { failed = failed || problem; if (--left === 0) { done(failed); } }); });
    }
    function fileOf(kind, name) {
      var file = kind === "base" || kind === "index" ? drawings.files[kind] : (drawings.files[kind] || {})[name];
      return file ? [kind === "base" || kind === "index" ? kind : kind + ":" + name, file] : null;
    }
    function columnsOf(id, names, done) { if (!built(id)) { done(null); return; } P.ensureColumns(id, P.specs[id].key.concat(names), done); }
    /* Several loads, then done(first problem). */
    function all(tasks, done) {
      var left = tasks.length, failed = null;
      if (!left) { done(null); return; }
      tasks.forEach(function (task) { task(function (problem) { failed = failed || problem; if (--left === 0) { done(failed); } }); });
    }

    /* ---------------------------------------------- what is under the choice */

    function key() { return built(HYP) ? P.chosenKey(HYP) : null; }
    var CHANGE_COLUMNS = ["region", "chrom", "change", "state", "copies", "copies_expected", "junction", "hypothesis", "place", "gene", "reading", "gene_exons", "named_genes", "named_by", "start", "end"];
    function changeColumns() {
      if (!built(CHANGES)) { return CHANGE_COLUMNS; }
      return apartViews().reduce(function (names, a) { return names.concat(P.E.columnsNeeded({ filters: a.filters, sort: [], shown: [] })); }, CHANGE_COLUMNS.concat(P.remarksOf(P.specs[CHANGES].form, "change")));
    }
    var DRIVER_COLUMNS = ["hypothesis", "gene", "reading", "state", "copies", "copies_expected", "minor_copies", "change", "band", "chrom", "region", "place"];
    var SEGMENT_COLUMNS = ["source_label", "chrom", "start", "end", "arms", "log2_predicted", "on_target_predicted", "state_against_expected", "total_copies", "minor_copies", "copies_expected"];
    var ARM_COLUMNS = ["source_label", "chrom", "start", "end", "arms", "log2_median", "log2_predicted", "on_target_minor_share", "on_target_predicted", "state_against_expected", "total_copies", "minor_copies", "copies_expected"];

    function rowsOfChoice(id, only) {
      if (!built(id)) { return []; }
      var t = P.tables[id], by = t.column("source_label"), where = t.column("chrom"), k = key(), out = [];
      for (var r = 0; r < t.rows; r++) { if (by.cell(r) === k && (!only || where.cell(r) === only)) { out.push(r); } }
      return out;
    }
    function armRows(only) {
      return rowsOfChoice(ARMS, only).map(function (r) {
        return { row: r, chrom: column(ARMS, "chrom").cell(r), arm: column(ARMS, "arms").cell(r), start: num(column(ARMS, "start").cell(r)), end: num(column(ARMS, "end").cell(r)),
                 depth: num(column(ARMS, "log2_median").cell(r)), share: num(column(ARMS, "on_target_minor_share").cell(r)) };
      });
    }
    /* What the hypothesis says of a segment: the copies, what is expected there, and
     * whether both copies are of one parent. */
    function copiesOfRow(id, r) {
      var n = num(column(id, "total_copies").cell(r)), minor = num(column(id, "minor_copies").cell(r));
      return { n: n, minor: minor, expected: num(column(id, "copies_expected").cell(r)), state: column(id, "state_against_expected").cell(r), one_parent: n === 2 && minor === 0 };
    }
    function segmentRows(only) {
      return rowsOfChoice(SEGMENTS, only).map(function (r) {
        var chrom = column(SEGMENTS, "chrom").cell(r), depth = num(column(SEGMENTS, "log2_predicted").cell(r));
        return { row: r, chrom: chrom, start: num(column(SEGMENTS, "start").cell(r)), end: num(column(SEGMENTS, "end").cell(r)),
                 depth: depth === null ? null : depth + shiftOf(chrom), share: num(column(SEGMENTS, "on_target_predicted").cell(r)),
                 state: column(SEGMENTS, "state_against_expected").cell(r), copies: copiesOfRow(SEGMENTS, r) };
      });
    }
    /* Whether the report holds no segment of the chosen hypothesis, on one chromosome or at
     * all: a drawing of it would be plain grey. Not told while the table is on its way. */
    function noSegments(only) { return !built(SEGMENTS) || (holds(SEGMENTS, SEGMENT_COLUMNS) && !rowsOfChoice(SEGMENTS, only).length); }
    /* The same of a region: neither copies nor a level of its own, and no stretch inside it
     * whose copies are settled. Copies that are measured and not settled are an answer. */
    function noCopiesOf(region) {
      var c = copiesOfRegion(region), level = c && regionSays(region, "copies_measured_here");
      return (!c || (c.n === null && (level === null || num(level) === null))) && !bracketsOf(region).some(function (b) { return b.copies && b.copies.n !== null; });
    }
    /* The copies at a place of GRCh38 under the chosen hypothesis; null where no
     * segment lies. */
    var segmentsAt = null, segmentsFor = null;
    function copiesAt(chrom, place) {
      if (segmentsFor !== key()) {
        var at = Object.create(null);
        segmentRows().forEach(function (s) { (at[s.chrom] = at[s.chrom] || []).push(s); });
        segmentsFor = key(); segmentsAt = at;
      }
      var list = segmentsAt[chrom] || [];
      for (var i = 0; i < list.length; i++) { if (place >= list[i].start && place < list[i].end) { return list[i].copies; } }
      return null;
    }
    /* The pipeline writes the depth of X against the copies of X of a normal cell. It
     * is drawn against two copies, as the autosomes are: moved by one step, so that
     * the expected number of copies lies on its own line and its height means the
     * same on every chromosome. */
    var normalX = null;
    function shiftOf(chrom) {
      if (chrom !== rules.x_chromosome) { return 0; }
      if (normalX === null) { normalX = built(BINS) && P.tables[BINS].rows ? num(column(BINS, "x_normal_copies").cell(0)) || 2 : 2; }
      var row = built(HYP) ? P.tables[HYP].rowOf(key()) : -1, p = row < 0 ? null : num(column(HYP, "purity").cell(row));
      return Math.log(((p === null ? 1 : p) * normalX + 2 * (1 - (p === null ? 1 : p))) / 2) / Math.LN2;
    }
    /* The depth at which a number of copies lies under the hypothesis: the share of
     * the leukaemia and its ploidy decide it. */
    function levelOf(n) {
      var row = built(HYP) ? P.tables[HYP].rowOf(key()) : -1;
      if (row < 0) { return null; }
      var p = num(column(HYP, "purity").cell(row)), ploidy = num(column(HYP, "ploidy").cell(row));
      if (p === null || ploidy === null) { return null; }
      return Math.log(Math.max(1e-3, (p * n + 2 * (1 - p)) / (p * ploidy + 2 * (1 - p)))) / Math.LN2;
    }
    /* The copies of a stretch inside a region: those of the region times the level of
     * the stretch against the rest of it (part_of of region_copies.py). */
    function partOf(region, level, expected) {
      var c = copiesOfRegion(region), l = num(level), e = num(expected);
      return !c || c.n === null || l === null || !e ? null : (c.n * l / e).toFixed(2);
    }
    /* The copies read inside a gene, a number with decimals: settled where it lies
     * near a whole one. */
    function copiesInside(text, expected) {
      var n = num(text), whole = n === null ? null : Math.round(n);
      return { n: n === null || Math.abs(n - whole) > rules.copies_within ? null : whole, minor: null, expected: expected === undefined ? null : expected, one_parent: false };
    }
    function depthBins(only) {
      if (!built(BINS)) { return []; }
      var c = ["chrom", "start", "end", "log2_ratio", "used"].map(function (n) { return column(BINS, n); }), out = [];
      for (var r = 0; r < P.tables[BINS].rows; r++) {
        if (c[4].cell(r) !== "yes" || (only && c[0].cell(r) !== only)) { continue; }
        var value = num(c[3].cell(r));
        out.push({ chrom: c[0].cell(r), start: num(c[1].cell(r)), end: num(c[2].cell(r)), value: value === null ? null : value + shiftOf(c[0].cell(r)) });
      }
      return out;
    }
    /* The bins of 100 kb of a chromosome; they serve the drawing alone. */
    var smallBins = true;
    function fineBins(name) {
      var held = (P.drawn["chrom:" + name] || {}).fine, at = 0, size = (P.drawn.base.fine || {}).size;
      if (!held) { return []; }
      return held.start.map(function (step, i) { at += step; return { start: at, end: at + size, value: held.value[i] / UNITS + shiftOf(name) }; });
    }
    function changesNow() {
      return ((P.drawn.base.changes || {})[key()] || []).map(function (c) {
        var one = { n: c.total, minor: c.minor, expected: c.against, one_parent: c.kind === "one parent" && c.total === 2 }, level = levelOf(c.total);
        return Object.assign({}, c, { copies: one, level: level });
      });
    }

    /* ------------------------------------------------------------- the drivers */

    /* A tumour suppressor with fewer copies than the chosen hypothesis expects, or an
     * oncogene with more: the genes of the altered segments (cn_drivers), and the
     * changes inside a gene that carry the same reading (cn_changes), those with a
     * junction at both edges and an exon of the gene first. One without is quiet:
     * it is not highlighted, and stands in the lines only when the reader opens them.
     * report_named_genes.tsv names further genes (named_genes, named_by), marked or
     * not, and the changes of such a kind that are only counted. */
    function drivers(only) {
      var out = [], late = [], r, k = key();
      if (built(CHANGES)) {
        for (r = 0; r < P.tables[CHANGES].rows; r++) {
          var reading = column(CHANGES, "reading").cell(r);
          var by = column(CHANGES, "named_by").cell(r), marked = !(P.isWord(reading) || reading === "none"), only_counted = by.indexOf(COUNTED) === 0;
          if (!marked && by === "none") { continue; }
          var region = column(CHANGES, "region").cell(r), exons = column(CHANGES, "gene_exons").cell(r), copies = column(CHANGES, "copies").cell(r), both = column(CHANGES, "junction").cell(r) === rules.junction_both;
          var joined = both && marked && (rules.highlight_exon_needed !== "yes" || !(P.isWord(exons) || exons === "none")), loud = joined || (by !== "none" && !only_counted), state = column(CHANGES, "state").cell(r);
          (loud && !joined ? column(CHANGES, "named_genes").cell(r).split(",") : [column(CHANGES, "gene").cell(r)]).forEach(function (gene) { (loud ? out : late).push({ table: CHANGES, row: r, place: num(column(CHANGES, "place").cell(r)), gene: gene, region: region, state: state, reading: marked ? reading : words["other_" + state], marked: marked,
            chrom: regionChrom(region), copies: copiesInside(copies, num(column(CHANGES, "copies_expected").cell(r))), 
            said: (/^[0-9, -]+$/.test(exons) ? (/^[0-9]+$/.test(exons) ? words.exon_one : words.exons) + " " + exons + ", " : "") + (num(copies) === null ? words.copies_not_settled : copies + " " + words.copies) + (joined || by === "none" ? "" : ", " + by), more: both ? words.with_junction : "", quiet: !loud,
            remark: P.remarkNode(P.specs[CHANGES].form, "change", function (n) { return column(CHANGES, n).cell(r); }) }); });
        }
        [out, late].forEach(function (list) { list.sort(function (a, b) { return a.place - b.place; }); });
      }
      if (built(DRIVERS)) {
        var held = [];
        for (r = 0; r < P.tables[DRIVERS].rows; r++) {
          if (column(DRIVERS, "hypothesis").cell(r) !== k) { continue; }
          var n = num(column(DRIVERS, "copies").cell(r));
          held.push({ table: DRIVERS, row: r, place: num(column(DRIVERS, "place").cell(r)), gene: column(DRIVERS, "gene").cell(r), region: column(DRIVERS, "region").cell(r), state: column(DRIVERS, "state").cell(r), reading: column(DRIVERS, "reading").cell(r),
            chrom: column(DRIVERS, "chrom").cell(r), change: column(DRIVERS, "change").cell(r), copies: { n: n, expected: num(column(DRIVERS, "copies_expected").cell(r)), one_parent: false },
            said: column(DRIVERS, "band").cell(r) + ", " + (n === null ? words.copies_not_settled : n + " " + (n === 1 ? words.copy_one : words.copies)) });
        }
        held.sort(function (a, b) { return a.place - b.place; });
        out = out.concat(held);
      }
      out = out.concat(late);
      return only ? out.filter(function (d) { return d.chrom === only; }) : out;
    }
    function highlighted(only) { return drivers(only).filter(function (d) { return !d.quiet; }); }
    function regionChrom(region) { var g = placeOf(region); return g ? (g.hg38 || g.t2t)[0] : null; }
    var ARROW = { loss: "\u25bc", gain: "\u25b2" };
    var allDrivers = {}, COUNTED = "counted only: ";
    /* The buttons of the drivers: one row for each kind, the most telling first.
     * What is left out, by their number or as quiet, is counted on the last button. */
    function driverRows(only, again) {
      var list = drivers(only), kinds = [];
      ["loss", "gain"].forEach(function (state) {
        list.forEach(function (d) { if (d.state === state && !kinds.some(function (k) { return k[0] === state && k[1] === d.reading; })) { kinds.push([state, d.reading]); } });
      });
      return kinds.map(function (kind) {
        var state = kind[0], mine = list.filter(function (d) { return d.state === state && d.reading === kind[1]; }), name = kind.join("|") + (only || ""), open_ = allDrivers[name];
        var quiet = mine.filter(function (d) { return d.quiet; }).length, first = mine.filter(function (d) { return !d.quiet; }).slice(0, rules.drivers_shown);
        if (!mine.length) { return null; }
        return el("div", { class: "cr-line cr-drivers", "data-drivers": state }, [el("strong", { class: "cr-driver-kind", text: ARROW[state] + " " + mine[0].reading })].concat(
          (open_ ? mine : first).map(function (d) {
            return el("button", { type: "button", class: "cr-chip", "data-driver": d.gene, "data-quiet": d.quiet ? "yes" : null, "data-copies": D.copyKey(d.copies), title: d.reading + ": " + d.gene + ", " + d.said + (d.change || d.more ? ", " + (d.change || d.more) : ""),
              style: "border-color:" + D.copyColour(rules, d.copies) + ";color:" + D.copyColour(rules, d.copies, "ink") + ";background:" + D.copyColour(rules, d.copies, "tint"), onclick: function () { openGene(d.region, d.gene, true); } },
              [el("em", { text: d.gene }), " " + d.said]);
          }), mine.length > first.length ? [el("button", { type: "button", class: "cr-link", "data-act": "all-drivers", "aria-expanded": open_ ? "true" : "false", text: open_ ? words.show_fewer : fill(quiet ? (mine[0].marked === false ? words.all_n_counted : words.all_n_quiet) : words.all_n, { n: mine.length, m: quiet }),
            onclick: function () { allDrivers[name] = !open_; again(); } })] : []).concat((open_ ? mine : first).filter(function (d) { return d.remark; }).map(function (d) {
              return el("div", { class: "cr-remarks" }, [el("div", { class: "rt-remark", text: d.gene + ": " + d.remark.textContent })]); })));
      });
    }

    function genomeData(done) {
      all([function (d) { load([fileOf("base")], d); }, function (d) { columnsOf(ARMS, ARM_COLUMNS, d); }, function (d) { columnsOf(SEGMENTS, SEGMENT_COLUMNS, d); }, function (d) { columnsOf(DRIVERS, DRIVER_COLUMNS, d); },
           function (d) { columnsOf(BINS, ["chrom", "start", "end", "log2_ratio", "used", "x_normal_copies"], d); }, function (d) { columnsOf(CHANGES, changeColumns(), d); },
           function (d) { columnsOf(HYP, ["chromosomes", "iscn_karyotype", "purity", "ploidy"], d); }, viewData], done);
    }

    /* ------------------------------------------------------- events in view */

    var SIDES = ["event_id", "event_name", "side_a_name", "side_b_name", "side_a_chrom", "side_a_start", "side_b_chrom", "side_b_start", "sv_type"];
    function viewData(done) { columnsOf(EVENTS, SIDES, function (problem) {
      if (problem || !built(EVENTS)) { done(problem); return; }
      if (P.frames[EVENTS] && P.frames[EVENTS].ready) { done(null); return; }
      P.startingRows(P.specs[EVENTS], {}, SIDES, function (rows, failed) { if (rows) { startRows = rows; } done(failed); });
    }); }
    var startRows = [];
    /* The events in the present view: those the table shows, or those it starts
     * on while it was never seen. */
    function viewRows() {
      if (!built(EVENTS)) { return []; }
      var frame = P.frames[EVENTS];
      return Array.prototype.slice.call(frame && frame.ready ? frame.rows : startRows);
    }
    function eventName(id, r) {
      function get(n) { return column(id, n).cell(r); }
      return id === EVENTS ? get("event_name") : get("gene") + " " + words.duplication;
    }
    /* An end of a junction by its share of the arm: it lies on T2T-CHM13. */
    function shareAt(name, place) { var c = base().t2t[name]; return c && place !== null ? Object.assign({ chrom: name }, D.shareOf(c, place)) : null; }
    function eventsInView(between) {
      return viewRows().map(function (r) {
        function get(n) { return column(EVENTS, n).cell(r); }
        var a = shareAt(get("side_a_chrom"), num(get("side_a_start"))), b = shareAt(get("side_b_chrom"), num(get("side_b_start")));
        return { key: P.tables[EVENTS].key(r), short: eventName(EVENTS, r), name: eventName(EVENTS, r) + ", " + get("sv_type"), a: a, b: b, between: get("side_a_chrom") !== get("side_b_chrom") };
      }).filter(function (e) { return e.a && e.b && base().hg38[e.a.chrom] && base().hg38[e.b.chrom] && (!between || e.between); });
    }

    /* --------------------------------------------------- making a drawing */

    function chosenWords() {
      var k = key(), start = P.specs[HYP].choice.start, labels = P.labelsOf(P.specs[HYP]);
      return labels.chosen + ": " + k + " (" + (k === start ? labels.chosen_start : fill(labels.chosen_other, { start: start })) + ")";
    }

    /* What a drawing is by its name: {kind, tab, title, findings, follows}; null
     * where the report cannot make it. findings are the rows it may stand under in
     * the final report, the first that is included counts. */
    function about(id) {
      var at = id.indexOf(":"), kind = at < 0 ? id : id.slice(0, at), rest = at < 0 ? "" : id.slice(at + 1), bar = rest.indexOf("|");
      if (kind === "chart") {
        var chart = (manifest.charts || []).filter(function (c) { return c.id === rest && c.status === "built"; })[0];
        return chart ? { kind: kind, name: rest, tab: chart.tab, title: chart.title, findings: [] } : null;
      }
      if (kind === "tool") {
        var held = toolOf(bar < 0 ? rest : rest.slice(0, bar)), part = bar < 0 ? null : (held && held.parts || []).filter(function (p) { return p[0] === rest.slice(bar + 1); })[0];
        return held && !held.why && (held.parts ? part : bar < 0) ? { kind: kind, name: held.id, part: part ? part[0] : null, tab: "methylation", title: held.title + (part ? ": " + part[1] : ""), findings: [], note: [rules.label.tool_research, part && (root.ReportSignatures.rowOf(manifest, part[0]) || {}).curve].filter(Boolean).join(" ") } : null;
      }
      if (!ready) { return null; }
      if (kind === "genome" && built(HYP)) { return { kind: kind, tab: "copy_number", title: words.drawing_genome, findings: [], under_choice: HYP, follows: true }; }
      if (kind === "circle" && built(EVENTS)) { return { kind: kind, tab: "rearrangements", title: noSegments() ? words.drawing_circle_arcs : words.drawing_circle, findings: [], follows: built(HYP) }; }
      if (kind === "chromosome" && drawings.files.chrom[rest]) {
        return { kind: kind, name: rest, tab: "copy_number", title: fill(words.drawing_chromosome, { name: rest.replace(/^chr/, "") }), follows: true, findings: onChromosome(rest) };
      }
      if (kind === "gene" && bar >= 0) {
        var region = rest.slice(0, bar), one = rest.slice(bar + 1);
        return { kind: kind, name: region, gene: one, tab: "copy_number", title: (one || region.split(",").join(", ")) + (regionSays(region, "copies_here_said") ? ": " + regionSays(region, "copies_here_said") : ""), findings: ofRegion(region) };
      }
      if (kind === "event" && bar >= 0) {
        var table = rest.slice(0, bar), row = rest.slice(bar + 1);
        return built(table) ? { kind: kind, name: row, table: table, tab: P.specs[table].tab, title: "", findings: [[table, row]] } : null;
      }
      return null;
    }
    /* The findings of a chromosome: its changes, arms and segments under the
     * chosen hypothesis, as far as their tables are loaded. */
    function onChromosome(name) {
      var out = [];
      [CHANGES, ARMS, SEGMENTS].forEach(function (id) {
        if (!holds(id, id === CHANGES ? ["chrom", "region"] : ["chrom"])) { return; }
        P.selection().keys(id).forEach(function (k) {
          var r = P.tables[id].rowOf(k);
          if (r >= 0 && column(id, "chrom").cell(r) === name && !(id === CHANGES && !P.isWord(column(id, "region").cell(r)))) { out.push([id, k]); }
        });
      });
      return out;
    }
    function ofRegion(region) {
      var out = [];
      [CHANGES, REGIONS, INNER].forEach(function (id) {
        if (!holds(id, ["region"])) { return; }
        P.selection().keys(id).forEach(function (k) { var r = P.tables[id].rowOf(k); if (r >= 0 && column(id, "region").cell(r) === region) { out.push([id, k]); } });
      });
      return out;
    }

    function prepare(id, done) {
      var a = about(id);
      if (!a) { done("nothing"); return; }
      if (a.kind === "chart") { done(null); return; }
      if (a.kind === "genome" || a.kind === "circle") { genomeData(done); return; }
      if (a.kind === "chromosome") { chromosomeData(a.name, done); return; }
      if (a.kind === "gene") { geneData(a.name, done); return; }
      if (a.kind === "tool") { toolData(a.name, done); return; }
      eventData(a.table, a.name, done);
    }

    /* The text of a drawing at a width, once its data are loaded. */
    function make(id, width, extra) {
      var a = about(id);
      if (a.kind === "genome") { return genomeDrawing(width, extra).svg; }
      if (a.kind === "circle") { return circleDrawing(Math.min(width, 560), extra).svg; }
      if (a.kind === "chromosome") { return chromosomeDrawing(a.name, width).svg; }
      if (a.kind === "gene") { return geneDrawings(a.name, a.gene, width, null).map(function (d) { return d.svg; }).join(""); }
      if (a.kind === "tool") { return toolDrawing(a.name, a.part, a.title, width).svg; }
      return eventDrawing(a.table, a.name, width).svg;
    }

    function genomeDrawing(width, extra) {
      extra = extra || {};
      var of = {};
      drivers().forEach(function (d) { if (d.change) { (of[d.change] = of[d.change] || []).push(d.gene); } });
      return D.genome({ chroms: P.drawn.base.references.hg38, rules: rules, width: width, key: key(), title: words.drawing_genome + ". " + chosenWords(), depth: depthBins(), copiesAt: copiesAt, levelOf: levelOf,
        segments: segmentRows(), sites: P.drawn.base.sites, changes: changesNow().map(function (c) { return Object.assign({}, c, { genes: (of[c.name] || []).slice(0, rules.genes_of_change) }); }),
        arcs: eventsInView(true), chosen: extra.chosen, print: extra.print, low: extra.low, no_copies: noSegments() });
    }
    function circleDrawing(width, extra) {
      return D.circle({ chroms: P.drawn.base.references.hg38, rules: rules, width: width, title: about("circle").title, events: eventsInView(false),
        segments: built(SEGMENTS) ? segmentRows() : [], no_copies: noSegments(), chosen: (extra || {}).chosen });
    }

    /* ---------------------------------------------------------- the switch */

    /* The switch of a drawing with the field of its caption. Every switch of
     * the same drawing shows the same state (changed). */
    function drawingSwitch(id) {
      var box = el("div", { class: "cr-switch", "data-switch": id, role: "group", "aria-label": words.drawing + ", " + ((about(id) || {}).title || "") });
      function put(on) { P.selection().setDrawing(id, on); P.remember(); }
      box.appendChild(el("span", { text: words.drawing }));
      box.appendChild(el("span", { class: "cr-segment" }, [
        el("button", { type: "button", "data-act": "drawing-yes", text: words.drawing_yes, onclick: function () { put(true); } }),
        el("button", { type: "button", "data-act": "drawing-no", text: words.drawing_no, onclick: function () { put(false); } })]));
      var caption = el("input", { type: "text", class: "cr-caption", "data-act": "caption", maxlength: "300", placeholder: words.caption, "aria-label": words.caption, autocomplete: "off" });
      caption.addEventListener("input", function () { P.selection().setCaption(id, caption.value); P.remember(); });
      box.appendChild(caption);
      showSwitch(box);
      return box;
    }
    function showSwitch(box) {
      var id = box.getAttribute("data-switch"), on = P.selection().hasDrawing(id), caption = box.querySelector(".cr-caption");
      box.querySelector('[data-act="drawing-yes"]').setAttribute("aria-pressed", on ? "true" : "false");
      box.querySelector('[data-act="drawing-no"]').setAttribute("aria-pressed", on ? "false" : "true");
      caption.hidden = !on;
      if (caption !== document.activeElement) { caption.value = P.selection().caption(id); }
    }

    /* The box of a row: the same tick as in its table. */
    function tickOf(id, row, label) {
      var k = P.tables[id].key(row);
      var box = el("input", { type: "checkbox", class: "rt-box", "data-tick-of": id, "data-tick-key": k, "aria-label": label || words.tick,
        onclick: function (ev) { ev.stopPropagation(); },
        onchange: function () {
          var on = box.checked;
          P.ensureColumns(id, P.specs[id].key.concat(P.specs[id].final_columns), function (problem) {
            if (problem) { return; }
            P.selection().set(id, k, on, on ? P.finalCells(id, row) : null);
            /* the frame of the table is what follows a change of the hypothesis */
            var frame = P.frameOf(id);
            P.remember();
            if (frame && frame.rows) { frame.redraw(); }
          });
        } });
      box.checked = P.selection().has(id, k);
      return box;
    }

    /* The box and the button of a finding of a table, as in the table itself; a
     * tick there shows here at once and the other way round (changed). */
    function stateOfRow(id, row) {
      var box = el("span", { class: "cr-states", "data-state-of": id, "data-state-key": P.tables[id].key(row) }), frame = P.frameOf(id);
      if (frame) { P.stateNodes(frame, P.tables[id].key(row), row).forEach(function (n) { box.appendChild(n); }); }
      return box;
    }
    function statesAgain() {
      Array.prototype.forEach.call(document.querySelectorAll("[data-state-of]"), function (box) {
        var id = box.getAttribute("data-state-of"), k = box.getAttribute("data-state-key"), row = P.tables[id].rowOf(k), write = box.querySelector(".rt-reason");
        if (row < 0 || (write && write === document.activeElement && P.selection().isExcluded(id, k))) { return; }
        clear(box);
        P.stateNodes(P.frameOf(id), k, row).forEach(function (n) { box.appendChild(n); });
      });
    }

    function panel(name) { return Array.prototype.slice.call(document.querySelectorAll('.cr-panel[data-panel="' + name + '"]')); }
    /* A panel that is empty takes no room: whether it is in view is asked of its part. */
    function visible(node) { return !!node.closest(".cr-part") && node.closest(".cr-part").offsetParent !== null; }
    function svgBox(text) { var box = el("div", { class: "dr-box" }); box.innerHTML = text; return box; }
    function missing() {
      return drawings.rules ? (drawings.missing || []).map(function (m) { return m.reference + ": " + m.files.join(", "); }).join("; ") : "";
    }
    function nothing(node, why) { clear(node); node.appendChild(el("p", { class: "cr-empty", "data-status": "not run", text: why })); }
    function whyNot(id) { return P.specs[id] ? P.specs[id].status + ": " + P.specs[id].reason : words.drawing_no_data; }

    /* What is clicked in a drawing. */
    function go(node, act) {
      node.addEventListener("click", function (ev) {
        var at = ev.target.closest ? ev.target.closest("[data-go]") : null;
        if (!at || !node.contains(at)) { return; }
        var text = at.getAttribute("data-go"), i = text.indexOf(":");
        act(text.slice(0, i), text.slice(i + 1));
      });
    }
    function open(what, name) {
      if (what === "chrom") { openChromosome(name, true); }
      else if (what === "gene") { openGene(name, null, true); }
      else if (what === "exon") { exon = Number(name) === exon ? null : Number(name); drawGene(); }
      else if (what === "event") { openEvent(EVENTS, name); }
      else if (what === "change") { openChange(changesNow().filter(function (c) { return c.name === name; })[0]); }
    }
    function into(name) {
      P.showTab("copy_number", P.partWith("copy_number", name));
      var node = panel(name)[0];
      if (node) { node.scrollIntoView({ block: "start", behavior: "instant" }); }
    }

    /* ---------------------------------------------------------- the genome */

    function drawGenome() {
      panel("genome").forEach(function (node) {
        if (!visible(node)) { return; }
        if (!built(HYP)) { nothing(node, whyNot(HYP)); return; }
        if (!ready) { nothing(node, words.drawing_no_data + " " + missing()); return; }
        genomeData(function (problem) {
          if (problem) { nothing(node, "data/" + problem); return; }
          if (node.closest('[data-tab="copy_number"]')) { startChromosome(); }
          var t = P.tables[HYP], k = key(), row = t.rowOf(k);
          function get(n) { return t.column(n).cell(row); }
          clear(node);
          var menu = el("select", { class: "cr-select", "data-act": "hypothesis", "aria-label": words.hypothesis, onchange: function () { P.choose(HYP, menu.value); } });
          for (var r = 0; r < t.rows; r++) {
            var other = t.key(r);
            menu.appendChild(el("option", { value: other, text: hypothesisText(other, t.column("chromosomes").cell(r)) }));
          }
          menu.value = k;
          node.appendChild(el("div", { class: "cr-line" }, [tickOf(HYP, row, words.tick_karyotype), el("h3", { class: "cr-karyotype", text: get("iscn_karyotype") }),
            el("span", {}, [words.purity + " ", el("strong", { text: get("purity") })]), el("span", {}, [words.ploidy + " ", el("strong", { text: get("ploidy") })]),
            el("span", { class: "cr-right" }, [drawingSwitch("genome"), el("label", { class: "cr-field" }, [words.hypothesis + " ", menu])])]));
          driverRows(null, drawGenome).forEach(function (n) { if (n) { node.appendChild(n); } });
          var box = svgBox(genomeDrawing(width(node), node.closest('[data-tab="copy_number"]') ? { chosen: chrom } : { low: true }).svg);
          go(box, open);
          node.appendChild(box);
          /* the names on the drawing open their chromosome; a change inside a gene has
           * no name there and stands here */
          var inside = junctionChanges(), apart = changesApart().filter(function (a) { return a.rows.length; }), last = [el("span", { class: "text-muted cr-right", text: words.genome_hint })];
          if (!changesNow().length) { last.unshift(el("span", { "data-none": "changes", text: words.no_changes })); }
          last = apart.map(function (a) {
            return el("button", { type: "button", class: "cr-link", "data-changes-apart": a.show, text: fill(a.words, { n: a.rows.length }), onclick: function () { P.showTable(CHANGES).setControl(a.control, a.at); } });
          }).concat(last);
          if (!inside.length && !apart.length) { node.appendChild(el("div", { class: "cr-line cr-changes" }, last)); }
          else {
            node.appendChild(el("div", { class: "cr-line cr-changes", "data-changes": "genes" }, [el("span", { class: "text-muted", text: words.changes_in_genes })].concat(
              inside.slice(0, allInside ? inside.length : rules.changes_shown).map(function (c) {
                return el("button", { type: "button", class: "cr-button", "data-change-in": c.region, "data-state": c.state, style: "color:" + D.copyColour(rules, c.copies, "ink"), text: c.text, onclick: function () { openGene(c.region, null, true); } });
              }), inside.length > rules.changes_shown ? [el("button", { type: "button", class: "cr-link", "data-act": "all-changes", "aria-expanded": allInside ? "true" : "false",
                text: allInside ? words.show_fewer : fill(words.all_n, { n: inside.length }), onclick: function () { allInside = !allInside; drawGenome(); } })] : [], last)));
          }
        });
      });
    }
    /* The changes that leave that line for a count (rule changes_apart): each count is
     * a button of the table of the changes, and stands for the rows that button shows. */
    function apartViews() {
      var out = [];
      (P.specs[CHANGES].form.controls || []).forEach(function (c) {
        if (c.kind !== "show") { return; }
        rules.changes_apart.forEach(function (a) {
          c.buttons.forEach(function (b, i) { if (b.label === a.show) { out.push({ show: a.show, words: a.words, control: c.name, at: i, filters: b.filters }); } });
        });
      });
      return out;
    }
    function changesApart() {
      return !built(CHANGES) ? [] : apartViews().map(function (a) {
        a.rows = P.E.evaluate(P.tables[CHANGES], { filters: a.filters, sort: [] });
        return a;
      });
    }
    /* The changes inside genes with a junction at both edges, in the order of the
     * table of the changes, without those that are counted apart. */
    var allInside = false;
    function junctionChanges() {
      var out = [], r, apart = {};
      if (!built(CHANGES)) { return out; }
      changesApart().forEach(function (a) { a.rows.forEach(function (n) { apart[n] = true; }); });
      for (r = 0; r < P.tables[CHANGES].rows; r++) {
        if (P.isWord(column(CHANGES, "region").cell(r)) || column(CHANGES, "junction").cell(r) !== rules.junction_both || apart[r]) { continue; }
        out.push({ place: num(column(CHANGES, "place").cell(r)), region: column(CHANGES, "region").cell(r), state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r), copies: copiesInside(column(CHANGES, "copies").cell(r)) });
      }
      return out.sort(function (a, b) { return a.place - b.place; });
    }
    function hypothesisText(k, n) {
      var entry = fill(words.hypothesis_entry, { key: k, n: n });
      return k === P.specs[HYP].choice.start ? fill(words.hypothesis_start, { entry: entry }) : entry;
    }
    function width(node) { return Math.max(640, node.clientWidth - 30); }

    function openChange(c) {
      if (!c) { return; }
      openChromosome(c.chrom, true);
    }

    /* ----------------------------------------------------- one chromosome */

    function chromosomeData(name, done) {
      all([genomeData, function (d) { load([fileOf("chrom", name)], d); }, function (d) { columnsOf(REGIONS, REGION_COLUMNS, d); },
           function (d) { columnsOf(CHANGES, changeColumns(), d); }, function (d) { columnsOf(ALONE, ALONE_COLUMNS, d); }, function (d) { columnsOf(ARMS, armCells().map(function (c) { return c.column; }).concat(P.specs[ARMS] && built(ARMS) ? P.specs[ARMS].final_columns : []), d); }], done);
    }
    /* The stretches with one allele of a chromosome, for the bar under its tracks. */
    var ALONE_COLUMNS = ["chrom", "start", "end", "stretch", "kind", "copies", "cells"];
    function aloneOn(name) {
      if (!holds(ALONE, ALONE_COLUMNS)) { return []; }
      var out = [];
      for (var r = 0; r < P.tables[ALONE].rows; r++) {
        if (column(ALONE, "chrom").cell(r) !== name) { continue; }
        var n = num(column(ALONE, "copies").cell(r));
        out.push({ start: num(column(ALONE, "start").cell(r)), end: num(column(ALONE, "end").cell(r)), copies: { n: n, one_parent: n === 2 },
          says: fill(rules.label.one_allele_says, { kind: column(ALONE, "kind").cell(r), place: column(ALONE, "stretch").cell(r), cells: column(ALONE, "cells").cell(r) }) });
      }
      return out;
    }
    function armCells() {
      return (rules.arm_columns || []);
    }
    var sitesHeld = {};
    function sitesOn(name) {
      if (!sitesHeld[name]) {
        if (!P.drawn["chrom:" + name]) { return []; }
        var held = P.drawn["chrom:" + name].sites || { pos: [], share: [] }, at = 0;
        sitesHeld[name] = held.pos.map(function (step, i) { at += step; return { pos: at, share: held.share[i] / UNITS }; });
      }
      return sitesHeld[name];
    }
    function callOf(region) {
      if (!holds(REGIONS, ["call"])) { return null; }
      var r = P.tables[REGIONS].rowOf(region);
      return r < 0 ? null : column(REGIONS, "call").cell(r);
    }
    /* A cell of the columns that say the copies of a region (region_copies.py). */
    function regionSays(region, name) {
      if (!holds(REGIONS, [name])) { return null; }
      var r = P.tables[REGIONS].rowOf(region);
      return r < 0 ? null : column(REGIONS, name).cell(r);
    }
    function stateOf(region) { var c = callOf(region); return c === null ? "not assessed" : rules.call[c] || "not assessed"; }
    /* The changes inside a region, whether or not the region reads one as a whole. */
    function innerOf(region) {
      return changesIn(region).map(function (r) { return { state: column(CHANGES, "state").cell(r), text: column(CHANGES, "change").cell(r), copies: copiesInside(column(CHANGES, "copies").cell(r)) }; });
    }
    function regionsOn(name, reference) {
      return base().regions.filter(function (g) { return g[reference] && g[reference][0] === name; });
    }
    /* The regions of a chromosome in the order of the genome: a region counts by
     * its place on either reference. */
    function regionsOf(name) {
      return base().regions.filter(function (g) { return (g.hg38 || g.t2t)[0] === name || (g.t2t || g.hg38)[0] === name; });
    }
    function chromosomeDrawing(name, w) {
      var c = base().hg38[name], arms = armRows(name), ends = [];
      eventsInView(false).forEach(function (e) { [e.a, e.b].forEach(function (s) { if (s.chrom === name) { ends.push({ key: e.key, name: e.name, place: s }); } }); });
      var there = {}, small = useSmall(name), of = highlighted(name);
      arms.forEach(function (a) { if (a.arm === "p" || a.arm === "q") { there[a.arm] = true; } });
      return D.chromosome({ chrom: c, rules: rules, width: w, key: key(), title: fill(words.drawing_chromosome, { name: name.replace(/^chr/, "") }) + ". " + chosenWords(),
        depth: small ? fineBins(name) : depthBins(name), small: small, copiesAt: copiesAt, levelOf: levelOf, segments: segmentRows(name), sites: sitesOn(name), region: (gene || {}).region, oneAllele: aloneOn(name),
        twoRead: ((P.drawn["chrom:" + name] || {}).two_read || []).map(function (b) { return { start: b[0], end: b[1], value: b[2], low: b[3], high: b[4] }; }),
        regions: regionsOn(name, "hg38").map(function (g) {
          var mine = [];
          of.forEach(function (d) { if (d.region === g.name && !mine.some(function (m) { return m.gene === d.gene; })) { mine.push(d); } });
          return { name: g.name, start: g.hg38[1], end: g.hg38[2], drivers: mine, call: regionSays(g.name, "copies_here_said"), inner: innerOf(g.name) };
        }),
        ends: ends, empty: ["p", "q"].filter(function (a) { return !there[a]; }), no_copies: noSegments(name) });
    }
    /* Which size of bin a chromosome is drawn with: the small ones where the run
     * counted them and the reader did not choose otherwise. */
    function useSmall(name) { return smallBins && !!((P.drawn["chrom:" + name] || {}).fine); }
    /* The line of the bins: how many dots, the switch, and whether the small ones
     * scatter more than one copy makes. */
    function binLine(name) {
      var there = !!((P.drawn["chrom:" + name] || {}).fine), small = useSmall(name), n = (small ? fineBins(name) : depthBins(name)).length, step = Math.abs((levelOf(3) || 0) - (levelOf(2) || 0)), scatter = (P.drawn.base.fine || {}).scatter;
      if (!n) { return []; }
      function pick(on, text) {
        return el("button", { type: "button", "data-act": on ? "bins-small" : "bins-large", "aria-pressed": small === on ? "true" : "false", disabled: on && !there ? "disabled" : null, title: on && !there ? words.no_small_bins : null, text: text,
          onclick: function () { smallBins = on; drawChromosome(); } });
      }
      return [el("span", { class: "text-muted", "data-dots": n, text: fill(words.dots_of_depth, { n: P.thousands(n) }) }), el("span", { class: "cr-segment cr-bins" }, [pick(false, words.bins_large), pick(true, words.bins_small)]),
        small && scatter && step && scatter > step ? el("span", { class: "cr-gap", "data-noisy": "yes", text: fill(words.small_bins_noisy, { scatter: scatter, step: Math.round(step * 100) / 100 }) }) : null].filter(Boolean);
    }
    function openChromosome(name, scroll) {
      if (!drawings.files.chrom || !drawings.files.chrom[name]) { return; }
      var other = chrom !== name;
      chrom = name;
      if (other) { gene = null; exon = null; }
      if (scroll) { into("chromosome"); }
      drawGenome(); drawChromosome(); drawGene();
    }
    function drawChromosome() {
      panel("chromosome").forEach(function (node) {
        if (!visible(node)) { return; }
        if (!built(HYP) || !ready) { clear(node); return; }
        if (!chrom) {
          genomeData(function (problem) {
            if (problem) { nothing(node, "data/" + problem); return; }
            if (startChromosome()) { drawChromosome(); } else { clear(node); }
          });
          return;
        }
        var name = chrom;
        chromosomeData(name, function (problem) {
          if (problem) { nothing(node, "data/" + problem); return; }
          if (name !== chrom) { return; }
          clear(node);
          var names = P.drawn.base.references.hg38.map(function (c) { return c.name; }).filter(function (n) { return drawings.files.chrom[n]; }), at = names.indexOf(name);
          function step(by) { openChromosome(names[(at + by + names.length) % names.length], false); }
          node.appendChild(el("div", { class: "cr-line" }, [el("h3", { "data-chrom": name, text: fill(words.drawing_chromosome, { name: name.replace(/^chr/, "") }) }),
            el("span", { class: "text-muted", text: chosenWords() })].concat(binLine(name), [
            el("span", { class: "cr-right" }, [drawingSwitch("chromosome:" + name),
              el("button", { type: "button", class: "cr-button", "data-act": "previous", text: words.previous, onclick: function () { step(-1); } }),
              el("button", { type: "button", class: "cr-button", "data-act": "next", text: words.next, onclick: function () { step(1); } })])])));
          driverRows(name, drawChromosome).forEach(function (n) { if (n) { node.appendChild(n); } });
          if (!armRows(name).length && !depthBins(name).length) { node.appendChild(el("p", { class: "cr-empty", "data-status": "no data", text: words.chromosome_no_data })); }
          else { node.appendChild(armTable(name)); }
          var made = chromosomeDrawing(name, width(node)), box = svgBox(made.svg);
          go(box, open);
          node.appendChild(box);
          node.appendChild(reader(box, made, name));
          node.appendChild(el("div", { class: "cr-genes", role: "group", "aria-label": words.genes_here }, regionsOf(name).map(function (g) {
            var d = highlighted(name).filter(function (x) { return x.region === g.name; })[0], inner = innerOf(g.name);
            return el("button", { type: "button", "data-region": g.name, "data-state": stateOf(g.name), "data-driver": d ? d.state : null, "aria-pressed": g.name === (gene || {}).region ? "true" : "false",
              style: d ? "border-color:" + D.copyColour(rules, d.copies) + ";color:" + D.copyColour(rules, d.copies, "ink") + ";font-weight:700" : null,
              "data-inner": inner.length || null, "data-copies": numberOf(copiesOfRegion(g.name)), title: [regionSays(g.name, "copies_here_said") || words.not_read].concat(inner.map(function (c) { return c.text; })).join("; "), onclick: function () { openGene(g.name, null, true); } },
              [(d ? ARROW[d.state] + " " : "") + g.name.split(",").join(", ") + " ", el("small", { text: numberOf(copiesOfRegion(g.name)) }), !d && inner.length ? el("i", { class: "cr-inner", style: "background:" + D.copyColour(rules, inner[0].copies) }) : null]); })));
        });
      });
    }
    /* The chromosome the level starts on: that of the first change. Which one it is
     * is known once the data of the genome are loaded (genomeData); asked before,
     * the answer would be kept for good. */
    function startChromosome() {
      if (!chrom) {
        var c = changesNow()[0], names = Object.keys(drawings.files.chrom || {});
        chrom = c && drawings.files.chrom[c.chrom] ? c.chrom : names[0] || null;
      }
      return chrom;
    }
    /* One row for each arm: its cells under the chosen hypothesis. */
    function armTable(name) {
      var cells = armCells(), rows = armRows(name), body = ["p", "q"].map(function (arm) {
        var held = rows.filter(function (a) { return a.arm === arm; })[0];
        if (!held) {
          return el("tr", { "data-arm": arm, class: "cr-none" }, [el("td"), el("th", { scope: "row", text: name.replace(/^chr/, "") + arm }), el("td", { colspan: cells.length, text: rules.label.arm_not_assessed })]);
        }
        var state = column(ARMS, "state_against_expected").cell(held.row), own = copiesOfRow(ARMS, held.row);
        return el("tr", { "data-arm": arm, "data-state": state }, [el("td", {}, [tickOf(ARMS, held.row)]), el("th", { scope: "row", text: name.replace(/^chr/, "") + arm })].concat(
          cells.map(function (c, i) {
            var td = el("td", { "data-column": c.column, title: (P.specs[ARMS].meanings || {})[c.column] || "", text: column(ARMS, c.column).cell(held.row) });
            if (!i) {
              td.setAttribute("data-copies", D.copyKey(own, true));
              if (state !== "unchanged") { td.style.color = D.copyColour(rules, own, "ink", true); td.style.fontWeight = "600"; td.textContent += ", " + state; }
              else if (own.expected === 1 && own.n === 1 && name === rules.x_chromosome) { td.textContent += ", " + words.one_x; }
              segmentRows(name).filter(function (s) { return s.start < held.end && s.end > held.start && D.copyKey(s.copies, true) !== D.copyKey(own, true); }).forEach(function (s) {
                td.appendChild(el("span", { class: "cr-part-of", "data-part-copies": D.copyKey(s.copies, true), style: "color:" + D.copyColour(rules, s.copies, "ink", true), text: "; " + fill(words.part_of_arm, {
                  copies: s.copies.one_parent ? words.copies_one_parent : (s.copies.n === null ? "?" : s.copies.n) + " " + (s.copies.n === 1 ? words.copy_one : words.copies), from: Math.round(Math.max(s.start, held.start) / 1e6), to: Math.round(Math.min(s.end, held.end) / 1e6) }) }));
              });
            }
            return td;
          })));
      });
      return el("table", { class: "cr-arms" }, [el("thead", {}, [el("tr", {}, [el("th"), el("th", { scope: "col", text: words.arm })].concat(cells.map(function (c) { return el("th", { scope: "col", text: c.heading }); })))]), el("tbody", {}, body)]);
    }
    /* The place under the pointer and what was measured there. */
    function reader(box, made, name) {
      var line = el("p", { class: "cr-readout", role: "status", text: words.read_hint }), svg = box.firstChild;
      var bins = useSmall(name) ? fineBins(name) : depthBins(name), sites = sitesOn(name), bands = base().hg38[name].bands;
      function near(list, at, place) {
        var best = null, far = Infinity;
        list.forEach(function (x) { var d = Math.abs(at(x) - place); if (d < far) { far = d; best = x; } });
        return best && far * made.perBase < 6 ? best : null;
      }
      box.addEventListener("mousemove", function (ev) {
        var frame = svg.getBoundingClientRect(), scale = Number(svg.getAttribute("data-width")) / frame.width, x = (ev.clientX - frame.left) * scale;
        if (x < made.left || x > made.right) { line.textContent = words.read_hint; return; }
        var place = (x - made.left) / made.perBase, b = near(bins, function (v) { return (v.start + v.end) / 2; }, place), s = near(sites, function (v) { return v.pos; }, place);
        var band = bands.filter(function (v) { return place >= v[0] && place < v[1]; })[0];
        line.textContent = name + ":" + D.thousands(place) + (band ? ", " + name.replace(/^chr/, "") + band[2] : "") + "; " + ((copiesAt(name, place) || {}).n === undefined ? "" : words.copies + " " + (copiesAt(name, place).n === null ? "?" : copiesAt(name, place).n) + "; ") + rules.label.depth + " " + (b ? Math.round(b.value * 1000) / 1000 : words.nothing_here) + "; " +
          rules.label.share + " " + (s ? s.share + " at " + D.thousands(s.pos) : words.nothing_here);
      });
      box.addEventListener("mouseleave", function () { line.textContent = words.read_hint; });
      return line;
    }

    /* ----------------------------------------------------------- one gene */

    var INNER_COLUMNS = ["region", "chrom", "start", "end", "call", "copy_number", "copies_expected", "exons", "transcript_gene", "junction_match", "junction_reads", "junction_molecules", "default_view", "outside_default_view_because"];
    var REPEAT_COLUMNS = ["row_id", "kind", "gene", "chrom", "start", "end", "length", "reads", "default_view"];
    function placeOf(region) { return base().regions.filter(function (g) { return g.name === region; })[0] || null; }
    function geneData(region, done) {
      load([fileOf("base"), fileOf("index")], function (problem) {
        var g = problem ? null : placeOf(region), t = g && g.t2t ? g.t2t[0] : null, h = g && g.hg38 ? g.hg38[0] : t;
        if (!g) { done(problem || region); return; }
        all([genomeData, function (d) { load([fileOf("chrom", t || h), fileOf("genes", t || h), fileOf("chrom", h), fileOf("genes", h)], d); },
             function (d) { columnsOf(REGIONS, REGION_COLUMNS.concat(["chrom", "start", "end", "median_log2"], built(REGIONS) ? P.specs[REGIONS].final_columns : []), d); },
             function (d) { columnsOf(CHANGES, changeColumns(), d); },
             function (d) { columnsOf(INNER, INNER_COLUMNS, d); }, function (d) { columnsOf(REPEATS, REPEAT_COLUMNS, d); }, pageData], done);
      });
    }
    /* The genes of a region: those its name names that have exons there, or
     * every gene with exons there where it names none. */
    function genesOf(region) {
      var g = placeOf(region);
      if (!g || !g.t2t) { return []; }
      var held = P.drawn["genes:" + g.t2t[0]] || {}, tokens = region.toUpperCase().split(/[\/+,_]/);
      var there = Object.keys(held).filter(function (n) {
        var e = held[n].t2t;
        return e && Math.min.apply(null, e.starts) < g.t2t[2] && Math.max.apply(null, e.ends) > g.t2t[1];
      }).sort(function (a, b) { return Math.min.apply(null, held[a].t2t.starts) - Math.min.apply(null, held[b].t2t.starts); });
      var named = there.filter(function (n) { return tokens.indexOf(n.toUpperCase()) >= 0; });
      return named.length ? named : [];
    }
    function neighbours(region) {
      var g = placeOf(region), held = P.drawn["genes:" + g.t2t[0]] || {};
      return Object.keys(held).filter(function (n) { var e = held[n].t2t; return e && Math.min.apply(null, e.starts) < g.t2t[2] && Math.max.apply(null, e.ends) > g.t2t[1]; })
        .map(function (n) { return Object.assign({ name: n }, held[n].t2t); });
    }
    function binsOf(region) {
      var g = placeOf(region), held = g && g.t2t ? ((P.drawn["chrom:" + g.t2t[0]] || {}).bins || {})[region] : null, at = 0;
      if (!held) { return []; }
      return held.start.map(function (step, i) {
        at += step;
        function value(list) { var v = list[i]; return v === null || v === undefined ? null : v / UNITS; }
        return { start: at, end: at + held.size[held.size.length === 1 ? 0 : i], own: value(held.own), against: value(held.against), depth: held.depth[i] === null ? null : held.depth[i] / 100,
                 mates: held.mates.map(value) };
      });
    }
    function overlap(a, b) { return a.start < b.end && a.end > b.start; }

    /* The brackets of a region: its segments, and the duplications the callers
     * found in it on the same reference. */
    function bracketsOf(region, only) {
      var out = [], g = placeOf(region), r;
      function get(id, n) { return column(id, n).cell(r); }
      if (built(INNER)) {
        for (r = 0; r < P.tables[INNER].rows; r++) {
          if (get(INNER, "region") !== region || (get(INNER, "default_view") !== "yes" && !only)) { continue; }
          var state = rules.call[get(INNER, "call")] || "not assessed", junction = get(INNER, "junction_match"), shown = get(INNER, "default_view") === "yes";
          var part = partOf(region, get(INNER, "copy_number"), get(INNER, "copies_expected")), said = part === null ? words.copies_not_settled : part + " " + words.copies;
          out.push({ start: num(get(INNER, "start")), end: num(get(INNER, "end")), state: state, shown: shown, copies: copiesInside(part === null ? "" : part), part: part,
            label: state + ", " + said + (P.isWord(junction) ? "" : ", " + junction + ", " + get(INNER, "junction_reads") + " " + words.reads),
            title: get(INNER, "region") + ": " + state + ", exons " + get(INNER, "exons") + "; " + said + "; junction: " + junction + ", reads " + get(INNER, "junction_reads") +
              ", molecules " + get(INNER, "junction_molecules") + (shown ? "" : "; " + get(INNER, "outside_default_view_because")) });
        }
      }
      if (built(REPEATS)) {
        for (r = 0; r < P.tables[REPEATS].rows; r++) {
          var index = ((P.drawn.index || {})[REPEATS] || {})[P.tables[REPEATS].key(r)];
          if (index === undefined || get(REPEATS, "default_view") !== "yes" || !g.t2t || get(REPEATS, "chrom") !== g.t2t[0] || get(REPEATS, "kind") === rules.hg38_part) { continue; }
          var from = num(get(REPEATS, "start")) - 1, to = num(get(REPEATS, "end"));
          if (to === null || to <= from) { to = from + (num(get(REPEATS, "length")) || 1); }
          if (overlap({ start: from, end: to }, { start: g.t2t[1], end: g.t2t[2] })) {
            out.push({ start: from, end: to, state: "gain", shown: true, copies: { n: 3, one_parent: false }, label: words.duplication + ", " + D.bases(to - from) + ", " + get(REPEATS, "reads") + " " + words.reads,
                       title: words.duplication + ", " + D.bases(to - from) + ", " + get(REPEATS, "reads") + " " + words.reads });
          }
        }
      }
      return out;
    }

    /* The copies of a region under the chosen hypothesis, as the table of the regions
     * says them: the heading, the buttons, the tab of the genes and the drawings read
     * them here. */
    function copiesOfRegion(region) {
      var here = regionSays(region, "copies_here");
      if (here === null) { return null; }
      var n = num(here), minor = num(regionSays(region, "copy_number_minor_copies")), same = n !== null && n === num(regionSays(region, "copy_number_total_copies"));
      return { n: n, minor: same ? minor : null, expected: num(regionSays(region, "copies_here_expected")), one_parent: same && n === 2 && minor === 0 };
    }
    function numberOf(c) { return c && c.n !== null ? String(c.n) : "?"; }
    function binsInCopies(region, brackets) {
      var whole = copiesOfRegion(region), inner = brackets.filter(function (b) { return b.label.indexOf(words.duplication) !== 0; });
      return binsOf(region).map(function (b) { return Object.assign(b, { copies: (inner.filter(function (x) { return overlap(x, b); })[0] || { copies: whole }).copies }); });
    }

    function exonModel(region, name) {
      var g = placeOf(region), both = (P.drawn["genes:" + g.t2t[0]] || {})[name], on = both.t2t, other = both.hg38, brackets = bracketsOf(region), bins = binsInCopies(region, brackets), whole = copiesOfRegion(region);
      var same = !!other && other.starts.length === on.starts.length, sites = same ? sitesOn(other.chrom) : [];
      var exons = on.starts.map(function (start, i) {
        var e = { n: i + 1, start: start, end: on.ends[i], size: on.ends[i] - start };
        e.bins = bins.filter(function (b) { return overlap(b, e); });
        e.short = e.bins.length > 0 && e.size < e.bins[0].end - e.bins[0].start;
        e.sites = same ? sites.filter(function (s) { return s.pos > other.starts[i] && s.pos <= other.ends[i]; }) : [];
        var over = brackets.filter(function (b) { return overlap(b, e); })[0];
        e.state = over ? over.state : "unchanged";
        e.copies = over && over.label.indexOf(words.duplication) !== 0 ? over.copies : whole;
        e.own = D.median(e.bins.map(function (b) { return b.own; }));
        var mates = e.bins.length ? e.bins[0].mates.map(function (_m, k) { return D.median(e.bins.map(function (b) { return b.mates[k]; })); }) : [];
        e.title = D.exonName(rules, on, e.n) + ", " + D.bases(e.size) + "; " + rules.label.depth + " " + (e.own === null ? rules.label.no_bin : Math.round(e.own * 1000) / 1000) +
          (e.short ? " (" + rules.label.exon_short + ")" : "") + "; " + rules.label.run_mates + " " + (mates.map(function (m) { return m === null ? "none" : Math.round(m * 100) / 100; }).join(", ") || "none") +
          "; " + (e.sites.length ? e.sites.length + " " + words.allele_sites : rules.label.no_sites);
        return e;
      });
      brackets.forEach(function (b) {
        var hit = exons.filter(function (e) { return overlap(b, e); }).map(function (e) { return e.n; });
        if (hit.length) { b.from = Math.min.apply(null, hit); b.to = Math.max.apply(null, hit); b.label = (b.from === b.to ? fill(rules.label.exon, { n: b.from }) : fill(rules.label.exons, { from: b.from, to: b.to })) + ", " + b.label; }
      });
      /* Why the drawing has no allele sites: none in the gene, none in its exons, or the
       * exons of the two references cannot be told one from the other. */
      var ends = same ? [Math.min.apply(null, other.starts), Math.max.apply(null, other.ends)] : null, inGene = !!ends && sites.some(function (s) { return s.pos > ends[0] && s.pos <= ends[1]; });
      var none = !same ? fill(rules.label.sites_not_given, { t2t: on.starts.length, hg38: other ? other.starts.length : 0 }) : inGene ? rules.label.no_sites_exons : rules.label.no_sites_gene;
      return { on: on, other: other, same: same, exons: exons, brackets: brackets, noSites: none };
    }

    /* The drawings of a gene: exon by exon at equal width, then at true scale; a
     * region without a gene at true scale by its bins. */
    function geneDrawings(region, name, w, picked) {
      var g = placeOf(region), bins = binsInCopies(region, bracketsOf(region)), out = [], none = noCopiesOf(region);
      if (!g.t2t) { return [D.stretch({ no_copies: none, start: g.hg38[1], end: g.hg38[2], bins: [], genes: [], none: rules.label.no_bins, reference: "GRCh38", rules: rules, width: w, title: region })]; }
      /* A gene without exons there, as a saved selection may name one: the
       * stretch of the region is drawn. */
      if (!name || !((P.drawn["genes:" + g.t2t[0]] || {})[name] || {}).t2t) {
        return [D.stretch({ no_copies: none, start: g.t2t[1], end: g.t2t[2], bins: bins, genes: neighbours(region), brackets: bracketsOf(region), none: rules.label.no_bins, reference: "T2T-CHM13",
          rules: rules, width: w, title: region, tall: true })];
      }
      var m = exonModel(region, name), low = Math.min.apply(null, m.on.starts), high = Math.max.apply(null, m.on.ends), around = Math.max(1000, (high - low) * 0.02);
      out.push(D.geneExons({ no_copies: none, name: name, gene: m.on, rules: rules, width: w, title: name + ", " + m.on.transcript, chosen: picked, exons: m.exons, noSites: m.noSites, brackets: m.brackets.filter(function (b) { return b.from; }) }));
      out.push(D.stretch({ no_copies: none, start: low - around, end: high + around, bins: bins.filter(function (b) { return overlap(b, { start: low - around, end: high + around }); }), genes: [Object.assign({ name: name }, m.on)],
        brackets: m.brackets, reference: "T2T-CHM13", rules: rules, width: w, title: name }));
      return out;
    }

    function openGene(region, name, scroll) {
      var g = placeOf(region);
      if (!g) { return; }
      var at = (g.hg38 || g.t2t)[0];
      gene = { region: region, name: name };
      exon = null;
      if (scroll) { into("gene"); }
      if (at !== chrom && drawings.files.chrom[at]) { chrom = at; drawGenome(); }
      drawChromosome();
      drawGene(scroll);
    }
    function drawGene(scroll) {
      panel("gene").forEach(function (node) {
        if (!visible(node)) { return; }
        if (!gene || !ready) { clear(node); node.classList.add("cr-shut"); return; }
        var want = gene;
        geneData(want.region, function (problem) {
          if (problem) { nothing(node, "data/" + problem); return; }
          if (want !== gene) { return; }
          node.classList.remove("cr-shut");
          var region = want.region, names = genesOf(region), name = names.indexOf(want.name) >= 0 ? want.name : names[0] || "", row = built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1, g = placeOf(region);
          want.name = name;
          var id = "gene:" + region + "|" + name, m = name ? exonModel(region, name) : null;
          clear(node);
          node.appendChild(el("div", { class: "cr-line" }, [el("h3", { "data-gene": name || region, "data-copies": numberOf(copiesOfRegion(region)) }, [el("em", { text: name || region.split(",").join(", ") }), ": " + (row < 0 ? words.not_read : regionSays(region, "copies_here_said")) + partsSaid(m)]),
            el("span", { class: "text-muted", text: m ? fill(words.gene_line, { transcript: m.on.transcript, n: m.on.starts.length, strand: m.on.strand }) : rules.label.no_gene }),
            el("span", { class: "cr-right" }, [drawingSwitch(id)])]));
          if (row >= 0) { node.appendChild(el("p", { class: "cr-about", "data-measured": region, text: measuredLine(region) })); }
          node.appendChild(findingLine(region));
          if (names.length > 1) {
            node.appendChild(el("div", { class: "cr-genes" }, names.map(function (n) {
              return el("button", { type: "button", "data-gene-pick": n, "aria-pressed": n === name ? "true" : "false", text: n, onclick: function () { openGene(region, n, false); } }); })));
          }
          geneDrawings(region, name, width(node), exon).forEach(function (d) { var box = svgBox(d.svg); go(box, open); node.appendChild(box); });
          if (m) {
            if (m.exons.some(function (e) { return e.sites.length > 0; })) { node.appendChild(el("p", { class: "cr-about", text: rules.label.sites_by_number })); }
            node.appendChild(exonLine(m, g.t2t[0], region));
          }
          if (scroll) { node.scrollIntoView({ block: "start", behavior: "instant" }); }
        });
      });
    }
    /* The exons with copies of their own, after those of the gene. */
    function partsSaid(m) {
      return (m ? m.brackets : []).filter(function (b) { return b.from && b.part !== undefined; }).map(function (b) {
        return "; " + fill(words.exons_have, { exons: b.from === b.to ? fill(rules.label.exon, { n: b.from }) : fill(rules.label.exons, { from: b.from, to: b.to }), copies: b.part === null ? words.copies_not_settled : b.part + " " + words.copies });
      }).join("");
    }
    /* What was measured of a region, under which hypothesis, and how it reads against its
     * own chromosome. */
    function measuredLine(region) {
      var h = built(HYP) ? P.tables[HYP].rowOf(key()) : -1, measured = regionSays(region, "copies_measured_here"), out = [];
      out.push(num(measured) === null ? words.here_no_measure : fill(words.here_measured, { copies: measured }));
      if (h >= 0) { out.push(fill(words.here_hypothesis, { key: key(), karyotype: column(HYP, "iscn_karyotype").cell(h) })); }
      out.push(fill(words.here_whole_gene, { reading: regionSays(region, "against_own_chromosome") }));
      return out.join(" ");
    }
    /* What can be included of a region: each change found inside it, by its name;
     * the region itself only where it reads a change as a whole. */
    function changesIn(region) {
      var out = [], r;
      if (!built(CHANGES)) { return out; }
      for (r = 0; r < P.tables[CHANGES].rows; r++) { if (column(CHANGES, "region").cell(r) === region) { out.push(r); } }
      return out;
    }
    function findingsOf(region) {
      var out = changesIn(region).map(function (r) { return { table: CHANGES, row: r, text: column(CHANGES, "change").cell(r) }; });
      var r = built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1, state = stateOf(region);
      if (!out.length && r >= 0 && state !== "unchanged" && state !== "not assessed") { out.push({ table: REGIONS, row: r, text: region.split(",").join(", ") + ": " + regionSays(region, "against_own_chromosome") }); }
      return out;
    }
    function findingLine(region) {
      var found = findingsOf(region);
      return el("div", { class: "cr-line cr-findings" }, [el("span", { class: "text-muted", text: words.finding })].concat(found.length
        ? found.map(function (f) { return el("span", { class: "cr-finding", "data-finding": f.table }, [stateOfRow(f.table, f.row), " ", el("strong", { text: f.text })]); })
        : [el("span", { class: "cr-none", text: words.no_finding_here })]));
    }

    /* The line of an exon that was clicked. */
    function exonLine(m, name, region) {
      var e = m.exons.filter(function (x) { return x.n === exon; })[0];
      if (!e) { return el("p", { class: "cr-exon text-muted", text: words.exon_hint }); }
      var over = m.brackets.filter(function (b) { return overlap(b, e); }).map(function (b) { return b.label; });
      var depth = D.median(e.bins.map(function (b) { return b.depth; })), pages = pagesNear(name, e);
      var row = P.tables[REGIONS] && built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1;
      return el("div", { class: "cr-exon", "data-exon": e.n }, [el("strong", { text: D.exonName(rules, m.on, e.n) }), el("span", { text: name + ":" + D.thousands(e.start + 1) + "-" + D.thousands(e.end) + " (T2T-CHM13)" }),
        el("span", { text: D.bases(e.size) }), el("span", {}, [words.depth + " ", el("strong", { text: depth === null ? rules.label.no_bin : String(depth) })]),
        el("span", {}, ["log2 ", el("strong", { text: e.own === null ? rules.label.no_bin : String(Math.round(e.own * 1000) / 1000) })]),
        el("span", { text: over.length ? over.join("; ") : fill(words.gene_has, { copies: row < 0 ? words.not_read : regionSays(region, "copies_here_said") }) }),
        el("span", { text: e.sites.length ? e.sites.length + " " + words.allele_sites + ": " + e.sites.slice(0, 12).map(function (s) { return s.share; }).join(", ") : rules.label.no_sites })]
        .concat(pages.length ? pages.map(function (p) { return el("a", { href: p.href, target: "_blank", rel: "noopener", "data-act": "igv", text: words.igv + " (" + p.of + ")" }); }) : [el("span", { class: "text-muted", text: words.no_igv })]));
    }

    /* ------------------------------------------------------- pages of the rows */

    var pageRows = null;
    function linksOf(id) { return Object.keys((P.specs[id] || {}).links || {}).map(function (n) { return [n, P.specs[id].links[n]]; }); }
    var PAGES = ["junctions"];
    function pageData(done) {
      all(PAGES.filter(built).map(function (id) {
        var names = [];
        linksOf(id).forEach(function (l) { names = names.concat([l[0]], l[1].chromosome ? [l[1].chromosome] : [], l[1].positions); });
        return function (d) { columnsOf(id, names, d); };
      }), done);
    }
    /* The pages of the alignments whose place lies in an exon or close to it;
     * junctions lie on T2T-CHM13, as the exons drawn do. */
    function pagesNear(name, e) {
      if (!pageRows) {
        var found = [];
        PAGES.filter(built).forEach(function (id) {
          linksOf(id).forEach(function (l) {
            var page = column(id, l[0]), where = l[1].chromosome ? column(id, l[1].chromosome) : null;
            for (var r = 0; where && r < P.tables[id].rows; r++) {
              if (!P.hasPage(l[1], page.cell(r))) { continue; }
              var place = l[1].positions.map(function (c) { return num(column(id, c).cell(r)); }).filter(function (x) { return x !== null; })[0];
              found.push({ chrom: where.cell(r), pos: place, href: P.pageAddress(l[1], page.cell(r), where.cell(r), String(place)), of: P.tables[id].key(r) });
            }
          });
        });
        pageRows = found;
      }
      return pageRows.filter(function (p) { return p.chrom === name && p.pos >= e.start - rules.edge_near_bp && p.pos <= e.end + rules.edge_near_bp; }).slice(0, 4);
    }

    /* ---------------------------------------------------------- the circle */

    function drawCircle() {
      panel("circle").forEach(function (node) {
        if (!visible(node)) { return; }
        if (!built(EVENTS)) { clear(node); node.classList.add("cr-shut"); return; }
        if (!ready) { nothing(node, words.drawing_no_data + " " + missing()); return; }
        genomeData(function (problem) {
          if (problem) { nothing(node, "data/" + problem); return; }
          /* it stands beside the rows of the events, under their one line of controls */
          if (P.frames[EVENTS] && P.frames[EVENTS].besides !== node.parentNode) { P.frames[EVENTS].besides.insertBefore(node, P.frames[EVENTS].besides.firstChild); }
          var frame = P.frames[EVENTS], made = circleDrawing(window.innerWidth < 1400 ? 216 : 340, { chosen: frame ? frame.picked : null }), n = viewRows().length, on = eventsInView(false).length;
          clear(node);
          node.appendChild(drawingSwitch("circle"));
          var box = svgBox(made.svg);
          go(box, open);
          node.appendChild(box);
          node.appendChild(el("p", { class: "cr-about", text: fill(words.circle_count, { n: P.thousands(on), m: P.thousands(n) }) }));
        });
      });
    }

    /* ----------------------------------------------------------- an event */

    function modelOf(table, k) {
      var n = ((P.drawn.index || {})[table] || {})[k];
      return n === undefined ? null : P.drawn["events:" + Math.floor(n / rules.events_per_file)][n % rules.events_per_file];
    }
    function eventData(table, k, done) {
      load([fileOf("base"), fileOf("index")], function (problem) {
        var n = problem ? undefined : ((P.drawn.index || {})[table] || {})[k];
        if (n === undefined) { done(problem || (table === EVENTS ? "nothing" : null)); return; }
        var file = Math.floor(n / rules.events_per_file);
        load([["events:" + file, drawings.files.events[file]]], function (failed) {
          if (failed) { done(failed); return; }
          var where = {};
          modelOf(table, k).ends.forEach(function (e) { where[e.chrom] = 1; });
          all([function (d) { load(Object.keys(where).map(function (c) { return fileOf("genes", c); }).filter(Boolean), d); },
               function (d) { columnsOf(table, table === EVENTS ? SIDES : REPEAT_COLUMNS, d); }], done);
        });
      });
    }
    function eventDrawing(table, k, w) {
      var m = modelOf(table, k), genes = {};
      m.ends.forEach(function (e) {
        var held = P.drawn["genes:" + e.chrom] || {};
        genes[e.chrom] = {};
        Object.keys(held).forEach(function (n) { if (held[n][m.reference]) { genes[e.chrom][n] = held[n][m.reference]; } });
      });
      return D.event({ model: m, chroms: base()[m.reference], genes: genes, rules: rules, width: w, title: eventTitle(table, k) });
    }
    function eventTitle(table, k) { return eventName(table, P.tables[table].rowOf(k)); }

    function eventPanel(frame) {
      var part = frame.root.closest(".cr-part");
      return part ? part.querySelector('.cr-panel[data-panel="event"]') : null;
    }
    /* The row of a table of events that was opened: its drawing, its molecules by
     * caller, every field, and what the reader writes of it. */
    function openRow(frame, row) {
      var node = eventPanel(frame), id = frame.spec.id, k = P.tables[id].key(row);
      openedRow[id] = k;
      if (id === EVENTS) { drawCircle(); }
      if (!node) { return; }
      eventData(id, k, function (problem) {
        if (openedRow[id] !== k) { return; }
        clear(node);
        node.setAttribute("data-row", k);
        function get(n) { return column(id, n).cell(row); }
        var model = !problem && ready ? modelOf(id, k) : null, drawn = model && model.kind !== "not drawn";
        node.appendChild(el("div", { class: "cr-line" }, [el("h3", {}, [el("em", { text: eventName(id, row) })]),
          remarkOfRow(id, get),
          el("span", { class: "text-muted", text: lineOf(id, get) }),
          el("span", { class: "cr-right" }, [drawn ? drawingSwitch("event:" + id + "|" + k) : null,
            el("span", { class: "cr-field" }, [words.finding + " ", stateOfRow(id, row)])])]));
        if (drawn) { var box = svgBox(eventDrawing(id, k, width(node)).svg); go(box, open); node.appendChild(box); }
        else { node.appendChild(el("p", { class: "cr-empty", text: model ? model.why : words.drawing_no_data })); }
        var callers = support(id, k, row);
        if (callers.length) { node.appendChild(el("div", { class: "cr-support" }, [el("span", { class: "text-muted", text: words.by_caller })].concat(callers.map(function (c) { return el("span", {}, [c[0] + " ", el("strong", { text: c[1] })]); })))); }
        var fold = el("details", { class: "cr-fields" }, [el("summary", { text: fill(words.all_fields, { n: frame.spec.columns.length }) })]), filled = false;
        fold.addEventListener("toggle", function () { if (fold.open && !filled) { filled = true; fold.appendChild(frame.detailNode(row)); } });
        node.appendChild(fold);
        node.appendChild(P.noteField(words.interpretation, P.selection().interpretation(id, k), { "data-interpretation-of": id, "data-row": k }, function (text) { P.selection().setInterpretation(id, k, text); }));
      });
    }
    /* What must be read with the name of an opened row, beside its tier. */
    function remarkOfRow(id, get) {
      var form = P.specs[id].form, nodes = Object.keys(form.remarks || {}).map(function (n) { return P.remarkNode(form, n, get); }).filter(Boolean);
      return nodes.length ? el("div", { class: "cr-remarks" }, nodes) : null;
    }
    function lineOf(id, get) {
      if (id !== EVENTS) { return get("chrom") + ":" + P.thousands(get("start")) + ", " + P.thousands(get("length")) + " bases"; }
      return get("sv_type") + ", " + get("side_a_chrom") + ":" + P.thousands(get("side_a_start")) + " and " + get("side_b_chrom") + ":" + P.thousands(get("side_b_start"));
    }
    /* What each caller counts, from the records of the event. */
    function support(id, k, row) {
      var form = P.specs[id].form, source = form.made_from, from = source && P.tables[source], rows = form.columns.rows;
      if (id !== EVENTS || !from || !rows || !P.tables[id].has(rows)) { return []; }
      var records = column(id, rows).cell(row).split(",").map(Number), out = [];
      P.specs[source].columns.forEach(function (n) {
        var found = /^support_(.+)$/.exec(n);
        if (!found || !from.has(n) || !P.specs[source].columns.some(function (c) { return c === "filter_" + found[1]; })) { return; }
        var best = records.map(function (r) { return num(from.column(n).cell(r)); }).filter(function (x) { return x !== null; });
        out.push([found[1], best.length ? String(Math.max.apply(null, best)) : "0"]);
      });
      return out;
    }
    function openEvent(table, k) {
      P.showTab(P.specs[table].tab, P.partWith(P.specs[table].tab, table));
      var frame = P.frameOf(table), row = frame && frame.ready ? P.tables[table].rowOf(k) : -1;
      if (frame && (row >= 0 || !frame.ready)) {
        if (frame.ready) { frame.toggle(row); } else { frame.wanted = k; }
        var node = eventPanel(frame);
        if (node) { node.scrollIntoView({ block: "nearest", behavior: "instant" }); }
      }
    }
    /* A table of events has worked out its rows: the first is opened when it
     * is first seen; the circle and the arcs follow the view. */
    function viewed(frame) {
      var id = frame.spec.id, row;
      if (frame.wanted) { row = P.tables[id].rowOf(frame.wanted); frame.wanted = null; }
      else if (frame.picked === null && frame.order.length) { row = frame.order[0].rows[0]; }
      if (row !== undefined && row >= 0) { frame.toggle(row); }
      if (id === EVENTS) { drawCircle(); }
    }

    /* -------------------------------------- what a classifier has no class for */

    function drawGaps() {
      panel("gaps").forEach(function (node) {
        if (!visible(node)) { return; }
        P.gaps(function (found) {
          clear(node);
          var names = Object.keys(found).sort();
          node.classList.toggle("cr-shut", !names.length);
          names.forEach(function (n) {
            node.appendChild(el("p", { class: "cr-gap", "data-gap-of": n }, [el("strong", { text: P.shownAs((P.specs[P.gapsOf].form || {}).styles, P.gapsName, n) + ": " }), fill(words.no_class_for, { lesion: found[n].join("; ") })]));
          });
        });
      });
    }

    /* ------------------------------------------ the pictures of the methylation tool */

    /* Which there are, and why one is not shown, is said by tool_pictures.py; the values
     * are those of the tool. */
    var TOOL = root.ReportToolPictures, toolPart = {};
    function toolOf(name) { return ((manifest.tool_pictures || {}).pictures || []).filter(function (p) { return p.id === name; })[0] || null; }
    function toolData(name, done) { load([["tool", manifest.tool_pictures.file]], done); }
    function toolDrawing(name, part, title, width) {
      var kind = toolOf(name).kind, v = { rules: rules, width: width, title: title }, held = P.drawn.tool || {};
      function one(list, by) { return list.filter(function (x) { return x[by] === part; })[0]; }
      if (kind === "expression") { return TOOL.expression(Object.assign(v, held.expression)); }
      if (kind === "populations") { return TOOL.populations(Object.assign(v, held.populations)); }
      if (kind === "marrow_map") { v.plane = held.marrow_map; return TOOL.map(v); }
      if (kind === "signatures") {
        /* with the cutoffs that stand beside it, the reader's too */
        var read = root.ReportSignatures.of(manifest), row = root.ReportSignatures.rowOf(manifest, part);
        v.signature = one(held.signatures, "key");
        v.cutoffs = row ? root.ReportSignatures.resolved(row, P.selection().edits, read.words).readings.filter(function (r) { return r.cut; }).map(function (r) { return { about: r.about, low: r.cut[0], high: r.cut[1] }; }) : [];
        return TOOL.signature(v);
      }
      if (kind === "flow") { v.tube = one(held.flow.tubes, "id"); v.times = held.flow.times; return TOOL.flow(v); }
      if (kind === "map") { v.plane = one(held.map, "id"); return TOOL.map(v); }
      v.rows = held.phenotype.rows;
      return TOOL.phenotype(v);
    }
    var signatures = root.ReportSignatures.of(manifest) ? root.ReportSignatures.panel(P, { picture: function (row) {
      var id = "tool:" + signaturesOf().id + "|" + row.key, place = el("div", { class: "dr-box" });
      toolData(signaturesOf().id, function (problem) {
        if (problem) { nothing(place, problem); return; }
        window.setTimeout(function () { if (place.isConnected) { place.innerHTML = toolDrawing(signaturesOf().id, row.key, about(id).title, Math.min(1100, width(panel("tool_pictures")[0]))).svg; } }, 0);
      });
      return [el("div", { class: "cr-line" }, [el("span", { class: "cr-right" }, [drawingSwitch(id)])]), place];
    } }) : null;
    function signaturesOf() { return manifest.tool_pictures.pictures.filter(function (p) { return p.kind === "signatures"; })[0]; }
    function drawTools() {
      panel("tool_pictures").forEach(function (node) {
        if (!visible(node)) { return; }
        var all_ = (manifest.tool_pictures || {}).pictures || [], w = rules ? rules.label : {};
        clear(node);
        node.classList.add("cr-tools");
        if (!all_.length) { nothing(node, words.drawing_no_data); return; }
        all_.forEach(function (p) {
          var box = el("section", { class: "cr-tool", "data-picture": p.id }), at = toolPart[p.id] || p.start || ((p.parts || [])[0] || [null])[0], id = "tool:" + p.id + (p.parts ? "|" + at : "");
          node.appendChild(box);
          if (p.why) {
            box.appendChild(el("div", { class: "cr-line" }, [el("h3", { text: p.title })]));
            box.appendChild(el("p", { class: "cr-empty", "data-status": "not drawn", text: p.why }));
          } else if (signatures && p.kind === "signatures") {
            box.appendChild(el("div", { class: "cr-line" }, [el("h3", { text: p.title }), el("span", { class: "cr-research", text: w.tool_research })]));
            box.appendChild(el("p", { class: "cr-about", text: p.about }));
            var read = el("div", { class: "cr-sig" });
            box.appendChild(read);
            signatures.draw(read);
            return;                       /* those not assessed stand in its own list */
          } else {
            box.appendChild(el("div", { class: "cr-line" }, [el("h3", { text: p.title }), el("span", { class: "cr-research", text: w.tool_research }), el("span", { class: "cr-right" }, [drawingSwitch(id)])]));
            box.appendChild(el("p", { class: "cr-about", text: p.about }));
            if (p.parts && p.parts.length > 1) {
              box.appendChild(el("div", { class: "cr-chips", role: "group", "aria-label": p.title }, p.parts.map(function (one) {
                return el("button", { type: "button", class: "cr-tool-part", "data-act": "tool-part", "data-part-of": one[0], "aria-pressed": one[0] === at ? "true" : "false", text: one[1], onclick: function () { toolPart[p.id] = one[0]; drawTools(); } });
              })));
            } else if (p.parts) { box.appendChild(el("p", { class: "cr-tool-one", text: p.parts[0][1] })); }
            var place = el("div", { class: "dr-box" });
            box.appendChild(place);
            toolData(p.id, function (problem) {
              if (problem) { nothing(place, problem); return; }
              place.innerHTML = toolDrawing(p.id, p.parts ? at : null, about(id).title, Math.min(1100, width(node))).svg;
            });
          }
          if ((p.left || []).length) {
            box.appendChild(el("details", { class: "cr-tool-left" }, [el("summary", { text: fill(w.tool_left_out, { n: p.left.length }) }), el("ul", {}, p.left.map(function (l) { return el("li", { text: l[0] + ": " + l[1] }); }))]));
          }
        });
      });
    }

    /* ------------------------------------------------- the genes and their purposes */

    /* The entries of the panel that pass the filters above, and beside them the findings of
     * the other tabs that lie in them (gene_findings): the rows of the starting view of
     * each tab that the filters leave, with the tick and the exclusion they have there. */
    var genesView = { only: true, pick: null, kind: -1, sort: { genes: ["gene", 1], other: ["order", 1], small: ["sources", -1] } }, genesCounts = null;
    var TABLETS = "service_tablets", SOURCES = "service_sources";
    var DEPTHS = "qc_region_depth", LEFT_OUT = "not_assessed";
    function genesData(done) {
      var found = manifest.gene_findings || { rows: [] }, tables_ = {};
      found.rows.forEach(function (f) { tables_[f.table] = 1; });
      all([function (d) { if (ready) { genomeData(d); } else { d(null); } }, function (d) { columnsOf(REGIONS, REGION_COLUMNS, d); },
        function (d) { columnsOf(DEPTHS, ["region", "mean_depth", "pct_at_15"], d); }, function (d) { columnsOf(LEFT_OUT, ["name", "reason"], d); }].concat(
        Object.keys(tables_).map(function (id) { return function (d) {
          columnsOf(id, (P.bar() ? root.ReportBar.columns(P.bar(), id) : []).concat([TABLETS, SOURCES].filter(function (n) { return built(id) && P.specs[id].columns.indexOf(n) >= 0; })), d); }; })), done);
    }
    /* The findings of the chosen hypothesis; those that follow none belong to all. */
    function findingsNow() {
      return (manifest.gene_findings || { rows: [] }).rows.filter(function (f) {
        var follows = f.of === null ? null : (P.specs[f.table].form || {}).follows;
        return !follows || f.of === P.chosenKey(follows.table) || f.of === follows.every;
      });
    }
    function rowOfRegion(id, region) { return built(id) ? P.tables[id].rowOf(region) : -1; }
    /* Why nothing can be said of an entry, or null: it is a target the run left out, or
     * the region has no depth. */
    function whyNotRead(entry) {
      if (built(LEFT_OUT)) {
        for (var r = 0; r < P.tables[LEFT_OUT].rows; r++) {
          var name = column(LEFT_OUT, "name").cell(r);
          if (name === entry.gene || entry.regions.indexOf(name) >= 0) { return column(LEFT_OUT, "reason").cell(r); }
        }
      }
      var row = entry.regions.length ? rowOfRegion(DEPTHS, entry.regions[0]) : -1;
      if (row < 0) { return words.no_depth_stated; }
      return num(column(DEPTHS, "pct_at_15").cell(row)) > 0 ? null : fill(words.no_base_read, { depth: column(DEPTHS, "mean_depth").cell(row) });
    }
    function copiesOfEntry(entry) { return entry.regions.length ? (ready ? copiesOfRegion(entry.regions[0]) : null) : null; }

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

    function countOf(n, one, many) { return P.thousands(n) + " " + (n === 1 ? one : many); }

    /* What the panel says of a gene that cannot be read as a whole, or null. */
    function partlyNote(gene) {
      var row = (manifest.partly_covered || []).filter(function (x) { return x.gene === gene; })[0];
      return row ? el("div", { class: "rt-remark", "data-partly": gene, title: row.basis, text: row.words }) : null;
    }
    /* The same once on the tab of the quality, so that it is read without a finding. */
    function drawPartly() {
      var listed = manifest.partly_covered || [];
      panel("partly_covered").forEach(function (node) {
        clear(node);
        node.classList.toggle("cr-shut", !listed.length);
        if (!listed.length) { return; }
        node.appendChild(el("h3", { text: words.partly_covered_heading }));
        listed.forEach(function (x) {
          node.appendChild(el("div", { class: "cr-partly", "data-partly-gene": x.gene }, [el("em", { text: x.gene.replace(/_/g, " ") }), partlyNote(x.gene), el("div", { class: "cr-small", text: fill(words.basis_of, { basis: x.basis }) })]));
        });
      });
    }

    function drawGenes() {
      panel("genes").forEach(function (node) {
        if (!visible(node)) { return; }
        var held = manifest.gene_groups, found = manifest.gene_findings;
        if (!held || !found) { nothing(node, words.no_gene_groups); return; }
        genesData(function (problem) {
          if (problem) { nothing(node, "data/" + problem); return; }
          var v = genesView, rows = findingsNow(), of = Object.create(null), entry = Object.create(null), marks = Object.create(null), tests = {};
          var bar = P.bar() || [], state = P.barState() || {}, meets = root.ReportBar.geneTest(bar, state, held), counts = { hidden: 0, unknown: 0, no_gene: 0, included: 0 };
          /* what the virtual panels alone leave out, for a report that opened on one of them */
          var wider = manifest.disease_group && root.ReportBar.panelsOn(bar, state) ? root.ReportBar.withoutPanels(bar, state) : null, widerTests = {};
          if (wider) { counts.outside = 0; }
          var scrolls = Array.prototype.map.call(node.querySelectorAll(".cr-box"), function (b) { return b.scrollTop; });
          held.genes.forEach(function (g) { entry[g.gene] = g; of[g.gene] = []; });
          highlighted().forEach(function (d) { if (!marks[d.gene]) { marks[d.gene] = d; } });
          function again(more) { Object.keys(more).forEach(function (k) { v[k] = more[k]; }); drawGenes(); }
          function told(f) { return P.specs[f.table].columns.indexOf(TABLETS) >= 0; }
          rows.forEach(function (f, i) {
            f.order = i;
            f.row = P.tables[f.table].rowOf(f.key);
            tests[f.table] = tests[f.table] || root.ReportBar.rowTest(bar, state, held, f.table, P.unsaid);
            function get(c) { return column(f.table, c).cell(f.row); }
            var says = tests[f.table](get, f.genes, f.genes.length ? [] : f.named);
            f.shown = says === "in" || says === "unknown";
            if (says === "unknown") { counts.unknown++; }
            if (says === "no gene") { counts.no_gene++; }
            if (wider && !f.shown) {
              widerTests[f.table] = widerTests[f.table] || root.ReportBar.rowTest(bar, wider, held, f.table, P.unsaid);
              if (["in", "unknown"].indexOf(widerTests[f.table](get, f.genes, f.genes.length ? [] : f.named)) >= 0) { counts.outside++; }
            }
            if (!f.shown) { counts.hidden++; if (P.selection().has(f.table, f.key)) { counts.included++; } return; }
            f.genes.forEach(function (g) { if (meets(g)) { of[g].push(f); } });
          });
          var shown = rows.filter(function (f) { return f.shown; });
          counts.shown = [[shown.filter(told).length, rows.filter(told).length, words.small_variants], [shown.filter(function (f) { return !told(f); }).length, rows.filter(function (f) { return !told(f); }).length, words.other_findings]];
          genesCounts = counts;
          if (v.pick && !meets(v.pick)) { v.pick = null; }
          clear(node);

          function heading(list, name, text, down, cls) {
            var now = v.sort[list], way = now[0] === name ? now[1] : 0;
            return el("th", { scope: "col", class: cls || null, "data-heading": name, "aria-sort": way > 0 ? "ascending" : way < 0 ? "descending" : "none" }, [
              el("button", { type: "button", class: "cr-sort", "data-act": "sort", onclick: function () { v.sort[list] = [name, way ? -way : down ? -1 : 1]; drawGenes(); } }, [text, el("span", { class: "cr-sort-way", "aria-hidden": "true", text: way > 0 ? " ▲" : way < 0 ? " ▼" : "" })])]);
          }
          function choice(act, on, text, more) { return el("button", { type: "button", "data-act": act, "aria-pressed": on ? "true" : "false", text: text, onclick: function () { again(more); } }); }

          /* the genes */
          var genes = held.genes.filter(function (g) { return meets(g.gene); }), with_ = genes.filter(function (g) { return of[g.gene].length; }), body = el("tbody");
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
                  : el("span", { class: "cr-small", text: numberOf(c) }), parts.length ? el("div", { class: "cr-small", text: fill(words.part_copies.replace(/ /g, "\u00a0"), { copies: parts.join(", ") }) }) : null].filter(Boolean)),
                el("td", {}, whyNotRead(g) !== null && !small ? [el("span", { class: "cr-small", text: words.not_assessed })] : small ? [el("b", { text: String(small) })] : [])]));
          });
          Array.prototype.slice.call(body.children).forEach(function (tr) {
            var note = partlyNote(tr.getAttribute("data-entry"));
            if (note) { body.insertBefore(el("tr", { class: "cr-genenote", "data-partly-of": tr.getAttribute("data-entry") }, [el("td", { colspan: "4" }, [note])]), tr.nextSibling); }
          });
          if (!body.children.length) { body.appendChild(el("tr", {}, [el("td", { colspan: "4", text: words.no_gene_found })])); }
          var left = el("section", { class: "cr-card-box" }, [el("div", { class: "cr-line" }, [el("h3", { text: words.genes_heading }),
              el("span", { class: "cr-segment cr-right" }, [choice("genes-found", v.only && !typed, words.with_finding + " " + with_.length, { only: true }), choice("genes-all", !v.only || typed, fill(words.all_n, { n: genes.length }), { only: false })])]),
            el("div", { class: "cr-box" }, [el("table", { class: "cr-genetable" }, [el("thead", {}, [el("tr", {}, [heading("genes", "gene", words.gene), heading("genes", "role", words.role), heading("genes", "copies", words.copies_heading), heading("genes", "findings", words.variants_heading, true)])]), body])])]);

          /* their findings */
          var there = v.pick ? of[v.pick] : shown, list = there.filter(function (f) { return v.kind < 0 || f.kind === v.kind; });
          var right = el("section", { class: "cr-card-box", "data-variations": v.pick || "all" }, [
            el("div", { class: "cr-line" }, [el("h3", {}, v.pick ? [words.findings_in + " ", el("em", { text: v.pick.replace(/_/g, " ") })] : [words.findings_heading]),
              v.pick ? el("button", { type: "button", class: "cr-link", "data-act": "whole-group", text: words.show_all_genes, onclick: function () { again({ pick: null }); } }) : null,
              v.pick && ready && entry[v.pick].regions.length ? el("button", { type: "button", class: "cr-link", "data-act": "open-gene", text: words.open_gene, onclick: function () { openGene(entry[v.pick].regions[0], v.pick, true); } }) : null,
              el("span", { class: "cr-segment cr-right cr-kinds" }, [choice("kind", v.kind < 0, words.all_kinds + " " + there.length, { kind: -1 })].concat(found.kinds.map(function (k, i) {
                return choice("kind", v.kind === i, k + " " + there.filter(function (f) { return f.kind === i; }).length, { kind: i }); })))].filter(Boolean))]);
          if (v.pick && partlyNote(v.pick)) { right.appendChild(partlyNote(v.pick)); }
          function names(f) { return f.genes.join(", ").replace(/_/g, " "); }
          var VALUES = { order: function (f) { return f.order; }, include: function (f) { return P.selection().has(f.table, f.key) ? 1 : 0; }, gene: function (f) { return names(f) || null; }, kind: function (f) { return found.kinds[f.kind]; },
            change: function (f) { return f.change; }, value: function (f) { return firstNumber(f.value); }, support: function (f) { return firstNumber(f.support); }, callers: function (f) { return firstNumber(f.callers); },
            reading: function (f) { return f.reading || null; }, sources: function (f) { return P.E.toNumber(column(f.table, SOURCES).cell(f.row)); } };
          function line(f, small) {
            var ink = null, d = f.table === DRIVERS || f.table === CHANGES ? drivers().filter(function (x) { return x.table === f.table && x.row === f.row; })[0] : null;
            if (d) { ink = "color:" + D.copyColour(rules, d.copies, "ink"); }
            var who = el(small ? "th" : "td", { scope: small ? "row" : null, class: "cr-who" }, [f.genes.length ? el("em", { text: names(f) }) : el("span", { class: "cr-small", text: f.named.join(", ") || words.no_entry })]);
            var detail = f.detail.split("\n");     /* what must be read with the row stands on lines of its own */
            var what = el(small ? "td" : "th", { scope: small ? null : "row", class: "cr-change" }, [el("strong", { style: ink, text: f.change }), el("div", { class: "cr-small", text: (small && found.kinds[f.kind] !== found.kinds[firstSmall] ? found.kinds[f.kind] + ". " : "") + detail[0] })]
              .concat(detail.slice(1).map(function (said) { return el("div", { class: "rt-remark", text: said }); })));
            var tr = el("tr", { "data-finding-of": f.table, "data-finding-key": f.key, tabindex: "0" }, [el("td", { class: "cr-in" }, [stateOfRow(f.table, f.row)])].concat(
              small ? [who, what] : [el("td", { class: "cr-kindcol" }, [el("span", { class: "cr-kind", text: found.kinds[f.kind] })]), what, who],
              [el("td", { style: ink, text: f.value }), el("td", { class: "cr-evidence", text: f.support }), el("td", { text: f.callers.replace(/^[^:]*: /, "") }),
                small ? el("td", { class: "vb-tablets" }, [P.tabletsNode(column(f.table, TABLETS).cell(f.row))]) : el("td", { class: "cr-reading" }, f.reading.split("\n").map(function (said, i) { return el("div", i ? { class: "rt-remark", text: said } : { style: ink, text: said }); }))]));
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
              : why !== null ? [el("strong", { text: words.not_assessed_gene }), " " + why] : [el("strong", { text: words.no_variation }), " " + fill(words.region_read, { depth: column(DEPTHS, "mean_depth").cell(depth), share: column(DEPTHS, "pct_at_15").cell(depth),
                copies: c === null || c.n === null ? words.copies_not_settled : (c.one_parent ? words.copies_one_parent : c.n + " " + (c.n === 1 ? words.copy_one : words.copies)) + (c.expected !== null && c.expected !== c.n ? " (" + fill(words.copies_expected, { n: c.expected }) + ")" : "") })]));
          } else if (!list.length) { right.appendChild(el("p", { class: "cr-nothing", "data-state": "none" }, [el("strong", { text: v.kind < 0 ? words.none_passes : words.no_variation_of_kind })])); }
          /* what is known of the genes of a virtual panel that is chosen, or of the gene */
          var panelsOn = bar.filter(function (c) { return c.kind === "panels"; }).reduce(function (out, c) { return out.concat(state[c.name].on); }, []);
          var known = held.markers.filter(function (m) { return v.pick ? m.gene === v.pick : panelsOn.indexOf(m.group) >= 0 && meets(m.gene) && of[m.gene].length; });
          if (known.length) {
            right.appendChild(el("div", { class: "cr-known" }, [el("h4", { text: words.known_for_gene })].concat(known.map(function (m) {
              return el("div", { "data-known": m.gene }, [v.pick ? null : el("em", { text: m.gene + ": " }), el("strong", { text: m.therapy }), ", " + m.direction, el("div", { class: "cr-small", text: m.lesion })].filter(Boolean)); }))));
            right.appendChild(el("p", { class: "cr-small", text: words.known_is_not_reading }));
          }
          /* what no gene can carry, and what the reader included beyond the starting views */
          found.left_out.filter(function (x) { return x.of === null || x.of === key(); }).forEach(function (x) {
            right.appendChild(el("p", { class: "cr-small", "data-left-out": x.table }, [fill(x.words, { n: x.n }) + ", ", el("button", { type: "button", class: "cr-link", text: words.on_their_tab, onclick: function () { P.showTab(P.specs[x.table].tab, P.partWith(P.specs[x.table].tab, x.table)); window.scrollTo(0, 0); } })]));
          });
          var beyond = 0, listed = Object.create(null);
          found.rows.forEach(function (f) { listed[f.table + "\u0001" + f.key] = 1; });
          Object.keys(found.rows.reduce(function (o, f) { o[f.table] = 1; return o; }, {})).forEach(function (id) { P.selection().keys(id).forEach(function (k) { if (!listed[id + "\u0001" + k] && !(id === CHANGES && P.isWord(column(CHANGES, "region").cell(P.tables[id].rowOf(k))))) { beyond++; } }); });
          if (beyond) { right.appendChild(el("p", { class: "cr-small", "data-beyond": beyond, text: fill(words.included_beyond, { n: beyond }) })); }
          right.appendChild(el("p", { class: "cr-small", text: words.findings_are }));
          node.appendChild(el("div", { class: "cr-genes-two" }, [left, right]));
          Array.prototype.forEach.call(node.querySelectorAll(".cr-box"), function (b, i) { if (scrolls[i]) { b.scrollTop = scrolls[i]; } });
          P.barCounts();
        });
      });
    }

    /* ------------------------------------------- the pharmacogenomic entries */

    /* Every entry of the panel, by the groups of its drugs: a small table with the
     * result, a larger one with what it means. The rows, their ticks and exclusions
     * are those of the table of the entries. */
    var PGX = "pgx_entries", FINDING = "finding", drugsView = { group: -1, pick: null, state: null };
    function drawDrugs() {
      panel("drugs").forEach(function (node) {
        if (!visible(node)) { return; }
        if (!built(PGX)) { nothing(node, whyNot(PGX)); return; }
        columnsOf(PGX, [], function (problem) {
          if (problem) { nothing(node, "data/" + problem); return; }
          var v = drugsView, groups = manifest.drug_groups || [], styles = (P.specs[PGX].form || {}).styles || {}, states = Object.keys(styles.state || {}).sort(function (a, b) { return styles.state[a].rank - styles.state[b].rank; });
          states.sort(function (a, b) { return styles.state[a].rank - styles.state[b].rank; });
          function rank(name, value) { var s = P.styleOf(styles, name, value); return s ? s.rank : 99; }
          var rows = [];
          for (var r = 0; r < P.tables[PGX].rows; r++) {
            var one = { row: r };
            P.specs[PGX].columns.forEach(function (c) { one[c] = column(PGX, c).cell(r); });
            one.groups = one.drug_groups.split("|"); rows.push(one);
          }
          rows.sort(function (a, b) { return rank("reporting_class", a.reporting_class) - rank("reporting_class", b.reporting_class) || Number(b.state === FINDING) - Number(a.state === FINDING) || P.E.naturalCompare(a.entry, b.entry); });
          function inGroup(e, i) { return i < 0 || e.groups.indexOf(groups[i]) >= 0; }
          function ofState(list, s) { return s === null ? list : list.filter(function (e) { return e.state === s; }); }
          function again(more) { Object.keys(more).forEach(function (k) { v[k] = more[k]; }); drawDrugs(); }
          function shownState(s) { return P.shownAs(styles, "state", s); }
          function label(name) { return name.replace(/_/g, " "); }
          function stated(text) { return !P.isWord(text) && text !== "none"; }
          function broken(n) { P.breakLong(n); return n; }
          clear(node);

          function button(i, name) {
            var here = rows.filter(function (e) { return inGroup(e, i); }), n = ofState(here, FINDING).length;
            return el("button", { type: "button", class: "cr-chip", "data-drug-group": name, "aria-pressed": v.group === i ? "true" : "false", onclick: function () { again({ group: i, pick: null }); } },
              [el("strong", { text: name }), " ", el("span", { class: "cr-chip-n", text: countOf(here.length, words.gene_one, words.gene_many) + ", " + n + " " + words.with_finding.toLowerCase() })]);
          }
          function each(name) { return rows.map(function (e) { return e[name]; }).filter(function (t, i, l) { return stated(t) && l.indexOf(t) === i; }); }
          node.appendChild(el("div", { class: "cr-card-box" }, [
            el("div", { class: "cr-chips cr-purposes", role: "group", "aria-label": words.drug_groups }, [button(-1, words.all_drugs)].concat(groups.map(function (g, i) { return button(i, g); }))),
            el("p", { class: "cr-small cr-origin", text: each("status").map(function (t) { return t.charAt(0).toUpperCase() + t.slice(1); }).concat(each("origin_note"), [words.only_prescriptive]).map(function (t) { return /[.!?]$/.test(t) ? t : t + "."; }).join(" ") })]));

          var name = v.group < 0 ? words.all_drugs_name : groups[v.group], here = rows.filter(function (e) { return inGroup(e, v.group); });
          function toggle(e) { again({ pick: v.pick === e.entry ? null : e.entry }); }
          var body = el("tbody", {}, here.map(function (e) {
            return el("tr", { "data-pgx-entry": e.entry, "data-pgx-state": e.state, tabindex: "0", "aria-selected": v.pick === e.entry ? "true" : "false", onclick: function () { toggle(e); },
              onkeydown: function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); toggle(e); } } },
              [el("th", { scope: "row" }, [el("em", { text: label(e.entry) })]), el("td", { class: "cr-small", text: P.shownAs(styles, "reporting_class", e.reporting_class) }), broken(el("td", { class: "cr-pgx-result", text: e.state === FINDING ? e.result : shownState(e.state) }))]);
          }));
          var left = el("section", { class: "cr-card-box" }, [el("h3", { text: words.genes_heading + ": " + name }),
            el("div", { class: "cr-box" }, [el("table", { class: "cr-genetable cr-pgx-small" }, [el("thead", {}, [el("tr", {}, [words.gene, words.class, words.result].map(function (h) { return el("th", { text: h }); }))]), body])])]);

          var list = v.pick ? rows.filter(function (e) { return e.entry === v.pick; }) : ofState(here, v.state);
          function small(text) { return el("div", { class: "cr-small", text: text }); }
          /* A long text in five lines, and all of it one click away. */
          function folded(text) {
            var line = small(text);
            if (text.length < 190) { return line; }
            line.classList.add("cr-short");
            var more = el("button", { type: "button", class: "cr-link cr-small", "data-act": "whole-text", "aria-expanded": "false", text: words.whole_text });
            more.addEventListener("click", function () { var open = !line.classList.toggle("cr-short"); more.setAttribute("aria-expanded", open ? "true" : "false"); more.textContent = open ? words.less_text : words.whole_text; });
            return el("div", {}, [line, more]);
          }
          function result(e) {
            var read = e.result !== e.state, out = [broken(el("strong", { class: "cr-pgx-result", text: read ? e.result : shownState(e.state) }))];
            if (read && e.state !== FINDING) { out.push(el("div", { class: "cr-small cr-pgx-state", text: shownState(e.state) })); }
            if (stated(e.whole_entry_deletion)) { out.push(el("div", { class: "cr-pgx-deletion", text: e.whole_entry_deletion })); }
            if (stated(e.reason)) { out.push(folded(e.reason)); }
            if (stated(e.detail)) { out.push(folded(e.detail)); }
            return out;
          }
          function evidence(e) {
            var read = [fill(words.read_by_line, { by: e.read_by })].concat(stated(e.gene_mean_depth) ? [fill(words.depth_line, { depth: e.gene_mean_depth })] : []).join(", ");
            return [e.key_variants, e.evidence, stated(e.meaning_basis) ? fill(words.basis_of, { basis: e.meaning_basis }) : "", read].filter(function (t, i, l) { return t && stated(t) && l.indexOf(t) === i; }).map(small);
          }
          var heads = [words.include, words.gene, words.drug, words.class, words.result, words.what_it_means, words.positions_and_evidence];
          var right = el("section", { class: "cr-card-box", "data-results": v.pick || name }, [el("div", { class: "cr-line" }, [
            el("h3", {}, v.pick ? [words.result_in + " ", el("em", { text: label(v.pick) })] : [words.results_and_meaning + ": " + name]),
            v.pick ? el("button", { type: "button", class: "cr-link", "data-act": "all-entries", text: words.drug_whole_group, onclick: function () { again({ pick: null }); } })
              : el("span", { class: "cr-segment cr-right cr-kinds" }, [null].concat(states).map(function (s) {
                return el("button", { type: "button", "data-pgx-show": s === null ? "all" : s, "aria-pressed": v.state === s ? "true" : "false",
                  text: (s === null ? words.all_drugs : s === FINDING ? words.with_finding : shownState(s)) + " " + ofState(here, s).length, onclick: function () { again({ state: s }); } }); }))]),
            list.length ? el("div", { class: "cr-box" }, [el("table", { class: "cr-variations cr-pgx" }, [el("thead", {}, [el("tr", {}, heads.map(function (h, i) { return el("th", { class: i === heads.length - 1 ? "cr-evidence-head" : null, text: h }); }))]),
              el("tbody", {}, list.map(function (e) {
                var look = P.styleOf(styles, "reporting_class", e.reporting_class);
                return el("tr", { "data-pgx-row": e.entry, "data-pgx-state": e.state }, [el("td", {}, [stateOfRow(PGX, e.row)]), el("th", { scope: "row" }, [el("em", { text: label(e.entry) })]), el("td", { text: e.drug_class }),
                  el("td", {}, [el("span", { class: "cr-class", "data-look": look ? look.style : "plain", text: P.shownAs(styles, "reporting_class", e.reporting_class) }), stated(e.class_reason) ? small(e.class_reason) : null].filter(Boolean)),
                  el("td", { class: "cr-pgx-what" }, result(e)), el("td", { class: "cr-pgx-meaning" }, [el(e.state === FINDING ? "strong" : "span", { text: e.meaning }), stated(e.meaning_general) ? small(fill(words.said_in_general, { text: e.meaning_general })) : null, el("div", { class: "cr-evidence-below" }, evidence(e))].filter(Boolean)), el("td", { class: "cr-evidence" }, evidence(e))]);
              }))])]) : el("p", { class: "cr-nothing", text: words.no_entry_of_state }),
            el("p", { class: "cr-small", text: words.drug_tables })]);
          node.appendChild(el("div", { class: "cr-genes-two cr-drugs-two" }, [left, right]));
          var on = body.querySelector('[aria-selected="true"]');
          if (on) { on.scrollIntoView({ block: "nearest" }); }
        });
      });
    }

    /* ------------------------------------------------------ the cards of the case */

    /* The risk group of the disease the sample sheet names (risk_group.py), under the
     * chosen hypothesis. Every word was worked out by the builder; nothing is decided here. */
    function riskNow() { var risk = manifest.risk; return risk.by[risk.follows ? P.chosenKey(risk.follows) : ""]; }
    /* The card in the selection: left out of the final report until the reader ticks it. Under another
     * hypothesis the ticked card is that of the other one. */
    function tickRisk(on) { P.selection().set(manifest.risk.table, manifest.risk.key, on, on ? Object.assign({}, riskNow().results) : null); }
    function drawRisk() {
      var risk = manifest.risk;
      if (risk && P.selection().has(risk.table, risk.key)) { tickRisk(true); P.remember(); }
      panel("risk").forEach(function (node) {
        clear(node);
        if (!risk) { return; }
        var t = risk.texts, now = riskNow(), state = now.group === null ? t.not_assessed : now.group;
        function line(text, cls, extra) { return el("p", Object.assign({ class: cls || "cr-small", text: text }, extra || {})); }
        var box = el("input", { type: "checkbox", class: "rt-box", "data-tick-of": risk.table, "data-tick-key": risk.key, onchange: function () { tickRisk(box.checked); P.remember(); } });
        box.checked = P.selection().has(risk.table, risk.key);
        node.appendChild(el("div", { class: "cr-line" }, [el("h3", { text: fill(t.title, { disease: risk.disease }) }),
          el("strong", { class: "cr-risk", "data-risk": now.group || "", text: state + (now.name ? ", " + now.name : "") }),
          now.double_hit ? el("strong", { "data-double-hit": now.criteria.join(""), text: fill(t.double_hit, { n: now.criteria.length }) }) : null,
          el("span", { "data-share": now.low ? "low" : "", class: now.low ? "cr-bar-warn" : "", text: now.share + (now.low ? " " + now.low : "") }), el("label", { class: "cr-choice-include" }, [box, " " + t.include])].filter(Boolean)));
        if (now.rule) { node.appendChild(line(t.rule + ": " + now.rule + ". " + t.reference + ": " + now.reference, "cr-risk-rule", { "data-rule": "" })); }
        now.added.forEach(function (text) { node.appendChild(line(text, "", { "data-added": "" })); });
        var order = [["found", t.found], ["not read", t.unread], ["absent", t.absent]];
        node.appendChild(el("table", { class: "cr-rows cr-risk-lesions" }, [el("thead", {}, [el("tr", {}, [t.lesion, t.read_as, t.evidence].map(function (h) { return el("th", { scope: "col", text: h }); }))]),
          el("tbody", {}, order.reduce(function (rows, o) {
            return rows.concat(now.lesions.filter(function (x) { return x.state === o[0]; }).map(function (x) {
              return el("tr", { "data-lesion": x.lesion, "data-lesion-state": x.state }, [el("th", { scope: "row", text: x.words }), el("td", {}, [x.state === "absent" ? o[1] : el("strong", { text: o[1] })]), el("td", { text: x.said })]); }));
          }, []))]));
        [risk.legend, risk.material + " " + risk.time_point].concat(risk.always, risk.follows ? [t.hypothesis] : []).forEach(function (text) { node.appendChild(line(text)); });
      });
    }
    function drawCards() {
      panel("cards").forEach(function (node) {
        if (!visible(node)) { return; }
        var sides = { left: el("div", { class: "cr-side" }), right: el("div", { class: "cr-side" }) };
        (manifest.case_cards || []).forEach(function (card) {
          var box = el("section", { class: "cr-card-box", "data-card-of": card.table });
          sides[card.side].appendChild(box);
          fillCard(box, card);
        });
        clear(node);
        node.appendChild(sides.left); node.appendChild(sides.right);
      });
    }
    function fillCard(box, card) {
      var spec = P.specs[card.table], names = [];
      card.columns.forEach(function (c) { names = names.concat([c.column], c["else"], P.remarksOf((spec || {}).form, c.column)); });
      function head(extra) { return el("div", { class: "cr-line" }, [el("h3", { text: card.title }), extra || null]); }
      function goTab() { P.showTab(card.tab, P.partWith(card.tab, card.table)); window.scrollTo(0, 0); }
      if (!spec || spec.status !== "built") { box.appendChild(head()); box.appendChild(el("p", { class: "cr-empty", text: whyNot(card.table) })); return; }
      names = names.concat(Object.keys(card.also_filters || {}));
      P.startingRows(spec, card.filters, names, function (rows) {
        clear(box);
        if (rows === null) { box.appendChild(head()); return; }
        var table = P.tables[card.table], shown = Math.min(card.most, rows.length);
        /* A cell; where it states nothing, the cells of the columns that stand for it. */
        function cellText(c, row) {
          var text = table.column(c.column).cell(row);
          if (!c["else"].length || !P.isWord(text)) { return text; }
          return c["else"].map(function (n) { return table.column(n).cell(row); }).filter(function (x, n, list) { return list.indexOf(x) === n; }).join(" / ");
        }
        box.appendChild(head(el("span", { class: "text-muted", text: rows.length > shown ? fill(words.shown_of, { n: shown, m: P.thousands(rows.length) }) : "" })));
        if (card.note) { box.appendChild(el("p", { class: "cr-small cr-use", text: card.note })); }
        if (!rows.length) { box.appendChild(el("p", { class: "text-muted", text: card.none })); }
        else {
          box.appendChild(el("table", { class: "cr-rows" }, [
            el("thead", {}, [el("tr", {}, [el("th")].concat(card.columns.map(function (c) { return el("th", { scope: "col", text: c.heading || (spec.labels || {})[c.column] || c.column }); })))]),
            el("tbody", {}, Array.prototype.slice.call(rows, 0, shown).map(function (row) {
              var tr = el("tr", { "data-key": table.key(row) }, [el("td", {}, [tickOf(card.table, row)])].concat(card.columns.map(function (c, i) {
                var text = cellText(c, row), said = P.shownAs((spec.form || {}).styles, c.column, text).replace(/^[^:\s]+:(?=[cgp]\.)/, "");   /* the change, without its sequence; the pointer shows both */
                var node = el(i ? "td" : "th", { scope: i ? null : "row", title: text, class: P.isWord(text) ? "text-muted" : null }, [i ? el("div", { class: "cr-clamp", text: said }) : said]);
                P.breakLong(i ? node.firstChild : node);
                var remark = P.remarkNode(spec.form, c.column, function (n) { return table.column(n).cell(row); });
                if (remark) { node.appendChild(remark); }
                return node;
              })));
              tr.addEventListener("click", function (ev) { if (ev.target.tagName !== "INPUT") { goTab(); if (P.frameOf(card.table).isEvents) { openEvent(card.table, table.key(row)); } } });
              return tr;
            }))]));
        }
        if (card.table === P.gapsOf) {
          P.gaps(function (found) {
            Object.keys(found).forEach(function (n) {
              var tr = box.querySelector('tr[data-key="' + n + '"]');
              if (tr && !tr.querySelector(".cr-gap")) { tr.children[1].appendChild(el("div", { class: "cr-gap", "data-gap-of": n, text: fill(words.no_class_for, { lesion: found[n].join("; ") }) })); }
            });
          });
        }
        if (rows.length > shown) { box.appendChild(el("button", { type: "button", class: "cr-link", "data-act": "more-rows", text: fill(words.more_rows, { n: P.thousands(rows.length - shown) }), onclick: goTab })); }
        if (card.also) {
          var n = P.E.evaluate(table, { filters: card.also_filters, sort: [] }).length;
          if (n) { box.appendChild(el("p", { class: "cr-also" }, [el("button", { type: "button", class: "cr-link", "data-act": "also-rows", text: fill(card.also, { n: P.thousands(n) }), onclick: goTab })])); }
        }
        ((spec.form || {}).said_once || []).forEach(function (said) { box.appendChild(el("p", { class: "cr-small cr-once", text: said })); });
      });
    }

    /* ----------------------------------------------------- the final report */

    /* The look of the words of a chart, written into them: the printed page has
     * no stylesheet of the charts. */
    var CHART_WORDS = { "ch-axis": { "font-size": "10.5", fill: "#666666" }, "ch-text": { "font-size": "11", fill: "#191919" },
      "ch-halo": { "paint-order": "stroke", stroke: "#fff", "stroke-width": "3", "stroke-linejoin": "round" } };
    function chartText(id, wide, done) {
      var chart = (manifest.charts || []).filter(function (c) { return c.id === id; })[0];
      function take(from) {
        var out = "", legend = from.querySelector(".ch-legend");
        Array.prototype.forEach.call(from.querySelectorAll("svg"), function (svg) {
          if (legend && legend.contains(svg)) { return; }
          var copy = svg.cloneNode(true);
          Object.keys(CHART_WORDS).forEach(function (c) { Array.prototype.forEach.call(copy.querySelectorAll("." + c), function (t) { Object.keys(CHART_WORDS[c]).forEach(function (a) { t.setAttribute(a, CHART_WORDS[c][a]); }); }); });
          if (!copy.getAttribute("viewBox")) { copy.setAttribute("viewBox", "0 0 " + svg.getAttribute("width") + " " + svg.getAttribute("height")); }
          copy.setAttribute("class", "fr-chart"); copy.setAttribute("font-family", "system-ui, sans-serif");
          out += copy.outerHTML;
        });
        done(out + (legend && out ? keyRows(legend) : ""), "");
      }
      /* The key of a chart as a drawing of its own: each sign with its words, in
       * as many rows as it takes. */
      function keyRows(legend) {
        var x = 0, y = 0, inner = "", lines = 1;
        Array.prototype.forEach.call(legend.querySelectorAll(".ch-key"), function (one) {
          var said = one.textContent.trim(), sign = one.querySelector("svg"), w = 26 + said.length * 5.7 + 16;
          if (x && x + w > wide) { x = 0; y += 18 * lines; }
          lines = Math.max(1, Math.ceil((w - 16) / wide));
          inner += '<g transform="translate(' + x + " " + y + ')">' + Array.prototype.map.call(sign ? sign.children : [], function (n) { return n.outerHTML; }).join("") +
            '<text x="24" y="11" font-size="11" fill="#495057">' + D.escape(said) + "</text></g>";
          x += w;
        });
        return inner ? '<svg class="fr-chart" font-family="system-ui, sans-serif" width="' + wide + '" height="' + (y + 18 * lines) + '" viewBox="0 0 ' + wide + " " + (y + 18 * lines) + '">' + inner + "</svg>" : "";
      }
      if (!chart) { done("", ""); return; }
      var holder = el("div", { class: "cr-offstage", style: "width: " + wide + "px" });
      document.body.appendChild(holder);
      P.drawChart(holder, chart, function () { take(holder); document.body.removeChild(holder); }, wide);
    }

    /* Words wider than their drawing go on in further lines; the drawing gets the height they need. */
    function folded(svg, t, scale) {
      t.setAttribute("text-anchor", "start");
      var frame = svg.getBoundingClientRect(), b = t.getBoundingClientRect(), from = b.left - frame.left < frame.width * 0.3 ? Math.max(b.left, frame.left + 2) : frame.left + 2, x = String(Math.round((parseFloat(t.getAttribute("x")) + (from - b.left) / scale) * 10) / 10);
      var size = parseFloat(t.getAttribute("font-size")) || 12, words = t.textContent.split(" "), most = Math.floor(t.textContent.length * (frame.right - from - 2) / b.width), lines = [""];
      words.forEach(function (w) {
        if (lines[lines.length - 1] && (lines[lines.length - 1] + " " + w).length > most) { lines.push(""); }
        lines[lines.length - 1] += (lines[lines.length - 1] ? " " : "") + w;
      });
      t.textContent = "";
      lines.forEach(function (l, i) {
        var part = document.createElementNS(svg.namespaceURI, "tspan");
        part.setAttribute("x", x); if (i) { part.setAttribute("dy", String(Math.round(size * 12) / 10)); }
        part.textContent = l; t.appendChild(part);
      });
      var box = svg.viewBox.baseVal, foot = Math.ceil((t.getBoundingClientRect().bottom - frame.top) / scale) + 2;
      if (foot > box.height) { svg.setAttribute("viewBox", "0 0 " + box.width + " " + foot); }
    }

    /* The words of a drawing that prints `room` px wide: none smaller than the size on paper
     * the rules ask for. What touches another then moves up or down by its own height, and is
     * left out where there is no room; what runs over an edge moves in. */
    function legible(svg, room) {
      var holder = el("div", { class: "cr-offstage fr-drawing", style: "width: " + room + "px; position: absolute; margin: 0" }), least = ((manifest.final.sizes || {}).words || 0) / 0.75, any = false;
      holder.innerHTML = svg;
      document.body.appendChild(holder);
      Array.prototype.forEach.call(holder.querySelectorAll("svg"), function (one) {
        var box = one.getBoundingClientRect(), scale = box.width / one.viewBox.baseVal.width, kept = [];
        if (!scale) { return; }
        /* What is drawn and small enough to be hidden by a word that moves over it. */
        var marks = Array.prototype.map.call(one.querySelectorAll("rect, path, circle, line"), function (n) { return n.getAttribute("fill") === "transparent" || n.getAttribute("stroke") === "transparent" ? null : n.getBoundingClientRect(); })
          .filter(function (b) { return b && b.width * b.height < box.width * box.height * 0.2; });
        function hides(b) { return marks.filter(function (m) { return b.x0 < m.right && m.left < b.x1 && b.y0 < m.bottom && m.top < b.y1; }).length; }
        function place(t) { var b = t.getBoundingClientRect(), slack = b.height * 0.18; return { x0: b.left, x1: b.right, y0: b.top + slack, y1: b.bottom - slack }; }
        function touches(b) { return kept.some(function (k) { return b.x0 < k.x1 + 2 && k.x0 < b.x1 + 2 && b.y0 < k.y1 - 0.5 && k.y0 < b.y1 - 0.5; }); }
        function by(b, y) { return { x0: b.x0, x1: b.x1, y0: b.y0 + y, y1: b.y1 + y }; }
        Array.prototype.forEach.call(one.querySelectorAll("text"), function (t) {
          var size = parseFloat(t.getAttribute("font-size")) || 12, b, high, free;
          if (size * scale < least) { t.setAttribute("font-size", String(Math.ceil(least / scale * 10) / 10)); any = true; }
          b = place(t);
          if (b.x1 === b.x0) { return; }
          if (b.x1 - b.x0 > box.width && !t.children.length && !t.getAttribute("transform")) { folded(one, t, scale); b = place(t); any = true; }
          var over = b.x0 < box.left ? box.left - b.x0 : b.x1 > box.right ? box.right - b.x1 : 0;
          if (over && !t.getAttribute("transform")) { t.setAttribute("x", String(Math.round((parseFloat(t.getAttribute("x")) + over / scale) * 10) / 10)); b = place(t); any = true; }
          if (touches(b)) {
            high = b.y1 - b.y0 + 1;
            free = t.getAttribute("transform") || t.children.length || ["tick", "axis"].indexOf(t.getAttribute("data-part")) >= 0 || t.classList.contains("ch-axis") ? [] : [-high, high].filter(function (y) { var m = by(b, y); return m.y0 > box.top && m.y1 < box.bottom && !touches(m); }).sort(function (p, q) { return hides(by(b, p)) - hides(by(b, q)); });
            any = true;
            if (!free.length) { t.parentNode.removeChild(t); return; }
            t.setAttribute("y", String(Math.round((parseFloat(t.getAttribute("y")) + free[0] / scale) * 10) / 10));
            b = by(b, free[0]);
          }
          kept.push(b);
        });
      });
      svg = any ? holder.innerHTML : svg;
      document.body.removeChild(holder);
      return svg;
    }

    /* Every included drawing, made for paper: [{id, title, caption, note, tab, findings,
     * under_choice, hypothesis, svg}] in the order of the tabs. */
    function printed(done) {
      var ids = P.selection().drawingIds(), order = manifest.tabs.map(function (t) { return t.id; }), out = [], left = ids.length;
      function end() { out.sort(function (a, b) { return order.indexOf(a.tab) - order.indexOf(b.tab) || ids.indexOf(a.id) - ids.indexOf(b.id); }); done(out); }
      if (!left) { end(); return; }
      ids.forEach(function (id) {
        var a = about(id);
        var size = root.ReportSheet.sizeOf(manifest, P.selection().sizes[id], id), room = PAPER * size / 100 - (size <= root.ReportSheet.BESIDE ? 11 : 0), wide = Math.round(room * GROW);
        function one(svg, note) {
          if (svg) {
            a = about(id);
            svg = legible(svg, room);
            out.push({ id: id, title: a.kind === "event" ? eventTitle(a.table, a.name) : a.title, caption: P.selection().caption(id), note: note || a.note || "", tab: a.tab,
                       findings: a.findings, under_choice: a.under_choice || null, hypothesis: a.follows ? key() : null, chosen: a.follows ? chosenWords() : "", size: size, svg: svg });
          }
          if (--left === 0) { end(); }
        }
        if (!a) { one(null); return; }
        if (a.kind === "chart") { chartText(a.name, wide, one); return; }
        prepare(id, function (problem) { one(problem ? null : make(id, wide, { print: true }), a.kind === "circle" ? rules.label.placed_by_share_circle : ""); });
      });
    }
    /* Gives the drawings of a saved file what the printer without a browser
     * needs of them. */
    function carry(list, done) {
      printed(function (made) {
        list.forEach(function (one) {
          made.forEach(function (d) {
            if (d.id === one.id) { ["title", "note", "tab", "findings", "under_choice", "hypothesis", "chosen", "size", "svg"].forEach(function (n) { one[n] = d[n]; }); }
          });
        });
        done();
      });
    }

    /* ------------------------------------------------------ what the page calls */

    /* A click on a row of the table of changes opens its place. */
    function rowClicked(frame, row) {
      var id = frame.spec.id, place = ["region", "chrom", "gene"];
      if ((id !== DRIVERS && id !== CHANGES) || !ready) { return false; }
      all([function (d) { load([fileOf("base")], d); }, function (d) { columnsOf(id, place, d); }], function (problem) {
        if (problem) { return; }
        var region = column(id, "region").cell(row);
        if (id === DRIVERS) { openGene(region, column(DRIVERS, "gene").cell(row), true); }
        else if (P.isWord(region)) { openChromosome(column(CHANGES, "chrom").cell(row), true); } else { openGene(region, null, true); }
      });
      return true;
    }
    function shown(node) {
      if (node.querySelector('[data-panel="genome"]')) { drawGenome(); }
      if (node.querySelector('[data-panel="cards"]')) { drawCards(); }
      if (node.querySelector('[data-panel="risk"]')) { drawRisk(); }
      if (node.querySelector('[data-panel="gaps"]')) { drawGaps(); }
      if (node.querySelector('[data-panel="partly_covered"]')) { drawPartly(); }
      if (node.querySelector('[data-panel="tool_pictures"]')) { drawTools(); }
      if (node.querySelector('[data-panel="genes"]')) { drawGenes(); }
      if (node.querySelector('[data-panel="drugs"]')) { drawDrugs(); }
      if (node.querySelector('[data-panel="chromosome"]')) { drawChromosome(); drawGene(); }
      if (node.querySelector('[data-panel="circle"]')) { drawCircle(); }
      Array.prototype.forEach.call(node.querySelectorAll(".cr-switch[data-drawing]"), function (place) {
        if (about(place.getAttribute("data-drawing"))) { place.parentNode.replaceChild(drawingSwitch(place.getAttribute("data-drawing")), place); }
      });
    }
    /* A tick, a switch or a caption changed somewhere on the page. */
    function changed() {
      Array.prototype.forEach.call(document.querySelectorAll("[data-switch]"), showSwitch);
      statesAgain();
      Array.prototype.forEach.call(document.querySelectorAll("input[data-tick-of]"), function (box) { box.checked = P.selection().has(box.getAttribute("data-tick-of"), box.getAttribute("data-tick-key")); });
    }
    function chosen(id) { if (id === HYP) { drawGenome(); drawChromosome(); drawGene(); drawCircle(); drawGaps(); drawCards(); drawRisk(); drawGenes(); } }
    var timer = null;
    window.addEventListener("resize", function () {
      window.clearTimeout(timer);
      timer = window.setTimeout(function () { drawGenome(); drawChromosome(); drawGene(); drawCircle(); drawTools(); Object.keys(openedRow).forEach(function (id) { if (P.frames[id]) { openRow(P.frames[id], P.tables[id].rowOf(openedRow[id])); } }); }, 150);
    });

    return { shown: shown, changed: changed, filtered: drawGenes, barCounts: function () { return genesCounts; }, chosen: chosen, viewed: viewed, openRow: openRow, rowClicked: rowClicked, carry: carry, loaded: function () { changed(); drawTools(); }, back: function () { drawTools(); }, signatures: signatures, printed: printed, has: function (id) { return !!about(id); },
             openChromosome: openChromosome, openGene: openGene, openEvent: openEvent, state: function () { return { chrom: chrom, gene: gene, exon: exon, opened: openedRow }; } };
  };
})(window);
