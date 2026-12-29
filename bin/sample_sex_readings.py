#!/usr/bin/env python3
"""
sample_sex_readings.py: the readings of a sample's sex that the pipeline makes, side by side.

The sex a sample is read with is that of the table of SAMPLE_SEX (bin/sample_sex.py): the
sample sheet where it gives a sex, otherwise depth on the alignment that step names. Other
steps make a reading of their own, on other reads or by another measure. This script writes
them into one table, one row per reading: its value, its limit, where both come from, what the
reading shows, the sex that fits it, and whether that is the sex followed.

It decides nothing and changes nothing: no step reads this table.

Readings
  depth of X and Y      mapped reads per base of X and of Y against the autosomes, over the
                        whole alignment. Value: the table of SAMPLE_SEX. Limits: its rules.
  reads on Y            reads in a window of Y against the autosomes. Value: the record of
                        the counting step of the copy number fit. Limits: the copy number
                        rules. The limits quoted must give the reading the record holds; a
                        rules table that does not is refused.
  two-read rate on X    sites off target that exactly two reads cover, on X outside the
                        regions present twice in either sex: the share whose two reads show
                        different alleles. One parent's X has no such site beyond the error
                        rate. Value: the two-read bin table of the allele step. Limits: the
                        copy number rules.
  on-target depth of X  median depth of the panel's bins on X outside the regions present
                        twice in either sex, against the median of the panel's autosomal
                        bins. Value: the per-bin table of the gene-level step. Limit: the
                        sex rules.

A reading whose input was not given is written "not available", with the reason; its limit is
written all the same. Every reading reads the tumour, not the person: a gain or loss of a sex
chromosome, or of one parent's X, in the tumour cells changes it.

Columns
  sample, sex_followed, sex_followed_source   the sex of the table of SAMPLE_SEX
  reading, measured_on                        what was measured, on which alignment
  value, limit                                the figures and the limits they are read by
  shows                                       what the reading shows by those limits
  fits_sex                                    male, female or not determined: one copy of X
                                              or one parent's X fits male, two fit female
  against_sex_followed                        agrees, disagrees, does not decide, or not
                                              compared (with the reason)
  reading_followed                            yes on the reading the sex followed rests on
  value_from, limit_from                      the file of the value; the rules table and its
                                              rows
No cell is empty.
"""
import argparse
import csv
import gzip
import json
import os
import statistics
import sys

import sex_table

__version__ = "0.1.0"

COLUMNS = ["sample", "sex_followed", "sex_followed_source", "reading", "measured_on", "value", "limit", "shows",
           "fits_sex", "against_sex_followed", "reading_followed", "value_from", "limit_from"]
SEXES = ("male", "female")
UNDECIDED = "not determined"
DEPTH_SOURCE = "depth"          # sex_source of the table of SAMPLE_SEX where depth decided

DEPTH = "depth of X and Y against the autosomes"
Y_READS = "reads on a window of Y against the autosomes"
TWO_READ = "two-read rate on X, off target"
ON_TARGET = "on-target depth of X against the autosomes"

DEPTH_KEYS = ("male_min_y_to_autosome", "female_max_y_to_autosome", "female_min_x_to_autosome", "min_autosomal_reads")
Y_KEYS = ("sex_male_min_y_density", "sex_female_max_y_density", "sex_y_chromosome", "sex_y_window_start",
          "sex_y_window_end", "sex_min_autosomal_reads")
TWO_READ_KEYS = ("two_read_floor_max_x_rate", "two_read_min_region_sites")
ON_TARGET_KEYS = ("on_target_two_x_min_x_to_autosome",)


class ReadingsError(Exception):
    pass


def open_text(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


def key_values(path, keys):
    """The rows asked for of a rules table whose first two columns are key and value."""
    with open(path) as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
    if not rows or rows[0][:2] != ["key", "value"]:
        raise ReadingsError(f"{path}: header 'key<TAB>value' expected")
    table = {r[0]: r[1].strip() for r in rows[1:] if len(r) > 1}
    missing = [k for k in keys if not table.get(k)]
    if missing:
        raise ReadingsError(f"{path}: no value for {', '.join(missing)}")
    return {k: table[k] for k in keys}


def number(path, key, text):
    try:
        return float(text)
    except ValueError:
        raise ReadingsError(f"{path}: '{key}' is '{text}', not a number") from None


def limit_from(path, keys):
    return f"{os.path.basename(path)}: {', '.join(keys)}"


def rows_of(path, need):
    with open_text(path) as fh:
        lines = [ln for ln in fh if not ln.startswith("#")]
    reader = csv.DictReader(lines, delimiter="\t")
    missing = [c for c in need if c not in (reader.fieldnames or [])]
    if missing:
        raise ReadingsError(f"{path}: no column {', '.join(missing)}")
    return list(reader)


def outside(regions, chrom, start, end):
    """A bin (0-based start, end exclusive) that touches none of the regions (1-based, inclusive)."""
    first, last = int(start) + 1, int(end)
    return not any(c == chrom and a <= last and b >= first for c, a, b in regions)


def two_copy_regions(sex, reference):
    if reference not in sex["two_copy"]:
        raise ReadingsError(f"reference '{reference}': the sex table holds regions for "
                            f"{', '.join(sorted(sex['two_copy']))}")
    return sex["two_copy"][reference]


# --------------------------------------------------------------------------- the four readings
def depth_reading(sex, table_path, rules_path):
    lim = key_values(rules_path, DEPTH_KEYS)
    for c in ("sex_from_depth", "x_to_autosome", "y_to_autosome", "autosomal_reads", "measured_on"):
        if not sex.get(c):
            raise ReadingsError(f"{table_path}: column '{c}' missing or empty")
    shows = sex["sex_from_depth"]
    if shows not in SEXES + (UNDECIDED,):
        raise ReadingsError(f"{table_path}: sex_from_depth '{shows}'")
    return {"reading": DEPTH, "measured_on": sex["measured_on"],
            "value": f"Y to autosome {sex['y_to_autosome']}; X to autosome {sex['x_to_autosome']}; "
                     f"{sex['autosomal_reads']} mapped autosomal reads",
            "limit": f"male: Y at or above {lim['male_min_y_to_autosome']}; female: Y at or below "
                     f"{lim['female_max_y_to_autosome']} and X at or above {lim['female_min_x_to_autosome']}; "
                     f"nothing below {lim['min_autosomal_reads']} mapped autosomal reads",
            "shows": shows, "fits_sex": shows,
            "reading_followed": "yes" if sex["sex_source"] == DEPTH_SOURCE else "no",
            "value_from": os.path.basename(table_path), "limit_from": limit_from(rules_path, DEPTH_KEYS)}


def y_limit(rules_path):
    lim = key_values(rules_path, Y_KEYS)
    return lim, (f"male: at or above {lim['sex_male_min_y_density']}; female: at or below "
                 f"{lim['sex_female_max_y_density']}; window {lim['sex_y_chromosome']}:{lim['sex_y_window_start']}-"
                 f"{lim['sex_y_window_end']}; nothing below {lim['sex_min_autosomal_reads']} autosomal reads")


def y_reading(record_path, rules_path, measured_on):
    lim, text = y_limit(rules_path)
    with open(record_path) as fh:
        rec = json.load(fh)
    for k in ("sex_from_y", "sex_from_y_reason"):
        if not rec.get(k):
            raise ReadingsError(f"{record_path}: no '{k}'")
    shows, density = rec["sex_from_y"], rec.get("y_to_autosome_density")
    if shows not in SEXES + (UNDECIDED,):
        raise ReadingsError(f"{record_path}: sex_from_y '{shows}'")
    if density is None:
        value = f"no density: {rec['sex_from_y_reason']}"
    else:
        d = number(record_path, "y_to_autosome_density", str(density))
        male = number(rules_path, "sex_male_min_y_density", lim["sex_male_min_y_density"])
        female = number(rules_path, "sex_female_max_y_density", lim["sex_female_max_y_density"])
        by_limits = "male" if d >= male else "female" if d <= female else UNDECIDED
        # the record rounds the density; a figure that close to a limit is not held against the table
        if by_limits != shows and min(abs(d - male), abs(d - female)) > 1e-5:
            raise ReadingsError(f"{record_path} reads '{shows}' at a density of {density}; the limits of "
                                f"{rules_path} give '{by_limits}'. The rules table is not the one the counting "
                                f"step used")
        value = (f"density on Y against the autosomes {density}; {rec.get('y_window_reads', 'not recorded')} reads "
                 f"in the window, {rec.get('autosomal_reads_for_sex', 'not recorded')} autosomal reads")
    return {"reading": Y_READS, "measured_on": measured_on, "value": value, "limit": text,
            "shows": f"{shows} ({rec['sex_from_y_reason']})", "fits_sex": shows, "reading_followed": "no",
            "value_from": os.path.basename(record_path), "limit_from": limit_from(rules_path, Y_KEYS)}


def two_read_limit(rules_path):
    lim = key_values(rules_path, TWO_READ_KEYS)
    return lim, (f"one parent's X: at or below {lim['two_read_floor_max_x_rate']}; nothing below "
                 f"{lim['two_read_min_region_sites']} sites")


def two_read_reading(table_path, rules_path, sex, reference, measured_on):
    lim, text = two_read_limit(rules_path)
    top = number(rules_path, "two_read_floor_max_x_rate", lim["two_read_floor_max_x_rate"])
    floor = number(rules_path, "two_read_min_region_sites", lim["two_read_min_region_sites"])
    regions = two_copy_regions(sex, reference)
    x, y = sex["x_chromosome"], sex["y_chromosome"]
    nx = dx = na = da = 0
    for r in rows_of(table_path, ("chrom", "start", "end", "sites_two_reads", "sites_two_reads_differ")):
        n, d = int(r["sites_two_reads"]), int(r["sites_two_reads_differ"])
        if r["chrom"] == x:
            if outside(regions, x, r["start"], r["end"]):
                nx, dx = nx + n, dx + d
        elif r["chrom"] != y:
            na, da = na + n, da + d
    autosomes = f"autosomes {da} of {na} ({da / na:.4f})" if na else "autosomes: no site"
    if nx < floor:
        value = f"{dx} of {nx} sites differ; {autosomes}"
        shows, fits = f"too few sites on X ({nx})", UNDECIDED
    else:
        rate = dx / nx
        value = f"{dx} of {nx} sites differ ({rate:.4f}); {autosomes}"
        shows, fits = ("one parent's X", "male") if rate <= top else ("two parents' X", "female")
    return {"reading": TWO_READ, "measured_on": measured_on, "value": value, "limit": text, "shows": shows,
            "fits_sex": fits, "reading_followed": "no", "value_from": os.path.basename(table_path),
            "limit_from": limit_from(rules_path, TWO_READ_KEYS)}


def on_target_limit(rules_path):
    lim = key_values(rules_path, ON_TARGET_KEYS)
    return lim, f"two copies of X: at or above {lim['on_target_two_x_min_x_to_autosome']}"


def on_target_reading(table_path, rules_path, sex, reference, measured_on):
    lim, text = on_target_limit(rules_path)
    two = number(rules_path, ON_TARGET_KEYS[0], lim[ON_TARGET_KEYS[0]])
    regions = two_copy_regions(sex, reference)
    x = sex["x_chromosome"]
    values, n_all = [], 0
    for r in rows_of(table_path, ("chrom", "start", "end", "depth", "depth_over_autosomal_median")):
        if r["chrom"] == x and outside(regions, x, r["start"], r["end"]):
            n_all += 1
            if float(r["depth"]) > 0:
                values.append(float(r["depth_over_autosomal_median"]))
    row = {"reading": ON_TARGET, "measured_on": measured_on, "limit": text, "reading_followed": "no",
           "value_from": os.path.basename(table_path), "limit_from": limit_from(rules_path, ON_TARGET_KEYS)}
    if not values:
        return dict(row, value=f"no bin with depth among {n_all} bins of the panel on X outside the regions "
                               f"present twice", shows="no bin to read", fits_sex=UNDECIDED)
    ratio = statistics.median(values)
    shows, fits = ("two copies of X", "female") if ratio >= two else ("one copy of X", "male")
    return dict(row, value=f"{ratio:.3f} of the autosomal median; {len(values)} bins with depth of {n_all} on X "
                           f"outside the regions present twice", shows=shows, fits_sex=fits)


def not_available(reading, measured_on, why, limit, rules_path, keys):
    return {"reading": reading, "measured_on": measured_on, "value": f"not available: {why}", "limit": limit,
            "shows": f"not available: {why}", "fits_sex": "not available", "reading_followed": "no",
            "value_from": f"not available: {why}", "limit_from": limit_from(rules_path, keys)}


def against(fits, followed):
    if fits == "not available":
        return "not compared: the reading is not available"
    if followed not in SEXES:
        return "not compared: the sex of the sample is not determined"
    if fits not in SEXES:
        return "does not decide"
    return "agrees" if fits == followed else "disagrees"


def write(path, rows, notes):
    with open(path, "w") as out:
        for n in notes:
            out.write(f"# {n}\n")
        out.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            cells = [str(r[c]).strip() for c in COLUMNS]
            if any(c == "" or "\t" in c or "\n" in c for c in cells):
                raise ReadingsError(f"{path}: a cell of the row '{r['reading']}' is empty or holds a tab")
            out.write("\t".join(cells) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--sex-table", required=True, help="the table of SAMPLE_SEX")
    ap.add_argument("--sex-rules", required=True, help="the rules table of SAMPLE_SEX")
    ap.add_argument("--copy-number-rules", required=True, help="the rules table of the copy number steps")
    ap.add_argument("--copy-number-reference", required=True,
                    help="label, in the sex table, of the reference the copy number steps read")
    ap.add_argument("--copy-number-measured-on", required=True, help="that alignment, in words")
    ap.add_argument("--gene-level-reference", required=True,
                    help="label, in the sex table, of the reference the gene-level step reads")
    ap.add_argument("--gene-level-measured-on", required=True, help="that alignment, in words")
    ap.add_argument("--bins-record", help="record of the counting step of the copy number fit (JSON)")
    ap.add_argument("--two-read-bins", help="two-read bin table of the allele step")
    ap.add_argument("--gene-bins", help="per-bin table of the gene-level step")
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", action="version", version=f"sample_sex_readings.py {__version__}")
    args = ap.parse_args()

    try:
        sex = sex_table.read(args.sex_table)
        followed = sex["sex"]
        if followed not in SEXES + (UNDECIDED,):
            raise ReadingsError(f"{args.sex_table}: sex '{followed}'")
        cn_on, gene_on = args.copy_number_measured_on, args.gene_level_measured_on
        rows = [depth_reading(sex, args.sex_table, args.sex_rules)]
        if args.bins_record:
            rows.append(y_reading(args.bins_record, args.copy_number_rules, cn_on))
        else:
            rows.append(not_available(Y_READS, cn_on, "no record of the counting step of the copy number fit was "
                                      "given", y_limit(args.copy_number_rules)[1], args.copy_number_rules, Y_KEYS))
        if args.two_read_bins:
            rows.append(two_read_reading(args.two_read_bins, args.copy_number_rules, sex,
                                         args.copy_number_reference, cn_on))
        else:
            rows.append(not_available(TWO_READ, cn_on, "no two-read bin table of the allele step was given",
                                      two_read_limit(args.copy_number_rules)[1], args.copy_number_rules,
                                      TWO_READ_KEYS))
        if args.gene_bins:
            rows.append(on_target_reading(args.gene_bins, args.sex_rules, sex, args.gene_level_reference, gene_on))
        else:
            rows.append(not_available(ON_TARGET, gene_on, "no per-bin table of the gene-level step was given",
                                      on_target_limit(args.sex_rules)[1], args.sex_rules, ON_TARGET_KEYS))
        for r in rows:
            r.update(sample=args.sample, sex_followed=followed, sex_followed_source=sex["sex_source"],
                     against_sex_followed=against(r["fits_sex"], followed))
        if sum(r["reading_followed"] == "yes" for r in rows) > 1:
            raise ReadingsError("more than one reading is marked as the one followed")
        notes = [f"sample_sex_readings.py {__version__}; one row per reading of the sample's sex that a step of "
                 f"the pipeline makes. The sex followed is that of SAMPLE_SEX ({sex['sex_source']}); this table "
                 f"decides nothing and no step reads it",
                 "every reading reads the tumour, not the person: a gain or loss of a sex chromosome, or of one "
                 "parent's X, in the tumour cells changes it",
                 "fits_sex: one copy of X, or one parent's X, fits male; two fit female. against_sex_followed "
                 "compares fits_sex with the sex followed"]
        write(args.out, rows, notes)
    except (ReadingsError, sex_table.SexTableError, OSError, ValueError, KeyError) as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
