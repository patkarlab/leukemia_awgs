#!/usr/bin/env python3
"""
tools/copy_number_construct.py

A constructed genome on the tables of a real sample, for testing the copy
number steps where no real case exists. The real sample must be one whose own
genome is flat; its bins, its site positions, its read depths and its noise
are kept, and only what a stated genome at a stated purity would change is
changed:

  bins        the log2 ratio of every bin is moved by the level that the
              stated copies give at the stated purity, against the mean of the
              autosomes;
  on target   at every site one allele is drawn as the one on the parent that
              the tumour holds fewer copies of, and its reads are thinned so
              that its expected share is the minor share of the stated state.
              Reference bias, spread between sites and the dependence of
              neighbouring sites stay those of the real sample;
  two-read    of the sites of a bin where the two reads differ, each is kept
              with the chance that the stated state gives against a balanced
              one. The two levels are measured on the real sample: its
              autosomes (balanced) and, in a male, its X (one parent).

The two-read counts are thinned by the same expectation that the fit uses, so
they test the logic and the noise and not that expectation.

  construct   writes <prefix>.cn_bins.tsv, <prefix>.cn_two_read_bins.tsv,
              <prefix>.cn_on_target_sites.tsv.gz and <prefix>.constructed.json
  check       holds the output of copy_number_fit.py against a table of
              expected results that was written before the run

The genome is a table (chrom, arm, total_copies, minor_copies; arm is p, q or
both); what it does not list stays as in a normal cell. Nothing here names a
sample or a gene.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
from copy_number_tables import Rules, die, fmt, open_text, read_table, write_table  # noqa: E402

__version__ = "0.1.0"


def notes_of(path) -> list:
    """The '#' lines of a table, without the mark."""
    with open_text(path) as fh:
        return [ln[1:].strip() for ln in fh if ln.startswith("#")]


def read_genome(path: Path) -> dict:
    """(chrom, arm) -> (total, minor)."""
    out = {}
    for r in read_table(path):
        total, minor = int(r["total_copies"]), int(r["minor_copies"])
        if minor < 0 or minor > total // 2:
            die(f"{path}: minor copies {minor} of {total} on {r['chrom']}")
        arms = ("p", "q") if r["arm"] == "both" else (r["arm"],)
        for arm in arms:
            if (r["chrom"], arm) in out:
                die(f"{path}: {r['chrom']}{arm} is listed twice")
            out[(r["chrom"], arm)] = (total, minor)
    return out


def minor_share(total: int, minor: int, purity: float) -> float:
    return ((1.0 - purity) + purity * minor) / (2.0 * (1.0 - purity) + purity * total)


def cmd_construct(args, rules: Rules) -> int:
    rng = np.random.default_rng(args.seed)
    genome = read_genome(args.genome)
    f = args.purity
    x_name = rules.s("sex_x_chromosome")
    notes, rows = notes_of(args.bins), read_table(args.bins)
    male = {r["x_normal_copies"] for r in rows} == {"1"}

    def state_of(chrom, arm):
        if chrom == x_name:
            return genome.get((chrom, arm), (1, 0) if male else (2, 1))
        return genome.get((chrom, arm), (2, 1))

    for key in genome:
        if not any(r["chrom"] == key[0] and r["arm"] == key[1] for r in rows):
            die(f"{args.genome}: {key[0]}{key[1]} is not in the bin table")
    # ---- bins
    lin = np.ones(len(rows))
    auto_used = np.zeros(len(rows), dtype=bool)
    for i, r in enumerate(rows):
        total, _ = state_of(r["chrom"], r["arm"])
        normal = 1.0 if (r["chrom"] == x_name and male) else 2.0
        lin[i] = (normal * (1.0 - f) + f * total) / normal
        auto_used[i] = r["used"] == "yes" and r["chrom"] != x_name
    mean_auto = float(lin[auto_used].mean())
    ploidy = float(np.mean([state_of(r["chrom"], r["arm"])[0] for r, a in zip(rows, auto_used) if a]))
    for i, r in enumerate(rows):
        if r["used"] == "yes":
            r["log2_ratio"] = fmt(float(r["log2_ratio"]) + float(np.log2(max(lin[i] / mean_auto, 1e-4))), 4)
    head = [f"constructed by copy_number_construct.py {__version__} from the tables of a real sample: purity {f:g}, "
            f"mean autosomal copies {ploidy:.3f}, seed {args.seed}; raw_reads are those of the real sample"]
    write_table(Path(f"{args.out_prefix}.cn_bins.tsv"), list(rows[0].keys()), rows, notes=notes + head)
    # ---- two-read counts
    notes2, rows2 = notes_of(args.two_read), read_table(args.two_read)
    n_auto = sum(int(r["sites_two_reads"]) for r in rows2 if r["chrom"] != x_name)
    d_auto = sum(int(r["sites_two_reads_differ"]) for r in rows2 if r["chrom"] != x_name)
    n_x = sum(int(r["sites_two_reads"]) for r in rows2 if r["chrom"] == x_name)
    d_x = sum(int(r["sites_two_reads_differ"]) for r in rows2 if r["chrom"] == x_name)
    balanced = d_auto / max(n_auto, 1)
    one_parent = d_x / n_x if (male and n_x >= rules.i("two_read_min_region_sites")) else rules.f("two_read_floor_prior")
    for r in rows2:
        if r["chrom"] == x_name:
            continue
        total, minor = state_of(r["chrom"], r["arm"])
        q = minor_share(total, minor, f)
        keep = (one_parent + (balanced - one_parent) * 4.0 * q * (1.0 - q)) / balanced
        r["sites_two_reads_differ"] = str(int(rng.binomial(int(r["sites_two_reads_differ"]), min(keep, 1.0))))
    write_table(Path(f"{args.out_prefix}.cn_two_read_bins.tsv"), list(rows2[0].keys()), rows2, notes=notes2 + head[:1])
    # ---- on-target sites
    n_sites = 0
    if args.on_target_sites:
        arm_col = None
        with gzip.open(args.on_target_sites, "rt") as src, gzip.open(f"{args.out_prefix}.cn_on_target_sites.tsv.gz", "wt") as dst:
            cols = None
            for line in src:
                if line.startswith("#"):
                    dst.write(line)
                    continue
                parts = line.rstrip("\n").split("\t")
                if cols is None:
                    cols = parts
                    arm_col, ref_col, alt_col = cols.index("arm"), cols.index("ref_reads"), cols.index("alt_reads")
                    dst.write("# " + head[0] + "\n" + line)
                    continue
                total, minor = state_of(parts[0], parts[arm_col])
                q = minor_share(total, minor, f)
                if q < 0.5 and not (parts[0] == x_name and male):
                    side = ref_col if rng.random() < 0.5 else alt_col
                    parts[side] = str(int(rng.binomial(int(parts[side]), q / (1.0 - q))))
                dst.write("\t".join(parts) + "\n")
                n_sites += 1
    # ---- what was constructed
    states = {}
    for (chrom, arm) in sorted({(r["chrom"], r["arm"]) for r in rows}):
        total, minor = state_of(chrom, arm)
        if chrom == x_name and male:
            states[f"{chrom}{arm}"] = {"total_copies": total, "minor_copies": "one X in a normal cell"}
            continue
        q = minor_share(total, minor, f)
        states[f"{chrom}{arm}"] = {"total_copies": total, "minor_copies": minor, "minor_share": round(q, 4),
                                   "two_read_rate": round(one_parent + (balanced - one_parent) * 4 * q * (1 - q), 4)}
    truth = {"purity": f, "mean_autosomal_copies": round(ploidy, 3), "male": male, "seed": args.seed,
             "two_read_balanced_level_of_the_real_sample": round(balanced, 4),
             "two_read_one_parent_level_of_the_real_sample": round(one_parent, 4),
             "on_target_sites": n_sites, "states": states,
             "the_same_depth_and_shares_at_half_the_copies": round(2.0 * f / (1.0 + f), 4),
             "the_same_depth_and_shares_at_twice_the_copies": round(f / (2.0 - f), 4)}
    Path(f"{args.out_prefix}.constructed.json").write_text(json.dumps(truth, indent=1) + "\n")
    print(f"constructed: purity {f:g}, mean autosomal copies {ploidy:.3f}, {n_sites} on-target sites, "
          f"two-read levels {one_parent:.4f} / {balanced:.4f}")
    return 0


def cmd_check(args, rules: Rules) -> int:
    """
    The expected table: item, hypothesis, value, tolerance. hypothesis is 'default', 'relation:'
    with the start of a relation to the default, or a karyotype line. Items: karyotype, purity,
    relation_starts_with, decided_contains, calibration_bias, and arms_<total>:<minor>_<column>,
    the median of a column of the arm table over the arms in that state (for two_groups_formed:
    the share of those arms whose cell starts with the value).
    """
    expected = read_table(args.expected)
    index = read_table(args.fit_dir / f"{args.sample}.cn_hypotheses.tsv")

    def line_of(row):
        return row["karyotype"].split(" [")[0]

    def find(which):
        if which == "default":
            hits = [r for r in index if r["default"] == "yes"]
        elif which.startswith("relation:"):
            hits = [r for r in index if r["relation_to_default"].startswith(which[len("relation:"):])]
        else:
            hits = [r for r in index if line_of(r) == which]
        return hits[0] if hits else None

    failed = 0
    for e in expected:
        row = find(e["hypothesis"])
        item, want = e["item"], e["value"]
        if row is None:
            seen, ok = "no such hypothesis", False
        elif item == "karyotype":
            seen = line_of(row)
            ok = seen == want
        elif item == "purity":
            seen = row["purity"]
            try:
                ok = abs(float(seen) - float(want)) <= float(e["tolerance"])
            except ValueError:
                ok = seen == want
        elif item == "relation_starts_with":
            seen = row["relation_to_default"]
            ok = seen.startswith(want)
        elif item == "decided_contains":
            seen = row["what_decided_the_default"]
            ok = want in seen
        elif item.startswith("arms_"):
            # arms_<total>:<minor>_<column>: the median of a column over the arms in that state
            _, state, column = item.split("_", 2)
            arms = read_table(args.fit_dir / f"{args.sample}.cn_h{row['hypothesis']}.arms.tsv")
            vals = []
            for a in arms:
                if f"{a['total_copies']}:{a['minor_copies']}" == state and a["takes_part_in_choice"] == "yes":
                    vals.append(a[column])
            if column == "two_groups_formed":
                seen = f"{sum(v.startswith(want) for v in vals)} of {len(vals)} arms"
                ok = len(vals) > 0 and sum(v.startswith(want) for v in vals) >= float(e["tolerance"]) * len(vals)
            else:
                vals = [v for v in vals if v not in ("not assessed", "not applicable")]
                below = [v for v in vals if v.startswith("below ")]
                if vals and len(below) * 2 > len(vals):
                    # the share was not read: the cell gives the limit it lies below
                    limit = float(below[0].split()[1])
                    seen = f"{below[0]} in {len(below)} of {len(vals)} arms (not read as a share)"
                    ok = float(want) < limit
                else:
                    nums = [float(v) for v in vals if not v.startswith("below ")]
                    seen = f"median {np.median(nums):.3f} of {len(nums)} arms" if nums else "no arm"
                    ok = bool(nums) and abs(float(np.median(nums)) - float(want)) <= float(e["tolerance"])
        elif item == "calibration_bias":
            cal = read_table(args.fit_dir / f"{args.sample}.cn_calibration.tsv")
            seen = next(c["value"] for c in cal if c["item"].startswith("reference bias"))
            ok = abs(float(seen) - float(want)) <= float(e["tolerance"])
        else:
            die(f"{args.expected}: unknown item {item}")
        failed += not ok
        print(f"{'as expected' if ok else 'NOT AS EXPECTED'}\t{item}\t{e['hypothesis']}\texpected {want}"
              f"{' +-' + e['tolerance'] if e['tolerance'] not in ('', 'not applicable') else ''}\tseen {seen}")
    print(f"{len(expected) - failed} of {len(expected)} as expected")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("construct")
    p.add_argument("--bins", required=True, type=Path)
    p.add_argument("--two-read", required=True, type=Path)
    p.add_argument("--on-target-sites", type=Path)
    p.add_argument("--genome", required=True, type=Path)
    p.add_argument("--purity", required=True, type=float)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--rules", required=True, type=Path)
    p.add_argument("--out-prefix", required=True)
    p = sub.add_parser("check")
    p.add_argument("--sample", required=True)
    p.add_argument("--fit-dir", required=True, type=Path)
    p.add_argument("--expected", required=True, type=Path)
    p.add_argument("--rules", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    return cmd_construct(args, rules) if args.cmd == "construct" else cmd_check(args, rules)


if __name__ == "__main__":
    sys.exit(main())
