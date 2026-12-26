#!/usr/bin/env python3
"""
test_duplication_facts.py

Tests what a panel may ask the two duplication callers to add to their tables
(bin/duplication_facts.py, read by bin/call_tandem_dup.py and
bin/call_intragenic_dup.py): the column inside_named_gene, and no empty cell.

Every contig, gene, read and position is made up. No patient data.

The reading (duplication_facts)
-------------------------------
  1. the interval of a gene in a gene model           one row; several rows of
                                                      one chromosome; none; two
                                                      chromosomes
  2. inside                                           yes, no, the two ends of
                                                      the interval, another
                                                      chromosome, no interval,
                                                      no position
  3. fill                                             the word of the column,
                                                      "not assessed" without
                                                      one, a filled cell kept
The tandem caller
-----------------
  4. without the two options                          the table it always
                                                      wrote, an empty cell
                                                      where it had nothing to
                                                      say
  5. with the gene model                              one more column, last;
                                                      yes inside the gene, no
                                                      inside the panel
                                                      interval but outside the
                                                      gene; every other cell
                                                      as before
  6. with --no-empty-cells                            no empty cell; "none"
                                                      outside every hotspot
                                                      window and for a row
                                                      without a remark; "not
                                                      assessed" without a
                                                      file of windows
  7. a gene the gene model does not hold              not assessed
The intragenic caller
---------------------
  8. without the two options                          the table it always
                                                      wrote
  9. with both                                        yes when both
                                                      breakpoints lie inside
                                                      the gene, no when one
                                                      lies outside; no empty
                                                      cell, each with its word
The steps and the panel block
-----------------------------
 10. the two steps                                    hand the options over
                                                      only for a sample that
                                                      comes with a gene
                                                      model, and then test
                                                      the table for empty
                                                      cells
 11. the two tracks and conf/panels.config            the gene model is
                                                      handed over for a panel
                                                      whose block says
                                                      duplication_facts; the
                                                      new panel says so, no
                                                      other panel does

Usage
-----
    python3 tests/test_duplication_facts.py
Exit status 0 when every check passes, 1 otherwise. Needs pysam (the awgs_sv
environment); without it the test fails and says so.
"""

from __future__ import annotations

import csv
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
sys.path.insert(0, str(BIN))
import duplication_facts as facts  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def table(path):
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        return list(reader.fieldnames), list(reader)


def run(script, *args):
    res = subprocess.run([sys.executable, str(BIN / script)] + [str(a) for a in args],
                         capture_output=True, text=True)
    return res.returncode, res.stderr[-600:]


def panel_blocks_with(key):
    """The panel blocks of conf/panels.config whose text sets the key."""
    text = (REPO / "conf" / "panels.config").read_text()
    names, depth, inside, current, out = [], 0, None, None, []
    for line in text.splitlines():
        code = line.split("//")[0].strip()
        if inside is None and code.startswith("panels") and code.endswith("{"):
            inside = depth
        elif inside is not None and depth == inside + 1 and code.endswith("{"):
            current = code[:-1].strip()
            names.append(current)
        elif (inside is not None and depth == inside + 2 and current
              and re.match(rf"{re.escape(key)}\s*=\s*true\b", code)):
            out.append(current)
        depth += code.count("{") - code.count("}")
        if inside is not None and depth <= inside:
            inside = None
    return names, out


def _with_lengths(run, base, windows, model, tmp):
    """The table of the first alignment with every option of the panel."""
    out = tmp / "t.lengths.tsv"
    run("call_tandem_dup.py", *base, "--hotspot-bed", windows, "--gene-model",
        model, "--read-lengths", "--no-empty-cells", "--output", out)
    return out


def main() -> int:
    print("The reading")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        model = tmp / "model.bed"
        model.write_text("# a note\n"
                         "ctgA\t20000\t30000\tGENEA\n"
                         "ctgA\t40000\t41000\tGENEC\n"
                         "ctgA\t43000\t44000\tGENEC\n"
                         "ctgA\t50000\t51000\tGENED\n"
                         "ctgB\t100\t200\tGENED\n")
        check("the interval of a gene is its row of the gene model, whatever "
              "the case of the name",
              facts.gene_interval(model, "GENEA") == ("ctgA", 20000, 30000)
              and facts.gene_interval(model, " genea ") == ("ctgA", 20000, 30000))
        check("several rows of a gene on one chromosome are one interval, "
              "from the first start to the last end",
              facts.gene_interval(model, "GENEC") == ("ctgA", 40000, 44000))
        check("a gene without a row, a gene on two chromosomes and no gene "
              "model at all give no interval",
              facts.gene_interval(model, "GENEX") is None
              and facts.gene_interval(model, "GENED") is None
              and facts.gene_interval(None, "GENEA") is None)
    gene = ("ctgA", 20000, 30000)
    check("a position inside the gene is yes; one outside, or on another "
          "chromosome, is no",
          facts.inside(gene, "ctgA", [25000]) == "yes"
          and facts.inside(gene, "ctgA", ["25000", "26000"]) == "yes"
          and facts.inside(gene, "ctgA", [45000]) == "no"
          and facts.inside(gene, "ctgB", [25000]) == "no")
    check("the interval is read as the BED gives it: the first base is start "
          "+ 1 and the last is end",
          facts.inside(gene, "ctgA", [20001]) == "yes"
          and facts.inside(gene, "ctgA", [30000]) == "yes"
          and facts.inside(gene, "ctgA", [20000]) == "no"
          and facts.inside(gene, "ctgA", [30001]) == "no")
    check("two positions with one outside the gene are no",
          facts.inside(gene, "ctgA", [25000, 45000]) == "no")
    check("no interval, no position, or a position that is not a number: "
          "not assessed",
          facts.inside(None, "ctgA", [25000]) == "not assessed"
          and facts.inside(gene, "ctgA", []) == "not assessed"
          and facts.inside(gene, "ctgA", [""]) == "not assessed"
          and facts.inside(gene, "ctgA", [25000, "not applicable"])
          == "not assessed")
    filled = facts.fill({"a": "", "b": " ", "c": "kept", "d": "0"},
                        {"a": "none"})
    check("an empty cell takes the word of its column, or 'not assessed' "
          "without one; a cell that holds something is kept",
          filled == {"a": "none", "b": "not assessed", "c": "kept", "d": "0"},
          str(filled))

    try:
        import pysam
    except ImportError:
        check("pysam can be imported (the callers need it; run this test in "
              "the awgs_sv environment)", False)
        print(f"\n{PASSES} passed, {len(FAILURES)} failed")
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        rng = random.Random(20261224)
        seq = "".join(rng.choice("ACGT") for _ in range(60_000))
        fasta = tmp / "ref.fa"
        fasta.write_text(">ctgA\n" + "\n".join(
            seq[i:i + 60] for i in range(0, len(seq), 60)) + "\n")
        pysam.faidx(str(fasta))
        # The panel interval carries two genes and is far wider than either.
        panel = tmp / "panel.bed"
        panel.write_text("ctgA\t0\t60000\tGENEA,GENEB\n")
        model = tmp / "model.bed"
        model.write_text("ctgA\t20000\t30000\tGENEA\n")
        windows = tmp / "windows.bed"
        windows.write_text("ctgA\t24900\t25100\tmade-up window\n")

        header = pysam.AlignmentHeader.from_dict(
            {"HD": {"VN": "1.6", "SO": "coordinate"},
             "SQ": [{"SN": "ctgA", "LN": len(seq)}]})
        records = []

        def read(name, start, cigar, bases, tags=()):
            a = pysam.AlignedSegment(header)
            a.query_name = name
            a.query_sequence = bases
            a.flag = 0
            a.reference_id = 0
            a.reference_start = start
            a.mapping_quality = 60
            a.cigartuples = cigar
            a.query_qualities = pysam.qualitystring_to_array("I" * len(bases))
            for tag, value in tags:
                a.set_tag(tag, value)
            records.append(a)

        # Two tandem duplications of 30 bases, each in six of twelve reads:
        # one inside the gene and its window, one outside the gene.
        for site, where in ((25_000, "in"), (45_000, "out")):
            for i in range(12):
                s, e = site - 400, site + 400
                if i < 6:
                    read(f"dup_{where}_{i}", s,
                         [(0, site - s), (1, 30), (0, e - site)],
                         seq[s:site] + seq[site - 30:site] + seq[site:e])
                else:
                    read(f"plain_{where}_{i}", s, [(0, e - s)], seq[s:e])
        # Two intragenic junctions, three split reads each: both breakpoints
        # inside the gene, and one with its donor outside the gene.
        for name, acceptor, donor in (("in", 22_000, 27_000),
                                      ("out", 28_000, 40_000)):
            for i in range(3):
                read(f"split_{name}_{i}", acceptor, [(0, 300), (4, 300)],
                     seq[acceptor:acceptor + 300] + seq[donor:donor + 300],
                     [("SA", f"ctgA,{donor + 1},+,300S300M,60,0;")])
        records.sort(key=lambda a: a.reference_start)
        bam = tmp / "reads.bam"
        with pysam.AlignmentFile(str(bam), "wb", header=header) as out:
            for a in records:
                out.write(a)
        pysam.index(str(bam))

        print("The tandem caller")
        base = ["--bam", bam, "--fasta", fasta, "--gene", "GENEA",
                "--label", "GENEA-dup", "--panel-bed", panel,
                "--sample", "made_up", "--min-len", 12]
        plain, both, bare = tmp / "t.plain.tsv", tmp / "t.both.tsv", tmp / "t.bare.tsv"
        rc_plain = run("call_tandem_dup.py", *base, "--hotspot-bed", windows,
                       "--output", plain)
        rc_both = run("call_tandem_dup.py", *base, "--hotspot-bed", windows,
                      "--gene-model", model, "--no-empty-cells",
                      "--output", both)
        rc_bare = run("call_tandem_dup.py", *base, "--no-empty-cells",
                      "--gene-model", model, "--output", bare)
        check("the caller runs with and without the options",
              rc_plain[0] == 0 and rc_both[0] == 0 and rc_bare[0] == 0,
              f"{rc_plain} {rc_both} {rc_bare}")
        cols_plain, rows_plain = table(plain)
        cols_both, rows_both = table(both)
        by_pos = {r["ref_pos"]: r for r in rows_both}
        check("without the options the table has the columns it always had "
              "and two calls, the one outside the window of the hotspot file "
              "with an empty cell there",
              facts.INSIDE_COLUMN not in cols_plain and len(rows_plain) == 2
              and sorted(r["hotspot"] for r in rows_plain)
              == ["", "made-up window"], str(rows_plain)[:400])
        check("... and the call with nothing to remark has an empty note",
              any(r["note"] == "" and r["confidence"] == "high"
                  for r in rows_plain), str([(r["note"], r["confidence"])
                                             for r in rows_plain]))
        check("with the gene model the table has one more column, last",
              cols_both == cols_plain + [facts.INSIDE_COLUMN], str(cols_both))
        inside_of = {r["ref_pos"]: r[facts.INSIDE_COLUMN] for r in rows_both}
        check("the call inside the gene says yes, and the call inside the "
              "panel interval but outside the gene says no, under the same "
              "label",
              sorted(inside_of.values()) == ["no", "yes"]
              and all(20000 < int(p) <= 30000 for p, v in inside_of.items()
                      if v == "yes")
              and {r["label"] for r in rows_both} == {"GENEA-dup"},
              str(inside_of))
        check("no cell is empty: outside every window the hotspot cell says "
              "none, and a call without a remark has the note none",
              all(v.strip() for r in rows_both for v in r.values())
              and sorted(r["hotspot"] for r in rows_both)
              == ["made-up window", "none"]
              and any(r["note"] == "none" for r in rows_both),
              str(rows_both)[:400])
        same = all(
            by_pos[r["ref_pos"]][c] == r[c] or r[c] == ""
            for r in rows_plain for c in cols_plain)
        check("every cell that held something is what it was",
              same and len(rows_both) == len(rows_plain))
        _, rows_bare = table(bare)
        check("without a file of windows the hotspot cell says not assessed",
              rows_bare and {r["hotspot"] for r in rows_bare} == {"not assessed"},
              str([r["hotspot"] for r in rows_bare]))
        cells = subprocess.run(
            [sys.executable, str(BIN / "check_table_cells.py"), "--table", str(both)],
            capture_output=True, text=True)
        cells_plain = subprocess.run(
            [sys.executable, str(BIN / "check_table_cells.py"), "--table", str(plain)],
            capture_output=True, text=True)
        check("the pipeline's test of empty cells passes on the table with "
              "the options and fails on the one without",
              cells.returncode == 0 and cells_plain.returncode != 0,
              f"{cells.returncode} {cells_plain.returncode}")
        other = tmp / "t.other.tsv"
        empty_model = tmp / "empty_model.bed"
        empty_model.write_text("ctgA\t100\t200\tGENEZ\n")
        rc_other = run("call_tandem_dup.py", *base, "--gene-model", empty_model,
                       "--output", other)
        _, rows_other = table(other)
        check("a gene the gene model does not hold: every call says not "
              "assessed",
              rc_other[0] == 0 and rows_other
              and {r[facts.INSIDE_COLUMN] for r in rows_other} == {"not assessed"},
              str(rc_other))

        print("The length most reads of a call carry")
        check("the commonest length is the one most reads carry, with their "
              "number",
              facts.commonest_length([28, 32, 32, 36, 32], 30) == (32, 3))
        check("equally many reads at several lengths: the one nearest the "
              "stated length, and of two equally near the shorter",
              facts.commonest_length([30, 30, 36, 36, 40], 35) == (36, 2)
              and facts.commonest_length([30, 30, 36, 36], 33) == (30, 2))
        check("no read: nothing is stated, and the cells say not assessed",
              facts.commonest_length([], 30) == (None, 0)
              and set(facts.read_length_cells([], 30).values()) == {"not assessed"})
        # One site inside the gene: three reads carry 28 bases, eight carry
        # 30 and five carry none. The caller states a running mean cut to a
        # whole number at each read, shortest first: 28.
        records.clear()
        site = 25_000
        for i, n in enumerate([28] * 3 + [30] * 8 + [0] * 5):
            s, e = site - 400, site + 400
            if n:
                read(f"len_{n}_{i}", s, [(0, site - s), (1, n), (0, e - site)],
                     seq[s:site] + seq[site - n:site] + seq[site:e])
            else:
                read(f"len_plain_{i}", s, [(0, e - s)], seq[s:e])
        bam_lengths = tmp / "lengths.bam"
        with pysam.AlignmentFile(str(bam_lengths), "wb", header=header) as out:
            for a in records:
                out.write(a)
        pysam.index(str(bam_lengths))
        lbase = ["--bam", bam_lengths, "--fasta", fasta, "--gene", "GENEA",
                 "--label", "GENEA-dup", "--panel-bed", panel,
                 "--sample", "made_up", "--min-len", 12]
        lplain, lwith = tmp / "l.plain.tsv", tmp / "l.with.tsv"
        rc_lp = run("call_tandem_dup.py", *lbase, "--output", lplain)
        rc_lw = run("call_tandem_dup.py", *lbase, "--gene-model", model,
                    "--read-lengths", "--no-empty-cells", "--output", lwith)
        cols_lp, rows_lp = table(lplain)
        cols_lw, rows_lw = table(lwith)
        check("the caller runs with and without --read-lengths, and finds "
              "one call of eleven reads",
              rc_lp[0] == 0 and rc_lw[0] == 0 and len(rows_lp) == 1
              and len(rows_lw) == 1 and rows_lp[0]["support_reads"] == "11",
              f"{rc_lp} {rc_lw} {rows_lp}"[:400])
        check("with it the table has three more columns, last, after the "
              "column of the gene model",
              cols_lw == cols_lp + [facts.INSIDE_COLUMN] + facts.READ_LENGTH_COLUMNS,
              str(cols_lw))
        check("without it the table has the columns it always had",
              not set(facts.READ_LENGTH_COLUMNS) & set(cols_lp)
              and facts.INSIDE_COLUMN not in cols_lp, str(cols_lp))
        check("the caller states 28 bases, not in frame; most reads carry "
              "30: eight reads, in frame",
              rows_lw and rows_lw[0]["dup_length_bp"] == "28"
              and rows_lw[0]["in_frame"] == "no"
              and [rows_lw[0][c] for c in facts.READ_LENGTH_COLUMNS]
              == ["30", "8", "yes"], str(rows_lw)[:400])
        check("the caller's own cells are what they are without the option",
              rows_lw and all(rows_lw[0][c] == rows_lp[0][c] or rows_lp[0][c] == ""
                              for c in cols_lp))
        check("on the first alignment every read of a call carries the "
              "stated length: the three cells repeat it",
              rc_both[0] == 0 and [
                  [r[c] for c in facts.READ_LENGTH_COLUMNS]
                  for r in table(_with_lengths(run, base, windows, model, tmp))[1]]
              == [["30", "6", "yes"], ["30", "6", "yes"]])

        print("The intragenic caller")
        ibase = ["--bam", bam, "--gene", "GENEA", "--label", "GENEA-PTD",
                 "--panel-bed", panel, "--sample", "made_up",
                 "--min-span", 1000, "--max-span", 100000,
                 "--min-split-support", 2]
        iplain, iboth = tmp / "i.plain.tsv", tmp / "i.both.tsv"
        rc_ip = run("call_intragenic_dup.py", *ibase, "--output", iplain)
        rc_ib = run("call_intragenic_dup.py", *ibase, "--gene-model", model,
                    "--no-empty-cells", "--output", iboth)
        icols_plain, irows_plain = table(iplain)
        icols_both, irows_both = table(iboth)
        check("without the options the table has the columns it always had, "
              "two junctions, and empty cells where it had nothing to say",
              rc_ip[0] == 0 and facts.INSIDE_COLUMN not in icols_plain
              and len(irows_plain) == 2
              and all(r["elevated_exons"] == "" and r["max_exon_ratio"] == ""
                      and r["insertion_length_bp"] == "" for r in irows_plain),
              f"{rc_ip} {irows_plain}"[:500])
        iinside = {(r["acceptor_pos"], r["donor_pos"]): r[facts.INSIDE_COLUMN]
                   for r in irows_both}
        check("with the gene model: yes when both breakpoints lie inside the "
              "gene, no when the donor lies outside it",
              rc_ib[0] == 0 and icols_both == icols_plain + [facts.INSIDE_COLUMN]
              and iinside == {("22001", "27001"): "yes",
                              ("28001", "40001"): "no"}, f"{rc_ib} {iinside}")
        check("no cell is empty: the exons were not compared (not assessed) "
              "and no insertion gives a length (not applicable)",
              all(v.strip() for r in irows_both for v in r.values())
              and {r["elevated_exons"] for r in irows_both} == {"not assessed"}
              and {r["max_exon_ratio"] for r in irows_both} == {"not assessed"}
              and {r["insertion_length_bp"] for r in irows_both}
              == {"not applicable"}, str(irows_both)[:400])
        ikey = {(r["acceptor_pos"], r["donor_pos"]): r for r in irows_both}
        check("every cell that held something is what it was",
              all(ikey[(r["acceptor_pos"], r["donor_pos"])][c] == r[c]
                  or r[c] == "" for r in irows_plain for c in icols_plain))

    print("The steps and the panel block")
    for name, script in (("focal_tandem_dup.nf", "call_tandem_dup.py"),
                         ("focal_intragenic_dup.nf", "call_intragenic_dup.py")):
        text = (REPO / "modules" / "local" / name).read_text()
        check(f"{name}: the sample comes with a gene model, staged in a "
              "folder of its own, and the options are handed over only when "
              "it is a file",
              "path(gene_model, stageAs: 'gene_model/*')" in text
              and "def facts = gene_model.toString().tokenize('/').last() != 'NO_FILE'" in text
              and re.search(r'facts \? "--gene-model \$\{gene_model\}( --read-lengths)? '
                            r'--no-empty-cells --site-facts \$\{exons_arg\} \$\{repeats_arg\}" : \'\'',
                            text) is not None
              and "${facts_arg}" in text)
        if script == "call_tandem_dup.py":
            check(f"{name}: with the gene model the caller is asked for the "
                  "length most reads carry",
                  re.search(r"facts\s*\?\s*\"[^\"]*--read-lengths[^\"]*\"\s*:\s*''",
                            text) is not None)
        check(f"{name}: the table is then tested for empty cells, and the "
              "script the caller imports is named for resume",
              'facts ? "check_table_cells.py --table ${meta.id}.${target.gene}.'
              in text and "${cells_check}" in text
              and "duplication_facts.py" in text and script in text)
    for name, key in (("hg38_track.nf", "hg38_genes"),
                      ("t2t_track.nf", "gene_model_t2t")):
        text = (REPO / "subworkflows" / "local" / name).read_text()
        check(f"{name}: the gene model of the panel ({key}) is handed over "
              "when the panel block says duplication_facts, and nothing "
              "otherwise",
              "def block = params.panels[meta.panel]" in text
              and re.search(r"block\?\.duplication_facts\s*"
                            r"\?\s*panelPath\(meta, '" + key + r"'\)\s*"
                            r":\s*\"\$\{projectDir\}/assets/NO_FILE\"", text)
              is not None)
    names, having = panel_blocks_with("duplication_facts")
    check("conf/panels.config: at least two panel blocks are found, one says "
          "duplication_facts, and it is a block that has a gene model on "
          "both references",
          len(names) >= 2 and len(having) == 1
          and all(re.search(rf"{k}\s*=", (REPO / "conf" / "panels.config")
                            .read_text().split(having[0] + " {", 1)[1]
                            .split("\n        }", 1)[0])
                  for k in ("hg38_genes", "gene_model_t2t")),
          f"blocks {names}; with the key {having}")

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
