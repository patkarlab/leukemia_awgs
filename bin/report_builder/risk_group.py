#!/usr/bin/env python3
"""
risk_group.py

The risk group of a disease, read from the findings of the report. What is read and what
it means are tables of the panel (keys risk_lesions and risk_rules of its block); this
module knows no disease, no gene and no lesion. A panel without the tables prints nothing,
and so does a sample whose sheet names no disease group or another one: the head of
risk_lesions says for which it holds ("For disease group X.").

risk_lesions  lesion, read_from (copies, small_variant or junction), target, condition,
              min_percent_of_tumour_cells, words, reference
risk_rules    order, group, criterion, any_of, and_any_of, words, reference; the first rule
              that is met gives the group

How a lesion is read, for each hypothesis of the copy number fit
---------------------------------------------------------------
copies         from the hypothesis and from the gene-level table, against the copies the
               hypothesis expects there, not against two. Not read where the two do not agree,
               where the fit has no bin, or where the share of tumour cells cannot be stated.
small_variant  from the table of the variants. Not read where the gene was not read, where a
               service was not asked, or where the only such variant is a germline candidate: in
               a sample of few normal cells the two cannot be told apart by the allele fraction.
junction       from the events that carry the name of the pair in the dictionary. Not read where
               the one there is lies outside the starting view or was matched by its band alone, and
               where every read that carries it runs through in one piece on GRCh38 at a place nobody
               has looked at: that is neither a finding nor a proof that there is no rearrangement.
               A junction the report shows as "not an event" (assets/report_event_columns.tsv: a place
               of the panel's table of known places, where the reads bear the table out) is no such
               rearrangement. It is told beside the lesion, and another junction of the same pair
               decides; without one the lesion is absent. Else whoever inherited the difference could
               never be given the last group.

What follows from it
--------------------
Every way the lesions that were not read could turn out is worked through. The group is given
where all of them lead to the same one: a lesion that makes the highest group stands
whatever else is missing, a lower group needs every lesion that could raise it, and the
last one needs all. Otherwise the group is "not assessed", with what was found and what is
missing. Nothing is filtered, and no finding is changed by it.
"""

from __future__ import annotations

import itertools
import os
import re
import sys
from pathlib import Path

import gene_groups
import report_config
import table_view

HERE = Path(__file__).resolve().parent
LESIONS, RULES, DICTIONARY = "risk_lesions", "risk_rules", "fusion_dictionary"
LESION_COLUMNS = ["lesion", "read_from", "target", "condition", "min_percent_of_tumour_cells", "words", "reference"]
RULE_COLUMNS = ["order", "group", "criterion", "any_of", "and_any_of", "words", "reference"]
PAIR_COLUMNS = ["partner_a", "partner_b", "name", "risk_group"]
COLUMN = "risk_words"           # beside the tier of a named pair (rule risk_words of report_forms.tsv)
NONE = "none"
FOUND, ABSENT, UNREAD = "found", "absent", "not read"
HYPOTHESES, REGIONS, EVENTS = "cn_hypotheses", "gene_regions", "rearrangement_events"
VARIANTS, GERMLINE, LEFT_OUT, DEPTHS = "variants_pass", "germline_candidates", "not_assessed", "qc_region_depth"
NOT_AN_EVENT = "not an event"
RECORDS, RECORDS_OF, WHOLE = "junctions", "record_rows", "hg38_all_in_one_piece"     # the records of an event, and what is said of the reads of each

# The copies of a gene against those expected, and what each condition of the table asks
# of the genes of its target. `states` are those of all genes of the target.
STATES = ("none left", "fewer", "as expected", "more")
CONDITIONS = {
    "fewer copies than expected": lambda states: any(s in STATES[:2] for s in states),
    "more copies than expected": lambda states: "more" in states,
    "fewer copies than expected in either gene, and at least one copy left": lambda states: "fewer" in states and "none left" not in states,
    "no copy left in either gene": lambda states: "none left" in states,
}
VARIANT_CONDITION, JUNCTION_CONDITION = "a variant that a service reads as oncogenic or pathogenic", "named"
READ_FROM = {"copies": tuple(CONDITIONS), "small_variant": (VARIANT_CONDITION,), "junction": (JUNCTION_CONDITION,)}
DISEASE = re.compile(r"For disease group ([^.]+)\.")
NAMED_GROUPS = re.compile(r"^[^:]*:\s*(.+?)\.\s")
ADDS = "The report adds: "
WITH = " with "
TEXTS = ("title", "hypothesis", "not_assessed", "double_hit", "share", "no_share", "share_measured", "time_point", "no_time_point", "found", "absent", "unread",
         "in_cells", "below", "no_gene", "no_bin", "disagree", "no_cell_share", "left_out", "no_depth", "unasked", "germline", "no_variant",
         "outside_view", "by_band", "whole", "known_place", "no_junction", "not_built", "reference", "rule", "lesion", "read_as", "evidence",
         "include", "group", "cells", "read_under", "none_found")
# The card in the selection of the reader: one row of this name, its key the disease.
TABLE = "risk_group"
BANDS = re.compile(r"^(\w+\([^()]*\)).*$")      # the pair of a name such as t(1;2)(p3;q4), without its bands
MEASURED = "tumour_percent"      # the column of the sample sheet with the share the laboratory measured


class RiskError(Exception):
    pass


def tokens(name):
    """The names of a partner as the annotation of the junctions compares them
    (bin/panel_labels.py): case is not read, and the words locus and cluster are no part."""
    try:
        import panel_labels
    except ImportError:
        for folder in [HERE.parent] + [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]:
            if (folder / "panel_labels.py").is_file():
                sys.path.append(str(folder))
                break
        else:
            raise RiskError("panel_labels.py of bin/ was found neither in the folder above the builder's nor on the PATH") from None
        import panel_labels
    return panel_labels.norm_tokens(name)


def same_pair(one, other):
    """Whether two pairs of names are one, in either order."""
    (a, b), (c, d) = ([tokens(n) for n in pair] for pair in (one, other))
    return bool(a & c and b & d) or bool(a & d and b & c)


def head_of(path):
    return [line.lstrip("#").strip() for line in Path(path).read_text().splitlines() if line.startswith("#")]


def listed(text):
    return [] if text.strip() == NONE else [t.strip() for t in text.split("|")]


def read(rule_files):
    """The two tables, held against each other and against what this module can read:
    {disease, names, lesions, rules, heads}; None for a panel without them."""
    files = rule_files or {}
    if LESIONS not in files and RULES not in files:
        return None
    if [n for n in (LESIONS, RULES, DICTIONARY) if n not in files]:
        raise RiskError(f"{LESIONS}, {RULES} and {DICTIONARY} are handed over together")
    try:
        lesions = report_config.read_asset(files[LESIONS], LESION_COLUMNS)
        rules = report_config.read_asset(files[RULES], RULE_COLUMNS)
        pairs = report_config.read_asset(files[DICTIONARY], PAIR_COLUMNS[:3])
    except report_config.ConfigError as exc:
        raise RiskError(str(exc)) from exc
    found = DISEASE.findall(" ".join(head_of(files[LESIONS])))
    if len(set(found)) != 1:
        raise RiskError(f"{LESIONS}: its head names one disease group (For disease group X.), not {len(set(found))}")
    out = []
    for row in lesions:
        where, least = f"{LESIONS}, {row['lesion']}", row["min_percent_of_tumour_cells"].strip()
        if row["read_from"] not in READ_FROM or row["condition"] not in READ_FROM[row["read_from"]]:
            raise RiskError(f"{where}: read_from is {', '.join(READ_FROM)}, each with its conditions; not {row['read_from']}: {row['condition']}")
        if [r for r in out if r["lesion"] == row["lesion"]]:
            raise RiskError(f"{where}: listed twice")
        if least != NONE and table_view.to_number(least) is None:
            raise RiskError(f"{where}: min_percent_of_tumour_cells is a number or none")
        targets = [tuple(t.split(WITH)) if row["read_from"] == "junction" else t for t in listed(row["target"])]
        if not targets or [t for t in targets if isinstance(t, tuple) and len(t) != 2]:
            raise RiskError(f"{where}: the target is genes, or pairs A{WITH}B, joined by |")
        out.append(dict(row, targets=targets, least=None if least == NONE else table_view.to_number(least)))
    known, made = {r["lesion"] for r in out}, []
    for row in rules:
        where = f"{RULES}, {row['order']}"
        asked = {n: listed(row[n]) for n in ("any_of", "and_any_of")}
        stray = [n for names in asked.values() for n in names if n not in known]
        if stray or (asked["and_any_of"] and not asked["any_of"]):
            raise RiskError(f"{where}: any_of and and_any_of name lesions of {LESIONS}, not {', '.join(stray) or 'the second alone'}")
        made.append(dict(row, order=report_config.whole(row["order"], where), any_of=asked["any_of"], and_any_of=asked["and_any_of"],
                         criterion=None if row["criterion"].strip() == NONE else row["criterion"].strip()))
    made.sort(key=lambda r: r["order"])
    if not made or made[-1]["any_of"] or [r for r in made[:-1] if not r["any_of"]]:
        raise RiskError(f"{RULES}: the last rule, and no other, asks for no lesion")
    heads = head_of(files[RULES])
    named = NAMED_GROUPS.match(heads[0] + " ") if heads else None
    words = dict(item.strip().split(" ", 1) for item in named.group(1).split(",") if " " in item.strip()) if named else {}
    absent = sorted({r["group"] for r in made} - set(words))
    if absent:
        raise RiskError(f"{RULES}: the first line of its head says what {', '.join(absent)} stands for (... : GROUP word, GROUP word.)")
    return {"disease": found[0].strip(), "names": words, "lesions": out, "rules": made, "heads": heads, "pairs": pairs}


def applies(tables, group):
    """Whether the tables are those of the disease group the sample sheet names."""
    return tables is not None and group is not None and tables["disease"].casefold() == group["name"].casefold()


# ------------------------------------------------------- the words beside a tier

def words_by_row(tables):
    """[(name, pair, words)] of the dictionary: what it says of a pair for this disease; a
    cell is "DISEASE: words", several joined by " | "."""
    out = []
    for row in tables["pairs"]:
        said = ""
        for part in (row.get("risk_group") or "").split(" | "):
            of, colon, words = part.partition(":")
            if colon and of.strip().casefold() == tables["disease"].casefold():
                said = f"{tables['disease']}: {words.strip()}"
        out.append((row["name"].strip().casefold(), (row["partner_a"], row["partner_b"]), said))
    return out


def rows_named(listed_, name, sides):
    """The rows of the dictionary an event stands for: those of its name, and of these the
    ones of its two sides where a side names a partner."""
    of = [r for r in listed_ if r[0] == name.strip().casefold()]
    return [r for r in of if same_pair(r[1], sides)] or of


def cells(tables, rule, table):
    """The column of the words beside the tier of a table; `rule` is (name, side, side)."""
    lacking = [c for c in rule if c not in table.names]
    if lacking:
        raise RiskError(f"no column {', '.join(lacking)} ({COLUMN} of report_forms.tsv)")
    held, (name, a, b), known, out = words_by_row(tables), (table.column(c) for c in rule), {}, []
    for one in zip(name, a, b):
        if one not in known:
            said = {r[2] for r in rows_named(held, one[0], one[1:])}
            known[one] = said.pop() if len(said) == 1 else ""
        out.append(known[one] or NONE)
    return out


# ------------------------------------------------------------- the rules

def meets(lesion, observed):
    """Whether a lesion is there, for one value of everything it reads."""
    if lesion["read_from"] != "copies":
        return observed[lesion["lesion"]]
    states = []
    for gene in lesion["targets"]:
        state, share = observed[gene]
        states.append(state if lesion["least"] is None or share >= lesion["least"] else "as expected")
    return CONDITIONS[lesion["condition"]](states)


def rule_met(rule, there):
    return (not rule["any_of"] or any(there[n] for n in rule["any_of"])) and (not rule["and_any_of"] or any(there[n] for n in rule["and_any_of"]))


def decide(tables, observed):
    """`observed` holds, for each gene read for its copies and each other lesion, the list of the
    values it can have: one where it was read. Gives the state of each lesion, the group and
    the rule (None where not every way leads to one group), and the letters of the
    criteria that are met whatever the rest is."""
    names, ways = list(observed), []
    for values in itertools.product(*(observed[n] for n in names)):
        one = dict(zip(names, values))
        there = {x["lesion"]: meets(x, one) for x in tables["lesions"]}
        ways.append((there, [rule_met(r, there) for r in tables["rules"]]))
    lesions = {x["lesion"]: FOUND if all(w[0][x["lesion"]] for w in ways) else ABSENT if not any(w[0][x["lesion"]] for w in ways) else UNREAD
               for x in tables["lesions"]}
    first = {w[1].index(True) for w in ways}
    groups = {tables["rules"][n]["group"] for n in first}
    sure = [n for n in range(len(tables["rules"])) if all(w[1][n] for w in ways)]
    group = groups.pop() if len(groups) == 1 else None
    if group is not None and not tables["rules"][min(first)]["any_of"] and UNREAD in lesions.values():
        group = None
    rule = None if group is None else next((n for n in sure if tables["rules"][n]["group"] == group), min(first))
    letters = sorted({tables["rules"][n]["criterion"] for n in sure if tables["rules"][n]["criterion"] and tables["rules"][n]["group"] == group})
    return {"lesions": lesions, "group": group, "rule": rule, "criteria": letters}


# ---------------------------------------------------------- what was read

class Findings:
    """What the tables of the report say of the lesions, for one hypothesis at a time."""

    def __init__(self, tables, held, entries, wording, words, within, finds, measured=None):
        """`measured`: the share of tumour cells the laboratory measured, in percent, or None. It
        stands in for a share the copy number fit does not state, and for nothing else."""
        self.measured = measured
        self.tables, self.held, self.entries = tables, held, entries
        self.text, self.words, self.within = wording, set(words), within
        self.said = {(f["table"], f["key"]): f for f in (finds or {}).get("rows", [])}
        self.pairs = words_by_row(tables)

    def built(self, tid):
        return tid in self.held and (self.entries.get(tid) or {}).get("status") == "built"

    def not_built(self, tid):
        entry = self.entries.get(tid) or {}
        return self.text["not_built"].format(table=entry.get("title", tid), reason=entry.get("reason", NONE))

    def finding(self, tid, r):
        """The words the tab of the genes has for a row, or its key."""
        key = "|".join(self.held[tid]["column"](k)[r] for k in self.entries[tid]["key"])
        one = self.said.get((tid, key))
        return ", ".join(x for x in (one["change"], one["value"], one["support"]) if x) if one else None

    # ---- copies
    def share(self, key):
        """The share of tumour cells, from 0 to 1: that of the hypothesis, else the measured one, or None."""
        fitted = self.fitted(key)
        return fitted if fitted is not None else None if self.measured is None else self.measured / 100

    def fitted(self, key):
        """The share of tumour cells of a hypothesis, from 0 to 1, or None."""
        if not self.built(HYPOTHESES) or key is None:
            return None
        rows = dict(zip(self.held[HYPOTHESES]["column"]("hypothesis"), self.held[HYPOTHESES]["column"]("purity")))
        value = table_view.to_number(rows.get(key, ""))
        return value if value is not None and value > 0 else None

    def copies(self, gene, key):
        """([(state, share of the tumour cells in percent)], words)."""
        unread = [(s, 100.0) for s in STATES]
        if not self.built(REGIONS):
            return unread, self.not_built(REGIONS)
        table = self.held[REGIONS]
        following = (table.get("following") or {}).get("cells") or {}

        def column(name):
            return following[key][name] if key in following and name in following[key] else table["column"](name)
        rows = [r for r, region in enumerate(table["column"]("region")) if gene.upper() in [n.upper() for n in gene_groups.entries_of([region])]]
        if not rows:
            return unread, self.text["no_gene"].format(gene=gene)
        share = self.share(key)
        if share is None:
            return unread, self.text["no_share"]
        out = []
        for r in rows:
            total, here, expected = (table_view.to_number(column(n)[r]) for n in ("copy_number_total_copies", "copies_here", "copies_here_expected"))
            apart, said = table_view.to_number(column("mean_copies_measured_minus_predicted")[r]), column("copies_here_said")[r]
            if total is None or expected is None:
                return unread, self.text["no_bin"].format(gene=gene, said=said)
            if here != total or apart is None or abs(apart) > self.within:
                return unread, self.text["disagree"].format(gene=gene, said=said, copies=f"{total:g}", measured=column("copies_measured_here")[r])
            state = "as expected" if here == expected else "more" if here > expected else "fewer" if here else "none left"
            cells_ = table_view.to_number(column("copy_number_cell_fraction")[r])
            part = 100.0 if state == "as expected" else None if cells_ is None else min(100.0, 100 * cells_ / share)
            out.append((state, part, said))
        if len({(state, part) for state, part, _said in out}) != 1:
            return unread, self.text["disagree"].format(gene=gene, said="; ".join(o[2] for o in out), copies="", measured="")
        state, part, said = out[0]
        said = f"{gene}: {said}" + ("" if state == "as expected" or part is None else self.text["in_cells"].format(share=f"{part:.0f}"))
        return ([(state, part)] if part is not None else [(state, 100.0), (state, 0.0)]), said

    # ---- a variant
    def variant(self, lesion):
        """([whether it is there], words)."""
        if not self.built(VARIANTS):
            return [True, False], self.not_built(VARIANTS)
        genes = {g.upper() for g in lesion["targets"]}

        def those(tid):
            column = self.held[tid]["column"]
            rows = [r for r, g in enumerate(column("Gene")) if genes & {n.strip().upper() for n in re.split(r"[,;&]", g)}] if self.held[tid]["rows"] else []
            by, unasked = (column("service_sources"), column("service_unasked")) if rows else ([], [])
            return ([r for r in rows if (table_view.to_number(by[r]) or 0) >= 1],
                    [r for r in rows if not (table_view.to_number(by[r]) or 0) and table_view.to_number(unasked[r]) != 0], len(rows))
        found, unasked, n = those(VARIANTS)
        name = ", ".join(lesion["targets"])
        if found:
            return [True], "; ".join(self.finding(VARIANTS, r) or name for r in found)
        why = self.not_read(lesion["targets"])
        if why:
            return [True, False], why
        if self.built(GERMLINE):
            other = those(GERMLINE)[0]
            if other:
                return [True, False], self.text["germline"].format(gene=name, change="; ".join(self.finding(GERMLINE, r) or name for r in other))
        if unasked:
            return [True, False], self.text["unasked"].format(gene=name, n=len(unasked))
        return [False], self.text["no_variant"].format(gene=name, n=n)

    def not_read(self, genes):
        """Why a gene was not read at all, or None."""
        for gene in genes:
            if self.built(LEFT_OUT) and self.held[LEFT_OUT]["rows"]:
                for name, reason in zip(self.held[LEFT_OUT]["column"]("name"), self.held[LEFT_OUT]["column"]("reason")):
                    if gene.upper() in [n.upper() for n in gene_groups.entries_of([name])]:
                        return self.text["left_out"].format(gene=gene, reason=reason)
            if self.built(DEPTHS) and self.held[DEPTHS]["rows"]:
                at = [table_view.to_number(share) for region, share in zip(self.held[DEPTHS]["column"]("region"), self.held[DEPTHS]["column"]("pct_at_15"))
                      if gene.upper() in [n.upper() for n in gene_groups.entries_of([region])]]
                if at and not any(at):
                    return self.text["no_depth"].format(gene=gene)
        return None

    # ---- a junction
    def whole(self, r):
        """Whether every read of every record of an event runs through in one piece on GRCh38. Not
        so where the reads of a record were not counted."""
        records, events = self.held.get(RECORDS), self.held[EVENTS]
        if not records or WHOLE not in records["names"] or RECORDS_OF not in events["names"]:
            return False
        said = records["column"](WHOLE)
        return all(said[int(n)] == "yes" for n in events["column"](RECORDS_OF)[r].split(","))

    def junction(self, lesion):
        if not self.built(EVENTS):
            return [True, False], self.not_built(EVENTS)
        table, entry = self.held[EVENTS], self.entries[EVENTS]
        if not table["rows"]:
            return [False], self.text["no_junction"]
        column = {n: table["column"](n) for n in ("known_pair", "side_a_name", "side_b_name", "tier", "support_molecules", "support_reads")}
        shown = set(table_view.evaluate({n: table["column"](n) for n in entry["default_filters"]}, {"filters": entry["default_filters"], "sort": []}, self.words)) \
            if entry["default_filters"] else set(range(table["rows"]))
        sure, open_, known = [], [], []
        for r, name in enumerate(column["known_pair"]):
            if name in self.words:
                continue
            of = rows_named(self.pairs, name, (column["side_a_name"][r], column["side_b_name"][r]))
            here = [any(same_pair(row[1], pair) for pair in lesion["targets"]) for row in of]
            if not any(here):
                continue
            said = self.finding(EVENTS, r) or name
            if column["tier"][r] == NOT_AN_EVENT:
                known.append(self.text["known_place"].format(name=said, pair=BANDS.sub(r"\1", name), article="an" if name[0].lower() in "aeio" else "a",
                                                             molecules=column["support_molecules"][r]))
            elif self.whole(r):
                open_.append(self.text["whole"].format(name=said, molecules=column["support_molecules"][r]))
            elif not all(here) or column["tier"][r].endswith("?"):
                open_.append(self.text["by_band"].format(name=said))
            elif r not in shown:
                open_.append(self.text["outside_view"].format(name=said, molecules=column["support_molecules"][r], reads=column["support_reads"][r]))
            else:
                sure.append(said)
        said = "; ".join(sure or open_ + known) or self.text["no_junction"]
        return [True] if sure else [True, False] if open_ else [False], said

    def under(self, key):
        """(what every reading can be, {lesion: words}) under one hypothesis."""
        observed, said = {}, {}
        for lesion in self.tables["lesions"]:
            if lesion["read_from"] == "copies":
                parts = []
                for gene in lesion["targets"]:
                    observed[gene], words = self.copies(gene, key)
                    if lesion["least"] is not None and len(observed[gene]) == 2:
                        words = self.text["no_cell_share"].format(said=words, least=f"{lesion['least']:g}")
                    elif lesion["least"] is not None and len(observed[gene]) == 1 and observed[gene][0][1] < lesion["least"]:
                        words = self.text["below"].format(said=words, least=f"{lesion['least']:g}")
                    parts.append(words)
                said[lesion["lesion"]] = "; ".join(dict.fromkeys(parts))
            else:
                observed[lesion["lesion"]], said[lesion["lesion"]] = (self.variant if lesion["read_from"] == "small_variant" else self.junction)(lesion)
        return observed, said


def added(tables, states):
    """The sentences of the head that hold where all lesions that read one target are found."""
    by, out = {}, []
    for lesion in tables["lesions"]:
        for target in lesion["targets"]:
            if isinstance(target, str):
                by.setdefault(target, []).append(lesion)
    for line in tables["heads"]:
        if ADDS not in line:
            continue
        for target, of in by.items():
            if re.search(rf"\b{re.escape(target)}\b", line) and len({x["read_from"] for x in of}) > 1 and all(states[x["lesion"]] == FOUND for x in of):
                said = line.split(ADDS, 1)[1].strip()
                out.append(said[:1].upper() + said[1:])
    return out


def make(tables, group, notes, findings, stated):
    """The entry of the manifest: the card under every hypothesis. `notes` is what the asset
    table says of the material of this disease group (disease_group.notes), `stated` the time
    point of the sample sheet or ""."""
    text = findings.text
    always = []
    for start in notes["always"]:
        there = [line for line in tables["heads"] if line.startswith(start)]
        if len(there) != 1:
            raise RiskError(f"{RULES}: {len(there)} lines of its head start with {start!r} (report_disease_groups.tsv)")
        always += there
    held = findings.held.get(HYPOTHESES) if findings.built(HYPOTHESES) else None
    keys = list(held["column"]("hypothesis")) if held else [None]
    by = {}
    for key in keys:
        observed, said = findings.under(key)
        made = decide(tables, observed)
        share, rule = findings.share(key), None if made["rule"] is None else tables["rules"][made["rule"]]
        source = "share" if findings.fitted(key) is not None else "share_measured"
        said_share = text["no_share"] if share is None else text[source].format(share=f"{100 * share:.0f}")
        low = notes["low_words"].replace("{limit}", f"{notes['low_share']:g}") if share is not None and 100 * share < notes["low_share"] else None
        words_of = {state: "; ".join(x["words"] for x in tables["lesions"] if made["lesions"][x["lesion"]] == state) for state in (FOUND, UNREAD)}
        name = tables["names"].get(made["group"], "")
        by[key or ""] = {
            # what a selection keeps of the card, and a rebuilt report is held against
            "results": {"group": text["not_assessed"] if made["group"] is None else made["group"] + (f", {name}" if name else ""), "cells": said_share + (f" {low}" if low else ""),
                        "found": words_of[FOUND], "unread": words_of[UNREAD]},
            "read_under": None if key is None else text["read_under"].format(key=key),
            "group": made["group"], "name": name,
            "rule": None if rule is None else rule["words"], "reference": None if rule is None else rule["reference"],
            "double_hit": len(made["criteria"]) > 1, "criteria": made["criteria"], "added": added(tables, made["lesions"]),
            "share": said_share, "low": low,
            "lesions": [{"lesion": x["lesion"], "words": x["words"], "state": made["lesions"][x["lesion"]], "said": said[x["lesion"]], "reference": x["reference"]}
                        for x in tables["lesions"]]}
    return {"table": TABLE, "key": tables["disease"], "disease": tables["disease"], "follows": HYPOTHESES if held else None, "material": notes["material"], "always": always,
            "legend": tables["heads"][0], "time_point": text["time_point"].format(when=stated) if stated else text["no_time_point"],
            "texts": {n: text[n] for n in ("title", "hypothesis", "not_assessed", "double_hit", "found", "absent", "unread", "reference", "rule", "lesion", "read_as", "evidence", "include", "group", "cells", "none_found")},
            "by": by}
