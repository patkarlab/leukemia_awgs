#!/usr/bin/env python3
"""
test_small_variant_filter.py

Tests bin/small_variant_filter.py (duplicates, blacklist, overlap note,
variant class and Filter label of the annotated small-variant table), the
blacklist reader bin/small_variant_blacklist.py, the module of the step and
the two tools that write blacklist rows.

Every gene, caller, table and sample is made up. No patient data.

Parity with the targeted pipeline
---------------------------------
tests/filter_parity/ holds a constructed table and the answer that
variant_filter.py of patkarlab/nf-core-tspipe gave it, at the commit named
in its PROVENANCE.tsv (tools/make_filter_parity_fixture.py wrote both and
ran the targeted pipeline's own script for it).

  1. the fixture                      its constructed files are as the tool
                                      writes them; the answer is of the
                                      commit; every label is in it
  2. the targeted pipeline's values   same rows kept, in the same order;
                                      same reason, date, note, class and
                                      label on every row
  3. this assay's rules with the      the same label on every row
     caller row at 2 and the
     alternate-read row at 10
  4. this assay's values              the only rows that differ were
                                      LOW_CALLERS or LOW_DEPTH there

This pipeline's own behaviour
-----------------------------
  5. not carried over                 rows of one gene name on two
                                      chromosomes, and rows without a gene,
                                      get no overlap note
  6. duplicates                       among equals the first of the table;
                                      cells of this pipeline's own columns
                                      do not count
  7. variant class                    each class, and the word for the rest
  8. blacklist reader                 first row that matches; what is
                                      refused
  9. the tables                       columns at the places of the column
                                      table; no empty cell; the clinical
                                      table is the PASS rows in order; head
                                      lines kept
 10. counts, stages, blacklist hits   labels in the order of the rules;
                                      the hits with the label they would
                                      have without the blacklist
 11. a joined record                  takes the reason and the assay of a
                                      blacklisted component
 12. the script stops                 a column it reads is missing; the
                                      column table gives the step other
                                      columns; a row of another width; a
                                      blacklist that cannot be read
 13. columns and scripts              every column the column table gives
                                      to the merge and to the filter is
                                      named in that script
 14. the module                       calls the script with its tables,
                                      names the scripts it imports, makes
                                      its three comparisons, has a stub
The tools that write blacklist rows
-----------------------------------
 15. from a hand list                 a single-base change is an exact row,
                                      anything else a region; no row twice;
                                      the filter's matcher hits them
 16. from normal samples              each reason and each way an allele is
                                      not blacklisted
 17. from normal samples, again       a rebuild (here from ten of the
                                      tables) replaces this assay's rows
                                      only; a dry run writes nothing; fewer
                                      than two samples stop the tool
"""

import gzip
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
ASSETS = REPO / "assets"
TOOLS = REPO / "tools"
MODULE = REPO / "modules" / "local" / "filter_small_variants.nf"
FIXTURE = REPO / "tests" / "filter_parity"
RULES = ASSETS / "small_variant_rules.tsv"
COLUMNS = ASSETS / "small_variant_columns.tsv"
SCRIPT = BIN / "small_variant_filter.py"

sys.path.insert(0, str(BIN))
import small_variant_filter as filter_script  # noqa: E402
from small_variant_assets import AssetError, Columns, Hotspots, Rules  # noqa: E402
from small_variant_blacklist import Blacklist  # noqa: E402

KEY = ("Chr", "Start", "Ref", "Alt", "Gene")
THEIR_MISSING = ["-1", ".", "nan", "NA"]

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
    return subprocess.run([sys.executable] + [str(c) for c in command],
                          capture_output=True, text=True)


def read(path):
    """(head lines, rows as dicts) of a table."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", newline="") as handle:
        lines = handle.read().split("\n")
    head = [line for line in lines if line.startswith("# ")]
    body = [line for line in lines if line and not line.startswith("# ")]
    names = body[0].split("\t")
    return head, [dict(zip(names, line.split("\t"))) for line in body[1:]], names


def write(path, names, rows, head=()):
    with open(path, "w") as out:
        for line in head:
            out.write(line + "\n")
        out.write("\t".join(names) + "\n")
        for row in rows:
            out.write("\t".join(str(row[name]) for name in names) + "\n")


def filtered(table, rules, hotspots=FIXTURE / "hotspots.tsv",
             blacklist=FIXTURE / "blacklist.tsv"):
    columns = Columns(COLUMNS)
    _, _, rows = filter_script.read_rows(table, columns, rules)
    return filter_script.filter_rows(
        rows, rules, Hotspots(hotspots),
        Blacklist(blacklist, rules.integer("blacklist", "insertion_pad_bases")))


def translated(folder, name="input.tsv", head=()):
    """The fixture table with the targeted pipeline's missing word replaced
    by this pipeline's."""
    _, rows, names = read(FIXTURE / "input.tsv")
    missing = Rules(RULES).values("missing", "value")[0]
    for row in rows:
        for column in names:
            if row[column] == "-1":
                row[column] = missing
    write(folder / name, names, rows, head)
    return folder / name


def table_of(folder, name, rows, extra=()):
    """A constructed annotated table: the fixture's columns, then extra
    ones; cells not given hold the missing word."""
    _, _, names = read(FIXTURE / "input.tsv")
    names = names + list(extra)
    defaults = {"Sample": "S1", "Chr": "chr1", "Ref": "A", "Alt": "G",
                "Consequence": "missense_variant", "HGVSc": "ENST0000.1:c.100A>G",
                "HGVSp": "ENSP0000.1:p.Ala10Val", "IMPACT": "MODERATE",
                "VariantCaller_Count": "3", "Callers": "CallerA,CallerB,CallerC",
                "REF_COUNT": "70", "ALT_COUNT": "30", "VAF_pct": "30.0"}
    full = [{column: str(row.get(column, defaults.get(column, "."))) for column in names}
            for row in rows]
    write(folder / name, names, full)
    return folder / name


def main():
    work = Path(tempfile.mkdtemp(prefix="filter_test_"))
    expected = read(FIXTURE / "expected.tsv")[1] if (FIXTURE / "expected.tsv").is_file() else []
    cases = read(FIXTURE / "cases.tsv")[1] if (FIXTURE / "cases.tsv").is_file() else []
    provenance = {row["key"]: row["value"]
                  for row in read(FIXTURE / "PROVENANCE.tsv")[1]} \
        if (FIXTURE / "PROVENANCE.tsv").is_file() else {}
    ours = Rules(RULES)
    labels = [label for _, label in ours.labels()]

    # ------------------------------------------------------------- parity --
    done = run([TOOLS / "make_filter_parity_fixture.py", "--check", "--out", FIXTURE])
    check("1 the fixture: its constructed files are as the tool writes them; the answer is "
          "of the targeted pipeline's commit and scripts; every label is in the answer",
          done.returncode == 0
          and provenance.get("source_repository") == "patkarlab/nf-core-tspipe"
          and provenance.get("source_commit", "").startswith("1199a60")
          and provenance.get("script") == "bin/variant_filter.py"
          and len(provenance.get("script_md5", "")) == 32
          and len(cases) == int(provenance.get("rows_in", 0)) == 135
          and len(expected) == int(provenance.get("rows_out", 0)) == 131
          and sorted({row["Filter"] for row in expected}) == sorted(labels),
          done.stderr.strip()[-200:])

    theirs = Rules(RULES, column="tspipe_value")
    theirs.override("missing", "value", THEIR_MISSING)
    result = filtered(FIXTURE / "input.tsv", theirs)
    differ = []
    for row, want in zip(result.rows, expected):
        got = (row.chrom, row.start, row.ref, row.alt, row.gene, row.reason, row.date,
               row.dedup_note, row.variant_class, row.label)
        if got != tuple(want[name] for name in KEY + ("Blacklist_Reason", "Blacklist_Date",
                                                       "Dedup_Note", "Variant_Class", "Filter")):
            differ.append(got[:5])
    check("2 with the targeted pipeline's values the port keeps the same rows in the same "
          "order and gives every row the same reason, date, note, class and label",
          len(result.rows) == len(expected) == 131 and not differ
          and result.orphans == 1 and result.duplicates == 3
          and sum(1 for row in expected if row["Dedup_Note"]) == 15
          and sum(1 for row in expected if row["Blacklist_Reason"]) == 10,
          f"{len(result.rows)} rows, {len(differ)} differ: {differ[:3]}")

    table = translated(work)
    floors = Rules(RULES)
    floors.override("low_callers", "callers_below", [2])
    floors.override("low_depth", "alt_reads_below", [10])
    result = filtered(table, floors)
    differ = [(row.gene, row.label, want["Filter"])
              for row, want in zip(result.rows, expected) if row.label != want["Filter"]]
    check("3 with this assay's rules, the caller row at 2 and the alternate-read row at 10, "
          "the port gives every row the label of the targeted pipeline",
          len(result.rows) == 131 and not differ, str(differ[:3]))

    result = filtered(table, ours)
    changed = Counter((want["Filter"], row.label)
                      for row, want in zip(result.rows, expected) if row.label != want["Filter"])
    check("4 with this assay's values the only rows that differ were LOW_CALLERS or "
          "LOW_DEPTH there: six and two are PASS, one with a single read is LOW_DEPTH; a "
          "row no caller calls stays LOW_CALLERS",
          changed == {("LOW_CALLERS", "PASS"): 6, ("LOW_DEPTH", "PASS"): 2,
                      ("LOW_CALLERS", "LOW_DEPTH"): 1}
          and sum(1 for row in result.rows if row.label == "LOW_CALLERS") == 1
          and ours.integer("low_callers", "callers_below") == 1
          and ours.integer("low_depth", "alt_reads_below") == 2, str(dict(changed)))

    # ------------------------------------------------------ own behaviour --
    deletion = {"Ref": "ACT", "Alt": "A", "Consequence": "frameshift_variant"}
    rows = [
        dict(deletion, Chr="chr1", Start=1000, Gene="GENEP"),
        dict(Chr="chr2", Start=1003, Gene="GENEP"),
        dict(deletion, Chr="chr3", Start=2000, Gene="."),
        dict(Chr="chr3", Start=2003, Gene="."),
        dict(deletion, Chr="chr4", Start=3000, Gene="GENEQ"),
        dict(Chr="chr4", Start=3003, Gene="GENEQ"),
    ]
    result = filtered(table_of(work, "pairs.tsv", rows), ours)
    notes = [bool(row.dedup_note) for row in result.rows]
    check("5 not carried over from the targeted pipeline: rows of one gene name on two "
          "chromosomes and rows without a gene get no overlap note; the same pair in one "
          "gene on one chromosome does",
          notes == [False, False, False, False, True, True]
          and result.pairs == [(4, 5)]
          and result.rows[4].dedup_note == result.rows[5].dedup_note
          and "frameshift variants in GENEQ" in result.rows[4].dedup_note, str(notes))

    rows = [
        dict(Start=1000, Gene="GENER", REF_COUNT=11),
        dict(Start=1000, Gene="GENER", REF_COUNT=22),
        dict(Start=2000, Gene="GENES", rsID=".", OwnA="x", OwnB="x", OwnC="x", REF_COUNT=33),
        dict(Start=2000, Gene="GENES", rsID="rs1", REF_COUNT=44),
    ]
    extra = ["OwnA", "OwnB", "OwnC"]
    path = table_of(work, "twice.tsv", rows, extra)
    result = filtered(path, ours)
    _, _, kept = filter_script.read_rows(path, Columns(COLUMNS), ours)
    check("6 duplicates: among rows of equal standing the first of the table is kept; "
          "filled cells of this pipeline's own columns do not count",
          [row.place for row in result.rows] == [0, 3] and result.duplicates == 2
          and kept[2].filled + 1 == kept[3].filled, str([row.place for row in result.rows]))

    classes = [filter_script.variant_class(c, ours) for c in (
        "missense_variant", "splice_donor_variant&intron_variant", "synonymous_variant",
        "splice_region_variant&synonymous_variant", "intron_variant", ".",
        "Frameshift_Variant&splice_acceptor_variant")]
    check("7 the variant class: nonsynonymous before splice before synonymous; the word of "
          "the rules for the rest; capitals do not matter",
          classes == ["nonsynonymous", "splice", "synonymous", "synonymous", "other", "other",
                      "nonsynonymous"], str(classes))

    listed = Blacklist(FIXTURE / "blacklist.tsv")
    names = read(FIXTURE / "blacklist.tsv")[2]
    refused = []
    for change in ({"match_mode": "nearby"}, {"start": "1205", "end": "1199"},
                   {"start": "x"}, {"derived_from_assay": " "}):
        row = dict(zip(names, ("chr1", "1199", "1205", "region_indel", ".", ".", ".", ".",
                               "R", "E", "2026-01-01", "constructed")))
        row.update(change)
        write(work / "bad_blacklist.tsv", names, [row])
        try:
            Blacklist(work / "bad_blacklist.tsv")
            refused.append(False)
        except AssetError:
            refused.append(True)
    write(work / "bad_blacklist.tsv", names,
          [dict(zip(names, ("chr1", ".", ".", "exact", "100", ".", "T", ".", "R", "E",
                            "2026-01-01", "constructed")))])
    try:
        Blacklist(work / "bad_blacklist.tsv")
        refused.append(False)
    except AssetError:
        refused.append(True)
    write(work / "bad_blacklist.tsv", names[:-1], [])
    try:
        Blacklist(work / "bad_blacklist.tsv")
        refused.append(False)
    except AssetError:
        refused.append(True)
    check("8 the blacklist reader: the first row of the table that matches; a chromosome "
          "without its prefix; a position that is no number matches nothing; refused are an "
          "unknown mode, an empty region, a region without numbers, an empty assay, an exact "
          "row without an allele and a table without the assay column",
          listed.hit("chr1", "1232", "TCA", "T")["reason"] == "REGION_FIRST"
          and listed.hit("chr1", 1262, "TCA", "T")["reason"] == "EXACT_FIRST"
          and listed.hit("1", "1100", "C", "T")["gene"] == "GENE002"
          and listed.hit("chr1", "x", "C", "T") is None
          and listed.hit("chr1", "1203", "G", "T") is None
          and listed.hit("chr1", "1300", "-", "T") is None
          and all(refused) and len(refused) == 6, str(refused))

    # --------------------------------------------------- the written tables --
    head = ["# first head line of the annotated table", "# second head line"]
    table = translated(work, "with_head.tsv", head)
    out = {name: work / name for name in ("all.tsv", "clinical.tsv", "labels.tsv",
                                           "stages.tsv", "hits.tsv")}
    command = [SCRIPT, "--table", table, "--rules", RULES,
               "--hotspots", FIXTURE / "hotspots.tsv", "--blacklist", FIXTURE / "blacklist.tsv",
               "--columns", COLUMNS, "--out-all", out["all.tsv"],
               "--out-clinical", out["clinical.tsv"], "--out-counts", out["labels.tsv"],
               "--out-report", out["stages.tsv"], "--out-blacklist-hits", out["hits.tsv"]]
    done = run(command)
    if done.returncode != 0:
        check("the script runs on the constructed table", False, done.stderr.strip()[-300:])
        return finish()
    all_head, every, names = read(out["all.tsv"])
    clinical_head, clinical, clinical_names = read(out["clinical.tsv"])
    source_names = read(table)[2]
    column_table = Columns(COLUMNS)
    order = column_table.order("all_rows")
    placed = [name for name in names if name in order]
    last_of_theirs = source_names[-1]
    empty = [name for row in every + clinical for name in names if not row[name].strip()]
    passing = [row for row in every if row["Filter"] == "PASS"]
    check("9 the tables: the columns stand at the places of the column table, the five of "
          "the targeted pipeline behind its last, the assay last; no empty cell; the clinical "
          "table is the PASS rows in the order of the table; the head lines are kept and one "
          "is added",
          placed == [name for name in order if name in names]
          and names[names.index(last_of_theirs) + 1:] == [
              "Blacklist_Reason", "Blacklist_Date", "Dedup_Note", "Variant_Class", "Filter",
              "Blacklist_Assay"]
          and clinical_names == names and not empty
          and clinical == passing and len(passing) == 84 and len(every) == 131
          and all_head[:2] == head and len(all_head) == 3 and clinical_head == all_head
          and "small_variant_filter.py" in all_head[2]
          and [row["Start"] for row in every] == [row.start if row.start != "-1" else "."
                                                  for row in filtered(FIXTURE / "input.tsv",
                                                                      theirs).rows],
          f"{len(every)} rows, {len(passing)} PASS, {len(empty)} empty, head {len(all_head)}")

    counts = read(out["labels.tsv"])[1]
    stages = {row["item"]: int(row["rows"]) for row in read(out["stages.tsv"])[1]}
    hits = read(out["hits.tsv"])[1]
    by_label = Counter(row["Filter"] for row in every)
    otherwise = Counter(row["Filter_without_blacklist"] for row in hits)
    check("10 the counts: the ten labels in the order of the rules, then all rows; the "
          "stages in numbers; every row with a blacklist reason is in the hits table with "
          "the label it would have without the blacklist",
          [row["Filter"] for row in counts] == labels + ["all rows"]
          and all(int(row["rows"]) == by_label.get(row["Filter"], 0) for row in counts[:-1])
          and int(counts[-1]["rows"]) == 131
          and stages["rows of the annotated table"] == 135 and stages["rows kept"] == 131
          and sum(n for item, n in stages.items() if item.startswith("removed:")) == 4
          and stages["rows that match a blacklist row"] == 9
          and stages["joined records that take the blacklist reason of a component"] == 1
          and stages["pairs given the overlap note"] == 9
          and stages["rows with the overlap note"] == 15
          and len(hits) == by_label["BLACKLIST"] == 10
          and all(row["Filter"] == "BLACKLIST" for row in hits)
          and stages["rows with a blacklist reason that would otherwise be PASS"]
          == otherwise["PASS"] == 8
          and otherwise == {"PASS": 8, "COMMON_POLYMORPHISM": 1, "MNV_COMPONENT": 1}
          and stages["joined records that are COMMON_POLYMORPHISM because every "
                     "component is"] == 1,
          f"{dict(by_label)}; hits {dict(otherwise)}; {stages}")

    joined = [row for row in every if row["Blacklist_Reason"].startswith("MNV|")]
    component = [row for row in every if row["Blacklist_Reason"].startswith("GENEJ2100|")]
    check("11 a joined record takes the reason of its blacklisted component, with the bars "
          "of that reason replaced, and its assay; it has no date; a row that is not hit "
          "has the missing word in all three",
          len(joined) == 1 and len(component) == 1
          and joined[0]["Blacklist_Reason"]
          == "MNV|INHERITED_FROM_COMPONENT|GENEJ2100/ARTIFACT/component/with a bar in its "
             "evidence"
          and joined[0]["Blacklist_Assay"] == component[0]["Blacklist_Assay"] == "constructed"
          and joined[0]["Blacklist_Date"] == "." and component[0]["Blacklist_Date"] == "2026-01-01"
          and all(row["Blacklist_Reason"] == row["Blacklist_Date"] == row["Blacklist_Assay"] == "."
                  for row in every if row["Filter"] != "BLACKLIST")
          and len([row for row in every if len(row["Blacklist_Reason"].split("|")[-1]) == 80]) == 3)

    # ---------------------------------------------------------- it stops --
    def stops(change, word):
        command_now = [str(c) for c in command]
        for option, value in change.items():
            command_now[command_now.index(option) + 1] = str(value)
        ended = run(command_now)
        return ended.returncode == 1 and word in ended.stderr

    _, rows, names = read(table)
    write(work / "no_column.tsv", [n for n in names if n != "Max_AF"], rows)
    with open(work / "short_row.tsv", "w") as handle:
        handle.write("\t".join(names) + "\n" + "\t".join(["x"] * (len(names) - 1)) + "\n")
    text = COLUMNS.read_text()
    # The added column takes the place after the last column of each table.
    (work / "columns_more.tsv").write_text(
        text + "Another_Column\t%d\t%d\town\t.\tfilter\tA column the script does not write.\n"
        % (len(column_table.order("all_rows")) + 1, len(column_table.order("clinical")) + 1))
    # A column taken out, the places after it in each table moved up by one,
    # so that the column table still reads and the filter is reached.
    gone = next(line.split("\t")[1:3] for line in text.split("\n")
                if line.startswith("Blacklist_Assay\t"))
    fewer = []
    for line in text.split("\n"):
        cells = line.split("\t")
        if cells[0] == "Blacklist_Assay":
            continue
        if not line.startswith("#") and len(cells) > 2:
            for at in (1, 2):
                if cells[at].isdigit() and gone[at - 1].isdigit() \
                        and int(cells[at]) > int(gone[at - 1]):
                    cells[at] = str(int(cells[at]) - 1)
        fewer.append("\t".join(cells))
    (work / "columns_fewer.tsv").write_text("\n".join(fewer))
    check("12 the script stops with a message: a column it reads is missing; a row of "
          "another width; the column table gives the step a column it does not write, or "
          "lacks one it writes; the blacklist cannot be read",
          stops({"--table": work / "no_column.tsv"}, "Max_AF")
          and stops({"--table": work / "short_row.tsv"}, "cells")
          and stops({"--columns": work / "columns_more.tsv"}, "Another_Column")
          and stops({"--columns": work / "columns_fewer.tsv"}, "it writes")
          and stops({"--blacklist": work / "bad_blacklist.tsv"}, "derived_from_assay"))

    merge_text = (BIN / "merge_variant_annotations.py").read_text()
    filter_text = SCRIPT.read_text()
    unnamed = []
    for row in column_table.rows:
        name = row["column"]
        if name.startswith("{"):
            continue
        if row["written_by"] in ("callers", "joining", "annotation") \
                and f'"{name}"' not in merge_text:
            unnamed.append(name)
        if row["written_by"] == "filter" and f'"{name}"' not in filter_text:
            unnamed.append(name)
    check("13 every column the column table gives to the callers, the joining, the "
          "annotation and the filter is named in the script of that step",
          not unnamed and sorted(column_table.written_by("filter"))
          == sorted(filter_script.WRITES), str(unnamed))

    module = MODULE.read_text() if MODULE.is_file() else ""
    check("14 the module calls the script with its four tables, names the two scripts it "
          "imports, compares rows in and out, the labels with the rows and the clinical "
          "table with the last label, and has a stub",
          "small_variant_filter.py" in module and "small_variant_assets.py" in module
          and "small_variant_blacklist.py" in module
          and all(option in module for option in (
              "--table", "--rules", "--hotspots", "--blacklist", "--columns", "--out-all",
              "--out-clinical", "--out-counts", "--out-report", "--out-blacklist-hits"))
          and "n_in - removed" in module and '"\\$labelled" -ne "\\$n_all"' in module
          and '"\\$under_last" -ne "\\$n_clinical"' in module
          and "stub:" in module and "versions.yml" in module)

    # ------------------------------------------------- blacklist from a list --
    (work / "list.txt").write_text(
        "Chr Start Ref Alt\n"
        "chr9 500 A G\n"
        "chr9 600 ACGT A\n"
        "chr9  700\tA\tATT\n"
        "chr9 500 A G\n"
        "chr1 1100 C T\n")
    tool = [TOOLS / "blacklist_rows_from_list.py", "--list", work / "list.txt",
            "--blacklist", FIXTURE / "blacklist.tsv", "--rules", RULES,
            "--out", work / "blacklist_list.tsv", "--date", "2026-02-02"]
    done = run(tool + ["--assay", "made-up assay"])
    without_assay = run(tool + ["--assay", " "])
    added = [row for row in read(work / "blacklist_list.tsv")[1]
             if row["derived_from_assay"] == "made-up assay"] if done.returncode == 0 else []
    now = Blacklist(work / "blacklist_list.tsv") if done.returncode == 0 else None
    check("15 rows from a hand list: a single-base change is an exact row, anything else a "
          "region from the base before the position to the end of the longer allele; a row "
          "that is there is not added twice; the reason and evidence are those of the rules; "
          "the filter's matcher hits the same event written another way; no assay, no rows",
          done.returncode == 0 and without_assay.returncode == 1 and len(added) == 3
          and [(r["match_mode"], r["start"], r["end"], r["pos_exact"]) for r in added]
          == [("exact", "499", "500", "500"), ("region_indel", "599", "603", "."),
              ("region_indel", "699", "702", ".")]
          and {r["reason"] for r in added} == {"ARTIFACT"}
          and {r["evidence"] for r in added} == {"Imported from artefact list"}
          and {r["date_added"] for r in added} == {"2026-02-02"}
          and len(now.entries) == len(listed.entries) + 3
          and now.hit("chr9", 500, "A", "G") is not None
          and now.hit("chr9", 601, "CGT", "C") is not None
          and now.hit("chr9", 500, "A", "T") is None
          and now.hit("chr9", 603, "T", "G") is None,
          done.stderr.strip()[-200:] + str([(r["start"], r["end"]) for r in added]))

    # ---------------------------------------------- blacklist from normals --
    normals = 21

    def allele(start, carried, fraction, callers, consequence="missense_variant",
               gene="GENEN", hgvsp="ENSP0000.1:p.Ala10Val", count=None):
        return dict(start=start, carried=carried, fraction=fraction, callers=callers,
                    consequence=consequence, gene=gene, hgvsp=hgvsp, count=count)

    alleles = [
        allele(100, 11, 48, 3),                               # ubiquitous, high fraction
        allele(200, 11, 5, 2),                                # ubiquitous, supported
        allele(300, 16, 4, 1),                                # ubiquitous, single caller
        allele(400, 12, 4, 1),                                # low fraction, single caller
        allele(500, 3, 6, 2),                                 # recurrent, low fraction
        allele(600, 4, 50, 3),                                # local polymorphism
        allele(700, 4, 30, 3),                                # mid band
        allele(800, 2, 6, 2),                                 # below the least share
        allele(900, 5, 6, 2, gene="GENEA", hgvsp="ENSP0001.1:p.Arg132His"),   # hotspot
        allele(1000, 5, 50, 3, consequence="intron_variant"),  # non-coding polymorphism
        allele(1100, 5, 6, 2, consequence="intron_variant"),   # non-coding, low fraction
        allele(1200, 10, 6, 2, count="."),                     # rows without a caller count
        allele(1300, 1, 6, 2),                                 # one sample only
    ]
    names = ["Sample", "Chr", "Start", "Ref", "Alt", "Gene", "Consequence", "HGVSp",
             "VariantCaller_Count", "VAF_pct"]
    tables = []
    for sample in range(normals):
        rows = []
        for entry in alleles:
            if sample >= entry["carried"]:
                continue
            row = {"Sample": "N", "Chr": "chr7", "Start": entry["start"], "Ref": "A",
                   "Alt": "G", "Gene": entry["gene"], "Consequence": entry["consequence"],
                   "HGVSp": entry["hgvsp"],
                   "VariantCaller_Count": entry["count"] or entry["callers"],
                   "VAF_pct": entry["fraction"]}
            rows.append(row)
            if entry["start"] == 100:
                rows.append(row)     # the same allele twice in one table
        path = work / ("normal_%02d.tsv" % sample)
        write(path, names, rows, head=["# a head line"])
        if sample == 0:
            with open(path, "rb") as plain, gzip.open(str(path) + ".gz", "wb") as packed:
                packed.write(plain.read())
            path = Path(str(path) + ".gz")
        tables.append(path)
    start = work / "blacklist_start.tsv"
    start.write_text((FIXTURE / "blacklist.tsv").read_text()
                     + "\t".join(("chr7", "100", "100", "exact", "100", "A", "G", "GENEN",
                                  "UBIQUITOUS_IN_NORMALS", "taken over from another assay",
                                  "2026-01-01", "another assay")) + "\n")
    builder = [TOOLS / "blacklist_rows_from_normals.py", "--assay", "made-up assay",
               "--rules", RULES, "--hotspots", FIXTURE / "hotspots.tsv",
               "--date", "2026-03-03"]
    first = [arg for table in tables for arg in ("--table", table)]
    built = work / "blacklist_built.tsv"
    done = run(builder + first + ["--blacklist", start, "--out", built,
                                  "--report", work / "cohort.tsv"])
    mine = [row for row in read(built)[1] if row["derived_from_assay"] == "made-up assay"] \
        if done.returncode == 0 else []
    cohort = {row["key"].split(":")[1]: row["disposition"]
              for row in read(work / "cohort.tsv")[1]} if done.returncode == 0 else {}
    reasons = {row["pos_exact"]: row["reason"] for row in mine}
    text = built.read_text() if done.returncode == 0 else ""
    check("16 rows from normal samples (21 constructed tables, one of them compressed): the "
          "four reasons; not blacklisted are an allele of single-caller calls, the band "
          "between the two fractions, fewer samples than the least share, a hotspot residue "
          "and a non-coding polymorphism; a non-coding allele at low fraction is blacklisted; "
          "an allele counts once per sample; rows without a caller count and an allele of "
          "one sample are left out; the evidence is counts and fractions",
          done.returncode == 0
          and reasons == {"100": "UBIQUITOUS_IN_NORMALS", "200": "UBIQUITOUS_IN_NORMALS",
                          "300": "UBIQUITOUS_SINGLE_CALLER",
                          "500": "RECURRENT_IN_NORMALS_LOWVAF",
                          "600": "POPULATION_POLYMORPHISM_LOCAL",
                          "1100": "RECURRENT_IN_NORMALS_LOWVAF"}
          and {k: v for k, v in cohort.items() if k not in reasons}
          == {"400": "LOW_FRACTION_SINGLE_CALLER", "700": "MID_BAND", "800": "BELOW_MIN_SHARE",
              "900": "HOTSPOT_EXEMPT", "1000": "NONCODING_POLYMORPHISM"}
          and [row["evidence"] for row in mine if row["pos_exact"] == "100"]
          == ["11/21 normals, VAF median 48.0% (48.0-48.0); ENSP0000.1:p.Ala10Val"]
          and [row["evidence"] for row in mine if row["pos_exact"] == "1100"]
          == ["5/21 normals, VAF median 6.0% (6.0-6.0); ENSP0000.1:p.Ala10Val"]
          and "normal_" not in text and str(work) not in text
          and "# rows of the assay 'made-up assay': rebuilt 2026-03-03 from 21 normal samples"
          in text and "looked at from 3 of them" in text,
          done.stderr.strip()[-200:] + f" {reasons} {cohort}")

    second = [arg for table in tables[:10] for arg in ("--table", table)]
    rebuilt = work / "blacklist_rebuilt.tsv"
    done = run(builder + second + ["--blacklist", built, "--out", rebuilt])
    again = read(rebuilt)[1] if done.returncode == 0 else []
    others_before = [row for row in read(built)[1] if row["derived_from_assay"] != "made-up assay"]
    others_after = [row for row in again if row["derived_from_assay"] != "made-up assay"]
    dry = run(builder + first + ["--blacklist", start, "--out", work / "never.tsv", "--dry-run"])
    one = run(builder + ["--table", tables[0], "--blacklist", start, "--out", work / "never.tsv"])
    check("17 a rebuild replaces the rows this tool wrote for the assay and its note line, "
          "and touches no other row, also not a row of another assay with one of its "
          "reasons; a dry run writes nothing; fewer than two samples stop the tool",
          done.returncode == 0 and others_after == others_before
          and len(others_before) == len(listed.entries) + 1
          and {row["pos_exact"]: row["reason"] for row in again
               if row["derived_from_assay"] == "made-up assay"}
          == {"100": "UBIQUITOUS_IN_NORMALS", "200": "UBIQUITOUS_IN_NORMALS",
              "1100": "UBIQUITOUS_IN_NORMALS", "300": "UBIQUITOUS_SINGLE_CALLER",
              "400": "UBIQUITOUS_SINGLE_CALLER", "500": "RECURRENT_IN_NORMALS_LOWVAF",
              "800": "RECURRENT_IN_NORMALS_LOWVAF", "600": "POPULATION_POLYMORPHISM_LOCAL"}
          and rebuilt.read_text().count("# rows of the assay 'made-up assay'") == 1
          and "from 10 normal samples" in rebuilt.read_text()
          and dry.returncode == 0 and "nothing written" in dry.stdout
          and not (work / "never.tsv").exists()
          and one.returncode == 1 and "fewer than two" in one.stderr,
          done.stderr.strip()[-200:])
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
