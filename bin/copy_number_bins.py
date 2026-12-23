#!/usr/bin/env python3
"""
copy_number_bins.py

Read counts per bin of the genome and their correction, the first step of the
copy number fit. A port of the counting and normalisation of the SPARSH
multiome ploidy engine (source file, lines and commit of every ported function
are in assets/copy_number_port_source.tsv), changed for an enriched panel:

  * the enrichment term of the bias fit is the bases of THIS panel in the bin,
    read from the panel's interval file, not the engine's own target table;
  * the exclusion lists are applied before the bias fit and the segmentation:
    a bin that overlaps a listed region is not used at all (more than one
    list can be given: the list the pipeline's ichorCNA step uses, and the
    bins that read equally low in every sample of a run and were approved
    for exclusion after review);
  * every number comes from the rules table.

count        one alignment -> <sample>.cn_bins.tsv and <sample>.cn_bins.json
             A read counts once, at its leftmost aligned base (reads flagged
             unmapped, secondary, supplementary, duplicate or failed are left
             out; no mapping quality limit, as in the engine). Reads on the Y
             window of the rules table are counted for the sex reading.
             The sex the step works with is that of the table of SAMPLE_SEX
             where it is given one (--sex-table): the sex every step of the
             pipeline follows. The step's own reading from Y is then written
             beside it and compared (agrees, disagrees, does not decide), and
             decides nothing. Without the table (a run in which that step
             does not run) the sample sheet is followed where it gives a
             sex, otherwise the reading from Y.
normalise    a table of counts per bin -> the same output (for tests, and for
             counts made elsewhere)
candidates   the bin tables of the samples of one run -> the bins that read
             low in every sample, as candidates for the exclusion list. They
             are listed for review and stay in the fit.

Columns of <sample>.cn_bins.tsv
  chrom start end arm gc map reptime   the reference bin table
  panel_bp        bases of the panel's intervals in the bin
  raw_reads       reads counted
  used            yes, or why the bin is not used
  log2_ratio      corrected ratio to the autosomal mean; "not used" otherwise
  x_normal_copies copies of the X chromosome in a normal cell of this sample

No sample, gene or coordinate is named in this script.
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
from copy_number_tables import (Rules, chrom_key, die, fmt, read_bed, read_beds, read_table,  # noqa: E402
                                write_table)

__version__ = "0.2.0"

BIN_COLUMNS = ["chrom", "start", "end", "arm", "gc", "map", "reptime", "panel_bp", "raw_reads", "used",
               "log2_ratio", "x_normal_copies"]
CANDIDATE_COLUMNS = ["chrom", "start", "end", "arm", "samples", "log2_below_arm_median", "lowest", "highest",
                     "spread", "equally_low", "in_exclusion_list", "statement"]


# --------------------------------------------------------------------------- reference bins
def load_reference_bins(path) -> dict:
    """
    Ported from evaluation/ichorcna_ploidy.py (_load_reference_bins): the bin table in genome
    order, chromosomes 1 to 22 and X. Read from the exported table of one build, as columns.
    """
    rows = read_table(path)
    need = ["chrom", "start", "end", "gc", "map", "reptime", "is_centromere_or_gap", "arm"]
    if not rows or any(c not in rows[0] for c in need):
        die(f"{path}: the bin table must have the columns {' '.join(need)}")
    rows.sort(key=lambda r: (chrom_key(r["chrom"]), int(r["start"])))
    n = len(rows)
    bins = {
        "chrom": np.array([r["chrom"] for r in rows], dtype=object),
        "start": np.array([int(r["start"]) for r in rows], dtype=np.int64),
        "end": np.array([int(r["end"]) for r in rows], dtype=np.int64),
        "arm": np.array([r["arm"] for r in rows], dtype=object),
        "gc": np.array([float(r["gc"]) for r in rows], dtype=np.float64),
        "map": np.array([float(r["map"]) for r in rows], dtype=np.float64),
        "reptime": np.array([float(r["reptime"]) if r["reptime"] not in ("", "nan", "NaN") else np.nan
                             for r in rows], dtype=np.float64),
        "is_centromere_or_gap": np.array([r["is_centromere_or_gap"] in ("True", "true", "1") for r in rows],
                                         dtype=bool),
    }
    assert len(bins["chrom"]) == n
    return bins


def bases_per_bin(bins: dict, intervals: list) -> np.ndarray:
    """Bases of the given intervals inside each bin (overlapping intervals are merged first)."""
    out = np.zeros(len(bins["chrom"]), dtype=np.int64)
    by_chrom = {}
    for chrom, s, e, _ in intervals:
        by_chrom.setdefault(chrom, []).append((s, e))
    for chrom, ivs in by_chrom.items():
        ivs.sort()
        merged = []
        for s, e in ivs:
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        idx = np.where(bins["chrom"] == chrom)[0]
        if len(idx) == 0:
            continue
        b_start, b_end = bins["start"][idx], bins["end"][idx]
        for s, e in merged:
            lo = int(np.searchsorted(b_end, s, side="right"))
            hi = int(np.searchsorted(b_start, e, side="left"))
            for j in range(lo, hi):
                out[idx[j]] += max(0, min(e, int(b_end[j])) - max(s, int(b_start[j])))
    return out


# --------------------------------------------------------------------------- counting
def _count_one_contig(args):
    """
    Ported from evaluation/ichorcna_ploidy.py (_count_one_contig_1mb): reads of one contig
    counted at their leftmost aligned base, per bin. Added: the reads of the sex window and
    the reads at or above the mapping quality of the sex reading are counted in the same pass.
    """
    import pysam

    bam_path, rname, n_bins, bin_size, exclude_flags, mapq_min, window = args
    counts = np.zeros(n_bins, dtype=np.float64)
    n_tot = 0
    n_mapq = 0
    n_window = 0
    w_lo, w_hi = window if window else (0, 0)
    with pysam.AlignmentFile(bam_path, "rb") as bam:
        for r in bam.fetch(rname):
            if r.flag & exclude_flags:
                continue
            pos = r.reference_start
            if pos < 0:
                continue
            if r.mapping_quality >= mapq_min:
                n_mapq += 1
                if window and w_lo <= pos < w_hi:
                    n_window += 1
            b_i = pos // bin_size
            if b_i < n_bins:
                counts[b_i] += 1.0
                n_tot += 1
    return rname, counts, n_tot, n_mapq, n_window


def count_reads(bam_path, bins: dict, rules: Rules, threads: int) -> dict:
    """
    Ported from evaluation/ichorcna_ploidy.py (_count_reads_from_bam), indexed path only: one
    worker per contig. Workers are processes, not threads; the counts do not depend on that.
    """
    import pysam

    bin_size = rules.i("bin_size_bp")
    flags = rules.i("count_exclude_flags")
    mapq_min = rules.i("sex_min_mapq")
    y_name = rules.s("sex_y_chromosome")
    y_window = (rules.i("sex_y_window_start"), rules.i("sex_y_window_end"))
    offsets, sizes = {}, {}
    for i, ch in enumerate(bins["chrom"]):
        offsets.setdefault(ch, i)
        sizes[ch] = sizes.get(ch, 0) + 1
    with pysam.AlignmentFile(str(bam_path), "rb") as bam:
        if not bam.check_index():
            die(f"{bam_path}: the alignment has no index")
        names = set(bam.references)
    jobs = []
    for ch in offsets:
        rname = ch if ch in names else (ch[3:] if ch[3:] in names else None)
        if rname is None:
            die(f"{bam_path}: the alignment has no contig {ch}")
        jobs.append((ch, (str(bam_path), rname, sizes[ch], bin_size, flags, mapq_min, None)))
    y_rname = y_name if y_name in names else (y_name[3:] if y_name[3:] in names else None)
    if y_rname is not None:
        jobs.append((y_name, (str(bam_path), y_rname, 0, bin_size, flags, mapq_min, y_window)))
    counts = np.zeros(len(bins["chrom"]), dtype=np.float64)
    total = auto_mapq = y_reads = 0
    workers = max(1, min(int(threads), len(jobs), os.cpu_count() or 1))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for (ch, _), res in zip(jobs, pool.map(_count_one_contig, [j[1] for j in jobs])):
            _, sub, n_tot, n_mapq, n_window = res
            if ch == y_name:
                y_reads = n_window
                continue
            counts[offsets[ch]: offsets[ch] + sizes[ch]] = sub
            total += n_tot
            if ch != rules.s("sex_x_chromosome"):
                auto_mapq += n_mapq
    return {"counts": counts, "counted_reads": int(total), "autosomal_reads_for_sex": int(auto_mapq),
            "y_window_reads": int(y_reads), "y_contig_found": y_rname is not None}


# --------------------------------------------------------------------------- sex
def infer_sex_from_y_reads(y_reads: int, autosomal_reads: int, autosomal_mb: float, rules: Rules) -> dict:
    """
    Ported from evaluation/allele_balance.py (infer_sex_from_chry_reads): sex from the density of
    reads on the Y window against the density on the autosomes. The window and the two limits
    are rows of the rules table.
    """
    y_mb = float(rules.i("sex_y_window_end") - rules.i("sex_y_window_start")) / 1_000_000.0
    n_y, n_auto = max(0, int(y_reads)), max(0, int(autosomal_reads))
    if n_auto < rules.i("sex_min_autosomal_reads") or autosomal_mb <= 0.0 or y_mb <= 0.0:
        return {"y_to_autosome_density": None, "sex_from_y": "not determined",
                "sex_from_y_reason": "too few autosomal reads"}
    ratio = (float(n_y) / y_mb) / max(float(n_auto) / float(autosomal_mb), 1e-9)
    if ratio >= rules.f("sex_male_min_y_density"):
        sex, why = "male", "Y density at or above the limit for male"
    elif ratio <= rules.f("sex_female_max_y_density"):
        sex, why = "female", "Y density at or below the limit for female"
    else:
        sex, why = "not determined", "Y density between the two limits"
    return {"y_to_autosome_density": round(float(ratio), 5), "sex_from_y": sex, "sex_from_y_reason": why}


def read_sex_table(path) -> dict:
    """
    The line of the table of SAMPLE_SEX (bin/sample_sex.py): the sex, its source and the alignment
    it was read on. Read here with the table reader of the copy number steps, not with
    bin/sex_table.py: this script is imported by other steps, which would then be run again for
    every change in that reader. What is read is checked here.
    """
    rows = read_table(path)
    if len(rows) != 1:
        die(f"{path}: one line expected (the table of SAMPLE_SEX)")
    row = rows[0]
    for column in ("sex", "sex_source", "x_copies", "y_copies"):
        if not row.get(column):
            die(f"{path}: column '{column}' missing or empty")
    if row["sex"] not in ("male", "female", "not determined"):
        die(f"{path}: sex '{row['sex']}'")
    return row


def resolve_sex(sheet_sex: str, from_y: dict, table: dict | None = None) -> dict:
    """
    The sex the step works with, where it comes from, and how the step's own reading from the
    reads on Y stands against it.

    With the table of SAMPLE_SEX (table): the sex of that table, which every step of the pipeline
    follows; the reading from Y decides nothing. Without it: the sheet where it gives a sex,
    otherwise the reading from Y. A sample whose sex is not determined is counted with two copies
    of X. The source is written into a note of the bin table between brackets and read from
    there by the fit, so it holds no bracket itself.
    """
    own = from_y["sex_from_y"]
    if table is not None:
        sex = table["sex"]
        if table["sex_source"] == "depth":
            source = f"SAMPLE_SEX: depth on the {table.get('measured_on') or 'alignment that step read'}"
        else:
            source = f"SAMPLE_SEX: {table['sex_source']}"
        source = source.replace("(", "[").replace(")", "]")
    else:
        sheet = (sheet_sex or "").strip().lower()
        sheet = {"m": "male", "f": "female", "xy": "male", "xx": "female"}.get(sheet, sheet)
        if sheet in ("male", "female"):
            sex, source = sheet, "sample sheet"
        elif own in ("male", "female"):
            sex, source = own, "reads on Y"
        else:
            sex, source = "not determined", "neither the sample sheet nor the reads on Y"
    if sex not in ("male", "female"):
        against = "not compared: the sex of the sample is not determined"
    elif source == "reads on Y":
        against = "is the sex followed"
    elif own not in ("male", "female"):
        against = "does not decide"
    else:
        against = "agrees" if own == sex else "disagrees"
    return {"sex": sex, "sex_source": source, "x_normal_copies": 1 if sex == "male" else 2,
            "sex_from_y_against_sex": against}


# --------------------------------------------------------------------------- normalisation
def normalise_bins(bins: dict, raw_counts, panel_bp, excluded, x_normal_copies: int, rules: Rules) -> dict:
    """
    Ported from evaluation/ichorcna_ploidy.py (normalize_bins_ichorcna): robust fit of log2 count
    on GC (cubic), replication timing and an enrichment term (linear and squared), on autosomes;
    the corrected depth is divided by the autosomal mean (X by its share for the sample's sex).

    Changed: the enrichment term is the bases of this panel in the bin; bins of the exclusion
    list are left out before the fit; the numbers come from the rules table.
    """
    from scipy.optimize import least_squares

    raw = np.asarray(raw_counts, dtype=np.float64)
    panel_bp = np.asarray(panel_bp, dtype=np.float64)
    excluded = np.asarray(excluded, dtype=bool)
    is_auto = bins["chrom"] != rules.s("sex_x_chromosome")
    reptime = bins["reptime"]
    base_valid = ((bins["gc"] > rules.f("bin_min_gc")) & (bins["map"] >= rules.f("bin_min_mappability"))
                  & (~bins["is_centromere_or_gap"]) & np.isfinite(np.nan_to_num(reptime, nan=0.0)))
    no_panel = base_valid & (panel_bp == 0)
    zero_frac_off_panel = float((raw[no_panel] == 0).mean()) if no_panel.any() else 0.0
    if zero_frac_off_panel > rules.f("panel_only_zero_fraction"):
        valid = base_valid & (panel_bp > 0) & (raw > 0)
    else:
        valid = base_valid & (raw > 0)
    valid = valid & (~excluded)
    reason = np.full(len(raw), "yes", dtype=object)
    reason[~valid] = "no reads"
    reason[~base_valid] = "low GC, low mappability, centromere or gap"
    reason[excluded] = "exclusion list"

    out = {"used": reason, "valid": valid, "log2_ratio": np.full(len(raw), np.nan), "status": "ok",
           "x_normal_copies": int(x_normal_copies), "bias_coefficients": None}
    auto_valid = valid & is_auto
    if int(auto_valid.sum()) < rules.i("min_valid_autosomal_bins"):
        out["status"] = "too few usable autosomal bins"
        return out

    y_log = np.log2(raw[auto_valid] + 0.5)
    gc_all = bins["gc"]
    rt_all = np.where(np.isfinite(reptime), reptime, np.nanmedian(reptime))
    tb_all = np.log2(panel_bp + rules.f("bias_panel_offset_bp"))
    gc_mu, gc_sd = float(gc_all[auto_valid].mean()), max(float(gc_all[auto_valid].std()), 1e-3)
    rt_mu, rt_sd = float(rt_all[auto_valid].mean()), max(float(rt_all[auto_valid].std()), 1e-3)
    tb_mu, tb_sd = float(tb_all[auto_valid].mean()), max(float(tb_all[auto_valid].std()), 1e-3)

    def _design(mask):
        g = (gc_all[mask] - gc_mu) / gc_sd
        r = (rt_all[mask] - rt_mu) / rt_sd
        t = (tb_all[mask] - tb_mu) / tb_sd
        return np.column_stack([np.ones_like(g), g, g ** 2, g ** 3, r, t, t ** 2])

    x_auto = _design(auto_valid)
    beta0 = np.zeros(x_auto.shape[1], dtype=np.float64)
    beta0[0] = float(np.median(y_log))
    res = least_squares(lambda b: (x_auto @ b) - y_log, beta0, loss="huber",
                        f_scale=rules.f("bias_huber_scale"), max_nfev=300)
    pred_bias = _design(valid) @ res.x
    obs_log = np.log2(raw[valid] + 0.5)
    clip = rules.f("bias_log2_clip")
    corr_linear = np.exp2(np.clip(obs_log - pred_bias, -clip, clip))
    is_auto_v = is_auto[valid]
    auto_vals = corr_linear[is_auto_v]
    cap = float(np.percentile(auto_vals, rules.f("depth_mean_trim_percentile")))
    mean_auto = max(float(np.mean(np.minimum(auto_vals, cap))), 1e-8)
    denom_v = np.where(is_auto_v, mean_auto, (float(x_normal_copies) / 2.0) * mean_auto)
    out["log2_ratio"][valid] = np.log2(np.maximum(corr_linear / denom_v, 1e-4))
    out["bias_coefficients"] = [round(float(b), 6) for b in res.x]
    return out


# --------------------------------------------------------------------------- output
def write_bins(path, bins, panel_bp, raw, norm, sample_notes) -> None:
    rows = []
    for i in range(len(bins["chrom"])):
        used = norm["used"][i]
        rows.append({
            "chrom": bins["chrom"][i], "start": int(bins["start"][i]), "end": int(bins["end"][i]),
            "arm": bins["arm"][i], "gc": fmt(bins["gc"][i]), "map": fmt(bins["map"][i]),
            "reptime": fmt(bins["reptime"][i]), "panel_bp": int(panel_bp[i]), "raw_reads": int(raw[i]),
            "used": used,
            "log2_ratio": fmt(norm["log2_ratio"][i]) if used == "yes" and norm["status"] == "ok" else "not used",
            "x_normal_copies": norm["x_normal_copies"],
        })
    write_table(path, BIN_COLUMNS, rows, notes=sample_notes)


def cmd_count_or_normalise(args, rules: Rules) -> int:
    bins = load_reference_bins(args.bins)
    panel = read_bed(args.panel_bed) if args.panel_bed else []
    panel_bp = bases_per_bin(bins, panel)
    excl = read_beds(args.exclude_bed)
    excluded = bases_per_bin(bins, excl) >= rules.i("exclude_bin_min_overlap_bp")
    autosomal_mb = float(int(((bins["chrom"] != rules.s("sex_x_chromosome"))
                              & (bins["map"] >= rules.f("sex_autosome_min_mappability"))
                              & (bins["gc"] > rules.f("sex_autosome_min_gc"))).sum()))
    if args.cmd == "count":
        c = count_reads(args.bam, bins, rules, args.threads)
        raw = c["counts"]
        from_y = infer_sex_from_y_reads(c["y_window_reads"], c["autosomal_reads_for_sex"], autosomal_mb, rules)
        if not c["y_contig_found"]:
            from_y = {"y_to_autosome_density": None, "sex_from_y": "not determined",
                      "sex_from_y_reason": "the alignment has no Y contig"}
        info = {k: c[k] for k in ("counted_reads", "autosomal_reads_for_sex", "y_window_reads")}
    else:
        rows = read_table(args.counts)
        key = {(r["chrom"], int(r["start"])): float(r["raw_reads"]) for r in rows}
        raw = np.array([key.get((bins["chrom"][i], int(bins["start"][i])), 0.0)
                        for i in range(len(bins["chrom"]))])
        from_y = {"y_to_autosome_density": None, "sex_from_y": "not determined",
                  "sex_from_y_reason": "counts were given without reads on Y"}
        info = {"counted_reads": int(raw.sum())}
    table = None
    if args.sex_table:
        if (args.sheet_sex or "").strip():
            die("--sex-table and --sheet-sex: give one of the two; the table holds what the sample sheet says")
        table = read_sex_table(args.sex_table)
    sex = resolve_sex(args.sheet_sex, from_y, table)
    norm = normalise_bins(bins, raw, panel_bp, excluded, sex["x_normal_copies"], rules)
    notes = [f"copy_number_bins.py {__version__}; rules {Path(args.rules).name}",
             f"sex {sex['sex']} ({sex['sex_source']}); status {norm['status']}",
             f"reads on Y of this alignment: {from_y['sex_from_y']} ({from_y['sex_from_y_reason']}); "
             f"against the sex above: {sex['sex_from_y_against_sex']}"]
    write_bins(args.out, bins, panel_bp, raw, norm, notes)
    is_auto = bins["chrom"] != rules.s("sex_x_chromosome")
    summary = {
        "sample": args.sample, "version": __version__, "status": norm["status"], **info, **from_y, **sex,
        "sheet_sex": ((args.sheet_sex or "").strip()
                      or (table["sex"] if table is not None and table["sex_source"] == "sample sheet" else "")
                      or "not given"),
        "sex_table": Path(args.sex_table).name if args.sex_table else "not given",
        "bins": int(len(raw)), "bins_used": int(norm["valid"].sum()),
        "bins_used_autosomal": int((norm["valid"] & is_auto).sum()),
        "bins_in_exclusion_list": int(excluded.sum()),
        "exclusion_lists": [Path(p).name for p in (args.exclude_bed or [])],
        "bins_with_panel_bases": int((panel_bp > 0).sum()),
        "panel_bases": int(panel_bp.sum()),
        "bias_terms": ["constant", "gc", "gc^2", "gc^3", "replication timing", "panel", "panel^2"],
        "bias_coefficients": norm["bias_coefficients"],
        "rules_used": sorted(rules.used),
    }
    with open(args.json, "w") as fh:
        json.dump(summary, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"{args.sample}: {info['counted_reads']} reads, {summary['bins_used']} of {summary['bins']} bins used, "
          f"sex {sex['sex']} ({sex['sex_source']}), status {norm['status']}")
    return 0


def cmd_candidates(args, rules: Rules) -> int:
    """Bins that read low against their own arm in every sample of the run."""
    paths = sorted(args.bin_tables, key=lambda p: p.name)     # values per sample are written in this order
    tables = [read_table(p) for p in paths]
    low_limit, spread_limit = rules.f("artefact_bin_max_log2_below_arm"), rules.f("artefact_bin_max_spread")
    min_samples = rules.i("artefact_bin_min_samples")
    excl = read_beds(args.exclude_bed)
    rows = []
    if len(tables) < min_samples:
        write_table(args.out, CANDIDATE_COLUMNS, [],
                    notes=[f"{len(tables)} sample(s) in the run; the list needs {min_samples}: not assessed"])
        print(f"candidate bins: not assessed ({len(tables)} sample(s), {min_samples} needed)")
        return 0
    per_sample = []
    for t in tables:
        arm_vals = {}
        for r in t:
            if r["used"] == "yes" and r["log2_ratio"] != "not used":
                arm_vals.setdefault((r["chrom"], r["arm"]), []).append(float(r["log2_ratio"]))
        med = {k: float(np.median(v)) for k, v in arm_vals.items()}
        per_sample.append({(r["chrom"], int(r["start"])): (float(r["log2_ratio"]) - med[(r["chrom"], r["arm"])], r)
                           for r in t if r["used"] == "yes" and r["log2_ratio"] != "not used"})
    shared = set(per_sample[0])
    for d in per_sample[1:]:
        shared &= set(d)
    for key in sorted(shared, key=lambda k: (chrom_key(k[0]), k[1])):
        vals = [d[key][0] for d in per_sample]
        if max(vals) > low_limit:
            continue
        r = per_sample[0][key][1]
        spread = max(vals) - min(vals)
        equal = spread <= spread_limit
        in_list = any(c == key[0] and s < int(r["end"]) and e > key[1] for c, s, e, _ in excl)
        rows.append({
            "chrom": key[0], "start": key[1], "end": r["end"], "arm": r["arm"], "samples": len(vals),
            "log2_below_arm_median": ";".join(fmt(v, 2) for v in vals), "lowest": fmt(min(vals), 2),
            "highest": fmt(max(vals), 2), "spread": fmt(spread, 2), "equally_low": "yes" if equal else "no",
            "in_exclusion_list": "yes" if in_list else "no",
            "statement": ("reads equally low in every sample of the run: candidate for the exclusion list"
                          if equal else
                          "reads low in every sample of the run but not equally: a loss in each sample is possible"),
        })
    write_table(args.out, CANDIDATE_COLUMNS, rows,
                notes=[f"copy_number_bins.py {__version__}; {len(tables)} samples; low means at or below "
                       f"{low_limit} log2 against the arm's median in every sample; equally low means a spread "
                       f"of at most {spread_limit}. Listed for review; these bins stay in the fit.",
                       "values per sample are in the order of these tables: " + "; ".join(p.name for p in paths)])
    print(f"candidate bins: {len(rows)} listed, {sum(r['equally_low'] == 'yes' for r in rows)} equally low")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("count", "normalise"):
        p = sub.add_parser(name)
        p.add_argument("--sample", required=True)
        if name == "count":
            p.add_argument("--bam", required=True, type=Path)
            p.add_argument("--threads", type=int, default=4)
        else:
            p.add_argument("--counts", required=True, type=Path, help="table with chrom, start, raw_reads")
        p.add_argument("--bins", required=True, type=Path, help="reference bin table of the alignment's build")
        p.add_argument("--panel-bed", type=Path, help="intervals of the panel on the same build")
        p.add_argument("--exclude-bed", type=Path, nargs="+", help="regions left out before the fit; one or more files")
        p.add_argument("--sheet-sex", default="", help="male or female as the sample sheet gives it; for a run "
                                                       "without the table of SAMPLE_SEX")
        p.add_argument("--sex-table", type=Path, help="the one-line table of SAMPLE_SEX (bin/sample_sex.py): "
                                                      "its sex is followed; not together with --sheet-sex")
        p.add_argument("--rules", required=True, type=Path)
        p.add_argument("--out", required=True, type=Path)
        p.add_argument("--json", required=True, type=Path)
    p = sub.add_parser("candidates")
    p.add_argument("--bin-tables", required=True, nargs="+", type=Path)
    p.add_argument("--exclude-bed", type=Path, nargs="+")
    p.add_argument("--rules", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    if args.cmd == "candidates":
        return cmd_candidates(args, rules)
    return cmd_count_or_normalise(args, rules)


if __name__ == "__main__":
    sys.exit(main())
