#!/usr/bin/env python3
"""
evidence_rules.py

Reads assets/al_evidence_rules.tsv for every script that uses it, so that
the table is parsed and checked in one place. A rule that is missing, not a
whole number, or below zero stops the caller: a value read wrongly is worse
than no run. The support values are the dashboard's default view; they gate
nothing.

A rule of OPTIONAL is one that only the steps that ask for it need: a table
without it reads as before, and the step that needs it stops (needed()).
"""

from __future__ import annotations

import csv
from pathlib import Path

REQUIRED = ("min_molecules", "min_callers", "molecule_window_bp",
            "molecule_min_mapq", "junction_tolerance_bp", "callers_counted",
            "exchange_pairing_bp", "named_gene_fallback_bp")
# Rules that only the steps that ask for them need.
OPTIONAL = ("igv_open_flank_bp", "duplication_length_tolerance_pct",
            "strand_pair_max_gap_s", "strand_pair_min_cover_pct",
            "mobile_element_gap_bp")
# Rules whose value is a comma-separated list of names, not a number.
LISTS = ("callers_counted",)


class RulesError(Exception):
    pass


def load(path) -> dict:
    """rule -> whole number, or a tuple of lower-case names for a rule in
    LISTS. Raises RulesError on anything unexpected."""
    path = Path(path)
    if not path.is_file():
        raise RulesError(f"evidence rules not found: {path}")
    rules = {}
    with open(path) as fh:
        for row in csv.DictReader((l for l in fh if not l.startswith("#")),
                                  delimiter="\t"):
            name = (row.get("rule") or "").strip()
            if not name:
                continue
            if name in rules:
                raise RulesError(f"{path}: rule '{name}' is given twice")
            if name in LISTS:
                names = tuple(x.strip().lower() for x in
                              (row.get("value") or "").split(",") if x.strip())
                if not names:
                    raise RulesError(f"{path}: rule '{name}' names nothing")
                rules[name] = names
                continue
            try:
                value = int((row.get("value") or "").strip())
            except ValueError:
                raise RulesError(f"{path}: rule '{name}' is not a whole "
                                 f"number") from None
            if value < 0:
                raise RulesError(f"{path}: rule '{name}' is below zero")
            rules[name] = value
    missing = [r for r in REQUIRED if r not in rules]
    if missing:
        raise RulesError(f"{path}: missing rule(s) {', '.join(missing)}")
    unknown = sorted(set(rules) - set(REQUIRED) - set(OPTIONAL))
    if unknown:
        raise RulesError(f"{path}: unknown rule(s) {', '.join(unknown)}")
    return rules


def needed(rules, name, path="the rules table"):
    """The value of a rule of OPTIONAL that the caller cannot do without."""
    if name not in rules:
        raise RulesError(f"{path}: no rule '{name}'")
    return rules[name]
