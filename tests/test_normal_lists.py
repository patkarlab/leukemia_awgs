#!/usr/bin/env python3
"""
test_normal_lists.py

What the normals carry (bin/normal_lists.py), how the lists are made (bin/derive_normal_lists.py) and
how the rows of a sample are marked (bin/mark_normal_lists.py), on made-up genes, tables and reads:

  1  the rules: one missing, unknown, twice or no number stops; no limit is set
  2  the class of a place: inherited, technical for each of its reasons, not settled; "not read" is not
     "not seen"; a segment has no class
  3  the same place: both ends and the type of a junction, the length of an insertion, the stretch of a repeat (one
     copy alone is none), the edges and copies of a segment
  4  the files: the head, the checksum, the version that goes up only when the rows change; no name in them
  5  leaving a row out: never without a limit, with too few normals, or for another class; and the three things
     that always stay: a name of the dictionary, a hotspot, a pathogenic variant of a germline gene
  6  from the results of three made-up normals to the lists: a junction of two of them, one that is
     whole on GRCh38, rearrangements of a receptor locus with and without the same base, small variants, a
     repeat, a segment, the regions that read low, the hotspots with the depth at which a change stands out, the short read list;
     from the small records of the normals the same rows
  7  the marks of a sample, those of a region with other edges and of one that reads low in every normal, and of a normal that is read against the others; lists that were changed by hand or
     not written together stop
  8  the step: the scripts it names, its tables, who reads them, the path and the checksum

  python3 tests/test_normal_lists.py        needs pysam
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
sys.path.insert(0, str(REPO / "tests"))
import cnv_normals  # noqa: E402
import normal_lists as lists  # noqa: E402
import normal_reads  # noqa: E402
import normal_record  # noqa: E402
import test_normal_reads as made  # noqa: E402

ASSETS = REPO / "assets"
RULES = ASSETS / "normal_list_rules.tsv"
PASSES, FAILURES = 0, []
Q = made.CONTIG
KEY = ["Chr", "Start", "End", "Ref", "Alt"]
PERSON = "MADEUPNAME"


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:900]}")


def stops(work, words=""):
    try:
        work()
    except lists.ListError as exc:
        return words in str(exc)
    return False


def one(number, k, n, back=0, reads_back=0, bad=0, whole="."):
    return lists.Counts(str(number), k, back, n, reads_back, bad, whole)


def the_rules(tmp):
    rules, words = lists.load_rules(RULES)
    text = RULES.read_text()
    check("1 the rules of the pipeline are read", set(lists.NUMBERS) < set(rules) and set(words) == set(lists.WORDS))
    check("1 no limit is set, and all are provisional", rules[lists.LIMIT] is None and "All limits are provisional" in text)
    check("1 the words", words["seen"].format(seen=2, of=3) == "in 2 of 3 normals")

    def changed(new):
        path = tmp / "rules.tsv"
        path.write_text(new)
        return lambda: lists.load_rules(path)
    line = next(ln for ln in text.splitlines() if ln.startswith("seen_min_reads"))
    check("1 a rule that is missing stops", stops(changed(text.replace(line + "\n", "")), "seen_min_reads"))
    check("1 a rule twice stops", stops(changed(text + line + "\n"), "twice"))
    check("1 an unknown rule stops", stops(changed(text + "other\t1\treads\tx\n"), "other"))
    check("1 a rule that is no number stops", stops(changed(text.replace("seen_min_reads\t2", "seen_min_reads\ttwo")), "whole number"))
    return rules, words


def classes(rules, words):
    def kind(records, what="junctions", run=0):
        return lists.class_of(records, rules, what, run)
    check("2 one half, one normal", kind([one(1, 10, 20), one(2, 0, 20)]) == lists.INHERITED)
    check("2 every read of two normals", kind([one(1, 20, 20), one(2, 18, 20)]) == lists.INHERITED)
    check("2 low in one normal alone is not settled", kind([one(1, 3, 40), one(2, 0, 40)]) == lists.NOT_SETTLED)
    check("2 low in two normals is technical", kind([one(1, 3, 40), one(2, 4, 40)]) == lists.TECHNICAL)
    check("2 low in one and one half in another is not technical", kind([one(1, 3, 40), one(2, 20, 40)]) != lists.TECHNICAL)
    check("2 whole on GRCh38 in every normal looked at", kind([one(1, 20, 40, whole="yes"), one(2, 19, 40)]) == lists.TECHNICAL)
    check("2 split on GRCh38 in one of them", kind([one(1, 20, 40, whole="yes"), one(2, 19, 40, whole="no")]) == lists.INHERITED)
    check("2 on badly placed reads", kind([one(1, 20, 40, bad=12)]) == lists.TECHNICAL)
    strands = [lists.Counts("1", 12, 0, 20, 20, 0, "."), lists.Counts("2", 12, 0, 20, 20, 0, ".")]
    check("2 a small variant on one strand", kind(strands, "small_variants") == lists.TECHNICAL)
    check("2 a junction has no strand to count", kind(strands) == lists.INHERITED)
    check("2 a long run of one base", kind([one(1, 20, 20)], "repeat_regions", 12) == lists.TECHNICAL and kind([one(1, 20, 20)], "repeat_regions", 9) == lists.INHERITED)
    check("2 a segment has no class", kind([one(1, 2, 8)], "segments") == lists.NOT_SETTLED)
    said = lists.said_of([one(1, 5, 9), one(2, 0, 9), one(3, 0, 3)], rules, words, "junctions")
    check("2 a normal with too few reads is not read, and does not count", said.words == "in 1 of 2 normals", said)
    said = lists.said_of([one(1, 1, 9), one(2, 0, 9)], rules, words, "junctions")
    check("2 one read is not enough", said == (0, 2, words["not_listed"], ""), said)


def matching(tmp, rules):
    import pysam
    held = lists.Junctions(200, rules["insertion_length_pct"])
    a, b = ("chr1", 10000), ("chr2", 5000)
    held.add(("TRA", a, b, 0), "x")
    held.add(("INS", a, a, 300), "i")
    for name, junction, want in (("the same", ("TRA", a, b, 0), "x"), ("200 bases off at both ends", ("TRA", ("chr1", 10200), ("chr2", 4800), 0), "x"),
                                 ("201 bases off", ("TRA", ("chr1", 10201), b, 0), None), ("another type", ("DEL", a, b, 0), None), ("another chromosome", ("TRA", a, ("chr3", 5000), 0), None),
                                 ("an insertion of a like length", ("INS", a, a, 200), "i"), ("one three times as long", ("INS", a, a, 900), None), ("a length that is not given", ("INS", a, a, 0), "i")):
        check(f"3 junction: {name}", held.find(junction) == want, held.find(junction))
    text = "GCGTACGT" + "A" * 9 + "CGTACCGTTG" + "CA" * 8 + "GGTCTGCATTGCAAG" + "TTTTT" + "GACGT" * 4
    path = tmp / "repeat.fa"
    path.write_text(f">{Q}\n{text}\n")
    fasta = pysam.FastaFile(str(path))

    def region(start, ref, alt):
        return lists.repeat_of(fasta, Q, start, ref, alt, rules["repeat_min_bp"])
    check("3 a base more, a base less, at either end of the run: one stretch", {region(8, "TA", "T")[:2], region(8, "T", "TA")[:2], region(17, "A", "AA")[:2], region(15, "AAA", "A")[:2]} == {(9, 17)})
    check("3 more and less are two kinds", region(8, "TA", "T")[2:] == ("del", "A") and region(8, "T", "TA")[2:] == ("ins", "A"))
    twice = region(28, "CAC", "C")
    check("3 a repeat of two bases, whichever is named first", twice and twice[2] == "del" and twice[3] == "AC" and region(27, "G", "GCA")[3] == "AC", twice)
    check("3 a run shorter than the limit is matched by its alleles", region(text.index("TTTTT") + 1, "TT", "T") is None)
    piece = text[43:53]
    check("3 one copy alone is a duplication and no repeat", region(53, text[52], text[52] + piece) is None, piece)
    check("3 a change of one base is none", region(9, "A", "G") is None and region(9, "AA", "G") is None)
    where = lists.Regions()
    where.add((Q, 9, 17, "del", "A"), "r")
    check("3 found again by the stretch, the kind and the unit", where.find((Q, 9, 17, "del", "A")) == "r" and where.find((Q, 9, 17, "ins", "A")) is None and where.find((Q, 18, 27, "del", "A")) is None)
    edge = rules["segment_edge_bp"]
    seg = ("chr1", 10_000_000, 50_000_000, "3", "1")
    check("3 a segment by both edges and its copies", lists.same_segment(seg, ("chr1", 10_000_000 + edge, 50_000_000 - edge, "3", "1"), edge)
          and not lists.same_segment(seg, ("chr1", 10_000_000, 50_000_001 + edge, "3", "1"), edge) and not lists.same_segment(seg, seg[:3] + ("1", "0"), edge))


def files(tmp):
    path, columns = tmp / "one.tsv", ["a", "b"]
    head = dict(panel="P", normals=3, date="2026-12-31", rules="r 1")
    first = lists.write(path, columns, [dict(a=1, b=2)], **head)
    again = lists.write(path, columns, [dict(a=1, b=2)], **dict(head, date="2027-01-01"))
    more = lists.write(path, columns, [dict(a=1, b=2), dict(a=3, b=4)], **head)
    check("4 the version goes up only when the rows change", (first["version"], again["version"], more["version"]) == (1, 1, 2))
    got, rows = lists.read(path)
    check("4 the head: panel, version, number of normals, date, rules, rows, checksum", list(got) == list(lists.HEAD) and len(rows) == 2, got)
    path.write_text(path.read_text().replace("3\t4", "3\t5"))
    check("4 a list changed by hand stops", stops(lambda: lists.read(path), "not those its head"))
    check("4 a cell with a tab stops", stops(lambda: lists.write(path, columns, [dict(a="x\ty", b=1)], **head), "tab"))
    records = [one(1, 5, 9, 2, 8, 1, "yes"), one(2, 0, 9)]
    check("4 the counts are read as they were written", lists.read_counts(lists.written(records)) == records)
    check("4 counts that cannot be read stop", stops(lambda: lists.read_counts("N1:1,2"), "cannot be read"))


def leaving_out(rules, words):
    technical = lists.said_of([one(n, 4 if n < 3 else 0, 40) for n in range(1, 22)], rules, words, "junctions")
    inherited = lists.said_of([one(n, 20, 40) for n in range(1, 22)], rules, words, "junctions")
    with_limit = dict(rules, limit_technical=2)
    check("5 without a limit nothing is left out", not lists.left_out(technical, False, 21, rules))
    check("5 with a limit and enough normals a technical place is", lists.left_out(technical, False, 21, with_limit))
    check("5 with fewer than 21 normals none is", not lists.left_out(technical, False, 20, with_limit))
    check("5 an inherited one never is", not lists.left_out(inherited, False, 21, with_limit))
    check("5 fewer normals than the limit", not lists.left_out(technical, False, 21, dict(rules, limit_technical=3)))
    check("5 what is kept stays", not lists.left_out(technical, True, 21, with_limit))


# ------------------------------------------------------------- from three normals to the marks

JUNCTION = "sv_id sv_type strands sv_len chrom_a pos_a chrom_b pos_b known_pair junction_id".split()


def variant_row(start, ref, alt, gene="GENEP", label="PASS", clinvar=".", role="no"):
    return dict(Chr=Q, Start=start, End=start + len(ref) - 1, Ref=ref, Alt=alt, Gene=gene, Filter=label, clinvar_CLNSIG=clinvar, germline_role_gene=role)


def write_rows(path, rows, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    made.table(path, [columns] + [[r.get(c, "") for c in columns] for r in rows])
    return path


REGION = ["region", "chrom", "start", "end", "call"]


def regions_of(number):
    """The regions of a made-up normal: one low in all, one in the first two, one not read in the third, one in none."""
    of = [("ALL_LOW", 1000, 2000, ("LOSS", "HOMOZYGOUS_LOSS", "LOSS")), ("TWO_LOW", 3000, 4000, ("LOSS", "LOSS", "NEUTRAL")), ("UNREAD", 5000, 6000, ("LOSS", "LOSS", None)),
          ("ONE_LOW", 7000, 8000, ("GAIN", "LOSS", "GAIN")), ("NONE_LOW", 9000, 9900, ("GAIN", "NEUTRAL", "GAIN"))]
    return [dict(region=n, chrom=Q, start=a, end=b, call=c[number - 1]) for n, a, b, c in of if c[number - 1]]


def results(tmp, number, junctions, variants, segments):
    """The published tables of one made-up normal, under a name the lists must not hold."""
    name, out = f"{PERSON}{number}", tmp / f"run{number}"
    import gzip
    write_rows(out / "t2t" / "fusions" / f"{name}.leukemia_annotated.tsv", junctions, JUNCTION)
    write_rows(out / "t2t" / "fusions" / f"{name}.junctions_on_hg38.tsv", [dict(junction_id=j["junction_id"], hg38_all_in_one_piece=j["whole"]) for j in junctions if j.get("whole")],
               ["junction_id", "hg38_all_in_one_piece"])
    plain = write_rows(out / "hg38" / "calls" / "small_variants" / name / "x.tsv", variants, list(variant_row(1, "A", "C")))
    with gzip.open(plain.parent / f"{name}.small_variants.all.tsv.gz", "wt") as fh:
        fh.write(plain.read_text())
    write_rows(out / "hg38" / "calls" / "copy_number" / name / f"{name}.cn_selected.segments.tsv", segments, "hypothesis chrom start end total_copies minor_copies altered".split())
    if number != 3:                # the third was read beside the others, and its table lies elsewhere
        write_rows(out / "t2t" / "gene_cnv" / f"{name}.gene_cnv.tsv", regions_of(number), REGION)
    return [str(number), str(out), name]


def deletion(a, b, name, whole=None, pair=""):
    return dict(sv_id=name, sv_type="DEL", strands="+-", sv_len=a - b, chrom_a=Q, pos_a=a, chrom_b=Q, pos_b=b, known_pair=pair, junction_id=name, whole=whole)


def bed(path, rows):
    path.write_text("".join("\t".join(map(str, r)) + "\n" for r in rows))
    return path


def run(script, *args):
    return subprocess.run([sys.executable, str(REPO / "bin" / script), *map(str, args)], capture_output=True, text=True)


def whole_way(tmp):
    import pysam
    text, transcripts = made.genome()
    bases = list(text)
    bases[2000:2012], bases[1999], bases[2012] = "T" * 12, "G", "G"
    text = "".join(bases)
    fasta = tmp / "ref.fa"
    fasta.write_text(f">{Q}\n{text}\n")
    pysam.faidx(str(fasta))
    exons = made.table(tmp / "transcripts.tsv", transcripts)
    cut = 700                                           # the deletion of two normals: 2300 to 3000 of the contig
    ref = text[1036]
    alt = "A" if ref != "A" else "C"

    def reads(kind):
        out = []
        for i in range(20):
            of = dict(reverse=i % 2 == 1)
            changed = {1036: alt} if kind == 1 and i < 10 else {}
            out.append((900, 1900, changed, dict(of)))
            out.append((1900, 2200, {}, dict(of, cut=(2003, 1)) if i < 9 and kind != 3 else of))
            out.append((2210, 3400, {}, dict(of, cut=(2300, cut)) if i < 10 and kind != 3 else of))
            out.append((4000, 5900, {}, dict(of, cut=(4500, 400)) if i < 10 else of))
        return out
    normals = [made.bam(tmp / f"n{k}.bam", text, reads(k)) for k in (1, 2, 3)]
    listed = made.table(tmp / "normals.tsv", [["normal", "alignment", "bytes"]] + [[n, p, p.stat().st_size] for n, p in enumerate(normals, start=1)])
    loci = made.table(tmp / "loci.tsv", [["entry", "locus"], ["MADE_LOCUS", "a made-up receptor"]])
    genes = bed(tmp / "genes.bed", [(Q, 900, 3000, "GENEP"), (Q, 4000, 5990, "MADE_LOCUS")])
    segment = dict(hypothesis="1", chrom=Q, start=1, end=5_000_000, total_copies="3", minor_copies="1", altered="yes")
    small = [variant_row(1037, ref, alt), variant_row(1200, text[1199], "A" if text[1199] != "A" else "C", label="COMMON_POLYMORPHISM")]
    short = variant_row(2003, "TT", "T", label="LOW_IMPACT")
    given = []
    for k in (1, 2, 3):
        junctions = [deletion(4500, 4900, f"J{k}L", whole="yes")]
        if k != 3:
            # the caller places the second one 40 bases off
            junctions += [deletion(2300 + 40 * (k - 1), 3000, f"J{k}D", whole="yes" if k == 1 else None)]
        junctions += [dict(deletion(4100 + 30 * k, 5700, f"J{k}R"))]              # the receptor of each person: never one base twice
        given += ["--normal", *results(tmp, k, junctions, (small if k == 1 else small[1:]) + ([short] if k == 2 else []), [segment] if k == 1 else [dict(segment, altered="no")])]
    hotspots = made.table(tmp / "hotspots.tsv", [["Gene", "Hotspot", "Match_Type", "Disease_Context"], ["GENEP", "R5", "residue", "MADE"], ["GENEP", "G12D", "specific_aa", "MADE"]])
    regions = made.table(tmp / "regions.tsv", [["gene", "hotspot", "first_residue", "last_residue", "basis"]])
    old = made.table(tmp / "old.tsv", ["chrom start end match_mode pos_exact ref_exact alt_exact gene reason evidence date_added derived_from_assay".split(),
                                       [Q, 1036, 1037, "exact", 1037, ref, alt, "GENEP", "made up", "x", "x", "short"], [Q, 1300, 1310, "region_indel", ".", ".", ".", "GENEP", "made up", "x", "x", "short"],
                                       [Q, 3500, 3510, "region_indel", ".", ".", ".", ".", "outside", "x", "x", "short"]])
    folder = tmp / "lists"
    shared = ["--rules", RULES, "--evidence-rules", ASSETS / "al_evidence_rules.tsv", "--fact-rules", ASSETS / "alignment_fact_rules.tsv", "--regions", regions, "--transcripts", exons]
    making = ["--panel", "MADE_PANEL", *given, "--normals-t2t", listed, "--normals-hg38", listed, "--reference-hg38", fasta, "--genes-t2t", genes, "--genes-hg38", genes, "--receptor-loci", loci,
              "--hotspots", "MADE_PANEL", hotspots, "--blacklist", old, "--read-rules", ASSETS / "normal_read_rules.tsv",
              "--date", "2026-12-31", "--output-dir", folder, *shared]
    check("6 a normal without a table of its regions stops", "1 of its results are not there: regions" in run("derive_normal_lists.py", *making).stderr)
    making += ["--region-table", 3, write_rows(tmp / "third.gene_cnv.tsv", regions_of(3), REGION)]
    done = run("derive_normal_lists.py", *making)
    if not check_done("6 the lists are written", done):
        return
    got = {name: lists.read(folder / f"{name}.tsv")[1] for name in lists.KEYS}
    by_place = {(r["pos_a"], r["pos_b"]): r for r in got["junctions"]}
    check("6 junctions: the one of two normals once, and the one of the locus that comes back to the base", set(by_place) == {("2300", "3000"), ("4500", "4900")}, by_place)
    check("6 in 2 of 3, whole on GRCh38 where it was looked at", by_place.get(("2300", "3000"), {}).get("said") == "in 2 of 3 normals" and by_place[("2300", "3000")]["class"] == "technical", by_place)
    check("6 in 3 of 3", by_place[("4500", "4900")]["said"] == "in 3 of 3 normals")
    check("6 small variants: the called one with its count, and none the population databases know",
          [(r["Start"], r["said"], r["class"]) for r in got["small_variants"]] == [("1037", "in 1 of 3 normals", "inherited")], got["small_variants"])
    check("6 the repeat, called in one normal and counted in all", [(r["start"], r["end"], r["kind"], r["said"], r["class"]) for r in got["repeat_regions"]] == [("2001", "2012", "del", "in 2 of 3 normals", "technical")],
          got["repeat_regions"])
    check("6 the segment of one normal", [(r["start"], r["said"], r["class"]) for r in got["segments"]] == [("1", "in 1 of 3 normals", "not settled")], got["segments"])
    check("6 the regions that read low in a normal, and in which", [(r["region"], r["seen_in"], r["read_in"], r["said"]) for r in got["low_regions"]] == [
        ("ALL_LOW", "1,2,3", "1,2,3", "in 3 of 3 normals"), ("TWO_LOW", "1,2", "1,2,3", "in 2 of 3 normals"), ("UNREAD", "1,2", "1,2", "in 2 of 2 normals"), ("ONE_LOW", "2", "1,2,3", "in 1 of 3 normals")],
          got["low_regions"])
    spots = {(r["hotspot"], r["change"].split(" ")[0]): r for r in lists.read(folder / "hotspots.tsv")[1]}
    first = spots.get(("GENEP R5", "any"), {})
    check("6 the hotspots: reads and changed reads of all normals, and what would stand above them", first.get("reads") == "60" and first.get("changed") == "0" and first["lowest_above_at_50"].isdigit(), spots)
    check("6 a change of the CpG kind has a row of its own", any("CpG" in r["kind"] for r in spots.values()), spots)
    rows = lists.read(folder / "short_read_list.tsv")[1]
    check("6 the short read list: the rows in a gene, each with a proposal", [(r["row"], r["proposal"].split(":")[0]) for r in rows] == [("1", "keep"), ("2", "propose to remove for this panel")], rows)
    every = "".join(p.read_text() for p in folder.iterdir())
    check("6 no list names a person", PERSON not in every)
    sums = dict(reversed(ln.split("  ")) for ln in (folder / "MD5SUMS.txt").read_text().splitlines())
    check("6 a checksum of every list", set(sums) == {p.name for p in folder.glob("*.tsv")} and all(lists.checksum((folder / n).read_text()) == s for n, s in sums.items()), sums)
    records = [recorded(tmp, k, p, fasta) for k, p in enumerate(normals, start=1)]
    of_t2t, of_records = (made.table(tmp / f"{f}.tsv", [["normal", "alignment", "bytes"]] + [[n, p / f, (p / f).stat().st_size] for n, p in enumerate(records, start=1)]) for f in (normal_record.T2T, normal_record.HG38))
    from_records = list(making)
    for option, value in (("--normals-t2t", of_t2t), ("--normals-hg38", of_records), ("--output-dir", tmp / "lists_of_records")):
        from_records[from_records.index(option) + 1] = value
    done = run("derive_normal_lists.py", *from_records)
    if check_done("6 the lists are written from the small records as well", done):
        check("6 and every row is the same", {p.name: p.read_text() for p in folder.iterdir()} == {p.name: p.read_text() for p in (tmp / "lists_of_records").iterdir()})
    done = run("derive_normal_lists.py", *making)
    check("6 written again, the version stays", all(lists.read_head(p)["version"] == "1" for p in folder.glob("*.tsv")), done.stderr)

    sample = made.bam(tmp / "sample.bam", text, reads(3)[:-1])
    junctions = write_rows(tmp / "s.junctions.tsv", [deletion(2350, 3010, "J1", pair="t(1;2)"), deletion(4500, 4900, "J2"), deletion(1000, 1500, "J3"), dict(deletion(1, 9, ""), junction_id="")], JUNCTION)
    variants = write_rows(tmp / "s.variants.tsv", [
        small[0], small[1], variant_row(2005, "TTT", "T"), variant_row(1013, text[1012], "A" if text[1012] != "A" else "C"),
        variant_row(1300, "A" if text[1299] != "A" else "C", "G", clinvar="Pathogenic/Likely_pathogenic", role="yes"),
        variant_row(1301, "A", "G", clinvar="Conflicting_classifications_of_pathogenicity", role="yes"), variant_row(1302, "A", "G", clinvar="Pathogenic")], list(small[0]))
    places = write_rows(tmp / "s.gene_cnv.tsv", [dict(region=n, chrom=Q, start=a, end=b) for n, a, b in (
        ("SAME", 1000, 2000), ("OTHER_EDGES", 1100, 2050), ("HALF", 1000, 1500), ("SECOND", 3000, 4000), ("THIRD", 5000, 6000), ("LAST", 9000, 9900))], REGION[:4])
    depths = write_rows(tmp / "s.qc.tsv", [dict(region="ONLY_DEPTH", chrom=Q, start=1000, end=2100), dict(region="SAME", chrom=Q, start=1, end=2)], REGION[:4])
    segments = write_rows(tmp / "s.cn_h2.segments.tsv", [segment, dict(segment, start=9_000_000), dict(segment, chrom="chrZ", altered="no")], [c for c in segment if c != "hypothesis"])

    def marking(prefix, bam, *more):
        done = run("mark_normal_lists.py", "--lists", folder, "--reference", fasta, "--bam", bam, "--junctions", junctions, "--variants", variants, "--segments", segments, "--regions-of", places, depths, "--hotspots", hotspots,
                   "--output-prefix", tmp / prefix, *shared, *more)
        return done, {what: list(made.read(tmp / f"{prefix}.normals_{what}.tsv")) for what in ("junctions", "variants", "segments", "regions")} if done.returncode == 0 else {}
    done, got = marking("s", sample, "--normals", listed)
    if not check_done("7 the rows of a sample are marked", done):
        return
    said = {r["junction_id"]: (r["normals_list"], r["normals_keeps"]) for r in got["junctions"]}
    check("7 junctions", said == {"J1": ("in 2 of 3 normals (technical)", "a rearrangement with a name"), "J2": ("in 3 of 3 normals (technical)", "none"), "J3": ("in no list of the normals", "none")}, said)
    said = [(r["normals_list"], r["normals_keeps"]) for r in got["variants"]]
    check("7 small variants: listed, common, by the repeat, at a hotspot, pathogenic in a germline gene", said == [
        ("in 1 of 3 normals (inherited)", "none"), ("not listed: common in the population", "none"), ("in 2 of 3 normals (technical)", "none"), ("in no list of the normals", "a hotspot of the panel"),
        ("in no list of the normals", "a pathogenic variant of a gene of the germline list"), ("in no list of the normals", "none"), ("in no list of the normals", "none")], said)
    said = [r["normals_list"] for r in got["segments"]]
    check("7 segments: found, not found, not altered", said == ["in 1 of 3 normals (not settled)", "in no list of the normals", "none"], said)
    check("7 the hypothesis is the number in the name of the file", {r["source_label"] for r in got["segments"]} == {"2"})
    check("7 nothing is left out", {r["normals_left_out"] for what, rows in got.items() for r in rows if what != "regions"} == {"no"})
    every = "Reads low in every normal: a loss cannot be told from depth here."
    said = {r["region"]: (r["normals_low"], r["reads_low"]) for r in got["regions"]}
    check("7 the regions: by their place, whatever the panel calls them, and the words only where every normal reads low", said == {
        "SAME": ("low in 3 of 3 normals", every), "OTHER_EDGES": ("low in 3 of 3 normals", every), "HALF": ("none", "none"), "SECOND": ("low in 2 of 3 normals", "none"),
        "THIRD": ("low in 2 of 2 normals", every), "LAST": ("none", "none"), "ONLY_DEPTH": ("low in 3 of 3 normals", every)}, said)
    done, got = marking("n1", normals[0], "--normals", listed)
    said = {r["region"]: (r["normals_low"], r["reads_low"]) for r in got["regions"]}
    check("7 a region of a normal is read against the others; one normal alone is not every normal", said["SAME"] == ("low in 2 of 2 normals", every)
          and said["SECOND"] == ("low in 1 of 2 normals", "none") and said["THIRD"] == ("low in 1 of 1 normals", "none"), said)
    said = {r["junction_id"]: r["normals_list"] for r in got["junctions"]}
    check("7 a normal is read against the others", said["J1"].startswith("in 1 of 2 normals") and got["variants"][0]["normals_list"] == "in no list of the normals", (said, got["variants"][0]))

    done, again = marking("r1", normals[0], "--normals", of_records)
    check("7 the same where the table names the small records, the normal's own among them", again == got, done.stderr)

    # a limit, and as many normals as it needs: the technical rows go, the named one stays
    limited, twenty = tmp / "limited.tsv", tmp / "twenty"
    limited.write_text(RULES.read_text().replace("limit_technical\tnone", "limit_technical\t2").replace("limit_from_normals\t21", "limit_from_normals\t3"))
    shared[1] = limited
    twenty.mkdir()
    done, got = marking("l", sample, "--normals", listed)
    left = {r["junction_id"]: r["normals_left_out"] for r in got["junctions"]} if got else done.stderr
    check("7 with a limit the technical place is left out and the named rearrangement stays", left == {"J1": "no", "J2": "yes", "J3": "no"}, left)
    shared[1] = RULES
    other = folder / "junctions.tsv"
    keep = other.read_text()
    other.write_text(keep.replace("# panel: MADE_PANEL", "# panel: OTHER"))
    check("7 lists that were not written together stop", "written together" in marking("x", sample)[0].stderr)
    other.write_text(keep.replace("in 3 of 3", "in 1 of 3"))
    check("7 a list changed by hand stops", "not those its head" in marking("x", sample)[0].stderr)


def recorded(tmp, number, alignment, fasta):
    """The record of a made-up normal: one contig is both references, so both of its files lie in one alignment."""
    import pysam
    rules = cnv_normals.read_rules(ASSETS / "normal_record_rules.tsv", normal_record.RULES)
    folder = tmp / f"record_{number}"
    folder.mkdir()
    normal_record.make_reads(alignment, alignment, fasta, [normal_record.base_sums(fasta)] * 2, folder, rules, 10, 2)
    with pysam.AlignmentFile(str(alignment)) as bam:
        known = " ".join(normal_reads.known_by(alignment, bam))
    cnv_normals.write_table(folder / normal_record.HEAD, {}, ("key", "value"), [("normal", number), ("record_version", 1), ("base_min_quality", 10), ("known_by", known)])
    return folder


def check_done(name, done):
    check(name, done.returncode == 0, done.stderr)
    return done.returncode == 0


def step():
    module = (REPO / "modules" / "local" / "normal_list_marks.nf").read_text()
    flow, settings, config = (REPO / "workflows" / "al_awgs.nf").read_text(), (REPO / "conf" / "modules.config").read_text(), (REPO / "nextflow.config").read_text()
    here, todo, used = {p.stem for p in (REPO / "bin").glob("*.py")}, ["mark_normal_lists"], set()
    while todo:
        for name in set(re.findall(r"^import (\w+)", (REPO / "bin" / f"{todo.pop()}.py").read_text(), re.M)) & here - used:
            used.add(name)
            todo.append(name)
    check("8 the module names every script the step rests on", all(f"{n}.py" in module for n in used), [n for n in used if f"{n}.py" not in module])
    for what in ("junctions", "variants", "segments", "regions"):
        check(f"8 {what}: made, with a stub, published and handed to the report", f"{{meta.id}}.normals_{what}.tsv" in module.split("stub:")[1] and "withName: NORMAL_LIST_MARKS {" in settings
              and re.search(rf"normals_{what}\s+: params\.normal_lists \? NORMAL_LIST_MARKS\.out\.{what}\s*: Channel\.empty\(\)", flow) is not None)
    check("8 no other step reads the marks", len(re.findall(r"NORMAL_LIST_MARKS\.out", flow)) == 4)
    found = re.search(r"normal_lists\s+= (.*)\n\s+normal_lists_md5\s+= (.*)", config)
    check("8 the lists are a path and a checksum, or null", found and (found.group(1) == "null") == (found.group(2) == "null"), found and found.groups())
    tracked = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True).stdout
    check("8 no list lies in the repository", "seen_in\tread_in" not in "".join(p.read_text(errors="replace") for p in (REPO / "assets").glob("*.tsv")) and "normal_lists/" not in tracked)


def main():
    with tempfile.TemporaryDirectory(prefix="normal_lists_") as folder:
        tmp = Path(folder)
        rules, words = the_rules(tmp)
        classes(rules, words)
        matching(tmp, rules)
        files(tmp)
        leaving_out(rules, words)
        whole_way(tmp)
    step()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
