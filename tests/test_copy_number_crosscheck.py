#!/usr/bin/env python3
"""
test_copy_number_crosscheck.py

bin/copy_number_crosscheck.py: the selected hypothesis of the fit beside a
segment file of R ichorCNA.

  1. the parts: the segment file is read with its starts moved to the grid;
     the baseline of R ichorCNA is the copy number of most of its autosomal
     bins; every pair of states has its wording
  2. a simulated sample (a male with one chromosome lost and one gained)
     beside a segment file written for the test: a loss seen by both, a gain
     that R ichorCNA reads as a loss, a gain it reads as unchanged, a gain of
     its own, a chromosome it does not read
  3. the tables carry the selected hypothesis and who selected it, and
     follow another hypothesis when the reader names one
  4. megabases and segment counts of the summary
  5. without a segment file the tables say 'not assessed'
  6. files of two different hypotheses stop the step
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_crosscheck as cross  # noqa: E402
from copy_number_karyotype import expected_of, read_sex_complement, sex_copies, state_of  # noqa: E402
from copy_number_tables import read_table  # noqa: E402

REPO = sim.REPO
passed = failed = 0
HEADER = ["ID", "chrom", "start", "end", "num.mark", "seg.median.logR", "copy.number", "call", "subclone.status",
          "logR_Copy_Number", "Corrected_Copy_Number", "Corrected_Call"]
CALL = {0: "HOMD", 1: "HETD", 2: "NEUT", 3: "GAIN", 4: "AMP"}


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def write_seg(path, segments, name="sample"):
    """segments: (chrom, start_mb, end_mb, copies[, subclonal]); written as R ichorCNA writes them."""
    with open(path, "w") as fh:
        fh.write("\t".join(HEADER) + "\n")
        for chrom, a, b, copies, *rest in segments:
            log2 = np.log2(max(copies, 0.05) / 2.0)
            fh.write("\t".join(str(v) for v in [
                name, chrom, a * 1_000_000 + 1, b * 1_000_000, b - a, f"{log2:.6f}", copies, CALL[copies],
                "TRUE" if rest and rest[0] else "FALSE", f"{copies:.4f}", copies, CALL[copies]]) + "\n")


def run(folder, name, selected_dir, out, seg=None, karyotype=None, segments=None):
    cmd = [sim.PYTHON, str(REPO / "bin" / "copy_number_crosscheck.py"), "--sample", name,
           "--selected", str(selected_dir / f"{name}.cn_selected.tsv"),
           "--segments", str(segments or selected_dir / f"{name}.cn_selected.segments.tsv"),
           "--karyotype", str(karyotype or selected_dir / f"{name}.cn_selected.karyotype.json"),
           "--bins", str(folder / f"{name}.cn_bins.tsv"), "--rules", str(sim.RULES), "--out-dir", str(out)]
    if seg is not None:
        cmd += ["--ichorcna-seg", str(seg)]
    return subprocess.run(cmd, capture_output=True, text=True)


def select(folder, name, out, hypothesis=None):
    cmd = [sim.PYTHON, str(REPO / "bin" / "copy_number_select.py"), "--sample", name,
           "--index", str(folder / f"{name}.cn_hypotheses.tsv"), "--fit-dir", str(folder), "--out-dir", str(out)]
    if hypothesis is not None:
        cmd += ["--hypothesis", str(hypothesis)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-800:])


rules = sim.rules()
x_name = rules.s("sex_x_chromosome")
mb = rules.i("bin_size_bp")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)

    # ---- 1. the parts
    seg = tmp / "parts.seg.txt"
    write_seg(seg, [("chr1", 5, 100, 3), ("chr1", 100, 248, 2), ("chr2", 1, 242, 3), ("chr3", 1, 198, 3, True),
                    (x_name, 3, 150, 1)])
    got = cross.read_ichorcna(seg)
    check("five segments are read", len(got) == 5, str(len(got)))
    check("a start of R ichorCNA is moved to the grid: 5000001 is the bin that starts at 5000000",
          got[0]["start"] == 5 * mb and got[0]["end"] == 100 * mb, str(got[0]))
    check("copies, call and marks are read", (got[0]["copies"], got[0]["call"], got[0]["marks"]) == (3, "GAIN", 95))
    check("the subclonal mark is read", [g["subclonal"] for g in got] == ["no", "no", "no", "yes", "no"])
    base = cross.ichorcna_baseline(got, x_name)
    check("the baseline is the copy number of most autosomal bins, X left out", base == 3, str(base))
    check("against it three copies are unchanged, two a loss, four a gain",
          [cross.state_of_ichorcna({"copies": c}, 3) for c in (3, 2, 4)] == ["unchanged", "loss", "gain"])
    check("a segment without a copy number is not read",
          cross.state_of_ichorcna({"copies": None}, 3) == cross.NOT_READ)
    bad = tmp / "bad.seg.txt"
    bad.write_text("chrom\tstart\tend\nchr1\t1\t1000000\n")
    p = subprocess.run([sim.PYTHON, "-c",
                        f"import sys; sys.path.insert(0, r'{REPO / 'bin'}'); import copy_number_crosscheck as c; "
                        f"c.read_ichorcna(r'{bad}')"], capture_output=True, text=True)
    check("a file that is no segment file of R ichorCNA stops the step", p.returncode != 0 and "R ichorCNA" in p.stderr,
          p.stderr[-200:])
    A = cross.AGREEMENTS
    pairs = {("loss", "loss"): A[0], ("gain", "gain"): A[0], ("loss", "gain"): A[1], ("gain", "loss"): A[1],
             ("loss", "unchanged"): A[2], ("unchanged", "gain"): A[3], ("one parent", "unchanged"): A[4],
             ("one parent", "loss"): A[5], ("gain", cross.NOT_READ): A[6], (cross.NOT_READ, "loss"): A[7],
             ("one parent", cross.NOT_READ): A[8], ("unchanged", "unchanged"): "",
             ("unchanged", cross.NOT_READ): "", (cross.NOT_READ, "unchanged"): "",
             (cross.NOT_READ, cross.NOT_READ): ""}
    check("every pair of states has its wording",
          all(cross.agreement_of(f, i) == want for (f, i), want in pairs.items()),
          str([(k, cross.agreement_of(*k)) for k, want in pairs.items() if cross.agreement_of(*k) != want]))
    check("no wording is used for two different kinds of pair", len(set(A)) == len(A))
    # the state of a row by its own copies, and the copies expected
    row = {"chrom": x_name, "start": "3000000", "end": "154000000", "total_copies": "2", "minor_copies": "not assessed",
           "takes_part_in_choice": "yes"}
    complement = read_sex_complement(sim.COMPLEMENT)

    def x_expected(baseline):
        return expected_of(x_name, baseline, x_name, sex_copies(complement, baseline, "male")[0])

    check("under three copies two X of a male are the copies that the table of sex complements gives: unchanged",
          x_expected(3) == 2 and state_of(row, x_expected(3), True) == "unchanged")
    check("under four copies two X of a male are the copies expected",
          x_expected(4) == 2 and state_of(row, x_expected(4), True) == "unchanged")
    check("under two copies two X of a male are a gain against the one expected",
          x_expected(2) == 1 and state_of(row, x_expected(2), True) == "gain")
    check("under three copies one X of a male is a loss against the two expected",
          state_of(dict(row, total_copies="1"), x_expected(3), True) == "loss")
    auto = {"chrom": "chr7", "start": "1000000", "end": "159000000", "total_copies": "2", "minor_copies": "0",
            "takes_part_in_choice": "yes"}
    check("two copies at four: a loss against four",
          expected_of(auto["chrom"], 4, x_name, x_expected(4)) == 4 and state_of(auto, 4, False) == "loss")
    check("the copies expected, all from one parent: one parent", state_of(auto, 2, False) == "one parent")
    three = dict(auto, total_copies="3", minor_copies="1")
    check("a row is read by its own copies, whatever the karyotype line calls it",
          state_of(three, 2, False) == "gain" and state_of(three, 3, False) == "unchanged")
    check("a row without copies is unchanged", state_of(dict(auto, total_copies="not assessed"), 2, False) == "unchanged")

    # ---- 2. a simulated sample beside a written segment file
    name = "sample"
    bins = sim.synthetic_bins()
    male, tf = True, 0.78
    cn = sim.copies(bins, male, {"chr7": 1, "chr8": 3})
    minor = np.floor(cn / 2.0)
    minor[cn == 3] = 1
    minor[bins["chrom"] == x_name] = 0
    counts = sim.simulate_counts(bins, cn, male, tf, 105)
    two = sim.simulate_two_read(bins, cn, minor, male, tf, seed=11)
    paths = sim.write_inputs(tmp, name, bins, counts, male, two)
    index = sim.run_fit(tmp, name, paths)
    sel_dir = tmp / "selected"
    select(tmp, name, sel_dir)
    sel = read_table(sel_dir / f"{name}.cn_selected.tsv")[0]
    segs = read_table(sel_dir / f"{name}.cn_selected.segments.tsv")
    with open(sel_dir / f"{name}.cn_selected.karyotype.json") as fh:
        karyo = json.load(fh)
    state = {}
    for s in segs:
        k = state_of(s, expected_of(s["chrom"], int(karyo["baseline_copies"]), x_name, karyo["x_copies_expected"]),
                     s["chrom"] == x_name)
        state.setdefault(s["chrom"], set()).add(k)
    check("the fit of the test sample: chromosome 7 lost, chromosome 8 gained, the others unchanged",
          state["chr7"] == {"loss"} and state["chr8"] == {"gain"}
          and all(v == {"unchanged"} for c, v in state.items() if c not in ("chr7", "chr8")), str(state))
    span = {c: (min(int(s["start"]) for s in segs if s["chrom"] == c) // mb,
                max(int(s["end"]) for s in segs if s["chrom"] == c) // mb) for c in state}
    a7, b7 = span["chr7"]
    a8, b8 = span["chr8"]
    half8 = (a8 + b8) // 2
    a9, b9 = span["chr9"]
    written = [("chr7", a7, b7, 1),                     # a loss seen by both
               ("chr8", a8, half8, 1),                  # a gain of the fit that R ichorCNA reads as a loss
               ("chr8", half8, b8, 2),                  # and as unchanged
               ("chr9", a9, a9 + 20, 3, True),          # a gain of R ichorCNA alone
               ("chr9", a9 + 20, b9, 2)]
    written += [(c, span[c][0], span[c][1], 2) for c in state
                if c not in ("chr1", "chr7", "chr8", "chr9", x_name)]      # chr1 and X: not read by R ichorCNA
    seg = tmp / f"{name}.seg.txt"
    write_seg(seg, written, name)
    out = tmp / "out"
    p = run(tmp, name, sel_dir, out, seg)
    check("the step runs", p.returncode == 0, p.stderr[-400:])
    rows = read_table(out / f"{name}.cn_crosscheck.tsv")
    got = [(r["chrom"], int(r["start"]) // mb, int(r["end"]) // mb, r["fit_state"], r["ichorcna_state"],
            r["agreement"]) for r in rows]
    want = [("chr7", a7, b7, "loss", "loss", A[0]),
            ("chr8", a8, half8, "gain", "loss", A[1]),
            ("chr8", half8, b8, "gain", "unchanged", A[2]),
            ("chr9", a9, a9 + 20, "unchanged", "gain", A[3])]
    check("the four regions with a change, in genome order, each with its agreement", got == want,
          f"{got} != {want}")
    by_chrom = {(r["chrom"], r["start"]): r for r in rows}
    r7 = by_chrom[("chr7", str(a7 * mb))]
    check("copies and log2 of both methods are written",
          (r7["fit_total_copies"], r7["ichorcna_copies"], r7["ichorcna_call"]) == ("1", "1", "HETD")
          and float(r7["fit_log2_median"]) < -0.4 and abs(float(r7["ichorcna_log2_median"]) + 1.0) < 1e-3, str(r7))
    check("each method against its own baseline", r7["fit_baseline_copies"] == "2" == r7["ichorcna_baseline_copies"])
    check("the size is the megabases of the region", all(int(r["size_mb"]) * mb == int(r["end"]) - int(r["start"])
                                                         for r in rows))
    check("the subclonal mark of R ichorCNA is carried",
          by_chrom[("chr9", str(a9 * mb))]["ichorcna_subclonal"] == "yes" and r7["ichorcna_subclonal"] == "no")
    check("no cell is empty", all(str(v) != "" for r in rows for v in r.values()))
    check("a chromosome that both call unchanged has no row", not any(r["chrom"] == "chr2" for r in rows))
    check("a chromosome unchanged in the fit and not read by R ichorCNA has no row",
          not any(r["chrom"] in ("chr1", x_name) for r in rows))

    # ---- 3. the hypothesis is recorded and followed
    check("every row carries the selected hypothesis and who selected it",
          all(r["hypothesis"] == sel["hypothesis"] and r["selected_by"] == sel["selected_by"] for r in rows))
    summary = read_table(out / f"{name}.cn_crosscheck.summary.tsv")
    check("the summary is one row with the same record",
          len(summary) == 1 and summary[0]["hypothesis"] == sel["hypothesis"]
          and summary[0]["selected_by"] == sel["selected_by"] and summary[0]["karyotype"] == sel["karyotype"])
    summary = summary[0]
    others = [r for r in index if r["default"] != "yes"]
    if others:
        k = others[-1]["hypothesis"]
        sel2 = tmp / "selected_other"
        select(tmp, name, sel2, k)
        p = run(tmp, name, sel2, tmp / "out_other", seg)
        rows2 = read_table(tmp / "out_other" / f"{name}.cn_crosscheck.tsv") if p.returncode == 0 else []
        segs2 = read_table(sel2 / f"{name}.cn_selected.segments.tsv")
        check("with another hypothesis named the table is made for it",
              p.returncode == 0 and all(r["hypothesis"] == k and "reader" in r["selected_by"] for r in rows2)
              and read_table(tmp / "out_other" / f"{name}.cn_crosscheck.summary.tsv")[0]["hypothesis"] == k,
              p.stderr[-300:])
        copies2 = {(s["chrom"], s["total_copies"]) for s in segs2}
        check("and its copies are those of that hypothesis",
              all((r["chrom"], r["fit_total_copies"]) in copies2 for r in rows2 if r["fit_state"] != cross.NOT_READ))
    else:
        check("the simulated fit gives more than one hypothesis", False)

    # ---- 4. the summary
    check("megabases with the same direction", int(summary["mb_same_direction"]) == b7 - a7, summary["mb_same_direction"])
    check("megabases with opposite direction", int(summary["mb_opposite_direction"]) == half8 - a8)
    check("megabases of the fit alone", int(summary["mb_fit_only"]) == b8 - half8)
    check("megabases of R ichorCNA alone", int(summary["mb_ichorcna_only"]) == 20)
    check("megabases read by both hold those four and what both call unchanged",
          int(summary["mb_read_by_both"]) == int(summary["mb_both_unchanged"]) + (b7 - a7) + (b8 - a8) + 20)
    check("the smallest segment counted is that of the rules",
          int(summary["min_segment_mb"]) == rules.i("min_segment_bins") * mb // 1_000_000)
    check("changed segments of R ichorCNA: three, one with the same direction in the fit",
          (summary["ichorcna_changed_segments"], summary["of_these_same_direction_in_fit"],
           summary["of_these_not_read_by_fit"]) == ("3", "1", "0"), str(summary))
    check("changed segments of the fit: two, one with the same direction in R ichorCNA",
          (summary["fit_changed_segments"], summary["of_these_same_direction_in_ichorcna"],
           summary["of_these_not_read_by_ichorcna"]) == ("2", "1", "0"), str(summary))
    check("the chromosomes that R ichorCNA does not read are named",
          summary["chromosomes_not_read_by_ichorcna"] == f"chr1, {x_name}", summary["chromosomes_not_read_by_ichorcna"])
    check("neither method is called correct", "neither method is called correct" in summary["statement"])
    check("no cell of the summary is empty", all(str(v) != "" for v in summary.values()))

    # a change of the fit where R ichorCNA reads nothing: written, and counted as not read
    seg_no7 = tmp / "no7.seg.txt"
    write_seg(seg_no7, [w for w in written if w[0] != "chr7"], name)
    p = run(tmp, name, sel_dir, tmp / "out_no7", seg_no7)
    rows3 = read_table(tmp / "out_no7" / f"{name}.cn_crosscheck.tsv") if p.returncode == 0 else []
    r7 = [r for r in rows3 if r["chrom"] == "chr7"]
    check("a change of the fit that R ichorCNA does not read is written as such",
          len(r7) == 1 and r7[0]["agreement"] == A[6] and r7[0]["ichorcna_state"] == cross.NOT_READ
          and r7[0]["ichorcna_copies"] == cross.NOT_READ, str(r7))
    s3 = read_table(tmp / "out_no7" / f"{name}.cn_crosscheck.summary.tsv")[0] if p.returncode == 0 else {}
    check("and counted as not read",
          s3.get("of_these_not_read_by_ichorcna") == "1" and int(s3.get("mb_fit_change_not_read_by_ichorcna", 0)) == b7 - a7,
          str(s3))

    # ---- 5. without a segment file
    p = run(tmp, name, sel_dir, tmp / "out_none")
    check("the step runs without a segment file", p.returncode == 0, p.stderr[-300:])
    rows4 = read_table(tmp / "out_none" / f"{name}.cn_crosscheck.tsv")
    check("the changes of the fit are listed alone",
          [(r["chrom"], r["fit_state"]) for r in rows4] == [("chr7", "loss"), ("chr8", "gain")], str(rows4))
    check("the cells of R ichorCNA say not assessed",
          all(r[c] == cross.NOT_ASSESSED for r in rows4
              for c in ("ichorcna_state", "ichorcna_copies", "ichorcna_call", "ichorcna_baseline_copies",
                        "ichorcna_log2_median", "ichorcna_subclonal")) and
          all("not assessed" in r["agreement"] for r in rows4))
    s4 = read_table(tmp / "out_none" / f"{name}.cn_crosscheck.summary.tsv")[0]
    check("and so does the summary",
          s4["ichorcna_assessed"] == "no" and s4["mb_read_by_both"] == cross.NOT_ASSESSED
          and s4["fit_changed_segments"] == "2" and "not assessed" in s4["statement"])
    empty = tmp / "NO_FILE"
    empty.write_text("")
    p = run(tmp, name, sel_dir, tmp / "out_empty", empty)
    check("an empty file is read as no segment file",
          p.returncode == 0 and read_table(tmp / "out_empty" / f"{name}.cn_crosscheck.summary.tsv")[0]
          ["ichorcna_assessed"] == "no", p.stderr[-200:])

    # ---- 6. files of two hypotheses
    if others:
        p = run(tmp, name, sel_dir, tmp / "out_mixed", seg, segments=sel2 / f"{name}.cn_selected.segments.tsv")
        check("a segment table of another hypothesis than the selection stops the step",
              p.returncode != 0 and "hypothesis" in p.stderr, p.stderr[-200:])
        p = run(tmp, name, sel_dir, tmp / "out_mixed2", seg, karyotype=sel2 / f"{name}.cn_selected.karyotype.json")
        check("so does a karyotype record of another hypothesis", p.returncode != 0 and "hypothesis" in p.stderr,
              p.stderr[-200:])

    # ---- 7. a record without the copies of X expected
    (tmp / "old.karyotype.json").write_text(json.dumps({key: v for key, v in karyo.items() if key != "x_copies_expected"}))
    p = run(tmp, name, sel_dir, tmp / "out_old", seg, karyotype=tmp / "old.karyotype.json")
    check("a karyotype record written before the table of sex complements stops the step",
          p.returncode != 0 and "x_copies_expected" in p.stderr, p.stderr[-200:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
