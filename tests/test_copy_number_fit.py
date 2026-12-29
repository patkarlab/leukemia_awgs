#!/usr/bin/env python3
"""
test_copy_number_fit.py

bin/copy_number_fit.py on simulated samples: the hypotheses, the joint penalty
of depth and alleles, the default and what decided it.

  1. depth alone, the six simulated genomes of test_copy_number_engine.py: the
     default is the simulated genome; where another reading gives the same
     depth, the output says that convention decided
  2. with two-read counts: the reading that depth cannot tell from the
     simulated one (every change doubled in half the cells; the mirror with one
     copy as the common state) is set behind, alleles among what set it there,
     and the purity is that of the simulation
  3. a flat genome: no altered segment, purity not estimable, the doubling
     listed as not distinguishable, the two-copy reading first
  4. a near-haploid genome and its doubling: not distinguishable, fewer copies
     first
  5. every hypothesis is a complete result: its own segment, arm and karyotype
     files; one default; what decided is never empty
  6. the stated blast percentage and DNA index change nothing
  7. the rule for exact multiples, and the shares that are not read
  8. the detection limit: a hypothesis whose changes all lie below it is not
     preferred over a reading with no change, by convention, and stays listed
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_fit as fit  # noqa: E402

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
hyper = {c: 3 for c in ("chr4", "chr6", "chr10", "chr14", "chr17", "chr18", "chr21")}
DOUBLING = "not distinguishable from the default: its exact doubling"


def default_of(index):
    rows = [r for r in index if r["default"] == "yes"]
    return rows[0] if len(rows) == 1 else None


def minor_copies(cn, male):
    """The most balanced state of every total, but one parent where one copy is left."""
    minor = np.floor(cn / 2.0)
    minor[cn == 3] = 1
    if male:
        minor[bins["chrom"] == "chrX"] = 0
    return minor


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # ---- 1. depth alone
    cases = [
        ("a51", True, 0.93, {"chr6": 3, "chr14": 3, "chr17": 3, "chr21": 4}, (), 101, 320.0, "51,XY,+6,+14,+17,+21,+21"),
        ("a52", True, 0.90, {"chr6": 3, "chr14": 3, "chr17": 4, "chr21": 4}, (), 102, 320.0,
         "52,XY,+6,+14,+17,+17,+21,+21"),
        ("b51", False, 0.84, {"chr6": 3, "chr11": 3, "chr13": 3, "chr19": 3, "chr22": 3}, (), 104, 320.0,
         "51,XX,+6,+11,+13,+19,+22"),
        ("c46", True, 0.78, {"chr7": 1, "chr8": 3}, (("chr17", 0, 20_000_000, 1.0),), 105, 320.0, "46,XY,-7,+8,del(17p)"),
        ("m54", True, 0.619, dict(hyper, chrX=2), (), 1076, 360.0, "54,XXY,+4,+6,+10,+14,+17,+18,+21"),
    ]
    kept = {}
    for name, male, tf, whole, regions, seed, depth, line in cases:
        cn = sim.copies(bins, male, whole, regions)
        counts = sim.simulate_counts(bins, cn, male, tf, seed, depth)
        kept[name] = (cn, counts, male, tf)
        index = sim.run_fit(tmp, name, sim.write_inputs(tmp, name, bins, counts, male))
        d = default_of(index)
        check(f"{name}, depth alone: one default", d is not None)
        check(f"{name}, depth alone: the default is the simulated genome", sim.line_of(d) == line, sim.line_of(d))
        check(f"{name}, depth alone: what decided is said and names no alleles",
              d["what_decided_the_default"] != "" and "alleles" not in d["what_decided_the_default"],
              d["what_decided_the_default"])
        check(f"{name}, depth alone: another reading gives the same depth, so convention decided",
              "convention" in d["what_decided_the_default"], d["what_decided_the_default"])
        check(f"{name}, depth alone: purity", abs(float(d["purity"]) - tf) <= 0.05, d["purity"])
        check(f"{name}: a file set per hypothesis",
              all((tmp / f"{name}.cn_h{r['hypothesis']}.{part}").exists() for r in index
                  for part in ("segments.tsv", "arms.tsv", "karyotype.json", "karyotype.txt")))
        check(f"{name}: every hypothesis says how it stands to the default",
              all(r["relation_to_default"] for r in index))

    # ---- 2. with two-read counts
    for name, line, other in (("c46", "46,XY,-7,+8,del(17p)", "46,XY,-7,-7,+8,+8,del(17p)"),
                              ("a51", "51,XY,+6,+14,+17,+21,+21", "29<1n>,XY,+6,+14,+17,+21,+21")):
        cn, counts, male, tf = kept[name]
        two = sim.simulate_two_read(bins, cn, minor_copies(cn, male), male, tf, seed=11)
        index = sim.run_fit(tmp, name + "_alleles", sim.write_inputs(tmp, name + "_alleles", bins, counts, male, two))
        d = default_of(index)
        check(f"{name}, with alleles: the default is the simulated genome", d is not None and sim.line_of(d) == line,
              sim.line_of(d) if d else "no default")
        check(f"{name}, with alleles: depth and alleles decided", "depth and alleles" in d["what_decided_the_default"],
              d["what_decided_the_default"])
        check(f"{name}, with alleles: purity", abs(float(d["purity"]) - tf) <= 0.04, d["purity"])
        rival = [r for r in index if sim.line_of(r) == other]
        check(f"{name}, with alleles: the reading of the same depth is listed", len(rival) >= 1,
              "; ".join(sim.line_of(r) for r in index))
        # at the purity that fits depth and alleles together best, the depth part may be worse too
        check(f"{name}, with alleles: and set behind, alleles among what set it there",
              all(r["relation_to_default"].startswith("set behind the default by")
                  and "alleles" in r["relation_to_default"].split("(")[0] for r in rival),
              "; ".join(r["relation_to_default"] for r in rival))

    # ---- 3. a flat genome
    for name, male, line, doubled in (("flat_male", True, "46,XY", "92<4n>,XXYY"), ("flat_female", False, "46,XX", "92<4n>,XXXX")):
        cn = sim.copies(bins, male, {})
        counts = sim.simulate_counts(bins, cn, male, 0.619, 1077, 360.0)
        two = sim.simulate_two_read(bins, cn, minor_copies(cn, male), male, 0.619, seed=12)
        index = sim.run_fit(tmp, name, sim.write_inputs(tmp, name, bins, counts, male, two))
        d = default_of(index)
        check(f"{name}: two copies first", d is not None and sim.line_of(d) == line, sim.line_of(d) if d else "none")
        check(f"{name}: purity not estimable", d["purity"] == "not estimable from copy number", d["purity"])
        check(f"{name}: no altered segment", "no altered segment" in d["karyotype"], d["karyotype"])
        check(f"{name}: convention decided", d["what_decided_the_default"].startswith("convention"),
              d["what_decided_the_default"])
        dbl = [r for r in index if sim.line_of(r) == doubled]
        check(f"{name}: the doubled reading is listed as not distinguishable",
              len(dbl) >= 1 and all(r["relation_to_default"] == DOUBLING for r in dbl),
              "; ".join(f"{sim.line_of(r)}: {r['relation_to_default']}" for r in index))
        check(f"{name}: no reading scores below the default by more than the band",
              all(float(r["joint_penalty"]) >= -rules.f("tie_band") for r in index),
              "; ".join(r["joint_penalty"] for r in index))
        check(f"{name}: no three- or four-copy reading scores below the default",
              all(float(r["joint_penalty"]) >= 0.0 for r in index if float(r["ploidy"]) > 2.5),
              "; ".join(f"{r['ploidy']}: {r['joint_penalty']}" for r in index))

    # ---- 4. near-haploid: most arms of one parent
    male, tf = True, 0.90
    whole = {c: 1 for c in sim.SHAPE_MB if c not in ("chr14", "chr18", "chr21", "chrX")}
    cn = sim.copies(bins, male, whole)
    counts = sim.simulate_counts(bins, cn, male, tf, 201, 320.0)
    two = sim.simulate_two_read(bins, cn, minor_copies(cn, male), male, tf, seed=13)
    index = sim.run_fit(tmp, "near_haploid", sim.write_inputs(tmp, "near_haploid", bins, counts, male, two))
    d = default_of(index)
    check("near-haploid: fewer copies first", d is not None and sim.line_of(d) == "27<1n>,XY,+14,+18,+21",
          sim.line_of(d) if d else "none")
    check("near-haploid: purity", abs(float(d["purity"]) - tf) <= 0.04, d["purity"])
    check("near-haploid: its doubling is listed as not distinguishable",
          any(r["relation_to_default"] == DOUBLING for r in index), "; ".join(r["relation_to_default"] for r in index))
    check("near-haploid: the doubling at the purity that gives the same depth",
          any(r["relation_to_default"] == DOUBLING and abs(float(r["purity"]) - tf / (2.0 - tf)) <= 0.04 for r in index),
          "; ".join(r["purity"] for r in index))

    # ---- 6. blast percentage and DNA index change nothing
    cn, counts, male, tf = kept["c46"]
    paths = sim.write_inputs(tmp, "c46_beside", bins, counts, male)
    plain = sim.run_fit(tmp, "c46_beside", paths)
    beside = sim.run_fit(tmp, "c46_beside", paths, extra=["--blast-percent", "20", "--dna-index", "1.50"])
    skip = ("stated_blast_percent", "flow_dna_index", "dna_index_statement")
    check("blast percentage and DNA index: every other cell of the index is the same",
          [{k: v for k, v in r.items() if k not in skip} for r in plain]
          == [{k: v for k, v in r.items() if k not in skip} for r in beside])
    check("blast percentage and DNA index: shown beside",
          all(r["stated_blast_percent"] == "20" and r["flow_dna_index"] == "1.50" for r in beside),
          beside[0]["stated_blast_percent"] + " " + beside[0]["flow_dna_index"])
    # the pipeline hands the blast percentage over through the environment, not on the command line
    os.environ["MADE_UP_STATED_VALUE"] = "20"
    from_env = sim.run_fit(tmp, "c46_beside", paths,
                           extra=["--blast-percent-env", "MADE_UP_STATED_VALUE", "--dna-index", "1.50"])
    check("blast percentage read from the environment: the same index as from the command line", from_env == beside)
    os.environ["MADE_UP_STATED_VALUE"] = "."
    no_value = sim.run_fit(tmp, "c46_beside", paths, extra=["--blast-percent-env", "MADE_UP_STATED_VALUE"])
    del os.environ["MADE_UP_STATED_VALUE"]
    not_set = sim.run_fit(tmp, "c46_beside", paths, extra=["--blast-percent-env", "MADE_UP_STATED_VALUE"])
    check("the sign for no value, and a variable that is not set: not given, and the index of a run without it",
          no_value == plain and not_set == plain and plain[0]["stated_blast_percent"] == "not given",
          plain[0]["stated_blast_percent"])
    try:
        sim.run_fit(tmp, "c46_beside", paths, extra=["--blast-percent", "20", "--blast-percent-env", "MADE_UP_STATED_VALUE"])
        refused = False
    except RuntimeError as exc:
        refused = "not both" in str(exc)
    check("both ways at once: refused", refused)
    sim.run_fit(tmp, "c46_beside", paths, extra=["--blast-percent", "20", "--dna-index", "1.50"])   # the files the next check reads
    summary = json.loads((tmp / "c46_beside.cn_fit.json").read_text())
    check("the summary names what decided", bool(summary.get("what_decided_the_default")), str(list(summary)[:12]))

    # ---- 8. the detection limit, on a simulated sample
    # three copies of every chromosome in one cell of twenty, one chromosome with four and two with two:
    # every shift is under 0.04 log2, yet at this depth the fit of that reading beats the reading with no change
    male, tf = True, 0.05
    whole = {c: 3 for c in sim.SHAPE_MB if c != "chrX"}
    whole.update({"chr19": 4, "chr21": 2, "chr22": 2})
    cn = sim.copies(bins, male, whole)
    counts = sim.simulate_counts(bins, cn, male, tf, 302, 6000.0)
    index = sim.run_fit(tmp, "below_limit", sim.write_inputs(tmp, "below_limit", bins, counts, male))
    d = default_of(index)
    low = [r for r in index if "every change below the detection limit" in r["largest_predicted_change"]]
    check("below the limit: the reading with no change is the default",
          d is not None and sim.line_of(d) == "46,XY" and d["purity"] == "not estimable from copy number",
          sim.line_of(d) if d else "none")
    check("below the limit: the reading with the small changes fits better and is listed",
          any(float(r["joint_penalty"]) < -rules.f("tie_band") for r in low),
          "; ".join(f"{sim.line_of(r)}: {r['joint_penalty']}" for r in index))
    check("below the limit: every such reading that would lead or tie says that convention holds it back",
          len(low) >= 1 and all("not preferred over the reading with no change" in r["relation_to_default"]
                                and "by convention" in r["relation_to_default"]
                                for r in low if float(r["joint_penalty"]) <= rules.f("tie_band")),
          "; ".join(r["relation_to_default"] for r in low))
    check("below the limit: what decided the default names the convention and those hypotheses",
          "convention" in d["what_decided_the_default"]
          and "every change below the detection limit" in d["what_decided_the_default"], d["what_decided_the_default"])
    check("below the limit: the reason names both limits",
          f"depth {rules.f('detection_limit_log2'):g} log2" in d["why"]
          and f"minor share {rules.f('detection_limit_minor_share'):g}" in d["why"], d["why"])
    check("below the limit: every such reading keeps its own files and can be selected",
          all((tmp / f"below_limit.cn_h{r['hypothesis']}.{part}").exists() for r in low
              for part in ("segments.tsv", "arms.tsv", "karyotype.json", "karyotype.txt")))
    check("the largest predicted change is written for every hypothesis of every sample of this test",
          all(r["largest_predicted_change"] for r in index)
          and d["largest_predicted_change"].startswith("none: no prediction"), d["largest_predicted_change"])
    # the same changes in most of the cells lie above the limit: the rule holds nothing back
    counts = sim.simulate_counts(bins, sim.copies(bins, male, {"chr19": 3, "chr21": 1}), male, 0.60, 303, 320.0)
    index = sim.run_fit(tmp, "above_limit", sim.write_inputs(tmp, "above_limit", bins, counts, male))
    d = default_of(index)
    check("above the limit: the changed reading is the default", d is not None and sim.line_of(d) == "46,XY,+19,-21",
          sim.line_of(d) if d else "none")
    check("above the limit: its largest change says so",
          d["largest_predicted_change"].endswith("above the detection limit"), d["largest_predicted_change"])
    check("above the limit: no hypothesis is held back by the detection limit",
          "detection limit" not in d["what_decided_the_default"]
          and not any("not preferred over the reading with no change" in r["relation_to_default"] for r in index),
          d["what_decided_the_default"])

# ---- 8. the detection limit, the rule itself
def scored_h(joint, flat=False, below=False, changes=0, ploidy=2.0):
    return {"raw": {"joint": joint}, "flat": flat, "below_limit": below, "changes_from_normal": changes,
            "implied_ploidy": ploidy}


no_multiple = lambda g, h: 0  # noqa: E731
band = rules.f("tie_band")
small, none_, doubled_none = scored_h(0.0, below=True, changes=23, ploidy=3.0), scored_h(13.7, flat=True), \
    scored_h(13.7, flat=True, changes=46, ploidy=4.0)
default, tied, held = fit.choose_default([small, none_, doubled_none], band, no_multiple)
check("the rule: a reading below the limit with the lowest penalty is not the default where a reading with no "
      "change is listed", default is none_ and held == [small] and not any(t is small for t in tied))
default, tied, held = fit.choose_default([small, scored_h(20.0, changes=3)], band, no_multiple)
check("the rule: with no reading with no change in the list, nothing is held back", default is small and held == [])
large = scored_h(0.0, changes=23, ploidy=3.0)
default, tied, held = fit.choose_default([large, none_], band, no_multiple)
check("the rule: a reading above the limit is chosen by its penalty as before", default is large and held == [])
seen = scored_h(3.0, changes=2)
default, tied, held = fit.choose_default([small, seen, scored_h(20.0, flat=True)], band, no_multiple)
check("the rule: a reading above the limit that beats the reading with no change is the default; the one below "
      "the limit is still held back", default is seen and held == [small])
near, lowest = scored_h(2.0, below=True, changes=5), scored_h(0.0, flat=True)
default, tied, held = fit.choose_default([near, lowest], band, no_multiple)
check("the rule: a reading below the limit within the band of the reading with no change is held back too",
      default is lowest and held == [near])

# the shifts a hypothesis predicts
s_chrom = np.array(["chr1"] * 60 + ["chr2"] * 30 + ["chrX"] * 10, dtype=object)
s_sample = SimpleNamespace(is_auto=s_chrom != "chrX", is_x=s_chrom == "chrX", male=True)
s_scorer = SimpleNamespace(cnv=np.arange(7, dtype=float), scored=s_chrom != "chrX")


def shifts(purity, auto_totals, share=0.5, x_total=1, evidence=1):
    states = np.array([auto_totals[0]] * 60 + [auto_totals[1]] * 30 + [x_total] * 10)
    h = {"flat": False, "purity": purity, "states_all": states,
         "regions": [(0, 59, auto_totals[0]), (60, 89, auto_totals[1]), (90, 99, x_total)],
         "assignment": [{"share": share, "n_on": 0, "n2": evidence}]}
    return fit.predicted_shifts(s_sample, s_scorer, h)


d5, q5 = shifts(0.05, (3, 4), share=1.0 / 2.05)
check("the shifts: one copy more on a base of three in one cell of twenty is 0.035 log2",
      abs(d5 - np.log2((1.9 + 0.2) / (1.9 + 0.15))) < 1e-9 and d5 < rules.f("detection_limit_log2"), str(d5))
check("the shifts: its minor share is 0.012 from one half", abs(q5 - (0.5 - 1.0 / 2.05)) < 1e-9
      and q5 < rules.f("detection_limit_minor_share"), str(q5))
d80, q80 = shifts(0.80, (2, 1), share=0.2 / 1.2)
check("the shifts: one copy lost in four cells of five is 0.74 log2 and a third from one half",
      abs(d80 - abs(np.log2(1.2 / 2.0))) < 1e-9 and abs(q80 - (0.5 - 0.2 / 1.2)) < 1e-9
      and d80 > rules.f("detection_limit_log2") and q80 > rules.f("detection_limit_minor_share"), f"{d80} {q80}")
check("the shifts: a change on X takes no part", shifts(0.05, (2, 2), x_total=2)[0] == 0.0)
check("the shifts: a share with no allele evidence takes no part", shifts(0.80, (2, 2), share=0.1, evidence=0)[1] == 0.0)
check("the shifts: a reading whose predictions do not depend on the purity predicts none",
      fit.predicted_shifts(s_sample, s_scorer, {"flat": True}) == (0.0, 0.0))

# ---- 7. exact multiples; shares that are not read
chrom = np.array(["chr1"] * 20 + ["chr2"] * 20, dtype=object)
scorer = SimpleNamespace(cnv=np.arange(7, dtype=float), scored=np.ones(40, dtype=bool), min_bins=5,
                         s=SimpleNamespace(chrom=chrom))


def hyp(total, minor):
    return {"states_all": np.asarray(total), "minor_all": np.asarray(minor)}


one = hyp([1] * 20 + [2] * 20, [0] * 20 + [1] * 20)
check("a genome and the same genome doubled", fit.multiple_of(one, hyp([2] * 20 + [4] * 20, [0] * 20 + [2] * 20), scorer) == 2)
check("a genome and the same genome tripled", fit.multiple_of(one, hyp([3] * 20 + [6] * 20, [0] * 20 + [3] * 20), scorer) == 3)
check("twice the copies but both parents kept is not a doubling",
      fit.multiple_of(one, hyp([2] * 20 + [4] * 20, [1] * 20 + [2] * 20), scorer) == 0)
check("an odd count somewhere is not a doubling",
      fit.multiple_of(one, hyp([2] * 20 + [4] * 14 + [3] * 6, [0] * 20 + [2] * 14 + [1] * 6), scorer) == 0)
edge = hyp([2] * 17 + [4] * 23, [0] * 17 + [2] * 23)
check("the edge of a segment three bins apart is still a doubling", fit.multiple_of(one, edge, scorer) == 2)
check("two copies and three copies are no multiple", fit.multiple_of(hyp([2] * 40, [1] * 40), hyp([3] * 40, [1] * 40), scorer) == 0)
q_grid = np.linspace(0.0, 0.5, 101)
unread = fit.unread_shares(q_grid, rules)
check("the shares below the two-group limit are the unread ones",
      float(q_grid[unread].max()) < rules.f("two_groups_min_share") <= float(q_grid[~unread].min()))
curve = -((q_grid - 0.01) ** 2) * 1e4
level = fit.level_unread(curve[None, :], unread)[0]
check("below the limit every share gets the best likelihood below it",
      np.allclose(level[unread], curve[unread].max()) and np.allclose(level[~unread], curve[~unread]))
cf = fit.cell_fraction_from_depth(np.log2(1.22 / 2.0), 100, 0.03, 1, 2, 0.78)
check("cell fraction of a loss in all tumour cells is the purity", abs(cf[0] - 0.78) < 0.01, str(cf))

# ------------------------------------------------- the single X of a male, not at one level
import copy_number_karyotype as karyo  # noqa: E402

kb = sim.synthetic_bins()
k_sample = SimpleNamespace(chrom=kb["chrom"], start=kb["start"], end=kb["end"], arm=kb["arm"],
                           x_name=rules.s("sex_x_chromosome"), male=True, sex="male")
k_x = np.where(kb["chrom"] == k_sample.x_name)[0]
k_gained = k_x[int(len(k_x) * 0.6):]                      # the last two fifths of X, all on the long arm
k_classes, k_lesions = karyo.read_classes(sim.CLASSES), karyo.read_lesions(sim.LESIONS)
k_complement = karyo.read_sex_complement(sim.COMPLEMENT)
k_out = {}
# copies of the genome, copies of most of X. The table of sex complements gives a male cell one X where the
# genome holds two copies, and two X where it holds three or four.
k_cases = [(2, 1), (2, 2), (3, 1), (3, 2), (3, 3), (4, 2)]
for k_base, k_level in k_cases:
    k_states = np.full(len(kb["chrom"]), k_base, dtype=np.int64)
    k_states[k_x] = k_level
    k_states[k_gained] = 2 * k_level
    k_h = {"states_all": k_states, "minor_all": np.where(kb["chrom"] == k_sample.x_name, -1, k_base // 2),
           "baseline_state": k_base, "flat": False, "id": k_base, "altered_long_segments": 1}
    k_out[(k_base, k_level)] = karyo.describe(k_sample, k_h, [], SimpleNamespace(cnv=np.arange(7, dtype=float)),
                                   k_classes, k_lesions, rules, k_complement)
k_x_labels = {b: [(a["label"], a["kind"], a["copies_changed"]) for a in o["abnormalities"] if a["chrom"] == k_sample.x_name]
              for b, o in k_out.items()}
check("all of the gained part lies on the long arm in this test", set(kb["arm"][k_gained]) == {"q"})
k_part = {b: [v for v in vs if v[0].startswith("gain(Xq")] for b, vs in k_x_labels.items()}
k_whole = {b: [v for v in vs if v[0] == "+X"] for b, vs in k_x_labels.items()}
k_lost = {b: [v for v in vs if v[0] == "-X"] for b, vs in k_x_labels.items()}
check("a single X with a gained part: the part is written once, as a gain of the copies added to the count of "
      "the sex string",
      all(len(v) == 1 and v[0][1] == "gain" and v[0][2] == b[1] for b, v in k_part.items()), str(k_x_labels))
check("an X counted above the copies that the table of sex complements gives a male cell is in the list as one "
      "whole gain, an X counted below them as one whole loss, and only then",
      {b: (len(k_whole[b]), len(k_lost[b])) for b in k_cases}
      == {(2, 1): (0, 0), (2, 2): (1, 0), (3, 1): (0, 1), (3, 2): (0, 0), (3, 3): (1, 0), (4, 2): (0, 0)}
      and all(len(k_part[b]) + len(k_whole[b]) + len(k_lost[b]) == len(v) for b, v in k_x_labels.items()),
      str(k_x_labels))
check("the line shows the X counted in the sex string and does not write them a second time",
      all("+X" not in o["line"] and "-X" not in o["line"] for o in k_out.values()),
      str([o["line"] for o in k_out.values()]))
check("the count holds the X counted and the Y of the table",
      [k_out[b]["chromosomes"] for b in k_cases] == [46, 47, 68, 69, 70, 92],
      str([o["chromosomes"] for o in k_out.values()]))
check("the record carries the complement expected at its level",
      [k_out[b]["sex_complement_expected"] for b in k_cases] == ["XY", "XY", "XXY", "XXY", "XXY", "XXYY"]
      and [(k_out[b]["x_copies_expected"], k_out[b]["y_copies_expected"]) for b in k_cases]
      == [(1, 1), (1, 1), (2, 1), (2, 1), (2, 1), (2, 2)], str([o["sex_complement_expected"] for o in k_out.values()]))
check("the same part has the same label under two, three and four copies of the genome",
      len({v[0][0] for v in k_part.values() if v}) == 1, str(k_x_labels))
check("no change is written with no copy changed",
      all(a["copies_changed"] > 0 for o in k_out.values() for a in o["abnormalities"]))
check("the sex string shows the X that was counted",
      [k_out[b]["sex_chromosomes"] for b in k_cases] == ["XY", "XXY", "XY", "XXY", "XXXY", "XXYY"],
      str([o["sex_chromosomes"] for o in k_out.values()]))

# ------------------------------------------------- a part in another state inside a chromosome changed as a whole
p_sample = SimpleNamespace(chrom=kb["chrom"], start=kb["start"], end=kb["end"], arm=kb["arm"],
                           x_name=rules.s("sex_x_chromosome"), male=False, sex="female")
p_states = np.full(len(kb["chrom"]), 2, dtype=np.int64)
p_minor = np.ones(len(kb["chrom"]), dtype=np.int64)
p_min = rules.i("min_segment_bins")


def arm_bins(chrom, arm):
    return np.where((kb["chrom"] == chrom) & (kb["arm"] == arm))[0]


c4 = np.where(kb["chrom"] == "chr4")[0]
p_minor[c4] = 0                                           # chromosome 4: two copies of one parent ...
lost4 = arm_bins("chr4", "p")[:20]
p_states[lost4] = 1                                       # ... with the first 20 Mb at one copy
c9 = np.where(kb["chrom"] == "chr9")[0]
p_states[c9] = 3                                          # chromosome 9: gained as a whole ...
more9 = arm_bins("chr9", "q")[10:22]
p_states[more9] = 4                                       # ... with 12 Mb at one copy more
p_minor[more9] = 2
short9 = arm_bins("chr9", "q")[40:40 + p_min - 2]
p_states[short9] = 2                                      # ... and a run shorter than a listed segment
c13 = np.where(kb["chrom"] == "chr13")[0]
p_states[c13] = 1                                         # chromosome 13: lost as a whole, nothing else
p_minor[c13] = 0
part2 = arm_bins("chr2", "q")[30:45]
p_states[part2] = 1                                       # chromosome 2: unchanged, with a part lost
p_minor[part2] = 0
check("the parts of the test leave each chromosome in one state over at least the share of the rule",
      all(float(np.mean(p_states[c] == m)) >= rules.f("whole_chromosome_min_share")
          for c, m in ((c4, 2), (c9, 3), (c13, 1))))
p_h = {"states_all": p_states, "minor_all": p_minor, "baseline_state": 2, "flat": False, "id": 1,
       "altered_long_segments": 5}
p_out = karyo.describe(p_sample, p_h, [], SimpleNamespace(cnv=np.arange(7, dtype=float)), k_classes, k_lesions, rules,
                       k_complement)
by_chrom = {}
for a in p_out["abnormalities"]:
    by_chrom.setdefault(a["chrom"], []).append((a["label"].split(":")[0], a["kind"], a["scope"], a["total_copies"],
                                                a["copies_changed"], a["bins"]))
check("a chromosome of one parent with a part at one copy: both are written, the part as a loss of one copy",
      by_chrom.get("chr4") == [("cnLOH(4)", "one parent", "whole", 2, 1, len(c4)),
                               ("del(4p", "loss", "part of arm", 1, 1, 20)], str(by_chrom.get("chr4")))
check("a chromosome gained as a whole with a part gained further: the part is written against the copies of the "
      "chromosome, the short run is not",
      by_chrom.get("chr9") == [("+9", "gain", "whole", 3, 1, len(c9)), ("gain(9q", "gain", "part of arm", 4, 1, 12)],
      str(by_chrom.get("chr9")))
check("a chromosome lost as a whole with no other state: one change", by_chrom.get("chr13") ==
      [("-13", "loss", "whole", 1, 1, len(c13))], str(by_chrom.get("chr13")))
check("a part lost in a chromosome that is not changed as a whole is written as before",
      by_chrom.get("chr2") == [("del(2q", "loss", "part of arm", 1, 1, 15)], str(by_chrom.get("chr2")))
check("the line holds the parts behind their chromosome",
      "cnLOH(4),del(4p:" in p_out["line"] and "+9,gain(9q:" in p_out["line"], p_out["line"])
check("the count of chromosomes is not changed by the parts", p_out["chromosomes"] == 46, str(p_out["chromosomes"]))

# ------------------------------------------------- the count, and what each change is written against
x_chrom = rules.s("sex_x_chromosome")


def described(changes, male=False, base=2):
    states = np.full(len(kb["chrom"]), base, dtype=np.int64)
    minors = np.full(len(kb["chrom"]), base // 2, dtype=np.int64)
    for where, copies, minor in changes:
        states[where] = copies
        minors[where] = minor
    s = SimpleNamespace(chrom=kb["chrom"], start=kb["start"], end=kb["end"], arm=kb["arm"], x_name=x_chrom, male=male,
                        sex="male" if male else "female")
    h = {"states_all": states, "minor_all": minors, "baseline_state": base, "flat": False, "id": 1,
         "altered_long_segments": len(changes)}
    return karyo.describe(s, h, [], SimpleNamespace(cnv=np.arange(7, dtype=float)), k_classes, k_lesions, rules,
                          k_complement)


def written(o):
    return [(a["label"].split(":")[0], a["scope"], a["kind"], a["total_copies"], a["copies_changed"])
            for a in o["abnormalities"]]


def count_from_list(o, male, base):
    # the count expected, plus and minus the whole-chromosome changes of the list
    n = 22 * base + sum(karyo.sex_copies(k_complement, base, "male" if male else "female"))
    return n + sum((1 if a["kind"] == "gain" else -1) * a["copies_changed"] for a in o["abnormalities"]
                   if a["scope"] == "whole" and a["kind"] in ("gain", "loss"))


q7 = arm_bins("chr7", "q")
all_x = np.where(kb["chrom"] == x_chrom)[0]
c_cases = [   # what is changed; male; copies of the genome; then the count, the sex string and the list expected
    ("a short arm lost up to the centromere", [(arm_bins("chr17", "p"), 1, 0)], False, 2,
     46, "XX", [("del(17p)", "arm", "loss", 1, 1)]),
    ("a short arm lost up to two bins before the centromere", [(arm_bins("chr17", "p")[:-2], 1, 0)], False, 2,
     46, "XX", [("del(17p)", "arm", "loss", 1, 1)]),
    ("a long arm lost up to the centromere", [(arm_bins("chr17", "q"), 1, 0)], False, 2,
     46, "XX", [("del(17q)", "arm", "loss", 1, 1)]),
    ("most of an arm lost and a long part of it left at the copies of the chromosome",
     [(arm_bins("chr1", "p")[:102], 1, 0)], False, 2, 46, "XX", [("del(1p", "part of arm", "loss", 1, 1)]),
    ("no X left in a sample that is not male", [(all_x, 0, 0)], False, 2,
     44, "no X", [("-X", "whole", "loss", 0, 2)]),
    ("a long arm gained", [(arm_bins("chr17", "q"), 3, 1)], False, 2,
     46, "XX", [("gain(17q)", "arm", "gain", 3, 1)]),
    ("one arm lost and the other gained", [(arm_bins("chr17", "p"), 1, 0), (arm_bins("chr17", "q"), 3, 1)], False, 2,
     46, "XX", [("del(17p)", "arm", "loss", 1, 1), ("gain(17q)", "arm", "gain", 3, 1)]),
    ("both arms gained, one of them by a copy more", [(arm_bins("chr5", "p"), 4, 2), (arm_bins("chr5", "q"), 3, 1)],
     False, 2, 47, "XX", [("+5", "whole", "gain", 3, 1), ("gain(5p)", "arm", "gain", 4, 1)]),
    ("a short arm and the near half of the long arm lost",
     [(arm_bins("chr7", "p"), 1, 0), (q7[:len(q7) // 2], 1, 0)], False, 2,
     45, "XX", [("-7", "whole", "loss", 1, 1), ("gain(7q", "part of arm", "gain", 2, 1)]),
    ("at three copies, one arm at one copy and the other at two",
     [(arm_bins("chr17", "p"), 1, 0), (arm_bins("chr17", "q"), 2, 1)], False, 3,
     68, "XXX", [("-17", "whole", "loss", 2, 1), ("del(17p)", "arm", "loss", 1, 1)]),
    ("an arm gained with a part of it at a copy more",
     [(arm_bins("chr1", "q"), 3, 1), (arm_bins("chr1", "q")[20:32], 4, 2)], False, 2,
     46, "XX", [("gain(1q)", "arm", "gain", 3, 1), ("gain(1q", "part of arm", "gain", 4, 1)]),
    ("an arm from one parent and the other arm gained",
     [(arm_bins("chr9", "p"), 2, 0), (arm_bins("chr9", "q"), 3, 1)], False, 2,
     46, "XX", [("cnLOH(9p)", "arm", "one parent", 2, 1), ("gain(9q)", "arm", "gain", 3, 1)]),
    ("the long arm of X lost in a female", [(arm_bins(x_chrom, "q"), 1, 0)], False, 2,
     46, "XX", [("del(Xq)", "arm", "loss", 1, 1)]),
    ("the long arm of the single X of a male gained", [(all_x, 1, 0), (arm_bins(x_chrom, "q"), 2, 0)], True, 2,
     46, "XY", [("gain(Xq)", "arm", "gain", 2, 1)]),
]
c_out = []
for c_name, c_changes, c_male, c_base, c_count, c_sex, c_want in c_cases:
    c_o = described(c_changes, c_male, c_base)
    c_out.append((c_o, c_male, c_base))
    check(f"{c_name}: the count, the sex string and the changes written",
          (c_o["chromosomes"], c_o["sex_chromosomes"], written(c_o)) == (c_count, c_sex, c_want),
          f"{c_o['line']} {written(c_o)}")
c_named = next(o for (o, _m, _b), c in zip(c_out, c_cases) if c[0].startswith("a short arm and the near half"))
check("a chromosome counted as lost carries the names that the table gives its loss",
      c_named["abnormalities"][0]["label"] == "-7" and c_named["abnormalities"][0]["named_lesion"] != "none",
      str(c_named["abnormalities"][0]))
c_every = c_out + [(k_out[b], True, b[0]) for b in k_cases] + [(p_out, False, 2)]
check("in every karyotype of this test the count is the count expected plus and minus the whole-chromosome "
      "changes of its list",
      all(o["chromosomes"] == count_from_list(o, male, base) for o, male, base in c_every),
      str([(o["line"], count_from_list(o, male, base)) for o, male, base in c_every
           if o["chromosomes"] != count_from_list(o, male, base)]))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
