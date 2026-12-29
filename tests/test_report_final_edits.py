#!/usr/bin/env python3
"""
test_report_final_edits.py

Every text of the final report can be written over where it stands: the reader signs. The
report is the constructed example (tests/constructed_case/constructed_case.zip).

  1. what can be edited     title, the fields of the head, the lines of the summary, headings, every
                            cell of every table, captions; not a failed check, not the last line of
                            the foot
  2. an edit                stands on the page at once, has a mark and its original on the screen;
                            the bar counts it; no table and no cell saved with the selection changes
  3. "Back to the original" one text; "Undo all edits" all of them, after a question
  4. pasted text            loses its marks and is text; bold and italic can be set and print
  5. saved and loaded       with the original beside the edit; the command line prints the page of
                            the browser
  6. the report built again an edit whose original is the same stays; where the original has changed
                            the page says so, prints the original of now, and the reader chooses
  7. what the reader types  the diagnosis, the interpretations: typed where they print, with bold and
                            italic; an empty one does not print
  8. on paper               no mark of an edit and no field
  9. files from outside     runs that are none are left out, words are escaped

Usage
-----
  python3 tests/test_report_final_edits.py
"""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
LOOK = r"""() => { const p = document.querySelector('article.fr'), S = window.REPORT_PAGE.selection(), out = {};
  const said = n => { const c = n.cloneNode(true); c.querySelectorAll('.fr-screen').forEach(x => x.remove()); return c.textContent; };
  p.querySelectorAll('[data-text]').forEach(n => { out[n.dataset.text] = [said(n), n.classList.contains('fr-edited'), n.getAttribute('contenteditable') === 'true', n.title, getComputedStyle(n).boxShadow]; });
  return { texts: out, edits: JSON.parse(JSON.stringify(S.edits)), bar: document.getElementById('final-edited').textContent, undo: document.getElementById('final-undo-edits').disabled,
    fixed: Array.from(p.querySelectorAll('[data-always="checks"] [contenteditable], .fr-foot > b[contenteditable], .fr-warning [contenteditable]')).length,
    waits: Array.from(p.querySelectorAll('[data-waits]')).map(n => [n.dataset.waits, n.textContent]), warnings: Array.from(p.querySelectorAll('.fr-warning li')).map(said),
    typed: Array.from(p.querySelectorAll('.fr-typed')).map(n => [n.dataset.writes || n.dataset.row, said(n), !!n.closest('.fr-screen')]), cells: JSON.stringify(S.toJSON({}).tables) }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def at(name):
    return f'[data-text="{name}"]'


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    held = {}

    def tasks(tmp, manifest, given, report):
        given["drawings"] = [{"id": "circle"}]
        # as after another build of the report, in which one figure of the head differs
        again, later = tmp / "again" / "report", json.loads(json.dumps(manifest))
        shutil.copytree(report, again)
        later["build"] = "0" * 12
        next(q for q in later["final"]["quality"] if q["id"] == "n50")["text"] = "9.9 kb"
        held.update(n50=next(q["text"] for q in manifest["final"]["quality"] if q["id"] == "n50"))
        text = (report / "data" / "manifest.js").read_text()
        start = text.index("{")
        (again / "data" / "manifest.js").write_text(text[:start] + json.dumps(later) + ");\n")
        rebuilt = str(tmp / "rebuilt.selection.json")
        rows = {t: [e["key"] for e in entries] for t, entries in given["tables"].items()}
        cell, gene = f"cell:variants_pass|{rows['variants_pass'][0]}:Share", f"cell:variants_pass|{rows['variants_pass'][1]}:Change"
        drug = f"cell:pgx_entries|{rows['pgx_entries'][0]}:Result"
        held.update(cell=cell, gene=gene, drug=drug, rows=rows)
        note = f'[data-interpretation-of="variants_pass"][data-row="{rows["variants_pass"][0]}"]'
        saved, changed = str(tmp / "saved.selection.json"), str(tmp / "changed.selection.json")
        select = "() => { const n = document.activeElement, r = document.createRange(); r.selectNodeContents(n); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }"
        return [
            ["", "load", str(tmp / "given.selection.json")], ["start", "ask", LOOK],
            ["", "type", at("title"), "A made-up title"], ["", "type", at("field:received"), "a made-up day"], ["", "type", at(cell), "41.5%"], ["", "type", at(drug), "a genotype the reader corrects"],
            ["", "type", at("line:summary_variants"), "one line\nand another"], ["", "type", at("drawing:circle"), "a caption of the reader"], ["", "type", at("block:variants:title"), "Variants"],
            ["", "paste", at(gene), "<b onclick='x()'>bold</b> <script>x</script>", "plain <b>words</b>"],
            ["", "ask", f"() => document.querySelector('{at(gene)}').focus()"], ["", "ask", select], ["", "click", '#final-write [data-act="italic"]'], ["", "ask", "() => document.activeElement.blur()"],
            ["", "type", '[data-writes="diagnosis"]', "A made-up diagnosis"], ["", "ask", "() => document.querySelector('[data-writes=\"diagnosis\"]').focus()"], ["", "ask", select],
            ["", "click", '#final-write [data-act="bold"]'], ["", "ask", "() => document.activeElement.blur()"],
            ["", "type", note, "words of the reader"], ["edited", "ask", LOOK], ["", "save", saved], ["paper", "paper"],
            ["", "ask", f"() => document.querySelector('{at(cell)}').focus()"], ["", "click", '#final-write [data-act="back"]'], ["back", "ask", LOOK],
            ["", "load", saved], ["loaded", "ask", LOOK],
            ["", "answer", "no"], ["", "click", "#final-undo-edits"], ["kept", "ask", LOOK], ["", "answer", "yes"], ["", "click", "#final-undo-edits"], ["undone", "ask", LOOK],
            # the original of two edits has changed: as after another build, by the selection that holds the original of then
            ["", "ask", f"""() => {{ const d = {json.dumps(json.dumps([cell, drug]))}; window.CHANGE = JSON.parse(d); }}"""],
            ["", "load", saved], ["", "ask", """() => { const S = window.REPORT_PAGE.selection(); window.CHANGE.forEach(n => { S.edits[n].was = [['what it was', '']]; }); }"""],
            ["", "save", changed], ["", "load", changed], ["waiting", "ask", LOOK], ["waiting paper", "paper"],
            ["", "click", f'[data-waits="{cell}"] [data-act="keep-edit"]'], ["", "click", f'[data-waits="{drug}"] [data-act="take-original"]'], ["chosen", "ask", LOOK],
            ["command", "command", saved, str(tmp / "final.html")], ["command waiting", "command", changed, str(tmp / "waiting.html")],
            ["", "type", at("quality:n50"), "a length of the reader"], ["", "save", rebuilt],
            ["", "show", str(again / "index.html")], ["", "load", rebuilt], ["rebuilt", "ask", LOOK],
            ["", "show", str(tmp / "final.html")], ["command page", "paper"], ["", "show", str(tmp / "waiting.html")], ["command waiting page", "paper"]]
    seen = final_driver.run(__file__, tasks)
    check("the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
    if not seen or "failed" in seen:
        return finish()
    import final_sheet
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    start, edited, cell, gene, drug = seen["start"], seen["edited"], held["cell"], held["gene"], held["drug"]

    # ---- 1
    names = set(start["texts"])
    wanted = ["brand", "title", "field:case", "field:sex", "field:sample_type", "field:received", "quality:depth", "line:summary_variants", "block:drugs:title", "caption:circle", "drawing:circle",
              "copies:changes", "copies:iscn", "head:variants:Gene", cell, drug]
    check("1 every text has a name and is a field", not [w for w in wanted if w not in names] and all(t[2] for t in start["texts"].values()), [w for w in wanted if w not in names])
    check("1 the failed check, the last line of the foot and what no longer matches are none", start["fixed"] == 0 and "always:checks" not in names)
    check("1 nothing is edited at first", start["edits"] == {} and start["bar"].startswith("0 ") and start["undo"] and not any(t[1] for t in start["texts"].values()))

    # ---- 2
    now = {"title": "A made-up title", "field:received": "a made-up day", cell: "41.5%", drug: "a genotype the reader corrects", "drawing:circle": "a caption of the reader", "block:variants:title": "Variants"}
    check("2 the edits stand on the page", all(edited["texts"][n][0] == t for n, t in now.items()), {n: edited["texts"][n][0] for n in now})
    check("2 each has a mark and says its original", all(edited["texts"][n][1] and start["texts"][n][0].strip()[:8] in edited["texts"][n][3] and "224, 165, 38" in edited["texts"][n][4] for n in now if start["texts"][n][0]),
          [edited["texts"][n][3:] for n in now])
    check("2 the others are as they were", all(t[0] == start["texts"][n][0] for n, t in edited["texts"].items() if n not in edited["edits"]))
    check("2 the bar counts them", edited["bar"].startswith(f"{len(edited['edits'])} ") and len(edited["edits"]) == 8 and not edited["undo"], edited["bar"])
    check("2 no row and no cell of the selection changes", edited["cells"] == start["cells"])

    # ---- 4
    check("4 pasted text is words, without marks", edited["texts"][gene][0] == "plain <b>words</b>", edited["texts"][gene])
    check("4 italic is kept", edited["edits"][gene]["is"] == [["plain <b>words</b>", "i"]] and "<i>plain &lt;b&gt;words&lt;/b&gt;</i>" in seen["paper"], edited["edits"][gene])
    check("4 a line of its own stays one", "".join(t for t, _l in edited["edits"]["line:summary_variants"]["is"]) == "one line\nand another", edited["edits"]["line:summary_variants"]["is"])

    # ---- 3
    back = seen["back"]
    check("3 one text goes back to its original", back["texts"][cell][:2] == [start["texts"][cell][0], False] and cell not in back["edits"] and len(back["edits"]) == 7, back["texts"][cell])
    check("3 all go back after one question", seen["kept"]["edits"] == edited["edits"] and seen["undone"]["edits"] == {} and len(seen["questions"]) == 2
          and all(t[:2] == start["texts"][n][:2] for n, t in seen["undone"]["texts"].items()), seen["questions"])
    check("3 what the reader typed stays", ["diagnosis", "A made-up diagnosis", False] in seen["undone"]["typed"], seen["undone"]["typed"][:2])

    # ---- 5
    saved = json.loads(seen["files"]["saved.selection.json"])
    check("5 the original is saved beside the edit", saved["edits"] == edited["edits"] and saved["edits"][cell]["was"][0][0] == start["texts"][cell][0], saved["edits"].get(cell))
    check("5 and loaded with it", {n: t[:2] for n, t in seen["loaded"]["texts"].items()} == {n: t[:2] for n, t in edited["texts"].items()} and seen["loaded"]["edits"] == edited["edits"])
    check("5 the command line prints the page of the browser", seen["command"][0] == 0 and final_driver.words(seen["command page"]) == final_driver.words(seen["paper"]), seen["command"][1])

    # ---- 6
    waiting, chosen = seen["waiting"], seen["chosen"]
    check("6 an edit whose original has changed is not applied", waiting["texts"][cell][:2] == [start["texts"][cell][0], False] and waiting["texts"][drug][0] == start["texts"][drug][0], waiting["texts"][cell])
    check("6 the others stay", waiting["texts"]["title"][0] == "A made-up title" and len(waiting["edits"]) == 8)
    check("6 the screen shows the original of then, that of now and the edit",
          {w[0] for w in waiting["waits"]} == {cell, drug} and all("what it was" in w[1] and edited["texts"][w[0]][0] in w[1] and "2 to be decided" in waiting["bar"] for w in waiting["waits"]), waiting["waits"])
    check("6 the paper says nothing of an edit that waits", waiting["warnings"] == [] and "is not applied" not in seen["waiting paper"] and "what it was" not in seen["waiting paper"])
    check("6 the reader takes the one and leaves the other", chosen["texts"][cell][:2] == ["41.5%", True] and chosen["edits"][cell]["was"] == edited["edits"][cell]["was"] and drug not in chosen["edits"] and not chosen["waits"]
          and not [w for w in chosen["warnings"] if "is not applied" in w], chosen["texts"][cell])
    check("6 the command line does the same and says so", seen["command waiting"][0] == 0 and seen["command waiting"][1].count("has changed: the edit is not applied") == 2
          and final_driver.words(seen["command waiting page"]) == final_driver.words(seen["waiting paper"]), seen["command waiting"][1])

    rebuilt = seen["rebuilt"]
    check("6 after a rebuild the edits stay whose original is the same", rebuilt["texts"]["title"][:2] == ["A made-up title", True] and rebuilt["texts"][gene][:2] == ["plain <b>words</b>", True]
          and rebuilt["edits"] == dict(chosen["edits"], **{"quality:n50": rebuilt["edits"]["quality:n50"]}), rebuilt["texts"]["title"])
    check("6 after a rebuild the one whose original is another waits", held["n50"] != "9.9 kb" and rebuilt["texts"]["quality:n50"][:2] == [start["texts"]["quality:n50"][0].replace(held["n50"], "9.9 kb"), False]
          and "quality:n50" in {w[0] for w in rebuilt["waits"]}, [rebuilt["texts"]["quality:n50"], rebuilt["waits"]])

    # ---- 7, 8
    check("7 the diagnosis is typed where it prints; the button takes its bold away, for the place is bold", '<span class="fr-regular">A made-up diagnosis</span>' in seen["paper"]
          and saved["signed"]["diagnosis"] == "A made-up diagnosis" and saved["looks"] == {"diagnosis": [["A made-up diagnosis", "r"]]}, saved.get("looks"))
    empty = [t for t in edited["typed"] if t[0] not in ("diagnosis", "reviewer", "date", "case-interpretation")]
    check("7 an interpretation prints where it is written, an empty one does not", sum(not t[2] for t in empty) == 1 and [t[1] for t in empty if not t[2]] == ["words of the reader"] and final_driver.words(seen["paper"]).count("Interpretation of this finding") == 1
          and "None written" not in seen["paper"], final_driver.words(seen["paper"]).count("Interpretation of this finding"))
    check("8 nothing of the screen is on the page of the command line", "contenteditable" not in seen["command page"] and "fr-waits" not in seen["command waiting page"])

    # ---- 9
    bad = {"edits": {"a": {"was": [["x", ""]], "is": [["<i>y", "bxq"]]}, "b": {"was": "x", "is": []}, "c": 3, "d": {"was": [["x"]], "is": []}}, "looks": {"e": [["z", "z"]], "f": 1}}
    check("9 only runs are taken, with the looks there are", final_sheet.edits_of(bad) == {"a": {"was": [["x", ""]], "is": [["<i>y", "b"]]}} and final_sheet.looks_of(bad) == {"e": [["z", ""]]}, final_sheet.edits_of(bad))
    check("9 words are escaped", final_sheet.markup(["p", {}, final_sheet.run_nodes([["<i>y", "b"]])]) == "<p><b>&lt;i&gt;y</b></p>")
    tree = [["b", {}, ["a"]], ["span", {"class": "fr-small"}, [" b"]], ["div", {"class": "fr-small"}, ["c"]], "d"]
    runs = final_sheet.runs_of(tree)
    check("9 runs keep the looks and the lines, and read back", runs == [["a", "b"], [" b\nc", "s"], ["\nd", ""]] and final_sheet.runs_of(final_sheet.run_nodes(runs)) == runs, runs)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
