#!/usr/bin/env python3
"""
region_copies.py

The copies of a region of the panel, said once: how many the chosen hypothesis of the
copy number fit gives it and why, how many are measured over the whole sample, and how
the region reads against its own chromosome.

The gene-level step reads the depth of a region against the median level of its own
chromosome, so that a gene is told from the chromosome it lies on. On a chromosome that
is lost as a whole every gene then reads "no change", and the copies counted from that
level are near two while one is there. That number is a level, not a count: the report
never calls it copies. What a reader takes for the copies of a gene are the columns
made here (rule copies_here of assets/report_forms.tsv), for every hypothesis:

  copies_here             the copies as a whole number, or "not settled"
  copies_here_expected    the copies expected there: those of the hypothesis on that
                          chromosome, or of a normal cell where the fit has no bin
  copies_here_said        the copies as a sentence, with the reason
  copies_measured_here    the mean copies over all cells that the depth gives
  against_own_chromosome  the reading of the gene-level step, in words

The copies are those of the segment of the hypothesis that the middle of the region
lies in, with two exceptions. Where the gene-level step reads a change of the region
that the hypothesis does not hold (its bins are larger than a gene), the copies are 0 if
nothing is left at the purity of the hypothesis, and not settled otherwise. Where the
fit has no bin, they are read from the region's own depth, and settled where that lies
near a whole number (copies_within of assets/report_drawing_rules.tsv).

A stretch inside a region is read against the rest of the region: its copies are those
of the region times that level (part_of).

Nothing is decided here: the default view of no table reads these columns.
"""

from __future__ import annotations

import json

import table_view

COLUMNS = ("copies_here", "copies_here_expected", "copies_here_said", "copies_measured_here", "against_own_chromosome")
WORDS = ("here_change", "here_expected", "here_as_expected", "here_one_parent", "here_whole", "here_part", "here_altered",
         "here_lost", "here_gained", "here_lower", "here_higher", "here_none_left", "here_open", "here_depth", "here_no_bin",
         "here_not_settled", "here_not_measured", "own_unchanged", "own_loss", "own_gain", "own_not_assessed", "copy_one", "copies")
NORMAL = 2
UNCHANGED = "unchanged"


class RegionError(Exception):
    pass


def words_of(labels):
    absent = [n for n in WORDS if n not in labels]
    if absent:
        raise RegionError("report_texts.tsv: no text " + ", ".join("label_" + n for n in absent))
    return {n: labels[n] for n in WORDS}


def filled(text, **values):
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def counted(words, n):
    return f"{n} {words['copy_one'] if n == 1 else words['copies']}"


def arms_of(path):
    """{label of a change: the arm it is of, "whole" for a whole chromosome}."""
    with open(path, encoding="utf-8") as handle:
        record = json.load(handle)
    return {str(a["label"]): str(a.get("arm", "")) for a in record.get("abnormalities") or []}


def settled(value, within):
    """The whole number a measured one lies near, or None."""
    if value is None:
        return None
    whole = max(0, round(value))
    return whole if abs(value - whole) <= within else None


def reason(words, piece, arms, chrom, expected):
    """Why the hypothesis gives the segment its copies."""
    lost = piece.total < expected
    if not piece.changes:
        return words["here_altered"]
    said = []
    for change in piece.changes:
        whole = arms.get(change.label) == "whole" and piece.total != expected
        said.append(filled(words["here_whole" if whole else "here_part"], chrom=chrom[3:] if chrom.startswith("chr") else chrom,
                           state=words["here_lost" if lost else "here_gained"], change=change.label))
    return ", ".join(said)


def cells_of(words, within, states, row, state=None, answer=None, arms=None):
    """The cells of one region. `row` holds call, ratio, level (log2 against two copies of
    the autosomes at the copies expected) and expected (the copies of a normal cell) as the
    gene-level step wrote them; `state` and `answer` are those of bin/copy_state.py, None
    where no fit was made or the region has no place on its reference."""
    level, normal = table_view.to_number(row["level"]), table_view.to_number(row["expected"])
    ratio = table_view.to_number(row["ratio"])
    purity = 1.0 if state is None or state.purity is None else state.purity
    autosomal = float(NORMAL) if state is None else state.mean_autosomal()
    measured = None if None in (level, normal, autosomal) else 2 ** level * normal / NORMAL * autosomal
    own = settled(None if measured is None or purity <= 0 else (measured - (1 - purity) * normal) / purity, within)
    call = states.get(row["call"], "not assessed")
    against = words["own_not_assessed"] if ratio is None or call == "not assessed" else \
        filled(words["own_" + call], ratio=f"{ratio:.2f}")
    piece = None
    if answer is not None and answer.pieces:
        middle = (answer.start + answer.end) // 2
        piece = next((p for p in answer.pieces if p.lo <= middle < p.hi), None) \
            or max(answer.pieces, key=lambda p: p.length())
    if piece is None:
        said = filled(words["here_depth"], copies=counted(words, own)) if own is not None else words["here_no_bin"]
        n, expected = own, row["expected"]
    else:
        n, expected = piece.total, state.expected_at(answer.chrom)
        at = state.normal_at(answer.chrom)
        predicted = float(at) if n == at else None if state.purity is None else purity * n + (1 - purity) * at
        apart = None if None in (measured, predicted) else measured - predicted
        differs = call in ("loss", "gain") and apart is not None and abs(apart) > within and (apart < 0) == (call == "loss")
        if differs and own == 0 and n > 0:
            said = filled(words["here_none_left"], copies=counted(words, 0), total=counted(words, n))
            n = 0
        elif differs:
            said = filled(words["here_open"], total=counted(words, n), state=words["here_lower" if apart < 0 else "here_higher"])
            n = None
        else:
            changed = n != expected or bool(piece.changes) or piece.altered
            copies = filled(words["here_one_parent"], copies=counted(words, n)) if at == NORMAL and n >= NORMAL and piece.minor == 0 else counted(words, n)
            said = filled(words["here_change"], copies=copies, why=reason(words, piece, arms or {}, answer.chrom, expected)) if changed \
                else filled(words["here_as_expected"], copies=copies)
            if changed and expected != at:
                said += filled(words["here_expected"], n=expected)
    return {"copies_here": words["here_not_settled"] if n is None else str(n), "copies_here_expected": str(expected), "copies_here_said": said,
            "copies_measured_here": words["here_not_measured"] if measured is None else f"{measured:.2f}",
            "against_own_chromosome": against}


def cells(rule, words, within, states, table, where=None, state=None, karyotype=None):
    """{column: [cells]} of a table of regions under one hypothesis; `where` holds the
    interval of each row on the reference of the fit, or None."""
    held = {n: table.column(c) for n, c in rule.items()}
    arms = arms_of(karyotype) if karyotype else {}
    out = {n: [] for n in COLUMNS}
    for r in range(table.rows):
        answer = state.at(*where[r]) if state is not None and where[r] is not None else None
        one = cells_of(words, within, states, {n: column[r] for n, column in held.items()}, state, answer, arms)
        for n in COLUMNS:
            out[n].append(one[n])
    return out


def part_of(here, level, expected, words):
    """The copies of a stretch inside a region: those of the region times the level the
    stretch has against the rest of it (`level` where `expected` reads as no change)."""
    n, number, two = table_view.to_number(here), table_view.to_number(level), table_view.to_number(expected)
    if n is None or number is None or not two:
        return words["here_not_settled"]
    return f"{n * number / two:.2f}"
