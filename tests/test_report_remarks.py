#!/usr/bin/env python3
"""
test_report_remarks.py

What must be read with a cell (rule remarks of assets/report_forms.tsv) stands beneath it
wherever the page draws the cell. The report is the constructed example
(tests/constructed_case/constructed_case.zip), whose made-up table of known places says of a
named deletion of the defining tier that it is no deletion, and of a loss that it is inherited.

  1. the tables             the column of the rule stands in the report; the words of the event
                            are those of its records. There is no event at its place: it says so in
                            place of the tier, the dictionary's tier stands in a column of its own,
                            and the card of the defining events does not name it
  2. where the name stands  the front page, the tab Genes, the row of the tab Rearrangements and
                            the opened row, the changes of copy number, the lines of the genes a
                            loss or a gain is highlighted for: the words stand there
  3. "defining"             no row of the page says it of that event without the words
  4. the final report       the row and the line of the summary have the words, in the browser
                            and in the page of the command line
  5. where nothing is known nothing is drawn
  6. two transcripts        the consequence of one made-up variant is of another transcript than its
                            descriptions: the line, the opened record and the tab Genes name the
                            transcript beside each; no other line does
  7. the population         the tablet names its source, and a gnomAD filter that is not passed

Usage
-----
  python3 tests/test_report_remarks.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
EVENTS, CHANGES = "rearrangement_events", "cn_changes"
PLACE, INHERITED = "No deletion: made up.", "Made-up inherited loss"
STRANDS = "error of the assay at a methylated CpG"         # the line on the strands of a variant: tests/test_normal_reads.py
NAMED = "del(4)(q12q12), constructed"
TIERS = ("event_name", "tier", "dictionary_tier")
ROWS = {"cn_hypotheses": 1}
# The words of every remark that is seen, with the row, card line or heading it stands in; and
# every row in view that says "defining" of the deletion, with all its words.
SEEN = r"""() => { const shown = n => n.getClientRects().length > 0, words = n => n.innerText.replace(/\s+/g, ' ');
  const row = n => n.closest('tr') || n.closest('.cr-line') || n.closest('.cr-remarks') || n.parentElement;
  return { remarks: Array.from(document.querySelectorAll('.rt-remark')).filter(shown).map(n => [n.textContent, words(row(n))]),
           defining: Array.from(document.querySelectorAll('tr')).filter(n => shown(n) && /defining/.test(n.innerText) && n.innerText.includes('NAME')).map(words) }; }"""

VARIANTS, TWO, OWN, OTHER = "variants_pass", "GENE5", "on NM_000000001.1, other transcript", "on NM_000000002.1, other transcript"
# The lines of the variants with their tablet of the population, then the cells of the opened record of one.
LINES = r"""async () => { window.REPORT_PAGE.showTable('variants_pass'); await new Promise(r => setTimeout(r, 1200));
  const words = n => n.innerText.replace(/\s+/g, ' '), lines = Array.from(document.querySelectorAll('.rt[data-table="variants_pass"] tr.vb-card'));
  const out = { lines: lines.map(n => [words(n.querySelector('.vb-title')), Array.from(n.querySelectorAll('.vb-remark')).map(words), words(n.querySelector('[data-tablet="population"]'))]) };
  lines.find(n => words(n.querySelector('.vb-title')) === 'GENE5').querySelector('.vb-title').click(); await new Promise(r => setTimeout(r, 1000));
  out.cells = Array.from(document.querySelectorAll('.rt[data-table="variants_pass"] .vb-detail-cells dt')).map(n => { const beneath = n.nextElementSibling.nextElementSibling;
    return [n.getAttribute('title'), words(n.nextElementSibling), beneath && beneath.matches('dd.rt-remark') ? words(beneath) : '']; });
  return out; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def main():
    look = SEEN.replace("NAME", NAMED)
    held = {}

    def tasks(tmp, manifest, given, report):
        import test_report_sheet as sheet_test
        held["manifest"], held["findings"] = manifest, manifest["gene_findings"]["rows"]
        of = {t["id"]: t for t in manifest["tables"]}
        held["tiers"] = sheet_test.column_store.read_columns(report / "data", EVENTS, of[EVENTS]["files"], of[EVENTS]["rows"], list(TIERS))
        for t in (EVENTS, CHANGES):                                  # the rows with words, and one without
            every = sheet_test.entries(report, of[t], range(of[t]["rows"]))
            told = [e for e in every if PLACE in str(e) or INHERITED in str(e)]
            given["tables"][t] = told + [e for e in every if e not in told][:1]
            held[t] = len(told)
        file = str(tmp / "given.selection.json")
        out = []
        for tab in ("case", "genes", "rearrangements", "copy_number"):
            out += [["_", "ask", f"async () => {{ document.querySelector('a[data-tab=\"{tab}\"], button[data-tab=\"{tab}\"]').click(); await new Promise(r => setTimeout(r, 2500)); }}"], [tab, "ask", look]]
            if tab == "rearrangements":
                out += [["_", "ask", "async () => { Array.from(document.querySelectorAll('.ev-table tbody tr')).find(n => n.innerText.includes('" + NAMED + "')).querySelector('button, td').click(); await new Promise(r => setTimeout(r, 1500)); }"], ["opened", "ask", look]]
        out += [["variants", "ask", LINES]]
        return out + [["_", "load", file], ["final", "paper"], ["line", "command", file, str(tmp / "line.html")]]
    seen = final_driver.run(__file__, tasks, ROWS)
    check("the test environment is there (REPORT_TEST_ENV)", seen is not None)
    if seen is None or "failed" in seen:
        check("the browser went through the tasks", False, (seen or {}).get("failed"))
        print(f"{PASSES} passed, {len(FAILURES)} failed")
        return 1
    check("no error of the page", not seen["errors"], seen["errors"][:3])

    # ---- 1
    of = {t["id"]: t for t in held["manifest"]["tables"]}
    check("1 the rule is in the report", of[EVENTS]["form"]["remarks"] == {"event_name": ["known_place", "known_place_doubt", "partly_covered"]} and of[CHANGES]["form"]["remarks"] == {"change": ["reads_low", "known_place", "partly_covered"]}, of[EVENTS]["form"].get("remarks"))
    card = next(c["value"] for c in of[EVENTS]["form"]["cards"] if c["label"] == "Defining")
    names, tiers, own = (held["tiers"][c] for c in TIERS)
    at = names.index(NAMED)
    check("1 the card of the defining events names none at a place where there is no event", NAMED not in card and own[at] == "defining", (card, own[at]))
    check("1 the event says so in place of the tier, and the dictionary's tier stands in a column of its own", tiers[at] == "not an event"
          and [n for n, a, b in zip(names, tiers, own) if a != b] == [NAMED], [(n, a, b) for n, a, b in zip(names, tiers, own) if a != b])

    # ---- 2, 3 and 5
    def lines(at, text):
        return [row for said, row in seen[at]["remarks"] if text in said]
    check("2 the front page", any(NAMED in r for r in lines("case", PLACE)) and any("GENE13" in r for r in lines("case", INHERITED)), seen["case"])
    check("2 the tab Genes", any(NAMED in r and "not an event" in r for r in lines("genes", PLACE)) and len(lines("genes", INHERITED)) >= 2, seen["genes"])
    check("2 the row", any(NAMED in r and "not an event" in r and "defining" not in r for r in lines("rearrangements", PLACE)), seen["rearrangements"])
    check("2 the opened row", len(lines("opened", PLACE)) == len([r for r in lines("rearrangements", PLACE)]) + 1, seen["opened"]["remarks"])
    check("2 the changes of copy number", any("exons 15-28" in r for r in lines("copy_number", INHERITED)), seen["copy_number"]["remarks"])
    check("2 the lines of the genes that are highlighted", any("GENE13: " + INHERITED in r for r in lines("case", INHERITED)), lines("case", INHERITED))
    for at in ("case", "genes", "rearrangements", "opened"):
        bare = [r for r in seen[at]["defining"] if PLACE not in r]
        check(f"3 {at}: \"defining\" is not met without the words", not bare, bare)
    in_part = [x["words"] for x in held["manifest"]["partly_covered"]]         # tests/test_partly_covered.py
    others = [r for at in ("case", "genes", "rearrangements", "copy_number") for said, r in seen[at]["remarks"] if PLACE not in said and INHERITED not in said and said not in in_part and STRANDS not in said]
    check("5 nothing is drawn where nothing is known", not others, others)

    # ---- 6 and 7
    lines_seen, cells = seen["variants"]["lines"], {name: said for name, _cell, said in seen["variants"]["cells"]}
    check("6 one line names the transcript of its consequence, and no other does",
          [(gene, said) for gene, said, _p in lines_seen if said] == [(TWO, [f"({OWN})"])], lines_seen)
    check("6 the opened record names a transcript beside the consequence and beside each description",
          {name: said for name, said in cells.items() if said} ==
          {"Consequence": OWN, "VV_HGVSc": OTHER, "CAVA_HGVSc": OTHER, "CAVA_CSN": OTHER}, cells)
    told = [r for r in held["findings"] if r["table"] == VARIANTS and OWN in str(r)]
    check("6 the tab Genes names it", len(told) == 1 and "missense_variant" in str(told[0]), told)
    check("7 a frequency has its source, and the filter it does not pass",
          "Population 0.02% (VEP, gnomAD files, gnomAD filter not passed)" in [p for _g, _r, p in lines_seen] and
          "Population 0.40% (VEP, gnomAD files)" in [p for _g, _r, p in lines_seen] and
          sum("not passed" in p for _g, _r, p in lines_seen) == 1, lines_seen)

    # ---- 4
    check("4 two events and one change have words", (held[EVENTS], held[CHANGES]) == (2, 1), (held[EVENTS], held[CHANGES]))
    check("4 the command line writes the page", seen["line"][0] == 0, seen["line"])
    for name, page in (("the browser", seen["final"]), ("the command line", seen["files"].get("line.html", ""))):
        said = final_driver.words(page)
        check(f"4 {name}: the event has the words in its row and in the summary", said.count(PLACE) == 2, said.count(PLACE))
        check(f"4 {name}: and so has the loss, as an event and as a change", said.count(INHERITED) == 4, said.count(INHERITED))
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        sys.exit(final_driver.drive(*sys.argv[2:5]))
    sys.exit(main())
