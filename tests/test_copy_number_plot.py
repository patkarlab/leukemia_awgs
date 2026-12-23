#!/usr/bin/env python3
"""
test_copy_number_plot.py

bin/copy_number_plot.py on a simulated sample (a male with one chromosome lost
and one gained). What is drawn is checked as numbers, without looking at a
picture:

  1. the dots: one per bin the fit used; blocks of two-read sites that hold at
     least the number of sites of the rule and stay within one arm
  2. on-target shares are corrected with the weight the fit measured, and
     sites that the fit did not read are not drawn
  3. the lines of every hypothesis are the predicted values of its own
     segment table, coloured by what its karyotype calls the segment, and the
     changes of its karyotype line are the labels
  4. a short segment that the karyotype line does not list is coloured by its
     own copies; the single X of a male against the count of the sex string
  5. one picture is written for every hypothesis of the index
"""

import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_plot as plot  # noqa: E402
from copy_number_tables import read_table, write_table  # noqa: E402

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
male, tf = True, 0.78
cn = sim.copies(bins, male, {"chr7": 1, "chr8": 3})
minor = np.floor(cn / 2.0)
minor[cn == 3] = 1
minor[bins["chrom"] == "chrX"] = 0

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    name = "sample"
    counts = sim.simulate_counts(bins, cn, male, tf, 105)
    two = sim.simulate_two_read(bins, cn, minor, male, tf, seed=11)
    paths = sim.write_inputs(tmp, name, bins, counts, male, two)
    index = sim.run_fit(tmp, name, paths)
    bin_rows = read_table(paths["bins"])
    used = [r for r in bin_rows if r["used"] == "yes" and r["log2_ratio"] != "not used"]

    # ---- 1. the dots
    meas = plot.measured(paths["bins"], paths["two_read"], None, None, None, rules)
    check("one depth dot per bin the fit used", len(meas["depth_x"]) == len(used) == len(meas["depth_y"]))
    check("the dots run from left to right in genome order", bool(np.all(np.diff(meas["depth_x"]) > 0)))
    need = rules.i("two_read_min_region_sites")
    blocks = meas["blocks"]
    check("there are blocks of two-read sites", len(blocks) > 20, str(len(blocks)))
    check("every block holds at least the sites of the rule", all(b["sites"] >= need for b in blocks))
    arm_of = {(r["chrom"], int(r["start"])): r["arm"] for r in bin_rows}
    check("a block stays within one arm",
          all({arm_of[(b["chrom"], s)] for s in range(b["start"], b["end"], rules.i("bin_size_bp"))
               if (b["chrom"], s) in arm_of} == {b["arm"]} for b in blocks))
    check("the share of a block lies in its interval", all(b["low"] <= b["rate"] <= b["high"] for b in blocks))
    total_two = sum(int(r["sites_two_reads"]) for r in read_table(paths["two_read"])
                    if (r["chrom"], int(r["start"])) in {(u["chrom"], int(u["start"])) for u in used})
    check("no two-read site is counted twice", sum(b["sites"] for b in blocks) <= total_two)
    check("without on-target counts the picture says so", "no on-target" in meas["on_target_note"])

    # ---- 2. on-target shares
    u0, u1 = used[10], used[11]
    not_used = next(r for r in bin_rows if r["used"] != "yes")
    sites = tmp / "sites.tsv.gz"
    with gzip.open(sites, "wt") as fh:
        fh.write("chrom\tpos\tref\talt\tpopulation_af\twindow\tarm\tref_reads\talt_reads\n")
        fh.write(f"{u0['chrom']}\t{int(u0['start']) + 500}\tA\tG\t0.5\tw1\t{u0['arm']}\t55\t45\n")       # drawn
        fh.write(f"{u0['chrom']}\t{int(u0['start']) + 900}\tA\tG\t0.5\tw1\t{u0['arm']}\t3\t2\n")         # too shallow
        fh.write(f"{u1['chrom']}\t{int(u1['start']) + 700}\tA\tG\t0.5\tw2\t{u1['arm']}\t30\t30\n")       # in a window left out
        fh.write(f"{not_used['chrom']}\t{int(not_used['start']) + 5}\tA\tG\t0.5\tw3\t{not_used['arm']}\t40\t40\n")
    windows = tmp / "windows.tsv"
    write_table(windows, ["chrom", "start", "end"], [{"chrom": u1["chrom"], "start": int(u1["start"]) + 600,
                                                       "end": int(u1["start"]) + 800}])
    cal = tmp / "cal.tsv"
    write_table(cal, ["item", "value", "interval", "statement"],
                [{"item": "reference bias: weight of alternate reads", "value": "0.900", "interval": "x",
                  "statement": "x"}])
    m2 = plot.measured(paths["bins"], paths["two_read"], sites, windows, cal, rules)
    check("only the site the fit read is drawn", len(m2["site_y"]) == 1, str(m2["site_y"]))
    check("its share is corrected with the weight of the calibration",
          len(m2["site_y"]) == 1 and abs(m2["site_y"][0] - 0.45 / (0.45 + 0.55 * 0.9)) < 1e-9)
    m3 = plot.measured(paths["bins"], paths["two_read"], sites, windows, None, rules)
    check("without a measured bias no on-target dot is drawn and the picture says why",
          len(m3["site_y"]) == 0 and "bias" in m3["on_target_note"])

    # ---- 3. the lines and labels of every hypothesis
    x_name = rules.s("sex_x_chromosome")
    default = next(r for r in index if r["default"] == "yes")
    for row in index:
        k = int(row["hypothesis"])
        segs = read_table(tmp / f"{name}.cn_h{k}.segments.tsv")
        karyotype = json.loads((tmp / f"{name}.cn_h{k}.karyotype.json").read_text())
        plan = plot.plan_hypothesis(meas["layout"], segs, karyotype, meas["male"], x_name)
        wanted = sorted(float(s["log2_predicted"]) for s in segs if plot.number(s["log2_predicted"]) is not None)
        check(f"hypothesis {k}: one depth line per segment, at its predicted level",
              sorted(v[2] for v in plan["lines"]["depth"]) == wanted)
        check(f"hypothesis {k}: one two-read line per segment with a predicted share",
              len(plan["lines"]["two_read"]) == sum(plot.number(s["two_read_predicted"]) is not None for s in segs))
        check(f"hypothesis {k}: the labels are the changes of its karyotype",
              sorted(t for _, t, _ in plan["labels"]) == sorted(a["label"] for a in karyotype["abnormalities"]))
        if row is default:
            off = meas["layout"]["offset"]
            kinds = {}
            for x0, x1, _, kind in plan["lines"]["depth"]:
                for ch in ("chr7", "chr8", "chr1"):
                    if off[ch] <= x0 and x1 <= off[ch] + meas["layout"]["end"][ch] / 1e6:
                        kinds.setdefault(ch, set()).add(kind)
            check("the default: the lost chromosome is drawn as a loss, the gained one as a gain, another as unchanged",
                  kinds.get("chr7") == {"loss"} and kinds.get("chr8") == {"gain"} and kinds.get("chr1") == {"unchanged"},
                  str(kinds))
            check("the default: its labels are -7 and +8", sorted(t for _, t, _ in plan["labels"]) == ["+8", "-7"],
                  str(plan["labels"]))

    # ---- 4. the colour of a line: the copies of its segment against the copies expected
    def seg(chrom, total, minor_copies, listed="no"):
        return {"chrom": chrom, "start": "1000000", "end": "3000000", "total_copies": str(total),
                "minor_copies": str(minor_copies), "takes_part_in_choice": listed}

    check("a segment with more copies than most of the genome is a gain", plot.state_of(seg("chr1", 3, 1), 2, False) == "gain")
    check("with fewer, a loss", plot.state_of(seg("chr1", 1, 0), 2, False) == "loss")
    check("with the same copies of one parent, one parent", plot.state_of(seg("chr1", 2, 0), 2, False) == "one parent")
    check("a long segment is read by its copies as a short one is",
          plot.state_of(seg("chr1", 3, 1, "yes"), 2, False) == "gain"
          and plot.state_of(seg("chr1", 2, 1, "yes"), 2, False) == "unchanged")
    check("a row on X is read against the copies of X that the karyotype record carries, another row against the "
          "copies of most of the genome",
          plot.state_of(seg("chrX", 2, "not assessed"), plot.expected_of("chrX", 3, "chrX", 2), True) == "unchanged"
          and plot.state_of(seg("chrX", 2, "not assessed"), plot.expected_of("chrX", 2, "chrX", 1), True) == "gain"
          and plot.state_of(seg("chrX", 1, "not assessed"), plot.expected_of("chrX", 3, "chrX", 2), True) == "loss"
          and plot.expected_of("chr1", 3, "chrX", 2) == 3)
    part = dict(seg("chr1", 2, 1, "yes"), end="30000000", log2_predicted="0.0", on_target_predicted="0.5",
                two_read_predicted="0.1")
    lost_with_part = {"baseline_copies": 2, "x_copies_expected": 1, "abnormalities": [
        {"chrom": "chr1", "start": 0, "end": 200_000_000, "kind": "loss", "label": "-1"},
        {"chrom": "chr1", "start": 1_000_000, "end": 30_000_000, "kind": "gain", "label": "gain(1p:1-30 Mb)"}]}
    plan1 = plot.plan_hypothesis({"offset": {"chr1": 0.0}}, [part], lost_with_part, False, x_name)
    check("a part named as gained inside a chromosome counted as lost holds the copies expected: its line is drawn "
          "as unchanged, and both labels are written",
          [k for *_x, k in plan1["lines"]["depth"]] == ["unchanged"]
          and sorted(t for _, t, _ in plan1["labels"]) == ["-1", "gain(1p:1-30 Mb)"], str(plan1))
    x_row = dict(seg("chrX", 2, "not assessed", "yes"), end="30000000", log2_predicted="0.0",
                 on_target_predicted="not assessed", two_read_predicted="not assessed")
    drawn = {}
    for level, x_copies in ((2, 1), (3, 2)):
        record = {"baseline_copies": level, "x_copies_expected": x_copies, "abnormalities": []}
        plan_x = plot.plan_hypothesis({"offset": {"chrX": 0.0}}, [x_row], record, True, "chrX")
        drawn[(level, x_copies)] = [k for *_x, k in plan_x["lines"]["depth"]]
    check("two X of a male are drawn as a gain where the record expects one, and as unchanged where it expects two",
          drawn == {(2, 1): ["gain"], (3, 2): ["unchanged"]}, str(drawn))
    try:
        plot.plan_hypothesis({"offset": {"chrX": 0.0}}, [x_row], {"baseline_copies": 3, "abnormalities": []}, True, "chrX")
        stopped = False
    except SystemExit as e:
        stopped = e.code not in (0, None)
    check("a karyotype record written before the table of sex complements stops the step", stopped)

    # ---- 5. the pictures
    out = tmp / "pictures"
    p = subprocess.run([sim.PYTHON, str(REPO / "bin" / "copy_number_plot.py"), "--sample", name,
                        "--index", str(tmp / f"{name}.cn_hypotheses.tsv"), "--fit-dir", str(tmp),
                        "--bins", str(paths["bins"]), "--two-read", str(paths["two_read"]),
                        "--rules", str(sim.RULES), "--out-dir", str(out)], capture_output=True, text=True)
    check("the pictures are written", p.returncode == 0, p.stderr[-400:])
    pictures = sorted(out.glob(f"{name}.cn_h*.genome.png"))
    check("one picture for every hypothesis of the index", len(pictures) == len(index), str(len(pictures)))
    check("each is a PNG of some size",
          all(f.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and f.stat().st_size > 20_000 for f in pictures))
    (tmp / f"{name}.cn_h{int(default['hypothesis'])}.karyotype.json").unlink()
    p = subprocess.run([sim.PYTHON, str(REPO / "bin" / "copy_number_plot.py"), "--sample", name,
                        "--index", str(tmp / f"{name}.cn_hypotheses.tsv"), "--fit-dir", str(tmp),
                        "--bins", str(paths["bins"]), "--rules", str(sim.RULES), "--out-dir", str(out)],
                       capture_output=True, text=True)
    check("a hypothesis of the index without its files stops the step", p.returncode != 0 and "hypothesis" in p.stderr,
          p.stderr[-200:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
