#!/usr/bin/env python3
"""
panel_depth.py: the depth of an alignment counted once, over bins from a file.

  1  the bins are those call_gene_cnv.py makes, and the count is its count, to the
     last digit: deletions inside a read, supplementary and secondary alignments,
     mapping quality, short, adjoining and overlapping regions, an absent contig
  2  bins of any other width, with gaps, against a count base by base
  3  the head: what a table rests on, and the stop where it differs
  4  the gene-level step writes the same files from these tables as from the
     alignments, and does not mix the two
  5  the pipeline: one count for each alignment, and no alignment into GENE_CNV
"""
import gzip
import random
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import call_gene_cnv      # noqa: E402
import panel_depth        # noqa: E402
import pysam              # noqa: E402

DONE = [0, 0]


def check(name, ok, detail=""):
    DONE[0 if ok else 1] += 1
    if not ok:
        print(f"  FAILED: {name}  {str(detail)[:400]}")


REFS = [("chr1", 400000), ("chr2", 300000), ("chrX", 200000)]


def alignment(path, seed, n=1500):
    rng = random.Random(seed)
    head = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": size} for c, size in REFS]}
    reads = []
    for k in range(n):
        tid = rng.randrange(len(REFS))
        cigar = [(4, rng.randrange(1, 60))] if rng.random() < .4 else []
        for _ in range(rng.randrange(1, 9)):
            cigar += [(rng.choice([0, 0, 7, 8]), rng.randrange(1, 900)), (rng.choice([1, 2, 2, 3]), rng.choice([1, 2, 7, 1500, 4000]))]
        cigar.append((0, rng.randrange(1, 400)))
        a = pysam.AlignedSegment()
        a.query_name, a.reference_id, a.cigartuples = f"r{k}", tid, cigar
        span = sum(size for op, size in cigar if op in (0, 2, 3, 7, 8))
        a.reference_start = rng.randrange(0, REFS[tid][1] - span)
        a.query_sequence = "A" * sum(size for op, size in cigar if op in (0, 1, 4, 7, 8))
        a.mapping_quality = rng.choice([0, 19, 20, 21, 60, 60, 60])
        a.flag = rng.choice([0, 16, 0, 16, 2048, 2064, 256])
        reads.append(a)
    reads.sort(key=lambda a: (a.reference_id, a.reference_start))
    with pysam.AlignmentFile(str(path), "wb", header=head) as out:
        for a in reads:
            out.write(a)
    pysam.index(str(path))


PANEL = [("chr1", 1000, 61500, "GENE_A"), ("chr1", 61500, 61900, "SHORT"), ("chr1", 61900, 90000, "NEXT"), ("chr1", 80000, 99000, "OVERLAP"),
         ("chr1", 390000, 401000, "END"), ("chr2", 0, 120000, "GENE_B"), ("chr2", 150000, 150001, "ONE"), ("chrX", 5000, 95000, "GENE_X"), ("chr9", 100, 9000, "ABSENT")]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        bed = tmp / "panel.bed"
        bed.write_text("track name=made_up\n# a remark\n" + "".join(f"{c}\t{s}\t{e}\t{n}\n" for c, s, e, n in PANEL))
        for n in range(3):
            alignment(tmp / f"m{n}.bam", n)

        def run(*args, script="panel_depth.py"):
            return subprocess.run([sys.executable, str(REPO / "bin" / script), *map(str, args)], capture_output=True, text=True)

        # 1 ---- against the count of the gene-level step
        check("1 the panel is read as the gene-level step reads it", panel_depth.panel_regions(bed) == call_gene_cnv.load_panel(bed) == PANEL)
        for size in (1000, 700):
            bins = tmp / f"bins{size}.tsv"
            check(f"1 {size}: bins written", run("bins", "--panel-bed", bed, "--binsize", size, "--out", bins).returncode == 0)
            for n in range(3):
                out = tmp / f"m{n}.{size}.tsv.gz"
                done = run("count", "--bam", tmp / f"m{n}.bam", "--bins", bins, "--min-mapq", 20, "--out", out, "--threads", 1 + n)
                check(f"1 {size}, alignment {n}: counted", done.returncode == 0, done.stderr)
                got = panel_depth.read_depth(out, {"panel_sha256": panel_depth.sha256_of(bed), "binsize": size, "min_mapq": 20})
                want = call_gene_cnv.sample_bins(tmp / f"m{n}.bam", PANEL, size, 20)
                check(f"1 {size}, alignment {n}: every depth to the last digit, in the same order", list(got["bins"].items()) == list(want["bins"].items()))
                check(f"1 {size}, alignment {n}: the region of every bin", got["region"] == want["region"] and sum(v > 0 for v in got["bins"].values()) > 100)
                check(f"1 {size}, alignment {n}: a contig the alignment does not have gives no bin", not [k for k in got["bins"] if k[0] == "chr9"])
        again = tmp / "again.tsv.gz"
        run("count", "--bam", tmp / "m0.bam", "--bins", tmp / "bins1000.tsv", "--min-mapq", 20, "--out", again)
        check("1 the same count twice gives the same file", again.read_bytes() == (tmp / "m0.1000.tsv.gz").read_bytes())
        text = gzip.open(again, "rt").read()
        check("1 the file names no alignment and no path", "m0" not in text and str(tmp) not in text)

        # 2 ---- bins that are not of one width, with gaps between them
        rng = random.Random(7)
        rows, at = [], 0
        while at < 100000:
            at += rng.choice([0, 0, 1, 350])
            wide = rng.choice([1, 13, 267, 5000])
            rows.append(("chr2", at, at + wide, f"b{len(rows)}"))
            at += wide
        base = [0] * 110000
        with pysam.AlignmentFile(str(tmp / "m1.bam")) as bam:
            for a in bam.fetch("chr2", 0, 110000):
                if not a.is_secondary and a.mapping_quality >= 20:
                    for lo, hi in a.get_blocks():
                        for x in range(lo, min(hi, 110000)):
                            base[x] += 1
        got = panel_depth.count(tmp / "m1.bam", rows, 20)
        check("2 bins of any width hold the bases counted one by one", [r[4] for r in got] == [sum(base[r[1]:r[2]]) for r in rows] and sum(r[4] for r in got) > 10000)

        # 3 ---- the head
        head = panel_depth.read_table(again, panel_depth.DEPTH_COLUMNS)[0]
        right = {"panel_sha256": panel_depth.sha256_of(bed), "binsize": 1000, "min_mapq": 20}
        check("3 the head says what the table rests on", head == {k: str(v) for k, v in right.items()}, head)
        for key, other in (("panel_sha256", "0" * 64), ("binsize", 500), ("min_mapq", 0)):
            try:
                panel_depth.read_depth(again, {**right, key: other})
                check(f"3 another {key} stops the reader", False)
            except panel_depth.DepthError as exc:
                check(f"3 another {key} stops the reader", key in str(exc))
        bare = tmp / "bare.tsv"
        bare.write_text("chrom\tstart\tend\tregion\nchr1\t0\t10\tA\n")
        check("3 bins that do not say what they rest on are not counted", run("count", "--bam", tmp / "m0.bam", "--bins", bare, "--min-mapq", 20, "--out", tmp / "x").returncode == 1)
        bare.write_text("#panel_sha256=a\n#binsize=10\nchrom\tstart\tend\tregion\nchr1\t10\t10\tA\n")
        check("3 an empty bin stops the count", run("count", "--bam", tmp / "m0.bam", "--bins", bare, "--min-mapq", 20, "--out", tmp / "x").returncode == 1)

        # 4 ---- the gene-level step
        def genes(folder, *how):
            (tmp / folder).mkdir()
            return run("--panel-bed", bed, "--sample", "MADE_UP", "--out-prefix", tmp / folder / "MADE_UP", "--plot-genes", "none", *extra, *how, script="call_gene_cnv.py")
        files = [tmp / f"m{n}.1000.tsv.gz" for n in range(3)]
        for name, extra in (("without a rules table", []), ("with one", ["--rules-table", REPO / "assets" / "gene_cnv_rules.tsv"])):
            tag = name.split()[0]
            a = genes(f"a{tag}", "--bam", tmp / "m0.bam", "--reference-bam", tmp / "m1.bam", "--reference-bam", tmp / "m2.bam")
            b = genes(f"b{tag}", "--depth", files[0], "--reference-depth", files[1], "--reference-depth", files[2])
            old, new = ({p.name: p.read_bytes() for p in (tmp / f"{x}{tag}").iterdir()} for x in "ab")
            check(f"4 {name}: the step runs both ways", a.returncode == b.returncode == 0, a.stderr[-300:] + b.stderr[-300:])
            check(f"4 {name}: the same files, byte for byte", old == new and len(old) >= 3, [k for k in old if old[k] != new.get(k)])
        extra = []
        check("4 the two are not mixed", genes("mixed", "--depth", files[0], "--reference-bam", tmp / "m1.bam").returncode == 2)
        other = genes("other", "--depth", files[0], "--reference-depth", tmp / "m1.700.tsv.gz")
        check("4 a reference counted over other bins stops the step", other.returncode == 1 and "binsize" in other.stderr and not list((tmp / "other").iterdir()), other.stderr[-300:])
        other = genes("own", "--depth", files[0], "--min-mapq", 10)
        check("4 so does the sample's own at another mapping quality", other.returncode == 1 and "min_mapq" in other.stderr, other.stderr[-300:])

    # 5 ---- the pipeline
    module = (REPO / "modules" / "local" / "gene_cnv.nf").read_text()
    flow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
    counting = (REPO / "modules" / "local" / "panel_depth.nf").read_text()
    check("5 GENE_CNV is handed no alignment", "path(bam)" not in module and "--bam" not in module and "--depth" in module)
    check("5 the count takes its bins from the file of PANEL_BINS", "--bins     ${bins}" in counting and "combine(PANEL_BINS.out.bins" in flow and flow.count("PANEL_DEPTH(") == 1)
    check("5 the bins are counted at the bin size and the mapping quality GENE_CNV reads them at",
          all(f"params.{key}" in counting and f"params.{key}" in module for key in ("gene_cnv_binsize", "gene_cnv_min_mapq")))
    print(f"test_panel_depth: {DONE[0]} passed, {DONE[1]} failed")
    return 1 if DONE[1] else 0


if __name__ == "__main__":
    sys.exit(main())
