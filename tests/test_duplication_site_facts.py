#!/usr/bin/env python3
"""
test_duplication_site_facts.py

Tests the three columns that say where a row of a duplication caller lies
and how its reads agree (bin/duplication_facts.py, written by
bin/call_tandem_dup.py and bin/call_intragenic_dup.py with --site-facts):
exon_overlap, in_simple_repeat and read_length_spread_bp; and how the steps
and the panel block hand the two files over.

Every contig, gene, transcript, read and position is made up. No patient
data.

The reading (duplication_facts)
-------------------------------
  1. the coding exons of a gene                 by gene, whatever its case;
                                                two chromosomes; a gene the
                                                table does not hold; no
                                                table; a table without a
                                                needed column
  2. the simple repeats of a chromosome         plain and gzip; intervals
                                                that touch are one; another
                                                chromosome is not read; no
                                                BED
  3. sharing a base                             the first and the last base;
                                                the base before and the base
                                                after; nothing to share with
  4. what a tandem row covers                   the stated length before the
                                                point, after it, or both;
                                                none without a position
  5. what an intragenic row covers              from one position to the
                                                other, both part of it
  6. the three cells                            yes, no, not assessed; the
                                                spread of several lengths,
                                                of one, of none
The tandem caller
-----------------
  7. without --site-facts                       the table it wrote before
  8. with it and both files                     three columns, last; a row
                                                that repeats bases of a
                                                coding exon; a row in an
                                                intron; a row in a simple
                                                repeat; the spread of the
                                                lengths its reads carry
  9. the side the bases are repeated on         an exon that lies only after
                                                the point is not overlapped
                                                by a row that repeats the
                                                bases before it
 10. with it and no file                        not assessed, twice; the
                                                spread still a number
 11. a gene the table does not hold             not assessed
The intragenic caller
---------------------
 12. without --site-facts                       the table it wrote before
 13. with it and both files                     an exon inside the stretch;
                                                a simple repeat at one of
                                                the two positions, and one
                                                only inside the stretch; the
                                                spread of the spans
The steps, the tracks and the panel block
-----------------------------------------
 14. the two steps                              take the table and the BED
                                                in folders of their own and
                                                hand them over only with the
                                                other facts, and only when
                                                they are files
 15. the two tracks                             hand the table of the panel
                                                over when its block names
                                                one and asks for the facts
 16. conf/panels.config, nextflow.config        the block that asks for the
                                                facts names a table for each
                                                reference, with its checksum;
                                                the two BEDs are parameters
 17. the tables of the panel                    hold coding exons for every
                                                gene the duplication targets
                                                name, on the reference of
                                                its row

Usage
-----
    python3 tests/test_duplication_site_facts.py
Exit status 0 when every check passes, 1 otherwise. Needs pysam (the awgs_sv
environment); without it the test fails and says so.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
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
SITE = ["exon_overlap", "in_simple_repeat", "read_length_spread_bp"]
EXON_HEAD = "chrom\tstart\tend\tgene\ttranscript\tpart\tparts\ttranscript_in_annotation\n"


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


def exon_rows(*rows):
    return EXON_HEAD + "".join(
        f"{c}\t{s}\t{e}\t{g}\tTX_{g}.1\t{n}\t{len(rows)}\tthe version the table names\n"
        for n, (c, s, e, g) in enumerate(rows, start=1))


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        print("The reading")
        exons = tmp / "exons.tsv"
        exons.write_text("# a made-up head line\n" + exon_rows(
            ("ctgA", 300, 400, "GENEA"), ("ctgA", 100, 200, "GENEA"),
            ("ctgB", 50, 60, "GENEA"), ("ctgA", 900, 950, "GENEB")))
        found = facts.coding_exons(exons, "genea")
        check("1 the coding exons of a gene are read by its name, whatever its case, sorted, "
              "chromosome by chromosome",
              found == {"ctgA": [(100, 200), (300, 400)], "ctgB": [(50, 60)]}, str(found))
        check("1 a gene the table does not hold, and no table: none",
              facts.coding_exons(exons, "GENEZ") is None and facts.coding_exons(None, "GENEA") is None)
        short = tmp / "short.tsv"
        short.write_text("chrom\tstart\tgene\nctgA\t1\tGENEA\n")
        try:
            facts.coding_exons(short, "GENEA")
            refused = False
        except ValueError as exc:
            refused = "no column end" in str(exc)
        check("1 a table without a needed column is refused, by name", refused)

        bed = tmp / "repeats.bed"
        bed.write_text("ctgA\t500\t520\nctgA\t100\t110\nctgA\t110\t130\nctgA\t125\t140\n"
                       "ctgAB\t1\t9\nctgB\t7\t8\n")
        packed = tmp / "repeats.bed.gz"
        with gzip.open(packed, "wt") as fh:
            fh.write(bed.read_text())
        check("2 the simple repeats of one chromosome, sorted; intervals that touch or overlap "
              "are one; a chromosome whose name only begins the same is not read",
              facts.simple_repeats(bed, "ctgA") == [(100, 140), (500, 520)],
              str(facts.simple_repeats(bed, "ctgA")))
        check("2 a gzip BED reads the same; no BED: none; a chromosome without a repeat: no interval",
              facts.simple_repeats(packed, "ctgA") == facts.simple_repeats(bed, "ctgA")
              and facts.simple_repeats(None, "ctgA") is None
              and facts.simple_repeats(bed, "ctgZ") == [])

        some = [(10, 20), (30, 40)]
        check("3 a stretch shares a base with the first base and with the last base of an interval",
              facts.touches(some, (0, 11)) and facts.touches(some, (19, 25))
              and facts.touches(some, (39, 90)) and facts.touches(some, (12, 13)))
        check("3 the base before an interval and the base after it share nothing; nor does "
              "a stretch between two, an empty stretch, or a list without an interval",
              not facts.touches(some, (0, 10)) and not facts.touches(some, (20, 30))
              and not facts.touches(some, (40, 90)) and not facts.touches(some, (15, 15))
              and not facts.touches([], (0, 100)))

        check("4 a tandem row covers the stated length before the point, after it, or both "
              "when the check found neither side",
              facts.tandem_stretch("101", "10", "upstream") == (90, 100)
              and facts.tandem_stretch("101", "10", "downstream") == (100, 110)
              and facts.tandem_stretch("101", "10", "no_sequence") == (90, 110)
              and facts.tandem_stretch("5", "10", "upstream") == (0, 4))
        check("4 a row without a position or a length covers nothing",
              facts.tandem_stretch("not stated", "10", "upstream") is None
              and facts.tandem_stretch("101", "", "upstream") is None
              and facts.tandem_stretch("0", "10", "upstream") is None)
        check("5 an intragenic row covers from one position to the other, both part of it, "
              "whichever is named first; none without the two",
              facts.junction_stretch("200", "100") == (99, 200)
              and facts.junction_stretch("100", "200") == (99, 200)
              and facts.junction_stretch("100", "100") == (99, 100)
              and facts.junction_stretch("not applicable", "100") is None)

        check("6 exon_overlap: yes, no, another chromosome no; not assessed without exons "
              "or without a stretch",
              facts.exon_overlap(found, "ctgA", (199, 250)) == "yes"
              and facts.exon_overlap(found, "ctgA", (200, 300)) == "no"
              and facts.exon_overlap(found, "ctgZ", (100, 200)) == "no"
              and facts.exon_overlap(None, "ctgA", (100, 200)) == "not assessed"
              and facts.exon_overlap(found, "ctgA", None) == "not assessed")
        repeats = facts.simple_repeats(bed, "ctgA")
        check("6 in_simple_repeat: yes when one of the stretches lies in one, no when none does; "
              "not assessed without repeats, without a stretch, or with one that is missing",
              facts.in_simple_repeat(repeats, [(0, 50), (139, 150)]) == "yes"
              and facts.in_simple_repeat(repeats, [(0, 100), (140, 500)]) == "no"
              and facts.in_simple_repeat(None, [(0, 50)]) == "not assessed"
              and facts.in_simple_repeat(repeats, []) == "not assessed"
              and facts.in_simple_repeat(repeats, [(100, 101), None]) == "not assessed")
        check("6 the spread is the longest length less the shortest: several, one, none",
              facts.length_spread([30, 36, 33]) == "6" and facts.length_spread([30]) == "0"
              and facts.length_spread([]) == "not assessed")
        check("6 the three columns have the names the report and the default view read",
              facts.SITE_COLUMNS == SITE)

        try:
            import pysam
        except ImportError:
            check("pysam can be imported (the callers need it; run this test in "
                  "the awgs_sv environment)", False)
            print(f"\n{PASSES} passed, {len(FAILURES)} failed")
            return 1

        rng = random.Random(20261226)
        seq = "".join(rng.choice("ACGT") for _ in range(60_000))
        fasta = tmp / "ref.fa"
        fasta.write_text(">ctgA\n" + "\n".join(seq[i:i + 60] for i in range(0, len(seq), 60)) + "\n")
        pysam.faidx(str(fasta))
        panel = tmp / "panel.bed"
        panel.write_text("ctgA\t0\t60000\tGENEA\n")
        model = tmp / "model.bed"
        model.write_text("ctgA\t20000\t50000\tGENEA\n")
        header = pysam.AlignmentHeader.from_dict(
            {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": "ctgA", "LN": len(seq)}]})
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

        # Three tandem duplications, each in six of twelve reads. Each read
        # repeats the bases before the point. At 25,000 four reads carry 30
        # bases and two carry 33 (the caller keeps lengths within 15 per cent
        # of each other in one row); at 35,000 and 45,000 all six carry 30.
        sites = (25_000, 35_000, 45_000)
        for site in sites:
            for i in range(12):
                s, e = site - 400, site + 400
                n = 33 if (site == 25_000 and i < 2) else 30
                if i < 6:
                    read(f"dup_{site}_{i}", s, [(0, site - s), (1, n), (0, e - site)],
                         seq[s:site] + seq[site - n:site] + seq[site:e])
                else:
                    read(f"plain_{site}_{i}", s, [(0, e - s)], seq[s:e])
        # One intragenic junction, three split reads whose first positions
        # differ by a few bases: spans of 5,000, 4,990 and 4,970.
        acceptor, donor = 22_000, 27_000
        for i, shift in enumerate((0, 10, 30)):
            read(f"split_{i}", acceptor + shift, [(0, 300), (4, 300)],
                 seq[acceptor + shift:acceptor + shift + 300] + seq[donor:donor + 300],
                 [("SA", f"ctgA,{donor + 1},+,300S300M,60,0;")])
        records.sort(key=lambda a: a.reference_start)
        bam = tmp / "reads.bam"
        with pysam.AlignmentFile(str(bam), "wb", header=header) as out:
            for a in records:
                out.write(a)
        pysam.index(str(bam))

        # Coding exons of the made-up transcript: one that ends in the bases
        # the row at 25,000 repeats; one that begins just after the point at
        # 35,000, which that row does not repeat; one inside the stretch of
        # the intragenic row. Simple repeats: one over the bases the row at
        # 45,000 repeats, one at the acceptor of the intragenic row, and
        # further on one that lies only inside its stretch.
        gene_exons = tmp / "gene_exons.tsv"
        gene_exons.write_text("# made up\n" + exon_rows(
            ("ctgA", 24_900, 24_990, "GENEA"), ("ctgA", 35_000, 35_020, "GENEA"),
            ("ctgA", 24_000, 24_100, "GENEA")))
        gene_repeats = tmp / "gene_repeats.bed.gz"
        with gzip.open(gene_repeats, "wt") as fh:
            fh.write("ctgA\t21990\t22005\nctgA\t44960\t45010\nctgA\t23000\t23050\n")

        print("The tandem caller")
        base = ["--bam", bam, "--fasta", fasta, "--gene", "GENEA", "--panel-bed", panel,
                "--sample", "S", "--min-len", "12", "--max-len", "500", "--min-support", "3"]
        before = tmp / "t.before.tsv"
        rc0, err0 = run("call_tandem_dup.py", *base, "--gene-model", model, "--read-lengths",
                        "--no-empty-cells", "--output", before)
        both = tmp / "t.both.tsv"
        rc1, err1 = run("call_tandem_dup.py", *base, "--gene-model", model, "--read-lengths",
                        "--no-empty-cells", "--site-facts", "--coding-exons", gene_exons,
                        "--simple-repeats", gene_repeats, "--output", both)
        check("the tandem caller runs without and with --site-facts", rc0 == 0 and rc1 == 0, err0 + err1)
        if rc0 or rc1:
            return finish()
        cols0, rows0 = table(before)
        cols1, rows1 = table(both)
        check("7 without --site-facts the table has none of the three columns",
              not set(SITE) & set(cols0) and len(rows0) == 3, f"{cols0} {len(rows0)}")
        check("8 with it the three columns stand last and every other cell is as before",
              cols1 == cols0 + SITE and [{c: r[c] for c in cols0} for r in rows1] == rows0)
        by_site = {int(r["ref_pos"]) - 1: r for r in rows1}
        check("8 the rows are the three made-up duplications, each repeating the bases before its point",
              sorted(by_site) == list(sites)
              and all(r["duplicated_side"] == "upstream" for r in rows1), str(sorted(by_site)))
        check("8 a row that repeats bases of a coding exon overlaps it; a row in an intron does not",
              by_site[25_000]["exon_overlap"] == "yes" and by_site[45_000]["exon_overlap"] == "no",
              str([(k, r["exon_overlap"]) for k, r in by_site.items()]))
        check("8 a row whose repeated bases lie in a simple repeat says so; the others say no",
              [by_site[s]["in_simple_repeat"] for s in sites] == ["no", "no", "yes"],
              str([by_site[s]["in_simple_repeat"] for s in sites]))
        check("8 the spread is the longest length among the reads less the shortest: "
              "3 where two reads carry 33 and four carry 30, 0 where all agree",
              [by_site[s]["read_length_spread_bp"] for s in sites] == ["3", "0", "0"],
              str([by_site[s]["read_length_spread_bp"] for s in sites]))
        check("9 an exon that lies only after the point is not overlapped by a row that repeats "
              "the bases before it",
              by_site[35_000]["exon_overlap"] == "no")
        bare = tmp / "t.bare.tsv"
        rc2, err2 = run("call_tandem_dup.py", *base, "--gene-model", model, "--read-lengths",
                        "--no-empty-cells", "--site-facts", "--output", bare)
        _c, rows2 = table(bare) if rc2 == 0 else ([], [])
        check("10 with --site-facts and no file: not assessed, twice; the spread is still a number; "
              "no cell is empty",
              rc2 == 0 and len(rows2) == 3
              and all(r["exon_overlap"] == r["in_simple_repeat"] == "not assessed" for r in rows2)
              and sorted(r["read_length_spread_bp"] for r in rows2) == ["0", "0", "3"]
              and all(v != "" for r in rows2 for v in r.values()), err2)
        other = tmp / "other_exons.tsv"
        other.write_text(exon_rows(("ctgA", 24_900, 24_990, "GENEZ")))
        absent = tmp / "t.absent.tsv"
        rc3, err3 = run("call_tandem_dup.py", *base, "--gene-model", model, "--read-lengths",
                        "--no-empty-cells", "--site-facts", "--coding-exons", other,
                        "--simple-repeats", gene_repeats, "--output", absent)
        _c, rows3 = table(absent) if rc3 == 0 else ([], [])
        check("11 a gene the table of coding exons does not hold is not assessed; "
              "the simple repeats are still read",
              rc3 == 0 and all(r["exon_overlap"] == "not assessed" for r in rows3)
              and sorted(r["in_simple_repeat"] for r in rows3) == ["no", "no", "yes"], err3)

        print("The intragenic caller")
        ibase = ["--bam", bam, "--gene", "GENEA", "--panel-bed", panel, "--sample", "S",
                 "--min-split-support", "3"]
        ibefore = tmp / "i.before.tsv"
        rc4, err4 = run("call_intragenic_dup.py", *ibase, "--gene-model", model,
                        "--no-empty-cells", "--output", ibefore)
        iboth = tmp / "i.both.tsv"
        rc5, err5 = run("call_intragenic_dup.py", *ibase, "--gene-model", model,
                        "--no-empty-cells", "--site-facts", "--coding-exons", gene_exons,
                        "--simple-repeats", gene_repeats, "--output", iboth)
        check("the intragenic caller runs without and with --site-facts",
              rc4 == 0 and rc5 == 0, err4 + err5)
        if rc4 or rc5:
            return finish()
        icols0, irows0 = table(ibefore)
        icols1, irows1 = table(iboth)
        check("12 without --site-facts the table has none of the three columns",
              not set(SITE) & set(icols0) and len(irows0) == 1, f"{icols0} {len(irows0)}")
        check("13 with it the three columns stand last and every other cell is as before",
              icols1 == icols0 + SITE and [{c: r[c] for c in icols0} for r in irows1] == irows0)
        row = irows1[0]
        check("13 an exon inside the stretch between the two positions is overlapped",
              row["exon_overlap"] == "yes", str(row))
        check("13 a simple repeat at one of the two positions: yes",
              row["in_simple_repeat"] == "yes", str(row))
        inner = tmp / "inner_repeats.bed"
        inner.write_text("ctgA\t23000\t23050\n")
        iinner = tmp / "i.inner.tsv"
        rc6, err6 = run("call_intragenic_dup.py", *ibase, "--gene-model", model,
                        "--no-empty-cells", "--site-facts", "--coding-exons", gene_exons,
                        "--simple-repeats", inner, "--output", iinner)
        _c, irows6 = table(iinner) if rc6 == 0 else ([], [])
        check("13 a simple repeat that lies only inside the stretch, at neither position: no",
              rc6 == 0 and irows6[0]["in_simple_repeat"] == "no", err6)
        check("13 the spread of the spans the split reads give: 30 for spans of 5,000, 4,990 and 4,970",
              row["read_length_spread_bp"] == "30" and row["split_read_support"] == "3", str(row))

    print("The steps, the tracks and the panel block")
    for name in ("focal_tandem_dup.nf", "focal_intragenic_dup.nf"):
        text = (REPO / "modules" / "local" / name).read_text()
        check(f"14 {name}: the table of coding exons and the BED of simple repeats come in folders "
              "of their own",
              "path(coding_exons, stageAs: 'coding_exons/*')" in text
              and "path simple_repeats, stageAs: 'simple_repeats/*'" in text)
        check(f"14 {name}: each is handed over only when it is a file, and only with the other facts",
              "coding_exons.toString().tokenize('/').last() != 'NO_FILE' ? \"--coding-exons ${coding_exons}\" : ''" in text
              and "simple_repeats.toString().tokenize('/').last() != 'NO_FILE' ? \"--simple-repeats ${simple_repeats}\" : ''" in text
              and re.search(r'def facts_arg = facts \? "[^"]*--site-facts \$\{exons_arg\} \$\{repeats_arg\}" : \'\'',
                            text) is not None
              and text.count("${exons_arg}") == 1 and text.count("${repeats_arg}") == 1)
    for name, key, param in (("hg38_track.nf", "coding_exons_hg38", "focal_dup_simple_repeat_bed_hg38"),
                             ("t2t_track.nf", "coding_exons_t2t", "focal_dup_simple_repeat_bed_t2t")):
        text = (REPO / "subworkflows" / "local" / name).read_text()
        check(f"15 {name}: the table of the panel ({key}) is handed over when the block asks for the "
              "facts and names one, and nothing otherwise",
              re.search(r"block\?\.duplication_facts && block\?\." + key + r"\s*"
                        r"\?\s*panelPath\(meta, '" + key + r"'\)\s*"
                        r":\s*\"\$\{projectDir\}/assets/NO_FILE\"", text) is not None)
        check(f"15 {name}: the BED of the run ({param}) is handed to the step, or nothing",
              f'file(params.{param} ?: "${{projectDir}}/assets/NO_FILE", checkIfExists: true)' in text)
    panels = (REPO / "conf" / "panels.config").read_text()
    config = (REPO / "nextflow.config").read_text()
    blocks = [b for b in re.split(r"\n        \}\n", panels) if re.search(r"\bduplication_facts\s*=\s*true", b)]
    files = {}
    for key in ("coding_exons_hg38", "coding_exons_t2t"):
        named = re.search(key + r'\s*=\s*"\$\{projectDir\}/(assets/[^"]+)"', blocks[0]) if len(blocks) == 1 else None
        files[key] = REPO / named.group(1) if named else None
    check("16 the one block that asks for the facts names a table of coding exons for each reference",
          len(blocks) == 1 and all(f is not None and f.is_file() for f in files.values()), str(files))
    check("16 the block records the first eight characters of the checksum of each table",
          all(f is not None and f.is_file()
              and re.search(key + r"\s*:\s*'" + hashlib.md5(f.read_bytes()).hexdigest()[:8] + "'", panels)
              for key, f in files.items()))
    rules = REPO / "assets" / "al_evidence_rules.tsv"
    check("16 the block records the checksum of the evidence rules as they stand",
          re.search(r"evidence_rules\s*:\s*'" + hashlib.md5(rules.read_bytes()).hexdigest()[:8] + "'",
                    panels) is not None)
    check("16 the simple repeats of each reference are parameters of the run",
          re.search(r"\n\s*focal_dup_simple_repeat_bed_hg38\s*=", config) is not None
          and re.search(r"\n\s*focal_dup_simple_repeat_bed_t2t\s*=", config) is not None)

    targets = REPO / "assets" / "focal_duplication_targets.tsv"
    with open(targets, newline="") as fh:
        wanted = [(r["gene"], r["reference"]) for r in csv.DictReader(fh, delimiter="\t")]
    missing = [(g, ref) for g, ref in wanted
               if files.get(f"coding_exons_{ref}") is None
               or facts.coding_exons(files[f"coding_exons_{ref}"], g) is None]
    check("17 the tables hold coding exons for every gene the duplication targets name, on the "
          "reference of its row", bool(wanted) and not missing, f"without: {missing}")
    return finish()


def finish() -> int:
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
