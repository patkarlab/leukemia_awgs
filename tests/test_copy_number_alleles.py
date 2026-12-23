#!/usr/bin/env python3
"""
test_copy_number_alleles.py

bin/copy_number_alleles.py: the two-read counts off target, the read counts on
target, and the model that reads minor-allele shares from them.

Carried over from the add-on's tests at the commit of
assets/copy_number_port_source.tsv
(tests/test_allele_balance_karyotype.py, test_bam_2read_snp_extraction_and_chry_sex_inference):
an alignment written here with twelve sites: four with one read of each allele,
four with two reads of one allele, one with three reads, one with one read, one
whose second read has a low base quality, one whose second read shows a third
base. Eight two-read sites, four of them differing.

  1. the packed site list is read back as it was packed
  2. the carried alignment: two-read sites and those that differ; the same
     reads counted without a cap at the on-target sites
  3. on-target sites: only those inside the panel, outside the exclusion list,
     with single-base alleles
  4. the expected two-read rate and the minor share of a copy state; a genome
     and its doubling give the same share
  5. calibration with no arm balanced: reference bias, the share of every arm,
     and an arm of one parent that forms no two groups
  6. the design effect: near one for independent sites, above it when the sites
     of an interval move together
  7. windows with too few heterozygous-looking sites in every sample of a run
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_alleles as cna  # noqa: E402
from copy_number_tables import read_table, wilson_interval, write_table  # noqa: E402

REPO = sim.REPO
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
CODE = {"A": 0, "C": 1, "G": 2, "T": 3}


def pack(sites: dict, prefix: str) -> dict:
    """The packed layout that load_two_read_sites reads: per chromosome sorted (position, ref, alt)."""
    offsets, ov_offsets, delta, overflow, nib = [0], [0], [], [], []
    for ch in cna.CANONICAL_CHROMS:
        last = 0
        for pos, ref, alt in sites.get(ch, []):
            d = pos - last
            last = pos
            if d >= 65535:
                delta.append(65535)
                overflow.append(d)
            else:
                delta.append(d)
            nib.append((CODE[ref] << 2) | CODE[alt])
        offsets.append(len(delta))
        ov_offsets.append(len(overflow))
    if len(nib) % 2:
        nib.append(0)
    packed = [nib[i] | (nib[i + 1] << 4) for i in range(0, len(nib), 2)]
    return {f"{prefix}_chrom_offsets": np.array(offsets, dtype=np.int32),
            f"{prefix}_overflow_offsets": np.array(ov_offsets, dtype=np.int32),
            f"{prefix}_pos_delta_u16": np.array(delta, dtype=np.uint16),
            f"{prefix}_pos_overflow_u32": np.array(overflow, dtype=np.uint32),
            f"{prefix}_alleles_packed_u8": np.array(packed, dtype=np.uint8)}


with tempfile.TemporaryDirectory() as tmp:
    import pysam

    tmp = Path(tmp)
    # ---- 1. the packed site list
    chosen = [(5_000_000 + 300 * k, "ACGT"[k % 4], "CGTA"[k % 4]) for k in range(12)]
    listed = {"chr1": chosen, "chr2": [(70_000, "A", "G"), (1_200_000, "T", "C")], "chrX": [(3_000_000, "G", "A")]}
    np.savez(tmp / "sites.npz", **pack(listed, "b38"))
    two_sites = cna.load_two_read_sites(tmp / "sites.npz", "b38")
    check("positions come back", list(two_sites["chr1"][0]) == [p for p, _, _ in chosen]
          and list(two_sites["chr2"][0]) == [70_000, 1_200_000])
    check("alleles come back", "".join(map(chr, two_sites["chr1"][1])) == "".join(r for _, r, _ in chosen)
          and "".join(map(chr, two_sites["chr1"][2])) == "".join(a for _, _, a in chosen))
    check("a chromosome without sites is empty", len(two_sites["chr5"][0]) == 0)

    # ---- 2. the carried alignment
    header = {"HD": {"VN": "1.6", "SO": "coordinate"},
              "SQ": [{"SN": ch, "LN": mb * 1_000_000} for ch, (mb, _) in sim.SHAPE_MB.items()]}
    hdr = pysam.AlignmentHeader.from_dict(header)
    recs = []

    def add(pos0, base, bq=25, mapq=60, flag=0):
        a = pysam.AlignedSegment(hdr)
        a.query_name = f"r{len(recs)}"
        a.flag, a.reference_id, a.reference_start, a.mapping_quality = flag, 0, pos0, mapq
        seq = ["A"] * 40
        seq[10] = base
        a.query_sequence = "".join(seq)
        a.cigartuples = [(0, 40)]
        q = [25] * 40
        q[10] = bq
        a.query_qualities = pysam.qualitystring_to_array("".join(chr(v + 33) for v in q))
        recs.append((pos0, a))

    def third(ref, alt):
        return next(b for b in "ACGT" if b not in (ref, alt))

    for k in range(0, 4):                       # one read of each allele
        p, r, a = chosen[k]
        add(p - 10, r)
        add(p - 10, a)
    for k in range(4, 8):                       # two reads of the reference allele
        p, r, a = chosen[k]
        add(p - 10, r)
        add(p - 10, r)
    p, r, a = chosen[8]                         # three reads
    add(p - 10, r)
    add(p - 10, r)
    add(p - 10, a)
    p, r, a = chosen[9]                         # one read
    add(p - 10, r)
    p, r, a = chosen[10]                        # the second read has a low base quality
    add(p - 10, r)
    add(p - 10, a, bq=5)
    p, r, a = chosen[11]                        # the second read shows a third base
    add(p - 10, r)
    add(p - 10, third(r, a))
    p, r, a = chosen[0]
    add(p - 10, a, mapq=5)                      # below the mapping quality: not counted
    add(p - 10, a, flag=1024)                   # duplicate: not counted
    recs.sort(key=lambda x: x[0])
    bam = tmp / "t.bam"
    with pysam.AlignmentFile(str(bam), "wb", header=hdr) as out:
        for _, a in recs:
            out.write(a)
    pysam.index(str(bam))
    on_sites = {"chr1": {"pos": np.array([c[0] for c in chosen], dtype=np.int32),
                         "ref": np.array([ord(c[1]) for c in chosen], dtype=np.uint8),
                         "alt": np.array([ord(c[2]) for c in chosen], dtype=np.uint8)}}
    res = cna.scan_alignment(bam, bins, two_sites, on_sites, rules, threads=2)
    b5 = int(np.where((bins["chrom"] == "chr1") & (bins["start"] == 5_000_000))[0][0])
    check("eight two-read sites", int(res["bin_sites"].sum()) == 8 and int(res["bin_sites"][b5]) == 8,
          str(int(res["bin_sites"].sum())))
    check("four of them differ", int(res["bin_diffs"].sum()) == 4, str(int(res["bin_diffs"].sum())))
    o_ref, o_alt = res["on_counts"]["chr1"]
    check("on target the same reads are counted without a cap: the site with three reads",
          (int(o_ref[8]), int(o_alt[8])) == (2, 1), f"{o_ref[8]} {o_alt[8]}")
    check("a base of low quality is not counted", (int(o_ref[10]), int(o_alt[10])) == (1, 0))
    check("a third base is not counted", (int(o_ref[11]), int(o_alt[11])) == (1, 0))
    check("reads of low mapping quality and duplicates are not counted", (int(o_ref[0]), int(o_alt[0])) == (1, 1))
    sites2, diff2 = cna.two_read_counts_per_bin(np.array([10, 20, 1_000_005]), np.array([1, 2, 1], dtype=np.uint8),
                                                np.array([1, 0, 0], dtype=np.uint8), 2, 1_000_000)
    check("two-read sites per bin", list(sites2) == [2, 0] and list(diff2) == [1, 0], f"{sites2} {diff2}")

    # ---- 3. the on-target site list
    lst = tmp / "sites.tsv"
    lst.write_text("chrom\tpos\tref\talt\taf\n"
                   "chr1\t1001\tA\tG\t0.4\n"       # inside
                   "chr1\t1501\tAT\tG\t0.4\n"      # not a single base
                   "chr1\t1801\tC\tT\t0.5\n"       # in the exclusion list
                   "chr1\t5001\tC\tT\t0.5\n"       # outside the panel
                   "chr3\t101\tC\tT\t0.5\n")       # a chromosome without panel
    on = cna.load_on_target_sites(lst, [("chr1", 900, 2000, "W1")], [("chr1", 1700, 1900, "")])
    check("only single-base sites inside the panel and outside the exclusion list",
          list(on) == ["chr1"] and list(on["chr1"]["pos"]) == [1000] and list(on["chr1"]["window"]) == ["W1"], str(on))

    # ---- 7. windows low in every sample of a run
    def window_rows(ratios):
        return [{"chrom": "chr1", "start": 1000 * (k + 1), "end": 1000 * (k + 1) + 500, "window": f"W{k}", "arm": "p",
                 "sites": 200, "sites_assessed": 180, "median_depth": "60.0", "sites_in_band": int(80 * r),
                 "sites_expected_in_band": "80.0", "seen_to_expected": f"{r:.3f}", "assessed": "yes"}
                for k, r in enumerate(ratios)]

    paths = []
    for s, ratios in enumerate(([0.02, 0.9, 0.1], [0.10, 1.0, 0.9], [0.30, 0.8, 0.2])):
        paths.append(str(tmp / f"s{s}.cn_windows.tsv"))
        write_table(paths[-1], cna.WINDOW_COLUMNS, window_rows(ratios))
    cmd = [sim.PYTHON, str(REPO / "bin" / "copy_number_alleles.py"), "windows", "--rules", str(sim.RULES)]
    out = tmp / "excluded.tsv"
    p = subprocess.run(cmd + ["--window-tables", *paths, "--out", str(out)], capture_output=True, text=True)
    got = read_table(out) if p.returncode == 0 else []
    check("a window low in every sample is listed, one low in some is not",
          [r["window"] for r in got] == ["W0"], p.stderr[-300:] + str([r["window"] for r in got]))
    check("the statement names what it may be and what it does not rule out",
          bool(got) and "site list or of the mapping" in got[0]["statement"] and "not ruled out" in got[0]["statement"])
    p = subprocess.run(cmd + ["--window-tables", paths[0], "--out", str(out)], capture_output=True, text=True)
    check("one sample: not assessed", p.returncode == 0 and read_table(out) == [] and "not assessed" in open(out).read())

# ---- 4. expectations
floor, bal = 0.007, 0.10
check("both parents alike: the balanced level", abs(cna.expected_two_read_rate(1, 1, 0.8, floor, bal) - bal) < 1e-12)
check("one parent in every cell: the one-parent level", abs(cna.expected_two_read_rate(1, 0, 1.0, floor, bal) - floor) < 1e-12)
check("no tumour cells: the balanced level", abs(cna.expected_two_read_rate(1, 0, 0.0, floor, bal) - bal) < 1e-12)
check("two of one parent in half the cells",
      abs(cna.expected_two_read_rate(2, 0, 0.5, floor, bal) - (floor + (bal - floor) * 0.75)) < 1e-12)
check("the order of major and minor does not matter",
      cna.expected_two_read_rate(0, 2, 0.5, floor, bal) == cna.expected_two_read_rate(2, 0, 0.5, floor, bal))
check("one copy left", abs(cna.minor_share(1, 0, 0.8) - 0.2 / 1.2) < 1e-12)
check("three copies, two to one, in every cell", abs(cna.minor_share(3, 1, 1.0) - 1.0 / 3.0) < 1e-12)
f = 0.8
check("a genome and its doubling give the same share at the purity of the same depth",
      all(abs(cna.minor_share(t, m, f) - cna.minor_share(2 * t, 2 * m, f / (2.0 - f))) < 1e-12
          for t, m in ((1, 0), (2, 1), (3, 1), (2, 0))))
lo, hi = wilson_interval(10, 100)
check("the interval of a rate holds the rate", lo < 0.10 < hi and 0.04 < lo and hi < 0.18, f"{lo} {hi}")

# ---- 5. calibration with no arm balanced
rng = np.random.default_rng(5)
true_w, true_q = 0.90, [0.35, 0.25, 0.12, 0.40, 0.01]
ref_l, alt_l, af_l, region = [], [], [], []
for k, q in enumerate(true_q):
    m = 2500
    af = rng.uniform(0.25, 0.75, m)
    geno = np.array([rng.choice(3, p=[(1 - a) ** 2, 2 * a * (1 - a), a ** 2]) for a in af])
    depth = rng.poisson(60, m)
    side = rng.random(m) < 0.5
    share = np.where(geno == 0, 0.003, np.where(geno == 2, 0.997, np.where(side, q, 1.0 - q)))
    seen = true_w * share / (true_w * share + (1.0 - share))
    alt = rng.binomial(depth, seen)
    ref_l.append(depth - alt)
    alt_l.append(alt)
    af_l.append(af)
    region.append(np.full(m, k))
model = cna.SiteModel(np.concatenate(ref_l), np.concatenate(alt_l), np.concatenate(af_l), rules)
region = np.concatenate(region)
cal = cna.calibrate_on_target(model, region, len(true_q), rules)
check("the reference bias is found with no arm balanced", abs(cal["par"]["w"] - true_w) < 0.03, str(cal["par"]["w"]))
check("and its interval holds it", cal["bias_low"] <= true_w <= cal["bias_high"] and cal["bias_status"] == "measured",
      f"{cal['bias_low']} {cal['bias_high']} {cal['bias_status']}")
check("the share of every arm that forms two groups",
      all(abs(cal["q_region"][k] - true_q[k]) <= 0.02 for k in range(4)), str(list(cal["q_region"])))
check("those arms form the two groups", bool(cal["two_groups_formed"][:4].all()), str(list(cal["two_groups_formed"])))
check("an arm of one parent forms none, and is read low", (not cal["two_groups_formed"][4]) and cal["q_region"][4] < 0.05,
      f"{cal['two_groups_formed'][4]} {cal['q_region'][4]}")
check("the bias was not read from that arm", not np.isfinite(cal["w_region"][4]))

# ---- 6. the design effect
m = 6000
reg = np.repeat(np.arange(4), m // 4)
blk = np.repeat(np.arange(m // 20), 20)
stat = np.abs(rng.normal(0.0, 0.05, m))
free = cna.design_effect(stat, np.ones(m, dtype=bool), blk, reg, rules)
check("independent sites: near one", free is not None and 0.6 < free["value"] < 1.6, str(free))
shared = stat + np.repeat(rng.normal(0.0, 0.03, m // 20), 20)
tied = cna.design_effect(shared, np.ones(m, dtype=bool), blk, reg, rules)
check("sites of an interval that move together: above one", tied is not None and tied["value"] > 3.0, str(tied))
check("too few intervals: not measured", cna.design_effect(stat[:200], np.ones(200, dtype=bool), blk[:200], reg[:200], rules) is None)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
