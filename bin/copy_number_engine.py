#!/usr/bin/env python3
"""
copy_number_engine.py

The fit of the SPARSH multiome ploidy engine, ported as written: a hidden
Markov model over the normalised bins, started from every pair of the starting
ploidies and normal fractions of the rules table, with the engine's own
penalty. Source file, lines and commit of every function are in
assets/copy_number_port_source.tsv; a test holds that table against this file.

What is ported here decides nothing in this pipeline: copy_number_fit.py takes
the fits as hypotheses and scores them on depth and alleles together. The
engine's penalty is printed beside that score.

Every number is read from the rules table. No sample, gene or coordinate is
named in this script.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import Rules  # noqa: E402

__version__ = "0.1.0"
N_STATES = 7


# =========================================================================== the fit, as written
def cn_values(rules: Rules) -> np.ndarray:
    return np.array([rules.f("fit_zero_copy_value"), 1.0, 2.0, 3.0, 4.0, 5.0, 6.0], dtype=np.float64)


def student_t_logpdf(x, mu, sigma, nu, sigma_floor):
    """Ported from evaluation/ichorcna_ploidy.py (_student_t_logpdf): bins against state means."""
    from scipy.special import gammaln

    s = max(float(sigma), sigma_floor)
    z = (x[:, None] - mu[None, :]) / s
    const = gammaln(0.5 * (nu + 1.0)) - gammaln(0.5 * nu) - 0.5 * np.log(nu * np.pi) - np.log(s)
    return const - 0.5 * (nu + 1.0) * np.log1p((z ** 2) / nu)


def expected_log2_means(normal_frac, ploidy, rules: Rules) -> np.ndarray:
    """Ported from evaluation/ichorcna_ploidy.py (_expected_log2_means): log2 ratio of each copy state."""
    n_lo, n_hi = rules.floats("fit_normal_fraction_clip")
    p_lo, p_hi = rules.floats("fit_ploidy_clip")
    n = float(np.clip(normal_frac, n_lo, n_hi))
    p = float(np.clip(ploidy, p_lo, p_hi))
    denom = 2.0 * n + (1.0 - n) * p
    numer = 2.0 * n + (1.0 - n) * cn_values(rules)
    return np.log2(np.maximum(numer / max(denom, 1e-6), 1e-4))


def expected_log2_means_x(normal_frac, ploidy, male: bool, rules: Rules) -> np.ndarray:
    """
    Ported from evaluation/ichorcna_ploidy.py (_expected_log2_means_chrx): state means on X, where a
    normal cell of a male holds one copy and the ratio was taken against one copy.
    """
    if not male:
        return expected_log2_means(normal_frac, ploidy, rules)
    n_lo, n_hi = rules.floats("fit_normal_fraction_clip")
    p_lo, p_hi = rules.floats("fit_ploidy_clip")
    n = float(np.clip(normal_frac, n_lo, n_hi))
    p = float(np.clip(ploidy, p_lo, p_hi))
    denom_x = 0.5 * (2.0 * n + (1.0 - n) * p)
    numer_x = 1.0 * n + (1.0 - n) * cn_values(rules)
    return np.log2(np.maximum(numer_x / max(denom_x, 1e-6), 1e-4))


def state_prior_for_x(log_pi_auto, male: bool, rules: Rules) -> np.ndarray:
    """Ported from evaluation/ichorcna_ploidy.py (_state_prior_for_chrx): start chances on a male X."""
    if not male:
        return log_pi_auto
    floor0, to_zero, to_one, top = rules.floats("fit_x_prior_male")
    p_auto = np.exp(log_pi_auto - float(log_pi_auto.max()))
    p_auto = p_auto / max(float(p_auto.sum()), 1e-12)
    p_x = np.array([max(floor0, float(p_auto[0]) + to_zero * float(p_auto[1])),
                    float(p_auto[2]) + to_one * float(p_auto[1]),
                    float(p_auto[3]), float(p_auto[4]), float(p_auto[5]), float(p_auto[6]), top], dtype=np.float64)
    return np.log(p_x / p_x.sum())


def forward_backward(r, is_start, mu, sigma, log_pi, rules: Rules):
    """Ported from evaluation/ichorcna_ploidy.py (_forward_backward_fast): state chances per bin, log-likelihood."""
    stay = rules.f("fit_self_stay")
    T, K = len(r), N_STATES
    log_em = student_t_logpdf(r, mu, sigma, rules.f("fit_student_t_df"), rules.f("fit_sigma_floor"))
    row_max = log_em.max(axis=1)
    em = np.exp(log_em - row_max[:, None])
    pi = np.exp(log_pi - float(log_pi.max()))
    pi /= pi.sum()
    off_p = (1.0 - stay) / max(K - 1, 1)
    stay_diff = stay - off_p
    alpha = np.empty((T, K), dtype=np.float64)
    c_scale = np.empty(T, dtype=np.float64)
    for t in range(T):
        pred = pi if is_start[t] else (stay_diff * alpha[t - 1] + off_p)
        v = pred * em[t]
        s = float(v.sum())
        if s <= 1e-300:
            v = np.full(K, 1.0 / K, dtype=np.float64)
            s = 1e-300
        else:
            v /= s
        alpha[t] = v
        c_scale[t] = s
    loglik = float(np.sum(np.log(c_scale) + row_max))
    beta = np.ones((T, K), dtype=np.float64)
    for t in range(T - 2, -1, -1):
        if not is_start[t + 1]:
            w = em[t + 1] * beta[t + 1]
            beta[t] = (stay_diff * w + off_p * float(w.sum())) / c_scale[t + 1]
    gamma = alpha * beta
    gamma /= np.maximum(gamma.sum(axis=1, keepdims=True), 1e-300)
    return gamma, loglik


def viterbi(r, is_start, mu, sigma, log_pi, rules: Rules) -> np.ndarray:
    """Ported from evaluation/ichorcna_ploidy.py (_viterbi_fast): most likely state of every bin."""
    stay = rules.f("fit_self_stay")
    T, K = len(r), N_STATES
    log_em = student_t_logpdf(r, mu, sigma, rules.f("fit_student_t_df"), rules.f("fit_sigma_floor"))
    off_p = (1.0 - stay) / max(K - 1, 1)
    log_stay, log_off = float(np.log(stay)), float(np.log(off_p))
    dp = np.empty((T, K), dtype=np.float64)
    ptr = np.empty((T, K), dtype=np.int32)
    ks = np.arange(K, dtype=np.int32)
    for t in range(T):
        if is_start[t]:
            dp[t] = log_pi + log_em[t]
            ptr[t] = -1
        else:
            prev = dp[t - 1]
            best_prev_k = int(prev.argmax())
            jump_val = float(prev[best_prev_k]) + log_off
            stay_vals = prev + log_stay
            use_jump = jump_val > stay_vals
            ptr[t] = np.where(use_jump, best_prev_k, ks)
            dp[t] = np.where(use_jump, jump_val, stay_vals) + log_em[t]
    states = np.empty(T, dtype=np.int32)
    if T == 0:
        return states
    states[T - 1] = int(dp[T - 1].argmax())
    for t in range(T - 2, -1, -1):
        states[t] = int(dp[t].argmax()) if is_start[t + 1] else int(ptr[t + 1, states[t + 1]])
    return states


def state_prior_for_ploidy(ploidy_init: float, rules: Rules) -> np.ndarray:
    """Ported from evaluation/ichorcna_ploidy.py (_state_prior_for_ploidy): start chances by starting ploidy."""
    for bound in ("1.45", "1.80", "2.20", "2.75", "3.40"):
        if ploidy_init < float(bound):
            p = np.array(rules.floats(f"fit_state_prior_upto_{bound}"))
            break
    else:
        p = np.array(rules.floats("fit_state_prior_above"))
    return np.log(p / p.sum())


def engine_penalty(states, tf_est, implied_ploidy, largest_mask, rules: Rules) -> float:
    """
    Ported from evaluation/ichorcna_ploidy.py (fit_ichorcna_multiploidy_grid, its seven additions):
    the engine's fixed additions for fits its author took to be implausible. They enter the
    engine's penalty, which is printed; they are not part of the joint penalty.
    """
    frac_1_or_3 = float(np.mean(np.isin(states, [1, 3])))
    frac_2n, frac_3n, frac_4n = (float(np.mean(states == k)) for k in (2, 3, 4))
    n_homd = int(np.sum(states == 0))
    frac_1n = float(np.mean(states <= 1))
    frac_3plus = float(np.mean(states >= 3))
    big_mono = float(np.mean(states[largest_mask] <= 1)) > 0.70 if largest_mask.any() else False
    distinct = int(len(np.unique(states)))
    pen = 0.0
    if distinct == 1 and states[0] != 2:
        pen += rules.f("engine_penalty_one_state")
    elif implied_ploidy > 3.25 and frac_1_or_3 < 0.06 and frac_4n >= 0.68:
        pen += rules.f("engine_penalty_doubled_flat")
    elif implied_ploidy > 2.75 and frac_3n >= 0.82 and frac_2n < 0.14:
        pen += rules.f("engine_penalty_three_copy_flat")
    elif implied_ploidy > 2.85 and frac_1_or_3 < 0.03 and distinct <= 2:
        pen += rules.f("engine_penalty_high_two_states")
    if n_homd >= 18:
        pen += rules.f("engine_penalty_zero_copy_bins")
    if implied_ploidy < 1.65 and frac_3plus >= 0.012:
        pen += rules.f("engine_penalty_low_with_gains")
    if frac_1n > 0.52 and big_mono and tf_est < 0.68:
        pen += rules.f("engine_penalty_diluted_monosomy")
    return pen


def fit_grid(r_auto, chroms_auto, rules: Rules) -> list:
    """
    Ported from evaluation/ichorcna_ploidy.py (fit_ichorcna_multiploidy_grid, the fits): one fit per
    pair of starting ploidy and starting normal fraction, on the autosomes. Every fit is returned
    with its states; the choice among them is not made here.
    """
    from scipy.optimize import minimize

    T = len(r_auto)
    cnv = cn_values(rules)
    largest = np.isin(chroms_auto, rules.s("engine_penalty_largest_chromosomes").split(","))
    is_start = np.ones(T, dtype=bool)
    is_start[1:] = chroms_auto[1:] != chroms_auto[:-1]
    diffs = np.diff(r_auto)[~is_start[1:]]
    mad_diff = (float(np.median(np.abs(diffs - np.median(diffs)))) if len(diffs) > 10
                else rules.f("fit_sigma_start_default"))
    s_lo, s_hi = rules.floats("fit_sigma_start_bounds")
    sigma_init = float(np.clip(mad_diff * rules.f("fit_sigma_start_factor"), s_lo, s_hi))
    w_below, w_above = rules.floats("fit_ploidy_window")
    b_lo, b_hi = rules.floats("fit_ploidy_bounds")
    n_lo, n_hi = rules.floats("fit_normal_fraction_bounds")
    pull = rules.f("fit_ploidy_pull")
    fits = []
    for phi_0 in rules.floats("fit_start_ploidies"):
        log_pi = state_prior_for_ploidy(float(phi_0), rules)
        p_lo = max(b_lo, float(phi_0) - w_below)
        p_hi = min(b_hi, float(phi_0) + w_above)
        for n_0 in rules.floats("fit_start_normal_fractions"):
            n_cur, p_cur, s_cur, ll_prev = float(n_0), float(phi_0), sigma_init, -np.inf
            for _ in range(rules.i("fit_max_rounds")):
                mu = expected_log2_means(n_cur, p_cur, rules)
                gamma, ll = forward_backward(r_auto, is_start, mu, s_cur, log_pi, rules)
                w_k = gamma.sum(axis=0)
                r_bar_k = (gamma.T @ r_auto) / np.maximum(w_k, 1e-12)
                var_k = (gamma.T @ (r_auto ** 2)) / np.maximum(w_k, 1e-12) - (r_bar_k ** 2)
                p_gamma = float(np.clip(np.dot(w_k, cnv) / max(float(w_k.sum()), 1.0), p_lo, p_hi))

                def _wls_obj(theta, w_k=w_k, var_k=var_k, r_bar_k=r_bar_k, s_cur=s_cur, p_gamma=p_gamma):
                    mu_q = expected_log2_means(float(theta[0]), float(theta[1]), rules)
                    sq_err = float(np.sum(w_k * (var_k + (r_bar_k - mu_q) ** 2))) / max(s_cur ** 2, 1e-4)
                    return 0.5 * sq_err + pull * ((float(theta[1]) - p_gamma) ** 2)

                opt = minimize(_wls_obj, x0=np.array([n_cur, p_gamma]), bounds=[(n_lo, n_hi), (p_lo, p_hi)],
                               method="L-BFGS-B", options={"maxiter": 16})
                n_cur, p_cur = float(opt.x[0]), float(opt.x[1])
                mu_new = expected_log2_means(n_cur, p_cur, rules)
                resid_sq = float(np.sum(w_k * (var_k + (r_bar_k - mu_new) ** 2))) / max(T, 1)
                s_cur = float(np.clip(np.sqrt(max(resid_sq, 1e-4) * rules.f("fit_sigma_factor")),
                                      max(rules.f("fit_sigma_min"),
                                          sigma_init * rules.f("fit_sigma_min_share_of_start")),
                                      rules.f("fit_sigma_max")))
                if abs(ll - ll_prev) < rules.f("fit_convergence"):
                    break
                ll_prev = ll
            mu_f = expected_log2_means(n_cur, p_cur, rules)
            _, ll_f = forward_backward(r_auto, is_start, mu_f, s_cur, log_pi, rules)
            states_f = viterbi(r_auto, is_start, mu_f, s_cur, log_pi, rules)
            implied_ploidy = float(np.mean(cnv[states_f]))
            tf_est = round(1.0 - n_cur, 4)
            degen = engine_penalty(states_f, tf_est, implied_ploidy, largest, rules)
            n_seg = int(1 + np.sum((states_f[1:] != states_f[:-1]) & (~is_start[1:])))
            bic = -2.0 * ll_f + (3 + n_seg) * np.log(max(T, 2)) + 2.0 * degen
            fits.append({
                "init_ploidy": round(float(phi_0), 2), "init_normal": round(float(n_0), 2),
                "ploidy": round(implied_ploidy, 3), "param_ploidy": round(p_cur, 3), "tumor_fraction": tf_est,
                "normal_fraction": round(n_cur, 4), "sigma": round(s_cur, 4), "loglik": round(ll_f, 2),
                "bic": round(bic, 2), "engine_additions": degen, "n_segments": n_seg, "states": states_f,
                "log_pi": log_pi,
            })
    return fits


def same_solution(a, b, rules: Rules) -> bool:
    return (abs(a["ploidy"] - b["ploidy"]) < rules.f("same_solution_max_ploidy_gap")
            and abs(a["tumor_fraction"] - b["tumor_fraction"]) < rules.f("same_solution_max_fraction_gap"))


def assemble_hypotheses(fits: list, rules: Rules) -> list:
    """
    The distinct solutions by the engine's penalty (ported from fit_ichorcna_multiploidy_grid, its
    removal of near-duplicates), then the best fit of every starting ploidy. A start whose best fit
    is a solution already listed is named on that solution.
    """
    ranked = sorted(fits, key=lambda d: d["bic"])
    hyps = []
    for sol in ranked:
        if not any(same_solution(sol, d, rules) for d in hyps):
            hyps.append(dict(sol, starts=[], listed_as="distinct solution by the engine's penalty"))
        if len(hyps) >= rules.i("max_ranked_solutions"):
            break
    for phi_0 in rules.floats("fit_start_ploidies"):
        best = min((f for f in fits if f["init_ploidy"] == round(phi_0, 2)), key=lambda d: d["bic"])
        match = next((h for h in hyps if same_solution(best, h, rules)), None)
        if match is None:
            match = dict(best, starts=[], listed_as="best fit of a starting ploidy")
            hyps.append(match)
        match["starts"].append(f"{phi_0:.2f} (normal fraction {best['init_normal']:.2f})")
    min_bic = min(h["bic"] for h in hyps)
    for h in hyps:
        h["engine_penalty_above_best"] = round(h["bic"] - min_bic, 2)
    return hyps


def segments_of(states, chroms) -> list:
    """Ported from evaluation/ichorcna_ploidy.py (_extract_viterbi_segments): runs of one state per chromosome."""
    segs, n, s_idx = [], len(states), 0
    for i in range(1, n + 1):
        if i == n or chroms[i] != chroms[s_idx] or int(states[i]) != int(states[s_idx]):
            segs.append((s_idx, i - 1, int(states[s_idx])))
            s_idx = i
    return segs
