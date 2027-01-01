#!/usr/bin/env python3
"""
test_copy_number_normals.py

Copy number read against the normals of a panel, on made-up regions, reads and counts:

  1  the rules: every rule a script wants is there; one missing, or twice, stops
  2  the bins: an exon has its own, the ends of a region are left out, an exon there stays and says so, no
     background bin within the zone of a region or on a stretch that is left out
  3  the counts: no depth in a deletion inside a read; a molecule counts at an exon from half of it on, and once
  4  the normals: the sample itself is left out, other counts than the table names stop, other bins stop,
     X and Y only from the wanted number of normals of the sex on
  5  CNVkit: what it is given, without the correction for the edges of capture probes, and never X or Y unread
  6  ExomeDepth: the pooled molecules of the normals; a call over two regions is a row for each
  7  the copies: a molecule is given to a copy by its sites, cut at a deletion, and the two copies of an interval
  8  the verdict: each vote, each tier, a reading that fails its check abstains, two copies alike beside weak and beside
     strong depth, a place that was not read, the whole gene beside a piece of it
  9  the arms: a loss, a gain and two of one copy are told apart, one region alone is not the arm
 10  the limits from the normals
 11  the changes made by hand: what a loss and a gain do to the molecules

  python3 tests/test_copy_number_normals.py        needs numpy and pysam; not CNVkit and not R
"""

import math
import os
import random
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "bin"), str(REPO / "tools")]
import cnv_arms  # noqa: E402
import cnv_count  # noqa: E402
import cnv_exome_depth  # noqa: E402
import cnv_normals  # noqa: E402
import cnv_parents  # noqa: E402
import cnv_pool  # noqa: E402
import cnv_verdict  # noqa: E402
import derive_cnv_bins  # noqa: E402
import derive_cnv_limits  # noqa: E402
import measure_cnv_changes  # noqa: E402
import numpy as np  # noqa: E402
import pysam  # noqa: E402

RULES = REPO / "assets" / "cnv_normal_rules.tsv"
SCRIPTS = (cnv_arms, cnv_count, cnv_exome_depth, cnv_parents, cnv_pool, cnv_verdict, derive_cnv_bins, derive_cnv_limits)
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:700]}")


def stops(function, *args):
    try:
        function(*args)
    except cnv_normals.CnvError as exc:
        return str(exc)
    return ""


def rules_table(tmp):
    wanted = {r for s in SCRIPTS for r in s.RULES}
    rules = cnv_normals.read_rules(RULES, wanted)
    check("1 every rule a script wants is in the table", wanted <= set(rules))
    check("1 and every row of the table is wanted by a script", set(rules) <= wanted, set(rules) - wanted)
    text = RULES.read_text()
    (tmp / "r.tsv").write_text(text.replace("copies_z\t", "copies_zz\t"))
    check("1 a rule that is not there stops", "copies_z" in stops(cnv_normals.read_rules, tmp / "r.tsv", wanted))
    (tmp / "r.tsv").write_text(text + text.splitlines()[-1] + "\n")
    check("1 a rule that stands there twice stops", "twice" in stops(cnv_normals.read_rules, tmp / "r.tsv", wanted))
    return rules


def bins_of_a_region(rules):
    region = [("chrQ", 100000, 160000, "R1")]
    genes = [("chrQ", 101000, 150000, "GENEP")]
    exons = {"GENEP": [("chrQ", 101000, 101100, 1), ("chrQ", 130000, 130500, 2)]}
    bins, units = derive_cnv_bins.target_bins(region, genes, exons, rules)
    own = [b for b in bins if b[4] == "exon"]
    check("2 each exon has a bin, a short one is widened, and one at the edge says so", [(b[1], b[2], b[5]) for b in own] == [(100950, 101150, "edge"), (130000, 130500, "")], own)
    between = [b for b in bins if b[4] == "between"]
    check("2 the ends of the region are left out", min(b[1] for b in between) == 110000 and max(b[2] for b in between) == 150000)
    check("2 no bin is longer than the rule and none covers another", all(b[2] - b[1] <= rules["target_bin_bp"] for b in between)
          and all(a[2] <= b[1] for a, b in zip(sorted(bins, key=lambda x: x[1]), sorted(bins, key=lambda x: x[1])[1:])))
    check("2 the exons name their gene and region", units == [("GENEP", 1, "chrQ", 101000, 101100, "R1"), ("GENEP", 2, "chrQ", 130000, 130500, "R1")])
    back = derive_cnv_bins.background_bins("chrQ", 1000000, region, [(500000, 600000)], rules)
    zone = rules["background_zone_bp"]
    check("2 the background keeps away from the region and from what is left out",
          back and all((b[2] <= 100000 - zone or b[1] >= 160000 + zone) and (b[2] <= 500000 or b[1] >= 600000) for b in back))
    check("2 runs of N are found", derive_cnv_bins.masked_runs("A" * 50 + "N" * 1200 + "C" * 20 + "N" * 10) == [(50, 1250)])


def counts(tmp, rules):
    head = pysam.AlignmentHeader.from_dict({"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": "chrQ", "LN": 50000}]})
    reads = [("whole", 1000, "2000M", 60, 0), ("gap", 1000, "500M1000D500M", 60, 0), ("low", 1000, "2000M", 3, 0), ("in_part", 1000, "640M", 60, 0),
             ("split", 1000, "560M1440H", 60, 0), ("split", 1560, "560H200M1240H", 60, 2048)]
    with pysam.AlignmentFile(tmp / "a.bam", "wb", header=head) as out:
        for name, start, cigar, quality, flag in sorted(reads, key=lambda r: r[1]):
            r = pysam.AlignedSegment(head)
            r.query_name, r.reference_id, r.reference_start, r.cigarstring, r.mapping_quality, r.flag = name, 0, start, cigar, quality, flag
            r.query_sequence = "A" * r.infer_query_length()
            out.write(r)
    pysam.index(str(tmp / "a.bam"))
    cnv_normals.write_table(tmp / "bins.tsv.gz", {"x": 1}, cnv_normals.BIN_COLUMNS,
                            [("chrQ", 1000, 1500, "R1", "between", "", 0.5, 0, 0), ("chrQ", 1500, 1800, "R1", "exon", "", 0.5, 0, 0), ("chrQ", 9000, 9500, "R1", "exon", "", 0.5, 0, 0)])
    cnv_count.main(["--bam", str(tmp / "a.bam"), "--bins", str(tmp / "bins.tsv.gz"), "--rules", str(RULES), "--threads", "1", "--out", str(tmp / "c.tsv.gz")])
    got_head, _c, rows = cnv_normals.read_table(tmp / "c.tsv.gz")
    check("3 the counts name their bins and nothing of the sample", got_head == {cnv_normals.KEY: cnv_normals.content_sha256(tmp / "bins.tsv.gz"), **{k: str(rules[k]) for k in cnv_count.RULES}}, got_head)
    # exon 1500 to 1800: whole 300; gap: nothing; in_part 140; split 60 and 200 of the second alignment
    check("3 a deletion inside a read has no depth", rows[1][3] == str(300 + 140 + 60 + 200), rows[1])
    check("3 the reads of low mapping quality stand apart", int(rows[1][4]) - int(rows[1][3]) == 300, rows[1])
    check("3 a molecule counts from half of the exon on, over both its alignments, and once", rows[1][5] == "2", rows[1])
    check("3 only an exon has molecules, and none is none", rows[0][5] == "." and rows[2][3] == "0" and rows[2][5] == "0")


def the_normals(tmp, rules):
    bins = [("chrQ", 0, 1000, "R1", "exon", "", 0.5, 0, 0), ("chrQ", 5000, 105000, "background", "background", "", 0.4, 0, 0.5), ("chrX", 0, 1000, "R2", "exon", "", 0.5, 0, 0)]
    cnv_normals.write_table(tmp / "bins.tsv.gz", {}, cnv_normals.BIN_COLUMNS, bins)
    key = cnv_normals.content_sha256(tmp / "bins.tsv.gz")

    def table(name, k, scale):
        cnv_normals.write_table(tmp / name, {cnv_normals.KEY: k}, cnv_count.COLUMNS, [("chrQ", 0, 1000, 50000 * scale, 50000 * scale, 40 * scale), ("chrQ", 5000, 105000, 600000 * scale, 600000 * scale, "."),
                                                                                   ("chrX", 0, 1000, 40000 * scale, 40000 * scale, 30 * scale)])
        return cnv_normals.content_sha256(tmp / name)
    rows = [(i, sex, f"n{i}.tsv.gz", table(f"n{i}.tsv.gz", key, i)) for i, sex in ((1, "female"), (2, "female"), (3, "male"))]
    cnv_normals.write_table(tmp / "normals.tsv", {}, cnv_pool.NORMAL_COLUMNS, rows)
    table("copy_of_1.tsv.gz", key, 1)
    got = cnv_pool.normals_of(tmp / "normals.tsv", tmp / "copy_of_1.tsv.gz", rules, "female")
    check("4 a normal is read against the others, whatever its file is called", [g[0] for g in got] == ["2", "3"], got)
    cnv_normals.write_table(tmp / "wrong.tsv", {}, cnv_pool.NORMAL_COLUMNS, [(*rows[0][:3], "0" * 64)])
    check("4 other counts than the table names stop", "not the ones" in stops(cnv_pool.normals_of, tmp / "wrong.tsv", None, rules, "female"))
    cnv_normals.write_table(tmp / "sex.tsv", {}, cnv_pool.NORMAL_COLUMNS, [(1, "unknown", *rows[0][2:])])
    check("4 a normal without a sex stops", "female or male" in stops(cnv_pool.normals_of, tmp / "sex.tsv", None, rules, "female"))
    check("4 two files on other bins stop", "different bins" in stops(cnv_normals.same_bins, {"a": {cnv_normals.KEY: "1" * 64}, "b": {cnv_normals.KEY: "2" * 64}}))
    check("4 a file that names no bins stops", "different bins" in stops(cnv_normals.same_bins, {"a": {}, "b": {}}))

    # a cnvkit.py that writes down what it was given
    fake = tmp / "fake"
    fake.mkdir()
    (fake / "cnvkit.py").write_text(f"""#!{sys.executable}
import sys
a = sys.argv[1:]
open({str(tmp / 'said')!r}, "a").write(" ".join(a) + "\\n")
out = a[a.index("-o") + 1]
if a[0] == "reference":
    seen = [l for f in a[1:a.index("-f")] for l in open(f).read().splitlines()[1:]]
    open(out, "w").write("chromosome\\tstart\\tend\\tgene\\tlog2\\n" + "".join(sorted({{"\\t".join(l.split("\\t")[:4]) + "\\t0\\n" for l in seen}})))
else:
    open(out, "w").write(open(a[1]).read())
""")
    os.chmod(fake / "cnvkit.py", 0o755)
    before = os.environ["PATH"]
    os.environ["PATH"] = f"{fake}:{before}"
    try:
        for sex, expected in (("female", "read"), ("male", "not assessed")):
            (tmp / "said").write_text("")
            table("sample.tsv.gz", key, 5)
            cnv_pool.main(["--sample", "made", "--counts", str(tmp / "sample.tsv.gz"), "--sex", sex, "--bins", str(tmp / "bins.tsv.gz"), "--normals", str(tmp / "normals.tsv"), "--reference", "none.fa",
                           "--rules", str(RULES), "--threads", "1", "--out-prefix", str(tmp / f"p_{sex}")])
            _h, c, r = cnv_normals.read_table(tmp / f"p_{sex}.pool.tsv")
            check(f"5 {sex}: X and Y are {expected}", dict(zip(c, r[0]))["x_y"] == expected, r)
            said = (tmp / "said").read_text().splitlines()
            check(f"5 {sex}: no correction for the edges of probes", all("--no-edge" in s for s in said if s.startswith(("reference", "fix"))) and len(said) == (4 if sex == "female" else 3), said)
            bins_read = (tmp / f"p_{sex}.cnr").read_text()
            check(f"5 {sex}: a sample's bins of X are given only where they are read", ("chrX" in bins_read) == (expected == "read") and ("chrX" in (tmp / f"p_{sex}.pool.cnn").read_text()) == (expected == "read"))
        cnv_normals.write_table(tmp / "sample.tsv.gz", {cnv_normals.KEY: "3" * 64}, cnv_count.COLUMNS, [(*b[:3], 1, 1, 1) for b in bins])
        try:
            cnv_pool.main(["--sample", "made", "--counts", str(tmp / "sample.tsv.gz"), "--sex", "female", "--bins", str(tmp / "bins.tsv.gz"), "--normals", str(tmp / "normals.tsv"), "--reference", "none.fa",
                           "--rules", str(RULES), "--out-prefix", str(tmp / "p_other")])
            other = ""
        except cnv_normals.CnvError as exc:
            other = str(exc)
        check("5 a sample counted on other bins stops", "other bins" in other)
    finally:
        os.environ["PATH"] = before
    table("sample.tsv.gz", key, 5)
    sample = cnv_normals.read_table(tmp / "sample.tsv.gz")[2]
    normals = [(s, cnv_normals.read_table(tmp / f)[2]) for _n, s, f, _k in rows]
    given, unread = cnv_exome_depth.rows_for([tuple(map(str, b)) for b in bins], sample, normals, "female", rules)
    check("6 the molecules of all normals are pooled, those of X of the sex alone, brought to the size of the whole pool", [(g[0], g[4], g[5]) for g in given] == [("chrQ", 200, 240), ("chrX", 150, 180)] and unread == 0, given)
    given, _u = cnv_exome_depth.rows_for([tuple(map(str, b)) for b in bins], sample, normals, "male", rules)
    check("6 with one normal of the sex X is not read", [g[0] for g in given] == ["chrQ"], given)
    r = fake / "Rscript"
    r.write_text(f"""#!{sys.executable}
import sys
out = sys.argv[4]
open(out + ".calls.tsv", "w").write("first\\tlast\\ttype\\tbf\\texpected\\tobserved\\tratio\\n1\\t3\\tdeletion\\t20\\t100\\t50\\t0.5\\n")
open(out + ".fit.tsv", "w").write("exons\\tcorrelation\\tphi\\texpected_share\\n3\\t0.9\\t0.001\\t0.3\\n")
""")
    os.chmod(r, 0o755)
    work = tmp / "work"
    work.mkdir()
    calls, fit = cnv_exome_depth.call([("chrQ", 0, 9, "R1", 5, 9), ("chrQ", 20, 29, "R1", 5, 9), ("chrQ", 90, 99, "R2", 5, 9)], rules, "x", work, str(r))
    check("6 a call over two regions is a row for each", [(c[1], c[2], c[3], c[4], c[5]) for c in calls] == [(0, 29, "R1", 2, "loss"), (90, 99, "R2", 1, "loss")] and fit["phi"] == "0.001", calls)


def copies(rules):
    sites = [(100, "A", "G", 1, 7), (200, "C", "T", 2, 7), (300, "C", "T", 2, 7), (400, "A", "G", 1, 9)]
    share = rules["parent_site_share_pct"]
    check("7 a molecule is of the copy its sites say", cnv_parents.copy_of([(0, 1), (1, 1), (2, 1)], sites, share) == (7, 1))
    check("7 sites that disagree give no copy", cnv_parents.copy_of([(0, 1), (1, 1), (2, 2)], sites, share) is None)
    rows = [(0, 1000, 1, "7", "1"), (0, 1000, 2, "7", "1"), (0, 1000, 3, "7", "2"), (0, 1000, 4, ".", "."), (900, 2000, 5, "7", "2")]
    big, small, z, part, n = cnv_parents.balance(rows, 0, 900)
    check("7 the two copies of an interval by hand", (big, small, n) == (1800, 900, 4) and abs(part - 0.75) < 1e-9 and abs(z - 900 / (3 * 900 ** 2) ** 0.5) < 1e-9, (big, small, z, part, n))
    check("7 an interval without a molecule of a copy has no z", cnv_parents.balance(rows[3:4], 0, 900)[2] is None)

    class Read:
        def __init__(self, name, start, cigar, quality=60):
            self.query_name, self.reference_start, self.cigartuples, self.mapping_quality, self.is_unmapped, self.is_secondary = name, start, cigar, quality, False, False

    class Bam:
        def fetch(self, *_):
            return [Read("a", 100, [(0, 500), (2, 49), (0, 100), (2, 50), (0, 300)]), Read("b", 100, [(0, 500)], 5)]
    check("7 an alignment is cut at a long deletion and not at a short one", cnv_parents.pieces(Bam(), "chrQ", 0, 5000, 20, rules["parent_gap_bp"]) == [("a", 100, 749), ("a", 799, 1099)])


LIMITS = {"spread_base": 0.22, "spread_length_bp": 8400.0, "bin_step_spread": 0.1, "target_shift": 0.0, "bayes_factor": 12.0,
          **{f"z_{d}|{c}": 3.5 for d in ("loss", "gain") for c in cnv_verdict.CLASSES}}
BINS = [("chrQ", s, s + 2000, "R1", "between", "", 0.5, 0, 0) for s in range(100000, 200000, 2000)]
EXONS = [("GENEP", i, "chrQ", 110000 + 10000 * i, 110400 + 10000 * i, "R1") for i in range(1, 7)]


def a_sample(rules, changes=(), molecules=(), junctions=(), exome=(), fit=None, copies_read=True, noise=0.02, chrom="chrQ", without=False, one_copy=(), marked=None):
    """A sample over one region: changes [(start, end, log2)], molecules [(start, end, copy, n)]."""
    pick = random.Random(3)
    cnr = []
    for _c, start, end, *_r in BINS:
        level = next((v for a, b, v in changes if start >= a and end <= b), 0.0)
        cnr.append((chrom, start, end, "R1", level + pick.uniform(-noise, noise)))
    cnr += [(chrom, 1000000 + 100000 * i, 1100000 + 100000 * i, "Antitarget", 0.0) for i in range(20)]
    pieces = {"R1": [(a, b, f"{copy}{a}{i}", "7", copy) for a, b, copy, n in molecules for i in range(n)]} if copies_read else None
    segments = [(chrom, a, b, v) for a, b, v in changes]
    return cnv_verdict.Sample([(chrom, *b[1:]) for b in BINS], [(g, n, chrom, s, e, r) for g, n, _c, s, e, r in EXONS], [] if without else cnr, segments, list(exome),
                              fit or {"phi": "0.0005"}, pieces, [(i, chrom, a, b, k, m) for i, a, b, k, m in junctions], rules, LIMITS, one_copy, marked)


def verdict(rules):
    def whole(**more):
        return next(r for r in a_sample(rules, **more).rows() if "gene" in r["proposed_by"])
    both = [(100000, 200000, "1", 25), (100000, 200000, "2", 25)]
    x = whole(molecules=both)
    check("8 a sample without a change: no vote, not in the view, and the gene stands there", (x["tier"], x["view"], x["votes"], x["exons"]) == ("none", "no", "none", "all"), x)
    lost = [(118000, 172000, -1.0)]
    one_copy = [(100000, 200000, "1", 5), (100000, 118000, "1", 20), (172000, 200000, "1", 20), (100000, 200000, "2", 25)]
    x = whole(changes=lost, molecules=one_copy)
    check("8 depth and the copies: tier 1", (x["tier"], x["direction"], x["votes"], x["view"]) == ("1", "loss", "depth+copies", "yes"), x)
    x = whole(changes=lost, copies_read=False)
    check("8 strong depth alone: tier 2, the copies abstain", (x["tier"], x["copies_vote"]) == ("2", "abstains"), x)
    weak = [(118000, 172000, -0.40)]
    x = whole(changes=weak, copies_read=False)
    check("8 depth just over its limit alone: tier 3, not in the view", (x["tier"], x["view"]) == ("3", "no"), x)
    x = whole(changes=weak, molecules=[(100000, 200000, "1", 60), (100000, 200000, "2", 60)])
    check("8 weak depth with the copies alike: for review", (x["tier"], x["against"]) == ("review", "copies"), x)
    x = whole(changes=lost, molecules=[(100000, 200000, "1", 60), (100000, 200000, "2", 60)])
    check("8 strong depth with the copies alike: both copies, and no vote against", (x["tier"], x["copies_vote"], x["against"]) == ("2", "both copies", "none"), x)
    x = whole(changes=weak, molecules=both, junctions=[("J1", 118000, 172000, "loss", 4)], copies_read=False)
    check("8 depth and a junction at both edges: tier 1", (x["tier"], x["junction_id"], x["votes"]) == ("1", "J1", "depth+junction"), x)
    x = whole(molecules=[(100000, 200000, "1", 60), (100000, 200000, "2", 20)])
    check("8 the copies alone name no change", (x["tier"], x["view"]) == ("copies only", "no"), x)
    x = whole(changes=lost, molecules=one_copy, noise=1.0)
    check("8 a sample whose bins scatter: the depth abstains", x["depth_vote"] == "abstains", x)
    call = [("R1", 118000, 172000, "loss", 30.0, 0.5)]
    check("8 ExomeDepth is off: no vote and no piece of its own", str(rules["exome_depth_votes"]) == "no" and (lambda x: (x["exome_depth_vote"], x["votes"], x["proposed_by"]))(whole(exome=call)) == ("off", "none", "gene"))
    on = dict(rules, exome_depth_votes="yes")

    def with_exome(**more):
        return next(r for r in a_sample(on, **more).rows() if "gene" in r["proposed_by"])
    x = with_exome(exome=call, fit={"phi": "0.5"})
    check("8 switched on, ExomeDepth abstains where the exons scatter", (x["exome_depth_vote"], x["votes"]) == ("abstains", "none"), x)
    x = with_exome(exome=call, changes=[(118000, 172000, -0.2)])
    check("8 switched on, CNVkit and ExomeDepth are one vote", x["votes"] == "depth" and x["exome_depth_vote"] == "yes" and x["tier"] == "3", x)
    x = with_exome(without=True, copies_read=False)
    check("8 a place without depth is not assessed and not unchanged", (x["tier"], x["depth_vote"], x["exome_depth_vote"], x["view"]) == ("not assessed", "not read", "not read", "no"), x)
    for marks, view, is_weak in (({"GENEP": {"loss"}}, "yes", "yes"), ({"GENEP": {"gain"}}, "no", "no"), ({"OTHER": {"loss"}}, "no", "no")):
        x = whole(changes=weak, copies_read=False, marked=marks)
        check(f"8 a weak loss of a gene marked {marks}: in the view {view}", (x["tier"], x["view"], x["weak"]) == ("3", view, is_weak), x)
    x = whole(changes=lost, copies_read=False, marked={"GENEP": {"loss"}})
    check("8 a clear loss of a marked gene is not called weak", (x["tier"], x["view"], x["weak"], x["marked"]) == ("2", "yes", "no", "loss"), x)
    gone = [(118000, 172000, -6.0)]
    check("8 a loss without reads says so, and where one copy is expected the only copy",
          [whole(changes=c, copies_read=False, one_copy=o)["no_reads"] for c, o in ((lost, ()), (gone, ()), (gone, ("chrQ",)))] == ["none", rules["said_no_reads"], rules["said_no_reads_one_copy"]])
    x, two = whole(changes=weak, molecules=one_copy, one_copy=("chrQ",)), whole(changes=weak, molecules=one_copy)
    check("8 where the sample has one copy the copies abstain, one copy is expected, and the depth has the wider spread",
          x["copies_vote"] == "abstains" and abs(2 * float(x["copies_read"]) - float(two["copies_read"])) < 0.02 and abs(float(two["z"]) / float(x["z"]) - 2 ** 0.5) < 0.05, (x, two))
    # one exon of the gene, by the junction; the gene itself stays in the table
    rows = a_sample(rules, junctions=[("J2", 139000, 141500, "gain", 12)], molecules=both).rows()
    piece = [r for r in rows if r["proposed_by"] == "junction"]
    gene = [r for r in rows if "gene" in r["proposed_by"]]
    check("8 a junction with many molecules shows a single exon", len(piece) == 1 and (piece[0]["exons"], piece[0]["part"], piece[0]["direction"], piece[0]["tier"], piece[0]["view"]) == ("3", "1 exon", "gain", "2", "yes"), piece)
    check("8 the whole gene stands beside it", len(gene) == 1 and gene[0]["tier"] == "none")
    rows = a_sample(rules, changes=[(118000, 142500, -9.0)], molecules=both).rows()
    gene = next(r for r in rows if "gene" in r["proposed_by"])
    first = [r for r in rows if r["view"] == "yes"]
    check("8 where a piece of the gene stands for the gene, the view has it once", len(first) == 1 and (gene["view"] == "no") == (gene is not first[0]) and (gene is first[0] or gene["stands_in"] != "."), rows)


def beside_the_region(rules):
    def row(region, tier, view, exons="all", direction="loss", votes="depth+copies", stands_in="."):
        return {"region": region, "tier": tier, "view": view, "weak": "yes" if view == "yes" and tier == "3" else "no", "exons": exons, "direction": direction, "votes": votes, "genes": "GENEP", "stands_in": stands_in}
    rows = [row("R1", "none", "no"), row("R1", "1", "yes", "2-3"), row("R2", "3", "no", "4"), row("R3", "none", "no"), row("R4", "not assessed", "no"),
            row("R5", "3", "no", stands_in="another row"), row("R6", "none", "no"), row("R6", "not assessed", "no"), row("R8", "3", "yes", "5", votes="depth")]
    said = cnv_verdict.said_of_regions(rows, ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"], rules)
    got = {name: words for name, words, _view in said}
    check("8 a weak row of the view says that it is weak", got["R8"] == rules["said_change"].format(what=f"loss of GENEP, exon 5 ({rules['said_weak_row']}depth)"), got)
    check("8 and which regions are in the view", [v for _n, _w, v in said] == ["yes"] + ["no"] * 6 + ["yes"], said)
    check("8 beside the region stands what is in the view", got["R1"] == rules["said_change"].format(what="loss of GENEP, exons 2-3 (depth, copies)"), got)
    check("8 a doubtful piece is named as doubtful", got["R2"] == rules["said_weak"].format(what="loss of GENEP, exon 4 (depth, copies)"), got)
    check("8 no change, and a row another one stands for is not said twice", got["R3"] == got["R5"] == got["R6"] == rules["said_none"], got)
    check("8 what was not read is not called unchanged", got["R4"] == got["R7"] == rules["said_unread"], got)


def beside_the_segments(tmp):
    def row(start, end, direction="loss", view="yes"):
        return {"region": "R1", "start": start, "end": end, "direction": direction, "view": view}
    rows = [row(100, 200), row(150, 260), row(400, 500, "gain"), row(600, 700, view="no")]
    for start, end, call, want, what in ((100, 400, "LOSS", "yes", "two rows that overlap count once: 160 of 300"), (100, 430, "LOSS", "no", "160 of 330"), (120, 180, "HOMOZYGOUS_LOSS", "yes", "a loss of both copies"),
                                         (400, 500, "LOSS", "no", "the other direction"), (400, 500, "GAIN", "yes", "a gain"), (600, 700, "LOSS", "no", "a row outside the view"), (100, 200, "NEUTRAL", "no", "no change")):
        got = cnv_verdict.seen_of_segments(rows, [("R1", start, end, call)])
        check(f"8 a segment beside the view, {what}", got == [("R1", start, end, want)], got)
    (tmp / "targets.tsv").write_text("# made up\ngene\tmode\nA\tdeletion\nB\tduplication\n")
    (tmp / "groups.tsv").write_text("gene\thighlight\nA\tloss|gain\nC\tgain\nD\tloss\n")
    got = cnv_verdict.read_marks(tmp / "targets.tsv", tmp / "groups.tsv")
    check("8 marked: the deletion targets for a loss, the genes highlighted for a gain", got == {"A": {"loss", "gain"}, "C": {"gain"}}, got)
    check("8 without the tables of a panel nothing is marked", cnv_verdict.read_marks(None, None) == {})
    check("8 a table without the column stops", "mode" in stops(cnv_verdict.read_marks, tmp / "groups.tsv", None))


def arms(rules):
    bands = {"chrQ": [(0, 5000000, "Qp"), (5000000, 10000000, "Qq")], "chrX": [(0, 5000000, "Xp")]}
    regions = {f"R{i}": ("chrQ", 200000 + 400000 * i, 300000 + 400000 * i) for i in range(20)}
    pick = random.Random(5)

    def pieces(p_arm=None, only=None):
        """Every region with 200 molecules of each copy; in the p arm copy 1 of each set changed in a share of the cells"""
        out = {}
        for name, (_c, start, _e) in regions.items():
            rows = []
            for i in range(400):
                a, copy = start + pick.randrange(90000), "12"[i % 2]
                n = pick.randrange(2000, 9000)
                hit = p_arm and pick.random() < p_arm[1] and ((start < 4900000 and only is None) or name == only)
                change = p_arm[0] if hit else ""
                if copy == "1" and change in ("loss", "neutral"):
                    continue
                rows.append((a, a + n, f"{i}", name, copy))
                if copy == "1" and change == "gain" or copy == "2" and change == "neutral":
                    rows.append((a, a + n, f"{i}+", name, copy))
            out[name] = rows
        return out

    def read(p, level=0.0):
        back = [("chrQ", 100000 * i, 100000 * (i + 1), level if i < 50 else 0.0) for i in range(100)]
        return {r["arm"]: r for r in cnv_arms.rows_of(bands, regions, back, p, rules)}
    got = read(pieces())
    check("9 two copies alike", got["Qp"]["reading"] == got["Qq"]["reading"] == "the copies alike", got)
    check("9 an arm without regions is not read", got["Xp"]["reading"] == "not read")
    for change, step, words in (("loss", -0.5, "loss of one copy"), ("gain", 0.5, "gain of one copy"), ("neutral", 0.0, "two of one copy, none of the other")):
        got = read(pieces((change, 0.4)), math.log2(1 + 0.4 * step))
        check(f"9 {words}: named, with its share of cells", got["Qp"]["reading"] == words and abs(got["Qp"]["cells_pct"] - 40) <= 8 and got["Qq"]["reading"] == "the copies alike", got)
    got = read(pieces(("loss", 0.9), only="R3"))
    check("9 one region alone is not the arm", got["Qp"]["reading"] == "the copies alike" and got["Qp"]["left_out"] == "R3", got["Qp"])
    got = read(pieces(), -0.3)
    check("9 a depth without a difference of the copies says so", got["Qp"]["reading"] == "the copies alike, depth lower", got["Qp"])
    x = {r["arm"]: r for r in cnv_arms.rows_of(bands, regions, [], pieces(), rules)}
    check("9 the copies are read where the depth is not", x["Qp"]["reading"] == "the copies alike, depth not assessed" and x["Qp"]["log2"] == ".", x["Qp"])
    x = {r["arm"]: r for r in cnv_arms.rows_of(bands, regions, [], pieces(), rules, ("chrQ",))}
    check("9 a chromosome the sample has one copy of is not read", x["Qp"]["reading"] == "not read" and x["Qp"]["z"] == ".", x["Qp"])
    text = (REPO / "assets" / "report_forms.tsv").read_text() + (REPO / "assets" / "report_form_controls.tsv").read_text()
    quiet = [set(c.split(" | ")) for c in re.findall(r"^normals_arms\t.*reading != ([^\t]*)\t", text, re.M) if "alike" in c]
    check("9 the report counts no arm as changed whose copies are alike and whose depth was not assessed",
          len(quiet) == 2 and all(q == {"the copies alike", "the copies alike, depth not assessed", "not read"} for q in quiet), quiet)
    own = cnv_arms.read_arms(REPO / "assets" / "chm13v2.0_cytobands_allchrs.bed")
    check("9 every chromosome of the table of bands has two arms", len(own) >= 24 and all(len(v) == 2 for v in own.values()), {k: len(v) for k, v in own.items()})


def limits(rules):
    check("10 as many values stand beyond the limit as the rule says", derive_cnv_limits.beyond([9, 8, 7, 6, 5, 4], 1, 3, 3) == 6 and derive_cnv_limits.beyond([3.2, 2, 1, 0.5], 1, 3, 3) == 3
          and derive_cnv_limits.beyond([], 1, 3, 3) == 3)
    pick = np.random.default_rng(2)
    many = [(f"R{i}", s) for i in range(60) for s in range(0, 200000, 2000)]
    bins = [("chrQ", s, s + 2000, name, "between", "", 0.5, 0, 0) for name, s in many]
    samples = [cnv_verdict.Sample(bins, [], [("chrQ", s, s + 2000, name, float(v)) for (name, s), v in zip(many, pick.normal(0.05, 0.2, len(many)))], [], [], None, None, None, rules, LIMITS) for _ in range(2)]
    base, length, step, shift, seen = derive_cnv_limits.shape(samples)
    check("10 the spread of the depth falls with the length", all(a > b for a, b in zip(seen[2:], seen[3:])) and abs(shift - 0.05) < 0.02 and 0.15 < step < 0.25, (seen, shift, step))
    check("10 and the curve follows what was seen", all(abs(base / (1 + n / length) ** 0.5 / v - 1) < 0.5 for n, v in zip(derive_cnv_limits.LENGTHS, seen)), (base, length, seen))


def by_hand():
    pick = np.random.default_rng(1)
    pieces = [(0, 10000, 1, "7", "1"), (0, 10000, 2, "7", "2"), (4500, 5500, 3, "7", "1")]
    after, over = measure_cnv_changes.make(pieces, 4000, 6000, "loss", False, 100, pick)
    check("11 a loss takes the part of one copy, and its molecule spans the junction", after == [(0, 4000, 1, "7", "1"), (6000, 10000, 1, "7", "1"), (0, 10000, 2, "7", "2")] and over == 1, (after, over))
    after, over = measure_cnv_changes.make(pieces[:2], 4000, 6000, "gain", False, 100, pick)
    check("11 a gain adds the part to the molecule that spans it", after == [*pieces[:1], (4000, 6000, 1, "7", "1"), pieces[1]] and over == 1, after)
    after, _over = measure_cnv_changes.make(pieces, 4000, 6000, "loss", True, 100, pick)
    check("11 a loss of both copies leaves nothing", not any(a < 6000 and b > 4000 for a, b, *_ in after), after)
    spans = [(1000, 1200), (3000, 3200), (3300, 3400), (9000, 9100), (12000, 12100)]
    check("11 one exon, three exons and the whole gene", [measure_cnv_changes.interval_of(spans, s) for s in measure_cnv_changes.SIZES[:3]] == [(3250, 3900), (2500, 9600), (-4000, 17100)],
          [measure_cnv_changes.interval_of(spans, s) for s in measure_cnv_changes.SIZES])
    rows = [(0, 100, 1, "7", "1"), (0, 100, 2, "7", "2")]
    check("11 over an arm: one copy fewer, one more, two of one", [sorted(r[4] for r in measure_cnv_changes.change_arm(rows, c, 100, pick)) for c in measure_cnv_changes.ARM_CHANGES] == [["2"], ["1", "1", "2"], ["2", "2"]])


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        rules = rules_table(tmp)
        bins_of_a_region(rules)
        counts(tmp, rules)
        the_normals(tmp, rules)
        beside_the_segments(tmp)
    copies(rules)
    verdict(rules)
    beside_the_region(rules)
    arms(rules)
    limits(rules)
    by_hand()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
