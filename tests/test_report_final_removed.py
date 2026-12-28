#!/usr/bin/env python3
"""
test_report_final_removed.py

Everything of the final report can be left out: every line of the diagnostic summary, every
section, every row and every drawing has a small x. The report is the constructed example
(tests/constructed_case/constructed_case.zip).

  1. what has an x          every line, section, row and drawing; not a failed check, and not
                            "The software makes no diagnosis"
  2. a section              asks once, with the number of its rows; on "no" nothing changes; it
                            goes with its heading; its rows stay included on the tabs
  3. a row                  goes wherever the page names it, with what stands under it; the last
                            row of a section takes the heading along
  4. a line, a drawing      go
  5. the bar                says how many parts are left out, names them, puts back one or all
  6. "Remove empty parts"   takes out what holds nothing; it comes back when it holds something
  7. saved and loaded       with the selection; one saved earlier loads; the command line prints
                            the page of the browser
  8. on paper               no x

Usage
-----
  python3 tests/test_report_final_removed.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
LOOK = r"""() => { const p = document.querySelector('article.fr'), all = q => Array.from(p.querySelectorAll(q)); return {
  blocks: all('[data-block]').map(n => n.dataset.block), lines: all('tbody[data-rows="summary"] > tr').map(n => n.dataset.part),
  rows: all('tr[data-table][data-key]').map(n => n.dataset.table + '|' + n.dataset.key), under: all('.fr-below').map(n => n.dataset.underOf + '|' + n.dataset.key),
  x: all('.fr-x').map(n => n.dataset.leaves), always: all('[data-always]').map(n => [n.dataset.always, !!n.querySelector('.fr-x')]), foot: p.querySelector('.fr-foot').textContent,
  summary: p.querySelector('.fr-summary') ? p.querySelector('.fr-summary').textContent : null, headings: all('h2').map(n => n.textContent),
  said: document.querySelector('#final-removed > summary').textContent, names: Array.from(document.querySelectorAll('[data-removed]')).map(n => [n.dataset.removed, n.firstChild.textContent]),
  included: window.REPORT_PAGE.selection().count(), empty_off: document.getElementById('final-remove-empty').disabled }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def x(name):
    return f'.fr-x[data-leaves="{name}"]'


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    held = {}

    def tasks(tmp, manifest, given, _report):
        given["tables"].pop("germline_candidates")
        given["drawings"] = [{"id": "circle"}, {"id": "genome"}]
        rows = {t: [f"{t}|{e['key']}" for e in entries] for t, entries in given["tables"].items()}
        part = {t["table"]: s["id"] for s in manifest["final"]["sections"] if s["kind"] == "table" for t in s["tables"]}
        held.update(rows=rows, part=part, n=sum(map(len, rows.values())), later=manifest)
        pgx = rows["pgx_entries"]
        (tmp / "earlier.selection.json").write_text(json.dumps(given))
        return [
            ["", "load", str(tmp / "given.selection.json")], ["start", "ask", LOOK],
            ["", "answer", "no"], ["", "click", x("block:variants")], ["no", "ask", LOOK],
            ["", "answer", "yes"], ["", "click", x("block:variants")], ["section", "ask", LOOK],
            ["", "click", x("row:" + rows["rearrangement_events"][0])], ["row", "ask", LOOK],
            *[["", "click", x("row:" + r)] for r in pgx], ["last row", "ask", LOOK],
            ["", "click", x("line:summary_rearrangements")], ["", "click", x("block:drawing:circle")], ["", "click", x("block:drawing:genome")], ["more", "ask", LOOK],
            ["", "click", "#final-remove-empty"], ["empty", "ask", LOOK],
            ["", "save", str(tmp / "saved.selection.json")], ["paper", "paper"],
            ["", "click", "#final-removed > summary"], ["", "click", f'[data-removed="row:{pgx[1]}"] button'], ["one back", "ask", LOOK],
            ["", "click", "#final-removed > summary"], ["", "click", "#final-put-back-all"], ["all back", "ask", LOOK],
            ["", "load", str(tmp / "saved.selection.json")], ["loaded", "ask", LOOK],
            ["", "ask", """() => { const P = window.REPORT_PAGE, t = P.tables.germline_candidates; window.FIRST = null; P.showTable('germline_candidates'); }"""],
            ["", "ask", """() => new Promise(r => setTimeout(() => { const b = document.querySelector('.rt[data-table="germline_candidates"] tbody [data-act="include"], .rt[data-table="germline_candidates"] tbody input[type=checkbox]'); b.click();
              document.getElementById('final-open').click(); setTimeout(r, 900); }, 700))"""], ["later", "ask", LOOK],
            ["", "load", str(tmp / "earlier.selection.json")], ["earlier", "ask", LOOK],
            ["command", "command", str(tmp / "saved.selection.json"), str(tmp / "final.html")], ["", "show", str(tmp / "final.html")], ["command page", "paper"],
            ["command x", "ask", "() => document.querySelectorAll('.fr-x').length"]]
    seen = final_driver.run(__file__, tasks)
    check("the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
    if not seen or "failed" in seen:
        return finish()
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    start, rows, n = seen["start"], held["rows"], held["n"]

    # ---- 1
    there = set(start["x"])
    lacking = [b for b in start["blocks"] if b != "summary" and "block:" + b not in there] + [r for r in start["lines"] if "line:" + r not in there] + [r for r in start["rows"] if "row:" + r not in there]
    check("1 every line, section, row and drawing has an x", not lacking and "block:drawing:circle" in there and "block:drawing:genome" in there and "summary:lines" in there, lacking)
    check("1 a failed check has none, another line of the head has", dict(start["always"])["checks"] is False and dict(start["always"])["below"] is True, start["always"])
    check("1 nothing is left out at first", start["said"].startswith("0 ") and start["names"] == [])

    # ---- 2
    k = len(rows["variants_pass"])
    check("2 a section with rows asks, once, and says how many", len(seen["questions"]) == 2 and all(f"{k} included rows" in q for q in seen["questions"]), seen["questions"])
    check("2 on no, nothing changes", seen["no"] == start)
    one = seen["section"]
    check("2 the section goes with its heading and its rows", "variants" not in one["blocks"] and "Small variants" not in one["headings"] and not [r for r in one["rows"] + one["under"] if r.startswith("variants_pass")], one["blocks"])
    check("2 its rows stay included", one["included"] == start["included"] == n, (one["included"], n))
    check("5 the bar counts it and names it", one["said"].startswith("1 ") and one["names"] == [["block:variants", "Small variants"]], one["names"])

    # ---- 3
    gone = rows["rearrangement_events"][0]
    title = next(t for name, t in seen["row"]["names"] if name == "row:" + gone)
    check("3 a row goes, and the summary does not name it any more", gone not in seen["row"]["rows"] and title in one["summary"].replace(" ", " ") and title not in seen["row"]["summary"] and seen["row"]["included"] == n, title)
    check("3 the last row takes the heading and the line of the summary along", "drugs" not in seen["last row"]["blocks"] and "summary_drugs" not in seen["last row"]["lines"] and "summary_drugs" in seen["row"]["lines"], seen["last row"]["lines"])

    # ---- 4, 6
    more, empty = seen["more"], seen["empty"]
    check("4 a line and the drawings go", "summary_rearrangements" not in more["lines"] and not [b for b in more["blocks"] if b.startswith("drawing:")] and "rearrangements" in more["blocks"], more["blocks"])
    check("6 what holds nothing goes at once", "germline" in more["blocks"] and "germline" not in empty["blocks"] and "summary_germline" in more["lines"] and "summary_germline" not in empty["lines"] and empty["empty_off"], empty["lines"])
    check("6 and nothing else", set(more["blocks"]) - set(empty["blocks"]) == {"germline"} and empty["rows"] == more["rows"], empty["blocks"])
    later = seen["later"]
    check("6 it comes back when it holds something", "germline" in later["blocks"] and "summary_germline" in later["lines"] and later["included"] == n + 1, later["blocks"])

    # ---- 5
    check("5 one is put back", rows["pgx_entries"][1] in seen["one back"]["rows"] and rows["pgx_entries"][0] not in seen["one back"]["rows"], seen["one back"]["rows"])
    check("5 all are put back", {k: v for k, v in seen["all back"].items()} == start)

    # ---- 7, 8
    saved = json.loads(seen["files"]["saved.selection.json"])
    check("7 what is left out is saved with the selection", saved["removed"].get("block:variants") == "part" and saved["removed"].get("block:germline") == "empty", saved.get("removed"))
    check("7 and loaded with it", seen["loaded"] == empty)
    check("7 a selection saved earlier has none and loads", seen["earlier"] == start)
    check("7 the command line prints the page of the browser", seen["command"][0] == 0 and final_driver.words(seen["command page"]) == final_driver.words(seen["paper"]), seen["command"][1])
    check("8 no x on paper", "fr-x" not in seen["paper"] and seen["command x"] == 0)
    check("8 the last line of the foot stays", "The software makes no diagnosis." in empty["foot"])
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
