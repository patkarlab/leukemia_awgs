#!/usr/bin/env python3
"""
copy_number_tables.py

What the copy number steps share: the reader of the rules table, the reader
of interval files, the binomial interval, and the reader and writer of their
tab-separated tables.

The rules table (assets/copy_number_rules.tsv) holds every number that decides
a result. Each row carries a status (provisional or calibrated) and a basis;
"No basis recorded" is a valid basis and says that the number was taken over
without one. A row without status or basis stops the step.

Nothing here names a sample, a gene or a coordinate.
"""
from __future__ import annotations

import csv
import gzip
import math
import sys
from pathlib import Path

__version__ = "0.1.0"

RULE_COLUMNS = ["key", "value", "status", "basis", "source", "note"]
RULE_STATUS = ("provisional", "calibrated", "definition")
WILSON_Z_95 = 1.959963984540054


def die(msg: str) -> None:
    sys.exit(f"copy number: {msg}")


def open_text(path, mode="rt"):
    path = str(path)
    return gzip.open(path, mode) if path.endswith(".gz") else open(path, mode)


def read_rules(path) -> dict:
    """The rules table as key -> text value. Stops on a row without status or basis."""
    rules = {}
    with open(path) as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
    if not rows or rows[0] != RULE_COLUMNS:
        die(f"{path}: the header must be {' '.join(RULE_COLUMNS)}")
    for r in rows[1:]:
        if len(r) != len(RULE_COLUMNS):
            die(f"{path}: row '{r[0]}' has {len(r)} cells, not {len(RULE_COLUMNS)}")
        key, value, status, basis = r[0], r[1], r[2], r[3]
        if key in rules:
            die(f"{path}: '{key}' is listed twice")
        if status not in RULE_STATUS:
            die(f"{path}: '{key}' has status '{status}', not one of {', '.join(RULE_STATUS)}")
        if not basis.strip():
            die(f"{path}: '{key}' has no basis; write 'No basis recorded' where there is none")
        if not value.strip():
            die(f"{path}: '{key}' has no value")
        rules[key] = value
    return rules


class Rules:
    """Typed access to the rules; a key the table does not hold stops the step."""

    def __init__(self, path):
        self.path = str(path)
        self._r = read_rules(path)
        self.used = set()

    def _get(self, key):
        if key not in self._r:
            die(f"{self.path}: the rule '{key}' is missing")
        self.used.add(key)
        return self._r[key]

    def f(self, key) -> float:
        return float(self._get(key))

    def i(self, key) -> int:
        return int(float(self._get(key)))

    def s(self, key) -> str:
        return self._get(key)

    def floats(self, key) -> list:
        return [float(x) for x in self._get(key).split(",") if x.strip()]

    def has(self, key) -> bool:
        return key in self._r


def read_bed(path) -> list:
    """(chrom, start, end, name) of an interval file; '#' lines and track lines are notes."""
    out = []
    with open_text(path) as fh:
        for ln in fh:
            if not ln.strip() or ln.startswith(("#", "track", "browser")):
                continue
            p = ln.rstrip("\n").split("\t")
            if len(p) < 3:
                die(f"{path}: an interval line has fewer than three columns")
            out.append((p[0], int(p[1]), int(p[2]), p[3] if len(p) > 3 else ""))
    return out


def read_beds(paths) -> list:
    """The intervals of several interval files, one file after the other; no file: no interval."""
    out = []
    for path in (paths or []):
        out.extend(read_bed(path))
    return out


def wilson_interval(k: int, n: int, z: float = WILSON_Z_95):
    """
    Ported from evaluation/allele_balance.py (_wilson_ci): Wilson score interval of k / n.
    """
    n = int(n)
    if n <= 0:
        return (0.0, 1.0)
    k = min(max(int(k), 0), n)
    p = float(k) / float(n)
    z2 = z * z
    denom = 1.0 + z2 / float(n)
    center = (p + z2 / (2.0 * float(n))) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * float(n))) / float(n))) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def read_table(path) -> list:
    """Rows of a tab-separated table as dictionaries; '#' lines are notes."""
    with open_text(path) as fh:
        lines = [ln for ln in fh if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def write_table(path, columns, rows, notes=()) -> None:
    """A tab-separated table; an empty cell is refused (write the reason instead)."""
    with open_text(path, "wt") as out:
        for n in notes:
            out.write(f"# {n}\n")
        out.write("\t".join(columns) + "\n")
        for r in rows:
            cells = []
            for c in columns:
                v = r[c]
                v = "" if v is None else str(v)
                if v == "":
                    die(f"{path}: empty cell in column '{c}'")
                cells.append(v)
            out.write("\t".join(cells) + "\n")


def fmt(x, digits=4) -> str:
    """A number for a table; not-a-number is never written as a number."""
    if x is None:
        return "not assessed"
    try:
        xf = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isnan(xf) or math.isinf(xf):
        return "not assessed"
    text = f"{xf:.{digits}f}"
    return text.lstrip("-") if float(text) == 0.0 else text


NOT_A_NUMBER = ("", "not assessed", "not used", "not estimable from copy number")


def number(text):
    """A cell of a table as a number, or None where the table says that there is none."""
    text = str(text).strip()
    if text in NOT_A_NUMBER or text.startswith("below"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


CHROM_ORDER = {f"chr{i}": i for i in range(1, 23)}
CHROM_ORDER["chrX"] = 23
CHROM_ORDER["chrY"] = 24


def chrom_key(chrom: str) -> int:
    return CHROM_ORDER.get(chrom, 99)
