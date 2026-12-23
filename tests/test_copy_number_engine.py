#!/usr/bin/env python3
"""
test_copy_number_engine.py

The fit of the ploidy engine as ported (bin/copy_number_engine.py), before any
scoring of this pipeline.

Carried over from the add-on's tests at the commit of
assets/copy_number_port_source.tsv: the cases that push simulated read counts
through normalisation and fit
(tests/test_karyotype_hyperdiploid_and_complex_audit.py:
test_cases_a_b_c_and_tetrasomy_66chr_rules, cases a, a with two tetrasomies, b
and c; and the male with a gained X and the male without, of the test of the
sex-aware X). Karyotype, tumour fraction, sex, seed and depth are those of the
add-on's tests; the bin table is made here. What is held: the chromosome count
of the fit with the engine's lowest penalty.

  1. the six carried cases: autosomes of the lowest-penalty fit, tumour fraction
  2. eighteen fits; every starting ploidy is in the list of hypotheses
  3. the levels of the copy states, autosomes and the X of a male
  4. segments are runs of one state within a chromosome
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_engine as eng  # noqa: E402

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


rules = sim.rules()
bins = sim.synthetic_bins()
cnv = eng.cn_values(rules)
hyper = {c: 3 for c in ("chr4", "chr6", "chr10", "chr14", "chr17", "chr18", "chr21")}
CASES = [
    # name, male, tumour fraction, whole chromosomes, regions, seed, depth, autosomes expected
    ("51 chromosomes, three trisomies and a tetrasomy", True, 0.93,
     {"chr6": 3, "chr14": 3, "chr17": 3, "chr21": 4}, (), 101, 320.0, 49),
    ("52 chromosomes, two trisomies and two tetrasomies", True, 0.90,
     {"chr6": 3, "chr14": 3, "chr17": 4, "chr21": 4}, (), 102, 320.0, 50),
    ("51 chromosomes, five trisomies, female", False, 0.84,
     {"chr6": 3, "chr11": 3, "chr13": 3, "chr19": 3, "chr22": 3}, (), 104, 320.0, 49),
    ("46 chromosomes, a loss, a gain and a lost arm", True, 0.78,
     {"chr7": 1, "chr8": 3}, (("chr17", 0, 20_000_000, 1.0),), 105, 320.0, 44),
    ("54 chromosomes, seven trisomies and a gained X, male", True, 0.619, dict(hyper, chrX=2), (), 1076, 360.0, 51),
    ("46 chromosomes, male, nothing changed", True, 0.619, {}, (), 1077, 360.0, 44),
]
start_ploidies = rules.floats("fit_start_ploidies")
for name, male, tf, whole, regions, seed, depth, want in CASES:
    cn = sim.copies(bins, male, whole, regions)
    norm = sim.normalise(bins, sim.simulate_counts(bins, cn, male, tf, seed, depth), male)
    check(f"{name}: normalised", norm["status"] == "ok")
    v = norm["valid"] & (bins["chrom"] != "chrX")
    fits = eng.fit_grid(norm["log2_ratio"][v], bins["chrom"][v], rules)
    check(f"{name}: one fit per pair of starts", len(fits) == 18, str(len(fits)))
    hyps = eng.assemble_hypotheses(fits, rules)
    best = min(hyps, key=lambda h: h["engine_penalty_above_best"])
    ch = bins["chrom"][v]
    count = sum(int(round(cnv[np.bincount(best["states"][ch == c]).argmax()])) for c in sim.SHAPE_MB if c != "chrX")
    check(f"{name}: autosomes of the lowest-penalty fit", count == want, f"{count}, expected {want}")
    if whole or regions:
        check(f"{name}: tumour fraction", abs(best["tumor_fraction"] - tf) <= 0.05,
              f"{best['tumor_fraction']:.3f}, simulated {tf}")
    named = set()
    for h in hyps:
        named.update(s.split()[0] for s in h["starts"])
    check(f"{name}: every starting ploidy is listed", named == {f"{p:.2f}" for p in start_ploidies}, str(sorted(named)))
    check(f"{name}: at most six by penalty and one more per start",
          len(hyps) <= rules.i("max_ranked_solutions") + len(start_ploidies), str(len(hyps)))

# levels of the states
mu = eng.expected_log2_means(0.5, 2.0, rules)
check("one copy at half tumour cells", abs(mu[1] - np.log2(1.5 / 2.0)) < 1e-9, str(mu[1]))
check("two copies read zero at ploidy two", abs(mu[2]) < 1e-9)
check("three copies at half tumour cells", abs(mu[3] - np.log2(2.5 / 2.0)) < 1e-9)
mux = eng.expected_log2_means_x(0.5, 2.0, True, rules)
check("the single X of a male reads zero", abs(mux[1]) < 1e-9, str(mux[1]))
check("a gained X in a male", abs(mux[2] - np.log2(1.5)) < 1e-9, str(mux[2]))
check("a female X is read as an autosome",
      np.allclose(eng.expected_log2_means_x(0.3, 2.4, False, rules), eng.expected_log2_means(0.3, 2.4, rules)))

# segments
states = np.array([2, 2, 2, 1, 1, 2, 2, 3])
chroms = np.array(["chr1"] * 5 + ["chr2"] * 3, dtype=object)
check("segments stop at a change of state and at the end of a chromosome",
      eng.segments_of(states, chroms) == [(0, 2, 2), (3, 4, 1), (5, 6, 2), (7, 7, 3)], str(eng.segments_of(states, chroms)))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
