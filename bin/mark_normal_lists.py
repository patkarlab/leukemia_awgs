#!/usr/bin/env python3
"""
mark_normal_lists.py

Sets beside the rows of a sample in how many normals the same place was found, from the
lists of the panel (bin/normal_lists.py, bin/derive_normal_lists.py). One small table for each kind of row:

  <prefix>.normals_junctions.tsv   by junction_id: the rows of the table of junctions and of the
                                   germline structural variants
  <prefix>.normals_variants.tsv    by Chr, Start, End, Ref, Alt: the rows of the tables of small variants. An
                                   insertion or deletion of repeated sequence is looked up by the stretch of the repeat
  <prefix>.normals_segments.tsv    by source_label, chrom, start, end: the segments of copy number;
                                   a segment that is not altered is not looked up. source_label is the
                                   number of the hypothesis, as the name of the file gives it
  <prefix>.normals_regions.tsv     by region: the regions of the panel, from the tables of their depth

Columns beside the keys of the first three:

  normals_list     "in 2 of 3 normals" with the class, or that the place is in none of the lists
  normals_class    inherited, technical or not settled; none where the place is not listed
  normals_keeps    what keeps the row in the starting view whatever the lists say: a rearrangement with a name of
                   the dictionary, a hotspot of the panel, a pathogenic or probably pathogenic variant of a
                   gene of the germline list. A normal can carry each of them, and is no proof that such a finding is false
  normals_left_out yes where the lists leave the row out of a starting view. With no limit set by the laboratory
                   (limit_technical of assets/normal_list_rules.tsv) or too few normals it is no on every row

Of a region:

  normals_low      in how many normals it reads low: a loss against its own chromosome
  reads_low        where that is every normal it was read in, and low_region_min_normals or more: the words that
                   a loss cannot be told from depth there; else none. A region is looked up by its place, each covering
                   region_overlap_pct of the other, so that a panel with other edges finds it as well

It marks and it deletes nothing: no call, tier, filter or table changes.

A normal of the panel is read against the others: its own number is found by its alignment in the table of the normals and is left out.

  mark_normal_lists.py --lists FOLDER --rules normal_list_rules.tsv --evidence-rules al_evidence_rules.tsv \\
      --fact-rules alignment_fact_rules.tsv --reference hg38.fa --bam S.hg38.bam [--normals normals_hg38.tsv] \\
      --junctions S.leukemia_annotated.tsv [--junctions S.germline_gene_sv.tsv] \\
      --variants S.small_variants.pass.tsv [--variants ...] --segments S.cn_h1.segments.tsv [...] \\
      --regions-of S.gene_cnv.tsv [S.qc_region_depth.tsv] \\
      --hotspots hotspots.tsv --regions hotspot_regions.tsv --transcripts transcript_exons_hg38.tsv.gz \\
      --output-prefix S
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alignment_facts  # noqa: E402
import allele_molecules  # noqa: E402
import derive_normal_lists as making  # noqa: E402
import evidence_rules  # noqa: E402
import hotspot_reads  # noqa: E402
import normal_lists as lists  # noqa: E402
import normal_record  # noqa: E402
import normal_reads as shared  # noqa: E402

__version__ = "0.2.0"
NONE = "none"
MARKS = ["normals_list", "normals_class", "normals_keeps", "normals_left_out"]
NAMED, HOTSPOT, GERMLINE = "a rearrangement with a name", "a hotspot of the panel", "a pathogenic variant of a gene of the germline list"
REGION_MARKS = ["normals_low", "reads_low"]
SEGMENT_KEY = ["source_label", "chrom", "start", "end"]
HYPOTHESIS = re.compile(r"\.cn_h([^.]+)\.segments\.tsv$")


class Marks:
    """The lists of a panel, read without one of the normals."""

    def __init__(self, folder, rules, words, tolerance, without=None):
        self.rules, self.words, self.without = rules, words, without
        self.rows, heads = {}, {}
        for what in lists.KEYS:
            heads[what], self.rows[what] = lists.read(Path(folder) / f"{what}.tsv")
        if len({(h["panel"], h["normals"], h["rules"]) for h in heads.values()}) != 1:
            raise lists.ListError("the lists were not written together: panel, number of normals or rules differ")
        self.head = heads["junctions"]
        self.normals = int(self.head["normals"]) - (without is not None)
        self.junctions, self.regions = lists.Junctions(tolerance, rules["insertion_length_pct"]), lists.Regions()
        for row in self.rows["junctions"]:
            self.junctions.add((row["sv_type"], (row["chrom_a"], int(row["pos_a"])), (row["chrom_b"], int(row["pos_b"])), int(row["sv_len"])), row)
        self.alleles = {tuple(row[c] for c in allele_molecules.KEY): row for row in self.rows["small_variants"]}
        for row in self.rows["repeat_regions"]:
            self.regions.add((row["chrom"], int(row["start"]), int(row["end"]), row["kind"], row["unit"]), row)

    def of(self, row, what, keeps):
        """The marks of a row of a sample, given the row of the list it is at, or None."""
        said = lists.Said(0, 0, self.words["not_listed"], "")
        if row is not None:
            records = [r for r in lists.read_counts(row["counts"]) if r.number != self.without]
            stretch = lists.homopolymer_of((row["chrom"], int(row["start"]), int(row["end"]), row["kind"], row["unit"])) if what == "repeat_regions" else 0
            said = lists.said_of(records, self.rules, self.words, what, stretch)
        name = f"{said.words} ({self.words[said.kind]})" if said.kind else said.words
        return dict(zip(MARKS, (name, self.words[said.kind] if said.kind else NONE, ", ".join(keeps) or NONE,
                                "yes" if lists.left_out(said, bool(keeps), self.normals, self.rules) else "no")))

    def junction(self, row):
        junction = making.junction_of(row)
        named = row.get("known_pair", "").strip() not in making.NO_NAME
        return self.of(junction and self.junctions.find(junction), "junctions", [NAMED] if named else [])

    def variant(self, row, reference, spots):
        key = tuple(row[c] for c in allele_molecules.KEY)
        keeps, start, end = [], int(key[1]) - 1, int(key[2])
        if any(chrom == key[0] and start < b and a < end for chrom, a, b in spots):
            keeps.append(HOTSPOT)
        if row.get("germline_role_gene", "").strip() not in making.NO_NAME + ("no",) and pathogenic(row):
            keeps.append(GERMLINE)
        if not allele_molecules.BASES.match(key[3]) or not allele_molecules.BASES.match(key[4]):
            return self.of(None, "small_variants", keeps)
        if row.get("Filter") in self.words["common_labels"].split("|"):
            return dict(self.of(None, "small_variants", keeps), normals_list=self.words["common"])
        region = lists.repeat_of(reference, key[0], int(key[1]), key[3], key[4], self.rules["repeat_min_bp"])
        if region is None:
            return self.of(self.alleles.get(key), "small_variants", keeps)
        return self.of(self.regions.find((key[0], *region)), "repeat_regions", keeps)

    def segment(self, row):
        one = (row["chrom"], int(row["start"]), int(row["end"]), row["total_copies"], row["minor_copies"])
        found = next((r for r in self.rows["segments"] if lists.same_segment(
            (r["chrom"], int(r["start"]), int(r["end"]), r["total_copies"], r["minor_copies"]), one, self.rules["segment_edge_bp"])), None)
        return self.of(found, "segments", [])


    def region(self, row):
        """The marks of a region of the panel, by its place."""
        one = (row["chrom"], int(row["start"]), int(row["end"]))
        found = next((r for r in self.rows["low_regions"] if lists.same_region((r["chrom"], int(r["start"]), int(r["end"])), one, self.rules["region_overlap_pct"])), None)
        said = lists.Said(0, 0, "", "")
        if found is not None:
            said = lists.said_of([r for r in lists.read_counts(found["counts"]) if r.number != self.without], self.rules, self.words, "low_regions")
        if not said.seen:
            return dict(zip(REGION_MARKS, (NONE, NONE)))
        return dict(zip(REGION_MARKS, (self.words["low_in"].format(seen=said.seen, of=said.of), self.words["reads_low"] if lists.low_in_every(said, self.rules) else NONE)))


def pathogenic(row):
    """Whether ClinVar calls the variant pathogenic or probably pathogenic, with no word against it."""
    said = (row.get("clinvar_CLNSIG") or row.get("ClinVar") or "").lower()
    return "pathogenic" in said and "conflicting" not in said and "benign" not in said


def spots_of(args, reference, limits):
    """[(chrom, start, end)] of the hotspots of the panel, from 0; of a frameshift with the bases before it a piece can lie at."""
    rows = shared.rows_of(args.hotspots, ["Gene", "Hotspot", "Match_Type", "Disease_Context"])
    known = hotspot_reads.transcripts(args.transcripts, {r["Gene"].strip() for r in rows})
    return sorted({(s.chrom, *s.read_over) for s in hotspot_reads.spots(rows, known, shared.rows_of(args.regions), reference, limits)[0]})


def own_number(table, bam, reference):
    """The number of the normal whose alignment this is, or None."""
    if table is None:
        return None
    normal_record.use(reference)
    every = [row["normal"].strip() for row in shared.rows_of(table, shared.NORMAL_COLUMNS)]
    others = {n for n, _b in shared.normals_of(table, bam, normal_record.opened)}
    return next((n for n in every if n not in others), None)


def write(path, key, rows, marks, columns=MARKS):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        fh.write(f"# In how many normals the place of each row was found: the lists of {marks.head['panel']}, made of {marks.head['normals']} normals on {marks.head['date']}"
                 + (", read here without the one this sample is" if marks.without else "") + ". Marks; nothing is left out of any table by them.\n")
        out = csv.DictWriter(fh, key + columns, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        out.writeheader()
        out.writerows(rows)
    return sum(r[columns[1]] != NONE for r in rows), len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("lists", "rules", "evidence-rules", "fact-rules", "reference", "bam", "hotspots", "regions", "transcripts"):
        ap.add_argument(f"--{name}", required=True, type=Path)
    ap.add_argument("--normals", type=Path)
    for name in ("junctions", "variants", "segments", "regions-of"):
        ap.add_argument(f"--{name}", type=Path, nargs="+", default=[])
    ap.add_argument("--output-prefix", required=True)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    import pysam
    try:
        rules, words = lists.load_rules(args.rules)
        marks = Marks(args.lists, rules, words, evidence_rules.load(args.evidence_rules)["junction_tolerance_bp"], own_number(args.normals, args.bam, args.reference))
        reference = pysam.FastaFile(str(args.reference))
        spots = spots_of(args, reference, alignment_facts.load(args.fact_rules))
        junctions, variants, segments, regions = {}, {}, {}, {}
        for path in args.junctions:
            for row in lists.table(path):
                if row.get("junction_id", "").strip() not in making.NO_NAME:
                    one = dict(junction_id=row["junction_id"], **marks.junction(row))
                    held = junctions.setdefault(row["junction_id"], one)
                    # Several rows can be one junction; the one that is listed, and the name of any of them, count.
                    if held["normals_class"] == NONE != one["normals_class"]:
                        one["normals_keeps"] = held["normals_keeps"] if one["normals_keeps"] == NONE else one["normals_keeps"]
                        junctions[row["junction_id"]] = held = one
                    if one["normals_keeps"] != NONE:
                        held.update(normals_keeps=one["normals_keeps"], normals_left_out="no")
        for path in args.variants:
            for row in lists.table(path):
                key = tuple(row[c] for c in allele_molecules.KEY)
                one = dict(zip(allele_molecules.KEY, key), **marks.variant(row, reference, spots))
                if key not in variants or one["normals_keeps"] != NONE:
                    variants[key] = one
        for path in args.segments:
            number = HYPOTHESIS.search(path.name)
            if not number:
                raise lists.ListError(f"{path.name}: the name of a file of segments holds the number of its hypothesis (.cn_h1.segments.tsv)")
            for row in lists.table(path):
                row["source_label"] = number.group(1)
                said = marks.segment(row) if row["altered"] == "yes" else dict(zip(MARKS, (NONE, NONE, NONE, "no")))
                segments[tuple(row[c] for c in SEGMENT_KEY)] = dict({c: row[c] for c in SEGMENT_KEY}, **said)
        for path in args.regions_of:
            for row in lists.table(path):
                regions.setdefault(row["region"], dict(region=row["region"], **marks.region(row)))
    except (lists.ListError, shared.ReadError, evidence_rules.RulesError, alignment_facts.FactError, OSError, ValueError) as exc:
        sys.stderr.write(f"mark_normal_lists: {exc}\n")
        return 1
    for what, key, rows in (("junctions", ["junction_id"], junctions), ("variants", allele_molecules.KEY, variants), ("segments", SEGMENT_KEY, segments)):
        listed, every = write(f"{args.output_prefix}.normals_{what}.tsv", list(key), list(rows.values()), marks)
        sys.stderr.write(f"mark_normal_lists: {what}: {listed} of {every} rows are in the lists\n")
    listed, every = write(f"{args.output_prefix}.normals_regions.tsv", ["region"], list(regions.values()), marks, REGION_MARKS)
    sys.stderr.write(f"mark_normal_lists: regions: {listed} of {every} read low in every normal\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
