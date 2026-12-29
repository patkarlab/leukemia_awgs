#!/usr/bin/env python3
"""
test_excluded_junctions.py

Tests bin/derive_excluded_junctions.py and the way
bin/annotate_al_fusions.py reads what it writes. Every junction is made up;
none is a patient's.

Deriving
--------
  1. one coordinate in 2 patients                      listed, active
  2. three analyses of one patient (patient column)    not listed
  3. the same, declared with --patient-groups          not listed
  4. a gene pair recurring at different coordinates    not listed
  5. a junction the dictionary names                   listed, inactive
  6. the same with an "exclude" mark                   active, mark written
  7. an unnamed junction with a "keep" mark            inactive
  8. a mark that matches nothing                       exit 1, nothing written
  9. same chromosome, under 100 kb apart               not considered
 10. same chromosome, 100 kb or more apart             listed
 11. a lesion-table deletion                           listed, inactive
 12. --min-patients 1                                  refused
 13. no identifier in the output                       patient names absent
 14. a junction in an anchor window                    said in the note and
                                                       printed
 15. --check                                           0 when identical, 1
                                                       when not
Annotating
----------
 16. an unnamed junction on the derived list           dropped, reason states
                                                       the patients
 17. a named junction, row inactive                    kept
 18. a named junction, row marked "exclude"            dropped
 19. a row marked "keep"                               kept
 20. a lesion-table deletion on a list                 kept
 21. the hand list alone, as the legacy panels use it  unnamed dropped,
                                                       named kept
 22. either orientation of a listed junction           dropped
 23. outside the tolerance                             kept
 24. the patient count of a dropped junction           given for a derived
                                                       row, empty for a row
                                                       of the hand list

Usage
-----
    python3 tests/test_excluded_junctions.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DERIVE = REPO / "bin" / "derive_excluded_junctions.py"
sys.path.insert(0, str(REPO / "bin"))
import annotate_al_fusions as ann  # noqa: E402

PASSES = 0
FAILURES = []
COLS = ["patient", "chrom_a", "pos_a", "chrom_b", "pos_b", "gene_a", "gene_b",
        "known_pair", "lesion", "anchor"]


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def row(patient, ca, pa, cb, pb, **kw):
    r = {"patient": patient, "chrom_a": ca, "pos_a": pa, "chrom_b": cb,
         "pos_b": pb, "gene_a": "GA", "gene_b": "GB"}
    r.update(kw)
    return r


def write_table(path, rows, cols=COLS):
    with open(path, "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r.get(c, "")) for c in cols) + "\n")


def derive(d, rows, *extra, marks=None, n=2, out="derived.tsv"):
    write_table(d / "table.tsv", rows)
    cmd = [sys.executable, str(DERIVE), "--annotated", str(d / "table.tsv"),
           "--patient-column", "patient,sample", "--min-patients", str(n),
           "--output", str(d / out)]
    if marks is not None:
        with open(d / "marks.tsv", "w") as fh:
            fh.write("# CHROM_A\tPOS_A\tCHROM_B\tPOS_B\tMARK\tDECIDED\tNOTE\n")
            for m in marks:
                fh.write("\t".join(map(str, m)) + "\n")
        cmd += ["--marks", str(d / "marks.tsv")]
    p = subprocess.run(cmd + list(extra), capture_output=True, text=True)
    listed = []
    if (d / out).exists():
        for line in (d / out).read_text().splitlines():
            if line and not line.startswith("#"):
                listed.append(line.split("\t"))
    return p, listed


def active(f):
    """As the annotator reads a derived row."""
    named, mark = f[7].strip(), f[8].strip()
    return not (mark.startswith("keep")
                or (named and not mark.startswith("exclude")))


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="excluded_junctions_"))

    def fresh(tag):
        d = root / tag
        d.mkdir()
        return d

    print("Deriving")
    two = [row("P1", "chr1", 1000, "chr5", 9000),
           row("P2", "chr1", 1150, "chr5", 8900)]
    p, got = derive(fresh("two"), two)
    check("one coordinate in 2 patients: listed, active",
          p.returncode == 0 and len(got) == 1 and active(got[0])
          and got[0][5] == "2 of 2 patients" and got[0][4] == "200",
          f"{p.returncode} {got} {p.stderr}")
    text = (root / "two" / "derived.tsv").read_text()
    check("no identifier in the output", "P1" not in text and "P2" not in text)

    same = [row("P1", "chr1", 1000, "chr5", 9000) for _ in range(3)]
    p, got = derive(fresh("one_patient"), same + [row("P2", "chr2", 5, "chr3", 5)])
    check("three analyses of one patient: not listed",
          p.returncode == 0 and got == [], f"{got}")

    d = fresh("groups")
    (d / "groups.tsv").write_text("A1\tA2\tA3\n")
    rows = [row(s, "chr1", 1000, "chr5", 9000) for s in ("A1", "A2", "A3")]
    p, got = derive(d, rows, "--patient-groups", str(d / "groups.tsv"))
    check("analyses grouped as one patient: not listed",
          p.returncode == 0 and got == [], f"{got}")

    pair = [row("P1", "chr1", 1000, "chr5", 9000),
            row("P2", "chr1", 3000, "chr5", 9000),
            row("P3", "chr1", 1000, "chr5", 12000)]
    p, got = derive(fresh("pair"), pair)
    check("a gene pair recurring at different coordinates: not listed",
          p.returncode == 0 and got == [], f"{got}")

    named = [dict(r, known_pair="t(1;5)(p11;q11)") for r in two]
    p, got = derive(fresh("named"), named)
    check("a named junction: listed, inactive",
          p.returncode == 0 and len(got) == 1 and not active(got[0])
          and got[0][7] == "t(1;5)(p11;q11)", f"{got}")

    mark = [("chr5", 9000, "chr1", 1000, "exclude", "laboratory, today", "")]
    p, got = derive(fresh("named_marked"), named, marks=mark)
    check("a named junction with an exclude mark: active, mark written",
          p.returncode == 0 and len(got) == 1 and active(got[0])
          and got[0][8] == "exclude (laboratory, today)", f"{got} {p.stderr}")

    keep = [("chr1", 1000, "chr5", 9000, "keep", "laboratory, today", "")]
    p, got = derive(fresh("kept"), two, marks=keep)
    check("an unnamed junction with a keep mark: inactive",
          p.returncode == 0 and len(got) == 1 and not active(got[0]),
          f"{got}")

    stray = [("chr9", 5, "chr10", 5, "exclude", "laboratory, today", "")]
    p, got = derive(fresh("stray_mark"), two, marks=stray)
    check("a mark that matches nothing: exit 1, nothing written",
          p.returncode == 1 and got == []
          and "match no derived junction" in p.stderr, p.stderr)

    near = [row("P1", "chr1", 1000, "chr1", 90000),
            row("P2", "chr1", 1000, "chr1", 90000)]
    p, got = derive(fresh("intra_near"), near)
    check("same chromosome, under 100 kb apart: not considered",
          p.returncode == 0 and got == [], f"{got}")
    far = [row("P1", "chr1", 1000, "chr1", 101000),
           row("P2", "chr1", 101000, "chr1", 1000)]
    p, got = derive(fresh("intra_far"), far)
    check("same chromosome, 100 kb or more apart, either order: listed",
          p.returncode == 0 and len(got) == 1 and active(got[0]), f"{got}")

    lesion = [dict(r, lesion="GENEX deletion") for r in far]
    p, got = derive(fresh("lesion"), lesion)
    check("a lesion-table deletion: listed, inactive",
          p.returncode == 0 and len(got) == 1 and not active(got[0])
          and got[0][7] == "lesion: GENEX deletion", f"{got}")

    p, got = derive(fresh("n1"), two, n=1)
    check("--min-patients 1: refused", p.returncode == 1 and got == [])

    d = fresh("window")
    (d / "windows.tsv").write_text(
        "anchor\tanchor_class\tchrom\tgene_start\tgene_end\t"
        "window_left_bp\twindow_right_bp\n"
        "GENEW\tx\tchr5\t10000\t20000\t5000\t5000\n")
    p, got = derive(d, two, "--anchor-windows", str(d / "windows.tsv"))
    check("a junction in an anchor window: in the note and printed",
          p.returncode == 0 and len(got) == 1
          and "GENEW window, 1000 bp from the gene" in got[0][6]
          and "EXCLUDED" in p.stdout and "GENEW window" in p.stdout,
          f"{got} {p.stdout}")

    d = fresh("check")
    derive(d, two)
    p, _ = derive(d, two, "--check")
    ok = p.returncode == 0
    p, _ = derive(d, two + [row("P3", "chr1", 1100, "chr5", 9000)], "--check")
    check("--check: 0 when identical, 1 when not", ok and p.returncode == 1)

    print("Annotating")
    d = fresh("annotate")
    derived = d / "derived.tsv"
    derived.write_text(
        "# CHROM_A\tPOS_A\tCHROM_B\tPOS_B\tTOLERANCE\tSEEN_IN\tNOTE\tNAMED\tMARK\n"
        "chr1\t1000\tchr5\t9000\t200\t3 of 9 patients\tGA x GB\t\t\n"
        "chr2\t1000\tchr6\t9000\t200\t2 of 9 patients\tGC x GD\tt(2;6)\t\n"
        "chr3\t1000\tchr7\t9000\t200\t4 of 9 patients\tGE x GF\tinv\t"
        "exclude (laboratory, today)\n"
        "chr4\t1000\tchr8\t9000\t200\t2 of 9 patients\tGG x GH\t\t"
        "keep (laboratory, today)\n"
        "chr9\t1000\tchr9\t500000\t200\t2 of 9 patients\tGI x GI\t\t\n")
    hand = d / "hand.tsv"
    hand.write_text(
        "# CHROM_A\tPOS_A\tCHROM_B\tPOS_B\tTOLERANCE\tSEEN_IN\tNOTE\n"
        "chr10\t1000\tchr11\t9000\t200\tA,B\tby hand\n")
    both = ann.load_excluded_junctions([hand, derived])

    def j(ca, pa, cb, pb, **kw):
        return dict({"chrom_a": ca, "pos_a": pa, "chrom_b": cb, "pos_b": pb},
                    **kw)

    why = ann.excluded_reason(both, j("chr1", 1100, "chr5", 8900))
    check("an unnamed junction on the derived list: dropped, patients stated",
          bool(why) and "3 of 9 patients" in why, str(why))
    check("a named junction, row inactive: kept",
          ann.excluded_reason(both, j("chr2", 1000, "chr6", 9000,
                                      known_pair="t(2;6)")) is None
          and ann.excluded_reason(both, j("chr2", 1000, "chr6", 9000)) is None)
    why = ann.excluded_reason(both, j("chr3", 1000, "chr7", 9000,
                                      known_pair="inv", tier="defining"))
    check("a named junction, row marked exclude: dropped",
          bool(why) and "marked exclude" in why, str(why))
    check("a row marked keep: kept",
          ann.excluded_reason(both, j("chr4", 1000, "chr8", 9000)) is None)
    check("a lesion-table deletion on a list: kept; without the lesion, "
          "dropped",
          ann.excluded_reason(both, j("chr9", 1000, "chr9", 500000,
                                      lesion="GI deletion")) is None
          and bool(ann.excluded_reason(both, j("chr9", 1000, "chr9", 500000))))
    legacy = ann.load_excluded_junctions(str(hand))
    check("the hand list alone: unnamed dropped, named kept, derived rows "
          "not applied",
          ann.excluded_reason(legacy, j("chr10", 1000, "chr11", 9000))
          == "by hand"
          and ann.excluded_reason(legacy, j("chr10", 1000, "chr11", 9000,
                                            known_pair="t(10;11)")) is None
          and ann.excluded_reason(legacy, j("chr1", 1000, "chr5", 9000))
          is None)
    check("either orientation of a listed junction: dropped",
          bool(ann.excluded_reason(both, j("chr5", 9000, "chr1", 1000)))
          and bool(ann.excluded_reason(both, j("chr9", 500000, "chr9", 1000))))
    check("outside the tolerance: kept",
          ann.excluded_reason(both, j("chr1", 1201, "chr5", 9000)) is None)
    detail = ann.excluded_detail(both, j("chr1", 1100, "chr5", 8900))
    check("the patient count of a derived row is given beside the reason",
          detail is not None and detail[1] == "3 of 9 patients"
          and detail[0] == ann.excluded_reason(both, j("chr1", 1100, "chr5",
                                                       8900)), str(detail))
    detail = ann.excluded_detail(legacy, j("chr10", 1000, "chr11", 9000))
    check("a row of the hand list has a reason and no patient count",
          detail == ("by hand", ""), str(detail))
    check("a junction that is kept has no detail",
          ann.excluded_detail(both, j("chr1", 1201, "chr5", 9000)) is None)

    print("The distance comes from the evidence rules")
    # the two junctions of the first check lie 150 and 100 bp apart
    d = fresh("rules")
    with open(d / "tight.tsv", "w") as fh:
        fh.write("rule\tvalue\tunit\tmeaning\n")
        for line in (REPO / "assets" / "al_evidence_rules.tsv").read_text().splitlines():
            f = line.split("\t")
            if line.startswith("#") or f[0] == "rule":
                continue
            fh.write("\t".join(["junction_tolerance_bp", "50"] + f[2:]
                               if f[0] == "junction_tolerance_bp" else f) + "\n")
    p, got = derive(d, two, "--rules", str(d / "tight.tsv"))
    check("a rules table with 50 bp: the two patients no longer agree",
          p.returncode == 0 and got == [], f"{p.returncode} {got} {p.stderr}")
    p, got = derive(fresh("given"), two, "--rules", str(d / "tight.tsv"),
                    "--tolerance", "200")
    check("--tolerance, for a trial, is used in place of the rule",
          p.returncode == 0 and len(got) == 1 and got[0][4] == "200",
          f"{p.returncode} {got} {p.stderr}")
    p, got = derive(fresh("norules"), two, "--rules", str(d / "absent.tsv"))
    check("no rules table and no --tolerance: error, nothing written",
          p.returncode != 0 and got == [] and "evidence rules" in p.stderr,
          f"{p.returncode} {got} {p.stderr}")
    code = DERIVE.read_text().split('\"\"\"', 2)[2]
    check("the script holds no number for the distance",
          "default=200" not in code and "tolerance=200" not in code)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
