#!/usr/bin/env python3
"""
test_report_page_views.py

Tests the pages another tool wrote that a tab of the report of a case shows
whole (bin/report_builder, assets/report_page_views.tsv): the report copies
each page as its tool wrote it, into the folder the asset table names, and
shows it in a frame, one at a time.

Every value is made up: a case that never was, a "tool" that writes a page
for the sample and a page for its sheet, which link each other, and a
second tool with one page. No patient data.

The asset table
---------------
  1. the table of the repository          loads; every view is on a tab, has
                                          a name no table and no figure has,
                                          and shows kinds that are pages
  2. a row that does not hold             refused, with the reason: a tab or
                                          a kind that is not one, a kind that
                                          is no page, a folder that leaves
                                          the report, the name of a table,
                                          rows of one view that differ, a
                                          page listed twice, a kind shown
                                          twice
The builder
-----------
  3. the pages                            copied byte for byte into the
                                          folders the table names; the
                                          manifest says where each is from;
                                          the links between two pages of a
                                          tool hold in the report
  4. the page of the report               one frame, one button per page in
                                          the order of the table, a link
                                          that opens the page by itself; the
                                          frame starts on the first page
  5. the index of pages of a kind         is no page
  6. a page whose kind has no file        "not run" with the reason and what
                                          the page is; the frame starts on
                                          the next page
  7. no page at all                       the view is "not run"; the tab
                                          says nothing of it is in the report
  8. two files of one kind                refused
The check
---------
  9. the report as built                  passes
 10. a page changed after the build       fails: not byte for byte
 11. a page that holds a path of the      fails, and the path is not printed
     machine
 12. a page that links a file that is     fails; the text of a script that
     not in the report                    writes a link when it runs does not
 13. a page that loads from an internet   fails
     address
 14. a view the manifest lacks, or a      fails
     page that is not where the table
     puts it

Usage
-----
  python3 tests/test_report_page_views.py
"""

import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tests"))
import test_report_builder as base  # noqa: E402

BUILDER = base.BUILDER
sys.path.insert(0, str(BUILDER))
sys.path.insert(0, str(REPO / "bin"))
import final_report  # noqa: E402
import igv_page_parts  # noqa: E402
import report_config  # noqa: E402

CASE = "CASE_PAGES"
PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {detail}")


VIEW_ROWS = [
    ["tool_pages", "notes", 2, "The pages of the tools", "Each page as its tool wrote it.",
     "sample", 1, "tool_page", "tools/one/{case}", "Tool one: the sample",
     "The page tool one wrote for the sample."],
    ["tool_pages", "notes", 2, "The pages of the tools", "Each page as its tool wrote it.",
     "sheet", 2, "tool_sheet_page", "tools/one", "Tool one: the sheet",
     "The page tool one wrote for its sheet."],
    ["tool_pages", "notes", 2, "The pages of the tools", "Each page as its tool wrote it.",
     "other", 3, "other_page", "tools/two", "Tool two: the sample",
     "The page tool two wrote for the sample."]]


def write_assets(folder, views=VIEW_ROWS):
    folder.mkdir(parents=True)
    tsv = base.write_tsv
    tsv(folder / "report_tabs.tsv", report_config.TAB_COLUMNS, [
        ["notes", 1, "Notes", "yes", "No note was given."],
        ["frames", 2, "Frames", "no", "No page was given."]])
    tsv(folder / "report_inputs.tsv", report_config.INPUT_COLUMNS, [
        ["listing", "case", "made/{id}.listing.tsv", "MAKE_LISTING", "yes", "table", "notes"],
        ["tool_page", "case", "made/{id}/{id}.page.*", "RUN_TOOL_ONE", "no", "page", "notes"],
        ["tool_sheet_page", "case", "made/{id}_sheet.html", "RUN_TOOL_ONE", "no", "page", "notes"],
        ["other_page", "case", "other/{id}.report.*", "RUN_TOOL_TWO", "no", "page", "notes"],
        ["lone_page", "case", "lone/{id}.html", "RUN_TOOL_THREE", "no", "page", "frames"]])
    tsv(folder / "report_words.tsv", report_config.WORD_COLUMNS, [
        ["not assessed", "the step could not judge"],
        ["not applicable", "the column does not apply"]])
    tsv(folder / "report_texts.tsv", ["text", "wording"], [
        ["final_statement", "This report proposes and signs off nothing."],
        ["no_page", "no page drawn"],
        ["nothing_of_tab", "Nothing of this tab is in this report"],
        ["not_run", "no file of this kind was given"]] + base.general_labels())
    tsv(folder / "report_tables.tsv", report_config.TABLE_COLUMNS, [
        ["listing", "notes", 1, "Listing", "listing", "name", "none", "none", "none",
         "One row per name."]])
    tsv(folder / "report_columns.tsv", report_config.COLUMN_COLUMNS, [
        ["listing", "name", 1, "Name", "yes", "yes", "none", "The name of the row."]])
    tsv(folder / "report_page_views.tsv", report_config.PAGE_VIEW_COLUMNS,
        views + [["lone_pages", "frames", 1, "A page by itself", "A tab that holds a view only.",
                  "lone", 1, "lone_page", "tools/three", "Tool three", "The page of tool three."]])


SAMPLE_PAGE = ("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>sample</title>"
               "<style>body { margin: 0 }</style></head><body><h1>Tool one: the sample</h1>\n"
               f"<a href=\"../{CASE}_sheet.html\">back to the sheet</a>\n"
               "<script>\n  const row = (href, name) => `<a href=\"${href}\">${name}</a>`;\n"
               "</script></body></html>\n")
SHEET_PAGE = ("<!DOCTYPE html>\n<html><body><h1>Tool one: the sheet</h1>\n"
              f"<a href=\"{CASE}/{CASE}.page.html\">the sample</a></body></html>\n")
OTHER_PAGE = "<!DOCTYPE html>\n<html><body><h1>Tool two</h1><p>é and →</p></body></html>\n"
LONE_PAGE = "<!DOCTYPE html>\n<html><body><h1>Tool three</h1></body></html>\n"


def write_case(root, sample=SAMPLE_PAGE, sheet=SHEET_PAGE, other=OTHER_PAGE, lone=LONE_PAGE,
               index=False, second_sheet=False):
    """The files of the case and the inputs file that names them. A page
    given as None is not written."""
    made = root / "made"
    (made / CASE).mkdir(parents=True)
    (root / "other").mkdir()
    (root / "lone").mkdir()
    inputs = [("listing", base.write_tsv(made / f"{CASE}.listing.tsv", ["name"], [["N1"], ["N2"]]))]
    files = {}
    for kind, path, text in (("tool_page", made / CASE / f"{CASE}.page.html", sample),
                             ("tool_sheet_page", made / f"{CASE}_sheet.html", sheet),
                             ("other_page", root / "other" / f"{CASE}.report.html", other),
                             ("lone_page", root / "lone" / f"{CASE}.html", lone)):
        if text is None:
            continue
        path.write_text(text)
        inputs.append((kind, path))
        files[kind] = path
    if index:
        inputs.append(("tool_page", base.write_tsv(made / CASE / f"{CASE}.page.pages.tsv",
                                                    ["file", "row", "page"], [])))
    if second_sheet:
        (made / "again").mkdir()
        (made / "again" / f"{CASE}_sheet.html").write_text(SHEET_PAGE)
        inputs.append(("tool_sheet_page", made / "again" / f"{CASE}_sheet.html"))
    return base.write_inputs(root / "inputs.tsv", inputs), files


def refused(folder):
    try:
        report_config.ReportConfig(folder)
    except report_config.ConfigError as exc:
        return str(exc)
    return None


def view_of(manifest, vid):
    return next(v for v in manifest["page_views"] if v["id"] == vid)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="report_page_views_"))
    try:
        # ---- 1 ------------------------------------------------------------
        cfg = report_config.ReportConfig(REPO / "assets")
        check("1 the repository has a view of pages", len(cfg.page_views) > 0)
        taken = {t["id"] for t in cfg.tables} | {f["id"] for f in cfg.figures}
        tabs = {t["id"] for t in cfg.tabs}
        for view in cfg.page_views:
            vid = view["id"]
            check(f"1 {vid}: on a tab, under a name no table and no figure has",
                  view["tab"] in tabs and vid not in taken, view["tab"])
            orders = [t["order"] for t in cfg.tables if t["tab"] == view["tab"]] \
                + [f["order"] for f in cfg.figures if f["tab"] == view["tab"]]
            check(f"1 {vid}: no table and no figure of its tab has its order",
                  view["order"] not in orders, f"{view['order']} {orders}")
            check(f"1 {vid}: its pages are in the order of the table, each of a kind that is a page",
                  [p["order"] for p in view["pages"]] == sorted(p["order"] for p in view["pages"])
                  and all(cfg.inputs[p["kind"]]["use"] == "page" for p in view["pages"]),
                  str([(p["id"], p["kind"]) for p in view["pages"]]))
            check(f"1 {vid}: every folder is below the report, and no two pages share a kind",
                  all(not p["folder"].startswith("/") and ".." not in p["folder"].split("/")
                      for p in view["pages"])
                  and len({p["kind"] for p in view["pages"]}) == len(view["pages"]),
                  str([p["folder"] for p in view["pages"]]))
            check(f"1 {vid}: every page has words for its button and says what it is",
                  all(p["label"].strip() and p["about"].strip() for p in view["pages"]))

        # ---- 2 ------------------------------------------------------------
        good = tmp / "assets"
        write_assets(good)
        check("2 the made-up tables load", refused(good) is None, str(refused(good)))

        def changed(name, row, extra=()):
            folder = tmp / ("refused_" + name)
            write_assets(folder, [row] + VIEW_ROWS[1:] + list(extra))
            return refused(folder)

        first = VIEW_ROWS[0]
        cell = lambda **change: [change.get(c, first[n])
                                 for n, c in enumerate(report_config.PAGE_VIEW_COLUMNS)]
        for name, got, word in (
                ("a tab that is not there", changed("tab", cell(tab="no_such_tab")), "no tab no_such_tab"),
                ("a kind that is not one", changed("kind", cell(kind="no_such_kind")), "no kind no_such_kind"),
                ("a kind that is no page", changed("use", cell(kind="listing")), "is not a page"),
                ("a folder that climbs out of the report", changed("up", cell(folder="../tools")),
                 "folder is a path below the report"),
                ("a folder from the top of the machine", changed("top", cell(folder="/tools")),
                 "folder is a path below the report"),
                ("a folder with another placeholder", changed("holder", cell(folder="tools/{run}")),
                 "folder is a path below the report"),
                ("a view with the name of a table", changed("name", cell(view="listing")),
                 "a table or a figure has that name"),
                ("rows of one view with two titles", changed("title", cell(title="Another title")),
                 "differ in"),
                ("an order that is not a number", changed("order", cell(order="second")), "whole number"),
                ("a page listed twice", changed("twice", first, [cell(kind="lone_page")]), "listed twice"),
                ("a kind shown twice", changed("kind_twice", first, [cell(page="again")]), "shown twice")):
            check(f"2 {name} is refused", got is not None and word in got, str(got))
        without = tmp / "without"
        write_assets(without)
        (without / "report_page_views.tsv").unlink()
        check("2 without the table the report has no view of pages",
              refused(without) is None and report_config.ReportConfig(without).page_views == [])

        # ---- 3, 4, 9 --------------------------------------------------------
        inputs, files = write_case(tmp / "case")
        report = tmp / "built" / CASE
        done = base.build(inputs, good, report, CASE)
        check("3 the case builds", done.returncode == 0, (done.stdout + done.stderr)[-900:])
        if done.returncode != 0:
            return finish()
        manifest = final_report.read_manifest(report)
        view = view_of(manifest, "tool_pages")
        places = {"sample": f"tools/one/{CASE}/{CASE}.page.html",
                  "sheet": f"tools/one/{CASE}_sheet.html",
                  "other": f"tools/two/{CASE}.report.html"}
        check("3 the view is built, with its pages in the order of the table",
              view["status"] == "built" and [p["id"] for p in view["pages"]] == list(places)
              and all(p["status"] == "built" for p in view["pages"]), str(view)[:300])
        check("3 each page lies where the table puts it",
              {p["id"]: p["file"] for p in view["pages"]} == places,
              str({p["id"]: p.get("file") for p in view["pages"]}))
        kinds = {"sample": "tool_page", "sheet": "tool_sheet_page", "other": "other_page"}
        for page in view["pages"]:
            source = files[kinds[page["id"]]]
            check(f"3 the page {page['id']} is byte for byte the file of the tool",
                  (report / page["file"]).read_bytes() == source.read_bytes())
            check(f"3 and the manifest says where it is from",
                  page["source"] == {"kind": kinds[page["id"]], "file": source.name,
                                     "bytes": source.stat().st_size,
                                     "sha256": base.column_store.sha256_file(source)},
                  str(page["source"]))
        check("3 the link of the sample page to the page of its sheet holds in the report",
              (report / "tools" / "one" / CASE / ".." / f"{CASE}_sheet.html").resolve().is_file())
        check("3 and the link of the sheet's page to the sample page",
              (report / "tools" / "one" / CASE / f"{CASE}.page.html").is_file())
        check("3 the tab of the manifest names the view",
              next(t for t in manifest["tabs"] if t["id"] == "notes").get("page_views") == ["tool_pages"],
              str(next(t for t in manifest["tabs"] if t["id"] == "notes")))
        html = (report / "index.html").read_text()
        section = html.split('id="view-tool_pages"', 1)[1].split("</section>", 1)[0]
        check("4 one frame, which starts on the first page and loads nothing before its tab is opened",
              section.count("<iframe") == 1
              and f'data-src="{places["sample"]}"' in section and " src=" not in
              section.split("<iframe", 1)[1].split(">", 1)[0], section[-400:])
        check("4 one button per page, in the order of the table",
              [b.split('"', 1)[0] for b in section.split('data-page="')[1:]] == list(places.values()),
              str(section.count("data-page=")))
        check("4 a link opens the page by itself",
              f'class="pv-open" target="_blank" rel="noopener" href="{places["sample"]}"' in section)
        check("4 the source list names every page with its checksum",
              all(base.column_store.sha256_file(files[k]) in section for k in kinds.values()))
        check("4 a tab that holds a view only is not empty",
              "No page was given." not in html and 'id="view-lone_pages"' in html)
        as_built = base.gate(report, inputs, good, CASE)
        check("9 the report as built passes the check", as_built.returncode == 0,
              (as_built.stdout + as_built.stderr)[-900:])

        # ---- 5 ------------------------------------------------------------
        inputs5, files5 = write_case(tmp / "case5", index=True)
        report5 = tmp / "built5" / CASE
        done = base.build(inputs5, good, report5, CASE)
        got = view_of(final_report.read_manifest(report5), "tool_pages") if done.returncode == 0 else {}
        check("5 the index of pages that comes with a kind is no page",
              done.returncode == 0 and got["pages"][0]["status"] == "built"
              and got["pages"][0]["file"] == places["sample"]
              and not (report5 / "tools" / "one" / CASE / f"{CASE}.page.pages.tsv").exists(),
              (done.stdout + done.stderr)[-600:])
        check("5 and the report passes the check",
              done.returncode == 0 and base.gate(report5, inputs5, good, CASE).returncode == 0)

        # ---- 6 ------------------------------------------------------------
        inputs6, _files = write_case(tmp / "case6", sample=None, sheet=SHEET_PAGE.replace(
            f"<a href=\"{CASE}/{CASE}.page.html\">the sample</a>", ""))
        report6 = tmp / "built6" / CASE
        done = base.build(inputs6, good, report6, CASE)
        check("6 a case without one of the pages builds", done.returncode == 0,
              (done.stdout + done.stderr)[-600:])
        if done.returncode == 0:
            got = view_of(final_report.read_manifest(report6), "tool_pages")
            section = (report6 / "index.html").read_text().split('id="view-tool_pages"', 1)[1] \
                .split("</section>", 1)[0]
            check("6 the page is not run, with the reason; the view is built",
                  got["status"] == "built" and got["pages"][0]["status"] == "not run"
                  and "no file of this kind was given" in got["pages"][0]["reason"]
                  and "file" not in got["pages"][0], str(got["pages"][0]))
            check("6 the page of the report says so, with what the page is",
                  'class="cr-empty cr-absent" data-kind="tool_page">Tool one: the sample: not run: '
                  in section and "The page tool one wrote for the sample." in section, section[:600])
            check("6 the frame starts on the next page, and the page not run has no button",
                  f'data-src="{places["sheet"]}"' in section and section.count("data-page=") == 2)
            passed = base.gate(report6, inputs6, good, CASE)
            check("6 and the report passes the check", passed.returncode == 0,
                  (passed.stdout + passed.stderr)[-600:])

        # ---- 7 ------------------------------------------------------------
        inputs7, _files = write_case(tmp / "case7", lone=None)
        report7 = tmp / "built7" / CASE
        done = base.build(inputs7, good, report7, CASE)
        check("7 a case without any page of a view builds", done.returncode == 0,
              (done.stdout + done.stderr)[-600:])
        if done.returncode == 0:
            got = view_of(final_report.read_manifest(report7), "lone_pages")
            html7 = (report7 / "index.html").read_text()
            section = html7.split('id="view-lone_pages"', 1)[1].split("</section>", 1)[0]
            check("7 the view is not run, with the reason, and has no frame",
                  got["status"] == "not run" and "no file of this kind was given" in got["reason"]
                  and "<iframe" not in section and 'data-status="not run"' in section, str(got)[:300])
            check("7 the tab says nothing of it is in the report",
                  "Nothing of this tab is in this report" in html7)
            passed = base.gate(report7, inputs7, good, CASE)
            check("7 and the report passes the check", passed.returncode == 0,
                  (passed.stdout + passed.stderr)[-600:])

        # ---- 8 ------------------------------------------------------------
        inputs8, _files = write_case(tmp / "case8", second_sheet=True)
        done = base.build(inputs8, good, tmp / "built8" / CASE, CASE)
        check("8 two files of one kind are refused",
              done.returncode != 0 and "a view shows one page of a kind" in done.stdout + done.stderr,
              (done.stdout + done.stderr)[-400:])

        # ---- 10 to 14 -------------------------------------------------------
        def rebuilt(name, **pages):
            """The case with the pages given, built, and what the check says."""
            got_inputs, _f = write_case(tmp / ("case_" + name), **pages)
            out = tmp / ("built_" + name) / CASE
            made = base.build(got_inputs, good, out, CASE)
            if made.returncode != 0:
                return made, None, None
            return base.gate(out, got_inputs, good, CASE), out, got_inputs

        def copy_of(name):
            out = tmp / ("copy_" + name) / CASE
            shutil.copytree(report, out)
            return out

        out = copy_of("changed")
        (out / places["other"]).write_text(OTHER_PAGE.replace("Tool two", "Tool 2"))
        got = base.gate(out, inputs, good, CASE)
        check("10 a page changed after the build fails the check",
              got.returncode != 0 and "not byte for byte the page the report was handed"
              in got.stdout + got.stderr, (got.stdout + got.stderr)[-400:])

        roots = igv_page_parts.machine_roots()
        check("11 the machine has folders at its top", len(roots) > 0)
        if roots:
            path = f"/{roots[0]}/made_up_folder/made_up_file.tsv"
            got, _out, _inp = rebuilt("path", other=OTHER_PAGE.replace(
                "<p>", f"<p>read from {path} "))
            said = got.stdout + got.stderr
            check("11 a page that holds a path of the machine fails the check",
                  got.returncode != 0 and "holds a path of the machine (1 of them)" in said,
                  said[-400:])
            check("11 and the check does not print the path", "made_up_folder" not in said)

        got, _out, _inp = rebuilt("link", other=OTHER_PAGE.replace(
            "<p>", "<a href=\"plots/missing.png\">a picture</a><p>"))
        check("12 a page that links a file that is not in the report fails the check",
              got.returncode != 0 and "plots/missing.png" in got.stdout + got.stderr
              and "which is not there" in got.stdout + got.stderr, (got.stdout + got.stderr)[-400:])
        got, _out, _inp = rebuilt("outside", other=OTHER_PAGE.replace(
            "<p>", "<a href=\"../../../elsewhere.html\">elsewhere</a><p>"))
        check("12 a page that links a file outside the report fails the check",
              got.returncode != 0 and "which is outside the report" in got.stdout + got.stderr,
              (got.stdout + got.stderr)[-400:])
        check("12 the text of a script that writes a link when it runs is no link: the report "
              "as built holds one and passes",
              "<a href=\"${href}\">" in (report / places["sample"]).read_text()
              and as_built.returncode == 0)

        got, _out, _inp = rebuilt("address", other=OTHER_PAGE.replace(
            "<p>", "<script src=\"https://example.org/made_up.js\"></script><p>"))
        check("13 a page that loads from an internet address fails the check",
              got.returncode != 0 and "holds an internet address" in got.stdout + got.stderr,
              (got.stdout + got.stderr)[-400:])

        out = copy_of("no_view")
        base.change_manifest(out, lambda m: m["page_views"].pop())
        got = base.gate(out, inputs, good, CASE)
        check("14 a view the manifest lacks fails the check",
              got.returncode != 0 and "its views of pages are" in got.stdout + got.stderr,
              (got.stdout + got.stderr)[-400:])
        out = copy_of("moved")
        (out / "tools" / "moved").mkdir()
        shutil.move(str(out / places["other"]), str(out / "tools" / "moved" / f"{CASE}.report.html"))
        got = base.gate(out, inputs, good, CASE)
        check("14 a page that is not where the table puts it fails the check",
              got.returncode != 0 and "the page is not where the asset table puts it"
              in got.stdout + got.stderr, (got.stdout + got.stderr)[-400:])
        out = copy_of("status")

        def not_run(m):
            page = view_of(m, "tool_pages")["pages"][2]
            page["status"] = "not run"

        base.change_manifest(out, not_run)
        got = base.gate(out, inputs, good, CASE)
        check("14 a page the manifest calls not run although its file was handed over fails the check",
              got.returncode != 0 and "was handed 1 file(s) of kind other_page" in got.stdout + got.stderr,
              (got.stdout + got.stderr)[-400:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
