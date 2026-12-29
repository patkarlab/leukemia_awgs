#!/usr/bin/env python3
"""
test_report_final_small_print.py

The small print of the final report, and what of it stands elsewhere. The report is the
constructed example (tests/constructed_case/constructed_case.zip).

  1. abbreviations          only those that occur on the page (assets/report_abbreviations.tsv);
                            one whose word the reader writes over goes, one that is written in
                            comes, at once
  2. each can be left out   and put back, and written over; so can the whole line
  3. what has left the page the filters, the versions and the sources that are not printed stand
                            on the tab Files
  4. another build          the box is on the screen only, and can be closed; on paper and from
                            the command line there is none; the standard error says it
  5. saved and loaded       the command line prints the page of the browser

Usage
-----
  python3 tests/test_report_final_small_print.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
OTHER = "0123456789ab"
LOOK = r"""() => { const p = document.querySelector('article.fr'), box = document.getElementById('final-build');
  const said = n => { const c = n.cloneNode(true); c.querySelectorAll('.fr-screen').forEach(x => x.remove()); return c.textContent; };
  return { held: Array.from(p.querySelectorAll('[data-abbreviation]')).map(n => n.dataset.abbreviation), fine: Array.from(p.querySelectorAll('.fr-fine')).map(said),
    x: p.querySelectorAll('.fr-fine .fr-x').length, build: box ? [box.textContent, getComputedStyle(box).display] : null, removed: window.REPORT_PAGE.selection().removed }; }"""
FILES = r"""() => { const n = document.querySelector('[data-panel=record]'); window.REPORT_PAGE.showTab(n.closest('.cr-tab').dataset.tab, n.closest('.cr-part').dataset.part);
  return Array.from(n.querySelectorAll('.final-part')).map(p => [p.dataset.part, p.textContent.length]); }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    held = {}

    def tasks(tmp, manifest, given, _report):
        given["build"] = OTHER
        held.update(build=manifest["build"], abbreviations=manifest["final"]["abbreviations"], labels=manifest["labels"])
        saved = str(tmp / "saved.selection.json")
        n50 = '[data-text="quality:n50"]'
        return [["", "load", str(tmp / "given.selection.json")], ["start", "ask", LOOK], ["paper", "paper"], ["early", "command", str(tmp / "given.selection.json"), str(tmp / "early.html")],
                ["", "click", "#final-build button"], ["closed", "ask", LOOK], ["", "click", '[data-leaves="field:sex"]'], ["still closed", "ask", LOOK],
                ["", "type", n50, "half of the bases"], ["", "type", '[data-text="title"]', "A title that says VUS"], ["written", "ask", LOOK],
                ["", "type", '[data-text="abbr:VUS"]', "VUS, a meaning of the reader"], ["", "save", saved], ["paper saved", "paper"],
                ["command", "command", saved, str(tmp / "final.html")],
                ["", "ask", """() => document.querySelector('[data-leaves="abbr:VUS"]').click()"""], ["without", "ask", LOOK],
                ["", "ask", """() => { document.getElementById('final-put-back-all').click(); }"""], ["back", "ask", LOOK],
                ["", "ask", """() => document.querySelector('[data-leaves="fine:abbreviations"]').click()"""], ["none", "ask", LOOK],
                ["tab Files", "ask", FILES], ["", "load", saved], ["loaded", "ask", LOOK],
                ["", "show", str(tmp / "early.html")], ["early page", "paper"], ["", "show", str(tmp / "final.html")], ["command page", "paper"]]
    seen = final_driver.run(__file__, tasks)
    check("the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
    if not seen or "failed" in seen:
        return finish()
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    start, written, words = seen["start"], seen["written"], final_driver.words

    # ---- 1
    page = words(seen["paper"])
    body = page[:page.rindex(held["labels"]["final_abbreviations_title"])]
    check("1 the small print is one line, of the abbreviations", len(start["fine"]) == 1 and start["fine"][0].startswith(held["labels"]["final_abbreviations_title"] + ": ") and start["fine"][0].endswith("."), start["fine"])
    check("1 each of them stands on the page", "N50" in start["held"] and all(any(w in body for w in a["words"]) for a in held["abbreviations"] if a["id"] in start["held"]), start["held"])
    check("1 the words of the page change, and the small print with them", "N50" not in written["held"] and "VUS" in written["held"], written["held"])

    # ---- 2
    check("2 one can be left out", "VUS" not in seen["without"]["held"] and seen["without"]["removed"].get("abbr:VUS") == "part", seen["without"])
    check("2 and put back", "VUS" in seen["back"]["held"] and "VUS, a meaning of the reader" in seen["back"]["fine"][0], seen["back"]["fine"])
    check("2 so can the line", seen["none"]["fine"] == [] and seen["none"]["held"] == [])

    # ---- 3
    files = dict(seen["tab Files"])
    check("3 the tab Files holds the filters, the sources and the versions", all(files.get(k, 0) > 40 for k in ("filters", "sources", "versions")), files)

    # ---- 4
    check("4 another build is said on the screen, with both builds", start["build"] and OTHER in start["build"][0] and held["build"] in start["build"][0], start["build"])
    check("4 the box can be closed and stays closed", seen["closed"]["build"] is None and seen["still closed"]["build"] is None)
    check("4 it is not on paper and not on the page of the command line", OTHER not in seen["paper"] and OTHER not in seen["early page"] and seen["early"][0] == 0)
    check("4 the standard error says it", f"the selection was made on build {OTHER}" in seen["early"][1], seen["early"][1])
    check("4 a selection saved now is of this build", json.loads(seen["files"]["saved.selection.json"])["build"] == held["build"] and seen["loaded"]["build"] is None)

    # ---- 5
    check("5 the command line prints the page of the browser", seen["command"][0] == 0 and words(seen["command page"]) == words(seen["paper saved"]), (words(seen["command page"])[-300:], words(seen["paper saved"])[-300:]))
    check("5 and before anything was changed", words(seen["early page"]) == words(seen["paper"]))
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
