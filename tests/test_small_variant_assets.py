#!/usr/bin/env python3
"""
test_small_variant_assets.py

Tests the asset tables of the small-variant path, their reader
(bin/small_variant_assets.py) and the tool that takes tables over from the
targeted pipeline (tools/take_over_variant_tables.py).

Every gene, residue and row of the constructed tables is made up. No patient
data. The tables of the repository are read for their form and counts only.

The reader, on constructed tables
---------------------------------
  1. rules           one value, a list in the order of its rows, a number, a
                     whole number; the labels in the order of their rows
  2. rules           what counts as no value: an empty cell, the missing
                     word, a cell that begins with the words of a tool that
                     could not answer; a number is read, text is not
  3. rules           the values of the targeted pipeline are read from their
                     column; a row that has none there is left out; a value
                     can be replaced for a comparison
  4. rules           what stops the reader: a rule that is not there, a list
                     where one value is needed, text where a number is
                     needed, an empty cell, a row of another width
  5. hotspots        a residue row, a row that names the change, a range;
                     the amino acid change is not compared
  6. hotspots        the protein change in three-letter, bracketed and
                     one-letter form; no protein change; another gene; the
                     next residue
  7. hotspots        rows that are not read are kept apart; a residue cell
                     that does not begin with a residue is not read
  8. hotspots        Always_Exempt: only the residues whose row says yes;
                     yes on a row that is not read stops the reader
  9. severity        the most severe term of a consequence; a term that is
                     not listed ranks last; a rank out of place stops the
                     reader
 10. columns         the order of each table; the columns of one step; a
                     gap in the places, a name twice, another origin stop
                     the reader
The tables of the repository
----------------------------
 11. rules           read without error; no empty cell; the ten labels in
                     the order of the targeted pipeline
 12. rules           the caller floor is 1 and the alternate-read floor 2;
                     both rows say why they differ from the targeted
                     pipeline; these two, the missing word, the column
                     ClinVar is read from, the second transcript set of
                     VariantValidator, three rows of the rescue and two of
                     the duplication rows are the only rows that differ
                     from it
 13. rules           every term of the term lists is in the severity order
 14. hotspots        read without error; the rows read and not read add up;
                     two rows say Always_Exempt yes; no row is changed here;
                     the columns the filter reads have no empty cell (the
                     source leaves cells of its notes empty, and they are
                     taken over as they stand)
 15. blacklist       twelve columns on every row; the modes are the two the
                     filter knows; an exact row has position and alleles, a
                     region row a region; every row names the assay it was
                     derived from
 16. severity        41 terms, ranked from 0
 17. columns         the targeted pipeline's 46 columns of the all-rows
                     table and 62 of the clinical table; the first ten of
                     both are the same; every all-rows column is in the
                     clinical table too; this pipeline's own columns stand
                     after them in both
 18. taken over      the check of the tool passes: the rows of the hotspot
                     table and of the blacklist, the terms of the severity
                     order and the files of CAVA are what was taken over
 19. taken over      the check fails when a row is changed, when a row is
                     added without saying so, when a file of CAVA is changed
                     and when a file is added beside them
The proposed corrections
------------------------
 20. every row of the hotspot table that is not read has a proposal; no
     proposal is marked for applying; every proposal of a new row says its
     source was not checked
 21. a proposal that changes a row, and one that adds a row, can be applied
     by the applier to a copy; the rows are then read, and the check of the
     tool still passes on the copy because the table says what was changed
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))

from small_variant_assets import (AssetError, Columns, Hotspots, Rules,  # noqa: E402
                                  Severity, read_table)

PY = os.environ.get("PYTHON", sys.executable)
ASSETS = REPO / "assets"
TOOL = REPO / "tools" / "take_over_variant_tables.py"
APPLIER = REPO / "tools" / "apply_review_rows.py"
PROPOSALS = REPO / "docs" / "SMALL_VARIANT_PROPOSED_HOTSPOT_ROWS.tsv"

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


def stops(call):
    try:
        call()
    except AssetError:
        return True
    return False


def write(folder, name, lines):
    path = Path(folder) / name
    path.write_text("\n".join(lines) + "\n")
    return path


RULES = [
    "# constructed rules",
    "rule\tkey\tvalue\ttspipe_value\tnote",
    "label\tfirst\tFIRST\tFIRST\t.",
    "label\tsecond\tSECOND\tSECOND\t.",
    "label\tpass\tPASS\tPASS\t.",
    "missing\tvalue\t.\t-1\t.",
    "missing\tprefix\tnot assessed\t.\t.",
    "first\tabove\t0.25\t0.5\twhy",
    "first\treads_below\t3\t7\twhy",
    "second\tterm\talpha_variant\talpha_variant\t.",
    "second\tterm\tbeta_variant\tbeta_variant\t.",
    "own\tshare\t0.9\t.\tonly here",
    "words\ttext\tsome words\tsome words\t.",
]

HOTSPOTS = [
    "# constructed hotspots",
    "Gene\tHotspot\tMatch_Type\tAlways_Exempt\tChanged_Here",
    "GENEA\tR100\tresidue\tno\tno",
    "GENEA\tV200F\tspecific_aa\tno\tno",
    "GENEA\tloop\tresidue_300_310\tno\tno",
    "GENEB\tS50\tresidue\tyes\tno",
    "GENEB\t77\tresidue\tno\tno",
    "GENEC\texon4_R90\tresidue\tno\tno",
    "GENEC\tany_LoF\tgene_lof\tno\tno",
    "GENED\tjoin\tfusion\tno\tno",
]

SEVERITY = [
    "# constructed order",
    "rank\tterm",
    "0\tworst_variant",
    "1\tmiddle_variant",
    "2\tmild_variant",
]

COLUMNS = [
    "# constructed columns",
    "column\tall_rows\tclinical\torigin\ttspipe_name\twritten_by\tmeaning",
    "One\t1\t1\ttspipe\t.\tcallers\tfirst",
    "Two\t2\t3\ttspipe\tOld_Two\tannotation\tsecond",
    "Three\t3\t.\ttspipe\t.\tfilter\tthird",
    "Four\t.\t2\town\t.\tannotation\tfourth",
]


def reader_checks(tmp):
    rules_path = write(tmp, "rules.tsv", RULES)
    rules = Rules(rules_path)
    check("1 rules: one value, a list in the order of its rows, a number, a whole number; "
          "the labels in the order of their rows",
          rules.value("words", "text") == "some words"
          and rules.values("second", "term") == ["alpha_variant", "beta_variant"]
          and rules.number("first", "above") == 0.25
          and rules.integer("first", "reads_below") == 3
          and rules.labels() == [("first", "FIRST"), ("second", "SECOND"), ("pass", "PASS")]
          and rules.label("second") == "SECOND"
          and rules.keys("first") == ["above", "reads_below"])
    check("2 rules: an empty cell, the missing word and a cell of a tool that could not answer "
          "hold no value; a number is read, text is not",
          rules.is_missing("") and rules.is_missing(".") and rules.is_missing(None)
          and rules.is_missing("not assessed: the service did not answer")
          and not rules.is_missing("0") and not rules.is_missing("-1")
          and rules.number_of("0.5") == 0.5 and rules.number_of("7") == 7.0
          and rules.number_of(".") is None and rules.number_of("text") is None
          and rules.number_of("nan") is None)
    theirs = Rules(rules_path, column="tspipe_value")
    replaced = Rules(rules_path)
    replaced.override("first", "reads_below", [7])
    check("3 rules: the values of the targeted pipeline are read from their column; a row "
          "that has none there is left out; a value can be replaced",
          theirs.number("first", "above") == 0.5 and theirs.integer("first", "reads_below") == 7
          and theirs.is_missing("-1") and not theirs.is_missing(".")
          and not theirs.has("own", "share") and rules.has("own", "share")
          and replaced.integer("first", "reads_below") == 7
          and stops(lambda: replaced.override("first", "no_such_key", [1])))
    empty = write(tmp, "rules_empty.tsv", RULES[:-1] + ["words\ttext\t\tsome words\t."])
    narrow = write(tmp, "rules_narrow.tsv", RULES[:-1] + ["words\ttext\tsome words"])
    check("4 rules: a rule that is not there, a list where one value is needed, text where a "
          "number is needed, an empty cell and a row of another width stop the reader",
          stops(lambda: rules.value("first", "no_such_key"))
          and stops(lambda: rules.value("second", "term"))
          and stops(lambda: rules.number("words", "text"))
          and stops(lambda: rules.integer("first", "above"))
          and stops(lambda: rules.keys("no_such_rule"))
          and stops(lambda: Rules(empty)) and stops(lambda: Rules(narrow))
          and stops(lambda: Rules(rules_path, column="note")))

    spots = Hotspots(write(tmp, "hotspots.tsv", HOTSPOTS))
    check("5 hotspots: a residue row, a row that names the change and a range are read; the "
          "amino acid change is not compared",
          spots.at_hotspot("GENEA", "p.Arg100His") and spots.at_hotspot("GENEA", "p.Arg100Cys")
          and spots.at_hotspot("GENEA", "p.Val200Phe") and spots.at_hotspot("GENEA", "p.Val200Leu")
          and spots.at_hotspot("GENEA", "p.Trp300Ter") and spots.at_hotspot("GENEA", "p.Leu310fs")
          and spots.at_hotspot("GENEA", "p.Gly305_Ala306insSer")
          and spots.at_hotspot("GENEB", "p.Lys77Arg"))
    check("6 hotspots: three-letter, bracketed and one-letter protein changes; no protein "
          "change; another gene; the next residue",
          spots.at_hotspot("GENEA", "ENSP0001.2:p.Arg100His")
          and spots.at_hotspot("GENEA", "p.(Arg100His)") and spots.at_hotspot("GENEA", "p.R100H")
          and not spots.at_hotspot("GENEA", ".") and not spots.at_hotspot("GENEA", "")
          and not spots.at_hotspot("GENEZ", "p.Arg100His")
          and not spots.at_hotspot("GENEA", "p.Arg101His")
          and not spots.at_hotspot("GENEA", "p.Arg1000His")
          and not spots.at_hotspot("GENEA", "p.Ala299Val")
          and not spots.at_hotspot("GENEA", "p.Ala311Val")
          and Hotspots.residue("p.Ser50=") == 50 and Hotspots.residue("c.100A>G") is None)
    check("7 hotspots: rows that are not read are kept apart; a residue cell that does not "
          "begin with a residue is not read",
          len(spots.read) == 5 and len(spots.not_read) == 3
          and [r["Hotspot"] for r in spots.not_read] == ["exon4_R90", "any_LoF", "join"]
          and not spots.at_hotspot("GENEC", "p.Arg90Gly")
          and not spots.at_hotspot("GENED", "p.Arg90Gly")
          and sorted(spots.ranges) == ["GENEA", "GENEB"])
    bad = list(HOTSPOTS)
    bad[8] = "GENEC\tany_LoF\tgene_lof\tyes\tno"
    odd = list(HOTSPOTS)
    odd[2] = "GENEA\tR100\tresidue\tmaybe\tno"
    check("8 hotspots: Always_Exempt holds only at the residues whose row says yes; yes on a "
          "row that is not read, and another word, stop the reader",
          spots.always_exempt("GENEB", "p.Ser50Phe") and spots.always_exempt("GENEB", "p.Ser50=")
          and not spots.always_exempt("GENEB", "p.Lys77Arg")
          and not spots.always_exempt("GENEA", "p.Arg100His")
          and not spots.always_exempt("GENEB", "p.Ser500Phe")
          and stops(lambda: Hotspots(write(tmp, "hotspots_bad.tsv", bad)))
          and stops(lambda: Hotspots(write(tmp, "hotspots_odd.tsv", odd))))

    severity = Severity(write(tmp, "severity.tsv", SEVERITY))
    check("9 severity: the most severe term of a consequence; a term that is not listed ranks "
          "last; a rank out of place stops the reader",
          severity.of("mild_variant&worst_variant") == 0 and severity.of("mild_variant") == 2
          and severity.of("unknown_variant") == severity.worst == 4
          and severity.of("unknown_variant&middle_variant") == 1
          and stops(lambda: Severity(write(tmp, "severity_bad.tsv",
                                           SEVERITY[:3] + ["2\tmiddle_variant"])))
          and stops(lambda: Severity(write(tmp, "severity_twice.tsv",
                                           SEVERITY + ["3\tmild_variant"]))))

    columns = Columns(write(tmp, "columns.tsv", COLUMNS))
    gap = COLUMNS[:5] + ["Four\t.\t4\town\t.\tannotation\tfourth"]
    twice = COLUMNS + ["One\t4\t.\town\t.\tcallers\tagain"]
    origin = COLUMNS[:5] + ["Four\t.\t2\tother\t.\tannotation\tfourth"]
    check("10 columns: the order of each table; the columns of one step; a gap in the places, "
          "a name twice and another origin stop the reader",
          columns.order("all_rows") == ["One", "Two", "Three"]
          and columns.order("clinical") == ["One", "Four", "Two"]
          and columns.written_by("annotation") == ["Two", "Four"]
          and columns.written_by("annotation", "clinical") == ["Four", "Two"]
          and columns.meaning("Three") == "third"
          and stops(lambda: columns.order("no_such_table"))
          and stops(lambda: columns.meaning("Five"))
          and stops(lambda: Columns(write(tmp, "columns_gap.tsv", gap)))
          and stops(lambda: Columns(write(tmp, "columns_twice.tsv", twice)))
          and stops(lambda: Columns(write(tmp, "columns_origin.tsv", origin))))


def repository_checks():
    rules = Rules(ASSETS / "small_variant_rules.tsv")
    labels = [label for _, label in rules.labels()]
    check("11 the rules table is read; no empty cell; the ten labels in the order of the "
          "targeted pipeline",
          labels == ["BLACKLIST", "MNV_COMPONENT", "COMMON_POLYMORPHISM", "LOW_IMPACT",
                     "CLINVAR_BENIGN", "NON_REPORTABLE_CONSEQUENCE", "LOW_CALLERS", "LOW_DEPTH",
                     "NO_CALLER_INFO", "PASS"]
          and all(row[c].strip() for row in rules.rows for c in Rules.COLUMNS), str(labels))
    differ = sorted((row["rule"], row["key"]) for row in rules.rows
                    if row["tspipe_value"] != "." and row["value"] != row["tspipe_value"])
    notes = {(row["rule"], row["key"]): row["note"] for row in rules.rows}
    why = "eight short-read callers"
    check("12 the caller floor is 1 and the alternate-read floor 2; both rows say why they "
          "differ; these two, the missing word, the column ClinVar is read from, the "
          "second transcript set of VariantValidator, three rows of the rescue and two of the "
          "duplication rows are the only rows that differ from the targeted pipeline",
          rules.integer("low_callers", "callers_below") == 1
          and rules.integer("low_depth", "alt_reads_below") == 2
          and why in notes[("low_callers", "callers_below")]
          and why in notes[("low_depth", "alt_reads_below")]
          and differ == [("annotation", "clinvar_column"),
                         ("duplication_rows", "consequence_not_in_frame"),
                         ("duplication_rows", "mark_template"),
                         ("low_callers", "callers_below"),
                         ("low_depth", "alt_reads_below"), ("missing", "value"),
                         ("paralogue_rescue", "caller_count"),
                         ("paralogue_rescue", "note_rescued"),
                         ("paralogue_rescue", "thresholds_apply_to"),
                         ("variantvalidator", "select_when_no_entry")]
          and "D11" in notes[("paralogue_rescue", "thresholds_apply_to")]
          and "D2" in notes[("annotation", "clinvar_column")]
          and "refuses" in notes[("variantvalidator", "select_when_no_entry")]
          and Rules(ASSETS / "small_variant_rules.tsv",
                    column="tspipe_value").integer("low_callers", "callers_below") == 2
          and Rules(ASSETS / "small_variant_rules.tsv",
                    column="tspipe_value").integer("low_depth", "alt_reads_below") == 10,
          str(differ))
    severity = Severity(ASSETS / "small_variant_consequence_severity.tsv")
    terms = rules.values("reportable_consequence", "term")
    for key in rules.keys("variant_class"):
        terms += rules.values("variant_class", key)
    unknown = sorted(set(terms) - set(severity.rank))
    check("13 every term of the term lists of the rules is in the severity order",
          not unknown and len(rules.values("reportable_consequence", "term")) == 14
          and rules.keys("variant_class") == ["nonsynonymous", "splice", "synonymous"]
          and len(rules.values("variant_class", "nonsynonymous")) == 10, str(unknown))

    spots = Hotspots(ASSETS / "small_variant_hotspots.tsv")
    exempt = [row for row in spots.rows if row["Always_Exempt"] == "yes"]
    changed = [row for row in spots.rows if row["Changed_Here"] != "no"]
    check("14 the hotspot table is read; rows read and not read add up; two rows say "
          "Always_Exempt yes; no row is changed here",
          len(spots.read) + len(spots.not_read) == len(spots.rows) == 67
          and len(spots.read) == 48 and len(exempt) == 2 and not changed
          and all(row[name].strip() for row in spots.rows for name in Hotspots.COLUMNS),
          f"{len(spots.rows)} rows, {len(spots.read)} read, {len(exempt)} exempt, "
          f"{len(changed)} changed")

    names, rows = read_table(ASSETS / "small_variant_blacklist.tsv")
    modes = {row["match_mode"] for row in rows}
    exact_ok = all(row["pos_exact"].isdigit() and row["ref_exact"] != "." and row["alt_exact"] != "."
                   for row in rows if row["match_mode"] == "exact")
    region_ok = all(row["start"].isdigit() and row["end"].isdigit()
                    and int(row["start"]) < int(row["end"])
                    for row in rows if row["match_mode"] == "region_indel")
    assays = {row["derived_from_assay"] for row in rows}
    check("15 the blacklist: twelve columns; the two modes the filter knows; an exact row has "
          "position and alleles, a region row a region; every row names its assay",
          len(names) == 12 and names[-1] == "derived_from_assay" and len(rows) == 1612
          and modes == {"exact", "region_indel"} and exact_ok and region_ok
          and len(assays) == 1 and all(a.strip() and a != "." for a in assays),
          f"{len(names)} columns, {len(rows)} rows, modes {sorted(modes)}")

    check("16 the severity order: 41 terms, ranked from 0",
          len(severity.rank) == 41 and sorted(severity.rank.values()) == list(range(41)))

    columns = Columns(ASSETS / "small_variant_columns.tsv")
    origin = {row["column"]: row["origin"] for row in columns.rows}
    every_all, every_clinical = columns.order("all_rows"), columns.order("clinical")
    all_rows = [name for name in every_all if origin[name] == "tspipe"]
    clinical = [name for name in every_clinical if origin[name] == "tspipe"]
    check("17 the column table: the targeted pipeline's 46 columns of the all-rows table "
          "and 62 of the clinical table; the first ten of both are the same; every all-rows "
          "column is in the clinical table; this pipeline's own columns stand after them in "
          "both",
          len(all_rows) == 46 and len(clinical) == 62 and all_rows[:10] == clinical[:10]
          and not set(every_all) - set(every_clinical) and all_rows[-1] == "Filter"
          and every_all[:46] == all_rows and every_clinical[:62] == clinical
          and every_all[46:] == every_clinical[62:],
          f"{len(all_rows)} and {len(clinical)} of {len(every_all)} and {len(every_clinical)}")


def run(args, cwd=None):
    return subprocess.run([PY] + [str(a) for a in args], capture_output=True, text=True, cwd=cwd)


def copy_assets(tmp, name):
    folder = Path(tmp) / name
    folder.mkdir()
    for table in ("small_variant_hotspots.tsv", "small_variant_blacklist.tsv",
                  "small_variant_consequence_severity.tsv"):
        shutil.copy(ASSETS / table, folder / table)
    shutil.copytree(ASSETS / "cava", folder / "cava")
    return folder


def change_line(path, pick, change):
    """Change the first row (not a comment, not the header) that pick takes."""
    lines = path.read_text().split("\n")
    header_seen = False
    for i, line in enumerate(lines):
        if line.startswith("#") or not line:
            continue
        if not header_seen:
            header_seen = True
            continue
        if pick(line):
            lines[i] = change(line)
            path.write_text("\n".join(lines))
            return True
    return False


def taken_over_checks(tmp):
    done = run([TOOL, "--check"])
    check("18 the check of the take-over tool passes on the repository",
          done.returncode == 0 and done.stdout.count("as taken over at") == 3
          and "6 files compared" in done.stdout, done.stdout + done.stderr)

    results = []
    folder = copy_assets(tmp, "changed_row")
    results.append(change_line(folder / "small_variant_hotspots.tsv", lambda l: True,
                               lambda l: l.replace("\t", "X\t", 1))
                   and run([TOOL, "--check", "--assets", folder]).returncode == 1)
    folder = copy_assets(tmp, "added_row")
    table = folder / "small_variant_hotspots.tsv"
    last = table.read_text().rstrip("\n").split("\n")[-1].split("\t")
    table.write_text(table.read_text() + "\t".join(["GENEQ"] + last[1:]) + "\n")
    results.append(run([TOOL, "--check", "--assets", folder]).returncode == 1)
    folder = copy_assets(tmp, "changed_blacklist")
    results.append(change_line(folder / "small_variant_blacklist.tsv", lambda l: True,
                               lambda l: l.replace("\t", "\t1", 1))
                   and run([TOOL, "--check", "--assets", folder]).returncode == 1)
    folder = copy_assets(tmp, "changed_term")
    results.append(change_line(folder / "small_variant_consequence_severity.tsv",
                               lambda l: l.startswith("3\t"), lambda l: "3\tmade_up_variant")
                   and run([TOOL, "--check", "--assets", folder]).returncode == 1)
    folder = copy_assets(tmp, "changed_cava")
    with open(folder / "cava" / "cava_config.template.txt", "a") as handle:
        handle.write("@made_up = TRUE\n")
    results.append(run([TOOL, "--check", "--assets", folder]).returncode == 1)
    folder = copy_assets(tmp, "added_cava")
    (folder / "cava" / "made_up.txt").write_text("made up\n")
    results.append(run([TOOL, "--check", "--assets", folder]).returncode == 1)
    check("19 the check fails on a changed row of the hotspot table, a row added without saying "
          "so, a changed row of the blacklist, a changed term, a changed file of CAVA and a "
          "file added beside them",
          all(results), str(results))


def proposal_checks(tmp):
    spots = Hotspots(ASSETS / "small_variant_hotspots.tsv")
    names, proposals = read_table(PROPOSALS)
    key = ("gene", "hotspot", "match_type", "disease_context")
    table_key = ("Gene", "Hotspot", "Match_Type", "Disease_Context")
    group_a = [tuple(p[c] for c in key) for p in proposals if p["group"] == "A"]
    not_read = [tuple(r[c] for c in table_key) for r in spots.not_read]
    group_b = [p for p in proposals if p["group"] == "B"]
    check("20 every row of the hotspot table that is not read has a proposal; no proposal is "
          "marked for applying; every proposed new row says its source was not checked",
          sorted(group_a) == sorted(not_read) and len(group_a) == len(set(group_a))
          and all(p["mark"] == "open" for p in proposals)
          and group_b and all(p["source_check"] == "not checked" for p in group_b)
          and all(p["apply_action"] == "add" for p in group_b)
          and len(group_a) + len(group_b) == len(proposals),
          f"{len(group_a)} proposals for {len(not_read)} rows not read")

    folder = copy_assets(tmp, "applied")
    review = Path(tmp) / "review.tsv"
    change = next(p for p in proposals if p["apply_action"] == "change")
    add = next(p for p in proposals if p["apply_action"] == "add"
               and p["match_type"] == "residue")
    wanted = {change["id"], add["id"]}
    lines = []
    for line in PROPOSALS.read_text().rstrip("\n").split("\n"):
        cells = line.split("\t")
        if cells[0] in wanted:
            assert cells[-1] == "open"
            cells[-1] = "accept"
        lines.append("\t".join(cells))
    review.write_text("\n".join(lines) + "\n")
    before = Hotspots(folder / "small_variant_hotspots.tsv")
    done = run([APPLIER, "--review", review, "--no-gate",
                "--table", f"hotspots={folder / 'small_variant_hotspots.tsv'}"], cwd=REPO)
    after = Hotspots(folder / "small_variant_hotspots.tsv") if done.returncode == 0 else before
    checked = run([TOOL, "--check", "--assets", folder])
    said = sorted(row["Changed_Here"] for row in after.rows if row["Changed_Here"] != "no")
    check("21 a proposal that changes a row and one that adds a row are applied to a copy; "
          "both rows are then read, and the check of the tool passes because the table says "
          "what was changed",
          done.returncode == 0 and len(after.rows) == len(before.rows) + 1
          and len(after.read) == len(before.read) + 2
          and len(after.not_read) == len(before.not_read) - 1
          and len(said) == 2 and said[0] == "added" and said[1].startswith("was Hotspot=")
          and checked.returncode == 0,
          done.stdout + done.stderr + checked.stderr)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        print("The reader, on constructed tables")
        reader_checks(tmp)
        print("The tables of the repository")
        repository_checks()
        taken_over_checks(tmp)
        print("The proposed corrections")
        proposal_checks(tmp)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
