#!/usr/bin/env python3
"""
test_report_parts.py

Small parts of the report builder, each on made-up data:

  1. the parts of the tabs (tab_parts.py)     every table, chart, view and
                                              block stands in one part; what
                                              stands in none, in two, or on
                                              another tab is refused by name;
                                              without the asset table each tab
                                              has one part with all it has
  2. the cards of the case                    read as written; a column the
                                              table does not have is refused
  3. the table of the changes                 one row for every change of every
     (change_table.py)                        hypothesis and one for every
                                              segment inside a gene in its
                                              default view; what was not
                                              measured says so
  4. the drawings of a saved selection        written anew from shapes and
     (final_report.safe_drawing)              words; anything that loads, links
                                              or runs is refused
  5. the drawings of a saved selection        by the order of the tabs, each with
     in the final report                      its title and its caption; one the
     (final_report.drawings_of)               file does not carry is named
 6. the name of an event                      that of the dictionary, else its
     (event_table.py, called)                 genes once, or its bands, and the
                                              kind of change; never a word for
                                              nothing
  7. a sentence that is not printed           no table, script or example of the
                                              report holds "Not validated on
                                              adaptive sampling data."
  8. the groups of a panel (gene_groups.py)   their order, a gene in several; an
                                              entry without a row and a row
                                              without an entry stop the report
  9. the genes that are highlighted           a mark for loss below what the
                                              hypothesis expects, for gain above:
                                              one X of a man is no loss, near
                                              three copies three is the baseline,
                                              and a change inside a gene is read
                                              for its own gene
 10. the findings by gene (gene_findings.py)  every row of a starting view once,
                                              under the entries it names or those
                                              of its region; what belongs to none
                                              is kept and counted
"""

import json
import re
import sys
import zipfile
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import change_table  # noqa: E402
import column_store  # noqa: E402
import gene_findings  # noqa: E402
import gene_groups  # noqa: E402
import event_table  # noqa: E402
import final_report  # noqa: E402
import tab_parts  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:500])


def refused(call, error, *words):
    try:
        call()
    except error as exc:
        return all(w in str(exc) for w in words) or str(exc)
    return "nothing was refused"


class Settings:
    """What tab_parts reads of the settings of a report."""

    def __init__(self, folder):
        self.assets, self.files = Path(folder), {}
        self.tabs = [{"id": "one", "label": "First"}, {"id": "two", "label": "Second"}]
        self.tables = [{"id": "a", "tab": "one", "order": 2}, {"id": "b", "tab": "one", "order": 1}, {"id": "c", "tab": "two", "order": 1}]
        self.page_views = [{"id": "v", "tab": "two", "order": 2}]
        self.charts = [{"id": "h", "tab": "two", "order": 3}]


def tsv(path, columns, rows):
    path.write_text("\n".join("\t".join(str(c) for c in row) for row in [columns] + rows) + "\n")


def parts(folder):
    cfg = Settings(folder)
    got = tab_parts.read(cfg, [])
    check("1 without the asset table: one part for each tab, with all it has in its order",
          [(p["tab"], p["items"]) for p in got] == [("one", [("table", "b"), ("table", "a")]), ("two", [("table", "c"), ("view", "v"), ("chart", "h")])], str(got))
    block = {"id": "k", "shape": "line", "order": 1, "items": [{"tab": "two"}]}
    good = [["two", "all", 1, "All", "panel:genome|k|c|v|h"], ["one", "rest", 2, "Rest", "a"], ["one", "first", 1, "First", "b"]]

    def read(rows, blocks=(block,)):
        tsv(cfg.assets / tab_parts.FILE, tab_parts.COLUMNS, rows)
        return tab_parts.read(Settings(folder), list(blocks))
    got = read(good)
    check("1 the parts in the order of the tabs and of the table", [(p["tab"], p["id"]) for p in got] == [("one", "first"), ("one", "rest"), ("two", "all")], str(got))
    check("1 what each holds, from the top", got[2]["items"] == [("panel", "genome"), ("block", "k"), ("table", "c"), ("view", "v"), ("chart", "h")], str(got[2]))
    for name, rows, words in (
            ("a table in no part", [r if r[0] != "one" or r[1] != "rest" else ["one", "rest", 2, "Rest", "panel:gene"] for r in good], ["in no part", "a"]),
            ("a table in two parts", good + [["one", "third", 3, "Third", "b"]], ["b", "too"]),
            ("a table of another tab", [["two", "all", 1, "All", "k|c|v|h|a"], good[1], good[2]], ["a"]),
            ("a panel that is none", [["two", "all", 1, "All", "panel:nothing|k|c|v|h"], good[1], good[2]], ["nothing"]),
            ("a tab that is none", good + [["three", "x", 1, "X", "a"]], ["three"]),
            ("a tab without a part", [["one", "first", 1, "First", "a|b"]], ["c"]),
            ("a part listed twice", good + [["one", "first", 3, "First", "panel:gene"]], ["twice"]),
            ("a block in no part", [["two", "all", 1, "All", "c|v|h"], good[1], good[2]], ["k"])):
        said = refused(lambda rows=rows: read(rows), tab_parts.PartError, *words)
        check(f"1 {name} is refused, by name", said is True, str(said))


def cards(folder):
    cfg = Settings(folder)
    row = ["shown", 1, "left", "Shown", "a", "state = gain", "name or left_end and right_end=Name|size", 6, "none here", "{n} more", "state = lost", "what it may be used for"]
    tsv(cfg.assets / tab_parts.CARDS_FILE, tab_parts.CARD_COLUMNS, [row])
    got = tab_parts.read_cards(cfg)
    check("2 a card as it is written", len(got) == 1 and got[0]["tab"] == "one" and got[0]["most"] == 6 and got[0]["note"] == "what it may be used for"
          and got[0]["columns"] == [{"column": "name", "heading": "Name", "else": ["left_end", "right_end"]}, {"column": "size", "heading": "", "else": []}], str(got))
    entry = {"a": {"status": "built", "columns": ["name", "left_end", "right_end", "size", "state"]}}
    check("2 its columns are columns of its table", tab_parts.check_cards(got, entry) is None)
    entry["a"]["columns"].remove("right_end")
    said = refused(lambda: tab_parts.check_cards(got, entry), tab_parts.PartError, "right_end")
    check("2 a column the table does not have is refused, by name", said is True, str(said))
    check("2 a table that was not built is left alone", tab_parts.check_cards(got, {"a": {"status": "not run", "columns": []}}) is None)
    for name, n, value in (("a table that is none", 4, "z"), ("a side that is none", 2, "middle"), ("columns that cannot be read", 6, "a b c")):
        wrong = list(row)
        wrong[n] = value
        tsv(cfg.assets / tab_parts.CARDS_FILE, tab_parts.CARD_COLUMNS, [wrong])
        said = refused(lambda: tab_parts.read_cards(cfg), tab_parts.PartError)
        check(f"2 {name} is refused", said is True, str(said))


def against_the_normals(files, segments, made):
    """The same table for a case that is read against the normals of its panel."""
    names, cells = made
    size = len(cells["change_id"])
    genome = [r for r in range(size) if cells["region"][r] == "not applicable"]
    of = {n: segments["column"](n) for n in segments["names"]}
    spot = next(r for r in range(segments["rows"]) if of["default_view"][r] == "yes")
    seen = ["yes" if r == spot else "no" for r in range(segments["rows"])]
    marked = {"rows": segments["rows"], "names": [*segments["names"], "normals_view"], "column": lambda n: seen if n == "normals_view" else of[n]}
    rows = [dict(region=of["region"][spot], genes="A", exons="2-3", chrom="chrQ", start="100", end="2100", direction="loss", tier="3", view="yes", weak="yes", votes="depth",
                 copies_read="1.40", copies_expected="2", no_reads="none", junction_molecules=".", junction_vote="no"),
            dict(region="R9", genes="B;C", exons="all;4", chrom="chrQ", start="5000", end="9000", direction="gain", tier="1", view="yes", weak="no", votes="depth+junction",
                 copies_read="3.02", copies_expected="2", no_reads="none", junction_molecules="9", junction_vote="yes"),
            dict(region="R9", genes="B", exons="all", chrom="chrQ", start="5000", end="9000", direction="gain", tier="3", view="no", weak="no", votes="depth",
                 copies_read="2.60", copies_expected="2", no_reads="none", junction_molecules=".", junction_vote="no")]
    verdicts = {"rows": len(rows), "names": list(rows[0]), "column": lambda n: [r[n] for r in rows]}
    more, got = change_table.make(files, marked, verdicts=verdicts)
    against = got["read_against"]
    check("3 against the normals: two columns more, and only then", more == names + change_table.NORMALS_COLUMNS and not set(change_table.NORMALS_COLUMNS) & set(names))
    check("3 a row for each verdict of the starting view, the clear ones first",
          [(got["change"][r], got["normals_tier"][r], got["junction"][r]) for r in range(len(against)) if against[r] == change_table.AGAINST_NORMALS]
          == [("B,C gain", "tier 1: depth, junction", "at both edges"), ("A loss, exons 2-3, weak", "weak, tier 3: depth", "none")], got["change"])
    check("3 a segment the normals show has the row of the verdict in its place, and every other one says that only the run-mates show it",
          against.count(change_table.RUN_MATES_ONLY) == size - len(genome) - 1 and against.count(change_table.NOT_APPLICABLE) == len(genome), against)
    check("3 the rows stand in one order", sorted(map(int, got["place"][len(genome):])) == [1000 + n for n in range(1, len(against) - len(genome) + 1)], got["place"])


def named_genes():
    """What the front page names without a junction at both edges, by the rows of the repository."""
    rules = change_table.read_names(SimpleNamespace(assets=REPO / "assets", files={}))
    loci = [ln.split("\t")[0] for ln in (REPO / "assets" / "aWGS_AL_v2_receptor_loci.tsv").read_text().splitlines() if ln and not ln.startswith("#")][1:]
    check("3 every receptor locus is counted and not named", loci and set(loci) <= set(rules["counted"]), (loci, rules["counted"]))

    def of_normals(tier, votes, exons, genes="A"):
        return change_table.named(rules, change_table.WITH_NORMALS, dict(tier=tier, votes=votes), "R1", genes.split(";"), dict(zip(genes.split(";"), exons.split(";"))))
    for name, got, want in (
            ("a whole gene, tier 1", of_normals("1", "depth+copies", "all"), ("A", "by depth and allele copies, no junction seen")),
            ("a whole gene, tier 2 by depth", of_normals("2", "depth", "all"), ("A", "by depth")),
            ("a whole gene, tier 3: not named", of_normals("3", "depth", "all"), ("none", "none")),
            ("exons of a gene: not named", of_normals("2", "depth", "2-3"), ("none", "none")),
            ("of two genes the whole one", of_normals("2", "depth", "1-8;all", "A;B"), ("B", "by depth"))):
        check(f"3 against the normals, {name}", got == want, got)

    def of_mates(no_reads, region="R1", exons="1-4"):
        return change_table.named(rules, change_table.WITH_RUN_MATES, dict(no_reads=no_reads, call="LOSS"), region, ["A"], {"A": exons})
    both = "no reads: both copies lost?"
    for name, got, want in (
            ("both copies lost", of_mates(both), ("A", both)),
            ("one copy lost: not named", of_mates("none"), ("none", "none")),
            ("in a receptor locus: counted", of_mates(both, f"{loci[0]},A"), ("A", "counted only: in a receptor locus")),
            ("in HLA: counted", of_mates(both, "HLA_REGION"), ("A", "counted only: in the HLA region")),
            ("without an exon: counted", of_mates(both, exons="none"), ("A", "counted only: without an exon"))):
        check(f"3 against the run-mates, {name}", got == want, got)
    check("3 a table of an earlier version has no column no_reads: nothing is named",
          change_table.named(rules, change_table.WITH_RUN_MATES, dict(call="LOSS"), "R1", ["A"], {"A": "1"}) == ("none", "none"))


def changes(folder):
    def change(label, **more):
        return dict({"label": label, "kind": "loss", "start": 1_000_000, "end": 3_500_000, "chrom": "ctgA", "total_copies": 1, "copies_against": 2, "minor_copies": 0,
                     "cell_fraction": "0.6", "cell_fraction_interval": "0.5 to 0.7", "evidence": {"on_target_minor_share": "0.2", "on_target_sites": 12}}, **more)
    files = []
    for h, listed in ((1, [change("del(A)"), change("+A", kind="gain", total_copies=3, minor_copies="not assessed", evidence={})]), (2, [change("del(A)")])):
        files.append(Path(folder) / f"h{h}.json")
        files[-1].write_text(json.dumps({"hypothesis": h, "abnormalities": listed, "iscn_terms_of_changes": [
            {"label": "del(A)", "karyotype_style": "del(A)(p1)", "sequence_based": "Ap1x1"}]}))
    held = {"region": ["R1", "R1", "R2"], "chrom": ["ctgB"] * 3, "start": ["1000", "5000", "100"], "end": ["2500", "6000", "900"], "call": ["GAIN", "LOSS", "LOSS"],
            "copy_number": ["3.0", "1.1", "1.0"], "copies_expected": ["2"] * 3, "exons": ["2-4", "7", "none"], "transcript_gene": ["R1", "R1", "R2"], "junction_match": ["none", "a junction at both edges", "none"],
            "junctions": ["none", "J1", "none"], "junction_reads": ["none", "9", "none"], "junction_molecules": ["none", "8", "none"], "default_view": ["yes", "yes", "no"]}
    segments = {"rows": 3, "names": list(held), "column": lambda n: held[n]}
    names, cells = change_table.make(files, segments)
    rows = [dict(zip(names, r)) for r in zip(*(cells[n] for n in names))]
    check("3 a row for every change of every hypothesis, then the segments of the default view, a junction at both edges first",
          [r["change_id"] for r in rows] == ["1:del(A)", "1:+A", "2:del(A)", "R1:5000-6000", "R1:1000-2500"], str([r["change_id"] for r in rows]))
    check("3 a change with its size, its copies and its cells", (rows[0]["size"], rows[0]["copies"], rows[0]["major_minor"], rows[0]["cells"], rows[0]["allele_share"], rows[0]["iscn_karyotype"])
          == ("2.5 Mb", "1", "1:0", "0.6", "0.2", "del(A)(p1)"), str(rows[0]))
    check("3 what was not measured says so", (rows[1]["major_minor"], rows[1]["allele_share"], rows[1]["iscn_karyotype"]) == ("not assessed", "not assessed", "not stated"), str(rows[1]))
    check("3 a segment inside a gene belongs to every hypothesis and names its exons",
          rows[3]["hypothesis"] == change_table.EVERY and rows[3]["change"] == "R1 loss, exon 7" and rows[4]["change"] == "R1 gain, exons 2-4" and rows[3]["junction"] == "at both edges"
          and rows[4]["size"] == "1.5 kb", str(rows[3:]))
    check("3 the exons of the gene a change is read for, not those of another gene of the region",
          [change_table.exons_of(*x) for x in (("A", "A", "2-4"), ("B", "A;B", "2-4;none"), ("A", "A;B", "2-4;none"), ("B", "A;B", "none;7"), ("C", "A;B", "1;2"), ("A", "none", "none"))]
          == ["2-4", "none", "2-4", "7", "none", "none"] and "gene_exons" in names and rows[0]["gene_exons"] == "not applicable")
    against_the_normals(files, segments, made=(names, cells))
    named_genes()
    check("3 without the table of segments: the genome alone", len(change_table.make(files, None)[1]["change_id"]) == 3)
    files[0].write_text(json.dumps({"hypothesis": 1, "abnormalities": [{"label": "x"}]}))
    said = refused(lambda: change_table.make(files, None), change_table.ChangeError)
    check("3 a record that cannot be read is refused", said is True, str(said))


def table(**columns):
    return {"rows": len(next(iter(columns.values()))), "names": list(columns), "column": lambda n: columns[n]}


def drivers(folder):
    """The purposes of the entries of a panel, and the genes that are highlighted.
    Every name is made up."""
    cfg = Settings(folder)
    groups = [["TS1", "loss", "b"], ["ON1", "gain", "b"], ["TSX", "loss", "b"], ["ONX", "gain", "b"], ["BOTH", "loss|gain", "b"], ["PLAIN", "none", "none"]]
    panels = [["TS1", "One|Two", "seen|heard"], ["ON1", "One", "seen"], ["TSX", "Two", "seen"], ["ONX", "Two", "heard"], ["BOTH", "One", "seen"], ["PLAIN", "One", "heard"]]
    notes, markers = [["panel", "Two", 2, "second"], ["use", "heard", 2, "later"], ["panel", "One", 1, "first"], ["use", "seen", 1, "sooner"]], [["Two", "TS1", "a drug", "resistance", "a lesion"]]

    def write(rows=groups, order=notes, known=markers, of=panels):
        for file, columns, held in ((gene_groups.FILES["groups"], gene_groups.COLUMNS, rows), (gene_groups.FILES["notes"], gene_groups.NOTE_COLUMNS, order),
                                    (gene_groups.FILES["markers"], gene_groups.MARKER_COLUMNS, known), (gene_groups.FILES["panels"], gene_groups.PANEL_COLUMNS, of)):
            tsv(cfg.assets / file, columns, held)
        return gene_groups.read(cfg)
    held = write()
    check("8 the groups in the order of their table, a gene in several", [g["name"] for g in held["groups"]] == ["One", "Two"] and held["genes"]["TS1"]["groups"] == [0, 1], str(held))
    check("8 what a gene is used for, in the order of the uses", [u["name"] for u in held["uses"]] == ["seen", "heard"] and held["genes"]["TS1"]["uses"] == [0, 1] and held["genes"]["ONX"]["uses"] == [1])
    names = ["TS1", "ON1,BOTH", "TSX", "ONX", "PLAIN"]
    check("8 every entry of the panel has a row, and every row an entry", gene_groups.check_panel(held, names) is None)
    for name, listed, words in (("an entry without a row", names + ["NEW"], ["without a row", "NEW"]), ("a row without an entry", names[1:], ["without an entry", "TS1"])):
        said = refused(lambda listed=listed: gene_groups.check_panel(held, listed), gene_groups.GroupError, *words)
        check(f"8 {name} stops the report, by name", said is True, str(said))
    for name, more in (("a gene listed twice", dict(rows=groups + groups[:1])), ("a virtual panel without a note", dict(of=[["TS1", "Three", "seen"]] + panels[1:])), ("a use without a note", dict(of=[["TS1", "One", "felt"]] + panels[1:])),
                       ("a gene without its virtual panels", dict(of=panels[1:])), ("a gene of the virtual panels that is no entry", dict(of=panels + [["MORE", "One", "seen"]])),
                       ("a mark that is none", dict(rows=[["TS1", "less", "b"]] + groups[1:])), ("a marker of a gene that is no entry", dict(known=[["Two", "NONE1", "a", "b", "c"]])), ("a marker of a panel that is none", dict(known=[["Three", "ON1", "a", "b", "c"]]))):
        said = refused(lambda more=more: write(**more), gene_groups.GroupError)
        check(f"8 {name} is refused", said is True, str(said))
    held = write()

    # a man: X has one copy and is expected to; hypothesis 1 lies near two copies, hypothesis 2 near three
    places = {"TS1": [["chr1", 100, 200]], "ON1,BOTH": [["chr2", 100, 200]], "TSX": [["chrX", 100, 200]], "ONX": [["chrX", 500, 600]], "PLAIN": [["chr1", 120, 130]]}
    bands = [{"name": c, "bands": [[0, 1000, "p1", "gneg"]]} for c in ("chr1", "chr2", "chrX")]
    seg = []
    for h, base, x, one, two in ((1, 2, 1, 1, 3), (2, 3, 1, 2, 4)):
        for chrom, copies, against in (("chr1", one, base), ("chr2", two, base), ("chrX", x, x)):
            seg.append((str(h), chrom, "0", "1000", str(copies), "0", str(against), "loss" if copies < against else "gain" if copies > against else "unchanged"))
    columns = ("source_label", "chrom", "start", "end", "total_copies", "minor_copies", "copies_expected", "state_against_expected")
    named = table(hypothesis=["1"], chrom=["chr1"], start=["0"], end=["1000"], change=["del(1p)"], region=["not applicable"])

    def made(rows):
        names_, cells = gene_groups.drivers(held, places, bands, table(**dict(zip(columns, map(list, zip(*rows))))), named)
        return [dict(zip(names_, r)) for r in zip(*(cells[n] for n in names_))]
    rows = made(seg)
    check("9 fewer copies of a gene marked loss, more of a gene marked gain; a gene without a mark never",
          {(r["hypothesis"], r["gene"], r["state"], r["copies"]) for r in rows} == {("1", "TS1", "loss", "1"), ("1", "ON1", "gain", "3"), ("1", "BOTH", "gain", "3"),
           ("2", "TS1", "loss", "2"), ("2", "ON1", "gain", "4"), ("2", "BOTH", "gain", "4")}, str([(r["hypothesis"], r["gene"], r["state"], r["copies"]) for r in rows]))
    check("9 one X of a man is no loss", not [r for r in rows if r["chrom"] == "chrX"])
    check("9 near three copies, two copies are a loss and three are what is expected", all(r["copies_expected"] == "3" for r in rows if r["hypothesis"] == "2"))
    check("9 the change it lies in, by its name; without one it says so", [r["change"] for r in rows if r["gene"] == "TS1"] == ["del(1p)", "not named"] and rows[0]["band"] == "1p1", str(rows[0]))
    rows = made([(a, b, c, d, "0" if b == "chrX" else e, f, g, "loss" if b == "chrX" else h) for a, b, c, d, e, f, g, h in seg])
    check("9 no copy of the one X of a man is a loss, and stands first", rows[0]["gene"] == "TSX" and rows[0]["copies"] == "0", str(rows[0]))
    rows = made([(a, b, c, d, "2" if b == "chrX" else e, f, g, "gain" if b == "chrX" else h) for a, b, c, d, e, f, g, h in seg])
    check("9 two copies of X in a man are a gain", ("1", "ONX", "2", "1") in {(r["hypothesis"], r["gene"], r["copies"], r["copies_expected"]) for r in rows})
    check("9 a change is read for the first of its genes that is marked for it, else for the first of them; without a gene it has no reading",
          gene_groups.reading_of(held, ["ON1", "BOTH"], "loss") == ("BOTH", "Tumour suppressor gene loss")
          and gene_groups.reading_of(held, ["ON1"], "loss") == ("ON1", "none") and gene_groups.reading_of(held, ["ON1", "BOTH"], "gain") == ("ON1", "Oncogene gain")
          and gene_groups.reading_of(None, ["ON1"], "gain") == ("ON1", "none") and gene_groups.reading_of(held, [], "loss") == ("none", "none"))
    wide = gene_groups.COLUMNS + [gene_groups.LOSS_WORDS]
    tsv(cfg.assets / gene_groups.FILES["groups"], wide, [r + ["Loss of a made-up target" if r[0] == "BOTH" else "none"] for r in groups])
    own = gene_groups.read(cfg)
    check("9 a loss that is not that of a tumour suppressor has the words its row gives, and its gain the usual ones",
          gene_groups.reading_of(own, ["BOTH"], "loss")[1] == "Loss of a made-up target" and gene_groups.reading_of(own, ["BOTH"], "gain")[1] == "Oncogene gain"
          and gene_groups.reading_of(own, ["TS1"], "loss")[1] == "Tumour suppressor gene loss")
    tsv(cfg.assets / gene_groups.FILES["groups"], wide, [r + ["Loss of a made-up target" if r[0] == "ON1" else "none"] for r in groups])
    said = refused(lambda: gene_groups.read(cfg), gene_groups.GroupError)
    check("9 words for a loss that is not highlighted are refused", said is True, str(said))
    segments_by_place(held)


def segments_by_place(held):
    """A region holds two genes and the bases around them: a segment has the gene it
    meets, and never the name of a gene it does not reach. Every name is made up."""
    region, places = "TS1,ON1,BOTH", {"TS1": [("c", 1000, 2000)], "ON1": [("c", 500000, 501000)], "BOTH": [("c", 900000, 950000)]}
    #         start    end      call    exons               the name                                      gene    genes       reading                        exons     its own
    wanted = [(1500, 1800, "LOSS", "none;none;2-3", "TS1 loss, exons 2-3", "TS1", "TS1", "Tumour suppressor gene loss", "TS1: 2-3", "2-3"),
              (500100, 500900, "LOSS", "none;5;none", "ON1 loss, exon 5", "ON1", "ON1", "none", "ON1: 5", "5"),
              (300000, 305000, "LOSS", "none;none;none", "loss beside ON1, 195 kb away", "none", "none", "none", "none", "none"),
              (2100, 2600, "HOMOZYGOUS_LOSS", "none;none;none", "loss beside TS1, 100 bp away", "none", "none", "none", "none", "none"),
              (910000, 911000, "GAIN", "none;none;none", "BOTH gain, no exon", "BOTH", "BOTH", "Oncogene gain", "none", "none"),
              (1900, 910000, "LOSS", "4;1-6;9", "TS1,ON1,BOTH loss", "TS1", "TS1,ON1,BOTH", "Tumour suppressor gene loss", "BOTH: 4; ON1: 1-6; TS1: 9", "9"),
              (500500, 910000, "LOSS", "none;6;none", "ON1,BOTH loss, ON1 exon 6", "BOTH", "ON1,BOTH", "Tumour suppressor gene loss", "ON1: 6", "none")]
    n = len(wanted)
    cells = dict(region=[region] * n, chrom=["c"] * n, start=[str(w[0]) for w in wanted], end=[str(w[1]) for w in wanted], call=[w[2] for w in wanted], copy_number=["1"] * n,
                 copies_expected=["2"] * n, exons=[w[3] for w in wanted], transcript_gene=["BOTH;ON1;TS1"] * n, junction_match=["none"] * n, junctions=["none"] * n,
                 junction_reads=["none"] * n, junction_molecules=["none"] * n, default_view=["yes"] * n)
    names, made = change_table.make([], table(**cells), held, places=places)
    rows = sorted((dict(zip(names, r)) for r in zip(*(made[c] for c in names))), key=lambda r: cells["start"].index(r["start"]))
    for w, r in zip(wanted, rows):
        got = tuple(r[c] for c in ("change", "gene", "genes", "reading", "exons", "gene_exons"))
        check(f"9 {w[4]}", got == w[4:], str(got))
    names, made = change_table.make([], table(**cells), held, places={"TS1": places["TS1"]})
    check("9 where a gene of the region has no place, a segment that meets none is named by the region and has no reading",
          (made["change"][2], made["genes"][2], made["reading"][2]) == (f"{region} loss", "not assessed", "none"), str([made[c][2] for c in ("change", "genes", "reading")]))


def findings(folder):
    """What the tab of the genes sorts: rows of other tables, by the entries they name."""
    cfg = Settings(folder)
    cfg.columns = {"small": [], "whole": []}
    groups = {"groups": [{"name": "One"}, {"name": "Two"}], "genes": {"G1": {"groups": [0]}, "G2": {"groups": [0, 1]}, "G3": {"groups": [1]}}, "markers": []}
    rows = [[1, "Small", "small", "none", "none", "gene", "label", "{p|c}", "{c} ; {extra}", "{share}%", "{alt} of {alt+ref} reads", "none", "{class}"],
            [2, "Whole", "whole", "region != not applicable", "{n} of whole chromosomes", "gene|also", "region", "{change}", "none", "{copies}", "none", "none", "none"]]
    tsv(cfg.assets / gene_findings.FILE, gene_findings.COLUMNS, rows)
    listed = gene_findings.read(cfg)
    small = dict(id=["a", "b", "c", "d"], gene=["G1", "OLDNAME", "OTHER", "G3"], label=["G1", "G2,G3", "none", "G3"], p=["NP_1.1:p.(X1Y)", "none", "not assessed: why", "p.?"], c=["NM_1.1:c.1A>T", "c.2A>T", "c.3A>T", "c.4A>T"],
                 extra=["none", "more", "none", "none"], share=["40", "none", "3", "4"], alt=["4", "2", "3", "1"], ref=["6", "none", "1", "1"], **{"class": ["VUS", "none", "VUS", "VUS"]}, view=["yes", "yes", "yes", "no"])
    whole = dict(id=["1:x", "1:G1", "2:G1"], of=["1", "1", "2"], gene=["none", "G1/G2", "G1"], also=["none", "none", "none"], region=["not applicable", "G1", "G1"], change=["del", "loss", "loss"], copies=["1", "1", "0"])
    held = {"small": dict(table(**small), names=list(small)), "whole": dict(table(**whole), names=list(whole))}
    entries = {"small": {"status": "built", "key": ["id"], "default_filters": {"view": {"kind": "in", "values": ["yes"]}}, "default_sort": []},
               "whole": {"status": "built", "key": ["id"], "default_filters": {}, "default_sort": []}}
    forms = {"small": {"follows": None}, "whole": {"follows": {"table": "h", "column": "of"}}}.__getitem__
    words = ["", "none", "not assessed", "not applicable"]
    made = gene_findings.make(listed, groups, ["G1", "G2,G3"], held, entries, forms, words)
    got = {r["key"]: r for r in made["rows"]}
    check("10 the rows of the starting view, and no other", list(got) == ["a", "b", "c", "1:G1", "2:G1"], list(got))
    check("10 by the entry a row names, else by its region of the panel, else by none, with the name it states",
          [got[k]["genes"] for k in ("a", "b", "c", "1:G1")] == [["G1"], ["G2", "G3"], [], ["G1", "G2"]] and got["c"]["named"] == ["OTHER"], str([got[k]["genes"] for k in got]))
    check("10 its cells: the first that states something, a sum, no sequence before a change; a part that states nothing is left out",
          (got["a"]["change"], got["a"]["detail"], got["a"]["support"], got["b"]["change"], got["b"]["detail"], got["b"]["value"], got["b"]["support"], got["c"]["change"], got["b"]["reading"])
          == ("p.(X1Y)", "c.1A>T", "4 of 10 reads", "c.2A>T", "c.2A>T, more", "", "", "c.3A>T", ""), str(got["b"]))
    check("10 a row names the choice it belongs to", (got["a"]["of"], got["1:G1"]["of"], got["2:G1"]["of"]) == (None, "1", "2"))
    check("10 what no gene can carry is counted, never dropped", made["left_out"] == [{"table": "whole", "of": "1", "n": 1, "words": "{n} of whole chromosomes"}], str(made["left_out"]))
    cells_of = column_store.table_of(list(small), small, 4)
    check("10 the entries of a row, for the filters above the tables", gene_findings.entry_cells(groups, ["G1", "G2,G3"], {"genes": ["gene"], "region": "label"}, cells_of, words)
          == ["G1", "G2;G3", gene_findings.NO_ENTRY, "G3"])
    for name, row in (("a table that is none", rows[0][:2] + ["nothing"] + rows[0][3:]), ("a condition without words for what it leaves out", rows[1][:4] + ["none"] + rows[1][5:])):
        tsv(cfg.assets / gene_findings.FILE, gene_findings.COLUMNS, [row])
        said = refused(lambda: gene_findings.read(cfg), gene_findings.FindingError)
        check(f"10 {name} is refused", said is True, str(said))
    held["small"]["names"] = [n for n in held["small"]["names"] if n != "class"]
    said = refused(lambda: gene_findings.make(listed, groups, [], held, entries, forms, words), gene_findings.FindingError, "class")
    check("10 a column the table does not have is refused, by name", said is True, str(said))


GOOD = '<svg class="dr" viewBox="0 0 10 10" width="100%" data-drawing="x"><g data-go="event:1"><title>a &lt; b</title><path d="M0 0L5 5" stroke="#000"/></g><text x="1" y="2">words &amp; more</text></svg>'


def drawings():
    again = final_report.safe_drawing(GOOD, "here")
    check("4 a drawing is written anew with its marks and its words", again.startswith("<svg") and "words &amp; more" in again and "a &lt; b" in again and 'd="M0 0L5 5"' in again, again)
    check("4 two drawings in one text", final_report.safe_drawing(GOOD + GOOD, "here").count("<svg") == 2)
    for name, text in (
            ("a script", GOOD.replace("<g ", "<script>1</script><g ")), ("a click", GOOD.replace("<g ", '<g onclick="x()" ')), ("a style", GOOD.replace("<g ", "<style>*{}</style><g ")),
            ("a style of an element", GOOD.replace("<g ", '<g style="background:url(x)" ')), ("a picture", GOOD.replace("<g ", '<image href="x.png"/><g ')),
            ("a link", GOOD.replace("<g ", '<a href="x">y</a><g ')), ("a use", GOOD.replace("<g ", '<use href="#x"/><g ')), ("another document", GOOD.replace("<g ", "<foreignObject><p>x</p></foreignObject><g ")),
            ("an address in a fill", GOOD.replace('stroke="#000"', 'fill="url(http://x)"')), ("a name space", GOOD.replace("<svg ", '<svg xmlns:q="http://x" q:href="y" ')),
            ("an entity", '<!DOCTYPE x [<!ENTITY y "z">]>' + GOOD), ("no drawing", "<p>words</p>"), ("nothing", ""), ("half a drawing", GOOD[:-8])):
        said = refused(lambda text=text: final_report.safe_drawing(text, "drawing q"), final_report.FinalError, "drawing q")
        check(f"4 {name} is refused, with the name of the drawing", said is True, str(said))

    manifest = {"tabs": [{"id": "one"}, {"id": "two"}]}

    def one(name, **more):
        return dict({"id": name, "svg": GOOD, "title": name, "tab": "two"}, **more)
    got = final_report.drawings_of(manifest, {"drawings": [
        one("late"), one("early", tab="one"), one("found", findings=[["a", "k1"], ["a", "k2"]], caption="<b>"), one("chosen", under_choice="c", chosen="guess 1"), {"id": "bare"}]})
    check("5 the drawings in the order of the tabs", [d["id"] for d in got["made"]] == ["early", "late", "found", "chosen"], str([d["id"] for d in got["made"]]))
    check("5 each with its title, its caption and the choice it is of", got["made"][2]["caption"] == "<b>" and got["made"][3]["said"] == ["guess 1"]
          and all(d["svg"].startswith("<svg") for d in got["made"]), str(got)[:300])
    check("5 one the file does not carry is named, and none is printed for it", got["lacking"] == ["bare"], str(got["lacking"]))
    check("5 a selection without drawings", final_report.drawings_of(manifest, {}) == {"made": [], "lacking": []})


def names():
    columns = ["id", "name", "gene_a", "gene_b", "band_a", "band_b", "chrom_a", "chrom_b", "kind", "reads"]
    rows = [["1", "not stated", "G1", "G1", "p1", "p1", "A", "A", "DEL", "9"], ["2", "not stated", "G1,G2", "G2", "p1", "p2", "A", "A", "DUP", "8"],
            ["3", "not stated", "G1", "G3", "p1", "q2", "A", "B", "TRA", "7"], ["4", "not stated", "not stated", "not stated", "Ap1", "Bq2", "A", "B", "TRA", "6"],
            ["5", "t(A;B)", "G1", "G3", "p1", "q2", "A", "B", "TRA", "5"], ["6", "not stated", "G1", "not stated", "p1", "Aq3", "A", "A", "INV", "4"],
            ["7", "not stated", "G1", "G4", "p1", "p1", "A", "A", "ODD", "3"]]
    held = {c: [r[n] for r in rows] for n, c in enumerate(columns)}
    rules = {"key": "id", "lead": "reads:desc", "sides": "chrom_?", "side_a": "first:chrom_?", "name": "name", "nothing": "not stated"}
    specs = [("row", "key"), ("called", "called name; gene_?; band_?; kind; DEL=deletion, DUP=duplication, INV=inversion, TRA=translocation")]
    try:
        made = event_table.derive(held, len(rows), rules, specs, words=("not stated",))
        got = dict(zip(made[1]["row"], made[1]["called"]))
    except Exception as exc:                 # said by the check below
        got = repr(exc)
    check("6 a name of the dictionary, genes once, two chromosomes apart, bands where there is no gene, an unknown kind as it is",
          got == {"1": "G1 deletion", "2": "G1, G2 duplication", "3": "G1 / G3 translocation", "4": "Ap1 / Bq2 translocation", "5": "t(A;B)", "6": "G1, Aq3 inversion", "7": "G1, G4 ODD"}, str(got))


def sentence():
    wrong = re.compile(rb"not validated on adaptive", re.I)
    there = [p for folder in ("assets", "bin", "modules", "workflows") for p in (REPO / folder).rglob("*")
             if p.is_file() and p.suffix in (".tsv", ".py", ".js", ".j2", ".nf", ".css", ".html") and wrong.search(p.read_bytes())]
    with zipfile.ZipFile(REPO / "tests" / "constructed_case" / "constructed_case.zip") as zf:
        there += [n for n in zf.namelist() if wrong.search(zf.read(n))]
    check("7 the sentence stands nowhere", not there, str(there[:3]))
    check("7 the statement of use stays", "Research use only: this result does not feed the classification." in (REPO / "assets" / "report_columns.tsv").read_text())


def main():
    with tempfile.TemporaryDirectory(prefix="report_parts_") as tmp:
        for name, part in (("parts", parts), ("cards", cards), ("changes", changes), ("drivers", drivers), ("findings", findings)):
            folder = Path(tmp) / name
            folder.mkdir()
            part(folder)
    drawings()
    names()
    sentence()
    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"test_report_parts: {PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
