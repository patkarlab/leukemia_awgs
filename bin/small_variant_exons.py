#!/usr/bin/env python3
"""
small_variant_exons.py

Chooses the rows of the table of every small-variant row that the report
carries: those in an exon or close to one, and those another source says
something of. The table of every row is only read. It stays as it is, is
published as before, and holds every row this table leaves out.

This step changes no call, no filter, no label and no cell. It writes the rows
it keeps with the same columns and one more, kept_because, which names each
rule that holds:

  exon         a base of the row lies in an interval of the table of exons
               (bin/derive_exon_intervals.py), or within the margin of the edge
               of one, the margin included
  exon by VEP  VEP describes the row, on any transcript it reports, as in an
               exon, or in an intron at most the margin away from one. VEP
               reads transcripts the table of exons does not hold
  consequence  VEP gives it, on any transcript it reports, a term whose impact
               is not the lowest, a term with the splice word, or a term that
               the table of impacts does not list
  ClinVar      ClinVar classifies it with one of the words of the rules, or
               gives it one of their tiers of clinical impact
  hotspot      a row of the hotspot table: the residue, read as the filter
               reads it, on any transcript; or the coding description itself,
               where a row of the table holds one
  pass         its Filter begins with the label of a row that passes
  not judged   its chromosome is not in the table of exons, or VEP says
               nothing of it

A row stays when one of them holds. The gene need not be a gene of the panel.

Which bases a row has: every base from Start to End; for a row that inserts
bases the base after it too, since the new bases stand between the two.

The margin, the words and the terms are rows of the rules table (report_rows).
The step stops when a row that is left out has a protein change, an impact that
is not the lowest, or a Filter that begins with the label of a row that passes,
and when the rows that came in are not those kept and those left out.

The table of counts gives, for every Filter value and for all rows, the rows
that came in, those kept, those left out and the margin.

  small_variant_exons.py --all-rows TABLE.tsv.gz --exons EXONS.tsv.gz \\
      --impacts IMPACTS.tsv --hotspots HOTSPOTS.tsv --rules RULES.tsv \\
      --out KEPT.tsv --out-counts COUNTS.tsv
"""

import argparse
import gzip
import re
import sys
from bisect import bisect_left
from pathlib import Path

from small_variant_assets import AssetError, Hotspots, Rules, read_table

__version__ = "0.1.0"

HEAD = "# "
RULE = "report_rows"
COLUMN = "kept_because"
CHROM, FIRST, LAST, REF, ALT = "Chr", "Start", "End", "Ref", "Alt"
GENE, FILTER, IMPACT, CONSEQUENCE = "Gene", "Filter", "IMPACT", "Consequence"
TRANSCRIPTS = "VEP_Transcripts"
CODING = ("HGVSc", "CAVA_HGVSc")
PROTEIN = ("HGVSp", "CAVA_HGVSp")
READS = (CHROM, FIRST, LAST, REF, ALT, GENE, FILTER, IMPACT, CONSEQUENCE, TRANSCRIPTS) + CODING + PROTEIN
# A cell of VEP_Transcripts: one entry per transcript, its parts in this order.
ENTRY, PART = ";", "|"
TERMS_AT, CODING_AT, PROTEIN_AT, PARTS = 2, 3, 4, 6
# The distance to the exon in a description: c.12+5, c.13-5, n.12_12+5.
OFFSET = re.compile(r"(?<=\d)[+-](\d+)")
BASES = re.compile(r"[ACGTN]+\Z", re.I)
# The rules of a row, in the order in which kept_because names them.
BECAUSE = ("exon", "exon_vep", "consequence", "clinvar", "hotspot", "pass", "not_judged")


class ExonsError(Exception):
    pass


def opened(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


class Exons:
    """The table of exons: per chromosome the first and the last bases, in order."""

    def __init__(self, path):
        self.first, self.last, self.notes, self.read = {}, {}, [], 0
        header = None
        with opened(path) as handle:
            for number, raw in enumerate(handle, start=1):
                line = raw.rstrip("\n")
                if line.startswith("#"):
                    self.notes.append(line.lstrip("# "))
                    continue
                cells = line.split("\t")
                if header is None:
                    header = cells
                    if header != ["chrom", "start", "end"]:
                        raise ExonsError("%s: the columns are not chrom, start, end" % path)
                    continue
                try:
                    chrom, start, end = cells[0], int(cells[1]) + 1, int(cells[2])
                except (IndexError, ValueError):
                    raise ExonsError("%s line %d: no interval" % (path, number))
                before = self.last.setdefault(chrom, [])
                if start > end or (before and start <= before[-1]):
                    raise ExonsError("%s line %d: the intervals are not in order, each apart "
                                     "from the next" % (path, number))
                self.first.setdefault(chrom, []).append(start)
                before.append(end)
                self.read += 1
        if not self.read:
            raise ExonsError("%s holds no interval" % path)

    def source(self):
        return next((note for note in self.notes if note.startswith("annotation: ")), "source not named")

    def near(self, chrom, first, last, margin):
        """Whether an interval holds one of the bases first to last, or ends or
        begins at most `margin` bases from one."""
        at = bisect_left(self.last[chrom], first - margin)
        return at < len(self.first[chrom]) and self.first[chrom][at] <= last + margin


class Chooser:
    """What the step knows, and the rules that hold for a row."""

    def __init__(self, rules, exons, impacts, hotspots, names):
        self.exons, self.impacts, self.hotspots = exons, impacts, hotspots
        self.missing = rules.is_missing
        self.margin = rules.integer(RULE, "margin_bp")
        if self.margin < 0:
            raise ExonsError("the rule %s, margin_bp is below zero" % RULE)
        self.lowest, self.splice = rules.value("low_impact", "impact"), \
            rules.value("low_impact", "unless_consequence_contains").lower()
        self.exon_terms = set(rules.values(RULE, "exon_term"))
        self.words = [w.lower() for w in rules.values(RULE, "clinvar_contains")]
        self.tiers = [w.lower() for w in rules.values(RULE, "clinvar_tier_begins")]
        self.clinvar = [n for n in rules.values(RULE, "clinvar_column")]
        self.tier_column = rules.value(RULE, "clinvar_tier_column")
        self.passes = rules.label("pass")
        self.because = {key: rules.value(RULE, "because_" + key).format(margin=self.margin) for key in BECAUSE}
        self.joiner = rules.value(RULE, "because_joiner") + " "
        absent = [n for n in list(READS) + self.clinvar + [self.tier_column] if n not in names]
        if absent:
            raise ExonsError("the table has no column %s" % ", ".join(absent))
        unlisted = sorted(t for t in self.exon_terms if t not in impacts)
        if unlisted:
            raise ExonsError("the rule %s, exon_term names %s, no term of the table of impacts"
                             % (RULE, ", ".join(unlisted)))
        # hotspot rows that hold a description of a change and no residue
        self.described = {(row["Gene"].strip(), row["Hotspot"].strip()) for row in hotspots.not_read
                          if row["Hotspot"].strip().startswith(("c.", "n."))}

    def transcripts(self, row, where):
        """[[terms], coding description, protein description] of every transcript."""
        cell = row[TRANSCRIPTS]
        if self.missing(cell):
            return []
        out = []
        for entry in cell.split(ENTRY):
            parts = entry.split(PART)
            if len(parts) != PARTS:
                raise ExonsError("%s: an entry of %s has %d parts, not %d" % (where, TRANSCRIPTS, len(parts), PARTS))
            out.append((parts[TERMS_AT].split("&"), parts[CODING_AT], parts[PROTEIN_AT]))
        return out

    def bases(self, row, where):
        if not (row[FIRST].isdigit() and row[LAST].isdigit()):
            raise ExonsError("%s: Start or End is not a whole number" % where)
        first, last = sorted((int(row[FIRST]), int(row[LAST])))
        inserts = not BASES.match(row[ALT]) or len(row[ALT]) > len(row[REF])
        return first, last + 1 if inserts else last

    def holds(self, row, where):
        """The rules that hold for a row, in the order of BECAUSE."""
        listed = self.transcripts(row, where)
        named = [] if self.missing(row[CONSEQUENCE]) else row[CONSEQUENCE].split("&")
        terms = {t for t in named + [t for of, _c, _p in listed for t in of] if t}
        coding = [d for d in [row[n] for n in CODING if not self.missing(row[n])] + [c for _t, c, _p in listed] if d]
        protein = [d for d in [row[n] for n in PROTEIN if not self.missing(row[n])] + [p for _t, _c, p in listed] if d]
        first, last = self.bases(row, where)
        known = row[CHROM] in self.exons.first
        found = set()
        if known and self.exons.near(row[CHROM], first, last, self.margin):
            found.add("exon")
        if terms & self.exon_terms or any(int(n) <= self.margin for d in coding
                                          for n in OFFSET.findall(d.rsplit(":", 1)[-1])):
            found.add("exon_vep")
        if any(self.impacts.get(t) != self.lowest or self.splice in t.lower() for t in terms) \
                or not (self.missing(row[IMPACT]) or row[IMPACT] == self.lowest):
            found.add("consequence")
        if any(word in row[n].lower() for n in self.clinvar if not self.missing(row[n]) for word in self.words) \
                or row[self.tier_column].lower().startswith(tuple(self.tiers)):
            found.add("clinvar")
        if any(self.hotspots.at_hotspot(row[GENE], p) for p in protein) \
                or any((row[GENE].strip(), c.rsplit(":", 1)[-1]) in self.described for c in coding):
            found.add("hotspot")
        if row[FILTER].startswith(self.passes):
            found.add("pass")
        if not known or not terms:
            found.add("not_judged")
        if not found and protein:
            raise ExonsError("%s: no rule keeps the row, and it has a protein change" % where)
        return [key for key in BECAUSE if key in found]

    def words_of(self, found):
        return self.joiner.join(self.because[key] for key in found)


def impacts_of(path):
    """{term: impact} of the table of impacts."""
    _names, rows = read_table(path, need=("term", "impact"))
    out = {row["term"]: row["impact"] for row in rows}
    if len(out) != len(rows):
        raise ExonsError("%s: a term stands twice" % path)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all-rows", required=True, help="the table of every row, as it is published")
    ap.add_argument("--exons", required=True)
    ap.add_argument("--impacts", required=True)
    ap.add_argument("--hotspots", required=True)
    ap.add_argument("--rules", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--out-counts", required=True)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)
    try:
        rules, exons = Rules(args.rules), Exons(args.exons)
        impacts, hotspots = impacts_of(args.impacts), Hotspots(args.hotspots)
        labels = [label for _, label in rules.labels()]
        came, kept, held = {}, {}, {}
        with opened(args.all_rows) as handle, open(args.out, "w") as out:
            header, chooser = None, None
            for number, raw in enumerate(handle, start=1):
                line = raw.rstrip("\n")
                if header is None:
                    if line.startswith(HEAD):
                        out.write(line + "\n")
                        continue
                    header = line.split("\t")
                    chooser = Chooser(rules, exons, impacts, hotspots, header)
                    if COLUMN in header:
                        raise ExonsError("the table already has the column %s" % COLUMN)
                    out.write("%ssmall_variant_exons.py %s; the rows in an exon, within %d bases of one, or named by "
                              "another rule (%s); exons: %s; every other row stands in %s\n"
                              % (HEAD, __version__, chooser.margin, COLUMN, exons.source(), Path(args.all_rows).name))
                    out.write("\t".join(header + [COLUMN]) + "\n")
                    continue
                cells = line.split("\t")
                where = "%s: line %d" % (Path(args.all_rows).name, number)
                if len(cells) != len(header):
                    raise ExonsError("%s has %d cells, the header has %d" % (where, len(cells), len(header)))
                row = dict(zip(header, cells))
                label = row[FILTER]
                came[label] = came.get(label, 0) + 1
                found = chooser.holds(row, where)
                if found:
                    kept[label] = kept.get(label, 0) + 1
                    for key in found:
                        held[key] = held.get(key, 0) + 1
                    out.write("\t".join(cells + [chooser.words_of(found)]) + "\n")
                elif label.startswith(chooser.passes) or not (rules.is_missing(row[IMPACT]) or row[IMPACT] == chooser.lowest):
                    raise ExonsError("%s: no rule keeps the row, and its Filter is %s and its impact %s"
                                     % (where, label, row[IMPACT]))
            if header is None:
                raise ExonsError("%s has no header line" % args.all_rows)
        unknown = sorted(set(came) - set(labels))
        if unknown:
            raise ExonsError("Filter reads %s, which is no label of the rules" % ", ".join(unknown))
    except (AssetError, ExonsError, OSError, ValueError) as error:
        sys.stderr.write("small_variant_exons.py: %s\n" % error)
        return 1
    total = [sum(came.values()), sum(kept.values())]
    with open(args.out_counts, "w") as out:
        out.write("Filter\trows\tkept\tleft_out\tmargin_bp\n")
        for name, a, b in [(n, came.get(n, 0), kept.get(n, 0)) for n in labels] \
                + [(rules.value("facts", "all_rows_word"), *total)]:
            out.write("%s\t%d\t%d\t%d\t%d\n" % (name, a, b, a - b, chooser.margin))
    sys.stderr.write("small_variant_exons.py: %d rows, %d kept, %d left out; by rule: %s\n"
                     % (total[0], total[1], total[0] - total[1],
                        ", ".join("%s %d" % (key, held.get(key, 0)) for key in BECAUSE)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
