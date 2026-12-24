#!/usr/bin/env python3
"""
test_expected_junction.py

Tests the column expected_junction of the fusion dictionary: the type of
junction a row expects, read by the type check of bin/annotate_al_fusions.py
only where the row's name states no type (a name in words, der(...)).

Every gene, name and coordinate is made up. No patient data.

The check (type_contradiction)
------------------------------
  1. a name in words, the column empty                  no call contradicts it
  2. a name in words, the column a deletion             an inversion or a
                                                        duplication call
                                                        contradicts it and
                                                        the note names the
                                                        column; a deletion
                                                        call does not
  3. two kinds in the column                            either fits
  4. a name that states its type                        the column is not
                                                        read
  5. a call without a type                              contradicts nothing
The file (check_expected_junction, load_dictionary)
---------------------------------------------------
  6. a dictionary without the column                    loads
  7. a value that is not a kind                         stops
  8. a value beside a name that states its type         stops
  9. the repository's dictionary                        has the column; every
                                                        value is a kind on a
                                                        row whose name
                                                        states none
The panels that read the cell (expected_for, expected_junction_panels)
----------------------------------------------------------------------
 12. the second column empty                            every panel reads
                                                        the cell
 13. the second column names panels                     those panels read
                                                        the cell, the others
                                                        read nothing
 14. panels named beside an empty cell                  stops
 15. the repository's dictionary                        every panel named is
                                                        a block of
                                                        conf/panels.config
 16. the annotator on a panel that is not named         the call keeps the
                                                        name and its tier
The annotator
-------------
 10. a named row whose call contradicts the column      tier review,
                                                        match_quality
                                                        type_mismatch, the
                                                        note
 11. the review table                                   one row per
                                                        dictionary row whose
                                                        name states no type,
                                                        each with machine
                                                        columns for the
                                                        applier

Usage
-----
    python3 tests/test_expected_junction.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ASSETS = REPO / "assets"
ANNOTATOR = REPO / "bin" / "annotate_al_fusions.py"
REVIEW = REPO / "docs" / "PHASE1_PROPOSED_FUSION_ROWS.tsv"
sys.path.insert(0, str(REPO / "bin"))
import annotate_al_fusions as ann  # noqa: E402

PASSES = 0
FAILURES = []
HEADER = ["partner_a", "partner_b", "name", "disease", "tier", "frequency",
          "entity", "partner_b_band", "references", "notes", "min_span_bp",
          "with_row", "tier_with", "entity_with"]


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def call(sv_type, strands=None, mate="chr1"):
    return ann.SvRecord(chrom="chr1", pos=1_000_000, sv_id="made_up",
                        sv_type=sv_type, mate_chrom=mate, mate_pos=1_400_000,
                        filt="PASS",
                        info={"STRANDS": strands} if strands else {})


def dictionary(path, rows, column=True):
    header = HEADER + ([ann.EXPECTED_COLUMN, ann.EXPECTED_PANELS_COLUMN]
                       if column else [])
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, delimiter="\t",
                           lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(rows)
    return path


def entry(a, b, name, expected=None, panels=None):
    row = dict(partner_a=a, partner_b=b, name=name, disease="BOTH",
               tier="defining", entity="made-up entity")
    if expected is not None:
        row[ann.EXPECTED_COLUMN] = expected
    if panels is not None:
        row[ann.EXPECTED_PANELS_COLUMN] = panels
    return row


def panel_blocks():
    """The names of the panel blocks of conf/panels.config: the blocks
    one level inside `panels {`."""
    names, depth, inside = set(), 0, None
    for line in (REPO / "conf" / "panels.config").read_text().splitlines():
        text = line.split("//")[0].strip()
        if inside is None and text.startswith("panels") and text.endswith("{"):
            inside = depth
        elif (inside is not None and depth == inside + 1
              and text.endswith("{")):
            names.add(text[:-1].strip())
        depth += text.count("{") - text.count("}")
        if inside is not None and depth <= inside:
            inside = None
    return names


def loads(path):
    """(exit status, stderr) of loading a dictionary in a process of its
    own: the loader stops the program on a bad file."""
    res = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.path.insert(0, sys.argv[1]); "
         "import annotate_al_fusions as a; from pathlib import Path; "
         "print(len(a.load_dictionary(Path(sys.argv[2]), 'ANY')))",
         str(REPO / "bin"), str(path)], capture_output=True, text=True)
    return res.returncode, res.stdout.strip(), res.stderr


def main() -> int:
    print("The check")
    words = "made-up deletion in words"
    deletion, inversion, duplication = (call("DEL", "+-"), call("INV", "++"),
                                        call("DUP", "-+"))
    check("a name in words with the column empty: no call contradicts it",
          all(ann.type_contradiction(c, words, e) is None
              for c in (deletion, inversion, duplication)
              for e in ("", None, "  ")))
    why = ann.type_contradiction(inversion, words, "DEL")
    check("a name in words whose row expects a deletion: an inversion call "
          "contradicts it, and the note gives the call, the name and the "
          "column",
          why is not None and why.startswith(ann.TYPE_NOTE)
          and "the call is an inversion by breakend orientation (++)" in why
          and f"the row is named {words} and expects a deletion "
              f"({ann.EXPECTED_COLUMN})" in why, str(why))
    check("... a duplication call contradicts it, a deletion call does not",
          ann.type_contradiction(duplication, words, "DEL") is not None
          and ann.type_contradiction(deletion, words, "DEL") is None)
    check("... and the value is read whatever its case and spacing",
          ann.type_contradiction(inversion, words, " del ") is not None
          and ann.type_contradiction(deletion, words, " del ") is None)
    both = ann.type_contradiction(duplication, "der(1)", "INV,DEL")
    check("two kinds in the column: either fits, a third contradicts and "
          "the note names both",
          ann.type_contradiction(deletion, "der(1)", "INV,DEL") is None
          and ann.type_contradiction(inversion, "der(1)", "INV, DEL") is None
          and both is not None
          and "expects a deletion or an inversion" in both, str(both))
    between = call("TRA", mate="chr2")
    check("a junction between two chromosomes against a row that expects "
          "one within a chromosome, and the reverse",
          ann.type_contradiction(between, words, "DEL") is not None
          and ann.type_contradiction(between, words, "INTER") is None
          and ann.type_contradiction(deletion, words, "INTER") is not None)
    stated = ann.type_contradiction(deletion, "inv(1)(p13p13)", "DEL")
    check("a name that states its type: the name decides and the column is "
          "not read",
          stated is not None and ann.EXPECTED_COLUMN not in stated
          and ann.type_contradiction(inversion, "inv(1)(p13p13)", "DEL") is None,
          str(stated))
    check("without the third argument the check is what it was",
          ann.type_contradiction(inversion, words) is None
          and ann.type_contradiction(deletion, "inv(1)(p13p13)") is not None)
    untyped = ann.SvRecord(chrom="chr1", pos=1_000_000, sv_id="made_up",
                           sv_type="BND", mate_chrom="chr1",
                           mate_pos=1_400_000, filt="PASS", info={})
    check("a call whose type cannot be read contradicts nothing",
          ann.type_contradiction(untyped, words, "DEL") is None)
    try:
        ann.expected_kinds("DEL,sideways")
        refused = ""
    except ValueError as exc:
        refused = str(exc)
    check("a value that is not a kind is refused, and the message names it "
          "and the kinds",
          "SIDEWAYS" in refused and all(k in refused for k in ann.CALL_KINDS),
          refused)
    check("an empty cell gives no kind",
          ann.expected_kinds("") is None and ann.expected_kinds(None) is None
          and ann.expected_kinds("dup") == frozenset({"DUP"}))

    print("The panels that read the cell")
    everywhere = entry("GENEA", "GENEB", words, "DEL")
    check("the second column empty or absent: every panel reads the cell",
          all(ann.expected_for(row, panel) == "DEL"
              for row in (everywhere, dict(everywhere, **{
                  ann.EXPECTED_PANELS_COLUMN: "  "}))
              for panel in ("PANEL_ONE", "panel_two", "", None)))
    scoped = entry("GENEA", "GENEB", words, "DEL", " Panel_One , PANEL_THREE")
    check("the second column names panels: they read the cell, whatever "
          "the case and the spacing of the name",
          all(ann.expected_for(scoped, panel) == "DEL"
              for panel in ("PANEL_ONE", "panel_one", " Panel_Three ")))
    check("... and a panel that is not named reads nothing, so that no "
          "call contradicts the name there",
          all(ann.expected_for(scoped, panel) == ""
              for panel in ("PANEL_TWO", "PANEL", "", None))
          and ann.type_contradiction(
              inversion, words, ann.expected_for(scoped, "PANEL_TWO")) is None
          and ann.type_contradiction(
              inversion, words, ann.expected_for(scoped, "PANEL_ONE"))
          is not None)
    check("an empty cell names no panel",
          ann.expected_panels("") is None and ann.expected_panels(None) is None
          and ann.expected_panels("a, B") == frozenset({"A", "B"}))

    print("The file")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        rows = [entry("GENEA", "GENEB", words, "DEL"),
                entry("GENEC", "GENED", "t(1;2)(p13;q21)", ""),
                entry("GENEE", "GENEF", "der(3)")]
        ok = loads(dictionary(tmp / "with.tsv", rows))
        old = loads(dictionary(tmp / "without.tsv",
                               [entry("GENEA", "GENEB", words)], column=False))
        check("a dictionary with the column loads, and one without it loads "
              "as it always did",
              ok[:2] == (0, "3") and old[:2] == (0, "1"), f"{ok} {old}")
        bad = loads(dictionary(tmp / "bad.tsv",
                               [entry("GENEA", "GENEB", words, "sideways")]))
        check("a value that is not a kind stops the annotator and names the "
              "row and the column",
              bad[0] != 0 and "GENEA, GENEB" in bad[2]
              and ann.EXPECTED_COLUMN in bad[2], str(bad))
        twice = loads(dictionary(
            tmp / "twice.tsv", [entry("GENEC", "GENED", "t(1;2)(p13;q21)",
                                      "INTER")]))
        check("a value beside a name that states its type stops the "
              "annotator: the type is said in one place",
              twice[0] != 0 and "states its type" in twice[2], str(twice))

        orphan = loads(dictionary(
            tmp / "orphan.tsv", [entry("GENEA", "GENEB", words, "",
                                       "PANEL_ONE")]))
        check("panels named beside an empty cell stop the annotator, and "
              "the message names the row and both columns",
              orphan[0] != 0 and "GENEA, GENEB" in orphan[2]
              and ann.EXPECTED_PANELS_COLUMN in orphan[2]
              and "is empty" in orphan[2], str(orphan))

        with open(ASSETS / "al_fusion_dictionary.tsv") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            header, held = list(reader.fieldnames), list(reader)
        filled = [r for r in held if (r.get(ann.EXPECTED_COLUMN) or "").strip()]
        try:
            valid = all(ann.expected_kinds(r[ann.EXPECTED_COLUMN])
                        and ann.name_call_kinds(r["name"]) is None
                        for r in filled)
        except ValueError:
            valid = False
        check("the repository's dictionary has the column and, after it, "
              "the column of its panels, last; every value is a kind on a "
              "row whose name states no type",
              header[-2:] == [ann.EXPECTED_COLUMN, ann.EXPECTED_PANELS_COLUMN]
              and valid, f"{header[-2:]} {len(filled)} filled")
        blocks = panel_blocks()
        named = {p for r in held
                 for p in (ann.expected_panels(
                     r.get(ann.EXPECTED_PANELS_COLUMN)) or ())}
        check("the panel blocks of conf/panels.config are found, and every "
              "panel the dictionary names in that column is one of them",
              len(blocks) >= 2
              and named <= {b.upper() for b in blocks},
              f"blocks {sorted(blocks)} named {sorted(named)}")
        check("... and no row names panels beside an empty cell",
              all((r.get(ann.EXPECTED_COLUMN) or "").strip()
                  for r in held
                  if (r.get(ann.EXPECTED_PANELS_COLUMN) or "").strip()))

        print("The annotator")
        vcf = tmp / "one.vcf"
        model = [l.split("\t") for l in
                 (ASSETS / "aWGS_AL_v2_t2t_genes_chr.bed").read_text().splitlines()
                 if l.strip() and not l.startswith("#")]
        # Two genes of the repository's gene model on one chromosome, at
        # least 200 kb apart, taken by position and not by name.
        by_chrom = {}
        for f in model:
            by_chrom.setdefault(f[0], []).append((int(f[1]), int(f[2]), f[3]))
        pair = None
        for chrom, genes in sorted(by_chrom.items()):
            genes.sort()
            for first, second in zip(genes, genes[1:]):
                if second[0] - first[1] > 200_000 and first[2] != second[2]:
                    pair = (chrom, first, second)
                    break
            if pair:
                break
        if pair is None:
            raise SystemExit("test setup: no two genes 200 kb apart on one "
                             "chromosome in the gene model")
        chrom, first, second = pair
        a_pos = (first[0] + first[1]) // 2
        b_pos = (second[0] + second[1]) // 2
        vcf.write_text(
            "##fileformat=VCFv4.2\n"
            "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
            f"{chrom}\t{a_pos}\tcall_inv\tN\t<INV>\t.\tPASS\t"
            f"SVTYPE=INV;END={b_pos};STRANDS=++;SUPP_VEC=1;SUPPORT=9\n"
            f"{chrom}\t{a_pos + 40}\tcall_del\tN\t<DEL>\t.\tPASS\t"
            f"SVTYPE=DEL;END={b_pos + 40};STRANDS=+-;SUPP_VEC=1;SUPPORT=9\n")

        def annotated(name, expected, panels=None):
            made = dictionary(tmp / f"{name}.dictionary.tsv",
                              [entry(first[2], second[2], words, expected,
                                     panels)])
            out = tmp / f"{name}.tsv"
            res = subprocess.run(
                [sys.executable, str(ANNOTATOR), "--vcf", str(vcf),
                 "--panel-bed", str(ASSETS / "aWGS_AL_v2_t2t_chr.bed"),
                 "--gene-model", str(ASSETS / "aWGS_AL_v2_t2t_genes_chr.bed"),
                 "--cytoband-bed", str(ASSETS / "chm13v2.0_cytobands_allchrs.bed"),
                 "--dictionary", str(made),
                 "--anchors", str(ASSETS / "al_fusion_anchors.tsv"),
                 "--panel", "AL_v2", "--disease-scope", "ANY",
                 "--sample", "made_up", "--output", str(out)],
                capture_output=True, text=True)
            if res.returncode != 0:
                return {"error": res.stderr[-400:]}
            with open(out, newline="") as fh:
                return {r["sv_id"]: r for r in csv.DictReader(
                    (l for l in fh if not l.startswith("#")), delimiter="\t")}

        plain, typed = annotated("plain", ""), annotated("typed", "DEL")
        check("the column empty: both calls take the name and its tier, as "
              "they always did",
              "error" not in plain
              and {(r["known_pair"], r["tier"], r["match_quality"])
                   for r in plain.values()} == {(words, "defining", "full")},
              str(plain)[:400])
        inv, dele = typed.get("call_inv", {}), typed.get("call_del", {})
        check("the row expects a deletion: the inversion call keeps the "
              "name, takes the tier review and match_quality type_mismatch, "
              "and its note and flag say why",
              inv.get("known_pair") == words and inv.get("tier") == "review"
              and inv.get("match_quality") == "type_mismatch"
              and inv.get("match_flag") == ann.TYPE_NOTE
              and f"expects a deletion ({ann.EXPECTED_COLUMN})"
              in inv.get("dict_notes", ""), str(inv)[:400])
        check("... and the deletion call is the named rearrangement, "
              "unchanged",
              (dele.get("known_pair"), dele.get("tier"),
               dele.get("match_quality")) == (words, "defining", "full")
              and plain.get("call_del") == dele, str(dele)[:300])

        elsewhere = annotated("elsewhere", "DEL", "ANOTHER_PANEL")
        here = annotated("here", "DEL", "another_panel, al_v2")
        check("the row expects a deletion on another panel only: on this "
              "panel both calls take the name and its tier, as with the "
              "cell empty",
              "error" not in elsewhere and elsewhere == plain,
              str(elsewhere)[:400])
        check("... and on a panel the row names, the inversion call is "
              "reviewed as when no panel is named",
              "error" not in here and here == typed, str(here)[:400])

    print("The review table")
    lines = [l for l in REVIEW.read_text().splitlines()
             if l.strip() and not l.startswith("#")]
    review = list(csv.DictReader(lines, delimiter="\t"))
    proposed = [r for r in review
                if (r.get("apply_table") or "") == "dictionary"
                and ann.EXPECTED_COLUMN + "=" in (r.get("apply_set") or "")]
    untyped_rows = {(r["partner_a"], r["partner_b"]) for r in held
                    if ann.name_call_kinds(r["name"]) is None}

    def key_of(text):
        got = dict(part.split("=", 1) for part in text.split(" | ") if "=" in part)
        return got.get("partner_a"), got.get("partner_b")

    check("every dictionary row whose name states no type has one row of "
          "the review table that proposes its type",
          bool(untyped_rows)
          and sorted(key_of(r["apply_key"]) for r in proposed)
          == sorted(untyped_rows),
          f"{sorted(key_of(r['apply_key']) for r in proposed)} against "
          f"{sorted(untyped_rows)}")
    try:
        kinds_ok = all(ann.expected_kinds(dict(
            p.split("=", 1) for p in r["apply_set"].split(" | "))[ann.EXPECTED_COLUMN])
            for r in proposed)
    except (ValueError, KeyError):
        kinds_ok = False
    check("... each a change of that one cell to a kind, with a mark the "
          "applier knows",
          kinds_ok and all(r["apply_action"] == "change"
                           and r["mark"] in ("open", "accept", "reject",
                                             "hold", "applied")
                           for r in proposed),
          str([(r["id"], r["apply_set"], r["mark"]) for r in proposed]))
    applied = {key_of(r["apply_key"]) for r in proposed if r["mark"] == "applied"}
    in_file = {(r["partner_a"], r["partner_b"]) for r in filled}
    check("... and the dictionary holds a value exactly on the rows whose "
          "proposal is marked applied",
          applied == in_file, f"applied {sorted(applied)} file {sorted(in_file)}")

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
