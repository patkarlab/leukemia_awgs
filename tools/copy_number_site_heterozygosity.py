#!/usr/bin/env python3
"""
tools/copy_number_site_heterozygosity.py

Run once, when the reference table is built; no step of the pipeline calls it.

The heterozygosity that the population expects of the off-target site list of
the two-read method, per bin of the reference bin table: the mean of 2p(1-p)
over the sites of the list in the bin, p being the frequency of the alternate
allele in a file of population frequencies. The two-read rate of a balanced
stretch rises with the share of its sites that are heterozygous, so a stretch
whose sites are less often heterozygous in the population reads lower without
any change of the sample. The fit (copy_number_fit.py) reads this table to
give every arm and every segment its own balanced level.

The packed site list holds the positions of its sites on two genome builds,
as two lists that are each in genome order; nothing ties a site of one list
to the same site of the other. The frequency file is on one build and the
bins are on the other. The two lists are tied here:

  - a site of one list and a site of the other are the same site where they
    hold the same two bases and the distance between their positions equals
    the distance that holds for the run of sites they lie in (the two builds
    differ by a shift that stays the same over long runs);
  - a run is entered where --anchor-sites neighbouring sites of both lists
    show the same bases and the same distances to their neighbours;
  - a site that is on one list only, or that lies where the order of the
    two builds differs, stays untied and gets no frequency.

How many sites were tied, how many of the tied sites have a frequency, and
how the join was checked against a second file (--check-table: sites with a
frequency on the build of the bins) are written into the notes of the table
and into the record. The check fails, and nothing is written, unless at
least --check-min-share of the sites that both hold carry frequencies within
--check-tolerance of each other. The second file may round its values and
may come from another release of the same project, so the tolerance is not
zero; a join that tied the wrong sites gives unrelated frequencies and fails
by a wide margin.

A site without a frequency is left out of the mean of its bin. A bin with
fewer than --min-sites sites with a frequency reads "not assessed".

No sample, gene or coordinate is named in this script.

  tools/copy_number_site_heterozygosity.py --sites <packed list> --frequencies <vcf.gz> \\
      --bins <reference bin table> --frequency-build b37 --bin-build b38 \\
      --source "<where the frequency file comes from>" --out-table <tsv> --out-record <json>
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
from copy_number_alleles import CANONICAL_CHROMS, load_two_read_sites  # noqa: E402
from copy_number_tables import die, fmt, read_table, write_table  # noqa: E402

__version__ = "0.1.0"

COLUMNS = ["chrom", "start", "end", "sites_of_the_list", "sites_with_frequency", "mean_expected_heterozygosity"]


def tie_lists(pos_a, ref_a, alt_a, pos_b, ref_b, alt_b, anchor: int, window: int) -> np.ndarray:
    """
    For every site of list b the index of the same site in list a, or -1. Both lists are in
    genome order. Inside a run the distance between the two positions of a site is constant;
    a run is entered at `anchor` neighbouring sites of both lists with the same bases and the same
    distances to their neighbours, searched within `window` sites of where the last run ended,
    the nearest first. A run is left when 2 * anchor sites in a row do not fit its distance.
    """
    na, nb = len(pos_a), len(pos_b)
    out = np.full(nb, -1, dtype=np.int64)
    pa, pb = pos_a.astype(np.int64), pos_b.astype(np.int64)
    key_a = ref_a.astype(np.int64) * 256 + alt_a.astype(np.int64)
    key_b = ref_b.astype(np.int64) * 256 + alt_b.astype(np.int64)

    def anchored(i, j):
        if i + anchor > na or j + anchor > nb:
            return False
        if not np.array_equal(key_a[i: i + anchor], key_b[j: j + anchor]):
            return False
        return np.array_equal(pa[i + 1: i + anchor] - pa[i], pb[j + 1: j + anchor] - pb[j])

    i = j = 0
    shift, missed = None, 0
    while i < na and j < nb:
        if shift is not None:
            here = int(pb[j] - pa[i])
            if here == shift:
                if key_a[i] == key_b[j]:
                    out[j] = i
                    missed = 0
                else:
                    missed += 1
                i += 1
                j += 1
            else:
                # one list holds a site that the other does not
                if here > shift:
                    i += 1
                else:
                    j += 1
                missed += 1
            if missed > 2 * anchor:
                shift = None
            continue
        found = None
        for total in range(2 * window):
            for di in range(max(0, total - window + 1), min(total, window - 1) + 1):
                if anchored(i + di, j + total - di):
                    found = (i + di, j + total - di)
                    break
            if found:
                break
        if found is None:
            i += window
            j += window
            continue
        i, j = found
        shift, missed = int(pb[j] - pa[i]), 0
    return out


def read_frequencies(path: Path, key: str, wanted: dict) -> tuple:
    """
    The frequency of the alternate allele at the sites asked for. `wanted` holds, per chromosome
    name as the file writes it, a dictionary from position (as the file counts it) to the pair of
    bases. Returns the frequencies (chromosome -> position -> value) and the number of records read.
    """
    found = {ch: {} for ch in wanted}
    tag = key + "="
    n = 0
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        for line in fh:
            if line[0] == "#":
                continue
            n += 1
            tab1 = line.index("\t")
            sites = wanted.get(line[:tab1])
            if sites is None:
                continue
            tab2 = line.index("\t", tab1 + 1)
            pair = sites.get(int(line[tab1 + 1: tab2]))
            if pair is None:
                continue
            f = line.rstrip("\n").split("\t")
            if f[3] != pair[0]:
                continue
            alts = f[4].split(",")
            if pair[1] not in alts:
                continue
            value = None
            for item in f[7].split(";"):
                if item.startswith(tag):
                    parts = item[len(tag):].split(",")
                    k = alts.index(pair[1])
                    if k < len(parts):
                        try:
                            value = float(parts[k])
                        except ValueError:
                            value = None
                    break
            if value is not None:
                found[line[:tab1]][int(f[1])] = value
    return found, n


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--sites", required=True, type=Path, help="the packed site list of the two-read method")
    ap.add_argument("--frequencies", required=True, type=Path, help="sites file with population frequencies (VCF)")
    ap.add_argument("--frequency-build", required=True, help="prefix, in the packed list, of the build of the frequency file")
    ap.add_argument("--bin-build", required=True, help="prefix, in the packed list, of the build of the bins")
    ap.add_argument("--frequency-key", default="AF", help="key of the INFO column that holds the frequency (default AF)")
    ap.add_argument("--chrom-prefix-in-frequencies", default="", help="what the frequency file writes before the "
                                                                      "chromosome number (default nothing)")
    ap.add_argument("--bins", required=True, type=Path, help="the reference bin table (chrom, start, end)")
    ap.add_argument("--check-table", type=Path, help="sites with a frequency on the build of the bins "
                                                     "(chrom, pos, ref, alt, af): the join is checked against it")
    ap.add_argument("--check-tolerance", type=float, default=0.01)
    ap.add_argument("--check-min-share", type=float, default=0.99)
    ap.add_argument("--anchor-sites", type=int, default=6)
    ap.add_argument("--search-window", type=int, default=400)
    ap.add_argument("--min-sites", type=int, default=20)
    ap.add_argument("--source", default="not given", help="where the frequency file comes from; written into the notes")
    ap.add_argument("--out-table", required=True, type=Path)
    ap.add_argument("--out-record", required=True, type=Path)
    args = ap.parse_args(argv)

    list_f = load_two_read_sites(args.sites, args.frequency_build)
    list_b = load_two_read_sites(args.sites, args.bin_build)
    tied, n_b, n_f = {}, 0, 0
    wanted = {}
    for ch in CANONICAL_CHROMS:
        pos_f, ref_f, alt_f = list_f[ch]
        pos_b, ref_b, alt_b = list_b[ch]
        n_b += len(pos_b)
        n_f += len(pos_f)
        tied[ch] = tie_lists(pos_f, ref_f, alt_f, pos_b, ref_b, alt_b, args.anchor_sites, args.search_window)
        name = args.chrom_prefix_in_frequencies + ch[3:]
        # positions of the packed list count from zero, the file from one
        wanted[name] = {int(p) + 1: (chr(int(r)), chr(int(a))) for p, r, a in zip(pos_f, ref_f, alt_f)}
    n_tied = int(sum((t >= 0).sum() for t in tied.values()))
    if n_tied == 0:
        die("no site of the two lists could be tied: are the two builds named as the packed list names them?")
    freqs, n_records = read_frequencies(args.frequencies, args.frequency_key, wanted)
    af_b = {}
    n_with = 0
    for ch in CANONICAL_CHROMS:
        pos_f = list_f[ch][0]
        got = freqs[args.chrom_prefix_in_frequencies + ch[3:]]
        af_f = np.array([got.get(int(p) + 1, np.nan) for p in pos_f], dtype=np.float64)
        t = tied[ch]
        af = np.full(len(t), np.nan)
        af[t >= 0] = af_f[t[t >= 0]]
        af_b[ch] = af
        n_with += int(np.isfinite(af).sum())
    if n_with == 0:
        die(f"{args.frequencies}: no site of the list has a value of {args.frequency_key}")

    check = {"table": "not given", "sites_compared": 0, "sites_that_agree": 0, "sites_far_apart": 0,
             "tolerance": args.check_tolerance}
    if args.check_table:
        by_chrom = {}
        for r in read_table(args.check_table):
            by_chrom.setdefault(r["chrom"], {})[int(r["pos"])] = (r["ref"], r["alt"], float(r["af"]))
        compared = agree = far = 0
        for ch in CANONICAL_CHROMS:
            pos_b, ref_b, alt_b = list_b[ch]
            ref_rows = by_chrom.get(ch, {})
            for k in np.where(np.isfinite(af_b[ch]))[0]:
                row = ref_rows.get(int(pos_b[k]) + 1)
                if row is None or row[0] != chr(int(ref_b[k])) or row[1] != chr(int(alt_b[k])):
                    continue
                compared += 1
                diff = abs(row[2] - float(af_b[ch][k]))
                agree += diff <= args.check_tolerance + 1e-9
                far += diff > 0.1
        check = {"table": args.check_table.name, "sites_compared": compared, "sites_that_agree": agree,
                 "sites_far_apart": far, "tolerance": args.check_tolerance}
        if compared == 0:
            die(f"{args.check_table}: no site in common with the joined list: the join cannot be checked")
        if agree < args.check_min_share * compared:
            die(f"the join does not hold: of {compared} sites that {args.check_table.name} also lists, only {agree} "
                f"carry a frequency within {args.check_tolerance:g} of the one joined here")

    rows = []
    for r in read_table(args.bins):
        ch, s, e = r["chrom"], int(r["start"]), int(r["end"])
        if ch not in af_b:
            continue
        pos_b = list_b[ch][0]
        a, b = int(np.searchsorted(pos_b, s, side="left")), int(np.searchsorted(pos_b, e, side="left"))
        af = af_b[ch][a: b]
        ok = np.isfinite(af)
        n_ok = int(ok.sum())
        het = 2.0 * af[ok] * (1.0 - af[ok])
        rows.append({"chrom": ch, "start": s, "end": e, "sites_of_the_list": int(b - a), "sites_with_frequency": n_ok,
                     "mean_expected_heterozygosity": fmt(float(het.mean()), 5) if n_ok >= args.min_sites
                     else "not assessed"})
    if not rows:
        die(f"{args.bins}: no bin on the chromosomes of the site list")
    all_het = np.concatenate([2.0 * a[np.isfinite(a)] * (1.0 - a[np.isfinite(a)]) for a in af_b.values()])
    record = {
        "version": __version__, "site_list": args.sites.name, "site_list_sha256": sha256_of(args.sites),
        "frequency_file": args.frequencies.name, "frequency_file_sha256": sha256_of(args.frequencies),
        "frequency_file_source": args.source, "frequency_key": args.frequency_key,
        "frequency_build": args.frequency_build, "bin_build": args.bin_build, "bin_table": args.bins.name,
        "records_read": n_records, "sites_on_the_frequency_build": n_f, "sites_on_the_bin_build": n_b,
        "sites_tied": n_tied, "sites_with_frequency": n_with,
        "mean_expected_heterozygosity_of_all_sites": round(float(all_het.mean()), 5),
        "check": check, "anchor_sites": args.anchor_sites, "search_window": args.search_window,
        "min_sites_per_bin": args.min_sites, "bins": len(rows),
        "bins_assessed": sum(r["mean_expected_heterozygosity"] != "not assessed" for r in rows),
    }
    notes = [
        f"copy_number_site_heterozygosity.py {__version__}; per bin, the mean of 2p(1-p) over the sites of the "
        f"off-target site list ({args.sites.name}), p from the key {args.frequency_key} of {args.frequencies.name}",
        f"source of the frequency file: {args.source}; sha256 {record['frequency_file_sha256']}",
        f"the list holds {n_f} sites on build {args.frequency_build} and {n_b} on build {args.bin_build}; {n_tied} "
        f"sites of the two were tied by their bases and the distance between their positions, and {n_with} of "
        f"those have a frequency; a site without one is left out of the mean of its bin",
        (f"the join was checked against {check['table']}: of {check['sites_compared']} sites that it also lists, "
         f"{check['sites_that_agree']} carry a frequency within {args.check_tolerance:g} of the one joined here and "
         f"{check['sites_far_apart']} differ by more than 0.1") if args.check_table
        else "the join was not checked against a second file",
        f"a bin with fewer than {args.min_sites} sites with a frequency reads 'not assessed'; the mean over all "
        f"sites is {record['mean_expected_heterozygosity_of_all_sites']}"]
    write_table(args.out_table, COLUMNS, rows, notes=notes)
    with open(args.out_record, "w") as fh:
        json.dump(record, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"{n_tied} of {n_b} sites tied; {n_with} with a frequency; {record['bins_assessed']} of {len(rows)} bins assessed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
