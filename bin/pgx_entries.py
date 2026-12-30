#!/usr/bin/env python3
"""
pgx_entries.py

One row for every pharmacogenomic entry of the panel, with and without a finding: its
state, its result and what the result means. It adds the entries whose variants are
single bases and that no star-allele engine reads.

The states
  finding        an entry of the engine: a phenotype other than normal. Any other
                 entry: the sample carries the allele that the source gives the reported
                 effect (assets/pgx_named_positions.tsv, effect_allele), its genotype is
                 one the source makes the statement for (stated_for), and that allele
                 is not the common one. A common allele (its frequency is above the one
                 of assets/pgx_entry_rules.tsv) is shown with genotype and meaning, named
                 as such, and counts no finding.
  other genotype an entry read at its named positions: it carries the effect allele in a
                 genotype the source does not make its statement for, and every position
                 with a stated effect allele has a call. No finding. Where the source
                 names no genotypes the allele alone decides.
  common allele  an entry read at its named positions: every position with a stated
                 effect allele has a call, and the only effect alleles are common ones.
                 No finding.
  no variant     an entry of the engine: every phenotype it gives is normal. Any other
                 entry: every position with a stated effect allele has a call, none holds it.
  not assessed   anything else, with its reason: a depth below its gate, a position
                 without a call, no caller, no stated effect allele. What was read stands
                 in the detail, what is missing in the reason, and nothing in both.

An entry of the engine
  The row of the table of pgx_table.py is taken as it stands: diplotypes, phenotypes and
  the reason why an entry is not assessed are its words. Nothing is called again.
  Where the engine returned no diplotype although no defining position lacks a call, its
  report (--engine-report) can hold an answer of its own for one position of the entry. That
  answer stands in the detail as a fact, with the position, the genotype and the phenotype
  as the engine gives them, and the reason says that no star allele was assigned. The state
  stays: the entry is not assessed.

An entry read at its named positions
  Every position of assets/pgx_named_positions.tsv marked "single base" is read from two
  sources, and the row names the one it was read from:
    call file       a record of the main call file with the required verdict of the caller
                    is read as pgx_prepare_calls.py reads a position of the engine, by its
                    own function and with the depth gate of the class. A record that is
                    not a change of that one base is a no call.
    counted bases   without such a record the reads are counted: those of
                    counted_min_mapping_quality with a base of counted_min_base_quality at
                    the position; a deletion of the base counts as another base. Reference:
                    at least counted_min_reads of them, and the share with another base
                    below counted_max_other_share. From that share on without a call the
                    reads disagree, and the position is not assessed. The four values are
                    rows of assets/pgx_entry_rules.tsv.
  The gates on the depth of the sub-panel and of the gene
  interval are those of pgx_table.py, read from its row. Which allele carries the effect
  is a column of the table, from the source named there; it may be the reference base.

What it means
  An entry that was not assessed gets no statement of what a result would mean: it says
  so, and a prescriptive one names the established test. Any other entry has the row of
  assets/pgx_implications.tsv for the phenotype, else the row "any"; a prescriptive one
  never takes the row "any" and says that no sentence is held for the phenotype. The row
  "any" is made for named genotypes. It is the meaning only where the sample has one: an
  entry read at its named positions in the state finding or common allele, an entry of the
  engine with a phenotype of the column made_for. Else the meaning says that an effect is
  reported for other genotypes, or that no such allele was found, and the sentence stands
  under meaning_general. A
  possible phenotype takes the row of the phenotype; an indeterminate one gets no dosing
  sentence. It never says more than was read: where an allele class of the table of pending
  classes was not read, the sentence holds for the alleles read, and the class is named.
  The engine reads such a class where assets/pgx_entry_rules.tsv names its position
  (class_read_at) and that position had a call; then nothing is missing and nothing is said. Two entries that share a row (A+B) take it when both have its phenotype.
  Where the engine leaves several phenotypes open, the meaning of each is written out. A
  sentence marked as not printed is never printed; where no other stands for the same
  phenotype, the row says that one is held back.

In short, for the final report
  result_short   the genotype and the phenotype in plain words
  result_finding of these the positions with a finding alone
  meaning_short  one sentence on the drug. An entry of the engine: the column short of the
                 table of meanings, else the sentence itself. An entry read at named
                 positions: the row whose phenotype is the state of the entry; for a finding
                 else the column short of the row "any"; else what the source reports of
                 the alleles found, with the words of assets/pgx_entry_words.tsv. Sources,
                 counts and levels stay in the detail.

No gene, variant, drug or allele is named in this script.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pgx_prepare_calls as calls  # noqa: E402
import pysam  # noqa: E402
import sex_table  # noqa: E402

__version__ = "0.7.0"
SINGLE, NO_CALLER, NOT_READ, ENGINE = "single base", "no caller", "not read", "engine"
ANY, EMPTY, NOT_STATED, NONE = "any", ".", "not stated", "none"
READ_AT = "class_read_at "     # before the name of an allele class, in the rules
NO_DIPLOTYPE = "the engine returned no diplotype"     # the reason pgx_table.py writes
ONE_BASE = re.compile(r"(\S+) (?:reference|variant) \((\w+)\)")
PRESCRIPTIVE = "prescriptive"
IN_BRACKETS = re.compile(r"\s*\(([^()]*)\)")
CORRECTED = ("key_variants", "evidence")    # the columns a correction may name
COLUMNS = ["sample", "entry", "drug_groups", "drug_class", "reporting_class", "reporting_class_design", "class_reason", "state", "result", "detail",
           "reason", "meaning", "meaning_general", "meaning_basis", "result_short", "result_finding", "meaning_short", "read_by", "positions_read", "key_variants", "evidence", "gene_mean_depth", "gene_min_depth",
           "status", "origin_note", "place"]
POSITION_COLUMNS = ["sample", "entry", "rsid", "name", "chrom", "pos", "ref", "alts", "reading", "read_from", "state", "reason", "depth", "min_depth",
                    "counted_reads", "another_base_reads", "another_base_share", "copies",
                    "genotype_quality", "genotype", "allele_fraction", "phase_set", "effect_allele", "copies_of_effect_allele", "effect", "stated_for", "genotype_stated", "drug",
                    "population", "effect_frequency", "frequency_population", "frequency_alleles", "common", "source", "annotation", "level", "note"]


def bases(state, genotype, position, records):
    """The genotype of a position in bases, or None where the record is no change of that
    one base."""
    if state == "reference":
        return [position["ref"]] * len(calls.alleles(genotype))
    if len(records) != 1:
        return None
    fields = records[0][3]
    listed = [fields[3]] + fields[4].split(",")
    if int(fields[1]) != position["pos"] or fields[3] != position["ref"] or any(not re.fullmatch("[ACGT]", b) for b in listed):
        return None
    return [listed[int(a)] for a in calls.alleles(genotype)]


def is_common(row, rules):
    """Whether the effect allele of a position is the common one."""
    frequency = calls.number(row["effect_frequency"])
    return frequency is not None and frequency > float(rules["common_allele_above"])


def is_stated(genotype, stated_for):
    """yes or no: whether the source makes its statement for the genotype, in any order
    of its bases; "." where it names no genotypes."""
    if stated_for in (NOT_STATED, "not applicable"):
        return EMPTY
    return "yes" if sorted(genotype.split("/")) in [sorted(g) for g in stated_for.split("|")] else "no"


def without_columns(text, columns):
    """The text without a bracket that names a column of the table it comes from."""
    return IN_BRACKETS.sub(lambda m: "" if any(w in columns for w in re.findall(r"\w+_\w+", m.group(1))) else m.group(0), text)


def count_bases(bam, position, rules):
    """(reads counted, reads with another base) at a position."""
    reads = other = 0
    for column in bam.pileup(position["chrom"], position["pos"] - 1, position["pos"], truncate=True, min_base_quality=0, max_depth=1000000,
                             ignore_overlaps=False, ignore_orphans=False, stepper="nofilter",
                             flag_filter=pysam.FUNMAP | pysam.FSECONDARY | pysam.FSUPPLEMENTARY | pysam.FQCFAIL | pysam.FDUP):
        for read in column.pileups:
            if read.is_refskip or read.alignment.mapping_quality < int(rules["counted_min_mapping_quality"]):
                continue
            if not read.is_del and read.alignment.query_qualities[read.query_position] < int(rules["counted_min_base_quality"]):
                continue
            reads += 1
            other += read.is_del or read.alignment.query_sequence[read.query_position].upper() != position["ref"]
    return reads, other


def from_counts(reads, other, beside, rules, words):
    """(state, reason) of a position without a call."""
    least, most = int(rules["counted_min_reads"]), float(rules["counted_max_other_share"])
    said = dict(reads=reads, other=other, share=f"{other / reads:.1%}" if reads else "none", least=least, most=f"{most:.0%}", beside=beside)
    if reads < least:
        return "no call", words["too_few_reads"].format(**said)
    return ("no call", words["reads_disagree"].format(**said)) if other / reads >= most else ("reference", words["counted_reference"].format(**said))


def read_positions(rows, entry_rows, rules, sex, variants, bam, words):
    """The named positions with what was read there."""
    verdict, single_gate = rules["position_caller_verdict"], float(rules["single_x_min_depth"])
    out = []
    for r in rows:
        e = entry_rows[r["entry"]]
        got = dict(r, read_from=EMPTY, state="not assessed", reason=r["note"], depth=EMPTY, min_depth=EMPTY, counted_reads=EMPTY,
                   another_base_reads=EMPTY, another_base_share=EMPTY, copies=EMPTY, genotype_quality=EMPTY, genotype=EMPTY,
                   allele_fraction=EMPTY, phase_set=EMPTY, copies_of_effect_allele=EMPTY, genotype_stated=EMPTY, common="yes" if is_common(r, rules) else "no")
        out.append(got)
        if r["reading"] != SINGLE:
            continue
        one = sex_table.copies(sex, e["hg38_chrom"], e["hg38_start"], e["hg38_end"], "hg38") == "1"
        gate = single_gate if one else calls.class_value(rules, "position_min_depth", e["reporting_class"])
        p = {"chrom": r["chrom"], "pos": int(r["pos"]), "ref": r["ref"], "alt": r["alts"], "id": r["rsid"]}
        here = [v for v in variants if v[0] == p["chrom"] and v[1] <= p["pos"] <= v[2]]
        accepted = [v for v in here if v[3][6] == verdict]
        reads, other = count_bases(bam, p, rules)
        got.update(counted_reads=str(reads), another_base_reads=str(other), another_base_share=f"{other / reads:.3f}" if reads else EMPTY)
        if accepted:
            source = words["from_call_file"]
            state, reason, depth, genotype, phase, records = calls.state_of(p, accepted, [], gate, verdict, one)
        else:
            source, gate = words["from_counted_bases"], int(rules["counted_min_reads"])
            beside = "".join(words["other_verdict"].format(verdict=v[3][6]) for v in here)
            state, reason = from_counts(reads, other, beside, rules, words)
            depth, genotype, phase, records = str(reads), "0" if one else "0/0", EMPTY, None
        shown = None
        if state != "no call":
            shown = bases(state, genotype, p, records)
            if shown is None:
                state, reason = "no call", "the record of the call file is no change of this one base"
        got.update(read_from=source, state=state, reason=reason, depth=depth, min_depth=f"{gate:g}", copies="1" if one else "2",
                   genotype_quality=calls.quality_of(p, accepted, []), allele_fraction=calls.fraction_of(p, accepted), phase_set=phase)
        if shown:
            order = [r["ref"]] + r["alts"].split(",")
            got["genotype"] = "/".join(sorted(shown, key=order.index))
            if r["effect_allele"] != NOT_STATED:
                got["copies_of_effect_allele"] = str(shown.count(r["effect_allele"]))
                got["genotype_stated"] = is_stated(got["genotype"], r["stated_for"])
    return out


def in_plain_words(text, words):
    """The text with the words of the engine written as the report writes them."""
    for pair in words["plain_words"].split("|"):
        text = text.replace(*pair.split("="))
    return text


def genotype_in_short(diplotype):
    """A diplotype of one position as its two bases; any other as it stands."""
    found = [ONE_BASE.fullmatch(half) for half in diplotype.split("/")]
    if not all(found) or len({m.group(1) for m in found}) > 1:
        return diplotype
    return f"{found[0].group(1)} {'/'.join(m.group(2) for m in found)}"


def for_the_alleles_read(text, unread, words):
    """The sentence, and which classes of alleles were not read."""
    return words["alleles_read"].format(meaning=text.rstrip("."), alleles="; ".join(IN_BRACKETS.sub("", c) for c in unread)) if unread and text else text


def effects_of(entry_drugs, positions, words):
    """What the sources report of the alleles found, each effect once."""
    said = []
    for p in positions:
        drug = "" if p["drug"].lower() == entry_drugs.lower() else " " + words["short_drug"].format(drug=p["drug"])
        said.append(p["effect"] + drug + ("" if p["population"] == NOT_STATED else " " + words["short_population"].format(population=p["population"])))
    return in_plain_words(" and ".join(dict.fromkeys(said)), words)


def short_of_positions(row, words):
    """One sentence on an entry read at its named positions."""
    if row["state"] == words["finding"]:
        return words["short_finding"].format(effects=effects_of(row["drug_class"], row["carried"], words))
    return words[{words["common"]: "short_common", words["other"]: "short_other", words["no_variant"]: "short_no_variant"}[row["state"]]]


def short_of(row, phenotypes, table, held, both, words):
    """The sentence of the final report."""
    if row["state"] == words["not_assessed"]:
        if row["reporting_class"] == PRESCRIPTIVE:
            return words["established_test"]
        return words["short_no_effect_stated" if row.get("only_unstated") else "short_partly_read" if row.get("shown") else "short_not_assessed"]
    if "carried" in row and row["entry"] not in held:
        # a row for the state itself, or a sentence of the laboratory for a finding
        own, general = table.get((row["entry"], row["state"])), table.get((row["entry"], ANY))
        if own:
            return own["implication"] if own["short"] == NONE else own["short"]
        if row["state"] == words["finding"] and general and general["short"] != NONE:
            return general["short"]
        return short_of_positions(row, words)
    if "carried" not in row and row["reporting_class"] != PRESCRIPTIVE and row["state"] == words["no_variant"] and row["entry"] not in held \
            and not any((row["entry"], p.lower()) in table for p in phenotypes):
        return words["short_normal"]
    short = {key: dict(m, implication=m["implication"] if m["short"] == NONE else m["short"]) for key, m in table.items()}
    if both is not None:
        both = dict(both, implication=both["implication"] if both["short"] == NONE else both["short"])
    return meaning_of(row, phenotypes, short, held, both, words)[0]


def meaning_of(row, phenotypes, table, held, both, words):
    """(what the result means, what is said of the entry in general, the basis)."""
    entry, prescriptive = row["entry"], row["reporting_class"] == PRESCRIPTIVE
    if row["state"] == words["not_assessed"]:
        return " ".join([words["not_assessed_meaning"]] + [words["established_test"]] * prescriptive), "", EMPTY
    general = None if prescriptive else table.get((entry, ANY))
    if entry in held:
        return words["withheld_meaning"], "", "; ".join(held[entry])
    # The general sentence is made for named genotypes: it is this patient's meaning only where the
    # patient has one of them. Else the meaning says so, and the sentence stands as what is said in general.
    other = words["short_other"] if row["state"] == words["finding"] else words["short_normal"]
    if "carried" in row and row["state"] in (words["other"], words["no_variant"]):
        own = table.get((entry, row["state"]))
        return (own["implication"] if own else words["short_other" if row["state"] == words["other"] else "short_no_variant"],
                general["implication"] if general else "", (own or general or {"basis": EMPTY})["basis"])
    made_for = [] if general is None or general["made_for"] == NONE else general["made_for"].split("|")
    said, basis, for_this = [], [], False
    if both is not None:
        said, basis = [both["implication"]], [both["basis"]]
    else:
        for phenotype in phenotypes:
            plain = phenotype.lower()
            if words["no_dosing_phenotype"] in plain:
                said.append((phenotype, words["indeterminate_meaning"]))
                continue
            one = table.get((entry, plain.removeprefix(words["possible_phenotype"] + " ")))
            if one:
                said.append((phenotype, one["implication"]))
                basis.append(one["basis"])
            elif prescriptive:
                said.append((phenotype, words["no_phenotype_row"]))
            elif made_for:
                fits = plain.removeprefix(words["possible_phenotype"] + " ") in made_for
                said.append((phenotype, general["implication"] if fits else other))
                basis.append(general["basis"])
                for_this = for_this or fits
        if len(phenotypes) > 1 and said:
            said = [words["one_of_several"].format(phenotype=p.lower(), meaning=m) for p, m in said] + [words["several_open"]]
        else:
            said = [m for _p, m in said]
    open_ = any(words["no_dosing_phenotype"] in p.lower() for p in phenotypes)
    text = "" if general is None or open_ or for_this else general["implication"]
    if not said and text:
        said, basis, text = [text], [general["basis"]], ""
    return " ".join(said) or words["no_phenotype_row" if prescriptive else "no_meaning"], text, "; ".join(dict.fromkeys(basis)) or EMPTY


def position_answers(report):
    """{entry: [position, genotype and phenotype]}: the answers of the engine for one position of an
    entry it names no star allele for."""
    said = {}
    for name, entry in report.get("genes", {}).items():
        for d in entry.get("recommendationDiplotypes") or []:
            at = d.get("variant") or {}
            if d.get("inferred") and at.get("dbSnpId") and at.get("call") and d.get("phenotypes"):
                answer = f"{at['dbSnpId']} {at['call']}: {'/'.join(d['phenotypes'])}"
                if answer not in said.setdefault(name, []):
                    said[name].append(answer)
    return said


def engine_row(row, table_row, pending, words, answers=()):
    """State, result and detail of an entry the engine reads."""
    notes = [words["allele_pending"].format(allele=c) for c in pending]
    if table_row["not_assessed_reason"] != EMPTY:
        reason = without_columns(table_row["not_assessed_reason"], table_row)
        if answers and reason == NO_DIPLOTYPE:
            reason = words["no_star_allele"]
            notes.insert(0, words["position_answer"].format(answer="; ".join(answers)))
        row.update(state=words["not_assessed"], result=words["not_assessed"], reason=reason, detail=" ".join(notes),
                   result_short=words["not_assessed"])
        return []
    phenotypes = list(dict.fromkeys(p.strip() for p in table_row["phenotype"].split(" OR ")))
    diplotypes = list(dict.fromkeys(d.strip() for d in table_row["diplotype"].split(" OR ")))
    genotype = f" {words['short_or']} ".join(genotype_in_short(d) for d in diplotypes)
    if table_row["phenotype"] == "not assigned by the engine":
        row.update(state=words["not_assessed"], result=" OR ".join(diplotypes), reason=words["no_phenotype"], detail=" ".join(notes), result_short=genotype, shown=True)
        return []
    normal = all(p.lower().startswith(words["normal_phenotype"]) for p in phenotypes)
    phase = [table_row["phase_statement"]] if len(diplotypes) > 1 and table_row["phase_statement"] != EMPTY else []
    row.update(state=words["no_variant" if normal else "finding"], result=" OR ".join(diplotypes), reason=EMPTY,
               detail=" ".join([" OR ".join(phenotypes) + "."] + phase + notes),
               result_short=", ".join([genotype, in_plain_words(f" {words['short_or']} ".join(phenotypes).lower(), words)]), result_finding=EMPTY if normal else genotype)
    return phenotypes


def sentences(open_, words):
    """What is missing in one sentence for each reason, with the names of its positions."""
    return [words[key].format(name=", ".join(names), reason=why).rstrip(".") for (key, why), names in open_.items()]


def positions_row(row, mine, table_row, words):
    """State, result and detail of an entry read at its named positions."""
    def number(text):
        return calls.number(text)
    depth, gate = number(table_row["gene_mean_depth"]), number(table_row["gene_min_depth"])
    sub, sub_gate = number(table_row["subpanel_mean_depth"]), number(table_row["subpanel_min_depth"])
    low = words["low_subpanel"].format(depth=table_row["subpanel_mean_depth"], gate=table_row["subpanel_min_depth"]) if sub is not None and sub_gate is not None and sub < sub_gate \
        else words["no_gene_depth"] if depth is None else words["low_gene"].format(depth=table_row["gene_mean_depth"], gate=table_row["gene_min_depth"]) \
        if gate is not None and depth < gate else None
    said, shown, open_ = [], [], {}      # open_: {(the sentence, its reason): [position]}
    genotypes, found = [], []            # of every position read; the positions with a finding
    carried = usual = other = without = 0
    for p in mine:
        name = p["name"]
        if p["reading"] in (NO_CALLER, NOT_READ):
            open_.setdefault(("no_caller_position" if p["reading"] == NO_CALLER else "not_read_position", p["note"]), []).append(name)
            continue
        if low or p["state"] == "no call":
            open_.setdefault(("no_call", low or p["reason"]), []).append(name)
            continue
        counted = words["said_from_counts"].format(reason=p["reason"]) if p["read_from"] == words["from_counted_bases"] else ""
        another = p["genotype_stated"] == "no" and calls.number(p["copies_of_effect_allele"])
        common = not another and p["common"] == "yes" and calls.number(p["copies_of_effect_allele"])
        genotypes.append(f"{p['rsid']} {p['genotype']}")
        shown.append(genotypes[-1] + (f" ({words['common_allele']})" if common else ""))
        if p["effect_allele"] == NOT_STATED:
            open_.setdefault(("no_effect_allele", p["note"]), []).append(f"{name} {p['genotype']}{counted}")
            continue
        n, total = int(p["copies_of_effect_allele"]), len(p["genotype"].split("/"))
        annotation = words["annotation_text"].format(annotation=p["annotation"], level=p["level"]) if p["annotation"].isdigit() else ""
        carried, usual, other, without = carried + bool(n and not common and not another), usual + bool(common), other + bool(another), without + bool(not n)
        if n and not common and not another:
            found.append(p)
        if n:
            said.insert(len(said) if common or another else 0, words["carries"].format(
                name=name, genotype=p["genotype"], zygosity=words["one_copy"] if total == 1 else words["homozygous"] if n == total else words["heterozygous"], allele=p["effect_allele"],
                common=words["common_detail"].format(frequency=p["effect_frequency"], population=p["frequency_population"]) if common else "",
                source=p["source"], effect=p["effect"], drug=p["drug"], population=p["population"], annotation=annotation,
                stated="" if p["stated_for"] == NOT_STATED else words["other_genotypes" if another else "stated_genotypes"].format(genotypes=p["stated_for"].replace("|", ", ")))
                + counted)
        else:
            said.append(words["carries_not"].format(name=name, genotype=p["genotype"], allele=p["effect_allele"], source=p["source"], annotation=annotation)
                        + counted)
    missing = [p for p in mine if p["effect_allele"] not in (NOT_STATED, "not applicable") and (low or p["state"] == "no call")]
    state = "finding" if carried else "not_assessed" if missing or not usual + other + without else "other" if other else "common" if usual else "no_variant"
    said, why = [s.rstrip(".") for s in said], sentences(open_, words)
    said, why = (said, why) if state == "not_assessed" else (said + why, [])
    row.update(state=words[state], result="; ".join(shown) or words["not_assessed"],
               result_short="; ".join(genotypes) or words["not_assessed"], result_finding="; ".join(f"{p['rsid']} {p['genotype']}" for p in found) or EMPTY,
               carried=found, shown=bool(shown), only_unstated=bool(open_) and all(key == "no_effect_allele" for key, _why in open_),
               detail=". ".join(said) + "." if said else EMPTY, reason=". ".join(why) + "." if why else EMPTY,
               positions_read=str(sum(p["reading"] == SINGLE and not low and p["state"] != "no call" for p in mine)))


def correct(entries, corrections):
    """Puts the corrected words in place of those of the panel design."""
    known = {e["symbol"]: e for e in entries}
    for c in corrections:
        if c["entry"] not in known or c["column"] not in CORRECTED:
            raise calls.PrepError(f"corrections: {c['entry']}, {c['column']}: no such entry, or not one of {', '.join(CORRECTED)}")
        if known[c["entry"]][c["column"]] != c["design"]:
            raise calls.PrepError(f"corrections: {c['entry']}, {c['column']}: the panel's table no longer says {c['design']!r}")
        known[c["entry"]][c["column"]] = c["text"]


def unread_classes(entry, table_row, pending, positions, rules):
    """The pending allele classes of an entry that the engine did not read. A class whose
    position the rules name is read where that position had a call."""
    out = []
    for allele in pending.get(entry, []):
        rsid = rules.get(READ_AT + allele)
        if rsid and not any(p["entry"] == entry and p["rsid"] == rsid and p["reading"] == ENGINE for p in positions):
            raise calls.PrepError(f"rules: {READ_AT}{allele}: {rsid} is no position the engine reads for {entry}")
        if not rsid or rsid in re.findall(r"\w+", table_row["no_call_positions"]):
            out.append(allele)
    return out


def make(sample, entries, groups, table_rows, positions, implications, pending, rules, words, answers):
    """The rows of the table, in the order of the entries of the panel."""
    known = {c for classes in pending.values() for c in classes}
    wrong = [key for key in rules if key.startswith(READ_AT) and key.removeprefix(READ_AT) not in known]
    if wrong:
        raise calls.PrepError(f"rules: {', '.join(wrong)}: no such class in the table of pending classes")
    meanings = {(m["entry"], m["phenotype"].lower()): m for m in implications if m["printed"] != "no"}
    held = {}
    for m in implications:
        if m["printed"] == "no" and (m["entry"], m["phenotype"].lower()) not in meanings:
            held.setdefault(m["entry"], []).append(m["why"])
    rows, found, unread = [], {}, {}
    for n, e in enumerate(entries, 1):
        name, t = e["symbol"], table_rows[e["symbol"]]
        row = dict(sample=sample, entry=name, drug_groups=groups[name], drug_class=e["drug_class"], reporting_class=t["reporting_class"],
                   reporting_class_design=t["reporting_class_design"], class_reason=t["class_reason"], key_variants=e["key_variants"], evidence=e["evidence"],
                   gene_mean_depth=t["gene_mean_depth"], gene_min_depth=t["gene_min_depth"], status=t["status"], origin_note=t["origin_note"], place=n, positions_read=EMPTY)
        mine = [p for p in positions if p["entry"] == name and p["reading"] in (SINGLE, NO_CALLER, NOT_READ)]
        phenotypes = []
        if t["diplotype"] != rules["no_caller"]:
            row["read_by"] = f"{t['engine']} {t['engine_version']}"
            row["positions_read"] = t["positions_defining"]
            unread[name] = unread_classes(name, t, pending, positions, rules)
            phenotypes = engine_row(row, t, unread[name], words, answers.get(name, ()))
        elif mine:
            row["read_by"] = words["read_single"] if any(p["reading"] == SINGLE for p in mine) else words["read_by_none"]
            positions_row(row, mine, t, words)
        else:
            row["read_by"] = words["read_by_none"]
            listed = [words["allele_pending"].format(allele=c) for c in pending.get(name, [])]
            row.update(state=words["not_assessed"], result=words["not_assessed"], detail=EMPTY,
                       reason=" ".join(listed) or words["no_position"], result_short=words["not_assessed"])
        found[name] = phenotypes
        rows.append(row)

    def holds(name, phenotype):
        got = found.get(name) or []
        return bool(got) and all(p.lower().removeprefix(words["possible_phenotype"] + " ") == phenotype for p in got)
    for row in rows:
        both = None
        for (names, phenotype), m in meanings.items():
            pair = names.split("+")
            if len(pair) > 1 and row["entry"] in pair and all(holds(x, phenotype.removesuffix(" in both genes")) for x in pair):
                both = m
        row["meaning"], row["meaning_general"], row["meaning_basis"] = meaning_of(row, found[row["entry"]], meanings, held, both, words)
        row["meaning_short"] = short_of(row, found[row["entry"]], meanings, held, both, words)
        if row["state"] != words["not_assessed"]:
            for column in ("meaning", "meaning_short"):
                row[column] = for_the_alleles_read(row[column], unread.get(row["entry"]), words)
    return rows


def write(path, columns, rows, notes):
    with open(path, "w", newline="") as out:
        for note in notes:
            out.write(f"# {note}\n")
        w = csv.DictWriter(out, fieldnames=columns, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({c: " ".join(str(row.get(c, "")).split()) or EMPTY for c in columns})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--table", required=True, type=Path, help="the table of pgx_table.py")
    ap.add_argument("--entries-table", required=True, type=Path)
    ap.add_argument("--corrections", type=Path, help="words of the table of the entries the laboratory has corrected")
    ap.add_argument("--named-positions", required=True, type=Path)
    ap.add_argument("--drug-groups", required=True, type=Path)
    ap.add_argument("--implications", required=True, type=Path)
    ap.add_argument("--pending-table", required=True, type=Path)
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--entry-rules", required=True, type=Path)
    ap.add_argument("--words", required=True, type=Path)
    ap.add_argument("--sex-table", required=True, type=Path)
    ap.add_argument("--engine-report", required=True, type=Path, help="the report of the engine as JSON")
    ap.add_argument("--phased-vcf", required=True, type=Path, help="the caller's phased call file (indexed)")
    ap.add_argument("--bam", required=True, type=Path, help="the alignment on hg38 (indexed)")
    ap.add_argument("--bcftools", default="bcftools")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--out-positions", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        rules = dict(calls.read_rules(args.rules_table), **{r["key"]: r["value"] for r in calls.read_tsv(args.entry_rules, ("key", "value"))})
        words = {r["key"]: r["value"] for r in calls.read_tsv(args.words, ("key", "value"))}
        entries = calls.read_tsv(args.entries_table, ("symbol", "drug_class", "reporting_class", "key_variants", "evidence", "hg38_chrom", "hg38_start", "hg38_end"))
        if args.corrections:
            correct(entries, calls.read_tsv(args.corrections, ("entry", "column", "design", "text", "why")))
        known = {e["symbol"]: e for e in entries}
        named = calls.read_tsv(args.named_positions, ("entry", "rsid", "name", "chrom", "pos", "ref", "alts", "reading", "effect_allele", "effect_frequency",
                                                      "frequency_population", "stated_for", "effect", "source", "annotation", "level", "note"))
        groups = {r["entry"]: r["drug_groups"] for r in calls.read_tsv(args.drug_groups, ("entry", "drug_groups"))}
        implications = calls.read_tsv(args.implications, ("entry", "phenotype", "implication", "short", "basis", "printed", "why", "made_for"))
        pending = {}
        for r in calls.read_tsv(args.pending_table, ("entry", "allele_class")):
            pending.setdefault(r["entry"], []).append(r["allele_class"])
        table_rows = {r["entry"]: r for r in calls.read_tsv(args.table, ("entry", "row_type", "diplotype", "phenotype", "not_assessed_reason", "no_call_positions")) if r["row_type"] == "entry"}
        for what, names in (("drug groups", set(groups) ^ set(known)), ("table of the entries", set(table_rows) ^ set(known)),
                            ("named positions", {r["entry"] for r in named} - set(known)),
                            ("implications", {n for r in implications for n in r["entry"].split("+")} - set(known)),
                            ("implications, row any", set(known) - {r["entry"] for r in implications if r["phenotype"] == ANY})):
            if names:
                raise calls.PrepError(f"{what}: not the entries of the panel: {', '.join(sorted(names))}")
        try:
            sex = sex_table.read(args.sex_table)
        except sex_table.SexTableError as exc:
            raise calls.PrepError(str(exc))
        regions = args.out.with_suffix(".regions.tsv")
        regions.write_text("".join(f"{r['chrom']}\t{r['pos']}\t{r['pos']}\n" for r in named if r["reading"] == SINGLE))
        variants = calls.fetch(args.bcftools, args.phased_vcf, regions)
        regions.unlink()
        with pysam.AlignmentFile(args.bam) as bam:
            positions = read_positions(named, known, rules, sex, variants, bam, words)
        rows = make(args.sample, entries, groups, table_rows, positions, implications, pending, rules, words, position_answers(json.loads(args.engine_report.read_text())))
    except calls.PrepError as exc:
        sys.stderr.write(f"pgx_entries: {exc}\n")
        return 1
    write(args.out, COLUMNS, rows, [f"pgx_entries.py {__version__}; one row for each pharmacogenomic entry of the panel", rules["status"], rules["origin_note"],
                                    f"genotypes of named positions: {words['strand']}"])
    write(args.out_positions, POSITION_COLUMNS, [dict(p, sample=args.sample) for p in positions if p["reading"] != "engine"],
          [f"pgx_entries.py {__version__}; the named positions no allele of the engine is defined by; {words['strand']}",
           f"caller verdict required: {rules['position_caller_verdict']}; sex: {sex['sex']} ({sex['sex_source']})"])
    count = ", ".join(f"{sum(r['state'] == words[s] for r in rows)} {words[s]}" for s in ("finding", "other", "common", "no_variant", "not_assessed"))
    sys.stderr.write(f"pgx_entries: {len(rows)} entries: {count}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
