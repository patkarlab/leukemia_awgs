#!/usr/bin/env python3
"""
test_sv_row_coordinates.py

Every structural variant row carries an interval per breakend, a size, the
orientation in words and, where it has alignment pages, their names.
Constructed records and rows with made-up coordinates; no patient data.

    python3 tests/test_sv_row_coordinates.py
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import annotate_al_fusions as ann  # noqa: E402
import describe_junction_evidence as dje  # noqa: E402
import igv_snapshots as igv  # noqa: E402
import merge_translocations as mt  # noqa: E402

PASSED = 0


def check(cond, what):
    global PASSED
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)
    PASSED += 1


def rec(sv_type, chrom, pos, mate_chrom, mate_pos, **info):
    return ann.SvRecord(chrom=chrom, pos=pos, sv_id="x", sv_type=sv_type,
                        mate_chrom=mate_chrom, mate_pos=mate_pos, filt="PASS",
                        info={k: str(v) for k, v in info.items()})


# 1. interval of a breakend
check(ann.breakend_interval(1000, "-12,30") == ("988", "1030"), "position widened by the interval")
check(ann.breakend_interval(1000, "0,0") == ("1000", "1000"), "a point interval")
check(ann.breakend_interval(1000, None) == ("1000", "1000"), "no interval: the position twice")
check(ann.breakend_interval(1000, "junk") == ("1000", "1000"), "unreadable interval: the position twice")
check(ann.breakend_interval(1000, "5,-3") == ("997", "1005"), "bounds given in either order")
check(ann.breakend_interval(1000, "10,40") == ("1000", "1040"), "the position stays inside its interval")
check(ann.breakend_interval(5, "-20,0") == ("1", "5"), "never below 1")
check(ann.breakend_interval(None, "0,0") == ("", ""), "no position: blank")

# 2. size
check(ann.record_length(rec("DEL", "chrA", 1000, "chrA", 51000)) == "50000", "deletion: distance between the breakends")
check(ann.record_length(rec("INV", "chrA", 9000, "chrA", 1000)) == "8000", "distance whichever breakend comes first")
check(ann.record_length(rec("INS", "chrA", 1000, "chrA", 1000, SVLEN=312)) == "312", "insertion: the inserted length")
check(ann.record_length(rec("INS", "chrA", 1000, "chrA", 1000, SVLEN=-312)) == "312", "insertion length is positive")
check(ann.record_length(rec("INS", "chrA", 1000, "chrA", 1000)) == "", "insertion without a length: blank, not 0")
check(ann.record_length(rec("TRA", "chrA", 1000, "chrB", 2000, SVLEN=0)) == "", "two chromosomes: no size")
check(ann.record_length(rec("DEL", "chrA", 1000, None, None)) == "", "no second breakend: no size")

# 3. orientation in words
check(set(ann.ORIENTATION_WORDS) == set(ann._STRAND_KIND), "a wording for every strands code")
check("deletion" in ann.ORIENTATION_WORDS["+-"] and "duplication" in ann.ORIENTATION_WORDS["-+"]
      and "inversion" in ann.ORIENTATION_WORDS["++"] and "inversion" in ann.ORIENTATION_WORDS["--"],
      "the wording agrees with the kind read from the strands")
for col in ("start_a", "end_a", "start_b", "end_b", "sv_len", "orientation"):
    check(col in ann.COLUMNS, f"column {col} is written")

# 4. page names
base = {"sv_id": "id:1/2", "chrom_a": "chrA", "pos_a": "10", "chrom_b": "chrB", "pos_b": "20"}
check(dje.igv_pages(dict(base, default_view="yes", known_pair="")) == ("id_1_2.A.html", "id_1_2.B.html"),
      "a row of the default view has two pages, named from its id")
check(dje.igv_pages(dict(base, default_view="no", known_pair="GENEA::GENEB")) == ("id_1_2.A.html", "id_1_2.B.html"),
      "a named row has pages whatever its support")
check(dje.igv_pages(dict(base, default_view="no", known_pair="")) == ("", ""), "any other row has none")
check(dje.igv_pages(dict(base, default_view="yes", known_pair="", pos_b="")) == ("id_1_2.A.html", ""),
      "no page for a breakend without a position")
check(dje.page_stem("id:1/2") == igv.safe_name("id:1/2"), "the table and the snapshot step name a page alike")

# 5. the snapshot step renders exactly the rows that name pages
rows = [dict(base, sv_id="r1", default_view="yes", known_pair="", sv_type="DEL", igv_page_a="r1.A.html", igv_page_b="r1.B.html"),
        dict(base, sv_id="r2", default_view="no", known_pair="GENEA::GENEB", sv_type="INV", igv_page_a="r2.A.html", igv_page_b="r2.B.html"),
        dict(base, sv_id="r3", default_view="no", known_pair="", sv_type="TRA", igv_page_a="", igv_page_b=""),
        dict(base, sv_id="r4", default_view="yes", known_pair="", sv_type="TRA", igv_page_a="", igv_page_b="")]
sel, counts = igv.select_events(rows, "TRA", False, 1, 0)
check([r["sv_id"] for r in sel] == ["r1", "r2"], "rows that name pages are selected, of any type")
check(counts["kept_default_view"] == 1 and counts["kept_named"] == 1 and counts["excluded_view"] == 2,
      "selection is counted")
legacy = [{k: v for k, v in r.items() if not k.startswith("igv_page")} for r in rows]
sel, _ = igv.select_events(legacy, "TRA", False, 1, 0)
check([r["sv_id"] for r in sel] == ["r1", "r2", "r4"], "a table without page columns is selected as before")

# 6. the evidence step writes the page columns and leaves the others alone
tmp = Path(tempfile.mkdtemp())
cols = ["sample", "sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b", "known_pair", "reportable",
        "callers", "junction_callers", "support_reads", "support_molecules"]
table = tmp / "in.tsv"
with open(table, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerow(dict(sample="S", sv_id="e1", sv_type="TRA", chrom_a="chrA", pos_a="100", chrom_b="chrB", pos_b="200",
                    known_pair="", reportable="yes", callers="Sniffles,CuteSV", junction_callers="Sniffles,CuteSV",
                    support_reads="9", support_molecules="9"))
    w.writerow(dict(sample="S", sv_id="e2", sv_type="DEL", chrom_a="chrA", pos_a="100", chrom_b="chrA", pos_b="900",
                    known_pair="", reportable="no", callers="Sniffles", junction_callers="", support_reads="2",
                    support_molecules=""))
out = tmp / "out.tsv"
run = subprocess.run([sys.executable, str(REPO / "bin" / "describe_junction_evidence.py"), "--table", str(table),
                      "--rules", str(REPO / "assets" / "al_evidence_rules.tsv"), "--output", str(out)],
                     capture_output=True, text=True)
check(run.returncode == 0, "the evidence step runs: " + run.stderr[-200:])
got = list(csv.DictReader(open(out), delimiter="\t"))
check(got[0]["default_view"] == "yes" and got[0]["igv_page_a"] == "e1.A.html" and got[0]["igv_page_b"] == "e1.B.html",
      "default-view row: pages named in the table")
check(got[1]["igv_page_a"] == "" and got[1]["igv_page_b"] == "", "row that is not reportable: no page")
check(all(got[i][c] == r for i, r0 in enumerate(csv.DictReader(open(table), delimiter="\t")) for c, r in r0.items()),
      "the input columns are unchanged")

# 7. a merged event carries the span of its cluster at each end
m1 = dict(sample="S", sv_id="m1", sv_type="TRA", chrom_a="chr1", pos_a="1000", start_a="990", end_a="1010",
          chrom_b="chr2", pos_b="5000", start_b="5000", end_b="5020", callers="Sniffles", n_callers="1", support_reads="5")
m2 = dict(sample="S", sv_id="m2", sv_type="TRA", chrom_a="chr2", pos_a="5040", start_a="5030", end_a="5060",
          chrom_b="chr1", pos_b="1005", start_b="980", end_b="1005", callers="CuteSV", n_callers="1", support_reads="4")
for m in (m1, m2):
    m["_ends"] = mt.canonical_ends(m)
merged = mt.merge_cluster([m1, m2])
check((merged["start_a"], merged["end_a"]) == ("980", "1010"), "first end: span over both members, the reciprocal one turned")
check((merged["start_b"], merged["end_b"]) == ("5000", "5060"), "second end likewise")
old1, old2 = ({k: v for k, v in m.items() if not k.startswith(("start_", "end_"))} for m in (m1, m2))
check("start_a" not in mt.merge_cluster([old1, old2]), "a table without intervals gets none")

print(f"all {PASSED} checks passed")
