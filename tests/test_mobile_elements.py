#!/usr/bin/env python3
"""
test_mobile_elements.py

A junction with one end in a mobile element of the known places (bin/known_places.py, bin/mobile_elements.py).
Every place, table and read here is made up; no element of a genome is meant.

  1. the table    the words that ask to look stand beside a junction with one end in the element, whichever end and
                  whatever the partner, a little beside the element too; not with both ends in it; the row of a
                  junction goes first. An element with one row, two alike or a "yes" stops
  2. the reads    the element inserted whole, forwards and backwards, its edges called as two junctions; the same with
                  one edge called and the other only in the reads: no event. One edge alone; both edges at two places
                  too far apart; a rearrangement whose break falls into the element, both of its halves read; a read
                  that runs on beyond the element; a partner in a receptor locus: the words that ask to look
  3. the table    nothing but the two cells changes; without such a junction the file is the same byte for byte
  4. the tier     "not an event" where the reads show it of every record; else that of the dictionary
  5. the wiring   the step hands the places, the loci and the gene model; every panel with places has the limit

  python3 tests/test_mobile_elements.py        needs pysam
"""

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

import pysam

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "bin"), str(REPO / "bin" / "report_builder")]
import event_table  # noqa: E402
import known_places  # noqa: E402

PASSES, FAILURES = 0, []
LOOK, WHOLE = "Look at it.", "The element was inserted."
FIRST, LAST = 50001, 52000                       # the element on the made-up chromosome E
CHROMS = {"E": 200000, "P": 200000, "L": 200000}
RULES = {"min_molecules": 3, "min_callers": 2, "callers_counted": "Sniffles,CuteSV", "molecule_window_bp": 500, "molecule_min_mapq": 1, "junction_tolerance_bp": 200,
         "exchange_pairing_bp": 5000, "named_gene_fallback_bp": 100000, "mobile_element_gap_bp": 50}


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print("FAIL", name, str(detail)[:600])


def places_file(path, rows):
    path.write_text("\t".join(known_places.COLUMNS) + "\n" + "".join("\t".join(map(str, r)) + "\n" for r in rows))
    return path


def element(event, words, start=FIRST, last=LAST):
    return ["mobile_element", "E", start, last, "", "", "", "any", "not counted", "not counted", event, words, "made up"]


BOTH = [element("no", WHOLE), element("not said", LOOK)]


def alignments(name, parts):
    """The records of one read: parts in the order of the read, (chrom, first base, last base, forward)."""
    lengths = [last - first + 1 for _c, first, last, _f in parts]
    total, cigars = sum(lengths), []
    for n, (_c, _a, _b, forward) in enumerate(parts):
        before, after = sum(lengths[:n]), total - sum(lengths[:n + 1])
        before, after = (before, after) if forward else (after, before)
        cigars.append((f"{before}S" if before else "") + f"{lengths[n]}M" + (f"{after}S" if after else ""))
    out = []
    for n, (chrom, first, _last, forward) in enumerate(parts):
        r = pysam.AlignedSegment(HEADER)
        r.query_name, r.reference_id, r.reference_start, r.mapping_quality, r.cigarstring = name, list(CHROMS).index(chrom), first - 1, 60, cigars[n]
        r.flag = (0 if forward else 16) | (2048 if n else 0)
        r.query_sequence = "A" * total
        r.set_tag("SA", "".join(f"{c},{a},{'+' if f else '-'},{cigars[k]},60,0;" for k, (c, a, _b, f) in enumerate(parts) if k != n))
        out.append(r)
    return out


HEADER = pysam.AlignmentHeader.from_dict({"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": n, "LN": s} for n, s in CHROMS.items()]})


def alignment(path, reads):
    records = [r for n, parts in enumerate(reads) for r in alignments(f"read{n}", parts)]
    with pysam.AlignmentFile(str(path), "wb", header=HEADER) as out:
        for r in sorted(records, key=lambda r: (r.reference_id, r.reference_start)):
            out.write(r)
    pysam.index(str(path))
    return path


def row(a, b, **more):
    return dict(dict(sv_id=f"{a}{b}", sv_type="TRA", strands="++", chrom_a=a[0], pos_a=str(a[1]), chrom_b=b[0], pos_b=str(b[1]), known_place=LOOK, known_place_event="not said", other="kept"), **more)


def table(tmp):
    held = known_places.load(places_file(tmp / "places.tsv", BOTH + [["junction", "E", 50900, 51100, "P", 900, 1100, "any", "not counted", "not counted", "yes", "Another.", "made up"]]), 200, 50)

    def of(a, b):
        return known_places.cells(held, dict(chrom_a=a[0], pos_a=a[1], chrom_b=b[0], pos_b=b[1], sv_type="TRA", strands="++"))
    asked = {known_places.COLUMN: LOOK, known_places.EVENT_COLUMN: "not said"}
    for name, a, b in (("first end", ("E", 51500), ("P", 7000)), ("second end", ("P", 7000), ("E", 51500)), ("a little beside", ("E", LAST + 50), ("P", 7)), ("the same chromosome", ("E", 51500), ("E", 900))):
        check(f"1 {name}", of(a, b) == asked, of(a, b))
    check("1 further beside", of(("E", LAST + 51), ("P", 7))[known_places.COLUMN] == "")
    check("1 both ends in it", of(("E", 50100), ("E", 51500))[known_places.COLUMN] == "")
    check("1 the row of a junction goes first", of(("E", 51000), ("P", 1000))[known_places.COLUMN] == "Another.")
    for name, rows in (("one row", BOTH[:1]), ("the other alone", BOTH[1:]), ("two alike", [BOTH[1], BOTH[1]]), ("a yes", [BOTH[0], element("yes", LOOK)]), ("two elements in one", [BOTH[0], element("not said", LOOK, FIRST + 1)])):
        try:
            known_places.load(places_file(tmp / "bad.tsv", rows), 200, 50)
            check(f"1 stops: {name}", False)
        except known_places.PlaceError:
            check(f"1 stops: {name}", True)


# One read over each edge. The element stands at P:10000|9987, with 14 bases of the partner doubled.
LEFT, RIGHT = ("P", 9001, 10000, True), ("P", 9987, 11000, True)
EDGE_1, EDGE_2 = ("E", FIRST, FIRST + 800, True), ("E", LAST - 800, LAST, True)
back = lambda parts: [(c, a, b, not f) for c, a, b, f in reversed(parts)]
CASES = {
    "inserted, both edges called": ([[LEFT, EDGE_1], back([EDGE_2, RIGHT])], [(("P", 10000), ("E", FIRST)), (("P", 9987), ("E", LAST))], True),
    "inserted, one edge called and the other in one read": ([[LEFT, EDGE_1]] * 5 + [[EDGE_2, RIGHT]], [(("P", 10000), ("E", FIRST))], True),
    "inserted backwards, one edge called": ([[LEFT, (*EDGE_2[:3], False)]] * 5 + [[(*EDGE_1[:3], False), RIGHT]], [(("E", LAST - 72), ("P", 10000))], True),
    "one read through the whole": ([[LEFT, ("E", FIRST, LAST, True), RIGHT]], [(("P", 10000), ("E", FIRST))], True),
    "one edge alone": ([[LEFT, EDGE_1]] * 9, [(("P", 10000), ("E", FIRST))], False),
    "both edges, one piece of the partner": ([[LEFT, EDGE_1], [LEFT, (*EDGE_2[:3], False)]], [(("P", 10000), ("E", FIRST))], False),
    "the two places too far apart": ([[LEFT, EDGE_1], [EDGE_2, ("P", 9900, 11000, True)]], [(("P", 10000), ("E", FIRST))], False),
    "a break in the element, both halves": ([[LEFT, ("E", 51000, 53000, True)], [("E", 49000, 50999, True), RIGHT]], [(("P", 10000), ("E", 51000))], False),
    "a break at its edge, both halves": ([[LEFT, ("E", FIRST, 54000, True)], [("E", 48000, FIRST - 1, True), RIGHT]], [(("P", 10000), ("E", FIRST))], False),
    "no read there": ([[("P", 100, 900, True), ("E", 100, 900, True)]], [(("P", 10000), ("E", FIRST))], False),
}


def run(tmp, rows, reads, text="# head\n"):
    names = list(row(("P", 1), ("E", 1)))
    (tmp / "in.tsv").write_text(text + "\t".join(names) + "\n" + "".join("\t".join(r[n] for n in names) + "\n" for r in rows))
    (tmp / "rules.tsv").write_text("rule\tvalue\tunit\tmeaning\n" + "".join(f"{k}\t{v}\tx\tx\n" for k, v in RULES.items()))
    (tmp / "loci.tsv").write_text("entry\tlocus\nREC\ta receptor\n")
    (tmp / "genes.bed").write_text("L\t5000\t20000\tREC\nP\t5000\t20000\tGENE1\n")
    done = subprocess.run([sys.executable, str(REPO / "bin" / "mobile_elements.py"), "--table", tmp / "in.tsv", "--bam", alignment(tmp / "a.bam", reads), "--known-places", places_file(tmp / "p.tsv", BOTH),
                           "--rules", tmp / "rules.tsv", "--receptor-loci", tmp / "loci.tsv", "--panel-genes-bed", tmp / "genes.bed", "--output", tmp / "out.tsv"], capture_output=True, text=True)
    if done.returncode:
        check("2 the script ends well", False, done.stderr)
        return []
    lines = (tmp / "out.tsv").read_text().splitlines()
    return list(csv.DictReader([ln for ln in lines if not ln.startswith("#")], delimiter="\t"))


def reads_(tmp):
    for name, (reads, junctions, there) in CASES.items():
        rows = [row(*j) for j in junctions]
        got = run(tmp, rows, reads)
        want = [dict(r, known_place=WHOLE, known_place_event=known_places.INSERTED) if there else r for r in rows]
        check(f"2 {name}: {'no event' if there else 'look at it'}, and no other cell changes", got == want, got)
    there = [[("L", a, b, f) if c == "P" else (c, a, b, f) for c, a, b, f in parts] for parts in CASES["inserted, both edges called"][0]]
    rows = [row(("L", 10000), ("E", FIRST)), row(("L", 9987), ("E", LAST))]
    check("2 a partner in a receptor locus: look at it, whatever the reads show", run(tmp, rows, there) == rows)
    plain = [row(("P", 10000), ("L", 700), known_place="", known_place_event="")]
    run(tmp, plain, CASES["one edge alone"][0])
    check("3 without such a junction the file is the same", (tmp / "in.tsv").read_bytes() == (tmp / "out.tsv").read_bytes())
    run(tmp, rows + plain, there)
    check("3 the lines before the header stay", (tmp / "out.tsv").read_text().startswith("# head\nsv_id\t"))


def tier():
    ways = {r.split("\t")[1]: r.split("\t")[2] for r in (REPO / "assets" / "report_event_columns.tsv").read_text().splitlines() if r.startswith("rearrangement_events\t")}
    IN, NO = known_places.INSERTED, "no"
    made = [("whole", IN, "no"), ("whole", IN, "no"), ("one of two", IN, "no"), ("one of two", "not said", "no"), ("look", "not said", "no"), ("place", NO, "yes"), ("split", NO, "no")]
    cells = dict(zip(("event_id", "known_place_event", "hg38_all_in_one_piece"), ([r[n] for r in made] for n in range(3))))
    cells.update(tier=["risk"] * len(made), known_pair=["NAMED"] * len(made), lesion=[""] * len(made), reads=["1"] * len(made))
    _names, out = event_table.derive(cells, len(made), {"key": "event_id", "lead": "reads:desc", "name": "known_pair"}, [("event", "key")] + [(c, ways[c]) for c in ("tier", "dictionary_tier")], {}, ["", "none", "not stated"], "a test")
    got = dict(zip(out["event"], zip(out["tier"], out["dictionary_tier"])))
    none, stays = ("not an event", "risk"), ("risk", "risk")
    check("4 not an event only where the reads show it of every record", got == {"whole": none, "one of two": stays, "look": stays, "place": none, "split": stays}, got)


def wiring():
    module, flow, config = ((REPO / p).read_text() for p in ("modules/local/junction_evidence.nf", "subworkflows/local/t2t_track.nf", "conf/panels.config"))
    check("5 the step", "mobile_elements.py --table evidence_in.tsv" in module and "--table  placed.tsv" in module and "cp evidence_in.tsv placed.tsv" in module)
    call = flow[flow.index("            JUNCTION_EVIDENCE("):flow.index("            MERGE_TRANSLOCATIONS(")]
    check("5 is handed what it needs", all(word in call for word in ("known_places", "receptor_loci", "gene_model_t2t")))
    check("5 the limit stands in the rules", "\nmobile_element_gap_bp\t50\tbp\t" in (REPO / "assets" / "al_evidence_rules.tsv").read_text() and config.count("known_places = ") == config.count("evidence_rules = "))
    held = known_places.load(REPO / "assets" / "known_places_t2t.tsv", 200, 50)
    check("5 the table of the panels loads, with its elements", any("element" in p for p in held))


with tempfile.TemporaryDirectory(prefix="mobile_elements_") as folder:
    table(Path(folder))
    reads_(Path(folder))
tier()
wiring()
print(f"{PASSES} passed, {len(FAILURES)} failed")
sys.exit(1 if FAILURES else 0)
