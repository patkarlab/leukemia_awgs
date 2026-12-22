#!/usr/bin/env python3
"""
test_panel_label_readers.py

A panel label is read through bin/panel_labels.py and nowhere else.
Constructed labels and rows with made-up symbols; no panel of the
repository and no patient data.

    python3 tests/test_panel_label_readers.py
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import panel_labels  # noqa: E402

PASSED = 0


def check(cond, what):
    global PASSED
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)
    PASSED += 1


# 1. the shared reader
check(panel_labels.components("GENEA,GENEB") == ["GENEA", "GENEB"], "comma-joined label")
check(panel_labels.components("genea/GENEB") == ["GENEA", "GENEB"], "slash-joined label, upper-cased")
check(panel_labels.components("GENEA+GENEB") == ["GENEA", "GENEB"], "plus-joined label")
check(panel_labels.components("GENEA_LOCUS") == ["GENEA_LOCUS"], "an entry is left whole")
check(panel_labels.components("GENEA, GENEB/GENEC") == ["GENEA", "GENEB", "GENEC"], "mixed joiners")
check(panel_labels.components(None) == [], "no label")
check(panel_labels.token_list("GENEB_LOCUS/GENEA") == ["GENEB", "GENEA"], "token_list keeps label order, drops the suffix")
check(set(panel_labels.token_list("GENEB,GENEA_GENEC")) == set(panel_labels.norm_tokens("GENEB,GENEA_GENEC")),
      "token_list and norm_tokens agree on the tokens")
check(panel_labels.flat_label("GENEA/GENEB+GENEC") == "GENEA_GENEB_GENEC", "flat_label")
check(panel_labels.flat_label("GENEA,GENEB") == "GENEA,GENEB", "flat_label keeps commas")

# 2. the somatic filter keeps a gene of a comma-joined interval
d = Path(tempfile.mkdtemp())
(d / "panel.bed").write_text(
    "chr1\t100\t900\tGENEA,GENEB\n"
    "chr2\t100\t900\tGENEC/GENED\n"
    "chr3\t100\t900\tGENEE+GENEF\n"
    "chr4\t100\t900\tGENEG_LOCUS\n"
    "chr5\t100\t900\tGENEH\n")
(d / "aliases.tsv").write_text("alias\tsymbol\n")
(d / "loci.tsv").write_text("prefix\n")
COLS = ["chrom", "pos", "ref", "alt", "qual", "variant_type", "gene", "transcript",
        "biotype", "canonical", "consequence", "impact", "exon", "domains", "rs_id",
        "pop_af_max", "pop_af_max_source", "clinvar_sig", "tumor_af", "REF_COUNT",
        "ALT_COUNT", "DP", "hgvsc", "hgvsp"]
GENES = ["GENEA", "GENEB", "GENEC", "GENED", "GENEE", "GENEF", "GENEG", "GENEH", "GENEZ"]
with open(d / "S_somatic_candidates.tsv", "w") as fh:
    fh.write("\t".join(COLS) + "\n")
    for n, g in enumerate(GENES):
        fh.write("\t".join([f"chr{n + 1}", "500", "A", "T", "40", "SNV", g, "T1",
                            "protein_coding", "YES", "missense_variant", "MODERATE",
                            "2/5", ".", ".", ".", ".", ".", "0.4", "30", "20", "50",
                            "c.1A>T", "p.X1Y"]) + "\n")
p = subprocess.run([sys.executable, str(REPO / "bin" / "filter_al_somatic_candidates.py"),
                    "--panel-bed", str(d / "panel.bed"), "--input", str(d / "S_somatic_candidates.tsv"),
                    "--outdir", str(d / "out"), "--aliases", str(d / "aliases.tsv"),
                    "--excluded-loci", str(d / "loci.tsv")], capture_output=True, text=True)
check(p.returncode == 0, "filter runs: " + p.stderr[-300:])
rows = list(csv.DictReader(open(d / "out" / "S_somatic_candidates.al_filtered.tsv"), delimiter="\t"))
label = {r["gene"]: r["panel_label"] for r in rows}
check("GENEA" in label and "GENEB" in label, "both genes of a comma-joined interval are on the panel")
check(label.get("GENEA") == "GENEA,GENEB", "their panel label is the interval's label")
check(label.get("GENEC") == "GENEC_GENED" and label.get("GENED") == "GENEC_GENED", "slash-joined label as before")
check(label.get("GENEE") == "GENEE_GENEF" and "GENEF" in label, "plus-joined label as before")
check("GENEG" not in label, "an entry with a suffix is not split into a gene, as before")
check(label.get("GENEH") == "GENEH", "single-gene label")
check("GENEZ" not in label, "a gene of no interval stays off the panel")

# 3. the gate, with the repository's own patterns, refuses a split outside the reader
g = Path(tempfile.mkdtemp())
(g / "code").mkdir()
(g / "code" / "panel_labels.py").write_text('def f(label):\n    return label.split(",")\n')
(g / "code" / "reader.py").write_text(
    'import panel_labels\n'
    'def a(raw_name):\n    return raw_name.replace("+", "/").split("/")\n'
    'def b(label):\n    return label.upper().split(",")\n'
    'def c(x):\n    return x.upper().replace("_", "/")\n'
    'def ok(label):\n    return panel_labels.components(label)\n'
    '# a comment may say label.split(",") without failing\n')
(g / "genes.bed").write_text("chr1\t1\t2\tGENEA\n")
pat = (REPO / "assets" / "code_scan_patterns.tsv").read_text().replace(
    "bin/panel_labels.py", "code/panel_labels.py")
(g / "patterns.tsv").write_text(pat)
p = subprocess.run([sys.executable, str(REPO / "bin" / "check_code_symbols.py"), "--base", str(g),
                    "--code", str(g / "code"), "--gene-bed", str(g / "genes.bed"),
                    "--patterns", str(g / "patterns.tsv")], capture_output=True, text=True)
check(p.returncode == 1, "gate fails on a label split outside the shared reader")
for line in (3, 5, 7):
    check(f"code/reader.py:{line}\tlabel_split" in p.stdout, f"split on line {line} is reported")
check("code/reader.py:9" not in p.stdout and "code/reader.py:10" not in p.stdout,
      "the shared reader's call and a comment are not reported")
check("code/panel_labels.py" not in p.stdout, "the shared reader itself is exempt")

print(f"all {PASSED} checks passed")
