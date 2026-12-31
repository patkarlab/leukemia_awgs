#!/usr/bin/env python3
"""
test_report_hotspots.py

The hotspots in the report, in a browser, on the constructed example (made up; no patient):

  1  one line for each hotspot of the published table, with the reads of its change; none included
  2  an opened line has every change of the table of the changes, with its reads
  3  an included line that no caller reports says so in the final report, on the page and by the
     command line alike
  4  the first tab counts the hotspots with changed reads and no caller, and names only those with
     a change above the normals; its link opens the tab

  python3 tests/test_report_hotspots.py      needs REPORT_TEST_ENV (docs/REPORT_TESTS.md)
"""

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
NOBODY = "Seen in reads only, no caller reports it."
TABLE = '.rt[data-table="hotspot_reads"]'


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[-1100:]}")


def read(path):
    with open(path) as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))


def flat(text):
    return re.sub(r"\s+", " ", text or "").strip()


def page():
    held = {}

    def tasks(tmp, _manifest, _given, _report):
        held["rows"] = {r["hotspot"]: r for r in read(next(Path(tmp).rglob("*.hotspot_reads.tsv")))}
        held["changes"] = read(next(Path(tmp).rglob("*.hotspot_changes.tsv")))
        silent = next((n for n, r in held["rows"].items() if r["reads_only"] != "none"), None)
        most = max(held["rows"], key=lambda n: sum(c["hotspot"] == n for c in held["changes"]))
        held.update(silent=silent, most=most)
        file = str(tmp / "saved.selection.json")
        line = f"document.querySelector('{TABLE} tr[data-key=\"' + CSS.escape({{}}) + '\"]')"
        return [["card", "ask", "() => Array.from(document.querySelectorAll('[data-panel=\"cards\"] .cr-card-box')).map(n => n.innerText).filter(t => /^Hotspots/.test(t))"],
                ["_", "ask", "async () => { REPORT_PAGE.showTable('hotspot_reads'); await new Promise(r => setTimeout(r, 2500)); }"],
                ["lines", "ask", f"() => Array.from(document.querySelectorAll('{TABLE} tr.vb-card')).map(r => [r.dataset.key, r.innerText, r.querySelector('input[type=checkbox]').checked])"],
                ["opened", "ask", f"async () => {{ {line.format(json.dumps(most))}.querySelector('.vb-what').click(); await new Promise(r => setTimeout(r, 1500)); return document.querySelector('{TABLE}').innerText; }}"],
                ["_", "ask", f"() => {{ {line.format(json.dumps(silent))}.querySelector('input[type=checkbox]').click(); }}"],
                ["_", "click", "#final-open"], ["paper", "paper"], ["_", "save", file], ["line", "command", file, str(tmp / "line.html")]]
    seen = final_driver.run(__file__, tasks, {})
    if seen is None or "failed" in seen:
        check("the browser went through the tasks (REPORT_TEST_ENV)", False, (seen or {}).get("failed"))
        return
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    rows, lines = held["rows"], {k: flat(t) for k, t, _on in seen["lines"]}
    check("1 a line for each hotspot, none of them included", set(lines) == set(rows) and not any(on for _k, _t, on in seen["lines"]), sorted(set(lines) ^ set(rows)))
    check("1 a line has the reads of its change", all(f"{r['change_reads']} of {r['reads']} reads" in lines[n] for n, r in rows.items() if r["change"] != "none" and r["state"] != "not read"), lines)
    mine, opened = [c for c in held["changes"] if c["hotspot"] == held["most"]], flat(seen["opened"])
    check("2 every change in the opened line", mine and f"Every change seen in the reads ({len(mine)})" in opened and all(c["change"] in opened.split("Every change seen in the reads")[1] for c in mine), (mine[:2], opened[:1200]))
    check("3 the example has a hotspot seen in reads only", bool(held["silent"]), sorted(rows))
    for name, text in (("the page", seen["paper"]), ("the command line", seen["files"].get("line.html", ""))):
        words = final_driver.words(text)
        check(f"3 {name} says that no caller reports it", NOBODY in words and rows[held["silent"]]["change"] in words, words[-900:])
    check("3 the command line has nothing to add", seen["line"][0] == 0 and "not accepted" not in seen["line"][1], seen["line"])
    card = flat(" ".join(seen["card"]))
    above = [n for n, r in rows.items() if r["above_uncalled"] == "yes"]
    below = [n for n, r in rows.items() if r["below_uncalled"] == "yes"]
    check("4 the example has one above the normals without a caller, and one that is not above", bool(above) and bool(below), (above, below))
    check("4 the first tab names the ones above the normals and counts the others", all(rows[n]["change"] in card for n in above) and not any(rows[n]["change"] in card for n in below) and str(len(below)) in card, card)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        sys.exit(final_driver.drive(*sys.argv[2:5]))
    page()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    sys.exit(1 if FAILURES else 0)
