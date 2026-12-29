#!/usr/bin/env python3
"""
make_filter_parity_fixture.py

Writes the fixture of the parity test of the small-variant filter: a
constructed table, and the labels that variant_filter.py of the targeted
pipeline (patkarlab/nf-core-tspipe) gives it. The targeted pipeline's own
script is run for this, unchanged, from a clone at the commit named below;
nothing is written into the clone.

The fixture (tests/filter_parity/):
    input.tsv        the constructed table: the 41 columns of the targeted
                     pipeline's annotated table, its missing word ("-1")
    hotspots.tsv     the constructed hotspot table
    blacklist.tsv    the constructed blacklist
    cases.tsv        what each row of input.tsv is there for
    expected.tsv     the targeted pipeline's rows after its filter: the key
                     of the row and the five columns the filter writes, cell
                     for cell as it wrote them
    PROVENANCE.tsv   the commit, the scripts with their checksums, the
                     Python and the libraries of the run

Every gene of the fixture is made up. Two translations are made for the run
of the targeted pipeline's script, and made back on its answer:
  - its exemption from the caller and read rules begins with a test for one
    gene, named in its code. In this repository that is the column
    Always_Exempt of the hotspot table. The made-up gene of the fixture's
    Always_Exempt rows is replaced by the gene of the Always_Exempt rows of
    assets/small_variant_hotspots.tsv, and the residues are taken from
    those rows;
  - a column this repository renamed carries the targeted pipeline's name.

The rows are written in the text order of chromosome, position, reference,
alternate and gene, which is the order the targeted pipeline's removal of
duplicates leaves, so that both scripts see the rows in one order.

Rows that would exercise a defect of the targeted pipeline that this
repository does not carry over are kept out, and the tool stops if one
slips in: two rows of one gene name on two chromosomes, or two rows without
a gene, that lie within the distance of the overlap note.

Usage
-----
    make_filter_parity_fixture.py --clone CLONE --out tests/filter_parity
    make_filter_parity_fixture.py --check --out tests/filter_parity
        (the constructed files are as this tool writes them; no clone needed)
"""

import argparse
import csv
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY / "bin"))
from small_variant_assets import Columns, read_table  # noqa: E402

SOURCE_REPOSITORY = "patkarlab/nf-core-tspipe"
SOURCE_COMMIT = "1199a6001868abc6de87e9b50c62adbeae8adccd"
SOURCE_SCRIPTS = ("bin/variant_filter.py", "bin/apply_blacklist.py")
SAMPLE = "PARITY"
MISSING = "-1"
STEPS = ("callers", "joining", "annotation")
EXEMPT_GENE = "GENEX"
ONE_TO_THREE = {"A": "Ala", "R": "Arg", "N": "Asn", "D": "Asp", "C": "Cys",
                "Q": "Gln", "E": "Glu", "G": "Gly", "H": "His", "I": "Ile",
                "L": "Leu", "K": "Lys", "M": "Met", "F": "Phe", "P": "Pro",
                "S": "Ser", "T": "Thr", "W": "Trp", "Y": "Tyr", "V": "Val"}
HOTSPOT_NAMES = ("Gene", "Hotspot", "Match_Type", "Disease_Context", "Tier",
                 "Therapy_Level", "Reference", "Notes", "Always_Exempt", "Changed_Here")
BLACKLIST_NAMES = ("chrom", "start", "end", "match_mode", "pos_exact", "ref_exact",
                   "alt_exact", "gene", "reason", "evidence", "date_added",
                   "derived_from_assay")
KEY = ("Chr", "Start", "Ref", "Alt", "Gene")
WRITTEN = ("Blacklist_Reason", "Blacklist_Date", "Dedup_Note", "Variant_Class", "Filter")
ABC = "CallerA,CallerB,CallerC"
AB = "CallerA,CallerB"
A = "CallerA"


class FixtureError(Exception):
    pass


def exempt_rows():
    """(gene, [(one-letter amino acid, residue)]) of the Always_Exempt rows
    of this repository's hotspot table."""
    _, rows = read_table(REPOSITORY / "assets" / "small_variant_hotspots.tsv",
                         need=("Gene", "Hotspot", "Always_Exempt"))
    found = [row for row in rows if row["Always_Exempt"] == "yes"]
    genes = {row["Gene"] for row in found}
    if len(genes) != 1:
        raise FixtureError("the hotspot table has Always_Exempt rows of %d genes; the "
                           "targeted pipeline's test names one" % len(genes))
    residues = []
    for row in found:
        match = re.fullmatch(r"([A-Z])(\d+)", row["Hotspot"])
        if not match:
            raise FixtureError("Always_Exempt row with the Hotspot cell '%s'" % row["Hotspot"])
        residues.append((match.group(1), int(match.group(2))))
    if len(residues) < 2:
        raise FixtureError("fewer than two Always_Exempt residues")
    return genes.pop(), residues


def columns_of_annotated_table():
    """[(name here, name in the targeted pipeline)] of the 41 columns."""
    columns = Columns(REPOSITORY / "assets" / "small_variant_columns.tsv")
    row_of = {row["column"]: row for row in columns.rows}
    names = []
    for column in columns.order("all_rows"):
        row = row_of[column]
        if row["origin"] == "tspipe" and row["written_by"] in STEPS:
            names.append((column, column if row["tspipe_name"] == "." else row["tspipe_name"]))
    return names


def constructed(residues):
    """(cases, hotspot rows, blacklist rows). A case is (what it is there
    for, {column: cell}); cells not given take the default."""
    (first_letter, first_residue), (second_letter, second_residue) = residues[:2]
    first = "%s%d" % (ONE_TO_THREE[first_letter], first_residue)
    second = "%s%d" % (ONE_TO_THREE[second_letter], second_residue)
    cases = []
    counter = [0]

    def case(what, chrom, start, ref, alt, gene=None, **cells):
        counter[0] += 1
        row = {"Chr": chrom, "Start": str(start), "Ref": ref, "Alt": alt,
               "End": str(start + max(len(ref), 1) - 1) if isinstance(start, int) else MISSING,
               "Gene": gene or "GENE%03d" % counter[0]}
        row.update({name: str(cell) for name, cell in cells.items()})
        cases.append((what, row))

    hot = dict(gene="GENEA", HGVSp="ENSP0001.1:p.Arg132His")
    hot_same = dict(gene="GENEA", HGVSp="ENSP0001.1:p.Arg132=",
                    Consequence="synonymous_variant", IMPACT="LOW")
    one = dict(VariantCaller_Count=1, Callers=A)

    # --- blacklist
    case("plain row: PASS", "chr1", 1000, "A", "G")
    case("blacklist, exact row", "chr1", 1100, "C", "T")
    case("another allele at the position of an exact row: not hit", "chr1", 1100, "C", "A")
    case("blacklist, deletion that overlaps a region", "chr1", 1202, "ACG", "A")
    case("single-base change inside a region: not hit", "chr1", 1203, "G", "T")
    case("blacklist, insertion one base before a region (padding)", "chr1", 1199, "A", "AT")
    case("insertion two bases before a region: not hit", "chr1", 1198, "A", "AT")
    case("blacklist, change of two bases inside a region", "chr1", 1204, "AC", "GT")
    case("a region row before an exact row of the same record: the region row's reason",
         "chr1", 1232, "TCA", "T")
    case("an exact row before a region row: the exact row's reason", "chr1", 1262, "TCA", "T")
    case("ANNOVAR's form of an allele at a blacklisted position: no row matches",
         "chr1", 1300, "-", "T")
    case("common and blacklisted: BLACKLIST comes first", "chr1", 1400, "C", "T", Max_AF="0.3")

    # --- joined records and their components
    def joined(what, start, afs, own_af=MISSING, parts=("MNV_COMPONENT", "MNV_COMPONENT")):
        gene = "GENEJ%d" % start
        parent = "chr2:%d:AC:GT" % start
        case("joined record: " + what, "chr2", start, "AC", "GT", gene,
             MNV_Note="MNV of %d,%d (READS(5 of 5))" % (start, start + 1), Max_AF=own_af)
        case("first component of the joined record: " + what, "chr2", start, "A", "G",
             gene, MNV_Note="component of " + parent, Max_AF=afs[0])
        case("second component of the joined record: " + what, "chr2", start + 1, "C", "T",
             gene, MNV_Note="component of " + parent, Max_AF=afs[1])

    joined("by its own rules, PASS", 2000, ("0.0001", MISSING))
    joined("one component blacklisted, the record takes its reason", 2100, (MISSING, MISSING))
    joined("every component common, the record is common", 2200, ("0.2", "0.3"))
    joined("one component common, one not: by its own rules", 2300, ("0.2", "0.001"))
    joined("one component common, one without a frequency: by its own rules", 2400,
           ("0.2", MISSING))
    joined("the record itself blacklisted", 2500, (MISSING, MISSING))
    case("component whose joined record is not in the table", "chr2", 2600, "A", "G",
         MNV_Note="component of chr2:2600:AC:GT")

    # --- COMMON_POLYMORPHISM
    case("frequency above the limit", "chr5", 1000, "A", "G", Max_AF="0.02")
    case("frequency at the limit: not common", "chr5", 1100, "A", "G", Max_AF="0.01")
    case("frequency just above the limit", "chr5", 1200, "A", "G", Max_AF="0.0100001")
    case("frequency in exponent form, below", "chr5", 1300, "A", "G", Max_AF="1e-05")
    case("frequency that is no number: not common", "chr5", 1400, "A", "G", Max_AF="abc")
    case("frequency 'nan': not common", "chr5", 1500, "A", "G", Max_AF="nan")

    # --- LOW_IMPACT
    case("impact MODIFIER, intron", "chr6", 1000, "A", "G",
         IMPACT="MODIFIER", Consequence="intron_variant")
    case("impact MODIFIER with a splice term: not LOW_IMPACT, then not reportable",
         "chr6", 1100, "A", "G", IMPACT="MODIFIER",
         Consequence="splice_region_variant&intron_variant")
    case("impact MODIFIER, the splice word in capitals", "chr6", 1200, "A", "G",
         IMPACT="MODIFIER", Consequence="Splice_region_variant&intron_variant")
    case("impact MODIFIER, ClinVar pathogenic: still LOW_IMPACT", "chr6", 1300, "A", "G",
         IMPACT="MODIFIER", Consequence="3_prime_UTR_variant", ClinVar="Pathogenic")
    case("impact MODIFIER at a hotspot residue: still LOW_IMPACT", "chr6", 1400, "A", "G",
         IMPACT="MODIFIER", Consequence="intron_variant", **hot)

    # --- CLINVAR_BENIGN
    case("ClinVar Benign", "chr7", 1000, "A", "G", ClinVar="Benign")
    case("ClinVar Likely_benign", "chr7", 1100, "A", "G", ClinVar="Likely_benign")
    case("ClinVar Benign/Likely_benign", "chr7", 1200, "A", "G", ClinVar="Benign/Likely_benign")
    case("ClinVar benign in small letters", "chr7", 1300, "A", "G", ClinVar="benign")
    case("ClinVar conflicting: not benign", "chr7", 1400, "A", "G",
         ClinVar="Conflicting_classifications_of_pathogenicity")
    case("ClinVar uncertain: not benign", "chr7", 1500, "A", "G",
         ClinVar="Uncertain_significance")
    case("ClinVar benign and pathogenic in one cell: not benign", "chr7", 1600, "A", "G",
         ClinVar="Benign|Pathogenic")
    case("ClinVar not_provided", "chr7", 1700, "A", "G", ClinVar="not_provided")
    case("ClinVar Benign at a hotspot residue: not CLINVAR_BENIGN", "chr7", 1800, "A", "G",
         ClinVar="Benign", **hot)
    case("ClinVar Likely_benign, synonymous change at a hotspot residue: not CLINVAR_BENIGN",
         "chr7", 1900, "A", "G", ClinVar="Likely_benign", **hot_same)

    # --- NON_REPORTABLE_CONSEQUENCE
    low = dict(IMPACT="LOW", Consequence="stop_retained_variant")
    case("no reportable term", "chr8", 1000, "A", "G", **low)
    case("no reportable term, ClinVar Pathogenic: exempt", "chr8", 1100, "A", "G",
         ClinVar="Pathogenic", **low)
    case("no reportable term, ClinVar Likely_pathogenic: exempt", "chr8", 1200, "A", "G",
         ClinVar="Likely_pathogenic", **low)
    case("no reportable term, ClinVar conflicting: not exempt", "chr8", 1300, "A", "G",
         ClinVar="Conflicting_classifications_of_pathogenicity", **low)
    case("no reportable term at a hotspot residue: exempt", "chr8", 1400, "A", "G",
         gene="GENEA", HGVSp="ENSP0001.1:p.Arg132=", **low)
    case("synonymous: reportable", "chr8", 1500, "A", "G",
         IMPACT="LOW", Consequence="synonymous_variant")
    case("splice donor with intron: reportable", "chr8", 1600, "A", "G",
         IMPACT="HIGH", Consequence="splice_donor_variant&intron_variant")
    case("no consequence", "chr8", 1700, "A", "G", Consequence=MISSING)
    case("coding_sequence_variant: reportable, class other", "chr8", 1800, "A", "G",
         Consequence="coding_sequence_variant", IMPACT="MODIFIER&x")
    case("splice region with synonymous: reportable, class synonymous", "chr8", 1900, "A", "G",
         IMPACT="LOW", Consequence="splice_region_variant&synonymous_variant")

    # --- LOW_CALLERS
    case("one caller", "chr9", 1000, "A", "G", **one)
    case("one caller at a hotspot residue: exempt", "chr9", 1100, "A", "G", **one, **hot)
    case("one caller, synonymous change at a hotspot residue: not exempt",
         "chr9", 1200, "A", "G", **one, **hot_same)
    case("no caller (count 0)", "chr9", 1300, "A", "G", VariantCaller_Count=0, Callers=MISSING)
    case("one caller and one alternate read", "chr9", 1400, "A", "G", ALT_COUNT=1,
         VAF_pct="1.0", **one)
    case("two callers", "chr9", 1500, "A", "G", VariantCaller_Count=2, Callers=AB)
    case("one caller inside a range of hotspot residues: exempt", "chr9", 1600, "A", "G",
         gene="GENEB", HGVSp="ENSP0002.1:p.Asp600Tyr", **one)
    case("one caller just outside the range", "chr9", 1700, "A", "G",
         gene="GENEB", HGVSp="ENSP0002.1:p.Asp611Tyr", **one)
    case("one caller at a residue named with its change in the hotspot table: exempt",
         "chr9", 1800, "A", "G", gene="GENEA", HGVSp="ENSP0001.1:p.Val617Leu", **one)
    case("caller count written 2.0", "chr9", 1900, "A", "G", VariantCaller_Count="2.0",
         Callers=AB)
    case("caller count written 1.9", "chr9", 2000, "A", "G", VariantCaller_Count="1.9",
         Callers=A)
    case("one caller, protein change in one-letter form at a hotspot residue: exempt",
         "chr9", 2100, "A", "G", gene="GENEA", HGVSp="p.R132H", **one)
    case("one caller, protein change in brackets at a hotspot residue: exempt",
         "chr9", 2200, "A", "G", gene="GENEA", HGVSp="NP_0001.1:p.(Arg132His)", **one)
    case("one caller, a row of the hotspot table that is not read: not exempt",
         "chr9", 2300, "A", "G", gene="GENEC", HGVSp="ENSP0003.1:p.Arg683Gly", **one)

    # --- LOW_DEPTH
    case("nine alternate reads", "chr10", 1000, "A", "G", ALT_COUNT=9, VAF_pct="9.0")
    case("ten alternate reads", "chr10", 1100, "A", "G", ALT_COUNT=10, VAF_pct="10.0")
    case("one alternate read", "chr10", 1200, "A", "G", ALT_COUNT=1, VAF_pct="1.0")
    case("two alternate reads", "chr10", 1300, "A", "G", ALT_COUNT=2, VAF_pct="2.0")
    case("no alternate read", "chr10", 1400, "A", "G", ALT_COUNT=0, VAF_pct="0.0")
    case("no count of alternate reads", "chr10", 1500, "A", "G", ALT_COUNT=MISSING)
    case("three alternate reads at a hotspot residue: exempt", "chr10", 1600, "A", "G",
         ALT_COUNT=3, VAF_pct="3.0", **hot)
    case("one alternate read, synonymous change at a hotspot residue: not exempt",
         "chr10", 1700, "A", "G", ALT_COUNT=1, VAF_pct="1.0", **hot_same)

    # --- NO_CALLER_INFO, and the rows that are always exempt
    none = dict(VariantCaller_Count=MISSING, Callers=MISSING)
    case("no caller count", "chr11", 1000, "A", "G", **none)
    case("no caller count at a hotspot residue: not exempt", "chr11", 1100, "A", "G",
         **none, **hot)
    case("no caller count on an always-exempt row: exempt", "chr11", 1200, "A", "G",
         gene=EXEMPT_GENE, HGVSp="ENSP0009.1:p.%sPhe" % first, **none)
    case("one caller and two reads on an always-exempt row: exempt", "chr11", 1300, "A", "G",
         gene=EXEMPT_GENE, HGVSp="ENSP0009.1:p.%sArg" % second, ALT_COUNT=2, VAF_pct="2.0",
         **one)
    case("one caller, synonymous change on an always-exempt row: exempt",
         "chr11", 1400, "A", "G", gene=EXEMPT_GENE, HGVSp="ENSP0009.1:p.%s=" % first,
         Consequence="synonymous_variant", IMPACT="LOW", **one)
    case("one caller at another residue of the always-exempt gene: not exempt",
         "chr11", 1500, "A", "G", gene=EXEMPT_GENE, HGVSp="ENSP0009.1:p.Ala50Val", **one)
    case("ClinVar Benign on an always-exempt row: a hotspot residue, not CLINVAR_BENIGN",
         "chr11", 1600, "A", "G", gene=EXEMPT_GENE, HGVSp="ENSP0009.1:p.%sTyr" % first,
         ClinVar="Benign")

    # --- duplicates
    bare = dict(HGVSc=MISSING, HGVSp=MISSING)
    case("two rows of one allele and gene: the one with a coding change is kept",
         "chr3", 3000, "A", "G", "GENED1")
    case("two rows of one allele and gene: the one without a coding change goes",
         "chr3", 3000, "A", "G", "GENED1", **bare)
    case("two rows of one allele and gene: the one without a caller count goes",
         "chr3", 3100, "A", "G", "GENED2", **none)
    case("two rows of one allele and gene: the one with a caller count is kept",
         "chr3", 3100, "A", "G", "GENED2")
    case("two rows of one allele and gene: the one with more filled cells is kept",
         "chr3", 3200, "A", "G", "GENED3", rsID="rs1", SIFT="tolerated(0.5)")
    case("two rows of one allele and gene: the one with fewer filled cells goes",
         "chr3", 3200, "A", "G", "GENED3")
    case("row in ANNOVAR's form without a coding change, beside an annotated row: goes",
         "chr3", 3300, "-", "T", "GENED4", Consequence="frameshift insertion",
         IMPACT=MISSING, **bare)
    case("the annotated row of the same position and gene: kept", "chr3", 3300, "A", "AT",
         "GENED4", Consequence="frameshift_variant", IMPACT="HIGH")
    case("row in ANNOVAR's form without a coding change and without a partner: kept",
         "chr3", 3400, "AT", "-", "GENED5", Consequence="frameshift deletion",
         IMPACT=MISSING, **bare, **none)
    case("one allele in two genes: both kept (first)", "chr3", 3500, "A", "G", "GENED6")
    case("one allele in two genes: both kept (second)", "chr3", 3500, "A", "G", "GENED7")
    case("row in ANNOVAR's form with a coding change, beside an annotated row: kept",
         "chr3", 3600, "-", "T", "GENED8", Consequence="frameshift_variant", IMPACT="HIGH")
    case("the annotated row beside it: kept", "chr3", 3600, "A", "AT", "GENED8",
         Consequence="frameshift_variant", IMPACT="HIGH", VAF_pct="60.0", ALT_COUNT=60)

    # --- overlap note
    frame = dict(Consequence="frameshift_variant", IMPACT="HIGH")

    def pair(what, start, gene, gap=5, first=None, second=None):
        cells = dict(frame)
        cells.update(first or {})
        case("overlap, deletion: " + what, "chr4", start, "ACT", "A", gene, **cells)
        case("overlap, single-base change: " + what, "chr4", start + gap, "C", "T", gene,
             **(second or {}))

    pair("same callers, fractions and reads close: note", 4000, "GENEO1",
         second=dict(VAF_pct="31.5", ALT_COUNT=33))
    case("overlap, two single-base changes: no note (first)", "chr4", 4100, "A", "G", "GENEO2")
    case("overlap, two single-base changes: no note (second)", "chr4", 4103, "C", "T", "GENEO2")
    pair("eleven bases apart: no note", 4200, "GENEO3", gap=11)
    pair("ten bases apart: note", 4300, "GENEO4", gap=10)
    pair("different callers: no note", 4400, "GENEO5",
         second=dict(VariantCaller_Count=2, Callers=AB))
    pair("the same callers in another order: note", 4500, "GENEO6",
         first=dict(VariantCaller_Count=2, Callers="CallerB,CallerA"),
         second=dict(VariantCaller_Count=2, Callers=AB))
    pair("fractions 2.5 points apart: no note", 4600, "GENEO7", second=dict(VAF_pct="32.5"))
    pair("fractions 2.0 points apart: note", 4700, "GENEO8", second=dict(VAF_pct="32.0"))
    pair("alternate reads more than a fifth apart: no note", 4800, "GENEO9",
         second=dict(ALT_COUNT=37))
    pair("one row without alternate reads: the reads are not compared, note", 4900,
         "GENEO10", second=dict(ALT_COUNT=0))
    pair("one row without an allele fraction: no note", 5000, "GENEO11",
         second=dict(VAF_pct=MISSING))
    pair("one row without callers: no note", 5100, "GENEO12",
         second=dict(Callers=MISSING, VariantCaller_Count=MISSING))
    case("overlap, three rows: the note of the last pair stays (first, deletion)",
         "chr4", 5200, "ACT", "A", "GENEO13", **frame)
    case("overlap, three rows: the note of the last pair stays (second, single base)",
         "chr4", 5203, "C", "T", "GENEO13")
    case("overlap, three rows: the note of the last pair stays (third, insertion)",
         "chr4", 5206, "G", "GTTT", "GENEO13", Consequence="inframe_insertion")
    pair("several terms: the note names the first", 5300, "GENEO14",
         first=dict(Consequence="frameshift_variant&splice_region_variant"))
    case("overlap, a row without a position beside a deletion: no note (deletion)",
         "chr4", 5400, "ACT", "A", "GENEO15", **frame)
    case("overlap, a row without a position: no note", "chr4", MISSING, "C", "T", "GENEO15")

    hotspots = [
        ("GENEA", "R132", "residue", "no"),
        ("GENEA", "V617F", "specific_aa", "no"),
        ("GENEB", "domain", "residue_590_610", "no"),
        ("GENEC", "exon16_R683", "residue", "no"),
        (EXEMPT_GENE, "%s%d" % (first_letter, first_residue), "residue", "yes"),
        (EXEMPT_GENE, "%s%d" % (second_letter, second_residue), "residue", "yes"),
    ]
    assay = "constructed"
    day = "2026-01-01"
    blacklist = [
        ("chr1", ".", ".", "exact", "1100", "C", "T", "GENE002", "ARTIFACT",
         "exact row of the fixture", day, assay),
        ("chr1", "1199", "1205", "region_indel", ".", ".", ".", ".", "ARTIFACT",
         "region of the fixture, with an evidence text that is longer than the eighty "
         "characters the reason keeps of it", day, assay),
        ("chr1", "1229", "1235", "region_indel", ".", ".", ".", "GENE009", "REGION_FIRST",
         "region row that stands before the exact row", day, assay),
        ("chr1", ".", ".", "exact", "1232", "TCA", "T", "GENE009", "EXACT_SECOND",
         "exact row that stands after the region row", day, assay),
        ("chr1", ".", ".", "exact", "1262", "TCA", "T", "GENE010", "EXACT_FIRST",
         "exact row that stands before the region row", day, assay),
        ("chr1", "1259", "1265", "region_indel", ".", ".", ".", "GENE010", "REGION_SECOND",
         "region row that stands after the exact row", day, assay),
        ("chr1", ".", ".", "exact", "1300", "A", "T", "GENE011", "ARTIFACT",
         "exact row at the position of the row in ANNOVAR's form", day, assay),
        ("chr1", ".", ".", "exact", "1400", "C", "T", "GENE012", "POLYMORPHISM",
         "exact row of the common row", day, assay),
        ("chr2", ".", ".", "exact", "2100", "A", "G", "GENEJ2100", "ARTIFACT",
         "component|with a bar in its evidence", day, assay),
        ("chr2", ".", ".", "exact", "2500", "AC", "GT", "GENEJ2500", "ARTIFACT",
         "the joined record itself", day, assay),
    ]
    return cases, hotspots, blacklist


DEFAULTS = {"Sample": SAMPLE, "Consequence": "missense_variant",
            "HGVSc": "ENST0000.1:c.100A>G", "HGVSp": "ENSP0000.1:p.Ala10Val",
            "IMPACT": "MODERATE", "VariantCaller_Count": "3", "Callers": ABC,
            "REF_COUNT": "70", "ALT_COUNT": "30", "VAF_pct": "30.0"}


def tables(residues):
    """(header, rows of the input table in their order, what each is for,
    hotspot rows, blacklist rows)."""
    names = [here for here, _ in columns_of_annotated_table()]
    cases, hotspots, blacklist = constructed(residues)
    rows = []
    for what, cells in cases:
        unknown = [name for name in cells if name not in names]
        if unknown:
            raise FixtureError("a case names the column %s" % ", ".join(unknown))
        row = {name: cells.get(name, DEFAULTS.get(name, MISSING)) for name in names}
        rows.append((what, row))
    rows.sort(key=lambda entry: ":".join(entry[1][name] for name in KEY))
    refuse_defect_rows([row for _, row in rows])
    return names, rows, hotspots, blacklist


def refuse_defect_rows(rows, distance=10):
    """No two rows that the targeted pipeline would pair across chromosomes
    or for want of a gene. Two single-base changes are never paired."""
    def start(row):
        try:
            return int(row["Start"])
        except ValueError:
            return None

    def indel(row):
        return len(row["Ref"]) != len(row["Alt"]) or "-" in (row["Ref"], row["Alt"])
    for i, first in enumerate(rows):
        for second in rows[i + 1:]:
            if first["Gene"] != second["Gene"]:
                continue
            if start(first) is None or start(second) is None:
                continue
            if abs(start(first) - start(second)) > distance:
                continue
            if not indel(first) and not indel(second):
                continue
            if first["Gene"] == MISSING or first["Chr"] != second["Chr"]:
                raise FixtureError("rows of %s at %s and %s would exercise a defect that "
                                   "is not carried over" % (first["Gene"], first["Start"],
                                                            second["Start"]))


def write(path, names, rows):
    with open(path, "w") as out:
        out.write("\t".join(names) + "\n")
        for row in rows:
            out.write("\t".join(row) + "\n")


def constructed_files(folder, residues):
    """Write input.tsv, hotspots.tsv, blacklist.tsv and cases.tsv."""
    names, rows, hotspots, blacklist = tables(residues)
    write(folder / "input.tsv", names, [[row[name] for name in names] for _, row in rows])
    write(folder / "cases.tsv", ("row",) + KEY + ("case",),
          [[str(place)] + [row[name] for name in KEY] + [what]
           for place, (what, row) in enumerate(rows, start=1)])
    write(folder / "hotspots.tsv", HOTSPOT_NAMES,
          [[gene, spot, kind, ".", ".", ".", ".", ".", exempt, "no"]
           for gene, spot, kind, exempt in hotspots])
    write(folder / "blacklist.tsv", BLACKLIST_NAMES, blacklist)
    return names, rows


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def run_source(clone, python, folder, real_gene, names):
    """Run the targeted pipeline's script on the constructed table; give its
    rows, the gene translated back."""
    clone = Path(clone).resolve()
    head = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    if head != SOURCE_COMMIT:
        raise FixtureError("the clone is at %s, not at %s" % (head or "no commit", SOURCE_COMMIT))
    changed = subprocess.run(["git", "-C", str(clone), "status", "--porcelain", "--"]
                             + list(SOURCE_SCRIPTS), capture_output=True, text=True).stdout
    if changed.strip():
        raise FixtureError("the scripts of the clone are changed")
    there = dict(columns_of_annotated_table())
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        with open(folder / "input.tsv") as source:
            table = [line.rstrip("\n").split("\t") for line in source]
        gene_at = table[0].index("Gene")
        table[0] = [there[name] for name in table[0]]
        for cells in table[1:]:
            if cells[gene_at] == EXEMPT_GENE:
                cells[gene_at] = real_gene
        write(work / ("%s.somaticseq.annotated.tsv" % SAMPLE), table[0], table[1:])
        with open(folder / "hotspots.tsv") as source:
            spots = [line.rstrip("\n").split("\t") for line in source]
        for cells in spots[1:]:
            if cells[0] == EXEMPT_GENE:
                cells[0] = real_gene
        write(work / "hotspots.tsv", spots[0], spots[1:])
        with open(folder / "blacklist.tsv") as source, open(work / "blacklist.tsv", "w") as out:
            for number, line in enumerate(source):
                cells = line.rstrip("\n").split("\t")[:11]
                out.write(("#" if number == 0 else "") + "\t".join(cells) + "\n")
        environment = dict(os.environ, TSPIPE_HOTSPOTS=str(work / "hotspots.tsv"),
                           PYTHONDONTWRITEBYTECODE="1")
        done = subprocess.run(
            [python, "-B", str(clone / SOURCE_SCRIPTS[0]), "-s", SAMPLE, "-o", str(work),
             "--blacklist", str(work / "blacklist.tsv")],
            capture_output=True, text=True, env=environment)
        if done.returncode != 0:
            raise FixtureError("the targeted pipeline's script ended with %d" % done.returncode)
        with open(work / ("%s.somaticseq.filtered.tsv" % SAMPLE), newline="") as answer:
            rows = list(csv.DictReader(answer, delimiter="\t"))
    for row in rows:
        if row["Gene"] == real_gene:
            row["Gene"] = EXEMPT_GENE
        for name in WRITTEN:
            if real_gene in (row[name] or ""):
                raise FixtureError("the answer names the translated gene in %s" % name)
    versions = subprocess.run(
        [python, "-c", "import sys, pandas, numpy; print(sys.version.split()[0], "
                       "pandas.__version__, numpy.__version__)"],
        capture_output=True, text=True).stdout.split()
    return rows, versions, clone


def main():
    ap = argparse.ArgumentParser(description="Write, or check, the fixture of the parity "
                                             "test of the small-variant filter.")
    ap.add_argument("--out", required=True, help="the fixture folder")
    ap.add_argument("--clone", help="a clone of the targeted pipeline at the commit")
    ap.add_argument("--python", default=sys.executable,
                    help="the Python that runs the targeted pipeline's script "
                         "(it needs pandas and numpy)")
    ap.add_argument("--check", action="store_true",
                    help="compare the constructed files of the folder with what this tool "
                         "writes; exit 1 when one differs")
    args = ap.parse_args()
    folder = Path(args.out)
    try:
        real_gene, residues = exempt_rows()
        if args.check:
            with tempfile.TemporaryDirectory() as work:
                constructed_files(Path(work), residues)
                differ = [name for name in ("input.tsv", "hotspots.tsv", "blacklist.tsv",
                                            "cases.tsv")
                          if not (folder / name).is_file()
                          or (folder / name).read_bytes() != (Path(work) / name).read_bytes()]
            if differ:
                raise FixtureError("not as this tool writes it: %s" % ", ".join(differ))
            print("the constructed files of %s are as this tool writes them" % folder)
            return 0
        if not args.clone:
            raise FixtureError("--clone is needed to write the fixture")
        folder.mkdir(parents=True, exist_ok=True)
        names, rows = constructed_files(folder, residues)
        answer, versions, clone = run_source(args.clone, args.python, folder, real_gene, names)
        kept = [tuple(row[name] for name in KEY) for row in answer]
        order = [key for key in (tuple(row[name] for name in KEY) for _, row in rows)]
        if kept != [key for key in dict.fromkeys(order) if key in set(kept)]:
            raise FixtureError("the targeted pipeline's rows are not in the order of the "
                               "constructed table")
        write(folder / "expected.tsv", KEY + WRITTEN,
              [[row[name] for name in KEY + WRITTEN] for row in answer])
        write(folder / "PROVENANCE.tsv", ("key", "value"), [
            ("source_repository", SOURCE_REPOSITORY),
            ("source_commit", SOURCE_COMMIT),
            ("script", SOURCE_SCRIPTS[0]),
            ("script_md5", md5(clone / SOURCE_SCRIPTS[0])),
            ("imported_script", SOURCE_SCRIPTS[1]),
            ("imported_script_md5", md5(clone / SOURCE_SCRIPTS[1])),
            ("python", versions[0]), ("pandas", versions[1]), ("numpy", versions[2]),
            ("made", str(date.today())),
            ("made_by", "tools/make_filter_parity_fixture.py"),
            ("rows_in", str(len(rows))), ("rows_out", str(len(answer))),
        ])
    except (FixtureError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    print("%d constructed rows; the targeted pipeline's script kept %d; fixture in %s"
          % (len(rows), len(answer), folder))
    return 0


if __name__ == "__main__":
    sys.exit(main())
