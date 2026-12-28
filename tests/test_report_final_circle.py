#!/usr/bin/env python3
"""
test_report_final_circle.py

The circle around the final diagnosis on page 1. The report is the constructed example
(tests/constructed_case/constructed_case.zip), with every rearrangement of it that lies on a drawn
chromosome, some of them between opposite chromosomes.

  1. the arcs               lie between the inner ring and the text, each at a depth of its own;
                            one whose ends lie in one place can be seen
  2. a long diagnosis       smaller type down to a limit, then more lines, and flatter arcs; in the
                            browser no arc meets the box of the words, with fourteen rearrangements
                            and at the longest that the circle holds; a longer one stands under it
  3. the choice             copy number; rearrangements and copy number; none; the diagnosis stands
                            in the middle in each; it starts with the rearrangements where one is
                            included, else with the copy number
  4. the names              stand under the circle, each with the colour of its arc, and follow what
                            the reader leaves out
  5. the large circle       is not printed twice: off where page 1 holds the rearrangements; one
                            click brings it back, and one takes it out
  6. saved and loaded       the command line prints the page of the browser; a selection saved
                            earlier has the starting choice

Usage
-----
  python3 tests/test_report_final_circle.py
"""

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
EVENTS = "rearrangement_events"
LONG = "Acute myeloid leukaemia with a made-up rearrangement, a made-up loss of a whole chromosome and a made-up change of a third gene"
VERY_LONG = LONG + ", and then more made-up words than a reader writes"
LOOK = r"""() => { const p = document.querySelector('article.fr'), ring = p.querySelector('.fr-ring'), svg = ring.querySelector('svg'), said = document.getElementById('final-diagnosis');
  const range = document.createRange(); range.selectNodeContents(ring.querySelector('.fr-diagnosis')); const boxes = Array.from(range.getClientRects()).filter(b => b.width > 1 && b.height > 1);
  let met = 0, points = 0, ringed = 0, gap = null;
  if (svg) {
    svg.querySelectorAll('[data-arc] path').forEach(a => { const m = a.getScreenCTM(), all = a.getTotalLength(); for (let i = 0; i <= 120; i++) {
      const q = a.getPointAtLength(all * i / 120).matrixTransform(m); points++; if (boxes.some(b => q.x > b.left - 1 && q.x < b.right + 1 && q.y > b.top && q.y < b.bottom)) met++; } });
    const c = svg.getBoundingClientRect(), x = c.left + c.width / 2, y = c.top + c.height / 2, r = c.width * 143 / 400;
    const u = 400 / c.width, all = { l: Math.min(...boxes.map(b => b.left)), r: Math.max(...boxes.map(b => b.right)), t: Math.min(...boxes.map(b => b.top)), b: Math.max(...boxes.map(b => b.bottom)) };
    svg.querySelectorAll('[data-arc] path').forEach(a => { const m = a.getScreenCTM(), n = a.getTotalLength(), thick = parseFloat(getComputedStyle(a).strokeWidth) / 2; for (let i = 0; i <= 200; i++) {
      const q = a.getPointAtLength(n * i / 200).matrixTransform(m), far = Math.hypot(Math.max(all.l - q.x, 0, q.x - all.r), Math.max(all.t - q.y, 0, q.y - all.b)) * u - thick; gap = gap === null ? far : Math.min(gap, far); } });
    ringed = boxes.filter(b => [[b.left, b.top], [b.right, b.top], [b.left, b.bottom], [b.right, b.bottom]].some(([u, v]) => Math.hypot(u - x, v - y) > r)).length; }
  return { arcs: Array.from(p.querySelectorAll('.fr-ring [data-arc]')).map(a => [a.dataset.arc, a.querySelector('path').getAttribute('stroke')]), met: met, gap: gap, under: !!svg && boxes.every(b => b.top >= svg.getBoundingClientRect().bottom - 1), points: points, ringed: ringed, lines: boxes.length,
    names: Array.from(p.querySelectorAll('.fr-arc')).map(n => [n.dataset.cut.slice(4), n.querySelector('[data-text]').textContent, getComputedStyle(n.querySelector('.fr-dot')).borderTopColor]),
    svg: !!svg, said: said.textContent, size: parseFloat(getComputedStyle(said).fontSize) * 0.75, pressed: Array.from(document.querySelectorAll('[data-circle][aria-pressed=true]')).map(b => b.dataset.circle),
    middle: (b => b ? Math.abs((b.left + b.right) / 2 - (ring.getBoundingClientRect().left + ring.getBoundingClientRect().right) / 2) : null)(said.getBoundingClientRect()),
    big: !!p.querySelector('[data-block="drawing:circle"]'), button: (b => b ? b.textContent : null)(document.getElementById('final-big')) }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def by_numbers():
    """1 and 2, without a browser."""
    import final_sheet as s
    around = [{"key": f"e{n}", "a": a, "b": b, "colour": "#000000", "hollow": False} for n, (a, b) in enumerate(((0.3, 3.4), (1.2, 4.5), (2.0, 2.0), (5.9, 0.2), (3.0, 3.3)))]
    for reach in (104, 120, 128):
        made = s.arcs(around, reach)
        paths = {k: [tuple(map(float, q.split())) for q in d.split("L")] for k, d in re.findall(r'data-arc="(\w+)"><path d="M([^"]+)"', made)}
        depth = {k: s.EDGE - min(math.hypot(x - 200, y - 200) for x, y in of) for k, of in paths.items()}
        check(f"1 (text to {reach}) the arcs lie between the ring and the text", len(paths) == 5 and all(reach < math.hypot(x - 200, y - 200) <= s.EDGE + 0.1 for of in paths.values() for x, y in of), depth)
        check(f"1 (text to {reach}) none is flatter than what can be seen", min(depth.values()) >= 7.5 and max(abs(of[0][0] - of[-1][0]) + abs(of[0][1] - of[-1][1]) for of in [paths["e2"]]) > 5, depth)
    two = {k: d for k, d in depth.items()}
    first = s.arcs(around, 104)
    deep = sorted(s.EDGE - min(math.hypot(*(float(v) - 200 for v in q.split())) for q in d.split("L")) for d in re.findall(r'<path d="M([^"]+)"', first))
    check("1 each at a depth of its own", all(b - a > 1.5 for a, b in zip(deep, deep[1:])), (deep, two))
    tried = [s.fitted("word " * n) for n in range(1, 80)]
    fits = [f for f in tried if f["fits"]]
    check("2 a diagnosis that is too long for the circle is known as such", 30 < len(fits) < len(tried) and tried[:len(fits)] == fits, len(fits))
    check("2 the type gets smaller with the length", all(a["size"] >= b["size"] for a, b in zip(fits, fits[1:])) and fits[0]["size"] == 10.5 and fits[-1]["size"] == 7, [f["size"] for f in fits])
    check("2 then the text takes more of the band", all(a["reach"] <= b["reach"] for a, b in zip(fits, fits[1:])) and all(f["reach"] == 104 for f in fits if f["size"] > 8) and all(f["reach"] == 128 for f in fits if f["size"] < 8))


def longest(word) -> str:
    """The longest diagnosis of this word that stands in the circle."""
    import final_sheet as s
    n = 1
    while s.fitted(" ".join([word] * (n + 1)))["fits"]:
        n += 1
    return " ".join([word] * n)


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    held = {}

    def tasks(*about):
        first, many = asked(*about)
        return many[:-6] + first + many[-6:]                # the pages of the command line come last

    def asked(tmp, manifest, given, report):
        import test_report_sheet as sheet_test
        by_numbers()
        spec = next(t for t in manifest["tables"] if t["id"] == EVENTS)
        chroms = manifest["final"]["copies"]["places"]["chroms"]
        placed = [e for e in sheet_test.entries(report, spec, range(spec["rows"])) if e["cells"]["side_a_chrom"] in chroms and e["cells"]["side_b_chrom"] in chroms]
        given["tables"][EVENTS] = placed
        given["tables"].pop("duplication_rows", None)
        given["signed"] = {"diagnosis": "A made-up leukaemia", "reviewer": "", "date": ""}
        held.update(keys=[f"{EVENTS}|{e['key']}" for e in placed], colours=manifest["final"]["arc_colours"], labels=manifest["labels"])
        none = dict(given, tables={k: v for k, v in given["tables"].items() if k != EVENTS})
        (tmp / "none.selection.json").write_text(json.dumps(none))
        # fourteen arcs: the junctions of the example on top of its rearrangements
        other = next(t for t in manifest["tables"] if t["id"] == "junctions")
        more = [e for e in sheet_test.entries(report, other, range(other["rows"])) if e["cells"]["chrom_a"] in chroms and e["cells"]["chrom_b"] in chroms][:14 - len(placed)]
        many = dict(given, tables=dict(given["tables"], junctions=more), signed=dict(given["signed"], diagnosis=""))
        (tmp / "many.selection.json").write_text(json.dumps(many))
        held.update(many=len(placed) + len(more), texts={"open": "", "short": "ALL", "long": LONG, "longest": longest("leukaemia"), "longest in capitals": longest("WWWW"), "longest of one letter": longest("i"), "too long": longest("leukaemia") + " leukaemia" * 4})
        steps = [["", "load", str(tmp / "many.selection.json")], ["many open", "ask", LOOK]]
        for name, text in list(held["texts"].items())[1:]:
            steps += [["", "type", '[data-writes="diagnosis"]', text], [f"many {name}", "ask", LOOK]]
            if name in ("longest", "too long"):
                for form in ("copies", "none", "rearrangements"):
                    steps += [["", "click", f'[data-circle="{form}"]'], [f"many {name} {form}", "ask", LOOK]]
                steps += [["", "save", str(tmp / f"{name[:3]}.selection.json")], [f"paper {name}", "paper"], [f"command {name}", "command", str(tmp / f"{name[:3]}.selection.json"), str(tmp / f"{name[:3]}.html")]]
        steps += [["", "show", str(tmp / "lon.html")], ["command many longest", "ask", LOOK], ["page longest", "paper"], ["", "show", str(tmp / "too.html")], ["command many too long", "ask", LOOK], ["page too long", "paper"]]
        saved, plain, say = str(tmp / "saved.selection.json"), str(tmp / "plain.selection.json"), '[data-writes="diagnosis"]'
        return [["", "load", str(tmp / "none.selection.json")], ["without", "ask", LOOK], ["", "load", str(tmp / "given.selection.json")], ["start", "ask", LOOK], ["", "save", plain],
                ["", "type", say, LONG], ["long", "ask", LOOK], ["", "type", say, VERY_LONG], ["very long", "ask", LOOK], ["", "type", say, "ALL"], ["short", "ask", LOOK],
                ["", "click", '[data-circle="copies"]'], ["copies", "ask", LOOK], ["", "click", '[data-circle="none"]'], ["none", "ask", LOOK],
                ["", "click", '[data-circle="rearrangements"]'], ["", "click", "#final-big"], ["big", "ask", LOOK],
                ["", "click", f'[data-leaves="arc:{held["keys"][0]}"]'], ["", "click", f'[data-leaves="row:{held["keys"][1]}"]'], ["", "type", say, LONG], ["", "ask", "() => { const n = document.querySelector('.fr-arc [data-text]'); n.focus(); }"],
                ["fewer", "ask", LOOK], ["", "save", saved], ["paper", "paper"], ["", "click", "#final-big"], ["big out", "ask", LOOK], ["", "load", saved], ["loaded", "ask", LOOK],
                ["command", "command", saved, str(tmp / "final.html")], ["command plain", "command", plain, str(tmp / "plain.html")],
                ["", "show", str(tmp / "final.html")], ["command page", "paper"]], steps
    seen = final_driver.run(__file__, tasks)
    check("the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
    if not seen or "failed" in seen:
        return finish()
    check("no error of the page", not seen["errors"], seen["errors"][:3])
    keys, start = held["keys"], seen["start"]

    # ---- 2
    for name in ("start", "long", "very long", "short"):
        check(f"2 ({name}) no arc meets a letter of the diagnosis, and the diagnosis stays in the ring", seen[name]["points"] and seen[name]["met"] == 0 and seen[name]["ringed"] == 0, {k: seen[name][k] for k in ("met", "ringed", "size", "lines")})
    check("2 a long one has smaller type, at once, ", seen["short"]["size"] > seen["long"]["size"] >= seen["very long"]["size"] >= 6.95, [seen[n]["size"] for n in ("short", "long", "very long")])

    check("2 fourteen rearrangements", held["many"] >= 14 and len(seen["many open"]["arcs"]) == held["many"], held["many"])
    for name in [n for n in held["texts"] if n != "too long"]:
        look = seen[f"many {name}"]
        check(f"2 ({name}, fourteen arcs) no arc meets the box of the words", look["gap"] is not None and look["gap"] > 1 and not look["under"] and look["ringed"] == 0, {k: look[k] for k in ("gap", "under", "ringed", "size", "lines")})
    for name in ("longest", "too long"):
        forms = {form: seen[f"many {name} {form}"] for form in ("copies", "none", "rearrangements")}
        check(f"2 ({name}) in the three forms no arc meets the box of the words", not forms["copies"]["arcs"] and not forms["none"]["svg"] and forms["rearrangements"]["gap"] > 1 and all(f["said"] == held["texts"][name] for f in forms.values()), {k: f["gap"] for k, f in forms.items()})
        check(f"2 ({name}) it stands {'under' if name == 'too long' else 'in'} the circle", all(forms[f]["under"] == (name == "too long") for f in ("copies", "rearrangements")))
        made = seen[f"command many {name}"]
        check(f"2 ({name}) the command line prints the same", seen[f"command {name}"][0] == 0 and made["under"] == (name == "too long") and made["gap"] > 1 and abs(made["size"] - forms["rearrangements"]["size"]) < 0.01 and final_driver.words(seen[f"page {name}"]) == final_driver.words(seen[f"paper {name}"]), made["gap"])

    # ---- 3
    check("3 it starts with the rearrangements where one is included", start["pressed"] == ["rearrangements"] and sorted(a[0] for a in start["arcs"]) == sorted(keys), start["arcs"])
    check("3 else with the copy number", seen["without"]["pressed"] == ["copies"] and seen["without"]["svg"] and not seen["without"]["arcs"])
    check("3 copy number alone: no arc and no name", seen["copies"]["pressed"] == ["copies"] and seen["copies"]["svg"] and not seen["copies"]["arcs"] and not seen["copies"]["names"])
    check("3 none: the diagnosis without a circle", seen["none"]["pressed"] == ["none"] and not seen["none"]["svg"] and seen["none"]["said"] == "ALL", seen["none"])
    check("3 the diagnosis stands in the middle in each", all(seen[n]["middle"] < 1.5 for n in ("start", "copies", "none")), [seen[n]["middle"] for n in ("start", "copies", "none")])

    # ---- 4
    colours = {a[0]: a[1] for a in start["arcs"]}
    check("4 every arc has its name under the circle, in its colour", len(start["names"]) == len(keys) and all(n[1].strip() and "#%02X%02X%02X" % tuple(map(int, re.findall(r"\d+", n[2])[:3])) == colours[n[0]] for n in start["names"]), start["names"])
    check("4 the first events have colours of their own", len({colours[k] for k in keys[:len(held["colours"])]}) == len(held["colours"]))
    fewer = seen["fewer"]
    check("4 an arc and a row that are left out are gone, the others keep their colour", sorted(a[0] for a in fewer["arcs"]) == sorted(keys[2:]) == sorted(n[0] for n in fewer["names"]) and all(colours[k] == c for k, c in fewer["arcs"]), fewer["arcs"])

    # ---- 5
    check("5 the large circle starts switched off where page 1 holds the rearrangements", not start["big"] and start["button"] == held["labels"]["final_big_add"], start["button"])
    check("5 one click brings it back, one takes it out", seen["big"]["big"] and seen["big"]["button"] == held["labels"]["final_big_out"] and not seen["big out"]["big"])

    # ---- 6
    check("6 saved and loaded", seen["loaded"]["big"] and seen["loaded"]["arcs"] == fewer["arcs"] and seen["loaded"]["names"] == fewer["names"])
    ring = [re.search(r'<div class="fr-ring">(.*?)</svg>', re.sub(r"\s*/>|></(?:path|circle)>", ">", h), re.S) for h in (seen["paper"], seen["command page"])]
    check("6 the command line prints the page of the browser", seen["command"][0] == 0 and final_driver.words(seen["command page"]) == final_driver.words(seen["paper"]) and all(ring) and ring[0].group(1) == ring[1].group(1), seen["command"][1])
    first = json.loads(seen["files"]["plain.selection.json"])
    check("6 a choice the reader did not make is not in the file, and the command line starts with the same", "circle" not in first and "big_circle" not in first and seen["files"]["plain.html"].count("data-arc=") == len(keys))
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
