#!/usr/bin/env python3
"""
sample_sex.py

The sex of one sample and where it was read from: the sample sheet where it
gives one, otherwise depth. One line, for the steps whose reading of the X
chromosome depends on it.

Depth is the 'samtools idxstats' table of an alignment: mapped reads per base
of the X and of the Y chromosome, each divided by the same figure over the
autosomes. The rules table names the chromosomes and holds the thresholds:

  male            Y to autosome at or above male_min_y_to_autosome
  female          Y to autosome at or below female_max_y_to_autosome and
                  X to autosome at or above female_min_x_to_autosome
  not determined  anything else, or fewer mapped autosomal reads than
                  min_autosomal_reads

The reading from depth is always written, also when the sample sheet gives
the sex, so that a disagreement between the two can be seen; the sheet is
followed. Depth reads the tumour: a gain or loss of a sex chromosome in the
tumour cells changes the figures, and the statement says so.

Columns
  sex                 male, female or not determined
  sex_source          sample sheet, or depth
  x_copies            1 (male), 2 (female) or not determined
  y_copies            1 (male), 0 (female) or not determined
  x_chromosome, y_chromosome
                      their names, from the rules table
  x_two_copy_regions_<reference>, y_masked_regions_<reference>
                      for every reference the rules table names: the regions
                      of X whose reads show two copies in either sex in an
                      alignment to that reference, and the part of Y that is
                      masked in it and holds no read; a dot where there is
                      none. bin/sex_table.py reads them.
  sex_from_depth, x_to_autosome, y_to_autosome, autosomal_reads, measured_on
  statement           one sentence for the reader

The copies are those of the sex that is followed. They say nothing about a
gain or loss of a sex chromosome in the tumour cells.

No sample, gene, coordinate or reference is named in this script.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

__version__ = "0.2.0"
FIRST = ["sample", "sex", "sex_source", "x_copies", "y_copies", "x_chromosome", "y_chromosome"]
LAST = ["sex_from_depth", "x_to_autosome", "y_to_autosome", "autosomal_reads", "measured_on", "statement"]
X_REGIONS, Y_REGIONS = "x_two_copy_regions_", "y_masked_regions_"
NOT = "not determined"
NEED = ("x_chromosome", "y_chromosome", "autosomes", "male_min_y_to_autosome", "female_max_y_to_autosome",
        "female_min_x_to_autosome", "min_autosomal_reads")


class SexError(Exception):
    pass


def read_rules(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    if not rows or rows[0][:2] != ["key", "value"]:
        raise SexError(f"{path}: header 'key<TAB>value' expected")
    rules = {r[0]: (r[1] if len(r) > 1 else "") for r in rows[1:]}
    for k in NEED:
        if k not in rules:
            raise SexError(f"{path}: '{k}' missing")
    # the references the table names, in its order; each needs both rows
    references = [k[len(X_REGIONS):] for k in rules if k.startswith(X_REGIONS)]
    if not references or not all(references):
        raise SexError(f"{path}: no row '{X_REGIONS}<reference>'")
    for k in rules:
        if k.startswith(Y_REGIONS) and k[len(Y_REGIONS):] not in references:
            raise SexError(f"{path}: '{k}' without '{X_REGIONS}{k[len(Y_REGIONS):]}'")
    for ref in references:
        if Y_REGIONS + ref not in rules:
            raise SexError(f"{path}: '{Y_REGIONS}{ref}' missing (a dot where that reference masks nothing)")
        for key, chrom in ((X_REGIONS + ref, rules["x_chromosome"]), (Y_REGIONS + ref, rules["y_chromosome"])):
            for item in rules[key].split(","):
                item = item.strip()
                if item in ("", "."):
                    continue
                name, _, span = item.partition(":")
                first, _, last = span.partition("-")
                if not (first.isdigit() and last.isdigit() and 1 <= int(first) <= int(last)):
                    raise SexError(f"{path}: {key}: '{item}' is not chromosome:first-last")
                if name != chrom:
                    raise SexError(f"{path}: {key}: '{item}' does not lie on {chrom}")
    rules["references"] = references
    return rules


def densities(path, rules):
    """(X to autosome, Y to autosome, mapped autosomal reads); a ratio is None when it cannot be formed."""
    length, reads = {}, {}
    for ln in open(path):
        c = ln.rstrip("\n").split("\t")
        if len(c) >= 3 and c[1].isdigit() and c[2].isdigit():
            length[c[0]], reads[c[0]] = int(c[1]), int(c[2])
    autosomes = [a for a in rules["autosomes"].split(",") if a]
    missing = [a for a in autosomes + [rules["x_chromosome"]] if a not in length]
    if missing:
        raise SexError(f"{path}: no line for {', '.join(missing[:5])}; the chromosome names of the rules table "
                       f"are not those of the alignment")
    a_reads, a_len = sum(reads[a] for a in autosomes), sum(length[a] for a in autosomes)
    if not a_reads or not a_len:
        return None, None, a_reads
    a = a_reads / a_len

    def ratio(name):
        return (reads[name] / length[name]) / a if length.get(name) else None
    # an alignment without a Y chromosome has no reads on it
    y = ratio(rules["y_chromosome"]) if rules["y_chromosome"] in length else 0.0
    return ratio(rules["x_chromosome"]), y, a_reads


def from_depth(x, y, n, rules):
    """(reading, why)."""
    floor = int(rules["min_autosomal_reads"])
    male, f_y, f_x = (float(rules[k]) for k in ("male_min_y_to_autosome", "female_max_y_to_autosome",
                                                "female_min_x_to_autosome"))
    if x is None or y is None or n < floor:
        return NOT, f"{n} mapped autosomal reads, fewer than {floor}"
    said = f"Y to autosome {y:.3f}, X to autosome {x:.3f}"
    if y >= male:
        return "male", f"{said}; male at a Y figure of {male:g} or more"
    if y <= f_y and x >= f_x:
        return "female", f"{said}; female at a Y figure of {f_y:g} or less with an X figure of {f_x:g} or more"
    return NOT, (f"{said}; neither the male pattern (Y {male:g} or more) nor the female one (Y {f_y:g} or less "
                 f"with X {f_x:g} or more)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--sheet-sex", default="", help="male or female as the sample sheet gives it; empty when it gives none")
    ap.add_argument("--idxstats", required=True, type=Path, help="'samtools idxstats' table of the alignment")
    ap.add_argument("--measured-on", required=True, help="the alignment, in words, for the table")
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        sheet = args.sheet_sex.strip().lower()
        if sheet not in ("", "male", "female"):
            raise SexError(f"--sheet-sex '{args.sheet_sex}': male, female or empty")
        rules = read_rules(args.rules_table)
        x, y, n = densities(args.idxstats, rules)
        depth, why = from_depth(x, y, n, rules)
        limit = ("Depth reads the tumour: a gain or loss of a sex chromosome in the tumour cells changes these "
                 "figures.")
        if sheet:
            sex, source = sheet, "sample sheet"
            if depth == sheet:
                statement = f"{sheet} by the sample sheet; depth agrees ({why})."
            elif depth == NOT:
                statement = f"{sheet} by the sample sheet; depth does not decide ({why}). {limit}"
            else:
                statement = (f"{sheet} by the sample sheet, which is followed; depth reads {depth} ({why}): "
                             f"the two disagree. {limit}")
        else:
            sex, source = depth, "depth"
            if depth == NOT:
                statement = (f"not determined: the sample sheet gives no sex and depth does not decide ({why}). "
                             f"A male sample whose cells lost the Y chromosome and a female sample whose cells "
                             f"lost one X read like this. The X chromosome is read as present twice.")
            else:
                statement = f"{depth} from depth ({why}); the sample sheet gives no sex. {limit}"
        row = {"sample": args.sample, "sex": sex, "sex_source": source,
               "x_copies": {"male": "1", "female": "2"}.get(sex, NOT),
               "y_copies": {"male": "1", "female": "0"}.get(sex, NOT),
               "x_chromosome": rules["x_chromosome"], "y_chromosome": rules["y_chromosome"],
               "sex_from_depth": depth,
               "x_to_autosome": NOT if x is None else f"{x:.3f}", "y_to_autosome": NOT if y is None else f"{y:.3f}",
               "autosomal_reads": str(n), "measured_on": args.measured_on, "statement": statement}
        columns = list(FIRST)
        for ref in rules["references"]:
            for key in (X_REGIONS + ref, Y_REGIONS + ref):
                row[key] = rules[key].strip() or "."
                columns.append(key)
        columns += LAST
        with open(args.out, "w", newline="") as out:
            out.write(f"# sample_sex.py {__version__}; the sample sheet is followed where it gives the sex, "
                      f"otherwise depth; thresholds: {args.rules_table.name}\n")
            w = csv.DictWriter(out, fieldnames=columns, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerow(row)
    except SexError as exc:
        sys.stderr.write(f"sample_sex: {exc}\n")
        return 1
    sys.stderr.write(f"sample_sex: {args.sample}: {sex} ({source})\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
