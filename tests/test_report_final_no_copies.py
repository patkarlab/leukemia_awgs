#!/usr/bin/env python3
"""
test_report_final_no_copies.py

The final report without copy number: a circle or a drawing whose copy number is left out or
missing would be plain grey, which reads as no change. The report is the constructed example,
in a browser without a screen and through the command line (bin/render_final_report.py), whose
page is that of the browser and whose log says what left it.

  1. nothing to draw       the karyotype out and no rearrangement (none included, every arc left out,
                           or the circle asked to show copy number only): the circle does not print
  2. rearrangements        the karyotype out and a rearrangement in: the arcs and their names stay, the
                           ring of the copies is not drawn, and a sentence under the circle says so; it can
                           be neither written over nor left out
  3. the diagnosis         stands on page 1 in both, also when it is typed there
  4. the screen            one line says what was left out and why; the three buttons keep the choice of the
                           reader, and with the karyotype in again the page is as it was
  5. every other drawing   the drawing of the genome, a chromosome and a gene for which the report holds no
                           copy numbers do not print and are named; the large circle keeps its
                           rearrangements, without the ring. One that has copy numbers prints as ever, also
                           with the karyotype left out
  6. the command line      prints the page of the browser, and its log says what the screen says
  7. a slow computer       all of it once more with the browser held to one processor

Usage
-----
  python3 tests/test_report_final_no_copies.py [--shots FOLDER]
"""

import copy
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tests"), str(REPO / "bin" / "report_builder"), str(REPO / "bin")]
import final_driver  # noqa: E402

PASSES, FAILURES = 0, []
DIAGNOSIS = "a made-up diagnosis"
RING = "#EDF0F2"             # an empty stretch of the ring of the copies
LOOK = r"""() => { const b = document.getElementById('final-body'), p = b.querySelector('article.fr'), T = n => n ? n.textContent.replace(/\s+/g, ' ').trim() : null, one = p.querySelector('.fr-circle'), ring = one.querySelector('.fr-ring > svg');
  const S = window.REPORT_PAGE.selection(), grey = n => n.outerHTML.split('#EDF0F2').length - 1;
  return { ring: ring ? ring.outerHTML : null, empty: ring ? grey(ring) : null, arcs: one.querySelectorAll('[data-arc]').length, names: Array.from(one.querySelectorAll('.fr-arc')).map(T), caption: T(one.querySelector('[data-cut="caption:circle"]')),
    only: Array.from(p.querySelectorAll('[data-only-arcs]')).map(n => [n.dataset.onlyArcs, T(n), n.isContentEditable || !!n.closest('[data-text]') || !!n.querySelector('button')]), after: one.querySelector('[data-only-arcs]') ? one.querySelector('[data-only-arcs]').previousElementSibling.className : null,
    diagnosis: T(one.querySelector('#final-diagnosis')), high: one.querySelector('#final-diagnosis').getBoundingClientRect().height, pressed: Array.from(document.querySelectorAll('#final-circle [aria-pressed="true"]')).map(n => n.dataset.circle), held: S.circle,
    notices: Array.from(b.querySelectorAll('.fr-notice')).map(n => [n.dataset.notice, T(n), n.classList.contains('fr-screen') && !p.contains(n)]), count: T(document.getElementById('final-count')), ids: S.drawingIds(),
    drawings: Object.fromEntries(Array.from(p.querySelectorAll('figure[data-drawing-of]')).map(f => [f.dataset.drawingOf, { title: T(f.querySelector('figcaption b')), empty: grey(f), marks: Array.from(new Set(Array.from(f.querySelectorAll('[data-copies]')).map(n => n.dataset.copies))), ring: f.querySelectorAll('[data-ring]').length, arcs: f.querySelectorAll('[data-arc]').length }])),
    big: document.getElementById('final-big') ? document.getElementById('final-big').getAttribute('aria-pressed') : null }; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {str(detail)[-900:]}")


def once(one, shots):
    """One run of the browser: what it saw, and what the test gave it."""
    import test_report_sheet as sheet_test
    held = {}

    def tasks(tmp, manifest, given, report):
        specs = {t["id"]: t for t in manifest["tables"]}
        choice = next(t for t in manifest["tables"] if t.get("choice"))
        start, entries = choice["choice"]["start"], {e["key"]: e for e in sheet_test.entries(report, choice, range(choice["rows"]))}
        events, chroms = specs["rearrangement_events"], manifest["final"]["copies"]["places"]["chroms"]
        placed = [e for e in sheet_test.entries(report, events, range(events["rows"])) if e["cells"]["side_a_chrom"] in chroms and e["cells"]["side_b_chrom"] in chroms][:2]

        def replaced(name, old, new):
            path = report / "data" / name / "all.js"
            text = path.read_text()
            if text.count(old) != 1:
                raise SystemExit(f"{name}: {old} stands there {text.count(old)} times")
            path.write_text(text.replace(old, new))
        # the report holds no segment of the hypothesis `lacks`, and nothing of the region `gone`
        lacks = [k for k in entries if k != start][-1]
        labels = json.dumps(sorted(entries), separators=(",", ":"))
        replaced("cn_segments", f'"source_label":{{"v":{labels}', f'"source_label":{{"v":{labels.replace(json.dumps(lacks), json.dumps("none"))}')
        # two regions with bins to draw
        regions = [r for f in sorted((report / "data" / "drawing").glob("chr*.js")) for r in json.JSONDecoder().raw_decode(f.read_text().split('"bins":', 1)[1])[0]]
        there, gone = regions[1], regions[2]
        path = report / "data" / "gene_regions" / "all.js"
        replaced("gene_regions", path.read_text().split('"region":{"v":[', 1)[1].split("]", 1)[0], path.read_text().split('"region":{"v":[', 1)[1].split("]", 1)[0].replace(json.dumps(gone), json.dumps("GONE")))

        def write(name, key, ticked, of_events=(), drawings=(), **more):
            data = copy.deepcopy(given)
            data["tables"] = {choice["id"]: [entries[k] for k in ticked], events["id"]: list(of_events)}
            data["choices"] = {"chosen": {choice["id"]: {"key": key, "start": start, "lines": {}}}}
            data["signed"] = {"diagnosis": DIAGNOSIS, "reviewer": "", "date": ""}
            data["drawings"] = [{"id": d, "caption": ""} for d in drawings]
            data.update(more)
            (tmp / f"{name}.selection.json").write_text(json.dumps(data))
            return str(tmp / f"{name}.selection.json")
        arcs = {f"arc:{events['id']}|{e['key']}": "part" for e in placed}
        some = ["genome", "circle", "chromosome:chr1", "chromosome:chrY", f"gene:{there}|", f"gene:{gone}|", f"event:{events['id']}|{placed[0]['key']}"]
        withs, without = write("withs", start, [start], placed), write("without", start, [start])
        arcless, drawn, bare = write("arcless", start, [], placed, removed=arcs), write("drawn", start, [start], placed, some, big_circle=True), write("bare", lacks, [lacks], placed, some, big_circle=True)
        held.update(labels=manifest["labels"], start=start, lacks=lacks, placed=placed, some=some, there=there, gone=gone, own=choice["form"]["labels"])

        def look(name):
            return [["", "look", f"{shots}/{name}"]] if shots else []
        tick = '[data-part="karyotype"] .fr-tools input:not(#final-strip)'
        states = ("in", "arcs", "copies", "nothing", "bare")
        file = {n: str(tmp / f"{n}.saved.json") for n in states}

        def seen(name, save=True):
            return [[name, "ask", LOOK], [f"paper {name}", "paper"]] + ([["", "save", file[name]]] if save and name in states else []) + look(name)
        return [
            ["", "load", withs], *seen("in"), ["", "click", tick], *seen("arcs"),
            ["", "type", "#final-diagnosis", "words typed on page 1"], ["typed", "ask", LOOK], ["", "type", "#final-diagnosis", DIAGNOSIS],
            ["", "click", '[data-circle="copies"]'], *seen("copies"), ["", "click", '[data-circle="none"]'], *seen("none"),
            ["", "click", '[data-circle="rearrangements"]'], *seen("arcs again"), ["", "click", tick], *seen("in again"),
            ["", "load", without], *seen("in without"), ["", "click", tick], *seen("nothing"), ["", "click", '[data-circle="rearrangements"]'], *seen("nothing asked"), ["", "click", tick], *seen("in without again"),
            ["", "load", arcless], *seen("arcless"),
            ["", "load", drawn], *seen("drawn"), ["", "click", tick], *seen("drawn, karyotype out"),
            ["", "load", bare], *seen("bare"), ["", "click", "#final-big"], *seen("bare, no large circle"),
            *[[f"command {n}", "command", file[n], str(tmp / f"{n}.html")] for n in states],
            *[t for n in states for t in (["", "show", str(tmp / f"{n}.html")], [f"page {n}", "paper"])]]
    return final_driver.run(__file__, tasks, one=one), held


def judge(label, seen, held):
    from final_sheet import filled
    labels, say, placed = held["labels"], final_driver.words, held["placed"]
    why, none = labels["final_why_karyotype"], labels["final_why_no_copies"]
    out, only = filled(labels["final_circle_out"], why=why), filled(labels["final_circle_arcs"], why=why)
    sentence = "Rearrangements only; copy number is not shown."

    def notice(name, *kinds):
        return [t for k, t, _s in seen[name]["notices"] if k in kinds]
    check(f"{label}no error of the page", not seen["errors"], seen["errors"][:3])
    check(f"{label}(the example has two rearrangements to draw)", len(placed) == 2)
    full, arcs = seen["in"], seen["arcs"]
    check(f"{label}with the karyotype: the ring of the copies, the arcs, the count under it, and nothing said", full["empty"] and full["arcs"] == 2 and full["caption"] and not full["only"] and not notice("in", "circle", "drawing"), full)

    # ---- 1
    for name in ("copies", "nothing", "nothing asked", "arcless"):
        check(f"{label}1 {name}: no circle", seen[name]["ring"] is None and not seen[name]["only"] and not seen[name]["names"] and "<svg" not in seen[f"paper {name}"].split('data-part="karyotype"')[0], seen[name])
        check(f"{label}4 {name}: one line says that, and why", notice(name, "circle") == [out], seen[name]["notices"])
    # ---- 2
    check(f"{label}2 the arcs and their names stay", arcs["arcs"] == 2 and arcs["names"] == full["names"] and len(arcs["names"]) == 2, (arcs["arcs"], arcs["names"], full["names"]))
    check(f"{label}2 without the ring of the copies", arcs["empty"] == 0 and arcs["caption"] is None and "copy number" not in arcs["ring"], arcs["empty"])
    check(f"{label}2 and the sentence under them, which cannot be changed", arcs["only"] == [["page", sentence, False]] and arcs["after"] == "fr-arc" and sentence in say(seen["paper arcs"]), (arcs["only"], arcs["after"]))
    check(f"{label}4 one line says that the copy number was left out, and why", notice("arcs", "circle") == [only], arcs["notices"])
    # ---- 3
    check(f"{label}3 the diagnosis stays on page 1", all(seen[n]["diagnosis"] == DIAGNOSIS and seen[n]["high"] > 5 for n in ("in", "arcs", "copies", "none", "nothing", "arcless")))
    check(f"{label}3 typed there, the ring of the copies does not come back", seen["typed"]["diagnosis"] == "words typed on page 1" and seen["typed"]["empty"] == 0 and seen["typed"]["arcs"] == 2, seen["typed"]["diagnosis"])
    # ---- 4
    check(f"{label}4 the buttons keep the choice", [seen[n]["pressed"] for n in ("arcs", "copies", "none", "arcs again", "in again", "nothing", "nothing asked", "in without again")]
          == [["rearrangements"], ["copies"], ["none"], ["rearrangements"], ["rearrangements"], ["copies"], ["rearrangements"], ["rearrangements"]] and seen["copies"]["held"] == "copies", [seen[n]["pressed"] for n in ("arcs", "copies", "none")])
    check(f"{label}4 with None nothing is said of a circle the reader took out", seen["none"]["ring"] is None and not notice("none", "circle"), seen["none"]["notices"])
    check(f"{label}4 the karyotype in again: the circle as it was", seen["in again"]["ring"] == full["ring"] and seen["paper in again"] == seen["paper in"] and not notice("in again", "circle"))
    check(f"{label}4 also where no rearrangement is included", seen["in without"]["ring"] and seen["in without again"]["ring"] == seen["in without"]["ring"] and seen["in without"]["empty"] and not notice("in without", "circle"))
    check(f"{label}4 what the screen says is not on the page", all(s for n in seen if isinstance(seen[n], dict) and "notices" in seen[n] for _k, _t, s in seen[n]["notices"])
          and not any(t in say(seen[f"paper {n}"]) for n in ("arcs", "copies", "nothing", "bare") for _k, t, _s in seen[n]["notices"]))
    # ---- 5
    drawn, unticked, bare = seen["drawn"], seen["drawn, karyotype out"], seen["bare"]
    region, lost = f"gene:{held['there']}|", [f"gene:{held['gone']}|", "chromosome:chrY"]
    prints = [d for d in held["some"] if d not in lost]
    check(f"{label}5 (seven drawings are included)", drawn["ids"] == held["some"] == bare["ids"], drawn["ids"])
    check(f"{label}5 one that has copy numbers prints", sorted(drawn["drawings"]) == sorted(prints) and all(set(drawn["drawings"][d]["marks"]) - {"not settled"} for d in ("genome", "chromosome:chr1", region)) and drawn["drawings"]["circle"]["empty"], drawn["drawings"])
    check(f"{label}5 a region and a chromosome of which the report holds none do not, and are named", len(notice("drawn", "drawing")) == 2 and all(t.endswith(filled(labels["final_drawing_out"], title="", why=none)[3:]) for t in notice("drawn", "drawing"))
          and any(filled(labels["drawing_chromosome"], name="Y") in t for t in notice("drawn", "drawing")) and any(held["gone"] in t for t in notice("drawn", "drawing")), notice("drawn", "drawing"))
    check(f"{label}5 with the karyotype left out they keep their colours and print", unticked["drawings"] == drawn["drawings"] and notice("drawn, karyotype out", "drawing") == notice("drawn", "drawing"), unticked["drawings"])
    check(f"{label}5 a hypothesis without segments: no drawing of the genome or a chromosome", sorted(bare["drawings"]) == sorted(d for d in prints if d not in ("genome", "chromosome:chr1")), bare["drawings"])
    big = bare["drawings"]["circle"]
    check(f"{label}5 the large circle keeps its rearrangements, without the ring, and says so", big["arcs"] > 0 and big["empty"] == 0 and big["ring"] == 0 and big["title"] == labels["drawing_circle_arcs"] and ["circle", sentence, False] in bare["only"], (big, bare["only"]))
    told = notice("bare", "drawing")
    check(f"{label}5 each is named with the reason", len(told) == 5 and filled(labels["final_drawing_out"], title=labels["drawing_genome"], why=none) in told and filled(labels["final_drawing_arcs"], title=labels["drawing_circle_arcs"], why=none) in told, told)
    check(f"{label}5 the drawing of the genome is not said to be left out by the reader", not notice("bare", "lacking"), notice("bare", "lacking"))
    check(f"{label}5 the line above the page counts what prints", filled(labels["n_drawings"], n=3) in bare["count"] and filled(labels["n_drawings"], n=5) in drawn["count"], (bare["count"], drawn["count"]))
    check(f"{label}5 the circle of page 1 has its copy number there, from the karyotype", bare["empty"] and not notice("bare", "circle"))
    check(f"{label}5 the button of the large circle takes it out, and its line with it", bare["big"] == "true" and seen["bare, no large circle"]["big"] == "false" and len(notice("bare, no large circle", "drawing")) == 4, seen["bare, no large circle"]["notices"])
    # ---- 6
    for name in ("in", "arcs", "copies", "nothing", "bare"):
        code, log = seen[f"command {name}"]
        check(f"{label}6 the command line prints the page of the browser: {name}", code == 0 and say(seen[f"page {name}"]) == say(seen[f"paper {name}"])
              and all(seen[f"page {name}"].count(t) == seen[f"paper {name}"].count(t) for t in (RING, "data-arc=", "data-only-arcs", "<svg")), log)
        check(f"{label}6 its log says what the screen says: {name}", all(f"render_final_report: {t}\n" in log for k, t, _s in seen[name]["notices"]) and ("circle on page 1" in log) == bool(notice(name, "circle")), log)


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    shots = sys.argv[2] if sys.argv[1:2] == ["--shots"] else ""
    for one in (False, True):
        label = "7 on one processor: " if one else ""
        seen, held = once(one, "" if one else shots)
        check(f"{label}the browser is there and did what was asked", seen and "failed" not in seen, seen and seen.get("failed"))
        if seen and "failed" not in seen:
            judge(label, seen, held)
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
