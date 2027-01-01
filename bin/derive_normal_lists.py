#!/usr/bin/env python3
"""
derive_normal_lists.py

Writes the lists of what the normals of a panel carry (bin/normal_lists.py). For the
maintainer of the panel; no step of the pipeline runs it. It is run again whenever a
normal is added, and after a change of a caller or of the aligner: the normals go
through the same steps as a patient, with the same versions.

  derive_normal_lists.py --panel NAME --normal 1 OUTDIR ID --normal 2 OUTDIR ID ... \\
      --normals-t2t normals_t2t.tsv --normals-hg38 normals_hg38.tsv \\
      --reference-hg38 hg38.fa --genes-t2t PANEL_t2t_genes_chr.bed --receptor-loci receptor_loci.tsv \\
      --genes-hg38 PANEL_hg38_genes_chr.bed \\
      --hotspots NAME hotspots.tsv [--hotspots NAME2 hotspots2.tsv] --regions hotspot_regions.tsv \\
      --transcripts transcript_exons_hg38.tsv.gz --blacklist small_variant_blacklist.tsv \\
      [--region-table 1 TABLE ...] \\
      --rules normal_list_rules.tsv --read-rules normal_read_rules.tsv --fact-rules alignment_fact_rules.tsv \\
      --evidence-rules al_evidence_rules.tsv --threads 32 --output-dir FOLDER

--normal gives the number of a normal, the folder of its results and the name it has in them. The two
tables of the alignments (columns normal, alignment, bytes) hold the same numbers; an alignment may be that of a
record (bin/normal_record.py). --region-table names the table of
the regions of a normal (its gene_cnv.tsv) where it does not lie among its results: a normal sequenced alone has none, and
is read with the others as run-mates.

A place comes from the results of the normals. How often each normal has it is counted in the
alignments of all of them, whatever the callers say there: a caller that misses a place in one normal does not
make the place rarer. A normal with too few reads at a place is "not read" there and is not counted.

  junctions       every row of the annotated junctions of a normal (T2T). A rearrangement with
                  both ends in the receptor loci is listed only where two normals or more were called with the same
                  base at both ends (receptor_same_base_bp)
  small variants  every called row of a normal without one of the labels common_labels (GRCh38)
  repeats         of them, insertions and deletions of repeated sequence, by the stretch of the repeat
  segments        the segments of the chosen copy number hypothesis that are altered. Of a segment there are no
                  reads: a normal has it or not
  low_regions     the regions of the panel whose call is one of low_calls in a normal, and in which normals. No reads are counted
                  here either
  hotspots        every hotspot of the panels given: the changed reads of the normals together, on each strand, and
                  the fewest changed reads that would stand above them at a depth of 50 and of 80 reads. Where
                  the change can be C to T or G to A at a CpG there is a row for that change as well. A region has two
                  rows: pieces of 1 or 2 bases, and pieces of 3 bases or more
  short_read_list the rows of the list of the short read assay that lie in a gene of the panel: how many normals show them

The folder gets a MD5SUMS.txt over the lists: its checksum is what the pipeline holds (normal_lists_md5).
"""

from __future__ import annotations

import argparse
import csv
import datetime
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alignment_facts  # noqa: E402
import allele_molecules  # noqa: E402
import count_junction_molecules as counting  # noqa: E402
import evidence_rules  # noqa: E402
import hotspot_reads  # noqa: E402
import normal_lists as lists  # noqa: E402
import normal_record  # noqa: E402
import normal_reads as shared  # noqa: E402

__version__ = "0.2.0"
RESULTS = dict(junctions="t2t/fusions/{id}.leukemia_annotated.tsv", on_hg38="t2t/fusions/{id}.junctions_on_hg38.tsv",
               variants="hg38/calls/small_variants/{id}/{id}.small_variants.all.tsv.gz",
               segments="hg38/calls/copy_number/{id}/{id}.cn_selected.segments.tsv", regions="t2t/gene_cnv/{id}.gene_cnv.tsv")
DEPTHS = (50, 80)
WRITTEN = (*lists.KEYS, "hotspots", "short_read_list")
HOTSPOT_COLUMNS = ["panels", "hotspot", "chrom", "start", "end", "change", "kind", "changed", "reads", "share_pct", "changed_forward", "changed_reverse", "reads_forward",
                   "reads_reverse"] + [f"{w}_at_{d}" for d in DEPTHS for w in ("lowest_above", "lowest_above_pct")] + ["counts"]
OLD_LIST_COLUMNS = ["row", "chrom", "start", "end", "match_mode", "ref", "alt", "gene", "reason", "panel_gene", "said", "class", "proposal", "counts"]
NO_NAME = ("", ".", "no", "none")
OPEN = {}


def bam_of(path):
    if path not in OPEN:
        OPEN[path] = normal_record.opened(path)
    return OPEN[path]


def spread(jobs, work, threads):
    """The results of work(job) in the order of the jobs, over the processes."""
    if threads < 2:
        return [work(j) for j in jobs]
    with ProcessPoolExecutor(threads, initializer=normal_record.REFERENCE.update, initargs=(dict(normal_record.REFERENCE),)) as pool:
        return list(pool.map(work, jobs, chunksize=max(1, min(32, len(jobs) // (threads * 8) or 1))))


# ------------------------------------------------------------- junctions

def junction_of(row):
    ends = counting.ends(row)
    return ends and (counting.row_class(row) or row.get("sv_type", ""), *ends, lists.length_of(row))


def depth_at(bam, chrom, place, quality):
    return len({r.query_name for r in bam.fetch(chrom, max(0, place - 1), place) if not r.is_unmapped and not r.is_secondary and r.mapping_quality >= quality})


def inserted(bam, chrom, place, length, window, length_pct, min_mapq):
    """The reads with an insertion of about this length near the place."""
    out = set()
    for read in bam.fetch(chrom, max(0, place - window), place + window):
        if read.is_unmapped or read.is_secondary or read.mapping_quality < min_mapq or not read.cigartuples:
            continue
        at = read.reference_start
        for op, n in read.cigartuples:
            if op == 1 and n >= 30 and abs(at - place) <= window and lists.alike(length, n, length_pct):
                out.add(read.query_name)
                break
            if op in (0, 2, 3, 7, 8):
                at += n
                if at > place + window:
                    break
    return out


def count_junction(job):
    """One Counts for each normal of one junction."""
    (kind, one, other, length), bams, whole, rules, evidence = job
    window, low = evidence["molecule_window_bp"], evidence["molecule_min_mapq"]
    out = []
    for number, path in bams:
        bam = bam_of(path)

        def showing(quality):
            if kind == "INS":
                return inserted(bam, *one, length, window, rules["insertion_length_pct"], quality)
            return counting.molecules(bam, *one, *other, window, quality, kind)
        names = showing(low)
        good = len(showing(max(low, rules["good_min_quality"]))) if names else 0
        # The end with more reads: one end of a rearrangement may lie outside the enriched regions.
        depth = max(depth_at(bam, *end, low) for end in (one, other))
        out.append(lists.Counts(number, len(names), 0, max(depth, len(names)), 0, len(names) - good, whole.get(number, ".")))
    return out


def junction_places(runs, rules, evidence, loci):
    """[(junction, {normal: whole on GRCh38}, named)]: the places of all normals, each once."""
    tolerance = evidence["junction_tolerance_bp"]
    held, places = lists.Junctions(tolerance, rules["insertion_length_pct"]), []
    called = defaultdict(list)

    def in_loci(end):
        return any(end[0] == c and a <= end[1] <= b for c, a, b in loci)
    for number, results in runs:
        whole = {r["junction_id"]: r["hg38_all_in_one_piece"] for r in lists.table(results["on_hg38"])}
        for row in lists.table(results["junctions"]):
            junction = junction_of(row)
            if junction is None:
                continue
            place = held.find(junction)
            if place is None:
                place = dict(junction=junction, whole={}, named=set(), receptor=in_loci(junction[1]) and in_loci(junction[2]))
                held.add(junction, place)
                places.append(place)
            said = whole.get(row.get("junction_id") or "", "")
            if said in ("yes", "no") and place["whole"].get(number) != "no":
                place["whole"][number] = said
            if row.get("known_pair", "").strip() not in NO_NAME:
                place["named"].add(row["known_pair"].strip())
            called[id(place)].append((number, junction))
    out, dropped, near = [], 0, rules["receptor_same_base_bp"]
    for place in places:
        if place["receptor"]:
            rows = called[id(place)]
            back = {n for n, j in rows for m, k in rows if n != m and abs(j[1][1] - k[1][1]) <= near and abs(j[2][1] - k[2][1]) <= near}
            if len(back) < 2:
                dropped += 1
                continue
        out.append(place)
    return out, dropped


# ------------------------------------------------------------- small variants and repeats

def count_variant(job):
    key, bams, limits, rules = job
    chrom, start, ref, alt = key[0], int(key[1]), key[3], key[4]
    out = []
    for number, path in bams:
        c, bad, names = [0, 0, 0, 0], 0, set()
        for read in bam_of(path).fetch(chrom, start - 1, start - 1 + len(ref)):
            if not shared.usable(read, limits) or read.reference_start > start - 1 or read.reference_end < start - 1 + len(ref) or read.query_name in names:
                continue
            names.add(read.query_name)
            c[2 + read.is_reverse] += 1
            if allele_molecules.Aligned(read).has(start, ref, alt, limits):
                c[read.is_reverse] += 1
                bad += read.mapping_quality < rules["good_min_quality"]
        out.append(lists.Counts(number, *c, bad, "."))
    return out


def count_region(job):
    """The reads that cover a repeat from end to end and have, in it, more bases put in than taken out (or the other way)."""
    (chrom, start, end, kind, _unit), bams, limits, rules = job
    out = []
    for number, path in bams:
        c, bad, names = [0, 0, 0, 0], 0, set()
        for read in bam_of(path).fetch(chrom, start - 1, end):
            if not shared.usable(read, limits) or read.reference_start > start - 2 or read.reference_end < end + 1 or read.query_name in names:
                continue
            names.add(read.query_name)
            c[2 + read.is_reverse] += 1
            size = sum(n for p, n in allele_molecules.Aligned(read).gaps if start - 1 <= p <= end)
            if (size > 0) if kind == "ins" else (size < 0):
                c[read.is_reverse] += 1
                bad += read.mapping_quality < rules["good_min_quality"]
        out.append(lists.Counts(number, *c, bad, "."))
    return out


def variant_places(runs, rules, words, reference):
    """({key: (gene, label)}, {repeat: (gene, label)}) of the called rows of all normals."""
    common, alleles, repeats = set(words["common_labels"].split("|")), {}, {}
    for _number, results in runs:
        for row in lists.table(results["variants"]):
            key = tuple(row[c] for c in allele_molecules.KEY)
            if row["Filter"] in common or not allele_molecules.BASES.match(key[3]) or not allele_molecules.BASES.match(key[4]):
                continue
            region = lists.repeat_of(reference, key[0], int(key[1]), key[3], key[4], rules["repeat_min_bp"])
            (alleles if region is None else repeats).setdefault(key if region is None else (key[0], *region), (row["Gene"], row["Filter"]))
    return alleles, repeats


# ------------------------------------------------------------- hotspots

def cpg_changes(spot, reference):
    """[(what it makes, place from 0, ref, alt)]: the changes of a codon that are C to T or G to A at a CpG and
    are what the hotspot names (any other amino acid, where it names none)."""
    own = hotspot_reads.codon_at(reference, spot.chrom, spot.places, spot.strand)
    out = []
    for n, place in enumerate(spot.places):
        ref = reference.fetch(spot.chrom, place, place + 1).upper()
        alt = {"C": "T", "G": "A"}.get(ref)
        if alt is None or not shared.at_cpg(reference, spot.chrom, place, ref, alt):
            continue
        codon = own[:n] + (alt if spot.strand == "+" else alt.translate(shared.COMPLEMENT)) + own[n + 1:]
        amino = hotspot_reads.CODE.get(codon, "?")
        if amino != spot.letter and (None in spot.named or amino in spot.named):
            out.append((f"{spot.place}{amino}", place, ref, alt))
    return out


def count_hotspot(job):
    """[(change, kind, [Counts])] of one hotspot: any change it is read for, and each change of the CpG kind."""
    spot, bams, fasta, limits, rules, words = job
    if fasta not in OPEN:
        import pysam
        OPEN[fasta] = pysam.FastaFile(fasta)
    reference, every, out = OPEN[fasta], [], []
    own = None if spot.pieces else hotspot_reads.codon_at(reference, spot.chrom, spot.places, spot.strand)
    for number, path in bams:
        bam = bam_of(path)
        reads = hotspot_reads.piece_reads(bam, spot, limits, rules) if spot.pieces else hotspot_reads.codon_reads(bam, spot, limits, rules)[0]
        c = [0, 0, 0, 0]
        for what, reverse, _read in reads.values():
            c[2 + reverse] += 1
            c[reverse] += bool(what) if spot.pieces else what != own
        every.append(lists.Counts(number, *c, 0, "."))
    out.append((words[spot.pieces] if spot.pieces else "any change", "piece" if spot.pieces else "codon", every))
    for name, place, ref, alt in () if spot.pieces else cpg_changes(spot, reference):
        found = count_variant(((spot.chrom, place + 1, place + 1, ref, alt), bams, limits, dict(good_min_quality=0)))
        out.append((f"{name} ({spot.chrom}:{place + 1} {ref}>{alt})", "C>T or G>A at a CpG", found))
    return out


def hotspot_rows(named, bams, args, reference, limits, rules, words, threads):
    held = {}
    for panel, path in named:
        rows = shared.rows_of(path, ["Gene", "Hotspot", "Match_Type", "Disease_Context"])
        known = hotspot_reads.transcripts(args.transcripts, {r["Gene"].strip() for r in rows})
        for spot in hotspot_reads.spots(rows, known, shared.rows_of(args.regions), reference, limits)[0]:
            key = (spot.gene, spot.place, spot.pieces)
            if key in held:
                held[key][0].append(panel)
                held[key][1].named |= spot.named
            else:
                held[key] = ([panel], spot)
    out = []
    jobs = [(spot, bams, str(args.reference_hg38), limits, rules, words) for _panels, spot in held.values()]
    for (panels, spot), found in zip(held.values(), spread(jobs, count_hotspot, threads)):
        for change, kind, records in found:
            k, n = sum(r.reads for r in records), sum(r.of for r in records)
            row = dict(panels=",".join(panels), hotspot=f"{spot.gene} {spot.place}", chrom=spot.chrom, start=spot.span[0] + 1, end=spot.span[1], change=change, kind=kind, changed=k, reads=n,
                       share_pct=f"{100 * k / n:.1f}" if n else "not read", changed_forward=sum(r.forward for r in records), changed_reverse=sum(r.reverse for r in records),
                       reads_forward=sum(r.reads_forward for r in records), reads_reverse=sum(r.reads_reverse for r in records), counts=lists.written(records))
            for depth in DEPTHS:
                low = shared.lowest_above(depth, k, n, rules)
                row[f"lowest_above_at_{depth}"] = low or "none"
                row[f"lowest_above_pct_at_{depth}"] = f"{100 * low / depth:.0f}" if low else "none"
            row.update({f"lowest_above_pct_at_{d}": row.pop(f"lowest_above_pct_at_{d}") for d in DEPTHS})
            out.append(row)
    return sorted(out, key=lambda r: (r["hotspot"], r["kind"] == "C>T or G>A at a CpG", r["change"]))


# ------------------------------------------------------------- the list of the short read assay

def count_stretch(job):
    """The reads with an inserted or deleted piece over a stretch, among those that cover it."""
    (chrom, start, end), bams, limits, rules = job
    out = []
    for number, path in bams:
        c, bad, names = [0, 0, 0, 0], 0, set()
        for read in bam_of(path).fetch(chrom, start - 1, end):
            if not shared.usable(read, limits) or read.reference_start > start - 1 or read.reference_end < end or read.query_name in names:
                continue
            names.add(read.query_name)
            c[2 + read.is_reverse] += 1
            if any(p <= end and p - min(n, 0) >= start - 1 for p, n in allele_molecules.Aligned(read).gaps):
                c[read.is_reverse] += 1
                bad += read.mapping_quality < rules["good_min_quality"]
        out.append(lists.Counts(number, *c, bad, "."))
    return out


def old_list_rows(path, genes, bams, limits, rules, words, threads):
    """The rows of the short read list that lie in a gene of the panel."""
    rows = [dict(row, row=n) for n, row in enumerate(lists.table(path), start=1)]
    by_chrom = defaultdict(list)
    for chrom, start, end, gene in genes:
        by_chrom[chrom].append((start, end, gene))
    for row in rows:
        row["panel_gene"] = ",".join(sorted({g for a, b, g in by_chrom[row["chrom"]] if a < int(row["end"]) and int(row["start"]) <= b}))
    inside = [r for r in rows if r["panel_gene"]]
    exact, stretch, odd = [], [], []
    for row in inside:
        if row["match_mode"] == "exact" and allele_molecules.BASES.match(row["ref_exact"]) and allele_molecules.BASES.match(row["alt_exact"]):
            exact.append(row)
        elif row["match_mode"] == "region_indel":
            stretch.append(row)
        else:
            odd.append(row)
    found = dict(zip((r["row"] for r in exact), spread([((r["chrom"], r["pos_exact"], r["pos_exact"], r["ref_exact"], r["alt_exact"]), bams, limits, rules) for r in exact], count_variant, threads)))
    found.update(zip((r["row"] for r in stretch), spread([((r["chrom"], int(r["start"]), int(r["end"])), bams, limits, rules) for r in stretch], count_stretch, threads)))
    out = []
    for row in inside:
        said, records = None, found.get(row["row"])
        if records is None:
            said, kind, proposal = "not counted: the alleles are no bases", "", "keep: not counted"
        else:
            of = lists.said_of(records, rules, words, "small_variants")
            said = of.words if of.seen else f"in 0 of {of.of} normals"
            kind = words[of.kind] if of.kind else ""
            proposal = "keep: a normal shows it" if of.seen else "propose to remove for this panel: no normal shows it" if of.of == len(records) else "keep: not read in every normal"
        out.append(dict(row=row["row"], chrom=row["chrom"], start=row["start"], end=row["end"], match_mode=row["match_mode"], ref=row["ref_exact"], alt=row["alt_exact"], gene=row["gene"],
                        reason=row["reason"], panel_gene=row["panel_gene"], said=said, proposal=proposal, counts=lists.written(records) if records else "", **{"class": kind}))
    return out, len(rows)


# ------------------------------------------------------------- segments

def segment_places(runs, rules, everyone):
    """[(segment, [Counts])] of the altered segments of the chosen hypothesis."""
    held = []
    for number, results in runs:
        for row in lists.table(results["segments"]):
            if row["altered"] != "yes":
                continue
            one = (row["chrom"], int(row["start"]), int(row["end"]), row["total_copies"], row["minor_copies"])
            same = next((h for h in held if lists.same_segment(h[0], one, rules["segment_edge_bp"])), None)
            if same:
                same[1].add(number)
            else:
                held.append((one, {number}))
    return [(one, [has_it(n, n in seen, True, rules) for n in everyone]) for one, seen in held]


def has_it(number, seen, looked, rules):
    """The Counts of a normal where no reads are counted: it has the place, or not, or was not read there."""
    many = rules["seen_min_reads"]
    return lists.Counts(number, many if seen else 0, 0, max(many, rules["place_min_reads"]) if looked else 0, 0, 0, ".")


def region_places(runs, rules, words, everyone):
    """[(region, [Counts])] of the regions of the panel that read low in one normal or more."""
    low, held = set(words["low_calls"].split("|")), {}
    for number, results in runs:
        for row in lists.table(results["regions"]):
            of = held.setdefault((row["region"], row["chrom"], int(row["start"]), int(row["end"])), {})
            of[number] = row["call"] in low
    return [(one, [has_it(n, of.get(n, False), n in of, rules) for n in everyone]) for one, of in held.items() if any(of.values())]


# ------------------------------------------------------------- the lists

def of_places(key_rows, counted, rules, words, what):
    """The rows of one list: a place no normal has by its reads is not listed."""
    out = []
    for keys, records in zip(key_rows, counted):
        stretch = lists.homopolymer_of([keys[c] for c in lists.KEYS[what][:5]]) if what == "repeat_regions" else 0
        said = lists.said_of(records, rules, words, what, stretch)
        if said.seen:
            out.append(dict(keys, seen_in=",".join(r.number for r in lists.having(records, rules)), read_in=",".join(r.number for r in lists.looked_at(records, rules)),
                            said=said.words, counts=lists.written(records), **{"class": words[said.kind]}))
    return out


def alignments(table, numbers):
    paths = {}
    for row in shared.rows_of(table, shared.NORMAL_COLUMNS):
        path = Path(row["alignment"].strip())
        path = path if path.is_absolute() else Path(table).resolve().parent / path
        if str(path.stat().st_size) != row["bytes"].strip():
            raise lists.ListError(f"{Path(table).name}: the alignment of normal {row['normal']} is not the file the table was written for")
        paths[row["normal"].strip()] = str(path)
    if set(paths) != set(numbers):
        raise lists.ListError(f"{Path(table).name}: holds the normals {', '.join(sorted(paths))} and not {', '.join(numbers)}")
    return [(n, paths[n]) for n in numbers]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panel", required=True)
    ap.add_argument("--normal", nargs=3, action="append", required=True, metavar=("NUMBER", "OUTDIR", "ID"))
    for name in ("normals-t2t", "normals-hg38", "reference-hg38", "genes-t2t", "genes-hg38", "receptor-loci", "regions", "transcripts", "blacklist", "rules", "read-rules", "fact-rules",
                 "evidence-rules", "output-dir"):
        ap.add_argument(f"--{name}", required=True, type=Path)
    ap.add_argument("--region-table", nargs=2, action="append", default=[], metavar=("NUMBER", "TABLE"))
    ap.add_argument("--hotspots", nargs=2, action="append", required=True, metavar=("PANEL", "TABLE"))
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    import pysam
    try:
        rules, words = lists.load_rules(args.rules)
        evidence, limits, (read_rules, read_words) = evidence_rules.load(args.evidence_rules), alignment_facts.load(args.fact_rules), shared.load_rules(args.read_rules)
        numbers = [n for n, _o, _i in args.normal]
        if len(set(numbers)) != len(numbers) or not all(n.isdigit() for n in numbers):
            raise lists.ListError("a normal is a number, given once")
        runs = [(n, {what: Path(out) / path.format(id=name) for what, path in RESULTS.items()}) for n, out, name in args.normal]
        given = dict(args.region_table)
        if set(given) - set(numbers):
            raise lists.ListError("--region-table names a normal that is not given")
        for n, results in runs:
            results["regions"] = Path(given.get(n, results["regions"]))
            lacking = [p.name for p in results.values() if not p.is_file()]
            if lacking:
                raise lists.ListError(f"normal {n}: {len(lacking)} of its results are not there: " + ", ".join(w for w, p in results.items() if not p.is_file()))
        on_t2t, on_hg38 = alignments(args.normals_t2t, numbers), alignments(args.normals_hg38, numbers)
        reference = pysam.FastaFile(str(args.reference_hg38))
        normal_record.use(args.reference_hg38)
        for _n, path in (*on_t2t, *on_hg38):
            normal_record.opened(path, base_min_quality=read_rules["base_min_quality"]).close()
        bed = [(f[0], int(f[1]), int(f[2]), f[3]) for f in (ln.rstrip("\n").split("\t") for ln in open(args.genes_t2t, encoding="utf-8") if ln.strip() and not ln.startswith("#"))]
        entries = {r["entry"] for r in lists.table(args.receptor_loci)}
        loci = [(c, a, b) for c, a, b, name in bed if name in entries]
        if entries - {name for _c, _a, _b, name in bed}:
            raise lists.ListError("a receptor locus has no interval among the genes of the panel")
        genes = [(f[0], int(f[1]), int(f[2]), f[3]) for f in (ln.rstrip("\n").split("\t") for ln in open(args.genes_hg38, encoding="utf-8") if ln.strip() and not ln.startswith("#"))]
    except (lists.ListError, shared.ReadError, evidence_rules.RulesError, alignment_facts.FactError, OSError, ValueError) as exc:
        sys.stderr.write(f"derive_normal_lists: {exc}\n")
        return 1

    head = dict(panel=args.panel, normals=len(numbers), date=args.date, rules=f"{args.rules.name} {lists.checksum(args.rules.read_text(encoding='utf-8'))}")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    def put(name, columns, rows):
        got = lists.write(args.output_dir / f"{name}.tsv", columns, rows, **head)
        sys.stderr.write(f"derive_normal_lists: {name}: {len(rows)} rows, version {got['version']}\n")

    places, dropped = junction_places(runs, rules, evidence, loci)
    counted = spread([(p["junction"], on_t2t, p["whole"], rules, evidence) for p in places], count_junction, args.threads)
    keys = [dict(chrom_a=a[0], pos_a=a[1], chrom_b=b[0], pos_b=b[1], sv_type=kind, sv_len=length, known_pair=",".join(sorted(p["named"])) or "none") for p in places for kind, a, b, length in [p["junction"]]]
    put("junctions", lists.KEYS["junctions"] + lists.SAID, sorted(of_places(keys, counted, rules, words, "junctions"), key=lambda r: (r["chrom_a"], r["pos_a"], r["chrom_b"], r["pos_b"])))
    sys.stderr.write(f"derive_normal_lists: {len(places)} places of junctions; {dropped} rearrangements of the receptor loci not listed\n")

    alleles, repeats = variant_places(runs, rules, words, reference)
    for name, held, count in (("small_variants", alleles, count_variant), ("repeat_regions", repeats, count_region)):
        counted = spread([(key, on_hg38, limits, rules) for key in held], count, args.threads)
        rows = of_places([dict(zip(lists.KEYS[name], (*key, *of))) for key, of in held.items()], counted, rules, words, name)
        put(name, lists.KEYS[name] + lists.SAID, sorted(rows, key=lambda r: (r[lists.KEYS[name][0]], int(r[lists.KEYS[name][1]]), *map(str, (r[c] for c in lists.KEYS[name][2:5])))))
        sys.stderr.write(f"derive_normal_lists: {len(held)} places looked at\n")

    held = segment_places(runs, rules, numbers)
    put("segments", lists.KEYS["segments"] + lists.SAID, of_places([dict(zip(lists.KEYS["segments"], one)) for one, _r in held], [r for _o, r in held], rules, words, "segments"))
    held = sorted(region_places(runs, rules, words, numbers), key=lambda r: r[0][1:])
    put("low_regions", lists.KEYS["low_regions"] + lists.SAID, of_places([dict(zip(lists.KEYS["low_regions"], one)) for one, _r in held], [r for _o, r in held], rules, words, "low_regions"))
    put("hotspots", HOTSPOT_COLUMNS, hotspot_rows(args.hotspots, on_hg38, args, reference, limits, read_rules, read_words, args.threads))
    rows, every = old_list_rows(args.blacklist, genes, on_hg38, limits, rules, words, args.threads)
    put("short_read_list", OLD_LIST_COLUMNS, rows)
    sys.stderr.write(f"derive_normal_lists: {len(rows)} of {every} rows of the short read list lie in a gene of the panel\n")
    names = sorted(p.name for p in args.output_dir.glob("*.tsv") if p.stem in WRITTEN)
    (args.output_dir / "MD5SUMS.txt").write_text("".join(f"{lists.checksum((args.output_dir / n).read_text(encoding='utf-8'))}  {n}\n" for n in names), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
