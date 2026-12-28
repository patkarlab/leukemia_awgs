#!/usr/bin/env python3
"""
A cell that holds a word of its value styles inside a longer text shows it as that style
says, on the page and in print: a call in capitals, a name of a column. On the screen the
switch of a finding in the final report stands in a column of its own.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

B = "bin/report_builder/"
J = B + "assets/js/"
EDITS = {
    B + "overview.py": [
        ("""                made["text"] = with_unit(text, item["unit"]) + (f": {under}" if under else "")
""", """                made["text"] = with_unit(text, item["unit"]) + (f": {under}" if under else "").replace("_", " ")
"""),
    ],
    J + "report_engine.js": [
        ("""    columnsNeeded: columnsNeeded,
""", """    wordsInside: wordsInside,
    columnsNeeded: columnsNeeded,
"""),
        ("""  function columnsNeeded(""", """  /* A text with every word its value styles know as they show it: a call in capitals,
   * a name with an underscore (words_inside of final_sheet.py). */
  function wordsInside(of, text) {
    return String(text).replace(/[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+|[A-Z]{2,}/g, function (word) {
      return of && Object.prototype.hasOwnProperty.call(of, word) ? of[word].shown_as : word;
    });
  }

  function columnsNeeded("""),
    ],
    J + "report_sheet.js": [
        ("""return ["th", { scope: "col" }, [{ "long": c.label }]]; })]]],""", """return ["th", { scope: "col" }, [{ "long": c.label.replace(/_/g, " ") }]]; })]]],"""),
        ("""          var style = (styles[name] || {})[cell];
          text = style ? style.shown_as : cell;
""", """          text = shownAs(styles, name, cell);
"""),
        ("""row.cells.map(function (c) { return ["td", {}, [{ "long": c }]]; })""", """row.cells.map(function (c, n) { return ["td", {}, [{ "long": shownAs((specs[section.table].form || {}).styles, section.columns[n].name, c) }]]; })"""),
        ("""  /* The nodes of a cell: its pieces, one whose columns state nothing left out. */
""", """  /* A cell as its value styles show it. */
  function shownAs(styles, name, cell) {
    var of = (styles || {})[name] || {};
    return Object.prototype.hasOwnProperty.call(of, cell) ? of[cell].shown_as : E.wordsInside(of, cell);
  }

  /* The nodes of a cell: its pieces, one whose columns state nothing left out. */
"""),
    ],
    B + "final_sheet.py": [
        ('''LEAD = re.compile(''', '''WORDS_INSIDE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+|[A-Z]{2,}")
LEAD = re.compile('''),
        ('''def cell_nodes(pieces, get, styles, words) -> list:
''', '''def words_inside(of, text) -> str:
    """A text with every word its value styles know as they show it (wordsInside of
    report_engine.js)."""
    return WORDS_INSIDE.sub(lambda m: (of.get(m.group(0)) or {}).get("shown_as", m.group(0)), str(text))


def shown_as(styles, name, cell) -> str:
    """A cell as its value styles show it."""
    of = (styles or {}).get(name) or {}
    return of[cell]["shown_as"] if cell in of else words_inside(of, cell)


def cell_nodes(pieces, get, styles, words) -> list:
'''),
        ('''            lines.append(["tr", {"data-table": section["table"], "data-key": row["key"]}, [["td", {}, [{"long": c}]] for c in row["cells"]]])
''', '''            styles = (specs[section["table"]].get("form") or {}).get("styles")
            lines.append(["tr", {"data-table": section["table"], "data-key": row["key"]},
                          [["td", {}, [{"long": shown_as(styles, c["name"], cell)}]] for c, cell in zip(section["columns"], row["cells"])]])
'''),
        ('''["th", {"scope": "col"}, [{"long": c["label"]}]] for c in section["columns"]''', '''["th", {"scope": "col"}, [{"long": c["label"].replace("_", " ")}]] for c in section["columns"]'''),
        ('''                text = ((styles.get(name) or {}).get(cell) or {}).get("shown_as", cell)
''', '''                text = shown_as(styles, name, cell)
'''),
    ],
    J + "report_page.js": [
        ("""      return el("td", { title: text, text: style ? style.shown_as : text });
""", """      var said = style ? style.shown_as : E.wordsInside((this.form.styles || {})[name], text);
      return el("td", { title: said, text: said });
"""),
        ("""      place.insertBefore(tickOf(table, key, labels.final_take_out), place.firstChild);
""", """      if (row) { node.appendChild(el("td", { class: "fr-screen fr-own" }, [tickOf(table, key, labels.final_take_out)])); }
      else { node.insertBefore(tickOf(table, key, labels.final_take_out), node.firstChild); }
"""),
        ("""row = node.tagName === "TR", place = row ? node.lastChild : node;
""", """row = node.tagName === "TR";
"""),
        ("""    /* The chosen hypothesis and the drawing of the genome, where they stand. */
""", """    /* The heading of the column of the switches, and an empty cell in every other row. */
    Array.prototype.forEach.call(page.querySelectorAll("table"), function (t) {
      if (!t.querySelector(".fr-own")) { return; }
      Array.prototype.forEach.call(t.querySelectorAll("thead tr"), function (tr) { tr.appendChild(el("th", { class: "fr-screen fr-own", text: labels.final_take_out })); });
    });
    /* The chosen hypothesis and the drawing of the genome, where they stand. */
"""),
    ],
    B + "assets/css/report.css": [
        ("""[data-table][data-key] > td > .fr-tick { float: right; margin: 0 0 0 6px; }
""", """.fr-table .fr-own { width: 13mm; padding-left: 7pt; padding-right: 0; text-align: center; font-size: 8pt; vertical-align: top; }
.fr-table :is(th, td):has(+ .fr-own) { padding-right: 0; }
.fr-own > .fr-tick { margin: 0; justify-content: center; }
.fr-own > .fr-tick span { display: none; }
"""),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "report_words_and_switch_v1", ".wordsandswitch.bak", EDITS))
