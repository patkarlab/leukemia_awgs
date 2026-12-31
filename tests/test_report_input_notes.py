#!/usr/bin/env python3
"""
test_report_input_notes.py

What stands beside a result because of what its tool was given
(bin/report_builder/input_notes.py, assets/report_input_notes.tsv), on made-up
pages, tables and a made-up file that says what a tool was given.

  1. the table of the repository      its kinds, pages, tables and lines are there; from
                                      a case with the file every place says it, with the
                                      depth of the file; the mutation check of the tool is
                                      not expected in such a run
  2. a case without the file          nothing is said, and the parts of the final report
                                      are the same object
  3. a row that does not hold         a kind, a place or an item that is none, a file of
                                      two rows, a column the file does not state: refused
  4. the built report                 the words stand over the table and beside the
                                      buttons of the page they name, not of another; the
                                      report passes its check, and fails it where the words
                                      were taken away; without the file neither is there

Usage: python3 tests/test_report_input_notes.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tests"))
import test_report_page_views as pages  # noqa: E402

base = pages.base
import final_report  # noqa: E402
import input_notes  # noqa: E402
import report_config  # noqa: E402

PASSES, FAILURES = 0, []
WORDS = "Made from {share} of the reads."


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {str(detail)[:600]}")


def refused(call):
    try:
        call()
    except report_config.ConfigError as exc:
        return str(exc)
    return "nothing was refused"


def assets(folder, rows=(["reads_given", "page", "sample|sheet", WORDS, "made up"], ["reads_given", "table", "listing", "Read from {share}.", "made up"])):
    pages.write_assets(folder)
    with open(folder / "report_inputs.tsv", "a") as fh:
        fh.write("\t".join(["reads_given", "case", "made/{id}.given.tsv", "CHOOSE_READS", "no", "facts", "notes"]) + "\n")
    base.write_tsv(folder / input_notes.FILE, input_notes.COLUMNS, [list(r) for r in rows])
    return folder


def main():
    tmp = Path(tempfile.mkdtemp(prefix="report_input_notes_"))
    try:
        # ---- 1, 2 ---------------------------------------------------------
        cfg = report_config.ReportConfig(REPO / "assets")
        rows = input_notes.read(cfg)
        kinds = {r["kind"] for r in rows}
        check("1 the table of the repository loads", kinds == {"multiome_reads", "normals_cnv_pool"} and {r["at"] for r in rows} == set(input_notes.PLACES), kinds)
        pool = tmp / "pool.tsv"
        pool.write_text("#cnv_bins_sha256=0\nnormals\tof_the_sex\tx_y\tsex\n2\t1\tnot assessed\tfemale\n")
        beside = input_notes.given(cfg, {"normals_cnv_pool": [pool]})
        check("1 the tables read against the normals say against how many, and whether X and Y were read",
              set(beside["table"]) == {"normals_cnv", "normals_arms"} and all("against 2 normals, 1 of them" in w[0] and "X and Y: not assessed" in w[0] for w in beside["table"].values()), beside)
        given = base.write_tsv(tmp / "given.tsv", ["sample", "depth_kept"], [["S", "12.34"]])
        told = input_notes.given(cfg, {"multiome_reads": [given]})
        check("1 both pages of the tool say that they were made without the reads on the targets, and what that means",
              set(told["page"]) == {"multiome_sample", "multiome_batch"} and all(
                  w[0].startswith("Made without the reads on the targets") and "12.34x" in w[0]
                  and all(x in w[0] for x in ("mutations", "fusions", "structural variants", "copy number", "means nothing")) for w in told["page"].values()), told["page"])
        made_by = {t["id"] for t in cfg.tables if any("SPARSH_MULTIOME" in cfg.inputs[k]["step"].split("|") for k in t["kinds"])}
        check("1 every table of the add-on says it", set(told["table"]) == made_by, (told["table"].keys(), made_by))
        check("1 the outside classifiers state their input", "predicts" in told["table"]["outside_classifiers"][0] and "predicts" in told["summary"]["summary_outside"][0])
        check("1 what its page says of fusions and of mutations then means nothing, by its own sentences",
              all(f'"{said}"' in w[0] for w in told["page"].values() for said in ("No fusion read seen", "No mutant read seen")), told["page"])
        check("1 no mutation check of the tool is an input of the report", not [k for k in cfg.inputs if k.startswith("methylation") and "hotspot" in k])
        sheet = input_notes.on_sheet(cfg.sheet, told)
        lines = {s["id"]: s.get("notes") for s in sheet["sections"] if s.get("notes")}
        check("1 the two lines of the summary and the tables under it carry it",
              set(lines) == {"summary_multiome", "summary_outside"}
              and [c["pieces"][0]["text"] for c in sheet["cells"]["methylation_markers"]["beside"]][-1] == told["table"]["methylation_markers"][0]
              and len(cfg.sheet["cells"]["methylation_markers"]["beside"]) == 1 and not any(s.get("notes") for s in cfg.sheet["sections"]), lines)
        none = input_notes.given(cfg, {})
        check("2 without the file nothing is said", none == {p: {} for p in input_notes.PLACES} and input_notes.on_sheet(cfg.sheet, none) is cfg.sheet, none)

        # ---- 3 ------------------------------------------------------------
        for n, (name, row, word) in enumerate((("a kind that is none", ["nothing", "table", "listing", "w", "a"], "nothing"),
                                               ("a place that is none", ["reads_given", "side", "listing", "w", "a"], "side"),
                                               ("a table that is none", ["reads_given", "table", "listing|gone", "w", "a"], "gone"),
                                               ("a page that is none", ["reads_given", "page", "gone", "w", "a"], "gone"))):
            wrong = report_config.ReportConfig(assets(tmp / f"wrong{n}", [row]))
            check(f"3 {name} is refused, by name", word in refused(lambda wrong=wrong: input_notes.read(wrong)))
        good = assets(tmp / "assets")
        cfg = report_config.ReportConfig(good)
        two = base.write_tsv(tmp / "two.tsv", ["sample", "share"], [["S", "one half"], ["S", "a third"]])
        lacks = base.write_tsv(tmp / "lacks.tsv", ["sample"], [["S"]])
        check("3 a file of two rows is refused", "one row" in refused(lambda: input_notes.given(cfg, {"reads_given": [two]})))
        check("3 a column the file does not state is refused", "share" in refused(lambda: input_notes.given(cfg, {"reads_given": [lacks]})))

        # ---- 4 ------------------------------------------------------------
        for name, with_file in (("with", True), ("without", False)):
            inputs, _files = pages.write_case(tmp / name)
            if with_file:
                said = base.write_tsv(tmp / name / "made" / f"{pages.CASE}.given.tsv", ["sample", "share"], [["S", "one half"]])
                with open(inputs, "a") as fh:
                    fh.write(f"reads_given\t{said}\n")
            report = tmp / f"built_{name}" / pages.CASE
            done = base.build(inputs, good, report, pages.CASE)
            check(f"4 {name} the file: the case builds", done.returncode == 0, done.stdout + done.stderr)
            if done.returncode:
                continue
            html = (report / "index.html").read_text()
            view = html.split('id="view-tool_pages"', 1)[1].split("</section>", 1)[0]
            table = html.split('id="table-listing"', 1)[1].split("</section>", 1)[0]
            passed = base.gate(report, inputs, good, pages.CASE)
            check(f"4 {name} the file: the report passes its check", passed.returncode == 0, passed.stdout + passed.stderr)
            if not with_file:
                check("4 without the file neither place says anything", "data-input-note" not in html)
                continue
            before = view.split('class="cr-how"', 1)[0]
            check("4 the words stand beside the buttons of the pages they name, in the open, and of no other",
                  before.count("data-input-note") == 2 and "Tool one: the sample: Made from one half of the reads." in before
                  and "Tool one: the sheet: Made from one half" in before and "Tool two: the sample: Made" not in view, before)
            check("4 and over the table", "Read from one half." in table.split('class="rt"', 1)[0], table)
            path = report / "data" / "manifest.js"
            path.write_text(path.read_text().replace("Read from one half.", "Read from all."))
            check("4 other words in the report fail its check", base.gate(report, inputs, good, pages.CASE).returncode != 0)
            check("4 the manifest keeps them with the page", [bool(p.get("input_notes")) for p in pages.view_of(final_report.read_manifest(report), "tool_pages")["pages"]] == [True, True, False])
    finally:
        shutil.rmtree(tmp)
    print(f"test_report_input_notes: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
