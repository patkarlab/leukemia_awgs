#!/usr/bin/env python3
r'''
apply_panel_consistency_name_position.py

The panel-consistency gate checks each dictionary name against the positions
of its two partners.

Why
---
A dictionary row carries a cytogenetic name, and the annotator writes that
name beside every junction the row matches. Nothing compared the name with
where the two partners lie. A review of the dictionary on 21 Dec 2026 found
rows whose name puts the junction on the wrong chromosome or the wrong arm:
the four TRB_locus rows carried the names of the TRA/TRD translocations
(chromosome 14 where TRB is on 7), TRB_locus::TAL2 named an arm that
chromosome 9 does not give it, STMN1::SPI1 was named as a deletion on
chromosome 1 with SPI1 on 11, and RARB::TBL1XR1 as t(3;X) with both genes on
chromosome 3. A wrong name reaches the report unchanged.

What changes
------------
  bin/check_panel_consistency.py (0.3.0)
      New argument --cytobands (the T2T cytoband BED) and new finding
      dictionary_name_position: the chromosomes and arms in a row's name
      must fit where its two partners lie. A partner is placed by the
      panel's features that name it (per-gene BED and merged BED), an
      off-panel partner_b by its partner_b_band. A name written with '/'
      gives alternatives, and every alternative must fit. A name that
      states no chromosome is not checked, nor is a row with a partner the
      panel does not place; the report counts both.

      Bands are not compared below the arm. Where a publication gives a
      karyotype and it differs from the T2T band, the published one stands
      (laboratory's rule, 21 Dec 2026), so a band difference is not a
      finding; a wrong chromosome or arm is.

  modules/local/panel_consistency.nf, subworkflows/local/panel_gate.nf
      The gate passes params.cytoband_bed_t2t, the file the annotator
      already reads for its band fallback.

  tests/test_panel_consistency.py
      Cases 25 to 30.

  assets/PANEL_README.md
      The check in the list, and --cytobands in the by-hand command.

  assets/panel_consistency_exceptions.tsv
      The rows the new check finds today. Each is in group G of
      docs/PHASE1_PROPOSED_FUSION_ROWS.tsv with a proposed name and is
      listed here as "Decision pending", to be removed when the row is
      corrected. One is permanent: IGH::CRLF2 names t(Y;14) as well as
      t(X;14), and CRLF2 is placed on X only because the reference masks
      the Y copy of PAR1.

  assets/al_fusion_dictionary.README
      The name column says that the gate checks it.

  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
      The header of group G says which of its rows are listed as
      exceptions meanwhile.

Usage
-----
    python3 tools/patches/apply_panel_consistency_name_position.py --check
    python3 tools/patches/apply_panel_consistency_name_position.py
    python3 tools/patches/apply_panel_consistency_name_position.py --revert
'''

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# --------------------------------------------------------------------------
# bin/check_panel_consistency.py
# --------------------------------------------------------------------------
CHECKER = [
    (r'''                              its protection from the exclusion list
                                                           item: A::B (disease)
  anchor_duplicate            an anchor is listed twice in scope
''',
     r'''                              its protection from the exclusion list
                                                           item: A::B (disease)
  dictionary_name_position    the chromosomes or arms in the row's name do
                              not fit where its two partners lie
                              (--cytobands). A partner is placed by the
                              panel's features that name it, an off-panel
                              partner_b by its partner_b_band. Every
                              alternative of a name written with '/' must
                              fit. Bands are not compared below the arm: a
                              published karyotype may give a band that
                              differs from the T2T band, and it stands.
                                                           item: A::B (disease)
  anchor_duplicate            an anchor is listed twice in scope
'''),
    (r'''        --lesion-targets assets/al_lesion_targets.tsv \\
        --exceptions assets/panel_consistency_exceptions.tsv \\
''',
     r'''        --lesion-targets assets/al_lesion_targets.tsv \\
        --cytobands assets/chm13v2.0_cytobands_allchrs.bed \\
        --exceptions assets/panel_consistency_exceptions.tsv \\
'''),
    ('''import csv
import sys
from pathlib import Path
''',
     '''import csv
import re
import sys
from pathlib import Path
'''),
    ('__version__ = "0.2.1"\n', '__version__ = "0.3.0"\n'),
    ('''class Findings:
    """Collects findings and settles each against the accepted exceptions."""
''',
     r'''# A cytogenetic name, or one alternative of a name written with '/':
# kind(chromosomes)(bands), the bands optional. 't(9;22)(q34;q11)',
# 'inv(16)(p13.1q22)', 'der(17)'.
NAME_PART = re.compile(r"^\s*([a-z]+)\(([0-9XY;]+)\)(?:\(([^)]*)\))?\s*$")
BAND = re.compile(r"[pq][0-9.]*")
# The start of a partner_b_band: chromosome and arm.
BAND_PLACE = re.compile(r"^(?:chr)?([0-9]{1,2}|[XY])([pq])")


def read_cytobands(path):
    """Bands of a cytoband BED as contig -> [(start, end, band)]."""
    bands = {}
    for line in Path(path).read_text().splitlines():
        f = line.split("\t")
        if len(f) >= 4 and f[3][:1] in ("p", "q"):
            bands.setdefault(f[0], []).append((int(f[1]), int(f[2]), f[3]))
    return bands


def arm_at(bands, chrom, pos):
    """'p' or 'q' at a position, None where the file has no band there."""
    for start, end, band in bands.get(chrom, ()):
        if start <= pos < end:
            return band[0]
    return None


def parse_name(name):
    """The alternatives of a name that state one or two chromosomes.

    Each is (chromosomes, arms, text). The arms are those of the bands in
    the order written, or None where the alternative gives no band or
    gives something that is not a band.

      'inv(16)(p13.1q22)/t(16;16)' -> (['16'], ['p', 'q'], 'inv(16)(p13.1q22)')
                                      (['16', '16'], None, 't(16;16)')
      'episomal amplification'     -> nothing: it states no chromosome
    """
    out = []
    for part in name.split("/"):
        m = NAME_PART.match(part)
        if not m:
            continue
        chroms = m.group(2).split(";")
        if len(chroms) > 2:
            continue
        text, arms = m.group(3), None
        if text:
            pieces = text.split(";") if ";" in text else BAND.findall(text)
            got = [BAND.match(piece.strip()) for piece in pieces]
            if pieces and all(got):
                arms = [g.group(0)[0] for g in got]
        out.append((chroms, arms, part.strip()))
    return out


def name_fits(chroms, arms, places_a, places_b):
    """Whether one alternative of a name fits some placing of the partners.

    places_a, places_b: sets of (chromosome, arm), one element for each
    place the panel puts the partner. A gene of PAR1 can be on X and on Y.
    """
    for ca, aa in places_a:
        for cb, ab in places_b:
            if len(chroms) == 1:
                # One chromosome: both partners on it. One band names the
                # arm of both; two bands name the two arms in either order.
                if ca != chroms[0] or cb != chroms[0]:
                    continue
                if not arms:
                    return True
                if len(arms) == 1:
                    if aa == ab == arms[0]:
                        return True
                elif sorted(arms[:2]) == sorted((aa, ab)):
                    return True
            else:
                # Two chromosomes, the bands in the same order. Either
                # partner may be the one written first.
                for (c1, a1), (c2, a2) in (((ca, aa), (cb, ab)),
                                           ((cb, ab), (ca, aa))):
                    if (c1, c2) != (chroms[0], chroms[1]):
                        continue
                    if not arms or len(arms) != 2 or (a1, a2) == tuple(arms):
                        return True
    return False


class Findings:
    """Collects findings and settles each against the accepted exceptions."""
'''),
    ('''def check_fusion_tables(found, merged, gene_names, scope, dictionary,
                        anchors, lesions):
    panel_tok = set()
''',
     '''def check_fusion_tables(found, merged, gene_names, scope, dictionary,
                        anchors, lesions, genes=(), bands=None):
    """The fusion tables against the panel.

    Returns the tally of the name check: rows in scope, rows whose name was
    checked against the positions of the partners, rows whose name states
    no chromosome, and rows with a partner the panel does not place.
    """
    panel_tok = set()
'''),
    ('''    rows = scoped(dictionary, scope)
    pairs = {}
''',
     '''    # Every feature that can place a partner: per-gene entries first, then
    # the merged intervals, whose labels name loci the gene BED may not.
    features = [(tokens(f[3]), f[0], (f[1] + f[2]) // 2)
                for f in list(genes) + list(merged)]

    def places(name, band=""):
        """Where a partner lies: ({(chromosome, arm)}, how it was placed)."""
        t = tokens(name)
        out = set()
        for ftok, chrom, mid in features:
            if ftok & t:
                arm = arm_at(bands, chrom, mid)
                if arm:
                    out.add((chrom[3:] if chrom.startswith("chr") else chrom,
                             arm))
        if out:
            return out, ""
        m = BAND_PLACE.match(band)
        if m:
            return {(m.group(1), m.group(2))}, " (from partner_b_band)"
        return out, ""

    def placed(where):
        return " or ".join(sorted(f"{c}{arm}" for c, arm in where))

    rows = scoped(dictionary, scope)
    tally = {"rows": 0, "checked": 0, "no_chromosome": 0, "no_position": 0}
    pairs = {}
'''),
    ('''                      "unnamed and not protected from the exclusion list")
        a_on = bool(tokens(a) & panel_tok)
''',
     '''                      "unnamed and not protected from the exclusion list")
        tally["rows"] += 1
        if bands is not None:
            alternatives = parse_name((row.get("name") or "").strip())
            where_a, _how = places(a)
            where_b, how_b = places(
                b, (row.get("partner_b_band") or "").strip())
            if not alternatives:
                tally["no_chromosome"] += 1
            elif not where_a or not where_b:
                tally["no_position"] += 1
            else:
                tally["checked"] += 1
                wrong = [text for chroms, arms, text in alternatives
                         if not name_fits(chroms, arms, where_a, where_b)]
                if wrong:
                    found.add("dictionary_name_position", pair_item(row),
                              f"'{' and '.join(wrong)}' does not fit where "
                              f"the partners lie: {a} on {placed(where_a)}, "
                              f"{b} on {placed(where_b)}{how_b}")
        a_on = bool(tokens(a) & panel_tok)
'''),
    ('''            found.add("lesion_gene_unknown", gene,
                      "neither a feature of the per-gene BED nor named on "
                      "the panel: this lesion is never reported")
''',
     '''            found.add("lesion_gene_unknown", gene,
                      "neither a feature of the per-gene BED nor named on "
                      "the panel: this lesion is never reported")
    return tally
'''),
    ('''    ap.add_argument("--lesion-targets", type=Path, help="Lesion target table.")
''',
     '''    ap.add_argument("--lesion-targets", type=Path, help="Lesion target table.")
    ap.add_argument("--cytobands", type=Path,
                    help="T2T cytoband BED (contig, start, end, band). With "
                         "it, each dictionary name is checked against the "
                         "chromosomes and arms where its two partners lie.")
'''),
    ('''        for path in (dictionary_path, args.anchors, args.lesion_targets):
            if path is not None and not Path(path).exists():
                sys.stderr.write(f"ERROR: table not found: {path}\\n")
                return 1
        check_fusion_tables(found, merged, {g[3] for g in genes}, scope,
                            read_table(dictionary_path),
                            read_table(args.anchors),
                            read_table(args.lesion_targets))
''',
     '''        for path in (dictionary_path, args.anchors, args.lesion_targets,
                     args.cytobands):
            if path is not None and not Path(path).exists():
                sys.stderr.write(f"ERROR: table not found: {path}\\n")
                return 1
        bands = None
        if args.cytobands is not None:
            bands = read_cytobands(args.cytobands)
            if not bands:
                sys.stderr.write(f"ERROR: no p or q band in "
                                 f"{args.cytobands}\\n")
                return 1
        tally = check_fusion_tables(found, merged, {g[3] for g in genes},
                                    scope, read_table(dictionary_path),
                                    read_table(args.anchors),
                                    read_table(args.lesion_targets),
                                    genes=genes, bands=bands)
        if dictionary_path and bands is None:
            print("  names against positions: not checked (no --cytobands)")
        elif dictionary_path:
            print(f"  names against positions: {tally['checked']} of "
                  f"{tally['rows']} dictionary rows checked; "
                  f"{tally['no_chromosome']} state no chromosome, "
                  f"{tally['no_position']} have a partner this panel does "
                  f"not place")
'''),
]

# --------------------------------------------------------------------------
# modules/local/panel_consistency.nf
# --------------------------------------------------------------------------
MODULE = [
    (''' * Each optional input arrives in its own folder because several of them can
 * be the NO_FILE placeholder at once.
 */
''',
     ''' * Each optional input arrives in its own folder because several of them can
 * be the NO_FILE placeholder at once.
 *
 * The cytoband BED places each dictionary partner on a chromosome arm, so
 * that the name of every row can be checked against where its partners lie.
 */
'''),
    ('''    path exceptions,     stageAs: 'exceptions/*'
''',
     '''    path exceptions,     stageAs: 'exceptions/*'
    path cytobands
'''),
    ('''        ${lesion_arg} ${except_arg} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    cat <<-END_VERSIONS > versions.yml
''',
     '''        ${lesion_arg} ${except_arg} \\\\
        --cytobands ${cytobands} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    cat <<-END_VERSIONS > versions.yml
'''),
    ('''        ${lesion_arg} ${except_arg} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    echo '"${task.process}": stub (the check itself is real)' > versions.yml
''',
     '''        ${lesion_arg} ${except_arg} \\\\
        --cytobands ${cytobands} \\\\
        --strict \\\\
        --out ${panel}.panel_consistency.tsv \\\\
        | tee ${panel}.panel_consistency.txt

    echo '"${task.process}": stub (the check itself is real)' > versions.yml
'''),
]

GATE = [
    ('''            params.panel_consistency_exceptions
                ? file(params.panel_consistency_exceptions, checkIfExists: true)
                : no_file
        )
''',
     '''            params.panel_consistency_exceptions
                ? file(params.panel_consistency_exceptions, checkIfExists: true)
                : no_file,
            file(params.cytoband_bed_t2t, checkIfExists: true)
        )
'''),
]

# --------------------------------------------------------------------------
# assets/PANEL_README.md
# --------------------------------------------------------------------------
PANEL_README = [
    ('''- two dictionary partners that share an interval have `min_span_bp`;
''',
     '''- two dictionary partners that share an interval have `min_span_bp`;
- the chromosomes and arms in the name of each dictionary row fit where its
  two partners lie on T2T. Bands are not compared below the arm: where a
  publication gives a karyotype, the row carries the published bands, and
  these can differ from the T2T cytoband file;
'''),
    ('''        --lesion-targets   assets/al_lesion_targets.tsv \\
        --exceptions       assets/panel_consistency_exceptions.tsv --strict
''',
     '''        --lesion-targets   assets/al_lesion_targets.tsv \\
        --cytobands        assets/chm13v2.0_cytobands_allchrs.bed \\
        --exceptions       assets/panel_consistency_exceptions.tsv --strict
'''),
]

# --------------------------------------------------------------------------
# tests/test_panel_consistency.py
# --------------------------------------------------------------------------
TESTS = [
    ('''Legacy form
 24. --panel X --assets DIR --dictionary             files found by name
''',
     '''Legacy form
 24. --panel X --assets DIR --dictionary             files found by name
Names against positions (--cytobands)
 25. every name fits where its partners lie          no finding; one band,
                                                     two bands, either order
                                                     of the chromosomes
 26. a name on the wrong chromosome or arm           dictionary_name_position
 27. one alternative of a '/' name does not fit      dictionary_name_position
 28. an off-panel partner_b, placed by its band      dictionary_name_position
 29. a name that states no chromosome                no finding, counted
 30. without --cytobands                             not checked, and said so
'''),
    ('''LESIONS = [{"gene": "GENEC", "disease": "ALL", "reference": "t2t",
            "mode": "deletion"}]
''',
     '''LESIONS = [{"gene": "GENEC", "disease": "ALL", "reference": "t2t",
            "mode": "deletion"}]

# Arms for the made-up panel: GENEA on 1p, GENEB and GENEC on 1q, LOC_LOCUS
# on 2p. OFFGENE is off the panel and placed by its band, 9q34.
CYTOBANDS = [("chr1", 0, 8000, "p11"), ("chr1", 8000, 40000, "q11"),
             ("chr2", 0, 10000, "p11"), ("chr2", 10000, 20000, "q11")]
FITTING = ["inv(1)(p11q11)", "del(1)(q11q11)", "t(2;9)(p11;q34)"]
'''),
    ('''        write_bed(d / "genes_hg38.bed", self.genes_h)
''',
     '''        write_bed(d / "genes_hg38.bed", self.genes_h)
        with open(d / "cytobands.bed", "w") as fh:
            for c, s, e, band in CYTOBANDS:
                fh.write(f"{c}\\t{s}\\t{e}\\t{band}\\tgneg\\n")
'''),
    ('''            exceptions=None, out=True, tables=True):
''',
     '''            exceptions=None, out=True, tables=True, cyto=False):
'''),
    ('''                    "--lesion-targets", str(d / "lesions.tsv")]
''',
     '''                    "--lesion-targets", str(d / "lesions.tsv")]
            if cyto:
                cmd += ["--cytobands", str(d / "cytobands.bed")]
'''),
    ('''    run_args = {k: over.pop(k) for k in ("scope",) if k in over}
''',
     '''    run_args = {k: over.pop(k) for k in ("scope", "cyto") if k in over}
'''),
    ('''    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")
''',
     '''    print("Names against positions")

    def with_names(*names):
        return [dict(row, name=name) for row, name in zip(DICTIONARY, names)]

    def wrong(tag, index, name):
        names = list(FITTING)
        names[index] = name
        row = DICTIONARY[index]
        expect(root, tag,
               [("dictionary_name_position",
                 f"{row['partner_a']}::{row['partner_b']} ({row['disease']})")],
               dictionary=with_names(*names), cyto=True)

    def right(tag, index, name):
        names = list(FITTING)
        names[index] = name
        expect(root, tag, [], dictionary=with_names(*names), cyto=True)

    f = Fixture(root, "name_fits", dictionary=with_names(*FITTING))
    p, rows = f.run(cyto=True)
    check("every name fits where its partners lie: no finding, and the "
          "report counts the rows checked",
          p.returncode == 0 and rows == []
          and "3 of 3 dictionary rows checked" in p.stdout,
          p.stdout[-400:] + p.stderr[-300:])
    right("name_one_band", 1, "del(1)(q11)")
    right("name_no_band", 0, "inv(1)")
    right("name_reversed", 2, "t(9;2)(q34;p11)")
    right("name_same_chromosome_t", 0, "t(1;1)(p11;q11)")
    wrong("name_chromosome", 0, "t(1;2)(p11;q11)")
    wrong("name_arm", 1, "del(1)(p11p11)")
    wrong("name_one_band_arm", 0, "del(1)(p11)")
    wrong("name_arms_swapped", 2, "t(2;9)(q11;q34)")
    wrong("name_alternative", 0, "inv(1)(p11q11)/t(1;3)")
    wrong("name_band_place", 2, "t(2;8)(p11;q34)")

    f = Fixture(root, "name_no_chromosome",
                dictionary=with_names("episomal amplification", *FITTING[1:]))
    p, rows = f.run(cyto=True)
    check("a name that states no chromosome: no finding, counted",
          p.returncode == 0 and rows == []
          and "2 of 3 dictionary rows checked; 1 state no chromosome"
          in p.stdout, p.stdout[-400:])
    f = Fixture(root, "name_not_checked",
                dictionary=with_names("t(1;2)(p11;q11)", *FITTING[1:]))
    p, rows = f.run()
    check("without --cytobands the names are not checked, and the report "
          "says so",
          p.returncode == 0 and rows == []
          and "names against positions: not checked" in p.stdout,
          p.stdout[-400:])

    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")
'''),
]

# The findings of the new check on the day it is introduced. Item text is
# what the check prints. The dictionary is shared, so a legacy panel raises
# the rows of its own disease scope and gets the same reason.
PENDING = ("Found when this check was introduced (21 Dec 2026). Decision "
           "pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv, row {row}: "
           "{what} Remove this row when the name is corrected.")
NAME_FINDINGS = [
    ("RARB::TBL1XR1 (AML)", ("AL_v2", "AML"), PENDING.format(
        row="G07", what="the name is t(3;X) and both genes are on "
        "chromosome 3; inv(3)(p24.2q26.32) is proposed.")),
    ("IGH::CRLF2 (ALL)", ("AL_v2", "ALL"),
     "Accepted. The name gives both forms, t(X;14) and t(Y;14), because "
     "CRLF2 lies in PAR1, which is on X and on Y. The reference masks the "
     "Y copy of PAR1, so the panel places CRLF2 on X only and the t(Y;14) "
     "form cannot fit. The name is right as it stands (review table, row "
     "G23)."),
    ("ZEB2::CEBPE (ALL)", ("AL_v2", "ALL"), PENDING.format(
        row="G24", what="the first form of the name, inv(14), does not fit "
        "ZEB2 on chromosome 2, and the paper the row cites was not found "
        "to name the pair; the question is whether the row stays, as "
        "t(2;14)(q22.3;q11.2), or goes.").replace(
            "when the name is corrected", "when the row is settled")),
    ("TRB_locus::TAL1 (ALL)", ("AL_v2", "ALL"), PENDING.format(
        row="G01", what="the row carries the name of the TRA/TRD "
        "translocation, t(1;14), and TRB is on chromosome 7; "
        "t(1;7)(p32;q35), as published, is proposed.")),
    ("TRB_locus::TAL2 (ALL)", ("AL_v2", "ALL"), PENDING.format(
        row="G04", what="the name puts TAL2 at 9p32, a band chromosome 9 "
        "does not have; TAL2 is on 9q and t(7;9)(q34;q32) is proposed.")),
    ("TRB_locus::LMO1 (ALL)", ("AL_v2", "ALL"), PENDING.format(
        row="G02", what="the row carries the name of the TRA/TRD "
        "translocation, t(11;14), and TRB is on chromosome 7; "
        "t(7;11)(q34;p15) is proposed.")),
    ("TRB_locus::LMO2 (ALL)", ("AL_v2", "ALL"), PENDING.format(
        row="G03", what="the row carries the name of the TRA/TRD "
        "translocation, t(11;14), and TRB is on chromosome 7; "
        "t(7;11)(q34;p13) is proposed.")),
    ("STMN1::SPI1 (ALL)", ("AL_v2", "ALL"), PENDING.format(
        row="G06", what="the row is named as a deletion on chromosome 1, "
        "del(1)(p36), and SPI1 is on chromosome 11; t(1;11)(p36.11;p11.2) "
        "without the span guard is proposed.")),
]
EXC_LAST = (
    "ALL\tdictionary_not_callable\tIKZF2::NOTCH1 (ALL)\tRow added for "
    "aWGS_AL_v2 (review table, marks of 21 Dec 2026). Neither gene is on "
    "the legacy ALL panel, so the pair cannot be named there. Legacy panel, "
    "kept for reanalysis only; its output stays as it was.\n")
EXCEPTIONS = [
    (EXC_LAST, EXC_LAST + "".join(
        f"{panel}\tdictionary_name_position\t{item}\t{reason}\n"
        for panel in ("AL_v2", "AML", "ALL")
        for item, panels, reason in NAME_FINDINGS if panel in panels)),
]

DICT_README = [
    ("""                         junction). Say in the notes when a name is
                         inferred in this way.
""",
     """                         junction). Say in the notes when a name is
                         inferred in this way. The panel-consistency
                         gate compares the chromosomes and arms of every
                         name with where the two partners lie (finding
                         dictionary_name_position); it does not compare
                         bands.
"""),
]

REVIEW_TABLE = [
    ("""# abstract only, because six publishers' sites asked for a login.
#
""",
     """# abstract only, because six publishers' sites asked for a login.
# The gate now checks the chromosomes and arms of every name (finding dictionary_name_position). The rows it finds
# today are G01 to G04, G06, G07 and G24; they are listed in assets/panel_consistency_exceptions.tsv as decision
# pending, and G23 as accepted, so the gate passes until they are marked. Applying a mark removes its exception.
#
"""),
]

EDITS = {
    "bin/check_panel_consistency.py": CHECKER,
    "modules/local/panel_consistency.nf": MODULE,
    "subworkflows/local/panel_gate.nf": GATE,
    "assets/PANEL_README.md": PANEL_README,
    "tests/test_panel_consistency.py": TESTS,
    "assets/panel_consistency_exceptions.tsv": EXCEPTIONS,
    "assets/al_fusion_dictionary.README": DICT_README,
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": REVIEW_TABLE,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "panel_consistency_name_position_v1",
                          ".namepos.bak", EDITS))
