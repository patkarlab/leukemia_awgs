#!/usr/bin/env python3
"""
copy_number_sim.py

Simulated input for the copy number tests: a bin table with the shape of a
genome, read counts for a stated genome at a stated tumour fraction, and
two-read counts for stated allele states. No real sample and no reference
file is read. on_target_rows adds the read counts at the sites of panel
intervals, for the same stated genome.

The read counts follow the builder of the add-on's own tests
(tests/test_karyotype_hyperdiploid_and_complex_audit.py, _simulate_ichorcna_fit,
at the commit of assets/copy_number_port_source.tsv): Poisson counts around a
depth that rises with GC and with the enriched bases of the bin, times the
depth that the copies give. The bin table is made here, where the add-on read
its reference table.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import copy_number_bins as cnb  # noqa: E402
from copy_number_tables import Rules, read_table, write_table  # noqa: E402

RULES = REPO / "assets" / "copy_number_rules.tsv"
CLASSES = REPO / "assets" / "karyotype_classes.tsv"
LESIONS = REPO / "assets" / "karyotype_lesions.tsv"
COMPLEMENT = REPO / "assets" / "karyotype_sex_complement.tsv"
PYTHON = os.environ.get("PYTHON", sys.executable)

# length and centromere of each chromosome in megabases, rounded: the shape of the test genome
SHAPE_MB = {
    "chr1": (248, 123), "chr2": (242, 94), "chr3": (198, 91), "chr4": (190, 50), "chr5": (181, 48),
    "chr6": (171, 60), "chr7": (159, 60), "chr8": (145, 45), "chr9": (138, 43), "chr10": (133, 40),
    "chr11": (135, 53), "chr12": (133, 35), "chr13": (114, 18), "chr14": (107, 17), "chr15": (102, 19),
    "chr16": (90, 37), "chr17": (83, 25), "chr18": (80, 18), "chr19": (58, 26), "chr20": (64, 28),
    "chr21": (46, 12), "chr22": (50, 15), "chrX": (156, 60),
}
NO_SHORT_ARM = ("chr13", "chr14", "chr15", "chr21", "chr22")


def rules() -> Rules:
    return Rules(RULES)


def synthetic_bins(seed: int = 7) -> dict:
    """A bin table in the layout of load_reference_bins: 1 Mb bins, arms, GC, mappability, timing."""
    rng = np.random.default_rng(seed)
    chrom, start, arm, gap = [], [], [], []
    for ch, (length, cen) in SHAPE_MB.items():
        for mb in range(length):
            chrom.append(ch)
            start.append(mb * 1_000_000)
            arm.append("p" if mb < cen else "q")
            gap.append(abs(mb - cen) <= 1 or (ch in NO_SHORT_ARM and mb < cen))
    n = len(chrom)
    return {
        "chrom": np.array(chrom, dtype=object), "start": np.array(start, dtype=np.int64),
        "end": np.array(start, dtype=np.int64) + 1_000_000, "arm": np.array(arm, dtype=object),
        "gc": np.clip(rng.normal(0.42, 0.04, n), 0.30, 0.60), "map": np.full(n, 0.97),
        "reptime": rng.normal(0.0, 1.0, n), "is_centromere_or_gap": np.array(gap, dtype=bool),
    }


def copies(bins: dict, male: bool, whole: dict, regions=()) -> np.ndarray:
    """Copies of the tumour cell per bin: two (one X in a male) but where stated."""
    cn = np.full(len(bins["chrom"]), 2.0)
    if male:
        cn[bins["chrom"] == "chrX"] = 1.0
    for ch, val in whole.items():
        cn[bins["chrom"] == ch] = float(val)
    for ch, s, e, val in regions:
        cn[(bins["chrom"] == ch) & (bins["start"] >= s) & (bins["end"] <= e)] = float(val)
    return cn


def simulate_counts(bins: dict, cn: np.ndarray, male: bool, tf: float, seed: int, base_depth: float = 320.0,
                    panel_bp=None, gc_slope: float = 0.35) -> np.ndarray:
    rng = np.random.default_rng(seed)
    panel_bp = np.zeros(len(cn)) if panel_bp is None else np.asarray(panel_bp, dtype=float)
    base = base_depth * (1.0 + gc_slope * (bins["gc"] - 0.45)) * np.exp2(0.15 * (np.log2(panel_bp + 1000.0)
                                                                              - np.log2(1000.0)))
    normal = np.where(bins["chrom"] == "chrX", 1.0 if male else 2.0, 2.0)
    auto = bins["chrom"] != "chrX"
    denom = float(np.mean((1.0 - tf) * 2.0 + tf * cn[auto]))
    return rng.poisson(np.clip(base * ((1.0 - tf) * normal + tf * cn) / denom, 8.0, None)).astype(np.float64)


def simulate_two_read(bins: dict, cn: np.ndarray, minor: np.ndarray, male: bool, tf: float, seed: int,
                      sites_per_bin: float = 60.0, floor: float = 0.007, balanced: float = 0.10):
    """Two-read sites per bin and those whose reads differ, at the rate the stated state gives."""
    rng = np.random.default_rng(seed)
    n = rng.poisson(sites_per_bin, len(cn))
    q = ((1.0 - tf) + tf * minor) / np.maximum(2.0 * (1.0 - tf) + tf * cn, 1e-9)
    rate = floor + (balanced - floor) * 4.0 * q * (1.0 - q)
    if male:
        rate = np.where(bins["chrom"] == "chrX", floor, rate)
    return n, rng.binomial(n, np.clip(rate, 0.0, 1.0))


def on_target_rows(bins: dict, cn: np.ndarray, minor: np.ndarray, male: bool, tf: float, seed: int,
                   per_window: int = 45, depth: int = 60, every: int = 5, bias: float = 0.90) -> list:
    """Read counts at the sites of one panel interval in every bin of a stated step, for the stated state:
    the rows of the table of on-target sites. bias is the weight alternate reads are seen with."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(0, len(cn), every):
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
        seen = bias * share / (bias * share + (1.0 - share))
        d = rng.poisson(depth, per_window)
        alt = rng.binomial(d, seen)
        for k in range(per_window):
            rows.append({"chrom": ch, "pos": int(pos[k]), "ref": "A", "alt": "G", "population_af": f"{af[k]:.4f}",
                         "window": f"W{i}", "arm": bins["arm"][i], "ref_reads": int(d[k] - alt[k]),
                         "alt_reads": int(alt[k])})
    return rows


def normalise(bins: dict, counts: np.ndarray, male: bool, panel_bp=None, excluded=None) -> dict:
    n = len(counts)
    return cnb.normalise_bins(bins, counts, np.zeros(n) if panel_bp is None else panel_bp,
                              np.zeros(n, dtype=bool) if excluded is None else excluded, 1 if male else 2, rules())


def write_inputs(folder: Path, name: str, bins: dict, counts, male: bool, two_read=None, panel_bp=None) -> dict:
    """The tables that copy_number_fit.py reads, for one simulated sample."""
    n = len(counts)
    panel_bp = np.zeros(n, dtype=np.int64) if panel_bp is None else np.asarray(panel_bp, dtype=np.int64)
    norm = normalise(bins, counts, male, panel_bp)
    paths = {"bins": folder / f"{name}.cn_bins.tsv"}
    cnb.write_bins(paths["bins"], bins, panel_bp, counts, norm, ["simulated"])
    if two_read is not None:
        paths["two_read"] = folder / f"{name}.cn_two_read_bins.tsv"
        rows = [{"chrom": bins["chrom"][i], "start": int(bins["start"][i]), "end": int(bins["end"][i]),
                 "arm": bins["arm"][i], "sites_two_reads": int(two_read[0][i]),
                 "sites_two_reads_differ": int(two_read[1][i])} for i in range(n)]
        write_table(paths["two_read"], list(rows[0].keys()), rows, notes=["simulated"])
    return paths


def run_fit(folder: Path, name: str, paths: dict, extra=()) -> list:
    """Runs copy_number_fit.py and returns the rows of the index of hypotheses."""
    cmd = [PYTHON, str(REPO / "bin" / "copy_number_fit.py"), "--sample", name, "--bins", str(paths["bins"]),
           "--rules", str(RULES), "--classes", str(CLASSES), "--lesions", str(LESIONS),
           "--sex-complement", str(COMPLEMENT), "--out-dir", str(folder)]
    if "two_read" in paths:
        cmd += ["--two-read", str(paths["two_read"])]
    p = subprocess.run(cmd + list(extra), capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2000:])
    return read_table(folder / f"{name}.cn_hypotheses.tsv")


def line_of(row: dict) -> str:
    return row["karyotype"].split(" [")[0]
