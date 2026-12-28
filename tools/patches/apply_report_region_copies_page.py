#!/usr/bin/env python3
"""
The page says the copies of a gene once: in the heading of the gene, on its button, in
the list of the tab Genes and in the drawings, from the columns copies_here of the table
of the regions, which follow the chosen hypothesis.

The heading gives the copies and why, the line below it the copies measured over the
whole sample and the reading against the gene's own chromosome. A level read against the
own chromosome is no longer called copies, and the call of the gene-level step stands in
words. A cell that lists several calls, or names one inside a sentence, shows the words
of its value style.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

J = "bin/report_builder/assets/js/"
EDITS = {
    J + "report_page.js": [
        ("""    var style = styleOf(styles, column, value);
    return style ? style.shown_as : value;
""", """    var style = styleOf(styles, column, value), of = (styles || {})[column];
    if (style || !of || isWord(value)) { return style ? style.shown_as : value; }
    return E.wordsInside(of, value);
"""),
    ],
    J + "report_panels.js": [
        ("""    /* The copies read inside a gene, a number with decimals: settled where it lies
     * near a whole one. */
    function copiesInside(text, expected) {
""", """    /* The copies of a stretch inside a region: those of the region times the level of
     * the stretch against the rest of it (part_of of region_copies.py). */
    function partOf(region, level, expected) {
      var c = copiesOfRegion(region), l = num(level), e = num(expected);
      return !c || c.n === null || l === null || !e ? null : (c.n * l / e).toFixed(2);
    }
    /* The copies read inside a gene, a number with decimals: settled where it lies
     * near a whole one. */
    function copiesInside(text, expected) {
"""),
        ("""    function stateOf(region) { var c = callOf(region);""", """    /* A cell of the columns that say the copies of a region (region_copies.py). */
    function regionSays(region, name) {
      if (!built(REGIONS) || !P.tables[REGIONS].has(name)) { return null; }
      var r = P.tables[REGIONS].rowOf(region);
      return r < 0 ? null : column(REGIONS, name).cell(r);
    }
    function stateOf(region) { var c = callOf(region);"""),
        ("""drivers: mine, call: callOf(g.name), inner""", """drivers: mine, call: regionSays(g.name, "copies_here_said"), inner"""),
        ("""              "data-inner": inner.length || null, title: [callOf(g.name) || words.not_read]""", """              "data-inner": inner.length || null, "data-copies": numberOf(copiesOfRegion(g.name)), title: [regionSays(g.name, "copies_here_said") || words.not_read]"""),
        ("""              [(d ? ARROW[d.state] + " " : "") + g.name.split(",").join(", "), !d""", """              [(d ? ARROW[d.state] + " " : "") + g.name.split(",").join(", ") + " ", el("small", { text: numberOf(copiesOfRegion(g.name)) }), !d"""),
        ("""      all([genomeData, function (d) { load([fileOf("chrom", name)], d); }, function (d) { columnsOf(REGIONS, ["region", "call", "copy_number", "copies_expected"], d); },
""", """      all([genomeData, function (d) { load([fileOf("chrom", name)], d); }, function (d) { columnsOf(REGIONS, REGION_COLUMNS, d); },
"""),
        ("""    var INNER_COLUMNS = ["region", "chrom", "start", "end", "call", "copy_number", "exons",""", """    var INNER_COLUMNS = ["region", "chrom", "start", "end", "call", "copy_number", "copies_expected", "exons","""),
        ("""columnsOf(REGIONS, ["region", "chrom", "start", "end", "call", "copy_number", "copies_expected", "median_log2"].concat(built(REGIONS)""", """columnsOf(REGIONS, REGION_COLUMNS.concat(["chrom", "start", "end", "median_log2"], built(REGIONS)"""),
        ("""shown = get(INNER, "default_view") === "yes";
          out.push({ start: num(get(INNER, "start")), end: num(get(INNER, "end")), state: state, shown: shown, copies: copiesInside(get(INNER, "copy_number")),
            label: state + ", " + get(INNER, "copy_number") + " " + words.copies + (P.isWord""", """shown = get(INNER, "default_view") === "yes";
          var part = partOf(region, get(INNER, "copy_number"), get(INNER, "copies_expected")), said = part === null ? words.copies_not_settled : part + " " + words.copies;
          out.push({ start: num(get(INNER, "start")), end: num(get(INNER, "end")), state: state, shown: shown, copies: copiesInside(part === null ? "" : part), part: part,
            label: state + ", " + said + (P.isWord"""),
        ("""", exons " + get(INNER, "exons") + "; " + words.copies + " " + get(INNER, "copy_number") + "; junction: \"""", """", exons " + get(INNER, "exons") + "; " + said + "; junction: \""""),
        ("""    /* The copies of a region under the chosen hypothesis, by the segment its middle
     * lies in on GRCh38; of a region without a place there, by its own reading. */
    function copiesOfRegion(region) {
      var g = placeOf(region), r = built(REGIONS) ? P.tables[REGIONS].rowOf(region) : -1, found = g && g.hg38 ? copiesAt(g.hg38[0], (g.hg38[1] + g.hg38[2]) / 2) : null;
      return found || (r < 0 ? null : copiesInside(column(REGIONS, "copy_number").cell(r), num(column(REGIONS, "copies_expected").cell(r))));
    }
""", """    /* The copies of a region under the chosen hypothesis, as the table of the regions
     * says them: the heading, the buttons, the tab of the genes and the drawings read
     * them here. */
    function copiesOfRegion(region) {
      var here = regionSays(region, "copies_here");
      if (here === null) { return null; }
      var n = num(here), minor = num(regionSays(region, "copy_number_minor_copies")), same = n !== null && n === num(regionSays(region, "copy_number_total_copies"));
      return { n: n, minor: same ? minor : null, expected: num(regionSays(region, "copies_here_expected")), one_parent: same && n === 2 && minor === 0 };
    }
    function numberOf(c) { return c && c.n !== null ? String(c.n) : "?"; }
"""),
        ("""          var call = row < 0 ? words.not_read : column(REGIONS, "call").cell(row) + ", " + column(REGIONS, "copy_number").cell(row) + " " + words.copies;
          node.appendChild(el("div", { class: "cr-line" }, [el("h3", { "data-gene": name || region }, [el("em", { text: name || region.split(",").join(", ") })]),
""", """          node.appendChild(el("div", { class: "cr-line" }, [el("h3", { "data-gene": name || region, "data-copies": numberOf(copiesOfRegion(region)) }, [el("em", { text: name || region.split(",").join(", ") }), ": " + (row < 0 ? words.not_read : regionSays(region, "copies_here_said")) + partsSaid(m)]),
"""),
        ("""            el("span", { text: words.region_call + " " + call }),
            el("span", { class: "cr-right" }, [drawingSwitch(id)])]));
""", """            el("span", { class: "cr-right" }, [drawingSwitch(id)])]));
          if (row >= 0) { node.appendChild(el("p", { class: "cr-about", "data-measured": region, text: measuredLine(region) })); }
"""),
        ("""    /* What can be included of a region: each change found inside it, by its name;
""", """    /* The exons with copies of their own, after those of the gene. */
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
"""),
        ("""text: region.split(",").join(", ") + " " + state }); }""", """text: region.split(",").join(", ") + ": " + regionSays(region, "against_own_chromosome") }); }"""),
        ("""words.copies + " " + (row < 0 ? words.not_read : column(REGIONS, "copy_number").cell(row)) + " " + words.of_region }),""", """fill(words.gene_has, { copies: row < 0 ? words.not_read : regionSays(region, "copies_here_said") }) }),"""),
        ("""columnsOf(REGIONS, ["region", "call", "copy_number", "copies_expected"], d); },
        function (d) { columnsOf(DEPTHS""", """columnsOf(REGIONS, REGION_COLUMNS, d); },
        function (d) { columnsOf(DEPTHS"""),
        ("""              var shown = mark ? mark.copies : other || (c && c.one_parent) ? c : null, picked = v.pick === g.gene;
""", """              var loud = mark || other || (c && c.one_parent), picked = v.pick === g.gene;
              var parts = !ready || !g.regions.length ? [] : changesIn(g.regions[0]).filter(function (r) { return column(CHANGES, "gene").cell(r) === g.gene; }).map(function (r) { return column(CHANGES, "copies").cell(r); });
"""),
        ("""                  [el("td", { class: "cr-copies" }, shown ? [el("b", { style: "color:" + D.copyColour(rules, shown, "ink", true), text: (mark ? ARROW[mark.state] + " " : "") + (shown.n === null ? "?" : shown.n) })] : []),
""", """                  [el("td", { class: "cr-copies", "data-copies": c ? numberOf(c) : null, title: g.regions.length ? regionSays(g.regions[0], "copies_here_said") : null }, !c ? [] : [loud && c.n !== null
                    ? el("b", { style: "color:" + D.copyColour(rules, mark ? mark.copies : c, "ink", true), text: (mark ? ARROW[mark.state] + " " : "") + c.n })
                    : el("span", { class: "cr-small", text: numberOf(c) }), parts.length ? el("div", { class: "cr-small", text: fill(words.part_copies, { copies: parts.join(", ") }) }) : null].filter(Boolean)),
"""),
        ("""exons) + " " + exons + ", " : "") + copies + " " + words.copies, more""", """exons) + " " + exons + ", " : "") + (num(copies) === null ? words.copies_not_settled : copies + " " + words.copies), more"""),
        ("""            said: column(DRIVERS, "band").cell(r) + ", " + n + " " + (n === 1 ? words.copy_one : words.copies) });
""", """            said: column(DRIVERS, "band").cell(r) + ", " + (n === null ? words.copies_not_settled : n + " " + (n === 1 ? words.copy_one : words.copies)) });
"""),
        ("""        INNER = "gene_segments", CHANGES""", """        REGION_COLUMNS = ["region", "call", "copies_expected", "copies_here", "copies_here_expected", "copies_here_said", "copies_measured_here", "against_own_chromosome", "copy_number_total_copies", "copy_number_minor_copies"],
        INNER = "gene_segments", CHANGES"""),
        ("""tab: "copy_number", title: one || region, findings: ofRegion(region) };""", """tab: "copy_number", title: (one || region.split(",").join(", ")) + (regionSays(region, "copies_here_said") ? ": " + regionSays(region, "copies_here_said") : ""), findings: ofRegion(region) };"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "report_region_copies_page_v1", ".regioncopiespage.bak", EDITS))
