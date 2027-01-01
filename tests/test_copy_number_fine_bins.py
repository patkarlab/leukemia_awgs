#!/usr/bin/env python3
"""
test_copy_number_fine_bins.py

bin/copy_number_fine_bins.py: the bins of 100,000 bases a chromosome is drawn with.
The genome is simulated (copy_number_sim.py); no sample and no reference is read.

  1. counting        the same reads as in the larger bins: at the leftmost base,
                     without duplicate, secondary and supplementary reads
  2. the values      one scale with the larger bins; a loss lies where theirs lies;
                     the single X of a male reads zero; bins of an exclusion list
                     and centromeres are not used and say so
  3. the scatter     is stated, and nothing is smoothed: a single bin that is off
                     stays off
  4. the pipeline    no step but the report takes the result
  5. the table of the reference has the bins of the larger one, ten to one, and one
     statement for each centromere
"""
import csv
import gzip
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_bins as cnb  # noqa: E402
import copy_number_fine_bins as fine  # noqa: E402
from copy_number_tables import write_table  # noqa: E402

REPO = sim.REPO
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def small_bins(large):
    """Ten bins for each of the larger ones, with its GC, mappability and timing."""
    out = {k: np.repeat(large[k], 10) for k in large}
    out["start"] = out["start"] + np.tile(np.arange(10) * 100_000, len(large["chrom"]))
    out["end"] = out["start"] + 100_000
    return out


def reference(path, bins):
    write_table(path, ["chrom", "start", "end", "gc", "map", "reptime", "is_centromere_or_gap", "arm"],
                [{"chrom": bins["chrom"][i], "start": int(bins["start"][i]), "end": int(bins["end"][i]), "gc": repr(float(bins["gc"][i])),
                  "map": repr(float(bins["map"][i])), "reptime": repr(float(bins["reptime"][i])),
                  "is_centromere_or_gap": str(bool(bins["is_centromere_or_gap"][i])), "arm": bins["arm"][i]} for i in range(len(bins["chrom"]))])


rules, large = sim.rules(), sim.synthetic_bins()
bins = small_bins(large)
LOSS = ("chr5", 70_000_000, 130_000_000)

# ---- 1
with tempfile.TemporaryDirectory() as tmp:
    import pysam

    hdr = pysam.AlignmentHeader.from_dict({"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": ch, "LN": mb * 1_000_000} for ch, (mb, _) in sim.SHAPE_MB.items()]})
    bam = Path(tmp) / "t.bam"
    with pysam.AlignmentFile(str(bam), "wb", header=hdr) as out:
        for n, (pos, flag, mapq) in enumerate([(2_000_100, 0, 60), (2_000_200, 0, 0), (2_099_990, 0, 60), (2_100_000, 0, 60), (2_100_500, 1024, 60), (2_100_600, 256, 60), (2_100_700, 2048, 60)]):
            a = pysam.AlignedSegment(hdr)
            a.query_name, a.flag, a.reference_id, a.reference_start, a.mapping_quality = f"r{n}", flag, 0, pos, mapq
            a.query_sequence, a.cigartuples = "A" * 30, [(0, 30)]
            a.query_qualities = pysam.qualitystring_to_array("5" * 30)
            out.write(a)
    pysam.index(str(bam))
    got = fine.count(bam, bins, rules, 2)
    there = {int(bins["start"][i]): int(got[i]) for i in np.flatnonzero(got)}
    check("1 reads at their leftmost base, the same flags left out", there == {2_000_000: 3, 2_100_000: 1}, str(there))
    check("1 as many reads as the larger bins count", got.sum() == cnb.count_reads(bam, large, rules, threads=2)["counts"].sum())

# ---- 2, 3
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    counts = sim.simulate_counts(bins, sim.copies(bins, True, {}, [(*LOSS, 1)]), True, 0.8, 5, 300.0)
    odd = int(np.flatnonzero((bins["chrom"] == "chr3") & (bins["start"] == 30_500_000))[0])
    counts[odd] *= 2
    whole = counts.reshape(-1, 10).sum(axis=1)
    norm = cnb.normalise_bins(large, whole, np.zeros(len(whole)), np.zeros(len(whole), dtype=bool), 1, rules)
    cnb.write_bins(tmp / "large.tsv", large, np.zeros(len(whole), dtype=np.int64), whole, norm, ["simulated"])
    (tmp / "large.json").write_text(json.dumps({"x_normal_copies": 1}))
    reference(tmp / "ref.tsv", bins)
    (tmp / "counts.tsv").write_text("chrom\tstart\traw_reads\n" + "".join(f"{c}\t{s}\t{int(n)}\n" for c, s, n in zip(bins["chrom"], bins["start"], counts)))
    (tmp / "out.bed").write_text("chr2\t10000000\t10100000\tmade up\n")
    done = subprocess.run([sim.PYTHON, str(REPO / "bin" / "copy_number_fine_bins.py"), "--sample", "s", "--counts", str(tmp / "counts.tsv"), "--bins", str(tmp / "ref.tsv"),
                           "--coarse-bins", str(tmp / "large.tsv"), "--coarse-record", str(tmp / "large.json"), "--exclude-bed", str(tmp / "out.bed"), "--rules", str(sim.RULES),
                           "--out", str(tmp / "s.tsv.gz"), "--json", str(tmp / "s.json")], capture_output=True, text=True)
    check("2 the command runs", done.returncode == 0, done.stderr[-400:])
    with gzip.open(tmp / "s.tsv.gz", "rt") as fh:
        rows = list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))
    record = json.loads((tmp / "s.json").read_text())
    check("2 one row for every bin", len(rows) == len(counts) and list(rows[0]) == fine.COLUMNS)

    def middle(chrom, a=0, b=10**9):
        return float(np.median([float(r["log2_ratio"]) for r in rows if r["used"] == "yes" and r["chrom"] == chrom and a <= int(r["start"]) < b]))
    same = np.nanmedian(norm["log2_ratio"][(large["chrom"] == "chr5") & (large["start"] >= LOSS[1]) & (large["end"] <= LOSS[2]) & norm["valid"]])
    check("2 a loss lies where the larger bins put it", abs(middle(*LOSS) - same) < 0.02 and same < -0.5, f"{middle(*LOSS):.3f} {same:.3f}")
    check("2 the rest of the chromosome is unchanged", abs(middle("chr5", 0, 60_000_000)) < 0.1, str(middle("chr5", 0, 60_000_000)))
    check("2 the single X of a male reads zero", abs(middle("chrX")) < 0.1, str(middle("chrX")))
    said = {(r["chrom"], int(r["start"])): r for r in rows}
    check("2 a bin of the exclusion list and a centromere are not used, and say why", said[("chr2", 10_000_000)]["used"] == "exclusion list"
          and said[("chr2", 10_000_000)]["log2_ratio"] == "not used" and said[("chr1", 123_500_000)]["used"] != "yes", str(said[("chr1", 123_500_000)]))
    check("3 a bin that is off stays off", float(said[("chr3", 30_500_000)]["log2_ratio"]) - middle("chr3") > 0.7, str(said[("chr3", 30_500_000)]))
    check("3 the scatter is stated, near what the counts give", record["scatter_log2"] is not None and 0.05 < record["scatter_log2"] < 0.2, str(record))
    check("3 the record says what it serves", "no segment" in record["serves"] and record["bin_size_bp"] == 100_000)

# ---- 4
text = "\n".join(re.sub(r"//.*", "", p.read_text()) for p in [REPO / "workflows" / "al_awgs.nf", *sorted((REPO / "subworkflows" / "local").glob("*.nf"))])
check("4 the result goes to the report and to the stretches with one allele, which read its depth, and to nothing else",
      len(re.findall(r"COPY_NUMBER_FINE_BINS\.out\.", text)) == 1 and len(re.findall(r"\bout\.fine_bins\b", text)) == 2 and len(re.findall(r"ONE_ALLELE\([^)]*COPY_NUMBER\.out\.fine_bins", text)) == 1
      and re.search(r"cn_fine_bins\s*: cn_ran \? COPY_NUMBER\.out\.fine_bins", text) is not None)

# ---- 5
with gzip.open(REPO / "assets" / "reference_bins_100kb.GRCh38.tsv.gz", "rt") as fh:
    ref = list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))
sizes = {int(r["end"]) - int(r["start"]) for r in ref}
check("5 every bin has 100,000 bases", sizes == {100_000}, str(sizes))
check("5 in the order of the chromosomes, without a gap", all(a["chrom"] != b["chrom"] or int(b["start"]) == int(a["end"]) for a, b in zip(ref, ref[1:]))
      and len({r["chrom"] for r in ref}) == 23)
marks = {}
for r in ref:
    marks.setdefault((r["chrom"], int(r["start"]) // 1_000_000), set()).add(r["is_centromere_or_gap"])
check("5 the bins of one megabase agree on the centromere", all(len(v) == 1 for v in marks.values()))

print(f"test_copy_number_fine_bins: {passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
