#!/usr/bin/env python3
"""
apply_fusion_call_type.py

The annotator compares the type of a call with the type its dictionary
name states (review table F05; laboratory, 21 Dec 2026: "do it now, not in
phase 3").

Why
---
A dictionary row is matched on its two genes, whatever the caller made of
the junction. Since the names of group G state a type, the replay showed a
232 kb deletion call between PAX5 and ZCCHC7 carrying the row's name,
inv(9)(p13.2p13.2), at tier defining. The name contradicted the call.

The rule
--------
"When the call type contradicts the type in the name, print the pair
without the karyotype, add the note 'call type differs from the named
rearrangement', and do not report it under the name's tier."

  known_pair      the pair alone, PAX5::ZCCHC7
  entity, tier,
  known_freq      empty
  match_quality   type_mismatch
  dict_notes      "call type differs from the named rearrangement: the call
                  is a deletion, the row is named inv(9)(p13.2p13.2)"
  reportable      yes, as before: the junction is printed, not hidden. This
                  is my reading of "print the pair"; a junction that no
                  longer counts as reportable would be a call lost.

What a name states, and what a call states, is in the dictionary README
(CALL TYPE AGAINST THE NAME). In short: t(a;b) and dic(a;b) want a
junction between two chromosomes; inv, del and dup want that call type;
t(N;N) fits a deletion or duplication call; der(...) and every name in
words state nothing. An insertion call fits no name. A breakend pair
within one chromosome does not say its type and contradicts nothing.

Names in words are left out on purpose
--------------------------------------
'PAR1 deletion' says deletion, and my first version read it so. The replay
then showed the junction of the P2RY8::CRLF2 case (P2RY8 joined to a point
3.5 kb outside CRLF2, 9 reads, one caller) losing its name and its
defining tier, because the caller types that junction as an inversion and
no deletion call accompanies it. That is the case this phase's first
regression test was written for. I did not want this patch to take the
name from it on my reading of two words, so a name in words states no
type, which is also what naming rule 5 says (the expected junction type of
such a row is in its notes). Whether 'PAR1 deletion' should be compared is
put to the laboratory in the review table (F05).

The span guard runs first, so a small event inside one interval is still
'below_span' and not a type mismatch. The check applies to band matches
as well as to gene matches.

Applies to every panel: it is a statement about a name and a call, not
about a panel. Legacy output therefore changes where a stored junction
carried a name of another type; the replay lists each.

Test
----
tests/test_fusion_labels.py, group 6: constructed junctions from gene-model
coordinates. A deletion and a duplication call between PAX5 and ZCCHC7
give the pair without the karyotype; the inversion call keeps the name and
tier. CBFB with MYH11 keeps its name as INV, DEL or DUP (the t(16;16)
alternative) and loses it as an insertion. Names that state no type are
never contradicted: an inversion call across PAR1 keeps 'PAR1 deletion'.

Usage
-----
    python3 tools/patches/apply_fusion_call_type.py --check
    python3 tools/patches/apply_fusion_call_type.py
    python3 tools/patches/apply_fusion_call_type.py --revert
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# bin/annotate_al_fusions.py
EDITS_0 = [
    ('     every row. Rows marked BOTH always apply.\n\nThe script holds no biological priors of its own.',
     '     every row. Rows marked BOTH always apply.\n\n  4. CALL TYPE AGAINST THE NAME. A dictionary row is matched on its two\n     genes. Many names state a type of rearrangement (inv, del, dup, t),\n     and a call of another type between the same two genes is not that\n     rearrangement. Such a junction keeps the pair, loses the karyotype,\n     entity and tier, and says so (match_quality type_mismatch).\n\nThe script holds no biological priors of its own.'),
    ('import gzip\nimport sys\n',
     'import gzip\nimport re\nimport sys\n'),
    ('__version__ = "0.3.0"\n',
     '__version__ = "0.4.0"\n'),
    ('def annotate(records, panel, dictionary, anchors, sample, cytobands, panel_name,\n',
     '# -----------------------------------------------------------------------------\n# Call type against the type a name states\n# -----------------------------------------------------------------------------\n# One alternative of a cytogenetic name: kind(chromosomes), bands optional.\n_NAME_KIND = re.compile(r"^\\s*([a-z]+)\\(([0-9XY;]+)\\)")\nTYPE_NOTE = "call type differs from the named rearrangement"\n_KIND_WORDS = {"INTER": "a junction between two chromosomes",\n               "INS": "an insertion", "DEL": "a deletion",\n               "DUP": "a duplication", "INV": "an inversion"}\n\n\ndef name_call_kinds(name: str) -> Optional[frozenset]:\n    """The kinds of call a name is compatible with; None when it states none.\n\n    Kinds: DEL, DUP, INV (calls within one chromosome) and INTER (a junction\n    between two chromosomes).\n\n      \'t(9;22)(q34.1;q11.2)\'        {INTER}\n      \'dic(9;12)(p13;p13)\'          {INTER}\n      \'inv(9)(p13.2p13.2)\'          {INV}\n      \'del(1)(p33p33)\'              {DEL}\n      \'dup(22)(q12.3q12.3)\'         {DUP}\n      \'inv(16)(p13.1q22)/t(16;16)\'  {INV, DEL, DUP}\n      \'der(17)\'                     None\n      \'PAR1 deletion\'               None\n      \'episomal amplification\'      None\n\n    A translocation between the two homologues, t(N;N), is seen on one\n    reference chromosome as a junction that keeps the orientation of both\n    sides, which a caller writes as a deletion or a duplication and never\n    as an inversion. Every alternative of a name written with \'/\' counts.\n    A name with an alternative that states no type states none: \'der(17)\'\n    does not say what the junction looks like.\n\n    A name in words states no type, whatever its words. By the laboratory\'s\n    naming rule 5 such a name was chosen instead of a cytogenetic one and\n    the expected junction type is in the row\'s notes, not in the name. That\n    keeps \'PAR1 deletion\' out of the comparison, deliberately: see the\n    dictionary README.\n    """\n    kinds = set()\n    for part in (name or "").split("/"):\n        part = part.strip()\n        if not part:\n            continue\n        m = _NAME_KIND.match(part)\n        if not m:\n            return None\n        kind, chroms = m.group(1), m.group(2).split(";")\n        if kind in ("t", "dic") and len(chroms) == 2:\n            if chroms[0] != chroms[1]:\n                kinds.add("INTER")\n            elif kind == "t":\n                kinds.update(("DEL", "DUP"))\n            else:\n                return None\n        elif kind in ("inv", "del", "dup") and len(chroms) == 1:\n            kinds.add(kind.upper())\n        else:\n            return None\n    return frozenset(kinds) if kinds else None\n\n\ndef call_kind(record) -> Optional[str]:\n    """The kind of a call, in the vocabulary of name_call_kinds.\n\n    None where the call does not say: a breakend pair within one chromosome\n    (BND, TRA) can be any of the three, and a record without a mate cannot\n    be compared. An insertion is its own kind, which no name states.\n    """\n    if record.mate_chrom is None:\n        return None\n    if record.mate_chrom != record.chrom:\n        return "INTER"\n    t = (record.sv_type or "").upper()\n    return t if t in ("DEL", "DUP", "INV", "INS") else None\n\n\ndef type_contradiction(record, name) -> Optional[str]:\n    """Why the call cannot be the rearrangement the name states, or None."""\n    stated = name_call_kinds(name)\n    kind = call_kind(record)\n    if stated is None or kind is None or kind in stated:\n        return None\n    return (f"{TYPE_NOTE}: the call is {_KIND_WORDS[kind]}, "\n            f"the row is named {name}")\n\n\ndef annotate(records, panel, dictionary, anchors, sample, cytobands, panel_name,\n'),
    ('                    hit, quality = None, "below_span"\n\n',
     '                    hit, quality = None, "below_span"\n\n        # Call type against the name. A row is matched on its two genes,\n        # whatever the caller made of the junction, so a deletion between\n        # PAX5 and ZCCHC7 took the row\'s name, inv(9)(p13.2p13.2), and its\n        # tier. Where the type of the call contradicts the type the name\n        # states, the pair is still printed, without the karyotype and\n        # without the entity, tier and frequency that belong to the named\n        # rearrangement, and the note says why. The junction stays\n        # reportable and keeps a non-empty known_pair: it joins the two\n        # genes of a known pair and a reader should see it, but it is not\n        # reported as the named entity. (Laboratory, 21 Dec 2026.)\n        if hit:\n            _why = type_contradiction(r, hit.get("name", ""))\n            if _why:\n                hit = {"name": f"{(hit.get(\'partner_a\') or \'\').strip()}::"\n                               f"{(hit.get(\'partner_b\') or \'\').strip()}",\n                       "notes": _why}\n                quality = "type_mismatch"\n\n'),
]

# tests/test_fusion_labels.py
EDITS_1 = [
    ('   the evidence that nothing depended on it.\n',
     '   the evidence that nothing depended on it.\n6. The type of the call against the type the name states. A deletion\n   call between PAX5 and ZCCHC7, a pair named as an inversion, keeps\n   the pair and loses the karyotype, entity and tier; the inversion\n   call keeps them. A name that states no type, which includes every\n   name in words, is never contradicted.\n'),
    ('def test_anchor_rule(ann):\n',
     'def test_call_type(ann):\n    print("the type of the call against the type the name states")\n    kinds = getattr(ann, "name_call_kinds", None)\n    check("the annotator reads the type a name states",\n          kinds is not None, "this annotator has no name_call_kinds")\n    if kinds is None:\n        return\n    f = frozenset\n    for name, want in [\n        ("t(9;22)(q34.1;q11.2)", f({"INTER"})),\n        ("t(X;14)/t(Y;14)(p22;q32)", f({"INTER"})),\n        ("dic(9;12)(p13;p13)", f({"INTER"})),\n        ("inv(9)(p13.2p13.2)", f({"INV"})),\n        ("del(1)(p33p33)", f({"DEL"})),\n        ("dup(22)(q12.3q12.3)", f({"DUP"})),\n        ("inv(16)(p13.1q22)/t(16;16)", f({"INV", "DEL", "DUP"})),\n        ("PAR1 deletion", None),\n        ("der(17)", None),\n        ("episomal amplification", None),\n        ("intrachromosomal 5q rearrangement", None),\n        ("", None),\n    ]:\n        got = kinds(name)\n        check(f"{name or \'(empty)\'!r} states "\n              f"{\', \'.join(sorted(want)) if want else \'no type\'}",\n              got == want, f"got {got!r}")\n\n    p = Panel(ann, scope_arg(ann, "ALL"))\n    row_of = {(e.row["partner_a"], e.row["partner_b"]): e.row for e in p.dic}\n    untyped = [r["name"] for r in row_of.values() if kinds(r["name"]) is None]\n    print(f"  {len(row_of) - len(untyped)} of {len(row_of)} dictionary names "\n          f"state a type; the others: {\', \'.join(sorted(set(untyped)))}")\n\n    def case(what, sv_type, a, b, pair, named):\n        """named=True: the row\'s own name and tier. False: the pair alone."""\n        dic_row = row_of[pair]\n        row = p.annotate(sv_type, a, b)\n        if named:\n            check(f"{what}: named {dic_row[\'name\']}, tier {dic_row[\'tier\']}",\n                  row["known_pair"] == dic_row["name"]\n                  and row["tier"] == dic_row["tier"]\n                  and row["match_quality"] == "full"\n                  and row["reportable"] == "yes",\n                  f"known_pair={row[\'known_pair\']!r} tier={row[\'tier\']!r} "\n                  f"match_quality={row[\'match_quality\']!r}")\n        else:\n            check(f"{what}: the pair without the karyotype",\n                  row["known_pair"] == f"{pair[0]}::{pair[1]}",\n                  f"known_pair={row[\'known_pair\']!r}")\n            check("... no entity, tier or frequency of the named "\n                  "rearrangement",\n                  row["entity"] == "" and row["tier"] == ""\n                  and row["known_freq"] == ""\n                  and row["match_quality"] == "type_mismatch",\n                  f"entity={row[\'entity\']!r} tier={row[\'tier\']!r} "\n                  f"match_quality={row[\'match_quality\']!r}")\n            check("... the note says the call type differs, and the junction "\n                  "is still listed as reportable",\n                  row["dict_notes"].startswith(\n                      "call type differs from the named rearrangement")\n                  and row["reportable"] == "yes",\n                  f"dict_notes={row[\'dict_notes\']!r} "\n                  f"reportable={row[\'reportable\']!r}")\n\n    pax5, zcc = p.inside("PAX5"), p.inside("ZCCHC7")\n    check("setup: PAX5 and ZCCHC7 are named as an inversion, further apart "\n          "than the row\'s span guard",\n          row_of[("PAX5", "ZCCHC7")]["name"].startswith("inv(")\n          and abs(pax5[1] - zcc[1])\n          > int(row_of[("PAX5", "ZCCHC7")]["min_span_bp"]))\n    case("a deletion call between PAX5 and ZCCHC7", "DEL", pax5, zcc,\n         ("PAX5", "ZCCHC7"), named=False)\n    case("an inversion call between PAX5 and ZCCHC7", "INV", pax5, zcc,\n         ("PAX5", "ZCCHC7"), named=True)\n    case("a duplication call between PAX5 and ZCCHC7", "DUP", pax5, zcc,\n         ("PAX5", "ZCCHC7"), named=False)\n\n    # A name in words states no type: \'PAR1 deletion\' is not compared.\n    par = (p.inside("P2RY8"), p.outside("CRLF2", 3500, towards="P2RY8"))\n    case("an inversion call across PAR1 (the name is in words)",\n         "INV", *par, ("P2RY8", "CRLF2"), named=True)\n    case("a deletion call across PAR1", "DEL", *par, ("P2RY8", "CRLF2"),\n         named=True)\n\n    # inv(16)(p13.1q22)/t(16;16): the t(16;16) alternative is seen as a\n    # deletion or a duplication on one reference chromosome.\n    cbf = (p.inside("CBFB"), p.inside("MYH11"))\n    for sv_type in ("INV", "DEL", "DUP"):\n        case(f"CBFB with MYH11 as {sv_type}", sv_type, *cbf,\n             ("CBFB", "MYH11"), named=True)\n    case("an insertion call between CBFB and MYH11", "INS", *cbf,\n         ("CBFB", "MYH11"), named=False)\n\n    case("BCR with ABL1, a junction between two chromosomes", "TRA",\n         p.inside("BCR"), p.inside("ABL1"), ("BCR", "ABL1"), named=True)\n    # \'episomal amplification\' states no type: any call keeps the name.\n    case("NUP214 with ABL1 as a duplication (name states no type)", "DUP",\n         p.inside("NUP214"), p.inside("ABL1"), ("NUP214", "ABL1"), named=True)\n    case("NUP214 with ABL1 as a deletion (name states no type)", "DEL",\n         p.inside("NUP214"), p.inside("ABL1"), ("NUP214", "ABL1"), named=True)\n    # A breakend pair within one chromosome does not say which type it is.\n    case("PAX5 with ZCCHC7 as a breakend pair (type not stated by the call)",\n         "BND", pax5, zcc, ("PAX5", "ZCCHC7"), named=True)\n\n\ndef test_anchor_rule(ann):\n'),
    ('    test_legacy_all_panel(ann)\n',
     '    test_legacy_all_panel(ann)\n    test_call_type(ann)\n'),
]

# assets/al_fusion_dictionary.README
EDITS_2 = [
    ('An arm-level agreement is recorded as partial_arm and should be read as a\nlead, not a call.\n',
     'An arm-level agreement is recorded as partial_arm and should be read as a\nlead, not a call.\n\nCALL TYPE AGAINST THE NAME. A row is matched on its two genes. Where the name\nstates a type of rearrangement and the caller\'s type contradicts it, the\njunction is not the named rearrangement: known_pair then holds the pair alone\n(PAX5::ZCCHC7), entity, tier and frequency are empty, match_quality is\ntype_mismatch and the note begins "call type differs from the named\nrearrangement". The junction stays in the table as reportable, so that it is\nseen, and stays protected from the exclusion list.\n  What a name states: t(a;b) and dic(a;b), a junction between two\n  chromosomes; inv, del, dup, that call type; t(N;N), a deletion or a\n  duplication call (a translocation between homologues keeps the orientation\n  of both sides). Every alternative of a name written with \'/\' counts.\n  der(...) states nothing, and neither does a name in words (PAR1 deletion,\n  episomal amplification, intrachromosomal 5q rearrangement): by naming rule\n  5 the expected junction type of such a row is in its notes, not in its\n  name. No call contradicts them.\n  What a call states: DEL, DUP, INV, INS, or a junction between two\n  chromosomes. An insertion fits no name. A breakend pair within one\n  chromosome (BND) does not say its type and contradicts nothing.\nImplemented in bin/annotate_al_fusions.py (name_call_kinds, call_kind,\ntype_contradiction).\n'),
]

# docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
EDITS_3 = [
    ("F05\tF other questions\tQUESTION\tboth\t(a name that states a type, beside a call of another type)\t\t\t\t\t\t\t\t\tthe annotator gives a junction the name of the dictionary row that matches its two genes, whatever the type of the call\tREPLAY, per patient (21 Dec 2026). The names of group G now state a type, and the replay of the marks shows where that matters. All three junctions below were reported before the marks, under the t(9;9) names; only the text of the name changed. (1) PAX5, ZCCHC7: a 232 kb deletion call with both ends inside the two genes, in one patient (two analyses, 4 reads, one caller), carries the row's name, now inv(9)(p13.2p13.2). The name contradicts the call. (2) The same row names a 633 kb inversion call in another patient (one analysis, 2 reads) whose ends are 96 kb and 12 kb outside the genes; it is matched through the label of the panel interval the two genes share. (3) JAK2, RFX3, now inv(9)(p24.1p24.2): an 822 kb inversion call in two of the six patients (four analyses, 2 to 3 reads), at the same two positions to the base in both, its ends 29 kb and 77 kb outside the genes, matched through panel-interval labels and reported at tier actionable. Two patients with one junction to the base is what a reference artefact or a common variant looks like; that is my reading, yours to judge. Question: should the annotator compare the type of the call with the type the row's name states, and when they differ say so, or withhold the name? I propose it for phase 3, beside the evidence rule for anchor-only junctions. Note that a dictionary-named junction is exempt from any read floor by your earlier instruction, so that rule would not touch (3).\tyes, and now, not in phase 3 (laboratory, 21 Dec 2026). See the commit that follows this one: the annotator compares the type of the call with the type the name states.\n",
     "F05\tF other questions\tQUESTION\tboth\t(a name that states a type, beside a call of another type)\t\t\t\t\t\t\t\t\tthe annotator gives a junction the name of the dictionary row that matches its two genes, whatever the type of the call\tREPLAY, per patient (21 Dec 2026). The names of group G now state a type, and the replay of the marks shows where that matters. All three junctions below were reported before the marks, under the t(9;9) names; only the text of the name changed. (1) PAX5, ZCCHC7: a 232 kb deletion call with both ends inside the two genes, in one patient (two analyses, 4 reads, one caller), carries the row's name, now inv(9)(p13.2p13.2). The name contradicts the call. (2) The same row names a 633 kb inversion call in another patient (one analysis, 2 reads) whose ends are 96 kb and 12 kb outside the genes; it is matched through the label of the panel interval the two genes share. (3) JAK2, RFX3, now inv(9)(p24.1p24.2): an 822 kb inversion call in two of the six patients (four analyses, 2 to 3 reads), at the same two positions to the base in both, its ends 29 kb and 77 kb outside the genes, matched through panel-interval labels and reported at tier actionable. Two patients with one junction to the base is what a reference artefact or a common variant looks like; that is my reading, yours to judge. Question: should the annotator compare the type of the call with the type the row's name states, and when they differ say so, or withhold the name? I propose it for phase 3, beside the evidence rule for anchor-only junctions. Note that a dictionary-named junction is exempt from any read floor by your earlier instruction, so that rule would not touch (3).\tyes, and now, not in phase 3 (laboratory, 21 Dec 2026). See the commit that follows this one: the annotator compares the type of the call with the type the name states. APPLIED (bin/apply_fusion_call_type.py, annotator 0.4.0). On a contradiction known_pair is the pair alone, entity, tier and frequency are empty, match_quality is type_mismatch and the note begins 'call type differs from the named rearrangement'. The junction stays listed as reportable: I read 'print the pair' as 'do not hide it'; say if it should instead be reportable only through an anchor or a lesion. REPLAY, per patient (18 stored analyses of 6 patients; same result under aWGS_AL_v2 and the panels as run): 7 rows change in 5 analyses of 2 patients, none gained or lost. (1) PAX5, ZCCHC7, the test case: the 232 kb deletion call (one patient, two analyses, 4 reads, one caller) is now PAX5::ZCCHC7 without karyotype or tier; it stays reportable, and the PAX5 anchor fires on it as before. The 633 kb inversion call in another patient keeps inv(9)(p13.2p13.2). (2) PDGFRB, EBF1, named del(5)(q33): in one patient the same caller writes, beside its deletion call (10 to 24 reads, in all three analyses), an inversion call (15 and 19 reads, two analyses) and a duplication call (11 reads, one analysis) whose ends lie within 25 bp of the deletion's. The deletion call keeps the name and tier in every analysis; the inversion and duplication calls now show the pair alone. Nothing is lost for that patient, but it shows that a caller's type is not always the junction's. The three December samples: no row changes. QUESTION: 'PAR1 deletion'. A name in words is not compared (naming rule 5 puts the expected type of such a row in its notes). I had first read 'deletion' from the words; the replay then took the name and the defining tier from the junction of the P2RY8::CRLF2 case (P2RY8 joined to a point 3.5 kb outside CRLF2, 9 reads), which its one caller types as an inversion, with no deletion call beside it. Two other patients carry a 2-read inversion call in the PAR1 interval, both ends 44 to 58 kb outside the genes and at the same positions within 5 bp of each other, which keeps the name PAR1 deletion today. Say whether 'PAR1 deletion' should be compared with the call type; as it stands it is not.\n"),
]

EDITS = {
    'bin/annotate_al_fusions.py': EDITS_0,
    'tests/test_fusion_labels.py': EDITS_1,
    'assets/al_fusion_dictionary.README': EDITS_2,
    'docs/PHASE1_PROPOSED_FUSION_ROWS.tsv': EDITS_3,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'fusion_call_type_v1',
                          '.calltype.bak', EDITS))
