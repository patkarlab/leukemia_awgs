#!/usr/bin/env python3
"""
service_tablets.py

What the outside services and the databases say of a variant, as small coloured words
in the line of the variant: one tablet for each source of assets/report_tablets.tsv, in
its order. How a value reads, its colour, and where the limits come from are rows of
assets/report_tablet_rules.tsv. Nothing is asked here: the values are cells of the
table and the answers the step REPORT_VARIANT_SERVICES kept.

A tablet reads its sources in their order. Each value takes the first rule that fits
it; where several sources of one tablet state something, the strongest is shown and the
others stand in the text of the tablet. Where none states anything the tablet says what
the first source is: without a record (a dash), not asked, or failed. The last two are
states of their own, so that a service that was down never reads like one that knows
nothing of the variant.

A prediction can be made for one kind of variant only (column only_where: a condition on
the cells of the row, written as in default_filter of report_tables.tsv). For any other
variant the tablet says so and shows no value, because a service can hand one on.

A source can have a name (NAME=SOURCE in the column reads): the tablet then says beside
its value which source it is from. The column caution names the filter of the record a
value is from: where every record that carries the value fails its own filter, the tablet
says so beside the value.

A table with the rule `tablets` of report_forms.tsv gets four columns:

  service_tablets   the tablets as JSON: [[tablet, words, level, text, says], ...]; says is
                    the side of the value: for, against, both, or "" for none
  service_sources   how many of the sources that count say oncogenic or pathogenic,
                    "likely" and the tiers I and II among them (levels strong, warm)
  service_unasked   how many of those sources were not asked or failed: the number
                    before may be too low by as much
  service_hotspot   yes, no, or not assessed: the tablet of the kind flag

The number of sources sorts and filters the lines. It is no classification: where the
services disagree all of them are shown and none is chosen.

The tabs show every tablet. The final report prints the starting set, the column `final`
of report_tablets.tsv, until the reader chooses otherwise (keeps, final_sheet.py).
"""

from __future__ import annotations

import json
import re

import report_config
import service_blocks
import table_view

FILE, RULE_FILE = "report_tablets.tsv", "report_tablet_rules.tsv"
COLUMNS = ["tablet", "order", "label", "reads", "only_where", "kind", "shows", "text", "caution", "tables", "final", "about"]
RULE_COLUMNS = ["tablet", "order", "match", "value", "shown_as", "level", "says", "basis"]
KINDS = ("counts", "flag", "shown")
STATED = ("strong", "warm", "uncertain", "benign", "neutral")       # from the strongest
UNSTATED = ("none", "not asked", "failed")
SAYS = ("strong", "warm")
SIDES = ("for", "against", "both")
MATCHES = service_blocks.MATCHES + ("none",)
NONE, ALL = "none", "*"
CELL = "column"
ADDED = ("service_tablets", "service_sources", "service_unasked", "service_hotspot")
NOT_ASSESSED = "not assessed"
CAUTION = re.compile(r"^(.+?): (\w+) (~|==) (\w+) => (\w+) = (\S+)$")


class TabletError(Exception):
    pass


def read(cfg):
    """{tablets: [...], rules: {tablet: [...]}}, or None where the folder of assets has
    no such table."""
    paths = {"tablets": cfg.assets / FILE, "tablet_rules": cfg.assets / RULE_FILE}
    if not paths["tablets"].is_file():
        return None
    if not paths["tablet_rules"].is_file():
        raise TabletError(f"{FILE} and no {RULE_FILE}")
    cfg.files.update(paths)
    tablets, rules = [], {}
    for row in report_config.read_asset(paths["tablets"], COLUMNS):
        where = f"{FILE}, {row['tablet']}"
        shows = row["shows"].split()
        if row["kind"] not in KINDS or shows[0] not in ("text", "number", "percent") or len(shows) != (1 if shows[0] == "text" else 2) \
                or not all(s.isdigit() for s in shows[1:]):
            raise TabletError(f"{where}: the kind is {', '.join(KINDS)}; shows is text, number N or percent N")
        if any(t["id"] == row["tablet"] for t in tablets):
            raise TabletError(f"{where}: listed twice")
        reads = [name_of(r) for r in row["reads"].split("|")]
        caution = cautions(row["caution"], [n for n, _p in reads], where)
        text = [] if row["text"].strip() == NONE else [p.partition("=") for p in row["text"].split("|")]
        tablets.append({"id": row["tablet"], "order": report_config.whole(row["order"], where), "label": row["label"], "kind": row["kind"],
                        "shows": shows[0], "decimals": int(shows[1]) if len(shows) > 1 else None,
                        "reads": [source(r, where) for _n, r in reads], "names": [n for n, _r in reads], "caution": caution,
                        "only": {} if row["only_where"].strip() == NONE else report_config.parse_filter(row["only_where"], where),
                        "text": [(label.strip(), source(path, where)) for label, _sign, path in text],
                        "tables": [t.strip() for t in row["tables"].split("|")], "about": row["about"],
                        "final": [] if row["final"].strip() == NONE else [t.strip() for t in row["final"].split("|")]})
        if not set(tablets[-1]["final"]) <= set(tablets[-1]["tables"]):
            raise TabletError(f"{where}: final names a table whose lines do not have the tablet")
    tablets.sort(key=lambda t: t["order"])
    names = {t["id"] for t in tablets}
    if sum(t["kind"] == "flag" for t in tablets) > 1:
        raise TabletError(f"{FILE}: one tablet at most is of the kind flag")
    for row in report_config.read_asset(paths["tablet_rules"], RULE_COLUMNS):
        where = f"{RULE_FILE}, {row['tablet']} {row['order']}"
        if row["tablet"] not in names | {ALL} or row["match"] not in MATCHES or row["level"] not in STATED + UNSTATED:
            raise TabletError(f"{where}: a tablet of {FILE}, a match ({', '.join(MATCHES)}) and a level ({', '.join(STATED + UNSTATED)})")
        if (row["level"] in UNSTATED) != (row["tablet"] == ALL):
            raise TabletError(f"{where}: the levels {', '.join(UNSTATED)} are those of the reasons, under the tablet {ALL}, and no others are")
        if row["says"] not in SIDES + (NONE,) or (row["level"] in UNSTATED and row["says"] != NONE):
            raise TabletError(f"{where}: says is {', '.join(SIDES)} or {NONE}, and {NONE} for a reason")
        if row["match"] == "at_least" and service_blocks.number(row["value"]) is None:
            raise TabletError(f"{where}: at_least needs a number")
        rules.setdefault(row["tablet"], []).append(dict(row, order=report_config.whole(row["order"], where)))
    for listed in rules.values():
        listed.sort(key=lambda r: r["order"])
    lacking = sorted(n for n in names if not rules.get(n) or not any(r["match"] == "any" for r in rules[n])) + ([] if rules.get(ALL) else [ALL])
    if lacking:
        raise TabletError(f"{RULE_FILE}: no rule for any other value of {', '.join(lacking)}")
    return {"tablets": tablets, "rules": rules}


def name_of(text):
    """(its name or "", the source) of an item of the column reads."""
    name, equals, path = text.strip().partition("=")
    return (name.strip(), path.strip()) if equals else ("", text)


def cautions(text, names, where):
    """{words, of: [(name of the source, column, how, what, column of the filter, its value for a record that passes)]}
    of the column caution, or None."""
    if text.strip() == NONE:
        return None
    words, _sign, listed = text.partition(" ; ")
    found = [CAUTION.match(item.strip()) for item in listed.split("|")]
    if not words.strip() or not all(found) or not {m.group(1) for m in found} <= set(names):
        raise TabletError(f"{where}: caution is WORDS ; NAME: COLUMN ~ TEXT => FILTER = PASSED | NAME: COLUMN == COLUMN => FILTER = PASSED, "
                          f"each NAME one of the column reads")
    return {"words": words.strip(), "of": [m.groups() for m in found]}


def source(text, where):
    """(service, path) of `SERVICE:answer.path`, or ("column", name)."""
    service, sign, path = text.strip().partition(":")
    if not sign or not path or (service != CELL and not all(service_blocks.PATH.match(p.strip()) for p in path.split(" else "))):
        raise TabletError(f"{where}: a source is {CELL}:NAME or SERVICE:answer.path, not {text!r}")
    return service, path


def columns_of(held, table):
    """The columns of a table its tablets read."""
    return sorted({p for t in held["tablets"] if table in t["tables"]
                   for s, p in t["reads"] + [x for _l, x in t["text"]] + [(CELL, c) for c in t["only"]]
                   + [(CELL, c) for _n, column, how, what, state, _p in (t["caution"] or {"of": ()})["of"]
                      for c in ([column, state] + ([what] if how == "==" else []))] if s == CELL})


def fits(rule, text):
    return service_blocks.Blocks.fits(None, rule, text)


class Tablets:
    """The tablets of the rows of one table. `blocks` reads the answers
    (service_blocks.Blocks), `words` are the words for a missing value, `reason` says why
    the run holds no answers."""

    def __init__(self, held, table, blocks, words, no_record, reason=""):
        self.tablets = [t for t in held["tablets"] if table in t["tables"]]
        self.rules, self.blocks, self.words, self.no_record, self.reason = held["rules"], blocks, set(words), no_record, reason
        self.not_made_for = "Not made for this kind of variant"

    def value(self, at, cell, entries):
        """(what a source states, "" for nothing; the state of a source that states nothing;
        its reason)."""
        service, path = at
        if service == CELL:
            text = cell(path).strip()
            head = text.split(":", 1)[0].strip()
            return ("", "none", "") if not text or text in self.words or head in self.words else (text, "", "")
        if entries is None or service not in entries:
            return "", self.state(self.reason), self.reason
        entry = entries[service]
        if "answer" not in entry:
            return "", self.state(entry["note"]), entry["note"]
        text = self.blocks.read(service, entry, path)
        return (text, "", "") if text else ("", "none", entry["note"] if entry["state"] == self.no_record else "")

    def state(self, note):
        return next(r["level"] for r in self.rules[ALL] if fits(r, note))

    def shown(self, tablet, rule, text):
        if rule["shown_as"] != ".":
            return rule["shown_as"]
        number = service_blocks.number(text)
        if tablet["shows"] == "text" or number is None:
            return text.replace("_", " ")
        if tablet["shows"] == "number":
            return f"{number:.{tablet['decimals']}f}"
        least = 10 ** -tablet["decimals"]
        return f"<{least:g}%" if 0 < number * 100 < least else f"{number * 100:.{tablet['decimals']}f}%"

    def fails(self, tablet, name, cell):
        """Whether every record that carries the value of the source fails its own filter."""
        records = []
        for of, column, how, what, state, passed in (tablet["caution"] or {"of": ()})["of"]:
            value, filtered = cell(column), cell(state)
            if of == name and value not in self.words and filtered not in self.words and (what in value if how == "~" else value == cell(what)):
                records.append(filtered == passed)
        return bool(records) and not any(records)

    def one(self, tablet, cell, entries):
        """[id, words, level, text, says] of one tablet. A tablet that is not made for the
        variant (only_where) has no record, whatever a source hands on; where the cell states nothing, it has."""
        if not all(cell(column) in self.words or table_view.passes(filt, cell(column)) for column, filt in tablet["only"].items()):
            return [tablet["id"], "", "none", self.not_made_for, ""]
        rules, found, states, said, sides = self.rules[tablet["id"]], [], [], [], set()
        for at, name in zip(tablet["reads"], tablet["names"]):
            text, state, reason = self.value(at, cell, entries)
            if text:
                rule = next(r for r in rules if r["match"] != "none" and fits(r, text))
                sides |= {rule["says"]} - {NONE}
                found.append((STATED.index(rule["level"]), len(found), self.shown(tablet, rule, text), rule["level"], name or ("this report" if at[0] == CELL else at[0]), name))
            else:
                states.append((state, reason))
        if found:
            _rank, _n, words, level, _of, named = min(found)
            if len({f[2] for f in found}) > 1:
                said += [f"{of}: {shown}" for _r, _i, shown, _l, of, _name in found]
            if named:
                same = [f[5] for f in found if f[2] == words and f[5]]
                beside = same + ([tablet["caution"]["words"]] if any(self.fails(tablet, n, cell) for n in same) else [])
                words += f" ({', '.join(beside)})"
        else:
            state, reason = states[0]
            absent = next((r for r in rules if r["match"] == "none"), None) if state == "none" else None
            words, level = (absent["shown_as"], absent["level"]) if absent else ("", state)
            said += [reason] if reason and reason not in self.words else []
        for label, at in tablet["text"]:
            text = self.value(at, cell, entries)[0]
            if text:
                said.append(f"{label}: {text.replace('_', ' ')}")
        return [tablet["id"], words, level, ". ".join(said), "both" if len(sides) > 1 else next(iter(sides), "")]

    def row(self, cell, entries):
        """The four cells of a row."""
        made = [self.one(t, cell, entries) for t in self.tablets]
        kinds = {t["id"]: t["kind"] for t in self.tablets}
        counting = [m[2] for m in made if kinds[m[0]] == "counts"]
        flag = next((m[2] for m in made if kinds[m[0]] == "flag"), "not asked")
        return (json.dumps(made, ensure_ascii=True, separators=(",", ":")), str(sum(x in SAYS for x in counting)),
                str(sum(x in ("not asked", "failed") for x in counting)),
                "yes" if flag in SAYS else NOT_ASSESSED if flag in ("not asked", "failed") else "no")


def cells_of(held, table_id, table, answers, blocks, words, reason=""):
    """{column: [cells]} of the four columns of a table (a column_store table)."""
    no_record = (answers or {}).get("words", {}).get("no_record", "no record")
    made = Tablets(held, table_id, blocks, words, no_record, reason)
    lacking = [c for c in columns_of(held, table_id) if c not in table.names]
    if lacking:
        raise TabletError(f"{FILE}: no column {', '.join(lacking)} in the table {table_id}")
    columns = {c: table.column(c) for c in columns_of(held, table_id)}
    keys = [table.column(c) for c in answers["key_columns"]] if answers else []
    out, seen = {n: [] for n in ADDED}, {}
    for r in range(table.rows):
        entries = answers["variants"].get(":".join(k[r] for k in keys)) if answers else None
        same = None if entries else tuple(columns[c][r] for c in columns)
        got = seen.get(same) if same is not None else None
        if got is None:
            got = made.row(lambda name, r=r: columns[name][r], entries)
            if same is not None:
                seen[same] = got
        for name, value in zip(ADDED, got):
            out[name].append(value)
    return out


def said_of(cell, tablets, words) -> list:
    """The tablets of a cell in words: [{id, level, said, title, says}] (tabletsOf of
    report_engine.js). `tablets` is what manifest_entry gave the page."""
    of, out = {t["id"]: t for t in (tablets or {}).get("tablets") or []}, []
    for name, text, level, more, *side in json.loads(cell):
        known = of.get(name) or {"label": name, "kind": "", "about": ""}
        said = {"none": "\u2013", "not asked": words.get("tablet_not_asked"), "failed": words.get("tablet_failed")}.get(level, text)
        out.append({"id": name, "level": level, "says": side[0] if side else "", "said": known["label"] if known["kind"] == "flag" and level == "strong" else f"{known['label']} {said}",
                    "title": f"{known['label']}: {words.get('tablet_no_record') if level == 'none' else said}" + (f". {more}" if more else "")
                    + (f"\n{known['about']}" if known["about"] else "")})
    return out


def told_apart(was, now):
    """(was, now) of a cell that no longer reads as it did when the row was included, or
    None. Of a cell of tablets only the words count, and only those that differ are named:
    a colour or a side that a later table gives is no change of what a source says."""
    if was == now:
        return None
    try:
        a, b = ({t[0]: t[1] or t[2] for t in json.loads(c)} for c in (was, now)) if was.startswith("[[") and now.startswith("[[") else (None, None)
    except (ValueError, IndexError, TypeError):
        a = b = None
    if a is None:
        return was, now
    names = [n for n in dict.fromkeys([*a, *b]) if a.get(n) != b.get(n)]
    return tuple("; ".join(f"{n} {of.get(n, NONE)}" for n in names) for of in (a, b)) if names else None


def manifest_entry(held):
    """What the page needs: the tablets in their order with their words, and the rules
    for the page that says what a colour means."""
    return {"column": ADDED[0], "tablets": [{"id": t["id"], "label": t["label"], "kind": t["kind"], "about": t["about"], "final": t["final"]} for t in held["tablets"]],
            "rules": [{"tablet": r["tablet"], "match": r["match"], "value": r["value"], "shown_as": r["shown_as"], "level": r["level"], "basis": r["basis"]}
                      for listed in held["rules"].values() for r in listed]}
