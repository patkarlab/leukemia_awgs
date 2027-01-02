#!/usr/bin/env python3
"""
test_qc_figures.py

The quality figures of a case (bin/qc_figures.py, with the flag --figures-rules
of bin/qc_al_sample.py that writes what they are counted from), held to the
same values counted another way: base by base and read by read, with Python's
own statistics. Every depth, read and name is made up.

  1. depth                       medians, means and shares equal those of the
                                 list of every base
  2. regions                     in genome order, 2 before 10 before X; each with
                                 the median of its own bases
  3. reads, no end reason        all reads, and beside them those from the
                                 provisional limit up; which way is said
  4. reads with an end reason    the rejected left out of the fragment figures,
                                 with their number and median on their own rows
  5. the whole run               from the lengths of every read; the depth on over
                                 off the panel is the enrichment check's own
  6. quality                     of the mean error; shares at the cut-offs
  7. the tables of the pictures  every read in one class; reads beyond the axis
                                 are in the table and marked; the curve falls
                                 from all bases to none
  8. what is refused             depth counts of other regions, stats that do not
                                 add up, a rules table without a row
  9. from an alignment           a small made-up alignment: the depth of every
                                 base by pysam and samtools, against mosdepth and
                                 the script; a read counted once over two regions;
                                 supplementary records add no read
 10. without the flag            the outputs of qc_al_sample.py are byte for byte
                                 the same, and none is added
 11. the panel without the key   gets nothing new: the command of its step and
                                 what is published
"""

import collections
import gzip
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
RULES = REPO / "assets" / "qc_figures_rules.tsv"
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def rows_of(path):
    lines = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    return [dict(zip(lines[0], c)) for c in lines[1:]]


def close(text, value, within=0.0051):
    try:
        return abs(float(text) - value) <= within
    except ValueError:
        return False


def n50(lengths):
    half, upto = sum(lengths) / 2, 0
    for n in sorted(lengths, reverse=True):
        upto += n
        if upto >= half:
            return n


REGIONS = [("late", "chrX", 100, 400), ("ten", "chr10", 50, 250), ("two_b", "chr2", 900, 1001), ("two_a", "chr2", 10, 210)]


def write_inputs(folder, depths, reads, whole, top=1000):
    folder.mkdir()
    with open(folder / "regions.tsv", "w") as fh:
        fh.write("region\tchrom\tstart\tend\tspan_bp\tmean_depth\tpct_ge_15x\n")
        for name, chrom, start, end in REGIONS:
            d = depths[name]
            fh.write(f"{name}\t{chrom}\t{start}\t{end}\t{end - start}\t{sum(d) / len(d):.2f}\t0\n")
    with gzip.open(folder / "counts.bed.gz", "wt") as fh:
        fh.write("#chrom\tstart\tend\tregion\t" + "\t".join(f"{t}X" for t in range(1, top + 1)) + "\n")
        for name, chrom, start, end in REGIONS:
            fh.write(f"{chrom}\t{start}\t{end}\t{name}\t"
                     + "\t".join(str(sum(v >= t for v in depths[name])) for t in range(1, top + 1)) + "\n")
    with gzip.open(folder / "reads.tsv.gz", "wt") as fh:
        fh.write("length\tq_mean_error\tend_reason\n")
        fh.writelines(f"{n}\t{q}\t{e}\n" for n, q, e in reads)
    counts = collections.Counter(whole)
    (folder / "stats.txt").write_text(f"SN\tsequences:\t{len(whole)}\nSN\ttotal length:\t{sum(whole)}\t# made up\n"
                                      + "".join(f"RL\t{n}\t{c}\n" for n, c in sorted(counts.items())))
    (folder / "enrichment.tsv").write_text("sample\tmedian_depth_panel\tmedian_depth_off_panel\nC\t80\t8.5\n")
    (folder / "unusable.tsv").write_text("sample\tmedian_depth_panel\tmedian_depth_off_panel\nC\tinput_not_usable\t.\n")


def run(folder, rules=RULES, enrichment=("enrichment.tsv",), threshold=15):
    done = subprocess.run([sys.executable, "-B", str(BIN / "qc_figures.py"), "--case", "C", "--regions", str(folder / "regions.tsv"),
                           "--depth-counts", str(folder / "counts.bed.gz"), "--reads", str(folder / "reads.tsv.gz"),
                           "--run-stats", str(folder / "stats.txt"), "--enrichment", *[str(folder / e) for e in enrichment],
                           "--rules", str(rules), "--threshold", str(threshold), "--out-dir", str(folder / "out")],
                          capture_output=True, text=True)
    path = folder / "out" / "C.qc_figures.tsv"
    return done, ({r["figure"]: r for r in rows_of(path)} if path.exists() else {})


def counted():
    rng = random.Random(11)
    depths = {name: [max(0, round(rng.gauss(m, s))) for _ in range(end - start)]
              for (name, _c, start, end), (m, s) in zip(REGIONS, ((12, 4), (40, 9), (35, 15), (55, 20)))}
    reads = [(round(rng.lognormvariate(8.4, 0.6)), round(rng.gauss(20, 3), 2), "signal_positive") for _ in range(901)] \
        + [(round(rng.lognormvariate(6.2, 0.3)), round(rng.gauss(18, 3), 2), "made_up_rejection") for _ in range(300)] \
        + [(60, ".", "signal_positive"), (150_000, 21.0, "signal_positive")]
    whole = [r[0] for r in reads] + [round(rng.lognormvariate(6.2, 0.3)) for _ in range(5000)]
    bases = [v for name, *_ in REGIONS for v in depths[name]]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        write_inputs(tmp / "a", depths, [(n, q, ".") for n, q, _e in reads], whole)
        done, got = run(tmp / "a")
        value = lambda f: got[f]["value"]                                       # noqa: E731
        check("the script writes its tables", done.returncode == 0 and len(got) > 30, done.stderr)
        if not got:
            return
        # ---- 1
        check("1 the median per base", close(value("median_depth_per_base"), statistics.median(bases)))
        check("1 the mean per base", close(value("mean_depth_per_base"), statistics.fmean(bases), 0.011))
        means = [round(statistics.fmean(depths[name]), 2) for name, *_ in REGIONS]
        check("1 the median of the region means is another figure, named for what it is",
              close(value("median_of_region_means"), statistics.median(means))
              and got["median_of_region_means"]["label"] != got["median_depth_per_base"]["label"])
        check("1 the shares at 10, 15, 20 and 30", all(
            close(value(f"share_at_{t}"), 100 * sum(v >= t for v in bases) / len(bases)) for t in (10, 15, 20, 30)))
        check("1 the regions below the threshold", int(value("regions_below_threshold")) == sum(m < 15 for m in means) == 1)
        check("1 every figure has a definition, and no cell is empty",
              all(all(r.values()) and len(r["definition"]) > 15 for r in got.values()))
        # ---- 2
        table = rows_of(tmp / "a" / "out" / "C.qc_region_depth.tsv")
        check("2 genome order", [r["region"] for r in table] == ["two_a", "two_b", "ten", "late"], [r["region"] for r in table])
        check("2 the median of the bases of each region",
              all(close(r["median_depth"], statistics.median(depths[r["region"]]), 0.051) for r in table))
        check("2 the share of the bases of each region", all(
            close(r[f"pct_at_{t}"], 100 * sum(v >= t for v in depths[r["region"]]) / len(depths[r["region"]]))
            for r in table for t in (10, 15, 20, 30)))
        # ---- 3
        lengths = [r[0] for r in reads]
        for suffix, kept in (("", lengths), ("_from_floor", [n for n in lengths if n >= 1500])):
            deciles = statistics.quantiles(kept, n=20, method="inclusive")
            check(f"3 the figures of the {'reads from the limit up' if suffix else 'reads on the panel'}", all((
                int(value(f"fragment_reads{suffix}")) == len(kept), int(value(f"fragment_bases{suffix}")) == sum(kept),
                close(value(f"fragment_median{suffix}"), statistics.median(kept), 0.051),
                close(value(f"fragment_mean{suffix}"), statistics.fmean(kept), 0.051),
                int(value(f"fragment_n50{suffix}")) == n50(kept), int(value(f"fragment_longest{suffix}")) == max(kept),
                close(value(f"fragment_p10{suffix}"), deciles[1], 0.051), close(value(f"fragment_p25{suffix}"), deciles[4], 0.051),
                close(value(f"fragment_p75{suffix}"), deciles[14], 0.051), close(value(f"fragment_p90{suffix}"), deciles[17], 0.051))))
        check("3 the way is said, and there is no row of rejected reads",
              "do not say why they ended" in value("fragment_way") and "rejected_reads" not in got)
        # ---- 5, 6
        check("5 the whole run", (int(value("run_reads")), int(value("run_bases")), int(value("run_n50")))
              == (len(whole), sum(whole), n50(whole)) and close(value("run_median"), statistics.median(whole), 0.051))
        check("5 the shares on the panel", close(value("run_share_reads_on_panel"), 100 * len(lengths) / len(whole))
              and close(value("run_share_bases_on_panel"), 100 * sum(lengths) / sum(whole)))
        check("5 the depth on over off is that of the enrichment check", close(value("run_depth_on_over_off"), 80 / 8.5))
        q = [r[1] for r in reads if r[1] != "."]
        check("6 the quality of the reads", close(value("median_read_quality"), statistics.median(q))
              and all(close(value(f"share_q{c}"), 100 * sum(v >= c for v in q) / len(q)) for c in (10, 20)))
        check("6 four figures in one line", all(t in value("in_one_line") for t in (
            f"{value('median_depth_per_base')}x", value("share_at_15"), "median fragment", "N50")), value("in_one_line"))
        # ---- 7
        bins = rows_of(tmp / "a" / "out" / "C.qc_length_histogram.tsv")
        check("7 every read is in one class, and each class holds its own reads", all(
            int(b["reads"]) == sum(int(b["length_from"]) <= n < int(b["length_below"]) for n in lengths) for b in bins)
            and sum(int(b["reads"]) for b in bins) == len(lengths) and sum(int(b["bases"]) for b in bins) == sum(lengths))
        drawn = [b for b in bins if b["on_axis"] == "yes"]
        check("7 the axis starts at 100 and leaves out no more than the rule says; what lies beyond stays in the table",
              int(drawn[0]["length_from"]) == 100 and sum(int(b["reads"]) for b in bins if b["on_axis"] == "no"
                                                          and int(b["length_from"]) > 100) <= 0.001 * len(lengths) + 1
              and sum(int(b["reads"]) for b in bins if b["on_axis"] == "no") >= 1)
        curve = rows_of(tmp / "a" / "out" / "C.qc_depth_curve.tsv")
        check("7 the curve holds the bases at each depth", all(
            int(r["bases_at_least"]) == sum(v >= int(r["depth"]) for v in bases) for r in curve) and curve[0]["share_at_least"] == "100")
        classes = rows_of(tmp / "a" / "out" / "C.qc_quality_histogram.tsv")
        check("7 every read with a quality is in one class", sum(int(c["reads"]) for c in classes) == len(q))

        # ---- 4
        rules = tmp / "rules.tsv"
        rules.write_text(re.sub(r"^rejected_reasons\tnone", "rejected_reasons\tmade_up_rejection|other",
                                re.sub(r"^end_reason_tag\tnone", "end_reason_tag\tzz", RULES.read_text(), flags=re.M), flags=re.M))
        write_inputs(tmp / "b", depths, reads, whole)
        done, got = run(tmp / "b", rules)
        kept, cut = [r[0] for r in reads if r[2] != "made_up_rejection"], [r[0] for r in reads if r[2] == "made_up_rejection"]
        check("4 the rejected reads are left out of the fragment figures", done.returncode == 0
              and int(got["fragment_reads"]["value"]) == len(kept) and int(got["fragment_n50"]["value"]) == n50(kept)
              and close(got["fragment_median"]["value"], statistics.median(kept), 0.051), done.stderr)
        if got:
            check("4 and have rows of their own, with their number and median",
                  int(got["rejected_reads"]["value"]) == len(cut) == 300
                  and close(got["rejected_median"]["value"], statistics.median(cut), 0.051)
                  and "left out" in got["fragment_way"]["value"])
            bins = rows_of(tmp / "b" / "out" / "C.qc_length_histogram.tsv")
            check("4 the classes hold them apart", sum(int(b["rejected_reads"]) for b in bins) == 300
                  and sum(int(b["rejected_bases"]) for b in bins) == sum(cut))
        # the tag is asked for and no read has it: the second way, said
        write_inputs(tmp / "c", depths, [(n, q, ".") for n, q, _e in reads], whole)
        done, got = run(tmp / "c", rules, ("unusable.tsv",))
        check("4 a tag no read carries: nothing is left out in silence", "do not say" in got["fragment_way"]["value"]
              and int(got["fragment_reads"]["value"]) == len(reads))
        check("5 an enrichment check that could not measure: not assessed, with the reason",
              got["run_depth_on_over_off"]["value"].startswith("not assessed: "))
        done, got = run(tmp / "c", rules, ("enrichment.tsv", "unusable.tsv"))
        check("5 of two tables the one that measured is read", close(got["run_depth_on_over_off"]["value"], 80 / 8.5))
        done, got = run(tmp / "c", rules, ("unusable.tsv", "enrichment.tsv"))
        check("5 in whichever order they come", close(got["run_depth_on_over_off"]["value"], 80 / 8.5))

        # ---- 8
        write_inputs(tmp / "d", depths, [(100, 20, ".")], whole)
        text = gzip.open(tmp / "d" / "counts.bed.gz", "rt").read().replace("chr10\t50\t", "chr10\t51\t")
        with gzip.open(tmp / "d" / "counts.bed.gz", "wt") as fh:
            fh.write(text)
        done, got = run(tmp / "d")
        check("8 depth counts of other regions are refused", done.returncode == 1 and not got and "regions" in done.stderr)
        write_inputs(tmp / "e", depths, [(100, 20, ".")], whole)
        path = tmp / "e" / "stats.txt"
        path.write_text(path.read_text().replace(f"SN\tsequences:\t{len(whole)}", f"SN\tsequences:\t{len(whole) + 1}"))
        done, got = run(tmp / "e")
        check("8 stats that do not add up are refused", done.returncode == 1 and not got and "add up" in done.stderr)
        rules.write_text(re.sub(r"^quality_bin.*\n", "", RULES.read_text(), flags=re.M))
        done, _got = run(tmp / "a", rules)
        check("8 a rules table without a row is refused", done.returncode == 1 and "quality_bin" in done.stderr)


def from_alignment():
    if not all(shutil.which(t) for t in ("mosdepth", "samtools")):
        check("9 mosdepth and samtools are on the path", False)
        return
    import numpy as np
    import pysam
    rng = random.Random(5)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        header = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": "chr1", "LN": 60000}, {"SN": "chr2", "LN": 60000}]}
        made = []
        for n in range(700):
            size, chrom = rng.choice((400, 900, 2500, 6000)), rng.randrange(2)
            made.append((chrom, rng.randrange(0, 60000 - size), size, f"read{n}", 0))
            if n % 9 == 0:
                made.append((chrom, rng.randrange(0, 59000), 500, f"read{n}", 2048))
        bam = tmp / "made_up.bam"
        qualities = {}
        with pysam.AlignmentFile(str(bam), "wb", header=header) as out:
            for chrom, start, size, name, flag in sorted(made):
                r = pysam.AlignedSegment(out.header)
                r.query_name, r.flag, r.reference_id, r.reference_start, r.mapping_quality = name, flag, chrom, start, rng.choice((0, 60))
                gap = rng.choice((0, 0, 30))
                r.cigartuples = [(4, 20), (0, size - 100), (2, gap), (0, 80)] if gap else [(4, 20), (0, size - 20)]
                r.query_sequence = "A" * size
                q = [rng.randrange(5, 41) for _ in range(size)]
                r.query_qualities = pysam.qualitystring_to_array("".join(chr(v + 33) for v in q))
                if not flag:
                    qualities[name] = (size, -10 * np.log10(np.mean([10 ** (-v / 10) for v in q])))
                r.set_tag("zz", "made_up_rejection" if size == 400 else "signal_positive")
                out.write(r)
        pysam.index(str(bam))
        bed = tmp / "panel.bed"
        spans = [("chr1", 1000, 9000, "ONE"), ("chr1", 9000, 15000, "TWO"), ("chr2", 20000, 33000, "THREE")]
        bed.write_text("".join("\t".join(map(str, s)) + "\n" for s in spans))
        rules = tmp / "rules.tsv"
        rules.write_text(re.sub(r"^rejected_reasons\tnone", "rejected_reasons\tmade_up_rejection",
                                re.sub(r"^end_reason_tag\tnone", "end_reason_tag\tzz", RULES.read_text(), flags=re.M), flags=re.M))

        def step(name, *more):
            done = subprocess.run([sys.executable, "-B", str(BIN / "qc_al_sample.py"), "--bam", str(bam), "--bed", str(bed),
                                   "--sample", "C", "--outdir", str(tmp / name), "--threads", "1", *more], capture_output=True, text=True)
            return done, {p.name: p.read_bytes() for p in (tmp / name).iterdir()} if (tmp / name).is_dir() else {}
        done, plain = step("plain")
        done2, more = step("more", "--figures-rules", str(rules))
        check("9 the step runs, with and without the flag", done.returncode == done2.returncode == 0, done2.stderr[-400:])
        same = ["C.region_coverage.tsv", "C.readlen_qscore.tsv", "C.readlen_hist.png", "C.qscore_hist.png"]
        check("10 with the flag the outputs it had are byte for byte the same", all(plain.get(n) and plain[n] == more.get(n) for n in same))
        check("10 without it nothing is added", not {"C.depth_counts.bed.gz", "C.panel_reads.tsv.gz"} & set(plain)
              and {"C.depth_counts.bed.gz", "C.panel_reads.tsv.gz"} <= set(more))
        stats = subprocess.run(["samtools", "stats", "-F", "0x900", str(bam)], capture_output=True, text=True).stdout
        (tmp / "stats.txt").write_text("".join(ln + "\n" for ln in stats.splitlines() if ln.startswith(("SN", "RL"))))
        done = subprocess.run([sys.executable, "-B", str(BIN / "qc_figures.py"), "--case", "C", "--regions", str(tmp / "more" / "C.region_coverage.tsv"),
                               "--depth-counts", str(tmp / "more" / "C.depth_counts.bed.gz"), "--reads", str(tmp / "more" / "C.panel_reads.tsv.gz"),
                               "--run-stats", str(tmp / "stats.txt"), "--rules", str(rules), "--threshold", "15", "--out-dir", str(tmp / "out")],
                              capture_output=True, text=True)
        check("9 the figures of the alignment are written", done.returncode == 0, done.stderr)
        if done.returncode:
            return
        got = {r["figure"]: r["value"] for r in rows_of(tmp / "out" / "C.qc_figures.tsv")}
        # another way: every base, by samtools depth; every read, by name
        deep = {}
        for chrom, start, end, name in spans:
            text = subprocess.run(["samtools", "depth", "-a", "-G", "1796", "-r", f"{chrom}:{start + 1}-{end}", str(bam)],
                                  capture_output=True, text=True).stdout
            deep[name] = [int(ln.split("\t")[2]) for ln in text.splitlines()]
        every = [v for d in deep.values() for v in d]
        check("9 every base was read", len(every) == sum(e - s for _c, s, e, _n in spans) == int(got["panel_bases"]))
        check("9 the median per base and the share at 15 equal a count of every base",
              close(got["median_depth_per_base"], statistics.median(every))
              and close(got["share_at_15"], 100 * sum(v >= 15 for v in every) / len(every)), (got["median_depth_per_base"], statistics.median(every)))
        check("9 and so does each region", all(close(r["median_depth"], statistics.median(deep[r["region"]]), 0.051)
                                               for r in rows_of(tmp / "out" / "C.qc_region_depth.tsv")))
        names = set()
        with pysam.AlignmentFile(str(bam)) as fh:
            for chrom, start, end, _n in spans:
                names |= {r.query_name for r in fh.fetch(chrom, start, end) if not r.is_supplementary}
        kept = [qualities[n][0] for n in names if qualities[n][0] != 400]
        check("9 a read over two regions counts once, a supplementary record adds none",
              int(got["fragment_reads"]) == len(kept) and int(got["fragment_bases"]) == sum(kept)
              and int(got["rejected_reads"]) == len(names) - len(kept) > 0, (got["fragment_reads"], len(kept)))
        check("9 the quality is that of the mean error",
              close(got["median_read_quality"], statistics.median(round(qualities[n][1], 2) for n in names)))
        check("9 the whole run counts every primary read once", int(got["run_reads"]) == 700
              and int(got["run_bases"]) == sum(v[0] for v in qualities.values()))


def wiring():
    module = (REPO / "modules" / "local" / "qc_ontarget.nf").read_text()
    check("11 the command of a panel without the table is what it was",
          "figures_rules.name == 'NO_FILE' ? ''" in module and "--threads ${task.cpus}${figures_arg}\n" in module)
    check("11 what the figures are counted from is optional and is not published", re.search(
        r'panel_reads\.tsv\.gz"\), emit: counts, optional: true', module) is not None
        and "fn.endsWith('.depth_counts.bed.gz') || fn.endsWith('.panel_reads.tsv.gz') ? null : fn"
        in (REPO / "conf" / "modules.config").read_text())
    check("11 the panels with the report of a case name the rules table, and no other", panel_blocks.named_by_present("qc_figures_rules"))
    flow = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("11 the two new steps run for a panel that names it only",
          flow.count("params.panels[meta.panel]?.qc_figures_rules") == 1 and "T2T_TRACK.out.qc_counts" in flow)
    figures = (REPO / "modules" / "local" / "qc_figures.nf").read_text()
    check("12 two tables of one name, each in a folder of its own, where the depth check was repeated",
          "path(enrichment, stageAs: 'enrichment/?/*')" in figures and ".mix(ENRICHMENT_RECORD.out.realigned_depth)" in flow)
    check("12 the stub of QC_ONTARGET writes what the figures are counted from, so that the stub run reaches QC_FIGURES",
          re.search(r"figures_rules\.name.*NO_FILE.*touch .*depth_counts\.bed\.gz .*panel_reads\.tsv\.gz", module[module.index("stub:"):]) is not None)
    text = RULES.read_text().lower() + (BIN / "qc_figures.py").read_text().lower()
    check("no verdict: neither the rules nor the script speak of shearing or call a value good or poor",
          not re.search(r"shear|over-?fragment|\bpoor\b|\bgood\b|\bbad\b|acceptable|adequate", text))
    rules = {r["key"]: r for r in rows_of(RULES)}
    check("the limit of 1,500 bases is a row marked provisional",
          (rules["fragment_floor_bp"]["value"], rules["fragment_floor_bp"]["status"]) == ("1500", "provisional"))


def main():
    for part in (counted, from_alignment, wiring):
        part()
    print(f"test_qc_figures: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
