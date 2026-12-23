#!/usr/bin/env python3
"""
copy_number_alleles.py

Allele evidence for the copy number fit, from one pass over an alignment:

  off target   the two-read method of the SPARSH multiome engine, as written:
               at each site of a fixed list of common variants covered by
               exactly two reads, whether the two reads show different alleles.
               Counted per bin of the reference bin table.
  on target    reference and alternate reads at common variant sites inside
               the intervals of the panel, where depth is high. All sites are
               kept; none is called heterozygous here.

and the model that reads the on-target counts (used by copy_number_fit.py):

  * a site is homozygous reference, homozygous alternate or heterozygous; the
    chance of the last comes from the population frequency of the site times
    one scale per sample;
  * at a heterozygous site the alternate allele is the minor allele (share q)
    or the major allele (share 1 - q), with equal chance;
  * reads of the alternate allele are seen with a relative weight w (reference
    bias). w is measured per sample from the offset between the two groups of
    heterozygous sites, across all arms, each arm with its own q. No arm is
    taken to be balanced;
  * where an arm or segment has too few heterozygous-looking sites to form the
    two groups, the output says so; its state then rests on the deficit of
    heterozygous sites against the number the population frequencies predict,
    which is the same likelihood read at q near 0.

count      alignment -> <sample>.cn_two_read_bins.tsv,
           <sample>.cn_on_target_sites.tsv.gz, <sample>.cn_windows.tsv,
           <sample>.cn_alleles.json
windows    the window tables of the samples of one run -> the windows with too
           few heterozygous-looking sites in every sample: candidates for a
           fault of the site list or of the mapping, left out of all readings.

Source file, lines and commit of every ported function are in
assets/copy_number_port_source.tsv. No sample, gene or coordinate is named here.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import (Rules, chrom_key, die, fmt, open_text, read_bed, read_table,  # noqa: E402
                                write_table)
from copy_number_bins import load_reference_bins  # noqa: E402

__version__ = "0.1.0"

CANONICAL_CHROMS = tuple([f"chr{i}" for i in range(1, 23)] + ["chrX"])
CODE_TO_ASCII = np.array([ord("A"), ord("C"), ord("G"), ord("T")], dtype=np.uint8)

TWO_READ_COLUMNS = ["chrom", "start", "end", "arm", "sites_two_reads", "sites_two_reads_differ"]
SITE_COLUMNS = ["chrom", "pos", "ref", "alt", "population_af", "window", "arm", "ref_reads", "alt_reads"]
WINDOW_COLUMNS = ["chrom", "start", "end", "window", "arm", "sites", "sites_assessed", "median_depth",
                  "sites_in_band", "sites_expected_in_band", "seen_to_expected", "assessed"]
EXCLUDED_WINDOW_COLUMNS = ["chrom", "start", "end", "window", "samples", "sites_assessed", "seen_to_expected",
                           "statement"]


# --------------------------------------------------------------------------- site lists
def load_two_read_sites(npz_path, build_prefix: str) -> dict:
    """
    Ported from evaluation/allele_balance.py (load_omni25_sites_for_build): per chromosome the
    0-based positions and the reference and alternate bases of the packed site list.
    """
    with np.load(npz_path, allow_pickle=False) as z:
        chrom_offsets = np.asarray(z[f"{build_prefix}_chrom_offsets"], dtype=np.int32)
        overflow_offsets = np.asarray(z[f"{build_prefix}_overflow_offsets"], dtype=np.int32)
        delta_u16 = np.asarray(z[f"{build_prefix}_pos_delta_u16"], dtype=np.uint16)
        ov_u32 = np.asarray(z[f"{build_prefix}_pos_overflow_u32"], dtype=np.uint32)
        packed = np.asarray(z[f"{build_prefix}_alleles_packed_u8"], dtype=np.uint8)
    tot_n = int(chrom_offsets[-1])
    nibbles = np.empty(2 * len(packed), dtype=np.uint8)
    if len(packed) > 0:
        nibbles[0::2] = packed & 0x0F
        nibbles[1::2] = (packed >> 4) & 0x0F
    nibbles = nibbles[:tot_n]
    ref_all = CODE_TO_ASCII[(nibbles >> 2) & 0x03]
    alt_all = CODE_TO_ASCII[nibbles & 0x03]
    out = {}
    for idx_c, ch in enumerate(CANONICAL_CHROMS):
        s, e = int(chrom_offsets[idx_c]), int(chrom_offsets[idx_c + 1])
        os_i, oe_i = int(overflow_offsets[idx_c]), int(overflow_offsets[idx_c + 1])
        if e <= s:
            out[ch] = (np.zeros(0, dtype=np.int32), np.zeros(0, dtype=np.uint8), np.zeros(0, dtype=np.uint8))
            continue
        d = delta_u16[s:e].astype(np.int64)
        d[d == 65535] = ov_u32[os_i:oe_i].astype(np.int64)
        pos_0b = np.cumsum(d, dtype=np.int64).astype(np.int32)
        out[ch] = (pos_0b, ref_all[s:e], alt_all[s:e])
    return out


def load_on_target_sites(sites_path, panel: list, excluded: list) -> dict:
    """
    Common variant sites inside the panel's intervals: per chromosome the 0-based positions,
    bases, population frequency and the interval each lies in. Sites in a region of the
    exclusion list are not loaded.
    """
    by_chrom = {}
    for chrom, s, e, name in panel:
        by_chrom.setdefault(chrom, []).append((s, e, name))
    excl = {}
    for chrom, s, e, _ in excluded:
        excl.setdefault(chrom, []).append((s, e))
    raw = {}
    with open_text(sites_path) as fh:
        header = fh.readline().rstrip("\n").split("\t")
        ci = {c: i for i, c in enumerate(header)}
        for c in ("chrom", "pos", "ref", "alt", "af"):
            if c not in ci:
                die(f"{sites_path}: the site list must have the column {c}")
        for ln in fh:
            p = ln.rstrip("\n").split("\t")
            ch = p[ci["chrom"]]
            if ch not in by_chrom:
                continue
            raw.setdefault(ch, []).append((int(p[ci["pos"]]) - 1, p[ci["ref"]], p[ci["alt"]], float(p[ci["af"]])))
    out = {}
    for ch, rows in raw.items():
        rows.sort()
        pos = np.array([r[0] for r in rows], dtype=np.int64)
        keep = np.zeros(len(rows), dtype=bool)
        window = np.full(len(rows), "", dtype=object)
        w_start = np.zeros(len(rows), dtype=np.int64)
        w_end = np.zeros(len(rows), dtype=np.int64)
        for s, e, name in sorted(by_chrom[ch]):
            lo, hi = int(np.searchsorted(pos, s, side="left")), int(np.searchsorted(pos, e, side="left"))
            new = ~keep[lo:hi]
            keep[lo:hi] = True
            window[lo:hi][new] = name or f"{ch}:{s}-{e}"
            w_start[lo:hi][new] = s
            w_end[lo:hi][new] = e
        for s, e in excl.get(ch, []):
            lo, hi = int(np.searchsorted(pos, s, side="left")), int(np.searchsorted(pos, e, side="left"))
            keep[lo:hi] = False
        single = np.array([len(r[1]) == 1 and len(r[2]) == 1 for r in rows], dtype=bool)
        keep &= single
        idx = np.where(keep)[0]
        out[ch] = {
            "pos": pos[idx].astype(np.int32),
            "ref": np.array([ord(rows[i][1]) for i in idx], dtype=np.uint8),
            "alt": np.array([ord(rows[i][2]) for i in idx], dtype=np.uint8),
            "af": np.array([rows[i][3] for i in idx], dtype=np.float64),
            "window": window[idx], "w_start": w_start[idx], "w_end": w_end[idx],
        }
    return out


# --------------------------------------------------------------------------- one pass over the alignment
def accumulate_read_onto_sites(r, snp_pos, ref_ascii, alt_ascii, cnt_ref, cnt_alt, *, min_baseq, indel_flank, cap):
    """
    Ported from evaluation/allele_balance.py (_accumulate_read_onto_contig_snps): the bases of
    one read at the sites it covers, read through its CIGAR; bases within indel_flank of an
    insertion or deletion of the read are skipped. Changed: the cap of the counters is an
    argument (3 for the two-read method, as written; none for the on-target counts).
    """
    r_start = r.reference_start
    r_end = r.reference_end
    if r_start is None or r_end is None or r_start < 0 or r_end <= r_start:
        return
    i_lo = int(np.searchsorted(snp_pos, r_start, side="left"))
    i_hi = int(np.searchsorted(snp_pos, r_end, side="left"))
    if i_lo >= i_hi:
        return
    cigar = r.cigartuples
    q_seq = r.query_sequence
    q_qual = r.query_qualities
    if not cigar or not q_seq or q_qual is None:
        return
    seq_bytes = q_seq.encode("ascii", errors="ignore")
    n_q = len(seq_bytes)
    if len(q_qual) != n_q:
        return
    indel_positions = []
    ref_cur = int(r_start)
    for op, length in cigar:
        if op in (0, 7, 8):
            ref_cur += int(length)
        elif op in (1, 2):
            indel_positions.append(ref_cur)
            if op == 2:
                ref_cur += int(length)
        elif op == 3:
            ref_cur += int(length)
    target_idx = i_lo
    target_pos = int(snp_pos[target_idx])
    ref_cur = int(r_start)
    q_cur = 0
    for op, length in cigar:
        ln = int(length)
        if op in (0, 7, 8):
            seg_end = ref_cur + ln
            while target_idx < i_hi and target_pos < seg_end:
                if target_pos >= ref_cur:
                    near_indel = False
                    if indel_positions:
                        for ip in indel_positions:
                            if abs(target_pos - ip) <= indel_flank:
                                near_indel = True
                                break
                    if not near_indel:
                        q_idx = q_cur + (target_pos - ref_cur)
                        if 0 <= q_idx < n_q and int(q_qual[q_idx]) >= min_baseq:
                            b_val = seq_bytes[q_idx]
                            if b_val >= 97:
                                b_val -= 32
                            if b_val == int(ref_ascii[target_idx]):
                                cur_v = int(cnt_ref[target_idx])
                                if cur_v < cap:
                                    cnt_ref[target_idx] = cur_v + 1
                            elif b_val == int(alt_ascii[target_idx]):
                                cur_v = int(cnt_alt[target_idx])
                                if cur_v < cap:
                                    cnt_alt[target_idx] = cur_v + 1
                target_idx += 1
                if target_idx < i_hi:
                    target_pos = int(snp_pos[target_idx])
            if target_idx >= i_hi:
                break
            ref_cur = seg_end
            q_cur += ln
        elif op in (1, 4):
            q_cur += ln
        elif op in (2, 3):
            seg_end = ref_cur + ln
            while target_idx < i_hi and target_pos < seg_end:
                target_idx += 1
                if target_idx < i_hi:
                    target_pos = int(snp_pos[target_idx])
            if target_idx >= i_hi:
                break
            ref_cur = seg_end


def two_read_counts_per_bin(snp_pos, cnt_ref, cnt_alt, n_bins, bin_size):
    """
    Ported from evaluation/allele_balance.py (_scan_one_indexed_contig_allele_balance, its last
    lines): sites with exactly two counted reads, and those where the two differ, per bin.
    """
    tot = cnt_ref.astype(np.uint16) + cnt_alt.astype(np.uint16)
    is_2 = tot == 2
    is_diff = is_2 & (cnt_ref == 1)
    snp_bins = np.clip(snp_pos // bin_size, 0, max(0, n_bins - 1))
    sites = np.bincount(snp_bins[is_2], minlength=n_bins)[:n_bins].astype(np.int32)
    diff = np.bincount(snp_bins[is_diff], minlength=n_bins)[:n_bins].astype(np.int32)
    return sites, diff


def _scan_one_contig(args):
    """
    Ported from evaluation/allele_balance.py (_scan_one_indexed_contig_allele_balance): one
    contig, reads at or above the mapping quality limit. Added: the same reads are also counted,
    without a cap, at the on-target sites.
    """
    import pysam

    (bam_path, rname, n_bins, bin_size, flags, mapq_min, baseq_min, flank, cap,
     two_pos, two_ref, two_alt, on_pos, on_ref, on_alt) = args
    c2_ref = np.zeros(len(two_pos), dtype=np.uint8)
    c2_alt = np.zeros(len(two_pos), dtype=np.uint8)
    on_cnt_ref = np.zeros(len(on_pos), dtype=np.int32)
    on_cnt_alt = np.zeros(len(on_pos), dtype=np.int32)
    n_reads = 0
    with pysam.AlignmentFile(bam_path, "rb") as bam:
        for r in bam.fetch(rname):
            if r.flag & flags:
                continue
            if int(r.mapping_quality) < mapq_min:
                continue
            n_reads += 1
            if len(two_pos) > 0:
                accumulate_read_onto_sites(r, two_pos, two_ref, two_alt, c2_ref, c2_alt,
                                           min_baseq=baseq_min, indel_flank=flank, cap=cap)
            if len(on_pos) > 0:
                accumulate_read_onto_sites(r, on_pos, on_ref, on_alt, on_cnt_ref, on_cnt_alt,
                                           min_baseq=baseq_min, indel_flank=flank, cap=1 << 30)
    if len(two_pos) == 0:
        sites, diff = np.zeros(n_bins, dtype=np.int32), np.zeros(n_bins, dtype=np.int32)
    else:
        sites, diff = two_read_counts_per_bin(two_pos, c2_ref, c2_alt, n_bins, bin_size)
    return sites, diff, on_cnt_ref, on_cnt_alt, n_reads


def scan_alignment(bam_path, bins, two_sites, on_sites, rules: Rules, threads: int) -> dict:
    """
    Ported from evaluation/allele_balance.py (extract_allele_balance_from_bam), indexed path
    only: one worker per contig; workers are processes, the counts do not depend on that.
    """
    import pysam

    offsets, sizes = {}, {}
    for i, ch in enumerate(bins["chrom"]):
        offsets.setdefault(ch, i)
        sizes[ch] = sizes.get(ch, 0) + 1
    with pysam.AlignmentFile(str(bam_path), "rb") as bam:
        if not bam.check_index():
            die(f"{bam_path}: the alignment has no index")
        names = set(bam.references)
    empty = np.zeros(0, dtype=np.int32)
    jobs = []
    for ch in offsets:
        rname = ch if ch in names else (ch[3:] if ch[3:] in names else None)
        if rname is None:
            die(f"{bam_path}: the alignment has no contig {ch}")
        t = two_sites.get(ch, (empty, empty.astype(np.uint8), empty.astype(np.uint8)))
        o = on_sites.get(ch)
        jobs.append((ch, (str(bam_path), rname, sizes[ch], rules.i("bin_size_bp"), rules.i("count_exclude_flags"),
                          rules.i("allele_min_mapq"), rules.i("allele_min_baseq"),
                          rules.i("allele_indel_flank_bp"), rules.i("two_read_counter_cap"),
                          t[0], t[1], t[2],
                          o["pos"] if o else empty, o["ref"] if o else empty.astype(np.uint8),
                          o["alt"] if o else empty.astype(np.uint8))))
    n_all = len(bins["chrom"])
    bin_sites = np.zeros(n_all, dtype=np.int32)
    bin_diffs = np.zeros(n_all, dtype=np.int32)
    on_counts = {}
    reads = 0
    workers = max(1, min(int(threads), len(jobs), os.cpu_count() or 1))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for (ch, _), res in zip(jobs, pool.map(_scan_one_contig, [j[1] for j in jobs])):
            s_b, d_b, o_ref, o_alt, n_r = res
            bin_sites[offsets[ch]: offsets[ch] + sizes[ch]] = s_b
            bin_diffs[offsets[ch]: offsets[ch] + sizes[ch]] = d_b
            on_counts[ch] = (o_ref, o_alt)
            reads += n_r
    return {"bin_sites": bin_sites, "bin_diffs": bin_diffs, "on_counts": on_counts, "reads": int(reads)}


# --------------------------------------------------------------------------- the two-read expectation
def expected_two_read_rate(c_major: int, c_minor: int, tumour_fraction: float, floor: float, balanced: float) -> float:
    """
    Ported from evaluation/allele_balance.py (expected_d2_for_copy_pair): the share of two-read
    sites whose reads differ, for major and minor copies in the tumour cells mixed with normal
    cells. The one-parent level and the balanced level are arguments.
    """
    f = float(np.clip(tumour_fraction, 0.0, 1.0))
    ca, cb = max(0, int(c_major)), max(0, int(c_minor))
    if ca < cb:
        ca, cb = cb, ca
    denom = 2.0 * (1.0 - f) + f * float(ca + cb)
    q = 0.5 if denom <= 1e-9 else ((1.0 - f) * 1.0 + f * float(cb)) / denom
    return two_read_rate_at_share(q, floor, balanced)


def two_read_rate_at_share(q, floor: float, balanced: float):
    """The two-read rate at a minor-allele share q: floor + (balanced - floor) * 4q(1-q)."""
    bal_factor = np.clip(4.0 * np.asarray(q, dtype=float) * (1.0 - np.asarray(q, dtype=float)), 0.0, 1.0)
    return float(floor) + max(0.0, float(balanced) - float(floor)) * bal_factor


def minor_share(total_copies: float, minor_copies: float, purity: float, normal_total: float = 2.0,
                normal_minor: float = 1.0) -> float:
    """Minor-allele share at heterozygous sites: tumour cells (total, minor) mixed with normal cells."""
    f = float(np.clip(purity, 0.0, 1.0))
    denom = normal_total * (1.0 - f) + f * float(total_copies)
    if denom <= 1e-9:
        return 0.5
    q = (normal_minor * (1.0 - f) + f * float(minor_copies)) / denom
    return float(min(q, 1.0 - q))


# --------------------------------------------------------------------------- the on-target model
class SiteModel:
    """
    Likelihood of the on-target read counts. Parameters of one sample:
      w        relative weight of reads of the alternate allele (reference bias; 1 is none)
      rho      spread of the alternate share between heterozygous sites (beta-binomial)
      e        share of reads showing the other allele at a homozygous site
      rho_e    spread of that share between sites
      s        scale of the population chance of heterozygosity for this sample
    """

    def __init__(self, ref_reads, alt_reads, af, rules: Rules):
        from scipy.special import gammaln

        self._gammaln = gammaln
        self.a = np.asarray(alt_reads, dtype=np.float64)
        self.n = self.a + np.asarray(ref_reads, dtype=np.float64)
        p = np.clip(np.asarray(af, dtype=np.float64), 1e-4, 1.0 - 1e-4)
        self.het_prior = 2.0 * p * (1.0 - p)
        self.hom_alt_share = p ** 2 / (p ** 2 + (1.0 - p) ** 2)
        self.log_choose = gammaln(self.n + 1.0) - gammaln(self.a + 1.0) - gammaln(self.n - self.a + 1.0)
        self.max_het_prior = rules.f("on_target_max_het_prior")
        self.q_grid = np.linspace(0.0, 0.5, rules.i("on_target_share_grid_points"))

    def _bb(self, mu, rho, sl=slice(None)):
        """log beta-binomial of the alternate count, mean mu, spread rho, for the sites of sl."""
        g = self._gammaln
        mu = float(np.clip(mu, 1e-5, 1.0 - 1e-5))
        rho = float(np.clip(rho, 1e-5, 0.5))
        k = (1.0 - rho) / rho
        al, be = mu * k, (1.0 - mu) * k
        a, n = self.a[sl], self.n[sl]
        return (self.log_choose[sl] + g(a + al) + g(n - a + be) - g(n + k) + g(k) - g(al) - g(be))

    @staticmethod
    def seen_share(true_share, w, e):
        """Alternate share as read: bias w, then the error e."""
        m = true_share * w / (true_share * w + (1.0 - true_share))
        return m * (1.0 - e) + (1.0 - m) * e

    def hom_log(self, par, sl=slice(None)):
        """log of the two homozygous parts (without the chance of being homozygous)."""
        l_rr = self._bb(par["e"], par["rho_e"], sl) + np.log(1.0 - self.hom_alt_share[sl])
        l_aa = self._bb(1.0 - par["e"], par["rho_e"], sl) + np.log(self.hom_alt_share[sl])
        return np.logaddexp(l_rr, l_aa)

    def het_log(self, par, q, sl=slice(None)):
        """log of the heterozygous part at minor share q (alternate allele minor or major)."""
        lo = self._bb(self.seen_share(q, par["w"], par["e"]), par["rho"], sl)
        hi = self._bb(self.seen_share(1.0 - q, par["w"], par["e"]), par["rho"], sl)
        return np.logaddexp(lo, hi) - np.log(2.0)

    def site_loglik(self, par, q, hom=None, sl=slice(None)):
        h = np.minimum(par["s"] * self.het_prior[sl], self.max_het_prior)
        hom = self.hom_log(par, sl) if hom is None else hom
        return np.logaddexp(np.log1p(-h) + hom, np.log(h) + self.het_log(par, q, sl))

    def site_grid(self, par):
        """log-likelihood of every site at every share of the grid: array (sites, grid)."""
        hom = self.hom_log(par)
        out = np.empty((len(self.a), len(self.q_grid)), dtype=np.float64)
        for j, q in enumerate(self.q_grid):
            out[:, j] = self.site_loglik(par, q, hom)
        return out

    def grid_loglik(self, par, region_of_site, n_regions):
        """log-likelihood of every region at every share of the grid: array (regions, grid)."""
        hom = self.hom_log(par)
        out = np.zeros((n_regions, len(self.q_grid)))
        ok = region_of_site >= 0
        for j, q in enumerate(self.q_grid):
            ll = self.site_loglik(par, q, hom)
            out[:, j] = np.bincount(region_of_site[ok], weights=ll[ok], minlength=n_regions)[:n_regions]
        return out

    def het_posterior(self, par, q_of_site):
        """Chance that each site is heterozygous, at the share given for its region."""
        h = np.minimum(par["s"] * self.het_prior, self.max_het_prior)
        hom = np.log1p(-h) + self.hom_log(par)
        het = np.full(len(self.a), -np.inf)
        for q in np.unique(q_of_site):
            m = q_of_site == q
            het[m] = (np.log(h) + self.het_log(par, float(q)))[m]
        return np.exp(het - np.logaddexp(hom, het))


def calibrate_on_target(model: SiteModel, region_of_site, n_regions, rules: Rules) -> dict:
    """
    The sample's reference bias, spreads, error share and heterozygosity scale, with every
    region (arm) keeping its own minor share. No region is taken to be balanced.

    Alternates: (1) each region's share by a search over the grid, (2) the sample's parameters
    by a simplex search with the shares fixed. The interval of the bias comes from the
    variation between regions of the bias each of them gives on its own.
    """
    from scipy.optimize import minimize, minimize_scalar

    par = {"w": rules.f("on_target_start_bias"), "rho": rules.f("on_target_start_spread"),
           "e": rules.f("on_target_start_error"), "rho_e": rules.f("on_target_start_error_spread"),
           "s": rules.f("on_target_start_het_scale")}
    keys = ["w", "rho", "e", "rho_e", "s"]
    lo = {"w": 0.5, "rho": 1e-4, "e": 1e-4, "rho_e": 1e-4, "s": 0.2}
    hi = {"w": 2.0, "rho": 0.3, "e": 0.2, "rho_e": 0.4, "s": 2.2}
    ok = region_of_site >= 0

    def unpack(x):
        return {k: float(np.clip(np.exp(v), lo[k], hi[k])) for k, v in zip(keys, x)}

    q_region = np.full(n_regions, 0.5)
    for _ in range(rules.i("on_target_calibration_rounds")):
        grid = model.grid_loglik(par, region_of_site, n_regions)
        q_new = model.q_grid[np.argmax(grid, axis=1)]
        q_site = np.where(ok, q_new[np.maximum(region_of_site, 0)], 0.5)
        groups = [(float(q), np.where(ok & (q_site == q))[0]) for q in np.unique(q_site[ok])]

        def neg(x, groups=groups):
            p = unpack(x)
            return -sum(float(model.site_loglik(p, q, None, idx).sum()) for q, idx in groups)

        res = minimize(neg, np.log([par[k] for k in keys]), method="Nelder-Mead",
                       options={"xatol": 1e-3, "fatol": 0.05, "maxiter": 400})
        par = unpack(res.x)
        moved = float(np.max(np.abs(q_new - q_region))) if n_regions else 0.0
        q_region = q_new
        if moved < 0.011:
            break
    grid = model.grid_loglik(par, region_of_site, n_regions)
    q_region = model.q_grid[np.argmax(grid, axis=1)]
    q_site = np.where(ok, q_region[np.maximum(region_of_site, 0)], 0.5)
    post = model.het_posterior(par, q_site)
    post[~ok] = 0.0
    n_het = np.bincount(region_of_site[ok], weights=(post[ok] >= 0.5).astype(float), minlength=n_regions)
    formed = (q_region >= rules.f("two_groups_min_share")) & (n_het >= rules.i("two_groups_min_sites"))
    # bias of each region on its own, the other parameters fixed
    w_regions = np.full(n_regions, np.nan)
    for k in np.where(formed)[0]:
        m = np.where(region_of_site == k)[0]

        def neg_w(lw, m=m, k=k):
            p = dict(par, w=float(np.exp(lw)))
            return -float(model.site_loglik(p, float(q_region[k]), None, m).sum())

        r = minimize_scalar(neg_w, bounds=(np.log(lo["w"]), np.log(hi["w"])), method="bounded",
                            options={"xatol": 1e-3})
        w_regions[k] = float(np.exp(r.x))
    wk = w_regions[formed]
    wt = n_het[formed]
    if len(wk) >= 3:
        mean_w = float(np.sum(wk * wt) / np.sum(wt))
        sd = float(np.sqrt(np.sum(wt * (wk - mean_w) ** 2) / np.sum(wt)))
        n_eff = float(np.sum(wt) ** 2 / np.sum(wt ** 2))
        se = sd / np.sqrt(max(n_eff - 1.0, 1.0))
        w_low, w_high = par["w"] - 1.96 * se, par["w"] + 1.96 * se
        status = "measured"
    else:
        w_low = w_high = float("nan")
        status = "not measured: fewer than three regions form the two groups; the starting value is used"
        par["w"] = rules.f("on_target_start_bias") if len(wk) == 0 else par["w"]
    return {"par": par, "q_region": q_region, "grid": model.grid_loglik(par, region_of_site, n_regions),
            "n_het_region": n_het, "two_groups_formed": formed, "w_region": w_regions,
            "bias_low": w_low, "bias_high": w_high, "bias_status": status,
            "regions_forming_groups": int(formed.sum()), "posterior_het": post}


def share_interval(grid_row, q_grid, drop=1.92):
    """Best share of a region and the range within 'drop' log-likelihood units of the best."""
    j = int(np.argmax(grid_row))
    inside = np.where(grid_row >= grid_row[j] - drop)[0]
    return float(q_grid[j]), float(q_grid[inside.min()]), float(q_grid[inside.max()])


def loglik_at_share(grid_row, q_grid, q):
    """log-likelihood of a region at share q (linear between grid points)."""
    return float(np.interp(float(np.clip(q, q_grid[0], q_grid[-1])), q_grid, grid_row))


def at_share(curves, q_grid, q):
    """log-likelihood at share q, linear between grid points; the last axis of curves is the grid."""
    q = float(np.clip(q, q_grid[0], q_grid[-1]))
    step = float(q_grid[1] - q_grid[0])
    j = min(int((q - float(q_grid[0])) / step), len(q_grid) - 2)
    frac = (q - float(q_grid[j])) / step
    return curves[..., j] * (1.0 - frac) + curves[..., j + 1] * frac


def design_effect(stat, use, block_of_site, region_of_site, rules: Rules):
    """
    How far the on-target sites are from independent readings. Sites that the same reads cover
    move together, so a sum over the sites of a region varies more than its site count says.

    Measured on the sample itself: the variance of the means of 'stat' between the panel
    intervals (blocks) of one arm (region), against the variance that independent sites would
    give. Each arm is compared with its own mean, so no arm is taken to be balanced. Returns
    None when there are too few intervals. 'robust' is the same ratio from the median, which a
    few deviating intervals do not move; it is printed, not used.
    """
    from scipy.stats import chi2

    ok = np.asarray(use, dtype=bool) & (region_of_site >= 0)
    if not ok.any():
        return None
    blk, reg, x = block_of_site[ok].astype(np.int64), region_of_site[ok].astype(np.int64), stat[ok]
    span = int(blk.max()) + 1
    uniq, inv = np.unique(reg * span + blk, return_inverse=True)
    k = np.bincount(inv).astype(np.float64)
    s1 = np.bincount(inv, weights=x)
    s2 = np.bincount(inv, weights=x * x)
    b_reg = uniq // span
    keep = k >= rules.i("design_effect_min_interval_sites")
    per_reg = np.bincount(b_reg[keep], minlength=int(b_reg.max()) + 1)
    keep &= per_reg[b_reg] >= rules.i("design_effect_min_intervals_per_arm")
    if int(keep.sum()) < rules.i("design_effect_min_intervals"):
        return None
    k, s1, s2, b_reg = k[keep], s1[keep], s2[keep], b_reg[keep]
    mean_b = s1 / k
    msw = float((s2 - k * mean_b ** 2).sum() / max(k.sum() - len(k), 1.0))
    if msw <= 0:
        return None
    reg_mean = np.bincount(b_reg, weights=s1) / np.maximum(np.bincount(b_reg, weights=k), 1.0)
    z2 = k * (mean_b - reg_mean[b_reg]) ** 2 / msw
    n_reg = len(np.unique(b_reg))
    return {"value": float(z2.sum() / max(len(k) - n_reg, 1)), "robust": float(np.median(z2) / chi2.ppf(0.5, 1)),
            "intervals": int(len(k)), "arms": int(n_reg), "sites": int(k.sum())}


# --------------------------------------------------------------------------- tables
def window_table(sites: dict, counts: dict, arm_of, rules: Rules) -> list:
    """Per interval of the panel: sites, depth, sites that look heterozygous, and the number expected."""
    min_depth = rules.i("on_target_min_depth")
    band_lo, band_hi = rules.f("het_band_low"), rules.f("het_band_high")
    min_sites = rules.i("window_min_sites")
    rows = []
    for ch in sorted(sites, key=chrom_key):
        s = sites[ch]
        ref, alt = counts[ch]
        depth = ref + alt
        order = {}
        for i, name in enumerate(s["window"]):
            order.setdefault((int(s["w_start"][i]), int(s["w_end"][i]), name), []).append(i)
        for (ws, we, name), idx in sorted(order.items()):
            idx = np.array(idx)
            d = depth[idx]
            ok = d >= min_depth
            share = np.where(d > 0, alt[idx] / np.maximum(d, 1), 0.0)
            in_band = int((ok & (share >= band_lo) & (share <= band_hi)).sum())
            expected = float((2.0 * s["af"][idx] * (1.0 - s["af"][idx]))[ok].sum())
            assessed = int(ok.sum()) >= min_sites
            rows.append({
                "chrom": ch, "start": ws, "end": we, "window": name, "arm": arm_of(ch, ws),
                "sites": len(idx), "sites_assessed": int(ok.sum()),
                "median_depth": fmt(float(np.median(d)) if len(d) else 0.0, 1),
                "sites_in_band": in_band, "sites_expected_in_band": fmt(expected, 1),
                "seen_to_expected": fmt(in_band / expected, 3) if assessed and expected > 0 else "not assessed",
                "assessed": "yes" if assessed else f"no: fewer than {min_sites} sites at depth {min_depth} or more",
            })
    return rows


def cmd_count(args, rules: Rules) -> int:
    bins = load_reference_bins(args.bins)
    panel = read_bed(args.panel_bed)
    excluded = read_bed(args.exclude_bed) if args.exclude_bed else []
    two_sites = load_two_read_sites(args.two_read_sites, rules.s("two_read_site_list_build"))
    on_sites = load_on_target_sites(args.on_target_sites, panel, excluded)
    res = scan_alignment(args.bam, bins, two_sites, on_sites, rules, args.threads)
    arm_lookup = {(bins["chrom"][i], int(bins["start"][i])): bins["arm"][i] for i in range(len(bins["chrom"]))}
    size = rules.i("bin_size_bp")

    def arm_of(ch, pos):
        return arm_lookup.get((ch, (int(pos) // size) * size), "not in the bin table")

    write_table(args.out_two_read, TWO_READ_COLUMNS, [
        {"chrom": bins["chrom"][i], "start": int(bins["start"][i]), "end": int(bins["end"][i]),
         "arm": bins["arm"][i], "sites_two_reads": int(res["bin_sites"][i]),
         "sites_two_reads_differ": int(res["bin_diffs"][i])} for i in range(len(bins["chrom"]))],
        notes=[f"copy_number_alleles.py {__version__}; sites covered by exactly two reads, and those whose two "
               "reads show different alleles"])
    site_rows = []
    for ch in sorted(on_sites, key=chrom_key):
        s = on_sites[ch]
        ref, alt = res["on_counts"][ch]
        for i in range(len(s["pos"])):
            site_rows.append({"chrom": ch, "pos": int(s["pos"][i]) + 1, "ref": chr(int(s["ref"][i])),
                              "alt": chr(int(s["alt"][i])), "population_af": fmt(s["af"][i], 3),
                              "window": s["window"][i], "arm": arm_of(ch, s["pos"][i]),
                              "ref_reads": int(ref[i]), "alt_reads": int(alt[i])})
    write_table(args.out_sites, SITE_COLUMNS, site_rows,
                notes=[f"copy_number_alleles.py {__version__}; reads at common variant sites inside the panel"])
    w_rows = window_table(on_sites, res["on_counts"], arm_of, rules)
    write_table(args.out_windows, WINDOW_COLUMNS, w_rows,
                notes=[f"copy_number_alleles.py {__version__}; in band: alternate share from "
                       f"{rules.f('het_band_low')} to {rules.f('het_band_high')} at depth "
                       f"{rules.i('on_target_min_depth')} or more; expected: the sum of 2p(1-p) over those sites"])
    is_auto = bins["chrom"] != rules.s("sex_x_chromosome")
    depth_all = np.concatenate([res["on_counts"][ch][0] + res["on_counts"][ch][1] for ch in on_sites]) \
        if on_sites else np.zeros(0)
    summary = {
        "sample": args.sample, "version": __version__, "reads_scanned": res["reads"],
        "two_read_sites_autosomes": int(res["bin_sites"][is_auto].sum()),
        "two_read_differ_autosomes": int(res["bin_diffs"][is_auto].sum()),
        "two_read_sites_x": int(res["bin_sites"][~is_auto].sum()),
        "two_read_differ_x": int(res["bin_diffs"][~is_auto].sum()),
        "on_target_sites": int(len(depth_all)),
        "on_target_sites_at_min_depth": int((depth_all >= rules.i("on_target_min_depth")).sum()),
        "on_target_median_depth": float(np.median(depth_all)) if len(depth_all) else 0.0,
        "windows": len(w_rows), "windows_assessed": sum(r["assessed"] == "yes" for r in w_rows),
        "rules_used": sorted(rules.used),
    }
    with open(args.json, "w") as fh:
        json.dump(summary, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"{args.sample}: {summary['two_read_sites_autosomes']} two-read sites on autosomes, "
          f"{summary['on_target_sites_at_min_depth']} of {summary['on_target_sites']} on-target sites at depth")
    return 0


def cmd_windows(args, rules: Rules) -> int:
    """Windows with too few heterozygous-looking sites in every sample of the run."""
    paths = sorted(args.window_tables, key=lambda p: p.name)     # values per sample are written in this order
    tables = [read_table(p) for p in paths]
    limit = rules.f("artefact_window_max_seen_to_expected")
    min_samples = rules.i("artefact_window_min_samples")
    if len(tables) < min_samples:
        write_table(args.out, EXCLUDED_WINDOW_COLUMNS, [],
                    notes=[f"{len(tables)} sample(s) in the run; the list needs {min_samples}: not assessed"])
        print(f"excluded windows: not assessed ({len(tables)} sample(s), {min_samples} needed)")
        return 0
    per = [{(r["chrom"], int(r["start"]), int(r["end"]), r["window"]): r for r in t} for t in tables]
    keys = set(per[0])
    for d in per[1:]:
        keys &= set(d)
    rows = []
    for key in sorted(keys, key=lambda k: (chrom_key(k[0]), k[1])):
        rs = [d[key] for d in per]
        if any(r["assessed"] != "yes" for r in rs):
            continue
        ratios = [float(r["seen_to_expected"]) for r in rs]
        if max(ratios) > limit:
            continue
        rows.append({"chrom": key[0], "start": key[1], "end": key[2], "window": key[3], "samples": len(rs),
                     "sites_assessed": ";".join(r["sites_assessed"] for r in rs),
                     "seen_to_expected": ";".join(fmt(x, 2) for x in ratios),
                     "statement": "too few heterozygous-looking sites in every sample of the run: candidate for "
                                  "a fault of the site list or of the mapping (in a run of few samples a stretch "
                                  "that each of them inherited without heterozygous sites is not ruled out); "
                                  "left out of the allele readings"})
    write_table(args.out, EXCLUDED_WINDOW_COLUMNS, rows,
                notes=[f"copy_number_alleles.py {__version__}; {len(tables)} samples; a window is listed when the "
                       f"sites seen in the heterozygous band are at most {limit} of the number expected, in every "
                       "sample of the run",
                       "values per sample are in the order of these tables: " + "; ".join(p.name for p in paths)])
    print(f"excluded windows: {len(rows)} of {len(keys)} listed")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("count")
    p.add_argument("--sample", required=True)
    p.add_argument("--bam", required=True, type=Path)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--bins", required=True, type=Path)
    p.add_argument("--two-read-sites", required=True, type=Path)
    p.add_argument("--on-target-sites", required=True, type=Path)
    p.add_argument("--panel-bed", required=True, type=Path)
    p.add_argument("--exclude-bed", type=Path)
    p.add_argument("--rules", required=True, type=Path)
    p.add_argument("--out-two-read", required=True, type=Path)
    p.add_argument("--out-sites", required=True, type=Path)
    p.add_argument("--out-windows", required=True, type=Path)
    p.add_argument("--json", required=True, type=Path)
    p = sub.add_parser("windows")
    p.add_argument("--window-tables", required=True, nargs="+", type=Path)
    p.add_argument("--rules", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    return cmd_count(args, rules) if args.cmd == "count" else cmd_windows(args, rules)


if __name__ == "__main__":
    sys.exit(main())
