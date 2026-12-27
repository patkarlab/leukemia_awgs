#!/usr/bin/env python3
"""
test_small_variant_facts.py

bin/small_variant_facts.py, the step that writes the two published
small-variant tables, and bin/check_expected_variants.py, which reads the
table of every row. Made-up genes, callers, coordinates and regions.

small_variant_facts.py
  1. the tables              no row lost or gained in either table; every
                             cell that came in is unchanged, Filter among
                             them; the head lines are kept and one is added
  2. the columns             the facts stand after the columns of the steps
                             before, at the places of the column table; the
                             gene list at the place of its group; the same
                             in both tables
  3. panel                   a gene of the panel BED, of a comma-joined
                             label and through an alias; a gene off the
                             panel; a row without a gene
  4. excluded locus, list    by the prefix of the gene; the gene list, with
                             an alias; without a list no such column
  5. duplicated regions      the first and the last base of a region count,
                             the bases beside them do not (the table has
                             0-based starts); a row longer than one base;
                             two regions and the copy most alike; another
                             chromosome; the duplication row and the row of
                             the rescue are read like any other
  6. without the table       both columns read not assessed, with the reason
  7. a step that did not run its columns are written at their places as not
                             assessed, with the step; the head says which
  8. the counts              every label of the rules in order, and all
                             rows; rows of the clinical table do not count
  9. no empty cell           in either table (bin/check_table_cells.py)
 10. the script stops        an unknown Filter value, a table that has a
                             column of the facts, a schema without a column,
                             a row of the regions with other cells, the
                             regions without their schema, Start that is no
                             number, a column table that gives the step
                             other columns, a gene list given twice
 11. the rules               the words of the step are rows of the rules
                             table, none of them the targeted pipeline's
 12. the module              calls the script with the tables, names the
                             scripts it imports, compares the rows, indexes
                             by Chr, Start and End, tests the cells, has a
                             stub
 16. the report            its rows for the two variant tabs and the
                             germline tab list every column the column
                             table names by itself, with the meaning of
                             the column table, and no column of the
                             clinical table alone for the table of every
                             row
 17. the run               the step is the last of the small-variant
                             path, fed by the filter and by the step of
                             the duplication rows; its four files are
                             published; the germline candidates read the
                             clinical table; the two steps that can be
                             switched off are behind their switches
check_expected_variants.py
 13. an expected variant with a row is reported with its Filter, whatever it
     is, and the check passes
 14. an expected variant without a row fails the check and is named
 15. gene alone: every row of the gene; exact allele; rows of other samples
     in the list are ignored; a compressed table is read
"""

import gzip
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
ASSETS = REPO / "assets"
RULES = ASSETS / "small_variant_rules.tsv"
COLUMNS = ASSETS / "small_variant_columns.tsv"
FACTS = BIN / "small_variant_facts.py"
EXPECTED = BIN / "check_expected_variants.py"
CELLS = BIN / "check_table_cells.py"
MODULE = REPO / "modules" / "local" / "facts_small_variants.nf"
REPORT_COLUMNS = ASSETS / "report_columns.tsv"
TRACK = REPO / "subworkflows" / "local" / "hg38_track.nf"
PUBLISHED = REPO / "conf" / "modules.config"
SETTINGS = REPO / "nextflow.config"

sys.path.insert(0, str(BIN))
from small_variant_assets import Columns, Rules  # noqa: E402

SAMPLE = "MADEUP_SAMPLE_LABEL_7"
OWN = ["panel_label", "on_panel", "excluded_locus", "listed_gene", "in_duplicated_region",
       "duplicated_region_copy", "exact_allele_not_common"]
EXACT = OWN[-1]
PASSES = 0
FAILURES = []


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
    """(head lines, rows as dicts, names) of a table, plain or compressed."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as handle:
        lines = handle.read().split("\n")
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


def header_of(columns, table, without=()):
    """The columns a table has before the facts step, with a made-up column
    where the groups of the callers and the sources stand; `without` names
    steps that did not run."""
    skipped = set(columns.written_by("facts"))
    for step in without:
        skipped.update(columns.written_by(step))
    header = []
    for name in columns.order(table):
        if name.startswith("{caller}"):
            header.append("madeupcaller_AF")
        elif name.startswith("{source}"):
            header.append("madeupsource_AF")
        elif name not in skipped:
            header.append(name)
    return header


def row(header, chrom, start, gene, label="PASS", end=None, **more):
    out = dict.fromkeys(header, ".")
    out.update(Sample=SAMPLE, Chr=chrom, Start=str(start), End=str(end or start), Ref="A",
               Alt="G", Gene=gene, Filter=label, HGVSp="MADEUP_PROTEIN_1.1:p.Xaa%sYaa" % start)
    out.update({name: value for name, value in more.items() if name in header})
    return out


def fixtures(work):
    (work / "panel.bed").write_text(
        "chrT\t0\t1000\tGENEAA\nchrT\t2000\t3000\tGENEBB,GENECC\nchrT\t4000\t5000\tIGQ1\n")
    (work / "aliases.tsv").write_text("alias\tsymbol\tnote\nOLDAA\tGENEAA\tx\nOLDCC\tGENECC\tx\n")
    (work / "excluded.tsv").write_text("prefix\treason\nIGQ\tx\n")
    (work / "list.tsv").write_text("symbol\ttier\nGENECC\t1\nGENEDD\t2\n")
    # Regions as the table lists them: 0-based start, end as the last base.
    names = ["bin", "chrom", "chromStart", "chromEnd", "name", "otherChrom", "otherStart",
             "otherEnd", "fracMatch", "more"]
    (work / "regions.sql").write_text(
        "CREATE TABLE `madeUpDups` (\n" + "".join("  `%s` int NOT NULL,\n" % n for n in names)
        + "  KEY `chrom` (`chrom`(8),`bin`)\n) ENGINE=MyISAM;\n")
    regions = [
        ("1", "chrT", "100", "200", "a", "chrU", "5000", "5100", "0.95", "x"),
        ("1", "chrT", "150", "400", "b", "chrV", "70", "320", "0.991", "x"),
        ("1", "chrT", "40000", "70000", "c", "chrT", "90000", "120000", "0.9", "x"),
        ("1", "chrW", "0", "10", "d", "chrT", "7", "17", "0.92", "x")]
    with gzip.open(work / "regions.txt.gz", "wt") as out:
        for cells in regions:
            out.write("\t".join(cells) + "\n")
    (work / "VERSION.tsv").write_text("version\tmade-up regions, release 9\ndownloaded\t2000-01-01\n")
    return ["--panel-bed", work / "panel.bed", "--aliases", work / "aliases.tsv",
            "--excluded-loci", work / "excluded.tsv", "--rules", RULES, "--columns", COLUMNS]


def region_arguments(work):
    return ["--duplicated-regions", work / "regions.txt.gz",
            "--duplicated-regions-schema", work / "regions.sql",
            "--duplicated-regions-version", work / "VERSION.tsv"]


def facts_checks(work, rules, columns):
    base = fixtures(work)
    head_all = header_of(columns, "all_rows")
    head_clin = header_of(columns, "clinical")
    labels = [label for _, label in rules.labels()]
    other = labels[3]
    all_rows = [
        row(head_all, "chrT", 100, "GENEAA"),                       # the base before a region
        row(head_all, "chrT", 101, "GENEBB", label=other),          # its first base
        row(head_all, "chrT", 200, "OLDCC"),                        # last base of one, inside two
        row(head_all, "chrT", 401, "GENEZZ", label=other),          # the base after
        row(head_all, "chrT", 395, "IGQ1", end=405),                # a row of eleven bases
        row(head_all, "chrT", 50000, "GENEDD"),                     # a long region
        row(head_all, "chrU", 5050, "."),                           # the other copy is not listed
        row(head_all, "chrW", 10, "OLDAA", label=labels[0])]
    clinical = [
        row(head_clin, "chrT", 100, "GENEAA", VV_HGVSp="MADEUP:p.(Xaa1Yaa)"),
        row(head_clin, "chrT", 200, "OLDCC", OncoVI_Classification="VUS"),
        row(head_clin, "chrT", 50000, "GENEDD", Callers="GENEDD_PileupRescue",
            VariantCaller_Count="0", Rescue_Note="made up"),
        row(head_clin, "chrT", 180, "GENEAA", label="PASS_GENEAA_ITD", end=210, Alt="<ITD>")]
    write(work / "all.tsv", head_all, all_rows, head=["# first line", "# second line"])
    write(work / "clinical.tsv", head_clin, clinical, head=["# a line of the clinical table"])
    outs = ["--out-all", work / "out.all.tsv", "--out-clinical", work / "out.clinical.tsv",
            "--out-counts", work / "out.counts.tsv"]
    tables = ["--all-rows", work / "all.tsv", "--clinical", work / "clinical.tsv"]
    done = run([FACTS] + tables + base + ["--gene-list", "listed_gene=%s" % (work / "list.tsv")]
               + region_arguments(work) + outs)
    if done.returncode != 0:
        check("1 the step runs", False, done.stderr[-600:])
        return
    head_a, out_a, names_a = read(work / "out.all.tsv")
    head_c, out_c, names_c = read(work / "out.clinical.tsv")
    same = all(out[name] == given[name] for given, out in zip(all_rows, out_a) for name in head_all) \
        and all(out[name] == given[name] for given, out in zip(clinical, out_c) for name in head_clin)
    check("1 the tables: no row is lost or gained in either table; every cell that came in is "
          "unchanged, Filter among them; the head lines are kept, and one line says what the "
          "step did, with the gene lists and the version of the table of regions",
          len(out_a) == len(all_rows) and len(out_c) == len(clinical) and same
          and head_a[:2] == ["# first line", "# second line"] and len(head_a) == 3
          and head_c[0] == "# a line of the clinical table" and len(head_c) == 2
          and "no rule applied and no row removed" in head_a[2] and "listed_gene" in head_a[2]
          and "4 regions of regions.txt.gz (version: made-up regions, release 9; downloaded: "
              "2000-01-01)" in head_a[2] and head_a[2] == head_c[1],
          f"{len(out_a)} {len(out_c)} {same} {head_a} {head_c}")

    check("2 the columns: the facts stand after the columns of the steps before, in the order "
          "of the column table, the gene list at the place of its group; the same in both "
          "tables; no other column moved",
          names_a == head_all + OWN and names_c == head_clin + OWN,
          f"{names_a[-8:]} {names_c[-8:]}")

    cell = {r["Start"] + r["Gene"]: r for r in out_a}
    check("3 panel: a gene of the panel BED, a gene of a comma-joined label and a gene through "
          "an alias are on the panel, with the label of the region; a gene the BED does not "
          "hold and a row without a gene are not, and their label is the missing word",
          [(r["on_panel"], r["panel_label"]) for r in out_a]
          == [("yes", "GENEAA"), ("yes", cell["101GENEBB"]["panel_label"]),
              ("yes", cell["101GENEBB"]["panel_label"]), ("no", "."), ("yes", "IGQ1"), ("no", "."),
              ("no", "."), ("yes", "GENEAA")]
          and "GENEBB" in cell["101GENEBB"]["panel_label"]
          and "GENECC" in cell["101GENEBB"]["panel_label"],
          str([(r["on_panel"], r["panel_label"]) for r in out_a]))

    check("4 excluded locus by the prefix of the gene; the gene list by the first column of its "
          "table, an alias resolved; a list is a column under its own name",
          [r["excluded_locus"] for r in out_a] == ["no"] * 4 + ["yes"] + ["no"] * 3
          and [r["listed_gene"] for r in out_a] == ["no", "no", "yes", "no", "no", "yes", "no", "no"],
          f"{[r['excluded_locus'] for r in out_a]} {[r['listed_gene'] for r in out_a]}")

    two = "rows of the table: 2; copy most alike: chrV:71-320, identity 0.991"
    check("5 duplicated regions: the base before a region and the base after it read no, its "
          "first and its last base yes (the table gives 0-based starts); a row inside two "
          "regions names the number and the copy most alike, with the place of that copy as "
          "bases; a row of several bases that reaches a region counts; a chromosome the table "
          "does not hold, and the place of a copy that is not itself listed, read no; a row "
          "at the last base of a region on another chromosome reads yes",
          [r["in_duplicated_region"] for r in out_a]
          == ["no", "yes", "yes", "no", "yes", "yes", "no", "yes"]
          and out_a[1]["duplicated_region_copy"]
          == "rows of the table: 1; copy most alike: chrU:5001-5100, identity 0.95"
          and out_a[2]["duplicated_region_copy"] == two
          and out_a[4]["duplicated_region_copy"]
          == "rows of the table: 1; copy most alike: chrV:71-320, identity 0.991"
          and out_a[5]["duplicated_region_copy"]
          == "rows of the table: 1; copy most alike: chrT:90001-120000, identity 0.9"
          and out_a[7]["duplicated_region_copy"]
          == "rows of the table: 1; copy most alike: chrT:8-17, identity 0.92"
          and [r["duplicated_region_copy"] for r in out_a if r["in_duplicated_region"] == "no"]
          == ["."] * 3
          and [r["in_duplicated_region"] for r in out_c] == ["no", "yes", "yes", "yes"]
          and out_c[3]["duplicated_region_copy"] == two and out_c[3]["on_panel"] == "yes",
          f"{[(r['in_duplicated_region'], r['duplicated_region_copy']) for r in out_a]} "
          f"{[(r['in_duplicated_region'], r['duplicated_region_copy']) for r in out_c]}")

    common = rules.label("common_polymorphism")
    limit = rules.number("common_polymorphism", "max_af_above")
    above, below = str(limit * 2), str(limit)
    looked = "not assessed: outside the regions of the made-up extract"
    asked = [  # Filter, Max_AF, max_population_frequency, population_status, the cell
        (common, above, below, "made up: listed", "yes"),
        (common, above, above, "made up: listed", "no"),
        (common, above, ".", "absent from made-up genomes and exomes", "no record"),
        (common, above, ".", looked, looked),
        (common, above, "not assessed: made-up reason", ".", "not assessed: made-up reason"),
        (common, ".", ".", "absent from made-up genomes and exomes", "."),  # the components' label
        (common, below, below, "made up: listed", "."),
        ("PASS", above, below, "made up: listed", "."),
        (other, above, below, "made up: listed", ".")]
    write(work / "common.tsv", head_all,
          [row(head_all, "chrT", 100 + n, "GENEAA", label=label, Max_AF=own,
               max_population_frequency=exact, population_status=status)
           for n, (label, own, exact, status, _cell) in enumerate(asked)])
    done = run([FACTS, "--all-rows", work / "common.tsv", "--clinical", work / "clinical.tsv"] + base
               + region_arguments(work)
               + ["--out-all", work / "common.out.tsv", "--out-clinical", work / "common.clin.tsv",
                  "--out-counts", work / "common.counts.tsv"])
    _head, held, _names = read(work / "common.out.tsv") if done.returncode == 0 else ([], [], [])
    check("7b a row labelled common by its own highest frequency says whether the exact allele is "
          "common at the same value of the rules table: yes at or below it, no above it, no "
          "record where the sources do not list the allele, and the reason where they were not "
          "looked up; every other row, a joined record that has the label of its components "
          "among them, holds the missing word; Filter is unchanged",
          [r[EXACT] for r in held] == [cell for *_rest, cell in asked]
          and [r["Filter"] for r in held] == [label for label, *_rest in asked]
          and "no record 1" in done.stderr and "yes 1" in done.stderr,
          f"{done.returncode} {[r[EXACT] for r in held]} {done.stderr[-300:]}")

    counts = (work / "out.counts.tsv").read_text().split("\n")
    check("8 the counts: every label of the rules in their order, also one without a row, then "
          "all rows; the rows of the clinical table are not counted",
          counts[0] == "Filter\trows" and [line.split("\t")[0] for line in counts[1:-1]]
          == labels + ["all rows"]
          and dict(line.split("\t") for line in counts[1:-1])
          == dict({label: "0" for label in labels},
                  **{"PASS": "5", other: "2", labels[0]: "1", "all rows": "8"})
          and counts[-1] == "",
          str(counts))

    cells = [run([CELLS, "--table", path]).returncode
             for path in (work / "out.all.tsv", work / "out.clinical.tsv")]
    check("9 no cell of either table is empty (bin/check_table_cells.py passes on both)",
          cells == [0, 0], str(cells))

    # 6. without the table of regions, and without a gene list
    plain = ["--out-all", work / "p.all.tsv", "--out-clinical", work / "p.clinical.tsv",
             "--out-counts", work / "p.counts.tsv"]
    done = run([FACTS] + tables + base + plain)
    _, p_all, p_names = read(work / "p.all.tsv") if done.returncode == 0 else ([], [], [])
    why = "not assessed: no table of duplicated regions was given to the run"
    check("6 without the table of regions both columns read not assessed, with the reason, and "
          "the head says so; without a gene list the tables have no such column and the "
          "other facts are as before",
          done.returncode == 0
          and all(r["in_duplicated_region"] == why and r["duplicated_region_copy"] == why
                  for r in p_all)
          and p_names == head_all + [name for name in OWN if name != "listed_gene"]
          and [r["on_panel"] for r in p_all] == [r["on_panel"] for r in out_a]
          and "gene lists: none; duplicated regions: no table of duplicated regions was given"
              in read(work / "p.all.tsv")[0][-1],
          done.stderr[-300:] + str(p_names[-6:]))

    # 7. a clinical table of a run in which two steps were switched off
    short = header_of(columns, "clinical", without=("VariantValidator", "OncoVI"))
    gone = [name for name in head_clin if name not in short]
    write(work / "short.tsv", short, [row(short, "chrT", 100, "GENEAA")])
    done = run([FACTS, "--all-rows", work / "all.tsv", "--clinical", work / "short.tsv"] + base
               + region_arguments(work) + ["--gene-list", "listed_gene=%s" % (work / "list.tsv")]
               + ["--out-all", work / "s.all.tsv", "--out-clinical", work / "s.clinical.tsv",
                  "--out-counts", work / "s.counts.tsv"])
    s_head, s_rows, s_names = read(work / "s.clinical.tsv") if done.returncode == 0 \
        else ([], [{}], [])
    by_step = {name: "not assessed: the step %s did not run"
               % ("OncoVI" if name.startswith("OncoVI") else "VariantValidator") for name in gone}
    check("7 a step that did not run: the columns the column table gives it are written at "
          "their places, so that the table has the columns of every run; each reads not "
          "assessed with the step; a head line names them; the table of every row, which "
          "has no such column, is as before",
          done.returncode == 0 and len(gone) == 13 and s_names == head_clin + OWN
          and all(s_rows[0][name] == by_step[name] for name in gone)
          and s_head[-1] == "# columns of steps that did not run, written as not assessed: "
          + ", ".join(gone)
          and (work / "s.all.tsv").read_text() == (work / "out.all.tsv").read_text(),
          done.stderr[-300:] + f" {len(gone)} {s_head[-1:]}")

    # 10. refusals
    def refused(what, arguments, *words):
        done = run([FACTS] + arguments + ["--out-all", work / "r.all.tsv", "--out-clinical",
                                          work / "r.clinical.tsv", "--out-counts",
                                          work / "r.counts.tsv"])
        return done.returncode == 1 and all(word in done.stderr for word in words), \
            "%s: %d %s" % (what, done.returncode, done.stderr[-200:])

    results = []
    write(work / "bad_label.tsv", head_all, [row(head_all, "chrT", 5, "GENEAA", label="MADE_UP")])
    results.append(refused("label", ["--all-rows", work / "bad_label.tsv", "--clinical",
                                     work / "clinical.tsv"] + base, "MADE_UP", "no label"))
    write(work / "twice.tsv", head_all + ["on_panel"],
          [row(head_all + ["on_panel"], "chrT", 5, "GENEAA")])
    results.append(refused("column", ["--all-rows", work / "twice.tsv", "--clinical",
                                      work / "clinical.tsv"] + base, "already has", "on_panel"))
    (work / "short.sql").write_text((work / "regions.sql").read_text().replace(
        "  `fracMatch` int NOT NULL,\n", ""))
    results.append(refused("schema", tables + base + [
        "--duplicated-regions", work / "regions.txt.gz", "--duplicated-regions-schema",
        work / "short.sql", "--duplicated-regions-version", work / "VERSION.tsv"],
        "fracMatch"))
    with gzip.open(work / "ragged.txt.gz", "wt") as out:
        out.write("1\tchrT\t100\t200\n")
    results.append(refused("ragged", tables + base + [
        "--duplicated-regions", work / "ragged.txt.gz", "--duplicated-regions-schema",
        work / "regions.sql", "--duplicated-regions-version", work / "VERSION.tsv"],
        "row 1 has 4 cells"))
    results.append(refused("no schema", tables + base + ["--duplicated-regions",
                                                         work / "regions.txt.gz"],
                           "needs its schema"))
    write(work / "word.tsv", head_all, [row(head_all, "chrT", "here", "GENEAA")])
    results.append(refused("start", ["--all-rows", work / "word.tsv", "--clinical",
                                     work / "clinical.tsv"] + base + region_arguments(work),
                           "not a whole number"))
    text = COLUMNS.read_text()
    changed = text.replace("\tfacts\t", "\tfilter\t", 1)
    (work / "columns.tsv").write_text(changed)
    results.append(refused("columns", tables + [str(a) if a != COLUMNS else work / "columns.tsv"
                                                for a in base], "this script writes"))
    results.append(refused("list twice", tables + base + [
        "--gene-list", "listed_gene=%s" % (work / "list.tsv"),
        "--gene-list", "listed_gene=%s" % (work / "list.tsv")], "given twice"))
    check("10 the script stops, and says why: a Filter value that is no label of the rules; a "
          "table that already has a column of the facts; a schema that lacks a column the "
          "step reads; a row of the regions with another number of cells; the regions "
          "without their schema; a Start that is no number; a column table that gives the "
          "step other columns; a gene list given twice",
          text != changed and all(ok for ok, _ in results),
          str([detail for ok, detail in results if not ok]))


def shared_checks(rules):
    theirs = Rules(RULES, column="tspipe_value")
    keys = rules.keys("facts")
    check("11 the rules: the words of the step (yes, no and no record, the wording of the copy, the two "
          "reasons, the name of the count of all rows) are rows of the rules table, and none "
          "is a value of the targeted pipeline",
          sorted(keys) == ["all_rows_word", "duplicated_copy_template", "exact_no_record_word",
                           "no_regions_table",
                           "no_word", "step_did_not_run", "yes_word"]
          and not [key for key in keys if theirs.has("facts", key)],
          str(keys))

    text = MODULE.read_text()
    script = text.split('script:')[1].split('stub:')[0]
    named = re.findall(r"#\s+(\S+\.py)", script)
    imported = {"small_variant_assets.py", "small_variant_filter.py", "small_variant_blacklist.py",
                "filter_al_somatic_candidates.py", "panel_labels.py"}
    check("12 the module calls the script with both tables, the panel BED, the aliases, the "
          "excluded loci, the rules and the column table, the gene list and the regions only "
          "when they are given; names the scripts the command imports; stops when a table "
          "has other rows than came in; indexes the table of every row by Chr, Start and "
          "End; tests the cells of both tables; has a stub with the four outputs",
          all(word in script for word in (
              "small_variant_facts.py", "--all-rows", "--clinical", "--panel-bed", "--aliases",
              "--excluded-loci", "--rules", "--columns", "--out-all", "--out-clinical",
              "--out-counts", "tabix -f -s 2 -b 3 -e 4", "check_table_cells.py --table"))
          and set(named) == imported and "NO_FILE" in text and "rows_in" in script
          and script.count("check_table_cells.py --table") == 2
          and all(word in text.split("stub:")[1] for word in (
              ".small_variants.all.tsv.gz ", ".small_variants.all.tsv.gz.tbi",
              ".small_variants.pass.tsv", ".small_variants.filter_counts.tsv")),
          str(named))


def report_checks(columns):
    """What the report's asset rows say of the published tables."""
    lines = [line.split("\t") for line in REPORT_COLUMNS.read_text().splitlines()
             if line.strip() and not line.startswith("#")]
    listed = {"variants_pass": {}, "variants_all": {}, "germline_candidates": {}}
    for cells in lines[1:]:
        row = dict(zip(lines[0], cells))
        for table in row["table"].split("|"):
            if table in listed:
                listed[table][row["column"]] = row
    every, clinical = columns.order("all_rows"), columns.order("clinical")
    alone = [name for name in clinical if name not in every]
    wrong = []
    for table, order in (("variants_pass", clinical), ("variants_all", every),
                         ("germline_candidates", clinical)):
        for name in order:
            if "{" in name:
                continue
            if name not in listed[table]:
                wrong.append(f"{table}: {name} has no row")
            elif listed[table][name]["meaning"] != columns.meaning(name):
                wrong.append(f"{table}: {name} has another meaning")
    check("16 the report's rows for the two variant tabs and the germline tab list every "
          "column the column table names by itself, with the meaning of the column table",
          not wrong, str(wrong[:5]))
    check("16 no column of the clinical table alone is listed for the table of every row",
          alone and not [name for name in alone if name in listed["variants_all"]],
          str([name for name in alone if name in listed["variants_all"]]))


def run_checks():
    """Where the step stands in the run."""
    track, published, settings = TRACK.read_text(), PUBLISHED.read_text(), SETTINGS.read_text()
    call = track[track.index("FACTS_SMALL_VARIANTS("):]
    call = call[:call.index("ch_small_variants = ")]
    check("17 the step is the last of the path: it takes the table of every row from the "
          "filter and the clinical table from the step of the duplication rows, and the "
          "run hands on its tables",
          "FILTER_SMALL_VARIANTS.out.all" in call
          and "DUPLICATION_ROWS_SMALL_VARIANTS.out.table" in call
          and "ch_small_variants = FACTS_SMALL_VARIANTS.out.all" in track
          and "ch_small_variants_pass = FACTS_SMALL_VARIANTS.out.pass" in track
          and "ch_small_variant_counts = FACTS_SMALL_VARIANTS.out.counts" in track, call[:300])
    block = published[published.index("withName: FACTS_SMALL_VARIANTS {"):]
    block = block[:block.index("withName:", 10)]
    check("17 its four files are published with the small variants of the sample",
          "hg38/calls/small_variants/${meta.id}" in block
          and "*.small_variants.{all.tsv.gz,all.tsv.gz.tbi,pass.tsv,filter_counts.tsv}" in block,
          block[:300])
    check("17 the germline candidates are read from the clinical table",
          re.search(r"GERMLINE_CANDIDATES\(\s+ch_small_variants_pass\b", track) is not None)
    check("17 the two steps that can be left out stand behind their switches, and the "
          "switches are parameters of the run",
          re.search(r"if \(!params\.skip_variantvalidator\) \{\s+VARIANTVALIDATOR_SMALL_VARIANTS\(",
                    track) is not None
          and re.search(r"if \(!params\.skip_oncovi\) \{\s+ONCOVI_SMALL_VARIANTS\(", track)
          is not None
          and re.search(r"^\s+skip_variantvalidator\s+= false$", settings, re.M) is not None
          and re.search(r"^\s+skip_oncovi\s+= false$", settings, re.M) is not None
          and "skip_variant_services" not in settings and "skip_variant_services" not in track)


def expected_checks(work, columns):
    header = header_of(columns, "all_rows") + OWN
    rows = [row(header, "chrT", 10, "GENEAA", ALT_COUNT="20", REF_COUNT="20", VAF_pct="50.0",
                Callers="One,Two", Consequence="missense_variant"),
            row(header, "chrT", 30, "GENECC", label="COMMON_POLYMORPHISM"),
            row(header, "chrT", 50, "GENEBB")]
    table = write(work / "e.all.tsv", header, rows, head=["# a line"])
    with open(table, "rb") as raw, gzip.open(work / "e.all.tsv.gz", "wb") as out:
        shutil.copyfileobj(raw, out)
    (work / "expected.tsv").write_text(
        "sample\tgene\tprotein\tchrom\tpos\tref\talt\n"
        "S\tGENEAA\tp.Xaa10Yaa\t\t\t\t\n"
        "S\tGENECC\t\t\t\t\t\n"
        "S\t\t\tchrT\t50\tA\tG\n"
        "OTHER\tGENEQQ\tp.Xaa1Yaa\t\t\t\t\n")
    done = run([EXPECTED, "--table", work / "e.all.tsv.gz", "--expected", work / "expected.tsv",
                "--sample", "S", "--out", work / "e.out.tsv"])
    out = [line.split("\t") for line in (work / "e.out.tsv").read_text().split("\n") if line] \
        if done.returncode == 0 else []
    names = out[0] if out else []
    found = [dict(zip(names, cells)) for cells in out[1:]]
    check("13 an expected variant with a row is reported with the cells of the row, whatever "
          "its Filter, and the check passes",
          done.returncode == 0 and len(found) == 3
          and found[0]["Filter"] == "PASS" and found[0]["ALT_COUNT"] == "20"
          and found[0]["Callers"] == "One,Two" and found[0]["VAF_pct"] == "50.0"
          and found[1]["Filter"] == "COMMON_POLYMORPHISM"
          and all(r["found"] == "row present" for r in found),
          done.stderr[-300:] + str(found[:1]))
    check("15 a gene alone reports every row of the gene; an exact allele is found by "
          "chromosome, position and alleles; the rows of another sample in the list are "
          "ignored; the compressed table is read",
          done.returncode == 0 and found[1]["expected"] == "GENECC (any call in the gene)"
          and found[2]["expected"] == "chrT:50 A>G" and found[2]["Gene"] == "GENEBB"
          and "3 expected for S, 0 without a row" in done.stderr,
          done.stderr[-300:])
    (work / "absent.tsv").write_text("sample\tgene\tprotein\nS\tGENEAA\tp.Xaa999Yaa\n")
    done = run([EXPECTED, "--table", table, "--expected", work / "absent.tsv", "--sample", "S",
                "--out", work / "a.out.tsv"])
    check("14 an expected variant without a row fails the check and is named in its table",
          done.returncode == 1
          and "GENEAA p.Xaa999Yaa\tNO ROW" in (work / "a.out.tsv").read_text(),
          f"{done.returncode} {done.stderr[-200:]}")


def main():
    rules, columns = Rules(RULES), Columns(COLUMNS)
    work = Path(tempfile.mkdtemp(prefix="facts_test_"))
    try:
        facts_checks(work, rules, columns)
        shared_checks(rules)
        report_checks(columns)
        run_checks()
        expected_checks(work, columns)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for name in FAILURES:
        print(f"  FAILED: {name[:300]}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
