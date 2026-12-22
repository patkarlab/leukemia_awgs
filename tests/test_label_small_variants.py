#!/usr/bin/env python3
"""
test_label_small_variants.py

bin/label_small_variants.py and bin/check_expected_variants.py on constructed
tables (made-up genes, callers and coordinates).

label_small_variants.py
  1. no row removed; the PASS table holds exactly the PASS rows
  2. first active rule gives Filter; every active rule that holds is in
     Filter_all; a rule with active = no is not applied
  3. panel membership is a label (OFF_PANEL), read from the BED through the
     shared reader, a comma-joined BED label included; aliases resolve
  4. derived columns: callers with PASS, best reads, depth and fraction among
     the callers that call the row (a verdict-only record does not count)
  5. a cell without a number never triggers a numeric rule
  6. counts file adds up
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
    (tmp / "sel.tsv").write_text("rule\tcolumn\tvalue\nselect_consequence\tConsequence\tmissense_variant\n"
                                 "select_consequence\tConsequence\tsplice_region_variant\n"
                                 "max_frequency\tmax_population_frequency\t0.01\n")
    (tmp / "filters.tsv").write_text(
        "order\tlabel\tactive\tcolumn\ttest\tvalue\tnote\n"
        "1\tOFF_PANEL\tyes\ton_panel\teq\tno\t\n"
        "2\tEXCLUDED_LOCUS\tyes\texcluded_locus\teq\tyes\t\n"
        "3\tNON_REPORTABLE_CONSEQUENCE\tyes\tConsequence\tno_term_of\t@select_consequence\t\n"
        "4\tCOMMON\tyes\tmax_population_frequency\tgt\t0.01\t\n"
        "5\tBENIGN\tyes\tcl_SIG\thas_term\tBenign\t\n"
        "5\tBENIGN\tyes\tcl_SIG\thas_term\tLikely_benign\t\n"
        "6\tNO_CALLER_PASS\tyes\tn_callers_pass\tlt\t1\t\n"
        "7\tLOW_ALT_READS\tyes\tbest_alt_reads\tlt\t5\t\n"
        "8\tLOW_CALLERS\tno\tN_CALLED\tlt\t2\t\n")
    head = ["sample", "chrom", "pos", "ref", "alt", "CALLED_BY", "N_CALLED", "one_FILTER", "one_ALT", "one_DP",
            "one_AF", "two_FILTER", "two_ALT", "two_DP", "two_AF", "SYMBOL", "Consequence", "HGVSp",
            "max_population_frequency", "cl_SIG"]

    def row(pos, called, one, two, symbol, cons, freq="", sig="", hgvsp=""):
        o = one or ("", "", "", "")
        t = two or ("", "", "", "")
        return ["S", "chrT", str(pos), "A", "G", called, str(len(called.split(","))), *o, *t, symbol, cons,
                hgvsp, freq, sig]
    rows = [
        row(10, "One,Two", ("PASS", "20", "40", "0.5"), ("PASS", "18", "44", "0.41"), "GENEA", "missense_variant", hgvsp="P:p.Xaa1Yaa"),
        row(20, "One", ("PASS", "9", "30", "0.3"), None, "GENEZ", "missense_variant"),
        row(30, "One", ("PASS", "9", "30", "0.3"), None, "GENEC", "intron_variant", "0.2", "Benign"),
        row(40, "One", ("PASS", "9", "30", "0.3"), None, "GENEB", "missense_variant", "0.2"),
        row(50, "One", ("PASS", "9", "30", "0.3"), None, "GENEB", "missense_variant", "0.001", "Benign/Likely_benign"),
        row(60, "One", ("LowQual", "9", "30", "0.3"), ("RefCall", "30", "60", "0.5"), "OLDA", "missense_variant"),
        row(70, "Two", None, ("PASS", "3", "30", "0.1"), "GENEA", "splice_region_variant&intron_variant"),
        row(80, "One", ("PASS", "9", "30", "0.3"), None, "IGQ1", "missense_variant"),
        row(90, "One", ("PASS", ".", ".", "."), None, "GENEA", "missense_variant", ".", "Uncertain_significance"),
        row(100, "One", ("PASS", "9", "30", "0.3"), None, "GENEA", "missense_variant", "", "Conflicting|Benign_x"),
    ]
    (tmp / "t.tsv").write_text("# note\n" + "\t".join(head) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n")
    env = dict(os.environ, PYTHONPATH=str(REPO / "bin"))
    p = subprocess.run([sys.executable, str(LABEL), "--table", str(tmp / "t.tsv"), "--filters-table", str(tmp / "filters.tsv"),
                        "--selection-table", str(tmp / "sel.tsv"), "--callers-table", str(tmp / "callers.tsv"),
                        "--panel-bed", str(tmp / "panel.bed"), "--aliases", str(tmp / "aliases.tsv"),
                        "--excluded-loci", str(tmp / "excluded.tsv"), "--out-all", str(tmp / "all.tsv"),
                        "--out-pass", str(tmp / "pass.tsv"), "--out-counts", str(tmp / "counts.tsv")],
                       capture_output=True, text=True, env=env)
    check("exit 0", p.returncode == 0, p.stderr[-400:])
    a = {r["pos"]: r for r in table(tmp / "all.tsv")}
    ps = table(tmp / "pass.tsv")
    check("no row removed", len(a) == 10)
    check("PASS row", a["10"]["Filter"] == "PASS" and a["10"]["Filter_all"] == "PASS")
    check("PASS table holds exactly the PASS rows", sorted(r["pos"] for r in ps) == sorted(k for k, r in a.items() if r["Filter"] == "PASS"), [r["pos"] for r in ps])
    check("derived columns", a["10"]["n_callers_pass"] == "2" and a["10"]["best_alt_reads"] == "20" and
          a["10"]["best_depth"] == "44" and a["10"]["best_allele_fraction"] == "0.5", a["10"])
    check("off panel is a label", a["20"]["Filter"] == "OFF_PANEL" and a["20"]["on_panel"] == "no")
    check("comma-joined BED label read", a["30"]["on_panel"] == "yes" and a["40"]["on_panel"] == "yes")
    check("first rule wins, all listed", a["30"]["Filter"] == "NON_REPORTABLE_CONSEQUENCE" and
          a["30"]["Filter_all"] == "NON_REPORTABLE_CONSEQUENCE;COMMON;BENIGN", a["30"]["Filter_all"])
    check("frequency rule", a["40"]["Filter"] == "COMMON")
    check("term of a joined classification", a["50"]["Filter"] == "BENIGN" and a["50"]["Filter_all"] == "BENIGN")
    check("whole terms only", a["100"]["Filter"] == "PASS", a["100"]["Filter_all"])
    check("alias resolves; verdict-only record does not count", a["60"]["on_panel"] == "yes" and
          a["60"]["n_callers_pass"] == "0" and a["60"]["best_alt_reads"] == "9" and a["60"]["Filter"] == "NO_CALLER_PASS", a["60"])
    check("consequence joined with &; low reads", a["70"]["Filter"] == "LOW_ALT_READS")
    check("excluded locus", a["80"]["Filter"] == "EXCLUDED_LOCUS" and a["80"]["excluded_locus"] == "yes")
    check("no number never triggers", a["90"]["Filter"] == "PASS" and a["90"]["best_alt_reads"] == ".")
    check("inactive rule not applied", all("LOW_CALLERS" not in r["Filter_all"] for r in a.values()))
    counts = dict(l.split("\t") for l in (tmp / "counts.tsv").read_text().splitlines()[1:])
    check("counts add up", int(counts.pop("all rows")) == 10 == sum(int(v) for v in counts.values()), counts)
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
    check("notes kept, rules stated", notes[0] == "# note" and "active rules in order" in notes[1] and "LOW_CALLERS" not in notes[1])

    # gene list column and flags: columns beside the label, which they do not change
    (tmp / "genes.tsv").write_text("# note\nsymbol\ttier\nGENEA\t1\nGENEC\t2\n")
    (tmp / "flags.tsv").write_text(
        "# note\nflag\tevidence\tactive\tcolumn\ttest\tvalue\tnote\n"
        "maybe\thalf\tyes\tbest_allele_fraction\tbetween\t0.30,0.70\t\n"
        "maybe\tfull\tyes\tbest_allele_fraction\tge\t0.85\t\n"
        "maybe\tverdict\tyes\ttwo_FILTER\thas_part\tRefCall\t\n"
        "maybe\tverdict\tyes\tone_FILTER\thas_part\tLowQual\t\n"
        "maybe\toff\tno\tN_CALLED\tge\t1\t\n"
        "other\tnever\tno\tN_CALLED\tge\t1\t\n")
    base = [sys.executable, str(LABEL), "--table", str(tmp / "t.tsv"), "--filters-table", str(tmp / "filters.tsv"),
            "--selection-table", str(tmp / "sel.tsv"), "--callers-table", str(tmp / "callers.tsv"),
            "--panel-bed", str(tmp / "panel.bed"), "--aliases", str(tmp / "aliases.tsv"),
            "--excluded-loci", str(tmp / "excluded.tsv"), "--out-pass", str(tmp / "fpass.tsv"),
            "--out-counts", str(tmp / "fcounts.tsv")]
    p = subprocess.run(base + ["--out-all", str(tmp / "fall.tsv"), "--flags-table", str(tmp / "flags.tsv"),
                               "--gene-list", f"listed={tmp / 'genes.tsv'}"], capture_output=True, text=True, env=env)
    check("flags and gene list: exit 0", p.returncode == 0, p.stderr[-400:])
    fl = {r["pos"]: r for r in table(tmp / "fall.tsv")}
    check("flags change no label and remove no row", len(fl) == len(a) and
          all(fl[k]["Filter"] == a[k]["Filter"] and fl[k]["Filter_all"] == a[k]["Filter_all"] for k in a))
    check("every earlier column unchanged", all(fl[k][c] == a[k][c] for k in a for c in a[k]))
    check("gene list column: member, alias, comma-joined label, not a member",
          (fl["10"]["listed"], fl["60"]["listed"], fl["30"]["listed"], fl["40"]["listed"], fl["20"]["listed"]) ==
          ("yes", "yes", "yes", "no", "no"), [fl[k]["listed"] for k in ("10", "60", "30", "40", "20")])
    check("flag by a band, both ends included", fl["10"]["maybe"] == "yes" and fl["10"]["maybe_evidence"] == "half"
          and fl["20"]["maybe_evidence"] == "half", fl["10"]["maybe_evidence"])
    check("flag: no rule holds", fl["70"]["maybe"] == "no" and fl["70"]["maybe_evidence"] == "none", fl["70"])
    check("flag: two rules, one evidence named once", fl["60"]["maybe"] == "yes" and
          fl["60"]["maybe_evidence"] == "half;verdict", fl["60"]["maybe_evidence"])
    check("flag: no number never triggers", fl["90"]["maybe"] == "no")
    check("inactive rule not applied; a flag without an active rule reads no",
          all("off" not in r["maybe_evidence"] and r["other"] == "no" and r["other_evidence"] == "none" for r in fl.values()))
    fnotes = [l for l in (tmp / "fall.tsv").read_text().splitlines() if l.startswith("# flag")]
    check("flag rules stated in a note", len(fnotes) == 2 and "half (best_allele_fraction between 0.3 to 0.7)" in fnotes[0]
          and "no active rule" in fnotes[1], fnotes)
    fc = dict(l.split("\t") for l in (tmp / "fcounts.tsv").read_text().splitlines()[1:])
    check("flag counted", fc.get("flag maybe") == str(sum(r["maybe"] == "yes" for r in fl.values())), fc)
    fbody = [l.split("\t") for l in (tmp / "fall.tsv").read_text().splitlines() if not l.startswith("#")]
    check("no empty cell with flags", all(c.strip() for r in fbody for c in r))
    (tmp / "badflags.tsv").write_text("flag\tevidence\tactive\tcolumn\ttest\tvalue\tnote\nmaybe\tx\tyes\tN_CALLED\tbetween\t5\t\n")
    p = subprocess.run(base + ["--out-all", str(tmp / "bad.tsv"), "--flags-table", str(tmp / "badflags.tsv")],
                       capture_output=True, text=True, env=env)
    check("a malformed flag value is refused", p.returncode != 0 and "does not suit" in p.stderr, p.stderr[-200:])
    (tmp / "badflags.tsv").write_text("flag\tevidence\tactive\tcolumn\ttest\tvalue\tnote\nFilter\tx\tyes\tN_CALLED\tge\t1\t\n")
    p = subprocess.run(base + ["--out-all", str(tmp / "bad.tsv"), "--flags-table", str(tmp / "badflags.tsv")],
                       capture_output=True, text=True, env=env)
    check("a flag may not take the name of a column of the step", p.returncode != 0 and "repeats a column name" in p.stderr,
          p.stderr[-200:])

    (tmp / "exp.tsv").write_text("sample\tgene\tprotein\tchrom\tpos\tref\talt\n"
                                 "S\tGENEA\tp.Xaa1Yaa\t\t\t\t\nS\tGENEB\t\t\t\t\t\nS\t\t\tchrT\t20\tA\tG\n"
                                 "OTHER\tGENEQ\tp.Aaa1Bbb\t\t\t\t\n")
    p = subprocess.run([sys.executable, str(CHECK), "--table", str(tmp / "all.tsv"), "--expected", str(tmp / "exp.tsv"),
                        "--sample", "S", "--out", str(tmp / "e.tsv")], capture_output=True, text=True)
    e = table(tmp / "e.tsv")
    check("expected present: exit 0", p.returncode == 0, p.stderr)
    check("labels reported", [(r["expected"], r["Filter"]) for r in e] == [
        ("GENEA p.Xaa1Yaa", "PASS"), ("GENEB (any call in the gene)", "COMMON"),
        ("GENEB (any call in the gene)", "BENIGN"), ("chrT:20 A>G", "OFF_PANEL")], [(r["expected"], r["Filter"]) for r in e])
    (tmp / "exp2.tsv").write_text("sample\tgene\tprotein\nS\tGENEA\tp.Xaa1Yaa\nS\tGENEA\tp.Aaa9Bbb\n")
    p = subprocess.run([sys.executable, str(CHECK), "--table", str(tmp / "all.tsv"), "--expected", str(tmp / "exp2.tsv"),
                        "--sample", "S", "--out", str(tmp / "e2.tsv")], capture_output=True, text=True)
    e = table(tmp / "e2.tsv")
    check("expected absent: exit 1 and named", p.returncode == 1 and e[1]["found"] == "NO ROW" and e[1]["expected"] == "GENEA p.Aaa9Bbb")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
