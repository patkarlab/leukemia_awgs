#!/usr/bin/env python3
"""
event_table.py

Makes a table of the report from another table of the report: one row for
each group of rows of the source that belong together.

The report shows a rearrangement as one event: the junction records of the
callers that describe one exchange between two chromosomes, or one junction
within a chromosome. Which records those are is not worked out here. The
pipeline writes an id on every record, and the rule `key` names the columns
that hold it; this module puts the records with one id into one row and
describes them. The same module makes a table with one row per row of its
source (a key that no two rows share), where a table needs columns that
read the same for rows of two kinds.

Nothing here names a gene, a sample, a caller or a column of a table. What
is grouped, which record leads, which end comes first, what is a flag and
how each column of the new table is worked out are rows of two asset
tables: assets/report_forms.tsv (the rules of a table) and
assets/report_event_columns.tsv (its columns).

The rules of a table (report_forms.tsv)
---------------------------------------
  made_from   the table of the report it is made from
  key         the id of a row: alternatives joined by " or ", the first one
              that applies is taken. An alternative of one column applies
              where the cell states something; an alternative of several
              columns, joined by |, always applies and is the cells joined
              by |
  lead        the order of the records of a row, as a sort (column:asc or
              column:desc, joined by ,); the first record leads
  sides       the column that says where an end of a record lies, with ? in
              the place of the letter of the end (chrom_?). A table without
              this rule has no ends
  side_a      which end of a row comes first: tests joined by ; and tried
              in their order
                names:COLUMN       the first record, in lead order, whose
                                   cell names an end (a or b; the first of
                                   a list joined by ,)
                unlike:PATTERN=V|W exactly one end of the lead record has a
                                   cell that is not one of the values
                first:PATTERN,...  the end of the lead record that comes
                                   first by the cells of these columns
              Where no test decides, end a of the lead record is first
  name        the column that says a record carries a name; the columns
              made with "named" are read from the first record that does
  group       the column whose cell names the group of a row: the first
              value of the cell (a list joined by ,) of the record that
              `names` read, or of the first record that states it
  flag_stated a column whose stated cell flags a record; the cell is the
              reason
  flag_if:X   CONDITION => REASON: a record that meets the condition (one
              condition, written as in default_filter) is flagged with the
              reason
  nothing     the word a cell holds when nothing is stated; no cell of the
              new table is empty

How a column is worked out (report_event_columns.tsv, column `how`)
-------------------------------------------------------------------
  key                      the id of the row
  key_column               the alternative of `key` that gave it
  count                    the number of records
  rows                     the rows of the source, counted from 0, in lead
                           order and joined by ,
  record_sides             for each of those records, which of its ends is
                           the first end of the row (a or b), joined by ,
  lead COLUMN              the cell of the lead record
  stated COLUMN            the first stated cell, in lead order
  stated_if_there COLUMN   the same; nothing is stated where the source has no
                           such column (a table of the panel that not every
                           panel has writes it)
  named COLUMN             the cell of the first record that states `name`
  named_or_lesion COLUMN | LESION
                           the same; where no record carries a name, the tier
                           the table of the single-gene lesions gives the lesion
                           in column LESION
  all_are COLUMN = VALUE [and COLUMN = VALUE ...] => WORD ; HOW
                           WORD where every record of the row has the value in
                           each COLUMN; else, and where the source lacks one of them,
                           the cell HOW makes (any other way of this list)
  called COLUMN; P; B; T; KIND=WORD, ...
                           the name of the row in words, never empty: the cell
                           of the first record that states COLUMN (`name`);
                           where none does, its two ends by their names (the
                           pattern P) or, where an end has none, by its band
                           (the pattern B), and the word for the kind of change
                           in column T of the lead record. Ends that share a
                           name are named once; ends on two chromosomes are
                           joined by " / "
  first_of A|B             the first stated cell of the lead record among
                           these columns
  first_of_name A|B        the name of that column
  max COLUMN, min COLUMN   the largest, smallest number among the records
  at_max COLUMN OF         the cell of COLUMN of the record max OF reads
  any COLUMN = VALUE       yes where a record has the value, else no
  distinct COLUMN          how many different stated cells
  union COLUMN             the different values of the lists (joined by ,)
                           of the records, in the order they are met
  union_count COLUMN       how many
  values COLUMN            the different stated cells, joined by " | "
  values_where C | D = V   the same among the records whose D is V; among
                           all records where none is
  side_a P, side_b P       the cell of that end of the lead record
  side_a_min P, side_a_max P, side_b_min P, side_b_max P
                           the smallest, largest number of that end among
                           the records
  page_a P, page_b P       the first stated cell of that end among the
                           records that is not the wording for "no page"
  page_a_at P Q, page_b_at P Q
                           the cell of Q for the record page_a P read (the
                           lead record where no record has a page)
  within COLUMN            the cell of the lead record where both ends of
                           the row lie on one chromosome; otherwise "not
                           applicable"
  group                    the group of the row
  group_size               how many rows of the table are in that group
  flag                     yes where a record is flagged, else no
  flag_reason              the reasons, joined by "; ", and on how many of
                           the records; "none" where no record is flagged
  rank COLUMN              the rank of the row's cell of COLUMN (a column
                           of the new table that stands before this one),
                           from assets/report_value_styles.tsv
  best COLUMN              the stated cell of the records that ranks first
                           among the values assets/report_value_styles.tsv
                           lists for the column that is made; where no cell
                           is among them, the first stated cell
"""

from __future__ import annotations

import functools

import report_config
import table_view

__version__ = "0.3.0"

NOT_APPLICABLE = "not applicable"
NONE = "none"
ENDS = ("a", "b")


class EventError(Exception):
    pass


def sided(pattern, end):
    if pattern.count("?") != 1:
        raise EventError(f"{pattern!r}: a column of an end has one ? in the "
                         f"place of the letter of the end")
    return pattern.replace("?", end)


def parse_key(text):
    """[[columns]] of a key rule: the alternatives, each a list of columns."""
    out = []
    for alternative in text.split(" or "):
        columns = [c.strip() for c in alternative.split("|")]
        if not all(columns):
            raise EventError(f"key: not columns joined by | or ' or ': {text!r}")
        out.append(columns)
    return out


def parse_side_tests(text):
    tests = []
    for part in text.split(";"):
        kind, colon, rest = part.strip().partition(":")
        rest = rest.strip()
        if not colon or not rest:
            raise EventError(f"side_a: not test:argument: {part.strip()!r}")
        if kind == "names":
            tests.append(("names", rest))
        elif kind == "unlike":
            pattern, equals, values = rest.partition("=")
            if not equals or not values.strip():
                raise EventError(f"side_a: unlike is PATTERN=value|value: {rest!r}")
            tests.append(("unlike", pattern.strip(),
                          [v.strip() for v in values.split("|")]))
        elif kind == "first":
            tests.append(("first", [p.strip() for p in rest.split(",")]))
        else:
            raise EventError(f"side_a: no test {kind!r}")
    return tests


def parse_flag_if(text):
    condition, arrow, reason = text.partition("=>")
    if not arrow or not reason.strip():
        raise EventError(f"flag_if: CONDITION => REASON, not {text!r}")
    filters = report_config.parse_filter(condition, "flag_if")
    if len(filters) != 1:
        raise EventError(f"flag_if: one condition, not {condition.strip()!r}")
    (column, filt), = filters.items()
    return column, filt, reason.strip()


def parse_how(text):
    name, _, rest = text.strip().partition(" ")
    return name, rest.strip()


class Deriver:
    """One table made from another. `columns` is {name: [cells]} of the
    source, `rows` its number of rows, `rules` the rules of the new table
    {rule: value}, `specs` its columns [(name, how)], `styles` {column:
    {value: {"rank": n}}}, `words` the cells that are not a value, and
    `lesions` the tier of each single-gene lesion, by its label."""

    def __init__(self, columns, rows, rules, specs, styles=None, words=(),
                 no_page="no page built", where="the table", lesions=None):
        self.lesions = lesions or {}
        self.columns, self.n, self.rules = columns, rows, rules
        self.specs = [(name, parse_how(how)) for name, how in specs]
        self.styles = styles or {}
        self.words = set(words) | {""}
        self.no_page, self.where = no_page, where
        self.nothing = rules.get("nothing", "not stated")
        if "key" not in rules:
            raise EventError(f"{where}: no rule key")
        self.key = parse_key(rules["key"])
        self.lead = report_config.parse_sort(rules.get("lead", NONE), "lead")
        self.sides = rules.get("sides")
        self.tests = parse_side_tests(rules["side_a"]) if "side_a" in rules else []
        self.name, self.group = rules.get("name"), rules.get("group")
        self.flag_stated = rules.get("flag_stated")
        self.flag_ifs = [parse_flag_if(v) for k, v in sorted(rules.items())
                         if k.startswith("flag_if:")]
        if (self.tests or any(h[0].startswith(("side_", "page_", "within",
                                               "record_sides"))
                              for _n, h in self.specs)) and not self.sides:
            raise EventError(f"{where}: a column or a test of an end, and no "
                             f"rule sides")

    # ------------------------------------------------------------ cells
    def col(self, name):
        if name not in self.columns:
            raise EventError(f"{self.where}: the source has no column {name}")
        return self.columns[name]

    def cell(self, name, row):
        return self.col(name)[row]

    def stated(self, cell):
        return cell not in self.words

    def number(self, cell):
        return table_view.to_number(cell)

    # ------------------------------------------------------------ rows
    def key_of(self, row):
        for columns in self.key:
            cells = [self.cell(c, row) for c in columns]
            if len(columns) > 1 or self.stated(cells[0]):
                return "|".join(cells), "|".join(columns)
        raise EventError(f"{self.where}: row {row + 1} of the source states no "
                         f"id ({self.rules['key']})")

    def grouped(self):
        """[(key, key column, [rows in lead order])] in the order the keys
        are first met."""
        found, order = {}, []
        for row in range(self.n):
            key, by = self.key_of(row)
            if key not in found:
                found[key] = (by, [])
                order.append(key)
            elif found[key][0] != by:
                raise EventError(f"{self.where}: the id {key!r} is given by "
                                 f"{found[key][0]} and by {by}")
            found[key][1].append(row)
        ranks = []
        for s in self.lead:
            cells = self.col(s["column"])
            ranks.append((cells, table_view.ranks(cells, self.words,
                                                  s["dir"] == "desc")))
        out = []
        for key in order:
            by, rows = found[key]
            rows.sort(key=lambda r: tuple(rank[cells[r]] for cells, rank in ranks) + (r,))
            out.append((key, by, rows))
        return out

    # ------------------------------------------------------------ ends
    def first_end(self, rows):
        """(the record that decides, which of its ends is the first end of
        the row, the test that decided)."""
        lead = rows[0]
        for test in self.tests:
            if test[0] == "names":
                for r in rows:
                    first = self.cell(test[1], r).split(",")[0].strip()
                    if first in ENDS:
                        return r, first, "names"
            elif test[0] == "unlike":
                unlike = [self.cell(sided(test[1], e), lead) not in test[2]
                          for e in ENDS]
                if unlike[0] != unlike[1]:
                    return lead, "a" if unlike[0] else "b", "unlike"
            elif test[0] == "first":
                for pattern in test[1]:
                    a = self.cell(sided(pattern, "a"), lead)
                    b = self.cell(sided(pattern, "b"), lead)
                    na, nb = self.number(a), self.number(b)
                    if na is not None and nb is not None:
                        order = (na > nb) - (na < nb)
                    else:
                        order = table_view.natural_compare(a, b) if a != b else 0
                    if order:
                        return lead, "a" if order < 0 else "b", "first"
        return lead, "a", "none"

    def ends_of(self, rows):
        """({row: which of its ends is the first end of the row}, whether
        the two ends lie on one chromosome, the record that decided)."""
        if not self.sides:
            return {r: "a" for r in rows}, True, rows[0]
        ref, end, _test = self.first_end(rows)
        place = {e: self.col(sided(self.sides, e)) for e in ENDS}
        other = "b" if end == "a" else "a"
        first, second = place[end][ref], place[other][ref]
        if first == second:
            for r in rows:
                if place["a"][r] != first or place["b"][r] != first:
                    raise EventError(
                        f"{self.where}: rows {ref + 1} and {r + 1} of the source "
                        f"have one id and do not lie on the same chromosomes")
            return {r: end for r in rows}, True, ref
        ends = {}
        for r in rows:
            if place["a"][r] == first and place["b"][r] == second:
                ends[r] = "a"
            elif place["b"][r] == first and place["a"][r] == second:
                ends[r] = "b"
            else:
                raise EventError(
                    f"{self.where}: rows {ref + 1} and {r + 1} of the source "
                    f"have one id and do not lie on the same chromosomes")
        return ends, False, ref

    # ------------------------------------------------------------ flags
    def flags_of(self, row):
        reasons = []
        if self.flag_stated:
            cell = self.cell(self.flag_stated, row)
            if self.stated(cell):
                reasons.append(cell)
        for column, filt, reason in self.flag_ifs:
            if table_view.passes(filt, self.cell(column, row)):
                reasons.append(reason)
        return reasons

    # ------------------------------------------------------------ the table
    def derive(self):
        """(names, {name: [cells]}) of the new table."""
        events = self.grouped()
        names = [name for name, _how in self.specs]
        if len(set(names)) != len(names):
            raise EventError(f"{self.where}: a column is made twice")
        out = {name: [] for name in names}
        groups = []
        for key, by, rows in events:
            ends, one_chromosome, ref = self.ends_of(rows)
            group = self.group_of(rows, ref)
            groups.append(group)
            flagged = [(r, self.flags_of(r)) for r in rows]
            made = {}
            for name, (how, arg) in self.specs:
                self.making = name
                cell = self.make(how, arg, key, by, rows, ends, one_chromosome,
                                 group, flagged, made)
                cell = self.nothing if cell is None or cell == "" else str(cell)
                made[name] = cell
                out[name].append(cell)
        sizes = {}
        for group in groups:
            if group is not None:
                sizes[group] = sizes.get(group, 0) + 1
        for name, (how, _arg) in self.specs:
            if how == "group_size":
                out[name] = [str(sizes[g]) if g is not None else NOT_APPLICABLE
                             for g in groups]
        return names, out

    def group_of(self, rows, ref):
        if not self.group:
            return None
        for r in [ref] + [x for x in rows if x != ref]:
            first = self.cell(self.group, r).split(",")[0].strip()
            if self.stated(first):
                return first
        return None

    def side_letter(self, which, ends, row):
        """The end of a record that is the first (a) or second (b) end of
        the row."""
        first = ends[row]
        return first if which == "a" else ("b" if first == "a" else "a")

    def page_record(self, which, pattern, rows, ends):
        for r in rows:
            cell = self.cell(sided(pattern, self.side_letter(which, ends, r)), r)
            if self.stated(cell) and cell != self.no_page:
                return r
        return None

    def numbers(self, cells):
        """[(number, cell)] of the cells that hold a number."""
        return [(n, c) for n, c in ((self.number(c), c) for c in cells)
                if n is not None]

    def called(self, arg, rows, ends, one_chromosome):
        """The name of a row: its name in the dictionary, else its ends and
        the kind of change."""
        parts = [p.strip() for p in arg.split(";")]
        if len(parts) != 5 or not all(parts):
            raise EventError(f"{self.where}: called is COLUMN; NAME_PATTERN; BAND_PATTERN; "
                             f"KIND_COLUMN; KIND=WORD, ...: {arg!r}")
        column, name, band, kind, words = parts
        for r in rows:
            if self.stated(self.cell(column, r)):
                return self.cell(column, r)
        lead, found = rows[0], []
        for which in ENDS:
            letter = self.side_letter(which, ends, lead)
            cells = [self.cell(sided(p, letter), lead) for p in (name, band)]
            found.append(next(([t.strip() for t in c.split(",")] for c in cells if self.stated(c)), []))
        word = dict(tuple(x.strip() for x in w.split("=", 1)) for w in words.split(",") if "=" in w) \
            .get(self.cell(kind, lead), self.cell(kind, lead))
        first, second = found
        if set(first) <= set(second) or set(second) <= set(first) or one_chromosome:
            shown = ", ".join(dict.fromkeys(first + second))
        else:
            shown = f"{', '.join(first)} / {', '.join(second)}"
        return f"{shown} {word}".strip()

    def make(self, how, arg, key, by, rows, ends, one_chromosome, group,
             flagged, made):
        lead = rows[0]
        if how == "key":
            return key
        if how == "key_column":
            return by
        if how == "count":
            return len(rows)
        if how == "rows":
            return ",".join(str(r) for r in rows)
        if how == "record_sides":
            return ",".join(ends[r] for r in rows)
        if how == "lead":
            return self.cell(arg, lead)
        if how == "stated_if_there":
            return self.make("stated", arg, key, by, rows, ends, one_chromosome, group, flagged, made) if arg in self.columns else None
        if how == "stated":
            return next((c for c in (self.cell(arg, r) for r in rows)
                         if self.stated(c)), None)
        if how == "named":
            if not self.name:
                raise EventError(f"{self.where}: a column made with named, and "
                                 f"no rule name")
            for r in rows:
                if self.stated(self.cell(self.name, r)):
                    return self.cell(arg, r)
            return None
        if how == "all_are":
            said, semicolon, other = (p.strip() for p in arg.partition(";"))
            condition, arrow, word = (p.strip() for p in said.partition("=>"))
            tests = [tuple(p.strip() for p in one.partition("=")) for one in condition.split(" and ")]
            if not all((semicolon, other, arrow, word)) or not all(all(test) for test in tests):
                raise EventError(f"{self.where}: all_are is COLUMN = VALUE [and COLUMN = VALUE ...] => WORD ; HOW: {arg!r}")
            if all(column in self.columns and all(self.cell(column, r) == value for r in rows) for column, _equals, value in tests):
                return word
            return self.make(*parse_how(other), key, by, rows, ends, one_chromosome, group, flagged, made)
        if how == "named_or_lesion":
            column, _bar, lesion = (p.strip() for p in arg.partition("|"))
            said = self.make("named", column, key, by, rows, ends, one_chromosome, group, flagged, made)
            if said is not None and self.stated(said):
                return said
            labels = (self.cell(lesion, r).partition(" (")[0].strip() for r in rows)
            return next((self.lesions[label] for label in labels if label in self.lesions), None)
        if how == "called":
            return self.called(arg, rows, ends, one_chromosome)
        if how in ("first_of", "first_of_name"):
            for column in (c.strip() for c in arg.split("|")):
                if self.stated(self.cell(column, lead)):
                    return self.cell(column, lead) if how == "first_of" else column
            return None
        if how in ("max", "min"):
            found = self.numbers(self.cell(arg, r) for r in rows)
            if not found:
                return None
            pick = max if how == "max" else min
            return pick(found, key=lambda pair: pair[0])[1]
        if how == "at_max":
            column, _space, of = arg.partition(" ")
            if not of.strip():
                raise EventError(f"{self.where}: at_max is COLUMN OF: {arg!r}")
            held = [(self.number(self.cell(of.strip(), r)), r) for r in rows]
            held = [(value, r) for value, r in held if value is not None]
            return self.cell(column, max(held, key=lambda pair: pair[0])[1]) if held else None
        if how == "any":
            column, equals, value = arg.partition("=")
            if not equals:
                raise EventError(f"{self.where}: any is COLUMN = VALUE: {arg!r}")
            return "yes" if any(self.cell(column.strip(), r) == value.strip()
                                for r in rows) else "no"
        if how == "distinct":
            return len({c for c in (self.cell(arg, r) for r in rows)
                        if self.stated(c)})
        if how in ("union", "union_count"):
            seen = []
            for r in rows:
                for token in self.cell(arg, r).split(","):
                    token = token.strip()
                    if self.stated(token) and token not in seen:
                        seen.append(token)
            if how == "union_count":
                return len(seen)
            return ", ".join(seen) or None
        if how in ("values", "values_where"):
            among = rows
            column = arg
            if how == "values_where":
                column, bar, condition = arg.partition("|")
                test, equals, value = condition.partition("=")
                if not bar or not equals:
                    raise EventError(f"{self.where}: values_where is "
                                     f"COLUMN | COLUMN = VALUE: {arg!r}")
                column = column.strip()
                meeting = [r for r in rows
                           if self.cell(test.strip(), r) == value.strip()]
                among = meeting or rows
            seen = list(dict.fromkeys(c for c in (self.cell(column, r) for r in among)
                                      if self.stated(c)))
            return " | ".join(seen) or None
        if how in ("side_a", "side_b"):
            return self.cell(sided(arg, self.side_letter(how[-1], ends, lead)), lead)
        if how in ("side_a_min", "side_a_max", "side_b_min", "side_b_max"):
            which, pick = how[5], (min if how.endswith("min") else max)
            found = self.numbers(
                self.cell(sided(arg, self.side_letter(which, ends, r)), r)
                for r in rows)
            return pick(found, key=lambda pair: pair[0])[1] if found else None
        if how in ("page_a", "page_b"):
            r = self.page_record(how[-1], arg, rows, ends)
            if r is None:
                return self.no_page
            return self.cell(sided(arg, self.side_letter(how[-1], ends, r)), r)
        if how in ("page_a_at", "page_b_at"):
            which = how[5]
            page, _, at = arg.partition(" ")
            if not at.strip():
                raise EventError(f"{self.where}: {how} is PAGE_PATTERN "
                                 f"COLUMN_PATTERN: {arg!r}")
            r = self.page_record(which, page, rows, ends)
            r = lead if r is None else r
            return self.cell(sided(at.strip(), self.side_letter(which, ends, r)), r)
        if how == "within":
            return self.cell(arg, lead) if one_chromosome else NOT_APPLICABLE
        if how == "group":
            return group if group is not None else NOT_APPLICABLE
        if how == "group_size":
            return NOT_APPLICABLE              # filled when every row is known
        if how == "flag":
            return "yes" if any(reasons for _r, reasons in flagged) else "no"
        if how == "flag_reason":
            with_flag = [reasons for _r, reasons in flagged if reasons]
            if not with_flag:
                return NONE
            seen = list(dict.fromkeys(x for reasons in with_flag for x in reasons))
            return (f"{'; '.join(seen)} ({len(with_flag)} of {len(rows)} "
                    f"record{'' if len(rows) == 1 else 's'})")
        if how == "best":
            ranked = self.styles.get(self.making) or {}
            cells = [c for c in (self.cell(arg, r) for r in rows) if self.stated(c)]
            listed = [c for c in cells if c in ranked]
            if listed:
                return min(listed, key=lambda c: ranked[c]["rank"])
            return cells[0] if cells else None
        if how == "rank":
            if arg not in made:
                raise EventError(f"{self.where}: rank {arg}: no column {arg} "
                                 f"before it")
            style = (self.styles.get(arg) or {}).get(made[arg])
            if style is not None:
                return style["rank"]
            if made[arg] in self.words or made[arg] == self.nothing:
                return None
            return 1 + max((s["rank"] for s in (self.styles.get(arg) or {}).values()),
                           default=0)
        raise EventError(f"{self.where}: no way {how!r} to make a column")


def derive(columns, rows, rules, specs, styles=None, words=(),
           no_page="no page built", where="the table", lesions=None):
    """(names, {name: [cells]}): the table made from `columns` by the rules."""
    return Deriver(columns, rows, rules, specs, styles, words, no_page,
                   where, lesions).derive()


def group_order(rows, groups):
    """The rows in the order a table with group headings shows them: the
    rows as they are sorted, and the rows of one group drawn together at
    the place of the first of them. `groups` gives the group of each row,
    or None. Returns [(group or None, [rows])]. The page does the same in
    report_engine.js (groupOrder)."""
    out, at = [], {}
    for row in rows:
        group = groups[row]
        if group is None:
            out.append((None, [row]))
        elif group in at:
            out[at[group]][1].append(row)
        else:
            at[group] = len(out)
            out.append((group, [row]))
    return out


def compare_cells(a, b):
    """For tests: the order `first` puts two cells in."""
    na, nb = table_view.to_number(a), table_view.to_number(b)
    if na is not None and nb is not None:
        return (na > nb) - (na < nb)
    return table_view.natural_compare(a, b) if a != b else 0


natural_key = functools.cmp_to_key(compare_cells)
