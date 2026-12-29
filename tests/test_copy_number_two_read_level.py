#!/usr/bin/env python3
"""
test_copy_number_two_read_level.py

The balanced level of the two-read rate of every stretch (copy_number_fit.py,
--two-read-heterozygosity): a stretch whose off-target sites are more often
heterozygous in the population has a higher level, one whose sites are less
often heterozygous a lower one. Constructed genomes; no real sample and no
reference file is read.

  1. the two helpers: the factor of a stretch and the level it gives
  2. a genome whose arms differ in how often their sites are heterozygous,
     read with the table: every arm has its own level, the arms are read as
     balanced, and their rates lie closer to their own level than to one
  3. the same genome read without the table: one level, and the arms with
     fewer heterozygous sites read below it
  4. a table that says the same of every bin changes no table of a hypothesis
  5. bins that the table does not assess count as the sample
  6. without on-target sites the level of the sample is taken from the
     chromosomes, each held at the rate it would show at that level
"""
import json
import re
import sys
import tempfile
import types
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "bin"))
import copy_number_sim as sim  # noqa: E402
import copy_number_fit as fit  # noqa: E402
from copy_number_tables import read_table, write_table  # noqa: E402

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


bins = sim.synthetic_bins()
n_bins = len(bins["chrom"])
EVERY, BIAS = 5, 0.90
FLOOR, BALANCED, MEAN_HET = 0.007, 0.10, 0.22
MORE, FEWER = "chr1", "chr2"          # chromosomes whose sites are more, and less, often heterozygous
UP, DOWN = 1.25, 0.75


def on_target_rows(cn, minor, male, tf, seed, per_window=45, depth=60):
    """Read counts at the sites of one panel interval in every fifth bin, for the stated state."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(0, len(cn), EVERY):
        if bins["is_centromere_or_gap"][i]:
            continue
        ch = bins["chrom"][i]
        af = rng.uniform(0.2, 0.8, per_window)
        pos = np.sort(rng.choice(np.arange(1000, 200000), per_window, replace=False)) + int(bins["start"][i])
        u = rng.random(per_window)
        geno = np.where(u < (1 - af) ** 2, 0, np.where(u < (1 - af) ** 2 + 2 * af * (1 - af), 1, 2))
        if male and ch == "chrX":
            geno = np.where(u < af, 2, 0)
        q = ((1.0 - tf) + tf * minor[i]) / max(2.0 * (1.0 - tf) + tf * cn[i], 1e-9)
        side = rng.random(per_window) < 0.5
        share = np.where(geno == 0, 0.003, np.where(geno == 2, 0.997, np.where(side, q, 1.0 - q)))
        seen = BIAS * share / (BIAS * share + (1.0 - share))
        d = rng.poisson(depth, per_window)
        alt = rng.binomial(d, seen)
        for k in range(per_window):
            rows.append({"chrom": ch, "pos": int(pos[k]), "ref": "A", "alt": "G", "population_af": f"{af[k]:.4f}",
                         "window": f"W{i}", "arm": bins["arm"][i], "ref_reads": int(d[k] - alt[k]),
                         "alt_reads": int(alt[k])})
    return rows


def het_table(path, values, unassessed=()):
    rows = [{"chrom": bins["chrom"][i], "start": int(bins["start"][i]), "end": int(bins["end"][i]),
             "sites_of_the_list": 700, "sites_with_frequency": 690,
             "mean_expected_heterozygosity": "not assessed" if bins["chrom"][i] in unassessed else f"{values[i]:.5f}"}
            for i in range(n_bins)]
    write_table(path, list(rows[0].keys()), rows, notes=["constructed"])


def run(folder, name, two, male, seed, cn, minor, tf, table=None, on_target=True):
    counts = sim.simulate_counts(bins, cn, male, tf, seed, 320.0)
    paths = sim.write_inputs(folder, name, bins, counts, male, two)
    extra = []
    if on_target:
        sites = folder / f"{name}.cn_on_target_sites.tsv"
        rows = on_target_rows(cn, minor, male, tf, seed + 2)
        write_table(sites, list(rows[0].keys()), rows, notes=["simulated"])
        extra += ["--on-target-sites", str(sites)]
    if table:
        extra += ["--two-read-heterozygosity", str(table)]
    index = sim.run_fit(folder, name, paths, extra)
    d = [r for r in index if r["default"] == "yes"][0]
    return {"index": index, "default": d, "record": json.load(open(folder / f"{name}.cn_fit.json")),
            "arms": read_table(folder / f"{name}.cn_h{d['hypothesis']}.arms.tsv"),
            "segments": read_table(folder / f"{name}.cn_h{d['hypothesis']}.segments.tsv"),
            "calibration": {r["item"]: r for r in read_table(folder / f"{name}.cn_calibration.tsv")}}


def tables_of(folder, name):
    """Text of every table of every hypothesis, the index and the stretches, without the note lines."""
    out = {}
    for p in sorted(folder.glob(f"{name}.cn_*")):
        if p.name.endswith((".cn_calibration.tsv", ".cn_fit.json")) or not p.name.endswith((".tsv", ".txt")):
            continue
        out[p.name.replace(name, "S")] = "".join(ln for ln in open(p) if not ln.startswith("#")).replace(name, "S")
    return out


# ---- 1. the two helpers
holder = types.SimpleNamespace(has_two_het=True, two_sites=np.array([10, 30, 0]), two_het=np.array([1.2, 0.8, 5.0]))
check("the factor of a stretch is the mean over its two-read sites",
      abs(fit.Sample.two_read_factor(holder, np.arange(3)) - 0.9) < 1e-12)
check("a stretch with no two-read site counts as the sample", fit.Sample.two_read_factor(holder, np.array([2])) == 1.0)
holder.has_two_het = False
check("without the table every stretch counts as the sample", fit.Sample.two_read_factor(holder, np.arange(3)) == 1.0)
scorer = types.SimpleNamespace(anchors={"floor": 0.01, "balanced": 0.10})
level = fit.Scorer.level(scorer, 1.2)
check("the level of a stretch: the distance from the one-parent level times its factor",
      level["floor"] == 0.01 and abs(level["balanced"] - 0.118) < 1e-12, str(level))
check("a factor of one gives the level of the sample", fit.Scorer.level(scorer, 1.0)["balanced"] == 0.10)

male, tf = True, 0.8
cn = sim.copies(bins, male, {"chr7": 1})
minor = np.floor(cn / 2.0)
minor[bins["chrom"] == "chrX"] = 0
het = np.full(n_bins, MEAN_HET)
het[bins["chrom"] == MORE] *= UP
het[bins["chrom"] == FEWER] *= DOWN
# the rate of every bin at the level its own sites give
two = sim.simulate_two_read(bins, cn, minor, male, tf, 31, sites_per_bin=300.0, floor=FLOOR,
                            balanced=FLOOR + (BALANCED - FLOOR) * het / MEAN_HET)
auto = bins["chrom"] != "chrX"
mean_seen = float(np.sum(het[auto] * two[0][auto]) / np.sum(two[0][auto]))
TRUE_LEVEL = FLOOR + (BALANCED - FLOOR) * mean_seen / MEAN_HET          # the level of the sample as a whole


def arm_rows(result, chrom):
    return [r for r in result["arms"] if r["chrom"] == chrom]


def spreads(result):
    text = result["calibration"]["two-read balanced level of every stretch"]["statement"]
    m = re.search(r"spread ([0-9.]+) around one level, ([0-9.]+) around the level of each arm", text)
    return (float(m.group(1)), float(m.group(2))) if m else None


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    het_table(tmp / "het.tsv", het)

    # ---- 2. with the table
    w = run(tmp, "with", two, male, 30, cn, minor, tf, table=tmp / "het.tsv")
    floor = float(w["calibration"]["two-read one-parent level"]["value"])
    sample_level = float(w["calibration"]["two-read balanced level"]["value"])
    check("the record says that every stretch has its own level",
          w["record"]["two_read_level_per_stretch"] is True and w["record"]["two_read_heterozygosity_table"] == "het.tsv")
    check("the record names the state of the folder of the table",
          w["record"]["two_read_level_files"] == "not given")
    check("the calibration table says so", w["calibration"]["two-read balanced level of every stretch"]["value"] == "used")
    check("the level of the sample is found", abs(sample_level - TRUE_LEVEL) < 0.004, f"{sample_level} against {TRUE_LEVEL:.4f}")
    check("the lost chromosome is found, at its purity", "-7" in w["default"]["karyotype"]
          and abs(float(w["default"]["purity"]) - tf) < 0.05, f"{w['default']['karyotype']} {w['default']['purity']}")
    for chrom, factor in ((MORE, UP), (FEWER, DOWN), ("chr3", 1.0)):
        rows = arm_rows(w, chrom)
        want = floor + (sample_level - floor) * factor * MEAN_HET / mean_seen
        check(f"{chrom}: the level of each arm follows its sites",
              rows and all(abs(float(r["two_read_balanced_level"]) - want) < 0.0006 for r in rows),
              f"{[r['two_read_balanced_level'] for r in rows]} against {want:.4f}")
        check(f"{chrom}: the predicted rate of a balanced arm is its own level",
              all(abs(float(r["two_read_predicted"]) - float(r["two_read_balanced_level"])) < 0.0002 for r in rows),
              str([(r["two_read_predicted"], r["two_read_balanced_level"]) for r in rows]))
        check(f"{chrom}: read as balanced off target", all(r["reading_two_read"].startswith("balanced") for r in rows),
              str([r["reading_two_read"] for r in rows]))
        check(f"{chrom}: the share read off target is near one half",
              all(float(r["two_read_minor_share"]) >= 0.40 for r in rows), str([r["two_read_minor_share"] for r in rows]))
        check(f"{chrom}: the two readings agree", all(r["readings_agree"] == "agree" for r in rows),
              str([r["readings_agree"] for r in rows]))
    lost = arm_rows(w, "chr7")
    check("the lost chromosome is read as one parent off target",
          lost and all(r["reading_two_read"].startswith("one parent") for r in lost), str([r["reading_two_read"] for r in lost]))
    sp = spreads(w)
    check("the rates of the balanced arms lie closer to their own level than to one", sp is not None and sp[1] < 0.6 * sp[0], str(sp))
    check("every segment row carries its level", all(re.fullmatch(r"0\.\d{4}", r["two_read_balanced_level"]) for r in w["segments"]))
    check("no empty cell", all(v != "" for t in (w["arms"], w["segments"]) for r in t for v in r.values()))

    # ---- 3. without the table
    o = run(tmp, "without", two, male, 30, cn, minor, tf)
    check("without the table the record and the calibration table say so",
          o["record"]["two_read_level_per_stretch"] is False and o["record"]["two_read_heterozygosity_table"] == "not given"
          and o["calibration"]["two-read balanced level of every stretch"]["value"] == "not used")
    one = float(o["calibration"]["two-read balanced level"]["value"])
    check("one level for every arm", all(float(r["two_read_balanced_level"]) == one for r in o["arms"] if r["chrom"] != "chrX"),
          str(sorted({r["two_read_balanced_level"] for r in o["arms"]})))
    low = arm_rows(o, FEWER)
    check("the arms with fewer heterozygous sites read below it",
          all(float(r["two_read_minor_share"]) < 0.36 for r in low), str([r["two_read_minor_share"] for r in low]))
    check("and are read as balanced once they have their own level",
          all(float(a["two_read_minor_share"]) > float(b["two_read_minor_share"]) + 0.08
              for a, b in zip(arm_rows(w, FEWER), low)))
    check("the choice is the same with and without the table",
          o["default"]["karyotype"] == w["default"]["karyotype"] and o["default"]["purity"] == w["default"]["purity"],
          f"{o['default']['karyotype']} {o['default']['purity']} | {w['default']['karyotype']} {w['default']['purity']}")

    # ---- 4. a table that says the same of every bin
    het_table(tmp / "flat.tsv", np.full(n_bins, MEAN_HET))
    f = run(tmp, "flat", two, male, 30, cn, minor, tf, table=tmp / "flat.tsv")
    a, b = tables_of(tmp, "without"), tables_of(tmp, "flat")
    check("the same files", sorted(a) == sorted(b) and len(a) >= 5, f"{len(a)} {len(b)}")
    differing = [k for k in a if a[k] != b.get(k)]
    check("a table that says the same of every bin changes no table of a hypothesis", not differing, str(differing[:4]))
    check("and is still named as used", f["calibration"]["two-read balanced level of every stretch"]["value"] == "used")

    # ---- 5. bins that the table does not assess
    het_table(tmp / "gaps.tsv", het, unassessed=("chr3", FEWER))
    g = run(tmp, "gaps", two, male, 30, cn, minor, tf, table=tmp / "gaps.tsv")
    level_g = float(g["calibration"]["two-read balanced level"]["value"])
    check("an arm whose bins the table does not assess has the level of the sample",
          all(float(r["two_read_balanced_level"]) == level_g for r in arm_rows(g, "chr3") + arm_rows(g, FEWER)),
          str([r["two_read_balanced_level"] for r in arm_rows(g, "chr3")]))
    check("an arm that it assesses has its own", all(float(r["two_read_balanced_level"]) > level_g + 0.01 for r in arm_rows(g, MORE)))

    # ---- 6. without on-target sites
    nw = run(tmp, "nosites_with", two, male, 30, cn, minor, tf, table=tmp / "het.tsv", on_target=False)
    no = run(tmp, "nosites_without", two, male, 30, cn, minor, tf, on_target=False)
    lw = float(nw["calibration"]["two-read balanced level"]["value"])
    lo = float(no["calibration"]["two-read balanced level"]["value"])
    check("the level comes from the chromosomes", "highest group of chromosomes" in nw["calibration"]["two-read balanced level"]["statement"])
    check("with the table it is the level of the sample", abs(lw - TRUE_LEVEL) < 0.004, f"{lw} against {TRUE_LEVEL:.4f}")
    check("without it the chromosomes with more heterozygous sites draw it up", lo > lw + 0.004, f"{lo} against {lw}")
    check("the arms with fewer heterozygous sites are read as balanced with the table",
          all(r["reading_two_read"].startswith("balanced") for r in arm_rows(nw, FEWER)),
          str([r["reading_two_read"] for r in arm_rows(nw, FEWER)]))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
