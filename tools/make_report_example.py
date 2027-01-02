#!/usr/bin/env python3
"""
make_report_example.py

Makes the constructed example of a case report: a case that no patient ever
was. Every base of its reference, every read and every row of its tables is
made up here from a fixed seed, so the example can be committed, sent and
shown, and so that it is the same each time it is made.

What it makes, under --work:

  reference/   three made-up contigs (ctgA, ctgB, ctgC) of random sequence
  reads/       made-up reads: a background over the contigs, and reads that
               cross each made-up junction; aligned with minimap2
  published/   the tables and IGV pages of the case, laid out as a run
               publishes them (the paths of assets/report_inputs.tsv)
  assets/      the asset tables of the report (assets/report_*.tsv) as they
               were when the example was made
  inputs.tsv   the files of published/, each with its kind
  report/      the report: built by bin/report_builder/build_report.py in
               one folder, moved here, and checked here by the gate of
               reports, as the step of the pipeline does

and, with --zip, one zip that holds all of these but the reference and the
reads. The IGV pages are made by the pipeline's own scripts from the
made-up reads, so they are real pages of made-up alignments, finished the
way the pipeline finishes them for a report: they open with the bases of
the repository's rules row igv_open_flank_bp on each side, show the
soft-clipped bases, name their reference, and the reads they pack carry no
program line.

Nothing of the machine it was made on goes into the zip: the aligner and
the sorter are run with paths relative to --work and write no program line
of their own, and every file of the zip, with what its pages carry packed,
is searched for a path of the machine before the zip is written.

The tables of the junctions and of the duplications are written here cell
by cell; no step of the pipeline computed them. They carry the columns of
the pipeline's tables and values of the kinds those tables hold, so that
the report shows what it shows for a case.

The copy number of the case is not written cell by cell: read counts are
drawn here from a fixed seed for a made-up genome (one chromosome with a
copy more, part of an arm lost, part of an arm of one parent at two
copies; chromosomes of the lengths of the human ones, rounded to
megabases, so that the bands of a karyotype can be named), with the
simulation of the copy number tests (tests/copy_number_sim.py), and the
scripts of the pipeline fit, select, draw and cross-check them as they do
for a sample. Its tables are what those scripts wrote.

The two methylation classifiers of the case are made up as well: no tool
ran. The status row of each is written by the pipeline's own script
(bin/addon_status.py) with the options its step gives it, read from the
module of the step, from a made-up summary; the class tables, the markers
and the page of each are written here, with made-up names.

The tables of the germline tab are written by the scripts of the pipeline
(bin/germline_candidates.py, bin/copy_state.py with the options of its
step, bin/select_sv_by_genes.py) from the made-up variants and junctions
of the case and a made-up table of four genes.

What the outside services say of the rows of the clinical table is made up
in the form each service answers in, and handed to the step of the pipeline
(bin/report_variant_services.py) as the answers kept for the case. The step
is told to send nothing; it writes the answers file the report reads, the
status line of each service and the answers kept per service.

The tables of the pharmacogenomics tab hold made-up entries, alleles and
drugs. The table of entries, the positions and the pairs are written here
cell by cell with the columns of the pipeline's tables and the wording of
its rules table; the table of entries is then completed by the scripts of
the pipeline (bin/copy_state.py with the options of its step,
bin/pgx_depth_facts.py, which also writes the table of depth facts).

Needs minimap2, samtools and create_report (igv-reports) in --tools-bin,
and numpy and matplotlib in the python that runs the scripts.

Usage
-----
  make_report_example.py --work DIR --tools-bin ENV/bin [--zip FILE.zip]
"""

from __future__ import annotations

import argparse
import base64
import collections
import csv
import gzip
import json
import math
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
import zipfile
import zlib
from array import array
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import allele_molecules  # noqa: E402
import cnv_arms  # noqa: E402
import cnv_normals  # noqa: E402
import cnv_verdict  # noqa: E402
import junctions_on_hg38  # noqa: E402
import mark_normal_lists  # noqa: E402
import normal_lists  # noqa: E402
import report_inputs  # noqa: E402
import strand_pairs  # noqa: E402
from copy_number_tables import Rules  # noqa: E402

SEED = 20261224
CASE = "CONSTRUCTED_CASE"
PANEL = "constructed_panel"
CONTIGS = (("ctgA", 60000), ("ctgB", 60000), ("ctgC", 40000))
# What a page holds: half of it on each side of its site. The rules row
# igv_open_flank_bp must fit in it.
FLANKING = 3000
REFERENCE = "made-up reference"
RULES = REPO / "assets" / "al_evidence_rules.tsv"
COMPLEMENT = str.maketrans("ACGT", "TGCA")

JUNCTION_COLUMNS = """sample panel sv_id sv_type strands orientation sv_len
filter chrom_a pos_a start_a end_a gene_a chrom_b pos_b start_b end_b gene_b
lesion gene_a_source gene_b_source gene_a_dist gene_b_dist band_a band_b
known_pair match_flag entity tier known_freq match_quality anchor
anchor_class anchor_rule anchor_dist reportable dict_notes callers n_callers
supp_vec support_reads named_near_gene named_near_basis anchor_side support_sniffles
support_cutesv support_severus filter_sniffles filter_cutesv filter_severus
filter_worst support_savana filter_savana support_nanomonsv filter_nanomonsv
nanomonsv_confirmed nanomonsv_state orientation_sniffles orientation_cutesv
orientation_severus orientation_savana caller_orientations_agree
junction_callers support_molecules junction_reads molecules_from evidence
default_view default_view_reason igv_page_a igv_page_b junction_id junction_rows nearest_junction_bp
nearest_junction_id exchange_id run_mates_compared run_mates_with_junction
run_mates_max_molecules run_mates_max_reads stored_patients_compared
stored_patients_with_junction known_place known_place_event""".split()
# What the table of known places of the made-up panel says: of a junction the reference
# makes, which is no event, and of one people inherit, which is one.
MADE_PLACE = "No deletion: made up. The reads run through GENE17 in one piece. Also in 1 of 3 normals."
MADE_INHERITED = "Made-up inherited loss against the reference, in 3 of 3 normals."

# The table of the records the exclusion list took out: the columns of the
# annotation, then the reason.
EXCLUDED_COLUMNS = (JUNCTION_COLUMNS[:JUNCTION_COLUMNS.index("anchor_side") + 1]
                    + ["known_place", "known_place_event", "excluded_reason", "excluded_patients"])

TANDEM_COLUMNS = """sample gene label chrom ref_pos dup_length_bp in_frame
support_reads spanning_reads allelic_ratio tandem_verified tandem_identity
duplicated_side hotspot confidence callers note inside_named_gene
commonest_length_bp reads_at_commonest_length
in_frame_commonest_length exon_overlap in_simple_repeat
read_length_spread_bp""".split()

INTRAGENIC_COLUMNS = """sample gene label chrom acceptor_pos donor_pos
duplication_span_bp split_read_support insertion_support insertion_length_bp
coverage_ratio_call elevated_exons max_exon_ratio n_signals confidence
note inside_named_gene exon_overlap in_simple_repeat
read_length_spread_bp""".split()

# Made-up stretches of the made-up references: where the coding sequence of
# the made-up transcripts lies, and where a simple repeat lies. A real run
# reads them from the panel's tables of coding exons and from the simple
# repeats of each reference.
EXAMPLE_CODING = {"ctgB": [(39950, 40250)], "ctgC": [(30400, 30700), (32300, 32600)]}
EXAMPLE_REPEATS = {"ctgB": [(39150, 39600), (45000, 45400)], "ctgC": [(31150, 31250)]}


def example_overlap(stretches, chrom, start, end):
    """yes where the positions start to end share a base with a made-up
    stretch of the chromosome, otherwise no."""
    return "yes" if any(a < end and start <= b for a, b in stretches[chrom]) else "no"

CALLERS = ("Sniffles", "CuteSV", "Severus", "SAVANA")
ORIENTATION = {"+-": "tail-to-head (deletion-like)",
               "++": "tail-to-tail (inversion-like)",
               "-+": "head-to-tail (duplication-like)",
               "--": "head-to-head (inversion-like)"}
GENES = {"ctgA": ((8000, 14000, "GENE4"), (26000, 34000, "GENE1"),
                  (44000, 53000, "GENE3")),
         "ctgB": ((15000, 24000, "GENE2"), (38000, 43000, "GENE5")),
         "ctgC": ((8000, 12000, "GENE6"), (22000, 27000, "GENE7"),
                  (29000, 34000, "GENE8"))}


def run(command, **kwargs):
    done = subprocess.run(command, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, **kwargs)
    if done.returncode != 0:
        sys.stderr.write(done.stderr.decode("utf-8", "replace")[-2000:])
        raise SystemExit(f"make_report_example: failed: {' '.join(map(str, command))}")
    return done


def revcomp(sequence):
    return sequence.translate(COMPLEMENT)[::-1]


# ---------------------------------------------------------------------------
# The reference and the reads
# ---------------------------------------------------------------------------

def make_reference(folder, rng, tools):
    folder.mkdir(parents=True, exist_ok=True)
    fasta = folder / "constructed_reference.fa"
    genome = {}
    with open(fasta, "w") as fh:
        for name, length in CONTIGS:
            sequence = "".join(rng.choice("ACGT") for _ in range(length))
            genome[name] = sequence
            fh.write(f">{name}\n")
            for at in range(0, length, 60):
                fh.write(sequence[at:at + 60] + "\n")
    run([str(tools / "samtools"), "faidx", fasta.name], cwd=folder)
    return fasta, genome


def with_errors(sequence, rng, rate=0.004):
    out = list(sequence)
    for at in range(len(out)):
        if rng.random() < rate:
            out[at] = rng.choice("ACGT")
    return "".join(out)


def make_reads(folder, genome, rng, tools, fasta):
    """Background reads over every contig, and reads across each made-up
    junction. The junctions are those of the tables below."""
    folder.mkdir(parents=True, exist_ok=True)
    reads = []

    def piece(contig, start, end):
        return genome[contig][max(0, start):min(len(genome[contig]), end)]

    for name, length in CONTIGS:
        for _ in range(int(length * 14 / 3500)):
            size = rng.randint(1800, 5200)
            start = rng.randint(-size // 2, length - size // 2)
            sequence = piece(name, start, start + size)
            if len(sequence) > 600:
                reads.append(sequence)

    def across(count, left, right):
        for _ in range(count):
            a, b = rng.randint(900, 2600), rng.randint(900, 2600)
            reads.append(left(a) + right(b))

    # A translocation and its reciprocal: ctgA 30,000 with ctgB 20,000.
    across(24, lambda n: piece("ctgA", 30000 - n, 30000),
           lambda n: piece("ctgB", 20000, 20000 + n))
    across(9, lambda n: piece("ctgB", 20300 - n, 20300),
           lambda n: piece("ctgA", 30250, 30250 + n))
    # A deletion: ctgA 45,000 to 52,000.
    across(14, lambda n: piece("ctgA", 45000 - n, 45000),
           lambda n: piece("ctgA", 52000, 52000 + n))
    # An inversion junction: ctgC 10,000 with 25,000.
    across(8, lambda n: piece("ctgC", 10000 - n, 10000),
           lambda n: revcomp(piece("ctgC", 25000 - n, 25000)))
    # A second, weak inversion junction on ctgC.
    across(2, lambda n: piece("ctgC", 15000 - n, 15000),
           lambda n: revcomp(piece("ctgC", 36000 - n, 36000)))
    # A tandem duplication of 60 bases at ctgB 40,000.
    across(10, lambda n: piece("ctgB", 40060 - n, 40060),
           lambda n: piece("ctgB", 40000, 40000 + n))
    # A duplication inside a gene: ctgC 30,000 to 33,000.
    across(6, lambda n: piece("ctgC", 33000 - n, 33000),
           lambda n: piece("ctgC", 30000, 30000 + n))

    fastq = folder / "constructed_reads.fq"
    with open(fastq, "w") as fh:
        for number, sequence in enumerate(reads, 1):
            sequence = with_errors(sequence, rng)
            if rng.random() < 0.5:
                sequence = revcomp(sequence)
            fh.write(f"@constructed_read_{number:05d}\n{sequence}\n+\n"
                     f"{'I' * len(sequence)}\n")
    # The header of an alignment file names the commands that made it, and
    # the IGV pages carry that header. The commands are run from --work with
    # relative paths, and the sorter writes no line of its own, so that no
    # path of this machine is in a page.
    work = folder.parent
    bam = folder / "constructed_reads.bam"
    sam = folder / "constructed_reads.sam"
    with open(sam, "wb") as out:
        done = subprocess.run([str(tools / "minimap2"), "-a", "-x", "map-ont",
                               "-t", "2", os.path.relpath(fasta, work),
                               os.path.relpath(fastq, work)],
                              stdout=out, stderr=subprocess.PIPE, cwd=work)
    if done.returncode != 0:
        raise SystemExit("make_report_example: minimap2 failed: "
                         + done.stderr.decode("utf-8", "replace")[-500:])
    run([str(tools / "samtools"), "sort", "--no-PG", "-o",
         os.path.relpath(bam, work), os.path.relpath(sam, work)], cwd=work)
    run([str(tools / "samtools"), "index", os.path.relpath(bam, work)], cwd=work)
    sam.unlink()
    return bam, len(reads)


# ---------------------------------------------------------------------------
# The tables
# ---------------------------------------------------------------------------

# Made-up genes at the scale of chromosomes, for the drawings of the report:
# (chromosome, first base, strand, exons, bases of an exon, bases between two,
# first and last coding exon or none). They lie on the first reference; on the
# second every gene lies SHIFT bases further, with the same exons.
SHIFT = 250_000
CHROMOSOME_GENES = {
    "GENE11": ("chr2", 60_000_000, "+", 10, 120, 4_000, (2, 10)),
    "GENE12": ("chr12", 48_000_000, "-", 12, 120, 5_000, (1, 12)),
    "GENE13": ("chr17", 31_000_000, "+", 30, 150, 3_000, (1, 30)),
    "GENE14": ("chr11", 118_000_000, "+", 24, 120, 2_500, (1, 24)),
    "GENE15": ("chrX", 48_000_000, "+", 6, 200, 2_000, (1, 6)),
    "GENE16": ("chrX", 100_000_000, "-", 1, 1_800, 0, (1, 1)),
    "GENE17": ("chr4", 54_000_000, "+", 14, 130, 3_500, (2, 14)),
    "GENE18": ("chr4", 54_400_000, "+", 18, 121, 3_000, (1, 18)),
    "GENE19": ("chr7", 102_000_000, "+", 20, 140, 6_000, (1, 20)),
    # one gene in each of the other numbers of copies a drawing has a colour for
    "GENE20": ("chr13", 48_000_000, "+", 8, 120, 4_000, (1, 8)),
    "GENE21": ("chr21", 36_000_000, "-", 9, 150, 8_000, (2, 9)),
    "GENE22": ("chr14", 60_000_000, "+", 5, 140, 3_000, (1, 5)),
    "GENE23": ("chr19", 40_000_000, "+", 7, 130, 2_500, (1, 7)),
    # on a chromosome lost as a whole: no change against its own chromosome
    "GENE24": ("chr16", 67_000_000, "+", 12, 130, 4_000, (3, 12)),
}
# A region of the made-up panel that holds no gene, and how far a region
# reaches beyond its gene.
ARRAY_REGION = ("ARRAY_REGION", "chr10", 130_000_000, 40_000)
REGION_MARGIN = 5_000


def made_exons(gene, reference):
    """The exons of a made-up gene in the order of the reference."""
    if gene in CHROMOSOME_GENES:
        _chrom, start, _strand, count, size, gap, _coding = CHROMOSOME_GENES[gene]
        start += SHIFT if reference == "hg38" else 0
        return [(start + n * (size + gap), start + n * (size + gap) + size) for n in range(count)]
    return CONTIG_EXONS[gene]


# The exons of the made-up genes on the made-up contigs, so that a segment or a
# duplication of the tables covers the exons its row names.
CONTIG_EXONS = {
    "GENE1": [(26000, 26300), (28500, 28700), (30500, 30800), (33500, 34000)],
    "GENE2": [(15000, 15300), (22500, 22800), (23700, 24000)],
    "GENE3": [(44000, 44300), (46000, 46200), (48500, 48800), (50000, 50300), (52500, 53000)],
    "GENE4": [(8000, 8200), (9500, 9700), (11000, 11200), (13500, 14000)],
    "GENE5": [(38000, 38200), (39950, 40250), (42500, 43000)],
    "GENE6": [(8000, 8300), (11500, 12000)],
    "GENE7": [(22000, 22300), (24000, 24300), (26500, 27000)],
    "GENE8": [(29000, 29200), (30400, 30700), (32300, 32600), (33800, 34000)],
}


def chromosome_band(chrom, position):
    for line in (REPO / "assets" / "chm13v2.0_cytobands_allchrs.bed").read_text().splitlines():
        cells = line.split("\t")
        if cells[0] == chrom and int(cells[1]) < position <= int(cells[2]):
            return chrom[3:] + cells[3]
    raise SystemExit(f"make_report_example: no band at {chrom}:{position}")


def gene_at(contig, position):
    """(gene, source, distance) the way the annotation states them."""
    if contig not in GENES:
        for name, (chrom, *_rest) in CHROMOSOME_GENES.items():
            exons = made_exons(name, "t2t")
            distance = max(exons[0][0] - position, position - exons[-1][1], 0)
            if chrom == contig and distance <= 200_000:
                return name, "panel", str(distance)
        return chromosome_band(contig, position), "cytoband", ""
    best = None
    for start, end, name in GENES[contig]:
        if start <= position <= end:
            return name, "panel", "0"
        distance = min(abs(position - start), abs(position - end))
        if best is None or distance < best[1]:
            best = (name, distance)
    return best[0], "gene_model", str(best[1])


def inside_gene(gene, contig, *positions):
    """yes or no: whether every position lies inside the gene, the way the
    duplication callers state it."""
    for start, end, name in GENES[contig]:
        if name == gene:
            return "yes" if all(start < p <= end for p in positions) else "no"
    return "not assessed"


def band(contig, position):
    if contig not in GENES:
        return chromosome_band(contig, position)
    arm = "p" if position < dict(CONTIGS)[contig] // 2 else "q"
    return f"{contig[-1]}{arm}{1 + position // 10000}"


def junction_row(number, kind, strands, a, b, callers, reads, **more):
    """One row of the junction table. `a` and `b` are (contig, position);
    `callers` the callers of the record; `reads` its supporting reads."""
    (chrom_a, pos_a), (chrom_b, pos_b) = a, b
    gene_a, source_a, dist_a = gene_at(chrom_a, pos_a)
    gene_b, source_b, dist_b = gene_at(chrom_b, pos_b)
    insertion = kind == "INS"
    states = {c: (c in callers) for c in CALLERS}
    row = {name: "" for name in JUNCTION_COLUMNS}
    row.update(
        sample=CASE, panel=PANEL, sv_id=f"ID_{number}_1", sv_type=kind,
        strands=strands, orientation=ORIENTATION[strands],
        sv_len="" if kind == "TRA" else str(more.pop("length", abs(pos_b - pos_a))),
        filter="PASS", chrom_a=chrom_a, pos_a=str(pos_a),
        start_a=str(pos_a - more.get("spread", 2)), end_a=str(pos_a + more.get("spread", 2)),
        gene_a=gene_a, chrom_b=chrom_b, pos_b=str(pos_b),
        start_b=str(pos_b - more.get("spread", 2)), end_b=str(pos_b + more.pop("spread", 2)),
        gene_b=gene_b, gene_a_source=source_a, gene_b_source=source_b,
        gene_a_dist=dist_a, gene_b_dist=dist_b, band_a=band(chrom_a, pos_a),
        band_b=band(chrom_b, pos_b), reportable="no",
        callers=",".join(c for c in CALLERS if states[c]),
        n_callers=str(len(callers)),
        supp_vec="".join("1" if states[c] else "0" for c in CALLERS),
        support_reads=str(reads), named_near_gene="not applicable",
        named_near_basis="not applicable", anchor_side="not applicable",
        nanomonsv_confirmed="no", nanomonsv_state="not reported",
        default_view_reason="not applicable",
        junction_id=f"J{number:04d}", junction_rows="1",
        nearest_junction_bp="none", nearest_junction_id="none",
        exchange_id="not applicable", run_mates_compared="2",
        run_mates_with_junction="0", run_mates_max_molecules="not applicable",
        run_mates_max_reads="not applicable", stored_patients_compared="6",
        stored_patients_with_junction="0")
    stated = [c for c in CALLERS if states[c]]
    for caller in CALLERS:
        low = caller.lower()
        if states[caller]:
            row[f"support_{low}"] = str(max(1, reads - CALLERS.index(caller)))
            row[f"filter_{low}"] = "PASS"
            row[f"orientation_{low}"] = ("no orientation (insertion)"
                                         if insertion else strands)
        else:
            row[f"orientation_{low}"] = "caller not in the row"
    row["filter_worst"] = "PASS"
    row["caller_orientations_agree"] = (
        "no caller states an orientation" if insertion
        else "one caller states an orientation" if len(stated) == 1 else "yes")
    row["junction_callers"] = row["callers"]
    row.update({k: str(v) for k, v in more.items()})
    return row


def story_rows():
    """The rows a reader is meant to find: named and unnamed junctions with
    much, little and one-sided support."""
    def view(row, molecules, shown, reason, page=True, twice=0):
        # twice: so many of the molecules were read on both strands
        reads = molecules + twice
        more = (f" ({reads} reads; {twice} molecule{'' if twice == 1 else 's'} read on both strands)"
                if twice else "")
        callers = row["junction_callers"].split(",")
        counted = [c for c in callers if c != "SAVANA"]
        row.update(reportable="yes", support_molecules=str(molecules),
                   junction_reads=str(reads), molecules_from=strand_pairs.counted_from(reads, twice),
                   default_view=shown, default_view_reason=reason,
                   evidence=f"{molecules} molecule{'' if molecules == 1 else 's'}{more}; "
                            f"{len(callers)} caller{'' if len(callers) == 1 else 's'} "
                            f"({', '.join(callers)}); {len(counted)} counted "
                            f"for the default view")
        if page:
            row["igv_page_a"] = f"{row['sv_id']}.A.html"
            row["igv_page_b"] = f"{row['sv_id']}.B.html"
        return row

    def named(row, name, entity, tier, basis, near="yes"):
        row.update(known_pair=name, entity=entity, tier=tier,
                   match_quality="full", named_near_gene=near,
                   named_near_basis=basis, known_freq="made up")
        return row

    def anchored(row, gene, side, rule="gene body", distance=0):
        """The end of the record that lies at an anchor of the panel."""
        row.update(anchor=gene, anchor_class="constructed_class", anchor_rule=rule,
                   anchor_dist=str(distance), anchor_side=side)
        return row

    rows = []
    # 1. The named translocation, two records of one junction.
    for number, callers, reads in ((101, CALLERS, 26), (102, ("Severus", "SAVANA"), 24)):
        row = junction_row(number, "TRA", "+-", ("ctgA", 30000 + (number - 101)),
                           ("ctgB", 20000 + 2 * (number - 101)), callers, reads,
                           support_nanomonsv=21, filter_nanomonsv="PASS",
                           nanomonsv_confirmed="yes", nanomonsv_state="confirmed",
                           junction_id="J0001",
                           junction_rows=2, exchange_id="E0001",
                           nearest_junction_bp=250, nearest_junction_id="J0002")
        rows.append(view(anchored(named(row, "t(A;B)(p4;p3), constructed",
                                        "Constructed entity with a GENE1::GENE2 fusion",
                                        "defining", "in GENE1; in GENE2"), "GENE1", "a"),
                         24, "yes", "support; named near its gene", twice=2))
    # 2. Its reciprocal junction: the other half of the exchange. The
    #    record states its ends the other way round: the anchor is its end b.
    row = junction_row(103, "TRA", "+-", ("ctgB", 20300), ("ctgA", 30250),
                       ("Sniffles", "CuteSV", "SAVANA"), 9, junction_id="J0002",
                       exchange_id="E0001", nearest_junction_bp=250,
                       nearest_junction_id="J0001", support_nanomonsv=7,
                       filter_nanomonsv="PASS", nanomonsv_confirmed="yes",
                       nanomonsv_state="confirmed")
    rows.append(view(anchored(named(row, "t(A;B)(p4;p3), constructed",
                                    "Constructed entity with a GENE1::GENE2 fusion",
                                    "defining", "in GENE2; in GENE1"), "GENE1", "b"),
                     9, "yes", "support; named near its gene"))
    # 3. A deletion with good support, no name.
    row = junction_row(104, "DEL", "+-", ("ctgA", 45000), ("ctgA", 52000),
                       ("Sniffles", "CuteSV", "Severus", "SAVANA"), 14,
                       junction_id="J0003", lesion="GENE3-del (fraction of gene deleted 78%)",
                       support_nanomonsv=12, filter_nanomonsv="PASS",
                       nanomonsv_confirmed="yes", nanomonsv_state="confirmed")
    rows.append(view(row, 14, "yes", "support"))
    # 4. A named inversion seen by one caller: the name waives the caller
    #    condition, the molecules are those of the default view.
    #    Its partner is matched by band, which the table states as a flag.
    row = junction_row(105, "INV", "++", ("ctgC", 10000), ("ctgC", 25000),
                       ("Severus",), 8, junction_id="J0004")
    row = named(row, "inv(C)(p2q3), constructed",
                "Constructed entity with a GENE6 rearrangement",
                "emerging?", "in GENE6; in GENE7")
    row.update(match_quality="partial_band",
               match_flag="partner matched by band, not by gene")
    rows.append(view(row, 8, "yes", "named near its gene: caller condition waived"))
    # 5. A named inversion with two molecules: named, and not in the view.
    row = junction_row(106, "INV", "++", ("ctgC", 15000), ("ctgC", 36000),
                       ("SAVANA",), 2, junction_id="J0005")
    rows.append(view(named(row, "inv(C)(p2q3), constructed",
                           "Constructed entity with a GENE6 rearrangement",
                           "emerging",
                           "3000 bp from GENE6 (no window: limit 100000 bp); "
                           "2000 bp from GENE8 (no window: limit 100000 bp)"),
                     2, "no", "named near its gene: molecules below the default view"))
    # 6. A tandem duplication with support, no name. nanomonsv has a
    #    record of it and filtered it itself: seen and rejected.
    row = junction_row(107, "DUP", "-+", ("ctgC", 30000), ("ctgC", 33000),
                       ("Sniffles", "CuteSV"), 6, junction_id="J0006",
                       support_nanomonsv=4, filter_nanomonsv="Too_small_size",
                       nanomonsv_state="rejected")
    rows.append(view(row, 6, "yes", "support"))
    # 7. A reportable translocation with little support: no page.
    row = junction_row(108, "TRA", "++", ("ctgA", 12000), ("ctgC", 5000),
                       ("CuteSV",), 2, junction_id="J0007")
    rows.append(view(row, 1, "no", "support below the default view", page=False, twice=1))
    row = junction_row(109, "TRA", "+-", ("ctgB", 52000), ("ctgC", 18000),
                       ("Sniffles", "CuteSV", "SAVANA"), 2, junction_id="J0008",
                       run_mates_with_junction=2, run_mates_max_molecules=5,
                       run_mates_max_reads=6, stored_patients_with_junction=4)
    rows.append(view(row, 2, "no", "support below the default view", page=False))
    # 8. A second junction of the anchor of the named translocation, with
    #    another partner and little support: the two share an event group.
    row = junction_row(110, "TRA", "+-", ("ctgA", 31500), ("ctgC", 23000),
                       ("Sniffles", "SAVANA"), 3, junction_id="J0009")
    rows.append(view(anchored(row, "GENE1", "a"), 3, "no",
                     "support below the default view", page=False))
    rows += chromosome_rows(view, named, anchored)
    # 9. A named translocation of the defining tier with two molecules: it
    #    is named and it is not in the default view, so the card of the
    #    defining events counts it and does not name it.
    row = junction_row(111, "TRA", "+-", ("ctgB", 33000), ("ctgC", 41000),
                       ("SAVANA",), 2)
    rows.append(view(named(row, "t(B;C)(p5;p1), constructed",
                           "Constructed entity with a GENE4::GENE9 fusion",
                           "defining", "in GENE4; in GENE9"),
                     2, "no", "named near its gene: molecules below the default view",
                     page=False))
    return rows


def intron(gene, after):
    """The middle of the stretch between two exons of a made-up gene, by the
    number of the exon before it on the transcript."""
    chrom, _s, strand, count, *_rest = CHROMOSOME_GENES[gene]
    exons = made_exons(gene, "t2t")
    if strand == "-":
        after = count - after
    return chrom, (exons[after - 1][1] + exons[after][0]) // 2


def chromosome_rows(view, named, anchored):
    """One event of each kind the drawings know, at the scale of chromosomes.
    No page of the alignments is made for them: the made-up reads lie on the
    contigs."""
    rows, number = [], 120

    def event(kind, strands, a, b, callers, reads, **more):
        nonlocal number
        number += 1
        return junction_row(number, kind, strands, a, b, callers, reads, junction_id=f"J{number:04d}", **more)

    def kept(row, molecules):
        return view(row, molecules, "yes", "support", page=False)

    # a joined gene with its reciprocal junction; the second gene runs the
    # other way, so both ends keep the part before their break
    five, three = intron("GENE11", 4), intron("GENE12", 6)
    row = event("TRA", "++", five, three, CALLERS, 22, exchange_id="E0002")
    rows.append(kept(anchored(named(row, "t(2;12)(p16;q13), constructed", "Constructed entity with a GENE11::GENE12 fusion",
                                    "recurrent", "in GENE11; in GENE12"), "GENE11", "a"), 20))
    row = event("TRA", "--", (five[0], five[1] + 12), (three[0], three[1] + 9), ("Severus", "SAVANA"), 11, exchange_id="E0002")
    rows.append(kept(anchored(named(row, "t(2;12)(p16;q13), constructed", "Constructed entity with a GENE11::GENE12 fusion",
                                    "recurrent", "in GENE11; in GENE12"), "GENE11", "a"), 11))
    # exons missing inside a gene
    rows.append(kept(event("DEL", "+-", intron("GENE13", 14), intron("GENE13", 28), CALLERS, 15,
                           lesion="GENE13-del (fraction of gene deleted 47%)", known_place=MADE_INHERITED, known_place_event="yes"), 14))
    # exons repeated inside a gene
    rows.append(kept(event("DUP", "-+", intron("GENE14", 1), intron("GENE14", 8), ("Sniffles", "CuteSV", "SAVANA"), 12), 12))
    # a stretch turned round, both junctions seen
    row = event("INV", "++", intron("GENE19", 10), ("chr7", 103_400_000), ("Sniffles", "Severus", "SAVANA"), 8)
    row.update(orientation_severus="++; --", orientation_sniffles="inversion (++ or --)")
    rows.append(kept(row, 8))
    # two genes joined by the loss of what lies between them
    rows.append(kept(named(event("DEL", "+-", intron("GENE17", 9), intron("GENE18", 6), CALLERS, 13, known_place=MADE_PLACE, known_place_event="no"),
                           "del(4)(q12q12), constructed", "Constructed entity with a GENE17::GENE18 fusion",
                           "defining", "in GENE17; in GENE18"), 13))
    # a partner that is an element: a gene at a distance and a place without a gene
    row = event("TRA", "+-", ("chrX", 48_060_000), ("chr14", 95_000_000), ("Sniffles", "CuteSV", "Severus"), 9)
    row.update(orientation_sniffles="one strand (+- or -+)")
    row = anchored(row, "GENE15", "a", "window", int(row["gene_a_dist"]))
    row["anchor_class"] = "enhancer_hijack"
    rows.append(kept(row, 9))
    # callers that do not agree on the orientation
    row = event("TRA", "+-", ("chr3", 170_000_000), ("chr8", 60_000_000), ("Severus", "SAVANA"), 7)
    row.update(orientation_savana="++", caller_orientations_agree="no")
    rows.append(kept(row, 7))
    # an exchange whose records end at more than two places
    for place in (30_000_000, 34_000_000):
        rows.append(kept(event("TRA", "+-", ("chr6", 26_000_000), ("chr20", place), ("Sniffles", "SAVANA"), 6,
                               exchange_id="E0003"), 6))
    # an insertion
    rows.append(kept(event("INS", "+-", intron("GENE19", 3), intron("GENE19", 3), ("Sniffles", "CuteSV"), 6, length=318), 6))
    # both ends keep the start of their gene: no joined gene
    rows.append(kept(event("TRA", "++", intron("GENE17", 3), intron("GENE13", 5), ("Sniffles", "CuteSV", "Severus"), 5), 5))
    return rows


def excluded_rows():
    """Records the exclusion list of a panel takes out of the junction
    table: the same junction in many patients."""
    rows = []
    for number, a, b, patients in ((301, ("ctgB", 41000), ("ctgC", 31000), 7),
                                   (302, ("ctgB", 41002), ("ctgC", 31001), 7),
                                   (303, ("ctgA", 9000), ("ctgB", 57000), 4)):
        row = junction_row(number, "TRA", "+-", a, b, ("Sniffles", "CuteSV"), 3)
        row.update(reportable="yes",
                   excluded_reason=f"same coordinates in {patients} of 9 patients: "
                                   f"{row['gene_a']} x {row['band_b']}; spread 2/1 bp",
                   excluded_patients=f"{patients} of 9 patients")
        rows.append(row)
    return rows


def background_rows(rng, first):
    """Records that are not reportable: the bulk of a caller's output."""
    rows = []
    kinds = (("INS", "+-"), ("DEL", "+-"), ("DEL", "+-"), ("INS", "+-"),
             ("DUP", "-+"), ("INV", "++"), ("TRA", "+-"))
    for offset in range(64):
        kind, strands = kinds[offset % len(kinds)]
        contig, length = CONTIGS[rng.randrange(len(CONTIGS))]
        position = rng.randint(500, length - 3000)
        if kind == "TRA":
            other, other_length = CONTIGS[rng.randrange(len(CONTIGS))]
            partner = (other, rng.randint(500, other_length - 500))
            size = None
        elif kind == "INS":
            size = rng.choice((31, 32, 34, 36, 40, 52, 118, 304))
            partner = (contig, position)
        else:
            size = rng.choice((33, 41, 58, 96, 210, 730, 1900))
            partner = (contig, position + size)
        callers = rng.choice((("SAVANA",), ("CuteSV",), ("Sniffles",),
                              ("CuteSV", "SAVANA"), ("Sniffles", "CuteSV"),
                              ("Sniffles", "CuteSV", "SAVANA")))
        more = {"junction_id": f"J{first + offset:04d}"}
        if size is not None:
            more["length"] = size
        row = junction_row(first + offset + 200, kind, strands,
                           (contig, position), partner, callers,
                           rng.randint(1, 4), **more)
        if "SAVANA" in callers:
            row["filter_savana"] = rng.choice(("PREDICTED_NOISE", "PREDICTED_NOISE", "PASS"))
        if rng.random() < 0.2:
            row["filter_worst"] = "q5"
        if rng.random() < 0.3:
            row["stored_patients_with_junction"] = str(rng.randint(1, 6))
        rows.append(row)
    return rows


def write_table(path, columns, rows, notes=()):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as fh:
        for note in notes:
            fh.write(f"# {note}\n")
        fh.write("\t".join(columns) + "\n")
        for row in rows:
            fh.write("\t".join(str(row[c]) for c in columns) + "\n")


def make_tables(published, rng):
    rows = story_rows() + background_rows(rng, 10)
    rng.shuffle(rows)
    write_table(published / "t2t" / "fusions" / f"{CASE}.leukemia_annotated.tsv",
                JUNCTION_COLUMNS, rows, notes=(
        "constructed example: every row of this table is made up; no patient "
        "and no run is behind it",
        "strands and orientation: written by the merge tool for the merged "
        "record; the orientation the callers state is in the columns "
        "orientation_<caller>"))
    write_table(published / "t2t" / "fusions" / f"{CASE}.excluded_junctions.tsv",
                EXCLUDED_COLUMNS, excluded_rows())

    def tandem(position, length, reads, spanning, confidence, note, most=None):
        # most: (the length most reads carry, how many carry it); without it
        # every read carries the length the caller states
        commonest, at_commonest = most or (length, reads)
        return dict(sample=CASE, gene="GENE5", label="GENE5-ITD", chrom="ctgB",
                    ref_pos=position, dup_length_bp=length,
                    in_frame="yes" if length % 3 == 0 else "no",
                    support_reads=reads, spanning_reads=spanning,
                    allelic_ratio=f"{reads / max(1, spanning):.3f}",
                    tandem_verified="yes", tandem_identity="1.000",
                    duplicated_side="downstream", hotspot="none",
                    confidence=confidence, callers="call_tandem_dup", note=note,
                    inside_named_gene=inside_gene("GENE5", "ctgB", position),
                    commonest_length_bp=commonest,
                    reads_at_commonest_length=at_commonest,
                    in_frame_commonest_length="yes" if commonest % 3 == 0 else "no",
                    # the row covers the bases after the point (downstream)
                    exon_overlap=example_overlap(EXAMPLE_CODING, "ctgB", position, position + length),
                    in_simple_repeat=example_overlap(EXAMPLE_REPEATS, "ctgB", position, position + length),
                    # the reads of the first row carry 60 to 68 bases; the
                    # others differ by what their position gives, 0 to 4
                    read_length_spread_bp=2 * abs(commonest - length) if most else position % 5)

    low = "few reads; seen once in the reads of the gene"
    # The caller states 60 bases, in frame; seven of the ten reads carry 64.
    tandems = [tandem(40060, 60, 10, 31, "high", "duplication verified on the reads",
                      most=(64, 7))]
    # The callers search the window of the panel that holds the gene, which
    # is wider than the gene: some rows of low confidence lie inside the
    # gene, most outside it.
    tandems += [tandem(position, rng.choice((12, 15, 16, 20, 24)),
                       rng.randint(3, 5), rng.randint(28, 36), "low", low)
                for position in [40000 + rng.randint(-900, 900) for _ in range(3)]
                + [rng.choice((rng.randint(30500, 37500), rng.randint(43500, 52000)))
                   for _ in range(8)]]
    # Inside the gene with fewer reads than the default view asks for.
    tandems.append(tandem(40030, 18, 2, 30, "low", low))
    # Inside the gene with the reads of the default view, in a simple repeat
    # and over no coding exon: not in the default view, one button away.
    tandems.append(tandem(39400, 24, 5, 33, "low", low))
    write_table(published / "hg38" / "focal_dup" / f"{CASE}.GENE5.tandem_dup.tsv",
                TANDEM_COLUMNS, tandems)
    write_table(published / "hg38" / "focal_dup" / f"{CASE}.GENE2.tandem_dup.tsv",
                TANDEM_COLUMNS, [])

    def intragenic(acceptor, donor, split, confidence, note):
        return dict(sample=CASE, gene="GENE8", label="GENE8-PTD", chrom="ctgC",
                    acceptor_pos=acceptor, donor_pos=donor,
                    duplication_span_bp=donor - acceptor, split_read_support=split,
                    insertion_support=0, insertion_length_bp="not applicable",
                    coverage_ratio_call="not_run", elevated_exons="not assessed",
                    max_exon_ratio="not assessed", n_signals=1,
                    confidence=confidence, note=note,
                    inside_named_gene=inside_gene("GENE8", "ctgC", acceptor, donor),
                    exon_overlap=example_overlap(EXAMPLE_CODING, "ctgC", acceptor, donor),
                    # the site of an intragenic row is its two positions
                    in_simple_repeat="yes" if "yes" in (
                        example_overlap(EXAMPLE_REPEATS, "ctgC", acceptor, acceptor),
                        example_overlap(EXAMPLE_REPEATS, "ctgC", donor, donor)) else "no",
                    read_length_spread_bp=(donor - acceptor) % 7)

    write_table(published / "t2t" / "focal_dup" / f"{CASE}.GENE8.intragenic_dup.tsv",
                INTRAGENIC_COLUMNS,
                [intragenic(30000, 33000, 6, "high", "split reads join the end of the span to its start"),
                 intragenic(31200, 31950, 2, "low", "two split reads"),
                 # Graded high by the caller and outside the gene: the grade
                 # does not put a row into the default view.
                 intragenic(34900, 36400, 5, "high", "split reads beyond the end of the gene")])
    return len(rows), len(tandems)


def complete_duplications(work, python):
    """The tables of the duplication callers as the pipeline publishes
    them: completed by bin/duplication_evidence.py (the default view, the
    run-mates, the stored set). One made-up run-mate has a table for the
    gene of the tandem rows; the gene of the intragenic rows has none, and
    no stored set is given, so those counts read "not assessed"."""
    published = work / "published"
    callers = work / "callers"
    callers.mkdir()
    mate = callers / "CONSTRUCTED_MATE.GENE5.tandem_dup.tsv"
    template = dict(sample="CONSTRUCTED_MATE", gene="GENE5", label="GENE5-ITD",
                    chrom="ctgB", spanning_reads=30, tandem_verified="yes",
                    tandem_identity="1.000", duplicated_side="downstream",
                    hotspot="none", confidence="low", callers="call_tandem_dup",
                    note="few reads; seen once in the reads of the gene",
                    inside_named_gene="yes", exon_overlap="no",
                    in_simple_repeat="no", read_length_spread_bp=0)
    write_table(mate, TANDEM_COLUMNS, [
        dict(template, ref_pos=position, dup_length_bp=length,
             in_frame="yes" if length % 3 == 0 else "no", support_reads=reads,
             allelic_ratio=f"{reads / 30:.3f}", commonest_length_bp=length,
             reads_at_commonest_length=reads,
             in_frame_commonest_length="yes" if length % 3 == 0 else "no")
        for position, length, reads in ((39650, 15, 4), (40410, 24, 3))])
    done = 0
    for folder in ("hg38", "t2t"):
        for table in sorted((published / folder / "focal_dup").glob(f"{CASE}.*_dup.tsv")):
            own = callers / table.name
            shutil.move(str(table), str(own))
            mates = ["--run-mate", str(mate)] if table.name.split(".", 1)[1] == \
                mate.name.split(".", 1)[1] else []
            run([python, str(REPO / "bin" / "duplication_evidence.py"), "annotate",
                 "--table", str(own), "--rules", str(RULES), "--output", str(table), *mates])
            done += 1
    return done


# ---------------------------------------------------------------------------
# The pages, the report and the zip
# ---------------------------------------------------------------------------

def make_pages(work, bam, fasta, tools, python):
    """The pages of the junctions and of the duplications, by the scripts
    the pipeline runs for them. Returns how many of each."""
    published = work / "published"
    env = dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ.get('PATH', '')}",
               PYTHONDONTWRITEBYTECODE="1")
    out = published / "igv" / CASE / "translocations"
    out.mkdir(parents=True, exist_ok=True)
    run([python, str(REPO / "bin" / "igv_snapshots.py"), "--mode", "translocations",
         "--sample", CASE,
         "--sites-tsv", str(published / "t2t" / "fusions" / f"{CASE}.leukemia_annotated.tsv"),
         "--bam", str(bam), "--fasta", str(fasta),
         "--out-html", str(out / f"{CASE}.translocations.html"),
         "--out-dir", str(out), "--flanking", str(FLANKING),
         "--page-rules", str(RULES), "--reference-label", REFERENCE], env=env)
    junctions = len(list(out.glob("*.html")))

    # One reference and one alignment in this example: the rows of both
    # callers are drawn on the same made-up reads.
    out = published / "igv_pages" / CASE / "duplications"
    sources = []
    for kind, folder, ending in (("tandem_duplications", "hg38", "tandem_dup.tsv"),
                                 ("intragenic_duplications", "t2t", "intragenic_dup.tsv")):
        for table in sorted((published / folder / "focal_dup").glob(f"{CASE}.*.{ending}")):
            sources += ["--source", f"{kind}={table}"]
    run([python, str(REPO / "bin" / "igv_table_pages.py"), "--sample", CASE,
         "--table", "duplications", "--assets", str(work / "assets"), *sources,
         "--alignment", f"tandem_duplications={bam},{fasta},{REFERENCE}",
         "--alignment", f"intragenic_duplications={bam},{fasta},{REFERENCE}",
         "--rules", str(RULES),
         "--flanking", str(FLANKING), "--max-rows", "200", "--out-dir", str(out)], env=env)
    return junctions, len(list(out.glob("*.html")))


# The made-up genome of the copy number part: the share of cells that carry
# the changes, and the seed its counts are drawn from.
CN_PURITY = 0.70
CN_SEED = 20261225
CN_BUILD = "made-up genome"
CN_PICTURE_DPI = 60          # the pipeline draws at 150; the example is kept small
MB = 1_000_000
SEG_HEADER = ["ID", "chrom", "start", "end", "num.mark", "seg.median.logR", "copy.number",
              "call", "subclone.status", "logR_Copy_Number", "Corrected_Copy_Number",
              "Corrected_Call"]
SEG_CALL = {0: "HOMD", 1: "HETD", 2: "NEUT", 3: "GAIN", 4: "AMP", 5: "HLAMP", 6: "HLAMP"}


def make_copy_number(work, python):
    """The copy number of the case: counts drawn here for a made-up genome,
    then the scripts of the pipeline, run from --work with paths under it.
    Returns the number of hypotheses the fit listed."""
    import numpy as np
    sys.path.insert(0, str(REPO / "tests"))
    import copy_number_sim as sim
    import copy_number_alleles as alleles
    from copy_number_tables import read_table as read_cn, write_table as write_cn

    rel = Path("published") / "hg38" / "calls" / "copy_number" / CASE
    out = work / rel
    out.mkdir(parents=True)
    bins = sim.synthetic_bins()
    male = True
    # One copy more of chr8, two of chr14, one copy less of chr16; 60 Mb of the long arm of chr5 lost, 6 Mb
    # of chr13 on both; five copies of a part of chr19 and six of a part of chr21;
    # the first 30 Mb of chr9 of one parent at two copies.
    cn = sim.copies(bins, male, {"chr8": 3, "chr14": 4, "chr16": 1}, [
        ("chr5", 70 * MB, 130 * MB, 1.0), ("chr13", 45 * MB, 51 * MB, 0.0), ("chr19", 36 * MB, 46 * MB, 5.0), ("chr21", 33 * MB, 41 * MB, 6.0)])
    minor = np.floor(cn / 2.0)
    minor[cn == 3] = 1
    minor[cn >= 5] = 1
    minor[(bins["chrom"] == "chr9") & (bins["end"] <= 30 * MB)] = 0
    minor[bins["chrom"] == "chrX"] = 0
    counts = sim.simulate_counts(bins, cn, male, CN_PURITY, CN_SEED)
    two = sim.simulate_two_read(bins, cn, minor, male, CN_PURITY, CN_SEED + 1)
    made = "constructed example: counts drawn from a fixed seed for a made-up genome"
    sim.write_inputs(out, CASE, bins, counts, male, two)
    # 70 sites in a window: more than the rules ask of a window that is read
    sites = sim.on_target_rows(bins, cn, minor, male, CN_PURITY, CN_SEED + 2, per_window=70)
    # Three sites in every other exon of two of the made-up genes, so that the
    # drawing of a gene has sites; each reads as both parents in equal number.
    for gene in ("GENE13", "GENE14"):
        chrom = CHROMOSOME_GENES[gene][0]
        for n, (start, end) in enumerate(made_exons(gene, "hg38")[::2]):
            for k in range(3):
                alternate = 14 + (n * 7 + k * 5) % 13
                sites.append(dict(sites[0], chrom=chrom, pos=start + 20 + 30 * k, window=gene, arm="q",
                                  ref_reads=40 - alternate, alt_reads=alternate))
    order = {c: n for n, c in enumerate(dict.fromkeys(bins["chrom"]))}
    sites.sort(key=lambda r: (order[r["chrom"]], r["pos"]))
    columns = list(sites[0])
    with open(out / f"{CASE}.cn_on_target_sites.tsv.gz", "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as fh:
            fh.write((f"# {made}\n" + "\t".join(columns) + "\n" + "".join(
                "\t".join(str(r[c]) for c in columns) + "\n" for r in sites)).encode())

    # The bins of 100 kb, by the script of the pipeline: the reads of each bin of 1 Mb
    # fall into its ten by chance.
    fine = work / "reads" / "fine_bins"
    fine.mkdir(parents=True)
    drawn = np.random.default_rng(CN_SEED + 3)
    reference, reads_of = [], []
    for i in range(len(bins["chrom"])):
        for part in range(10):
            a = int(bins["start"][i]) + part * MB // 10
            reference.append([bins["chrom"][i], a, a + MB // 10, f"{bins['gc'][i]:.4f}", f"{bins['map'][i]:.4f}", f"{bins['reptime'][i]:.4f}",
                              bool(bins["is_centromere_or_gap"][i]), bins["arm"][i]])
            reads_of.append([bins["chrom"][i], a, int(drawn.poisson(counts[i]))])
    for name, head, rows in (("reference", "chrom start end gc map reptime is_centromere_or_gap arm", reference), ("counts", "chrom start raw_reads", reads_of)):
        (fine / f"{name}.tsv").write_text("\t".join(head.split()) + "\n" + "".join("\t".join(str(c) for c in r) + "\n" for r in rows))
    (fine / "record.json").write_text(json.dumps({"x_normal_copies": 1 if male else 2}))
    run([python, str(REPO / "bin" / "copy_number_fine_bins.py"), "--sample", CASE, "--counts", str((fine / "counts.tsv").relative_to(work)),
         "--bins", str((fine / "reference.tsv").relative_to(work)), "--coarse-bins", str(rel / f"{CASE}.cn_bins.tsv"),
         "--coarse-record", str((fine / "record.json").relative_to(work)), "--rules", str(REPO / "assets" / "copy_number_rules.tsv"),
         "--out", str(rel / f"{CASE}.cn_fine_bins.tsv.gz"), "--json", str(rel / f"{CASE}.cn_fine_bins.json")], cwd=work)

    # The windows of the panel, by the function of the pipeline that reads
    # them: here every window is the 200 kb its sites were drawn in.
    rules = sim.rules()
    start_of = {(ch, int(s) // MB): int(s) for ch, s in zip(bins["chrom"], bins["start"])}
    arm_at = {(ch, int(s)): a for ch, s, a in zip(bins["chrom"], bins["start"], bins["arm"])}
    by_chrom = {}
    for row in sites:
        by_chrom.setdefault(row["chrom"], []).append(row)
    table, reads = {}, {}
    for chrom, rows in by_chrom.items():
        first = [start_of[(chrom, r["pos"] // MB)] for r in rows]
        table[chrom] = {"window": np.array([r["window"] for r in rows], dtype=object),
                        "w_start": np.array(first, dtype=np.int64),
                        "w_end": np.array(first, dtype=np.int64) + 200000,
                        "af": np.array([float(r["population_af"]) for r in rows])}
        reads[chrom] = (np.array([r["ref_reads"] for r in rows], dtype=np.int64),
                        np.array([r["alt_reads"] for r in rows], dtype=np.int64))
    write_cn(out / f"{CASE}.cn_windows.tsv", alleles.WINDOW_COLUMNS,
             alleles.window_table(table, reads, lambda ch, s: arm_at[(ch, int(s))], rules),
             notes=[made])

    # What a second method would have written for the same genome, in the
    # layout of R ichorCNA: it reads depth alone, so not the one-parent part.
    seg = work / "published" / "hg38" / "calls" / "ichorcna" / CASE / f"{CASE}.seg.txt"
    seg.parent.mkdir(parents=True)
    lengths = {}
    for ch, e in zip(bins["chrom"], bins["end"]):
        lengths[ch] = max(lengths.get(ch, 0), int(e) // MB)
    parts = []
    for ch, length in lengths.items():
        if ch == "chr5":
            parts += [(ch, 0, 70, 2), (ch, 70, 130, 1), (ch, 130, length, 2)]
        elif ch in ("chr13", "chr19", "chr21"):
            a, b, copies = {"chr13": (45, 51, 0), "chr19": (36, 46, 5), "chr21": (33, 41, 6)}[ch]
            parts += [(ch, 0, a, 2), (ch, a, b, copies), (ch, b, length, 2)]
        elif ch != "chrX":
            # the second method is run on the autosomes
            parts.append((ch, 0, length, {"chr8": 3, "chr14": 4, "chr16": 1}.get(ch, 2)))
    with open(seg, "w") as fh:
        fh.write("\t".join(SEG_HEADER) + "\n")
        for ch, a, b, copies in parts:
            log2 = np.log2(max(copies, 0.1) / 2.0) * CN_PURITY
            fh.write("\t".join(str(v) for v in (
                CASE, ch, a * MB + 1, b * MB, b - a, f"{log2:.6f}", copies, SEG_CALL[copies],
                "FALSE", f"{copies:.4f}", copies, SEG_CALL[copies])) + "\n")

    # The drawing library keeps a cache that names the fonts of the machine:
    # it is kept beside the reads, outside what the zip holds. Its settings
    # file beside the cache makes the pictures of the example half as wide
    # and half as high as the pipeline draws them, which keeps the zip small;
    # the script that draws them is the pipeline's and is not changed.
    cache = work / "reads" / "drawing_cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "matplotlibrc").write_text(f"savefig.dpi: {CN_PICTURE_DPI}\n")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg",
               MPLCONFIGDIR=str(cache), MATPLOTLIBRC=str(cache / "matplotlibrc"))
    assets = REPO / "assets"
    name = str(rel / CASE)
    script = lambda s: [python, str(REPO / "bin" / s), "--sample", CASE]
    run(script("copy_number_fit.py") + [
        "--bins", f"{name}.cn_bins.tsv", "--two-read", f"{name}.cn_two_read_bins.tsv",
        "--on-target-sites", f"{name}.cn_on_target_sites.tsv.gz",
        "--rules", str(assets / "copy_number_rules.tsv"),
        "--classes", str(assets / "karyotype_classes.tsv"),
        "--lesions", str(assets / "karyotype_lesions.tsv"),
        "--sex-complement", str(assets / "karyotype_sex_complement.tsv"),
        "--cytobands", str(assets / "hg38_cytobands_ucsc.bed"),
        "--iscn-terms", str(assets / "karyotype_iscn_terms.tsv"),
        "--genome-build", CN_BUILD,
        "--port-source", str(assets / "copy_number_port_source.tsv"),
        "--out-dir", str(rel)], cwd=work, env=env)
    run(script("copy_number_select.py") + [
        "--index", f"{name}.cn_hypotheses.tsv", "--fit-dir", str(rel), "--out-dir", str(rel)],
        cwd=work, env=env)
    run(script("copy_number_plot.py") + [
        "--index", f"{name}.cn_hypotheses.tsv", "--fit-dir", str(rel),
        "--bins", f"{name}.cn_bins.tsv", "--two-read", f"{name}.cn_two_read_bins.tsv",
        "--on-target-sites", f"{name}.cn_on_target_sites.tsv.gz",
        "--calibration", f"{name}.cn_calibration.tsv",
        "--rules", str(assets / "copy_number_rules.tsv"), "--out-dir", str(rel)],
        cwd=work, env=env)
    run(script("copy_number_crosscheck.py") + [
        "--selected", f"{name}.cn_selected.tsv", "--segments", f"{name}.cn_selected.segments.tsv",
        "--karyotype", f"{name}.cn_selected.karyotype.json", "--bins", f"{name}.cn_bins.tsv",
        "--ichorcna-seg", str(seg.relative_to(work)),
        "--rules", str(assets / "copy_number_rules.tsv"), "--out-dir", str(rel)],
        cwd=work, env=env)
    # The columns on the run-mates, by the step of the pipeline. The two
    # made-up run-mates are written from the case's own segments: one reads
    # as the case does, in the other nothing is of one parent.
    mates = work / "reads" / "run_mates"
    mates.mkdir(parents=True)
    text = (out / f"{CASE}.cn_selected.segments.tsv").read_text()
    (mates / "mate_one.segments.tsv").write_text(text)
    (mates / "mate_two.segments.tsv").write_text(re.sub(r"\tone parent[^\t\n]*", "\tbalanced", text))
    completed = mates / "completed"
    tables = [f"{CASE}.cn_allele_segments.tsv"] + sorted(p.name for p in out.glob(f"{CASE}.cn_h*.arms.tsv"))
    run([python, str(REPO / "bin" / "copy_number_run_mates.py"),
         "--rules", str(assets / "copy_number_rules.tsv"), "--table"] + [str(rel / t) for t in tables]
        + ["--run-mate"] + [str((mates / f"mate_{n}.segments.tsv").relative_to(work)) for n in ("one", "two")]
        + ["--out-dir", str(completed.relative_to(work))], cwd=work, env=env)
    for table in tables:
        shutil.copyfile(completed / table, out / table)
    return len(read_cn(out / f"{CASE}.cn_hypotheses.tsv"))


# ---------------------------------------------------------------------------
# gene-level copy number
# ---------------------------------------------------------------------------

REGION_COLUMNS = """sample region chrom start end n_bins median_log2
log2_vs_panel chrom_baseline ratio copy_number call n_reference_samples
copies_expected depth_share_expected copies_expected_basis median_depth
depth_over_autosomal_median covered_share
run_mate_depths_over_autosomal_median run_mate_covered_shares run_mate_calls
run_mate_median_log2 run_mate_copy_numbers run_spread_log2
same_reading_in_run candidate_artefact_in_run default_view_segments
reference_kind reference_n""".split()
REGION_SEGMENT_COLUMNS = """sample region chrom start end n_bins span_bp
departure_log2 z region_level_log2 median_log2 copy_number copies_expected
call own_departure_log2 own_z run_mate_departures_log2 run_mate_z
own_depth_reading covered_share covered_share_lowest_run_mate no_reads scan_start
scan_end fitted_start fitted_end levels_in_fitted_interval transcript_gene
transcript transcript_basis exons exon_support edge_start_to_exon_bp
edge_end_to_exon_bp junction_match junctions junction_types junction_edges
junction_distances_bp junction_reads junction_molecules junction_callers known_place
default_view outside_default_view_because note reference_kind
reference_n""".split()
DEPTH_SUPPORT_COLUMNS = """sample sv_id sv_type strands chrom start end
span_bp region support_reads support_molecules callers
structural_default_view bins_inside bins_beside covered_share_inside
depth_inside_over_beside log2_depth_inside_over_beside
run_mate_depth_inside_over_beside segments_at_both_edges segment_calls
segment_departures_log2 reference_kind reference_n""".split()
CHROMOSOME_COLUMNS = """sample chrom n_regions median_log2 copy_number call
used_as_baseline copies_expected depth_share_expected copies_expected_basis
reference_kind reference_n""".split()
REGION_BIN = 1000
# Where each region of the made-up panel lies on the made-up genome of the
# copy number section: a region of the whole extra chromosome, one of the
# lost part, one of the part of one parent, and one with no interval there.
REGION_INTERVALS = {"GENE1": ("chr1", 20_300_000), "GENE2": ("chr8", 40_300_000),
                    "GENE3": ("chr5", 90_300_000), "GENE4": ("chr3", 30_300_000),
                    "GENE5": ("chr5", 20_300_000), "GENE6": ("chr2", 50_300_000),
                    "GENE7": ("chr9", 10_300_000)}
# The level of the whole region, and the segments inside it: (first bin,
# bins, departure, how the sample's own depth reads it, exons, junction).
REGION_LEVELS = {"GENE2": 0.43, "GENE3": -0.62, "GENE8": 0.41, "GENE20": -1.74, "GENE21": 1.26, "GENE22": 0.77, "GENE23": 1.04}
# The level of a chromosome lost as a whole: the calls of its regions are read against it.
CHROMOSOME_LEVELS = {"chr16": -0.62}
ONE_COPY = ("chrX",)            # expected once: the case is a man
REGION_SEGMENTS = {
    "GENE1": [(2, 4, -0.60, "shown by the sample's own depth", "2-3", None)],
    "GENE2": [(1, 6, 0.35, "shown by the sample's own depth", "none", None)],
    "GENE4": [(4, 2, -4.20, "shown by the sample's own depth", "4", ("ID_108_1", "TRA", "start", 0, 6, 5, "Sniffles,CuteSV"))],
    "GENE5": [(2, 2, -0.31, "mirror of a change in a run-mate", "2", None)],
    "GENE6": [(1, 2, 0.33, "not shown by the sample's own depth", "none", None)],
    # a junction at both edges and no exon between them: in every table, and not highlighted
    "GENE7": [(3, 1, -0.95, "shown by the sample's own depth", "none", ("ID_146_1", "DEL", "both edges", "90;70", 9, 9, "Sniffles,CuteSV"))],
}
NO_READS = "no reads: both copies lost?"           # no_reads_said of assets/gene_cnv_rules.tsv
REGION_STATE = {"LOSS": "#257de0", "GAIN": "#ec4647"}
# The same for the regions at the scale of chromosomes: a segment is given by the
# exons it covers, with the junction that ends at its edges or none.
CHROMOSOME_SEGMENTS = {
    "GENE13": [(15, 28, -0.62, "shown by the sample's own depth",
                ("ID_123_1", "DEL", "both edges", "210;180", 15, 14, "Sniffles,CuteSV,Severus,SAVANA"))],
    "GENE14": [(2, 8, 0.45, "shown by the sample's own depth",
                ("ID_124_1", "DUP", "both edges", "150;90", 12, 12, "Sniffles,CuteSV,SAVANA"))],
    "GENE19": [(4, 5, 0.38, "mirror of a change in a run-mate", None)],
    # with these there are more changes with a junction at both edges than a
    # report has buttons for
    "GENE11": [(2, 3, -0.58, "shown by the sample's own depth",
                ("ID_141_1", "DEL", "both edges", "160;140", 9, 9, "Sniffles,CuteSV"))],
    "GENE12": [(5, 7, -0.61, "shown by the sample's own depth",
                ("ID_142_1", "DEL", "both edges", "160;140", 11, 11, "Sniffles,CuteSV"))],
    "GENE17": [(3, 4, 0.44, "shown by the sample's own depth",
                ("ID_143_1", "DUP", "both edges", "160;140", 8, 8, "Sniffles,CuteSV"))],
    "GENE18": [(9, 12, -0.6, "shown by the sample's own depth",
                ("ID_144_1", "DEL", "both edges", "160;140", 10, 10, "Sniffles,CuteSV"))],
    "GENE15": [(2, 4, 0.47, "shown by the sample's own depth",
                ("ID_145_1", "DUP", "both edges", "160;140", 7, 7, "Sniffles,CuteSV"))],
}
# A segment between the edge of a region and its gene, with a junction at both
# edges: it meets no gene. By the first bin of the region and the bins it takes.
BESIDE_SEGMENTS = {
    "GENE22": [(1, 3, -0.57, "shown by the sample's own depth", "none", ("ID_147_1", "DEL", "both edges", "120;130", 9, 8, "Sniffles,CuteSV"))],
}
BIN_COLUMNS = """region chrom start end depth covered depth_over_autosomal_median log2_own reference_value
reference_used log2_reference_adjusted run_mate_1 run_mate_2 reference_kind reference_n""".split()


def panel_intervals(reference):
    """[(chromosome, start, end, name)] of the regions of the made-up panel."""
    out = []
    for contig, genes in GENES.items():
        out += [(contig, start, end, gene) for start, end, gene in genes] if reference == "t2t" else []
    if reference == "hg38":
        out += [(chrom, start, start + 200_000, gene) for gene, (chrom, start) in REGION_INTERVALS.items()]
    for gene, (chrom, *_rest) in CHROMOSOME_GENES.items():
        exons = made_exons(gene, reference)
        out.append((chrom, exons[0][0] - REGION_MARGIN, exons[-1][1] + REGION_MARGIN, gene))
    name, chrom, start, size = ARRAY_REGION
    start += SHIFT if reference == "hg38" else 0
    return out + [(chrom, start, start + size, name)]


def numbered(gene, first, last):
    """The exons of a stretch by their numbers on the transcript: the stretch is
    given in the order of the reference."""
    _chrom, _start, strand, count, *_rest = CHROMOSOME_GENES[gene]
    return f"{first}-{last}" if strand == "+" else f"{count + 1 - last}-{count + 1 - first}"


def make_gene_level(work, python, rng):
    """The gene-level copy number of the case: made-up tables in the layout
    the gene-level steps write, a small picture of every region drawn here
    from the same made-up values, and the copy state of the selected
    hypothesis added to the table of regions by the script of the pipeline.
    Returns the number of regions and of pictures."""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    made = ("constructed example: every row of this table is made up; no patient "
            "and no run is behind it")
    out = work / "published" / "t2t" / "gene_cnv"
    plots = out / f"{CASE}.gene_cnv_plots"
    plots.mkdir(parents=True)
    common = dict(sample=CASE, reference_kind="run-mates", reference_n=2)
    regions, segments, chroms, published_bins = [], [], [], []
    places = {contig: list(genes) for contig, genes in GENES.items()}
    for chrom, start, end, name in panel_intervals("t2t"):
        if chrom not in GENES:
            places.setdefault(chrom, []).append((start, end, name))
    inside_of = dict(REGION_SEGMENTS)
    for gene, held in CHROMOSOME_SEGMENTS.items():
        exons, first_base = made_exons(gene, "t2t"), made_exons(gene, "t2t")[0][0] - REGION_MARGIN
        def bin_of(base):
            return (base - first_base) // REGION_BIN
        inside_of[gene] = [(bin_of(exons[a - 1][0]), bin_of(exons[b - 1][1] - 1) - bin_of(exons[a - 1][0]) + 1, departure, own, numbered(gene, a, b), junction) for a, b, departure, own, junction in held]
    for gene, held in BESIDE_SEGMENTS.items():
        inside_of[gene] = inside_of.get(gene, []) + held
    for contig, genes in places.items():
        levels, base = [], CHROMOSOME_LEVELS.get(contig, 0.0)
        expected = 1 if contig in ONE_COPY else 2
        basis = dict(copies_expected=expected, depth_share_expected=f"{expected / 2:.3f}", copies_expected_basis="the one X of a man" if expected == 1 else "autosome")
        for start, end, gene in genes:
            n = (end - start) // REGION_BIN
            level = REGION_LEVELS.get(gene, 0.0) + rng.uniform(-0.03, 0.03)
            levels.append(level)
            call = "GAIN" if level > 0.25 else "LOSS" if level < -0.35 else "NEUTRAL"
            mates = [rng.uniform(-0.04, 0.04) for _ in range(2)]
            bins = [level + rng.gauss(0, 0.06) for _ in range(n)]
            inside = 0
            for first, count, departure, own, exons, junction in inside_of.get(gene, ()):
                for i in range(first, first + count):
                    bins[i] += departure
                s, e = start + first * REGION_BIN, start + (first + count) * REGION_BIN
                covers = exons != "none"
                mirror = own.startswith("mirror")
                shown = own.startswith("shown")
                joined = bool(junction) and junction[2] == "both edges"
                reasons = [w for w, on in (("covers no exon", not covers and not joined),
                                          (own, not shown)) if on]
                default = not reasons
                inside += default
                z = departure * count ** 0.5 / 0.06
                row = dict(common, region=gene, chrom=contig, start=s, end=e, n_bins=count,
                           span_bp=e - s, departure_log2=f"{departure:.3f}", z=f"{z:.1f}",
                           region_level_log2=f"{level:.3f}", median_log2=f"{level + departure:.3f}",
                           copy_number=f"{expected * 2 ** departure:.2f}", copies_expected=expected,
                           call="LOSS" if departure < 0 else "GAIN",
                           own_departure_log2=f"{departure if shown else departure / 5:.3f}",
                           own_z=f"{z if shown else z / 5:.1f}",
                           run_mate_departures_log2=";".join(
                               f"{(-departure if mirror and i == 0 else rng.uniform(-0.03, 0.03)):.3f}"
                               for i in range(2)),
                           run_mate_z=";".join(f"{(-z if mirror and i == 0 else rng.uniform(-0.8, 0.8)):.1f}"
                                               for i in range(2)),
                           own_depth_reading=own, covered_share="0.000" if departure < -2 else "1.000",
                           covered_share_lowest_run_mate="1.000", no_reads=NO_READS if departure < -2 else "none", scan_start=s, scan_end=e,
                           fitted_start=s, fitted_end=e, levels_in_fitted_interval=1,
                           transcript_gene=gene, transcript=f"TX_{gene}.1",
                           transcript_basis="longest transcript of the annotation, no reference transcript is named",
                           exons=exons,
                           exon_support=("covers an exon; an edge within 2,000 bp of an exon boundary"
                                         if covers else "covers no exon"),
                           edge_start_to_exon_bp=rng.randint(0, 400) if covers else "not applicable",
                           edge_end_to_exon_bp=rng.randint(0, 400) if covers else "not applicable",
                           junction_match="none", junctions="none", junction_types="none",
                           junction_edges="none", junction_distances_bp="none",
                           junction_reads="none", junction_molecules="none",
                           junction_callers="none", known_place="none", default_view="yes" if default else "no",
                           outside_default_view_because="; ".join(reasons) or "none",
                           note="intragenic; confirm against the alignment")
                if junction:
                    sv, kind, edge, distance, reads, molecules, callers = junction
                    row.update(junction_match="a junction at both edges" if edge.startswith("both") else "a junction at one edge", junctions=sv,
                               junction_types=kind, junction_edges=edge,
                               junction_distances_bp=distance, junction_reads=reads,
                               junction_molecules=molecules, junction_callers=callers,
                               known_place=MADE_INHERITED if gene == "GENE13" else "none")
                segments.append(row)
            bins = [value + base for value in bins]
            for i, value in enumerate(bins):
                mate_values = [2 ** (rng.gauss(m, 0.05)) for m in mates]
                middle = sum(mate_values) / 2
                published_bins.append(dict(
                    region=gene, chrom=contig, start=start + i * REGION_BIN, end=start + (i + 1) * REGION_BIN,
                    depth=f"{80 * 2 ** value:.2f}", covered="yes" if value > -2 else "no", depth_over_autosomal_median=f"{2 ** value:.4f}",
                    log2_own=f"{value:.4f}", reference_value=f"{middle:.4f}", reference_used="yes",
                    log2_reference_adjusted=f"{value - math.log2(middle):.4f}", run_mate_1=f"{mate_values[0]:.4f}",
                    run_mate_2=f"{mate_values[1]:.4f}", reference_kind="run-mates", reference_n=2))
            depth = 80 * 2 ** (level + base) * expected / 2
            regions.append(dict(
                common, region=gene, chrom=contig, start=start, end=end, n_bins=n,
                median_log2=f"{level + 0.01:.3f}", log2_vs_panel=f"{level + base:.3f}",
                chrom_baseline=f"{base:.3f}", ratio=f"{2 ** level:.3f}",
                copy_number=f"{expected * 2 ** level:.2f}", call=call, n_reference_samples=2, **basis,
                median_depth=f"{depth:.1f}", depth_over_autosomal_median=f"{depth / 80:.3f}",
                covered_share="1.000",
                run_mate_depths_over_autosomal_median=";".join(f"{2 ** m:.3f}" for m in mates),
                run_mate_covered_shares="1.000;1.000", run_mate_calls="NEUTRAL;NEUTRAL",
                run_mate_median_log2=";".join(f"{m:.3f}" for m in mates),
                run_mate_copy_numbers=";".join(f"{2 * 2 ** m:.2f}" for m in mates),
                run_spread_log2=f"{max(mates + [level]) - min(mates + [level]):.3f}",
                same_reading_in_run="yes" if call == "NEUTRAL" else "no",
                candidate_artefact_in_run="no", default_view_segments=inside))

            # The picture of the region: the depth of its bins against its
            # level, the bins of a segment in the colour of its call.
            fig, ax = plt.subplots(figsize=(5.0, 1.9), dpi=72)
            at = [(start + (i + 0.5) * REGION_BIN) / 1000 for i in range(n)]
            ax.axhline(level + base, color="#8a8f98", linewidth=1)
            ink = ["#30343b"] * n
            for first, count, departure, *_ in inside_of.get(gene, ()):
                for i in range(first, first + count):
                    ink[i] = REGION_STATE["LOSS" if departure < 0 else "GAIN"]
            ax.scatter(at, bins, s=22, c=ink, linewidths=0)
            ax.set_ylim(-1.3, 1.0)
            ax.set_xlabel(f"{contig}, position (kb)", fontsize=8)
            ax.set_ylabel("depth, log2", fontsize=8)
            ax.set_title(f"{gene}: made-up depth of each bin (constructed example)",
                         fontsize=8, loc="left")
            ax.tick_params(labelsize=7)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            fig.tight_layout()
            fig.savefig(plots / f"{CASE}.{gene}.png", facecolor="white",
                        metadata={"Software": None})
            plt.close(fig)
        middle = sorted(levels)[len(levels) // 2] + base
        chroms.append(dict(common, chrom=contig, n_regions=len(genes),
                           median_log2=f"{middle:.3f}", copy_number=f"{expected * 2 ** middle:.2f}",
                           call="LOSS" if base else "NEUTRAL", used_as_baseline="no" if base or expected == 1 else "yes", **basis))

    # The two deletions and duplications of the junction table that lie in
    # one region, with the depth between their ends.
    support = []
    for sv, kind, strands, contig, start, end, gene, reads, ratio in (
            ("ID_104_1", "DEL", "+-", "ctgA", 45000, 52000, "GENE3", 12, 0.66),
            ("ID_107_1", "DUP", "-+", "ctgC", 30000, 33000, "GENE8", 6, 1.34)):
        support.append(dict(
            common, sv_id=sv, sv_type=kind, strands=strands, chrom=contig, start=start,
            end=end, span_bp=end - start, region=gene, support_reads=reads,
            support_molecules=reads - 1, callers="Sniffles,CuteSV",
            structural_default_view="not assessed", bins_inside=(end - start) // REGION_BIN,
            bins_beside=2, covered_share_inside="1.000",
            depth_inside_over_beside=f"{ratio:.3f}",
            log2_depth_inside_over_beside=f"{math.log2(ratio):.3f}",
            run_mate_depth_inside_over_beside="1.012;0.987", segments_at_both_edges="none",
            segment_calls="none", segment_departures_log2="none"))

    name = out / CASE
    raw = work / "reads" / f"{CASE}.gene_cnv.before_copy_state.tsv"
    write_table(raw, REGION_COLUMNS, regions, notes=(made,))
    write_table(Path(f"{name}.gene_cnv_segments.tsv"), REGION_SEGMENT_COLUMNS, segments, notes=(made,))
    write_table(Path(f"{name}.sv_depth_support.tsv"), DEPTH_SUPPORT_COLUMNS, support, notes=(made,))
    write_table(Path(f"{name}.chrom_cnv.tsv"), CHROMOSOME_COLUMNS, chroms, notes=(made,))
    with gzip.GzipFile(f"{name}.gene_cnv_bins.tsv.gz", "wb", mtime=0) as fh:
        fh.write((f"# {made}\n" + "\t".join(BIN_COLUMNS) + "\n" + "".join(
            "\t".join(str(r[c]) for c in BIN_COLUMNS) + "\n" for r in published_bins)).encode())

    # The copy state of the selected hypothesis in the table of regions, by
    # the script of the pipeline and with its options (conf/modules.config).
    panel = work / "rules"
    panel.mkdir()
    (panel / f"{PANEL}_copy_number_intervals.bed").write_text("".join(
        f"{chrom}\t{start}\t{end}\t{gene}\n" for chrom, start, end, gene in panel_intervals("hg38")))
    make_references(work)
    cn = Path("published") / "hg38" / "calls" / "copy_number" / CASE / CASE
    assets = REPO / "assets"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    run([python, str(REPO / "bin" / "copy_state.py"), "--sample", CASE,
         "--table", str(raw.relative_to(work)),
         "--state-files", f"{cn}.cn_selected.tsv", f"{cn}.cn_selected.segments.tsv",
         f"{cn}.cn_selected.karyotype.json", f"{cn}.cn_bins.tsv",
         "--columns", str(assets / "copy_state_columns.tsv"),
         "--rules", str(assets / "copy_number_rules.tsv"),
         "--sex-complement", str(assets / "karyotype_sex_complement.tsv"),
         "--intervals", f"rules/{PANEL}_copy_number_intervals.bed",
         "--parts", "state,mean_copies", "--label-column", "region",
         "--measured-log2-column", "log2_vs_panel",
         "--measured-expected-column", "copies_expected",
         "--out", str(Path(f"{name}.gene_cnv.tsv").relative_to(work))], cwd=work, env=env)
    raw.unlink()
    return len(regions), len(list(plots.iterdir()))


def make_references(work):
    """What the drawings read of the two references, in rules/: the intervals of
    the made-up panel on the first one, its bands (those of T2T-CHM13, and two
    bands and a centromere for each made-up contig), and the exons of the
    made-up genes on both, in the layout of bin/derive_transcript_exons.py."""
    rules = work / "rules"
    (rules / f"{PANEL}_t2t_intervals.bed").write_text("".join(
        f"{chrom}\t{start}\t{end}\t{gene}\n" for chrom, start, end, gene in panel_intervals("t2t")))
    lines = (REPO / "assets" / "chm13v2.0_cytobands_allchrs.bed").read_text().rstrip("\n").splitlines()
    for contig, length in CONTIGS:
        half = length // 2
        edges = [(0, half // 2, "p2", "gneg"), (half // 2, half - 1000, "p1", "gpos50"), (half - 1000, half, "p1", "acen"),
                 (half, half + 1000, "q1", "acen"), (half + 1000, half + half // 2, "q1", "gneg"), (half + half // 2, length, "q2", "gpos75")]
        lines += [f"{contig}\t{a}\t{b}\t{name}\t{stain}" for a, b, name, stain in edges]
    (rules / f"{PANEL}_t2t_cytobands.bed").write_text("\n".join(lines) + "\n")
    columns = "chrom start end strand gene transcript basis exons exon_starts exon_ends coding_start coding_end".split()
    for reference in ("t2t", "hg38"):
        rows = []
        for gene, exons in ([(g, e) for g, e in CONTIG_EXONS.items()] if reference == "t2t" else []) \
                + [(g, made_exons(g, reference)) for g in CHROMOSOME_GENES]:
            if gene in CHROMOSOME_GENES:
                chrom, _s, strand, _n, _size, _gap, coding = CHROMOSOME_GENES[gene]
            else:
                chrom, strand, coding = next(c for c, held in GENES.items() if any(g == gene for *_x, g in held)), "+", (1, len(exons))
            ordered = exons if strand == "+" else exons[::-1]
            inner = [ordered[n - 1] for n in coding]
            low, high = min(a for a, _ in inner), max(b for _, b in inner)
            if gene in CHROMOSOME_GENES:
                low, high = low + 60, high - 60
            rows.append(dict(chrom=chrom, start=exons[0][0], end=exons[-1][1], strand=strand, gene=gene, transcript=f"TX_{gene}.1",
                             basis="made-up transcript", exons=len(exons), exon_starts=",".join(str(a) for a, _ in ordered),
                             exon_ends=",".join(str(b) for _, b in ordered), coding_start=low, coding_end=high))
        write_table(rules / f"{PANEL}_transcript_exons_{reference}.tsv", columns, rows,
                    notes=("constructed example: every exon of this table is made up",))
        if reference == "t2t":    # the place of every gene of the panel, one without a transcript by its interval
            placed = {r["gene"]: (r["chrom"], r["start"], r["end"]) for r in rows}
            (rules / INTERVAL_FILES["gene_model_t2t"]).write_text("".join(
                "\t".join(str(c) for c in (*placed.get(gene, (chrom, start, end)), gene)) + "\n"
                for chrom, start, end, gene in panel_intervals("t2t")))
    (rules / LESION_FILES["lesion_targets"]).write_text("# made up for the constructed example\n" + "".join("\t".join(row) + "\n" for row in MADE_LESIONS))
    (rules / PARTLY_FILES["partly_covered_genes"]).write_text("# made up for the constructed example\n" + "".join("\t".join(row) + "\n" for row in MADE_PARTLY))


# The small variants. The rows are made up in the columns the steps of the
# small-variant path write before its last step; the last step itself
# (bin/small_variant_facts.py) then writes the published tables from them,
# as in a run, so that the example has the columns of the column table
# (assets/small_variant_columns.tsv) in its order. The groups of that table
# are spelled out here: the fields of each caller, and the columns of the
# sources joined by exact allele.
VARIANT_CALLERS = (("clair3", "Clair3"), ("clairs_to", "ClairS-TO"), ("deepsomatic", "DeepSomatic"))
VARIANT_GROUPS = {
    "{caller}_{field}": [f"{key}_{field}" for key, _name in VARIANT_CALLERS
                         for field in "FILTER QUAL GT DP ALT AF".split()],
    "{source}_{field}": """gnomadg_FILTER gnomadg_AC gnomadg_AN gnomadg_AF gnomadg_grpmax
gnomadg_AF_grpmax gnomadg_AC_sas gnomadg_AN_sas gnomadg_AF_sas gnomadg_AF_afr
gnomadg_AF_amr gnomadg_AF_asj gnomadg_AF_eas gnomadg_AF_fin gnomadg_AF_mid
gnomadg_AF_nfe gnomadg_AF_ami gnomadg_AF_remaining gnomadg_COVERED
gnomadg_highest_population_AF gnomadg_highest_population gnomade_FILTER
gnomade_AC gnomade_AN gnomade_AF gnomade_grpmax gnomade_AF_grpmax
gnomade_AC_sas gnomade_AN_sas gnomade_AF_sas gnomade_AF_afr gnomade_AF_amr
gnomade_AF_asj gnomade_AF_eas gnomade_AF_fin gnomade_AF_mid gnomade_AF_nfe
gnomade_AF_remaining gnomade_COVERED gnomade_highest_population_AF
gnomade_highest_population clinvar_ID clinvar_ALLELEID clinvar_CLNSIG
clinvar_CLNREVSTAT clinvar_CLNDN clinvar_ONC clinvar_ONCREVSTAT clinvar_ONCDN
clinvar_SCI clinvar_SCIREVSTAT clinvar_SCIDN""".split(),
}
# Made-up variants on the made-up genome of the copy number part: gene,
# place, alleles, consequence, impact, protein and coding change, measured
# allele fraction, depth, callers that give their own PASS (the first of
# them calls the row even when none does), the highest population frequency
# (None: not listed), the class of the oncogenicity score. The fractions
# are those a variant would read at the made-up purity: on the chromosome
# gained, in the part lost, in the part of one parent and where nothing is
# changed. These are the rows no rule of the filter names: Filter PASS.
VARIANTS = (
    ("GENE1", "chr1", 20_310_000, "C", "T", "missense_variant", "MODERATE", "p.(Ala10Val)", "c.29C>T",
     0.47, 60, 3, 0.0002, "VUS"),
    ("GENE2", "chr8", 40_310_000, "G", "A", "stop_gained", "HIGH", "p.(Trp25Ter)", "c.75G>A",
     0.26, 81, 3, None, "Oncogenic"),
    ("GENE2", "chr8", 40_350_000, "A", "G", "synonymous_variant", "LOW", "p.(Leu61=)", "c.183A>G",
     0.63, 79, 2, 0.004, "VUS"),
    ("GENE3", "chr5", 90_310_000, "T", "C", "missense_variant", "MODERATE", "p.(Ile40Thr)", "c.119T>C",
     0.77, 39, 3, 0.00003, "Likely Oncogenic"),
    ("GENE3", "chr5", 90_380_000, "TG", "T", "frameshift_variant", "HIGH", "p.(Gly88AlafsTer4)", "c.262del",
     0.08, 38, 1, None, "VUS"),
    ("GENE4", "chr3", 30_310_000, "G", "T", "missense_variant", "MODERATE", "p.(Gly12Val)", "c.35G>T",
     0.52, 58, 2, 0.0, "VUS"),
    ("GENE5", "chr5", 20_310_000, "C", "G", "missense_variant", "MODERATE", "p.(Pro33Arg)", "c.98C>G",
     0.12, 58, 1, None, "VUS"),
    ("GENE6", "chr2", 50_310_000, "A", "T", "splice_donor_variant", "HIGH", "p.?", "c.210+2A>T",
     0.03, 66, 0, None, "VUS"),
    ("GENE7", "chr9", 10_310_000, "G", "C", "missense_variant", "MODERATE", "p.(Arg50Pro)", "c.149G>C",
     0.85, 60, 3, 0.0031, "VUS"),
    ("GENE9", "chr4", 10_000_000, "C", "A", "missense_variant", "MODERATE", "p.(Ser7Tyr)", "c.20C>A",
     0.5, 50, 2, 0.0011, "VUS"),
    ("GENE10", "chr6", 33_000_000, "T", "A", "synonymous_variant", "LOW", "p.(Thr19=)", "c.57T>A",
     0.44, 45, 1, 0.0061, "VUS"),
    ("GENE11", "chr7", 5_000_000, "GAAG", "G", "inframe_deletion", "MODERATE", "p.(Lys31del)", "c.91_93del",
     0.21, 43, 2, None, "VUS"),
    # two single-base neighbours on the same molecules, joined into one record
    ("GENE1", "chr1", 20_340_000, "CG", "AT", "missense_variant", "MODERATE", "p.(Arg21Met)", "c.61_62delinsAT",
     0.4, 50, 3, None, "VUS"),
)
# The rows of the table of every variant that a rule of the filter names:
# the same fields, then the label of the rule, which is the Filter of the
# row.
VARIANTS_NOT_PASS = (
    ("GENE2", "chr8", 40_390_000, "C", "T", "missense_variant", "MODERATE", "p.(Ala90Val)", "c.269C>T",
     0.49, 80, 3, 0.31, ".", "COMMON_POLYMORPHISM"),
    ("GENE12", "chr6", 60_000_000, "A", "G", "synonymous_variant", "LOW", "p.(Ser5=)", "c.15A>G",
     1.0, 41, 3, 0.9992, ".", "COMMON_POLYMORPHISM"),
    # two rows labelled common by VEP's highest frequency, whose exact allele is
    # not common (VARIANT_EXACT_ALLELE)
    ("GENE4", "chr3", 30_330_000, "C", "T", "missense_variant", "MODERATE", "p.(Pro31Leu)", "c.92C>T",
     0.47, 58, 3, 0.021, ".", "COMMON_POLYMORPHISM"),
    ("GENE8", "chr4", 40_010_000, "T", "G", "missense_variant", "MODERATE", "p.(Phe9Cys)", "c.26T>G",
     0.52, 46, 2, 0.044, ".", "COMMON_POLYMORPHISM"),
    ("GENE3", "chr5", 90_345_000, "G", "A", "intron_variant", "MODIFIER", ".", "c.200+900G>A",
     0.51, 37, 3, 0.002, ".", "LOW_IMPACT"),
    ("GENE13", "chr2", 15_000_000, "T", "C", "intergenic_variant", "MODIFIER", ".", ".",
     0.07, 44, 1, None, ".", "LOW_IMPACT"),
    ("GENE9", "chr4", 10_050_000, "CT", "C", "intron_variant", "MODIFIER", ".", "c.60-40del",
     0.33, 52, 2, None, ".", "LOW_IMPACT"),
    ("GENE4", "chr3", 30_320_000, "A", "G", "missense_variant", "MODERATE", "p.(Lys20Arg)", "c.59A>G",
     0.02, 55, 1, None, ".", "LOW_DEPTH"),
    ("GENE5", "chr5", 20_330_000, "G", "A", "missense_variant", "MODERATE", "p.(Arg41His)", "c.122G>A",
     0.3, 60, 3, None, ".", "BLACKLIST"),
    ("GENE7", "chr9", 10_330_000, "C", "T", "missense_variant", "MODERATE", "p.(Pro60Leu)", "c.179C>T",
     0.48, 61, 3, 0.004, ".", "CLINVAR_BENIGN"),
    # the two components of the joined record
    ("GENE1", "chr1", 20_340_000, "C", "A", "missense_variant", "MODERATE", "p.(Arg21Ser)", "c.61C>A",
     0.4, 50, 3, None, ".", "MNV_COMPONENT"),
    ("GENE1", "chr1", 20_340_001, "G", "T", "missense_variant", "MODERATE", "p.(Arg21Leu)", "c.62G>T",
     0.4, 50, 3, None, ".", "MNV_COMPONENT"),
)
# The frequency of the exact allele where it is not the one VEP gives, by
# chromosome and position; None: no record of the exact allele.
VARIANT_EXACT_ALLELE = {("chr3", 30_330_000): 0.0004, ("chr4", 40_010_000): None}
# Gene, place and reference base of the row with two transcripts, the one of
# its consequence and the one of its descriptions: numbers no transcript has.
VARIANT_TWO_TRANSCRIPTS = (("GENE5", 20_310_000, "C"), "NM_000000001.1", "NM_000000002.1")
VARIANT_CLASSES = {"missense_variant": "nonsynonymous", "stop_gained": "nonsynonymous",
                   "frameshift_variant": "nonsynonymous", "inframe_deletion": "nonsynonymous",
                   "splice_donor_variant": "splice", "synonymous_variant": "synonymous"}
# What the last step is told of the made-up panel: the genes of its
# regions, a prefix of gene names that marks an excluded locus, and one
# region of the made-up genome that has a copy elsewhere in it.
VARIANT_PANEL_GENES = ("GENE1", "GENE2", "GENE3", "GENE4", "GENE5", "GENE6", "GENE7")
VARIANT_EXCLUDED_PREFIX = "GENE10"
# The made-up exons: the consequences that get none, and how many bases one
# has on each side of its variant.
VARIANT_NO_EXON = ("intron_variant", "intergenic_variant")
VARIANT_EXON_HALF = 30
VARIANT_DUPLICATED_REGION = ("chr7", 4_990_000, 5_020_000, "chr7", 9_000_000, 9_030_000, "0.981")


def variant_header(columns, table):
    """The columns of a small-variant table before the last step of the
    path, in the order of the column table, its groups spelled out."""
    facts = set(columns.written_by("facts"))
    header = []
    for name in columns.order(table):
        if name in facts:
            continue
        if "{" in name and name not in VARIANT_GROUPS:
            raise SystemExit(f"make_report_example: the column table has the group {name}; "
                             f"VARIANT_GROUPS does not spell it out")
        header.extend(VARIANT_GROUPS.get(name, [name]))
    return header


def variant_cells(number, fields, label):
    """The made-up cells of one variant, by column name."""
    (gene, chrom, pos, ref, alt, consequence, impact, protein, coding, fraction, depth,
     passing, population, oncogenic) = fields
    alt_reads = round(fraction * depth)
    called = VARIANT_CALLERS[:max(passing, 1)]
    names = ",".join(name for _key, name in called)
    transcript = f"MADEUP_{number:04d}.1"
    described = "." if coding == "." else f"{transcript}:{coding}"
    protein_described = "." if protein == "." else f"MADEUP_PROTEIN_{number:04d}.1:{protein}"
    genomic = made_up_description(chrom, f"{pos}{ref}>{alt}")
    exact = VARIANT_EXACT_ALLELE.get((chrom, pos), population)
    cells = dict(
        Sample=CASE, Chr=chrom, Start=pos, End=pos + len(ref) - 1, Ref=ref, Alt=alt, Gene=gene,
        Consequence=consequence, HGVSc=described, HGVSp=protein_described, IMPACT=impact,
        VariantCaller_Count=len(called), Callers=names, REF_COUNT=depth - alt_reads,
        ALT_COUNT=alt_reads, VAF_pct=f"{fraction * 100:g}",
        Caller_Verdicts=",".join(f"{name}={'PASS' if at < passing else 'LowQual'}"
                                 for at, (_key, name) in enumerate(called)),
        Max_AF="." if population is None else f"{population:g}",
        MANE_SELECT=transcript, Canonical="YES", HGVSg=genomic,
        CAVA_CSN="." if coding == "." else f"{coding}_{protein}", CAVA_HGVSc=coding, CAVA_HGVSp=protein,
        CAVA_Transcript=transcript, CAVA_SO=consequence,
        CAVA_HGVSp_Match="NA" if protein == "." else "MATCH",
        Variant_Class=VARIANT_CLASSES.get(consequence, "other"), Filter=label,
        Callers_With_Record=names, Counts_From=called[0][1], Alt_Reads_Spread=0,
        Feature=transcript, BIOTYPE="protein_coding", EXON=f"{1 + number % 4}/5",
        Max_AF_Populations="." if population is None else "madeup_POPULATION",
        max_population_frequency="." if exact is None else f"{exact:g}",
        population_status=("absent from the made-up population table" if exact is None
                           else "listed in the made-up population table"))
    # Every transcript of the variant, as the pipeline lists them
    # (all_transcripts of bin/merge_variant_annotations.py): the reported
    # one with its flags, then up to two made-up others.
    listed = ["|".join((transcript, "protein_coding", consequence,
                        "" if coding == "." else described,
                        "" if protein == "." else protein_described,
                        f"REPORTED+MANE:{transcript}+CANONICAL+PICK"))]
    for extra in range(number % 3):
        listed.append("|".join((f"MADEUP_{number:04d}_{extra + 2}.1",
                                ("protein_coding", "retained_intron")[extra],
                                ("intron_variant", "non_coding_transcript_exon_variant")[extra],
                                "", "", "")))
    cells["VEP_Transcripts"] = ";".join(listed)
    for at, (key, _name) in enumerate(called):
        cells.update({f"{key}_FILTER": "PASS" if at < passing else "LowQual",
                      f"{key}_QUAL": f"{20 + 3 * number + at}", f"{key}_GT": "0/1",
                      f"{key}_DP": depth, f"{key}_ALT": alt_reads, f"{key}_AF": f"{fraction:g}"})
    if label == "PASS":
        # The names and the points stand on the rows of the clinical table.
        cells.update(
            VV_HGVSc=described, VV_HGVSp=protein_described, VV_HGVSg=genomic, VV_Transcript=transcript,
            VV_Valid="True", VV_Version="made up", VVTA_Version="made up", VV_Cached="False",
            VV_Exon=str(1 + number % 4),
            OncoVI_Score={"Oncogenic": 11, "Likely Oncogenic": 7}.get(oncogenic, 1),
            OncoVI_Classification=oncogenic, OncoVI_Criteria="made up")
    return cells


def make_variants(work, python):
    """The small variants of the case. The rows are made up in the columns
    of the steps of the path: the rows no rule names, the rows a rule
    names, a record joined from two neighbours with its two components,
    and the two kinds of row the path adds to the clinical table (a row
    for a listed allele at a locus that has a copy in the reference, and a
    row for a call of the tandem-duplication caller). The last step of the
    path (small_variant_facts.py) then writes the tables a run publishes:
    the clinical table, every row with its Filter (compressed, as the
    pipeline writes it), and the count of rows under each Filter value; and
    small_variant_exons.py the rows of them that the report carries. A
    cell without a value is '.', as the pipeline writes it. Returns the
    number of rows of the clinical table and the number of all rows."""
    from small_variant_assets import Columns, Rules
    assets = REPO / "assets"
    columns = Columns(assets / "small_variant_columns.tsv")
    rules = Rules(assets / "small_variant_rules.tsv")
    missing = rules.value("missing", "value")
    not_assessed = rules.values("missing", "prefix")[0]
    header_all = variant_header(columns, "all_rows")
    header_clinical = variant_header(columns, "clinical")
    made = ("constructed example: every row of this table is made up; no patient "
            "and no run is behind it")
    notes = (made, "a cell without a value is written as '.'; no cell is empty")

    every = [fields + ("PASS",) for fields in VARIANTS] + list(VARIANTS_NOT_PASS)
    rows = []
    for number, fields in enumerate(every, 1):
        cells = variant_cells(number, fields[:-1], fields[-1])
        unknown = sorted(set(cells) - set(header_clinical))
        if unknown:
            raise SystemExit(f"make_report_example: the column table has no column {', '.join(unknown)}")
        rows.append(cells)

    def of(gene, start, ref):
        return next(r for r in rows if (r["Gene"], r["Start"], r["Ref"]) == (gene, start, ref))

    # What the steps note on single rows: the joined record and its
    # components, the blacklist hit, the benign classification.
    joined = of("GENE1", 20_340_000, "CG")
    parts = [of("GENE1", 20_340_000, "C"), of("GENE1", 20_340_001, "G")]
    reads = joined["ALT_COUNT"]
    joined["MNV_Note"] = (f"{rules.value('mnv', 'joined_note_prefix')} "
                          f"{','.join(str(p['Start']) for p in parts)} (READS({reads} of {reads}))")
    for part in parts:
        part["MNV_Note"] = (f"{rules.value('mnv', 'component_note_prefix')} "
                            f"{joined['Chr']}:{joined['Start']}:{joined['Ref']}:{joined['Alt']}")
    hit = of("GENE5", 20_330_000, "G")
    hit.update(Blacklist_Reason="GENE5|MADEUP_REASON|made-up evidence of a made-up blacklist row",
               Blacklist_Date="made-up date", Blacklist_Assay="made-up assay")
    benign = of("GENE7", 10_330_000, "C")
    benign.update(ClinVar="Benign", clinvar_CLNSIG="Benign", clinvar_CLNREVSTAT="made up")
    # What CAVA says of two rows: a protein change that is not the one of
    # VEP, and a second description at the other end of a repeat.
    differs = of("GENE4", 30_310_000, "G")
    differs.update(CAVA_HGVSp="p.(Gly12Cys)", CAVA_CSN="c.35G>T_p.(Gly12Cys)", CAVA_HGVSp_Match="DIFFER")
    repeat = of("GENE3", 90_380_000, "TG")
    repeat.update(CAVA_AltAnn="c.263del_p.(Gly88AlafsTer4)")
    # A row whose consequence is of one transcript and whose descriptions
    # are of another, where the change lies in an intron.
    two = of(*VARIANT_TWO_TRANSCRIPTS[0])
    own, other = VARIANT_TWO_TRANSCRIPTS[1:]
    two.update(MANE_SELECT=own, Feature=own, HGVSc=f"{own}:{two['CAVA_HGVSc']}",
               VEP_Transcripts=two["VEP_Transcripts"].replace(two["MANE_SELECT"], own),
               VV_HGVSc=f"{other}:c.98-410C>G", VV_HGVSp=".", VV_Transcript=other,
               CAVA_HGVSc=f"{other}:c.98-410C>G", CAVA_HGVSp=".", CAVA_CSN=f"{other}:c.98-410C>G",
               CAVA_Transcript=other, CAVA_SO="intron_variant", CAVA_HGVSp_Match="NA")
    # A frequency whose record in the population files fails their own
    # filter, and one of those files that VEP does not hold.
    failed = of("GENE1", 20_310_000, "C")
    failed.update(Max_AF_Populations="gnomADg_SAS", gnomadg_FILTER="AC0",
                  gnomadg_highest_population_AF=failed["max_population_frequency"])
    alone = of("GENE9", 10_000_000, "C")
    alone.update(Max_AF=".", Max_AF_Populations=".")

    # The two kinds of row the path adds to the clinical table. Each says
    # in the columns of the annotation why they hold nothing.
    def added(why, steps, **cells):
        earlier = set()
        for step in steps:
            earlier.update(columns.written_by(step, "clinical"))
        row = {name: f"{not_assessed}: {why}" if name in earlier else missing for name in header_clinical}
        unknown = sorted(set(cells) - set(header_clinical))
        if unknown:
            raise SystemExit(f"make_report_example: the column table has no column {', '.join(unknown)}")
        row.update(cells)
        return row

    rescue_gene, copy_place = "GENE6", "chr2:70310000"
    rescue = added(
        rules.value("paralogue_rescue", "not_annotated"), ("annotation",),
        Sample=CASE, Chr="chr2", Start=50_320_000, End=50_320_000, Ref="G", Alt="A", Gene=rescue_gene,
        Consequence="missense_variant", HGVSp="p.(Ser34Phe)", IMPACT="MODERATE",
        VariantCaller_Count=rules.value("paralogue_rescue", "caller_count"),
        Callers=rules.value("paralogue_rescue", "callers_template").format(gene=rescue_gene),
        REF_COUNT=57, ALT_COUNT=5, VAF_pct="8.06",
        Caller_Verdicts=rules.value("paralogue_rescue", "verdict_word"),
        Variant_Class="nonsynonymous", Filter=rules.value("paralogue_rescue", "filter_word"),
        VV_HGVSg=made_up_description("chr2", "50320000G>A"), VV_Valid="True", VV_Version="made up",
        VVTA_Version="made up",
        VV_Cached="False", OncoVI_Score=1, OncoVI_Classification="VUS", OncoVI_Criteria="made up",
        Rescue_Note=rules.value("paralogue_rescue", "note_rescued").format(
            gene=rescue_gene, alt_locus=2, depth_locus=30, alt_copy=3, depth_copy=32,
            copy_chrom=copy_place.split(":")[0], copy_pos=copy_place.split(":")[1], alt=5, depth=62))
    length, support, spanning = 36, 16, 40
    duplication = added(
        rules.value("duplication_rows", "not_annotated"), ("annotation", "filter", "rescue", "OncoVI"),
        Sample=CASE, Chr="chr8", Start=40_320_000, End=40_320_000 + length,
        Ref=rules.value("duplication_rows", "ref_word"), Alt=rules.value("duplication_rows", "alt_word"),
        Gene="GENE2", Consequence=rules.value("duplication_rows", "consequence_in_frame"),
        IMPACT=rules.value("duplication_rows", "impact"), VariantCaller_Count=1,
        Callers="made_up_tandem_caller", Caller_Verdicts="made up",
        REF_COUNT=spanning - support, ALT_COUNT=support, VAF_pct=f"{support / spanning * 100:g}",
        Filter=rules.value("duplication_rows", "filter_template").format(label="GENE2_ITD"),
        HGVS_ITD=f"chr8:g.{40_320_001}_{40_320_000 + length}dup",
        Confirmed_by_duplication_caller="made_up_tandem_caller",
        VV_HGVSg=made_up_description("chr8", f"{40_320_001}_{40_320_000 + length}dup"), VV_Valid="True",
        VV_Version="made up", VVTA_Version="made up", VV_Cached="False")

    def number_of(chrom):
        return int(chrom[3:])

    ordered = sorted(rows, key=lambda r: (number_of(r["Chr"]), r["Start"], len(r["Ref"])))
    passing = lambda r: str(r["Filter"]).startswith(rules.label("pass"))    # noqa: E731
    clinical = [r for r in ordered if passing(r)] + [rescue, duplication]
    scratch = work / "reads" / "variants"
    scratch.mkdir(parents=True)
    write_table(scratch / "all_rows.tsv", header_all,
                [{name: r.get(name, missing) for name in header_all} for r in ordered], notes=notes)
    write_table(scratch / "clinical.tsv", header_clinical,
                [{name: r.get(name, missing) for name in header_clinical} for r in clinical], notes=notes)

    # What the last step is told of the panel and of the reference.
    (scratch / "panel.bed").write_text("".join(
        f"chr{1 + at}\t{1000 * at}\t{1000 * at + 500}\t{gene}\n" for at, gene in enumerate(VARIANT_PANEL_GENES)))
    (scratch / "aliases.tsv").write_text("alias\tsymbol\tnote\nMADEUP_OLD_NAME\tGENE1\tmade up\n")
    (scratch / "excluded.tsv").write_text(f"prefix\treason\n{VARIANT_EXCLUDED_PREFIX}\tmade up\n")
    genes = scratch / "made_up_germline_genes.tsv"
    write_table(genes, GERMLINE_GENE_COLUMNS,
                [dict(zip(GERMLINE_GENE_COLUMNS, row)) for row in GERMLINE_GENES])
    region_names = ["bin", "chrom", "chromStart", "chromEnd", "name", "otherChrom", "otherStart",
                    "otherEnd", "fracMatch"]
    (scratch / "regions.sql").write_text(
        "CREATE TABLE `madeUpRegions` (\n" + "".join(f"  `{name}` int NOT NULL,\n" for name in region_names)
        + "  KEY `chrom` (`chrom`(8),`bin`)\n) ENGINE=MyISAM;\n")
    chrom, start, end, other, other_start, other_end, identity = VARIANT_DUPLICATED_REGION
    with open(scratch / "regions.txt.gz", "wb") as raw:
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as fh:
            fh.write(("\t".join(map(str, (1, chrom, start, end, "made_up_region", other, other_start,
                                          other_end, identity))) + "\n").encode())
    (scratch / "VERSION.tsv").write_text("version\tmade-up regions of the made-up genome\n"
                                         "downloaded\tnot downloaded: made up\n")

    out = work / "published" / "hg38" / "calls" / "small_variants" / CASE
    out.mkdir(parents=True)
    name = out / CASE
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    plain = scratch / "every_row.tsv"
    run([python, str(REPO / "bin" / "small_variant_facts.py"),
         "--all-rows", str((scratch / "all_rows.tsv").relative_to(work)),
         "--clinical", str((scratch / "clinical.tsv").relative_to(work)),
         "--panel-bed", str((scratch / "panel.bed").relative_to(work)),
         "--aliases", str((scratch / "aliases.tsv").relative_to(work)),
         "--excluded-loci", str((scratch / "excluded.tsv").relative_to(work)),
         "--gene-list", f"germline_role_gene={genes.relative_to(work)}",
         "--duplicated-regions", str((scratch / "regions.txt.gz").relative_to(work)),
         "--duplicated-regions-schema", str((scratch / "regions.sql").relative_to(work)),
         "--duplicated-regions-version", str((scratch / "VERSION.tsv").relative_to(work)),
         "--rules", str(assets / "small_variant_rules.tsv"),
         "--columns", str(assets / "small_variant_columns.tsv"),
         "--out-all", str(plain.relative_to(work)),
         "--out-clinical", str(Path(f"{name}.small_variants.pass.tsv").relative_to(work)),
         "--out-counts", str(Path(f"{name}.small_variants.filter_counts.tsv").relative_to(work))],
        cwd=work, env=env)
    # Every row, compressed; the same bytes whenever it is made.
    def packed(source, target):
        with open(target, "wb") as raw:
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as fh:
                fh.write(source.read_bytes())

    packed(plain, f"{name}.small_variants.all.tsv.gz")
    # The rows of them the report carries, by made-up exons: one of a few
    # bases around every variant that VEP does not place outside of one.
    places = sorted({(number_of(r["Chr"]), r["Chr"], r["Start"]) for r in rows
                     if r["Consequence"] not in VARIANT_NO_EXON})
    ends, stretches = {}, []
    for _number, chrom, start in places:
        if start - VARIANT_EXON_HALF > ends.get(chrom, 0):
            stretches.append([chrom, start - VARIANT_EXON_HALF - 1, start + VARIANT_EXON_HALF])
        else:
            stretches[-1][2] = start + VARIANT_EXON_HALF
        ends[chrom] = start + VARIANT_EXON_HALF
    write_table(scratch / "exons.tsv", ["chrom", "start", "end"],
                [dict(zip(("chrom", "start", "end"), s)) for s in stretches],
                notes=["annotation: exons made up for this example"])
    chosen = scratch / "chosen_rows.tsv"
    run([python, str(REPO / "bin" / "small_variant_exons.py"),
         "--all-rows", str(Path(f"{name}.small_variants.all.tsv.gz").relative_to(work)),
         "--exons", str((scratch / "exons.tsv").relative_to(work)),
         "--impacts", str(assets / "vep_consequence_impacts.tsv"),
         "--hotspots", str(assets / "small_variant_hotspots.tsv"),
         "--rules", str(assets / "small_variant_rules.tsv"),
         "--out", str(chosen.relative_to(work)),
         "--out-counts", str(Path(f"{name}.small_variants.exon_counts.tsv").relative_to(work))],
        cwd=work, env=env)
    packed(chosen, f"{name}.small_variants.exons.tsv.gz")
    shutil.rmtree(scratch)
    return len(clinical), len(ordered)


# The pages of the small variants. They are drawn for this many rows of the
# clinical table, so that the example holds both a row with a page and a
# row that says it has none; a run draws them up to params.igv_max_events.
# A page holds half of the flanking on each side of its window, as
# params.igv_variant_flanking says in a run, and opens by the rules row of
# these pages.
VARIANT_PAGE_ROWS = 10
VARIANT_PAGE_FLANKING = 400
VARIANT_PAGE_RULES = REPO / "assets" / "small_variant_rules.tsv"
VARIANT_PAGE_RULE = "igv_pages/open_flank_bp"
VARIANT_PAGE_SEED = 20261226
VARIANT_PAGE_REACH = 1500        # made-up bases on each side of a row
VARIANT_PAGE_READS = 12          # made-up reads over a row
VARIANT_PAGE_LINE = 100_000      # bases in a line of the made-up reference


# The regions of the panel that read low in the made-up normals: in how many of three.
LOW_REGIONS = {"ARRAY_REGION": 3, "REGION25": 3, "GENE3": 1}

# The hotspots of the case, on made-up genes of one exon of 100 codons: the
# row of the hotspot table, the codon of the reference and the one the changed
# reads have, the reads that show it and all reads there. Then the same of the
# normals. One of each standing: above the normals with a caller and without
# one, one read alone, as in the normals, no change, an inserted piece, too
# few reads, and a row that names no place.
HOTSPOTS = (("GENE1", 12, "R12", "residue", "CGT", "CAT", 21, 46, 0), ("GENE2", 20, "V20F", "specific_aa", "GTT", "TTT", 6, 50, 0),
            ("GENE3", 30, "G30", "residue", "GGT", "GAT", 1, 48, 0), ("GENE4", 40, "A40", "residue", "GCG", "GTG", 3, 44, 4),
            ("GENE5", 50, "W50", "residue", "TGG", None, 0, 52, 0), ("GENE6", 60, "exon1_indel", "exon_indel_exon1", "CTG", "CTGTCAG", 2, 40, 0),
            ("GENE7", 70, "K70", "residue", "AAA", None, 0, 9, 0), ("GENE9", 0, "any_truncating", "gene_lof", None, None, 0, 0, 0))
HOTSPOT_CONTIG, HOTSPOT_FIRST, HOTSPOT_STEP, HOTSPOT_EXON = "chr1", 21_000_000, 4_000, 300
HOTSPOT_NORMALS, HOTSPOT_NORMAL_READS = 2, 40


def hotspot_start(n):
    """The first base, from 0, of the exon of a made-up gene."""
    return HOTSPOT_FIRST + n * HOTSPOT_STEP


def low_at_cpg(rows):
    """The row of the clinical table that is made an error of the assay: G to A, of the lowest share."""
    of = [r for r in rows if (r["Ref"], r["Alt"]) == ("G", "A")]
    return min(of, key=lambda r: int(r["ALT_COUNT"]) / (int(r["ALT_COUNT"]) + int(r["REF_COUNT"])))


def make_read_facts(work, folder, fasta, texts, rows, tools, python, env):
    """The reads on each strand and at every hotspot, by the scripts the pipeline runs for
    them (bin/variant_strands.py, bin/hotspot_reads.py), from reads made up here for
    the counts of the clinical table and of HOTSPOTS; and the pages of the hotspots."""
    rng = random.Random(VARIANT_PAGE_SEED + 1)
    error = low_at_cpg(rows)

    def write(name, wanted):
        """A sorted alignment of reads: (contig, first base from 0, bases replaced, their replacement, changed, all, strands)."""
        sam, count = folder / f"{name}.sam", 0
        with open(sam, "w") as out:
            out.write("@HD\tVN:1.6\tSO:unsorted\n" + "".join(f"@SQ\tSN:{c}\tLN:{len(t)}\n" for c, t in texts.items()))
            for contig, at, ref, alt, changed, every, one_strand in wanted:
                for index in range(every):
                    left, right = rng.randint(320, 480), rng.randint(320, 480)
                    text, first = texts[contig], at - left
                    before, after = text[first:at], text[at + len(ref):at + len(ref) + right]
                    if index >= changed:
                        read, cigar = before + ref + after, f"{left + len(ref) + right}M"
                    else:
                        shared, gone, more = min(len(ref), len(alt)), max(0, len(ref) - len(alt)), max(0, len(alt) - len(ref))
                        read = before + alt + after
                        cigar = f"{left + shared}M" + (f"{gone}D" if gone else "") + (f"{more}I" if more else "") + f"{right}M"
                        cigar = f"{left + shared + right}M" if not gone and not more else cigar
                    count += 1
                    flag = 0 if one_strand and index < changed else 16 * (index % 2)
                    out.write(f"{name}_{count:05d}\t{flag}\t{contig}\t{first + 1}\t60\t{cigar}\t*\t0\t0\t{read}\t{'I' * len(read)}\n")
        bam = folder / f"{name}.bam"
        run([str(tools / "samtools"), "sort", "--no-PG", "-o", bam.name, sam.name], cwd=folder)
        run([str(tools / "samtools"), "index", bam.name], cwd=folder)
        return bam

    def of_rows(normal):
        for row in rows:
            if set(row["Ref"] + row["Alt"]) <= set("ACGT"):
                alt, ref = int(row["ALT_COUNT"]), int(row["REF_COUNT"])
                alt, every = (3 * (row is error), HOTSPOT_NORMAL_READS) if normal else (alt, alt + ref)
                yield row["Chr"], int(row["Start"]) - 1, row["Ref"], row["Alt"], alt, every, row is error

    def of_hotspots(normal):
        for n, (_gene, residue, _name, _kind, own, other, changed, every, theirs) in enumerate(HOTSPOTS):
            if own:
                yield (HOTSPOT_CONTIG, hotspot_start(n) + 3 * residue - 3, own, other or own, (theirs + normal - 1) // HOTSPOT_NORMALS if normal else changed,
                       HOTSPOT_NORMAL_READS if normal else every, own == "GCG")
    bam = write("constructed_depth_reads", [*of_rows(0), *of_hotspots(0)])
    normals = folder / "constructed_normals.tsv"
    lines = ["normal\talignment\tbytes"]
    for n in range(1, HOTSPOT_NORMALS + 1):
        one = write(f"constructed_normal_{n}", [*of_rows(n), *of_hotspots(n)])
        lines.append(f"{n}\t{one.name}\t{one.stat().st_size}")
    normals.write_text("\n".join(lines) + "\n")
    (folder / "hotspots.tsv").write_text("Gene\tHotspot\tMatch_Type\tDisease_Context\n" + "".join(
        f"{gene}\t{name}\t{kind}\tMade_up_disease\n" for gene, _r, name, kind, *_more in HOTSPOTS))
    (folder / "transcripts.tsv").write_text("gene\ttranscript\tchrom\tstrand\texon_starts\texon_ends\tcoding_start\tcoding_end\n" + "".join(
        f"{of[0]}\tNM_CONSTRUCTED_{n + 1}\t{HOTSPOT_CONTIG}\t+\t{hotspot_start(n)}\t{hotspot_start(n) + HOTSPOT_EXON}\t{hotspot_start(n)}\t{hotspot_start(n) + HOTSPOT_EXON}\n"
        for n, of in enumerate(HOTSPOTS)))
    first = HOTSPOTS[0]
    at = hotspot_start(0) + 3 * first[1] - 3 + 1
    (folder / "every.tsv").write_text("Chr\tStart\tEnd\tRef\tAlt\tFilter\tCallers\tVariantCaller_Count\n"
                                      f"{HOTSPOT_CONTIG}\t{at + 1}\t{at + 1}\t{first[4][1]}\t{first[5][1]}\tPASS\tClair3,ClairS-TO\t2\n")
    run([str(tools / "bgzip"), "every.tsv"], cwd=folder)
    run([str(tools / "tabix"), "-S", "1", "-s", "1", "-b", "2", "-e", "3", "every.tsv.gz"], cwd=folder)
    calls, assets = work / "published" / "hg38" / "calls" / "small_variants" / CASE, REPO / "assets"
    shared = ["--bam", str(bam), "--reference", str(fasta), "--normals", str(normals), "--read-rules", str(assets / "normal_read_rules.tsv"),
              "--fact-rules", str(assets / "alignment_fact_rules.tsv")]
    run([python, str(REPO / "bin" / "variant_strands.py"), "--table", str(calls / f"{CASE}.small_variants.pass.tsv"), *shared,
         "--output", str(calls / f"{CASE}.variant_strands.tsv")])
    run([python, str(REPO / "bin" / "hotspot_reads.py"), "--hotspots", str(folder / "hotspots.tsv"), "--regions", str(assets / "hotspot_regions.tsv"),
         "--transcripts", str(folder / "transcripts.tsv"), "--variants", str(folder / "every.tsv.gz"), *shared, "--rules", str(assets / "al_evidence_rules.tsv"),
         "--output", str(calls / f"{CASE}.hotspot_reads.tsv"), "--output-changes", str(calls / f"{CASE}.hotspot_changes.tsv")])
    run([python, str(REPO / "bin" / "igv_table_pages.py"), "--sample", CASE, "--table", "hotspot_reads", "--assets", str(work / "assets"),
         "--source", f"hotspot_reads={calls / f'{CASE}.hotspot_reads.tsv'}", "--alignment", f"hotspot_reads={bam},{fasta},{CN_BUILD}",
         "--rules", str(VARIANT_PAGE_RULES), "--open-rule", VARIANT_PAGE_RULE, "--flanking", str(VARIANT_PAGE_FLANKING),
         "--out-dir", str(work / "published" / "igv_pages" / CASE / "hotspots")], env=env)


def make_variant_pages(work, tools, python):
    """The pages of the rows of the clinical table of small variants, by
    the script the pipeline runs for them. The rows lie on the made-up
    genome of the copy number part, where the made-up reads of the
    junctions are not. A reference and reads of their own are made up
    here: a stretch of bases around each row and N elsewhere, and reads
    over each row that carry its change in about the share its counts
    state. Neither is kept. Returns the number of pages."""
    published = work / "published"
    table = published / "hg38" / "calls" / "small_variants" / CASE / f"{CASE}.small_variants.pass.tsv"
    with open(table) as fh:
        lines = [line.rstrip("\n").split("\t") for line in fh if not line.startswith("#")]
    rows = [dict(zip(lines[0], cells)) for cells in lines[1:]]
    rng = random.Random(VARIANT_PAGE_SEED)
    folder = work / "reads" / "variant_pages"
    folder.mkdir(parents=True)
    bases = set("ACGT")

    def number(cell, otherwise):
        return int(cell) if cell.isdigit() else otherwise

    by_contig = {}
    for row in rows:
        by_contig.setdefault(row["Chr"], []).append(row)
    contigs = sorted(by_contig, key=lambda name: (len(name), name))
    lengths = {name: max(int(r["End"]) for r in by_contig[name]) + 2 * VARIANT_PAGE_REACH
               for name in contigs}
    lengths[HOTSPOT_CONTIG] = max(lengths[HOTSPOT_CONTIG], hotspot_start(len(HOTSPOTS)))
    fasta = folder / "constructed_variant_reference.fa"
    sam = folder / "constructed_variant_reads.sam"
    count, texts, error = 0, {}, low_at_cpg(rows)
    more = random.Random(VARIANT_PAGE_SEED + 2)
    with open(fasta, "wb") as ref, open(sam, "w") as out:
        out.write("@HD\tVN:1.6\tSO:unsorted\n")
        for name in contigs:
            out.write(f"@SQ\tSN:{name}\tLN:{lengths[name]}\n")
        for name in contigs:
            sequence = bytearray(b"N") * lengths[name]
            for row in by_contig[name]:
                start, end = int(row["Start"]), int(row["End"])
                for at in range(start - 1 - VARIANT_PAGE_REACH, end + VARIANT_PAGE_REACH):
                    if sequence[at] == ord("N"):
                        sequence[at] = rng.choice(b"ACGT")
                if set(row["Ref"]) <= bases:
                    sequence[start - 1:start - 1 + len(row["Ref"])] = row["Ref"].encode()
                if row is error:
                    sequence[start - 2:start - 1] = b"C"
            for n, (_gene, residue, _name, _kind, own, *_counts) in enumerate(HOTSPOTS if name == HOTSPOT_CONTIG else ()):
                begin = hotspot_start(n)
                for at in range(begin - VARIANT_PAGE_REACH, begin + HOTSPOT_EXON + VARIANT_PAGE_REACH):
                    sequence[at] = more.choice(b"ACGT")
                if own:
                    sequence[begin + 3 * residue - 3:begin + 3 * residue] = own.encode()
            ref.write(f">{name}\n".encode())
            for at in range(0, len(sequence), VARIANT_PAGE_LINE):
                ref.write(bytes(sequence[at:at + VARIANT_PAGE_LINE]) + b"\n")
            text = texts[name] = sequence.decode()
            for row in by_contig[name]:
                start, end = int(row["Start"]), int(row["End"])
                stated = set(row["Ref"]) <= bases and set(row["Alt"]) <= bases
                span = len(row["Ref"]) if stated else 1
                alt, ref_reads = number(row["ALT_COUNT"], 1), number(row["REF_COUNT"], 1)
                changed = max(1, round(VARIANT_PAGE_READS * alt / max(1, alt + ref_reads)))
                for index in range(VARIANT_PAGE_READS):
                    left, right = rng.randint(300, 900), rng.randint(300, 900)
                    first = start - 1 - left                    # 0-based
                    before = text[first:start - 1]
                    if index >= changed:
                        read, cigar = before + text[start - 1:start - 1 + span + right], f"{left + span + right}M"
                    elif not stated:
                        # a stretch written twice: the bases after the row's
                        # position, up to its end
                        again = text[start:end]
                        read = before + text[start - 1:end] + again + text[end:end + right]
                        cigar = f"{left + 1 + len(again)}M{len(again)}I{right}M"
                    else:
                        after = text[start - 1 + span:start - 1 + span + right]
                        read = before + row["Alt"] + after
                        shared = min(len(row["Ref"]), len(row["Alt"]))
                        gone, more = len(row["Ref"]) - shared, len(row["Alt"]) - shared
                        cigar = f"{left + shared}M{gone}D{right}M" if gone else \
                            f"{left + shared}M{more}I{right}M" if more else f"{left + shared + right}M"
                    count += 1
                    out.write(f"constructed_variant_read_{count:05d}\t{rng.choice((0, 16))}\t{name}\t"
                              f"{first + 1}\t60\t{cigar}\t*\t0\t0\t{read}\t{'I' * len(read)}\n")
    # As for the reads of the junctions: relative paths and no program
    # line, so that no path of this machine is in a page.
    bam = folder / "constructed_variant_reads.bam"
    run([str(tools / "samtools"), "faidx", fasta.name], cwd=folder)
    run([str(tools / "samtools"), "sort", "--no-PG", "-o", bam.name, sam.name], cwd=folder)
    run([str(tools / "samtools"), "index", bam.name], cwd=folder)
    out_dir = published / "igv_pages" / CASE / "variants"
    env = dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ.get('PATH', '')}",
               PYTHONDONTWRITEBYTECODE="1")
    run([python, str(REPO / "bin" / "igv_table_pages.py"), "--sample", CASE,
         "--table", "variants_pass", "--assets", str(work / "assets"),
         "--source", f"variants_pass={table}",
         "--alignment", f"variants_pass={bam},{fasta},{CN_BUILD}",
         "--rules", str(VARIANT_PAGE_RULES), "--open-rule", VARIANT_PAGE_RULE,
         "--flanking", str(VARIANT_PAGE_FLANKING), "--max-rows", str(VARIANT_PAGE_ROWS),
         "--out-dir", str(out_dir)], env=env)
    make_read_facts(work, folder, fasta, texts, rows, tools, python, env)
    shutil.rmtree(folder)
    return len(list(out_dir.glob("*.html")))


def made_up_description(chrom, change):
    """A genomic description in the form VariantValidator writes, on a
    made-up accession of the made-up genome: no sequence has version 99."""
    name = chrom[3:]
    return f"NC_{({'X': 23, 'Y': 24}.get(name) or int(name)):06d}.99:g.{change}"


# What the outside services say of the rows of the clinical table is made
# up too: nothing is asked. The answers below are in the form each service
# gives; the step of the pipeline (bin/report_variant_services.py) is handed
# them as the cache of the case and told to send nothing, so that a row the
# cache holds reads an answer or "no record", and any other row "not
# assessed" with the reason. The minute every answer is said to be of.
SERVICE_MINUTE = "2026-12-24 09:00 UTC"
FAILED_SERVICE = "GeneBe"
SERVICE_CLASSES = ("Pathogenic", "Likely_pathogenic", "Uncertain_significance",
                   "Likely_benign", "Benign")
SERVICE_TIERS = ("9#Tier_II_potential", "11#Tier_I_strong", "5#Tier_III_Uncertain",
                 "2#Tier_IV_benign")
SERVICE_EFFECTS = (("Oncogenic", "Gain-of-function", True), ("Likely Oncogenic", "Likely Loss-of-function", False),
                   ("Unknown", "Unknown", False), ("Likely Neutral", "Likely Neutral", False))


def made_up_answers(rows):
    """{service: {key: (found, answer)}} for the rows of the clinical table
    (dicts with Chr, Start, Ref, Alt, Gene, VV_HGVSg). Of every service
    some rows are left out, and one has no record."""
    out = {"GeneBe": {}, "CancerVar": {}, "OncoKB": {}, "MobiDetails": {}}
    for n, row in enumerate(rows):
        key = ":".join(str(row[c]) for c in ("Chr", "Start", "Ref", "Alt"))
        bases = set(row["Ref"] + row["Alt"]) <= set("ACGT")
        if bases and n % 7 != 6:
            out["GeneBe"][key] = (True, {
                "chr": row["Chr"][3:], "pos": int(row["Start"]), "ref": row["Ref"], "alt": row["Alt"],
                "gene_symbol": row["Gene"], "effect": "made_up_effect",
                "acmg_classification": SERVICE_CLASSES[n % len(SERVICE_CLASSES)],
                "acmg_criteria": ("PVS1,PM2", "PM2,PP3", "PM2", "BP4,BP7", "BA1")[n % 5],
                "acmg_score": (10, 6, 2, -3, -8)[n % 5],
                "clinvar_classification": None if n % 3 else "Conflicting classifications (made up)",
                "clinvar_disease": None if n % 3 else "made-up disease",
                "clinvar_review_status": None if n % 3 else "criteria provided, conflicting (made up)",
                "gnomad_exomes_af": None if n % 4 == 0 else round(0.00001 * (n + 1), 8),
                "gnomad_genomes_af": None if n % 4 == 0 else round(0.00002 * (n + 1), 8),
                "revel_score": round(0.05 + 0.07 * (n % 13), 3) if n % 2 == 0 else None,
                "alphamissense_prediction": ("Pathogenic", None, "Benign", "Ambiguous")[n % 4],
                "spliceai_max_score": round(0.01 * (n % 9), 2)})
        if bases and n < 10:
            out["CancerVar"][key] = (False, {}) if n == 8 else (True, dict(
                {"Cancervar": SERVICE_TIERS[n % len(SERVICE_TIERS)], "Build": "hg38",
                 "Gene": row["Gene"], "OPAI": round(0.95 - 0.11 * (n % 8), 2)},
                **{f"CBP_{i}": (n + i) % 3 for i in range(1, 13)}))
        if bases and n % 3 != 2:
            status, effect, hotspot = SERVICE_EFFECTS[n % len(SERVICE_EFFECTS)]
            treatments = [] if n % 4 else [
                {"drugs": [{"drugName": "Made-up drug A"}, {"drugName": "Made-up drug B"}],
                 "level": "LEVEL_1", "pmids": ["10000001", "10000002"],
                 "levelAssociatedCancerType": {"mainType": {"name": "Made-up leukaemia"}},
                 "description": "A made-up treatment, described at https://example.org/made-up/treatment."},
                {"drugs": [{"drugName": "Made-up drug C"}], "level": "LEVEL_R1", "pmids": ["10000003"],
                 "levelAssociatedCancerType": {"mainType": {"name": "Made-up leukaemia"}}}]
            out["OncoKB"][key] = (True, {
                "query": {"hugoSymbol": row["Gene"]}, "geneExist": True, "variantExist": n % 4 == 0,
                "oncogenic": status, "mutationEffect": {"knownEffect": effect, "description": "made up"},
                "hotspot": hotspot, "vus": status == "Unknown",
                "highestSensitiveLevel": "LEVEL_1" if treatments else None,
                "highestResistanceLevel": "LEVEL_R1" if treatments else None,
                "highestDiagnosticImplicationLevel": "LEVEL_Dx2" if n % 4 == 1 else None,
                "highestPrognosticImplicationLevel": None, "treatments": treatments,
                "variantSummary": f"A made-up sentence on this variant of {row['Gene']}: {status.lower()}.",
                "dataVersion": "made up"})
        if row["VV_HGVSg"].startswith("NC_") and n % 2 == 0:
            number = 7000 + n
            out["MobiDetails"][key] = (False, {
                "mobidetails_warning": "made up: the variant is not in the made-up collection"}) \
                if n == 4 else (True, {
                    "mobidetails_id": number, "url": f"https://example.org/made-up/variant/{number}",
                    "record": {
                        "gene": {"symbol": row["Gene"], "isOncogene": n % 4 == 0,
                                 "isTumorSuppressor": n % 4 == 2, "clingenCriteriaSpec": None},
                        "nomenclatures": {"hg38gName": row["VV_HGVSg"], "cName": "made up"},
                        "VCF": {"hg38": f"{row['Chr'][3:]}-{row['Start']}-{row['Ref']}-{row['Alt']}"},
                        "frequenciesDatabases": {
                            "clinvarClinsig": "No match in the made-up ClinVar", "clinvarClinRevStat": None,
                            "gnomADv4Exome": f"{0.0001 * (n + 1):.4f}", "gnomADv4Genome": "No match in gnomADv4 Genome",
                            "dbSNPrsid": f"rs{900000 + n}"},
                        "overallPredictions": {"caddPhred": f"{12 + n}.50", "mpaImpact": "Moderate missense",
                                               "mpaScore": 6 + n % 3},
                        "missensePredictions": {"revelScore": round(0.2 + 0.05 * n, 3), "revelPred": "Damaging",
                                                "amScore": round(0.3 + 0.04 * n, 3), "amPred": "Ambiguous"},
                        "splicingPredictions": {"spliceai_DS_AG": "0.00", "spliceai_DS_AL": f"{0.01 * n:.2f}",
                                                "spliceai_DS_DG": "0.02", "spliceai_DS_DL": "0.00"},
                        "positions": {"segmentStartType": "exon", "segmentStartNumber": 2 + n,
                                      "variantLocation": "exon"},
                        "admin": {"creationDate": "2026-12-24", "seeAlso": "https://example.org/made-up/help"}}})
    return out


def make_services(work, python):
    """What the outside services say of the rows of the clinical table: the
    answers file the report reads, the status line of each service and the
    answers kept per service, written by the step of the pipeline
    (bin/report_variant_services.py) from a made-up cache. Returns the
    number of rows of the clinical table and how many of the states
    "answer", "no record" and "not assessed" the file holds."""
    import report_variant_services as step
    from small_variant_assets import Rules
    assets = REPO / "assets"
    name = work / "published" / "hg38" / "calls" / "small_variants" / CASE / f"{CASE}.small_variants.pass.tsv"
    rows = step.read_table(name, ["Chr", "Start", "Ref", "Alt", "Gene", "VV_HGVSg"])
    scratch = work / "reads" / "services"
    scratch.mkdir(parents=True)
    for service, answers in made_up_answers(rows).items():
        cache = step.Cache(service)
        cache.entries = {key: {"found": found, "fetched_at": SERVICE_MINUTE, "answer": answer}
                         for key, (found, answer) in answers.items()}
        cache.write(scratch)
    out = work / "published" / "annotation_cache" / CASE
    out.mkdir(parents=True)
    services = step.read_services(assets / "small_variant_services.tsv")
    run([python, str(REPO / "bin" / "report_variant_services.py"),
         "--table", str(name.relative_to(work)),
         "--services", str(assets / "small_variant_services.tsv"),
         "--service-rules", str(assets / "small_variant_service_rules.tsv"),
         "--rules", str(assets / "small_variant_rules.tsv"),
         "--cache-in", str(scratch.relative_to(work)),
         "--cache-out", str(out.relative_to(work)),
         "--offline",
         "--out-answers", str((out / f"{CASE}.variant_services.json").relative_to(work)),
         "--out-status", str((out / f"{CASE}.variant_services.status.tsv").relative_to(work))]
        + [part for row in services for part in ("--parameter", f"{row['parameter']}=true")],
        cwd=work, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    shutil.rmtree(scratch)
    held = json.loads((out / f"{CASE}.variant_services.json").read_text())
    words = Rules(assets / "small_variant_service_rules.tsv")
    # Of one service one row was not kept from being asked: it could not be reached.
    said = words.value("services_reason", "offline").replace("{service}", FAILED_SERVICE)
    failed = [entries[FAILED_SERVICE] for entries in held["variants"].values() if entries[FAILED_SERVICE]["note"] == said]
    failed[0]["note"] = words.value("services_reason", "unreachable").replace("{service}", FAILED_SERVICE).replace("{error}", "made up: timed out")
    (out / f"{CASE}.variant_services.json").write_text(json.dumps(held, indent=1, sort_keys=True) + "\n")
    states = [entry["state"] for entries in held["variants"].values() for entry in entries.values()]
    counted = [states.count(words.value("services", key)) for key in ("state_answer", "state_no_record")]
    return len(held["variants"]), counted[0], counted[1], len(states) - sum(counted)


# The genes of the made-up panel with a role in germline predisposition, in
# the layout of a panel's table of such genes: the gene, its tier, its
# roles, its disease context, why it is on the panel, and its body on the
# two made-up references (that of the variants and that of the junctions).
GERMLINE_GENE_COLUMNS = ("symbol tier category roles disease_context purpose hg38_chrom "
                         "hg38_gene_start hg38_gene_end t2t_chrom t2t_gene_start t2t_gene_end").split()
GERMLINE_GENES = (
    ("GENE4", 1, "made-up category", "MADEUP_ROLE_A;MADEUP_ROLE_B", "made-up disease context A",
     "made-up purpose: a gene of the first tier", "chr3", 30_300_000, 30_500_000, "ctgA", 8000, 14000),
    ("GENE7", 2, "made-up category", "MADEUP_ROLE_A", "made-up disease context B",
     "made-up purpose: a gene of the second tier", "chr9", 10_300_000, 10_500_000, "ctgC", 22000, 27000),
    ("GENE1", 1, "made-up category", "MADEUP_ROLE_B", "made-up disease context C",
     "made-up purpose: a gene of the first tier that also names a fusion", "chr1", 20_300_000, 20_500_000,
     "ctgA", 26000, 34000),
    ("GENE3", 2, "made-up category", "MADEUP_ROLE_A;MADEUP_ROLE_C", "made-up disease context D",
     "made-up purpose: a gene of the second tier with a deletion inside it", "chr5", 90_300_000, 90_500_000,
     "ctgA", 44000, 53000))


def make_germline(work, python):
    """The tables of the germline tab, written by the pipeline's own
    scripts from the made-up tables of the case and a made-up table of
    genes: the candidates among the rows of the clinical table of small
    variants whose Filter reads PASS (germline_candidates.py,
    then the copy state of the selected hypothesis by copy_state.py with
    the options of the step COPY_STATE_GERMLINE_CANDIDATES), the count the
    first of them writes, and the junction records in those genes
    (select_sv_by_genes.py). The wording on every row is that of the
    repository's rules table. Returns the number of candidates and of
    junction records."""
    assets = REPO / "assets"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    scratch = work / "reads" / "germline"
    scratch.mkdir()
    genes = scratch / "made_up_germline_genes.tsv"
    write_table(genes, GERMLINE_GENE_COLUMNS,
                [dict(zip(GERMLINE_GENE_COLUMNS, row)) for row in GERMLINE_GENES])
    out = work / "published" / "hg38" / "calls" / "germline" / CASE
    out.mkdir(parents=True)
    variants = Path("published") / "hg38" / "calls" / "small_variants" / CASE / f"{CASE}.small_variants.pass.tsv"
    raw = scratch / f"{CASE}.germline_candidates.tsv"
    run([python, str(REPO / "bin" / "germline_candidates.py"), "--table", str(variants),
         "--rules-table", str(assets / "germline_candidate_rules.tsv"),
         "--genes-table", str(genes.relative_to(work)),
         "--callers-table", str(assets / "small_variant_callers.tsv"),
         "--out", str(raw.relative_to(work)),
         "--out-counts", str((out / f"{CASE}.germline_candidates.counts.tsv").relative_to(work))],
        cwd=work, env=env)
    cn = Path("published") / "hg38" / "calls" / "copy_number" / CASE / CASE
    table = out / f"{CASE}.germline_candidates.tsv"
    run([python, str(REPO / "bin" / "copy_state.py"), "--sample", CASE,
         "--table", str(raw.relative_to(work)),
         "--state-files", f"{cn}.cn_selected.tsv", f"{cn}.cn_selected.segments.tsv",
         f"{cn}.cn_selected.karyotype.json", f"{cn}.cn_bins.tsv",
         "--columns", str(assets / "copy_state_columns.tsv"),
         "--rules", str(assets / "copy_number_rules.tsv"),
         "--sex-complement", str(assets / "karyotype_sex_complement.tsv"),
         "--parts", "state,allele_fractions,leukaemia_fractions", "--chrom-column", "Chr", "--pos-column", "Start",
         "--out", str(table.relative_to(work))], cwd=work, env=env)
    records = work / "published" / "t2t" / "germline" / CASE / f"{CASE}.germline_gene_sv.tsv"
    records.parent.mkdir(parents=True)
    run([python, str(REPO / "bin" / "select_sv_by_genes.py"),
         "--table", str(Path("published") / "t2t" / "fusions" / f"{CASE}.leukemia_annotated.tsv"),
         "--genes-table", str(genes.relative_to(work)),
         "--rules-table", str(assets / "germline_candidate_rules.tsv"),
         "--out", str(records.relative_to(work))], cwd=work, env=env)
    shutil.rmtree(scratch)

    def rows_of(path):
        return sum(1 for line in open(path) if line.strip() and not line.startswith("#")) - 1

    return rows_of(table), rows_of(records)


def make_facts(work):
    """The two tables of facts read from the alignments, made up here from the tables of
    the case with the words of the scripts that write them in a run
    (bin/junctions_on_hg38.py, bin/allele_molecules.py). The junction the reference makes
    is whole on GRCh38 in every read; of the first other junction one read is, and the
    break has no place in two reads of the next. Returns the rows of each."""
    def read(path):
        with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as fh:
            return list(csv.DictReader((line for line in fh if not line.startswith("#")), delimiter="\t"))

    note = "constructed example: every row of this table is made up"
    fusions, junctions = work / "published" / "t2t" / "fusions", {}
    for row in sorted(read(fusions / f"{CASE}.leukemia_annotated.tsv"), key=lambda r: r["junction_id"]):
        if row["reportable"] == "yes" and row["junction_id"] not in junctions:
            reads, others = int(row["junction_reads"]), sum(1 for r in junctions.values() if r["reads_in_one_piece"] != r["reads"])
            whole = reads if row["known_place_event"] == "no" else int(others == 0)
            compared = reads - 2 if others == 1 and whole == 0 else reads
            junctions[row["junction_id"]] = dict(junction_id=row["junction_id"], reads=reads, reads_compared=compared, reads_in_one_piece=whole,
                                                 hg38_one_piece=junctions_on_hg38.in_words(whole, compared, reads),
                                                 hg38_all_in_one_piece=junctions_on_hg38.every(whole, reads))
    write_table(fusions / f"{CASE}.junctions_on_hg38.tsv", junctions_on_hg38.COLUMNS, list(junctions.values()), notes=[note])

    calls, variants = work / "published" / "hg38" / "calls", {}
    for path in (calls / "small_variants" / CASE / f"{CASE}.small_variants.pass.tsv", calls / "small_variants" / CASE / f"{CASE}.small_variants.exons.tsv.gz",
                 calls / "germline" / CASE / f"{CASE}.germline_candidates.tsv"):
        for row in read(path):
            key = tuple(row[c] for c in allele_molecules.KEY)
            if key in variants:
                continue
            of = dict(zip(allele_molecules.KEY, key))
            if allele_molecules.BASES.match(row["Ref"]) and allele_molecules.BASES.match(row["Alt"]):
                # one molecule in nine read on both strands, and one read more than the caller counts in every seventh row
                reads = int(row["ALT_COUNT"]) + (len(variants) % 7 == 6)
                molecules = reads - reads // 9
                of.update(alt_reads_found=reads, alt_molecules_found=molecules, reads_without_pore=0,
                          alt_molecules=allele_molecules.in_words(row["ALT_COUNT"], reads, molecules))
            else:
                of.update({c: allele_molecules.NOT_COUNTED for c in allele_molecules.COLUMNS[5:]})
            variants[key] = of
    write_table(calls / "small_variants" / CASE / f"{CASE}.allele_molecules.tsv", allele_molecules.COLUMNS, list(variants.values()), notes=[note])
    make_marks(work, note, [r for r in junctions], list(variants), read)
    return len(junctions), len(variants)


def make_marks(work, note, junctions, variants, read):
    """In how many of three made-up normals the place of a finding was found, with the words of
    assets/normal_list_rules.tsv (bin/mark_normal_lists.py). The junction the reference makes is
    technical in all of them; of the others one in three is in the lists, and every fifth variant."""
    rules, words = normal_lists.load_rules(REPO / "assets" / "normal_list_rules.tsv")
    calls, fusions, folder = work / "published" / "hg38" / "calls", work / "published" / "t2t" / "fusions", work / "published" / "normals" / CASE
    folder.mkdir(parents=True, exist_ok=True)

    def marks(seen, kind, keeps):
        said = words["seen"].format(seen=seen, of=3) + f" ({words[kind]})" if kind else words["not_listed"]
        return dict(zip(mark_normal_lists.MARKS, (said, words[kind] if kind else mark_normal_lists.NONE, keeps or mark_normal_lists.NONE, "no")))
    rows = {}
    for row in read(fusions / f"{CASE}.leukemia_annotated.tsv") + read(work / "published" / "t2t" / "germline" / CASE / f"{CASE}.germline_gene_sv.tsv"):
        name = row["junction_id"]
        if not name:
            continue
        keeps = mark_normal_lists.NAMED if row["known_pair"] not in ("", ".", "none") else ""
        seen, kind = (3, normal_lists.TECHNICAL) if row["known_place_event"] == "no" else (1 + len(rows) % 2, normal_lists.INHERITED) if len(rows) % 3 == 2 and not keeps else (0, "")
        held = rows.setdefault(name, dict(junction_id=name, **marks(seen, kind, keeps)))
        if keeps:
            held["normals_keeps"] = keeps
    write_table(folder / f"{CASE}.normals_junctions.tsv", ["junction_id"] + mark_normal_lists.MARKS, list(rows.values()), notes=[note])
    kinds = (normal_lists.INHERITED, normal_lists.TECHNICAL, normal_lists.NOT_SETTLED)
    out = [dict(zip(allele_molecules.KEY, key), **marks(1 + n % 3 if n % 5 == 4 else 0, kinds[n // 5 % 3] if n % 5 == 4 else "", "")) for n, key in enumerate(variants)]
    write_table(folder / f"{CASE}.normals_variants.tsv", list(allele_molecules.KEY) + mark_normal_lists.MARKS, out, notes=[note])
    out = []
    for path in sorted((calls / "copy_number" / CASE).glob(f"{CASE}.cn_h*.segments.tsv")):
        for row in read(path):
            said = marks(0, "", "") if row["altered"] == "yes" else dict(zip(mark_normal_lists.MARKS, ("none", "none", "none", "no")))
            out.append(dict({c: row[c] for c in mark_normal_lists.SEGMENT_KEY[1:]}, source_label=mark_normal_lists.HYPOTHESIS.search(path.name).group(1), **said))
    write_table(folder / f"{CASE}.normals_segments.tsv", mark_normal_lists.SEGMENT_KEY + mark_normal_lists.MARKS, out, notes=[note])

def make_region_marks(work):
    """In how many of three made-up normals a region of the panel reads low, by its name: the regions of
    the table of gene-level depth and of the table of the quality tab."""
    words, names = normal_lists.load_rules(REPO / "assets" / "normal_list_rules.tsv")[1], {}
    for path in (work / "published" / "t2t" / "gene_cnv" / f"{CASE}.gene_cnv.tsv", work / "published" / "t2t" / "qc" / CASE / f"{CASE}.qc_region_depth.tsv"):
        names.update((row["region"], None) for row in normal_lists.table(path))
    out = [dict(region=name, normals_low=words["low_in"].format(seen=LOW_REGIONS[name], of=3) if name in LOW_REGIONS else mark_normal_lists.NONE,
                reads_low=words["reads_low"] if LOW_REGIONS.get(name) == 3 else mark_normal_lists.NONE) for name in names]
    write_table(work / "published" / "normals" / CASE / f"{CASE}.normals_regions.tsv", ["region"] + mark_normal_lists.REGION_MARKS, out, notes=["made up; no patient"])


# region: the piece of it (first and last share of its length), exons, change, tier, votes, reading of each: z, Bayes factor, larger copy
# and its z, molecules of the junction; what stands against it. ExomeDepth is off, as in the pipeline: its factor is not shown
NORMALS_ROWS = {
    "GENE4": ((0.67, 1.0), "4", "loss", "2", "depth", (-8.2, None, 51, 0.4, None), ""),
    "GENE12": ((0.4, 0.6), "3-5", "loss", "1", "depth+copies+junction", (-9.4, 41.2, 83, 5.1, 17), ""),
    "GENE13": ((0.485, 0.895), "15-28", "loss", "1", "depth+copies+junction", (-14.8, 63.0, 88, 9.7, 14), ""),
    "GENE14": ((0.05, 0.25), "2", "gain", "2", "junction", (1.9, None, 57, 1.2, 11), ""),
    "GENE18": ((0.3, 0.5), "4-6", "loss", "2", "depth", (-7.1, 22.4, 52, 0.6, None), "both copies"),
    "GENE19": ((0.2, 0.3), "7", "gain", "3", "depth", (3.9, None, None, None, None), ""),
    "GENE8": ((0.0, 1.0), "all", "loss", "1", "depth+copies", (-12.4, None, 81, 4.9, None), ""),
    "GENE22": ((0.0, 0.4), "1-2", "loss", "review", "depth", (-4.0, None, 51, 0.3, None), "against"),
}
NORMALS_UNREAD = ("GENE15", "GENE16")
NORMALS_MARKED = {"GENE19": "gain"}           # the panel marks the gene for the change: one weak vote puts it into the starting view
NORMALS_ARMS = {"5q": (-0.31, 41.0, 60.2, "loss of one copy", 58), "8q": (0.27, 20.1, 31.8, "gain of one copy", 50), "9p": (0.004, 36.5, 48.3, "two of one copy, none of the other", 37),
                "2p": (0.011, 1.4, 0.9, "the copies alike", None), "7q": (-0.006, 0.0, -0.4, "the copies alike", None), "18p": (0.004, None, None, "not read", None)}


def make_normals_copies(work):
    """The genes of the case against made-up normals, and the arms of made-up chromosomes, in the columns of bin/cnv_verdict.py
    and bin/cnv_arms.py."""
    rules = cnv_normals.read_rules(REPO / "assets" / "cnv_normal_rules.tsv", cnv_verdict.RULES)
    rows, regions = [], []
    for r in normal_lists.table(work / "published" / "t2t" / "gene_cnv" / f"{CASE}.gene_cnv.tsv"):
        name, start, end = r["region"], int(r["start"]), int(r["end"])
        regions.append(name)
        plain = dict.fromkeys(cnv_verdict.COLUMNS, ".") | dict(region=name, genes=name, exons="all", part="whole gene", chrom=r["chrom"], start=start, end=end, tier="none", view="no", votes="none", against="none",
                                                               proposed_by="gene", depth_vote="no", exome_depth_vote="off", copies_vote="no", junction_vote="no",
                                                               marked=NORMALS_MARKED.get(name, "none"), weak="no", no_reads="none", copies_expected=2)
        if name in NORMALS_UNREAD:
            rows.append(plain | dict(tier="not assessed", depth_vote="not read", copies_vote="abstains"))
            continue
        plain |= dict(copies_read="2.00", log2="0.01", log2_around="0.01", z="0.1", larger_copy_pct=52, copies_z=0.5, copies_share_pct=74, molecules=212)
        if name not in NORMALS_ROWS:
            rows.append(plain)
            continue
        (a, b), exons, change, tier, votes, (z, _factor, larger, copies_z, molecules), beside = NORMALS_ROWS[name]
        level = {"loss": -0.7, "gain": 0.45}[change]
        length, said = end - start, votes.split("+")
        weak = tier == "3" and NORMALS_MARKED.get(name) == change
        row = plain | dict(exons=exons, start=start + int(a * length), end=start + int(b * length), direction=change, tier=tier, view="yes" if weak or tier in "12" else "no", weak="yes" if weak else "no", votes=votes, z=z, log2=f"{level:.2f}",
                           copies_read=f"{2 * 2 ** level:.2f}", part="whole gene" if exons == "all" else "1 exon" if exons.isdigit() else "2 to 3 exons", proposed_by="gene" if exons == "all" else "junction" if molecules else "CNVkit",
                           against="copies" if beside == "against" else "none", depth_vote="yes" if "depth" in said else "no")
        row |= dict(larger_copy_pct=larger or ".", copies_z=copies_z or ".", copies_vote=beside or ("yes" if "copies" in said else "no" if larger else "abstains"))
        if molecules:
            row |= dict(junction_id="made_up_junction", junction_molecules=molecules, junction_vote="yes")
        rows += [row] if exons == "all" else [row, plain]
    out = work / "published" / "t2t" / "copy_number_normals" / CASE
    out.mkdir(parents=True)
    note = ["made up; no patient"]
    write_table(out / f"{CASE}.normals_cnv.tsv", cnv_verdict.COLUMNS, rows, notes=note)
    write_table(out / f"{CASE}.normals_cnv_regions.tsv", cnv_verdict.REGION_COLUMNS, [dict(zip(cnv_verdict.REGION_COLUMNS, x)) for x in cnv_verdict.said_of_regions(rows, regions, rules)], notes=note)
    segments = cnv_verdict.read_segments(work / "published" / "t2t" / "gene_cnv" / f"{CASE}.gene_cnv_segments.tsv")
    write_table(out / f"{CASE}.normals_cnv_segments.tsv", cnv_verdict.SEGMENT_COLUMNS, [dict(zip(cnv_verdict.SEGMENT_COLUMNS, x)) for x in cnv_verdict.seen_of_segments(rows, segments)], notes=note)
    arms = []
    for arm, (log2, difference, z, reading, cells) in NORMALS_ARMS.items():
        arms.append(dict(arm=arm, background_bins=400, log2=log2, regions=2 if z is None else 14, phase_sets=5 if z is None else 48, molecules=2100 if z is None else 41000, left_out="." if z is None else "GENE11",
                         difference_pct="." if z is None else difference, z="." if z is None else z, reading=reading, cells_pct=cells or "."))
    write_table(out / f"{CASE}.normals_arms.tsv", cnv_arms.COLUMNS, arms, notes=note)
    write_table(out / f"{CASE}.normals_cnv_pool.tsv", ["normals", "of_the_sex", "x_y", "sex"], [dict(normals=3, of_the_sex=1, x_y="not assessed", sex="male")], notes=note)


# The stretches with one allele: place in Mb, kind, name of the change, share of the reads from the second allele with its interval, whether the
# panel marks the gene that lies in it, the log2 of the depth
ONE_ALLELE_ROWS = (
    ("chr9", 0, 29, "replaced", "cnLOH(9p:0-29 Mb)", (0.15, 0.14, 0.16), True, 0.004),
    ("chr5", 70, 130, "loss", "del(5q:70-130 Mb)", (0.23, 0.22, 0.24), False, -0.62),
    ("chr16", 0, 90, "loss", "-16", (0.23, 0.22, 0.24), False, -0.61),
    ("chr6", 88, 97.2, "replaced", "none", (0.0, 0.0, 0.004), False, -0.006),
    ("chr11", 90, 98.4, "replaced", "none", (0.0, 0.0, 0.005), False, 0.012),
    ("chr20", 30.5, 41, "replaced", "none", (0.001, 0.0, 0.006), False, 0.003),
    ("chr17", 30, 36.1, "replaced", "none", (0.06, 0.045, 0.08), False, -0.008),
)


def make_one_allele(work):
    """Stretches in the columns and with the words of bin/one_allele.py, and the variants of the case that lie in them."""
    import one_allele                                          # it needs numpy, which a test that only loads this file may not have
    rules, tumour, rows, without_rest = Rules(REPO / "assets" / "one_allele_rules.tsv"), 0.70, [], []
    variants = one_allele.clinical(work / "published/hg38/calls/small_variants" / CASE / f"{CASE}.small_variants.pass.tsv", rules)
    for chrom, a, b, kind, name, (q, low, high), marked, log2 in ONE_ALLELE_ROWS:
        mine = [v for v in variants if v["Chr"] == chrom and a * 1e6 < int(v["Start"]) <= b * 1e6]
        genes = sorted({v["Gene"] for v in mine})
        words, settled = one_allele.second_allele(kind, q, low, high, tumour, rules)
        share = [one_allele.cells_of(kind, x) for x in (q, high, low)]
        without_rest.append(kind == "replaced" and one_allele.rest_missing(kind, high, tumour, rules))
        rows.append(dict(stretch=f"{chrom}:{a:.1f}-{b:.1f} Mb", chrom=chrom, start=int(a * 1e6), end=int(b * 1e6), length_mb=f"{b - a:.1f}", length_read_mb=f"{0.94 * (b - a):.1f}",
                         kind=rules.s("words_kind_" + kind), copies=1 if kind == "loss" else 2, named_as=name, depth_log2=f"{log2:.3f}", minor_share=f"{q:.3f}", minor_share_interval=f"{low:.3f} to {high:.3f}",
                         cells=f"{share[0]:.2f}", cells_interval=f"{share[1]:.2f} to {share[2]:.2f}", tumour_cells_of_sample=f"{tumour:.2f}", sites=int(1900 * (b - a)), both_seen_pct=f"{45 * q:.1f}",
                         both_usual_pct="22.9", marked_genes=", ".join(genes) if marked else "none", genes_n=len(genes), genes=", ".join(genes) or "none",
                         variants="; ".join(one_allele.said_variant(v) for v in mine) or "none", marked_with_variant="yes" if marked and mine else "no", second_allele=words,
                         normals_with_stretch="1 of 3" if q == 0 else "0 of 3", statement="none" if settled else rules.s("words_cannot_tell")))
    one_allele.say_several(rows, without_rest, rules)
    write_table(work / "published/hg38/calls/copy_number" / CASE / f"{CASE}.cn_one_allele.tsv", one_allele.COLUMNS, rows, notes=["made up; no patient"])


# The pharmacogenomic tables of the case. Entries, allele classes, drugs,
# alleles and phenotypes are made up; the status, the notes of the classes
# and the statement on origin are the words of the repository's rules table.
# Each entry lies at the interval of one made-up gene, on the made-up contigs
# (depth, junctions) and on the reference of the copy number section.
PGX_ENTRIES = (
    # entry, class, drugs, gene whose interval it has, mean depth, diplotype, phenotype, function of each allele,
    # reason it is not assessed, defining positions (variant, reference, no call)
    ("MADEUP_PGX_1", "prescriptive", "made-up drug A", "GENE1", 61.4, "MADEUP*1/MADEUP*2",
     "made-up intermediate function", "MADEUP*1: made-up normal function; MADEUP*2: made-up no function",
     ".", (1, 2, 0)),
    ("MADEUP_PGX_2", "informational", "made-up drug B; made-up drug C", "GENE3", 38.2, "not assessed",
     "not assessed", ".", "1 of 3 allele-defining positions without a call (listed in no_call_positions)",
     (0, 2, 1)),
    ("MADEUP_PGX_3", "research tier", "made-up drug D", "GENE2", 80.9, "MADEUP*1/MADEUP*1",
     "normal made-up function", "MADEUP*1: made-up normal function", ".", (0, 2, 0)),
    ("MADEUP_PGX_4", "informational", "made-up drug E", "GENE7", 59.7, "MADEUP*3/MADEUP*3",
     "made-up poor function", "MADEUP*3: made-up no function", ".", (1, 1, 0)),
    ("MADEUP_PGX_5", "prescriptive", "made-up drug A", "GENE4", 58.1, "MADEUP*1/MADEUP*4 OR MADEUP*2/MADEUP*5",
     "made-up intermediate function OR made-up poor function", "MADEUP*4: made-up low function; MADEUP*5: made-up no function", ".", (2, 0, 0)),
    ("MADEUP_PGX_6", "prescriptive", "made-up drug A", "GENE5", 57.3, "MADEUP*1/MADEUP*6",
     "possible made-up intermediate function", "MADEUP*6: made-up uncertain function", ".", (1, 0, 0)),
    ("MADEUP_PGX_7", "informational", "made-up drug F", "GENE6", 49.9, "MADEUP*1/MADEUP*7",
     "indeterminate", "MADEUP*7: made-up unknown function", ".", (1, 0, 0)),
    # a prescriptive entry that was not assessed, and one with a phenotype no sentence is held for
    ("MADEUP_PGX_15", "prescriptive", "made-up drug L", "GENE7", 56.2, "not assessed", "not assessed", ".",
     "1 of 2 allele-defining positions without a call (listed in no_call_positions)", (0, 1, 1)),
    ("MADEUP_PGX_16", "prescriptive", "made-up drug M", "GENE3", 40.8, "MADEUP*1/MADEUP*8",
     "made-up rapid function", "MADEUP*8: made-up high function", ".", (1, 0, 0)),
    # one the engine names no star allele for, with an answer of its own for one position (PGX_ANSWERS)
    ("MADEUP_PGX_18", "informational", "made-up drug N", "GENE6", 52.4, "not assessed", "not assessed", ".",
     "the engine returned no diplotype", (1, 1, 0)),
) + tuple((f"MADEUP_PGX_{n}", cls, drugs, gene, 55.0, None, None, ".", ".", (0, 0, 0)) for n, cls, drugs, gene in (
    # read at named positions, or by nothing: no word of the engine
    (8, "informational", "made-up drug G", "GENE1"), (9, "informational", "made-up drug G", "GENE2"),
    (10, "informational", "made-up drug H", "GENE3"), (11, "informational", "made-up drug H", "GENE4"),
    (12, "informational", "made-up drug I", "GENE5"), (13, "informational", "made-up drug J", "GENE6"),
    (14, "research tier", "made-up drug K", "GENE7"), (17, "informational", "made-up drug G", "GENE5")))
# entry: the position, its genotype and the phenotype the engine gives for that position alone
PGX_ANSWERS = {"MADEUP_PGX_18": ("madeup_rs31", "A/A", "made-up normal function")}
# what the engine's row of an entry says beside the columns above
PGX_BESIDE = {"MADEUP_PGX_4": {"reporting_class_design": "prescriptive", "class_reason": "informational until its copy number is validated (made-up entry)"},
              "MADEUP_PGX_5": {"phase_statement": "the two positions are not in one phase set: the diplotype stays open (made-up statement)"}}
# entry, groups of drugs (of assets/report_drug_groups.tsv, by their order)
PGX_GROUPS = {1: (0,), 2: (1, 4), 3: (2,), 4: (6,), 5: (0,), 6: (0,), 7: (6,), 8: (1,), 9: (3,), 10: (4,), 11: (2, 3), 12: (5,), 13: (2,), 14: (5,), 15: (0,), 16: (3,), 17: (1,), 18: (6,)}
# entry, variant, bases, how it is read, effect allele, its frequency; what the file holds there: a record (genotype,
# depth, verdict) or the counted reads (of the reference, of the other base)
PGX_NAMED = (
    (8, "madeup_rs21", "A", "G", "single base", "G", "0.120", ("0/1", 47, "PASS"), (24, 23)),
    (8, "madeup_rs22", "C", "T", "single base", "T", "0.310", None, (52, 1)),
    (9, "madeup_rs23", "T", "C", "single base", "T", "0.730", None, (55, 0)),
    (10, "madeup_rs24", "G", "A", "single base", "A", "0.080", None, (49, 2)),
    (11, "madeup_rs25", "C", "G", "single base", None, None, ("1/1", 51, "PASS"), (0, 51)),
    (12, "madeup_rs26", "A", "C", "single base", "C", "0.200", None, (40, 9)),
    (12, "madeup_rs27", "T", "G", "single base", "G", "0.150", None, (9, 0)),
    (13, "madeup_repeat", "not applicable", "not applicable", "no caller", None, None, None, None),
    (13, "madeup_repeat_2", "not applicable", "not applicable", "no caller", None, None, None, None),
    (17, "madeup_rs28", "A", "G", "single base", "G", "0.260", ("0/1", 44, "PASS"), (21, 23)),
)
# variant, the genotypes its source makes the statement for; else both genotypes with the allele
PGX_STATED = {"madeup_rs28": "GG"}
PGX_MEANING = (
    ("MADEUP_PGX_1", "made-up intermediate function", "Made-up sentence: start made-up drug A at a lower made-up dose.", "yes"),
    ("MADEUP_PGX_3", "normal made-up function", "Made-up sentence: no change of made-up drug D because of this entry.", "yes"),
    ("MADEUP_PGX_4", "made-up poor function", "Made-up sentence: another made-up drug than E is advised.", "yes"),
    ("MADEUP_PGX_5", "made-up intermediate function", "Made-up sentence: a lower made-up dose.", "yes"),
    ("MADEUP_PGX_5", "made-up poor function", "Made-up sentence: a tenth of the made-up dose.", "yes"),
    ("MADEUP_PGX_6", "made-up intermediate function", "Made-up sentence: start made-up drug A lower.", "yes"),
    ("MADEUP_PGX_1+MADEUP_PGX_6", "made-up intermediate function in both genes", "Made-up sentence for both entries: the lowest made-up dose.", "yes"),
    ("MADEUP_PGX_10", "any", "Made-up former sentence that is not printed.", "no"),
)
PGX_MADE_FOR = {"MADEUP_PGX_4": "made-up intermediate function"}      # the phenotypes a general sentence is made for
PGX_SHORT = {("MADEUP_PGX_4", "made-up poor function"): "Another made-up drug."}      # the sentence of the final report
# entry, allele class, whether depth facts are read for it, the entry its depth is compared with
PGX_PENDING = (
    ("MADEUP_PGX_2", "made-up class: deletion of the whole entry", "yes", "MADEUP_PGX_1"),
    ("MADEUP_PGX_4", "made-up class: repeat in the first exon", "no", "not applicable"),
)
# The interval of an entry where it is not that of its gene: this one lies
# between the ends of a deletion of the made-up case.
PGX_INTERVALS = {"MADEUP_PGX_2": ("ctgA", 45_500, 51_500)}
# entry, id, alleles, state, reason, depth, genotype quality, genotype, allele fraction, phase set; the place
# is the interval of the entry, one position every 1,000 bases
PGX_POSITIONS = (
    ("MADEUP_PGX_1", "madeup_rs1", "C", "T", "variant", "record of the phased call file", 58, 31, "0|1", "0.47", "20300001"),
    ("MADEUP_PGX_1", "madeup_rs2", "G", "A", "reference", "reference block of the gVCF", 60, 50, "0/0", None, "."),
    ("MADEUP_PGX_1", "madeup_rs3", "A", "G", "reference", "reference block of the gVCF", 55, 50, "0/0", None, "."),
    ("MADEUP_PGX_2", "madeup_rs4", "T", "C", "reference", "reference block of the gVCF", 37, 48, "0/0", None, "."),
    ("MADEUP_PGX_2", "madeup_rs5", "C", "G", "no call", "depth 14 below 20", 14, 22, "0/0", None, "."),
    ("MADEUP_PGX_2", "madeup_rs6", "G", "T", "reference", "reference block of the gVCF", 39, 50, "0/0", None, "."),
    ("MADEUP_PGX_3", "madeup_rs7", "A", "C", "reference", "reference block of the gVCF", 81, 50, "0/0", None, "."),
    ("MADEUP_PGX_3", "madeup_rs8", "T", "G", "reference", "reference block of the gVCF", 78, 50, "0/0", None, "."),
    ("MADEUP_PGX_4", "madeup_rs9", "G", "C", "variant", "record of the phased call file", 60, 42, "1/1", "0.85", "."),
    ("MADEUP_PGX_4", "madeup_rs10", "C", "A", "reference", "reference block of the gVCF", 57, 50, "0/0", None, "."),
    ("MADEUP_PGX_5", "madeup_rs11", "G", "A", "variant", "record of the phased call file", 57, 40, "0/1", "0.49", "."),
    ("MADEUP_PGX_5", "madeup_rs12", "T", "C", "variant", "record of the phased call file", 59, 41, "0/1", "0.52", "."),
    ("MADEUP_PGX_6", "madeup_rs13", "A", "G", "variant", "record of the phased call file", 56, 39, "0/1", "0.50", "."),
    ("MADEUP_PGX_7", "madeup_rs14", "C", "T", "variant", "record of the phased call file", 48, 37, "0/1", "0.46", "."),
    ("MADEUP_PGX_15", "madeup_rs15", "G", "A", "reference", "reference block of the gVCF", 56, 50, "0/0", None, "."),
    ("MADEUP_PGX_15", "madeup_rs16", "C", "T", "no call", "depth 16 below 25", 16, 20, "0/0", None, "."),
    ("MADEUP_PGX_16", "madeup_rs17", "T", "G", "variant", "record of the phased call file", 41, 36, "0/1", "0.51", "."),
)
PGX_POSITION_COLUMNS = ("sample entry chrom pos id ref alt role state reason depth min_depth copies "
                        "genotype_quality genotype allele_fraction phase_set").split()
PGX_PAIR_COLUMNS = "sample entry variant_a variant_b statement".split()
PGX_INTERVALS_KEY = "pgx_genes_hg38"


def read_pairs(path):
    """{key: value} of a table of two columns of the repository's rules."""
    with open(path) as fh:
        lines = [line.rstrip("\n").split("\t") for line in fh if line.strip() and not line.startswith("#")]
    return {cells[0]: cells[1] for cells in lines[1:]}


def read_table(path):
    """[{column: cell}] of a table of the repository's rules."""
    with open(path) as fh:
        lines = [line.rstrip("\n").split("\t") for line in fh if line.strip() and not line.startswith("#")]
    return [dict(zip(lines[0], cells)) for cells in lines[1:]]


def make_pgx_entries(work, python, scratch, out, env):
    """The row for every entry and the table of the named positions: written by the
    pipeline's own step (pgx_entries.py) from the table of the engine, a made-up call
    file and a made-up alignment, with the words and the values of the repository."""
    import pysam
    assets, order = REPO / "assets", list(read_pairs(REPO / "assets" / "report_drug_groups.tsv"))
    names = [e[0] for e in PGX_ENTRIES]
    # the rules of the repository without the classes of its own panel
    (scratch / "entry_rules.tsv").write_text("".join(line for line in (assets / "pgx_entry_rules.tsv").read_text().splitlines(True) if not line.startswith("class_read_at ")))
    write_table(scratch / "entries.tsv", "symbol drug_class reporting_class key_variants evidence hg38_chrom hg38_start hg38_end".split(),
                [dict(symbol=e[0], drug_class=e[2], reporting_class=e[1], key_variants=f"made-up key variants of {e[0]}", evidence="made-up evidence",
                      hg38_chrom=REGION_INTERVALS[e[3]][0], hg38_start=REGION_INTERVALS[e[3]][1], hg38_end=REGION_INTERVALS[e[3]][1] + 200_000) for e in PGX_ENTRIES])
    write_table(scratch / "groups.tsv", ["entry", "drug_groups"], [dict(entry=f"MADEUP_PGX_{n}", drug_groups="|".join(order[i] for i in of)) for n, of in PGX_GROUPS.items()])
    write_table(scratch / "meaning.tsv", "entry phenotype implication short basis printed why made_for".split(),
                [dict(entry=e, phenotype=p, implication=s, short=PGX_SHORT.get((e, p), "none"), basis="made-up basis", printed=y, why="none" if y == "yes" else "a made-up decision", made_for="none") for e, p, s, y in PGX_MEANING]
                + [dict(entry=n, phenotype="any", implication=f"Made-up general sentence of {n}.", short="none", basis="made-up basis", printed="yes", why="none", made_for=PGX_MADE_FOR.get(n, "none")) for n in names])
    gene_of, contigs = {e[0]: e[3] for e in PGX_ENTRIES}, sorted({c for c, _s in REGION_INTERVALS.values()})
    named, records, reads, at = [], [], [], {}
    for n, rsid, ref, alt, reading, effect, frequency, record, counted in PGX_NAMED:
        entry = f"MADEUP_PGX_{n}"
        chrom, start = REGION_INTERVALS[gene_of[entry]]
        at[chrom, start] = at.get((chrom, start), 0) + 1
        pos = start + 50_000 + 1000 * at[chrom, start]
        absent = "not stated" if reading == "single base" else "not applicable"
        named.append(dict(entry=entry, rsid=rsid, name=rsid, chrom=chrom, pos=pos, ref=ref, alts=alt, reading=reading, effect_allele=effect or absent,
                          effect_frequency=frequency or "not applicable", frequency_population="made-up population" if effect else "not applicable", frequency_alleles="1000" if effect else "not applicable",
                          stated_for=PGX_STATED.get(rsid) or "|".join(sorted({effect * 2, "".join(sorted(ref + alt))})) if effect else absent, effect="increased risk of a made-up effect" if effect else absent,
                          drug="a made-up drug" if effect else absent, population="made-up patients" if effect else absent, source="a made-up source" if effect else "not applicable",
                          annotation="not applicable", level="not applicable", note="none" if effect else "the made-up source names none" if reading == "single base" else "made-up repeat: nothing in the pipeline reads it"))
        if record:
            genotype, depth, verdict = record
            records.append(f"{chrom}\t{pos}\t.\t{ref}\t{alt}\t30\t{verdict}\t.\tGT:GQ:DP:AF\t{genotype}:40:{depth}:{counted[1] / sum(counted):.2f}\n")
        for base, many in zip((ref, alt), counted or ()):
            reads += [(contigs.index(chrom), pos, base)] * many
    write_table(scratch / "named.tsv", list(named[0]), named)
    write_table(scratch / "pgx_pending.tsv", ["entry", "allele_class"], [dict(entry=p[0], allele_class=p[1]) for p in PGX_PENDING])
    write_table(scratch / "sex.tsv", "sample sex sex_source x_copies y_copies x_chromosome y_chromosome x_two_copy_regions_hg38 y_masked_regions_hg38 statement".split(),
                [dict(sample=CASE, sex="female", sex_source="sample sheet", x_copies=2, y_copies=0, x_chromosome="chrX", y_chromosome="chrY", x_two_copy_regions_hg38="chrX:1-150", y_masked_regions_hg38="chrY:1-100", statement="made-up")])
    plain = scratch / "calls.vcf"
    plain.write_text("##fileformat=VCFv4.2\n" + "".join(f"##contig=<ID={c},length=250000000>\n" for c in contigs) + "".join(
        f'##FORMAT=<ID={i},Number={k},Type={t},Description="made-up">\n' for i, k, t in (("GT", 1, "String"), ("GQ", 1, "Integer"), ("DP", 1, "Integer"), ("AF", "A", "Float")))
        + f"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t{CASE}\n" + "".join(sorted(records)))
    pysam.tabix_index(str(plain), preset="vcf", force=True)
    with pysam.AlignmentFile(str(scratch / "reads.bam"), "wb", header={"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": 250_000_000} for c in contigs]}) as bam:
        for i, (contig, pos, base) in enumerate(sorted(reads)):
            read = pysam.AlignedSegment()
            read.query_name, read.reference_id, read.reference_start, read.mapping_quality, read.flag = f"madeup_{i}", contig, pos - 4, 60, 0
            read.query_sequence, read.cigartuples = f"TTT{base}TTT", [(0, 7)]
            read.query_qualities = pysam.qualitystring_to_array("I" * 7)
            bam.write(read)
    pysam.index(str(scratch / "reads.bam"))
    here = scratch.relative_to(work)
    (scratch / "engine.report.json").write_text(json.dumps({"genes": {entry: {
        "sourceDiplotypes": [{"label": "Unknown/Unknown"}],
        "recommendationDiplotypes": [{"label": "MADEUP*1/MADEUP*1", "inferred": True, "phenotypes": [phenotype], "variant": {"dbSnpId": position, "call": call}}]}
        for entry, (position, call, phenotype) in PGX_ANSWERS.items()}}))
    run([python, str(REPO / "bin" / "pgx_entries.py"), "--sample", CASE, "--table", str((out / f"{CASE}.pharmacogenomics.tsv").relative_to(work)),
         "--engine-report", str(here / "engine.report.json"),
         "--entries-table", str(here / "entries.tsv"), "--named-positions", str(here / "named.tsv"), "--drug-groups", str(here / "groups.tsv"), "--implications", str(here / "meaning.tsv"),
         "--pending-table", str(here / "pgx_pending.tsv"), "--rules-table", str(assets / "pgx_rules.tsv"), "--entry-rules", str(here / "entry_rules.tsv"),
         "--words", str(assets / "pgx_entry_words.tsv"), "--sex-table", str(here / "sex.tsv"), "--phased-vcf", str(here / "calls.vcf.gz"), "--bam", str(here / "reads.bam"),
         "--out", str((out / f"{CASE}.pgx_entries.tsv").relative_to(work)), "--out-positions", str((out / f"{CASE}.pgx_named_positions.tsv").relative_to(work))], cwd=work, env=env)


def make_pharmacogenomics(work, python):
    """The tables of the pharmacogenomics tab. The table of entries, the
    positions and the pairs are written here cell by cell with the columns
    of the pipeline's tables; the table of entries is then completed by the
    pipeline's own scripts, as its steps do it: the copy state of the
    selected hypothesis at the interval of each entry (copy_state.py with
    the options of the step COPY_STATE_PHARMACOGENOMICS) and the depth facts
    of the allele class the made-up pending table marks (pgx_depth_facts.py,
    which also writes the table of facts) from the gene-level tables and the
    junction table of the case. The case is alone in its run: the facts say
    so. Returns the number of rows of the table of entries, of positions and
    of facts."""
    import pgx_table
    assets = REPO / "assets"
    rules = read_pairs(assets / "pgx_rules.tsv")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    scratch = work / "reads" / "pharmacogenomics"
    scratch.mkdir()
    out = work / "published" / "hg38" / "calls" / "pharmacogenomics" / CASE
    out.mkdir(parents=True)
    contig_of = {gene: (contig, start, end) for contig, genes in GENES.items() for start, end, gene in genes}
    pending = {}
    for entry, name, _facts, _with in PGX_PENDING:
        pending.setdefault(entry, []).append(name)
    gate = {"prescriptive": rules["gene_min_depth:prescriptive"]}
    sub_gate = {"prescriptive": rules["subpanel_min_depth:prescriptive"]}
    rows = []
    for entry, cls, drugs, gene, depth, diplotype, phenotype, function, reason, (variant, reference, none) in PGX_ENTRIES:
        mine = [p for p in PGX_POSITIONS if p[0] == entry]
        engine = diplotype is not None
        diplotype, phenotype = (diplotype, phenotype) if engine else (rules["no_caller"], rules["no_caller"])
        base = dict.fromkeys(pgx_table.COLUMNS, pgx_table.EMPTY)
        base.update(
            sample=CASE, entry=entry, row_type="entry", drug_class=drugs, reporting_class=cls,
            reporting_class_design=cls, class_note=rules[f"class_note:{cls}"], diplotype=diplotype,
            phenotype=phenotype, allele_function=function, not_assessed_reason=reason,
            engine_phased="yes" if any("|" in p[8] for p in mine) else "no",
            engine_effectively_phased="yes", gene_mean_depth=f"{depth:.1f}",
            gene_min_depth=gate.get(cls, rules["gene_min_depth:other"]),
            gene_mean_depth_calls=f"{depth - 2.3:.1f}", subpanel_mean_depth="60.0",
            subpanel_min_depth=sub_gate.get(cls, rules["subpanel_min_depth_any"]), copies="2",
            sex="female", sex_source="sample sheet", positions_defining=variant + reference + none,
            positions_variant=variant, positions_reference=reference, positions_no_call=none,
            no_call_positions="; ".join(p[1] for p in mine if p[4] == "no call") or pgx_table.EMPTY,
            pending_allele_classes="; ".join(f"{name}: {rules['pending']}" for name in pending.get(entry, []))
            or pgx_table.EMPTY,
            status=rules["status"], origin_note=rules["origin_note"], copy_number_note=rules["copy_number_note"],
            engine=rules["engine"], engine_version="made-up version", engine_data_version="made-up data version",
            allele_definition_date="made-up date", key_variants=f"made-up key variants of {entry}",
            evidence="made-up evidence")
        base.update(PGX_BESIDE.get(entry, {}))
        if not engine:
            base.update(dict.fromkeys(("engine", "engine_version", "engine_data_version", "allele_definition_date"), pgx_table.EMPTY))
        rows.append(base)
        for name in pending.get(entry, []):
            rows.append(dict(base, row_type="allele class", allele_class=name, diplotype=rules["pending"],
                             phenotype=rules["pending"], engine=pgx_table.EMPTY, engine_version=pgx_table.EMPTY,
                             engine_data_version=pgx_table.EMPTY))
    made = "constructed example: made-up entries; the status and the notes are the words of pgx_rules.tsv"
    raw = scratch / f"{CASE}.pharmacogenomics.before_copy_state.tsv"
    write_table(raw, pgx_table.COLUMNS, rows, notes=(made,))

    positions, at = [], {}
    for entry, name, ref, alt, state, reason, depth, quality, genotype, fraction, phase in PGX_POSITIONS:
        cls, gene = next((e[1], e[3]) for e in PGX_ENTRIES if e[0] == entry)
        chrom, start = REGION_INTERVALS[gene]
        at[entry] = at.get(entry, 0) + 1
        positions.append(dict(
            sample=CASE, entry=entry, chrom=chrom, pos=start + 1000 * at[entry], id=name, ref=ref, alt=alt,
            role="allele-defining", state=state, reason=reason, depth=depth,
            min_depth=rules["position_min_depth:prescriptive" if cls == "prescriptive" else "position_min_depth:other"],
            copies="2", genotype_quality=quality, genotype=genotype,
            allele_fraction=fraction or "not applicable: no record of the call file at the position",
            phase_set=phase))
    write_table(out / f"{CASE}.pgx_positions.tsv", PGX_POSITION_COLUMNS, positions, notes=(made,))
    write_table(out / f"{CASE}.pgx_phase_pairs.tsv", PGX_PAIR_COLUMNS, [dict(
        sample=CASE, entry="MADEUP_PGX_1", variant_a="madeup_rs1", variant_b="madeup_rs2",
        statement="phase not at issue: madeup_rs1 0|1, madeup_rs2 0/0 (1 kb apart)")])

    # The copy state of the selected hypothesis at the interval of each entry.
    (work / "rules" / f"{PANEL}_pgx_genes_hg38.bed").write_text("".join(
        "{}\t{}\t{}\t{}\n".format(*REGION_INTERVALS[gene], REGION_INTERVALS[gene][1] + 200_000, entry)
        for entry, _cls, _drugs, gene, *_rest in PGX_ENTRIES))
    cn = Path("published") / "hg38" / "calls" / "copy_number" / CASE / CASE
    stated = scratch / f"{CASE}.pharmacogenomics.tsv"
    run([python, str(REPO / "bin" / "copy_state.py"), "--sample", CASE,
         "--table", str(raw.relative_to(work)),
         "--state-files", f"{cn}.cn_selected.tsv", f"{cn}.cn_selected.segments.tsv",
         f"{cn}.cn_selected.karyotype.json", f"{cn}.cn_bins.tsv",
         "--columns", str(assets / "copy_state_columns.tsv"),
         "--rules", str(assets / "copy_number_rules.tsv"),
         "--sex-complement", str(assets / "karyotype_sex_complement.tsv"),
         "--intervals", f"rules/{PANEL}_pgx_genes_hg38.bed",
         "--parts", "note,state", "--label-column", "entry",
         "--out", str(stated.relative_to(work))], cwd=work, env=env)

    # The depth facts of the marked allele class: depth files as samtools
    # bedcov writes them (the sum of the per-base depths), on the made-up
    # contigs for the gates and on the reference of the calls beside them.
    bed, gene_depth, call_depth = [], [], []
    for entry, _cls, _drugs, gene, depth, *_rest in PGX_ENTRIES:
        contig, start, end = PGX_INTERVALS.get(entry, contig_of[gene])
        bed.append(f"{contig}\t{start}\t{end}\t{entry}\n")
        low = 0.52 if entry == PGX_PENDING[0][0] else 1.0
        gene_depth.append(f"{contig}\t{start}\t{end}\t{entry}\t{round(depth * low * (end - start))}\n")
        chrom, first = REGION_INTERVALS[gene]
        call_depth.append(f"{chrom}\t{first}\t{first + 200_000}\t{entry}\t{round((depth - 2.3) * low * 200_000)}\n")
    (scratch / "pgx_genes_t2t.bed").write_text("".join(bed))
    (scratch / f"{CASE}.pgx_gene_depth.tsv").write_text("".join(gene_depth))
    (scratch / f"{CASE}.pgx_gene_depth_calls.tsv").write_text("".join(call_depth))
    (scratch / f"{CASE}.pgx_subpanel_depth.tsv").write_text("".join(
        f"{contig}\t0\t{length}\tmade_up_part_{n}\t{60 * length}\n" for n, (contig, length) in enumerate(CONTIGS, 1)))
    write_table(scratch / "pending.tsv", "entry allele_class depth_facts compare_with".split(),
                [dict(zip("entry allele_class depth_facts compare_with".split(), row)) for row in PGX_PENDING])
    gene_level = Path("published") / "t2t" / "gene_cnv" / CASE
    run([python, str(REPO / "bin" / "pgx_depth_facts.py"), "--sample", CASE,
         "--table", str(stated.relative_to(work)),
         "--pending-table", str((scratch / "pending.tsv").relative_to(work)),
         "--wording", str(assets / "pgx_depth_facts_columns.tsv"),
         "--genes-bed", str((scratch / "pgx_genes_t2t.bed").relative_to(work)),
         "--gene-depth", str((scratch / f"{CASE}.pgx_gene_depth.tsv").relative_to(work)),
         "--subpanel-depth", str((scratch / f"{CASE}.pgx_subpanel_depth.tsv").relative_to(work)),
         "--call-gene-depth", str((scratch / f"{CASE}.pgx_gene_depth_calls.tsv").relative_to(work)),
         "--gene-table", f"{gene_level}.gene_cnv.tsv", "--segments", f"{gene_level}.gene_cnv_segments.tsv",
         "--junctions", str(Path("published") / "t2t" / "fusions" / f"{CASE}.leukemia_annotated.tsv"),
         "--junction-depth", f"{gene_level}.sv_depth_support.tsv",
         "--bam", str(Path("reads") / "constructed_reads.bam"), "--rules", str(RULES),
         "--depth-source", "made-up alignment over the made-up contigs",
         "--call-depth-source", "made-up alignment on the reference of the calls",
         "--out-table", str((out / f"{CASE}.pharmacogenomics.tsv").relative_to(work)),
         "--out-facts", str((out / f"{CASE}.pgx_depth_facts.tsv").relative_to(work)),
         "--out-entries", str((out / f"{CASE}.pgx_entry_deletions.tsv").relative_to(work))], cwd=work, env=env)
    make_pgx_entries(work, python, scratch, out, env)
    shutil.rmtree(scratch)

    def rows_of(path):
        return sum(1 for line in open(path) if line.strip() and not line.startswith("#")) - 1

    return (rows_of(out / f"{CASE}.pharmacogenomics.tsv"), len(positions),
            rows_of(out / f"{CASE}.pgx_depth_facts.tsv"))


# The two methylation classifiers of the case. Their names for classes,
# families, lineages and markers are made up, like everything else here.
# The third word says where the tool writes the files of the sample: beside
# its other files ("") or, when it is given a sample sheet, in a folder of the
# sample's name inside its results folder ("sample").
ADDON_FOLDERS = {"sparsh": ("sparsh.nf", "report", ""),
                 "sparsh_multiome": ("sparsh_multiome.nf", "expr_report", "sample")}
CLASSIFIER_CLASSES = ("MADEUP_CLASS_A", "MADEUP_CLASS_B", "MADEUP_CLASS_C", "MADEUP_CLASS_D")
CLASSIFIER_COLUMNS = ("sample n_columns n_matched n_observed coverage_pct n_repeated_probes "
                      "prediction confidence top2_class top2_prob top3_class top3_prob callable "
                      "note family family_prob lineage lineage_prob reported_call "
                      "reported_level").split() + [f"prob_{name}" for name in CLASSIFIER_CLASSES]
MULTIOME_CLASS_COLUMNS = ("sample class family lineage probability reporting_tier sub_predictions "
                          "cpg_coverage_fraction stated_blast_pct marker_flag").split()
MARKER_COLUMNS = ("sample marker gene predicted_value blast_level_used level_used negative_bound "
                  "negative_bound_undiluted negative_bound_previous negative_reference "
                  "boundary_rule negative_bound_frozen").split()
# marker, gene, predicted value, level used, negative bound, negative reference
# The other tables the multiome add-on writes for a sample, in the tool's own
# columns; every name and every number is made up.
SIGNATURE_COLUMNS = ("sample signature gate_lineage status value reference_used percentile category_word "
                     "stated_blast_pct level row_marked diluted_status diluted_percentile "
                     "diluted_category_word").split()
# signature, status, value, reference used, percentile, category word
SIGNATURES = (("MADEUP_SIGNATURE_1", "report", "1.204", "MADEUP_COHORT_1 (n=40)", "81.0", "high | high"),
              ("MADEUP_SIGNATURE_2", "caution", "-0.310", "MADEUP_COHORT_1 (n=40)", "38.5", "indeterminate | indeterminate"),
              ("MADEUP_SIGNATURE_RETIRED", "report", "0.700", "MADEUP_COHORT_1 (n=40)", "66.0", "high | high"),
              ("MADEUP_SIGNATURE_3", "not assessed", "", "", "", ""))
# A signature the tool goes on writing and no longer shows, and the words its page shows
# for the others.
RETIRED = "MADEUP_SIGNATURE_RETIRED"
SIGNATURE_LABELS = {"MADEUP_SIGNATURE_1": "Made-up signature one", "MADEUP_SIGNATURE_2": "Made-up signature two", "MADEUP_SIGNATURE_3": "Made-up signature three"}
EXPRESSION_COLUMNS = ("gene_id predicted_log2_tpm1 fold_std predicted_tpm pseudo_counts_20m rnaseq_class "
                      "coding_tpm coding_log2_tpm1 ref_mean_log2_tpm1 log2fc_vs_ref zscore_vs_ref "
                      "lineage_used lineage_level lineage_mean lineage_z lineage_correlation lineage_shown").split()
MARKERS = (("MADEUP_MARKER_1", "GENE1", "7.412", "MADEUP_LINEAGE_1", "2.050", "MADEUP_COHORT_1"),
           ("MADEUP_MARKER_2", "GENE2", "0.318", "MADEUP_LINEAGE_1", "1.400", "MADEUP_COHORT_1"),
           ("MADEUP_MARKER_3", "GENE5", "3.906", "", "", ""),
           ("MADEUP_MARKER_3", "GENE7", "0.022", "MADEUP_LINEAGE_1", "0.750", "MADEUP_COHORT_1"))


OUTSIDE_ANSWERS = {
    "AMLmapR_predictions.tsv": {"MADEUP_CLUSTER_1": "-0.41", "MADEUP_CLUSTER_2": "0.12345",
                                "prediction": "MADEUP_CLUSTER_2", "pass_cutoff": "FALSE", "sample_id": CASE},
    "ALLCatchR2_lineage.tsv": {"sample": CASE, "B-ALL": "0.8123456", "T-ALL": "0.1876544", "prediction": "B-ALL"},
    "ALLCatchR2_BALL_subtypes.tsv": {"sample": CASE, "Score": "0.71", "Prediction": "MADEUP_SUBTYPE_1",
                                     "Confidence": "made-up confidence", "Immuno": "made-up stage"},
    "ALLCatchR2_TALL_subtypes.tsv": {"sample": CASE, "T-ALL main-cluster high-confidence": "",
                                     "T-ALL immature high-confidence": "", "T-ALL main-cluster candidate": "", "T-ALL immature candidate": ""}}


def status_options(module):
    """The options with which a step of the pipeline asks for the call, its
    level, its score and further values of the tool's summary in its status
    row: read from the module of the step, so that a status row of the
    example carries what a row of a run carries."""
    text = (REPO / "modules" / "local" / module).read_text()
    found = re.search(r"summary_args=\(--summary \S+ (.*?)\)\n", text, re.S)
    if not found:
        raise SystemExit(f"make_report_example: {module} does not name the fields of the "
                         f"tool's summary the way this script reads them (summary_args=(--summary ...))")
    return shlex.split(found.group(1))


def tool_page(title, lines, link=None):
    """A made-up page in the place of the page a tool writes for a sample:
    one file that asks nothing of any other, or that links one page beside
    it the way the tool's pages link each other (link: address, words)."""
    body = "".join(f"<p>{line}</p>" for line in lines)
    if link:
        body += f"<p><a href=\"{link[0]}\">{link[1]}</a></p>"
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>{title}</title></head>\n<body><h1>{title}</h1>{body}</body></html>\n")


def packed(kind, values):
    return base64.b64encode(array(kind, values).tobytes()).decode()


def not_shown():
    """The names of markers the report does not show (report_tool_rows.tsv)."""
    return next(row["values"] for row in read_table(REPO / "assets" / "report_tool_rows.tsv") if row["rule"] == "not").split("|")


def marrow_panel(lineage="T lineage", state="ok", wave=math.sin):
    """A made-up marrow panel in the layout of the tool's file of figures: the state ok,
    too_few_reads or not_grch37, or absent (the tool wrote none)."""
    if state == "absent":
        return None
    out = {"status": state, "gate_lineage": lineage, "informative_reads": 0 if state == "not_grch37" else 1204 if state == "too_few_reads" else 48210,
           "table_kind": None if state != "ok" else {"B lineage": "B table", "T lineage": "T table", "myeloid": "base table (R0s)"}.get(lineage, "R1"),
           "lines": None, "abnormal_b_word": None, "thymus_type_t": None, "thymus_map": None, "picture": None}
    if state != "ok":
        return out

    def line(share, low, high):
        return {"share": share, "lower_95": low, "upper_95": high, "share_pct_rounded": int(share + 0.5), "lower_95_rounded": int(low + 0.5), "upper_95_rounded": int(high + 0.5)}
    out["lines"] = {"T": line(61.42, 58.9, 63.51), "B": line(3.21, 2.4, 4.6), "normal_B": line(2.61, 1.9, 3.7), "abnormal_B": line(0.6, 0.0, 1.4),
                    "myeloid_with_erythroid": line(35.37, 33.2, 37.9), "monocytes": line(9.5, 7.72, 11.3), "other_myeloid_and_erythroid": line(25.87, 23.6, 28.2)}
    if lineage == "B lineage":
        out["abnormal_b_word"] = "made-up word on abnormal B"
    if lineage in ("T lineage", "not assigned"):
        out["thymus_type_t"] = dict(line(22.3, 19.4, 25.1), status="ok", informative_reads=9120, word="made-up word on thymus-type T")
    if lineage in ("T lineage", "myeloid"):
        t, kind = lineage == "T lineage", "t_map" if lineage == "T lineage" else "aml_map"
        spec = [row for row in read_table(REPO / "assets" / "report_tool_maps.tsv") if row["map"] == kind]
        x, y, rule = (next(row for row in spec if row["part"] == part) for part in ("axis_x", "axis_y", "rule"))
        codes = [row["key"].replace("*", "a code of none") for row in spec if row["part"] == "group"]
        points = []
        for i in range(120):
            point = [None, None, codes[i % len(codes)]]
            for axis, shift in ((x, 0), (y, 1)):
                low, high = float(axis["from"]), float(axis["to"])
                point[int(axis["at"]) - 1] = round(low + (high - low) * (0.5 + 0.42 * wave(1.3 * (i % len(codes)) + 2 * shift + 0.11 * wave(9.7 * i + shift))), 3)
            points.append(point)
        out["picture"] = {"kind": kind, "scores_available": True, "missing_reason": "", "points": points, "rule": f"Made-up rule at {rule['from']} percent stated blasts.",
                          x["key"]: 0.62 if t else -5.4, y["key"]: 0.31 if t else 1.2, **({x["spread"]: 0.04, y["spread"]: 0.12} if t else {})}
    return out


def signature_readings():
    """The rows the tool reads its signatures in, one of every kind: a place among the reference
    cases only, two cutoffs for each of two age groups that disagree, two cutoffs of a signature
    of regions that was read from the second alignment, one limit, neither word nor cutoff, and one not assessed at the level of the case."""
    def row(key, label, value, *readings, assessed=True, band="report", **more):
        return dict({"key": key, "label": label, "value": value, "text": "", "second_line": None, "note": None, "reference_line": None, "score_note": None, "coverage_flag_line": None,
                     "exception_line": None, "unscored_genes": [], "etp_lower_end": None, "etp_reading_short": None, "etp_reading_line": None, "etp_ref_n": None},
                    levels={"100": {"assessed": assessed, "band": band, "readings": list(readings)}, "50": {"assessed": False, "band": "MADEUP_NOT_FOR_THE_REPORT", "readings": []}}, **more)

    def read(group, word, low, high, share, n):
        return {"age_group": group, "reference": f"made-up {group or 'whole'} reference", "n_reference": n, "percentile": share, "word": word, "cut_low": low, "cut_high": high,
                "cut_words": "made-up middle and one made-up half either side"}
    return [
        row("MADEUP_SCORE_1", "Made-up signature 1", 0.9, read(None, None, None, None, 81.1, 90), text="Made-up signature 1: a made-up text of the tool."),
        row("MADEUP_SCORE_2", "Made-up signature 2", -2.5, read("adult", "low", -2.0, -1.2, 8.0, 300), read("pediatric", "indeterminate", -2.8, -1.6, 21.0, 120), band="caution", category_word="low | indeterminate",
            text="Made-up signature 2: low in one made-up age group.", note="A made-up limit of this signature.", reference_line="A made-up source"),
        row("MADEUP_REGIONS", "Made-up signature of regions", 0.52, read("adult", "high", 0.35, 0.5, 71.0, 300), text="Made-up signature of regions: high.", reference_line="Another made-up source",
            n_regions_with_read=7, n_regions_total=8, alignment_source="second_alignment", category_word="high"),
        row("MADEUP_LIMIT", "Made-up signature with one limit", 0.61, text="Made-up signature with one limit: at or above it.", etp_lower_end=0.4, etp_reading_short="0.61; resembles the made-up group",
            etp_reading_line="made-up lower end of the made-up group", etp_ref_n=40),
        row("MADEUP_OPEN", "Made-up signature without a cutoff", 1.25, read(None, None, None, None, 55.0, 90), text="Made-up signature without a cutoff: the tool gives no word."),
        row("MADEUP_LEVEL", "Made-up signature of another level", 0.2, assessed=False)]


def predicted_expression(lineage):
    """(what the tool compared with, its genes in the file of figures, the rows of its table),
    made up. As the tool does, only the myeloid lineage is compared: there a gene is judged
    or not, and marked or not; in any other no gene has a value of a comparison."""
    compared, genes, rows = lineage == "myeloid", [], []
    for number in range(1, 13):
        tpm = round(0.4 * number * number, 3)
        log2 = round(math.log2(tpm + 1), 4)
        judged, mean = compared and number % 4 != 0, 3.4 if number == 1 else 2.5
        z = round((log2 - mean) / 1.2, 4)
        marked = None if not judged or abs(z) < 2 else "Overexpressed" if z > 0 else "Underexpressed"
        rows.append(dict(zip(EXPRESSION_COLUMNS, (
            f"GENE{number}", f"{log2:.4f}", "0.2100", f"{tpm:.3f}", str(round(tpm * 14)),
            "nuclear_protein_coding" if number % 4 else "noncoding_rna", f"{tpm:.3f}", f"{log2:.4f}",
            "7.7777", f"{log2 - 7.7777:.4f}", f"{(log2 - 7.7777) / 1.2:.4f}", lineage if compared else "", "60" if compared else "",
            f"{mean:.6f}" if compared else "", f"{z:.6f}" if judged else "", "0.710000" if judged else "0.310000" if compared else "", str(judged)))))
        genes.append({"gene": f"GENE{number}", "l2": log2, "sd": 0.21, "ref": mean if judged else None, "z": z if judged else None, "abn": marked, "role": "MADEUP_NOT_FOR_THE_REPORT",
                      "status": "assessed" if judged else "not_assessed" if compared else "not_assessable", "lineage_used": lineage if compared else None, "lineage_level": 60 if compared else None,
                      "lineage_mean": mean if judged else None, "lineage_z": z if judged else None, "lineage_correlation": 0.71 if judged else None, "lineage_shown": judged})
    part = {"status": "assessed", "lineage": lineage, "level": 60, "n_cases": 1234, "bar": 0.6, "file": "made up", "sha256": "made up"} if compared else {"status": "not_assessable"}
    return part, genes, rows


def write_expression(folder, lineage):
    """The table of the predicted expression as the tool writes it, packed."""
    plain = folder / f"{CASE}.virtual_rnaseq_tpm.tsv"
    write_table(plain, EXPRESSION_COLUMNS, predicted_expression(lineage)[2])
    with open(plain, "rb") as fh, gzip.GzipFile(str(plain) + ".gz", "wb", mtime=0) as packed_:
        packed_.write(fh.read())
    plain.unlink()


def tool_figures(lineage="T lineage", panel="ok", stated=None, version="1"):
    """The file of figures of the multiome tool: made up by a formula, no case behind any
    value. It holds a signature the tool no longer shows, and a marker the report does
    not show; what the report must not take from it says so."""
    def wave(i, j, size):
        return size * math.sin(1.7 * i + 0.61 * j + 0.013 * i * j)
    n = 90
    genes = [f"GENE{i}" for i in range(1, 21)]
    means, sds = [round(3 + wave(i, 1, 2), 4) for i in range(20)], [round(1 + 0.02 * i, 4) for i in range(20)]
    scores = {key: [round(wave(c, turn, 1.4) + 0.004 * c, 4) for c in range(n)] for turn, key in enumerate(("MADEUP_SCORE_1", "MADEUP_SCORE_2"), 3)}
    cells = [max(-127, min(127, round(30 * (wave(i, c, 1.6) + (0.9 if i % 3 else -0.9) * scores["MADEUP_SCORE_1"][c])))) for i in range(20) for c in range(n)]
    signatures = {}
    for number, key in enumerate(scores):
        own = genes[number * 4:number * 4 + 12]
        signatures[key] = {
            "key": key, "label": f"Made-up signature {number + 1}", "applicable": True, "ref_lineage": "MADEUP_LINEAGE_1", "ref_n": n,
            "sample_score": (0.9, -2.5)[number], "sample_pct": (81.1, 0.0)[number], "cut_minus1_sd": -1.0, "cut_plus1_sd": 1.0,
            "genes": [{"gene": g, "weight": 1.0, "direction": "+" if i % 3 else "-", "sample_log2tpm1": None if i == 5 else round(means[genes.index(g)] + wave(i, 7, 2.4), 4)}
                      for i, g in enumerate(own)] + [{"gene": "GENE_NOT_IN_COHORT", "weight": 1.0, "direction": "-", "sample_log2tpm1": 1.0}]}
    regions = [f"MADEUP_REGION_{i}" for i in range(1, 9)]
    shares = [round(0.45 + wave(c, 11, 0.3), 4) for c in range(n)]
    signatures["MADEUP_REGIONS"] = {
        "key": "MADEUP_REGIONS", "label": "Made-up signature of regions", "kind": "jung84_regions", "applicable": True, "has_region_values": True,
        "ref_lineage": "MADEUP_LINEAGE_1", "ref_n": n, "sample_score": 0.52, "sample_pct": 66.7,
        "regions": [{"region_id": name, "gene": genes[i], "label": genes[i] + (" (R1)" if i == 2 else ""), "direction": "+" if i % 2 else "-",
                     "sample_value": None if i == 4 else round(0.5 + wave(i, 3, 0.45), 4), "has_read": i != 4} for i, name in enumerate(regions)],
        "jung84_ref": {"n_cases": n, "scores_f32_b64": packed("f", shares), "region_ids": regions, "beta_scale": 10000, "missing_sentinel": 65535,
                       "beta_u16_b64": packed("H", [65535 if (i * c) % 41 == 40 else round(10000 * (0.5 + wave(i, c, 0.45))) for i in range(8) for c in range(n)])}}
    signatures["MADEUP_OTHER"] = {"key": "MADEUP_OTHER", "label": "Made-up signature of another lineage", "applicable": False, "ref_lineage": "MADEUP_LINEAGE_2",
                                  "sample_score": 0.4, "sample_pct": 60.0, "genes": []}
    signatures[RETIRED] = dict(signatures["MADEUP_SCORE_1"], key=RETIRED, label="Made-up signature the tool no longer shows")
    left_out = not_shown()[0]
    tubes = [("stem", "Made-up group of plots 1", ((1, 2), (3, 2), (4, 2), (5, 2))), ("b", "Made-up group of plots 2", ((6, 2), (6, 7), (8, 7), (9, 10))),
             ("t", "Made-up group of plots 3", ((11, 12), (3, 5), (11, 0), (1, 12))), ("myeloid", "Made-up group of plots 4", ((4, 5), (10, 1)))]
    def named(i):
        return {"g": f"GENE{i}" if i else "GENE_NOT_SHOWN", "c": f"MARKER{i}" if i else left_out}
    gates = [{"id": tube, "baseLabel": label, "mapping": "made up", "gates": [
        {"id": f"{tube}_{n}", "gx": named(x)["g"], "cx": named(x)["c"], "gy": named(y)["g"], "cy": named(y)["c"], "title": "made up"} for n, (x, y) in enumerate(plots)]}
        for tube, label, plots in tubes]
    names = {}
    for tube in gates:
        for gate in tube["gates"]:
            names.setdefault(gate["gx"], gate["cx"])
            names.setdefault(gate["gy"], gate["cy"])
    markers = []
    for i, (gene, name) in enumerate(names.items()):
        value, bound = round(4 + wave(i, 2, 3.4), 2), round(3.2 + wave(i, 5, 0.8), 2)
        state = {2: "borderline", 4: "not for the lineage", 6: "no line", 8: "by method", 10: "no call"}.get(i)
        markers.append({
            "cd": name, "gene": gene, "sym": gene, "g7": f"Made-up group {i % 4 + 1}", "plot_genes": [gene], "sd": 0.35,
            "l2": round(bound + 0.3, 2) if state == "borderline" else None if state == "by method" else value, "nb": None if state == "no line" else bound, "biaxial_nb": None if state == "no line" else bound,
            "default_not_assessed": state == "not for the lineage", "not_assessed_by_method": state == "by method", "plot_axis_only": False, "is_entity_pointer": False,
            "summary_continuous_only": False, "no_line_reading": False, "no_call_allowed": state == "no call", "blast_level_used": "MADEUP_NOT_FOR_THE_REPORT",
            "ref_q": {"gene": gene, "q10": 0.6, "q25": 1.4, "q50": round(3 + wave(i, 1, 1), 2), "q75": 5.6, "q90": 7.1}})
    ellipses = {gene: {"b": [-0.8, 10.4], "lin": {name: [round(4.5 + wave(i, j, 3), 2), round(1 + 0.1 * j, 2)] for j, name in enumerate(("AML", "BALL", "TALL", "MPAL"))}}
                for i, gene in enumerate(names)}
    codes = [i % 3 for i in range(150)]
    places = [round(100 * (2.2 * math.cos(2.1 * code + plane) * (1 if axis else -1) + wave(i, 3 * plane + axis, 0.8)))
              for i, code in enumerate(codes) for plane in range(3) for axis in range(2)]
    territories = [{"idx": k, "name": f"Made-up group of cases {k + 1}", "short": f"Group {k + 1}", "color": colour, "edge": colour, "n": 50, "noLabel": k == 2}
                   for k, colour in enumerate(("#b45309", "#0284c7", "#7c3aed"))]
    planes = [f"plane{k}" for k in (1, 2, 3)]
    compared, expr, _rows = predicted_expression(lineage)
    listed = [{"key": key, "label": label} for key, label in SIGNATURE_LABELS.items()] + [
        {"key": key, "label": sig["label"] + ", as shown"} for key, sig in signatures.items() if key != RETIRED]
    return {
        "format": "sparsh_multiome_figures", "formatVersion": version, "packageVersion": "0.7.0", "expression_reference": compared, "expr": expr, "modelLabel": "MADEUP_MODEL", "genomeBuild": "made-up reference",
        "gates": {"tubes": gates, "ellipseSd": 1.3, "axisRange": "made up", "line": "made up"}, "mapEncoding": "made up",
        "signature_rows": {"all_rows": listed, "rows": signature_readings(), "default_state": "not set", "input_line": "",
                           "not_assessed": [{"key": "MADEUP_OTHER", "label": "Made-up signature of another lineage", "reading": "not read in this made-up lineage"}], "default_hidden_rows": [], "stated_blast_pct": stated},
        "hotspot_reads": {"MADEUP_SITE_1": "MADEUP_NOT_FOR_THE_REPORT"}, "marrowPanel": marrow_panel(lineage, panel),
        "sample": {"qc": {"passed": True}, "gateLineage": {"gate_lineage": lineage, "gate_lineage_source": "made up", "gate_lineage_probability": 0.97}, "markerRule": "made up", "blastLevelUsed": "MADEUP_NOT_FOR_THE_REPORT"},
        "sig_detail": {"sample_id": CASE, "eff_lineage": "MADEUP_LINEAGE_1", "signatures": signatures, "cohorts": {"MADEUP_LINEAGE_1": {
            "n_cases": n, "genes": genes, "gene_means": means, "gene_sds": sds, "z_scale": 30.0, "z_int8_b64": packed("b", cells),
            "sig_scores_f32_b64": {key: packed("f", held) for key, held in scores.items()}}}},
        "vipt": markers, "ellipses": ellipses,
        "vip_ref_map": {
            "nRef": len(codes), "coordsI16B64": packed("h", places), "codesU8B64": base64.b64encode(bytes(codes)).decode(), "territories": territories,
            "ellipses": {plane: [{"idx": k, "cx": round(-2.2 * math.cos(2.1 * k + p), 2), "cy": round(2.2 * math.cos(2.1 * k + p), 2), "rx": 1.1, "ry": 0.9, "ang": 20 * k} for k in range(3)]
                         for p, plane in enumerate(planes)},
            "planesMeta": [{"id": plane, "title": f"Made-up plane {k + 1}", "xLabel": "Made-up axis 1", "yLabel": "Made-up axis 2", "xLim": [-4, 4], "yLim": [-4, 4],
                            "focusIdx": [0, 1, 2] if k != 1 else [0, 1]} for k, plane in enumerate(planes)]},
        "vip_placement": {"available": True, "qcFailed": False, "withheldLowBlast": False, "statedBlastPct": stated, "planes": {plane: [0.8 - k, 1.1] for k, plane in enumerate(planes)},
                          "planeDisplay": {plane: {"muted": k == 2} for k, plane in enumerate(planes)}}}


def make_methylation(work, python):
    """The two methylation classifiers of the case, laid out as the two
    add-on steps publish them. The status row of each is written by the
    pipeline's own script (bin/addon_status.py), with the options its step
    gives it, from a made-up summary in the layout of the tool's. The class
    tables, the markers and the page of each tool are written here. Cells
    are left empty where the tools leave them empty: the report shows a
    tool's table as the tool wrote it. Returns the number of status rows."""
    made = "constructed example: this page is made up; no tool wrote it and no patient is behind it"
    config = (REPO / "nextflow.config").read_text()
    note = re.search(r"addon_use_note\s*=\s*'([^']+)'", config)
    if not note:
        raise SystemExit("make_report_example: nextflow.config does not state addon_use_note")
    scratch = work / "methylation"
    scratch.mkdir()
    gate = scratch / "gate.tsv"
    gate.write_text("sample\tstatus\treads_examined\treads_with_modified_bases\tfraction\t"
                    "modifications\trequired_base\n"
                    f"{CASE}\tassessed\t2000\t1980\t0.9900\tC+h,C+m\tC\n")
    probabilities = dict(zip(CLASSIFIER_CLASSES, ("0.91200", "0.05100", "0.02400", "0.01300")))
    classifier = dict(
        sample=CASE, n_columns=12000, n_matched=11040, n_observed=11040, coverage_pct="92.00000",
        n_repeated_probes=12, prediction=CLASSIFIER_CLASSES[0], confidence=probabilities[CLASSIFIER_CLASSES[0]],
        top2_class=CLASSIFIER_CLASSES[1], top2_prob=probabilities[CLASSIFIER_CLASSES[1]],
        top3_class=CLASSIFIER_CLASSES[2], top3_prob=probabilities[CLASSIFIER_CLASSES[2]],
        callable="True", note=".", family="MADEUP_FAMILY_1", family_prob="0.96300",
        lineage="MADEUP_LINEAGE_1", lineage_prob="0.99100", reported_call=CLASSIFIER_CLASSES[0],
        reported_level="subtype", **{f"prob_{name}": value for name, value in probabilities.items()})
    multiome_row = dict(
        sample=CASE, family="MADEUP_FAMILY_1", lineage="MADEUP_LINEAGE_1", probability="0.9480",
        reporting_tier="MADEUP_TIER_FAMILY", sub_predictions="MADEUP_CLASS_E:0.5210;MADEUP_CLASS_F:0.3890",
        cpg_coverage_fraction="0.9810", stated_blast_pct="", marker_flag="none")
    multiome_row["class"] = ""   # the tool reports the family here, and leaves the class empty
    summaries = {
        "sparsh": {"check": {"passed": True, "message": "the reads cover 92.0 per cent of the model's sites"},
                   "row": classifier, "also": {"run": {"model_name": "MADEUP_MODEL_1"}}},
        "sparsh_multiome": {
            "qc": {"qc_gate": {"passed": True, "message": "made-up check: enough sites covered"},
                   "genome_build": "made-up reference"},
            "step4_class_call_row": multiome_row,
            "clinical_signatures": {"consensus_diagnosis": {
                "consensus_call": "MADEUP_FAMILY_1", "consensus_confidence": 0.948,
                "concordance_tier": "single modality"}},
            "gate_lineage": "MADEUP_LINEAGE_1",
            "methylation_reader": {"route": "modkit", "pileup_settings_verified": True}},
    }
    options = {
        "sparsh": "made up: the tool's step scripts, its copy number step not called",
        "sparsh_multiome": "made up: the tool's own ploidy fit and allele scan skipped; the "
                           "predictions of the classifier handed to the tool; the tool's own extraction "
                           "from the reads aligned to the classifier's reference; stated to the tool: "
                           "nothing; not stated: blast percentage, age in years",
    }
    for addon, (module, page, where) in ADDON_FOLDERS.items():
        top = work / "published" / "addons" / addon / CASE
        folder = top / f"{CASE}.{addon}" / (CASE if where == "sample" else "")
        folder.mkdir(parents=True)
        summary = folder / f"{CASE}.summary.json"
        summary.write_text(json.dumps(summaries[addon], indent=1, sort_keys=True) + "\n")
        status = top / f"{CASE}.{addon}.status.tsv"
        run([python, str(REPO / "bin" / "addon_status.py"), "--sample", CASE, "--addon", addon,
             "--gate", str(gate), "--summary", str(summary), *status_options(module),
             "--tool-version", "made-up tool 0.0.0", "--tool-state", "made up: no clone was run",
             "--resources-state", "made up: no weights were read", "--tool-options", options[addon],
             "--use-note", note.group(1), "--out", str(status)],
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        # The multiome tool writes a page of the batch beside the folder of the
        # sample; the page of the sample links it and it links that page back.
        batch = (f"../{CASE}_batch_report.html", "Made-up link to the page of the batch") if where == "sample" else None
        shown = tool_page(f"Made-up page of the add-on {addon}", [made, "The report shows this page whole, in a frame of the tab."], batch)
        if batch:                     # the page carries values as well, which the report does not read
            shown = shown.replace("</body>", f"<script>window.__REPORT_DATA = {json.dumps({'sample': {'qc': {'passed': True}}, 'vipt': 'MADEUP_NOT_FOR_THE_REPORT'})};</script></body>")
            (folder / f"{CASE}.figures.json").write_text(json.dumps(tool_figures(), sort_keys=True, ensure_ascii=False))
        (folder / f"{CASE}.{page}.html").write_text(shown)
        if batch:
            (folder.parent / f"{CASE}_batch_report.html").write_text(tool_page(
                f"Made-up page of the batch of the add-on {addon}", [made, "The batch is the one sample of the sheet."],
                (f"{CASE}/{CASE}.{page}.html", "Made-up link to the page of the sample")))
        (folder / f"{CASE}.{page}.pages.tsv").write_text(
            f"file\trow\tpage\n{status.name}\t1\t{CASE}.{page}.html\n")
    out = work / "published" / "addons"
    write_table(out / "sparsh" / CASE / f"{CASE}.sparsh" / f"{CASE}.class_call.tsv",
                CLASSIFIER_COLUMNS, [classifier])
    multiome = out / "sparsh_multiome" / CASE / f"{CASE}.sparsh_multiome" / CASE
    write_table(multiome / f"{CASE}.class_call.tsv", MULTIOME_CLASS_COLUMNS, [multiome_row])
    rows = []
    for marker, gene, value, level, bound, reference in MARKERS + ((not_shown()[0], "GENE9", "1.250", "MADEUP_LINEAGE_1", "0.900", "MADEUP_COHORT_1"),):
        row = dict.fromkeys(MARKER_COLUMNS, "")
        row.update(sample=CASE, marker=marker, gene=gene, predicted_value=value, level_used=level,
                   negative_bound=bound, negative_reference=reference)
        rows.append(row)
    write_table(multiome / f"{CASE}.markers.tsv", MARKER_COLUMNS, rows)
    rows = []
    for signature, status, value, reference, percentile, word in SIGNATURES:
        row = dict.fromkeys(SIGNATURE_COLUMNS, "")
        row.update(sample=CASE, signature=signature, gate_lineage="MADEUP_LINEAGE_1", status=status, value=value,
                   reference_used=reference, percentile=percentile, category_word=word, level="not stated",
                   row_marked="no" if value else "", diluted_status="not assessed")
        rows.append(row)
    write_table(multiome.parent / "cohort_signature_rows.tsv", SIGNATURE_COLUMNS, rows)
    write_expression(multiome, "T lineage")
    # The outside classifiers of the multiome tool: made-up answers in the
    # files and columns the classifiers write, read by the pipeline's script.
    answers = multiome.parent / "classifiers"
    answers.mkdir()
    for name, row in OUTSIDE_ANSWERS.items():
        write_table(answers / name, list(row), [row])
    (answers / "r_classifiers_status.json").write_text(json.dumps(
        {"AMLmapR": "completed", "ALLCatchR2": "completed", "MD_ALL": "not run: made-up reason"}) + "\n")
    shown = scratch / "summary.json"
    shown.write_text(json.dumps({"r_classifier_calls": {"ALLCatchR2_Lineage": "made up", "ALLCatchR2_BALL": "made up"}}))
    run([python, str(REPO / "bin" / "outside_classifiers.py"), "--case", CASE, "--folder", str(multiome.parent),
         "--summary", str(shown), "--table", str(REPO / "assets" / "multiome_outside_classifiers.tsv"),
         "--use-note", note.group(1), "--out",
         str(out / "sparsh_multiome" / CASE / f"{CASE}.outside_classifiers.tsv")],
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    shutil.rmtree(answers)
    shutil.rmtree(scratch)
    return len(ADDON_FOLDERS)


# ---------------------------------------------------------------- the quality
# control of the made-up case, and what its run published.

QUALITY_SEED = 20261227
QUALITY_REGIONS = 90
QUALITY_RULES = REPO / "assets" / "qc_figures_rules.tsv"
# Made-up depths of some regions: three below the threshold of 15 side by side,
# one far above the rest.
QUALITY_LEVELS = {"REGION31": 12.0, "REGION32": 9.0, "REGION33": 13.5, "REGION60": 260.0}
QUALITY_PANEL_REVISION = "made-up revision 2"
SHEET_VALUES = {"sample_id": CASE, "panel": PANEL, "notes": "made-up case", "sex": "male",
                "enrichment_bed_md5": "00000000", "enrichment_bed": "made_up_targets.bed"}


def make_quality(work, python):
    """The quality tables of the case: made up, but for the row of the
    sample sheet, which the pipeline's own script writes. No blast
    percentage and no age is stated."""
    rng = random.Random(QUALITY_SEED)
    published = work / "published"
    qc = published / "t2t" / "qc" / CASE
    sheet = published / "pipeline_info" / "cases" / CASE / f"{CASE}.sample_sheet.tsv"
    sheet.parent.mkdir(parents=True, exist_ok=True)
    run([python, str(REPO / "bin" / "sample_sheet_row.py"), "--case", CASE,
         "--columns", str(REPO / "assets" / "sample_sheet_columns.tsv"),
         *[part for column, value in SHEET_VALUES.items() for part in ("--value", f"{column}={value}")],
         "--out", str(sheet)])

    # The depth of every base of every made-up region, the reads of the panel
    # and those of the whole run are made up here; the figures and the tables
    # of the pictures are counted from them by the pipeline's own script.
    scratch = work / "quality"
    scratch.mkdir()
    names = [f"GENE{n}" for n in range(1, 9)] + [f"{'GENE' if 11 <= n <= 23 else 'REGION'}{n}" for n in range(9, QUALITY_REGIONS + 1)]
    top = int(next(line.split("\t")[1] for line in QUALITY_RULES.read_text().splitlines()
                   if line.startswith("depth_count_max\t")))
    levels = {**{n: rng.uniform(26, 44) for n in names}, **QUALITY_LEVELS}
    regions, counts = [], [["#chrom", "start", "end", "region"] + [f"{d}X" for d in range(1, top + 1)]]
    for number, name in enumerate(names):
        contig, length = CONTIGS[number * len(CONTIGS) // len(names)]
        start = 500 + (number * 1700) % (length - 4000)
        span = 1200 + 100 * (number % 9)
        depth = [max(0, round(rng.gauss(levels[name], 0.12 * levels[name]))) for _ in range(span)]
        at_least = [0] * (top + 2)
        for d in depth:
            at_least[min(d, top)] += 1
        for d in range(top - 1, -1, -1):
            at_least[d] += at_least[d + 1]
        regions.append(dict(region=name, chrom=contig, start=start, end=start + span, span_bp=span,
                            mean_depth=round(sum(depth) / span, 2), pct_ge_15x=round(100 * at_least[15] / span, 1)))
        counts.append([contig, start, start + span, name] + at_least[1:top + 1])
    write_table(qc / f"{CASE}.region_coverage.tsv", list(regions[0]), regions)
    with gzip.open(scratch / "counts.bed.gz", "wt") as fh:
        fh.writelines("\t".join(map(str, row)) + "\n" for row in counts)
    # reads on the panel: most of the size of a fragment, some cut short
    on_panel = [round(rng.lognormvariate(8.5, 0.55)) for _ in range(3400)] \
        + [round(rng.lognormvariate(6.3, 0.25)) for _ in range(600)] + [61_000, 42]
    with gzip.open(scratch / "reads.tsv.gz", "wt") as fh:
        fh.write("length\tq_mean_error\tend_reason\n")
        fh.writelines(f"{length}\t{rng.gauss(20.5, 2.6):.2f}\t.\n" for length in on_panel)
    whole = on_panel + [round(rng.lognormvariate(6.3, 0.25)) for _ in range(40_000)]
    each = collections.Counter(whole)
    (scratch / "stats.txt").write_text(
        f"SN\tsequences:\t{len(whole)}\nSN\ttotal length:\t{sum(whole)}\n"
        + "".join(f"RL\t{length}\t{each[length]}\n" for length in sorted(each)))

    sex = dict(sample=CASE, sex="male", sex_source="sheet", x_copies=1, y_copies=1, x_chromosome="chrX",
               y_chromosome="chrY", sex_from_depth="male", x_to_autosome="0.512", y_to_autosome="0.397",
               autosomal_reads=48211, measured_on="made-up alignment",
               statement="male from the sample sheet; depth reads male (made-up figures)")
    write_table(qc / f"{CASE}.sample_sex.tsv", list(sex), [sex], notes=("made up",))
    read = dict(sample=CASE, against_normals="the same",
                statement="basecalled as the normals were; software: minknow 0.0.2 here, minknow 0.0.1 in the normals",
                basecall_model="made_up_model@v0.0.0", modified_model="made_up_model@v0.0.0_5mCG_5hmCG@v0", software="minknow 0.0.2",
                kit="not named in the files", flow_cell_type="not named in the files",
                reference="24 sequences from chr1, 3,100,000,000 bases", target_file="not named in the files", files=24, normals=3)
    write_table(qc / f"{CASE}.basecalling.tsv", list(read), [read])

    common = dict(sample=CASE, sex_followed="male", sex_followed_source="sheet")
    readings = [dict(common, reading=reading, measured_on=on, value=value, limit=limit, shows=shows, fits_sex=fits,
                     against_sex_followed=against, reading_followed="no", value_from="made up", limit_from="made up")
                for reading, on, value, limit, shows, fits, against in (
                    ("depth of Y", "made-up alignment", "0.397", "male from 0.15", "Y is present", "male", "agrees"),
                    ("depth of X", "made-up alignment", "0.512", "one copy below 0.75", "one copy of X", "male",
                     "agrees"),
                    ("heterozygous sites on X", REFERENCE, "0.14", "two parents from 0.10", "two parents' X", "female",
                     "disagrees"))]
    write_table(qc / f"{CASE}.sample_sex_readings.tsv", list(readings[0]), readings)

    status = dict(sample=CASE, panel=PANEL, enrichment_bed_md5="00000000", enrichment_bed_file="made_up_targets.bed",
                  enrichment_revision=QUALITY_PANEL_REVISION, enrichment_reference="made-up", analysis_mode="restricted",
                  added_targets="not assessed", focal_copy_number_added_intervals="not called", depth_check="agrees",
                  depth_ratio_added="0.1420", depth_ratio_off_panel="0.1100", depth_check_input="made-up alignment",
                  depth_check_note="", minknow_report_check="not_supplied", sheet_bed_name="made_up_targets.bed",
                  note="made up")
    write_table(qc / f"{CASE}.enrichment_status.tsv", list(status), [status])
    depth = dict(sample=CASE, declared_md5="00000000", expected="not enriched", measured="not enriched",
                 agreement="agrees", ratio_added="0.1420", ratio_off_panel="0.1100", median_depth_added="4.61",
                 median_depth_panel="32.46", median_depth_panel_other_size="33.10", median_depth_off_panel="3.57",
                 n_added=2, n_panel=QUALITY_REGIONS - 2, n_off_panel=6, size_range_bp="2000-2000", enriched_min="0.5",
                 not_enriched_max="0.25", n_bam=1, note="")
    write_table(qc / f"{CASE}.enrichment_depth.tsv", list(depth), [depth])
    write_table(qc / f"{CASE}.minknow_report_bed.tsv",
                "sample report bed_names_in_report expected_name agreement note".split(),
                [dict(sample=CASE, report="", bed_names_in_report="", expected_name="made_up_targets.bed",
                      agreement="not_supplied", note="")])
    run([python, str(REPO / "bin" / "qc_figures.py"), "--case", CASE, "--regions", str(qc / f"{CASE}.region_coverage.tsv"),
         "--depth-counts", str(scratch / "counts.bed.gz"), "--reads", str(scratch / "reads.tsv.gz"),
         "--run-stats", str(scratch / "stats.txt"), "--enrichment", str(qc / f"{CASE}.enrichment_depth.tsv"),
         "--rules", str(QUALITY_RULES), "--threshold", "15", "--out-dir", str(qc)],
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    shutil.rmtree(scratch)
    intervals = [{"class": kind, "chrom": r["chrom"], "start": r["start"], "end": r["end"], "name": r["region"],
                  "length": 2000, "mean_depth": r["mean_depth"]}
                 for kind, r in [("panel", r) for r in regions[2:]]]
    intervals += [{"class": kind, "chrom": "ctgC", "start": 500 + 300 * k, "end": 700 + 300 * k, "name": name,
                   "length": 200, "mean_depth": value}
                  for k, (kind, name, value) in enumerate((("added", "TARGET1", 4.4), ("added", "TARGET2", 4.82),
                                                           ("off_panel", "off_1", 3.5), ("off_panel", "off_2", 3.64)))]
    write_table(qc / f"{CASE}.enrichment_depth_intervals.tsv", list(intervals[0]), intervals)
    write_table(qc / f"{CASE}.not_assessed.tsv", "sample category name chrom start end reason".split(),
                [dict(sample=CASE, category="made-up target", name=name, chrom="ctgC", start=start, end=start + 200,
                      reason="the target file the sample was enriched with does not hold it")
                 for name, start in (("TARGET1", 500), ("TARGET2", 800), ("ARRAY_REGION", 1100))])
    window = dict(window="made-up window (GENE9)", statistic="depth of the window over that of the control intervals",
                  reading_rule="made up", off_target_figure="3.57")
    write_table(qc / f"{CASE}.xy_window_qc.tsv",
                "sample test window statistic value rejected_below accepted_above reading reading_rule "
                "window_figure on_target_figure off_target_figure".split(),
                [dict(window, sample=CASE, test="depth", value="0.98", rejected_below="0.4", accepted_above="0.7",
                      reading="kept", window_figure="31.8", on_target_figure="32.46"),
                 dict(window, sample=CASE, test="read_length", statistic="mean read length of the window over that of the "
                      "control intervals", value="1.01", rejected_below="0.5", accepted_above="0.8", reading="kept",
                      window_figure="4777", on_target_figure="4730", off_target_figure="410")])

    info = published / "pipeline_info"
    write_table(info / "software_versions.tsv", "step step_path tool version".split(),
                [dict(step=step, step_path=path, tool=tool, version=version) for step, path, tool, version in (
                    ("pipeline", "pipeline", "leukemia_awgs", "constructed example"),
                    ("pipeline", "pipeline", "Nextflow", "not run"),
                    ("pipeline", "pipeline", "pipeline commit", "not run"),
                    ("MADE_UP_STEP", "MADE_UP:MADE_UP_STEP", "made_up_tool", "1.0"))])
    write_table(info / "panel_consistency" / f"{PANEL}.panel_consistency.tsv",
                "panel check item status detail reason".split(),
                [dict(panel=PANEL, check="not_analysed", item="TARGET1", status="accepted",
                      detail="on one reference and not on the other", reason="made up")])
    write_table(info / "code_symbols" / "code_symbols.tsv", "file line kind symbol status class phase text".split(),
                [dict(file="made/up/file.py", line=1, kind="gene_symbol", symbol="GENE1", status="accepted",
                      phase="none", text="made up", **{"class": "display_text"})])
    return len(regions)


def make_checks(work):
    """The checks of the made-up run, one row for each status a check can
    have, and the list of the files that are there."""
    published = work / "published"
    folder = published / "pipeline_info" / "checks" / CASE
    tabs = report_inputs.load_tabs(str(work / "assets" / "report_tabs.tsv"))
    kinds = report_inputs.load(str(work / "assets" / "report_inputs.tsv"), [t["tab"] for t in tabs])
    there = sorted(p for p in published.rglob("*") if p.is_file())
    files, held = [], {}
    for path in there:
        rel = str(path.relative_to(published))
        kind = next((row for row in kinds if report_inputs.matches(row, rel, sample=CASE, panel=PANEL)), None)
        if kind:
            held.setdefault(kind["kind"], []).append(rel)
        files.append(dict(path=rel, kind=kind["kind"] if kind else "no kind",
                          scope="the run" if kind and kind["scope"] == "run" else "this case",
                          step=" or ".join(report_inputs.steps_of(kind)) if kind else "not stated", bytes=path.stat().st_size,
                          what=kind["what"] if kind else "no kind of the table of files describes this path"))
    write_table(folder / f"{CASE}.published_files.tsv", "path kind scope step bytes what".split(), files)

    def row(check, status, detail, scope="this case", step="not applicable", reading=".", count=".", path="."):
        return dict(check=check, scope=scope, step=step, status=status, reading=reading, files=count, detail=detail,
                    path=path)
    checks = [row("pipeline_commit", "failed", "no commit is known: this case is made up and no pipeline was run",
                  scope="the run", step="COLLECT_VERSIONS", reading="the run")]
    for kind in kinds:
        scope = "the run" if kind["scope"] == "run" else "this case"
        step = " or ".join(report_inputs.steps_of(kind))
        where = kind["path"].replace("{id}", CASE).replace("{panel}", PANEL)
        if kind["kind"] in held:
            count = len(held[kind["kind"]])
            checks.append(row(kind["kind"], "passed", f"{count} file{'s' if count > 1 else ''}", scope, step, ".",
                              count, where))
        elif kind["required"] == "no":
            checks.append(row(kind["kind"], "nothing written", "the step writes it only where it has something to write",
                              scope, step, ".", 0, where))
        else:
            checks.append(row(kind["kind"], "not expected", "not part of the constructed example", scope, step, ".",
                              0, where))
    checks.append(row("files_no_kind_describes", "passed", "every file of the case is of a kind of the table", count=0))
    write_table(folder / f"{CASE}.pipeline_checks.tsv",
                "check scope step status reading files detail path".split(), checks)
    return len(checks), len(files)


def collect_inputs(work):
    """The inputs file of the builder: every published file with the kind
    assets/report_inputs.tsv gives it, by its path from --work."""
    published = work / "published"
    tabs = report_inputs.load_tabs(str(work / "assets" / "report_tabs.tsv"))
    kinds = report_inputs.load(str(work / "assets" / "report_inputs.tsv"),
                               [t["tab"] for t in tabs])
    files = sorted(str(p.relative_to(published)) for p in published.rglob("*")
                   if p.is_file())
    lines = []
    for row in kinds:
        for rel in files:
            if report_inputs.matches(row, rel, sample=CASE, panel=PANEL):
                lines.append(f"{row['kind']}\tpublished/{rel}\n")
    (work / "inputs.tsv").write_text("kind\tpath\n" + "".join(lines))
    return len(lines)


# The files of the pipeline's rules that the builder is handed, by the name
# of the parameter or of the panel key that names each in a run: with them
# it works out, for every hypothesis of the copy number fit, the columns of
# the copy state that follow the hypothesis the reader chooses. The example
# carries a copy of each (rules/), so that its report can be checked again.
RULE_FILES = {"copy_number_cytobands": "hg38_cytobands_ucsc.bed",
              "copy_state_columns": "copy_state_columns.tsv",
              "copy_number_rules": "copy_number_rules.tsv",
              "karyotype_sex_complement": "karyotype_sex_complement.tsv"}
# The tiers of the single-gene lesions: the genes are the example's own (MADE_LESIONS).
LESION_FILES = {"lesion_targets": f"{PANEL}_lesion_targets.tsv"}
MADE_LESIONS = [("gene", "label", "tier"), ("GENE3", "GENE3-del", "risk"), ("GENE13", "GENE13-del", "actionable")]
# A gene the made-up run cannot read as a whole, with made-up words.
PARTLY_FILES = {"partly_covered_genes": f"{PANEL}_partly_covered_genes.tsv"}
MADE_PARTLY = [("gene", "words", "basis"),
               ("GENE4", "Made up: the reference lacks a piece of GENE4 with its last two exons, so no read of them is selected. No finding here "
                         "does not mean no change.", "made up for this example")]
INTERVAL_FILES = {"cytoband_bed_t2t": f"{PANEL}_t2t_cytobands.bed",
                  "hg38": f"{PANEL}_copy_number_intervals.bed",
                  "t2t_chr": f"{PANEL}_t2t_intervals.bed",
                  "gene_model_t2t": f"{PANEL}_gene_model_t2t.bed",
                  "transcript_exons_hg38": f"{PANEL}_transcript_exons_hg38.tsv",
                  "transcript_exons_t2t": f"{PANEL}_transcript_exons_t2t.tsv",
                  PGX_INTERVALS_KEY: f"{PANEL}_pgx_genes_hg38.bed"}


def rule_file_arguments():
    out = []
    for name, file in list(RULE_FILES.items()) + list(LESION_FILES.items()) + list(PARTLY_FILES.items()) + list(INTERVAL_FILES.items()):
        out += ["--rule-file", f"{name}=rules/{file}"]
    return out


def run_state_arguments(work):
    """What the step of the pipeline tells the builder of the run: for each
    condition of the inputs table (column expected) whether it holds. The
    example is of a run in which every step ran, so each condition holds
    as the table asks for it; where one kind of file asks for a parameter that
    is on and another for one that is off, as the kinds it has a file of ask."""
    stated, asked = {}, []
    there = {line.split("\t")[0] for line in (work / "inputs.tsv").read_text().splitlines()}
    with open(work / "assets" / "report_inputs.tsv") as fh:
        lines = [line.rstrip("\n").split("\t") for line in fh if line.strip() and not line.startswith("#")]
    at = lines[0].index("expected")
    for with_file in (True, False):
        asked += [(with_file, *one) for cells in lines[1:] if (cells[0] in there) == with_file for one in report_inputs.parse_expected(cells[at])]
    for with_file, what, name, wanted in asked:
        value = "yes" if what == "panel" else ("on" if wanted else "off")
        if stated.setdefault(f"{what}:{name}", value) != value and with_file:
            raise SystemExit(f"make_report_example: {what} {name} is asked for both on and "
                             f"off in report_inputs.tsv: no one run meets every condition")
    return [part for name in sorted(stated) for part in ("--run-state", f"{name}={stated[name]}")]


# The entries of the made-up panel: the virtual panels, the uses, and the change that is
# highlighted.
MADE_GENES = [
    ("GENE1", "Lymphoid leukemia|B-lymphoblastic|Germline", "rearranged|germline", "none"),
    ("GENE2", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic", "mutated|lost or gained", "gain"),
    ("GENE3", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic|MDS/MPN", "mutated|lost or gained", "loss"),
    ("GENE4", "Lymphoma|Germline", "mutated|lost or gained|germline", "loss"),
    ("GENE5", "Lymphoid leukemia|B-lymphoblastic", "rearranged", "none"),
    ("GENE6", "Lymphoma", "mutated|lost or gained", "gain"),
    ("GENE7", "Lymphoid leukemia|B-lymphoblastic|T-lymphoblastic|Lymphoma", "mutated|lost or gained", "loss"),
    ("GENE8", "Myeloid leukemia", "mutated|rearranged", "none"),
    ("GENE11", "Lymphoid leukemia|B-lymphoblastic|Lymphoma", "mutated|lost or gained", "loss"),
    ("GENE12", "Lymphoid leukemia|B-lymphoblastic", "rearranged", "none"),
    ("GENE13", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic|Germline|Therapy resistance", "mutated|lost or gained|germline", "loss"),
    ("GENE14", "Lymphoid leukemia|B-lymphoblastic|Therapy resistance", "mutated|lost or gained", "gain"),
    ("GENE15", "Lymphoid leukemia|B-lymphoblastic", "mutated|lost or gained", "loss"),
    ("GENE16", "Other", "drug response", "none"),
    ("GENE17", "Myeloid leukemia", "mutated|lost or gained", "gain"),
    ("GENE18", "Myeloid leukemia|MDS/MPN", "mutated", "none"),
    ("GENE19", "Other", "drug response", "none"),
    ("GENE20", "Lymphoid leukemia|B-lymphoblastic|T-lymphoblastic|Lymphoma|Myeloma", "mutated|lost or gained", "loss"),
    ("GENE21", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic", "mutated|lost or gained", "gain"),
    ("GENE22", "Lymphoma|Therapy resistance", "mutated|lost or gained", "gain"),
    ("GENE23", "Lymphoid leukemia|B-lymphoblastic|Germline", "mutated|lost or gained|germline", "loss|gain"),
    ("GENE24", "Myeloid leukemia|MDS/MPN", "mutated|lost or gained", "loss"),
    ("ARRAY_REGION", "Other", "none", "none")]

# The asset tables whose rows name genes or lesions of the real panel. The example
# has genes of its own, so it is built with rows of its own in their place: the
# same columns, made-up content.
MADE_ASSETS = {
    "report_classifier_gaps.tsv": [
        ("classifier", "lesion", "table", "where", "at_least", "only_where", "basis"),
        ("sparsh", "a made-up lesion of GENE1", "rearrangement_events", "side_a_name ~ GENE1", 1, "none", "made up"),
        ("sparsh", "a made-up lesion of chromosome 5", "cn_changes", "change ~ del(5q", 1, "class_call ~ MADEUP", "made up"),
        ("sparsh", "a made-up lesion that is not found", "rearrangement_events", "side_a_name ~ NO_SUCH_GENE", 1, "none", "made up"),
        ("sparsh_multiome", "a made-up lesion found once and asked for twice", "cn_changes", "change = +8", 2, "none", "made up")],
    # The virtual panels and the uses are those of the report; the genes are the example's.
    # A gene marked for a loss lies on the one X of a man, one where both copies are of one
    # parent: neither is a driver.
    "panel_virtual_panels.tsv": [("gene", "virtual_panels", "used_for")] + [row[:3] for row in MADE_GENES],
    "report_gene_groups.tsv": [("gene", "highlight", "highlight_basis", "loss_words")] + [
        (row[0], row[3], "none" if row[3] == "none" else "made up", "Loss of a made-up treatment target" if row[0] == "GENE24" else "none") for row in MADE_GENES],
    "report_therapy_markers.tsv": [
        ("group", "gene", "therapy", "direction", "lesion"),
        ("Therapy resistance", "GENE13", "a made-up drug", "resistance", "a made-up mutation or deletion"),
        ("Therapy resistance", "GENE13", "another made-up drug", "inferior outcome", "a made-up deletion"),
        ("Therapy resistance", "GENE14", "a made-up drug", "target", "a made-up duplication"),
        ("Therapy resistance", "GENE22", "a made-up inhibitor", "resistance", "a made-up mutation")],
}


def made_assets(work):
    """Writes the example's own rows over the asset tables that name genes."""
    for name, rows in MADE_ASSETS.items():
        (work / "assets" / name).write_text(
            "# made up for the constructed example\n" + "\n".join("\t".join(str(c) for c in row) for row in rows) + "\n")


def build_report(work, python):
    """Built in one folder, moved, and checked where it was moved to, as
    the step of the pipeline does. Returns what the check said."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    made_assets(work)
    for file in RULE_FILES.values():
        shutil.copyfile(REPO / "assets" / file, work / "rules" / file)
    common = ["--inputs", "inputs.tsv", "--assets", "assets",
              "--vendor", str(REPO / "assets" / "vendor"), *rule_file_arguments()]
    run([python, str(REPO / "bin" / "report_builder" / "build_report.py"),
         "--case", CASE, "--panel", PANEL, *common,
         "--state", f"reference_t2t={REFERENCE}",
         "--state", f"reference_hg38={REFERENCE}", *run_state_arguments(work),
         "--published", "../published/",
         "--outdir", f"built_here/{CASE}"], cwd=work, env=env)
    shutil.move(str(work / "built_here" / CASE), str(work / "report"))
    (work / "built_here").rmdir()
    done = run([python, str(REPO / "bin" / "check_report_interactive.py"),
                "--case-report", "report", *common, "--case", CASE], cwd=work, env=env)
    said = done.stdout.decode("utf-8", "replace")
    (work / "report_check.txt").write_text(said)
    return said.splitlines()[0] if said else "the check said nothing"


# A path of the machine the example was made on: nothing of the zip may hold
# one, read as it is or with what a page carries packed (igv-reports packs
# the reads and the reference of a page as base64 of gzip). Nothing is let
# through: igv-reports cuts the reads of a page through temporary files and
# writes their names into the header of the cut, and the pages are finished
# without that line (bin/igv_page_parts.py).
LOCAL_PATH = re.compile(
    rb"/(?:goast|home|Users|mnt|data|scratch|var|opt|tmp)/[A-Za-z0-9_.-]+")
PACKED = re.compile(rb"data:application/gzip;base64,([A-Za-z0-9+/=]+)")


def unpacked(blob):
    """The bytes a gzip of one or more members holds; b"" when it is none."""
    out, rest = [], blob
    try:
        while rest:
            member = zlib.decompressobj(31)
            out.append(member.decompress(rest))
            rest = member.unused_data
    except zlib.error:
        return b"".join(out)
    return b"".join(out)


def unpacked_parts(data, depth=4):
    """The bytes of a file and of every part packed in it. A page packs its
    session, and the session packs the reads and the reference again, so
    the parts are opened as deep as they go (four levels at most). A part
    that was opened is left out of the bytes it stood in: its letters are
    packed data, and by chance they can spell what looks like a path."""
    opened = []

    def left_out(found):
        try:
            inner = unpacked(base64.b64decode(found.group(1)))
        except ValueError:
            inner = b""
        opened.append(inner)
        return b"data:opened" if inner else found.group(0)
    yield PACKED.sub(left_out, data) if depth else data
    for inner in opened:
        if inner:
            yield from unpacked_parts(inner, depth - 1)


def local_paths(data):
    """The paths of this machine in the bytes of a file, packed parts
    included."""
    found = set()
    for part in unpacked_parts(data):
        found |= set(LOCAL_PATH.findall(part))
    return sorted(p.decode("ascii", "replace") for p in found)


README = """Constructed example of a case report
=====================================

Open report/index.html in a browser. Nothing is loaded from the internet.

This case is made up. No patient and no sequencing run is behind it: the
reference is three contigs of random sequence, the reads were written by a
script from that reference, and the rows of the tables were written cell by
cell by the same script (tools/make_report_example.py of the pipeline). The
IGV pages show the made-up reads aligned to the made-up reference.

The copy number tables are made another way. The same script makes up the
counts of a genome with one chromosome gained, one loss inside an arm and
one region of one parent, and the pipeline's own copy number scripts fit
them, choose among the hypotheses and draw them. The pictures of the
hypotheses are drawn half as wide and half as high as the pipeline draws
them, to keep this folder small.

The gene-level tables are made up cell by cell, and the small picture of
each region is drawn by the same script from the same made-up values, not
by the pipeline's gene-level step. The columns of the copy number
hypothesis in the table of regions are added by the pipeline's own script,
from the fitted hypothesis above and a made-up place for each region.

The tables of small variants (the clinical table, and every row with its
Filter) are written by the last step of the pipeline's small-variant path
(bin/small_variant_facts.py) from rows made up, cell by cell, in the
columns of the steps before it, at made-up places of the same genome; the
panel, the gene list and the duplicated region that step is told of are
made up too. The copies at each variant and the allele fractions a
heterozygous variant would read there are worked out by the report builder
from the fitted hypotheses, for every hypothesis.

The results of the two methylation classifiers are made up: the names of
their classes, families, lineages and markers stand for nothing. So are
the answers of the outside classifiers: no program was run. The status
row of each is written by the pipeline's own script from a made-up summary;
the two pages the report links are two lines of text, not a tool's page.

The tables of the germline tab are written by the pipeline's own scripts
from the made-up variants and junctions and a made-up table of four genes;
the sentence on every row is that of the pipeline's rules table.

The pharmacogenomic entries, alleles, phenotypes and drugs are made up and
stand for nothing; the status of every row and the notes are the words of
the pipeline's rules table, and the copy state and the depth facts were
written by the pipeline's own scripts.

The depth of every base and the reads behind the quality control tab are
made up; the figures are counted from them by the pipeline's own script
(bin/qc_figures.py), and the page draws its pictures from those tables. The
checks of the run are made up too: no pipeline was run for this case, so the check
that asks for the commit of the pipeline reads "failed", as it would for a
run whose commit cannot be found. The list of files is that of published/,
and its links open from this folder.

  report/            the report, as the pipeline builds it for a case
  report_check.txt   what the pipeline's check of the report said
  published/         the files the report was built from, laid out as a
                     run publishes them: the tables, and the IGV pages as
                     they were drawn. Those pages load their viewer from
                     the internet; the copies inside report/ do not.
  inputs.tsv         the files of published/, each with its kind
  assets/            the asset tables that say what the report shows, as
                     they were when the example was made
  rules/             the files of the pipeline's rules that the builder was
                     handed: with them it works out the columns of the copy
                     state for every hypothesis of the copy number fit, so
                     that they follow the hypothesis the reader chooses

To check the report again, from this folder and with the pipeline's
repository at REPO:

  python3 REPO/bin/check_report_interactive.py --case-report report \\
      --inputs inputs.tsv --assets assets --vendor REPO/assets/vendor \\
      --case CONSTRUCTED_CASE \\
      --rule-file copy_state_columns=rules/copy_state_columns.tsv \\
      --rule-file copy_number_rules=rules/copy_number_rules.tsv \\
      --rule-file karyotype_sex_complement=rules/karyotype_sex_complement.tsv \\
      --rule-file lesion_targets=rules/constructed_panel_lesion_targets.tsv \\
      --rule-file partly_covered_genes=rules/constructed_panel_partly_covered_genes.tsv \\
      --rule-file gene_model_t2t=rules/constructed_panel_gene_model_t2t.bed \\
      --rule-file hg38=rules/constructed_panel_copy_number_intervals.bed \\
      --rule-file pgx_genes_hg38=rules/constructed_panel_pgx_genes_hg38.bed
"""
ZIP_PARTS = ("report", "published", "assets", "rules")
ZIP_FILES = ("inputs.tsv", "report_check.txt")


def zip_entries(work):
    """[(name in the zip, bytes)] of the example, in a fixed order."""
    top = "constructed_case"
    entries = [(f"{top}/README.txt", README.encode())]
    for name in ZIP_FILES:
        entries.append((f"{top}/{name}", (work / name).read_bytes()))
    for part in ZIP_PARTS:
        for path in sorted((work / part).rglob("*")):
            if path.is_file():
                entries.append((f"{top}/{part}/{path.relative_to(work / part)}",
                                path.read_bytes()))
    return entries


def make_zip(work, target):
    entries = zip_entries(work)
    told = [(name, path) for name, data in entries for path in local_paths(data)]
    if told:
        raise SystemExit("make_report_example: a path of this machine is in the "
                         "example; no zip is written:\n"
                         + "\n".join(f"  {name}: {path}" for name, path in told[:20]))
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)
    return len(entries)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path,
                    help="a folder of its own; it is emptied first")
    ap.add_argument("--tools-bin", required=True, type=Path,
                    help="the folder that holds minimap2, samtools and create_report")
    ap.add_argument("--zip", type=Path, default=None)
    args = ap.parse_args(argv)

    work = args.work.resolve()
    if work.exists():
        if not (work / ".constructed_example").is_file() and any(work.iterdir()):
            raise SystemExit(f"make_report_example: {work} holds something else; "
                             f"give a folder of its own")
        shutil.rmtree(work)
    work.mkdir(parents=True)
    (work / ".constructed_example").write_text("made by make_report_example.py\n")
    tools = args.tools_bin.resolve()
    python = str(tools / "python3") if (tools / "python3").exists() else sys.executable

    (work / "assets").mkdir()
    for table in sorted((REPO / "assets").glob("report_*.tsv")):
        shutil.copyfile(table, work / "assets" / table.name)

    rng = random.Random(SEED)
    fasta, genome = make_reference(work / "reference", rng, tools)
    bam, reads = make_reads(work / "reads", genome, rng, tools, fasta)
    junctions, tandems = make_tables(work / "published", rng)
    complete_duplications(work, python)
    pages, dup_pages = make_pages(work, bam, fasta, tools, python)
    hypotheses = make_copy_number(work, python)
    regions, pictures = make_gene_level(work, python, rng)
    variants, variant_rows = make_variants(work, python)
    variant_pages = make_variant_pages(work, tools, python)
    service_rows, service_answers, service_none, service_not = make_services(work, python)
    classifiers = make_methylation(work, python)
    candidates, germline_records = make_germline(work, python)
    junction_facts, allele_facts = make_facts(work)
    pgx_rows, pgx_positions, pgx_facts = make_pharmacogenomics(work, python)
    panel_regions = make_quality(work, python)
    make_region_marks(work)
    make_normals_copies(work)
    make_one_allele(work)
    checks, listed_files = make_checks(work)
    kinds = collect_inputs(work)
    said = build_report(work, python)
    print(f"reads {reads}; junction rows {junctions}; tandem rows {tandems}; "
          f"junction pages {pages}; duplication pages {dup_pages}; "
          f"copy number hypotheses {hypotheses}; gene-level regions {regions} "
          f"with {pictures} pictures; small variants {variants} in the clinical table of {variant_rows}, "
          f"{variant_pages} pages of them; "
          f"outside services over {service_rows} rows: {service_answers} answers, {service_none} with no record, "
          f"{service_not} not assessed; methylation classifiers {classifiers}; "
          f"germline candidates {candidates}, junction records in those genes {germline_records}; "
          f"facts beside {junction_facts} junctions and {allele_facts} variants; "
          f"pharmacogenomic rows {pgx_rows}, positions {pgx_positions}, depth facts {pgx_facts}; "
          f"panel regions {panel_regions}, checks {checks}, files listed {listed_files}; "
          f"input files {kinds}")
    print(said)
    if args.zip:
        count = make_zip(work, args.zip.resolve())
        print(f"zip {args.zip}: {count} files, {args.zip.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
