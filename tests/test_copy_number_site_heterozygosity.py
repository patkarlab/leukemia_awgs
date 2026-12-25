#!/usr/bin/env python3
"""
test_copy_number_site_heterozygosity.py

tools/copy_number_site_heterozygosity.py on a constructed site list: the same
sites on two builds, with a shift between the builds that changes once, sites
that only one build holds, and a file of population frequencies on one of
them. No real file is read.

  1. tie_lists: every tie is a true one, a site that one list lacks stays
     untied, and nearly every site that both hold is tied across the change
     of shift
  2. the table: the mean of 2p(1-p) over the tied sites with a frequency, per
     bin; a record with other bases and a site without a record give no
     frequency; of a record with two alternate alleles the value of the
     listed one is taken; a bin with too few sites reads "not assessed"
  3. the record: counts, checksums, source
  4. the check against a second file: it passes on values rounded to two
     places, and with unrelated values the tool stops and writes nothing
  5. a frequency key that the file does not hold stops the tool
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
sys.path.insert(0, str(REPO / "tools"))
import copy_number_alleles as cna  # noqa: E402
import copy_number_site_heterozygosity as het  # noqa: E402
from copy_number_tables import read_table, write_table  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
TOOL = REPO / "tools" / "copy_number_site_heterozygosity.py"
CODE = {"A": 0, "C": 1, "G": 2, "T": 3}
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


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


rng = np.random.default_rng(11)
PAIRS = [(r, a) for r in "ACGT" for a in "ACGT" if r != a]
N = 300                       # sites of the first chromosome on the build of the bins
SHIFT_1, SHIFT_2, CHANGE = 10_000, 10_750, 150
ONLY_BINS = (40, 200)         # sites that the build of the frequencies lacks

pos_b = np.sort(rng.choice(np.arange(50_000, 2_950_000), N, replace=False))
pair = [PAIRS[k] for k in rng.integers(0, len(PAIRS), N)]
af = np.round(rng.uniform(0.02, 0.98, N), 4)
# the same sites on the build of the frequencies; index of each in that list
on_f = []
for k in range(N):
    if k in ONLY_BINS:
        continue
    on_f.append((int(pos_b[k]) + (SHIFT_1 if k < CHANGE else SHIFT_2), pair[k][0], pair[k][1], k))
# two sites that only the build of the frequencies holds
for extra in (pos_b[70] + SHIFT_1 + 37, pos_b[230] + SHIFT_2 + 41):
    on_f.append((int(extra), "A", "C", -1))
on_f.sort()
truth = {k: i for i, (_p, _r, _a, k) in enumerate(on_f) if k >= 0}      # site -> index in the other list
second = [(100_000 + 9_000 * k, "A", "G") for k in range(10)]            # a chromosome with ten sites
list_b = {"chr1": [(int(pos_b[k]), pair[k][0], pair[k][1]) for k in range(N)], "chr2": second}
list_f = {"chr1": [(p, r, a) for p, r, a, _k in on_f], "chr2": [(p + 500, r, a) for p, r, a in second]}

NO_RECORD, OTHER_BASES, TWO_ALT = 10, 20, 30                              # sites of the first chromosome


def vcf_lines():
    out = ["##fileformat=VCFv4.1", "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO"]
    for p, r, a, k in on_f:
        if k == NO_RECORD:
            continue
        value = 0.5 if k < 0 else af[k]
        if k == OTHER_BASES:
            out.append(f"1\t{p + 1}\t.\t{a}\t{r}\t100\tPASS\tAC=5;AF={value};AN=10")
        elif k == TWO_ALT:
            other = [b for b in "ACGT" if b not in (r, a)][0]
            out.append(f"1\t{p + 1}\t.\t{r}\t{other},{a}\t100\tPASS\tAC=5,6;AF=0.9,{value};AN=10")
        else:
            out.append(f"1\t{p + 1}\t.\t{r}\t{a}\t100\tPASS\tAC=5;AF={value};AN=10;EAS_AF=0.9")
    for p, r, a in list_f["chr2"]:
        out.append(f"2\t{p + 1}\t.\t{r}\t{a}\t100\tPASS\tAF=0.5")
    return out


def run_tool(folder, name, extra):
    cmd = [PYTHON, str(TOOL), "--sites", str(folder / "sites.npz"), "--frequencies", str(folder / "freq.vcf"),
           "--frequency-build", "b37", "--bin-build", "b38", "--bins", str(folder / "bins.tsv"),
           "--source", "constructed", "--out-table", str(folder / f"{name}.tsv"),
           "--out-record", str(folder / f"{name}.json")] + extra
    return subprocess.run(cmd, capture_output=True, text=True)


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    np.savez(tmp / "sites.npz", **pack(list_b, "b38"), **pack(list_f, "b37"))
    (tmp / "freq.vcf").write_text("\n".join(vcf_lines()) + "\n")
    rows = [{"chrom": ch, "start": s, "end": s + 1_000_000} for ch in ("chr1", "chr2") for s in (0, 1_000_000, 2_000_000)]
    write_table(tmp / "bins.tsv", ["chrom", "start", "end"], rows, notes=["constructed"])

    # ---- 1. tie_lists
    lb = cna.load_two_read_sites(tmp / "sites.npz", "b38")["chr1"]
    lf = cna.load_two_read_sites(tmp / "sites.npz", "b37")["chr1"]
    tied = het.tie_lists(lf[0], lf[1], lf[2], lb[0], lb[1], lb[2], 6, 400)
    check("one entry per site of the list of the bins", len(tied) == N)
    wrong = [k for k in range(N) if tied[k] >= 0 and truth.get(k) != int(tied[k])]
    check("every tie is a true one", not wrong, str(wrong[:5]))
    check("a site that the other list lacks stays untied", all(tied[k] == -1 for k in ONLY_BINS))
    n_tied = int((tied >= 0).sum())
    check("nearly every site that both lists hold is tied", n_tied >= len(truth) - 15, f"{n_tied} of {len(truth)}")
    check("sites are tied on both sides of the change of shift",
          (tied[:CHANGE - 20] >= 0).sum() >= CHANGE - 25 and (tied[CHANGE + 20:] >= 0).sum() >= N - CHANGE - 25)
    check("no site of the other list is tied twice", len(set(tied[tied >= 0].tolist())) == n_tied)

    # ---- 2. the table
    check_rows = [{"chrom": "chr1", "pos": int(pos_b[k]) + 1, "ref": pair[k][0], "alt": pair[k][1], "af": f"{af[k]:.2f}"}
                  for k in range(0, N, 2)]
    write_table(tmp / "check.tsv", ["chrom", "pos", "ref", "alt", "af"], check_rows, notes=["constructed"])
    p = run_tool(tmp, "out", ["--check-table", str(tmp / "check.tsv")])
    check("the tool runs", p.returncode == 0, p.stderr[-600:])
    table = read_table(tmp / "out.tsv")
    check("one row per bin of the two chromosomes", len(table) == 6, str(len(table)))
    with_value = [k for k in range(N) if tied[k] >= 0 and k not in (NO_RECORD, OTHER_BASES)]
    for b, row in enumerate(table[:3]):
        inside = [k for k in range(N) if b * 1_000_000 <= pos_b[k] < (b + 1) * 1_000_000]
        used = [k for k in inside if k in with_value]
        want = float(np.mean([2.0 * af[k] * (1.0 - af[k]) for k in used]))
        check(f"bin {b}: sites of the list", int(row["sites_of_the_list"]) == len(inside), row["sites_of_the_list"])
        check(f"bin {b}: sites with a frequency", int(row["sites_with_frequency"]) == len(used), row["sites_with_frequency"])
        check(f"bin {b}: the mean of 2p(1-p)", abs(float(row["mean_expected_heterozygosity"]) - want) < 1e-5,
              f"{row['mean_expected_heterozygosity']} against {want:.5f}")
    check("a record with two alternate alleles: the value of the listed one is taken",
          TWO_ALT in with_value and af[TWO_ALT] != 0.9)
    check("a bin with too few sites reads not assessed",
          table[3]["sites_with_frequency"] == "10" and table[3]["mean_expected_heterozygosity"] == "not assessed", str(table[3]))
    check("a bin with no site reads not assessed",
          table[4]["sites_of_the_list"] == "0" and table[4]["mean_expected_heterozygosity"] == "not assessed")
    check("no empty cell", all(v != "" for row in table for v in row.values()))
    head = [ln for ln in open(tmp / "out.tsv") if ln.startswith("#")]
    check("the notes name the source and the checksum of the frequency file",
          any("constructed" in ln and "sha256" in ln for ln in head))
    check("the notes say how the join was checked", any("checked against check.tsv" in ln for ln in head))

    # ---- 3. the record
    rec = json.load(open(tmp / "out.json"))
    check("record: sites tied", rec["sites_tied"] == n_tied + 10, str(rec["sites_tied"]))
    check("record: sites with a frequency", rec["sites_with_frequency"] == len(with_value) + 10, str(rec["sites_with_frequency"]))
    check("record: sites on each build", rec["sites_on_the_bin_build"] == N + 10 and rec["sites_on_the_frequency_build"] == N + 10)
    check("record: checksums of both files", len(rec["site_list_sha256"]) == 64 and len(rec["frequency_file_sha256"]) == 64)
    check("record: source and builds", rec["frequency_file_source"] == "constructed" and rec["frequency_build"] == "b37"
          and rec["bin_build"] == "b38")
    compared = sum(1 for k in range(0, N, 2) if k in with_value)
    check("record: the check counts the sites that both hold",
          rec["check"]["sites_compared"] == compared and rec["check"]["sites_that_agree"] == compared
          and rec["check"]["sites_far_apart"] == 0, str(rec["check"]))
    check("record: bins assessed", rec["bins"] == 6 and rec["bins_assessed"] == 3, f"{rec['bins']} {rec['bins_assessed']}")

    # ---- 4. the check stops a join that does not hold
    bad = [dict(r, af=f"{v:.2f}") for r, v in zip(check_rows, rng.uniform(0.02, 0.98, len(check_rows)))]
    write_table(tmp / "bad.tsv", ["chrom", "pos", "ref", "alt", "af"], bad, notes=["constructed"])
    p = run_tool(tmp, "stopped", ["--check-table", str(tmp / "bad.tsv")])
    check("unrelated values in the second file: the tool stops", p.returncode != 0 and "the join does not hold" in p.stderr,
          p.stderr[-300:])
    check("and writes nothing", not (tmp / "stopped.tsv").exists() and not (tmp / "stopped.json").exists())
    other = [dict(r, chrom="chr9") for r in check_rows]
    write_table(tmp / "other.tsv", ["chrom", "pos", "ref", "alt", "af"], other, notes=["constructed"])
    p = run_tool(tmp, "nothing", ["--check-table", str(tmp / "other.tsv")])
    check("a second file with no site in common: the tool stops", p.returncode != 0 and "cannot be checked" in p.stderr,
          p.stderr[-300:])
    p = run_tool(tmp, "unchecked", [])
    check("without a second file the table says that the join was not checked",
          p.returncode == 0 and any("was not checked" in ln for ln in open(tmp / "unchecked.tsv") if ln.startswith("#")))

    # ---- 5. a key that the file does not hold
    p = run_tool(tmp, "nokey", ["--frequency-key", "XX_AF"])
    check("a frequency key that the file does not hold stops the tool", p.returncode != 0 and "XX_AF" in p.stderr, p.stderr[-300:])
    p = run_tool(tmp, "otherkey", ["--frequency-key", "EAS_AF"])
    check("another key of the file is read where it is asked for", p.returncode == 0
          and abs(float(read_table(tmp / "otherkey.tsv")[0]["mean_expected_heterozygosity"]) - 0.18) < 0.01,
          p.stderr[-300:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
