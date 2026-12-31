#!/usr/bin/env python3
"""
test_report_sheet.py

The page of the final report: bin/report_builder/final_sheet.py, its twin
assets/js/report_sheet.js, and bin/render_final_report.py. The report is the
constructed example (tests/constructed_case/constructed_case.zip): a made up
report that no patient ever was.

The asset tables (assets/report_final_sections.tsv, report_final_cells.tsv,
report_karyotype_words.tsv)
--------------------------------------------------------------------------
   1. the tables of the repository           load, and every table the reader
                                             can include has a place
   2. a row that does not hold               refused, with the reason
What is said of a row, and of a hypothesis
------------------------------------------
   3. the pieces of a cell, one by one       the same in Python and under node
   4. a made up karyotype record             its changes in words, by kind and
                                             by how much they take
   5. the circle                             a gain outside, a loss inside, one
                                             parent on the line; a Y only where
                                             the record names it
The page
--------
   6. nothing included                       every part in its order says so;
                                             the diagnosis is to be entered;
                                             what always stands stands
   7. selections of many kinds               the page of the command line is, node
                                             for node, that of the browser
   8. a row that is gone, a cell that        said at the head of the page
      changed, another build
   9. a table no part names                  its rows are printed with its columns
  10. what the reader wrote                  is text, never marks
  11. the small print                        the filters that differ from the
                                             starting view, by table; of the
                                             versions those the asset table
                                             names
  13. the line of a part with a condition     holds the rows that meet it; where rows
                                             are included and none does, it says so
  14. words beside the rows of a table       printed under its heading
  15. what a tool was given                 stands under its line of the summary where a row
                                             of it is included, and beside its rows
  12. a selection of an earlier report       loads; the diagnosis stays open
  16. what the outside services say          one line under each small variant, every
                                             source in its order, a word beside each colour

Usage
-----
  python3 tests/test_report_sheet.py
"""

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
ENTRIES = "pgx_entries"     # a table a line of the summary shows with a condition
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
CASE = "CONSTRUCTED_CASE"
sys.path[:0] = [str(REPO / "bin"), str(BUILDER)]

import column_store  # noqa: E402
import final_report  # noqa: E402
import final_sheet  # noqa: E402
import input_notes  # noqa: E402
import overview  # noqa: E402
import report_config  # noqa: E402
import service_tablets  # noqa: E402
import table_view  # noqa: E402

PASSES, FAILURES = 0, []
HARNESS = """
const S = require(process.argv[2]), jobs = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
const out = { cells: jobs.cells.map(j => S.cellNodes(j.pieces, n => n in j.row ? j.row[n] : null, j.styles, t => jobs.words.indexOf(t) >= 0)),
  pages: jobs.pages.map(j => S.sheet(Object.assign({}, jobs.manifest, j.manifest || {}), j.model, j.said)),
  whole: jobs.pages.map(j => { const w = S.whole(Object.assign({}, jobs.manifest, j.manifest || {}), j.model, j.said); return [w.parts, w.removed, w.sources, w.circle, w.big, w.notices, w.withheld]; }) };
process.stdout.write(JSON.stringify(out));
"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def pieces_of(said):
    out = []
    for piece in said.split("|"):
        look = final_sheet.LOOKS.get(piece[:1])
        out.append({"look": look or "text", "text": piece[1:] if look else piece})
    return out


def nodes_of(node, found=None):
    """Every element of a tree, from the top."""
    found = [] if found is None else found
    if isinstance(node, list):
        found.append(node)
        for child in node[2]:
            nodes_of(child, found)
    return found


def text_of(node):
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        return node.get("long", "")
    return "".join(text_of(c) for c in node[2])


def one(tree, **attributes):
    wanted = {k.replace("_", "-"): v for k, v in attributes.items()}
    return next((n for n in nodes_of(tree) if all(n[1].get(k) == v for k, v in wanted.items())), None)


def assets_tables(tmp):
    cfg = report_config.ReportConfig(REPO / "assets")
    sheet = cfg.sheet
    check("1 the tables of the repository load", bool(sheet) and bool(sheet["sections"]) and bool(sheet["cells"]))
    kinds = [s["kind"] for s in sheet["sections"]]
    check("1 one part is the karyotype, and the summary has its lines",
          kinds.count("karyotype") == 1 and kinds.count("summary") >= 7, kinds)
    # The order of the page of the drawing: rearrangements, small variants, germline candidates, pharmacogenomics.
    tables = [s["id"] for s in sheet["sections"] if s["kind"] == "table"]
    check("1 the parts of the findings stand in their order", tables[-5:] == ["rearrangements", "variants", "hotspots", "germline", "drugs"], tables)
    named = {t["table"] for s in sheet["sections"] for t in s["tables"]}
    main = [t for t, form in cfg.forms.items() if form["shape"] in ("events", "browser")]
    check("1 every table of events and of variants has a place", main and set(main) <= named, set(main) - named)
    check("1 the page reads its cells among the columns a selection saves",
          all(set(sheet["columns"].get(t, [])) <= set(cfg.final_columns(t)) for t in sheet["columns"]))

    assets = tmp / "assets"
    shutil.copytree(REPO / "assets", assets, ignore=shutil.ignore_patterns("vendor"))

    def refused(name, change):
        path = REPO / "assets" / name
        lines = path.read_text().splitlines()
        head = next(n for n, ln in enumerate(lines) if not ln.startswith("#"))
        rows = [ln.split("\t") for ln in lines[head + 1:] if ln]
        at = {c: n for n, c in enumerate(lines[head].split("\t"))}
        rows = change(rows, at) or rows
        (assets / name).write_text("\n".join(lines[:head + 1] + ["\t".join(r) for r in rows]) + "\n")
        try:
            report_config.ReportConfig(assets)
            got = None
        except report_config.ConfigError as exc:
            got = str(exc)
        shutil.copy(path, assets / name)
        return got

    def put(where, column, value):
        def change(rows, at):
            row = next(r for r in rows if all(r[at[c]] == v for c, v in where.items()))
            row[at[column]] = value
        return change
    sections, cells, words = final_sheet.SECTIONS_FILE, final_sheet.CELLS_FILE, final_sheet.WORDS_FILE
    check("2 the tables as they are, copied, load", refused(sections, lambda rows, at: None) is None)
    for what, name, change, said in (
            ("a kind of part that is not one", sections, put({"section": "variants"}, "kind", "list"), "kind is"),
            ("a table that is not one", sections, put({"section": "variants"}, "tables", "nothing"), "no table"),
            ("a part named twice", sections, put({"section": "variants"}, "section", "germline"), "twice"),
            ("a table of a part without cells", sections, put({"section": "variants"}, "tables", "variants_pass; chromosome_depth"), "no cells"),
            ("tables of one part with other headings", sections, put({"section": "variants"}, "tables", "variants_pass; pgx_entries"), "headings"),
            ("a cell that reads a column that is not there", cells, put({"table": "cn_drivers"}, "said", "_{nothing}"), "no column"),
            ("a cell of a part that is not one", cells, put({"table": "cn_drivers"}, "part", "foot"), "a part of"),
            ("a change without words", words, lambda rows, at: [r for r in rows if r[0] != "gain.arm"], "gain.arm")):
        got = refused(name, change)
        check(f"2 {what} is refused", got is not None and said in got, got)
    return sheet


CELLS = [  # what the cell says, the row, what stands on the page
    ("*{a}|~ {b}", {"a": "A", "b": "2"}, [["b", {}, ["A"]], ["span", {"class": "fr-small"}, [" 2"]]]),
    ("_{a}", {"a": "A"}, [["b", {}, [["i", {}, ["A"]]]]]),
    ("{a}|, {b}", {"a": ".", "b": "2"}, ["2"]),
    ("{a}|, {b}", {"a": "not assessed", "b": ""}, []),
    ("{a}|, {b}", {"a": "", "b": "-16"}, ["-16"]),       # the comma goes, the sign of the value stays
    ("*{a}|~ {b}", {"a": "-16", "b": "1"}, [["b", {}, ["-16"]], ["span", {"class": "fr-small"}, [" 1"]]]),
    ("{a/b/c}", {"a": ".", "b": "second", "c": "third"}, ["second"]),
    ("{a#}", {"a": "NM_1.1:c.3A>G"}, ["c.3A>G"]),
    ("{a#}", {"a": "c.3A>G"}, ["c.3A>G"]),
    ("{a} of {a+b}", {"a": "1200", "b": "34"}, ["1,200 of 1,234"]),
    ("{a} of {a+b}", {"a": "12", "b": "."}, []),
    ("{n:read:reads}", {"n": "1"}, ["1 read"]),
    ("{n:read:reads}", {"n": "12345"}, ["12,345 reads"]),
    # a number of bases: one decimal from a thousand and from a million on, none that is a nought
    ("{n:length}", {"n": "40507584"}, ["40.5 Mb"]),
    ("{n:length}", {"n": "7262"}, ["7.3 kb"]),
    ("{n:length}", {"n": "2000"}, ["2 kb"]),
    ("{n:length}", {"n": "1250"}, ["1.3 kb"]),
    ("{n:length}", {"n": "1049"}, ["1 kb"]),
    ("{n:length}", {"n": "1000000"}, ["1 Mb"]),
    ("{n:length}", {"n": "1234567890"}, ["1,234.6 Mb"]),
    ("{n:length}", {"n": "999"}, ["999 bases"]),
    ("{n:length}", {"n": "1"}, ["1 base"]),
    ("{s}|, {n:length}", {"s": "x", "n": "not assessed"}, ["the x"]),
    # names in a list get a space, a karyotype and a number do not
    ("{a}", {"a": "GENE1,GENE2,GENE3 gain"}, ["GENE1, GENE2, GENE3 gain"]),
    ("{a}", {"a": "45,XY,-7,t(1;2)(p3;q4)"}, ["45,XY,-7,t(1;2)(p3;q4)"]),
    # words of its own where the column states nothing
    ('*{a/"nothing read"}', {"a": "not assessed"}, [["b", {}, ["nothing read"]]]),
    ('*{a/"nothing read"}', {"a": "A"}, [["b", {}, ["A"]]]),
    ("{s}|-{t}", {"s": "x", "t": "under"}, ["the x", ["div", {"class": "fr-small"}, ["under"]]]),
    ("only words", {}, ["only words"]),
    # a reason in the place of a value: passed over, and said by the last of several columns only
    ("{a/b}", {"a": "not assessed: a made up reason", "b": "second"}, ["second"]),
    ("{a/b#}", {"a": "not assessed: one reason", "b": "not assessed: another"}, ["not assessed: another"]),
    ("*{b}|-ClinVar: {a}", {"a": "not assessed: a made up reason", "b": "B"}, [["b", {}, ["B"]]]),
    # a line that says again what stands before it
    ("{a}|-{a/b}", {"a": "g.3A>G", "b": "c"}, ["g.3A>G"]),
    ("{a}", {"a": "<b>&amp;"}, ["<b>&amp;"]),
]
STYLES = {"s": {"x": {"shown_as": "the x"}}}
WORDS = [".", "not assessed", ""]


def abnormality(kind, scope, chrom, copies, arm="whole", start=0, end=100, label=None):
    return {"kind": kind, "scope": scope, "chrom": chrom, "arm": arm, "total_copies": copies, "start": start, "end": end,
            "label": label or f"{kind} {scope} {chrom}{arm}"}


def units():
    """The values of the line of quality."""
    check("4 a depth has one decimal at most, a length kb or Mb, a share its own digits",
          [overview.with_unit(*x) for x in (("4.451", "x"), ("45", "x"), ("45.0", "x"), ("7262", "length"), ("40507584", "length"), ("99.23", "%"))] == ["4.5x", "45x", "45x", "7.3 kb", "40.5 Mb", "99.23%"])


def hypotheses(sheet):
    units()
    words = sheet["words"]
    listed = [abnormality("loss", "whole", "chr7", 1), abnormality("loss", "arm", "chr9", 0, "p"),
              abnormality("loss", "part of arm", "chr5", 1, "q", 40, 60, "D"), abnormality("gain", "whole", "chr8", 3),
              abnormality("one parent", "arm", "chr17", 2, "p"), abnormality("other", "whole", "chr1", 2)]
    record = {"hypothesis": "1", "chromosomes": 45, "class": "near-diploid", "sex_chromosomes": "XY", "abnormalities": listed,
              "iscn_terms_of_changes": [{"label": "D", "sequence_based": "5q13.2q23.3(1_2)x1[0.7]"}]}
    got = final_sheet.in_words(record, words)
    check("4 the changes in words, each with its copies, a part of an arm by its bands",
          got["changes"] == "loss of chromosome 7 (1 copy), loss of 9p (no copy), deletion at 5q13.2q23.3 (1 copy), gain of chromosome 8 (3 copies)",
          got["changes"])
    check("4 one parent apart, the class before the count, and the numbers of the summary",
          got["parent"] == "every copy of 17p from one parent (2 copies)" and got["head"] == "Near-diploid, 45 chromosomes"
          and got["summary"] == "45 chromosomes", got)
    check("4 the summary names the changes, whole chromosomes and arms first", got["names"] == "Monosomy 7, trisomy 8, loss of 9p, 17p from one parent, deletion at 5q13.2q23.3", got["names"])
    many = final_sheet.in_words(dict(record, chromosomes=55, **{"class": "made-up class, 3n"}, abnormalities=[abnormality("loss", "part of arm", "chr5", 1, "q", 40, 60, "D")]
                                     + [abnormality("gain", "whole", f"chr{n}", 4 if n == 4 else 3) for n in range(1, 8)]), words)
    check("4 of more than five it names five and counts the rest; a class that says more than the count is said",
          (many["names"], many["summary"]) == ("Trisomy 1, trisomy 2, trisomy 3, gain of chromosome 4, trisomy 5 and 3 more", "made-up class, 55 chromosomes"), many)
    plain = final_sheet.in_words({"chromosomes": 46, "class": "46 chromosomes", "abnormalities": []}, words)
    check("4 a hypothesis without a change says so; a class that only counts is not said twice",
          plain == {"head": "46 chromosomes", "changes": words["normal"], "parent": "", "count": "46 chromosomes",
                    "names": "No change of copy number", "summary": "46 chromosomes"}, plain)
    chroms = [{"name": f"chr{n}", "length": 100} for n in ("1", "5", "7", "8", "9", "17", "X", "Y")]
    rules = {"copies": {k: f"#00000{n}" for n, k in enumerate(("0", "1", "2", "3", "4", "5", "6", "one parent"))}}
    with tempfile.TemporaryDirectory() as folder:
        paths = []
        for n, sexes in (("1", "XY"), ("2", "XX")):
            paths.append(Path(folder) / f"{n}.json")
            paths[-1].write_text(json.dumps(dict(record, hypothesis=n, sex_chromosomes=sexes)))
        made = final_sheet.copies(sheet, paths, chroms, rules)
    ring = made["circles"]["1"]
    changed = [c for c in re.findall(r'<path fill="(#[0-9A-Fa-f]+)"', ring) if c.startswith("#0000")]
    check("5 each change stands on the inner ring in the colour of its copies", sorted(changed) == sorted(["#000001", "#000000", "#000001", "#000003", "#000007"]), changed)
    check("5 Y is drawn where the record names it, and in no other",
          ">Y</text>" in ring and ">Y</text>" not in made["circles"]["2"] and ">Y</text>" not in made["blank"], "")
    inner = '"#EDF0F2"'
    check("5 the circle for a hypothesis that is not included has no ring of the copies; one without a change has an empty one",
          inner not in made["blank"] and made["blank"].count("<path") == 7 and "copy number" not in made["blank"] and final_sheet.circle(chroms, [], rules).count(inner) == 8 and ring.count(inner) == 8, made["blank"][:300])
    check("5 a record without a list of chromosomes has words and no circle",
          final_sheet.copies(sheet, [], None, None) == {"words": {}, "circles": {}, "blank": None, "places": None, "arc_colours": []})


def entries(report, spec, rows, **more):
    names = list(dict.fromkeys(spec["key"] + spec["final_columns"]))
    cells = column_store.read_columns(report / "data", spec["id"], spec["files"], spec["rows"], names)
    return [dict({"key": "|".join(cells[n][r] for n in spec["key"]), "cells": {n: cells[n][r] for n in spec["final_columns"]}}, **more)
            for r in rows if r < spec["rows"]]


def selections(report, manifest):
    """{name: selection}: nothing, one row of every table, many rows, another hypothesis."""
    built = {t["id"]: t for t in manifest["tables"] if t["status"] == "built"}
    bare = {"format": final_report.FORMAT, "case": CASE, "build": manifest["build"], "saved": "made up", "tables": {}}
    first = {i: entries(report, t, [0]) for i, t in built.items() if t["rows"]}
    signed = {"diagnosis": "made up <i>words</i>", "reviewer": "A reader", "date": "a day"}
    many = {i: entries(report, t, range(6)) for i, t in built.items() if t["rows"] and (t["form"] or {}).get("findings")}
    made_of = {i: {rows[0]["key"]: f"what the reader makes of {i} <b>"} for i, rows in many.items()}
    choice = next(t for t in built.values() if t["choice"])
    keys = [e["key"] for e in entries(report, choice, range(choice["rows"]))]
    out = {"nothing": bare, "one row of every table": dict(bare, tables=first),
           "six rows of every table of findings": dict(bare, tables=many, interpretations=made_of, signed=signed, case_interpretation="made up words\non two lines <i>")}
    held = built[ENTRIES]
    state = column_store.read_columns(report / "data", ENTRIES, held["files"], held["rows"], ["state"])["state"]
    out["entries without a finding"] = dict(bare, tables={ENTRIES: entries(report, held, [r for r, s in enumerate(state) if s != "finding"])})
    out["every entry"] = dict(bare, tables={ENTRIES: entries(report, held, range(held["rows"]))})
    for key in keys[:3]:
        out[f"hypothesis {key} chosen and included"] = dict(
            bare, tables={choice["id"]: [e for e in entries(report, choice, range(choice["rows"])) if e["key"] == key]},
            choices={"chosen": {choice["id"]: {"key": key}}})
    return out, choice


def main():
    tmp = Path(tempfile.mkdtemp(prefix="report_sheet_"))
    try:
        sheet = assets_tables(tmp)
        hypotheses(sheet)
        with zipfile.ZipFile(ZIP) as z:
            z.extractall(tmp)
        report = next(tmp.glob("**/data/manifest.js")).parent.parent
        manifest = final_report.read_manifest(report)
        chosen, choice = selections(report, manifest)
        drawing = {"id": "genome", "title": "The strip", "said": ["one"], "caption": "a caption <b>", "svg": '<svg viewBox="0 0 1 1"></svg>'}
        other = dict(drawing, id="circle", title="A circle")
        blank = {"drawings": [], "gaps": {}, "build": None}
        wrote = dict(blank, drawings=[drawing, other],
                     gaps={"methylation_classifiers": {"sparsh": "no class for a made up lesion"}}, build="another")
        moved = dict(wrote, order={"blocks": ["drawing:genome", "drugs", "gone", "variants"], "rows": {"variants": ["gone"], "summary": ["summary_drugs"]}},
                     tablets={"parts": {"variants": {"acmg": True, "oncokb": False}},
                              "rows": {f"variants_pass|{chosen['one row of every table']['tables']['variants_pass'][0]['key']}": {"oncokb": True, "population": True, "hotspot": False}}})
        models = {name: final_report.final_model(manifest, report, s) for name, s in chosen.items()}
        stale = copy.deepcopy(chosen["one row of every table"])
        table = next(i for i, rows in stale["tables"].items() if i == "variants_pass")
        column = manifest["tables"][[t["id"] for t in manifest["tables"]].index(table)]["final_columns"][-1]
        stale["tables"][table][0]["cells"][column] = "what it was"
        stale["tables"][table].append(dict(stale["tables"][table][0], key="gone"))
        models["a row gone and a cell changed"] = final_report.final_model(manifest, report, stale)
        first_rows = {t: rows[0]["key"] for t, rows in chosen["one row of every table"]["tables"].items()}
        every = final_sheet.whole(manifest, models["one row of every table"], wrote)["parts"]
        fewer = dict(wrote, removed=dict({name: "part" for n, name in enumerate(every) if n % 3 == 0}, **{f"row:{t}|{k}": "part" for t, k in list(first_rows.items())[::2]}))
        bare_out = dict(moved, removed=dict.fromkeys(every, "empty"))
        jobs = [(name, model, said, {}) for name, model in models.items() for said in (blank, wrote, moved, fewer, bare_out)]
        jobs.append(("without what the final report always states", models["one row of every table"], blank, {"final": {
            k: manifest["final"][k] for k in ("sections", "cells", "filters") if k in manifest["final"]}}))
        # The circle around the final diagnosis: every choice, with rearrangements on chromosomes that are drawn.
        events = next(t for t in manifest["tables"] if t["id"] == "rearrangement_events")
        placed = [e for e in entries(report, events, range(events["rows"])) if e["cells"]["side_a_chrom"] in manifest["final"]["copies"]["places"]["chroms"]]
        with_events = dict(next(s for n, s in chosen.items() if n.startswith("hypothesis")), signed={"diagnosis": "a made-up diagnosis of some length", "reviewer": "", "date": ""})
        with_events["tables"] = dict(with_events["tables"], **{events["id"]: placed})
        around = {n: final_report.final_model(manifest, report, dict(with_events, signed={"diagnosis": words_, "reviewer": "", "date": ""}))
                  for n, words_ in (("short", "a made-up diagnosis"), ("long", "a made-up diagnosis of Many Words and (some) signs, " * 4), ("one word", "W" * 60), ("lines", "one\ntwo\n\nthree"))}
        circles = [("events, " + n, model, dict(wrote, **more)) for n, model in around.items() for more in (
            {}, {"circle": "copies"}, {"circle": "none"}, {"circle": "rearrangements", "big": True}, {"big": False}, {"removed": {f"row:{events['id']}|{placed[0]['key']}": "part", f"arc:{events['id']}|{placed[1]['key']}": "part"}})]
        # Without the chosen hypothesis, and with drawings of copy number that hold none.
        choice_id = next(t["id"] for t in manifest["tables"] if t["choice"])
        no_karyotype = final_report.final_model(manifest, report, dict(with_events, tables=dict(with_events["tables"], **{choice_id: []})))
        no_events = final_report.final_model(manifest, report, dict(with_events, tables={}))
        grey = [dict(drawing, id=name, title=f"Drawing {name} <b>", svg=f'<svg class="dr" aria-label="a &gt; b"{more} data-copy-number="none"><path data-events="5"></path></svg>')
                for name, more in (("genome", ""), ("circle", ' data-events="2"'), ("chromosome:chr1", ""), ("gene:R|G", ""), ("event:rearrangement_events|x", ""))]
        no_arcs = [dict(grey[1], svg=grey[1]["svg"].replace('data-events="2"', 'data-events="0"')), dict(grey[0], svg=drawing["svg"])]
        coloured = [(f"{n}, {i}", model, said) for n, model in (("the karyotype out, with rearrangements", no_karyotype), ("the karyotype out, without", no_events), ("the karyotype in", around["short"]))
                   for i, said in enumerate((blank, dict(blank, circle="copies"), dict(blank, circle="none"), dict(blank, circle="rearrangements"),
                                             dict(blank, removed={f"arc:{events['id']}|{e['key']}": "part" for e in placed}),
                                             dict(wrote, drawings=grey, big=True), dict(wrote, drawings=no_arcs, big=True), dict(wrote, drawings=grey, big=False, removed={"block:drawing:genome": "part"}),
                                             dict(blank, removed={"block:karyotype": "part"})))]
        jobs += [(name, model, said, {}) for name, model, said in coloured]
        jobs += [(name, model, said, {}) for name, model, said in circles] + [("nothing, a circle asked for", models["nothing"], dict(blank, circle="rearrangements"), {})]
        given = {"page": {}, "table": {"methylation_markers": ["given a part <b>"]}, "summary": {"summary_multiome": ["read from a part"]}}
        partly = {"final": dict(manifest["final"], **{k: v for k, v in input_notes.on_sheet(manifest["final"], given).items() if k in ("sections", "cells")})}
        for name in ("nothing", "one row of every table"):
            jobs.append((f"{name}, of a tool that was given a part of the reads", models[name], blank, partly))
        jobs.append(("without any part", models["one row of every table"], blank, {"final": {}}))

        node = Path(os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV)) / "bin" / "node"
        node = str(node) if node.is_file() else shutil.which("node")
        check("node is there (REPORT_TEST_ENV; docs/REPORT_TESTS.md says how it is made)", bool(node))
        if not node:
            return stop()
        (tmp / "harness.js").write_text(HARNESS)
        (tmp / "jobs.json").write_text(json.dumps({
            "words": WORDS, "manifest": manifest,
            "cells": [{"pieces": pieces_of(said), "row": row, "styles": STYLES} for said, row, _w in CELLS],
            "pages": [{"model": m, "said": s, "manifest": more} for _n, m, s, more in jobs]}))
        done = subprocess.run([node, str(tmp / "harness.js"), str(BUILDER / "assets" / "js" / "report_sheet.js"), str(tmp / "jobs.json")],
                              capture_output=True, text=True)
        check("the page is worked out under node", done.returncode == 0, done.stderr[-600:])
        if done.returncode:
            return stop()
        seen = json.loads(done.stdout)

        # ---- 3 ----------------------------------------------------------------------
        for (said, row, want), theirs in zip(CELLS, seen["cells"]):
            got = final_sheet.cell_nodes(pieces_of(said), lambda n, row=row: row.get(n), STYLES, set(WORDS))
            check(f"3 {said} of {json.dumps(row)}: as wanted, and the same under node", got == want and theirs == want, (got, theirs))

        # ---- 6 ----------------------------------------------------------------------
        labels, final = manifest["labels"], manifest["final"]
        tree = final_sheet.sheet(manifest, models["nothing"], blank)
        parts = [n[1]["data-part"] for n in nodes_of(tree) if n[0] == "section"]
        check("6 the parts in their order: copy number, rearrangements, variants, germline, drugs, the interpretation",
              parts == ["karyotype", "rearrangements", "variants", "germline", "drugs", "interpretation"], parts)
        tags = [n[0] + "." + n[1].get("class", "") for n in tree[2]]
        check("6 the head first, the line of quality under it, then the diagnosis beside the summary; the foot and the small print last",
              tags[:2] == ["header.fr-head", "div.fr-quality"] and "div.fr-two fr-no-circle" in tags[:4] and tags[-2:] == ["footer.fr-foot", "div.fr-fine"], tags)
        check("6 every part of the findings says that none is included",
              all(labels["final_none_included"] in text_of(one(tree, data_part=p)) for p in parts[1:5]))
        lines = [n for n in nodes_of(tree) if n[0] == "tr" and n[1].get("data-part", "").startswith("summary_")]
        check("6 and so does every line of the summary", len(lines) >= 7 and all(text_of(n[2][1]) == labels["final_none"] for n in lines),
              [text_of(n) for n in lines])
        check("6 the diagnosis is to be entered by the reviewer; the software fills none",
              text_of(one(tree, id="final-diagnosis")) == labels["final_diagnosis_open"] == "Final diagnosis: to be entered by the reviewer")
        fields = {n[1]["data-field"]: text_of(n[2][1]) for n in nodes_of(tree) if "data-field" in n[1]}
        lacking = [f["id"] for f in final["field"] if not f["text"]]
        check("6 a field of the patient the sample sheet does not hold is a blank line",
              fields["case"] == CASE and lacking and all(one(tree, data_field=f)[2][1][1]["class"] == "fr-blank" for f in lacking), fields)
        always = [n[1]["data-always"] for n in nodes_of(tree) if "data-always" in n[1]]
        check("6 failed checks, targets not assessed and regions below the threshold stand with nothing included",
              always == ["checks", "not_assessed", "below"], always)
        without = final_sheet.sheet(dict(manifest, final=dict(final, always=[])), models["nothing"], blank)
        check("6 and where there is none, there is no line of them", one(without, **{"class": "fr-always"}) is None)
        check("6 the sentence of the foot, and lines to sign on",
              "The software makes no diagnosis." in text_of(one(tree, **{"class": "fr-foot"}))
              and one(tree, id="final-reviewer")[1]["class"] == one(tree, id="final-date")[1]["class"] == "fr-line")
        check("6 no circle with a change, no word of a hypothesis the reader did not include",
              'stroke-width="8"' not in json.dumps(tree) and one(tree, **{"class": "fr-karyotype"}) is None
              and labels["final_no_karyotype"] not in text_of(tree) and labels["final_no_strip"] not in text_of(tree) and one(tree, data_cut="caption:circle") is None)
        check("6 what is not included is not said on the page but beside it, in one line",
              [n["said"] for n in final_sheet.whole(manifest, models["nothing"], blank)["notices"]] == [final_sheet.filled(labels["final_circle_out"], why=labels["final_why_karyotype"]), labels["final_no_strip_karyotype"]])

        # ---- 6: the circle and the drawings of copy number without copy number
        def state(name):
            whole = final_sheet.whole(manifest, *next((model, said) for n, model, said in coloured if n == name))
            page = whole["page"]
            return {"ring": "fr-no-circle" not in json.dumps(page), "inner": '#EDF0F2' in json.dumps(page), "arcs": json.dumps(page).count("data-arc="), "names": sum(n[1].get("class") == "fr-arc" for n in nodes_of(page)),
                    "only": [n[1]["data-only-arcs"] for n in nodes_of(page) if "data-only-arcs" in n[1]], "drawings": [n[1]["data-drawing-of"] for n in nodes_of(page) if "data-drawing-of" in n[1]],
                    "diagnosis": text_of(one(page, id="final-diagnosis")), "said": [n["said"] for n in whole["notices"] if n["kind"] in ("circle", "drawing")], "lacking": [n["said"] for n in whole["notices"] if n["kind"] == "lacking"],
                    "mode": whole["circle"], "withheld": whole["withheld"]}
        why, none = labels["final_why_karyotype"], labels["final_why_no_copies"]
        out, only = final_sheet.filled(labels["final_circle_out"], why=why), final_sheet.filled(labels["final_circle_arcs"], why=why)
        kept_, gone_ = state("the karyotype out, with rearrangements, 0"), state("the karyotype out, without, 0")
        check("6 the karyotype out, a rearrangement in: the arcs and their names without the ring of the copies, and the sentence under them",
              kept_["ring"] and not kept_["inner"] and kept_["arcs"] == kept_["names"] == len(placed) and kept_["only"] == ["page"] and kept_["said"] == [only] and kept_["mode"] == "rearrangements", kept_)
        check("6 the karyotype out and nothing to draw: no circle, the diagnosis stays, and one line says why",
              not gone_["ring"] and not gone_["only"] and gone_["diagnosis"] == "a made-up diagnosis of some length" and gone_["said"] == [out], gone_)
        copies_only, none_asked, no_arc = (state(f"the karyotype out, with rearrangements, {n}") for n in (1, 2, 4))
        check("6 the karyotype out and copy number asked for: no circle, and the choice is kept", not copies_only["ring"] and copies_only["said"] == [out] and copies_only["mode"] == "copies" and not copies_only["names"], copies_only)
        check("6 no circle asked for: none, and nothing is said of it", not none_asked["ring"] and not none_asked["said"] and none_asked["mode"] == "none", none_asked)
        check("6 every arc left out: no circle", not no_arc["ring"] and no_arc["said"] == [out] and no_arc["diagnosis"], no_arc)
        back = state("the karyotype in, 0")
        check("6 the karyotype in: the ring of the copies, the arcs, and no such sentence", back["ring"] and back["inner"] and back["arcs"] == len(placed) and not back["only"] and not back["said"], back)
        part_out = state("the karyotype in, 8")
        check("6 the hypothesis included and only its part of the page taken out: the circle keeps its copies", part_out["inner"] and not part_out["only"] and not part_out["said"], part_out)
        bare_, few, left = (state(f"the karyotype in, {n}") for n in (5, 6, 7))
        names_ = [d["id"] for d in grey]
        check("6 a drawing without copy number is not printed, and each is named with the reason; the large circle keeps its rearrangements",
              bare_["drawings"] == ["circle"] and bare_["only"] == ["circle"] and bare_["withheld"] == [n for n in names_ if n != "circle"] and not bare_["lacking"]
              and bare_["said"] == [final_sheet.filled(labels["final_drawing_arcs" if n == "circle" else "final_drawing_out"], title=f"Drawing {n} <b>", why=none) for n in names_], bare_)
        check("6 the large circle without a rearrangement is not printed either; a drawing that has copy numbers is", few["drawings"] == ["genome"] and few["withheld"] == ["circle"] and len(few["said"]) == 1, few)
        check("6 one the reader left out is not named as withheld", "genome" not in left["withheld"] and "circle" not in left["withheld"] and len(left["said"]) == 3 and left["lacking"] == [labels["final_no_strip"]], left)

        # ---- 7 ----------------------------------------------------------------------
        for (name, model, said, more), theirs, told in zip(jobs, seen["pages"], seen["whole"]):
            whole = final_sheet.whole(dict(manifest, **more), model, said)
            mine = whole["page"]
            same = mine == theirs and [whole[k] for k in ("parts", "removed", "sources", "circle", "big", "notices", "withheld")] == told
            name += ", with parts the reader left out" if said is fewer else ", with every empty part left out" if said is bare_out else ""
            check(f"7 {name}{'' if said is blank else ', with what the reader wrote' if said is wrote else ', with the order and the tablets the reader chose'}: node for node the page of the browser", same,
                  "" if same else next((f"{a} / {b}" for a, b in zip(nodes_of(mine), nodes_of(theirs)) if a[:2] != b[:2]), "texts"))
        kept = {name: final_sheet.whole(manifest, model, said) for name, model, said in circles[:6] for name in [name + json.dumps({k: v for k, v in said.items() if k in ("circle", "big", "removed")})]}
        names = [next(iter(kept))] + [n for n in kept if '"removed"' in n]
        colours = [{n[1]["data-cut"]: next(c for c in n[2] if c[0] == "span")[1]["style"] for n in nodes_of(kept[k]["page"]) if n[1].get("class") == "fr-arc"} for k in names]
        check("5 an event keeps its colour when another is left out", len(colours[0]) == len(placed) >= 6 and len(colours[1]) == len(placed) - 2 and colours[1].items() <= colours[0].items(), colours)
        for name in ("one row of every table", "six rows of every table of findings"):
            page = final_sheet.sheet(manifest, models[name], blank)
            held = {(s["table"], r["key"]) for s in models[name]["sections"] for r in s["rows"]}
            told = {(n[1]["data-table"], n[1]["data-key"]) for n in nodes_of(page) if "data-key" in n[1] and "data-table" in n[1]}
            quiet = {t for t, _k in held - told}
            allowed = {choice["id"]} | {t["table"] for s in sheet["sections"] if s["kind"] == "drivers" for t in s["tables"]}
            check(f"7 {name}: every included row stands on the page", held and quiet <= allowed, quiet)
            tablets = service_tablets.read(report_config.ReportConfig(REPO / "assets"))["tablets"]
            below = {t for t, of in sheet["cells"].items() if of.get("under")}
            wanted, under = {k for k in held if k[0] in below}, [n for n in nodes_of(page) if "data-under-of" in n[1]]
            check(f"16 {name}: every small variant has one line of what the outside services say, and no other row has",
                  wanted and len(under) == len(wanted) and {(n[1]["data-under-of"], n[1]["data-key"]) for n in under} == wanted, (len(under), len(wanted)))
            names = {s["table"]: [t["id"] for t in tablets if s["table"] in t["final"]] for s in models[name]["sections"]}
            check(f"16 {name}: the sources of its starting set in their order, each with a word beside its colour",
                  all(ids == [i for i in names[n[1]["data-under-of"]] if i in ids] for n in under for ids in [[t[1]["data-tablet"] for t in nodes_of(n) if "data-tablet" in t[1]]])
                  and all(text_of(t).strip() for n in under for t in nodes_of(n) if "data-tablet" in t[1]))
        for name, model in models.items():
            if name.startswith("hypothesis"):
                key = model["choices"][0]["key"]
                page = final_sheet.sheet(manifest, model, blank)
                words = final["copies"]["words"][key]
                check(f"7 {name}: its own words, its own circle and both of its lines",
                      words["changes"] in text_of(page) and any(n == {"svg": final["copies"]["circles"][key]} for e in nodes_of(page) for n in e[2])
                      and all(text_of(n) for n in one(page, **{"class": "fr-iscn"})[2]))

        # ---- 13, 14 -----------------------------------------------------------------
        section = next(s for s in final["sections"] if any(t["table"] == ENTRIES and t["filters"] for t in s["tables"]))
        for name in ("nothing", "entries without a finding", "every entry"):
            page = final_sheet.sheet(manifest, models[name], blank)
            line, below = one(page, data_part=section["id"])[2][1], one(page, data_part=section["below"])
            rows = [r["cells"] for s in models[name]["sections"] for r in s["rows"]]
            at = [c["name"] for s in models[name]["sections"] for c in s["columns"]]
            of = [dict(zip(at, r)) for r in rows]
            found = [r["entry"] for r in of if r["state"] == "finding"]
            check(f"13 {name}: the summary holds the findings alone, the table below every row",
                  (len([n for n in nodes_of(line) if n[0] == "i"]) == len(found) and all(e in text_of(line) for e in found) if found
                   else text_of(line) == (section["none_met"] if of else labels["final_none"]))
                  and len([n for n in nodes_of(below) if n[0] == "tr" and "data-key" in n[1] and "data-table" in n[1]]) == len(of), text_of(line))
        page, use = final_sheet.sheet(manifest, models["one row of every table"], blank), {t for t, c in final["cells"].items() if "beside" in c}
        beside, words = {}, {t: [p["text"] for c in final["cells"][t]["beside"] for p in c["pieces"]] for t in use}
        for n in nodes_of(page):
            if "data-beside" in n[1]:
                beside.setdefault(n[1]["data-beside"], []).append(text_of(n))
        rest = {s["table"] for s in models["one row of every table"]["sections"]} & use
        # our own reading says beside its rows against how many normals it was made, and has no statement of use
        ours = {t for n in input_notes.read(report_config.ReportConfig(REPO / "assets")) if n["kind"] == "normals_cnv_pool" for t in n["items"]}
        check("14 what another tool made carries its statement of use beside its rows", rest - ours and set(beside) == rest and all(
            v == words[t] and (t in ours) != (v[0] == "Research use only: this result does not feed the classification.") for t, v in beside.items()), (beside, use))

        # ---- 15 ---------------------------------------------------------------------
        page = final_sheet.sheet(dict(manifest, **partly), models["one row of every table"], blank)
        check("15 what a tool was given stands under its line and beside its rows",
              text_of(one(page, data_input_note="summary_multiome")) == "read from a part"
              and [text_of(n) for n in nodes_of(page) if n[1].get("data-beside") == "methylation_markers"][-1] == "given a part <b>")
        check("15 and not under a line without a row", one(final_sheet.sheet(dict(manifest, **partly), models["nothing"], blank), data_input_note="summary_multiome") is None)

        # ---- 11, 12 -----------------------------------------------------------------
        def fine_of(tree_):
            """The small print, and the abbreviations of the asset table that stand on the page."""
            node = one(tree_, **{"class": "fr-fine"})
            rest = re.sub(r"<title[^>]*>[^<]*</title>|<[^>]*>", " ", final_sheet.markup([tree_[0], tree_[1], [n for n in tree_[2] if n is not node]]))
            there = [a["id"] for a in final["abbreviations"] if any(re.search(rf"\b{w}\b", rest) for w in a["words"])]
            return ([n[1]["data-abbreviation"] for n in nodes_of(node) if "data-abbreviation" in n[1]] if node else []), there, text_of(node) if node else ""
        seen_of = {name: fine_of(final_sheet.sheet(manifest, model, blank)) for name, model in models.items()}
        check("9 the small print holds the abbreviations that occur on the page, and nothing else",
              all(got == there and (not got or said_.startswith(labels["final_abbreviations_title"] + ": ")) for got, there, said_ in seen_of.values()), {k: v[:2] for k, v in seen_of.items()})
        check("9 a page of nothing explains fewer than the page of every table", len(seen_of["nothing"][0]) < len(seen_of["one row of every table"][0]) <= len(final["abbreviations"]))
        check("9 no filter, version or source left out stands on the page", not any(one(tree, data_part=k) for k in ("filters", "versions", "tablets")))
        old = {k: v for k, v in chosen["six rows of every table of findings"].items() if k not in ("signed", "interpretations", "case_interpretation")}
        old["build"], old["tables"] = "0123456789ab", {t: [dict(e, cells=dict(list(e["cells"].items())[:2])) for e in rows] for t, rows in old["tables"].items()}
        model = final_report.final_model(manifest, report, old)
        page = final_sheet.sheet(manifest, model, blank)
        check("12 a selection an earlier report saved, with fewer cells and without what is new: every row found, none said to have changed, "
              "and the diagnosis open", not model["missing"] and not model["changed"] and sum(len(s["rows"]) for s in model["sections"]) == final_report.included(old)
              and text_of(one(page, id="final-diagnosis")) == labels["final_diagnosis_open"], (model["missing"][:2], model["changed"][:2]))

        # ---- 8 ----------------------------------------------------------------------
        model = models["a row gone and a cell changed"]
        page = final_sheet.sheet(manifest, model, wrote)
        printed = text_of(page)
        check("8 a row that is gone and a result that changed are in the model and nowhere on the page, nor is another build",
              len(model["missing"]) == 1 and [c["was"] for c in model["changed"]] == ["what it was"] and "what it was" not in printed
              and one(page, **{"class": "fr-warning"}) is None and one(tree, **{"class": "fr-warning"}) is None, (model["missing"], model["changed"]))

        # ---- 9 ----------------------------------------------------------------------
        page = final_sheet.sheet(manifest, models["one row of every table"], blank)
        rest = one(page, data_part="other")
        named = {t["table"] for s in sheet["sections"] for t in s["tables"]}
        want = [s["table"] for s in models["one row of every table"]["sections"] if s["table"] not in named]
        check("9 the rows of a table no part names stand under a heading of their own, table by table, with its columns",
              want and [n[1]["data-table"] for n in nodes_of(rest) if n[0] == "tr" and "data-table" in n[1]] == want, want[:5])

        # ---- 10 ---------------------------------------------------------------------
        page = final_sheet.markup(final_sheet.sheet(manifest, models["six rows of every table of findings"], dict(wrote, big=True)))
        check("10 the diagnosis, the interpretations and the caption are text",
              "made up &lt;i&gt;words&lt;/i&gt;" in page and "on two lines &lt;i&gt;" in page and "a caption &lt;b&gt;" in page
              and "makes of rearrangement_events &lt;b&gt;" in page and "<i>words" not in page)
        check("10 the reviewer and the day stand where they were lines", 'id="final-reviewer">A reader<' in page and 'id="final-date">a day<' in page)
        check("10 a class the classifier has not is said under it", "no class for a made up lesion" in page)
        check("10 the strip stands with the karyotype, the other drawing in the part of the drawings",
              page.index('data-drawing-of="genome"') < page.index('data-part="rearrangements"') < page.index('data-part="drawings"') < page.index('data-drawing-of="circle"'))
    finally:
        shutil.rmtree(tmp)
    return stop()


def stop():
    print(f"test_report_sheet: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
