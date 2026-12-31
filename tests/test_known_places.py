#!/usr/bin/env python3
"""
test_known_places.py

Places where a junction is known not to be what it seems (bin/known_places.py): the words
of a panel's table beside every junction that lies there. Every table here is made up.

The table
  1. both ends             a junction has the words when both its ends lie in the ranges, in
                           either order, at the edges of the ranges too; not when one end or
                           both lie one base outside
  2. one end               the words of one_end stand where one end alone lies there,
                           whichever end; where both ends are those of a row of kind junction,
                           the words of that row stand
  3. the type              a row holds for the type it names, read by the orientation; any for all
  4. the normals           {normals} is the cell normals; a table that names them without a
                           count stops
  5. what stops            an end that reaches further than the tolerance, a second end in a row
                           of one_end, an unknown kind or type, an empty word, another header,
                           an unknown word for the event, one end alone that says there is one or none
The steps
  6. the annotator         writes the columns known_place and known_place_event with the option,
                           and no other cell of the table changes; without it there are none; the
                           option without the evidence rules stops
  7. the normals           bin/derive_known_place_normals.py writes the counts and nothing else;
                           with --seen-in it adds a row for a junction at both edges of a segment
                           that two samples have and a normal carries, and none for one that a
                           single sample has, that no normal carries, or that the table has
  8. the wiring            the module hands the table of a panel that names one, and none for a
                           panel without; the panel's table loads, and names no normal
The report
  9. the event             has the words of its records; "not stated" where the source has no
                           such column
     and its tier          "not an event" where every record says so and every read of it runs through
                           in one piece on GRCh38, the dictionary's else and
                           where the source has no such column; the dictionary's tier beside it
 10. the figure "names A with B" gives the name with the words in brackets
 11. the changes of copy number carry the words of a segment, and none for a whole chromosome

Usage
-----
  python3 tests/test_known_places.py
"""

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ASSETS = REPO / "assets"
sys.dont_write_bytecode = True
sys.path[:0] = [str(REPO / "bin"), str(REPO / "bin" / "report_builder")]
import build_report  # noqa: E402
import change_table  # noqa: E402
import column_store  # noqa: E402
import evidence_rules  # noqa: E402
import event_table  # noqa: E402
import facts_beside  # noqa: E402
import known_places  # noqa: E402
import report_config  # noqa: E402

PASSES, FAILURES = 0, []
RULES = ASSETS / "al_evidence_rules.tsv"
TOLERANCE = evidence_rules.load(RULES)["junction_tolerance_bp"]
ROWS = [
    ["junction", "chr1", "1000", "1400", "chr1", "9000", "9400", "DEL", "2 of 3", "2 of 3", "yes", "Made up, in {normals} normals.", "made up"],
    ["one_end", "chr1", "9000", "9400", "", "", "", "any", "not counted", "not counted", "not said", "One end made up.", "made up"],
    ["junction", "chr2", "5000", "5200", "chr3", "700", "800", "any", "1 of 3", "1 of 3", "no", "Between two.", "made up"],
    ["junction", "chr4", "5000", "5200", "chr4", "7000", "7200", "INV", "1 of 3", "1 of 3", "not said", "Turned.", "made up"],
]


def alignment_of(path, head, reads):
    """An alignment in which this many reads span the deletion of the first row."""
    import pysam
    with pysam.AlignmentFile(str(path), "wb", header=head) as out:
        for n in range(reads):
            read = pysam.AlignedSegment(out.header)
            read.query_name, read.reference_id, read.reference_start, read.mapping_quality = f"few{n}", 0, 700 + n, 60
            read.cigarstring, read.query_sequence, read.flag = f"{500 - n}M8000D500M", "A" * (1000 - n), 0
            out.write(read)
    pysam.index(str(path))
    return str(path)


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:500]}")


def write(path, rows, header=None):
    path.write_text("# made up\n" + "\t".join(header or known_places.COLUMNS) + "\n" + "".join("\t".join(r) + "\n" for r in rows))
    return path


def stops(path, rows, header=None):
    try:
        known_places.load(write(path, rows, header), TOLERANCE)
    except known_places.PlaceError as exc:
        return str(exc)
    return None


def junction(a, b, kind="DEL", strands="+-"):
    return {"chrom_a": a[0], "pos_a": str(a[1]), "chrom_b": b[0], "pos_b": str(b[1]), "sv_type": kind, "strands": strands}


def table(path):
    with open(path, newline="") as fh:
        reader = csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t")
        return list(reader), reader.fieldnames


def annotated(tmp, vcf, name, *more):
    out = tmp / name
    done = subprocess.run([sys.executable, str(REPO / "bin" / "annotate_al_fusions.py"), "--vcf", str(vcf), "--panel-bed", str(ASSETS / "aWGS_AL_v2_t2t_chr.bed"),
                           "--gene-model", str(ASSETS / "aWGS_AL_v2_t2t_genes_chr.bed"), "--cytoband-bed", str(ASSETS / "chm13v2.0_cytobands_allchrs.bed"),
                           "--dictionary", str(ASSETS / "al_fusion_dictionary.tsv"), "--anchors", str(ASSETS / "al_fusion_anchors.tsv"), "--panel", "AL_v2",
                           "--disease-scope", "ANY", "--sample", "made_up", "--output", str(out), *more], capture_output=True, text=True)
    return done, out


def main():
    with tempfile.TemporaryDirectory(prefix="known_places_") as folder:
        tmp = Path(folder)
        places = known_places.load(write(tmp / "places.tsv", ROWS), TOLERANCE)

        def said(*args, **more):
            return known_places.words(places, junction(*args, **more))

        # ---- 1 and 4
        words = "Made up, in 2 of 3 normals."
        check("1 both ends lie there", said(("chr1", 1200), ("chr1", 9200)) == words, said(("chr1", 1200), ("chr1", 9200)))
        check("1 in the other order", said(("chr1", 9200), ("chr1", 1200)) == words)
        check("1 the edges of the ranges belong to them", said(("chr1", 1000), ("chr1", 9400)) == words == said(("chr1", 1400), ("chr1", 9000)))
        check("1 one base outside is outside", said(("chr2", 4999), ("chr3", 750)) == "" == said(("chr2", 5201), ("chr3", 750)) and said(("chr2", 5000), ("chr3", 801)) == "")
        check("1 the chromosome counts", said(("chr2", 1200), ("chr2", 9200)) == "" and said(("chr3", 750), ("chr2", 5100), kind="TRA") == "Between two.")

        # ---- 2
        check("2 one end alone", said(("chr1", 200_000), ("chr1", 9200)) == "One end made up." == said(("chr1", 9200), ("chr7", 5), kind="TRA"))
        check("2 the first end of a junction row alone says nothing", said(("chr1", 1200), ("chr1", 200_000)) == "")
        what = [known_places.cells(places, junction(*a, **m))[known_places.EVENT_COLUMN] for a, m in (
            ((("chr1", 1200), ("chr1", 9200)), {}), ((("chr3", 750), ("chr2", 5100)), {"kind": "TRA"}), ((("chr1", 9200), ("chr7", 5)), {"kind": "TRA"}), ((("chr9", 1), ("chr9", 5000)), {}))]
        check("2 what the table says of the event stands with the words", what == ["yes", "no", "not said", ""], what)
        check("2 a row that is no junction has no words", known_places.words(places, {"chrom_a": "chr1", "pos_a": "", "chrom_b": "", "pos_b": ""}) == "")

        # ---- 3
        check("3 another type at the same two ends is one end alone", said(("chr1", 1200), ("chr1", 9200), kind="DUP", strands="-+") == "One end made up.")
        check("3 the orientation decides, not the word", said(("chr4", 5100), ("chr4", 7100), kind="BND", strands="--") == "Turned." and said(("chr4", 5100), ("chr4", 7100), kind="INV", strands="+-") == "")

        # ---- 4 and 5
        def changed(n, column, value):
            rows = [list(r) for r in ROWS]
            rows[n][known_places.COLUMNS.index(column)] = value
            return rows
        bad = tmp / "bad.tsv"
        check("4 words that name the normals need a count", "normals" in (stops(bad, changed(0, "normals", "not counted")) or ""))
        both = known_places.load(write(tmp / "both.tsv", changed(0, "normals_any", "3 of 3")), TOLERANCE)[0]["printed"]
        check("4 where fewer reads give another number, both stand there", both == "Made up, in 2 of 3 normals (3 of 3 where one read is enough).", both)
        check("4 and that number is needed too", "normals" in (stops(bad, changed(0, "normals_any", "not counted")) or ""))
        for name, rows in (("a range beyond the tolerance", changed(0, "end_a", str(1000 + 2 * TOLERANCE + 1))), ("a second end of one_end", [ROWS[1][:4] + ["chr1", "1", "2"] + ROWS[1][7:]]),
                           ("a junction with one end", [ROWS[0][:4] + ["", "", ""] + ROWS[0][7:]]), ("another kind", changed(0, "kind", "place")), ("another type", changed(0, "sv_type", "BND")),
                           ("no words", changed(0, "words", " ")), ("no basis", changed(0, "basis", "")), ("no number", changed(0, "start_a", "x")), ("a range turned round", changed(0, "end_a", "999")),
                           ("another word for the event", changed(0, "event", "maybe")), ("one end that says no", changed(1, "event", "no")), ("one end that says yes", changed(1, "event", "yes"))):
            check(f"5 stops on {name}", stops(bad, rows) is not None)
        check("5 stops on another header", stops(bad, ROWS, known_places.COLUMNS[::-1]) is not None)
        check("5 a range of the whole tolerance is allowed", stops(bad, changed(0, "end_a", str(1000 + 2 * TOLERANCE))) is None)

        # ---- 6
        # at the first region of the panel, for the annotator keeps what has an end at the panel
        chrom, start = next(ln.split("\t")[:2] for ln in (ASSETS / "aWGS_AL_v2_t2t_chr.bed").read_text().splitlines() if ln.startswith("chr"))
        a, b = int(start) + 500, int(start) + 8500
        here = [ROWS[0][0], chrom, str(a - 100), str(a + 100), chrom, str(b - 100), str(b + 100)] + ROWS[0][7:]
        write(tmp / "places.tsv", [here])
        vcf = tmp / "made.vcf"
        vcf.write_text("##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n" + "".join(
            f"{chrom}\t{a + n}\tm{i}\tN\t<DEL>\t.\tPASS\tSVTYPE=DEL;END={b + n};STRANDS=+-;SUPP_VEC=1;SUPPORT=9\n" for i, n in ((1, 7), (2, 300))))
        first, plain = annotated(tmp, vcf, "plain.tsv", "--evidence-rules", str(RULES))
        second, placed = annotated(tmp, vcf, "placed.tsv", "--evidence-rules", str(RULES), "--known-places", str(tmp / "places.tsv"))
        third, _none = annotated(tmp, vcf, "none.tsv", "--known-places", str(tmp / "places.tsv"))
        check("6 the annotator runs", first.returncode == second.returncode == 0, first.stderr[-300:] + second.stderr[-300:])
        if not first.returncode and not second.returncode:
            (rows_a, names_a), (rows_b, names_b) = table(plain), table(placed)
            check("6 the column stands after the others, and nothing else changes", names_b == names_a + list(known_places.ADDED)
                  and [{k: v for k, v in r.items() if k not in known_places.ADDED} for r in rows_b] == rows_a and len(rows_a) == 2, names_b[-3:])
            check("6 the words stand beside the junction that lies there", {r["sv_id"]: r[known_places.COLUMN] for r in rows_b} == {"m1": words, "m2": ""}, [r[known_places.COLUMN] for r in rows_b])
            check("6 and what the table says of the event", [r[known_places.EVENT_COLUMN] for r in rows_b] == ["yes", ""], [r[known_places.EVENT_COLUMN] for r in rows_b])
        check("6 the places need the evidence rules", third.returncode != 0 and "--evidence-rules" in third.stderr, third.stderr[-200:])

        # ---- 7
        import pysam
        bam = tmp / "normal.bam"
        head = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": "chr1", "LN": 100_000}, {"SN": "chr2", "LN": 100_000}, {"SN": "chr3", "LN": 100_000}, {"SN": "chr4", "LN": 100_000}]}
        with pysam.AlignmentFile(str(bam), "wb", header=head) as out:
            for n in range(5):
                read = pysam.AlignedSegment(out.header)
                read.query_name, read.reference_id, read.reference_start, read.mapping_quality = f"r{n}", 0, 700 + n, 60
                read.cigarstring, read.query_sequence, read.flag = f"{500 - n}M8000D500M", "A" * (1000 - n), 0
                out.write(read)
        pysam.index(str(bam))
        derived = write(tmp / "derived.tsv", ROWS)
        done = subprocess.run([sys.executable, str(REPO / "bin" / "derive_known_place_normals.py"), "--places", str(derived), "--rules", str(RULES), "--normals", str(bam), str(bam)], capture_output=True, text=True)
        after = known_places.read_rows(derived)
        at = [known_places.COLUMNS.index(c) for c in ("normals", "normals_any")]
        few = alignment_of(tmp / "few.bam", head, 2)
        only = write(tmp / "few.tsv", ROWS)
        subprocess.run([sys.executable, str(REPO / "bin" / "derive_known_place_normals.py"), "--places", str(only), "--rules", str(RULES), "--normals", str(bam), few], check=True, capture_output=True)
        first = known_places.read_rows(only)[1][0]
        check("7 a normal with fewer reads than the rule counts for the second number alone", (first["normals"], first["normals_any"]) == ("1 of 2", "2 of 2"), first)
        check("7 the counts are written", done.returncode == 0 and [r["normals"] for r in after[1]] == ["2 of 2", "not counted", "0 of 2", "0 of 2"], (done.stderr[-300:], [r["normals"] for r in after[1]]))
        check("7 and nothing else is changed", [[v for i, v in enumerate(r.values()) if i not in at] for r in after[1]] == [[v for i, v in enumerate(r) if i not in at] for r in ROWS] and after[0] == ["# made up"])
        check("7 no file is named", "normal.bam" not in derived.read_text() + done.stdout + done.stderr, done.stdout + done.stderr)

        # deletions at one place of four chromosomes: which file holds which
        def alignment(name, chroms):
            path = tmp / name
            with pysam.AlignmentFile(str(path), "wb", header=head) as out:
                for chrom in chroms:
                    for n in range(5):
                        read = pysam.AlignedSegment(out.header)
                        read.query_name, read.reference_id, read.reference_start, read.mapping_quality = f"{chrom}r{n}", chrom - 1, 700 + n, 60
                        read.cigarstring, read.query_sequence, read.flag = f"{500 - n}M8000D500M", "A" * (1000 - n), 0
                        out.write(read)
            pysam.index(str(path))
            return str(path)

        def sample(name, listed, segments, held):
            js, ss = tmp / f"{name}.junctions.tsv", tmp / f"{name}.segments.tsv"
            js.write_text("sv_id\tsv_type\tstrands\tchrom_a\tpos_a\tchrom_b\tpos_b\n" + "".join(f"d{c}\tDEL\t+-\tchr{c}\t1200\tchr{c}\t9200\n" for c in listed))
            ss.write_text("chrom\tstart\tend\tjunctions\tjunction_distances_bp\n" + "".join(f"chr{c}\t1100\t9300\td{c}\t100,100\n" for c in segments) + "chr2\t1100\t50000\td2\t100\n")
            return ["--seen-in", str(js), str(ss), alignment(f"{name}.bam", held)]
        # chr1 stands in the table; chr2 is in one table and in both alignments; no normal has chr3; one sample alone has chr4
        one, two = sample("one", (1, 2, 3, 4), (1, 2, 3, 4), (1, 2, 3, 4)), sample("two", (1, 3), (1, 3), (1, 2, 3))
        normals = [alignment("n1.bam", (1, 2, 4)), alignment("n2.bam", (1, 4))]
        call = [sys.executable, str(REPO / "bin" / "derive_known_place_normals.py"), "--places", str(derived), "--rules", str(RULES), "--normals", *normals]
        more = ["--words", "Also in {normals} normals.", "--words-in-every", "DEL", "In every one: {normals}.", "--basis", "made up"]
        done = subprocess.run([*call, *one, *two, *more], capture_output=True, text=True)
        rows = known_places.read_rows(derived)[1]
        check("7 a junction two samples have and a normal carries gets a row, and no other", done.returncode == 0 and [list(r.values()) for r in rows[4:]] == [
            ["junction", "chr2", str(1200 - TOLERANCE), str(1200 + TOLERANCE), "chr2", str(9200 - TOLERANCE), str(9200 + TOLERANCE), "DEL", "1 of 2", "1 of 2", "yes", "Also in {normals} normals.", "made up"]], (done.stderr[-400:], rows[4:]))
        again = subprocess.run([*call, *one, *two, *more], capture_output=True, text=True)
        check("7 a second time adds nothing", again.returncode == 0 and known_places.read_rows(derived)[1] == rows, again.stderr[-300:])
        write(derived, ROWS)
        call[call.index("--normals") + 2:] = [normals[0]]
        done = subprocess.run([*call, *one, *two, *more], capture_output=True, text=True)
        check("7 in every normal the words of its kind", [r["words"] for r in known_places.read_rows(derived)[1][4:]] == ["In every one: {normals}."], done.stderr[-300:])
        alone = subprocess.run([*call, *one, *more], capture_output=True, text=True)
        check("7 one sample alone stops", alone.returncode != 0 and "two samples" in alone.stderr, alone.stderr[-200:])

    # ---- 8
    module, config = (REPO / "modules/local/annotate_al_fusions.nf").read_text(), (REPO / "conf/panels.config").read_text()
    check("8 the module hands the table on", re.search(r"--known-places", module) is not None)
    named = re.findall(r'known_places\s*=\s*"\$\{projectDir\}/(\S+)"', config)
    check("8 a panel names a table", len(named) >= 1, named)
    for path in named:
        held = known_places.load(REPO / path, TOLERANCE)
        text = (REPO / path).read_text()
        check(f"8 {path} loads", len(held) >= 1)
        least = evidence_rules.load(RULES)["min_molecules"]
        check(f"8 {path}: the head says from how many reads a normal counts", f"counts from {least} reads" in " ".join(ln.strip("# ") for ln in text.splitlines() if ln.startswith("#")))
        check(f"8 {path}: one read is never found in fewer normals", all(p["normals_any"] >= p["normals"] for p in held if p["kind"] == "junction"))
        check(f"8 {path}: every place that was counted says so", all(re.fullmatch(r"\d+ of \d+", p["normals"]) for p in held if p["kind"] == "junction"), [p["normals"] for p in held])
        check(f"8 {path}: one end alone is never said to be no event", not any(re.match(r"no\b", p["printed"], re.I) for p in held if p["kind"] == "one_end"))
        check(f"8 {path}: the words are short enough for a row", all(len(p["printed"]) <= 260 for p in held), max(len(p["printed"]) for p in held))
        check(f"8 {path}: no normal is named", not re.search(r"\bN\d\b|\.bam", text))

    # ---- 9
    source = {"id": ["e1", "e1", "e2"], "reads": ["5", "9", "4"], "place": ["Made up.", "", ""]}

    def events(columns):
        rules = {"key": "id", "lead": "reads:desc", "nothing": "not stated"}
        _names, made = event_table.derive(columns, 3, rules, [("event", "key"), ("place", "stated_if_there place")], {}, ["", "not stated"], "a test")
        return dict(zip(made["event"], made["place"]))
    try:
        check("9 an event has the words of its records", events(source) == {"e1": "Made up.", "e2": "not stated"}, events(source))
        lacking = {k: v for k, v in source.items() if k != "place"}
        check("9 a source without the column states nothing", events(lacking) == {"e1": "not stated", "e2": "not stated"}, events(lacking))
    except Exception as exc:                                                 # noqa: BLE001
        check("9 the events are made", False, repr(exc))

    source = {"id": ["e1", "e1", "e2", "e2", "e3"], "reads": ["5", "9", "4", "3", "2"], "tier": ["defining", "", "risk", "risk", "review"], "said": ["no", "no", "no", "yes", ""], "name": ["X", "", "Y", "Y", "Z"], "lesion": [""] * 5}

    def tiers(columns):
        plain = "named_or_lesion tier | lesion"
        rules = {"key": "id", "lead": "reads:desc", "nothing": "not stated", "name": "name"}
        _names, made = event_table.derive(columns, 5, rules, [("event", "key"), ("tier", f"all_are said = no => not an event ; {plain}"), ("own", plain)], {}, ["", "not stated"], "a test")
        return list(zip(made["event"], made["tier"], made["own"]))
    try:
        check("9 no event where every record says so, and the dictionary's tier beside it", tiers(source) == [("e1", "not an event", "defining"), ("e2", "risk", "risk"), ("e3", "review", "review")], tiers(source))
        lacking = {k: v for k, v in source.items() if k != "said"}
        check("9 a source without the column has the dictionary's tier", [a == b for _e, a, b in tiers(lacking)] == [True] * 3, tiers(lacking))
    except Exception as exc:                                                 # noqa: BLE001
        check("9 the tiers are made", False, repr(exc))
    try:
        tiers_ = event_table.derive(source, 5, {"key": "id", "name": "name"}, [("tier", "all_are said = no ; lead tier")], {}, [""], "a test")
    except event_table.EventError:
        tiers_ = None
    check("9 a way that is not written out stops", tiers_ is None, tiers_)

    # the place alone does not take a tier: every read of every record has to bear it out
    ways = dict(tuple(r.split("\t")[1:3]) for r in (ASSETS / "report_event_columns.tsv").read_text().splitlines() if r.startswith("rearrangement_events\t"))
    cfg = report_config.ReportConfig(ASSETS)
    line = cfg.form_of("junctions")["added_line"]
    # id, tier, what the place says, whether every read is whole
    made = [("whole", "defining", "no", "yes"), ("true", "defining", "no", "no"), ("mixed", "defining", "no", "yes"), ("mixed", "defining", "no", "no"),
            ("uncounted", "defining", "no", "not counted"), ("elsewhere", "defining", "", "yes"), ("inherited", "defining", "yes", "no")]
    cells = dict(zip(("event_id", "tier", "known_place_event", "hg38_all_in_one_piece"), ([r[n] for r in made] for n in range(4))))
    cells.update(known_pair=["NAMED"] * len(made), lesion=[""] * len(made), reads=["1"] * len(made))
    cells[line["column"]] = facts_beside.line_cells(line, column_store.table_of(list(cells), cells, len(made)))

    def shown(columns):
        _names, out = event_table.derive(columns, len(made), {"key": "event_id", "lead": "reads:desc", "name": "known_pair"},
                                         [("event", "key")] + [(c, ways[c]) for c in ("tier", "dictionary_tier", line["column"])], {}, ["", "none", "not stated"], "a test")
        return {e: of for e, *of in zip(*(out[c] for c in ("event", "tier", "dictionary_tier", line["column"])))}
    got, no = shown(cells), "not stated"
    check("9 every read in one piece: not an event", got["whole"] == ["not an event", "defining", no], got)
    check("9 a true change at the same place, mixed reads, no fact: the tier stays and the line stands there",
          all(got[e] == ["defining", "defining", line["words"]] for e in ("true", "mixed", "uncounted")), got)
    check("9 no line where the place says nothing of the kind", got["elsewhere"] == got["inherited"] == ["defining", "defining", no], got)
    without = shown({k: v for k, v in cells.items() if k not in ("known_place_event", line["column"])})
    check("9 a panel without the table of places: the tier of the dictionary", all(of == ["defining", "defining", no] for of in without.values()), without)
    check("9 and no line", set(facts_beside.line_cells(line, column_store.table_of(["reads"], {"reads": ["1"] * 3}, 3))) == {"none"})
    check("9 a rule that is not written out", facts_beside.parse_line("known_place_doubt: known_place_event = no => words") is None)
    said = [r.split("\t") for r in (ASSETS / "report_event_columns.tsv").read_text().splitlines() if r.startswith("rearrangement_events\ttier\t")]
    word = said[0][2].partition("=>")[2].partition(";")[0].strip()
    check("9 the report's words for it have a style", word and f"rearrangement_events\ttier\t{word}\t" in (ASSETS / "report_value_styles.tsv").read_text(), said)

    # ---- 10
    columns = {"name": ["X", "Y", "X", "none"], "place": ["not stated", "Made up.", "not stated", "Made up."], "tier": ["t"] * 4}
    held = {"T": {"names": list(columns), "rows": 4, "column": lambda n: columns[n]}}
    cfg = type("Tables", (), {"tables": []})
    try:
        got = build_report.figure("names name with place where tier = t", "T", cfg, held, {}, ["none", "not stated"], "a test")
        plain_ = build_report.figure("names name where tier = t", "T", cfg, held, {}, ["none", "not stated"], "a test")
    except Exception as exc:                                                 # noqa: BLE001
        got = plain_ = repr(exc)
    check("10 a name with its words", got == "X, Y (Made up.)", got)
    check("10 and without them as before", plain_ == "X, Y", plain_)
    form = {"remarks": {"name": ["place", "other"], "tier": ["other"]}}
    check("10 a remark the table does not have is left out", build_report.remarks_of("T", form, ["name", "tier", "place"]) == {"name": ["place"]})

    # ---- 11
    cells = dict(region=["GENEA"], chrom=["chr1"], start=["1000"], end=["9000"], call=["LOSS"], copy_number=["1.00"], copies_expected=["2"], exons=["2-3"], junction_match=["a junction at both edges"],
                 junctions=["m1"], junction_reads=["9"], junction_molecules=["8"], default_view=["yes"], transcript_gene=["GENEA"])

    def rows(more):
        both = dict(cells, **more)
        return change_table.gene_rows({"rows": 1, "names": list(both), "column": lambda n: both[n]})
    try:
        check("11 the words of a segment", rows({"known_place": ["Made up."]})[0]["known_place"] == "Made up.")
        check("11 a table without the column", rows({})[0]["known_place"] == "none")
    except Exception as exc:                                                 # noqa: BLE001
        check("11 the segments are read", False, repr(exc))
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
