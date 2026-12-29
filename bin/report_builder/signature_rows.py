#!/usr/bin/env python3
"""
signature_rows.py

What the methylation tool reads of each signature, as the report says it: the reading,
the cutoffs, the score, the place among the reference cases, what the reading means,
its limits, and what was not read. The rows come from the tool's file of figures
(tool_pictures.read_figures) and from no list here; nothing is read anew. The words
around them come from two tables:

  assets/report_signature_words.tsv     a reading in one sentence, its limits, its source
  assets/report_signature_regions.tsv   where the regions of a signature lie, so that one
                                        that is missing by our own design is named as such

Which reading a signature has, in this order:

  not assessed   the tool lists it so, or does not assess it at the level it uses.
                 Nothing else of it is said, although the file holds a word and cutoffs
  limit          the tool reads it against one limit
  cutoffs        its reading has a word and two cutoffs
  place          neither, but the file has the two ends of the middle of the reference
                 cases: high, low or average by them. The word is worked out here and does not
                 rest on a word of the tool; what it is stands beside it (of_word)
  none           the tool gives neither a word nor a cutoff, or the table of words has a row for the
                 signature without a reading: then its place gives it no word either

A signature the tool read from its second alignment (`alignment_source` of the row) was read from
all reads: that stands beside its word with the count of what was read, and no region of it is missing
by our design. Where the tool names the word of a row (`category_word`; two, for two age groups),
the readings here must be the same words, else the builder stops.

`resolved` is what stands on the tab and in the final report, with what the reader wrote
over it; report_signatures.js does the same in the browser (tests/test_report_signatures.py
holds the two to each other). A reader's cutoff works the word out again. The names of the
texts are those of the edits of the final report: sig:KEY:FIELD.
"""

from __future__ import annotations

import re
from pathlib import Path

import report_config

WORDS_FILE, REGIONS_FILE = "report_signature_words.tsv", "report_signature_regions.tsv"
WORDS_COLUMNS = ["signature", "word", "shown", "at", "meaning", "limits", "source", "unread", "checked"]
REGIONS_COLUMNS = ["signature", "region", "chrom", "start", "end"]
DISTANCE = "target_distance_bp"
GIVEN = "multiome_reads"                 # the kind of file that says which reads the tool was given
PANEL = "hg38"                           # the target file of the panel, on the reference of the regions
ANY, NONE = "*", "none"
AT = ("above", "between", "below", NONE)
LIMIT, CUTOFFS, PLACE, OPEN, LEFT = "limit", "cutoffs", "place", NONE, "not assessed"
TABLE = "tool_signatures"                # the name of these rows in the final report
PREFIX = "sig:"
UNDILUTED, DILUTED, STATES = "100", "diluted sample", ("not set", "low blasts of the leukemia itself")
OF_ROW = ("key", "label", "value", "text", "second_line", "note", "reference_line", "score_note", "coverage_flag_line", "exception_line", "unscored_genes",
          "alignment_source", "category_word", "etp_lower_end", "etp_reading_short", "etp_reading_line", "etp_ref_n", "n_regions_with_read", "n_regions_total", "n_sites_with_read", "n_sites_total")
OF_READING = ("age_group", "reference", "n_reference", "percentile", "word", "cut_low", "cut_high", "cut_words")
CAUTION = "caution"
ALL_READS, BOTH = "second_alignment", " | "       # `alignment_source` of a row read from all reads; between two words of the tool
NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)")


class SignatureError(report_config.ConfigError):
    pass


# -------------------------------------------------------------------- the tables

def read_words(assets) -> dict | None:
    """{signature: {words: {word: {shown, at, meaning}}, limits, source, unread}}, or None where
    the folder of assets has no such table."""
    path = Path(assets) / WORDS_FILE
    if not path.is_file():
        return None
    out = {}
    for row in report_config.read_asset(path, WORDS_COLUMNS):
        where = f"{WORDS_FILE}, {row['signature']}, {row['word']}"
        own = out.setdefault(row["signature"], {"words": {}, "limits": None, "source": None, "unread": None})
        said = {k: None if row[k] == NONE else row[k] for k in ("shown", "meaning", "limits", "source", "unread")}
        if row["at"] not in AT:
            raise SignatureError(f"{where}: at is one of {', '.join(AT)}")
        if row["word"] == ANY:
            own.update({k: said[k] for k in ("limits", "source", "unread")})
        elif row["word"] in own["words"]:
            raise SignatureError(f"{where}: a word stands once for a signature")
        else:
            own["words"][row["word"]] = {"shown": said["shown"], "at": row["at"], "meaning": said["meaning"]}
    return out


def read_places(assets) -> dict:
    """{signature: {region: (chrom, start, end)}}; empty without the table."""
    path, out = Path(assets) / REGIONS_FILE, {}
    for row in report_config.read_asset(path, REGIONS_COLUMNS) if path.is_file() else []:
        out.setdefault(row["signature"], {})[row["region"]] = (row["chrom"], *(report_config.whole(row[k], f"{REGIONS_FILE}, {row['region']}") for k in ("start", "end")))
    return out


def distance(path) -> int | None:
    """How near a target a read was left out of what the tool was given, as the step that chose
    the reads states it (bin/off_target_reads.py); None where it states none."""
    head, *rows = [line.split("\t") for line in Path(path).read_text(encoding="utf-8").splitlines() if line]
    said = dict(zip(head, rows[0])).get(DISTANCE) if rows else None
    return report_config.whole(said, f"{Path(path).name}, {DISTANCE}") if said and said.isdigit() else None


# ----------------------------------------------------- what is kept of the file

def level_of(section) -> str:
    """The level the page of the tool reads its rows at: undiluted, unless the file says that
    the sample is diluted. The level itself is not handed on."""
    state = section.get("default_state")
    if state == DILUTED:
        return str(section["default_diluted_level"])
    if state not in (None, *STATES):
        raise SignatureError(f"the rows of the signatures have a state this report does not know: {str(state)[:40]!r}")
    return UNDILUTED


def kept(section) -> dict:
    """The parts of signature_rows the report is made of."""
    out = {"all_rows": section.get("all_rows"), "rows": None, "left": None}
    if not isinstance(section.get("rows"), list) or not isinstance(section.get("not_assessed"), list) or not all("levels" in r for r in section["rows"]):
        return out
    at, out["rows"], out["left"] = level_of(section), [], [{"key": str(r["key"]), "label": str(r["label"]), "reading": str(r["reading"])} for r in section["not_assessed"]]
    for row in section["rows"]:
        read = row["levels"][at]
        # the tool makes its word at the undiluted level, so at another one there is none to hold ours to
        out["rows"].append(dict({k: row.get(k) for k in OF_ROW}, category_word=row.get("category_word") if at == UNDILUTED else None, assessed=bool(read["assessed"]), band=read["band"],
                                readings=[{k: r.get(k) for k in OF_READING} for r in read["readings"]]))
    out["line"] = str(section.get("input_line") or "")
    return out


# --------------------------------------------------------------- one signature

def filled(wording, **values) -> str:
    for name, value in values.items():
        wording = wording.replace("{" + name + "}", str(value))
    return wording


def number(text):
    """The number a reader wrote, or None (number of report_signatures.js)."""
    t = re.sub(r"\s+", "", str(text)).replace("−", "-").replace(",", ".")
    return float(t) if NUMBER.fullmatch(t) else None


def fixed(x, digits) -> str:
    """A number with its places (fixed of report_signatures.js)."""
    text = f"{x:.{digits}f}"
    return text[1:] if float(text) == 0 and text.startswith("-") else text


def at_of(score, low, high, limit) -> str:
    """Where a score lies. On a cutoff it lies between; on a single limit it has reached it."""
    if limit:
        return "above" if score >= high else "below"
    return "above" if score > high else "below" if score < low else "between"


def digits_of(score, cuts) -> int:
    """The fewest places, two to four, at which the numbers as printed keep their order."""
    numbers = [score] + [c for pair in cuts for c in pair if c is not None]
    for digits in (2, 3):
        if all((a < b) == (round(a, digits) < round(b, digits)) for a in numbers for b in numbers):
            return digits
    return 4


def cut_text(words, low, high, limit) -> str:
    if limit:
        return filled(words["sig_at_least"], value=high)
    return filled(words["sig_low"], value=low) + ", " + filled(words["sig_high"], value=high)


def state_of(row, detail, words=()) -> str:
    """Which of the five a signature is (the head of this file); `words`: the readings the table has for it."""
    if not row["assessed"]:
        return LEFT
    if row["etp_lower_end"] is not None:
        return LIMIT
    if any(r["word"] and r["cut_low"] is not None and r["cut_high"] is not None for r in row["readings"]):
        return CUTOFFS
    if NONE not in words and detail and detail.get("cut_minus1_sd") is not None and detail.get("cut_plus1_sd") is not None:
        return PLACE
    return OPEN


def readings_of(row, detail, state) -> list:
    """[{group, word, low, high, basis, n}] of a signature that is assessed."""
    if state == LIMIT:
        return [{"group": "", "word": str(row["etp_reading_short"]).split("; ")[-1], "low": None, "high": float(row["etp_lower_end"]), "basis": str(row["etp_reading_line"] or ""), "n": None}]
    if state == CUTOFFS:
        return [{"group": r["age_group"] or "", "word": r["word"], "low": float(r["cut_low"]), "high": float(r["cut_high"]), "basis": f"{r['reference']}: {r['cut_words']}", "n": r["n_reference"]}
                for r in row["readings"] if r["word"]]
    if state == PLACE:
        low, high = float(detail["cut_minus1_sd"]), float(detail["cut_plus1_sd"])
        word = {"above": "high", "below": "low", "between": "average"}[at_of(row["value"], low, high, False)]
        return [{"group": "", "word": word, "low": low, "high": high, "basis": None, "n": detail.get("ref_n")}]
    return [{"group": "", "word": None, "low": None, "high": None, "basis": "", "n": None}]


def same_words(row, readings):
    """The word the tool names for a row is the word of its readings here, one for each; a
    difference stops the builder. A word of a single limit stands in the tool's line behind its score."""
    said = str(row.get("category_word") or "")
    if said and said.split(BOTH) != [str(r["word"]) for r in readings] and [said.split("; ")[-1]] != [str(r["word"]) for r in readings]:
        raise SignatureError(f"{row['key']}: the tool gives the word {said!r}, and the report reads {BOTH.join(str(r['word']) for r in readings)!r}")


def unread_of(row, detail, places, targets, reach) -> dict | None:
    """What of a signature was not read: {what, read, total, names: [[name, by design]]}; None
    where the file does not say what it is made of. By design: no read was given to the tool there."""
    detail = detail or {}
    regions = [r for r in detail.get("regions") or [] if "has_read" in r]

    def ours(name):
        if targets is None or reach is None or name not in places:
            return False
        chrom, start, end = places[name]
        return any(start < e + reach and s - reach < end for s, e in targets.get(chrom, ()))
    if regions:
        lost = [r for r in regions if not r["has_read"]]
        return {"what": "regions", "read": len(regions) - len(lost), "total": len(regions), "names": [[str(r.get("label") or r.get("gene") or r["region_id"]), ours(r["region_id"])] for r in lost]}
    for what in ("regions", "sites"):
        if row.get(f"n_{what}_total"):
            return {"what": what, "read": int(row[f"n_{what}_with_read"] or 0), "total": int(row[f"n_{what}_total"]), "names": []}
    genes = {str(g["gene"]): g.get("sample_log2tpm1") is not None for g in detail.get("genes") or []}
    genes.update({str(g): False for g in row["unscored_genes"] or []})
    return {"what": "genes", "read": sum(genes.values()), "total": len(genes), "names": [[g, False] for g, there in genes.items() if not there]} if genes else None


def thousands(n) -> str:
    return f"{int(n):,}"


def of_group(words, group) -> str:
    """The reference cases of an age group in words; a name the words lack as the tool gives it."""
    return f"{words.get(f'sig_group_{group}') or group} " if group else ""


def place_of(row, detail, words) -> str:
    """The place among the reference cases: of each reading where the tool gives it, else on the curve."""
    said = [(r["percentile"], r["n_reference"], r["age_group"]) for r in row["readings"] if r["percentile"] is not None and r["n_reference"]]
    if not said and detail and detail.get("sample_pct") is not None and detail.get("ref_n"):
        said = [(detail["sample_pct"], detail["ref_n"], None)]
    return "; ".join(filled(words["sig_place"], share=f"{p:g}", n=thousands(n), group=of_group(words, g)) for p, n, g in said) or words["sig_no_place"]


def cases_of(detail, cohorts):
    """How many cases the curve of a signature draws, or None."""
    own, cohort = (detail or {}).get("jung84_ref") or {}, cohorts.get((detail or {}).get("ref_lineage")) or {}
    return own.get("n_cases") or cohort.get("n_cases")


def one(row, detail, drawn, table, places, targets, reach, words, log) -> dict:
    """A signature that is assessed, as the report holds it."""
    own, score = table.get(row["key"]), float(row["value"])
    state = state_of(row, detail, (own or {"words": ()})["words"])
    readings, beside = readings_of(row, detail, state), row.get("alignment_source") == ALL_READS
    same_words(row, readings)
    general, own = table.get(ANY, {"words": {}}), own or {"words": {}, "limits": None, "source": None, "unread": None}
    digits = digits_of(score, [(r["low"], r["high"]) for r in readings])
    tools = [str(t) for t in (row["text"], row["second_line"], row["note"], row["coverage_flag_line"], row["exception_line"], (detail or {}).get("definition"), (detail or {}).get("reading_line")) if t]
    instead = next((str(t) for t in (row["text"], (detail or {}).get("reading_line"), row["note"]) if t), None)
    # the words a cutoff of the reader can lead to: those of the table, else those of any signature
    listed = {w: v for w, v in own["words"].items() if w != NONE}
    for word, said in general["words"].items():
        if said["at"] not in {v["at"] for v in listed.values()} and not (state == LIMIT and said["at"] == "between") and (said["at"] != "between" or (word == "average") == (state == PLACE)):
            listed[word] = said
    out = {"key": row["key"], "title": row["label"], "state": state, "score": score, "said": fixed(score, digits), "digits": digits, "limit": state == LIMIT, "readings": [], "words": []}
    for r in readings:
        word = r["word"] if r["word"] is not None else NONE
        said = own["words"].get(word)
        if said is None:
            log.append(f"{row['key']}, {word!r}: {WORDS_FILE} has no row; the report shows the text of the tool")
            said = dict(general["words"].get(word) or {"shown": word[:1].upper() + word[1:], "at": NONE if word == NONE else at_of(score, r["low"], r["high"], state == LIMIT)})
            said["meaning"] = said.get("meaning") or instead
        listed[word] = said if word != NONE else dict(said, shown=words["sig_no_cutoff"])
        basis = r["basis"] if r["basis"] is not None else words["sig_basis_place"]
        out["readings"].append({"group": r["group"], "about": of_group(words, r["group"]).strip(), "word": listed[word]["shown"], "low": None if r["low"] is None else fixed(r["low"], digits),
                                "high": None if r["high"] is None else fixed(r["high"], digits), "basis": filled(basis, n=thousands(r["n"])) if r["n"] else basis})
    out["words"] = [{"word": v["shown"], "at": v["at"], "meaning": v["meaning"] or ""} for v in listed.values()]
    out["place"] = place_of(row, detail, words)
    if own["limits"] is None:
        log.append(f"{row['key']}: {WORDS_FILE} has no limits")
    out["limits"] = own["limits"] or str(row["note"] or "")
    out["source"] = own["source"] or str(row["reference_line"] or (detail or {}).get("source") or "")
    out["cautions"] = [t for t in (words["sig_caution"] if row["band"] == CAUTION else "", row["exception_line"], row["coverage_flag_line"]) if t]
    out["says"] = [words["sig_place_only"]] if state == PLACE else []
    gone = unread_of(row, detail, places.get(row["key"]) or {}, None if beside else targets, reach)
    out["unread"] = gone
    out["count"] = filled(words[f"sig_read_{gone['what']}"], read=thousands(gone["read"]), total=thousands(gone["total"])) if gone else ""
    if beside:                                   # the count stands beside the word, and nowhere a second time
        out["says"].append(" ".join(t for t in (words["sig_all_reads"], out["count"]) if t))
        out["count"] = ""
    ours = sum(1 for _name, design in gone["names"] if design) if gone else 0
    out["note"] = " ".join(t for t in (out["count"], own["unread"], filled(words["sig_by_design"], n=ours, reach=thousands(reach)) if ours else "") if t) if gone and gone["total"] > gone["read"] else ""
    # the curve and the cutoffs: two sets of reference cases
    rest_on = [(r["reference"], r["n_reference"]) for r in row["readings"] if r["word"]] if state == CUTOFFS else [(words["sig_reference_place"], r["n"]) for r in readings] if state == PLACE else []
    others = sorted({(name, n) for name, n in rest_on if drawn and n and n != drawn})
    out["curve"] = filled(words["sig_other_reference"], n=thousands(drawn), references="; ".join(f"{name}, {thousands(n)}" for name, n in others)) if others else ""
    out["tool_says"] = list(dict.fromkeys(tools))
    out["results"] = results(out)
    return out


def make(data, table, places, targets, reach, labels) -> dict | None:
    """{rows, none, choices, words, log}: the signatures that are assessed, then those that are not, each
    with its reason; `choices`: the readings a reader can choose by hand. None where the file holds no rows. `targets`: {chrom: [(start, end)]} of the panel
    where the tool was given only the reads outside them, else None."""
    section = (data or {}).get("signature_rows") or {}
    if table is None or section.get("rows") is None:
        return None
    words = {k: v for k, v in labels.items() if k.startswith("sig_")}
    details, cohorts = ((data.get("sig_detail") or {}).get(k) or {} for k in ("signatures", "cohorts"))
    log, rows, left = [], [], []
    for row in section["rows"]:
        if row["assessed"] and row["value"] is not None:
            rows.append(one(row, details.get(row["key"]), cases_of(details.get(row["key"]), cohorts), table, places, targets, reach, words, log))
        else:
            left.append({"key": row["key"], "label": row["label"], "reading": words["sig_not_at_level"]})
    general = [{"word": v["shown"], "at": v["at"], "meaning": v["meaning"] or ""} for w, v in (table.get(ANY) or {"words": {}})["words"].items() if w != "average"]
    out = []
    for r in left + section["left"]:
        detail = details.get(r["key"]) or {}
        score = detail.get("sample_score")
        out.append({"key": r["key"], "title": r["label"], "state": LEFT, "score": None if score is None else round(float(score), 4), "said": "" if score is None else fixed(float(score), 2), "digits": 2, "limit": False,
                    "readings": [{"group": "", "about": "", "word": words["sig_not_assessed"], "low": None, "high": None, "basis": ""}],
                    "words": [{"word": words["sig_not_assessed"], "at": NONE, "meaning": r["reading"][:1].upper() + r["reading"][1:]}] + general,
                    "place": words["sig_no_place"], "limits": "", "source": "", "cautions": [], "says": [], "unread": None, "count": "", "note": "", "curve": "", "tool_says": []})
        out[-1]["results"] = results(out[-1])
    choices = [v["shown"] for v in (table.get(ANY) or {"words": {}})["words"].values()] + [words["sig_not_assessed"], words["sig_no_cutoff"]]
    looks = {v["shown"].lower(): w for w, v in (table.get(ANY) or {"words": {}})["words"].items()}
    return {"rows": rows + out, "choices": choices, "looks": looks, "none": section["line"] or words["sig_none_assessed"] if not rows else "", "words": words, "log": log}


# --------------------------------------------- with what the reader wrote over it

def said_in(runs) -> str:
    return re.sub(r"\s+", " ", "".join(text for text, _looks in runs)).strip()


def name_of(key, field) -> str:
    return f"{PREFIX}{key}:{field}"


def resolved(row, edits, words) -> dict:
    """A signature as it is shown. A field is {name, original, runs, edited, waiting}: `original`
    the words without the edit, `runs` those that stand, `waiting`: the edit was written over
    other words than those of today and is not applied. (resolved of report_signatures.js.)"""
    def field(name, original):
        full, held = name_of(row["key"], name), None
        held = edits.get(full)
        fits = bool(held) and said_in(held["was"]) == re.sub(r"\s+", " ", original).strip()
        return {"name": full, "original": original, "runs": held["is"] if fits else [[original, ""]] if original else [], "edited": fits, "waiting": bool(held) and not fits}

    out = {"key": row["key"], "state": row["state"], "title": field("title", row["title"]), "place": field("place", row["place"]), "limits": field("limits", row["limits"]),
           "source": field("source", row["source"]), "note": field("note", row["note"]), "score": field("score", row["said"]),
           "readings": [], "meanings": [], "limit": row["limit"], "own_cutoff": False}
    for r in row["readings"]:
        tail, word = f":{r['group']}" if r["group"] else "", r["word"]
        low, high = (field(name + tail, r[name] or "") for name in ("low", "high"))
        # a cutoff that is no number is none
        value = {}
        for name, f, tools in (("low", low, r["low"]), ("high", high, r["high"])):
            own = number(said_in(f["runs"])) if f["edited"] else None
            if f["edited"] and own is None:
                f.update(runs=[[f["original"], ""]] if f["original"] else [], edited=False)
            value[name] = own if own is not None else None if tools is None else float(tools)
        mine = low["edited"] or high["edited"]
        at = next((w["at"] for w in row["words"] if w["word"] == word), NONE)
        whole = value["high"] is not None and (row["limit"] or value["low"] is not None)
        if mine and whole and row["score"] is not None:
            at = at_of(row["score"], value["low"], value["high"], row["limit"])
            word = next((w["word"] for w in row["words"] if w["at"] == at), word)
        shown = field("word" + tail, word)
        said = said_in(shown["runs"])
        if shown["edited"]:
            at = next((w["at"] for w in row["words"] if w["word"].lower() == said.lower()), NONE)
        out["own_cutoff"] = out["own_cutoff"] or mine
        out["readings"].append({"group": r["group"], "about": r["about"], "word": shown, "at": at, "low": low, "high": high, "cut": [value["low"], value["high"]] if whole else None, "basis": r["basis"], "mine": mine,
                                "tools": cut_text(words, r["low"], r["high"], row["limit"]) if r["high"] is not None else ""})
        if said and all(said.lower() != m["word"].lower() for m in out["meanings"]):
            meaning = next((w["meaning"] for w in row["words"] if w["word"].lower() == said.lower()), "") or words["sig_no_meaning"]
            out["meanings"].append({"word": said, "about": r["about"], "field": field("meaning:" + said.lower(), meaning)})
    apart = len({said_in(r["word"]["runs"]).lower() for r in out["readings"]}) > 1
    out["lines"] = [field(f"cautions:{n}", said) for n, said in enumerate(row["cautions"])] + ([field("differ", words["sig_differ"])] if apart else [])
    out["of_word"] = [field(f"says:{n}", said) for n, said in enumerate(row["says"])]       # stands beside the word wherever the word stands
    return out


def look_of(entry, reading) -> str:
    """How a reading is marked: as the word is, whatever signature it stands at, else by
    where the score lies (look_of of report_signatures.js)."""
    return entry["looks"].get(said_in(reading["word"]["runs"]).lower()) or {"above": "high", "below": "low", "between": "indeterminate"}.get(reading["at"], NONE)


def results(row) -> dict:
    """The results of a signature, as a selection keeps them: what a rebuilt report is
    compared by. Wording is not among them."""
    return {"reading": "; ".join(" ".join(t for t in (r["word"], f"({r['about']})" if r["about"] else "") if t) for r in row["readings"]),
            "score": row["said"],
            "cutoffs": "; ".join(" ".join(t for t in (r["low"], r["high"]) if t is not None) for r in row["readings"] if r["high"] is not None)}


# ------------------------------------------------------------------------ the check

def check(entry, data) -> list:
    """What does not agree with the file of the tool, read by another way than `make`."""
    wrong, section = [], data["signature_rows"]
    of, details = {r["key"]: r for r in section["rows"]}, (data.get("sig_detail") or {}).get("signatures") or {}
    not_read = {r["key"] for r in section["left"]} | {k for k, r in of.items() if not r["assessed"] or r["value"] is None}
    if sorted(r["key"] for r in entry["rows"]) != sorted(set(of) | not_read) or {r["key"] for r in entry["rows"] if r["state"] == LEFT} != not_read:
        return ["the signatures, or those that are not assessed, are not those of the tool"]
    for row in entry["rows"]:
        if row["state"] == LEFT:
            if any(r["low"] is not None or r["high"] is not None or r["word"] != entry["words"]["sig_not_assessed"] for r in row["readings"]):
                wrong.append(f"{row['key']}: a reading of a signature that is not assessed")
            continue
        raw, detail, near = of[row["key"]], details.get(row["key"]) or {}, 0.5 * 10 ** -row["digits"] + 1e-9
        cuts = [(r["cut_low"], r["cut_high"]) for r in raw["readings"] if r["word"]] if row["state"] == CUTOFFS else [(None, raw["etp_lower_end"])] if row["state"] == LIMIT \
            else [(detail["cut_minus1_sd"], detail["cut_plus1_sd"])] if row["state"] == PLACE else [(None, None)]
        got = [(r["low"], r["high"]) for r in row["readings"]]
        if len(got) != len(cuts) or any((a is None) != (b is None) or a is not None and abs(float(a) - b) > near for own, tools in zip(got, cuts) for a, b in zip(own, tools)):
            wrong.append(f"{row['key']}: its cutoffs")
        if row["score"] != raw["value"]:
            wrong.append(f"{row['key']}: its score")
        for r, (low, high) in zip(row["readings"], cuts):
            at = next((w["at"] for w in row["words"] if w["word"] == r["word"]), None)
            lies = NONE if high is None else ("above" if raw["value"] >= high else "below") if low is None else "above" if raw["value"] > high else "below" if raw["value"] < low else "between"
            if at != lies:
                wrong.append(f"{row['key']}: {r['word']!r} does not agree with its score and cutoffs")
        if row["unread"] and row["unread"]["names"] and len(row["unread"]["names"]) != row["unread"]["total"] - row["unread"]["read"]:
            wrong.append(f"{row['key']}: what was not read")
    return wrong
