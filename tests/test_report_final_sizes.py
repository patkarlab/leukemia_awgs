#!/usr/bin/env python3
"""
test_report_final_sizes.py

The size of the drawings of the final report. The report is the constructed example
(tests/constructed_case/constructed_case.zip) with a drawing of every kind.

  1. the start              every drawing at the full width, the large circle at the size of the
                            asset table (assets/report_drawing_rules.tsv, final_size.NAME)
  2. the reader's size      the buttons, the arrow keys on the handle, the handle dragged; none
                            smaller than the least size of the asset table, none over the page
  3. the words              at every size none smaller than the asset table says (final_words, in
                            points on paper), none over an edge, no two over each other
  4. side by side           two drawings of half the width stand in one row, on the screen and on
                            paper
  5. saved and loaded       the command line prints the same page; a selection saved earlier loads,
                            and its drawings have the size they start with

Usage
-----
  python3 tests/test_report_final_sizes.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
PLACE = r"""() => { const p = document.querySelector('article.fr'), s = getComputedStyle(p), inner = p.getBoundingClientRect().width - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) - parseFloat(s.borderLeftWidth) - parseFloat(s.borderRightWidth);
  return Object.fromEntries(Array.from(p.querySelectorAll('[data-drawing-of]')).map(f => { const h = f.closest('[data-size]'), b = h.getBoundingClientRect(), g = f.querySelector('.fr-grip');
    return [f.dataset.drawingOf, { size: Number(h.dataset.size), share: Math.round(b.width / inner * 1000) / 10, left: Math.round(b.left), top: Math.round(b.top), high: Math.round(b.height),
      says: g ? [Number(g.getAttribute('aria-valuenow')), g.getAttribute('aria-valuemin'), g.getAttribute('aria-valuemax')] : null, pressed: Array.from(f.querySelectorAll('[data-size-to][aria-pressed=true]')).map(n => Number(n.dataset.sizeTo)),
      focus: g && document.activeElement === g }]; })); }"""
WORDS = r"""() => Array.from(document.querySelectorAll('article.fr [data-drawing-of] svg')).map(v => { const of = v.closest('[data-drawing-of]').dataset.drawingOf, box = v.getBoundingClientRect(), out = { of: of, least: 99, cut: [], met: [], n: 0 }, kept = [];
  v.querySelectorAll('text').forEach(t => { const m = t.getScreenCTM(), b = t.getBoundingClientRect(), size = Math.hypot(m.b, m.d) * parseFloat(getComputedStyle(t).fontSize) * 0.75, slack = b.height * 0.2;
    if (!t.textContent.trim() || !b.width) { return; }
    out.n++; if (size < out.least) { out.least = size; }
    if (b.left < box.left - 1.5 || b.right > box.right + 1.5 || b.bottom > box.bottom + 2) { out.cut.push(t.textContent); }
    const q = [b.left, b.right, b.top + slack, b.bottom - slack]; kept.forEach(k => { if (q[0] < k[1] - 1 && k[0] < q[1] - 1 && q[2] < k[3] - 1 && k[2] < q[3] - 1) { out.met.push([k[4], t.textContent]); } }); kept.push(q.concat(t.textContent)); });
  return out; })"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {detail}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return final_driver.drive(argv[1], argv[2], argv[3])
    held = {}

    def tasks(tmp, manifest, given, report):
        import test_report_sheet as sheet_test
        built = {t["id"]: t for t in manifest["tables"]}
        sizes, files = manifest["final"]["sizes"], manifest["drawings"]["files"]
        regions = list(dict.fromkeys(e["key"].split("|")[0] for e in sheet_test.entries(report, built["gene_segments"], range(12))))[::3]
        events = [e["key"] for e in sheet_test.entries(report, built["rearrangement_events"], range(12))]
        tools = [f"tool:{p['id']}" + (f"|{p.get('start') or p['parts'][0][0]}" if p.get("parts") else "") for p in (manifest.get("tool_pictures") or {}).get("pictures") or [] if not p.get("why")]
        ids = (["genome", "circle"] + [f"chromosome:{c}" for c in list(files["chrom"])[:2]] + [f"gene:{r}|{r}" for r in regions] + [f"event:rearrangement_events|{k}" for k in events] + tools
               + ["chart:" + c["id"] for c in manifest["charts"] if c["status"] == "built"])
        given.update(drawings=[{"id": d, "caption": ""} for d in ids], big_circle=True)
        held.update(sizes=sizes, ids=ids, two=[i for i in ids if i.startswith("chromosome:")])
        every = {}
        for n in sizes["choices"]:
            every[n] = str(tmp / f"all{n}.selection.json")
            Path(every[n]).write_text(json.dumps(dict(given, drawing_sizes={d: n for d in ids})))
        one, two = held["two"]
        at = 'figure[data-drawing-of="%s"] '
        out = [["", "load", str(tmp / "given.selection.json")], ["start", "ask", PLACE],
               ["", "click", at % one + f'[data-size-to="{sizes["choices"][1]}"]'], ["button", "ask", PLACE], ["", "click", at % two + f'[data-size-to="{sizes["choices"][1]}"]'], ["row", "ask", PLACE],
               ["", "press", at % one + ".fr-grip", "ArrowRight"], ["key", "ask", PLACE], ["", "press", at % one + ".fr-grip", "ArrowLeft"], ["back", "ask", PLACE],
               ["", "drag", at % "genome" + ".fr-grip", -240], ["drag", "ask", PLACE], ["", "drag", at % "genome" + ".fr-grip", -2000], ["least", "ask", PLACE], ["", "drag", at % "genome" + ".fr-grip", 2000], ["most", "ask", PLACE],
               ["", "save", str(tmp / "sized.selection.json")], ["paper", "paper"], ["", "load", str(tmp / "sized.selection.json")], ["loaded", "ask", PLACE],
               ["command", "command", str(tmp / "sized.selection.json"), str(tmp / "sized.html")]]
        for n in sizes["choices"]:
            out += [["", "load", every[n]], [f"words {n}", "ask", WORDS], ["", "save", str(tmp / f"made{n}.selection.json")], [f"command {n}", "command", str(tmp / f"made{n}.selection.json"), str(tmp / f"made{n}.html")]]
        return out + [["", "show", str(tmp / "sized.html")], ["command page", "paper"], ["command place", "ask", PLACE], ["", "show", str(tmp / f"made{sizes['choices'][0]}.html")], ["command words", "ask", WORDS]]
    seen = final_driver.run(__file__, tasks)
    check("the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
    if not seen or "failed" in seen:
        return finish()
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    sizes, start, (one, two) = held["sizes"], seen["start"], held["two"]
    half = sizes["choices"][1]

    # ---- 1
    check("1 every drawing is there", sorted(start) == sorted(held["ids"]), (sorted(start), sorted(held["ids"])))
    check("1 each has the size it starts with, and is as wide as that", all(v["size"] == sizes["of"].get(d, 100) and abs(v["share"] - v["size"]) < 0.6 for d, v in start.items()), {d: (v["size"], v["share"]) for d, v in start.items()})
    check("1 the large circle starts smaller", start["circle"]["size"] == sizes["of"]["circle"] < 100)
    check("1 the handle and the buttons say the size", all(v["says"] == [v["size"], str(sizes["least"]), "100"] and v["pressed"] == [n for n in sizes["choices"] if n == v["size"]] for v in start.values()))

    # ---- 2
    check("2 a button", seen["button"][one]["size"] == half and abs(seen["button"][one]["share"] - half) < 0.6, seen["button"][one])
    check("2 an arrow key, and the handle keeps the keyboard", seen["key"][one]["size"] == half + sizes["step"] and seen["key"][one]["focus"] and seen["back"][one]["size"] == half, (seen["key"][one], seen["back"][one]))
    check("2 the handle dragged", sizes["least"] < seen["drag"]["genome"]["size"] < 100 and abs(seen["drag"]["genome"]["share"] - seen["drag"]["genome"]["size"]) < 0.6, seen["drag"]["genome"])
    check("2 not smaller than the least, not wider than the page", seen["least"]["genome"]["size"] == sizes["least"] and seen["most"]["genome"]["size"] == 100, (seen["least"]["genome"], seen["most"]["genome"]))

    # ---- 3
    for name in [f"words {n}" for n in sizes["choices"]] + ["command words"]:
        found = seen[name]
        small = [(v["of"], round(v["least"], 2)) for v in found if v["n"] and v["least"] < sizes["words"] - 0.05]
        check(f"3 {name}: no word smaller than {sizes['words']} points", found and not small, small[:5])
        check(f"3 {name}: none over an edge", not [v for v in found if v["cut"]], [(v["of"], v["cut"][:3]) for v in found if v["cut"]][:5])
        check(f"3 {name}: no two over each other", not [v for v in found if v["met"]], [(v["of"], v["met"][:3]) for v in found if v["met"]][:5])

    # ---- 4
    for name in ("row", "command place"):
        a, b = seen[name][one], seen[name][two]
        check(f"4 two of half the width stand in one row ({name})", a["top"] == b["top"] and b["left"] > a["left"], (a, b))
    check("4 a larger one stands alone", seen["key"][one]["top"] != seen["key"][two]["top"])

    # ---- 5
    kept = json.loads(seen["files"]["sized.selection.json"])
    check("5 only what the reader changed is in the file", kept["drawing_sizes"] == {one: half, two: half, "genome": 100}, kept.get("drawing_sizes"))
    check("5 saved and loaded", {d: v["size"] for d, v in seen["loaded"].items()} == {d: v["size"] for d, v in seen["most"].items()})
    pages = [re.sub(r"\s*/>|></(?:path|circle|rect|line|polygon)>", ">", h) for h in (seen["paper"], seen["command page"])]
    drawn = [re.findall(r"<svg.*?</svg>", h, re.S) for h in pages]
    said = [final_driver.words(c) for c in re.findall(r"<figcaption.*?</figcaption>", seen["paper"], re.S)]
    check("5 no caption has two full stops", len(said) > 3 and any(". " in c for c in said) and not any(".." in c or ". ." in c for c in said), [c for c in said if ".." in c][:2])
    check("5 the command line prints the page of the browser", seen["command"][0] == 0 and final_driver.words(pages[0]) == final_driver.words(pages[1]) and drawn[0] == drawn[1]
          and {d: (v["size"], v["share"]) for d, v in seen["command place"].items()} == {d: (v["size"], v["share"]) for d, v in seen["most"].items()}, seen["command"][1])
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
