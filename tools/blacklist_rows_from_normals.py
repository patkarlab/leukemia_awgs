#!/usr/bin/env python3
"""
blacklist_rows_from_normals.py

Builds blacklist rows of the small-variant filter from the variant tables of
normal samples of one assay. A port of tools/build_variant_pon_blacklist.py
of the targeted pipeline (patkarlab/nf-core-tspipe, commit 1199a60).

NOT RUN ON THIS ASSAY YET. The laboratory decides when this assay has enough
normal samples (26 Dec 2026); until then the tool is ported and tested on
constructed tables only, and the blacklist holds the rows taken over from
the targeted pipeline, each marked with the assay it was derived from.

What it does, as the targeted pipeline's builder:
  - reads the table of every variant of each normal sample (rows without a
    caller count are left out; an allele counts once per sample);
  - looks at an allele that at least the listed share of the normal samples
    carry, never fewer than two;
  - never blacklists a hotspot residue: what the rules would have caught
    there is written to the cohort table for a human look;
  - writes a row with one of four reasons:
      ubiquitous              in at least the listed share of the normals,
                              at a median fraction at or above the low
                              limit, or with enough caller-supported calls
      ubiquitous, one caller  at low fraction in at least the higher listed
                              share of the normals, single-caller calls
      recurrent, low fraction median fraction below the low limit, with
                              enough caller-supported calls
      local polymorphism      median fraction at or above the germline limit
    An allele without a coding term is blacklisted only through the low
    fraction reasons. Everything else is written to the cohort table with
    what became of it, and not blacklisted.
  - replaces, in the blacklist, the rows it wrote before for this assay
    (the same assay and one of its four reasons), and touches no other row.

Every threshold and reason is a row of the rules table (rule
blacklist_from_normals). The coding terms are the reportable terms of the
filter (rule reportable_consequence); the targeted pipeline's builder has a
list of its own that lacks one of them (transcript_ablation).

No name of a sample and no path is written anywhere: the evidence of a row
is a count of samples and three allele fractions.

Usage
-----
    blacklist_rows_from_normals.py --table T [--table T ...] \\
        --assay "name of the assay" --rules R --hotspots H \\
        --blacklist assets/small_variant_blacklist.tsv --out O \\
        [--report cohort.tsv] [--date YYYY-MM-DD] [--dry-run]
"""

import argparse
import gzip
import os
import statistics
import sys
import tempfile
from datetime import date
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY / "bin"))
from small_variant_assets import AssetError, Hotspots, Rules  # noqa: E402
from small_variant_blacklist import COLUMNS, EXACT, Blacklist  # noqa: E402

READS = ("Chr", "Start", "Ref", "Alt", "Gene", "Consequence", "HGVSp",
         "VariantCaller_Count", "VAF_pct")
RULE = "blacklist_from_normals"
REASON_KEYS = ("reason_ubiquitous", "reason_ubiquitous_single_caller",
               "reason_low_fraction", "reason_polymorphism")
HEAD = "# "
NOTE = "# rows of the assay '%s': "
# What became of an allele that is not blacklisted (cohort table).
BELOW = "BELOW_MIN_SHARE"
HOTSPOT = "HOTSPOT_EXEMPT"
NONCODING = "NONCODING_POLYMORPHISM"
SINGLE = "LOW_FRACTION_SINGLE_CALLER"
MID = "MID_BAND"


class BuildError(Exception):
    pass


def read_normal(path, rules, loci):
    """Add the alleles of one normal sample's table to the loci."""
    opener = gzip.open if str(path).endswith(".gz") else open
    seen, names = set(), None
    with opener(path, "rt") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if names is None:
                if line.startswith(HEAD):
                    continue
                names = line.split("\t")
                absent = [name for name in READS if name not in names]
                if absent:
                    raise BuildError("a table has no column %s" % ", ".join(absent))
                at = {name: names.index(name) for name in READS}
                continue
            cells = line.split("\t")
            row = {name: cells[place] for name, place in at.items()}
            if rules.is_missing(row["VariantCaller_Count"]):
                continue
            key = (row["Chr"], row["Start"], row["Ref"], row["Alt"])
            if key in seen:
                continue
            seen.add(key)
            fraction = rules.number_of(row["VAF_pct"])
            if fraction is None:
                continue
            callers = rules.number_of(row["VariantCaller_Count"])
            entry = loci.setdefault(key, {"fractions": [], "callers": [],
                                          "gene": row["Gene"],
                                          "consequence": row["Consequence"],
                                          "hgvsp": row["HGVSp"]})
            entry["fractions"].append(fraction)
            entry["callers"].append(0 if callers is None else int(callers))
    if names is None:
        raise BuildError("a table has no header line")


def decide(loci, normals, rules, hotspots):
    """(rows to blacklist, alleles not blacklisted), each a dict; the second
    with what became of it."""
    share_min = rules.number(RULE, "share_of_normals_min")
    low_below = rules.number(RULE, "low_fraction_below_pct")
    germline_from = rules.number(RULE, "germline_fraction_from_pct")
    callers_min = rules.integer(RULE, "callers_min")
    ubiquitous = rules.number(RULE, "ubiquitous_share")
    ubiquitous_single = rules.number(RULE, "ubiquitous_single_caller_share")
    coding_terms = set(rules.values("reportable_consequence", "term"))
    least = max(2, int(round(share_min * normals + 0.4999)))
    rows, others = [], []
    for key, entry in loci.items():
        carried = len(entry["fractions"])
        if carried < 2:
            continue
        median = statistics.median(entry["fractions"])
        record = {"chrom": key[0], "position": key[1], "ref": key[2], "alt": key[3],
                  "gene": entry["gene"], "hgvsp": entry["hgvsp"],
                  "consequence": entry["consequence"], "normals": carried,
                  "median": median, "low": min(entry["fractions"]),
                  "high": max(entry["fractions"])}
        supported = sum(1 for count in entry["callers"] if count >= callers_min)
        terms = {term.strip() for term in entry["consequence"].lower().split("&")}
        coding = bool(terms & coding_terms)

        def other(what):
            record["became"] = what
            others.append(record)

        if carried < least:
            other(BELOW)
        elif hotspots.at_hotspot(entry["gene"], entry["hgvsp"]):
            other(HOTSPOT)
        elif not coding and median >= low_below:
            other(NONCODING)
        elif carried >= ubiquitous * normals and (median >= low_below or supported >= least):
            record["reason"] = rules.value(RULE, "reason_ubiquitous")
            rows.append(record)
        elif median < low_below:
            if supported >= least:
                record["reason"] = rules.value(RULE, "reason_low_fraction")
                rows.append(record)
            elif carried >= ubiquitous_single * normals:
                record["reason"] = rules.value(RULE, "reason_ubiquitous_single_caller")
                rows.append(record)
            else:
                other(SINGLE)
        elif median >= germline_from:
            record["reason"] = rules.value(RULE, "reason_polymorphism")
            rows.append(record)
        else:
            other(MID)
    rows.sort(key=lambda r: (r["reason"], r["chrom"], int(r["position"]), r["ref"], r["alt"]))
    others.sort(key=lambda r: (r["became"], -r["normals"], r["chrom"], int(r["position"]),
                               r["ref"], r["alt"]))
    return rows, others, least


def blacklist_lines(rows, normals, rules, day, assay):
    lines = []
    for row in rows:
        what = row["hgvsp"] if not rules.is_missing(row["hgvsp"]) \
            else row["consequence"].split("&")[0]
        evidence = "%d/%d normals, VAF median %.1f%% (%.1f-%.1f); %s" % (
            row["normals"], normals, row["median"], row["low"], row["high"], what)
        gene = "." if rules.is_missing(row["gene"]) else row["gene"]
        cells = [row["chrom"], row["position"], row["position"], EXACT, row["position"],
                 row["ref"], row["alt"], gene, row["reason"], evidence, day, assay]
        if any("\t" in cell or not cell for cell in cells):
            raise BuildError("a cell of a new row is empty or holds a tab")
        lines.append("\t".join(cells))
    return lines


def rebuilt_table(blacklist, lines, normals, least, rules, day, assay):
    """The text of the blacklist with this assay's builder rows replaced."""
    reasons = {rules.value(RULE, key) for key in REASON_KEYS}
    note = NOTE % assay
    kept = []
    for line in Path(blacklist).read_text().rstrip("\n").split("\n"):
        if line.startswith(note):
            continue
        cells = line.split("\t")
        if not line.startswith("#") and len(cells) == len(COLUMNS) \
                and cells[-1] == assay and cells[8] in reasons:
            continue
        kept.append(line)
    kept.append("%srebuilt %s from %d normal samples by tools/blacklist_rows_from_normals.py; "
                "an allele is looked at from %d of them" % (note, day, normals, least))
    return "\n".join(kept + lines) + "\n"


def write_report(path, rows, others):
    with open(path, "w") as out:
        out.write("key\tgene\tn_normals\tmedian_vaf\tmin_vaf\tmax_vaf\thgvsp\tconsequence\t"
                  "disposition\n")
        for row in rows + others:
            out.write("\t".join(str(cell) for cell in (
                ":".join((row["chrom"], row["position"], row["ref"], row["alt"])),
                row["gene"], row["normals"], round(row["median"], 1), round(row["low"], 1),
                round(row["high"], 1), row["hgvsp"], row["consequence"],
                row.get("reason") or row["became"])) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Blacklist rows from the variant tables of "
                                             "normal samples of one assay.")
    ap.add_argument("--table", action="append", required=True,
                    help="the table of every variant of one normal sample; once per sample")
    ap.add_argument("--assay", required=True)
    ap.add_argument("--rules", required=True)
    ap.add_argument("--hotspots", required=True)
    ap.add_argument("--blacklist", required=True)
    ap.add_argument("--out", required=True, help="the blacklist with the rows of this assay")
    ap.add_argument("--report", help="the cohort table: every allele and what became of it")
    ap.add_argument("--date", default=str(date.today()))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        hotspots = Hotspots(args.hotspots)
        assay = args.assay.strip()
        if not assay or assay == ".":
            raise BuildError("--assay names no assay")
        tables = sorted(set(args.table))
        if len(tables) < 2:
            raise BuildError("fewer than two normal samples")
        loci = {}
        for table in tables:
            read_normal(table, rules, loci)
        rows, others, least = decide(loci, len(tables), rules, hotspots)
        lines = blacklist_lines(rows, len(tables), rules, args.date, assay)
        if args.report:
            write_report(args.report, rows, others)
        counts = {}
        for row in rows:
            counts[row["reason"]] = counts.get(row["reason"], 0) + 1
        for row in others:
            counts[row["became"]] = counts.get(row["became"], 0) + 1
        said = "; ".join("%s %d" % pair for pair in sorted(counts.items())) or "no allele"
        if args.dry_run:
            print("dry run: %d normal samples, alleles looked at from %d of them; %s; "
                  "nothing written" % (len(tables), least, said))
            return 0
        text = rebuilt_table(args.blacklist, lines, len(tables), least, rules, args.date, assay)
        folder = os.path.dirname(os.path.abspath(args.out))
        with tempfile.NamedTemporaryFile("w", dir=folder, delete=False, suffix=".tmp") as handle:
            handle.write(text)
            name = handle.name
        try:
            Blacklist(name)
        except AssetError:
            os.unlink(name)
            raise
        os.replace(name, args.out)
    except (BuildError, AssetError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    print("%d normal samples, alleles looked at from %d of them; %s; %d row(s) of this "
          "assay written to %s" % (len(tables), least, said, len(lines), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
