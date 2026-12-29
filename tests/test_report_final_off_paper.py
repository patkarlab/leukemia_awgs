#!/usr/bin/env python3
"""
test_report_final_off_paper.py

What the final report says on the screen and not on paper, and what stays on paper and cannot be
taken away by itself. The report is the constructed example, in a browser without a screen and through
the command line (bin/render_final_report.py), whose page is that of the browser and whose log
says what left it.

  1. an edit that waits    its original has changed: a line above the page names the part it stands in, and
                           its button goes to it; it prints nowhere
  2. a rerun               how a rerun follows another chosen hypothesis: on the screen only
  3. the chosen one        "chosen in this report; the pipeline selected ..." prints
  4. columns of another    where a table prints copy numbers of another hypothesis than the chosen one, one
                           sentence names both; it can be neither written over nor left out, and it does not
                           stand at a table that prints none of these columns. Under the summary, which holds
                           the chosen hypothesis as well, it names the table
  5. what is not there     the drawing of the genome and the karyotype: one line on the screen says which of
                           the two is missing, also where the reader took it out; nothing of it prints
  6. drug response         a line without a finding
  7. the hypotheses        only the chosen one prints; another that is ticked keeps its tick and is named on
                           the screen
  8. the signatures        beside a word that is read from the place among the reference cases stands what it
                           is, on the tab and on paper
  9. a slow computer       all of it once more with the browser held to one processor

Usage
-----
  python3 tests/test_report_final_off_paper.py [--shots FOLDER]
"""

import copy
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tests"), str(REPO / "bin" / "report_builder"), str(REPO / "bin")]
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
MINE = "words of the reader"
THEN = "what stood here before"
ROWS = {"cn_hypotheses": 6, "cn_segments": 2, "gene_regions": 3, "rearrangement_events": 2, "variants_pass": 3, "germline_candidates": 2, "pgx_entries": 200, "pharmacogenomics": 40}
LOOK = r"""() => { const b = document.getElementById('final-body'), p = b.querySelector('article.fr'), c = p.cloneNode(true), T = n => n.textContent.replace(/\s+/g, ' ').trim(); c.querySelectorAll('.fr-screen').forEach(n => n.remove());
  const S = window.REPORT_PAGE.selection(), a = document.activeElement, at = a && a.closest('.fr-waits'), box = at && at.getBoundingClientRect(), k = c.querySelector('[data-part="karyotype"]');
  return { notices: Array.from(b.querySelectorAll('.fr-notice')).map(n => [n.dataset.notice, T(n), n.classList.contains('fr-screen') && !p.contains(n)]), waits: Array.from(b.querySelectorAll('[data-waits-for]')).map(n => [n.dataset.waitsFor, T(n.querySelector('strong'))]),
    others: Array.from(b.querySelectorAll('.fr-others')).map(n => [T(n.querySelector('strong')), Array.from(n.querySelectorAll('li')).map(T)]), at: at ? at.dataset.waits : null, seen: box ? box.top >= 0 && box.bottom <= window.innerHeight : null,
    words: T(c), under: k ? T(k.querySelector('.fr-under')) : null, karyotype: k ? T(k) : null, caption: c.querySelectorAll('.fr-caption').length, strips: c.querySelectorAll('[data-drawing-of="genome"]').length,
    follows: Array.from(p.querySelectorAll('[data-follows]')).map(n => [n.dataset.follows, T(n), n.isContentEditable || !!n.closest('[data-text]'), n.querySelectorAll('button').length, n.previousElementSibling ? n.previousElementSibling.tagName : '']),
    drugs: T(c.querySelector('[data-part="summary_drugs"] td')), rows: Array.from(new Set(Array.from(c.querySelectorAll('[data-table][data-key]')).map(n => n.dataset.table + '|' + n.dataset.key))), parts: Array.from(c.querySelectorAll('section[data-part]')).map(n => n.dataset.part),
    left: Array.from(document.querySelectorAll('#final-removed [data-removed]')).map(n => n.dataset.removed), header: T(document.getElementById('final-open')),
    of_word: Array.from(c.querySelectorAll('.fr-signatures tbody tr:not(.fr-below)')).map(r => [r.dataset.key, T(r.children[1]), T(r)]), ticks: S.keys('cn_hypotheses') }; }"""
TAB = r"""() => { const p = document.querySelector('.cr-tool[data-picture="signatures"]'), T = n => n.textContent.replace(/\s+/g, ' ').trim();
  return { rows: Object.fromEntries(Array.from(p.querySelectorAll('.cr-sig-table tbody tr')).map(r => [r.dataset.sigRow, T(r.children[2])])), card: T(p.querySelector('.cr-sig-card .cr-sig-head')) }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {str(detail)[-900:]}")


def once(one, shots):
    """One run of the browser: what it saw, and what the test gave it."""
    import signature_rows
    import test_report_builder as base
    import test_report_sheet as sheet_test
    held = {}

    def tasks(tmp, manifest, given, report):
        specs = {t["id"]: t for t in manifest["tables"]}
        choice = next(t for t in manifest["tables"] if t.get("choice"))
        start, entries = choice["choice"]["start"], {e["key"]: e for e in sheet_test.entries(report, choice, range(choice["rows"]))}
        other, apart = [k for k in entries if k != start][:2]
        signs = manifest["tool_pictures"]["signatures"]
        place = [r for r in signs["rows"] if r["state"] == "place"][:2]
        # the report holds no columns of `apart`: those of the pipeline's hypothesis stand
        base.change_manifest(report, lambda m: [t["following"]["files"].pop(apart) for t in m["tables"] if t.get("following")])

        def write(name, key, ticked, **more):
            data = copy.deepcopy(given)
            data["tables"][choice["id"]] = [entries[k] for k in ticked]
            data["tables"][signature_rows.TABLE] = [{"key": r["key"], "cells": dict(r["results"])} for r in place]
            data["choices"] = {"chosen": {choice["id"]: {"key": key, "start": start, "lines": {}}}}
            data.update(more)
            (tmp / f"{name}.selection.json").write_text(json.dumps(data))
            return str(tmp / f"{name}.selection.json")
        # the entries alone, so that no included row is left to the part "Other included rows"
        given["tables"]["pharmacogenomics"] = [e for e in given["tables"]["pharmacogenomics"] if "|entry|" in e["key"]]
        variant = given["tables"]["variants_pass"][0]["key"]
        cell = f"cell:variants_pass|{variant}:Gene"
        edits = {n: {"was": [[THEN, ""]], "is": [[MINE, ""]]} for n in ("title", "copies:iscn", cell)}
        no_finding = [e for e in given["tables"]["pgx_entries"] if e["cells"]["state"] != "finding"]
        plain = write("plain", start, [start])
        changed = write("changed", other, [start, other], edits=edits)
        far = write("far", apart, [apart], removed={f"follows:{t}": "part" for t in specs}, edits={f"follows:{t}": {"was": [[THEN, ""]], "is": []} for t in specs})
        drugs = write("drugs", start, [start], tables={"pgx_entries": no_finding[:3]})
        nothing = write("nothing", start, [start], tables={})
        held.update(labels=manifest["labels"], specs=specs, choice=choice, start=start, other=other, apart=apart, place=place, cell=cell, variant=variant, words=signs["words"], own=choice["form"]["labels"],
                    sections={s["id"]: s for s in manifest["final"]["sections"]}, cells=manifest["final"]["cells"], tables=given["tables"])

        def look(name):
            return [["", "look", f"{shots}/{name}"]] if shots else []
        karyotype, strip = '[data-part="karyotype"] .fr-tools input:not(#final-strip)', "#final-strip"
        both = str(tmp / "both.selection.json")
        neither = str(tmp / "neither.selection.json")
        return [
            ["", "load", plain], ["no strip", "ask", LOOK], ["paper no strip", "paper"],
            ["", "click", strip], ["both", "ask", LOOK], ["paper both", "paper"], ["", "save", both], *look("both"),
            ["", "click", '[data-leaves="block:drawing:genome"]'], ["strip out", "ask", LOOK], ["", "click", "#final-removed > summary"], ["", "click", '[data-removed="block:drawing:genome"] button'],
            ["", "click", karyotype], ["no karyotype", "ask", LOOK], ["paper no karyotype", "paper"],
            ["", "click", strip], ["neither", "ask", LOOK], ["paper neither", "paper"], ["", "save", neither], *look("neither"),
            ["", "load", changed], ["changed", "ask", LOOK], ["paper changed", "paper"], *look("changed"),
            ["", "click", f'[data-waits-for="{cell}"] [data-act="go-to"]'], ["went", "ask", LOOK],
            ["", "click", f'[data-waits="{cell}"] [data-act="keep-edit"]'], ["kept", "ask", LOOK],
            ["", "click", '.fr-others summary'], ["", "click", '.fr-others [data-act="others-out"]'], ["taken out", "ask", LOOK],
            ["", "load", far], ["far", "ask", LOOK], ["paper far", "paper"], *look("far"),
            ["", "load", drugs], ["drugs", "ask", LOOK], ["", "load", nothing], ["nothing", "ask", LOOK],
            ["", "ask", "() => { document.getElementById('final-close').click(); window.REPORT_PAGE.showTab('methylation', 'pictures'); }"],
            ["", "click", f'.cr-tool[data-picture="signatures"] .cr-sig-name[data-key="{place[0]["key"]}"]'], ["tab", "ask", TAB],
            *[[f"command {n}", "command", f, str(tmp / f"{n}.html")] for n, f in (("both", both), ("neither", neither), ("changed", changed), ("far", far))],
            *[t for n in ("both", "neither", "changed", "far") for t in (["", "show", str(tmp / f"{n}.html")], [f"page {n}", "paper"])]]
    return final_driver.run(__file__, tasks, rows=ROWS, one=one), held


def judge(label, seen, held):
    labels, own, start, other, apart = (held[k] for k in ("labels", "own", "start", "other", "apart"))
    from final_sheet import filled
    say = final_driver.words

    def notice(name, kind):
        return [t for k, t, _s in seen[name]["notices"] if k == kind]
    check(f"{label}no error of the page", not seen["errors"], seen["errors"][:3])
    check(f"{label}what the screen says stands outside the page", all(s for name in ("neither", "changed", "far") for _k, _t, s in seen[name]["notices"]))
    for name in ("both", "neither", "changed", "far"):
        check(f"{label}the command line prints the page of the browser: {name}", seen[f"command {name}"][0] == 0 and say(seen[f"page {name}"]) == say(seen[f"paper {name}"]), seen[f"command {name}"][1])
        log = seen[f"command {name}"][1]
        check(f"{label}its log says what the screen says: {name}", all(f"render_final_report: {t}\n" in log for k in ("lacking", "rerun") for t in notice(name, k))
              and all(kind in {k for k, _t, _s in seen[name]["notices"]} or text not in log for kind, text in (("waits", "the edit is not applied"), ("lacking", "included."), ("rerun", own["rerun"].split("{")[0]))), log)

    # ---- 1
    changed, went, kept = seen["changed"], seen["went"], seen["kept"]
    parts = dict(changed["waits"])
    check(f"{label}1 each edit that waits has a line of its own", set(parts) == {"title", "copies:iscn", held["cell"]} and notice("changed", "waits")[0].count(labels["final_edit_waits_here"]) == 3, changed["waits"])
    check(f"{label}1 with the part it stands in", parts["title"] == labels["final_page_head"] + ":" and parts["copies:iscn"].startswith(labels["final_copies"] + ": ") and parts[held["cell"]].startswith(held["sections"]["variants"]["title"] + ": ")
          and all(len(p) < 160 for p in parts.values()), parts)
    check(f"{label}1 the button goes to it", went["at"] == held["cell"] and went["seen"] is True, (went["at"], went["seen"]))
    check(f"{label}1 the choice made there takes the line away and leaves the others", {n for n, _p in kept["waits"]} == {"title", "copies:iscn"} and MINE in kept["words"], kept["waits"])
    check(f"{label}1 nothing of it is on paper", not any(t in say(seen["paper changed"]) for t in (THEN, MINE, "not applied", labels["final_edit_waits_here"])) and "fr-warning" not in seen["page changed"])
    check(f"{label}1 the log names each, the part it stands in, and the three texts", seen["command changed"][1].count("has changed: the edit is not applied") == 3 and seen["command changed"][1].count(f"the edit reads “{MINE}”") == 3
          and f"render_final_report: {parts[held['cell']]} {labels['final_edit_waits'][:20]}" in seen["command changed"][1], seen["command changed"][1])

    # ---- 2, 3
    rerun = own["rerun"].split("{")[0]
    check(f"{label}2 how a rerun follows the choice is on the screen", notice("changed", "rerun") == [filled(own["rerun"], key=other)] and not notice("both", "rerun"), changed["notices"])
    check(f"{label}2 and not on paper", all(rerun not in say(seen[f"paper {n}"]) for n in ("changed", "far", "both")))
    check(f"{label}3 who chose the hypothesis stays on paper", changed["under"] == f"{own['chosen']}: {other} ({filled(own['chosen_other'], start=start)})" and changed["under"] in say(seen["paper changed"]) and changed["under"] in say(seen["page changed"]), changed["under"])

    # ---- 4
    far = seen["far"]
    sentence = filled(own["follows_printed"], key=start, chosen=apart)
    check(f"{label}4 the sentence names both hypotheses", sentence == f"The copy numbers in this table are those of hypothesis {start}, not of the chosen hypothesis {apart}.", sentence)

    def prints(table, *parts_):
        return any("{" + c in p["text"] or "/" + c in p["text"] for part in parts_ for c_ in held["cells"].get(table, {}).get(part, []) for p in c_["pieces"] for c in held["specs"][table]["following"]["columns"])
    following = [t for t, s in held["specs"].items() if s.get("following") and held["tables"].get(t)]
    wanted = [t for t in following if prints(t, "row", "under")]
    check(f"{label}4 (tables of both kinds are included: some print such a column, some none)", wanted and set(following) - set(wanted) - {"cn_changes"}, (following, wanted))
    # first under the summary, whose lines print them too, then one under each table
    got, named = far["follows"], [t for t in following if prints(t, "summary")]
    check(f"{label}4 it stands under each table that prints such columns, and under no other", [f[:2] for f in got[len(named):]] == [[t, sentence] for t in wanted], got)
    check(f"{label}4 under the summary it names the table", named and sorted(f[:2] for f in got[:len(named)]) == sorted([t, filled(own["follows_in_summary"], key=start, chosen=apart, title=held["specs"][t]["title"])] for t in named), got)
    check(f"{label}4 it is no text to write over, has no button, and neither an edit nor a part left out takes it away", all(not f[2] and f[3] == 0 for f in got) and all(say(seen[n]).count(f"not of the chosen hypothesis {apart}.") == len(got) for n in ("paper far", "page far")), got)
    check(f"{label}4 it is not there where the columns are those of the chosen one", not seen["changed"]["follows"] and not seen["both"]["follows"])

    # ---- 5
    gone = {"no strip": labels["final_no_strip"], "strip out": labels["final_no_strip"], "no karyotype": labels["final_no_karyotype"], "neither": labels["final_no_strip_karyotype"]}
    for name, text in gone.items():
        check(f"{label}5 {name}: one line on the screen says which is missing", notice(name, "lacking") == [text], seen[name]["notices"])
        check(f"{label}5 {name}: the page does not", "not included" not in seen[name]["words"] and seen[name]["strips"] == int(name == "no karyotype") and seen[name]["caption"] == int(name in ("no strip", "strip out")), (seen[name]["strips"], seen[name]["caption"]))
    check(f"{label}5 with both there is no line", not notice("both", "lacking") and seen["both"]["strips"] == 1)
    check(f"{label}5 the paper says nothing of it either", all("not included" not in say(seen[f"paper {n}"]) for n in ("no strip", "no karyotype", "neither")))
    check(f"{label}5 without both the part holds its heading and the chosen hypothesis, and no empty box", seen["neither"]["karyotype"] == f"{labels['final_copies']}{seen['neither']['under']}" and "fr-karyotype" not in seen["paper neither"], seen["neither"]["karyotype"])

    # ---- 6
    check(f"{label}6 entries without a finding: one sentence", seen["drugs"]["drugs"] == "No finding among the included entries.", seen["drugs"]["drugs"])
    check(f"{label}6 no entry at all: as every line", seen["nothing"]["drugs"] == labels["final_none"], seen["nothing"]["drugs"])

    # ---- 7
    table = held["choice"]["id"]
    check(f"{label}7 another hypothesis that is ticked is not on the page", not [r for r in changed["rows"] if r.startswith(table + "|")] and "other" not in changed["parts"], (changed["rows"], changed["parts"]))
    said = filled(labels["final_others_one"], choice=own["choice_word"])
    check(f"{label}7 it is named on the screen", len(changed["others"]) == 1 and [x for x in changed["others"][0][1] if x.endswith(filled(labels["final_others_row"], name="", choice=own["choice_word"], belongs=start, title=held["choice"]["title"]))]
          and changed["others"][0][0] in (said, filled(labels["final_others_many"], n=len(changed["others"][0][1]), choice=own["choice_word"])), changed["others"])
    check(f"{label}7 and in the log, line for line", all(f"render_final_report: {t}\n" in seen["command changed"][1] for t in changed["others"][0][1] + [changed["others"][0][0]]), seen["command changed"][1])
    check(f"{label}7 its tick is kept, until the reader takes it out", sorted(changed["ticks"]) == sorted([start, other]) and seen["taken out"]["ticks"] == [other] and not seen["taken out"]["others"], (changed["ticks"], seen["taken out"]["ticks"]))

    # ---- 8
    note, looks = held["words"]["sig_place_only"], ("High", "Average", "Low")
    lines = {key: (cell, whole) for key, cell, whole in seen["both"]["of_word"]}
    check(f"{label}8 on paper the word and what it is stand in one cell", held["place"] and all(lines[r["key"]][0] == r["readings"][0]["word"] + note and r["readings"][0]["word"] in looks and lines[r["key"]][1].count(note) == 1 for r in held["place"]), lines)
    check(f"{label}8 on the tab too, in the table and on the card", all(seen["tab"]["rows"][r["key"]] == r["readings"][0]["word"] + note for r in held["place"]) and note in seen["tab"]["card"], seen["tab"])
    check(f"{label}8 no other signature has it", sum(note in t for t in seen["tab"]["rows"].values()) == len([k for k, t in seen["tab"]["rows"].items() if any(t == w + note for w in looks)]), seen["tab"]["rows"])


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    shots = sys.argv[2] if sys.argv[1:2] == ["--shots"] else ""
    for one in (False, True):
        label = "9 on one processor: " if one else ""
        seen, held = once(one, "" if one else shots)
        check(f"{label}the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
        if seen and "failed" not in seen:
            judge(label, seen, held)
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
