#!/usr/bin/env python3
"""
Final report: what the outside services say of a small variant, as coloured words on a line of its
own under the row, by the page and by the command line. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/final_sheet.py": [
        ('''import report_config
''',
         '''import report_config
import service_tablets
'''),
        ('''PARTS = ("row", "summary", "beside")
LOOKS = {"*": "strong", "_": "gene", "~": "small", "-": "line"}
''',
         '''PARTS = ("row", "summary", "beside", "under")
LOOKS = {"*": "strong", "_": "gene", "~": "small", "-": "line", "%": "tablets"}
'''),
        ('''def cell_nodes(pieces, get, styles, words) -> list:
''',
         '''def tablet_nodes(cell, tablets, labels) -> list:
    """What the outside services say, as coloured words (tabletNodes of report_sheet.js)."""
    out = []
    for t in service_tablets.said_of(cell, tablets, labels):
        out += ([" "] if out else []) + [["span", {"class": "tb tb-" + t["level"].replace(" ", "-"), "data-tablet": t["id"], "title": t["title"]}, [t["said"]]]]
    return out


def cell_nodes(pieces, get, styles, words, tablets=None, labels=None) -> list:
'''),
        ('''    for piece in pieces:
''',
         '''    for piece in pieces:
        if piece["look"] == "tablets":
            cell = get(names_in(piece["text"])[0])
            if cell and cell not in words and cell.startswith("["):
                out.append(["div", {"class": "fr-tablets"}, tablet_nodes(cell, tablets, labels)])
            continue
'''),
        ('''        return cell_nodes(cells[table][which][n]["pieces"], get, styles, words) or [["span", {"class": "fr-small"}, [word("not_given")]]]
''',
         '''        return cell_nodes(cells[table][which][n]["pieces"], get, styles, words, manifest.get("tablets"), labels) or [["span", {"class": "fr-small"}, [word("not_given")]]]
'''),
        ('''                              [["td", {}, nodes(table, "row", n, get)] for n in range(len(columns))]])
''',
         '''                              [["td", {}, nodes(table, "row", n, get)] for n in range(len(columns))]])
                for n, cell in enumerate(cells[table].get("under") or []):
                    lines.append(["tr", {"class": "fr-below", "data-under-of": table, "data-key": row["key"], "title": cell["about"]},
                                  [["td", {"colspan": str(len(columns))}, nodes(table, "under", n, get)]]])
'''),
    ],
    "bin/report_builder/service_tablets.py": [
        ('''    return out


''',
         r'''    return out


def said_of(cell, tablets, words) -> list:
    """The tablets of a cell in words: [{id, level, said, title}] (tabletsOf of
    report_engine.js). `tablets` is what manifest_entry gave the page."""
    of, out = {t["id"]: t for t in (tablets or {}).get("tablets") or []}, []
    for name, text, level, more in json.loads(cell):
        known = of.get(name) or {"label": name, "kind": "", "about": ""}
        said = {"none": "\u2013", "not asked": words.get("tablet_not_asked"), "failed": words.get("tablet_failed")}.get(level, text)
        out.append({"id": name, "level": level, "said": known["label"] if known["kind"] == "flag" and level == "strong" else f"{known['label']} {said}",
                    "title": f"{known['label']}: {words.get('tablet_no_record') if level == 'none' else said}" + (f". {more}" if more else "")
                    + (f"\n{known['about']}" if known["about"] else "")})
    return out


'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''    return Object.prototype.hasOwnProperty.call(of, cell) ? of[cell].shown_as : E.wordsInside(of, cell);
  }

''',
         '''    return Object.prototype.hasOwnProperty.call(of, cell) ? of[cell].shown_as : E.wordsInside(of, cell);
  }

  /* What the outside services say, as coloured words. */
  function tabletNodes(cell, tablets, labels) {
    return E.tabletsOf(cell, tablets, labels).reduce(function (out, t) {
      return out.concat(out.length ? [" "] : [], [["span", { "class": "tb tb-" + t.level.replace(/ /g, "-"), "data-tablet": t.id, title: t.title }, [t.said]]]);
    }, []);
  }
'''),
        ('''  function cellNodes(pieces, get, styles, isWord) {
''',
         '''  function cellNodes(pieces, get, styles, isWord, tablets, labels) {
'''),
        ('''    pieces.forEach(function (piece) {
''',
         '''    pieces.forEach(function (piece) {
      if (piece.look === "tablets") {
        var cell = get(piece.text.replace(/[{}]/g, ""));
        if (cell && !isWord(cell) && cell.charAt(0) === "[") { out.push(["div", { "class": "fr-tablets" }, tabletNodes(cell, tablets, labels)]); }
        return;
      }
'''),
        ('''      var made = cellNodes(cells[table][which][n].pieces, get, (specs[table].form || {}).styles || {}, isWord);
''',
         '''      var made = cellNodes(cells[table][which][n].pieces, get, (specs[table].form || {}).styles || {}, isWord, manifest.tablets, labels);
'''),
        ('''    function lineOf(table, row, width, drawn) {
      var out = [["tr", { "data-table": table, "data-key": row.key }, drawn]];
''',
         '''    function lineOf(table, row, width, drawn, below) {
      var out = [["tr", { "data-table": table, "data-key": row.key }, drawn]].concat(below || []);
'''),
        ('''          rows = rows.concat(lineOf(x.table, x.row, columns.length, columns.map(function (_c, n) { return ["td", {}, nodes(x.table, "row", n, x.get)]; })));
''',
         '''          rows = rows.concat(lineOf(x.table, x.row, columns.length, columns.map(function (_c, n) { return ["td", {}, nodes(x.table, "row", n, x.get)]; }),
            (cells[x.table].under || []).map(function (c, n) {
              return ["tr", { "class": "fr-below", "data-under-of": x.table, "data-key": x.row.key, title: c.about }, [["td", { colspan: String(columns.length) }, nodes(x.table, "under", n, x.get)]]];
            })));
'''),
    ],
    "bin/report_builder/assets/js/report_page.js": [
        ('''      })[0] || null;
''',
         '''      })[0] || null;
      var last = node;   /* what the services say stands under the row, the words of the reader under both */
      while (row && last.nextSibling && last.nextSibling.getAttribute("data-under-of") === table && last.nextSibling.getAttribute("data-key") === key) { last = last.nextSibling; }
'''),
        ('''        if (text.trim() !== "") { said = line(text); if (gene) { below.insertBefore(said, area); } else { node.parentNode.insertBefore(said, node.nextSibling); } }
''',
         '''        if (text.trim() !== "") { said = line(text); if (gene) { below.insertBefore(said, area); } else { node.parentNode.insertBefore(said, last.nextSibling); } }
'''),
        ('''      node.parentNode.insertBefore(holder, (said || node).nextSibling);
''',
         '''      node.parentNode.insertBefore(holder, (said || last).nextSibling);
'''),
    ],
    "bin/report_builder/assets/css/report.css": [
        ('''/* what the outside services say, in the line of a variant: the words carry the meaning */
.tb { display: inline-block; border: 1px solid transparent; border-radius: 4px; padding: 0 6px; margin: 0 0 3px; font-size: 11.5px; font-weight: 600; line-height: 1.6; white-space: nowrap; }
.tb-strong { background: #b3261e; border-color: #b3261e; color: #fff; }
.tb-warm { background: #fbe3e1; border-color: #e7a7a1; color: #8c1d18; }
.tb-uncertain { background: #fdf1c9; border-color: #dcc36a; color: #654a00; }
.tb-benign { background: #dff2e4; border-color: #9fceab; color: #14532d; }
.tb-neutral { background: #e9edf0; border-color: #e9edf0; color: #33414e; }
.tb-none { background: #fff; border-color: #d5dbe0; color: #5b6773; font-weight: 400; }
.tb-not-asked, .tb-failed { background: #fff; border: 1px dashed #6d5a94; color: #54407d; font-weight: 400; font-style: italic; }

''',
         ''''''),
    ],
    "bin/report_builder/assets/css/final_report.css": [
        ('''tr.fr-note td { background: #f7f9fa; }
''',
         '''tr.fr-note td { background: #f7f9fa; }
.fr-table tr:has(+ .fr-below) > td { border-bottom: 0; padding-bottom: 1pt; }
.fr-below td { padding-top: 0; }

/* what the outside services say of a variant, on the page and on paper: the words carry
 * the meaning, the colour repeats it */
.tb { display: inline-block; border: 1px solid transparent; border-radius: 4px; padding: 0 6px; margin: 0 0 3px; font-size: 11.5px; font-weight: 600; line-height: 1.6; white-space: nowrap; }
.tb-strong { background: #b3261e; border-color: #b3261e; color: #fff; }
.tb-warm { background: #fbe3e1; border-color: #e7a7a1; color: #8c1d18; }
.tb-uncertain { background: #fdf1c9; border-color: #dcc36a; color: #654a00; }
.tb-benign { background: #dff2e4; border-color: #9fceab; color: #14532d; }
.tb-neutral { background: #e9edf0; border-color: #e9edf0; color: #33414e; }
.tb-none { background: #fff; border-color: #d5dbe0; color: #5b6773; font-weight: 400; }
.tb-not-asked, .tb-failed { background: #fff; border: 1px dashed #6d5a94; color: #54407d; font-weight: 400; font-style: italic; }
.fr .tb { font-size: 8pt; padding: 0 3pt; margin: 0 0 1.5pt; line-height: 1.4; border-radius: 2.5pt; }
'''),
        ('''  tr.fr-note { break-before: avoid; }
''',
         '''  tr.fr-note, tr.fr-below { break-before: avoid; }
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the tablets in the final report", ".the tablets in the final report.bak", EDITS))
