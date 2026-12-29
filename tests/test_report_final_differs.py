#!/usr/bin/env python3
"""
test_report_final_differs.py

What the final report says where the tables differ from a selection made earlier. The report
is the constructed example (tests/constructed_case/constructed_case.zip); the selection is
changed here as if an earlier report had other cells.

  1. wording only      another meaning, reason or source: nothing is said, the new wording stands
  2. a result          one line above the page counts it; the list has was and is now. So has a
                       row the reader excluded
  3. a row that is gone, of a table and a chosen hypothesis, stands in the same line
  4. never on the page not on paper, not from the command line, whose log and last line say it
  5. printing, saving  asks once and does not block
  6. Accept            stores the new values: gone at once, and after saving and loading; what
                       the reader wrote stays, an edit over a changed original still waits
  7. the asset table   every column is a result or a wording

Usage
-----
  python3 tests/test_report_final_differs.py
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
OLD, REPO = "an earlier value", Path(__file__).resolve().parent.parent
NOTICE = r"""() => { const n = document.getElementById('final-differs'), p = document.querySelector('article.fr');
  return { said: n ? n.querySelector('strong').textContent : null, list: n ? Array.from(n.querySelectorAll('li')).map(l => l.textContent) : [], on_page: !!(n && p.contains(n)),
    screen: n ? n.classList.contains('fr-screen') : null, waits: p.querySelectorAll('[data-waits]').length, boxes: Array.from(p.querySelectorAll('.fr-warning li')).map(l => l.textContent), printed: window.PRINTED || 0,
    chosen: window.REPORT_PAGE.chosenKey ? window.REPORT_PAGE.chosenKey('cn_hypotheses') : null }; }"""
STUB = "() => { window.PRINTED = 0; window.print = () => { window.PRINTED += 1; }; }"


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {str(detail)[-700:]}")


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    held = {}

    def tasks(tmp, manifest, given, _report):
        specs = {t["id"]: t for t in manifest["tables"]}
        choice = next(t["id"] for t in manifest["tables"] if t.get("choice"))

        def write(name, data):
            (tmp / name).write_text(json.dumps(data))
            return str(tmp / name)
        # another wording in every row of every table
        wording = copy.deepcopy(given)
        n = 0
        for table, rows in wording["tables"].items():
            for row in rows:
                for column in set(row["cells"]) - set(specs[table]["results"]):
                    row["cells"][column], n = OLD, n + 1
        # a result of an included and of an excluded row, a row that is gone, an edit whose original changed
        result = copy.deepcopy(wording)
        table = "variants_pass"
        one, two = result["tables"][table][0], result["tables"][table].pop(1)
        column = next(c for c in specs[table]["results"] if one["cells"][c] not in ("", "."))
        held.update(n=n, table=table, column=column, label=specs[table]["labels"].get(column, column), now=one["cells"][column], key=one["key"], excluded=two["key"],
                    labels=manifest["labels"], choice=choice, start=specs[choice]["choice"]["start"], specs=specs)
        one["cells"][column] = two["cells"][column] = OLD
        result["excluded"] = {table: [dict(two, reason="a reason of the reader")]}
        result["tables"]["cn_drivers"].append({"key": "gone", "cells": {}})
        result["interpretations"] = {table: {one["key"]: "words of the reader"}}
        result["edits"] = {"title": {"was": [["a title that stood here", ""]], "is": [["a title of the reader", ""]]}}
        # one result alone, and a hypothesis that is gone
        single = copy.deepcopy(given)
        single["tables"][table][0]["cells"][column] = OLD
        lost = copy.deepcopy(given)
        lost["tables"].pop(choice)
        lost["choices"] = dict(lost.get("choices") or {}, chosen={choice: {"key": "no such hypothesis", "start": "", "lines": {}}})
        w, r = write("wording.selection.json", wording), write("result.selection.json", result)
        s, g = write("single.selection.json", single), write("lost.selection.json", lost)
        before, after, asked = str(tmp / "before.selection.json"), str(tmp / "after.selection.json"), str(tmp / "asked.selection.json")
        return [["", "ask", STUB], ["", "load", w], ["wording", "ask", NOTICE], ["paper wording", "paper"],
                ["", "load", r], ["result", "ask", NOTICE], ["paper result", "paper"], ["command", "command", r, str(tmp / "result.html")],
                ["", "answer", "no"], ["", "click", "#final-print"], ["first", "ask", NOTICE], ["", "click", "#final-print"], ["second", "ask", NOTICE], ["", "save", before],
                ["", "answer", "yes"], ["", "load", s], ["single", "ask", NOTICE], ["", "save", asked],
                ["", "load", r], ["", "click", "#final-accept"], ["accepted", "ask", NOTICE], ["", "save", after], ["paper accepted", "paper"],
                ["", "load", after], ["loaded", "ask", NOTICE], ["", "click", "#final-print"], ["third", "ask", NOTICE], ["command after", "command", after, str(tmp / "after.html")],
                ["", "load", g], ["lost", "ask", NOTICE], ["", "click", "#final-accept"], ["found", "ask", NOTICE]]
    seen = final_driver.run(__file__, tasks)
    check("the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
    if seen and "failed" not in seen:
        judge(seen, held)
    # ---- 7
    sys.path[:0] = [str(REPO / "bin" / "report_builder")]
    import report_config
    cfg = report_config.ReportConfig(REPO / "assets")
    results = {t: cfg.results(t) for t in cfg.columns}
    check("7 the keys of the rows, the calls and the numbers are results; the meanings, reasons and sources are wording",
          {"state", "result", "result_short"} & set(results["pgx_entries"]) == {"state", "result", "result_short"} and not {"meaning", "meaning_short", "detail", "reason"} & set(results["pgx_entries"])
          and {"VAF_pct", "ALT_COUNT", "VV_HGVSc", "ClinVar"} <= set(results["variants_pass"]) and "tier" in results["rearrangement_events"] and "evidence" not in results["rearrangement_events"]
          and "zygosity" in results["germline_candidates"] and "origin_note" not in results["germline_candidates"], results["pgx_entries"])
    check("7 every table compares something", all(results.values()), [t for t, r in results.items() if not r])
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


def judge(seen, held):
    words, labels, table = final_driver.words, held["labels"], held["table"]
    title = held["specs"][table]["title"]
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    # ---- 1
    check("1 another wording: nothing is said, and the new one stands", held["n"] > 20 and seen["wording"]["said"] is None and OLD not in words(seen["paper wording"]), (held["n"], seen["wording"]))
    # ---- 2, 3
    got = seen["result"]
    check("2 the results that differ are counted in one line, the row that is gone with them", got["said"] == labels["final_differs_many"].replace("{n}", "2") + " " + labels["final_gone_one"], got["said"])
    check("2 one alone reads as one", seen["single"]["said"] == labels["final_differs_one"] and len(seen["single"]["list"]) == 1, seen["single"])
    lines = [line for line in got["list"] if f"{held['label']}: was “{OLD}”, is now “" in line and line.endswith(f"({title})")]
    check("2 the list says what was and what is, for the included and the excluded row", len(got["list"]) == 3 and len(lines) == 2 and f"is now “{held['now']}”" in lines[0], got["list"])
    check("3 and names the row that is gone", got["list"][2].startswith("gone: no longer in the table."), got["list"])
    check("3 a chosen hypothesis that is gone stands there too", seen["lost"]["said"] == labels["final_gone_one"] and "no such hypothesis" in seen["lost"]["list"][0], seen["lost"])
    check("3 accepted, the report starts on its own again", seen["found"]["said"] is None and seen["found"]["chosen"] in (None, held["start"]), seen["found"])
    # ---- 4
    check("4 it is on the screen and not on the page", got["screen"] and not got["on_page"] and not [b for b in got["boxes"] if not b.startswith("An edited text is not applied")] and OLD not in words(seen["paper result"]) and labels["final_accept"] not in words(seen["paper result"]).split(), (got["on_page"], got["boxes"], OLD in words(seen["paper result"]), words(seen["paper result"])[max(0, words(seen["paper result"]).find(OLD) - 200):][:300]))
    page = words(seen["files"]["result.html"])
    check("4 the command line says it in its log and at its end, not on the page", OLD not in page and "is no longer in the table" not in page and seen["command"][0] == 0
          and f"was '{OLD}', is now" in seen["command"][1] and "not accepted by the reader: 2 result(s) differ from the selection, 1 selected row(s)" in seen["command"][1].strip().split("\n")[-2] + seen["command"][1].strip().split("\n")[-1], seen["command"])
    # ---- 5
    sure = [q for q in seen["questions"] if q.startswith(labels["final_open_sure"].split("{")[0])]
    check("5 printing asks once, and the answer no holds it back that time only", seen["first"]["printed"] == 0 and seen["second"]["printed"] == 1, (seen["first"], seen["second"]))
    check("5 saving asks too, for another list, and saves", len(sure) == 2 and labels["final_differs_one"] in sure[1] and "asked.selection.json" in seen["files"], sure)

    def cell(name, kind="tables"):
        return next(r for r in json.loads(seen["files"][name])[kind][table] if r["key"] == held["key" if kind == "tables" else "excluded"])
    check("5 what is not accepted is saved as it was", cell("before.selection.json")["cells"][held["column"]] == OLD)
    # ---- 6
    check("6 accepted: the line goes at once", seen["accepted"]["said"] is None and seen["accepted"]["list"] == [], seen["accepted"])
    after = json.loads(seen["files"]["after.selection.json"])
    check("6 the new values are stored, of both rows, with the reason", cell("after.selection.json")["cells"][held["column"]] == held["now"] and cell("after.selection.json", "excluded")["cells"][held["column"]] != OLD
          and cell("after.selection.json", "excluded")["reason"] == "a reason of the reader" and OLD not in json.dumps(after["tables"]) + json.dumps(after["excluded"]))
    check("6 the row that is gone has left the selection", "gone" not in [r["key"] for r in after["tables"].get("cn_drivers", [])])
    check("6 it does not come back, and nothing is asked any more", seen["loaded"]["said"] is None and seen["third"]["printed"] == 2 and "not accepted" not in seen["command after"][1], (seen["loaded"], seen["command after"]))
    check("6 what the reader wrote stays, and an edit over a changed original waits as before", after["interpretations"][table][held["key"]] == "words of the reader" and got["waits"] == 1
          and seen["accepted"]["waits"] == seen["loaded"]["waits"] == 1 and after["edits"]["title"]["is"] == [["a title of the reader", ""]], (got["waits"], seen["accepted"]["waits"]))


if __name__ == "__main__":
    sys.exit(main())
