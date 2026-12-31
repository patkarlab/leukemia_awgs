#!/usr/bin/env python3
"""
test_report_builder.py

Builds the report of a constructed case and tests what was built, without a
browser:

  bin/report_builder/build_report.py    the builder
  bin/report_builder/igv_pages.py       the IGV pages of the report
  bin/report_builder/check_report.py    the check a pipeline run makes
  bin/report_builder/final_report.py    the final report without a browser
  bin/render_final_report.py            its command

The case and its asset tables are written here: two tabs, a table read from
one file with its pages named in the file, a table joined from two kinds of
file with its pages named by an index, and a table whose step did not run.
Every value is made up. No patient data. The files of other projects (the
IGV viewer, the stylesheet) are the repository's.

The builder
-----------
  1. the case builds and passes the check
  2. every cell of every source is in the page    read here from the data
                                                  files, not by the check
  3. every column of every source can be reached  it is a column of the page
  4. a table of two kinds of file                 says which file each row is
                                                  from; a column one file
                                                  lacks reads "not applicable"
  5. the starting view                            as the asset tables state,
                                                  and the rows counted by hand
  6. a table whose step did not run; a tab        in the page, with the reason
     without a table
  7. a link the builder fills                     the page of the index, or
                                                  the words for "no page"
The pages
---------
  8. the viewer                                   one copy, with its licence
  9. a page                                       loads that copy by a
                                                  relative path, asks no host
                                                  for a list of genomes, and
                                                  holds no internet address
 10. a page without the viewer                    carried as it is
 11. no file the builder wrote holds an address
What the builder refuses
------------------------
 12. two rows with one key; a listed column the source lacks; a link to a
     page not given; a page made for another viewer; a page that loads the
     viewer twice; a folder that is not empty; a kind that is not known; an
     index that names a row the sources lack, or gives one row two pages
The check
---------
 13. a report moved to another folder             passes
 14. a report that was changed after the build    fails, and says where
The page of a tool
------------------
 19. a table joined from two kinds of file,      each row names the page of
     its pages from two kinds, linked without     its own file, or says there
     a place of the genome                        is none; the page is carried
                                                  as it was given
A table without a file
----------------------
 20. a joined table one of whose kinds has no     built from the others, and
     file                                         names the part it lacks
     a table none of whose kinds has a file       not run, with the reason
     where the run states its conditions          the step that did not run
                                                  and each condition of it
                                                  that the run did not meet;
                                                  where it states none, or
                                                  all hold, the general words
     a state of the run that is not complete      refused
The final report
----------------
 15. the command's rows                           the rows the engine gives the
                                                  page, run under node on the
                                                  same report and selection
 16. a row that is gone, a cell that has          listed; --strict exits 1
     changed, a table the report lacks
 17. a selection of another case; a file that     refused
     is not a selection
 18. the page that comes out                      needs no other file and
                                                  holds no internet address

node is taken from REPORT_TEST_ENV/bin (default: the environment on the
laboratory's server) or from the path. Without node this test fails and says
so.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def general_labels():
    """The words every table of a report has, as the repository's asset
    table states them: a constructed folder of asset tables takes them
    over, so that it holds every word the builder asks for."""
    rows = []
    for line in (REPO / "assets" / "report_texts.tsv").read_text().splitlines():
        if line.startswith("label_"):
            rows.append(line.split("\t"))
    return rows
BUILDER = REPO / "bin" / "report_builder"
ENGINE = BUILDER / "assets" / "js" / "report_engine.js"
VENDOR = REPO / "assets" / "vendor"
sys.path.insert(0, str(BUILDER))
import check_report  # noqa: E402
import column_store  # noqa: E402
import final_report  # noqa: E402
import igv_pages  # noqa: E402
sys.path.insert(0, str(REPO / "bin"))
import igv_page_parts  # noqa: E402

DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
CASE = "CASE_ONE"
NO_PAGE = "no page drawn"
ADDRESS = re.compile(r"https?://")
WARNED = re.compile(r'<ul class="fr-warning"[^>]*>(.*?)</ul>', re.S)

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip())


def find_node():
    env = os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV)
    for candidate in (Path(env) / "bin" / "node", shutil.which("node")):
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def write_tsv(path, header, rows, notes=()):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        for note in notes:
            fh.write(note + "\n")
        fh.write("\t".join(header) + "\n")
        for row in rows:
            fh.write("\t".join(str(c) for c in row) + "\n")
    return path


def read_tsv(path):
    """A source read the plain way: (header, rows)."""
    with open(path, newline="") as fh:
        lines = [ln.rstrip("\r\n") for ln in fh if not ln.startswith("#")]
    return lines[0].split("\t"), [ln.split("\t") for ln in lines[1:]]


# --------------------------------------------------------------------------
# the constructed asset tables
# --------------------------------------------------------------------------

def write_assets(folder):
    write_tsv(folder / "report_tabs.tsv", ["tab", "order", "title", "first", "empty"], [
        ["events", 1, "Events", "yes", "No table of events was given."],
        ["notes", 2, "Notes", "no", "This tab holds no table yet."]])
    write_tsv(folder / "report_inputs.tsv",
              ["kind", "scope", "path", "step", "required", "use", "tabs"], [
        ["events_table", "case", "made/{id}.events.tsv", "MAKE_EVENTS", "yes", "table", "events"],
        ["repeats_one", "case", "made/{id}.*.repeats_one.tsv", "MAKE_REPEATS", "no", "table", "events"],
        ["repeats_two", "case", "made/{id}.*.repeats_two.tsv", "MAKE_REPEATS", "no", "table", "events"],
        ["event_pages", "case", "pages/{id}/events/*", "DRAW_EVENTS", "no", "pages", "events"],
        ["repeat_pages", "case", "pages/{id}/repeats/*", "DRAW_REPEATS", "no", "pages", "events"],
        ["later_table", "case", "made/{id}.later.tsv", "MAKE_LATER", "no", "table", "events"]])
    write_tsv(folder / "report_words.tsv", ["word", "meaning"], [
        ["not assessed", "the step could not judge"],
        ["not applicable", "the column does not apply"],
        ["not counted", "nothing was counted"]])
    write_tsv(folder / "report_texts.tsv", ["text", "wording"], [
        ["final_statement", "This report proposes and signs off nothing."],
        ["no_page", NO_PAGE],
        ["nothing_of_tab", "Nothing of this tab is in this report"],
        ["not_run", "no file of this kind was given"]] + general_labels())
    write_tsv(folder / "report_tables.tsv",
              ["table", "tab", "order", "title", "kinds", "key_columns", "default_filter",
               "default_sort", "igv_pages", "about"], [
        ["events", "events", 1, "Events", "events_table", "event_id",
         "shown = yes; reads >= 3", "reads:desc", "igv/events=event_pages", "One row per event."],
        ["repeats", "events", 2, "Repeats", "repeats_one|repeats_two", "table_part|name|start",
         "grade = high", "none", "igv/repeats=repeat_pages", "One row per repeat."],
        ["later", "events", 3, "Later", "later_table", "id", "none", "none", "none",
         "A table whose step did not run."]])
    write_tsv(folder / "report_columns.tsv",
              ["table", "column", "order", "label", "shown", "final_report", "compared", "link", "meaning"], [
        ["events", "kind", 1, "Type", "yes", "yes", "result", "none", "The type of the event."],
        ["events", "chrom", 2, "Chromosome", "yes", "yes", "result", "none", "Where it lies."],
        ["events", "pos", 3, "Position", "yes", "yes", "wording", "none", "Where it lies."],
        ["events", "reads", 4, "Reads", "yes", "yes", "result", "none", "Reads that show it."],
        ["events", "page_a", 5, "IGV A", "yes", "no", "result",
         "pages:igv/events; locus:chrom,pos; text:open", "The page of the event."],
        ["repeats", "name", 1, "Name", "yes", "yes", "result", "none", "The name of the repeat."],
        ["repeats", "start", 2, "Start", "yes", "yes", "result", "none", "Where it starts."],
        ["repeats", "grade", 3, "Grade", "yes", "no", "result", "none", "How well it is shown."],
        ["repeats", "page", 4, "IGV", "yes", "no", "result",
         "pages:igv/repeats; locus:chrom,start; text:open", "The page of the repeat."],
        ["later", "id", 1, "Id", "yes", "yes", "result", "none", "The id of the row."]])


# --------------------------------------------------------------------------
# the case, made up
# --------------------------------------------------------------------------

EVENT_HEADER = ["event_id", "kind", "chrom", "pos", "reads", "shown", "page_a", "remark", "extra"]
EVENTS = [
    # in the starting view: shown = yes and reads >= 3 (a cell without a number is kept)
    ["E1", "TRA", "ctgA", "1200", "24", "yes", "E1.A.html", "a remark", "x"],
    ["E2", "INV", "ctgB", "300", "3", "yes", "E2.A.html", "", "x"],
    ["E3", "DEL", "ctgA", "88000", "not counted", "yes", "", "", "y"],
    ["E4", "TRA", "ctg<b>C", "5", "110", "yes", "E4.A.html", "an \u2192 arrow and \"quotes\"", "x"],
    # not in the starting view
    ["E5", "DEL", "ctgA", "900", "2", "yes", "", "", "y"],
    ["E6", "DUP", "ctgB", "17", "40", "no", "", "", "x"],
    ["E7", "INV", "ctgC", "4500", "not counted", "no", "", "<b>not markup</b>", "x"],
    ["E8", "TRA", "ctgA", "61", "1", "no", "", "", "x"],
]
EVENTS_IN_VIEW = ["E4", "E1", "E2", "E3"]           # reads descending, the word last
ONE_HEADER = ["name", "chrom", "start", "length", "grade"]
ONE = [["R1", "ctgA", "100", "60", "high"], ["R2", "ctgA", "160", "45", "low"],
       ["R3", "ctgB", "9000", "12", "low"]]
TWO_HEADER = ["name", "chrom", "start", "grade", "strand"]
TWO = [["R1", "ctgC", "700", "high", "+"], ["R9", "ctgC", "7100", "low", "-"]]


def igv_page(version, name, twice=False):
    """A page of the shape igv-reports writes: the viewer from an internet
    address, the options of the viewer in one object."""
    tag = f'<script src="https://cdn.jsdelivr.net/npm/igv@{version}/dist/igv.min.js"></script>\n'
    return ("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\">\n<title>" + name + "</title>\n"
            + tag * (2 if twice else 1)
            + "</head><body><div id=\"igvDiv\"></div>\n<script>\n"
              "    // made the way https://example.org/the-tool-that-writes-pages does\n"
              "    const options = {\n"
              "                reference: {id: \"made_up\", fastaURL: \"data:text/plain,ACGT\"},\n"
              "                locus: \"ctgA:1-100\"\n"
              "    };\n"
              "    igv.createBrowser(document.getElementById(\"igvDiv\"), options);\n"
              "</script></body></html>\n")


def with_reads(page, header):
    """A page with one session more: an alignment track that packs reads
    with the header given (no read behind it), written the way igv-reports
    writes the sessions of a page."""
    reads = (igv_page_parts.BAM_MAGIC + len(header).to_bytes(4, "little") + header
             + (0).to_bytes(4, "little"))
    session = {"locus": "ctgA:1-100",
               "tracks": [{"type": "alignment", "name": "reads",
                           "url": igv_page_parts.to_address(igv_page_parts.bgzf(reads))}]}
    packed = {"0": igv_page_parts.to_address(igv_page_parts.gzip_text(json.dumps(session)))}
    return page.replace("</body>", "<script>\n    const sessionDictionary = "
                        + json.dumps(packed) + "\n</script>\n</body>", 1)


def write_case(root, version):
    """The files of the case as a run would publish them, and its inputs
    file. Returns {name: path} of the things the tests change."""
    made, pages = root / "made", root / "pages" / CASE
    events = write_tsv(made / f"{CASE}.events.tsv", EVENT_HEADER, EVENTS,
                       notes=["# a note of the step that wrote the table", "# and a second one"])
    one = write_tsv(made / f"{CASE}.left.repeats_one.tsv", ONE_HEADER, ONE)
    two = write_tsv(made / f"{CASE}.right.repeats_two.tsv", TWO_HEADER, TWO)
    (pages / "events").mkdir(parents=True)
    (pages / "repeats").mkdir(parents=True)
    event_pages = []
    for name in ("E1.A.html", "E2.A.html", "E4.A.html"):
        (pages / "events" / name).write_text(igv_page(version, name))
        event_pages.append(pages / "events" / name)
    listing = pages / "events" / f"{CASE}.events.html"
    listing.write_text("<!DOCTYPE html>\n<html><body><p>The pages of the case.</p>"
                       "<a href=\"E1.A.html\">E1</a></body></html>\n")
    event_pages.append(listing)
    repeat_pages = []
    for name in ("window_1.html", "window_2.html"):
        (pages / "repeats" / name).write_text(igv_page(version, name))
        repeat_pages.append(pages / "repeats" / name)
    index = write_tsv(pages / "repeats" / f"{CASE}.repeats.pages.tsv", ["file", "row", "page"], [
        [one.name, 1, "window_1.html"], [one.name, 2, "window_1.html"],
        [two.name, 1, "window_2.html"]])
    inputs = [("events_table", events), ("repeats_one", one), ("repeats_two", two)]
    inputs += [("event_pages", p) for p in event_pages]
    inputs += [("repeat_pages", p) for p in repeat_pages + [index]]
    write_inputs(root / "inputs.tsv", inputs)
    return {"events": events, "one": one, "two": two, "index": index, "inputs": inputs,
            "event_page": event_pages[0], "pages": pages}


def write_inputs(path, inputs):
    write_tsv(path, ["kind", "path"], [[k, p] for k, p in inputs])
    return path


def run(script, *args):
    return subprocess.run([sys.executable, str(script)] + [str(a) for a in args],
                          capture_output=True, text=True)


def build(inputs, assets, out, case=CASE, *more):
    return run(BUILDER / "build_report.py", "--case", case, "--panel", "made_up_panel",
               "--inputs", inputs, "--assets", assets, "--vendor", VENDOR, "--outdir", out, *more)


def gate(report, inputs, assets, case=CASE):
    return run(BUILDER / "check_report.py", "--report", report, "--inputs", inputs,
               "--assets", assets, "--vendor", VENDOR, "--case", case)


def change_manifest(report, change):
    path = report / "data" / "manifest.js"
    manifest = final_report.read_manifest(report)
    change(manifest)
    path.write_text(final_report.MANIFEST_CALL + json.dumps(manifest, indent=1) + ");\n")


def table_of(manifest, tid):
    return next(t for t in manifest["tables"] if t["id"] == tid)


HARNESS = r"""
const E = require(process.argv[2]);
const fs = require("fs"), path = require("path");
const report = process.argv[3];
const selections = JSON.parse(fs.readFileSync(process.argv[4], "utf8"));
let manifest = null;
const payloads = {};
global.REPORT_DATA = {
  manifest: m => { manifest = m; },
  columns: (id, columns) => { payloads[id] = Object.assign(payloads[id] || {}, columns); }
};
eval(fs.readFileSync(path.join(report, "data", "manifest.js"), "utf8"));
const specs = manifest.tables.filter(t => t.status === "built"), tables = {};
specs.forEach(spec => {
  const files = [];
  spec.key.concat(spec.final_columns).forEach(n => { if (files.indexOf(spec.files[n]) < 0) { files.push(spec.files[n]); } });
  files.forEach(f => { eval(fs.readFileSync(path.join(report, "data", f), "utf8")); });
  const t = new E.Table({ id: spec.id, rows: spec.rows, columns: spec.columns, key: spec.key });
  spec.key.concat(spec.final_columns).forEach(n => {
    if (!t.has(n)) { t.add(E.Column.fromPayload(n, payloads[spec.id][n], spec.rows, { words: manifest.words })); }
  });
  tables[spec.id] = t;
});
const out = selections.map(data => {
  const selection = E.Selection.fromJSON(data, { case: manifest.case });
  return { model: E.finalReport(tables, specs, selection), count: selection.count() };
});
process.stdout.write(JSON.stringify(out));
"""


def main():
    node = find_node()
    check("node is there to run the engine (REPORT_TEST_ENV, or node on the path)",
          node is not None, f"looked in {os.environ.get('REPORT_TEST_ENV', DEFAULT_ENV)}/bin")
    viewer = igv_pages.vendored(VENDOR)["igv.js"]
    version = viewer["version"]

    with tempfile.TemporaryDirectory(prefix="report_builder_") as tmp:
        tmp = Path(tmp)
        assets = tmp / "assets"
        assets.mkdir()
        write_assets(assets)
        case = write_case(tmp / "run", version)
        inputs = tmp / "run" / "inputs.tsv"
        report = tmp / "built" / CASE

        # ---- 1 ----------------------------------------------------------------
        done = build(inputs, assets, report)
        check("1 the case builds", done.returncode == 0, done.stderr[-600:])
        if done.returncode != 0:
            return finish()
        checked = gate(report, inputs, assets)
        check("1 the built report passes the check",
              checked.returncode == 0 and "passed" in checked.stdout,
              checked.stdout[-800:] + checked.stderr[-400:])
        manifest = final_report.read_manifest(report)
        events, repeats, later = (table_of(manifest, t) for t in ("events", "repeats", "later"))
        check("1 the manifest names the case, the panel and a build",
              manifest["case"] == CASE and manifest["panel"] == "made_up_panel"
              and re.fullmatch(r"[0-9a-f]{12}", manifest["build"]) is not None)
        again = build(inputs, assets, tmp / "built" / "again")
        check("1 the same files give the same build",
              again.returncode == 0
              and final_report.read_manifest(tmp / "built" / "again")["build"] == manifest["build"])

        # ---- 2, 3 -------------------------------------------------------------
        cells = column_store.read_columns(report / "data", "events", events["files"], events["rows"])
        header, rows = read_tsv(case["events"])
        check("2 events: as many rows as the source", events["rows"] == len(rows) == len(EVENTS))
        check("2 events: every cell of the source, in its order",
              all(cells[name] == [r[i] for r in rows] for i, name in enumerate(header)))
        check("3 events: every column of the source is a column of the page, in its order",
              events["columns"] == header and events["sources"][0]["columns"] == header)
        check("2 events: the notes of the source are kept",
              events["notes"] == ["# a note of the step that wrote the table", "# and a second one"])
        check("2 events: the source is recorded with its checksum",
              events["sources"] == [{"kind": "events_table", "file": case["events"].name,
                                     "rows": len(EVENTS), "columns": header,
                                     "sha256": column_store.sha256_file(case["events"])}])
        check("2 events: no column was added to a table of one file", events["added"] == [])

        # ---- 4 ----------------------------------------------------------------
        joined = column_store.read_columns(report / "data", "repeats", repeats["files"],
                                           repeats["rows"])
        check("4 repeats: the rows of both files, the first kind first",
              repeats["rows"] == len(ONE) + len(TWO)
              and joined["name"] == [r[0] for r in ONE] + [r[0] for r in TWO])
        check("3 repeats: every column of both sources is a column of the page",
              set(ONE_HEADER) | set(TWO_HEADER) <= set(repeats["columns"]))
        check("4 repeats: each row says which kind of file it is from",
              joined["table_part"] == ["repeats_one"] * len(ONE) + ["repeats_two"] * len(TWO))
        check("4 repeats: and which file, by the part of its name the kind leaves open",
              joined["source_label"] == ["left"] * len(ONE) + ["right"] * len(TWO),
              str(joined["source_label"]))
        check("4 repeats: a column one file lacks reads 'not applicable' on its rows",
              joined["length"] == [r[3] for r in ONE] + ["not applicable"] * len(TWO)
              and joined["strand"] == ["not applicable"] * len(ONE) + [r[4] for r in TWO])
        check("4 repeats: the columns the builder added are named as added",
              repeats["added"] == ["table_part", "source_label", "page"], str(repeats["added"]))
        check("2 repeats: every cell of both sources",
              all(joined[n][:len(ONE)] == [r[i] for r in ONE] for i, n in enumerate(ONE_HEADER))
              and all(joined[n][len(ONE):] == [r[i] for r in TWO] for i, n in enumerate(TWO_HEADER)))

        # ---- 5 ----------------------------------------------------------------
        check("5 events: the starting filter of the asset table",
              events["default_filters"] == {
                  "shown": {"kind": "in", "values": ["yes"]},
                  "reads": {"kind": "range", "min": 3, "max": None, "words": "keep"}},
              str(events["default_filters"]))
        check("5 events: the starting sort", events["default_sort"] == [{"column": "reads", "dir": "desc"}])
        check("5 events: the starting columns, the columns of the final report, the labels",
              events["default_columns"] == ["kind", "chrom", "pos", "reads", "page_a"]
              and events["final_columns"] == ["kind", "chrom", "pos", "reads"]
              and events["labels"]["kind"] == "Type" and events["labels"]["page_a"] == "IGV A")
        check("5 events: the starting view shows the rows counted by hand",
              events["default_rows"] == len(EVENTS_IN_VIEW), str(events["default_rows"]))
        check("5 repeats: its starting view", repeats["default_rows"] == 2
              and repeats["default_sort"] == [] and repeats["key"] == ["table_part", "name", "start"])
        check("5 every row has a key of its own",
              len(set(cells["event_id"])) == len(EVENTS)
              and len({(a, b, c) for a, b, c in zip(joined["table_part"], joined["name"],
                                                    joined["start"])}) == repeats["rows"])

        # ---- 6 ----------------------------------------------------------------
        page = (report / "index.html").read_text()
        check("6 a table whose step did not run is in the report, with the reason",
              later["status"] == "not run" and "later_table" in later["reason"]
              and "no file of this kind was given" in later["reason"], str(later))
        check("6 and the page says so", later["reason"] in page
              and '<div class="rt" data-table="later">' not in page)
        check("6 every tab is in the tab bar, in its order",
              re.findall(r'<a class="cr-tablink" href="#tab=([a-z_]+)"', page) == ["events", "notes"])
        check("6 a tab without a table says what the asset table gives it to say",
              "This tab holds no table yet." in page)
        check("6 a built table has its frame", '<div class="rt" data-table="events">' in page
              and '<div class="rt" data-table="repeats">' in page)

        # ---- 7 ----------------------------------------------------------------
        check("7 a link the builder fills: the page of the index, or the words for none",
              joined["page"] == ["window_1.html", "window_1.html", NO_PAGE, "window_2.html", NO_PAGE],
              str(joined["page"]))
        check("7 a link the source holds is kept as it is",
              cells["page_a"] == [r[6] for r in EVENTS])
        check("7 the link of a column: its folder, its locus, its words",
              events["links"]["page_a"] == {"folder": "igv/events", "chromosome": "chrom",
                                            "positions": ["pos"], "text": "open", "none": NO_PAGE},
              str(events["links"]))
        check("7 the pages of a table are named in the manifest",
              events["pages"]["count"] == 4 and repeats["pages"]["count"] == 2
              and repeats["pages"]["names"] == ["window_1.html", "window_2.html"])

        # ---- 8-11 -------------------------------------------------------------
        copy = report / "igv" / "viewer" / Path(viewer["file"]).name
        check("8 one copy of the viewer, the repository's file",
              copy.is_file() and column_store.sha256_file(copy) == viewer["sha256"]
              and len(list(report.rglob(copy.name))) == 1)
        check("8 with its licence", (report / "igv" / "viewer" / "LICENSE").is_file())
        check("8 the manifest names the viewer, its version and its checksum",
              manifest["viewer"] == {"file": f"igv/viewer/{copy.name}", "version": version,
                                     "licence": viewer["licence"], "sha256": viewer["sha256"]})
        rewritten = (report / "igv" / "events" / "E1.A.html").read_text()
        check("9 a page loads the report's copy of the viewer by a relative path",
              f'<script src="../../igv/viewer/{copy.name}">' in rewritten
              and "cdn.jsdelivr.net" not in rewritten.split("<body>")[0])
        check("9 the path leads to the copy",
              (report / "igv" / "events" / f"../../igv/viewer/{copy.name}").resolve() == copy.resolve())
        check("9 a page tells the viewer to ask no host for a list of genomes",
              rewritten.count("loadDefaultGenomes: false") == 1
              and rewritten.index("const options = {") < rewritten.index("loadDefaultGenomes: false")
              < rewritten.index("reference:"))
        check("9 a page holds no internet address", ADDRESS.search(rewritten) is None)
        check("9 the address it lost is recorded, without its scheme",
              events["pages"]["addresses_dropped"]
              == ["example.org/the-tool-that-writes-pages"], str(events["pages"]))
        check("9 the rest of the page is as it was",
              rewritten.replace(igv_pages.NO_GENOME_LIST, "")
              .replace(f"../../igv/viewer/{copy.name}",
                       f"cdn.jsdelivr.net/npm/igv@{version}/dist/igv.min.js")
              == case["event_page"].read_text().replace("https://", ""))
        listing = report / "igv" / "events" / f"{CASE}.events.html"
        check("10 a page without the viewer is carried as it is",
              listing.read_text() == (case["pages"] / "events" / listing.name).read_text())
        check("10 an index of pages is not carried as a page",
              not list(report.rglob("*.pages.tsv")))
        holders = [rel for rel, path in check_report.own_files(report)
                   if rel.endswith(check_report.TEXT_SUFFIXES) and ADDRESS.search(path.read_text())]
        check("11 no file the builder wrote holds an internet address", holders == [], str(holders))
        check("11 the files of other projects are recorded with their source, without a scheme",
              all(not ADDRESS.search(p["source"]) and p["sha256"] for p in manifest["other_projects"])
              and len(manifest["other_projects"]) >= 2)

        # ---- 12 ---------------------------------------------------------------
        number = [0]

        def refused(name, expect, inputs_now=None, assets_now=None, out=None, prepare=None):
            number[0] += 1
            work = tmp / f"refused_{number[0]}"
            run_copy = work / "run"
            shutil.copytree(tmp / "run", run_copy)
            moved = [(k, run_copy / p.relative_to(tmp / "run")) for k, p in case["inputs"]]
            if prepare:
                moved = prepare(run_copy, moved) or moved
            file = write_inputs(run_copy / "inputs.tsv", moved) if inputs_now is None else inputs_now(run_copy)
            target = out or (work / "report")
            done = build(file, assets_now or assets, target)
            check(f"12 refused: {name}",
                  done.returncode == 1 and expect in done.stderr, done.stderr[-300:])
            if out is None:
                check(f"12 refused: {name}: no page is written",
                      not (target / "index.html").exists())

        def two_rows_one_key(run_copy, moved):
            path = run_copy / "made" / f"{CASE}.events.tsv"
            write_tsv(path, EVENT_HEADER, EVENTS + [["E2", "DEL", "ctgA", "7", "9", "no", "", "", "z"]])

        refused("two rows with one key", "have the same key 'E2'", prepare=two_rows_one_key)

        def column_gone(run_copy, moved):
            path = run_copy / "made" / f"{CASE}.events.tsv"
            keep = [i for i, n in enumerate(EVENT_HEADER) if n != "kind"]
            write_tsv(path, [EVENT_HEADER[i] for i in keep], [[r[i] for i in keep] for r in EVENTS])

        refused("a listed column the source lacks", "column of report_columns.tsv kind",
                prepare=column_gone)

        def page_not_given(run_copy, moved):
            return [(k, p) for k, p in moved if p.name != "E2.A.html"]

        refused("a link to a page that was not given", "page(s) that were not given",
                prepare=page_not_given)

        def other_viewer(run_copy, moved):
            (run_copy / "pages" / CASE / "events" / "E1.A.html").write_text(
                igv_page("0.0.1", "E1.A.html"))

        refused("a page made for another version of the viewer", "the page asks for igv.min.js 0.0.1",
                prepare=other_viewer)

        def viewer_twice(run_copy, moved):
            (run_copy / "pages" / CASE / "events" / "E1.A.html").write_text(
                igv_page(version, "E1.A.html", twice=True))

        refused("a page that loads the viewer twice", "loads the viewer 2 times", prepare=viewer_twice)

        def unknown_kind(run_copy):
            return write_inputs(run_copy / "inputs.tsv",
                                [("a_kind_not_known", run_copy / "made" / f"{CASE}.events.tsv")])

        refused("a kind the asset table does not know", "no kind a_kind_not_known",
                inputs_now=unknown_kind)

        def file_gone(run_copy):
            return write_inputs(run_copy / "inputs.tsv",
                                [("events_table", run_copy / "made" / "not_there.tsv")])

        refused("a file that is not there", "not a file", inputs_now=file_gone)

        def stray_row(run_copy, moved):
            write_tsv(run_copy / "pages" / CASE / "repeats" / f"{CASE}.repeats.pages.tsv",
                      ["file", "row", "page"], [[case["one"].name, 9, "window_1.html"]])

        refused("an index that names a row the sources lack", "row(s) that are not in its sources",
                prepare=stray_row)

        def two_pages(run_copy, moved):
            write_tsv(run_copy / "pages" / CASE / "repeats" / f"{CASE}.repeats.pages.tsv",
                      ["file", "row", "page"], [[case["one"].name, 1, "window_1.html"],
                                                [case["one"].name, 1, "window_2.html"]])

        refused("an index that gives one row two pages", "two pages for row 1", prepare=two_pages)

        def page_of_index_not_given(run_copy, moved):
            return [(k, p) for k, p in moved if p.name != "window_2.html"]

        refused("an index that names a page that was not given", "page(s) that were not given",
                prepare=page_of_index_not_given)

        occupied = tmp / "occupied"
        occupied.mkdir()
        (occupied / "something.txt").write_text("already here\n")
        refused("a folder that is not empty", "is not empty", out=occupied)
        check("12 and what was in the folder is still there",
              sorted(p.name for p in occupied.iterdir()) == ["something.txt"])

        # ---- 13 ---------------------------------------------------------------
        elsewhere = tmp / "moved" / "deeper" / "another_name"
        elsewhere.parent.mkdir(parents=True)
        shutil.copytree(report, elsewhere)
        shutil.rmtree(report)
        checked = gate(elsewhere, inputs, assets)
        check("13 the report passes the check in another folder, the first one gone",
              checked.returncode == 0 and "passed" in checked.stdout, checked.stdout[-600:])
        report = elsewhere

        # ---- 14 ---------------------------------------------------------------
        def tampered(name, change, expect, inputs_now=None, case_now=CASE):
            number[0] += 1
            copy_of = tmp / f"tampered_{number[0]}"
            shutil.copytree(report, copy_of)
            change(copy_of)
            done = gate(copy_of, inputs_now or inputs, assets, case_now)
            check(f"14 the check fails: {name}",
                  done.returncode == 1 and expect in done.stdout + done.stderr,
                  (done.stdout + done.stderr)[-500:])

        def cell_changed(copy_of):
            table = column_store.read_source(case["events"])
            table.values[table.names.index("reads")][0] = "25"
            column_store.write_columns(table, "events", copy_of / "data")

        tampered("a cell is not the cell of the source", cell_changed,
                 "column reads: the cells of the page are not the cells of the source")

        def row_gone(copy_of):
            write_tsv(tmp / "short.tsv", EVENT_HEADER, EVENTS[:-1])
            column_store.write_columns(column_store.read_source(tmp / "short.tsv"), "events",
                                       copy_of / "data")
            change_manifest(copy_of, lambda m: table_of(m, "events").update(rows=len(EVENTS) - 1))

        tampered("a row of the source is not in the page", row_gone,
                 "7 rows in the page, 8 in the sources")

        def column_dropped(copy_of):
            keep = [i for i, n in enumerate(EVENT_HEADER) if n != "extra"]
            write_tsv(tmp / "narrow.tsv", [EVENT_HEADER[i] for i in keep],
                      [[r[i] for i in keep] for r in EVENTS])
            files = column_store.write_columns(column_store.read_source(tmp / "narrow.tsv"),
                                               "events", copy_of / "data")
            change_manifest(copy_of, lambda m: table_of(m, "events").update(
                files=files, columns=[n for n in EVENT_HEADER if n != "extra"]))

        tampered("a column of the source cannot be reached", column_dropped,
                 "column extra of the source is not in the page")
        tampered("the starting filter is not the asset table's",
                 lambda c: change_manifest(c, lambda m: table_of(m, "events").update(
                     default_filters={"shown": {"kind": "in", "values": ["yes"]}})),
                 "default_filters is not what the asset tables state")
        tampered("the starting columns are not the asset table's",
                 lambda c: change_manifest(c, lambda m: table_of(m, "events").update(
                     default_columns=["kind"])),
                 "default_columns is not what the asset tables state")
        tampered("the count of the starting view is wrong",
                 lambda c: change_manifest(c, lambda m: table_of(m, "events").update(default_rows=5)),
                 "the starting view shows 4 rows")
        tampered("a table is left out",
                 lambda c: change_manifest(c, lambda m: m["tables"].pop()), "tables: the report holds")
        tampered("a tab is left out of the page",
                 lambda c: (c / "index.html").write_text((c / "index.html").read_text().replace(
                     '<a class="cr-tablink" href="#tab=notes"', '<a class="cr-tablink" href="#tab=gone"')),
                 "its tab bar is")
        tampered("the page holds an internet address",
                 lambda c: (c / "index.html").write_text((c / "index.html").read_text().replace(
                     "</body>", '<img src="https://example.org/pixel.png"></body>')),
                 "index.html: holds an internet address")
        tampered("the page refers to a file that is not there",
                 lambda c: (c / "assets" / "css" / "report.css").unlink(),
                 "which is not there")
        tampered("a page of the case is not in the report",
                 lambda c: (c / "igv" / "events" / "E2.A.html").unlink(),
                 "4 page(s) were given, 3 are in igv/events")
        tampered("a page loads a copy of the viewer that is not the report's one",
                 lambda c: [shutil.copyfile(c / "igv" / "viewer" / copy.name,
                                            c / "igv" / "events" / copy.name),
                            (c / "igv" / "events" / "E1.A.html").write_text(
                                (c / "igv" / "events" / "E1.A.html").read_text().replace(
                                    "../../igv/viewer/", ""))],
                 "loads its viewer from")
        tampered("a page does not tell the viewer to ask no host",
                 lambda c: (c / "igv" / "events" / "E1.A.html").write_text(
                     (c / "igv" / "events" / "E1.A.html").read_text().replace(
                         "loadDefaultGenomes: false", "loadDefaultGenomes: true")),
                 "ask no host for a list")
        first_page = report / "igv" / "events" / "E1.A.html"
        plain_header = b"@HD\tVN:1.6\tSO:coordinate\n@SQ\tSN:ctgA\tLN:100\n"
        clean = check_report.Problems()
        check_report.check_packed("a page", with_reads(first_page.read_text(), plain_header),
                                  igv_page_parts.machine_roots(), clean)
        check("14 (a page that packs reads without a program line passes the check of its parts)",
              clean == [], str(clean))
        tampered("the reads a page packs hold a program line in their header",
                 lambda c: (c / "igv" / "events" / "E1.A.html").write_text(with_reads(
                     (c / "igv" / "events" / "E1.A.html").read_text(),
                     plain_header + b"@PG\tID:tool\tPN:tool\tCL:tool -o reads.bam\n")),
                 "igv/events/E1.A.html: the header of the reads it packs holds @PG lines")
        tampered("the reads a page packs hold a comment line in their header",
                 lambda c: (c / "igv" / "events" / "E1.A.html").write_text(with_reads(
                     (c / "igv" / "events" / "E1.A.html").read_text(),
                     plain_header + b"@CO\ta remark\n")),
                 "igv/events/E1.A.html: the header of the reads it packs holds @CO lines")
        roots = igv_page_parts.machine_roots()
        check("14 (this machine has folders at its top to look for)", bool(roots), str(roots))
        if roots:
            here = f"/{roots[0]}/made_up_place/reads.bam"
            tampered("the header of the reads a page packs holds a path of the machine",
                     lambda c: (c / "igv" / "events" / "E1.A.html").write_text(with_reads(
                         (c / "igv" / "events" / "E1.A.html").read_text(),
                         plain_header + f"@RG\tID:one\tDS:{here}\n".encode())),
                     f"igv/events/E1.A.html: holds a path of the machine ('{here}')")
            tampered("a page holds a path of the machine as it is",
                     lambda c: (c / "igv" / "events" / "E2.A.html").write_text(
                         (c / "igv" / "events" / "E2.A.html").read_text().replace(
                             "</body>", f"<!-- drawn from {here} --></body>")),
                     f"igv/events/E2.A.html: holds a path of the machine ('{here}')")
        tampered("the viewer is not the repository's file",
                 lambda c: (c / "igv" / "viewer" / copy.name).write_text("// another file\n"),
                 "is not the file the manifest records")
        tampered("a script of the page is not the repository's file",
                 lambda c: [(c / "assets" / "js" / "report_page.js").write_text("// another\n"),
                            change_manifest(c, lambda m: m["carried"].update(
                                {"assets/js/report_page.js": column_store.sha256_file(
                                    c / "assets" / "js" / "report_page.js")}))],
                 "assets/js/report_page.js: is not the repository's file")
        tampered("a link cell is not the page the index gives",
                 lambda c: column_store.write_columns(
                     relinked(column_store.read_columns(c / "data", "repeats", repeats["files"],
                                                        repeats["rows"]), repeats["columns"]),
                     "repeats", c / "data"),
                 "column page: its cells are not the pages the index gives")
        tampered("the report is of another case", lambda c: None,
                 "the report is of case CASE_ONE, not CASE_TWO", case_now="CASE_TWO")
        tampered("the folder is not a report",
                 lambda c: (c / "data" / "manifest.js").unlink(), "not a built report")
        fewer = write_inputs(tmp / "fewer.tsv", [(k, p) for k, p in case["inputs"]
                                                 if k != "events_table"])
        tampered("a table is built from a file that was not given", lambda c: None,
                 "no file of its kinds was given", inputs_now=fewer)

        # ---- 15-18 ------------------------------------------------------------
        def entry(table, key, cells=None):
            return {"key": key, "cells": cells or {}}

        def selection(tables, case_name=CASE, build_id=None):
            return {"format": final_report.FORMAT, "case": case_name,
                    "build": manifest["build"] if build_id is None else build_id,
                    "saved": "a made-up moment", "choices": {}, "tables": tables}

        clean = selection({
            "events": [entry("events", "E4", {"kind": "TRA", "chrom": "ctg<b>C", "pos": "5", "reads": "110"}),
                       entry("events", "E1", {"kind": "TRA", "reads": "24"})],
            "repeats": [entry("repeats", "repeats_two|R1|700", {"name": "R1", "start": "700"})]})
        stale = selection({
            "events": [entry("events", "E2", {"kind": "INV", "reads": "30"}),
                       entry("events", "E99", {"kind": "TRA"}),
                       entry("events", "E1", {"kind": "TRA", "pos": "another wording"}),
                       entry("events", "E2", {"kind": "DEL", "reads": "3"})],
            "a_table_not_held": [entry("x", "k2"), entry("x", "k1")],
            "later": [entry("later", "L1")]}, build_id="0123456789ab")
        chosen = {"clean": clean, "stale": stale, "empty": selection({})}
        for name, data in chosen.items():
            (tmp / f"{name}.selection.json").write_text(json.dumps(data))

        models = {}
        for name in chosen:
            done = run(REPO / "bin" / "render_final_report.py", "--report", report,
                       "--selection", tmp / f"{name}.selection.json",
                       "--out", tmp / "final" / f"{name}.html",
                       "--model", tmp / "final" / f"{name}.json")
            check(f"15 the command writes the final report ({name})", done.returncode == 0,
                  done.stderr[-400:])
            models[name] = json.loads((tmp / "final" / f"{name}.json").read_text()) \
                if done.returncode == 0 else None

        sections = models["clean"]["sections"]
        check("15 the included rows of each table, in the order of its starting sort "
              "(most reads first), not of the source",
              [s["table"] for s in sections] == ["events", "repeats"]
              and [r["key"] for r in sections[0]["rows"]] == ["E4", "E1"]
              and [r["key"] for r in sections[1]["rows"]] == ["repeats_two|R1|700"],
              str(sections))
        check("15 with the columns marked for the final report, as the tables hold them now",
              sections[0]["columns"] == [{"name": "kind", "label": "Type"},
                                         {"name": "chrom", "label": "Chromosome"},
                                         {"name": "pos", "label": "Position"},
                                         {"name": "reads", "label": "Reads"}]
              and sections[0]["rows"][1]["cells"] == ["TRA", "ctgA", "1200", "24"])
        check("15 nothing gone, nothing changed",
              models["clean"]["missing"] == [] and models["clean"]["changed"] == [])
        check("15 a selection of no rows gives a report of no rows",
              models["empty"] == {"choices": [], "sections": [], "signatures": [], "risk": [], "missing": [],
                                  "changed": [], "not_chosen": [], "filters": [], "bar": [],
                                  "case_interpretation": "",
                                  "signed": {"diagnosis": "", "reviewer": "", "date": ""}})

        if node is not None:
            (tmp / "harness.js").write_text(HARNESS)
            (tmp / "selections.json").write_text(json.dumps(list(chosen.values())))
            done = subprocess.run([node, str(tmp / "harness.js"), str(ENGINE), str(report),
                                   str(tmp / "selections.json")], capture_output=True, text=True)
            check("15 the engine reads the report's data files under node", done.returncode == 0,
                  done.stderr[-600:])
            if done.returncode == 0:
                of_engine = json.loads(done.stdout)
                for name, got in zip(chosen, of_engine):
                    check(f"15 the command and the engine give the same final report ({name})",
                          got["model"] == models[name],
                          json.dumps(got["model"])[:300] + " / " + json.dumps(models[name])[:300])
                    check(f"15 and count the same rows as included ({name})",
                          got["count"] == final_report.included(chosen[name]))

        gone = models["stale"]
        check("16 a row that is gone, and every row of a table the report lacks, are listed",
              gone["missing"] == [{"table": "events", "key": "E99"},
                                  {"table": "a_table_not_held", "key": "k2"},
                                  {"table": "a_table_not_held", "key": "k1"},
                                  {"table": "later", "key": "L1"}], str(gone["missing"]))
        check("16 the columns that hold a result are named, and another wording is not listed",
              next(t for t in final_report.read_manifest(report)["tables"] if t["id"] == "events")["results"] == ["kind", "chrom", "reads"]
              and stale["tables"]["events"][2]["cells"]["pos"] == "another wording")
        check("16 a result that has changed is listed with both values",
              gone["changed"] == [{"table": "events", "key": "E2", "column": "kind",
                                   "was": "DEL", "is": "INV"}], str(gone["changed"]))
        check("16 a key that is in the file twice counts once",
              [r["key"] for r in gone["sections"][0]["rows"]] == ["E1", "E2"]
              and final_report.included(stale) == 6)
        strict = run(REPO / "bin" / "render_final_report.py", "--report", report, "--selection",
                     tmp / "stale.selection.json", "--out", tmp / "final" / "strict.html", "--strict")
        check("16 --strict: exit 1, and the standard error says what is gone and what changed",
              strict.returncode == 1 and "E99 is no longer in the table" in strict.stderr
              and "was 'DEL', is now 'INV'" in strict.stderr
              and "the selection was made on build 0123456789ab" in strict.stderr,
              strict.stderr[-500:])
        strict_said = strict.stderr
        strict = run(REPO / "bin" / "render_final_report.py", "--report", report, "--selection",
                     tmp / "clean.selection.json", "--out", tmp / "final" / "strict.html", "--strict")
        check("16 --strict passes a selection that still matches", strict.returncode == 0)

        (tmp / "other.selection.json").write_text(json.dumps(selection({}, case_name="CASE_TWO")))
        (tmp / "not.selection.json").write_text(json.dumps({"rows": []}))
        (tmp / "broken.selection.json").write_text("{ not json")
        for name, expect in (("other", "this selection is of case CASE_TWO"),
                             ("not", "not a selection of a case report"),
                             ("broken", "cannot be read as a selection")):
            done = run(REPO / "bin" / "render_final_report.py", "--report", report, "--selection",
                       tmp / f"{name}.selection.json", "--out", tmp / "final" / f"{name}.html")
            check(f"17 refused: {expect}", done.returncode == 1 and expect in done.stderr
                  and not (tmp / "final" / f"{name}.html").exists(), done.stderr[-300:])
        done = run(REPO / "bin" / "render_final_report.py", "--report", tmp / "run", "--selection",
                   tmp / "clean.selection.json", "--out", tmp / "final" / "no_report.html")
        check("17 refused: a folder that is not a built report",
              done.returncode == 1 and "not a built report" in done.stderr)

        final = re.sub(r' data-text="[^"]*"', "", (tmp / "final" / "clean.html").read_text())       # without the names of the texts
        check("18 the page holds the rows, table by table",
              '<tr data-table="events" data-key="E1"><td>TRA</td><td>ctgA</td><td>1200</td><td>24</td></tr>' in final
              and len(re.findall(r"<tr data-table=", final)) == 3 and "<h3>Events</h3>" in final, final[-1500:])
        check("18 it needs no other file and holds no internet address",
              ADDRESS.search(final) is None and "<script" not in final and "<link" not in final
              and 'src="' not in final)
        check("18 a selection that matches gets no warning",
              'class="fr-warning"' not in final)
        warned = (tmp / "final" / "stale.html").read_text()
        check("18 a selection that no longer matches gets none either: the page holds what the tables hold, the log says the rest",
              WARNED.search(warned) is None and "E99" not in warned and "0123456789ab" not in warned
              and "not accepted by the reader: 1 result(s) differ from the selection, 4 selected row(s) are no longer in the tables" in strict_said,
              strict_said[-400:])
        check("18 a cell of a table is text, not markup",
              "<td>ctg&lt;b&gt;C</td>" in final and "ctg<b>C" not in final)

        # ---- 19 ---------------------------------------------------------------
        # The page a tool wrote: a table joined from two kinds of file, its
        # pages from two kinds, linked without a place of the genome.
        tools = tmp / "tools"
        (tools / "assets").mkdir(parents=True)
        write_assets(tools / "assets")
        write_tsv(tools / "assets" / "report_inputs.tsv",
                  ["kind", "scope", "path", "step", "required", "use", "tabs"], [
            ["tool_one", "case", "made/{id}.tool_one.tsv", "RUN_ONE", "yes", "table", "events"],
            ["tool_two", "case", "made/{id}.tool_two.tsv", "RUN_TWO", "yes", "table", "events"],
            ["tool_one_page", "case", "made/one/{id}.one.*", "RUN_ONE", "no", "page", "events"],
            ["tool_two_page", "case", "made/two/{id}.two.*", "RUN_TWO", "no", "page", "events"]])
        write_tsv(tools / "assets" / "report_tables.tsv",
                  ["table", "tab", "order", "title", "kinds", "key_columns", "default_filter",
                   "default_sort", "igv_pages", "about"], [
            ["tools", "events", 1, "Tools", "tool_one|tool_two", "tool", "none", "none",
             "tools/pages=tool_one_page|tool_two_page", "One row per tool."]])
        write_tsv(tools / "assets" / "report_columns.tsv",
                  ["table", "column", "order", "label", "shown", "final_report", "compared", "link", "meaning"], [
            ["tools", "tool", 1, "Tool", "yes", "yes", "result", "none", "The tool."],
            ["tools", "result", 2, "Result", "yes", "yes", "result", "none", "What it says."],
            ["tools", "tool_page", 3, "Its page", "yes", "no", "result",
             "pages:tools/pages; locus:none; text:open the page", "The page the tool wrote."]])
        made = tools / "made"
        first = write_tsv(made / f"{CASE}.tool_one.tsv", ["tool", "result"], [["one", "A"]])
        second = write_tsv(made / f"{CASE}.tool_two.tsv", ["tool", "result"], [["two", "B"]])
        (made / "one").mkdir()
        own_page = made / "one" / f"{CASE}.one.html"
        own_page.write_text("<!DOCTYPE html>\n<html><body><p>The page of a tool.</p></body></html>\n")
        own_index = write_tsv(made / "one" / f"{CASE}.one.pages.tsv", ["file", "row", "page"],
                              [[first.name, 1, own_page.name]])
        given = [("tool_one", first), ("tool_two", second), ("tool_one_page", own_page),
                 ("tool_one_page", own_index)]
        write_inputs(tools / "inputs.tsv", given)
        done = build(tools / "inputs.tsv", tools / "assets", tools / "built" / CASE)
        check("19 a table whose pages come from two kinds of file, linked without a place, builds",
              done.returncode == 0, done.stderr[-600:])
        if done.returncode == 0:
            checked = gate(tools / "built" / CASE, tools / "inputs.tsv", tools / "assets")
            check("19 and passes the check", checked.returncode == 0 and "passed" in checked.stdout,
                  checked.stdout[-600:] + checked.stderr[-300:])
            built = table_of(final_report.read_manifest(tools / "built" / CASE), "tools")
            held = column_store.read_columns(tools / "built" / CASE / "data", "tools", built["files"],
                                             built["rows"])
            check("19 the row of the tool with a page names it; the row of the tool without one says so",
                  held["tool"] == ["one", "two"] and held["tool_page"] == [own_page.name, NO_PAGE],
                  str(held))
            check("19 the link names its folder and no column of a place",
                  built["links"]["tool_page"] == {"folder": "tools/pages", "chromosome": None,
                                                  "positions": [], "text": "open the page",
                                                  "none": NO_PAGE}, str(built["links"]))
            copied = tools / "built" / CASE / "tools" / "pages" / own_page.name
            check("19 the page is in the report as it was given",
                  copied.is_file() and copied.read_text() == own_page.read_text()
                  and built["pages"]["count"] == 1 and built["pages"]["names"] == [own_page.name])
            # the page of the other tool arrives, with an index that names a row of the first tool's file
            (made / "two").mkdir()
            other_page = made / "two" / f"{CASE}.two.html"
            other_page.write_text("<!DOCTYPE html>\n<html><body><p>The page of another tool.</p></body></html>\n")
            other_index = write_tsv(made / "two" / f"{CASE}.two.pages.tsv", ["file", "row", "page"],
                                    [[second.name, 1, other_page.name]])
            write_inputs(tools / "inputs.tsv", given + [("tool_two_page", other_page),
                                                         ("tool_two_page", other_index)])
            done = build(tools / "inputs.tsv", tools / "assets", tools / "both" / CASE)
            both = table_of(final_report.read_manifest(tools / "both" / CASE), "tools") \
                if done.returncode == 0 else {}
            held = column_store.read_columns(tools / "both" / CASE / "data", "tools", both["files"],
                                             both["rows"]) if both else {}
            check("19 with the pages of both kinds, each row names the page of its own tool",
                  done.returncode == 0 and held.get("tool_page") == [own_page.name, other_page.name]
                  and both["pages"]["count"] == 2, done.stderr[-400:] + str(held))
            write_tsv(made / "two" / f"{CASE}.two.pages.tsv", ["file", "row", "page"],
                      [[second.name, 2, other_page.name]])
            done = build(tools / "inputs.tsv", tools / "assets", tools / "stray" / CASE)
            check("19 refused: an index of the second kind that names a row its file does not have",
                  done.returncode != 0 and "not in its sources" in done.stderr, done.stderr[-300:])

        # ---- 20 ---------------------------------------------------------------
        # A table without a file, and a part of a joined table without one,
        # say why where the run states its conditions.
        stated = tools / "assets_stated"
        shutil.copytree(tools / "assets", stated)
        write_tsv(stated / "report_inputs.tsv",
                  ["kind", "scope", "path", "step", "expected", "required", "use", "tabs"], [
            ["tool_one", "case", "made/{id}.tool_one.tsv", "RUN_ONE", "always", "yes", "table", "events"],
            ["tool_two", "case", "made/{id}.tool_two.tsv", "RUN_TWO|FINISH_TWO",
             "second_tool and not skip_second and panel second_rules", "yes", "table", "events"],
            ["tool_one_page", "case", "made/one/{id}.one.*", "RUN_ONE", "always", "no", "page", "events"],
            ["tool_two_page", "case", "made/two/{id}.two.*", "RUN_TWO", "second_tool", "no", "page", "events"]])
        because = [["not_run_because", "its step did not run ({step}): {conditions}"],
                   ["condition_off", "{name} is off"], ["condition_on", "{name} is on"],
                   ["condition_panel", "the panel names no {name}"],
                   ["not_in_table", "Not in this table"],
                   ["nothing_of_tab", "Nothing of this tab"]]
        texts_file = stated / "report_texts.tsv"
        general = "no file of this kind was given"
        write_tsv(texts_file, ["text", "wording"], [
            ["final_statement", "This report proposes and signs off nothing."], ["no_page", NO_PAGE],
            ["not_run", general]] + because + general_labels())
        only_one = write_inputs(tools / "inputs_one.tsv", [("tool_one", first), ("tool_one_page", own_page),
                                                           ("tool_one_page", own_index)])
        no_file = write_inputs(tools / "inputs_none.tsv", [])

        def built_with(name, inputs_file, *state):
            target = tools / name / CASE
            done = build(inputs_file, stated, target, CASE, *[x for s in state for x in ("--run-state", s)])
            entry = table_of(final_report.read_manifest(target), "tools") if done.returncode == 0 else {}
            return done, entry, target

        done, entry, target = built_with("s_plain", only_one)
        check("20 a joined table one of whose kinds has no file is built from the other, and names the part it lacks",
              done.returncode == 0 and entry.get("status") == "built" and entry.get("rows") == 1
              and entry.get("absent") == [{"kind": "tool_two", "reason": f"{general} (tool_two)"}],
              done.stderr[-300:] + str(entry.get("absent")))
        page_text = (target / "index.html").read_text() if done.returncode == 0 else ""
        check("20 the page says so above the table",
              f'<p class="cr-empty cr-absent" data-kind="tool_two">Not in this table: {general} (tool_two)</p>'
              in page_text, page_text[page_text.find("cr-absent") - 40:][:300])
        checked = gate(target, only_one, stated)
        check("20 and the report passes the check", checked.returncode == 0 and "passed" in checked.stdout,
              checked.stdout[-400:])
        change_manifest(target, lambda m: table_of(m, "tools").update(absent=[]))
        checked = gate(target, only_one, stated)
        check("20 a report that no longer names the part fails the check",
              checked.returncode == 1 and "as not in the table" in checked.stdout, checked.stdout[-300:])

        off = ("parameter:second_tool=off", "parameter:skip_second=on", "panel:second_rules=no")
        check("20 a tab that holds a table says nothing of the kind",
              [t.get("absent") for t in final_report.read_manifest(target)["tabs"]] == ["", ""])
        done, entry, _target = built_with("s_off", only_one, *off)
        want = ("its step did not run (RUN_TWO, FINISH_TWO): second_tool is off; skip_second is on; "
                "the panel names no second_rules (tool_two)")
        check("20 with the state of the run: the step that did not run and every condition it did not meet",
              done.returncode == 0 and entry.get("absent") == [{"kind": "tool_two", "reason": want}],
              done.stderr[-300:] + str(entry.get("absent")))
        done, entry, _target = built_with("s_one_off", only_one, "parameter:second_tool=on",
                                          "parameter:skip_second=off", "panel:second_rules=no")
        check("20 only the conditions that do not hold are named",
              done.returncode == 0 and entry.get("absent") == [{
                  "kind": "tool_two",
                  "reason": "its step did not run (RUN_TWO, FINISH_TWO): the panel names no second_rules (tool_two)"}],
              str(entry.get("absent")))
        done, entry, _target = built_with("s_met", only_one, "parameter:second_tool=on",
                                          "parameter:skip_second=off", "panel:second_rules=yes")
        check("20 every condition holds and there is still no file: the general words, no guess",
              done.returncode == 0 and entry.get("absent") == [{"kind": "tool_two",
                                                                "reason": f"{general} (tool_two)"}],
              str(entry.get("absent")))
        done, _entry, _target = built_with("s_part", only_one, "parameter:second_tool=off")
        check("20 refused: a state of the run that leaves out a condition the inputs table names",
              done.returncode != 0 and "the run does not state: panel:second_rules, parameter:skip_second;"
              in done.stderr, done.stderr[-300:])
        done, _entry, _target = built_with("s_more", only_one, *off, "parameter:third_tool=on")
        check("20 refused: a state of the run with a name that no step waits for",
              done.returncode != 0 and "stated and not named there: parameter:third_tool" in done.stderr,
              done.stderr[-300:])
        old_table = tools / "assets_old_table"
        shutil.copytree(stated, old_table)
        shutil.copy(tools / "assets" / "report_inputs.tsv", old_table / "report_inputs.tsv")
        done = build(only_one, old_table, tools / "s_old_table" / CASE, CASE,
                     "--run-state", "parameter:second_tool=off")
        check("20 refused: a state of the run for an inputs table that names no conditions",
              done.returncode != 0 and "has no column expected" in done.stderr, done.stderr[-300:])
        done, entry, target = built_with("s_none", no_file, *off)
        check("20 a table none of whose kinds has a file is not run: each kind with its own reason",
              done.returncode == 0 and entry.get("status") == "not run"
              and entry.get("reason") == f"{general} (tool_one); {want}", str(entry.get("reason")))
        check("20 and the page gives that reason",
              done.returncode == 0 and f"not run: {general} (tool_one); {want}" in (target / "index.html").read_text())
        manifest = final_report.read_manifest(target) if done.returncode == 0 else {}
        of_tab = {t["id"]: t.get("absent") for t in manifest.get("tabs", [])}
        whole = f"{general} (tool_one); {want}"
        check("20 a tab none of whose tables is in the report says so once, for all the kinds it reads",
              of_tab.get("events") == whole and of_tab.get("notes") == "", str(of_tab))
        check("20 at the top of the tab",
              done.returncode == 0 and f'<h2 class="cr-hidden">Events</h2>\n    <p class="cr-empty cr-tab-absent">'
              f'Nothing of this tab: {whole}</p>' in (target / "index.html").read_text())
        checked = gate(target, no_file, stated)
        check("20 and the report passes the check", checked.returncode == 0 and "passed" in checked.stdout,
              checked.stdout[-400:])
        change_manifest(target, lambda m: m["tabs"][0].update(absent=""))
        checked = gate(target, no_file, stated)
        check("20 a report whose tab no longer gives the reason fails the check",
              checked.returncode == 1 and "nothing of it is in the report and the manifest gives no reason"
              in checked.stdout, checked.stdout[-300:])
        check("20 the state of the run is in the manifest", manifest.get("run_state") == sorted(off),
              str(manifest.get("run_state")))
        done_plain, _entry, plain_target = built_with("s_none_plain", no_file)
        check("20 the state of the run is part of what makes a build its own",
              done_plain.returncode == 0
              and final_report.read_manifest(plain_target)["build"] != manifest.get("build")
              and final_report.read_manifest(plain_target)["run_state"] == [])
        for name, state in (("a word that is neither a parameter nor a panel key", "switch:second_tool=off"),
                            ("a value that is not on or off", "parameter:second_tool=maybe"),
                            ("a panel key that is not yes or no", "panel:second_rules=on"),
                            ("no value", "parameter:second_tool")):
            done, _entry, _target = built_with("s_bad_" + str(abs(hash(name)) % 100000), only_one, state)
            check(f"20 refused: {name}", done.returncode != 0 and "--run-state" in done.stderr, done.stderr[-200:])
        done, _entry, _target = built_with("s_twice", only_one, "parameter:second_tool=off",
                                           "parameter:second_tool=on")
        check("20 refused: a name stated twice", done.returncode != 0 and "each name once" in done.stderr)
        write_tsv(texts_file, ["text", "wording"], [
            ["final_statement", "This report proposes and signs off nothing."], ["no_page", NO_PAGE],
            ["not_run", general]] + because[1:] + general_labels())
        done, _entry, _target = built_with("s_no_text", only_one, *off)
        check("20 refused: the state of the run without the words to say it in",
              done.returncode != 0 and "report_texts.tsv: no text not_run_because" in done.stderr,
              done.stderr[-200:])
        write_tsv(texts_file, ["text", "wording"], [
            ["final_statement", "This report proposes and signs off nothing."], ["no_page", NO_PAGE],
            ["not_run", general]] + because + general_labels())
        lines = (stated / "report_inputs.tsv").read_text()
        (stated / "report_inputs.tsv").write_text(lines.replace("second_tool and not skip_second", "second_tool or skip_second"))
        done, _entry, _target = built_with("s_unread", only_one)
        check("20 refused: a condition of a step that is not read",
              done.returncode != 0 and "is not read" in done.stderr, done.stderr[-200:])

    return finish()


def relinked(cells, order):
    """The repeats table with the page of one row changed."""
    table = column_store.ColumnTable(order)
    rows = len(cells[order[0]])
    for r in range(rows):
        row = [cells[name][r] for name in order]
        if r == 2:
            row[order.index("page")] = "window_2.html"
        table.add_row(row)
    return table


def finish():
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
