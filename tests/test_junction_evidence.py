#!/usr/bin/env python3
"""
test_junction_evidence.py

Tests how the support of a junction is counted and described on
aWGS_AL_v2: bin/count_junction_molecules.py, bin/describe_junction_evidence.py
and bin/evidence_rules.py. Support gates nothing (laboratory, 22 Dec 2026):
a junction is reportable by its name, anchor, tier and the exclusion list,
and one with little support is not shown at the default view and is shown
when the filter is lowered.
Every junction is constructed from gene-model coordinates or made up, and
every alignment is written by this test. None is a patient's.

Counting molecules (a BAM written here)
---------------------------------------
  1. two split reads across a junction                 2 molecules
  2. a read with several alignments                    counted once
  3. a split read at mapping quality 0                 not counted
  4. a secondary alignment                             not counted
  5. a read aligned across a breakend without a split  not counted
  6. a split read whose other part lies elsewhere      not counted
  7. a deletion inside one alignment (CIGAR D)         counted
  8. the same deletion as a split read                 counted with 7
  9. one alignment reaching both ends of a small event not counted
 10. the junction given in the other orientation       the same count
Callers of a junction
---------------------
 11. rows within the tolerance on both breakends       callers united
 12. a row further away                                its own callers
 13. "unknown" is no caller
Describing the support
----------------------
 14. few molecules, or few counted callers             described, reportable
                                                       left as it was,
                                                       default_view no
 15. 3 molecules and 2 counted callers                 default_view yes
 16. SAVANA                                            named among the
                                                       callers, not counted
                                                       for the default view
 17. a row that was not reportable                     both columns empty
 18. a reportable row, not counted, no stand-in        error
 19. reads standing in for molecules                   said in the text
The rules table
---------------
 21. the repository's table                            loads
 22. a rule missing, repeated, unknown, not a number,  error
     or the retired named_gene_distance_bp
The two scripts on a table
--------------------------
 23. count, then describe                              columns added, no row
                                                       lost, reportable as
                                                       given
What the annotator leaves alone (aWGS_AL_v2, the repository's assets),
and a named junction at its genes (named_near_v2: such a junction needs
the molecules of the default view and not its callers)
----------------------------------------------------------------------
 24. P2RY8 with a breakend 3,524 bp outside CRLF2      named, reportable; at
                                                       its genes within the
                                                       fallback: in the
                                                       default view at 9
                                                       molecules from 1
                                                       caller; not with a
                                                       fallback of 3,000
 25. PRDM16 with the ETV6 interval, 643,308 bp from    named, reportable;
     ETV6                                              not at its genes; 2
                                                       molecules: not in the
                                                       default view
 26. PAN3 to 1,216 bp outside FLT3, a deletion         named, reportable
 27. a named junction, both breakends in the genes,    reportable; not in
     2 molecules from 1 caller                         the default view; in
                                                       it at 3 molecules
 28. GATA2 with a breakend 118 kb outside the EVI1     named; at its genes
     span, inside the MECOM window                     by the window; in the
                                                       default view at 43
                                                       molecules, not at 2
 29. an anchor only, 2 molecules from 1 caller         reportable, no name
                                                       to measure, not in
                                                       the default view
 30. the same at 3 molecules from 2 callers            in the default view
 31. a named junction called by SAVANA alone           reportable; not in
                                                       the default view at 2
                                                       molecules, in it at
                                                       3, 0 counted
 32. a partner matched by band                         named, reportable, at
                                                       its genes by the gene
                                                       and the band: in the
                                                       default view at 26
                                                       molecules from 1
                                                       caller, not at 2
 32b. a deletion between two genes whose name is an   named, at its genes,
     inversion                                         type mismatch: 9
                                                       molecules from 1
                                                       caller are not in the
                                                       default view
 33. a lesion-table deletion                           reportable, no name
                                                       to measure
 34. no row of the annotator carries "floor"           on any panel; without
                                                       the rules no row
                                                       carries the two
                                                       columns either
Counting for the row's own type (--by-type)
-------------------------------------------
 35. a split read and a gapped read in the             counted for a deletion
     orientation of a deletion                         row only
 36. a read in the orientation of a duplication        for a duplication row
 37. reads in the two orientations of an inversion     for an inversion row
 38. an insertion row, a row between two chromosomes   counted as by position
     and a row that states no type
 39. rows of different type at the same two ends       callers not united
 40. the script with and without the option            each row its own count

Usage
-----
    python3 tests/test_junction_evidence.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ASSETS = REPO / "assets"
sys.path.insert(0, str(REPO / "bin"))
sys.path.insert(0, str(REPO / "tests"))
import annotate_al_fusions as ann  # noqa: E402
import describe_junction_evidence as floor  # noqa: E402
import count_junction_molecules as cjm  # noqa: E402
import evidence_rules  # noqa: E402
from test_fusion_labels import Panel  # noqa: E402

PASSES = 0
FAILURES = []
RULES_HEADER = "rule\tvalue\tunit\tmeaning\n"
RULES = {"min_molecules": 3, "min_callers": 2,
         "callers_counted": ("sniffles", "cutesv", "severus"),
         "molecule_window_bp": 500,
         "molecule_min_mapq": 1, "junction_tolerance_bp": 200,
         "exchange_pairing_bp": 5000, "named_gene_fallback_bp": 100000}


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def write_rules(path, rules=RULES, extra=""):
    with open(path, "w") as fh:
        fh.write("# made up\n" + RULES_HEADER)
        for k, v in rules.items():
            if isinstance(v, tuple):
                v = ",".join(v)
            fh.write(f"{k}\t{v}\t\t\n")
        fh.write(extra)


def write_bam(path):
    """A small BAM on two made-up chromosomes."""
    import pysam
    header = {"HD": {"VN": "1.6", "SO": "unsorted"},
              "SQ": [{"SN": "chr1", "LN": 1000000},
                     {"SN": "chr2", "LN": 1000000}]}
    unsorted = str(path) + ".unsorted.bam"

    def aln(name, chrom, start, cigar, mapq=60, flag=0, sa=None):
        a = pysam.AlignedSegment()
        a.query_name = name
        a.reference_id = {"chr1": 0, "chr2": 1}[chrom]
        a.reference_start = start
        a.cigarstring = cigar
        a.mapping_quality = mapq
        a.flag = flag
        n = sum(int(x) for x, op in cjm._CIGAR.findall(cigar) if op in "MIS=X")
        a.query_sequence = "A" * n
        if sa:
            a.set_tag("SA", sa)
        return a

    with pysam.AlignmentFile(unsorted, "wb", header=header) as out:
        # junction J: chr1:10500 - chr2:50000
        for name in ("split1", "split2"):
            out.write(aln(name, "chr1", 10000, "500M500S",
                          sa="chr2,50001,+,500S500M,60,0;"))
            out.write(aln(name, "chr2", 50000, "500S500M", flag=2048,
                          sa="chr1,10001,+,500M500S,60,0;"))
        # split2 has a third alignment at the same breakend
        out.write(aln("split2", "chr1", 10300, "200M800S", flag=2048,
                      sa="chr2,50001,+,500S500M,60,0;"))
        out.write(aln("mapq0", "chr1", 10000, "500M500S", mapq=0,
                      sa="chr2,50001,+,500S500M,0,0;"))
        out.write(aln("secondary", "chr1", 10000, "500M500S", flag=256,
                      sa="chr2,50001,+,500S500M,60,0;"))
        out.write(aln("across", "chr1", 10200, "600M"))
        out.write(aln("elsewhere", "chr1", 10000, "500M500S",
                      sa="chr2,90001,+,500S500M,60,0;"))
        # junction D: a deletion chr1:200000 - chr1:205000
        out.write(aln("gapped", "chr1", 199700, "300M5000D300M"))
        out.write(aln("delsplit", "chr1", 199500, "510M300S",
                      sa="chr1,204991,+,510S300M,60,0;"))
        # small event S: chr1:300000 - chr1:300400, one alignment over both
        out.write(aln("spanning", "chr1", 299990, "420M"))
        # junction T: chr2:400000 - chr2:420000, five reads, each in one
        # orientation. An alignment that ends at a breakend is +, one that
        # starts there is -; the lower breakend first.
        out.write(aln("t_del_split", "chr2", 398000, "2000M2000S",
                      sa="chr2,420001,+,2000S2000M,60,0;"))        # + -
        out.write(aln("t_del_gap", "chr2", 399000, "1000M20000D1000M"))
        out.write(aln("t_dup", "chr2", 400000, "2000S2000M",
                      sa="chr2,418001,+,2000M2000S,60,0;"))        # - +
        out.write(aln("t_inv_pp", "chr2", 398000, "2000M2000S",
                      sa="chr2,418001,-,2000M2000S,60,0;"))        # + +
        out.write(aln("t_inv_mm", "chr2", 400000, "2000S2000M",
                      sa="chr2,420001,-,2000S2000M,60,0;"))        # - -
    pysam.sort("-o", str(path), unsorted)
    pysam.index(str(path))
    Path(unsorted).unlink()


def row(**kw):
    r = {"sv_id": "x", "chrom_a": "chr1", "pos_a": "10500", "chrom_b": "chr2",
         "pos_b": "50000", "callers": "Severus", "reportable": "yes",
         "support_reads": "2"}
    r.update({k: str(v) for k, v in kw.items()})
    return r


def write_table(path, rows):
    cols = list(rows[0])
    with open(path, "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(r.get(c, "") for c in cols) + "\n")


def read_table(path):
    with open(path) as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")),
                                   delimiter="\t"))


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="junction_evidence_"))
    import pysam

    print("Counting molecules")
    bam_path = root / "made_up.bam"
    write_bam(bam_path)
    bam = pysam.AlignmentFile(str(bam_path))
    got = cjm.molecules(bam, "chr1", 10500, "chr2", 50000, 500, 1)
    check("two split reads, one of them with three alignments: 2 molecules; "
          "MAPQ 0, secondary, unsplit and elsewhere not counted",
          got == {"split1", "split2"}, str(sorted(got)))
    got = cjm.molecules(bam, "chr2", 50000, "chr1", 10500, 500, 1)
    check("the junction in the other orientation: the same molecules",
          got == {"split1", "split2"}, str(sorted(got)))
    got = cjm.molecules(bam, "chr1", 10500, "chr2", 50000, 500, 0)
    check("at a minimum mapping quality of 0 the MAPQ 0 read counts",
          got == {"split1", "split2", "mapq0"}, str(sorted(got)))
    got = cjm.molecules(bam, "chr1", 200000, "chr1", 205000, 500, 1)
    check("a deletion: one read with the gap in its alignment and one "
          "split read, 2 molecules",
          got == {"gapped", "delsplit"}, str(sorted(got)))
    got = cjm.molecules(bam, "chr1", 300000, "chr1", 300400, 500, 1)
    check("one alignment reaching both ends of a small event: not counted",
          got == set(), str(sorted(got)))

    print("Counting for the row's own type")
    t = ("chr2", 400000, "chr2", 420000, 500, 1)
    every = {"t_del_split", "t_del_gap", "t_dup", "t_inv_pp", "t_inv_mm"}
    got = cjm.molecules(bam, *t)
    check("by position alone, five reads of four orientations at one pair "
          "of ends are five molecules", got == every, str(sorted(got)))
    got = cjm.molecules(bam, *t, want="DEL")
    check("for a deletion: the split read that ends at the lower breakend "
          "and starts at the higher, and the read with the gap",
          got == {"t_del_split", "t_del_gap"}, str(sorted(got)))
    got = cjm.molecules(bam, *t, want="DUP")
    check("for a duplication: the read that starts at the lower breakend "
          "and ends at the higher; a gap in an alignment is no duplication",
          got == {"t_dup"}, str(sorted(got)))
    got = cjm.molecules(bam, *t, want="INV")
    check("for an inversion: the read that ends at both breakends and the "
          "read that starts at both",
          got == {"t_inv_pp", "t_inv_mm"}, str(sorted(got)))
    check("the three counts share no read and leave none out",
          cjm.molecules(bam, *t, want="DEL") | cjm.molecules(bam, *t, want="DUP")
          | cjm.molecules(bam, *t, want="INV") == every)
    check("an insertion row, and a row that states no type, are counted "
          "by position",
          cjm.molecules(bam, *t, want="INS") == every
          and cjm.molecules(bam, *t, want=None) == every
          and cjm.molecules(bam, *t, want="") == every)
    got = cjm.molecules(bam, "chr1", 10500, "chr2", 50000, 500, 1, want="TRA")
    check("a junction between two chromosomes is counted by position, "
          "whatever is asked for",
          got == {"split1", "split2"}
          and cjm.molecules(bam, "chr1", 10500, "chr2", 50000, 500, 1,
                            want="DEL") == {"split1", "split2"},
          str(sorted(got)))
    got = cjm.molecules(bam, "chr1", 200000, "chr1", 205000, 500, 1, want="DEL")
    check("the deletion of the first part, asked for as a deletion: the "
          "same two molecules; as an inversion: none",
          got == {"gapped", "delsplit"}
          and cjm.molecules(bam, "chr1", 200000, "chr1", 205000, 500, 1,
                            want="INV") == set(), str(sorted(got)))
    check("the sign of an alignment at a breakend: + where it ends, - "
          "where it starts, none away from it",
          cjm.end_signs(398000, 400000, 400000, 500) == {"+"}
          and cjm.end_signs(400000, 402000, 400000, 500) == {"-"}
          and cjm.end_signs(390000, 392000, 400000, 500) == set())
    check("an alignment shorter than the window, with both ends near the "
          "breakend: the sign of the nearer end; both only when equally near",
          cjm.end_signs(399600, 400010, 400000, 500) == {"+"}
          and cjm.end_signs(399990, 400400, 400000, 500) == {"-"}
          and cjm.end_signs(399900, 400100, 400000, 500) == {"+", "-"})

    print("Callers of a junction")
    rows = [row(callers="Severus"),
            row(pos_a=10510, pos_b=49990, callers="Sniffles,CuteSV"),
            row(pos_a=10500, pos_b=50300, callers="CuteSV"),
            row(chrom_a="chr2", pos_a=50000, chrom_b="chr1", pos_b=10500,
                callers="unknown")]
    united = cjm.unite_callers(rows, 200)
    check("rows within the tolerance on both breakends, either "
          "orientation: callers united, in a fixed order",
          united[0] == united[1] == united[3] == "Sniffles,CuteSV,Severus",
          str(united))
    check("a row further away keeps its own callers; 'unknown' is no caller",
          united[2] == "CuteSV", str(united))
    same = dict(chrom_a="chr2", pos_a=400000, chrom_b="chr2", pos_b=420000)
    rows = [row(sv_type="DEL", strands="+-", callers="Sniffles,CuteSV", **same),
            row(sv_type="INV", strands="++", callers="SAVANA", **same),
            row(sv_type="DEL", strands="+-", callers="Severus",
                **dict(same, pos_a=400050)),
            row(sv_type="INS", strands="+-", callers="CuteSV", **same),
            row(sv_type="INV", strands="--", callers="Severus", **same),
            row(sv_type="BND", strands="", callers="Sniffles", **same)]
    united = cjm.unite_callers(rows, 200)
    check("by position alone, rows of every type at the same two ends "
          "are one junction",
          len(set(united)) == 1
          and united[0] == "Sniffles,CuteSV,Severus,SAVANA", str(united))
    united = cjm.unite_callers(rows, 200, by_type=True)
    check("by type, the two deletion rows are one junction and show each "
          "other's callers",
          united[0] == united[2] == "Sniffles,CuteSV,Severus", str(united))
    check("... the two inversion rows are one junction, in either "
          "orientation", united[1] == united[4] == "Severus,SAVANA",
          str(united))
    check("... the insertion row and the row that states no type keep "
          "their own callers",
          united[3] == "CuteSV" and united[5] == "Sniffles", str(united))
    check("a row is read by its orientation before its label: a row "
          "labelled an inversion with the strands of a deletion is a "
          "deletion",
          cjm.row_class(row(sv_type="INV", strands="+-", **same)) == "DEL"
          and cjm.row_class(row(sv_type="DEL", strands="", **same)) == "DEL"
          and cjm.row_class(row(sv_type="TRA", strands="++")) == "TRA"
          and cjm.row_class(row(sv_type="", strands="", **same)) == "")

    print("Describing the support (nothing is gated)")

    def text(n, callers, counted, unit="molecule", tail=""):
        names = callers.split(",")
        return (f"{n} {unit}{'' if n == 1 else 's'}{tail}; {len(names)} "
                f"caller{'' if len(names) == 1 else 's'} "
                f"({', '.join(names)}); {counted} counted for the default "
                f"view")

    r = row(junction_callers="Sniffles,Severus", support_molecules=2)
    ev, dv = floor.decide(r, RULES)
    check("2 molecules, 2 callers: described, not in the default view",
          (ev, dv) == (text(2, "Sniffles,Severus", 2), "no"), ev)
    check("... and the row's reportable is not touched",
          r["reportable"] == "yes" and "default_view" not in r, str(r))
    ev, dv = floor.decide(row(junction_callers="Severus",
                              support_molecules=9), RULES)
    check("9 molecules, 1 caller: not in the default view",
          (ev, dv) == (text(9, "Severus", 1), "no"), ev)
    ev, dv = floor.decide(row(junction_callers="Sniffles,Severus",
                              support_molecules=3), RULES)
    check("3 molecules, 2 callers: in the default view",
          (ev, dv) == (text(3, "Sniffles,Severus", 2), "yes"), ev)
    ev, dv = floor.decide(row(junction_callers="Severus",
                              support_molecules=1), RULES)
    check("1 molecule: singular, not in the default view",
          (ev, dv) == ("1 molecule; 1 caller (Severus); 1 counted for the "
                       "default view", "no"), ev)
    ev, dv = floor.decide(row(junction_callers="Sniffles,SAVANA",
                              support_molecules=9), RULES)
    check("Sniffles and SAVANA: both named, 1 counted, not in the default "
          "view", (ev, dv) == (text(9, "Sniffles,SAVANA", 1), "no"), ev)
    ev, dv = floor.decide(row(junction_callers="Sniffles,Severus,SAVANA",
                              support_molecules=9), RULES)
    check("with Severus as well: 2 counted, in the default view",
          (ev, dv) == (text(9, "Sniffles,Severus,SAVANA", 2), "yes"), ev)
    ev, dv = floor.decide(row(reportable="no"), RULES)
    check("a row that was not reportable: both columns empty",
          (ev, dv) == ("", ""), ev)
    try:
        floor.decide(row(junction_callers="Severus", support_molecules=""),
                     RULES)
        ok = False
    except floor.FloorError:
        ok = True
    check("a reportable row, not counted, no stand-in: error", ok)
    ev, dv = floor.decide(row(junction_callers="Sniffles,Severus",
                              support_molecules="", reads_standing_in=4),
                          RULES, reads_as_molecules=True)
    check("reads standing in for molecules: the text says so",
          (ev, dv) == (text(4, "Sniffles,Severus", 2, "read",
                            " (no alignments)"), "yes"), ev)
    reads = floor.junction_reads(
        [row(support_reads=2), row(pos_a=10510, support_reads=5),
         row(pos_b=50300, support_reads=9)], 200)
    check("the stand-in is the largest read count among the rows of the "
          "junction", reads == [5, 5, 9], str(reads))

    print("The rules table")
    try:
        real = evidence_rules.load(ASSETS / "al_evidence_rules.tsv")
        ok = set(real) - set(evidence_rules.OPTIONAL) == set(RULES)
    except evidence_rules.RulesError as exc:
        ok, real = False, str(exc)
    check("the repository's table loads and has every rule", ok, str(real))
    # A rule that only some steps need: the table is read with it and
    # without it, and the step that needs it stops when it is not there.
    check("the rules that only some steps need are no rule every step needs",
          not set(evidence_rules.OPTIONAL) & set(evidence_rules.REQUIRED)
          and "igv_open_flank_bp" in evidence_rules.OPTIONAL)
    check("the repository's table holds the bases an IGV page opens with",
          isinstance(real, dict) and isinstance(real.get("igv_open_flank_bp"), int)
          and real["igv_open_flank_bp"] > 0, str(real))
    path = root / "rules_with_optional.tsv"
    write_rules(path, RULES, "igv_open_flank_bp\t250\t\t\n")
    with_it = evidence_rules.load(path)
    check("a table with such a rule is read, and the rule with it",
          with_it.get("igv_open_flank_bp") == 250
          and evidence_rules.needed(with_it, "igv_open_flank_bp") == 250
          and {k: v for k, v in with_it.items() if k != "igv_open_flank_bp"} == RULES,
          str(with_it))
    path = root / "rules_without_optional.tsv"
    write_rules(path, RULES)
    without_it = evidence_rules.load(path)
    try:
        evidence_rules.needed(without_it, "igv_open_flank_bp", path)
        ok = False
    except evidence_rules.RulesError as exc:
        ok = "no rule 'igv_open_flank_bp'" in str(exc)
    check("a table without it is read as before, and the step that needs the rule stops",
          without_it == RULES and ok, str(without_it))
    bad = {
        "missing": ({k: v for k, v in RULES.items() if k != "min_callers"}, ""),
        "repeated": (RULES, "min_callers\t3\t\t\n"),
        "unknown": (RULES, "min_reads\t3\t\t\n"),
        "not a number": (dict(RULES, min_molecules="three"), ""),
        "below zero": (dict(RULES, min_molecules=-1), ""),
        "retired": (RULES, "named_gene_distance_bp\t100000\t\t\n"),
    }
    for what, (rules, extra) in bad.items():
        path = root / f"rules_{what.replace(' ', '_')}.tsv"
        write_rules(path, rules, extra)
        try:
            evidence_rules.load(path)
            ok = False
        except evidence_rules.RulesError:
            ok = True
        check(f"a rule {what}: error", ok)

    print("The two scripts on a table")
    rules_path = root / "rules.tsv"
    write_rules(rules_path)
    table = [row(sv_id="a", callers="Severus"),
             row(sv_id="b", pos_a=10510, callers="Sniffles"),
             row(sv_id="c", chrom_a="chr1", pos_a=200000, chrom_b="chr1",
                 pos_b=205000, callers="Sniffles,CuteSV"),
             row(sv_id="d", pos_a=700000, pos_b=700000, reportable="no"),
             row(sv_id="e", pos_a=600000, pos_b=600000)]
    write_table(root / "in.tsv", table)
    p1 = subprocess.run([sys.executable, str(REPO / "bin" / "count_junction_molecules.py"),
                         "--table", str(root / "in.tsv"), "--bam", str(bam_path),
                         "--rules", str(rules_path),
                         "--output", str(root / "counted.tsv")],
                        capture_output=True, text=True)
    p2 = subprocess.run([sys.executable, str(REPO / "bin" / "describe_junction_evidence.py"),
                         "--table", str(root / "counted.tsv"),
                         "--rules", str(rules_path),
                         "--output", str(root / "out.tsv")],
                        capture_output=True, text=True)
    out = {r["sv_id"]: r for r in read_table(root / "out.tsv")} \
        if p1.returncode == 0 and p2.returncode == 0 else {}
    # Lines beginning with # at the head of the table (statements about its
    # columns, written by a step before these two) are carried.
    head = "# a statement about a column\n# and a second line\n"
    (root / "in_noted.tsv").write_text(head + (root / "in.tsv").read_text())
    q1 = subprocess.run([sys.executable, str(REPO / "bin" / "count_junction_molecules.py"),
                         "--table", str(root / "in_noted.tsv"), "--bam", str(bam_path),
                         "--rules", str(rules_path),
                         "--output", str(root / "counted_noted.tsv")],
                        capture_output=True, text=True)
    q2 = subprocess.run([sys.executable, str(REPO / "bin" / "describe_junction_evidence.py"),
                         "--table", str(root / "counted_noted.tsv"),
                         "--rules", str(rules_path),
                         "--output", str(root / "out_noted.tsv")],
                        capture_output=True, text=True)
    check("lines beginning with # at the head of the table are carried through both scripts; "
          "the rows are what they are without them",
          q1.returncode == 0 and q2.returncode == 0 and p1.returncode == 0 and p2.returncode == 0
          and (root / "out_noted.tsv").read_text() == head + (root / "out.tsv").read_text(),
          q1.stderr + q2.stderr)
    check("count, then describe: every row kept, columns added",
          len(out) == 5 and all(c in out["a"] for c in
                                ("junction_callers", "support_molecules",
                                 "evidence", "default_view")),
          p1.stderr + p2.stderr)
    if out:
        check("2 molecules from 2 united callers: reportable, described, "
              "not in the default view",
              out["a"]["evidence"].startswith("2 molecules; 2 callers (")
              and out["a"]["evidence"].endswith("2 counted for the default "
                                                "view")
              and out["a"]["reportable"] == "yes"
              and out["a"]["default_view"] == "no"
              and out["b"]["evidence"] == out["a"]["evidence"],
              str(out["a"]))
        check("the deletion row, 2 molecules: reportable, not in the "
              "default view",
              out["c"]["support_molecules"] == "2"
              and out["c"]["reportable"] == "yes"
              and out["c"]["default_view"] == "no", str(out["c"]))
        check("a row that was not reportable is not counted and not "
              "described; a reportable row with no molecule stays "
              "reportable",
              out["d"]["support_molecules"] == "" and out["d"]["evidence"] == ""
              and out["d"]["default_view"] == ""
              and out["d"]["reportable"] == "no"
              and out["e"]["reportable"] == "yes"
              and out["e"]["default_view"] == "no",
              f"{out['d']} {out['e']}")
        check("reportable is what the table came in with, row for row",
              [out[r["sv_id"]]["reportable"] for r in table]
              == [r["reportable"] for r in table])
    p = subprocess.run([sys.executable, str(REPO / "bin" / "count_junction_molecules.py"),
                        "--table", str(root / "in.tsv"),
                        "--rules", str(rules_path),
                        "--output", str(root / "nobam.tsv")],
                       capture_output=True, text=True)
    p2 = subprocess.run([sys.executable, str(REPO / "bin" / "describe_junction_evidence.py"),
                         "--table", str(root / "nobam.tsv"),
                         "--rules", str(rules_path),
                         "--output", str(root / "nobam_out.tsv")],
                        capture_output=True, text=True)
    check("without a BAM nothing is counted, and the description is "
          "refused", p.returncode == 0 and p2.returncode == 1
          and not (root / "nobam_out.tsv").exists(), p2.stderr)
    typed = [row(sv_id="del", sv_type="DEL", strands="+-", callers="Sniffles,CuteSV", **same),
             row(sv_id="inv", sv_type="INV", strands="++", callers="SAVANA", **same),
             row(sv_id="dup", sv_type="DUP", strands="-+", callers="Severus", **same),
             row(sv_id="ins", sv_type="INS", strands="+-", callers="CuteSV", **same),
             row(sv_id="tra", sv_type="TRA", strands="++", callers="Severus")]
    write_table(root / "typed.tsv", typed)
    counted = {}
    for name, option in (("position", []), ("type", ["--by-type"])):
        p = subprocess.run([sys.executable, str(REPO / "bin" / "count_junction_molecules.py"),
                            "--table", str(root / "typed.tsv"), "--bam", str(bam_path),
                            "--rules", str(rules_path),
                            "--output", str(root / f"typed_{name}.tsv")] + option,
                           capture_output=True, text=True)
        counted[name] = ({r["sv_id"]: (r["support_molecules"], r["junction_callers"])
                          for r in read_table(root / f"typed_{name}.tsv")}
                         if p.returncode == 0 else {"error": p.stderr})
    check("the script without the option: the four rows at the same ends "
          "share one count and one list of callers",
          {counted["position"].get(k) for k in ("del", "inv", "dup", "ins")}
          == {("5", "Sniffles,CuteSV,Severus,SAVANA")}, str(counted["position"]))
    check("the script with --by-type: each row its own molecules and its "
          "own callers",
          counted["type"].get("del") == ("2", "Sniffles,CuteSV")
          and counted["type"].get("inv") == ("2", "SAVANA")
          and counted["type"].get("dup") == ("1", "Severus")
          and counted["type"].get("ins") == ("5", "CuteSV"), str(counted["type"]))
    check("... and a row between two chromosomes is what it was",
          counted["type"].get("tra") == counted["position"].get("tra")
          == ("2", "Severus"), str(counted["type"]))

    print("What the annotator leaves alone")
    p = Panel(ann, "ANY")
    rules = evidence_rules.load(ASSETS / "al_evidence_rules.tsv")
    windows = ann.load_anchor_windows(ASSETS / "aWGS_AL_v2_anchor_windows.tsv")
    lesions = ann.load_lesion_targets(ASSETS / "al_lesion_targets.tsv", "ANY")

    def annotate(sv_type, a, b, strands=None, use_windows=True, panel=p,
                 fallback=rules["named_gene_fallback_bp"]):
        """As the pipeline annotates a panel with evidence rules; with
        fallback=None, as it annotates every other panel."""
        rec = ann.SvRecord(chrom=a[0], pos=a[1], sv_id="synthetic",
                           sv_type=sv_type, mate_chrom=b[0], mate_pos=b[1],
                           filt="PASS",
                           info={"STRANDS": strands} if strands else {},
                           callers=["Severus"], support="9")
        rows = ann.annotate([rec], panel.panel, panel.dic, panel.anchors,
                            "synthetic", panel.cyto, panel.name,
                            gene_model=panel.model, lesion_targets=lesions,
                            windows=windows if use_windows else None,
                            named_fallback_bp=fallback)
        if len(rows) != 1:
            raise SystemExit(f"test setup: expected one row, got {len(rows)}")
        return rows[0]

    def described(r, molecules, callers):
        r = dict(r, junction_callers=callers, support_molecules=str(molecules))
        (r["evidence"], r["default_view"],
         r["default_view_reason"]) = floor.decide_with_reason(r, rules)
        return r

    def shown(f):
        return (f"{f['reportable']} | {f['default_view']} | "
                f"{f['default_view_reason']} | {f.get('named_near_gene')} | "
                f"{f.get('named_near_basis')} | {f['evidence']}")

    def view(f):
        return f["default_view"], f["default_view_reason"]

    waived = "named near its gene: caller condition waived"
    too_few = "named near its gene: molecules below the default view"

    # The row is named in words and the dictionary gives its type for this
    # panel: a deletion (expected_junction, laboratory, 24 Dec 2026).
    r = annotate("DEL", p.inside("P2RY8"), p.outside("CRLF2", 3524))
    f = described(r, 9, "Severus")
    check("P2RY8 with a breakend 3,524 bp outside CRLF2: named 'PAR1 "
          "deletion', reportable, at its genes within the fallback; 9 "
          "molecules from 1 caller are in the default view, the caller "
          "condition waived",
          r["known_pair"] == "PAR1 deletion" and f["reportable"] == "yes"
          and r["named_near_gene"] == "yes"
          and r["named_near_basis"] == ("in P2RY8; 3524 bp from CRLF2 (no "
                                        "window: limit 100000 bp)")
          and view(f) == ("yes", waived),
          f"{r['known_pair']} | {shown(f)}")
    r = annotate("DEL", p.inside("P2RY8"), p.outside("CRLF2", 3524),
                 fallback=3000)
    f = described(r, 9, "Severus")
    check("... with a fallback of 3,000 bp it is not at its genes, and not "
          "in the default view",
          r["named_near_gene"] == "no" and "limit 3000 bp" in r["named_near_basis"]
          and view(f) == ("no", "support below the default view"), shown(f))
    r = annotate("INV", p.inside("P2RY8"), p.outside("CRLF2", 3524))
    f = described(r, 9, "Severus")
    check("... and an inversion call at the same place keeps the name and "
          "is reviewed, because the row expects a deletion on this panel: "
          "the caller condition is not waived for it",
          r["known_pair"] == "PAR1 deletion" and r["tier"] == "review"
          and r["match_quality"] == "type_mismatch"
          and view(f)[0] == "no" and view(f)[1] != waived,
          f"{r['known_pair']} | {r['tier']} | {shown(f)}")

    r = annotate("TRA", p.inside("PRDM16"), p.outside("ETV6", 643308))
    f = described(r, 2, "Sniffles,CuteSV,Severus")
    check("PRDM16 with the ETV6 interval 643,308 bp from ETV6: named, "
          "reportable, not at its genes; at 2 molecules not shown at the "
          "default view, shown when the filter is lowered",
          r["known_pair"] == "t(1;12)(p36;p13)" and f["reportable"] == "yes"
          and r["named_near_gene"] == "no"
          and "643308 bp from ETV6 (no window: limit 100000 bp)" in r["named_near_basis"]
          and view(f) == ("no", "support below the default view")
          and f["evidence"].startswith("2 molecules; 3 callers"),
          f"{r['known_pair']} | {shown(f)}")

    r = annotate("DEL", p.inside("PAN3"), p.outside("FLT3", 1216, towards="PAN3"),
                 strands="+-")
    check("PAN3 to 1,216 bp outside FLT3, a deletion: named, reportable",
          r["known_pair"] == "del(13)(q12.2q12.2), FLT3 to PAN3"
          and r["reportable"] == "yes", f"{r['known_pair']}")

    named = annotate("TRA", p.inside("RUNX1"), p.inside("RUNX1T1"))
    f = described(named, 2, "Severus")
    check("a named junction with both breakends in the genes, 2 molecules "
          "from 1 caller: reportable, not in the default view, and the "
          "reason says molecules",
          named["known_pair"] != "" and f["reportable"] == "yes"
          and named["named_near_gene"] == "yes"
          and named["named_near_basis"] == "in RUNX1; in RUNX1T1"
          and view(f) == ("no", too_few),
          f"{named['known_pair']} | {shown(f)}")
    f = described(named, 3, "Severus")
    check("... 3 molecules from 1 caller: in the default view, the caller "
          "condition waived", view(f) == ("yes", waived), shown(f))

    r = annotate("INV", p.inside("GATA2"), p.outside("MECOM", 118000),
                 strands="++")
    check("GATA2 with a breakend 118 kb outside the EVI1 span, in the "
          "MECOM window: named, reportable, at its genes by the window and "
          "not by the fallback",
          r["known_pair"].startswith("inv(3)(q21.3q26.2)")
          and r["reportable"] == "yes" and r["named_near_gene"] == "yes"
          and "bp from MECOM (its window: 500000 bp)" in r["named_near_basis"]
          and "limit" not in r["named_near_basis"].split("; ")[1],
          f"{r['known_pair']} | {r['named_near_gene']} | {r['named_near_basis']}")
    f = described(r, 43, "Sniffles,Severus")
    check("that junction with 43 molecules from 2 callers: in the default "
          "view, by support and by the name",
          f["reportable"] == "yes"
          and view(f) == ("yes", "support; named near its gene"), shown(f))
    f = described(r, 2, "Sniffles,CuteSV,Severus")
    check("that junction with 2 molecules from 3 callers: reportable, not "
          "in the default view; its window does not waive the molecules",
          f["reportable"] == "yes"
          and view(f) == ("no", too_few), shown(f))

    off_panel = ("chr4", 120000000)
    if ann.region_for(*off_panel, p.panel) is not None:
        raise SystemExit("test setup: chr4:120,000,000 is on the panel now")
    r = annotate("TRA", p.inside("MYC"), off_panel)
    check("an anchor only: reportable",
          r["known_pair"] == "" and r["anchor"] == "MYC"
          and r["reportable"] == "yes", f"{r['known_pair']} | {r['anchor']}")
    f = described(r, 2, "Severus")
    check("... 2 molecules from 1 caller: reportable, no name to measure, "
          "not in the default view",
          f["reportable"] == "yes"
          and (r["named_near_gene"], r["named_near_basis"])
          == ("not applicable", "not applicable")
          and view(f) == ("no", "support below the default view"), shown(f))
    f = described(r, 3, "Sniffles,Severus")
    check("... 3 molecules from 2 callers: in the default view by support",
          view(f) == ("yes", "support"), shown(f))
    f = described(r, 9, "Sniffles,SAVANA")
    check("... 9 molecules from Sniffles and SAVANA: SAVANA is not counted "
          "for the default view", f["default_view"] == "no"
          and "1 counted" in f["evidence"], shown(f))

    f = described(named, 2, "SAVANA")
    check("a named junction called by SAVANA alone, 2 molecules: "
          "reportable, not in the default view, 0 counted",
          f["reportable"] == "yes"
          and view(f) == ("no", too_few)
          and "0 counted" in f["evidence"], shown(f))
    f = described(named, 3, "SAVANA")
    check("... 3 molecules: in the default view, the caller condition "
          "waived, 0 counted",
          view(f) == ("yes", waived) and "0 counted" in f["evidence"],
          shown(f))
    check("SURVIVOR's vector: 1011 is Sniffles, Severus, SAVANA; 101 is "
          "Sniffles, Severus",
          ann.infer_callers({"SUPP_VEC": "1011"}) == ["Sniffles", "Severus", "SAVANA"]
          and ann.infer_callers({"SUPP_VEC": "101"}) == ["Sniffles", "Severus"])

    band_row = next((e.row for e in p.dic if e.band_b
                     and e.row["partner_a"] == "BCL11B"), None)
    if band_row is None:
        raise SystemExit("test setup: no BCL11B row with a partner band")
    band_point = None
    chrom = "chr" + band_row["partner_b_band"].split("q")[0].split("p")[0]
    for pos in range(1000000, 180000000, 250000):
        b = p.cyto.band_for(chrom, pos)
        if b and (chrom[3:] + b) == band_row["partner_b_band"] \
                and ann.region_for(chrom, pos, p.panel) is None:
            band_point = (chrom, pos)
            break
    if band_point is None:
        raise SystemExit("test setup: no off-panel point in "
                         + band_row["partner_b_band"])
    r = annotate("TRA", p.inside("BCL11B"), band_point)
    band_basis = (f"in BCL11B; in band {r['band_b']} (partner matched by "
                  f"band {band_row['partner_b_band']}, not by gene)")
    check("a partner matched by band: named, reportable, flagged, and at "
          "its genes by the gene on one side and the band on the other",
          r["known_pair"] == band_row["name"] and r["reportable"] == "yes"
          and r["match_flag"] == ann.BAND_FLAG
          and (r["named_near_gene"], r["named_near_basis"])
          == ("yes", band_basis),
          f"{r['known_pair']} | {r['reportable']} | {r['match_flag']} | "
          f"{r['named_near_gene']} | {r['named_near_basis']}")
    f = described(r, 2, "Sniffles,CuteSV,Severus")
    f2 = described(r, 26, "Sniffles,CuteSV,Severus,SAVANA")
    f3 = described(r, 26, "Severus")
    check("... not in the default view at 2 molecules, in it at 26 from 4 "
          "callers by support and name, and at 26 from 1 caller with the "
          "caller condition waived",
          view(f) == ("no", too_few)
          and view(f2) == ("yes", "support; named near its gene")
          and view(f3) == ("yes", waived),
          f"{shown(f)} || {shown(f2)} || {shown(f3)}")

    inv_row = next((e.row for e in p.dic
                    if e.row["name"].startswith("inv(") and "/" not in e.row["name"]
                    and e.row["partner_a"] in p.genes
                    and e.row["partner_b"] in p.genes
                    and not (e.row.get("min_span_bp") or "").strip()), None)
    if inv_row is None:
        raise SystemExit("test setup: no dictionary row named as an "
                         "inversion with both genes in the model")
    lo, hi = sorted((p.inside(inv_row["partner_a"]),
                     p.inside(inv_row["partner_b"])))
    r = annotate("DEL", lo, hi, strands="+-")
    f = described(r, 9, "Severus")
    f2 = described(r, 9, "Sniffles,Severus")
    check("a deletion between two genes whose name is an inversion: named, "
          "at its genes, type mismatch; 9 molecules from 1 caller are not "
          "in the default view and the reason says nothing was waived; "
          "from 2 callers it is in by support",
          r["known_pair"] == inv_row["name"]
          and r["match_quality"] == "type_mismatch"
          and r["named_near_gene"] == "yes"
          and view(f) == ("no", "named near its gene, call type differs "
                                "from the name: caller condition not waived")
          and view(f2) == ("yes", "support; named near its gene"),
          f"{r['known_pair']} | {r['match_quality']} | {shown(f)} || {shown(f2)}")

    g = p.genes["CDKN2A"]
    r = annotate("DEL", (g.chrom, g.start - 5000), (g.chrom, g.end + 5000),
                 strands="+-")
    check("a lesion-table deletion: the label says 'fraction of gene "
          "deleted', not a bare percentage",
          "(fraction of gene deleted " in r["lesion"]
          and "of gene)" not in r["lesion"], r["lesion"])
    check("a lesion-table deletion: reportable, no name to measure",
          r["lesion"] != "" and r["reportable"] == "yes"
          and (r["named_near_gene"] == "not applicable" or r["known_pair"]),
          f"{r['lesion']} | {r['named_near_gene']}")

    legacy = Panel(ann, "ALL", bed="ALL_panel_t2t_chr.bed",
                   genes="ALL_gene_model_t2t.bed", name="ALL")
    r2 = annotate("TRA", legacy.inside("MYC"), off_panel, use_windows=False,
                  panel=legacy, fallback=None)
    check("no row of the annotator carries a floor column, on either "
          "panel, and the table has none",
          "floor" not in r and "floor" not in r2
          and r2["reportable"] == "yes"
          and not [c for c in ann.COLUMNS if "floor" in c], f"{r2}")
    r3 = annotate("TRA", p.inside("RUNX1"), p.inside("RUNX1T1"), fallback=None)
    f3 = described(r3, 2, "Severus")
    check("without the rules no row carries the two columns, on either "
          "panel, the table has neither, and a named junction is in the "
          "default view by its support only",
          not [c for c in ann.NEAR_COLUMNS if c in r2 or c in r3
               or c in ann.COLUMNS]
          and view(f3) == ("no", "support below the default view"),
          f"{sorted(set(r3) - set(ann.COLUMNS))} | {view(f3)}")

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
