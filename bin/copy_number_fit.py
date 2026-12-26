#!/usr/bin/env python3
"""
copy_number_fit.py

Ploidy, purity and copy states of one sample, as a set of hypotheses that are
each a complete result. A port of the fit of the SPARSH multiome ploidy engine
(source file, lines and commit of every ported function are in
assets/copy_number_port_source.tsv) with a different way of choosing:

  the fit       as written: a hidden Markov model over the bins, started from
                every pair of the starting ploidies and normal fractions of
                the rules table;
  hypotheses    the distinct solutions by the engine's penalty, plus the best
                fit of every starting ploidy; starts that reach the same
                solution are shown once with every start named;
  joint penalty depth part + allele part (+ one parameter where the predictions depend
                on the purity), all printed. Every hypothesis is scored on the same
                bins and the same sites: those of the bins that lie in a segment of
                at least min_segment_bins under every hypothesis.
                Depth: those bins under the hypothesis's states, with its own
                purity, offset and noise width.
                Alleles: the on-target read counts and the off-target two-read
                counts at the minor-allele share that the hypothesis predicts for
                each segment. Minor copies are chosen per segment to fit best; a
                state other than the most balanced one of its total pays the log
                of the segment's independent readings. The on-target likelihood is
                divided by the sample's design effect, because sites that the same
                reads cover are not independent readings, and the spread of the
                heterozygous sites is fitted again for every hypothesis.
  purity        the purity of a hypothesis is fitted to depth and alleles together.
                Where no prediction of a hypothesis depends on the purity it has
                none: "not estimable from copy number".
  default       the lowest joint penalty. Hypotheses within tie_band of it, and exact
                multiples of those (the same genome doubled or tripled, which predicts the
                same depth and the same allele shares at another purity), are not
                distinguishable; among them the one with the fewest copies gained or lost
                against a normal genome (summed over the arms), then the lowest ploidy, is
                written first by convention. Every output says what decided: depth and
                alleles, depth alone, or convention.
  detection     a hypothesis whose changes all lie below the detection limit is not
  limit         preferred over a reading with no change: where the list holds such a
                reading, the hypothesis takes no part in the choice of the default. Its
                changes are the shifts it predicts, at its purity, on the segments that
                take part in the choice: in depth, a segment against the middle of the
                scored bins (detection_limit_log2); in alleles, the minor share of a
                region with allele evidence against one half
                (detection_limit_minor_share). The index writes the largest shift of
                every hypothesis and says "by convention" where the rule held one back;
                the hypothesis stays listed and can be selected.
  one parent    below the share at which heterozygous sites form two groups, the reads of
                the minor allele cannot be told from reads in error: such a region is read
                as of one parent from the deficit of heterozygous sites, and its share is
                not read.
  inside an arm the on-target sites of every arm are cut into stretches of one minor share,
                with no depth and no hypothesis: the cut that fits the read counts best,
                every cut paying allele_segment_penalty, every stretch holding at least
                allele_segment_min_bins bins with sites and on_target_min_region_sites
                sites; neighbouring stretches whose shares differ by less than
                detection_limit_minor_share are one. The stretches are a table of their
                own. They take no part in the penalty of a hypothesis, in its purity or
                in the choice of the default. After the choice, where a stretch of one
                copy state holds more than one of them, the minor copies of every part
                are chosen as the allele part chooses them, at the purity of the
                hypothesis; the segment table then has one row per part, and a part of
                one parent at unchanged copies is written into the karyotype.
  readings      every row of the segment and arm tables says, in the words of the
                engine, how its alleles read: balanced, unequal, one parent, with
                "two to one not excluded" where the interval holds both, and "acquired
                or constitutional" for one parent at the copies of a normal cell. One
                reading is made from the on-target share and one from the two-read rate;
                both are facts beside the state and decide nothing. Beside them stand
                the ratio of major to minor in the sample as it was sequenced, from the
                on-target share, and whether what was measured is what the hypothesis
                predicts: the predicted share lies in the interval of the measured one or
                no further from it than detection_limit_minor_share (off target, where
                no on-target share was read: the predicted rate lies in the interval of
                the measured one, widened by the spread between arms).

The stated blast percentage and the flow DNA index are written beside the
result and are passed to no rule. In the pipeline the blast percentage is
read from the environment (--blast-percent-env names the variable), so that
it is on no command line and in no task script.

Known limits
  - a change of the minor share of part of an arm is found only where bins with
    on-target sites lie in it, and its ends only as closely as those bins lie;
    it does not move the purity or the choice of the default;
  - a hypothesis whose purity is not estimable gives every part its most balanced
    state: the table shows the measured share beside it, and the reading;
  - the interval of the purity is statistical only and too narrow: readings that
    the evidence cannot separate differ by more than it;
  - a state of a whole chromosome pays no cost beyond that of its run of bins;
  - the balanced level of the two-read rate is the sample's, moved for every
    stretch by how often its off-target sites are heterozygous in the
    population (--two-read-heterozygosity; without that table one level holds
    for the whole sample); unchanged arms can still lie further from it than
    their sampling error, and are then flagged;
  - the on-target reading of an arm can rest on few bins with heterozygous sites;
  - just above the share below which shares are not read, the share reads low;
  - depth alone cannot tell one copy changed in a share of the cells from two
    copies changed in half that share, nor a gained genome from its mirror on a
    base of one copy: such readings are listed as not distinguishable and the
    convention decides;
  - the share of cells of a change with the number of copies unchanged (every
    copy from one parent) is not written: the depth cannot give it;
  - a cell fraction from alleles and a detection limit per arm are not written;
    the detection limit of the rules table is one pair of values for every
    sample, whatever its depth and noise;
  - a change on X takes no part in the choice, and so none in the detection limit.

Outputs (one set per hypothesis k, and an index):
  <sample>.cn_hypotheses.tsv         the index
  <sample>.cn_h<k>.segments.tsv      <sample>.cn_h<k>.arms.tsv
  <sample>.cn_h<k>.karyotype.json    <sample>.cn_h<k>.karyotype.txt
  <sample>.cn_calibration.tsv        <sample>.cn_fit.json
  <sample>.cn_allele_segments.tsv    the stretches of one minor share inside every arm

The karyotype of every hypothesis is written three times: the line of
copy_number_karyotype.py (megabases), and two lines in the notation of ISCN
(copy_number_iscn.py): a karyotype-style line with cytogenetic bands and a
sequence-based line with genome build, band range, first and last base, copies
and the share of cells of every change. The share of cells is read here, for
every change of the karyotype, from the depth of its bins against the copies
of the chromosome or arm that holds it. The two ISCN lines need the cytoband
table of the genome build and the table of terms (--cytobands, --iscn-terms,
--genome-build); without them the cells say that they were not written.

The copies of X and of Y expected at each ploidy level come from the table of
sex complements (--sex-complement, assets/karyotype_sex_complement.tsv): the
karyotype, the column altered of the rows on X and the two ISCN lines are
written against them.

No sample, gene or coordinate is named in this script.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import (Rules, chrom_key, die, fmt, open_text, read_table, wilson_interval,  # noqa: E402
                                write_table)
import copy_number_alleles as alleles  # noqa: E402
from copy_number_engine import (N_STATES, assemble_hypotheses, cn_values, expected_log2_means,  # noqa: E402
                                expected_log2_means_x, fit_grid, segments_of, state_prior_for_x, viterbi)
import copy_number_iscn as iscn  # noqa: E402
import copy_number_karyotype as karyo  # noqa: E402

__version__ = "0.7.1"


# =========================================================================== data of one sample
class Sample:
    """Bins, two-read counts and on-target sites of one sample, in the order of the bin table."""

    def __init__(self, args, rules: Rules):
        self.rules = rules
        rows = read_table(args.bins)
        rows.sort(key=lambda r: (chrom_key(r["chrom"]), int(r["start"])))
        used = np.array([r["used"] == "yes" and r["log2_ratio"] not in ("not used", "not assessed") for r in rows])
        rows = [r for r, u in zip(rows, used) if u]
        if not rows:
            die(f"{args.bins}: no usable bin")
        self.chrom = np.array([r["chrom"] for r in rows], dtype=object)
        self.start = np.array([int(r["start"]) for r in rows], dtype=np.int64)
        self.end = np.array([int(r["end"]) for r in rows], dtype=np.int64)
        self.arm = np.array([r["arm"] for r in rows], dtype=object)
        self.ratio = np.array([float(r["log2_ratio"]) for r in rows], dtype=np.float64)
        self.x_name = rules.s("sex_x_chromosome")
        self.is_x = self.chrom == self.x_name
        self.is_auto = ~self.is_x
        x_copies = {r.get("x_normal_copies", "2") for r in rows}
        if len(x_copies) != 1:
            die(f"{args.bins}: the column x_normal_copies holds more than one value")
        self.male = x_copies == {"1"}
        # the sex and where it comes from, as the bin step wrote them in the notes of its table
        self.sex, self.sex_source = ("male" if self.male else "female"), "column x_normal_copies of the bin table"
        with open_text(args.bins) as fh:
            for ln in fh:
                if not ln.startswith("#"):
                    break
                if ln.startswith("# sex ") and "(" in ln and ")" in ln:
                    said = ln[len("# sex "):].split(" (")[0].strip()
                    if said in ("male", "female", "not determined"):
                        self.sex, self.sex_source = said, ln.split("(", 1)[1].split(")")[0].strip()
        if (self.sex == "male") != self.male:
            die(f"{args.bins}: the note says sex {self.sex}, the column x_normal_copies says otherwise")
        self.n = len(rows)
        index = {(c, int(s)): i for i, (c, s) in enumerate(zip(self.chrom, self.start))}
        self.candidate_bin = np.zeros(self.n, dtype=bool)
        if args.candidate_bins:
            for r in read_table(args.candidate_bins):
                i = index.get((r["chrom"], int(r["start"])))
                if i is not None:
                    self.candidate_bin[i] = True
        # off target
        self.two_sites = np.zeros(self.n, dtype=np.int64)
        self.two_diff = np.zeros(self.n, dtype=np.int64)
        self.has_two_read = False
        if args.two_read:
            for r in read_table(args.two_read):
                i = index.get((r["chrom"], int(r["start"])))
                if i is not None:
                    self.two_sites[i] = int(r["sites_two_reads"])
                    self.two_diff[i] = int(r["sites_two_reads_differ"])
            self.has_two_read = int(self.two_sites[self.is_auto].sum()) >= rules.i("two_read_min_sample_sites")
        # off target: how often the sites of every bin are heterozygous in the population, against
        # the two-read sites of the autosomes of this sample (1 where the table does not say)
        self.two_het = np.ones(self.n)
        self.has_two_het = False
        if args.two_read and getattr(args, "two_read_heterozygosity", None):
            het = np.full(self.n, np.nan)
            for r in read_table(args.two_read_heterozygosity):
                i = index.get((r["chrom"], int(r["start"])))
                if i is not None and r["mean_expected_heterozygosity"] != "not assessed":
                    het[i] = float(r["mean_expected_heterozygosity"])
            ok = np.isfinite(het) & self.is_auto & (self.two_sites > 0)
            if ok.any():
                mean = float(np.sum(het[ok] * self.two_sites[ok]) / np.sum(self.two_sites[ok]))
                self.two_het = np.where(np.isfinite(het), het / mean, 1.0)
                self.has_two_het = True
        # on target
        self.site_bin = np.zeros(0, dtype=np.int64)
        self.site_window = np.zeros(0, dtype=np.int64)
        self.model = None
        self.sites_dropped_windows = 0
        if args.on_target_sites:
            dropped = set()
            if args.excluded_windows:
                dropped = {(r["chrom"], int(r["start"]), int(r["end"])) for r in read_table(args.excluded_windows)}
            spans = {}
            for c, s, e in dropped:
                spans.setdefault(c, []).append((s, e))
            size = rules.i("bin_size_bp")
            min_depth = rules.i("on_target_min_depth")
            ref, alt, af, sbin, win, win_ids = [], [], [], [], [], {}
            for r in read_table(args.on_target_sites):
                d = int(r["ref_reads"]) + int(r["alt_reads"])
                if d < min_depth:
                    continue
                pos = int(r["pos"])
                i = index.get((r["chrom"], ((pos - 1) // size) * size))
                if i is None:
                    continue
                if any(s <= pos - 1 < e for s, e in spans.get(r["chrom"], ())):
                    self.sites_dropped_windows += 1
                    continue
                ref.append(int(r["ref_reads"]))
                alt.append(int(r["alt_reads"]))
                af.append(float(r["population_af"]))
                sbin.append(i)
                win.append(win_ids.setdefault((r["chrom"], r["window"]), len(win_ids)))
            if len(ref) >= rules.i("on_target_min_region_sites"):
                self.site_bin = np.array(sbin, dtype=np.int64)
                self.site_window = np.array(win, dtype=np.int64)
                self.model = alleles.SiteModel(np.array(ref), np.array(alt), np.array(af), rules)
        self.calibration = None
        self.bin_curves = None
        self.bin_sites = np.zeros(self.n, dtype=np.int64)
        self.design_effect = None
        self.spreads = []
        self.spread_calibrated = 0
        self.exception_chance = None
        self.exception_bins = np.zeros(self.n, dtype=bool)
        self.bin_own_share = np.zeros(self.n)

    def two_read_factor(self, idx) -> float:
        """
        How often the two-read sites of the bins idx are heterozygous in the population, against
        those of the autosomes of the sample. The balanced level of a stretch is the one-parent
        level plus this times the distance of the sample's balanced level from it. 1 without the
        table of expected heterozygosity, and for a stretch with no two-read site.
        """
        if not self.has_two_het:
            return 1.0
        n = self.two_sites[idx]
        total = float(n.sum())
        return float(np.sum(n * self.two_het[idx]) / total) if total > 0 else 1.0

    def arm_regions(self):
        """Region number of every bin: one per chromosome arm, in genome order."""
        keys, region = {}, np.zeros(self.n, dtype=np.int64)
        for i in range(self.n):
            region[i] = keys.setdefault((self.chrom[i], self.arm[i]), len(keys))
        return region, list(keys)

    def calibrate(self):
        """
        From the on-target sites: bias, spreads, error share and heterozygosity scale, arm by arm;
        the design effect; and the likelihood of the sites of every bin over the share grid, once
        for each spread that a hypothesis may take. That likelihood is already divided by the design
        effect and allows the bin to be an exception to its segment.
        """
        if self.model is None:
            return
        rules = self.rules
        region_bin, keys = self.arm_regions()
        site_region = region_bin[self.site_bin].copy()
        if self.male:
            site_region[self.is_x[self.site_bin]] = -1
        cal = alleles.calibrate_on_target(self.model, site_region, len(keys), rules)
        par = cal["par"]
        share = self.model.a / np.maximum(self.model.n, 1.0)
        cal["corrected_share"] = share / (share + (1.0 - share) * par["w"])
        cal["design_effect"] = alleles.design_effect(np.abs(cal["corrected_share"] - 0.5), cal["posterior_het"] >= 0.5,
                                                     self.site_window, site_region, rules)
        cal["arm_keys"], cal["site_region"] = keys, site_region
        self.calibration = cal
        if cal["design_effect"] is None:
            return
        self.design_effect = max(1.0, cal["design_effect"]["value"])
        factors = rules.floats("on_target_spread_profile_factors")
        self.spreads = [par["rho"] * x for x in factors]
        self.spread_calibrated = int(np.argmin(np.abs(np.array(factors) - 1.0)))
        site_bin = np.where(site_region >= 0, self.site_bin, -1)
        raw = np.stack([self.model.grid_loglik(dict(par, rho=r), site_bin, self.n) for r in self.spreads])
        self.bin_sites = np.bincount(site_bin[site_bin >= 0], minlength=self.n)[: self.n]
        # A bin is part of its segment, or an exception with a share of its own (a focal change, a
        # run of homozygosity, inherited copy number, a mapping fault). The chance of an exception is
        # measured on the sample, every arm at its own share.
        # the exception: the bin's share unknown, every share of the grid as likely as another
        scaled = raw / self.design_effect
        top = scaled.max(axis=2, keepdims=True)
        own = top + np.log(np.mean(np.exp(scaled - top), axis=2, keepdims=True))
        below = scaled - own
        r0 = self.spread_calibrated
        informative = self.bin_sites >= rules.i("on_target_min_region_sites")
        lo, hi = rules.floats("allele_exception_chance_bounds")
        pi = rules.f("allele_exception_start_chance")
        rows = np.arange(self.n)
        resp = np.zeros(self.n)
        arm_curves = np.zeros((len(keys), raw.shape[2]))
        for _ in range(rules.i("allele_exception_rounds")):
            robust = np.log((1.0 - pi) * np.exp(below[r0]) + pi)
            arm_curves[:] = 0.0
            np.add.at(arm_curves, region_bin, robust)
            at_arm = below[r0][rows, arm_curves.argmax(axis=1)[region_bin]]
            resp = pi / (pi + (1.0 - pi) * np.exp(at_arm))
            new = float(np.clip(resp[informative].mean(), lo, hi)) if informative.any() else pi
            done = abs(new - pi) < 1e-4
            pi = new
            if done:
                break
        self.exception_chance = pi
        self.exception_bins = informative & (resp >= 0.5)
        self.bin_own_share = self.model.q_grid[raw[r0].argmax(axis=1)]
        self.bin_curves = np.log((1.0 - pi) * np.exp(below) + pi) + own
        cal["arm_curves"] = np.zeros((len(keys), raw.shape[2]))
        np.add.at(cal["arm_curves"], region_bin, self.bin_curves[r0])
        cal["arm_curves"] = level_unread(cal["arm_curves"], unread_shares(self.model.q_grid, rules))
        cal["arm_share"] = self.model.q_grid[cal["arm_curves"].argmax(axis=1)]


def two_read_anchors(sample: Sample, rules: Rules) -> dict:
    """
    The one-parent level and the balanced level of the two-read rate, one pair per sample.

    One-parent level: ported from evaluation/allele_balance.py (compute_sample_allele_anchors):
    the rate on the single X of a male, drawn towards the prior. Balanced level, changed: where
    the on-target arms give minor shares, the level that fits the arms' rates at those shares;
    otherwise the rate of the highest group of chromosomes. No hypothesis is used to set it.
    """
    floor_prior, bal_prior = rules.f("two_read_floor_prior"), rules.f("two_read_balanced_prior")
    out = {"floor": floor_prior, "floor_source": "prior", "balanced": bal_prior, "balanced_source": "prior"}
    if not sample.has_two_read:
        return out
    nx, dx = int(sample.two_sites[sample.is_x].sum()), int(sample.two_diff[sample.is_x].sum())
    if sample.male and nx >= rules.i("two_read_min_region_sites") and dx / nx <= rules.f("two_read_floor_max_x_rate"):
        w = rules.f("two_read_floor_prior_weight")
        lo, hi = rules.floats("two_read_floor_bounds")
        out["floor"] = float(np.clip((dx + w * floor_prior) / (nx + w), lo, hi))
        out["floor_source"] = f"single X of a male ({nx} sites), drawn towards the prior"
    floor = out["floor"]
    min_sites = rules.i("two_read_min_region_sites")
    cal = sample.calibration
    done = False
    if cal is not None and cal["regions_forming_groups"] >= 3:
        region_bin, keys = sample.arm_regions()
        xs, ys, ws = [], [], []
        for k in np.where(cal["two_groups_formed"])[0]:
            m = (region_bin == k) & sample.is_auto
            n, d = int(sample.two_sites[m].sum()), int(sample.two_diff[m].sum())
            if n >= min_sites:
                q = float(cal["arm_share"][k]) if "arm_share" in cal else float(cal["q_region"][k])
                xs.append(sample.two_read_factor(np.where(m)[0]) * 4.0 * q * (1.0 - q))
                ys.append(d / n - floor)
                ws.append(n)
        if len(xs) >= 3:
            xs, ys, ws = np.array(xs), np.array(ys), np.array(ws, dtype=float)
            slope = float(np.sum(ws * xs * ys) / np.sum(ws * xs * xs))
            out["balanced"] = floor + slope
            out["balanced_source"] = f"fitted to the two-read rate of {len(xs)} arms at their on-target minor shares"
            done = True
    if not done:
        chrom_stats = []
        for ch in sorted(set(sample.chrom[sample.is_auto]), key=chrom_key):
            m = sample.chrom == ch
            n, d = int(sample.two_sites[m].sum()), int(sample.two_diff[m].sum())
            if n >= min_sites:
                # with its own level, a chromosome is held at the rate it would show at the level of the sample
                k = sample.two_read_factor(np.where(m)[0])
                at_level = floor + (d / n - floor) / k
                chrom_stats.append((d / n, n, d) if k == 1.0 else (at_level, n, at_level * n))
        if chrom_stats:
            chrom_stats.sort(reverse=True)
            n_tot, d_tot, used = 0, 0, 0
            for rate, n, d in chrom_stats:
                if used:
                    pooled = d_tot / n_tot
                    se = np.sqrt(pooled * (1 - pooled) * (1.0 / n + 1.0 / n_tot) + rules.f("two_read_extra_sd") ** 2)
                    if (rate - pooled) / se < rules.f("two_read_group_z"):
                        break
                n_tot, d_tot, used = n_tot + n, d_tot + d, used + 1
            w = rules.f("two_read_balanced_prior_weight")
            out["balanced"] = (d_tot + w * bal_prior) / (n_tot + w)
            out["balanced_source"] = (f"highest group of chromosomes by two-read rate ({used} of {len(chrom_stats)}, "
                                      f"{n_tot} sites), drawn towards the prior")
    out["balanced"] = float(np.clip(out["balanced"], floor + rules.f("two_read_balanced_min_above_floor"),
                                    rules.f("two_read_balanced_max")))
    return out


def source_commit(port_table) -> str:
    """The commit of the engine that the port table names, for the record of the fit."""
    if port_table is None:
        return "not given"
    commits = sorted({r["source_commit"] for r in read_table(port_table)})
    if len(commits) != 1:
        die(f"{port_table}: one source commit is expected, found {len(commits)}")
    return commits[0]


# =========================================================================== scoring a hypothesis
def decode(sample: Sample, h: dict, rules: Rules) -> np.ndarray:
    """
    Ported from evaluation/ichorcna_ploidy.py (fit_ichorcna_multiploidy_grid, its second pass): copy
    state of every bin; the autosomes with the autosomal state means, X with the means of the sex.
    """
    states = np.empty(sample.n, dtype=np.int32)
    mu = expected_log2_means(h["normal_fraction"], h["param_ploidy"], rules)
    a = sample.is_auto
    ch_a = sample.chrom[a]
    st_a = np.ones(int(a.sum()), dtype=bool)
    st_a[1:] = ch_a[1:] != ch_a[:-1]
    states[a] = viterbi(sample.ratio[a], st_a, mu, h["sigma"], h["log_pi"], rules)
    if sample.is_x.any():
        mu_x = expected_log2_means_x(h["normal_fraction"], h["param_ploidy"], sample.male, rules)
        st_x = np.zeros(int(sample.is_x.sum()), dtype=bool)
        st_x[0] = True
        states[sample.is_x] = viterbi(sample.ratio[sample.is_x], st_x, mu_x, h["sigma"],
                                      state_prior_for_x(h["log_pi"], sample.male, rules), rules)
    return states


def merge_same_states(hyps: list) -> list:
    """Fits that give the same copy state to every bin are one hypothesis; every start is named on it."""
    out = []
    for h in hyps:
        twin = next((g for g in out if np.array_equal(g["states_all"], h["states_all"])), None)
        if twin is None:
            h["same_states_engine_fractions"] = []
            out.append(h)
        else:
            twin["starts"] += h["starts"]
            twin["same_states_engine_fractions"].append(h["tumor_fraction"])
    for k, h in enumerate(out, start=1):
        h["id"] = k
    return out


def t_scale(resid, nu, floor):
    """Width of a Student-t fitted to the residuals (location zero)."""
    s = max(float(1.4826 * np.median(np.abs(resid))), floor)
    for _ in range(12):
        w = (nu + 1.0) / (nu + (resid / s) ** 2)
        s_new = max(float(np.sqrt(np.mean(w * resid ** 2))), floor)
        if abs(s_new - s) < 1e-6:
            break
        s = s_new
    return s


def t_loglik(resid, s, nu):
    from scipy.special import gammaln

    const = gammaln(0.5 * (nu + 1.0)) - gammaln(0.5 * nu) - 0.5 * np.log(nu * np.pi) - np.log(s)
    return float(np.sum(const - 0.5 * (nu + 1.0) * np.log1p((resid / s) ** 2 / nu)))


def unread_shares(q_grid, rules: Rules) -> np.ndarray:
    """The points of the share grid below the share at which heterozygous sites form two groups."""
    return q_grid < rules.f("two_groups_min_share") - 1e-9


def level_unread(curves, unread) -> np.ndarray:
    """
    Below the share at which heterozygous sites form two groups, the reads of the minor allele
    cannot be told from reads in error, so the share is not read there: a region says that it
    is of one parent (from the deficit of heterozygous sites) and no more. Every share below
    the limit gets the likelihood of the best of them. The last axis of curves is the share grid.
    """
    out = np.array(curves, dtype=np.float64, copy=True)
    if unread.any():
        out[..., unread] = out[..., unread].max(axis=-1, keepdims=True)
    return out


class Scorer:
    """
    The parts of the penalty of one hypothesis, as functions of its purity. Every hypothesis is
    scored on the same bins, the same on-target sites and the same two-read sites: those of the
    bins that lie in a segment of at least min_segment_bins under every hypothesis.
    """

    def __init__(self, sample: Sample, hyps: list, anchors: dict, rules: Rules):
        self.s, self.rules, self.anchors = sample, rules, anchors
        self.cnv = cn_values(rules)
        self.min_bins = rules.i("min_segment_bins")
        lo, hi, n = rules.floats("purity_grid")
        self.f_grid = np.linspace(lo, hi, int(n))
        self.nu, self.floor = rules.f("fit_student_t_df"), rules.f("fit_sigma_floor")
        self.on_target = sample.bin_curves is not None
        self.c = float(sample.design_effect) if self.on_target else 1.0
        self.q_grid = sample.model.q_grid if self.on_target else None
        self.unread = unread_shares(self.q_grid, rules) if self.on_target else None
        self.n_spreads = len(sample.spreads) if self.on_target else 1
        scored = sample.is_auto.copy()
        for h in hyps:
            for a, b, _ in segments_of(h["states_all"], sample.chrom):
                if b - a + 1 < self.min_bins:
                    scored[a: b + 1] = False
        self.scored = scored
        self.n_scored = int(scored.sum())
        n_on = float(sample.bin_sites[scored].sum()) / self.c if self.on_target else 0.0
        n_two = float(sample.two_sites[scored].sum()) if sample.has_two_read else 0.0
        self.n_readings = self.n_scored + n_on + n_two

    def regions(self, h):
        """Long segments of a hypothesis: (first bin, last bin, state); short ones are left out."""
        return [(a, b, st) for a, b, st in segments_of(h["states_all"], self.s.chrom) if b - a + 1 >= self.min_bins]

    def scored_runs(self, h) -> int:
        """Runs of one state among the scored bins, chromosome by chromosome: the levels the depth part fits."""
        st, ch = h["states_all"][self.scored], self.s.chrom[self.scored]
        return int(1 + np.sum((st[1:] != st[:-1]) | (ch[1:] != ch[:-1]))) if len(st) else 0

    def depth(self, h, f):
        """-2 log-likelihood of the scored bins at purity f, with offset and width fitted."""
        t_bins = self.cnv[h["states_all"]]
        ploidy = float(np.mean(t_bins[self.s.is_auto]))
        mu = np.log2((2.0 * (1.0 - f) + f * t_bins[self.scored]) / (2.0 * (1.0 - f) + f * ploidy))
        resid = self.s.ratio[self.scored] - mu
        resid = resid - np.median(resid)
        sig = t_scale(resid, self.nu, self.floor)
        return -2.0 * t_loglik(resid, sig, self.nu), sig

    def allele_regions(self, h) -> list:
        """
        The units of the allele part: the scored bins of one chromosome arm that hold one copy state.
        They do not depend on how the depth segments are cut, so two hypotheses with the same states
        on the scored bins are scored alike.
        """
        arm_of_bin, keys = self.s.arm_regions()
        out = []
        for k in range(len(keys)):
            in_arm = self.scored & (arm_of_bin == k)
            for st in np.unique(h["states_all"][in_arm]):
                idx = np.where(in_arm & (h["states_all"] == st))[0]
                curves, n_on, n2, d2 = self.evidence(idx)
                out.append({"idx": idx, "state": int(st), "total": int(round(self.cnv[st])), "curves": curves,
                            "n_on": n_on, "n2": n2, "d2": d2, "k": self.s.two_read_factor(idx)})
        return out

    def region_evidence(self, a, b):
        """Allele evidence of all bins a..b, for the tables."""
        return self.evidence(np.arange(a, b + 1))

    def evidence(self, idx):
        """
        Allele evidence of the bins idx: on-target log-likelihood over the share grid (one row per
        spread), on-target site count, two-read sites and those that differ.
        """
        curves, n_on, n2, d2 = None, 0, 0, 0
        if self.on_target and len(idx):
            n_on = int(self.s.bin_sites[idx].sum())
            if n_on:
                curves = level_unread(self.s.bin_curves[:, idx, :].sum(axis=1), self.unread)
        if self.s.has_two_read and len(idx):
            n2, d2 = int(self.s.two_sites[idx].sum()), int(self.s.two_diff[idx].sum())
        return curves, n_on, n2, d2

    def level(self, k: float) -> dict:
        """The two levels of the two-read rate of a stretch whose sites are heterozygous k times as
        often as those of the sample (Sample.two_read_factor)."""
        floor = self.anchors["floor"]
        return {"floor": floor, "balanced": floor + (self.anchors["balanced"] - floor) * k}

    def two_read_term(self, n2, d2, q, k=1.0):
        """Squared distance of the two-read rate from the rate at minor share q, in units of its variance."""
        level = self.level(k)
        pred = alleles.two_read_rate_at_share(q, level["floor"], level["balanced"])
        var = pred * (1.0 - pred) / n2 + self.rules.f("two_read_extra_sd") ** 2
        return (d2 / n2 - pred) ** 2 / var

    def allele(self, h, f, detail=False, balanced_only=False):
        """
        Allele parts at purity f. Per long segment the minor copies that fit best; a state other than
        the most balanced one of its total pays the log of the segment's independent readings. The
        spread of the heterozygous sites is the one, among those allowed, that fits the hypothesis
        best. Returns on-target part, two-read part, cost of the unbalanced states, index of the spread.
        With balanced_only every segment takes the most balanced state of its total.
        """
        n_r = self.n_spreads
        on, two, cost = np.zeros(n_r), np.zeros(n_r), np.zeros(n_r)
        picks = []
        for reg in h["allele_regions"]:
            curves, n_on, n2, d2, total = reg["curves"], reg["n_on"], reg["n2"], reg["d2"], reg["total"]
            readings = (n_on / self.c if curves is not None else 0.0) + n2
            state_cost = float(np.log(max(readings, 2.0))) if readings > 0 else 0.0
            p_on, p_two, p_cost, minors, shares = [], [], [], [], []
            # the most balanced first: it wins where nothing separates
            for m in range(total // 2, (total // 2 - 1) if balanced_only else -1, -1):
                q = alleles.minor_share(total, m, f)
                p_on.append(-2.0 * alleles.at_share(curves, self.q_grid, q)
                            if curves is not None else np.zeros(n_r))
                p_two.append(self.two_read_term(n2, d2, q, reg["k"]) if n2 > 0 else 0.0)
                p_cost.append(state_cost if m != total // 2 else 0.0)
                minors.append(m)
                shares.append(q)
            p_on, p_two, p_cost = np.array(p_on), np.array(p_two), np.array(p_cost)
            pick = (p_on + p_two[:, None] + p_cost[:, None]).argmin(axis=0)
            cols = np.arange(n_r)
            on += p_on[pick, cols]
            two += p_two[pick]
            cost += p_cost[pick]
            picks.append((reg["idx"], total, minors, shares, pick, n_on, n2))
        r = int(np.argmin(on + two + cost))
        if not detail:
            return float(on[r]), float(two[r]), float(cost[r]), r
        rows = [{"idx": idx, "total": total, "minor": minors[pick[r]], "share": shares[pick[r]],
                 "n_on": n_on, "n2": n2} for idx, total, minors, shares, pick, n_on, n2 in picks]
        return float(on[r]), float(two[r]), float(cost[r]), r, rows

    def purity_free(self, h):
        """
        The reading of a hypothesis in which no prediction depends on the purity: every scored bin
        at one even number of copies, every segment balanced. None when the hypothesis has no such
        reading. Returns depth, on-target, two-read parts, index of the spread, the assignment.
        """
        totals = {reg["total"] for reg in h["allele_regions"]}
        if len(totals) != 1 or next(iter(totals)) % 2 or next(iter(totals)) == 0:
            return None
        on, two, _, r, rows = self.allele(h, 0.5, detail=True, balanced_only=True)
        return self.depth(h, 0.5)[0], on, two, r, rows

    def profile(self, h):
        """Depth, on-target, two-read and state-cost parts over the purity grid."""
        d = np.array([self.depth(h, f)[0] for f in self.f_grid])
        al = np.array([self.allele(h, f)[:3] for f in self.f_grid])
        return d, al[:, 0], al[:, 1], al[:, 2]


def grid_best(f_grid, values, drop=3.84):
    """Best purity of a curve and the range within 'drop' of the best; None when the curve is flat."""
    if float(values.max() - values.min()) < 1e-6:
        return None
    j = int(np.argmin(values))
    inside = np.where(values <= values[j] + drop)[0]
    return float(f_grid[j]), float(f_grid[inside.min()]), float(f_grid[inside.max()])


MULTIPLE_WORDS = {2: "doubling", 3: "tripling"}


def multiple_of(h_low, h_high, scorer: Scorer) -> int:
    """
    k when h_high holds k times the total and k times the minor copies of h_low on the scored bins
    (k = 2 or 3), otherwise 0. Such a pair predicts the same depth and the same allele shares, each
    at its own purity, so no evidence of this kind separates them. Bins may differ where two fits
    place the edge of a segment a little apart, but no stretch of min_segment_bins or more bins of
    one chromosome may differ.
    """
    a = scorer.cnv[h_low["states_all"]].round()
    b = scorer.cnv[h_high["states_all"]].round()
    ma, mb = h_low["minor_all"], h_high["minor_all"]
    chrom = scorer.s.chrom[scorer.scored]
    for k in sorted(MULTIPLE_WORDS):
        differs = ((b != k * a) | ((ma >= 0) & (mb >= 0) & (mb != k * ma)))[scorer.scored]
        run, longest = 0, 0
        for i in range(len(differs)):
            run = run + 1 if differs[i] and (run == 0 or chrom[i] == chrom[i - 1]) else int(differs[i])
            longest = max(longest, run)
        if longest < scorer.min_bins:
            return k
    return 0


def engine_choice(hyps, sample: Sample, rules: Rules) -> int:
    """
    Ported from evaluation/ichorcna_ploidy.py (_apply_ploidy_choice_rule, its step of choice only): a
    fit with more than half of the autosomes at two copies is preferred to any fit without; among
    those within the band, most two-copy autosomes, then penalty, then ploidy. Printed beside the
    result as the engine's choice by depth alone. Not carried: allele rejection, blast floor,
    copy-neutral exclusion, mirror pair.
    """
    autos = sorted(set(sample.chrom[sample.is_auto]), key=chrom_key)

    def n_two(h):
        return sum(int(np.median(h["states_all"][sample.chrom == c])) == 2 for c in autos)

    majority = [h for h in hyps if 2 * n_two(h) > len(autos)]
    if majority:
        best = min(h["bic"] for h in majority)
        pool = [h for h in majority if h["bic"] - best <= rules.f("engine_two_copy_band")]
        pick = min(pool, key=lambda h: (-n_two(h), h["bic"], h["ploidy"]))
    else:
        pick = min(hyps, key=lambda h: (h["bic"], h["ploidy"]))
    return pick["id"]


PARTS = ("joint", "depth_part", "depth_fit", "segment_cost", "allele_part", "on_target_part", "two_read_part",
         "allele_state_cost", "purity_parameter_cost")


def predicted_shifts(sample: Sample, scorer: Scorer, h: dict) -> tuple:
    """
    The largest shifts that a hypothesis predicts against a genome with no change, at its purity,
    on what takes part in the choice. Depth: a long autosomal segment against the middle of the
    scored bins (log2). Alleles: one half less the minor share of a region with allele evidence.
    A reading in which no prediction depends on the purity predicts none.
    """
    if h["flat"]:
        return 0.0, 0.0
    f = h["purity"]
    t_bins = scorer.cnv[h["states_all"]]
    den = 2.0 * (1.0 - f) + f * float(np.mean(t_bins[sample.is_auto]))
    middle = float(np.median(np.log2((2.0 * (1.0 - f) + f * t_bins[scorer.scored]) / den)))
    depth = 0.0
    for a, _, st in h["regions"]:
        if not sample.is_x[a]:
            level = float(np.log2(max((2.0 * (1.0 - f) + f * scorer.cnv[st]) / den, 1e-4)))
            depth = max(depth, abs(level - middle))
    share = max((0.5 - row["share"] for row in h["assignment"] if row["n_on"] or row["n2"]), default=0.0)
    return depth, float(share)


def choose_default(hyps: list, band: float, multiple) -> tuple:
    """
    The default, the hypotheses tied with it, and those held back by the detection limit.

    Held back: where the list holds a reading with no change, every hypothesis whose changes all
    lie below the detection limit; such a hypothesis takes no part in the choice. Among the others
    the lowest joint penalty leads; hypotheses within the band of it, and exact multiples of those,
    are tied; of the tied, the one with the fewest copies gained or lost against a normal genome,
    then the lowest ploidy, is the default.
    """
    held = [h for h in hyps if h["below_limit"]] if any(h["flat"] for h in hyps) else []
    contenders = [h for h in hyps if not any(h is x for x in held)]
    best = min(contenders, key=lambda h: h["raw"]["joint"])
    tied = [h for h in contenders if h["raw"]["joint"] - best["raw"]["joint"] <= band]
    grown = True
    while grown:
        grown = False
        for h in contenders:
            if not any(h is t for t in tied) and any(multiple(h, t) for t in tied):
                tied.append(h)
                grown = True
    default = min(tied, key=lambda h: (h["changes_from_normal"], h["implied_ploidy"], h["raw"]["joint"]))
    return default, tied, held


def score_hypotheses(sample: Sample, hyps: list, rules: Rules) -> dict:
    """Parts of the penalty, purity, and the default with what decided it. hyps is merged in place."""
    for h in hyps:
        h["states_all"] = decode(sample, h, rules)
    hyps[:] = merge_same_states(hyps)
    anchors = two_read_anchors(sample, rules)
    scorer = Scorer(sample, hyps, anchors, rules)
    have_alleles = scorer.on_target or sample.has_two_read
    for h in hyps:
        h["regions"] = scorer.regions(h)
        h["allele_regions"] = scorer.allele_regions(h)
        auto_states = h["states_all"][scorer.scored]
        h["baseline_state"] = int(np.bincount(auto_states, minlength=N_STATES).argmax()) if len(auto_states) else 2
        d, a_on, a_two, a_cost = scorer.profile(h)
        curve = d + a_on + a_two + a_cost
        j = int(np.argmin(curve))
        seg_cost = (2 + scorer.scored_runs(h)) * float(np.log(max(scorer.n_scored, 2)))
        purity_cost = float(np.log(max(scorer.n_readings, 2.0)))
        free = scorer.purity_free(h)
        # one parameter more where the predictions depend on the purity: that reading is taken only
        # when it fits better by more than the parameter costs
        h["flat"] = free is not None and free[0] + free[1] + free[2] <= float(curve[j]) + purity_cost
        if h["flat"]:
            h["raw"] = {"depth_fit": free[0], "segment_cost": seg_cost, "on_target_part": free[1],
                        "two_read_part": free[2], "allele_state_cost": 0.0, "purity_parameter_cost": 0.0}
            r_best, h["assignment"] = free[3], free[4]
            h["purity"] = float(scorer.f_grid[0])  # no prediction depends on it
            h["purity_joint"] = h["purity_depth"] = h["purity_on_target"] = h["purity_two_read"] = None
            h["with_purity"] = {"purity": float(scorer.f_grid[j]),
                                "fit_gain": free[0] + free[1] + free[2] - float(d[j] + a_on[j] + a_two[j]),
                                "cost": float(a_cost[j]) + purity_cost}
        else:
            h["raw"] = {"depth_fit": float(d[j]), "segment_cost": seg_cost, "on_target_part": float(a_on[j]),
                        "two_read_part": float(a_two[j]), "allele_state_cost": float(a_cost[j]),
                        "purity_parameter_cost": purity_cost}
            h["purity"] = float(scorer.f_grid[j])
            h["purity_joint"] = grid_best(scorer.f_grid, curve)
            h["purity_depth"] = grid_best(scorer.f_grid, d)
            h["purity_on_target"] = grid_best(scorer.f_grid, a_on)
            h["purity_two_read"] = grid_best(scorer.f_grid, a_two)
            _, _, _, r_best, h["assignment"] = scorer.allele(h, h["purity"], detail=True)
            h["with_purity"] = None
        h["raw"]["depth_part"] = h["raw"]["depth_fit"] + h["raw"]["segment_cost"]
        h["raw"]["allele_part"] = h["raw"]["on_target_part"] + h["raw"]["two_read_part"] + h["raw"]["allele_state_cost"]
        h["raw"]["joint"] = h["raw"]["depth_part"] + h["raw"]["allele_part"] + h["raw"]["purity_parameter_cost"]
        h["sigma_scored"] = scorer.depth(h, h["purity"])[1]
        h["spread"] = sample.spreads[r_best] if scorer.on_target else None
        h["minor_all"] = np.full(sample.n, -1, dtype=np.int32)
        changes = 0
        for row in h["assignment"]:
            h["minor_all"][row["idx"]] = row["minor"]
            # copies gained or lost against one copy from each parent
            changes += abs(row["total"] - row["minor"] - 1) + abs(row["minor"] - 1)
        if sample.is_x.any():
            x_copies = int(round(scorer.cnv[int(np.bincount(h["states_all"][sample.is_x]).argmax())]))
            changes += abs(x_copies - (1 if sample.male else 2))
        h["changes_from_normal"] = int(changes)
        base = int(round(scorer.cnv[h["baseline_state"]]))
        h["altered_long_segments"] = 0
        for a, b, st in h["regions"]:
            if sample.is_x[a]:
                continue
            mn = h["minor_all"][a: b + 1]
            mn = mn[mn >= 0]
            total = int(round(scorer.cnv[st]))
            h["altered_long_segments"] += total != base or (len(mn) > 0 and int(np.bincount(mn).argmax()) != total // 2)
        h["implied_ploidy"] = float(np.mean(scorer.cnv[h["states_all"]][sample.is_auto]))
    # the default: lowest joint penalty; hypotheses within the band of it, and exact multiples of
    # those (the same genome doubled or tripled), are not distinguishable; among them the one with
    # the fewest copies gained or lost against a normal genome, then the lowest ploidy, is written
    # first. A hypothesis whose changes all lie below the detection limit is not preferred over a
    # reading with no change: where the list holds one, it takes no part in this choice
    band = rules.f("tie_band")
    limit_depth, limit_share = rules.f("detection_limit_log2"), rules.f("detection_limit_minor_share")
    for h in hyps:
        h["shift_depth"], h["shift_share"] = predicted_shifts(sample, scorer, h)
        h["below_limit"] = not h["flat"] and h["shift_depth"] < limit_depth and h["shift_share"] < limit_share
        if h["flat"]:
            h["largest_change"] = "none: no prediction of this reading depends on the purity"
        else:
            h["largest_change"] = (
                f"depth {h['shift_depth']:.3f} log2 (limit {limit_depth:g}); minor share "
                f"{h['shift_share']:.3f} from one half (limit {limit_share:g}): "
                + ("every change below the detection limit" if h["below_limit"] else "above the detection limit"))

    def multiple(g, h):
        lo, hi = (g, h) if g["implied_ploidy"] < h["implied_ploidy"] else (h, g)
        return multiple_of(lo, hi, scorer)

    default, tied, held = choose_default(hyps, band, multiple)
    flats = [h for h in hyps if h["flat"]]
    for h in hyps:
        for key in PARTS:
            h[key] = h["raw"][key] - default["raw"][key]
        h["default"] = h is default
        h["tied"] = any(h is t for t in tied)
        h["held"] = any(h is x for x in held)
    for r, h in enumerate(sorted(hyps, key=lambda h: (h["joint"], h["implied_ploidy"])), start=1):
        h["rank"] = r
    flat_ids = ", ".join(str(h["id"]) for h in sorted(flats, key=lambda h: h["id"]))
    behind, doubles, others, costly, limited = [], [], [], [], []
    for h in hyps:
        if h is default:
            h["relation"] = "the default"
        elif h["held"] and h["joint"] <= band:
            # the convention is what keeps it behind: by its penalty it would lead or tie
            h["relation"] = (f"every change it predicts lies below the detection limit (depth {h['shift_depth']:.3f} "
                             f"log2, minor share {h['shift_share']:.3f} from one half): not preferred over the "
                             f"reading with no change (hypothes{'is' if len(flats) == 1 else 'es'} {flat_ids}), by "
                             f"convention (joint penalty {h['joint']:+.1f} against the default)")
            limited.append(h)
        elif h["tied"] and multiple(h, default):
            h["multiple"] = MULTIPLE_WORDS[multiple(h, default)]
            h["relation"] = (f"not distinguishable from the default: its exact {h['multiple']}"
                             if h["implied_ploidy"] > default["implied_ploidy"]
                             else f"not distinguishable from the default: the default is its exact {h['multiple']}")
            doubles.append(h)
        elif h["tied"]:
            h["relation"] = (f"not distinguishable from the default by the evidence in hand (joint penalty "
                             f"{h['joint']:+.1f} against the default)")
            others.append(h)
        else:
            fit_alleles = h["on_target_part"] + h["two_read_part"]
            fit = h["depth_fit"] + fit_alleles
            by_depth, by_alleles = h["depth_fit"] > band, fit_alleles > band
            if fit > band:
                h["set_by"] = ("depth and alleles" if by_depth and by_alleles else "depth" if by_depth
                               else "alleles" if by_alleles else "depth and alleles together")
                h["relation"] = f"set behind the default by {h['set_by']} (fit {fit:+.1f}, joint penalty {h['joint']:+.1f})"
                behind.append(h)
            else:
                how = (f"fits better than the default by {-fit:.1f}, less than its extra parameters cost "
                       f"({h['joint'] - fit:.1f})" if fit < -band else
                       f"fits no better than the default (fit {fit:+.1f}) and needs more parameters "
                       f"({h['joint'] - fit:.1f})")
                h["relation"] = f"{how}: written behind it (joint penalty {h['joint']:+.1f})"
                costly.append(h)

    def ids(hs):
        return ", ".join(str(h["id"]) for h in sorted(hs, key=lambda h: h["id"]))

    bits = []
    if behind:
        word = ("depth alone" if not have_alleles or all(h["set_by"] == "depth" for h in behind)
                else "depth and alleles")
        bits.append(f"{word} (against hypothes{'is' if len(behind) == 1 else 'es'} {ids(behind)})")
    if doubles or others or costly or limited:
        what = []
        for word in MULTIPLE_WORDS.values():
            hs = [h for h in doubles if h["multiple"] == word]
            if hs:
                what.append(f"hypothes{'is' if len(hs) == 1 else 'es'} {ids(hs)}: exact {word}, not distinguishable")
        if others:
            what.append(f"hypothes{'is' if len(others) == 1 else 'es'} {ids(others)}: within {band:g} of the lowest "
                        "joint penalty, not distinguishable")
        if costly:
            what.append(f"hypothes{'is' if len(costly) == 1 else 'es'} {ids(costly)}: the fit does not pay for "
                        "their extra parameters")
        if limited:
            what.append(f"hypothes{'is' if len(limited) == 1 else 'es'} {ids(limited)}: every change below the "
                        "detection limit, not preferred over the reading with no change")
        bits.append("convention (" + "; ".join(what) + ")")
    decided = "; ".join(bits) if bits else ("depth and alleles" if have_alleles else "depth alone")
    whys = []
    if doubles or others or costly:
        whys.append("among the hypotheses that the evidence does not separate, the one with the fewest copies gained or "
                    "lost against a normal genome, then the lowest ploidy, is written first; a reading that needs a purity or an "
                    "unbalanced state is taken only when it fits better by more than those parameters cost")
    if limited:
        whys.append(f"a hypothesis whose changes all lie below the detection limit (depth {limit_depth:g} log2, "
                    f"minor share {limit_share:g} from one half) is not preferred over a reading with no change")
    if whys:
        why = "; ".join(whys)
    elif behind:
        why = f"lowest joint penalty; the next hypothesis is {min(h['joint'] for h in behind):.1f} higher"
    else:
        why = "the only hypothesis"
    return {"anchors": anchors, "scorer": scorer, "decided": decided, "why": why, "default": default,
            "have_alleles": have_alleles, "engine_choice": engine_choice(hyps, sample, rules)}


# =========================================================================== stretches inside an arm
ALLELE_SEGMENT_COLUMNS = [
    "chrom", "arm", "start", "end", "bins", "bins_with_sites", "part", "stretches_in_arm",
    "on_target_sites", "het_sites_in_band", "het_sites_expected_if_balanced",
    "on_target_minor_share", "on_target_interval", "minor_share_of_rest_of_arm",
    "start_known_to_within_bp", "end_known_to_within_bp",
    "log2_median", "log2_median_of_rest_of_arm", "log2_difference_from_rest_of_arm",
    "two_read_sites", "two_read_rate", "two_read_interval", "two_read_balanced_level",
    "two_read_rate_of_rest_of_arm", "two_read_balanced_level_of_rest_of_arm",
    "two_read_against_rest_of_arm", "cells_of_one_parent_if_two_copies", "statement"]


def segment_arm(curves, sites, unread, penalty, min_sites, min_bins) -> list:
    """
    The cut of one arm into stretches of one minor share: the one with the highest sum, over its
    stretches, of the log-likelihood of each at its own best share, less `penalty` for every cut.
    `curves` holds one row per bin with sites (log-likelihood over the share grid, in genome
    order), `sites` the site count of each. A stretch holds at least min_bins such bins and
    min_sites sites. Returns the stretches as (first row, last row).
    """
    m = len(curves)
    pre = np.vstack([np.zeros((1, curves.shape[1])), np.cumsum(curves, axis=0)])
    cs = np.concatenate([[0], np.cumsum(sites)])
    best = np.full(m + 1, -np.inf)
    best[0] = 0.0
    back = np.zeros(m + 1, dtype=np.int64)
    for j in range(1, m + 1):
        for i in range(j):
            if not np.isfinite(best[i]) or j - i < min_bins or cs[j] - cs[i] < min_sites:
                continue
            v = best[i] + float(level_unread(pre[j] - pre[i], unread).max()) - (penalty if i else 0.0)
            if v > best[j]:
                best[j], back[j] = v, i
    if not np.isfinite(best[m]):
        return [(0, m - 1)]
    out, j = [], m
    while j > 0:
        out.append((int(back[j]), j - 1))
        j = int(back[j])
    return out[::-1]


def allele_segments(sample: Sample, scorer: Scorer, rules: Rules) -> dict:
    """
    Stretches of one minor share inside every arm, read from the on-target sites alone: no depth
    and no hypothesis enters. The likelihood is that of the fit (every bin over the share grid,
    divided by the design effect, a bin allowed to be an exception). Neighbouring stretches whose
    shares differ by less than the detection limit of the minor share are one; a share below the
    limit at which it is read counts as that limit. A cut lies between two bins with sites: it
    is placed half way, and the table says how far apart the outer ends of those two bins are.

    Returns the rows of the table (one per stretch; an arm with no cut is one row); the cuts, each
    as (first bin, last bin, bin half way) of the bins at which the stretch after the cut may
    start; and the edges: the first bin of every arm that holds more than one stretch and the bin
    after such an arm, where a row of the segment table starts as well.
    """
    n = sample.n
    cuts, edges = [], []
    rows = []
    region_bin, keys = sample.arm_regions()
    on = sample.bin_curves is not None
    limit, min_diff = rules.f("two_groups_min_share"), rules.f("detection_limit_minor_share")
    penalty, min_bins = rules.f("allele_segment_penalty"), rules.i("allele_segment_min_bins")
    min_sites = rules.i("on_target_min_region_sites")
    if on:
        q_grid = sample.model.q_grid
        unread = unread_shares(q_grid, rules)
        bin_curves = sample.bin_curves[sample.spread_calibrated]

    def share_text(ev):
        if not ev["on"]:
            return "not assessed", "not assessed"
        q, lo, hi = ev["on"]
        return (f"below {limit:.3f}" if ev["unread"] else fmt(q, 3)), f"{lo:.3f} to {hi:.3f}"

    for k, (ch, arm) in enumerate(keys):
        idx = np.where(region_bin == k)[0]
        a0, b0 = int(idx.min()), int(idx.max())
        single_x = bool(ch == sample.x_name and sample.male)
        with_sites = idx[sample.bin_sites[idx] > 0] if on and not single_x else np.zeros(0, dtype=np.int64)
        pieces, gain = [(a0, b0, None, None)], None
        if single_x:
            why = "a single X has no heterozygous sites: no cut is tried"
        elif not on:
            why = "no on-target allele evidence in this sample: no cut is tried"
        elif len(with_sites) < 2 * min_bins:
            why = f"fewer than {2 * min_bins} bins with on-target sites: no cut is tried"
        else:
            why = "one stretch: no cut fits better by more than its cost"
            curves = bin_curves[with_sites]
            parts = segment_arm(curves, sample.bin_sites[with_sites], unread, penalty, min_sites, min_bins)

            def top(i, j, curves=curves):
                c = level_unread(curves[i: j + 1].sum(axis=0), unread)
                return max(float(q_grid[int(np.argmax(c))]), limit), float(c.max())

            while len(parts) > 1:
                shares = [top(i, j)[0] for i, j in parts]
                gaps = [abs(shares[t + 1] - shares[t]) for t in range(len(parts) - 1)]
                t = int(np.argmin(gaps))
                if gaps[t] >= min_diff - 1e-9:
                    break
                parts[t: t + 2] = [(parts[t][0], parts[t + 1][1])]
            if len(parts) > 1:
                gain = sum(top(i, j)[1] for i, j in parts) - top(0, len(with_sites) - 1)[1]
                pieces, first, before = [], a0, None
                for t, (i, j) in enumerate(parts):
                    if t + 1 < len(parts):
                        left, right = int(with_sites[j]), int(with_sites[parts[t + 1][0]])
                        last = left + (right - left - 1) // 2
                        after = int(sample.end[right]) - int(sample.start[left])
                        cuts.append((left + 1, right, last + 1))
                    else:
                        last, after = b0, None
                    pieces.append((first, last, before, after))
                    first, before = last + 1, after
        if len(pieces) > 1:
            edges.append(a0)
            if b0 + 1 < n and sample.chrom[b0 + 1] == ch:
                edges.append(b0 + 1)
        for a, b, before, after in pieces:
            ev = measured(sample, scorer, a, b, rules)
            share, interval = share_text(ev)
            whole = len(pieces) == 1
            rest = idx[(idx < a) | (idx > b)]
            not_part = "not applicable: the whole arm"
            rest_share = rest_level = rest_diff = rest_two = rest_bal = against = not_part
            own = scorer.level(sample.two_read_factor(np.arange(a, b + 1)))["balanced"]
            if not whole:
                curves_rest, n_rest, n2_rest, d2_rest = scorer.evidence(rest)
                rest_share = "not assessed"
                if curves_rest is not None and n_rest >= min_sites:
                    q_rest = alleles.share_interval(curves_rest[sample.spread_calibrated], q_grid)[0]
                    rest_share = f"below {limit:.3f}" if q_rest < limit - 1e-9 else fmt(q_rest, 3)
                rest_level = fmt(float(np.median(sample.ratio[rest])), 3)
                rest_diff = fmt(float(np.median(sample.ratio[a: b + 1]) - np.median(sample.ratio[rest])), 3)
                least = rules.i("two_read_min_region_sites")
                rest_two = rest_bal = against = "not assessed"
                if sample.has_two_read and n2_rest >= least:
                    rest_two = fmt(d2_rest / n2_rest, 4)
                    other = scorer.level(sample.two_read_factor(rest))["balanced"]
                    rest_bal = fmt(other, 4)
                    if ev["two"]:
                        # the off-target sites of the part against those of the rest of the arm: the
                        # difference of the two rates, each from its own balanced level, in units of
                        # its spread (counting, and the spread between arms that the fit allows)
                        pooled = (ev["d2"] + d2_rest) / (ev["n2"] + n2_rest)
                        sd = float(np.sqrt(pooled * (1.0 - pooled) * (1.0 / ev["n2"] + 1.0 / n2_rest)
                                           + 2.0 * rules.f("two_read_extra_sd") ** 2))
                        z = ((ev["two"][0] - own) - (d2_rest / n2_rest - other)) / sd
                        word = ("lower" if z <= rules.f("two_read_group_z")
                                else "higher" if z >= -rules.f("two_read_group_z") else "not different")
                        against = f"{word} ({z:+.1f} times the spread of the difference)"
            cells = "not assessed"
            if ev["on"]:
                q, lo, hi = ev["on"]
                if ev["unread"]:
                    cells = f"above {1.0 - 2.0 * limit:.2f}"
                elif 0.5 - q < min_diff:
                    cells = "not applicable: the share lies within the detection limit of one half"
                else:
                    cells = f"{1.0 - 2.0 * q:.2f} ({max(0.0, 1.0 - 2.0 * hi):.2f} to {1.0 - 2.0 * lo:.2f})"
            two = ev["two"]
            known = "not applicable: the end of the arm"
            rows.append({
                "chrom": ch, "arm": arm, "start": int(sample.start[a]), "end": int(sample.end[b]), "bins": b - a + 1,
                "bins_with_sites": int((sample.bin_sites[a: b + 1] > 0).sum()),
                "part": "whole arm" if whole else "part of arm", "stretches_in_arm": len(pieces),
                "on_target_sites": ev["n_on"], "het_sites_in_band": ev["in_band"],
                "het_sites_expected_if_balanced": ev["expected"],
                "on_target_minor_share": share, "on_target_interval": interval,
                "minor_share_of_rest_of_arm": rest_share,
                "start_known_to_within_bp": before if before is not None else known,
                "end_known_to_within_bp": after if after is not None else known,
                "log2_median": fmt(float(np.median(sample.ratio[a: b + 1])), 3),
                "log2_median_of_rest_of_arm": rest_level, "log2_difference_from_rest_of_arm": rest_diff,
                "two_read_sites": ev["n2"], "two_read_rate": fmt(two[0], 4) if two else "not assessed",
                "two_read_interval": f"{two[1]:.4f} to {two[2]:.4f}" if two else "not assessed",
                "two_read_balanced_level": fmt(own, 4) if sample.has_two_read else "not assessed",
                "two_read_rate_of_rest_of_arm": rest_two, "two_read_balanced_level_of_rest_of_arm": rest_bal,
                "two_read_against_rest_of_arm": against,
                "cells_of_one_parent_if_two_copies": cells,
                "statement": why if whole else (f"cut where the on-target minor share changes: the "
                                                f"{len(pieces) - 1} cut(s) of this arm fit better than no cut "
                                                f"by {gain:.1f}; each cut costs {penalty:g}"),
            })
    return {"rows": rows, "cuts": cuts, "edges": edges}


def refine_minor(sample: Sample, scorer: Scorer, h: dict, stretches: dict) -> None:
    """
    After the choice: where a stretch of one copy state inside an arm holds more than one allele
    stretch, the minor copies of every part, chosen as the allele part chooses them for the whole
    (the most balanced state unless another fits better by more than the log of the part's
    independent readings), at the purity and the spread of the hypothesis. A hypothesis whose
    purity is not estimable keeps every part at its most balanced state.

    A cut is known only to lie between two bins with sites. Where the copy state of the hypothesis
    changes between those two bins, the cut is taken to lie at that change: one event is then one
    row. Otherwise it lies half way. Sets h["allele_row_start"] (where a row of the segment table
    starts), h["allele_inner"] (where a stretch other than the first of its arm starts) and
    h["allele_break"] (where the minor copies change at such a start).
    """
    row_start = np.zeros(sample.n, dtype=bool)
    inner = np.zeros(sample.n, dtype=bool)
    states = h["states_all"]
    for first, last, half in stretches["cuts"]:
        at_change = [b for b in range(first, last + 1) if states[b] != states[b - 1]]
        c = min(at_change, key=lambda b: abs(b - half)) if at_change else half
        row_start[c] = inner[c] = True
    row_start[stretches["edges"]] = True
    h["allele_row_start"], h["allele_inner"] = row_start, inner
    h["allele_break"] = np.zeros(sample.n, dtype=bool)
    if not inner.any():
        return
    part_of_bin = np.cumsum(row_start)
    if not h["flat"] and scorer.on_target:
        f = h["purity"]
        r = int(np.argmin(np.abs(np.array(sample.spreads) - h["spread"])))
        for row in h["assignment"]:
            ids = part_of_bin[row["idx"]]
            if len(np.unique(ids)) < 2:
                continue
            total = row["total"]
            for s in np.unique(ids):
                part = row["idx"][ids == s]
                curves, n_on, n2, d2 = scorer.evidence(part)
                readings = (n_on / scorer.c if curves is not None else 0.0) + n2
                state_cost = float(np.log(max(readings, 2.0))) if readings > 0 else 0.0
                best = None
                # the most balanced first: it wins where nothing separates
                for m in range(total // 2, -1, -1):
                    q = alleles.minor_share(total, m, f)
                    v = (-2.0 * float(alleles.at_share(curves[r], scorer.q_grid, q)) if curves is not None else 0.0) \
                        + (scorer.two_read_term(n2, d2, q, sample.two_read_factor(part)) if n2 > 0 else 0.0) \
                        + (state_cost if m != total // 2 else 0.0)
                    if best is None or v < best[0]:
                        best = (v, m)
                h["minor_all"][part] = best[1]
    region_bin, _ = sample.arm_regions()
    for c in np.where(inner)[0]:
        arm = np.where(region_bin == region_bin[c])[0]
        left = [int(m) for m in h["minor_all"][arm[arm < c]] if m >= 0]
        right = [int(m) for m in h["minor_all"][arm[arm >= c]] if m >= 0]
        h["allele_break"][c] = bool(left and right and left[-1] != right[0])


def reading_on_target(ev: dict, total: int, normal: int, purity: float, rules: Rules) -> str:
    """
    How the on-target alleles of a region read, with the rule and the words of the engine's
    reading of the two-read rate (reading_two_read), in minor shares: from the share, its
    interval, and the shares that one parent, three copies to one and two copies to one give at
    the purity given. One parent: the share is below the one at which it is read, or the interval
    lies below the share of three to one and the share is nearer to that of one parent. Balanced:
    the interval comes within the detection limit of one half; 'two to one not excluded' where it
    also holds the share of two to one. Unequal: otherwise. One parent at the copies of a normal
    cell is worded 'acquired or constitutional'.
    """
    if ev["on"] is None:
        return f"too few sites ({ev['n_on']}; fewer than {rules.i('on_target_min_region_sites')})"
    q, lo, hi = ev["on"]
    one_parent = "one parent (acquired or constitutional)" if total == normal else "one parent"
    if ev["unread"]:
        return one_parent
    p_lo, p_hi = rules.floats("reading_purity_bounds")
    tf = float(np.clip(purity, p_lo, p_hi))
    q_one = alleles.minor_share(max(1, int(total)), 0, tf)
    q_3to1 = alleles.minor_share(4, 1, tf)
    if hi < q_3to1 and q <= 0.5 * (q_one + q_3to1):
        return one_parent
    if hi >= 0.5 - rules.f("detection_limit_minor_share") - 1e-9:
        return "balanced (two to one not excluded)" if lo <= alleles.minor_share(3, 1, tf) else "balanced"
    return "unequal"


def reading_two_read(n2: int, d2: int, total: int, normal: int, purity: float, anchors: dict, rules: Rules) -> str:
    """
    Ported from evaluation/allele_balance.py (classify_region_allele_balance): how the off-target
    alleles of a region read, from its two-read rate and the 95% interval of the rate. One parent:
    the interval lies below the level of three copies to one and in the range of one parent.
    Unequal: above the range of one parent and below the balanced level. Balanced: above the range
    of one parent and reaching the balanced level; 'two to one not excluded' where the interval
    holds both the two-to-one level and the balanced level. Otherwise inconclusive. One parent at
    the copies of a normal cell is worded 'acquired or constitutional'.
    Changed: the levels are those of the sample's own anchors; the interval is widened by the
    spread between arms that the fit allows the rate (two_read_extra_sd); the wording for X is
    not ported (a single X is not read here).
    """
    least = rules.i("two_read_min_region_sites")
    if n2 < least:
        return f"too few sites ({n2}; fewer than {least})"
    floor, bal = anchors["floor"], anchors["balanced"]
    p_lo, p_hi = rules.floats("reading_purity_bounds")
    tf = float(np.clip(purity, p_lo, p_hi))
    d = d2 / n2
    d_lo, d_hi = wilson_interval(d2, n2)
    extra = 1.96 * rules.f("two_read_extra_sd")
    d_lo, d_hi = d_lo - extra, d_hi + extra
    mu_2to1 = alleles.expected_two_read_rate(2, 1, tf, floor, bal)
    mu_3to1 = alleles.expected_two_read_rate(3, 1, tf, floor, bal)
    mu_one = alleles.expected_two_read_rate(max(1, int(total)), 0, tf, floor, bal)
    spans = d_lo <= mu_2to1 and d_hi >= bal
    ceiling = min(mu_3to1, max(mu_one + rules.f("two_read_one_parent_margin"), 0.5 * (mu_one + mu_3to1)))
    above_one_parent = d_lo > min(mu_one, floor + rules.f("two_read_two_parent_min_above_floor"))
    if d_hi < mu_3to1 and (d_hi <= ceiling or d <= 0.5 * (mu_one + mu_3to1)):
        return "one parent (acquired or constitutional)" if total == normal else "one parent"
    if above_one_parent and d_hi < bal:
        return "unequal"
    if above_one_parent:
        return "balanced (two to one not excluded)" if spans else "balanced"
    return "inconclusive (two to one not excluded)" if spans else "inconclusive"


# =========================================================================== tables of one hypothesis
SEGMENT_COLUMNS = [
    "chrom", "start", "end", "bins", "arms", "total_copies", "minor_copies", "major_to_minor", "altered",
    "takes_part_in_choice", "log2_median", "log2_predicted", "log2_difference",
    "cell_fraction_from_depth", "cell_fraction_from_depth_interval",
    "on_target_sites", "on_target_minor_share", "on_target_interval", "on_target_predicted", "on_target_difference",
    "two_groups_formed", "het_sites_in_band", "het_sites_expected_if_balanced",
    "two_read_sites", "two_read_rate", "two_read_interval", "two_read_predicted", "two_read_difference",
    "two_read_minor_share", "readings_agree", "state_rests_on", "flags",
    "allele_stretch", "allelic_reading", "allelic_reading_rests_on", "reading_on_target", "reading_two_read",
    "allelic_ratio_measured", "allelic_ratio_interval", "measured_agrees_with_predicted",
    "two_read_balanced_level", "copies_expected", "state_against_expected"]


def measured(sample: Sample, scorer: Scorer, a: int, b: int, rules: Rules) -> dict:
    """What was measured on the bins a..b, whatever the hypothesis."""
    curves, n_on, n2, d2 = scorer.region_evidence(a, b)
    out = {"n_on": n_on, "n2": n2, "d2": d2, "on": None, "two": None, "unread": False, "formed": "not assessed",
           "in_band": "not assessed", "expected": "not assessed"}
    is_single_x = bool(sample.is_x[a] and sample.male)
    if curves is not None and n_on >= rules.i("on_target_min_region_sites") and not is_single_x:
        q, lo, hi = alleles.share_interval(curves[sample.spread_calibrated], sample.model.q_grid)
        out["on"] = (q, lo, hi)
        out["unread"] = q < rules.f("two_groups_min_share") - 1e-9
        m = np.zeros(sample.n, dtype=bool)
        m[a: b + 1] = True
        sm = m[sample.site_bin]
        par = sample.calibration["par"]
        corr = sample.calibration["corrected_share"][sm]
        in_band = int(((corr >= rules.f("het_band_low")) & (corr <= rules.f("het_band_high"))).sum())
        exp = float(np.minimum(par["s"] * sample.model.het_prior[sm], sample.model.max_het_prior).sum())
        post = sample.calibration["posterior_het"][sm]
        formed = q >= rules.f("two_groups_min_share") and int((post >= 0.5).sum()) >= rules.i("two_groups_min_sites")
        out.update(in_band=in_band, expected=fmt(exp, 1),
                   formed="yes" if formed else "no: too few heterozygous sites; read from their deficit")
    if sample.has_two_read and n2 >= rules.i("two_read_min_region_sites"):
        lo, hi = wilson_interval(d2, n2)
        out["two"] = (d2 / n2, lo, hi)
    return out


def share_from_two_read(rate, anchors) -> float:
    """Minor share that gives the two-read rate (the inverse of the expectation)."""
    span = max(anchors["balanced"] - anchors["floor"], 1e-6)
    bf = float(np.clip((rate - anchors["floor"]) / span, 0.0, 1.0))
    return 0.5 * (1.0 - float(np.sqrt(max(0.0, 1.0 - bf))))


def cell_fraction_from_depth(level, n_bins, sigma, total, base, purity):
    """
    Share of all cells that carry the segment's state, the other tumour cells holding the baseline
    state: from the segment's median ratio against the hypothesis's level of the baseline.
    """
    if total == base:
        return None
    base_lin = 2.0 * (1.0 - purity) + purity * base

    def phi(log2_vs_base):
        lin = base_lin * (2.0 ** log2_vs_base)
        return float(np.clip((lin - base_lin) / (total - base), 0.0, 1.0))

    se = sigma / np.sqrt(max(n_bins, 1))
    vals = sorted([phi(level - 1.96 * se), phi(level + 1.96 * se)])
    return phi(level), vals[0], vals[1]


def depth_levels(sample: Sample, scorer: Scorer, h: dict) -> tuple:
    """Of one hypothesis: the copies most of the genome holds, the log2 level those copies predict at
    its purity, and the offset of the measured ratios from the predicted ones."""
    cnv = scorer.cnv
    f = h["purity"]
    ploidy = h["implied_ploidy"]
    base = int(round(cnv[h["baseline_state"]]))
    base_level = float(np.log2((2.0 * (1.0 - f) + f * base) / (2.0 * (1.0 - f) + f * ploidy)))
    offset = float(np.median(sample.ratio[scorer.scored]
                             - np.log2((2.0 * (1.0 - f) + f * cnv[h["states_all"]][scorer.scored])
                                       / (2.0 * (1.0 - f) + f * ploidy))))
    return base, base_level, offset


def cell_fraction_of_change(sample: Sample, scorer: Scorer, h: dict, change: dict) -> dict:
    """
    Share of all cells that carry one change of the karyotype, from depth: the median ratio of the
    bins of the change that hold its copies, against the copies the change is written against (those
    of the chromosome or arm that holds it; the other tumour cells are taken to hold them). Normal
    cells hold two copies, and one on the single X of a male. For a change of a whole stretch against
    the copies most of the genome holds, this is cell_fraction_from_depth() of the segment table.
    Where the depth cannot give the share, the reason is written instead.
    """
    total, against = int(change["total_copies"]), int(change["copies_against"])
    why = None
    if h["flat"]:
        why = "not estimable: the purity of this hypothesis is not estimable"
    elif total == against:
        why = "not estimable from depth: the number of copies is unchanged"
    else:
        copies = scorer.cnv[h["states_all"]].round().astype(int)
        idx = np.where((sample.chrom == change["chrom"]) & (sample.start >= int(change["start"]))
                       & (sample.end <= int(change["end"])) & (copies == total))[0]
        if len(idx) == 0:
            why = "not estimable: no bin of the change holds the copies it is counted at"
    if why:
        return {"cell_fraction": why, "cell_fraction_interval": "not applicable",
                "cell_fraction_rests_on": "nothing"}
    f = h["purity"]
    base, base_level, offset = depth_levels(sample, scorer, h)
    normal = 1.0 if (change["chrom"] == sample.x_name and sample.male) else 2.0
    base_lin = 2.0 * (1.0 - f) + f * base
    level = float(np.median(sample.ratio[idx])) - offset - base_level

    def phi(log2_vs_base):
        lin = 0.5 * normal * base_lin * (2.0 ** log2_vs_base)
        return float(np.clip((lin - normal * (1.0 - f) - f * against) / (total - against), 0.0, 1.0))

    se = h["sigma_scored"] / np.sqrt(len(idx))
    vals = sorted([phi(level - 1.96 * se), phi(level + 1.96 * se)])
    return {"cell_fraction": f"{phi(level):.2f}", "cell_fraction_interval": f"{vals[0]:.2f} to {vals[1]:.2f}",
            "cell_fraction_rests_on": f"depth of {len(idx)} bins at {total} cop{'y' if total == 1 else 'ies'}, "
                                      f"against {against}"}


def hypothesis_tables(sample: Sample, h: dict, scored: dict, rules: Rules, complement: dict):
    """Segment rows and arm rows of one hypothesis, with measured against predicted values.
    `complement` is the table of sex complements: a row on X is altered against its copies."""
    scorer, anchors = scored["scorer"], scored["anchors"]
    cnv = scorer.cnv
    f = h["purity"]
    ploidy = h["implied_ploidy"]
    base, base_level, offset = depth_levels(sample, scorer, h)
    x_ref = karyo.sex_copies(complement, base, sample.sex)[0]

    def minor_of(a, b):
        mn = h["minor_all"][a: b + 1]
        mn = mn[mn >= 0]
        return int(np.bincount(mn).argmax()) if len(mn) else None

    agree_max = rules.f("agreement_max_difference")
    no_purity = "not assessed: the purity of this hypothesis is not estimable"

    # the purity at which the readings are made: where it is not estimable, as if every cell held
    # the state
    f_read = 1.0 if h["flat"] else f
    row_start = h.get("allele_row_start")
    share_tolerance = rules.f("detection_limit_minor_share")

    def row_for(a, b, st, long_seg, minor, part=False):
        total = int(round(cnv[st]))
        is_single_x = bool(sample.is_x[a] and sample.male)
        ref_total = karyo.expected_of(sample.chrom[a], base, sample.x_name, x_ref)
        ev = measured(sample, scorer, a, b, rules)
        # the two levels of the two-read rate of this stretch
        level = scorer.level(sample.two_read_factor(np.arange(a, b + 1)))
        if is_single_x:
            pred_lin = (1.0 * (1.0 - f) + f * cnv[st]) / (0.5 * (2.0 * (1.0 - f) + f * ploidy))
            q_pred = None
        else:
            pred_lin = (2.0 * (1.0 - f) + f * cnv[st]) / (2.0 * (1.0 - f) + f * ploidy)
            q_pred = alleles.minor_share(total, minor, f) if minor is not None else None
        med = float(np.median(sample.ratio[a: b + 1]))
        pred = float(np.log2(max(pred_lin, 1e-4))) + offset
        altered = total != ref_total or (minor is not None and minor != total // 2)
        depth_known = not (h["flat"] and total != ref_total)
        share_known = q_pred is not None and not (h["flat"] and minor != total // 2)
        cf = None
        if long_seg and not is_single_x and total != base and not h["flat"]:
            cf = cell_fraction_from_depth(med - offset - base_level, b - a + 1, h["sigma_scored"], total, base, f)
        on, two = ev["on"], ev["two"]
        limit = rules.f("two_groups_min_share")
        on_diff = None
        if on and share_known:
            # a share below the limit is not read: the difference is the smallest there can be
            on_diff = (0.0 if q_pred < limit else limit - q_pred) if ev["unread"] else on[0] - q_pred
        two_pred = alleles.two_read_rate_at_share(q_pred, level["floor"], level["balanced"]) \
            if share_known else None
        two_share = share_from_two_read(two[0], level) if two else None
        if on and two:
            lo2, hi2 = share_from_two_read(two[1], level), share_from_two_read(two[2], level)
            ok = abs(on[0] - two_share) <= agree_max or not (on[2] < lo2 or hi2 < on[1])
            agree = "agree" if ok else "disagree"
        elif on or two:
            agree = "one side not assessable: " + ("off target" if on else "on target")
        else:
            agree = "neither side assessable"
        if not long_seg:
            rests = "depth alone: shorter than the segments that take part in the choice"
        elif is_single_x:
            rests = "depth alone: a single X has no heterozygous sites"
        elif on and two:
            rests = "depth, on-target alleles and off-target alleles"
        elif on:
            rests = "depth and on-target alleles"
        elif two:
            rests = "depth and off-target alleles"
        else:
            rests = "depth alone: too few sites for alleles"
        flags = []
        if sample.candidate_bin[a: b + 1].all():
            flags.append("candidate reference artefact: every bin reads low in every sample of the run")
        if not long_seg:
            flags.append(f"shorter than {scorer.min_bins} bins")
        if ev["unread"]:
            flags.append(f"on-target minor share below {limit:.3f}: too few heterozygous sites to form the two "
                         "groups; one parent is read from their deficit, the share itself is not read")
        arms = sorted(set(sample.arm[a: b + 1]))
        if part:
            flags.append("part of a stretch of one copy state, cut where the on-target minor share changes")
        normal = karyo.expected_of(sample.chrom[a], 2, sample.x_name, 1 if sample.male else 2)
        if is_single_x:
            word_on = word_two = word = "not applicable: a single X has no heterozygous sites"
            word_rests = "nothing"
        else:
            word_on = reading_on_target(ev, total, normal, f_read, rules)
            word_two = (reading_two_read(ev["n2"], ev["d2"], total, normal, f_read, level, rules)
                        if sample.has_two_read else "not assessed: no off-target allele evidence in this sample")
            if on:
                word, word_rests = word_on, "on-target sites"
            elif two:
                word, word_rests = word_two, "off-target two-read sites"
            else:
                word, word_rests = f"too few sites (on target {ev['n_on']}, two-read {ev['n2']})", "nothing"
        # major to minor in the sample as it was sequenced, normal cells included: from the share
        ratio = ratio_interval = "not assessed"
        if on:
            def to_ratio(q):
                return (1.0 - q) / q
            if ev["unread"]:
                ratio = f"above {to_ratio(limit):.1f}"
                ratio_interval = f"{to_ratio(on[2]):.2f} or more" if on[2] > 0 else "not assessed"
            else:
                ratio = f"{to_ratio(on[0]):.2f}"
                ratio_interval = (f"{to_ratio(on[2]):.2f} to {to_ratio(on[1]):.2f}" if on[1] > 0
                                  else f"{to_ratio(on[2]):.2f} or more")
        # whether what was measured is what the hypothesis predicts, on the evidence the reading
        # rests on: the predicted share lies in the interval of the measured one, or no further
        # from it than the method tells two shares apart
        if is_single_x:
            fits = "not applicable: a single X has no heterozygous sites"
        elif not share_known:
            fits = "not assessed: the hypothesis predicts no share here"
        elif on:
            if ev["unread"]:
                fits = "agree" if q_pred <= limit + share_tolerance else "differ"
            else:
                fits = "agree" if on[1] <= q_pred <= on[2] or abs(on[0] - q_pred) <= share_tolerance else "differ"
        elif two:
            wide = 1.96 * rules.f("two_read_extra_sd")
            fits = "agree" if two[1] - wide <= two_pred <= two[2] + wide else "differ"
        else:
            fits = f"not assessed: too few sites (on target {ev['n_on']}, two-read {ev['n2']})"
        return {
            "chrom": sample.chrom[a], "start": int(sample.start[a]), "end": int(sample.end[b]), "bins": b - a + 1,
            "arms": "".join(arms), "total_copies": total,
            "minor_copies": minor if minor is not None else "not assessed",
            "major_to_minor": f"{total - minor}:{minor}" if minor is not None else "not assessed",
            "altered": "yes" if altered else "no", "takes_part_in_choice": "yes" if long_seg else "no",
            "log2_median": fmt(med, 3), "log2_predicted": fmt(pred, 3) if depth_known else no_purity,
            "log2_difference": fmt(med - pred, 3) if depth_known else no_purity,
            "cell_fraction_from_depth": fmt(cf[0], 2) if cf else ("not applicable" if not altered or h["flat"]
                                                                  else "not assessed"),
            "cell_fraction_from_depth_interval": f"{cf[1]:.2f} to {cf[2]:.2f}" if cf else "not applicable",
            "on_target_sites": ev["n_on"],
            "on_target_minor_share": (f"below {limit:.3f}" if ev["unread"] else fmt(on[0], 3)) if on else "not assessed",
            "on_target_interval": f"{on[1]:.3f} to {on[2]:.3f}" if on else "not assessed",
            "on_target_predicted": fmt(q_pred, 3) if share_known else "not assessed",
            "on_target_difference": fmt(on_diff, 3) if on_diff is not None else "not assessed",
            "two_groups_formed": ev["formed"], "het_sites_in_band": ev["in_band"],
            "het_sites_expected_if_balanced": ev["expected"],
            "two_read_sites": ev["n2"],
            "two_read_rate": fmt(two[0], 4) if two else "not assessed",
            "two_read_interval": f"{two[1]:.4f} to {two[2]:.4f}" if two else "not assessed",
            "two_read_predicted": fmt(two_pred, 4) if two_pred is not None else "not assessed",
            "two_read_difference": fmt(two[0] - two_pred, 4) if two and two_pred is not None else "not assessed",
            "two_read_minor_share": fmt(two_share, 3) if two else "not assessed",
            "readings_agree": agree, "state_rests_on": rests, "flags": "; ".join(flags) if flags else "none",
            "allele_stretch": "part: cut by the allele stretches of its arm" if part else "whole",
            "allelic_reading": word, "allelic_reading_rests_on": word_rests,
            "reading_on_target": word_on, "reading_two_read": word_two,
            "allelic_ratio_measured": ratio, "allelic_ratio_interval": ratio_interval,
            "measured_agrees_with_predicted": fits,
            "two_read_balanced_level": fmt(level["balanced"], 4) if sample.has_two_read else "not assessed",
        }

    seg_rows = []
    for a, b, st in segments_of(h["states_all"], sample.chrom):
        long_seg = b - a + 1 >= scorer.min_bins
        starts = [a] + ([i for i in range(a + 1, b + 1) if row_start[i]] if row_start is not None else [])
        for t, pa in enumerate(starts):
            pb = starts[t + 1] - 1 if t + 1 < len(starts) else b
            seg_rows.append(row_for(pa, pb, st, long_seg, minor_of(pa, pb), part=len(starts) > 1))
    # arms: measured on the whole arm; the state is the one of most of its bins
    arm_rows = []
    region_bin, keys = sample.arm_regions()
    share_min = rules.f("whole_chromosome_min_share")
    for k, (ch, arm) in enumerate(keys):
        idx = np.where(region_bin == k)[0]
        a, b = int(idx.min()), int(idx.max())
        st_bins = h["states_all"][idx]
        st = int(np.bincount(st_bins, minlength=N_STATES).argmax())
        share = float(np.mean(st_bins == st))
        mn = h["minor_all"][idx][st_bins == st]
        mn = mn[mn >= 0]
        row = row_for(a, b, st, True, int(np.bincount(mn).argmax()) if len(mn) else None)
        row["arms"] = arm
        row["flags"] = ("one state" if share >= share_min
                        else f"mixed: {share:.0%} of the bins are in the state shown")
        inside = int(h["allele_inner"][idx].sum()) if "allele_inner" in h else 0
        if inside:
            row["flags"] += f"; {inside + 1} stretches of one minor share inside this arm: see the segment table"
        row["allele_stretch"] = "whole arm"
        row["state_rests_on"] = "state of most bins of the arm; measured values are of the whole arm"
        arm_rows.append(row)
    return seg_rows, arm_rows


INDEX_COLUMNS = [
    "hypothesis", "default", "rank_by_joint_penalty", "what_decided_the_default", "why", "relation_to_default",
    "starting_ploidies", "listed_as", "ploidy", "chromosomes", "changes_from_a_normal_genome",
    "largest_predicted_change", "purity", "purity_interval", "purity_rests_on",
    "purity_from_depth", "purity_from_on_target", "purity_from_two_read",
    "joint_penalty", "depth_part", "depth_fit", "segment_cost", "allele_part", "on_target_part", "two_read_part",
    "allele_state_cost", "purity_parameter_cost", "on_target_spread",
    "engine_penalty", "engine_tumour_fraction", "engine_choice",
    "segments_in_choice", "altered_segments", "short_segments", "allele_reading", "karyotype",
    "iscn_karyotype", "iscn_sequence_based", "stated_blast_percent", "flow_dna_index", "dna_index_of_hypothesis", "dna_index_statement"]


def purity_text(p):
    return "not estimable" if p is None else f"{p[0]:.2f} ({p[1]:.2f} to {p[2]:.2f})"


def allele_reading(h, seg_rows, sample: Sample) -> str:
    if sample.bin_curves is None and not sample.has_two_read:
        return "not assessed: no allele evidence"
    worst = max((abs(float(r["on_target_difference"])) for r in seg_rows
                 if r["takes_part_in_choice"] == "yes" and r["on_target_difference"] != "not assessed"), default=None)
    worst2 = max((abs(float(r["two_read_difference"])) for r in seg_rows
                  if r["takes_part_in_choice"] == "yes" and r["two_read_difference"] != "not assessed"), default=None)
    bits = [f"allele part {h['allele_part']:+.1f} against the default"]
    if worst is not None:
        bits.append(f"largest on-target difference from predicted {worst:.3f}")
    if worst2 is not None:
        bits.append(f"largest two-read difference from predicted {worst2:.4f}")
    return "; ".join(bits)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--bins", required=True, type=Path, help="<sample>.cn_bins.tsv, or any table with its columns")
    ap.add_argument("--two-read", type=Path)
    ap.add_argument("--two-read-heterozygosity", type=Path,
                    help="per bin, how often the off-target sites are heterozygous in the population "
                         "(copy_number_site_heterozygosity.py): every stretch then has its own balanced level")
    ap.add_argument("--two-read-level-files", default="", help="state of the folder that holds that table, as "
                                                               "the checksum check wrote it")
    ap.add_argument("--on-target-sites", type=Path)
    ap.add_argument("--excluded-windows", type=Path)
    ap.add_argument("--candidate-bins", type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--classes", required=True, type=Path)
    ap.add_argument("--lesions", required=True, type=Path)
    ap.add_argument("--sex-complement", required=True, type=Path,
                    help="assets/karyotype_sex_complement.tsv: copies of X and Y expected at each ploidy level")
    ap.add_argument("--cytobands", type=Path, help="cytoband table of the genome build of the bins; with "
                                                   "--iscn-terms and --genome-build, the two ISCN lines are written")
    ap.add_argument("--iscn-terms", type=Path, help="assets/karyotype_iscn_terms.tsv")
    ap.add_argument("--genome-build", default="", help="name of the genome build as the sequence-based line gives it")
    ap.add_argument("--blast-percent", default="", help="stated blast percentage; shown beside, passed to no rule")
    ap.add_argument("--blast-percent-env", default="", metavar="VARIABLE",
                    help="name of the environment variable that holds the stated blast percentage, in place of "
                         "--blast-percent: the value is then on no command line. Not set, empty or '.': not given")
    ap.add_argument("--dna-index", default="", help="flow DNA index; shown beside, passed to no rule")
    ap.add_argument("--port-source", type=Path, help="assets/copy_number_port_source.tsv: its commit is written "
                                                     "into the record of the fit")
    ap.add_argument("--reference-files", default="", help="state of the reference files as the checksum check "
                                                          "printed it; written into the record of the fit")
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    sample = Sample(args, rules)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    pre = args.out_dir / args.sample
    n_auto = int(sample.is_auto.sum())
    if n_auto < rules.i("min_valid_autosomal_bins"):
        die(f"{args.bins}: {n_auto} usable autosomal bins, fewer than the rules ask for")
    sample.calibrate()
    fits = fit_grid(sample.ratio[sample.is_auto], sample.chrom[sample.is_auto], rules)
    hyps = assemble_hypotheses(fits, rules)
    n_assembled = len(hyps)
    scored = score_hypotheses(sample, hyps, rules)
    scorer = scored["scorer"]
    classes = karyo.read_classes(args.classes)
    lesions = karyo.read_lesions(args.lesions)
    complement = karyo.read_sex_complement(args.sex_complement)
    given = [bool(args.cytobands), bool(args.iscn_terms), bool(args.genome_build.strip())]
    if any(given) and not all(given):
        die("the two ISCN lines need --cytobands, --iscn-terms and --genome-build together")
    iscn_terms = iscn.read_terms(args.iscn_terms) if args.iscn_terms else None
    cytobands = iscn.read_cytobands(args.cytobands) if args.cytobands else None
    blast = args.blast_percent.strip()
    if args.blast_percent_env:
        if blast:
            sys.exit("ERROR: give --blast-percent or --blast-percent-env, not both")
        blast = os.environ.get(args.blast_percent_env, "").strip()
        blast = "" if blast == "." else blast
    blast = blast or "not given"
    dna_index = args.dna_index.strip() or "not given"
    index_rows = []
    stretches = allele_segments(sample, scorer, rules)
    for h in hyps:
        refine_minor(sample, scorer, h, stretches)
        seg_rows, arm_rows = hypothesis_tables(sample, h, scored, rules, complement)
        k = karyo.describe(sample, h, seg_rows, scorer, classes, lesions, rules, complement)
        # every row against the copies its chromosome is expected to hold under this hypothesis:
        # loss, gain, one parent or unchanged, the state the picture colours a line by
        for r in seg_rows + arm_rows:
            expected = karyo.expected_of(r["chrom"], k["baseline_copies"], sample.x_name, k["x_copies_expected"])
            r["copies_expected"] = str(expected)
            r["state_against_expected"] = karyo.state_of(
                {"total_copies": str(r["total_copies"]), "minor_copies": str(r["minor_copies"])},
                expected, bool(sample.male and r["chrom"] == sample.x_name))
        notes = [f"copy_number_fit.py {__version__}; hypothesis {h['id']} of {len(hyps)}; "
                 f"{'the default' if h['default'] else 'not the default'}; predicted values are at this "
                 f"hypothesis's purity"]
        write_table(f"{pre}.cn_h{h['id']}.segments.tsv", SEGMENT_COLUMNS, seg_rows, notes=notes)
        write_table(f"{pre}.cn_h{h['id']}.arms.tsv", SEGMENT_COLUMNS, arm_rows, notes=notes)
        flat = h["flat"]
        purity_cell = "not estimable from copy number" if flat else f"{h['purity']:.2f}"
        k["purity"] = purity_cell
        k["what_decided_the_default"] = scored["decided"]
        k["default"] = bool(h["default"])
        k["relation_to_default"] = h["relation"]
        k["sex"], k["sex_source"] = sample.sex, sample.sex_source
        for change in k["abnormalities"]:
            change.update(cell_fraction_of_change(sample, scorer, h, change))
        k.update(iscn.lines(k, cytobands, iscn_terms, args.genome_build.strip()) if cytobands
                 else iscn.not_written(iscn_terms))
        with open(f"{pre}.cn_h{h['id']}.karyotype.json", "w") as fh:
            json.dump(k, fh, indent=1, sort_keys=True)
            fh.write("\n")
        with open(f"{pre}.cn_h{h['id']}.karyotype.txt", "w") as fh:
            fh.write(k["line"] + "\n")
            fh.write(f"iscn_karyotype: {k['iscn_karyotype']}\n")
            fh.write(f"iscn_sequence_based: {k['iscn_sequence_based']}\n")
        dna_h = h["implied_ploidy"] / 2.0
        if dna_index == "not given":
            dna_stmt = "no flow DNA index was given"
        else:
            try:
                gap = abs(float(dna_index) - dna_h)
                dna_stmt = (f"the stated DNA index {float(dna_index):.2f} is {gap:.2f} from this hypothesis "
                            f"({dna_h:.2f}); shown for the reader, passed to no rule")
            except ValueError:
                dna_stmt = "the stated DNA index is not a number"
        rests = "; ".join(
            f"{r['chrom']}:{int(r['start']) // 1000000}-{int(r['end']) // 1000000} Mb ({r['bins']} bins, "
            f"{r['on_target_sites']} on-target sites, {r['two_read_sites']} two-read sites)"
            for r in seg_rows if r["altered"] == "yes" and r["takes_part_in_choice"] == "yes")
        if flat:
            wp = h["with_purity"]
            rests = (f"nothing: no prediction of this reading depends on the purity; the best reading with a purity "
                     f"({wp['purity']:.2f}) fits {wp['fit_gain']:.1f} better and costs {wp['cost']:.1f} more")
        elif not rests:
            rests = "the allele shares of the whole genome: no segment differs from the others"
        pj = h["purity_joint"]
        tf = fmt(h["tumor_fraction"], 2)
        if h["same_states_engine_fractions"]:
            tf += "; fits with the same states: " + ", ".join(f"{x:.2f}" for x in h["same_states_engine_fractions"])
        index_rows.append({
            "hypothesis": h["id"], "default": "yes" if h["default"] else "no", "rank_by_joint_penalty": h["rank"],
            "what_decided_the_default": scored["decided"], "why": scored["why"],
            "relation_to_default": h["relation"],
            "starting_ploidies": "; ".join(h["starts"]) if h["starts"] else "none: not the best fit of any start",
            "listed_as": h["listed_as"], "ploidy": fmt(h["implied_ploidy"], 2), "chromosomes": k["chromosomes"],
            "changes_from_a_normal_genome": h["changes_from_normal"],
            "largest_predicted_change": h["largest_change"],
            "purity": purity_cell,
            "purity_interval": "not estimable" if flat or pj is None else f"{pj[1]:.2f} to {pj[2]:.2f}",
            "purity_rests_on": rests,
            "purity_from_depth": "not estimable" if flat else purity_text(h["purity_depth"]),
            "purity_from_on_target": "not estimable" if flat else purity_text(h["purity_on_target"]),
            "purity_from_two_read": "not estimable" if flat else purity_text(h["purity_two_read"]),
            **{("joint_penalty" if key == "joint" else key): fmt(h[key], 1) for key in PARTS},
            "on_target_spread": fmt(h["spread"], 4) if h["spread"] is not None else "not assessed",
            "engine_penalty": fmt(h["engine_penalty_above_best"], 1),
            "engine_tumour_fraction": tf,
            "engine_choice": "yes" if scored["engine_choice"] == h["id"] else "no",
            "segments_in_choice": len(h["regions"]), "altered_segments": k["altered_segments"],
            "short_segments": k["short_segments"], "allele_reading": allele_reading(h, seg_rows, sample),
            "karyotype": k["line"], "iscn_karyotype": k["iscn_karyotype"], "iscn_sequence_based": k["iscn_sequence_based"],
            "stated_blast_percent": blast, "flow_dna_index": dna_index,
            "dna_index_of_hypothesis": fmt(dna_h, 2), "dna_index_statement": dna_stmt,
        })
    index_rows.sort(key=lambda r: (r["default"] != "yes", r["rank_by_joint_penalty"]))
    write_table(f"{pre}.cn_hypotheses.tsv", INDEX_COLUMNS, index_rows, notes=[
        f"copy_number_fit.py {__version__}; every penalty is the difference from the default hypothesis; "
        "joint_penalty = depth_part + allele_part + purity_parameter_cost; depth_part = depth_fit + segment_cost; "
        "allele_part = on_target_part + two_read_part + allele_state_cost",
        "engine_penalty, engine_tumour_fraction and engine_choice are what the engine's own rule by depth "
        "would give; they are printed for comparison and decide nothing",
        "largest_predicted_change: the largest shift the hypothesis predicts, at its purity, against a genome "
        "with no change, on the segments that take part in the choice; a hypothesis with every change below "
        "the detection limit is not preferred over a reading with no change, by convention, and can still be "
        "selected",
        "iscn_karyotype and iscn_sequence_based: the changes of the column karyotype, one for one, in the notation of ISCN: "
        "with cytogenetic bands and no base coordinates, and with genome build, band range, first and last base, "
        "copies and, in square brackets, the share of all cells read from the depth of the change; "
        + (f"bands from {args.cytobands.name}, notation and wording from {args.iscn_terms.name}" if cytobands
           else "not written in this run"),
        f"sex chromosomes: the copies of X and of Y expected at each ploidy level are those of "
        f"{args.sex_complement.name}; a gain or a loss of a sex chromosome is written against them"])
    cuts = len(stretches["cuts"])
    write_table(f"{pre}.cn_allele_segments.tsv", ALLELE_SEGMENT_COLUMNS, stretches["rows"], notes=[
        f"copy_number_fit.py {__version__}; stretches of one minor share inside every arm, read from the "
        "on-target sites alone: no depth and no hypothesis enters, and the stretches take no part in the choice "
        "of the default",
        f"{cuts} cut(s) in this sample; a cut pays {rules.f('allele_segment_penalty'):g} in log-likelihood, a "
        f"stretch holds at least {rules.i('allele_segment_min_bins')} bins with sites and "
        f"{rules.i('on_target_min_region_sites')} sites, and neighbours whose shares differ by less than "
        f"{rules.f('detection_limit_minor_share'):g} are one",
        "cells_of_one_parent_if_two_copies: the share of all cells in which the stretch would be of one "
        "parent, were its copies two in every cell: one minus twice the minor share. It is a way to read the "
        "share, not a finding: three copies at two to one give a share of one third in every cell",
        "start_known_to_within_bp, end_known_to_within_bp: the distance between the outer ends of the two bins "
        "with sites that the cut lies between; the cut is written half way",
        "two_read_against_rest_of_arm: the off-target sites are a second reading of the same stretch. A stretch "
        "of one parent that covers its megabases lowers their rate; a few windows of the panel that read alike "
        "do not"])
    cal_rows = calibration_rows(sample, scored, hyps, rules)
    write_table(f"{pre}.cn_calibration.tsv", ["item", "value", "interval", "statement"], cal_rows,
                notes=[f"copy_number_fit.py {__version__}; calibration of the allele evidence of this sample"])
    summary = {
        "sample": args.sample, "version": __version__, "hypotheses": len(hyps),
        "fits_with_the_states_of_another": n_assembled - len(hyps),
        "distinct_solutions_by_engine_penalty": sum(h["listed_as"].startswith("distinct") for h in hyps),
        "default_hypothesis": scored["default"]["id"], "what_decided_the_default": scored["decided"],
        "why": scored["why"], "bins_used": sample.n, "bins_scored": scorer.n_scored,
        "independent_readings": round(scorer.n_readings, 1),
        "on_target_sites_used": int(sample.bin_sites[scorer.scored].sum()),
        "on_target_sites_in_excluded_windows": sample.sites_dropped_windows,
        "on_target_design_effect": (sample.calibration["design_effect"] if sample.calibration is not None
                                    else None),
        "on_target_evidence_used": bool(scorer.on_target),
        "on_target_exception_chance": sample.exception_chance,
        "on_target_exception_bins": int(sample.exception_bins.sum()),
        "allele_stretch_cuts": cuts,
        "two_read_evidence_used": bool(sample.has_two_read),
        "two_read_level_per_stretch": bool(sample.has_two_het),
        "two_read_heterozygosity_table": (args.two_read_heterozygosity.name if args.two_read_heterozygosity
                                          else "not given"),
        "two_read_level_files": args.two_read_level_files.strip() or "not given",
        "two_read_anchors": scored["anchors"], "sex": "male" if sample.male else "female or not determined",
        "sex_as_the_bin_step_wrote_it": sample.sex, "sex_source": sample.sex_source,
        "sex_complement_table": args.sex_complement.name,
        "iscn_lines": ({"genome_build": args.genome_build.strip(), "cytobands": args.cytobands.name,
                        "terms": args.iscn_terms.name, "version": iscn.__version__} if cytobands
                       else "not written: no cytoband table was given"),
        "stated_blast_percent": blast, "flow_dna_index": dna_index, "rules_used": sorted(rules.used),
        "engine_source_commit": source_commit(args.port_source),
        "reference_files": args.reference_files.strip() or "not given",
    }
    with open(f"{pre}.cn_fit.json", "w") as fh:
        json.dump(summary, fh, indent=1, sort_keys=True)
        fh.write("\n")
    d = scored["default"]
    print(f"{args.sample}: {len(hyps)} hypotheses; default {d['id']} (ploidy {d['implied_ploidy']:.2f}), "
          f"decided by {scored['decided']}")
    return 0


def calibration_rows(sample: Sample, scored: dict, hyps: list, rules: Rules) -> list:
    rows = []
    an = scored["anchors"]
    rows.append({"item": "two-read one-parent level", "value": fmt(an["floor"], 4), "interval": "not assessed",
                 "statement": an["floor_source"]})
    rows.append({"item": "two-read balanced level", "value": fmt(an["balanced"], 4), "interval": "not assessed",
                 "statement": an["balanced_source"]})
    if sample.has_two_read:
        # the spread of the two-read rate between the arms that the default calls balanced: around
        # one level, around the level of each arm, and what counting alone gives
        scorer = scored["scorer"]
        region_bin, keys = sample.arm_regions()
        d = scored["default"]
        one, own, counting, factors = [], [], [], []
        for k in range(len(keys)):
            idx = np.where((region_bin == k) & sample.is_auto)[0]
            n2, d2 = int(sample.two_sites[idx].sum()), int(sample.two_diff[idx].sum())
            mn = d["minor_all"][idx]
            tot = scorer.cnv[d["states_all"][idx]].round().astype(int)
            if n2 < rules.i("two_read_min_region_sites") or not (mn >= 0).any() \
                    or not np.all(mn[mn >= 0] * 2 == tot[mn >= 0]):
                continue
            factor = sample.two_read_factor(idx)
            rate = d2 / n2
            one.append(rate - an["balanced"])
            own.append(rate - scorer.level(factor)["balanced"])
            counting.append(rate * (1.0 - rate) / n2)
            factors.append(factor)
        if sample.has_two_het and len(one) >= 3:
            rows.append({
                "item": "two-read balanced level of every stretch", "value": "used", "interval": "not assessed",
                "statement": (f"the level of a stretch is the one-parent level plus the distance of the balanced "
                              f"level from it, times how often the off-target sites of the stretch are heterozygous "
                              f"in the population against those of the sample; over the {len(one)} arms that the "
                              f"default calls balanced that factor runs from {min(factors):.3f} to {max(factors):.3f}; "
                              f"their rates spread {float(np.sqrt(np.mean(np.square(one)))):.4f} around one level, "
                              f"{float(np.sqrt(np.mean(np.square(own)))):.4f} around the level of each arm, and "
                              f"{float(np.sqrt(np.mean(counting))):.4f} from counting alone")})
        else:
            rows.append({
                "item": "two-read balanced level of every stretch", "value": "not used", "interval": "not assessed",
                "statement": ("no table of expected heterozygosity was given: one balanced level holds for the "
                              "whole sample" if not sample.has_two_het else
                              "fewer than three arms that the default calls balanced: the spread is not measured")
                             + (f"; over {len(one)} arms that the default calls balanced the rates spread "
                                f"{float(np.sqrt(np.mean(np.square(one)))):.4f} around the level and "
                                f"{float(np.sqrt(np.mean(counting))):.4f} from counting alone" if one else "")})
    cal = sample.calibration
    if cal is None:
        rows.append({"item": "on-target calibration", "value": "not assessed", "interval": "not assessed",
                     "statement": "no on-target sites were given, or too few"})
        return rows
    par = cal["par"]
    bal = par["w"] / (1.0 + par["w"])
    rows.append({"item": "reference bias: weight of alternate reads", "value": fmt(par["w"], 3),
                 "interval": (f"{cal['bias_low']:.3f} to {cal['bias_high']:.3f}"
                              if np.isfinite(cal["bias_low"]) else "not assessed"),
                 "statement": f"{cal['bias_status']}; from the offset between heterozygous sites where the "
                              f"reference allele is the major one and those where the alternate is, in "
                              f"{cal['regions_forming_groups']} arms, each arm with its own minor share; a "
                              f"balanced site reads an alternate share of {bal:.3f} before correction"})
    de = cal["design_effect"]
    if de is None:
        rows.append({"item": "design effect of the on-target sites", "value": "not assessed",
                     "interval": "not assessed",
                     "statement": "too few panel intervals with heterozygous sites; the on-target evidence takes "
                                  "no part in the choice"})
    else:
        rows.append({"item": "design effect of the on-target sites", "value": fmt(sample.design_effect, 2),
                     "interval": "not assessed",
                     "statement": f"the means of {de['intervals']} panel intervals in {de['arms']} arms vary "
                                  f"{de['value']:.2f} times as much as independent sites would ({de['robust']:.2f} "
                                  f"from the median, printed only); sites that the same reads cover are not "
                                  f"independent, so the on-target likelihood is divided by this"})
    rows.append({"item": "spread of the alternate share between heterozygous sites", "value": fmt(par["rho"], 4),
                 "interval": (f"{min(sample.spreads):.4f} to {max(sample.spreads):.4f}" if sample.spreads
                              else "not assessed"),
                 "statement": "beta-binomial spread, fitted with each arm at its own minor share; a share just "
                              "below 0.50 with this spread cannot be told from 0.50 with a larger one, so every "
                              "hypothesis takes the spread of the interval that fits it best"})
    rows.append({"item": "share of reads showing the other allele at homozygous sites", "value": fmt(par["e"], 4),
                 "interval": "not assessed", "statement": f"with spread {par['rho_e']:.4f} between sites"})
    rows.append({"item": "scale of the population chance of heterozygosity", "value": fmt(par["s"], 3),
                 "interval": "not assessed",
                 "statement": "1 means as many heterozygous sites as the population frequencies predict"})
    region_bin, keys = sample.arm_regions()
    q_grid = sample.model.q_grid
    scorer = scored["scorer"]
    if de is not None:
        n_inf = int((sample.bin_sites >= rules.i("on_target_min_region_sites")).sum())
        rows.append({"item": "chance that a bin is an exception to its segment", "value": fmt(sample.exception_chance, 3),
                     "interval": "not assessed",
                     "statement": f"measured on {n_inf} bins with on-target sites, every arm at its own share; "
                                  f"{int(sample.exception_bins.sum())} bins read as exceptions (listed below): a "
                                  "focal change, a run of homozygosity, inherited copy number or a mapping fault. "
                                  "An exception does not move the share of its segment"})
        for i in np.where(sample.exception_bins)[0]:
            rows.append({"item": f"exception bin {sample.chrom[i]}:{sample.start[i] // 1000000}-"
                                 f"{sample.end[i] // 1000000} Mb",
                         "value": fmt(sample.bin_own_share[i], 3), "interval": "not assessed",
                         "statement": f"{int(sample.bin_sites[i])} sites; its own minor share is shown; the share of "
                                      f"its arm is {cal['arm_share'][region_bin[i]]:.3f}"})
    for k, (ch, arm) in enumerate(keys):
        if de is None or (ch == sample.x_name and sample.male):
            continue
        n_sites = int((cal["site_region"] == k).sum())
        if n_sites < rules.i("on_target_min_region_sites"):
            continue
        q, lo, hi = alleles.share_interval(cal["arm_curves"][k], q_grid)
        idx = np.where(region_bin == k)[0]

        def balanced(h, idx=idx):
            mn = h["minor_all"][idx]
            tot = scorer.cnv[h["states_all"][idx]].round().astype(int)
            return bool((mn >= 0).any()) and bool(np.all(mn[mn >= 0] * 2 == tot[mn >= 0]))

        everywhere = all(balanced(h) for h in hyps)
        by_default = balanced(scored["default"])
        limit = rules.f("two_groups_min_share")
        plain = float(cal["q_region"][k])
        rows.append({
            "item": f"corrected minor share {ch}{arm}", "value": f"below {limit:.3f}" if q < limit - 1e-9 else fmt(q, 3),
            "interval": f"{lo:.3f} to {hi:.3f}",
            "statement": (f"{n_sites} sites; "
                          + ("two groups formed" if q >= limit - 1e-9 and cal["two_groups_formed"][k]
                             else "two groups not formed: one parent is read from the deficit of heterozygous "
                                  "sites, the share is not read")
                          + (f"; without the rule for exception bins the arm reads {plain:.3f}"
                             if abs(plain - q) > rules.f("agreement_max_difference") else "")
                          + ("; every hypothesis calls this arm balanced" if everywhere
                             else "; balanced under the default hypothesis, not under every hypothesis" if by_default
                             else "; not balanced under the default hypothesis")
                          + (f"; bias of this arm alone {cal['w_region'][k]:.3f}"
                             if np.isfinite(cal["w_region"][k]) else ""))})
    return rows


if __name__ == "__main__":
    sys.exit(main())
