#!/usr/bin/env python3
"""
test_facts_beside.py

Facts that a step of their own reads from the alignments, beside the findings they are of
(bin/report_builder/facts_beside.py, the rule facts_from of assets/report_forms.tsv):

  1  the cells by the key of a row; a row the file does not name, and a run without the
     file, read "not counted"; a file without the columns, or that names a row twice, stops
  2  the rules of the asset tables: a kind of the inputs, columns the report describes
  3  in a browser: the reads whole on GRCh38 stand on a line of their own in the support of
     an event, the molecules after the reads of a variant, the deletion of a whole entry in
     its result, with state and class as they were; the final report prints each of them, on
     the page and from the command line; no error of the page
  4  a report built without these files: the columns read "not counted", every other cell
     is the same but at a place where the table of known places says there is no event, so no
     fact moves a row or a view; the check of a report finds a fact that is not that of the file
  5  the event at such a place: "not an event" where every read runs through in one piece on
     GRCh38; where none does, some do or the fact was not made, the tier of the dictionary stays
     and a line says that the reads do not confirm it, on the card as well
  6  the rule starts_on: with its file a table starts on the button the rule names, without it
     the button and its columns are not there; the number in the label of a button

  python3 tests/test_facts_beside.py        3 needs REPORT_TEST_ENV (docs/REPORT_TESTS.md)
"""

import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tests"), str(REPO / "bin" / "report_builder"), str(REPO / "bin")]
import column_store  # noqa: E402
import facts_beside  # noqa: E402
import final_driver  # noqa: E402
import final_report  # noqa: E402
import report_config  # noqa: E402

PASSES, FAILURES = 0, []
NOT_COUNTED = facts_beside.NOT_COUNTED
KINDS = ("junctions_on_hg38", "allele_molecules", "pgx_entry_deletions", "variant_strands", "normals_junctions", "normals_variants", "normals_segments",
         "normals_regions", "normals_cnv_regions", "normals_cnv_segments", "normals_cnv")
EVENTS, JUNCTIONS, VARIANTS, ENTRIES = "rearrangement_events", "junctions", "variants_pass", "pgx_entries"
ROWS = {EVENTS: 200, VARIANTS: 200, ENTRIES: 200}
LOOK = r"""async () => { const wait = ms => new Promise(r => setTimeout(r, ms)), words = n => n.innerText.replace(/\s+/g, ' ').trim();
  const open = async t => { document.querySelector('.cr-tablink[data-tab="' + t + '"]').click(); await wait(1500); };
  const out = {};
  await open('rearrangements'); out.events = Array.from(document.querySelectorAll('.ev-table .ev-lines')).map(n => Array.from(n.children).map(words));
  window.REPORT_PAGE.showTable('variants_pass'); await wait(1200); out.variants = Array.from(document.querySelectorAll('.rt[data-table="variants_pass"] [data-key]')).map(words);
  await open('pharmacogenomics'); out.entries = Array.from(document.querySelectorAll('[data-pgx-row]')).map(r => [r.dataset.pgxRow, r.dataset.pgxState, Array.from(r.querySelectorAll('.cr-pgx-deletion')).map(words)]);
  return out; }"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def cells_of(report, manifest, tid):
    t = next(t for t in manifest["tables"] if t["id"] == tid)
    return column_store.read_columns(report / "data", tid, t["files"], t["rows"]), t["rows"]


def units(tmp):
    rule = {"kind": "k", "key": ["a", "b"], "columns": ["said"]}
    table = column_store.table_of(["a", "b"], {"a": ["1", "1", "2", "1"], "b": ["x", "y", "x", "x"]}, 4)
    path = tmp / "facts.tsv"

    def made(text):
        path.write_text(text)
        try:
            return facts_beside.cells("t", rule, table, {"k": [path]})
        except facts_beside.FactsError as exc:
            return str(exc)
    good = "# note\na\tb\tsaid\n1\tx\tfirst\n2\tx\tsecond\n3\tx\tno row\n"
    check("1 the cells by the key of a row", made(good) == {"said": ["first", NOT_COUNTED, "second", "first"]}, made(good))
    check("1 a run without the file", facts_beside.cells("t", rule, table, {}) == {"said": [NOT_COUNTED] * 4})
    check("1 a row named twice", "names a row twice" in made(good + "1\tx\tother\n"))
    check("1 a file without the column", "has no column said" in made(good.replace("said", "told")))
    rule["key"] = ["a", "c"]
    check("1 a table without the column", "no column c" in made(good), made(good))


def assets():
    cfg = report_config.ReportConfig(REPO / "assets")
    of = [(tid, rule) for tid, form in cfg.forms.items() for rule in form["facts_from"]]
    check("2 ten kinds are used", {rule["kind"] for _tid, rule in of} == set(KINDS) - {"normals_cnv"}, of)
    check("2 a table may have facts from two kinds of file", len([tid for tid, _rule in of]) > len({tid for tid, _rule in of}), of)
    for tid, rule in of:
        text = (REPO / "assets" / "report_columns.tsv").read_text().splitlines()
        named = {(t, line.split("\t")[1]) for line in text if line.count("\t") > 2 and not line.startswith("#") for t in line.split("\t")[0].split("|")}
        check(f"2 {tid}: each column is described", all((tid, c) in named for c in rule["columns"]), rule)
    check("2 the word for a row without a fact is a word of the report", NOT_COUNTED in cfg.words, cfg.words)
    late = [(tid, rule) for tid, rule in of if rule["only_with"]]
    given = report_config.ReportConfig(REPO / "assets")
    facts_beside.without_file(given, {rule["kind"]: ["a file"] for _tid, rule in late})
    facts_beside.without_file(cfg, {})
    listed = lambda config, tid: {c["column"] for c in config.columns[tid]}                                        # noqa: E731
    check("2 a rule that asks for its file: with it the columns are there, without it neither they nor the rule",
          late and all(set(rule["columns"]) <= listed(given, tid) and not set(rule["columns"]) & listed(cfg, tid) and rule not in cfg.form_of(tid)["facts_from"] for tid, rule in late), late)
    check("2 every other rule stays without its file", sum(len(f["facts_from"]) for f in cfg.forms.values()) == len(of) - len(late))
    text = (REPO / "assets" / "report_forms.tsv").read_text()
    with tempfile.TemporaryDirectory(prefix="facts_assets_") as folder:
        copy = Path(folder) / "assets"
        shutil.copytree(REPO / "assets", copy, ignore=shutil.ignore_patterns("vendor", "*.gz", "*.bed", "*.json"))
        for now, said in (("facts_from\tno_such_kind; entry; whole_entry_deletion", "with a kind of report_inputs.tsv"), ("facts_from\tpgx_entry_deletions; entry", "facts_from is KIND")):
            (copy / "report_forms.tsv").write_text(text.replace("facts_from\tpgx_entry_deletions; entry; whole_entry_deletion", now))
            try:
                report_config.ReportConfig(copy)
                check(f"2 refused: {now}", False)
            except report_config.ConfigError as exc:
                check(f"2 refused: {now}", said in str(exc), exc)


def page():
    held = {}

    def tasks(tmp, manifest, given, report):
        for tid in (EVENTS, JUNCTIONS, VARIANTS, ENTRIES):
            cells, rows = cells_of(report, manifest, tid)
            held[tid] = [{n: cells[n][r] for n in cells} for r in range(rows)]
        file = str(tmp / "given.selection.json")
        return [["page", "ask", LOOK], ["_", "load", file], ["final", "paper"], ["line", "command", file, str(tmp / "line.html")]]
    seen = final_driver.run(__file__, tasks, ROWS)
    if seen is None or "failed" in seen:
        check("3 the browser went through the tasks (REPORT_TEST_ENV)", False, (seen or {}).get("failed"))
        return
    check("3 no error of the page", not seen["errors"], seen["errors"][:3])
    at = seen["page"]
    whole = [r["hg38_one_piece"] for r in held[EVENTS] if r["hg38_one_piece"] not in ("not stated", NOT_COUNTED)]
    made = [r["hg38_one_piece"] for r in held[JUNCTIONS]]
    lines = [n for of in at["events"] for n in of if "GRCh38" in n]
    check("3 the example holds an event the reference makes, one read of another, and reads without a place",
          any(re.match(r"(\d+) of \1 read", w) for w in made) and any(w.startswith("0 of") for w in whole) and any(w.startswith("1 of") for w in whole) and any("more not placed" in w for w in made), (whole, made))
    check("3 beside the support, on a line of its own", len(lines) >= 1 and all(n.startswith("in one piece on GRCh38: ") and n.split(": ", 1)[1] in whole for n in lines)
          and all(sum("GRCh38" in n for n in of) <= 1 and len(of) >= 2 for of in at["events"]), at["events"][:4])
    wanted = [f"{r['ALT_COUNT']} of {int(r['ALT_COUNT']) + int(r['REF_COUNT'])} reads" + (f", {r['alt_molecules']}" if r['alt_molecules'] != NOT_COUNTED else "") for r in held[VARIANTS]]
    check("3 the molecules after the reads of a variant", len(at["variants"]) >= 1 and all(any(w in v for w in wanted) for v in at["variants"]), (at["variants"][:3], wanted[:3]))
    said = {r["entry"]: [r["whole_entry_deletion"]] if r["whole_entry_deletion"] not in ("none", "not assessed", NOT_COUNTED) else [] for r in held[ENTRIES]}
    state = {r["entry"]: r["state"] for r in held[ENTRIES]}
    check("3 the deletion of a whole entry stands in its result", any(said.values()) and not all(said.values()) and all(said[n] == words for n, _s, words in at["entries"]) and len(at["entries"]) == len(said), at["entries"])
    check("3 and its state stays", all(state[n] == s for n, s, _words in at["entries"]) and
          any("the genotype is not given until" in w for n, of in said.items() if state[n] == "not assessed" for w in of), state)
    check("3 the command line writes the final report", seen["line"][0] == 0, seen["line"])
    for name, paper in (("the browser", seen["final"]), ("the command line", seen["files"].get("line.html", ""))):
        text = final_driver.words(paper)
        check(f"3 {name}: the final report holds each of them", all(f"in one piece on GRCh38: {w}" in text for w in whole ) and all(w in text for w in wanted)
              and all(w in text for of in said.values() for w in of),
              [w for w in whole + wanted + [w for of in said.values() for w in of] if w not in text])


def events_at_the_place(case, manifest, run):
    """The event at a place where the table says there is none: its tier with every read whole on GRCh38, with none
    (a true change that ends there), with some, and without the fact."""
    def at_place(report, held):
        cells, rows = cells_of(report, held, EVENTS)
        card = next(c["value"] for t in held["tables"] if t["id"] == EVENTS for c in t["form"]["cards"] if c["label"] == "Defining")
        return [{n: cells[n][r] for n in cells} for r in range(rows) if cells["known_place_event"][r] == "no"], card
    words = report_config.ReportConfig(REPO / "assets").form_of(JUNCTIONS)["added_line"]["words"]
    (event,), card = at_place(case / "report", manifest)
    check("5 every read in one piece: not an event, and the card does not name it", (event["tier"], event["dictionary_tier"], event["known_place_doubt"]) ==
          ("not an event", "defining", "not stated") and event["event_name"] not in card, (event["tier"], event["known_place_doubt"], card))
    (event,), card = at_place(case / "built", final_report.read_manifest(case / "built"))
    said = (event["tier"], event["dictionary_tier"], event["known_place_doubt"]) == ("defining", "defining", words) and words in card and event["event_name"] in card
    check("5 without the fact: the tier stays, and the line stands beside it and on the card", said, (event["tier"], event["known_place_doubt"], card))
    path = next(case.glob("**/*.junctions_on_hg38.tsv"))
    text = path.read_text()
    head = next(ln for ln in text.splitlines() if not ln.startswith("#")).split("\t")
    ids = {r["junction_id"] for r in [dict(zip(head, ln.split("\t"))) for ln in text.splitlines()] if r.get("hg38_all_in_one_piece") == "yes"}
    for n, name in ((0, "a true change at the same place"), (2, "some reads whole and some not")):
        lines = []
        for ln in text.splitlines():
            row = dict(zip(head, ln.split("\t")))
            if row["junction_id"] in ids:
                row.update(reads_in_one_piece=str(n), hg38_one_piece=f"{n} of {row['reads']} reads", hg38_all_in_one_piece="no")
                ln = "\t".join(row[c] for c in head)
            lines.append(ln)
        path.write_text("\n".join(lines) + "\n")
        out = f"built_{n}"
        done = run("build_report.py", "--case", manifest["case"], "--panel", manifest["panel"], "--inputs", "inputs.tsv", "--outdir", out)
        checked = run("check_report.py", "--report", out, "--inputs", "inputs.tsv")
        if done.returncode or checked.returncode:
            check(f"5 {name}: the report is built and checked", False, (done.stderr + checked.stdout + checked.stderr)[-500:])
            continue
        (event,), card = at_place(case / out, final_report.read_manifest(case / out))
        check(f"5 {name}: the tier stays, and the line stands beside it and on the card", (event["tier"], event["known_place_doubt"]) == ("defining", words)
              and words in card, (event["tier"], event["known_place_doubt"], card))
    path.write_text(text)


def starting(tmp):
    """The rule starts_on of the repository's own tables, for a case with and without the verdicts against the normals."""
    usual = {t["id"]: t["default_filters"] for t in report_config.ReportConfig(REPO / "assets").tables}
    held = {"cn_changes": "normals_cnv", "gene_regions": "normals_cnv_regions", "gene_segments": "normals_cnv_segments"}
    for given in (True, False):
        cfg = report_config.ReportConfig(REPO / "assets")
        inputs = {kind: [tmp / "x"] for kind in held.values()} if given else {}
        facts_beside.without_file(cfg, inputs)
        facts_beside.start_on(cfg, inputs)
        specs = {t["id"]: t for t in cfg.tables}
        for tid in held:
            buttons = next(c for c in cfg.forms[tid]["controls"] if c["kind"] == "show")["buttons"]
            start, labels, columns = [b for b in buttons if b["start"]], [b["label"] for b in buttons], {c["column"] for c in cfg.columns[tid]}
            reads = {n for b in buttons for n in b["filters"]}
            check(f"6 {tid}, {given}: one button is the start, and it is the starting view", len(start) == 1 and start[0]["filters"] == specs[tid]["default_filters"], start)
            check(f"6 {tid}, {given}: its buttons", ("Against normals" in labels, "Present method only: {n}" in labels) == (given, given), labels)
            if given:
                check(f"6 {tid}: it starts against the normals", start[0]["label"] == "Against normals" and reads & {"normals_view", "read_against"} <= columns, start)
            else:
                check(f"6 {tid}: without the file the starting view is the usual one, and no column of it is left", specs[tid]["default_filters"] == usual[tid]
                      and not columns & {"normals_view", "normals_verdict", "read_against", "normals_tier"}, (specs[tid]["default_filters"], columns))
    controls = [{"kind": "show", "buttons": [{"label": "These: {n}", "filters": report_config.parse_filter("a = x ; b != z")}, {"label": "All", "filters": {}}]}, {"kind": "box"}]
    cells = {"a": ["x", "x", "y", "x"], "b": ["z", "w", "w", "v"]}
    got = facts_beside.counted(controls, cells.__getitem__, 4)
    check("6 the number in the label is that of the rows the button shows", [b["label"] for b in got[0]["buttons"]] == ["These: 2", "All"] and controls[0]["buttons"][0]["label"] == "These: {n}", got)


def without(tmp):
    with zipfile.ZipFile(final_driver.ZIP) as zf:
        zf.extractall(tmp)
    case = tmp / "constructed_case"
    manifest = final_report.read_manifest(case / "report")
    handed = [p for name, of in sorted(manifest["rule_files"].items()) for p in ("--rule-file", f"{name}=rules/{of['file']}")]
    listed = (case / "inputs.tsv").read_text().splitlines(keepends=True)
    lines = [ln for ln in listed if not set(ln.rstrip("\n").split("\t")) & set(KINDS)]
    check("4 the example is handed the eleven files", len(listed) - len(lines) == 11, len(listed) - len(lines))
    (case / "less.tsv").write_text("".join(lines))

    def run(script, *more):
        return subprocess.run([sys.executable, str(REPO / "bin" / "report_builder" / script), *more, "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor")] + handed,
                              cwd=case, capture_output=True, text=True)
    done = run("build_report.py", "--case", manifest["case"], "--panel", manifest["panel"], "--inputs", "less.tsv", "--outdir", "built")
    if done.returncode:
        check("4 the report is built", False, done.stderr[-500:])
        return
    built, facts = final_report.read_manifest(case / "built"), {"hg38_one_piece", "hg38_all_in_one_piece", "alt_molecules", "alt_molecules_found", "whole_entry_deletion",
                                                                        "strand_reads", "normals_reads", "normals_word", "strand_line",
                                                                        "normals_list", "normals_class", "normals_keeps", "normals_left_out", "normals_low", "reads_low", "normals_verdict", "normals_view"}
    # the table of the verdicts is not there, and the table of the changes holds the segments against the run-mates alone
    against = {"normals_cnv", "cn_changes"}
    # the tier rests on one of the facts (events_at_the_place): these columns differ in the one event that lies at such a place
    rests = {"tier", "tier_rank", "known_place_doubt"}
    other = {t["id"]: t for t in built["tables"]}
    for t in manifest["tables"]:
        if t["status"] != "built" or t["id"] in against:
            continue
        full, _n = cells_of(case / "report", manifest, t["id"])
        bare, _n = cells_of(case / "built", built, t["id"])
        check(f"4 {t['id']}: every other cell is the same", {n: c for n, c in full.items() if n not in facts | rests} == {n: c for n, c in bare.items() if n not in facts | rests} and other[t["id"]]["rows"] == t["rows"],
              [n for n in full if n not in facts | rests and full[n] != bare.get(n)])
        for name in facts & set(bare):
            check(f"4 {t['id']}: {name} reads not counted", set(bare[name]) <= {NOT_COUNTED, "none", "not stated", "not applicable"} and NOT_COUNTED in bare[name], set(bare[name]))
    check("4 without the verdicts their table did not run", other["normals_cnv"]["status"] == "not run" and "read_against" not in other["cn_changes"]["columns"], other["normals_cnv"])
    here, there = cells_of(case / "report", manifest, "cn_changes")[0], cells_of(case / "built", built, "cn_changes")[0]
    segments = cells_of(case / "report", manifest, "gene_segments")[0]
    stands = {f"{r}:{a}-{b}" for r, a, b, seen, first in zip(*(segments[n] for n in ("region", "start", "end", "normals_view", "default_view"))) if (seen, first) == ("yes", "yes")}
    alone = {i for i, a in zip(here["change_id"], here["read_against"]) if a == "the run-mates only"}
    check("4 with them the table of the changes leaves out the segments that a verdict stands for, and nothing else",
          alone < set(there["change_id"]) and {i for i, a in zip(here["change_id"], here["read_against"]) if a != "the normals"} <= set(there["change_id"])
          and stands and set(there["change_id"]) - set(here["change_id"]) == stands, sorted(set(there["change_id"]) - set(here["change_id"])))
    events_at_the_place(case, manifest, run)
    path = next(case.glob("**/*.allele_molecules.tsv"))
    check("4 the check of the report as it was built", run("check_report.py", "--report", "report", "--inputs", "inputs.tsv").returncode == 0)
    path.write_text(re.sub(r"\b(\d+) molecules", r"9\1 molecules", path.read_text()))
    done = run("check_report.py", "--report", "report", "--inputs", "inputs.tsv")
    check("4 a fact that is not that of the file is found", done.returncode != 0 and "column alt_molecules: the cells are not those of the files of allele_molecules" in done.stdout + done.stderr,
          (done.stdout + done.stderr)[-600:])


def main():
    with tempfile.TemporaryDirectory(prefix="facts_beside_") as folder:
        units(Path(folder))
        starting(Path(folder))
        without(Path(folder))
    assets()
    page()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        sys.exit(final_driver.drive(*sys.argv[2:]))
    sys.exit(main())
