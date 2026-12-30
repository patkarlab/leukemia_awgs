#!/usr/bin/env python3
"""
test_report_final_drugs.py

The part Pharmacogenomics of the final report. The report is the constructed example
(tests/constructed_case/constructed_case.zip) with every row of its two tables.

  1. four columns           gene, drug, result and what it means, the last one the widest
  2. two groups             a heading above the entries with guideline dosing and one above the
                            others; a group without a row has none; the reader's order holds
                            inside a group; the heading can be written over
  3. what it says           genotype and phenotype in plain words, one sentence on the drug; no
                            source, count, level or place; a class of alleles that was not read
                            is named beside the sentence; the tab keeps all of it
  4. the summary            the entries with a finding, each with the position of the finding alone
  5. saved and loaded       the command line prints the page of the browser; a selection saved
                            before the short columns existed prints the same

Usage
-----
  python3 tests/test_report_final_drugs.py
"""

import csv
import io
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
NEW = ("result_short", "result_finding", "meaning_short")
LOOK = r"""() => { const part = document.querySelector('article.fr [data-part=drugs].fr-part'), said = n => { const c = n.cloneNode(true); c.querySelectorAll('.fr-screen').forEach(x => x.remove()); return c.textContent.replace(/\s+/g, ' ').trim(); };
  return { heads: Array.from(part.querySelectorAll('thead th')).map(h => [said(h), h.getBoundingClientRect().width]),
    rows: Array.from(part.querySelectorAll('tbody tr')).filter(r => r.dataset.table || r.classList.contains('fr-group')).map(r => [r.dataset.table || 'group', Array.from(r.children).slice(0, 4).map(said)]),
    summary: said(document.querySelector('article.fr tr[data-part=summary_drugs] td')) }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def entries() -> list:
    """The rows of the table of the entries, as the pipeline's step wrote them, each with the deletion of the
    whole entry that another step found."""
    with zipfile.ZipFile(final_driver.REPO / "tests" / "constructed_case" / "constructed_case.zip") as held:
        def table(ending):
            name = next(n for n in held.namelist() if n.endswith(ending))
            return list(csv.DictReader((line for line in io.StringIO(held.read(name).decode()) if not line.startswith("#")), delimiter="\t"))
        deleted = {r["entry"]: r["whole_entry_deletion"] for r in table(".pgx_entry_deletions.tsv")}
        return [dict(r, whole_entry_deletion=deleted[r["entry"]]) for r in table(".pgx_entries.tsv")]


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])

    def tasks(tmp, _manifest, given, _report):
        old = json.loads(json.dumps(given))
        for entry in old["tables"]["pgx_entries"]:
            for column in NEW:
                entry["cells"].pop(column, None)
        (tmp / "old.selection.json").write_text(json.dumps(old))
        few = json.loads(json.dumps(given))
        few["tables"]["pgx_entries"] = [e for e in few["tables"]["pgx_entries"] if e["cells"]["reporting_class"] != "prescriptive"]
        few["tables"].pop("pharmacogenomics", None)
        few["order"] = {"blocks": [], "rows": {"drugs": [f"pgx_entries|{e['key']}" for e in reversed(given["tables"]["pgx_entries"])]}}
        (tmp / "few.selection.json").write_text(json.dumps(few))
        saved = str(tmp / "saved.selection.json")
        return [["", "load", str(tmp / "given.selection.json")], ["start", "ask", LOOK], ["paper", "paper"],
                ["", "type", '[data-text^="group:drugs:"]', "Made-up heading"], ["written", "ask", LOOK], ["", "save", saved], ["paper saved", "paper"],
                ["command", "command", saved, str(tmp / "final.html")], ["few", "load", str(tmp / "few.selection.json")], ["one group", "ask", LOOK],
                ["", "load", str(tmp / "old.selection.json")], ["old", "ask", LOOK],
                ["", "show", str(tmp / "final.html")], ["command page", "paper"]]
    seen = final_driver.run(__file__, tasks, {"cn_hypotheses": 1, "cn_changes": 3, "variants_pass": 2, "pgx_entries": 18, "pharmacogenomics": 11})
    check("the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
    if not seen or "failed" in seen:
        return finish()
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    start, words, made = seen["start"], final_driver.words, {r["entry"]: r for r in entries()}

    # ---- 1
    widths = [w for _h, w in start["heads"]]
    check("1 four columns", [h for h, _w in start["heads"]] == ["Gene", "Drug", "Result", "What it means"], start["heads"])
    check("1 what it means is the widest", max(widths) == widths[3] and widths[3] > 0.36 * sum(widths), widths)

    # ---- 2
    at = [n for n, (table, _c) in enumerate(start["rows"]) if table == "group"]
    check("2 two groups, guideline dosing first", [start["rows"][n][1] for n in at] == [["Guideline dosing"], ["Information only, no dosing advice"]] and at[0] == 0, [(t, c[0]) for t, c in start["rows"]])
    group = {cells[0]: n > at[-1] for n, (table, cells) in enumerate(start["rows"]) if table == "pgx_entries"}
    check("2 the rows of the engine's table stand in them too", {"pharmacogenomics"} <= {t for t, _c in start["rows"][:at[-1]]} & {t for t, _c in start["rows"][at[-1]:]}, at)
    check("2 every entry stands in the group of its class", group and all(other == (made[e]["reporting_class"] != "prescriptive") for e, other in group.items()), group)
    check("2 the heading can be written over", ["group", ["Made-up heading"]] in seen["written"]["rows"], seen["written"]["rows"][:1])
    check("2 a group without a row has no heading", [c for t, c in seen["one group"]["rows"] if t == "group"] == [["Information only, no dosing advice"]], seen["one group"]["rows"][:2])

    listed = [c[0] for t, c in seen["one group"]["rows"] if t == "pgx_entries"]
    check("2 the reader's order holds inside a group", listed == [e for e in reversed(list(group)) if group[e]] or listed == [e for e in reversed(list(made)) if group[e]], listed)

    # ---- 3
    rows = {cells[0]: cells for table, cells in start["rows"] if table == "pgx_entries"}
    check("3 the cells are the short columns", len(rows) == len(made) and all([c[2], c[3]] == [made[e]["result_short"] + ("" if made[e]["whole_entry_deletion"] == "none" else made[e]["whole_entry_deletion"]), made[e]["meaning_short"]] for e, c in rows.items()),
          [(c, made[e]["result_short"]) for e, c in rows.items() if c[2] != made[e]["result_short"]][:3])
    check("3 no source, count or note of the common allele", not any(w in " ".join(c) for c in rows.values() for w in ("counted", "a made-up source", "(the common allele)", "Not a negative result")), rows)
    unread = [e for e in made if "Not read:" in made[e]["meaning_short"]]
    check("3 a class that was not read is named", unread and all("for the alleles read. Not read: " in rows[e][3] for e in unread), unread)
    check("3 the table of the tab keeps the counts and the source", any("counted reads" in r["detail"] and "a made-up source" in r["detail"] for r in made.values()))

    # ---- 4
    found = [r for r in made.values() if r["state"] == "finding"]
    check("4 every entry with a finding and no other", all(r["entry"] in start["summary"] for r in found) and not any(f"{r['entry']} " in start["summary"] for r in made.values() if r["state"] != "finding"), start["summary"])
    check("4 each with the position of its finding alone", all(f"{r['entry']} {r['result_finding']}" in start["summary"] for r in found) and any(r["result_finding"] != r["result_short"] and ";" in r["result_short"] for r in found), start["summary"])

    # ---- 5
    check("5 the command line prints the page of the browser", seen["command"][0] == 0 and words(seen["command page"]) == words(seen["paper saved"]))
    check("5 a selection saved before prints the same", seen["old"]["rows"] == start["rows"] and seen["old"]["summary"] == start["summary"], [(a, b) for a, b in zip(seen["old"]["rows"], start["rows"]) if a != b][:2])
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
