#!/usr/bin/env python3
"""
test_merge_translocations.py

bin/merge_translocations.py on constructed rows.

  1. Without --complete-rows the table is the one the step always wrote:
     the columns the merge names are filled, every other column of the
     input is in the header and empty.
  2. With --complete-rows a merged row is the representative's own row,
     turned so that end A is the lower chromosome: every per-end cell moves
     with its end, the strand code is read from the other end and its words
     follow.
  3. The cells of the cluster: callers, caller vector, highest support,
     the representative's own support beside it, filter, spans.
  4. Name, anchor, evidence and pages come from one member each: the
     representative, or the best member that has them.
  5. --event-max-spread reaches the pass that uses it.
  6. The module hands the spread on from the configuration and asks for
     complete rows only where the panel block says so.
  7. Which anchors have dispersed breakpoints is a column of the anchor
     table; an end is on such an anchor by the gene token of its label.
 11. With --rules the pairing distance is the row exchange_pairing_bp of
     the evidence rules; the module gives it for a panel with rules and the
     parameter otherwise. Where the table carries exchange_id the clusters
     must be its ids.
 12. Where the table says whether a named junction lies at its genes
     (named_near_gene, named_near_basis, default_view_reason), a merged row
     is at its genes if a member is and shows that member's cells; the
     reason travels with the default view.

No patient data: every gene, coordinate and count is made up.
"""

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "merge_translocations.py"
sys.path.insert(0, str(REPO / "bin"))
from annotate_al_fusions import ORIENTATION_WORDS  # noqa: E402

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  ok    {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}\n        {detail}")


COLUMNS = ["sample", "panel", "sv_id", "sv_type", "strands", "orientation", "filter",
           "chrom_a", "pos_a", "start_a", "end_a", "gene_a",
           "chrom_b", "pos_b", "start_b", "end_b", "gene_b",
           "gene_a_source", "gene_b_source", "gene_a_dist", "gene_b_dist",
           "band_a", "band_b", "known_pair", "match_flag", "entity", "tier",
           "known_freq", "match_quality", "anchor", "anchor_class", "anchor_rule",
           "anchor_dist", "reportable", "dict_notes", "callers", "n_callers",
           "supp_vec", "support_reads", "support_sniffles", "support_cutesv",
           "support_severus", "filter_sniffles", "filter_cutesv", "filter_severus",
           "filter_worst", "junction_callers", "support_molecules", "evidence",
           "default_view", "igv_page_a", "igv_page_b"]


def row(sv_id, a, b, strands="+-", **more):
    """a and b are (chrom, pos, gene, source, dist, band)."""
    r = {c: "" for c in COLUMNS}
    r.update(sample="S1", panel="P", sv_id=sv_id, sv_type="TRA", strands=strands,
             orientation=ORIENTATION_WORDS[strands], filter="PASS",
             chrom_a=a[0], pos_a=str(a[1]), start_a=str(a[1] - 1), end_a=str(a[1] + 1),
             gene_a=a[2], gene_a_source=a[3], gene_a_dist=a[4], band_a=a[5],
             chrom_b=b[0], pos_b=str(b[1]), start_b=str(b[1] - 2), end_b=str(b[1] + 2),
             gene_b=b[2], gene_b_source=b[3], gene_b_dist=b[4], band_b=b[5],
             reportable="no", callers="Sniffles", n_callers="1", supp_vec="100",
             support_reads="2", support_sniffles="2", filter_sniffles="PASS",
             filter_worst="PASS", junction_callers="Sniffles", default_view="no")
    r.update(more)
    return r


ANCHOR_HEADER = "anchor\tanchor_class\tdisease\tpartner_policy\tdispersed_breakpoints\tnotes\n"
ANCHORS = (ANCHOR_HEADER
           + "LOCUSX_locus\tconstructed_class\tBOTH\tany\tyes\tconstructed\n"
           + "GENEA\tconstructed_class\tBOTH\tany\tno\tconstructed\n")


def run(rows, *options, columns=COLUMNS, anchors=ANCHORS, expect_failure=False):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "S1.leukemia_annotated.tsv"
        with open(src, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=columns, delimiter="\t",
                               extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        table = Path(tmp) / "anchors.tsv"
        table.write_text(anchors)
        res = subprocess.run([sys.executable, str(SCRIPT), "--input", str(src),
                              "--outdir", tmp, "--max-dist", "5000",
                              "--anchors", str(table), *options],
                             capture_output=True, text=True)
        if expect_failure:
            return res.returncode, res.stderr
        if res.returncode != 0:
            raise SystemExit(f"merge_translocations failed: {res.stderr}")
        name = "S1.sv_tra_merged.tsv" if "--keep-all-sv" in options else "S1.translocations.tsv"
        with open(Path(tmp) / name, newline="") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            return list(reader), list(reader.fieldnames)


# ---- one cluster of three junctions --------------------------------------
# j1 is the representative: both ends named, most callers. Its own end A is
# chr14, so the merged row is turned. j2 has more reads, one caller more of
# its own, and a wider span. j3 is the mate seen from the other end.
END_HIGH = ("chr14", 50_000_100, "GENEB", "panel", "0", "14q32.2")
END_LOW = ("chr4", 1_000_100, "GENEA", "panel", "120", "4p16.3")
j1 = row("j1", END_HIGH, END_LOW, strands="+-",
         callers="Sniffles,CuteSV", n_callers="2", supp_vec="110",
         support_reads="5", support_sniffles="5", support_cutesv="4",
         filter_cutesv="q5", filter_worst="q5", junction_callers="Sniffles,CuteSV",
         igv_page_a="j1.A.html", igv_page_b="j1.B.html")
j2 = row("j2", ("chr4", 1_000_400, "4p16.3", "cytoband", "", "4p16.3"),
         ("chr14", 50_000_900, "GENEB", "panel", "0", "14q32.2"), strands="-+",
         callers="Severus", n_callers="1", supp_vec="001", support_reads="9",
         support_sniffles="", support_severus="9", filter_sniffles="",
         filter_severus="PASS", junction_callers="Severus", filter="q5")
j3 = row("j3", ("chr4", 1_000_090, "GENEA", "panel", "130", "4p16.3"),
         ("chr14", 50_000_110, "GENEB", "panel", "0", "14q32.2"), strands="-+",
         support_reads="3", support_sniffles="3")
# A deletion in the same table: not a translocation, not in the output.
other = row("d1", ("chr2", 5_000, "GENEC", "panel", "0", "2p25.3"),
            ("chr2", 9_000, "GENEC", "panel", "0", "2p25.3"), sv_type="DEL")
rows = [j1, j2, j3, other]

print("1. without the option: the table the step always wrote")
legacy, legacy_cols = run(rows)
check("one row for the cluster", len(legacy) == 1, str(len(legacy)))
m = legacy[0]
check("the header keeps every input column and adds two",
      legacy_cols == COLUMNS + ["n_merged", "merged_sv_ids"], str(legacy_cols))
check("end A is the lower chromosome", (m["chrom_a"], m["pos_a"]) == ("chr4", "1000100"))
check("callers are the union", m["callers"] == "Sniffles,CuteSV,Severus" and m["n_callers"] == "3")
check("support is the highest of the members", m["support_reads"] == "9")
check("columns the merge does not name are empty",
      all(m[c] == "" for c in ("panel", "strands", "orientation", "band_a", "band_b",
                               "gene_a_dist", "reportable", "filter_cutesv",
                               "junction_callers", "default_view", "igv_page_a")),
      str({c: m[c] for c in ("panel", "strands", "band_a", "reportable")}))
check("no column for the representative's own support",
      "support_representative" not in legacy_cols)

print("2. complete rows: the representative's row, turned")
full, full_cols = run(rows, "--complete-rows")
check("one row for the cluster", len(full) == 1, str(len(full)))
m = full[0]
check("the header adds the representative's own support",
      full_cols == COLUMNS + ["n_merged", "merged_sv_ids", "support_representative"],
      str(full_cols[-4:]))
check("it is the representative's row", m["sv_id"] == "j1" and m["panel"] == "P")
check("end A is the lower chromosome", (m["chrom_a"], m["pos_a"]) == ("chr4", "1000100"))
check("end B is the higher chromosome", (m["chrom_b"], m["pos_b"]) == ("chr14", "50000100"))
check("the bands moved with their ends",
      (m["band_a"], m["band_b"]) == ("4p16.3", "14q32.2"), f"{m['band_a']} {m['band_b']}")
check("the pages moved with their ends",
      (m["igv_page_a"], m["igv_page_b"]) == ("j1.B.html", "j1.A.html"))
check("the strand code is read from the other end", m["strands"] == "-+", m["strands"])
check("its words follow the code", m["orientation"] == ORIENTATION_WORDS["-+"], m["orientation"])
check("the per-junction filters are the representative's",
      (m["filter_cutesv"], m["filter_worst"], m["filter_severus"]) == ("q5", "q5", ""))

print("3. the cells of the cluster")
check("callers are the union", m["callers"] == "Sniffles,CuteSV,Severus" and m["n_callers"] == "3")
check("the caller vector is the union", m["supp_vec"] == "111", m["supp_vec"])
check("support is the highest of the members", m["support_reads"] == "9")
check("each caller's support is its highest",
      (m["support_sniffles"], m["support_cutesv"], m["support_severus"]) == ("5", "4", "9"))
check("the representative's own support stands beside it", m["support_representative"] == "5")
check("PASS if any member is PASS", m["filter"] == "PASS")
check("spans cover every member at each end",
      (m["start_a"], m["end_a"], m["start_b"], m["end_b"])
      == ("1000089", "1000401", "50000099", "50000902"),
      str((m["start_a"], m["end_a"], m["start_b"], m["end_b"])))
check("members are counted and listed",
      m["n_merged"] == "3" and m["merged_sv_ids"] == "j1,j2,j3")
check("the label of an end comes with its own source and distance",
      (m["gene_a"], m["gene_a_source"], m["gene_a_dist"]) == ("GENEA", "panel", "120")
      and (m["gene_b"], m["gene_b_source"], m["gene_b_dist"]) == ("GENEB", "panel", "0"),
      str((m["gene_a"], m["gene_a_source"], m["gene_a_dist"])))

print("4. name, anchor, evidence and pages come from one member each")
# k1 is the representative (two named ends) and has no name of its own.
# k2 has one named end, the name, the anchor, the default view and pages,
# and is written from the other end.
k1 = row("k1", ("chr5", 2_000_000, "GENED", "panel", "0", "5q31.1"),
         ("chr9", 7_000_000, "GENEE", "panel", "0", "9p24.1"), strands="++",
         callers="Sniffles,CuteSV", n_callers="2", supp_vec="110", support_reads="4",
         support_cutesv="4")
k2 = row("k2", ("chr9", 7_000_300, "GENEE", "panel", "40", "9p24.1"),
         ("chr5", 2_000_600, "5q31.1", "cytoband", "", "5q31.1"), strands="++",
         known_pair="t(5;9)(q31;p24)", entity="constructed entity", tier="emerging",
         match_quality="full", dict_notes="constructed note",
         anchor="GENEE", anchor_class="constructed_class", anchor_rule="gene body",
         anchor_dist="40", reportable="yes", default_view="yes",
         evidence="3 molecules; 1 caller", support_molecules="3",
         igv_page_a="k2.A.html", igv_page_b="k2.B.html")
named, _ = run([k1, k2], "--complete-rows")
check("one row", len(named) == 1, str(len(named)))
n = named[0]
check("the representative is the member with two named ends", n["sv_id"] == "k1")
check("the name is the named member's, whole",
      (n["known_pair"], n["entity"], n["tier"], n["match_quality"], n["dict_notes"])
      == ("t(5;9)(q31;p24)", "constructed entity", "emerging", "full", "constructed note"))
check("the anchor is the anchored member's, whole",
      (n["anchor"], n["anchor_class"], n["anchor_rule"], n["anchor_dist"])
      == ("GENEE", "constructed_class", "gene body", "40"))
check("reportable if any member is", n["reportable"] == "yes")
check("in the default view if any member is, with that member's evidence",
      (n["default_view"], n["evidence"], n["support_molecules"], n["junction_callers"])
      == ("yes", "3 molecules; 1 caller", "3", "Sniffles"))
check("pages of the member that has them, each with its end",
      (n["igv_page_a"], n["igv_page_b"]) == ("k2.B.html", "k2.A.html"),
      f"{n['igv_page_a']} {n['igv_page_b']}")
check("a code that reads the same from both ends is unchanged",
      n["strands"] == "++" and n["orientation"] == ORIENTATION_WORDS["++"])
# With a name of its own the representative keeps it.
k1_named = dict(k1, known_pair="t(5;9) own", entity="own entity", tier="defining")
own, _ = run([k1_named, k2], "--complete-rows")
check("a representative with a name keeps its own",
      (own[0]["known_pair"], own[0]["entity"], own[0]["tier"])
      == ("t(5;9) own", "own entity", "defining"))
check("and still takes the anchor it lacks", own[0]["anchor"] == "GENEE")

print("5. the spread of one event reaches the pass that uses it")
# Two junctions between the same two arms, 50 kb apart at end B: one event
# at 100 kb, two at 10 kb.
e1 = row("e1", ("chr3", 10_000_000, "GENEF", "panel", "0", "3q26.2"),
         ("chr8", 20_000_000, "8q24.21", "cytoband", "", "8q24.21"))
e2 = row("e2", ("chr3", 10_000_050, "GENEF", "panel", "0", "3q26.2"),
         ("chr8", 20_050_000, "8q24.21", "cytoband", "", "8q24.21"))
for options in ((), ("--complete-rows",)):
    label = "complete rows" if options else "without the option"
    check(f"built-in bound, {label}: one event", len(run([e1, e2], *options)[0]) == 1)
    check(f"100,000 from the command line, {label}: one event",
          len(run([e1, e2], "--event-max-spread", "100000", *options)[0]) == 1)
    check(f"10,000 from the command line, {label}: two events",
          len(run([e1, e2], "--event-max-spread", "10000", *options)[0]) == 2)

print("6. other tables")
kept, kept_cols = run(rows, "--complete-rows", "--keep-all-sv")
check("with every type kept, the other row passes through",
      [r["sv_id"] for r in kept] == ["j1", "d1"], str([r["sv_id"] for r in kept]))
check("and has its own support in the added column",
      kept[1]["support_representative"] == "2" and kept[1]["n_merged"] == "1")
short_cols = [c for c in COLUMNS if c not in ("strands", "orientation", "igv_page_a",
                                              "igv_page_b", "default_view", "evidence",
                                              "support_molecules", "junction_callers",
                                              "gene_a_dist", "gene_b_dist")]
short, short_out = run(rows, "--complete-rows", columns=short_cols)
check("a table without the newer columns is merged all the same",
      len(short) == 1 and short_out == short_cols + ["n_merged", "merged_sv_ids",
                                                     "support_representative"])
check("and gets none of them", "strands" not in short_out and "igv_page_a" not in short_out)

print("7. dispersed anchors: a column of the anchor table")
# Two junctions of one partner with an anchor: 300 kb apart on the anchor,
# 800 bp apart on the partner, on different arms of the anchor's chromosome
# so that no other pass can join them.
PARTNER = lambda pos: ("chr2", pos, "GENEG", "panel", "0", "2p23.2")
d1 = row("d1", PARTNER(30_000_000), ("chr12", 34_900_000, "LOCUSX_locus", "panel", "0", "12p11.1"))
d2 = row("d2", PARTNER(30_000_800), ("chr12", 35_200_000, "LOCUSX_LOCUS,GENEH", "gene_model", "0", "12q11"))
for options in ((), ("--complete-rows",)):
    label = "complete rows" if options else "without the option"
    check(f"an anchor marked yes is joined on the partner side, {label}",
          len(run([d1, d2], *options)[0]) == 1)
    check(f"an anchor marked no is not, {label}",
          len(run([d1, d2], *options, anchors=ANCHORS.replace("\tyes\t", "\tno\t"))[0]) == 2)
joined = run([d1, d2], "--complete-rows")[0][0]
check("the label may differ in case and be one of several in a compound",
      joined["merged_sv_ids"] == "d1,d2", joined["merged_sv_ids"])
# A gene whose symbol only begins with the letters of the anchor is another gene.
d3 = row("d3", PARTNER(30_000_800), ("chr12", 35_200_000, "LOCUSXB2", "gene_model", "0", "12q11"))
check("a symbol that only begins like the anchor is not on it",
      len(run([d1, d3])[0]) == 2)
# Both ends on dispersed anchors: left as the position pass made them.
both = ANCHORS + "GENEG\tconstructed_class\tBOTH\tany\tyes\tconstructed\n"
check("with both ends on such anchors nothing is joined",
      len(run([d1, d2], anchors=both)[0]) == 2)
code, err = run([d1, d2], anchors=ANCHORS.replace("\tyes\t", "\tmaybe\t"), expect_failure=True)
check("a value other than yes or no stops the step", code != 0 and "not yes or no" in err, err)
code, err = run([d1, d2], anchors="anchor\tanchor_class\nLOCUSX_locus\tconstructed_class\n",
                expect_failure=True)
check("a table without the column stops the step", code != 0 and "no column" in err, err)
anchor_table = (REPO / "assets" / "al_fusion_anchors.tsv").read_text().split("\n")
header = anchor_table[0].split("\t")
values = [l.split("\t")[header.index("dispersed_breakpoints")] for l in anchor_table[1:] if l]
check("every row of the anchor table says yes or no",
      "dispersed_breakpoints" in header and set(values) <= {"yes", "no"} and "yes" in values,
      str(sorted(set(values))))
check("the list of its own is gone",
      not (REPO / "assets" / "dispersed_breakpoint_anchors.tsv").exists())

print("8. help text, module and configuration")
text = SCRIPT.read_text()
help_text = subprocess.run([sys.executable, str(SCRIPT), "--help"],
                           capture_output=True, text=True).stdout
check("the partner tolerance is 2000 and its help says so",
      '"--ig-partner-tol", type=int, default=2000' in text
      and "(default 2000)" in " ".join(help_text.split())
      and "default 1000" not in text)
module = (REPO / "modules" / "local" / "merge_translocations.nf").read_text()
check("the module hands the spread on from the configuration",
      "--event-max-spread ${params.tra_event_max_spread}" in module)
check("the module asks for complete rows by an input value",
      "val(complete_rows)" in module and "complete_rows ? '--complete-rows' : ''" in module)
config = (REPO / "nextflow.config").read_text()
built_in = re.search(r'"--event-max-spread", type=int, default=(\d+)', text)
configured = re.search(r"^\s*tra_event_max_spread\s*=\s*(\d+)", config, re.M)
check("the configured spread is the bound the script had built in",
      bool(built_in and configured) and built_in.group(1) == configured.group(1) == "100000",
      f"{built_in and built_in.group(1)} {configured and configured.group(1)}")
panels = (REPO / "conf" / "panels.config").read_text()
check("the panels of the present ask for complete rows, and no legacy panel",
      panel_blocks.named_by_present("event_merge_complete_rows"))
workflow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("the workflow reads the switch from the panel block of the sample",
      "params.panels[meta.panel]?.event_merge_complete_rows" in workflow)
check("the merge is handed the anchor table and no list of its own",
      "--anchors ${anchors}" in module and "params.al_fusion_anchors" in workflow
      and "dispersed_anchors" not in config and "dispersed_anchors" not in workflow)

print("9. lines at the head of the table")
HEAD_LINES = "# a statement about a column\n# and a second line\n"
with tempfile.TemporaryDirectory() as tmp:
    texts = {}
    for name, head in (("plain", ""), ("noted", HEAD_LINES)):
        folder = Path(tmp) / name
        folder.mkdir()
        with open(folder / "S1.leukemia_annotated.tsv", "w", newline="") as fh:
            fh.write(head)
            w = csv.DictWriter(fh, fieldnames=COLUMNS, delimiter="\t",
                               extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            w.writerows([j1, j2, j3, other])
        (folder / "anchors.tsv").write_text(ANCHORS)
        res = subprocess.run([sys.executable, str(SCRIPT), "--input", str(folder / "S1.leukemia_annotated.tsv"),
                              "--outdir", str(folder), "--max-dist", "5000",
                              "--anchors", str(folder / "anchors.tsv"), "--complete-rows"],
                             capture_output=True, text=True)
        texts[name] = (folder / "S1.translocations.tsv").read_text() if res.returncode == 0 else res.stderr
check("lines beginning with # at the head of the table are carried to the head of the merged table; "
      "the rows are what they are without them",
      texts["noted"] == HEAD_LINES + texts["plain"] and texts["plain"].startswith("sample\t"),
      texts["noted"][:200])

print("10. the callers' own orientation in a turned row")
SIGNS = ["orientation_sniffles", "orientation_cutesv"]
WORDING = REPO / "assets" / "caller_orientation_columns.tsv"
turned_in = [dict(j1, orientation_sniffles="one strand (+- or -+)", orientation_cutesv="+-; --"),
             dict(j3, orientation_sniffles="caller not in the row", orientation_cutesv="-+")]
got, _ = run(turned_in, "--complete-rows", "--orientation-columns", str(WORDING), columns=COLUMNS + SIGNS)
check("the representative's row is turned: the two signs of each caller change places, a wording stays",
      len(got) == 1 and got[0]["chrom_a"] == "chr4" and got[0]["strands"] == "-+"
      and got[0]["orientation_cutesv"] == "-+; --"
      and got[0]["orientation_sniffles"] == "one strand (+- or -+)", str({c: got[0].get(c) for c in SIGNS}))
got, _ = run(turned_in, "--complete-rows", columns=COLUMNS + SIGNS)
check("without the table the step knows no such column and leaves the cells as they are",
      got[0]["orientation_cutesv"] == "+-; --")
got, _ = run([dict(j3, orientation_cutesv="-+")], "--complete-rows", "--orientation-columns", str(WORDING),
             columns=COLUMNS + SIGNS)
check("a row that is not turned keeps its signs",
      got[0]["chrom_a"] == "chr4" and got[0]["orientation_cutesv"] == "-+")
check("the module is handed the table with the row, staged in a folder of its own, and gives the option "
      "only for a panel that names it; the workflow hands it on from the panel block",
      "path(orientation_columns, stageAs: 'orientation_columns/*')" in module
      and "orientation_columns.toString().tokenize('/').last() != 'NO_FILE'" in module
      and "${complete} ${orientation_arg}" in module
      and workflow.count("file(params.panels[meta.panel]?.caller_orientation_columns") == 2)

print("11. the pairing distance from the evidence rules")


def run_rules(rows, value, *options, columns=COLUMNS, extra=()):
    """The script with --rules: a made-up rules table whose pairing row
    holds `value` (None: no such row). Returns (returncode, stderr, rows)."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "S1.leukemia_annotated.tsv"
        with open(src, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=columns, delimiter="\t",
                               extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        (Path(tmp) / "anchors.tsv").write_text(ANCHORS)
        lines = ["rule\tvalue\tunit\tmeaning"]
        for line in (REPO / "assets" / "al_evidence_rules.tsv").read_text().splitlines():
            f = line.split("\t")
            if line.startswith("#") or f[0] == "rule":
                continue
            if f[0] == "exchange_pairing_bp":
                if value is None:
                    continue
                f[1] = str(value)
            lines.append("\t".join(f))
        (Path(tmp) / "rules.tsv").write_text("\n".join(lines) + "\n")
        res = subprocess.run([sys.executable, str(SCRIPT), "--input", str(src),
                              "--outdir", tmp, "--rules", str(Path(tmp) / "rules.tsv"),
                              "--anchors", str(Path(tmp) / "anchors.tsv"),
                              *extra, *options], capture_output=True, text=True)
        out = Path(tmp) / "S1.translocations.tsv"
        got = []
        if res.returncode == 0 and out.exists():
            with open(out, newline="") as fh:
                got = list(csv.DictReader(fh, delimiter="\t"))
        return res.returncode, res.stderr, got


by_param, _ = run(rows, "--complete-rows")
code, err, by_rules = run_rules(rows, 5000, "--complete-rows")
check("the rules table with 5000 gives the rows that --max-dist 5000 gives",
      code == 0 and by_rules == by_param, err[-200:])
k1 = row("k1", ("chr3", 10_000_000, "GENEF", "panel", "0", "3q26.2"),
         ("chr8", 20_000_000, "GENEG", "panel", "0", "8q24.21"))
k2 = row("k2", ("chr3", 10_003_000, "GENEF", "panel", "0", "3q26.2"),
         ("chr8", 20_003_000, "GENEG", "panel", "0", "8q24.21"))
code, err, wide = run_rules([k1, k2], 5000, "--event-max-spread", "0")
code2, err2, tight = run_rules([k1, k2], 1000, "--event-max-spread", "0")
check("two junctions 3 kb apart: one row with 5000 in the rules, two with 1000",
      code == 0 and code2 == 0 and len(wide) == 1 and len(tight) == 2,
      f"{len(wide)} {len(tight)} {err[-100:]}")
code, err, _ = run_rules(rows, 5000, extra=("--max-dist", "5000"))
check("--rules and --max-dist together: refused",
      code != 0 and "--max-dist is not given with --rules" in err, err[-200:])
code, err, _ = run_rules(rows, None)
check("a rules table without the row: the step stops and names the rule",
      code != 0 and "exchange_pairing_bp" in err, err[-200:])
check("the script holds the pairing distance of the pipeline nowhere",
      "5000" not in text.split('\"\"\"', 2)[2])
ID_COLS = COLUMNS + ["junction_id", "exchange_id"]
with_ids = [dict(j1, junction_id="J0001", exchange_id="E0001"),
            dict(j2, junction_id="J0002", exchange_id="E0001"),
            dict(j3, junction_id="J0001", exchange_id="E0001"),
            dict(k1, junction_id="J0003", exchange_id="E0002")]
code, err, got = run_rules(with_ids, 5000, "--complete-rows", columns=ID_COLS)
check("a table with the ids: the merged rows carry the id of their exchange "
      "and list the junctions of their members",
      code == 0 and [(g["exchange_id"], g["junction_id"]) for g in got]
      == [("E0001", "J0001,J0002"), ("E0002", "J0003")],
      f"{code} {[(g.get('exchange_id'), g.get('junction_id')) for g in got]} {err[-200:]}")
wrong = [dict(r) for r in with_ids]
wrong[1]["exchange_id"] = "E0007"
code, err, _ = run_rules(wrong, 5000, "--complete-rows", columns=ID_COLS)
check("a member with another id than its cluster: the step stops",
      code != 0 and "exchange_id does not agree" in err and "j2" in err, err[-300:])
wrong = [dict(r) for r in with_ids]
wrong[3]["exchange_id"] = "E0001"
code, err, _ = run_rules(wrong, 5000, "--complete-rows", columns=ID_COLS)
check("one id on two clusters: the step stops",
      code != 0 and "an id of another cluster" in err, err[-300:])
module = (REPO / "modules" / "local" / "merge_translocations.nf").read_text()
workflow = (REPO / "subworkflows" / "local" / "t2t_track.nf").read_text()
check("the module gives the rules to a panel that has them and the parameter "
      "to every other panel, never both",
      "path(rules, stageAs: 'evidence_rules/*')" in module
      and '"--rules ${rules}" : "--max-dist ${params.tra_max_dist}"' in module
      and "${pairing_arg}" in module
      and module.count("${params.tra_max_dist}") == 1)
check("the workflow hands the panel's evidence rules to the merge",
      re.search(r"MERGE_TRANSLOCATIONS\((?:.|\n){0,700}?"
                r"file\(params\.panels\[meta\.panel\]\?\.evidence_rules", workflow) is not None)

print("12. a named junction at its genes: the cells of one member")
NEAR_COLS = COLUMNS + ["default_view_reason", "named_near_gene", "named_near_basis"]
# m1 is the representative (two callers), named, one base beyond the limit
# of its gene. m2, 400 bp on, is named, at its genes, and in the default
# view with the caller condition waived.
m1 = row("m1", ("chr5", 2_000_000, "GENED", "panel", "0", "5q31.1"),
         ("chr9", 7_000_000, "GENEE", "panel", "100300", "9p24.1"), strands="++",
         callers="Sniffles,CuteSV", n_callers="2", supp_vec="110", support_reads="4",
         support_cutesv="4", known_pair="t(5;9)(q31;p24)", entity="constructed entity",
         tier="emerging", match_quality="full", reportable="yes", default_view="no",
         default_view_reason="support below the default view",
         evidence="2 molecules; 2 callers", support_molecules="2",
         named_near_gene="no",
         named_near_basis="in GENED; 100300 bp from GENEE (no window: limit 100000 bp)")
m2 = row("m2", ("chr5", 2_000_100, "GENED", "panel", "0", "5q31.1"),
         ("chr9", 7_000_400, "GENEE", "panel", "99900", "9p24.1"), strands="++",
         known_pair="t(5;9)(q31;p24)", entity="constructed entity", tier="emerging",
         match_quality="full", reportable="yes", default_view="yes",
         default_view_reason="named near its gene: caller condition waived",
         evidence="5 molecules; 1 caller", support_molecules="5",
         named_near_gene="yes",
         named_near_basis="in GENED; 99900 bp from GENEE (no window: limit 100000 bp)")
got, cols = run([m1, m2], "--complete-rows", columns=NEAR_COLS)
check("one row, of the member with two callers", len(got) == 1 and got[0]["sv_id"] == "m1",
      str([g["sv_id"] for g in got]))
g = got[0]
check("in the default view if a member is, and the reason travels with it",
      (g["default_view"], g["default_view_reason"], g["evidence"])
      == ("yes", "named near its gene: caller condition waived",
          "5 molecules; 1 caller"),
      f"{g['default_view']} | {g['default_view_reason']} | {g['evidence']}")
check("at its genes if a member is, with what was measured for that member",
      (g["named_near_gene"], g["named_near_basis"])
      == ("yes", "in GENED; 99900 bp from GENEE (no window: limit 100000 bp)"),
      f"{g['named_near_gene']} | {g['named_near_basis']}")
check("the three columns keep their place in the table", cols[:len(NEAR_COLS)] == NEAR_COLS)
# No member at its genes: the cells of the member whose name the row carries.
# u1 is the representative (two callers) and has no name; u2 has the name.
u1 = row("u1", ("chr5", 2_000_000, "GENED", "panel", "0", "5q31.1"),
         ("chr9", 7_000_000, "GENEE", "panel", "0", "9p24.1"), strands="++",
         callers="Sniffles,CuteSV", n_callers="2", supp_vec="110", support_reads="4",
         support_cutesv="4", default_view_reason="not applicable",
         named_near_gene="not applicable", named_near_basis="not applicable")
u2 = row("u2", ("chr9", 7_000_300, "GENEE", "panel", "40", "9p24.1"),
         ("chr5", 2_000_600, "5q31.1", "cytoband", "", "5q31.1"), strands="++",
         known_pair="t(5;9)(q31;p24)", entity="constructed entity", tier="emerging",
         match_quality="full", reportable="yes", default_view="no",
         default_view_reason="support below the default view",
         evidence="2 molecules; 1 caller", support_molecules="2", named_near_gene="no",
         named_near_basis="640000 bp from GENEE (no window: limit 100000 bp)")
got, _ = run([u1, u2], "--complete-rows", columns=NEAR_COLS)
check("no member at its genes: the cells of the member the name came from, "
      "not those of a member without a name",
      len(got) == 1 and got[0]["sv_id"] == "u1"
      and got[0]["known_pair"] == "t(5;9)(q31;p24)"
      and (got[0]["named_near_gene"], got[0]["named_near_basis"])
      == ("no", "640000 bp from GENEE (no window: limit 100000 bp)"),
      f"{[(x['sv_id'], x['known_pair'], x['named_near_gene'], x['named_near_basis']) for x in got]}")
plain, plain_cols = run([u1, u2], "--complete-rows")
check("a table without the columns gets none",
      not [c for c in plain_cols if c.startswith("named_near") or c == "default_view_reason"])

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
