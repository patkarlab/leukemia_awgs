#!/usr/bin/env python3
"""
test_small_variant_added_rows.py

Tests the two steps that add rows to the clinical small-variant table from
the reads themselves: bin/small_variant_rescue.py (alleles at positions
that have a copy elsewhere in the reference) and
bin/small_variant_duplications.py (the calls of the tandem-duplication
caller), with their modules and the table of positions.

Every gene, transcript, position, read, answer and sample is made up. The
reference is a made-up sequence in which one stretch stands twice. No
patient data, and no request leaves this machine: VariantValidator is a
stand-in that listens on this machine only.

The rescue
----------
  1. the counts                  which reads are counted at a position; the
                                 position and its copy apart and together
  2. the thresholds              applied to both places together; to the
                                 position alone with the targeted
                                 pipeline's value
  3. the table                   Rescue_Note at its place on every row; the
                                 added row where its position puts it; no
                                 row of the callers replaced; no empty cell
  4. the added row               every cell: names of the positions table,
                                 counts, words of the rules, the reason in
                                 the annotation columns
  5. the counts table            one row per listed allele
  6. the reference               a wrong base, a copy that does not fit, a
                                 contig the reference lacks: the step stops
  7. the positions table         what is refused
  8. the repository's table      fits the form; the copy positions and the
                                 targeted pipeline's
The duplication rows
--------------------
  9. the description             a duplication, an insertion that repeats
                                 nothing, one base; moved to its last place
 10. which calls                 starting view and insertion targets only
 11. the added rows              every cell of a call the reads agree on
 12. reads that do not agree     and reads not found again: not assessed,
                                 with the numbers; the row is still written
 13. marking                     same residues, or same place and length;
                                 another gene or length is not marked
 14. what was sent               chromosome, position and alleles; no label
 15. the table                   two columns at their places, no empty
                                 cell, no row lost; a sample without calls
Both
----
 16. the rules                   which rows differ from the targeted
                                 pipeline's
 17. the scripts stop            other columns in the column table
 18. columns and scripts         every column the column table gives to the
                                 two steps is named in its script
 19. the modules                 call the scripts with their tables, name
                                 the scripts they import, compare the rows,
                                 have a stub
"""

import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
ASSETS = REPO / "assets"
RULES = ASSETS / "small_variant_rules.tsv"
COLUMNS = ASSETS / "small_variant_columns.tsv"
POSITIONS = ASSETS / "small_variant_paralogue_positions.tsv"
RESCUE = BIN / "small_variant_rescue.py"
DUPLICATIONS = BIN / "small_variant_duplications.py"
MODULES = REPO / "modules" / "local"

sys.path.insert(0, str(BIN))
import small_variant_duplications as duplications  # noqa: E402
import small_variant_rescue as rescue  # noqa: E402
from small_variant_assets import Columns, Rules, read_table  # noqa: E402

SAMPLE = "MADEUP_SAMPLE_LABEL_9"
VERSION, ARCHIVE = "9.9.9", "vvta_made_up"
PASSES = 0
FAILURES = []
NOT_BY_RESCUE = ("not assessed: the row was written by the rescue, after the annotation, "
                 "and no tool was asked about it")
NOT_BY_CALL = ("not assessed: the row was written from the table of the tandem-duplication "
               "caller, after the steps that fill this column")


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def run(command):
    return subprocess.run([sys.executable] + [str(c) for c in command], capture_output=True,
                          text=True)


def read(path):
    """(head lines, rows as dicts, names) of a table."""
    lines = Path(path).read_text().split("\n")
    head = [line for line in lines if line.startswith("# ")]
    body = [line for line in lines if line and not line.startswith("# ")]
    header = body[0].split("\t")
    return head, [dict(zip(header, line.split("\t"))) for line in body[1:]], header


def write(path, header, rows, head=()):
    with open(path, "w") as out:
        for line in head:
            out.write(line + "\n")
        out.write("\t".join(header) + "\n")
        for row in rows:
            out.write("\t".join(row[name] for name in header) + "\n")
    return path


# ------------------------------------------------- the made-up reference --

def make_reference():
    """Two contigs; on the first the stretch 801-1600 stands again at
    3801-4600."""
    dice = random.Random(11)
    first = [dice.choice("ACGT") for _ in range(6000)]
    first[3800:4600] = first[800:1600]
    second = [dice.choice("ACGT") for _ in range(3000)]
    return {"chr9": "".join(first), "chr13": "".join(second)}


REFERENCE = make_reference()
SHIFT = 3000                     # a position of chr9 and its copy


def other(base, step=1):
    return "ACGT"[("ACGT".index(base) + step) % 4]


def base_at(chrom, pos):
    return REFERENCE[chrom][pos - 1]


class Reads:
    """Collects made-up alignments and writes them as an indexed BAM."""

    def __init__(self, folder):
        import pysam
        self.pysam = pysam
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.fasta = self.folder / "ref.fa"
        self.fasta.write_text("".join(">%s\n%s\n" % item for item in REFERENCE.items()))
        pysam.faidx(str(self.fasta))
        self.header = pysam.AlignmentHeader.from_dict(
            {"HD": {"VN": "1.6", "SO": "coordinate"},
             "SQ": [{"SN": name, "LN": len(text)} for name, text in REFERENCE.items()]})
        self.made = []

    def add(self, chrom, first, last, count=1, change=None, delete=None, insert=None,
            flag=0, mapq=60, low_quality=None):
        """count reads that are the reference from first to last (1-based),
        with a base changed (pos, base), deleted (pos) or a sequence
        inserted after a position (pos, sequence); low_quality: a position
        whose base has quality 5."""
        for _ in range(count):
            bases, qualities, cigar = [], [], []

            def step(op, length=1):
                if cigar and cigar[-1][0] == op:
                    cigar[-1][1] += length
                else:
                    cigar.append([op, length])

            for pos in range(first, last + 1):
                if delete == pos:
                    step(2)
                else:
                    bases.append(change[1] if change and change[0] == pos
                                 else base_at(chrom, pos))
                    qualities.append(5 if low_quality == pos else 40)
                    step(0)
                if insert and insert[0] == pos:
                    bases.extend(insert[1])
                    qualities.extend([40] * len(insert[1]))
                    step(1, len(insert[1]))
            a = self.pysam.AlignedSegment(self.header)
            a.query_name = "read%05d" % (len(self.made) + 1)
            a.query_sequence = "".join(bases)
            a.flag = flag
            a.reference_id = list(REFERENCE).index(chrom)
            a.reference_start = first - 1
            a.mapping_quality = mapq
            a.cigartuples = [tuple(item) for item in cigar]
            a.query_qualities = qualities
            self.made.append(a)

    def write(self):
        bam = self.folder / "reads.bam"
        self.made.sort(key=lambda a: (a.reference_id, a.reference_start))
        with self.pysam.AlignmentFile(str(bam), "wb", header=self.header) as out:
            for a in self.made:
                out.write(a)
        self.pysam.index(str(bam))
        return bam


# ---------------------------------------------------- the made-up tables --

def header_after(columns, steps):
    """The columns the clinical table has when these steps have run, with a
    made-up column where the groups of the callers and the sources stand."""
    done = set()
    for step in steps:
        done.update(columns.written_by(step, "clinical"))
    header = []
    for name in columns.order("clinical"):
        if name.startswith("{caller}"):
            header.append("madeupcaller_AF")
        elif name.startswith("{source}"):
            header.append("madeupsource_AF")
        elif name in done:
            header.append(name)
    return header


def expected_order(columns, header, new):
    place = {name: number for number, name in enumerate(columns.order("clinical"))}
    ranked, last = [], -1
    for index, name in enumerate(header):
        last = place.get(name, last)
        ranked.append((last, 0, index, name))
    ranked += [(place[name], 1, index, name) for index, name in enumerate(new)]
    return [item[3] for item in sorted(ranked)]


def caller_row(header, chrom, start, ref, alt, gene="GENEZZ", protein=".", **more):
    out = dict.fromkeys(header, ".")
    out.update(Sample=SAMPLE, Chr=chrom, Start=str(start), End=str(start), Ref=ref, Alt=alt,
               Gene=gene, HGVSp=protein, Filter="PASS", Callers="madeupcaller",
               ALT_COUNT="7", REF_COUNT="9")
    out.update(more)
    return out


POSITION_NAMES = ("gene", "name", "transcript", "coding_change", "protein_change", "consequence",
                  "impact", "canonical", "chrom", "pos", "ref", "alt", "copy_chrom", "copy_pos",
                  "tspipe_copy_pos", "identifier", "note")


def position_row(name, pos, alt_step, **more):
    ref = base_at("chr9", pos)
    out = {"gene": "GENEAA", "name": name, "transcript": "NM_000001.1",
           "coding_change": "c.%dA>G" % pos, "protein_change": "p.Ala%dVal" % pos,
           "consequence": "missense_variant", "impact": "MODERATE", "canonical": "YES",
           "chrom": "chr9", "pos": str(pos), "ref": ref, "alt": other(ref, alt_step),
           "copy_chrom": "chr9", "copy_pos": str(pos + SHIFT),
           "tspipe_copy_pos": str(pos + SHIFT), "identifier": "MADEUP%d" % pos, "note": "."}
    out.update(more)
    return out


def rules_with(path, changes):
    """The repository's rules with some values replaced: {(rule, key): value}."""
    out, left = [], dict(changes)
    for line in RULES.read_text().split("\n"):
        cells = line.split("\t")
        if len(cells) == 5 and (cells[0], cells[1]) in left:
            cells[2] = left.pop((cells[0], cells[1]))
        out.append("\t".join(cells))
    assert not left, left
    Path(path).write_text("\n".join(out))
    return path


# --------------------------------------------------- the stand-in service --

def entry(coding, protein, genomic, exon="14"):
    return {"hgvs_transcript_variant": coding,
            "hgvs_predicted_protein_consequence": {"tlr": protein, "slr": protein},
            "primary_assembly_loci": {"grch38": {"hgvs_genomic_description": genomic}},
            "annotations": {"mane_select": True},
            "variant_exonic_positions":
                {genomic.split(":")[0]: {"start_exon": exon, "end_exon": exon}},
            "validation_warnings": []}


def answer(*entries, flag="gene_variant"):
    out = {"flag": flag, "metadata": {"variantvalidator_version": VERSION,
                                      "variantvalidator_hgvs_version": "0.0.1",
                                      "vvta_version": ARCHIVE}}
    for one in entries:
        out[one["hgvs_transcript_variant"]] = one
    return out


class StandIn(BaseHTTPRequestHandler):
    seen = []          # every path asked, in order
    answers = {}       # question -> body, for the first transcript set

    def log_message(self, *args):
        pass

    def do_GET(self):
        StandIn.seen.append(self.path)
        path = self.path.split("?")[0]
        if path == "/hello/":
            body = answer()
        else:
            parts = path.split("/")
            question, chosen = urllib.parse.unquote(parts[-2]), parts[-1]
            body = StandIn.answers.get(question) if chosen == "mane_select" else None
            if body is None:
                body = {"flag": "empty_result", "metadata": {}}
        text = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)


def last_place(reference, stretch, length):
    """By trying every place from the end: where the inserted bases of a
    stretch stand last (number of reference bases before them)."""
    for before in range(len(reference), -1, -1):
        if reference[:before] + stretch[before:before + length] + reference[before:] == stretch:
            return before
    return None


# ------------------------------------------------------------- the checks --

def rescue_checks(work, rules, columns):
    reads = Reads(work / "rescue_reads")
    alt = {name: other(base_at("chr9", pos), step)
           for name, pos, step in (("A1", 1200, 1), ("A2", 1200, 2), ("B1", 1300, 1),
                                   ("C1", 1400, 1))}
    # position 1200: 10 reference reads, 2 with the allele and 1 reference
    # read of mapping quality 0 are counted; five reads are not
    reads.add("chr9", 1150, 1249, count=10)
    reads.add("chr9", 1150, 1249, count=2, change=(1200, alt["A1"]))
    reads.add("chr9", 1150, 1249, mapq=0)
    reads.add("chr9", 1150, 1249, change=(1200, alt["A1"]), flag=1024)      # duplicate
    reads.add("chr9", 1150, 1249, change=(1200, alt["A1"]), flag=256)       # secondary
    reads.add("chr9", 1150, 1249, change=(1200, alt["A1"]), flag=2048)      # supplementary
    reads.add("chr9", 1150, 1249, change=(1200, alt["A1"]), low_quality=1200)
    reads.add("chr9", 1150, 1249, delete=1200)
    # its copy: 8 reference reads and 3 with the allele
    reads.add("chr9", 4150, 4249, count=8)
    reads.add("chr9", 4150, 4249, count=3, change=(4200, alt["A1"]))
    # position 1300: the callers hold the allele; 6 of 12 at the position, none of 12 at the copy
    reads.add("chr9", 1250, 1349, count=6)
    reads.add("chr9", 1250, 1349, count=6, change=(1300, alt["B1"]))
    reads.add("chr9", 4250, 4349, count=12)
    # position 1400: too few reads
    reads.add("chr9", 1350, 1449, count=3)
    reads.add("chr9", 1350, 1449, count=2, change=(1400, alt["C1"]))
    reads.add("chr9", 4350, 4449, count=5)
    bam = reads.write()

    positions = [position_row("A1", 1200, 1), position_row("A2", 1200, 2),
                 position_row("B1", 1300, 1), position_row("C1", 1400, 1)]
    table_of_positions = write(work / "positions.tsv", POSITION_NAMES, positions,
                               head=["# a made-up table"])
    header = header_after(columns, ("callers", "joining", "annotation", "filter"))
    rows = [caller_row(header, "chr9", 500, "A", "G"),
            caller_row(header, "chr9", 1300, base_at("chr9", 1300), alt["B1"], gene="GENEAA"),
            caller_row(header, "chr9", 2000, "A", "G"),
            caller_row(header, "chr13", 100, "A", "G")]
    clinical = write(work / "clinical.tsv", header, rows, head=["# a head line of the steps before"])

    def step(tag, rules_file=RULES, positions_file=table_of_positions, columns_file=COLUMNS,
             table_file=clinical):
        return run([RESCUE, "--table", table_file, "--bam", bam, "--fasta", reads.fasta,
                    "--positions", positions_file, "--rules", rules_file, "--columns",
                    columns_file, "--sample", SAMPLE, "--out", work / (tag + ".tsv"),
                    "--out-counts", work / (tag + ".counts.tsv")])

    done = step("rescued")
    if done.returncode != 0:
        check("1 to 5 the rescue step runs on the made-up reads", False, done.stderr[-300:])
        return
    head, out, out_header = read(work / "rescued.tsv")
    _, counts, counts_header = read(work / "rescued.counts.tsv")
    by_name = {row["name"]: row for row in counts}

    check("1 the counts: at a position the bases of the reads that are not duplicates, "
          "secondary or supplementary alignments, with a base of at least the quality of the "
          "rules, are counted; a read with a deletion there is not; a read of mapping quality "
          "0 is, and is counted beside the depth; the position and its copy apart and together",
          [by_name["A1"][name] for name in (
              "depth_locus", "alt_reads_locus", "mapq0_reads_locus", "depth_copy",
              "alt_reads_copy", "mapq0_reads_copy", "depth_together", "alt_reads_together",
              "fraction_together")] == ["13", "2", "1", "11", "3", "0", "24", "5", "0.2083"]
          and [by_name["A2"][name] for name in ("depth_locus", "alt_reads_locus",
                                                "depth_together", "alt_reads_together")]
          == ["13", "0", "24", "0"]
          and [by_name["B1"][name] for name in ("alt_reads_locus", "depth_locus",
                                                "alt_reads_copy", "depth_copy")]
          == ["6", "12", "0", "12"],
          str(by_name["A1"]))

    only_locus = step("locus", rules_file=rules_with(
        work / "rules_locus.tsv", {("paralogue_rescue", "thresholds_apply_to"): "locus"}))
    _, locus_rows, _ = read(work / "locus.tsv")
    _, locus_counts, _ = read(work / "locus.counts.tsv")
    unknown = step("unknown", rules_file=rules_with(
        work / "rules_unknown.tsv", {("paralogue_rescue", "thresholds_apply_to"): "copy"}))
    check("2 the thresholds are applied to the reads of the position and of its copy "
          "together: an allele with 13 reads at the position and 11 at the copy reaches the "
          "depth of 20, with 5 reads the 3 and the fraction; an allele no read carries does "
          "not, nor one with 10 reads in all; with the targeted pipeline's value, the "
          "position alone, the first does not reach them either; another value stops the step",
          [(row["name"], row["reaches_thresholds"], row["row_written"]) for row in counts]
          == [("A1", "yes", "yes"), ("A2", "no", "no"), ("B1", "yes", "no"), ("C1", "no", "no")]
          and all(row["thresholds_applied_to"] == "together" for row in counts)
          and only_locus.returncode == 0 and len(locus_rows) == len(rows)
          and [row["reaches_thresholds"] for row in locus_counts] == ["no", "no", "no", "no"]
          and unknown.returncode == 1 and "it is together or locus" in unknown.stderr,
          f"{[(r['name'], r['reaches_thresholds'], r['row_written']) for r in counts]} "
          f"locus {only_locus.returncode} {len(locus_rows)} unknown {unknown.returncode}")

    called = ("listed allele with a copy in the reference, called by the callers: 6 of 12 "
              "reads at the position, 0 of 12 at its copy chr9:4300, together 6 of 24")
    untouched = [name for name in header]
    check("3 the table: Rescue_Note stands at its place of the column table on every row; "
          "the added row stands where its position puts it, by the order of the contigs of "
          "the reference; the row of the callers that is a listed allele is not replaced and "
          "carries the counts of both places; no other cell changes; no cell is empty; the "
          "head lines are kept and one is added without the sample label",
          out_header == expected_order(columns, header, ["Rescue_Note"])
          and [(row["Chr"], row["Start"]) for row in out]
          == [("chr9", "500"), ("chr9", "1200"), ("chr9", "1300"), ("chr9", "2000"),
              ("chr13", "100")]
          and [row["Rescue_Note"] for row in out][0::2] == [".", called, "."]
          and out[3]["Rescue_Note"] == "."
          and all(got[name] == row[name] for got, row in zip(
              [out[0], out[2], out[3], out[4]], rows) for name in untouched)
          and all(cell != "" for row in out for cell in row.values())
          and head[0] == "# a head line of the steps before" and len(head) == 2
          and "4 listed alleles counted" in head[1] and "1 rows added" in head[1]
          and SAMPLE not in head[1],
          f"{[(r['Chr'], r['Start'], r['Rescue_Note'][:30]) for r in out]} {head[1:]}")

    added = out[1]
    annotation = set(columns.written_by("annotation", "clinical"))
    filled = {
        "Sample": SAMPLE, "Chr": "chr9", "Start": "1200", "End": "1200",
        "Ref": base_at("chr9", 1200), "Alt": alt["A1"], "Gene": "GENEAA",
        "Consequence": "missense_variant", "HGVSc": "NM_000001.1:c.1200A>G",
        "HGVSp": "p.Ala1200Val", "IMPACT": "MODERATE", "MANE_SELECT": "NM_000001.1",
        "Canonical": "YES", "COSMIC_ID": "MADEUP1200", "Existing_variation": "MADEUP1200",
        "HGVSg": "chr9:g.1200%s>%s" % (base_at("chr9", 1200), alt["A1"]),
        "VariantCaller_Count": "0", "Callers": "GENEAA_PileupRescue",
        "Caller_Verdicts": "RESCUED", "REF_COUNT": "19", "ALT_COUNT": "5", "VAF_pct": "20.83",
        "Variant_Class": "nonsynonymous", "Filter": "PASS",
        "Rescue_Note": "GENEAA_GRCh38_rescue: 2 of 13 reads at the position, 3 of 11 at its "
                       "copy chr9:4200, together 5 of 24"}
    wrong = [name for name in out_header
             if added[name] != filled.get(name, NOT_BY_RESCUE if name in annotation else ".")]
    check("4 the added row: place and alleles, and the names the positions table gives; the "
          "read counts and the fraction from the reads the thresholds were applied to; no "
          "caller, so the number of callers is 0; the words of the rules in the other caller "
          "columns and the Filter; the class by the "
          "filter's rule; every other column the column table gives to the annotation reads "
          "not assessed with the reason; the rest the missing word",
          not wrong, f"{wrong[:4]} {[added[n] for n in wrong[:4]]}")

    check("5 the counts table: one row for each listed allele, in the order of the positions "
          "table, with the places, the counts, whether the thresholds were reached, whether "
          "the table held the allele and whether a row was written",
          counts_header == list(rescue.REPORT)
          and [row["name"] for row in counts] == ["A1", "A2", "B1", "C1"]
          and [row["in_clinical_table"] for row in counts] == ["no", "no", "yes", "no"]
          and by_name["A1"]["copy_pos"] == "4200" and by_name["A1"]["gene"] == "GENEAA",
          str(counts_header))

    def stops(tag, rows_of_positions):
        table = write(work / (tag + ".positions.tsv"), POSITION_NAMES, rows_of_positions)
        return step(tag, positions_file=table)

    wrong_base = stops("wrong_base", [position_row("A1", 1200, 1, ref=alt["A1"],
                                                   alt=base_at("chr9", 1200))])
    off_by_two = stops("off_by_two", [position_row("A1", 1200, 1, copy_pos="4202")]) \
        if base_at("chr9", 4202) == base_at("chr9", 1200) else None
    shifted = next(pos for pos in range(4201, 4260)
                   if base_at("chr9", pos) == base_at("chr9", 1200))
    no_fit = stops("no_fit", [position_row("A1", 1200, 1, copy_pos=str(shifted))])
    no_contig = stops("no_contig", [position_row("A1", 1200, 1, copy_chrom="chr77")])
    beyond = stops("beyond", [position_row("A1", 1200, 1, copy_pos="999999")])
    check("6 the reference is read before anything is counted: another base than the "
          "table's at the position, a copy whose surroundings do not agree with those of the "
          "position although its base does, a contig the reference lacks and a position "
          "beyond its contig each stop the step, and no table is written",
          wrong_base.returncode == 1 and "the positions table says" in wrong_base.stderr
          and no_fit.returncode == 1 and "does not fit this reference" in no_fit.stderr
          and (off_by_two is None or off_by_two.returncode == 1)
          and no_contig.returncode == 1 and "has no contig chr77" in no_contig.stderr
          and beyond.returncode == 1 and "lies beyond the contig" in beyond.stderr
          and not any((work / (tag + ".tsv")).exists()
                      for tag in ("wrong_base", "no_fit", "no_contig", "beyond")),
          f"{wrong_base.returncode} {no_fit.returncode} {no_fit.stderr[-160:]} "
          f"{no_contig.returncode} {beyond.returncode}")

    refused = []
    for tag, rows_of_positions, names in (
            ("empty_cell", [position_row("A1", 1200, 1, identifier="")], POSITION_NAMES),
            ("same_alleles", [position_row("A1", 1200, 1, alt=base_at("chr9", 1200))],
             POSITION_NAMES),
            ("two_bases", [position_row("A1", 1200, 1, alt="AC")], POSITION_NAMES),
            ("no_position", [position_row("A1", 1200, 1, copy_pos="x")], POSITION_NAMES),
            ("twice", [position_row("A1", 1200, 1), position_row("A1", 1200, 1)],
             POSITION_NAMES),
            ("no_column", [position_row("A1", 1200, 1)],
             [name for name in POSITION_NAMES if name != "copy_pos"])):
        table = write(work / (tag + ".positions.tsv"), names, rows_of_positions)
        try:
            rescue.read_positions(table)
            refused.append("read")
        except rescue.RescueError as error:
            refused.append(str(error).split(": ")[-1][:44])
        except Exception as error:                      # the shared reader's own error
            refused.append(type(error).__name__)
    check("7 the positions table: an empty cell, two alleles that are the same, an allele of "
          "two bases, a position that is no number, an allele that stands twice and a missing "
          "column are refused",
          "read" not in refused and len(refused) == 6, str(refused))

    ours = rescue.read_positions(POSITIONS)
    _, raw = read_table(POSITIONS)
    check("8 the repository's positions table has the form the step reads; every row has "
          "both alleles on the forward strand, a position and a copy on one chromosome; the "
          "rows whose copy position differs from the targeted pipeline's say so in their note",
          len(ours) >= 1 and len(ours) == len(raw)
          and all(row["chrom"] == row["copy_chrom"] for row in ours)
          and all((row["copy_pos"] != row["tspipe_copy_pos"]) == ("corrected" in row["note"])
                  for row in ours),
          str(len(ours)))


def duplication_checks(work, rules, columns):
    chrom = "chr13"
    sequence = REFERENCE[chrom]
    reads = Reads(work / "duplication_reads")
    # call 1: the 30 bases 1001-1030 stand twice; three reads state it after
    # base 1030 and two at places inside the stretch, as an aligner does;
    # one read carries 31 bases
    repeat = sequence[1000:1030]
    reads.add(chrom, 900, 1100, count=3, insert=(1030, repeat))
    reads.add(chrom, 900, 1100, insert=(1015, sequence[1015:1030] + sequence[1000:1015]))
    reads.add(chrom, 900, 1100, insert=(1022, sequence[1022:1030] + sequence[1000:1022]))
    reads.add(chrom, 900, 1100, insert=(1030, repeat + other(sequence[1030])))
    reads.add(chrom, 900, 1100, count=14)
    # call 2: 25 bases that repeat nothing, after base 1500, in four reads
    dice = random.Random(5)
    while True:
        foreign = "".join(dice.choice("ACGT") for _ in range(25))
        if foreign != sequence[1475:1500] and foreign[0] != sequence[1500]:
            break
    reads.add(chrom, 1400, 1600, count=4, insert=(1500, foreign))
    reads.add(chrom, 1400, 1600, count=6)
    # call 3: four reads of 21 bases at 2000 that carry three sequences
    piece = sequence[1979:2000]
    reads.add(chrom, 1900, 2100, count=2, insert=(2000, piece))
    reads.add(chrom, 1900, 2100, insert=(2000, other(piece[0]) + piece[1:]))
    reads.add(chrom, 1900, 2100, insert=(2000, piece[:-1] + other(piece[-1], 2)))
    # call 4: the table states three reads, two are there
    reads.add(chrom, 2400, 2600, count=2, insert=(2500, sequence[2476:2500]))
    bam = reads.write()

    tandem_names = ["sample", "gene", "label", "chrom", "ref_pos", "dup_length_bp", "in_frame",
                    "support_reads", "spanning_reads", "confidence", "callers",
                    "commonest_length_bp", "reads_at_commonest_length",
                    "in_frame_commonest_length", "default_view"]

    def call(gene, label, place, stated, commonest, at_commonest, support, spanning,
             view="yes", confidence="high"):
        return {"sample": SAMPLE, "gene": gene, "label": label, "chrom": chrom,
                "ref_pos": str(place), "dup_length_bp": str(stated),
                "in_frame": "yes" if stated % 3 == 0 else "no", "support_reads": str(support),
                "spanning_reads": str(spanning), "confidence": confidence,
                "callers": "madeup_tandem_caller", "commonest_length_bp": str(commonest),
                "reads_at_commonest_length": str(at_commonest),
                "in_frame_commonest_length": "yes" if commonest % 3 == 0 else "no",
                "default_view": view}

    first_table = write(work / (SAMPLE + ".GENEDD.tandem_dup.tsv"), tandem_names, [
        call("GENEDD", "GENEDD-ITD", 1025, 30, 30, 5, 6, 20),
        call("GENEDD", "GENEDD-ITD", 1500, 25, 25, 4, 4, 10, confidence="low"),
        call("GENEDD", "GENEDD-ITD", 2000, 21, 21, 4, 4, 0),
        call("GENEDD", "GENEDD-ITD", 2500, 24, 24, 3, 3, 9),
        call("GENEDD", "GENEDD-ITD", 2800, 30, 30, 5, 5, 9, view="no")])
    second_table = write(work / (SAMPLE + ".GENEFF.tandem_dup.tsv"), tandem_names, [
        call("GENEFF", "GENEFF-PTD", 700, 30, 30, 5, 5, 9)])
    empty_table = work / (SAMPLE + ".GENEEE.tandem_dup.tsv")
    empty_table.write_text("")
    targets = write(work / "targets.tsv",
                    ["gene", "disease", "reference", "mode", "min_len", "max_len",
                     "min_support", "label", "notes"],
                    [dict(gene="GENEDD", disease="BOTH", reference="hg38", mode="insertion",
                          min_len="12", max_len="500", min_support="3", label="GENEDD-ITD",
                          notes="."),
                     dict(gene="GENEEE", disease="BOTH", reference="hg38", mode="insertion",
                          min_len="12", max_len="500", min_support="3", label="GENEEE TD.2",
                          notes="."),
                     dict(gene="GENEFF", disease="BOTH", reference="t2t", mode="depth",
                          min_len="12", max_len="500", min_support="3", label="GENEFF-PTD",
                          notes=".")],
                    head=["# a made-up table"])

    # 9 the description, by the function and by trying every place
    def described(place, inserted, first=800, last=1300):
        reference = sequence[first:last]
        stretch = sequence[first:place] + inserted + sequence[place:last]
        return duplications.describe_insertion(reference, stretch, first, chrom, len(inserted)), \
            last_place(reference, stretch, len(inserted)), first

    found, before, first = described(1030, repeat)
    moved, before_moved, _ = described(1000, repeat)
    place_1 = first + before
    plain, before_plain, first_plain = described(1500, foreign, 1300, 1700)
    one_base, before_one, _ = described(1100, sequence[1099])
    at_end = duplications.describe_insertion("ACGT", "ACGTACGT", 0, chrom, 4)
    not_one = duplications.describe_insertion("ACGTACGT", "ACGAACGTAC", 0, chrom, 2)
    check("9 the description: bases that repeat the bases before them are a duplication of "
          "those positions, wherever the reads state them; an inserted sequence that repeats "
          "nothing is an insertion between two positions; one base is written without a span; "
          "the sequence stands at its last place on the forward strand, as trying every place "
          "gives it; a sequence that can be moved to the end of the stretch read, and a "
          "stretch that is not the reference with one insertion, give nothing",
          found is not None and moved == found and before == before_moved
          and found[0] == "%s:g.%d_%ddup" % (chrom, place_1 - 29, place_1)
          and found[1] == place_1 and found[2] == sequence[place_1 - 1]
          and len(found[3]) == 30
          and plain[0] == "%s:g.%d_%dins%s" % (chrom, first_plain + before_plain,
                                              first_plain + before_plain + 1, plain[3])
          and len(plain[3]) == 25
          and re.fullmatch(r"chr13:g\.\d+dup", one_base[0]) is not None
          and one_base[1] == 800 + before_one
          and at_end is None and not_one is None,
          f"{found} | {plain} | {one_base}")

    question_1 = "13-%d-%s-%s" % (found[1], found[2], found[2] + found[3])
    question_2 = "13-%d-%s-%s" % (plain[1], plain[2], plain[2] + plain[3])
    StandIn.answers = {question_1: answer(entry(
        "NM_000004.1:c.1743_1772dup", "NP_000004.1:p.(Val581_Leu590dup)",
        "NC_000013.11:g.%d_%ddup" % (place_1 - 29, place_1)))}
    del StandIn.seen[:]
    server = HTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    endpoint = "http://127.0.0.1:%d" % server.server_port
    quick = rules_with(work / "rules_quick.tsv", {
        ("variantvalidator", "pause_s"): "0"})

    header = header_after(columns, ("callers", "joining", "annotation", "filter", "rescue",
                                    "VariantValidator", "OncoVI"))
    near = sequence[1026]
    rows = [
        caller_row(header, chrom, 100, "A", "G", gene="GENEDD"),
        caller_row(header, chrom, 1027, near, near + "A" * 30, gene="GENEDD"),      # same place and length
        caller_row(header, chrom, 300, "A", "ACGT", gene="GENEDD",
                   protein="ENSP00000000004.1:p.Val581_Leu590dup"),                 # same residues
        caller_row(header, chrom, 1027, near, near + "A" * 29, gene="GENEDD"),      # another length
        caller_row(header, chrom, 1027, near, near + "A" * 30, gene="GENEXX"),      # another gene
        caller_row(header, chrom, 1040, "A", "A" + "C" * 30, gene="GENEDD"),        # too far
    ]
    clinical = write(work / "named.tsv", header, rows,
                     head=["# a head line of the steps before"])

    def step(tag, tables, table_file=clinical, columns_file=COLUMNS, more=()):
        return run([DUPLICATIONS, "--table", table_file, "--tandem"] + list(tables)
                   + ["--targets", targets, "--reference-name", "hg38", "--bam", bam,
                      "--fasta", reads.fasta, "--min-mapq", "20", "--rules", quick,
                      "--columns", columns_file, "--sample", SAMPLE, "--cache", work / "cache",
                      "--endpoint", endpoint, "--out", work / (tag + ".tsv"), "--out-report",
                      work / (tag + ".report.tsv")] + list(more))

    done = step("rows", [first_table, second_table, empty_table])
    if done.returncode != 0:
        check("10 to 15 the duplication step runs on the made-up reads", False,
              done.stderr[-300:])
        return
    seen = list(StandIn.seen)
    head, out, out_header = read(work / "rows.tsv")
    _, report, _ = read(work / "rows.report.tsv")
    added = out[len(rows):]

    check("10 which calls become rows: those of a target the targets table reads as an "
          "insertion on this reference, in the starting view of the duplications table; a "
          "call outside the starting view, a call of a target of another kind and a table "
          "without a line give none",
          [(row["Gene"], row["Start"]) for row in added]
          == [("GENEDD", "1025"), ("GENEDD", "1500"), ("GENEDD", "2000"), ("GENEDD", "2500")]
          and len(report) == 4 and "6 rows of 3 tandem table(s) read; 4 in the starting view"
          in head[-1],
          f"{[(r['Gene'], r['Start']) for r in added]} {head[-1]}")

    earlier = set()
    for name in ("annotation", "filter", "rescue", "OncoVI"):
        earlier.update(columns.written_by(name, "clinical"))
    filled = {
        "Sample": SAMPLE, "Chr": chrom, "Start": "1025", "End": "1055", "Ref": ".",
        "Alt": "<ITD>", "Gene": "GENEDD", "Consequence": "inframe_duplication",
        "IMPACT": "HIGH", "VariantCaller_Count": "1", "Callers": "madeup_tandem_caller",
        "Caller_Verdicts": "high", "ALT_COUNT": "6", "REF_COUNT": "14", "VAF_pct": "30.0",
        "Filter": "PASS_GENEDD_ITD", "HGVS_ITD": found[0],
        "Confirmed_by_duplication_caller": "madeup_tandem_caller",
        "HGVSc": "NM_000004.1:c.1743_1772dup", "HGVSp": "NP_000004.1:p.(Val581_Leu590dup)",
        "VV_HGVSc": "NM_000004.1:c.1743_1772dup",
        "VV_HGVSp": "NP_000004.1:p.(Val581_Leu590dup)",
        "VV_HGVSg": "NC_000013.11:g.%d_%ddup" % (place_1 - 29, place_1),
        "VV_Transcript": "NM_000004.1", "VV_Exon": "14", "VV_Valid": "True",
        "VV_Warnings": ".", "VV_Version": VERSION, "VVTA_Version": ARCHIVE,
        "VV_Cached": "False"}
    wrong = [name for name in out_header
             if added[0][name] != filled.get(name, NOT_BY_CALL if name in earlier else ".")]
    check("11 the row of a call the reads agree on: the place the caller's table gives and "
          "the end by the length most reads carry; the words of the rules; supporting reads, "
          "spanning reads less supporting, and their ratio; the caller and its confidence; "
          "PASS_ and the label; the description from the reads, although they state the "
          "duplication at three places and one read carries another length; VariantValidator's "
          "ten cells, and its two descriptions repeated in HGVSc and HGVSp; the columns of the "
          "steps before read not assessed with the reason; the rest the missing word",
          not wrong, f"{wrong[:4]} {[added[0][n] for n in wrong[:4]]}")

    check("12 a call whose length is not a multiple of three is not written as in frame; an "
          "insertion that repeats nothing is described as one, and what the service does not "
          "describe says so; reads that carry three sequences, two of four the commonest, "
          "and reads not found again in the number the table states are not assessed, with "
          "the numbers, and nothing is asked for them; the rows are written all the same, a "
          "call without spanning reads with the missing word for the ratio",
          added[1]["Consequence"] == "frameshift_variant" and added[1]["HGVS_ITD"] == plain[0]
          and added[1]["VV_Valid"] == "False"
          and added[1]["VV_Warnings"] == "NO_RESULT: flag=empty_result"
          and added[1]["HGVSc"] == NOT_BY_CALL and added[1]["Caller_Verdicts"] == "low"
          and added[1]["VAF_pct"] == "40.0" and added[1]["End"] == "1525"
          and added[2]["HGVS_ITD"] == "not assessed: the 4 reads at the commonest length carry "
                                      "3 different sequences; the commonest is in 2"
          and added[2]["VV_Warnings"] == "NOT_QUERIED: no_query_form"
          and added[2]["VAF_pct"] == "." and added[2]["REF_COUNT"] == "0"
          and added[2]["Consequence"] == "inframe_duplication"
          and added[3]["HGVS_ITD"] == "not assessed: the reads of the row were not found "
                                      "again: 2 with an inserted sequence of 24 bases within "
                                      "20 bases, the table states 3"
          and added[3]["Filter"] == "PASS_GENEDD_ITD",
          f"{added[1]['HGVS_ITD']} | {added[1]['VV_Warnings']} | {added[2]['HGVS_ITD']} | "
          f"{added[3]['HGVS_ITD']}")

    marks = [row["Confirmed_by_duplication_caller"] for row in out[:len(rows)]]
    mark = "madeup_tandem_caller: GENEDD-ITD at %s:1025, 30 bp" % chrom
    check("13 marking the rows of the general callers: an insertion of the same length in "
          "the same gene within five bases of the call, and a row whose protein description "
          "names the residues VariantValidator gives for the call, read the caller and then "
          "the label, place and length of the duplication row they are the same event as; "
          "another length, another gene and a place too far do not; their HGVS_ITD is the "
          "missing word; the step's table says how many rows each call marked",
          marks == [".", mark, mark, ".", ".", "."]
          and all(row["HGVS_ITD"] == "." for row in out[:len(rows)])
          and [row["rows_marked"] for row in report] == ["2", "0", "0", "0"],
          f"{marks} {[r['rows_marked'] for r in report]}")

    questions = [urllib.parse.unquote(path.split("?")[0].split("/")[-2]) + " "
                 + path.split("?")[0].split("/")[-1]
                 for path in seen if "variantvalidator" in path.split("?")[0].split("/")]
    check("14 what the stand-in was sent: the versions first, then chromosome, position and "
          "alleles of the two calls the reads agree on, the second also for the second "
          "transcript set; nothing for the others; the sample label and a gene in no request",
          seen[0] == "/hello/?content-type=application/json"
          and questions == [question_1 + " mane_select", question_2 + " mane_select",
                            question_2 + " refseq_select"]
          and not any(SAMPLE in urllib.parse.unquote(path) or "GENE" in path for path in seen),
          f"{len(seen)} requests: {[q[:40] for q in questions]}")

    none = step("none", [empty_table])
    no_tables = step("no_tables", [])
    _, none_rows, none_header = read(work / "none.tsv")
    untouched = list(header)
    check("15 the table: the two columns stand at their places of the column table; no cell "
          "is empty; no row of the callers is lost and no other cell of theirs changes; the "
          "head lines are kept and one is added without the sample label; a sample without "
          "a call, and one without a tandem table, keep their rows with the two columns",
          out_header == expected_order(columns, header,
                                       ["HGVS_ITD", "Confirmed_by_duplication_caller"])
          and all(cell != "" for row in out for cell in row.values())
          and all(got[name] == row[name] for got, row in zip(out, rows) for name in untouched)
          and head[0] == "# a head line of the steps before" and len(head) == 2
          and SAMPLE not in head[1]
          and none.returncode == 0 and no_tables.returncode == 0
          and none_header == out_header and len(none_rows) == len(rows)
          and all(row["HGVS_ITD"] == "." and row["Confirmed_by_duplication_caller"] == "."
                  for row in none_rows),
          f"{none.returncode} {no_tables.returncode} {none.stderr[-120:]}")
    server.shutdown()


def shared_checks(work, rules, columns):
    theirs = Rules(RULES, column="tspipe_value")
    differ = [(rule, key) for rule in ("paralogue_rescue", "duplication_rows")
              for key in rules.keys(rule)
              if theirs.has(rule, key) and theirs.values(rule, key) != rules.values(rule, key)]
    own = [(rule, key) for rule in ("paralogue_rescue", "duplication_rows")
           for key in rules.keys(rule) if not theirs.has(rule, key)]
    check("16 the rules: of the values the targeted pipeline has, five differ: the reads "
          "the thresholds are applied to, the number of callers of a rescued row (a number, "
          "where that pipeline writes a word), the note of a rescued row, the consequence "
          "of a duplication that is not in frame, and the mark of a row of the general "
          "callers, which names its duplication row; the three thresholds, the two qualities "
          "and the other words of the cells are the targeted pipeline's",
          differ == [("paralogue_rescue", "thresholds_apply_to"),
                     ("paralogue_rescue", "caller_count"),
                     ("paralogue_rescue", "note_rescued"),
                     ("duplication_rows", "consequence_not_in_frame"),
                     ("duplication_rows", "mark_template")]
          and [rules.value("paralogue_rescue", key) for key in
               ("depth_min", "allele_fraction_min", "alt_reads_min", "base_quality_min",
                "mapping_quality_min")] == ["20", "0.01", "3", "20", "0"]
          and len(own) == 10,
          f"{differ} {own}")

    other_columns = work / "columns_other.tsv"
    other_columns.write_text(COLUMNS.read_text().replace(
        "\tduplication rows\t", "\trescue\t", 1))
    stopped = [
        run([RESCUE, "--table", work / "clinical.tsv", "--bam", work / "rescue_reads/reads.bam",
             "--fasta", work / "rescue_reads/ref.fa", "--positions", work / "positions.tsv",
             "--rules", RULES, "--columns", other_columns, "--sample", SAMPLE, "--out",
             work / "stop1.tsv", "--out-counts", work / "stop1.counts.tsv"]),
        run([DUPLICATIONS, "--table", work / "named.tsv", "--tandem", "--targets",
             work / "targets.tsv", "--reference-name", "hg38", "--bam",
             work / "duplication_reads/reads.bam", "--fasta", work / "duplication_reads/ref.fa",
             "--min-mapq", "20", "--rules", RULES, "--columns", other_columns, "--sample",
             SAMPLE, "--cache", work / "cache", "--offline", "--out", work / "stop2.tsv",
             "--out-report", work / "stop2.report.tsv"])]
    check("17 each script stops, and writes no table, when the column table gives its step "
          "other columns than it writes",
          all(one.returncode == 1 and "the column table gives the step" in one.stderr
              for one in stopped)
          and not (work / "stop1.tsv").exists() and not (work / "stop2.tsv").exists(),
          " | ".join(one.stderr.strip()[-90:] for one in stopped))

    unnamed = []
    for step_name, script in (("rescue", RESCUE), ("duplication rows", DUPLICATIONS)):
        source = script.read_text()
        unnamed += [name for name in columns.written_by(step_name)
                    if '"%s"' % name not in source]
    check("18 every column the column table gives to the rescue and to the duplication rows "
          "is named in the script of that step", not unnamed, str(unnamed))

    rescue_module = (MODULES / "rescue_small_variants.nf").read_text()
    rows_module = (MODULES / "duplication_rows_small_variants.nf").read_text()
    shared = ("small_variant_assets.py", "small_variant_filter.py", "small_variant_blacklist.py")
    check("19 the modules call the scripts with the tables they are given, name the scripts "
          "the command imports, fail when the rows are not those that came in and those "
          "added, and have a stub; the duplication module reads the reads with the mapping "
          "quality the tandem caller was run with and takes one sample at a time; neither "
          "names a gene or a position",
          "small_variant_rescue.py" in rescue_module
          and all(name in rescue_module for name in shared)
          and "--positions  ${positions}" in rescue_module
          and "rows_in + added" in rescue_module and "stub:" in rescue_module
          and "small_variant_duplications.py" in rows_module
          and all(name in rows_module for name in shared + (
              "small_variant_validator.py", "call_tandem_dup.py", "panel_labels.py",
              "duplication_facts.py"))
          and "--min-mapq       ${params.focal_dup_min_mapq}" in rows_module
          and "maxForks 1" in rows_module and "rows_in + added" in rows_module
          and "stub:" in rows_module
          and not re.search(r"chr[0-9XY]+[:\s]|[0-9]{6,}", rescue_module + rows_module),
          "")


def main():
    rules = Rules(RULES)
    columns = Columns(COLUMNS)
    work = Path(tempfile.mkdtemp(prefix="added_rows_test_"))
    try:
        rescue_checks(work, rules, columns)
        duplication_checks(work, rules, columns)
        shared_checks(work, rules, columns)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for name in FAILURES:
        print(f"  FAILED: {name[:240]}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
