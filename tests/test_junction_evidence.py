#!/usr/bin/env python3
"""
test_junction_evidence.py

Tests the support floor of aWGS_AL_v2: bin/count_junction_molecules.py,
bin/apply_evidence_floor.py, bin/evidence_rules.py and the decision
bin/annotate_al_fusions.py makes on which rows the floor applies to.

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
Applying the floor
------------------
 14. below on molecules; below on callers              listed, reportable no
 15. at the floor                                      reportable yes
 16. exempt                                            reportable yes, basis
 17. a row that was not reportable                     untouched
 18. a reportable row without a floor decision         error
 19. under the floor, not counted, no stand-in         error
 20. reads standing in for molecules                   said in the text
The rules table
---------------
 21. the repository's table                            loads
 22. a rule missing, repeated, unknown, not a number   error
The two scripts on a table
--------------------------
 23. count, then floor                                 columns added, no row
                                                       lost
Which rows the floor applies to (aWGS_AL_v2, the repository's assets)
---------------------------------------------------------------------
 24. P2RY8 with a breakend 3,524 bp outside CRLF2      named, exempt; 9 reads
     (the P2RY8::CRLF2 case's geometry)                from 1 caller reported
 25. PRDM16 with the ETV6 interval, 643,308 bp from    named, floor applies,
     ETV6 (row B07's geometry)                         distance shown; 2
                                                       molecules: listed, not
                                                       reportable
 26. PAN3 to 1,216 bp outside FLT3, a deletion         named, exempt
 26b. both breakends in the PAR1 flank, each 40 kb     exempt, in either
     from a different partner                          order of the breakends
 27. a named junction, both breakends in the genes,    exempt, reported
     2 molecules
 28. GATA2 with a breakend 118 kb outside the EVI1     named, floor applies;
     span, inside the MECOM window                     reported at 43
                                                       molecules, listed at 2
 29. the same breakend with the window file withheld   floor applies
 30. an anchor only, 2 molecules from 1 caller         listed, not reportable
 31. the same at 3 molecules from 2 callers            reportable
 32. a partner matched by band                         floor applies
 33. a lesion-table deletion                           exempt
 34. without the rules (the legacy panels)             both columns empty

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
import apply_evidence_floor as floor  # noqa: E402
import count_junction_molecules as cjm  # noqa: E402
import evidence_rules  # noqa: E402
from test_fusion_labels import Panel  # noqa: E402

PASSES = 0
FAILURES = []
RULES_HEADER = "rule\tvalue\tunit\tmeaning\n"
RULES = {"min_molecules": 3, "min_callers": 2,
         "callers_counted": ("sniffles", "cutesv", "severus"),
         "named_gene_distance_bp": 100000, "molecule_window_bp": 500,
         "molecule_min_mapq": 1, "junction_tolerance_bp": 200}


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
    pysam.sort("-o", str(path), unsorted)
    pysam.index(str(path))
    Path(unsorted).unlink()


def row(**kw):
    r = {"sv_id": "x", "chrom_a": "chr1", "pos_a": "10500", "chrom_b": "chr2",
         "pos_b": "50000", "callers": "Severus", "reportable": "yes",
         "support_reads": "2", "floor": "applies",
         "floor_basis": "anchor only"}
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
        return list(csv.DictReader(fh, delimiter="\t"))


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

    print("Applying the floor")
    ev, rep = floor.decide(row(junction_callers="Sniffles,Severus",
                               support_molecules=2), RULES)
    check("2 molecules, 2 callers: below floor, reportable no",
          (ev, rep) == ("below floor: 2 molecules, 2 callers", "no"), ev)
    ev, rep = floor.decide(row(junction_callers="Severus",
                               support_molecules=9), RULES)
    check("9 molecules, 1 caller: below floor, reportable no",
          (ev, rep) == ("below floor: 9 molecules, 1 caller", "no"), ev)
    ev, rep = floor.decide(row(junction_callers="Sniffles,Severus",
                               support_molecules=3), RULES)
    check("3 molecules, 2 callers: at floor, reportable yes",
          (ev, rep) == ("at floor: 3 molecules, 2 callers", "yes"), ev)
    ev, rep = floor.decide(row(floor="exempt", floor_basis="named; near",
                               junction_callers="Severus",
                               support_molecules=1), RULES)
    check("exempt: reportable yes whatever the support, basis shown",
          (ev, rep) == ("exempt: named; near", "yes"), ev)
    ev, rep = floor.decide(row(reportable="no", floor="", floor_basis=""),
                           RULES)
    check("a row that was not reportable: untouched",
          (ev, rep) == ("", "no"), ev)
    try:
        floor.decide(row(floor=""), RULES)
        ok = False
    except floor.FloorError:
        ok = True
    check("a reportable row without a floor decision: error", ok)
    try:
        floor.decide(row(junction_callers="Severus", support_molecules=""),
                     RULES)
        ok = False
    except floor.FloorError:
        ok = True
    check("under the floor, not counted, no stand-in: error", ok)
    ev, rep = floor.decide(row(junction_callers="Sniffles,Severus",
                               support_molecules="", junction_reads=4),
                           RULES, reads_as_molecules=True)
    check("reads standing in for molecules: the text says so",
          (ev, rep) == ("at floor: 4 reads, 2 callers (no alignments)",
                        "yes"), ev)
    reads = floor.junction_reads(
        [row(support_reads=2), row(pos_a=10510, support_reads=5),
         row(pos_b=50300, support_reads=9)], 200)
    check("the stand-in is the largest read count among the rows of the "
          "junction", reads == [5, 5, 9], str(reads))

    print("The rules table")
    try:
        real = evidence_rules.load(ASSETS / "al_evidence_rules.tsv")
        ok = set(real) == set(RULES)
    except evidence_rules.RulesError as exc:
        ok, real = False, str(exc)
    check("the repository's table loads and has every rule", ok, str(real))
    bad = {
        "missing": ({k: v for k, v in RULES.items() if k != "min_callers"}, ""),
        "repeated": (RULES, "min_callers\t3\t\t\n"),
        "unknown": (RULES, "min_reads\t3\t\t\n"),
        "not a number": (dict(RULES, min_molecules="three"), ""),
        "below zero": (dict(RULES, min_molecules=-1), ""),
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
             row(sv_id="d", pos_a=700000, pos_b=700000, reportable="no",
                 floor="", floor_basis=""),
             row(sv_id="e", floor="exempt", floor_basis="lesion-table "
                 "deletion", pos_a=600000, pos_b=600000)]
    write_table(root / "in.tsv", table)
    p1 = subprocess.run([sys.executable, str(REPO / "bin" / "count_junction_molecules.py"),
                         "--table", str(root / "in.tsv"), "--bam", str(bam_path),
                         "--rules", str(rules_path),
                         "--output", str(root / "counted.tsv")],
                        capture_output=True, text=True)
    p2 = subprocess.run([sys.executable, str(REPO / "bin" / "apply_evidence_floor.py"),
                         "--table", str(root / "counted.tsv"),
                         "--rules", str(rules_path),
                         "--output", str(root / "out.tsv")],
                        capture_output=True, text=True)
    out = {r["sv_id"]: r for r in read_table(root / "out.tsv")} \
        if p1.returncode == 0 and p2.returncode == 0 else {}
    check("count, then floor: every row kept, columns added",
          len(out) == 5 and all(c in out["a"] for c in
                                ("junction_callers", "support_molecules",
                                 "evidence")),
          p1.stderr + p2.stderr)
    if out:
        check("2 molecules from 2 united callers: listed, not reportable",
              out["a"]["evidence"] == "below floor: 2 molecules, 2 callers"
              and out["a"]["reportable"] == "no"
              and out["b"]["evidence"] == out["a"]["evidence"],
              str(out["a"]))
        check("the deletion row, 2 molecules: below floor",
              out["c"]["support_molecules"] == "2"
              and out["c"]["reportable"] == "no", str(out["c"]))
        check("a row that was not reportable is not counted; an exempt row "
              "stays reportable",
              out["d"]["support_molecules"] == "" and out["d"]["evidence"] == ""
              and out["e"]["reportable"] == "yes"
              and out["e"]["evidence"] == "exempt: lesion-table deletion",
              f"{out['d']} {out['e']}")
    p = subprocess.run([sys.executable, str(REPO / "bin" / "count_junction_molecules.py"),
                        "--table", str(root / "in.tsv"),
                        "--rules", str(rules_path),
                        "--output", str(root / "nobam.tsv")],
                       capture_output=True, text=True)
    p2 = subprocess.run([sys.executable, str(REPO / "bin" / "apply_evidence_floor.py"),
                         "--table", str(root / "nobam.tsv"),
                         "--rules", str(rules_path),
                         "--output", str(root / "nobam_out.tsv")],
                        capture_output=True, text=True)
    check("without a BAM nothing is counted, and the floor refuses the "
          "table", p.returncode == 0 and p2.returncode == 1
          and not (root / "nobam_out.tsv").exists(), p2.stderr)

    print("Which rows the floor applies to")
    p = Panel(ann, "ANY")
    rules = evidence_rules.load(ASSETS / "al_evidence_rules.tsv")
    windows = ann.load_anchor_windows(ASSETS / "aWGS_AL_v2_anchor_windows.tsv")
    lesions = ann.load_lesion_targets(ASSETS / "al_lesion_targets.tsv", "ANY")

    def annotate(sv_type, a, b, strands=None, use_rules=True,
                 use_windows=True, panel=p):
        rec = ann.SvRecord(chrom=a[0], pos=a[1], sv_id="synthetic",
                           sv_type=sv_type, mate_chrom=b[0], mate_pos=b[1],
                           filt="PASS",
                           info={"STRANDS": strands} if strands else {},
                           callers=["Severus"], support="9")
        rows = ann.annotate([rec], panel.panel, panel.dic, panel.anchors,
                            "synthetic", panel.cyto, panel.name,
                            gene_model=panel.model, lesion_targets=lesions,
                            windows=windows if use_windows else None,
                            rules=rules if use_rules else None)
        if len(rows) != 1:
            raise SystemExit(f"test setup: expected one row, got {len(rows)}")
        return rows[0]

    def floored(r, molecules, callers):
        r = dict(r, junction_callers=callers, support_molecules=str(molecules))
        r["evidence"], r["reportable"] = floor.decide(r, rules)
        return r

    r = annotate("INV", p.inside("P2RY8"), p.outside("CRLF2", 3524))
    f = floored(r, 9, "Severus")
    check("P2RY8 with a breakend 3,524 bp outside CRLF2: named 'PAR1 "
          "deletion', exempt, reported on 9 molecules from 1 caller",
          r["known_pair"] == "PAR1 deletion" and r["floor"] == "exempt"
          and f["reportable"] == "yes" and f["evidence"].startswith("exempt"),
          f"{r['known_pair']} | {r['floor']} | {r['floor_basis']}")

    r = annotate("INV", p.outside("P2RY8", 40000), p.outside("CRLF2", 40000))
    r_flip = annotate("INV", p.outside("CRLF2", 40000), p.outside("P2RY8", 40000))
    check("both breakends in the PAR1 flank, 40 kb from P2RY8 and from "
          "CRLF2, in either order: each is measured against the nearer "
          "partner, exempt",
          r["known_pair"] == "PAR1 deletion" and r["floor"] == "exempt"
          and r_flip["floor"] == "exempt",
          f"{r['gene_a']} | {r['gene_b']} | {r['floor']} | {r['floor_basis']}"
          f" || {r_flip['floor_basis']}")

    far = p.outside("ETV6", 643308)
    r = annotate("TRA", p.inside("PRDM16"), far)
    f = floored(r, 2, "Sniffles,CuteSV,Severus")
    check("PRDM16 with the ETV6 interval 643,308 bp from ETV6: named, the "
          "floor applies, the distance is shown",
          r["known_pair"] == "t(1;12)(p36;p13)" and r["floor"] == "applies"
          and "ETV6 643308 bp from the breakend" in r["floor_basis"]
          and "limit 100000 bp" in r["floor_basis"],
          f"{r['known_pair']} | {r['floor']} | {r['floor_basis']}")
    check("... and at 2 molecules it is listed, not reportable",
          f["reportable"] == "no"
          and f["evidence"] == "below floor: 2 molecules, 3 callers",
          f["evidence"])

    r = annotate("DEL", p.inside("PAN3"), p.outside("FLT3", 1216, towards="PAN3"),
                 strands="+-")
    check("PAN3 to 1,216 bp outside FLT3, a deletion: named, exempt",
          r["known_pair"] == "del(13)(q12.2q12.2), FLT3 to PAN3"
          and r["floor"] == "exempt",
          f"{r['known_pair']} | {r['floor']} | {r['floor_basis']}")

    r = annotate("TRA", p.inside("RUNX1"), p.inside("RUNX1T1"))
    f = floored(r, 2, "Severus")
    check("a named junction with both breakends in the genes, 2 molecules: "
          "exempt, reported",
          r["known_pair"] != "" and r["floor"] == "exempt"
          and f["reportable"] == "yes", f"{r['known_pair']} | {r['floor']}")

    mecom_far = p.outside("MECOM", 118000)
    r = annotate("INV", p.inside("GATA2"), mecom_far, strands="++")
    check("GATA2 with a breakend 118 kb outside the EVI1 span, in the "
          "MECOM window: named, the floor applies",
          r["known_pair"].startswith("inv(3)(q21.3q26.2)")
          and r["floor"] == "applies"
          and "MECOM 118000 bp from the breakend" in r["floor_basis"],
          f"{r['known_pair']} | {r['floor']} | {r['floor_basis']}")
    f = floored(r, 43, "Sniffles,Severus")
    check("that junction with 43 molecules from 2 callers: reported",
          f["reportable"] == "yes" and f["evidence"].startswith("at floor"),
          f"{f['reportable']} | {f['evidence']}")
    f = floored(r, 2, "Sniffles,CuteSV,Severus")
    check("that junction with 2 molecules from 3 callers: listed, not "
          "reportable",
          f["reportable"] == "no" and f["evidence"].startswith("below floor"),
          f"{f['reportable']} | {f['evidence']}")
    r = annotate("TRA", p.inside("KMT2A"), ("chr4", 120000000))
    f = floored(r, 9, "Sniffles,SAVANA")
    check("an anchor-only junction of 9 molecules from Sniffles and SAVANA: "
          "SAVANA is not counted, 1 caller, listed",
          f["reportable"] == "no"
          and f["evidence"] == "below floor: 9 molecules, 1 caller",
          f"{f['reportable']} | {f['evidence']}")
    f = floored(r, 9, "Sniffles,Severus,SAVANA")
    check("the same with Severus as well: 2 callers, reported",
          f["reportable"] == "yes"
          and f["evidence"] == "at floor: 9 molecules, 2 callers",
          f"{f['reportable']} | {f['evidence']}")
    r2 = annotate("TRA", p.inside("RUNX1"), p.inside("RUNX1T1"))
    f = floored(r2, 2, "SAVANA")
    check("a named, exempt junction called by SAVANA alone: listed, not "
          "reportable",
          r2["floor"] == "exempt" and f["reportable"] == "no"
          and "called only by SAVANA" in f["evidence"],
          f"{r2['floor']} | {f['reportable']} | {f['evidence']}")
    f = floored(r2, 2, "Severus,SAVANA")
    check("the same junction with Severus as well: exempt, reported",
          f["reportable"] == "yes" and f["evidence"].startswith("exempt"),
          f"{f['reportable']} | {f['evidence']}")
    check("SURVIVOR's vector: 1011 is Sniffles, Severus, SAVANA; 101 is "
          "Sniffles, Severus",
          ann.infer_callers({"SUPP_VEC": "1011"}) == ["Sniffles", "Severus", "SAVANA"]
          and ann.infer_callers({"SUPP_VEC": "101"}) == ["Sniffles", "Severus"])

    r = annotate("INV", p.inside("GATA2"), mecom_far, strands="++",
                 use_windows=False)
    check("the same breakend without the windows file: the floor applies",
          r["floor"] == "applies"
          and "MECOM 118000 bp from the breakend" in r["floor_basis"],
          f"{r['floor']} | {r['floor_basis']}")

    off_panel = ("chr4", 120000000)
    if ann.region_for(*off_panel, p.panel) is not None:
        raise SystemExit("test setup: chr4:120,000,000 is on the panel now")
    r = annotate("TRA", p.inside("MYC"), off_panel)
    check("an anchor only: the floor applies, 'anchor only'",
          r["known_pair"] == "" and r["anchor"] == "MYC"
          and r["floor"] == "applies" and r["floor_basis"] == "anchor only",
          f"{r['known_pair']} | {r['anchor']} | {r['floor']}")
    f = floored(r, 2, "Severus")
    check("... 2 molecules from 1 caller: listed, not reportable, reason "
          "shown",
          f["reportable"] == "no"
          and f["evidence"] == "below floor: 2 molecules, 1 caller",
          f["evidence"])
    f = floored(r, 3, "Sniffles,Severus")
    check("... 3 molecules from 2 callers: reportable",
          f["reportable"] == "yes"
          and f["evidence"] == "at floor: 3 molecules, 2 callers",
          f["evidence"])

    band_row = next((e.row for e in p.dic if e.band_b
                     and e.row["partner_a"] == "BCL11B"), None)
    if band_row is None:
        raise SystemExit("test setup: no BCL11B row with a partner band")
    band_point = None
    for pos in range(1000000, 180000000, 250000):
        b = p.cyto.band_for("chr" + band_row["partner_b_band"].split("q")[0].split("p")[0], pos)
        chrom = "chr" + band_row["partner_b_band"].split("q")[0].split("p")[0]
        if b and (chrom[3:] + b) == band_row["partner_b_band"] \
                and ann.region_for(chrom, pos, p.panel) is None:
            band_point = (chrom, pos)
            break
    if band_point is None:
        raise SystemExit("test setup: no off-panel point in "
                         + band_row["partner_b_band"])
    r = annotate("TRA", p.inside("BCL11B"), band_point)
    check("a partner matched by band: named with the flag, the floor "
          "applies",
          r["known_pair"] == band_row["name"] and r["floor"] == "applies"
          and ann.BAND_FLAG in r["floor_basis"],
          f"{r['known_pair']} | {r['floor']} | {r['floor_basis']}")

    g = p.genes["CDKN2A"]
    r = annotate("DEL", (g.chrom, g.start - 5000), (g.chrom, g.end + 5000),
                 strands="+-")
    check("a lesion-table deletion: the label says 'fraction of gene "
          "deleted', not a bare percentage",
          "(fraction of gene deleted " in r["lesion"]
          and "of gene)" not in r["lesion"], r["lesion"])
    check("a lesion-table deletion: exempt",
          r["lesion"] != "" and r["floor"] == "exempt"
          and r["floor_basis"] == "lesion-table deletion",
          f"{r['lesion']} | {r['floor']} | {r['floor_basis']}")

    r = annotate("TRA", p.inside("MYC"), off_panel, use_rules=False)
    legacy = Panel(ann, "ALL", bed="ALL_panel_t2t_chr.bed",
                   genes="ALL_gene_model_t2t.bed", name="ALL")
    r2 = annotate("TRA", legacy.inside("MYC"), off_panel, use_rules=False,
                  use_windows=False, panel=legacy)
    check("without the rules, as on the legacy panels: reportable, both "
          "columns empty",
          r["reportable"] == "yes" and r["floor"] == "" == r["floor_basis"]
          and r2["reportable"] == "yes" and r2["floor"] == "", f"{r} {r2}")

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
