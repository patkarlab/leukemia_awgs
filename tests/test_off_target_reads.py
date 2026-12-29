#!/usr/bin/env python3
"""
test_off_target_reads.py

bin/off_target_reads.py on made-up alignments of made-up reads: one target of 1,000
bases on a made-up chromosome of the first reference, and the same reads on a second.

  1. a read is left out when an alignment lies inside a target, or within the distance of
     it, on either side: 9,999 and 10,000 bases away are left out, 10,001 is kept
  2. every alignment counts: a read whose primary lies far away and whose supplementary or
     secondary one lies near a target is left out, with all its records
  3. a read without an alignment on GRCh38 is kept and counted
  4. what remains is as it was: records, order, flags and tags, the methylation ones too
  5. the reads and bases kept and left out, the depth that remains, and the statement
  6. the distance is that of the rules table
  7. two alignments that are not of the same reads, a region of no sequence, a rules table
     without the distance, and nothing left stop the step
  8. the rules table of the repository holds the distance the laboratory gave
  9. no name of a read is printed or written to the table

Usage: python3 tests/test_off_target_reads.py
"""
import csv
import subprocess
import sys
import tempfile
from array import array
from pathlib import Path

import pysam

REPO = Path(__file__).resolve().parent.parent
SCRIPT, RULES = REPO / "bin" / "off_target_reads.py", REPO / "assets" / "multiome_input_rules.tsv"
PASSES, FAILURES = 0, []
START, END, LENGTH = 50_000, 51_000, 500       # the target, half-open; the bases of a read
CHROMS = [("chr1", 200_000), ("chr2", 100_000), ("chrX", 50_000)]


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {detail}")


# name: [(chromosome, start, flag)] on the first reference; the distance between the
# nearest bases of a read that ends at e (half-open) and a target that starts at s is s - e + 1
def before(distance):
    return START - distance + 1 - LENGTH


def after(distance):
    return END - 1 + distance


READS = {
    "inside": [("chr1", 50_200, 0)],
    "across": [("chr1", 49_800, 16)],
    "before_9999": [("chr1", before(9_999), 0)], "before_10000": [("chr1", before(10_000), 0)], "before_10001": [("chr1", before(10_001), 0)],
    "after_9999": [("chr1", after(9_999), 0)], "after_10000": [("chr1", after(10_000), 0)], "after_10001": [("chr1", after(10_001), 16)],
    "supplementary_near": [("chr2", 20_000, 0), ("chr1", 45_000, 2048)],
    "secondary_near": [("chr2", 30_000, 0), ("chr1", 45_500, 256)],
    "supplementary_far": [("chr2", 40_000, 0), ("chr1", 150_000, 2064)],
    "unaligned": [(None, -1, 4)],
    "far": [("chrX", 10_000, 0)],
}
LEFT_OUT = {"inside", "across", "before_9999", "before_10000", "after_9999", "after_10000", "supplementary_near", "secondary_near"}


def write_bam(path, reads, sort=True):
    raw = path.with_suffix(".raw.bam")
    names = [c for c, _n in CHROMS]
    with pysam.AlignmentFile(str(raw), "wb", header={"HD": {"VN": "1.6"}, "SQ": [{"SN": c, "LN": n} for c, n in CHROMS]}) as out:
        for name, placed in reads.items():
            for chrom, start, flag in placed:
                r = pysam.AlignedSegment(out.header)
                r.query_name, r.flag = name, flag
                r.query_sequence = "ACGC" * (LENGTH // 4)
                r.query_qualities = pysam.qualitystring_to_array("5" * LENGTH)
                if chrom:
                    r.reference_id, r.reference_start, r.mapping_quality, r.cigartuples = names.index(chrom), start, 60, [(0, LENGTH)]
                r.set_tag("MM", "C+m?,0,1;")
                r.set_tag("ML", array("B", [200, 13]))
                r.set_tag("MN", LENGTH)
                out.write(r)
    pysam.sort("-o", str(path), str(raw))
    pysam.index(str(path))
    raw.unlink()
    return path


def records(path):
    with pysam.AlignmentFile(str(path)) as given:
        return [r.to_string() for r in given.fetch(until_eof=True)]


def main():
    with tempfile.TemporaryDirectory(prefix="off_target_") as folder:
        tmp = Path(folder)
        first = write_bam(tmp / "first.bam", READS)
        # the same reads elsewhere on the second reference: the place there decides nothing
        second_reads = {n: [("chr2", 1_000 + 700 * i, 0)] + [("chr1", 100_000 + 700 * i, 2048)] * (len(p) - 1) for i, (n, p) in enumerate(READS.items())}
        second_reads["unaligned"] = [("chr2", 90_000, 16)]
        second = write_bam(tmp / "second.bam", second_reads)
        (tmp / "targets.bed").write_text(f"chr1\t{START}\t{END}\tT\n")

        def run(tag, bam=second, bed="targets.bed", rules=RULES):
            done = subprocess.run([sys.executable, str(SCRIPT), "--sample", "S", "--targets-bam", str(first), "--bed", str(tmp / bed), "--bam", str(bam),
                                   "--rules", str(rules), "--out", str(tmp / f"{tag}.bam"), "--table", str(tmp / f"{tag}.tsv")], capture_output=True, text=True, cwd=tmp)
            rows = list(csv.DictReader(open(tmp / f"{tag}.tsv"), delimiter="\t")) if done.returncode == 0 else []
            return done, rows[0] if rows else {}
        done, row = run("one")
        check("the step runs", done.returncode == 0, done.stderr[-600:])
        if done.returncode == 0:
            was, now = records(second), records(tmp / "one.bam")
            kept = {r.split("\t")[0] for r in now}
            for name in ("inside", "across", "before_9999", "before_10000", "after_9999", "after_10000"):
                check(f"1 {name}: left out", name not in kept)
            for name in ("before_10001", "after_10001", "far"):
                check(f"1 {name}: kept", name in kept)
            for name in ("supplementary_near", "secondary_near"):
                check(f"2 {name}: left out with every record", name not in kept)
            check("2 supplementary_far: kept with both records", sum(r.startswith("supplementary_far\t") for r in now) == 2)
            check("3 a read without an alignment on GRCh38 is kept and counted", "unaligned" in kept and row["no_hg38_alignment"] == "1", row)
            check("4 what remains is as it was, in its order, with its tags", now == [r for r in was if r.split("\t")[0] not in LEFT_OUT] and all("MM:Z:C+m?,0,1;" in r and "ML:B:C,200,13" in r for r in now))
            check("4 with an index", (tmp / "one.bam.bai").is_file())
            n = len(READS)
            check("5 the reads", (row["reads_all"], row["reads_kept"], row["reads_left_out"]) == (str(n), str(n - len(LEFT_OUT)), str(len(LEFT_OUT))), row)
            check("5 the bases, each read once", (row["bases_all"], row["bases_kept"], row["bases_left_out"]) == tuple(str(LENGTH * x) for x in (n, n - len(LEFT_OUT), len(LEFT_OUT))), row)
            away, size = 21_000 - 2 + 2, 300_000
            on_all, on_kept = LENGTH * sum(len(p) for p in second_reads.values()), LENGTH * sum(len(p) for x, p in second_reads.items() if x not in LEFT_OUT)
            check("5 the depth on the autosomes, and the one that remains outside the targets", (row["depth_all"], row["depth_kept"]) == (f"{on_all / size:.2f}", f"{on_kept / (size - away):.2f}"), row)
            check("5 the statement names the input", row["input"] == "reads outside the targets" and "within 10,000 bases" in row["statement"] and "no thinning" in row["statement"] and row["statement"].endswith(f"depth outside the targets {row['depth_kept']}x"), row)
            check("9 no name of a read is printed or written", not any(x in done.stdout + done.stderr + (tmp / "one.tsv").read_text() for x in READS if x not in ("inside", "far", "across")), done.stderr)
        # 6
        (tmp / "near.tsv").write_text("key\tvalue\tnote\ntarget_distance_bp\t9998\tmade up\n")
        done, row = run("near", rules=tmp / "near.tsv")
        kept = {r.split("\t")[0] for r in records(tmp / "near.bam")} if done.returncode == 0 else set()
        check("6 the distance is that of the rules table", {"before_9999", "after_9999"} <= kept and "inside" not in kept and row["target_distance_bp"] == "9998", (done.stderr[-300:], kept))
        # 7
        lacking = write_bam(tmp / "lacking.bam", {k: v for k, v in second_reads.items() if k != "inside"})
        (tmp / "none.bed").write_text("chr99\t1\t5\tT\n")
        (tmp / "all.bed").write_text("".join(f"{c}\t0\t{n}\tT\n" for c, n in CHROMS))
        (tmp / "empty.tsv").write_text("key\tvalue\tnote\n")
        only = write_bam(tmp / "only.bam", {k: v for k, v in second_reads.items() if k != "unaligned"})
        for what, words, more in (("two alignments of different reads", "not of the same reads", dict(bam=lacking)), ("a region of no sequence", "chr99", dict(bed="none.bed")),
                                  ("a rules table without the distance", "no row target_distance_bp", dict(rules=tmp / "empty.tsv")), ("nothing left", "no read is left", dict(bed="all.bed", bam=only))):
            done, _row = run("stop", **more)
            check(f"7 {what} stops the step, with the reason", done.returncode == 1 and words in done.stderr and not (tmp / "stop.tsv").exists(), done.stderr[-300:])
        # 8
        held = {r.split("\t")[0]: r.split("\t")[1] for r in RULES.read_text().splitlines() if not r.startswith("#")}
        check("8 the distance of the repository", held.get("target_distance_bp") == "10000", held)
    print(f"test_off_target_reads: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
