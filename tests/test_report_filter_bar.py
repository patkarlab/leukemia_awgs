#!/usr/bin/env python3
"""
test_report_filter_bar.py

Tests the filters above the tables of the tabs Genes and Variants:
bin/report_builder/filter_bar.py, which reads assets/report_filter_bar.tsv,
and the half of bin/report_builder/assets/js/report_bar.js that works without
a page. Every gene, panel, table and row is made up. No patient data.

  1. the table of the repository     a line of filters for each kind; where
                                     each one starts; every column it reads
                                     is a column of its table
  2. what the table is refused for   a kind, a name, a start, a use or a
                                     column nobody knows
  3. the genes                       panels, any of them and all of them; what
                                     a gene is used for; a part of its name; a
                                     name that is no entry of the panel
  4. the rows                        each kind of filter; a cell that says
                                     nothing stays in view and is counted; a
                                     count that may be too low is not counted
                                     as low
  5. the state                       the start, a saved state taken back,
                                     what is no longer known left out, and the
                                     words for the final report

node is taken from REPORT_TEST_ENV/bin or from the path.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import filter_bar      # noqa: E402
import report_config   # noqa: E402

BAR_JS = REPO / "bin/report_builder/assets/js/report_bar.js"
DONE = [0, 0]


def check(name, ok, more=""):
    DONE[0 if ok else 1] += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f"  {more}"))


def config(assets, columns):
    return SimpleNamespace(assets=Path(assets), files={}, columns=columns)


ROWS = [
    "panels\t1\tVirtual panel\tpanels\tnone\tany of them|all of them\tany of them\tgenes\tx",
    "uses\t2\tGenes used for\tuses\tnone\tDriver genes=mutated|lost ; mutated=mutated\tnone\tgenes\tx",
    "callers\t3\tReads\tleast\tMin callers\t1|2|3\t1\tcalls:n_callers\tx",
    "reads\t4\tReads\tleast box\tMin reads\t2|5|10\t2\tcalls:alt | events:support\tx",
    "share\t5\tReads\tleast\tMin share\tany|5%=5\tany\tcalls:vaf\tx",
    "synonymous\t6\tVariant\thide\tHide synonymous\tsynonymous\toff\tcalls:effect\tx",
    "population\t7\tVariant\tmost\tFrequency at most\tany|1%=0.01\tany\tcalls:af\tx",
    "hotspot\t8\tVariant\tonly\tHotspots\tyes\toff\tcalls:hot\tx",
    "sources\t9\tVariant\tleast\tPotential\tAny=0|One=1|Two=2\t0\tcalls:says+unasked\tx",
    "inner\t10\tCopies\tchoice\tinside genes\tboth=edge = at both & exons != none ; all=none\tboth\tparts\tx",
    "gene\t11\tShowing\ttext\tFind a gene\tnone\tnone\tgenes\tx",
]
COLUMNS = {"calls": [], "events": [], "parts": []}
GROUPS = {
    "groups": [{"name": "Red", "note": ""}, {"name": "Blue", "note": ""}],
    "uses": [{"name": "mutated", "note": ""}, {"name": "lost", "note": ""}, {"name": "drugs", "note": ""}],
    "genes": [{"gene": "AA1", "groups": [0], "uses": [0]}, {"gene": "AB2", "groups": [0, 1], "uses": [1]}, {"gene": "CC3", "groups": [1], "uses": [2]}],
}


def written(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / filter_bar.FILE).write_text("\t".join(filter_bar.COLUMNS) + "\n" + "\n".join(rows) + "\n")
    return config(folder, COLUMNS)


JS = """
const B = require(process.argv[2]), x = JSON.parse(process.argv[3]), WORDS = ["none", "not assessed"];
const word = t => WORDS.indexOf(t.split(":")[0]) >= 0;
const out = x.asked.map(a => {
  const state = Object.assign(B.start(x.bar), a.state);
  if (a.do === "genes") { const t = B.geneTest(x.bar, state, x.groups); return a.names.map(t); }
  if (a.do === "row") { return B.rowTest(x.bar, state, x.groups, a.table, word)(c => a.row[c], a.genes, a.named || []); }
  if (a.do === "take") { return B.take(x.bar, x.groups, a.saved); }
  if (a.do === "said") { return B.said(x.bar, state); }
  if (a.do === "columns") { return B.columns(x.bar, a.table); }
  return B.start(x.bar);
});
process.stdout.write(JSON.stringify(out));
"""


def main():
    work = Path(tempfile.mkdtemp(prefix="filter_bar_", dir=os.environ.get("TMPDIR")))
    try:
        real = {}
        for row in report_config.read_asset(REPO / "assets/report_columns.tsv", ["table", "column"]):
            for table in row["table"].split("|"):
                real.setdefault(table, []).append(row["column"])
        tables = [r["table"] for r in report_config.read_asset(REPO / "assets/report_tables.tsv", ["table"])]
        bar = filter_bar.read(config(REPO / "assets", {t: real.get(t, []) for t in tables}))
        by = {c["name"]: c for c in bar}
        check("1 every kind of filter is used", {c["kind"] for c in bar} == {k.split()[0] for k in filter_bar.KINDS})
        starts = {n: by[n]["start"] for n in ("callers", "reads", "share", "synonymous", "population", "hotspot", "sources")}
        check("1 the view starts at any caller (a rescued row has none), two reads and nothing else set",
              starts == {"callers": 0, "reads": 2, "share": None, "synonymous": False, "population": None, "hotspot": False, "sources": 0}, starts)
        check("1 the reads have a box for a number of one's own, and the steps 2 to 10",
              by["reads"]["box"] and [o["value"] for o in by["reads"]["options"]] == list(range(2, 11)))
        inner = by["inner"]
        check("1 changes inside genes start with those that have a junction at both edges and an exon",
              len(inner["options"][inner["start"]]["filters"]) == 2 and any(not o["filters"] for o in inner["options"]))
        import service_tablets
        known = {t: set(c) for t, c in real.items()}
        lacking = [(c["name"], t, n) for c in bar for t, names in c["reads"].items() for n in names
                   if n not in known.get(t, ()) and n not in service_tablets.ADDED]
        check("1 the columns the filters read are listed for their tables", not lacking, lacking)

        bar = filter_bar.read(written(work / "good", ROWS))
        check("2 the made table is read", [c["name"] for c in bar] == [r.split("\t")[0] for r in ROWS])
        for name, old, new in (("a kind", "\tpanels\tnone", "\tsliders\tnone"), ("a start that is no value", "\t2\tcalls:alt", "\t4\tcalls:alt"),
                               ("a table nobody knows", "calls:vaf", "other:vaf"), ("one word for two", "any of them|all of them", "any of them"),
                               ("a start that is neither on nor off", "\toff\tcalls:hot", "\tyes\tcalls:hot"), ("a name twice", "\ngene\t", "\nshare\t")):
            text = "\n".join(ROWS)
            assert old in text
            try:
                filter_bar.read(written(work / "bad", text.replace(old, new, 1).split("\n")))
                check(f"2 refused: {name}", False, "it was read")
            except filter_bar.BarError:
                check(f"2 refused: {name}", True)
        for name, groups, entries in (("a use the panel does not have", dict(GROUPS, uses=GROUPS["uses"][1:]), {}),
                                      ("a column the table does not have", GROUPS, {"calls": {"status": "built", "rows": 1, "columns": ["alt"]}})):
            try:
                filter_bar.check(bar, groups, entries)
                check(f"2 refused: {name}", False, "it passed")
            except filter_bar.BarError:
                check(f"2 refused: {name}", True)

        row = {"n_callers": "2", "alt": "5", "vaf": "12.5", "effect": "missense", "af": "0.002", "hot": "no", "says": "0", "unasked": "0"}
        part = {"edge": "at both", "exons": "2 to 4"}
        names = ["AA1", "AB2", "CC3", "ZZ9"]
        red, both = {"on": ["Red"], "all": False}, ["Red", "Blue"]
        cases = [
            ("3 without a filter every gene is in view", {"do": "genes", "names": names, "state": {}}, [True] * 4),
            ("3 one panel", {"do": "genes", "names": names, "state": {"panels": red}}, [True, True, False, False]),
            ("3 any of two panels", {"do": "genes", "names": names, "state": {"panels": {"on": both, "all": False}}}, [True, True, True, False]),
            ("3 all of two panels", {"do": "genes", "names": names, "state": {"panels": {"on": both, "all": True}}}, [False, True, False, False]),
            ("3 driver genes: mutated, or lost", {"do": "genes", "names": names, "state": {"uses": "Driver genes"}}, [True, True, False, False]),
            ("3 a panel and a use together", {"do": "genes", "names": names, "state": {"panels": red, "uses": "mutated"}}, [True, False, False, False]),
            ("3 a part of the name, of a gene off the panel as well", {"do": "genes", "names": names, "state": {"gene": " z"}}, [False, False, False, True]),
            ("4 a row in view", {"do": "row", "table": "calls", "row": row, "genes": ["AA1"], "state": {}}, "in"),
            ("4 too few callers", {"do": "row", "table": "calls", "row": row, "genes": ["AA1"], "state": {"callers": 3}}, "out"),
            ("4 as many reads as asked", {"do": "row", "table": "calls", "row": row, "genes": ["AA1"], "state": {"reads": 5}}, "in"),
            ("4 a number of reads that is no step", {"do": "row", "table": "calls", "row": row, "genes": ["AA1"], "state": {"reads": 6}}, "out"),
            ("4 the share", {"do": "row", "table": "calls", "row": row, "genes": ["AA1"], "state": {"share": 20}}, "out"),
            ("4 synonymous hidden", {"do": "row", "table": "calls", "row": dict(row, effect="synonymous"), "genes": ["AA1"], "state": {"synonymous": True}}, "out"),
            ("4 synonymous and in a splice region stays", {"do": "row", "table": "calls", "row": dict(row, effect="splice&synonymous"), "genes": ["AA1"], "state": {"synonymous": True}}, "in"),
            ("4 more often in a population than asked", {"do": "row", "table": "calls", "row": dict(row, af="0.02"), "genes": ["AA1"], "state": {"population": 0.01}}, "out"),
            ("4 no source lists it", {"do": "row", "table": "calls", "row": dict(row, af="."), "genes": ["AA1"], "state": {"population": 0.01}}, "in"),
            ("4 the frequency is not known: in view, and counted", {"do": "row", "table": "calls", "row": dict(row, af="not assessed: why"), "genes": ["AA1"], "state": {"population": 0.01}}, "unknown"),
            ("4 no hotspot", {"do": "row", "table": "calls", "row": row, "genes": ["AA1"], "state": {"hotspot": True}}, "out"),
            ("4 a hotspot", {"do": "row", "table": "calls", "row": dict(row, hot="yes"), "genes": ["AA1"], "state": {"hotspot": True}}, "in"),
            ("4 not asked about a hotspot", {"do": "row", "table": "calls", "row": dict(row, hot="not assessed"), "genes": ["AA1"], "state": {"hotspot": True}}, "unknown"),
            ("4 reads not stated", {"do": "row", "table": "calls", "row": dict(row, alt="not assessed"), "genes": ["AA1"], "state": {}}, "unknown"),
            ("4 no source says it", {"do": "row", "table": "calls", "row": row, "genes": ["AA1"], "state": {"sources": 1}}, "out"),
            ("4 no source says it, and one was not asked", {"do": "row", "table": "calls", "row": dict(row, unasked="1"), "genes": ["AA1"], "state": {"sources": 1}}, "unknown"),
            ("4 two are asked for, and one that says it with one unasked is not enough to leave out", {"do": "row", "table": "calls", "row": dict(row, says="1", unasked="1"), "genes": ["AA1"], "state": {"sources": 2}}, "unknown"),
            ("4 two are asked for, and none can be reached with one unasked", {"do": "row", "table": "calls", "row": dict(row, says="0", unasked="1"), "genes": ["AA1"], "state": {"sources": 2}}, "out"),
            ("4 a change with both edges and an exon", {"do": "row", "table": "parts", "row": part, "genes": ["AB2"], "state": {}}, "in"),
            ("4 a change without an exon", {"do": "row", "table": "parts", "row": dict(part, exons="none"), "genes": ["AB2"], "state": {}}, "out"),
            ("4 the same with all of them in view", {"do": "row", "table": "parts", "row": dict(part, exons="none"), "genes": ["AB2"], "state": {"inner": 1}}, "in"),
            ("4 exons not assessed", {"do": "row", "table": "parts", "row": dict(part, exons="not assessed"), "genes": ["AB2"], "state": {}}, "unknown"),
            ("4 a filter leaves a table alone that has no such column", {"do": "row", "table": "events", "row": {"support": "9"}, "genes": ["AB2"], "state": {"callers": 3, "hotspot": True}}, "in"),
            ("4 a finding in two genes, one of them of the panel chosen", {"do": "row", "table": "events", "row": {"support": "9"}, "genes": ["CC3", "AA1"], "state": {"panels": red}}, "in"),
            ("4 a finding in no gene of the panel", {"do": "row", "table": "events", "row": {"support": "9"}, "genes": [], "named": ["ZZ9"], "state": {"panels": red}}, "no gene"),
            ("4 the same found by its name", {"do": "row", "table": "events", "row": {"support": "9"}, "genes": [], "named": ["ZZ9"], "state": {"gene": "zz"}}, "in"),
            ("4 the columns of a table", {"do": "columns", "table": "calls"}, ["n_callers", "alt", "vaf", "effect", "af", "hot", "says", "unasked"]),
            ("5 the start", {"do": "start"}, {"panels": {"on": [], "all": False}, "uses": None, "callers": 1, "reads": 2, "share": None, "synonymous": False, "population": None, "hotspot": False, "sources": 0, "inner": 0, "gene": ""}),
            ("5 nothing is said at the start", {"do": "said", "state": {}}, []),
            ("5 the words for the final report", {"do": "said", "state": {"panels": {"on": both, "all": True}, "uses": "Driver genes", "callers": 2, "reads": 7, "population": 0.01, "synonymous": True, "inner": 1, "gene": "AA"}},
             ["Virtual panel: Red, Blue (all of them)", "Genes used for: Driver genes", "Min callers: 2", "Min reads: 7", "Hide synonymous", "Frequency at most: 1%", "inside genes: all", "Find a gene: AA"]),
            ("5 a saved state is taken back; what is not known is left out", {"do": "take", "saved": {"panels": {"on": ["Blue", "Green"], "all": True}, "uses": "nothing known", "callers": 3, "reads": 7, "share": None, "inner": 9, "old": 1}},
             {"panels": {"on": ["Blue"], "all": True}, "uses": None, "callers": 3, "reads": 7, "share": None, "synonymous": False, "population": None, "hotspot": False, "sources": 0, "inner": 0, "gene": ""}),
            ("5 a selection saved before there were such filters", {"do": "take", "saved": None}, None),
        ]
        cases[-1] = (*cases[-1][:2], next(c[2] for c in cases if c[1]["do"] == "start"))
        env = os.environ.get("REPORT_TEST_ENV")
        node = next((str(p) for p in ([Path(env) / "bin/node"] if env else []) if p.is_file()), None) or shutil.which("node")
        check("3 node is there (REPORT_TEST_ENV, or node on the path)", node is not None)
        script = work / "ask.js"
        script.write_text(JS)
        ran = subprocess.run([node or "node", str(script), str(BAR_JS), json.dumps({"bar": bar, "groups": GROUPS, "asked": [c[1] for c in cases]})], capture_output=True, text=True)
        check("3 the filters work without a page", ran.returncode == 0, ran.stderr[-600:])
        got = json.loads(ran.stdout) if ran.returncode == 0 else [None] * len(cases)
        for (name, _asked, wanted), has in zip(cases, got):
            check(name, has == wanted, f"{has} and not {wanted}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"{DONE[0]} passed, {DONE[1]} failed")
    return 1 if DONE[1] else 0


if __name__ == "__main__":
    sys.exit(main())
