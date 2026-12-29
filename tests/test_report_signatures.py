#!/usr/bin/env python3
"""
test_report_signatures.py

What the report says of the signatures of the methylation tool: the reading, the cutoffs, the
meaning, the limits and what was not read (bin/report_builder/signature_rows.py and
assets/js/report_signatures.js), on invented signatures, on the constructed example and on the
tables of the tool itself.

  1. every kind and word    low, between and high; on a cutoff; a single limit; the place among the
                            reference cases; neither word nor cutoff; a word of the tool's own
  2. not assessed first     although the file holds a word, a tag and cutoffs; also at the level used
  3. two ages               both stand, each with its cutoffs; it is said when they differ
  4. what was not read      by our own design, or simply not read; names and numbers; a signature read
                            from all reads says so; the words the tool names itself are ours
  5. words                  from the two tables; without a row the tool's text stands and the log names it
  6. the tables             refuse what they cannot hold; no advice on treatment
  7. the reader's changes   a cutoff works the word out again, a word by hand stands, no number is no
                            cutoff, an edit whose original changed waits
  8. the browser and the builder give the same for the same edits
  9. the tool's own tables  for every signature of every lineage one kind, and the word its score has.
                            Needs the tool (params.sparsh_multiome_dir, conda_sparsh_multiome)
 10. the page               an edit on the tab stands in the final report, on paper, after saving and
                            loading, and from the command line; undo of one and of all; a changed
                            result is one line on the screen and nothing on paper

Usage
-----
  python3 tests/test_report_signatures.py

The browser and node come from REPORT_TEST_ENV (docs/REPORT_TESTS.md).
"""

import copy
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin"), str(HERE)]
import final_driver  # noqa: E402
import signature_rows as S  # noqa: E402

PASSES, FAILURES, CONFIG = 0, [], (REPO / "nextflow.config").read_text()
JS = REPO / "bin" / "report_builder" / "assets" / "js" / "report_signatures.js"
HARNESS = """const S = require(process.argv[2]), jobs = JSON.parse(require('fs').readFileSync(process.argv[3]));
process.stdout.write(JSON.stringify(jobs.map(j => { const one = S.resolved(j.row, j.edits, j.entry.words); return [one, one.readings.map(r => S.lookOf(j.entry, r))]; })));"""


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {str(detail)[-900:]}")


def refused(name, call, text):
    try:
        call()
    except S.report_config.ConfigError as problem:
        return check(name, text in str(problem), problem)
    check(name, False, "nothing was refused")


def labels():
    rows = [ln.split("\t") for ln in (REPO / "assets" / "report_drawing_rules.tsv").read_text(encoding="utf-8").splitlines()]
    return {r[0][6:]: r[1] for r in rows if r[0].startswith("label.")}


# ------------------------------------------------------------- invented signatures

def read(word=None, low=None, high=None, age=None, share=50.0, n=200):
    return {"age_group": age, "reference": "invented cases", "n_reference": n, "percentile": share, "word": word, "cut_low": low, "cut_high": high, "cut_words": "invented middle"}


def row(key, value, *readings, assessed=True, band="report", **more):
    empty = {k: None for k in ("second_line", "note", "reference_line", "score_note", "coverage_flag_line", "exception_line", "etp_lower_end", "etp_reading_short", "etp_reading_line", "etp_ref_n")}
    return dict(empty, key=key, label=f"The signature {key}", value=value, text=f"The tool on {key}.", unscored_genes=[],
                levels={"100": {"assessed": assessed, "band": band, "readings": list(readings)}, "50": {"assessed": False, "band": "no", "readings": []}}, **more)


def file_of(rows, detail=None, left=(), **more):
    data = {"signature_rows": dict({"all_rows": [r["key"] for r in rows] + list(left), "rows": rows, "input_line": "", "default_state": "not set",
                                    "not_assessed": [{"key": k, "label": f"The signature {k}", "reading": "an invented reason"} for k in left]}, **more),
            "sig_detail": {"signatures": detail or {}, "cohorts": {}}}
    return dict(data, signature_rows=S.kept(data["signature_rows"]))


TABLE = {"*": {"words": {"high": {"shown": "High", "at": "above", "meaning": None}, "indeterminate": {"shown": "Indeterminate", "at": "between", "meaning": "between the two"},
                         "low": {"shown": "Low", "at": "below", "meaning": None}, "average": {"shown": "Average", "at": "between", "meaning": None}}, "limits": None, "source": None, "unread": None}}


def entry_of(rows, detail=None, left=(), table=None, places=None, targets=None, reach=None, words=None, **more):
    data = file_of(rows, detail, left, **more)
    entry = S.make(data, table or TABLE, places or {}, targets, reach, words or labels())
    return entry, S.check(entry, data)


def one_of(entry, key):
    return next(r for r in entry["rows"] if r["key"] == key)


def edit(row_, field, was, now):
    return {S.name_of(row_["key"], field): {"was": [[was, ""]] if was else [], "is": [[now, ""]] if now else []}}


def shown(row_, edits, entry):
    got = S.resolved(row_, edits, entry["words"])
    return [S.said_in(r["word"]["runs"]) for r in got["readings"]], got


def invented(words):
    place = {"cut_minus1_sd": -1.0, "cut_plus1_sd": 1.0, "ref_n": 90, "tag": ""}
    detail = {k: dict(place) for k in ("P_LOW", "P_MID", "P_HIGH", "P_EDGE", "P_TAG", "LEFT", "LEVEL")}
    detail["P_TAG"]["tag"] = "High"
    for k in ("LEFT", "LEVEL"):
        detail[k].update(tag="high", sample_score=2.0)
    rows = [row("B_LOW", 0.1, read("low", 0.2, 0.4)), row("B_MID", 0.3, read("indeterminate", 0.2, 0.4)), row("B_HIGH", 0.5, read("high", 0.2, 0.4)), row("B_EDGE", 0.4, read("indeterminate", 0.2, 0.4)),
            row("C_IN", 0.4, etp_lower_end=0.4, etp_reading_short="0.40; is like the group", etp_reading_line="the group"), row("C_OUT", 0.39, etp_lower_end=0.4, etp_reading_short="0.39; is not like the group"),
            row("P_LOW", -2.0, read()), row("P_MID", 0.0, read()), row("P_HIGH", 2.0, read()), row("P_EDGE", 1.0, read()), row("P_TAG", 2.0, read()), row("OPEN", 0.7, read()),
            row("LEVEL", 2.0, read("high", 0.2, 0.4), assessed=False),
            row("AGES", 0.3, read("low", 0.35, 0.5, "adult"), read("indeterminate", 0.2, 0.5, "pediatric"), band="caution", exception_line="An invented exception."),
            row("SAME", 0.6, read("high", 0.35, 0.5, "adult"), read("high", 0.2, 0.5, "pediatric"))]
    return entry_of(rows, detail, left=["LEFT"], words=words)


def kinds(words):
    entry, wrong = invented(words)
    check("1 the check of the builder finds nothing wrong", wrong == [], wrong)
    wanted = {"B_LOW": ("cutoffs", "Low"), "B_MID": ("cutoffs", "Indeterminate"), "B_HIGH": ("cutoffs", "High"), "B_EDGE": ("cutoffs", "Indeterminate"), "C_IN": ("limit", "Is like the group"),
              "C_OUT": ("limit", "Is not like the group"), "P_LOW": ("place", "Low"), "P_MID": ("place", "Average"), "P_HIGH": ("place", "High"), "P_EDGE": ("place", "Average"), "P_TAG": ("place", "High"),
              "OPEN": ("none", words["sig_no_cutoff"]), "LEVEL": ("not assessed", words["sig_not_assessed"]), "LEFT": ("not assessed", words["sig_not_assessed"])}
    for key, (state, word) in wanted.items():
        got = one_of(entry, key)
        check(f"1 {key}", (got["state"], got["results"]["reading"]) == (state, word), got["results"])
    check("1 one limit is one cutoff", one_of(entry, "C_IN")["results"]["cutoffs"] == "0.40" and [r["low"] for r in one_of(entry, "C_IN")["readings"]] == [None])
    check("1 numbers keep their order when they are shortened", one_of(entry, "C_OUT")["said"] == "0.39" and entry_of([row("NEAR", 0.4004, read("high", 0.2, 0.4))])[0]["rows"][0]["said"] == "0.4004")
    # a signature the table of words gives a row without a reading gets no word from its place
    without = dict(TABLE, P_HIGH={"words": {"none": {"shown": None, "at": "none", "meaning": "An invented meaning."}}, "limits": None, "source": None, "unread": None})
    rows, detail = [row("P_HIGH", 2.0, read()), row("P_LOW", -2.0, read())], {k: {"cut_minus1_sd": -1.0, "cut_plus1_sd": 1.0, "ref_n": 90, "tag": ""} for k in ("P_HIGH", "P_LOW")}
    got, wrong = entry_of(rows, detail, table=without, words=words)
    check("1 where the table of words has a row without a reading, the place gives no word", wrong == [] and [(r["state"], r["readings"][0]["word"]) for r in got["rows"]] == [("none", words["sig_no_cutoff"]), ("place", "Low")]
          and got["rows"][0]["says"] == [] and got["rows"][0]["words"][-1]["meaning"] != "" and got["rows"][0]["results"]["cutoffs"] == "", [r["readings"] for r in got["rows"]])
    check("1 the place says that it is no tested cutoff, and only the place", all((r["says"] == [words["sig_place_only"]]) == (r["state"] == "place") for r in entry["rows"]))
    # the word of the place is worked out here: a file whose signatures have no word of the tool, in whatever way, reads the same
    for name, tag in (("no field", None), ("an empty one", ""), ("a word that is none", "not tested"), ("another word", "Low")):
        place = {"cut_minus1_sd": -1.0, "cut_plus1_sd": 1.0, "ref_n": 90, **({} if tag is None else {"tag": tag})}
        bare, wrong_ = entry_of([row(k, x, read()) for k, x in (("P_LOW", -2.0), ("P_MID", 0.0), ("P_HIGH", 2.0))], {k: dict(place) for k in ("P_LOW", "P_MID", "P_HIGH")}, words=words)
        check(f"1 without a word of the tool ({name}) high, average and low stand, each with what the word is",
              [r["results"]["reading"] for r in bare["rows"]] == ["Low", "Average", "High"] and all([S.said_in(f["runs"]) for f in S.resolved(r, {}, words)["of_word"]] == [words["sig_place_only"]] for r in bare["rows"]) and not wrong_, wrong_)
    check("1 no word is positive or negative where the tool does not say so", not re.search(r"positive|negative", json.dumps([r["results"] for r in entry["rows"]]), re.I))

    curve = {"C": {"n_cases": 80}}
    for n, said in ((90, True), (80, False)):
        for one in (row("P", 2.0, read()), row("B", 0.5, read("high", 0.2, 0.4, n=n))):
            data = file_of([one], {one["key"]: {"cut_minus1_sd": -1.0, "cut_plus1_sd": 1.0, "ref_n": n, "ref_lineage": "C"}})
            data["sig_detail"]["cohorts"] = curve
            got = S.make(data, TABLE, {}, None, None, words)["rows"][0]
            check(f"1 {got['state']}: it is said where the cutoffs rest on other cases than the curve shows ({n})", bool(got["curve"]) == said and (not said or "80 reference cases" in got["curve"] and f"{n})" in got["curve"]), got["curve"])

    # ---- 2
    for key in ("LEFT", "LEVEL"):
        got = one_of(entry, key)
        check(f"2 {key}: no word and no cutoff, although the file has them", got["results"]["cutoffs"] == "" and got["readings"][0]["low"] is got["readings"][0]["high"] is None and got["readings"][0]["basis"] == "")
    check("2 each has its reason, and they stand behind the others", one_of(entry, "LEFT")["words"][0]["meaning"] == "An invented reason" and one_of(entry, "LEVEL")["words"][0]["meaning"].lower() == words["sig_not_at_level"]
          and [r["state"] for r in entry["rows"]][-2:] == ["not assessed"] * 2)
    none, wrong = entry_of([], {}, left=["X", "Y"])
    check("2 where none is assessed one sentence says so", none["none"] == words["sig_none_assessed"] and len(none["rows"]) == 2 and not wrong and entry["none"] == "")
    check("2 or the sentence of the tool, where it has one", entry_of([], {}, left=["X"], input_line="The tool did not read this input.")[0]["none"] == "The tool did not read this input.")
    low = row("DILUTED", 0.5, read("high", 0.2, 0.4))
    low["levels"]["50"] = {"assessed": True, "band": "report", "readings": [read("low", 0.6, 0.8)]}
    check("2 the level is the one the tool uses", entry_of([low])[0]["rows"][0]["results"]["reading"] == "High" and
          entry_of([low], default_state="diluted sample", default_diluted_level=50)[0]["rows"][0]["results"]["reading"] == "Low")
    refused("2 a state of the level that is not known stops the builder", lambda: entry_of([low], default_state="another state"), "does not know")

    # ---- 3
    ages, same = (S.resolved(one_of(entry, k), {}, entry["words"]) for k in ("AGES", "SAME"))
    check("3 both ages stand, each with its cutoffs", [(r["about"], S.said_in(r["word"]["runs"]), r["cut"]) for r in ages["readings"]] == [("adult", "Low", [0.35, 0.5]), ("paediatric", "Indeterminate", [0.2, 0.5])])
    said = [S.said_in(f["runs"]) for f in ages["lines"]]
    check("3 it is said that they differ, and only where they do", words["sig_differ"] in said and words["sig_differ"] not in [S.said_in(f["runs"]) for f in same["lines"]])
    check("3 a meaning stands for each word, and once for the same word", len(ages["meanings"]) == 2 and len(same["meanings"]) == 1)
    check("3 the caution and the exception of the tool stand beside the reading", said[:2] == [words["sig_caution"], "An invented exception."] and one_of(entry, "SAME")["cautions"] == [])
    return entry


def not_read(words):
    regions = [{"region_id": f"R{i}", "label": f"region {i}", "has_read": i > 3} for i in range(1, 9)]
    places = {"M": {"R1": ("chr1", 1000, 1100), "R2": ("chr1", 9000, 9100), "R3": ("chr2", 1000, 1100)}}
    table = dict(TABLE, M={"words": {}, "limits": "A limit.", "source": "A source", "unread": "A region without a read counts with the mean."})
    data = row("M", 0.5, read("high", 0.2, 0.4), n_regions_with_read=5, n_regions_total=8)
    entry, wrong = entry_of([data], {"M": {"regions": regions}}, table=table, places=places, targets={"chr1": [(1200, 1300)]}, reach=500)
    got = entry["rows"][0]
    check("4 how many were read, and which not", (got["unread"]["read"], got["unread"]["total"]) == (5, 8) and [n[0] for n in got["unread"]["names"]] == ["region 1", "region 2", "region 3"] and not wrong, got["unread"])
    check("4 one at a target is missing by our own design, the others were not read", [n[1] for n in got["unread"]["names"]] == [True, False, False])
    check("4 the note has the numbers, what such a region does, and how many are by design",
          got["note"] == " ".join([S.filled(words["sig_read_regions"], read=5, total=8), "A region without a read counts with the mean.", S.filled(words["sig_by_design"], n=1, reach=500)]), got["note"])
    check("4 without the targets nothing is by design", all(not n[1] for n in entry_of([data], {"M": {"regions": regions}}, table=table, places=places)[0]["rows"][0]["unread"]["names"]))
    full = entry_of([data], {"M": {"regions": [dict(r, has_read=True) for r in regions]}}, table=table)[0]["rows"][0]
    check("4 where all were read there is no note", full["note"] == "" and full["count"] == S.filled(words["sig_read_regions"], read=8, total=8))
    genes = [{"gene": "MADEUP_GENE_1", "sample_log2tpm1": 1.0}, {"gene": "MADEUP_GENE_2", "sample_log2tpm1": None}]
    got = entry_of([row("G", 0.0, read())], {"G": {"genes": genes, "cut_minus1_sd": -1.0, "cut_plus1_sd": 1.0}})[0]["rows"][0]
    check("4 a gene without a value is named", got["unread"] == {"what": "genes", "read": 1, "total": 2, "names": [["MADEUP_GENE_2", False]]}, got["unread"])


def all_reads(words):
    """A signature read from the second alignment, and the words the tool names itself."""
    regions = [{"region_id": f"R{i}", "label": f"region {i}", "has_read": i > 1} for i in range(1, 9)]
    how = dict(table=dict(TABLE, M={"words": {}, "limits": "A limit.", "source": "A source", "unread": "A region without a read counts with the mean."}),
               places={"M": {"R1": ("chr1", 1000, 1100)}}, targets={"chr1": [(1200, 1300)]}, reach=500)
    data = row("M", 0.5, read("high", 0.2, 0.4), n_regions_with_read=7, n_regions_total=8, alignment_source="second_alignment")
    entry, wrong = entry_of([data], {"M": {"regions": regions}}, **how)
    got, count = entry["rows"][0], S.filled(words["sig_read_regions"], read=7, total=8)
    check("4 read from all reads: it is said beside the word, once, with the count", got["says"] == [words["sig_all_reads"] + " " + count] and got["count"] == "" and not wrong, (got["says"], got["count"], wrong))
    check("4 read from all reads: nothing is missing by our design, and the region that is missing is named", got["unread"]["names"] == [["region 1", False]] and S.filled(words["sig_by_design"], n=1, reach=500) not in got["note"], got["note"])
    main = entry_of([dict(data, alignment_source=None)], {"M": {"regions": regions}}, **how)[0]["rows"][0]
    check("4 the same signature of the main input is not said to rest on all reads", words["sig_all_reads"] not in " ".join(main["says"]) and main["unread"]["names"] == [["region 1", True]] and main["count"] == count)

    two = [read("low", 0.35, 0.5, "adult"), read("high", 0.1, 0.2, "pediatric")]
    check("4 two words of the tool are the words of the two ages", not entry_of([row("AGES", 0.3, *two, category_word="low | high")])[1])
    for said, readings in (("low | low", two), ("high", [read("low", 0.35, 0.5)]), ("high | low", two), ("low", two)):
        refused(f"4 the tool says {said!r} and the readings another word: the builder stops", lambda s=said, r=readings: entry_of([row("X", 0.3, *r, category_word=s)]), "the tool gives the word")
    check("4 a row without a word of the tool is held to none", not entry_of([row("X", 0.3, read("low", 0.35, 0.5), category_word="")])[1])


def wording(words):
    table = dict(TABLE, W={"words": {"high": {"shown": "Raised", "at": "above", "meaning": "What raised means."}}, "limits": "The limits.", "source": "The source", "unread": None})
    entry, wrong = entry_of([row("W", 0.5, read("high", 0.2, 0.4)), row("NO_ROW", 0.5, read("high", 0.2, 0.4), note="A note.", reference_line="A line."), row("NEW_WORD", 0.5, read("quite new", 0.2, 0.4))], table=table)
    own, no_row, new = (S.resolved(r, {}, entry["words"]) for r in entry["rows"])
    check("5 a row of the table gives the word, the meaning, the limits and the source",
          [S.said_in(f["runs"]) for f in (own["readings"][0]["word"], own["meanings"][0]["field"], own["limits"], own["source"])] == ["Raised", "What raised means.", "The limits.", "The source"])
    check("5 without one the text of the tool stands", [S.said_in(f["runs"]) for f in (no_row["readings"][0]["word"], no_row["meanings"][0]["field"], no_row["limits"], no_row["source"])] == ["High", "The tool on NO_ROW.", "A note.", "A line."])
    check("5 also for a word nobody foresaw", S.said_in(new["readings"][0]["word"]["runs"]) == "Quite new" and not wrong, wrong)
    check("5 the log names each", all(any(t.startswith(k) for t in entry["log"]) for k in ("NO_ROW, 'high'", "NEW_WORD, 'quite new'", "NO_ROW: ")) and not any(t.startswith("W") for t in entry["log"]), entry["log"])
    check("5 the full text of the tool is there", "The tool on W." in entry["rows"][0]["tool_says"])

    # ---- 6
    assets = REPO / "assets"
    held, places = S.read_words(assets), S.read_places(assets)
    advice = re.compile(r"\b(recommend|should be (treated|given)|consider (giving|treat)|indicat(ed|ion) for|candidate for|eligible|start(ing)? (treatment|therapy)|choose)\b", re.I)
    texts = [t for own in held.values() for t in [own["limits"], own["source"], own["unread"], *(w["meaning"] for w in own["words"].values())] if t]
    check("6 no sentence gives advice on treatment", texts and not [t for t in texts if advice.search(t)], [t for t in texts if advice.search(t)])
    check("6 every signature with a word has limits and a source, and every word a meaning", not [k for k, own in held.items() if k != "*" and (not own["limits"] or not own["source"] or not all(w["meaning"] for w in own["words"].values()))])
    check("6 a region ends behind its start", places and all(end > start for own in places.values() for _c, start, end in own.values()))
    with tempfile.TemporaryDirectory(prefix="signatures_") as folder:
        tmp, head = Path(folder), "\t".join(S.WORDS_COLUMNS)

        def table_of(*rows_):
            (tmp / S.WORDS_FILE).write_text("\n".join([head, *("\t".join(r) for r in rows_)]) + "\n")
            return lambda: S.read_words(tmp)
        good = ["A", "high", "High", "above", "m", "none", "none", "none", "seen"]
        check("6 a good row is read", table_of(good)()["A"]["words"]["high"]["meaning"] == "m")
        refused("6 a place of the score that there is not", table_of(good[:3] + ["over"] + good[4:]), "at is one of")
        refused("6 a word twice", table_of(good, good), "stands once")
        (tmp / S.WORDS_FILE).unlink()
        check("6 a folder without the table has no signatures", S.read_words(tmp) is None and S.read_places(tmp) == {} and S.make(file_of([]), None, {}, None, None, words) is None)


def changes(entry, words):
    b, c, p, ages, left = (one_of(entry, k) for k in ("B_LOW", "C_OUT", "P_MID", "AGES", "LEFT"))
    word, got = shown(b, edit(b, "low", "0.20", "0,05"), entry)
    check("7 a changed cutoff works the word out again", word == ["Indeterminate"] and got["own_cutoff"] and got["readings"][0]["tools"] == "Low below 0.20, High above 0.40", got["readings"])
    check("7 and the meaning goes with it", S.said_in(got["meanings"][0]["field"]["runs"]) == "between the two")
    check("7 one that is no number is none", shown(b, edit(b, "low", "0.20", "about 0.05"), entry)[0] == ["Low"] and not shown(b, edit(b, "low", "0.20", "about 0.05"), entry)[1]["own_cutoff"])
    check("7 a single limit too", shown(c, edit(c, "high", "0.40", "0.3"), entry)[0] == ["High"], shown(c, edit(c, "high", "0.40", "0.3"), entry)[0])
    check("7 at the place among the reference cases the word between is average", shown(p, edit(p, "high", "1.00", "3"), entry)[0] == ["Average"])
    check("7 of two ages only the one that was changed", shown(ages, edit(ages, "low:adult", "0.35", "0.1"), entry)[0] == ["Indeterminate", "Indeterminate"] and shown(ages, edit(ages, "high:pediatric", "0.50", "0.25"), entry)[0] == ["Low", "High"])
    check("7 one cutoff of the reader is not enough where the tool gives none", shown(left, edit(left, "low", "", "1"), entry)[0] == [words["sig_not_assessed"]])
    word, got = shown(left, {**edit(left, "low", "", "0.5"), **edit(left, "high", "", "1.5")}, entry)
    check("7 with both the reader's cutoffs read a signature the tool leaves out", word == ["High"] and got["own_cutoff"] and got["readings"][0]["tools"] == "", got["readings"])
    word, got = shown(b, {**edit(b, "word", "Low", "Raised by hand")}, entry)
    check("7 a word by hand stands and is marked", word == ["Raised by hand"] and got["readings"][0]["word"]["edited"] and S.said_in(got["meanings"][0]["field"]["runs"]) == words["sig_no_meaning"])
    word, got = shown(b, {**edit(b, "word", "High", "Raised by hand"), **edit(b, "low", "0.2", "0.1")}, entry)
    check("7 an edit whose original is another does not stand, and waits", word == ["Low"] and got["readings"][0]["word"]["waiting"] and got["readings"][0]["low"]["waiting"] and not got["own_cutoff"])
    check("7 what a rebuilt report is compared by holds no wording", set(b["results"]) == {"reading", "score", "cutoffs"})


def battery(entry, seed):
    """Edits of every kind on every signature, some over another original and some twice."""
    dice, jobs, values = random.Random(seed), [], ["0.1", "0,3", "−1.5", "5", "none", "", ".5", "1e3", "-0"]
    for row_ in entry["rows"]:
        base = S.resolved(row_, {}, entry["words"])
        fields = [r[n] for r in base["readings"] for n in ("low", "high", "word")] + [m["field"] for m in base["meanings"]] + base["lines"] + base["of_word"] + [base[n] for n in ("title", "place", "limits", "source", "note", "score")]
        jobs.append((row_, {}))
        for _ in range(14):
            edits = {}
            for f in dice.sample(fields, dice.randint(1, min(5, len(fields)))):
                cut = re.search(r":(low|high)(:|$)", f["name"])
                now = dice.choice(values) if cut else dice.choice([w["word"] for w in row_["words"]] + ["a word", "low"])
                was = f["original"] if dice.random() < 0.85 else "another original"
                edits[f["name"]] = {"was": [[was, ""]] if was else [], "is": [[now, dice.choice(["", "b"])]] if now else []}
            jobs.append((row_, edits))
    return jobs


def twins(entries):
    env = os.environ.get("REPORT_TEST_ENV", final_driver.DEFAULT_ENV)
    node = next((str(p) for p in (Path(env) / "bin" / "node", shutil.which("node")) if p and Path(p).is_file()), None)
    check("8 node is there to run the script of the page (REPORT_TEST_ENV, or node on the path)", node, env)
    if not node:
        return
    jobs = [(entry, row_, edits) for n, entry in enumerate(entries) for row_, edits in battery(entry, n)]
    with tempfile.TemporaryDirectory(prefix="signatures_") as folder:
        tmp = Path(folder)
        (tmp / "harness.js").write_text(HARNESS)
        (tmp / "jobs.json").write_text(json.dumps([{"row": r, "edits": e, "entry": {"looks": n["looks"], "words": n["words"]}} for n, r, e in jobs]))
        done = subprocess.run([node, str(tmp / "harness.js"), str(JS), str(tmp / "jobs.json")], capture_output=True, text=True)
    check("8 the script runs", done.returncode == 0, done.stderr)
    if done.returncode:
        return
    ours = []
    for entry, row_, edits in jobs:
        got = S.resolved(row_, edits, entry["words"])
        ours.append([got, [S.look_of(entry, r) for r in got["readings"]]])
    apart = [(r["key"], e) for (_n, r, e), a, b in zip(jobs, ours, json.loads(done.stdout)) if json.loads(json.dumps(a)) != b]
    check(f"8 both give the same for {len(jobs)} sets of edits", len(jobs) > 200 and not apart, apart[:2])
    check("8 the sets change words, cutoffs and nothing", {bool(g["own_cutoff"]) for g, _l in ours} == {True, False} and any(r["word"]["waiting"] for g, _l in ours for r in g["readings"]))


# ------------------------------------------------------- the tool's own tables

def of_the_tool(words):
    said = {n: re.search(rf"^\s*{n}\s*=\s*'([^']+)'", CONFIG, re.M).group(1) for n in ("sparsh_multiome_dir", "conda_sparsh_multiome")}
    python = Path(said["conda_sparsh_multiome"]) / "bin" / "python"
    if not Path(said["sparsh_multiome_dir"], "configs").is_dir() or not python.is_file():
        print("SKIP  9 the tool is not on this computer: its own tables were not read")
        return []
    with tempfile.TemporaryDirectory(prefix="signatures_") as folder:
        out = Path(folder) / "tool.json"
        done = subprocess.run([str(python), "-B", str(HERE / "tool_signature_tables.py"), said["sparsh_multiome_dir"], str(out)], capture_output=True, text=True)
        check("9 the tool reads the scores made here", done.returncode == 0, done.stderr)
        if done.returncode:
            return []
        held = json.loads(out.read_text())
    table, entries, told, more, bare, seen = S.read_words(REPO / "assets"), [], [], [], set(), set()
    for case in held["cases"]:
        raw = case["data"]["signature_rows"]
        data = dict(case["data"], signature_rows=S.kept(raw))
        entry, details, of = S.make(data, table, S.read_places(REPO / "assets"), None, None, words), data["sig_detail"]["signatures"], {r["key"]: r for r in raw["rows"]}
        entries.append(entry)
        where = f"{case['lineage']}, score {case['at']}"
        told += [f"{where}: {t}" for t in S.check(entry, data) + entry["log"]]
        if sorted(r["key"] for r in entry["rows"]) != sorted(raw["all_rows"]) or len(set(raw["all_rows"])) != len(raw["all_rows"]):
            more.append(f"{where}: not every signature stands once")
        expected = set(held["assessed"][case["lineage"]]) | {r["key"] for r in raw["rows"] if r["direct_methylation"]}
        if {r["key"] for r in entry["rows"] if r["state"] != "not assessed"} != expected:
            more.append(f"{where}: the signatures that are assessed are not those of its status table")
        for got in entry["rows"]:
            own, detail = of.get(got["key"]), details.get(got["key"]) or {}
            level = own["levels"]["100"] if own else {"assessed": False, "readings": []}
            a = not level["assessed"]
            b = not a and any(r["word"] and r["cut_low"] is not None for r in level["readings"])
            c = not a and own.get("etp_lower_end") is not None
            d = not a and not b and not c and detail.get("cut_minus1_sd") is not None and "none" not in (table.get(got["key"]) or {"words": ()})["words"]
            applies = [name for name, holds in (("not assessed", a), ("cutoffs", b), ("limit", c), ("place", d)) if holds]
            seen |= {(case["at"], got["state"])}
            if not applies:
                bare.add((case["lineage"], got["key"]))
            if len(applies) > 1 or got["state"] != (applies or ["none"])[0]:
                more.append(f"{where}, {got['key']}: {applies}, printed as {got['state']}")
            if got["state"] == "not assessed" and (got["results"]["reading"] != words["sig_not_assessed"] or got["results"]["cutoffs"]):
                more.append(f"{where}, {got['key']}: a reading of a signature that is not assessed")
            if got["state"] == "none" and (got["results"]["reading"] != words["sig_no_cutoff"] or got["results"]["cutoffs"]):
                more.append(f"{where}, {got['key']}: a word or a cutoff the tool does not give")
    check("9 every signature of every lineage stands once, with one kind of reading, that of the tool", not more and len(held["cases"]) == 15, more[:4])
    check("9 every word and cutoff agrees with the tool, and the table of words has them all", not told, told[:4])
    check("9 every kind was met, below, between and above", all((at, kind) in seen for at in ("below", "middle", "above") for kind in ("not assessed", "cutoffs", "limit", "place")), sorted(seen))
    print(f"  the tool assesses {sum(len(v) for v in held['assessed'].values())} signatures of expression in its lineages; "
          f"without a word and a cutoff of its own: {len(bare)}, printed as {words['sig_no_cutoff']!r}")
    return entries


# --------------------------------------------------------------------- the page

LOOK = r"""() => { const b = document.querySelector('article.fr [data-block="signatures"]'), S = window.REPORT_PAGE.selection(), T = n => n.textContent.replace(/\s+/g, ' ').trim();
  return { block: b ? T(b) : null, rows: b ? Array.from(b.querySelectorAll('table.fr-signatures > tbody > tr:not(.fr-below)')).map(r => T(r)) : [],
    fields: b ? Object.fromEntries(Array.from(b.querySelectorAll('[data-text]')).map(n => [n.getAttribute('data-text'), T(n)])) : {}, marked: b ? Array.from(b.querySelectorAll('.fr-edited')).length : 0,
    edits: JSON.parse(JSON.stringify(S.edits)), ticked: S.keys("tool_signatures"), notice: !!document.getElementById('final-differs') }; }"""
TAB = r"""() => { const p = document.querySelector('.cr-tool[data-picture="signatures"]'), T = n => n.textContent.replace(/\s+/g, ' ').trim();
  return { rows: Object.fromEntries(Array.from(p.querySelectorAll('.cr-sig-table tbody tr')).map(r => [r.getAttribute('data-sig-row'), Array.from(r.children).map(T)])),
    left: Array.from(p.querySelectorAll('.cr-sig-left li')).map(T), card: p.querySelector('.cr-sig-card') ? T(p.querySelector('.cr-sig-card')) : null, chosen: p.querySelector('.cr-sig-card') ? p.querySelector('.cr-sig-card').getAttribute('data-card') : null,
    undo: p.querySelector('[data-act="undo-signatures"]').disabled, marked: p.querySelectorAll('.fr-edited').length, scales: p.querySelectorAll('.cr-sig-scale svg').length,
    cuts: Array.from(p.querySelectorAll('.cr-sig-cut')).map(n => n.value), shown: !!p.offsetParent }; }"""
TO_TAB = "() => { document.getElementById('final-close').click(); window.REPORT_PAGE.showTab('methylation', 'pictures'); }"
TO_FINAL = "() => { document.getElementById('final-open').click(); }"
TABLE_OF = '.cr-tool[data-picture="signatures"] '


def page(words):
    held = {}

    def tasks(tmp, manifest, given, _report):
        entry = manifest["tool_pictures"]["signatures"]
        by = {s: [r for r in entry["rows"] if r["state"] == s] for s in ("cutoffs", "limit", "place", "none", "not assessed")}
        two = next(r for r in by["cutoffs"] if len(r["readings"]) == 2)
        regions = next(r for r in by["cutoffs"] if len(r["readings"]) == 1 and r["unread"])
        ticked = [two, regions, by["limit"][0], by["none"][0], by["not assessed"][0]]
        given["tables"][S.TABLE] = [{"key": r["key"], "cells": dict(r["results"])} for r in ticked]
        held.update(entry=entry, two=two, regions=regions, ticked=ticked, place=by["place"][0], limit=by["limit"][0])
        older = copy.deepcopy(given)
        older["tables"][S.TABLE][0]["cells"]["reading"] = "an earlier word"
        (tmp / "older.json").write_text(json.dumps(older))
        saved, name = str(tmp / "saved.selection.json"), S.name_of
        age = two["readings"][0]["group"]
        cut = f'{TABLE_OF}.cr-sig-card [data-edit="{name(two["key"], "low:" + age)}"]'
        limits, high = name(regions["key"], "limits"), name(regions["key"], "high:" + regions["readings"][0]["group"])
        held.update(age=age, limits=limits, high=high, low=name(two["key"], "low:" + age), word=name(two["key"], "word:" + age))
        held["way"] = float(two["score"]) - 1

        def at(n):
            return f'#final-body [data-text="{n}"]'
        return [
            ["", "load", str(tmp / "given.selection.json")], ["start", "ask", LOOK], ["paper start", "paper"],
            ["", "ask", TO_TAB], ["", "click", f'{TABLE_OF}.cr-sig-name[data-key="{two["key"]}"]'], ["tab", "ask", TAB],
            ["", "type", cut, str(held["way"])], ["tab cut", "ask", TAB],
            ["", "click", f'{TABLE_OF}.cr-sig-name[data-key="{regions["key"]}"]'], ["", "type", f'{TABLE_OF}.cr-sig-card [data-edit="{limits}"]', "What the reader says of the limits."], ["tab limits", "ask", TAB],
            ["", "click", f'{TABLE_OF}[data-tick-key="{held["place"]["key"]}"]'],
            ["", "ask", TO_FINAL], ["", "ask", "() => 0"], ["final", "ask", LOOK], ["paper", "paper"],
            ["", "type", at(high), "9"], ["final cut", "ask", LOOK],
            ["", "save", saved], ["", "load", saved], ["loaded", "ask", LOOK], ["paper loaded", "paper"],
            ["", "ask", TO_TAB], ["tab again", "ask", TAB], ["", "click", f'{TABLE_OF}.cr-sig-name[data-key="{two["key"]}"]'], ["", "click", f'{TABLE_OF}.cr-sig-card [data-undo="{held["low"]}"]'], ["one", "ask", LOOK],
            ["", "click", f'{TABLE_OF}[data-act="undo-signatures"]'], ["all", "ask", LOOK], ["tab all", "ask", TAB],
            ["", "load", str(tmp / "older.json")], ["older", "ask", LOOK], ["paper older", "paper"],
            ["command", "command", saved, str(tmp / "final.html")], ["", "show", str(tmp / "final.html")], ["command page", "paper"]]
    seen = final_driver.run(__file__, tasks)
    if seen is None:
        print("SKIP  10 the page: no browser (REPORT_TEST_ENV)")
        return check("10 the browser is there", False)
    check("10 the browser did what was asked", "failed" not in seen, seen.get("failed"))
    if "failed" in seen:
        return
    say, two, regions, entry = final_driver.words, held["two"], held["regions"], held["entry"]
    check("10 no error of the page", not seen["errors"], seen["errors"][:3])
    start = seen["start"]
    check("10 the final report has a line for each that is included, in the order of the table", len(start["rows"]) == len(held["ticked"]) and all(any(r["title"] in line for line in start["rows"]) for r in held["ticked"]), start["rows"])
    check("10 each with its word, score, cutoffs, meaning and limits", all(t in start["block"] for r in held["ticked"] if r["state"] != "not assessed" for t in [r["said"], *(x["word"] for x in r["readings"])])
          and "a made-up limit of this signature." in start["block"].lower() and words["sig_differ"] in start["block"], start["block"])
    check("10 the sentence on research use stands under the heading", "Research use only" in start["block"] and "does not feed the classification" in start["block"])
    check("10 no picture without its own box", "<svg" not in seen["paper start"].split('data-block="signatures"')[1].split("</section>")[0])

    tab = seen["tab"]
    read_ = [r["key"] for r in entry["rows"] if r["state"] != "not assessed"]
    check("10 the tab has every signature that is assessed, the others in their list", tab["shown"] and list(tab["rows"]) == read_ and len(tab["left"]) == len(entry["rows"]) - len(read_) and tab["chosen"] == two["key"], tab)
    check("10 the card has a scale for each age, the cutoffs and the source", tab["scales"] == len(two["readings"]) and tab["cuts"] == [x for r in two["readings"] for x in (r["low"], r["high"])] and two["source"] in tab["card"] and tab["undo"], tab["cuts"])
    was, now = tab["rows"][two["key"]], seen["tab cut"]["rows"][two["key"]]
    check("10 a changed cutoff changes the word on the tab and says whose it is", was[2] != now[2] and "Indeterminate" in now[2] and words["sig_reader_cutoff"] in now[4] and seen["tab cut"]["marked"] > 0 and not seen["tab cut"]["undo"], [was, now])
    final = seen["final"]
    check("10 the changes of the tab stand in the final report", final["fields"][held["limits"]] == "What the reader says of the limits." and words["sig_reader_cutoff"] in final["block"] and set(final["edits"]) == {held["limits"], held["low"]}
          and len(final["rows"]) == len(start["rows"]) + 1 and held["place"]["key"] in final["ticked"], [final["fields"], final["edits"]])
    check("10 and on paper, the cutoff of the tool beside the reader's", "What the reader says of the limits." in say(seen["paper"]) and words["sig_reader_cutoff"] in say(seen["paper"]) and two["readings"][0]["low"] in say(seen["paper"]))
    cut = seen["final cut"]
    check("10 a cutoff changed in the final report changes the word there", held["high"] in cut["edits"] and any(line.startswith(regions["title"] + "Indeterminate") for line in cut["rows"]) and any(line.startswith(regions["title"] + regions["readings"][0]["word"]) for line in final["rows"]),
          [line for line in cut["rows"] if regions["title"] in line])
    check("10 all of it stands after saving and loading", {k: seen["loaded"][k] for k in ("block", "fields", "edits", "ticked")} == {k: cut[k] for k in ("block", "fields", "edits", "ticked")})
    check("10 and on the tab", words["sig_reader_cutoff"] in seen["tab again"]["rows"][two["key"]][4] and words["sig_reader_cutoff"] in seen["tab again"]["rows"][regions["key"]][4])
    check("10 one change goes back by itself", set(seen["one"]["edits"]) == {held["limits"], held["high"]}, seen["one"]["edits"])
    check("10 all go back after one question", seen["all"]["edits"] == {} and seen["tab all"]["undo"] and seen["tab all"]["rows"][two["key"]][2:] == was[2:] and len(seen["questions"]) == 1, [seen["all"]["edits"], seen["questions"]])
    check("10 a changed result is one line on the screen", seen["older"]["notice"] and not start["notice"])
    check("10 and nothing on paper", say(seen["paper older"]) == say(seen["paper start"]) and "changed" not in say(seen["paper older"]).lower().split("research use only")[0][-400:])
    check("10 the command line prints the page of the browser", seen["command"][0] == 0 and say(seen["command page"]) == say(seen["paper loaded"]), seen["command"][1])
    check("10 the line of the build is not in the printed report", not re.search(r"\bbuild [0-9a-f]{7,}", say(seen["paper"]), re.I))


def main():
    if sys.argv[1:2] == ["--drive"]:
        return final_driver.drive(*sys.argv[2:5])
    words = labels()
    entry = kinds(words)
    not_read(words)
    all_reads(words)
    wording(words)
    changes(entry, words)
    twins([entry, *of_the_tool(words)])
    page(words)
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
