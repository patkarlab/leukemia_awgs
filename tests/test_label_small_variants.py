#!/usr/bin/env python3
"""
test_label_small_variants.py

bin/label_small_variants.py and bin/check_expected_variants.py on constructed
tables (made-up genes, callers and coordinates).

label_small_variants.py
  1. no row removed; the PASS table holds exactly the rows whose Filter
     reads PASS; Filter is carried unchanged and no rule is applied
  2. a Filter value other than PASS, common, non-exonic is refused, and so
     is a table without the column
  3. panel membership is a column, read from the BED through the shared
     reader, a comma-joined BED label included; aliases resolve
  4. derived columns: callers with PASS, best reads, depth and fraction among
     the callers that call the row (a verdict-only record does not count)
  5. reads, verdicts, frequency and classification never change the label
  6. counts file adds up; no cell is empty
check_expected_variants.py
  7. an expected variant with a row is reported with its Filter, whatever it
     is, and the check passes
  8. an expected variant without a row fails the check and is named
  9. gene alone: every row of the gene is reported; exact allele works;
     rows of other samples in the list are ignored
"""

import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LABEL = REPO / "bin" / "label_small_variants.py"
CHECK = REPO / "bin" / "check_expected_variants.py"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def table(path):
    lines = [l for l in Path(path).read_text().splitlines() if not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "panel.bed").write_text("chrT\t0\t1000\tGENEA\nchrT\t2000\t3000\tGENEB,GENEC\nchrT\t4000\t5000\tIGQ1\n")
    (tmp / "aliases.tsv").write_text("alias\tsymbol\tnote\nOLDA\tGENEA\tx\n")
    (tmp / "excluded.tsv").write_text("prefix\treason\nIGQ\tx\n")
    (tmp / "callers.tsv").write_text("caller\tprefix\taf_tag\tnot_a_call\nOne\tone\tAF\tRefCall\nTwo\ttwo\tAF\tRefCall\n")
    head = ["sample", "chrom", "pos", "ref", "alt", "CALLED_BY", "N_CALLED", "one_FILTER", "one_ALT", "one_DP",
            "one_AF", "two_FILTER", "two_ALT", "two_DP", "two_AF", "SYMBOL", "Consequence", "HGVSp",
            "max_population_frequency", "cl_SIG", "Filter"]

    def row(pos, called, one, two, symbol, cons, label, freq="", sig="", hgvsp=""):
        o = one or ("", "", "", "")
        t = two or ("", "", "", "")
        return ["S", "chrT", str(pos), "A", "G", called, str(len(called.split(","))), *o, *t, symbol, cons,
                hgvsp, freq, sig, label]
    rows = [
        row(10, "One,Two", ("PASS", "20", "40", "0.5"), ("PASS", "18", "44", "0.41"), "GENEA", "missense_variant", "PASS", hgvsp="P:p.Xaa1Yaa"),
        row(20, "One", ("PASS", "9", "30", "0.3"), None, "GENEZ", "missense_variant", "PASS"),
        row(30, "One", ("PASS", "9", "30", "0.3"), None, "GENEC", "intron_variant", "common", "0.2", "Benign"),
        row(40, "One", ("PASS", "9", "30", "0.3"), None, "GENEB", "missense_variant", "common", "0.2"),
        row(50, "One", ("PASS", "9", "30", "0.3"), None, "GENEB", "missense_variant", "PASS", "0.001", "Benign/Likely_benign"),
        row(60, "One", ("LowQual", "9", "30", "0.3"), ("RefCall", "30", "60", "0.5"), "OLDA", "missense_variant", "PASS"),
        row(70, "Two", None, ("PASS", "3", "30", "0.1"), "GENEA", "splice_region_variant&intron_variant", "non-exonic"),
        row(80, "One", ("PASS", "9", "30", "0.3"), None, "IGQ1", "missense_variant", "PASS"),
        row(90, "One", ("PASS", ".", ".", "."), None, "GENEA", "missense_variant", "PASS", ".", "Uncertain_significance"),
        row(100, "Two", None, ("PASS", "1", "30", "0.03"), "GENEA", "missense_variant", "PASS"),
    ]
    (tmp / "t.tsv").write_text("# note\n" + "\t".join(head) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n")
    env = dict(os.environ, PYTHONPATH=str(REPO / "bin"))
    base = [sys.executable, str(LABEL), "--callers-table", str(tmp / "callers.tsv"),
            "--panel-bed", str(tmp / "panel.bed"), "--aliases", str(tmp / "aliases.tsv"),
            "--excluded-loci", str(tmp / "excluded.tsv")]
    p = subprocess.run(base + ["--table", str(tmp / "t.tsv"), "--out-all", str(tmp / "all.tsv"),
                               "--out-pass", str(tmp / "pass.tsv"), "--out-counts", str(tmp / "counts.tsv")],
                       capture_output=True, text=True, env=env)
    check("exit 0", p.returncode == 0, p.stderr[-400:])
    a = {r["pos"]: r for r in table(tmp / "all.tsv")}
    ps = table(tmp / "pass.tsv")
    given = {r[2]: r[-1] for r in rows}
    check("no row removed", len(a) == 10)
    check("Filter carried unchanged", all(a[k]["Filter"] == given[k] for k in given), {k: a[k]["Filter"] for k in a})
    check("no column of the removed design", not {"Filter_all", "possible_germline", "possible_germline_evidence"} &
          set(a["10"]), sorted(a["10"]))
    check("PASS table holds exactly the PASS rows", sorted(r["pos"] for r in ps) == sorted(k for k, v in given.items() if v == "PASS"), [r["pos"] for r in ps])
    check("PASS table has the columns of the all-rows table", list(ps[0]) == list(a["10"]))
    check("derived columns", a["10"]["n_callers_pass"] == "2" and a["10"]["best_alt_reads"] == "20" and
          a["10"]["best_depth"] == "44" and a["10"]["best_allele_fraction"] == "0.5", a["10"])
    check("every caller's reads and verdict stay on the PASS rows", ps[0]["one_FILTER"] == "PASS" and
          ps[0]["two_ALT"] == "18" and ps[0]["two_AF"] == "0.41", ps[0])
    check("off panel is a column, not a label", a["20"]["Filter"] == "PASS" and a["20"]["on_panel"] == "no")
    check("comma-joined BED label read", a["30"]["on_panel"] == "yes" and a["40"]["on_panel"] == "yes")
    check("alias resolves; verdict-only record does not count", a["60"]["on_panel"] == "yes" and
          a["60"]["n_callers_pass"] == "0" and a["60"]["best_alt_reads"] == "9", a["60"])
    check("no caller verdict, few reads, benign entry, excluded locus: label unchanged",
          a["60"]["Filter"] == "PASS" and a["100"]["Filter"] == "PASS" and a["100"]["best_alt_reads"] == "1" and
          a["50"]["Filter"] == "PASS" and a["80"]["Filter"] == "PASS" and a["80"]["excluded_locus"] == "yes")
    check("a cell without a number stays as given", a["90"]["best_alt_reads"] == ".")
    counts = dict(l.split("\t") for l in (tmp / "counts.tsv").read_text().splitlines()[1:])
    check("counts: the three labels and all rows", int(counts.pop("all rows")) == 10 == sum(int(v) for v in counts.values())
          and counts == {"PASS": "7", "common": "2", "non-exonic": "1"}, counts)
    notes = [l for l in (tmp / "all.tsv").read_text().splitlines() if l.startswith("#")]
    body = [l.split("\t") for l in (tmp / "all.tsv").read_text().splitlines() if not l.startswith("#")]
    check("no empty cell in the all-rows table", all(c.strip() for r in body for c in r) and
          len({len(r) for r in body}) == 1)
    check("empty cells of the input read '.'", a["20"]["two_FILTER"] == "." and a["10"]["cl_SIG"] == ".")
    check("the empty-cell word is stated in a note", any("no cell is empty" in l for l in notes))
    cells = REPO / "bin" / "check_table_cells.py"
    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "all.tsv")], capture_output=True, text=True)
    check("output test passes on the all-rows table", q.returncode == 0, q.stderr)
    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "pass.tsv")], capture_output=True, text=True)
    check("output test passes on the PASS table", q.returncode == 0, q.stderr)
    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "t.tsv")], capture_output=True, text=True)
    check("output test fails on a table with empty cells and names the columns",
          q.returncode == 1 and "cl_SIG" in q.stderr, q.stderr[-300:])
    import gzip
    with gzip.open(tmp / "all.tsv.gz", "wt") as gz:
        gz.write((tmp / "all.tsv").read_text())
    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "all.tsv.gz")], capture_output=True, text=True)
    check("output test reads a compressed table", q.returncode == 0, q.stderr)
    q = subprocess.run([sys.executable, str(CHECK), "--table", str(tmp / "all.tsv.gz"), "--expected", str(tmp / "expgz.tsv"),
                        "--sample", "S", "--out", str(tmp / "egz.tsv")], capture_output=True, text=True) if (
        (tmp / "expgz.tsv").write_text("sample\tgene\tprotein\nS\tGENEA\tp.Xaa1Yaa\n")) else None
    check("expected-variant check reads the compressed table", q.returncode == 0 and
          table(tmp / "egz.tsv")[0]["Filter"] == "PASS", q.stderr)
    check("notes kept; the step says it applies no rule", notes[0] == "# note" and "no rule applied" in notes[1], notes[:2])
    # "off panel" was a Filter value once; it is refused like any other unknown value
    for bad, word in (("OFF_PANEL", "is not one of"), ("off panel", "is not one of"), (None, "no Filter column")):
        lines = (tmp / "t.tsv").read_text().splitlines()
        if bad:
            lines[2] = lines[2].rsplit("\t", 1)[0] + "\t" + bad
        else:
            lines = [lines[0]] + [l.rsplit("\t", 1)[0] for l in lines[1:]]
        (tmp / "badt.tsv").write_text("\n".join(lines) + "\n")
        q = subprocess.run(base + ["--table", str(tmp / "badt.tsv"), "--out-all", str(tmp / "b.tsv"),
                                   "--out-pass", str(tmp / "bp.tsv"), "--out-counts", str(tmp / "bc.tsv")],
                           capture_output=True, text=True, env=env)
        check(f"refused: {bad or word}", q.returncode != 0 and word in q.stderr, q.stderr[-200:])

    # gene list column: a fact beside the label
    (tmp / "genes.tsv").write_text("# note\nsymbol\ttier\nGENEA\t1\nGENEC\t2\n")
    p = subprocess.run(base + ["--table", str(tmp / "t.tsv"), "--out-all", str(tmp / "fall.tsv"),
                               "--out-pass", str(tmp / "fpass.tsv"), "--out-counts", str(tmp / "fcounts.tsv"),
                               "--gene-list", f"listed={tmp / 'genes.tsv'}"], capture_output=True, text=True, env=env)
    check("gene list: exit 0", p.returncode == 0, p.stderr[-400:])
    fl = {r["pos"]: r for r in table(tmp / "fall.tsv")}
    check("every earlier column unchanged", len(fl) == len(a) and all(fl[k][c] == a[k][c] for k in a for c in a[k]))
    check("gene list column: member, alias, comma-joined label, not a member",
          (fl["10"]["listed"], fl["60"]["listed"], fl["30"]["listed"], fl["40"]["listed"], fl["20"]["listed"]) ==
          ("yes", "yes", "yes", "no", "no"), [fl[k]["listed"] for k in ("10", "60", "30", "40", "20")])
    p = subprocess.run(base + ["--table", str(tmp / "t.tsv"), "--out-all", str(tmp / "bad.tsv"),
                               "--out-pass", str(tmp / "fpass.tsv"), "--out-counts", str(tmp / "fcounts.tsv"),
                               "--gene-list", f"Filter={tmp / 'genes.tsv'}", "--gene-list", f"on_panel={tmp / 'genes.tsv'}"],
                       capture_output=True, text=True, env=env)
    check("a gene list may not take the name of a column of the step", p.returncode != 0 and
          "repeats a column name" in p.stderr, p.stderr[-200:])

    (tmp / "exp.tsv").write_text("sample\tgene\tprotein\tchrom\tpos\tref\talt\n"
                                 "S\tGENEA\tp.Xaa1Yaa\t\t\t\t\nS\tGENEB\t\t\t\t\t\nS\t\t\tchrT\t20\tA\tG\n"
                                 "OTHER\tGENEQ\tp.Aaa1Bbb\t\t\t\t\n")
    p = subprocess.run([sys.executable, str(CHECK), "--table", str(tmp / "all.tsv"), "--expected", str(tmp / "exp.tsv"),
                        "--sample", "S", "--out", str(tmp / "e.tsv")], capture_output=True, text=True)
    e = table(tmp / "e.tsv")
    check("expected present: exit 0", p.returncode == 0, p.stderr)
    check("labels reported", [(r["expected"], r["Filter"]) for r in e] == [
        ("GENEA p.Xaa1Yaa", "PASS"), ("GENEB (any call in the gene)", "common"),
        ("GENEB (any call in the gene)", "PASS"), ("chrT:20 A>G", "PASS")], [(r["expected"], r["Filter"]) for r in e])
    (tmp / "exp2.tsv").write_text("sample\tgene\tprotein\nS\tGENEA\tp.Xaa1Yaa\nS\tGENEA\tp.Aaa9Bbb\n")
    p = subprocess.run([sys.executable, str(CHECK), "--table", str(tmp / "all.tsv"), "--expected", str(tmp / "exp2.tsv"),
                        "--sample", "S", "--out", str(tmp / "e2.tsv")], capture_output=True, text=True)
    e = table(tmp / "e2.tsv")
    check("expected absent: exit 1 and named", p.returncode == 1 and e[1]["found"] == "NO ROW" and e[1]["expected"] == "GENEA p.Aaa9Bbb")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
