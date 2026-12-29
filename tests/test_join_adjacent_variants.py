#!/usr/bin/env python3
"""
test_join_adjacent_variants.py

Tests bin/join_adjacent_variants.py, which joins single-base variants that
lie next to each other on the same molecules into one record, and its
module.

The reference, the reads, the callers and the records are made up. No
patient data.

On constructed reads
--------------------
  1. both changes on the same reads          joined: one record before its
                                             first component, the components
                                             name it, the evidence gives the
                                             reads
  2. the changes on different reads          not joined; nothing is changed
  3. most reads with the rarer change carry  joined at the share of the
     the other too                           rule; not joined below it
  4. one base between the two                joined; the base between them
                                             is the reference's and is not
                                             compared in the reads
  5. two bases between the two               not a candidate
  6. three in a row on the same reads        one record of three
  7. three in a row, the third on other      the whole is not joined; the
     reads; the first on other reads         pair that lies together is, and
                                             a record is not used twice
  8. a record whose reference base is not    not joined, with the reason
     the reference's
  9. no caller calls both records            not joined, with the reason;
                                             the reads are in the table
 10. a caller wrote the joined allele itself that record becomes the joined
                                             record and keeps its fields;
                                             the evidence says so
 11. the callers of a joined record          those common to all components;
                                             each caller's fields from the
                                             component where it reads the
                                             lowest fraction
 12. a phased call file                      same phase set and side: named
                                             in the evidence; other side:
                                             not named; no file: the table
                                             says not assessed
 13. two records at one position             the second starts a new run, as
                                             in the targeted pipeline
 14. reads that end between the positions,   not counted as covering; a
     and a read with a deletion              deletion covers and does not
                                             carry
 15. the rules are read from the table       a higher read floor, a lower
                                             share and a wider difference
                                             change the result
 16. the table                               its columns; no empty cell; one
                                             row for every candidate tried
 17. what stops the script                   a rules table without the rows;
                                             a call file without a header
The module
----------
 18. the module calls the script with the reads, the union, the rules and
     the callers table, compresses and indexes the result, and has a stub
"""

import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "join_adjacent_variants.py"
RULES = REPO / "assets" / "small_variant_rules.tsv"
MODULE = REPO / "modules" / "local" / "join_adjacent_variants.nf"
PY = os.environ.get("PYTHON", sys.executable)

PASSES = 0
FAILURES = []

CHROM = "chrT"
random.seed(11)
REFERENCE = "".join(random.choice("ACGT") for _ in range(300))
CALLERS = ["# constructed callers", "caller\tprefix\taf_tag\tnot_a_call",
           "CallerA\tca\tAF\tRefCall", "CallerB\tcb\tAF\tRefCall",
           "CallerC\tcc\tVAF\tRefCall"]
PREFIX = {"CallerA": "ca", "CallerB": "cb", "CallerC": "cc"}


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def ref(pos):
    return REFERENCE[pos - 1]


def other(pos, step=1):
    """A base that is not the reference's at the position."""
    return "ACGT"[("ACGT".index(ref(pos)) + step) % 4]


def record(pos, alt=None, called=("CallerA",), carried=(), fractions=None, ref_base=None,
           ref_span=None):
    """One line of the union. fractions: {caller: (fraction, depth, reads)}."""
    reference = ref_span or ref_base or ref(pos)
    alt = alt or other(pos)
    present = [c for c in PREFIX if c in called or c in carried]
    info = ["CALLERS=" + ",".join(present),
            "CALLED_BY=" + (",".join(c for c in present if c in called) or "."),
            "N_CALLED=%d" % len([c for c in present if c in called])]
    for caller in present:
        fraction, depth, reads = (fractions or {}).get(caller, (0.5, 20, 10))
        prefix = PREFIX[caller]
        info += ["%s_FILTER=%s" % (prefix, "PASS" if caller in called else "RefCall"),
                 "%s_QUAL=30" % prefix, "%s_GT=0/1" % prefix, "%s_DP=%d" % (prefix, depth),
                 "%s_ALT=%d" % (prefix, reads), "%s_AF=%s" % (prefix, fraction)]
    return "\t".join([CHROM, str(pos), ".", reference, alt, ".", ".", ";".join(info)])


def run_case(tmp, name, records, reads, phased=None, rules=RULES, header=True):
    """reads: [(count, {pos: base or "-"}, first, last)]; a read is the
    reference from first to last with the bases put in."""
    import pysam
    folder = Path(tmp) / name
    folder.mkdir()
    fasta = folder / "ref.fa"
    fasta.write_text(">%s\n%s\n" % (CHROM, REFERENCE))
    pysam.faidx(str(fasta))
    sam_header = pysam.AlignmentHeader.from_dict(
        {"HD": {"VN": "1.6", "SO": "coordinate"},
         "SQ": [{"SN": CHROM, "LN": len(REFERENCE)}]})
    made = []
    number = 0
    for spec in reads:
        count, changes = spec[0], spec[1]
        first = spec[2] if len(spec) > 2 else 1
        last = spec[3] if len(spec) > 3 else len(REFERENCE)
        for _ in range(count):
            number += 1
            bases, cigar, run_length = [], [], 0
            for pos in range(first, last + 1):
                base = changes.get(pos, ref(pos))
                if base == "-":
                    if run_length:
                        cigar.append((0, run_length))
                        run_length = 0
                    cigar.append((2, 1))
                else:
                    bases.append(base)
                    run_length += 1
            if run_length:
                cigar.append((0, run_length))
            merged = []
            for op, length in cigar:
                if merged and merged[-1][0] == op:
                    merged[-1] = (op, merged[-1][1] + length)
                else:
                    merged.append((op, length))
            a = pysam.AlignedSegment(sam_header)
            a.query_name = "read%04d" % number
            a.query_sequence = "".join(bases)
            a.flag = 0
            a.reference_id = 0
            a.reference_start = first - 1
            a.mapping_quality = 60
            a.cigartuples = merged
            a.query_qualities = pysam.qualitystring_to_array("I" * len(bases))
            made.append(a)
    made.sort(key=lambda a: a.reference_start)
    bam = folder / "reads.bam"
    with pysam.AlignmentFile(str(bam), "wb", header=sam_header) as out:
        for a in made:
            out.write(a)
    pysam.index(str(bam))
    vcf = folder / "union.vcf"
    lines = ["##fileformat=VCFv4.2", "##contig=<ID=%s,length=%d>" % (CHROM, len(REFERENCE))]
    if header:
        lines.append("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO")
    vcf.write_text("\n".join(lines + records) + "\n")
    callers = folder / "callers.tsv"
    callers.write_text("\n".join(CALLERS) + "\n")
    args = [PY, str(SCRIPT), "--sample", "SAMPLE1", "--vcf", str(vcf), "--bam", str(bam),
            "--fasta", str(fasta), "--rules", str(rules), "--callers-table", str(callers),
            "--out-vcf", str(folder / "joined.vcf"), "--out-table", str(folder / "runs.tsv")]
    if phased is not None:
        phased_path = folder / "phased.vcf"
        phased_path.write_text("\n".join(
            ["##fileformat=VCFv4.2",
             "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE1"] + phased) + "\n")
        args += ["--phased-vcf", str(phased_path)]
    done = subprocess.run(args, capture_output=True, text=True)
    out = {"code": done.returncode, "stderr": done.stderr, "records": [], "rows": []}
    if done.returncode == 0:
        for line in (folder / "joined.vcf").read_text().splitlines():
            if line.startswith("#"):
                continue
            cols = line.split("\t")
            info = dict(p.partition("=")[::2] for p in cols[7].split(";"))
            out["records"].append({"pos": int(cols[1]), "ref": cols[3], "alt": cols[4],
                                   "info": info})
        table = (folder / "runs.tsv").read_text().rstrip("\n").split("\n")
        out["columns"] = table[0].split("\t")
        out["rows"] = [dict(zip(out["columns"], line.split("\t"))) for line in table[1:]]
        out["cells"] = [cell for line in table for cell in line.split("\t")]
    return out


def phased_line(pos, genotype, phase_set, alt=None):
    return "\t".join([CHROM, str(pos), ".", ref(pos), alt or other(pos), "30", "PASS", ".",
                      "GT:PS", "%s:%s" % (genotype, phase_set)])


def rules_with(tmp, name, key, value):
    lines = []
    found = 0
    for line in RULES.read_text().rstrip("\n").split("\n"):
        cells = line.split("\t")
        if len(cells) == 5 and cells[0] == "mnv" and cells[1] == key:
            cells[2] = value
            found += 1
        lines.append("\t".join(cells))
    assert found == 1, key
    path = Path(tmp) / name
    path.write_text("\n".join(lines) + "\n")
    return path


def both(a, b, count):
    return (count, {a: other(a), b: other(b)})


def only(a, count):
    return (count, {a: other(a)})


def main():
    try:
        import pysam  # noqa: F401
    except ImportError:
        check("pysam can be imported (the script needs it; run this test in the pipeline's "
              "environment)", False)
        return finish()

    with tempfile.TemporaryDirectory() as tmp:
        print("On constructed reads")
        r = run_case(tmp, "same", [record(100), record(101)], [both(100, 101, 10), (10, {})])
        joined = r["records"][0] if r["records"] else {}
        check("1 both changes on the same reads: one record before its first component, the "
              "components name it, the evidence gives the reads",
              r["code"] == 0 and len(r["records"]) == 3
              and (joined["pos"], joined["ref"], joined["alt"])
              == (100, ref(100) + ref(101), other(100) + other(101))
              and joined["info"]["MNV_OF"] == "100,101"
              and joined["info"]["MNV_EVIDENCE"] == "READS(10_of_10)"
              and joined["info"]["MNV_READS"] == "10,10,20"
              and [x["pos"] for x in r["records"]] == [100, 100, 101]
              and all(x["info"].get("MNV_PARENT") == "%s:100:%s:%s"
                      % (CHROM, joined["ref"], joined["alt"]) for x in r["records"][1:])
              and "MNV_PARENT" not in joined["info"]
              and r["rows"][0]["joined"] == "yes"
              and r["rows"][0]["evidence"] == "READS(10 of 10)",
              r["stderr"] + str(r["records"][:1]))

        r = run_case(tmp, "apart", [record(100), record(101)],
                     [only(100, 10), only(101, 10)])
        check("2 the changes on different reads: not joined; nothing is changed",
              r["code"] == 0 and len(r["records"]) == 2
              and not any("MNV_PARENT" in x["info"] or "MNV_OF" in x["info"]
                          for x in r["records"])
              and r["rows"][0]["joined"] == "no" and r["rows"][0]["reads_with_all"] == "0"
              and r["rows"][0]["reads_with_each"] == "10,10"
              and "fewer reads" in r["rows"][0]["reason"], str(r["rows"]))

        at_share = run_case(tmp, "share_at", [record(100), record(101)],
                            [both(100, 101, 9), only(100, 6), only(101, 1)])
        below = run_case(tmp, "share_below", [record(100), record(101)],
                         [both(100, 101, 8), only(100, 6), only(101, 2)])
        check("3 nine of the ten reads with the rarer change carry the other too: joined; "
              "eight of ten: not joined, with the reason",
              at_share["rows"][0]["joined"] == "yes"
              and at_share["rows"][0]["evidence"] == "READS(9 of 10)"
              and at_share["rows"][0]["reads_with_each"] == "15,10"
              and at_share["rows"][0]["share_of_rarer"] == "0.900"
              and below["rows"][0]["joined"] == "no" and "share" in below["rows"][0]["reason"]
              and len(below["records"]) == 2, str(at_share["rows"]) + str(below["rows"]))

        between = {100: other(100), 102: other(102)}
        noisy = {100: other(100), 101: other(101), 102: other(102)}
        r = run_case(tmp, "one_between", [record(100), record(102)],
                     [(8, between), (2, noisy), (10, {})])
        joined = r["records"][0] if r["records"] else {}
        check("4 one base between the two: joined; the base between them is the reference's "
              "and is not compared in the reads",
              len(r["records"]) == 3 and joined.get("ref") == REFERENCE[99:102]
              and joined.get("alt") == other(100) + ref(101) + other(102)
              and joined["info"]["MNV_OF"] == "100,102"
              and joined["info"]["MNV_EVIDENCE"] == "READS(10_of_10)", str(r["rows"]))

        r = run_case(tmp, "two_between", [record(100), record(103)],
                     [(10, {100: other(100), 103: other(103)}), (10, {})])
        check("5 two bases between the two: not a candidate",
              r["code"] == 0 and len(r["records"]) == 2 and not r["rows"], str(r["rows"]))

        three = {100: other(100), 101: other(101), 102: other(102)}
        r = run_case(tmp, "three", [record(100), record(101), record(102)],
                     [(10, three), (10, {})])
        joined = r["records"][0] if r["records"] else {}
        check("6 three in a row on the same reads: one record of three",
              len(r["records"]) == 4 and joined.get("ref") == REFERENCE[99:102]
              and joined.get("alt") == other(100) + other(101) + other(102)
              and joined["info"]["MNV_OF"] == "100,101,102" and len(r["rows"]) == 1
              and sum("MNV_PARENT" in x["info"] for x in r["records"]) == 3, str(r["rows"]))

        left = run_case(tmp, "three_left", [record(100), record(101), record(102)],
                        [both(100, 101, 10), only(102, 10)])
        right = run_case(tmp, "three_right", [record(100), record(101), record(102)],
                         [both(101, 102, 10), only(100, 10)])
        check("7 three in a row with one on other reads: the whole is not joined; the pair "
              "that lies together is; a record is not used twice",
              [row["joined"] for row in left["rows"]] == ["no", "yes"]
              and left["rows"][1]["positions"] == "100,101" and len(left["records"]) == 4
              and [x["pos"] for x in left["records"]] == [100, 100, 101, 102]
              and "MNV_PARENT" not in left["records"][3]["info"]
              and [row["joined"] for row in right["rows"]] == ["no", "no", "yes"]
              and right["rows"][2]["positions"] == "101,102"
              and [x["pos"] for x in right["records"]] == [100, 101, 101, 102]
              and "MNV_PARENT" not in right["records"][0]["info"],
              str(left["rows"]) + str(right["rows"]))

        r = run_case(tmp, "wrong_reference",
                     [record(100, ref_base=other(100, 2)), record(101)],
                     [both(100, 101, 10), (10, {})])
        check("8 a record whose reference base is not the reference's: not joined, with the "
              "reason",
              len(r["records"]) == 2 and r["rows"][0]["joined"] == "no"
              and "differs from the reference" in r["rows"][0]["reason"], str(r["rows"]))

        r = run_case(tmp, "no_common_caller",
                     [record(100, called=("CallerA",)), record(101, called=("CallerB",))],
                     [both(100, 101, 10), (10, {})])
        check("9 no caller calls both records: not joined, with the reason; the reads are in "
              "the table",
              len(r["records"]) == 2 and r["rows"][0]["joined"] == "no"
              and r["rows"][0]["callers_common"] == "none"
              and r["rows"][0]["reads_with_all"] == "10"
              and "no caller calls every record" in r["rows"][0]["reason"]
              and not any("MNV_PARENT" in x["info"] for x in r["records"]), str(r["rows"]))

        own = record(100, alt=other(100) + other(101), called=("CallerB",),
                     ref_span=ref(100) + ref(101), fractions={"CallerB": (0.45, 22, 10)})
        r = run_case(tmp, "caller_wrote_it",
                     [own, record(100, called=("CallerA",)), record(101, called=("CallerC",))],
                     [both(100, 101, 10), (10, {})])
        first = r["records"][0] if r["records"] else {"info": {}}
        check("10 a caller wrote the joined allele itself: that record becomes the joined "
              "record and keeps its fields; the evidence says so",
              len(r["records"]) == 3 and first["info"].get("MNV_OF") == "100,101"
              and first["info"].get("MNV_EVIDENCE") == "READS(10_of_10)|CALLER_MNV"
              and first["info"].get("CALLED_BY") == "CallerB"
              and first["info"].get("cb_AF") == "0.45"
              and sum("MNV_PARENT" in x["info"] for x in r["records"]) == 2
              and r["rows"][0]["caller_wrote_it"] == "yes" and r["rows"][0]["joined"] == "yes",
              str(r["rows"]) + str(first))

        r = run_case(
            tmp, "callers",
            [record(100, called=("CallerA", "CallerB"), carried=("CallerC",),
                    fractions={"CallerA": (0.40, 20, 8), "CallerB": (0.25, 24, 6)}),
             record(101, called=("CallerA",), carried=("CallerC",),
                    fractions={"CallerA": (0.30, 30, 9)})],
            [both(100, 101, 10), (10, {})])
        info = r["records"][0]["info"] if r["records"] else {}
        check("11 the callers of a joined record are those common to all components; each "
              "caller's fields come from the component where it reads the lowest fraction",
              info.get("CALLERS") == "CallerA,CallerC" and info.get("CALLED_BY") == "CallerA"
              and info.get("N_CALLED") == "1" and info.get("ca_AF") == "0.3"
              and info.get("ca_DP") == "30" and info.get("ca_ALT") == "9"
              and info.get("cc_FILTER") == "RefCall" and "cb_AF" not in info
              and r["rows"][0]["callers_common"] == "CallerA", str(info))

        same_side = run_case(tmp, "phase_same", [record(100), record(101)],
                             [both(100, 101, 10), (10, {})],
                             phased=[phased_line(100, "0|1", 50), phased_line(101, "0|1", 50)])
        other_side = run_case(tmp, "phase_other", [record(100), record(101)],
                              [both(100, 101, 10), (10, {})],
                              phased=[phased_line(100, "0|1", 50), phased_line(101, "1|0", 50)])
        none = run_case(tmp, "phase_none", [record(100), record(101)],
                        [both(100, 101, 10), (10, {})])
        check("12 a phased call file: the same phase set and side are named in the evidence; "
              "the other side is not; without a file the table says not assessed",
              same_side["records"][0]["info"]["MNV_EVIDENCE"] == "READS(10_of_10)|PHASE_SET"
              and same_side["rows"][0]["phase_set"] == "yes"
              and other_side["records"][0]["info"]["MNV_EVIDENCE"] == "READS(10_of_10)"
              and other_side["rows"][0]["phase_set"] == "no"
              and other_side["rows"][0]["joined"] == "yes"
              and none["rows"][0]["phase_set"].startswith("not assessed"),
              str(same_side["rows"]) + str(other_side["rows"]))

        second = other(100, 2)
        r = run_case(tmp, "two_at_one",
                     [record(100), record(100, alt=second), record(101)],
                     [(10, {100: second, 101: other(101)}), (10, {100: other(100)})])
        check("13 two records at one position: the second starts a new run, and it is the "
              "one that is tried with the next position",
              len(r["rows"]) == 1 and r["rows"][0]["joined"] == "yes"
              and r["rows"][0]["alt"] == second + other(101) and len(r["records"]) == 4
              and "MNV_PARENT" not in r["records"][0]["info"]
              and [x["alt"] for x in r["records"]]
              == [other(100), second + other(101), second, other(101)], str(r["rows"]))

        r = run_case(tmp, "covering", [record(100), record(101)],
                     [both(100, 101, 6), (5, {100: other(100)}, 1, 100),
                      (4, {100: other(100), 101: "-"}), (3, {})])
        check("14 reads that end between the positions are not counted as covering; a read "
              "with a deletion covers and does not carry",
              r["rows"][0]["reads_covering"] == "13" and r["rows"][0]["reads_with_each"] == "10,6"
              and r["rows"][0]["reads_with_all"] == "6" and r["rows"][0]["joined"] == "yes",
              str(r["rows"]))

        floor = run_case(tmp, "rule_floor", [record(100), record(101)],
                         [both(100, 101, 10), (10, {})],
                         rules=rules_with(tmp, "rules_floor.tsv", "reads_with_all_min", "11"))
        share = run_case(tmp, "rule_share", [record(100), record(101)],
                         [both(100, 101, 8), only(100, 6), only(101, 2)],
                         rules=rules_with(tmp, "rules_share.tsv", "share_of_rarer_min", "0.8"))
        wider = run_case(tmp, "rule_wider", [record(100), record(103)],
                         [(10, {100: other(100), 103: other(103)}), (10, {})],
                         rules=rules_with(tmp, "rules_wider.tsv", "position_difference_max", "3"))
        check("15 the rules are read from the table: a higher read floor stops the join, a "
              "lower share and a wider difference allow it",
              floor["rows"][0]["joined"] == "no" and share["rows"][0]["joined"] == "yes"
              and wider["rows"] and wider["rows"][0]["joined"] == "yes"
              and wider["rows"][0]["positions"] == "100,103",
              str(floor["rows"]) + str(share["rows"]) + str(wider["rows"]))

        check("16 the table: its columns, no empty cell, one row for every candidate tried",
              left["columns"] == ["sample", "chrom", "start", "end", "positions", "ref", "alt",
                                  "components", "reads_covering", "reads_with_each",
                                  "reads_with_all", "reads_with_rarer", "share_of_rarer",
                                  "caller_wrote_it", "phase_set", "callers_common", "joined",
                                  "evidence", "reason"]
              and all(cell.strip() for case in (left, right, below, none)
                      for cell in case["cells"])
              and left["rows"][0]["sample"] == "SAMPLE1" and left["rows"][0]["components"] == "3"
              and below["rows"][0]["evidence"] == "none")

        bare = Path(tmp) / "rules_bare.tsv"
        bare.write_text("\n".join(line for line in RULES.read_text().split("\n")
                                  if not line.startswith("mnv\t")))
        no_rule = run_case(tmp, "no_rule", [record(100), record(101)],
                           [both(100, 101, 10)], rules=bare)
        no_header = run_case(tmp, "no_header", [record(100), record(101)],
                             [both(100, 101, 10)], header=False)
        check("17 a rules table without the rows of the joining, and a call file without a "
              "header, stop the script",
              no_rule["code"] == 1 and "ERROR" in no_rule["stderr"]
              and no_header["code"] == 1 and "ERROR" in no_header["stderr"],
              no_rule["stderr"] + no_header["stderr"])

    print("The module")
    text = MODULE.read_text() if MODULE.is_file() else ""
    check("18 the module calls the script with the reads, the union, the rules and the "
          "callers table, compresses and indexes the result, and has a stub",
          "join_adjacent_variants.py" in text and "--bam" in text and "--vcf" in text
          and "--rules" in text and "--callers-table" in text and "--phased-vcf" in text
          and "bgzip" in text and "tabix" in text and "stub:" in text
          and "versions.yml" in text)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
