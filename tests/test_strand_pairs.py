#!/usr/bin/env python3
"""The two strands of a molecule count once: bin/strand_pairs.py, and the counts bin/count_junction_molecules.py and
bin/describe_junction_evidence.py write with it.

Every read is constructed here. Each junction of the made-up table has reads of its own:
  pair       one pore gives one strand and half a second later the other                          1 molecule, 2 reads
  minute     one pore, opposite directions, the second read a minute later                        2, 2
  pores      two pores at the same time, opposite directions                                      2, 2
  same_way   one pore, half a second, the same direction                                          2, 2
  runs       one channel number in two runs, half a second, opposite directions                   2, 2
  no_tags    two reads without the tags, opposite directions                                      2, 2
  three      three reads of one pore in turn, + - +, half a second each                           2, 3
  mux        one channel, two positions in it, half a second, opposite directions                 2, 2
  early      the clock places the start of the second a little before the end of the first        1, 2
  apart      one pore, half a second, opposite, but they cover each other for a fifth             2, 2
  four       two pairs of two pores and one read alone: in the default view by three molecules    3, 5
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import count_junction_molecules as counting  # noqa: E402
import evidence_rules  # noqa: E402
import pysam  # noqa: E402
import strand_pairs as sp  # noqa: E402

n = [0, 0]


def check(name, ok, detail=""):
    n[0 if ok else 1] += 1
    if not ok:
        print(f"FAIL {name} {detail}")


RULES = evidence_rules.load(REPO / "assets/al_evidence_rules.tsv")
GAP, COVER = RULES["strand_pair_max_gap_s"], RULES["strand_pair_min_cover_pct"]
root = Path(tempfile.mkdtemp(prefix="strand_pairs_"))
T0 = 1_000.0

# junction: (reads), a read = (run, channel, mux, start, duration, reverse, bases of the first piece, of the second)
FULL = (2000, 2000)
CASES = {
    "pair": [("run1", 7, 1, 0, 10, False, FULL), ("run1", 7, 1, 10.5, 10, True, FULL)],
    "minute": [("run1", 7, 1, 100, 10, False, FULL), ("run1", 7, 1, 170, 10, True, FULL)],
    "pores": [("run1", 7, 1, 200, 10, False, FULL), ("run1", 8, 1, 210.5, 10, True, FULL)],
    "same_way": [("run1", 7, 1, 300, 10, False, FULL), ("run1", 7, 1, 310.5, 10, False, FULL)],
    "runs": [("run1", 7, 1, 400, 10, False, FULL), ("run2", 7, 1, 410.5, 10, True, FULL)],
    "no_tags": [None, None],
    "three": [("run1", 7, 1, 500, 10, False, FULL), ("run1", 7, 1, 510.5, 10, True, FULL), ("run1", 7, 1, 521, 10, False, FULL)],
    "mux": [("run1", 7, 1, 600, 10, False, FULL), ("run1", 7, 2, 610.5, 10, True, FULL)],
    "early": [("run1", 7, 1, 700, 10, False, FULL), ("run1", 7, 1, 709.4, 10, True, FULL)],
    "apart": [("run1", 7, 1, 800, 10, False, (4000, 100)), ("run1", 7, 1, 810.5, 10, True, (100, 4000))],
    "four": [("run1", 7, 1, 900, 10, False, FULL), ("run1", 7, 1, 910.5, 10, True, FULL),
             ("run1", 9, 1, 900, 10, False, FULL), ("run1", 9, 1, 910.5, 10, True, FULL), ("run1", 11, 1, 900, 10, False, FULL)],
}
WANT = {"pair": (1, 2), "minute": (2, 2), "pores": (2, 2), "same_way": (2, 2), "runs": (2, 2), "no_tags": (2, 2),
        "three": (2, 3), "mux": (2, 2), "early": (1, 2), "apart": (2, 2), "four": (3, 5)}


def stamp(seconds):
    from datetime import datetime, timedelta, timezone
    return (datetime(2020, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=T0 + seconds)).isoformat(timespec="milliseconds")


header = {"HD": {"VN": "1.6", "SO": "unsorted"}, "SQ": [{"SN": "chr1", "LN": 5_000_000}, {"SN": "chr2", "LN": 5_000_000}]}
place = {name: (100_000 * (i + 1), 100_000 * (i + 1) + 50_000) for i, name in enumerate(CASES)}


def write(path, tagged):
    """The alignment (tagged False) and the sequencer's file (tagged True: the primary records alone carry the tags)."""
    with pysam.AlignmentFile(str(path) + ".u", "wb", header=header) as out:
        for name, reads in CASES.items():
            a, b = place[name]
            for i, read in enumerate(reads):
                reverse, (one, two) = (read[5], read[6]) if read else (bool(i), FULL)
                strand = "-" if reverse else "+"
                left, right = f"{one}M{two}S", f"{one}S{two}M"
                for flag, chrom, start, cigar, other in (
                        (0, 0, a - one, left, f"chr2,{b + 1},{strand},{right},60,0;"),
                        (2048, 1, b, right, f"chr1,{a - one + 1},{strand},{left},60,0;")):
                    r = pysam.AlignedSegment()
                    r.query_name, r.reference_id, r.reference_start, r.cigarstring = f"{name}.{i}", chrom, start, cigar
                    r.mapping_quality, r.flag = 60, flag + (16 if reverse else 0)
                    r.query_sequence = "A" * (one + two)
                    r.set_tag("SA", other)
                    if tagged and read and not flag:
                        run, channel, mux, at, lasts = read[:5]
                        r.set_tag("RG", run)
                        r.set_tag("ch", channel)
                        r.set_tag("mx", mux)
                        r.set_tag("st", stamp(at))
                        r.set_tag("du", float(lasts), "f")
                    out.write(r)
    pysam.sort("-o", str(path), str(path) + ".u")
    pysam.index(str(path))


write(root / "t2t.bam", False)
write(root / "sequencer.bam", True)
cols = ["sv_id", "chrom_a", "pos_a", "chrom_b", "pos_b", "sv_type", "callers", "reportable", "support_reads"]
with open(root / "in.tsv", "w") as fh:
    fh.write("# a line of the step before\n" + "\t".join(cols) + "\n")
    for name, (a, b) in place.items():
        fh.write("\t".join([name, "chr1", str(a), "chr2", str(b), "TRA", "Sniffles,Severus", "yes", "9"]) + "\n")
    fh.write("\t".join(["not_reportable", "chr1", "1000", "chr2", "1000", "TRA", "Severus", "no", "9"]) + "\n")


def run(out, *extra):
    p = subprocess.run([sys.executable, str(REPO / "bin/count_junction_molecules.py"), "--table", str(root / "in.tsv"), "--bam",
                        str(root / "t2t.bam"), "--rules", str(REPO / "assets/al_evidence_rules.tsv"), "--output",
                        str(root / out), "--by-type", *extra], capture_output=True, text=True)
    check(f"{out}: runs", p.returncode == 0, p.stderr)
    lines = (root / out).read_text().splitlines()
    notes = [ln for ln in lines if ln.startswith("#")]
    return notes, {r["sv_id"]: r for r in csv.DictReader([ln for ln in lines if not ln.startswith("#")], delimiter="\t")}


notes, rows = run("counted.tsv", "--reads-from", str(root / "sequencer.bam"))
for name, want in WANT.items():
    got = (int(rows[name]["support_molecules"]), int(rows[name]["junction_reads"]))
    check(f"{name}: {want[0]} of {want[1]} reads", got == want, got)
check("a row that is not reportable is not counted", rows["not_reportable"]["support_molecules"] == rows["not_reportable"]["junction_reads"] == "")
check("the note of the step before stays", notes[0] == "# a line of the step before")
check("the head states both limits", f"within {GAP} s" in notes[-1] and f"for {COVER} per cent" in notes[-1], notes)
total = sum(len(reads) for reads in CASES.values())
check("the head states the reads without pore and time", f" 2 of the {total} reads" in notes[-1], notes[-1])

notes, rows = run("untagged.tsv")
check("without the sequencer's file every read is a molecule",
      all(r["support_molecules"] == r["junction_reads"] == str(len(CASES[k])) for k, r in rows.items() if k in CASES))
check("... and the head says so", f" {total} of the {total} reads" in notes[-1], notes[-1])

p = subprocess.run([sys.executable, str(REPO / "bin/describe_junction_evidence.py"), "--table", str(root / "counted.tsv"),
                    "--rules", str(REPO / "assets/al_evidence_rules.tsv"), "--output", str(root / "described.tsv")],
                   capture_output=True, text=True)
check("described", p.returncode == 0, p.stderr)
said = {r["sv_id"]: r for r in csv.DictReader([ln for ln in open(root / "described.tsv") if not ln.startswith("#")], delimiter="\t")}
check("the text names the reads and the molecule read on both strands",
      said["pair"]["evidence"].startswith("1 molecule (2 reads; 1 molecule read on both strands); 2 callers"), said["pair"]["evidence"])
check("two such molecules", said["four"]["evidence"].startswith("3 molecules (5 reads; 2 molecules read on both strands);"), said["four"]["evidence"])
check("where every read is a molecule the text is as it was", said["pores"]["evidence"].startswith("2 molecules; 2 callers"), said["pores"]["evidence"])
check("the default view reads molecules", (said["four"]["default_view"], said["three"]["default_view"]) == ("yes", "no"))

# the functions by themselves
one = {("chr1", 0, 1000, False)}
check("cover: none in the same direction", sp.opposite_cover(one, one) == 0)
check("cover: whole in the opposite direction", sp.opposite_cover(one, {("chr1", 0, 1000, True)}) == 1)
check("cover: a share of the shorter one", sp.opposite_cover(one, {("chr1", 900, 1100, True)}) == 0.5)
check("cover: pieces that lie on each other count once",
      sp.opposite_cover({("chr1", 0, 1000, False), ("chr1", 0, 900, False)}, {("chr1", 500, 1500, True)}) == 0.5)
check("a read without a channel has no pore", sp.pore_of({"RG": "r", "st": stamp(0), "du": "1"}) is None)
check("a time that cannot be read is no time", sp.pore_of({"RG": "r", "ch": "1", "st": "yesterday", "du": "1"}) is None)
check("the limits are rows of the rules", counting.head_note(RULES, 0, 5).count("strand_pair_") == 2)

print(f"{n[0]} passed, {n[1]} failed")
sys.exit(1 if n[1] else 0)
