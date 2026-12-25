#!/usr/bin/env python3
"""
test_copy_number_allele_stretches.py

Stretches of one minor share inside an arm (copy_number_fit.py: segment_arm,
allele_segments, refine_minor) and the readings of the alleles in the words of
the engine (reading_on_target, reading_two_read), on constructed genomes. No
real sample and no reference file is read.

  1. segment_arm on constructed likelihood rows: no cut where the rows agree,
     a cut where a run of rows holds another share, the cost of a cut and the
     least number of bins and sites of a stretch
  2. the readings: one parent, unequal, balanced, two to one not excluded,
     acquired or constitutional, too few sites
  3. a balanced genome: no cut, every arm one row, the tables as without the step
  4. one parent in part of an arm at unchanged copies, at three purities, in a
     genome that has lost one chromosome (so that the purity is estimable): the
     cut, the share, the minor copies of the part, the karyotype and both lines
  5. part of an arm lost: one row for the loss, read as one parent, and not
     worded as at unchanged copies
  6. one parent in part of an arm and no other change: the purity is not
     estimable, the state stays as it is, and the row says what was measured
  7. the stretches take no part in the choice: index and purity are the same
     with the cuts switched off by their cost
"""
import sys
import tempfile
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


rules = sim.rules()
bins = sim.synthetic_bins()
MB = 1_000_000
EVERY = 5          # one panel interval in every fifth bin
BIAS = 0.90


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


def state(male, whole=None, lost=(), one_parent=()):
    """Copies and minor copies per bin: whole chromosomes, parts lost, parts of one parent at two copies."""
    cn = sim.copies(bins, male, whole or {}, [(ch, s * MB, e * MB, 1.0) for ch, s, e in lost])
    minor = np.floor(cn / 2.0)
    for ch, s, e in one_parent:
        minor[(bins["chrom"] == ch) & (bins["start"] >= s * MB) & (bins["end"] <= e * MB)] = 0
    if male:
        minor[bins["chrom"] == "chrX"] = 0
    return cn, minor


def run(folder, name, cn, minor, male, tf, seed, rules_file=None):
    counts = sim.simulate_counts(bins, cn, male, tf, seed, 320.0)
    two = sim.simulate_two_read(bins, cn, minor, male, tf, seed + 1)
    paths = sim.write_inputs(folder, name, bins, counts, male, two)
    sites = folder / f"{name}.cn_on_target_sites.tsv"
    rows = on_target_rows(cn, minor, male, tf, seed + 2)
    write_table(sites, list(rows[0].keys()), rows, notes=["simulated"])
    extra = ["--on-target-sites", str(sites)]
    if rules_file:
        # run_fit names the rules of the repository first; the last --rules is the one read
        extra += ["--rules", str(rules_file)]
    index = sim.run_fit(folder, name, paths, extra)
    d = [r for r in index if r["default"] == "yes"][0]
    return {"index": index, "default": d,
            "segments": read_table(folder / f"{name}.cn_h{d['hypothesis']}.segments.tsv"),
            "arms": read_table(folder / f"{name}.cn_h{d['hypothesis']}.arms.tsv"),
            "stretches": read_table(folder / f"{name}.cn_allele_segments.tsv")}


# ---- 1. segment_arm
grid = np.linspace(0.0, 0.5, 101)
unread = grid < 0.05 - 1e-9


def rows_at(shares, weight=4.0):
    """One likelihood row per bin: a parabola with its top at the share given."""
    return np.array([-weight * 100.0 * (grid - s) ** 2 for s in shares])


same = fit.segment_arm(rows_at([0.5] * 12), np.full(12, 50), unread, 6.0, 40, 3)
check("rows that agree: one stretch", same == [(0, 11)], str(same))
two = fit.segment_arm(rows_at([0.5] * 6 + [0.2] * 6), np.full(12, 50), unread, 6.0, 40, 3)
check("a run of rows at another share: cut where it starts", two == [(0, 5), (6, 11)], str(two))
mid = fit.segment_arm(rows_at([0.5] * 4 + [0.2] * 4 + [0.5] * 4), np.full(12, 50), unread, 6.0, 40, 3)
check("a run in the middle: two cuts", mid == [(0, 3), (4, 7), (8, 11)], str(mid))
dear = fit.segment_arm(rows_at([0.5] * 6 + [0.2] * 6), np.full(12, 50), unread, 1e6, 40, 3)
check("a cut that costs more than it gains is not taken", dear == [(0, 11)], str(dear))
short = fit.segment_arm(rows_at([0.5] * 10 + [0.2] * 2), np.full(12, 50), unread, 6.0, 40, 3)
check("a run shorter than the least number of bins is no stretch of its own",
      all(b - a + 1 >= 3 for a, b in short), str(short))
few = fit.segment_arm(rows_at([0.5] * 6 + [0.2] * 6), np.full(12, 5), unread, 6.0, 40, 3)
check("a stretch holds the least number of sites", all((b - a + 1) * 5 >= 40 for a, b in few), str(few))
tiny = fit.segment_arm(rows_at([0.5, 0.2]), np.full(2, 50), unread, 6.0, 40, 3)
check("an arm too short to hold one stretch is given back whole", tiny == [(0, 1)], str(tiny))
low = fit.segment_arm(rows_at([0.5] * 6 + [0.02] * 3 + [0.0] * 3), np.full(12, 50), unread, 6.0, 40, 3)
check("shares below the one that is read are one level: no cut between them", low == [(0, 5), (6, 11)], str(low))

# ---- 2. the readings
anchors = {"floor": 0.01, "balanced": 0.10}


def ev_of(q, lo, hi, n=500):
    return {"on": (q, lo, hi), "unread": q < 0.05 - 1e-9, "n_on": n}


check("on target, too few sites", fit.reading_on_target({"on": None, "n_on": 12}, 2, 2, 0.8, rules).startswith("too few sites (12"))
check("on target, share not read at two copies: acquired or constitutional",
      fit.reading_on_target(ev_of(0.0, 0.0, 0.04), 2, 2, 0.8, rules) == "one parent (acquired or constitutional)")
check("on target, share not read at one copy: one parent, not worded as at unchanged copies",
      fit.reading_on_target(ev_of(0.0, 0.0, 0.04), 1, 2, 0.8, rules) == "one parent")
check("on target, one copy left with normal cells among them: one parent",
      fit.reading_on_target(ev_of(0.10, 0.09, 0.11), 1, 2, 0.89, rules) == "one parent")
check("on target, one parent at two copies in half the cells: one parent",
      fit.reading_on_target(ev_of(0.25, 0.23, 0.27), 2, 2, 0.5, rules) == "one parent (acquired or constitutional)")
check("on target, between one parent and balanced: unequal",
      fit.reading_on_target(ev_of(0.35, 0.33, 0.37), 2, 2, 0.9, rules) == "unequal")
check("on target, at one half: balanced",
      fit.reading_on_target(ev_of(0.49, 0.47, 0.50), 2, 2, 0.9, rules) == "balanced")
check("on target, within the detection limit of one half: balanced",
      fit.reading_on_target(ev_of(0.455, 0.44, 0.47), 2, 2, 0.9, rules) == "balanced")
check("on target, an interval that holds one half and the share of two to one: said",
      fit.reading_on_target(ev_of(0.42, 0.33, 0.50), 2, 2, 0.9, rules) == "balanced (two to one not excluded)")
check("two-read, too few sites", fit.reading_two_read(100, 9, 2, 2, 0.8, anchors, rules).startswith("too few sites (100"))
check("two-read, the one-parent level at two copies: acquired or constitutional",
      fit.reading_two_read(4000, 48, 2, 2, 0.95, anchors, rules) == "one parent (acquired or constitutional)")
check("two-read, the one-parent level at one copy", fit.reading_two_read(4000, 48, 1, 2, 0.95, anchors, rules) == "one parent")
check("two-read, above the balanced level by more than the spread between arms: balanced",
      fit.reading_two_read(600000, 63600, 2, 2, 1.0, anchors, rules) == "balanced")
check("two-read, at the balanced level: the spread between arms leaves two to one open",
      fit.reading_two_read(60000, 6000, 2, 2, 1.0, anchors, rules) == "balanced (two to one not excluded)")
check("two-read, below the balanced level and above one parent: unequal",
      fit.reading_two_read(60000, 4200, 2, 2, 1.0, anchors, rules) == "unequal")
check("two-read, few sites at the balanced level: two to one not excluded",
      fit.reading_two_read(300, 30, 2, 2, 0.6, anchors, rules) == "balanced (two to one not excluded)")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)

    # ---- 3. a balanced genome
    cn, minor = state(True, {"chr7": 1})
    flat = run(tmp, "bal", cn, minor, True, 0.80, 300)
    check("balanced genome: the default is the simulated genome", sim.line_of(flat["default"]) == "45,XY,-7",
          sim.line_of(flat["default"]))
    check("balanced genome: no cut", all(r["part"] == "whole arm" for r in flat["stretches"]),
          str([(r["chrom"], r["arm"]) for r in flat["stretches"] if r["part"] != "whole arm"]))
    check("balanced genome: one row per arm", len(flat["stretches"]) == len({(r["chrom"], r["arms"]) for r in flat["arms"]}))
    check("balanced genome: no row of the segment table is a part",
          all(r["allele_stretch"] == "whole" for r in flat["segments"]))
    check("balanced genome: the arms that are not lost read balanced",
          all(r["allelic_reading"] == "balanced" for r in flat["arms"] if r["chrom"] not in ("chr7", "chrX")),
          str({r["allelic_reading"] for r in flat["arms"]}))
    check("balanced genome: the lost chromosome reads one parent, not as at unchanged copies",
          all(r["allelic_reading"] == "one parent" for r in flat["arms"] if r["chrom"] == "chr7"),
          str([r["allelic_reading"] for r in flat["arms"] if r["chrom"] == "chr7"]))
    check("balanced genome: a single X is not read",
          all(r["allelic_reading"].startswith("not applicable") for r in flat["arms"] if r["chrom"] == "chrX"))
    check("no empty cell in the table of stretches",
          all(str(v) != "" for r in flat["stretches"] for v in r.values()))
    held = [r for r in flat["arms"] if r["chrom"] not in ("chr7", "chrX")]
    check("balanced genome: measured and predicted agree on every arm that is not a single X",
          all(r["measured_agrees_with_predicted"] == "agree" for r in flat["arms"] if r["chrom"] != "chrX"),
          str([(r["chrom"], r["arms"], r["measured_agrees_with_predicted"]) for r in flat["arms"]
               if r["measured_agrees_with_predicted"] != "agree"][:4]))
    check("balanced genome: major to minor as measured is near one on the arms that are not lost",
          all(1.0 <= float(r["allelic_ratio_measured"]) <= 1.3 for r in held),
          str(sorted({r["allelic_ratio_measured"] for r in held})[-3:]))
    check("balanced genome: the ratio has an interval that holds it",
          all(float(r["allelic_ratio_interval"].split(" ")[0]) <= float(r["allelic_ratio_measured"])
              <= float(r["allelic_ratio_interval"].split(" ")[-1]) for r in held if " to " in r["allelic_ratio_interval"])
          and any(" to " in r["allelic_ratio_interval"] for r in held))
    lost7 = [r for r in flat["arms"] if r["chrom"] == "chr7"]
    # one copy left in four cells of five, one of each in the fifth: a share of 0.2 / 1.2, five to one
    check("balanced genome: on the lost chromosome the ratio is that of one copy among the normal cells",
          all(4.0 <= float(r["allelic_ratio_measured"]) <= 6.5 for r in lost7),
          str([r["allelic_ratio_measured"] for r in lost7]))
    check("balanced genome: a single X has no ratio and no agreement to state",
          all(r["allelic_ratio_measured"] == "not assessed" and r["measured_agrees_with_predicted"].startswith("not applicable")
              for r in flat["arms"] if r["chrom"] == "chrX"))

    # ---- 4. one parent in part of an arm at unchanged copies, three purities
    for tf, seed in ((0.9, 310), (0.5, 320), (0.3, 330)):
        cn, minor = state(True, {"chr7": 1}, one_parent=[("chr3", 150, 198)])
        got = run(tmp, f"part{int(tf * 100)}", cn, minor, True, tf, seed)
        tag = f"one parent in part of an arm, purity {tf}"
        parts = [r for r in got["stretches"] if r["part"] == "part of arm"]
        check(f"{tag}: the arm is cut once", len(parts) == 2 and {r["chrom"] + r["arm"] for r in parts} == {"chr3q"},
              str([(r["chrom"], r["arm"], r["start"], r["end"]) for r in parts]))
        if len(parts) != 2:
            continue
        far = parts[1]
        check(f"{tag}: the cut lies within the distance between two panel intervals",
              abs(int(far["start"]) - 150 * MB) <= EVERY * MB, far["start"])
        check(f"{tag}: the table says how closely the cut is known",
              far["start_known_to_within_bp"].isdigit() and int(far["start_known_to_within_bp"]) <= (EVERY + 1) * MB
              and far["end_known_to_within_bp"].startswith("not applicable"), far["start_known_to_within_bp"])
        expected = (1.0 - tf) / 2.0
        share = far["on_target_minor_share"]
        check(f"{tag}: the share of the part", (share.startswith("below") and expected <= 0.05 + 1e-9)
              or (not share.startswith("below") and abs(float(share) - expected) <= 0.04), f"{share} against {expected:.3f}")
        check(f"{tag}: the share of the rest of the arm is near one half",
              abs(float(far["minor_share_of_rest_of_arm"]) - 0.5) <= 0.06, far["minor_share_of_rest_of_arm"])
        check(f"{tag}: no change of depth", abs(float(far["log2_difference_from_rest_of_arm"])) <= 0.05,
              far["log2_difference_from_rest_of_arm"])
        # the off-target sites are a second reading: at a high purity they read lower than the rest
        # of the arm; at a low one the spread between arms is larger than the shift, and the table
        # says "not different"
        against = far["two_read_against_rest_of_arm"]
        check(f"{tag}: the off-target sites of the part are set against the rest of the arm",
              against.startswith("lower") if tf >= 0.9 else against.split(" ")[0] in ("lower", "not"), against)
        cells = far["cells_of_one_parent_if_two_copies"]
        check(f"{tag}: the cells of one parent, were the copies two",
              cells.startswith("above") or abs(float(cells.split(" ")[0]) - tf) <= 0.08, cells)
        check(f"{tag}: the lost chromosome is in the default as before", "-7" in sim.line_of(got["default"])
              and sim.line_of(got["default"]).startswith("45,XY"), sim.line_of(got["default"]))
        check(f"{tag}: the purity", abs(float(got["default"]["purity"]) - tf) <= 0.06, got["default"]["purity"])
        rows3 = [r for r in got["segments"] if r["chrom"] == "chr3"]
        check(f"{tag}: the chromosome has a row for the short arm, one for each part of the long arm",
              len(rows3) == 3 and all(r["allele_stretch"].startswith("part") for r in rows3),
              str([(r["start"], r["end"], r["allele_stretch"]) for r in rows3]))
        last = rows3[-1]
        check(f"{tag}: the part holds two copies of one parent", last["major_to_minor"] == "2:0" and last["altered"] == "yes",
              last["major_to_minor"])
        check(f"{tag}: the rest holds one copy of each", all(r["major_to_minor"] == "1:1" for r in rows3[:-1]),
              str([r["major_to_minor"] for r in rows3]))
        check(f"{tag}: the part reads one parent, acquired or constitutional",
              last["allelic_reading"] == "one parent (acquired or constitutional)", last["allelic_reading"])
        check(f"{tag}: measured and predicted share agree", last["on_target_difference"] != "not assessed"
              and abs(float(last["on_target_difference"])) <= 0.05, last["on_target_difference"])
        check(f"{tag}: the row says that measured and predicted agree",
              last["measured_agrees_with_predicted"] == "agree", last["measured_agrees_with_predicted"])
        ratio = last["allelic_ratio_measured"]
        check(f"{tag}: major to minor as measured is what one parent gives among the normal cells",
              ratio.startswith("above") or abs(float(ratio) - (1.0 - expected) / expected) <= 0.35 * (1.0 - expected) / expected,
              f"{ratio} against {(1.0 - expected) / max(expected, 1e-9):.2f}")
        line = got["default"]["karyotype"]
        check(f"{tag}: the karyotype names the part and not the arm or the chromosome",
              "cnLOH(3q:" in line and "cnLOH(3q)" not in line and "cnLOH(3)" not in line, line)
        check(f"{tag}: the sequence-based line of ISCN is not asked for here and says so",
              got["default"]["iscn_sequence_based"] != "", got["default"]["iscn_sequence_based"])
        arm = [r for r in got["arms"] if r["chrom"] == "chr3" and r["arms"] == "q"][0]
        check(f"{tag}: the row of the arm says that it holds two stretches",
              "2 stretches of one minor share" in arm["flags"], arm["flags"])

    # ---- 5. part of an arm lost
    cn, minor = state(True, lost=[("chr5", 120, 181)])
    got = run(tmp, "lost", cn, minor, True, 0.70, 340)
    parts = [r for r in got["stretches"] if r["part"] == "part of arm"]
    check("part of an arm lost: the arm is cut once", len(parts) == 2 and {r["chrom"] + r["arm"] for r in parts} == {"chr5q"},
          str([(r["chrom"], r["arm"], r["start"], r["end"]) for r in parts]))
    if len(parts) == 2:
        check("part of an arm lost: the depth of the part is lower than that of the rest",
              float(parts[1]["log2_difference_from_rest_of_arm"]) < -0.2, parts[1]["log2_difference_from_rest_of_arm"])
    rows5 = [r for r in got["segments"] if r["chrom"] == "chr5"]
    check("part of an arm lost: the cut is taken at the change of copies, so the loss is one row",
          [r["total_copies"] for r in rows5].count("1") == 1 and len(rows5) <= 3,
          str([(r["start"], r["end"], r["total_copies"]) for r in rows5]))
    loss = [r for r in rows5 if r["total_copies"] == "1"]
    check("part of an arm lost: the row starts where the copies change", loss and int(loss[0]["start"]) == 120 * MB,
          str([r["start"] for r in loss]))
    check("part of an arm lost: one parent, not worded as at unchanged copies",
          loss and loss[0]["allelic_reading"] == "one parent" and loss[0]["major_to_minor"] == "1:0",
          str([(r["allelic_reading"], r["major_to_minor"]) for r in loss]))
    check("part of an arm lost: the karyotype writes the loss once and no part of one parent beside it",
          got["default"]["karyotype"].count("del(5q") == 1 and "cnLOH" not in got["default"]["karyotype"],
          got["default"]["karyotype"])

    # ---- 6. one parent in part of an arm and no other change
    cn, minor = state(True, one_parent=[("chr3", 160, 198)])
    alone = run(tmp, "alone", cn, minor, True, 0.9, 350)
    parts = [r for r in alone["stretches"] if r["part"] == "part of arm"]
    check("no other change: the cut is found all the same", len(parts) == 2 and parts[1]["chrom"] == "chr3",
          str([(r["chrom"], r["arm"]) for r in parts]))
    d = alone["default"]
    check("no other change: the purity is not estimable from copy number", d["purity"].startswith("not estimable"), d["purity"])
    rows3 = [r for r in alone["segments"] if r["chrom"] == "chr3"]
    check("no other change: the part has a row of its own", len(rows3) == 3, str(len(rows3)))
    if len(rows3) == 3:
        last = rows3[-1]
        check("no other change: the state stays one copy of each", last["major_to_minor"] == "1:1", last["major_to_minor"])
        check("no other change: the row says that measured and predicted differ",
              last["measured_agrees_with_predicted"] == "differ", last["measured_agrees_with_predicted"])
        check("no other change: the row says what was measured", last["allelic_reading"].startswith("one parent")
              and (last["on_target_minor_share"].startswith("below") or float(last["on_target_minor_share"]) <= 0.06),
              f"{last['allelic_reading']} {last['on_target_minor_share']}")
        check("no other change: and that it was cut by the stretches", "cut where the on-target minor share changes" in last["flags"],
              last["flags"])

    # ---- 7. the stretches take no part in the choice
    costly = tmp / "rules_no_cut.tsv"
    text = (REPO / "assets" / "copy_number_rules.tsv").read_text()
    row = [ln for ln in text.split("\n") if ln.startswith("allele_segment_penalty\t")]
    check("the rules table holds the cost of a cut once", len(row) == 1, str(len(row)))
    cells = row[0].split("\t")
    cells[1] = "1000000"
    costly.write_text(text.replace(row[0], "\t".join(cells)))
    cn, minor = state(True, {"chr7": 1}, one_parent=[("chr3", 150, 198)])
    with_cuts = run(tmp, "choice_a", cn, minor, True, 0.5, 320)
    without = run(tmp, "choice_b", cn, minor, True, 0.5, 320, costly)
    check("with the cost out of reach no arm is cut", all(r["part"] == "whole arm" for r in without["stretches"]))
    keep = ["hypothesis", "default", "rank_by_joint_penalty", "ploidy", "purity", "purity_interval", "joint_penalty",
            "depth_part", "allele_part", "on_target_part", "two_read_part", "allele_state_cost", "what_decided_the_default"]
    a = [[r[c] for c in keep] for r in with_cuts["index"]]
    b = [[r[c] for c in keep] for r in without["index"]]
    check("the index of hypotheses is the same with and without the cuts: penalties, purity and default", a == b,
          f"{a[:2]} {b[:2]}")
    check("without the cuts the part is not in the karyotype, with them it is",
          "cnLOH(3q:" in with_cuts["default"]["karyotype"] and "cnLOH" not in without["default"]["karyotype"],
          f"{with_cuts['default']['karyotype']} | {without['default']['karyotype']}")

print(f"test_copy_number_allele_stretches: {passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
