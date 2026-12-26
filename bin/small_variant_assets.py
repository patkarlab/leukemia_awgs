#!/usr/bin/env python3
"""
small_variant_assets.py

Readers of the asset tables of the small-variant path, used by every step of
it: the rules table, the hotspot table, the severity order of consequence
terms and the column table. A library; run as a script it prints what the
tables hold, which is how the pipeline checks them before the path starts.

Nothing of clinical meaning is a constant here. Thresholds, words and term
lists are rows of the rules table; genes and residues are rows of the
hotspot table; column names and their order are rows of the column table.

Every reader stops (AssetError) on a table it cannot read as written: a
missing column, a row of another width, a rule that is asked for and not
there, a value that is not a number where one is needed.

Usage
-----
    small_variant_assets.py --rules R --hotspots H --severity S --columns C
"""

import argparse
import re
import sys

__version__ = "0.1.0"

# How a residue is written. These are forms of notation, not biology: the
# Hotspot cell of a residue row ("R132", "132", "V617F") and the protein
# change of a variant ("p.Arg132His", "p.(Arg132His)", "p.R132H").
HOTSPOT_RESIDUE = re.compile(r"[A-Z]?(\d+)")
RESIDUE_RANGE = re.compile(r"residue_(\d+)_(\d+)")
PROTEIN_RESIDUE = re.compile(r"p\.\(?[A-Za-z]{1,3}(\d+)")
RESIDUE_TYPES = ("residue", "specific_aa")
RANGE_PREFIX = "residue_"


class AssetError(Exception):
    pass


def read_table(path, need=()):
    """(names, rows) of a tab-separated table. Lines that begin with "#" are
    comments wherever they stand; the first other line is the header. Each
    row is a dict with its line number under the key "_line"."""
    names, rows = None, []
    with open(path) as handle:
        for number, raw in enumerate(handle, start=1):
            line = raw.rstrip("\n")
            if line.startswith("#"):
                continue
            if not line.strip():
                raise AssetError("%s line %d: an empty line" % (path, number))
            cells = line.split("\t")
            if names is None:
                names = cells
                if len(set(names)) != len(names):
                    raise AssetError("%s: a column name stands twice" % path)
                for column in need:
                    if column not in names:
                        raise AssetError("%s has no column %s" % (path, column))
                continue
            if len(cells) != len(names):
                raise AssetError("%s line %d: %d cells, the header has %d"
                                 % (path, number, len(cells), len(names)))
            row = dict(zip(names, cells))
            row["_line"] = number
            rows.append(row)
    if names is None:
        raise AssetError("%s has no header line" % path)
    return names, rows


# ------------------------------------------------------------------- rules --

class Rules:
    """The rules table: rule, key, value, tspipe_value, note.

    A key that stands on several rows is a list, in the order of the rows.
    column="tspipe_value" reads the values of the targeted pipeline in place
    of this pipeline's; a row whose value there is "." is then left out.
    """

    COLUMNS = ("rule", "key", "value", "tspipe_value", "note")

    def __init__(self, path, column="value"):
        if column not in ("value", "tspipe_value"):
            raise AssetError("the rules are read from value or tspipe_value")
        self.path = str(path)
        names, rows = read_table(path, need=self.COLUMNS)
        self.rows = rows
        self._values = {}
        self._order = []
        for row in rows:
            for name in self.COLUMNS:
                if not row[name].strip():
                    raise AssetError("%s line %d: %s is empty"
                                     % (path, row["_line"], name))
            if column == "tspipe_value" and row["tspipe_value"] == ".":
                continue
            pair = (row["rule"], row["key"])
            if pair not in self._values:
                self._order.append(pair)
            self._values.setdefault(pair, []).append(row[column])

    def override(self, rule, key, values):
        """Another value for one key (tests, and the comparison with the
        targeted pipeline). The key must be in the table."""
        if (rule, key) not in self._values:
            raise AssetError("%s: no rule %s %s to give another value"
                             % (self.path, rule, key))
        self._values[(rule, key)] = [str(v) for v in values]

    def has(self, rule, key):
        return (rule, key) in self._values

    def values(self, rule, key):
        try:
            return list(self._values[(rule, key)])
        except KeyError:
            raise AssetError("%s: no row for rule %s, key %s"
                             % (self.path, rule, key))

    def value(self, rule, key):
        found = self.values(rule, key)
        if len(found) != 1:
            raise AssetError("%s: rule %s, key %s stands on %d rows; one "
                             "is needed" % (self.path, rule, key, len(found)))
        return found[0]

    def number(self, rule, key):
        text = self.value(rule, key)
        try:
            return float(text)
        except ValueError:
            raise AssetError("%s: rule %s, key %s: '%s' is not a number"
                             % (self.path, rule, key, text))

    def integer(self, rule, key):
        number = self.number(rule, key)
        if number != int(number):
            raise AssetError("%s: rule %s, key %s: %s is not a whole number"
                             % (self.path, rule, key, number))
        return int(number)

    def keys(self, rule):
        """The keys of a rule, in the order of their first rows."""
        found = [key for r, key in self._order if r == rule]
        if not found:
            raise AssetError("%s: no row for rule %s" % (self.path, rule))
        return found

    def labels(self):
        """[(rule id, label)] in the order in which the rules are tried."""
        return [(key, self.value("label", key)) for key in self.keys("label")]

    def label(self, rule_id):
        return self.value("label", rule_id)

    def is_missing(self, cell):
        """Whether a cell holds no value: empty, the missing word, or a cell
        that begins with the words by which a tool says it could not
        answer."""
        text = str(cell if cell is not None else "").strip()
        if not text or text in self.values("missing", "value"):
            return True
        if self.has("missing", "prefix"):
            return any(text.startswith(p) for p in self.values("missing", "prefix"))
        return False

    def number_of(self, cell):
        """The number in a cell, or None when the cell holds no value or
        no number."""
        if self.is_missing(cell):
            return None
        try:
            number = float(str(cell).strip())
        except ValueError:
            return None
        return None if number != number else number


# ---------------------------------------------------------------- hotspots --

class Hotspots:
    """The hotspot table, read as the filter of the targeted pipeline reads
    it: gene and residue number, or gene and a range of residues."""

    COLUMNS = ("Gene", "Hotspot", "Match_Type", "Always_Exempt")

    def __init__(self, path):
        self.path = str(path)
        self.names, self.rows = read_table(path, need=self.COLUMNS)
        self.ranges = {}
        self.read = []
        self.not_read = []
        for row in self.rows:
            gene = row["Gene"].strip()
            spot = row["Hotspot"].strip()
            kind = row["Match_Type"].strip()
            if row["Always_Exempt"] not in ("yes", "no"):
                raise AssetError("%s line %d: Always_Exempt is '%s', not yes "
                                 "or no" % (path, row["_line"], row["Always_Exempt"]))
            span = None
            if kind in RESIDUE_TYPES:
                found = HOTSPOT_RESIDUE.match(spot)
                if found:
                    span = (int(found.group(1)), int(found.group(1)))
            elif kind.startswith(RANGE_PREFIX):
                found = RESIDUE_RANGE.fullmatch(kind)
                if found:
                    span = (int(found.group(1)), int(found.group(2)))
            if span is None:
                if row["Always_Exempt"] == "yes":
                    raise AssetError("%s line %d: Always_Exempt yes on a row "
                                     "the filter does not read"
                                     % (path, row["_line"]))
                self.not_read.append(row)
                continue
            self.read.append(row)
            self.ranges.setdefault(gene, []).append(
                (span[0], span[1], row["Always_Exempt"] == "yes"))

    @staticmethod
    def residue(hgvsp):
        """The residue number of a protein change, or None."""
        found = PROTEIN_RESIDUE.search(str(hgvsp or ""))
        return int(found.group(1)) if found else None

    def _hits(self, gene, hgvsp):
        ranges = self.ranges.get(str(gene).strip())
        if not ranges:
            return []
        residue = self.residue(hgvsp)
        if residue is None:
            return []
        return [r for r in ranges if r[0] <= residue <= r[1]]

    def at_hotspot(self, gene, hgvsp):
        """Whether the protein change lies at a hotspot residue of the gene.
        The amino acid change is not compared."""
        return bool(self._hits(gene, hgvsp))

    def always_exempt(self, gene, hgvsp):
        """Whether the residue's row reads Always_Exempt yes."""
        return any(r[2] for r in self._hits(gene, hgvsp))


# ---------------------------------------------------------------- severity --

class Severity:
    """The severity order of consequence terms; a lower rank is more
    severe. A term that is not listed ranks after every listed one."""

    def __init__(self, path):
        self.path = str(path)
        _, rows = read_table(path, need=("rank", "term"))
        self.rank = {}
        for place, row in enumerate(rows):
            if row["rank"] != str(place):
                raise AssetError("%s line %d: rank %s stands at place %d"
                                 % (path, row["_line"], row["rank"], place))
            if row["term"] in self.rank:
                raise AssetError("%s line %d: %s stands twice"
                                 % (path, row["_line"], row["term"]))
            self.rank[row["term"]] = place
        if not self.rank:
            raise AssetError("%s holds no term" % path)
        self.worst = len(self.rank) + 1

    def of(self, consequence):
        """Rank of the most severe term of a consequence ("&"-joined)."""
        ranks = [self.rank.get(term.strip(), self.worst)
                 for term in str(consequence or "").split("&")]
        return min(ranks) if ranks else self.worst


# ----------------------------------------------------------------- columns --

class Columns:
    """The column table: names and order of the all-rows table and of the
    clinical table."""

    COLUMNS = ("column", "all_rows", "clinical", "origin", "tspipe_name",
               "written_by", "meaning")
    TABLES = ("all_rows", "clinical")

    def __init__(self, path):
        self.path = str(path)
        _, self.rows = read_table(path, need=self.COLUMNS)
        seen = set()
        for row in self.rows:
            if row["column"] in seen:
                raise AssetError("%s line %d: column %s stands twice"
                                 % (path, row["_line"], row["column"]))
            seen.add(row["column"])
            if row["origin"] not in ("tspipe", "own"):
                raise AssetError("%s line %d: origin is '%s'"
                                 % (path, row["_line"], row["origin"]))
            for name in self.COLUMNS:
                if not row[name].strip():
                    raise AssetError("%s line %d: %s is empty"
                                     % (path, row["_line"], name))
        self._order = {}
        for table in self.TABLES:
            placed = []
            for row in self.rows:
                if row[table] == ".":
                    continue
                if not row[table].isdigit():
                    raise AssetError("%s line %d: %s is '%s'"
                                     % (path, row["_line"], table, row[table]))
                placed.append((int(row[table]), row["column"]))
            placed.sort()
            if [place for place, _ in placed] != list(range(1, len(placed) + 1)):
                raise AssetError("%s: the places of %s do not run from 1 "
                                 "without a gap" % (path, table))
            self._order[table] = [column for _, column in placed]

    def order(self, table):
        if table not in self._order:
            raise AssetError("no table %s in %s" % (table, self.path))
        return list(self._order[table])

    def written_by(self, step, table=None):
        """The columns a step fills, in the order of a table (or of the
        column table itself)."""
        mine = [row["column"] for row in self.rows if row["written_by"] == step]
        if table is None:
            return mine
        return [column for column in self.order(table) if column in mine]

    def meaning(self, column):
        for row in self.rows:
            if row["column"] == column:
                return row["meaning"]
        raise AssetError("%s has no column %s" % (self.path, column))


def main():
    ap = argparse.ArgumentParser(
        description="Read the asset tables of the small-variant path and "
                    "say what they hold; exit 1 when one cannot be read.")
    ap.add_argument("--rules")
    ap.add_argument("--hotspots")
    ap.add_argument("--severity")
    ap.add_argument("--columns")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()
    try:
        if args.rules:
            rules = Rules(args.rules)
            print("rules: %d rows; labels in order: %s"
                  % (len(rules.rows), ", ".join(l for _, l in rules.labels())))
        if args.hotspots:
            spots = Hotspots(args.hotspots)
            print("hotspots: %d rows, %d read (%d genes), %d not read"
                  % (len(spots.rows), len(spots.read), len(spots.ranges),
                     len(spots.not_read)))
        if args.severity:
            print("severity: %d terms" % len(Severity(args.severity).rank))
        if args.columns:
            columns = Columns(args.columns)
            print("columns: %s" % ", ".join(
                "%s %d" % (t, len(columns.order(t))) for t in Columns.TABLES))
    except (AssetError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
