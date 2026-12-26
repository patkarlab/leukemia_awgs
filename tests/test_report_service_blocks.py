#!/usr/bin/env python3
"""
test_report_service_blocks.py

Tests the blocks a report of a case draws under an opened row for what the
outside services said of it: bin/report_builder/service_blocks.py, the two
asset tables that say what a block shows
(assets/report_service_blocks.tsv, assets/report_service_values.tsv), and
the builder and the check that put the blocks into a report and hold them
to the answers file.

Every service, field, value, answer and case is made up. No patient data;
nothing is asked of any service.

The tables
----------
  1. the two asset tables            read; a block for every service of the
                                     services table, in its order; the styles
                                     are those of the page
  2. what a block table is refused   a form, an order, a heading, a field
     for
  3. what a values table is refused  a match, a style, an order, a field no
     for                             block row names
The rows of a block
-------------------
  4. each form                       text, number, largest, named, words,
                                     rows, every, paragraph, fetched
  5. values                          shown in other words, in a style, with
                                     a text after them; the first row that
                                     fits; what counts as no value
  6. a row without a value           shown with the word for no value, or
                                     left out
  7. a row without an answer         the state and the reason, no rows
  8. the blocks of the four          drawn from answers in the form of each
     services                        service
The answers file
----------------
  9. what is refused                 another format, a row without every
                                     service, a state that is no text
The builder and the check
-------------------------
 10. a report with blocks            the manifest names them; a cell per row
                                     and service; an address without its
                                     scheme; the check passes
 11. a report without the file       every block says not assessed with the
                                     reason; the check passes
 12. what stops the builder          an entry of no row, a row without an
                                     entry, a key column the table lacks, a
                                     service without a block, two files
 13. the check                       fails when the answers file no longer
                                     states what the report holds
"""

import json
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
import report_config  # noqa: E402
import service_blocks as sb  # noqa: E402
import report_variant_services as step  # noqa: E402

ASSETS = REPO / "assets"
CASE = "CASE_THREE"
MINUTE = "2026-12-24 09:00 UTC"
PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {str(detail)[:700]}")


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


# A made-up block table of two services, with a row of every form.
BLOCK_ROWS = [
    ["Alpha", 1, "Alpha says", "heading", ".", ".", "shown", "made up"],
    ["Alpha", 2, "Class", "text", "answer.class", "answer.review", "shown", "made up"],
    ["Alpha", 3, "Score", "number 2", "answer.score", "points=answer.points", "left out", "made up"],
    ["Alpha", 4, "Largest", "largest 1", "answer.a|answer.b|answer.c", ".", "left out", "made up"],
    ["Alpha", 5, "Levels", "named", "Up=answer.up|Down=answer.down", ".", "left out", "made up"],
    ["Alpha", 6, "Roles", "words", "answer.is_one|answer.is_two", ".", "left out", "made up"],
    ["Alpha", 7, "Items", "rows", "answer.items", "Name=name|Level=level|Meaning=@name", "left out",
     "made up"],
    ["Alpha", 8, "Everything", "every", "answer.record", "second|first", "left out", "made up"],
    ["Alpha", 9, "Summary", "paragraph", "answer.summary", ".", "left out", "made up"],
    ["Alpha", 10, "Where", "text", "answer.kind+answer.number else answer.place", ".", "left out",
     "made up"],
    ["Alpha", 11, "Fetched {fetched_at} from Alpha", "fetched", ".", "version=answer.version", "shown",
     "made up"],
    ["Beta", 1, "Beta says", "heading", ".", ".", "shown", "made up"],
    ["Beta", 2, "Tier", "text", "derived.tier", ".", "shown", "made up"]]
VALUE_ROWS = [
    ["Alpha", "answer.class", 1, "contains", "likely bad", "Likely bad", "warm", "a made-up sentence",
     "made up"],
    ["Alpha", "answer.class", 2, "contains", "bad", ".", "strong", ".", "made up"],
    ["Alpha", "answer.class", 3, "any", ".", ".", "plain", ".", "made up"],
    ["Alpha", "answer.score", 1, "at_least", "0.8", ".", "strong", ".", "made up"],
    ["Alpha", "answer.score", 2, "at_least", "0.5", ".", "warm", ".", "made up"],
    ["Alpha", "answer.a|answer.b|answer.c", 1, "at_least", "0.5", ".", "strong", ".", "made up"],
    ["Alpha", "answer.is_one", 1, "equals", "true", "role one", "good", ".", "made up"],
    ["Alpha", "answer.is_two", 1, "equals", "true", "role two", ".", ".", "made up"],
    ["Alpha", "answer.items.level", 1, "begins", "L1", ".", "good", ".", "made up"],
    ["Alpha", "answer.items.name", 1, "equals", "first item", ".", ".", "what the first item means",
     "made up"],
    ["Alpha", "*", 1, "equals", "NA", ".", "no value", ".", "made up"],
    ["Alpha", "*", 2, "begins", "No match", ".", "no value", ".", "made up"]]
ANSWER = {
    "class": "Likely_Bad", "review": "two made-up stars", "score": "0.61234", "points": 7,
    "a": "0.25", "b": None, "c": 0.5, "up": "LEVEL_A", "down": None, "is_one": True, "is_two": False,
    "items": [{"name": "first item", "level": "L1x"}, {"name": "second item", "level": "NA"},
              "not an item"],
    "record": {"first": {"x": 1, "y": None}, "second": {"z": ["p", "No match here"]}, "third": "t"},
    "summary": "A made-up sentence.", "kind": "exon", "number": 3, "place": "elsewhere",
    "version": "v9"}


def entry(answer, derived=None, state="answer", note="."):
    return {"state": state, "note": note, "fetched_at": MINUTE, "cached": True,
            "answer": answer, "derived": derived or {}}


def tables(folder, blocks=BLOCK_ROWS, values=VALUE_ROWS):
    folder.mkdir(parents=True, exist_ok=True)
    base.write_tsv(folder / "report_service_blocks.tsv", sb.BLOCK_COLUMNS, blocks)
    base.write_tsv(folder / "report_service_values.tsv", sb.VALUE_COLUMNS, values)
    return folder / "report_service_blocks.tsv", folder / "report_service_values.tsv"


def refused(work, name, blocks=BLOCK_ROWS, values=VALUE_ROWS):
    """What reading a pair of tables is refused with, or None."""
    block_path, value_path = tables(work / f"refused_{name}", blocks, values)
    try:
        sb.read_values(value_path, sb.read_blocks(block_path))
    except sb.BlockError as error:
        return str(error)
    return None


def changed(rows, of, nth, **cells):
    """The rows with the cells of one of them changed; the row is named by
    its service and its place among the rows of that service."""
    columns = sb.BLOCK_COLUMNS if len(rows[0]) == len(sb.BLOCK_COLUMNS) else sb.VALUE_COLUMNS
    out, place = [], 0
    for row in rows:
        row = list(row)
        if row[0] == of:
            place += 1
            if place == nth:
                for column, value in cells.items():
                    row[columns.index(column)] = value
        out.append(row)
    return out


# --------------------------------------------------------------------------
# a made-up case for the builder
# --------------------------------------------------------------------------

CALLS = [["ctg1", "100", "A", "T", "MADEUPGENEA"], ["ctg1", "200", "AC", "A", "MADEUPGENEB"],
         ["ctg2", "300", "G", "C", "MADEUPGENEC"]]
KEYS = [":".join(row[:4]) for row in CALLS]


def write_assets(folder, blocks=BLOCK_ROWS, values=VALUE_ROWS):
    folder.mkdir(parents=True)
    tsv = base.write_tsv
    tsv(folder / "report_tabs.tsv", report_config.TAB_COLUMNS, [
        ["calls", 1, "Calls", "yes", "No table of calls was given."]])
    tsv(folder / "report_inputs.tsv", report_config.INPUT_COLUMNS, [
        ["calls", "case", "made/{id}.calls.tsv", "MAKE_CALLS", "yes", "table", "calls"],
        ["answers", "case", "made/{id}.answers.json", "ASK_SERVICES", "no", "facts", "calls"]])
    tsv(folder / "report_words.tsv", report_config.WORD_COLUMNS, [
        ["not assessed", "the step could not judge"],
        ["not applicable", "the column does not apply"]])
    tsv(folder / "report_texts.tsv", ["text", "wording"], [
        ["final_statement", "This report proposes and signs off nothing."],
        ["no_page", "no page drawn"],
        ["not_run", "no file of this kind was given"]] + base.general_labels())
    tsv(folder / "report_tables.tsv", report_config.TABLE_COLUMNS, [
        ["calls", "calls", 1, "Calls", "calls", "Chr|Start|Ref|Alt", "none", "none", "none",
         "One row per call."]])
    tsv(folder / "report_columns.tsv", report_config.COLUMN_COLUMNS, [
        ["calls", "Chr", 1, "Contig", "yes", "yes", "none", "Where the call lies."],
        ["calls", "Start", 2, "Start", "yes", "yes", "none", "Its first base."],
        ["calls", "Ref", 3, "Reference", "yes", "yes", "none", "The bases of the reference."],
        ["calls", "Alt", 4, "Alternate", "yes", "yes", "none", "The bases of the call."],
        ["calls", "Gene", 5, "Gene", "yes", "yes", "none", "The made-up gene."]])
    tsv(folder / "report_forms.tsv", report_config.FORM_COLUMNS, [
        ["calls", "shape", "grid", "A plain table."],
        ["calls", "blocks", "answers", "What the made-up services said of each call."]])
    tsv(folder / "report_event_columns.tsv", report_config.EVENT_COLUMN_COLUMNS, [])
    tsv(folder / "report_form_cells.tsv", report_config.CELL_COLUMNS, [])
    tsv(folder / "report_form_controls.tsv", report_config.CONTROL_COLUMNS, [])
    tsv(folder / "report_form_texts.tsv", report_config.FORM_TEXT_COLUMNS, [])
    tsv(folder / "report_value_styles.tsv", report_config.STYLE_COLUMNS, [])
    tsv(folder / "report_figures.tsv", report_config.FIGURE_COLUMNS, [])
    tables(folder, blocks, values)
    return folder


def answers_file(variants=None, services=("Alpha", "Beta"), key_columns=("Chr", "Start", "Ref", "Alt"),
                 **more):
    held = {"format": 1, "key_columns": list(key_columns),
            "words": {"answer": "answer", "no_record": "no record", "not_assessed": "not assessed",
                      "missing": "."},
            "services": [{"service": name} for name in services],
            "variants": variants if variants is not None else {
                KEYS[0]: {"Alpha": entry(dict(ANSWER, summary="see https://example.org/made-up/page "
                                                              "and ftp://example.org/file")),
                          "Beta": entry({}, {"tier": "Tier_made_up"})},
                KEYS[1]: {"Alpha": {"state": "no record", "note": "Alpha holds no record of this variant",
                                    "fetched_at": MINUTE, "cached": False, "answer": {}, "derived": {}},
                          "Beta": {"state": "not assessed", "note": "Beta could not be reached (made up)"}},
                KEYS[2]: {"Alpha": {"state": "not assessed", "note": "the service Alpha is switched off"},
                          "Beta": entry({}, {})}}}
    held.update(more)
    return held


def write_case(root, answers=None, twice=False):
    made = root / "made"
    made.mkdir(parents=True)
    base.write_tsv(made / f"{CASE}.calls.tsv", ["Chr", "Start", "Ref", "Alt", "Gene"], CALLS)
    inputs = [("calls", made / f"{CASE}.calls.tsv")]
    if answers is not None:
        (made / f"{CASE}.answers.json").write_text(json.dumps(answers))
        inputs.append(("answers", made / f"{CASE}.answers.json"))
        if twice:
            (made / f"{CASE}.answers2.json").write_text(json.dumps(answers))
            inputs.append(("answers", made / f"{CASE}.answers2.json"))
    return base.write_inputs(root / "inputs.tsv", inputs)


def main():
    work = Path(tempfile.mkdtemp(prefix="report_blocks_test_"))

    # ---- 1: the two asset tables ---------------------------------------------
    print("1. the two asset tables")
    blocks = sb.read_blocks(ASSETS / "report_service_blocks.tsv")
    values = sb.read_values(ASSETS / "report_service_values.tsv", blocks)
    services = [row["service"] for row in step.read_services(ASSETS / "small_variant_services.tsv")]
    check("a block for every service of the services table, in its order", list(blocks) == services,
          list(blocks))
    check("every block is headed by the name of its service and ends with when it was fetched",
          all(rows[0]["label"] == service and rows[-1]["kind"] == "fetched"
              and "{fetched_at}" in rows[-1]["label"] for service, rows in blocks.items()))
    used = sorted({row["kind"] for rows in blocks.values() for row in rows})
    check("the tables use every form but one that needs none", set(used) <= set(sb.FORMS)
          and len(used) >= 9, used)
    page = (BUILDER / "assets" / "js" / "report_page.js").read_text()
    look = page.split("var LOOK = {", 1)[1].split("}", 1)[0]
    check("the styles a value may be shown in are styles of the page",
          all(f"{style}:" in look for style in sb.STYLES))
    check("a value that counts as none has no other word or text",
          all(row["shown_as"] == sb.NONE and row["text"] == sb.NONE
              for rows in values.values() for row in rows if row["style"] == sb.NO_VALUE))
    check("only one service has values that count as none, and for every field",
          {key for key, rows in values.items() if any(r["style"] == sb.NO_VALUE for r in rows)}
          == {("MobiDetails", "*")})
    texts = (ASSETS / "report_service_blocks.tsv").read_text() \
        + (ASSETS / "report_service_values.tsv").read_text()
    check("neither table holds an internet address", "://" not in texts and "www." not in texts)

    # ---- 2: what a block table is refused for ---------------------------------
    print("2. what a block table is refused for")
    check("the made-up tables are read", refused(work, "none") is None, refused(work, "none"))
    for name, rows in (
            ("a form it does not have", changed(BLOCK_ROWS, "Alpha", 2, form="table")),
            ("a number without its decimals", changed(BLOCK_ROWS, "Alpha", 3, form="number")),
            ("decimals that are no count", changed(BLOCK_ROWS, "Alpha", 3, form="number two")),
            ("a text with decimals", changed(BLOCK_ROWS, "Alpha", 2, form="text 2")),
            ("an order with a gap", changed(BLOCK_ROWS, "Alpha", 5, order="7")),
            ("a heading that is not first", changed(BLOCK_ROWS, "Beta", 1, form="text", field="answer.x")),
            ("a second heading", changed(BLOCK_ROWS, "Alpha", 2, form="heading", field=".")),
            ("the line fetched before the end",
             changed(changed(BLOCK_ROWS, "Alpha", 11, form="text", field="answer.x", **{"with": "."}),
                     "Alpha", 2, form="fetched", field=".", **{"with": "."})),
            ("a heading with a field", changed(BLOCK_ROWS, "Alpha", 1, field="answer.x")),
            ("a row without a field", changed(BLOCK_ROWS, "Alpha", 2, field=".")),
            ("a field that is not of the answer", changed(BLOCK_ROWS, "Alpha", 2, field="other.class")),
            ("a field with a sign in it", changed(BLOCK_ROWS, "Alpha", 2, field="answer.cl-ass")),
            ("named without a name", changed(BLOCK_ROWS, "Alpha", 5, field="answer.up|Down=answer.down")),
            ("rows without their headings", changed(BLOCK_ROWS, "Alpha", 7, **{"with": "name|level"})),
            ("rows of two fields", changed(BLOCK_ROWS, "Alpha", 7, field="answer.items|answer.more")),
            ("a word for empty it does not have", changed(BLOCK_ROWS, "Alpha", 2, empty="hidden")),
            ("an empty cell", changed(BLOCK_ROWS, "Alpha", 2, about=" "))):
        said = refused(work, name.replace(" ", "_"), blocks=rows)
        check(f"refused: {name}", said is not None, said)
    path = work / "other_columns.tsv"
    base.write_tsv(path, sb.BLOCK_COLUMNS[:-1], [row[:-1] for row in BLOCK_ROWS])
    try:
        sb.read_blocks(path)
        said = None
    except sb.BlockError as error:
        said = str(error)
    check("refused: other columns", said is not None)

    # ---- 3: what a values table is refused for --------------------------------
    print("3. what a values table is refused for")
    for name, rows in (
            ("a match it does not have", changed(VALUE_ROWS, "Alpha", 1, match="like")),
            ("any with a value", changed(VALUE_ROWS, "Alpha", 3, value="x")),
            ("a match without a value", changed(VALUE_ROWS, "Alpha", 1, value=".")),
            ("at_least without a number", changed(VALUE_ROWS, "Alpha", 4, value="high")),
            ("a style it does not have", changed(VALUE_ROWS, "Alpha", 1, style="red")),
            ("an order with a gap", changed(VALUE_ROWS, "Alpha", 2, order="5")),
            ("a field no row of the block names", changed(VALUE_ROWS, "Alpha", 7, field="answer.is_three")),
            ("a column no folded table has", changed(VALUE_ROWS, "Alpha", 9, field="answer.items.weight")),
            ("a service without a block", changed(VALUE_ROWS, "Alpha", 12, service="Gamma"))):
        said = refused(work, "v_" + name.replace(" ", "_"), values=rows)
        check(f"refused: {name}", said is not None, said)

    # ---- 4: each form ---------------------------------------------------------
    print("4. each form")
    block_path, value_path = tables(work / "made_up")
    made_blocks = sb.read_blocks(block_path)
    draw = sb.Blocks(made_blocks, sb.read_values(value_path, made_blocks), ".")
    block = draw.block("Alpha", entry(ANSWER), "answer")
    rows = {row.get("l", "foot").split(" (")[0]: row for row in block["rows"]}
    check("the block has its heading, the state, and a row per row of the table in its order",
          block["heading"] == "Alpha says" and block["state"] == "answer"
          and [row.get("l", "foot").split(" (")[0] for row in block["rows"]]
          == ["Class", "Score", "Largest", "Levels", "Roles", "Items", "Everything", "Summary",
              "Where", "foot"])
    check("text: the value in other words, in its style, the second field in brackets and the "
          "text of the value after it",
          rows["Class"] == {"k": "row", "l": "Class", "v": "Likely bad", "s": "warm",
                            "t": "(two made-up stars) a made-up sentence"}, rows["Class"])
    check("number: with the decimals of the table, styled by the value as it was, the second "
          "field named in the brackets",
          rows["Score"] == {"k": "row", "l": "Score", "v": "0.61", "s": "warm", "t": "(points 7)"},
          rows["Score"])
    check("largest: the largest of the fields that hold a number",
          rows["Largest"] == {"k": "row", "l": "Largest", "v": "0.5", "s": "strong", "t": ""},
          rows["Largest"])
    check("named: each field that holds a value, after its name",
          rows["Levels"] == {"k": "row", "l": "Levels", "v": "Up: LEVEL_A", "s": "", "t": ""})
    check("words: the word of each field whose value has one",
          rows["Roles"] == {"k": "row", "l": "Roles", "v": "role one", "s": "good", "t": ""})
    check("rows: a folded table, a line per record, a cell per column; a column with @ holds "
          "the text of the value",
          rows["Items"] == {"k": "fold", "l": "Items (2)", "h": ["Name", "Level", "Meaning"], "r": [
              [{"v": "first item", "s": ""}, {"v": "L1x", "s": "good"},
               {"v": "what the first item means", "s": ""}],
              [{"v": "second item", "s": ""}, {"v": ".", "s": ""}, {"v": ".", "s": ""}]]},
          rows["Items"])
    check("every: every value under the field by its name, the groups named first, the rest in "
          "the order of their names, and no value that counts as none",
          rows["Everything"] == {"k": "fold", "l": "Everything (3)", "h": [], "r": [
              [{"v": "second.z.1", "s": ""}, {"v": "p", "s": ""}],
              [{"v": "first.x", "s": ""}, {"v": "1", "s": ""}],
              [{"v": "third", "s": ""}, {"v": "t", "s": ""}]]}, rows["Everything"])
    check("paragraph: the text whole",
          rows["Summary"] == {"k": "para", "l": "Summary", "v": "A made-up sentence."})
    check("a field of two parts stands side by side",
          rows["Where"] == {"k": "row", "l": "Where", "v": "exon 3", "s": "", "t": ""})
    check("fetched: the minute of the answer in the words of the table, and what the answer is of",
          rows["foot"] == {"k": "foot", "v": f"Fetched {MINUTE} from Alpha (version v9)"})

    # ---- 5: values ------------------------------------------------------------
    print("5. values")

    def one(label, **change):
        answer = dict(ANSWER)
        answer.update(change)
        found = [row for row in draw.block("Alpha", entry(answer), "answer")["rows"]
                 if row.get("l", "").split(" (")[0] == label]
        return found[0] if found else None

    check("contains reads through case, spaces, underscores and hyphens; the first row that "
          "fits is taken",
          [(one("Class", **{"class": text})["v"], one("Class", **{"class": text})["s"])
           for text in ("LIKELY-BAD", "likely bad (made up)", "Bad", "very_bad_indeed", "fine")]
          == [("Likely bad", "warm"), ("Likely bad", "warm"), ("Bad", "strong"),
              ("very_bad_indeed", "strong"), ("fine", "plain")])
    check("at_least: the first step the number reaches; a number below every step has no style",
          [(one("Score", score=value)["v"], one("Score", score=value)["s"])
           for value in (0.95, "0.8", 0.5, 0.49, -1)]
          == [("0.95", "strong"), ("0.80", "strong"), ("0.50", "warm"), ("0.49", ""), ("-1.00", "")])
    check("a value that is no number is written as it is, without a style",
          (one("Score", score="made up")["v"], one("Score", score="made up")["s"]) == ("made up", ""))
    check("equals takes the whole value; begins its start",
          one("Roles", is_one=False, is_two=True)["v"] == "role two"
          and one("Roles", is_one=True, is_two=True) == {"k": "row", "l": "Roles",
                                                        "v": "role one, role two", "s": "good", "t": ""}
          and one("Roles", is_one="truer") is None
          and one("Items", items=[{"name": "x", "level": "xL1"}])["r"][0][1] == {"v": "xL1", "s": ""})
    check("a value that counts as none is none: in a text, among the largest, in a second field",
          one("Class", **{"class": "NA"})["v"] == "."
          and one("Largest", a="NA", b="No match in the made-up list", c=None) is None
          and one("Class", review="No match")["t"] == "a made-up sentence")
    check("the word for no value of the tables is none too",
          one("Class", **{"class": "."})["v"] == "." and one("Levels", up=".") is None)
    check("the other choice of a field is taken when a part of the first has no value",
          one("Where", number=None)["v"] == "elsewhere" and one("Where", kind="NA")["v"] == "elsewhere"
          and one("Where", kind=None, place=None) is None)
    check("true and false are written as words, a record as its text",
          sb.text_of(True) == "true" and sb.text_of(False) == "false" and sb.text_of(None) == ""
          and sb.text_of({"b": 1, "a": [2]}) == '{"a": [2], "b": 1}' and sb.text_of({}) == ""
          and sb.text_of("  x ") == "x" and sb.text_of(0) == "0")

    # ---- 6: a row without a value ---------------------------------------------
    print("6. a row without a value")
    bare = draw.block("Alpha", entry({}), "answer")
    check("a row that is shown says so with the word for no value; the others are left out",
          bare["rows"] == [{"k": "row", "l": "Class", "v": ".", "s": "", "t": ""},
                           {"k": "foot", "v": f"Fetched {MINUTE} from Alpha"}], bare["rows"])
    odd = draw.block("Alpha", entry({"items": "not a list", "record": ["not", "a record"],
                                     "a": "x", "b": "y", "c": float("nan")}), "answer")
    check("a field of another kind than its form reads is no value",
          [row["k"] for row in odd["rows"]] == ["row", "foot"])
    check("a list with no record in it gives no folded table",
          one("Items", items=["a", 1]) is None and one("Everything", record={"first": {"y": None}}) is None)

    # ---- 7: a row without an answer -------------------------------------------
    print("7. a row without an answer")
    for state, note in (("no record", "Alpha holds no record of this variant"),
                        ("not assessed", "Alpha could not be reached (made up)")):
        got = draw.block("Alpha", {"state": state, "note": note, "answer": ANSWER}, "answer")
        check(f"{state}: the state and the reason, and no rows",
              got == {"heading": "Alpha says", "state": state, "note": note, "rows": []})
    try:
        draw.block("Gamma", entry({}), "answer")
        said = None
    except sb.BlockError as error:
        said = str(error)
    check("a service without rows in the block table is refused", said is not None and "Gamma" in said)

    # ---- 8: the blocks of the four services -----------------------------------
    print("8. the blocks of the four services")
    real = sb.Blocks(blocks, values, ".")
    cancervar = {"Cancervar": "9#Tier_II_potential", "Build": "hg38", "Gene": "MADEUPGENE", "OPAI": 0.61}
    cancervar.update({f"CBP_{n}": n % 3 for n in range(1, 13)})
    got = real.block("CancerVar", entry(cancervar, step.ADAPTERS["CancerVar"].derived(cancervar)), "answer")
    check("CancerVar: the tier by its name and in its style, with what the tier means",
          got["rows"][0]["v"] == "Tier II" and got["rows"][0]["s"] == "warm" and got["rows"][0]["t"])
    fold = [row for row in got["rows"] if row["k"] == "fold"][0]
    check("CancerVar: the twelve criteria, each with its score and what it is",
          len(fold["r"]) == 12 and len(fold["h"]) == 3 and [line[0]["v"] for line in fold["r"]]
          == [f"CBP_{n}" for n in range(1, 13)] and all(line[2]["v"] != "." for line in fold["r"])
          and got["rows"][-1] == {"k": "foot", "v": f"Fetched {MINUTE} from CancerVar (hg38)"})
    odd_tier = {"Cancervar": "3#made_up"}
    got = real.block("CancerVar", entry(odd_tier, step.ADAPTERS["CancerVar"].derived(odd_tier)), "answer")
    check("CancerVar: a tier of another form is written as it was received",
          got["rows"][0]["v"] == "made_up")
    oncokb = {"oncogenic": "Likely Oncogenic", "mutationEffect": {"knownEffect": "Gain-of-function"},
              "hotspot": True, "highestSensitiveLevel": "LEVEL_1", "highestResistanceLevel": None,
              "variantSummary": "A made-up sentence.", "dataVersion": "v0",
              "treatments": [{"drugs": [{"drugName": "Madeupinib"}], "level": "LEVEL_1",
                              "levelAssociatedCancerType": {"mainType": {"name": "Made-up leukaemia"}},
                              "pmids": ["10000001"]}]}
    got = real.block("OncoKB", entry(oncokb, step.ADAPTERS["OncoKB"].derived(oncokb)), "answer")
    fold = [row for row in got["rows"] if row["k"] == "fold"][0]
    check("OncoKB: its verdict in a style, the levels it gives, the treatments as a folded table",
          got["rows"][0]["v"] == "Likely Oncogenic" and got["rows"][0]["s"] in sb.STYLES
          and any(row.get("v") == "Sensitivity: LEVEL_1" for row in got["rows"])
          and [cell["v"] for cell in fold["r"][0]] == ["Madeupinib", "LEVEL_1", "Made-up leukaemia",
                                                       "10000001"]
          and got["rows"][-1]["v"].endswith("(data version v0)"))
    genebe = {"acmg_classification": "Likely_pathogenic", "acmg_criteria": "PM2,PP3", "acmg_score": 6,
              "gnomad_exomes_af": 0.00001234, "revel_score": None}
    got = real.block("GeneBe", entry(genebe), "answer")
    lines = {row["l"]: row for row in got["rows"] if row["k"] == "row"}
    check("GeneBe: the classification in a style, the criteria with the score, a frequency with "
          "its decimals, and a field it did not give as no value",
          lines["ACMG classification"]["s"] in sb.STYLES and lines["ACMG criteria"]["t"] == "(score 6)"
          and lines["gnomAD exome AF"]["v"] == "0.000012" and lines["REVEL"]["v"] == ".")
    mobi = {"mobidetails_id": 70421, "url": "https://example.org/made-up/70421", "record": {
        "gene": {"isOncogene": True, "isTumorSuppressor": False},
        "frequenciesDatabases": {"dbSNPrsid": "rsNone", "gnomADv4Exome": "No match in the made-up list",
                                 "gnomADv4Genome": "0.0002"},
        "splicingPredictions": {"spliceai_DS_AG": "0.01", "spliceai_DS_AL": "0.30",
                                "spliceai_DS_DG": "NA", "spliceai_DS_DL": "Not performed"}}}
    got = real.block("MobiDetails", entry(mobi), "answer")
    lines = {row["l"].split(" (")[0]: row for row in got["rows"] if row["k"] != "foot"}
    check("MobiDetails: what it writes for none is left out, the rest is shown",
          "dbSNP" not in lines and "gnomAD v4 exome" not in lines
          and lines["gnomAD v4 genome"]["v"] == "0.0002" and lines["SpliceAI"]["v"] == "0.30"
          and lines["Role of the gene"]["v"] == "oncogene", sorted(lines))
    check("MobiDetails: every field of the record is listed, none of them a value that counts as none",
          [line[0]["v"] for line in lines["Every field of the record"]["r"]]
          == ["gene.isOncogene", "gene.isTumorSuppressor", "frequenciesDatabases.gnomADv4Genome",
              "splicingPredictions.spliceai_DS_AG", "splicingPredictions.spliceai_DS_AL"],
          lines["Every field of the record"]["r"])

    # ---- 9: the answers file --------------------------------------------------
    print("9. the answers file")

    def read_refused(name, held):
        path = work / f"answers_{name}.json"
        path.write_text(held if isinstance(held, str) else json.dumps(held))
        try:
            sb.read_answers(path)
        except sb.BlockError as error:
            return str(error)
        return None

    check("an answers file in its form is read", read_refused("good", answers_file()) is None)
    lacking = answers_file()
    del lacking["variants"][KEYS[0]]["Beta"]
    textless = answers_file()
    textless["variants"][KEYS[1]]["Beta"]["note"] = None
    for name, held in (("another format", answers_file(format=2)),
                       ("no key columns", dict(answers_file(), key_columns=None)),
                       ("services that are names only", dict(answers_file(), services=["Alpha", "Beta"])),
                       ("a row without one of the services", lacking),
                       ("a note that is no text", textless),
                       ("a file that is not JSON", "made up")):
        check(f"refused: {name}", read_refused(name.replace(" ", "_"), held) is not None)

    # ---- 10: a report with blocks ---------------------------------------------
    print("10. a report with blocks")
    assets = write_assets(work / "assets")
    inputs = write_case(work / "case", answers_file())
    report = work / "built" / CASE
    done = base.build(inputs, assets, report, CASE)
    check("the case builds", done.returncode == 0, (done.stdout + done.stderr)[-900:])
    if done.returncode != 0:
        return finish()
    manifest = final_report.read_manifest(report)
    table = base.table_of(manifest, "calls")
    held = table["blocks"]
    check("the manifest names the blocks: the kind of file, the services in the order of the "
          "file, the key columns, and that the file was given",
          {k: v for k, v in held.items() if k != "files"} == {
              "kind": "answers", "id": "calls_blocks", "services": ["Alpha", "Beta"],
              "key": ["Chr", "Start", "Ref", "Alt"], "given": True, "reason": "",
              "missing": "."}, held)
    cells = base.column_store.read_columns(report / "data", held["id"], held["files"], table["rows"])
    order = base.column_store.read_columns(report / "data", "calls", table["files"], table["rows"],
                                           ["Chr", "Start", "Ref", "Alt"])
    keys = [":".join(order[c][r] for c in ("Chr", "Start", "Ref", "Alt")) for r in range(table["rows"])]
    drawn = {key: {service: json.loads(cells[service][r]) for service in ("Alpha", "Beta")}
             for r, key in enumerate(keys)}
    check("a block per row and service, each the block of the row with that key",
          sorted(keys) == sorted(KEYS)
          and drawn[KEYS[0]]["Alpha"]["rows"][0]["v"] == "Likely bad"
          and drawn[KEYS[0]]["Beta"]["rows"] == [{"k": "row", "l": "Tier", "v": "Tier_made_up",
                                                  "s": "", "t": ""}]
          and drawn[KEYS[1]]["Alpha"] == {"heading": "Alpha says", "state": "no record",
                                         "note": "Alpha holds no record of this variant", "rows": []}
          and drawn[KEYS[1]]["Beta"] == {"heading": "Beta says", "state": "not assessed",
                                        "note": "Beta could not be reached (made up)", "rows": []}
          and drawn[KEYS[2]]["Beta"]["rows"] == [{"k": "row", "l": "Tier", "v": ".", "s": "", "t": ""}],
          drawn[KEYS[1]])
    summary = [row for row in drawn[KEYS[0]]["Alpha"]["rows"] if row["k"] == "para"]
    written = "".join(p.read_text(errors="replace") for p in report.rglob("*") if p.is_file()
                      and p.suffix in (".js", ".html", ".json", ".txt", ".tsv", ".css"))
    check("an address in an answer is kept without its scheme, in the block and in every file "
          "of the report",
          "see example.org/made-up/page and example.org/file" in json.dumps(drawn[KEYS[0]]["Alpha"])
          and "://example.org" not in written and "example.org/made-up/page" in written,
          summary)
    said = base.gate(report, inputs, assets, CASE)
    check("the check passes, and finds no internet address",
          said.returncode == 0 and "no internet address" in said.stdout, (said.stdout + said.stderr)[-600:])
    page = (report / "index.html").read_text()
    check("the page is told the words of the blocks",
          all(label in json.dumps(manifest) or label in page
              for label in ("What outside services say of this variant",)))

    # ---- 11: a report without the file ----------------------------------------
    print("11. a report without the file")
    inputs_none = write_case(work / "case_none")
    report_none = work / "built_none" / CASE
    done = base.build(inputs_none, assets, report_none, CASE)
    check("the case builds", done.returncode == 0, (done.stdout + done.stderr)[-900:])
    manifest_none = final_report.read_manifest(report_none)
    table_none = base.table_of(manifest_none, "calls")
    held_none = table_none["blocks"]
    cells = base.column_store.read_columns(report_none / "data", held_none["id"], held_none["files"],
                                           table_none["rows"])
    word = dict(base.general_labels())["label_blocks_not_assessed"]
    check("the manifest says that no file was given, with the reason, and names the services of "
          "the block table",
          held_none["given"] is False and held_none["reason"] and held_none["key"] == []
          and held_none["services"] == ["Alpha", "Beta"], held_none)
    check("every block says not assessed with that reason, and has no rows",
          all(json.loads(cell) == {"heading": f"{service} says", "state": word,
                                   "note": held_none["reason"], "rows": []}
              for service in ("Alpha", "Beta") for cell in cells[service])
          and len(cells["Alpha"]) == len(CALLS))
    said = base.gate(report_none, inputs_none, assets, CASE)
    check("the check passes", said.returncode == 0, (said.stdout + said.stderr)[-600:])

    # ---- 12: what stops the builder -------------------------------------------
    print("12. what stops the builder")
    stray = answers_file()
    stray["variants"]["ctg9:1:A:T"] = stray["variants"][KEYS[2]]
    lacking = answers_file()
    del lacking["variants"][KEYS[2]]
    other_service = answers_file(services=("Alpha", "Gamma"))
    for entries in other_service["variants"].values():
        entries["Gamma"] = entries.pop("Beta")
    for name, answers, twice in (
            ("an entry that belongs to no row", stray, False),
            ("a row without an entry", lacking, False),
            ("a key column the table does not have", answers_file(key_columns=("Chr", "Start", "Ref", "Allele")), False),
            ("a service without rows in the block table", other_service, False),
            ("an answers file of another format", answers_file(format=3), False),
            ("two answers files", answers_file(), True)):
        folder = work / ("stop_" + name.replace(" ", "_"))
        stopped = base.build(write_case(folder, answers, twice), assets, folder / "built" / CASE, CASE)
        check(f"the builder stops on {name}, and says so",
              stopped.returncode != 0 and "calls" in (stopped.stdout + stopped.stderr),
              (stopped.stdout + stopped.stderr)[-300:])
    bad_assets = write_assets(work / "assets_bad", blocks=changed(BLOCK_ROWS, "Alpha", 2, form="table"))
    stopped = base.build(inputs, bad_assets, work / "built_bad" / CASE, CASE)
    check("the builder stops on a block table it cannot read",
          stopped.returncode != 0, (stopped.stdout + stopped.stderr)[-300:])

    # ---- 13: the check --------------------------------------------------------
    print("13. the check")
    path = work / "case" / "made" / f"{CASE}.answers.json"
    kept = path.read_text()
    other = answers_file()
    other["variants"][KEYS[0]]["Beta"] = entry({}, {"tier": "another tier"})
    path.write_text(json.dumps(other))
    said = base.gate(report, inputs, assets, CASE)
    check("an answer that is no longer the one the report holds fails the check, which names "
          "the service and counts the rows",
          said.returncode != 0 and "Beta" in said.stdout + said.stderr
          and "1 row(s)" in said.stdout + said.stderr, (said.stdout + said.stderr)[-500:])
    path.write_text(kept)
    check("with the file as it was the check passes again",
          base.gate(report, inputs, assets, CASE).returncode == 0)
    base.change_manifest(report, lambda m: base.table_of(m, "calls").pop("blocks"))
    said = base.gate(report, inputs, assets, CASE)
    check("a report that lost its blocks fails the check",
          said.returncode != 0 and "blocks" in said.stdout + said.stderr,
          (said.stdout + said.stderr)[-300:])
    shutil.rmtree(work, ignore_errors=True)
    return finish()


if __name__ == "__main__":
    sys.exit(main())
