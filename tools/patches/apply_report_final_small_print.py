#!/usr/bin/env python3
"""
Part C of docs/layout_drawing/v4/WORK.md: only the abbreviations that occur
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/render_final_report.py": [
        ('''        "drawings": drawings["made"], "build": selection.get("build"), "order": final_sheet.order_of(selection), "tablets": final_sheet.tablets_of(selection),
''',
         '''        "drawings": drawings["made"], "order": final_sheet.order_of(selection), "tablets": final_sheet.tablets_of(selection),
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''.fr-write-tools button:hover { background: #3a4754; }
''',
         '''.fr-write-tools button:hover { background: #3a4754; }
#final-build { display: flex; justify-content: space-between; gap: 12px; max-width: 210mm; margin: 0 auto 10px; padding: 6px 12px; border: 1px solid var(--cr-line); border-left: 4px solid #e0a526; border-radius: 6px; background: #fffaf0; font-size: 13px; }
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''    var said = { drawings: [], gaps: {}, build: selection.build || null, order: selection.order, tablets: selection.tablets, removed: selection.removed, edits: selection.edits, looks: selection.looks };
''',
         '''    var said = { drawings: [], gaps: {}, order: selection.order, tablets: selection.tablets, removed: selection.removed, edits: selection.edits, looks: selection.looks };
'''),
        ('''      disabled: selection.hasOrder() ? null : "disabled", text: labels.final_standard_order, onclick: function () { selection.standardOrder(); remember(); openFinal(); } })]));
    box.appendChild(page);
''',
         r'''      disabled: selection.hasOrder() ? null : "disabled", text: labels.final_standard_order, onclick: function () { selection.standardOrder(); remember(); openFinal(); } })]));
    var was = selection.build;       /* for the screen only: the rows were looked up again, and what does not match stands on the page */
    if (was && was !== manifest.build && was !== buildClosed) {
      box.appendChild(el("div", { class: "fr-screen", id: "final-build", role: "note" }, [el("span", { text: filled(labels.final_other_build, { was: was, now: manifest.build }) }),
        el("button", { type: "button", class: "fr-x", title: labels.final_close, "aria-label": labels.final_close, text: "\u00d7", onclick: function () { buildClosed = was; box.removeChild(document.getElementById("final-build")); } })]));
    }
    box.appendChild(page);
    onPage = function () { return smallPrint(page, made); };
'''),
        ('''      tabletNow = null;
    }
''',
         '''      tabletNow = null;
    }
  }

  /* The build whose box the reader closed, and what brings the small print up to date. */
  var buildClosed = null, onPage = null;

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
'''),
        ('''    node.addEventListener("blur", function () { on.end(runsIn(node)); writeTools(null); });
''',
         '''    node.addEventListener("blur", function () { on.end(runsIn(node)); writeTools(null); if (!node.closest(".fr-fine")) { onPage(); } });
'''),
        ('''        part("filters", labels.final_filters, [el("p", { class: "final-view", text: labels.final_filters_about }), statedList(report.filters.map(function (f) {
''',
         r'''        part("filters", labels.final_filters, [el("p", { class: "final-view", text: labels.final_filters_about }), statedList(((report.bar || []).length ? [{ id: "bar", label: labels.filters_of_two_tabs, text: report.bar.join(" \u00b7 ") }] : []).concat(report.filters.map(function (f) {
'''),
        ('''        }), "data-filters-of")]);
      }
''',
         '''        })), "data-filters-of")]);
      }
      var sources = window.ReportSheet.whole(manifest, report, { order: selection.order, tablets: selection.tablets, removed: selection.removed }).sources;
      if (sources) { part("sources", labels.final_tablets_left, [el("p", { class: "final-view", text: sources })]); }
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        (r'''    return nodes.map(words).join("").replace(/\s+/g, " ").trim();
  }

''',
         r'''    return nodes.map(words).join("").replace(/\s+/g, " ").trim();
  }

  /* Every word of a node that is printed, those of a drawing too (printed_words of final_sheet.py). */
  function printedWords(node) {
    if (typeof node === "string") { return node; }
    if (!Array.isArray(node)) { return "svg" in node ? node.svg.replace(/<title[^>]*>[^<]*<\/title>|<[^>]*>/g, " ") : node["long"]; }
    return (node[1]["class"] || "").split(" ").indexOf("fr-screen") >= 0 ? "" : " " + node[2].map(printedWords).join(" ") + " ";
  }

'''),
        ('''  /* {page, parts, removed, texts, waiting, lost} (whole of final_sheet.py): the tree of the page,
''',
         '''  /* {page, parts, removed, texts, waiting, lost, sources, fine} (whole of final_sheet.py): the tree of the page,
'''),
        ('''   * original has changed, and those whose text this page does not have. `model` is
''',
         '''   * original has changed, those whose text this page does not have, and the sources that were
   * consulted and are not printed. fine(words) gives the small print again for the words the page
   * holds by now: the abbreviations that occur in them. `model` is
'''),
        ('''   * {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, build, order,
''',
         '''   * {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, order,
'''),
        ('''    if (said.build && said.build !== manifest.build) { wrong.push(filled(word("final_other_build"), { was: said.build, now: manifest.build })); }
''',
         ''''''),
        ('''    var fine = [];
    if (model.filters.length) {
      var toldOf = model.filters.filter(function (f) { return f.changed.length; }).map(function (f) { return f.title + ": " + f.changed.join(", "); });
      if ((model.bar || []).length) { toldOf.unshift(word("filters_of_two_tabs") + ": " + model.bar.join(", ")); }
      fine.push(["p", { "data-part": "filters" }, [["b", {}, [word("final_filters_changed") + ": "]], toldOf.join("; ") || word("final_filters_none")]]);
    }
    var leftOut = notPrinted(toldTablets, parts, manifest.tablets, word);
    if (leftOut) { fine.push(["p", { "data-part": "tablets" }, [["b", {}, [word("final_tablets_left") + ": "]], leftOut]]); }
    var printed = (final.versions || []).filter(function (v) { return (final.printed || []).indexOf(v.id) >= 0; });
    if (printed.length) {
      fine.push(["p", { "data-part": "versions" }, [["b", {}, [word("final_versions") + ": "]], printed.map(function (v) {
        return v.label + ": " + v.text + (v.under ? " (" + v.under + ")" : "");
      }).join(". ") + ". " + word("final_whole_list")]]);
    }
    if (word("final_abbreviations")) { fine.push(["p", {}, [["b", {}, [word("final_abbreviations_title") + ": "]], word("final_abbreviations")]]); }
    page.push(["div", { "class": "fr-fine" }, fine]);
''',
         ''''''),
        ('''    return { page: ["article", { "class": "fr" }, page], parts: named, removed: removed, texts: texts, waiting: waiting,
''',
         '''    /* The small print: the abbreviations that occur in the words of the page. */
    function fine(onPage) {
      var held = (final.abbreviations || []).filter(function (a) { return a.words.some(function (w) { return new RegExp("(^|[^A-Za-z0-9])" + w + "(?![A-Za-z0-9])").test(onPage); }); });
      if (!held.length || goes("fine:abbreviations", word("final_abbreviations_title"))) { return []; }
      held = held.filter(function (a) { return !goes("abbr:" + a.id, a.id); }).map(function (a) {
        return [["span", { "data-abbreviation": a.id, "data-cut": "abbr:" + a.id }, [text("abbr:" + a.id, "span", {}, [a.id + ", " + a.meaning])]]];
      });
      return held.length ? [["div", { "class": "fr-fine" }, [["p", { "data-cut": "fine:abbreviations" }, [text("fine:abbreviations", "b", {}, [word("final_abbreviations_title") + ": "])].concat(joined(held, "; "), ["."])]]]] : [];
    }
    page = page.concat(fine(printedWords(["div", {}, page])));
    return { page: ["article", { "class": "fr" }, page], sources: notPrinted(toldTablets, parts, manifest.tablets, word), fine: fine, parts: named, removed: removed, texts: texts, waiting: waiting,
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''  assets/report_karyotype_words.tsv  the changes of a hypothesis in words
''',
         '''  assets/report_karyotype_words.tsv  the changes of a hypothesis in words
  assets/report_abbreviations.tsv    the abbreviations the small print explains
'''),
        ('''WORDS_FILE = "report_karyotype_words.tsv"
''',
         '''WORDS_FILE = "report_karyotype_words.tsv"
ABBREVIATIONS_FILE = "report_abbreviations.tsv"
'''),
        ('''WORD_COLUMNS = ["change", "words", "about"]
''',
         '''WORD_COLUMNS = ["change", "words", "about"]
ABBREVIATION_COLUMNS = ["abbreviation", "order", "words", "meaning", "about"]
'''),
        ('''        out += [n.rstrip("#") for n in re.split(r"[/+]", inside.partition(":")[0])]
    return out


''',
         '''        out += [n.rstrip("#") for n in re.split(r"[/+]", inside.partition(":")[0])]
    return out


def read_abbreviations(path) -> list:
    """The abbreviations the small print explains: [{id, words, meaning}]; none where the
    folder of assets has no such table."""
    out = []
    for row in report_config.read_asset(path, ABBREVIATION_COLUMNS) if path.is_file() else []:
        where = f"{ABBREVIATIONS_FILE}, {row['abbreviation']}"
        sought = row["words"].split("|")
        if not all(re.fullmatch(r"[A-Za-z0-9-]+", w) for w in sought) or any(row["abbreviation"] == o["id"] for _n, o in out):
            raise SheetError(f"{where}: each abbreviation once, and its words of letters, digits and hyphens")
        out.append((report_config.whole(row["order"], f"{where}, order"), {"id": row["abbreviation"], "words": sought, "meaning": row["meaning"]}))
    return [one for _n, one in sorted(out, key=lambda o: o[0])]


'''),
        ('''    columns, words}; None where the folder of assets has none. `columns` gives
''',
         '''    columns, words, abbreviations}; None where the folder of assets has none. `columns` gives
'''),
        ('''            "cells": cells, "columns": needed, "words": words}
''',
         '''            "cells": cells, "columns": needed, "words": words, "abbreviations": read_abbreviations(assets / ABBREVIATIONS_FILE)}
'''),
        (r'''    return re.sub(r"\s+", " ", "".join(map(words, nodes))).strip()


''',
         r'''    return re.sub(r"\s+", " ", "".join(map(words, nodes))).strip()


def printed_words(node) -> str:
    """Every word of a node that is printed, those of a drawing too (printedWords of report_sheet.js)."""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        return re.sub(r"<title[^>]*>[^<]*</title>|<[^>]*>", " ", node["svg"]) if "svg" in node else node["long"]
    return "" if "fr-screen" in node[1].get("class", "").split() else " " + " ".join(map(printed_words, node[2])) + " "


'''),
        ('''    waiting: [name], lost: [name]}: the page, what of it can
''',
         '''    waiting: [name], lost: [name], sources: text}: the page, what of it can
'''),
        ('''    what the reader drew: {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, build: the build of
    the report the selection was made on, or None, order: {blocks, rows}, the order the reader
''',
         '''    what the reader drew: {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, order: {blocks, rows}, the order the reader
'''),
        ('''    for a choice (`waiting`). `lost`: the edits of texts this page does not have."""
''',
         '''    for a choice (`waiting`). `lost`: the edits of texts this page does not have.

    The small print explains the abbreviations that occur on this page. `sources`: the sources
    that were consulted and are not printed; the tab Files says them."""
'''),
        ('''    if said.get("build") and said["build"] != manifest["build"]:
        wrong.append(filled(word("final_other_build"), was=said["build"], now=manifest["build"]))
''',
         ''''''),
        ('''    fine = []
    if model["filters"]:
        told_of = [f"{f['title']}: {', '.join(f['changed'])}" for f in model["filters"] if f["changed"]]
        if model.get("bar"):
            told_of.insert(0, f"{word('filters_of_two_tabs')}: {', '.join(model['bar'])}")
        fine.append(["p", {"data-part": "filters"}, [["b", {}, [word("final_filters_changed") + ": "]], "; ".join(told_of) or word("final_filters_none")]])
    left_out = not_printed(told_tablets, parts, manifest.get("tablets"), word)
    if left_out:
        fine.append(["p", {"data-part": "tablets"}, [["b", {}, [word("final_tablets_left") + ": "]], left_out]])
    printed = [v for v in final.get("versions") or [] if v["id"] in (final.get("printed") or [])]
    if printed:
        fine.append(["p", {"data-part": "versions"}, [["b", {}, [word("final_versions") + ": "]], ". ".join(
            f"{v['label']}: {v['text']}" + (f" ({v['under']})" if v["under"] else "") for v in printed) + ". " + word("final_whole_list")]])
    if word("final_abbreviations"):
        fine.append(["p", {}, [["b", {}, [word("final_abbreviations_title") + ": "]], word("final_abbreviations")]])
    page.append(["div", {"class": "fr-fine"}, fine])
''',
         ''''''),
        ('''    return {"page": ["article", {"class": "fr"}, page], "parts": named, "removed": removed, "texts": texts, "waiting": waiting,
''',
         '''
    def fine():
        """The small print: the abbreviations that occur on the page."""
        on_page = printed_words(["div", {}, page])
        held = [a for a in final.get("abbreviations") or [] if any(re.search(f"(^|[^A-Za-z0-9]){w}(?![A-Za-z0-9])", on_page) for w in a["words"])]
        if not held or goes("fine:abbreviations", word("final_abbreviations_title")):
            return []
        held = [["span", {"data-abbreviation": a["id"], "data-cut": f"abbr:{a['id']}"}, [text(f"abbr:{a['id']}", "span", {}, [f"{a['id']}, {a['meaning']}"])]]
                for a in held if not goes(f"abbr:{a['id']}", a["id"])]
        return [["div", {"class": "fr-fine"}, [["p", {"data-cut": "fine:abbreviations"}, [
            text("fine:abbreviations", "b", {}, [word("final_abbreviations_title") + ": "])] + joined([[h] for h in held], "; ") + ["."]]]]] if held else []
    page += fine()
    return {"page": ["article", {"class": "fr"}, page], "sources": not_printed(told_tablets, parts, manifest.get("tablets"), word), "parts": named, "removed": removed, "texts": texts, "waiting": waiting,
'''),
    ],
    "bin/report_builder/overview.py": [
        ('''FINAL_PARTS = ("field", "quality", "always", "under", "circle", "filters", "versions", "printed")
LISTS = {"filters": "tables", "circle": "columns", "printed": "versions"}   # one item, whose value names several
''',
         '''FINAL_PARTS = ("field", "quality", "always", "under", "circle", "filters", "versions")
LISTS = {"filters": "tables", "circle": "columns"}   # one item, whose value names several
'''),
        ('''    wrong = [n for n in out["printed"] if n not in {v["id"] for v in out["versions"]}]
    if wrong:
        raise OverviewError(f"{FINAL_FILE}, printed: no version {', '.join(wrong)}")
''',
         ''''''),
        ('''           "circle_cards": final["circle"], "printed": final["printed"], "filter_off": filter_off, "under": {}}
''',
         '''           "circle_cards": final["circle"], "filter_off": filter_off, "under": {}}
'''),
        ('''                   cells=sheet["cells"], copies=copies)
''',
         '''                   cells=sheet["cells"], copies=copies, abbreviations=sheet["abbreviations"])
'''),
    ],
    "bin/report_builder/report_config.py": [
        ('''                              karyotype_words=assets / final_sheet.WORDS_FILE)
''',
         '''                              karyotype_words=assets / final_sheet.WORDS_FILE, abbreviations=assets / final_sheet.ABBREVIATIONS_FILE)
'''),
    ],
    "workflows/al_awgs.nf": [
        ('''                               'final_sections', 'final_cells', 'karyotype_words',
''',
         '''                               'final_sections', 'final_cells', 'karyotype_words', 'abbreviations',
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the small print", ".the small print.bak", EDITS))
